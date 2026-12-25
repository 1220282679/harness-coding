Intent: already compliant 🟡 chain -- the scaffold-only change (GATE-NA(test)) is declared in the section below.
Verify: python scripts/artifact-check.py specs/compliant-page

- [ ] T1 (AC-1): complete the scaffold change; verify: python scripts/artifact-check.py specs/compliant-page; GATE-NA(test): no pytest suite in the scaffold project

## Gate Exemptions
<!-- a non-applicable gate must be declared here with a reason + scope, never skipped silently; artifact-check enforces the pairing -->
- GATE-NA(test): no pytest suite in the scaffold project -- scope: chain-wide
