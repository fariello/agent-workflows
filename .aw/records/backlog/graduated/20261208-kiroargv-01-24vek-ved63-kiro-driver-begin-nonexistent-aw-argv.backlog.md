---
id: 24vek-ved63
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/24vek-ved63.jsonl; use `aw show 24vek-ved63`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during execution of IPD 54zad-tiy67 when testing kiro_driver.driver_finalize. Both driver_begin and driver_finalize in agent_workflows/runners/kiro.py passed argv_builder=runner_shared.aw_argv, which raises AttributeError because runner_shared defines pinned_module_argv rather than aw_argv (and mypy missed it due to runner_shared.__getattr__). IPD 54zad-tiy67 fixed driver_finalize within its approved scope; driver_begin remains broken and needs the same one-line fix plus a behavioral test calling kiro.driver_begin.
