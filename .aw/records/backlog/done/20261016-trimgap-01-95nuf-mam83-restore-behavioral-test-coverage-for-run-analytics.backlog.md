---
id: 95nuf-mam83
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/95nuf-mam83.jsonl; use `aw show 95nuf-mam83`; agents read .aw/AGENT_QUICKSTART.md -->
Carries 14 candidate production keys for agent_workflows/run_analytics_submit.py (311 exclusive lines): open_url, _redact_url, _refusal_result, url_policy_refusal, attestation_refusal, ... (14 keys).

Details in Set findings doc 73zom-mat56 ## Rollup mutation results and ## Rollup mutation totals.
Reach class and verdict: all 14 keys are unreached at baseline HEAD (reach class unreached, final verdict unguarded-unreached).
Deleted test files to mine: test_run_analytics_privacy_boundary.py, test_run_analytics_submit.py, test_run_analytics_wizard.py at 19313eed^ (see 66sat-soq82 ## Derived properties).
Remedy: restore behavioral test coverage for run_analytics_submit.

## Summary

Restore behavioral test coverage for run_analytics_submit
