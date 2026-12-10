---
id: 42wer-vim37
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/42wer-vim37.jsonl; use `aw show 42wer-vim37`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

tests/test_index_write_agent_records.py and tests/test_index_check_agent_records.py are outside the core test tier, so metastore 37koj-qic33 left 17 cases failing unnoticed by the bare merge gate (measured at c88c4f902)
