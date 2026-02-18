# ai-skills

Internal skills manager for Cline.

---

## What this repository contains

```text
ai-skills/
├── ai_skills/               # CLI source code
├── skills/                  # Versioned skill folders
├── registry.yaml            # Central index of available skills/versions
├── pyproject.toml           # Python package metadata + CLI entrypoint
└── README.md
```

Each skill is a folder under `skills/<skill-name>/` with a required `skill.yaml`.

---

## Runbook

### 1) Prerequisites

- Python 3.10+
- [`uv`](https://docs.astral.sh/uv/)
- Cline installed (for runtime usage)

### 2) Local development setup

From repo root:

```bash
cd ai-skills
python3 -m ai_skills.cli --help
```

Run CLI directly from source (no install needed during development):

```bash
python3 -m ai_skills.cli <command>
```

### 3) Package/install options

#### Option A — install from local checkout (recommended for local testing)

```bash
uv tool install .
```

If already installed and you changed code:

```bash
uv tool install --reinstall .
```

#### Option B — install from git (team usage)

```bash
uv tool install git+ssh://github.com/<org>/org-ai-skills.git
```

#### Option C — run one-off without persistent install

```bash
uv run --with . ai-skills --help
```

---

## Repository workflow (maintainers)

### Add a new skill

1. Create folder: `skills/<name>/`
2. Add `skill.yaml` (required fields below)
3. Add `README.md` for usage docs
4. Register version entry in `registry.yaml`
5. Validate by installing locally:

```bash
python3 -m ai_skills.cli install <name>
python3 -m ai_skills.cli doctor
```

### Update a skill version

1. Bump `version` in `skills/<name>/skill.yaml` (SemVer)
2. Add/update matching version in `registry.yaml`
3. Test install/update flows
4. Merge via normal review process

### Governance rules

- Allowed statuses: `experimental`, `stable`, `deprecated`
- Default installs allow only `stable`
- `experimental`/`deprecated` require explicit flags

---

## Skill manifest contract (`skill.yaml`)

Example:

```yaml
name: git-safe
version: 1.2.0
description: Safe git automation layer
compatible_agents:
  - "cline >=1.8.0"
dependencies:
  - "jira-helper >=0.3.0"
status: stable
owner: dev-platform-team
```

Required fields:

- `name`
- `version` (SemVer)
- `description`
- `compatible_agents` (v1: Cline only)
- `dependencies` (list; can be empty)
- `status`
- `owner`

---

## CLI command reference

> Default scope is **project**. Use `--global` to target `~/.cline/skills`.

### `install`

Install one skill (and dependencies) from registry.

```bash
ai-skills install <name>
ai-skills install <name>==<version>
```

Flags:

- `--global` → install to `~/.cline/skills`
- `--allow-experimental`
- `--allow-deprecated`
- `--cline-version <x.y.z>`
- `--repo <path>` (global option)

Examples:

```bash
ai-skills --repo . install git-safe
ai-skills --repo . install maven-runner --allow-experimental
```

### `list`

List installed skills in selected scope.

```bash
ai-skills list
ai-skills list --global
```

### `sync`

Install exact versions from lockfile.

```bash
ai-skills sync
ai-skills sync --lockfile .cline-skills.lock
```

Flags:

- `--global`
- `--allow-experimental`
- `--allow-deprecated`
- `--cline-version <x.y.z>`

### `update`

Update one skill, or all managed installed skills in scope if no name is provided.

```bash
ai-skills update git-safe
ai-skills update
```

Flags:

- `--global`
- `--allow-experimental`
- `--allow-deprecated`
- `--cline-version <x.y.z>`

### `doctor`

Health checks for installed skills.

Checks include:

- missing dependencies
- dependency version conflicts
- non-stable status visibility
- registry/manifest consistency
- optional Cline compatibility validation

```bash
ai-skills doctor
ai-skills doctor --cline-version 1.9.0
```

---

## Lockfile (`.cline-skills.lock`)

- Format: YAML
- Purpose: deterministic/reproducible installs across machines

Example:

```yaml
schemaVersion: 1
generatedAt: "2026-02-18T07:36:15Z"
skills:
  - name: jira-helper
    version: 0.3.1
    source: registry
  - name: git-safe
    version: 1.2.0
    source: registry
```

---

## Install scope behavior

- Default: **project scope**
- Project target path: `<project-root>/.cline/skills`
- Global target path: `~/.cline/skills`
- Runtime precedence (documented convention): project skills override global skills

---

## Troubleshooting

### `No compatible version found`

- Version constraints may be too strict
- Skill may be `experimental`/`deprecated` and blocked by default
- Cline compatibility constraint may reject your version

### `Lockfile not found`

Run install first in project scope to generate `.cline-skills.lock`, or pass explicit `--lockfile` path.

### `doctor` shows missing dependency

Re-run install for parent skill or run sync from lockfile:

```bash
ai-skills sync
```

---

## Current defaults

- Agent compatibility in v1: **Cline only**
- Status policy: **stable-only by default**
- Security hardening (signatures/checksums): deferred to future phase
