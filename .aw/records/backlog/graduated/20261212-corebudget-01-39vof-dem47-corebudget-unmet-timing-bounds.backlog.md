---
id: 39vof-dem47
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/39vof-dem47.jsonl; use `aw show 39vof-dem47`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Plan 85suh-gof99 (Set corebudget, Order 01) set two absolute serial wall-clock bounds that its execution did not reach. Both tests still pass; this is a timing-target miss, not a correctness defect.

V-02: tests/test_check_engine.py::CollisionTests::test_identity_slot_cli_json_and_agent_verbose_emit_normalized_paths must run in under 0.25s. It now drives the CLI in-process through tests/support.py::run_cli_inproc and fell from 1.02-1.33s to a 0.30s median call (16 samples, 0.27-0.45s, none under 0.25s). Profiling shows the floor is the two real 'aw check all' invocations (about 0.10-0.17s each, check_types across every rule) plus about 0.06s of one-time lazy imports. Meeting the bound would mean driving fewer rules, which changes what the test covers.

V-03: python3 -m pytest -m core tests/test_kiro_runipd.py tests/test_runner_queue_binding.py -o addopts= -p no:xdist must finish in under 2.5s. It fell from 17.74s to a 2.75s median (15 samples, 1.95-3.65s, 5 under 2.5s) at load 3-11 on 12 CPUs. Per-test durations sum to about 1.6s and collection costs 0.44-0.68s. The remaining cost is the real initialize_run and fake kiro qualification path (host capability probes, git, leak-sanitizer token derivation).

Decide one of: relax both bounds to relative targets (for example, at least 70 percent reduction), measure them on an idle host, or make further cuts to the kiro core tests (moving test_parser_subcommands_stop_and_interruption_helpers' initialize_run half to thorough). Evidence is in the plan's V-02 and V-03 Observed evidence blocks.
