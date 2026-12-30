---
id: 77yuk-hum46
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/77yuk-hum46.jsonl; use `aw show 77yuk-hum46`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Agent Proposal from 57vex-wix23

- Run-Id: run-20261230T104538Z-2255784
- Proposing-Item: 57vex-wix23
- Lane-Branch: aw/lane/57vex-wix23_attempt2
- Blocked-By: FAILED tests/test_runner_turn_events_wiring.py::test_terminal_unmerged_and_displaced_lane_flush_before_allocate_no_deadlock - AssertionError: assert None is False (on item.get('lane_adoptable'))
- Kind: tool-defect
- Size: material

### Why
The failure is a pre-existing regression on main (3d7a686ba) introduced by commit 9a8b4776a in agent_workflows/runner_shared.py::execute_item_core (line 72652), which implements spec 11dih-koc76 turn-routing semantics and lies outside IPD 57vex-wix23's declared Scope-Paths (tests/slow_allowlist.txt only). Editing core runner turn-routing logic is a material out-of-scope change.

### Proposed Change
Fix bug backlog item 26mug-qic47 on main by narrowing lane_still_adoptable in agent_workflows/runner_shared.py::execute_item_core so terminal unmerged attempts with exhausted retry budgets (such as disposition 'failed-safely') call turn_recording.flush_unmerged_lane_turns_to_main and set item['lane_adoptable'] = False while keeping op: turn records on adoptable/fail-merge/fail-gate preserved lanes, then verify tests/test_runner_turn_events_wiring.py and all 55 tests fixed in 9a8b4776a pass before resuming 57vex-wix23.

### Affected Paths
- agent_workflows/runner_shared.py
