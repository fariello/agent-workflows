---
id: k3kye2
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/k3kye2.jsonl; use `aw show k3kye2`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

artifact_meta writer leak scan treats sibling checkout dir names as leaks, so inside a runner lane every message citing another lane's plan id6 is refused; 2xwb9b drops sibling-lane tokens in lanes only
