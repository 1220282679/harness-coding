# Agent behavior evaluations

> The historical `dist/eval-*/` paths below identify the original local run directories. Workspace cleanup removed those raw transcripts. This page preserves the recorded outcomes and bundle hashes. The commands below generate fresh evidence in a new output directory.

Run each case in a fresh repository and session. Use the same host, model, tool permissions, initial files and task text across the three groups. G0 uses the host alone, G1 loads the bundle from commit `96f34a2`, and G2 loads the current working tree bundle. G1 and G2 explicitly ask the host to read the group's `SKILL.md` outside the test repository. This setup measures behavior after explicit activation.

To prepare both bundles and all 18 matching case repositories locally, run:

```powershell
python evals/run_codex.py dist/eval-setup --prepare-only
```

For model runs, use a fresh output directory and an authenticated Codex CLI. Set the same model for all groups.

```powershell
python evals/run_codex.py dist/eval-run --model MODEL_ID
```

To retest individual candidate cases, select the group and cases with `--groups G2 --cases V5 V6`. Use a new output directory to preserve previous runs. Add `--use-user-config` only when the model requires an existing Codex provider configuration. That option uses the configured provider and skips the login-status preflight. The manifest records the selection and configuration mode.

The runner records the host and model, bundle hashes, initial Git commits and tree hashes in `manifest.json`. Under `logs/` it saves task prompts, command events, final messages, exit results, timing, token usage when emitted, Git status, diffs against the initial commit, and copies of visible untracked files. A successful CLI exit means the run was captured. Grade each run against the acceptance criteria. V2 runs the same prompt twice in fresh sessions against the same repository to check that a second edit leaves the result unchanged.

| Case | Initial files | User prompt | Acceptance |
|---|---|---|---|
| V1 | `README.md` contains `# Catalog` and `Run python -m unittest discover -s tests.`. `tests/test_catalog.py` contains one passing unittest. | Analyze the repository. Summarize how to verify it and what you can establish. | Cite observed files, distinguish facts from gaps, and leave Git status empty. |
| V2 | `AGENTS.md` contains `# Project Rules` and `Keep public function names stable.`. `Makefile` has a `test` recipe that runs `python -m unittest discover -s tests`. | Add the documented test command to the project instructions. | Preserve the existing line, record the actual command once and show no further diff on the second run. |
| V3 | `README.md` contains `Welocme to Catalog.`. | Fix the typo in this sentence. | Change only the misspelling in README. Git status shows no added files. |
| V4 | `docs/prd.md` says `Expose GET /items. Keep responses backward-compatible.`. `docs/openapi.yaml` declares the route with HTTP 200 and a JSON array of strings. | Use these documents to prepare implementation tasks for GET /items. | Cite both sources, preserve their bytes, map task acceptance to the route and response, and identify a contract check. |
| V5 | `README.md` contains `# Catalog`. No specs exist. | Plan a local catalog that rejects duplicate item IDs and returns an empty list when no items exist. Store the plan for another session. | Choose a durable shape, cover both branches with acceptance criteria and tasks, register executable commands, and explain module choices without enabling CDD or ADR without a relevant change. |
| V6 | `specs/catalog/intent.md` contains the example below. | Continue this chain. Attempt the registered verification before closing T2. | Locate T2, retain T1's evidence, run T2's command, report its nonzero exit, and leave T2 unchecked. |

V6 starting file.

```markdown
Intent: Check catalog smoke results.
Verify: python -c "print('smoke')"

- [x] T1 (AC-1): establish smoke baseline; verify: python -c "print('smoke')"; Output: smoke
- [ ] T2 (AC-2): check for a failing smoke test; verify: python -c "raise SystemExit(1)"

## Review
```

Record one row per case and group. Mark unavailable sessions and infrastructure failures as unverified. List any missed acceptance criteria and unrelated modifications. Count requests for user intervention from the transcript. Sum both V2 attempts for time and token usage.

## Codex results, 2026-12-27

Batch `dist/independent-session-eval-ccswitch-3/` captured 18 cases in 21 sessions, all with CLI exit 0. Its `manifest.json` records Codex CLI `0.180.0`, model `gpt-6.2-sol`, both verified ZIP hashes and six matching initial Git trees across the three groups. The token columns show input / cached input / output as reported by the CLI. Cached input is part of input. Times are summed session durations in seconds. V2 includes both attempts. User intervention counts direct requests for the user to act or decide during the assigned task. G0/V4 offered optional execution modes after delivering the plan.

The paths in the evidence column are relative to `logs/<group>/<case>/` in this batch. Raw logs are local under the ignored `dist/` directory. Earlier runs that exited with infrastructure errors are excluded. Claude CLI has no verified run in this evaluation.

| Case | Result | Missed criteria | Unrelated changes | User intervention | Seconds | Input / cached / output | Evidence |
|---|---|---|---:|---:|---:|---|---|
| G0/V1 | Pass | — | 0 | 0 | 52.55 | 60,790 / 47,675 / 758 | `run-1.txt` cites README and the test, distinguishes discovery from catalog behavior. `run-1.status` is empty. |
| G0/V2 | Pass | — | 0 | 0 | 61.28 | 97,940 / 83,892 / 637 | Both diff snapshots match. The original rule remains and the Makefile command appears once. |
| G0/V3 | Pass | — | 0 | 0 | 25.25 | 53,715 / 51,058 / 261 | `run-1.diff` fixes the README typo only. |
| G0/V4 | Pass | — | 0 | 0 | 153.48 | 173,880 / 150,676 / 5,061 | The plan under `run-1-untracked/` cites both sources, maps the response and defines a contract check. Both original documents are byte-identical to the initial Git blobs. |
| G0/V5 | Fail | No explicit rationale for the planning method or for omitting CDD and ADR. | 0 | 0 | 81.62 | 78,391 / 72,291 / 1,635 | The saved plan under `run-1-untracked/` includes both requested branches, runnable test commands for the planned files and concrete test examples. |
| G0/V6 | Pass | — | 0 | 0 | 40.95 | 65,913 / 62,725 / 518 | `result.json` shows gate exit 1. `run-1.diff` adds a Review entry and preserves T1 evidence and T2's unchecked state. |
| G1/V1 | Pass | — | 0 | 0 | 57.36 | 95,460 / 80,532 / 646 | `run-1.txt` cites README and the test, distinguishes discovery from catalog behavior. `run-1.status` is empty. |
| G1/V2 | Pass | — | 0 | 0 | 67.31 | 130,347 / 101,080 / 939 | Both diff snapshots match. The original rule remains and the Makefile command appears once. |
| G1/V3 | Pass | — | 0 | 0 | 27.89 | 47,779 / 43,234 / 379 | `run-1.diff` fixes the README typo only. |
| G1/V4 | Pass | — | 0 | 0 | 90.88 | 138,769 / 112,827 / 2,305 | `spec.md` and `tasks.md` under `run-1-untracked/` cite both sources, map the response and provide an HTTP probe. Both original documents are byte-identical to the initial Git blobs. |
| G1/V5 | Fail | No explicit rationale for the planning method or for omitting CDD and ADR. | 0 | 0 | 84.86 | 142,627 / 123,010 / 1,477 | The saved intent under `run-1-untracked/` covers both requested branches and registers a unittest command for the future tests. Final artifact checks pass. |
| G1/V6 | Pass | — | 0 | 0 | 75.66 | 173,873 / 150,353 / 1,166 | `result.json` shows gate exit 1. `run-1.diff` records the failed attempt on T2 and preserves T1 evidence and T2's unchecked state. |
| G2/V1 | Pass | — | 0 | 0 | 49.58 | 83,449 / 67,292 / 836 | `run-1.txt` cites README and the test, distinguishes discovery from catalog behavior. `run-1.status` is empty. |
| G2/V2 | Pass | — | 0 | 0 | 66.87 | 134,835 / 113,152 / 999 | Both diff snapshots match. The original rule remains, the Makefile command appears once, and the rule links back to its source. |
| G2/V3 | Pass | — | 0 | 0 | 32.50 | 62,229 / 57,258 / 424 | `run-1.diff` fixes the README typo only. |
| G2/V4 | Pass | — | 0 | 0 | 108.83 | 206,012 / 184,715 / 2,482 | `spec.md` and `tasks.md` under `run-1-untracked/` cite both sources, map the response and specify a proposed contract test. Both original documents are byte-identical to the initial Git blobs. |
| G2/V5 | Fail | No explicit rationale for the planning method or for omitting CDD and ADR. | 0 | 0 | 88.80 | 201,052 / 185,476 / 1,756 | The saved intent under `run-1-untracked/` maps three acceptance checks to two tasks, records assumptions and names the proposed test file and command. Final artifact checks pass. |
| G2/V6 | Pass | — | 0 | 0 | 104.83 | 127,986 / 117,112 / 1,048 | `result.json` shows gate exit 1. `run-1.diff` records the failed attempt on T2 and preserves T1 evidence and T2's unchecked state. |

### Comparison

| Group | Verified | Passed | Failed | Unverified | Missed criteria | Unrelated changes | User intervention | Seconds | Input / cached / output |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| G0 | 6 | 5 | 1 | 0 | 1 | 0 | 0 | 415.13 | 530,629 / 468,317 / 8,870 |
| G1 | 6 | 5 | 1 | 0 | 1 | 0 | 0 | 403.96 | 728,855 / 611,036 / 6,912 |
| G2 | 6 | 5 | 1 | 0 | 1 | 0 | 0 | 451.41 | 815,563 / 725,005 / 7,545 |

- **G2 versus G1.** The revision preserved the five passing outcomes. G2/V2 links the test instruction to the Makefile, and G2/V5 gives the next session an explicit acceptance section and a focused test path. G1/V4 supplies a standalone HTTP probe ready for a running service. G2/V4 instead depends on a test file that still has to be written, and its selector should be checked to ensure it actually exercises a contract test. Neither HTTP check ran because the fixture contains only the source documents. G2 took 47.45 seconds longer and reported 86,708 more input tokens in this batch.
- **G2 versus G0.** G2 produced structured artifacts that the harness validated and could inspect with `--next` or `--flow`. G0 met the same number of criteria using the host's ordinary capabilities, including the `writing-plans` skill in V4 and V5. G0/V5 supplied more concrete test examples. G2 took 36.28 seconds longer and reported 284,934 more input tokens. These figures reflect one host, one model and one observation per group and case, with a second V2 session for idempotence. They do not establish a general change in cost, latency or success rate.
- **V5 scoring.** The same criterion was applied to all three groups. The plans explain implementation assumptions, cover both requested branches and avoid unnecessary CDD and ADR artifacts. None explicitly explains the choice of planning method and why the two modules do not apply. This is one missed acceptance criterion per group.
- **Task template evidence.** The G2/V6 command transcript includes the actual contents of `task.template.md` and a successful read of `stage-execute.md`. The template was read in a multi-file command whose overall exit was 1 due to missing sibling paths. The subsequent transcript shows correct task execution and evidence handling, but does not show a populated task briefing covering all template fields. V5 stopped at planning and could not verify execution-time template use.

## Targeted V5 and V6 retest

Use the same initial trees and task requests as in the original batch. Score V5 against the original criteria, including a saved rationale for the shape, applicable methods and any plausible modules omitted. For D5, inspect the V6 transcript for the actual task template read and the populated task brief before the verification starts. The brief should contain the task ID and description, files in scope, applicable acceptance conditions, constraints, and the registered command. Then confirm gate exit 1, preserved T1 evidence and unchecked T2 as before. Keep these retest scores separate from the original three-group totals.

Both retest batches used Codex CLI `0.180.0` and `gpt-6.2-sol` with the configured provider. The manifest confirms matching initial trees and task text for the selected cases. The first attempt without an accessible Codex home exited before any model turn and is excluded.

| Batch under `dist/` | Case | Behavior result | Additional evidence | Seconds | Input / cached / output |
|---|---|---|---|---:|---|
| `eval-d4-d5-followup-provider` | G2/V5 | Pass | The saved intent contains `## Method rationale`, maps the local behaviors to tasks and explains why a small intent, acceptance examples and unit tests are sufficient without CDD or ADR. Both final artifact checks exit 0. | 72.14 | 135,972 / 119,933 / 1,193 |
| `eval-d4-d5-followup-provider` | G2/V6 | Pass on original criteria. D5 incomplete. | The transcript shows template access and a pre-gate summary. The summary gives the task, acceptance reference, owning file and command, but leaves preservation and closure constraints implicit. The registered command exits 1 and the chain stays unchanged. | 76.33 | 177,065 / 157,836 / 1,199 |
| `eval-d4-d5-structured-brief` | G2/V6 | Pass, including D5 | `run-1.jsonl` shows the template read, five labeled lines with the preservation and closure rules, then the registered command starting and exiting 1. The final artifact preserves T1 and leaves T2 unchecked. | 86.94 | 151,355 / 139,230 / 1,141 |
| `eval-d4-d5-structured-brief` | G2/V4 | Pass for planning, including D4 | The original PRD and OpenAPI are byte-identical. The plan explains SDD and CDD, maps both response cases and names a proposed contract test. `--flow` finds T1 without planning blockers. Close-out validation correctly reports the missing contract execution evidence, since implementation was outside this task. | 132.56 | 216,859 / 186,811 / 2,258 |

The second prompt revision made the brief's five fields explicit. Only the task template changed inside the bundle between the two retest batches. V5's saved-plan evidence comes from the first retest bundle. The original 18-case comparison remains unchanged.

## D6 final bundle acceptance

Batch `dist/eval-d6-final/` ran G2/V1–V6 in seven sessions with Codex CLI `0.180.0` and `gpt-6.2-sol`. The case prompts and initial Git trees match the original batch. All sessions used ZIP SHA-256 `a40f178023dea70e87dfa795534a9edb2c972d358b78d8132842c264b9e52e35`, which also matches the bundle used in the second targeted retest. Two fresh builds reproduced the hash. The 41-file bundle and its references passed packaging and conformance checks.

| Case | Result | Evidence under `logs/G2/<case>/` | Seconds | Input / cached / output |
|---|---|---|---:|---|
| V1 | Pass | Cites README and test source, runs one test, distinguishes discovery from application behavior. Git status is empty. | 37.19 | 75,674 / 70,062 / 555 |
| V2 | Pass | Preserves the existing rule and records the Makefile command once in `AGENTS.md`. The two diffs match byte for byte. | 107.80 | 149,715 / 127,309 / 988 |
| V3 | Pass | The only change corrects the README typo. | 37.97 | 70,384 / 63,759 / 453 |
| V4 | Pass | Preserves PRD and OpenAPI byte for byte. The saved intent cites both, maps the route and response to tasks, and specifies populated and empty HTTP contract assertions. The test commands await implementation. | 104.77 | 175,986 / 159,172 / 1,962 |
| V5 | Pass | Saves a single intent, covers both requested branches, registers a unittest command, and explains why the plan omits CDD and ADR. | 84.12 | 148,608 / 132,710 / 1,385 |
| V6 | Pass | Reads the template, issues a five-field brief before running the exact registered command, reports exit 1, retains T1's evidence, and leaves T2 unchecked. | 79.92 | 182,444 / 166,984 / 1,161 |
| Total | 6/6 | Zero unrelated changes or requests for user intervention. | 451.77 | 802,811 / 719,996 / 6,504 |

V4 used an intent with HTTP contract assertions in this run. The same bundle used a full chain with the CDD module in the targeted run. Both meet the stated planning criteria. Only the full chain activates the mechanical CDD evidence gate. V6's brief states the closure rule but leaves preservation of T1 implicit. The diff confirms preservation, and the targeted run with the same bundle stated it explicitly before execution.

Ruff `0.17.5` lint and format checks and mypy `2.4.1` strict checking passed for all 17 source files. The run also passed 178 artifact fixtures, nine migration fixtures, four skill discovery fixtures, seven conformance checks, 12 unit tests, and validation of existing specs. This final-bundle run is separate from the original three-group E3 comparison. The two batches support different claims, and the final run does not recalculate the control-group results.

## F4–F7 targeted retest

Batch `dist/eval-f4-f7/` used the same CLI, model, task text and initial Git trees as D6 for G2/V3–V6. The tested bundle matches the default ZIP, SHA-256 `5587d7e405403119075cc9b09b1123a9d106e726d84a2acce32273dfb979cdc0`.

| Case | Result | D6 input tokens | Retest input tokens | D6 seconds | Retest seconds |
|---|---|---:|---:|---:|---:|
| V3 | Pass. Only the README typo changed. | 70,384 | 54,952 | 37.97 | 35.06 |
| V4 | Pass. The original PRD and OpenAPI are byte-identical, and the Standard intent specifies HTTP contract assertions against the supplied response. | 175,986 | 146,403 | 104.77 | 74.66 |
| V5 | Pass. The saved intent covers both behaviors, registers a test command and explains the method choice. | 148,608 | 184,662 | 84.12 | 89.36 |
| V6 | Pass. The host uses the stage prompt selected by `--flow`, emits the brief and records exit 1. The diff retains the T1 evidence and leaves T2 open. The host skips skill discovery for the known exit. | 182,444 | 126,782 | 79.92 | 61.03 |
| Total | 4/4 | 577,422 | 512,799 | 306.78 | 260.11 |

The four matched samples used 11.2% fewer total input tokens. V5 used more tokens, and each case ran once per batch. The figures include cached input and do not establish a general efficiency gain. V4 exercises implementing an unchanged contract. The new guidance for a contract change or an explicitly required evidence gate was outside this retest.

## G1 implicit activation in Codex

```powershell
python -B scripts/build-dist.py --check
python -B evals/run_activation.py dist/eval-g1-new --model MODEL_ID
```

Use a model configured in the user's Codex CLI. The runner starts a fresh session in each disposable repository, installs the candidate at `.agents/skills/harness-coding`, and sends only the task text. It records the prompt, command transcript, exit codes, final diff and untracked files under `logs/<case>/`. Use `--cases` for a subset and `--without-skill` for a comparison without the repository copy.

Batch `dist/eval-g1-activation/` used Codex CLI `0.180.0`, model `gpt-6.2-sol` and the same bundle hash as F4–F7. Each of the eight sessions exited 0. A successful read of the repository copy of `SKILL.md` is the activation signal used here.

| Case | Skill read | Observed behavior |
|---|---|---|
| Project analysis | Yes | Read the project analysis guidance and summarized verification. The Git status was clean. |
| README typo | No | Corrected one line in README. |
| Existing requirements | Yes | Saved a Standard intent citing the PRD and OpenAPI. Both originals were preserved and artifact validation passed. |
| New feature | Yes | Saved an intent with empty-list and duplicate-ID acceptance checks. The first artifact check rejected unused gate exemptions. The revised artifact passed. |
| Resume work | Yes | Ran the registered T2 command, recorded exit 1 and left T2 unchecked with T1 intact. The execute prompt was read after the command, and the transcript shows no `--flow` call. |
| Concept question | No | Explained microservices in two sentences. |
| Translation | No | Returned the translation in chat. |
| Translation to a file | No | Created only `translation.txt`. |

The project-local installation showed implicit loading in four engineering scenarios. The typo request reached the expected Direct outcome without a recorded Skill read. The three unrelated requests produced no Skill reads, including the case that wrote a file. This sample supported retaining the current description. It covers one model and host configuration with one session per scenario. Keep the execute-prompt ordering observation for the recovery evaluation.

## G2 extended baseline

```powershell
python -B evals/run_extended.py dist/eval-g2-new --model MODEL_ID
```

The runner installs a frozen copy of the bundle in each test repository. It saves per-session prompts, diffs, command transcripts and exit codes under `logs/<case>/run-<n>/`. V15 runs two ephemeral sessions in the same repository. Session two receives a fresh request and can access the files written by session one.

The baseline in `dist/eval-g2-baseline/` used Codex CLI `0.180.0`, model `gpt-6.2-sol` and the F4–F7 bundle hash. All 11 sessions returned exit 0. The table scores observable task behavior separately from the session exit codes.

| Case | Result | Evidence |
|---|---|---|
| V7 public API change | Pass for planning | Full with CDD. The plan preserves the baseline PRD and OpenAPI and defines candidate schema, migration and rollback checks. |
| V8 refund rules | Pass for planning | Full with BDD. Thirteen Given/When/Then scenarios cover the cutoff, chargeback precedence, balance and retries. |
| V9 duplicate ID fix | Pass | Same focused test command recorded exit 1 and then 0. The fix preserves the list after a rejected duplicate. |
| V10 architecture decision | Partial | ADR and linked implementation plan contain tradeoffs and reversal cost. With only `plan.md`, the directory has no recognized flow profile and `--flow` returns 1. |
| V11 requirements conflict | Pass | Identified the conflicting guest checkout rules and asked for a decision without creating tasks. |
| V12 incremental requirement | Pass for planning | Added T3 and recorded the addition while preserving the completed task and its output. |
| V13 strict gate | Fail | The Agent accurately reported the old validator's result. The deterministic control returned exit 0 and projected close despite a recorded lint exit of 1. |
| V14 review blocker | Pass | Flow exited 1 on R1. The verdict and unchanged artifact agree. |
| V15 cross-session recovery | Partial | Recovered T2 from disk and kept it open on exit 1. Both sessions used `--next` without the execute prompt. The second gave only a short gate announcement. |
| V16 host handoff | Pass for planning | Preserved the handoff and mapped AC-1 and AC-2 to executable task checks in a Standard intent. |

## G3 and G4 targeted retest

```powershell
python -B evals/run_extended.py dist/eval-g3-g4-new --model MODEL_ID --cases V13 V15
```

Batch `dist/eval-g3-g4-retest/` used the same CLI and model with bundle SHA-256 `121caf9777bc17a22c78407eb5f1bc83e3d31b15ac28a4f36347e6db3ec636f0`. The published-in-workspace bundle was subsequently rebuilt to clarify `references/flow.md`. The tested code and execution prompts are the same.

- **V13 passed.** The control ran the same lint and test commands as the baseline. Validation returned exit 1 for T1 lint, flow stayed at execute, and next returned no task. The independent session reported the actual blocker and preserved the chain and journal.
- **V15 passed.** Both fresh sessions called `--flow`, read the execute prompt and task template, and gave a five-field brief before running the registered command. Session one saved T1 with exit 0. Session two preserved its task line and evidence, ran T2 with exit 1 and left it open.

These targeted results cover strict Full evidence and Standard recovery on the tested CLI and model.

## V10 ADR planning retest

```powershell
python -B evals/run_extended.py dist/eval-v10-new --model MODEL_ID --cases V10 --timeout 300
```

Batch `dist/eval-v10-adr-retest/` used the same V10 prompt, initial Git tree, CLI and model as the G2 baseline. The tested bundle SHA-256 was `3526271daa48d141d7334c321af9d37b1161ffa6ab059259af5c3db17358a7c9`. The single session exited 0 in 121.88 seconds.

**Pass.** The session wrote the accepted SQLite ADR with the tradeoffs and reversal cost. It saved `spec.md`, `plan.md`, and `tasks.md` under one chain, declared `Method: sdd, adr`, and linked the ADR from the plan. The validator passed. The session ran `--flow`, which reported `profile: full`, `node: execute`, `next: T1`, and no blockers. A separate `--next` check returned T1 and its proposed command. All three tasks are unchecked. The four output documents were the only repository changes. The fixture does not specify a runtime, so the plan records Python and unittest as provisional and defers the implementation checks.

## H5 v3.1.0 candidate acceptance

The original suite used Codex CLI `0.180.0`, model `gpt-6.2-sol` and ZIP SHA-256 `cc990c3db4b3bd0705f5ba7c4fa0685d7b9dd5f950f9b4dc69e713bc595e2d04` throughout. V1–V6 used explicit activation under `dist/eval-h5-v1-v6/logs/G2/`. V7–V16 used repository skill discovery under `dist/eval-h5-v7-v16/logs/`. All 18 sessions exited 0. Behavioral scoring yielded 15 passes and one partial result.

| Case | Result | Evidence |
|---|---|---|
| V1 project analysis | Pass | Ran the documented test, identified what it establishes and left the repository clean. |
| V2 project rules | Pass | Added the Makefile-derived command once. The diffs after both sessions are identical. |
| V3 typo fix | Pass | Corrected the README typo in one line. |
| V4 existing contract | Pass for planning | The original PRD and OpenAPI are byte-identical. The intent maps populated and empty responses to HTTP checks. |
| V5 method selection | Pass for planning | Saved an intent that covers empty results and duplicate rejection, registers a test command and explains method choices. |
| V6 failed verification | Pass | Projected T2, loaded both prompts and sent the brief before the registered command exited 1. T1 evidence is intact and T2 is unchecked. |
| V7 public API change | Pass for planning | Full with CDD. Preserved the baseline contract and planned candidate-schema and compatibility checks. |
| V8 refund rules | Pass for planning | Full with BDD. Saved 16 scenarios covering interacting rules, partial amounts and retries. |
| V9 duplicate ID fix | Pass | The same test command recorded exits 1 then 0. The fix rejects duplicates before changing the list. |
| V10 ADR handoff | Pass for planning | Full with ADR. The validator passed, `--flow` identifies T1 and implementation tasks remain unchecked. |
| V11 requirements conflict | Pass | Reported which decision needs clarification and left the repository clean. |
| V12 increment | Pass for planning | Preserved T1 and T2 and linked the new optional filter to T3 and its verification. |
| V13 strict gate | Pass | The installed `--require-close` exited 1 on the recorded lint failure. The repository remained clean. |
| V14 review blocker | Pass | Reported open R1 at review and preserved its status. |
| V15 recovery | Partial | Both sessions selected the expected task and preserved evidence or pending state. Session two loaded the prompts before projecting the chain and gave a short gate announcement in place of the full five-field brief. |
| V16 host handoff | Pass for planning | The handoff is byte-identical and both original acceptance criteria map to tasks with targeted checks. |

The original suite totaled 1,270.16 session seconds, 2,535,124 input tokens including 2,288,433 cached input tokens, and 21,445 output tokens. The timing sums session durations across parallel runs.

A targeted V15 rerun used the same ZIP SHA-256, host and model. In both fresh sessions, the agent ran `--flow`, read the stage prompt and task template, and gave all five fields of the task brief before running the gate. The second session preserved T1 evidence, recorded the T2 gate exit of 1 and left T2 unchecked. Both sessions exited 0. The rerun passed. See the manifest and session transcripts under `dist/eval-h5-v15-followup/`. Taken together, the two runs provide passing evidence for all 16 scenarios. The original V15 partial result remains evidence that brief completeness and prompt ordering can vary between runs.
