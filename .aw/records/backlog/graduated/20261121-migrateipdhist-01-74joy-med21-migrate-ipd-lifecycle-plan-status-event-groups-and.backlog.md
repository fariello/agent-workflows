---
id: 74joy-med21
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/74joy-med21.jsonl; use `aw show 74joy-med21`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

During the residual audit in plan 24rin-mum75 (E-05), two gaps in Order 11 cleanup appeared. First, agent_workflows/ipd_lifecycle.py::_plan_status_event_groups (called by agent_workflows/check_engine.py::check_lifecycle_transitions and check_lifecycle_transition_coverage) directly parses the inline '## Workflow history' heading and imports attention_contract.HISTORY_RECORD_RE, and no plan in Set metastore moves those working-tree lifecycle-transition checks onto artifact_meta.history before 99vep-riv91 E-14 audits 'Workflow history' across agent_workflows/. Second, Order 11 plan 52xoq-bah65 (Order 248, E-02) deletes attention_contract.HISTORY_RECORD_RE, while five active callers outside 52xoq-bah65 Scope-Paths still import or reference it: agent_workflows/ipd_lifecycle.py, agent_workflows/plan_readiness.py, agent_workflows/record_history.py, agent_workflows/specs.py, and agent_workflows/migrations/m0001_convert.py. Update the Order 11 plan set so every remaining HISTORY_RECORD_RE caller and _plan_status_event_groups is migrated or retargeted before 52xoq-bah65 deletes HISTORY_RECORD_RE and 99vep-riv91 E-14 runs its AC-1 audit.

## Summary

Migrate ipd_lifecycle._plan_status_event_groups and HISTORY_RECORD_RE callers before Order 11 52xoq-bah65 deletes HISTORY_RECORD_RE
