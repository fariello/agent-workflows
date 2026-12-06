---
id: 30wez-bux55
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/30wez-bux55.jsonl; use `aw show 30wez-bux55`; agents read .aw/AGENT_QUICKSTART.md -->
Carries 9 candidate production keys for agent_workflows/clean_delta.py (160 exclusive lines): convert_legacy_adapters, uninstall_adapters, detect_adapter_drift, repair_adapters, verify_adapter_purity, ... (9 keys).

Details in Set findings doc 73zom-mat56 ## Rollup mutation results and ## Rollup mutation totals.
Reach class and verdict: all 9 keys are unreached at baseline HEAD (reach class unreached, final verdict unguarded-unreached).
Deleted test files to mine: test_clean_delta.py at 19313eed^ (see 66sat-soq82 ## Derived properties).
Remedy: restore behavioral test coverage for clean_delta.

## Summary

Restore behavioral test coverage for clean_delta
