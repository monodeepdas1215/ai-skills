from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import shutil
import tempfile
from typing import Literal

import yaml

from .models import SkillError
from .registry import Registry
from .resolver import ResolveOptions, resolve

Scope = Literal["project", "global"]

INSTALL_META = ".ai-skill-install.yaml"


@dataclass
class InstallResult:
    installed: list[tuple[str, str, Path]]
    lockfile_written: Path | None


def find_project_root(start: Path) -> Path:
    p = start.resolve()
    for candidate in [p, *p.parents]:
        if (candidate / ".git").exists() or (candidate / ".cline").exists():
            return candidate
    return p


def target_skills_dir(scope: Scope, cwd: Path) -> tuple[Path, Path | None]:
    if scope == "global":
        return Path.home() / ".cline" / "skills", None
    project_root = find_project_root(cwd)
    return project_root / ".cline" / "skills", project_root


def _install_one(registry: Registry, name: str, version: str, target_dir: Path) -> Path:
    manifest = registry.manifest(name, version)
    source_dir = Path(manifest.path)
    dest_dir = target_dir / name

    target_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        stage = Path(td) / name
        shutil.copytree(source_dir, stage)
        meta = {
            "name": name,
            "version": version,
            "source": str(source_dir),
        }
        (stage / INSTALL_META).write_text(yaml.safe_dump(meta, sort_keys=False))
        if dest_dir.exists():
            shutil.rmtree(dest_dir)
        shutil.copytree(stage, dest_dir)
    return dest_dir


def install(
    registry: Registry,
    requirements: list[str],
    scope: Scope,
    cwd: Path,
    opts: ResolveOptions,
    write_lock: bool = True,
) -> InstallResult:
    target_dir, project_root = target_skills_dir(scope, cwd)
    resolved, _graph = resolve(registry=registry, roots=requirements, opts=opts)

    installed: list[tuple[str, str, Path]] = []
    for item in resolved:
        installed_path = _install_one(registry, item.name, item.version, target_dir)
        installed.append((item.name, item.version, installed_path))

    lockfile_written: Path | None = None
    if write_lock and project_root is not None:
        lock = {
            "schemaVersion": 1,
            "generatedAt": __import__("datetime").datetime.utcnow().isoformat() + "Z",
            "skills": [
                {
                    "name": name,
                    "version": version,
                    "source": "registry",
                }
                for name, version, _ in installed
            ],
        }
        lock_path = project_root / ".cline-skills.lock"
        lock_path.write_text(yaml.safe_dump(lock, sort_keys=False))
        lockfile_written = lock_path

    return InstallResult(installed=installed, lockfile_written=lockfile_written)


def list_installed(scope: Scope, cwd: Path) -> list[dict]:
    target_dir, _project_root = target_skills_dir(scope, cwd)
    if not target_dir.exists():
        return []

    out: list[dict] = []
    for child in sorted(target_dir.iterdir()):
        if not child.is_dir():
            continue
        meta_path = child / INSTALL_META
        if not meta_path.exists():
            out.append({"name": child.name, "version": "unknown", "path": str(child), "managed": False})
            continue
        meta = yaml.safe_load(meta_path.read_text()) or {}
        out.append(
            {
                "name": meta.get("name", child.name),
                "version": str(meta.get("version", "unknown")),
                "path": str(child),
                "managed": True,
            }
        )
    return out


def read_lockfile(path: Path) -> list[str]:
    if not path.exists():
        raise SkillError(f"Lockfile not found: {path}")
    data = yaml.safe_load(path.read_text()) or {}
    if data.get("schemaVersion") != 1:
        raise SkillError("Unsupported lockfile schemaVersion")
    skills = data.get("skills")
    if not isinstance(skills, list):
        raise SkillError("Lockfile malformed: 'skills' must be a list")
    reqs: list[str] = []
    for item in skills:
        if not isinstance(item, dict) or "name" not in item or "version" not in item:
            raise SkillError("Lockfile malformed entry in 'skills'")
        reqs.append(f"{item['name']} =={item['version']}")
    return reqs
