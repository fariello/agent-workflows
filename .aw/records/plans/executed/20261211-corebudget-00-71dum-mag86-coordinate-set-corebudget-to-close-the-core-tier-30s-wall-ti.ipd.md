---
id: 71dum-mag86
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/71dum-mag86.jsonl; use `aw show 71dum-mag86`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set corebudget to close the core-tier 30s wall-time budget gap

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate four child Implementation Plan Documents (IPDs) in Set `corebudget` to implement `graduated` backlog item `90kuc-tit99`.
The Set brings bare `python3 -m pytest` (the routine core test tier budgeted at 30.00s on 12 or more CPUs / 6 `pytest-xdist` workers) down from 80.03s to 105.67s wall time (4,717 core tests across 282 files at authoring) to under 25.0s warm median without deleting any test or losing first-party module or command-leaf coverage, and aligns developer documentation on core-tier authoring and `aw suite` vs. bare `python3 -m pytest` budget enforcement.
Child `85suh-gof99` (Order 01) optimizes and rebalances the six slow core test files explicitly named in backlog `90kuc-tit99` (`tests/test_fixture_codemod.py`, `tests/test_check_engine.py`, `tests/test_companion_runner_integration.py`, `tests/test_attributable_typecheck.py`, `tests/test_runner_queue_binding.py`, and `tests/test_kiro_runipd.py`) with post-commit `tools/mutation_probe.py` proof.
Child `59daw-jif56` (Order 02) optimizes and rebalances the eight heaviest remaining subprocess-driven command-line interface (CLI) and runner core suites (`tests/test_notify_cli.py`, `tests/test_runner_verified_split.py`, `tests/test_runner_preflight_fail_gates.py`, `tests/test_runner_shared.py`, `tests/test_codex_runipd.py`, `tests/test_core_tier_selection.py`, `tests/test_multi_from_backlog_cli_and_runner.py`, and `tests/test_generators_writing_standard_pointer.py`) with post-commit `tools/mutation_probe.py` proof.
Child `69xih-roh83` (Order 03) isolates remaining live-repository corpus scans in core modules with `@pytest.mark.livecorpus` and rebalances remaining heavy core test modules under `tests.tools.core_measure` and `tests.tools.leaf_probe` coverage gates until bare `python3 -m pytest` runs under 25.0s warm median with zero deleted tests.
Child `47fes-tid84` (Order 04) updates `AGENTS.md` (repo-local section only), `CONTRIBUTING.md`, and `docs/cli-human-guide.md` to align core-tier authoring rules and `aw suite` vs. bare `python3 -m pytest` budget enforcement, reconciles `tests/slow_allowlist.txt`, and executes whole-Set verification on combined HEAD.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set corebudget children

- [ ] E-01 CONFIRM 85suh-gof99 REACHED executed
  - Depends on: none
  - Expected outcome: Child `85suh-gof99` optimizes and rebalances the six slow core files named in backlog `90kuc-tit99` without deleting any test, proves unchanged defect detection via post-commit `tools/mutation_probe.py` (`baseline_failing: 0`, `verdict: "killed"`), verifies `python3 -m mypy agent_workflows`, and reaches `executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM 59daw-jif56 REACHED executed
  - Depends on: none
  - Expected outcome: Child `59daw-jif56` optimizes and rebalances the eight heaviest remaining subprocess-driven CLI and runner core suites without deleting any test, proves unchanged defect detection via post-commit `tools/mutation_probe.py` (`baseline_failing: 0`, `verdict: "killed"`), verifies `python3 -m mypy agent_workflows`, and reaches `executed`.
  - Execution state: pending

- [ ] E-03 CONFIRM 69xih-roh83 REACHED executed
  - Depends on: E-01, E-02
  - Expected outcome: Child `69xih-roh83` marks remaining live-repository scans in core files with `@pytest.mark.livecorpus`, rebalances remaining heavy core modules with zero deleted tests under `AW_CORE_BUDGET_ENFORCE=0` `tests.tools.core_measure` (`Zero core coverage modules: ... (0 covered by thorough)` / `zero_core_full_covered == 0`) and `tests.tools.leaf_probe` (0 newly missing declared command leaves) gates until 3 consecutive bare `python3 -m pytest` runs exit 0 in `< 25.0s` warm median, verifies `python3 -m mypy agent_workflows`, and reaches `executed`.
  - Execution state: pending

- [ ] E-04 CONFIRM 47fes-tid84 REACHED executed
  - Depends on: E-03
  - Expected outcome: Child `47fes-tid84` aligns `AGENTS.md` (repo-local section only), `CONTRIBUTING.md`, and `docs/cli-human-guide.md` on core-tier authoring and `aw suite` vs. bare `python3 -m pytest` budget enforcement, reconciles `tests/slow_allowlist.txt`, verifies 3x bare `python3 -m pytest` `< 25.0s` warm median, `aw suite`, `tests.tools.core_measure`, `tests.tools.leaf_probe`, `make test-all`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent` on combined HEAD, and reaches `executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `85suh-gof99` | `20261211-corebudget-01-85suh-gof99-speed-up-and-rebalance-the-six-named-slow-core-test-files-fr.ipd.md` | Speed up raw git/CLI setups and rebalance `pytest.mark.core` across the six slow core files named in `90kuc-tit99`, backed by post-commit `tools/mutation_probe.py` proof. | none |
| 02 | `59daw-jif56` | `20261211-corebudget-02-59daw-jif56-speed-up-and-rebalance-top-subprocess-heavy-cli-and-runner-c.ipd.md` | Speed up eligible subprocess CLI and git setups and rebalance `pytest.mark.core` across the eight heaviest remaining CLI and runner core suites, backed by post-commit `tools/mutation_probe.py` proof. | none |
| 03 | `69xih-roh83` | `20261211-corebudget-03-69xih-roh83-rebalance-remaining-core-tier-composition-and-isolate-live-r.ipd.md` | Isolate remaining live-repo core scans with `@pytest.mark.livecorpus` and rebalance remaining heavy core modules under `tests.tools.core_measure` and `tests.tools.leaf_probe` gates until bare `python3 -m pytest` exits 0 in `< 25.0s` warm median. | `executed:85suh-gof99, executed:59daw-jif56` |
| 04 | `47fes-tid84` | `20261211-corebudget-04-47fes-tid84-align-core-tier-authoring-and-aw-suite-budget-documentation.ipd.md` | Align `AGENTS.md` (repo-local), `CONTRIBUTING.md`, and `docs/cli-human-guide.md` on core-tier authoring and `aw suite` vs. bare `python3 -m pytest` budget enforcement, reconcile `tests/slow_allowlist.txt`, and run whole-Set verification. | `executed:69xih-roh83` |

### Set sequence and dependency flow

```mermaid
flowchart TD
    O1["Order 01: 85suh-gof99 (6 named slow core files)"] --> O3["Order 03: 69xih-roh83 (livecorpus isolation + core rebalancing under coverage gates)"]
    O2["Order 02: 59daw-jif56 (8 heaviest CLI & runner core suites)"] --> O3
    O3 --> O4["Order 04: 47fes-tid84 (docs alignment, slow_allowlist, whole-Set verification)"]
    O4 --> Done{"All 4 children terminal on disk?"}
    Done -->|Yes| Retire["Runner retires orchestrator 71dum-mag86 to executed"]
    Done -->|No| Hold["Orchestrator remains pending"]
```

## Completion criteria (the whole Set is done only when)

- The six slow core test files named in backlog `90kuc-tit99` (`tests/test_fixture_codemod.py`, `tests/test_check_engine.py`, `tests/test_companion_runner_integration.py`, `tests/test_attributable_typecheck.py`, `tests/test_runner_queue_binding.py`, and `tests/test_kiro_runipd.py`) are optimized onto `tests/support.py::clone_template_git_repo` and `tests/support.py::run_cli_inproc` (plus in-process `tools/fixture_codemod.py::main`) and rebalanced onto targeted class/per-test `@pytest.mark.core` with zero deleted tests, measurable `-m core` speedups, `python3 -m mypy agent_workflows` clean, and post-commit `tools/mutation_probe.py` reporting `baseline_failing: 0` and `verdict: "killed"`. Owner: `85suh-gof99`.
- The eight heaviest remaining subprocess-driven CLI and runner core suites (`tests/test_notify_cli.py`, `tests/test_runner_verified_split.py`, `tests/test_runner_preflight_fail_gates.py`, `tests/test_runner_shared.py`, `tests/test_codex_runipd.py`, `tests/test_core_tier_selection.py`, `tests/test_multi_from_backlog_cli_and_runner.py`, and `tests/test_generators_writing_standard_pointer.py`) are optimized onto shared helpers and rebalanced onto targeted class/per-test `@pytest.mark.core` with zero deleted tests, measurable `-m core` speedups, `python3 -m mypy agent_workflows` clean, and post-commit `tools/mutation_probe.py` reporting `baseline_failing: 0` and `verdict: "killed"`. Owner: `59daw-jif56`.
- Remaining unmarked live-repository corpus scans in core modules (`tests/test_staleness_and_research_perf.py::test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads`, `tests/test_artifact_meta_body_cache.py::test_live_repo_warm_batch_queries`, and any additional scans surfaced at baseline or static audit) carry `@pytest.mark.livecorpus`, remaining heavy core modules are rebalanced with zero deleted tests so 3 consecutive bare `python3 -m pytest` runs exit 0 in `< 25.0s` warm median on 6 workers, `AW_CORE_BUDGET_ENFORCE=0 python3 -m tests.tools.core_measure` reports `Zero core coverage modules: ... (0 covered by thorough)` (`zero_core_full_covered == 0`), and `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest -p tests.tools.leaf_probe` reports 0 newly missing declared `aw` command leaves. Owner: `69xih-roh83`.
- `AGENTS.md` (strictly below `<!-- /aw:block -->`), `CONTRIBUTING.md`, and `docs/cli-human-guide.md` document core-tier marker authoring rules and `aw suite` vs. bare `python3 -m pytest` budget enforcement with `python3 -m tools.regen_agents_block --check` and `tests/test_agents_block_target_neutral.py` passing, `tests/slow_allowlist.txt` is reconciled to 0 non-existent node IDs and `0 unlisted slow tests`, and combined HEAD passes 3 consecutive bare `python3 -m pytest` runs (`< 25.0s` warm median, exit 0), `aw suite`, `AW_CORE_BUDGET_ENFORCE=0` `tests.tools.core_measure`, `AW_CORE_BUDGET_ENFORCE=0` `tests.tools.leaf_probe`, `make test-all`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent`. Owner: `47fes-tid84`.

## Cross-IPD validation

- Orders 01 and 02 (`85suh-gof99` and `59daw-jif56`) declare strictly disjoint `scope_paths` (6 files vs. 8 files) so they execute safely in parallel and each independently proves unchanged defect detection via post-commit `tools/mutation_probe.py` before Order 03 (`69xih-roh83`) runs. Owners: `85suh-gof99`, `59daw-jif56`.
- Child `69xih-roh83` validates combined post-Order-01/02 HEAD under `AW_CORE_BUDGET_ENFORCE=0` `tests.tools.core_measure`, `AW_CORE_BUDGET_ENFORCE=0` `tests.tools.leaf_probe`, `-m "" --collect-only` zero-deletion parity, and 3 consecutive bare `python3 -m pytest` runs (`< 25.0s` warm median) before Order 04 (`47fes-tid84`) runs. Owner: `69xih-roh83`.
- Child `47fes-tid84` validates final combined HEAD across documentation checks (`python3 -m tools.regen_agents_block --check`, `tests/test_agents_block_target_neutral.py`), allowlist hygiene, 3x bare `python3 -m pytest`, `aw suite`, `AW_CORE_BUDGET_ENFORCE=0` `tests.tools.core_measure`, `AW_CORE_BUDGET_ENFORCE=0` `tests.tools.leaf_probe`, `make test-all`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent`. Owner: `47fes-tid84`.

## Deferred / out of scope (with reason)

- Retroactively modifying executed Set `testeff` sibling plans (`49sem-geh94`, `23qaj-keg13`, `80jiy-yox90`): terminal executed records are immutable under repository lifecycle rules; restoring bare `python3 -m pytest` under 30s and updating live developer documentation resolves the alignment gap for all active and future plans.
  - Carrier-Declined: executed plans 49sem-geh94, 23qaj-keg13, and 80jiy-yox90 are immutable terminal records; child 47fes-tid84 updates live developer guidance while Set corebudget restores bare pytest compliance under 30s.
- Wave 2 thorough-suite speedup for the top-10 thorough-tier slow files: tracked separately in graduated backlog item `82tac-foz42` and pending Set `testeff2` (`91juq-daf71`).
  - Carrier: 91juq-daf71

## Scope check

- Over-scope: none. This orchestrator coordinates only Set `corebudget` children `85suh-gof99`, `59daw-jif56`, `69xih-roh83`, and `47fes-tid84` and performs no direct code edits.
- Under-scope: none. Every requirement of `graduated` backlog item `90kuc-tit99` (all six named slow core files, out-of-scope core-tier composition and speedup to close the 30.00s budget gap, module and command-leaf coverage gates, and `aw suite` vs. bare `python3 -m pytest` documentation alignment) is owned by a concrete child plan in this Set.

## Required tests / validation

This orchestrator runs no tests directly; each child owns its own validation:

- Child `85suh-gof99`: before/after `-m core` timings and `-m ""` zero-deletion verification across `tests/test_fixture_codemod.py`, `tests/test_check_engine.py`, `tests/test_companion_runner_integration.py`, `tests/test_attributable_typecheck.py`, `tests/test_runner_queue_binding.py`, and `tests/test_kiro_runipd.py`, two post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `59daw-jif56`: before/after `-m core` timings and `-m ""` zero-deletion verification across `tests/test_notify_cli.py`, `tests/test_runner_verified_split.py`, `tests/test_runner_preflight_fail_gates.py`, `tests/test_runner_shared.py`, `tests/test_codex_runipd.py`, `tests/test_core_tier_selection.py`, `tests/test_multi_from_backlog_cli_and_runner.py`, and `tests/test_generators_writing_standard_pointer.py`, two post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `69xih-roh83`: baseline and post-rebalance `-m "" --collect-only` zero-deletion check, `aw index rebuild` plus `@pytest.mark.livecorpus` live execution and bare-core deselection verification, `AW_CORE_BUDGET_ENFORCE=0 python3 -m tests.tools.core_measure` (`Zero core coverage modules: ... (0 covered by thorough)` / `zero_core_full_covered == 0`), `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest -p tests.tools.leaf_probe` (0 newly missing leaves), host CPU/load plus 3 consecutive bare `python3 -m pytest` runs exiting 0 in `< 25.0s` warm median, and `python3 -m mypy agent_workflows`.
- Child `47fes-tid84`: `python3 -m tools.regen_agents_block --check`, `tests/test_agents_block_target_neutral.py`, `tests/slow_allowlist.txt` `--collect-only` hygiene, and whole-Set verification via host CPU/load plus 3x bare `python3 -m pytest`, `aw suite`, `AW_CORE_BUDGET_ENFORCE=0` `tests.tools.core_measure`, `AW_CORE_BUDGET_ENFORCE=0` `tests.tools.leaf_probe`, `make test-all`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent`.

## Open questions

No open questions. Graduated backlog item `90kuc-tit99`, executed plan `22bek-doq45` (core-tier 30s budget and coverage contract), executed plan `49sem-geh94` (shared helpers), `agent_workflows/suite_cache.py::build_suite_child_env` (backlog `46yuz-xit14`), and `conftest.py::pytest_sessionfinish` establish all targets, coverage invariants, and coordination boundaries.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `aw show 85suh-gof99 --history` output confirming `85suh-gof99` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 85suh-gof99`, or the runner's automated retirement check) that `V-01` through `V-05` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Pasted `aw show 59daw-jif56 --history` output confirming `59daw-jif56` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 59daw-jif56`, or the runner's automated retirement check) that `V-01` through `V-05` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `aw show 69xih-roh83 --history` output confirming `69xih-roh83` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 69xih-roh83`, or the runner's automated retirement check) that `V-01` through `V-04` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted `aw show 47fes-tid84 --history` output confirming `47fes-tid84` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 47fes-tid84`, or the runner's automated retirement check) that `V-01` through `V-04` recorded `Result: pass`, including whole-Set 3x bare `python3 -m pytest`, `aw suite`, `tests.tools.core_measure`, `tests.tools.leaf_probe`, `make test-all`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent` evidence.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 71dum-mag86 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: this orchestrator owns no source files; its sole declared path is `.aw/records/plans/pending/20261211-corebudget-00-71dum-mag86-coordinate-set-corebudget-to-close-the-core-tier-30s-wall-ti.ipd.md`, and all implementation work is performed by children `85suh-gof99`, `59daw-jif56`, `69xih-roh83`, and `47fes-tid84`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs when verifying child completion; never claim un-run checks passed.
4. Commit and push: commit only path-scoped changes via `aw commit 71dum-mag86 -- <paths>`; never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once every child (`85suh-gof99`, `59daw-jif56`, `69xih-roh83`, `47fes-tid84`) reaches a terminal status on disk. When running under a runner (`AW_EXECUTION_ROLE=worker` or an automated Set run), the runner retires `71dum-mag86` to `executed` automatically and a worker must not call `aw ipd finalize`; in a standalone session outside a runner, run `aw ipd finalize 71dum-mag86 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
