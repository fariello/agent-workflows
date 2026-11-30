- Id: svkbcv
- Status: open
- Set: svkbcv
- Work-Kind: bug
- Priority: medium
- Summary: Fix main regression from 05e11968a where execute_item_core skips handle_review_orchestrator_readiness on ipd-review-incomplete for orchestrators, breaking nnsa2o Outcome (c)
- Short-Description: Fix main regression from 05e11968a where execute_item_core skips handle_review_orchestrator_readiness on ipd-review-incomplete for orchestrators, breaking nnsa2o Outcome (c)
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-11-30 created (aw backlog): Fix main regression from 05e11968a where execute_item_core skips handle_review_orchestrator_readiness on ipd-review-incomplete for orchestrators, breaking nnsa2o Outcome (c)

## Problem and reproduction

Commit `05e11968a` tightened `agent_workflows/runner_shared.py::reconcile_disposition` so a first-time IPD review that exits 0 while leaving status `to-review` (without `- Readiness:`) returns `fail-gate` with refusal code `IPD_REVIEW_INCOMPLETE_REFUSAL_CODE` (`ipd-review-incomplete`). In `agent_workflows/runner_shared.py::execute_item_core`:

1. In non-isolated review mode (`is_review and wt_handle is None`), `if disposition == "fail-gate":` skips `handle_review_orchestrator_readiness` completely.
2. In isolated review mode (`is_review and wt_handle is not None`), `handle_review_orchestrator_readiness` runs, but a `reviewed` result is not propagated back to `disposition` when `disposition == "fail-gate"`.

This breaks IPD `nnsa2o` E-03 Outcome (c), where an orchestrator review leaves `to-review` on turn 1 because the coverage record is absent, and `handle_review_orchestrator_readiness` must run the coverage probe and dispatch a bounded correction turn.

Reproduced on `main` (`935370965`): `python3 -m pytest -o addopts="" --tb=line tests/test_production_correction_turn.py` fails `TestProductionCorrectionTurn::test_e03_review_orchestrator_record_missing_outcome_c` (and `test_e03_review_orchestrator_fixed_and_exhausted`, whose fake agent does not write a `.review.md` record).

## Expected fix

Allow `handle_review_orchestrator_readiness` to evaluate orchestrator plans when `disposition == "fail-gate"` and the refusal code is `IPD_REVIEW_INCOMPLETE_REFUSAL_CODE` (leaving child plans and all other refusal codes fail-closed), and propagate a successful `reviewed` result back to `disposition`, `attempt["disposition"]`, and `item["status"]` (clearing `item["refusal"]`). Verify both `tests/test_production_correction_turn.py` and `tests/test_first_review_reconcile_gate.py` pass on `main`. The post-cutover equivalent fix is packaged into `.aw/system/cutover/metastore-code.cutover.patch` by IPD `9zkk8s`.
