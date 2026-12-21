---
id: 25kuk-dum55
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/25kuk-dum55.jsonl; use `aw show 25kuk-dum55`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed on main (f5598aff1) while running adjacent apply_split_graph_and_retire callers: three tests in tests/test_lifecycle_policy_automated_advances.py::OrchestratorRollupPolicyTests and tests/test_lifecycle_policy_inventory.py::BehavioralLiveEntrypointSpyTests::test_every_inventory_site_invokes_lifecycle_policy_under_its_declared_site_id fail because runner_shared.dispatch_orchestrator_item returns outcome='terminate' with reason='unauthored-child-rows' before evaluating the runner.retire_orchestrator lifecycle policy site.
