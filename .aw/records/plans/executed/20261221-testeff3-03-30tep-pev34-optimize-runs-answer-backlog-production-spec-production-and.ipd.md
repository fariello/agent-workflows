---
id: 30tep-pev34
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/30tep-pev34.jsonl; use `aw show 30tep-pev34`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize runs-answer, backlog-production, spec-production, and production-correction-turn suites

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Reduce subprocess and per-test git-setup overhead across four slow runner and command-line interface (CLI) suites outside Wave 2 (`tests/test_runs_answer.py`, `tests/test_backlog_production.py`, `tests/test_spec_production.py`, and `tests/test_production_correction_turn.py`) using `tests/support.py::run_cli_inproc`, `tests/support.py::clone_template_git_repo`, and `tests/support.py::inproc_pinned_cli` (proposed), added by Order 02 `48nes-neh55`, without weakening defect detection. This Implementation Plan Document (IPD) is Order 03 of plan Set `testeff3` (orchestrated by `77meg-kiq16`), implementing Wave 3 thorough-suite speedup work for backlog item `38fax-dub38`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Migrate `tests/test_runs_answer.py` onto cached templates and `run_cli_inproc`

- [x] E-01 Optimize `tests/test_runs_answer.py`:
  1. Replace per-test `git init`, `git config`, and initial `git commit` inside `tests/test_runs_answer.py::_create_test_repo` with a per-worker cached committed base repository template built on `tests/support.py::clone_template_git_repo` (registering its temporary directory with `tests/support.py::register_process_tempdir` and filtering transient git lock files on copy).
  2. Migrate single-threaded `_run_cli` invocations onto `tests/support.py::run_cli_inproc` (passing `cwd=repo`, `input=input_str`, and an environment copy with `CI` and `AW_NONINTERACTIVE` removed plus any `extra_env` merged, returning a `RunResult` carrying `.returncode`, `.stdout`, and `.stderr`).
  3. Keep `tests/test_runs_answer.py::test_live_run_questions_and_answer_with_barrier` strictly on a real subprocess helper (`_run_cli_subprocess`, passing `env=env` explicitly): that test executes `oc_runipd.run_queue` under `coordinator_role()` in a background thread while the main thread invokes the CLI, so calling `run_cli_inproc` there would race on process-global `os.environ`, `os.chdir`, and `sys.stdin`/`sys.stdout`/`sys.stderr`. Keeping it on a real subprocess both prevents that thread race and preserves an end-to-end subprocess CLI boundary test.
  - Depends on: none
  - Expected outcome: All tests in `tests/test_runs_answer.py` pass with 0 failures, zero existing tests removed, identical assertions (including American National Standards Institute (ANSI) color/plain output, interactive stdin handling, `--agent` schema validation, and the subprocess live-run barrier test), and a substantial wall-clock reduction from the 22.04s baseline.
  - Execution state: performed

### Task group 2: Optimize backlog-production, spec-production, and production-correction-turn suites

- [x] E-02 Optimize `tests/test_backlog_production.py`: replace `tests/test_backlog_production.py::_make_test_repo`'s per-test `copy_template_repo` + `RecordBuilder.release` + `git add` + `git commit` with a per-worker cached committed base repository template built on `tests/support.py::clone_template_git_repo` (registered with `tests/support.py::register_process_tempdir`, filtering transient git lock files on copy, with `metadata_schema: 2`, `README.md`, and synthetic fixture release "rel001" already committed). Migrate the direct `python3 -m agent_workflows backlog set` call in `TestBacklogProductionUnitE10` onto `tests/support.py::run_cli_inproc`. Add `setUp` methods to `TestBacklogProductionE07`, `TestBacklogProductionE08`, and `TestBacklogProductionE09` (which currently have no `setUp`) to enter `tests/support.py::inproc_pinned_cli` (proposed) (added by `48nes-neh55`) and patch `agent_workflows.runner_shared.start_suite_baseline` where suite-baseline execution is not under test (both unwound via `addCleanup`). Preserve all host-pair (`oc` and `agy`), rollback, and verifier assertions.
  - Depends on: none
  - Expected outcome: All tests in `tests/test_backlog_production.py` pass with 0 failures, zero existing tests removed, preserved coverage across `TestBacklogProductionE07`, `TestBacklogProductionE08`, `TestBacklogProductionE09`, and `TestBacklogProductionUnitE10` on both hosts, and measurable wall-clock reduction from the 21.06s baseline.
  - Execution state: performed

- [x] E-03 Optimize `tests/test_spec_production.py`: replace `tests/test_spec_production.py::_make_test_repo`'s per-test `copy_template_repo` + `git add` + `git commit` with a per-worker cached committed base repository template built on `tests/support.py::clone_template_git_repo` (registered with `tests/support.py::register_process_tempdir` and filtering transient git lock files on copy). Unit tests in `TestSpecProductionUnitE10` already call `cli.main` in-process; add `setUp` methods to the end-to-end spec-production classes (`TestSpecProductionE08`, `TestSpecProductionLifecycleArmAndReportE09`, `TestActionPlanEnforcementE07`, and `TestSpecProductionDeferredAndTracePrompt`, which currently have no `setUp`) to enter `tests/support.py::inproc_pinned_cli` (proposed) and patch `agent_workflows.runner_shared.start_suite_baseline` where not under test (unwound via `addCleanup`). Preserve all host-pair (`oc` and `agy`), `run_suite_check` non-invocation checks, and verifier assertions.
  - Depends on: none
  - Expected outcome: All tests in `tests/test_spec_production.py` pass with 0 failures, zero existing tests removed, preserved coverage across both hosts, and measurable wall-clock reduction from the 17.68s baseline.
  - Execution state: performed

- [x] E-04 Optimize `tests/test_production_correction_turn.py`: replace `tests/test_production_correction_turn.py::_make_test_repo`'s per-test `copy_template_repo` + `git add` + `git commit` with a per-worker cached committed base repository template built on `tests/support.py::clone_template_git_repo` (registered with `tests/support.py::register_process_tempdir` and filtering transient git lock files on copy). Add a `setUp` method to `TestProductionCorrectionTurn` (which currently has no `setUp`) to enter `tests/support.py::inproc_pinned_cli` (proposed) and patch `agent_workflows.runner_shared.start_suite_baseline` where not under test (both unwound via `addCleanup`). Preserve all eight correction-turn and review-orchestrator scenarios across both hosts (`oc` and `agy`).
  - Depends on: none
  - Expected outcome: All tests in `tests/test_production_correction_turn.py` pass with 0 failures, zero existing tests removed, preserved coverage of `test_e03_review_orchestrator_fixed_and_exhausted` and sibling cases across both hosts, and measurable wall-clock reduction from the 18.90s baseline.
  - Execution state: performed

### Task group 3: Commit, verify timings, and run post-commit mutation probes

- [x] E-05 Commit the `E-01` through `E-04` edits via `aw commit 30tep-pev34 -- tests/test_runs_answer.py tests/test_backlog_production.py tests/test_spec_production.py tests/test_production_correction_turn.py` (required because `tools/mutation_probe.py::probe` creates its isolated worktree from committed `HEAD`). Run `python3 -m mypy agent_workflows`, measure before-and-after `python3 -m pytest -m ""` timings across all four files, and run post-commit `tools/mutation_probe.py` against four representative production targets: (1) `agent_workflows/question_inbox.py::write_answer` (`--op return-none`) against `tests/test_runs_answer.py`, (2) `agent_workflows/production_checks.py::backlog_graduate_count` (`--op return-none`) against `tests/test_backlog_production.py`, (3) `agent_workflows/production_checks.py::spec_plan_count` (`--op return-none`) against `tests/test_spec_production.py`, and (4) `agent_workflows/runner_shared.py::production_set_retry_decision` (`--op return-none`) against `tests/test_production_correction_turn.py`. Because prerequisite `48nes-neh55` will have reached `executed/` before this plan runs, update `- Carrier: 48nes-neh55` in `## Deferred / out of scope (with reason)` to `- Carrier-Evidence: <executed path of 48nes-neh55>` per `.aw/records/plans/README.md#Discharged carriers and the Carrier-Evidence remedy` before finalization.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, all four suites show measurable wall-time reductions with 0 failures, all four post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`, and the discharged `48nes-neh55` carrier is updated to `- Carrier-Evidence:` before finalize.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Static analysis and profiling of the four target files showed: `tests/test_runs_answer.py` spawns 60 `subprocess.run([sys.executable, "-m", "agent_workflows", ...])` calls plus per-test `git init` and `git commit` (`_create_test_repo`), with `test_live_run_questions_and_answer_with_barrier` running `oc_runipd.run_queue` in a background thread (so that test must stay on real subprocesses); `tests/test_backlog_production.py` spawns 41 `subprocess.run` calls (including `_run_backlog_setter` pinned Python subprocesses taking 0.81s per test and a direct `python3 -m agent_workflows backlog set` call in `TestBacklogProductionUnitE10`) and 19 commits; `tests/test_spec_production.py` spawns 54 `subprocess.run` calls and 23 commits (unit tests already use `cli.main`); `tests/test_production_correction_turn.py` spawns 23 `subprocess.run` calls and 10 commits (`test_e03_review_orchestrator_fixed_and_exhausted` at 6.92s).
- Order 02 (`48nes-neh55`) introduces the opt-in `tests/support.py::inproc_pinned_cli` (proposed) seam; this plan depends on `executed:48nes-neh55` so the seam is guaranteed on `HEAD` before execution begins.
- `tests/support.py::run_cli_inproc` accepts `input=str`, `cwd`, `env`, and `env_overrides`, and restores `os.getcwd()`, `os.environ`, `sys.argv`, and `sys.stdin` in a `finally` block.
- `tools/mutation_probe.py::probe` checks out committed `HEAD` into a detached temporary worktree, so `E-01` through `E-04` must be committed before running `E-05`.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, or source-reading assertions.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `tests/test_runs_answer.py` (22.04s) invokes `python3 -m agent_workflows` as a subprocess 60 times and runs `git init` plus `git commit` on every test instead of using `tests/support.py::run_cli_inproc` (for single-threaded tests) and a worker-cached committed template repository. |
| F-02 | Medium | Low | Performance | `tests/test_backlog_production.py` (21.06s), `tests/test_spec_production.py` (17.68s), and `tests/test_production_correction_turn.py` (18.90s) repeat base-repository setup commits per test and spawn cold pinned Python subprocesses (`_run_backlog_setter`, `_run_spec_setter`, `demote_outcome`, `rereview_outcome`) on every production and correction turn. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Migrate test_runs_answer.py onto cached template and run_cli_inproc"] --> E5["E-05: Commit changes, measure timings, run mypy, and run 4 mutation probes"]
    E2["E-02: Migrate test_backlog_production.py onto cached template and inproc_pinned_cli"] --> E5
    E3["E-03: Migrate test_spec_production.py onto cached template and inproc_pinned_cli"] --> E5
    E4["E-04: Migrate test_production_correction_turn.py onto cached template and inproc_pinned_cli"] --> E5
```

1. **`tests/test_runs_answer.py` (Remediation Risk: Low):** Cache the base committed repository per worker on `clone_template_git_repo` (with `register_process_tempdir` cleanup) and switch single-threaded `_run_cli` calls to `tests/support.py::run_cli_inproc`, while keeping `test_live_run_questions_and_answer_with_barrier` on a real subprocess helper to avoid a background-thread `os.environ`/`os.chdir` race and preserve an end-to-end subprocess boundary test.
2. **`tests/test_backlog_production.py`, `tests/test_spec_production.py`, and `tests/test_production_correction_turn.py` (Remediation Risk: Low):** Cache each module's committed base fixture repository per worker on `clone_template_git_repo` (with `register_process_tempdir` cleanup), migrate the direct `backlog set` CLI call in `TestBacklogProductionUnitE10` to `run_cli_inproc`, and add `setUp` methods (unwound via `addCleanup`) enabling `tests/support.py::inproc_pinned_cli` (proposed) and `start_suite_baseline` patching across the end-to-end classes.
3. **Commit, timing, carrier update, and mutation proof (Remediation Risk: Low):** Commit via `aw commit`, verify before/after `pytest -m ""` timings and `mypy`, run all four post-commit `tools/mutation_probe.py` checks, and update discharged `- Carrier: 48nes-neh55` to `- Carrier-Evidence:` before finalize.

## Deferred / out of scope (with reason)

- `tests/support.py::inproc_pinned_cli` (proposed) implementation: owned by prerequisite Set `testeff3` Order 02 (`48nes-neh55`).
  - Carrier-Evidence: .aw/records/plans/executed/20261221-testeff3-02-48nes-neh55-add-opt-in-inproc-pinned-cli-seam-and-optimize-fix-it-merge.ipd.md
- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff3` Order 06 (`17fej-puq13`).
  - Carrier: 17fej-puq13

## Scope check

- Over-scope: none. Declared `scope_paths` contain only the 4 target test files (`tests/test_runs_answer.py`, `tests/test_backlog_production.py`, `tests/test_spec_production.py`, and `tests/test_production_correction_turn.py`) and zero production files.
- Under-scope: none. Covers backlog `38fax-dub38` items #15, #16, #18, and #20 with post-commit `tools/mutation_probe.py` proof on every file.

## Required tests / validation

- Before and after `python3 -m pytest -m ""` pass counts and wall-clock timings for `tests/test_runs_answer.py`, `tests/test_backlog_production.py`, `tests/test_spec_production.py`, and `tests/test_production_correction_turn.py`.
- `python3 -m mypy agent_workflows` (0 issues).
- Four post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, and `"verdict": "killed"`.

## Spec / documentation sync

N/A: optimizes internal test fixtures and CLI invocations only; no production behavior, specs, or user documentation change.

## Open questions

No open questions. Backlog `38fax-dub38`, Order 02 (`48nes-neh55`), and executed Set `testeff2` establish all migration patterns and verification requirements.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_runs_answer.py` pass counts and wall-clock timings (re-derived at execution time) confirming 0 failures, zero existing tests removed (collected count after >= before), preserved ANSI/plain output, interactive stdin, `--agent` schema, and subprocess `test_live_run_questions_and_answer_with_barrier` behaviors, and measurable speedup from the 22.04s baseline.
  - Observed evidence:
    BEFORE (`9840977d5`):
    ```text
    $ python3 -m pytest -m "" tests/test_runs_answer.py
    ...............                                                          [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    15 passed in 11.01s
    ```
    AFTER (`4482a643c`):
    ```text
    $ python3 -m pytest -m "" tests/test_runs_answer.py
    ...............                                                          [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    15 passed in 3.76s
    ```
    Wall time reduced from 11.01s to 3.76s (-65.8%), 15 passed before and after (0 failures, 0 removed tests, 0 unlisted slow tests); `test_live_run_questions_and_answer_with_barrier` remains on `_run_cli_subprocess` with explicit `env=env`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_backlog_production.py` pass counts and wall-clock timings (re-derived at execution time) confirming 0 failures, zero existing tests removed (collected count after >= before), preserved backlog dispatch, rollback, cross-tree, and verifier behaviors across both hosts, and measurable speedup from the 21.06s baseline.
  - Observed evidence:
    BEFORE (`9840977d5`):
    ```text
    $ python3 -m pytest -m "" tests/test_backlog_production.py
    .................                                                        [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    17 passed in 7.84s
    ```
    AFTER (`4482a643c`):
    ```text
    $ python3 -m pytest -m "" tests/test_backlog_production.py
    .................                                                        [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    17 passed in 5.82s
    ```
    Wall time reduced from 7.84s to 5.82s (-25.8%), 17 passed before and after (0 failures, 0 removed tests, 0 unlisted slow tests).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_spec_production.py` pass counts and wall-clock timings (re-derived at execution time) confirming 0 failures, zero existing tests removed (collected count after >= before), preserved spec-production, `run_suite_check` non-invocation, and verifier behaviors across both hosts, and measurable speedup from the 17.68s baseline.
  - Observed evidence:
    BEFORE (`9840977d5`):
    ```text
    $ python3 -m pytest -m "" tests/test_spec_production.py
    ........................                                                 [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    24 passed in 6.81s
    ```
    AFTER (`4482a643c`):
    ```text
    $ python3 -m pytest -m "" tests/test_spec_production.py
    ........................                                                 [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    24 passed in 4.76s
    ```
    Wall time reduced from 6.81s to 4.76s (-30.1%), 24 passed before and after (0 failures, 0 removed tests, 0 unlisted slow tests).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_production_correction_turn.py` pass counts and wall-clock timings (re-derived at execution time) confirming 0 failures, zero existing tests removed (collected count after >= before), preserved correction-turn and review-orchestrator behaviors across both hosts, and measurable speedup from the 18.90s baseline.
  - Observed evidence:
    BEFORE (`9840977d5`):
    ```text
    $ python3 -m pytest -m "" tests/test_production_correction_turn.py
    ..........                                                               [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    10 passed in 10.72s
    ```
    AFTER (`4482a643c`):
    ```text
    $ python3 -m pytest -m "" tests/test_production_correction_turn.py
    ..........                                                               [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    10 passed in 5.27s
    ```
    Wall time reduced from 10.72s to 5.27s (-50.8%), 10 passed before and after (0 failures, 0 removed tests, 0 unlisted slow tests).
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-04` commit, `python3 -m mypy agent_workflows` (0 issues), confirmation that `- Carrier: 48nes-neh55` was updated to `- Carrier-Evidence:` once `48nes-neh55` reached `executed/`, and actual JSON outputs from all four post-commit `python3 tools/mutation_probe.py <target> --op return-none --format json -- -n auto -m "" <test_file>` runs (`agent_workflows/question_inbox.py::write_answer` against `tests/test_runs_answer.py`, `agent_workflows/production_checks.py::backlog_graduate_count` against `tests/test_backlog_production.py`, `agent_workflows/production_checks.py::spec_plan_count` against `tests/test_spec_production.py`, and `agent_workflows/runner_shared.py::production_set_retry_decision` against `tests/test_production_correction_turn.py`) showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
    Post-`E-04` commit and type check:
    ```text
    $ git rev-parse HEAD
    4482a643cf665c4d593b33dc832380c288902e8e

    $ python3 -m mypy agent_workflows
    Success: no issues found in 262 source files
    ```
    Discharged carrier update: removed `- Carrier: 48nes-neh55` under `## Deferred / out of scope (with reason)`, retaining `- Carrier-Evidence: .aw/records/plans/executed/20261221-testeff3-02-48nes-neh55-add-opt-in-inproc-pinned-cli-seam-and-optimize-fix-it-merge.ipd.md`.
    Post-commit mutation probes (`tools/mutation_probe.py`):
    ```json
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "4482a643cf665c4d593b33dc832380c288902e8e", "mutant_failing": 11, "newly_failing": ["tests.test_runs_answer::test_live_run_questions_and_answer_with_barrier", "tests.test_runs_answer::test_runs_answer_and_questions_surface_earlier_exchange_and_linkage", "tests.test_runs_answer::test_runs_answer_cli_group_and_replace", "tests.test_runs_answer::test_runs_answer_cli_replace_single_question", "tests.test_runs_answer::test_runs_answer_color_flags_style_question_and_keep_answer_recording", "tests.test_runs_answer::test_runs_answer_displays_artifact_context_and_reprompts_out_of_range_numeric", "tests.test_runs_answer::test_runs_answer_interactive_and_ansi_stripped", "tests.test_runs_answer::test_runs_answer_interactive_eof_preserves_earlier", "tests.test_runs_answer::test_runs_answer_interactive_existing_answer_skip_confirm_and_replace", "tests.test_runs_answer::test_runs_answer_non_interactive_and_agent", "tests.test_runs_answer::test_runs_answer_v2_json_payload_and_choice_recording"], "newly_failing_total": 11, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_runs_answer.py"], "target": "agent_workflows/question_inbox.py::write_answer", "verdict": "killed", "wall_s": 62.47}
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "4482a643cf665c4d593b33dc832380c288902e8e", "mutant_failing": 11, "newly_failing": ["tests.test_backlog_production.TestBacklogProductionE07::test_5_5c_case1_success", "tests.test_backlog_production.TestBacklogProductionE07::test_5_5c_case2_count_zero", "tests.test_backlog_production.TestBacklogProductionE07::test_5_5c_case3_ipd_conformance_failure", "tests.test_backlog_production.TestBacklogProductionE07::test_5_5c_case4_gate_handoff_failure", "tests.test_backlog_production.TestBacklogProductionE08::test_case5a_agent_sets_done_itself", "tests.test_backlog_production.TestBacklogProductionE08::test_case5b_agent_sets_graduated_before_handoff_commit", "tests.test_backlog_production.TestBacklogProductionE08::test_case5c_rollback_lands_on_disk", "tests.test_backlog_production.TestBacklogProductionE08::test_case5d_legitimacy_discrimination_achieved_vs_refused_attempt", "tests.test_backlog_production.TestBacklogProductionE09::test_case6a_dangling_from_spec", "tests.test_backlog_production.TestBacklogProductionE09::test_case6b_orphaned_live_blocker", "tests.test_backlog_production.TestBacklogProductionUnitE10::test_backlog_graduate_count"], "newly_failing_total": 11, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_backlog_production.py"], "target": "agent_workflows/production_checks.py::backlog_graduate_count", "verdict": "killed", "wall_s": 55.53}
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "4482a643cf665c4d593b33dc832380c288902e8e", "mutant_failing": 17, "newly_failing": ["tests.test_spec_production.TestSpecProductionDeferredAndTracePrompt::test_spec_production_with_deferred_ids_emits_partial_pass_event_both_hosts", "tests.test_spec_production.TestSpecProductionDeferredAndTracePrompt::test_spec_production_without_deferred_ids_emits_no_deferred_event", "tests.test_spec_production.TestSpecProductionE08::test_5_5_refusal_conformance_draft", "tests.test_spec_production.TestSpecProductionE08::test_5_5_refusal_count_missing_from_spec", "tests.test_spec_production.TestSpecProductionE08::test_5_5_refusal_count_zero", "tests.test_spec_production.TestSpecProductionE08::test_5_5_success", "tests.test_spec_production.TestSpecProductionE08::test_5_5_trace_grandfathered_pass", "tests.test_spec_production.TestSpecProductionE08::test_5_5_trace_refusal_missing_requirement", "tests.test_spec_production.TestSpecProductionE08::test_5_5_trace_success", "tests.test_spec_production.TestSpecProductionE08::test_5_5_trace_unknown_reference", "tests.test_spec_production.TestSpecProductionE08::test_5_5b_gate_carry_both_directions", "tests.test_spec_production.TestSpecProductionE08::test_duplicate_clause_live_plan_in_baseline", "tests.test_spec_production.TestSpecProductionLifecycleArmAndReportE09::test_no_execute_path_side_effects", "tests.test_spec_production.TestSpecProductionLifecycleArmAndReportE09::test_quarantine_lane_preserved_on_failure", "tests.test_spec_production.TestSpecProductionLifecycleArmAndReportE09::test_report_only_and_resume_spawns_nothing", "tests.test_spec_production.TestSpecProductionLifecycleArmAndReportE09::test_review_style_integration_asserted", "tests.test_spec_production.TestSpecProductionUnitE10::test_spec_plan_count"], "newly_failing_total": 17, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_spec_production.py"], "target": "agent_workflows/production_checks.py::spec_plan_count", "verdict": "killed", "wall_s": 61.37}
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "4482a643cf665c4d593b33dc832380c288902e8e", "mutant_failing": 6, "newly_failing": ["tests.test_production_correction_turn.TestProductionCorrectionTurn::test_e01_production_set_retry_decision_unit", "tests.test_production_correction_turn.TestProductionCorrectionTurn::test_e02_backlog_production_fixed_on_first_correction", "tests.test_production_correction_turn.TestProductionCorrectionTurn::test_e02_backlog_production_never_fixed_exhausted", "tests.test_production_correction_turn.TestProductionCorrectionTurn::test_e02_budget_zero", "tests.test_production_correction_turn.TestProductionCorrectionTurn::test_e02_mixed_findings_no_retry", "tests.test_production_correction_turn.TestProductionCorrectionTurn::test_e02_spec_production_fixed_on_first_correction"], "newly_failing_total": 6, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_production_correction_turn.py"], "target": "agent_workflows/runner_shared.py::production_set_retry_decision", "verdict": "killed", "wall_s": 53.28}
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 30tep-pev34 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `tests/test_runs_answer.py`, `tests/test_backlog_production.py`, `tests/test_spec_production.py`, and `tests/test_production_correction_turn.py`. Justify any out-of-scope edit at finalize with `--scope-reason`; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 30tep-pev34 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 30tep-pev34 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
