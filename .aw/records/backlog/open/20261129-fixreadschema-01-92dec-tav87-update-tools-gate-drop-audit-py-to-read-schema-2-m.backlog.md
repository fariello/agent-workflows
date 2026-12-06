---
id: 92dec-tav87
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/92dec-tav87.jsonl; use `aw show 92dec-tav87`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during unmarked test Batch U04 (30dop-wot90) inside .aw/system/cutover/metastore-code.cutover.patch. tools/gate_drop_audit.py was omitted from the cutover code patch and still reads blocks_release, work_kind, and ## Workflow history exclusively from markdown text in tools/gate_drop_audit.py::census and extract_close_info. On a schema-2 log-format repository, census() skips every log-backed done backlog item (returning candidates_checked=0 and total_findings=0). Updating tools/gate_drop_audit.py to read state and event history via artifact_meta under artifact_meta.ephemeral_if_uninitialized() (preserving the read-only zero-write invariant) unblocks the 7 failing tests in tests/test_gate_drop_audit.py.

## Summary

Update tools/gate_drop_audit.py to read schema-2 metadata logs under ephemeral_if_uninitialized
