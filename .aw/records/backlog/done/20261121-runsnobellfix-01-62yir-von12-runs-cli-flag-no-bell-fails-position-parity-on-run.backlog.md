---
id: 62yir-von12
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/62yir-von12.jsonl; use `aw show 62yir-von12`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during aw suite --thorough (54hiv-was43 validation): tests/test_runs_flag_position_parity.py::RunsFlagPositionParityTests::test_runs_leaf_flag_position_parity fails because ['runs', '--no-bell', 'show', 'run-1'] parses no_bell=False while ['runs', 'show', 'run-1', '--no-bell'] parses no_bell=True.

## Summary

runs CLI flag --no-bell fails position parity on runs show subcommand
