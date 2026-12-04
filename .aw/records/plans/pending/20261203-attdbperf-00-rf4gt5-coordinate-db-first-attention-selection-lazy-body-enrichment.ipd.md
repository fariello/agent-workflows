---
id: rf4gt5
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/rf4gt5.jsonl; use `aw show rf4gt5`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate DB-first attention selection, lazy body enrichment, scoped side passes, and fast query commands

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Graduate open backlog item `mt4ddz` across four sequential child plans (`0da2wl`, `rldyof`, `lg94q6`, `iukwg4`) after prerequisite sibling performance plans `s61ic0` (backlog `5x14bs`) and `9pjh3j` (backlog `9jey5r`) execute. This Set moves artifact selection and filtering for `aw attention`, `aw find`, and `aw ipd board` into `.aw/state/index.db` before Markdown body reads, enriches body counters lazily or from `(mtime_ns, size)`-invalidated SQLite projections, scopes and caches review-staleness and research-reclassification passes, and verifies `< 50 ms` warm artifact selection and filtering on this repository. This orchestrator performs zero direct code or test edits itself.

```mermaid
flowchart TD
    PRE["Prerequisites executed: s61ic0, 9pjh3j"] --> C1["Order 01 (0da2wl): SQLite body_metrics, research_citations, staleness cache, and batch APIs"]
    C1 --> C2["Order 02 (rldyof): HEAD-cached review_staleness_index and DB-backed research_index"]
    C2 --> C3["Order 03 (lg94q6): DB-first aw attention selection, lazy bodies, and scoped side passes"]
    C3 --> C4["Order 04 (iukwg4): DB-first aw find and aw ipd board plus whole-Set < 50 ms validation"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Child plan execution confirmation

- [ ] E-01 CONFIRM 0da2wl REACHED executed
  - Depends on: none
  - Expected outcome: Child plan `0da2wl` (Order 01: SQLite `body_metrics`, `research_citations`, `review_staleness_cache`, batch history, and additive `query` filters in `agent_workflows/artifact_meta.py`) is in `.aw/records/plans/executed/` with `Status: executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM rldyof REACHED executed
  - Depends on: E-01
  - Expected outcome: Child plan `rldyof` (Order 02: persistent `HEAD`-keyed `review_staleness_index` in `agent_workflows/plan_readiness.py` and DB-backed `scoped_pipeline_state` / `cited_by_executed_ids` in `agent_workflows/research_index.py`) is in `.aw/records/plans/executed/` with `Status: executed`.
  - Execution state: pending

- [ ] E-03 CONFIRM lg94q6 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child plan `lg94q6` (Order 03: DB-first `aw attention` selection and filtering, lazy/cached body enrichment, scoped side passes, and intact `--check` contract validation in `agent_workflows/attention.py`) is in `.aw/records/plans/executed/` with `Status: executed`.
  - Execution state: pending

- [ ] E-04 CONFIRM iukwg4 REACHED executed
  - Depends on: E-03
  - Expected outcome: Child plan `iukwg4` (Order 04: DB-first `aw find` and `aw ipd board` in `agent_workflows/plans.py`, `plans_index.py`, `research_index.py`, and `cli.py`, plus whole-Set `< 50 ms` cross-IPD validation) is in `.aw/records/plans/executed/` with `Status: executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `0da2wl` | `20261203-attdbperf-01-0da2wl-add-sqlite-body-metrics-batch-history-and-executed-research.ipd.md` | Extend `.aw/state/index.db` in `artifact_meta.py` with `body_metrics`, `research_citations`, and `review_staleness_cache`, add incremental `(mtime_ns, size)` projection, and add `last_history_batch`, `body_metrics_batch`, `query_research_citations`, staleness cache helpers, and additive `query` filters. | `executed:s61ic0`, `executed:9pjh3j` |
| 02 | `rldyof` | `20261203-attdbperf-02-rldyof-scope-and-persistently-cache-review-staleness-and-db-back-re.ipd.md` | Persist `HEAD`-keyed and incremental `<prev_head>..HEAD` review-staleness verdicts in `plan_readiness.py`, and replace full-corpus research and executed-artifact disk walks in `research_index.py` with `scoped_pipeline_state` and indexed `cited_by_executed_ids`. | `executed:0da2wl` |
| 03 | `lg94q6` | `20261203-attdbperf-03-lg94q6-push-aw-attention-selection-and-filtering-into-sqlite-with-l.ipd.md` | Push `aw attention` selection and filtering into SQLite before Markdown reads, add lazy/cached body-metric enrichment for visible rows only, scope review-staleness and research-reclassification passes to matched candidates, and keep full-repository `aw attention --check` contract checks intact. | `executed:rldyof` |
| 04 | `iukwg4` | `20261203-attdbperf-04-iukwg4-push-aw-find-and-aw-ipd-board-onto-db-first-sqlite-queries-a.ipd.md` | Move `aw find`, `aw find plans`, `aw research find`, and `aw ipd board` onto DB-first SQLite queries before disk walks, remove raw SQL table reads in `cli.py`, and run whole-Set `< 50 ms` validation and bare `python3 -m pytest`. | `executed:lg94q6` |

## Completion criteria (the whole Set is done only when)

- SQLite projections (`body_metrics`, `research_citations`, `review_staleness_cache`), incremental `(mtime_ns, size)` refresh, batch history/metrics/citation readers, and additive `query` filters are implemented and verified in `agent_workflows/artifact_meta.py`. Owner: `0da2wl`.
- `plan_readiness.review_staleness_index` caches verdicts persistently by `HEAD` and file/log `(mtime_ns, size)` with incremental range checks, and `research_index.scoped_pipeline_state` plus `cited_by_executed_ids` query SQLite with zero full-corpus disk walks on metadata-v2 repositories. Owner: `rldyof`.
- `aw attention` (`aw att`) performs artifact selection and filtering in `.aw/state/index.db` before opening Markdown files, skips eager body reads for non-matched and hidden (`done`/`parked`) rows, scopes `review_staleness_index` and `_reclassify_stale_research` strictly to matched candidates, preserves full-repository `aw attention --check` contract checks, and passes all `tests/test_attention*.py` and `tests/test_readers_attention.py` suites unchanged. Owner: `lg94q6`.
- Sibling query commands (`aw find`, `aw find plans`, `aw research find`, `aw ipd board`) select and filter via `.aw/state/index.db` before disk walks, and warm artifact selection and filtering completes in `< 50 ms` across `aw att metastore`, `aw find`, and `aw ipd board` on this repository. Owner: `iukwg4`.

## Cross-IPD validation

- End-to-end warm `< 50 ms` selection, filtering, and zero-unrelated-file-open verification across `aw att metastore`, `aw find plans --set metastore`, `aw find metastore`, `aw research find --set metastore`, and `aw ipd board --pending` (combining `s61ic0`, `9pjh3j`, `0da2wl`, `rldyof`, `lg94q6`, and `iukwg4`) is performed by `iukwg4`.
- Full regression verification across all four new Set performance suites (`tests/test_artifact_meta_body_cache.py`, `tests/test_staleness_and_research_perf.py`, `tests/test_attention_db_first_perf.py`, `tests/test_query_commands_perf.py`), all existing `tests/test_attention*.py`, `tests/test_readers_attention.py`, `tests/test_cli_find.py`, `tests/test_plans*.py`, `tests/test_research_index*.py`, `tests/test_review_staleness_advisory.py`, `tests/test_artifact_meta*.py`, `tests/test_metadata_single_owner.py`, and bare `python3 -m pytest` is performed by `iukwg4`.

## Deferred / out of scope (with reason)

- Deduplicating `attention.py` selector resolution (`selectors.resolve_tokens_across_types`) and eliminating per-item `Path.resolve()` in selector loops (backlog `5x14bs`).
  - Carrier: s61ic0
- Removing N+1 `artifact_meta.read` calls in `check_engine.py`, caching root resolution and table columns in `artifact_meta.py`, and scoping advisory warning checks in `attention.py` (backlog `9jey5r`).
  - Carrier: 9pjh3j
- Skipping per-file `stat()` freshness checks on unchanged directories inside `artifact_meta.check_freshness`, which would miss POSIX in-place file edits and violate `spec 4sd62s` 4.5.
  - Carrier-Declined: `spec 4sd62s` 4.5 requires detecting in-place edits of tracked files without a manual rebuild.

## Scope check

- Over-scope: none. This orchestrator performs no direct edits and delegates every deliverable to child plans `0da2wl`, `rldyof`, `lg94q6`, and `iukwg4`.
- Under-scope: none. Every required outcome (1 through 6) and acceptance criterion of backlog item `mt4ddz` is assigned to a child plan in the table above.

## Required tests / validation

This orchestrator runs no tests directly. Whole-Set `< 50 ms` benchmarking, cross-IPD regression checks, and bare `python3 -m pytest` validation are performed by child `iukwg4` (Order 04).

## Open questions

None. All design boundaries with prerequisites `s61ic0` and `9pjh3j`, schema versioning (`LOADER_VERSION` bump), single-owner metadata compliance (`spec 4sd62s` AC-1), degraded-item synthesis, and `--check` contract preservation are resolved from repository evidence across child plans `0da2wl`, `rldyof`, `lg94q6`, and `iukwg4`.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)(as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction)name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste `aw find plans 0da2wl` showing `0da2wl` under `.aw/records/plans/executed/` with `Status: executed`.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste `aw find plans rldyof` showing `rldyof` under `.aw/records/plans/executed/` with `Status: executed`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste `aw find plans lg94q6` showing `lg94q6` under `.aw/records/plans/executed/` with `Status: executed`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste `aw find plans iukwg4` showing `iukwg4` under `.aw/records/plans/executed/` with `Status: executed`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:

1. **Prerequisites:** This Set is gated on `executed:s61ic0` and `executed:9pjh3j` so every child builds cleanly on the deduplicated SQLite selector resolver, PK-chunked `artifact_meta.query`, and scoped `check_engine` warnings.
2. **Orchestrator retirement:** The runner retires `rf4gt5` to `executed` automatically once every child in `## Child IPDs, sequence, and dependencies` (`0da2wl`, `rldyof`, `lg94q6`, `iukwg4`) reaches `executed` on disk.
3. **Commit and push:** Never use `git add -A`, `git commit -a`, or `--no-verify`, and never push without an explicit human directive.
