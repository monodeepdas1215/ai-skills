from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Iterable

SEMVER_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:[-+].+)?$")
REQ_RE = re.compile(r"^([a-z0-9][a-z0-9-]*)\s*(.*)$")
COMP_RE = re.compile(r"(>=|<=|==|>|<)\s*([0-9]+\.[0-9]+\.[0-9]+)")


class SkillError(Exception):
    pass


@dataclass(frozen=True, order=True)
class Version:
    major: int
    minor: int
    patch: int

    @classmethod
    def parse(cls, text: str) -> "Version":
        if not SEMVER_RE.match(text):
            raise SkillError(f"Invalid semver: {text}")
        core = text.split("-")[0].split("+")[0]
        a, b, c = core.split(".")
        return cls(int(a), int(b), int(c))

    def __str__(self) -> str:
        return f"{self.major}.{self.minor}.{self.patch}"


@dataclass
class SkillManifest:
    name: str
    version: str
    description: str
    compatible_agents: list[str]
    dependencies: list[str]
    status: str
    owner: str
    path: str


@dataclass
class RegistryVersionEntry:
    path: str
    status: str
    owner: str


@dataclass
class Requirement:
    name: str
    constraints: list[tuple[str, Version]]


def parse_requirement(text: str) -> Requirement:
    m = REQ_RE.match(text.strip())
    if not m:
        raise SkillError(f"Invalid dependency requirement: {text}")
    name = m.group(1)
    rest = m.group(2).strip()
    constraints: list[tuple[str, Version]] = []
    if rest:
        parts = [p.strip() for p in rest.split(",") if p.strip()]
        for part in parts:
            c = COMP_RE.fullmatch(part)
            if not c:
                raise SkillError(f"Invalid constraint in '{text}': {part}")
            op, ver = c.group(1), c.group(2)
            constraints.append((op, Version.parse(ver)))
    return Requirement(name=name, constraints=constraints)


def matches_constraints(version: Version, constraints: Iterable[tuple[str, Version]]) -> bool:
    for op, target in constraints:
        if op == "==" and not (version == target):
            return False
        if op == ">=" and not (version >= target):
            return False
        if op == "<=" and not (version <= target):
            return False
        if op == ">" and not (version > target):
            return False
        if op == "<" and not (version < target):
            return False
    return True


def validate_status(status: str) -> None:
    allowed = {"experimental", "stable", "deprecated"}
    if status not in allowed:
        raise SkillError(f"Invalid status '{status}'. Must be one of {sorted(allowed)}")
