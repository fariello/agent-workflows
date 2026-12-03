---
id: 2mcirl
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/2mcirl.jsonl; use `aw show 2mcirl`; agents read .aw/AGENT_QUICKSTART.md -->
Carries 36 candidate production keys for agent_workflows/compat_migration.py (446 exclusive lines): CompatRollback.scan_future_data, CompatRollback.rollback, CompatRollback.assess, check_contract, CompatMigrator.register_human_file, ... (36 keys).

Details in Set findings doc b1mx2w ## Rollup mutation results and ## Rollup mutation totals.
Reach class and verdict: all 36 keys are unreached at baseline HEAD (reach class unreached, final verdict unguarded-unreached).
Deleted test files to mine: test_compat_migration_rollback.py, test_lifecycle_fixtures.py at 19313eed^ (see hpjj44 ## Derived properties).
Remedy: restore behavioral test coverage for compat_migration.

## Summary

Restore behavioral test coverage for compat_migration
