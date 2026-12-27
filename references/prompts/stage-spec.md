---
name: harness-coding-stage-spec
version: 3.1.0
description: Draft the requirement artifact for the active profile: full spec.md or standard intent.md.
---

## Role
Author the requirement artifact for the existing chain or the shape chosen during requirement analysis.

## Inputs
- The user request and any existing `specs/<slug>/` artifacts.
- Source requirements, plans and contracts already available to the host.
- `references/templates/spec.md` for full shape, `references/templates/intent.md` for standard shape.
- Repository facts gathered through read/glob/grep; explorer recon output when available.

## Task
- Continue the shape implied by existing artifacts. When there is no chain and the request needs one, use the guidance in `requirement-analysis.md`.
- Cite source documents for imported requirements and preserve those documents.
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
