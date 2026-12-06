---
id: 66gug-rod26
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/66gug-rod26.jsonl; use `aw show 66gug-rod26`; agents read .aw/AGENT_QUICKSTART.md -->
WHAT IS WRONG: `tests/test_oc_runipd.py::StallWatchdogTests::test_stall_watchdog_does_not_trip_on_active_child` sets `--stall-timeout 0.5`. Under full parallel test suite load with 37+ xdist workers, Python process startup for `active_child` (`import json, pathlib, re, sys, time`) can exceed 0.5s before printing its first event line. The driver stall watchdog trips and kills the child (`KeyboardInterrupt` in importlib), failing the test with exit code 1. When run in isolation, the test passes reliably in ~7.5s.

## Summary

test_stall_watchdog_does_not_trip_on_active_child flakes under parallel test suite load due to 0.5s timeout
