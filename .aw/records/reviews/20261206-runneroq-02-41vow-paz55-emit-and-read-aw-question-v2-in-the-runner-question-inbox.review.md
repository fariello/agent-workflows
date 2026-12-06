---
subject: 41vow-paz55
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/41vow-paz55.jsonl; use `aw show 41vow-paz55`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 41vow-paz55

## Subject-Path

.aw/records/plans/pending/20261206-runneroq-02-41vow-paz55-emit-and-read-aw-question-v2-in-the-runner-question-inbox.ipd.md

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal`, `E-01`..`E-05`, `## Project conventions discovered`, `## Findings`, `## Deferred / out of scope`, `## Spec / documentation sync`, `## Approval and execution gate` | unexplained acronyms (`IPD`, `JSON`, `QID`, `CLI`), bare sibling IDs (`26mew-ziv99`, `41yev-hew25`, `95dor-gud91`, `38mas-yip75`), and unqualified code references (`runner_shared.questions_schema_literal`, `question_inbox.write_question`, `notify.core`) | expands acronyms on first use, grounds every sibling artifact ID with its role, and qualifies code anchors as repo-relative `path::Symbol` citations | Check P Section 11.1 and technical-writing Requirements 1 and 4 |
| `## Proposed changes (ordered, validatable)` Mermaid diagram | omitted execute/review park gating and `write_projection`/`write_answer` paths and implied unconditional flow into `normalize_v1_question` | branches `v1 only` vs `v2` explicitly, inserts execute/review park gating (`blocking` or `gates_verdict`), and shows `write_projection` and `write_answer` | technical-writing Requirement 12(d)-(e) (diagram must match normative text) |
| `E-01`..`E-05`, `## Project conventions discovered`, `## Findings`, `## Required tests / validation`, `V-01`..`V-05` | missed execute/review park `gates_verdict` filters, stale v1 prose in execute/review prompt builders, `write_answer` dict-repr bug, `write_projection` blank v2 text/ID, `write_question` `qid` lookup and v1 caller compatibility, `group_questions` `blocking`/`recommendation` bugs, resume/upstream `text` readers, `notify/core.py` raw-dict branch, and `tests/test_question_parking.py`/`tests/test_notify_groups.py` | specifies every affected code path, error/refusal contract, and behavioral verification test | Checks R1, R2, R4, and R7 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/41vow-paz55.jsonl` (`plan_role: child`, `order: 2`, `set: runneroq`, `from_spec: 95cah-bic45`, `item_dependencies: executed:26mew-ziv99`, 10 `scope_paths`), 5 E-items (`E-01`..`E-05`) across 2 task groups, specification `95cah-bic45` (R-02, AC-01), Set `runneroq` orchestrator `79xuv-toz41`, prerequisite child `26mew-ziv99`, and downstream children `41yev-hew25` and `38mas-yip75`.
1. Yes: switches the worker outcome `questions[]` contract, `<run_dir>/questions/<qid>.json` storage schema (`aw.question/v2`), `QuestionGroup` interface, and `aw runs answer --json` output contract relied on by downstream children `41yev-hew25` and `38mas-yip75` and external scripts.
2. No: does not touch private-data, commit, worktree-isolation, merge-to-main, or sandbox guard modules; trust-boundary worker input validation and fail-closed parking are audited under full Check R3.
3. Yes: cross-cutting across 5 production modules (`runner_shared.py`, `question_inbox.py`, `run_cli.py`, `tab_status.py`, `notify/core.py`) and 10 declared `scope_paths` (including `tests/test_question_*.py`).
4. Yes: all 10 `scope_paths` are declared in `.aw/records/meta/41vow-paz55.jsonl`.
5. Yes: broken execute/review park gating silently skips human parking and integrates blocked work; broken `write_answer` records raw Python dict strings as human answers; broken `read_question_v2` / `write_question` breaks historical run directories and preflight parking.
- AW-TIER: complex

### Step R1

- Checked: `agent_workflows/runner_shared.py` (`_raw_outcome_has_gating_question` 33097-33115, `questions_reask_message` 33118-33135, `validate_questions` 32784-33094, `build_review_prompt` 40089-40129, `build_execute_prompt` 43420-43455, preflight park 44540-44585, execute park 52955-53020, review park 54595-54785, resume gating & answer delivery 30705-31015, upstream awaiting-human summary 30475-30495, `build_answer_notice` 7710-7773); `agent_workflows/question_inbox.py` (`QuestionGroupMember` 72-121, `QuestionGroup` 123-192, `write_question` 330-504, `write_answer` 654-795, `write_projection` 1014-1107, `group_questions` 1109-1363, `group_open_questions` 1365-1406); `agent_workflows/run_cli.py` (455-760); `agent_workflows/tab_status.py` (`_item_has_actionable_unresolved_question` 338-361); `agent_workflows/notify/core.py` (`build_outbound_batch` 200-300); `tests/test_question_carrier.py`, `tests/test_question_inbox.py`, `tests/test_question_parking.py`, `tests/test_runs_answer.py`, and `tests/test_notify_groups.py`; Set `runneroq` plans `79xuv-toz41`, `26mew-ziv99`, `41yev-hew25`, and `38mas-yip75`.
- Disproved Step 0's claim that `grep -rln "gates_verdict\|option_details"` enumerated all v1-key readers: static reading surfaced unaddressed v1 assumptions in execute/review parking (`runner_shared.py:52967,54602`), prompt prose (`40118-40126,43448-43454`), resume answer delivery (`30984-30985,31002-31003`), upstream summaries (`30485-30489`), `question_inbox.py::write_answer` (`748`), `write_projection` (`1037-1044`), `write_question` (`370`), `group_questions` (`1270,1303,1389`), and `notify/core.py` (`238-255`).

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, exit 0; 3 info `IPD-Z603`, `IPD-C802`, `IPD-C802`), E/V 1:1 bijection (`E-01`..`E-05` -> `V-01`..`V-05`), qualified spec citations (`95cah-bic45` R-02 in E-items, `95cah-bic45` AC-01 in V-items), scope fence parity with `.aw/records/meta/41vow-paz55.jsonl`, dependency declaration (`item_dependencies: executed:26mew-ziv99`), runtime-demonstration reachability, and execution gate contract (resolved OQ-01, scope fence with `--scope-reason`/`--scope-ack`, hard-MUST honesty rule, `aw commit 41vow-paz55 -- <paths>`, never push, conditional managed-runner finalize ownership).

### Step R3

- Checked: worker untrusted outcome validation (`validate_questions` never-raise, v1-vs-v2 dispatch so malformed v2 entries cannot bypass validation via v1 normalization, `QUESTIONS_MAX_COUNT = 20` cap, `artifact_id == item_id6` binding, fail-closed `_raw_outcome_has_gating_question`), `write_question` pre-write validation before temp-file creation/linking, `write_answer` `bool`-is-`int` guard on `choice`, and `notify/core.py` outbound sanitization of v2 text and option labels.

### Step R4

- Checked: correctness and data integrity (`write_question` atomic O_EXCL + pre-write validation, `write_answer` clean label recording, execute/review fail-closed parking, v1 historical compatibility), anti-regression (`tests/test_notify_groups.py` monkeypatch preservation via `question_inbox.question_fingerprint`, preflight v1 caller compatibility in `write_question`), P16 behavioral testing across all affected test files, right-sizing/cohesion (5 cohesive E-items; justified `IPD-Z603` 10-path scope fence because writer and readers must switch atomically), and `## Spec / documentation sync` (truthfully N/A beyond worker prompt updates).

### Step R5

- Checked: all eight reviewer viewpoints (`QA/QC`, `Testing/regression`, `UI/UX`, `Architect`, `Software engineer`, `Power user`, `Novice`, `Stakeholder`) against `41vow-paz55` and the real runtime code.
- Key persona catches consolidated into `PR-001`..`PR-005`: QA/QC (`PR-001` broken execute/review parking and stale prompt prose, `PR-002` `write_answer` dict-repr bug and `write_question` `qid` lookup failure), Testing/regression (`PR-002`/`PR-004` `tests/test_notify_groups.py` monkeypatch preservation and `tests/test_question_parking.py`/`test_question_carrier.py` updates), UI/UX (`PR-002` clean `QuestionGroup.recommendation` string and non-blank `open-questions.md` projection), Architect (`PR-001`/`PR-002` single normalizing boundary in `read_question_v2`/`write_question`), Software engineer (`PR-002`/`PR-003` exact field-fallback precedence across `runner_shared`, `question_inbox`, and `notify/core.py`), Power user (`PR-003` backward-compatible `aw runs answer --json` contract and `--choice` handling), Novice (`PR-005` acronym expansion, grounded sibling IDs, accurate diagram), Stakeholder (`95cah-bic45` R-02 and AC-01 complete coverage).

### Step R6

- Checked: decomposition and splitting boundaries for `41vow-paz55` within Set `runneroq`.
- No split recommended: `41vow-paz55` is Order 02 of Set `runneroq`; switching worker emission, inbox writing, and inbox readers atomically is required so no intermediate commit breaks `aw runs answer`, execute/review parking, or resume gating.

### Step R7

- Checked: cross-plan alignment with orchestrator `79xuv-toz41`, hardened prerequisite child `26mew-ziv99`, and downstream children `41yev-hew25` (Order 05 box renderer) and `38mas-yip75` (Order 08 preflight).
- Verified `write_question` preserves all `scope="run"` envelope keys accepted by hardened `26mew-ziv99` (`question_id`, `format`, etc.), `read_question_v2` produces the v2 dict consumed by `41yev-hew25`, and `write_question` normalizes v1 preflight payloads until `38mas-yip75` lands.

### Step S5

- Checked: `OQ-01` (already `Status: resolved`, `Blocking: no`, verified against spec `95cah-bic45` R-02), findings `PR-001`..`PR-005`, and `askme.md` three-way sort.
- No blocking open questions require human input: all 5 findings have Low Remediation Risk and were fixed in place from repository and spec `95cah-bic45` evidence, with reversible reviewer choices recorded in `### Decisions` (`D-1`..`D-3`).

### Pass 2

- Re-read revised `41vow-paz55` in full after applying all edits (`PR-001`..`PR-005`). Confirmed Check P Section 6.1 structural preservation (front matter, H2 headings and order, `E-01`..`E-05` and `V-01`..`V-05` IDs, checkbox states, `Execution state` and `Result` values, field names, and `OQ-01` unchanged), no `scope_paths` or `item_dependencies` changes, `aw ipd lint --phase author --agent` clean (exit 0), and `aw ipd lint --phase review-finalize --agent` clean (exit 0). No new questions or findings emerged (`AW-REVIEW: DONE`).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | BLOCKER | UNDER-SCOPE | Execute/Review Parking & Prompt Prose (Checks R1/R2/R4) | `agent_workflows/runner_shared.py`:52964-52968,53003,54599-54603,54769,33113,40117-40126,43448-43454,44552-44564 | Execute park (`52967`) and review park (`54602`) filter `q.get("gates_verdict") is True`, silently failing to park every v2 blocking question (`"blocking": True`); `question-write-failed` logs read only `gq.get("question_id")`; `_raw_outcome_has_gating_question` (`33113`) needs `blocking`-then-`gates_verdict` precedence; and `build_review_prompt` (`40117-40126`) and `build_execute_prompt` (`43448-43454`) still instruct workers in prose to emit v1 keys (`gates_verdict`, `text`, `option_details`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `E-04`, `E-05`, `V-01`, and `V-04` to update both park filters (`q.get("blocking", q.get("gates_verdict")) is True`), failure-event `qid` fallback, `_raw_outcome_has_gating_question` precedence, and both prompt-builder prose blocks (recommendation strength: very strong). |
| PR-002 | BLOCKER | UNDER-SCOPE | Inbox Writer, Answer, Projection & Grouping (Checks R1/R4/R7) | `agent_workflows/question_inbox.py::write_question`:370-491; `agent_workflows/question_inbox.py::write_answer`:729-748; `agent_workflows/question_inbox.py::write_projection`:1037-1044; `agent_workflows/question_inbox.py::group_questions`:1130-1344; `agent_workflows/question_inbox.py::group_open_questions`:1388-1392; `tests/test_notify_groups.py`:84-91,395 | `write_answer` (`748`) assigns `options[choice]` directly (recording a raw Python dict string on v2 questions) and does not reject `bool`; `write_question` (`370`) reads only `question_id` (missing v2 `qid`), breaks legacy v1 callers (preflight `44564`, `test_notify_groups.py:84`), and lacked explicit `ValueError` refusal and `set_id` handling; `write_projection` (`1037-1044`) reads only `text`/`artifact_id6`/`question_id`; `group_questions` leaves `blocking` unset on v1 `gates_verdict: false` members, formats v2 `recommendation` dicts with `str(dict)`, reads only `question_id` in `group_open_questions` (`1389`), and bypassing `question_inbox.question_fingerprint` breaks `test_notify_groups.py:395` monkeypatching. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `E-03`, `V-02`, and `V-03` to fix `write_answer` via `option_labels` (plus `bool` guard), `write_question` (`qid`/`question_id`, v1 normalization for legacy callers, `ValueError` before temp file on malformed v2), `write_projection`, `group_open_questions`, `QuestionGroupMember.blocking`, clean string formatting for `QuestionGroup.recommendation`, and `question_inbox.question_fingerprint` routing (recommendation strength: very strong). |
| PR-003 | HIGH | UNDER-SCOPE | Missed v1-Key Readers (Checks R1/R4) | `agent_workflows/runner_shared.py`:30485-30489,30824,30984-30985,31002-31003; `agent_workflows/notify/core.py::build_outbound_batch`:238-255; `agent_workflows/tab_status.py::_item_has_actionable_unresolved_question`:354-359; `agent_workflows/run_cli.py`:578-592 | Resume answer delivery (`30984-30985,31002-31003`) reads only `q_data.get("text", "")` (delivering empty question text to `build_answer_notice` on v2 files); upstream awaiting-human summary (`30485-30489`) checks `"text" in q` (empty list for v2); `30824` misses `qid`; `notify/core.py` raw-dict branch (`238-255`) reads only `question_id`/`text` and does `[str(x) for x in raw_opts]` (dict reprs on v2); `run_cli.py` `schema` source was unspecified; and `tab_status.py` already checks `blocking` or `gates_verdict`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-04`, Step 0, `V-04`, and gate `--scope-ack` guidance to cover resume answer delivery, upstream summaries, `oq_id` fallback, `notify/core.py::build_outbound_batch` raw-dict branch, explicit `g.schema` in `run_cli.py`, and verification of `tab_status.py` (recommendation strength: very strong). |
| PR-004 | HIGH | IN-SCOPE | Worker Validation & Test Suite Coverage (Checks R2/R4/R7) | `agent_workflows/runner_shared.py::validate_questions`:32802,32843; `tests/test_question_carrier.py`:219,257,1087,1106; `tests/test_question_inbox.py`:234,240; `tests/test_question_parking.py`:435-1310; `41vow-paz55` `E-01` (24), `E-05` (51-55) | `validate_questions` single-dict detection (`32802`) checks only v1 `QUESTION_REQUIRED_KEYS`; E-01 did not distinguish v1-vs-v2 dispatch (risking v1 normalization masking malformed v2 entries) or preserve `QUESTIONS_MAX_COUNT = 20`; and E-05 omitted `tests/test_question_parking.py`, `tests/test_notify_groups.py`, and explicit updates for pre-existing v1 assertions in `test_question_carrier.py` and `test_question_inbox.py`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified dual v1/v2 single-dict detection, strict v1-only normalization dispatch, and `QUESTIONS_MAX_COUNT = 20` in `E-01`, expanded `E-05`, `## Required tests / validation`, `V-01`, `V-04`, and `V-05` to cover `test_question_parking.py`, `test_notify_groups.py`, and v1->v2 assertion updates alongside dedicated v1 compatibility tests (recommendation strength: very strong). |
| PR-005 | LOW | IN-SCOPE | Technical Writing, Citations & Diagram Sync (Check P) | `41vow-paz55` lines 12, 20-26, 30-56, 60-65, 77-88, 98-103, 118, 159; `.aw/system/workflows/technical-writing/technical-writing.md` Requirements 1, 4, 12(d)-(e) | Unexpanded acronyms (`IPD`, `JSON`, `QID`, `CLI`), bare sibling IDs without role context, unqualified code citations, incomplete Step 0 reader census, and Mermaid diagram omitting execute/review parking and `write_projection`/`write_answer`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded acronyms and grounded sibling IDs on first use, qualified code anchors as `path::Symbol`, corrected the Step 0 reader census, and updated the Mermaid diagram to match normative text (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should `question_inbox.write_question` normalize legacy v1 caller dicts to v2 before `validate_question_v2(scope="run")`, or refuse all non-v2 inputs immediately? | Normalize genuine v1 caller dicts (`schema != "aw.question/v2"`, `"subject_and_purpose"` absent, `"text"` present) through `normalize_v1_question` before assembling and validating with `validate_question_v2(scope="run")`, while strictly refusing malformed v2 payloads with `ValueError` before creating any temp file. | Refuse v1 dicts in `write_question` immediately (breaks preflight parking at `runner_shared.py:44564` before child `38mas-yip75` lands, and breaks `tests/test_notify_groups.py:84`). | `agent_workflows/runner_shared.py:44552-44564`; `tests/test_notify_groups.py:84-91`; `38mas-yip75` E-05. | yes |
| D-2 | How should `write_question`, `group_questions`, and `validate_questions` compute v2 fingerprints so `tests/test_notify_groups.py` stays green? | Call `question_inbox.question_fingerprint(subject_and_purpose, options)` (which extracts v2 labels via `question_schema.option_labels` and delegates to `runner_shared.question_fingerprint`, producing identical output to `question_schema.question_fingerprint_v2` while honoring `monkeypatch.setattr(runner_shared, "question_fingerprint", ...)`). | Call `question_schema.question_fingerprint_v2` directly inside `question_inbox.py` (breaks `tests/test_notify_groups.py:395` collision-split test). | `tests/test_notify_groups.py:395`; hardened `26mew-ziv99` E-04. | yes |
| D-3 | How should `validate_questions` decide whether a worker entry is v1 (normalizable) versus malformed v2? | Normalize only entries with `schema == "aw.question/v1"` or with `"schema"` absent, `"text"` present, and `"subject_and_purpose"` absent; validate all other entries directly with `validate_question_v2(scope="worker")`. | Unconditionally run `normalize_v1_question` on every worker entry (would mask missing v2 fields such as `subject_and_purpose` or `recommendation_absence_reason`). | Spec `95cah-bic45` R-02 and AC-01; `41vow-paz55` `OQ-01` and `V-01`. | yes |
