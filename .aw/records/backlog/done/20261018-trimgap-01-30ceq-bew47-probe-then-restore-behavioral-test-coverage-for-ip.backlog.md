---
id: 30ceq-bew47
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/30ceq-bew47.jsonl; use `aw show 30ceq-bew47`; agents read .aw/AGENT_QUICKSTART.md -->
Carries 4 candidate production keys for agent_workflows/ipd_lifecycle.py with remedy shape 'probe then restore'.

Details in Set findings doc 30kar-dus97 ## Probe queue, ## Budget probe results, and ## Filing plan.

Keys covered:
- _baseline_ambiguity (verdict: budget-exhausted, operator: return-none, control: tests/test_begin_dirty_gate_scope.py)
- begin (verdict: budget-exhausted, operator: return-none, control: tests/test_begin_dirty_gate_scope.py)
- _execution_cohesive_committed_paths (verdict: budget-exhausted, operator: return-none, control: tests/test_finalize_scope_ownership.py)
- finalize_precheck (verdict: budget-exhausted, operator: return-none, control: tests/test_finalize_exact_attribution.py)

Deleted test files to mine: the queue's control files (tests/test_begin_dirty_gate_scope.py, tests/test_finalize_exact_attribution.py, tests/test_finalize_scope_ownership.py) plus 66sat-soq82 ## Derived properties; source 19313eed^.
Remedy: probe then restore.
Carried from 38fow-qok99 via plan 78jog-hoz87.

## Summary

Probe then restore behavioral test coverage for ipd_lifecycle
