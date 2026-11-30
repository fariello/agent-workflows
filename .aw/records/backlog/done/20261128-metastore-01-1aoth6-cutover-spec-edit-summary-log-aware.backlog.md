- Id: 1aoth6
- Status: done
- Close-Evidence: .aw/records/plans/executed/20261128-metastore-329-3ekfua-fix-cutover-log-format-defects-in-status-set-artifact-meta-r.ipd.md
- Set: metastore
- Work-Kind: bug
- Priority: medium
- Summary: Make agent_workflows/runner_shared.py::spec_edit_record and spec_edit_summary read scope_paths from artifact_meta logs in the metastore cutover code patch
- Short-Description: Make agent_workflows/runner_shared.py::spec_edit_record and spec_edit_summary read scope_paths from artifact_meta logs in the metastore cutover code patch
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-11-30 done (aw set): Fixed by executed plan 3ekfua (Order 329)
- 2026-11-28 blocked (aw set): Fixed by Order 329 (3ekfua) authored in goesob E-05 (research 6wh98r)
- 2026-11-28 created (aw backlog): Make agent_workflows/runner_shared.py::spec_edit_record and spec_edit_summary read scope_paths from artifact_meta logs in the metastore cutover code patch

Found during IPD 0lt393 execution (run run-20261128T155419Z-3438406) while auditing callers of declared_spec_paths inside agent_workflows/runner_shared.py in the metastore cutover code patch.

Observed: Both agent_workflows/runner_shared.py::spec_edit_record and agent_workflows/runner_shared.py::spec_edit_summary call declared_spec_paths(plan_path.read_text(encoding="utf-8")) directly without passing artifact_meta.State.

Cause: Under spec 4sd62s Section 4.1, a post-cutover plan file carries only the two-key YAML mirror (id and status) and stores Scope-Paths in its companion .aw/records/meta/<id6>.jsonl event log. Reading only plan_path text makes both functions return an empty declared spec list on post-cutover plans, omitting declared specs from post-run spec-edit reconciliation records and summaries.

Fix: Update spec_edit_record (accepting optional repo or state) and spec_edit_summary in .aw/system/cutover/metastore-code.cutover.patch to load artifact_meta.State via _read_state_for_path inside artifact_meta.scan_once() and artifact_meta.ephemeral_if_uninitialized() and pass state=st to declared_spec_paths, preserving legacy text fallback and fail-soft skipping on missing or unreadable plan files. Add behavioral tests covering log-backed post-run spec-edit summaries.
