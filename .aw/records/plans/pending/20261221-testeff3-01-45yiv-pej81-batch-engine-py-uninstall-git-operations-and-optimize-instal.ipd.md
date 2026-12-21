---
id: 45yiv-pej81
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/45yiv-pej81.jsonl; use `aw show 45yiv-pej81`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Batch engine.py uninstall git operations and optimize installer, CLI, and placement switch suites

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate per-file `git` subprocess churn inside `agent_workflows/engine.py` during uninstall and deep cleanup, fix the live-host `AW_CONFIG_DIR` isolation leak in `tests/test_cli.py`, and reduce redundant fixture setup in `tests/test_installer.py`, `tests/test_placement_switch_execute.py`, and `tests/test_placement_switch_companion_execute.py` without weakening defect detection. This Implementation Plan Document (IPD) is Order 01 of plan Set `testeff3` (orchestrated by `77meg-kiq16`), implementing Wave 3 thorough-suite speedup work for backlog item `38fax-dub38`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Batch git queries and removals in `agent_workflows/engine.py`

- [ ] E-01 Batch per-file `git` subprocess calls inside `agent_workflows/engine.py` for uninstall, deep cleanup, and optional staging while keeping existing helper signatures and behavior unchanged. Add `_git_tracked_paths(repo_root)` (one `git -C <repo_root> ls-files -z` call returning a set of tracked POSIX paths) and `_git_dirty_paths(repo_root)` (one `git --no-optional-locks -C <repo_root> status --porcelain -z` call classifying modified, staged, or untracked paths). Update `plan_deep_cleanup` to query tracked and dirty sets once per repository instead of calling `git_is_tracked` and `_git_file_state` per file. Add `_uninstall_remove_many(repo_root, rels, use_git, tracked=None)` that partitions existing paths using the tracked set, removes tracked paths in chunks of at most 200 paths via `git -C <repo_root> rm -rf --quiet -- <chunk>` (falling back per path to `_uninstall_remove` only if a chunk returns nonzero), and unlinks or removes untracked paths directly in Python. Use `_uninstall_remove_many` in `uninstall_repo` (manifest and pre-manifest branches) and `run_deep_cleanup`. Also support batching optional adds (`git_add_optional`) when `_batch_git_adds` is active or via a batched helper used by `install_into_repo` that filters ignored paths via `git -C <repo_root> check-ignore --stdin -z` before staging non-ignored paths in chunks, preserving exact ignored-path tolerance and error semantics. Keep `git_is_tracked`, `_uninstall_remove`, `_git_file_state`, and `git_add_optional` callable directly with unchanged signatures.
  - Depends on: none
  - Expected outcome: `uninstall_repo` and `run_deep_cleanup` drop from roughly 730 to 880 `git` subprocess calls per uninstall to fewer than 20 `git` subprocess calls, with identical tracked/untracked removal, drift preservation, `changed_out` lists, and `at_risk` classification.
  - Execution state: pending

### Task group 2: Fix `tests/test_cli.py` isolation leak and optimize installer and placement switch suites

- [ ] E-02 Fix the live-host configuration leak in `tests/test_cli.py::CliTestBase.setUp` (saving and removing `AW_CONFIG_DIR` in `setUp`, restoring it in `tearDown`, and running `ListStatusTests.test_status_shows_environment_readout` with `cwd=self.base` so `aw status` cannot scan live host repositories), and reuse worker-cached clean-install template clones across the slowest multi-state setup loops in `tests/test_installer.py` named in `## Proposed changes` item 2 without skipping any state row, consent mode, or assertion.
  - Depends on: E-01
  - Expected outcome: `tests/test_cli.py::ListStatusTests::test_status_shows_environment_readout` runs completely isolated from host configuration and drops from roughly 10.6s to under 0.5s, and `tests/test_installer.py` and `tests/test_cli.py` pass with 0 failures, identical collected test counts, and measurable wall-clock reductions.
  - Execution state: pending

- [ ] E-03 Audit and optimize per-fault-point fixture setup overhead in `tests/test_placement_switch_execute.py` (especially `TestPlacementSwitchExecute.test_03_fault_points_resume_to_same_end_state`, `test_04_pre_sources_removed_fault_points_rollback_byte_identical`, and `test_05_rollback_refused_after_sources_removed_and_resume_completes`) and `tests/test_placement_switch_companion_execute.py` (especially `TestPlacementSwitchCompanionExecute.test_case_2_resume_all_fault_points_pair_c`, `test_case_2_resume_all_fault_points_pair_a`, and `test_case_3_rollback_pre_sources_removed_pair_a`). Cache repeated customized starting worlds per worker on top of `tests/repo_template.py` helpers (re-binding paths and `project_id` per test directory) so each fault-point iteration copies a pre-committed starting world instead of re-running repeated setup git commits, while preserving every fault point, rollback byte-identity digest check, and resume assertion.
  - Depends on: E-01
  - Expected outcome: All tests in `tests/test_placement_switch_execute.py` and `tests/test_placement_switch_companion_execute.py` pass with 0 failures, identical fault-point and rollback coverage, and measurable wall-clock reductions on top of `E-01`'s batched uninstall speedup.
  - Execution state: pending

### Task group 3: Commit, verify timings and types, and run post-commit mutation probes

- [ ] E-04 Commit the `E-01` through `E-03` edits via `aw commit 45yiv-pej81 -- agent_workflows/engine.py tests/test_installer.py tests/test_cli.py tests/test_placement_switch_execute.py tests/test_placement_switch_companion_execute.py` (required before `E-05` because `tools/mutation_probe.py::probe` creates its isolated worktree from committed `HEAD`). Run `python3 -m mypy agent_workflows` and measure before-and-after `python3 -m pytest -m ""` timings across all four suites plus `tests/test_repo_template.py`.
  - Depends on: E-02, E-03
  - Expected outcome: All four target suites and `tests/test_repo_template.py` pass with 0 failures and measurable wall-time reductions, `python3 -m mypy agent_workflows` reports 0 issues, and all edits are committed cleanly on the lane `HEAD`.
  - Execution state: pending

- [ ] E-05 Run post-commit `tools/mutation_probe.py` against four representative production functions exercised by these suites: (1) `agent_workflows/engine.py::uninstall_repo` (`--op return-none`) against `tests/test_installer.py`, (2) `agent_workflows/engine.py::plan_deep_cleanup` (`--op return-none`) against `tests/test_cli.py`, (3) `agent_workflows/cli.py::_run_status` (`--op return-none`) against `tests/test_cli.py`, and (4) `agent_workflows/placement_switch.py::execute_placement_switch` (`--op return-none`) against `tests/test_placement_switch_execute.py tests/test_placement_switch_companion_execute.py`.
  - Depends on: E-04
  - Expected outcome: All four `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`, proving unchanged defect detection.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Profiling `tests/test_cli.py::UninstallTests::test_uninstall_deep_removes_scaffolding` (3.82s total) and `tests/test_placement_switch_execute.py::TestPlacementSwitchExecute::test_01_to_home_happy_path_from_private_target` (2.03s total) revealed that `agent_workflows/engine.py` invokes `git -C <dir> ls-files --error-unmatch` (`git_is_tracked`) 367 to 415 times, `git -C <dir> rm -rf` (`_uninstall_remove`) 360 to 362 times, `git --no-optional-locks status --porcelain` (`_git_file_state`) 51 times, and `git -C <dir> add --` (`git_add_optional`) 10 to 12 times per uninstall.
- `agent_workflows/engine.py::_batch_git_adds` already batches required `git_run(..., ["add", "--", ...])` calls in chunks of 500 paths, providing the repository precedent for chunked git batching inside `engine.py`.
- Profiling `tests/test_cli.py::ListStatusTests::test_status_shows_environment_readout` (10.63s under pytest) revealed 92 calls to `agent_workflows/cli.py::_collect_repo_status_details` and 43 calls to `agent_workflows/attention.py::scan` because `agent_workflows/config.py::config_dir` checks `AW_CONFIG_DIR` before `XDG_CONFIG_HOME` and `CliTestBase.setUp` did not isolate `AW_CONFIG_DIR`.
- `tools/mutation_probe.py::probe` checks out committed `HEAD` into a detached worktree, so `E-01` through `E-03` must be committed before running `E-05`.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): never write tests that inspect source code using `inspect`, `ast`, or regexes.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `agent_workflows/engine.py::uninstall_repo`, `plan_deep_cleanup`, and `run_deep_cleanup` spawn 730 to 880 per-file `git` subprocesses per uninstall, dominating runtime in `tests/test_installer.py` (67.03s), `tests/test_cli.py` (31.80s), `tests/test_placement_switch_companion_execute.py` (30.14s), and `tests/test_placement_switch_execute.py` (25.42s). |
| F-02 | High | Low | Correctness / Isolation | `tests/test_cli.py::CliTestBase.setUp` isolates `XDG_CONFIG_HOME` without clearing `AW_CONFIG_DIR`, causing `ListStatusTests.test_status_shows_environment_readout` to read host configuration and scan live host repositories (10.63s). |
| F-03 | Medium | Low | Performance | `tests/test_placement_switch_execute.py` and `tests/test_placement_switch_companion_execute.py` repeat customized pre-switch repository setups across every fault-point iteration (`test_03_fault_points_resume_to_same_end_state` at 10.09s and `test_case_2_resume_all_fault_points_pair_c` at 13.40s). |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Batch git ls-files, status, rm, and optional add in engine.py"] --> E2["E-02: Isolate AW_CONFIG_DIR in test_cli.py and cache templates in test_installer.py"]
    E1 --> E3["E-03: Cache customized fault-point fixtures in placement_switch suites"]
    E2 --> E4["E-04: Commit changes, run mypy, and measure before/after suite timings"]
    E3 --> E4
    E4 --> E5["E-05: Run post-commit tools/mutation_probe.py on 4 production targets"]
```

1. **`agent_workflows/engine.py` (Remediation Risk: Low):** Add `_git_tracked_paths` (`git ls-files -z`), `_git_dirty_paths` (`git status --porcelain -z`), `_uninstall_remove_many` (chunked `git rm -rf --quiet --` with per-path `_uninstall_remove` fallback on nonzero chunk exit), and batched ignored-aware optional staging for `git_add_optional`. Wire them into `uninstall_repo`, `plan_deep_cleanup`, `run_deep_cleanup`, and `install_into_repo` while keeping single-path helper functions intact.
2. **`tests/test_cli.py` and `tests/test_installer.py` (Remediation Risk: Low):** Clear or redirect `AW_CONFIG_DIR` in `CliTestBase.setUp` (restoring in `tearDown`) so `agent_workflows/config.py::config_dir` never reads live host config, run `ListStatusTests.test_status_shows_environment_readout` with `cwd=self.base`, and reuse cached clean-install clones built on `tests/repo_template.py::copy_installed_template_repo` or `tests/support.py::clone_template_git_repo` across redundant multi-state setup loops in `tests/test_installer.py` (`UntrackedGitignoreInstallTests.test_the_users_gitignore_is_managed_without_being_clobbered`, `InstallPreservationTests.test_every_existing_file_state_is_handled_without_clobbering`, `InstallerEndToEndTests.test_native_agent_files_mirroring`, and `UninstallApplyTests.test_every_consent_mode_disposes_of_a_drifted_file_correctly`).
3. **`tests/test_placement_switch_execute.py` and `tests/test_placement_switch_companion_execute.py` (Remediation Risk: Low):** Cache repeated customized starting worlds per worker on top of `tests/repo_template.py` so each fault-point iteration clones a prepared starting state instead of repeating setup commits.
4. **Commit, timing, type-check, and mutation proof (Remediation Risk: Low):** Commit via `aw commit`, run `python3 -m mypy agent_workflows` and before/after `pytest -m ""` timings, and run all four post-commit `tools/mutation_probe.py` checks confirming `"verdict": "killed"` and `"baseline_failing": 0`.

## Deferred / out of scope (with reason)

- Runner integration suites (`tests/test_fix_it_global_caps.py`, `tests/test_production_fix_it.py`, `tests/test_merge_gate_spec_anchors.py`, `tests/test_lane_rule_break_detection.py`): owned by Set `testeff3` Order 02 (`48nes-neh55`).
  - Carrier: 48nes-neh55
- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` measurement: owned by Set `testeff3` Order 06 (`17fej-puq13`).
  - Carrier: 17fej-puq13

## Scope check

- Over-scope: none. Declared `scope_paths` contain only the 5 files directly edited by `E-01` through `E-03` (`agent_workflows/engine.py`, `tests/test_installer.py`, `tests/test_cli.py`, `tests/test_placement_switch_execute.py`, and `tests/test_placement_switch_companion_execute.py`).
- Under-scope: none. Every top-20 install, uninstall, CLI, and placement-switch file from backlog `38fax-dub38` (#1, #5, #9, #13) plus its shared `engine.py` bottleneck and mutation-probe verification is covered.

## Required tests / validation

- Before and after `python3 -m pytest -m ""` pass counts and wall-clock timings for `tests/test_installer.py`, `tests/test_cli.py`, `tests/test_placement_switch_execute.py`, and `tests/test_placement_switch_companion_execute.py`, plus `tests/test_repo_template.py`.
- Direct subprocess-count verification on `tests/test_cli.py::UninstallTests::test_uninstall_deep_removes_scaffolding` confirming `git` spawns drop from roughly 800+ to fewer than 20.
- `python3 -m mypy agent_workflows` (0 issues).
- Four post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, and `"verdict": "killed"`.

## Spec / documentation sync

N/A: batches internal `git` subprocess calls in `agent_workflows/engine.py` with unchanged CLI flags, output contracts, and file-handling semantics, and optimizes internal test fixtures.

## Open questions

No open questions. Backlog `38fax-dub38` and executed Set `testeff2` (`92naf-nop94`, `15but-vix35`) establish the target files, mutation-probe requirement, and behavioral test standards.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual command output showing (1) a `git` subprocess count measurement during `tests/test_cli.py::UninstallTests::test_uninstall_deep_removes_scaffolding` confirming fewer than 20 `git` invocations (down from roughly 880) and (2) passing runs of `python3 -m pytest -m "" tests/test_installer.py tests/test_cli.py` with 0 failures and unchanged `at_risk` / `changed_out` behavior.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste actual before and after `python3 -m pytest -m ""` timings and pass counts for `tests/test_cli.py` (including `ListStatusTests::test_status_shows_environment_readout` running under 0.5s with `AW_CONFIG_DIR` set in the ambient environment) and `tests/test_installer.py`, showing 0 failures and identical collected test counts.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste actual before and after `python3 -m pytest -m ""` timings and pass counts for `tests/test_placement_switch_execute.py` and `tests/test_placement_switch_companion_execute.py`, showing 0 failures, identical collected test counts, and reduced duration on `test_03_fault_points_resume_to_same_end_state` and `test_case_2_resume_all_fault_points_pair_c`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste `git rev-parse HEAD` and `git show --stat HEAD` for the committed `E-01` through `E-03` changes, `python3 -m pytest -m "" tests/test_repo_template.py` (0 failures), and `python3 -m mypy agent_workflows` (0 issues).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Paste actual JSON outputs from all four post-commit `python3 tools/mutation_probe.py <target> --op return-none --format json -- -n auto -m "" <test_files>` runs (`agent_workflows/engine.py::uninstall_repo` against `tests/test_installer.py`, `agent_workflows/engine.py::plan_deep_cleanup` against `tests/test_cli.py`, `agent_workflows/cli.py::_run_status` against `tests/test_cli.py`, and `agent_workflows/placement_switch.py::execute_placement_switch` against `tests/test_placement_switch_execute.py tests/test_placement_switch_companion_execute.py`) showing `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 45yiv-pej81 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/engine.py`, `tests/test_installer.py`, `tests/test_cli.py`, `tests/test_placement_switch_execute.py`, and `tests/test_placement_switch_companion_execute.py`. Justify any out-of-scope edit at finalize with `--scope-reason`; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 45yiv-pej81 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 45yiv-pej81 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
