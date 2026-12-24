# v3-kernel plan

Approach: Replace the v2 script spread with a layered stdlib package `scripts/hc/`. Thin entrypoints call `hc.check`; `check` composes `validate`, `flow`, `gates`, `conformance`, `report`, and `skills`; those depend on `artifacts` and `journal` (mutually independent); `grammar` is the single syntax source with no I/O. Shape is inferred from existing files via `references/flow.toml`, journal evidence is opt-in append-only JSONL, and method modules activate only through the `Method:` header. Old fixtures and historical chains remain the regression baseline so the rewrite is provable.

## Architecture decisions
- AD-1: adopt a layered stdlib kernel package under `scripts/hc/` with `grammar` as the sole regex/field source and opt-in journal/modules (confirmed in plan review R1-R10) → docs/adr/0001-stdlib-kernel-package.md

Task breakdown: see tasks.md
