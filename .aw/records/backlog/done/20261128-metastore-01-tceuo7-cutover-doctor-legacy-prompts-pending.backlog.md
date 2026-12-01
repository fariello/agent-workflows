- Id: tceuo7
- Status: done
- Close-Evidence: .aw/records/plans/executed/20261128-metastore-325-0lt393-fix-cutover-code-patch-defects-in-artifact-meta-runner-share.ipd.md
- Set: metastore
- Work-Kind: bug
- Priority: high
- Summary: Map .aw/records/prompts/pending/ in doctor._map_aw_to_legacy or make prompts-README.md layout-neutral for legacy installs
- Short-Description: Map .aw/records/prompts/pending/ in doctor._map_aw_to_legacy or make prompts-README.md layout-neutral for legacy installs
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-12-01 done (aw set): Resolved and verified by executed plan 0lt393 (Order 325)
- 2026-11-28 blocked (aw set): Covered by Order 325 child plan 0lt393 (single-valued From-Backlog carries ysg51c).
- 2026-11-28 created (aw backlog): Map .aw/records/prompts/pending/ in doctor._map_aw_to_legacy or make prompts-README.md layout-neutral for legacy installs


Found during IPD `x1mmdp` execution (run `run-20261128T034644Z-479405`) in a scratch worktree holding HEAD `99d5be197` with both cutover patches applied.

Observed: `tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests::test_fresh_install_doctor_zero_dangling_doc_references` fails on `--keep-legacy` installs with one finding: `{'location': '.agents/prompts/README.md', 'rule': 'doctor.dangling-doc-reference', 'detail': '.aw/records/prompts/pending/'}`.

Cause: `.aw/system/cutover/metastore-docs.cutover.patch` updates `.aw/system/workflows/templates/prompts-README.md` to backtick `.aw/records/prompts/pending/`. When `agent_workflows/engine.py` installs that template into a legacy-layout repository as `.agents/prompts/README.md`, `agent_workflows/doctor.py::_map_aw_to_legacy` maps `.aw/records/prompts/` and `.aw/records/prompts/untracked/` to `.agents/prompts/...`, but omits `.aw/records/prompts/pending/`.

Fix: Add `".aw/records/prompts/pending/": ".agents/prompts/pending/"` to `agent_workflows/doctor.py::_map_aw_to_legacy` (in the cutover code patch) or make the `prompts-README.md` reference layout-neutral in `.aw/system/cutover/metastore-docs.cutover.patch`. Verify `tests/test_agents_block_target_neutral.py` passes on the switched tree.
