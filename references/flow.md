---
name: harness-coding-flow
version: 3.1.0
description: Human-readable flow conventions for harness-coding v3. Explains artifact shapes inferred from files, flow.toml node projection, --flow and --next output, the evidence journal, gates, assumptions, and close-out.
---

# Flow Conventions (v3)

`references/flow.toml` is the machine source for profiles, node order, and prompt bindings. This file explains the conventions a person or model needs when the short SKILL.md summary is not enough.

## Shapes are inferred, not chosen

There is no channel-selection question. The files that exist determine the shape:

| Files present | Shape | Nodes |
|---------------|-------|-------|
| `specs/<slug>/spec.md` | `full` | draft, plan, execute, review, close |
| `specs/<slug>/intent.md` | `standard` | draft, execute, review, close |
| neither | no artifacts | nothing to project; answer without files |

Signatures are matched in canonical order (`spec.md` before `intent.md`), so `spec.md` wins when both files happen to exist; `flow.toml` must map `full` to `["spec.md"]` and `standard` to `["intent.md"]`, and validation and projection share this precedence regardless of block order. In full shape the review and deferred sections belong to `tasks.md`; in standard shape the task lines, `## Review`, and `## Deferred` all live in `intent.md`.

Default to no artifacts for questions, tiny obvious edits, and reviews whose verdict is the deliverable. Add artifacts when a design needs review or durable trace matters; adding `spec.md` later is how a standard chain grows into a full one.

## Reading progress

`python scripts/artifact-check.py --flow specs/<slug>` projects the first node that is not yet passed:

```text
profile: full
node: execute
next: T2
prompt: references/prompts/stage-execute.md
blockers: none
suggest: none
```

- `prompt:` is the prompt bound to the current node in `flow.toml`, rendered as `references/<prompt>` (or `none`); the configured path must be relative and stay inside `references/` (conformance rejects absolute or escaping paths).
- `node:` is the current or first blocked node.
- A malformed `flow.toml` (schema not 2, empty or non-string `signatures`/`nodes`, a profile node without a predicate, a missing required `full`/`standard` profile, signatures other than `full: ["spec.md"]` / `standard: ["intent.md"]`, or profile node orders other than `full: [draft, plan, execute, review, close]` / `standard: [draft, execute, review, close]`) fails with a clean configuration error and exit code 1 instead of a traceback; conformance also rejects a reordered node list.
- Draft checks always-on header/field validity (non-empty `Requirement:`/`Intent:`/`Verify:` above the first `##` heading, unknown or empty `Method:` value, duplicate or misplaced header fields including duplicate `Requirement:`, `Approach:`, `Intent:`, and `Verify:`, malformed assumptions, duplicate assumption ids), the `## Acceptance Criteria` section (at most one heading, each AC needs a non-empty description, malformed AC-like bullets are errors), and always-on task metadata such as duplicate `verify:` clauses when `tasks.md`/`intent.md` is present; draft does not require `tasks.md` and does not check review or Deferred entries. The plan node requires `plan.md` with a non-empty, unique `Approach:` above the first `##` heading and `tasks.md` with task lines; execute checks malformed or duplicate task lines, missing descriptions, missing or empty `Output:` evidence, malformed/duplicate/unknown `verify[...]`, `Output:`, and `TDD-NA` clauses, AC closure, `GATE-NA` pairings, and journal evidence before advancing (both full and standard execute predicates run the clause checks); review blocks on open `blocker`/`major` review findings; close runs full validation, including review text, duplicate structural section headings (`Acceptance Criteria`, `Gate Exemptions`, `Review`, `Deferred`, `Intent Additions`; a duplicate `Gate Exemptions` also blocks execute), ADR links, and opt-in method modules. A required field that appears only inside a `##` section is reported as misplaced rather than accepted; an empty `Method:` value is an error (`empty 'Method:' value (omit the field for the default sdd)`), not a silent fallback to `sdd`. Header fields are matched with optional leading spaces or tabs (`  Method: cdd` is active, not ignored), and an indented header field below the first `##` heading is reported as misplaced like an unindented one. Blocker messages prefix the owning artifact path as `<slug_dir>/<file>` (for example `specs/<slug>/plan.md: missing`). An artifact that exists but cannot be read (permission or lock error) is reported as `cannot read <path>: ...` by validation, `--flow`, `--next`, `--run-gate`, and `derive-report.py` instead of being treated as empty.
- When a node is blocked, `blockers:` is a header line followed by `- <reason>` lines; `next` is `none` and the exit code is 1.
- A `close` failure lists every validation error and appends `validation failed: <n> error(s)`.
- `suggest:` is a read-only list joined by `; ` and is always the last line. It never changes the exit code; ignore it when it does not help. Current hints cover a missing `plan.md`, missing `tasks.md`, task file without task lines, missing or empty `Approach:`, and an unconfirmed safety assumption; a missing or empty `Approach:` also blocks the plan node and close.
- CLI usage errors (unknown options, extra arguments, wrong argument counts) print an `error:` line and the usage line on stderr and exit 2; validate mode accepts only positional specs directories. When an argument has no `spec.md`/`intent.md` itself, only subdirectories that contain `spec.md`/`intent.md` are validated (other subdirectories are skipped, matching `--migrate`), and a directory with no task artifacts is an error (`no task artifacts found`) instead of a vacuous PASS; a missing path prints `error: task directory not found: <path>` and an existing non-directory prints `error: not a directory: <path>` on stderr with exit 1. A slug directory passed as `.` resolves its slug from the resolved directory name, so `cd specs/<slug> && python scripts/artifact-check.py .` validates normally.

`python scripts/artifact-check.py --next specs/<slug>` answers "what can be done next?" with exactly three lines:

```text
task: T2 (AC-1, AC-3)
verify: <command or none>
open_blocking: 0
```

`open_blocking` counts `open` review items at level `blocker` or `major` in the owning artifact (`minor` does not count). A blocked projection, a missing task, or no unchecked task yields `task: none` and exit code 1. A registered-but-empty `verify[test]:` yields `verify: none`; it does not fall back to a flat `verify:`.

For a delivery check, run `python scripts/artifact-check.py --require-close specs/<slug>`. It prints the same projection as `--flow` and exits 0 only at a blocker-free `close`. It exits 1 for pending work, blockers, or unreadable or missing artifacts, and 2 for invalid arguments. The command is read-only and does not run gates.

Path handling is uniform across entrypoints. A chain directory laid out as `specs/<slug>` resolves the repository root from the parent of `specs/` for `--flow`, `--next`, `--run-gate`, and validation (including `validate .` run from inside `specs/<slug>`), so ADR links and `Contract:` paths resolve from the repository root; any other directory falls back to the current working directory. A missing path prints `error: task directory not found: <path>` and an existing non-directory prints `error: not a directory: <path>` (exit 1 for validate, `--flow`, `--next`, and derive-report; `--run-gate` exits 2 and prints the same message without the `error:` prefix). Both are distinct from an existing directory that has no artifacts, which still reports `no artifacts found ...` (or `no task artifacts found` for validate).

## Tasks, gates, and evidence

Structural second-level headings allow up to three leading spaces, spaces or tabs after the opening hashes, and optional closing hashes preceded by whitespace. The same rules apply to section boundaries, duplicate detection, and migration.

Migration reads strict UTF-8 and replaces the target atomically, preserving existing line endings. If an insertion would be hidden by a comment or fence, migration exits with an error and preserves the file. Dry runs also check that the new declarations would be visible.

Tasks are lines such as:

```text
- [ ] T1 (AC-1): <description>; verify: <command>
- [x] T2 (AC-1): <description>; verify[test]: <command>; Output: <excerpt>
```

- Fenced code blocks (backtick or tilde fences, three or more) and HTML comments are inert: examples inside them are never scanned as fields, ACs, tasks, reviews, or exemptions. An unclosed `<!--` comment stays inert through the end of the file.
- A task line carries an `(AC-n)` reference and a non-empty description (required syntax in both shapes); `- [x] T1 (AC-1):` or a tail that starts directly with a clause such as `verify:` is a validation error. The `( ... )` reference content is parsed as comma- or whitespace-separated tokens; a token that is not exactly `AC-<n>` (for example `(AC-1x)`, `(xAC-1)`, `(AC-0)`, or `(AC-01)`; ids start at 1 with no leading zeros) is reported as `has invalid AC reference` instead of being silently substring-extracted as `AC-1`. Task ids start at `T1`: a `T0` task line is a malformed task line. In full shape each reference must name an AC declared under `## Acceptance Criteria`, and every AC must be covered by at least one task. In standard shape no AC list is declared, so the number is never resolved against a declared list and AC closure is not checked, but the `(AC-<n>)` token syntax is still required. A task-like line missing that reference (for example `- [x] T2: ...`), a checkbox marker other than `[ ]`, `[x]`, or `[X]` (for example `- [y] T1 ...` or `- [] T1 ...`), a checked checkbox followed only by an AC label (for example `- [ ] (AC-1): ...`, no task id), a task line missing its checkbox marker entirely (for example `- T2 (AC-1): ...` or `- T2: ...`), a typo task id or lowercase id (`- [ ] T2x ...`, `- [ ] T-2 ...`, `- [ ] t2 ...`), a non-dash task bullet (`* [ ] T2 ...`), or a bare checkbox task line (`[ ] T2 ...`) is a validation error, never silently skipped.
- Task checkboxes accept `[x]` or `[X]` as checked; a checked uppercase task also requires `Output:` evidence.
- In full shape, acceptance criteria are collected only from the `## Acceptance Criteria` section; a missing section (or ACs placed only in another section) is a validation error. Each AC label and its description must stay on one physical line: structural whitespace in the AC bullet syntax is horizontal only, so `-` followed by a newline and `AC-1: ...` is not an AC. Each AC label needs a non-empty description (`- AC-1:` is an error). A malformed AC-like bullet mixed with valid ACs (for example `- AC-2 missing colon`, `- AC3: ...`, a typo label such as `- AC-12x: ...` / `- AC-1x: ...`, or a checkbox bullet such as `- [ ] AC-2: ...` / `- [x] AC-3: ...`) is a validation error instead of being skipped; ordinary bullets that merely start with `AC` letters (for example `- ACK timeout is 5s`) are not AC-like. AC ids start at `AC-1` with no leading zeros: `- AC-0: ...` and `- AC-01: ...` are malformed acceptance criterion lines (and `(AC-0)`/`(AC-01)` task labels are invalid AC references), so `AC-01` is never treated as an alias for `AC-1`.
- Both shapes require at least one task line (`no task lines found` otherwise).
- A checked task must carry non-empty `Output:` evidence; a checked task with no `Output:` clause is an error. An empty or whitespace-only `Output:` clause is a validation error even on an unchecked task (a checked task reports `is checked but its 'Output:' evidence is empty`, an unchecked task reports `has an empty 'Output:' clause`), as is more than one `Output:` clause on one task. Evidence is pasted command output, never memory.
- `verify[<gate>]:` registers a gate-specific command for `lint`, `format`, `type`, `build`, `test`, or `contract`. A flat `verify:` registers the `test` gate. Duplicate clauses for the same gate on one task (two flat `verify:` clauses or two `verify[<gate>]:` clauses with the same gate) are a validation error instead of first-wins. An explicit empty `verify[test]:` counts as registered with no command and never falls back. A clause-position `verify[...]` that fails that syntax (for example `verify[test: echo ok` without a closing bracket or colon) is a validation error instead of being absorbed into the task description.
- `GATE-NA(<gate>)` may exempt `lint`, `format`, `type`, `build`, or `test`, never `contract`. Declare every exemption under `## Gate Exemptions` with a reason and scope; a bullet under that section that starts with `- GATE-NA` but does not match `- GATE-NA(<gate>): <reason and scope>` is a malformed-declaration error, and validation checks the pairing both ways: every clause use needs a declaration, every declaration must be used by at least one task clause (an unused declaration is an error), and a gate may be declared only once (a duplicate declaration is an error); repeating the same `GATE-NA(<gate>)` clause on one task line is also a duplicate-clause error (`duplicate GATE-NA(<gate>) clause on T<n>`). Uses are scanned in the task body only, outside `Deferred`, `Review`, and `Intent Additions`, matching task-line scope. A non-applicable gate is never silently skipped. A clause-position `GATE-NA(...)` must be exactly `GATE-NA(<gate>)`, optionally followed by `: <note>`; empty gates, spaces before the parenthesis, non-word gates, or trailing prose without a colon (for example `GATE-NA(lint) is exempted`) are reported as malformed instead of ignored.
- Clause-position `TDD-NA(...)` syntax is checked on every task: the clause must be exactly `TDD-NA(<reason>)` (trailing prose is malformed), and malformed clauses, duplicate `TDD-NA` clauses on one task, and empty or whitespace-only reasons are validation errors for checked and unchecked tasks alike (see `methods.md` for the exemption semantics).
- `--migrate` accepts specs directories or a single slug directory (for example `--migrate specs/<slug>`) and exits 1 when a directory contains no chains; it is a legacy remediation scan: it matches `GATE-NA(<gate>)` anywhere in `tasks.md` or `intent.md` outside `Deferred`/`Review`/`Intent Additions` (including prose), adds missing declarations under the active `## Gate Exemptions` section (headings inside HTML comments or code fences are inert) while preserving each file's existing line endings (LF or CRLF), and prefers `spec.md` when both shapes exist. A use of an unknown gate cannot be migrated: it is reported as `SKIPPED unknown gate GATE-NA(<gate>)`, is not counted as an applied action or dry-run action, and makes the command exit 1. A file that cannot be read or written aborts migration with `error: cannot read <path>: ...` or `error: cannot write <path>: ...` and exit 1; a failed read never falls back to empty text, so a read error cannot overwrite the chain, and no success summary is printed after a failure. Validation itself counts only clause positions and requires declared exemptions to be used by a clause, so a prose-only `GATE-NA` mention must be turned into a task clause (or its migrated declaration removed) to pass validation; use migration only for pre-v3 chains.
- Quoted semicolons do not end a command (`python -c "import sys; print('ok')"` is one command); an unquoted `;` followed by a known clause key starts the next clause.

## Optional evidence journal

For a checked task, the latest test record must use the current registered command and have exit code 0. Comparison ignores leading and trailing whitespace. Keep existing records when a command changes and rerun the gate to append new evidence.

A full chain opts in by writing `Evidence: journal` in the `spec.md` header above the first `##` heading. Standard `intent.md` does not support the journal.

Add `Quality-Gates: strict` to the same header when every registered gate must have passing evidence. Strict mode applies to checked tasks. For each task, the latest record for the same task and gate must match its current command and exit 0. Missing records, failed latest records, changed commands and empty commands block validation and keep `--flow` at execute. While blocked, `--next` returns no task. The test gate remains required. An optional gate can be omitted or exempted through an applicable `GATE-NA` clause and declaration. A task cannot register and exempt the same gate. Existing CDD contract requirements and review blockers still apply.

Run a registered command:

```bash
python scripts/artifact-check.py --run-gate specs/<slug> T2 test
```

Preconditions: full shape, `Evidence: journal`, and a registered non-empty command for the requested gate; the `contract` gate also requires a non-empty `Contract:` header. Failures here exit 2 without running anything or writing a record; a missing task directory or a directory with neither `spec.md` nor `intent.md` is reported as its own precondition error.

The runner executes the registered command in the inferred repository root (the parent of `specs/` for a `specs/<slug>` chain; otherwise the caller's current working directory; fixture harnesses pass an explicit root to redirect into a temp copy), merges stdout and stderr, decodes UTF-8 with replacement, hashes the output, and appends one JSON object per line to `specs/<slug>/evidence.jsonl`:

```json
{"ts":"2026-12-24T06:10:03Z","slug":"v3-kernel","task":"T2","gate":"test","cmd":"python -c \"import sys; print('ok')\"","exit":0,"out_sha":"<64 lowercase hex>","head":"a1b2c3d"}
```

Exit codes: 0 when the command exit code is 0, 1 when the command fails or times out (timeout records exit 124) or when the journal record cannot be appended (an `error:` line is printed), and 2 for usage or registration errors, including a command that cannot be launched at all (for example an embedded NUL byte or a missing shell reports `error: cannot run verify command: ...` and exits 2 without writing a record). The printed line includes `out_sha` (first 12 chars) and the journal path relative to the current directory.

Validation of a journal chain requires each checked task to have a `gate=test` record whose latest exit code is 0; a checked task that registers no non-empty `test` command is reported as `T<n> is checked but registers no verify command for gate test` instead of only a missing-record error. Without strict mode, only `gate=test` records count as task evidence. CDD separately checks its contract evidence. An unreadable `evidence.jsonl` (for example a directory or permission error) is reported as an error instead of being treated as an empty journal. Schema errors are reported per line and never crash validation (parse failures say `invalid JSON`, valid non-object JSON says `expected a JSON object`, string fields are matched as whole strings so a trailing newline is invalid, `ts` must be a real UTC calendar time in `YYYY-MM-DDTHH:MM:SSZ` form so an impossible value such as `2026-13-45T99:99:99Z` reports `invalid ts`, `task` must be `T1` or higher so `T0` reports `invalid task`, and `head` must be empty or 4-40 lowercase hex characters or it reports `invalid head`); the report shows `- (invalid record: line <n>)` for bad lines and `- (journal error: <message>)` for non-line read errors such as an unreadable file, and the flow execute projection surfaces schema errors as blockers while treating bad records as absent. `head` is trace information only, not a freshness gate.

## Assumptions and confirmation

Record self-decided assumptions in the `Assumptions:` field of `spec.md` or `intent.md`, above the first `##` heading:

```text
Assumptions:
- A1: legacy untagged entry, valid and non-blocking
- A2 [confirmed]: explicit user decision or low-risk self-decision
- A3 [unconfirmed]: open question, non-blocking
- A4 [unconfirmed] [risk=safety]: safety-relevant assumption needing confirmation
```

Each `Assumptions:` block ends at the first non-empty line that is not a bullet line (`-`, `*`, or `+` bullets all work; a `*`/`+` line only counts as a bullet when followed by whitespace, end of line, or an alphanumeric character); every such block in the head region is scanned. Header fields, including `Assumptions:`, may be indented with spaces or tabs. An inline value after `Assumptions:` is parsed as the first entry of that block (so an inline `[unconfirmed] [risk=safety]` entry still blocks close), and an inline value that is not a valid assumption bullet is a validation error. Duplicate `Assumptions:` header fields and duplicate `A<n>` ids are validation errors. A bullet that is not a valid assumption line (including blank description text) is a validation error. An `[unconfirmed] [risk=safety]` entry blocks closing until confirmed; `[risk=safety]` is only valid after `[unconfirmed]`.

Confirmation itself is required before irreversible or externally visible actions, public contracts, data models, and architecture-level choices (new port, event, or table schema). Other questions are left to the model's judgment; when no user can be asked, take the conservative option and record that the user could not be asked.

## Review and close-out

Review entries live under `## Review`:

```text
- R1 [resolved]: <finding>
- R2 [open|blocker]: <finding>
- R3 [open|minor]: <finding>
```

An `open` `blocker` or `major` finding makes closing illegal; `minor` is recorded without blocking. Unknown status, a missing level, a level attached to `[resolved]` (use plain `[resolved]`), extra `|`-separated tag parts, an empty finding text after the colon, or a duplicate `R<n>` id are validation errors, and a review-like line without bracketed status — including a non-dash bullet (`* R2 ...`), a checkbox bullet (`- [ ] R2 ...`), a bare id (`R2 ...`), a typo id (`- R2x ...`), or a lowercase id (`- r2 ...`) — is a malformed-review error instead of being skipped. A duplicate `## Review` heading is a validation error too.

Before closing, run `python scripts/artifact-check.py specs/` and re-run the full gate set for any code change. Validate covers the baseline artifact rules, the journal evidence rules when declared, ADR link files, and opt-in method modules. Then derive the reply from artifacts plus the diff using `references/templates/output-contract.md`. No report file is written; `python scripts/derive-report.py specs/<slug>` prints the traceable view to stdout on demand, using the same `spec.md`-over-`intent.md` precedence as validation, and exits 1 when the directory has neither `spec.md` nor `intent.md`.

## Continuation and naming

- The slug is the requirement's short kebab-case name; one directory `specs/<slug>/` per chain.
- A follow-up on the same topic appends task lines (and updates artifacts) under the same slug; a new or unrelated task starts a new slug. Never append into another chain's directory.
- Checkpoint artifacts at phase boundaries so a fresh session can resume from `tasks.md` or `intent.md` alone.
- Adding new acceptance criteria is append-only: add a new AC and re-point tasks; never rewrite an existing AC silently.
