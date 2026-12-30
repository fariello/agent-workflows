---
id: 48nej-nif97
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/48nej-nif97.jsonl; use `aw show 48nej-nif97`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during Set testeff7 Order 07 (57vex-wix23) make test-all verification: tests/test_readers_gate_cache_parity.py::test_invalid_staged_record_fails_closed_parity[ipd-executed-gate-corrupt_meta_log] fails at line 719 because rev_log_states in .aw/state/index.db still contains [('gp0002',)] after ipd-executed-gate refuses the corrupt staged metadata log following an initial index rebuild.
