---
id: 19nim-guc50
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/19nim-guc50.jsonl; use `aw show 19nim-guc50`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

test_runner_resume_clears_stop: three stale-stop resume tests fail in thorough suite on main

## Problem

Three tests in `tests/test_runner_resume_clears_stop.py` fail on `main` (`b61073951`) under `aw suite --thorough`:

1. `ResumeReconciliationAndStopLevelsTests::test_reconcile_one_item_does_not_bypass_second_indeterminate_item` (`AssertionError: True is not false` on `stop_path.exists()`).
2. `ResumeReconciliationAndStopLevelsTests::test_resume_clears_stale_stop_for_all_four_levels_and_dispatches`.
3. `ResumeCLIClearsStaleStopTests::test_manual_resume_clears_stale_stop_while_self_restart_preserves` (`AssertionError: 1 is not None` on `seen_levels[-1]`).

## Expected behavior

Investigate why stale stop files are not cleared as asserted in these three tests (or whether runner environment variables leak into the test fixtures) and restore green thorough-suite execution.

## Discovery context

Observed on `main` (`b61073951`) during `aw suite --thorough` in IPD `33reh-nuq85`.
