# report-no-git spec

Requirement: report degrades cleanly when git is not on PATH
Method: sdd

## Acceptance Criteria
- AC-1: missing git yields the no base ref message instead of a traceback
