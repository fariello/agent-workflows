---
id: 20cex-puh96
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/20cex-puh96.jsonl; use `aw show 20cex-puh96`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Pre-existing non-core test failure observed on unmodified HEAD in tests/test_backlog_metadata_duplicate_and_gate_summary.py::BacklogMetadataDuplicateAndGateSummaryTests::test_e2e_producer_blocks_release_duplicate. The test patches releases._BLOCKS_RELEASE_LINE_RE to simulate a producer that leaves a duplicate - Blocks-Release: bullet, which was bypassed by 24nef-poc55 (moving status_set onto artifact_meta) and removed by 33jud-pub66 (moving releases onto artifact_meta.set_legacy_bullet_line). Update the test to exercise duplicate bullet detection through a valid producer simulation or fixture without relying on the retired private regex.

## Summary

Fix test_e2e_producer_blocks_release_duplicate mock after artifact_meta migration
