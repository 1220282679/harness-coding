# ADR 0001: Stdlib kernel package for harness-coding v3

## Status
Accepted (2026-12-24)

## Context
v2.5.0 spread behavior across monolithic scripts, a reference adapter layer, shipped host configs, and long reference prose. Session replay showed fixed prompt prefix and approval churn dominated cost, while syntax rules were duplicated between scripts and docs. The rebuild needed one authority for syntax and validation, data-driven flow nodes, optional gate evidence without a report file, and opt-in method modules that could not affect chains that did not declare them.

## Decision
Implement `scripts/hc/` as an import-only standard-library package with one-way dependencies: thin entrypoints and `check` compose `validate`, `flow`, `gates`, `conformance`, `report`, and `skills`; those depend on `artifacts` and `journal`; both depend only on `grammar`. Declare profiles, node order, and prompt bindings in `references/flow.toml`. Make `Evidence: journal` and `Method:` modules opt-in header fields above the first `##` heading. Keep exactly three runtime entrypoints and no adapter layer or shipped host configuration.

## Consequences
Shape inference, flow projection, and evidence checks become mechanical and testable through fixtures; legacy v2 chains migrate explicitly, and the fixture suites were updated to the v3 shape so they keep passing. Adding a syntax rule means editing `grammar.py` first, and new flow nodes require `flow.toml` plus `PREDICATES` entries enforced by conformance. Editing markdown cannot silently change parsing semantics.

## Reversal cost
Medium: reverting to per-script logic would mean rewriting the three entrypoints, deleting `scripts/hc/`, and restoring the v2 references and adapter tree from git history; the committed `specs/` chains and fixtures would need revalidation under the old validators. The `evidence.jsonl` records are plain data and portable regardless of implementation.
