---
id: aaud70
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/aaud70.jsonl; use `aw show aaud70`; agents read .aw/AGENT_QUICKSTART.md -->
Carries 5 candidate production keys for agent_workflows/run_analytics_spa.py with remedy shape 'investigate probe'.

Details in Set findings doc wo21z5 ## Probe queue, ## Budget probe results, and ## Filing plan.

Keys covered:
- _render_findings (verdict: unprovable, operator: return-none, control: tests/test_run_analytics_e2e.py)
- _render_pricing (verdict: unprovable, operator: return-none, control: tests/test_run_analytics_e2e.py)
- _render_refusals (verdict: unprovable, operator: return-none, control: tests/test_run_analytics_packaging.py)
- refusal_from_result (verdict: unprovable, operator: return-none, control: tests/test_run_analytics_e2e.py)
- scan_for_network_references (verdict: unprovable, operator: return-none, control: tests/test_run_analytics_e2e.py)

Deleted test files to mine: the queue's control files (tests/test_run_analytics_e2e.py, tests/test_run_analytics_packaging.py) plus hpjj44 ## Derived properties; source 19313eed^.
Remedy: investigate probe.
Carried from lrnh5f via plan b83dpg.

## Summary

Investigate probe applicability for run_analytics_spa
