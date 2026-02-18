from __future__ import annotations

from pathlib import Path
import subprocess

from .installer import list_installed
from .models import SkillError, Version, matches_constraints, parse_requirement
from .registry import Registry


def detect_cline_version(explicit: str | None) -> str | None:
    if explicit:
        return explicit
    env_v = __import__("os").environ.get("CLINE_VERSION")
    if env_v:
        return env_v
    try:
        out = subprocess.check_output(["cline", "--version"], text=True, stderr=subprocess.STDOUT, timeout=2)
    except Exception:
        return None
    token = out.strip().split()[-1]
    try:
        Version.parse(token)
        return token
    except SkillError:
        return None


def run_doctor(registry: Registry, scope: str, cwd: Path, cline_version: str | None = None) -> list[str]:
    issues: list[str] = []
    installed = list_installed(scope=scope, cwd=cwd)
    installed_map = {i["name"]: i for i in installed if i.get("managed")}

    if not installed_map:
        return ["No managed skills installed in selected scope."]

    for name, item in installed_map.items():
        version = item["version"]
        if version == "unknown":
            issues.append(f"{name}: missing install metadata")
            continue
        try:
            manifest = registry.manifest(name, version)
        except SkillError as e:
            issues.append(f"{name}=={version}: {e}")
            continue

        if manifest.status != "stable":
            issues.append(f"{name}=={version}: status={manifest.status} (non-stable)")

        for dep_text in manifest.dependencies:
            dep_req = parse_requirement(dep_text)
            dep = installed_map.get(dep_req.name)
            if not dep:
                issues.append(f"{name}=={version}: missing dependency {dep_req.name}")
                continue
            dep_ver = Version.parse(dep["version"])
            if not matches_constraints(dep_ver, dep_req.constraints):
                issues.append(
                    f"{name}=={version}: dependency conflict for {dep_req.name} ({dep['version']} does not match {dep_text})"
                )

    if cline_version:
        cline_v = Version.parse(cline_version)
        for name, item in installed_map.items():
            try:
                manifest = registry.manifest(name, item["version"])
            except SkillError:
                continue
            for line in manifest.compatible_agents:
                line = line.strip()
                if not line.startswith("cline"):
                    continue
                req = parse_requirement(line)
                if not matches_constraints(cline_v, req.constraints):
                    issues.append(f"{name}=={item['version']}: incompatible with cline {cline_version} ({line})")

    return issues
