---
id: 48tum-wad79
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/48tum-wad79.jsonl; use `aw show 48tum-wad79`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Agent Proposal from 17fej-puq13

- Run-Id: run-20261223T023928Z-847573
- Proposing-Item: 17fej-puq13
- Lane-Branch: aw/lane/17fej-puq13
- Blocked-By: 11 failed, 15955 passed, 8 skipped, 1 xpassed, 21 warnings in 523.42s (0:08:43); make: *** [Makefile:32: test-all] Error 1
- Kind: different-approach
- Size: material

### Why
IPD 17fej-puq13 declares only tests/slow_allowlist.txt in scope_paths, whereas the 11 deterministic make test-all failures require material out-of-scope fixes across agent_workflows/engine.py (regression from 45yiv-pej81) and 6 unrelated test suites pre-existing on main.

### Proposed Change
Resolve the 7 filed thoroughred bug backlog items (78yuk-fid40 for the 45yiv-pej81 engine.py/test_install_commit.py regression, plus 14dap-fiv26, 71yug-jaj74, 96hej-cec40, 43nac-keq28, 65vaw-nej28, and 87waj-hif80), integrate them to main, and re-run 17fej-puq13 V-02 (make test-all) to verify 0 failures and finalize Set testeff3.

### Affected Paths
- agent_workflows/engine.py
- tests/test_install_commit.py
- tests/test_collision_population_parity.py
- tests/test_orchestrator_probe_quotes.py
- tests/test_options_anywhere.py
- tests/test_record_owner_root.py
- tests/test_query_commands_perf.py
- tests/test_clean_target_zero_delta_e2e.py
- tests/test_work_begin_plan_path_outside_root.py
