---
name: harness-coding-task-template
version: 3.1.0
description: Task dispatch template for a single registered task in specs/{{slug}}.
---

## Task
`{{task_id}}` in `specs/{{slug}}`: {{task_description}}

## Inputs
- The owning artifacts under `specs/{{slug}}/` (full: `spec.md`, `plan.md`, `tasks.md`; standard: `intent.md`).
- The acceptance criteria cited by `{{task_id}}`, the assumptions, and the non-goals.
- Same-layer, same-shape files and tests in the repository.
- Relevant files and constraints for this task. Name the files and summarize the applicable instructions when preparing the task.

## Verify
- Registered command: `{{verify}}`
- Run gates in the fixed order and record real output as `Output:` on the task line.
- If a gate cannot apply, cite the declared `GATE-NA(<gate>)` reason and scope instead of skipping silently.

## Output
- Before execution, fill in these five labeled lines. Use the progress update or authorized delegation instructions. This brief stays in the session.
  - **Task** — `{{task_id}}` and `{{task_description}}`
  - **Files** — paths in scope
  - **Acceptance** — cited criteria and observable results
  - **Constraints** — relevant rules, including what evidence must be preserved and what permits closing the task
  - **Verify** — exact registered command or commands
- What changed, where, the real verification output summary, and any remaining risk.

## Stop
- Stop and report when the task id is missing from the owning artifact, an artifact is missing, or a required capability is unavailable.
- Stop rather than guessing when a change needs user confirmation under the safety baseline.
