---
id: 98qiy-bud68
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/98qiy-bud68.jsonl; use `aw show 98qiy-bud68`; agents read .aw/AGENT_QUICKSTART.md -->
Carries 2 candidate production keys for agent_workflows/config.py with remedy shape 'probe then restore'.

Details in Set findings doc 30kar-dus97 ## Probe queue, ## Budget probe results, and ## Filing plan.

Keys covered:
- findings_gate_threshold (verdict: budget-exhausted, operator: return-none, control: tests/test_plan_readiness_recheck.py)
- read_review_findings_gate (verdict: budget-exhausted, operator: return-none, control: tests/test_plan_readiness_recheck.py)

Deleted test files to mine: the queue's control files (tests/test_plan_readiness_recheck.py) plus 66sat-soq82 ## Derived properties; source 19313eed^.
Remedy: probe then restore.
Carried from 38fow-qok99 via plan 78jog-hoz87.

## Summary

Probe then restore behavioral test coverage for config
