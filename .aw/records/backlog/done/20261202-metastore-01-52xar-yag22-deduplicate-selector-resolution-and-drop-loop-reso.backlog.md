---
id: 52xar-yag22
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/52xar-yag22.jsonl; use `aw show 52xar-yag22`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

Deduplicate attention selector resolution and eliminate per-item Path.resolve loops (< 50 ms budget)

## Hard performance mandate (< 50 ms)

Post-metastore `aw` tools **must** complete artifact selection and filtering in **under 50 ms** (`< 50 ms`), full stop.

- Moving `aw attention` (`aw att`) and similar artifact queries onto SQLite so they run in milliseconds instead of seconds was the primary purpose of the metastore work (backlog `32yis-qef80`, spec `45xew-rij49`).
- Measured baseline on this repository (~3,780 rows in `.aw/state/index.db`): raw SQLite `SELECT ... WHERE set_id = 'metastore'` takes 0.94 ms and warm `artifact_meta.query(set_id='metastore', include_fields=True)` takes 18.8 ms, while `aw att metastore` takes ~5.8 seconds end to end.
- If this toolkit cannot complete artifact selection and filtering in under 50 ms on a repository with ~3,780 tracked records, it will be unusable in a large repository with a large team and hundreds of thousands of Markdown files.
- Any implementation that falls back to full-corpus disk walks, N+1 per-artifact SQLite reads, or full-repository side passes before applying selectors fails this mandate and **must not** be accepted.

## Problem

On `aw att metastore`, selector matching alone consumes **~570 ms (10% of `main()` wall time)** for a single token (`metastore`):

1. `agent_workflows/attention.py::_run_with_scan_once` calls `agent_workflows/attention.py::selector_match_facts` (356 ms) and then immediately calls `agent_workflows/attention.py::filter_items_by_selectors` again (465 ms total across 2 calls, overlapping with `selector_match_facts`).
2. `selector_match_facts` calls `filter_items_by_selectors` per token (which calls `agent_workflows/selectors.py::resolve_selectors` across all 8 record types), then calls `selectors.py::resolve_selectors` across all 8 record types a second time to test whether every record type raised, and then `_run_with_scan_once` calls `filter_items_by_selectors` a third time across all 8 record types. One selector token triggers **24 calls to `selectors.py::resolve_selectors`** (150 ms).
3. Inside `filter_items_by_selectors`, the loop executes `(repo_root / it.path).resolve()` on every scanned item on each call (~7,378 `Path.resolve()` / `realpath()` calls across 3,689 items).

## Required outcome

1. Resolve each selector token **once** against `.aw/state/index.db` through `agent_workflows/artifact_meta.py` and `agent_workflows/selectors.py`, and share that resolved result between `agent_workflows/attention.py::selector_match_facts` and `agent_workflows/attention.py::filter_items_by_selectors`.
2. Eliminate per-item `Path.resolve()` calls inside `agent_workflows/attention.py::filter_items_by_selectors` and `agent_workflows/attention.py::selector_match_facts`. Canonicalize `repo_root` once outside the loop and compare normalized repo-relative POSIX paths (or `id6` keys from `.aw/state/index.db`).
3. Preserve all selector semantics unchanged: unresolved-selector refusal (`EXIT_UNRESOLVED_SELECTOR`), excluded-tree explanation (`resolve_excluded_tree_matches`), standing vocabulary exemptions (`selector_vocabulary`), malformed-selector error detection, and malformed-artifact drift location matching.

## Acceptance criteria

- A single selector token such as `aw att metastore` resolves via SQLite in one pass instead of 24 `selectors.py::resolve_selectors` invocations.
- Zero per-item `Path.resolve()` calls execute inside `filter_items_by_selectors` or `selector_match_facts`.
- Selector resolution and filtering contribute only a few milliseconds toward the mandatory **`< 50 ms`** end-to-end artifact selection and filtering budget on this repository (together with sibling `metastore` performance items `59qiv-geg99` and `57ket-jop16`), verified by pasted timing measurements.
- All selector, unresolved-selector refusal, excluded-tree, and attention test suites pass unchanged.
