---
id: 68tax-veh22
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/68tax-veh22.jsonl; use `aw show 68tax-veh22`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

In agent_workflows/cli.py::_run_check, seen_fixes is a Python set populated across all check findings and then iterated directly to build next_actions. When aw check reports multiple findings with distinct fix strings (for example an info check.ipd-lint-diagnostic alongside an error check.scope-path-target-stale), the first item in next_actions and the compact --agent next field depend on PYTHONHASHSEED and can surface an info fix instead of an error fix. Preserve deterministic severity-first and encounter order (for example a list or ordered dict keyed by fix, prioritizing error findings before warning and info).
