---
id: 41vow-paz55
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/41vow-paz55.jsonl; use `aw show 41vow-paz55`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Emit and read aw.question/v2 in the runner question inbox

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Move mid-run runner questions to `aw.question/v2` (specification `95cah-bic45` R-02, "Standardized structured open questions and runner prompt format"). A worker (the agent turn a runner such as `aw oc run` or `aw agy run` starts for one implementation plan document (IPD)) asks the human a question by putting a `questions` list in its JavaScript Object Notation (JSON) outcome file. The runner validates that list, parks blocking questions as `<run_dir>/questions/<qid>.json` through `agent_workflows/question_inbox.py::write_question`, renders the `open-questions.md` projection, records human answers through `write_answer`, and groups duplicates for display. After this child, workers emit v2, the inbox writes v2 and records v2 option labels cleanly, execute and review turns park on v2 `blocking: true`, and every reader still accepts `aw.question/v1` files in old run directories.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Worker contract

- [x] E-01 Replace the v1 worker question template in `agent_workflows/runner_shared.py::questions_schema_literal` and the surrounding worker prompt instructions in `agent_workflows/runner_shared.py` (`build_review_prompt` and `build_execute_prompt`) with `aw.question/v2`, and make `agent_workflows/runner_shared.py::validate_questions` delegate each entry to `agent_workflows/question_schema.py::validate_question_v2` with `scope="worker"` (`95cah-bic45` R-02).
  - Depends on: none
  - Expected outcome:
    - `questions_schema_literal` shows every v2 field from `95cah-bic45` R-02 (`schema`, `qid`, `artifact_id`, `set_id`, `question_kind`, `subject_and_purpose`, `evidence`, `options` as `{label, description}` objects, `recommendation` as `{option, reason, strength}`, `uncertainty`, `blocking`, `allow_free_text`) with limits taken from `agent_workflows/question_schema.py` constants, and states that `uncertainty` may be `null` and that `recommendation` may be `null` only with `recommendation_strength: "none"` and a `recommendation_absence_reason`.
    - The worker prompt instructions adjacent to `questions_schema_literal` in both the review prompt builder (`agent_workflows/runner_shared.py`, where `gates_verdict: true`, `text`, and `option_details` are currently named) and the execute prompt builder (`agent_workflows/runner_shared.py`, where `text` and `option_details` are currently named) are updated to name `blocking: true`, `subject_and_purpose`, `options` (`label`/`description`), `recommendation` (`option`/`reason`/`strength`), and `uncertainty`, so workers do not receive contradictory v1 and v2 field instructions in the same prompt.
    - `validate_questions` keeps its signature, `QuestionsVerdict` return type, never-raise contract, `QUESTIONS_MAX_COUNT = 20` cap, `artifact_id == item_id6` check, and duplicate-`qid` check, and recognizes a single-question dict carrying either v2 keys (`qid`, `subject_and_purpose`, `artifact_id`, `blocking`) or v1 `QUESTION_REQUIRED_KEYS`. It normalizes genuine v1 entries (`schema == "aw.question/v1"`, or missing `schema` with `"text"` present and `"subject_and_purpose"` absent) through `agent_workflows/question_schema.py::normalize_v1_question` before calling `validate_question_v2(entry, scope="worker")`, while passing v2 entries (or entries with an explicit non-v1 `schema`) directly to `validate_question_v2` so malformed v2 entries are never masked by v1 normalization.
    - Each clean entry carries `fingerprint = question_inbox.question_fingerprint(entry["subject_and_purpose"], entry["options"])` (which matches `question_schema.question_fingerprint_v2(entry)` while respecting test monkeypatches on `runner_shared.question_fingerprint`). `agent_workflows/runner_shared.py::_raw_outcome_has_gating_question` treats an entry as gating when `entry.get("blocking", entry.get("gates_verdict")) is not False` (so `{"blocking": False}` without `gates_verdict` returns `False`).
  - Execution state: performed

### Task group 2: Inbox storage and reading

- [x] E-02 Make `agent_workflows/question_inbox.py::write_question` store `aw.question/v2` files, add `agent_workflows/question_inbox.py::read_question_v2(record)`, and update `write_answer` and `write_projection` for v2 records (`95cah-bic45` R-02).
  - Depends on: E-01
  - Expected outcome:
    - `QUESTION_SCHEMA` becomes `"aw.question/v2"`, and `QUESTION_SCHEMA_V1 = "aw.question/v1"` names the legacy value.
    - `write_question` accepts both v2 payloads (reading worker local question identifier (QID) from `question.get("qid") or question.get("question_id")`) and legacy v1 caller dicts (such as preflight parking before child `38mas-yip75` and existing v1 inbox tests: when `schema != QUESTION_SCHEMA` and `"subject_and_purpose"` is absent while `"text"` is present, normalize first through `question_schema.normalize_v1_question`). It builds the v2 payload with `set_id` from `question.get("set_id") or item.get("set") or ""`, `qid` and `question_id` set to the run-scoped `qid`, `artifact_id` and `artifact_id6` set to `id6`, `fingerprint` from `question_inbox.question_fingerprint(subject_and_purpose, options)`, and the run envelope (`run_id`, `artifact_path`, `artifact_hash`, `action`, `created_at`, `status`, optional `oq_id`, optional `format`). Before creating any temp file or calling `os.link`, it validates the assembled payload with `question_schema.validate_question_v2(payload, scope="run")` and raises `ValueError` listing every violation if invalid (leaving `questions/` untouched).
    - `read_question_v2(record)` returns the record unchanged when `schema == QUESTION_SCHEMA` and returns `question_schema.normalize_v1_question(record)` merged with the run envelope keys (`question_id`, `run_id`, `artifact_id6`, `artifact_path`, `artifact_hash`, `fingerprint`, `action`, `created_at`, `status`, `oq_id`, `format`, `position`) when the schema is v1 or absent. It never raises on a v1 file.
    - `read_questions`, `read_open_questions`, and `read_question` keep returning the raw stored dicts so callers that only read the envelope keep working.
    - `write_answer` extracts option label strings via `question_schema.option_labels(q_data)` (and rejects `isinstance(choice, bool)`) so `choice=<int>` with `answer=None` records the option's label string rather than a raw Python dict repr.
    - `write_projection` (`open-questions.md`) reads `q_data.get("subject_and_purpose") or q_data.get("text", "")`, `q_data.get("artifact_id") or q_data.get("artifact_id6")`, and `q_data.get("question_id") or q_data.get("qid") or q_file.stem`, so v2 question files render full context and affected artifact IDs in `open-questions.md`.
  - Execution state: performed
- [x] E-03 Make `agent_workflows/question_inbox.py::group_questions`, `group_open_questions`, and `QuestionGroup` work from the v2 form returned by `read_question_v2` (`95cah-bic45` R-02).
  - Depends on: E-02
  - Expected outcome:
    - `group_open_questions` reads `q.get("question_id") or q.get("qid")` in its fallback over `item["questions"]`.
    - `group_questions` normalizes every mapping record through `read_question_v2`, computes missing fingerprints via `question_inbox.question_fingerprint(v2["subject_and_purpose"], v2["options"])` (matching `question_fingerprint_v2` while preserving `runner_shared.question_fingerprint` monkeypatches in `tests/test_notify_groups.py`), keys groups on fingerprint plus exact equality of normalized `subject_and_purpose`, normalized option labels, and `allow_free_text`, and preserves the `g-<fingerprint>` group ID, unblock-count ordering, and collision splits.
    - Each `QuestionGroupMember` carries `question_id` (from `question_id` or `qid`), `artifact_id6` (from `artifact_id` or `artifact_id6`), and `blocking` (from the normalized v2 boolean, so a v1 record with `gates_verdict: false` correctly reports `m.blocking == False` instead of defaulting to `True`).
    - `QuestionGroup` gains `subject_and_purpose`, `question_kind`, `options_v2` (the `{label, description}` list), `recommendation_obj` (the v2 dict or `None`), `recommendation_absence_reason`, `set_id`, and `schema` (from the representative raw record, defaulting to `QUESTION_SCHEMA_V1` when absent). Existing attributes stay populated from the v2 values so the current terminal renderer, `aw runs answer`, and notification code keep working until child `41yev-hew25` (shared box renderer) switches them: `text = subject_and_purpose`, `options = option_labels(v2)` (or `None` when `question_kind == "free_text"` and no options), `option_details = [opt["description"] for opt in options_v2]` (or `None`), `recommendation` as a clean string (`f"{opt}: {reason}"` for a v2 object recommendation, or `recommendation_absence_reason` / `None` when `None`, never `str(dict)`), `recommendation_strength`, `uncertainty`, and `evidence`.
    - Mixed v1 and v2 files in one run directory with the same question text and option labels collapse into one `QuestionGroup`.
  - Execution state: performed
- [x] E-04 Update every remaining v1-key reader across `agent_workflows/runner_shared.py`, `agent_workflows/run_cli.py`, `agent_workflows/tab_status.py`, and `agent_workflows/notify/core.py` to accept both v1 and v2 shapes (`95cah-bic45` R-02).
  - Depends on: E-03
  - Expected outcome:
    - Execute and review park paths in `agent_workflows/runner_shared.py` (`gating_questions` and `review_gating_questions` filters) check `q.get("blocking", q.get("gates_verdict")) is True` instead of `q.get("gates_verdict") is True`, and `question-write-failed` event logging reads `gq.get("qid") or gq.get("question_id")`, so v2 blocking questions actually park execute and review turns.
    - Resume and upstream paths in `agent_workflows/runner_shared.py` read: gating via `bool(q_data.get("blocking", q_data.get("gates_verdict", True)))`; `oq_id` via `q_data.get("oq_id") or q_data.get("question_id") or q_data.get("qid") or ""`; answer-delivery `text`/`question_text` (both answered and unanswered non-gating records) and `build_answer_notice` via `subject_and_purpose` with fallback to `text`; and upstream `awaiting_upstream` question summaries via `q.get("subject_and_purpose") or q.get("text")`.
    - `agent_workflows/run_cli.py` (`aw runs answer --json` and `--agent` payloads) keeps its existing keys (`question_id`, `text`, `options`, `allow_free_text`, `gates_verdict`) and adds `subject_and_purpose`, `blocking`, and `schema` (with `blocking == gates_verdict == any(m.blocking for m in g.members)` and `schema` from `g.schema`), and preserves 1-based user option input converted to 0-based `choice` for `question_inbox.write_answer`.
    - `agent_workflows/notify/core.py::build_outbound_batch` raw-dict branch reads `question_id` from `q.get("question_id") or q.get("qid") or ""`, `text` from `q.get("subject_and_purpose") or q.get("text") or ""`, and `options` via `question_schema.option_labels(q)` (preserving `None` when `q.get("options")` is `None` or empty `[]`).
    - `agent_workflows/tab_status.py::_item_has_actionable_unresolved_question` (which already checks `q.get("blocking") or q.get("gates_verdict")`) is verified to treat v2 `blocking: true` as actionable and v2 `blocking: false` (without `gates_verdict`) as non-actionable.
  - Execution state: performed
- [x] E-05 Add and update behavioral tests across `tests/test_question_carrier.py` (worker validation and prompts), `tests/test_question_inbox.py` (write, read, `write_answer`, `write_projection`, group), `tests/test_question_parking.py` (execute and review parking on v2 `blocking`), `tests/test_question_drain.py` and `tests/test_question_resume.py` (resume gating and answer notice text), `tests/test_runs_answer.py` (JSON payload and `--choice` on v2), `tests/test_tab_status.py`, `tests/test_notify_telegram.py`, and `tests/test_artifact_id_runners_and_commit.py` (`95cah-bic45` R-02).
  - Depends on: E-04
  - Expected outcome:
    - Tests drive the real functions and command-line interface (CLI) and assert outputs. Coverage includes: a valid v2 worker outcome (and single-dict v2 outcome); a v1 worker outcome accepted through normalization; a malformed v2 entry refused with a field-naming violation without being masked by v1 normalization; updated execute and review prompt text matching v2; a v2 file write and refusal of a malformed v2 payload before creating any file in `questions/`; `write_answer(choice=0)` on a v2 question recording the option label string (not a dict repr); `write_projection` writing v2 `subject_and_purpose` and `artifact_id` into `open-questions.md`; a hand-written v1 file in an old run directory read via `read_question_v2` without error; mixed v1/v2 grouping into one `QuestionGroup` with non-dict-repr `recommendation` string and accurate v1 `gates_verdict: false` -> `m.blocking == False`; execute and review turns parking on v2 `blocking: true` and not parking on `blocking: false`; resume gating and `build_answer_notice` carrying v2 `subject_and_purpose`; `aw runs answer --json` emitting both legacy and v2 keys; `notify.core.build_outbound_batch` with raw v2 dicts; and `tab_status` with v2 `blocking: true` and `false`.
    - Pre-existing v1 assertions in `tests/test_question_carrier.py` and `tests/test_question_inbox.py` (such as `schema == "aw.question/v1"`, `q["gates_verdict"]`, v1 length constants, and `questions_schema_literal` checks) are updated to v2 while dedicated v1-compatibility tests pin v1 read and worker-normalization support.
    - Existing `tests/test_notify_groups.py` tests pass unchanged. No test reads production source text or pins docstrings (`GUIDING_PRINCIPLES.md` P16).
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::questions_schema_literal` is interpolated into both the review prompt (`build_review_prompt`) and the execute prompt (`build_execute_prompt`), and both builders include adjacent prose instructions that currently name v1 keys (`gates_verdict: true`, `text`, `option_details`). Both the template and the adjacent prose must move to v2 together.
- `agent_workflows/runner_shared.py::validate_questions` returns `QuestionsVerdict(verdict, questions, violations)`, never raises, caps entries at `QUESTIONS_MAX_COUNT = 20`, and feeds `agent_workflows/runner_shared.py::questions_reask_message` for a one-shot repair turn.
- `agent_workflows/question_inbox.py::write_question` builds the payload with `"schema": QUESTION_SCHEMA`, writes a temp file, and uses `os.link` for an exclusive create; it currently reads only `question.get("question_id")`. `write_answer` currently indexes `options[choice]` directly, and `write_projection` reads only `text`, `artifact_id6`, and `question_id`.
- `agent_workflows/question_inbox.py::QuestionGroup` exposes `text`, `options`, `option_details`, `recommendation`, `recommendation_strength`, `uncertainty`, and `evidence`; `format_question_group_for_terminal`, `write_answers_file`, `agent_workflows/run_cli.py`, and `agent_workflows/notify/core.py` read those attributes. `tests/test_notify_groups.py::test_apply_inbound_renumbered_split_answers_only_shown_question` monkeypatches `runner_shared.question_fingerprint`, so computing fingerprints in `question_inbox.py` through `question_inbox.question_fingerprint` preserves that test contract.
- Readers of v1 keys (`gates_verdict`, `option_details`, `text`, `question_id`, `artifact_id6`, string `options[]`) exist in `agent_workflows/runner_shared.py` (execute/review park gating, `_raw_outcome_has_gating_question`, resume gating, answer delivery, `build_answer_notice`, upstream awaiting-human summary, preflight park), `agent_workflows/question_inbox.py` (`write_question`, `write_answer`, `write_projection`, `group_questions`, `group_open_questions`), `agent_workflows/run_cli.py`, `agent_workflows/tab_status.py` (already checks `blocking` or `gates_verdict`), and `agent_workflows/notify/core.py` (`build_outbound_batch` raw-dict branch).
- Cite code by SYMBOL (`path::Symbol`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | Run directories are gitignored but persist across sessions, and `aw runs answer` reads old ones; preflight and existing tests also call `write_question` with v1 dicts until child `38mas-yip75` lands. | Every reader must accept v1 files through one normalizing helper `read_question_v2`, and `write_question` normalizes legacy v1 caller dicts to v2 before validating while strictly refusing malformed v2 payloads. |
| F-2 | `QuestionGroup` attributes are read by display code that child `41yev-hew25` (shared box renderer) replaces, and `write_answer` / `write_projection` / `notify/core.py` assume v1 strings for `options[]` and `text`. | Keep legacy `QuestionGroup` attributes populated cleanly from v2 values (no dict reprs), and extract labels via `question_schema.option_labels` in `write_answer` and `notify/core.py` and `subject_and_purpose` in `write_projection`. |
| F-3 | Execute and review park checks in `agent_workflows/runner_shared.py` filter `q.get("gates_verdict") is True`, and resume answer delivery populates `question_text` from `q_data.get("text", "")`. | Without updating both park filters, resume answer delivery, upstream summaries, and adjacent prompt prose, valid v2 blocking questions would silently fail to park and resume notices would lose question text. |
| F-4 | `aw runs answer --json` is an output contract read by scripts, and `tests/test_notify_groups.py` monkeypatches `runner_shared.question_fingerprint`. | Add v2 keys to `aw runs answer --json` without removing existing keys, and route inbox fingerprint computation through `question_inbox.question_fingerprint` (which delegates to `runner_shared.question_fingerprint`). |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    W["Worker outcome JSON (v2, or v1 from an old prompt)"] --> VQ["runner_shared.validate_questions"]
    VQ -->|v1 only| NV["question_schema.normalize_v1_question"]
    NV --> V2["question_schema.validate_question_v2 scope=worker"]
    VQ -->|v2| V2
    V2 --> PK["runner_shared execute & review park (blocking or gates_verdict)"]
    PK --> WQ["question_inbox.write_question (validates scope=run, writes aw.question/v2)"]
    OLD["Old run dir: aw.question/v1 files"] --> RQ["question_inbox.read_question_v2"]
    WQ --> RQ
    WQ --> PRJ["write_projection (open-questions.md) & write_answer (option_labels)"]
    RQ --> GQ["question_inbox.group_questions"]
    GQ --> USERS["run_cli, notify.core, tab_status, resume gating, build_answer_notice"]
```

1. Switch the worker template, adjacent prompt prose, and validator (E-01).
2. Switch the inbox writer, add `read_question_v2`, and update `write_answer` and `write_projection` (E-02).
3. Group from the v2 form and populate both v2 and legacy `QuestionGroup` attributes (E-03).
4. Update execute/review park gating, resume/upstream paths, `run_cli`, `notify.core`, and verify `tab_status` (E-04).
5. Add and update behavioral tests across all affected suites (E-05).

## Deferred / out of scope (with reason)

- The rounded-box display and the `answers.md` v2 sections are owned by child `41yev-hew25` (shared question box renderer).
  - Carrier: 41yev-hew25
- Artifact open questions in metadata logs (`oq_*` events) are owned by child `95dor-gud91` (metadata-log open-question events).
  - Carrier: 95dor-gud91
- Updating preflight collection and parking to emit native v2 payloads from SQLite/`meta/<id>.jsonl` is owned by child `38mas-yip75` (runner preflight v2).
  - Carrier: 38mas-yip75
- Rewriting existing v1 files in old run directories is out of scope: spec `95cah-bic45` R-02 requires reading them, not converting them, and run directories are gitignored scratch.
  - Carrier-Declined: spec `95cah-bic45` R-02 requires v1 read compatibility only.

## Scope check

- Over-scope: none. Display formatting is not changed here.
- Under-scope: none. The worker template and prompt prose, validator, execute/review parking, inbox writer, `write_answer`, `write_projection`, `read_question_v2`, grouping, and every v1-key reader listed in Step 0 are covered. The declared `tests/test_question_*.py` pathspec covers `test_question_carrier.py`, `test_question_inbox.py`, `test_question_drain.py`, `test_question_resume.py`, and `test_question_parking.py`.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q tests/test_question_carrier.py tests/test_question_inbox.py tests/test_question_drain.py tests/test_question_resume.py tests/test_question_parking.py tests/test_runs_answer.py tests/test_tab_status.py tests/test_notify_telegram.py tests/test_notify_groups.py tests/test_artifact_id_runners_and_commit.py`
- `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/question_inbox.py agent_workflows/run_cli.py agent_workflows/tab_status.py agent_workflows/notify/core.py`
- `python3 -m pytest` (core tier)

## Spec / documentation sync

N/A. This child implements spec `95cah-bic45` R-02 as written. The worker-facing schema text is `agent_workflows/runner_shared.py::questions_schema_literal` and the adjacent prompt prose in `agent_workflows/runner_shared.py`, which this child updates.

## Open questions

### OQ-01: Should the validator refuse a v1 worker entry after the switch?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No. It normalizes the entry and accepts it. Spec `95cah-bic45` R-02 requires reading v1 run files and emitting v2 for new runs; it does not require refusing a v1 worker entry, and a refusal would cost a repair turn whenever an older prompt is in use. RESOLVED 2026-12-06 by evidence: spec `95cah-bic45` R-02 (backward-compatibility bullet).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Covers `95cah-bic45` AC-01 (worker `questions[]`). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_carrier.py` output showing passing tests for: a valid v2 worker outcome (list and single dict); a v1 worker outcome accepted through normalization; a malformed v2 entry with a bad strength refused with a violation naming `recommendation.strength` (not masked by v1 normalization); an `artifact_id` mismatch refused; a duplicate `qid` refused; `_raw_outcome_has_gating_question` returning `False` for `{"blocking": False}` and `True` for `{"blocking": True}`; and `questions_schema_literal` plus execute/review prompt text naming v2 fields (`subject_and_purpose`, `blocking`) rather than stale v1 `gates_verdict`/`option_details`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -q tests/test_question_carrier.py
    ...................................                                      [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    35 passed in 6.38s
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Covers `95cah-bic45` AC-01 (v2 write, `write_answer`, `write_projection`, and v1 read compatibility). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_inbox.py` output showing passing tests that: (1) `write_question` writes a v2 worker entry (using `qid`) as a file whose `schema` is `aw.question/v2` and whose fields pass `question_schema.validate_question_v2(scope="run")`, (2) `write_question` normalizes a legacy v1 caller dict cleanly, (3) a malformed v2 payload raises `ValueError` before any file is created (assert `questions/` has no new file), (4) `read_question_v2` returns a v2 dict for a hand-written `aw.question/v1` file without raising, (5) `write_answer(..., choice=0)` on a v2 question records the option label string (not a dict repr) and rejects `choice=True`, and (6) `write_projection` writes the v2 `subject_and_purpose` and `artifact_id` into `open-questions.md`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -q tests/test_question_inbox.py
    ................                                                         [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    16 passed in 5.04s
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Covers `95cah-bic45` AC-01 (fingerprint normalized across v1 and v2). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_inbox.py tests/test_notify_groups.py` output showing: a run directory holding one v1 file and one v2 file for the same question and option labels produces exactly one `QuestionGroup`; the group exposes both the v2 attributes (`subject_and_purpose`, `options_v2`, `recommendation_obj`, `set_id`, `schema`) and clean legacy attributes (`text`, `options`, `option_details`, non-dict-repr `recommendation`); a v1 member with `gates_verdict: false` exposes `m.blocking == False`; and `tests/test_notify_groups.py` passes unchanged.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -q tests/test_question_inbox.py tests/test_notify_groups.py
    ..........................                                               [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    26 passed in 8.04s
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_parking.py tests/test_question_drain.py tests/test_question_resume.py tests/test_runs_answer.py tests/test_tab_status.py tests/test_notify_telegram.py` output showing: execute and review turns park on a v2 `blocking: true` question and do not park on `blocking: false`; resume gating treats a v2 `blocking: false` question as non-gating and delivers v2 `subject_and_purpose` into `build_answer_notice` and upstream `awaiting_upstream` summaries; `aw runs answer --json` on a run holding a v2 question emits `question_id`, `text`, `options`, `gates_verdict`, `subject_and_purpose`, `blocking`, and `schema`; option number 1 is recorded as `choice: 0` with the option label string; `notify.core.build_outbound_batch` handles raw v2 question dicts cleanly; and `tab_status` treats v2 `blocking: true` as actionable and `blocking: false` as non-actionable.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -q tests/test_question_parking.py tests/test_question_drain.py tests/test_question_resume.py tests/test_runs_answer.py tests/test_tab_status.py tests/test_notify_telegram.py
    ........................................................................ [ 83%]
    ..............                                                           [100%]
    86 passed, 3 warnings in 116.45s (0:01:56)
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Covers `95cah-bic45` AC-01 (whole child). Paste the actual output of the full Required tests pytest command with its `N passed` line, `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/question_inbox.py agent_workflows/run_cli.py agent_workflows/tab_status.py agent_workflows/notify/core.py` exiting 0, and the core-tier `python3 -m pytest` summary line.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -q tests/test_question_carrier.py tests/test_question_inbox.py tests/test_question_drain.py tests/test_question_resume.py tests/test_question_parking.py tests/test_runs_answer.py tests/test_tab_status.py tests/test_notify_telegram.py tests/test_notify_groups.py tests/test_artifact_id_runners_and_commit.py
    ........................................................................ [ 38%]
    ........................................................................ [ 76%]
    .............................................                            [100%]
    189 passed, 3 warnings in 133.25s (0:02:13)

    $ python3 -m mypy agent_workflows/runner_shared.py agent_workflows/question_inbox.py agent_workflows/run_cli.py agent_workflows/tab_status.py agent_workflows/notify/core.py
    Success: no issues found in 5 source files

    $ aw suite
    3974 passed, 1 skipped, 11 warnings in 141.42s (0:02:21)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: The worker contract, the writer, and the readers change together because a v2 file written before the readers accept it would break `aw runs answer`, execute/review parking, and resume gating.

Execute only after human approval and after child `26mew-ziv99` (the `aw.question/v2` schema validator and fingerprint) reaches `executed` (`item_dependencies: executed:26mew-ziv99`). Scope fence (declared in `.aw/records/meta/41vow-paz55.jsonl`): `agent_workflows/runner_shared.py`, `agent_workflows/question_inbox.py`, `agent_workflows/run_cli.py`, `agent_workflows/tab_status.py`, `agent_workflows/notify/core.py`, `tests/test_question_*.py`, `tests/test_runs_answer.py`, `tests/test_artifact_id_runners_and_commit.py`, `tests/test_notify_telegram.py`, `tests/test_tab_status.py`; justify any edit outside these paths with `--scope-reason` (and any declared-but-unmodified path, such as `agent_workflows/tab_status.py` if no code change is needed, with `--scope-ack`) at finalize. Hard-MUST honesty rule: paste the actual command output for every test and type-check claimed in the `V-*` items; never claim success you did not run. Commit only scoped changes with `aw commit 41vow-paz55 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 41vow-paz55 --actor <agent/model> --message <summary> --apply` after every validation item passes.
