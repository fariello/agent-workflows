---
id: 92vuy-qar20
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/92vuy-qar20.jsonl; use `aw show 92vuy-qar20`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Discovered while moving check_engine.build_graduation_reverse_index onto artifact_meta in metastore Order 143 (46bim-yof35): artifact_meta._parse_bullet_metadata_with_loose uses bullets.setdefault so read_text retains only the first From-Backlog or From-Spec bullet, and project_artifact treats from_backlog and from_spec as scalar strings. Legacy cache loading (load_legacy_artifact, _store_legacy_artifact_projection) and artifact_meta.query_lineage were updated in 46bim-yof35 so build_graduation_reverse_index preserves multi-bullet From-Backlog records for tests/test_from_backlog_cardinality.py; read_text and event-log projection remain to align.

## Summary

Align artifact_meta.read_text and project_artifact with multi-bullet lineage
