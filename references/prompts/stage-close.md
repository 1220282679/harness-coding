---
name: harness-coding-stage-close
version: 3.1.0
description: Validate the chain, confirm no blocking findings remain, and deliver the close-out reply.
---

## Role
Close the chain only after validation passes and the reply can be derived from artifacts plus the diff.

## Inputs
- The owning artifacts for the inferred profile and any journal records.
- `python scripts/artifact-check.py specs/` output and the latest gate results.
- `references/templates/output-contract.md` for the reply shape.

## Task
- Run `python scripts/artifact-check.py specs/<slug>` (or the repository specs directory) and resolve every validation error.
- Confirm no `open` review item at level `blocker` or `major` remains, and that every checked task has `Output:` evidence.
- Re-run the full gate set for code changes; do not rely on an earlier affected-subset run.
- Derive the close-out reply from artifacts plus the diff using the output contract.

## Exit
- Validation is green and the reply contains real evidence and remaining risks.
- Any unresolved risk is recorded under `## Deferred` and stated in the reply.

## Output
- The close-out reply per `references/templates/output-contract.md`, including journal evidence when the full spec declares it.

## Limits
- Never write a report file; `derive-report.py` prints to stdout only.
- Never hide a failing gate or a validation error.
- Do not claim a pass that is not backed by command output.
