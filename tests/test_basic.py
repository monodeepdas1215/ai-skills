from pathlib import Path

from ai_skills.models import Version, matches_constraints, parse_requirement
from ai_skills.registry import Registry
from ai_skills.resolver import ResolveOptions, resolve


def test_version_constraints():
    v = Version.parse("1.2.0")
    req = parse_requirement("git-safe >=1.0.0, <2.0.0")
    assert matches_constraints(v, req.constraints)


def test_resolve_git_safe_with_dependency():
    repo_root = Path(__file__).resolve().parents[1]
    registry = Registry.load(repo_root)
    resolved, _ = resolve(registry, ["git-safe"], ResolveOptions())
    names = [r.name for r in resolved]
    assert names == ["jira-helper", "git-safe"]
