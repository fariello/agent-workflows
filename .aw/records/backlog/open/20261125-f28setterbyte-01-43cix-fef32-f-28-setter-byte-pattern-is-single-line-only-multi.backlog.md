---
id: 43cix-fef32
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/43cix-fef32.jsonl; use `aw show 43cix-fef32`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

F-28 setter-byte pattern is single-line only: multi-line assertIn over record files and bare-label negative checks (assertNotIn("Blocks-Release", text)) escape the count, so later batches and the cutover can miss or silently weaken them
