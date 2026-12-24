---
name: harness-coding
version: 3.0.0
license: MIT
description: Turn a one-line coding request into a controlled change flow. Use when the user asks for a feature, a fix, a refactor, a review, a schema change, or any on-disk change. Artifacts are inferred from what exists; quality gates and an optional evidence journal keep claims honest. Harness-agnostic; trigger proactively; ask before irreversible or architecture-level calls.
---

# harness-coding — Artifact-Driven Coding Orchestrator (v3)

Capability names only; `references/contract.md` is the source of truth for each capability and its degradation rule. Resolve capabilities at runtime from the tools visible in this session; there is no adapter layer.

## 0. Load Protocol

Read **this file only** at load. Fetch the rest when the step needs it; never re-read what is already in context.

- `references/contract.md` before the first gated `run_command` (degradation when a capability is missing)
- `references/methods.md` only when `Method:` names a module beyond `sdd`
- `references/prompts/<stage>.md` at the matching flow node; `references/flow.md` for edge cases and `--flow` / `--next` output
- `references/conditional-skills.md` index only to pick a `find_skill` query; never load it as a discipline

## 1. Default: no artifacts

Answering questions, small obvious edits, and reviews whose verdict is the deliverable need no artifact. Write plain markdown under `specs/<slug>/` only when design, review, or durable trace matters:

| Shape (inferred from files) | Artifacts | Nodes |
|-----------------------------|-----------|-------|
| `full` (`spec.md` exists) | `spec.md`, `plan.md`, `tasks.md` | draft -> plan -> execute -> review -> close |
| `standard` (`intent.md` exists) | `intent.md` only (T lines and `## Review` live inside it) | draft -> execute -> review -> close |

No artifacts is a valid default, not a missing selection. `references/flow.toml` signatures infer the shape from file existence; there is no upfront channel question.

## 2. Roles (`spawn_agent` optional; play the role inline when absent)

- **explorer**: read-only recon; its output replaces the `Background:` placeholder in `spec.md` (file:line).
- **implementer**: lands code and tests; checks off tasks with `Output:` evidence in `tasks.md` (standard: `intent.md` T lines).
- **reviewer**: reports graded findings into `## Review` (full: `tasks.md`; standard: `intent.md`). An open `blocker` or `major` makes closing illegal.

Role contracts live in `references/prompts/role-*.md`.

## 3. Gates and evidence

Gates run in fixed order: `lint`, `format`, `type`, `test` (plus `contract` when declared). Commands are project-defined and registered on the task line as `verify:` (the test gate) or `verify[<gate>]:`; never paste evidence from memory.

- `GATE-NA(<gate>)` is never a silent skip: declare `- GATE-NA(<gate>): <reason + scope>` under `## Gate Exemptions` in `spec.md` / `intent.md`; validation checks the pairing.
- Optional evidence journal: put `Evidence: journal` (and `Contract: <path>` for CDD) in the full `spec.md` header above the first `##`. Run a registered command with `python scripts/artifact-check.py --run-gate specs/<slug> T<n> <gate>`; it appends one record to `specs/<slug>/evidence.jsonl`. Only full chains can use the journal; standard `intent.md` never does.
- `head` in a journal record is trace information only, not a freshness gate.
- Validate before closing: `python scripts/artifact-check.py specs/`. Check progress with `--flow specs/<slug>` and `--next specs/<slug>`; `suggest:` lines are optional read-only hints and may be ignored.

## 4. Assumptions and safety confirmation

- Irreversible or externally visible actions, public contracts, data models, and architecture-level choices (new port, event, or table schema) need explicit user confirmation first. Everything else is the model's judgment.
- Record self-made decisions in the `Assumptions:` field of `spec.md` / `intent.md` (above the first `##`), e.g. `- A1 [confirmed]: ...` or `- A2 [unconfirmed] [risk=safety]: ...`.
- `[unconfirmed] [risk=safety]` blocks closing until confirmed. Plain `[unconfirmed]` and untagged legacy entries do not block.
- Headless or no `ask_user`: take the conservative option and record that the user could not be asked.

## 5. Conditional skills and session discipline

- Event triggers (`scope-ambiguous`, `gate-failed`, `architecture-call`, `pre-close`, and others in `references/conditional-skills.md`) may call `find_skill` with a listed query. Use the host's skill mechanism first, then `python scripts/find-skill.py "<query>"`. No match or no library means **no skill is enabled**; do not inline a technique discipline in its place.
- `web_search` is optional; cite source and time, record `not verified online` in `Assumptions:` when unavailable, and keep acceptance criteria locally executable.
- Keep context lean: one shell channel per project, never nest shells (`bash -c`, `powershell -Command`), one command per gate, read file ranges instead of dumping files, checkpoint artifacts at phase boundaries, and never write a report file. The close-out reply follows `references/templates/output-contract.md`; `python scripts/derive-report.py specs/<slug>` prints the traceable view to stdout.
