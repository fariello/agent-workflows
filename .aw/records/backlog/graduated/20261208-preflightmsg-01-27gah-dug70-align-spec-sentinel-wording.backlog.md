---
id: 27gah-dug70
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/27gah-dug70.jsonl; use `aw show 27gah-dug70`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

In agent_workflows/run_preflight.py::evaluate_repo_preflight, the check.release-sentinel-absent and check.release-sentinel-ambiguous findings for spec plan queues state that dispatching while the 'next' sentinel is broken guarantees a SPEC-PLAN-GATE-CARRY fail-gate. In agent_workflows/production_checks.py::spec_plan_gate_carry, however, check_engine._same_release falls back to string equality ('next' == 'next') when the sentinel does not resolve, so SPEC-PLAN-GATE-CARRY itself does not fail unless aw check release-gates or spec_plan_gate_carry enforces sentinel resolution. Clarify whether spec_plan_gate_carry should validate sentinel resolution or update the run_preflight.py detail wording to cite aw check release-gates instead of SPEC-PLAN-GATE-CARRY.
