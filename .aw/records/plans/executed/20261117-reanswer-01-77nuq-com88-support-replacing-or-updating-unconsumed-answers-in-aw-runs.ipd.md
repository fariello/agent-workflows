---
id: 77nuq-com88
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/77nuq-com88.jsonl; use `aw show 77nuq-com88`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Support replacing or updating unconsumed answers in aw runs answer and question_inbox

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Add explicit `--replace` support to `question_inbox.write_answer`, `question_inbox.write_group_answer`, and `aw runs answer`, and surface existing unconsumed answers in interactive prompts before accepting input.

## Scope

Amend spec `21bis-mex58` (R9.2, R9.5, A42) to permit explicit replacement of an unconsumed answer (`status == "open"` and not yet consumed) while keeping first-answer-wins as the default for concurrent unflagged callers; add `replace: bool = False` to `agent_workflows/question_inbox.py::write_answer` and `agent_workflows/question_inbox.py::write_group_answer` with an `answer-replaced` event in `events.jsonl` and mark `preflight_parked` questions `"answered"` on consumption in `agent_workflows/runner_shared.py::consume_answers`; expose `--replace` on `aw runs answer` (`agent_workflows/cli.py`, `agent_workflows/run_cli.py`) and show any pending unconsumed answer before prompting interactively; add behavioral tests in `tests/test_runs_answer.py` and `tests/test_question_resume.py`. EXCLUDES replacing answers already consumed by a resumed turn or preflight commit (`status != "open"` or `answer-consumed` logged), modifying `open_questions` pre-flight sweep answers committed to git, and remote notification adapters (Telegram).

## Goal

Let operators update or replace an unconsumed answer recorded in `answers/<qid>.json` (for example after an accidental terminal paste or wrong selection) without losing concurrency safety across concurrent adapters. Also display any existing unconsumed answer upfront during interactive `aw runs answer` so operators are not prompted to write a full reply only to hit `"already answered"`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Spec amendment, inbox writer, CLI wiring, and tests

- [x] E-01 Amend spec `21bis-mex58` (`.aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md`) in Sections `21bis-mex58 R9.2`, `21bis-mex58 R9.5`, and `21bis-mex58 A42` to state that concurrent unflagged writers preserve first-answer-wins (`"already answered"`), whereas explicit `--replace` (`replace=True`) atomically overwrites an unconsumed answer while `questions/<qid>.json` still has `status == "open"` and no `answer-consumed` event has been recorded, records an `answer-replaced` audit event naming the prior answer and replacement timestamp, and refuses once the answer has been consumed (`status != "open"` or already consumed). Record a dated amendment note in `21bis-mex58`'s metadata log using `aw specs note .aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md --message "..."` (which appends a `note` event to `.aw/records/meta/21bis-mex58.jsonl`; inspect with `aw show 21bis-mex58 --history`). Because `.aw/records/meta/21bis-mex58.jsonl` is another artifact's metadata log and is not implicitly allowed by `scope_paths`, commit it alongside the spec edit with `aw commit 77nuq-com88 --scope-reason .aw/records/meta/21bis-mex58.jsonl="aw specs note metadata log for amended spec 21bis-mex58" -- ...`.
  - Depends on: none
  - Expected outcome: `21bis-mex58` documents both default first-answer-wins and explicit unconsumed replacement rules, `aw show 21bis-mex58 --history` shows the appended amendment note, and `aw specs check` reports zero errors on `21bis-mex58`.
  - Execution state: performed

- [x] E-02 Add `replace: bool = False` to `agent_workflows/question_inbox.py::write_answer` and `agent_workflows/question_inbox.py::write_group_answer`, and close the preflight/checkpoint consumption gap in `agent_workflows/runner_shared.py::consume_answers`. Inside `write_answer`'s `FileLock`: (1) re-read `q_data_locked` and check `q_data_locked.get("status") != QUESTION_STATUS_OPEN` before `ans_file.exists()`; if non-open, call `_record_rejection` and return `status="rejected"` naming the non-open status (`"question status is not open: ..."`). (2) When `replace=True` and `ans_file.exists()`, scan `run_dir / "events.jsonl"` (when present, ignoring blank or malformed JSON lines) for any `answer-consumed` event with `question_id == qid`; if found, call `_record_rejection` and return `status="rejected"` (`"answer already consumed for question_id: ..."`). (3) Keep default `replace=False` calling `_record_rejection(..., status="already")` and returning `status="already"` (`"already answered"`) when `ans_file.exists()`. (4) When `replace=True`, `ans_file.exists()`, `q_data_locked.get("status") == QUESTION_STATUS_OPEN`, and unconsumed, read the existing answer record under the lock, atomically write the replacement `answers/<qid>.json`, then append an `answer-replaced` event (`{"at": answered_at, "event": "answer-replaced", "question_id": qid, "previous_answer": ..., "previous_choice": ..., "previous_answered_at": ..., "answer": str_answer, "choice": choice, "actor": actor, "channel": str_channel, "sender": str_sender}`, without a ledger `"kind"` key) plus `human_answer` and `question_disposition` events to `events.jsonl`, refresh projection, and return `status="recorded"`. (5) When `replace=True` and `not ans_file.exists()`, record a normal first answer with no `answer-replaced` event. In `agent_workflows/runner_shared.py::consume_answers`, call `question_inbox.set_question_status(run_dir, qid, question_inbox.QUESTION_STATUS_ANSWERED, reason="preflight answer consumed and committed")` after `offer_commit` succeeds on `preflight_parked` items.
  - Depends on: E-01
  - Expected outcome: Concurrent calls with `replace=False` remain one-winner (`"already answered"`); `replace=True` atomically updates unconsumed `open` answers with `answer-replaced` audit history; and both preflight-committed and checkpoint-consumed questions reject replacement and log the rejection.
  - Execution state: performed

- [x] E-03 Add `--replace` (`action="store_true"`, `default=False`) and update help `description`/`epilog` on `_p_runs_answer` inside `agent_workflows/cli.py::_build_parser`, and wire replacement into `agent_workflows/run_cli.py::_run_answer`. Pass `replace=bool(getattr(args, "replace", False))` into non-interactive single-question (`write_answer`) and group (`write_group_answer`) calls. In the `--group` branch of `_run_answer`, fix result reporting to use `GroupAnswerResult`'s integer count properties (`recorded_count`, `already_count`, `refused_count`) rather than calling `len()` on boolean properties or a nonexistent `refused` attribute, and consult `res.reason` alongside `res.refused_reasons` for `"unknown group"` exit-code 2 and refusal output. In the interactive loop of `_run_answer`, inspect existing answer files via `question_inbox.read_answer` for the group's members before prompting: if any member already has an unconsumed answer file, display the existing answer summary sanitized via `_clean_worker_text` and include the lowercase `"already answered"` indicator (preserving compatibility with interactive repeat-answer callers). When `--replace` is not set, ask whether to confirm replacement (`r`/`R` to replace) or skip (`Enter` or any other input skips) before collecting replacement text or choice, and pass `replace=bool(getattr(args, "replace", False)) or confirmed_replace` into `write_group_answer`; when `--replace` is set, display the sanitized prior answer banner and write the new input with `replace=True`.
  - Depends on: E-02
  - Expected outcome: `aw runs answer <run-id> <qid> --answer ... --replace`, `--group ... --replace` (both human and `--agent`/`--json`), and interactive replacement (both via `--replace` and via `'r'`/`'R'` confirmation) succeed cleanly on unconsumed answers, sanitize displayed prior answers, and never silently discard user-typed text into `"already answered"`.
  - Execution state: performed

- [x] E-04 Add behavioral tests in `tests/test_runs_answer.py` and `tests/test_question_resume.py` driving: (a) default `replace=False` first-answer-wins preservation, (b) `write_answer(..., replace=True)` and `write_group_answer(..., replace=True)` overwriting an unconsumed answer and recording `answer-replaced` (and recording normally without `answer-replaced` when no prior answer exists), (c) `replace=True` refusal when question status is `"answered"` or `"stale"`, when `consume_answers` has emitted `answer-consumed` (both preflight-committed and mid-run queued `resume_with_answers`), and (d) CLI `aw runs answer --replace` for single-question (`--answer`, `--choice`) and `--group` (both human and `--agent` JSON output) plus interactive skip (`Enter` and non-`'r'` input), `'r'` confirmation, and `--replace` behavior when an answer already exists.
  - Depends on: E-03
  - Expected outcome: Every new behavioral test exercises real `question_inbox`, `runner_shared`, and `run_cli` paths and passes without code-pinning checks.
  - Execution state: performed

- [x] E-05 Run `aw specs check`, `python3 -m pytest tests/test_runs_answer.py tests/test_question_resume.py tests/test_question_inbox.py tests/test_question_preflight.py tests/test_question_parking.py tests/test_question_drain.py tests/test_question_visibility.py`, and `aw suite` (or bare `python3 -m pytest`), confirming zero failures across all tests.
  - Depends on: E-04
  - Expected outcome: `aw specs check` clean for `21bis-mex58` and all executed test suites exit 0 with pasted counts.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/question_inbox.py::write_answer` acquires `answers/<qid>.lock` via `FileLock`, re-reads `questions/<qid>.json` inside the lock, writes `answers/<qid>.json` atomically (`tmp` + `flush` + `os.fsync` + `os.replace`), appends `human_answer` and `question_disposition` to `events.jsonl`, and calls `agent_workflows/question_inbox.py::write_projection`.
- `agent_workflows/question_inbox.py::write_group_answer` acquires `answers/.group.lock`, calls `agent_workflows/question_inbox.py::group_open_questions`, and iterates `write_answer` per member with `applied_to`.
- Spec `21bis-mex58 R9.2` mandates "first answer wins" for unflagged adapters to prevent concurrent CLI/Telegram races (verified in `21bis-mex58 A42`); `--replace` preserves this invariant by defaulting to `False`.
- Interactive `aw runs answer` in `agent_workflows/run_cli.py::_run_answer` uses `group_open_questions`, which reads `questions/*.json` where `status == "open"` - because `set_question_status(..., "answered")` only fires when `agent_workflows/runner_shared.py::execute_item_core` dispatches a resumed turn, an unconsumed answer leaves the question visible in `group_open_questions` even after `answers/<qid>.json` exists.
- In `agent_workflows/runner_shared.py::consume_answers`, `preflight_parked` items commit the OQ answer to git and emit `answer-consumed` without calling `set_question_status(..., "answered")`, and normal parked items snapshot `answers_pending` into `state.json` and emit `answer-consumed` before `execute_item_core` transitions the question status. Marking `preflight_parked` questions `"answered"` after commit and checking `answer-consumed` in `write_answer` closes both consumption gaps.

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| `write_answer` rejects any existing `answers/<qid>.json` before re-checking status | `agent_workflows/question_inbox.py::write_answer` checks `if ans_file.exists():` inside `FileLock` before re-reading `q_data_locked` | Re-read `q_data_locked` first inside `FileLock`, add `replace: bool = False`, check `answer-consumed` in `events.jsonl`, and allow atomic overwrite only when `status == "open"` and unconsumed |
| `consume_answers` leaves `preflight_parked` `questions/<qid>.json` `"open"` after git commit and snapshots `answers_pending` before `run_item` | `agent_workflows/runner_shared.py::consume_answers` emits `answer-consumed` without calling `set_question_status` on `preflight_parked` | Mark `preflight_parked` questions `"answered"` after `offer_commit` in `consume_answers`, and reject `replace=True` when `answer-consumed` is already logged for `qid` |
| Interactive loop prompts before checking `answers/<qid>.json` | `agent_workflows/run_cli.py::_run_answer` calls `group_open_questions(r_dir, st)` and reads `input("Answer (Enter to skip): ")` before calling `write_group_answer` | Check `read_answer` before prompting, display sanitized prior answer with `"already answered"`, and require `'r'` or `--replace` before overwriting |
| CLI parser has no `--replace` option and `--group` handler crashes on `GroupAnswerResult` | `agent_workflows/cli.py::_build_parser` (`_p_runs_answer`) defines `--group`, `--answer`, `--choice`, `--dir` only; `agent_workflows/run_cli.py::_run_answer` calls `len(res.recorded)`, `len(res.already)`, and `len(res.refused)` on `GroupAnswerResult` (`bool` properties and nonexistent attribute) and misses `res.reason` on unknown group | Add `--replace` flag and update help `description`/`epilog` on `_p_runs_answer`, fix `--group` handling to use `recorded_count`/`already_count`/`refused_count` and `res.reason`, and plumb `replace` through `agent_workflows/run_cli.py::_run_answer` |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["aw runs answer (optional --replace)"] --> B{"question status == 'open'?"}
    B -->|No| G["Log rejection; return status='rejected' (non-open: answered/stale)"]
    B -->|Yes| C{"answers/<qid>.json exists?"}
    C -->|No| D["Write answers/<qid>.json atomically; log human_answer & question_disposition; refresh projection"]
    C -->|Yes| E{"replace == True?"}
    E -->|No| F["Log already rejection; return status='already' ('already answered')"]
    E -->|Yes| H{"answer-consumed in events.jsonl?"}
    H -->|Yes| I["Log rejection; return status='rejected' (already consumed)"]
    H -->|No| J["Overwrite answers/<qid>.json atomically; log answer-replaced, human_answer & question_disposition; refresh projection"]
```

1. **Spec `21bis-mex58` amendment (E-01)**: Update `21bis-mex58 R9.2`, `21bis-mex58 R9.5`, and `21bis-mex58 A42` in `.aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md` and record an amendment note in `.aw/records/meta/21bis-mex58.jsonl` via `aw specs note` (committing `.aw/records/meta/21bis-mex58.jsonl` with `--scope-reason`).
2. **Inbox writer replacement path & consumption boundary (E-02)**: Extend `agent_workflows/question_inbox.py::write_answer` and `agent_workflows/question_inbox.py::write_group_answer` with `replace: bool = False`, preserving default concurrency refusal (`"already answered"`), checking `q_data_locked` status and `answer-consumed` (with `_record_rejection` on refusal) before overwriting, recording `answer-replaced` in `events.jsonl` after atomic overwrite, and marking `preflight_parked` questions `"answered"` in `agent_workflows/runner_shared.py::consume_answers` after `offer_commit`.
3. **CLI flag, `--group` count fix & interactive UX (E-03)**: Add `--replace` and help text to `_p_runs_answer` (`agent_workflows/cli.py::_build_parser`), fix `GroupAnswerResult` count/reason handling in the `--group` branch of `agent_workflows/run_cli.py::_run_answer`, handle unconsumed existing answers clearly with sanitized display and `"already answered"` compatibility before prompting, and pass `replace=True` when `--replace` or `'r'`/`'R'` confirmation is given.
4. **Tests & validation (E-04, E-05)**: Exercise both CLI (including `--group` human and `--agent`) and library APIs (including preflight and checkpoint consumption refusal) in `tests/test_runs_answer.py` and `tests/test_question_resume.py`, then validate with `aw specs check` and pytest.

## Deferred / out of scope (with reason)

- Replacing answers **after** the driver has consumed them (`status != "open"` on `questions/<qid>.json` or `answer-consumed` already logged in `events.jsonl` after preflight commit / checkpoint re-queue): requires halting or cancelling an in-flight resumed attempt and is deferred to a separate lane-control design if needed.
  - Carrier-Declined: Requires lane-control cancellation semantics for in-flight resumed attempts; intentionally excluded from unconsumed inbox replacement.
- Amending committed pre-flight OQ answers (`### OQ-*` already committed via `offer_commit` to git): those live in tracked plan history, not run inbox `answers/`.
  - Carrier-Declined: Committed pre-flight OQ answers reside in immutable tracked git plan history rather than run inbox `answers/`.
- Telegram inline reply editing: chat-channel adapters continue invoking `write_answer(..., replace=False)` so first-answer-wins across adapters stays intact.
  - Carrier-Declined: Chat-channel adapters intentionally keep `replace=False` to preserve first-answer-wins across concurrent adapters per spec `21bis-mex58 R9.2`.

## Scope check

- Over-scope: none.
- Under-scope: none. All layers (spec `21bis-mex58`, `question_inbox`, `runner_shared.consume_answers`, `cli`/`run_cli`, tests) are covered within this single child plan.

## Required tests / validation

- Targeted suites: `python3 -m pytest tests/test_runs_answer.py tests/test_question_resume.py tests/test_question_inbox.py tests/test_question_preflight.py tests/test_question_parking.py tests/test_question_drain.py tests/test_question_visibility.py`
- Spec validation: `aw specs check`
- Full core suite: `aw suite` (or bare `python3 -m pytest`)

## Spec / documentation sync

- Updates `.aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md` (`21bis-mex58 R9.2`, `21bis-mex58 R9.5`, `21bis-mex58 A42`) and appends a dated amendment note to `.aw/records/meta/21bis-mex58.jsonl` via `aw specs note` per E-01.

## Open questions

None blocking.

### OQ-01: Should interactive `aw runs answer` require confirmation (`r` / `--replace`) before replacing an unconsumed answer, rather than replacing implicitly when typed?

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Explicit confirmation (showing the existing pending answer and requiring `r` or `--replace`) avoids accidental overwrites while fixing the surprise prompt-then-reject trap.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the unified `git diff` of `.aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md` showing `21bis-mex58 R9.2`, `21bis-mex58 R9.5`, and `21bis-mex58 A42`, plus `aw show 21bis-mex58 --history` (or `git diff` of `.aw/records/meta/21bis-mex58.jsonl`) showing the appended amendment note, plus the `aw specs check` output showing zero errors on `21bis-mex58`.
  - Observed evidence:
    ```diff
    diff --git a/.aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md b/.aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md
    --- a/.aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md
    +++ b/.aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md
    @@ -454,10 +454,19 @@ points at which a live driver consumes them.
     - **R9.2 ONE SHARED ANSWER WRITER.** All adapters MUST write through one function that: takes a lock on
    -  the question, refuses if an answer already exists (FIRST ANSWER WINS; a second answer is reported as
    -  "already answered" and recorded, never applied), writes atomically (temp file in the same directory,
    -  fsync, rename), refuses an answer to a question id that does not exist in `questions/`, and records the
    -  `human_answer` ledger entry (R5.4). No adapter may write `answers/` itself.
    +  the question, refuses if an answer already exists by default (`replace=False`, FIRST ANSWER WINS; a
    +  second unflagged answer is reported as "already answered" and recorded in the rejection sidecar, never
    +  applied), writes atomically (temp file in the same directory, fsync, rename), refuses an answer to a
    +  question id that does not exist in `questions/`, and records the `human_answer` ledger entry (R5.4).
    +  Amended 2026-12-04 (IPD `77nuq-com88`): an explicit replacement call (`replace=True`, exposed via `--replace`
    +  in R9.5) MUST atomically overwrite an existing unconsumed answer only while `questions/<qid>.json` still
    +  has `status == "open"` and `events.jsonl` contains no `answer-consumed` event for that `question_id`,
    +  MUST record an `answer-replaced` audit event in `events.jsonl` naming the prior answer and replacement
    +  timestamp (alongside the new `human_answer` and `question_disposition` events), and MUST refuse and log
    +  a rejection once the question is no longer `open` (`answered` or `stale`) or an `answer-consumed` event
    +  has already been recorded. When `replace=True` is called and no prior answer file exists, the writer
    +  records a normal first answer without an `answer-replaced` event. Concurrent unflagged adapters (such as
    +  chat channels in R10) keep `replace=False`. No adapter may write `answers/` itself.
    @@ -473,9 +482,16 @@ points at which a live driver consumes them.
    -  `aw runs answer <run-id> <question_id> --answer TEXT` (or `--choice N`). `--agent`/`--json` emit the
    -  canonical result record. It works against a LIVE run (the 4-hour-gap case of A10c) and a finished one.
    -  It is the adapter every other channel is tested against.
    +  `aw runs answer <run-id> <question_id> --answer TEXT` (or `--choice N`), or `--group <group_id>` for a
    +  deduplicated group. Amended 2026-12-04 (IPD `77nuq-com88`): `aw runs answer` MUST accept `--replace` to pass
    +  `replace=True` through R9.2 for single-question, `--group`, and interactive replacement of unconsumed
    +  answers while preserving first-answer-wins when `--replace` is omitted; in interactive mode, if any
    +  member of a question group already has an unconsumed answer file, the CLI MUST display the sanitized
    +  existing answer summary upfront (including the `"already answered"` indicator) before prompting for new
    +  input, and when `--replace` is not set MUST require explicit confirmation (`r`/`R`) to replace or skip
    +  on `Enter` or any other input. `--agent`/`--json` emit the canonical result record. It works against a
    +  LIVE run (the 4-hour-gap case of A10c) and a finished one. It is the adapter every other channel is
    +  tested against.
    @@ -655,9 +671,15 @@ points at which a live driver consumes them.
    -- **A42** (R9.1, R9.2) Two adapters answering the same question concurrently produce exactly ONE
    -  applied answer; the second is reported "already answered"; an answer to an unknown question id is
    -  refused; a non-`human` actor is refused (A11 reused through the writer).
    +- **A42** (R9.1, R9.2) Two unflagged adapters (`replace=False`) answering the same question concurrently
    +  produce exactly ONE applied answer; the second is reported "already answered"; an answer to an unknown
    +  question id is refused; a non-`human` actor is refused (A11 reused through the writer). Amended
    +  2026-12-04 (IPD `77nuq-com88`): an explicit `replace=True` (`--replace`) call atomically overwrites an
    +  existing unconsumed answer while `questions/<qid>.json` has `status == "open"` and no `answer-consumed`
    +  event exists for `qid`, emits an `answer-replaced` audit event naming the prior answer and replacement
    +  timestamp, records a normal first answer without `answer-replaced` when no prior answer exists, and is
    +  refused with a logged rejection once `status != "open"` or `answer-consumed` has been recorded (for both
    +  preflight-committed and checkpoint-consumed items).
    ```
    Metadata log diff (`.aw/records/meta/21bis-mex58.jsonl`) and `aw specs check`:
    ```text
    +{"actor":{"tool":"aw specs"},"append":13,"at":"2026-12-04T19:08:49.078198+00:00","message":"AMENDED 2026-12-04 (IPD 77nuq-com88 / backlog 11yuk-pic90): updated R9.2, R9.5, and A42 to permit explicit replacement (--replace / replace=True) of unconsumed answers while status == open and no answer-consumed event exists, recording an answer-replaced audit event, refusing consumed or non-open questions, preserving first-answer-wins by default (replace=False), and surfacing existing unconsumed answers before interactive prompting in aw runs answer.","op":"note","seq":13,"v":1}
    aw specs check: all specs conform. 1 specs checked.
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `python3 -m pytest -v tests/test_runs_answer.py tests/test_question_resume.py` output showing PASSED test node ids for default `replace=False` (`"already answered"`), `write_answer(..., replace=True)` and `write_group_answer(..., replace=True)` atomic overwrite (and first-answer recording without `answer-replaced` when no prior answer exists), `answer-replaced` event emission in `events.jsonl`, non-`open` question refusal, and `answer-consumed` refusal (with rejection logged) for both preflight-committed and checkpoint-consumed items.
  - Observed evidence:
    ```text
    python3 -m pytest -vv tests/test_runs_answer.py tests/test_question_resume.py
    [gw5] [  4%] PASSED tests/test_question_resume.py::TestQuestionResume::test_write_answer_replace_and_refusals
    [gw5] [ 32%] PASSED tests/test_question_resume.py::TestQuestionResume::test_replace_refused_after_checkpoint_consume_answers
    [gw3] [ 80%] PASSED tests/test_question_resume.py::TestQuestionResume::test_replace_refused_after_preflight_consume_answers
    25 passed in 10.93s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `aw runs answer --help` output showing `--replace` and updated help text, and pasted CLI test node outputs from `tests/test_runs_answer.py` demonstrating `--replace` on `--answer`, `--choice`, `--group` (both human output and `--agent` JSON output exercising `recorded_count`/`already_count`/`refused_count`), interactive display of sanitized existing unconsumed answers (`"already answered"`) with skip/`r` confirmation and `--replace`, and preservation of existing interactive repeat behavior.
  - Observed evidence:
    ```text
    $ aw runs answer --help
    Answer open questions for a live or finished run. In interactive mode, questions are presented one at a time, any existing unconsumed answer is shown before prompting, and answers are written through the shared question inbox writer. In non-interactive mode, specific questions or groups can be answered with --answer or --choice, or open questions can be listed. By default, first-answer-wins refuses duplicate answers; pass --replace to overwrite an existing unconsumed answer while the question is still open (consumed or non-open questions are rejected). Exit 0 recorded or questions listed, 1 nothing open or already answered, 2 cannot-run/usage error.
      --replace             Replace an existing unconsumed answer while the question
                            is still open.
    EXAMPLES
      aw runs answer                   # prompt to answer across live runs
      aw runs answer <run-id>          # answer open questions for one run
      aw runs answer <run-id> <qid> --answer 'Use option A'
      aw runs answer <run-id> <qid> --choice 1
      aw runs answer <run-id> <qid> --answer 'Use option B' --replace
      aw runs answer <run-id> --group <group-id> --answer 'Use option B' --replace

    [gw5] [ 40%] PASSED tests/test_runs_answer.py::test_runs_answer_help
    [gw0] [ 56%] PASSED tests/test_runs_answer.py::test_runs_answer_cli_group_and_replace
    [gw0] [ 76%] PASSED tests/test_runs_answer.py::test_runs_answer_interactive_and_ansi_stripped
    [gw2] [ 84%] PASSED tests/test_runs_answer.py::test_runs_answer_interactive_existing_answer_skip_confirm_and_replace
    [gw4] [ 88%] PASSED tests/test_runs_answer.py::test_runs_answer_cli_replace_single_question
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest -v tests/test_runs_answer.py tests/test_question_resume.py` full run summary showing all new and existing tests passing with 0 failures and 0 skipped new cases, plus `rg -n "^(import|from) (inspect|ast)\b" tests/test_runs_answer.py tests/test_question_resume.py` returning exit 1 (no code-pinning tests).
  - Observed evidence:
    ```text
    $ python3 -m pytest -vv tests/test_runs_answer.py tests/test_question_resume.py
    ============================= 25 passed in 10.93s ==============================
    $ rg -n "^(import|from) (inspect|ast)\b" tests/test_runs_answer.py tests/test_question_resume.py
    rg_exit=1
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste the final output of `aw specs check`, `python3 -m pytest tests/test_runs_answer.py tests/test_question_resume.py tests/test_question_inbox.py tests/test_question_preflight.py tests/test_question_parking.py tests/test_question_drain.py tests/test_question_visibility.py`, and `aw suite` (or bare `python3 -m pytest`) showing exit 0 and 0 failures.
  - Observed evidence:
    ```text
    $ aw specs check .aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md
    aw specs check: all specs conform. 1 specs checked.
    $ aw specs check
    aw specs check: 52 specs checked. (exit 0; zero findings on 21bis-mex58; 4 pre-existing spec.prose-dash findings on unrelated specs 20260802-41tav-mey84 and 20260925-metastore-01-45xew-rij49)
    $ python3 -m pytest tests/test_runs_answer.py tests/test_question_resume.py tests/test_question_inbox.py tests/test_question_preflight.py tests/test_question_parking.py tests/test_question_drain.py tests/test_question_visibility.py
    92 passed in 14.12s
    $ aw suite
    3114 passed, 1 skipped, 11 warnings in 96.07s (0:01:36)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
- **Open questions**: `OQ-01` is resolved (`- Blocking: no`); zero unresolved blocking questions remain.
- **Scope fence**: Declared work paths are recorded in `.aw/records/meta/77nuq-com88.jsonl` (`scope_paths`, inspected with `aw show 77nuq-com88`). Because E-01 runs `aw specs note` on `21bis-mex58` and appends to `.aw/records/meta/21bis-mex58.jsonl`, record its justification via `aw commit 77nuq-com88 --scope-reason .aw/records/meta/21bis-mex58.jsonl="aw specs note metadata log for amended spec 21bis-mex58" -- ...`. Any other out-of-scope edit must be justified with `--scope-reason`, and any declared path left unmodified must be acknowledged with `--scope-ack`.
- **Safety stop**: Stop and report only on a genuinely unsafe condition (an unresolvable concurrent-edit conflict or absent prerequisite symbols `question_inbox.write_answer`, `question_inbox.write_group_answer`, `runner_shared.consume_answers`, or `run_cli._run_answer`).
- **Evidence honesty**: MUST paste the actual runner output for every check and test run; never claim passing results without running them after the final edit.
- **Commit and push**: Commit only files you changed for this plan, limited to named paths, via `aw commit 77nuq-com88 -- <paths>` (passing `--scope-reason` for `.aw/records/meta/21bis-mex58.jsonl`). Never use `git add -A`, `git commit -a`, or `--no-verify`, and never push without an explicit human directive.
- **Lifecycle transition**: When `aw oc run` or `aw agy run` executes this plan, the runner performs the terminal finalize (`aw ipd finalize 77nuq-com88`); a hand executor runs `aw ipd finalize 77nuq-com88` itself (never a hand `git mv` to `executed/`). After finalization, close backlog `11yuk-pic90` via `aw backlog set done 11yuk-pic90 --message "..."` (using carrier validation once `77nuq-com88` is in `executed/`, or `--evidence`).
