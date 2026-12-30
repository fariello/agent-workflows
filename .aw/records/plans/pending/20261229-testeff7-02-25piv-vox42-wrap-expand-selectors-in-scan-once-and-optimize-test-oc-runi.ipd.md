---
id: 25piv-vox42
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/25piv-vox42.jsonl; use `aw show 25piv-vox42`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Wrap expand_selectors in scan_once and optimize test_oc_runipd and test_ctrlc_prompt_injection fixtures

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate a measured multi-scan selector bottleneck in `agent_workflows/runner_shared.py::expand_selectors` and remove verified uncached fixture overhead in `tests/test_oc_runipd.py` and `tests/test_ctrlc_prompt_injection.py`. Backlog item `46fuz-mey44` (Wave 7 thorough-suite speedup) ranks `tests/test_oc_runipd.py` #2 at 27.63s across 25 slow tests (34.13s across 30 tests `>= 0.5s` isolated on current HEAD) and `tests/test_ctrlc_prompt_injection.py` #3 at 27.24s across 8 slow tests (28.92s across 9 tests `>= 0.5s` isolated on current HEAD). Every optimization must preserve all policy, sandbox, watchdog, Portable Operating System Interface (POSIX) `SIGINT`, and 11s turn-1 slow-start sensitivity invariants:

1. **Coalesce selector scans in `agent_workflows/runner_shared.py::expand_selectors`:** Wrap read-only selector expansion (including calls to `agent_workflows/runner_shared.py::_resolve_selector_token` and `agent_workflows/runner_shared.py::describe_unresolved_plan_selector`) inside `agent_workflows/selectors.py::scan_once()`, `agent_workflows/artifact_meta.py::scan_once()`, and `agent_workflows/artifact_meta.py::ephemeral_if_uninitialized()`. This prevents missing selector tokens from triggering 6 to 9 redundant `agent_workflows/artifact_meta.py::check_freshness` full-tree rescans and repeated directory walks (measured at 1.96s for 3 missing tokens on the full repository).
2. **Optimize verified fixture overhead and template cleanup in `tests/test_oc_runipd.py`:** Pass an isolated empty temporary repository (`repo=Path(temp)`) in `tests/test_oc_runipd.py::SelectorErrorTests.test_unresolved_selector_identifies_missing_file_or_id6` instead of scanning the live workspace repository 27 times (measured at 1.07s to 1.38s -> ~0.02s). Wire `_skip_opencode_policy_probe(self)` into the two non-policy/non-sandbox test classes empirically observed to trigger `observe_opencode_policy` (`StartupAttentionIntegrityReportTests` and `TestIsolatedTurnPromptPointsAtTheLane`, also wiring `_enable_inproc_pinned_and_skip_baseline(self)` into `StartupAttentionIntegrityReportTests` and `_cache_host_capabilities(self)` into `TestIsolatedTurnPromptPointsAtTheLane`). Replace all three bare `atexit.register` template cleanups (`_BASE_DRIVER_REPO_TEMPLATE`, `_CONFORMING_PLAN_REPO_TEMPLATES`, and `_STATUS_REPO_TEMPLATES`) with `tests/support.py::register_process_tempdir` and remove the unused `atexit` import.
3. **Consolidate per-worker repo templates in `tests/test_ctrlc_prompt_injection.py`:** Share one worker-cached committed repository template in `tests/test_ctrlc_prompt_injection.py::_get_temp_repo_template` across the 8 isolated-`tmp_path` test functions (eliminating 7 redundant `clone_template_git_repo` + `RecordBuilder.plan` + `git add` + `git commit` template builds per worker). Strictly preserve the intentional, irreducible 11s turn-1 slow-start floor (`FAKE_START_DELAY="11"`, `FAKE_START_DELAY_MAX_INV="1"`, and `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS = 60.0` across `[oc]` and `[agy]`, ~23.5s combined) and every POSIX `SIGINT`, checkpoint, wind-down, and prompt-injection assertion.

Add a behavioral regression test in `tests/test_oc_runipd.py::SelectorErrorTests` and prove unchanged defect detection with two post-commit `tools/mutation_probe.py` checks. This Implementation Plan Document (IPD) is Order 02 of plan Set `testeff7` (orchestrated by `42tus-fij77`), graduating backlog item `46fuz-mey44`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coalesce freshness and directory scans in `agent_workflows/runner_shared.py::expand_selectors`

- [ ] E-01 Capture pre-edit baseline timings for `tests/test_oc_runipd.py` and `tests/test_ctrlc_prompt_injection.py`, then wrap `agent_workflows/runner_shared.py::expand_selectors` in `scan_once()` scopes:
  1. Before editing any file, run `python3 -m pytest -m "" --durations=0 tests/test_oc_runipd.py` and `python3 -m pytest -m "" --durations=0 tests/test_ctrlc_prompt_injection.py` on the unmodified base commit. Record each pass summary, wall-clock duration, and `>= 0.5s` call-duration sum for `V-02` and `V-03`.
  2. In `agent_workflows/runner_shared.py::expand_selectors`, enter `with _sel.scan_once(), _meta.scan_once(), _meta.ephemeral_if_uninitialized():` (using local imports of `agent_workflows.selectors` and `agent_workflows.artifact_meta`, matching `agent_workflows/runner_shared.py::describe_unresolved_plan_selector`) around the read-only selector-expansion branches (`reviews`, `all`, and the explicit selector loop covering `agent_workflows/runner_shared.py::_resolve_selector_token` and `agent_workflows/runner_shared.py::describe_unresolved_plan_selector`). Verify that `expand_selectors` performs no on-disk metadata writes, keeping `scan_once()` strictly coherent, avoiding `.aw/state/index.db` creation in uninitialized repositories, and preserving every `DriverError` message, ordering rule, and manifest mutation identically.
  - Depends on: none
  - Expected outcome: `agent_workflows/runner_shared.py::expand_selectors` coalesces repeated directory walks and freshness scans into a single scan per call without altering selector resolution, `DriverError` wording, or uninitialized-directory side effects.
  - Execution state: pending

### Task group 2: Optimize verified uncached fixtures and template cleanup in `tests/test_oc_runipd.py`

- [ ] E-02 Optimize `SelectorErrorTests`, policy-probe fixture wiring, and process-tempdir cleanup in `tests/test_oc_runipd.py`, and add a behavioral regression test without deleting any existing test or assertion:
  1. In `tests/test_oc_runipd.py::SelectorErrorTests.test_unresolved_selector_identifies_missing_file_or_id6`, pass an isolated empty temporary directory (`with tempfile.TemporaryDirectory() as temp: repo = Path(temp)`) via `repo=repo` to each of the three `driver.expand_selectors(manifest, [...], repo=repo)` calls. This tests missing 6-character artifact identifier (`id6`), missing-file, and unknown-set `DriverError` behavior in isolation rather than scanning the live workspace repository 27 times.
  2. In `tests/test_oc_runipd.py`, replace all three bare `atexit.register` template cleanups (`_BASE_DRIVER_REPO_TEMPLATE`, `_CONFORMING_PLAN_REPO_TEMPLATES`, and `_STATUS_REPO_TEMPLATES`) with `tests/support.py::register_process_tempdir` using cache-reset callbacks, and remove the now-unused `atexit` import.
  3. Wire `_skip_opencode_policy_probe(self)` into the `setUp` methods of the two non-policy/non-sandbox classes empirically observed to trigger `observe_opencode_policy`: `StartupAttentionIntegrityReportTests` (also upgrading its `_cache_host_capabilities(self)` call to `_enable_inproc_pinned_and_skip_baseline(self)`; note that its repo setup already calls `clone_template_git_repo(root, with_commit=False)`, not raw `git init`) and `TestIsolatedTurnPromptPointsAtTheLane` (also calling `_cache_host_capabilities(self)` in `setUp`, because `test_variant_parsing_and_launch_cmd` asserts only `--variant` flag parsing and launch `argv` with zero policy or sandbox assertions). Keep every policy-observation, hardened-sandbox, watchdog (`StallWatchdogTests`), and subprocess-pinning test class untouched.
  4. Add a focused behavioral regression test in `tests/test_oc_runipd.py::SelectorErrorTests` (zero `inspect`, `ast`, regex, or line-count code-pinning checks) verifying that `driver.expand_selectors` on a populated temporary repository still resolves valid backlog and spec tokens and still raises `DriverError` naming the unresolved token on missing tokens under `scan_once()`.
  - Depends on: E-01
  - Expected outcome: All tests in `tests/test_oc_runipd.py` pass with 0 failures, zero deleted tests or assertions, deterministic `register_process_tempdir` cleanup across all three module-level template caches, and measurable wall-clock and `>= 0.5s` call-duration reduction compared to the `E-01` baseline.
  - Execution state: pending

### Task group 3: Consolidate worker repo template caching in `tests/test_ctrlc_prompt_injection.py`

- [ ] E-03 Consolidate worker-cached repository template builds in `tests/test_ctrlc_prompt_injection.py` while preserving the 11s slow-start floor and every signal/injection invariant verbatim:
  1. In `tests/test_ctrlc_prompt_injection.py`, reuse the single default fixture `id6` of `_init_temp_repo` across the 8 isolated-`tmp_path` test functions that currently pass 8 distinct synthetic fixture `id6` values to `_init_temp_repo(tmp_path, id6=...)` (or keep a single cached base template in `_get_temp_repo_template` when no test requires cross-test `id6` uniqueness because every test operates in its own isolated `tmp_path`). This eliminates 7 redundant per-worker `clone_template_git_repo` + `RecordBuilder.plan` + `git add` + `git commit` template builds (~0.21s cold per worker). Do NOT add dead `inproc_pinned_cli()` or `detect_host_capabilities` patches: every runner test in this module already mocks `ensure_frozen_host_capabilities`, `observe_opencode_policy`, `driver_begin`, `driver_finalize`, `start_suite_baseline`, `run_suite_check`, `integration_is_earned`, and `integrate_lane_branch` (0 pinned Command-Line Interface (CLI) calls and 0 `detect_host_capabilities` calls across all 25 non-slow tests).
  2. Strictly preserve `FAKE_START_DELAY="11"`, `FAKE_START_DELAY_MAX_INV="1"`, and `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS = 60.0` in `tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_survive_slow_host_start_both_hosts` across `[oc]` and `[agy]` (~23.5s irreducible combined floor). Keep every POSIX `SIGINT`, checkpoint, wind-down, verifier-refusal, stop-precedence, and prompt-injection assertion untouched (zero deleted tests or assertions).
  - Depends on: E-01
  - Expected outcome: All tests in `tests/test_ctrlc_prompt_injection.py` pass with 0 failures, zero deleted tests or assertions, intact 11s turn-1 slow-start floor, and 1 worker-cached template build instead of 8 redundant committed template builds per worker.
  - Execution state: pending

### Task group 4: Verify timings and types, commit, and run post-commit mutation probes

- [ ] E-04 Verify all checks before committing, commit the green edits, and run post-commit mutation probes:
  1. Run `python3 -m mypy agent_workflows`, the targeted regression suites (`tests/test_selector_scan_once.py`, `tests/test_unresolved_selector_near_match.py`, `tests/test_selector_resolver_matrix.py`, and `tests/test_agy_runipd_cli.py`), same-host post-edit `python3 -m pytest -m "" --durations=0` timings on both `tests/test_oc_runipd.py` and `tests/test_ctrlc_prompt_injection.py`, and bare `python3 -m pytest` (core merge gate).
  2. Commit the green edits across the three declared paths via `aw commit 25piv-vox42 -- agent_workflows/runner_shared.py tests/test_oc_runipd.py tests/test_ctrlc_prompt_injection.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree).
  3. Run the two post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-04` against that committed `HEAD` and verify `"head"` matches `git rev-parse HEAD`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and all targeted suites pass with 0 failures, the green edits are committed cleanly via `aw commit`, and both post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Profiling on current HEAD measured `tests/test_oc_runipd.py` at 34.13s across 30 tests `>= 0.5s` (27.63s in backlog `46fuz-mey44` at `4a2132d67`) and `tests/test_ctrlc_prompt_injection.py` at 28.92s across 9 tests `>= 0.5s` (27.24s in backlog `46fuz-mey44`), of which ~23.54s is the intentional, irreducible 11s turn-1 slow-start floor across `[oc]` and `[agy]`.
- `cProfile` on `tests/test_oc_runipd.py::SelectorErrorTests.test_unresolved_selector_identifies_missing_file_or_id6` showed 1.956s (1.07s to 1.38s unprofiled) spent in 3 calls to `agent_workflows/runner_shared.py::expand_selectors` triggering 27 calls to `agent_workflows/selectors.py::resolve` and 6 full-tree `agent_workflows/artifact_meta.py::check_freshness` scans against the live workspace repository because `repo=` was omitted and `expand_selectors` did not enter `scan_once()`. `agent_workflows/runner_shared.py::describe_unresolved_plan_selector` already uses `with _sel.scan_once(), _meta.scan_once(), _meta.ephemeral_if_uninitialized():`.
- Runtime spy instrumentation of `tests/test_oc_runipd.py` confirmed that `StartupAttentionIntegrityReportTests` (which already uses `clone_template_git_repo` and `_cache_host_capabilities`) and `TestIsolatedTurnPromptPointsAtTheLane` trigger `observe_opencode_policy` without asserting policy behavior, whereas `EndOfRunDispositionSummaryTests`, `HostResumeIntegratesInsteadOfDispatchingTests`, `SelfFinalizeHelperTests`, and `SpecEditReportBehavioralTests` record 0 policy-probe, capability-probe, baseline, or pinned-CLI hits. Static inspection also confirmed three bare `atexit.register` template cleanups (`_BASE_DRIVER_REPO_TEMPLATE`, `_CONFORMING_PLAN_REPO_TEMPLATES`, and `_STATUS_REPO_TEMPLATES`).
- Runtime spy instrumentation and profiling of `tests/test_ctrlc_prompt_injection.py` (`-m "not slow"`, 25 tests, 6.15s) confirmed 0 pinned-CLI calls and 0 `detect_host_capabilities` calls (all runner tests already mock `ensure_frozen_host_capabilities`, `observe_opencode_policy`, `driver_begin`, `driver_finalize`, `start_suite_baseline`, `run_suite_check`, `integration_is_earned`, and `integrate_lane_branch`). The remaining non-slow runtime is dominated by real fake-host child processes and supervision-thread joins (~88% of end-to-end test time), plus 8 distinct per-`id6` `_get_temp_repo_template` git commits (`0.242s` cold across 8 synthetic fixture `id6` values).
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `AGENTS.md`): no `inspect`, `ast`, regex, or line-count code-pinning checks.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `agent_workflows/runner_shared.py::expand_selectors` does not wrap selector resolution and unresolved-selector diagnostics in `selectors.scan_once()`, `artifact_meta.scan_once()`, and `artifact_meta.ephemeral_if_uninitialized()`, causing 6 to 9 redundant `check_freshness` rescans and repeated directory walks per missing token; `tests/test_oc_runipd.py::SelectorErrorTests.test_unresolved_selector_identifies_missing_file_or_id6` amplifies this by omitting `repo=` and scanning the live workspace repository (1.07s to 1.38s unprofiled, 1.96s profiled). |
| F-02 | Medium | Low | Performance | Two non-policy/non-sandbox classes in `tests/test_oc_runipd.py` (`StartupAttentionIntegrityReportTests` and `TestIsolatedTurnPromptPointsAtTheLane`) still trigger unskipped `observe_opencode_policy` probes, and three module-level template caches (`_BASE_DRIVER_REPO_TEMPLATE`, `_CONFORMING_PLAN_REPO_TEMPLATES`, and `_STATUS_REPO_TEMPLATES`) still use bare `atexit.register` instead of `tests/support.py::register_process_tempdir`. |
| F-03 | Low | Low | Performance | `tests/test_ctrlc_prompt_injection.py::_get_temp_repo_template` builds 8 separate committed git templates per worker because 8 isolated-`tmp_path` test functions pass distinct synthetic fixture `id6` values, while the rest of the file is at its irreducible 11s x 2 slow-start floor (~23.54s) and real subprocess/supervision-thread floor. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    S["runner_shared.expand_selectors"] --> SO["Enter selectors.scan_once(), artifact_meta.scan_once(), and ephemeral_if_uninitialized()"]
    SO --> OC["tests/test_oc_runipd.py: isolate SelectorErrorTests repo + skip policy probe on 2 classes + register_process_tempdir on 3 templates"]
    SO --> CC["tests/test_ctrlc_prompt_injection.py: share 1 worker repo template across 8 isolated tests (preserve 11s floor)"]
    OC --> V["Verify mypy, selector suites, and pytest; commit 3 files; run 2 post-commit mutation probes"]
    CC --> V
```

1. **`agent_workflows/runner_shared.py` (Remediation Risk: Low):** Wrap `expand_selectors` in `with _sel.scan_once(), _meta.scan_once(), _meta.ephemeral_if_uninitialized():` to coalesce directory walks and freshness scans across `reviews`, `all`, `_resolve_selector_token`, and `describe_unresolved_plan_selector`.
2. **`tests/test_oc_runipd.py` (Remediation Risk: Low):** Isolate `SelectorErrorTests.test_unresolved_selector_identifies_missing_file_or_id6` onto an empty temporary repository, migrate all three bare `atexit.register` templates (`_BASE_DRIVER_REPO_TEMPLATE`, `_CONFORMING_PLAN_REPO_TEMPLATES`, and `_STATUS_REPO_TEMPLATES`) to `register_process_tempdir` (removing unused `atexit`), wire `_skip_opencode_policy_probe` (and capability/inproc helpers) into `StartupAttentionIntegrityReportTests` and `TestIsolatedTurnPromptPointsAtTheLane`, and add a behavioral `expand_selectors` regression test.
3. **`tests/test_ctrlc_prompt_injection.py` (Remediation Risk: Low):** Share one worker-cached repository template across the 8 isolated-`tmp_path` test functions (eliminating 7 redundant per-worker `git add` + `git commit` template builds) while preserving `FAKE_START_DELAY="11"`, `FAKE_START_DELAY_MAX_INV="1"`, `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS = 60.0`, and all POSIX `SIGINT` tests verbatim.
4. **Verify, commit, and run mutation probes (Remediation Risk: Low):** Verify `mypy`, real selector and runner regression suites (`tests/test_selector_scan_once.py`, `tests/test_unresolved_selector_near_match.py`, `tests/test_selector_resolver_matrix.py`, `tests/test_agy_runipd_cli.py`), bare `python3 -m pytest`, and same-host before/after `--durations=0` timings; commit the three declared paths via `aw commit`; and run two post-commit `tools/mutation_probe.py` checks against committed `HEAD`.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff7` Order 07 (`57vex-wix23`).
  - Carrier: 57vex-wix23

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `agent_workflows/runner_shared.py`, `tests/test_oc_runipd.py`, and `tests/test_ctrlc_prompt_injection.py`.
- Under-scope: none. Covers backlog `46fuz-mey44` target files #2 (`tests/test_oc_runipd.py`) and #3 (`tests/test_ctrlc_prompt_injection.py`) plus the measured `agent_workflows/runner_shared.py::expand_selectors` multi-scan hotspot, backed by post-commit mutation probes.

## Required tests / validation

- Same-host pre-edit (`E-01`) and post-edit (`E-04`) `python3 -m pytest -m "" --durations=0` pass outputs, wall-clock timings, and `>= 0.5s` call-duration sums for `tests/test_oc_runipd.py` and `tests/test_ctrlc_prompt_injection.py`, plus `git diff` confirming zero deleted tests or assertions, untouched policy/sandbox/watchdog classes, preserved 11s slow-start constants, and zero code-pinning checks.
- Regression suites: `tests/test_selector_scan_once.py`, `tests/test_unresolved_selector_near_match.py`, `tests/test_selector_resolver_matrix.py`, and `tests/test_agy_runipd_cli.py`.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Two post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: coalesces internal read-only metadata freshness and directory scans during selector expansion and optimizes test fixtures without changing CLI flags, output contracts, specifications, or user documentation.

## Open questions

No open questions. Backlog `46fuz-mey44` and executed Wave 6 plan `80zub-qub21` establish all selector, watchdog, slow-start sensitivity, non-weakening, and mutation-probe boundaries.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual outputs from `python3 -m pytest -m "" tests/test_selector_scan_once.py tests/test_unresolved_selector_near_match.py tests/test_selector_resolver_matrix.py tests/test_agy_runipd_cli.py` and `python3 -m pytest -o addopts="" tests/test_oc_runipd.py -k "SelectorErrorTests or SelectorResolutionTests"` confirming 0 failures and intact `DriverError` messaging under `selectors.scan_once()` and `artifact_meta.scan_once()`.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste actual same-host pre-edit (`E-01`) and post-edit (`E-04`) `python3 -m pytest -m "" --durations=0 tests/test_oc_runipd.py` outputs confirming 0 failures and measurable wall-clock and `>= 0.5s` call-duration reduction (including `tests/test_oc_runipd.py::SelectorErrorTests.test_unresolved_selector_identifies_missing_file_or_id6` dropping below 0.10s), plus `git diff tests/test_oc_runipd.py` confirming zero deleted tests or assertions, untouched policy/sandbox/watchdog/pinning classes, `register_process_tempdir` cleanup across `_BASE_DRIVER_REPO_TEMPLATE`, `_CONFORMING_PLAN_REPO_TEMPLATES`, and `_STATUS_REPO_TEMPLATES` with `atexit` removed, and zero code-pinning checks.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste actual same-host pre-edit (`E-01`) and post-edit (`E-04`) `python3 -m pytest -m "" --durations=0 tests/test_ctrlc_prompt_injection.py` outputs confirming 0 failures and recording observed wall-clock and non-timer `>= 0.5s` call-duration sums alongside the irreducible ~23.5s 11s x 2 turn-1 slow-start floor, plus `git diff tests/test_ctrlc_prompt_injection.py` confirming zero deleted tests or assertions, a single shared worker repo template (replacing 8 distinct per-`id6` committed template builds), preserved `FAKE_START_DELAY="11"`, `FAKE_START_DELAY_MAX_INV="1"`, and `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS = 60.0`, and zero code-pinning checks.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-03` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (including the `N passed` summary line), and actual JSON outputs from both post-commit `tools/mutation_probe.py` runs:
    1. `python3 tools/mutation_probe.py agent_workflows/runner_shared.py::expand_selectors --op raise --format json -- -n auto -m "" tests/test_oc_runipd.py`, and
    2. `python3 tools/mutation_probe.py agent_workflows/runner_stop.py::handle_interactive_interrupt --op return-none --format json -- -n auto -m "" tests/test_ctrlc_prompt_injection.py`,
    each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 25piv-vox42 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/runner_shared.py`, `tests/test_oc_runipd.py`, and `tests/test_ctrlc_prompt_injection.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 25piv-vox42 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 25piv-vox42 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
