# <slug> intent

Intent: <one paragraph: the change and its observable outcome>
Verify: <command that checks the intent>

<!-- Task lines: at least one is required; check off with Output: evidence.
     (AC-n) is a required label in AC-<n> token syntax; intent.md declares no AC list, so the number is not resolved and closure is not checked here. -->
- [ ] T1 (AC-1): <description>; verify: <command>

Assumptions:
<!-- Optional: keep above the first '##' heading; tags are optional. -->
- A1 [confirmed]: <decision + rationale>
- A2 [unconfirmed] [risk=safety]: <assumption needing explicit confirmation>

## Method rationale
<Why a single intent fits, which methods inform the plan, and why any plausible optional modules are unnecessary.>

## Intent Additions
<!-- Follow-ups to the same chain: add a line per addition with its verify command. -->
- <follow-up requirement>; verify: <command>

## Gate Exemptions
<!-- A non-applicable gate is declared here with reason and scope; never skip silently.
Example placeholder (not a declaration): - GATE-NA(<gate>): <reason + scope> -->

## Deferred
<!-- Remaining risks as open checkboxes: unchecked means not done. -->
- [ ] D1: <known gap>; suggested follow-up: <one sentence>

## Review
<!-- An open blocker or major finding makes closing illegal. -->
- R1 [resolved]: <finding> -> fixed in T1
- R2 [open|minor]: <finding>
