---
name: harness-coding-requirement-analysis
version: 3.1.0
description: Turn the request and existing host artifacts into a scoped change and testable tasks.
---

## Inputs

- The request and any existing chain, PRD, design, issue, plan, or contract provided or found in scope.
- Relevant repository facts and verification commands.

## Task

- Identify the desired outcome, success conditions, affected interfaces and dependencies, and ambiguity that would change the work. Preserve the owning sources and cite them when mapping their requirements into a chain.
- If an existing chain applies, continue its inferred shape. For a new change, use direct work for a small or read-only request, an intent for a focused change worth tracking, or a full chain when design, multiple independently verifiable changes, or a method module needs durable trace.
- Apply the contract boundary before choosing a shape for new work. Use full with CDD when the work changes or extends a published or shared contract, or when acceptance requires a recorded contract gate. Standard can implement an already defined contract without changing it when ordinary tests suffice. Preserve the contract source and register the necessary checks in either case.
- When a lasting architectural decision comes with a requested implementation plan, use full with `Method: sdd, adr`. Draft the specification and acceptance criteria, then use the planning stage to save the approach and unchecked implementation tasks. Reuse the accepted ADR or record it if missing. Use a standalone ADR when the requested deliverable is limited to the decision record.
- Consult `references/methods.md` when a concrete need makes an optional module relevant. A focused change covered by ordinary acceptance checks can use the default SDD approach. Clarify material conflicts and ambiguities.
- In a new saved plan, include a short `## Method rationale` section in `intent.md` or `plan.md`. State why the chosen shape and methods fit the request. For any plausible module left out, state the project fact that makes it unnecessary. For example, a local behavior change can use acceptance examples and unit tests in an intent. CDD is unnecessary if no shared contract changes, and ADR is unnecessary if no lasting architecture decision is involved.
- Derive tasks from the outcomes and project structure. Attach an executable check to each task and map each full acceptance criterion to at least one task.

## Output

The chosen shape, source artifacts and traceable requirements, method rationale for a saved plan, and the next action or unresolved decision.
