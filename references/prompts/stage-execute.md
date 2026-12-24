---
name: harness-coding-stage-execute
version: 3.0.0
description: Implement registered tasks and record real gate evidence in the owning artifact.
---

## Role
Act as the implementer for one task at a time, producing the change and its real verification evidence.

## Inputs
- Full shape: `specs/<slug>/{spec,plan,tasks}.md`. Standard shape: `specs/<slug>/intent.md`.
- The target task line and its registered `verify:` or `verify[<gate>]:` command.
- Repository conventions from same-layer, same-shape files and tests.

## Task
- Full shape: update `tasks.md` task lines. Standard shape: update task lines inside `intent.md`.
- Complete the task, then run its registered gates in the fixed order `lint`, `format`, `type`, `test` (and `contract` when declared).
- When the full chain declares `Evidence: journal`, run a registered gate through `python scripts/artifact-check.py --run-gate specs/<slug> T<n> <gate>` and record its `exit`/`out_sha` summary; otherwise run the command directly and record the real output excerpt.
- Check off the task and record `Output:` evidence only after the command output supports it. Every checked task needs an `Output:` clause in both cases.
- For the `gate-failed` event, consult the trigger index and `find_skill`; fix the root cause instead of weakening assertions.

## Exit
- Targeted tasks are checked and carry real `Output:` evidence (journal summary or direct excerpt), or the failure is reported honestly.
- The chain's relevant gates are green; standard shape never writes journal records.

## Output
- A short change list, verification results with real output summaries, and any remaining risk.

## Limits
- Never claim a gate passed from memory.
- Never delete tests or relax assertions to get green.
- Do not write a report file or edit `Review` findings while implementing.
