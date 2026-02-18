from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from .models import (
    RegistryVersionEntry,
    SkillError,
    SkillManifest,
    Version,
    validate_status,
)


@dataclass
class Registry:
    repo_root: Path
    raw: dict[str, Any]

    @classmethod
    def load(cls, repo_root: Path) -> "Registry":
        path = repo_root / "registry.yaml"
        if not path.exists():
            raise SkillError(f"registry.yaml not found at {path}")
        data = yaml.safe_load(path.read_text()) or {}
        if "skills" not in data or not isinstance(data["skills"], dict):
            raise SkillError("registry.yaml must contain a top-level 'skills' mapping")
        return cls(repo_root=repo_root, raw=data)

    def skill_versions(self, skill_name: str) -> dict[str, RegistryVersionEntry]:
        skill = self.raw["skills"].get(skill_name)
        if not skill:
            return {}
        versions = skill.get("versions", {})
        out: dict[str, RegistryVersionEntry] = {}
        for version, info in versions.items():
            if not isinstance(info, dict):
                raise SkillError(f"Invalid registry entry for {skill_name} {version}")
            status = info.get("status", "stable")
            owner = info.get("owner", "")
            path = info.get("path")
            if not path:
                raise SkillError(f"Missing path for {skill_name} {version}")
            validate_status(status)
            Version.parse(str(version))
            out[str(version)] = RegistryVersionEntry(path=path, status=status, owner=owner)
        return out

    def all_skills(self) -> list[str]:
        return sorted(self.raw["skills"].keys())

    def manifest(self, skill_name: str, version: str) -> SkillManifest:
        versions = self.skill_versions(skill_name)
        entry = versions.get(version)
        if not entry:
            raise SkillError(f"Skill {skill_name}=={version} not found in registry")

        skill_dir = (self.repo_root / entry.path).resolve()
        manifest_path = skill_dir / "skill.yaml"
        if not manifest_path.exists():
            raise SkillError(f"Missing manifest file: {manifest_path}")

        data = yaml.safe_load(manifest_path.read_text()) or {}
        required = [
            "name",
            "version",
            "description",
            "compatible_agents",
            "dependencies",
            "status",
            "owner",
        ]
        for key in required:
            if key not in data:
                raise SkillError(f"{manifest_path}: missing required field '{key}'")

        if data["name"] != skill_name:
            raise SkillError(f"{manifest_path}: name mismatch with registry ({skill_name})")
        if str(data["version"]) != version:
            raise SkillError(f"{manifest_path}: version mismatch with registry ({version})")

        validate_status(str(data["status"]))
        Version.parse(str(data["version"]))

        return SkillManifest(
            name=str(data["name"]),
            version=str(data["version"]),
            description=str(data["description"]),
            compatible_agents=list(data.get("compatible_agents") or []),
            dependencies=list(data.get("dependencies") or []),
            status=str(data["status"]),
            owner=str(data["owner"]),
            path=str(skill_dir),
        )
