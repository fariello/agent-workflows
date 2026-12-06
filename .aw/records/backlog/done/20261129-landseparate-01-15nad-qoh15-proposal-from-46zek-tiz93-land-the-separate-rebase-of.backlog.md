---
id: 15nad-qoh15
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/15nad-qoh15.jsonl; use `aw show 15nad-qoh15`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

Proposal from 46zek-tiz93: Land the separate rebase of

## Agent Proposal from 46zek-tiz93

- Run-Id: run-20261129T225413Z-2465985
- Proposing-Item: 46zek-tiz93
- Lane-Branch: aw/lane/46zek-tiz93
- Blocked-By: main is still at 8ebfea50f where git apply --index .aw/system/cutover/metastore-docs.cutover.patch rejects (.aw/system/managed-sections.json:1210, AGENTS.md:80, agent_workflows/engine.py:1751) and git apply .aw/system/cutover/metastore-code.cutover.patch rejects (tests/test_rereview_reviewed_plan.py:535); maintainer selected rebasing both cutover patches separately on main first rather than inside lane 46zek-tiz93.
- Size: material

### Why
The maintainer explicitly declined in-lane rebasing and directed rebasing both cutover patches separately on main first; main has not yet advanced past 8ebfea50f, and this lane cannot write to main or modify .aw/system/cutover/metastore-docs.cutover.patch outside Scope-Paths.

### Proposed Change
Land the separate rebase of .aw/system/cutover/metastore-docs.cutover.patch and .aw/system/cutover/metastore-code.cutover.patch onto commit 05e11968a on main (tracked under backlog item 76hej-rub96 at commit bde699d5e4b0c3bc7c91a91cdbe0bbd14e97fc6f on aw/lane/46zek-tiz93), verify both cutover patch guard test modules and the bare core suite pass, and then retry Batch U05 (46zek-tiz93) from the updated main.

### Affected Paths
- .aw/system/cutover/metastore-docs.cutover.patch
- .aw/system/cutover/metastore-code.cutover.patch
