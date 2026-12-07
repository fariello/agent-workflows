---
id: 10hah-ric38
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/10hah-ric38.jsonl; use `aw show 10hah-ric38`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

F-28 setter-byte field list omits Coverage and Coverage-Fingerprint, so record-file assertions such as assertIn("- Coverage: pass", orch_txt) in tests/test_gradcover_end_to_end.py are not counted or converted before the metastore cutover
