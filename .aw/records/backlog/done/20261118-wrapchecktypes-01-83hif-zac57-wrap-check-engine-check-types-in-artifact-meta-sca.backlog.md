---
id: 83hif-zac57
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/83hif-zac57.jsonl; use `aw show 83hif-zac57`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Discovered while running aw check all --agent during metastore Order 143 (46bim-yof35): check_engine.check_types runs per-type and cross-tree checks sequentially without an outer artifact_meta.scan_once() and artifact_meta.ephemeral_if_uninitialized() context. When .aw/state/index.db is absent (fresh worktree or deleted cache), every inner _meta_records_with_fields, _meta_state_map, and _meta_state_for_path call rebuilds a fresh in-memory SQLite database over the full corpus, making aw check all --agent take ~8 minutes instead of ~20 seconds.

## Summary

Wrap check_engine.check_types in artifact_meta.scan_once and ephemeral_if_uninitialized
