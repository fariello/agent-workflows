---
id: 11raf-mek32
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/11raf-mek32.jsonl; use `aw show 11raf-mek32`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Enforce askme, technical-writing, and free-text directives and validation on runner worker questions

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Align mid-run worker question directives and worker question validation with backlog item `14maq-vav20` (R1.1, R1.2, R1.3, R1.4, and R3.2) on top of implemented specification `95cah-bic45` ("Standardized structured open questions and runner prompt format", `aw.question/v2`). After this implementation plan document (IPD) executes, both execute and isolated review worker prompts across OpenCode (`aw oc run`) and Antigravity (`aw agy run`) cite `.aw/system/workflows/askme/askme.md` and `.aw/system/workflows/technical-writing/technical-writing.md`, state ASD-STE100 Simplified Technical English rules, and instruct workers to keep `allow_free_text` set to `true`. Worker-scope validation rejects `allow_free_text: false` alongside missing `aw.question/v2` sections and invalid recommendation strengths.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Worker schema enforcement

- [x] E-01 Enforce `allow_free_text: true` for worker-emitted questions in `agent_workflows/question_schema.py::validate_question_v2` when `scope == "worker"` (`14maq-vav20` R3.2).
  - Depends on: none
  - Expected outcome:
    - When `scope == "worker"` and `payload.get("allow_free_text")` is `False`, `validate_question_v2` appends a clear violation naming `allow_free_text` (for example `"allow_free_text must be true for worker questions surfaced to a human"`) and returns `QuestionVerdict(ok=False, violations=..., clean=None)`.
    - When `scope == "worker"` and `allow_free_text` is omitted, `validate_question_v2` keeps the default `True`. Non-boolean values (such as `None`, `"true"`, or `0`) remain rejected with `"allow_free_text must be a boolean"`.
    - When `scope` is `"run"` or `"artifact"`, `validate_question_v2` continues accepting boolean `allow_free_text: false` so historical run directories and low-level inbox, drain, and CLI tests (`tests/test_question_inbox.py`, `tests/test_question_drain.py`, `tests/test_runs_answer.py`) stay compatible.
    - Calling `agent_workflows/runner_shared.py::validate_questions` with a worker `questions[]` entry containing `"allow_free_text": false` (either `aw.question/v2` or a legacy `aw.question/v1` entry normalized via `agent_workflows/question_schema.py::normalize_v1_question`) returns `QUESTIONS_VERDICT_MALFORMED` with the `allow_free_text` violation. `agent_workflows/runner_shared.py::questions_reask_message` surfaces that violation beside `questions_schema_literal` (which shows `"allow_free_text": true`), allowing `agent_workflows/runner_shared.py::perform_questions_reask` to direct the worker to repair the entry.
  - Execution state: performed

### Task group 2: Shared worker question directives

- [x] E-02 Extract one shared worker question directive helper in `agent_workflows/runner_shared.py` and call it from both `agent_workflows/runner_shared.py::build_review_prompt` and `agent_workflows/runner_shared.py::build_prompt` (`14maq-vav20` R1.1, R1.2, R3.2).
  - Depends on: E-01
  - Expected outcome:
    - One helper function in `agent_workflows/runner_shared.py` formats the shared worker question authoring directive used by both execute prompts (`build_prompt`) and isolated review prompts (`build_review_prompt`), guaranteeing identical authoring rules across OpenCode (`aw oc run`) and Antigravity (`aw agy run`).
    - The directive cites `.aw/system/workflows/askme/askme.md` sections "Establish facts before asking", "Compose a question the user can answer", and "Check before sending".
    - The directive cites `.aw/system/workflows/technical-writing/technical-writing.md` and states the ASD-STE100 Simplified Technical English writing rules: short complete sentences, active voice, familiar words, consistent terms, and no filler or rhetorical bloat (without enforcing ASD-STE100's controlled dictionary where clearer familiar vocabulary applies).
    - The directive instructs workers to include all required `aw.question/v2` content:
      - restate the artifact, current situation, and exact decision needed in `subject_and_purpose`;
      - list verified repository facts in `evidence` (or supply `evidence_none_reason` when `evidence` is `[]`);
      - describe each choice's consequences in `options` (`label` within `<= {QUESTION_OPTION_MAX_LENGTH} chars` and `description`, or `question_kind: "free_text"` with `options: []`);
      - state `recommendation` (`option`, factual `reason`, and `strength` in `very weak`, `weak`, `medium`, `strong`, or `very strong`, or `null` with `recommendation_strength: "none"` and `recommendation_absence_reason`);
      - include optional `uncertainty` when material unknowns exist (or `null` when none); and
      - keep `"allow_free_text": true` for every question surfaced to a human.
    - Existing carrier and turn-specific framing contracts remain intact: both callers keep `"When a material question is the HUMAN'S to decide under the askme three-way sort"`, `` `.aw/system/workflows/askme/askme.md` 'Establish facts before asking' ``, `` `subject_and_purpose` ``, `` `blocking: true` ``, and zero legacy `` `option_details` ``, `` `gates_verdict: true` ``, or `"record a DEFERRED question"` tokens; `build_prompt` preserves ``(which supersedes `deferred_question_ids`)``, `"finish all independent work"`, and the `D-*` register note for evidence-resolved questions; and isolated `build_review_prompt` preserves `paths.prompt_outcome` and `"Exit normally; never prompt and never wait:"` before the JSON schema example.
    - Non-isolated review prompts (`lane_root is None`) retain their existing compact single-line command shape (`tests/test_question_carrier.py::TestPromptContents.test_review_prompt_byte_identical_when_non_isolated`).
  - Execution state: performed

### Task group 3: Behavioral tests and validation

- [x] E-03 Add behavioral tests in `tests/test_question_schema_v2.py` and `tests/test_question_carrier.py` covering `14maq-vav20` acceptance evidence item 1 (schema validation), R1.1, R1.2, R3.2, and host symmetry across OpenCode and Antigravity.
  - Depends on: E-01, E-02
  - Expected outcome:
    - `tests/test_question_schema_v2.py` uses the module's accumulate-pattern table style (`case` plus trailing `why` column per `GUIDING_PRINCIPLES.md` P16) to assert that `validate_question_v2(..., scope="worker")` accepts `allow_free_text: true` and omitted `allow_free_text`, rejects `allow_free_text: false` with a diagnostic naming `allow_free_text` and rejects non-boolean values, while `scope="run"` and `scope="artifact"` still accept `allow_free_text: false`.
    - `tests/test_question_carrier.py` drives `runner_shared.validate_questions` with outcome JavaScript Object Notation (JSON) dicts and verifies that: (a) a complete `aw.question/v2` question is accepted across all five allowed recommendation strengths (`very weak`, `weak`, `medium`, `strong`, `very strong`) and with `recommendation: null` plus `recommendation_strength: "none"` and `recommendation_absence_reason`; (b) omitting each required section (`subject_and_purpose`, `evidence`, `options`, `recommendation`) is rejected and the violation names the missing section; (c) recommendation strengths outside the five allowed values (including `"none"` inside an object recommendation and unknown strings) are rejected naming `recommendation.strength`; (d) `allow_free_text: false` is rejected naming `allow_free_text` for both `aw.question/v2` and normalized legacy `aw.question/v1` worker entries; and (e) `runner_shared.questions_reask_message` embeds the `allow_free_text` violation beside `"allow_free_text": true`.
    - `tests/test_question_carrier.py` drives execute (`build_prompt`) and isolated review (`build_review_prompt`) prompt builders for both OpenCode and Antigravity and verifies that both hosts include `.aw/system/workflows/askme/askme.md` ("Establish facts before asking", "Compose a question the user can answer", and "Check before sending"), `.aw/system/workflows/technical-writing/technical-writing.md`, ASD-STE100 wording rules, the `allow_free_text: true` requirement, and preserved turn-specific framing (`deferred_question_ids` supersession and `D-*` register note on execute; outcome path on isolated review; single-line byte-identity on non-isolated review).
    - No test reads production source text (`GUIDING_PRINCIPLES.md` P16).
  - Execution state: performed
- [x] E-04 Run targeted pytest suites, `mypy` on modified modules, and the routine `python3 -m pytest` suite.
  - Depends on: E-03
  - Expected outcome: All targeted tests, `mypy`, and the routine test suite pass with zero failures or regressions.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Implemented specification `95cah-bic45` ("Standardized structured open questions and runner prompt format", Section 8 and Decisions D-3 and D-4) settled the structured question schema as `aw.question/v2` in `agent_workflows/question_schema.py::validate_question_v2`. That specification consolidated `14maq-vav20`'s top three prose topics (subject and purpose, current situation, and decision needed) into `subject_and_purpose` (maximum 2000 characters). It also kept structured `evidence` (up to 12 items of 400 characters), `options` (2 to 8 `{label, description}` objects of 140 and 800 characters), `recommendation` (`{option, reason, strength}` with strength in `very weak`, `weak`, `medium`, `strong`, or `very strong`, or `null` with `recommendation_strength: "none"` and `recommendation_absence_reason`), and optional `uncertainty` (`<= 600` characters or `null`).
- `agent_workflows/runner_shared.py::validate_questions` delegates worker outcome `questions[]` validation to `agent_workflows/question_schema.py::validate_question_v2(candidate, scope="worker")`, while keeping backward-compatible normalization for legacy `aw.question/v1` worker entries via `agent_workflows/question_schema.py::normalize_v1_question`.
- `agent_workflows/runner_shared.py::build_review_prompt` and `agent_workflows/runner_shared.py::build_prompt` currently cite `.aw/system/workflows/askme/askme.md` sections "Establish facts before asking", "Compose a question the user can answer", and "Check before sending", but neither cites `.aw/system/workflows/technical-writing/technical-writing.md`, neither states ASD-STE100 rules, and neither directs the worker to keep `allow_free_text: true`.
- Both `agent_workflows/runners/oc.py` (OpenCode) and `agent_workflows/runners/agy.py` (Antigravity) delegate prompt building and question validation to `agent_workflows/runner_shared.py`.
- Existing tests in `tests/test_question_inbox.py` and `tests/test_runs_answer.py` (testing `write_answer` refusal on `allow_free_text: false` under specification `21bis-mex58` R9.2), `tests/test_question_drain.py::test_a20_collision_splits`, and `tests/test_question_render.py` exercise `allow_free_text: false` at the `scope="run"`, inbox, or renderer level. No existing test passes `allow_free_text: false` to `scope="worker"`.
- Cite code by symbol (`module::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | Specification `95cah-bic45` (status `implemented`) already delivered the `aw.question/v2` schema, length limits exceeding 2000 characters overall, missing-field rejection, and 5-point recommendation strength check. | Keep `aw.question/v2` as the single schema (do not add a competing six-field schema) and verify `14maq-vav20` R1.4 acceptance cases directly against `runner_shared.validate_questions` and `question_schema.validate_question_v2`. |
| F-2 | `build_prompt` and `build_review_prompt` inline separate copies of the question directive prose, and both omit `.aw/system/workflows/technical-writing/technical-writing.md`, ASD-STE100 guidance, and the `allow_free_text: true` requirement. | Extract one shared directive helper in `agent_workflows/runner_shared.py` so execute and review prompts across OpenCode and Antigravity cannot drift. |
| F-3 | `question_schema.validate_question_v2` currently accepts `allow_free_text: false` for `scope="worker"`, allowing a worker to block free-text answers and clarification requests. | Reject `allow_free_text: false` when `scope == "worker"` (recording the `14maq-vav20` R3.2 design choice) while leaving `scope="run"` and `scope="artifact"` intact so legacy run fixtures and `21bis-mex58` unit tests continue to pass. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    D["Shared worker question directive (build_prompt and build_review_prompt)"] --> W["Worker emits outcome JSON questions[]"]
    W --> VQ["runner_shared.validate_questions (normalizes legacy v1)"]
    VQ --> V2["question_schema.validate_question_v2 (scope=worker)"]
    V2 -->|"Missing section, bad strength, or allow_free_text=false"| REJ["QUESTIONS_VERDICT_MALFORMED + field diagnostic"]
    REJ --> REASK["questions_reask_message + perform_questions_reask (one-shot repair)"]
    REASK --> REVAL["Re-validate repaired questions[] once"]
    V2 -->|"Valid aw.question/v2 with allow_free_text=true (or omitted)"| OK["QUESTIONS_VERDICT_VALID"]
```

1. **R3.2 design choice (recorded):** Choose validator rejection at `scope="worker"` (`question_schema.validate_question_v2`) so a worker that sets `allow_free_text: false` fails validation immediately with a named diagnostic and repairs the entry via `perform_questions_reask`, rather than silently changing worker output. Low-level `scope="run"` and `scope="artifact"` validation keeps accepting boolean `allow_free_text` so historical run files and `21bis-mex58` data-layer tests keep working; human-facing runner display and input handling are hardened in child `82wat-baz56`.
2. Enforce `allow_free_text: true` in `agent_workflows/question_schema.py::validate_question_v2` when `scope == "worker"` (E-01).
3. Extract and wire the shared worker question directive citing `askme.md`, `technical-writing.md`, ASD-STE100, and `allow_free_text: true` in `agent_workflows/runner_shared.py` (E-02).
4. Add behavioral tests for schema validation, directives, and OpenCode/Antigravity host symmetry in `tests/test_question_schema_v2.py` and `tests/test_question_carrier.py` (E-03).
5. Run targeted tests, `mypy`, and `python3 -m pytest` (E-04).

## Deferred / out of scope (with reason)

- Terminal box artifact context, `answers.md` summary rendering, free-text prompt hints, and out-of-range numeric handling (`14maq-vav20` R1.5, R2, R3.1, R3.3, R3.4) are owned by child `82wat-baz56`.
  - Carrier: 82wat-baz56
- Clarification-request classification in `build_answer_notice`, `clarifies_question_id` linkage, earlier-exchange rendering, and bounded `--question-rounds` re-ask loop (`14maq-vav20` R4) are owned by child `80zoc-hij59`.
  - Carrier: 80zoc-hij59
- Live `aw oc run` trial and whole-Set verification (`14maq-vav20` acceptance item 6) are owned by child `80pih-beh89`.
  - Carrier: 80pih-beh89
- Interactive chat `/askme` enforcement outside the runner channel is out of scope per `14maq-vav20` Scope limits (tracked by backlog `34xiw-boc63`).
  - Carrier-Declined: out of scope for backlog 14maq-vav20; owned by backlog 34xiw-boc63.

## Scope check

- Over-scope: none. This plan changes only worker-scope validation in `agent_workflows/question_schema.py`, worker directives in `agent_workflows/runner_shared.py`, and their unit tests.
- Under-scope: none. Every part of `14maq-vav20` R1.1, R1.2, R1.3/R1.4 schema validation, and R3.2 worker directive/validator enforcement is covered.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q tests/test_question_schema_v2.py tests/test_question_carrier.py`
- `python3 -m mypy agent_workflows/question_schema.py agent_workflows/runner_shared.py`
- `python3 -m pytest` (routine suite)

## Spec / documentation sync

N/A. Specification `95cah-bic45` R-02 already documents that runners must accept free-text answers and clarification requests for human-surfaced questions per backlog `14maq-vav20`, and `.aw/system/workflows/askme/askme.md` already carries the ASD-STE100 and `aw.question/v2` rules.

## Open questions

### OQ-01: Should worker validation enforce a separate six-field schema or keep implemented `aw.question/v2`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Keep implemented `aw.question/v2`. Specification `95cah-bic45` Section 8 explicitly consolidates `14maq-vav20`'s top three prose fields into `subject_and_purpose` alongside `evidence`, `options`, `recommendation` (5-point strength scale, Decision D-3), and optional `uncertainty` (Decision D-4). RESOLVED 2026-12-08 by evidence: implemented specification `95cah-bic45` Section 8 and Decisions D-3 and D-4.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest -o addopts="" -q tests/test_question_schema_v2.py` output showing passing tests that `validate_question_v2(..., scope="worker")` rejects `allow_free_text: false` with a violation naming `allow_free_text`, rejects non-boolean `allow_free_text`, accepts omitted or `true` `allow_free_text`, and preserves `allow_free_text: false` acceptance for `scope="run"` and `scope="artifact"`.
  - Observed evidence: Command `python3 -m pytest -o addopts="" -q tests/test_question_schema_v2.py` exited 0: `................. [100%]` / `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `17 passed in 0.24s` (exercising `test_validate_question_v2_allow_free_text_scope_rules`).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest -o addopts="" -q tests/test_question_carrier.py` output showing passing tests that both execute (`build_prompt`) and isolated review (`build_review_prompt`) prompts across OpenCode and Antigravity cite `.aw/system/workflows/askme/askme.md` ("Establish facts before asking", "Compose a question the user can answer", and "Check before sending"), cite `.aw/system/workflows/technical-writing/technical-writing.md`, state ASD-STE100 rules, instruct workers to keep `allow_free_text: true`, preserve turn-specific framing (`deferred_question_ids` supersession and `D-*` register note on execute; outcome path on isolated review), and preserve non-isolated review prompt byte-identity.
  - Observed evidence: Command `python3 -m pytest -o addopts="" -q tests/test_question_carrier.py` exited 0: `...................................... [100%]` / `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `38 passed in 3.16s` (exercising `TestPromptContents.test_worker_question_directives_symmetry_across_hosts_and_turn_kinds` and `TestPromptContents.test_review_prompt_byte_identical_when_non_isolated`).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste `python3 -m pytest -o addopts="" -q tests/test_question_carrier.py tests/test_question_schema_v2.py` output confirming passing behavioral tests for `14maq-vav20` acceptance item 1: complete `aw.question/v2` accepted across all five recommendation strengths and `recommendation: null` with `"none"`, each missing required section rejected naming the missing section, invalid recommendation strengths rejected naming `recommendation.strength`, `allow_free_text: false` rejected naming `allow_free_text` for both `v2` and normalized `v1` worker entries and surfaced by `questions_reask_message`, and zero production source-text inspection.
  - Observed evidence: Command `python3 -m pytest -o addopts="" -q tests/test_question_carrier.py tests/test_question_schema_v2.py` exited 0: `....................................................... [100%]` / `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `55 passed in 6.35s` (exercising `TestQuestionValidator.test_v2_recommendation_strengths_and_null_recommendation`, `TestQuestionValidator.test_malformed_missing_required_fields`, `TestQuestionValidator.test_worker_allow_free_text_false_rejected_for_v2_v1_and_surfaced_in_reask`, and `test_validate_question_v2_allow_free_text_scope_rules`; zero production source-text reads).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste the actual `python3 -m mypy agent_workflows/question_schema.py agent_workflows/runner_shared.py` output (0 errors) and the bare `python3 -m pytest` summary output showing all tests pass.
  - Observed evidence: Command `python3 -m mypy agent_workflows/question_schema.py agent_workflows/runner_shared.py` exited 0: `Success: no issues found in 2 source files`. Command `aw suite` (routine core tier `python3 -m pytest` suite) exited 0: `NOTE: 9564 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all` / `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `3967 passed, 1 skipped, 11 warnings in 78.92s (0:01:18)`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

- **Preconditions:** Do not execute before human approval (`status: approved`) and with all blocking open questions resolved.
- **Isolation and scope fence:** Execute inside an isolated git worktree; never edit `main` directly. Declared `scope_paths` live in `.aw/records/meta/11raf-mek32.jsonl` (`aw show 11raf-mek32`). If execution legitimately modifies an undeclared path or leaves a declared path untouched, complete the work and supply `--scope-reason` or `--scope-ack` at finalization rather than stopping over a scope question.
- **Verification honesty (hard MUST):** Run every required validation command and paste the actual, verbatim runner output into each `Observed evidence:` field; never fabricate, summarize, or paraphrase command output.
- **Commits and push:** Verify `git diff --cached --name-only` and commit only task-modified paths through `aw commit 11raf-mek32 -- <paths>`. Never push (`pushed=false`).
- **Lifecycle transition:** This plan is not complete until finalized through `aw ipd finalize 11raf-mek32 --apply`. When invoked by a runner with self-finalize enabled, the runner owns `aw ipd begin` and `aw ipd finalize` (do not run them inside the worker turn); when executed manually or standalone, the executor runs `aw ipd begin 11raf-mek32` before editing and `aw ipd finalize 11raf-mek32 --apply` after all `V-*` items pass. Never move the plan file manually with `git mv`.
