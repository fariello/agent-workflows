- Id: vmkwi7
- Status: done
- Close-Evidence: .aw/records/plans/executed/20261128-metastore-329-3ekfua-fix-cutover-log-format-defects-in-status-set-artifact-meta-r.ipd.md
- Set: metastore
- Work-Kind: bug
- Priority: high
- Summary: Fix infinite recursion in runner_shared.run_review_sequence when resuming pass-2 rereview raises an exception
- Short-Description: Fix infinite recursion in runner_shared.run_review_sequence when resuming pass-2 rereview raises an exception
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-11-30 done (aw set): Fixed by executed plan 3ekfua (Order 329)
- 2026-11-28 blocked (aw set): Fixed by Order 329 (3ekfua) authored in goesob E-05 (research 6wh98r)
- 2026-11-28 created (aw backlog): Fix infinite recursion in runner_shared.run_review_sequence when resuming pass-2 rereview raises an exception

Observed during IPD goesob unmarked triage in .aw/state/goesob/scratch (tests/test_review_rereview.py::TestReviewRereviewRunner::test_ac14_resume_inside_pass2 hung >600s, and reproduced on a minimal valid 6-char log-format fixture `rp0002` where `review_rereview.run_rereview_loop` raised `RuntimeError` during recovery and hit infinite recursion stopped at call 4):

Cause: In `agent_workflows/runner_shared.py::run_review_sequence`, when `review_rereview.run_rereview_loop` raises an exception while `resumed_rereview` is True, the recovery branch clears `attempt["review_steps"]` and `attempt.pop("rereview", None)` on the new recovery attempt dict and recurses `return run_review_sequence(...)`. On the recursive call, the prior interrupted attempt in `item["attempts"]` still holds its `rereview` dict, so `resumed_rereview` evaluates True again and the function recurses indefinitely.

Fix: In `.aw/system/cutover/metastore-code.cutover.patch`, bound the pass-2 resume restart in `agent_workflows/runner_shared.py::run_review_sequence` so a restarted call runs fresh from prompt 1 without re-reading prior-attempt `rereview` state (passing an explicit no-resume flag or clearing prior-attempt resume lookup) and falls through to `_fail_incomplete` if a subsequent exception occurs.
