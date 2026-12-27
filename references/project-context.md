---
name: harness-coding-project-context
version: 3.1.0
description: Discover and reuse stable project context across agent hosts.
---

# Project context

Reuse applicable instructions already loaded by the host. For the files in scope, look for relevant repository and directory rules, then read the project documentation, build configuration, contract definitions, tests, and comparable code as needed. Prefer references to existing guidance and verified commands. Flag conflicts and uncertainty with their source.

Use `prompts/project-analysis.md` when the user requests repository analysis or project facts are missing. Report findings with file paths or file and line references. A read-only request leaves the worktree untouched.

When the requested work includes maintaining persistent project instructions, use the host's project instruction convention and preserve existing user-authored rules. Consult `templates/agents.md` if an instruction file is needed. Record stable constraints, verified commands, and links to the source of truth. Keep change-specific plans, choices and progress in their existing artifacts. User-level instructions stay under the user's control.
