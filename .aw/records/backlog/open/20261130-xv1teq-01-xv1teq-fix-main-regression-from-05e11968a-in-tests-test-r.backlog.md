- Id: xv1teq
- Status: open
- Set: xv1teq
- Work-Kind: bug
- Priority: medium
- Summary: Fix main regression from 05e11968a in tests/test_run_analytics_review_cost.py ReviewReadinessRecordingTests
- Short-Description: Fix main regression from 05e11968a in tests/test_run_analytics_review_cost.py ReviewReadinessRecordingTests
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-11-30 created (aw backlog): Fix main regression from 05e11968a in tests/test_run_analytics_review_cost.py ReviewReadinessRecordingTests

## Problem and reproduction

Commit `05e11968a` tightened `agent_workflows/runner_shared.py::reconcile_disposition` so a first-time IPD review fails closed with `fail-gate` when:

1. `- Readiness:` is absent (`IPD_REVIEW_INCOMPLETE_REFUSAL_CODE`, `ipd-review-incomplete`), or
2. no conforming `.review.md` gate review attestation exists (`IPD_REVIEW_ATTESTATION_REFUSAL_CODE`, `ipd-review-missing-attestation`).

Both tests in `tests/test_run_analytics_review_cost.py::ReviewReadinessRecordingTests` are unmarked (excluded from bare `python3 -m pytest`) and were not updated by `05e11968a`:

- `test_review_turn_with_readiness_records_readiness_value` writes no `.review.md` file in its `fake_run`, so `reconcile_disposition` returns `fail-gate` instead of `reviewed`.
- `test_review_turn_without_readiness_records_none` asserts `item["status"] == "reviewed"` after a fake review turn that leaves `- Readiness:` unset, whereas `reconcile_disposition` now returns `fail-gate` with refusal code `ipd-review-incomplete` (while still recording `review_readiness: None` on `item["attempts"][-1]`).

Reproduced on unpatched `main` (`75ecf85b8`):

```text
python3 -m pytest -o addopts="" -m '' -v tests/test_run_analytics_review_cost.py::ReviewReadinessRecordingTests
FAILED tests/test_run_analytics_review_cost.py::ReviewReadinessRecordingTests::test_review_turn_with_readiness_records_readiness_value
FAILED tests/test_run_analytics_review_cost.py::ReviewReadinessRecordingTests::test_review_turn_without_readiness_records_none
```

## Expected fix

Update `tests/test_run_analytics_review_cost.py::ReviewReadinessRecordingTests` on `main`:

1. Have `test_review_turn_with_readiness_records_readiness_value` write a conforming `.review.md` attestation alongside the plan transition so `item["status"] == "reviewed"` and `review_readiness == "go-pending-approval"`.
2. Update `test_review_turn_without_readiness_records_none` to assert `item["status"] == "fail-gate"`, refusal code `IPD_REVIEW_INCOMPLETE_REFUSAL_CODE`, and `item["attempts"][-1]["review_readiness"] is None`.

The post-cutover equivalent fix for `test_review_turn_without_readiness_records_none` is packaged into `.aw/system/cutover/metastore-code.cutover.patch` by IPD `x1mmdp` (`test_review_turn_with_readiness_records_readiness_value` already passes on the log-format patch because its `op="review"` event satisfies log-format attestation).
