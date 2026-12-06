---
id: 50seq-ref98
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/50seq-ref98.jsonl; use `aw show 50seq-ref98`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

artifact_meta writer leak scan treats sibling checkout dir names as leaks, so inside a runner lane every message citing another lane's plan id6 is refused; 24nef-poc55 drops sibling-lane tokens in lanes only
