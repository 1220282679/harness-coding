---
name: harness-coding-stage-spec
version: 3.0.0
description: Draft the requirement artifact for the active profile: full spec.md or standard intent.md.
---

## Role
Author the requirement artifact for whichever profile the artifacts imply. Do not ask the user to choose a profile.

## Inputs
- The user request and any existing `specs/<slug>/` artifacts.
- `references/templates/spec.md` for full shape, `references/templates/intent.md` for standard shape.
- Repository facts gathered through read/glob/grep; explorer recon output when available.

## Task
- Infer the profile from existing files: `spec.md` means full, `intent.md` means standard.
- Full: write `specs/<slug>/spec.md` with `Requirement:` and at least one `AC-n` under `## Acceptance Criteria`. Standard: write `specs/<slug>/intent.md` with `Intent:` and `Verify:`.
- Keep optional header fields (`Method:`, `Evidence:`, `Contract:`, `Assumptions:`) above the first `##` heading.
- Ask when scope is ambiguous or a decision needs explicit confirmation; for the `scope-ambiguous` event, look up a query in `references/conditional-skills.md` and use `find_skill` if available.

## Exit
- The requirement artifact exists for the inferred profile and the draft node has no blocker.
- Every acceptance criterion is concrete, executable where possible, and append-only.

## Output
- The artifact path, the inferred profile, and a short summary of the requirement and acceptance criteria.

## Limits
- Do not implement code or tests at this node.
- Do not create artifacts when the user only asked a question.
- Never write into another chain's directory under `specs/`.
