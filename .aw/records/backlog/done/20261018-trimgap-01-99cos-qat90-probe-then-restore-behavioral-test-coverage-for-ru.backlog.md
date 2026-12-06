---
id: 99cos-qat90
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/99cos-qat90.jsonl; use `aw show 99cos-qat90`; agents read .aw/AGENT_QUICKSTART.md -->
Carries 8 candidate production keys for agent_workflows/run_analytics_telemetry.py with remedy shape 'probe then restore'.

Details in Set findings doc 30kar-dus97 ## Probe queue, ## Budget probe results, and ## Filing plan.

Keys covered:
- ResourceSampler.__init__ (verdict: budget-exhausted, operator: raise, control: tests/test_run_analytics_telemetry.py)
- ResourceSampler.start (verdict: budget-exhausted, operator: raise, control: tests/test_run_analytics_telemetry.py)
- ResourceSampler.stop (verdict: budget-exhausted, operator: raise, control: tests/test_run_analytics_telemetry.py)
- SystemResourceProbeAdapter.accelerators (verdict: budget-exhausted, operator: return-none, control: tests/test_run_analytics_telemetry.py)
- SystemResourceProbeAdapter.disk (verdict: budget-exhausted, operator: return-none, control: tests/test_run_analytics_telemetry.py)
- TelemetryCollector.__init__ (verdict: budget-exhausted, operator: raise, control: tests/test_run_analytics_telemetry.py)
- TelemetryCollector._emit (verdict: budget-exhausted, operator: return-none, control: tests/test_run_analytics_telemetry.py)
- TelemetryCollector._observe_accelerators (verdict: budget-exhausted, operator: return-none, control: tests/test_run_analytics_telemetry.py)

Deleted test files to mine: the queue's control files (tests/test_run_analytics_telemetry.py) plus 66sat-soq82 ## Derived properties; source 19313eed^.
Remedy: probe then restore.
Carried from 38fow-qok99 via plan 78jog-hoz87.

## Summary

Probe then restore behavioral test coverage for run_analytics_telemetry
