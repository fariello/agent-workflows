---
id: 82wat-baz56
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/82wat-baz56.jsonl; use `aw show 82wat-baz56`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Display full naive-user artifact context, free-text guidance, and out-of-range numeric handling on runner prompts

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Make every runner question surface self-contained for a human who has not opened the repository, and prevent numeric or free-text answers from being silently dropped (`14maq-vav20` R1.5, R2.1 through R2.4, R3.1, R3.3, and R3.4). After this implementation plan document (IPD) executes, terminal question boxes, pre-box summaries, `aw runs answer`, and `<run_dir>/answers.md` display each affected artifact's title, plain-language type (`plan`, `spec`, or `backlog item`), repository-relative path, and one-sentence plain-language summary. Every surface states that an option number or a free-text answer (a decision, a question, or a request for more context) is accepted. Free-text answers pass verbatim into `build_answer_notice` after control-character cleaning and length bounding, and out-of-range numeric input re-prompts with the valid range at interactive TTY prompts (or is stored as free text in offline `answers.md`) rather than being silently dropped.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Artifact summary resolution and `answers.md` context

- [x] E-01 Extend `agent_workflows/question_inbox.py::ArtifactContext` and `resolve_group_artifact_context` to resolve a one-sentence plain-language summary and plain-language artifact type label for every affected artifact, and render both in `agent_workflows/question_inbox.py::write_answers_file` (`14maq-vav20` R2.1 through R2.4, R3.1).
  - Depends on: none
  - Expected outcome:
    - `ArtifactContext` adds `summary: str = ""` (keeping backward compatibility for 5-argument callers).
    - `resolve_group_artifact_context` populates `summary` in priority order: (1) `raw_map` or queue entry `short_description` / `summary`; (2) `artifact_meta.read(artifact_id, project_context=ctx).short_description` when a metadata log exists; (3) fallback helper `_extract_artifact_summary(disk_path)` reading `- Short-Description:` or the first plain-language sentence under `## Summary`, `## Goal`, or `## Scope` in the artifact Markdown file (skipping YAML front matter, HTML comments such as `<!-- aw-managed: ... -->`, and `> ` blockquote standard notes, sanitized onto one line, capped cleanly at 240 characters).
    - Add a case-insensitive plain-language artifact type formatter (`format_artifact_type_label`) mapping `"ipd"` to `"plan"`, `"spec"` to `"spec"`, `"backlog"` to `"backlog item"`, `"research"` to `"research"`, and `"release"` to `"release"`, passing other non-empty type strings through unchanged.
    - `write_answers_file` renders each affected artifact under `- Artifacts affected:` with `Set`, `ID`, `Title`, plain-language `Type` (`plan`, `spec`, or `backlog item`), repository-relative `Path`, and `Summary` (appended when non-empty). It preserves the secondary `<!-- aw:group <group_id> -->` routing marker and `### Question <N> of <M>: ...` heading, uses no bare `[g-` fingerprint or bare `id6` as the primary label, and updates `## How to answer` to state that an option number or a free-text answer (a decision, a question, or a request for more context) is accepted.
  - Execution state: performed

### Task group 2: Terminal box artifact context and free-text hint

- [x] E-02 Add optional `artifact_contexts` rendering to `agent_workflows/question_render.py::render_question_box`, update `render_answer_hint` wording for `14maq-vav20` R3.1, and wire `artifact_contexts` through all runner display surfaces (`agent_workflows/runner_shared.py`, `agent_workflows/question_inbox.py`, and `agent_workflows/run_cli.py`) (`14maq-vav20` R1.5, R2.1 through R2.4, R3.1).
  - Depends on: E-01
  - Expected outcome:
    - `render_question_box` accepts optional `artifact_contexts: Optional[Sequence[Any]] = None`. When omitted (`None` or empty), output matches existing `tests/test_question_render.py` expectations unchanged (preserving existing `affects` behavior). When non-empty, `artifact_contexts` supersedes `affects` (never printing duplicate `Affects` sections) and renders at the top of the body (above `Subject and purpose:`): for one artifact, `Artifact: <title> (<plain type>)`, `  Path: <rel_path>`, and `  Summary: <summary>` (omitting empty fields); and for multiple artifacts, `Affects <K> items:` (matching specification `95cah-bic45` R-05 and `tests/test_question_preflight.py`) followed by one indented bullet per affected artifact with title, plain-language type, set/ID, relative path, and summary. All interpolated metadata is ANSI-stripped, control-character sanitized, and wrapped with `term.visible_width`.
    - `render_answer_hint` updates its free-text-allowed messages to: `"Enter an option number, or type a free-text answer (a decision, a question, or a request for more context)."` when `has_options=True`, and `"Type a free-text answer (a decision, a question, or a request for more context)."` when `has_options=False`, keeping the exact `" This prompt times out after <N>s."` suffix when `timeout > 0` and preserving `"Enter an option number."` when `allow_free_text=False`.
    - `runner_shared.py::prompt_for_free_text` adds optional `artifact_contexts: Sequence[Any] | None = None` (falling back to `resolve_group_artifact_context(question)` when passed a `QuestionGroup` with `artifact_contexts=None`), and `question_inbox.py::format_question_group_for_terminal` adds optional keyword-only `state` and `repo` (default `None`, keeping 1-argument callers backward-compatible).
    - `runner_shared.py::drain_parked_questions`, `runner_shared.py` preflight sweep (passing `artifact_contexts` resolved with `preflight_state` and `repo` into `prompt_for_free_text`), `question_inbox.py::format_question_group_for_terminal`, and `run_cli.py::_run_answer` (both non-interactive list and interactive prompt) resolve `artifact_contexts` via `resolve_group_artifact_context` and pass it to `render_question_box`.
    - The pre-box drain and preflight summary lines in `runner_shared.py` replace bare `(<primary_art> <primary_qid>)` labels with `<title> (<plain type>, <primary_art>)` when a title is available, so no primary label is a bare `id6` or `[g-` fingerprint.
  - Execution state: performed

### Task group 3: Out-of-range numeric handling and free-text round trip

- [x] E-03 Prevent silent drops on out-of-range numeric input and guarantee exact free-text round trip in `agent_workflows/runner_shared.py::drain_parked_questions`, `agent_workflows/run_cli.py::_run_answer`, and `agent_workflows/question_inbox.py::ingest_answers_file` (`14maq-vav20` R3.3, R3.4).
  - Depends on: E-02
  - Expected outcome:
    - In `runner_shared.py::drain_parked_questions`, wrap choice/answer collection for each group in a bounded re-prompt loop (for example capped at 5 invalid attempts) that honors remaining `q_timeout` deadline, out-of-band `poll_callback`, Enter-to-skip/EOF (`ans_text is None` or blank breaks immediately without re-prompting), and Ctrl-C. On attempt 0, pass `prompt_str` and `q_timeout` directly with a single `wait_started = time.monotonic()` call (computing `deadline = wait_started + q_timeout` and querying `time.monotonic()` for remaining timeout only on re-prompt attempts `attempt > 0`, prompting with `"Answer: "` instead of reprinting the full box) so existing monotonic-clock timeout tests keep passing unchanged.
    - Enforce strict 1-based option selection (`1 <= val_int <= len(options)`) in both `runner_shared.py::drain_parked_questions` and `agent_workflows/run_cli.py::_run_answer`, removing the legacy `"0"` -> Option 1 alias so `0`, negative integers, and integers `> len(options)` all count as out-of-range. When `options` is non-empty and the human enters an out-of-range integer, print a clear message naming the valid range (`1..{len(options)}`) and reminding the human that non-numeric free text (a decision, a question, or a request for more context) is accepted, then re-prompt instead of silently dropping or recording a stray out-of-range integer. When a legacy group has `allow_free_text == False` and the human enters non-numeric text, print the valid range (`1..{len(options)}`) and re-prompt instead of silently dropping.
    - Before writing a free-text answer in `drain_parked_questions` or `run_cli._run_answer`, clean disallowed control characters (`question_schema.strip_disallowed_control_chars`) and cap at 4000 characters (`question_inbox.MAX_ANSWER_LENGTH`) so the exact typed text is stored and delivered verbatim by `build_answer_notice`; if cleaning yields an empty string, re-prompt rather than passing an empty string to `write_group_answer`.
    - In `question_inbox.py::ingest_answers_file`, load `groups_by_id = {g.group_id: g for g in group_open_questions(run_dir, state)}` once before iterating `<!-- aw:group ... -->` sections. When an `Answer:` line for a choice group is a valid 1-based integer (`1..len(group.options)`), record it as `choice = val_int - 1` with the corresponding option label; when it is an out-of-range integer or any free-text string, strip disallowed control characters, cap at `MAX_ANSWER_LENGTH` (4000 characters), skip if empty after cleaning, and store it as free text (`choice=None`) so offline answers are never silently dropped and reach `build_answer_notice` verbatim.
  - Execution state: performed

### Task group 4: Behavioral tests and validation

- [x] E-04 Add and update behavioral tests across `tests/test_question_render.py`, `tests/test_question_inbox.py`, `tests/test_question_drain.py`, `tests/test_question_preflight.py`, and `tests/test_runs_answer.py` covering `14maq-vav20` acceptance items 2 and 3 and OpenCode/Antigravity host symmetry.
  - Depends on: E-03
  - Expected outcome:
    - Existing hint-string and `Type:` assertions in `tests/test_question_render.py`, `tests/test_question_inbox.py`, `tests/test_question_drain.py`, `tests/test_question_preflight.py`, and `tests/test_runs_answer.py` are updated to the new `render_answer_hint` text and plain-language `Type: plan` label (keeping `Affects <K> items:` assertions passing).
    - New behavioral tests in `tests/test_question_drain.py` and `tests/test_question_inbox.py` (using accumulate-pattern tables with `case` and trailing `why` column for multi-case checks per `GUIDING_PRINCIPLES.md` P16) verify acceptance item 2 on both terminal output and `answers.md`: (a) all structured sections appear under labeled headings; (b) single-artifact and multi-artifact questions show each affected artifact's title, plain-language type (`plan`, `spec`, or `backlog item`), repository-relative path, and one-sentence summary (including Markdown fallback skipping front matter, HTML comments, and `> ` notes); (c) no line starts with a bare `[g-` fingerprint label and no primary label is a bare `id6`; and (d) the free-text / question / more-context statement is present.
    - New behavioral tests verify acceptance item 3: (a) typing a free-text answer at a simulated TTY drain prompt stores the exact text (with disallowed control chars cleaned) and passes it verbatim into `runner_shared.build_answer_notice`; (b) filling a free-text answer into `answers.md`, ingesting it via `ingest_answers_file`, and consuming it via `consume_answers` passes the exact text verbatim into `build_answer_notice`; (c) entering an out-of-range integer (`0` or `99`) at the TTY drain prompt and `aw runs answer` triggers a re-prompt naming `1..N` (never silently dropped) and accepts the follow-up answer, while entering `99` in `answers.md` stores `"99"` as free text and entering a valid 1-based integer (`2`) resolves to `choice=1`; and (d) both OpenCode and Antigravity host labels produce identical question box, artifact context, and free-text hint rendering on drain prompts and `answers.md` (differing only in the host `resume_command`).
    - No test reads production source text (`GUIDING_PRINCIPLES.md` P16).
  - Execution state: performed
- [x] E-05 Run targeted pytest suites, `mypy` on modified modules, and the routine `python3 -m pytest` suite.
  - Depends on: E-04
  - Expected outcome: All targeted tests, `mypy`, and the routine test suite pass with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/question_inbox.py::ArtifactContext` currently holds five fields (`set_id`, `artifact_id`, `title`, `artifact_type`, `rel_path`) and omits `summary`, even though `agent_workflows/artifact_meta.py::State.short_description` already stores a one-sentence description on tracked artifacts and `tests/test_question_inbox.py::test_answers_file_v2_round_trip_and_artifact_context` already populates `short_description` in its fixture.
- `agent_workflows/question_render.py::render_question_box` currently renders `Affects K items:` only for multi-member groups (`len(members) > 1`) without path, type, or summary, and omits artifact title, type, path, and summary entirely for single-artifact questions.
- `agent_workflows/runner_shared.py::drain_parked_questions` currently drops out-of-range integers and free-text answers silently when `g.allow_free_text` is `False`, and stores out-of-range integers silently when `g.allow_free_text` is `True`.
- Backlog `41den-soc33` (status `done`) and specification `95cah-bic45` (status `implemented`, plan Set `runneroq`, child `41yev-hew25`) already delivered the rounded Unicode/ASCII box borders, `NO_COLOR`/TTY styling, timeout notice, and `answers.md` `> ` worker-text quoting. This plan extends that shared renderer and inbox layer once rather than duplicating it (`14maq-vav20` Scope limits).
- Five test modules currently assert exact `render_answer_hint` strings (`tests/test_question_render.py`, `tests/test_question_inbox.py`, `tests/test_question_drain.py`, `tests/test_question_preflight.py`, `tests/test_runs_answer.py`), and `tests/test_question_inbox.py` checks `Type: ipd` in `answers.md`; all are covered by declared `scope_paths`.
- Cite code by symbol (`module::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | `ArtifactContext` and `resolve_group_artifact_context` do not read `artifact_meta.State.short_description` or Markdown summaries, so neither terminal prompts nor `answers.md` show a one-sentence artifact summary. | Add `summary` to `ArtifactContext` with metadata-log lookup and Markdown fallback, and display it on both terminal boxes and `answers.md`. |
| F-2 | `render_question_box` receives only `affects` for multi-member groups and no artifact metadata for single-member groups, leaving a reader who has not opened the repo with only `Set` and `ID`. | Add optional `artifact_contexts` to `render_question_box` and pass it from drain, preflight, `prompt_for_free_text`, `format_question_group_for_terminal`, and `aw runs answer`. |
| F-3 | `write_answers_file` prints internal `Type: ipd` rather than plain-language `Type: plan` / `backlog item`, and `drain_parked_questions` prints bare `id6` summaries before the boxes. | Normalize artifact type labels to plain language (`plan`, `spec`, `backlog item`) and include artifact titles in pre-box summaries. |
| F-4 | `drain_parked_questions` silently drops out-of-range integers when `allow_free_text` is false, and `ingest_answers_file` does not map 1-based option numbers to `choice`. | Add bounded range-naming re-prompts in `drain_parked_questions` and `run_cli._run_answer`, and handle both 1-based option numbers and verbatim free text in `ingest_answers_file`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    Q["Open QuestionGroup"] --> CTX["question_inbox.resolve_group_artifact_context (title, plain type, rel_path, summary)"]
    CTX --> BOX["question_render.render_question_box (artifact_contexts + sections)"]
    CTX --> AMD["question_inbox.write_answers_file (Artifacts affected + Summary + free-text hint)"]
    BOX --> TTY{"TTY user input"}
    TTY -->|Valid 1..N| CH["write_group_answer (choice=N-1)"]
    TTY -->|Out-of-range int| RP["Print valid range 1..N and re-prompt"]
    RP --> TTY
    TTY -->|Free text / question / context request| FT["Clean controls, cap 4000 chars, write_group_answer (free text)"]
    AMD --> ING["question_inbox.ingest_answers_file (1..N choice or verbatim free text)"]
    CH --> BAN["runner_shared.build_answer_notice"]
    FT --> BAN
    ING --> BAN
```

1. Extend `ArtifactContext` and `resolve_group_artifact_context` with `summary` and plain-language type labels, and render both in `write_answers_file` (E-01).
2. Add optional `artifact_contexts` to `render_question_box`, update `render_answer_hint`, and pass `artifact_contexts` from drain, preflight, `prompt_for_free_text`, `format_question_group_for_terminal`, and `aw runs answer` (E-02).
3. Add bounded out-of-range numeric re-prompting in `drain_parked_questions` and `run_cli._run_answer`, clean control characters on free-text answers, and support 1-based option numbers plus verbatim free text in `ingest_answers_file` (E-03).
4. Add and update behavioral tests across all five question/runs test modules for rendering, free-text round trip, out-of-range handling, and OpenCode/Antigravity symmetry (E-04).
5. Run targeted pytest suites, `mypy`, and `python3 -m pytest` (E-05).

## Deferred / out of scope (with reason)

- Worker directive updates (`technical-writing.md`, ASD-STE100) and `allow_free_text: false` worker validation are owned by child `11raf-mek32`.
  - Carrier: 11raf-mek32
  - Carrier-Evidence: .aw/records/plans/executed/20261208-askmeclarify-01-11raf-mek32-enforce-askme-technical-writing-and-free-text-directives-and.ipd.md
- Clarification-request classification in `build_answer_notice`, `clarifies_question_id` linkage, earlier-exchange rendering, and bounded `--question-rounds` re-ask loop (`14maq-vav20` R4) are owned by child `80zoc-hij59`.
  - Carrier: 80zoc-hij59
- Live `aw oc run` trial and whole-Set verification (`14maq-vav20` acceptance item 6) are owned by child `80pih-beh89`.
  - Carrier: 80pih-beh89
- Terminal timeout notice and rounded box border styling were already delivered by completed backlog `41den-soc33` and executed child `41yev-hew25`; this plan reuses them without redesigning box borders or ANSI color schemes (`14maq-vav20` Scope limits).
  - Carrier-Declined: already delivered by backlog 41den-soc33 and plan 41yev-hew25.

## Scope check

- Over-scope: none. Box border styling, timeout notices, and clarification-loop state remain untouched.
- Under-scope: none. Every surface in `14maq-vav20` R1.5, R2.1 through R2.4, R3.1, R3.3, and R3.4 is covered, and declared `scope_paths` cover all modified modules and tests.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q tests/test_question_render.py tests/test_question_inbox.py tests/test_question_drain.py tests/test_question_preflight.py tests/test_runs_answer.py`
- `python3 -m mypy agent_workflows/question_inbox.py agent_workflows/question_render.py agent_workflows/runner_shared.py agent_workflows/run_cli.py`
- `python3 -m pytest` (routine suite)

## Spec / documentation sync

N/A. This plan implements `14maq-vav20` R2 and R3 additively on top of specification `95cah-bic45` R-05 without altering the `aw.question/v2` storage schema or `<!-- aw:group ... -->` routing contract.

## Open questions

### OQ-01: How should an out-of-range numeric answer behave at interactive TTY prompts versus offline `answers.md`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Interactive TTY prompts (`drain_parked_questions` and `aw runs answer`) re-prompt with a message naming the valid range `1..N`, while offline `answers.md` ingestion (`ingest_answers_file`, which has no interactive TTY to re-prompt) stores an out-of-range numeric value as free text so it is never silently dropped. Both behaviors satisfy `14maq-vav20` R3.4 ("The runner must either store it as free text or re-prompt with a message that names the valid range"). RESOLVED 2026-12-08 by evidence: backlog `14maq-vav20` R3.4.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest -o addopts="" -q tests/test_question_inbox.py` output showing passing tests that `resolve_group_artifact_context` resolves `summary` from `artifact_meta.State.short_description` and Markdown fallback (skipping front matter, HTML comments, and `> ` notes), maps artifact types case-insensitively to plain language (`plan`, `spec`, `backlog item`), and `write_answers_file` emits title, plain type, relative path, summary, and free-text/question/more-context guidance while preserving `<!-- aw:group ... -->` ingestion.
  - Observed evidence: Command `python3 -m pytest -o addopts="" -q tests/test_question_inbox.py` exited 0: `................... [100%]` / `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `19 passed in 2.84s` (exercising `test_answers_file_v2_round_trip_and_artifact_context` and `test_resolve_group_artifact_context_summary_and_plain_type_matrix`).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest -o addopts="" -q tests/test_question_render.py tests/test_question_drain.py tests/test_question_preflight.py tests/test_runs_answer.py` output showing passing tests that terminal prompts render all labeled sections plus single- and multi-artifact (`Affects <K> items:`) title, plain type, relative path, and summary without duplicating `Affects` blocks, contain no line starting with `[g-` and no bare `id6` primary label, include the free-text/question/more-context hint, and keep `render_question_box(..., artifact_contexts=None)` and 1-argument `format_question_group_for_terminal` backward-compatible.
  - Observed evidence: Command `python3 -m pytest -o addopts="" -q tests/test_question_render.py tests/test_question_drain.py tests/test_question_preflight.py tests/test_runs_answer.py` exited 0: `..................................................................... [100%]` / `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `69 passed in 28.01s` (exercising `test_render_question_box_artifact_contexts_matrix`, `test_format_artifact_type_label_matrix`, `test_render_answer_hint_matrix`, `test_drain_terminal_naive_user_context_single_and_multi_artifact`, and `test_runs_answer_displays_artifact_context_and_reprompts_out_of_range_numeric`).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste `python3 -m pytest -o addopts="" -q tests/test_question_drain.py tests/test_question_inbox.py tests/test_runs_answer.py` output showing passing tests for `14maq-vav20` acceptance item 3: TTY free-text answer (with control chars cleaned) and `answers.md` free-text answer both appear verbatim in `build_answer_notice`; an out-of-range integer (`0` or `99`) at TTY drain and `aw runs answer` re-prompts naming `1..N` rather than silently dropping (while existing monotonic-clock timeout and Enter-to-skip/EOF tests remain green); an out-of-range integer in `answers.md` is stored as free text; and a valid 1-based integer in `answers.md` resolves to the matching option choice.
  - Observed evidence: Command `python3 -m pytest -o addopts="" -q tests/test_question_drain.py tests/test_question_inbox.py tests/test_runs_answer.py` exited 0: `......................................................... [100%]` / `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `57 passed in 26.47s` (exercising `test_drain_out_of_range_reprompt_and_tty_free_text_round_trip`, `test_answers_md_ingest_choice_out_of_range_and_free_text_round_trip`, `test_interactive_drain_honors_explicit_question_timeout_and_logs_event`, and `test_runs_answer_displays_artifact_context_and_reprompts_out_of_range_numeric`).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste the test output from `python3 -m pytest -o addopts="" -q tests/test_question_render.py tests/test_question_inbox.py tests/test_question_drain.py tests/test_question_preflight.py tests/test_runs_answer.py` showing parameterized OpenCode and Antigravity symmetry tests passing (identical question box, artifact context, and free-text hint rendering, differing only in host `resume_command`) with zero source-text inspection.
  - Observed evidence: Command `python3 -m pytest -o addopts="" -q tests/test_question_render.py tests/test_question_inbox.py tests/test_question_drain.py tests/test_question_preflight.py tests/test_runs_answer.py` exited 0: `........................................................................ [ 81%]` / `................ [100%]` / `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `88 passed in 29.59s` (exercising `test_drain_and_answers_md_host_symmetry_opencode_and_antigravity[opencode]` and `test_drain_and_answers_md_host_symmetry_opencode_and_antigravity[antigravity]`; zero production source-text inspection).
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Paste the actual `python3 -m mypy agent_workflows/question_inbox.py agent_workflows/question_render.py agent_workflows/runner_shared.py agent_workflows/run_cli.py` output (0 errors) and the bare `python3 -m pytest` summary output showing all tests pass.
  - Observed evidence: Command `python3 -m mypy agent_workflows/question_inbox.py agent_workflows/question_render.py agent_workflows/runner_shared.py agent_workflows/run_cli.py` exited 0: `Success: no issues found in 4 source files`. Command `aw suite` (routine core tier `python3 -m pytest` suite) exited 0: `NOTE: 9573 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all` / `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `3967 passed, 1 skipped, 11 warnings in 62.40s (0:01:02)`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

- **Preconditions:** Do not execute before human approval (`status: approved`), completion of prerequisite `11raf-mek32` (`executed`), and with all blocking open questions resolved.
- **Isolation and scope fence:** Execute inside an isolated git worktree; never edit `main` directly. Declared `scope_paths` live in `.aw/records/meta/82wat-baz56.jsonl` (`aw show 82wat-baz56`). If execution legitimately modifies an undeclared path or leaves a declared path untouched, complete the work and supply `--scope-reason` or `--scope-ack` at finalization rather than stopping over a scope question.
- **Verification honesty (hard MUST):** Run every required validation command and paste the actual, verbatim runner output into each `Observed evidence:` field; never fabricate, summarize, or paraphrase command output.
- **Commits and push:** Verify `git diff --cached --name-only` and commit only task-modified paths through `aw commit 82wat-baz56 -- <paths>`. Never push (`pushed=false`).
- **Lifecycle transition:** This plan is not complete until finalized through `aw ipd finalize 82wat-baz56 --apply`. When invoked by a runner with self-finalize enabled, the runner owns `aw ipd begin` and `aw ipd finalize` (do not run them inside the worker turn); when executed manually or standalone, the executor runs `aw ipd begin 82wat-baz56` before editing and `aw ipd finalize 82wat-baz56 --apply` after all `V-*` items pass. Never move the plan file manually with `git mv`.
