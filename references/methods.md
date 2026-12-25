---
name: harness-coding-methods
version: 3.0.0
description: Method modules for harness-coding v3. The default sdd core uses full spec/plan/tasks or a single intent file; optional adr, cdd, bdd, and tdd modules activate only when declared in the Method header of a full spec.md. Read only when a module other than sdd is named or being considered.
---

# Method Modules (v3)

The methodology core is `sdd`. Modules are opt-in and mechanical: they activate only when the full `spec.md` header declares `Method:` with the module name. The `standard` shape (`intent.md`) does not support `Method:`; use full shape to declare modules. In standard shape the header is reported as unsupported and no method module runs (`cdd`/`tdd`/etc. module errors are not added).

Header syntax (above the first `##` heading in `spec.md`; optional leading spaces or tabs before a field name are ignored):

```text
Method: sdd, adr, cdd, bdd, tdd
Evidence: journal
Contract: docs/contracts/openapi.yaml
```

`Method:` values are comma- or space-separated and must come from `sdd`, `adr`, `cdd`, `bdd`, `tdd`. An absent `Method:` means `sdd`; an empty `Method:` value is a validation error (`empty 'Method:' value (omit the field for the default sdd)`) rather than a silent fallback. An unknown value is always a validation error (`unknown Method: <value>`). An undeclared module's syntax is ignored rather than rejected, except always-on checks noted below.

## sdd core

- Full shape: `specs/<slug>/spec.md`, `plan.md`, and `tasks.md`. `spec.md` needs `Requirement:` and at least one `AC-<n>` under `## Acceptance Criteria` (ids start at `AC-1`, no leading zeros); `tasks.md` needs at least one valid task line; every AC must be covered by a task.
- Standard shape: `specs/<slug>/intent.md` with `Intent:`, `Verify:`, task lines, and `## Review` in the same file; task lines carry an `(AC-n)` label in the same `AC-<n>` token syntax, but no AC list is declared, so the number is never resolved and AC closure is checked only in full shape.
- Acceptance criteria are append-only; tasks check off with `Output:` evidence; review and deferred sections follow `references/flow.md`.

## adr

- Enable with `Method:` containing `adr` (for example `Method: sdd, adr`).
- A plan decision line links an ADR file with the arrow form: `- AD-1: <decision> → docs/adr/0001-<name>.md`. At least one linked ADR is required when `adr` is declared.
- Each linked file is validated whenever any plan carries such a link, even if `adr` is not declared: the file must exist under the repository root and contain the five active sections `## Status`, `## Context`, `## Decision`, `## Consequences`, and `## Reversal cost` (headings inside HTML comments or fenced code blocks do not count).
- Template: `references/templates/adr.md`.

## cdd

- Enable with `Method:` containing `cdd`.
- Requires `Evidence: journal`. Declare `Contract: <path>` in the `spec.md` header, relative to the repository root; the path must stay inside the repository root (`Contract: path escapes repository root` otherwise) and the file must exist.
- At least one checked task must register a non-empty contract command (`cdd requires a checked task with a non-empty verify[contract]: command` otherwise). Use `verify[contract]: <command>` on a task line.
- Validation requires the latest journal record with `gate=contract` to have exit code 0 (`contract gate not green` otherwise). Use `--run-gate <slug_dir> <T-id> contract` to produce it; that gate also requires a non-empty `Contract:` header.

## bdd

- Enable with `Method:` containing `bdd`.
- At least one AC must carry the optional tag `[scenario]`, for example `- AC-2 [scenario]: Given <state>, When <action>, Then <result>`.
- Each `[scenario]` AC body must contain `Given`, then `When`, then `Then` in order (case-insensitive).

## tdd

- Enable with `Method:` containing `tdd`; this implies `Evidence: journal`.
- For every checked task without an exemption, journal records with `gate=test` must include a failing record (exit not 0) before the first passing record (exit 0). If the task has no passing record at all, the module reports `tdd T<n> has no green test record`; if the first passing record has no earlier failure, it reports `tdd T<n> has no failing test record before green`.
- `TDD-NA(<reason>)` on a task line exempts a non-code task from the red-then-green check only; the task still needs its `gate=test` evidence. An empty or whitespace-only reason is an error (`tdd T<n> exemption requires a reason`), and malformed `TDD-NA(` clauses (including trailing prose after the closing parenthesis), duplicate `TDD-NA` clauses on one task, and empty reasons are always-on structural validation errors even before the task is checked.

## Validation outcome

Module errors are collected by `validate` together with baseline and journal errors. Run `python scripts/artifact-check.py specs/` (or `--flow` for projection) to see them; no module is inferred from file existence alone.
