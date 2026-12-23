---
id: 15tat-kum15
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/15tat-kum15.jsonl; use `aw show 15tat-kum15`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set core-tier to reclaim bare pytest wall-time headroom below 30s

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate two child Implementation Plan Documents (IPDs) in Set `core-tier` to deliver backlog item `15gez-jaw54`, reclaiming core-tier wall-time headroom below `conftest.py`'s 30.00s budget without deleting any test or losing first-party module or command-line interface (CLI) leaf coverage.
Child `31pup-tad57` (Order 01) optimizes git fixture caching and rebalances `pytest.mark.core` across the three slow core files named in `15gez-jaw54` (`tests/test_kiro_review_session_continuity.py`, `tests/test_synth_freeze_and_reuse.py`, and `tests/test_synth_loops_and_synthesis.py`) plus the two adjacent heavy `synth` suites (`tests/test_synth_dispatch.py` and `tests/test_synth_state.py`).
Child `90qik-bah81` (Order 02) rebalances the six remaining slowest core suites (`tests/test_skill_prune_ownership.py`, `tests/test_tmp_inode_cleanup.py`, `tests/test_rejected_review_recovery.py`, `tests/test_retired_plan_orphan_checks.py`, `tests/test_migrated_review_staleness.py`, and `tests/test_migrated_nogo_clearing.py`) and updates `tests/test_retired_plan_orphan_checks.py::_init_repo` to reuse `tests/support.py::clone_template_git_repo`. It then verifies combined HEAD with zero-deletion collection parity, `tests.tools.core_measure`, `tests.tools.leaf_probe`, three consecutive bare `python3 -m pytest` runs (`< 25.0s` warm median on an unloaded host with 12 or more central processing units (CPUs) and 6 `pytest-xdist` workers), `aw suite`, `python3 -m mypy agent_workflows`, `aw check plans`, and `aw check meta`.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set core-tier children

- [ ] E-01 CONFIRM 31pup-tad57 REACHED executed
  - Depends on: none
  - Expected outcome: Child `31pup-tad57` optimizes git fixtures and rebalances `pytest.mark.core` across `tests/test_kiro_review_session_continuity.py`, `tests/test_synth_freeze_and_reuse.py`, `tests/test_synth_loops_and_synthesis.py`, `tests/test_synth_dispatch.py`, and `tests/test_synth_state.py` with zero deleted tests, passes per-file `-o addopts=""` and `-o addopts="" -m core --durations=0` checks, passes tempdir-registry and isolated-`TMPDIR` zero-leak checks, passes `python3 -m mypy agent_workflows` and `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest`, and reaches `executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM 90qik-bah81 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `90qik-bah81` rebalances `tests/test_skill_prune_ownership.py`, `tests/test_tmp_inode_cleanup.py`, `tests/test_rejected_review_recovery.py`, `tests/test_retired_plan_orphan_checks.py` (using `tests/support.py::clone_template_git_repo` in `_init_repo`), `tests/test_migrated_review_staleness.py`, and `tests/test_migrated_nogo_clearing.py` with zero deleted tests, passes per-file `-o addopts=""` and `-o addopts="" -m core --durations=0` checks, verifies `tests.tools.core_measure` (`zero_core_full_covered == 0`), `tests.tools.leaf_probe` (0 missing declared leaves), three consecutive bare `python3 -m pytest` runs exiting 0 under 25.0s warm median on an unloaded 12+ CPU host (with 6 `pytest-xdist` workers and 1-minute load average `<=` CPU count), discharges `- Carrier: 31pup-tad57` to `- Carrier-Evidence:`, passes `aw suite`, `python3 -m mypy agent_workflows`, `aw check plans`, and `aw check meta` on combined HEAD, and reaches `executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `31pup-tad57` | `20261223-core-tier-01-31pup-tad57-optimize-and-rebalance-kiro-review-continuity-and-heavy-synt.ipd.md` | Optimize git fixture setup and rebalance `pytest.mark.core` across `tests/test_kiro_review_session_continuity.py`, `tests/test_synth_freeze_and_reuse.py`, `tests/test_synth_loops_and_synthesis.py`, `tests/test_synth_dispatch.py`, and `tests/test_synth_state.py` with zero deleted tests. | none |
| 02 | `90qik-bah81` | `20261223-core-tier-02-90qik-bah81-rebalance-remaining-slow-core-suites-and-verify-wall-time-he.ipd.md` | Rebalance the six remaining slowest core suites (`tests/test_skill_prune_ownership.py`, `tests/test_tmp_inode_cleanup.py`, `tests/test_rejected_review_recovery.py`, `tests/test_retired_plan_orphan_checks.py`, `tests/test_migrated_review_staleness.py`, and `tests/test_migrated_nogo_clearing.py`) and run whole-Set coverage, command-leaf, and `< 25.0s` warm-median verification on combined HEAD. | `executed:31pup-tad57` |

### Set sequence and dependency flow

```mermaid
flowchart TD
    O1["Order 01: 31pup-tad57 (Kiro review-continuity & 4 heavy synth suites)"] --> O2["Order 02: 90qik-bah81 (6 remaining slow core suites & whole-Set gates)"]
    O2 --> Done{"Both children terminal on disk?"}
    Done -->|Yes| Retire["Runner retires orchestrator 15tat-kum15 to executed"]
    Done -->|No| Hold["Orchestrator remains pending"]
```

## Completion criteria (the whole Set is done only when)

- The three slow core test files named in backlog item `15gez-jaw54` (`tests/test_kiro_review_session_continuity.py`, `tests/test_synth_freeze_and_reuse.py`, and `tests/test_synth_loops_and_synthesis.py`) plus the two adjacent heavy `synth` files (`tests/test_synth_dispatch.py` and `tests/test_synth_state.py`) use process-cached git template fixtures built via `tests/support.py::clone_template_git_repo` and registered via `tests/support.py::register_process_tempdir` (with cache-reset callbacks and lock-ignoring `shutil.copytree`) across the four `synth` suites, and use targeted per-test `@pytest.mark.core` invariants with zero deleted tests. All five files pass per-file `-o addopts=""` and `-o addopts="" -m core --durations=0` checks, `tests/test_tmp_inode_cleanup.py::test_process_tempdir_registry_cleans_and_resets_templates`, an isolated-`TMPDIR` `-m core` pytest subprocess across the four `synth` files (zero leaked `TMPDIR` entries), `python3 -m mypy agent_workflows`, and `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest`. Owner: `31pup-tad57`.
- The six remaining slowest core test files (`tests/test_skill_prune_ownership.py`, `tests/test_tmp_inode_cleanup.py`, `tests/test_rejected_review_recovery.py`, `tests/test_retired_plan_orphan_checks.py` with `tests/support.py::clone_template_git_repo` in `_init_repo`, `tests/test_migrated_review_staleness.py`, and `tests/test_migrated_nogo_clearing.py`) are rebalanced onto targeted per-test `@pytest.mark.core` invariants with zero deleted tests and pass per-file `-o addopts=""` and `-o addopts="" -m core --durations=0` checks. On combined HEAD, `90qik-bah81` passes `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""` zero-deletion verification, `AW_CORE_BUDGET_ENFORCE=0 python3 -m tests.tools.core_measure --out .aw/state/core-tier-after` (`zero_core_full_covered == 0`), `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest -p tests.tools.leaf_probe --leaf-probe-out .aw/state/core-tier-after/leaves-after.json` (0 missing declared leaves), three consecutive bare `python3 -m pytest` runs exiting 0 under 25.0s warm median on an unloaded 12+ CPU host (6 `pytest-xdist` workers and 1-minute load average `<=` CPU count), discharges `- Carrier: 31pup-tad57` to `- Carrier-Evidence:`, and passes `aw suite`, `python3 -m mypy agent_workflows`, `aw check plans`, and `aw check meta`. Owner: `90qik-bah81`.

## Cross-IPD validation

- Orders 01 and 02 declare disjoint `scope_paths` (five test files in `31pup-tad57`; six test files plus optional coverage backstop `tests/test_core_module_coverage.py` in `90qik-bah81`), and Order 02 declares `item_dependencies: executed:31pup-tad57` so whole-Set gates run on combined HEAD. Child `31pup-tad57` validates its five modified test files in isolation (`-o addopts=""` and `-o addopts="" -m core --durations=0`), process tempdir registry cleanup (`tests/test_tmp_inode_cleanup.py::test_process_tempdir_registry_cleans_and_resets_templates`), an isolated-`TMPDIR` `-m core` pytest subprocess across the four `synth` files (zero leaked `TMPDIR` entries), `python3 -m mypy agent_workflows`, and `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest` before Order 02 runs. Owner: `31pup-tad57`.
- Child `90qik-bah81` runs after `executed:31pup-tad57` merges and validates its six modified test files (`-o addopts=""` and `-o addopts="" -m core --durations=0`) plus final combined HEAD across zero-deletion collection parity, `tests.tools.core_measure`, `tests.tools.leaf_probe`, three consecutive bare `python3 -m pytest` runs (`< 25.0s` warm median on an unloaded 12+ CPU host with 6 `pytest-xdist` workers), carrier discharge (`- Carrier-Evidence:`), `aw suite`, `python3 -m mypy agent_workflows`, `aw check plans`, and `aw check meta`. Owner: `90qik-bah81`.

## Deferred / out of scope (with reason)

- Raising `conftest.py`'s 30.00s core wall-time budget or relaxing its enforcement conditions: backlog item `15gez-jaw54` reclaims wall-time headroom below the existing 30.00s ceiling rather than weakening the budget.
  - Carrier-Declined: backlog 15gez-jaw54 explicitly requests auditing, trimming, and rebalancing slow core tests to stay within the existing 30.00s core wall-time budget.
- Removing or demoting deliberate core smoke and selection-guard contracts (`tests/test_core_smoke.py` and `tests/test_core_tier_selection.py`): required core-tier contracts established by executed plan `22bek-doq45`.
  - Carrier-Declined: `tests/test_core_smoke.py` and `tests/test_core_tier_selection.py` are required core-tier smoke and selection-guard contracts from executed plan 22bek-doq45.

## Scope check

- Over-scope: none. This orchestrator owns no source or test edits; its sole declared path is its own plan file, and all test optimization, marker rebalancing, and whole-Set verification are performed by children `31pup-tad57` and `90qik-bah81`.
- Under-scope: none. Every requirement of backlog item `15gez-jaw54` (auditing and trimming or rebalancing the named Kiro and `synth` slow core files plus remaining top slow core suites, reclaiming wall-time headroom below 30.00s, preserving zero deleted tests, and preserving full module and CLI leaf coverage) is owned by a concrete child plan in this Set.

## Required tests / validation

This orchestrator runs no tests directly; each child owns its own validation:

- Child `31pup-tad57`: per-file `-o addopts=""` and `-o addopts="" -m core --durations=0` test runs across `tests/test_kiro_review_session_continuity.py`, `tests/test_synth_freeze_and_reuse.py`, `tests/test_synth_loops_and_synthesis.py`, `tests/test_synth_dispatch.py`, and `tests/test_synth_state.py`, `tests/test_tmp_inode_cleanup.py::test_process_tempdir_registry_cleans_and_resets_templates`, an isolated-`TMPDIR` `-m core` pytest subprocess across the four `synth` test files (0 leaked entries), `python3 -m mypy agent_workflows`, and `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest` with host CPU count and 1-minute load average recorded.
- Child `90qik-bah81`: per-file `-o addopts=""` and `-o addopts="" -m core --durations=0` test runs across `tests/test_skill_prune_ownership.py`, `tests/test_tmp_inode_cleanup.py`, `tests/test_rejected_review_recovery.py`, `tests/test_retired_plan_orphan_checks.py`, `tests/test_migrated_review_staleness.py`, and `tests/test_migrated_nogo_clearing.py`, plus combined-HEAD zero-deletion collection check, `AW_CORE_BUDGET_ENFORCE=0 python3 -m tests.tools.core_measure --out .aw/state/core-tier-after`, `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest -p tests.tools.leaf_probe --leaf-probe-out .aw/state/core-tier-after/leaves-after.json`, host CPU count and 1-minute load average plus three consecutive bare `python3 -m pytest` runs (`< 25.0s` warm median on an unloaded 12+ CPU host with 6 `pytest-xdist` workers), `aw suite`, `python3 -m mypy agent_workflows`, `aw check plans`, and `aw check meta`.

## Open questions

No open questions. Backlog item `15gez-jaw54`, `CONTRIBUTING.md#Core-tier marker authoring`, `conftest.py::pytest_sessionfinish`, and executed Set `corebudget` (`71dum-mag86`) establish all targets, coverage gates, and coordination boundaries.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `aw show 31pup-tad57 --history` output confirming `31pup-tad57` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 31pup-tad57`, or the runner's automated retirement check) that all five validation items of `31pup-tad57` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `aw show 90qik-bah81 --history` output confirming `90qik-bah81` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 90qik-bah81`, or the runner's automated retirement check) that all five validation items of `90qik-bah81` recorded `Result: pass`, including combined-HEAD `tests.tools.core_measure`, `tests.tools.leaf_probe`, three consecutive bare `python3 -m pytest` runs (`< 25.0s` warm median on an unloaded 12+ CPU host with 6 `pytest-xdist` workers), `aw suite`, `python3 -m mypy agent_workflows`, `aw check plans`, and `aw check meta`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 15tat-kum15 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: this orchestrator owns no source or test files; its sole declared path is `.aw/records/plans/pending/20261223-core-tier-00-15tat-kum15-coordinate-set-core-tier-to-reclaim-bare-pytest-wall-time-he.ipd.md`, and all implementation work is performed by children `31pup-tad57` and `90qik-bah81`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs when verifying child completion; never claim un-run checks passed.
4. Commit and push: commit only path-scoped changes via `aw commit 15tat-kum15 -- <paths>`; never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once both children (`31pup-tad57` and `90qik-bah81`) reach a terminal status on disk. When running under a runner (`AW_EXECUTION_ROLE=worker` or an automated Set run), the runner retires `15tat-kum15` to `executed` automatically and a worker must not call `aw ipd finalize`; in a standalone session outside a runner, run `aw ipd finalize 15tat-kum15 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
