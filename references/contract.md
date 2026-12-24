---
name: harness-coding-contract
version: 3.0.0
description: Capability contract for harness-coding v3. Defines the 7 required and 5 optional capabilities, command and approval discipline, and degradation rules. Resolve every capability at runtime against the tools visible in the live session; there is no adapter layer and no stored host table.
---

# Capability Contract (v3)

This is the single interface between `harness-coding` and any host harness. The skill body refers only to capability names, never to concrete tools, CLIs, or frameworks.

Resolution is runtime-first: the tools visible in the current session are the only authority for what a capability maps to. If a capability name has no direct tool, use its semantic equivalent and record any deviation in `Assumptions:` or the task `Output:`. No repository file maps hosts to tools.

## Required capabilities (7)

| Capability | Meaning |
|------------|---------|
| `read` | Read a file's content (or a line range). |
| `write` | Create or overwrite a file; read an existing file before overwriting it. |
| `edit` | Exact replacement; the old text must match uniquely, otherwise report and narrow the context. |
| `glob` | Pattern-match file paths. |
| `grep` | Content search returning file:line matches. |
| `run_command` | Run a shell command with captured output and exit code. The only channel for quality gates and `--run-gate`. |
| `ask_user` | Batch question primitive: present mutually exclusive options, recommended first. Used only when a decision needs the user. |

Required capabilities are not degradable by substitution beyond the equivalents in the table below; if no equivalent exists, reply with `unsupported capabilities: <name>` and stop.

## Optional capabilities (5)

| Capability | Meaning |
|------------|---------|
| `spawn_agent` | Spawn a sub-agent for the explorer, implementer, or reviewer role and collect its report. |
| `create_branch` | Create an isolated branch or worktree for the change. |
| `check_command` | Probe whether a command exists before using it. |
| `find_skill` | Discover a conditional skill by query: use the host's native skill mechanism first, then `python scripts/find-skill.py "<query>"`. |
| `web_search` | Look up external facts the repository cannot answer. |

## Command and approval discipline

- One gate entrypoint per project. Pick the shell channel for the project once and use it consistently (on Windows do not mix Bash and PowerShell spellings).
- Preauthorize the three scripts once in the user's own host configuration: `python scripts/artifact-check.py*`, `python scripts/derive-report.py*`, and `python scripts/find-skill.py*`. The repository ships no host configuration file.
- Never nest shells (`bash -c "..."`, `powershell -Command "..."`): each nesting starts a new approval prefix.
- Do not repeat encoding, error-policy, `cd`, or export preamble on every call; one command, one job.
- Run gate commands through `run_command` with the command registered on the task line. Do not retype or invent one-off commands.

## Degradation rules

Every optional capability degrades without blocking the flow; recorded annotations belong in `Assumptions:` or the affected task's `Output:`.

| Missing capability | Behavior | Annotation |
|--------------------|----------|------------|
| `read`, `write`, `edit`, `glob`, `grep` | Use shell equivalents (`cat`, heredoc, patch, find, grep); `edit` keeps the unique-match rule. If all are missing, stop. | `unsupported capabilities: <name>` when no equivalent exists |
| `run_command` | Stop: the gate channel is unavailable. | `unsupported capabilities: run_command` |
| `ask_user` | Batch questions when possible; if headless, decide conservatively. | `unable to ask the user; decided on the conservative option` |
| `spawn_agent` | Play the role inline, serially. | `no sub-agent, inline execution` |
| `create_branch` | Work in the main workspace. | `not isolated (no branch capability)` |
| `check_command` | Treat as unavailable and probe through `run_command` if needed. | none |
| `find_skill` | Use the host's skill mechanism first; if library is absent, use none. If a query has no hit or no skill is installed, do not enable a skill. | `skill library unavailable` when no library exists |
| `web_search` | Do not go online. | `not verified online` |

## Artifacts as state

There is no report-writing capability and no report file. Task state lives in plain markdown artifacts under `specs/<slug>/` (`spec.md`, `plan.md`, `tasks.md`, or the single-file `intent.md`); optional evidence lives in `evidence.jsonl` written only by `--run-gate`. History lives in git, and the close-out reply is derived from artifacts plus the diff. `python scripts/derive-report.py specs/<slug>` prints the traceable view to stdout only.
