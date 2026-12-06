---
id: 19cab-hez91
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/19cab-hez91.jsonl; use `aw show 19cab-hez91`; agents read .aw/AGENT_QUICKSTART.md -->
Found while graduating 97mor-wok30 (plan 63way-mew13). tools/ipdrunner/test_runagy.py is outside testpaths=["tests"], so no gate runs it. At HEAD 8538be828, `python3 -m pytest tools/ipdrunner/test_runagy.py -o addopts="" -q -p no:randomly` reports `10 failed, 15 passed`. Failure shapes: 7 subprocess runs exit 2 with RUN-STRUCTURE-PREFLIGHT IPD-M101 'Concern: required field missing' (the fixture plan predates the Concern field); one prompt-text assertion expects an older Concurrent Work paragraph than agy_runipd now emits; one dependency-satisfaction assertion (line ~314) gets False. Not yet known which failures are stale tests and which are product regressions; triage each, fix or retire, then relocate the module into tests/ and remove its exemption from the uncollected-test-module guard that 63way-mew13 adds.

## Summary

Triage the 10 failing tests in uncollected tools/ipdrunner/test_runagy.py and bring it under a gate
