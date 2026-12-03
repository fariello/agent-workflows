- Id: 9jey5r
- Status: open
- Set: metastore
- Work-Kind: bug
- Priority: high
- Summary: Fix N+1 artifact_meta.read calls and redundant Path.resolve in check_engine and scope attention advisory warnings to matched items (< 50 ms budget)
- Short-Description: Fix N+1 artifact_meta.read calls and redundant Path.resolve in check_engine and scope attention advisory warnings to matched items (< 50 ms budget)
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-12-03 created (aw backlog): Fix N+1 artifact_meta.read calls and redundant Path.resolve in check_engine and scope attention advisory warnings to matched items (< 50 ms budget)

## Hard performance mandate (< 50 ms)

Post-metastore `aw` tools **must** complete artifact selection and filtering in **under 50 ms** (`< 50 ms`), full stop.

- Moving `aw attention` (`aw att`) and similar artifact queries onto SQLite so they run in milliseconds instead of seconds was the primary purpose of the metastore work (backlog `ms06pi`, spec `4sd62s`).
- Measured baseline on this repository (~3,780 rows in `.aw/state/index.db`): raw SQLite `SELECT ... WHERE set_id = 'metastore'` takes 0.94 ms and warm `artifact_meta.query(set_id='metastore', include_fields=True)` takes 18.8 ms, while `aw att metastore` takes ~5.8 seconds end to end.
- If this toolkit cannot complete artifact selection and filtering in under 50 ms on a repository with ~3,780 tracked records, it will be unusable in a large repository with a large team and hundreds of thousands of Markdown files.
- Any implementation that falls back to full-corpus disk walks, N+1 per-artifact SQLite reads, or full-repository side passes before applying selectors fails this mandate and **must not** be accepted.

## Problem

On `aw att metastore`, advisory warning checks account for **2,125 ms (39% of `main()` wall time)**:

1. `agent_workflows/attention.py::_run_with_scan_once` calls `agent_workflows/check_engine.py::release_gate_warnings` (1,221 ms) and `agent_workflows/check_engine.py::graduated_closable_warnings` (904 ms) over the entire repository, and filters the warnings down to `selected_paths` only after computing all warnings repository-wide.
2. Both functions call `agent_workflows/check_engine.py::_meta_records_with_fields` (1,996 ms across 4 calls). Instead of calling `agent_workflows/artifact_meta.py::query` with `include_fields=True`, `_meta_records_with_fields` calls `query()` without fields and then loops over every returned row calling `agent_workflows/artifact_meta.py::read(st.id6)`. That produces **5,548 individual N+1 `read()` calls** (1,057 ms).
3. Each `artifact_meta.py::read` call executes 3 SQLite statements (including `SELECT * FROM "<type>" LIMIT 0` to discover column names) and calls `Path.resolve()` 4 times on `records_root` and `state_root` (inside `agent_workflows/artifact_meta.py::_open_for_read` and `agent_workflows/artifact_meta.py::_maybe_check_freshness`). Combined with per-row `Path.resolve()` calls in `_meta_records_with_fields` and `agent_workflows/check_engine.py::_is_record_excluded_dir`, a single `aw att metastore` run executes **56,884 `realpath()` calls and 402,438 `lstat()` syscalls**.

## Required outcome

1. `agent_workflows/check_engine.py::_meta_records_with_fields` **must** load typed fields in batch through `agent_workflows/artifact_meta.py::query(..., include_fields=True)` (or an equivalent single SQLite query) and **must not** execute per-row `artifact_meta.py::read` loops.
2. `agent_workflows/artifact_meta.py::_open_for_read`, `agent_workflows/artifact_meta.py::_maybe_check_freshness`, `agent_workflows/check_engine.py::_meta_records_with_fields`, and `agent_workflows/check_engine.py::_is_record_excluded_dir` **must** eliminate repeated `Path.resolve()` calls on loop-invariant roots and per-row normalized cache paths.
3. `agent_workflows/artifact_meta.py::read` **must** cache or reuse table column metadata instead of executing `SELECT * FROM "<type>" LIMIT 0` on every read.
4. `agent_workflows/check_engine.py::release_gate_warnings` and `agent_workflows/check_engine.py::graduated_closable_warnings` (and their invocations from `agent_workflows/attention.py::_run_with_scan_once`) **must** scope work to the matched artifact set (using indexed SQLite lookups for `from_backlog` and `blocks_release`) instead of scanning every artifact in the repository before filtering.

## Acceptance criteria

- Zero N+1 `artifact_meta.py::read` loops remain in `agent_workflows/check_engine.py::_meta_records_with_fields`, `release_gate_warnings`, `graduated_closable_warnings`, or `_from_backlog_carrier_index`.
- Measured wall-clock time for `release_gate_warnings` plus `graduated_closable_warnings` during `aw att metastore` drops from ~2,125 ms to single-digit milliseconds so that total artifact selection and filtering meets the mandatory `< 50 ms` ceiling (together with sibling `metastore` performance items `mt4ddz` and `5x14bs`).
- `realpath()` / `Path.resolve()` call counts during `aw att metastore` drop from tens of thousands to O(1) per root.
- Existing `check_engine` release-gate, graduated-closable, and `attention` test suites pass with identical warning output, and pasted before/after benchmark evidence is recorded.
