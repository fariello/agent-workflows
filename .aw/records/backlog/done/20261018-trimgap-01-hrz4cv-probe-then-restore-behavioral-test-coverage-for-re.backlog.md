---
id: hrz4cv
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/hrz4cv.jsonl; use `aw show hrz4cv`; agents read .aw/AGENT_QUICKSTART.md -->
Carries 3 candidate production keys for agent_workflows/record_history.py with remedy shape 'probe then restore'.

Details in Set findings doc wo21z5 ## Probe queue, ## Budget probe results, and ## Filing plan.

Keys covered:
- _endpoint_id6 (verdict: budget-exhausted, operator: return-none, control: tests/test_artifact_rename.py)
- append_rename (verdict: budget-exhausted, operator: raise, control: tests/test_rename_ledger.py)
- record_rename (verdict: budget-exhausted, operator: raise, control: tests/test_rename_ledger.py)

Deleted test files to mine: the queue's control files (tests/test_artifact_rename.py, tests/test_rename_ledger.py) plus hpjj44 ## Derived properties; source 19313eed^.
Remedy: probe then restore.
Carried from lrnh5f via plan b83dpg.

## Summary

Probe then restore behavioral test coverage for record_history
