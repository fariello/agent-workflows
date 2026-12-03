---
id: bf3fel
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/bf3fel.jsonl; use `aw show bf3fel`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed when aw agy run launched Attended: required plan 5qyba0 in run-20261130T043438Z-3007337: the runner allocated an isolated git worktree (.aw/worktrees/5qyba0) that does not contain gitignored main-checkout files (.aw/records/history.jsonl and .aw/state/durable/migrations/m0001/descriptions.jsonl), while lane containment forbids the agent from reading outside its worktree. For 5qyba0 the maintainer had to manually copy both files into the worktree; for cxxmyv next, the cutover commit itself must run in the main checkout that owns the sidecar and main branch. Fix runner_shared.py / agy_run.py / oc_runipd.py so Attended: required plans (or plans declaring main-checkout execution / gitignored inputs) run without worktree isolation or explicitly prompt/stage required inputs.

## Summary

Prevent aw agy run and aw oc run from isolating Attended: required plans that require main-checkout gitignored files
