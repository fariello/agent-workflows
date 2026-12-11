---
id: 69xih-roh83
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/69xih-roh83.jsonl; use `aw show 69xih-roh83`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Rebalance remaining core-tier composition and isolate live-repo core scans under coverage gates

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Bring bare `python3 -m pytest` (the core test tier budgeted at 30.00s on 12 or more CPUs / 6 `pytest-xdist` workers) under a 25.0s warm median without deleting any test or losing coverage of any first-party module or declared `aw` command leaf. This Implementation Plan Document (IPD) is Order 03 of plan Set `corebudget` (orchestrated by `71dum-mag86`), implementing open backlog item `90kuc-tit99` after Orders 01 (`85suh-gof99`) and 02 (`59daw-jif56`) merge and feeding Order 04 (`47fes-tid84`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Measure post-Order-01/02 baseline and isolate live-repo scans

- [ ] E-01 After Orders 01 (`85suh-gof99`) and 02 (`59daw-jif56`) have merged into combined HEAD, capture the post-Order-01/02 baseline across four measurements: (1) total collected tests via `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""`; (2) per-file core worker-seconds via `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest --durations=0 --durations-min=0.05` ranked descending; (3) baseline core vs. thorough first-party module coverage via `python3 -m tests.tools.core_measure --out .aw/state/corebudget-baseline`; and (4) baseline core declared command leaves via `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest -p tests.tools.leaf_probe --leaf-probe-out .aw/state/corebudget-baseline/leaves-before.json`.
  - Depends on: none
  - Expected outcome: Baseline total test count, ranked slow core file table, baseline `zero_core_full_covered` module list, and baseline driven `aw` command leaf set are recorded on disk under `.aw/state/corebudget-baseline/` (gitignored scratch) and pasted in `V-01`.
  - Execution state: pending

- [ ] E-02 Audit all remaining `core`-marked tests that read or scan the live repository (`REPO_ROOT`, `.aw/records/`, or `.aw/state/index.db`) and add `@pytest.mark.livecorpus` to live-repository corpus scans still executing in bare core runs, specifically including `tests/test_staleness_and_research_perf.py::test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads` (1.78s in core at authoring) and `tests/test_artifact_meta_body_cache.py::test_live_repo_warm_batch_queries`, plus any additional live-repo scans surfaced in `E-01`'s ranked table. Confirm every newly marked test continues to run and pass under `python3 -m pytest -m ""`.
  - Depends on: E-01
  - Expected outcome: Zero unmarked live-repository corpus scans remain in the bare core tier, while every marked test still executes and passes in `make test-all` and explicit `-m ""` runs.
  - Execution state: pending

### Task group 2: Rebalance remaining core-tier composition under strict coverage gates

- [ ] E-03 Using `E-01`'s ranked worker-seconds table, rebalance the remaining heavy integration, migration, companion, runner, notify/CLI, and reader/meta test modules listed in `## Proposed changes` item 3 (plus any other top remaining core modules from `E-01`) by converting blanket module-level `pytestmark = pytest.mark.core` into targeted per-test `@pytest.mark.core` on fast behavioral invariants (or thorough-only where fast core tests already cover the module and command leaves). Delete zero tests and skip zero tests; keep total `-m ""` collected test count equal to or greater than `E-01`'s baseline. Stop once bare `python3 -m pytest` (with budget enforcement enabled, without `AW_CORE_BUDGET_ENFORCE=0`) runs under 25.0s warm median on 6 workers.
  - Depends on: E-02
  - Expected outcome: Bare `python3 -m pytest` exits 0 under `conftest.py`'s 30.00s budget with warm median wall time `< 25.0s` on 6 workers (on an unloaded >= 12-CPU host), and `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""` reports the exact same (or greater) total test count as `E-01`.
  - Execution state: pending

- [ ] E-04 Run the post-rebalance coverage and leaf gates: `python3 -m tests.tools.core_measure --out .aw/state/corebudget-after` and `python3 -m pytest -p tests.tools.leaf_probe --leaf-probe-out .aw/state/corebudget-after/leaves-after.json`. If any first-party module under `agent_workflows/` covered by the thorough tier dropped to 0% in core (`zero_core_full_covered > 0`), or any declared `aw` command leaf driven in `E-01` became missing in core, either restore a fast (< 0.1s) `@pytest.mark.core` invariant on an existing test or add a compact, fast pure-unit behavioral test (`pytestmark = pytest.mark.core`, zero AST/source-reading assertions per `GUIDING_PRINCIPLES.md` P16) in `tests/test_core_module_coverage.py`. Re-run both gates and bare `python3 -m pytest` until `zero_core_full_covered == 0`, 0 newly missing leaves remain, and bare `python3 -m pytest` exits 0 under 25.0s warm median.
  - Depends on: E-03
  - Expected outcome: Every first-party module under `agent_workflows/` covered by the thorough tier retains non-zero coverage in core (`zero_core_full_covered == 0`), 0 declared `aw` command leaves regress from `E-01`'s core baseline, bare `python3 -m pytest` exits 0 in `< 25.0s` warm median, and `python3 -m mypy agent_workflows` exits 0 with 0 issues.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Executed plan `22bek-doq45` established the core-tier contract (originally 744 tests in 27.13s median on 6 workers): bare `python3 -m pytest` must complete under `conftest.py`'s 30.00s wall-time budget (leaving headroom for future additions, targeting `< 25.0s` warm median), execute every first-party `agent_workflows/` module covered by the thorough tier (`python3 -m tests.tools.core_measure`), drive every declared `aw` command leaf (`python3 -m pytest -p tests.tools.leaf_probe`), and delete zero tests.
- Between 2026-10-16 and 2026-12-11, blanket module-level `pytestmark = pytest.mark.core` spread to 229 modules (plus 53 method/class-marked files = 282 files, 4,717 core tests, 358.60 worker-seconds across >= 0.05s phases, 80.03s to 105.67s wall time on 6 workers). Orders 01 (`85suh-gof99`) and 02 (`59daw-jif56`) remove ~110 worker-seconds across the top 14 files, leaving ~248 worker-seconds across remaining core files that must be rebalanced in this plan to reach under 25.0s (~120 to 140 worker-seconds total).
- `tests/test_staleness_and_research_perf.py::test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads` (1.78s) and `tests/test_artifact_meta_body_cache.py::test_live_repo_warm_batch_queries` are module-level `core` tests reading the live repository without `@pytest.mark.livecorpus`.
- `tests/test_core_module_coverage.py` is the repository's existing fast unit-coverage module (25 tests, `pytestmark = pytest.mark.core`) for guaranteeing non-zero core coverage of first-party `agent_workflows/` modules without running heavy integration harnesses in core.
- `tests/test_*.py` is declared in `scope_paths` (matching `22bek-doq45`'s precedent for cross-suite `core` marker rebalancing) because exact rebalanced modules depend on `E-01`'s measured post-Order-01/02 duration profile and coverage gates; zero tests may be deleted.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, or source-reading assertions.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | Blocker | Low | Performance / QA | Even after Orders 01 (`85suh-gof99`) and 02 (`59daw-jif56`) remove ~110 worker-seconds across the 14 heaviest core files, ~248 worker-seconds remain across ~268 core-marked modules (including 21 `test_cutover_*`/`test_m0001_*` migration files, companion/home integration suites, and heavy runner/CLI/reader suites), leaving bare `python3 -m pytest` above the 30.00s ceiling without systematic composition rebalancing. |
| F-02 | Medium | Low | Performance / QA | Two module-level `core` tests (`tests/test_staleness_and_research_perf.py::test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads` at 1.78s and `tests/test_artifact_meta_body_cache.py::test_live_repo_warm_batch_queries`) scan the live repository without `@pytest.mark.livecorpus`. |
| F-03 | High | Medium | QA | Demoting `core` markers without running `tests.tools.core_measure` and `tests.tools.leaf_probe` could silently drop a first-party module to 0% core coverage or leave a declared `aw` command leaf uncovered by the routine merge gate. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Capture baseline count, per-file durations, core_measure, leaf_probe"] --> E2["E-02: Mark remaining live-repo core scans @pytest.mark.livecorpus"]
    E2 --> E3["E-03: Rebalance heavy core modules to per-test @pytest.mark.core until bare pytest < 25s"]
    E3 --> E4["E-04: Run core_measure + leaf_probe gates"]
    E4 --> G{"Any module at 0% core or leaf lost?"}
    G -->|Yes| Fix["Restore fast @core mark or add fast unit test in test_core_module_coverage.py"]
    Fix --> E4
    G -->|No| Pass["Verify bare pytest exit 0 < 25s & mypy clean"]
```

1. **Baseline measurement (Remediation Risk: Low):** Record exact post-Order-01/02 total collected tests, per-file worker-second ranking, first-party module core coverage (`tests.tools.core_measure`), and driven `aw` command leaves (`tests.tools.leaf_probe`) under `.aw/state/corebudget-baseline/` (gitignored).
2. **Live-repo scan isolation (Remediation Risk: Low):** Mark `tests/test_staleness_and_research_perf.py::test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads`, `tests/test_artifact_meta_body_cache.py::test_live_repo_warm_batch_queries`, and any additional live-repo core scans found in `E-01` with `@pytest.mark.livecorpus`, confirming they still execute and pass under `-m ""`.
3. **Ranked core-tier rebalancing (Remediation Risk: Medium):** Walk the ranked worker-seconds table from the slowest remaining core files downward (starting with the authoring-measured heavy families: one-time cutover/migration suites `tests/test_cutover_*.py` and `tests/test_m0001_*.py`, companion/home suites `tests/test_companion_ipd_lifecycle.py` and `tests/test_home_isolation.py`, runner suites `tests/test_ctrlc_prompt_injection.py`, `tests/test_runner_runnable_frontier.py`, `tests/test_runner_fullauto_and_sweep_fixes.py`, `tests/test_review_split.py`, and `tests/test_discharged_gate_visibility_and_runner.py`, notify/CLI suites `tests/test_notify_telegram.py`, `tests/test_cli_verbs.py`, and `tests/test_validate_action.py`, and heavy reader/meta/writer suites `tests/test_readers_check_engine.py`, `tests/test_readers_read_at_gates.py`, `tests/test_status_set.py`, `tests/test_artifact_id_remaining_minters.py`, `tests/test_meta_log_append_gate.py`, `tests/test_writers_create_summary.py`, `tests/test_readers_gate_cache_parity.py`, `tests/test_aw_repo_survey.py`, `tests/test_backlog_log_format.py`, `tests/test_mnemonic_setids.py`, `tests/test_artifact_id_transition.py`, and `tests/test_readers_cache_parity.py`), converting blanket module-level `pytestmark = pytest.mark.core` into targeted per-test `@pytest.mark.core` on fast behavioral invariants (or thorough-only where fast core tests already cover the module and leaves) with zero test deletions, stopping once bare `python3 -m pytest` achieves warm median `< 25.0s` on 6 workers.
4. **Coverage and leaf gate closure (Remediation Risk: Low):** Re-run `tests.tools.core_measure` and `tests.tools.leaf_probe`; close any module or leaf gap by restoring a fast `< 0.1s` `@pytest.mark.core` mark or adding a fast behavioral unit test in `tests/test_core_module_coverage.py`, then confirm bare `python3 -m pytest` exits 0 under 25.0s and `python3 -m mypy agent_workflows` exits 0.

## Deferred / out of scope (with reason)

- Speedup and rebalancing of the six files explicitly named in `90kuc-tit99`: owned by prerequisite Order 01 (`85suh-gof99`).
  - Carrier: 85suh-gof99
- Speedup and rebalancing of the eight heaviest subprocess CLI and runner suites: owned by prerequisite Order 02 (`59daw-jif56`).
  - Carrier: 59daw-jif56
- Aligning `AGENTS.md`, `CONTRIBUTING.md`, `docs/cli-human-guide.md`, pruning `tests/slow_allowlist.txt`, and running final whole-Set verification (`make test-all`, 3x bare `python3 -m pytest`, `aw check`, `aw attention`, `aw sanitize`): owned by Order 04 (`47fes-tid84`).
  - Carrier: 47fes-tid84

## Scope check

- Over-scope: none. `scope_paths` uses `tests/test_*.py` (matching executed `22bek-doq45`'s cross-suite marker rebalancing scope) strictly for marker rebalancing, `@pytest.mark.livecorpus` isolation, and optional fast unit tests in `tests/test_core_module_coverage.py`; no production files under `agent_workflows/` are edited and zero tests are deleted.
- Under-scope: none. Covers the complete gap from post-Order-01/02 wall time down to `< 25.0s` warm median while enforcing both `tests.tools.core_measure` and `tests.tools.leaf_probe` coverage gates.

## Required tests / validation

- Before and after `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""` confirming total test count is unchanged or increased (zero deleted tests).
- `python3 -m pytest -m ""` on every newly `@pytest.mark.livecorpus`-marked file confirming all tests pass.
- Post-rebalance `python3 -m tests.tools.core_measure --out .aw/state/corebudget-after` confirming `zero_core_full_covered == 0`.
- Post-rebalance `python3 -m pytest -p tests.tools.leaf_probe --leaf-probe-out .aw/state/corebudget-after/leaves-after.json` confirming 0 newly missing declared `aw` command leaves compared to `E-01`'s baseline.
- Bare `python3 -m pytest` (budget enforcement enabled) exiting 0 with warm median `< 25.0s` on 6 workers and 0 failures.
- `python3 -m mypy agent_workflows` reporting 0 issues.

## Spec / documentation sync

N/A: adjusts `pytest.mark.core` and `pytest.mark.livecorpus` markers and optional unit coverage tests under `tests/test_*.py` only; documentation alignment (`AGENTS.md`, `CONTRIBUTING.md`, `docs/cli-human-guide.md`) is owned by Order 04 (`47fes-tid84`).

## Open questions

No open questions. Executed plan `22bek-doq45` and `CONTRIBUTING.md` establish the exact core-tier invariants (30.00s wall-time budget with margin, `zero_core_full_covered == 0` in `tests.tools.core_measure`, all declared `aw` command leaves driven in `tests.tools.leaf_probe`, and zero deleted tests).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste the post-Order-01/02 baseline numbers from `E-01`: (1) total collected tests from `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""`, (2) core wall time and top-20 ranked core files by worker-seconds, (3) `tests.tools.core_measure` baseline summary (`zero_core_full_covered` count), and (4) `tests.tools.leaf_probe` baseline driven vs. missing leaf counts.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste actual outputs of (1) `python3 -m pytest -m "" tests/test_staleness_and_research_perf.py tests/test_artifact_meta_body_cache.py` (plus any additional newly `@pytest.mark.livecorpus`-marked files) confirming 0 failures, and (2) `python3 -m pytest -m livecorpus --collect-only -q -o addopts=""` confirming `test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads` and `test_live_repo_warm_batch_queries` (plus any other newly marked live-repo tests) appear under `livecorpus` and are deselected from bare core runs.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste actual outputs of (1) `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""` confirming total collected test count is greater than or equal to `E-01`'s baseline (0 tests deleted), (2) the list of rebalanced files with before and after core test counts, and (3) bare `python3 -m pytest` (with budget enforcement enabled, without `AW_CORE_BUDGET_ENFORCE=0`) exiting 0 with 0 failures and warm median wall time `< 25.0s` on 6 workers (include host CPU/load line).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste actual outputs of (1) `python3 -m tests.tools.core_measure --out .aw/state/corebudget-after` confirming `zero_core_full_covered == 0` across all thorough-covered first-party `agent_workflows/` modules, (2) `python3 -m pytest -p tests.tools.leaf_probe --leaf-probe-out .aw/state/corebudget-after/leaves-after.json` confirming 0 newly missing declared `aw` command leaves relative to `E-01`'s baseline, (3) final bare `python3 -m pytest` exiting 0 under 25.0s, and (4) `python3 -m mypy agent_workflows` reporting 0 issues.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 69xih-roh83 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` is `tests/test_*.py` (strictly for `core` / `livecorpus` marker rebalancing and optional fast unit tests in `tests/test_core_module_coverage.py`). Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste the actual command output for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 69xih-roh83 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 69xih-roh83 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
