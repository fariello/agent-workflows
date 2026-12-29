---
id: 43qug-wox10
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/43qug-wox10.jsonl; use `aw show 43qug-wox10`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Split from oversized plan 34piy-cog36 (37 affected files vs 8-file bound) per maintainer resolution of OQ-01 on 2026-12-29.
Carries 34yef-mak44 R-01, R-09, and R-10 enforcement and test-fixture migration (blocks release 2.0.0; prerequisite: executed:40tan-yut50):

- Order 01 (8 files, depends on executed:40tan-yut50): Enforce 34yef-mak44 R-10 writer refusal of new op: set/unset of scope_result, out_of_scope_paths, and widened_paths in agent_workflows/artifact_meta.py::validate_new_events (preserving historical replay()), harden agent_workflows/hooks/executed_transition_gate.py::_log_executed_append_verdict per 34yef-mak44 R-09, migrate tests/test_writers_scope_fields.py, tests/test_cutover_log_gates.py, tests/test_companion_doctor_and_carriers.py, tests/test_readers_read_at_gates.py, and tests/test_writers_create_summary.py, and add R-09 terminal-log tests in tests/test_meta_log_append_gate.py.
- Order 02 (6 files, parallel with 01, 03-06): Migrate writer-append bare transition -> executed fixtures in tests/test_agy_runipd_cli.py, tests/test_backlog_already_complete.py, tests/test_companion_ipd_lifecycle.py, tests/test_companion_runner_integration.py, tests/test_federation_e2e.py, and tests/test_federation_orchestrator.py.
- Order 03 (6 files, parallel with 01-02, 04-06): Migrate writer-append bare transition -> executed fixtures in tests/test_federation_runners.py, tests/test_gradcover_end_to_end.py, tests/test_ipd_log_format.py, tests/test_lane_rule_break_detection.py, tests/test_multi_from_backlog_cli_and_runner.py, and tests/test_oc_runipd.py.
- Order 04 (6 files, parallel with 01-03, 05-06): Migrate writer-append bare transition -> executed fixtures in tests/test_post_split_orchestrator_readiness.py, tests/test_runfresh_end_to_end.py, tests/test_runner_runnable_frontier.py, tests/test_runner_verified_split.py, tests/test_show_history.py, and tests/test_writers_obligations.py.
- Order 05 (6 files, parallel with 01-04, 06): Migrate raw-JSONL bare non-orchestrator transition -> executed replay fixtures in tests/test_artifact_meta_cache.py, tests/test_artifact_meta_read.py, tests/test_artifact_meta_replay.py, tests/test_federation_core.py, tests/test_history_order.py, and tests/test_ipd_lint.py.
- Order 06 (5 files, parallel with 01-05): Migrate raw-JSONL bare non-orchestrator transition -> executed replay fixtures in tests/test_log_rename_events.py, tests/test_meta_repair_cli.py, tests/test_readers_ipd_lint.py, tests/test_review_split.py, and tests/test_show_history_renamed_citations.py.
- Order 07 (3 files, depends on Orders 01-06): Enable strict 34yef-mak44 R-01 / AC-01 writer and replay refusal of new bare non-orchestrator transition -> executed appends without op: finalize (preserving R-10 historical logs and orchestrator rollup retirements) in agent_workflows/artifact_meta.py, with refusal tests in tests/test_writers_scope_fields.py and tests/test_artifact_meta_finalize.py.
