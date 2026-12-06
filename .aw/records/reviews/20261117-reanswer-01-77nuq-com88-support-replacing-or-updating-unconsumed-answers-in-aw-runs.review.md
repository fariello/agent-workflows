---
subject: 77nuq-com88
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/77nuq-com88.jsonl; use aw show 77nuq-com88; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 77nuq-com88

## Round 1

This review ran at HEAD `fd79cced763ddff9e7d28665ba49099db1db3e06` in an isolated runner review-sweep lane worktree. The tracked plan at `.aw/records/plans/pending/20261117-reanswer-01-77nuq-com88-support-replacing-or-updating-unconsumed-answers-in-aw-runs.ipd.md` was committed and clean at turn start, so the pre-review snapshot commit was skipped unchanged. Before edits, `aw ipd lint --phase author --agent` returned `clean` (`exit: 0`, `2` non-blocking `info` `IPD-C802` advisories on the boilerplate validation rule), `aw specs check` on `21bis-mex58` passed (`1 specs checked`), and the baseline pytest run on `tests/test_runs_answer.py`, `tests/test_question_resume.py`, and `tests/test_question_inbox.py` passed (`29 passed in 12.63s`). Inspection against governing spec `21bis-mex58` (`R9.2`, `R9.5`, `A42`), backlog `11yuk-pic90`, `agent_workflows/question_inbox.py`, `agent_workflows/runner_shared.py`, `agent_workflows/cli.py`, `agent_workflows/run_cli.py`, `agent_workflows/notify/core.py`, `agent_workflows/set_records.py`, `agent_workflows/run_ledger_schema.py`, and existing tests produced findings PR-001..PR-007, all resolved and revised in place. Pass 2 re-evaluated all sections (correcting `execute_item_core` and reconciling `Deferred / out of scope` carriers and `Scope check`), and `aw ipd lint --phase review-finalize --agent --verbose` returned `clean` (`exit: 0`, `error: 0`, `warning: 0`, `info: 2` on the boilerplate validation rule).

### Proofreading

Checked `.aw/records/plans/pending/20261117-reanswer-01-77nuq-com88-support-replacing-or-updating-unconsumed-answers-in-aw-runs.ipd.md` against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md` and `.aw/system/workflows/plan-review/steps/p-proofread.md`.

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| Front matter | `- Status: to-review`, missing `- Readiness:` and `- Review-Depth:`, 7 `- Scope-Paths:` entries | Updated `- Status: reviewed`, added `- Readiness: go-pending-approval` and `- Review-Depth: standard`, added `agent_workflows/runner_shared.py` to `- Scope-Paths:` and updated `- Scope:` | PR-001, PR-006, Step S7 front-matter requirements. |
| Workflow history | `to-review` and `draft` lines only | Prepended `/plan-review` entry with verdict `APPROVE WITH REVISIONS APPLIED`, findings PR-001..PR-007, and review record path | PR-006, Step S7 newest-first history requirement. |
| E-01 | Asked to append a workflow history note to `21bis-mex58` with bare section tokens | Qualified citations as `21bis-mex58 R9.2`, `21bis-mex58 R9.5`, `21bis-mex58 A42` and specified newest-first `aw specs note` | PR-004, spec citation and newest-first history convention. |
| E-02 | Only checked `q_data_locked` status on `question_inbox.write_answer` | Re-ordered lock checks (`q_data_locked` first), added `answer-consumed` check in `events.jsonl`, clarified no-prior-answer and non-ledger `"event"` shape, and added `preflight_parked` status update in `runner_shared.py::consume_answers` | PR-001, close preflight and checkpoint consumption gaps. |
| E-03 | Contradictory `replace` wiring in interactive loop, unquoted `_p_runs_answer`, no sanitization or `"already answered"` compatibility | Fixed interactive `replace` boolean (`replace_flag or confirmed_replace`), required `_clean_worker_text`, preserved lowercase `"already answered"`, updated `_p_runs_answer` help text and `cli.py::_build_parser` citation | PR-002, prevent silent failure and test regression. |
| Proposed changes diagram | Checked `answers/<qid>.json exists?` before `question status == 'open'?` | Re-ordered flowchart to check `question status == 'open'?` and `answer-consumed` before `answers/<qid>.json exists?` and `replace == True?` | PR-004, Technical Writing Standard Requirement 12(d)/(e). |
| Deferred / out of scope | Three rows without durable carriers | Added `- Carrier-Declined:` subfields explaining each intentional exclusion | PR-007, `check.ipd-uncarried-obligation` compliance at `review-finalize`. |
| E-04, E-05, Required tests, V-01..V-05 | Omitted `test_question_inbox.py` and `test_question_preflight.py`; V-04 checked `inspect`/`ast` only in `test_runs_answer.py` | Added both test files to E-05 / V-05 / Required tests, added consumption-boundary test demands, and extended V-04 `rg` check to `tests/test_question_resume.py` | PR-001, PR-005, test coverage completeness. |
| Approval and execution gate | Unconditional `aw ipd finalize` instruction, missing execution contract elements | Added full execution contract (resolved OQs, scope fence, safety stop, evidence honesty, path-scoped `aw commit` / never-push, conditional runner/executor finalize ownership, and `11yuk-pic90` closure) | PR-003, Step S7 execution contract requirements. |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | | | | | |

### Step T

1. Yes. Amends spec `21bis-mex58` (`R9.2`, `R9.5`, `A42`), adds `--replace` CLI flag to `aw runs answer`, adds `replace: bool = False` to `question_inbox.write_answer` and `write_group_answer`, and adds an `answer-replaced` event to `events.jsonl`.
2. No. Does not touch code guarding private data, commits, worktree isolation, or sandboxes.
3. No. Compact child plan with 5 execution items in 1 task group and 8 scope paths.
4. Yes. `- Scope-Paths:` explicitly declares every modified spec, source, test, and plan file.
5. Yes. A concurrency or state-boundary bug in `question_inbox.write_answer` could violate first-answer-wins across adapters or overwrite an already-consumed answer.

AW-TIER: standard

### Step R1

- Checked: `.aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md` (`R9.2`, `R9.5`, `A42`, `## Workflow history`), `.aw/records/backlog/graduated/20261117-reanswer-01-11yuk-pic90-reanswer-recorded-questions.backlog.md`, `agent_workflows/question_inbox.py` (`write_answer`, `write_group_answer`, `set_question_status`, `group_open_questions`, `write_projection`, `read_answer`), `agent_workflows/runner_shared.py` (`consume_answers`, `execute_item_core`), `agent_workflows/cli.py` (`_build_parser` `_p_runs_answer`), `agent_workflows/run_cli.py` (`_run_answer`, `_emit_answer_record`, `_clean_worker_text`), `agent_workflows/notify/core.py` (`_apply_group_route`, `apply_inbound`), `agent_workflows/set_records.py` (`render_open_questions`), `agent_workflows/run_ledger_schema.py` (`RECORD_KINDS`, `validate_record`), `tests/test_runs_answer.py`, `tests/test_question_resume.py`, `tests/test_question_inbox.py`, `tests/test_question_preflight.py`, and `tests/test_runs_flag_position_parity.py`.
- Checked: Baseline pytest on `tests/test_runs_answer.py`, `tests/test_question_resume.py`, and `tests/test_question_inbox.py` (`29 passed in 12.63s`); `aw specs check` on `21bis-mex58` (`all specs conform. 1 specs checked`).

### Step R2

- Checked: 1:1 bijection between E-01..E-05 and V-01..V-05; `- Scope-Paths:` completeness (including `agent_workflows/runner_shared.py`); `- Item-Dependencies: none`; concrete evidence in V-01..V-05; runtime-demonstration reachability (all demanded CLI/library observations map directly to E-01..E-05); and carrier obligations on `## Deferred / out of scope` (`check.ipd-uncarried-obligation` now clean).

### Step R3

- Checked: Security and privacy. `write_answer` preserves `QID_RE` path-traversal rejection, `actor == "human"` enforcement (RL-E051), option bounds, `allow_free_text`, length caps, and control-character rejection across both `replace=False` and `replace=True`. `run_cli._run_answer` sanitizes displayed prior answers via `_clean_worker_text` to prevent ANSI/control-sequence injection.

### Step R4

- Checked: Engineering rubric, right-sizing, anti-regression, and conceptual density. Closed the preflight and checkpoint `consume_answers` consumption gaps, ensured `tests/test_runs_answer.py:274-277` lowercase `"already answered"` compatibility, added `tests/test_question_inbox.py` and `tests/test_question_preflight.py` to E-05/V-05, and verified no flag-position parity conflict in `tests/test_runs_flag_position_parity.py`. Sized cleanly at 5 E-items, 1 task group, 8 Scope-Paths.

### Step R5

- Checked against reviewer personas:
  - QA / QC: Verified V-01..V-05 require pasted diffs, `aw specs check`, `--help` output, and pytest node results.
  - Testing & Regression: Caught the `tests/test_runs_answer.py:274-277` lowercase `"already answered"` assertion and expanded E-05 to cover `test_question_inbox.py` and `test_question_preflight.py`.
  - Architect: Preserved `question_inbox.write_answer` as the single shared writer and closed the `consume_answers` status/event boundary.
  - UI/UX & Novice: Required sanitized prior-answer display and explicit `'r'` / `--replace` confirmation before replacement.
  - Security / Red-Teamer: Verified RL-E051 actor enforcement, path validation, and ANSI stripping on prior answer display.

### Step R6

- Decomposition check: 5 E-items, 1 task group, 8 Scope-Paths. Right-sized for single-child execution; no split needed.

### Step R7

- Cross-plan alignment: Sole plan in Set `reanswer`; coordinates cleanly with backlog `11yuk-pic90` and implemented spec `21bis-mex58`.

### Step S5

- Checked: Pre-existing `OQ-01` (`Blocking: no`, `Status: resolved`, `Owner: maintainer`). Recorded self-resolved review decisions D-1..D-5 in `### Decisions`, all `Reversible: yes`. Zero human-owned blocking questions remain (`questions: []`).

### Pass 2

- Re-reviewed `E-01..E-05`, `V-01..V-05`, `Scope-Paths`, `Proposed changes`, `Deferred / out of scope`, and `Approval and execution gate` per `steps/s6-rereview.md` rule 1 after Pass 1 revisions.
- Reconciled `agent_workflows/runner_shared.py::execute_item_core` citation, `Deferred / out of scope` carriers (`Carrier-Declined`), and `Scope check` wording; removed one non-boilerplate em dash in E-02.
- Confirmed `aw ipd lint --phase review-finalize --agent --verbose` exited `0` (`clean`, `error: 0`, `warning: 0`, `info: 2` on the boilerplate validation rule).
- AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | Correctness / Consumption Boundary | agent_workflows/runner_shared.py::consume_answers:25677-25849; agent_workflows/question_inbox.py::write_answer:699-727 | Checking only `questions/<qid>.json` `status == "open"` fails to block replacement of consumed answers when `consume_answers` commits a `preflight_parked` OQ answer without calling `set_question_status(..., "answered")` or snapshots `answers_pending` into `state.json` before `execute_item_core` transitions status; `write_answer` also checks `ans_file.exists()` before `q_data_locked`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `agent_workflows/runner_shared.py` to `- Scope-Paths:`, updated E-02 to mark `preflight_parked` questions `"answered"` after `offer_commit`, check `q_data_locked` before `ans_file.exists()`, and reject `replace=True` when `events.jsonl` records `answer-consumed` for `qid`. Recommendation strength: strong. |
| PR-002 | HIGH | IN-SCOPE | Correctness / Interactive UX & Regression | agent_workflows/run_cli.py::_run_answer:638-705; tests/test_runs_answer.py::test_runs_answer_interactive_and_ansi_stripped:267-277 | E-03 wired `getattr(args, "replace", False)` into interactive `write_group_answer` calls even when the user confirmed replacement via `'r'`, omitted `_clean_worker_text` sanitization when printing prior answers, omitted preserving the lowercase `"already answered"` substring asserted by `tests/test_runs_answer.py:274-277`, and cited `_p_runs_answer` as a module symbol instead of a local parser in `cli.py::_build_parser`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote E-03 to pass `bool(getattr(args, "replace", False)) or confirmed_replace` interactively, sanitize displayed prior answers via `_clean_worker_text`, include lowercase `"already answered"`, update `_p_runs_answer` help `description`/`epilog`, and fix the citation. Recommendation strength: strong. |
| PR-003 | MEDIUM | IN-SCOPE | Governance / Execution Gate | .aw/records/plans/pending/20261117-reanswer-01-77nuq-com88-support-replacing-or-updating-unconsumed-answers-in-aw-runs.ipd.md:158-163 | `## Approval and execution gate` unconditionally instructed running `aw ipd finalize` and omitted the scope fence, narrow safety stop, evidence honesty rule, and path-scoped commit / never-push contract. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced gate prose with the full execution contract including conditional runner/executor finalize ownership (`never a hand git mv` to `executed/`). Recommendation strength: strong. |
| PR-004 | MEDIUM | IN-SCOPE | Proofreading / Diagram & Spec Sync | .aw/records/plans/pending/20261117-reanswer-01-77nuq-com88-support-replacing-or-updating-unconsumed-answers-in-aw-runs.ipd.md:39,81-90 | The Mermaid flowchart checked `answers/<qid>.json exists?` before `question status == 'open'?`, disagreeing with `write_answer` control flow (Technical Writing Standard Requirement 12(d)/(e)); E-01 also said "Append" for `21bis-mex58`'s newest-first `## Workflow history`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Re-ordered the Mermaid flowchart to check `question status == 'open'` and `answer-consumed` before branching on `answers/<qid>.json` and `replace == True`, and updated E-01 to record the newest-first history note via `aw specs note`. Recommendation strength: strong. |
| PR-005 | LOW | IN-SCOPE | Testing / Validation Completeness | .aw/records/plans/pending/20261117-reanswer-01-77nuq-com88-support-replacing-or-updating-unconsumed-answers-in-aw-runs.ipd.md:54,59,110,149,154 | E-05, `## Required tests / validation`, and V-05 omitted `tests/test_question_inbox.py` and `tests/test_question_preflight.py`; V-04 checked `inspect`/`ast` only in `tests/test_runs_answer.py` while E-04 also edits `tests/test_question_resume.py`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `tests/test_question_inbox.py` and `tests/test_question_preflight.py` to E-05, Required tests, and V-05, and extended V-04's `rg` check to `tests/test_question_resume.py`. Recommendation strength: strong. |
| PR-006 | LOW | IN-SCOPE | Metadata / Front Matter | .aw/records/plans/pending/20261117-reanswer-01-77nuq-com88-support-replacing-or-updating-unconsumed-answers-in-aw-runs.ipd.md:9 | Plan status remained `to-review` without `- Readiness:` or `- Review-Depth:` prior to S7 finalization. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `- Status: reviewed`, added `- Readiness: go-pending-approval` and `- Review-Depth: standard`, and prepended the `/plan-review` line to `## Workflow history`. Recommendation strength: strong. |
| PR-007 | HIGH | IN-SCOPE | Governance / Durable Carriers | .aw/records/plans/pending/20261117-reanswer-01-77nuq-com88-support-replacing-or-updating-unconsumed-answers-in-aw-runs.ipd.md:101-106 | `aw ipd lint --phase review-finalize` reported `check.ipd-uncarried-obligation` error on the 3 bullets in `## Deferred / out of scope (with reason)` lacking durable carrier subfields. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `- Carrier-Declined:` subfields to all 3 deferred rows; re-running `aw ipd lint --phase review-finalize` exited 0 (`clean`). Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `write_answer(..., replace=True)` enforce the unconsumed-only boundary across preflight and mid-run checkpoints? | Re-read `q_data_locked` before `ans_file.exists()` inside `FileLock`, reject `replace=True` when `answer-consumed` is in `events.jsonl`, and mark `preflight_parked` questions `"answered"` in `runner_shared.consume_answers` after `offer_commit`. | Rely solely on `questions/<qid>.json` `status == "open"` (leaves preflight-committed and checkpoint-queued answers unprotected). | `agent_workflows/runner_shared.py::consume_answers:25677-25849`; `agent_workflows/question_inbox.py::write_answer:699-727` | yes |
| D-2 | How should interactive `aw runs answer` handle existing answers and `'r'` confirmation? | Pass `bool(getattr(args, "replace", False)) or confirmed_replace` into `write_group_answer`, sanitize prior answer output via `_clean_worker_text`, and include lowercase `"already answered"` in the banner/prompt. | Pass only `getattr(args, "replace", False)` (breaks `'r'` confirmation) or omit `"already answered"` (breaks existing repeat test). | `agent_workflows/run_cli.py::_run_answer:638-705`; `tests/test_runs_answer.py:267-277` | yes |
| D-3 | How should `## Approval and execution gate` specify lifecycle transitions and execution rules? | Include the full execution contract with conditional runner/executor finalize ownership (`never a hand git mv` to `executed/`) and post-execution `11yuk-pic90` closure. | Leave unconditional `aw ipd finalize` prose (violates `steps/s7-finalize.md`). | `.aw/system/workflows/plan-review/steps/s7-finalize.md` | yes |
| D-4 | How should `Proposed changes` diagram order and `21bis-mex58` history updates be specified? | Order the Mermaid flowchart to check `question status == 'open'` and `answer-consumed` before `answers/<qid>.json exists?` and `replace == True?`, and use `aw specs note` for `21bis-mex58`. | Keep prior diagram order (contradicts `write_answer` control flow and Requirement 12d/e). | `.aw/system/workflows/technical-writing/technical-writing.md` Requirement 12; `agent_workflows/question_inbox.py::write_answer` | yes |
| D-5 | Which test modules should be included in E-05 / V-05 and V-04's no-code-pinning check? | Add `tests/test_question_inbox.py` and `tests/test_question_preflight.py` to E-05 / V-05, and check both `tests/test_runs_answer.py` and `tests/test_question_resume.py` in V-04. | Omit sibling question-inbox/preflight suites and leave `test_question_resume.py` unchecked for `inspect`/`ast`. | `tests/test_question_inbox.py`; `tests/test_question_preflight.py`; `tests/test_question_resume.py` | yes |

## Round 2

This re-review ran at HEAD `1c718b23b7888c3860c5f3728ecf725975b6f293` in an isolated runner review-sweep lane worktree after `77nuq-com88` was demoted from `approved` to `to-review` following metadata-v2 migration and subsequent commits. The tracked plan at `.aw/records/plans/pending/20261117-reanswer-01-77nuq-com88-support-replacing-or-updating-unconsumed-answers-in-aw-runs.ipd.md` was committed and clean at turn start, so the pre-review snapshot commit was skipped unchanged. Before edits, `aw ipd lint --phase author --agent` exited `0` (`clean`, `error: 0`, `warning: 0`, `info: 2` on boilerplate `IPD-C802`), and `aw specs check` on `21bis-mex58` passed (`all specs conform. 1 specs checked`). Static verification against current code, metadata-v2 contracts, and tests uncovered 4 actionable findings (`PR-201`..`PR-204`), all Low Remediation Risk and fixed in place.

### Proofreading

Checked `.aw/records/plans/pending/20261117-reanswer-01-77nuq-com88-support-replacing-or-updating-unconsumed-answers-in-aw-runs.ipd.md` against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md` and `.aw/system/workflows/plan-review/steps/p-proofread.md`.

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| E-01, Proposed changes #1, Spec / documentation sync, V-01 | Required a `## Workflow history` note inside `21bis-mex58`'s `.spec.md` file and demanded pasting a `.spec.md` `git diff` showing it | Updated to state that `aw specs note` appends a `note` event to `.aw/records/meta/21bis-mex58.jsonl` (verified via `aw show 21bis-mex58 --history` or `.aw/records/meta/21bis-mex58.jsonl` diff) and to record `--scope-reason` for `.aw/records/meta/21bis-mex58.jsonl` via `aw commit 77nuq-com88` | PR-202, metadata-v2 cutover removed `## Workflow history` from `.spec.md` and requires explicit `--scope-reason` for another artifact's metadata log. |
| E-02, Proposed changes #2, V-02 | Omitted `_record_rejection` on `answer-consumed` rejection and malformed/absent `events.jsonl` handling | Added explicit `_record_rejection` call and safe `events.jsonl` line scanning on `answer-consumed` rejection | PR-204, consistency with all other `write_answer` rejection paths. |
| E-03, Findings, Proposed changes #3, E-04, V-03 | Did not address pre-existing `--group` `GroupAnswerResult` crash in `run_cli.py::_run_answer` (`len(res.recorded)`, `len(res.already)`, `len(res.refused)`, missing `res.reason` check) or non-`'r'` interactive confirmation input | Required fixing `--group` count/reason handling (`recorded_count`, `already_count`, `refused_count`, `res.reason`), testing `--group` (human and `--agent`), and specifying `'r'`/`'R'` confirms while `Enter` or other input skips | PR-201, PR-204, prevents immediate `TypeError`/`AttributeError` crash on `--group` tests and keeps repeat interactive behavior deterministic. |
| Proposed changes diagram | Node J placed event logging before atomic overwrite of `answers/<qid>.json` | Reordered nodes D and J so atomic write precedes event logging and projection refresh | PR-204, Technical Writing Standard Requirement 12(d). |
| Approval and execution gate | Cited legacy `- Scope-Paths:` bullet and nonexistent `aw backlog set done --carrier-evidence` flag | Updated to cite `scope_paths` in `.aw/records/meta/77nuq-com88.jsonl` (plus `--scope-reason` for `.aw/records/meta/21bis-mex58.jsonl`) and `aw backlog set done 11yuk-pic90 --message "..."` (carrier validation or `--evidence`) | PR-202, PR-203, alignment with metadata-v2 and actual `p_backlog_set` CLI flags. |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | | | | | |

### Step T

1. Yes. Amends spec `21bis-mex58` (`R9.2`, `R9.5`, `A42`), adds `--replace` CLI flag to `aw runs answer`, adds `replace: bool = False` to `question_inbox.write_answer` and `write_group_answer`, and adds an `answer-replaced` event to `events.jsonl`.
2. No. Does not touch code guarding private data, commits, worktree isolation, or sandboxes.
3. No. Compact child plan with 5 execution items in 1 task group and 8 declared `scope_paths` (inspected in `.aw/records/meta/77nuq-com88.jsonl`).
4. Yes. `scope_paths` in `.aw/records/meta/77nuq-com88.jsonl` lists all 8 primary files; `.aw/records/meta/21bis-mex58.jsonl` modified by `aw specs note` is explicitly called out for `--scope-reason` via `aw commit 77nuq-com88`.
5. Yes. A concurrency or consumption-boundary bug in `question_inbox.write_answer` could violate first-answer-wins across adapters or overwrite an already-consumed answer, and the unaddressed `--group` crash in `run_cli.py::_run_answer` would fail CLI tests.

AW-TIER: standard

### Step R1

- Checked: `.aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md` (`R9.2`, `R9.5`, `A42`, confirmed absence of `## Workflow history`), `.aw/records/meta/77nuq-com88.jsonl`, `.aw/records/meta/21bis-mex58.jsonl`, `.aw/records/meta/11yuk-pic90.jsonl`, `.aw/records/backlog/graduated/20261117-reanswer-01-11yuk-pic90-reanswer-recorded-questions.backlog.md`, `agent_workflows/specs.py::run_note`, `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed`, `agent_workflows/ipd_lifecycle.py::is_own_meta_log_path`, `agent_workflows/ipd_schema.py::scope_paths_implicit_allowances`, `agent_workflows/work_cmd.py`, `agent_workflows/question_inbox.py` (`GroupAnswerResult`, `read_answer`, `_record_rejection`, `write_answer`, `set_question_status`, `write_projection`, `write_group_answer`, `ingest_answers_file`), `agent_workflows/runner_shared.py` (`consume_answers`, `execute_item_core`), `agent_workflows/cli.py` (`_p_runs_answer`, `p_backlog_set`, `p_suite`), `agent_workflows/run_cli.py` (`_clean_worker_text`, `_emit_answer_record`, `_run_answer`), `agent_workflows/notify/core.py`, `agent_workflows/run_ledger_schema.py`, `tests/test_runs_answer.py`, `tests/test_question_resume.py`, `tests/test_question_inbox.py`, `tests/test_question_preflight.py`, and existence of all 7 test files named in E-05.
- Checked: `aw specs check` on `21bis-mex58` (`all specs conform. 1 specs checked`); `aw ipd lint --phase author --agent` (`clean`, exit 0).

### Step R2

- Checked: 1:1 bijection between E-01..E-05 and V-01..V-05; `scope_paths` in `.aw/records/meta/77nuq-com88.jsonl` plus explicit `--scope-reason` handling for `.aw/records/meta/21bis-mex58.jsonl`; `item_dependencies: []`; concrete, satisfiable evidence demands in V-01..V-05 (repaired V-01's unsatisfiable `## Workflow history` diff demand); runtime-demonstration reachability (all demanded CLI and library behaviors map directly to E-01..E-05); durable `- Carrier-Declined:` carriers on `## Deferred / out of scope`; execution contract completeness in `## Approval and execution gate`.

### Step R3

- Checked: Security and privacy. `write_answer` preserves `QID_RE` path-traversal rejection, `actor == "human"` enforcement (RL-E051), option bounds, `allow_free_text`, length caps, and control-character rejection across both `replace=False` and `replace=True`. Rejected `answer-consumed` attempts now explicitly record via `_record_rejection`. `run_cli._run_answer` sanitizes displayed prior answers via `_clean_worker_text` to prevent ANSI/control-sequence injection. Unflagged callers (Telegram via `notify/core.py`, `answers.md` via `question_inbox.ingest_answers_file`) keep `replace=False`.

### Step R4

- Checked: Engineering rubric, anti-regression, right-sizing, and spec/documentation sync. Caught and fixed the pre-existing `GroupAnswerResult` bug in `run_cli.py::_run_answer` (`--group` branch calling `len()` on booleans `res.recorded`/`res.already` and nonexistent `res.refused`, plus missing `res.reason` check for `unknown group_id`), aligned the Mermaid flowchart with E-02's atomic-write-before-log order, verified `tests/test_question_preflight.py` and `tests/test_runs_answer.py:267-276` compatibility, and verified conceptual density (5 E-items, 1 task group, 8 declared work paths; right-sized for a single child plan).

### Step S5

- Checked: Pre-existing `OQ-01` (`Blocking: no`, `Status: resolved`, `Owner: maintainer`). Recorded 4 self-resolved review decisions `D-1`..`D-4` in `### Decisions`, all `Reversible: yes`. Zero human-owned blocking questions remain (`questions: []` written to the lane outcome JSON).

### Pass 2

- Swept the complete revised plan (`.aw/records/plans/pending/20261117-reanswer-01-77nuq-com88-support-replacing-or-updating-unconsumed-answers-in-aw-runs.ipd.md`) to verify zero lingering legacy `## Workflow history`, `- Scope-Paths:`, or `--carrier-evidence` references outside boilerplate, and tightened E-03 prose to avoid unit-count density advisories.
- Confirmed `aw ipd lint --phase review-finalize --agent --verbose` exited `0` (`clean`, `error: 0`, `warning: 0`).
- AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-201 | HIGH | IN-SCOPE | Correctness / CLI `--group` Crash | agent_workflows/run_cli.py::_run_answer:454,469-479; agent_workflows/question_inbox.py::GroupAnswerResult:234-273 | The `--group` branch in `run_cli.py::_run_answer` calls `len(res.recorded)`, `len(res.already)`, and `len(res.refused)` on `GroupAnswerResult` (where `recorded`/`already` are `bool` properties and `refused` does not exist; counts are `recorded_count`/`already_count`/`refused_count`) and ignores `res.reason` when `res.refused_reasons` is empty on `unknown group_id`. Executing E-04/V-03 `--group --replace` tests will crash unless E-03 fixes this branch. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated E-03, Findings, Proposed changes, E-04, and V-03 to require fixing the `--group` branch in `run_cli.py::_run_answer` to use `recorded_count`/`already_count`/`refused_count` and `res.reason`, and to verify `--group --replace` (human and `--agent`). Recommendation strength: very strong. |
| PR-202 | HIGH | IN-SCOPE | Metadata v2 / Unsatisfiable V-01 & Spec Log Scope | agent_workflows/specs.py::run_note:1255-1269; agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed:3434-3457; .aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md:1-753 | Post-metadata-v2 spec `21bis-mex58` has no `## Workflow history` section, and `aw specs note` appends a `note` event to `.aw/records/meta/21bis-mex58.jsonl` rather than editing `.spec.md`. V-01's demand for a `.spec.md` `git diff` showing `## Workflow history` is unsatisfiable, and `.aw/records/meta/21bis-mex58.jsonl` is not implicitly allowed by `scope_paths`, which would cause `aw ipd finalize` to refuse without `--scope-reason`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated E-01, Proposed changes #1, Spec / documentation sync, V-01, and Approval and execution gate to reference `.aw/records/meta/21bis-mex58.jsonl`, verify via `aw show 21bis-mex58 --history` (or `.aw/records/meta/21bis-mex58.jsonl` diff), and pass `--scope-reason` via `aw commit 77nuq-com88`. Recommendation strength: very strong. |
| PR-203 | MEDIUM | IN-SCOPE | Governance / Stale Gate References & Invalid Backlog Flag | agent_workflows/cli.py::_build_parser:7444-7555; .aw/records/meta/77nuq-com88.jsonl:1; .aw/records/plans/pending/20261117-reanswer-01-77nuq-com88-support-replacing-or-updating-unconsumed-answers-in-aw-runs.ipd.md:161,165 | `## Approval and execution gate` cited a retired `- Scope-Paths:` front-matter bullet instead of `.aw/records/meta/77nuq-com88.jsonl` (`scope_paths`), and instructed closing `11yuk-pic90` with nonexistent flag `--carrier-evidence` (`p_backlog_set` supports `--evidence` or automatic carrier validation). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Approval and execution gate` to reference `scope_paths` in `.aw/records/meta/77nuq-com88.jsonl` and replaced `--carrier-evidence` with `aw backlog set done 11yuk-pic90 --message "..."` (carrier validation or `--evidence`). Recommendation strength: strong. |
| PR-204 | MEDIUM | IN-SCOPE | Proofreading / Diagram Order & Edge-Case Precision | agent_workflows/question_inbox.py::write_answer:616-858; agent_workflows/question_inbox.py::_record_rejection:573-613; tests/test_runs_answer.py::test_runs_answer_interactive_and_ansi_stripped:266-276 | Mermaid flowchart node J reversed write-before-log order relative to E-02 (Technical Writing Standard Requirement 12(d)); E-02 omitted `_record_rejection` and malformed-line handling on `answer-consumed` scans; E-03 did not define non-`'r'` input behavior at the interactive confirmation prompt (existing repeat test feeds `"1\n"`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Reordered Mermaid nodes D and J so atomic write precedes event logging and projection refresh; specified `_record_rejection` and safe `events.jsonl` scanning in E-02; clarified `'r'`/`'R'` confirms and `Enter`/other input skips in E-03. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `E-01` and `V-01` handle `aw specs note` on `21bis-mex58` under metadata-v2 and `scope_paths` enforcement? | Verify the note via `aw show 21bis-mex58 --history` (or `.aw/records/meta/21bis-mex58.jsonl` diff) and instruct committing `.aw/records/meta/21bis-mex58.jsonl` via `aw commit 77nuq-com88 --scope-reason ...`. | Hand-edit `.aw/records/meta/77nuq-com88.jsonl` to add `21bis-mex58.jsonl` to `scope_paths` (forbidden by metadata-v2 rules) or omit `--scope-reason` (causes `aw ipd finalize` refusal). | `agent_workflows/specs.py::run_note:1255-1269`; `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed:3434-3457`; `agent_workflows/work_cmd.py:1125` | yes |
| D-2 | Should `E-03` include fixing the pre-existing `--group` `GroupAnswerResult` crash in `run_cli.py::_run_answer`? | Fix it directly in `E-03` (`recorded_count`, `already_count`, `refused_count`, and `res.reason` fallback) since `E-03`/`E-04`/`V-03` already own `--group --replace` in `run_cli.py`. | Defer to a separate plan (blocks E-04/V-03 `--group --replace` tests from passing). | `agent_workflows/run_cli.py::_run_answer:454,469-479`; `agent_workflows/question_inbox.py::GroupAnswerResult:234-273` | yes |
| D-3 | Should `write_answer` call `_record_rejection` when `replace=True` is refused due to `answer-consumed`? | Yes, call `_record_rejection` consistently with every other `status="rejected"` branch in `write_answer`, and ignore blank/malformed lines when scanning `events.jsonl`. | Return `status="rejected"` without logging to `answers/<qid>.rejected.jsonl` / `events.jsonl` (inconsistent audit trail). | `agent_workflows/question_inbox.py::_record_rejection:573-613`; `agent_workflows/question_inbox.py::write_answer:664-786` | yes |
| D-4 | How should the interactive confirmation prompt in `run_cli.py::_run_answer` handle input other than `'r'`/`'R'` or empty `Enter`? | Treat `'r'`/`'R'` as confirmation and `Enter` or any other input as skip. | Loop until `'r'` or empty (unnecessarily re-prompts and is less predictable under piped repeat input `"1\n"`). | `tests/test_runs_answer.py::test_runs_answer_interactive_and_ansi_stripped:266-276` | yes |
