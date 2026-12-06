---
id: 77was-kot18
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/77was-kot18.jsonl; use `aw show 77was-kot18`; agents read .aw/AGENT_QUICKSTART.md -->
Carries 12 candidate production keys for agent_workflows/engine.py (264 exclusive lines): create_dependency_gate_hook, is_stale_shim_customized, _wire_optin_precommit_hook, _merge_tree, create_precommit_scope_gate_hook, ... (12 keys).

Details in Set findings doc 73zom-mat56 ## Rollup mutation results and ## Rollup mutation totals.
Reach class and verdict: all 12 keys are unreached at baseline HEAD (reach class unreached, final verdict unguarded-unreached).
Deleted test files to mine: test_command_shims.py, test_comms.py, test_compat_migration_rollback.py, test_exec_set_workflow.py, test_host_adapters_skills.py at 19313eed^ (see 66sat-soq82 ## Derived properties).
Remedy: restore behavioral test coverage for engine.

## Summary

Restore behavioral test coverage for engine
