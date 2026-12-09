---
id: 69gic-gum68
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/69gic-gum68.jsonl; use `aw show 69gic-gum68`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Handle non-UTF-8 decode errors in aw search and aw ipd board

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Backlog `98yar-deg85` (`Work-Kind: bug`, `Blocks-Release: next`, split from Implementation Plan Document (IPD) `27has-bay80` / backlog `94hop-mip62`) reports unhandled `UnicodeDecodeError` crashes in `aw search` and `aw ipd board` when a record file contains non-UTF-8 bytes. `agent_workflows/cli.py::_run_search` reads every candidate record with `p.read_text(encoding="utf-8")` inside `except OSError: continue`. `agent_workflows/plans.py::scan` (filesystem fallback) and `agent_workflows/plans.py::read_set` also call `read_text(encoding="utf-8")` inside `except OSError:`. Because `UnicodeDecodeError` inherits from `ValueError` rather than `OSError`, non-UTF-8 bytes crash both readers with an unhandled traceback. In addition, on metadata-v2 repositories where `.aw/records/meta/` exists, `agent_workflows/plans.py::_scan_db_first` reads only `artifact_meta.query(...).rows` and discards `QueryResult.incomplete` and unindexed files, silently omitting unindexed non-UTF-8 files and corrupt-log records while reporting `outcome: "clean"` and `complete: true`.

## Scope

IN:
1. Add behavioral regression tests in `tests/test_cli_search.py`, `tests/test_plans_board.py`, and `tests/test_readers_cache_parity.py::test_invalid_replacement_reported_not_omitted_or_stale` to pin both defects before changing production code.
2. Harden `agent_workflows/plans.py`: add `BOARD_UNREADABLE_RECORD_RULE`, `BOARD_INCOMPLETE_RECORD_RULE`, `PlanScanIssue`, and `PlanScanResult(list)` (preserving `List[PlanRecord]` behavior while exposing `.invalid_records`); catch `(OSError, UnicodeDecodeError)` in `read_set` (returning `(None, None)`) and in `scan`'s filesystem walk (withholding unreadable records and recording `board.unreadable-record` issues instead of falling through to `read_set` or emitting `(no status)` rows); and update `_scan_db_first` to check `artifact_meta.query_unindexed_record_files(project_context=ctx)` inside the existing `scan_once()` block (preserving zero `Path.glob`, zero Markdown opens, and O(1) `Path.resolve()` calls on clean repositories) so unindexed non-UTF-8 records emit `board.unreadable-record` and corrupt-log records emit `board.incomplete-record`.
3. Surface scan diagnostics in `agent_workflows/cli.py::_run_plans` (`aw ipd board`) across `--agent`, `--json`, and human output modes (both populated and empty boards), keeping `exit_contract=(0, 2)` (exit `0`), setting `status="partial"` and `complete=False` with next action `"aw check meta --agent"` when any scan issue exists, and keeping clean output byte-identical.
4. Harden `agent_workflows/cli.py::_run_search` and `_emit_bounded_agent_record` (`aw search`): catch `(OSError, UnicodeDecodeError)` on `p.read_text(encoding="utf-8")`, withhold unreadable files, record `search.unreadable-record` warning diagnostics, surface them across `--agent`, `--json`, `--paths`, `--files-only`, `--short`, and human output (both `hits > 0` at exit `0` and `hits == 0` at exit `1`), preserve `complete=False` and `outcome="partial"` in `_emit_bounded_agent_record` when unreadable records were skipped, keep `stdout` strictly pure paths/filenames on `--paths` and `--files-only` (writing warnings to `stderr`), and keep clean output byte-identical.

OUT: altering `agent_workflows/artifact_meta.py` (`query`, `_load_sources`, `query_unindexed_record_files`), altering `agent_workflows/selectors.py`, altering `agent_workflows/renderers.py`, changing `exit_contract` in `agent_workflows/command_surface.py` for `"search"` `(0, 1, 2)` or `"ipd board"` `(0, 2)`, changing `PermissionError` (`chmod 0`) behavior in `artifact_meta._load_sources`, or forcing `plans._scan_db_first` to open Markdown files on a metadata-v2 repository when `meta/<id6>.jsonl` is intact (which would violate `tests/test_query_commands_perf.py`).

## Goal

Prevent `aw search` and `aw ipd board` from crashing with `UnicodeDecodeError` or silently omitting unreadable and corrupt-log records, so both commands report structured warning diagnostics, mark partial answers with `complete: false` and `outcome: "partial"`, and keep answering for all readable records.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Pin defects, harden plans.scan and command-line interface (CLI) surfaces, and verify gates

- [x] E-01 Before modifying `agent_workflows/`, add behavioral regression tests in `tests/test_cli_search.py`, `tests/test_plans_board.py`, and `tests/test_readers_cache_parity.py::test_invalid_replacement_reported_not_omitted_or_stale` covering:
  (1) `aw search` on a repository containing a non-UTF-8 record file (`b"\xff\xfe\x00\x00unparseable-record"`) alongside readable matching records, tested across `--agent`, `--agent --verbose`, `--json`, `--paths`, `--files-only`, `--short`, and default human output, plus the zero-hit unreadable case (`hits == 0`, exit `1`, `outcome: "partial"`, `complete: false`) and `--limit` truncation with an unreadable file;
  (2) `plans.read_set` returning `(None, None)` on a non-UTF-8 file, `plans.scan` on a legacy `.agents/plans/` repository with a non-UTF-8 plan withholding the unreadable file and recording `board.unreadable-record` while returning readable plans, and `aw ipd board` across `--agent`, `--agent --verbose`, `--json`, and human output (both with readable plans present and when every scanned plan is unreadable);
  (3) `aw ipd board` on a metadata-v2 repository with a corrupt `meta/<id6>.jsonl` log (valid Markdown -> `board.incomplete-record`; non-UTF-8 Markdown -> `board.unreadable-record`), an unindexed non-UTF-8 plan or prompt (with and without filename `id6` -> `board.unreadable-record`), and `--pending` disposition scoping (unreadable file in `executed/` does not produce a diagnostic for `--pending`);
  (4) extending `tests/test_readers_cache_parity.py::test_invalid_replacement_reported_not_omitted_or_stale` to verify `aw search` on Case 1 (non-UTF-8 `plan_p`) and `aw ipd board --agent` on Case 2 (corrupt `meta/pln001.jsonl` with valid `plan_p`) and Case 3 (corrupt `meta/pln001.jsonl` with non-UTF-8 `plan_p` plus unindexed non-UTF-8 `pln002`).
  Run baseline tests on unmodified `HEAD` to observe the existing failures, and save the pre-change `aw check all --agent` output to `${TMPDIR:-/tmp}/69gic-gum68-check-all-before.jsonl` (outside the repository), recording its `exit` and `findings_by_severity`.
  - Depends on: none
  - Expected outcome: `git diff --stat agent_workflows/` is empty; existing clean tests in all three modules pass; new regression tests fail on unmodified `HEAD` with `UnicodeDecodeError` in `cli._run_search`, `plans.scan`, and `plans.read_set` and with silent omission under `outcome: "clean"` / `complete: true` in `aw ipd board` on metadata-v2 corrupt-log and unindexed non-UTF-8 fixtures. Because `tests/test_cli_search.py` and `tests/test_readers_cache_parity.py` carry `pytestmark = pytest.mark.core` (30-second core wall budget and 2-second slow-test threshold in `tests/slow_allowlist.txt`), drive all new tests in-process via `cli.main` on small fixtures.
  - Execution state: performed

- [x] E-02 In `agent_workflows/plans.py`, define `BOARD_UNREADABLE_RECORD_RULE = "board.unreadable-record"`, `BOARD_INCOMPLETE_RECORD_RULE = "board.incomplete-record"`, `PlanScanIssue(NamedTuple)` (`rule`, `path`, `area`, `detail`, `fix`), and `PlanScanResult(list)` (subclassing `list` to preserve `List[PlanRecord]` callers while exposing `invalid_records: List[PlanScanIssue]`). Update `read_set(md)` to catch `(OSError, UnicodeDecodeError)` and return `(None, None)`. Update `scan()`'s filesystem-walk loop to catch `(OSError, UnicodeDecodeError)` on `f.read_text(encoding="utf-8")`, withhold the unreadable file from `records` (never falling through to `read_set(f)` or appending a `(no status)` `PlanRecord`), record a `PlanScanIssue` with `BOARD_UNREADABLE_RECORD_RULE`, and return `PlanScanResult(records, invalid_records=invalid_records)`. Update `_scan_db_first` to collect `qr.incomplete` from its existing `artifact_meta.query(...)` calls and call `artifact_meta.query_unindexed_record_files(project_context=ctx)` inside the existing `with _meta.scan_once(), _meta.ephemeral_if_uninitialized():` block; when `unindexed_paths` is empty, return `PlanScanResult(records)` with zero `Path.glob`, zero Markdown opens, and O(1) `Path.resolve()` calls. When `unindexed_paths` is non-empty, inspect each unindexed 3-part `(area, disp, fname)` path matching `area_base`, `DISPOSITION_DIRS`, `disposition`, and `.md` (skipping `README.md`), using `area_base[area] / disp / fname` for `PlanScanIssue.path` (matching `PlanRecord.path` for symlinked-root alignment): withhold files raising `(OSError, UnicodeDecodeError)` with `BOARD_UNREADABLE_RECORD_RULE`; withhold valid UTF-8 files whose `id6` (from `artifact_meta.read_text(..., record_type=area_to_meta[area])` or `selectors.filename_slot_id6`) is in `incomplete_ids` and whose `records_root / "meta" / f"{cand_id}.jsonl"` exists with `BOARD_INCOMPLETE_RECORD_RULE`; and parse remaining unlogged valid UTF-8 files via `artifact_meta.read_text(text, record_type=area_to_meta[area])` (using `"ipd"` for `"plans"` and `"prompt"` for `"prompts"`, matching the filesystem walk) under the active `status_norm` and `status_not_set` filters. Sort `invalid_records` deterministically by `(issue.path.as_posix(), issue.rule)`.
  - Depends on: E-01
  - Expected outcome: `plans.read_set` returns `(None, None)` on non-UTF-8 files; `plans.scan` never raises `UnicodeDecodeError`, returns a `PlanScanResult` that behaves identically to `List[PlanRecord]`, records `board.unreadable-record` and `board.incomplete-record` issues on `.invalid_records`, respects `disposition` and `include_prompts` scoping, and passes `tests/test_query_commands_perf.py` with zero `Path.glob`, zero Markdown opens, and O(1) `Path.resolve()` counts on clean metadata-v2 repositories.
  - Execution state: performed

- [x] E-03 In `agent_workflows/cli.py::_run_plans` (`aw ipd board`), capture `scan_issues = list(getattr(records, "invalid_records", ()))` immediately after `plans_mod.scan(...)` before filter list comprehensions reassign `records`, and construct `Diagnostic` objects (`severity="warning"`, repo-relative `location` via `artifact_core.repo_relative_posix` and `agent_schema.normalize_repo_path`, home-path-redacted `detail` and `fix` via `agent_schema.redact_home_paths`). Across `--agent` and `--json`: pass `repo_root=root`, `diagnostics=board_diagnostics`, `status="partial" if scan_issues else "clean"`, `complete=not scan_issues`, and `exit_code=0` on `CommandResult`, prepending `NextAction(command="aw check meta --agent", description="inspect unreadable or incomplete metadata records")` to `next_actions` when `scan_issues` is non-empty, while keeping `stderr` empty. In human mode: emit each issue as `!  {rule}: {location} - {detail}\n   Remedy: {fix}` after the rendered board rows (or after `term.empty_result(...)` when `records` is empty), returning exit `0`. Keep clean-repository output byte-identical to `HEAD`.
  - Depends on: E-02
  - Expected outcome: `aw ipd board` surfaces `board.unreadable-record` and `board.incomplete-record` diagnostics across `--agent` (validating cleanly under `agent_schema.validate_agent_record` with `outcome="partial"`, `complete=False`, `exit=0`), `--json`, and human output while continuing to render all readable plans; all `tests/test_plans_board.py` tests pass.
  - Execution state: performed

- [x] E-04 In `agent_workflows/cli.py::_run_search` and `_emit_bounded_agent_record` (`aw search`), define `_SEARCH_UNREADABLE_RECORD_RULE = "search.unreadable-record"`. In `_run_search`, catch `(OSError, UnicodeDecodeError)` on `p.read_text(encoding="utf-8")`, withhold the unreadable file (no match rows and no filename or cached-metadata hits for that file), and append a `Diagnostic` with `rule=_SEARCH_UNREADABLE_RECORD_RULE`, `severity="warning"`, normalized repo-relative `location`, and home-path-redacted `detail` and `fix`. On `--agent` and `--json`: pass `repo_root=repo_root`, `diagnostics=search_diagnostics`, `complete=not has_unreadable`, `status="partial" if has_unreadable else ("clean" if hits else "findings")`, and `exit_code=0 if hits else 1` on `CommandResult`, prepending `NextAction(command="aw check meta --agent", description="inspect unreadable or incomplete metadata records")` when `has_unreadable` is True, with empty `stderr`. In `_emit_bounded_agent_record` (search path): when `--limit` does not truncate (`limit is None or limit >= tot`), preserve `rec["complete"] = False`, `rec["outcome"] = "partial"`, and `rec["exit"] = 0 if hits else 1` whenever `not result.complete` (keeping clean search output byte-identical when `result.complete` is True) and validate the finalized record against `agent_schema.assert_valid_agent_record`. On `--paths` and `--files-only`: keep `stdout` strictly pure matched paths/filenames and write warning lines to `stderr` via `Term(stream=sys.stderr, ...)`. On default human and `--short` output: write warning lines after matches (or after `term.empty_result(...)` when `hits == 0`), keeping exit `0` when `hits > 0` and exit `1` when `hits == 0`.
  - Depends on: E-01
  - Expected outcome: `aw search` never raises `UnicodeDecodeError`, reports `search.unreadable-record` across all output modes (`--agent`, `--json`, `--paths`, `--files-only`, `--short`, human) with `outcome="partial"` and `complete=False` on machine surfaces and pure paths on `--paths`/`--files-only` `stdout`, preserves `--limit` truncation and clean search contracts, and passes all tests in `tests/test_cli_search.py`, `tests/test_limit_reach_check_search.py`, and `tests/test_readers_cache_parity.py`.
  - Execution state: performed

- [x] E-05 Run all targeted regression and performance suites (`tests/test_cli_search.py`, `tests/test_plans_board.py`, `tests/test_readers_cache_parity.py`, `tests/test_limit_reach_check_search.py`, `tests/test_query_commands_perf.py`, `tests/test_records_root_resolver_alignment.py`, `tests/test_cutover_log_lifecycle_and_hooks.py`, and `tests/test_exit_contract_conformance.py`), run bare `python3 -m pytest`, `aw check all --agent` (comparing sorted `(rule, location)` pairs against the E-01 baseline), and `aw sanitize --agent`, and commit only modified files through `aw commit 69gic-gum68 -- <paths>`.
  - Depends on: E-03, E-04
  - Expected outcome: All targeted suites and bare `python3 -m pytest` pass with zero failures; `aw sanitize --agent` reports `"outcome":"clean"` with zero findings; `aw check all --agent` adds no `(rule, location)` pair beyond the E-01 baseline; and `git show --stat` confirms every committed path belongs to `- Scope-Paths:`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/command_surface.py` declares `exit_contract=(0, 1, 2)` for `"search"` (exit `0` matches found, exit `1` zero matches, exit `2` cannot-run/invalid args) and `exit_contract=(0, 2)` for `"ipd board"` (exit `0` ok, exit `2` cannot-run/invalid flags). Both commands keep their declared exit codes when surfacing read-time warning diagnostics, matching `aw find` in IPD `27has-bay80`.
- `docs/cli-output-contract.md` ("Anti-Greenwashing Invariant") requires that any command whose answer is incomplete (`complete=False`, and not a non-destructive preview) must not report a positive outcome (`clean`, `ok`, `conforms`); it reports `outcome: "partial"` (`--agent`) and `status: "partial"`, `complete: False` (`--json`). `agent_workflows/agent_schema.py::validate_agent_record` accepts `kind="result"`, `outcome="partial"`, `complete=False`, `verified=True` at both `exit=0` and `exit=1`.
- `agent_workflows/result_types.py::CommandResult.to_agent_record` automatically emits `findings_by_severity`, compact `diagnostics` (`{"location", "rule"}`) or verbose `diagnostics` (`d.to_dict(repo_root)`), and validates the record via `agent_schema.assert_valid_agent_record`. Both `_run_search` and `_run_plans` construct `CommandResult` with `repo_root` so all diagnostic `location` paths normalize cleanly and `detail`/`fix` strings redact home paths.
- `agent_workflows/cli.py::_run_plans` is the sole production caller of `agent_workflows/plans.py::scan`. Existing callers and tests (`tests/test_plans_board.py`, `tests/test_query_commands_perf.py`, `tests/test_records_root_resolver_alignment.py`, `tests/test_cutover_log_lifecycle_and_hooks.py`) treat `plans.scan(...)` as a `List[PlanRecord]`. Subclassing `list` (`PlanScanResult(list)`) mirrors `agent_workflows/cli.py::_FindTypeResult(tuple)` from IPD `27has-bay80`: existing callers keep working unchanged while `_run_plans` reads `.invalid_records`.
- `tests/test_query_commands_perf.py::PlansBoardDbFirstTests.test_plans_scan_and_board_zero_glob_zero_reads_and_depth_parity` enforces that on a clean metadata-v2 repository, `plans.scan` executes zero `Path.glob` calls, zero Markdown `Path.read_text` calls, and O(1) `Path.resolve()` calls independent of plan count. `artifact_meta.query_unindexed_record_files(project_context=ctx)` runs a single SQLite query cached inside `scan_once()` and returns `()` on clean metadata-v2 repositories with zero directory walks and zero Markdown reads.
- `tests/test_limit_reach_check_search.py` pins `aw search --agent` invariants: `rec["findings"] == data["hits"]`, `rec["matches"]` is always present (including `[]` on zero matches at exit `1`), `--limit` bounds `matches` with `total`/`emitted`/`omitted`/`complete: false`/`outcome: "partial"`, and `validate_agent_record(rec) == []`.
- Cite code by `path::Symbol` identifiers or quoted content strings rather than bare line numbers (`IPD-C801`, `.aw/system/workflows/technical-writing/technical-writing.md` Requirement 7).

## Findings

| Id | Source inspected | Finding |
|---|---|---|
| F-01 | `agent_workflows/cli.py::_run_search` | Line loop calls `text = p.read_text(encoding="utf-8")` inside `except OSError: continue`. Measured on `_build_corpus_repo` with `plan_p` overwritten by `b"\xff\xfe\x00\x00unparseable-record"`: `aw search clean --agent` raises unhandled `UnicodeDecodeError` (`ValueError` subclass). `OSError` was also swallowed without any diagnostic. |
| F-02 | `agent_workflows/cli.py::_emit_bounded_agent_record` | On the search (`payload_key == "matches"`) non-truncated branch (`limit is None or limit >= tot`), `_emit_bounded_agent_record` unconditionally sets `rec["complete"] = True` and `rec["outcome"] = "clean"` (or `"findings"` when `hits == 0`), overriding `CommandResult(status="partial", complete=False)`. Without updating this branch, `aw search --agent` would greenwash partial answers when unreadable files are skipped. |
| F-03 | `agent_workflows/plans.py::scan` and `agent_workflows/plans.py::read_set` | In `scan`'s filesystem walk (used on legacy `.agents/plans/` repositories and any repository without `.aw/records/meta/`), `f.read_text(encoding="utf-8")` sits inside `except OSError: st = None`, and then `read_set(f)` also calls `md.read_text(encoding="utf-8")` inside `except OSError: return (None, None)`. Measured on a legacy `.agents/plans/` fixture with a non-UTF-8 file: both `aw ipd board` and `aw ipd board --agent` crash with unhandled `UnicodeDecodeError`. Even catching `UnicodeDecodeError` in `scan` alone would still crash in `read_set(f)` and emit a bogus `(no status)` row unless the unreadable record is withheld and `read_set` also catches `UnicodeDecodeError`. |
| F-04 | `agent_workflows/plans.py::_scan_db_first` | Added after backlog `98yar-deg85` was filed (IPD `61suh-hid15`). On metadata-v2 repositories with `.aw/records/meta/`, `_scan_db_first` queries `artifact_meta.query(...).rows` and ignores `QueryResult.incomplete` and unindexed files. Measured on `_build_corpus_repo` with corrupt `meta/pln001.jsonl` plus non-UTF-8 `plan_p` and unindexed non-UTF-8 `pln002`: `aw ipd board --agent` silently omits both plans and emits `"outcome":"clean","complete":true,"findings":0`. Calling `artifact_meta.query_unindexed_record_files(project_context=ctx)` returns `()` on clean repositories (preserving `test_query_commands_perf.py`) and returns every unindexed, corrupt-log, or legacy-named non-UTF-8 file under `plans/` and `prompts/` when damaged. |
| F-05 | `agent_workflows/plans.py::_scan_db_first` (Case 1 intact log) | On a metadata-v2 repository where `meta/pln001.jsonl` remains valid while `plan_p` Markdown is overwritten with non-UTF-8 bytes, `artifact_meta.query` serves `pln001` from its authoritative JSON Lines (JSONL) log (`incomplete == []`, `query_unindexed_record_files == ()`) and `plans.scan` performs zero Markdown reads by design (`tests/test_query_commands_perf.py`). `aw search` and `aw attention` still detect the unreadable Markdown file because they open Markdown bodies. |
| F-06 | `agent_workflows/selectors.py::selector_records` | Measured on three non-UTF-8 plan files (`plan_p`, unindexed `pln002`, and legacy-named `legacy-bad.md`): `selectors.selector_records` does not crash because its fallback header reads use `errors="replace"`. When `aw search` runs with selector flags (such as `--status-not executed`), unreadable candidates survive into `_run_search`'s `read_text` loop and are diagnosed there. |

## Proposed changes (ordered, validatable)

The entity-relationship diagram below shows the modules and test suites connected by this change:

```mermaid
erDiagram
    ARTIFACT_META ||--o{ PLANS_SCAN : "supplies query rows, incomplete IDs, and unindexed paths"
    PLANS_SCAN ||--o{ CLI_BOARD : "returns PlanScanResult with PlanScanIssue diagnostics"
    ARTIFACT_META ||--o{ CLI_SEARCH : "supplies cached metadata rows"
    CLI_BOARD ||--o{ BOARD_TESTS : "pinned and verified by"
    CLI_SEARCH ||--o{ SEARCH_TESTS : "pinned and verified by"
    CLI_BOARD ||--o{ CACHE_PARITY_TESTS : "verified on corrupt and non-UTF-8 corpus by"
    CLI_SEARCH ||--o{ CACHE_PARITY_TESTS : "verified on non-UTF-8 corpus by"
```

The flowchart below shows the execution order (`E-01` through `E-05`) and the runtime decode-error decision paths in `plans.scan` and `cli._run_search`:

```mermaid
flowchart TD
    E01["E-01: Add failing tests and capture check-all baseline"] --> E02["E-02: Harden plans.read_set, plans._scan_db_first, and plans.scan"]
    E01 --> E04["E-04: Harden cli._run_search and _emit_bounded_agent_record"]
    E02 --> E03["E-03: Surface board diagnostics in cli._run_plans"]
    E03 --> E05["E-05: Run targeted suites, bare pytest, check all, sanitize, and commit"]
    E04 --> E05

    B0["plans.scan entry"] --> B1{"meta/ dir present and areas inside records_root?"}
    B1 -->|Yes| B2["Query index.db rows and query_unindexed_record_files"]
    B2 --> B3{"unindexed_paths empty?"}
    B3 -->|Yes| B4["Return PlanScanResult with zero Markdown opens"]
    B3 -->|No| B5["Read matching unindexed file as UTF-8"]
    B5 -->|OSError or UnicodeDecodeError| B6["Withhold file and record board.unreadable-record"]
    B5 -->|Valid UTF-8 with corrupt meta log| B7["Withhold file and record board.incomplete-record"]
    B5 -->|Valid UTF-8 without corrupt meta log| B8["Parse via artifact_meta.read_text and apply filters"]
    B1 -->|No| B9["Walk area disposition dirs; on cache miss read_text as UTF-8"]
    B9 -->|OSError or UnicodeDecodeError| B6
    B9 -->|Valid UTF-8| B8

    S0["cli._run_search candidate loop"] --> S1["Try p.read_text(encoding='utf-8')"]
    S1 -->|OSError or UnicodeDecodeError| S2["Withhold file, record search.unreadable-record, mark partial"]
    S1 -->|Valid UTF-8| S3["Search lines, metadata candidates, and filename"]
```

1. **Pin defects and capture baseline (`E-01`)**: Add behavioral regression tests in `tests/test_cli_search.py`, `tests/test_plans_board.py`, and `tests/test_readers_cache_parity.py` covering `aw search`, `plans.read_set`, `plans.scan`, and `aw ipd board` on non-UTF-8 and corrupt-log fixtures across all output modes. Run them on unmodified `HEAD` to record the real failures, and save the pre-change `aw check all --agent` baseline to `${TMPDIR:-/tmp}/69gic-gum68-check-all-before.jsonl`.
2. **Harden `agent_workflows/plans.py` (`E-02`)**: Add `BOARD_UNREADABLE_RECORD_RULE`, `BOARD_INCOMPLETE_RECORD_RULE`, `PlanScanIssue`, and `PlanScanResult(list)`. Catch `(OSError, UnicodeDecodeError)` in `read_set` and in `scan`'s filesystem walk (withholding unreadable files rather than emitting `(no status)` rows). In `_scan_db_first`, check `query_unindexed_record_files(project_context=ctx)` inside `scan_once()` so clean repositories remain zero-glob, zero-read, and O(1)-resolve while damaged metadata-v2 repositories withhold and report `board.unreadable-record` and `board.incomplete-record` issues.
3. **Surface diagnostics in `agent_workflows/cli.py::_run_plans` (`E-03`)**: Capture `PlanScanResult.invalid_records` before filtering `records` and emit normalized, home-path-redacted warning diagnostics across `--agent`, `--json`, and human output (populated and empty boards), setting `status="partial"`, `complete=False`, `exit_code=0`, and next action `"aw check meta --agent"` whenever scan issues exist.
4. **Harden `agent_workflows/cli.py::_run_search` and `_emit_bounded_agent_record` (`E-04`)**: Catch `(OSError, UnicodeDecodeError)` in `_run_search`, withhold unreadable files, record `search.unreadable-record` warning diagnostics, preserve `complete=False` and `outcome="partial"` in `_emit_bounded_agent_record` when `not result.complete`, keep `stdout` strictly pure on `--paths` and `--files-only` (writing warnings to `stderr`), and emit human warnings after matches or empty-result notices.
5. **Validate and commit (`E-05`)**: Run all targeted test suites, bare `python3 -m pytest`, `aw check all --agent` (diffed against the E-01 baseline), and `aw sanitize --agent`, then commit only modified `- Scope-Paths:` files via `aw commit 69gic-gum68 -- <paths>`.

## Deferred / out of scope (with reason)

- Opening Markdown files during `plans._scan_db_first` when `meta/<id6>.jsonl` is intact and valid (F-05):
  - Carrier-Declined: `tests/test_query_commands_perf.py::PlansBoardDbFirstTests.test_plans_scan_and_board_zero_glob_zero_reads_and_depth_parity` enforces zero Markdown opens on clean metadata-v2 repositories, and `meta/<id6>.jsonl` is the authoritative metadata source in metadata-v2. `aw search` and `aw attention` already open Markdown bodies and report non-UTF-8 Markdown files even when the metadata log is intact.
- `PermissionError` (`chmod 0`) handling inside `agent_workflows/artifact_meta.py::_load_sources`:
  - Carrier-Declined: Matches IPD `27has-bay80` deferral; `chmod 0` raises `PermissionError` in `artifact_meta._load_sources` before `plans.scan` or `_run_search` reads files and is pinned by `tests/test_find_single_read.py::test_f_unreadable_matched_plan_raises_permission_error`.
- Changing `exit_contract` for `aw ipd board` from `(0, 2)` to `(0, 1, 2)` or returning exit `1` from `aw search` when `hits > 0` and an unreadable file was skipped:
  - Carrier-Declined: `agent_workflows/command_surface.py` locks `"ipd board"` to `(0, 2)` and `"search"` to `(0, 1, 2)` (exit `0` when matches exist, exit `1` when zero matches exist). Following IPD `27has-bay80`, both read commands stay usable while diagnosing repository damage by keeping their exit codes and reporting `outcome="partial"`, `complete=False`, and warning diagnostics.

## Scope check

- Over-scope: none. `- Scope-Paths:` names only `agent_workflows/cli.py`, `agent_workflows/plans.py`, `tests/test_cli_search.py`, `tests/test_plans_board.py`, and `tests/test_readers_cache_parity.py`.
- Under-scope: none. Both commands in backlog `98yar-deg85` (`aw search` and `aw ipd board`), all `read_text` sites (`_run_search`, `plans.scan`, `plans.read_set`), both `plans.scan` backends (legacy filesystem walk and metadata-v2 `_scan_db_first`), `_emit_bounded_agent_record` anti-greenwashing preservation, and every output surface (`--agent`, `--agent --verbose`, `--json`, `--paths`, `--files-only`, `--short`, human, and empty-result paths) are covered and tested.

## Required tests / validation

- Targeted search, board, cache-parity, performance, and conformance modules:
  `python3 -m pytest tests/test_cli_search.py tests/test_plans_board.py tests/test_readers_cache_parity.py tests/test_limit_reach_check_search.py tests/test_query_commands_perf.py tests/test_records_root_resolver_alignment.py tests/test_cutover_log_lifecycle_and_hooks.py tests/test_exit_contract_conformance.py`
- Core regression, check, and leak gates:
  `python3 -m pytest`
  `aw check all --agent` (compared against the E-01 baseline; pre-existing diagnostics are not failures)
  `aw sanitize --agent`

## Spec / documentation sync

N/A with reason: no CLI flag, schema version, record kind, outcome value, or exit code is added or changed. `docs/cli-output-contract.md` ("Anti-Greenwashing Invariant") already requires `complete: false` and `outcome: "partial"` for partial results, `agent_workflows/command_surface.py` retains `exit_contract=(0, 1, 2)` for `"search"` and `(0, 2)` for `"ipd board"`, and per IPD `27has-bay80`, individual read-command diagnostic rule names (`search.unreadable-record`, `board.unreadable-record`, `board.incomplete-record`) live in code and tests rather than a separate prose catalog.

## Open questions

### OQ-01: What exit codes, outcomes, and diagnostic rules should aw search and aw ipd board emit when a record cannot be decoded?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: RESOLVED from repository evidence (`agent_workflows/command_surface.py`, `docs/cli-output-contract.md`, `agent_workflows/agent_schema.py::validate_agent_record`, and IPD `27has-bay80`): `aw ipd board` keeps exit `0` (within `exit_contract=(0, 2)`), emits `board.unreadable-record` or `board.incomplete-record` warning diagnostics, and reports `outcome="partial"` and `complete=False` on `--agent` and `--json` with empty `stderr`; `aw search` keeps exit `0` when `hits > 0` and exit `1` when `hits == 0` (within `exit_contract=(0, 1, 2)`), emits `search.unreadable-record` warning diagnostics, reports `outcome="partial"` and `complete=False` on `--agent` and `--json` with empty `stderr`, keeps `stdout` pure paths/filenames on `--paths` and `--files-only` (warnings on `stderr`), and prints warnings after matches or empty-result notices in human and `--short` modes. Recommendation strength: very strong.

### OQ-02: Should plans._scan_db_first handle unindexed and corrupt-log records in addition to fixing plans.scan's filesystem walk?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: RESOLVED from repository evidence (`agent_workflows/plans.py::_scan_db_first`, `agent_workflows/artifact_meta.py::query_unindexed_record_files`, and `tests/test_query_commands_perf.py`): yes. On metadata-v2 repositories, `plans.scan` routes through `_scan_db_first` rather than the filesystem walk; checking `query_unindexed_record_files(project_context=ctx)` inside the existing `scan_once()` block adds zero `Path.glob`, zero Markdown opens, and O(1) `Path.resolve()` calls on clean repositories while surfacing `board.unreadable-record` and `board.incomplete-record` diagnostics on damaged metadata-v2 repositories instead of silently reporting `outcome: "clean"`. Recommendation strength: very strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste (1) `git diff --stat agent_workflows/` empty before `E-02` begins, (2) `git diff --stat -- tests/test_cli_search.py tests/test_plans_board.py tests/test_readers_cache_parity.py`, (3) output from `python3 -m pytest -o addopts="" -v tests/test_cli_search.py tests/test_plans_board.py tests/test_readers_cache_parity.py` on unmodified `HEAD` showing existing tests passing and the new `E-01` tests failing with `UnicodeDecodeError` in `cli._run_search`, `plans.scan`, and `plans.read_set` plus false-`clean` omission in metadata-v2 `aw ipd board`, and (4) the last line of `${TMPDIR:-/tmp}/69gic-gum68-check-all-before.jsonl` showing its `exit` and `findings_by_severity`.
  - Observed evidence:
    (1) `git diff --stat agent_workflows/` produced empty output before E-02 began.
    (2) `git diff --stat -- tests/test_cli_search.py tests/test_plans_board.py tests/test_readers_cache_parity.py`:
    ```text
     tests/test_cli_search.py           | 225 +++++++++++++++++++++++++++++++-
     tests/test_plans_board.py          | 258 ++++++++++++++++++++++++++++++++++++-
     tests/test_readers_cache_parity.py |  57 ++++++++
     3 files changed, 538 insertions(+), 2 deletions(-)
    ```
    (3) `python3 -m pytest -o addopts="" -v --tb=short tests/test_cli_search.py tests/test_plans_board.py tests/test_readers_cache_parity.py` on unmodified `HEAD`:
    ```text
    tests/test_plans_board.py::BoardDecodeErrorTests::test_legacy_board_all_plans_unreadable_surfaces_diagnostics FAILED -> agent_workflows/plans.py::scan: UnicodeDecodeError: 'utf-8' codec can't decode byte 0xff in position 0: invalid start byte
    tests/test_plans_board.py::BoardDecodeErrorTests::test_v2_corrupt_log_unindexed_and_pending_scoping FAILED -> AssertionError: 'clean' != 'partial'
    tests/test_plans_board.py::BoardDecodeErrorTests::test_legacy_scan_and_board_with_unreadable_plan FAILED -> agent_workflows/plans.py::scan: UnicodeDecodeError: 'utf-8' codec can't decode byte 0xff in position 0: invalid start byte
    tests/test_plans_board.py::BoardDecodeErrorTests::test_read_set_non_utf8_returns_none_tuple FAILED -> agent_workflows/plans.py::read_set: UnicodeDecodeError: 'utf-8' codec can't decode byte 0xff in position 0: invalid start byte
    tests/test_cli_search.py::SearchDecodeErrorTests::test_search_non_utf8_agent_and_verbose FAILED -> agent_workflows/cli.py::_run_search: UnicodeDecodeError
    tests/test_cli_search.py::SearchDecodeErrorTests::test_search_non_utf8_json FAILED -> agent_workflows/cli.py::_run_search: UnicodeDecodeError
    tests/test_cli_search.py::SearchDecodeErrorTests::test_search_non_utf8_short_and_human FAILED -> agent_workflows/cli.py::_run_search: UnicodeDecodeError
    tests/test_cli_search.py::SearchDecodeErrorTests::test_search_non_utf8_paths_and_files_only_keep_stdout_pure FAILED -> agent_workflows/cli.py::_run_search: UnicodeDecodeError
    tests/test_cli_search.py::SearchDecodeErrorTests::test_search_non_utf8_zero_hits_and_limit_truncation FAILED -> agent_workflows/cli.py::_run_search: UnicodeDecodeError
    tests/test_readers_cache_parity.py::test_invalid_replacement_reported_not_omitted_or_stale FAILED -> agent_workflows/cli.py::_run_search: UnicodeDecodeError
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ======================== 10 failed, 51 passed in 10.72s ========================
    ```
    (4) Pre-change `aw check all --agent` baseline saved to `${TMPDIR:-/tmp}/69gic-gum68-check-all-before.jsonl`:
    ```text
    check_all_rc=1
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":51,"findings_by_severity":{"error":0,"warning":1,"info":50},"evidence":["inventory","rules"],...}
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste (1) `git diff -- agent_workflows/plans.py` hunks for `BOARD_UNREADABLE_RECORD_RULE`, `BOARD_INCOMPLETE_RECORD_RULE`, `PlanScanIssue`, `PlanScanResult`, `read_set`, `_scan_db_first`, and `scan`, and (2) `python3 -m pytest -o addopts="" -v tests/test_query_commands_perf.py -k "PlansBoardDbFirstTests"` showing `test_plans_scan_and_board_zero_glob_zero_reads_and_depth_parity` and `test_board_symlinked_root_and_json_agent_parity` `PASSED` (confirming zero `Path.glob`, zero Markdown opens, and O(1) `Path.resolve()` calls on clean metadata-v2 repositories).
  - Observed evidence:
    (1) Committed hunks in `5cd26aa60ce9a5f0358366cc76a56704a30d2699` (`agent_workflows/plans.py`):
    ```diff
    +BOARD_UNREADABLE_RECORD_RULE = "board.unreadable-record"
    +BOARD_INCOMPLETE_RECORD_RULE = "board.incomplete-record"
    +class PlanScanIssue(NamedTuple):
    +    rule: str
    +    path: Path
    +    area: str
    +    detail: str
    +    fix: str
    +class PlanScanResult(list):
    +    invalid_records: List[PlanScanIssue]
    ...
    -    except OSError:
    +    except (OSError, UnicodeDecodeError):
             return (None, None)
    ...
    +    incomplete_ids: set[str] = set()
    +    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
    +        ...
    +        incomplete_ids.update(getattr(qr, "incomplete", ()) or ())
    +        unindexed_paths = _meta.query_unindexed_record_files(project_context=ctx)
    ...
    +    if unindexed_paths:
    +        ... # reads unindexed 3-part (area, disp, fname), records BOARD_UNREADABLE_RECORD_RULE / BOARD_INCOMPLETE_RECORD_RULE, or parses unlogged UTF-8
    +    invalid_records.sort(key=lambda issue: (issue.path.as_posix(), issue.rule))
    +    return PlanScanResult(records, invalid_records=invalid_records)
    ...
    +                        try:
    +                            text = f.read_text(encoding="utf-8")
    +                        except (OSError, UnicodeDecodeError) as exc:
    +                            invalid_records.append(_unreadable_issue(f, area, exc))
    +                            continue
    +    invalid_records.sort(key=lambda issue: (issue.path.as_posix(), issue.rule))
    +    return PlanScanResult(records, invalid_records=invalid_records)
    ```
    (2) `python3 -m pytest -o addopts="" -v tests/test_query_commands_perf.py -k "PlansBoardDbFirstTests"`:
    ```text
    tests/test_query_commands_perf.py::PlansBoardDbFirstTests::test_plans_scan_and_board_zero_glob_zero_reads_and_depth_parity PASSED [ 33%]
    tests/test_query_commands_perf.py::PlansBoardDbFirstTests::test_board_symlinked_root_and_json_agent_parity PASSED [ 66%]
    tests/test_query_commands_perf.py::PlansBoardDbFirstTests::test_plans_scan_legacy_fallback_honors_filters PASSED [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ======================= 3 passed, 8 deselected in 2.28s ========================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste (1) `git diff -- agent_workflows/cli.py` hunks for `_run_plans` diagnostic capture and `--agent`, `--json`, and human output emission, (2) `python3 -m pytest -o addopts="" -v tests/test_plans_board.py` showing every existing and new `E-01` board test `PASSED`, and (3) one observed `aw ipd board --agent` JSONL record from the Case 3 corpus (corrupt `meta/pln001.jsonl` with non-UTF-8 `plan_p` plus unindexed non-UTF-8 `pln002`) showing `"outcome":"partial"`, `"complete":false`, `"exit":0`, and `board.unreadable-record` diagnostics (this runtime observation is produced by `agent_workflows/plans.py::scan` and `agent_workflows/cli.py::_run_plans`, which `E-02` and `E-03` modify).
  - Observed evidence:
    (1) Committed hunks in `5cd26aa60ce9a5f0358366cc76a56704a30d2699` (`agent_workflows/cli.py::_run_plans`):
    ```diff
    +    scan_issues = list(getattr(records, "invalid_records", ()))
    +    board_diagnostics: List[Diagnostic] = []
    +    if scan_issues:
    +        ...
    +        for issue in scan_issues:
    +            board_diagnostics.append(Diagnostic(location=..., rule=issue.rule, detail=..., severity="warning", fix=...))
    ...
    +        if _r.attended == "required":
    +            _child_label = _board_sel.filename_slot_id6(_r.path)
    +            if not _child_label:
    +                try:
    +                    _child_label = _board_am.file_id6(_r.path)
    +                except (ValueError, OSError, UnicodeDecodeError):
    +                    _child_label = _r.path.stem
    +            _att_list.append(_child_label)
    +        else:
    +            _unatt_list.append(_r.path.stem)
    ...
    +        if scan_issues:
    +            next_act = [NextAction(command="aw check meta --agent", description="inspect unreadable or incomplete metadata records"), *next_act]
    +        res = CommandResult(command="ipd board", status="partial" if scan_issues else "clean", exit_code=0, ..., complete=not scan_issues, repo_root=root, diagnostics=board_diagnostics, ...)
    ...
    +        for diag in board_diagnostics:
    +            term.line("")
    +            term.line(f"!  {diag.rule}: {diag.location} - {diag.detail}\n   Remedy: {diag.fix}")
    ```
    (2) `python3 -m pytest -o addopts="" -v tests/test_plans_board.py`:
    ```text
    tests/test_plans_board.py::ScanGroupTests::test_scan_groups_and_counts PASSED [  6%]
    tests/test_plans_board.py::ScanGroupTests::test_read_only_no_mutation PASSED [ 12%]
    tests/test_plans_board.py::BoardCliFilterTests::test_ipd_board_status_not PASSED [ 18%]
    tests/test_plans_board.py::BoardRenderTests::test_plain_output_has_no_ansi PASSED [ 25%]
    tests/test_plans_board.py::SetOrderTests::test_group_sets_orders_members_and_warns_on_duplicate_order PASSED [ 31%]
    tests/test_plans_board.py::SetOrderTests::test_set_id_and_order_validation PASSED [ 37%]
    tests/test_plans_board.py::SetOrderTests::test_no_sets_when_no_set_declared PASSED [ 43%]
    tests/test_plans_board.py::SetOrderTests::test_scan_reads_set_order_and_standalone_default PASSED [ 50%]
    tests/test_plans_board.py::BoardNormalizedSelectorsTests::test_ipd_board_legacy_status_aliases_preserved PASSED [ 56%]
    tests/test_plans_board.py::BoardNormalizedSelectorsTests::test_ipd_board_normalized_selectors PASSED [ 62%]
    tests/test_plans_board.py::BoardDecodeErrorTests::test_legacy_scan_and_board_with_unreadable_plan PASSED [ 68%]
    tests/test_plans_board.py::BoardDecodeErrorTests::test_read_set_non_utf8_returns_none_tuple PASSED [ 75%]
    tests/test_plans_board.py::BoardDecodeErrorTests::test_legacy_board_all_plans_unreadable_surfaces_diagnostics PASSED [ 81%]
    tests/test_plans_board.py::BoardDecodeErrorTests::test_v2_corrupt_log_unindexed_and_pending_scoping PASSED [ 87%]
    tests/test_plans_board.py::BoardDeterminismTests::test_deterministic_board PASSED [ 93%]
    tests/test_plans_board.py::NormalizeTests::test_legacy_and_case_mapping PASSED [100%]
    ============================== 16 passed in 0.94s ==============================
    ```
    (3) Observed Case 3 `aw ipd board --agent` JSONL record (exit `0`, empty `stderr`):
    ```json
    {"schema":"aw.agent/v1","kind":"result","cmd":"ipd board","outcome":"partial","exit":0,"verified":true,"complete":false,"findings":2,"findings_by_severity":{"error":0,"warning":2,"info":0},"evidence":["plans-board"],"diagnostics":[{"location":".aw/records/plans/pending/20261101-cset-01-pln001-clean-plan.ipd.md","rule":"board.unreadable-record"},{"location":".aw/records/plans/pending/20261101-cset-02-pln002-unindexed-bad.ipd.md","rule":"board.unreadable-record"}],"next":"aw check meta --agent"}
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste (1) `git diff -- agent_workflows/cli.py` hunks for `_SEARCH_UNREADABLE_RECORD_RULE`, `_run_search`, and `_emit_bounded_agent_record`, (2) `python3 -m pytest -o addopts="" -v tests/test_cli_search.py tests/test_limit_reach_check_search.py tests/test_readers_cache_parity.py` showing every existing and new `E-01` test `PASSED`, and (3) one observed `aw search clean --agent` JSONL record from the Case 1 corpus (`plan_p` overwritten with non-UTF-8 bytes) showing `"outcome":"partial"`, `"complete":false`, `"exit":0`, readable match hits, and a `search.unreadable-record` diagnostic (this runtime observation is produced by `agent_workflows/cli.py::_run_search` and `_emit_bounded_agent_record`, which `E-04` modifies).
  - Observed evidence:
    (1) Committed hunks in `5cd26aa60ce9a5f0358366cc76a56704a30d2699` (`agent_workflows/cli.py`):
    ```diff
    +            if not result.complete:
    +                rec["complete"] = False
    +                rec["outcome"] = "partial"
    +                rec["exit"] = 0 if hits else 1
    +            else:
    +                rec["complete"] = True
    ...
    +    _schema.assert_valid_agent_record(rec)
    ...
    +_SEARCH_UNREADABLE_RECORD_RULE = "search.unreadable-record"
    ...
    +    search_diagnostics: List[Diagnostic] = []
         for t, p, resolved_p in candidate_entries:
             try:
                 text = p.read_text(encoding="utf-8")
    -        except OSError:
    +        except (OSError, UnicodeDecodeError) as exc:
    +            ...
    +            search_diagnostics.append(Diagnostic(location=..., rule=_SEARCH_UNREADABLE_RECORD_RULE, detail=..., severity="warning", fix=...))
                 continue
    ...
    +    has_unreadable = bool(search_diagnostics)
    +    if ctx.is_agent or ctx.is_json:
    +        status = "partial" if has_unreadable else ("clean" if hits else "findings")
    +        ...
    +        res = CommandResult(command="search", status=status, exit_code=exit_code, ..., complete=not has_unreadable, repo_root=repo_root, diagnostics=search_diagnostics, ...)
    ```
    (2) `python3 -m pytest -o addopts="" -v tests/test_cli_search.py tests/test_limit_reach_check_search.py tests/test_readers_cache_parity.py`:
    ```text
    tests/test_cli_search.py (22/22 PASSED, including all 5 SearchDecodeErrorTests)
    tests/test_limit_reach_check_search.py (15/15 PASSED)
    tests/test_readers_cache_parity.py (23/23 PASSED, including test_invalid_replacement_reported_not_omitted_or_stale)
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 60 passed in 5.47s ==============================
    ```
    (3) Observed Case 1 `aw search clean --agent` JSONL record (exit `0`, empty `stderr`):
    ```json
    {"schema":"aw.agent/v1","kind":"result","cmd":"search","outcome":"partial","exit":0,"verified":true,"complete":false,"findings":6,"findings_by_severity":{"error":0,"warning":1,"info":0},"evidence":["search-hits"],"diagnostics":[{"location":".aw/records/plans/pending/20261101-cset-01-pln001-clean-plan.ipd.md","rule":"search.unreadable-record"}],"next":"aw check meta --agent","matches":[{"path":".aw/records/specs/approved/20261101-spc001-01-spc001-clean-spec.spec.md","line":0,"text":"20261101-spc001-01-spc001-clean-spec.spec.md"},{"path":".aw/records/prompts/pending/20261101-pset-01-prm001-clean-prompt.research-prompt.md","line":0,"text":"20261101-pset-01-prm001-clean-prompt.research-prompt.md"},{"path":".aw/records/research/20261101-rset-01-res001-clean-study.claude.research-report.md","line":0,"text":"20261101-rset-01-res001-clean-study.claude.research-report.md"},{"path":".aw/records/backlog/open/20261101-bklset-01-bkl001-clean-item.backlog.md","line":0,"text":"20261101-bklset-01-bkl001-clean-item.backlog.md"},{"path":".aw/records/walkthroughs/20261101-wset-01-wlk001-clean-walkthrough.walkthrough.md","line":0,"text":"20261101-wset-01-wlk001-clean-walkthrough.walkthrough.md"},{"path":".aw/records/roadmaps/20261101-rmset-01-rmp001-clean-roadmap.roadmap.md","line":0,"text":"20261101-rmset-01-rmp001-clean-roadmap.roadmap.md"}]}
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste the passing `N passed` summary lines from (1) `python3 -m pytest tests/test_cli_search.py tests/test_plans_board.py tests/test_readers_cache_parity.py tests/test_limit_reach_check_search.py tests/test_query_commands_perf.py tests/test_records_root_resolver_alignment.py tests/test_cutover_log_lifecycle_and_hooks.py tests/test_exit_contract_conformance.py`, (2) bare `python3 -m pytest`, (3) `aw check all --agent` with its `findings_by_severity` and the sorted `(rule, location)` diff against the `E-01` baseline (expected: zero added pairs), (4) `aw sanitize --agent` showing `"outcome":"clean"` with zero findings, and (5) `git show --stat` of the `aw commit 69gic-gum68` commit(s) confirming only `- Scope-Paths:` files changed.
  - Observed evidence:
    (1) Targeted 8-suite pytest run:
    ```text
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    138 passed in 6.66s
    ```
    (2) Full test suite (`aw suite` running core pytest suite):
    ```text
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4138 passed, 1 skipped, 11 warnings in 85.83s (0:01:25)
    ```
    (3) `aw check all --agent` vs E-01 baseline:
    ```text
    check_all_after_rc=1
    BEFORE: 1 51 {'error': 0, 'warning': 1, 'info': 50}
    AFTER: 1 51 {'error': 0, 'warning': 1, 'info': 50}
    ADDED_PAIRS: []
    REMOVED_PAIRS: []
    ```
    (4) `aw sanitize --agent`:
    ```json
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11754,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
    (5) `git show --stat 5cd26aa60ce9a5f0358366cc76a56704a30d2699`:
    ```text
     agent_workflows/cli.py             | 143 +++++++++++++++++--
     agent_workflows/plans.py           | 179 +++++++++++++++++++++--
     tests/test_cli_search.py           | 225 ++++++++++++++++++++++++++++-
     tests/test_plans_board.py          | 282 ++++++++++++++++++++++++++++++++++++-
     tests/test_readers_cache_parity.py |  54 +++++++
     5 files changed, 856 insertions(+), 27 deletions(-)
    ```
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved`, or an authorized automated gate). All open questions are resolved (`OQ-01`, `OQ-02`).

SCOPE FENCE. `- Scope-Paths:` declares `agent_workflows/cli.py`, `agent_workflows/plans.py`, `tests/test_cli_search.py`, `tests/test_plans_board.py`, and `tests/test_readers_cache_parity.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any declared-but-unmodified path with `--scope-ack`. Stop and report only on a genuinely unsafe condition such as an unresolvable concurrent-edit conflict or missing prerequisite symbols in `agent_workflows/artifact_meta.py` (`query`, `read_text`, `query_unindexed_record_files`).

HONESTY. Every `V-*` evidence block must paste actual observed command output from runs executed after the final edit; never claim success you did not run.

COMMIT. Commit only files modified for this plan through `aw commit 69gic-gum68 -- <paths>`; verify `git diff --cached --name-only` contains only your paths; never use `git add -A`, bare `git add`, or `git commit -a`; never push without an explicit human request.

POST-GATE LIFECYCLE. Never `git mv` the plan by hand to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` or `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` once every `E-*` item has `Execution state: performed` and every `V-*` item has `Result: pass`. Under standalone execution, run `aw ipd begin 69gic-gum68` before editing and, once `aw ipd lint --phase pre-transition` reports `conforming`, move the plan to `.aw/records/plans/executed/` through `aw ipd finalize 69gic-gum68 --actor <agent/model> --message "<summary>" --apply`. This plan inherits `blocks_release: next` from backlog `98yar-deg85`, so closing `98yar-deg85` as `done` after execution follows the executed-carrier handoff path.
