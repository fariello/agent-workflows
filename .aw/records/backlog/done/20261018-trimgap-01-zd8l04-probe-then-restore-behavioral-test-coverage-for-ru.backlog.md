---
id: zd8l04
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/zd8l04.jsonl; use `aw show zd8l04`; agents read .aw/AGENT_QUICKSTART.md -->
Carries 8 candidate production keys for agent_workflows/run_analytics_telemetry.py with remedy shape 'probe then restore'.

Details in Set findings doc wo21z5 ## Probe queue, ## Budget probe results, and ## Filing plan.

Keys covered:
- ResourceSampler.__init__ (verdict: budget-exhausted, operator: raise, control: tests/test_run_analytics_telemetry.py)
- ResourceSampler.start (verdict: budget-exhausted, operator: raise, control: tests/test_run_analytics_telemetry.py)
- ResourceSampler.stop (verdict: budget-exhausted, operator: raise, control: tests/test_run_analytics_telemetry.py)
- SystemResourceProbeAdapter.accelerators (verdict: budget-exhausted, operator: return-none, control: tests/test_run_analytics_telemetry.py)
- SystemResourceProbeAdapter.disk (verdict: budget-exhausted, operator: return-none, control: tests/test_run_analytics_telemetry.py)
- TelemetryCollector.__init__ (verdict: budget-exhausted, operator: raise, control: tests/test_run_analytics_telemetry.py)
- TelemetryCollector._emit (verdict: budget-exhausted, operator: return-none, control: tests/test_run_analytics_telemetry.py)
- TelemetryCollector._observe_accelerators (verdict: budget-exhausted, operator: return-none, control: tests/test_run_analytics_telemetry.py)

Deleted test files to mine: the queue's control files (tests/test_run_analytics_telemetry.py) plus hpjj44 ## Derived properties; source 19313eed^.
Remedy: probe then restore.
Carried from lrnh5f via plan b83dpg.

## Summary

Probe then restore behavioral test coverage for run_analytics_telemetry
