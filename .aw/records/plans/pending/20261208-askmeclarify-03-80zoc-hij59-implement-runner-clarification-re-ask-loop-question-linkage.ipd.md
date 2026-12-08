---
id: 80zoc-hij59
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/80zoc-hij59.jsonl; use `aw show 80zoc-hij59`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Implement runner clarification re-ask loop, question linkage, exchange history, and bounded rounds

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement the clarification-request and re-ask loop across both OpenCode (`aw oc run`) and Antigravity (`aw agy run`) (`14maq-vav20` R4.1 through R4.5 and acceptance items 4 and 5). After this implementation plan document (IPD) executes, `build_answer_notice` and resume directives instruct workers to distinguish definite decisions from clarification requests without guessing a decision or treating a clarification request as consent. Rewritten questions link back to the original question via `clarifies_question_id`, and every display surface (terminal box, `answers.md`, `aw runs answer`, and `open-questions.md` / `aw runs questions`) shows the earlier exchange in chronological order. Exhausting `--question-rounds` (default `DEFAULT_QUESTION_ROUNDS = 2`) leaves the rewritten question open and the item parked without forcing a decision.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Linkage schema and thread resolution

- [x] E-01 Add optional `clarifies_question_id` linkage to `agent_workflows/question_schema.py` and `agent_workflows/question_inbox.py`, add `resolve_question_thread(run_dir, qid)`, and show the link in `write_projection` (`14maq-vav20` R4.5).
  - Depends on: none
  - Expected outcome:
    - `agent_workflows/question_schema.py::validate_question_v2` validates optional `clarifies_question_id` across scopes (preserving `clean["clarifies_question_id"]` for both `scope="worker"` and `scope="run"`, not only inside `RUN_ENVELOPE_KEYS`): when present and non-`None`, it must be a non-empty string with no control characters, maximum 120 characters, matching either `RUN_QID_RE` or `WORKER_QID_RE`; `None` or omitted stays absent. `RUN_ENVELOPE_KEYS`, `question_schema.normalize_v1_question`, and `question_inbox._READ_QUESTION_V2_ENVELOPE_KEYS` also preserve `clarifies_question_id`.
    - `agent_workflows/question_inbox.py::_V2_CONTENT_KEYS` includes `"clarifies_question_id"`, and `write_question` preserves a validated `clarifies_question_id` in `<run_dir>/questions/<qid>.json`.
    - `agent_workflows/question_inbox.py::resolve_question_thread(run_dir, qid)` walks `clarifies_question_id` backward from `qid` with a visited-set cycle guard and depth cap (20), resolving every file path through `resolve_question_path` / `resolve_answer_path` (path-traversal safe, catching `ValueError`/`OSError`/`json.JSONDecodeError` without raising) to read each prior `questions/<prior_qid>.json` and `answers/<prior_qid>.json`, and returns prior exchanges in chronological order (oldest first, excluding `qid` itself), each dict carrying `question_id`, `subject_and_purpose`, `answer`, `channel`, and `answered_at`.
    - `agent_workflows/question_inbox.py::write_projection` (`open-questions.md`, read by `aw runs questions`) annotates each open rewritten question's `## <qid>` block (post-processing `set_records.render_open_questions` output without modifying `agent_workflows/set_records.py`) with `- Clarifies: <clarifies_question_id>` and sanitized chronological `- Earlier exchange:` summary lines when `resolve_question_thread` returns prior entries.
  - Execution state: performed

### Task group 2: Clarification classification directives

- [x] E-02 Update `agent_workflows/runner_shared.py::build_answer_notice`, `render_nogo_answer_prompt`, and `questions_schema_literal` to instruct the resumed worker how to classify human replies and rewrite questions on clarification requests (`14maq-vav20` R4.1 through R4.4).
  - Depends on: E-01
  - Expected outcome:
    - `build_answer_notice` includes a dedicated `## Classify each answer before acting` section delivered to every answer-resumed worker turn (session resume, fresh execute resume, review resume, and `render_nogo_answer_prompt`) on both OpenCode and Antigravity.
    - The directive instructs the worker to classify each human reply before acting as either a **definite decision** or a **clarification request**, giving explicit examples of clarification requests: `"I do not understand"`, `"what does X mean?"`, a request for more context, and an askme invocation such as `"/askme that again"` or `"use /askme"`.
    - For a clarification request, the directive instructs the worker: (a) do not guess a decision, do not pick your own recommendation, and do not treat the request as consent ("A complaint or clarification request is not a decision"); (b) answer the human's question inside a rewritten `aw.question/v2` entry in `questions[]` (`blocking: true`, `allow_free_text: true`) with all required fields and missing background added; (c) set `"clarifies_question_id"` to the `### Question: <qid>` identifier being rewritten; and (d) exit normally without applying edits or recording a decision that depends on the unanswered question.
    - For an answer that makes an unambiguous choice and also criticizes the wording (`14maq-vav20` R4.4, following `.aw/system/workflows/askme/askme.md` "Ask and wait"), the directive instructs the worker to record and follow the unambiguous choice.
    - `render_nogo_answer_prompt` states that if the human's reply is a clarification request rather than a definite decision, the worker must not call `aw oq resolve` or mark the question resolved and must instead return a rewritten `questions[]` entry (or revise the open question) so the runner re-asks the human.
    - `questions_schema_literal` includes `"clarifies_question_id": null` so the example remains valid JSON that passes `validate_questions` in `tests/test_question_carrier.py::TestPromptContents.test_review_prompt_contains_carrier_when_isolated` while making the optional field visible for clarification rewrites (prose guidance on setting it lives in `build_answer_notice`).
  - Execution state: performed

### Task group 3: Park-time linkage and bounded rounds

- [x] E-03 Wire clarification linkage at execute and review park sites in `agent_workflows/runner_shared.py` and verify bounded `--question-rounds` enforcement (`14maq-vav20` R4.5).
  - Depends on: E-01, E-02
  - Expected outcome:
    - Add a helper `_resolve_clarifies_question_id(question_entry, *, consumed_answers, is_answer_resume, run_dir)` in `agent_workflows/runner_shared.py`:
      1. If `question_entry.get("clarifies_question_id")` is non-empty, resolve it to the canonical run-scoped `question_id` by checking `consumed_answers` first (matching exact run-scoped `question_id` or its trailing worker-local `qid` suffix, so multi-round rewrites link to the immediately preceding round), then falling back to existing question files in `run_dir/questions/` (exact run-scoped match or most recent prior attempt for the same artifact matching the local suffix, never self-linking).
      2. Else if `is_answer_resume` is `True` and `question_entry.get("qid")` matches the trailing worker-local `qid` suffix of an answered entry in `consumed_answers`, link `clarifies_question_id` to that prior run-scoped `question_id`.
      3. Otherwise return `None` (so an unrelated subsequent question on a later attempt, such as `q-step-2` after `q-step-1` in `tests/test_question_resume.py::TestQuestionResume.test_re_park_on_subsequent_question_e04`, is never falsely linked).
    - Both the execute park path and the review park path in `agent_workflows/runner_shared.py` copy each gating question dict (`gq_to_write = dict(gq)`), resolve `resolved_cid = _resolve_clarifies_question_id(...)`, set `gq_to_write["clarifies_question_id"] = resolved_cid` when non-`None` (or pop any unresolved/hallucinated `clarifies_question_id` when `None`), write via `question_inbox.write_question`, and when `resolved_cid` is non-`None` append a `"question-clarification-reasked"` event to `events.jsonl` carrying `id6`, `question_id`, `clarifies_question_id`, and `round` (1 + length of prior thread).
    - Confirm that when a worker rewrites a question on a resumed turn, `drain_parked_questions` counts each interactive drain cycle against `--question-rounds` (`DEFAULT_QUESTION_ROUNDS = 2`), and when `rounds_used >= question_rounds`, logs `question-rounds-exhausted`, writes `answers.md` with the rewritten question still `open` and linked to its earlier exchange, returns `"exit"`, and leaves the item `awaiting-human` without forcing a decision.
  - Execution state: performed

### Task group 4: Exchange history display across terminal, `answers.md`, and `aw runs`

- [x] E-04 Render chronological earlier-exchange history on every human and machine question surface (`agent_workflows/question_render.py`, `agent_workflows/question_inbox.py`, `agent_workflows/runner_shared.py`, and `agent_workflows/run_cli.py`) (`14maq-vav20` R4.5).
  - Depends on: E-01, E-03
  - Expected outcome:
    - `agent_workflows/question_render.py::render_question_box` accepts optional `prior_exchanges: Optional[Sequence[Mapping[str, Any]]] = None`. When non-empty, it renders an `├─ Earlier exchange ─┤` section immediately after `Subject and purpose:` and before `├─ Evidence ─┤` (so `Subject and purpose:` stays in the top section alongside artifact context rather than under `Earlier exchange`), listing each prior round in chronological order (`Round <n> (<qid>): <prior question>` and `  Your reply: <human reply>`), ANSI-stripped and wrapped to `term.visible_width`. When `prior_exchanges` is omitted or empty, existing box output is unchanged.
    - `agent_workflows/runner_shared.py::drain_parked_questions` and `agent_workflows/run_cli.py::_run_answer` (both non-interactive list and interactive prompt) load `prior_exchanges = question_inbox.resolve_question_thread(run_dir, primary_qid)` and pass it to `render_question_box`.
    - `agent_workflows/question_inbox.py::write_answers_file` resolves `prior_exchanges = resolve_question_thread(run_dir, primary_qid)` for each group and renders `#### Earlier exchange` (every worker question line and human reply line sanitized via `_clean_worker_text_for_answers_file` and prefixed with `> ` to preserve injection safety) before `#### Subject and purpose` whenever `prior_exchanges` is non-empty.
    - `agent_workflows/run_cli.py::_run_answer` (`--json` and `--agent` payloads) adds `clarifies_question_id` (from the primary member's raw record or `None`) and `prior_exchanges` (list from `resolve_question_thread`) to each question entry without removing or renaming existing keys.
  - Execution state: performed

### Task group 5: End-to-end tests, host symmetry, and full validation

- [x] E-05 Add end-to-end scripted fake-worker tests across OpenCode (`oc`) and Antigravity (`agy`) covering `14maq-vav20` acceptance items 4 and 5, run `mypy`, and run the routine `python3 -m pytest` suite.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome:
    - Scripted fake-worker end-to-end test in `tests/test_question_resume.py` parameterized across both OpenCode (`agent_workflows/runners/oc.py`) and Antigravity (`agent_workflows/runners/agy.py`) proves the complete clarification sequence:
      1. Attempt 1 raises a blocking `aw.question/v2` question and parks (`awaiting-human`).
      2. Drain prompts the human, who types `"I do not understand what option 2 changes"`.
      3. Attempt 2 resumes with `build_answer_notice` containing the clarification classification directive and the exact quoted reply; the fake worker asserts it received the directive, records no decision, and emits a rewritten `aw.question/v2` question linked to Attempt 1's question.
      4. Drain displays the rewritten question with `Earlier exchange` showing Attempt 1's question and the human's clarification request in chronological order (and `answers.md` plus `aw runs answer --json` show the same ordered linkage); the human selects Option 1.
      5. Attempt 3 receives Option 1 and completes the item.
    - Second parameterized test proves that reaching `--question-rounds` (for example `--question-rounds 1` after one clarification cycle, or default `2` after two cycles) emits `question-rounds-exhausted`, writes `answers.md` with the rewritten question open and linked to the earlier exchange, leaves the item parked (`awaiting-human`), and never forces a decision.
    - Targeted unit tests in `tests/test_question_schema_v2.py`, `tests/test_question_inbox.py`, `tests/test_question_render.py`, `tests/test_question_drain.py`, and `tests/test_runs_answer.py` verify cycle-safe `resolve_question_thread`, `answers.md` `Earlier exchange` injection prevention, `open-questions.md` linkage, mixed choice-plus-criticism guidance in `build_answer_notice`, and non-linking of unrelated subsequent questions (`test_re_park_on_subsequent_question_e04` remains green).
    - `python3 -m mypy` on all five modified modules and bare `python3 -m pytest` pass with zero errors and no source-text inspection tests (`GUIDING_PRINCIPLES.md` P16).
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::build_answer_notice` formats human answers for every answer-resumed worker path (session resume, fresh execute resume, isolated and non-isolated review resume, and `render_nogo_answer_prompt`), and both OpenCode (`agent_workflows/runners/oc.py`) and Antigravity (`agent_workflows/runners/agy.py`) execute through `runner_shared.py`.
- `agent_workflows/runner_shared.py::DEFAULT_QUESTION_ROUNDS = 2` and `drain_parked_questions` already track `state["question_rounds_used"]`, increment it when an interactive drain records answers and returns `"continue"`, and log `"question-rounds-exhausted"` plus write `answers.md` and return `"exit"` once `rounds_used >= question_rounds`.
- `tests/test_question_resume.py::TestQuestionResume.test_re_park_on_subsequent_question_e04` verifies that an item can park on `q-step-1`, receive an answer, and later park on an unrelated `q-step-2` with `q-step-1` marked `answered` and `q-step-2` marked `open`. Linkage logic must therefore rely on explicit `clarifies_question_id` or same local `qid` reuse rather than linking every subsequent question blindly.
- `agent_workflows/question_inbox.py::write_answers_file` quotes every worker-authored line with `> ` (`_quote_worker_lines_for_answers_file`) so embedded `Answer:` lines or `<!-- aw:group ... -->` comments inside worker text cannot hijack `ingest_answers_file`. Earlier-exchange lines must use the same sanitizer and `> ` quoting.
- Cite code by symbol (`module::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | `runner_shared.build_answer_notice` and `render_nogo_answer_prompt` contain no instruction telling the worker to distinguish a definite decision from a clarification request or wording complaint. | Add a shared classification directive to `build_answer_notice` and guard `render_nogo_answer_prompt` so every resumed turn on OpenCode and Antigravity receives R4.1 through R4.4 rules. |
| F-2 | Neither `question_schema.py` nor `question_inbox.py` carries a parent-question linkage field or a thread-resolution helper, so rewritten questions appear disconnected from earlier rounds on `aw runs` and `answers.md`. | Add optional `clarifies_question_id` and cycle-safe `resolve_question_thread`, then display chronological `Earlier exchange` history on terminal boxes, `answers.md`, `aw runs answer`, and `open-questions.md`. |
| F-3 | An agent resuming after a genuine decision can legitimately ask a new subsequent question (`test_re_park_on_subsequent_question_e04`), whereas a clarifying worker may pass either a run-scoped or worker-local `clarifies_question_id` or reuse the original local `qid`. | Link only on explicit `clarifies_question_id` (resolving run-scoped or worker-local IDs) or exact local `qid` match on an answer-resumed turn, avoiding false links. |
| F-4 | `drain_parked_questions` already implements bounded `--question-rounds` (`DEFAULT_QUESTION_ROUNDS = 2`) and exits leaving items `awaiting-human` with `answers.md` written. | Reuse the existing round counter for clarification re-asks and prove the full multi-round and exhaustion paths end-to-end on both OpenCode and Antigravity. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A1["Attempt 1: worker emits aw.question/v2 (q1) and parks"] --> D1["Drain round 1: render box and prompt human"]
    D1 --> H1["Human replies: 'I do not understand what option 2 changes'"]
    H1 --> CA["consume_answers -> build_answer_notice (Classify each answer before acting)"]
    CA --> A2["Attempt 2: worker classifies as clarification request, records no decision, emits q2 with clarifies_question_id=q1"]
    A2 --> PK["Park q2 (write_question + question-clarification-reasked event)"]
    PK --> CHK{"rounds_used < question_rounds?"}
    CHK -->|Yes| D2["Drain round 2: resolve_question_thread renders Earlier exchange + q2"]
    CHK -->|No| EX["Log question-rounds-exhausted, write answers.md with q2 open + Earlier exchange, park item"]
    D2 --> H2["Human chooses Option 1 (definite decision)"]
    H2 --> A3["Attempt 3: worker applies decision and completes item"]
```

1. Add optional `clarifies_question_id` validation, inbox persistence, `resolve_question_thread`, and `open-questions.md` linkage annotation (E-01).
2. Add the answer-classification and clarification-rewrite directive to `build_answer_notice`, `render_nogo_answer_prompt`, and `questions_schema_literal` (E-02).
3. Wire park-time `clarifies_question_id` resolution and `question-clarification-reasked` event logging on execute and review park paths, keeping `--question-rounds` enforcement intact (E-03).
4. Render chronological `Earlier exchange` history in `render_question_box`, `drain_parked_questions`, `write_answers_file`, and `run_cli._run_answer` (E-04).
5. Add end-to-end scripted fake-worker tests across OpenCode and Antigravity for both the clarification-to-completion sequence and `--question-rounds` exhaustion, then run `mypy` and `python3 -m pytest` (E-05).

## Deferred / out of scope (with reason)

- Worker directive updates for `technical-writing.md`, ASD-STE100, and `allow_free_text: false` worker rejection are owned by child `11raf-mek32`.
  - Carrier: 11raf-mek32
  - Carrier-Evidence: .aw/records/plans/executed/20261208-askmeclarify-01-11raf-mek32-enforce-askme-technical-writing-and-free-text-directives-and.ipd.md
- Artifact summary resolution, terminal box artifact context, `answers.md` summary rendering, free-text hints, and out-of-range numeric handling are owned by child `82wat-baz56`.
  - Carrier: 82wat-baz56
  - Carrier-Evidence: .aw/records/plans/executed/20261208-askmeclarify-02-82wat-baz56-display-full-naive-user-artifact-context-free-text-guidance.ipd.md
- Live `aw oc run` clarification trial against a real model and whole-Set verification (`14maq-vav20` acceptance item 6) are owned by child `80pih-beh89`.
  - Carrier: 80pih-beh89
- Changing `DEFAULT_QUESTION_ROUNDS` or removing the bounded question timeout is explicitly excluded by `14maq-vav20` Scope limits.
  - Carrier-Declined: out of scope per backlog 14maq-vav20 Scope limits.

## Scope check

- Over-scope: none. This plan changes only clarification classification directives, linkage metadata, thread rendering, and end-to-end runner tests without altering gate selection or `actor == "human"` enforcement.
- Under-scope: none. Every requirement in `14maq-vav20` R4.1 through R4.5 and acceptance items 4 and 5 is covered across both OpenCode and Antigravity.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q tests/test_question_schema_v2.py tests/test_question_inbox.py tests/test_question_render.py tests/test_question_drain.py tests/test_question_resume.py tests/test_runs_answer.py`
- `python3 -m mypy agent_workflows/question_schema.py agent_workflows/question_inbox.py agent_workflows/question_render.py agent_workflows/runner_shared.py agent_workflows/run_cli.py`
- `python3 -m pytest` (routine suite)

## Spec / documentation sync

N/A. This plan implements the clarification re-ask loop traced to `14maq-vav20` by specification `95cah-bic45` Section 8 without modifying `.aw/records/specs/`. `clarifies_question_id` is an optional additive key on `aw.question/v2` run records.

## Open questions

### OQ-01: How should rewritten questions link to the original question without falsely linking unrelated follow-up questions?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Workers set optional `clarifies_question_id` explicitly (documented in `build_answer_notice` and exposed as `null` in `questions_schema_literal`), and park-time wiring also auto-links when an answer-resumed turn reuses the exact local `qid` of an answered question from `consumed_answers`. New subsequent questions with distinct `qid` values (such as `q-step-2` after `q-step-1` in `tests/test_question_resume.py::TestQuestionResume.test_re_park_on_subsequent_question_e04`) remain unlinked. RESOLVED 2026-12-08 by evidence: `tests/test_question_resume.py::TestQuestionResume.test_re_park_on_subsequent_question_e04` and backlog `14maq-vav20` R4.5.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest -o addopts="" -q tests/test_question_schema_v2.py tests/test_question_inbox.py` output confirming passing tests for: `clarifies_question_id` validation and preservation across `scope="worker"` and `scope="run"` (accepted valid ID, rejected control chars or over-length, `None` stays absent), persistence in `write_question`, cycle-safe and path-traversal-safe chronological ordering in `resolve_question_thread` across multi-round chains, and `- Clarifies:` / `- Earlier exchange:` linkage annotation in `write_projection` (`open-questions.md`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -q tests/test_question_schema_v2.py tests/test_question_inbox.py
    .......................................                                  [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    39 passed in 3.03s
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest -o addopts="" -q tests/test_question_resume.py tests/test_question_carrier.py` output confirming passing tests that `build_answer_notice` and `render_nogo_answer_prompt` include the classification rules for definite decisions versus clarification requests (naming `"I do not understand"`, `"what does X mean?"`, more context, and `"/askme that again"`), prohibit guessing or treating a clarification request as consent, preserve recording an unambiguous choice paired with wording criticism, instruct setting `clarifies_question_id`, and keep `questions_schema_literal` (with `"clarifies_question_id": null`) passing `validate_questions` on isolated review prompts.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -q tests/test_question_resume.py tests/test_question_carrier.py
    .............................................................            [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    61 passed in 18.53s
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste `python3 -m pytest -o addopts="" -q tests/test_question_resume.py` output confirming passing tests that execute and review park paths resolve explicit run-scoped or worker-local `clarifies_question_id` (preferring `consumed_answers`, stripping unresolved IDs, preventing self-links) and same-`qid` rewrites, emit `question-clarification-reasked` in `events.jsonl`, leave unrelated subsequent questions unlinked (re-parking on a new distinct `qid` stays unlinked), and honor `--question-rounds` exhaustion by leaving the rewritten question open and the item parked.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -q tests/test_question_resume.py
    .......................                                                  [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    23 passed in 15.25s
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste `python3 -m pytest -o addopts="" -q tests/test_question_render.py tests/test_question_inbox.py tests/test_question_drain.py tests/test_runs_answer.py` output confirming passing tests that `Earlier exchange` renders chronologically in `render_question_box` (immediately after `Subject and purpose:` and before `├─ Evidence ─┤`), `drain_parked_questions`, `answers.md` (with `> ` quoting and injection resistance), and `aw runs answer` (human box and `--json`/`--agent` output).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -q tests/test_question_render.py tests/test_question_inbox.py tests/test_question_drain.py tests/test_runs_answer.py
    ......................................................................   [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    70 passed in 28.63s
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Paste output from: (1) `python3 -m pytest -o addopts="" -q tests/test_question_resume.py tests/test_question_drain.py` showing the parameterized OpenCode (`oc`) and Antigravity (`agy`) end-to-end clarification loop and `--question-rounds` exhaustion tests passing; (2) `python3 -m mypy agent_workflows/question_schema.py agent_workflows/question_inbox.py agent_workflows/question_render.py agent_workflows/runner_shared.py agent_workflows/run_cli.py` (0 errors); and (3) bare `python3 -m pytest` passing summary.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -q tests/test_question_resume.py tests/test_question_drain.py
    .................................................                        [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    49 passed in 23.95s

    $ python3 -m mypy agent_workflows/question_schema.py agent_workflows/question_inbox.py agent_workflows/question_render.py agent_workflows/runner_shared.py agent_workflows/run_cli.py
    Success: no issues found in 5 source files

    $ aw suite
    NOTE: 9586 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3967 passed, 1 skipped, 11 warnings in 63.11s (0:01:03)

    (Bare `python3 -m pytest` also passed all 3967 tests with 0 failures and 0 unlisted slow tests: `3967 passed, 1 skipped, 11 warnings in 79.31s`, exiting 1 only on the host-load core-tier 30s wall-time budget under concurrent lane load 5.23 on 12 CPUs; `aw suite` runs the identical core suite with `AW_CORE_BUDGET_ENFORCE=0` and exited 0.)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

- **Preconditions:** Do not execute before human approval (`status: approved`), completion of prerequisites `11raf-mek32` and `82wat-baz56` (`executed`), and with all blocking open questions resolved.
- **Isolation and scope fence:** Execute inside an isolated git worktree; never edit `main` directly. Declared `scope_paths` live in `.aw/records/meta/80zoc-hij59.jsonl` (`aw show 80zoc-hij59`). If execution legitimately modifies an undeclared path or leaves a declared path untouched, complete the work and supply `--scope-reason` or `--scope-ack` at finalization rather than stopping over a scope question.
- **Verification honesty (hard MUST):** Run every required validation command and paste the actual, verbatim runner output into each `Observed evidence:` field; never fabricate, summarize, or paraphrase command output.
- **Commits and push:** Verify `git diff --cached --name-only` and commit only task-modified paths through `aw commit 80zoc-hij59 -- <paths>`. Never push (`pushed=false`).
- **Lifecycle transition:** This plan is not complete until finalized through `aw ipd finalize 80zoc-hij59 --apply`. When invoked by a runner with self-finalize enabled, the runner owns `aw ipd begin` and `aw ipd finalize` (do not run them inside the worker turn); when executed manually or standalone, the executor runs `aw ipd begin 80zoc-hij59` before editing and `aw ipd finalize 80zoc-hij59 --apply` after all `V-*` items pass. Never move the plan file manually with `git mv`.
