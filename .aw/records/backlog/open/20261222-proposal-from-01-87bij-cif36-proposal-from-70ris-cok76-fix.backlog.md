---
id: 87bij-cif36
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/87bij-cif36.jsonl; use `aw show 87bij-cif36`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Agent Proposal from 70ris-cok76

- Run-Id: run-20261222T210056Z-3411878
- Proposing-Item: 70ris-cok76
- Lane-Branch: aw/lane/70ris-cok76
- Blocked-By: V-04 part (1) combined isolated-TMPDIR run failed with 1 failed, 350 passed (FAILED tests/test_oc_runipd.py::TestDeferredReattemptBacklogCloseCoordinatorWorktree::test_case4b_record_only_raced_arm_fails_to_land_close: AssertionError: True is not false) and left pytest-of-<user> in TMPDIR.
- Kind: tool-defect
- Size: material

### Why
Both blockers live outside 70ris-cok76's declared scope_paths (six test modules for per-test teardown): agent_workflows/runner_shared.py::retry_deferred_integrations contains a material production regression introduced by commit 3f0187928 (plan 35qif-yar39), and agent_workflows/suite_cache.py::run_full_suite TMPDIR containment is explicitly scoped to downstream Order 04 plan 86cub-hap72 (E-02).

### Proposed Change
Fix agent_workflows/runner_shared.py::retry_deferred_integrations so process_autoclose does not re-close or overwrite backlog items whose perform_coordinator_backlog_close recorded a raced or refused landing (restoring test_case4b_record_only_raced_arm_fails_to_land_close), and break the circular V-04 / 86cub-hap72 E-02 dependency either by narrowing 70ris-cok76 V-04 part (1) to exclude suite_cache-spawned nested pytest basetemp or by landing 86cub-hap72 E-02 before re-running V-04.

### Affected Paths
- agent_workflows/runner_shared.py
- agent_workflows/suite_cache.py
