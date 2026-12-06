---
id: 20nec-quw73
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/20nec-quw73.jsonl; use `aw show 20nec-quw73`; agents read .aw/AGENT_QUICKSTART.md -->
Carries 10 candidate production keys for agent_workflows/check_engine.py with remedy shape 'probe then restore'.

Details in Set findings doc 30kar-dus97 ## Probe queue, ## Budget probe results, and ## Filing plan.

Keys covered:
- check_ipd_draft_ready (verdict: budget-exhausted, operator: return-none, control: tests/test_doctor_and_marker.py)
- check_plan_priority_required (verdict: budget-exhausted, operator: return-none, control: tests/test_work_commit.py)
- check_review_decision_unescalated (verdict: budget-exhausted, operator: return-none, control: tests/test_doctor_and_marker.py)
- check_review_finding_unescalated (verdict: budget-exhausted, operator: return-none, control: tests/test_doctor_and_marker.py)
- check_spec_criteria_uncovered (verdict: budget-exhausted, operator: return-none, control: tests/test_doctor_and_marker.py)
- _plan_disposition (verdict: budget-exhausted, operator: return-none, control: tests/test_check_engine_receipt_liveness.py)
- check_names (verdict: budget-exhausted, operator: return-none, control: tests/test_prompt_id6_filenames.py)
- check_release_gate_consistency (verdict: budget-exhausted, operator: return-none, control: tests/test_bug_gate_default.py)
- evaluate_review_finding_escalation (verdict: budget-exhausted, operator: return-none, control: tests/test_doctor_and_marker.py)
- _iter_type_files (verdict: budget-exhausted, operator: raise, control: tests/test_doctor_and_marker.py)

Deleted test files to mine: the queue's control files (tests/test_bug_gate_default.py, tests/test_check_engine_receipt_liveness.py, tests/test_doctor_and_marker.py, tests/test_prompt_id6_filenames.py, tests/test_work_commit.py) plus 66sat-soq82 ## Derived properties; source 19313eed^.
Remedy: probe then restore.
Carried from 38fow-qok99 via plan 78jog-hoz87.

## Summary

Probe then restore behavioral test coverage for check_engine
