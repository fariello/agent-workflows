---
id: 26mug-qic47
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/26mug-qic47.jsonl; use `aw show 26mug-qic47`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Commit 9a8b4776a widened lane_still_adoptable in agent_workflows/runner_shared.py (execute_item_core) from 'disposition == INTEGRATION_BLOCKED_STATUS and bool(item.get("preserved_branch"))' to 'bool(item.get("preserved_branch"))'. When an attempt ends in a terminal unmerged failure (for example disposition 'failed-safely' with retry_budget=0 exhausted and a preserved worktree), execute_item_core now treats the lane as still adoptable and leaves op: turn records on the unmerged lane instead of calling turn_recording.flush_unmerged_lane_turns_to_main (which marks item['lane_adoptable'] = False and flushes turns to main per spec 11dih-koc76 R-02). Reproducer: python3 -m pytest tests/test_runner_turn_events_wiring.py::test_terminal_unmerged_and_displaced_lane_flush_before_allocate_no_deadlock fails with AssertionError: assert None is False on item.get('lane_adoptable'). Acceptance criteria: (1) narrow lane_still_adoptable so terminal unmerged attempts with exhausted budget flush turns to main and set lane_adoptable=False while preserving op: turn on adoptable/fail-merge/fail-gate preserved lanes; (2) pass tests/test_runner_turn_events_wiring.py and all 55 tests fixed in 9a8b4776a with 0 failures.
