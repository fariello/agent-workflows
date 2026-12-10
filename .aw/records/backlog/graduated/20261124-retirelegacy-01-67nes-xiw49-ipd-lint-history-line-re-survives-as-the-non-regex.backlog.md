---
id: 67nes-xiw49
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/67nes-xiw49.jsonl; use `aw show 67nes-xiw49`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

ipd_lint._HISTORY_LINE_RE survives as the non-regex _LegacyHistoryLineMatcher shim whose docstring says 13cuh-mam42 retires it; check_engine._has_matching_history_line and two tests still call it, so retire the shim by moving those callers onto artifact_meta history
