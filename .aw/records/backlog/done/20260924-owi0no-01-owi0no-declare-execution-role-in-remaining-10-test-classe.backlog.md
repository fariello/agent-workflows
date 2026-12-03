---
id: owi0no
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/owi0no.jsonl; use `aw show owi0no`; agents read .aw/AGENT_QUICKSTART.md -->
When AW_EXECUTION_ROLE=worker is reasserted during test runs, 42 tests in tests/test_ipd_lifecycle_cli.py fail with AW-LIFECYCLE-ROLE-001 because only BeginCliTests declares its execution role. The remaining 10 test classes inherit the ambient role rather than declaring it.

## Summary

Declare execution role in remaining 10 test classes of test_ipd_lifecycle_cli.py
