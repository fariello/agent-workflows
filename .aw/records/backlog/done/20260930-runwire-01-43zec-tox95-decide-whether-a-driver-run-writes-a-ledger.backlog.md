---
id: 43zec-tox95
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/43zec-tox95.jsonl; use `aw show 43zec-tox95`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED at 2026-09-30 (lane worktree 78ked-vek39, HEAD cedab274): neither oc_runipd nor agy_runipd imports run_engine or run_recovery (zero grep matches in both). run_recovery's public surface (plan_retry, retry_budget_remaining, resume, cancel, recover_crash, detect_unknown_outcomes, reconcile_unknown_outcome) every one takes a run_engine.RunEngine first positional and calls engine.reconstruct_state().

WHY THIS IS NOT SIMPLY 'GO WIRE IT'. runner_shared's own retrywire comment states the position plainly and forbids treating it as settled: run_recovery.plan_retry / retry_budget_remaining 'REMAIN THE INTENDED LONG-TERM HOME', they are 'UNREACHABLE from a driver run', and 'WHETHER A DRIVER RUN SHOULD WRITE A LEDGER IS STILL OPEN and is NOT decided here ... Nobody may cite this section as a decision to abandon the ledger design'. Approved spec 76hik-sih74 concedes the ledger is built but unwired. Plans 95ney-jux46 and executed 73zub-veb62 both name it as an out-of-scope design question.

THE COST OF LEAVING IT OPEN IS ALREADY BEING PAID, and that is the argument for deciding rather than deferring indefinitely. Because the shared layer is unreachable, the driver carries a SECOND implementation of retry semantics (handle_turn_failure_retry, frozen_retry_budget, turn_retry_budget_remaining, TURN_RETRY_CLASSIFICATION, shipped by plan 71kiv-tin73), and runner_shared's comment says of that duplication: 'this repository normally refuses one'. The state vocabularies are disjoint too: plan_retry raises NoRetryableStateError for any step not in run_state.STATE_FAILED/STATE_BLOCKED, and a driver queue item never holds either value.

WHAT THIS ITEM MUST DECIDE. (a) Do driver runs emit a real hash-chained ledger.jsonl alongside the existing state.json/events.jsonl, making run_engine and therefore run_recovery reachable; or (b) is the ledger design for a different (aw run) execution path, in which case the driver's own retry implementation is the intended one and run_recovery's status as 'the intended long-term home' should be corrected in the comment rather than left as an aspiration. Either answer is actionable; the current state, where the code says one thing and the runtime does another, is the defect.

RELATED: backlog 70bah-cuy93 (EXIT_BLOCKED unreachable because a step's running state is never durable) is a concrete symptom of the same unwired substrate, and done item 84xon-kev93 deliberately chose NOT to build a second resume engine, recording options 1 and 2 as rejected. Set runwire (orchestrator 78nug-xiw26 OQ-01, children 14kis-moh84 and 66vum-veq61) proceeds without this answer and forecloses neither.

## Summary

Decide whether a driver run writes a hash-chained ledger, which is what makes run_engine and run_recovery reachable at all
