---
id: 64nov-jep56
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/64nov-jep56.jsonl; use `aw show 64nov-jep56`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed in run `run-20261202T031336Z-1927125` (backlog planning for `93rlo1` and `t9vqol`):

1. `agent_workflows/runner_shared.py::PRODUCTION_SET_RETRYABLE_FINDING_CODES` currently allows bounded correction turns only for `BACKLOG-GRADUATE-SET` and `SPEC-PLAN-SET`. A mechanical IPD authoring defect such as `check.scope-paths` (`BACKLOG-GRADUATE-IPD`) immediately hard-fails as `fail-gate` with 0 correction retries instead of granting a bounded correction turn to repair the generated IPD.
2. `agent_workflows/production_checks.py::backlog_graduate_ipd` emits `Fix it, then: aw <host> run resume <run-id>` without `--retry-incomplete` (which will not re-run a `fail-gate` item) and without identifying the preserved lane worktree holding the generated IPD, while `agent_workflows/runner_shared.py` records a contradicting `remedy` (`aw <host> run <id6>`).
3. `agent_workflows/production_checks.py::backlog_graduate_count` prints `"Quarantine the action, reconcile them, run aw check all..."` even when 0 IPDs were produced.

Fix: allow bounded correction retry for `BACKLOG-GRADUATE-IPD` (and verify whether `BACKLOG-GRADUATE-COUNT` should also get one bounded retry), make the `BACKLOG-GRADUATE-IPD` remedy consistent and accurate (including `--retry-incomplete` or single-item re-run plus the preserved lane path), and write an accurate zero-IPD message in `backlog_graduate_count`.

## Summary

Retry BACKLOG-GRADUATE-IPD failures in bounded correction turn and fix misleading BACKLOG-GRADUATE remedies
