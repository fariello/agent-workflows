---
id: 19bex-baz31
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/19bex-baz31.jsonl; use `aw show 19bex-baz31`; agents read .aw/AGENT_QUICKSTART.md -->
Carries 4 candidate production keys for agent_workflows/run_evidence.py with remedy shape 'probe then restore'.

Details in Set findings doc 30kar-dus97 ## Probe queue, ## Budget probe results, and ## Filing plan.

Keys covered:
- validate_evidence (verdict: budget-exhausted, operator: return-none, control: tests/test_benchmark_corpus.py)
- _porcelain_paths (verdict: budget-exhausted, operator: return-none, control: tests/test_begin_dirty_gate_scope.py)
- dirty_within (verdict: budget-exhausted, operator: return-none, control: tests/test_begin_dirty_gate_scope.py)
- get_git_head (verdict: budget-exhausted, operator: return-none, control: tests/test_begin_dirty_gate_scope.py)

Deleted test files to mine: the queue's control files (tests/test_begin_dirty_gate_scope.py, tests/test_benchmark_corpus.py) plus 66sat-soq82 ## Derived properties; source 19313eed^.
Remedy: probe then restore.
Carried from 38fow-qok99 via plan 78jog-hoz87.

## Summary

Probe then restore behavioral test coverage for run_evidence
