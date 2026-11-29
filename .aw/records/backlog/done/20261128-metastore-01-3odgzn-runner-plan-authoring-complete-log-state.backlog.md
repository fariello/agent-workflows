- Id: 3odgzn
- Status: done
- Close-Evidence: .aw/records/plans/executed/20261128-metastore-331-ucz8ng-convert-unmarked-test-batch-u01-16-modules-action-table-runn.ipd.md
- Set: metastore
- Work-Kind: bug
- Priority: high
- Summary: Pass artifact_meta.State in runner_shared.py::plan_authoring_complete and _consuming_actions_for
- Short-Description: Pass artifact_meta.State in runner_shared.py::plan_authoring_complete and _consuming_actions_for
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-11-29 done (aw set): Fixed plan_authoring_complete and _consuming_actions_for in runner_shared.py inside metastore-code.cutover.patch (commit 76455b791; finalized ucz8ng fe2d3fbfe1cf; all 4 test_action_table_runner_parity tests pass).
- 2026-11-29 created (aw backlog): Pass artifact_meta.State in runner_shared.py::plan_authoring_complete and _consuming_actions_for

Found during IPD ucz8ng execution (run run-20261129T001843Z-282884) while running tests/test_action_table_runner_parity.py against the metastore cutover code patch (.aw/system/cutover/metastore-code.cutover.patch).

Observed: On a schema-2 log-format draft plan created via RecordBuilder(repo).plan(...) with work_kind='unresolved' stored in .aw/records/meta/<id6>.jsonl, agent_workflows/ipd_authoring.py::authoring_placeholders_resolved(text, state=st) returns False (matching check.ipd-draft-ready-to-review in agent_workflows/check_engine.py), whereas agent_workflows/runner_shared.py::plan_authoring_complete returns True. As a result, incomplete drafts derive action 'review' instead of 'skip' and enter review sweeps, failing four tests in tests/test_action_table_runner_parity.py (test_four_draft_cases_agreement, test_parity_matrix_across_all_statuses_and_kinds, test_consumer_retry_incomplete_requeue_exclusion, and test_consumer_action_legality_on_incomplete_draft). Similarly, agent_workflows/runner_shared.py::_consuming_actions_for reads only markdown bullets via ipd_lint.parse(text).meta_fields and calls authoring_placeholders_resolved(text) without state, returning an empty mapping for log-format plans.

Cause: agent_workflows/runner_shared.py::plan_authoring_complete calls ipd_authoring.authoring_placeholders_resolved(path.read_text(encoding='utf-8')) without loading and passing the record's artifact_meta.State. Because post-cutover log-format plans store work_kind, priority, scope_paths, and item_dependencies in meta/<id6>.jsonl rather than markdown bullets, unresolved metadata placeholders are invisible to plan_authoring_complete.

Fix: Load the plan's artifact_meta.State in agent_workflows/runner_shared.py::plan_authoring_complete and pass state=st to ipd_authoring.authoring_placeholders_resolved(text, state=st) inside .aw/system/cutover/metastore-code.cutover.patch; update agent_workflows/runner_shared.py::_consuming_actions_for to read log-format plan kind/status/state as well; and verify all four failing tests in tests/test_action_table_runner_parity.py pass on log-format fixtures.
