---
id: kkzvca
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/kkzvca.jsonl; use `aw show kkzvca`; agents read .aw/AGENT_QUICKSTART.md -->
Carries 2 candidate production keys for agent_workflows/ipd_lint.py with remedy shape 'probe then restore'.

Details in Set findings doc wo21z5 ## Probe queue, ## Budget probe results, and ## Filing plan.

Keys covered:
- lint_file (verdict: budget-exhausted, operator: return-none, control: tests/test_ipd_dependency_check.py)
- check_item_dependencies (verdict: budget-exhausted, operator: return-none, control: tests/test_ipd_dependency_check.py)

Deleted test files to mine: the queue's control files (tests/test_ipd_dependency_check.py) plus hpjj44 ## Derived properties; source 19313eed^.
Remedy: probe then restore.
Carried from lrnh5f via plan b83dpg.

## Summary

Probe then restore behavioral test coverage for ipd_lint
