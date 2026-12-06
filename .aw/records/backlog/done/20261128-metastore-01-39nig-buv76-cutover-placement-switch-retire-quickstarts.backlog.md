---
id: 39nig-buv76
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/39nig-buv76.jsonl; use `aw show 39nig-buv76`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Found during IPD `70pav-qiq66` execution (run `run-20261128T034644Z-479405`) in a scratch worktree holding HEAD `99d5be197` with both cutover patches applied.

Observed: Three slow-tier placement-switch tests fail on the switched tree:
- `tests/test_placement_switch_execute.py::TestPlacementSwitchExecute::test_01_to_home_happy_path_from_private_target` (asserts tracked `.aw` files are empty, got `.aw/AGENT_QUICKSTART.md\n.aw/QUICKSTART.md`)
- `tests/test_placement_switch_retire.py::TestPlacementSwitchRetire::test_04b_target_side_tracked_paths_clean_and_inbox_user_file_preserved` (asserts only `.aw/records/**` remains tracked under `.aw`, got `.aw/AGENT_QUICKSTART.md` and `.aw/QUICKSTART.md` as well)
- `tests/test_placement_switch_cli.py::TestPlacementSwitchCLI::test_case_3_relocate_execute_to_home` (same `.aw/AGENT_QUICKSTART.md\n.aw/QUICKSTART.md` leftover)

Cause: `.aw/system/cutover/metastore-docs.cutover.patch` adds `.aw/AGENT_QUICKSTART.md` and `.aw/QUICKSTART.md` to `agent_workflows/engine.py::ensure_quickstarts` and to the deep-cleanup list, so installs create those two tracked files under `.aw/`. However, `agent_workflows/placement_switch.py::retire_footprint` (for `side="target"`) template-checks and removes `.aw/inbox/README.md` and `.aw/workflow-artifacts/README.md`, and does not retire `.aw/AGENT_QUICKSTART.md` or `.aw/QUICKSTART.md`.

Fix: Extend `agent_workflows/placement_switch.py::retire_footprint` (`side="target"`) to template-check and remove unedited `.aw/AGENT_QUICKSTART.md` and `.aw/QUICKSTART.md` (preserving user-edited copies, matching `.aw/inbox/README.md`), and verify all three placement-switch test modules pass on the switched tree.

## Summary

Retire unedited .aw/AGENT_QUICKSTART.md and .aw/QUICKSTART.md in placement_switch.retire_footprint when relocating target footprint to home
