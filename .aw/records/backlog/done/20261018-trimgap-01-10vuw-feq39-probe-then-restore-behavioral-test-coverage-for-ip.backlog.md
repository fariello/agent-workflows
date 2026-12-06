---
id: 10vuw-feq39
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/10vuw-feq39.jsonl; use `aw show 10vuw-feq39`; agents read .aw/AGENT_QUICKSTART.md -->
Carries 2 candidate production keys for agent_workflows/ipd_lint.py with remedy shape 'probe then restore'.

Details in Set findings doc 30kar-dus97 ## Probe queue, ## Budget probe results, and ## Filing plan.

Keys covered:
- lint_file (verdict: budget-exhausted, operator: return-none, control: tests/test_ipd_dependency_check.py)
- check_item_dependencies (verdict: budget-exhausted, operator: return-none, control: tests/test_ipd_dependency_check.py)

Deleted test files to mine: the queue's control files (tests/test_ipd_dependency_check.py) plus 66sat-soq82 ## Derived properties; source 19313eed^.
Remedy: probe then restore.
Carried from 38fow-qok99 via plan 78jog-hoz87.

## Summary

Probe then restore behavioral test coverage for ipd_lint
