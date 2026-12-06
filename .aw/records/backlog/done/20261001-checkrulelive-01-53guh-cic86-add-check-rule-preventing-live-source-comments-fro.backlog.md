---
id: 53guh-cic86
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/53guh-cic86.jsonl; use `aw show 53guh-cic86`; agents read .aw/AGENT_QUICKSTART.md -->
As documented in plan 25dux-baz13 Deferred section, over 60 test citations in agent_workflows/ dangle. Sibling plan 88rak-joq76 added test_docs_test_citations.py to prevent dangling citations in docs. A corresponding check rule or linter check for agent_workflows/ source comments should be designed and added once the baseline cleanup is complete.

## Summary

Add check rule preventing live source comments from citing nonexistent test files
