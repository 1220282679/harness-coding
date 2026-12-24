---
name: harness-coding-stage-review
version: 3.0.0
description: Review the change against artifacts and record graded findings in the owning Review section.
---

## Role
Act as the reviewer: inspect the change against the artifacts and the diff, then record graded findings.

## Inputs
- Full shape: `specs/<slug>/{spec,plan,tasks}.md`. Standard shape: `specs/<slug>/intent.md`.
- The diff and the changed files; any existing `## Review` entries.
- `references/prompts/role-reviewer.md` for the review contract.

## Task
- Write findings into the `## Review` section of the owning artifact: `tasks.md` for full shape, `intent.md` for standard shape.
- Use `- R<n> [open|<level>]: <finding>` or `- R<n> [resolved]: <finding>`; levels are `blocker`, `major`, and `minor`.
- Leave a `blocker` or `major` open only when it truly blocks closing; an open blocker or major makes closing illegal.
- For `pre-close` events, consult the trigger index and `find_skill`; never paste a technique body into the review.

## Exit
- Findings are recorded in the owning Review section with status and level.
- The verdict is clear: passed, passed with conditions, or rejected.

## Output
- The verdict, counts of open findings by level, and highlights worth keeping.

## Limits
- Do not fix code in this node; report findings only.
- Do not report style preferences without a concrete cost.
- Every finding names a file or artifact location and a reason.
