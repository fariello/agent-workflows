---
id: 58sab-hoj86
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/58sab-hoj86.jsonl; use `aw show 58sab-hoj86`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Problem

In a repository configured with `records_backend: companion` and `metadata_schema: 2`, `agent_workflows/status_set.py::_state_for_record` resolves metadata through `_meta_context_for_repo(eff_root)` instead of `_meta_context_for_record_path(eff_root, rec.path)`. When `rec.path` is a companion-staged lane copy under `<lane>/.aw/records/`, `artifact_meta.read` resolves `st.path` under `<companion>/records/`. Because the resolved companion path does not match `<lane>/.aw/records/...`, `_state_for_record` discards the log state and falls back to `artifact_meta.read_text`. Under `metadata_schema: 2`, `plan_role` lives only in `meta/<id6>.jsonl`, so the fallback state has no `plan_role`.

As a result, `aw ipd set reviewed <orch-id6> --dir <lane>` in a companion-staged lane skips step (f) (`status.orchestrator_not_ready`) and transitions an unready orchestrator plan (for example one whose child row resolves to no plan on disk) to `reviewed` with exit code 0. In addition, the staleness precomputation check in `agent_workflows/status_set.py` checks `(state.fields or {}).get("kind") == "orchestrator"` instead of `plan_role == "orchestrator"`.

## Expected outcome

1. `agent_workflows/status_set.py::_state_for_record` uses `_meta_context_for_record_path(eff_root, rec.path)` so staged lane records read their staged `<lane>/.aw/records/meta/<id6>.jsonl` log.
2. The orchestrator check in the staleness precomputation path inspects `plan_role` consistently with `metadata_schema: 2`.
3. `aw ipd set reviewed <orch-id6> --dir <lane>` refuses with `status.orchestrator_not_ready` when a staged companion-lane orchestrator is missing a declared child on disk, and passes when all children and coverage checks pass.
4. Note for existing tests: `tests/test_review_orch_readiness_companion.py::test_companion_demotion_targets_lane_copy` (from IPD `95qoz-boy74`) transitions an orchestrator with an omitted child via `aw ipd set reviewed` before exercising `handle_review_orchestrator_readiness`; when this defect is fixed, update that test's setup to remove the child after `aw ipd set reviewed` so the test still reaches the post-review demotion path.

## Discovered during

Execution of IPD `95qoz-boy74` (Set `16geg-bic71`, run `run-20261204T190346Z-3472853`).
