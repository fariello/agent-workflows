---
id: 97jib-vip99
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/97jib-vip99.jsonl; use `aw show 97jib-vip99`; agents read .aw/AGENT_QUICKSTART.md -->
Commit 19313eed deleted tests/test_runner_item_dependencies.py. Its InRunExecutedDependencyTests suite pinned that manifest_entry_is_selectable preserves executed plans as selectable queue entries. An in-memory mutation probe breaking this behavior left the test suite fully green, confirming this production property has zero surviving test coverage. Behavioral coverage should be restored driving the queue selection logic.

## Summary

Restore behavioral test coverage for manifest_entry_is_selectable preserving executed entries
