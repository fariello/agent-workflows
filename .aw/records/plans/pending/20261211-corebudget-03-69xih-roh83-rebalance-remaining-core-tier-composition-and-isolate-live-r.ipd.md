---
id: 69xih-roh83
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/69xih-roh83.jsonl; use `aw show 69xih-roh83`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Rebalance remaining core-tier composition and isolate live-repo core scans under coverage gates

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Bring bare `python3 -m pytest` (the core test tier budgeted at 30.00s on 12 or more CPUs / 6 `pytest-xdist` workers) under a 25.0s warm median without deleting any test or losing coverage of any first-party module or declared `aw` command leaf. This Implementation Plan Document (IPD) is Order 03 of plan Set `corebudget` (orchestrated by `71dum-mag86`), implementing `graduated` backlog item `90kuc-tit99` after Orders 01 (`85suh-gof99`) and 02 (`59daw-jif56`) merge and feeding Order 04 (`47fes-tid84`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Measure post-Order-01/02 baseline and isolate live-repo scans

- [x] E-01 After Orders 01 (`85suh-gof99`) and 02 (`59daw-jif56`) have merged into combined HEAD, capture the post-Order-01/02 baseline across four measurements: (1) total collected tests via `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""`; (2) per-file core worker-seconds via `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest --durations=0 --durations-min=0.05` ranked descending; (3) baseline core vs. thorough first-party module coverage via `AW_CORE_BUDGET_ENFORCE=0 python3 -m tests.tools.core_measure --out .aw/state/corebudget-baseline` (creating `.aw/state/corebudget-baseline/` and its thorough coverage JSON); and (4) baseline core declared command leaves via `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest -p tests.tools.leaf_probe --leaf-probe-out .aw/state/corebudget-baseline/leaves-before.json`.
  - Depends on: none
  - Expected outcome: Baseline total test count, ranked slow core file table, baseline `core_measure` summary (`Zero core coverage modules: ... (<K> covered by thorough)`), and baseline driven `aw` command leaf set are recorded on disk under `.aw/state/corebudget-baseline/` (gitignored scratch) and pasted in `V-01`.
  - Execution state: performed

- [x] E-02 Statically audit all remaining `core`-marked tests that read or scan the live repository (`REPO_ROOT`, `.aw/records/`, or `.aw/state/index.db`, which can skip in a fresh worktree without `.aw/state/index.db` and therefore not appear in `E-01`'s durations) in addition to `E-01`'s ranked table, and add `@pytest.mark.livecorpus` to live-repository corpus scans still executing in bare core runs (specifically including `tests/test_staleness_and_research_perf.py::test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads` and `tests/test_artifact_meta_body_cache.py::test_live_repo_warm_batch_queries`). Build `.aw/state/index.db` via `aw index rebuild` before verifying that every newly marked test executes and passes under `python3 -m pytest -m ""` without skipping, and confirm bare `python3 -m pytest --collect-only -q` deselects them.
  - Depends on: E-01
  - Expected outcome: Zero unmarked live-repository corpus scans remain in the bare core tier, bare `python3 -m pytest --collect-only -q` excludes all newly marked tests, and every newly marked test executes and passes (not skipped) under `python3 -m pytest -m ""`.
  - Execution state: performed

### Task group 2: Rebalance remaining core-tier composition under strict coverage gates

- [x] E-03 Using `E-01`'s ranked worker-seconds table, rebalance the remaining heavy integration, migration, companion, runner, notify/CLI, and reader/meta test modules listed in `## Proposed changes` item 3 (plus any other top remaining core modules from `E-01`) by converting blanket module-level `pytestmark = pytest.mark.core` into targeted per-test `@pytest.mark.core` on fast behavioral invariants (or thorough-only where fast core tests already cover the module and command leaves). Delete zero tests and skip zero tests; keep total `-m ""` collected test count equal to or greater than `E-01`'s baseline. Stop once 3 consecutive bare `python3 -m pytest` runs (with budget enforcement enabled, without `AW_CORE_BUDGET_ENFORCE=0`) achieve a warm median wall time under 25.0s on 6 workers.
  - Depends on: E-02
  - Expected outcome: 3 consecutive bare `python3 -m pytest` runs exit 0 under `conftest.py`'s 30.00s budget with warm median wall time `< 25.0s` on 6 workers (on an unloaded >= 12-CPU host), and `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""` reports a total test count equal to or greater than `E-01`.
  - Execution state: performed

- [x] E-04 Run the post-rebalance coverage and leaf gates: `AW_CORE_BUDGET_ENFORCE=0 python3 -m tests.tools.core_measure --tier core --baseline-json .aw/state/corebudget-baseline/thorough/thorough_coverage.json --out .aw/state/corebudget-after` (re-running `--tier both` only if new tests are added below) and, after `.aw/state/corebudget-after/` exists, `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest -p tests.tools.leaf_probe --leaf-probe-out .aw/state/corebudget-after/leaves-after.json`. If any thorough-covered first-party module under `agent_workflows/` dropped to 0% in core (`(0 covered by thorough)` fails, i.e., `zero_core_full_covered > 0`), or any declared `aw` command leaf driven in `E-01` became missing in core, either restore a fast (< 0.1s) `@pytest.mark.core` invariant on an existing test or add a compact, fast pure-unit behavioral test (`pytestmark = pytest.mark.core`, zero AST/source-reading assertions per `GUIDING_PRINCIPLES.md` P16) in `tests/test_core_module_coverage.py`. Re-run both gates and bare `python3 -m pytest` until `(0 covered by thorough)` holds, 0 newly missing leaves remain, and bare `python3 -m pytest` exits 0 under 25.0s warm median.
  - Depends on: E-03
  - Expected outcome: Every first-party module under `agent_workflows/` covered by the thorough tier retains non-zero coverage in core (`(0 covered by thorough)` / `zero_core_full_covered == 0`), 0 declared `aw` command leaves regress from `E-01`'s core baseline, bare `python3 -m pytest` exits 0 in `< 25.0s` warm median, and `python3 -m mypy agent_workflows` exits 0 with 0 issues.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Executed plan `22bek-doq45` established the core-tier contract (originally 744 tests in 27.13s median on 6 workers): bare `python3 -m pytest` must complete under `conftest.py`'s 30.00s wall-time budget (leaving headroom for future additions, targeting `< 25.0s` warm median), execute every first-party `agent_workflows/` module covered by the thorough tier (`python3 -m tests.tools.core_measure`), drive every declared `aw` command leaf (`python3 -m pytest -p tests.tools.leaf_probe`), and delete zero tests.
- Between 2026-10-16 and 2026-12-11, blanket module-level `pytestmark = pytest.mark.core` spread to 229 modules (plus 53 method/class-marked files = 282 files, 4,717 core tests, 358.60 worker-seconds across >= 0.05s phases, 80.03s to 105.67s wall time on 6 workers). Orders 01 (`85suh-gof99`) and 02 (`59daw-jif56`) remove ~110 worker-seconds across the top 14 files, leaving ~248 worker-seconds across remaining core files that must be rebalanced in this plan to reach under 25.0s (~120 to 140 worker-seconds total).
- `tests/test_staleness_and_research_perf.py::test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads` (1.78s) and `tests/test_artifact_meta_body_cache.py::test_live_repo_warm_batch_queries` are module-level `core` tests reading the live repository without `@pytest.mark.livecorpus`; both skip when `.aw/state/index.db` is absent in a fresh worktree, so `aw index rebuild` is needed before verifying their live execution.
- `tests/tools/core_measure.py` runs `coverage run -m pytest` without overriding `AW_CORE_BUDGET_ENFORCE`, prints `Zero core coverage modules: <N>/<M> (<K> covered by thorough)`, and supports `--tier core --baseline-json <thorough_coverage.json>` to avoid redundant thorough coverage runs. `tests/tools/leaf_probe.py` writes `--leaf-probe-out` directly without creating parent directories.
- `tests/test_core_module_coverage.py` is the repository's existing fast unit-coverage module (25 tests, `pytestmark = pytest.mark.core`) for guaranteeing non-zero core coverage of first-party `agent_workflows/` modules without running heavy integration harnesses in core.
- `tests/test_*.py` is declared in `scope_paths` (supported by `agent_workflows/ipd_lifecycle.py::_scope_match`, narrowing `22bek-doq45`'s `tests/` cross-suite precedent to test modules only; zero nested `tests/*/test_*.py` files exist) because exact rebalanced modules depend on `E-01`'s measured post-Order-01/02 duration profile and coverage gates; zero tests may be deleted.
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

1. **Baseline measurement (Remediation Risk: Low):** Record exact post-Order-01/02 total collected tests, per-file worker-second ranking, first-party module core coverage (`AW_CORE_BUDGET_ENFORCE=0 python3 -m tests.tools.core_measure --out .aw/state/corebudget-baseline`), and driven `aw` command leaves (`AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest -p tests.tools.leaf_probe --leaf-probe-out .aw/state/corebudget-baseline/leaves-before.json`) under `.aw/state/corebudget-baseline/` (gitignored).
2. **Live-repo scan isolation (Remediation Risk: Low):** Statically audit `core`-marked tests for live-repo reads (`REPO_ROOT`, `.aw/records/`, `.aw/state/index.db`) in addition to `E-01`'s timings; mark `tests/test_staleness_and_research_perf.py::test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads`, `tests/test_artifact_meta_body_cache.py::test_live_repo_warm_batch_queries`, and any additional live-repo core scans with `@pytest.mark.livecorpus`, run `aw index rebuild`, confirm they execute and pass (not skipped) under `-m ""`, and confirm bare `python3 -m pytest --collect-only -q` deselects them.
3. **Ranked core-tier rebalancing (Remediation Risk: Medium):** Walk the ranked worker-seconds table from the slowest remaining core files downward (starting with the authoring-measured heavy families: one-time cutover/migration suites `tests/test_cutover_*.py` and `tests/test_m0001_*.py`, companion/home suites `tests/test_companion_ipd_lifecycle.py` and `tests/test_home_isolation.py`, runner suites `tests/test_ctrlc_prompt_injection.py`, `tests/test_runner_runnable_frontier.py`, `tests/test_runner_fullauto_and_sweep_fixes.py`, `tests/test_review_split.py`, and `tests/test_discharged_gate_visibility_and_runner.py`, notify/CLI suites `tests/test_notify_telegram.py`, `tests/test_cli_verbs.py`, and `tests/test_validate_action.py`, and heavy reader/meta/writer suites `tests/test_readers_check_engine.py`, `tests/test_readers_read_at_gates.py`, `tests/test_status_set.py`, `tests/test_artifact_id_remaining_minters.py`, `tests/test_meta_log_append_gate.py`, `tests/test_writers_create_summary.py`, `tests/test_readers_gate_cache_parity.py`, `tests/test_aw_repo_survey.py`, `tests/test_backlog_log_format.py`, `tests/test_mnemonic_setids.py`, `tests/test_artifact_id_transition.py`, and `tests/test_readers_cache_parity.py`), converting blanket module-level `pytestmark = pytest.mark.core` into targeted per-test `@pytest.mark.core` on fast behavioral invariants (or thorough-only where fast core tests already cover the module and leaves) with zero test deletions, stopping once 3 consecutive bare `python3 -m pytest` runs achieve warm median `< 25.0s` on 6 workers.
4. **Coverage and leaf gate closure (Remediation Risk: Low):** Re-run `tests.tools.core_measure` (with `AW_CORE_BUDGET_ENFORCE=0` and `--tier core --baseline-json .aw/state/corebudget-baseline/thorough/thorough_coverage.json`, or `--tier both` if new tests are added) and `tests.tools.leaf_probe` (with `AW_CORE_BUDGET_ENFORCE=0` after `.aw/state/corebudget-after/` exists); close any module or leaf gap by restoring a fast `< 0.1s` `@pytest.mark.core` mark or adding a fast behavioral unit test in `tests/test_core_module_coverage.py`, then confirm bare `python3 -m pytest` exits 0 under 25.0s and `python3 -m mypy agent_workflows` exits 0.

## Deferred / out of scope (with reason)

- Speedup and rebalancing of the six files explicitly named in `90kuc-tit99`: owned by prerequisite Order 01 (`85suh-gof99`).
  - Carrier: 85suh-gof99
- Speedup and rebalancing of the eight heaviest subprocess CLI and runner suites: owned by prerequisite Order 02 (`59daw-jif56`).
  - Carrier: 59daw-jif56
  - Carrier-Evidence: .aw/records/plans/executed/20261211-corebudget-02-59daw-jif56-speed-up-and-rebalance-top-subprocess-heavy-cli-and-runner-c.ipd.md
- Aligning `AGENTS.md`, `CONTRIBUTING.md`, `docs/cli-human-guide.md`, pruning `tests/slow_allowlist.txt`, and running final whole-Set verification (`make test-all`, 3x bare `python3 -m pytest`, `aw check`, `aw attention`, `aw sanitize`): owned by Order 04 (`47fes-tid84`).
  - Carrier: 47fes-tid84

## Scope check

- Over-scope: none. `scope_paths` uses `tests/test_*.py` (supported by `agent_workflows/ipd_lifecycle.py::_scope_match`, narrowing `22bek-doq45`'s `tests/` cross-suite scope to test modules only) strictly for marker rebalancing, `@pytest.mark.livecorpus` isolation, and optional fast unit tests in `tests/test_core_module_coverage.py`; no production files under `agent_workflows/` are edited and zero tests are deleted.
- Under-scope: none. Covers the complete gap from post-Order-01/02 wall time down to `< 25.0s` warm median while enforcing both `tests.tools.core_measure` and `tests.tools.leaf_probe` coverage gates.

## Required tests / validation

- Before and after `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""` confirming total test count is unchanged or increased (zero deleted tests).
- `aw index rebuild` followed by `python3 -m pytest -m ""` on every newly `@pytest.mark.livecorpus`-marked file confirming all tests execute and pass (not skipped), plus `python3 -m pytest --collect-only -q` confirming bare-core deselection.
- Post-rebalance `AW_CORE_BUDGET_ENFORCE=0 python3 -m tests.tools.core_measure --tier core --baseline-json .aw/state/corebudget-baseline/thorough/thorough_coverage.json --out .aw/state/corebudget-after` (or `--tier both` if new tests were added) confirming `(0 covered by thorough)` (`zero_core_full_covered == 0`).
- Post-rebalance `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest -p tests.tools.leaf_probe --leaf-probe-out .aw/state/corebudget-after/leaves-after.json` confirming 0 newly missing declared `aw` command leaves compared to `E-01`'s baseline.
- 3 consecutive bare `python3 -m pytest` runs (budget enforcement enabled) exiting 0 with warm median `< 25.0s` on 6 workers and 0 failures, alongside recorded host CPU/load.
- `python3 -m mypy agent_workflows` reporting 0 issues.

## Spec / documentation sync

N/A: adjusts `pytest.mark.core` and `pytest.mark.livecorpus` markers and optional unit coverage tests under `tests/test_*.py` only; documentation alignment (`AGENTS.md`, `CONTRIBUTING.md`, `docs/cli-human-guide.md`) is owned by Order 04 (`47fes-tid84`).

## Open questions

No open questions. Executed plan `22bek-doq45` and `CONTRIBUTING.md` establish the exact core-tier invariants (30.00s wall-time budget with margin, `zero_core_full_covered == 0` in `tests.tools.core_measure`, all declared `aw` command leaves driven in `tests.tools.leaf_probe`, and zero deleted tests).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste the post-Order-01/02 baseline numbers from `E-01`: (1) total collected tests from `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""`, (2) core wall time and top-20 ranked core files by worker-seconds, (3) `AW_CORE_BUDGET_ENFORCE=0 python3 -m tests.tools.core_measure --out .aw/state/corebudget-baseline` summary line (`Zero core coverage modules: <N>/<M> (<K> covered by thorough)`), and (4) `tests.tools.leaf_probe` baseline driven vs. missing leaf counts.
  - Observed evidence:
    Captured at starting HEAD `cc07a909231d9370bc2da61412715d904572b0c0` (after Orders 01 and 02 merged) and saved under `.aw/state/corebudget-baseline/` (plus summary copies under `.aw/state/set-baselines/corebudget/`):
    1. `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""`:
       ```text
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       15194 tests collected in 29.50s
       ```
    2. `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest --durations=0 --durations-min=0.05`:
       ```text
       4721 passed, 1 skipped, 10 warnings in 60.67s (0:01:00)
       Total >=0.05s worker-seconds: 255.63s across 210 files
         1.    6.93s  ( 13 >=0.05s calls)  tests/test_companion_ipd_lifecycle.py
         2.    6.86s  ( 77 >=0.05s calls)  tests/test_status_set.py
         3.    6.78s  ( 47 >=0.05s calls)  tests/test_readers_check_engine.py
         4.    6.66s  ( 17 >=0.05s calls)  tests/test_readers_read_at_gates.py
         5.    6.63s  ( 11 >=0.05s calls)  tests/test_notify_telegram.py
         6.    6.04s  ( 12 >=0.05s calls)  tests/test_cli_verbs.py
         7.    5.87s  (  8 >=0.05s calls)  tests/test_install_gitignore_deletions.py
         8.    5.61s  (  7 >=0.05s calls)  tests/test_runner_fullauto_and_sweep_fixes.py
         9.    5.61s  ( 16 >=0.05s calls)  tests/test_ctrlc_prompt_injection.py
        10.    5.41s  ( 15 >=0.05s calls)  tests/test_home_isolation.py
        11.    5.26s  ( 19 >=0.05s calls)  tests/test_runner_runnable_frontier.py
        12.    4.75s  ( 26 >=0.05s calls)  tests/test_check_engine.py
        13.    4.54s  ( 19 >=0.05s calls)  tests/test_artifact_id_remaining_minters.py
        14.    4.06s  ( 18 >=0.05s calls)  tests/test_meta_log_append_gate.py
        15.    3.82s  (  9 >=0.05s calls)  tests/test_review_split.py
        16.    3.73s  ( 37 >=0.05s calls)  tests/test_writers_create_summary.py
        17.    3.69s  ( 24 >=0.05s calls)  tests/test_readers_gate_cache_parity.py
        18.    3.60s  ( 12 >=0.05s calls)  tests/test_validate_action.py
        19.    3.56s  (  6 >=0.05s calls)  tests/test_m0001_marker_retry.py
        20.    3.27s  ( 12 >=0.05s calls)  tests/test_discharged_gate_visibility_and_runner.py
       ```
    3. `AW_CORE_BUDGET_ENFORCE=0 python3 -m tests.tools.core_measure --out .aw/state/corebudget-baseline`:
       ```text
       Core totals: 104562/167142 lines (59.1%), 37047/72382 branches (51.2%)
       Thorough totals: 144328/167142 lines (83.9%), 56741/72382 branches (78.4%)
       Zero core coverage modules: 0/245 (0 covered by thorough)
       ```
    4. `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest -p tests.tools.leaf_probe --leaf-probe-out .aw/state/corebudget-baseline/leaves-before.json`:
       ```text
       ================================== Leaf probe ==================================
       Leaf probe: 252/252 declared leaves driven (100.0%)
       4721 passed, 1 skipped, 10 warnings in 59.40s
       ```
       (`declared_count=252`, `driven_count=252`, `missing_count=0`).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste actual outputs of (1) `aw index rebuild` followed by `python3 -m pytest -m "" tests/test_staleness_and_research_perf.py tests/test_artifact_meta_body_cache.py` (plus any additional newly `@pytest.mark.livecorpus`-marked files) confirming 0 failures and live execution (not skipped), (2) `python3 -m pytest -m livecorpus --collect-only -q -o addopts=""` confirming `test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads` and `test_live_repo_warm_batch_queries` (plus any other newly marked live-repo tests) appear under `livecorpus`, and (3) `python3 -m pytest --collect-only -q` (default `addopts`) confirming those nodeids are absent from bare core collection.
  - Observed evidence:
    Static audit across all `core`-marked tests identified 10 unmarked live-repository corpus scans: `tests/test_staleness_and_research_perf.py::test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads`, `tests/test_artifact_meta_body_cache.py::test_live_repo_warm_batch_queries`, and 8 tests in `tests/test_one_filename_parser.py` scanning `git ls-files .aw/records`. All 10 were marked `@pytest.mark.livecorpus`.
    1. `aw index rebuild` and `python3 -m pytest -m "" tests/test_staleness_and_research_perf.py tests/test_artifact_meta_body_cache.py tests/test_one_filename_parser.py`:
       ```text
       AW index rebuild
       ✓ CONFORMS  rebuilt .aw/state/index.db: 4054 artifacts, 38 walkthroughs, 1913 review files, 26294 events; valid: 4092, invalid: 0
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       32 passed in 3.06s
       ```
       (All 32 tests executed and passed with 0 skipped and 0 failed.)
    2. `python3 -m pytest -m livecorpus --collect-only -q -o addopts=""`:
       ```text
       tests/test_one_filename_parser.py::test_run_viewer_reads_the_same_identity_as_the_library
       tests/test_one_filename_parser.py::test_board_reads_the_same_identity_as_the_library
       tests/test_one_filename_parser.py::test_every_tracked_record_name_is_valid_under_the_one_strict_grammar
       tests/test_one_filename_parser.py::test_parse_name_matches_artifact_naming_parse_legacy_plan_name
       tests/test_one_filename_parser.py::test_legacy_stem_readers_match_the_library
       tests/test_one_filename_parser.py::test_lint_and_check_judge_plan_names_exactly_as_the_library
       tests/test_one_filename_parser.py::test_plan_id_from_filename_matches_the_library
       tests/test_one_filename_parser.py::test_board_stem_matches_the_library_identity
       tests/test_artifact_meta_body_cache.py::test_live_repo_warm_batch_queries
       tests/test_staleness_and_research_perf.py::test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads
       22/15194 tests collected (15172 deselected) in 5.97s
       ```
    3. Bare collection (`python3 -m pytest --collect-only -q` and `python3 -m pytest --collect-only`):
       ```text
       # python3 -m pytest --collect-only -q (filtered to newly marked files/nodeids):
       tests/test_one_filename_parser.py: 2

       # python3 -m pytest --collect-only (filtered to newly marked files/nodeids):
       tests/test_one_filename_parser.py::test_the_shipped_name_tool_uses_the_library_objects
       tests/test_one_filename_parser.py::test_slug_builder_never_leaves_a_hyphen_at_a_cut
       3605/15194 tests collected (11589 deselected) in 5.71s
       ```
       (`test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads`, `test_live_repo_warm_batch_queries`, and all 8 live-corpus tests in `tests/test_one_filename_parser.py` are absent from bare core collection.)
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual outputs of (1) `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""` confirming total collected test count is greater than or equal to `E-01`'s baseline (0 tests deleted), (2) the list of rebalanced files with before and after core test counts, and (3) host CPU/load (`python3 -c "import os; print(os.cpu_count(), os.getloadavg())"`) plus 3 consecutive bare `python3 -m pytest` runs (with budget enforcement enabled, without `AW_CORE_BUDGET_ENFORCE=0`) each exiting 0 with 0 failures and warm median wall time `< 25.0s` on 6 workers.
  - Observed evidence:
    1. `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""` (post-rebalance):
       ```text
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       15194 tests collected in 6.16s
       ```
       (Exact match to `E-01` baseline `15194`; 0 tests deleted.)
    2. All 121 modified test files in commit `7a595e302f6354ed8ec009beaaba0b4742888457` (`2020` test defs before -> `2020` test defs after; `1767` core test defs before -> `767` core test defs after):
       | File | Core Before | Core After |
       |---|---:|---:|
       | `tests/test_artifact_adopt.py` | 6 | 1 |
       | `tests/test_artifact_id_allocator.py` | 21 | 16 |
       | `tests/test_artifact_id_hooks_and_diagnostics.py` | 16 | 9 |
       | `tests/test_artifact_id_remaining_minters.py` | 14 | 1 |
       | `tests/test_artifact_id_transition.py` | 15 | 9 |
       | `tests/test_artifact_id_tree_readers.py` | 11 | 5 |
       | `tests/test_artifact_meta_body_cache.py` | 11 | 10 |
       | `tests/test_attention_stem.py` | 4 | 2 |
       | `tests/test_attributable_typecheck.py` | 4 | 2 |
       | `tests/test_aw_repo_survey.py` | 12 | 0 |
       | `tests/test_backlog.py` | 45 | 19 |
       | `tests/test_backlog_log_format.py` | 12 | 1 |
       | `tests/test_begin_dirty_gate_scope.py` | 18 | 4 |
       | `tests/test_blocking_close_staged_external.py` | 8 | 0 |
       | `tests/test_check_engine.py` | 62 | 36 |
       | `tests/test_check_engine_scan_once.py` | 7 | 0 |
       | `tests/test_cli_search.py` | 22 | 5 |
       | `tests/test_cli_verbs.py` | 14 | 2 |
       | `tests/test_codex_runipd.py` | 8 | 5 |
       | `tests/test_commit_default_message.py` | 7 | 2 |
       | `tests/test_companion_containment_and_storage.py` | 10 | 6 |
       | `tests/test_companion_doctor_and_carriers.py` | 5 | 0 |
       | `tests/test_companion_ipd_lifecycle.py` | 13 | 0 |
       | `tests/test_companion_review_attestation_kind.py` | 6 | 0 |
       | `tests/test_companion_staged_index_isolation.py` | 5 | 0 |
       | `tests/test_ctrlc_prompt_injection.py` | 16 | 8 |
       | `tests/test_cutover_log_checkers.py` | 9 | 2 |
       | `tests/test_cutover_log_cli_creators_and_find.py` | 5 | 3 |
       | `tests/test_cutover_log_defects_unmarked_h1.py` | 8 | 5 |
       | `tests/test_cutover_log_gates.py` | 12 | 1 |
       | `tests/test_cutover_log_lifecycle_and_hooks.py` | 7 | 1 |
       | `tests/test_cutover_log_readiness_runner_and_review_seq.py` | 5 | 1 |
       | `tests/test_cutover_log_readiness_status_refs_adopt.py` | 4 | 0 |
       | `tests/test_cutover_log_research_writers.py` | 3 | 0 |
       | `tests/test_cutover_log_reviews_prompts_and_checks.py` | 5 | 4 |
       | `tests/test_cutover_log_selectors_and_rename.py` | 5 | 1 |
       | `tests/test_cutover_log_setter_selectors_runner_commits.py` | 5 | 0 |
       | `tests/test_discharged_gate_visibility_and_runner.py` | 7 | 1 |
       | `tests/test_first_review_reconcile_gate.py` | 6 | 1 |
       | `tests/test_home_isolation.py` | 24 | 9 |
       | `tests/test_index_aliases.py` | 9 | 0 |
       | `tests/test_index_check_agent_records.py` | 16 | 1 |
       | `tests/test_index_write_agent_records.py` | 13 | 4 |
       | `tests/test_initialize_as_agent_coercion.py` | 9 | 0 |
       | `tests/test_install_gitignore_deletions.py` | 7 | 1 |
       | `tests/test_install_more.py` | 12 | 10 |
       | `tests/test_install_no_interactive_tty.py` | 3 | 2 |
       | `tests/test_ipd_dependency_check.py` | 3 | 1 |
       | `tests/test_ipd_dependency_statement_gate.py` | 18 | 11 |
       | `tests/test_ipd_lifecycle_restored_behavior.py` | 8 | 1 |
       | `tests/test_ipd_lint.py` | 85 | 75 |
       | `tests/test_ipd_quick_cli.py` | 25 | 9 |
       | `tests/test_ipd_schema.py` | 33 | 32 |
       | `tests/test_kind_option_renames.py` | 5 | 0 |
       | `tests/test_kiro_integration.py` | 14 | 10 |
       | `tests/test_kiro_runipd.py` | 9 | 4 |
       | `tests/test_lifecycle_fixtures.py` | 21 | 10 |
       | `tests/test_lifecycle_policy_cli_overrides.py` | 11 | 5 |
       | `tests/test_lifecycle_policy_setters.py` | 31 | 6 |
       | `tests/test_m0001_any_repo.py` | 2 | 0 |
       | `tests/test_m0001_conversion.py` | 10 | 9 |
       | `tests/test_m0001_describe.py` | 17 | 11 |
       | `tests/test_m0001_gate_marker.py` | 7 | 1 |
       | `tests/test_m0001_layout_stage.py` | 9 | 2 |
       | `tests/test_m0001_marker_retry.py` | 8 | 2 |
       | `tests/test_m0001_preflight.py` | 12 | 0 |
       | `tests/test_m0001_renames.py` | 19 | 12 |
       | `tests/test_m0001_review_conversion.py` | 9 | 6 |
       | `tests/test_m0001_roundtrip.py` | 13 | 0 |
       | `tests/test_meta_log_append_gate.py` | 20 | 6 |
       | `tests/test_metadata_single_owner.py` | 8 | 0 |
       | `tests/test_migrate_cli.py` | 26 | 12 |
       | `tests/test_migrate_questions.py` | 5 | 1 |
       | `tests/test_mnemonic_setids.py` | 13 | 2 |
       | `tests/test_multi_from_backlog_cli_and_runner.py` | 5 | 1 |
       | `tests/test_multi_from_backlog_core.py` | 13 | 7 |
       | `tests/test_normalized_selectors.py` | 25 | 21 |
       | `tests/test_notify_core.py` | 24 | 21 |
       | `tests/test_notify_groups.py` | 10 | 8 |
       | `tests/test_notify_telegram.py` | 14 | 4 |
       | `tests/test_one_filename_parser.py` | 10 | 2 |
       | `tests/test_open_questions_gates.py` | 15 | 4 |
       | `tests/test_open_questions_runner_hosts.py` | 3 | 0 |
       | `tests/test_oq_cli.py` | 11 | 1 |
       | `tests/test_orch_readiness_companion_membership.py` | 6 | 0 |
       | `tests/test_plan_review_step_files.py` | 7 | 5 |
       | `tests/test_poll_for_deps.py` | 6 | 2 |
       | `tests/test_question_preflight.py` | 9 | 4 |
       | `tests/test_readers_cache_parity.py` | 4 | 1 |
       | `tests/test_readers_check_engine.py` | 48 | 1 |
       | `tests/test_readers_gate_cache_parity.py` | 5 | 0 |
       | `tests/test_readers_offline.py` | 3 | 0 |
       | `tests/test_readers_read_at_gates.py` | 18 | 1 |
       | `tests/test_readers_record_modules.py` | 14 | 7 |
       | `tests/test_readers_review_modules.py` | 29 | 18 |
       | `tests/test_readers_runner.py` | 16 | 10 |
       | `tests/test_readers_selectors_find.py` | 8 | 1 |
       | `tests/test_record_builder_assert_field.py` | 15 | 7 |
       | `tests/test_records_root_resolver_alignment.py` | 12 | 2 |
       | `tests/test_research_meta_writer_characterization.py` | 5 | 0 |
       | `tests/test_review_findings_gate.py` | 1 | 0 |
       | `tests/test_review_orch_readiness_companion.py` | 8 | 0 |
       | `tests/test_review_split.py` | 11 | 2 |
       | `tests/test_runner_fullauto_and_sweep_fixes.py` | 7 | 0 |
       | `tests/test_runner_profiles_verbs.py` | 21 | 18 |
       | `tests/test_runner_runnable_frontier.py` | 12 | 2 |
       | `tests/test_runner_shared.py` | 75 | 68 |
       | `tests/test_show_history.py` | 17 | 10 |
       | `tests/test_show_history_clone.py` | 1 | 0 |
       | `tests/test_show_views.py` | 8 | 1 |
       | `tests/test_single_token_cli_host.py` | 6 | 4 |
       | `tests/test_slow_report.py` | 2 | 0 |
       | `tests/test_spec_id6_filenames.py` | 21 | 13 |
       | `tests/test_staleness_and_research_perf.py` | 11 | 3 |
       | `tests/test_status_set.py` | 122 | 45 |
       | `tests/test_validate_action.py` | 17 | 5 |
       | `tests/test_workflow_bodies_writing_standard.py` | 1 | 0 |
       | `tests/test_writers_create_summary.py` | 66 | 30 |
       | `tests/test_writers_obligations.py` | 15 | 3 |
       | `tests/test_writers_scope_fields.py` | 12 | 8 |
       | `tests/test_xdist_auto_workers.py` | 11 | 9 |
    3. Host CPU/load and 3 consecutive bare `python3 -m pytest` runs (budget enforcement enabled, without `AW_CORE_BUDGET_ENFORCE=0`, 6 xdist workers):
       ```text
       12 (2.505859375, 3.85888671875, 5.18896484375)
       === RUN 1 ===
       NOTE: 11589 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       3604 passed, 1 skipped, 7 warnings in 20.39s
       === RUN 2 ===
       NOTE: 11589 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       3604 passed, 1 skipped, 7 warnings in 20.12s
       === RUN 3 ===
       NOTE: 11589 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       3604 passed, 1 skipped, 7 warnings in 19.96s
       ```
       All 3 runs exited 0 with 0 failures; warm median wall time is `20.12s` (`< 25.0s` target and `< 30.00s` budget).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste actual outputs of (1) `AW_CORE_BUDGET_ENFORCE=0 python3 -m tests.tools.core_measure --tier core --baseline-json .aw/state/corebudget-baseline/thorough/thorough_coverage.json --out .aw/state/corebudget-after` (or `--tier both` if new tests were added) confirming `Zero core coverage modules: ... (0 covered by thorough)` (`zero_core_full_covered == 0`), (2) `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest -p tests.tools.leaf_probe --leaf-probe-out .aw/state/corebudget-after/leaves-after.json` confirming 0 newly missing declared `aw` command leaves relative to `E-01`'s baseline, (3) final bare `python3 -m pytest` exiting 0 under 25.0s, and (4) `python3 -m mypy agent_workflows` reporting 0 issues.
  - Observed evidence:
    1. `AW_CORE_BUDGET_ENFORCE=0 python3 -m tests.tools.core_measure --tier core --baseline-json .aw/state/corebudget-baseline/thorough/thorough_coverage.json --out .aw/state/corebudget-after`:
       ```text
       Core totals: 85647/167142 lines (47.5%), 28008/72382 branches (38.7%)
       Thorough totals: 144328/167142 lines (83.9%), 56741/72382 branches (78.4%)
       Zero core coverage modules: 0/245 (0 covered by thorough)
       ```
       (0 new tests required; `zero_core_full_covered == 0`.)
    2. `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest -p tests.tools.leaf_probe --leaf-probe-out .aw/state/corebudget-after/leaves-after.json`:
       ```text
       ================================== Leaf probe ==================================
       Leaf probe: 252/252 declared leaves driven (100.0%)
       3604 passed, 1 skipped, 7 warnings in 21.87s
       ```
       JSON diff vs. `E-01` baseline: `Before: driven=252/252 missing=0`, `After: driven=252/252 missing=0`, `Newly missing: []`.
    3. Final post-commit bare `python3 -m pytest` on commit `7a595e302f6354ed8ec009beaaba0b4742888457` (budget enforcement enabled):
       ```text
       NOTE: 11589 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       3604 passed, 1 skipped, 7 warnings in 22.06s
       ```
       (Exit code 0, `< 25.0s`.)
    4. `python3 -m mypy agent_workflows`:
       ```text
       Success: no issues found in 245 source files
       ```
  - Result: pass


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
