Intent: partially migrated 🟡 chain -- lint is declared below, format is still inline (GATE-NA(format)).
Verify: python scripts/artifact-check.py specs/partial-page

- [ ] T1 (AC-1): complete the scaffold change; verify: python scripts/artifact-check.py specs/partial-page; GATE-NA(lint): no lint configured in the scaffold project; GATE-NA(format): no formatter configured in the scaffold project

## Gate Exemptions
<!-- a non-applicable gate must be declared here with a reason + scope, never skipped silently; artifact-check enforces the pairing -->
- GATE-NA(lint): no lint configured in the scaffold project -- scope: chain-wide
