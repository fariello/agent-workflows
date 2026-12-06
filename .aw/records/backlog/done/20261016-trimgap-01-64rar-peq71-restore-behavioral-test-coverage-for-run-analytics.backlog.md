---
id: 64rar-peq71
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/64rar-peq71.jsonl; use `aw show 64rar-peq71`; agents read .aw/AGENT_QUICKSTART.md -->
Carries 10 candidate production keys for agent_workflows/run_analytics_export.py (291 exclusive lines): build_manifest, _bundle_readme, _sha256_file, archive_member_refusal, select_raw_files, ... (10 keys).

Details in Set findings doc 73zom-mat56 ## Rollup mutation results and ## Rollup mutation totals.
Reach class and verdict: all 10 keys are unreached at baseline HEAD (reach class unreached, final verdict unguarded-unreached).
Deleted test files to mine: test_run_analytics_privacy_boundary.py, test_run_analytics_submit.py, test_run_analytics_wizard.py at 19313eed^ (see 66sat-soq82 ## Derived properties).
Remedy: restore behavioral test coverage for run_analytics_export.

## Summary

Restore behavioral test coverage for run_analytics_export
