---
id: 23qaj-keg13
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/23qaj-keg13.jsonl; use `aw show 23qaj-keg13`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Retire and consolidate redundant cutover migration tests and remove non-contract sleeps

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Reduce both routine core-tier and thorough-tier test bloat and wall time by running dual-tree (`agent_workflows` plus `tools/migrations`) coverage-differential and mutation verification on the 30-file (`25,876`-line; 28 of 30 marked `core`) `test_cutover_*` / `test_m0001_*` / `test_legacy_finalize.py` migration cluster, retiring zero-exclusive-reach duplicates, consolidating overlapping scenarios onto `tests/support.py::clone_template_git_repo` and `tests/support.py::run_cli_inproc` (delivered by Order 02, `49sem-geh94`), and replacing genuinely non-contract fixed `time.sleep()` delays across five sleep-heavy test files while keeping real timeout, signal, and watchdog physics intact. This implementation plan document (IPD) is Order 03 of plan Set `testeff` (orchestrated by `67zox-yed93`), depends on `executed:49sem-geh94`, and feeds Order 04 (`80jiy-yox90`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coverage-verified retirement and consolidation of cutover/migration tests

- [ ] E-01 Measure per-file exclusive vs. shared production-line coverage across the 30 candidate files (`15` `tests/test_cutover_*.py`, `14` `tests/test_m0001_*.py`, and `tests/test_legacy_finalize.py`) using `coverage` with `dynamic_context = test_function`, `parallel = true`, `patch = subprocess`, and `source = agent_workflows, tools/migrations` (both trees; do NOT rely solely on `tools/replay_coverage_diff.py` unmodified because `tools/replay_coverage_diff.py::_make_rc_content` hardcodes `source = agent_workflows` and excludes `tools/migrations/`, which all 14 `test_m0001_*.py` files exercise, and `replay_coverage_diff.py diff` only replays already-deleted files from `<commit>^`). Record both whole-suite exclusive reach and core-tier-only exclusive reach for the 28 `core`-marked files, classifying each file or test into (a) zero exclusive reach in both trees and tiers (safe retirement candidate), (b) overlapping setup/scenarios (consolidation candidate), or (c) unique migration/cutover invariant (keep or fold into a consolidated scenario).
  - Depends on: none
  - Expected outcome: A deterministic classification table recorded in execution notes listing exclusive lines reached in `agent_workflows/` and `tools/migrations/` (whole-suite and core-tier) for every candidate file.
  - Execution state: pending

- [ ] E-02 Based strictly on E-01's classification table, retire zero-exclusive-reach duplicate tests from `tests/test_cutover_*.py`, `tests/test_m0001_*.py`, and `tests/test_legacy_finalize.py` and consolidate overlapping multi-file migration/cutover tests onto shared scenario fixtures using `tests/support.py::clone_template_git_repo` and `tests/support.py::run_cli_inproc` (from `49sem-geh94`). Name any newly created consolidated file to match the declared `scope_paths` globs (`tests/test_cutover_*.py` or `tests/test_m0001_*.py`), preserve `pytestmark = pytest.mark.core` on surviving core invariants, and preserve every unique production-line invariant in both `agent_workflows/` and `tools/migrations/`.
  - Depends on: E-01
  - Expected outcome: Material reduction in test count, line count, and wall time across the 30-file cluster with zero loss of exclusive production-code reach in either `agent_workflows/` or `tools/migrations/` and zero loss of core-tier invariant coverage.
  - Execution state: pending

- [ ] E-03 Verify defect-detection preservation after E-02 by running `python3 tools/mutation_probe.py <path.py>::<qualname> --op <op> --format json -- <pytest_args>` on at least two representative production functions whose tests were retired or consolidated: one post-cutover function under `agent_workflows/` and one migration `0001` function under `tools/migrations/`.
  - Depends on: E-02
  - Expected outcome: All mutation probes report `"verdict": "killed"` on the surviving/consolidated test selection.
  - Execution state: pending

### Task group 2: Replace genuinely non-contract `time.sleep()` waits

- [ ] E-04 Audit every `time.sleep()` call in the five target files (`tests/test_suite_slot_lock.py` 12 calls, `tests/test_stall_progress_agy.py` 6 calls, `tests/test_turn_bounds.py` 6 calls, `tests/test_ipd_lifecycle_cli.py` 13 sleep references, `tests/test_notify_cli.py` 4 calls) and classify each into (a) killed child-process dummy sleepers (`Popen(... time.sleep(10|60))`), (b) already-injected `fake_sleep`/`_handshake_sleep` test doubles, (c) real-timeout or lock-physics waits, or (d) replaceable fixed sleeps or oversized polling intervals (such as `tests/test_notify_cli.py` post-`SIGTERM` `0.1s` sleeps, `tests/test_stall_progress_agy.py` `0.05s` poller sleeps replaceable via `threading.Event` callback + shorter interval, `tests/test_suite_slot_lock.py` fixed `0.15s`/`hold_duration` waits, and `tests/test_turn_bounds.py` oversized `0.2s` timer waits). Replace or tighten ONLY category (d) waits while keeping categories (a), (b), and real watchdog/lock/signal physics tests intact.
  - Depends on: none
  - Expected outcome: All five files pass deterministically with reduced wall-clock time, fewer fixed non-contract waits, and zero weakened signal, lock-holder, or timeout-physics tests.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `tools/replay_coverage_diff.py` traces `source = agent_workflows` only (`_make_rc_content`) and its `diff` subcommand replays already-deleted tests from `<commit>^`; pre-retirement classification of `tests/test_m0001_*.py` (14 files exercising `tools/migrations/`) MUST trace BOTH `agent_workflows` and `tools/migrations` with `dynamic_context = test_function`.
- 28 of the 30 cutover/migration files (`15/15` `test_cutover_*.py` and `13/14` `test_m0001_*.py`, 23,937 lines) carry `pytestmark = pytest.mark.core`; retiring a `core` test requires checking core-tier coverage as well as whole-suite coverage.
- `tools/mutation_probe.py` runs worktree-isolated mutation probes against any `.py` production target (`agent_workflows/*.py` and `tools/migrations/*.py`) via `<path.py>::<qualname> --op <op> --format json -- <pytest_args>` and reports `"verdict": "killed"` vs. `"survived"`.
- Detection-first principle (`.aw/system/workflows/assess/lenses/testing.md`): one stronger consolidated test that detects the same regressions as five narrower tests is preferred over five separate test setups.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, or source-reading assertions.
- Depends on `executed:49sem-geh94` (Order 02) so consolidated migration tests can reuse `tests/support.py::run_cli_inproc` and `tests/support.py::clone_template_git_repo`.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-04 | High | Medium | QA / Software Engineer | 30 files (`15` `test_cutover_*.py`, `14` `test_m0001_*.py`, `1` `test_legacy_finalize.py`) totaling 25,876 lines (28 of 30 marked `core`) test metadata-v2 cutover and migration `0001` behaviors across `agent_workflows/` and `tools/migrations/` with heavy duplication and repeated git-repository bootstrapping. |
| F-05 | Medium | Low | Performance / QA | Five sleep-heavy test files (`tests/test_suite_slot_lock.py` 12, `tests/test_stall_progress_agy.py` 6, `tests/test_turn_bounds.py` 6, `tests/test_ipd_lifecycle_cli.py` 13, `tests/test_notify_cli.py` 4) mix genuine killed child-process dummies and injected `fake_sleep` doubles with replaceable fixed `time.sleep()` waits and oversized polling/timer delays. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["E-01: Dual-tree coverage (agent_workflows + tools/migrations, whole-suite & core)"] --> B{"Exclusive lines?"}
    B -->|"0 in both trees & tiers"| C["E-02(a): Retire duplicate test"]
    B -->|"Overlapping setup"| D["E-02(b): Consolidate onto support.clone_template_git_repo + run_cli_inproc"]
    B -->|"Unique invariant"| E["E-02(c): Keep or fold into consolidated scenario"]
    C --> F["E-03: tools/mutation_probe.py on agent_workflows + tools/migrations (verdict: killed)"]
    D --> F
    E --> F
```

1. **Dual-tree coverage-differential classification (Remediation Risk: Low):** Measure exclusive vs. shared production-line reach across BOTH `agent_workflows` and `tools/migrations` (whole-suite and `core`-tier) for all 30 candidate files before deleting or merging any test.
2. **Evidence-backed retirement and consolidation (Remediation Risk: Medium):** Delete only tests with zero exclusive reach in both trees and tiers (or fold isolated assertions into surviving consolidated scenarios), and collapse repetitive cutover/migration files into compact multi-step scenario tests named `tests/test_cutover_*.py` / `tests/test_m0001_*.py` backed by `tests/support.py::clone_template_git_repo` and `tests/support.py::run_cli_inproc`.
3. **Dual-tree mutation proof (Remediation Risk: Low):** Run `tools/mutation_probe.py` on at least two representative production targets (one under `agent_workflows/`, one under `tools/migrations/`) to prove the reduced suite still detects injected faults (`"verdict": "killed"`).
4. **Surgical sleep replacement (Remediation Risk: Low):** Audit all sleep sites across the 5 target files, replace/tighten only genuinely non-contract fixed sleeps and oversized polling delays (using `threading.Event`, `waitpid`/readiness polling, or tighter timer bounds), and preserve killed child-process dummies, injected `fake_sleep` mocks, and real timeout/lock physics tests.

## Deferred / out of scope (with reason)

- Deleting `tools/migrations/` or `agent_workflows/migrations/` production code itself: out of scope for `/assess testing`; external repositories may still migrate to metadata-v2, so production migration code and genuine migration invariants must remain intact.
  - Carrier-Declined: external repositories may still migrate to metadata-v2; production migration code under tools/migrations/ and agent_workflows/migrations/ is intentionally retained
- Pruning `tests/slow_allowlist.txt` and whole-Set timing measurement: owned by Set `testeff` Order 04 (`80jiy-yox90`), coordinated by orchestrator `67zox-yed93`.
  - Carrier: 80jiy-yox90

## Scope check

- Over-scope: none. Strictly scoped to the 8 declared `scope_paths` (2 globs covering the 29 `test_cutover_*.py` and `test_m0001_*.py` files plus `tests/test_legacy_finalize.py` and the 5 sleep-heavy files = 35 files total).
- Under-scope: none; dual-tree coverage classification (`agent_workflows` + `tools/migrations`) and dual-tree mutation verification (`tools/mutation_probe.py`) are built into `E-01`..`E-03`.

## Required tests / validation

- Before/after test counts, line counts, and `python3 -m pytest -m ""` timings for the cutover/migration cluster and the 5 sleep-heavy files.
- Two `tools/mutation_probe.py` outputs (one `agent_workflows/` target, one `tools/migrations/` target) showing `"verdict": "killed"`.
- Bare `python3 -m pytest` (core tier) and `python3 -m mypy agent_workflows` passing with 0 failures/issues.

## Spec / documentation sync

N/A: test retirement, consolidation, and synchronization improvements only; no production CLI, schema, or user-facing documentation changes.

## Open questions

### OQ-01: Must one-time migration `0001` tests keep end-to-end coverage for external repos still upgrading?

- Blocking: no
- Status: resolved
- Owner: `23qaj-keg13`
- Resolution or deferral rationale: Yes. Keep end-to-end migration `0001` regression detection across both `agent_workflows/migrations/` and `tools/migrations/` via compact consolidated scenario tests covering every exclusive branch, and retire only tests whose assertions are duplicated by surviving post-cutover or consolidated migration tests.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste the dual-tree coverage-differential summary table for all 30 cutover/migration files showing exclusive vs. shared line reach in BOTH `agent_workflows/` and `tools/migrations/` (whole-suite and `core`-tier) and the resulting keep/consolidate/retire classification for each file.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste before and after file counts, test counts, line counts, and `python3 -m pytest -m ""` timings across the cutover/migration cluster confirming 0 failures, net reduction in test count/lines/wall time, and zero lost exclusive production-line reach in `agent_workflows/` or `tools/migrations/`, plus bare `python3 -m pytest` passing with 0 failures and `python3 -m mypy agent_workflows` reporting 0 issues.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste actual `python3 tools/mutation_probe.py <path.py>::<qualname> --op <op> --format json -- <pytest_args>` outputs for at least two representative production targets (one under `agent_workflows/` and one under `tools/migrations/`) confirming `"verdict": "killed"` on the surviving/consolidated test selection.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste (1) the per-file sleep classification summary (killed child-process dummies vs. injected mocks vs. real-timeout physics vs. replaced fixed waits) and (2) before and after `python3 -m pytest -m "" tests/test_suite_slot_lock.py tests/test_stall_progress_agy.py tests/test_turn_bounds.py tests/test_ipd_lifecycle_cli.py tests/test_notify_cli.py` timings and fixed non-contract wait counts showing 0 failures and reduced wall time without weakening real signal, lock-holder, or timeout-physics tests.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 23qaj-keg13 --by-human --message ...`) are required before execution.

Execution contract:
- Open questions: all resolved (`OQ-01`).
- Scope fence: declared `scope_paths` are `tests/test_cutover_*.py`, `tests/test_m0001_*.py`, `tests/test_legacy_finalize.py`, `tests/test_suite_slot_lock.py`, `tests/test_stall_progress_agy.py`, `tests/test_turn_bounds.py`, `tests/test_ipd_lifecycle_cli.py`, and `tests/test_notify_cli.py`. Any out-of-scope edit must be justified at finalize with `--scope-reason`; any declared path left unmodified must be acknowledged with `--scope-ack`.
- Honesty rule: you MUST paste the actual runner output for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
- Commit and push: work in an isolated git worktree under `.aw/worktrees/` after `49sem-geh94` merges, commit only your own modified paths through `aw commit 23qaj-keg13 -- <paths>` (verify `git diff --cached --name-only` when troubleshooting), and never push without explicit human instruction.
- Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker MUST NOT call it; in a standalone session, run `aw ipd finalize 23qaj-keg13 --actor <agent/model> --summary "<summary>"` (never hand-run `git mv` to `executed/`).
