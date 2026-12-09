---
id: 52peq-maz16
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/52peq-maz16.jsonl; use `aw show 52peq-maz16`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix aw attention status filtering, display, and subcommand CLI help

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix three command-line interface (CLI) defects in `aw attention` (canonical command `aw next`, aliased as `aw attention`, `aw att`, and `aw todo`) and shared subcommand error handling tracked in graduated backlog item `77voz-cim13`. This Implementation Plan Document (IPD) validates `-s`/`--status` and `-S`/`--not-status`/`--status-not` filter tokens fail-closed, renders full canonical native status names in the `aw attention` table without 8-character truncation, matches `auto-approved` plans alongside human `approved` plans under `-s approved` while documenting their exact distinction, and routes unrecognized subcommand flag errors to the deepest matched subcommand parser.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Fail-closed status filter validation in `agent_workflows/attention.py`

- [x] E-01 In `agent_workflows/attention.py`, add proposed helpers `valid_status_tokens` and `validate_status_tokens`, enforce validation in `parse_status_filters`, and validate raw `-s`/`--status` and `-S`/`--not-status`/`--status-not` tokens in `run` and `_run_with_scan_once`.
  - Depends on: none
  - Expected outcome: Passing any unrecognized token to `attention.parse_status_filters` or to `aw attention` via `-s`/`--status` or `-S`/`--not-status`/`--status-not` (for example `-S supersed` or `-s bogus`) refuses fail-closed with exit code `2` (`EXIT_CANNOT_RUN`). Validation iterates raw status tokens in deterministic input order, normalizes `trees`/`not_trees` through `selectors.TYPE_ALIASES` before intersecting with `attention_contract.CLASS_MAPS`, and wraps the `_run_with_scan_once` fallback build in the same exit-`2` `ValueError` handler as `run`. The diagnostic names the flag, quotes the first unrecognized token verbatim, includes a `difflib.get_close_matches` suggestion when a close match exists, and lists the sorted valid native statuses and attention classes for the selected tracked trees (derived from `attention_contract.CLASS_MAPS`, `attention_contract.TRACKED_TREES`, `attention_contract.ATTENTION_CLASSES`, `attention_contract._PROMPT_PIPELINE_MAP`, `research_contract.STATUS_NORMALIZATIONS`, and `"pending"` for `"plans"`). Human and list modes (`--id6-only`, `--paths`, `--filenames`) write the error to `stderr` with empty `stdout`, while `--agent` and `--json` emit a `cannot-run` `CommandResult` at exit code `2`. Valid tokens across all selected trees, hyphen/underscore variants, and tree-scoped filters (`-t`/`-T`) continue to succeed. `python3 -m ruff check --select F agent_workflows/attention.py` and `python3 -m mypy agent_workflows/attention.py` exit `0`.
  - Execution state: performed

### Task group 2: Full-width untruncated Status column in `agent_workflows/attention.py`

- [x] E-02 In `agent_workflows/attention.py`, update `_abbrev_status`, `_render_table_row`, and `render_table` to compute dynamic `Status` column width (`status_w = max(8, max_visible_status_len)`) and display full canonical native status names without truncation, and update exact-line table snapshots in `tests/test_attention.py`.
  - Depends on: E-01
  - Expected outcome: The `aw attention` table renders full native status names (`to-review`, `auto-approved`, `superseded`, `not-executed`, `implementing`, `implemented`, `graduated`, `reference`, `synthesized`) without slicing to 8 characters. When all visible items have statuses of 8 characters or fewer, `status_w` stays `8` so column spacing is unchanged. All rows in a rendered table keep uniform visible width, `_abbrev_status` returns `native_status or ""` for compatibility, and every rendered status word copies verbatim into `-s` and `-S` without error. Existing table-rendering tests in `tests/test_attention.py` are updated to expect full canonical status words and pass.
  - Execution state: performed

### Task group 3: `auto-approved` plan filtering under `approved` and documentation sync

- [x] E-03 Update `agent_workflows/selectors.py::matches_status` and `add_selector_args` so `approved` on `plans` matches `ipd_schema.READY_TO_EXECUTE` (`approved` and `auto-approved`), update single-status pushdown in `agent_workflows/cli.py::_run_find_impl` and `_run_plans` so `auto-approved` plans are not pre-filtered out, and document status validation plus the distinction between human `approved` and automated `auto-approved` in `agent_workflows/cli.py::_DESCRIPTIONS["next"]` and `docs/cli-output-contract.md`.
  - Depends on: E-01
  - Expected outcome: In `agent_workflows/selectors.py::matches_status`, a `plans` record with `native_status == "auto-approved"` matches when `"approved"` is in `status_filters` (using `ipd_schema.READY_TO_EXECUTE`), while `-s auto-approved` matches only `auto-approved`, `-s approved -S auto-approved` matches strictly human `approved` plans, `-S approved` excludes both `approved` and `auto-approved`, and non-plan trees (such as `specs`) are unchanged. `agent_workflows/cli.py::_run_find_impl` and `_run_plans` skip exact single-status pushdown when `"approved"` is requested on `plans` so `selectors.filter_records` produces identical results across `aw attention`, `aw find`, and `aw ipd board`. CLI help (`aw next --help` / `aw attention --help`) and `docs/cli-output-contract.md` explicitly state both status validation and the exact distinction between human `approved` and automated `auto-approved`. `python3 -m ruff check --select F agent_workflows/selectors.py agent_workflows/cli.py` and `python3 -m mypy agent_workflows/selectors.py agent_workflows/cli.py` exit `0`.
  - Execution state: performed

### Task group 4: Subcommand-scoped usage and `Next` help hint in `agent_workflows/cli.py`

- [x] E-04 In `agent_workflows/cli.py`, add proposed override `_AwArgumentParser.parse_args` and proposed helper `_AwArgumentParser._resolve_active_subparser` so unrecognized arguments appearing after a recognized subcommand delegate to that subcommand parser's `.error()` method.
  - Depends on: none
  - Expected outcome: Passing an unrecognized argument after a recognized subcommand (such as `aw att --bogus-flag`, `aw attention --bogus-flag`, `aw ipd lint --bogus-flag`, `aw runs --bogus-flag`, or `aw show stale-reviews --bogus-flag`) exits `2` and prints that subcommand's usage block, error line, and `Next  aw <subcommand> --help` on `stderr` (for example `usage: agent-workflows next ...` and `Next  aw next --help` for `aw att` / `aw attention`, matching `aw att --order-by invalid`). Under `--agent` and `--json`, the emitted `aw.agent/v1` refusal record carries the matched subcommand `cmd` and `next` command (`aw <subcommand> --help`). An unrecognized argument passed before any subcommand (such as `aw --bogus-flag att` or `aw --fields att --bogus-flag att`) or between a parent family and its child (`aw ipd --bogus-flag lint`) reports at the enclosing parser (`Next  aw --help` with `cmd: "aw"`, or `Next  aw ipd --help` with `cmd: "ipd"`), never matching option values as subcommand names. `python3 -m ruff check --select F agent_workflows/cli.py` and `python3 -m mypy agent_workflows/cli.py` exit `0`.
  - Execution state: performed

### Task group 5: Behavioral CLI and unit tests plus full validation

- [x] E-05 Add behavioral CLI and unit tests in `tests/test_attention.py`, `tests/test_normalized_selectors.py`, and `tests/test_usage_refusal_agent_record.py` covering all four acceptance criteria of `77voz-cim13`, then run static checks, targeted tests, the full test suite, and repository integrity gates.
  - Depends on: E-02, E-03, E-04
  - Expected outcome: Behavioral tests verify (a) unknown and truncated `-s`/`-S` tokens on `aw attention` exit `2` with the unknown token, close-match suggestion, and valid status list across human, list (`--id6-only`), `--agent`, and `--json` modes, including tree-scoped `-t` validation; (b) `aw attention` table rendering displays full untruncated status names that round-trip cleanly into `-s` and `-S`; (c) `-s approved` matches both `approved` and `auto-approved` plans, `-s auto-approved` matches only `auto-approved`, `-s approved -S auto-approved` matches strictly human `approved`, and `-S approved` excludes both across `aw attention` (including `--id6-only`), `aw find plans`, `aw ipd board`, and `selectors.matches_status` unit tests; and (d) unrecognized subcommand flags on `aw att`, `aw attention`, `aw ipd lint`, pre-subcommand `aw --bogus-flag att` / `aw --fields att --bogus-flag att`, and family-level `aw ipd --bogus-flag lint` emit the expected usage, `Next  aw <subcommand> --help`, and `--agent`/`--json` refusal envelopes. All assertions test observable behavior only (zero source-code inspection). `ruff`, `mypy`, targeted `pytest`, bare `python3 -m pytest`, `aw check meta`, and `aw sanitize --agent` all pass with exit `0`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Shared selector authority (spec `12com-duv52` R-01 and R-02)**: `agent_workflows/selectors.py` is the single authority for `parse_status_filters`, `matches_status`, `parse_selector_namespace`, `filter_records`, and `add_selector_args`, and must not import `agent_workflows/attention.py`. `agent_workflows/attention.py::parse_status_filters` and `agent_workflows/attention.py::matches_status` delegate to `agent_workflows/selectors.py`.
- **Status vocabularies are derived from contract symbols**: `agent_workflows/attention_contract.py` defines `TRACKED_TREES`, `CLASS_MAPS`, `ATTENTION_CLASSES`, and `_PROMPT_PIPELINE_MAP` (`unrun`, `partial`, `synthesized`). `agent_workflows/research_contract.py::STATUS_NORMALIZATIONS` maps legacy `intake` to `todo`. `agent_workflows/selectors.py::matches_status` also recognizes `"pending"` for `plans` disposition filtering. `agent_workflows/completion.py::status_candidates` already derives cross-tree (`"all"`) status completions directly from `agent_workflows/attention.py::selector_vocabulary`, which already includes all native statuses from `CLASS_MAPS` (including `auto-approved` and `pending`) and `ATTENTION_CLASSES`, so no edit to `selector_vocabulary` or `completion.py` is required.
- **Canonical parser class and subcommand names in `agent_workflows/cli.py`**: The custom parser class is `_AwArgumentParser` (backlog item `77voz-cim13` informally referred to it as `_AWParser`). The `aw attention` subparser is registered under canonical name `"next"` with `aliases=["attention", "att", "todo"]`, so its `prog` is `"agent-workflows next"`. Existing subparser errors (such as `aw att --order-by invalid`) already emit `usage: agent-workflows next ...`, `Next  aw next --help`, and `aw.agent/v1` `cmd: "next"`, `next: "aw next --help"`, matching `tests/test_usage_refusal_agent_record.py`.
- **`--date` is now a valid flag on `aw att`**: Implemented spec `12com-duv52` added `-d`/`--date` to `selectors.add_selector_args` after the original incident that motivated `77voz-cim13`. Tests for unrecognized subcommand flags must pass a genuinely unrecognized flag (such as `--bogus-flag`) rather than `--date`.
- **Dynamic column sizing in `aw attention`**: `agent_workflows/attention.py::render_table` already sizes eight column-width variables dynamically from visible rows (`set_w`, `path_w`, `num_w`, `id6_w`, `run_w`, `oq_w`, `exec_w`, `valid_w`), rendering full run states such as `already-landed` and `awaiting-human` without truncation. Only `Status` was pinned to 8 characters in `_render_table_row` and `render_table`.
- **Behavioral testing rule**: Tests must assert only on observable behavior (exit codes, `stdout`, `stderr`, parsed JavaScript Object Notation (JSON) records, return values) with zero source-code inspection (`inspect`, `ast`, regex over source files, or line counting).

## Findings

| ID | Location | Observation | Impact |
| --- | --- | --- | --- |
| F-01 | `agent_workflows/selectors.py::parse_status_filters`, `agent_workflows/attention.py::parse_status_filters`, `agent_workflows/attention.py::run` | Neither `parse_status_filters` nor `attention.py::run` checks `-s`/`--status` or `-S`/`--not-status`/`--status-not` tokens against known native statuses or attention classes. | Mistyped or truncated tokens (such as `-S supersed`) silently return unfiltered or empty output with exit code `0`, unlike `aw ipd board --status` (`cli.py::_run_plans`) and `aw find --status` (`cli.py::_run_find_impl`). |
| F-02 | `agent_workflows/attention.py::_abbrev_status`, `_render_table_row`, `render_table` | `_abbrev_status` slices native statuses to 8 characters (`to-revie`, `supersed`, `auto-app`, `not-exec`, `graduate`, `referenc`) and remaps `implementing`/`implemented` to `implmntg`/`implmntd`, while `render_table` hardcodes `"Status".ljust(8)` and `_render_table_row` pads `st_styled` to `8`. | Operators copying a rendered status word from the table into `-s` or `-S` pass an invalid truncated string. |
| F-03 | `agent_workflows/selectors.py::matches_status` | Exact membership matching checks only `native_status` and `attention_class` (plus `pending` on `plans` and `research_contract.normalize_status` on `research`). | Running `aw attention -s approved -t plan <set>` omits `auto-approved` plans even though `ipd_schema.READY_TO_EXECUTE` treats both `approved` and `auto-approved` as executable. |
| F-04 | `agent_workflows/cli.py::_AwArgumentParser` | `_AwArgumentParser` inherits `argparse.ArgumentParser.parse_args`, which collects unrecognized subparser arguments onto `namespace._unrecognized_args` and calls `self.error(...)` on the root parser (`prog="agent-workflows"`). | Passing an unrecognized flag after any recognized subcommand (for example `aw att --bogus-flag`, `aw ipd lint --bogus-flag`, `aw runs --bogus-flag`, or `aw show stale-reviews --bogus-flag`) prints top-level `agent-workflows` usage, `Next  aw --help`, and `cmd: "aw"` in `--agent`/`--json` mode instead of the subcommand's usage and help hint. |

## Proposed changes (ordered, validatable)

The diagram below shows how CLI flag parsing, status-filter validation, `auto-approved` matching, and table rendering interact across `agent_workflows/cli.py`, `agent_workflows/attention.py`, and `agent_workflows/selectors.py`.

```mermaid
flowchart TD
    A["Operator invokes aw <subcommand> with flags"] --> B{"Unrecognized args after recognized subcommand?"}
    B -->|Yes| C["_AwArgumentParser._resolve_active_subparser delegates to subparser.error() -> subcommand usage + Next aw <subcommand> --help (exit 2)"]
    B -->|No, unrecognized arg before subcommand| D["Root _AwArgumentParser.error() -> top-level usage + Next aw --help (exit 2)"]
    B -->|No, all CLI flags valid| E["attention.run calls parse_selector_namespace and validate_status_tokens"]
    E --> F{"All -s and -S tokens in valid_status_tokens(trees, not_trees)?"}
    F -->|No| G["Emit error with unknown token, close-match hint, and valid status list (exit 2)"]
    F -->|Yes| H["selectors.filter_records applies matches_status (expanding approved on plans to ipd_schema.READY_TO_EXECUTE)"]
    H --> I["attention.render_table sizes Status column dynamically and renders full canonical status names"]
```

### 1. Validate `-s`/`--status` and `-S`/`--not-status`/`--status-not` tokens in `agent_workflows/attention.py` (`E-01`)

1. Add proposed helper `valid_status_tokens(trees: Optional[Collection[str]] = None, *, not_trees: Optional[Collection[str]] = None) -> FrozenSet[str]`:
   - Normalize any supplied `trees` and `not_trees` elements through `_sel.TYPE_ALIASES` (lowercased and stripped) so direct callers passing singular aliases such as `trees=["plan"]` scope identically to `trees=["plans"]`.
   - Determine selected tracked trees from `attention_contract.TRACKED_TREES`:
     - Start with `selected = {t for t in norm_trees if t in attention_contract.CLASS_MAPS and t != "lanes"}` when `norm_trees` is non-empty, else `set(attention_contract.TRACKED_TREES)`.
     - Subtract `norm_not_trees` when `norm_not_trees` is non-empty.
     - If `selected` becomes empty (for example `-t walkthroughs`, an excluded tree with no native status enum), fall back to `set(attention_contract.TRACKED_TREES)` so typos are still rejected rather than silently ignored.
   - Collect all native status keys from `attention_contract.CLASS_MAPS[tree]` for each `tree` in `selected` (lowercased).
   - Add tree-specific accepted tokens already honored by `selectors.matches_status` and `attention.py`:
     - If `"plans"` is in `selected`, add `"pending"`.
     - If `"research"` is in `selected`, add lowercase keys of `attention_contract._PROMPT_PIPELINE_MAP` (`unrun`, `partial`, `synthesized`) and lowercase keys of `research_contract.STATUS_NORMALIZATIONS` (`intake`).
   - Union with lowercase `attention_contract.ATTENTION_CLASSES` (`ready`, `active`, `blocked`, `done`, `parked`).
   - Return `frozenset` of canonical hyphenated lowercase tokens.
2. Add proposed helper `validate_status_tokens(raw_statuses: Sequence[str] | None, *, flag: str = "--status", trees: Optional[Collection[str]] = None, not_trees: Optional[Collection[str]] = None) -> None`:
   - Split `raw_statuses` on commas in deterministic input order (stripping whitespace, preserving original spelling for diagnostics, and comparing `tok.lower()` / `tok.lower().replace("_", "-")`), rather than iterating the unordered `set[str]` returned by `parse_filter_tokens`, so multiple invalid tokens always produce a deterministic error message independent of `PYTHONHASHSEED`.
   - Compute `valid = valid_status_tokens(trees=trees, not_trees=not_trees)`.
   - Accept a token if `tok.lower() in valid` or `tok.lower().replace("_", "-") in valid`.
   - On the first unrecognized token in input order, compute `close = difflib.get_close_matches(tok.lower().replace("_", "-"), sorted(valid), n=1, cutoff=0.6)` and raise `ValueError` quoting the flag (`flag`), the unrecognized token verbatim, an optional `Did you mean '<close[0]>'?` hint, and `Valid statuses: <comma-separated sorted valid tokens>.`.
3. Update `agent_workflows/attention.py::parse_status_filters(raw_statuses: Sequence[str] | None, *, trees: Optional[Collection[str]] = None, not_trees: Optional[Collection[str]] = None) -> set[str]`:
   - Call `validate_status_tokens(raw_statuses, flag="--status", trees=trees, not_trees=not_trees)` before delegating to `_sel.parse_status_filters(raw_statuses)`.
4. In `agent_workflows/attention.py::run` (inside the existing `try ... except ValueError` block around `_att_sel.parse_selector_namespace(args)`) and defensively in `_run_with_scan_once` when `selector_spec is None` (wrapped in the same `try ... except ValueError` exit-`2` handler as `run`, emitting a `cannot-run` `CommandResult` in `--agent`/`--json` mode and `fail` text on `stderr` with exit code `2` in human/list modes):
   - Read raw `status` (`getattr(args, "status", None)`) and raw `not_status` (`getattr(args, "not_status", None)` falling back to `getattr(args, "status_not", None)`).
   - Call `validate_status_tokens(raw_status, flag="--status", trees=selector_spec.types, not_trees=selector_spec.not_types)`.
   - Call `validate_status_tokens(raw_not_status, flag="--not-status", trees=selector_spec.types, not_trees=selector_spec.not_types)`.
   - Existing `except ValueError` in `run` (and the matching handler in `_run_with_scan_once`) emits `CommandResult(command="attention", status="cannot-run", exit_code=2, summary=msg)` in `--agent`/`--json` mode and writes `fail` diagnostic text to `stderr` with exit code `2` (`EXIT_CANNOT_RUN`) in human and list modes (`stdout` remains 0 bytes).

### 2. Render full canonical native status names without truncation (`E-02`)

1. In `agent_workflows/attention.py`:
   - Update `_abbrev_status(native_status: str) -> str` to return `native_status or ""` (removing the 8-character slice and the `_STATUS_ABBREV` `implmntg`/`implmntd` remapping that only existed to work around the 8-character cap).
   - In `render_table`, compute `status_w = max(8, max((len(_abbrev_status(it.native_status)) for it in visible), default=8))`, matching how `set_w`, `path_w`, `num_w`, `id6_w`, `run_w`, `oq_w`, `exec_w`, and `valid_w` are computed.
   - Change `st_hdr` from `"  " + "Status".ljust(8)` to `"  " + "Status".ljust(status_w)`.
   - Add parameter `status_w: int = 8` to `_render_table_row`, pass `status_w=status_w` from `render_table`, and change `st_col = st_marker + T.pad_visible(st_styled, 8)` to `st_col = st_marker + T.pad_visible(st_styled, max(status_w, len(st_raw)))`.
2. In `tests/test_attention.py`:
   - Update all exact-line table snapshots affected by dynamic `Status` width, including the multi-status table (`to-revie` / `implmntg` -> `to-review` / `implementing`, widening `status_w` to `12`), the OQ table (`to-revie` -> `to-review`, widening `status_w` to `9`), and the runs-column table (`to-revie` -> `to-review`, widening `status_w` to `9` across header and all four rows).
   - Update the status-column width test (previously asserting `len(att._abbrev_status(status)) <= 8` for `implementing`/`implemented`) to assert full canonical names (`implementing`, `implemented`, `to-review`, `superseded`, `not-executed`, `auto-approved`) appear untruncated with uniform visible row widths across the table.

### 3. Expand `approved` on `plans` to match `auto-approved` and sync help/docs (`E-03`)

1. In `agent_workflows/selectors.py::matches_status`:
   - When `tree == "plans"` and `"approved"` is in `status_filters`: check `ns in ipd_schema.READY_TO_EXECUTE` (importing `ipd_schema` lazily or at top level without creating an import cycle) and return `True` when satisfied.
   - Because `selectors.filter_records` applies `spec.statuses` before `spec.not_statuses`:
     - `-s approved` matches both `approved` and `auto-approved` plans.
     - `-s auto-approved` matches only `auto-approved` plans.
     - `-s approved -S auto-approved` matches strictly human-`approved` plans.
     - `-S approved` excludes both `approved` and `auto-approved` plans symmetrically.
     - Non-plan records (such as `specs` with `native_status == "approved"`) are unaffected.
2. In `agent_workflows/cli.py`:
   - In `_run_find_impl`, when `"plans"` is in `types` and `"approved"` is in `selector_spec.statuses` (or `selector_spec.not_statuses`), set `_push_status = None` (or `_push_status_not = None`) so SQLite exact-status pushdown does not drop `auto-approved` plans before `selectors.filter_records` runs.
   - In `_run_plans` (`aw ipd board`), when `"approved"` is in `want_statuses_norm` (or `status_not_set`), skip the exact `single_want_status` / `status_not_set` pre-filter on `plans_mod.scan` and on the post-scan list comprehension, and widen the `_board_sel.filter_records` guard (`if (not selector_spec.is_empty or want_statuses_norm or want_att_classes or status_not_set or not_att_classes) and records:`) so both modern `-s`/`-S` and legacy `status_filter`/`status_not_filter` paths route through `_board_sel.filter_records` and agree with `aw attention -s approved`.
3. Documentation and CLI help sync:
   - Update `agent_workflows/selectors.py::add_selector_args` (`-s`/`--status` and `-S`/`--not-status` help strings) and `agent_workflows/cli.py::_DESCRIPTIONS["next"]` to state that unknown status tokens fail closed (exit `2`), that `-s approved` matches both human `approved` and automated `auto-approved` plans (`ipd_schema.READY_TO_EXECUTE`), and that `-s approved -S auto-approved` isolates strictly human-approved plans.
   - Update `docs/cli-output-contract.md#16. Artifact Selector Flags` (specifically `### 16.1 Uniform Flag Matrix` and `### 16.3 Evaluation Semantics`) with the same contract and the explicit distinction between human `approved` and automated `auto-approved`.

### 4. Delegate unrecognized subcommand flags to the active subparser in `agent_workflows/cli.py` (`E-04`)

1. Add proposed method `_resolve_active_subparser(self, namespace: argparse.Namespace, raw_args: Sequence[str], unrecognized: Sequence[str]) -> argparse.ArgumentParser` on `agent_workflows/cli.py::_AwArgumentParser`:
   - Compute `first_bad_idx`: scan `raw_args` for the earliest token matching `unrecognized[0]` verbatim, or (when `unrecognized[0]` is a single-dash short flag such as `-Z` from bundled `-aZ`) a single-dash token ending with `unrecognized[0][1:]`; default to `len(raw_args)` if not found.
   - Start at `cur = self` and `search_from = 0`.
   - Loop while `cur` has an `argparse._SubParsersAction` action `sub_act`:
     - Read `chosen = getattr(namespace, sub_act.dest, None)`.
     - If not `isinstance(chosen, str)` or `chosen not in sub_act._name_parser_map`, stop.
     - Perform an option-aware scan of `raw_args` starting at `search_from`: stop at `"--"`; when a token starts with `"-"` (and is not `"-"`), look up `tok.split("=", 1)[0]` in `cur._option_string_actions`, and when `"=" not in tok`, advance past its consumed value tokens (`1` for `nargs is None`, `nargs` for integer `nargs`, or `1` for `nargs == "?"` if the next token does not start with `"-"`) so option values (for example `aw --fields att --bogus-flag att`) are never mistaken for a subcommand token.
     - Record the first non-option token equal to `chosen` as `chosen_idx`. If `chosen_idx` is `None` or `chosen_idx > first_bad_idx`, stop (the unrecognized argument occurred before this subcommand, so `cur` owns the error).
     - Advance `cur = sub_act._name_parser_map[chosen]` and `search_from = chosen_idx + 1`.
   - Return `cur`.
2. Add proposed override `parse_args(self, args=None, namespace=None)` on `agent_workflows/cli.py::_AwArgumentParser`:
   - Normalize `raw_args = list(sys.argv[1:] if args is None else args)`.
   - Call `parsed, argv = self.parse_known_args(raw_args, namespace)`.
   - If `argv`:
     - Format `msg = f"unrecognized arguments: {' '.join(argv)}"`.
     - If `self.exit_on_error`: resolve `target = self._resolve_active_subparser(parsed, raw_args, argv)` and call `target.error(msg)`.
     - Otherwise raise `argparse.ArgumentError(None, msg)`.
   - Return `parsed`.

```mermaid
flowchart TD
    A["_AwArgumentParser.parse_args(raw_args)"] --> B["parsed, unrecognized = parse_known_args(raw_args)"]
    B --> C{"unrecognized non-empty?"}
    C -->|No| D["Return parsed"]
    C -->|Yes| E["Walk _SubParsersAction chain on parsed (skipping option values)"]
    E --> F{"Matched subcommand token appears before first unrecognized token?"}
    F -->|Yes| G["Descend to child subparser and continue"]
    G --> E
    F -->|No| H["Stop descending; call current parser's .error(msg)"]
```

### 5. Behavioral tests and full verification (`E-05`)

1. **`tests/test_attention.py`**:
   - Add behavioral CLI tests invoking `aw attention` / `aw att` with unknown and truncated tokens (`-s bogus`, `-S supersed`, `-s to-revie`, `-t plan -s open`) across human mode, `--id6-only`, `--agent`, and `--json`, asserting exit code `2`, empty `stdout` in human/`--id6-only` mode, stderr/summary naming the invalid token, close-match suggestion (`superseded`, `to-review`), and valid status names.
   - Add behavioral test rendering a table containing `to-review`, `auto-approved`, `superseded`, `not-executed`, `implementing`, and `implemented`, asserting each full canonical status appears untruncated and passing each displayed status token back into `aw attention -s <token> --id6-only` and `-S <token> --id6-only` succeeds with exit code `0` and the expected item IDs.
   - Add behavioral CLI tests for `approved` and `auto-approved` plans under `aw attention -s approved -t plan --id6-only`, `aw attention -s auto-approved -t plan --id6-only`, `aw attention -s approved -S auto-approved -t plan --id6-only`, and `aw attention -S approved -t plan --id6-only`, asserting exact returned item IDs.
2. **`tests/test_normalized_selectors.py`**:
   - Add unit tests for `selectors.matches_status` and `selectors.filter_records` verifying that `approved` matches both `approved` and `auto-approved` on `plans`, `auto-approved` matches only `auto-approved`, `statuses={"approved"}` with `not_statuses={"auto-approved"}` isolates human `approved`, `not_statuses={"approved"}` excludes both, and `specs` `approved` is unaffected.
   - Add behavioral cross-command CLI parity tests driving `cli.main` on `aw att`, `aw find plans`, and `aw ipd board` with `-s approved`, `-s auto-approved`, `-s approved -S auto-approved`, and `-S approved` against a fixture repo containing both `approved` and `auto-approved` plans, asserting identical matched plan IDs across all three commands.
3. **`tests/test_usage_refusal_agent_record.py`**:
   - Add behavioral CLI tests invoking `["att", "--bogus-flag"]`, `["attention", "--bogus-flag"]`, `["ipd", "lint", "--bogus-flag"]`, `["--bogus-flag", "att"]`, `["--fields", "att", "--bogus-flag", "att"]`, and `["ipd", "--bogus-flag", "lint"]` in human, `--agent`, and `--json` modes, asserting exit code `2`, subcommand usage vs enclosing parser usage, `Next  aw next --help` / `Next  aw ipd lint --help` / `Next  aw ipd --help` / `Next  aw --help`, and matching `cmd` and `next` fields in `--agent` and `--json` payloads.

## Deferred / out of scope (with reason)

- None. All four acceptance criteria of backlog item `77voz-cim13` are covered in this plan.

## Scope check

- Over-scope: none. Every path in `Scope-Paths` (`agent_workflows/attention.py`, `agent_workflows/selectors.py`, `agent_workflows/cli.py`, `docs/cli-output-contract.md`, `tests/test_attention.py`, `tests/test_normalized_selectors.py`, `tests/test_usage_refusal_agent_record.py`) directly implements, documents, or tests the four acceptance criteria of `77voz-cim13`.
- Under-scope: none. `agent_workflows/completion.py::status_candidates` already derives cross-tree (`"all"`) status completions dynamically from `agent_workflows/attention.py::selector_vocabulary`, so no separate edit to `completion.py` is required.

## Required tests / validation

- Static lint on modified files: `python3 -m ruff check --select F agent_workflows/attention.py agent_workflows/selectors.py agent_workflows/cli.py tests/test_attention.py tests/test_normalized_selectors.py tests/test_usage_refusal_agent_record.py` (expect exit `0`, `All checks passed!`).
- Static type check on modified source modules: `python3 -m mypy agent_workflows/attention.py agent_workflows/selectors.py agent_workflows/cli.py` (expect exit `0`, `Success: no issues found in 3 source files`).
- Targeted behavioral test suites: `python3 -m pytest tests/test_attention.py tests/test_normalized_selectors.py tests/test_usage_refusal_agent_record.py tests/test_fields_flag_reach.py tests/test_plans_board.py` (expect exit `0`).
- Full repository test suite (bare invocation): `python3 -m pytest` (expect exit `0`; if exit `1` occurs solely from the core-tier wall-time budget under host load, corroborate with `aw suite` exit `0` and paste both summaries).
- Repository integrity checks: `aw check meta` (expect exit `0`) and `aw sanitize --agent` (expect exit `0`, `findings: 0`).

## Spec / documentation sync

- Update `docs/cli-output-contract.md#16. Artifact Selector Flags` (specifically `### 16.1 Uniform Flag Matrix` and `### 16.3 Evaluation Semantics`) to document `aw attention` fail-closed `-s`/`-S` status validation and the `approved`/`auto-approved` matching contract (`ipd_schema.READY_TO_EXECUTE` under `-s approved`, with `-s approved -S auto-approved` for strictly human-approved plans).
- Update CLI help text in `agent_workflows/selectors.py::add_selector_args` and `agent_workflows/cli.py::_DESCRIPTIONS["next"]`.
- No amendment to implemented spec `12com-duv52` is required because `12com-duv52` R-01 and R-02 preserve `selectors.py` as the single status-filter authority without pinning the `auto-approved` sub-semantics or forbidding fail-closed status validation in `aw attention`.

## Open questions

### OQ-01: Should `-s approved` match `auto-approved` plans, or should `-s approved` stay exact with a separate `ready-to-execute` filter token?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Expand `approved` in `agent_workflows/selectors.py::matches_status` on `plans` records to match `ipd_schema.READY_TO_EXECUTE` (`approved` and `auto-approved`), with symmetric exclusion under `-S approved`, exact automated matching under `-s auto-approved`, and strictly human-approved selection via `-s approved -S auto-approved`. This directly fixes the headline defect in backlog item `77voz-cim13` ("aw attention omits auto-approved under -s approved") and prevents operators piping `aw attention -s approved --id6-only` into `aw oc run` or `aw agy run` from silently dropping runnable `auto-approved` prerequisites, without inventing a new non-native filter token. Placing the rule in `selectors.matches_status` and adjusting exact-status pushdowns in `cli._run_find_impl` and `cli._run_plans` preserves single-authority parity across all artifact-selecting verbs (spec `12com-duv52` R-01 and R-02), while `--help` and `docs/cli-output-contract.md` document the exact distinction between human `approved` and automated `auto-approved` (spec `76hik-sih74` Section 4.5). Rejected alternative: keeping `-s approved` exact and adding a new `ready-to-execute` token, which leaves `aw attention -s approved` omitting runnable `auto-approved` plans unless operators learn a synthetic filter name. Recommendation strength: strong.

### OQ-02: Should the `aw attention` table widen the `Status` column dynamically for full canonical status names or keep 8-character abbreviations?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Widen the `Status` column dynamically (`status_w = max(8, max_visible_status_len)`) and render full canonical native status names without truncation. `agent_workflows/attention.py::render_table` already sizes eight sibling column widths dynamically (`SetID`, `Path`, `N`, `ID`, `Run`, `OQs`, `Exec`, `Valid`), including full run states (`already-landed`, `awaiting-human`). The longest native status across all tracked trees in `agent_workflows/attention_contract.py::CLASS_MAPS` is 13 characters (`auto-approved`), so tables with short statuses remain at width 8 while longer statuses grow by 1 to 5 characters. Rejected alternative: keeping 8-character abbreviations and adding them to `-s`/`-S`, which would invent a non-canonical parallel status vocabulary (`supersed`, `to-revie`, `auto-app`, `implmntg`, `implmntd`) and diverge from `aw set`, `aw find -s`, and `aw ipd board -s`. Recommendation strength: very strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/attention.py` showing `valid_status_tokens`, `validate_status_tokens`, `parse_status_filters` validation, and `run`/`_run_with_scan_once` validation hooks, together with pasted CLI output and exit code `2` for `aw attention -S supersed` and `aw attention -t plan -s open` (showing the unknown token, close-match hint where applicable, and valid status list), plus passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/attention.py` and `python3 -m mypy agent_workflows/attention.py`.
  - Observed evidence:
    Diff excerpt (`git diff agent_workflows/attention.py`):
    ```diff
    +import difflib
    ...
    +def valid_status_tokens(
    +    trees: Optional[Collection[str]] = None,
    +    *,
    +    not_trees: Optional[Collection[str]] = None,
    +) -> FrozenSet[str]:
    +    norm_trees = {
    +        _sel.TYPE_ALIASES.get(str(t).strip().lower(), str(t).strip().lower())
    +        for t in (trees or ())
    +        if str(t).strip()
    +    }
    +    norm_not_trees = {
    +        _sel.TYPE_ALIASES.get(str(t).strip().lower(), str(t).strip().lower())
    +        for t in (not_trees or ())
    +        if str(t).strip()
    +    }
    +    if norm_trees:
    +        selected = {t for t in norm_trees if t in A.CLASS_MAPS and t != "lanes"}
    +    else:
    +        selected = set(A.TRACKED_TREES)
    +    if norm_not_trees:
    +        selected -= norm_not_trees
    +    if not selected:
    +        selected = set(A.TRACKED_TREES)
    +    tokens: set[str] = set()
    +    for tree in selected:
    +        for native_st in A.CLASS_MAPS.get(tree, {}):
    +            tokens.add(native_st.lower())
    +    if "plans" in selected:
    +        tokens.add("pending")
    +    if "research" in selected:
    +        for pipe_st in A._PROMPT_PIPELINE_MAP:
    +            tokens.add(pipe_st.lower())
    +        for legacy_st in research_contract.STATUS_NORMALIZATIONS:
    +            tokens.add(legacy_st.lower())
    +    for att_cls in A.ATTENTION_CLASSES:
    +        tokens.add(att_cls.lower())
    +    return frozenset(tokens)
    +
    +def validate_status_tokens(raw_statuses, *, flag="--status", trees=None, not_trees=None) -> None:
    +    # iterates raw_items split on commas in deterministic input order, uses difflib.get_close_matches(..., n=1, cutoff=0.6)
    +    raise ValueError(f"Unrecognized {flag} '{tok}'.{hint} Valid statuses: {valid_str}.")
    +
    +def parse_status_filters(raw_statuses, *, trees=None, not_trees=None) -> set[str]:
    +    validate_status_tokens(raw_statuses, flag="--status", trees=trees, not_trees=not_trees)
    +    return _sel.parse_status_filters(raw_statuses)
    ```
    Both `run` and `_run_with_scan_once` (when `selector_spec is None`) call `validate_status_tokens` on raw `status` (`flag="--status"`) and raw `not_status` / `status_not` (`flag="--not-status"`) inside the `try ... except ValueError` exit-`2` handler.

    CLI output:
    ```text
    $ python3 -m agent_workflows attention -S supersed
    FAIL     aw attention: Unrecognized --not-status 'supersed'. Did you mean 'superseded'? Valid statuses: active, approved, archive, auto-approved, blocked, deferred, done, draft, executed, graduated, implemented, implementing, intake, not-executed, open, parked, partial, pending, planned, ready, reference, reusable, reviewed, shipped, superseded, synthesized, to-review, todo, unrun.
    EXIT=2

    $ python3 -m agent_workflows attention -t plan -s open
    FAIL     aw attention: Unrecognized --status 'open'. Valid statuses: active, approved, auto-approved, blocked, done, draft, executed, not-executed, parked, pending, ready, reusable, reviewed, superseded, to-review.
    EXIT=2

    $ python3 -m ruff check --select F agent_workflows/attention.py && python3 -m mypy agent_workflows/attention.py
    All checks passed!
    Success: no issues found in 1 source file
    EXIT=0
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/attention.py` showing `_abbrev_status` returning full status names, dynamic `status_w = max(8, ...)` in `render_table`, and `status_w` padding in `_render_table_row`, together with pasted `aw attention` (or `aw attention --all`) table output containing at least one status longer than 8 characters (`to-review`, `auto-approved`, `superseded`, `not-executed`, or `implementing`) rendered untruncated with aligned columns, plus the passing output (exit `0`) of `python3 -m pytest tests/test_attention.py -k "table or abbrev"`.
  - Observed evidence:
    Diff excerpt (`git diff agent_workflows/attention.py`):
    ```diff
    -def _abbrev_status(native_status: str) -> str:
    -    st = native_status or ""
    -    return _STATUS_ABBREV.get(st.lower(), st[:8])
    +def _abbrev_status(native_status: str) -> str:
    +    """Return the canonical native status name for the Status column without truncation."""
    +    return native_status or ""
    ...
    +    status_w: int = 8,
    ...
    -    st_col = st_marker + T.pad_visible(st_styled, 8)
    +    st_col = st_marker + T.pad_visible(st_styled, max(status_w, len(st_raw)))
    ...
    +    status_w = max(
    +        8, max((len(_abbrev_status(it.native_status)) for it in visible), default=8)
    +    )
    -    st_hdr = "  " + "Status".ljust(8)
    +    st_hdr = "  " + "Status".ljust(status_w)
    ...
    +                status_w=status_w,
    ```
    Table output (`python3 -m agent_workflows attention --all --color -s to-review,not-executed,implementing` with ANSI stripped):
    ```text
    Type     SetID         N  ID            Status       Run Priority Blocks Readiness OQs Exec Valid Date     Deps
    plan     verify-1041   00 22gav-mon60 ∅ not-executed -   -             - -           -    -     - 20260712 -
    plan     docassess     00 59nux-wax51 ∅ not-executed -   -             - -           -    -     - 20260719 -
    plan     hostprompt    02 23qup-qot76 ◔ to-review    -   low           - -         0/1  0/5   0/5 20261207 79qed-xof87
    plan     hostprompt    03 32wub-tic83 ◔ to-review    -   low           - -           -  0/5   0/5 20261207 23qup-qot76
    EXIT=0
    ```
    Targeted pytest:
    ```text
    $ python3 -m pytest tests/test_attention.py -k "table or abbrev"
    7 passed in 3.03s
    EXIT=0
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `git diff agent_workflows/selectors.py agent_workflows/cli.py docs/cli-output-contract.md` showing `ipd_schema.READY_TO_EXECUTE` matching in `selectors.matches_status`, aligned pushdown and `filter_records` guard handling in `cli._run_find_impl` and `cli._run_plans`, updated CLI help text, and updated `docs/cli-output-contract.md#16. Artifact Selector Flags`, together with pasted CLI output (exit `0`) against a temporary fixture repository (`--dir <tmp-repo>` containing both an `approved` plan and an `auto-approved` plan, or the corresponding behavioral test output) demonstrating `aw attention -s approved -t plan --id6-only` returning both `approved` and `auto-approved` plans, `-s approved -S auto-approved` returning only human `approved`, and `-s auto-approved` returning only `auto-approved`, plus passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/selectors.py agent_workflows/cli.py` and `python3 -m mypy agent_workflows/selectors.py agent_workflows/cli.py`.
  - Observed evidence:
    Diff excerpt (`agent_workflows/selectors.py`, `agent_workflows/cli.py`, `docs/cli-output-contract.md`):
    ```diff
    +    tree_raw = (getattr(it, "tree", None) or "").lower()
    +    tree = TYPE_ALIASES.get(tree_raw, tree_raw)
    +    if tree == "plans" and "approved" in status_filters:
    +        from agent_workflows import ipd_schema as _ipd_schema
    +        if ns in _ipd_schema.READY_TO_EXECUTE or ns.replace("_", "-") in _ipd_schema.READY_TO_EXECUTE:
    +            return True
    ```
    In `agent_workflows/cli.py`: `_run_plans` skips exact `single_want_status` / `push_status_not` pre-filtering when `"approved"` is included/excluded and widens the `_board_sel.filter_records` guard to include `want_statuses_norm`, `want_att_classes`, `status_not_set`, `not_att_classes`; `_run_find_impl` skips `_push_status` / `_push_status_not` when `"plans" in types` and `"approved"` is in `statuses` / `not_statuses`; `_DESCRIPTIONS["next"]`, `selectors.add_selector_args`, and `docs/cli-output-contract.md` (`### 16.1` and `### 16.3`) document fail-closed validation and the human `approved` vs automated `auto-approved` distinction.

    Temporary fixture repo CLI output (fixture containing `plap01` `approved`, `plau02` `auto-approved`, `plrv03` `reviewed`):
    ```text
    CMD: aw attention -s approved -t plan --id6-only -> exit=0, stdout=['plap01', 'plau02']
    CMD: aw attention -s approved -S auto-approved -t plan --id6-only -> exit=0, stdout=['plap01']
    CMD: aw attention -s auto-approved -t plan --id6-only -> exit=0, stdout=['plau02']
    CMD: aw attention -S approved -t plan --id6-only -> exit=0, stdout=['plrv03']
    ```
    Static checks:
    ```text
    $ python3 -m ruff check --select F agent_workflows/selectors.py agent_workflows/cli.py && python3 -m mypy agent_workflows/selectors.py agent_workflows/cli.py
    All checks passed!
    Success: no issues found in 2 source files
    EXIT=0
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `git diff agent_workflows/cli.py` showing `_AwArgumentParser._resolve_active_subparser` (with option-aware scanning and bundled short-flag matching) and `_AwArgumentParser.parse_args`, together with pasted CLI output and exit code `2` for (1) `aw att --bogus-flag`, (2) `aw ipd lint --bogus-flag`, (3) `aw --bogus-flag att`, (4) `aw --fields att --bogus-flag att`, (5) `aw ipd --bogus-flag lint`, and (6) `aw att --bogus-flag --agent` (showing subcommand usage + `Next  aw next --help` / `Next  aw ipd lint --help`, enclosing parser `Next  aw --help` / `Next  aw ipd --help` for pre-subcommand flags, and `cmd: "next"`, `next: "aw next --help"` in `--agent` mode), plus passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/cli.py` and `python3 -m mypy agent_workflows/cli.py`.
  - Observed evidence:
    Diff excerpt (`git diff agent_workflows/cli.py`):
    Added `_AwArgumentParser._resolve_active_subparser` (matching exact or bundled short flags for `first_bad_idx`, walking `_SubParsersAction` with option-aware value-token skipping across `cur._option_string_actions`) and `_AwArgumentParser.parse_args` (delegating unrecognized arguments to `target.error(msg)` when `self.exit_on_error` is True).

    CLI outputs (all exit `2`):
    ```text
    (1) python3 -m agent_workflows att --bogus-flag
    usage: agent-workflows next [-h] ... [selectors ...]
    agent-workflows next: error: unrecognized arguments: --bogus-flag
    Next  aw next --help
    EXIT=2

    (2) python3 -m agent_workflows ipd lint --bogus-flag
    usage: agent-workflows ipd lint [-h] ... [path ...]
    agent-workflows ipd lint: error: unrecognized arguments: --bogus-flag
    Next  aw ipd lint --help
    EXIT=2

    (3) python3 -m agent_workflows --bogus-flag att
    usage: agent-workflows [-h] ... <command> ...
    agent-workflows: error: unrecognized arguments: --bogus-flag
    Next  aw --help
    EXIT=2

    (4) python3 -m agent_workflows --fields att --bogus-flag att
    usage: agent-workflows [-h] ... <command> ...
    agent-workflows: error: unrecognized arguments: --bogus-flag
    Next  aw --help
    EXIT=2

    (5) python3 -m agent_workflows ipd --bogus-flag lint
    usage: agent-workflows ipd [-h] ... {lint,scaffold,...} ...
    agent-workflows ipd: error: unrecognized arguments: --bogus-flag
    Next  aw ipd --help
    EXIT=2

    (6) python3 -m agent_workflows att --bogus-flag --agent
    usage: agent-workflows next [-h] ... [selectors ...]
    agent-workflows next: error: unrecognized arguments: --bogus-flag
    Next  aw next --help
    {"schema":"aw.agent/v1","kind":"error","cmd":"next","outcome":"cannot-run","exit":2,"verified":false,"complete":false,"findings":0,"next":"aw next --help"}
    EXIT=2

    $ python3 -m ruff check --select F agent_workflows/cli.py && python3 -m mypy agent_workflows/cli.py
    All checks passed!
    Success: no issues found in 1 source file
    EXIT=0
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste the names of all added and updated behavioral test functions across `tests/test_attention.py`, `tests/test_normalized_selectors.py`, and `tests/test_usage_refusal_agent_record.py`, together with the exit code and summary output of every command in `## Required tests / validation`: (1) `python3 -m ruff check --select F agent_workflows/attention.py agent_workflows/selectors.py agent_workflows/cli.py tests/test_attention.py tests/test_normalized_selectors.py tests/test_usage_refusal_agent_record.py`; (2) `python3 -m mypy agent_workflows/attention.py agent_workflows/selectors.py agent_workflows/cli.py`; (3) `python3 -m pytest tests/test_attention.py tests/test_normalized_selectors.py tests/test_usage_refusal_agent_record.py tests/test_fields_flag_reach.py tests/test_plans_board.py`; (4) bare `python3 -m pytest` (plus `aw suite` if the core-tier wall-time budget triggers under host load); (5) `aw check meta`; and (6) `aw sanitize --agent`.
  - Observed evidence:
    Updated behavioral tests in `tests/test_attention.py`:
    - `AttentionTableFormattingAndSortingTests::test_table_formatting_and_sorting`
    - `ExecValidAndDepsColumnsTests::test_render_table_colors_and_runs_mode`
    - `StatusAndReadinessColumnCollisionTests::test_status_and_readiness_column_collisions`

    Added behavioral tests:
    - `tests/test_attention.py`:
      - `AttentionStatusValidationDisplayAndApprovedTests::test_status_filter_validation_fail_closed_across_modes`
      - `AttentionStatusValidationDisplayAndApprovedTests::test_table_renders_full_statuses_and_round_trips_into_filters`
      - `AttentionStatusValidationDisplayAndApprovedTests::test_approved_and_auto_approved_plan_cli_filtering`
    - `tests/test_normalized_selectors.py`:
      - `ApprovedAutoApprovedParityTests::test_matches_status_and_filter_records_approved_expansion`
      - `ApprovedAutoApprovedParityTests::test_cross_command_approved_auto_approved_cli_parity`
    - `tests/test_usage_refusal_agent_record.py`:
      - `test_unrecognized_subcommand_flag_emits_subcommand_help_and_records`
      - `test_bundled_short_unrecognized_flag_routes_to_active_subparser`

    Validation command summaries:
    1. `python3 -m ruff check --select F agent_workflows/attention.py agent_workflows/selectors.py agent_workflows/cli.py tests/test_attention.py tests/test_normalized_selectors.py tests/test_usage_refusal_agent_record.py`: exit `0`, `All checks passed!`
    2. `python3 -m mypy agent_workflows/attention.py agent_workflows/selectors.py agent_workflows/cli.py`: exit `0`, `Success: no issues found in 3 source files`
    3. `python3 -m pytest tests/test_attention.py tests/test_normalized_selectors.py tests/test_usage_refusal_agent_record.py tests/test_fields_flag_reach.py tests/test_plans_board.py`: exit `0`, `363 passed in 7.53s`
    4. Bare `python3 -m pytest`: `4416 passed, 1 skipped, 11 warnings in 89.72s (0:01:29)` (exit `1` solely from `CORE TIER BUDGET EXCEEDED` at host 1-minute load average 6.53 on 12 CPUs); corroborated with `python3 -m agent_workflows suite`: exit `0`, `4416 passed, 1 skipped, 11 warnings in 68.24s (0:01:08)`
    5. `python3 -m agent_workflows check meta`: exit `0`, `0 metadata drift findings across 3925 record(s)`
    6. `python3 -m agent_workflows sanitize --agent`: exit `0`, `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11862,"findings":0,"evidence":["leak-scan"],"next":null}`
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: all open questions (`OQ-01`, `OQ-02`) are resolved and non-blocking.
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/attention.py`, `agent_workflows/selectors.py`, `agent_workflows/cli.py`, `docs/cli-output-contract.md`, `tests/test_attention.py`, `tests/test_normalized_selectors.py`, `tests/test_usage_refusal_agent_record.py`). Do not expand scope casually; if the work genuinely requires editing a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with pasted command output before finalization. Never claim a test or static check passed without running it on the final code and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 52peq-maz16 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` or `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 52peq-maz16 --actor <agent/model>` before editing, then run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 52peq-maz16 --actor <agent/model> --message "<summary>" --apply` on completion.
