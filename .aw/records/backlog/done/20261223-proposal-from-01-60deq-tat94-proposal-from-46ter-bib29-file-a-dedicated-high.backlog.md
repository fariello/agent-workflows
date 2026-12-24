---
id: 60deq-tat94
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/60deq-tat94.jsonl; use `aw show 60deq-tat94`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Agent Proposal from 46ter-bib29

- Run-Id: run-20261224T000102Z-3783501
- Proposing-Item: 46ter-bib29
- Lane-Branch: aw/lane/46ter-bib29
- Blocked-By: Core tier wall time: 110.32s exceeded budget of 30.00s. (Host 1-minute load average: 3.79 on 12 CPUs; 3907 passed, 1 skipped, 7 warnings in 110.32s; exit 1 from conftest.py::pytest_sessionfinish)
- Kind: gate-change
- Size: material

### Why
All 6 core-marked tests in plan 46ter-bib29's modified synth test files total 1.44s of call time (max 0.46s) and none of the top 10 slowest core tests are synth tests; reducing 3,907 repository core tests from 110.32s to under 30.00s or modifying conftest.py's budget gate is outside plan 46ter-bib29's scope.

### Proposed Change
File a dedicated high-priority bug backlog item (via aw backlog new) and scoped plan to bring bare python3 -m pytest back under the 30.00s core-tier wall-time budget (by pruning or optimizing unrelated core-marked tests or revisiting the budget in conftest.py), then re-run V-05(b) on branch aw/lane/46ter-bib29 to complete finalization.

### Affected Paths
- conftest.py
- tests/
