---
id: 48nes-neh55
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/48nes-neh55.jsonl; use `aw show 48nes-neh55`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add opt-in inproc_pinned_cli seam and optimize fix-it, merge-gate, and lane-detection suites

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add an opt-in, default-off `inproc_pinned_cli` context manager to `tests/support.py` that dispatches pinned internal `agent_workflows` command-line interface (CLI) invocations in-process without altering production subprocess behavior in `agent_workflows/runner_shared.py`, eliminate unrelated `mypy` runs in `tests/test_merge_gate_spec_anchors.py`, and apply the seam plus cached fixture templates across `tests/test_fix_it_global_caps.py`, `tests/test_production_fix_it.py`, `tests/test_merge_gate_spec_anchors.py`, and `tests/test_lane_rule_break_detection.py`. This Implementation Plan Document (IPD) is Order 02 of plan Set `testeff3` (orchestrated by `77meg-kiq16`), implementing Wave 3 thorough-suite speedup work for backlog item `38fax-dub38`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Add opt-in `tests/support.py::inproc_pinned_cli` (proposed) test seam

- [x] E-01 Add an opt-in context manager `tests/support.py::inproc_pinned_cli` (proposed) that wraps `subprocess.run` only while entered and restores the previous `subprocess.run` unconditionally on exit (supporting nested entry cleanly).
  1. Intercept an invocation only when all safety guards hold: (a) `not kwargs.get("shell")` and `cmd` is a `list` or `tuple` containing `"-c"` immediately followed by `agent_workflows/runner_shared.py::_AW_PIN_BOOTSTRAP`, (b) the call runs on `threading.main_thread()`, (c) `agent_workflows/render_stream.py::_ACTIVE_STATUSLINE` has no running background ticker thread (`_thread` is `None` or not alive), (d) the effective `cwd` does not contain a shadowing `agent_workflows/__init__.py` package outside this checkout (`not ((effective_cwd / "agent_workflows" / "__init__.py").is_file() and effective_cwd.resolve() != REPO_ROOT.resolve())`, so `REPO_ROOT` itself and non-package directories like `tests/test_merge_gate_spec_anchors.py`'s `agent_workflows/foo.py` are still intercepted while a shadowing package falls back to real subprocess pinning), and (e) the call uses text mode (`text=True`, `universal_newlines=True`, `encoding`, or `errors` set), does not pass `bytes` `input`, and does not redirect `stdin`/`stdout`/`stderr` to custom file handles or `subprocess.STDOUT` (only `None`, `subprocess.DEVNULL` for `stdin`, and `None`/`subprocess.PIPE`/`capture_output=True` for `stdout`/`stderr`).
  2. When intercepted, extract the CLI arguments following `_AW_PIN_BOOTSTRAP` and execute them via `tests/support.py::run_cli_inproc` under a module-level `threading.RLock`, preserving `cwd`, `env`, and `stdin=DEVNULL` semantics (`input=""` unless explicit string `input` was passed) and passing `env_overrides={"AW_PINNED_CHILD": "1"}` so in-process execution matches `_AW_PIN_BOOTSTRAP` and never triggers `agent_workflows/checkout_pin.py::check_and_reexec`.
  3. Build `subprocess.CompletedProcess(args=list(cmd), returncode=res.returncode, stdout=res.stdout, stderr=res.stderr)`. If `kwargs.get("check")` is truthy and `res.returncode != 0`, raise `subprocess.CalledProcessError(res.returncode, list(cmd), output=res.stdout, stderr=res.stderr)`.
  4. Pass every other `subprocess.run` invocation (`git`, fake agent scripts, `pre-commit`, `mypy`, `pytest`, `_AW_PIN_PROBE`, binary-mode calls, custom stream redirections, and non-matching commands) straight through to the original `subprocess.run`. Do not enable this seam globally in `conftest.py` and do not modify `agent_workflows/runner_shared.py`.
  5. Add focused behavioral tests for `inproc_pinned_cli()` inside `tests/test_fix_it_global_caps.py` (keeping each test fast, under 2.0s, so it passes core-tier runs with zero unlisted slow tests): intercepting a matching `pinned_module_argv` call (including when `cwd` holds a non-package `agent_workflows/foo.py` file), passing through non-matching subprocesses and binary/custom-stream calls, falling back to real subprocess execution when `cwd` holds a shadowing `agent_workflows/__init__.py` package, raising `CalledProcessError` under `check=True` on nonzero exit, and restoring `subprocess.run` on exception.
  - Depends on: none
  - Expected outcome: `tests/support.py::inproc_pinned_cli` (proposed) is available for opt-in use by Orders 02, 03, and 04, production `runner_shared.py` subprocess pinning stays completely unchanged, and all behavioral self-tests for the seam pass in under 2.0s each.
  - Execution state: performed

### Task group 2: Optimize merge-gate, fix-it, and lane-detection integration suites

- [x] E-02 Optimize `tests/test_merge_gate_spec_anchors.py::MergeGateSpecAnchorsTests`: in `setUp`, patch `agent_workflows.runner_shared.check_lane_type_safety` to return `(True, "")` (eliminating roughly 2.3s per test of cold `mypy` runs on the dummy `agent_workflows/foo.py` file that are unrelated to spec-anchor citation checks and are already covered by `tests/test_attributable_typecheck.py`) and enter `tests/support.py::inproc_pinned_cli` (proposed) (unwound via `addCleanup`). Preserve all `spec_citations.new_stale_anchors`, merge-gate send-back, prompt delivery, event logging, and main-branch advancement assertions across both hosts (`oc_runipd` and `agy_runipd`).
  - Depends on: E-01
  - Expected outcome: All tests in `tests/test_merge_gate_spec_anchors.py` pass with 0 failures, zero existing tests removed, and measurable wall-clock reduction from the 30.04s baseline.
  - Execution state: performed

- [x] E-03 Optimize `tests/test_fix_it_global_caps.py::TestEndToEndGlobalCaps` and `tests/test_production_fix_it.py::TestProductionFixIt`: enter `tests/support.py::inproc_pinned_cli` (proposed) in `setUp` (adding `setUp` to `TestProductionFixIt`, unwound via `addCleanup` in both classes) and patch `agent_workflows.runner_shared.start_suite_baseline` to return `(None, runner_shared.suite_baseline_absent("disabled in unit fixture", base_commit=""))` where suite-baseline execution is not under test. Preserve all cap-enforcement, host-pair (`oc` and `agy`), lane worktree, and recovery assertions.
  - Depends on: E-01
  - Expected outcome: All tests in `tests/test_fix_it_global_caps.py` and `tests/test_production_fix_it.py` pass with 0 failures, zero existing tests removed, and measurable wall-clock reductions from their 31.48s and 31.27s baselines.
  - Execution state: performed

- [x] E-04 Optimize `tests/test_lane_rule_break_detection.py::LaneRuleBreakDetectionTests`: migrate `tests/test_lane_rule_break_detection.py::_init_repo_with_conforming_plan` onto a per-worker cached committed base fixture template keyed by `id6` built on `tests/support.py::clone_template_git_repo` (registering its temporary directory with `tests/support.py::register_process_tempdir`, filtering transient git lock files on copy, and preserving its `(repo, id6) -> plan_path` return contract so per-test `RecordBuilder` + `git add` + `git commit` runs once per worker), patch `agent_workflows.runner_shared.start_suite_baseline` in `setUp`, and enter `tests/support.py::inproc_pinned_cli` (proposed) in `setUp` (unwound via `addCleanup`). Keep real `pre-commit` hook subprocesses, real `git` worktree operations, and all 9 rule-break detection cases (`a` through `i`) across both hosts intact.
  - Depends on: E-01
  - Expected outcome: All tests in `tests/test_lane_rule_break_detection.py` pass with 0 failures, zero existing tests removed, and measurable wall-clock reduction from the 20.24s baseline.
  - Execution state: performed

### Task group 3: Commit, verify timings and types, and run post-commit mutation probes

- [x] E-05 Commit the `E-01` through `E-04` edits via `aw commit 48nes-neh55 -- tests/support.py tests/test_fix_it_global_caps.py tests/test_production_fix_it.py tests/test_merge_gate_spec_anchors.py tests/test_lane_rule_break_detection.py` (required because `tools/mutation_probe.py::probe` creates its isolated worktree from committed `HEAD`). Run `python3 -m mypy agent_workflows`, measure before-and-after `python3 -m pytest -m ""` timings across all four suites, and run post-commit `tools/mutation_probe.py` against four representative production targets: (1) `agent_workflows/runner_shared.py::fix_it_cap_decision` (`--op return-none`) against `tests/test_fix_it_global_caps.py`, (2) `agent_workflows/runner_shared.py::production_set_retry_decision` (`--op return-none`) against `tests/test_production_fix_it.py`, (3) `agent_workflows/spec_citations.py::new_stale_anchors` (`--op return-none`) against `tests/test_merge_gate_spec_anchors.py`, and (4) `agent_workflows/runner_shared.py::check_lane_hook_bypass` (`--op return-none`) against `tests/test_lane_rule_break_detection.py`.
  - Depends on: E-02, E-03, E-04
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, all four suites show measurable wall-time reductions with 0 failures, and all four post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Profiling `tests/test_fix_it_global_caps.py::TestEndToEndGlobalCaps.test_case_a_per_artifact_cap_stops_needs_human_exit_3` (5.74s) and `tests/test_lane_rule_break_detection.py::LaneRuleBreakDetectionTests.test_case_a_hand_edit_status_receives_fix_it_turn` (4.60s) showed that 58% to 66% of runtime (3.77s across 9 calls and 2.69s across 7 calls) is spent in `agent_workflows/runner_shared.py::driver_finalize` spawning cold Python interpreters via `pinned_module_argv` (`_AW_PIN_BOOTSTRAP`).
- Profiling `tests/test_merge_gate_spec_anchors.py::MergeGateSpecAnchorsTests.test_case_a_and_b_lane_edits_spec_held_then_fixed_and_merged` (6.32s) showed that 2.295s (36%) is spent running cold `mypy` via `agent_workflows/runner_shared.py::check_lane_type_safety` on a 2-line dummy `agent_workflows/foo.py` file (which creates an `agent_workflows/` directory without `__init__.py`).
- `agent_workflows/host_sandbox_profile.py::memoized_runner_safety_verdicts` establishes the repository pattern for default-off, opt-in test seams that eliminate redundant subprocess overhead in consumer tests without altering production behavior.
- Production subprocess pinning (`lanetruth` `22dup-cut82` and `ttywedge` `93vic-moj70`) remains untouched because `inproc_pinned_cli()` lives strictly in `tests/support.py` and is never enabled in production or in subprocess-pinning test suites (`tests/test_runfresh_end_to_end.py`, `lanetruth` tests, or `ttywedge` tests).
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, or source-reading assertions.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `tests/test_fix_it_global_caps.py`, `tests/test_production_fix_it.py`, and `tests/test_lane_rule_break_detection.py` spend 35% to 66% of wall time spawning repeated cold Python interpreters via `runner_shared.pinned_module_argv` for internal `aw ipd begin`, `aw ipd finalize`, and `aw backlog set` calls in repos that do not test import pinning. |
| F-02 | High | Low | Performance | `tests/test_merge_gate_spec_anchors.py` spends roughly 2.3s per test (36% of runtime) running cold `mypy` via `runner_shared.check_lane_type_safety` on a dummy `agent_workflows/foo.py` file even though type-checking is not under test there. |
| F-03 | Medium | Low | Performance | `tests/test_lane_rule_break_detection.py::_init_repo_with_conforming_plan` rebuilds and commits a fresh plan repository on every host subtest instead of cloning a worker-cached committed template built on `tests/support.py::clone_template_git_repo`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Add opt-in tests/support.py::inproc_pinned_cli and behavioral self-tests"] --> E2["E-02: Patch check_lane_type_safety and enable inproc_pinned_cli in test_merge_gate_spec_anchors.py"]
    E1 --> E3["E-03: Enable inproc_pinned_cli and baseline patch in fix_it_global_caps and production_fix_it"]
    E1 --> E4["E-04: Cache base template and enable inproc_pinned_cli in test_lane_rule_break_detection.py"]
    E2 --> E5["E-05: Commit changes, measure timings, run mypy, and run 4 mutation probes"]
    E3 --> E5
    E4 --> E5
```

1. **`tests/support.py` (Remediation Risk: Low):** Add opt-in `inproc_pinned_cli()` context manager intercepting only text-mode, non-shell, `list`/`tuple` `runner_shared._AW_PIN_BOOTSTRAP` subprocesses when running on the main thread, with no active statusline ticker thread, no custom stream redirections, and no shadowing `agent_workflows/__init__.py` outside `REPO_ROOT`; delegate to `run_cli_inproc` with `AW_PINNED_CHILD="1"`, return `subprocess.CompletedProcess`, and raise `CalledProcessError` when `check=True` and `returncode != 0`.
2. **`tests/test_merge_gate_spec_anchors.py` (Remediation Risk: Low):** Patch `runner_shared.check_lane_type_safety` to `(True, "")` and enable `support.inproc_pinned_cli()` in `MergeGateSpecAnchorsTests.setUp`.
3. **`tests/test_fix_it_global_caps.py` and `tests/test_production_fix_it.py` (Remediation Risk: Low):** Enable `support.inproc_pinned_cli()` and patch `runner_shared.start_suite_baseline` in `TestEndToEndGlobalCaps.setUp` and a new `TestProductionFixIt.setUp` where not under test; add fast (< 2.0s) behavioral self-tests for `inproc_pinned_cli()` in `tests/test_fix_it_global_caps.py`.
4. **`tests/test_lane_rule_break_detection.py` (Remediation Risk: Low):** Cache `_init_repo_with_conforming_plan` per worker on `clone_template_git_repo` (with `register_process_tempdir` cleanup), patch `runner_shared.start_suite_baseline`, and enable `support.inproc_pinned_cli()` while keeping real `pre-commit` hook subprocesses intact.
5. **Commit, timing, type-check, and mutation proof (Remediation Risk: Low):** Commit via `aw commit`, verify `mypy` and before/after `pytest -m ""` timings, and run all four post-commit `tools/mutation_probe.py` checks.

## Deferred / out of scope (with reason)

- Consumers of `tests/support.py::inproc_pinned_cli` (proposed) in Orders 03 (`30tep-pev34`) and 04 (`88kaq-zur69`): depend on `executed:48nes-neh55` so their `scope_paths` remain disjoint and they execute in parallel after Order 02 lands.
  - Carrier: 30tep-pev34
- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff3` Order 06 (`17fej-puq13`).
  - Carrier: 17fej-puq13

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `tests/support.py` and the 4 target integration test suites (`tests/test_fix_it_global_caps.py`, `tests/test_production_fix_it.py`, `tests/test_merge_gate_spec_anchors.py`, and `tests/test_lane_rule_break_detection.py`), with zero edits to production `agent_workflows/` code.
- Under-scope: none. Covers the shared opt-in seam, its behavioral tests, all 4 target suites from `38fax-dub38` (#6, #7, #10, #17), and post-commit mutation-probe proof.

## Required tests / validation

- Behavioral tests for `tests/support.py::inproc_pinned_cli` (proposed) (interception including non-package `agent_workflows/foo.py` directory, non-matching/binary/custom-stream passthrough, `agent_workflows/__init__.py` shadowing-package fallback, `check=True` `CalledProcessError`, and exception restoration), each running under 2.0s.
- Before and after `python3 -m pytest -m ""` pass counts and wall-clock timings for `tests/test_fix_it_global_caps.py`, `tests/test_production_fix_it.py`, `tests/test_merge_gate_spec_anchors.py`, and `tests/test_lane_rule_break_detection.py`.
- `python3 -m mypy agent_workflows` (0 issues).
- Four post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, and `"verdict": "killed"`.

## Spec / documentation sync

N/A: adds an internal test-only helper in `tests/support.py` and optimizes internal integration tests; no production CLI behavior, specs, or user documentation change.

## Open questions

No open questions. Backlog `38fax-dub38` and executed Set `testeff2` (`15but-vix35`) establish the target files, mutation-probe proof requirement, and non-weakening constraints.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual `python3 -m pytest -m "" -k inproc_pinned_cli tests/test_fix_it_global_caps.py` output confirming all behavioral self-tests for `tests/support.py::inproc_pinned_cli` (proposed) (interception including non-package `agent_workflows/foo.py`, non-matching and binary/custom-stream passthrough, `agent_workflows/__init__.py` shadowing fallback, `check=True` `CalledProcessError`, and restoration on exception) pass with 0 failures and 0 unlisted slow tests (< 2.0s each), plus `git diff --stat agent_workflows/` confirming zero production code edits.
  - Observed evidence:
    ```text
    $ python3 -m pytest -m "" -k inproc_pinned_cli --durations=0 tests/test_fix_it_global_caps.py
    ......                                                                   [100%]
    NOTE: 27 tests were deselected by -m/-k and did not run (no marker filter was active; deselected by -k/--deselect)
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== slowest durations ===============================
    0.43s call     tests/test_fix_it_global_caps.py::TestInprocPinnedCli::test_inproc_pinned_cli_passthrough_non_matching_binary_and_custom_streams
    0.27s call     tests/test_fix_it_global_caps.py::TestInprocPinnedCli::test_inproc_pinned_cli_worker_thread_and_live_statusline_passthrough
    0.14s call     tests/test_fix_it_global_caps.py::TestInprocPinnedCli::test_inproc_pinned_cli_shadowing_package_falls_back_to_subprocess
    0.08s call     tests/test_fix_it_global_caps.py::TestInprocPinnedCli::test_inproc_pinned_cli_check_true_raises_called_process_error
    0.05s call     tests/test_fix_it_global_caps.py::TestInprocPinnedCli::test_inproc_pinned_cli_intercepts_pinned_argv_and_non_package_subdir
    (13 durations < 0.005s hidden.  Use -vv to show these durations.)
    6 passed in 2.10s

    $ git diff --stat dfd7ff4f7..c35e6d51e -- agent_workflows/
    (empty; 0 files changed under agent_workflows/)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_merge_gate_spec_anchors.py` pass counts and wall-clock timings (re-derived at execution time) confirming 0 failures, zero existing tests removed (collected count after >= before), all spec-anchor hold/fix/merge/budget-exhaustion/unknown-event behaviors passing across both hosts, and measurable speedup after patching `check_lane_type_safety` and enabling `inproc_pinned_cli`.
  - Observed evidence:
    BEFORE (`dfd7ff4f7`):
    ```text
    $ python3 -m pytest -m "" tests/test_merge_gate_spec_anchors.py
    .......                                                                  [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    7 passed in 9.05s
    ```
    AFTER (`c35e6d51e`):
    ```text
    $ python3 -m pytest -m "" tests/test_merge_gate_spec_anchors.py
    .......                                                                  [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    7 passed in 3.58s
    ```
    Wall time reduced from 9.05s to 3.58s (-60.4%), 7 passed before and after (0 failures, 0 removed tests).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_fix_it_global_caps.py tests/test_production_fix_it.py` pass counts and wall-clock timings (re-derived at execution time) confirming 0 failures, zero existing tests removed (collected count after >= before, including the new `inproc_pinned_cli` tests), all cap-enforcement and production fix-it turn behaviors passing across both hosts, and measurable wall-clock reductions on both suites.
  - Observed evidence:
    BEFORE (`dfd7ff4f7`):
    ```text
    $ python3 -m pytest -m "" tests/test_fix_it_global_caps.py tests/test_production_fix_it.py
    ........................................                                 [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    40 passed in 19.27s

    $ python3 -m pytest -m "" tests/test_fix_it_global_caps.py
    27 passed in 17.03s (0 unlisted slow tests)

    $ python3 -m pytest -m "" tests/test_production_fix_it.py
    13 passed in 9.23s (0 unlisted slow tests)
    ```
    AFTER (`c35e6d51e`):
    ```text
    $ python3 -m pytest -m "" tests/test_fix_it_global_caps.py tests/test_production_fix_it.py
    ..............................................                           [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    46 passed in 12.40s

    $ python3 -m pytest -m "" tests/test_fix_it_global_caps.py
    33 passed in 10.22s (0 unlisted slow tests)

    $ python3 -m pytest -m "" tests/test_production_fix_it.py
    13 passed in 7.01s (0 unlisted slow tests)
    ```
    Combined wall time reduced from 19.27s (40 passed) to 12.40s (46 passed, +6 new `inproc_pinned_cli` tests, -35.7%); `test_fix_it_global_caps.py` reduced from 17.03s to 10.22s (-40.0%) and `test_production_fix_it.py` reduced from 9.23s to 7.01s (-24.1%), with 0 failures and 0 removed tests.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_lane_rule_break_detection.py` pass counts and wall-clock timings (re-derived at execution time) confirming 0 failures, zero existing tests removed (collected count after >= before), all 9 rule-break detection behaviors (`a` through `i`, including real `pre-commit` hook subprocesses and unchanged lane working tree) passing across both hosts, and measurable wall-clock reduction.
  - Observed evidence:
    BEFORE (`dfd7ff4f7`):
    ```text
    $ python3 -m pytest -m "" tests/test_lane_rule_break_detection.py
    ..........                                                               [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    10 passed in 11.41s
    ```
    AFTER (`c35e6d51e`):
    ```text
    $ python3 -m pytest -m "" tests/test_lane_rule_break_detection.py
    ..........                                                               [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    10 passed in 6.70s
    ```
    Wall time reduced from 11.41s to 6.70s (-41.3%), 10 passed before and after (0 failures, 0 removed tests).
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-04` commit, `python3 -m mypy agent_workflows` (0 issues), and actual JSON outputs from all four post-commit `python3 tools/mutation_probe.py <target> --op return-none --format json -- -n auto -m "" <test_file>` runs (`agent_workflows/runner_shared.py::fix_it_cap_decision` against `tests/test_fix_it_global_caps.py`, `agent_workflows/runner_shared.py::production_set_retry_decision` against `tests/test_production_fix_it.py`, `agent_workflows/spec_citations.py::new_stale_anchors` against `tests/test_merge_gate_spec_anchors.py`, and `agent_workflows/runner_shared.py::check_lane_hook_bypass` against `tests/test_lane_rule_break_detection.py`) showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
    Post-`E-04` commit:
    ```text
    $ git rev-parse HEAD
    c35e6d51e18ea6dcf6abeafae014933835fd641f

    $ python3 -m mypy agent_workflows
    Success: no issues found in 262 source files
    ```
    Post-commit mutation probes (`tools/mutation_probe.py`):
    ```json
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "c35e6d51e18ea6dcf6abeafae014933835fd641f", "mutant_failing": 16, "newly_failing": ["tests.test_fix_it_global_caps.TestEndToEndGlobalCaps::test_case_a2_integration_loop_merge_conflict_cap_0", "tests.test_fix_it_global_caps.TestEndToEndGlobalCaps::test_case_a_per_artifact_cap_stops_needs_human_exit_3", "tests.test_fix_it_global_caps.TestEndToEndGlobalCaps::test_case_b_per_set_cap_stops_second_item", "tests.test_fix_it_global_caps.TestEndToEndGlobalCaps::test_case_c_per_run_cap_stops_second_item", "tests.test_fix_it_global_caps.TestEndToEndGlobalCaps::test_case_d_defaults_with_one_fix_it_executes_no_cap_report_section", "tests.test_fix_it_global_caps.TestFixItCapDecision::test_cap_decision_cap_0", "tests.test_fix_it_global_caps.TestFixItCapDecision::test_cap_decision_not_reached", "tests.test_fix_it_global_caps.TestFixItCapDecision::test_cap_decision_per_artifact", "tests.test_fix_it_global_caps.TestFixItCapDecision::test_cap_decision_per_run", "tests.test_fix_it_global_caps.TestFixItCapDecision::test_cap_decision_per_set", "tests.test_fix_it_global_caps.TestSixDecidersCapIntegration::test_finalize_retry_decision", "tests.test_fix_it_global_caps.TestSixDecidersCapIntegration::test_production_set_retry_decision", "tests.test_fix_it_global_caps.TestSixDecidersCapIntegration::test_review_orchestrator_retry_decision", "tests.test_fix_it_global_caps.TestSixDecidersCapIntegration::test_turn_retry_decision", "tests.test_fix_it_global_caps.TestSixDecidersCapIntegration::test_verification_retry_decision", "tests.test_fix_it_global_caps.TestSixDecidersCapIntegration::test_zero_work_retry_decision"], "newly_failing_total": 16, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_fix_it_global_caps.py"], "target": "agent_workflows/runner_shared.py::fix_it_cap_decision", "verdict": "killed", "wall_s": 66.57}
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "c35e6d51e18ea6dcf6abeafae014933835fd641f", "mutant_failing": 4, "newly_failing": ["tests.test_production_fix_it.TestProductionFixIt::test_e10_03_spec_production_nonzero_exit_then_success", "tests.test_production_fix_it.TestProductionFixIt::test_e10_07_set_finding_refusal_exit_0_turn_retry_skipped", "tests.test_production_fix_it.TestProductionFixIt::test_e10_11_stall_inside_set_correction_turn", "tests.test_production_fix_it.TestProductionFixIt::test_e10_12_shared_tree_fix_it_committed_new_output"], "newly_failing_total": 4, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_production_fix_it.py"], "target": "agent_workflows/runner_shared.py::production_set_retry_decision", "verdict": "killed", "wall_s": 53.45}
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "c35e6d51e18ea6dcf6abeafae014933835fd641f", "mutant_failing": 7, "newly_failing": ["tests.test_merge_gate_spec_anchors.MergeGateSpecAnchorsTests::test_case_a_and_b_lane_edits_spec_held_then_fixed_and_merged", "tests.test_merge_gate_spec_anchors.MergeGateSpecAnchorsTests::test_case_c_lane_adds_new_stale_pointer_held", "tests.test_merge_gate_spec_anchors.MergeGateSpecAnchorsTests::test_case_d_stale_pointer_already_on_base_merged", "tests.test_merge_gate_spec_anchors.MergeGateSpecAnchorsTests::test_case_e_lane_only_moves_lines_in_non_spec_file_merged", "tests.test_merge_gate_spec_anchors.MergeGateSpecAnchorsTests::test_case_f_detector_raises_merged_with_unknown_event", "tests.test_merge_gate_spec_anchors.MergeGateSpecAnchorsTests::test_case_g_budget_exhausted_fail_merge", "tests.test_merge_gate_spec_anchors.MergeGateSpecAnchorsTests::test_case_h_direct_call_short_circuit"], "newly_failing_total": 7, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_merge_gate_spec_anchors.py"], "target": "agent_workflows/spec_citations.py::new_stale_anchors", "verdict": "killed", "wall_s": 48.88}
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "c35e6d51e18ea6dcf6abeafae014933835fd641f", "mutant_failing": 9, "newly_failing": ["tests.test_lane_rule_break_detection.LaneRuleBreakDetectionTests::test_case_a_hand_edit_status_receives_fix_it_turn", "tests.test_lane_rule_break_detection.LaneRuleBreakDetectionTests::test_case_b_hand_move_into_executed_receives_fix_it_turn", "tests.test_lane_rule_break_detection.LaneRuleBreakDetectionTests::test_case_c_hook_bypass_content_receives_fix_it_turn", "tests.test_lane_rule_break_detection.LaneRuleBreakDetectionTests::test_case_d_tooled_retirement_lands_retired_without_fix_it", "tests.test_lane_rule_break_detection.LaneRuleBreakDetectionTests::test_case_f_clean_tooled_run_lands_executed", "tests.test_lane_rule_break_detection.LaneRuleBreakDetectionTests::test_hook_bypass_rename_inside_executed_passes_under_real_gate", "tests.test_lane_rule_break_detection.LaneRuleBreakDetectionTests::test_hook_bypass_staged_gate_move_into_executed", "tests.test_lane_rule_break_detection.LaneRuleBreakDetectionTests::test_hook_checking_unavailable_conditions", "tests.test_lane_rule_break_detection.LaneRuleBreakDetectionTests::test_lane_working_tree_unchanged_by_hook_check"], "newly_failing_total": 9, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_lane_rule_break_detection.py"], "target": "agent_workflows/runner_shared.py::check_lane_hook_bypass", "verdict": "killed", "wall_s": 54.98}
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 48nes-neh55 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `tests/support.py`, `tests/test_fix_it_global_caps.py`, `tests/test_production_fix_it.py`, `tests/test_merge_gate_spec_anchors.py`, and `tests/test_lane_rule_break_detection.py`. Justify any out-of-scope edit at finalize with `--scope-reason`; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 48nes-neh55 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 48nes-neh55 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
