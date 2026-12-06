---
id: 35yac-yaz42
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/35yac-yaz42.jsonl; use `aw show 35yac-yaz42`; agents read .aw/AGENT_QUICKSTART.md -->
Carries 3 candidate production keys for agent_workflows/runner_shared.py with remedy shape 'probe then restore'.

Details in Set findings doc 30kar-dus97 ## Probe queue, ## Budget probe results, and ## Filing plan.

Keys covered:
- spec_impacts_for_queue (verdict: budget-exhausted, operator: return-none, control: tests/test_spec_visibility.py)
- expand_selectors (verdict: budget-exhausted, operator: return-none, control: tests/test_runipd_selector_admission.py)
- route_recovery_turn (verdict: budget-exhausted, operator: return-none, control: tests/test_resumedupe.py)

Deleted test files to mine: the queue's control files (tests/test_resumedupe.py, tests/test_runipd_selector_admission.py, tests/test_spec_visibility.py) plus 66sat-soq82 ## Derived properties; source 19313eed^.
Remedy: probe then restore.
Carried from 38fow-qok99 via plan 78jog-hoz87.

## Summary

Probe then restore behavioral test coverage for runner_shared
