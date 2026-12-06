---
id: 27heh-mit31
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/27heh-mit31.jsonl; use `aw show 27heh-mit31`; agents read .aw/AGENT_QUICKSTART.md -->
The lost_guard_census scanner identified 46 unowned dangling test-path candidates in shipped source (agent_workflows/ and tools/) deleted by commit 19313eed. Top clusters (tests/test_orchestrator_probe_cache.py, tests/test_runner_item_dependencies.py, tests/test_review_findings_cascade.py) are tracked in dedicated backlog items. This rollup item tracks the remaining unowned candidate paths (e.g. tests/test_rununify_conflicts.py, tests/test_durable_capture.py, tests/test_lane_tool_identity.py, tests/test_reporting_contract.py, etc.) to ensure that no dangling test citations are silently abandoned.

## Summary

Rollup tracking remaining unowned dangling test citations from the 19313eed suite trim
