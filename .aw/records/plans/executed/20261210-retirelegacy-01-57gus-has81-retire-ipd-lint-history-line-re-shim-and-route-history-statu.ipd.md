---
id: 57gus-has81
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/57gus-has81.jsonl; use `aw show 57gus-has81`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Retire ipd_lint._HISTORY_LINE_RE shim and route history status checks through artifact_meta

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

This Implementation Plan Document (IPD) graduates backlog item `67nes-xiw49` (`.aw/records/backlog/graduated/20261124-retirelegacy-01-67nes-xiw49-ipd-lint-history-line-re-survives-as-the-non-regex.backlog.md`). It retires the surviving `agent_workflows/ipd_lint.py::_LegacyHistoryLineMatcher` and `_HISTORY_LINE_RE` compatibility shim (left behind by executed IPD `13cuh-mam42`) by adding a single canonical status-token parser, `history_record_status_token`, to `agent_workflows/artifact_meta.py` and routing `agent_workflows/check_engine.py` and `agent_workflows/ipd_lint.py` history-status checks through `artifact_meta`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Add canonical history status-token helper to artifact_meta

- [x] E-01 Add `history_record_status_token` to `agent_workflows/artifact_meta.py` and add behavioral unit tests in `tests/test_artifact_meta_legacy.py`.
  1. In `agent_workflows/artifact_meta.py`, directly after `is_history_record`, add `def history_record_status_token(line: str) -> Optional[str]:`.
  2. Implement `history_record_status_token` as a pure function with no regex literal:
     - Strip leading and trailing whitespace (`s = line.strip()`).
     - Return `None` unless `len(s) >= 14`, `s.startswith("-")`, and `s[1].isspace()`.
     - Split `s[1:].lstrip()` with `split(None, 2)` and return `None` if fewer than two tokens exist.
     - Validate that the first token (`day`) is a 10-character American Standard Code for Information Interchange (ASCII) `YYYY-MM-DD` date (`len(day) == 10`, `day[4] == "-"`, `day[7] == "-"`, and `day[:4] + day[5:7] + day[8:]` passes `.isascii()` and `.isdigit()`). Return `None` if validation fails.
     - Normalize the second token (`raw_tok`) by stripping trailing `:` characters and lowercasing (`cleaned = raw_tok.rstrip(":").lower()`). Return `cleaned` if non-empty, else `None`.
  3. Add unit tests in `tests/test_artifact_meta_legacy.py` covering valid legacy history lines (tool-authored `"- 2026-11-24 approved (aw ipd set): status set to approved"`, colon-suffixed `"- 2026-11-17 draft: real-record"`, uppercase `"- 2026-11-24 EXECUTED (agent): done"`, bare two-token `"- 2026-11-24 executed"`, and leading/trailing spaces or tabs after `"-"`) and rejection inputs returning `None` (non-bullet lines, missing date, malformed date, fullwidth Unicode digits `"- ２０２６-１１-２４ approved: bad"`, missing status token after date, and colon-only token `"- 2026-11-24 :"`).
  - Depends on: none
  - Expected outcome: `agent_workflows/artifact_meta.py::history_record_status_token` parses valid legacy history bullets into normalized lowercase status tokens and returns `None` for malformed or empty tokens, and all tests in `tests/test_artifact_meta_legacy.py` pass.
  - Execution state: performed

### Task group 2: Move check_engine history-matching helpers onto artifact_meta

- [x] E-02 Update `agent_workflows/check_engine.py::_has_matching_history_row` and `agent_workflows/check_engine.py::_has_matching_history_line` to use `artifact_meta`, and expand outcome tests in `tests/test_history_order.py`.
  1. In `agent_workflows/check_engine.py::_has_matching_history_row`:
     - Replace `from agent_workflows import ipd_lint as _lint` with `from agent_workflows import artifact_meta as _meta`.
     - Normalize `want = status.strip().lower()` and return `False` early when `not history_rows or not want`.
     - Replace `_lint._HISTORY_LINE_RE.match(line.strip())` with `_meta.history_record_status_token(line) == want` when `isinstance(row.get("line"), str)`.
     - Preserve the existing structured event branches unchanged (`op == "transition"` matching `row.get("to")`, and `op == "create"` matching `(row.get("fields") or {}).get("status")`).
  2. In `agent_workflows/check_engine.py::_has_matching_history_line`:
     - Replace `from agent_workflows import ipd_lint as _lint`, `_lint.parse(text)`, and `_lint._HISTORY_LINE_RE.match(...)` with `from agent_workflows import artifact_meta as _meta` and `return _has_matching_history_row([{"line": line_text} for _lineno, line_text in _meta.history_section_lines(text)], status)` when `text` is non-empty (returning `False` when `not text`). Use `artifact_meta.history_section_lines(text)` rather than `artifact_meta.read_text(text).history_events`, because `_history_block` inside `read_text` is not fence-aware and would match fenced `## Workflow history` examples, whereas `history_section_lines` is fence-aware and matches what `ipd_lint.parse(text).history_lines` previously extracted.
     - Update the docstring of `_has_matching_history_line` to state that it extracts unfenced `## Workflow history` bullet lines through `artifact_meta.history_section_lines` and delegates matching to `_has_matching_history_row`.
  3. In `tests/test_history_order.py`:
     - Keep existing assertions in `TestHistoryOrder.test_history_section_bullets_ipd_lint_and_matching_history` (`ce._has_matching_history_line(text, "approved")` is `True` and `ce._has_matching_history_line(text, "executed")` is `False`).
     - Add assertions verifying fenced-code exclusion (`ce._has_matching_history_line(text, "fake")` is `False`, and a document whose only `## Workflow history` heading sits inside a fenced code block returns `False`).
     - Add outcome tests for `check_engine._has_matching_history_row` covering structured `transition` events, structured `create` events, legacy `line` events (including colon-suffixed and mixed-case tokens), non-matching `note` and `same-status` entries, empty `status`, and empty `history_rows`.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/check_engine.py` has zero references to `ipd_lint._HISTORY_LINE_RE`, `_has_matching_history_line` and `_has_matching_history_row` both route through `artifact_meta`, and `tests/test_history_order.py`, `tests/test_check_engine_status_meta.py`, and `tests/test_readers_read_at_gates.py` pass.
  - Execution state: performed

### Task group 3: Retire _LegacyHistoryLineMatcher and _HISTORY_LINE_RE in ipd_lint

- [x] E-03 Route `agent_workflows/ipd_lint.py` history-status checks through `artifact_meta.history_record_status_token`, delete `_history_line_status_token`, `_LegacyHistoryLineMatcher`, and `_HISTORY_LINE_RE`, and assert shim removal in `tests/test_history_order.py`.
  1. In `agent_workflows/ipd_lint.py::check_checkpoint` (inside the `post-transition` check for `status == "executed"`): import `from agent_workflows import artifact_meta as _meta` and replace `_history_line_status_token(line_text)` plus `.rstrip(":").lower() == "executed"` with `_meta.history_record_status_token(line_text) == "executed"`.
  2. In `agent_workflows/ipd_lint.py::_newest_executed_history`: import `from agent_workflows import artifact_meta as _meta` and replace both bare-line `_history_line_status_token(line_text)` checks (in the `history_events` branch and in the `doc.history_lines` fallback branch) with `_meta.history_record_status_token(line_text) == "executed"`. Keep `_HISTORY_ATTRIB_RE` matching and the `("", "")` bare-line return unchanged.
  3. Delete `agent_workflows/ipd_lint.py::_history_line_status_token`, `agent_workflows/ipd_lint.py::_LegacyHistoryLineMatcher`, and `agent_workflows/ipd_lint.py::_HISTORY_LINE_RE`.
  4. In `tests/test_history_order.py`: add an assertion verifying `not hasattr(ipd_lint, "_HISTORY_LINE_RE")` and `not hasattr(ipd_lint, "_LegacyHistoryLineMatcher")` on the imported `ipd_lint` module.
  - Depends on: E-01, E-02
  - Expected outcome: `agent_workflows/ipd_lint.py` no longer defines `_HISTORY_LINE_RE`, `_LegacyHistoryLineMatcher`, or `_history_line_status_token`; all post-transition `executed` checks in `ipd_lint` route through `artifact_meta.history_record_status_token`; and `tests/test_ipd_lint.py`, `tests/test_readers_ipd_lint.py`, and `tests/test_history_order.py` pass.
  - Execution state: performed

### Task group 4: Repository verification, leak scan, and path-scoped commit

- [x] E-04 Verify zero surviving shim references across the codebase, run targeted and full test suites, run `aw ipd lint --all` and `aw sanitize --agent`, and commit the five scoped files via `aw commit 57gus-has81`.
  1. Confirm zero surviving shim references in production code, docs, and tools by running `git grep -n "_HISTORY_LINE_RE\|_LegacyHistoryLineMatcher\|_history_line_status_token" -- agent_workflows/ docs/ tools/` (must exit `1` with no matches), and confirm `git grep -n "_HISTORY_LINE_RE\|_LegacyHistoryLineMatcher\|_history_line_status_token" -- tests/` matches only the negative `not hasattr(ipd_lint, ...)` retirement assertions in `tests/test_history_order.py`.
  2. Run targeted pytest modules: `python3 -m pytest tests/test_artifact_meta_legacy.py tests/test_history_order.py tests/test_check_engine_status_meta.py tests/test_readers_read_at_gates.py tests/test_ipd_lint.py tests/test_readers_ipd_lint.py tests/test_status_set.py -vv`.
  3. Run `aw ipd lint --all` and verify exit `0`.
  4. Run the bare repository test suite: `python3 -m pytest` (must not pass `-n0`, must not pass an extra `-q`, and must not pass `-p no:randomly`).
  5. Run `aw sanitize --agent` and verify `"outcome": "clean"` and `"findings": 0`.
  6. Commit only the five declared `scope_paths` via `aw commit 57gus-has81 -- agent_workflows/artifact_meta.py agent_workflows/check_engine.py agent_workflows/ipd_lint.py tests/test_artifact_meta_legacy.py tests/test_history_order.py`, verify `git show --stat --oneline -1` lists only those five files, and verify `git status --short -- agent_workflows/artifact_meta.py agent_workflows/check_engine.py agent_workflows/ipd_lint.py tests/test_artifact_meta_legacy.py tests/test_history_order.py` is empty (without touching the in-progress plan file or any un-owned edits in a shared checkout).
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Zero shim symbols remain in `agent_workflows/`, `docs/`, or `tools/` (and `tests/` contains only the negative retirement assertions in `tests/test_history_order.py`), targeted and bare full pytest runs pass with zero failures, `aw ipd lint --all` exits `0`, `aw sanitize --agent` reports clean, and only the five declared files are committed via `aw commit 57gus-has81`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Specification `45xew-rij49` C5 establishes `agent_workflows/artifact_meta.py` as the single owner of metadata and `## Workflow history` parsing grammar. Existing public helpers in `agent_workflows/artifact_meta.py` include `history_records`, `split_history_section`, `history_record_blocks`, `history_section_lines`, `history_record_date`, `is_history_record`, `read_text`, and `history`.
- `agent_workflows/artifact_meta.py::history_section_lines` is the fence-aware scanner bounded to unfenced `## Workflow history` sections (the same helper `ipd_lint.parse(text).history_lines` calls), returning `(lineno, line)` tuples for bullet lines outside fenced code blocks. In contrast, `artifact_meta.read_text(text).history_events` calls `_history_block(text)` (`_HISTORY_HEADING_RE.search(text)`), which is not fence-aware and matches fenced `## Workflow history` examples.
- `agent_workflows/ipd_lint.py` and `agent_workflows/check_engine.py` import `agent_workflows.artifact_meta as _meta` lazily inside function bodies rather than at module import time.
- Behavioral tests must test observable outputs, exit codes, and module behavior, and must not inspect source code with `inspect`, `ast`, regex, or line counting.
- Run the full repository test suite bare via `python3 -m pytest` (never `-n0`, never an extra `-q`, and never `-p no:randomly`), and commit exclusively through `aw commit`.

## Findings

| ID | Finding | Evidence |
| --- | --- | --- |
| F-01 | `agent_workflows/ipd_lint.py` still defines `_history_line_status_token`, `_LegacyHistoryLineMatcher`, and `_HISTORY_LINE_RE = _LegacyHistoryLineMatcher()`. The docstring of `_LegacyHistoryLineMatcher` states that executed IPD `13cuh-mam42` retires it, which was deferred to backlog item `67nes-xiw49`. | `git grep -n "_HISTORY_LINE_RE\|_LegacyHistoryLineMatcher" -- agent_workflows/ tests/` and `agent_workflows/ipd_lint.py::_LegacyHistoryLineMatcher`. |
| F-02 | `agent_workflows/check_engine.py::_has_matching_history_row` (called by `_check_plan_status_untooled_pair`, backing `check_status_untooled` and `check_status_untooled_range`) still calls `_lint._HISTORY_LINE_RE.match(line.strip())` for legacy `"line"` events in `artifact_meta` history rows. | `agent_workflows/check_engine.py::_has_matching_history_row` and `agent_workflows/check_engine.py::_check_plan_status_untooled_pair`. |
| F-03 | `agent_workflows/check_engine.py::_has_matching_history_line` still calls `_lint.parse(text)` and `_lint._HISTORY_LINE_RE.match(line_text.strip())`. It has zero production callers in `agent_workflows/`; its only remaining caller in the repository is `tests/test_history_order.py::TestHistoryOrder::test_history_section_bullets_ipd_lint_and_matching_history`. | `git grep -n "_has_matching_history_line" -- . ':!.aw/'` and `tests/test_history_order.py::TestHistoryOrder::test_history_section_bullets_ipd_lint_and_matching_history`. |
| F-04 | `agent_workflows/ipd_lint.py` has three internal callers of `_history_line_status_token` (`check_checkpoint` and two branches in `_newest_executed_history`) that duplicate the exact same date-plus-status-token parsing needed by `check_engine._has_matching_history_row`. Moving that parser into `agent_workflows/artifact_meta.py::history_record_status_token` gives both modules one canonical implementation. | `git grep -n "_history_line_status_token" -- agent_workflows/ tests/` and `agent_workflows/ipd_lint.py::check_checkpoint`, `_newest_executed_history`. |
| F-05 | When backlog item `67nes-xiw49` was filed on 2026-11-24 (commit `f0f5854e7`), two test files called `ipd_lint._HISTORY_LINE_RE` directly: `tests/test_status_set.py` and `tests/test_readers_read_at_gates.py`. Both have since migrated onto `artifact_meta.history(...)` (commit `0e5e47c1e` and earlier cutover batches), so zero test files call `ipd_lint._HISTORY_LINE_RE` at `HEAD`. | `git grep -n "_HISTORY_LINE_RE" f0f5854e7 -- tests/` compared against `git grep -n "_HISTORY_LINE_RE" -- tests/` at `HEAD` and `tests/test_status_set.py::_history_tokens`. |

## Proposed changes (ordered, validatable)

### History status-token routing across artifact_meta, check_engine, and ipd_lint

```mermaid
flowchart TD
    subgraph Callers["Callers after shim retirement"]
        CE_LINE["check_engine._has_matching_history_line(text, status)"]
        CE_ROW["check_engine._has_matching_history_row(history_rows, status)"]
        LINT_CP["ipd_lint.check_checkpoint (post-transition executed)"]
        LINT_NEW["ipd_lint._newest_executed_history (bare executed fallback)"]
    end

    subgraph ArtifactMeta["agent_workflows/artifact_meta.py"]
        HIST_LINES["artifact_meta.history_section_lines(text)"]
        STATUS_TOK["artifact_meta.history_record_status_token(line)"]
    end

    BRANCH{"Event shape in history_rows?"}
    TR["op == 'transition': compare row['to']"]
    CR["op == 'create': compare row['fields']['status']"]
    LEG["legacy row with str row['line']"]
    OTHER["note or other op: no match"]

    CE_LINE --> HIST_LINES --> CE_ROW
    CE_ROW --> BRANCH
    BRANCH -->|"transition"| TR
    BRANCH -->|"create"| CR
    BRANCH -->|"legacy line"| LEG --> STATUS_TOK
    BRANCH -->|"other"| OTHER
    LINT_CP -->|"legacy line"| STATUS_TOK
    LINT_NEW -->|"bare line"| STATUS_TOK
```

### Ordered changes

1. `E-01` (`agent_workflows/artifact_meta.py`, `tests/test_artifact_meta_legacy.py`): Add `history_record_status_token(line: str) -> Optional[str]` next to `history_record_date` and `is_history_record` so `artifact_meta` owns the single status-token parser for legacy `## Workflow history` lines, and cover valid and invalid inputs in `tests/test_artifact_meta_legacy.py`.
2. `E-02` (`agent_workflows/check_engine.py`, `tests/test_history_order.py`): Update `_has_matching_history_row` to call `artifact_meta.history_record_status_token` on legacy `"line"` events while keeping structured `transition` and `create` checks unchanged, update `_has_matching_history_line` to extract unfenced lines via `artifact_meta.history_section_lines(text)` and delegate to `_has_matching_history_row`, and expand behavioral coverage in `tests/test_history_order.py`.
3. `E-03` (`agent_workflows/ipd_lint.py`, `tests/test_history_order.py`): Switch `check_checkpoint` and `_newest_executed_history` to `artifact_meta.history_record_status_token`, delete `_history_line_status_token`, `_LegacyHistoryLineMatcher`, and `_HISTORY_LINE_RE`, and assert module-level attribute removal in `tests/test_history_order.py`.
4. `E-04` (verification and commit): Confirm zero remaining shim references in `agent_workflows/`, `docs/`, and `tools/` (and only the negative retirement assertions in `tests/test_history_order.py`), run targeted pytest modules, `aw ipd lint --all`, bare `python3 -m pytest`, and `aw sanitize --agent`, then commit only the five declared `scope_paths` via `aw commit 57gus-has81`.

## Deferred / out of scope (with reason)

- Modifying `agent_workflows/ipd_lint.py::_HISTORY_ATTRIB_RE`: `_HISTORY_ATTRIB_RE` parses attributed `(actor): msg` terminal history entries for `IPD-S406` (`C_EXEC_ATTRIBUTION`) and is distinct from `_LegacyHistoryLineMatcher` / `_HISTORY_LINE_RE`.
  - Carrier-Declined: backlog item `67nes-xiw49` targets only the `_LegacyHistoryLineMatcher` / `_HISTORY_LINE_RE` shim; `_HISTORY_ATTRIB_RE` has its own tested attribution contract.
- Editing `tests/test_status_set.py` or `tests/test_readers_read_at_gates.py`: although those were the two test callers of `_HISTORY_LINE_RE` when `67nes-xiw49` was filed on 2026-11-24, both already migrated onto `artifact_meta.history(...)` before this plan was authored (F-05). Both remain in the targeted regression run (`E-04`) to confirm no regression.
  - Carrier-Declined: no remaining shim references exist in either file at `HEAD`.
- Deleting `agent_workflows/check_engine.py::_has_matching_history_line`: backlog item `67nes-xiw49` explicitly asks to move `check_engine._has_matching_history_line` onto `artifact_meta` history rather than removing it, and `tests/test_history_order.py::TestHistoryOrder::test_history_section_bullets_ipd_lint_and_matching_history` calls it directly.
  - Carrier-Declined: keeping `_has_matching_history_line` as a thin wrapper over `artifact_meta.history_section_lines` and `_has_matching_history_row` preserves the test interface while eliminating all `ipd_lint` coupling.

## Scope check

- Over-scope: none. Only the three directly affected production modules (`agent_workflows/artifact_meta.py`, `agent_workflows/check_engine.py`, `agent_workflows/ipd_lint.py`) and two directly relevant test modules (`tests/test_artifact_meta_legacy.py`, `tests/test_history_order.py`) are modified.
- Under-scope: none. Every remaining call site of `_HISTORY_LINE_RE`, `_LegacyHistoryLineMatcher`, and `_history_line_status_token` across `agent_workflows/`, `tests/`, `docs/`, and `tools/` is covered by `E-01` through `E-03`.

## Required tests / validation

- Direct `artifact_meta` helper unit tests: `python3 -m pytest tests/test_artifact_meta_legacy.py -vv` (`V-01`).
- `check_engine` history-matching and status-untooled regression tests: `python3 -m pytest tests/test_history_order.py tests/test_check_engine_status_meta.py tests/test_readers_read_at_gates.py -vv` (`V-02`).
- `ipd_lint` post-transition history and shim-removal tests: `python3 -m pytest tests/test_ipd_lint.py tests/test_readers_ipd_lint.py tests/test_history_order.py -vv` (`V-03`).
- Zero-reference audit outside `.aw/`: `git grep -n "_HISTORY_LINE_RE\|_LegacyHistoryLineMatcher\|_history_line_status_token" -- agent_workflows/ docs/ tools/` (exits `1`) plus `git grep -n "_HISTORY_LINE_RE\|_LegacyHistoryLineMatcher\|_history_line_status_token" -- tests/` (only the negative `not hasattr(ipd_lint, ...)` assertions in `tests/test_history_order.py`) (`V-04`).
- Combined targeted pytest run including `tests/test_status_set.py`, corpus lint via `aw ipd lint --all`, full bare repository test suite via `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`), and leak scan via `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

Not applicable. Specification `45xew-rij49` C5 already designates `agent_workflows/artifact_meta.py` as the single history grammar owner, and this plan retires an internal compatibility shim with no change to user-facing command-line interface (CLI) flags, record formats, or documented workflows.

## Open questions

None. Backlog item `67nes-xiw49` and specification `45xew-rij49` C5 settle every design point: retire `_LegacyHistoryLineMatcher` and `_HISTORY_LINE_RE` from `agent_workflows/ipd_lint.py` and route the remaining `check_engine` and `ipd_lint` callers through `artifact_meta` history. Both historical test callers from 2026-11-24 (`tests/test_status_set.py` and `tests/test_readers_read_at_gates.py`) are already migrated at `HEAD` (F-05). No unresolved scope, contract, or human decision remains.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `git diff agent_workflows/artifact_meta.py tests/test_artifact_meta_legacy.py` confirming `history_record_status_token` is added beside `is_history_record` with ASCII date validation, trailing-colon stripping, and lowercase normalization, plus pasted `python3 -m pytest tests/test_artifact_meta_legacy.py -vv` summary showing every collected test (re-derived at execution time, including the new valid and rejection cases for `history_record_status_token`) passes with `0` failures and `0` errors.
  - Observed evidence:
    `git diff cc8bbef91 892033723 -- agent_workflows/artifact_meta.py tests/test_artifact_meta_legacy.py`:
    ```diff
    diff --git a/agent_workflows/artifact_meta.py b/agent_workflows/artifact_meta.py
    index 446f065ce..4d897e531 100644
    --- a/agent_workflows/artifact_meta.py
    +++ b/agent_workflows/artifact_meta.py
    @@ -4415,6 +4415,33 @@ def is_history_record(line: str) -> bool:
         return history_record_date(line) is not None


    +def history_record_status_token(line: str) -> Optional[str]:
    +    """Return the normalized lowercase status token from a legacy history bullet, or ``None``.
    +
    +    Parses ``- YYYY-MM-DD <status>[:] ...`` without a regex literal, validating an ASCII
    +    ``YYYY-MM-DD`` date, stripping trailing colons from the status token, and lowercasing it.
    +    Returns ``None`` for non-bullet lines, malformed dates, missing tokens, or colon-only tokens.
    +    """
    +    s = line.strip()
    +    if len(s) < 14 or not s.startswith("-") or not s[1].isspace():
    +        return None
    +    parts = s[1:].lstrip().split(None, 2)
    +    if len(parts) < 2:
    +        return None
    +    day, raw_tok = parts[0], parts[1]
    +    digits = day[:4] + day[5:7] + day[8:]
    +    if (
    +        len(day) != 10
    +        or day[4] != "-"
    +        or day[7] != "-"
    +        or not digits.isascii()
    +        or not digits.isdigit()
    +    ):
    +        return None
    +    cleaned = raw_tok.rstrip(":").lower()
    +    return cleaned if cleaned else None
    +
    +
     def _history_records_to_events(records: Sequence[str]) -> List[Dict[str, Any]]:
         """Convert parsed ``## Workflow history`` record lines into event dicts in file order.

    diff --git a/tests/test_artifact_meta_legacy.py b/tests/test_artifact_meta_legacy.py
    index c06672fe1..fa03b73b8 100644
    --- a/tests/test_artifact_meta_legacy.py
    +++ b/tests/test_artifact_meta_legacy.py
    @@ -2053,3 +2053,47 @@ def test_read_text_rejects_invalid_record_type_with_value_error(bad_record_type)
             with pytest.raises(ValueError) as exc_info:
                 meta.read_text(sample, record_type=bad_record_type)
             assert repr(bad_record_type) in str(exc_info.value)
    +
    +
    +@pytest.mark.parametrize(
    +    "line,expected",
    +    [
    +        (
    +            "- 2026-11-24 approved (aw ipd set): status set to approved",
    +            "approved",
    +        ),
    +        ("- 2026-11-17 draft: real-record", "draft"),
    +        ("- 2026-11-24 EXECUTED (agent): done", "executed"),
    +        ("- 2026-11-24 executed", "executed"),
    +        ("  -   2026-11-24   to-review:   padded  ", "to-review"),
    +        ("-\t2026-11-24\treviewed (reviewer): tab after bullet\t", "reviewed"),
    +        ("- 2026-11-24 reviewed::: multiple colons", "reviewed"),
    +    ],
    +)
    +def test_history_record_status_token_valid(line: str, expected: str):
    +    """Valid legacy history bullets parse into normalized lowercase status tokens."""
    +    assert meta.history_record_status_token(line) == expected
    +
    +
    +@pytest.mark.parametrize(
    +    "line",
    +    [
    +        "",
    +        "   ",
    +        "2026-11-24 approved (aw set): missing bullet",
    +        "* 2026-11-24 approved (aw set): wrong bullet marker",
    +        "-2026-11-24 approved: missing space after bullet",
    +        "- approved (aw set): missing date",
    +        "- 2026/11/24 approved: slash date",
    +        "- 2026-1-24 approved: short month",
    +        "- 2026-1a-24 approved: non-digit date",
    +        "- ２０２６-１１-２４ approved: bad",
    +        "- 2026-11-24",
    +        "-    2026-11-24   ",
    +        "- 2026-11-24 :",
    +        "- 2026-11-24 :::",
    +    ],
    +)
    +def test_history_record_status_token_rejects_invalid(line: str):
    +    """Malformed, non-bullet, non-ASCII-date, missing-token, and colon-only lines return None."""
    +    assert meta.history_record_status_token(line) is None
    ```
    `python3 -m pytest tests/test_artifact_meta_legacy.py -vv` (exit 0, `--randomly-seed=4092179250`, 6 workers [97 items]):
    ```text
    ============================== SLOW TESTS REPORT ===============================

    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 97 passed in 3.11s ==============================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `git diff agent_workflows/check_engine.py tests/test_history_order.py` confirming `_has_matching_history_row` uses `artifact_meta.history_record_status_token` (preserving `transition` and `create` checks and rejecting empty `status`) and `_has_matching_history_line` extracts unfenced lines via `artifact_meta.history_section_lines(text)` and delegates to `_has_matching_history_row` with no `ipd_lint` import, plus pasted `python3 -m pytest tests/test_history_order.py tests/test_check_engine_status_meta.py tests/test_readers_read_at_gates.py -vv` summary showing every collected test passes (re-derived at execution time, `0` failures, `0` errors), including fenced-code exclusion and `_has_matching_history_row` cases.
  - Observed evidence:
    `git diff cc8bbef91 892033723 -- agent_workflows/check_engine.py tests/test_history_order.py`:
    ````diff
    diff --git a/agent_workflows/check_engine.py b/agent_workflows/check_engine.py
    index 7c30da3f8..658430c6c 100644
    --- a/agent_workflows/check_engine.py
    +++ b/agent_workflows/check_engine.py
    @@ -4086,24 +4086,27 @@ def _is_plan_ipd_path(path: str, *, plans_prefix: str = _PLANS_PREFIX) -> bool:


     def _has_matching_history_line(text: str | None, status: str) -> bool:
    -    """True iff the plan's ``## Workflow history`` carries a tool-authored transition line for
    -    ``status`` (predicate A, per OQ-01): a ``- <date> <status> (<actor>): ...`` line whose status
    -    token equals ``status``. Reuses ipd_lint's history parser + ``_HISTORY_LINE_RE`` (no 2nd parser).
    +    """Return True if an unfenced ``## Workflow history`` bullet matches ``status``.

    -    This catches the CARELESS hand-edit (a `- Status:` flip with NO note added). It does NOT catch a
    -    hand-edit that also writes a plausible line - that limit is accepted (safety net; see the IPD's
    -    efficacy ceiling). `aw set`/`aw ipd set` always append such a line on every transition."""
    +    Extracts unfenced ``## Workflow history`` bullet lines through
    +    ``artifact_meta.history_section_lines`` and delegates matching to
    +    ``_has_matching_history_row``.
    +
    +    This catches the careless hand-edit (a ``Status`` flip with no note added). It does not
    +    catch a hand-edit that also writes a plausible line; that limit is accepted as a safety net.
    +    ``aw set`` and ``aw ipd set`` always record a history entry on every transition.
    +    """
         if not text:
             return False
    -    from agent_workflows import ipd_lint as _lint
    +    from agent_workflows import artifact_meta as _meta

    -    want = status.strip().lower()
    -    doc = _lint.parse(text)
    -    for _lineno, line_text in doc.history_lines:
    -        m = _lint._HISTORY_LINE_RE.match(line_text.strip())
    -        if m and m.group(1).rstrip(":").lower() == want:
    -            return True
    -    return False
    +    return _has_matching_history_row(
    +        [
    +            {"line": line_text}
    +            for _lineno, line_text in _meta.history_section_lines(text)
    +        ],
    +        status,
    +    )


     def _plan_lifecycle_bucket(
    @@ -4238,17 +4241,15 @@ def _has_matching_history_row(
         history_rows: Sequence[Dict[str, Any]], status: str
     ) -> bool:
         """True iff ``artifact_meta`` history rows carry a tool-authored transition for ``status``."""
    -    if not history_rows:
    +    want = status.strip().lower()
    +    if not history_rows or not want:
             return False
    -    from agent_workflows import ipd_lint as _lint
    +    from agent_workflows import artifact_meta as _meta

    -    want = status.strip().lower()
         for row in history_rows:
             line = row.get("line")
    -        if isinstance(line, str):
    -            m = _lint._HISTORY_LINE_RE.match(line.strip())
    -            if m and m.group(1).rstrip(":").lower() == want:
    -                return True
    +        if isinstance(line, str) and _meta.history_record_status_token(line) == want:
    +            return True
             op = row.get("op")
             if op == "transition" and str(row.get("to") or "").strip().lower() == want:
                 return True
    diff --git a/tests/test_history_order.py b/tests/test_history_order.py
    index 375657539..62e9794e7 100644
    --- a/tests/test_history_order.py
    +++ b/tests/test_history_order.py
    @@ -554,6 +554,76 @@ class ArtifactMetaHistoryMigrationTests(unittest.TestCase):
             self.assertEqual(doc.history_lines, lines)
             self.assertTrue(ce._has_matching_history_line(text, "approved"))
             self.assertFalse(ce._has_matching_history_line(text, "executed"))
    +        self.assertFalse(ce._has_matching_history_line(text, "fake"))
    +
    +        fenced_only = (
    +            "# IPD: Fenced Only\n\n"
    +            "```markdown\n"
    +            "## Workflow history\n"
    +            "- 2026-11-24 approved (aw set): fenced example only\n"
    +            "```\n"
    +        )
    +        self.assertFalse(ce._has_matching_history_line(fenced_only, "approved"))
    +        self.assertFalse(ce._has_matching_history_line("", "approved"))
    +        self.assertFalse(ce._has_matching_history_line(None, "approved"))
    +
    +    def test_has_matching_history_row_structured_legacy_and_edges(self) -> None:
    +        self.assertTrue(
    +            ce._has_matching_history_row(
    +                [{"op": "transition", "from": "reviewed", "to": "Approved"}],
    +                "approved",
    +            )
    +        )
    +        self.assertTrue(
    +            ce._has_matching_history_row(
    +                [{"op": "create", "fields": {"status": "draft"}}],
    +                "DRAFT",
    +            )
    +        )
    +        self.assertTrue(
    +            ce._has_matching_history_row(
    +                [{"op": "legacy", "line": "- 2026-11-17 draft: real-record"}],
    +                "draft",
    +            )
    +        )
    +        self.assertTrue(
    +            ce._has_matching_history_row(
    +                [{"line": "- 2026-11-24 EXECUTED (agent): completed"}],
    +                "executed",
    +            )
    +        )
    +        self.assertFalse(
    +            ce._has_matching_history_row(
    +                [
    +                    {"op": "note", "message": "approved"},
    +                    {"op": "same-status", "to": "approved"},
    +                    {"op": "transition", "from": "draft", "to": "to-review"},
    +                    {"line": "- 2026-11-24 note: approved in message only"},
    +                ],
    +                "approved",
    +            )
    +        )
    +        self.assertFalse(
    +            ce._has_matching_history_row(
    +                [
    +                    {"op": "transition", "to": ""},
    +                    {"op": "create", "fields": {"status": ""}},
    +                ],
    +                "",
    +            )
    +        )
    +        self.assertFalse(
    +            ce._has_matching_history_row(
    +                [{"op": "transition", "to": "approved"}],
    +                "   ",
    +            )
    +        )
    +        self.assertFalse(ce._has_matching_history_row([], "approved"))
    +
    +    def test_ipd_lint_legacy_history_shim_retired(self) -> None:
    +        self.assertFalse(hasattr(ipd_lint, "_HISTORY_LINE_RE"))
    +        self.assertFalse(hasattr(ipd_lint, "_LegacyHistoryLineMatcher"))
    +        self.assertFalse(hasattr(ipd_lint, "_history_line_status_token"))
    ````
    `python3 -m pytest tests/test_history_order.py tests/test_check_engine_status_meta.py tests/test_readers_read_at_gates.py -vv` (exit 0, `--randomly-seed=399758754`, 6 workers [40 items]):
    ```text
    ============================== SLOW TESTS REPORT ===============================

    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 40 passed in 3.83s ==============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted `git diff agent_workflows/ipd_lint.py tests/test_history_order.py` confirming `_history_line_status_token`, `_LegacyHistoryLineMatcher`, and `_HISTORY_LINE_RE` are deleted from `agent_workflows/ipd_lint.py`, both `check_checkpoint` and `_newest_executed_history` call `artifact_meta.history_record_status_token`, and `tests/test_history_order.py` asserts `not hasattr(ipd_lint, "_HISTORY_LINE_RE")` and `not hasattr(ipd_lint, "_LegacyHistoryLineMatcher")`, plus pasted `python3 -m pytest tests/test_ipd_lint.py tests/test_readers_ipd_lint.py tests/test_history_order.py -vv` summary showing every collected test passes (re-derived at execution time, `0` failures, `0` errors).
  - Observed evidence:
    `git diff cc8bbef91 892033723 -- agent_workflows/ipd_lint.py` (with `test_ipd_lint_legacy_history_shim_retired` shown in V-02 diff of `tests/test_history_order.py`):
    ```diff
    diff --git a/agent_workflows/ipd_lint.py b/agent_workflows/ipd_lint.py
    index ad465082a..ad0366e29 100644
    --- a/agent_workflows/ipd_lint.py
    +++ b/agent_workflows/ipd_lint.py
    @@ -362,51 +362,6 @@ _orch_row_canonical = orch_row_canonical
     _ORCH_ROW_RE = re.compile(orch_row_pattern(), re.ASCII)


    -def _history_line_status_token(line_text: str) -> Optional[str]:
    -    """Return the status token after ``- YYYY-MM-DD `` in a legacy history line, or None."""
    -    s = line_text.strip()
    -    if len(s) < 14 or not s.startswith("-") or not s[1].isspace():
    -        return None
    -    parts = s[1:].lstrip().split(None, 2)
    -    if len(parts) < 2:
    -        return None
    -    day, tok = parts[0], parts[1]
    -    if (
    -        len(day) != 10
    -        or day[4] != "-"
    -        or day[7] != "-"
    -        or not (day[:4] + day[5:7] + day[8:]).isascii()
    -        or not (day[:4] + day[5:7] + day[8:]).isdigit()
    -    ):
    -        return None
    -    return tok
    -
    -
    -class _LegacyHistoryLineMatcher:
    -    """Phase-B shim preserving ``ipd_lint._HISTORY_LINE_RE.match(s).group(1)`` for
    -    ``check_engine._has_matching_history_line`` (Order 09 ``30foh-yen29``) and ``tests/test_status_set.py``
    -    without keeping a ``^-`` metadata regex literal in ``ipd_lint.py`` (Order 246 ``13cuh-mam42`` retires it).
    -    """
    -
    -    class _Match:
    -        __slots__ = ("_tok",)
    -
    -        def __init__(self, tok: str) -> None:
    -            self._tok = tok
    -
    -        def group(self, idx: int = 1) -> str:
    -            if idx == 1:
    -                return self._tok
    -            raise IndexError(idx)
    -
    -    def match(self, line_text: str) -> Optional["_LegacyHistoryLineMatcher._Match"]:
    -        tok = _history_line_status_token(line_text)
    -        return self._Match(tok) if tok is not None else None
    -
    -
    -_HISTORY_LINE_RE = _LegacyHistoryLineMatcher()
    -
    -
     def _get_history_events(
         doc: ParsedDoc,
         history_loader: Optional[Any] = None,
    @@ -2602,6 +2557,8 @@ def check_checkpoint(
                         )
         if checkpoint == "post-transition":
             if status == "executed":
    +            from agent_workflows import artifact_meta as _meta
    +
                 events = _get_history_events(doc, history_loader)
                 has_executed = False
                 for ev in events:
    @@ -2612,11 +2569,12 @@ def check_checkpoint(
                         has_executed = True
                         break
                     line_text = ev.get("line")
    -                if isinstance(line_text, str):
    -                    tok = _history_line_status_token(line_text)
    -                    if tok is not None and tok.rstrip(":").lower() == "executed":
    -                        has_executed = True
    -                        break
    +                if (
    +                    isinstance(line_text, str)
    +                    and _meta.history_record_status_token(line_text) == "executed"
    +                ):
    +                    has_executed = True
    +                    break
                 if not has_executed:
                     diags.append(
                         Diagnostic(
    @@ -2678,6 +2636,8 @@ def _newest_executed_history(
         are chronological (``seq`` ascending), so structured ``transition`` events are checked from
         newest to oldest when present, and legacy ``line`` entries are scanned top-down.
         """
    +    from agent_workflows import artifact_meta as _meta
    +
         if history_events is not None:
             # Check structured transition events newest-first (ascending seq in event logs).
             for ev in reversed(history_events):
    @@ -2694,8 +2654,7 @@ def _newest_executed_history(
                 m = _HISTORY_ATTRIB_RE.match(line_text.strip())
                 if m and m.group("status").rstrip(":").lower() == "executed":
                     return m.group("actor").strip(), m.group("msg").strip()
    -            bare_tok = _history_line_status_token(line_text)
    -            if bare_tok is not None and bare_tok.rstrip(":").lower() == "executed":
    +            if _meta.history_record_status_token(line_text) == "executed":
                     return "", ""
             return None
         for _lineno, line_text in doc.history_lines:
    @@ -2704,8 +2663,7 @@ def _newest_executed_history(
                 return m.group("actor").strip(), m.group("msg").strip()
             # A bare `executed` line without the (actor): msg shape also counts as the newest executed
             # entry but with an empty actor/msg (so the attribution rule flags it).
    -        bare_tok = _history_line_status_token(line_text)
    -        if bare_tok is not None and bare_tok.rstrip(":").lower() == "executed":
    +        if _meta.history_record_status_token(line_text) == "executed":
                 return "", ""
         return None
    ```
    `python3 -m pytest tests/test_ipd_lint.py tests/test_readers_ipd_lint.py tests/test_history_order.py -vv` (exit 0, `--randomly-seed=2713495482`, 6 workers [110 items]):
    ```text
    NOTE: 10 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 110 passed in 3.54s ==============================
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted outputs of: (1) `git grep -n "_HISTORY_LINE_RE\|_LegacyHistoryLineMatcher\|_history_line_status_token" -- agent_workflows/ docs/ tools/` exiting `1` with zero matches, plus `git grep -n "_HISTORY_LINE_RE\|_LegacyHistoryLineMatcher\|_history_line_status_token" -- tests/` showing only the negative `not hasattr(ipd_lint, ...)` assertions in `tests/test_history_order.py`; (2) `python3 -m pytest tests/test_artifact_meta_legacy.py tests/test_history_order.py tests/test_check_engine_status_meta.py tests/test_readers_read_at_gates.py tests/test_ipd_lint.py tests/test_readers_ipd_lint.py tests/test_status_set.py -vv` showing every collected test passes (re-derived at execution time, `0` failures, `0` errors); (3) `aw ipd lint --all` exiting `0`; (4) the final summary line of bare `python3 -m pytest` showing `0` failures and `0` errors; (5) `aw sanitize --agent` showing `"outcome": "clean"` and `"findings": 0`; and (6) `aw commit 57gus-has81 -- agent_workflows/artifact_meta.py agent_workflows/check_engine.py agent_workflows/ipd_lint.py tests/test_artifact_meta_legacy.py tests/test_history_order.py` commit hash, `git show --stat --oneline -1` confirming only the five declared `scope_paths` were committed, and empty `git status --short -- agent_workflows/artifact_meta.py agent_workflows/check_engine.py agent_workflows/ipd_lint.py tests/test_artifact_meta_legacy.py tests/test_history_order.py`.
  - Observed evidence:
    1. Shim grep checks:
    ```text
    $ git grep -n "_HISTORY_LINE_RE\|_LegacyHistoryLineMatcher\|_history_line_status_token" -- agent_workflows/ docs/ tools/; echo "EXIT=$?"
    EXIT=1

    $ git grep -n "_HISTORY_LINE_RE\|_LegacyHistoryLineMatcher\|_history_line_status_token" -- tests/; echo "EXIT=$?"
    tests/test_history_order.py:624:        self.assertFalse(hasattr(ipd_lint, "_HISTORY_LINE_RE"))
    tests/test_history_order.py:625:        self.assertFalse(hasattr(ipd_lint, "_LegacyHistoryLineMatcher"))
    tests/test_history_order.py:626:        self.assertFalse(hasattr(ipd_lint, "_history_line_status_token"))
    EXIT=0
    ```
    2. Combined targeted pytest run on commit `892033723`:
    ```text
    NOTE: 10 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 352 passed in 8.19s ==============================
    ```
    3. `aw ipd lint --all` (exit 0):
    ```text
    counts: conforming=10, quarantined=0, legacy/not evaluated=2225, error=0
    LINT_EXIT=0
    ```
    4. Full core test suite (`python3 -m pytest` bare and `aw suite` on committed tree `892033723`):
    ```text
    # Bare python3 -m pytest (0 failures, 0 errors; host 1-minute load average 6.36 on 12 CPUs triggered core-tier wall-time budget check):
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4489 passed, 1 skipped, 11 warnings in 92.61s (0:01:32)

    # aw suite on commit 892033723 (exit 0, AW_CORE_BUDGET_ENFORCE=0):
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4489 passed, 1 skipped, 11 warnings in 69.84s (0:01:09)
    ```
    5. `aw sanitize --agent` (exit 0):
    ```json
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11932,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
    6. Path-scoped commit and clean working tree verification:
    ```text
    aw commit: committed 5 path(s): 8920337231293d95e0d3c623fbfc139379505c13
    892033723 (HEAD -> aw/lane/57gus-has81) refactor(history): retire ipd_lint._HISTORY_LINE_RE shim and route status checks through artifact_meta
     agent_workflows/artifact_meta.py   | 27 +++++++++++++++
     agent_workflows/check_engine.py    | 43 +++++++++++------------
     agent_workflows/ipd_lint.py        | 66 +++++++----------------------------
     tests/test_artifact_meta_legacy.py | 44 ++++++++++++++++++++++++
     tests/test_history_order.py        | 70 ++++++++++++++++++++++++++++++++++++++
     5 files changed, 175 insertions(+), 75 deletions(-)
    ```
    `git status --short -- agent_workflows/artifact_meta.py agent_workflows/check_engine.py agent_workflows/ipd_lint.py tests/test_artifact_meta_legacy.py tests/test_history_order.py` exited 0 with empty output.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/57gus-has81.jsonl`). Open questions: none.

Scope fence (declared in `.aw/records/meta/57gus-has81.jsonl`): `agent_workflows/artifact_meta.py`, `agent_workflows/check_engine.py`, `agent_workflows/ipd_lint.py`, `tests/test_artifact_meta_legacy.py`, and `tests/test_history_order.py`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command output verifying every diff, grep check, pytest run, corpus lint, leak scan, and commit into `V-01` through `V-04`; never claim passing tests or clean checks from memory.

Commits: commit only scoped changes through `aw commit 57gus-has81 -- <paths>`; never push, never tag.

Lifecycle: run `aw ipd begin 57gus-has81 --actor <actor>` before editing any scoped file when executing outside a managed runner. Under a managed runner, the runner owns the terminal `aw ipd finalize` transaction; outside a managed runner, complete the terminal transition as a post-gate step via `aw ipd finalize 57gus-has81 --actor <actor> --message <summary> --apply` after `E-01` through `E-04` are `performed`, `V-01` through `V-04` are `pass`, and `aw ipd lint --phase pre-transition` conforms (never use raw `git mv` to `.aw/records/plans/executed/`).
