---
id: 25piv-vox42
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/25piv-vox42.jsonl; use `aw show 25piv-vox42`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Wrap expand_selectors in scan_once and optimize test_oc_runipd and test_ctrlc_prompt_injection fixtures

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate a measured multi-scan selector bottleneck in `agent_workflows/runner_shared.py::expand_selectors` and remove remaining uncached fixture overhead across `tests/test_oc_runipd.py` (ranked #2 in backlog `46fuz-mey44` at 27.63s across 25 slow tests; 34.13s across 30 tests `>= 0.5s` isolated on current HEAD) and `tests/test_ctrlc_prompt_injection.py` (ranked #3 in backlog `46fuz-mey44` at 27.24s across 8 slow tests; 28.92s across 9 tests `>= 0.5s` isolated on current HEAD), while strictly preserving every policy, sandbox, watchdog, Portable Operating System Interface (POSIX) `SIGINT`, and 11s turn-1 slow-start sensitivity invariant:

1. In `agent_workflows/runner_shared.py::expand_selectors`: wrap selector resolution and unresolved-selector diagnostics inside `with artifact_meta.scan_once():` so resolving or diagnosing missing tokens never triggers 6 to 9 redundant `artifact_meta.check_freshness` full-tree rescans (measured at 1.96s for 3 missing tokens on the full repository).
2. In `tests/test_oc_runipd.py`: pass an isolated empty temporary repository (`repo=Path(temp)`) in `SelectorErrorTests::test_unresolved_selector_identifies_missing_file_or_id6` instead of scanning the live 4,219-record workspace repository 27 times (1.38s -> <0.05s), wire `_enable_inproc_pinned_and_skip_baseline(self)` and `_skip_opencode_policy_probe(self)` into the remaining non-policy/non-sandbox classes (`EndOfRunDispositionSummaryTests`, `HostResumeIntegratesInsteadOfDispatchingTests`, `SelfFinalizeHelperTests`, `SpecEditReportBehavioralTests`, and `StartupAttentionIntegrityReportTests`), use `_clone_base_driver_repo` in `StartupAttentionIntegrityReportTests`, and replace bare `atexit.register` on `_BASE_DRIVER_REPO_TEMPLATE` with `tests/support.py::register_process_tempdir`.
3. In `tests/test_ctrlc_prompt_injection.py`: add a module-level autouse pytest fixture enabling `tests/support.py::inproc_pinned_cli()` and worker-cached real `detect_host_capabilities` (across `agent_workflows/host_sandbox_profile.py` and `agent_workflows/runners/oc.py`) for the non-timer injection tests while strictly preserving the intentional, irreducible 11s turn-1 slow-start floor (`FAKE_START_DELAY="11"`, `FAKE_START_DELAY_MAX_INV="1"`, and `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS = 60.0` across `[oc]` and `[agy]`, ~23.5s combined).

Add a behavioral regression test and prove unchanged defect detection with two post-commit `tools/mutation_probe.py` checks. This Implementation Plan Document (IPD) is Order 02 of plan Set `testeff7` (orchestrated by `42tus-fij77`), graduating backlog item `46fuz-mey44`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coalesce freshness scans in `runner_shared.expand_selectors`

- [ ] E-01 Capture pre-edit baseline timings for `tests/test_oc_runipd.py` and `tests/test_ctrlc_prompt_injection.py`, then wrap `agent_workflows/runner_shared.py::expand_selectors` in `artifact_meta.scan_once()`:
  1. Before editing any file, run `python3 -m pytest -m "" --durations=0 tests/test_oc_runipd.py` and `python3 -m pytest -m "" --durations=0 tests/test_ctrlc_prompt_injection.py` on the unmodified base commit and record each pass summary, wall-clock duration, and `>= 0.5s` call-duration sum for `V-02` and `V-03`.
  2. In `agent_workflows/runner_shared.py::expand_selectors`, wrap the selector-expansion loop (covering calls to `agent_workflows/runner_shared.py::_resolve_selector_token` and `agent_workflows/runner_shared.py::describe_unresolved_plan_selector`) inside `with artifact_meta.scan_once():` so all read-only selector lookups and unresolved-selector diagnostics within one `expand_selectors` call share one freshness check and SQLite connection. Verify that `expand_selectors` performs no metadata writes, keeping `scan_once()` strictly coherent and preserving every `DriverError` message, ordering rule, and manifest mutation identically.
  - Depends on: none
  - Expected outcome: `agent_workflows/runner_shared.py::expand_selectors` coalesces repeated selector freshness scans into a single scan per call without altering selector resolution or `DriverError` wording.
  - Execution state: pending

### Task group 2: Optimize remaining uncached classes in `tests/test_oc_runipd.py`

- [ ] E-02 Optimize remaining non-policy/non-sandbox classes and template cleanup in `tests/test_oc_runipd.py`, and add a behavioral regression test without deleting any existing test or assertion:
  1. In `tests/test_oc_runipd.py::SelectorErrorTests.test_unresolved_selector_identifies_missing_file_or_id6`, pass an isolated empty temporary directory (`with tempfile.TemporaryDirectory() as temp: repo = Path(temp)`) via `repo=repo` to each of the three `driver.expand_selectors(manifest, [...], repo=repo)` calls so the test asserts missing-id6, missing-file, and unknown-set `DriverError` behavior cleanly in isolation rather than scanning the live 4,219-record workspace repository 27 times.
  2. In `tests/test_oc_runipd.py`, replace bare `atexit.register` on `_BASE_DRIVER_REPO_TEMPLATE` with `tests/support.py::register_process_tempdir` (with a cache-reset callback clearing `_BASE_DRIVER_REPO_TEMPLATE`, removing the `atexit` import if no longer used).
  3. Wire `_enable_inproc_pinned_and_skip_baseline(self)` and `_skip_opencode_policy_probe(self)` into `setUp` of the remaining non-policy/non-sandbox classes that still lack them: `EndOfRunDispositionSummaryTests`, `HostResumeIntegratesInsteadOfDispatchingTests`, `SelfFinalizeHelperTests` (add `_skip_opencode_policy_probe`), `SpecEditReportBehavioralTests` (add `_skip_opencode_policy_probe`), and `StartupAttentionIntegrityReportTests` (also replacing raw `git init` in `StartupAttentionIntegrityReportTests` with `_clone_base_driver_repo`). Keep every policy-observation, hardened-sandbox, watchdog (`StallWatchdogTests`), and subprocess-pinning test class untouched.
  4. Add a focused behavioral regression test in `tests/test_oc_runipd.py::SelectorErrorTests` (zero `inspect`, `ast`, regex, or line-count code-pinning checks) verifying that `driver.expand_selectors` with a populated temporary repository still resolves valid backlog and spec tokens and still raises `DriverError` naming the unresolved token on missing tokens when invoked under `artifact_meta.scan_once()`.
  - Depends on: E-01
  - Expected outcome: All tests in `tests/test_oc_runipd.py` pass with 0 failures, zero deleted tests or assertions, deterministic tempdir cleanup, and measurable wall-clock and `>= 0.5s` call-duration reduction compared to the `E-01` baseline.
  - Execution state: pending

### Task group 3: Enable in-process pinned CLI and cached capability probes in `tests/test_ctrlc_prompt_injection.py`

- [ ] E-03 Wire `tests/support.py::inproc_pinned_cli()` and worker-cached real `detect_host_capabilities` into `tests/test_ctrlc_prompt_injection.py` while preserving the 11s slow-start floor verbatim:
  1. In `tests/test_ctrlc_prompt_injection.py`, add a module-level autouse pytest fixture (or extend `_reset_stop_globals`; no test in this module asserts operating system (OS) sandbox capability probing or pinned-CLI subprocess spawning) that:
     - (a) enters `tests/support.py::inproc_pinned_cli()`; and
     - (b) patches `agent_workflows/host_sandbox_profile.py::detect_host_capabilities` and `agent_workflows/runners/oc.py::detect_host_capabilities` with a worker-cached wrapper matching `tests/test_oc_runipd.py::_cached_detect_host_capabilities` (capturing the original unwrapped `detect_host_capabilities`, passing through uncached when `kiro_registry`, `kiro_version_runner`, or `now` is non-`None`, caching by `(host, platform_name)`, and returning a fresh `HostSandboxCapabilities.from_dict(cached.to_dict())` copy per call).
  2. Strictly preserve `FAKE_START_DELAY="11"`, `FAKE_START_DELAY_MAX_INV="1"`, and `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS = 60.0` in `tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_survive_slow_host_start_both_hosts` across `[oc]` and `[agy]` (~23.5s irreducible combined floor), and keep every POSIX `SIGINT`, checkpoint, wind-down, and prompt-injection assertion untouched (zero deleted tests or assertions).
  - Depends on: E-01
  - Expected outcome: All tests in `tests/test_ctrlc_prompt_injection.py` pass with 0 failures, zero deleted tests or assertions, intact 11s turn-1 slow-start floor, and reduced non-timer call durations compared to the `E-01` baseline.
  - Execution state: pending

### Task group 4: Verify timings and types, commit, and run post-commit mutation probes

- [ ] E-04 Verify all checks before committing, commit the green edits, and run post-commit mutation probes:
  1. Run `python3 -m mypy agent_workflows`, targeted regression suites (`tests/test_selectors.py`, `tests/test_agy_runipd_cli.py`), same-host post-edit `python3 -m pytest -m "" --durations=0` timings on both `tests/test_oc_runipd.py` and `tests/test_ctrlc_prompt_injection.py`, and bare `python3 -m pytest` (core merge gate).
  2. Commit the green edits across the three declared paths via `aw commit 25piv-vox42 -- agent_workflows/runner_shared.py tests/test_oc_runipd.py tests/test_ctrlc_prompt_injection.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree).
  3. Run the two post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-04` against that committed `HEAD` and verify `"head"` matches `git rev-parse HEAD`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and all targeted suites pass with 0 failures and measured reductions against the `E-01` baselines, the green edits are committed cleanly via `aw commit`, and both post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Profiling on current HEAD measured `tests/test_oc_runipd.py` at 34.13s across 30 tests `>= 0.5s` (27.63s in backlog `46fuz-mey44` at `4a2132d67`) and `tests/test_ctrlc_prompt_injection.py` at 28.92s across 9 tests `>= 0.5s` (27.24s in backlog `46fuz-mey44`), of which 23.54s is the intentional, irreducible 11s turn-1 slow-start floor across `[oc]` and `[agy]`.
- `cProfile` on `tests/test_oc_runipd.py::SelectorErrorTests.test_unresolved_selector_identifies_missing_file_or_id6` showed 1.956s spent in 3 calls to `agent_workflows/runner_shared.py::expand_selectors` triggering 27 calls to `agent_workflows/selectors.py::resolve` and 6 full-tree `agent_workflows/artifact_meta.py::check_freshness` scans against the live workspace repository because `repo=` was omitted and `expand_selectors` did not enter `artifact_meta.scan_once()`.
- Static inspection of `tests/test_oc_runipd.py` confirmed that `EndOfRunDispositionSummaryTests`, `HostResumeIntegratesInsteadOfDispatchingTests`, `SelfFinalizeHelperTests`, `SpecEditReportBehavioralTests`, and `StartupAttentionIntegrityReportTests` carry zero policy/sandbox/pinning assertions yet omit `_enable_inproc_pinned_and_skip_baseline` and/or `_skip_opencode_policy_probe`, and `_BASE_DRIVER_REPO_TEMPLATE` uses bare `atexit.register`.
- Static inspection of `tests/test_ctrlc_prompt_injection.py` confirmed zero references to `inproc_pinned_cli` or `detect_host_capabilities` caching.
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `AGENTS.md`): no `inspect`, `ast`, regex, or line-count code-pinning checks.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `agent_workflows/runner_shared.py::expand_selectors` does not wrap selector resolution and unresolved-selector diagnostics in `artifact_meta.scan_once()`, causing 6 to 9 redundant `check_freshness` rescans per missing token; `SelectorErrorTests::test_unresolved_selector_identifies_missing_file_or_id6` amplifies this by omitting `repo=` and scanning the live 4,219-record repository (1.38s isolated, 1.96s profiled). |
| F-02 | Medium | Low | Performance | Five remaining non-policy/non-sandbox classes in `tests/test_oc_runipd.py` still omit `_enable_inproc_pinned_and_skip_baseline` and/or `_skip_opencode_policy_probe`, and `_BASE_DRIVER_REPO_TEMPLATE` uses bare `atexit.register`. |
| F-03 | Medium | Low | Performance | `tests/test_ctrlc_prompt_injection.py` does not enter `tests/support.py::inproc_pinned_cli()` or cache real `detect_host_capabilities` across its non-timer tests (while 23.54s / 81.4% of the file remains the irreducible 11s x 2 slow-start floor). |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    S["runner_shared.expand_selectors"] --> SO["Enter artifact_meta.scan_once() around resolution and diagnostics"]
    SO --> OC["tests/test_oc_runipd.py: isolate SelectorErrorTests repo + wire remaining non-policy classes + register_process_tempdir"]
    SO --> CC["tests/test_ctrlc_prompt_injection.py: autouse inproc_pinned_cli + worker-cached detect_host_capabilities (preserve 11s floor)"]
    OC --> V["Verify mypy and suites, commit 3 files, and run 2 post-commit mutation probes"]
    CC --> V
```

1. **`agent_workflows/runner_shared.py` (Remediation Risk: Low):** Wrap `expand_selectors` in `with artifact_meta.scan_once():` to coalesce freshness scans across `_resolve_selector_token` and `describe_unresolved_plan_selector`.
2. **`tests/test_oc_runipd.py` (Remediation Risk: Low):** Isolate `SelectorErrorTests::test_unresolved_selector_identifies_missing_file_or_id6` onto an empty temporary repo, register `_BASE_DRIVER_REPO_TEMPLATE` via `register_process_tempdir`, wire `_enable_inproc_pinned_and_skip_baseline` and `_skip_opencode_policy_probe` into the five remaining non-policy/non-sandbox classes (and `_clone_base_driver_repo` into `StartupAttentionIntegrityReportTests`), and add a behavioral `expand_selectors` regression test.
3. **`tests/test_ctrlc_prompt_injection.py` (Remediation Risk: Low):** Enable `inproc_pinned_cli()` and worker-cached real `detect_host_capabilities` via an autouse fixture while preserving `FAKE_START_DELAY="11"`, `FAKE_START_DELAY_MAX_INV="1"`, and all POSIX `SIGINT` tests verbatim.
4. **Verify, commit, and run mutation probes (Remediation Risk: Low):** Verify `mypy`, regression suites, bare `python3 -m pytest`, and same-host before/after `--durations=0` timings; commit the three declared paths via `aw commit`; and run two post-commit `tools/mutation_probe.py` checks against committed `HEAD`.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff7` Order 07 (`57vex-wix23`).
  - Carrier: 57vex-wix23

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `agent_workflows/runner_shared.py`, `tests/test_oc_runipd.py`, and `tests/test_ctrlc_prompt_injection.py`.
- Under-scope: none. Covers backlog `46fuz-mey44` target files #2 (`tests/test_oc_runipd.py`) and #3 (`tests/test_ctrlc_prompt_injection.py`) plus the measured `runner_shared.expand_selectors` multi-scan hotspot, backed by post-commit mutation probes.

## Required tests / validation

- Same-host pre-edit (`E-01`) and post-edit (`E-04`) `python3 -m pytest -m "" --durations=0` pass outputs, wall-clock timings, and `>= 0.5s` call-duration sums for `tests/test_oc_runipd.py` and `tests/test_ctrlc_prompt_injection.py`, plus `git diff` confirming zero deleted tests or assertions, untouched policy/sandbox/watchdog classes, preserved 11s slow-start constants, and zero code-pinning checks.
- Regression suites: `tests/test_selectors.py` and `tests/test_agy_runipd_cli.py`.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Two post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: coalesces internal read-only metadata freshness scans during selector expansion and optimizes test fixtures without changing Command-Line Interface (CLI) flags, output contracts, specifications, or user documentation.

## Open questions

No open questions. Backlog `46fuz-mey44` and executed Wave 6 plan `80zub-qub21` establish all selector, watchdog, slow-start sensitivity, non-weakening, and mutation-probe boundaries.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual outputs from `python3 -m pytest -m "" tests/test_selectors.py tests/test_agy_runipd_cli.py` and `python3 -m pytest -o addopts="" tests/test_oc_runipd.py -k "SelectorErrorTests or SelectorResolutionTests"` confirming 0 failures and intact `DriverError` messaging under `artifact_meta.scan_once()`.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste actual same-host pre-edit (`E-01`) and post-edit (`E-04`) `python3 -m pytest -m "" --durations=0 tests/test_oc_runipd.py` outputs confirming 0 failures and measurable wall-clock and `>= 0.5s` call-duration reduction (including `SelectorErrorTests::test_unresolved_selector_identifies_missing_file_or_id6` dropping below 0.10s), plus `git diff tests/test_oc_runipd.py` confirming zero deleted tests or assertions, untouched policy/sandbox/watchdog/pinning classes, `register_process_tempdir` cleanup on `_BASE_DRIVER_REPO_TEMPLATE`, and zero code-pinning checks.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste actual same-host pre-edit (`E-01`) and post-edit (`E-04`) `python3 -m pytest -m "" --durations=0 tests/test_ctrlc_prompt_injection.py` outputs confirming 0 failures and reduced non-timer call durations, plus `git diff tests/test_ctrlc_prompt_injection.py` confirming zero deleted tests or assertions, preserved `FAKE_START_DELAY="11"`, `FAKE_START_DELAY_MAX_INV="1"`, and `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS = 60.0`, and zero code-pinning checks.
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
