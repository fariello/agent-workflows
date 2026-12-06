---
id: 22vez-qip78
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/22vez-qip78.jsonl; use `aw show 22vez-qip78`; agents read .aw/AGENT_QUICKSTART.md -->
Carries 3 candidate production keys for agent_workflows/run_analytics_findings.py with remedy shape 'restore behavioral coverage'.

Details in Set findings doc 30kar-dus97 ## Probe queue, ## Budget probe results, and ## Filing plan.

Keys covered:
- assert_no_causal_language (verdict: unguarded, operator: raise, control: tests/test_run_analytics_findings.py)
- build_finding (verdict: unguarded, operator: return-none, control: tests/test_run_analytics_findings.py)
- findings_from_results (verdict: unguarded, operator: return-none, control: tests/test_run_analytics_findings.py)

Deleted test files to mine: the queue's control files (tests/test_run_analytics_findings.py) plus 66sat-soq82 ## Derived properties; source 19313eed^.
Remedy: restore behavioral coverage.
Carried from 38fow-qok99 via plan 78jog-hoz87.

## Summary

Restore behavioral test coverage for run_analytics_findings
