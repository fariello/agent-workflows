---
id: 88tad-gud39
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/88tad-gud39.jsonl; use `aw show 88tad-gud39`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during 26rom-xas30 commit of new package agent_workflows/migrations/: although .gitignore ignores __pycache__/, aw commit reported advisory check.scope-drift for agent_workflows/migrations/__pycache__/__init__.cpython-314.pyc and agent_workflows/migrations/__pycache__/chain.cpython-314.pyc.

## Summary

check.scope-drift flags gitignored __pycache__/*.pyc inside new directories during aw commit
