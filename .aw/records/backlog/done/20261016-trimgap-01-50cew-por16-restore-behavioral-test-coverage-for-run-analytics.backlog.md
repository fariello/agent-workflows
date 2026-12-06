---
id: 50cew-por16
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/50cew-por16.jsonl; use `aw show 50cew-por16`; agents read .aw/AGENT_QUICKSTART.md -->
Carries 24 candidate production keys for agent_workflows/run_analytics_telemetry.py (151 exclusive lines): _parse_accelerator_csv, SystemResourceProbeAdapter._run_bounded, build_event, ResourceSampler.tick, _validate_accelerators, ... (24 keys).

Details in Set findings doc 73zom-mat56 ## Rollup mutation results and ## Rollup mutation totals.
Reach class and verdict: all 24 keys are unreached at baseline HEAD (reach class unreached, final verdict unguarded-unreached).
Deleted test files to mine: test_run_analytics_packaging.py, test_run_analytics_telemetry.py at 19313eed^ (see 66sat-soq82 ## Derived properties).
Remedy: restore behavioral test coverage for run_analytics_telemetry.

## Summary

Restore behavioral test coverage for run_analytics_telemetry
