---
id: 75kag-cum60
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/75kag-cum60.jsonl; use `aw show 75kag-cum60`; agents read .aw/AGENT_QUICKSTART.md -->
Carries 3 candidate production keys for agent_workflows/attention.py with remedy shape 'probe then restore'.

Details in Set findings doc 30kar-dus97 ## Probe queue, ## Budget probe results, and ## Filing plan.

Keys covered:
- _shared_gate_ref (verdict: budget-exhausted, operator: return-none, control: tests/test_attention_priority_blocker.py)
- render_table (verdict: budget-exhausted, operator: return-none, control: tests/test_attention_priority_blocker.py)
- _render_table_row (verdict: budget-exhausted, operator: return-none, control: tests/test_attention_priority_blocker.py)

Deleted test files to mine: the queue's control files (tests/test_attention_priority_blocker.py) plus 66sat-soq82 ## Derived properties; source 19313eed^.
Remedy: probe then restore.
Carried from 38fow-qok99 via plan 78jog-hoz87.

## Summary

Probe then restore behavioral test coverage for attention
