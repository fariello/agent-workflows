- Id: mt4ddz
- Status: open
- Set: metastore
- Work-Kind: feature
- Priority: high
- Summary: Push attention selection and filtering into SQLite before body reads and scope staleness and research passes (< 50 ms budget)
- Short-Description: Push attention selection and filtering into SQLite before body reads and scope staleness and research passes (< 50 ms budget)
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-12-03 created (aw backlog): Push attention selection and filtering into SQLite before body reads and scope staleness and research passes (< 50 ms budget)

## Hard performance mandate (< 50 ms)

Post-metastore `aw` tools **must** complete artifact selection and filtering in **under 50 ms** (`< 50 ms`), full stop.

- Moving `aw attention` (`aw att`) and similar artifact queries onto SQLite so they run in milliseconds instead of seconds was the primary purpose of the metastore work (backlog `ms06pi`, spec `4sd62s`).
- Measured baseline on this repository (~3,780 rows in `.aw/state/index.db`): raw SQLite `SELECT ... WHERE set_id = 'metastore'` takes 0.94 ms and warm `artifact_meta.query(set_id='metastore', include_fields=True)` takes 18.8 ms, while `aw att metastore` takes ~5.8 seconds end to end.
- If this toolkit cannot complete artifact selection and filtering in under 50 ms on a repository with ~3,780 tracked records, it will be unusable in a large repository with a large team and hundreds of thousands of Markdown files.
- Any implementation that falls back to full-corpus disk walks, N+1 per-artifact SQLite reads, or full-repository side passes before applying selectors fails this mandate and **must not** be accepted.

## Problem

Even though `.aw/state/index.db` already answers `SELECT ... WHERE set_id = 'metastore'` in **0.94 ms** (and warm `artifact_meta.py::query(set_id='metastore', include_fields=True)` in **18.8 ms**), `agent_workflows/attention.py::scan` takes **2,697 ms (50% of `main()` wall time)** because it performs three full-repository passes **before** applying selectors:

1. **Full-corpus disk walk and body parsing (~1,068 ms):** `agent_workflows/attention.py::scan` calls `agent_workflows/artifact_core.py::iter_scan_files`, reads every tracked Markdown file from disk (all 3,689 files), and runs `agent_workflows/attention.py::_record_for` (427 ms) on every artifact before filtering to `metastore`. It opens 3,352 unrelated files and 318 hidden `done`/`parked` files only to compute body-derived display columns (open questions (`OQs`) via `count_question_stats` and execution and validation (`Exec`/`Valid`) checklist counts via `_extract_checklist_progress` in `_plans_record`) and drift checks.
2. **Unfiltered review-staleness `git log` pass (891 ms):** `agent_workflows/attention.py::scan` calls `agent_workflows/plan_readiness.py::review_staleness_index` across all 50 `reviewed`/`approved`/`auto-approved` plans in the repository instead of the 3 matched `metastore` plans. That re-reads 50 files and spawns `git log --grep=^plan-review:` for 708 ms.
3. **Unfiltered stale-research citation scan (739 ms):** `agent_workflows/attention.py::scan` calls `agent_workflows/attention.py::_reclassify_stale_research` across all 35 `todo`/statusless research items in the repository before selector filtering, triggering `agent_workflows/research_index.py::_scan_docs` (197 ms) and `agent_workflows/research_index.py::cited_by_executed_ids` (540 ms, a second full-repository walk reading executed plans, specs, and backlog files from disk).

## Required pipeline

```mermaid
flowchart TD
    Q["Query index.db via artifact_meta.query (with selector/filter pushdown)"] --> M{"Validation mode?"}
    M -->|"Filtered query"| S["Select and filter rows in SQLite (< 50 ms)"]
    M -->|"--check or unfiltered audit"| F["Run full-tree contract drift checks"]
    S --> V["Identify visible rows to render"]
    V --> E["Read or load cached body counters (OQs, Exec, Valid) for visible rows only"]
    E --> P["Run review staleness and research reclassification only on matched candidate items"]
    P --> R["Render output"]
```

## Required outcome

1. `aw attention` (`aw att`) and sibling query commands (`aw find`, `aw ipd board`) **must** perform artifact selection and filtering against `.aw/state/index.db` through `agent_workflows/artifact_meta.py` **before** opening Markdown files on disk.
2. Artifact selection and filtering **must** complete in **under 50 ms (`< 50 ms`)** on this repository (~3,780 records) and **must** scale with matched result count rather than total tracked file count so the toolkit stays usable in repositories with hundreds of thousands of Markdown files.
3. `agent_workflows/attention.py` **must not** eagerly read and parse Markdown bodies for non-matched or hidden (`done`/`parked` when `--all` is absent) artifacts. Body-derived columns (`OQs`, `Exec`, `Valid`) **must** either be parsed lazily only for visible rendered rows or cached in `.aw/state/index.db` with `(mtime_ns, size)` invalidation during cache refresh.
4. `agent_workflows/plan_readiness.py::review_staleness_index` **must** run only for matched candidate plans (3 in `metastore` instead of 50 repository-wide) and **should** cache results or avoid full-history `git log` walks when plan files and HEAD review state are unchanged.
5. `agent_workflows/attention.py::_reclassify_stale_research` (and `agent_workflows/research_index.py::_scan_docs` / `cited_by_executed_ids`) **must** run only when matched items contain candidate `todo` or statusless research documents, and **must not** re-walk all executed Markdown files on disk on every filtered `aw att` invocation (use indexed citations in `.aw/state/index.db` or scoped lookups).
6. Full-repository fail-closed validation (`aw attention --check`) **must** keep its existing contract checks intact without imposing full-corpus disk walks on filtered interactive queries.

## Acceptance criteria

- Artifact selection and filtering for `aw att metastore` (and equivalent selector/type/status queries) completes in **`< 50 ms`** with a warm `.aw/state/index.db` (together with sibling `metastore` performance items `9jey5r` and `5x14bs`), verified by an automated performance benchmark test and pasted wall-clock timing on this repository.
- During a filtered `aw att metastore` run, `attention` opens only the matched visible Markdown files (or zero Markdown files if body counters are cached in `.aw/state/index.db`) rather than all 3,689 tracked files.
- `review_staleness_index` and `_reclassify_stale_research` do not process non-matched artifacts during filtered queries.
- All existing `tests/test_attention*.py` and `tests/test_readers_attention.py` tests pass unchanged (identical items, drift on `--check`, visibility rules, and ordering).
