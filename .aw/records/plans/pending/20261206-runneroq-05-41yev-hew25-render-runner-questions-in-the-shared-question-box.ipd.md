---
id: 41yev-hew25
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/41yev-hew25.jsonl; use `aw show 41yev-hew25`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Render runner questions in the shared question box

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add one shared formatter, `agent_workflows/question_render.py::render_question_box`, that draws every question a runner shows a human as the bordered box defined in spec `95cah-bic45` R-05, and route every runner display path through it: the parked-question drain, preflight prompts, `aw runs answer`, and the offline `<run_dir>/answers.md` file. Today these paths print a flat block from `question_inbox.format_question_group_for_terminal` headed by an opaque group hash such as `[g-1a2b...]`. After this child, a human sees the question position, the Set, the artifact ID, and the question ID, followed by labeled sections for subject, evidence, options, recommendation, and (only when present) uncertainty.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: The renderer

- [ ] E-01 Create `agent_workflows/question_render.py` with `render_question_box(question, *, position, total, stream=None, width=None, affects=None) -> str`, which draws the layout of `95cah-bic45` R-05 for one `aw.question/v2` dict.
  - Depends on: none
  - Expected outcome:
    - The output has, in order: a top border `╭─ Question <N> of <M>: Set: <set-id or none> ID: <artifact-id> QID: <qid> ─...─╮`; a `Subject and purpose:` row; an `├─ Evidence ─┤` divider and one `- <item>` row per item (or the `evidence_none_reason` when the list is empty); an `├─ Options ─┤` divider with `Option <k>: <label>` rows and a 4-space-indented description below each (omitted for `free_text`); an `├─ Recommendation (<strength>) ─┤` divider whose body is `Choose Option <k>: <label>. <reason>` for an object recommendation (with no doubled leading verb when `reason` already starts with "Choose") or the `recommendation_absence_reason` for `null` (`strength` shown as `none`); an `├─ Uncertainty ─┤` divider and body only when `uncertainty` is non-empty after stripping; and a bottom border `╰─...─╯`.
    - Box width is the terminal width from `shutil.get_terminal_size` (or `width` when given) clamped to `[72, 120]`, defaulting to 110 when width is unavailable. Every row has the same visible width, measured with `term.visible_width`. Text wraps on word boundaries; a single word longer than the row is split.
    - Before measuring, every interpolated string passes through `term.strip_ansi` and has disallowed control characters removed (the `question_schema` helper from child `26mew-ziv99`).
    - When the header does not fit, the top border keeps only `Question <N> of <M>` and the remaining `Set: ... ID: ... QID: ...` text goes on a wrapped line at the top of the body.
    - `affects`, when it has more than one entry, adds the line `Affects <K> items: <set-id>/<id> (<title>), ...` as the first body row.
    - The renderer never prints a `g-<fingerprint>` group id.
  - Execution state: pending
- [ ] E-02 Add styling and fallback rules to `render_question_box` (`95cah-bic45` R-05).
  - Depends on: E-01
  - Expected outcome:
    - Color and bold are decided only by `term.should_color(stream)`. When it is true, `Subject and purpose:` and each `Option <k>:` are bold; borders and labels carry the structure without styling. When it is false, the output contains no ANSI escape.
    - When `stream.encoding` cannot encode `╭─╮│├┤╰╯` (checked with `str.encode` against the stream's encoding, defaulting to `sys.stdout`), borders use ASCII: corners and divider ends `+`, horizontal `-`, vertical `|`.
    - A new `render_answer_hint(*, allow_free_text, timeout)` returns the line printed above `Answer: `: `Enter an option number, type your own decision, or ask for clarification.` (the free-text part omitted when `allow_free_text` is false), plus `This prompt times out after <N>s.` when `timeout` is set. `render_timeout_notice(seconds)` returns `Question prompt timed out after <N>s; the question stays parked. Answer it later with: aw runs answer <run-id>.` (the run id is a parameter).
  - Execution state: pending

### Task group 2: Wire the display paths

- [ ] E-03 Replace `question_inbox.format_question_group_for_terminal` callers with the box renderer in `runner_shared.prompt_for_free_text`, `runner_shared.drain_parked_questions`, and the `aw runs answer` prompt in `run_cli` (`95cah-bic45` R-05).
  - Depends on: E-02
  - Expected outcome:
    - Each path converts a `QuestionGroup` to the v2 dict with `question_inbox.read_question_v2` on its primary member (child `41vow-paz55`), passes `position` and `total` from its loop over groups, and passes `affects` built from the group members and their artifact titles. The printed prompt is the box, then `render_answer_hint(...)`, then `Answer: `.
    - The timeout message printed by `drain_parked_questions` becomes `render_timeout_notice(...)`, and `prompt_for_free_text` prints the same notice when its own timeout expires and no caller prints one (the preflight path), so every timed-out runner prompt says so once.
    - `format_question_group_for_terminal` stays as a thin wrapper that calls `render_question_box` with `position=1, total=1`, so any remaining caller gets the box.
    - A 1-based option number typed by the human is still passed to `question_inbox.write_answer` as a 0-based `choice`.
  - Execution state: pending
- [ ] E-04 Render `aw.question/v2` sections in `question_inbox.write_answers_file` (`95cah-bic45` R-05, offline `answers.md`).
  - Depends on: E-03
  - Expected outcome:
    - Each group section shows the artifact context (Set, ID, title, type, repo-relative path), then `Subject and purpose`, `Evidence`, `Options` (numbered from 1 with descriptions), `Recommendation (<strength>)`, and `Uncertainty` only when present, followed by guidance that the answer may be an option number, free text, or a clarification request.
    - The `<!-- aw:group <group_id> -->` markers and the `Answer:` line format are unchanged, so `question_inbox.ingest_answers_file` reads the file without any change.
  - Execution state: pending
- [ ] E-05 Add behavioral tests in `tests/test_question_render.py` and extend `tests/test_question_drain.py`, `tests/test_question_inbox.py`, and `tests/test_runs_answer.py` (`95cah-bic45` R-05).
  - Depends on: E-04
  - Expected outcome:
    - Renderer tests call `render_question_box` with fake streams and environment patches and assert exact output for: a full `choice` question; a `free_text` question; `recommendation: null`; absent and whitespace-only `uncertainty` (no divider); a grouped question with three members (`Affects 3 items:`); a 72-column width with a long run-scoped `QID` (header overflow, borders aligned); ANSI-injected text (stripped); wide Unicode characters such as CJK text (aligned by `term.visible_width`); `NO_COLOR=1`, `FORCE_COLOR=1`, `TERM=dumb`, and a TTY stream (bold present only when `should_color` is true); an ASCII-only stream encoding (ASCII borders); and "Choose" not doubled.
    - Every renderer test asserts that each output row has the same `term.visible_width`.
    - Drain, `aw runs answer`, and preflight-group tests assert the printed prompt contains the box header and the hint, never contains `[g-`, prints the timeout notice once on expiry, and records option 1 as `choice: 0`.
    - An `answers.md` round-trip test writes the file for v2 questions, fills `Answer:` lines, and asserts `ingest_answers_file` records the answers.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `question_inbox.format_question_group_for_terminal(group)` renders text, options with details, recommendation, uncertainty, and evidence as flat lines, stripping ANSI with `term.strip_ansi`.
- `runner_shared.prompt_for_free_text` builds `"\n[{group_id}] ({n} raiser(s), unblocks {k}):\n..."` around that block and reads with `select.select` and `os.read`. It returns `None` on timeout.
- `runner_shared.drain_parked_questions` builds the same prompt and prints `"[question prompt timed out after {N}s; question remains parked]"` when its timeout expires. The preflight path in `runner_shared` calls `prompt_for_free_text(g, timeout=q_timeout)` and prints no notice of its own.
- `run_cli` prints `format_question_group_for_terminal(g)` for `aw runs answer`.
- `question_inbox.write_answers_file` writes `answers.md` with `<!-- aw:group ... -->` markers that `question_inbox.ingest_answers_file` parses.
- `term.should_color` is the single color decision (flag, then `NO_COLOR`/`FORCE_COLOR`, then TTY and `TERM=dumb`). `term.visible_width` measures display width. `term.strip_ansi` removes escape sequences.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | Three display paths build their own prompt string around the same flat block. | One renderer replaces all three, so they cannot drift. |
| F-2 | The preflight path does not print a timeout notice; only the drain does. | E-03 makes every timed-out prompt print exactly one notice (backlog `41den-soc33` describes the silent timeout). |
| F-3 | Spec `95cah-bic45` R-05 requires the answer hint to say free text and clarification requests are accepted (backlog `14maq-vav20`). | `render_answer_hint` states this; acting on a clarification request is outside this child. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    G["QuestionGroup"] --> R2["question_inbox.read_question_v2 (primary member)"]
    R2 --> BOX["question_render.render_question_box"]
    TERM["term.should_color / visible_width / strip_ansi"] --> BOX
    BOX --> D["runner_shared.drain_parked_questions"]
    BOX --> P["runner_shared.prompt_for_free_text (preflight groups)"]
    BOX --> A["run_cli: aw runs answer"]
    BOX --> S["aw oq show (child 15dat-bor18)"]
    G --> MD["question_inbox.write_answers_file (answers.md v2 sections)"]
    MD --> ING["question_inbox.ingest_answers_file (unchanged)"]
```

1. Create the renderer and layout (E-01).
2. Add styling, ASCII fallback, hint, and timeout notice (E-02).
3. Route the three terminal paths through it (E-03).
4. Render v2 sections in `answers.md` (E-04).
5. Add the tests (E-05).

## Deferred / out of scope (with reason)

- Treating a clarification request typed at `Answer:` as a rewrite request (rather than an answer) is runner behavior tracked by backlog `14maq-vav20`; spec `95cah-bic45` R-05 requires only the hint.
  - Carrier-Declined: spec `95cah-bic45` R-05 requires the hint line only; the behavior is backlog `14maq-vav20`.
- Preflight collection of `v2` questions from metadata logs is owned by child `38mas-yip75`.
  - Carrier: 38mas-yip75
- `aw oq show` calls this renderer and is owned by child `15dat-bor18`.
  - Carrier: 15dat-bor18

## Scope check

- Over-scope: none.
- Under-scope: none. Every layout and fallback rule of spec `95cah-bic45` R-05 and all runner display paths that exist before child `15dat-bor18` are covered.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q tests/test_question_render.py tests/test_question_drain.py tests/test_question_inbox.py tests/test_runs_answer.py tests/test_question_preflight.py`
- `python3 -m mypy agent_workflows/question_render.py agent_workflows/question_inbox.py agent_workflows/run_cli.py`
- `python3 -m pytest` (core tier)

## Spec / documentation sync

N/A. This child implements spec `95cah-bic45` R-05 as written.

## Open questions

### OQ-01: Should the box go to stdout or stderr?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: To the stream each path already uses. `prompt_for_free_text` and `drain_parked_questions` print prompts to stderr so stdout stays clean for machine output; `aw runs answer` prints through `run_cli._print_human`. The renderer returns a string and takes the target `stream` only to decide color and encoding. RESOLVED 2026-12-06 by evidence: `runner_shared.prompt_for_free_text` (prints to `stream_err`) and `run_cli._print_human`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Covers `95cah-bic45` AC-04 (layout). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_render.py` output showing passing tests for the full `choice` layout, `free_text`, `recommendation: null`, omitted uncertainty, `Affects 3 items:`, 72-column header overflow with a long `QID`, ANSI-injected text, and CJK text, each asserting equal `term.visible_width` on every row. Paste one rendered box from a test (printed with `-s`) so a reviewer can see the layout.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Covers `95cah-bic45` AC-04 (color and encoding). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_render.py` output showing passing tests that bold escapes appear only when `term.should_color` is true (TTY stream, and `FORCE_COLOR=1`), that no ANSI escape appears under `NO_COLOR=1`, `TERM=dumb`, and a non-TTY stream, that an ASCII-only stream encoding produces `+`, `-`, and `|` borders, and that `render_answer_hint` and `render_timeout_notice` return the exact texts in E-02.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Covers `95cah-bic45` AC-04 (runner drain and preflight paths). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_drain.py tests/test_question_preflight.py tests/test_runs_answer.py` output showing passing tests that the drain prompt, a preflight group prompt, and the `aw runs answer` prompt each contain `Question 1 of` and `QID:`, never contain `[g-`, end with the hint and `Answer: `, print the timeout notice exactly once on expiry (drain and preflight), and record option 1 as `choice: 0`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Covers `95cah-bic45` AC-04 (`answers.md`). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_inbox.py` output showing a passing round-trip test: `write_answers_file` on a run with v2 questions writes the labeled sections and `<!-- aw:group ... -->` markers, and `ingest_answers_file` records the filled answers. Paste the generated `answers.md` text for one group.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Covers `95cah-bic45` AC-04 (whole child). Paste the actual output of the Required tests pytest command with its `N passed` line, naming the passing tests for the renderer (E-01, E-02), the terminal paths (E-03), and `answers.md` (E-04). Paste `python3 -m mypy` on `question_render.py`, `question_inbox.py`, and `run_cli.py` exiting 0 and the core-tier `python3 -m pytest` summary line.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval and after child `41vow-paz55` reaches `executed` (`item_dependencies: executed:41vow-paz55`). Scope fence (declared in `.aw/records/meta/41yev-hew25.jsonl`): `agent_workflows/question_render.py`, `agent_workflows/question_inbox.py`, `agent_workflows/runner_shared.py`, `agent_workflows/run_cli.py`, `tests/test_question_render.py`, `tests/test_question_drain.py`, `tests/test_question_inbox.py`, `tests/test_runs_answer.py`, `tests/test_question_preflight.py`; justify any edit outside these paths with `--scope-reason` at finalize. Hard-MUST honesty rule: paste the actual command output for every test and type-check claimed in the `V-*` items; never claim success you did not run. Commit only scoped changes with `aw commit 41yev-hew25 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 41yev-hew25 --actor <agent/model> --message <summary> --apply` after every validation item passes.
