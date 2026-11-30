- Id: 0dfbki
- Status: done
- Close-Evidence: .aw/records/plans/executed/20261128-metastore-329-3ekfua-fix-cutover-log-format-defects-in-status-set-artifact-meta-r.ipd.md
- Set: metastore
- Work-Kind: bug
- Priority: high
- Summary: Make check_engine._item_graduated_date and _spec_implementing_date read create-op status dates in cutover patch
- Short-Description: Make check_engine._item_graduated_date and _spec_implementing_date read create-op status dates in cutover patch
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-11-30 done (aw set): Fixed by executed plan 3ekfua (Order 329)
- 2026-11-28 blocked (aw set): Fixed by Order 329 (3ekfua) authored in goesob E-05 (research 6wh98r)
- 2026-11-28 created (aw backlog): Make check_engine._item_graduated_date and _spec_implementing_date read create-op status dates in cutover patch

Observed during IPD goesob unmarked triage in .aw/state/goesob/scratch (tests/test_handoff_ready_gate.py::TestGraduationIncompleteCheckRule and minimal log-format probe via `aw backlog new --status graduated --apply` and `RecordBuilder(repo).backlog(status="graduated")` on a schema-2 repo with `cutover_dates.graduation_ready = "2026-10-06"`):
`agent_workflows/check_engine.py::_item_graduated_date` returns `None` and `check_graduation_incomplete(repo, "backlog")` returns `[]` (0 findings) on a graduated backlog item created directly in `graduated` status with zero handoff carriers.

Cause: `agent_workflows/check_engine.py::_item_graduated_date` and `_spec_implementing_date` examine only `op == "transition"` events (or legacy `line` events) and ignore `op == "create"` events whose `fields.status` is `"graduated"` or `"implementing"`.

Fix: In `.aw/system/cutover/metastore-code.cutover.patch`, also extract the creation day from `op == "create"` events when `ev.get("fields", {}).get("status")` equals `"graduated"` (in `_item_graduated_date`) or `"implementing"` (in `_spec_implementing_date`).
