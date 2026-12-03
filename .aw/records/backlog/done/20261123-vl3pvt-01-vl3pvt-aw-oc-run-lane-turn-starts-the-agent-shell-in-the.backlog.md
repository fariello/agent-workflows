---
id: vl3pvt
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/vl3pvt.jsonl; use `aw show vl3pvt`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

aw oc run lane turn starts the agent shell in the main checkout rather than the lane worktree, so edits made without an explicit workdir land in main (observed run-20261123T035302Z-2681364 item 145-mv0j4k)
