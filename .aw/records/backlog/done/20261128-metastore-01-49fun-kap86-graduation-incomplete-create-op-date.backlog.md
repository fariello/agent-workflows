---
id: 49fun-kap86
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/49fun-kap86.jsonl; use `aw show 49fun-kap86`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during IPD 99yem-pej42 unmarked triage in .aw/state/99yem-pej42/scratch (tests/test_handoff_ready_gate.py::TestGraduationIncompleteCheckRule and minimal log-format probe via `aw backlog new --status graduated --apply` and `RecordBuilder(repo).backlog(status="graduated")` on a schema-2 repo with `cutover_dates.graduation_ready = "2026-10-06"`):
`agent_workflows/check_engine.py::_item_graduated_date` returns `None` and `check_graduation_incomplete(repo, "backlog")` returns `[]` (0 findings) on a graduated backlog item created directly in `graduated` status with zero handoff carriers.

Cause: `agent_workflows/check_engine.py::_item_graduated_date` and `_spec_implementing_date` examine only `op == "transition"` events (or legacy `line` events) and ignore `op == "create"` events whose `fields.status` is `"graduated"` or `"implementing"`.

Fix: In `.aw/system/cutover/metastore-code.cutover.patch`, also extract the creation day from `op == "create"` events when `ev.get("fields", {}).get("status")` equals `"graduated"` (in `_item_graduated_date`) or `"implementing"` (in `_spec_implementing_date`).

## Summary

Make check_engine._item_graduated_date and _spec_implementing_date read create-op status dates in cutover patch
