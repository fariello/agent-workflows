---
id: 96yeb-box15
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/96yeb-box15.jsonl; use `aw show 96yeb-box15`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix off-by-one --choice indexing in aw runs answer

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix the off-by-one bug in `agent_workflows/run_cli.py::_run_answer` where `aw runs answer --choice N` passes the user's 1-based option number directly to `agent_workflows/question_inbox.py::write_group_answer` and `agent_workflows/question_inbox.py::write_answer`, which expect a 0-based index into `opt_labels`. This Implementation Plan Document (IPD) implements graduated backlog item `69toq-vaf16` by converting `--choice` from 1-based to 0-based at the Command-Line Interface (CLI) boundary, formatting out-of-range CLI rejection messages in 1-based terms, clarifying `--choice` help text and writer docstrings, and updating and expanding behavioral tests in `tests/test_runs_answer.py`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Convert 1-based --choice to 0-based index and format CLI rejection reasons

- [x] E-01 In `agent_workflows/run_cli.py`, add module-level regex `_OUTSIDE_OPTIONS_RE` and helper `_format_cli_choice_reason(reason: str, choice_flag: Optional[int]) -> str`. In `_run_answer`, compute `choice_idx = (choice_flag - 1) if choice_flag is not None else None` and pass `choice=choice_idx` to both `question_inbox.write_group_answer` and `question_inbox.write_answer`. Format out-of-range choice rejection reasons through `_format_cli_choice_reason` for both human output and `--agent`/`--json` payloads, deduplicating identical group refusal reasons with `list(dict.fromkeys(...))`.
  - Depends on: none
  - Expected outcome: Passing `--choice 1` to `aw runs answer` (for `<question_id>` or `--group <group_id>`) passes `choice=0` to the question inbox writer and records Option 1 (`opt_labels[0]`). Passing `--choice 2` passes `choice=1` and records Option 2 (`opt_labels[1]`). Passing `--choice 0`, negative values, or values above the option count passes an out-of-range 0-based index to the writer, exits `1`, and displays the user-supplied 1-based `--choice` value with valid range `1..N` (or `question has no options; count: 0` when `N == 0`). Both `python3 -m ruff check --select F agent_workflows/run_cli.py` and `python3 -m mypy agent_workflows/run_cli.py` exit `0`.
  - Execution state: performed

### Task group 2: Clarify CLI help text and question inbox writer docstrings

- [x] E-02 In `agent_workflows/cli.py::_build_parser_impl`, update the `--choice` argument `help` text on `_runs_answer_mode` (`aw runs answer`) from `"Option number to select."` to `"1-based option number to select (1 selects Option 1)."`. In `agent_workflows/question_inbox.py`, update the docstrings of `write_answer` and `write_group_answer` to state explicitly that `choice` is a 0-based index into `opt_labels` and that callers accepting 1-based user input must subtract `1`.
  - Depends on: none
  - Expected outcome: `aw runs answer --help` states that `--choice` is a 1-based option number where `1` selects Option 1 alongside the existing `--choice 1` example. The `write_answer` and `write_group_answer` docstrings document the 0-based `choice` contract without changing runtime behavior. Both `python3 -m ruff check --select F agent_workflows/cli.py agent_workflows/question_inbox.py` and `python3 -m mypy agent_workflows/cli.py agent_workflows/question_inbox.py` exit `0`.
  - Execution state: performed

### Task group 3: Update existing CLI tests and add 1-based regression coverage

- [x] E-03 In `tests/test_runs_answer.py`, update all existing `aw runs answer ... --choice` invocations from 0-based values (`"0"`, `"1"`) to 1-based values (`"1"`, `"2"`), assert recorded `answer` labels alongside stored 0-based `choice` indices, and verify `aw runs answer --help` states 1-based `--choice`. Add behavioral regression tests covering four areas: (a) single-question `--choice 1` and `--choice 2` recording Option 1 (`choice == 0`) and Option 2 (`choice == 1`), including `--replace`, human, `--agent`, and `--json` modes; (b) `--group` `--choice 1` and `--choice 2` (including `--replace`, human, and `--agent` modes) recording the matching Option 1 and Option 2 labels across all group members; (c) out-of-range `--choice 0`, `--choice -1`, `--choice 3`, and `--choice 99` on a 2-option question rejecting with exit `1`, creating no answer file, and reporting the user-supplied `--choice` number and valid `1..2` range in both human and `--agent`/`--json` outputs (single-question and `--group`); and (d) `--choice 1` on a zero-option question rejecting with exit `1` and reporting `question has no options; count: 0`.
  - Depends on: E-01, E-02
  - Expected outcome: Every existing and new test in `tests/test_runs_answer.py` passes via `python3 -m pytest tests/test_runs_answer.py`, asserting only on observable CLI outputs, exit codes, answer files, and ledger events (zero source-inspection or code-pinning assertions); `python3 -m ruff check --select F tests/test_runs_answer.py` exits `0`.
  - Execution state: performed

### Task group 4: Verify across static checks, test suites, and repository integrity gates

- [x] E-04 Run static checks (`python3 -m ruff check --select F agent_workflows/run_cli.py agent_workflows/cli.py agent_workflows/question_inbox.py tests/test_runs_answer.py` and `python3 -m mypy agent_workflows/run_cli.py agent_workflows/cli.py agent_workflows/question_inbox.py`), run targeted pytest suites (`python3 -m pytest tests/test_runs_answer.py tests/test_question_inbox.py tests/test_question_drain.py tests/test_question_resume.py`), run bare `python3 -m pytest` (corroborating with `aw suite` if the core-tier wall-time budget triggers under host load), and run `aw check meta`, `aw check release-gates`, and `aw sanitize --agent`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `ruff`, `mypy`, targeted pytest suites, bare `python3 -m pytest` (or `aw suite` corroboration with zero test failures), `aw check meta`, `aw check release-gates`, and `aw sanitize --agent` all exit `0` with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Specification `21bis-mex58` (`midrun-question-surfacing.spec.md`, R9.2 and R9.5) establishes `agent_workflows/question_inbox.py::write_answer` as the sole writer for `answers/<qid>.json` and `aw runs answer` as the reference CLI adapter supporting `--choice N` for both `<question_id>` and `--group <group_id>`.
- `agent_workflows/question_inbox.py::write_answer` validates `0 <= choice < len(opt_labels)`, resolves `effective_answer = opt_labels[choice]`, and writes the 0-based `choice` integer to `answers/<qid>.json`. `agent_workflows/question_inbox.py::write_group_answer` forwards `choice` unchanged to `write_answer` for each group member.
- Every other user-facing answer input surface already translates 1-based displayed options to 0-based `choice` indices before calling the inbox writer:
  - Interactive `aw runs answer` in `agent_workflows/run_cli.py::_run_answer` maps `1 <= val_int <= len(options)` to `selected_choice = val_int - 1`.
  - Offline `answers.md` ingestion in `agent_workflows/question_inbox.py::ingest_answers_file` maps `1 <= val_int <= len(group.options)` to `selected_choice = val_int - 1`.
  - Interactive run-conclusion drain in `agent_workflows/runner_shared.py::drain_parked_questions` maps `1 <= val_int <= len(g.options)` to `selected_choice = val_int - 1`.
  - Telegram notifications in `agent_workflows/notify/telegram.py` display options numbered from `1` (`enumerate(q.options, start=1)`) and store 0-based `option=idx` (`enumerate(q.options)`) in the routing registry read by `agent_workflows/notify/core.py::apply_inbound`.
- `aw runs answer` is the only CLI verb in `agent_workflows/cli.py::_build_parser_impl` that defines `--choice`. Its epilog already shows `aw runs answer <run-id> <qid> --choice 1`.
- `docs/cli-output-contract.md`, `agent_workflows/cli.py::_build_parser_impl`, and `agent_workflows/run_cli.py::_run_answer` define `aw runs answer` exit codes as: `0` for recorded or questions listed, `1` for nothing open, already answered, or writer refusal (including out-of-range `--choice`), and `2` for usage error, unknown run, unknown group, or malformed/unknown `question_id`.
- Bare `python3 -m pytest` is the required full test invocation (never pass `-n0`, an extra `-q`, or `-p no:randomly`). Tests must assert observable behavior and outcomes, never source text (`inspect`, `ast`, regex, or line counts).
- Code citations use repository-relative paths and symbol names (`path::Symbol`), without standalone line numbers (`IPD-C801`).

## Findings

| Finding | Location | Evidence | Impact |
| --- | --- | --- | --- |
| `--choice` passes 1-based user input verbatim to 0-based inbox writers. | `agent_workflows/run_cli.py::_run_answer`, `agent_workflows/question_inbox.py::write_group_answer`, `agent_workflows/question_inbox.py::write_answer` | `_run_answer` reads `choice_flag = getattr(args, "choice", None)` and forwards `choice=choice_flag` to `write_group_answer` and `write_answer`, which validate `0 <= choice < len(opt_labels)` and index `opt_labels[choice]`. Observed during the live `aw oc run` clarification trial in plan `80pih-beh89` and confirmed in source. | Passing `--choice 1` on a two-option question silently records Option 2 (`opt_labels[1]`) instead of Option 1 (`opt_labels[0]`), delivering the wrong human decision to the resumed worker. |
| Raw writer out-of-range message exposes the internal 0-based index after subtracting `1`. | `agent_workflows/question_inbox.py::write_answer`, `agent_workflows/run_cli.py::_run_answer` | `write_answer` emits `f"choice index {choice} outside options (count: {len(opt_labels)})"`. After converting `choice_idx = choice_flag - 1`, `--choice 0` would report `choice index -1` and `--choice 3` on a 2-option question would report `choice index 2`. | Users who pass an invalid 1-based option number see an off-by-one index in CLI human and `--agent`/`--json` error output unless `_run_answer` formats the message in 1-based CLI terms. |
| CLI `--choice` help text omits 1-based indexing explicitly, and writer docstrings omit 0-based indexing. | `agent_workflows/cli.py::_build_parser_impl` (`_runs_answer_mode`), `agent_workflows/question_inbox.py::write_answer`, `agent_workflows/question_inbox.py::write_group_answer` | `cli.py` defines `help="Option number to select."` while the epilog gives `--choice 1`; `write_answer` docstring says `- choice valid within question options` without stating 0-based indexing. | Ambiguous documentation invites repeated off-by-one mistakes by CLI users and future contributors. |
| Existing CLI tests in `tests/test_runs_answer.py` pass 0-based `--choice` values. | `tests/test_runs_answer.py` (`test_runs_answer_interactive_eof_preserves_earlier`, `test_runs_answer_non_interactive_and_agent`, `test_live_run_questions_and_answer_with_barrier`, `test_runs_answer_cli_replace_single_question`, `test_runs_answer_cli_group_and_replace`) | Existing tests pass `"--choice", "0"` to select Option 1 and `"--choice", "1"` to select Option 2, masking the mismatch against the 1-based display and `--help` example. | Those tests fail once `--choice` is fixed to 1-based unless updated to pass 1-based option numbers and assert the recorded option labels. |

## Proposed changes (ordered, validatable)

### 1. Convert 1-based `--choice` and format 1-based out-of-range messages in `agent_workflows/run_cli.py` (`E-01`)

Add a module-level compiled regex and formatter helper immediately above `_run_answer` in `agent_workflows/run_cli.py`:

```python
_OUTSIDE_OPTIONS_RE = re.compile(
    r"^choice index -?\d+ outside options \(count: (\d+)\)$"
)


def _format_cli_choice_reason(reason: str, choice_flag: Optional[int]) -> str:
    """Translate write_answer's 0-based out-of-range choice reason to 1-based CLI terms."""
    if choice_flag is None or not reason:
        return reason
    match = _OUTSIDE_OPTIONS_RE.match(reason)
    if match is None:
        return reason
    count = int(match.group(1))
    if count == 0:
        return (
            f"--choice {choice_flag} is outside options "
            "(question has no options; count: 0)"
        )
    return (
        f"--choice {choice_flag} is outside options "
        f"(valid range: 1..{count}; options are 1-based)"
    )
```

In `agent_workflows/run_cli.py::_run_answer`:

1. Compute the 0-based writer index explicitly using `is not None` (never truthiness, so `--choice 0` converts to `-1` rather than `None`):
   ```python
   choice_idx: Optional[int] = (choice_flag - 1) if choice_flag is not None else None
   ```
2. In the `--group` write branch (`if (ans_flag is not None or choice_flag is not None) and group_arg:`):
   - Pass `choice=choice_idx` to `question_inbox.write_group_answer`.
   - Format `display_reason = _format_cli_choice_reason(res.reason, choice_flag)`.
   - Format and deduplicate group refusal reasons while preserving order:
     ```python
     refusal_reasons = list(
         dict.fromkeys(
             _format_cli_choice_reason(r, choice_flag) for r in res.refused_reasons
         )
     )
     if not refusal_reasons and res.rejected and display_reason:
         refusal_reasons.append(display_reason)
     ```
   - Use `display_reason` for `answer["reason"]` in `_emit_answer_record` and as the fallback in human output (`"; ".join(refusal_reasons) or display_reason or "rejected"`).
   - Keep exit codes unchanged: `0` when `res.recorded`, `1` when `res.already`, `2` when `"unknown group"` appears in refusal reasons or `display_reason`, and `1` for all other refusals (including out-of-range `--choice`).
3. In the single-question write branch (`if ans_flag is not None or choice_flag is not None:`):
   - Pass `choice=choice_idx` to `question_inbox.write_answer`.
   - Format `display_reason = _format_cli_choice_reason(res_single.reason, choice_flag)`.
   - Use `display_reason` for `answer["reason"]` in `_emit_answer_record` and for `_print_human(display_reason)` when `res_single.status` is `"rejected"`.
   - Keep exit codes unchanged: `0` for `"recorded"`, `1` for `"already"`, `2` for `"malformed question_id"` or `"unknown question_id"`, and `1` for all other rejections (including out-of-range `--choice`).

```mermaid
flowchart TD
    A["CLI receives aw runs answer with --choice N"] --> B["Convert choice_idx = choice_flag - 1"]
    B --> C{"--group provided?"}
    C -->|Yes| D["Call question_inbox.write_group_answer with choice=choice_idx"]
    C -->|No| E["Call question_inbox.write_answer with choice=choice_idx"]
    D --> F{"Writer status"}
    E --> F
    F -->|recorded| G["Exit 0; recorded opt_labels[choice_idx] with 0-based choice_idx"]
    F -->|already| H["Exit 1; already answered"]
    F -->|rejected: malformed/unknown id or group| I["Exit 2; return writer reason unchanged"]
    F -->|rejected: outside options| J["Format 1-based CLI reason via _format_cli_choice_reason"]
    J --> K["Exit 1; emit 1-based reason in human or --agent/--json output"]
    F -->|rejected: other writer refusal| L["Exit 1; return writer reason unchanged"]
```

### 2. Clarify CLI help text and writer docstrings (`E-02`)

1. In `agent_workflows/cli.py::_build_parser_impl`, update `_runs_answer_mode.add_argument("--choice", ...)` `help` text to:
   `"1-based option number to select (1 selects Option 1)."`
   Leave the existing `--choice 1` epilog example and `type=int` unchanged.
2. In `agent_workflows/question_inbox.py::write_answer`, update the docstring bullet `- choice valid within question options` to state that `choice` is a 0-based index into `opt_labels` and that callers accepting 1-based user input must subtract `1`.
3. In `agent_workflows/question_inbox.py::write_group_answer`, add a docstring note stating that `choice` is a 0-based index passed through to `write_answer` and that callers accepting 1-based user input must subtract `1`.

### 3. Update existing tests and add behavioral regression tests in `tests/test_runs_answer.py` (`E-03`)

1. In `test_runs_answer_help`: assert that `aw runs answer --help` mentions `1-based` and `--choice 1`.
2. In `test_runs_answer_interactive_eof_preserves_earlier`: update the repeat CLI call on `qid1` from `"--choice", "0"` to `"--choice", "1"` so it tests `"already answered"` with a valid 1-based option number.
3. In `test_runs_answer_non_interactive_and_agent`:
   - Update the initial `--agent` call on `qid_choice` (`options: ["Staging", "Prod"]`) from `"--choice", "0"` to `"--choice", "1"` and assert on disk that `answers/<qid_choice>.json` records `"answer": "Staging"` and `"choice": 0`.
   - Update both repeat calls on `qid_choice` (human and `--agent`) from `"--choice", "0"` to `"--choice", "1"`.
   - On `qid_choice2` (`options: ["A", "B"]`):
     - Keep `"--choice", "99"` and assert exit `1`, `"--choice 99 is outside options"` and `"1..2"` in stdout, `"98"` not in stdout, and no answer file created.
     - Add out-of-range checks for `"--choice", "0"`, `"--choice", "-1"`, and `"--choice", "3"` (covering human, `--agent`, and `--json`), asserting exit `1`, valid `aw.agent/v1` envelope under `--agent`, `"valid range: 1..2"`, and no answer file created.
     - Verify `"--choice", "2", "--json"` exits `0`, emits JSON with `answer.status == "recorded"` and `answer.question_id == qid_choice2`, and records `"answer": "B"` and `"choice": 1` on disk.
   - Add a zero-option open question (`options: None`) and verify `"--choice", "1"` exits `1`, reports `"--choice 1 is outside options (question has no options; count: 0)"`, and writes no answer file.
   - Update the malformed-qid and unknown-qid checks from `"--choice", "0"` to `"--choice", "1"` (preserving exit `2` assertions).
4. In `test_live_run_questions_and_answer_with_barrier`: update `"--choice", "0"` to `"--choice", "1"` and assert that `answers/<qid>.json` records `"choice": 0` and `"answer": "Approve"`.
5. In `test_runs_answer_cli_replace_single_question` (`options: ["Canary", "Full"]`):
   - Update step 1 from `"--choice", "0"` to `"--choice", "1"` (still asserting `answer == "Canary"` and `choice == 0`).
   - Update step 4 from `"--choice", "1", "--replace"` to `"--choice", "2", "--replace"` (still asserting `answer == "Full"` and `choice == 1`, and keeping the `answer-replaced` audit assertions).
6. In `test_runs_answer_cli_group_and_replace` (`options: ["Weekend", "Weekday"]`):
   - Before recording a valid answer, verify `--group <group_id> --choice 0` (human) and `--group <group_id> --choice 3 --agent` both exit `1`, report `"valid range: 1..2"` (with no duplicated semicolon-joined reason in human output and valid `aw.agent/v1` record under `--agent`), and create no answer files.
   - Update step 1 from `"--choice", "0"` to `"--choice", "1"` and assert both member answer files (`01-grp001-a1-q-shared`, `02-grp002-a1-q-shared`) record `"answer": "Weekend"` and `"choice": 0`.
   - Update step 2 repeat check from `"--choice", "1", "--agent"` to `"--choice", "2", "--agent"` (still verifying `status == "already"` and `already_count == 2`).
   - After step 3 (`--answer "Next Tuesday" --replace --agent`), add a `--group <group_id> --choice 2 --replace --agent` check verifying `status == "recorded"`, `recorded_count == 2`, and that both member answer files update to `"answer": "Weekday"` and `"choice": 1`.

### 4. Verification pass (`E-04`)

Run `ruff`, `mypy`, targeted pytest suites, bare `python3 -m pytest` (with `aw suite` corroboration if host-load wall-time budget triggers), `aw check meta`, `aw check release-gates`, and `aw sanitize --agent`.

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Every declared path in `Scope-Paths` (`agent_workflows/run_cli.py`, `agent_workflows/cli.py`, `agent_workflows/question_inbox.py`, `tests/test_runs_answer.py`) is directly required to convert `--choice` at the CLI boundary, clarify CLI help and writer docstrings, and update and expand CLI regression tests. The internal 0-based storage contract of `question_inbox.write_answer`, `question_inbox.write_group_answer`, and `answers/<qid>.json` remains deliberately unchanged (see `OQ-01`).
- Under-scope: none. A repository-wide search for `"--choice"`, `write_answer`, `write_group_answer`, and `choice=` confirmed that `agent_workflows/cli.py` defines `--choice` only on `aw runs answer`, `agent_workflows/run_cli.py::_run_answer` is the only caller passing 1-based input verbatim to `write_answer`/`write_group_answer`, and all other surfaces (interactive `aw runs answer`, `answers.md` ingestion, interactive drain, and Telegram buttons) already pass 0-based indices.

## Required tests / validation

- Lint check on modified files: `python3 -m ruff check --select F agent_workflows/run_cli.py agent_workflows/cli.py agent_workflows/question_inbox.py tests/test_runs_answer.py` (expect exit `0`, `All checks passed!`).
- Static type check on modified source modules: `python3 -m mypy agent_workflows/run_cli.py agent_workflows/cli.py agent_workflows/question_inbox.py` (expect exit `0`).
- Targeted behavioral test suites: `python3 -m pytest tests/test_runs_answer.py tests/test_question_inbox.py tests/test_question_drain.py tests/test_question_resume.py` (expect exit `0`).
- Full repository test suite (bare invocation): `python3 -m pytest` (expect exit `0`; if exit `1` occurs solely from `conftest.py`'s core-tier wall-time budget under host load, corroborate with `aw suite` exit `0` and paste both summaries).
- Metadata, release-gate, and leak checks: `aw check meta` (expect exit `0`), `aw check release-gates` (expect exit `0`), and `aw sanitize --agent` (expect exit `0`, `findings: 0`).

## Spec / documentation sync

- N/A. Specification `21bis-mex58` R9.5 specifies `aw runs answer <run-id> <question_id> --choice N` without hard-coding 0-based indexing, `agent_workflows/cli.py` already shows `--choice 1` in its epilog example, and `docs/` contains no 0-based `--choice` documentation. Updating the `--choice` flag help string in `agent_workflows/cli.py` and the writer docstrings in `agent_workflows/question_inbox.py` (`E-02`) brings all user-facing and internal documentation into alignment.

## Open questions

### OQ-01: Should `agent_workflows/question_inbox.py::write_answer` and `agent_workflows/question_inbox.py::write_group_answer` keep 0-based `choice` indexing while `agent_workflows/run_cli.py::_run_answer` converts 1-based `--choice` to 0-based?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. Verified directly in repository source and tests: interactive `aw runs answer` (`agent_workflows/run_cli.py::_run_answer`), `answers.md` ingestion (`agent_workflows/question_inbox.py::ingest_answers_file`), interactive drain (`agent_workflows/runner_shared.py::drain_parked_questions`), and Telegram buttons (`agent_workflows/notify/telegram.py` + `agent_workflows/notify/core.py::apply_inbound`) all convert 1-based displayed options to 0-based indices before calling `write_group_answer`/`write_answer`, and tests across `tests/test_question_inbox.py`, `tests/test_question_drain.py`, `tests/test_question_resume.py`, `tests/test_notify_*.py`, and `tests/test_runs_answer.py` assert that Option 1 stores `"choice": 0` in `answers/<qid>.json`. Converting `choice_flag - 1` in `_run_answer` fixes the single mismatched adapter without breaking any other channel or stored answer schema. Recommendation strength: very strong.

### OQ-02: Should `--choice 0` and negative values exit `1` (writer rejection with 1-based range message) rather than exit `2` (usage error)?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. Passing `choice_idx = choice_flag - 1` through to `agent_workflows/question_inbox.py::write_answer` and `agent_workflows/question_inbox.py::write_group_answer` keeps all out-of-range option numbers (`0`, negative values, and values above `len(opt_labels)`) on one uniform path: exit `1`, identical `events.jsonl` and `answers/<qid>.rejected.jsonl` audit logging, identical `--agent`/`--json` `answer.status == "rejected"` shape matching `docs/cli-output-contract.md`, and unchanged exit `2` precedence for malformed or unknown `question_id` and unknown `group_id`. Formatting the CLI-facing reason through `_format_cli_choice_reason` ensures the user always sees their supplied `--choice` value and the valid `1..N` range (never internal `-1` or `N - 1`). Recommendation strength: strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/run_cli.py` showing `_OUTSIDE_OPTIONS_RE`, `_format_cli_choice_reason`, `choice_idx = (choice_flag - 1) if choice_flag is not None else None`, `choice=choice_idx` passed to both `write_group_answer` and `write_answer`, and formatted rejection reasons in both human and `--agent`/`--json` outputs, together with the passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/run_cli.py` and `python3 -m mypy agent_workflows/run_cli.py`.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/run_cli.py b/agent_workflows/run_cli.py
    index 5b634191f..dc7033203 100644
    --- a/agent_workflows/run_cli.py
    +++ b/agent_workflows/run_cli.py
    @@ -393,6 +393,30 @@ def _emit_answer_record(
         return exit_code


    +_OUTSIDE_OPTIONS_RE = re.compile(
    +    r"^choice index -?\d+ outside options \(count: (\d+)\)$"
    +)
    +
    +
    +def _format_cli_choice_reason(reason: str, choice_flag: Optional[int]) -> str:
    +    """Translate write_answer's 0-based out-of-range choice reason to 1-based CLI terms."""
    +    if choice_flag is None or not reason:
    +        return reason
    +    match = _OUTSIDE_OPTIONS_RE.match(reason)
    +    if match is None:
    +        return reason
    +    count = int(match.group(1))
    +    if count == 0:
    +        return (
    +            f"--choice {choice_flag} is outside options "
    +            "(question has no options; count: 0)"
    +        )
    +    return (
    +        f"--choice {choice_flag} is outside options "
    +        f"(valid range: 1..{count}; options are 1-based)"
    +    )
    +
    +
     def _run_answer(args: argparse.Namespace) -> int:
         """Answer open questions for a live or finished run. Spec 21bis-mex58 R9.5, R4a.2, R4."""
         from agent_workflows import question_inbox, run_viewer, runner_shared, term
    @@ -403,6 +427,7 @@ def _run_answer(args: argparse.Namespace) -> int:
         group_arg = getattr(args, "group", None)
         ans_flag = getattr(args, "answer", None)
         choice_flag = getattr(args, "choice", None)
    +    choice_idx: Optional[int] = (choice_flag - 1) if choice_flag is not None else None
         replace_flag = bool(getattr(args, "replace", False))
         is_machine = _machine(args)

    @@ -450,15 +475,20 @@ def _run_answer(args: argparse.Namespace) -> int:
                 state,
                 group_arg,
                 answer=ans_flag,
    -            choice=choice_flag,
    +            choice=choice_idx,
                 channel="cli",
                 sender=getpass.getuser(),
                 actor="human",
                 replace=replace_flag,
             )
    -        refusal_reasons = list(res.refused_reasons)
    -        if not refusal_reasons and res.rejected and res.reason:
    -            refusal_reasons.append(res.reason)
    +        display_reason = _format_cli_choice_reason(res.reason, choice_flag)
    +        refusal_reasons = list(
    +            dict.fromkeys(
    +                _format_cli_choice_reason(r, choice_flag) for r in res.refused_reasons
    +            )
    +        )
    +        if not refusal_reasons and res.rejected and display_reason:
    +            refusal_reasons.append(display_reason)

             if res.recorded:
                 exit_code = 0
    @@ -466,7 +496,7 @@ def _run_answer(args: argparse.Namespace) -> int:
                 exit_code = 1
             else:
                 if any("unknown group" in r for r in refusal_reasons) or (
    -                "unknown group" in (res.reason or "")
    +                "unknown group" in (display_reason or "")
                 ):
                     exit_code = 2
                 else:
    @@ -480,7 +510,7 @@ def _run_answer(args: argparse.Namespace) -> int:
                         "run_id": run_dir.name,
                         "group_id": group_arg,
                         "status": res.status,
    -                    "reason": res.reason,
    +                    "reason": display_reason,
                         "recorded_count": res.recorded_count,
                         "already_count": res.already_count,
                         "refused_count": res.refused_count,
    @@ -491,7 +521,7 @@ def _run_answer(args: argparse.Namespace) -> int:
             elif res.already:
                 _print_human("already answered")
             else:
    -            _print_human("; ".join(refusal_reasons) or res.reason or "rejected")
    +            _print_human("; ".join(refusal_reasons) or display_reason or "rejected")
             return exit_code

         # If --answer or --choice is given with qid_arg: write single answer
    @@ -502,12 +532,13 @@ def _run_answer(args: argparse.Namespace) -> int:
                 run_dir,
                 qid_arg,
                 answer=ans_flag,
    -            choice=choice_flag,
    +            choice=choice_idx,
                 channel="cli",
                 sender=getpass.getuser(),
                 actor="human",
                 replace=replace_flag,
             )
    +        display_reason = _format_cli_choice_reason(res_single.reason, choice_flag)
             if res_single.status == "recorded":
                 exit_code = 0
             elif res_single.status == "already":
    @@ -529,7 +560,7 @@ def _run_answer(args: argparse.Namespace) -> int:
                         "run_id": run_dir.name,
                         "question_id": qid_arg,
                         "status": res_single.status,
    -                    "reason": res_single.reason,
    +                    "reason": display_reason,
                     },
                 )
             if res_single.status == "recorded":
    @@ -537,7 +568,7 @@ def _run_answer(args: argparse.Namespace) -> int:
             elif res_single.status == "already":
                 _print_human("already answered")
             else:
    -            _print_human(res_single.reason)
    +            _print_human(display_reason)
             return exit_code
    ```
    Static checks (exit 0):
    ```text
    $ python3 -m ruff check --select F agent_workflows/run_cli.py
    All checks passed!
    $ python3 -m mypy agent_workflows/run_cli.py
    Success: no issues found in 1 source file
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/cli.py agent_workflows/question_inbox.py` showing the updated 1-based `--choice` help string in `agent_workflows/cli.py` and the 0-based `choice` docstring notes in `write_answer` and `write_group_answer`, together with the passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/cli.py agent_workflows/question_inbox.py` and `python3 -m mypy agent_workflows/cli.py agent_workflows/question_inbox.py`.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/cli.py b/agent_workflows/cli.py
    index c48f0683a..4fa76bbf5 100644
    --- a/agent_workflows/cli.py
    +++ b/agent_workflows/cli.py
    @@ -4862,7 +4862,7 @@ def _build_parser_impl(_only_cmd: Optional[str] = None) -> argparse.ArgumentPars
             "--choice",
             type=int,
             default=None,
    -        help="Option number to select.",
    +        help="1-based option number to select (1 selects Option 1).",
         )

         p_research = sub.add_parser(
    diff --git a/agent_workflows/question_inbox.py b/agent_workflows/question_inbox.py
    index 3353f60c0..7ea8ac777 100644
    --- a/agent_workflows/question_inbox.py
    +++ b/agent_workflows/question_inbox.py
    @@ -1452,7 +1452,7 @@ def write_answer(
         - qid matching QID_RE and residing inside questions/
         - question exists and has status 'open'
         - actor == 'human' (RL-E051)
    -    - choice valid within question options
    +    - choice is a 0-based index into opt_labels (callers accepting 1-based user input must subtract 1)
         - free text permitted only when allow_free_text is true
         - length limits: answer <= 4000, channel/sender <= 200
         - control character rejection (only newline and tab allowed)
    @@ -2489,6 +2489,9 @@ def write_group_answer(
     ) -> GroupAnswerResult:
         """Write an answer to all open questions in a question group (spec 21bis-mex58 R4.2, R9.2, E-02).

    +    ``choice`` is a 0-based index into ``opt_labels`` passed through to ``write_answer``;
    +    callers accepting 1-based user input must subtract 1.
    +
         Under answers/.group.lock:
         - recomputes the group with group_open_questions
         - refuses an unknown group_id
    ```
    Static checks (exit 0):
    ```text
    $ python3 -m ruff check --select F agent_workflows/cli.py agent_workflows/question_inbox.py
    All checks passed!
    $ python3 -m mypy agent_workflows/cli.py agent_workflows/question_inbox.py
    agent_workflows/cli.py:1266: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1391: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1397: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1438: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    Success: no issues found in 2 source files
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `git diff --stat tests/test_runs_answer.py` and the passing outputs (exit `0`) of `python3 -m pytest tests/test_runs_answer.py` and `python3 -m ruff check --select F tests/test_runs_answer.py`, naming the updated and new test functions covering 1-based single-question `--choice`, `--group --choice`, `--replace`, `--agent`/`--json`, out-of-range `0`/`-1`/`3`/`99`, zero-option questions, and `--help`.
  - Observed evidence:
    Updated and expanded behavioral test functions in `tests/test_runs_answer.py`: `test_runs_answer_help` (`--help` 1-based wording and `--choice 1`), `test_runs_answer_interactive_eof_preserves_earlier` (repeat 1-based `--choice 1`), `test_runs_answer_non_interactive_and_agent` (single-question `--choice 1` under `--agent`, `--choice 2` under `--json`, out-of-range `--choice 0`, `-1`, `3`, `99` across human/`--agent`/`--json`, zero-option question `--choice 1` returning `count: 0`, malformed/unknown `qid` exit `2`), `test_live_run_questions_and_answer_with_barrier` (live-run human `--choice 1` recording Option 1 `"Approve"` and `choice == 0`), `test_runs_answer_cli_replace_single_question` (human `--choice 1` and `--choice 2 --replace` recording `"Canary"`/`0` and `"Full"`/`1`), and `test_runs_answer_cli_group_and_replace` (group out-of-range `--choice 0` human with deduplicated reason and `--choice 3 --agent`, group `--choice 1` human, repeat `--choice 2 --agent`, and `--choice 2 --replace --agent` recording `"Weekend"`/`0` and `"Weekday"`/`1` across both group members).
    ```text
    $ git diff --stat tests/test_runs_answer.py
     tests/test_runs_answer.py | 226 ++++++++++++++++++++++++++++++++++++++++++----
     1 file changed, 207 insertions(+), 19 deletions(-)

    $ python3 -m pytest tests/test_runs_answer.py
    ..............                                                           [100%]
    ============================== SLOW TESTS REPORT ===============================
    WARNING: 1 test(s) exceeded 2s and are not listed in tests/slow_allowlist.txt:
        2.24s  tests/test_runs_answer.py::test_runs_answer_and_questions_surface_earlier_exchange_and_linkage
    14 passed in 11.48s

    $ python3 -m ruff check --select F tests/test_runs_answer.py
    All checks passed!
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the exit code and summary output of all verification commands from `## Required tests / validation`: (1) `python3 -m ruff check --select F agent_workflows/run_cli.py agent_workflows/cli.py agent_workflows/question_inbox.py tests/test_runs_answer.py`; (2) `python3 -m mypy agent_workflows/run_cli.py agent_workflows/cli.py agent_workflows/question_inbox.py`; (3) `python3 -m pytest tests/test_runs_answer.py tests/test_question_inbox.py tests/test_question_drain.py tests/test_question_resume.py`; (4) bare `python3 -m pytest` (plus `aw suite` if the core-tier wall-time budget triggers under host load); (5) `aw check meta` and `aw check release-gates`; and (6) `aw sanitize --agent`.
  - Observed evidence:
    ```text
    (1) python3 -m ruff check --select F agent_workflows/run_cli.py agent_workflows/cli.py agent_workflows/question_inbox.py tests/test_runs_answer.py
    exit: 0
    All checks passed!

    (2) python3 -m mypy agent_workflows/run_cli.py agent_workflows/cli.py agent_workflows/question_inbox.py
    exit: 0
    agent_workflows/cli.py:1266: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1391: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1397: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1438: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    Success: no issues found in 3 source files

    (3) python3 -m pytest tests/test_runs_answer.py tests/test_question_inbox.py tests/test_question_drain.py tests/test_question_resume.py
    exit: 0
    84 passed in 18.09s

    (4a) python3 -m pytest (bare core tier)
    exit: 1 (solely from core-tier wall-time budget under host load: 1-minute load average 7.81 on 12 CPUs; zero test failures)
    Core tier wall time: 97.41s exceeded budget of 30.00s.
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4308 passed, 1 skipped, 11 warnings in 97.40s (0:01:37)

    (4b) aw suite (corroboration)
    exit: 0
    Core tier wall time: 74.89s exceeded budget of 30.00s. (Host 1-minute load average: 9.30 on 12 CPUs; AW_CORE_BUDGET_ENFORCE=0)
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4308 passed, 1 skipped, 11 warnings in 74.89s (0:01:14)

    (5a) aw check meta
    exit: 0
    0 metadata drift findings across 3904 record(s)

    (5b) aw check release-gates
    exit: 0
    CONFORMS  85 release-gates checked
    backlog  58   specs  14   plans  12   releases  1
    errors  0   warnings  0   info  0

    (6) aw sanitize --agent
    exit: 0
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11794,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: all open questions (`OQ-01`, `OQ-02`) are resolved and non-blocking.
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/run_cli.py`, `agent_workflows/cli.py`, `agent_workflows/question_inbox.py`, `tests/test_runs_answer.py`). Do not expand scope casually; if execution genuinely requires editing a file outside the fence, document it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with pasted command output before finalization. Never claim a test or static check passed without running it on the final code and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 96yeb-box15 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` or `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 96yeb-box15 --actor <agent/model>` before editing, then run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 96yeb-box15 --actor <agent/model> --message "<summary>" --apply` on completion.
