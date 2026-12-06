---
id: 94cay-zoq41
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/94cay-zoq41.jsonl; use `aw show 94cay-zoq41`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

In the metastore cutover code patch, agent_workflows/status_set.py (_cached_states_by_path, _cached_state_for_path, _state_for_record) and agent_workflows/check_engine.py (_meta_state_for_path, graduation_artifact_index, _close_date_for_item, and sibling readers) call project_context.resolve_project_context(target_repo=str(repo_root)) without falling back to artifact_meta.legacy_context(repo_root) when records_root does not exist and repo_root/.aw/records exists (the fallback already added to check_engine._meta_state_map and ipd_lint._meta_context_and_state_map by 29dus-fuz20). On bare repositories without .aw/config/ (under AW_HOME), they miss companion logs under repo/.aw/records/meta/, fall back to read_text on the two-key YAML mirror, and read None for non-mirror fields (set_id, blocks_release, from_backlog, gate_summary). Observed blocking 5 tests in 47dom-nuv20 batch A (test_artifact_meta_loader_parity.py and test_backlog.py).

## Summary

Post-cutover status_set and check_engine call resolve_project_context without in-tree fallback on bare repos (sibling of 34raq-qis62 and 85yat-puk16)
