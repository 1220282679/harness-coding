# harness-coding

[简体中文](README.zh-CN.md) · **English**

**Give your coding agent a way to turn project requirements into tasks and verify what it delivers.**

harness-coding is a Skill you install in an agent host. It uses existing project rules, requirements, designs, API contracts, and source code to scope the work. The agent can handle simple changes directly and save specifications, plans, and tasks for larger changes so work can resume in a later session.

[Download v3.1.0](https://github.com/1220282679/harness-coding/releases/tag/v3.1.0) · [Skill entry point](SKILL.md) · [Behavior evaluations](evals/README.md) · [Changelog](CHANGELOG.md) · [MIT License](LICENSE)

## Quick start

The runtime scripts require Python 3.11 or later and use only the standard library. The host reads the Skill, manages file access, and runs commands.

1. Download and extract `harness-coding-v3.1.0.zip` from the release page.
2. Copy or link the `harness-coding` directory into your host's skill directory. For a project using the shared skill directory, the entry point is `.agents/skills/harness-coding/SKILL.md`.
3. Start a new session in the target project and try this request.

> Use harness-coding to analyze this project. Describe the main modules, existing tests, and commands for verifying changes. Keep the analysis read-only.

To build from source, run these commands in the repository root and install the resulting `dist/harness-coding/` directory.

```bash
python scripts/build-dist.py
python scripts/build-dist.py --check
```

The first command creates the installation directory and a reproducible ZIP. The second checks that both match the source files without writing to disk.

### Installation paths

Check your host configuration for the actual paths. Use a project-level installation to try the Skill in one repository or a user-level installation to use it across projects.

| Host or convention | Project-level path | User-level path |
| --- | --- | --- |
| Shared skill directory | `.agents/skills/` | `~/.agents/skills/` |
| Codex | `.codex/skills/` | `~/.codex/skills/` |
| Claude Code | `.claude/skills/` | `~/.claude/skills/` |
| OpenCode | `.opencode/skills/` | `~/.opencode/skills/` |
| WorkBuddy | `.workbuddy/skills/` | `~/.workbuddy/skills/` |

The host controls file access and command approvals. Use the actual installation path when configuring permissions. Review the registered command and its scope before using `--run-gate` to run it.

## Example requests

| Scenario | Request for the agent |
| --- | --- |
| Take over an existing project | Trace the data flow in the order module. Point out the key files and the behaviors covered by existing tests. |
| Break down existing requirements | Use the PRD and OpenAPI spec to break down order search into tasks. List conflicts and open questions, then save the plan. |
| Fix a bug | Submitting an order twice creates two records. Write a test that reproduces the issue, fix it, and rerun the test. |
| Record an architecture decision | Compare two cache invalidation approaches. Once we agree on one, save an ADR and an implementation plan. |
| Resume work in a new session | Continue `specs/order-search/`. Check the previous progress, then run the next task and its verification. |
| Review delivery readiness | Check the acceptance criteria, test evidence, and open review findings. Determine whether the work can be closed. |

For read-only analysis, the agent can report its findings directly. To maintain a project-level `AGENTS.md`, ask the agent to record verified build commands, test entry points, and lasting constraints while preserving existing rules. Progress on an individual request belongs in its task directory. See the [project context rules](references/project-context.md).

## How the workflow is chosen

The agent starts with the material and tasks already available in the host. It chooses how to record new work based on scope and traceability. Later sessions derive the current stage from the files in `specs/<slug>/`.

| Mode | When to use it | What gets saved |
| --- | --- | --- |
| Direct | Questions, small edits, and reviews that only need a verdict | A response or changes to the relevant files |
| Standard | A single objective with tasks and verification to track | `intent.md` with the intent, commands, tasks, and review |
| Full | Multiple acceptance criteria, cross-module design, or a separate review stage | `spec.md`, `plan.md`, and `tasks.md`, with decision records and verification logs as needed |

For example, when adding a filter to order search, the agent first checks the existing API definition and empty-result behavior. If the public contract needs to change, the Full spec can declare CDD, register a contract check, and map each acceptance criterion to an implementation task.

### Engineering methods

Specification-driven development (SDD) is the foundation. A Full spec can combine the following methods through its `Method:` field. See the [method rules](references/methods.md).

| Method | Purpose |
| --- | --- |
| BDD · Behavior-driven development | Describe business scenarios and edge cases with Given / When / Then |
| CDD · Contract-driven development | Link the interface contract and verify that the implementation follows it |
| TDD · Test-driven development | Record a failing test before the fix and a passing test afterward |
| ADR · Architecture decision record | Record the decision context, options, trade-offs, and consequences |

### Prompts and resuming work

[SKILL.md](SKILL.md) defines the core rules. The [flow configuration](references/flow.toml) maps stages to [prompts](references/prompts/). When resuming work, the agent uses `--flow` to read the current stage and blockers, then loads the corresponding instructions. Before execution, it follows the [task template](references/prompts/task.template.md) to state the task, affected files, acceptance criteria, constraints, and verification commands.

## Common commands

Run these examples from the target project root. They assume the Skill is installed under `.agents/skills/harness-coding/` and the existing work is recorded in `specs/order-search/`. Adjust both paths for your project. When developing this repository, use the scripts directly under `scripts/`.

```bash
# Validate the specification and task records
python .agents/skills/harness-coding/scripts/artifact-check.py specs/order-search/

# Show the current stage, next task, and blockers
python .agents/skills/harness-coding/scripts/artifact-check.py --flow specs/order-search/
python .agents/skills/harness-coding/scripts/artifact-check.py --next specs/order-search/

# Check delivery readiness and print a report on demand
python .agents/skills/harness-coding/scripts/artifact-check.py --require-close specs/order-search/
python .agents/skills/harness-coding/scripts/derive-report.py specs/order-search/
```

Ordinary validation allows pending tasks. `--flow` and `--next` only read progress. `--require-close` returns `0` when the workflow reaches `close` with no blockers. Open major review findings and unconfirmed safety assumptions can prevent closure.

### Quality gates and evidence

Register a test command with `verify:` on the task line. Use fields such as `verify[lint]:` for other checks. Gates run in this order when applicable: lint, format, type, build, test, and contract. Record the reason and scope for each exemption under `## Gate Exemptions`.

For traceable verification, add these fields before the first level-two heading in the Full `spec.md`.

```text
Evidence: journal
Quality-Gates: strict
```

The following command runs the registered test for T1 and appends the result to `evidence.jsonl` in the work directory. Strict mode requires matching passing evidence for the test and other registered checks on each completed task.

```bash
python .agents/skills/harness-coding/scripts/artifact-check.py --run-gate specs/order-search/ T1 test
```

For legacy work, preview gate exemption changes with `artifact-check.py --migrate specs/ --dry-run`. Review the preview, then remove `--dry-run` to apply the changes. Use `find-skill.py "<query>"` to find other available skills. See the [workflow and evidence rules](references/flow.md).

## Repository layout

| Path | Contents |
| --- | --- |
| [SKILL.md](SKILL.md) | Skill entry point and rules for loading instructions on demand |
| [references/](references/) | Capability contract, workflow configuration, methods, prompts, and templates |
| [scripts/](scripts/) | Three runtime entry points, the Python core, and build and release tools |
| [fixtures/](fixtures/) and [tests/](tests/) | Regression fixtures and unit tests |
| [evals/](evals/) | Independent session runners, scoring criteria, and historical results |
| [docs/](docs/) | Architecture decisions and maintenance plans |
| `specs/` | Work records created as needed in the project |
| `dist/` | Local build artifacts and evaluation output |

The installation bundle contains `SKILL.md`, `LICENSE`, `references/`, the three runtime entry points, and the Python modules under `scripts/hc/`. Development tools and evaluation materials live in the source repository.

## Development and verification

The release workflow uses Python 3.12. Run these commands from the repository root. Development dependencies are pinned in [requirements-dev.txt](requirements-dev.txt).

```bash
python -m pip install -r requirements-dev.txt
ruff check scripts/ --isolated --target-version py311 --select E,F,W,UP,B,SIM,RUF --line-length 120
ruff format --check scripts/ --isolated --target-version py311 --line-length 120
mypy --strict scripts/
python -m unittest discover -s tests
python scripts/artifact-check.py --fixtures fixtures/
python scripts/artifact-check.py --migrate-fixtures fixtures/migrate/
python scripts/find-skill.py --fixtures fixtures/skills/
python scripts/artifact-check.py --conformance references/
python scripts/build-dist.py
python scripts/build-dist.py --check
```

If `specs/` contains work records, also run `python scripts/artifact-check.py specs/`. See the [behavior evaluation guide](evals/README.md) for independent session commands and results.
