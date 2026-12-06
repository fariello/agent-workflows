---
id: 79hed-vom92
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/79hed-vom92.jsonl; use `aw show 79hed-vom92`; agents read .aw/AGENT_QUICKSTART.md -->
WHY THIS IS A BUG: the function's own contract is to locate an IPD, and its failure mode for a non-IPD input is to SUCCEED with the wrong artifact type rather than to refuse. A silent wrong answer handed to plan-shaped code is strictly worse than a loud refusal, and is user-perceptible as whatever downstream misbehavior the plan-shaped reader then produces.

HOW 88yeq-jaq70 WORKED AROUND IT RATHER THAN FIXING IT (out of that plan's declared scope): resolve_selected_artifact_paths resolves each artifact through its OWN discovery authority (discover_plans/the manifest for ipd, discover_specs for spec) precisely so the type of a resolved path is a FACT rather than an inference, and refuse_unrunnable_selected_types then refuses a non-plan selection before the queue is built. That contains the hazard for the new --type path only; the 48 pre-existing call sites are untouched.

SUGGESTED FIX: have resolve_plan_path VERIFY the resolved path is an IPD (the shipped authority is status_set.detect_artifact_type, already used by run_selection_policy.classify_paths) and raise DriverError naming the artifact type it actually found. That is a behavior change for callers that currently get a wrong-typed path silently, which is the point.

WHERE: agent_workflows/runner_shared.py, resolve_plan_path (the selectors branch).

## Summary

resolve_plan_path fails OPEN and returns a non-plan path with no diagnostic, so a mistyped selection reaches plan-shaped code silently
