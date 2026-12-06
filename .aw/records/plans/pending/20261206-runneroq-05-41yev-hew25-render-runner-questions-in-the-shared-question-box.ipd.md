---
id: 41yev-hew25
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/41yev-hew25.jsonl; use `aw show 41yev-hew25`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Render runner questions in the shared question box

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add one shared formatter, `agent_workflows/question_render.py::render_question_box`, that draws every question a runner shows a human as the bordered box defined in specification `95cah-bic45` R-05 ("Standardized structured open questions and runner prompt format"), and route every runner display path through it: the parked-question drain, preflight prompts, `aw runs answer` (both interactive prompting and human listing), and the offline `<run_dir>/answers.md` file. Today these paths print a flat block from `agent_workflows/question_inbox.py::format_question_group_for_terminal` headed by an opaque group hash such as `[g-1a2b...]`. After this child implementation plan document (IPD), a human sees the question position, the Set, the artifact ID, and the question identifier (QID), followed by labeled sections for subject, evidence, options, recommendation, and (only when present) uncertainty.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: The renderer

- [x] E-01 Create `agent_workflows/question_render.py` with `render_question_box(question, *, position, total, stream=None, width=None, affects=None) -> str`, which draws the layout of `95cah-bic45` R-05 for one `aw.question/v2` dict.
  - Depends on: none
  - Expected outcome:
    - The module starts with `from __future__ import annotations` (for Python 3.9+ compatibility per `pyproject.toml`). It reads `set_id` (displaying `none` when empty or `None`), `artifact_id` (falling back to `artifact_id6`), and `qid` (falling back to `question_id`).
    - The output has, in order: a top border `╭─ Question <N> of <M>: Set: <set-id or none> ID: <artifact-id> QID: <qid> ─...─╮`; a `Subject and purpose:` row; an `├─ Evidence ─┤` divider and one `- <item>` row per item with 2-space continuation indents (or the `evidence_none_reason` when the list is empty); an `├─ Options ─┤` divider with `Option <k>: <label>` rows and a 4-space-indented description below each (the entire `Options` divider and section are omitted when `question_kind == "free_text"` or `options` is empty); an `├─ Recommendation (<strength>) ─┤` divider whose body handles both object recommendations (`recommendation["option"]` as either a 1-based `int` index or an exact option `label` string, formatted as `Choose Option <k>: <label>. <reason>`, or `<reason>` directly when `<reason>` already starts with `"Choose "` naming that option/label, and stripping a duplicate leading `"Choose "` otherwise so `"Choose"` is never doubled) and `null` recommendations (`strength` shown as `none` and body set to `recommendation_absence_reason`); an `├─ Uncertainty ─┤` divider and body only when `uncertainty` is non-empty after stripping; and a bottom border `╰─...─╯`.
    - Box width is `width` when given or `shutil.get_terminal_size(fallback=(110, 24)).columns` when `width is None`, clamped to `[72, 120]`. Every row (borders, dividers, and body rows) has the exact same visible column width measured with `agent_workflows/term.py::visible_width` and padded with `agent_workflows/term.py::pad_visible`. Word wrapping and overlong-word splitting measure candidate spans by `agent_workflows/term.py::visible_width` (never stdlib `textwrap.wrap` / `len()`), so wide Unicode characters such as Chinese, Japanese, and Korean (CJK) text never misalign the right border.
    - Before wrapping or measuring, every interpolated string passes through `agent_workflows/term.py::strip_ansi` and `agent_workflows/question_schema.py::strip_disallowed_control_chars` (from prerequisite child `26mew-ziv99`, schema validator). Tabs (`\t`) are expanded to spaces, multi-line body values split on `\n` into wrapped box rows, and single-line header metadata (`set_id`, `artifact_id`, `qid`) collapses `\n` and `\t` to spaces, so no raw `\n` or `\t` ever enters a rendered row.
    - When the full header text exceeds `box_width - 6` columns, the top border keeps only `Question <N> of <M>` and the `Set: ... ID: ... QID: ...` metadata goes on a wrapped continuation line at the top of the box body.
    - `affects` accepts `Sequence[str] | None` (pre-formatted item labels such as `"<set-id>/<id> (<title>)"`); when it has more than one non-empty entry, it adds a wrapped `Affects <K> items: <entry1>, <entry2>, ...` row at the top of the body (after any header-overflow line and before `Subject and purpose:`), sanitizing each entry through `strip_ansi` and `strip_disallowed_control_chars`.
    - The renderer never prints a `g-<fingerprint>` group ID.
  - Execution state: performed
- [x] E-02 Add styling, encoding fallback, answer hint, and timeout notice helpers to `agent_workflows/question_render.py` (`95cah-bic45` R-05).
  - Depends on: E-01
  - Expected outcome:
    - Color and bold emphasis route through `agent_workflows/term.py::should_color` and `agent_workflows/term.py::Term` (`Term(target_stream, color=term.should_color(target_stream)).colorize(..., "bold")`, defaulting `target_stream` to `sys.stdout`). When enabled, `Subject and purpose:` and each `Option <k>:` prefix are bold (applied without disturbing `visible_width` row padding); borders and labels carry the structure without styling. When `term.should_color(target_stream)` is false, the output contains no American National Standards Institute (ANSI) escape sequence.
    - When `agent_workflows/term.py::should_unicode(target_stream)` is false (including `AW_ASCII_ONLY=1` / `FORCE_ASCII=1`) or `target_stream.encoding` cannot encode `╭─╮│├┤╰╯` (checked via `"╭─╮│├┤╰╯".encode(enc)`, catching `(UnicodeEncodeError, LookupError)`), borders fall back to American Standard Code for Information Interchange (ASCII): corners and divider ends `+`, horizontal `-`, vertical `|`.
    - `render_answer_hint(*, allow_free_text: bool = True, timeout: float | None = None, has_options: bool = True) -> str` returns the line printed above `Answer: `: when `has_options` is true and `allow_free_text` is true, `"Enter an option number, type your own decision, or ask for clarification."`; when `has_options` is true and `allow_free_text` is false, `"Enter an option number."`; when `has_options` is false, `"Type your decision or ask for clarification."`; appending `" This prompt times out after <N>s."` (with `<N> = int(round(timeout))`) whenever `timeout is not None and timeout > 0`.
    - `render_timeout_notice(seconds: float, *, run_id: str | None = None) -> str` returns `"Question prompt timed out after <N>s; the question stays parked. Answer it later with: aw runs answer <run-id>."` when `run_id` is non-empty, and `"Question prompt timed out after <N>s; the question stays parked. Answer it later with: aw runs answer."` when `run_id` is `None` or empty (for preflight prompts where no run directory exists yet).
  - Execution state: performed

### Task group 2: Wire the display paths

- [x] E-03 Replace `agent_workflows/question_inbox.py::format_question_group_for_terminal` callers and opaque `[g-...]` headers with the box renderer in `agent_workflows/runner_shared.py::prompt_for_free_text`, `agent_workflows/runner_shared.py::drain_parked_questions`, the preflight loop in `agent_workflows/runner_shared.py`, and `agent_workflows/run_cli.py` (`aw runs answer` interactive and human list modes) (`95cah-bic45` R-05).
  - Depends on: E-02
  - Expected outcome:
    - Add one shared helper (for example `agent_workflows/question_inbox.py::resolve_group_artifact_context`) that extracts `(set_id, artifact_id, title, artifact_type, rel_path)` for each `QuestionGroupMember` from the member's raw record, `state["queue"]`, and `.aw/records/meta/<id>.jsonl` (via `agent_workflows/artifact_meta.py` when present, falling back to `# ` heading / filename suffix when no metadata log exists, and never raising on missing files), and formats `affects` strings `"<set-id or none>/<id> (<title>)"` (omitting `(<title>)` if unknown) for multi-member groups.
    - Each display path converts a `QuestionGroup` to a v2 dict via `agent_workflows/question_inbox.py::read_question_v2` on its primary member (from child `41vow-paz55`, runner inbox v2 switch; falling back cleanly to the group's attributes when `members` is empty), passes 1-based `position` and `total` from its loop over groups, and passes `affects` when `len(group.members) > 1`. The printed interactive prompt is the box, then `render_answer_hint(...)`, then `Answer: `.
    - `agent_workflows/runner_shared.py::prompt_for_free_text` gains backward-compatible optional keyword arguments `position: int = 1, total: int = 1, affects: Sequence[str] | None = None, run_id: str | None = None, announce_timeout: bool = True`. On `QuestionGroup` inputs, it renders `render_question_box(..., stream=stream_err)` + `render_answer_hint(...)` + `Answer: ` (removing the `[g-...]` header and `Asked by:` line). When `timeout` expires on either timeout exit branch (`remaining <= 0.0` or `not ready and deadline is not None and poll_callback is None`) and `announce_timeout` is true, it prints `\n` + `render_timeout_notice(timeout, run_id=run_id)` to `stream_err`; it does not print the notice on EOF, non-interactive terminal (non-TTY), `select` error, or `poll_callback()` wake.
    - In `agent_workflows/runner_shared.py`, the preflight loop enumerates groups with `position` and `total`, replaces the `[g-...]` primary label in its pre-prompt summary list with human-readable question/artifact context, and calls `prompt_for_free_text(g, timeout=q_timeout, position=idx, total=len(groups), affects=affects)` (printing the timeout notice once on expiry via `announce_timeout=True`).
    - In `agent_workflows/runner_shared.py::drain_parked_questions`, the pre-prompt summary list and out-of-band notice drop `[g-...]` as primary label, each loop iteration builds the box + hint + `Answer: ` prompt with `position=idx, total=len(groups)`, calls `prompt_for_free_text(..., announce_timeout=False)` so timeout is never double-printed, and prints `\n` + `render_timeout_notice(q_timeout, run_id=run_id)` once on expiry alongside logging `question-prompt-timeout`.
    - In `agent_workflows/run_cli.py` (`aw runs answer`), interactive mode removes the `--- Question Group: g-... ---` header, prints `render_question_box(..., stream=sys.stdout)` and `render_answer_hint(..., timeout=None)` via `agent_workflows/run_cli.py::_print_human`, and prompts with `"Answer: "` (or `"Replacement answer (Enter to skip): "` when replacing an existing answer); human non-TTY / `--list` mode also prints `Run: <run-id>` context and renders each group via `render_question_box(..., stream=sys.stdout)` instead of `[g-...]` flat text.
    - `agent_workflows/question_inbox.py::format_question_group_for_terminal` stays as a thin wrapper calling `render_question_box` with `position=1, total=1`, so any remaining caller gets the box.
    - A 1-based option number typed by the human is still passed to `agent_workflows/question_inbox.py::write_answer` as a 0-based `choice`.
  - Execution state: performed
- [x] E-04 Render `aw.question/v2` sections in `agent_workflows/question_inbox.py::write_answers_file` while preserving `ingest_answers_file` compatibility and answer-injection safety (`95cah-bic45` R-05, offline `<run_dir>/answers.md`).
  - Depends on: E-03
  - Expected outcome:
    - Each group keeps its leading `<!-- aw:group <group_id> -->` HTML routing comment unchanged, replaces the visible `### Group g-...` heading with a human-readable heading (`### Question <N> of <M>: Set: <set-id or none> ID: <artifact-id> QID: <qid>`), lists artifact context resolved via E-03's shared helper (Set, ID, title, type, repo-relative path for each affected artifact), and then renders labeled sections in order: `Subject and purpose`, `Evidence` (or `evidence_none_reason`), `Options` (numbered from 1 with descriptions; omitted for `free_text`), `Recommendation (<strength>)` (matching E-01's non-doubled `"Choose"` and `null` rules), and `Uncertainty` only when non-empty after stripping, followed by guidance that the answer may be an option number, free text, or a clarification request, and the trailing `Answer: ` line.
    - Every worker-authored text line across all v2 sections (`subject_and_purpose`, `evidence[]`, `evidence_none_reason`, `options[].label`/`.description`, `recommendation.reason`/`recommendation_absence_reason`, `uncertainty`) is sanitized with `_clean_worker_text_for_answers_file` and quoted with a `> ` prefix (so every line of `Subject and purpose` begins with `> ` as `tests/test_question_drain.py::test_answers_file_injection_prevention` expects, `found_quoted` in `agent_workflows/question_inbox.py::ingest_answers_file` is guaranteed true before the trailing `Answer: ` line, and no worker-authored field can forge an unquoted `Answer:` line or `<!-- aw:group ... -->` marker).
    - `agent_workflows/question_inbox.py::ingest_answers_file` reads edited `answers.md` files unchanged and records zero answers on an unmodified file even when worker text embeds `Answer:` lines.
  - Execution state: performed
- [x] E-05 Add behavioral tests in `tests/test_question_render.py` and extend and update `tests/test_question_drain.py`, `tests/test_question_inbox.py`, `tests/test_runs_answer.py`, and `tests/test_question_preflight.py` (`95cah-bic45` R-05).
  - Depends on: E-04
  - Expected outcome:
    - Renderer tests in `tests/test_question_render.py` call `render_question_box`, `render_answer_hint`, and `render_timeout_notice` directly with fake streams and environment patches (using table-driven accumulate tests with `case` and `why` columns for data-driven matrices per `GUIDING_PRINCIPLES.md` P16) and assert exact output for: a full `choice` question; a `free_text` question (no `Options` section); `recommendation.option` as both 1-based `int` and exact `str` label; `recommendation: null`; absent and whitespace-only `uncertainty` (no divider); empty `evidence` with `evidence_none_reason`; a grouped question with three members (`Affects 3 items:`); a 72-column width with a long run-scoped `QID` (header overflow, borders aligned); width clamping below 72 and above 120; embedded `\n` and `\t` in body and header text; ANSI-injected and control-character text (stripped); wide Unicode / CJK text and overlong single words (aligned by `term.visible_width`); `NO_COLOR=1`, `FORCE_COLOR=1`, `TERM=dumb`, and a TTY stream (bold present only when `should_color` is true); ASCII-only stream encoding plus `AW_ASCII_ONLY=1` (ASCII borders); `"Choose"` not doubled; `render_answer_hint` across choice/free-text/`allow_free_text=False`/timeout modes; and `render_timeout_notice` with and without `run_id`.
    - Every renderer test asserts that each output row has the exact same `term.visible_width` equal to the clamped box width and contains no raw `\t`.
    - Drain (`tests/test_question_drain.py`), `aw runs answer` (`tests/test_runs_answer.py`), and preflight (`tests/test_question_preflight.py`) tests assert that the printed prompts (and `aw runs answer` human list output) contain the box header (`Question 1 of`, `QID:`) and the hint, never contain `[g-`, print the timeout notice exactly once on expiry (for both real drain and preflight timeouts, and not on EOF/poll-wake), and record option 1 as `choice: 0`. Pre-existing flat-format assertions in `tests/test_question_preflight.py` (`Asked by: art010 OQ-01`, `endswith("Answer:")`) and `tests/test_question_drain.py` (`Recommendation (strong):`, `Uncertainty:`, `Evidence:`) are updated to match the box layout and timeout notice.
    - `answers.md` tests in `tests/test_question_inbox.py` and `tests/test_question_drain.py` cover a v2 round-trip (writing labeled v2 sections and artifact context, filling `Answer:` lines, and asserting `ingest_answers_file` records them) plus injection prevention (worker-authored `Answer:` lines inside `subject_and_purpose`, `options[].description`, and `recommendation.reason` remain quoted and produce 0 ingested answers on an unmodified file).
    - No test reads production source text or pins docstrings (`GUIDING_PRINCIPLES.md` P16).
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/question_inbox.py::format_question_group_for_terminal` renders text, options with details, recommendation, uncertainty, and evidence as flat lines, stripping ANSI with `agent_workflows/term.py::strip_ansi`.
- `agent_workflows/runner_shared.py::prompt_for_free_text` builds `"\n[{group_id}] ({n} raiser(s), unblocks {k}):\nAsked by: ...\n..."` around that block and reads with `select.select` and `os.read`. It returns `None` on timeout on two exit branches (`remaining <= 0.0` and `not ready`) without printing a notice.
- `agent_workflows/runner_shared.py::drain_parked_questions` prints a `[g-...]` summary list, builds the same `[g-...]` prompt around `format_question_group_for_terminal`, passes that pre-formatted string to `prompt_for_free_text`, and prints `"[question prompt timed out after {N}s; question remains parked]"` on expiry (even in tests that mock `prompt_for_free_text`). The preflight path in `agent_workflows/runner_shared.py` also prints a `[g-...]` summary list and calls `prompt_for_free_text(g, timeout=q_timeout)` before any `run_id` exists (`run_id=None`), printing no timeout notice.
- `agent_workflows/run_cli.py` prints `--- Question Group: g-... ---` + `format_question_group_for_terminal(g)` + `Answer (Enter to skip): ` in interactive `aw runs answer`, and prints `[<run-id>] [g-...]` flat text in human non-TTY / `--list` mode, through `agent_workflows/run_cli.py::_print_human`.
- `agent_workflows/question_inbox.py::write_answers_file` writes `answers.md` with `<!-- aw:group ... -->` markers, `### Group g-...`, and `> `-quoted worker lines; `agent_workflows/question_inbox.py::ingest_answers_file` requires at least one `>`-prefixed line (`found_quoted`) before reading `Answer:`, and `tests/test_question_drain.py::test_answers_file_injection_prevention` enforces `> `-quoting against forged `Answer:` lines.
- `agent_workflows/term.py::should_color` is the single color decision (flag, then `NO_COLOR`/`FORCE_COLOR`, then TTY and `TERM=dumb`). `agent_workflows/term.py::Term.colorize` emits bold SGR codes through that policy. `agent_workflows/term.py::should_unicode` honors `AW_ASCII_ONLY=1`/`FORCE_ASCII=1` and stream encoding. `agent_workflows/term.py::visible_width` and `agent_workflows/term.py::pad_visible` measure and pad display width. `agent_workflows/term.py::strip_ansi` removes escape sequences.
- Cite code by SYMBOL (`path::Symbol`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | Three interactive paths plus `aw runs answer` human list mode build their own `[g-...]` headers around flat text, and drain/preflight summary lists also print `[g-...]` as primary labels. | One shared box renderer replaces all display paths and summary labels drop opaque `[g-...]` hashes. |
| F-2 | The preflight path runs before `run_id` exists and prints no timeout notice; only the drain does (and drain tests mock `prompt_for_free_text`). | `render_timeout_notice` makes `run_id` optional; `prompt_for_free_text` prints the notice by default (`announce_timeout=True`) while `drain_parked_questions` passes `announce_timeout=False` and prints it once itself (backlog `41den-soc33`, runner timeout notification and formatting). |
| F-3 | Spec `95cah-bic45` R-05 requires the answer hint to say free text and clarification requests are accepted (backlog `14maq-vav20`, runner askme questions and clarification loop). | `render_answer_hint` states this (adapting cleanly for `free_text` and `allow_free_text=False`); acting on a clarification request stays outside this child. |
| F-4 | `ingest_answers_file` requires a `>`-quoted line before `Answer:`, and `test_answers_file_injection_prevention` guards against forged `Answer:` lines in worker text. | E-04 quotes every worker-authored line in `answers.md` with `> ` across all v2 sections, keeping `ingest_answers_file` working unchanged and blocking answer injection. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    G["QuestionGroup"] --> R2["question_inbox.read_question_v2 (primary member)"]
    G --> CTX["question_inbox.resolve_group_artifact_context"]
    R2 --> BOX["question_render.render_question_box"]
    CTX --> BOX
    TERM["term.should_color / should_unicode / visible_width / strip_ansi"] --> BOX
    QS["question_schema.strip_disallowed_control_chars"] --> BOX
    BOX --> D["runner_shared.drain_parked_questions"]
    BOX --> P["runner_shared.prompt_for_free_text (preflight groups)"]
    BOX --> A["run_cli: aw runs answer (interactive and human list)"]
    BOX --> S["aw oq show (child 15dat-bor18)"]
    R2 --> MD["question_inbox.write_answers_file (answers.md v2 sections, >-quoted)"]
    CTX --> MD
    MD --> ING["question_inbox.ingest_answers_file (unchanged)"]
```

1. Create the renderer, `visible_width` wrapping, `\t`/`\n` sanitization, and layout in `agent_workflows/question_render.py` (E-01).
2. Add `Term` bold styling, `should_unicode` + `str.encode` ASCII fallback, `render_answer_hint`, and `render_timeout_notice` (E-02).
3. Add shared artifact-context resolution and route drain, preflight, `prompt_for_free_text`, `aw runs answer` (interactive + human list), and `format_question_group_for_terminal` through the renderer (E-03).
4. Render `> `-quoted v2 sections and artifact context in `answers.md` while keeping `<!-- aw:group ... -->` and `ingest_answers_file` intact (E-04).
5. Add renderer tests and extend/update drain, inbox, `aw runs answer`, and preflight tests (E-05).

## Deferred / out of scope (with reason)

- Treating a clarification request typed at `Answer:` as a rewrite request (rather than an answer) is runner behavior tracked by backlog `14maq-vav20` (runner askme questions and clarification loop); spec `95cah-bic45` R-05 requires only the hint.
  - Carrier-Declined: spec `95cah-bic45` R-05 requires the hint line only; the behavior is backlog `14maq-vav20`.
- Preflight collection of `v2` questions from metadata logs is owned by child `38mas-yip75` (runner preflight v2).
  - Carrier: 38mas-yip75
- `aw oq show` calls this renderer and is owned by child `15dat-bor18` (`aw oq` command group).
  - Carrier: 15dat-bor18

## Scope check

- Over-scope: none.
- Under-scope: none. Every layout, wrapping, sanitization, styling, encoding-fallback, timeout-notice, and `answers.md` rule of spec `95cah-bic45` R-05 and all runner display paths that exist before child `15dat-bor18` (`aw oq` command group) are covered.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q tests/test_question_render.py tests/test_question_drain.py tests/test_question_inbox.py tests/test_runs_answer.py tests/test_question_preflight.py`
- `python3 -m mypy agent_workflows/question_render.py agent_workflows/question_inbox.py agent_workflows/runner_shared.py agent_workflows/run_cli.py`
- `python3 -m pytest` (core tier)

## Spec / documentation sync

N/A. This child implements spec `95cah-bic45` R-05 as written. User documentation and `.aw/system/workflows/askme/askme.md` alignment are owned by child `84tic-jej38` (askme alignment, documentation, and whole-Set validation).

## Open questions

### OQ-01: Should the box go to stdout or stderr?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: To the stream each path already uses. `agent_workflows/runner_shared.py::prompt_for_free_text` and `agent_workflows/runner_shared.py::drain_parked_questions` print prompts to stderr so stdout stays clean for machine output; `aw runs answer` prints through `agent_workflows/run_cli.py::_print_human`. The renderer returns a string and takes the target `stream` only to decide color and encoding. RESOLVED 2026-12-06 by evidence: `agent_workflows/runner_shared.py::prompt_for_free_text` (prints to `stream_err`) and `agent_workflows/run_cli.py::_print_human`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Covers `95cah-bic45` AC-04 (layout). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_render.py` output showing passing tests for the full `choice` layout, `free_text` (no `Options` divider), `recommendation.option` as both 1-based `int` and exact `str` label (plus `"Choose"` not doubled), `recommendation: null`, empty `evidence` with `evidence_none_reason`, omitted uncertainty (absent and whitespace-only), `Affects 3 items:`, 72-column header overflow with a long `QID`, width clamping (`< 72` and `> 120`), embedded `\n` and `\t`, ANSI-injected and control-character text, overlong words, and CJK text, each asserting equal `term.visible_width` on every row and zero raw `\t`. Paste one rendered box from a test (printed with `-s`) so a reviewer can see the layout.
  - Observed evidence:
    Ran `python3 -m pytest -o addopts="" -q -s tests/test_question_render.py` (exit 0):
    ```text
    ╭─ Question 3 of 4: Set: runneroq ID: 41yev-hew25 QID: OQ-01 ──────────────────────────────────────╮
    │ Subject and purpose: This plan updates runner question prompts. Choose the cache backend for     │
    │ storing session state across restarts.                                                           │
    ├─ Evidence ───────────────────────────────────────────────────────────────────────────────────────┤
    │ - agent_workflows/cache.py currently keeps session state in memory only.                         │
    │ - Benchmarks measured 12 ms median read latency on local SQLite.                                 │
    ├─ Options ────────────────────────────────────────────────────────────────────────────────────────┤
    │ Option 1: SQLite file cache                                                                      │
    │     Persists across restarts with zero external services.                                        │
    │ Option 2: In-memory dictionary                                                                   │
    │     Fastest access, but state resets on every restart.                                           │
    ├─ Recommendation (strong) ────────────────────────────────────────────────────────────────────────┤
    │ Choose Option 1: SQLite file cache. Persists state without adding an external daemon.            │
    ├─ Uncertainty ────────────────────────────────────────────────────────────────────────────────────┤
    │ Concurrent write contention above 16 lanes is unmeasured.                                        │
    ╰──────────────────────────────────────────────────────────────────────────────────────────────────╯
    6 passed in 0.21s
    ```
    Passing tests in `tests/test_question_render.py`: `test_full_choice_question_layout_and_section_order`, `test_render_question_box_layout_matrix` (14 accumulate rows covering `free_text`, `recommendation.option` as `int` and `str`, non-doubled `"Choose"`, `recommendation: null`, empty `evidence` with `evidence_none_reason`, whitespace-only `uncertainty`, standalone `set_id`, `Affects 3 items:`, 72-col header overflow, width clamping `< 72` and `> 120`, embedded `\n`/`\t`, ANSI/control-char stripping, CJK and overlong words with per-row `term.visible_width` and zero-tab assertions), and `test_render_question_box_default_terminal_width_fallback`.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Covers `95cah-bic45` AC-04 (color and encoding). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_render.py` output showing passing tests that bold escapes appear only when `term.should_color` is true (TTY stream, and `FORCE_COLOR=1`), that no ANSI escape appears under `NO_COLOR=1`, `TERM=dumb`, and a non-TTY stream, that both an ASCII-only stream encoding and `AW_ASCII_ONLY=1` produce `+`, `-`, and `|` borders, that `render_answer_hint` returns the exact texts across `choice` (`allow_free_text=True`/`False`), `free_text` (`has_options=False`), and `timeout` modes, and that `render_timeout_notice` returns the exact texts both with a `run_id` and with `run_id=None`.
  - Observed evidence:
    Ran `python3 -m pytest -o addopts="" -q -s tests/test_question_render.py` (exit 0; `6 passed in 0.21s`). Passing tests covering E-02: `test_render_question_box_color_and_encoding_matrix` (8 accumulate rows covering UTF-8 TTY with `xterm-256color`, non-TTY with `FORCE_COLOR=1`, `NO_COLOR=1`, `TERM=dumb`, plain non-TTY, `ascii` stream encoding, `latin-1` stream encoding `str.encode` fallback, and `AW_ASCII_ONLY=1`), `test_render_answer_hint_matrix` (6 accumulate rows covering `choice` with `allow_free_text=True`/`False`, `free_text`, and `timeout` modes), and `test_render_timeout_notice_matrix` (3 accumulate rows covering non-empty `run_id`, `run_id=None`, and empty `run_id`).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Covers `95cah-bic45` AC-04 (runner drain, preflight, and `aw runs answer` paths). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_drain.py tests/test_question_preflight.py tests/test_runs_answer.py` output showing passing tests that the drain prompt, a preflight group prompt, and the `aw runs answer` interactive and human-list outputs each contain `Question 1 of` and `QID:`, never contain `[g-`, end interactive prompts with the hint and `Answer: `, print the timeout notice exactly once on expiry (for drain and preflight, and not on EOF or poll-wake), and record option 1 as `choice: 0`.
  - Observed evidence:
    Ran `python3 -m pytest -o addopts="" -q tests/test_question_drain.py tests/test_question_preflight.py tests/test_runs_answer.py` (exit 0):
    ```text
    ...................................................                      [100%]
    51 passed in 23.35s
    ```
    Passing tests covering E-03: `tests/test_question_drain.py::test_interactive_drain_waits_indefinitely_by_default_and_wakes_on_out_of_band_answer`, `tests/test_question_drain.py::test_drain_real_prompt_box_choice_and_single_timeout_notice`, `tests/test_question_preflight.py::test_preflight_prompt_shows_the_whole_question`, `tests/test_question_preflight.py::test_prompt_for_free_text_timeout_notice_branches_and_non_timeout_silence`, `tests/test_runs_answer.py::test_runs_answer_interactive_and_ansi_stripped`, and `tests/test_runs_answer.py::test_runs_answer_v2_json_payload_and_choice_recording`.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Covers `95cah-bic45` AC-04 (`answers.md`). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_inbox.py tests/test_question_drain.py` output showing passing tests for: (1) a v2 round-trip where `write_answers_file` writes the `<!-- aw:group ... -->` marker, human-readable `### Question` heading (no `### Group g-`), artifact context (Set, ID, title, type, relative path), `> `-quoted v2 sections, and `Answer: ` line, and `ingest_answers_file` records the filled answers unchanged; and (2) injection prevention (`test_answers_file_injection_prevention` plus worker-authored `Answer:` lines inside v2 `subject_and_purpose`, `options[].description`, and `recommendation.reason` producing 0 ingested answers on an unmodified file). Paste the generated `answers.md` text for one group.
  - Observed evidence:
    Ran `python3 -m pytest -o addopts="" -q tests/test_question_inbox.py tests/test_question_drain.py` (exit 0):
    ```text
    ......................................                                   [100%]
    38 passed in 9.84s
    ```
    Passing tests covering E-04: `tests/test_question_inbox.py::test_answers_file_v2_round_trip_and_artifact_context`, `tests/test_question_drain.py::test_answers_file_injection_prevention`, `tests/test_question_drain.py::test_answers_file_ingestion`, and `tests/test_question_drain.py::test_answers_file_v2_injection_prevention_all_sections`.
    Generated `answers.md` group section from `test_answers_file_v2_round_trip_and_artifact_context`:
    ```markdown
    <!-- aw:group g-78d73c03990b56e9 -->
    ### Question 1 of 1: Set: runneroq ID: ansv21 QID: 01-ansv21-a1-q-storage

    - Artifacts affected:
      - Set: runneroq | ID: ansv21 | Title: Meta Title One | Type: ipd | Path: .aw/records/plans/pending/20261017-runneroq-01-ansv21-plan.ipd.md
      - Set: runneroq | ID: ansv22 | Title: Test Plan ansv22 | Type: ipd | Path: .aw/records/plans/pending/20261017-runneroq-02-ansv22-plan.ipd.md
    - Unblocks: 2 item(s)

    #### Subject and purpose

    > This plan updates run state storage. Choose the persistence format.

    #### Evidence

    > - state.json is currently rewritten on every queue step.
    > - SQLite cache rebuild takes 180 ms on this repo.

    #### Options

    > 1. JSON file
    >    Human-readable and simple to diff.
    > 2. SQLite table
    >    Atomic updates across concurrent readers.

    #### Recommendation (strong)

    > Choose Option 2: SQLite table. Eliminates whole-file rewrite contention.

    #### Uncertainty

    > Lock behavior over NFS has not been measured.

    Enter an option number, type your own decision, or ask for clarification.

    Answer:
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Covers `95cah-bic45` AC-04 (whole child). Paste the actual output of the Required tests pytest command with its `N passed` line, naming the passing tests for the renderer (E-01, E-02), the terminal paths and updated pre-existing assertions (E-03), and `answers.md` (E-04). Paste `python3 -m mypy agent_workflows/question_render.py agent_workflows/question_inbox.py agent_workflows/runner_shared.py agent_workflows/run_cli.py` exiting 0 and the core-tier `python3 -m pytest` summary line.
  - Observed evidence:
    1. Required tests: `python3 -m pytest -o addopts="" -q tests/test_question_render.py tests/test_question_drain.py tests/test_question_inbox.py tests/test_runs_answer.py tests/test_question_preflight.py` (exit 0):
       ```text
       ........................................................................ [ 97%]
       ..                                                                       [100%]
       74 passed in 26.05s
       ```
       Named passing tests: renderer (`test_full_choice_question_layout_and_section_order`, `test_render_question_box_layout_matrix`, `test_render_question_box_default_terminal_width_fallback`, `test_render_question_box_color_and_encoding_matrix`, `test_render_answer_hint_matrix`, `test_render_timeout_notice_matrix`), terminal paths and updated pre-existing assertions (`test_interactive_drain_waits_indefinitely_by_default_and_wakes_on_out_of_band_answer`, `test_drain_real_prompt_box_choice_and_single_timeout_notice`, `test_preflight_prompt_shows_the_whole_question`, `test_prompt_for_free_text_timeout_notice_branches_and_non_timeout_silence`, `test_runs_answer_interactive_and_ansi_stripped`, `test_runs_answer_v2_json_payload_and_choice_recording`), and `answers.md` (`test_answers_file_v2_round_trip_and_artifact_context`, `test_answers_file_injection_prevention`, `test_answers_file_ingestion`, `test_answers_file_v2_injection_prevention_all_sections`).
    2. Type check: `python3 -m mypy agent_workflows/question_render.py agent_workflows/question_inbox.py agent_workflows/runner_shared.py agent_workflows/run_cli.py` (exit 0):
       ```text
       Success: no issues found in 4 source files
       ```
    3. Core-tier full suite: `aw suite` (exit 0):
       ```text
       3845 passed, 1 skipped, 11 warnings in 78.48s (0:01:18)
       ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: One cohesive spec requirement (`95cah-bic45` R-05 / AC-04) across 5 E-items; the 9 `scope_paths` (1 new renderer, 3 display callers, and their 5 test suites) switch together so no runner display path retains opaque `[g-...]` headers or stale flat-format tests.

Execute only after human approval and after child `41vow-paz55` (runner inbox v2 switch, which transitively depends on `26mew-ziv99`) reaches `executed` (`item_dependencies: executed:41vow-paz55`). Scope fence (declared in `.aw/records/meta/41yev-hew25.jsonl`): `agent_workflows/question_render.py`, `agent_workflows/question_inbox.py`, `agent_workflows/runner_shared.py`, `agent_workflows/run_cli.py`, `tests/test_question_render.py`, `tests/test_question_drain.py`, `tests/test_question_inbox.py`, `tests/test_runs_answer.py`, `tests/test_question_preflight.py`; justify any edit outside these paths with `--scope-reason` (and any declared-but-unmodified path with `--scope-ack`) at finalize. Hard-MUST honesty rule: paste the actual command output for every test and type-check claimed in the `V-*` items; never claim success you did not run. Commit only scoped changes with `aw commit 41yev-hew25 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 41yev-hew25 --actor <agent/model> --message <summary> --apply` after every validation item passes.
