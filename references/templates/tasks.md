# <slug> tasks

<!-- Optional syntax:
  verify[<gate>]: <cmd>  registers a gate-specific command (lint, format, type, build, test, contract);
                         flat verify: <cmd> is the test gate.
  An explicit empty verify[test]: counts as registered with no command and does not fall back.
  TDD-NA(<reason>) on a non-code task exempts red-then-green only, not the test record. -->
- [ ] T1 (AC-1): <description>; verify: <command>
- [x] T2 (AC-1): <description>; verify[test]: <command>; Output: <key output excerpt>

## Deferred
<!-- Remaining risks as open checkboxes: unchecked = not done. -->
- [ ] D1: <known gap>; suggested follow-up: <one sentence>

## Review
<!-- An open blocker or major finding makes closing illegal. -->
- R1 [resolved]: <finding> -> fixed in T2
- R2 [open|minor]: <finding>
