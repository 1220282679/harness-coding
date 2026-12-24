---
name: harness-coding-stage-plan
version: 3.0.0
description: Write plan.md and tasks.md for a full-shaped chain.
---

## Role
Turn an accepted full `spec.md` into an approach, optional ADR links, and a task breakdown that closes every AC.

## Inputs
- `specs/<slug>/spec.md` with its acceptance criteria and assumptions.
- `references/templates/plan.md` and `references/templates/tasks.md`.
- Existing repository conventions and same-layer examples.

## Task
- Write `specs/<slug>/plan.md` with an `Approach:` line describing the architecture and key trade-offs.
- Write `specs/<slug>/tasks.md` with at least one task line per planned change; each task references known AC ids.
- Register a `verify:` command or a gate-specific `verify[<gate>]:` command on each task; add `Output:` only when a task is checked.
- When `Method:` includes `adr`, link at least one ADR file in an `- AD-n:` line using the arrow form shown in the plan template.
- For the `architecture-call` event, consult the trigger index and `find_skill`; record any confirmed decision in the plan.

## Exit
- Both `plan.md` and `tasks.md` exist, and `tasks.md` contains at least one valid task line.
- Every AC is covered by at least one task.

## Output
- The two artifact paths and a brief summary of the approach and task split.

## Limits
- Do not implement code in this node.
- Do not invent AC ids that are absent from `spec.md`.
- Do not claim that a quality gate passed; gates run during execution.
