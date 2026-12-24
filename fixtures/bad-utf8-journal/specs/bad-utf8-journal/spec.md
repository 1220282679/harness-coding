# bad-utf8-journal spec

Requirement: malformed UTF-8 evidence is reported per line, never a traceback
Evidence: journal
Method: sdd

## Acceptance Criteria
- AC-1: invalid bytes are reported as an invalid record
