---
id: 67zox-yed93
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/67zox-yed93.jsonl; use `aw show 67zox-yed93`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate test-suite efficiency, pruning, consolidation, and detection-first speedup

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate Set `testeff`, generated from an `/assess testing` audit of `agent-workflows`, to cut routine core-tier runtime from `119.36s` to under `20s` and thorough-tier runtime from `438.78s` to under `120s` on 6 workers without reducing regression or defect detection. This orchestrator holds no implementation work: four child plans deliver all changes, coverage-diff and mutation verification, and whole-Set timing measurements.

```mermaid
flowchart LR
    O1["01 37vah-sat71: Core live-repo leaks & 20s bottleneck"] --> O4["04 80jiy-yox90: Gaps, slow_allowlist & whole-Set verify"]
    O2["02 49sem-geh94: Shared in-proc CLI & template git helpers"] --> O3["03 23qaj-keg13: Retire/consolidate cutover & sleep tests"]
    O2 --> O4
    O3 --> O4
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Confirm child plan execution

- [ ] E-01 CONFIRM 37vah-sat71 REACHED executed
  - Depends on: none
  - Expected outcome: Child plan `37vah-sat71` (Order 01) is in `.aw/records/plans/executed/` with metadata status `executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM 49sem-geh94 REACHED executed
  - Depends on: none
  - Expected outcome: Child plan `49sem-geh94` (Order 02) is in `.aw/records/plans/executed/` with metadata status `executed`.
  - Execution state: pending

- [ ] E-03 CONFIRM 23qaj-keg13 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child plan `23qaj-keg13` (Order 03) is in `.aw/records/plans/executed/` with metadata status `executed`.
  - Execution state: pending

- [ ] E-04 CONFIRM 80jiy-yox90 REACHED executed
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Child plan `80jiy-yox90` (Order 04) is in `.aw/records/plans/executed/` with metadata status `executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `37vah-sat71` | `20261206-testeff-01-37vah-sat71-eliminate-core-tier-live-repo-leaks-and-20s-bottlenecks.ipd.md` | Fixes core-tier live-repo scans (`attention.render_table` fallback, `test_json_and_exitcodes.py`, `test_ipd_lint.py`, `test_ipd_schema.py`, `test_local_leaks.py`) and the 20.25s `test_runner_shared.py` core test. | none |
| 02 | `49sem-geh94` | `20261206-testeff-02-49sem-geh94-add-shared-in-process-cli-and-template-git-repo-helpers-and.ipd.md` | Adds shared `run_cli_inproc` and `clone_template_git_repo` helpers to `tests/support.py` and migrates top subprocess-heavy CLI and git-init test files with mutation-probe checks. | none |
| 03 | `23qaj-keg13` | `20261206-testeff-03-23qaj-keg13-retire-and-consolidate-redundant-cutover-migration-tests-and.ipd.md` | Runs coverage-diff and mutation verification across the 30-file `test_cutover_*`/`test_m0001_*`/`test_legacy_finalize.py` cluster, retires zero-exclusive-reach duplicates, consolidates overlapping scenarios, and replaces non-contract `time.sleep()` delays. | 02 |
| 04 | `80jiy-yox90` | `20261206-testeff-04-80jiy-yox90-close-unreferenced-module-detection-gaps-prune-slow-allowlis.ipd.md` | Verifies detection coverage for `_cli_vocab.py`, `_lazy.py`, and `run_analytics_attempts.py`, prunes resolved entries from `tests/slow_allowlist.txt`, and measures whole-Set routine and thorough runtimes. | 01, 02, 03 |

## Completion criteria (the whole Set is done only when)

- Routine core-tier suite (`python3 -m pytest`) passes with 0 failures in under 20s wall time on 6 workers (down from 119.36s). Owner: `80jiy-yox90`.
- Thorough suite (`make test-all`) passes with 0 failures in under 120s wall time on 6 workers (down from 438.78s) or documents exact remaining structural floor if a specific subprocess boundary keeps it slightly above 120s. Owner: `80jiy-yox90`.
- Every test retirement, consolidation, and subprocess-to-inproc conversion is backed by `tools/replay_coverage_diff.py` or `tools/mutation_probe.py` evidence showing zero lost defect detection. Owner: `49sem-geh94`, `23qaj-keg13`.
- Previously unreferenced modules (`agent_workflows/_cli_vocab.py`, `agent_workflows/_lazy.py`, `agent_workflows/run_analytics_attempts.py`) have verified behavioral detection coverage, and `tests/slow_allowlist.txt` is pruned to current >2s tests only. Owner: `80jiy-yox90`.

## Cross-IPD validation

- Whole-Set routine (`python3 -m pytest`) and thorough (`make test-all`) validation runs on the combined post-merge HEAD, plus `python3 -m mypy agent_workflows` and `aw check` conformance checks, are performed by `80jiy-yox90` (Order 04).
- Core-tier timing regression check after Order 01 and Order 02 merge is performed by `80jiy-yox90` (Order 04).

## Deferred / out of scope (with reason)

- Broad conversion of all remaining 300+ `git`-using and 65 `sys.executable`-using test files outside the top offenders named in Orders 02 and 03: Remediation Risk Medium-High (Complexity / Scope) for a single Set; once `tests/support.py` exposes `run_cli_inproc` and `clone_template_git_repo` (Order 02), a follow-up sweep can migrate remaining files if thorough wall time remains above 120s.
- Changing the `conftest.py::pytest_xdist_auto_num_workers` `cpus // 2` worker cap: Remediation Risk Medium-High (Reliability on shared multi-agent hosts); speeding up individual tests fixes CPU and wall time simultaneously without overloading concurrent runners.

## Scope check

- Over-scope: none. Every finding maps directly to measured `/assess testing` evidence recorded in `.aw/workflow-artifacts/assess-testing/20261206-130400/`.
- Under-scope: none for this first efficiency wave; secondary test-file sweeps are explicitly deferred above.

## Required tests / validation

This orchestrator plan runs no tests itself. Child plan `80jiy-yox90` (Order 04) performs the whole-Set routine (`python3 -m pytest`), thorough (`make test-all`), and typecheck (`python3 -m mypy agent_workflows`) measurements after `37vah-sat71`, `49sem-geh94`, and `23qaj-keg13` have executed.

## Open questions

### OQ-01: Target thorough-suite wall-time ceiling

- Blocking: no
- Status: resolved
- Owner: `80jiy-yox90`
- Resolution or deferral rationale: Target under 120s wall time on 6 workers (a >3.6x speedup from 438.78s) and under 20s for the routine core tier (a ~6x speedup from 119.36s). If Order 04 measures between 120s and 180s after Orders 01-03 complete cleanly, Order 04 records the measured timing and opens a follow-up backlog item for a second migration wave rather than weakening any detection check.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste `aw show 37vah-sat71` output showing status `executed` and path under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste `aw show 49sem-geh94` output showing status `executed` and path under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste `aw show 23qaj-keg13` output showing status `executed` and path under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste `aw show 80jiy-yox90` output showing status `executed` and path under `.aw/records/plans/executed/`, confirming whole-Set measurements passed.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 67zox-yed93 --by-human --message ...`) are required before execution. This plan is an assessment proposal and is not auto-run. When every child in Set `testeff` reaches `executed`, the runner retires this orchestrator automatically after verifying coverage.
