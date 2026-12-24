# standard-ac-label intent

Intent: standard shape task labels are free-form because intent.md declares no AC list
Verify: python scripts/artifact-check.py --fixtures fixtures/

- [ ] T1 (AC-999): pending standard task using an arbitrary AC label; verify: echo ok
- [ ] T2 (AC-42, AC-999): pending standard task reusing a label; verify: echo ok

## Review
- R1 [resolved]: labels are not resolved against a declared list in standard shape
