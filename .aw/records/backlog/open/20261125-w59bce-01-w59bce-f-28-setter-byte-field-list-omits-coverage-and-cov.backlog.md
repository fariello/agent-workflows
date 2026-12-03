---
id: w59bce
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/w59bce.jsonl; use `aw show w59bce`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

F-28 setter-byte field list omits Coverage and Coverage-Fingerprint, so record-file assertions such as assertIn("- Coverage: pass", orch_txt) in tests/test_gradcover_end_to_end.py are not counted or converted before the metastore cutover
