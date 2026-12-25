# malformed-clauses tasks

- [ ] T1 (AC-1): malformed gate name; verify: echo ok; GATE-NA(lint-x): reason
- [ ] T2 (AC-1): empty gate name; verify: echo ok; GATE-NA(): reason
- [ ] T3 (AC-1): malformed tdd paren; TDD-NA(unclosed; verify: echo ok
- [ ] T4 (AC-1): empty tdd reason; verify: echo ok; TDD-NA()
- [ ] T5 (AC-1): duplicate tdd clause; verify: echo ok; TDD-NA(a); TDD-NA(b)
- [ ] T6 (AC-1): gate space before paren; verify: echo ok; GATE-NA (lint): reason
- [ ] T7 (AC-1): tdd space before paren; verify: echo ok; TDD-NA (reason)
