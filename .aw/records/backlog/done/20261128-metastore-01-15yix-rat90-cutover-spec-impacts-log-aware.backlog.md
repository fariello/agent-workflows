---
id: 15yix-rat90
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/15yix-rat90.jsonl; use `aw show 15yix-rat90`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Found during IPD `70pav-qiq66` execution (run `run-20261128T034644Z-479405`) in a scratch worktree holding HEAD `99d5be197` with both cutover patches applied.

Observed: `tests/test_runner_shared_restored_behavior.py::TestSpecImpactsForQueue::test_impacts_are_collected_across_the_queue_and_bad_items_are_skipped` fails because `agent_workflows/runner_shared.py::spec_impacts_for_queue` returns `[]` even for log-backed plans whose companion `.aw/records/meta/<id6>.jsonl` log declares a `.spec.md` entry in `scope_paths`.

Cause: `spec_impacts_for_queue` reads only the `.ipd.md` file text and passes it to `declared_spec_paths(text)` without loading `artifact_meta.State` from the companion event log. Under spec `45xew-rij49` Section 4.1, `.ipd.md` carries only the two-key YAML mirror (`id`, `status`) and omits `Scope-Paths`, so `declared_spec_paths(text)` never sees any spec paths on post-cutover plans.

Fix: Load the plan's `artifact_meta.State` (by `id6` or path via `artifact_meta.read` / `legacy_context(repo)`) inside `agent_workflows/runner_shared.py::spec_impacts_for_queue` and pass it to `declared_spec_paths` (or read `state.fields["scope_paths"]`) in `.aw/system/cutover/metastore-code.cutover.patch`, preserving fail-soft skipping on missing or unreadable plans. Verify `tests/test_runner_shared_restored_behavior.py` passes on the switched tree.

## Summary

Make agent_workflows/runner_shared.py::spec_impacts_for_queue read scope_paths from artifact_meta logs in the metastore cutover code patch
