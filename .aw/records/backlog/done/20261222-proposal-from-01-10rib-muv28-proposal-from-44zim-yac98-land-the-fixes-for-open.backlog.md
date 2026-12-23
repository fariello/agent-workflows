---
id: 10rib-muv28
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/10rib-muv28.jsonl; use `aw show 10rib-muv28`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Agent Proposal from 44zim-yac98

- Run-Id: run-20261222T210056Z-3411878
- Proposing-Item: 44zim-yac98
- Lane-Branch: aw/lane/44zim-yac98
- Blocked-By: V-05 exited 1 on 2/3 bare core-tier runs (CORE TIER BUDGET EXCEEDED: 54.88s and 30.27s vs 30.00s budget, 0 test failures) and on 2/2 thorough-slice runs (FAILED tests/test_oc_runipd.py::TestDeferredReattemptBacklogCloseCoordinatorWorktree::test_case4b_record_only_raced_arm_fails_to_land_close: AssertionError: True is not false, 1 failed, 509 passed).
- Kind: tool-defect
- Size: material

### Why
Both failures are pre-existing defects on main outside 44zim-yac98's approved scope (Ctrl-C prompt-injection flake investigation and POSIX supervision-thread signal masking): test_case4b_record_only_raced_arm_fails_to_land_close is a material production regression in retry_deferred_integrations/process_autoclose introduced by commit 3f0187928 (already tracked by open backlog item 87bij-cif36), and the 30.00s core-tier wall-time budget overruns across 3981 tests are already tracked by open backlog items 15gez-jaw54, 62qah-jes27, and 39vof-dem47.

### Proposed Change
Land the fixes for open backlog items 87bij-cif36 (prevent process_autoclose in retry_deferred_integrations from overwriting raced or refused coordinator backlog closes) and 15gez-jaw54/62qah-jes27 (restore core-tier wall-time headroom under the 30.00s budget), then rebase aw/lane/44zim-yac98 and re-run V-05 to complete finalization.

### Affected Paths
- agent_workflows/runner_shared.py
- tests/test_kiro_review_session_continuity.py
