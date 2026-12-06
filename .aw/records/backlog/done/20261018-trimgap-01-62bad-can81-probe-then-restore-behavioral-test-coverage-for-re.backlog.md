---
id: 62bad-can81
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/62bad-can81.jsonl; use `aw show 62bad-can81`; agents read .aw/AGENT_QUICKSTART.md -->
Carries 3 candidate production keys for agent_workflows/record_history.py with remedy shape 'probe then restore'.

Details in Set findings doc 30kar-dus97 ## Probe queue, ## Budget probe results, and ## Filing plan.

Keys covered:
- _endpoint_id6 (verdict: budget-exhausted, operator: return-none, control: tests/test_artifact_rename.py)
- append_rename (verdict: budget-exhausted, operator: raise, control: tests/test_rename_ledger.py)
- record_rename (verdict: budget-exhausted, operator: raise, control: tests/test_rename_ledger.py)

Deleted test files to mine: the queue's control files (tests/test_artifact_rename.py, tests/test_rename_ledger.py) plus 66sat-soq82 ## Derived properties; source 19313eed^.
Remedy: probe then restore.
Carried from 38fow-qok99 via plan 78jog-hoz87.

## Summary

Probe then restore behavioral test coverage for record_history
