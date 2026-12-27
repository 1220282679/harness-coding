# harness-coding (v3)

A harness-agnostic coding methodology skill: infer the artifact shape from the files that already exist, drive work through a small markdown artifact set, enforce quality gates with real command output, and optionally keep an append-only evidence journal. Runtime scripts use only the Python standard library (Python 3.11+).

## What v3 changes

- **No channel selection and no adapter layer.** The presence of `spec.md` or `intent.md` implies the profile; capabilities are resolved at runtime against the tools visible in the session.
- **Flow projection is data-driven.** `references/flow.toml` declares profiles, node order, and prompt bindings. `--flow` and `--next` read progress from artifacts.
- **Evidence is optional and mechanical.** A full `spec.md` may declare `Evidence: journal`; `--run-gate` executes a registered task command and appends one JSON line to `evidence.jsonl`. Add `Quality-Gates: strict` in the same header to require passing evidence for every registered gate on a checked task.
- **Methods are opt-in modules.** `Method:` in the full spec opts into `adr`, `cdd`, `bdd`, or `tdd` on top of the default `sdd` core.
- **Structure is checked.** `--conformance` validates `references/`, prompts, templates, and the capability contract.
- **Existing project knowledge carries forward.** The host can reuse project instructions, PRDs, designs, and contracts when scoping a change. Read-only analysis needs no new files. Project instructions are maintained when the request includes that work.
- **Task instructions are loaded on demand.** The host prepares a short brief with the task, files, acceptance criteria, constraints, and registered commands before execution or verification. Saved plans explain the chosen shape and method choices.

## Install

Build the slim bundle with `build-dist.py` and copy or link the generated `dist/harness-coding/` directory into your host skill directory (the bundle allowlist is `SKILL.md`, `LICENSE`, `references/**`, the three runtime entrypoints under `scripts/`, and `scripts/hc/**/*.py`; dev tooling such as `build-dist.py` is not included):

```bash
python scripts/build-dist.py          # writes dist/harness-coding/ and a reproducible zip
python scripts/build-dist.py --check  # verify dist/ and the zip match the normalized sources (no writes)
```

Supported install locations are host-specific, for example `.claude/skills/` or `~/.claude/skills/` for Claude Code, `.opencode/skills/` or `~/.config/opencode/skills/` for opencode, `.codex/skills/` or `~/.codex/skills/` for Codex, and `.workbuddy/skills/` or `~/.workbuddy/skills/` for WorkBuddy; `find-skill.py` also probes the shared `.agents/skills/` and `~/.agents/skills/` directories. Copy or link the generated `dist/harness-coding/` directory there.

## Host preauthorization examples

The repository intentionally ships **no host configuration files**. The snippets below are examples only; add them yourself in your host's configuration and adjust for your host version.

Claude Code (your own `.claude/settings.json`):

```json
{
  "permissions": {
    "allow": [
      "Bash(python scripts/artifact-check.py*)",
      "Bash(python scripts/derive-report.py*)",
      "Bash(python scripts/find-skill.py*)"
    ]
  }
}
```

opencode (your own `opencode.json`):

```json
{
  "permission": {
    "bash": {
      "python scripts/artifact-check.py*": "allow",
      "python scripts/derive-report.py*": "allow",
      "python scripts/find-skill.py*": "allow"
    }
  }
}
```

- **WorkBuddy**: approve the three script commands on first use, or add them to your session allowlist.
- **Codex**: configure sandbox/approval rules in your own host settings for the same three commands.

The skill only assumes these three runtime script names; the kernel lives inside `scripts/hc/` and has no additional entrypoints.

## Commands

```bash
python scripts/artifact-check.py specs/<slug>        # validate one chain (or a specs/ directory)
python scripts/artifact-check.py --flow specs/<slug> # node / next / blockers / read-only suggest
python scripts/artifact-check.py --require-close specs/<slug> # delivery readiness
python scripts/artifact-check.py --next specs/<slug> # task / verify / open_blocking
python scripts/artifact-check.py --run-gate specs/<slug> T1 test  # execute registered command + journal
python scripts/artifact-check.py --migrate specs/ [--dry-run]     # add missing GATE-NA declarations to legacy chains
python scripts/artifact-check.py --conformance references/        # references/SKILL structure checks
python scripts/derive-report.py specs/<slug>          # on-demand traceable view on stdout
python scripts/find-skill.py "<query>"                # probe conditional skill libraries
```

`--flow` and `--next` are read-only projections. The `suggest:` line in `--flow` output is an optional hint and never changes the exit code.

Use `--require-close` when CI or an automation must require completed delivery. It prints the flow projection and succeeds only when the chain reaches `close` with no blockers. Plain validation also accepts valid artifacts with pending tasks.

## Artifacts and concepts

- **No artifacts**: the default for questions, small obvious edits, and reviews whose verdict is the deliverable.
- **Standard shape**: `specs/<slug>/intent.md` with `Intent:`, `Verify:`, at least one task line, and `## Review`.
- **Full shape**: `specs/<slug>/spec.md`, `plan.md`, and `tasks.md`; acceptance criteria (`- AC-n: ...`) live under `## Acceptance Criteria`; optional header fields (`Method:`, `Evidence:`, `Contract:`, `Assumptions:`) stay above the first `##`.
- Prompts live in `references/prompts/`; templates live in `references/templates/`; method details live in `references/methods.md`; flow details and journal semantics live in `references/flow.md`.
- `Assumptions:` entries may be tagged `[confirmed]` or `[unconfirmed] [risk=safety]`; an unconfirmed safety assumption blocks closing.

## Repository layout

- `SKILL.md` — short entry prompt loaded first.
- `references/` — contract, flow, methods, conditional skill index, prompts, templates.
- `scripts/` — three executable entrypoints plus `scripts/hc/` kernel package, and `build-dist.py`.
- `fixtures/` — regression fixture suites used by the commands below.
- `specs/` — the `v3-kernel` dogfood chain, validated as a regression fixture.

## Verification

```bash
pip install -r requirements-dev.txt   # dev-only ruff/mypy pins; runtime scripts are stdlib-only
ruff check scripts/ --isolated --select E,F,W,UP,B,SIM,RUF --line-length 120
ruff format --check scripts/ --line-length 120
mypy --strict scripts/
python scripts/artifact-check.py --fixtures fixtures/
python scripts/artifact-check.py --migrate-fixtures fixtures/migrate/
python scripts/find-skill.py --fixtures fixtures/skills/
python scripts/artifact-check.py specs/
python scripts/artifact-check.py --conformance references/
python scripts/build-dist.py
python scripts/build-dist.py --check
```
