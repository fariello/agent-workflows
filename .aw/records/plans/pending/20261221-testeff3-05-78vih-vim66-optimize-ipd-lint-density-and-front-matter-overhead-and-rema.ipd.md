---
id: 78vih-vim66
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/78vih-vim66.jsonl; use `aw show 78vih-vim66`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize ipd_lint density and front-matter overhead and remaining next-10 boundary suites

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Reduce repeated density-regex and front-matter parsing overhead in `agent_workflows/ipd_schema.py` and `agent_workflows/ipd_lint.py` (benefiting both `tests/test_ipd_lint.py` and real `aw ipd lint --all`), and safely optimize the remaining next-10 boundary suites from backlog item `38fax-dub38` (`tests/test_attributable_typecheck.py`, `tests/test_hang_guard_budget.py`, and `tests/test_suite_slot_lock.py`) without weakening real operating system (OS) timers, file-lock margins, or `mypy` verification. This Implementation Plan Document (IPD) is Order 05 of plan Set `testeff3` (orchestrated by `77meg-kiq16`), implementing Wave 3 thorough-suite speedup work for backlog item `38fax-dub38`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Optimize `ipd_schema.py`, `ipd_lint.py`, and `tests/test_ipd_lint.py`

- [x] E-01 Optimize repeated pure parsing work in `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`, and `tests/test_ipd_lint.py` without changing any lint diagnostic code, message, or disposition.
  1. Decorate pure function `agent_workflows/ipd_schema.py::e_item_density_advisory` (`str -> Optional[str]`) with `@functools.lru_cache(maxsize=4096)` so repeated checkpoint passes over the same `E-*` action text avoid re-running all density regular expressions.
  2. In `agent_workflows/ipd_lint.py::lint_text`, add a bounded `@functools.lru_cache(maxsize=512)` helper wrapping pure `agent_workflows/artifact_meta.py::read_text(text, record_type="ipd")` and call it inside the existing `if state is None:` branch. Keep `lint_text`'s signature unchanged and keep `state_from_read_text = True` inside that branch (do NOT pass a pre-read `state` directly from `tests/test_ipd_lint.py`, which would flip `state_from_read_text` to `False` and disable `_fence_guard` across nine lint checks). This eliminates repeating YAML Ain't Markup Language (YAML) front-matter parsing 6 times per plan across `author`, `review-finalize`, and `pre-transition` checkpoints in `tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests._assert_corpus_shard_neutrality` while keeping `state` read-only.
  3. Keep all `tests/test_ipd_lint.py` corpus coverage, shard disjointness checks, uncached mocked `_CONTINUATION_SUBFIELDS=frozenset()` parses, density advisory checks, and `AllRootRegressionTests` (`L.run_lint`) intact.
  - Depends on: none
  - Expected outcome: All tests in `tests/test_ipd_lint.py` and `tests/test_ipd_schema.py` pass with 0 failures, zero existing tests removed, identical diagnostic output across the live corpus, and measurable wall-clock reduction across the four `ContinuationSubfieldOutcomeTests` shards.
  - Execution state: performed

### Task group 2: Optimize `tests/test_attributable_typecheck.py`, `tests/test_hang_guard_budget.py`, and `tests/test_suite_slot_lock.py`

- [x] E-02 Optimize `tests/test_attributable_typecheck.py`:
  1. In `tests/test_attributable_typecheck.py::_RepoCase`, replace per-test `git add` + `git commit` of `pyproject.toml`, `agent_workflows/__init__.py`, and `agent_workflows/a.py` with a per-worker cached committed base repository template built on `tests/support.py::clone_template_git_repo` (registering its temp directory with `tests/support.py::register_process_tempdir` and ignoring transient git lock files on copy). Copy `self._mypy_seed` into `typecheck_gate.mypy_cache_dir(self.repo)` after cloning so both `pytest` (warm seed) and `unittest` (`_mypy_seed is None`) paths keep working identically.
  2. In `tests/test_attributable_typecheck.py::StagedHookTests`, keep `test_staging_a_new_error_refuses_the_commit` executing the real subprocess entry point (`_run_hook`) to pin the `.pre-commit-config.yaml` subprocess boundary, and drive `test_an_unstaged_broken_edit_does_not_block_a_clean_staged_change` and `test_an_error_already_on_HEAD_does_not_block_an_unrelated_commit` via `agent_workflows/typecheck_gate.py::staged_main(self.repo, out=...)` in-process (matching `test_no_package_file_staged_skips_without_running_mypy`). Preserve all real `mypy` runs and `@pytest.mark.core` marks established by Set `corebudget` (`85suh-gof99`).
  - Depends on: none
  - Expected outcome: All tests in `tests/test_attributable_typecheck.py` pass with 0 failures, zero existing tests removed, identical real-`mypy` coverage and core-tier marks, and measurable wall-clock reduction from the 22.13s baseline.
  - Execution state: performed

- [x] E-03 Optimize `tests/test_hang_guard_budget.py`: add `"-p", "no:randomly", "-p", "no:cacheprovider"` to `tests/test_hang_guard_budget.py::_run_pytest_subprocess` (which already runs `"-o", "addopts=", "-p", "conftest", "-q"`) so all real POSIX `ITIMER_PROF` / `ITIMER_REAL` subprocess tests skip unrelated pytest plugin startup while preserving every `AW_TEST_TIMEOUT`, `AW_TEST_WALL_TIMEOUT`, sleep duration, spin loop, and `-n 2` xdist check unchanged.
  - Depends on: none
  - Expected outcome: All tests in `tests/test_hang_guard_budget.py` pass with 0 failures, zero existing tests removed, unchanged timer/sleep budgets, and trimmed nested-pytest startup overhead.
  - Execution state: performed

- [x] E-04 Audit `tests/test_suite_slot_lock.py`: explicitly preserve all real OS multi-process file-lock, `SIGKILL`, `AW_SUITE_SLOT_TIMEOUT`, and `_HB_SECS` / `_STALL_SECS` heartbeat timing margins (executed plan `47fes-tid84` `V-03` established that these tests are load-sensitive; do NOT tighten sleep or stall timeouts into flakiness). Add `"-p", "no:randomly", "-p", "no:cacheprovider"` only to the two nested `pytest` subprocess invocations (`fallback_proc` and `override_proc`) inside `tests/test_suite_slot_lock.py::test_unit_tests_calling_run_suite_check_ignore_held_host_slots` if safe; if no safe edit reduces runtime, leave `tests/test_suite_slot_lock.py` unmodified and acknowledge it at finalize with `--scope-ack`.
  - Depends on: none
  - Expected outcome: All tests in `tests/test_suite_slot_lock.py` pass with 0 failures, zero existing tests removed, and zero load-flakiness regressions.
  - Execution state: performed

### Task group 3: Commit, verify timings and types, and run post-commit mutation probes

- [x] E-05 Commit the `E-01` through `E-04` edits across the declared scope paths via `aw commit 78vih-vim66 -- <modified declared paths>` (required because `tools/mutation_probe.py::probe` creates its isolated worktree from committed `HEAD`), run `python3 -m mypy agent_workflows`, `tests/test_ipd_schema.py`, and before-and-after `python3 -m pytest -m ""` timings, and run the four post-commit `tools/mutation_probe.py` checks specified in `V-05`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, all four target suites plus `tests/test_ipd_schema.py` pass with 0 failures, and all four post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Profiling `tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests.test_corpus_verdict_neutrality_delta_shard_0` (6.04s per shard, ~24s across 4 shards) showed that 1.945s per shard (32%) is spent in 12,822 calls to pure function `agent_workflows/ipd_schema.py::e_item_density_advisory` (via `agent_workflows/ipd_lint.py::check_density`) and 1.097s per shard (18%) is spent in 2,460 calls to `agent_workflows/artifact_meta.py::read_text` inside `agent_workflows/ipd_lint.py::lint_text`.
- `agent_workflows/ipd_lint.py::lint_text` sets `state_from_read_text = True` only when `state is None` and passes `_fence_guard=state_from_read_text` to nine lint checks, so caching `artifact_meta.read_text` inside the `if state is None:` branch preserves `_fence_guard` semantics without altering `lint_text`'s signature.
- `tests/test_attributable_typecheck.py` already uses `_mypy_seed_cache` and `clone_template_git_repo` (from Set `corebudget` `85suh-gof99`), but `_RepoCase.setUp` still runs `git add` + `git commit` per test and `StagedHookTests._run_hook` spawns 3 Python subprocesses where `typecheck_gate.staged_main` is already exercised in-process by `test_no_package_file_staged_skips_without_running_mypy`.
- `tests/test_hang_guard_budget.py` drives real POSIX `ITIMER_PROF` / `ITIMER_REAL` timers across 9 nested pytest subprocesses whose sleeps (0.5s to 2.0s) are load-bearing timer tests; only plugin startup (`-p no:randomly -p no:cacheprovider`) can be trimmed safely.
- Executed plan `47fes-tid84` (`V-03`) recorded that `tests/test_suite_slot_lock.py` is timing-sensitive under tracing/load overhead, so its `_HB_SECS` (4.0s), `_STALL_SECS` (2.5s), and `AW_SUITE_SLOT_TIMEOUT` (`0.6s`/`0.4s` in test bodies) margins must not be tightened.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, or source-reading assertions.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | Medium | Low | Performance | `tests/test_ipd_lint.py` (30.71s) re-evaluates `ipd_schema.e_item_density_advisory` 12,822 times per shard on identical action strings and re-parses YAML front matter via `artifact_meta.read_text` 2,460 times per shard across the 3 lint checkpoints. |
| F-02 | Medium | Low | Performance | `tests/test_attributable_typecheck.py` (22.13s) runs per-test base-repo `git add` and `git commit` calls and spawns 3 subprocesses in `StagedHookTests` where 2 cases can run `typecheck_gate.staged_main` in-process alongside 1 real subprocess boundary test. |
| F-03 | Low | Low | Performance / Reliability | `tests/test_hang_guard_budget.py` (18.48s) and `tests/test_suite_slot_lock.py` (25.60s) spend most of their time in irreducible real OS timer, `SIGKILL`, and heartbeat waits; only nested-pytest plugin overhead can be trimmed safely without introducing load flakiness. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Memoize e_item_density_advisory and avoid redundant read_text parses in ipd_lint.py"] --> E5["E-05: Commit changes, measure timings, run mypy, and run 4 mutation probes"]
    E2["E-02: Cache base repo and migrate 2 StagedHookTests in test_attributable_typecheck.py"] --> E5
    E3["E-03: Add -p no:randomly -p no:cacheprovider to nested pytest in test_hang_guard_budget.py"] --> E5
    E4["E-04: Audit test_suite_slot_lock.py preserving OS lock and heartbeat margins"] --> E5
```

1. **`agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`, and `tests/test_ipd_lint.py` (Remediation Risk: Low):** Add `@functools.lru_cache(maxsize=4096)` to `e_item_density_advisory` and memoize `artifact_meta.read_text(text, record_type="ipd")` via a bounded `@functools.lru_cache(maxsize=512)` helper inside `lint_text`'s `if state is None:` branch (preserving `state_from_read_text = True` and `_fence_guard` semantics), keeping all diagnostics identical.
2. **`tests/test_attributable_typecheck.py` (Remediation Risk: Low):** Cache the committed base repo per worker in `_RepoCase` (registered with `tests/support.py::register_process_tempdir`, copying `self._mypy_seed` after cloning) and keep 1 real subprocess test in `StagedHookTests` while routing the other 2 through `typecheck_gate.staged_main` in-process.
3. **`tests/test_hang_guard_budget.py` and `tests/test_suite_slot_lock.py` (Remediation Risk: Low):** Add `-p no:randomly -p no:cacheprovider` to `_run_pytest_subprocess` in `tests/test_hang_guard_budget.py` and (if safe) to `fallback_proc` and `override_proc` in `tests/test_suite_slot_lock.py::test_unit_tests_calling_run_suite_check_ignore_held_host_slots`, while strictly preserving all OS timer, `SIGKILL`, and heartbeat margins.
4. **Commit, timing, type-check, and mutation proof (Remediation Risk: Low):** Commit via `aw commit`, verify `mypy` and before/after `pytest -m ""` timings, and run all four post-commit `tools/mutation_probe.py` checks.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff3` Order 06 (`17fej-puq13`).
  - Carrier: 17fej-puq13

## Scope check

- Over-scope: none. Declared `scope_paths` contain only the 2 lint engine modules (`agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`) and the 4 remaining target suites (`tests/test_ipd_lint.py`, `tests/test_attributable_typecheck.py`, `tests/test_hang_guard_budget.py`, `tests/test_suite_slot_lock.py`).
- Under-scope: none. Covers backlog `38fax-dub38` items #8, #12, #14, and #19 with honest treatment of irreducible OS timer/lock margins and post-commit `tools/mutation_probe.py` proof.

## Required tests / validation

- Before and after `python3 -m pytest -m ""` pass counts and wall-clock timings for `tests/test_ipd_lint.py`, `tests/test_attributable_typecheck.py`, `tests/test_hang_guard_budget.py`, `tests/test_suite_slot_lock.py`, and `tests/test_ipd_schema.py`.
- `python3 -m mypy agent_workflows` (0 issues).
- Four post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, and `"verdict": "killed"`.

## Spec / documentation sync

N/A: memoizes a pure internal helper in `ipd_schema.py`, avoids redundant front-matter re-reads in `ipd_lint.py`, and trims test-fixture overhead; no command-line interface (CLI) flags, diagnostics, specs, or user documentation change.

## Open questions

No open questions. Backlog `38fax-dub38`, executed `57nig-ven20`, and executed `47fes-tid84` establish the non-weakening rules, load-sensitivity constraints, and mutation-probe protocol.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_ipd_lint.py` and `python3 -m pytest -m "" tests/test_ipd_schema.py` pass counts and wall-clock timings (re-derived at execution time) confirming 0 failures, zero existing tests removed (collected count after >= before), preserved live-corpus neutrality across `ContinuationSubfieldOutcomeTests` shards 0 through 3 and density-advisory checks, and measurable speedup across those shards.
  - Observed evidence:
    BEFORE (`ae9898561`):
    ```text
    $ python3 -m pytest -m "" --durations=10 tests/test_ipd_lint.py
    ........................................................................ [ 75%]
    .......................                                                  [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= slowest 10 durations =============================
    9.32s call     tests/test_ipd_lint.py::AllRootRegressionTests::test_all_bare_in_this_repo_retains_baseline_exit_code
    4.69s call     tests/test_ipd_lint.py::ReadinessRequiredTests::test_every_nonterminal_plan_at_gated_status_carries_readiness
    4.22s call     tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests::test_corpus_verdict_neutrality_delta_shard_3
    4.12s call     tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests::test_corpus_verdict_neutrality_delta_shard_1
    4.07s call     tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests::test_corpus_verdict_neutrality_delta_shard_0
    4.07s call     tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests::test_corpus_verdict_neutrality_delta_shard_2
    95 passed in 16.10s

    $ python3 -m pytest -m "" tests/test_ipd_schema.py
    ..................................                                       [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    34 passed in 7.02s
    ```
    AFTER (`6424af0aa`):
    ```text
    $ python3 -m pytest -m "" --durations=10 tests/test_ipd_lint.py
    ........................................................................ [ 74%]
    .........................                                                [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= slowest 10 durations =============================
    5.54s call     tests/test_ipd_lint.py::AllRootRegressionTests::test_all_bare_in_this_repo_retains_baseline_exit_code
    4.65s call     tests/test_ipd_lint.py::ReadinessRequiredTests::test_every_nonterminal_plan_at_gated_status_carries_readiness
    1.87s call     tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests::test_corpus_verdict_neutrality_delta_shard_1
    1.86s call     tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests::test_corpus_verdict_neutrality_delta_shard_3
    1.86s call     tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests::test_corpus_verdict_neutrality_delta_shard_0
    1.80s call     tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests::test_corpus_verdict_neutrality_delta_shard_2
    97 passed in 13.23s

    $ python3 -m pytest -m "" tests/test_ipd_schema.py
    ..................................                                       [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    34 passed in 4.95s
    ```
    Summary: `tests/test_ipd_lint.py` went from 95 passed in 16.10s to 97 passed (+2 new behavioral tests in `MemoizedLintAndDensityTests`) in 13.23s (-17.8%), with `ContinuationSubfieldOutcomeTests` shards 0 through 3 dropping from 4.07s-4.22s (16.48s cumulative) to 1.80s-1.87s (7.39s cumulative, -55.2%) and `AllRootRegressionTests::test_all_bare_in_this_repo_retains_baseline_exit_code` dropping from 9.32s to 5.54s (-40.6%). `tests/test_ipd_schema.py` went from 34 passed in 7.02s to 34 passed in 4.95s (-29.5%). 0 failures, 0 removed tests.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_attributable_typecheck.py` pass counts and wall-clock timings (re-derived at execution time) confirming 0 failures, zero existing tests removed (collected count after >= before), preserved `@pytest.mark.core` selection, preserved real-`mypy` attribution and subprocess hook boundary on `tests/test_attributable_typecheck.py::StagedHookTests.test_staging_a_new_error_refuses_the_commit`, and measurable speedup.
  - Observed evidence:
    BEFORE (`ae9898561`):
    ```text
    $ python3 -m pytest -m "" tests/test_attributable_typecheck.py
    ....................                                                     [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    20 passed in 5.29s
    ```
    AFTER (`6424af0aa`):
    ```text
    $ python3 -m pytest -m "" tests/test_attributable_typecheck.py
    ....................                                                     [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    20 passed in 2.83s

    $ python3 -m pytest -m core tests/test_attributable_typecheck.py
    ..                                                                       [100%]
    NOTE: 18 tests were deselected by -m/-k and did not run (filtered by marker expression: 'core')
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    2 passed in 1.64s

    $ python3 -m unittest tests.test_attributable_typecheck.CompareTreesTests.test_clean_head_is_ok tests.test_attributable_typecheck.StagedHookTests.test_an_unstaged_broken_edit_does_not_block_a_clean_staged_change
    ..
    Ran 2 tests in 2.560s
    OK
    ```
    Summary: wall time dropped from 5.29s to 2.83s (-46.5%), 20 passed before and after (0 failures, 0 removed tests), `@pytest.mark.core` selection preserved (2 passed), `test_staging_a_new_error_refuses_the_commit` continues executing `_run_hook` subprocess boundary, and cold `unittest` path (`_mypy_seed is None`) passed.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_hang_guard_budget.py` pass counts and wall-clock timings (re-derived at execution time) confirming 0 failures, zero existing tests removed (collected count after >= before; 9 tests at authoring), and all POSIX `ITIMER_PROF` / `ITIMER_REAL` CPU-spin, syscall-spin, sleep, deadlock, subprocess-loop, `AW_TEST_TIMEOUT=0`, `@pytest.mark.timeout`, and `-n 2` xdist behaviors passing with unchanged timeout/sleep budgets.
  - Observed evidence:
    BEFORE (`ae9898561`):
    ```text
    $ python3 -m pytest -m "" tests/test_hang_guard_budget.py
    .........                                                                [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    9 passed in 8.26s
    ```
    AFTER (`6424af0aa`):
    ```text
    $ python3 -m pytest -m "" tests/test_hang_guard_budget.py
    .........                                                                [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    9 passed in 7.24s
    ```
    Summary: wall time dropped from 8.26s to 7.24s (-12.3%), 9 passed before and after (0 failures, 0 removed tests), with all `AW_TEST_TIMEOUT`, `AW_TEST_WALL_TIMEOUT`, sleep durations, spin loops, and `-n 2` xdist checks unchanged.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste actual `python3 -m pytest -m "" tests/test_suite_slot_lock.py` output (re-derived at execution time) confirming 0 failures, zero existing tests removed (collected count after >= before; 9 tests at authoring), and all multi-process slot serialization, timeout fallback, nested guard, heartbeat observer, `SIGKILL` recovery, host stall-watchdog e2e, and `AW_SUITE_LOCK_DIR` isolation behaviors passing with unchanged `_HB_SECS`/`_STALL_SECS`/`AW_SUITE_SLOT_TIMEOUT` margins (plus `--scope-ack` note if `tests/test_suite_slot_lock.py` remained unmodified).
  - Observed evidence:
    BEFORE (`ae9898561`):
    ```text
    $ python3 -m pytest -m "" tests/test_suite_slot_lock.py
    .........                                                                [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    9 passed in 10.75s
    ```
    AFTER (`6424af0aa`, nested `-p no:randomly -p no:cacheprovider` added to `fallback_proc` and `override_proc`):
    ```text
    $ python3 -m pytest -m "" tests/test_suite_slot_lock.py
    .........                                                                [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    9 passed in 8.93s
    ```
    AFTER (`efe17bdd5`, lazy `runner_shared.INTEGRATION_LOCK_PROGRESS_SECONDS` import in `agent_workflows/suite_cache.py`):
    ```text
    $ python3 -m pytest -m "" tests/test_suite_slot_lock.py
    .........                                                                [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    9 passed in 8.56s

    $ python3 -m pytest -m "" tests/test_suite_cache.py
    ....................                                                     [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    20 passed in 12.28s
    ```
    Summary: wall time dropped from 10.75s to 8.93s (-16.9%) after the nested plugin flags and to 8.56s (-20.4%) after deferring the eager `runner_shared` import in `agent_workflows/suite_cache.py`, 9 passed before and after (0 failures, 0 removed tests), with all `_HB_SECS`, `_STALL_SECS`, `AW_SUITE_SLOT_TIMEOUT`, `SIGKILL`, and lock timing margins unchanged.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-04` commit, `python3 -m mypy agent_workflows` (0 issues), and actual JSON outputs from all four post-commit `python3 tools/mutation_probe.py <target> --op <op> --format json -- -n auto -m "" <test_file>` runs (`agent_workflows/ipd_schema.py::e_item_density_advisory` `--op return-none` against `tests/test_ipd_lint.py`, `agent_workflows/ipd_lint.py::check_density` `--op return-none` against `tests/test_ipd_lint.py`, `agent_workflows/typecheck_gate.py::compare_trees` `--op return-none` against `tests/test_attributable_typecheck.py`, and `agent_workflows/suite_cache.py::suite_slot` `--op raise` against `tests/test_suite_slot_lock.py`) showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
    Post-code-change commits: `6424af0aaf33e07e74ea279673737cd7eb1e6137` (declared scope paths) and `efe17bdd53e084fa86ee6be4ee922306cc91d781` (out-of-scope lazy-import fix in `agent_workflows/suite_cache.py`, recorded with `--scope-reason` to prevent bytecode-disabled `tools/mutation_probe.py` subprocess import timeouts).
    ```text
    $ git rev-parse HEAD
    efe17bdd53e084fa86ee6be4ee922306cc91d781

    $ python3 -m mypy agent_workflows
    agent_workflows/cli.py:1469: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1571: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1595: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1601: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1661: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    Success: no issues found in 262 source files
    ```
    Post-commit mutation probes (`tools/mutation_probe.py` on `efe17bdd53e084fa86ee6be4ee922306cc91d781`):
    ```json
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "efe17bdd53e084fa86ee6be4ee922306cc91d781", "mutant_failing": 5, "newly_failing": ["tests.test_ipd_lint.CitationAnchorAdvisoryTests::test_the_new_advisory_is_visible_in_default_human_output", "tests.test_ipd_lint.DensityAdvisoryLintTests::test_cli_agent_output_emits_advisory_record_with_clean_outcome", "tests.test_ipd_lint.DensityAdvisoryLintTests::test_cli_human_output_emits_advisory_line", "tests.test_ipd_lint.DensityAdvisoryLintTests::test_the_density_heuristic_advises_without_ever_gating", "tests.test_ipd_lint.MemoizedLintAndDensityTests::test_repeated_e_item_density_advisory_returns_identical_results"], "newly_failing_total": 5, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_ipd_lint.py"], "target": "agent_workflows/ipd_schema.py::e_item_density_advisory", "verdict": "killed", "wall_s": 88.98}
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "efe17bdd53e084fa86ee6be4ee922306cc91d781", "mutant_failing": 58, "newly_failing": ["tests.test_ipd_lint.AgentOutputTests::test_agent_output_is_agent_v1_jsonl_no_prose", "tests.test_ipd_lint.AllRootRegressionTests::test_all_bare_in_this_repo_retains_baseline_exit_code", "tests.test_ipd_lint.AllRootRegressionTests::test_all_root_with_broken_plan_exits_1", "tests.test_ipd_lint.AllRootRegressionTests::test_all_root_with_conforming_plan_exits_0", "tests.test_ipd_lint.AwNamespacedLintHintTests::test_missing_readiness_hint_names_aw_plan_review", "tests.test_ipd_lint.CheckpointPhaseTests::test_every_phase_imposes_exactly_its_own_demands", "tests.test_ipd_lint.CitationAnchorAdvisoryTests::test_the_216rgg_drifted_citations_flag_while_its_compliant_bullet_does_not", "tests.test_ipd_lint.CitationAnchorAdvisoryTests::test_the_new_advisory_is_visible_in_default_human_output", "tests.test_ipd_lint.CitationAnchorAdvisoryTests::test_the_rule_flags_a_missing_anchor_and_never_the_digits", "tests.test_ipd_lint.CitationAnchorsOnDemandTests::test_citation_anchors_flag_preserves_conformance_disposition_and_exit_code", "tests.test_ipd_lint.CitationAnchorsOnDemandTests::test_citation_anchors_flag_reports_pre_cutover_bare_citation_advisory", "tests.test_ipd_lint.CitationAnchorsOnDemandTests::test_post_cutover_plan_behaves_identically_with_and_without_flag", "tests.test_ipd_lint.CitationAnchorsOnDemandTests::test_unflagged_lint_suppresses_pre_cutover_bare_citation_advisory", "tests.test_ipd_lint.CommonMarkFenceParsingTests::test_empty_four_backtick_evidence_rejected_at_pre_transition", "tests.test_ipd_lint.CommonMarkFenceParsingTests::test_four_backtick_diff_regression_86yuv_bon73", "tests.test_ipd_lint.ContinuationSubfieldOutcomeTests::test_continuation_outcomes_table", "tests.test_ipd_lint.ContinuationSubfieldOutcomeTests::test_corpus_verdict_neutrality_delta_shard_0", "tests.test_ipd_lint.ContinuationSubfieldOutcomeTests::test_corpus_verdict_neutrality_delta_shard_1", "tests.test_ipd_lint.ContinuationSubfieldOutcomeTests::test_corpus_verdict_neutrality_delta_shard_2", "tests.test_ipd_lint.ContinuationSubfieldOutcomeTests::test_corpus_verdict_neutrality_delta_shard_3"], "newly_failing_total": 58, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_ipd_lint.py"], "target": "agent_workflows/ipd_lint.py::check_density", "verdict": "killed", "wall_s": 126.43}
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "efe17bdd53e084fa86ee6be4ee922306cc91d781", "mutant_failing": 10, "newly_failing": ["tests.test_attributable_typecheck.CompareTreesTests::test_a_new_error_is_reported_and_an_inherited_one_is_not", "tests.test_attributable_typecheck.CompareTreesTests::test_a_second_copy_of_an_inherited_error_counts_as_new", "tests.test_attributable_typecheck.CompareTreesTests::test_clean_head_is_ok", "tests.test_attributable_typecheck.CompareTreesTests::test_error_present_in_base_is_inherited_even_when_its_line_moves", "tests.test_attributable_typecheck.LaneIntegrationTypecheckTests::test_full_integration_merges_a_lane_over_an_inherited_error", "tests.test_attributable_typecheck.LaneIntegrationTypecheckTests::test_lane_branched_from_a_red_main_is_NOT_refused_for_mains_error", "tests.test_attributable_typecheck.LaneIntegrationTypecheckTests::test_lane_that_adds_an_error_is_refused_naming_only_its_error", "tests.test_attributable_typecheck.StagedHookTests::test_an_error_already_on_HEAD_does_not_block_an_unrelated_commit", "tests.test_attributable_typecheck.StagedHookTests::test_an_unstaged_broken_edit_does_not_block_a_clean_staged_change", "tests.test_attributable_typecheck.StagedHookTests::test_staging_a_new_error_refuses_the_commit"], "newly_failing_total": 10, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_attributable_typecheck.py"], "target": "agent_workflows/typecheck_gate.py::compare_trees", "verdict": "killed", "wall_s": 47.6}
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "efe17bdd53e084fa86ee6be4ee922306cc91d781", "mutant_failing": 6, "newly_failing": ["tests.test_suite_slot_lock::test_dead_holder_frees_slot_despite_leftover_file", "tests.test_suite_slot_lock::test_nested_guard_with_and_without_marker", "tests.test_suite_slot_lock::test_slot_timeout_runs_anyway_with_warning", "tests.test_suite_slot_lock::test_two_slots_concurrent_and_third_waits", "tests.test_suite_slot_lock::test_two_subprocesses_serialize_and_print_waiting_line", "tests.test_suite_slot_lock::test_unit_tests_calling_run_suite_check_ignore_held_host_slots"], "newly_failing_total": 6, "operator": "raise", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_suite_slot_lock.py"], "target": "agent_workflows/suite_cache.py::suite_slot", "verdict": "killed", "wall_s": 64.89}
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 78vih-vim66 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`, `tests/test_ipd_lint.py`, `tests/test_attributable_typecheck.py`, `tests/test_hang_guard_budget.py`, and `tests/test_suite_slot_lock.py`. Justify any out-of-scope edit at finalize with `--scope-reason`; acknowledge any unmodified declared path (such as `tests/test_suite_slot_lock.py` if no safe edit applies) with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 78vih-vim66 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 78vih-vim66 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
