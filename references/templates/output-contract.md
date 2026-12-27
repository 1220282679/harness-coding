---
name: harness-coding-template-output-contract
version: 3.1.0
description: Close-out reply contract for harness-coding v3. Structures the chat reply from artifacts plus the diff, with optional journal evidence. No report file is ever written.
---

# Output Contract (close-out reply, v3)

The close-out reply is a chat message derived from artifacts plus the diff, never from memory. Durable trace lives in `specs/<slug>/` and git; `python scripts/derive-report.py specs/<slug>` prints the on-demand traceable view to stdout only. There is no report file.

## Reply structure

Use this order; omit a section only when its shape does not apply (for example, no journal was declared).

```markdown
## Requirement
- <the requirement or intent in one or two lines>

## Change List
- <changed files or areas, derived from the diff>

## Verification Results
- <gates run, with real output summaries; deferred or exempted gates stated with their reason>

## Remaining Risks (Deferred)
- <open Deferred entries from the owning artifact, or write "none">

## Journal Evidence
- <only when spec.md declares Evidence: journal: key records or a pointer to evidence.jsonl>
```

## Evidence rules

- Every "passed" claim comes from real command output recorded for that task or run; never assert from memory.
- Exempted gates stay visible: name the gate, `GATE-NA(<gate>)`, and the declared reason and scope. A chain-wide exemption stays exempt at close; a task-scoped exemption does not replace the close-out full run.
- Review blockers and majors must be resolved before closing; remaining open risks are listed from `## Deferred`.
- For standard shape the reply is derived from `intent.md`; for full shape from `spec.md`, `plan.md`, and `tasks.md`.
- Never create a file to hold this reply.
