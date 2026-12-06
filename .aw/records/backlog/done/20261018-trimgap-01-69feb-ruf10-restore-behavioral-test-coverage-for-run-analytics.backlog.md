---
id: 69feb-ruf10
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/69feb-ruf10.jsonl; use `aw show 69feb-ruf10`; agents read .aw/AGENT_QUICKSTART.md -->
Carries 4 candidate production keys for agent_workflows/run_analytics_telemetry.py with remedy shape 'restore behavioral coverage'.

Details in Set findings doc 30kar-dus97 ## Probe queue, ## Budget probe results, and ## Filing plan.

Keys covered:
- _validate_label_list (verdict: unguarded, operator: return-none, control: tests/test_run_analytics_telemetry.py)
- _validate_tool_versions (verdict: unguarded, operator: return-none, control: tests/test_run_analytics_telemetry.py)
- node_pseudonym (verdict: unguarded, operator: return-none, control: tests/test_run_analytics_telemetry.py)
- _validate_number_map (verdict: unguarded, operator: return-none, control: tests/test_run_analytics_telemetry.py)

Deleted test files to mine: the queue's control files (tests/test_run_analytics_telemetry.py) plus 66sat-soq82 ## Derived properties; source 19313eed^.
Remedy: restore behavioral coverage.
Carried from 38fow-qok99 via plan 78jog-hoz87.

## Summary

Restore behavioral test coverage for run_analytics_telemetry
