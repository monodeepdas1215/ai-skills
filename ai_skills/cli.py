from __future__ import annotations

import argparse
from pathlib import Path
import sys

from .doctor import detect_cline_version, run_doctor
from .installer import install, list_installed, read_lockfile
from .models import SkillError
from .registry import Registry
from .resolver import ResolveOptions


def _parse_skill_spec(spec: str) -> str:
    if "==" in spec:
        name, version = spec.split("==", 1)
        return f"{name.strip()} =={version.strip()}"
    return spec.strip()


def _scope_from_args(args: argparse.Namespace) -> str:
    if getattr(args, "global_scope", False):
        return "global"
    return "project"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ai-skills", description="Internal skills manager for Cline")
    p.add_argument("--repo", default=".", help="Path to org-ai-skills repository root (default: current dir)")

    sub = p.add_subparsers(dest="command", required=True)

    p_install = sub.add_parser("install", help="Install a skill")
    p_install.add_argument("skill", help="Skill spec: name or name==version")
    p_install.add_argument("--global", dest="global_scope", action="store_true", help="Install in ~/.cline/skills")
    p_install.add_argument("--allow-experimental", action="store_true")
    p_install.add_argument("--allow-deprecated", action="store_true")
    p_install.add_argument("--cline-version", help="Override detected Cline version")

    p_list = sub.add_parser("list", help="List installed skills")
    p_list.add_argument("--global", dest="global_scope", action="store_true", help="Use global scope")

    p_sync = sub.add_parser("sync", help="Sync from lockfile")
    p_sync.add_argument("--lockfile", default=".cline-skills.lock")
    p_sync.add_argument("--global", dest="global_scope", action="store_true", help="Use global scope")
    p_sync.add_argument("--allow-experimental", action="store_true")
    p_sync.add_argument("--allow-deprecated", action="store_true")
    p_sync.add_argument("--cline-version", help="Override detected Cline version")

    p_update = sub.add_parser("update", help="Update a skill or all installed skills")
    p_update.add_argument("skill", nargs="?", help="Skill name (omit to update all installed in scope)")
    p_update.add_argument("--global", dest="global_scope", action="store_true", help="Use global scope")
    p_update.add_argument("--allow-experimental", action="store_true")
    p_update.add_argument("--allow-deprecated", action="store_true")
    p_update.add_argument("--cline-version", help="Override detected Cline version")

    p_doctor = sub.add_parser("doctor", help="Check install health")
    p_doctor.add_argument("--global", dest="global_scope", action="store_true", help="Use global scope")
    p_doctor.add_argument("--cline-version", help="Override detected Cline version")

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    cwd = Path.cwd()
    repo_root = Path(args.repo).resolve()

    try:
        registry = Registry.load(repo_root)
        command = args.command
        scope = _scope_from_args(args)

        if command == "install":
            cline_version = detect_cline_version(args.cline_version)
            opts = ResolveOptions(
                allow_experimental=args.allow_experimental,
                allow_deprecated=args.allow_deprecated,
                cline_version=cline_version,
            )
            requirement = _parse_skill_spec(args.skill)
            result = install(registry, [requirement], scope=scope, cwd=cwd, opts=opts, write_lock=True)
            for name, version, path in result.installed:
                print(f"Installed {name}=={version} -> {path}")
            if result.lockfile_written:
                print(f"Updated lockfile: {result.lockfile_written}")
            return 0

        if command == "list":
            rows = list_installed(scope=scope, cwd=cwd)
            if not rows:
                print("No skills installed.")
                return 0
            for row in rows:
                marker = "managed" if row.get("managed") else "unmanaged"
                print(f"{row['name']}\t{row['version']}\t{marker}\t{row['path']}")
            return 0

        if command == "sync":
            cline_version = detect_cline_version(args.cline_version)
            opts = ResolveOptions(
                allow_experimental=args.allow_experimental,
                allow_deprecated=args.allow_deprecated,
                cline_version=cline_version,
            )
            lockfile = Path(args.lockfile)
            if not lockfile.is_absolute():
                lockfile = cwd / lockfile
            reqs = read_lockfile(lockfile)
            result = install(registry, reqs, scope=scope, cwd=cwd, opts=opts, write_lock=(scope == "project"))
            for name, version, path in result.installed:
                print(f"Synced {name}=={version} -> {path}")
            return 0

        if command == "update":
            cline_version = detect_cline_version(args.cline_version)
            opts = ResolveOptions(
                allow_experimental=args.allow_experimental,
                allow_deprecated=args.allow_deprecated,
                cline_version=cline_version,
            )
            if args.skill:
                reqs = [args.skill.strip()]
            else:
                installed = list_installed(scope=scope, cwd=cwd)
                reqs = [row["name"] for row in installed if row.get("managed")]
                if not reqs:
                    print("No managed skills to update.")
                    return 0
            result = install(registry, reqs, scope=scope, cwd=cwd, opts=opts, write_lock=(scope == "project"))
            for name, version, path in result.installed:
                print(f"Updated {name}=={version} -> {path}")
            if result.lockfile_written:
                print(f"Updated lockfile: {result.lockfile_written}")
            return 0

        if command == "doctor":
            cline_version = detect_cline_version(args.cline_version)
            issues = run_doctor(registry, scope=scope, cwd=cwd, cline_version=cline_version)
            if issues and len(issues) == 1 and issues[0].startswith("No managed skills"):
                print(issues[0])
                return 0
            if not issues:
                print("Doctor check passed. No issues found.")
                return 0
            print("Doctor found issues:")
            for issue in issues:
                print(f"- {issue}")
            return 2

        parser.print_help()
        return 1

    except SkillError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
