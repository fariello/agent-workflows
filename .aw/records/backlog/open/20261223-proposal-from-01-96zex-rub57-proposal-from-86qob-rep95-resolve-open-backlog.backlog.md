---
id: 96zex-rub57
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/96zex-rub57.jsonl; use `aw show 96zex-rub57`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Agent Proposal from 86qob-rep95

- Run-Id: run-20261223T091704Z-1416456
- Proposing-Item: 86qob-rep95
- Lane-Branch: aw/lane/86qob-rep95
- Blocked-By: CORE TIER BUDGET EXCEEDED: Core tier wall time: 30.93s exceeded budget of 30.00s (Host 1-minute load average: 4.59 on 12 CPUs; baseline without tests/test_walktest_offline.py measured 30.94s at load 5.62, exit code 1).
- Kind: gate-change
- Size: material

### Why
Baseline HEAD already exceeds the 30.00s core-tier wall-time budget before adding this plan's files (tracked by open backlog items 15gez-jaw54 and 62qah-jes27). Modifying conftest.py or unrelated slow core tests is outside the declared scope of IPD 86qob-rep95.

### Proposed Change
Resolve open backlog items 15gez-jaw54 / 62qah-jes27 to reclaim core-tier headroom below 30.00s (or re-run bare python3 -m pytest under lower host contention), then update V-03 to pass and finalize 86qob-rep95.

### Affected Paths
- conftest.py
- tests/test_kiro_review_session_continuity.py
- tests/test_tmp_inode_cleanup.py
