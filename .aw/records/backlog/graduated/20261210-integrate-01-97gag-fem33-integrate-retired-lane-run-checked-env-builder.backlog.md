---
id: 97gag-fem33
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/97gag-fem33.jsonl; use `aw show 97gag-fem33`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Problem

In agent_workflows/runner_shared.py::integrate_retired_lane, both integrate_under_repository_lock and the TypeError fallback in _publish pass run_checked=globals()['run_checked'] without binding the required keyword-only env_builder parameter (pinned_child_env).

1. Inside integrate_under_repository_lock, _resolved_main_tip calls run_checked without env_builder, raises TypeError, and silently falls back to None for main_tip_in_lock.
2. If _publish hits its TypeError fallback and invokes integrate_lane_branch with that unbound run_checked, build_lane_outcome raises TypeError: run_checked() missing 1 required keyword-only argument: 'env_builder'.

## Desired behavior

Bind functools.partial(run_checked, env_builder=pinned_child_env) inside integrate_retired_lane, matching integrate_verified_split_lane, so both integrate_under_repository_lock and the _publish fallback execute git commands with the pinned environment instead of raising TypeError.

## Acceptance criteria

- agent_workflows/runner_shared.py::integrate_retired_lane passes a bound run_checked callable (env_builder=pinned_child_env) to integrate_under_repository_lock and its _publish fallback.
- A behavioral test verifies that integrate_retired_lane records a non-empty main_tip_in_lock and succeeds when integrate_lane_branch is runner_shared.integrate_lane_branch directly.
