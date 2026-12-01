- Id: xozued
- Status: done
- Close-Evidence: .aw/records/plans/executed/20261128-metastore-325-0lt393-fix-cutover-code-patch-defects-in-artifact-meta-runner-share.ipd.md
- Set: metastore
- Work-Kind: bug
- Priority: high
- Summary: Make agent_workflows/runner_shared.py::spec_impacts_for_queue read scope_paths from artifact_meta logs in the metastore cutover code patch
- Short-Description: Make agent_workflows/runner_shared.py::spec_impacts_for_queue read scope_paths from artifact_meta logs in the metastore cutover code patch
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-12-01 done (aw set): Resolved and verified by executed plan 0lt393 (Order 325)
- 2026-11-28 blocked (aw set): Covered by Order 325 child plan 0lt393 (single-valued From-Backlog carries ysg51c).
- 2026-11-28 created (aw backlog): Make agent_workflows/runner_shared.py::spec_impacts_for_queue read scope_paths from artifact_meta logs in the metastore cutover code patch


Found during IPD `x1mmdp` execution (run `run-20261128T034644Z-479405`) in a scratch worktree holding HEAD `99d5be197` with both cutover patches applied.

Observed: `tests/test_runner_shared_restored_behavior.py::TestSpecImpactsForQueue::test_impacts_are_collected_across_the_queue_and_bad_items_are_skipped` fails because `agent_workflows/runner_shared.py::spec_impacts_for_queue` returns `[]` even for log-backed plans whose companion `.aw/records/meta/<id6>.jsonl` log declares a `.spec.md` entry in `scope_paths`.

Cause: `spec_impacts_for_queue` reads only the `.ipd.md` file text and passes it to `declared_spec_paths(text)` without loading `artifact_meta.State` from the companion event log. Under spec `4sd62s` Section 4.1, `.ipd.md` carries only the two-key YAML mirror (`id`, `status`) and omits `Scope-Paths`, so `declared_spec_paths(text)` never sees any spec paths on post-cutover plans.

Fix: Load the plan's `artifact_meta.State` (by `id6` or path via `artifact_meta.read` / `legacy_context(repo)`) inside `agent_workflows/runner_shared.py::spec_impacts_for_queue` and pass it to `declared_spec_paths` (or read `state.fields["scope_paths"]`) in `.aw/system/cutover/metastore-code.cutover.patch`, preserving fail-soft skipping on missing or unreadable plans. Verify `tests/test_runner_shared_restored_behavior.py` passes on the switched tree.
