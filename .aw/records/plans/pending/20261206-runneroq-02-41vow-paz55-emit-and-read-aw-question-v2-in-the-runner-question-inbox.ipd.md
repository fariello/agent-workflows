---
id: 41vow-paz55
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/41vow-paz55.jsonl; use `aw show 41vow-paz55`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Emit and read aw.question/v2 in the runner question inbox

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Move mid-run runner questions to `aw.question/v2` (spec `95cah-bic45` R-02). A worker (the agent turn a runner such as `aw oc run` starts for one plan) asks the human a question by putting a `questions` list in its outcome JSON. The runner validates that list, stores each question as `<run_dir>/questions/<qid>.json` through `question_inbox.write_question`, and groups duplicates for display. After this child, workers emit v2, the inbox writes v2, and every reader still accepts v1 files in old run directories.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Worker contract

- [ ] E-01 Replace the v1 worker question template in `runner_shared.questions_schema_literal` with an `aw.question/v2` template, and make `runner_shared.validate_questions` delegate each entry to `question_schema.validate_question_v2(entry, scope="worker")` (`95cah-bic45` R-02).
  - Depends on: none
  - Expected outcome:
    - The template shows every v2 field from `95cah-bic45` R-02 (`schema`, `qid`, `artifact_id`, `set_id`, `question_kind`, `subject_and_purpose`, `evidence`, `options` as `{label, description}` objects, `recommendation` as `{option, reason, strength}`, `uncertainty`, `blocking`, `allow_free_text`) with the limits taken from the `question_schema` constants, and states that `uncertainty` may be `null` and that `recommendation` may be `null` only with `recommendation_strength: "none"` and a `recommendation_absence_reason`.
    - `validate_questions` keeps its signature, its `QuestionsVerdict` return type, its never-raise rule, its `artifact_id` equals `item_id6` check, and its duplicate-`qid` check. It accepts a v1 entry by first calling `question_schema.normalize_v1_question`, so a worker on an older prompt is not refused.
    - Each clean entry carries `fingerprint = question_inbox.question_fingerprint_v2(entry)`. `runner_shared._raw_outcome_has_gating_question` treats an entry as gating when `blocking` (v2) or `gates_verdict` (v1) is not `false`.
  - Execution state: pending

### Task group 2: Inbox storage and reading

- [ ] E-02 Make `question_inbox.write_question` store `aw.question/v2` files, and add `question_inbox.read_question_v2(record)` that returns the v2 in-memory form of any stored record (`95cah-bic45` R-02).
  - Depends on: E-01
  - Expected outcome:
    - `QUESTION_SCHEMA` becomes `"aw.question/v2"`. A new constant `QUESTION_SCHEMA_V1 = "aw.question/v1"` names the old value. A written file holds the run envelope (`question_id` as the run-scoped `qid`, `run_id`, `artifact_path`, `artifact_hash`, `fingerprint`, `action`, `created_at`, `status`, optional `oq_id`) plus the v2 question fields, validated with `question_schema.validate_question_v2(payload, scope="run")` before the atomic link.
    - `read_question_v2` returns the record unchanged when `schema == "aw.question/v2"` and returns `question_schema.normalize_v1_question(record)` merged with the envelope when the schema is v1 or absent. It never raises on a v1 file.
    - `read_questions`, `read_open_questions`, and `read_question` keep returning the raw stored dicts, so callers that only read the envelope keep working.
  - Execution state: pending
- [ ] E-03 Make `question_inbox.group_questions` and `QuestionGroup` work from the v2 form returned by `read_question_v2` (`95cah-bic45` R-02).
  - Depends on: E-02
  - Expected outcome:
    - `group_questions` normalizes every record through `read_question_v2`, keys groups on `question_fingerprint_v2` plus exact equality of normalized `subject_and_purpose`, option labels, and `allow_free_text`, and keeps the existing `g-<fingerprint>` group id, the unblock-count ordering, and the collision split.
    - `QuestionGroup` gains `subject_and_purpose`, `question_kind`, `options_v2` (the `{label, description}` list), `recommendation_obj`, `recommendation_absence_reason`, and `set_id` attributes. The existing attributes `text`, `options` (list of label strings), `option_details`, `recommendation` (string), `recommendation_strength`, `uncertainty`, and `evidence` stay populated from the v2 values, so the current renderer, `aw runs answer`, and notification code keep working until child `41yev-hew25` switches them to the box renderer.
    - Mixed v1 and v2 files in one run directory with the same question and option labels fall into one group.
  - Execution state: pending
- [ ] E-04 Update the remaining v1-key readers to accept both shapes: `runner_shared` resume gating (`gates_verdict` lookups in the parked-answer resume path), `runner_shared.build_answer_notice`, `run_cli` (the `aw runs answer` JSON payload and choice parsing), `tab_status` (the blocking-question check), and `notify.core` (question text and options for notification batches) (`95cah-bic45` R-02).
  - Depends on: E-03
  - Expected outcome:
    - Each site reads blocking as `record.get("blocking", record.get("gates_verdict", True))`, text as `subject_and_purpose` or `text`, and option labels through `question_schema.option_labels(record)`.
    - The `aw runs answer --json` and `--agent` payloads keep their current keys (`question_id`, `text`, `options`, `allow_free_text`, `gates_verdict`) and add `subject_and_purpose`, `blocking`, and `schema`, so existing consumers are not broken.
    - `question_inbox.write_answer(choice=...)` still takes a 0-based index; `run_cli` still converts the human's 1-based option number before calling it.
  - Execution state: pending
- [ ] E-05 Add behavioral tests: extend `tests/test_question_carrier.py` (worker validation), `tests/test_question_inbox.py` (write, read, group), `tests/test_question_drain.py` and `tests/test_question_resume.py` (resume gating), `tests/test_runs_answer.py` (JSON payload), `tests/test_tab_status.py`, and `tests/test_notify_telegram.py`, and update fixtures in `tests/test_artifact_id_runners_and_commit.py` that build v1 worker outcomes (`95cah-bic45` R-02).
  - Depends on: E-04
  - Expected outcome:
    - Tests drive the functions and CLI and assert outputs. They cover a valid v2 worker outcome, a v1 worker outcome accepted through normalization, a malformed v2 entry refused with a field-naming violation, a v2 file write, a v1 file in an old run directory read without error, mixed v1/v2 grouping, resume gating on a v2 `blocking: false` question, the `aw runs answer --json` payload carrying both old and new keys, and the tab-status and notification paths with a v2 question.
    - Existing v1 fixtures that still test v1 compatibility keep their v1 shape; fixtures that only need "a question" move to v2.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `runner_shared.questions_schema_literal(artifact_id6)` is interpolated into the worker execute prompt and the review prompt. Workers copy it, so it defines what workers emit.
- `runner_shared.validate_questions(outcome, *, item_id6)` returns `QuestionsVerdict(verdict, questions, violations)`, never raises, and is followed by `runner_shared.questions_reask_message` for a one-shot repair turn.
- `question_inbox.write_question` builds the payload with `"schema": QUESTION_SCHEMA`, writes a temp file, and uses `os.link` for an exclusive create.
- `question_inbox.QuestionGroup` exposes `text`, `options`, `option_details`, `recommendation`, `recommendation_strength`, `uncertainty`, and `evidence`; `question_inbox.format_question_group_for_terminal`, `question_inbox.write_answers_file`, `run_cli`, and `notify.core` read those attributes.
- Readers of the v1 keys `gates_verdict`, `text`, and `option_details` exist in `runner_shared.py`, `question_inbox.py`, `run_cli.py`, `tab_status.py`, and `notify/core.py` (measured with `grep -rln "gates_verdict\|option_details" agent_workflows`, which also lists only these files).
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | Run directories are gitignored but persist across sessions, and `aw runs answer` reads old ones. | Every reader must accept v1 files; this child adds one normalizing reader rather than branching at each call site. |
| F-2 | `QuestionGroup` attributes are read by display code that child `41yev-hew25` replaces. | Keep the old attributes populated so this child does not have to change display code at the same time. |
| F-3 | `aw runs answer --json` is an output contract read by scripts. | Add keys; do not rename or remove existing ones. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    W["Worker outcome JSON (v2, or v1 from an old prompt)"] --> VQ["runner_shared.validate_questions"]
    VQ --> NV["question_schema.normalize_v1_question (v1 only)"]
    NV --> V2["question_schema.validate_question_v2 scope=worker"]
    VQ --> V2
    V2 --> WQ["question_inbox.write_question (writes aw.question/v2)"]
    OLD["Old run dir: aw.question/v1 files"] --> RQ["question_inbox.read_question_v2"]
    WQ --> RQ
    RQ --> GQ["question_inbox.group_questions"]
    GQ --> USERS["run_cli, notify.core, tab_status, resume gating, build_answer_notice"]
```

1. Switch the worker template and validator (E-01).
2. Switch the inbox writer and add the normalizing reader (E-02).
3. Group from the v2 form (E-03).
4. Update the remaining readers (E-04).
5. Add and update tests (E-05).

## Deferred / out of scope (with reason)

- The rounded-box display and the `answers.md` v2 sections are owned by child `41yev-hew25`.
  - Carrier: 41yev-hew25
- Artifact open questions in metadata logs are owned by child `95dor-gud91`.
  - Carrier: 95dor-gud91
- Rewriting existing v1 files in old run directories is out of scope: spec `95cah-bic45` R-02 requires reading them, not converting them, and run directories are gitignored scratch.
  - Carrier-Declined: spec `95cah-bic45` R-02 requires v1 read compatibility only.

## Scope check

- Over-scope: none. Display formatting is not changed here.
- Under-scope: none. The worker template, validator, writer, reader, grouping, and every v1-key reader listed in Step 0 are covered. The declared `tests/test_question_*.py` pathspec covers the question test modules this child extends.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q tests/test_question_carrier.py tests/test_question_inbox.py tests/test_question_drain.py tests/test_question_resume.py tests/test_question_parking.py tests/test_runs_answer.py tests/test_tab_status.py tests/test_notify_telegram.py tests/test_artifact_id_runners_and_commit.py`
- `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/question_inbox.py`
- `python3 -m pytest` (core tier)

## Spec / documentation sync

N/A. This child implements spec `95cah-bic45` R-02 as written. The worker-facing schema text is the template in `runner_shared.questions_schema_literal`, which this child updates.

## Open questions

### OQ-01: Should the validator refuse a v1 worker entry after the switch?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No. It normalizes the entry and accepts it. Spec `95cah-bic45` R-02 requires reading v1 run files and emitting v2 for new runs; it does not require refusing a v1 worker entry, and a refusal would cost a repair turn whenever an older prompt is in use. RESOLVED 2026-12-06 by evidence: spec `95cah-bic45` R-02 (backward-compatibility bullet).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Covers `95cah-bic45` AC-01 (worker `questions[]`). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_carrier.py` output showing passing tests for a valid v2 worker outcome, a v1 worker outcome accepted through normalization, a v2 entry with a bad strength refused with a violation naming `recommendation.strength`, an `artifact_id` mismatch refused, and a duplicate `qid` refused.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Covers `95cah-bic45` AC-01 (v1 compatibility). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_inbox.py` output showing passing tests that (1) `write_question` writes a file whose `schema` is `aw.question/v2` and whose v2 fields pass `question_schema.validate_question_v2(scope="run")`, (2) `read_question_v2` returns a v2 dict for a hand-written `aw.question/v1` file without raising, and (3) a malformed v2 payload is refused before any file is created (assert the `questions/` directory has no new file).
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Covers `95cah-bic45` AC-01 (fingerprint normalized across v1 and v2). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_inbox.py` output showing a run directory holding one v1 file and one v2 file for the same question and option labels produces exactly one `QuestionGroup`, and that the group exposes both the v2 attributes (`subject_and_purpose`, `options_v2`, `recommendation_obj`) and the legacy attributes (`text`, `options`, `option_details`).
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_drain.py tests/test_question_resume.py tests/test_runs_answer.py tests/test_tab_status.py tests/test_notify_telegram.py` output showing: resume gating treats a v2 `blocking: false` question as non-gating; `aw runs answer --json` on a run holding a v2 question emits `question_id`, `text`, `options`, `gates_verdict`, `subject_and_purpose`, `blocking`, and `schema`; option number 1 is recorded as `choice: 0`; the tab-status blocking check and the notification batch both read a v2 question.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste the actual output of the full Required tests command list with its `N passed` line, `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/question_inbox.py` exiting 0, and the core-tier `python3 -m pytest` summary line.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: The worker contract, the writer, and the readers change together because a v2 file written before the readers accept it would break `aw runs answer` and resume gating.

Execute only after human approval and after child `26mew-ziv99` reaches `executed` (`item_dependencies: executed:26mew-ziv99`). Scope fence (declared in `.aw/records/meta/41vow-paz55.jsonl`): `agent_workflows/runner_shared.py`, `agent_workflows/question_inbox.py`, `agent_workflows/run_cli.py`, `agent_workflows/tab_status.py`, `agent_workflows/notify/core.py`, `tests/test_question_*.py`, `tests/test_runs_answer.py`, `tests/test_artifact_id_runners_and_commit.py`, `tests/test_notify_telegram.py`, `tests/test_tab_status.py`; justify any edit outside these paths with `--scope-reason` at finalize. Hard-MUST honesty rule: paste the actual command output for every test and type-check claimed in the `V-*` items; never claim success you did not run. Commit only scoped changes with `aw commit 41vow-paz55 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 41vow-paz55 --actor <agent/model> --message <summary> --apply` after every validation item passes.
