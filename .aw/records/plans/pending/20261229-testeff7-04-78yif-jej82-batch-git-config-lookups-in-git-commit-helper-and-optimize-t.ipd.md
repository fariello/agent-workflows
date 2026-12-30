---
id: 78yif-jej82
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/78yif-jej82.jsonl; use `aw show 78yif-jej82`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Batch git config lookups in git_commit_helper and optimize test_hook_and_suite_fix_it and test_production_fix_it

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate a measured per-commit `git config` subprocess bottleneck in `agent_workflows/git_commit_helper.py::agent_commit_identity` and remove uncached pinned Command-Line Interface (CLI), policy-probe, capability-probe, and repository-setup overhead across `tests/test_production_fix_it.py` (ranked #5 in backlog `46fuz-mey44` at 23.07s across 12 slow tests; 23.01s isolated on current HEAD) and `tests/test_hook_and_suite_fix_it.py` (ranked #6 in backlog `46fuz-mey44` at 20.81s across 6 slow tests; 19.40s isolated on current HEAD):

1. In `agent_workflows/git_commit_helper.py::agent_commit_identity`: replace the four sequential `_git_config_get` subprocess calls (`user.name`, `user.email`, `commit.gpgsign`, `user.signingkey`) with one batched `_REAL_POPEN` call to `git config --get-regexp --null`. This saves 3 git subprocess spawns on every commit across the repository (32 calls in one `tests/test_production_fix_it.py` test alone) while preserving exact `git config --get` last-value-wins precedence, including empty overrides.
2. In `tests/test_hook_and_suite_fix_it.py`: wire `tests/support.py::inproc_pinned_cli()` and worker-cached real `detect_host_capabilities` into `DriverHookAndSuiteFixItTests.setUp` (eliminating 4.22s of cold `python3 -P -c` `driver_begin`/`driver_finalize` spawns in `test_v01_e01` alone while still executing real git `pre-commit` and `pre-merge-commit` hooks). Replace per-subtest `git init` + `git config` + `RecordBuilder` + `git commit` inside `_setup_driver_fixture` with a worker-cached committed fixture template built on `tests/support.py::clone_template_git_repo` and registered via `tests/support.py::register_process_tempdir`.
3. In `tests/test_production_fix_it.py`: patch `agent_workflows/runners/oc.py::observe_opencode_policy` in `TestProductionFixIt.setUp` (skipping the per-subtest `oc_runipd.run_queue` startup policy probe) and add a focused behavioral regression test for batched `agent_workflows/git_commit_helper.py::agent_commit_identity` covering empty-override precedence and valueless entries.

Preserve every hook-refusal, combined-red sendback, fix-it retry, budget exhaustion, and report assertion on both `oc` and `agy`, backed by post-commit `tools/mutation_probe.py` evidence. This Implementation Plan Document (IPD) is Order 04 of plan Set `testeff7` (orchestrated by `42tus-fij77`), graduating backlog item `46fuz-mey44`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Batch `git config` reads in `agent_workflows/git_commit_helper.py`

- [ ] E-01 Capture pre-edit baseline timings for `tests/test_hook_and_suite_fix_it.py` and `tests/test_production_fix_it.py`, then batch the four `git config` reads inside `agent_workflows/git_commit_helper.py::agent_commit_identity`:
  1. Before editing any file, run `python3 -m pytest -m "" --durations=0 tests/test_hook_and_suite_fix_it.py` and `python3 -m pytest -m "" --durations=0 tests/test_production_fix_it.py` on the unmodified base commit. Record each pass summary, wall-clock duration, and `>= 0.5s` call-duration sum for `V-02` and `V-03`.
  2. In `agent_workflows/git_commit_helper.py`, add an internal helper `_git_config_get_many(repo_root: Path, keys: Sequence[str], *, env: Optional[Mapping[str, str]] = None) -> Dict[str, Optional[str]]` using `_REAL_POPEN` (keeping `_git_config_get` intact for any direct callers or tests that patch it):
     - Return `{}` immediately without spawning `git` when `keys` is empty.
     - Build the anchored regex dynamically from lowercased keys (`"^(?:" + "|".join(re.escape(k.lower()) for k in keys) + ")$"`) and invoke `git config --get-regexp --null <pattern>` with the same `cwd_path` and `_ensure_essential_os_env` handling as `_git_config_get`.
     - When `proc.returncode == 0`, split `out` on `"\0"` (ignoring trailing empty segment). For each non-empty record, split on the first newline (`key, sep, raw_val = rec.partition("\n")`), fold `k = key.strip().lower()`, compute `val = raw_val.strip() if sep else ""`, and unconditionally overwrite `result[orig_key] = val if val else None` for matching requested keys. Retaining the last occurrence unconditionally (including empty or valueless later entries) matches `git config --get` precedence so a local empty override such as `user.signingkey =` clears an earlier global signing key rather than leaking it.
     - Treat exit code 1 (no matching keys) and any other nonzero exit code as `{k: None for k in keys}`. On `subprocess.TimeoutExpired`, kill and wait on `proc` cleanly before returning `{k: None for k in keys}`; on `OSError` or other exceptions, return `{k: None for k in keys}` identically to `_git_config_get`.
  3. Update `agent_workflows/git_commit_helper.py::agent_commit_identity` to populate `cfg_name`, `cfg_email`, `cfg_gpgsign`, and `cfg_signingkey` from one `_git_config_get_many` call (falling back to `_git_config_get` only if `_git_config_get` was monkeypatched away from its module default `_DEFAULT_GIT_CONFIG_GET`), preserving all committer-name, `+aw` email-tagging, `GIT_CONFIG_COUNT` signing-key override, and trailer composition semantics byte-for-byte.
  - Depends on: none
  - Expected outcome: `agent_commit_identity` executes 1 `git config` subprocess instead of 4 on every commit, preserves exact `git config --get` last-occurrence precedence (including empty and valueless overrides), and passes `tests/test_agent_commit_identity.py` and `tests/test_git_commit_helper.py` with 0 failures.
  - Execution state: pending

### Task group 2: Optimize fixtures and pinned CLI in `tests/test_hook_and_suite_fix_it.py`

- [ ] E-02 Wire `inproc_pinned_cli()`, worker-cached `detect_host_capabilities`, and a worker-cached committed fixture template into `tests/test_hook_and_suite_fix_it.py::DriverHookAndSuiteFixItTests` without deleting any test or assertion:
  1. In `tests/test_hook_and_suite_fix_it.py::DriverHookAndSuiteFixItTests.setUp`:
     - (a) enter `tests/support.py::inproc_pinned_cli()` (unwound via `self.addCleanup`), eliminating cold `python3 -P -c` spawns on `driver_begin` and `driver_finalize` while still invoking real `git commit` / `git merge` so all `.git/hooks/pre-commit` and `.git/hooks/pre-merge-commit` hook tests fire identically; and
     - (b) patch `agent_workflows/host_sandbox_profile.py::detect_host_capabilities` and `agent_workflows/runners/oc.py::detect_host_capabilities` with a worker-cached wrapper matching `tests/test_oc_runipd.py::_cached_detect_host_capabilities` (passing through uncached when any keyword override is non-`None` and returning fresh `HostSandboxCapabilities.from_dict(cached.to_dict())` copies).
     (Do not add a dead `observe_opencode_policy` patch here: every `DriverHookAndSuiteFixItTests` method calls `execute_item` directly with `run_opencode` mocked and invokes `observe_opencode_policy` 0 times.)
  2. Replace per-subtest `git init` + 3 `git config` + `RecordBuilder` + `git add` + `git commit` inside `tests/test_hook_and_suite_fix_it.py::DriverHookAndSuiteFixItTests._setup_driver_fixture` with a worker-cached committed base repository template keyed by `id6` returning `(tpl_repo, rel_plan_path)` (built on `tests/support.py::clone_template_git_repo(..., with_commit=False, branch="main")` committed with `env=support.clean_git_env()`, registered via `tests/support.py::register_process_tempdir` with a cache-reset callback, and cloned via `shutil.copytree(..., symlinks=True, copy_function=shutil.copy, ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"))`). Keep per-test `run_dir`, `state`, and `item` construction fresh in `td` using `rel_plan_path` for `item["configured_file"]`.
  3. Preserve all unit tests (`UnitHookAndSuiteFixItTests`) and all six `DriverHookAndSuiteFixItTests` methods across both `oc_runipd` and `agy_runipd` untouched (zero deleted tests, subtests, or assertions).
  - Depends on: E-01
  - Expected outcome: All tests in `tests/test_hook_and_suite_fix_it.py` pass with 0 failures, zero deleted tests or assertions, real git hook enforcement intact, and substantial wall-clock and `>= 0.5s` call-duration reduction compared to the `E-01` baseline.
  - Execution state: pending

### Task group 3: Patch policy probe and add batched identity regression test in `tests/test_production_fix_it.py`

- [ ] E-03 Patch `observe_opencode_policy` in `tests/test_production_fix_it.py::TestProductionFixIt.setUp` and add a behavioral regression test for batched `agent_commit_identity` without deleting any existing test or assertion:
  1. In `tests/test_production_fix_it.py::TestProductionFixIt.setUp`, patch `agent_workflows/runners/oc.py::observe_opencode_policy` to return `oc_runipd.lane_containment.PolicyObservation(result="observed")` (unwound via `self.addCleanup`), preventing redundant per-subtest `oc_runipd.run_queue` startup policy probes while leaving all 12 `test_e10_*` cases and `test_e11_reclaimed_lane_not_in_report_preserved_lane_is` on both `oc` and `agy` untouched.
  2. Add a focused behavioral regression test in `tests/test_production_fix_it.py` (zero `inspect`, `ast`, regex, or line-count code-pinning checks) verifying `agent_workflows/git_commit_helper.py::agent_commit_identity` reads `user.name`, `user.email`, `commit.gpgsign`, and `user.signingkey` accurately when set in repository config, honors empty-value override precedence (an earlier non-empty `user.signingkey` cleared by a later empty `user.signingkey =` with `commit.gpgsign=true` still injects `GIT_CONFIG_KEY_0=user.signingkey`), handles valueless entries (such as bare `commit.gpgsign`) identically to `_git_config_get`, and handles absent keys without raising.
  - Depends on: E-01
  - Expected outcome: All tests in `tests/test_production_fix_it.py` pass with 0 failures, zero deleted tests, subtests, or assertions, and lower wall-clock and `>= 0.5s` call-duration sums compared to the `E-01` baseline.
  - Execution state: pending

### Task group 4: Verify timings and types, commit, and run post-commit mutation probes

- [ ] E-04 Verify all checks before committing, commit the green edits, and run post-commit mutation probes:
  1. Run `python3 -m mypy agent_workflows`, targeted regression suites (`tests/test_agent_commit_identity.py`, `tests/test_git_commit_helper.py`), same-host post-edit `python3 -m pytest -m "" --durations=0` timings on both `tests/test_hook_and_suite_fix_it.py` and `tests/test_production_fix_it.py`, and bare `python3 -m pytest` (core merge gate).
  2. Commit the green edits across the three declared paths via `aw commit 78yif-jej82 -- agent_workflows/git_commit_helper.py tests/test_hook_and_suite_fix_it.py tests/test_production_fix_it.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree).
  3. Run the two post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-04` against that committed `HEAD` and verify `"head"` matches `git rev-parse HEAD`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and all targeted suites pass with 0 failures and measured reductions against the `E-01` baselines, the green edits are committed cleanly via `aw commit`, and both post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Profiling on current HEAD measured `tests/test_production_fix_it.py` at 23.01s across 12 tests `>= 0.5s` (23.07s in backlog `46fuz-mey44` at `4a2132d67`) and `tests/test_hook_and_suite_fix_it.py` at 19.40s across 6 tests `>= 0.5s` (20.81s in backlog `46fuz-mey44`).
- `cProfile` and runtime spy instrumentation on `tests/test_hook_and_suite_fix_it.py::DriverHookAndSuiteFixItTests.test_v01_e01_hook_refusal_finalize_sendback_and_recovery` (6.99s call) showed 2.658s in `driver_finalize` and 1.564s in `driver_begin` (4.222s total across 8 pinned-CLI spawns) and 2 `detect_host_capabilities` calls (0 `observe_opencode_policy` calls because `execute_item` is called with `run_opencode` mocked), plus per-subtest `git init` / `git commit` inside `_setup_driver_fixture`.
- `cProfile` and runtime spy instrumentation on `tests/test_production_fix_it.py::TestProductionFixIt.test_e10_01_backlog_production_stall_then_success` showed 8 calls to `agent_workflows/git_commit_helper.py::agent_commit_identity` spawning 32 sequential `_git_config_get` subprocesses (4 per commit) plus 1 `observe_opencode_policy` probe per `oc` subtest during `oc_runipd.run_queue` startup.
- `agent_workflows/git_commit_helper.py` is a guarded module (listed in `quickpipe.excluded_paths`), so this plan uses the standard pipeline with explicit regression coverage (`tests/test_agent_commit_identity.py` and `tests/test_git_commit_helper.py`) and post-commit mutation probing.
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `AGENTS.md`): no `inspect`, `ast`, regex, or line-count code-pinning checks.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `tests/test_hook_and_suite_fix_it.py::DriverHookAndSuiteFixItTests` omits `support.inproc_pinned_cli()` and `detect_host_capabilities` caching (spending 4.22s on 8 cold `driver_begin`/`driver_finalize` spawns in `test_v01_e01` alone) and runs fresh `git init` + `git commit` per subtest in `_setup_driver_fixture`. |
| F-02 | High | Low | Performance | `agent_workflows/git_commit_helper.py::agent_commit_identity` spawns four sequential `git config --get` subprocesses per commit instead of one batched `git config --get-regexp --null` call. |
| F-03 | Low | Low | Performance | `tests/test_production_fix_it.py::TestProductionFixIt.setUp` leaves `oc_runipd.observe_opencode_policy` unpatched, triggering one startup policy probe per `oc` subtest inside `oc_runipd.run_queue`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    G["git_commit_helper.agent_commit_identity"] --> MP{"_git_config_get monkeypatched?"}
    MP -- "Yes" --> LEG["Call patched _git_config_get for each key"]
    MP -- "No" --> BAT["Single _REAL_POPEN git config --get-regexp --null (last occurrence wins)"]
    BAT --> H["tests/test_hook_and_suite_fix_it.py: inproc_pinned_cli + cached template + caps cache"]
    BAT --> P["tests/test_production_fix_it.py: startup policy patch + batched identity regression test"]
    LEG --> H
    LEG --> P
    H --> V["Verify mypy and suites, commit 3 files, and run 2 post-commit mutation probes"]
    P --> V
```

1. **`agent_workflows/git_commit_helper.py` (Remediation Risk: Low):** Add `_git_config_get_many` using one `_REAL_POPEN` `git config --get-regexp --null` call with last-occurrence-wins parsing (including empty and valueless overrides) and use it in `agent_commit_identity` (with automatic fallback when `_git_config_get` is monkeypatched).
2. **`tests/test_hook_and_suite_fix_it.py` (Remediation Risk: Low):** Enable `inproc_pinned_cli()`, worker-cached `detect_host_capabilities`, and a worker-cached committed fixture template registered via `register_process_tempdir` in `DriverHookAndSuiteFixItTests`, keeping real git hooks and all assertions intact.
3. **`tests/test_production_fix_it.py` (Remediation Risk: Low):** Patch `observe_opencode_policy` in `TestProductionFixIt.setUp` and add a behavioral regression test for batched `agent_commit_identity` (including empty-override precedence and valueless entries).
4. **Verify, commit, and run mutation probes (Remediation Risk: Low):** Verify `mypy`, regression suites, bare `python3 -m pytest`, and same-host before/after `--durations=0` timings; commit the three declared paths via `aw commit`; and run two post-commit `tools/mutation_probe.py` checks against committed `HEAD`.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff7` Order 07 (`57vex-wix23`).
  - Carrier: 57vex-wix23

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `agent_workflows/git_commit_helper.py`, `tests/test_hook_and_suite_fix_it.py`, and `tests/test_production_fix_it.py`.
- Under-scope: none. Covers backlog `46fuz-mey44` target files #5 (`tests/test_production_fix_it.py`) and #6 (`tests/test_hook_and_suite_fix_it.py`) plus the shared per-commit `git config` bottleneck in `agent_workflows/git_commit_helper.py`, backed by post-commit mutation probes.

## Required tests / validation

- Same-host pre-edit (`E-01`) and post-edit (`E-04`) `python3 -m pytest -m "" --durations=0` pass outputs, wall-clock timings, and `>= 0.5s` call-duration sums for `tests/test_hook_and_suite_fix_it.py` and `tests/test_production_fix_it.py`, plus `git diff` confirming zero deleted tests, subtests, or assertions and zero code-pinning checks.
- Regression suites: `tests/test_agent_commit_identity.py` and `tests/test_git_commit_helper.py`.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Two post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: batches four internal `git config` reads into one `git config --get-regexp --null` call and optimizes test fixtures without changing CLI flags, output contracts, specifications, or user documentation.

## Open questions

No open questions. Backlog `46fuz-mey44` and executed Wave 6 plan `15ved-bug88` establish all runner-fixture caching, non-weakening, and mutation-probe rules.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual outputs from `python3 -m pytest -m "" tests/test_agent_commit_identity.py tests/test_git_commit_helper.py` and the new batched `agent_commit_identity` behavioral test in `tests/test_production_fix_it.py` confirming 0 failures across configured keys, signing overrides, empty-override precedence, valueless entries, and absent keys.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste actual same-host pre-edit (`E-01`) and post-edit (`E-04`) `python3 -m pytest -m "" --durations=0 tests/test_hook_and_suite_fix_it.py` outputs confirming 0 failures across all unit and driver tests on both `oc_runipd` and `agy_runipd` and substantial wall-clock and `>= 0.5s` call-duration reduction, plus `git diff tests/test_hook_and_suite_fix_it.py` confirming zero deleted tests, subtests, or assertions, real git hook enforcement intact, and zero code-pinning checks.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste actual same-host pre-edit (`E-01`) and post-edit (`E-04`) `python3 -m pytest -m "" --durations=0 tests/test_production_fix_it.py` outputs confirming 0 failures across all 12 `test_e10_*` cases, `test_e11_reclaimed_lane_not_in_report_preserved_lane_is`, and the new batched-identity regression test, plus `git diff tests/test_production_fix_it.py` confirming zero deleted tests, subtests, or assertions and zero code-pinning checks.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-03` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (including the `N passed` summary line), and actual JSON outputs from both post-commit `tools/mutation_probe.py` runs:
    1. `python3 tools/mutation_probe.py agent_workflows/git_commit_helper.py::agent_commit_identity --op raise --format json -- -n auto -m "" tests/test_agent_commit_identity.py tests/test_production_fix_it.py`, and
    2. `python3 tools/mutation_probe.py agent_workflows/runner_shared.py::finalize_refusal_is_hook_refusal --op return-false --format json -- -n auto -m "" tests/test_hook_and_suite_fix_it.py`,
    each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 78yif-jej82 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/git_commit_helper.py`, `tests/test_hook_and_suite_fix_it.py`, and `tests/test_production_fix_it.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 78yif-jej82 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 78yif-jej82 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
