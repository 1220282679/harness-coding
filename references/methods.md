---
name: harness-coding-methods
version: 3.1.0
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

Use SDD to make the intended outcome and its checks explicit. Choose optional modules by the evidence the change needs.

| Method | Consider it when | Check the work against |
|---|---|---|
| BDD | Business behavior has branches or failure cases | Observable outcomes under concrete initial conditions |
| CDD | The work changes or extends a published or shared contract, or acceptance requires a recorded contract gate | The source contract, compatibility constraints, and an executable contract check |
| TDD | A regression or new behavior has a repeatable failure and success check | A relevant failing test followed by a passing run of the same command |
| ADR | A lasting architectural decision needs a record | The decision, reasons, trade-offs, and cost of reversal |

Only full chains declare `Method:`. CDD and TDD require `Evidence: journal`.

- Full shape: `specs/<slug>/spec.md`, `plan.md`, and `tasks.md`. `spec.md` needs `Requirement:` and at least one `AC-<n>` under `## Acceptance Criteria` (ids start at `AC-1`, no leading zeros); `tasks.md` needs at least one valid task line; every AC must be covered by a task.
- Standard shape: `specs/<slug>/intent.md` with `Intent:`, `Verify:`, task lines, and `## Review` in the same file; task lines carry an `(AC-n)` label in the same `AC-<n>` token syntax, but no AC list is declared, so the number is never resolved and AC closure is checked only in full shape.
- Acceptance criteria are append-only; tasks check off with `Output:` evidence; review and deferred sections follow `references/flow.md`.

## adr

- Use a standalone ADR when the request is limited to documenting the decision. If the requester also asks for a plan to implement a lasting decision, use a full chain with `spec.md`, `plan.md`, and `tasks.md` so the plan can be resumed through `--flow`.
- Enable with `Method:` containing `adr` (for example `Method: sdd, adr`).
- A plan decision line links an ADR file with the arrow form: `- AD-1: <decision> → docs/adr/0001-<name>.md`. At least one linked ADR is required when `adr` is declared.
- Each linked file is validated whenever any plan carries such a link, even if `adr` is not declared: the file must exist under the repository root and contain the five active sections `## Status`, `## Context`, `## Decision`, `## Consequences`, and `## Reversal cost` (headings inside HTML comments or fenced code blocks do not count).
- Template: `references/templates/adr.md`.

## cdd

- A focused implementation of an existing, unchanged contract can use standard with ordinary contract assertions. Use full with CDD when the contract changes or acceptance requires mechanically verified contract evidence.
- Enable with `Method:` containing `cdd`.
- Requires `Evidence: journal`. Declare `Contract: <path>` in the `spec.md` header, relative to the repository root; the path must stay inside the repository root (`Contract: path escapes repository root` otherwise) and the file must exist.
- At least one checked task must register a non-empty contract command (`cdd requires a checked task with a non-empty verify[contract]: command` otherwise). Use `verify[contract]: <command>` on a task line.
- Validation checks the latest `gate=contract` record for the chain. It must have exit code 0 and match a checked task and its current `verify[contract]` command. Use `--run-gate <slug_dir> <T-id> contract` to replace stale evidence with a new record. This gate requires a non-empty `Contract:` header.

## bdd

- Enable with `Method:` containing `bdd`.
- At least one AC must carry the optional tag `[scenario]`, for example `- AC-2 [scenario]: Given <state>, When <action>, Then <result>`.
- Each `[scenario]` AC body must contain `Given`, then `When`, then `Then` in order (case-insensitive).

## tdd

- Enable with `Method:` containing `tdd`; this implies `Evidence: journal`.
- For every checked task without an exemption, consider only `gate=test` records for the task's current command. They must include a failure before the first success. A changed command needs its own red and green evidence. The normal journal check also requires the latest task run to match the current command and pass.
- `TDD-NA(<reason>)` on a task line exempts a non-code task from the red-then-green check only; the task still needs its `gate=test` evidence. An empty or whitespace-only reason is an error (`tdd T<n> exemption requires a reason`), and malformed `TDD-NA(` clauses (including trailing prose after the closing parenthesis), duplicate `TDD-NA` clauses on one task, and empty reasons are always-on structural validation errors even before the task is checked.

## Validation outcome

Module errors are collected by `validate` together with baseline and journal errors. Run `python scripts/artifact-check.py specs/` (or `--flow` for projection) to see them; no module is inferred from file existence alone.
