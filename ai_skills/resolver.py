from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Iterable

from .models import Requirement, SkillError, Version, matches_constraints, parse_requirement
from .registry import Registry


@dataclass
class ResolveOptions:
    allow_experimental: bool = False
    allow_deprecated: bool = False
    cline_version: str | None = None


@dataclass
class ResolvedSkill:
    name: str
    version: str


def _is_status_allowed(status: str, opts: ResolveOptions) -> bool:
    if status == "stable":
        return True
    if status == "experimental":
        return opts.allow_experimental
    if status == "deprecated":
        return opts.allow_deprecated
    return False


def _constraints_from_texts(texts: Iterable[str]) -> list[tuple[str, Version]]:
    cons: list[tuple[str, Version]] = []
    for text in texts:
        req = parse_requirement(text)
        cons.extend(req.constraints)
    return cons


def _compatible_with_cline(manifest_agents: list[str], cline_version: str | None) -> bool:
    # If cline version is unknown, skip strict check in resolver; doctor will report later.
    if cline_version is None:
        return True
    cline_v = Version.parse(cline_version)
    for entry in manifest_agents:
        entry = entry.strip()
        if not entry.startswith("cline"):
            continue
        req = parse_requirement(entry)
        return matches_constraints(cline_v, req.constraints)
    # No cline line means unknown compatibility, allow for now.
    return True


def choose_version(
    registry: Registry,
    skill_name: str,
    constraints: list[tuple[str, Version]],
    opts: ResolveOptions,
) -> str:
    versions = registry.skill_versions(skill_name)
    if not versions:
        raise SkillError(f"Skill not found in registry: {skill_name}")

    candidates: list[tuple[Version, str]] = []
    for ver_str, entry in versions.items():
        if not _is_status_allowed(entry.status, opts):
            continue
        version = Version.parse(ver_str)
        if not matches_constraints(version, constraints):
            continue
        manifest = registry.manifest(skill_name, ver_str)
        if not _compatible_with_cline(manifest.compatible_agents, opts.cline_version):
            continue
        candidates.append((version, ver_str))

    if not candidates:
        base = ", ".join([f"{op}{ver}" for op, ver in constraints]) or "(no constraints)"
        raise SkillError(f"No compatible version found for {skill_name} with constraints {base}")

    candidates.sort(reverse=True)
    return candidates[0][1]


def resolve(
    registry: Registry,
    roots: list[str],
    opts: ResolveOptions,
) -> tuple[list[ResolvedSkill], dict[str, list[str]]]:
    constraints_by_skill: dict[str, list[tuple[str, Version]]] = defaultdict(list)
    dependency_sources: dict[str, list[str]] = defaultdict(list)
    queue: deque[str] = deque()

    for root in roots:
        req = parse_requirement(root)
        constraints_by_skill[req.name].extend(req.constraints)
        dependency_sources[req.name].append("root")
        queue.append(req.name)

    selected: dict[str, str] = {}

    while queue:
        skill_name = queue.popleft()
        chosen = choose_version(registry, skill_name, constraints_by_skill[skill_name], opts)
        if selected.get(skill_name) == chosen:
            continue
        selected[skill_name] = chosen

        manifest = registry.manifest(skill_name, chosen)
        for dep_text in manifest.dependencies:
            dep_req: Requirement = parse_requirement(dep_text)
            old_len = len(constraints_by_skill[dep_req.name])
            constraints_by_skill[dep_req.name].extend(dep_req.constraints)
            dependency_sources[dep_req.name].append(f"{skill_name}=={chosen}")
            queue.append(dep_req.name)
            if len(constraints_by_skill[dep_req.name]) == old_len and dep_req.name in selected:
                queue.append(dep_req.name)

    graph: dict[str, list[str]] = {}
    for skill_name, version in selected.items():
        manifest = registry.manifest(skill_name, version)
        graph[skill_name] = [parse_requirement(d).name for d in manifest.dependencies]

    install_order: list[str] = _topo_sort(graph)
    resolved = [ResolvedSkill(name=name, version=selected[name]) for name in install_order]
    return resolved, graph


def _topo_sort(graph: dict[str, list[str]]) -> list[str]:
    visited: dict[str, int] = {}
    out: list[str] = []

    def dfs(node: str) -> None:
        state = visited.get(node, 0)
        if state == 1:
            raise SkillError(f"Circular dependency detected at {node}")
        if state == 2:
            return
        visited[node] = 1
        for dep in graph.get(node, []):
            dfs(dep)
        visited[node] = 2
        out.append(node)

    for n in graph.keys():
        dfs(n)
    return out
