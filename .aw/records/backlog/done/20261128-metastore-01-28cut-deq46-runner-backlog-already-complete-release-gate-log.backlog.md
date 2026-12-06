---
id: 28cut-deq46
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/28cut-deq46.jsonl; use `aw show 28cut-deq46`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Found during IPD 48coz-jup57 execution (run run-20261129T001843Z-282884) while converting tests/test_backlog_already_complete.py against the metastore cutover code patch (.aw/system/cutover/metastore-code.cutover.patch).

Observed: On a schema-2 log-format backlog item carrying blocks_release='rel001' in .aw/records/meta/<id6>.jsonl and an executed IPD carrier carrying blocks_release=None, agent_workflows/runner_shared.py::_close_already_complete_backlog_item silently closes the backlog item to done (status 'executed') instead of refusing with status 'fail-gate' and needs_input=True. This fails tests/test_backlog_already_complete.py::TestBacklogAlreadyCompleteIntegrationE05::test_case_g_gated_item_no_gate_on_carrier and bypasses the release-gate close safety invariant.

Cause: agent_workflows/runner_shared.py::_close_already_complete_backlog_item calls check_engine._read_blocks_release(item_text) and check_engine._read_blocks_release(carrier_path.read_text(encoding='utf-8')). check_engine._read_blocks_release only parses legacy '- Blocks-Release:' markdown bullets and returns None on post-cutover log-format records where blocks_release lives in meta/<id6>.jsonl. Because item_gate evaluates to None, the gate comparison is skipped and the ungated carrier path is passed as close evidence.

Fix: Read blocks_release for both the backlog item and the carrier from artifact_meta.State (falling back to check_engine._read_blocks_release only if no metadata log exists) in agent_workflows/runner_shared.py::_close_already_complete_backlog_item inside .aw/system/cutover/metastore-code.cutover.patch, and verify tests/test_backlog_already_complete.py::TestBacklogAlreadyCompleteIntegrationE05::test_case_g_gated_item_no_gate_on_carrier passes alongside test_case_f_gated_item_matching_gate.

## Summary

Read blocks_release from artifact_meta.State in runner_shared.py::_close_already_complete_backlog_item
