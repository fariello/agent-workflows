---
id: 6zbk36
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/6zbk36.jsonl; use `aw show 6zbk36`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during aw suite --thorough (epsj2v validation): tests/test_rereview_reviewed_plan.py::TestRereviewExecutionTurn::test_execute_item_core_full_auto_skips_auto_approve and test_execute_item_core_rereview_demotes_and_turn_sees_to_review fail with AssertionError: 'fail-gate' != 'reviewed'.

## Summary

oc_runipd.execute_item re-review tests end in fail-gate instead of reviewed
