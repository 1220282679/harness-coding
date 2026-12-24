---
name: harness-coding-task-template
version: 3.0.0
description: Task dispatch template for a single registered task in specs/{{slug}}.
---

## Task
`{{task_id}}` in `specs/{{slug}}`: {{task_description}}

## Inputs
- The owning artifacts under `specs/{{slug}}/` (full: `spec.md`, `plan.md`, `tasks.md`; standard: `intent.md`).
- The acceptance criteria cited by `{{task_id}}`, the assumptions, and the non-goals.
- Same-layer, same-shape files and tests in the repository.

## Verify
- Registered command: `{{verify}}`
- Run gates in the fixed order and record real output as `Output:` on the task line.
- If a gate cannot apply, cite the declared `GATE-NA(<gate>)` reason and scope instead of skipping silently.

## Output
- What changed, where, the real verification output summary, and any remaining risk.

## Stop
- Stop and report when the task id is missing from the owning artifact, an artifact is missing, or a required capability is unavailable.
- Stop rather than guessing when a change needs user confirmation under the safety baseline.
