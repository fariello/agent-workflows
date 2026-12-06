---
id: 58dex-gem28
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/58dex-gem28.jsonl; use `aw show 58dex-gem28`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during IPD 99yem-pej42 unmarked triage in .aw/state/99yem-pej42/scratch (tests/test_review_rereview.py::TestReviewRereviewRunner::test_ac14_resume_inside_pass2 hung >600s, and reproduced on a minimal valid 6-char log-format fixture `rp0002` where `review_rereview.run_rereview_loop` raised `RuntimeError` during recovery and hit infinite recursion stopped at call 4):

Cause: In `agent_workflows/runner_shared.py::run_review_sequence`, when `review_rereview.run_rereview_loop` raises an exception while `resumed_rereview` is True, the recovery branch clears `attempt["review_steps"]` and `attempt.pop("rereview", None)` on the new recovery attempt dict and recurses `return run_review_sequence(...)`. On the recursive call, the prior interrupted attempt in `item["attempts"]` still holds its `rereview` dict, so `resumed_rereview` evaluates True again and the function recurses indefinitely.

Fix: In `.aw/system/cutover/metastore-code.cutover.patch`, bound the pass-2 resume restart in `agent_workflows/runner_shared.py::run_review_sequence` so a restarted call runs fresh from prompt 1 without re-reading prior-attempt `rereview` state (passing an explicit no-resume flag or clearing prior-attempt resume lookup) and falls through to `_fail_incomplete` if a subsequent exception occurs.

## Summary

Fix infinite recursion in runner_shared.run_review_sequence when resuming pass-2 rereview raises an exception
