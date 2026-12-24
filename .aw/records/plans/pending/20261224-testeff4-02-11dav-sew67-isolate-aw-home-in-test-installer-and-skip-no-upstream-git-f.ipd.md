---
id: 11dav-sew67
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/11dav-sew67.jsonl; use `aw show 11dav-sew67`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Isolate AW_HOME in test_installer and skip no-upstream git fetch in engine.py

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix the ambient `AW_HOME` host-isolation leak in `tests/test_installer.py` (which writes ~150 throwaway test repo registrations into the host's ambient `AW_HOME/config/registry.json`, causing cross-worker `registry.json.lock` contention and ~0.20s physical-disk `os.fsync` pauses per install), eliminate wasted `git fetch --quiet` spawns on local repositories without an upstream tracking branch in `agent_workflows/engine.py::run_git_diagnostics`, and reuse cached installed-repo fixtures across remaining uncached setup loops in `tests/test_installer.py` (52.39s baseline), backed by post-commit `tools/mutation_probe.py` proof. This Implementation Plan Document (IPD) is Order 02 of plan Set `testeff4` (orchestrated by `98dur-rev21`), graduating backlog item `93tuh-kah85`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Skip upstream-less `git fetch` in `agent_workflows/engine.py`

- [ ] E-01 Update `agent_workflows/engine.py::run_git_diagnostics` to check whether the current branch has an upstream tracking branch (`git rev-parse --abbrev-ref @{u}`) BEFORE spawning `git fetch --quiet`:
  1. Keep `git --no-optional-locks status --porcelain`, `git rev-parse --abbrev-ref HEAD`, and `git rev-parse --abbrev-ref @{u}` unchanged.
  2. Run `git fetch --quiet` (with its existing 3.0s timeout and exception handling) ONLY when `has_tracking` is `True` (so repositories with a configured upstream still fetch before running `git rev-list --left-right --count HEAD...<tracking_branch>`, while local-only repositories with no upstream skip the wasted `git fetch` subprocess).
  3. Keep `agent_workflows/engine.py::classify_git_state` and all interactive/non-interactive warning and prompt behaviors completely unchanged.
  4. Add a behavioral test in `tests/test_installer.py` confirming that `run_git_diagnostics` skips `git fetch` on a local repository without an upstream tracking branch and still invokes `git fetch` and reports behind-remote warnings when an upstream tracking branch exists.
  - Depends on: none
  - Expected outcome: Local-only repository installs spawn one fewer `git` subprocess per `engine.run` call, upstream behind-remote detection remains identical, and all tests in `tests/test_installer.py` and `tests/test_cli.py` pass with 0 failures.
  - Execution state: pending

### Task group 2: Isolate `AW_HOME` and optimize remaining uncached setups in `tests/test_installer.py`

- [ ] E-02 Isolate `AW_HOME` and optimize remaining setup overhead in `tests/test_installer.py` without removing any test row, mode, or assertion:
  1. Add a module-level pytest autouse fixture (plus `setUpModule` / `tearDownModule` for `python3 -m unittest tests/test_installer.py` runs so every `TestCase` stays isolated without modifying ~25 separate `setUp` methods) that activates before any template cache builds its first install, points `AW_HOME`, `AW_CONFIG_DIR` (or unsets ambient `AW_CONFIG_DIR` so `XDG_CONFIG_HOME` is not overridden), and `XDG_CONFIG_HOME` at dedicated leaf subdirectories under `tempfile.gettempdir()` (sibling to test repo temp directories, never `tempfile.gettempdir()` itself or an ancestor of test repos so `agent_workflows/project_registry.py` path-security containment checks pass), registers the temp root with `tests/support.py::register_process_tempdir`, clears `agent_workflows/project_context.py::_RESOLVE_CTX_CACHE.clear()` and `agent_workflows/project_context.py::_resolve_stored_physical_classes_cached.cache_clear()` on transitions where needed, and restores all three environment variables on teardown. Verify that tests explicitly asserting `AW_HOME`, `XDG_CONFIG_HOME`, or `project_registry` behavior continue to override them cleanly and pass without pollution.
  2. Register `_INSTALLED_ENGINE_TEMPLATES` and `_INSTALLED_GITIGNORE_TEMPLATES` temporary directories via `tests/support.py::register_process_tempdir` (with cache reset callbacks) instead of bare `atexit.register`.
  3. Audit the slowest remaining uncached setup loops in `tests/test_installer.py` (`InstallPreservationTests`, `UntrackedGitignoreInstallTests`, `InstallerEndToEndTests.test_native_agent_files_mirroring`, `OverwritePromptTests.test_every_prompt_answer_has_the_right_effect_and_exit_code`, `InstallCorrectnessTests.test_rollback_removes_create_setup_artifacts_files`, `TargetLayoutResolutionTests.test_every_repo_shape_resolves_and_installs_to_the_right_layout`, and `InstallLeftoverDefaultRemoveTests`) and reuse `_copy_installed_engine_repo` or `clone_template_git_repo` wherever identical pre-install states are rebuilt repeatedly, preserving every no-clobber, idempotence, rollback, and leftover-removal assertion.
  - Depends on: E-01
  - Expected outcome: `tests/test_installer.py` writes zero entries to the ambient host `AW_HOME/config/registry.json`, passes with 0 failures and zero removed tests, and achieves a substantial wall-clock reduction from the 52.39s baseline.
  - Execution state: pending

### Task group 3: Commit, verify timings and types, and run post-commit mutation probes

- [ ] E-03 Commit the `E-01` and `E-02` edits across the two declared paths via `aw commit 11dav-sew67 -- agent_workflows/engine.py tests/test_installer.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree), run `python3 -m mypy agent_workflows`, bare `python3 -m pytest` (core merge gate), `tests/test_cli.py`, `tests/test_repo_template.py`, and before-and-after `python3 -m pytest -m "" tests/test_installer.py` timings, and run the two post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-03`.
  - Depends on: E-01, E-02
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest`, `tests/test_installer.py`, `tests/test_cli.py`, and `tests/test_repo_template.py` pass with 0 failures and a large measured wall-time reduction in `tests/test_installer.py`, and both post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Profiling `tests/test_installer.py::InstallPreservationTests.test_every_existing_file_state_is_handled_without_clobbering` (7.32s under `cProfile`, 4.01s under pytest) revealed 7 calls to `agent_workflows/project_registry.py::register_or_update_project` -> `_write_registry_unlocked` spending 1.625s (0.203s each) in `posix.fsync` because `tests/test_installer.py` inherits the ambient `AW_HOME` (pointing to physical storage rather than an isolated temporary directory) and serializes all 6 xdist workers on one `registry.json.lock`.
- Subprocess tracing of the same test also revealed 7 calls to `git fetch --quiet` inside `agent_workflows/engine.py::run_git_diagnostics` on local throwaway repositories that have no remotes and no upstream tracking branch.
- `tests/test_cli.py::CliTestBase` fixed the analogous `AW_CONFIG_DIR` host-isolation leak in executed Wave 3 plan `45yiv-pej81`; `tests/test_installer.py` needs the same isolation for `AW_HOME`.
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, regex, or line-count code-pinning assertions.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Correctness / Performance | `tests/test_installer.py` (52.39s across 55 slow tests) never isolates `AW_HOME`, polluting the ambient `AW_HOME/config/registry.json` on every install, contending on `registry.json.lock` across xdist workers, and paying ~0.20s per `os.fsync` on physical disk (~25s to 30s of wasted time). |
| F-02 | Medium | Low | Performance | `agent_workflows/engine.py::run_git_diagnostics` runs `git fetch --quiet` unconditionally before checking `git rev-parse --abbrev-ref @{u}`, wasting a subprocess spawn on every local-only repository with no upstream branch. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Check @{u} before git fetch in engine.py and add behavioral test"] --> E2["E-02: Isolate AW_HOME and cache remaining setups in test_installer.py"]
    E2 --> E3["E-03: Commit changes, run mypy and timings, and run 2 mutation probes"]
```

1. **`agent_workflows/engine.py` (Remediation Risk: Low):** Reorder the upstream check (`git rev-parse --abbrev-ref @{u}`) ahead of `git fetch --quiet` in `run_git_diagnostics` so `git fetch --quiet` runs only when an upstream tracking branch exists.
2. **`tests/test_installer.py` (Remediation Risk: Low):** Isolate `AW_HOME` (and default `XDG_CONFIG_HOME`) to a temporary directory registered with `tests/support.py::register_process_tempdir` across both pytest and unittest runs, register existing template caches via `register_process_tempdir`, add the `run_git_diagnostics` behavioral test, and reuse `_copy_installed_engine_repo` / `clone_template_git_repo` in remaining uncached setup loops.
3. **Commit, verify timings, and mutation proof (Remediation Risk: Low):** Commit via `aw commit`, verify `mypy`, `tests/test_cli.py`, `tests/test_repo_template.py`, and before/after `tests/test_installer.py` timings, and run two post-commit `tools/mutation_probe.py` checks.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff4` Order 06 (`22gij-qiv38`).
  - Carrier: 22gij-qiv38

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `agent_workflows/engine.py` and `tests/test_installer.py`.
- Under-scope: none. Covers backlog `93tuh-kah85` target file #4, its ambient `AW_HOME` leak, `agent_workflows/engine.py::run_git_diagnostics`, and post-commit mutation probes.

## Required tests / validation

- Before and after `python3 -m pytest -m "" tests/test_installer.py` pass counts and wall-clock timings.
- Regression verification across `tests/test_cli.py` and `tests/test_repo_template.py`.
- Verification that running `tests/test_installer.py` leaves the ambient `AW_HOME/config/registry.json` untouched.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Two post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, and `"verdict": "killed"`.

## Spec / documentation sync

N/A: skips no-op `git fetch` when no upstream tracking branch exists and isolates test `AW_HOME` state; no command-line interface (CLI) flags, output contracts, or user documentation change.

## Open questions

No open questions. Backlog `93tuh-kah85` and executed Wave 3 plan `45yiv-pej81` establish the isolation, non-weakening, and mutation-probe rules.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual outputs from `python3 -m pytest -m "" tests/test_cli.py tests/test_repo_template.py` and the new `run_git_diagnostics` behavioral test in `tests/test_installer.py` confirming 0 failures, no `git fetch` spawn on local-only repos, and preserved upstream behind-remote detection when an upstream branch exists.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_installer.py` pass counts and wall-clock timings confirming 0 failures, zero removed tests (collected count after >= before), ambient `AW_HOME` untouched during test execution, and substantial wall-clock speedup from the 52.39s baseline.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-02` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (including the `N passed` summary line), and actual JSON outputs from both post-commit `python3 tools/mutation_probe.py <target> --op <op> --format json -- -n auto -m "" tests/test_installer.py` runs: (1) `agent_workflows/engine.py::install_into_repo` (`--op return-none`) and (2) `agent_workflows/engine.py::classify_git_state` (`--op return-none`), each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 11dav-sew67 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/engine.py` and `tests/test_installer.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 11dav-sew67 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 11dav-sew67 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
