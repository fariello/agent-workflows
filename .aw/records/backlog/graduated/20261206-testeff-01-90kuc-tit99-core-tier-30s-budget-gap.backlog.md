---
id: 90kuc-tit99
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/90kuc-tit99.jsonl; use `aw show 90kuc-tit99`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

After eliminating all live-repository leaks in Set testeff Order 01 (37vah-sat71), all 6 modified test files run in 6.90s total (284 tests), cutting core-tier wall time from 119.36s to 64.94s under aw suite on 6 workers (85.69s under bare python3 -m pytest). However, 247 files (3,969 tests) remain marked pytest.mark.core, so bare python3 -m pytest still exits 1 on conftest.py's 30.00s core-tier wall-time budget. Several top-10 slowest remaining core tests (tests/test_fixture_codemod.py, tests/test_check_engine.py, tests/test_companion_runner_integration.py, tests/test_attributable_typecheck.py, tests/test_runner_queue_binding.py, tests/test_kiro_runipd.py) are outside Orders 01-03 scope, and sibling plans 49sem-geh94 (V-05) and 23qaj-keg13 (V-02) also require bare python3 -m pytest to pass. Track core-tier composition/speedup for out-of-scope slow core files and align sibling V-items with aw suite vs. bare pytest budget enforcement.
