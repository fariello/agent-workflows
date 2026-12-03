---
id: x62jok
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/x62jok.jsonl; use `aw show x62jok`; agents read .aw/AGENT_QUICKSTART.md -->
Carries 40 candidate production keys for agent_workflows/migration_complex.py (265 exclusive lines): SetupRepoStateMachine.apply_change, IssueLedger.disposition_all, ReleaseReviewCoordinator.__post_init__, VerifyExecutionCoordinator.verify, ReleaseReviewCoordinator.authorize_release, ... (40 keys).

Details in Set findings doc b1mx2w ## Rollup mutation results and ## Rollup mutation totals.
Reach class and verdict: all 40 keys are unreached at baseline HEAD (reach class unreached, final verdict unguarded-unreached).
Deleted test files to mine: test_migration_complex.py at 19313eed^ (see hpjj44 ## Derived properties).
Remedy: restore behavioral test coverage for migration_complex.

## Summary

Restore behavioral test coverage for migration_complex
