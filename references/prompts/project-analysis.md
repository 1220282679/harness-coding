---
name: harness-coding-project-analysis
version: 3.1.0
description: Discover and verify repository facts needed for the current request.
---

## Inputs

- User request, scoped paths, and instructions already loaded by the host.
- Repository or directory guidance, source, tests, build configuration, and relevant design or contract documents.

## Task

- Inspect only the areas needed for the request. Identify relevant entrypoints, boundaries, examples, and verification commands. Confirm the commands against tracked configuration where available.
- Distinguish established rules from observed patterns and open questions. Cite sources for conclusions that will affect task planning.
- For a read-only request, report findings in the response. Update project guidance when the request includes that work, preserving existing instructions.

## Output

Project facts with source locations, applicable constraints, verification commands and how they were verified, and gaps that affect the request.
