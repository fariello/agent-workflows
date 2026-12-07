---
id: 67zox-yed93
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/67zox-yed93.jsonl; use `aw show 67zox-yed93`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate test-suite efficiency, pruning, consolidation, and detection-first speedup

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate plan Set `testeff`, generated from an `/assess testing` audit of `agent-workflows`, to cut routine core-tier runtime from `119.36s` to under `20s` and thorough-tier runtime from `438.78s` to under `120s` on 6 `pytest-xdist` workers without reducing regression or defect detection. This orchestrator implementation plan document (IPD) holds no implementation work: four child plans (`37vah-sat71`, `49sem-geh94`, `23qaj-keg13`, and `80jiy-yox90`) deliver all changes, dual-tree coverage-differential and mutation verification, and whole-Set timing measurements.

```mermaid
flowchart LR
    O1["01 37vah-sat71: Core live-repo leaks & 20s bottleneck"] --> O4["04 80jiy-yox90: Gaps, slow_allowlist & whole-Set verify"]
    O2["02 49sem-geh94: Shared in-process CLI & template git helpers"] --> O3["03 23qaj-keg13: Retire/consolidate cutover & sleep tests"]
    O2 --> O4
    O3 --> O4
```

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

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
| 01 | `37vah-sat71` | `20261206-testeff-01-37vah-sat71-eliminate-core-tier-live-repo-leaks-and-20s-bottlenecks.ipd.md` | Tightens the `repo_root=None` fallback in `agent_workflows/attention.py::render_table`, eliminates core-tier live-repository scans across six test files (`tests/test_attention_priority_blocker.py`, `tests/test_json_and_exitcodes.py`, `tests/test_ipd_lint.py`, `tests/test_ipd_schema.py`, `tests/test_local_leaks.py`, and `tests/test_runner_shared.py`), and removes the 20.25s `tests/test_runner_shared.py` core bottleneck. | none |
| 02 | `49sem-geh94` | `20261206-testeff-02-49sem-geh94-add-shared-in-process-cli-and-template-git-repo-helpers-and.ipd.md` | Exports shared `tests/support.py::run_cli_inproc` and `tests/support.py::clone_template_git_repo` helpers (re-exporting `run_cli_inproc` from `tests/conformance_matrix.py`) and migrates six subprocess-heavy command-line interface (CLI) and git-init test files with `tools/mutation_probe.py` checks. | none |
| 03 | `23qaj-keg13` | `20261206-testeff-03-23qaj-keg13-retire-and-consolidate-redundant-cutover-migration-tests-and.ipd.md` | Runs dual-tree (`agent_workflows/` and `tools/migrations/`) coverage-differential and `tools/mutation_probe.py` verification across the 30-file `tests/test_cutover_*.py`, `tests/test_m0001_*.py`, and `tests/test_legacy_finalize.py` cluster, retires zero-exclusive-reach duplicates, consolidates overlapping scenarios onto Order 02's helpers, and replaces non-contract `time.sleep()` delays across five sleep-heavy test files. | 02 |
| 04 | `80jiy-yox90` | `20261206-testeff-04-80jiy-yox90-close-unreferenced-module-detection-gaps-prune-slow-allowlis.ipd.md` | Adds direct behavioral detection coverage for `agent_workflows/_cli_vocab.py`, `agent_workflows/_lazy.py`, and `agent_workflows/run_analytics_attempts.py`, prunes stale and sub-2s entries from `tests/slow_allowlist.txt`, and measures whole-Set routine, thorough, typecheck, and conformance results. | 01, 02, 03 |

## Completion criteria (the whole Set is done only when)

- Routine core-tier suite (`python3 -m pytest`) passes with 0 failures in under 20s wall time on an unloaded host with 12 or more CPUs / 6 workers (down from 119.36s; noting the host CPU/load line if `conftest.py::pytest_sessionfinish` suppresses budget enforcement). Owner: `80jiy-yox90`.
- Thorough suite (`make test-all`) passes with 0 failures in under 120s wall time on 6 workers (down from 438.78s), or records the measured timing and opens a tracked Wave 2 backlog item via `aw backlog new` naming the remaining top slow files if thorough wall time remains above 120s. Owner: `80jiy-yox90`.
- Every subprocess-to-in-process migration in Order 02 (`49sem-geh94`) is backed by `tools/mutation_probe.py` `"verdict": "killed"` evidence, and every test retirement or consolidation in Order 03 (`23qaj-keg13`) is backed by dual-tree (`agent_workflows` and `tools/migrations`, whole-suite and `core`-tier) coverage-differential evidence plus dual-tree `tools/mutation_probe.py` `"verdict": "killed"` evidence showing zero lost defect detection. Owner: `49sem-geh94`, `23qaj-keg13`.
- Previously unreferenced modules (`agent_workflows/_cli_vocab.py`, `agent_workflows/_lazy.py`, `agent_workflows/run_analytics_attempts.py`) have verified behavioral detection coverage (`pytestmark = pytest.mark.core`), and `tests/slow_allowlist.txt` contains zero non-existent or consistently sub-2s node IDs with `0 unlisted slow tests` in `make test-all`'s `SLOW TESTS REPORT`. Owner: `80jiy-yox90`.

## Cross-IPD validation

- Whole-Set routine (`python3 -m pytest`), thorough (`make test-all`), typecheck (`python3 -m mypy agent_workflows`), and conformance (`aw check`) validation runs on the combined post-merge HEAD after Orders 01, 02, and 03 (`37vah-sat71`, `49sem-geh94`, and `23qaj-keg13`) execute are performed by `80jiy-yox90` (Order 04).
- Per-plan routine core-tier (`python3 -m pytest`) and `python3 -m mypy agent_workflows` regression checks are performed individually by `37vah-sat71` (Order 01 `V-04`), `49sem-geh94` (Order 02 `V-05`), and `23qaj-keg13` (Order 03 `V-02`) before `80jiy-yox90` runs whole-Set verification.

## Deferred / out of scope (with reason)

- Broad conversion of remaining git-subprocess and Python CLI subprocess test files outside the top offenders named in Orders 02 and 03 (`49sem-geh94` and `23qaj-keg13`): Remediation Risk Medium-High (Complexity / Scope) for a single Set; once `tests/support.py` exposes `run_cli_inproc` and `clone_template_git_repo` (Order 02), Order 04 (`80jiy-yox90` `E-04`) evaluates post-Set thorough wall time and files a tracked Wave 2 backlog item via `aw backlog new` if `make test-all` remains above 120s.
  - Carrier: 82tac-foz42
- Changing the `conftest.py::pytest_xdist_auto_num_workers` worker cap (`max(4, cpus // 2)` when `cpus > 4`, `max(1, cpus)` when `cpus <= 4`): Remediation Risk Medium-High (Reliability on shared multi-agent hosts); speeding up individual tests fixes CPU and wall time simultaneously without overloading concurrent runners.
  - Carrier-Declined: intentionally declined to protect shared multi-agent hosts from CPU contention; speeding up individual tests reduces CPU and wall time without raising worker concurrency

## Scope check

- Over-scope: none. Every finding maps directly to the `/assess testing` audit findings and measured baseline timings recorded in the four tracked child plans (`37vah-sat71`, `49sem-geh94`, `23qaj-keg13`, and `80jiy-yox90`; raw profiler output was captured in the untracked local run directory `.aw/workflow-artifacts/assess-testing/20261206-130400/`, which is gitignored under `.aw/workflow-artifacts/`).
- Under-scope: none for this first efficiency wave; secondary test-file sweeps are explicitly deferred above and carried by `82tac-foz42` (filed by `80jiy-yox90` `E-04`).

## Required tests / validation

This orchestrator plan runs no tests itself. Child plan `80jiy-yox90` (Order 04) performs the whole-Set routine (`python3 -m pytest`), thorough (`make test-all`), typecheck (`python3 -m mypy agent_workflows`), and conformance (`aw check`) measurements after `37vah-sat71`, `49sem-geh94`, and `23qaj-keg13` have executed.

## Open questions

### OQ-01: Target thorough-suite wall-time ceiling

- Blocking: no
- Status: resolved
- Owner: `80jiy-yox90`
- Resolution or deferral rationale: Target under 120s wall time on 6 workers (a >3.6x speedup from 438.78s) and under 20s for the routine core tier (a ~6x speedup from 119.36s). If Order 04 (`80jiy-yox90`) measures above 120s after Orders 01-03 complete cleanly, Order 04 records the measured timing and opens a tracked Wave 2 backlog item via `aw backlog new` naming the remaining top slow files rather than weakening any detection check.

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

Human review and explicit approval (`aw ipd set approved 67zox-yed93 --by-human --message ...`) are required before execution. This plan is an assessment proposal and is not auto-run.

Execution contract:
- Open questions: all resolved (`OQ-01`).
- Scope fence: declared `scope_paths` is `none`. This orchestrator edits no code or test files; all implementation and verification edits are owned by children `37vah-sat71`, `49sem-geh94`, `23qaj-keg13`, and `80jiy-yox90`.
- Honesty rule: in standalone manual retirement, you MUST paste actual `aw show <id6>` output for `V-01`..`V-04`; never mark a child confirmed without inspecting its metadata and `.aw/records/plans/executed/` path.
- Commit and push: orchestrator retirement commits only the orchestrator plan and its metadata log through `aw ipd finalize` (or runner auto-retirement) and never pushes without explicit human instruction.
- Lifecycle transition: retirement to `executed` is required once all four children (`37vah-sat71`, `49sem-geh94`, `23qaj-keg13`, and `80jiy-yox90`) reach `executed` on disk. When running under a runner (`aw oc run` / `aw agy run`, `AW_EXECUTION_ROLE=worker`), the runner automatically retires this orchestrator after verifying `aw ipd coverage 67zox-yed93` (spending no agent turn) and workers MUST NOT call `aw ipd finalize`; in a standalone manual session after all four children reach `executed`, finalize via `aw ipd finalize 67zox-yed93 --actor <agent/model> --summary "<summary>"` (never hand-run `git mv` to `executed/`).
