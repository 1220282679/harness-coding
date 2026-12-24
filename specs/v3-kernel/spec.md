# v3-kernel spec

Method: sdd, adr, cdd, bdd
Evidence: journal
Contract: references/contract.md

Assumptions:
- A1 [confirmed]: the six historical chains under `specs/` and the old v2 fixtures stay valid unchanged; v3 syntax is opt-in, not a migration
- A2 [confirmed]: runtime stays Python 3.11+ standard library only (`tomllib` for flow.toml); no third-party runtime dependency

Requirement: Rebuild harness-coding on main as a v3.0.0 stdlib kernel package (`scripts/hc/`) that drives artifact validation, flow projection, an opt-in evidence journal, opt-in method modules, structure conformance, and reproducible distribution, while keeping the v2 fixtures and historical `specs/` chains as regression evidence.

Background: v2.5.0 (baseline `f6ae29e`) spread behavior across monolithic scripts, an adapter layer, shipped host configs, and long reference prose; measured session replays showed fixed prefix and approval churn dominating cost. The v3 rebuild removes the adapter/channel model and makes shapes inferred from artifacts, nodes data-driven via `references/flow.toml`, evidence optional in `evidence.jsonl`, and method modules opt-in through the `Method:` header.

## Acceptance Criteria
- AC-1: `scripts/hc/` holds the stdlib kernel modules (grammar, artifacts, journal, modules, validate, flow, gates, conformance, report, skills, check) behind thin `artifact-check.py`, `derive-report.py`, and `find-skill.py` entrypoints, and `ruff check`, `ruff format --check`, plus `mypy --strict scripts/` all pass
- AC-2 [scenario]: Given a full specs/<slug> chain declaring Evidence: journal, When `python scripts/artifact-check.py --run-gate specs/<slug> T1 test` executes the registered command, Then an 8-field JSON line is appended to `specs/<slug>/evidence.jsonl` and validation requires every checked task's latest `gate=test` record to exit 0
- AC-3: `artifact-check.py --fixtures fixtures/`, `--migrate-fixtures fixtures/migrate/`, `find-skill.py --fixtures fixtures/skills/`, and `artifact-check.py specs/` all pass, with the old v2 fixtures and the six historical chains unchanged
- AC-4: `references/flow.toml` is schema 2 with `full` (spec.md) and `standard` (intent.md) profiles; `--flow` and `--next` project from artifacts alone; `--conformance references/` passes all 7 checks
- AC-5: `Method:` in a full `spec.md` activates opt-in modules `adr` (linked five-section ADR), `cdd` (`Contract:` file plus green contract gate), `bdd` (`[scenario]` AC with Given/When/Then), and `tdd` (failing test before green, with reasoned `TDD-NA`), while undeclared modules are ignored and templates exist
- AC-6: the v3 docs surface ships `SKILL.md` at <=90 lines, 9 prompt files under `references/prompts/`, 6 templates under `references/templates/`, and zero `§` characters in `SKILL.md`, `references/**/*.md`, and `scripts/**/*.py`
- AC-7: two consecutive `python scripts/build-dist.py` runs produce the same zip sha256, and `.github/workflows/release.yml` runs `artifact-check.py --conformance references/` alongside the fixture and specs gates on both lanes

## Non-goals
- No backward-compatible migration of v2 channels, adapter files, or shipped host configuration.
- No third-party runtime dependencies and no network access from runtime scripts.
- No report file: traceability lives in artifacts, journal records, and git history.
