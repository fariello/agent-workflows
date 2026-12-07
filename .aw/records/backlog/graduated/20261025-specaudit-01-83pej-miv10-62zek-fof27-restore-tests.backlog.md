---
id: 83pej-miv10
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/83pej-miv10.jsonl; use `aw show 83pej-miv10`; agents read .aw/AGENT_QUICKSTART.md -->
Commit 19313eed7 (2026-09-24) deleted test_runner_stop.py, _levels12, _level3, _level4, _triggers, test_runner_shutdown.py and test_run_viewer_liveness.py, which walkthrough 36dap-tun79 used to verify 62zek-fof27 A1-A10. At HEAD 5db4791c1: A1 (single SIGINT ends after current call) is covered only at unit level (test_interrupt_tty_wedge.py); A2 (three SIGINTs reach level 4 with the escalation path recorded and item unknown_outcome) is partly covered; A4 (stop --after-set) and A7 (overrun wind-down escalates; BudgetBreachWatch/EscalationWatch in runner_stop.py) have no test. Also: amend A9 (demands an AST/import-graph check, forbidden by the no-code-pinning rule P16) into a behavioral criterion; record A10 (non-POSIX) as a gated deferral; resolve or defer OQ-02 and OQ-04. Then 62zek-fof27 can move to implemented. Duplicate parked item 58bob-vuw75 cites a deleted test file and can close.

## Summary

Restore behavioral tests for spec 62zek-fof27 A1, A2, A4, A7 deleted by the 2026-09-24 suite trim
