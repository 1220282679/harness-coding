---
name: harness-coding-changelog
description: Release history for the harness-coding skill. Covers the v2 artifact-driven rewrite (SDD), the dispatch-protocol hardening, the quality-gate scenario-adaptation pass (Gate N/A, incremental gates, coverage source, characterization baseline), the v2.5 session-discipline pass derived from measured cache-hit data, and the v3.0.0 kernel-driven rebuild (flow.toml projection, opt-in evidence journal, method modules, prompts).
---

# Changelog

> **发布策略**（2026-11-17 起采用批量发布制）：版本 = 发布动作，不是变更动作（1 version = N chains）。日常变更只 commit + 全量门禁，latest 滚动 Release 由 CI 自动覆盖；CHANGELOG 在发布时一次性汇总，每条变更一行，根因长叙述见 `specs/` 各链的 tasks 证据与 Review 区。

## v3.1.0

发布时的内核规格与验收记录可在 `v3.1.0` 标签下的 `specs/v3-kernel/` 查阅。

### Added

- Project context and requirement analysis prompts derive tasks from existing host artifacts. Project instructions can be maintained on request.
- Execute-stage handoff projects the chain, loads the stage prompt, and prepares the five-field task brief before verification.
- Full Journal chains can opt into `Quality-Gates: strict` to require passing evidence for each registered gate on checked tasks. The gate list also supports `build`.
- `artifact-check.py --require-close` provides a read-only delivery status check for CI and automation.
- Independent Codex evaluations cover implicit activation and V1–V16 engineering scenarios.

### Fixed

- Journal appends preserve previous records. Evidence checks enforce matching commands for test, contract and TDD records under their respective rules.
- Legacy exemption migration preserves source bytes on failure. Reports resolve the artifact repository when deriving Git changes.
- Review blockers are detected across supported Markdown heading forms. Saved architectural implementation plans include a resumable Full chain and linked ADR.
- Rolling CI release handling avoids publishing superseded builds.

## v3.0.0 — 2026-12-24

Breaking rebuild of `main` from the v2.5.0 baseline into a stdlib, kernel-driven harness (C0 to C5). v2-era artifacts require migration: v3 collects ACs only from the canonical `## Acceptance Criteria` section and requires task lines in both profiles; the old channel model, adapter layer, and host config files are gone.

### Added

- **stdlib kernel package `scripts/hc/`**: grammar, artifacts, journal, modules, validate, flow, gates, conformance, report, skills, check. Runtime remains pure standard library; Python 3.11+ for `tomllib`.
- **`references/flow.toml` + projection**: profiles infer shape from `signatures` (`spec.md` full, `intent.md` standard); `--flow` reports node, next, blockers, and read-only `suggest:`; `--next` reports task, verify, and open blocking count. No upfront channel question.
- **Opt-in evidence journal**: full `spec.md` may declare `Evidence: journal`; `--run-gate` executes the registered task command and appends an 8-field JSON line to `evidence.jsonl`. Journal schema errors report per line, never crash validation, and render placeholder lines in the report.
- **Opt-in method modules** (`Method:` in full `spec.md`): `adr` (linked five-section ADR files), `cdd` (`Contract:` file + green `gate=contract` record), `bdd` (`[scenario]` AC with Given/When/Then), `tdd` (failing test record before the first green, with `TDD-NA(<reason>)` exemption).
- **Assumptions safety baseline**: `Assumptions:` header entries accept optional `[confirmed]` / `[unconfirmed]` and `[risk=safety]` tags; an unconfirmed safety assumption blocks closing. Always-on header validation rejects misplaced header fields, unknown `Method`, unknown `verify[<gate>]`, and unsupported headers in `intent.md`.
- **Structure conformance**: `--conformance references/` runs 7 checks covering SKILL.md length, flow.toml and predicate keys, prompt frontmatter and required sections, section-sign count, templates, capability contract, and conditional-skill index constraints.
- **Fixtures**: 18 new fixtures (flow, journal, runner, method modules, assumptions) alongside the old fixtures updated to the v3 shape; total 35, plus a `duplicates` fixture added by the post-rebuild scan fix (total 36).
- **Dogfood chain `specs/v3-kernel`**: the v3.0.0 rebuild recorded as a full chain (`Method: sdd, adr, cdd, bdd`, `Evidence: journal`) with ADR `docs/adr/0001-stdlib-kernel-package.md` and real `--run-gate` records in `evidence.jsonl`.

### Changed

- **Rewrote `references/`**: `contract.md` (capability contract + degradation + command/approval discipline), `flow.md`, `methods.md`, `conditional-skills.md` (read-only trigger index, no technique body), 9 prompt files under `prompts/`, and templates including `adr.md`.
- **Rewrote `SKILL.md` (<=90 lines, version 3.0.0), `README.md`, and the release workflow** (adds conformance to the gates step); renamed capability contract from `capability-contract.md`.
- **Removed the adapter layer and shipped host configs**: no `references/adapters/`, no `.claude/settings.json`, no `opencode.json`; README only provides self-configured preauthorization examples.
- **Validation and reporting unified**: `validate.py` is the single full-validation combiner shared by `check` and `flow.close`; `derive-report.py` gets a fifth Journal Evidence section only when the spec declares the journal.

### Fixed in review (R10)

- Quote-aware verify command parsing, explicit empty `verify[test]:` no longer falls back, `contract` gate requires a non-empty `Contract:` header, `--run-gate` prints a relative journal path, and `--run-gate` timeouts clean up the process tree on POSIX and Windows.
- Journal records validate 8 required fields and types; report renders invalid lines as placeholders; flow skips bad records without crashing.
- `--next` output fixed to three lines with `open_blocking` counting only blockers and majors and `verify: none` when no command is registered.
- Conformance uses word-boundary matching after stripping comments and code blocks, verifies `signatures` are valid profile files, and checks `PREDICATES` and prompt tables both ways.

### Fixed after the post-rebuild scan

- **Direct slug validation**: `artifact-check.py specs/<slug>` now validates the chain instead of reporting a vacuous PASS from an empty task directory scan.
- **Clause-scoped evidence and exemptions**: `Output:`, `GATE-NA(...)`, and `TDD-NA(...)` only count as clauses, never as prose in a description or verify command; `GATE-NA` declarations are scoped to `## Gate Exemptions`, require a non-empty reason/scope, and reject unknown gates.
- **Inert examples and headers**: fenced code blocks and HTML comments are stripped before AC, task, review, requirement/intent/approach, and assumption scans; commented headers can no longer satisfy validation or hide suggestions.
- **Strict identities and quotes**: duplicate AC, task, and header field declarations now error; apostrophes in a task description no longer swallow the following `verify:` clause.
- **Regression coverage**: existing fixtures now exercise prose-only `Output:`/`GATE-NA`/`TDD-NA`, fenced examples, out-of-section declarations, and apostrophes; `fixtures/duplicates` covers duplicate IDs and header fields.
- **Second scan pass (remaining items 8-19)**: standard chains now require at least one task line (`templates/intent.md` ships a row); BDD keywords use whole-word matching; `[risk=safety]` in assumption rationale is treated as prose; cdd rejects a `Contract:` path outside the repository root and requires a checked task with a non-empty `verify[contract]:` command; `--flow` prints the bound `prompt:`; conformance requires both `full` and `standard` profiles and rejects duplicate signatures. Project-level skill discovery and installer hints include `.workbuddy/skills`; `stage-execute.md` requires `Output:` whether or not the journal is declared; `flow.md` states that `--run-gate` runs in the caller's current working directory; fixture journal heads use short-sha values and release-workflow comments no longer name removed chains.
- **Coverage for the second scan**: 15 new fixtures cover `--next` three-line output and exit codes (task, done, standard, blocked), report invalid-line placeholders, journal schema errors, direct-slug CLI validation, `--migrate --dry-run` (files unchanged), and negative conformance (`conformance-bad`); the release workflow builds twice and compares zip sha256 digests.

### Fixed after the third scan (items 1-8)

- **Compatibility claims reconciled**: CHANGELOG, `docs/adr/0001-stdlib-kernel-package.md`, and `specs/v3-kernel` now state that v2-era fixtures were updated to the v3 shape and legacy chains are migrated explicitly, instead of claiming old artifacts pass unchanged.
- **AC section scoping**: acceptance criteria are collected only from `## Acceptance Criteria`; a missing section or ACs placed only in other sections (for example `## Non-goals`) now fails validation. All fixture specs were moved to the canonical heading.
- **Assumptions validation**: every head-region `Assumptions:` block is scanned; duplicate `Assumptions:` header fields and duplicate `A<n>` ids now error while safety confirmation still blocks only close.
- **Decoding and config errors**: artifact, journal, report, ADR, and conformance reads decode invalid UTF-8 with replacement instead of tracing back; malformed or unreadable `flow.toml` raises `FlowConfigError`, which `--flow` and `--next` report cleanly.
- **Earlier projection errors**: `--flow` and `--next` now surface header/field and AC-section errors at the draft node and malformed tasks, missing `Output:`, AC closure, and `GATE-NA` pairing errors at execute instead of hiding them until close.
- **Migration consistency**: `--migrate` prefers `spec.md` over `intent.md` when both exist (matching validation) and reads declarations only from `## Gate Exemptions`; missing directories exit 1 without printing a success summary.
- **Fixture runner robustness**: missing fixture directories report an error instead of a traceback; report fixtures assert `err=` against captured stderr.
- **Third-scan coverage**: 9 new artifact fixtures cover duplicate assumptions, missing/out-of-section ACs, invalid UTF-8 evidence, header errors in flow/next, migration scoping and dual-shape precedence, missing migrate directories, and missing fixture directories; 2 new migrate fixtures cover the migration fixes. Artifact fixture cases: 52; migrate fixture cases: 6.

### Fixed after the third scan (remaining items 9-11)

- **Standard-shape AC labels documented**: `references/flow.md`, `references/methods.md`, and `references/templates/intent.md` now state that the `(AC-n)` task reference is required syntax in both shapes, resolved against `## Acceptance Criteria` only in full shape; in standard shape no AC list exists, so labels are free-form and AC closure is not checked. New fixture `standard-ac-label` pins that behavior.
- **Distribution allowlist tightened**: `build-dist.py` copies only `SKILL.md`, `LICENSE`, `references/**`, the three runtime entrypoints, and `scripts/hc/**/*.py`; any unrelated `.py` added under `scripts/` is excluded by construction. The docstring no longer lists removed host-config examples, and install hints include `.agents/skills`.
- **Legacy v2 terminology and config cleaned**: validation errors say `full profile` / `standard profile` instead of `channel`; fixture comments no longer cite v2 section numbers; `.gitignore` drops the unused v1 `harness-reports/` entry; `find-skill.py` docstring matches exit-2/3 behavior and notes all probed roots; README install notes cover `.agents/skills` and Verification notes `requirements-dev.txt`.
- **Third-scan remaining coverage**: 1 new artifact fixture (`standard-ac-label`). Artifact fixture cases: 53; migrate fixture cases: 6.

### Fixed after the fourth scan (items 1-4)

- **Report follows validation precedence**: `derive-report.py` now loads the chain through `artifacts.load_chain`, so a `spec.md` chain with a missing or empty `tasks.md` no longer falls back to `intent.md` tasks, Deferred entries, or its `Intent:` field. New fixture `report-full-priority`.
- **Task and review marker parsing**: task checkboxes accept `[X]` as checked as well as `[x]`, and a checked uppercase task requires `Output:`; malformed task-like lines and review-like lines such as `- R2: ...` without bracketed status are validation errors instead of silent skips. Coverage: `uppercase-task-ok`, `uppercase-task-checked`, `malformed-review`.
- **Required fields cannot be blank**: `Requirement:` (full), `Intent:`/`Verify:` (standard), and `Approach:` in full `plan.md` now fail validation when missing or empty, and draft/plan/close projections surface the same errors; the `legacy-spec` migrate fixture's plan was brought to the v3 shape (`Approach:` present). Coverage: `empty-requirement`, `empty-intent-fields`, `empty-approach`, `missing-approach`, `flow-approach-missing`.
- **Distribution `--out` guards**: `build-dist.py` refuses `--out` inside `references/` or `scripts/`, refuses an existing non-directory `--out` file, and reports a missing `SKILL.md` cleanly instead of raising `FileNotFoundError`. Artifact fixture cases: 62; migrate fixture cases: 6.

### Fixed after the fifth scan (items 5-10)

- **Runtime `flow.toml` validation**: `flow.load_flow` now requires schema 2, non-empty string `signatures`/`nodes` arrays per profile, and a predicate for every declared profile node; `project()` refuses an empty node list instead of indexing `[-1]`. New fixtures `flow-config-bad-schema`, `flow-config-empty-nodes`, `flow-config-unknown-node`; flow fixtures may now supply their own `references/flow.toml`.
- **TDD failure diagnosis**: a checked task whose test records contain no passing run reports `tdd T<n> has no green test record` instead of misreporting a missing failing-before-green record. New fixture `tdd-only-failing`.
- **Conformance duplicate nodes**: `profiles.<name>.nodes` may not repeat a node; new fixture `conformance-duplicate-node`.
- **Non-empty AC and task descriptions**: blank acceptance criteria (`- AC-1:`) and task lines with no description (`- [ ] T1 (AC-1): ; verify: ...` or a tail starting directly with a clause) are now validation errors; `grammar.task_description` centralizes the check. Coverage: `empty-ac-body`, `empty-task-desc`.
- **Docs/config cleanup**: `requirements-dev.txt` no longer cites the removed `script-gates` chain, README install directs users to the `build-dist.py` bundle instead of copying the whole `scripts/`, and `.gitignore` names the actual bundle surface.
- **`build-dist.py` boundaries**: `--zip-stem` rejects path separators and `.`/`..`; an existing file or symlink at `<out>/harness-coding` is refused and preserved instead of reaching `rmtree`; bundle preparation, copy, and zip write failures report cleanly instead of raising. Artifact fixture cases: 69; migrate fixture cases: 6.

### Fixed after the sixth scan (items 1-6)

- **Required fields are head-scoped**: `Requirement:`, `Approach:`, `Intent:`, and `Verify:` count only above the first `##` heading; a field placed only inside a section is reported as `must be above the first '##' heading` instead of satisfying validation, flow projection, or the report. Coverage: `field-outside-head`, `intent-fields-outside-head`, `flow-approach-outside-head`.
- **Profile precedence and signature mapping unified**: `flow.load_flow` now requires the `full` and `standard` profiles and their canonical signatures (`full` -> `spec.md`, `standard` -> `intent.md`), `infer_profile` matches `spec.md` before `intent.md` regardless of `flow.toml` block order, and conformance checks the mapping. Coverage: `flow-config-missing-profile`, `flow-config-signature-swap`, `flow-spec-priority`, `conformance-swapped-signature`.
- **Migration preserves line endings**: `--migrate` reads and writes with newline translation disabled and detects the per-file EOL, so LF files stay LF and CRLF files stay CRLF on every platform; the migrate fixture runner now rejects any rewritten file whose EOL style changes and supports an explicit `eol=` expectation. Coverage: `eol-crlf` (plus `eol=lf` on `legacy-spec`).
- **Execute surface includes journal schema errors**: `validate.evidence_errors` returns journal read errors when it loads records itself, so the flow execute projection reports malformed `evidence.jsonl` lines as blockers instead of waiting until close. Coverage: `flow-journal-badline`.
- **Fixture runners validate `.expect` strictly**: the `flow`, `gate`, `next`, `report`, `cli`, `conformance`, `pass`/`fail`, `migrate`, and `find-skill` fixture runners now fail a case on unknown keys, duplicate single-valued keys, unrecognized lines, or non-integer numeric values instead of silently ignoring them or raising `ValueError`; the `next` runner no longer accepts unsupported `out=`/`err=`; migrate fixtures require `gates=` (may be empty), accept only `eol=lf|crlf`, and require the `pass` line; an empty `find-skill` fixture directory exits 3.
- **CLI rejects unknown options and extra arguments**: `artifact-check.py` now requires the mode first, enforces exact argument counts for `--fixtures`, `--migrate-fixtures`, `--conformance`, `--flow`, `--next`, and `--run-gate`, rejects unknown options in `--migrate` (anything besides `--dry-run`) and in validate mode, and exits 2 with `error:` plus the usage line on stderr instead of treating a typo as a directory. Coverage: `cli-unknown-option`, `cli-extra-arg`, `cli-migrate-unknown-option`, `cli-validate-flag`. Artifact fixture cases: 81; migrate fixture cases: 7.

### Fixed after the sixth scan (items 7-12)

- **Malformed checkbox task lines reported**: any bracketed marker before `T<n>` is task-like, so lines like `- [y] T1 ...` or `- [] T1 ...` now raise the malformed-task error instead of being skipped. Coverage: `malformed-task-checkbox`.
- **Duplicate verify clauses rejected**: two flat `verify:` clauses or two `verify[<gate>]:` clauses for the same gate on one task are validation errors instead of silent first-wins. Coverage: `duplicate-verify`.
- **Conformance restricts prompt paths**: `nodes.<node>.prompt` must be a relative path that resolves inside `references/`; absolute or escaping targets are rejected even when the target file exists. Coverage: `conformance-prompt-escape`.
- **Tilde fences stripped**: `strip_code_blocks` now removes backtick and tilde fences (three or more characters, CommonMark-style closing rules) line-by-line, so examples inside `~~~` blocks are inert too. Coverage: `tilde-fence-ignore`.
- **`GATE-NA` scope unified across validation and migration**: gate-use scanning excludes `## Deferred`, `## Review`, and `## Intent Additions` in both validation and `--migrate`, matching task-line scope. Coverage: `intent-additions-gate-na`.
- **Transactional distribution build**: `build-dist.py` stages and verifies the bundle in a hidden sibling directory before swapping it into place, writes the zip to a hidden temp file and replaces it only after the bundle commits, and restores the previous bundle/zip on any failure; an absent `--out` directory left empty by a failed build is removed too. Artifact fixture cases: 86; migrate fixture cases: 7.

### Fixed after the seventh scan (items 1-9)

- **Unique required header fields**: duplicate `Requirement:`, `Approach:`, `Intent:`, and `Verify:` lines are now validation errors instead of silently keeping the first value; `Approach:` duplicates also block the flow plan node. Coverage: `duplicate-required-fields`, `duplicate-intent-fields`, `flow-duplicate-approach`.
- **Unique structural sections**: `Acceptance Criteria`, `Gate Exemptions`, `Review`, `Deferred`, and `Intent Additions` may each appear at most once; duplicate headings are reported instead of dropping later content. Coverage: `duplicate-sections`.
- **Malformed AC-like lines reported**: AC-like bullets under `## Acceptance Criteria` that do not match `- AC-<n>: <description>` (for example missing colon or a bad prefix) are validation errors even when other valid ACs exist. Coverage: `malformed-ac-line`.
- **Strict review tags and ids**: review tags with extra `|` parts, a level on `[resolved]`, or duplicate `R<n>` ids are validation errors. Coverage: `review-tag-extra`.
- **Non-empty Output evidence**: a checked task with an empty or whitespace-only `Output:` clause is rejected, and duplicate `Output:` clauses on one task are reported. Coverage: `empty-output-clause`.
- **Malformed GATE-NA / TDD-NA clauses**: clause-position clauses that fail their syntax (empty/space/non-word gate, unclosed `TDD-NA(`) are reported instead of ignored; duplicate `TDD-NA` clauses and empty reasons are errors on checked and unchecked tasks alike. Coverage: `malformed-clauses`.
- **Checkbox-less task lines and blank assumptions**: `- T2 (AC-1): ...` without a checkbox is a malformed task line, and a blank assumption description such as `- A1 [confirmed]:   ` is a malformed assumption instead of a valid entry. Coverage: `missing-task-checkbox`, `empty-assumption-text`.
- **Unreadable journal is an error**: `journal.read_records` reports an existing but unreadable `evidence.jsonl` instead of returning an empty journal; a directory at that path is caught too. Coverage: `journal-unreadable`. Artifact fixture cases: 97; migrate fixture cases: 7.

### Fixed after the eighth scan (items 10-13)

- **Fixture harness fails empty runs and ignored assertions**: `_parse_expect` now recognizes repeatable `out =` / `err =` keys even with spaces around `=`, so assertions can no longer land in the ignored single-valued map; pass/fail artifact fixtures require a `specs/<slug>` directory; an artifact fixture run with zero matched cases fails instead of reporting PASS; migrate fixtures reject missing `.expect`, a non-`migrate` header, a missing `specs/` directory, and a zero-matched run instead of printing `[SKIP]`; the vacuous `fix-typo` fixture now carries a real full chain.
- **Validate rejects empty input**: a directory with no `spec.md`/`intent.md` and no slug subdirectories is reported as `no task artifacts found` and exits 1 instead of a vacuous PASS; an empty slug directory still fails validation. Coverage: `cli-empty-validate`.
- **Gate exemptions pair both ways**: an exemption declared under `## Gate Exemptions` but never used by a task clause is a validation error, and declaring the same gate more than once is also an error; migrate fixtures `compliant-intent`, `partial-intent`, `legacy-intent`, and `legacy-spec` now pair declarations with clause uses. Coverage: `gate-declaration-unused`, `gate-declaration-duplicate`.
- **Conformance reports unreadable entries**: check 4 no longer skips entries whose content cannot be read (for example a directory named `bad.md`); it reports `cannot read entry for section-sign check`. Coverage: `conformance-unreadable-md`. Artifact fixture cases: 101; migrate fixture cases: 7.

### Fixed after the ninth scan (items 1-15)

- **Inline assumptions cannot bypass the safety gate**: an inline `Assumptions:` value (for example `Assumptions: - A1 [unconfirmed] [risk=safety]: ...`) is now parsed as the first entry of that block, so a safety assumption still blocks closing and a malformed inline value fails validation. Coverage: `inline-assumption-safety`, `inline-assumption-ok`.
- **ADR links stay inside the repository**: `validate.adr_link_errors` rejects absolute links and links whose resolved path leaves the repository root, matching the `cdd` contract-path rule. Coverage: `adr-escape`.
- **Journal failures are reported instead of crashing or masquerading**: `--run-gate` catches append failures and exits 1 with `error: cannot append journal record: ...`; `derive-report` renders non-line journal read errors as `- (journal error: ...)` instead of `(no journal records)`. Coverage: `gate-unwritable-journal`, `report-journal-unreadable`.
- **Malformed exemption declarations and empty review findings are errors**: bullets under `## Gate Exemptions` that start with `- GATE-NA` but fail the declaration syntax are reported, and review entries require non-empty finding text. Coverage: `malformed-gate-declaration`, `empty-review-text`.
- **Task and AC grammar no longer drops or over-matches lines**: checkbox-less task lines without an AC reference (`- T2: ...`) are malformed task lines, while ordinary bullets starting with `AC` letters (for example `ACK timeout is 5s`) are not treated as malformed AC lines. Coverage: `task-without-ac-ref`, `ac-prefix-bullets`.
- **Report scoping and standard additions**: `derive-report` collects verification lines from the active task scope only (excluding `Deferred`, `Review`, `Intent Additions`, fences, and comments), and standard chains always show `intent verify:` plus `Intent Additions`. Report fixtures support `not_out=` for absence assertions. Coverage: `report-task-scope`, `report-intent-additions`.
- **Migration targets real sections and direct slugs**: `--migrate` accepts a single slug directory, exits 1 when a directory contains no chains, and inserts declarations relative to the active `## Gate Exemptions` section (comment/fence headings cannot trap them or break idempotence). Coverage: `commented-section`, `fenced-section`, `cli-migrate-direct-slug`, `cli-migrate-empty`.
- **Docs, CI, and fixture harness**: `flow.md` now matches the actual draft/plan/execute/review/close checks; README documents `--migrate`; the release workflow verifies a `v*` tag matches the `SKILL.md` version; fixture `.expect` rejects empty `out=`/`err=`/`not_out=` assertions, and `next` fixtures load a fixture-local `references/flow.toml` (a bad local config projects as blocked). Coverage: `next-config-bad`. Artifact fixture cases: 115; migrate fixture cases: 9.


### Fixed after the tenth scan (items 1-12)

- **Malformed `verify[...]` clauses are validation errors**: clause boundaries now treat a `; verify[...]` segment as a clause, and a clause-position `verify[` form missing `]` or `:` (for example `verify[test: echo ok`) is reported instead of being absorbed into the task description. Coverage: `malformed-verify-clause`.
- **Unclosed HTML comments are inert to EOF**: `without_comments` now uses the same line scanner as `visible_lines`, so an unterminated `<!--` hides all following content from every structural scan (AC, task, review, exemption, header) and migration lookup shares that view. Coverage: `unclosed-comment-ignore`.
- **Profile node order is enforced**: `flow.load_flow` rejects a `full`/`standard` node list that is not in canonical order, and conformance check 2 reports the same drift. Coverage: `flow-config-node-order`, `conformance-node-order`.
- **Journal chains name the missing verify command**: a checked task without a non-empty `test` command reports `T<n> is checked but registers no verify command for gate test` instead of only `no journal evidence`. Coverage: `journal-checked-no-verify`.
- **Migration separates skipped unknown gates from applied actions**: `migrate_chain` returns `(actions, skipped)`; unknown-gate uses are listed separately, excluded from action counts, and make `--migrate` exit 1. Coverage: `cli-migrate-unknown-gate`; the migrate fixture runner also fails on skipped lines.
- **`dist/` rebuilt and drift-checkable**: `build-dist.py --check` verifies the bundle and release zip against normalized sources without writing; `dist/` was rebuilt and README lists the check.
- **Report input and directory resolution**: `derive-report.py` exits 1 on a directory without `spec.md`/`intent.md`; slug names resolve from the resolved directory (`validate .` and report `.` work inside a slug directory); report fixtures run inside the temp workspace with `GIT_CEILING_DIRECTORIES` set so the Change List is deterministic. Coverage: `report-no-artifacts`, `cli-validate-dot`, `report-cwd-isolation`.
- **Journal diagnostics**: non-object JSON lines report `expected a JSON object`; `head` must be empty or 4-40 lowercase hex characters, otherwise `invalid head` (empty is accepted when git HEAD is unavailable). Coverage: `journal-nonobject`, `journal-bad-head`, `journal-empty-head-ok`.
- **`--run-gate` precondition errors**: a missing task directory or a directory with neither `spec.md` nor `intent.md` reports its own error (exit 2) instead of claiming the chain lacks `Evidence: journal`. Coverage: `cli-run-gate-missing-dir`, `cli-run-gate-no-artifacts`.
- **Conformance fixtures include `scripts/`**: `_run_conformance_fixture` copies `scripts/` and accepts a `scripts/` overlay, so the section-sign scan over `scripts/**/*.py` is actually exercised. Coverage: `conformance-script-section-sign`.
- **Tenth-scan coverage**: 15 new artifact fixtures; `references/flow.md` documents node order, `verify[...]` errors, unclosed comments, journal diagnostics, migration skipped reporting, report refusal, and slug resolution. Artifact fixture cases: 130; migrate fixture cases: 9.


### Fixed after the eleventh scan (items 1-11)

- **Execute nodes check verify clauses**: `_verify_tag_errors` is exposed as `artifacts.verify_tag_errors` and called by both `_full_execute` and `_standard_execute`, so malformed/duplicate/unknown `verify[...]`, `Output:`, and `TDD-NA` clauses are reported at execute even though draft usually sees them first when `tasks.md` already exists. A `predicate` fixture kind runs a single flow predicate directly. Coverage: `execute-malformed-verify`, `execute-standard-malformed-verify`, `execute-unknown-verify-gate`.
- **Migration read/write failures abort cleanly**: `_read_preserving_eol` propagates `OSError` instead of returning `""` (a failed read can no longer overwrite a chain with empty text), `migrate_chain` raises `MigrationError` with `cannot read`/`cannot write <path>: ...`, and `--migrate` reports it on stderr with exit 1 and no success summary. Coverage: `cli-migrate-readonly`, `cli-migrate-unreadable` (CLI fixtures gained `readonly=`/`unreadable=` guards).
- **Repository root inferred from `specs/<slug>`**: `validate .` run inside a slug directory now resolves the repository root from the `specs` parent, so ADR links and `Contract:` paths resolve from the repository root; `--flow`, `--next`, and `--run-gate` share the same inference (other directories fall back to cwd). CLI fixtures gained `cwd=`. Coverage: `cli-validate-dot-in-slug`.
- **Standard chains do not cascade method-module errors**: `Chain.methods` returns `["sdd"]` for the standard profile, so `Method: cdd` in `intent.md` reports only `Method: not supported in intent.md (requires spec.md)` with no `cdd requires Evidence: journal`/`Contract:` noise. Fail fixtures support `not_err=`. Coverage: `standard-method-cdd`.
- **Typo AC and task labels are reported**: `AC_LIKE_RE` now matches malformed labels such as `- AC-12x: ...`/`- AC-1x: ...` (still ignoring `ACK`/`Acceptance` bullets), and `TASK_LIKE_RE` treats a checkbox followed only by `(AC-n)` (no task id) as a malformed task line. Coverage: `malformed-ac-label-variants`, `malformed-task-missing-id`.
- **Missing paths and non-directories share one message**: `artifacts.directory_precondition` reports `task directory not found: <path>` or `not a directory: <path>` for validate, `--flow`, `--next`, `--run-gate`, `--migrate`, and `derive-report`, distinct from an existing directory with no artifacts. Coverage: `cli-flow-missing-dir`, `cli-next-missing-dir`, `cli-migrate-file-arg`, `cli-validate-file-arg`.
- **Report tolerates a missing `git`**: `report.git()` catches `OSError` and returns a failed `CompletedProcess`, so the Change List degrades to `(no base ref found, diff skipped ...)` instead of a traceback; report fixtures gained `nogit=1` and turn unexpected exceptions into fixture failures. Coverage: `report-no-git`.
- **ADR section checks use the active view**: `adr_link_errors` validates the five ADR sections through `grammar.has_section`, so headings inside HTML comments or code fences no longer satisfy the check. Coverage: `adr-commented-sections`.
- **Journal timestamps and task ids are real**: `ts` must parse as an actual UTC datetime (`2026-13-45T99:99:99Z` reports `invalid ts`), and task ids start at `T1` in journal records (`T0` reports `invalid task`) and in `tasks.md`/`intent.md` task lines (`T0` is a malformed task line). Coverage: `journal-impossible-ts`, `journal-task-zero`, `malformed-task-zero`.
- **`build-dist.py --check` detects non-reproducible zips**: the release zip is now written in canonical archive-name order with pinned metadata, and `verify_zip` checks entry order, STORED compression, `ZIP_EPOCH` timestamps, `create_system`, `external_attr`, extra fields, archive comments, and the whole file bytes against an in-memory deterministic rebuild, so a re-compressed or re-timestamped zip with identical content fails the check. `dist/` was rebuilt.
- **Fixture harness and dead/ambiguous code**: `_run_cli_fixture` matches `out=` against stdout only and `err=` against stderr only (`cli-empty-validate` moved to `out=`); pass/fail fixtures accept `not_err=`; `grammar.strip_code_blocks` (no callers) was removed; an empty `Method:` value is now a validation error (`empty 'Method:' value (omit the field for the default sdd)`) instead of a silent `sdd` fallback. Coverage: `empty-method`.
- **Eleventh-scan coverage**: 19 new artifact fixtures; `references/flow.md` and `references/methods.md` document execute clause checks, root inference, unified path errors, migrate read/write failures, real journal timestamps/T1 ids, active-view ADR checks, empty `Method:`, and standard method handling. Artifact fixture cases: 149; migrate fixture cases: 9.


### Fixed after the twelfth scan (items 1-11)

- **Task AC references are parsed as whole tokens**: `grammar.parse_ac_refs` splits the `( ... )` label on commas/whitespace and accepts only exact `AC-<n>` tokens, so `(AC-1x)` and `(xAC-2)` report `has invalid AC reference` instead of being silently substring-extracted as `AC-1`/`AC-2` and satisfying coverage. Coverage: `malformed-ac-refs`.
- **More task-like typos are validation errors**: `TASK_LIKE_RE` now catches suffix/hyphen/lowercase ids (`T2x`, `T-2`, `t3`), non-dash bullets (`* [ ] T4`), and bare checkbox task lines (`[ ] T5`) instead of skipping them; ordinary prose without a bullet/checkbox is not treated as a task. Coverage: `malformed-task-variants`.
- **Journal string fields reject trailing newlines**: `TASK_ID_RE`, `TS_RE`, `SHA256_RE`, `HEAD_RE`, and `SLUG_RE` are anchored with `\Z`, so JSON values such as `"task":"T1\n"`, `"out_sha":"<hex>\n"`, and `"head":"abcd\n"` report `invalid task`/`invalid out_sha`/`invalid head` instead of passing schema and breaking record lookup. Coverage: `journal-newline-fields`.
- **AC bullet whitespace cannot cross a newline**: `AC_RE` uses horizontal `[ \t]` whitespace, so `-` followed by a newline and `AC-1: ...` is not parsed as an acceptance criterion (a spec with only that label reports `no acceptance criteria (AC-n) found`). Coverage: `ac-crossline`.
- **`--run-gate` working directory is consistent**: `references/flow.md` now states the runner executes in the inferred repository root (parent of `specs/` for a `specs/<slug>` chain; otherwise cwd), matching the path-handling rules and `_infer_root`; a CLI fixture runs `--run-gate .` from inside `specs/<slug>` against a repository-root marker. Coverage: `cli-run-gate-workdir`.
- **Unlaunchable verify commands exit cleanly and fixture crashes are isolated**: `gates.run_gate` catches `OSError`/`ValueError`/`SubprocessError` around command launch, prints `error: cannot run verify command: ...`, and exits 2 without writing a record; the fixture runner isolates each case (including pass/fail validation and migrate cases) so one crash cannot abort the suite. Coverage: `gate-null-command`.
- **Empty `Output:` clauses are invalid on unchecked tasks too**: `task_errors` reports `has an empty 'Output:' clause` for unchecked tasks while still allowing an unchecked task with no `Output:` clause; checked tasks keep the existing missing-evidence messages. Coverage: `empty-output-unchecked`.
- **Checkbox AC bullets are reported as malformed**: `AC_LIKE_RE` accepts an optional checkbox after the bullet, so `- [ ] AC-2: ...` and `- [x] AC-3: ...` under `## Acceptance Criteria` report `malformed acceptance criterion line` instead of being ignored. Coverage: `malformed-ac-checkbox`.
- **Exemption clauses reject trailing prose**: `GATE-NA(<gate>)` may be bare or followed by `: <note>`, and `TDD-NA(<reason>)` must end at the closing parenthesis; trailing prose such as `GATE-NA(lint) is exempted` or `TDD-NA(docs) is fine` reports a malformed clause (and an unused declaration when applicable). Coverage: `malformed-clause-tail`, `clause-forms-ok`.
- **Fixture harness stream and output cleanup**: `_parse_expect` returns `not_out=` and `not_err=` separately; CLI fixtures assert each against its own stream and gained `not_err=` (report fixtures also accept `not_err=`), while non-pass/fail fixture output no longer repeats `(expect <kind>, got <kind>)` and prints `(<kind>)`. `cli-migrate-unknown-gate` asserts both directions. Removed dead `grammar.TDD_NA_RE` and `grammar.has_output_clause`.
- **Twelfth-scan coverage**: 10 new artifact fixtures; `references/flow.md` and `references/methods.md` document token AC references, expanded task-like errors, horizontal AC whitespace, strict clause tails, unchecked empty `Output:`, inferred-root `--run-gate` execution and launch errors, and whole-string journal fields. Artifact fixture cases: 159; migrate fixture cases: 9.


### Fixed after the thirteenth scan (items 1-11)

- **Review-like lines are never silently skipped**: `REVIEW_LIKE_RE` now covers checkbox bullets (`- [ ] R1 ...`), non-dash bullets (`* R2 ...`), bare ids (`R3 ...`), typo ids (`- R4x ...`), and lowercase ids (`- r5 ...`), so close reports them as malformed review lines instead of passing. Coverage: `review-non-dash-forms`.
- **`*`/`+` assumption bullets keep safety blocking**: `assumption_blocks` accepts `-`, `*`, and `+` bullets (a `*`/`+` line counts as a bullet only when followed by whitespace, end of line, or an alphanumeric character) and `ASSUMPTION_LINE_RE`/`ASSUMPTION_ID_RE` parse them, so an unconfirmed `[risk=safety]` entry under `* A1 ...` still blocks close. Coverage: `assumption-star-bullet-safety`, `assumption-plus-bullet-ok`.
- **Standard AC label documentation matches validation**: `references/flow.md`, `references/methods.md`, and `references/templates/intent.md` now state that standard shape still requires the `(AC-<n>)` token syntax; only resolution against a declared AC list and AC closure are full-shape-only. Coverage: `standard-invalid-ac-ref`.
- **Indented header fields are active or reported**: header/field parsing (`Requirement:`, `Method:`, `Evidence:`, `Contract:`, `Assumptions:`, `Intent:`, `Verify:`, `Approach:`) accepts optional leading spaces or tabs, and `misplaced_header_fields` catches indented fields below the first `##` heading as misplaced. Coverage: `header-fields-indented`, `standard-fields-indented`, `header-field-indented-misplaced`.
- **Unreadable artifacts are read errors, not empty files**: `artifacts._read` raises `ArtifactReadError` (`cannot read <path>: ...`) instead of returning `""`; validate reports it in the error list, `--flow`/`--next`/`derive-report.py` print `error: cannot read ...` and exit 1, and `--run-gate` prints it and exits 2, so a locked file never cascades into missing-field or no-task-lines errors. Coverage: `cli-validate-unreadable`, `cli-flow-unreadable`, `cli-next-unreadable`, `cli-run-gate-unreadable`, `report-unreadable` (report fixtures gained `unreadable=`).
- **Validate scans only artifact-bearing subdirectories**: when an argument directory has no `spec.md`/`intent.md`, `_run_validate` validates only subdirectories that contain one of them (matching `--migrate`) and ignores unrelated subdirectories; a directory with no chains still reports `no task artifacts found`. Coverage: `cli-validate-ignores-non-slug`.
- **Duplicate `GATE-NA` clauses are reported**: repeating the same `GATE-NA(<gate>)` clause on one task line reports `duplicate GATE-NA(<gate>) clause on T<n>`. Coverage: `duplicate-gate-na-clause`.
- **Flow blocker paths use one prefix**: draft and plan predicates (`_full_draft`, `_full_plan`, `_standard_draft`) now prefix every blocker with `<slug_dir>/<file>` like execute and close, instead of mixing bare `spec.md:`/`plan.md:` with `specs/<slug>/...`. Existing flow fixtures assert the prefix; new coverage: `flow-standard-draft`.
- **Validate path errors use the documented CLI format**: missing paths and non-directories print `error: task directory not found: <path>` / `error: not a directory: <path>` on stderr and exit 1 without a `FAIL` summary, matching `--flow`/`--next`/`--migrate`. Coverage: `cli-validate-file-arg`, `cli-validate-missing-dir`.
- **`build-dist.py --check` reports unreadable sources/bundles**: `verify_bundle` catches `OSError` while scanning the bundle or reading source/bundle files and returns `cannot read source file ...` / `cannot read bundle file ...` errors instead of a traceback. `dist/` was rebuilt.
- **AC numbering starts at 1 without leading zeros**: `AC_RE`/`AC_REF_RE` use `AC-[1-9]\d*`, so `- AC-0:`/`- AC-01:` are malformed acceptance criterion lines, `(AC-0)`/`(AC-01)` are invalid AC references, and `AC-01` is never aliased to `AC-1`. Coverage: `ac-zero-number`, `ac-leading-zero`.
- **Thirteenth-scan coverage**: 18 new artifact fixtures (159 -> 177); `references/flow.md`, `references/methods.md`, and templates document AC numbering, standard label syntax, indented header fields, assumption bullet markers, review-like errors, duplicate `GATE-NA` clauses, unified blocker path prefixes, validate path/subdirectory behavior, and read errors. Artifact fixture cases: 177; migrate fixture cases: 9.


## v2.5.0 — 2026-11-25

Rule-level pass driven by a measured cache defect, not by review taste. 235 real Codex sessions that loaded this skill were replayed turn-by-turn (cc-switch `proxy_request_logs` × `~/.codex/sessions` rollout `token_count`), and one 371-turn chain showed 41.7M input at 90.95% cache hit with **58% of all uncached tokens concentrated in 25 turns**. Every one of those turns followed an approval or an abort: approvals write back to world state, which sits at the front of the prompt, so the whole prefix behind it stops hitting — the round after an approval drops from ~116k cached to 3.7k, and the 256-token gap between the two observed floor values (3,712 / 3,968) matches one approval-prefix entry. No spec chain was opened: the change target is this skill's own rules, not a host project.

### Added

- **§0 Load Protocol**: loading reads SKILL.md only — contract §3 at the first gate, adapter §0–§2 before the first `run_command`, `flow.md` at the clarification gate and at close-out, `conditional-skills.md` only when `find_skill` misses. On-load cost 28.4 KB → 7.0 KB (-75%); the old "read capability-contract.md and the adapter on load" prerequisite was the largest fixed prefix every session paid, and 157 of 235 sessions were short enough for it to dominate
- **§8 Session Discipline**: one never/instead table replacing three prose blocks — replay the gate entry verbatim (≤3 approvals per session), never nest shells (each nesting mints a new prefix), never re-declare encoding/error policy/`cd` per call, one command one job, never re-read injected `AGENTS.md`/`CLAUDE.md` (it was re-read 11 times in one session), `grep` before reading a file, split a long `tasks.md` into per-task files, ≤12 tool calls per turn, checkpoint at ~100k context or a phase boundary. Measured waste behind it: 366 commands averaging 888 characters, 322 over 200, 18 nested `powershell.exe -Command`, 172 whole-file shell dumps, 4 compactions at ~180k each
- **references/flow.md**: the channel edge cases where §2's criteria disagree — one file touching a schema/public signature/config contract → 🔴, pure docs across ten files → 🟢, dependency/build/CI config → 🟡, mechanical rename across modules → 🟡, a bug fix needing regression pinning → 🟡, an audit the user expects a fix from → 🟡, an AC set that will not fit one paragraph → 🔴 — plus the clarification-gate protocol, info-gathering order, slug/continuation/upgrade and close-out re-verification moved out of SKILL.md
- **references/conditional-skills.md**: the 8 skill slots, read only when `find_skill` misses
- **Adapter §0 approval discipline**, spelled per harness rather than in general: claude-code (`.claude/settings.json` `Bash(<entrypoint>:*)` prefix match — `bash -c "…"` matches nothing, so it asks every time), opencode (`permission.bash` glob → allow/ask/deny, and `edit` gates write+edit as one key), workbuddy (no repo-level permission file, and Bash-vs-PowerShell spellings of one gate are two prefixes two approvals — one shell per project), codex (approval writes back to world state)

### Changed

- **Adapters move from assertion to probe**: §1 became probe-order → fallback, and the old §5 "Capability-Contract Consistency Self-Check" (a compile-time assertion table) was replaced by a §4 runtime probe list. The codex adapter had asserted `read_file` / `apply_patch` / `spawn_agent` while the session it governed exposed only `exec_command` — 172 whole-file shell dumps followed from trusting that table
- **SKILL.md 8179 → 6839 B (-16%)** while §0+§8 added 1.7 KB of new rules: `## Constraints` dissolved into §1/§2/§3/§4 with no content lost, and §4's gate detail — a verbatim duplicate of `capability-contract.md` §3 — became a pointer. §4 and §7 keep their numbers as forwarding stubs so the 12 hardcoded `SKILL.md §7` references across adapters, contract and `find-skill.py` stay valid: zero script changes
- **`_adapter-template.md` description**: "Read before loading harness-coding" → "Read lazily" — the template was the source that would have regrown the old prerequisite in every new adapter
- **§2 gains a `When` column and drops `Close-out`** (close-out depth lives in `output-contract.md`); the phase chain stays inline because it exists only in that table — `flow.md`'s channel table is signals→channels, not stage order

### Honesty notes

- **The size target was missed and is being dropped, not deferred.** 3 KB and 4.2 KB were both attempted and rejected: every remaining kilobyte is a decision rule (channel criteria, the `GATE-NA(<gate>)` pairing syntax `artifact-check` parses, the four hard constraints), and cutting them trades a silent misclassification for ~$0.03 of cache prefix in a 200-turn session. `capability-contract.md` also stayed at 11.5 KB — laziness already removed it from on-load cost, so compressing it could only delete degradation rules
- **Short sessions cannot reach 95% and should not be measured against it**: 157 of 235 sessions ran ≤30 turns with a ceiling of 90.7%, because turn one pays 20–24k uncached tokens. Read the target per band — ≤30 turns ≥90%, >60 turns ≥95%, aggregate ≥97%
- The data is one machine's Codex usage. The *mechanism* (approval → prefix rewrite → collapse) is structural and the fix is harness-level; the exact percentages are not portable
- The §2 de-duplication against `flow.md` went the wrong way first: keeping both tables as "complementary" was claimed, then falsified on comparison — they were 95% line-by-line duplicates. Resolution was a split of duties, not a choice between deleting one or keeping both

## v2.4.1 — 2026-11-23

Three commits accumulated on main since v2.4.0, one line each, root causes live in the spec chains.

### Added

- **GATE-NA legacy migration** (bc4a619, script-gates chain §12): `artifact-check.py --migrate <specs_dir>... [--dry-run]` — undeclared gate usages computed by the exact pairing logic, folded into Gate Exemptions with an honest note (original rationale not recorded, never invented); unknown gates reported, never rewritten; per-file EOL preserved; idempotency asserted. Production evidence: 7 of 42 oapi-gateway-client chains legally closed 2026-11-11~13 failed retroactively under the v2.2.7 pairing hardening (2026-11-23 forensics over 235 real Codex sessions) — enforcement hardening had no migration path for existing host artifacts. Two real bugs caught by fixtures on first run: a second Gate Exemptions section is invisible to the validator (now merged in place); the migrate self-test mutated its own repo (now runs on temp copies). 4 migrate fixtures; all client chains now 42/42 PASS

### Changed

- **Migrate fixtures join the CI Gates step** (8f74a6b): `--migrate-fixtures` shipped with local runs only, so a migration regression would pass CI silently while README documents the command — the gates-identical promise is restored, both lanes
- **README rewritten for concision** (a83a863): 130 → 116 lines, all substance kept (channel matrix, roles, gates, CI-same commands, contract, hard constraints); prose duplicating SKILL.md/references dropped

## v2.4.0 — 2026-11-18

First batch release under the new policy (1 version = N chains): eight commits accumulated on main since v2.3.8, one line each, root causes live in the spec chains.

### Added

- **Script static-check gates** (script-gates chain): ruff lint + `mypy --strict` join the CI Static checks step, both lanes, pinned via `requirements-dev.txt` (ruff==0.17.5 / mypy==2.4.1) — the single pin source, also closing the local-vs-CI version-skew window (script-gates D1 discharge). All four scripts fully annotated under `--strict`; E741 ambiguous names renamed. With the format gate below, the repo's own four-gate set (lint/format/type/test) is complete — only test stays exempt (fulfilled by fixture suites, no pytest)
- **Format gate**: `ruff format --check scripts/` joins Static checks; landed in two steps — isolated mechanical reformat first (74 lines, full gates re-run green as behavior-unchanged evidence), gate second, no logic mixed in; script-gates chain's format exemption withdrawn (historical chains' exemptions untouched — true at declaration time)

### Changed

- **Adapter gate examples neutralized** (0565680): Command column is `<project-defined>`/fill-in across all 5 adapters; Python/JS/Go examples demoted to Notes with a "never a harness mandate" declaration — non-Python projects no longer risk reading the Python stack as a hard constraint
- **README fixture counts de-digitized** (a008222): count-free wording defers to the runner's actual output — the only 2026-11-18 review finding backed by an observed failure class (dod-closure AC-8 superseded twice as the count drifted 5→6→7→8)

### Honesty notes

- workbuddy adapter D1 closed by an end-to-end drill (54a6f2b): full chain run in a live host project, all gates green — but driven by the orchestrator following SKILL.md, not via native skill auto-trigger; the native-load path remains unexercised
- The batch release policy itself (8778273) was adopted in this window: change-period = commit + gates only, no version ceremony per change

## v2.3.8 — 2026-11-17

The cross-machine comparison pending since v2.3.6 came back — negative. The v2.3.7 release page showed CI sha256 `bfa9986c…` against the local same-content baseline `e6f1a290…`: identical compressed size (45.4 KB), different bytes. Verdict: zlib's deflate output varies across platforms/zlib builds at any compression level (local: Python 3.13 / zlib 1.3.1; CI: Python 3.12 / its own zlib) — no DEFLATED configuration can pin the bytes.

### Fixed

- **Zip entries switched to STORED (no compression)** in `build-dist.py`: a stored entry is a raw copy plus CRC32 — both deterministic — so identical content now yields a byte-identical zip on any machine by construction, not by expectation. `create_system` pin and CRLF normalization are retained. Cost: the zip grows from ~45 KB to ~103 KB (uncompressed bundle size), trivial for an installable skill. Evidence: double build → identical sha256 `e2b3171a…`, all 19 entries `compress_type=0`, `testzip` clean (dist-packaging AC-10/T9; R7 records the falsification honestly)

### Changed

- dist-packaging chain continued per §12: AC-10 + T9 landed, R7 records the empirical falsification (the deciding evidence was the user's release-page screenshot closing the loop three local builds could not)
- README reproducibility wording updated (guarantee by construction); SKILL.md `version: 2.3.8`. The v2.3.8 tag push provides the final CI-vs-Windows confirmation — compare the release's sha256 against `e2b3171a…`

## v2.3.7 — 2026-11-17

Decouples "publish" from "version": releases previously required a version bump every time, which was the right discipline for milestones but too heavy for "I just want the latest installable zip". Two release lanes now share the identical gates — the version discipline applies only where it belongs.

### Added

- **Two release lanes in `release.yml`** (dist-packaging AC-9/T8): a push to `main` publishes a rolling prerelease tagged `latest` — same fixture/specs gates, zip named after the commit (`harness-coding-main-<short-sha>.zip` via the new `--zip-stem`), previous rolling asset deleted on replace, release body records the commit + zip sha256. The v* tag lane is unchanged: immutable, versioned, CHANGELOG-anchored. Rolling builds are installs, not versions — they never get a CHANGELOG entry (the explicit boundary, not an omission)
- `build-dist.py --zip-stem NAME`: zip filename override without touching SKILL.md; default behavior (version-based name) verified unchanged

### Changed

- dist-packaging chain continued per §12: AC-9 + T8 landed; the main-push close-out of this version is the rolling lane's first live run, and the v2.3.7 tag doubles as the cross-platform sha256 comparison material pending since v2.3.6
- README install section documents both lanes; SKILL.md `version: 2.3.7`

## v2.3.6 — 2026-11-17

Found by comparing the live v2.3.4 release against a local build of the same tag: the two zips differed by sha256 despite identical content. Byte-level root cause: `ZipInfo.create_system` defaults to the running platform (0 on Windows, 3 on Unix), so CI-built and Windows-built zips could never match. Diagnosis honesty note: a grep-based line-ending survey first pointed the wrong way; the byte-level Python audit (worktree / blob / zip entry all CRLF=0) disproved it before anything shipped (dist-packaging R5).

### Fixed

- **`create_system` pinned to 3 in `write_zip`** (build-dist.py): zip entry metadata no longer depends on the building platform; combined with the existing fixed timestamps / external_attr / forward-slash entries, same-content zips are expected to be byte-identical across machines. Locally executable check ships as AC-8 (infolist assertion); the final cross-machine proof lands by comparing the next tag-push build against a Windows build (residual variance: zlib's deflate output — hook recorded in the docstring)
- **Defensive CRLF→LF normalization in `build_bundle`/`verify_bundle`**: the bundle becomes independent of the working tree's line-ending state (byte-level audit 2026-11-17: every current tree, blob and zip is already LF-only, so this is a no-op today — recorded as such, not as the fix); the self-verification now compares against normalized source and asserts zero CRLF survived

### Changed

- dist-packaging chain continued per §12: AC-2/AC-3 carry supersede annotations re-pointing to AC-8; T7 landed; two new resolved review entries (R5 diagnosis honesty, R6 a briefly mis-edited historical T6 record caught and reverted within the round)
- SKILL.md `version: 2.3.6`

## v2.3.5 — 2026-11-17

Closes the design-intent gap the probe already covered: `find-skill.py` scans `~/.workbuddy/skills` (DEFAULT_ROOTS since v2.2.x), but `references/adapters/` shipped no workbuddy.md — the skill was designed for WorkBuddy yet not onboarded onto it.

### Added

- **`references/adapters/workbuddy.md`**: the fourth filled-in adapter, per `_adapter-template.md`, structured like the claude-code/opencode siblings. Maps the 7 required capabilities (Read / Write / Edit / Glob / Grep / Bash+PowerShell / AskUserQuestion — **batch native**, up to 4 questions per call) and the 4 mapped optional ones (Agent → Explore/general-purpose sub-agents / git-branch / command probe / WebSearch+WebFetch). Tool names verified against the **live WorkBuddy session authoring the adapter (2026-11-17)** — the strongest verification an adapter can carry
- WorkBuddy-specific deviations recorded (§7): directory reads → Glob; harness task tools may mirror but never replace artifact state; find_skill resolution order Skill/ToolSearch → probe → static table; sandbox escalation is an `ask_user` decision, never a silent way past a failed gate
- dogfood chain `specs/workbuddy-adapter/` (🟡) — the fifth chain under continuous artifact-check validation (specs/ now validates 5 chains: 3 🔴 + 2 🟡)

### Changed

- README directory-tree adapters comment (claude-code / codex / opencode / workbuddy / _template)
- SKILL.md `version: 2.3.5`. The bundle allowlist copies `references/**` wholesale, so the new adapter ships with no build-script change (verified in the build listing)

## v2.3.4 — 2026-11-17

Discharges scan-fixes Deferred D1 on the occasion it prescribed: the first tag-push release. The release workflow gets supply-chain hardening, then v2.3.4 becomes the first real tag cut — the CI run validates the workflow and the hardening in one go.

### Changed

- **Actions pinned to commit SHAs** (release.yml): `actions/checkout@11d5960a…` (v4.4.0), `actions/setup-python@a26af69…` (v5.6.0), `softprops/action-gh-release@3bb12739…` (v2.6.2). SHAs verified via `git ls-remote` against each action's official repository (TLS) — not search results; all three tags are lightweight, so the listed SHA is the commit. The verification method + date live as a comment in release.yml so the next upgrade repeats it
- **Runner Python pinned to 3.12** (was floating `"3.x"` — D1's suggested follow-up); stdlib-only scripts, no compatibility risk

### Closed

- scan-fixes Deferred D1 checked off with a completion annotation; the discharge is recorded as a third Intent Addition on the same 🟡 chain (§12), including the "which chain owns this" decision (R6: where recorded, not where the file lives)
- scan-fixes Gate Exemptions test-slot prose synced (8 → 9 artifact cases, missed in v2.3.3)

### Changed

- SKILL.md `version: 2.3.4`

## v2.3.3 — 2026-11-17

Second scan-fixes round (same 🟡 chain, §12 append): the five actionable findings from the 2026-11-17 external scan. The scan's sixth finding (CI action SHA pinning) is consciously left open — see Deferred D1.

### Fixed

- **Permission-hint script drift** (README install note + build-dist.py closing output): both hints listed only `artifact-check.py` and `derive-report.py` while `.claude/settings.json` / `opencode.json` actually allow three scripts — `find-skill.py` was missing; same drift class as the v2.2.8 opencode-adapter fix (review F7). Both hints now list all three and point to the config files as the source of truth
- **Commented-out ACs no longer count** (artifact-check.py): AC extraction ran `AC_RE` over the raw spec text, so AC lines inside a multi-line HTML comment block were collected as declared ACs and then flagged "is not covered by any task" — a comment is not a requirement. AC extraction now strips HTML comments first (the `without_comments` helper from the v2.2.8 GATE-NA fix — symmetric with it). New fixture `comment-ac` pins the regression (expect pass; under the old code it fails with the false "is not covered" errors on the commented AC-2/AC-3). Side effect (accepted, comment-ac R1): a task citing a commented AC now errors "references unknown AC-\<n\>" — desired strictness, same shape as the v2.3.1 malformed-line guard
- **Exit-code table incomplete** (find-skill.py docstring): exit 3 (`--fixtures` self-test failure) was returned but never documented — added
- **Validator error paths mixed separators** (artifact-check.py): on Windows the errors read `fixtures\broken\specs\broken/tasks.md` — `validate_task_dir` now normalizes paths via `as_posix()`
- **Docs drift**: README directory tree was missing `.github/workflows/release.yml` (added v2.3.2, mentioned in prose only); README fixture counts 8 → 9 (tree comment + verification block); design doc §11.3 fixture table gains the `comment-ac` row

### Left open (by design)

- `release.yml` pins actions by floating major tag instead of commit SHA — the SHAs cannot be verified offline and a wrong SHA breaks tag-push releases; recorded in scan-fixes Deferred D1 with the adoption condition (pin at the next release cut, verified against upstream)

### Changed

- SKILL.md `version: 2.3.3`; specs/scan-fixes gains its first Intent Additions paragraph (the §12 continuation drill now has a second real round)

## v2.3.2 — 2026-11-16

Discharges the repo's last consciously-open Deferred item: dist-packaging D1, the tag-push release CI. The workflow runs the exact commands the repo already validates by hand — no new tooling, no secrets.

### Added

- **`.github/workflows/release.yml`**: on `v*` tag push — fixture gates (artifact-check 8 cases + find-skill 4 cases) + specs validation, then the self-verifying reproducible build (`python scripts/build-dist.py`), then the zip is attached to the tag's GitHub Release via softprops/action-gh-release@v2 (`permissions: contents: write`). The bundle allowlist already excludes `.github/` — dev files cannot leak into the release artifact
- dist-packaging chain reopened per §12: AC-7 appended (append-only), T6 landed, Deferred D1 checked off

### Changed

- SKILL.md `version: 2.3.2`; README install section documents the GitHub Releases download path
- dist-packaging spec Non-goals carries a supersede annotation for the retired "no CI workflow" clause

## v2.3.1 — 2026-11-16

Fixes the two actionable issues from the 2026-11-16 external scan (the scan's other findings are consciously-recorded open items in their own chains): one stale cross-reference and one validator blind spot. Lands as the first 🟡 dogfood chain under specs/ (`scan-fixes`).

### Fixed

- **Stale docstring reference** (find-skill.py): "harness-coding contract #11" → "capability-contract §2 optional capability / SKILL.md §7" — the contract is organized §1–§6 and has no numbered item #11; same stale-reference class as the v2.2.3 adapter sweep
- **Malformed task lines now error** (artifact-check.py): a line shaped like a task (`- [x] T2: do stuff` — no `(AC-x)` reference block) was silently skipped by `check_task_file`: no "references no AC", no Output-evidence check, no AC↔T coverage participation. Lines matching the `- [<x>] T<n>` prefix but failing the full TASK_RE now report a "malformed task line" error (scope: Deferred D-lines and Review R-lines unaffected — spec A1 in the fixture). New fixture `malformed-task` pins the regression: expect fail + `err=` substring; under the old code it would have validated clean despite containing the broken line
- **Docs drift caught by the same scan**: design doc §11.3's probe-fixture list was missing short-query (added v2.2.9 — README was synced then, the design-doc line was not); the README specs/ tree comment was missing dist-packaging (added v2.3.0)

### Changed

- SKILL.md `version: 2.3.1` (line count and L0 description budget held); README fixture counts 7 → 8 in the tree comment and the verification block
- design doc §11.3 fixture table += `malformed-task` row
- specs/ gains its first 🟡 chain (`scan-fixes`) — `artifact-check.py specs/` now validates 4 chains (3 🔴 + 1 🟡)

## v2.3.0 — 2026-11-16

Adds the release mechanism the v2.2.9 .gitignore comment promised: one command packages the repo into a slim, installable skill bundle; dev-only files can never leak.

### Added

- **scripts/build-dist.py** (pure stdlib): allowlist copy of the runtime surface (SKILL.md + references/** + the three runtime scripts + LICENSE) into `dist/harness-coding/`, a byte-identical verification pass (every file compared to source; missing/extra tree check), and a reproducible release zip `dist/harness-coding-v<version>.zip` (version from SKILL.md frontmatter; fixed zip timestamps and forward-slash entries — two builds of the same tree produce the same sha256; `--no-zip` to skip). Safety: only `dist/harness-coding/` is ever cleaned, `--out` must resolve inside the repo, and the packager excludes itself — the blast radius of a misdirected `--out` is a stray subdir, not lost source. Prints the per-harness install paths on success
- dogfood chain `specs/dist-packaging/` — the third 🔴 sample under continuous artifact-check validation (specs/ now validates 3 chains)

### Changed

- SKILL.md `version: 2.3.0`; README install section documents the build command and the directory tree lists the new script

## v2.2.9 — 2026-11-16

Closes the three consciously-open edge cases from v2.2.8 (review-hardening Deferred D2) — the probe's short-query filter, the exit-2 diagnosis, and the stale .gitignore comment. Each fixed as observed, none as invented.

### Fixed

- **Probe short-query filter** (D2a): match terms of length >= 2 are kept ("go"/"py" are real skill names; the old `len(t) > 2` silently dropped them); if every term is filtered out but the query is non-empty, the raw query is used as a single term so 1-char queries still match. New probe fixture `short-query` proves the regression: a library findable only via its 2-char name returns exit 1 under the old filter, exit 0 now; probe `.expect` supports a per-case `query=` override
- **Exit-2 diagnosis split** (D2b): "no library found at all" and "N root(s) present but no parseable SKILL.md" now print distinct messages (exit code stays 2 — no usable library either way, so the fallback contract is unchanged); the operator can tell a missing library from a broken layout/frontmatter
- **Stale .gitignore comment** (D2c): the `harness-reports/` entry is kept but its comment no longer cites the removed v1 `report.dir` config — it now states the design-doc fact (v1 reports archived, unmigrated by design) and the removal condition; the unrelated uncommitted local `dist/` addition is untouched by this commit

### Changed

- SKILL.md `version: 2.2.9`; README probe-fixture count 3 → 4
- review-hardening Deferred D2 checked off (T15–T18)

## v2.2.8 — 2026-11-16

P3 sweep from the 2026-11-16 review (the review-hardening chain's Deferred D1) — nine small consistency fixes; three edge cases consciously left open (see Left open).

### Fixed

- **derive-report 🟡 view**: intent chains no longer print "(no task entries)" — the view now shows the intent's `Verify:` command and each Intent Additions bullet as verification entries (review F5)
- **Runner output wording**: `PASS fixtures: N artifact cases matched expectations (M non-artifact dir(s) skipped)` — skipped probe dirs are no longer counted as "matched" (review F13); README comment synced
- **Comment-located exemptions don't count**: GATE-NA scanning now strips HTML comments on both sides (declarations and usages) — a commented-out declaration can no longer satisfy the pairing; `broken`'s spec gains a commented trap line and its `err=` assertion guards the regression (review F14a)
- **Adapter/template doc drift** (review F7/F8/F9/F10): opencode §5 now lists the `find-skill.py` allowlist entry; claude-code adapter gains a "last verified" note (parity with codex/opencode); adapter template §4 gains the missing `find_skill` degradation row; the implementer dispatch's coverage line is now threshold-conditional ("never invent a number" parity)
- **Stale estimates & tree** (review F6/F12): design doc G4 / §5.1 / §7 line-count estimates annotated with actuals (validator/probe/view ≈ 246/201/107); README directory tree now lists `specs/`; this entry also records the previously unlogged README Chinese translation (commit e17de01, after v2.2.0)

### Left open (by design)

- Probe short-query filtering (terms ≤ 2 chars dropped), exit 2/1 semantics for a root with no parseable SKILL.md, and the v1-era `harness-reports/` .gitignore entry (entangled with an unrelated uncommitted local change) — recorded in review-hardening Deferred as known limitations

### Changed

- SKILL.md `version: 2.2.8`

## v2.2.7 — 2026-11-16

Review-driven self-consistency pass: the 2026-11-16 per-file review (27 files, all validation scripts re-run) surfaced 4 P2 gaps — all in the validator's own safety net, none in the methodology itself.

### Fixed

- **Exemption-section shape (3 files)**: the v2.2.5 normalization placed `## Gate Exemptions` before `Non-goals:` in the spec template and the gate-na fixture, structurally absorbing Non-goals into the section — both reordered (Non-goals first, exemptions last). The repo's own 🔴 sample `specs/dod-closure/spec.md` still used the pre-normalization inline `Gate Exemptions:` label — normalized to the `## Gate Exemptions` heading (the sample is the copy source future users will actually reach for)
- **Stale debt item**: dod-closure `D1` (multi-turn continuation drill) was completed as the v2.2.5 same-chain append (T7–T9, AC-9) but left unchecked — now checked off with a completion annotation
- **Fixture assertion granularity**: `.expect` gains optional `err=<substring>` lines, each required to appear in one of the reported error lines — `broken` now asserts all 5 error classes (6 error lines). Previously the case asserted only overall pass/fail, so a single silent check regression could hide behind other errors
- **🟡 pairing check was vacuous (real bug, found by the new fixture on its first run)**: for the intent channel, `check_gate_exemptions` scanned the full intent for declarations — the same text the usages live in, so every `GATE-NA(<gate>)` usage auto-declared itself and the pairing check could never fire (the v2.0.3 "full-text scan" fix widened the usage scan but left declarations unscoped). Intent declarations are now scoped to the `## Gate Exemptions` section. Two fixtures close the coverage gap symmetrically: `broken-intent-na` (undeclared usage → must error) and `intent-gate-na` (declared usage → must pass)

### Changed

- README: fixture count 5 → 7（输出计数 8 = 7 用例 + 1 个跳过的探针目录）; fixtures line notes the `err=` assertion format
- SDD-REFACTOR-DESIGN.md §11.3: fixture table synced (gate-na / broken-intent-na rows, per-error-class note, probe-fixtures note)
- New chain `specs/review-hardening/` (spec/plan/tasks) records this pass as a real 🔴 sample; dod-closure stays as the DoD-closure historical chain (AC-8 carries a supersede annotation for the count change)
- SKILL.md `version: 2.2.7`

## v2.2.6 — 2026-11-03

Full-sweep fixes: layered-loading budget compliance + orphaned L3 template.

### Fixed

- **L0 budget violation**: SKILL.md frontmatter description had grown to 105 words across v2.2.x (grill-me wiring, context-first wording), exceeding the §11.1 L0 budget (≤80 words, resident in every session). Trimmed to 76 words with the trigger vocabulary fully preserved (feature/fix/refactor/code review/schema change/changes files on disk, harness-agnostic, proactive trigger, ask-when-uncertain)
- **Orphaned L3 template**: `references/templates/output-contract.md` (the close-out reply contract) was referenced by nothing — unreachable under the layered-loading protocol, which requires upper layers to point to lower ones by path. SKILL.md §6 now carries the reference (per-channel depth + gate-evidence format)
- SDD-REFACTOR-DESIGN.md §10: L0–L3 evidence annotation updated with the word-budget re-check result

### Changed

- SKILL.md `version: 2.2.6`

## v2.2.5 — 2026-11-03

First same-chain continuation (§12 drill completed) + Gate N/A declaration-site normalization.

### Fixed

- **Gate N/A declaration-site drift**: the spec template and the gate-na fixture declared exemptions under an inline `Gate exemptions:` label, while capability-contract §3, all three adapters, the intent template, and SKILL.md §4 all reference a `## Gate Exemptions` section — a template-vs-docs naming drift introduced when v2.0.2 added the exemption protocol. Both now use the `## Gate Exemptions` heading; validation is unaffected (artifact-check full-text scans the spec), but copied-from-template artifacts now match the documented shape
- README verification comment: the fixtures run prints "6 cases matched expectations" (5 artifact cases + 1 skipped probe dir); the comment now says so instead of the stale "5 用例"

### Changed

- §10 of SDD-REFACTOR-DESIGN.md: the multi-turn chain drill item is now checked — this release is itself the first real same-slug continuation of `specs/dod-closure` (follow-up "check the skill again" appended as T7–T9 with AC-7–AC-10, append-only + one supersede annotation). §10 stands at 10/10
- SKILL.md `version: 2.2.5`

## v2.2.4 — 2026-11-03

DoD closure: the §10 acceptance checklist of SDD-REFACTOR-DESIGN.md is finally discharged — with the closure itself run as the project's first in-repo 🔴 dogfood drill.

### Added

- §10 acceptance record: 9/10 items checked with dated evidence. Machine assertions re-run green (`artifact-check.py --fixtures fixtures` 6/6; `find-skill.py --fixtures fixtures/skills` 3/3; SKILL.md 72 lines ≤ 80; `write_report` 0 hits). Manual drills covered by this release's own 🔴 chain `specs/dod-closure/`: clarification gate batch-asked once (3 fuzzy points, single round, answers → spec A1–A3 / plan AD-1–AD-2), merge decision rode ask_user, close-out re-verification re-ran both fixture suites, `derive-report.py` view derived to stdout, no report file written
- `specs/dod-closure/` artifacts committed as the repo's first real 🔴 sample (kept and re-validatable via `artifact-check.py specs/`)
- README verification block: probe self-test command added (`find-skill.py --fixtures fixtures/skills`)

### Left open (by design)

- §10 multi-turn chain drill (same-slug task append + channel-upgrade backfill, §12): stays unchecked until the first real follow-up requirement lands on an existing chain — honest gap, no synthetic simulation (user-confirmed); tracked as D1 in the chain's Deferred

### Changed

- SDD-REFACTOR-DESIGN.md frontmatter status: frozen → implemented (v2.0.0–v2.2.4); DoD verified 2026-11-03
- SKILL.md `version: 2.2.4`

## v2.2.3 — 2026-11-03

Post-release audit pass: stale section cross-references from the v2.2.0 renumbering.

### Fixed

- Adapter cross-references pointed at the wrong section after the v2.2.0 renumbering (which deleted the old §4 conditional-skill tables and shifted everything up): `opencode.md` said `see §6` four times where the target content lives in §7 Known Deviations (directory browsing via `tool.list`, read-before-overwrite, `ask_user` serial batch, subagent built-in tools only), and `codex.md` said `see §5` twice where the target lives in §6 Known Deviations (directory reads via `list_dir`, read-before-overwrite). `claude-code.md` was already correct. All six pointers now resolve to the Known Deviations section; `version: 2.2.3`

## v2.2.2 — 2026-11-03

Post-deployment audit pass: probe dedup + doc sync.

### Fixed

- `find-skill.py`: copies resolving to the same real path (junction/symlink aliases of one physical library, the now-recommended deployment) are counted once — previously every skill was listed twice and drift logic saw phantom duplicate roots. Drift detection across genuinely distinct directories is unchanged
- README: clarification gate now mentions the `grill-me` conditional-skill delegation (§2 parity); dropped the fragile SKILL.md line-count annotation; probe description notes dedup
- SKILL.md §7 static fallback wording aligned with sibling entries; `version: 2.2.2`

## v2.2.1 — 2026-11-03

Clarification-gate conditional skill wired in; deployment drift eliminated via junctions.

### Added

- Companion skill `grill-me` v1.0.0 (installed in `~/.agents/skills`): sharp-question **technique library** for the clarification gate — owns *how to ask* (decision-forcing, bounded questions with declared landing spots; ≤ 7 per batch; assumptions listed for veto), while the gate (SKILL.md §2) keeps *filtering* (assumption vs question) and *collection* (one round, answers → AC/AD)
- SKILL.md §2: clarification gate may delegate question drafting to a question-technique skill found via `find_skill`; §7 static fallback gains a `grill-me` row (clarification gate, 🟡/🔴 scope fuzzy); `version: 2.2.1`

### Fixed (deployment, outside the repo)

- Skill-library drift root-caused: `~/.claude/skills` is now a junction → `~/.agents/skills`, and `~/.agents/skills/harness-coding` is a junction → this git repo — single source of truth, both hosts always see the repo version (old v1.0.0/v2.1.0 copies kept as backups outside the library: `~/.claude/skills.bak-v1.0.0-20261103`, `~/.agents/skills-backups/`)
- `find-skill.py` probe re-verified post-fix: no drift warning, both hosts resolve `harness-coding` v2.2.x

## v2.2.0 — 2026-11-03

Skill-loading architecture: **context-first resolution**. The optional capabilities `find_skill` / `web_search` become semantic anchors resolved against the live conversation context; adapters no longer carry any skill-loading logic.

### Changed

- SKILL.md §7 rewritten: context-first resolution rule (the live tool list wins over adapter hints; deviations recorded) + the static conditional-skill table moves here from the adapters; `version: 2.2.0`
- Capability contract: `find_skill` = three-tier resolution (native skill mechanism → `scripts/find-skill.py` probe → explicit failure); degradation now distinguishes **library absent** (recorded as `skill library unavailable`, an environment flag) from **no match** (straight to the static table) — previously both degraded silently and indistinguishably
- Contract adds the context-first resolution principle: capability names are semantic anchors, never implementations; on conflict the live context wins

### Removed (from adapters)

- All `find_skill` capability-mapping rows (glob paths + frontmatter-read recipes). These were the only contract rows referencing **machine-local state** — and the documented copies had already drifted in deployment (a stale v1.0.0 copy shadowing the current v2.x in another location)
- §4 conditional-skill mapping tables from all three adapters and the template (content moved to SKILL.md §7); sections renumbered
- Kept deliberately: `web_search` rows — genuinely harness-specific setup knowledge (Codex `config.toml` flag, opencode MCP/curl fallback)

### Added

- `scripts/find-skill.py` (~210 lines): context-first fallback probe — scans standard skill-library locations (`~/.agents/skills`, harness dirs, project dirs), matches a query against frontmatter, and reports **same-name/version drift** (exit 0 hit / 1 no match / 2 no library). Verified live: flags the exact `harness-coding` v2.1.0-vs-v1.0.0 split observed in deployment
- `fixtures/skills/`: probe self-test (drift / no-drift / empty cases); `artifact-check.py --fixtures` now skips non-artifact fixture dirs instead of crashing on them
- Permission allowlists: `find-skill.py` added (opencode.json; `.claude/settings.json` restored — it had gone missing)

### Migration (custom adapters)

Delete your adapter's `find_skill` mapping row and §4 table. Harness-specific conditional skills worth keeping: either install them into the host's skill library (so the native mechanism / probe finds them) or keep an optional override note in the adapter — the default table lives in SKILL.md §7.

## v2.1.0 — 2026-10-24

**Full English pass** — all Chinese removed from the project (docs, templates, scripts, fixtures). Protocol-identifier change: **breaking for artifacts created under ≤2.0.x** (they fail validation until migrated).

### Changed (breaking for existing artifacts)

- Artifact protocol identifiers are now English: `需求:` → `Requirement:`, `意图:` / `验证:` → `Intent:` / `Verify:`, `输出:` → `Output:`, `## 门禁豁免` → `## Gate Exemptions`, `## 意图追加` → `## Intent Additions`, `## 特征测试基线` → `## Characterization baseline`
- `artifact-check.py` parses the English identifiers; error messages fully English
- `derive-report.py` output headings English (`Traceable view` / `Requirement` / `Change List` / `Verification Results` / `Remaining Risks (Deferred)`)
- All four artifact templates, all fixtures, and all docs (README, SDD design doc, CHANGELOG references) translated
- refactor-flow fixture now carries a baseline AC (AC-3) + matching task, making it a protocol-correct 🔴 refactor sample
- SKILL.md `version: 2.1.0`

### Migration

Artifacts created under ≤2.0.x: rename the protocol fields per the mapping above (or re-draft from the current templates); then `artifact-check.py specs/` must pass.

## v2.0.3 — 2026-10-24

Post-v2.0.2 consistency sweep: fixes the drift that pass introduced, plus two real gaps in the Gate N/A protocol. Non-breaking patch.

### Fixed

- **Explorer append/replace contradiction (7 files)**: the spec template's Background placeholder is **replaced**, but SKILL.md, contract §4, dispatch-explorer.md, all three adapters and the adapter template still said "append". All synchronized to replace.
- **SKILL.md §3 vs dispatch templates**: the Context step is now stated as `spawn_agent`-only with the inline-mode exception, matching the templates.
- **Gate N/A scope semantics**: declarations must state scope — chain-wide exemptions apply at close-out re-verification too; task-scoped ones do not (the full run still executes that gate). When in doubt, treat as task-scoped. Output-contract shows how exempted gates appear in the closing reply.
- **🟡 GATE-NA validation blind spot**: `check_gate_exemptions` now scans full artifact text (minus Deferred/Review), not just `T<n>` lines — intent-channel exemption usages can no longer escape the pairing check.
- `derive-report.py`: dropped the `-- .` path restriction so the diff is correct regardless of the caller's working directory.
- Version/frontmatter drift: SKILL.md `version: 2.0.3`; README fixture count (5), SKILL.md line count, explorer replace semantics, and the new gate mechanisms synced.

### Added

- plan template: characterization-baseline section (mandatory for behavior-preserving refactors, delete otherwise) — the baseline now has a concrete home.

## v2.0.2 — 2026-10-24

Quality-gate scenario adaptation + inline-mode dispatch fix. Non-breaking patch over v2.0.1.

### Fixed

- **Inline-mode dispatch contradiction**: the mandatory Context step (v2.0.1) now scopes to `spawn_agent` dispatches only — in inline mode the orchestrator already wrote/holds the artifacts, forcing it to re-read them was pure waste. All three dispatch templates carry the scope note.

### Added

- **Gate N/A protocol** (contract §3, spec/intent Gate Exemptions section, artifact-check pairing): a non-applicable gate is never silently skipped — declare `- GATE-NA(<gate>): <reason>` in the spec/intent, reference `GATE-NA(<gate>):` in the task output; `artifact-check.py` errors on an undeclared skip. Fixes the "modifying SQL forces type-check" overload.
- **Incremental per-task gates** (🟡/🔴): lint/format/type in full + affected test subset; full suite stays mandatory at close-out re-verification. Fixes the "5-task flow = 30 gate calls" time cost.
- **Coverage threshold source**: project-declared (e.g. `fail_under` in `pyproject.toml`), referenced in adapter gate tables; none declared → plain pass/fail, never invented. Fixes the "patch on an old codebase fails whole-repo coverage" deadlock.
- **Characterization-test baseline** for behavior-preserving refactors (🔴): plan must build the baseline first; one AC = "baseline tests pass unchanged". Closes the missing "behavior did not change" gate.
- `fixtures/gate-na`: legal-exemption case; `broken` gains an undeclared-exemption error (6 error classes now covered).

### Changed

- spec template: Background placeholder semantics clarified (explorer **replaces** the placeholder, not appends); gate-exemption section added; refactor AC requirement noted.
- `.gitattributes` added (`* text=auto eol=lf`) to stop CRLF churn on Windows.

## v2.0.1 — 2026-10-24

Dispatch-protocol hardening: close a real gap where a sub-agent could start work without reading the artifacts, missing already-confirmed assumptions/ACs/non-goals. Non-breaking patch over v2.0.0.

### Added

- **Mandatory Context step** at the head of all three dispatch templates (`dispatch-explorer.md` / `dispatch-implementer.md` / `dispatch-reviewer.md`): the sub-agent must `read` the relevant artifacts before any work, with role-differentiated targets:
  - explorer: `read specs/<slug>/spec.md` (Background still empty is expected, not an error)
  - implementer: `read` all three artifacts + same-layer same-shape files; task id must be present in `tasks.md` else refuse
  - reviewer: `read` all three artifacts + cross-check diff against the AC ids claimed; 📋 plan-validation reads the plan document directly
- SKILL.md §3 strengthened: explicit statement that context flows through artifacts, never through parent-session summaries — the `spawn_agent(role, prompt)` prompt carries only a task pointer + role discipline

### Why not summaries

Summaries are lossy (the model decides "what's key"), unverifiable (no machine check for completeness), and break context isolation by leaking parent-session content into the sub-agent's window. Artifacts are the single source of truth: structured, id-addressable (AC/T/R/D), and continuously fresh across continuation turns.

## v2.0.0 — 2026-10-24

Artifact-driven rewrite (SDD), per `SDD-REFACTOR-DESIGN.md` (frozen). Breaking change: the v1 reporting protocol and its reports are not migrated.

### Changed

- SKILL.md rewritten 174 → 61 lines: session classification + channel×artifact matrix + continuation protocol; methodology references only capability names
- Capability contract: 7 required (`write_report` deleted) + 5 optional — `find_skill` / `web_search` added, `run_quality_gate` removed, `ask_user` extended to batch `questions[]` with serial-round degradation
- Adapters slimmed: report config rows removed; `find_skill` / `web_search` mappings added; static conditional-skill table repurposed as the `find_skill` fallback; closing rule (open blocker/major blocks closing) declared
- Dispatch templates: roles get artifact homes (explorer → spec Background; implementer → tasks checkboxes with pasted output; reviewer → `## Review` section)

### Added

- Artifact layer: `specs/<slug>/` with `spec.md` / `plan.md` / `tasks.md` (🔴) and single-file `intent.md` (🟡); AC/T/R/D id conventions; Deferred = remaining risks as open checkboxes
- `scripts/artifact-check.py` (~170 lines): artifact schema, AC↔T closure, evidence-with-check, Review open-blocker closing guard; `--fixtures` runner
- `fixtures/`: 4 cases (fix-typo / add-validation / refactor-flow / deliberately broken) with `.expect` markers
- `scripts/derive-report.py`: on-demand traceable view from tasks + merge-base diff (stdout, never persisted)
- Clarification gate (assumptions vs questions, batch one-round ask) + info-gathering layer; continuation protocol (slug ownership, channel-upgrade backfill, AC append-only)
- Close-out re-verification (full gates before closing) and merge ask_user restored from v1 steps 8/10

### Removed

- The v1 reporting protocol state machine and its machinery: `scripts/report_lib.py`, `scripts/smoke-report.py`, `scripts/consistency-check.py`, `scripts/workflow-check.py`; `templates/write-report.md`, `templates/report-template.md`; runtime config `report.dir` / `report.prefix` / `report.on_disk`; per-task report versioning, collision guard, archive, inline-only mode

## v1.0.0 — 2026-08-20

Initial release of the universal harness-agnostic coding orchestration skill (MIT license).

### Added

- Session classification, tiered channels (🟢 light / 🟡 standard / 🔴 full / 📋 findings-only), role dispatch (explorer / implementer / reviewer), quality gates, and a five-section traceable report
- Capability contract (8 required + 4 optional capabilities) with adapter layers for Claude Code, opencode, and OpenAI Codex, plus an onboarding template
- Report protocol: per-task versioning, DONE phase markers, interruption recovery, archiving, inline-only mode, and same-task concurrent-init collision guard
- Validation scripts (pure standard library, zero third-party deps): `smoke-report.py`, `workflow-check.py`, `consistency-check.py`
- MIT license

### Fixed (review-driven hardening)

- `resume_from` misread hand-edited DONE markers carrying trailing whitespace as incomplete
- `append_phase` / `resume_from` could target report content that merely quoted a phase marker; matching is now anchored to standalone lines and fenced code blocks are skipped
- `truncate_agent` kept `#`-prefixed shell comments as "heading structure" at the expense of real content
- `claim_filename` accepted a report_dir missing its trailing slash and unsanitized (path-traversal) slugs; both are now normalized/rejected
- `emit_inline` close-only path dropped the explicit inline-only report marker
- Plan/design deliverables are mapped to the findings-only channel with an explicit plan-validation flow
- Multi-turn cross-channel intent escalation now closes the lower-channel report as abandoned and starts a fresh one at the new channel
- Channel-skip marker literal unified to the concrete `(<channel> skipped)` form; change-list literal unified to "none — findings-only"
- `ask_user` "required" semantics clarified for headless harnesses; degradation rows added to the adapter template and adapters
