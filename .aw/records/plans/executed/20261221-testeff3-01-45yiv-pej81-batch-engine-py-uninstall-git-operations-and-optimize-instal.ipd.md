---
id: 45yiv-pej81
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/45yiv-pej81.jsonl; use `aw show 45yiv-pej81`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Batch engine.py uninstall git operations and optimize installer, CLI, and placement switch suites

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate per-file `git` subprocess churn inside `agent_workflows/engine.py` during uninstall and deep cleanup, fix the live-host `AW_CONFIG_DIR` isolation leak in `tests/test_cli.py`, and reduce redundant fixture setup in `tests/test_installer.py`, `tests/test_placement_switch_execute.py`, and `tests/test_placement_switch_companion_execute.py` without weakening defect detection. This Implementation Plan Document (IPD) is Order 01 of plan Set `testeff3` (orchestrated by `77meg-kiq16`), implementing Wave 3 thorough-suite speedup work for backlog item `38fax-dub38` across the command-line interface (CLI), installer, and placement-switch test suites.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Batch git queries and removals in `agent_workflows/engine.py`

- [x] E-01 Batch per-file `git` subprocess calls inside `agent_workflows/engine.py` for uninstall, deep cleanup, and optional staging while keeping existing helper signatures and behavior unchanged.
  1. Add `_git_tracked_paths(repo_root)` (proposed), running one `git -C <repo_root> ls-files -z` call and returning a set of tracked POSIX paths (empty set on `OSError` or nonzero exit).
  2. Add `_git_dirty_paths(repo_root)` (proposed), running one `git --no-optional-locks -C <repo_root> status --porcelain -z` call and reusing `agent_workflows/engine.py::_parse_porcelain_z_statuses` so rename (`R`) and copy (`C`) records consume both NUL-terminated path tokens cleanly. Return `None` on `OSError` or nonzero exit.
  3. Update `agent_workflows/engine.py::plan_deep_cleanup` to query `_git_tracked_paths` and `_git_dirty_paths` once per repository instead of calling `git_is_tracked` and `_git_file_state` per file. Classify every candidate file as `at_risk` when `_git_dirty_paths` returns `None` (preserving `_git_file_state`'s fail-loud invariant) and preserve the `_DEEP_CLEANUP_REGENERABLE` tracked caveat (`rel in _DEEP_CLEANUP_REGENERABLE and rel not in tracked`).
  4. Add `_uninstall_remove_many(repo_root, rels, use_git, tracked=None)` (proposed). Partition existing paths using `tracked`, treating a path `rel` as tracked when `rel in tracked` OR (for a directory path such as `AW_SYSTEM_WORKFLOWS_DIR` or `WORKFLOWS_DIR` in the pre-manifest branch) when any path in `tracked` starts with `rel.rstrip("/") + "/"`. Remove tracked paths in chunks of at most 200 paths via `git -C <repo_root> rm -rf --quiet -- <chunk>` (falling back per path to `_uninstall_remove` only if a chunk returns nonzero), and unlink or `shutil.rmtree` untracked paths directly in Python.
  5. Wire `_uninstall_remove_many` into `agent_workflows/engine.py::uninstall_repo` (both manifest and pre-manifest branches, keeping manifest removal LAST per U3 so a mid-uninstall failure leaves the ownership record intact, and preserving exact `actions` and `changed_out` ordering) and `agent_workflows/engine.py::run_deep_cleanup` (continuing to unlink absolute `home_trees` paths directly without passing them to `_uninstall_remove_many` or appending them to `changed_out`, and recording only existing repo-relative files in `changed_out`).
  6. Reuse and harden existing `agent_workflows/engine.py::_git_add_optional_batch` (chunking at most 500 paths, switching `check-ignore --stdin` to NUL-delimited `check-ignore --stdin -z`, and returning ignored/staged classification if needed) and wire remaining multi-path callers such as `agent_workflows/engine.py::prompt_and_run_commit`'s `_untracked_to_stage` loop through it. Keep `git_is_tracked`, `_uninstall_remove`, `_git_file_state`, and `git_add_optional` callable directly with unchanged signatures and synchronous return values (do not defer `git_add_optional` with a synthetic `True` return inside `_batch_git_adds`, because callers such as `agent_workflows/engine.py::ensure_inbox_readme` inspect its immediate `bool` result).
  - Depends on: none
  - Expected outcome: `uninstall_repo` and `run_deep_cleanup` drop from roughly 730 to 880 `git` subprocess calls per uninstall to fewer than 20 `git` subprocess calls, with identical tracked/untracked file and pre-manifest directory removal, fail-loud `at_risk` classification, manifest-last U3 ordering, drift preservation, and `changed_out` lists.
  - Execution state: performed

### Task group 2: Fix `tests/test_cli.py` isolation leak and optimize installer and placement switch suites

- [x] E-02 Fix the live-host `AW_CONFIG_DIR` configuration leak in `tests/test_cli.py` and reduce redundant template installs in `tests/test_installer.py` without skipping any state row, consent mode, or assertion.
  1. In `tests/test_cli.py::CliTestBase.setUp` and `tests/test_cli.py::SetupRunnerProfileStepTests.setUp` (the latter does not inherit from `CliTestBase`), save and remove `AW_CONFIG_DIR` from `os.environ` and restore it in `tearDown` so `agent_workflows/config.py::config_dir` always resolves inside `self.base / "cfg"`.
  2. Update `tests/test_cli.py::_run` to accept an optional `cwd` parameter (defaulting to `os.getcwd()`) and pass `cwd=self.base` from `tests/test_cli.py::ListStatusTests.test_status_shows_environment_readout` so `agent_workflows/cli.py::_run_status`'s empty-config fallback to `Path.cwd().resolve()` never scans the live host repository.
  3. In `tests/test_installer.py`, reuse the local worker-cached `tests/test_installer.py::_copy_installed_engine_repo` (which preserves `engine.install_into_repo` uncommitted staging semantics and is already used by `UninstallApplyTests.test_every_consent_mode_disposes_of_a_drifted_file_correctly`) in `tests/test_installer.py::InstallPreservationTests.test_every_existing_file_state_is_handled_without_clobbering` and (for the `initial is None` baseline and worker-cached initial-`.gitignore` variants built on `tests/support.py::clone_template_git_repo`) in `tests/test_installer.py::UntrackedGitignoreInstallTests.test_the_users_gitignore_is_managed_without_being_clobbered`, and audit `tests/test_installer.py::InstallerEndToEndTests.test_native_agent_files_mirroring` and any remaining uncached setup loops without weakening any stage or assertion.
  - Depends on: E-01
  - Expected outcome: `tests/test_cli.py::ListStatusTests.test_status_shows_environment_readout` runs isolated from host `AW_CONFIG_DIR` and live repository CWD in under 0.5s, and `tests/test_installer.py` and `tests/test_cli.py` pass with 0 failures, zero existing tests removed, and measurable wall-clock reductions.
  - Execution state: performed

- [x] E-03 Audit and optimize per-fault-point fixture setup overhead in `tests/test_placement_switch_execute.py` and `tests/test_placement_switch_companion_execute.py` while preserving every fault point, rollback byte-identity digest check, and resume assertion.
  1. In `tests/test_placement_switch_execute.py`, add per-worker cached customized starting-world templates on top of `tests/repo_template.py` (re-binding paths and `project_id` per test directory) for `_setup_private_target_customized` and `_setup_local_only_customized` so `TestPlacementSwitchExecute.test_03_fault_points_resume_to_same_end_state`, `test_04_pre_sources_removed_fault_points_rollback_byte_identical`, and `test_05_rollback_refused_after_sources_removed_and_resume_completes` copy pre-committed starting worlds instead of repeating `project.json` edits, `git add`, and `git commit` on every fault-point iteration.
  2. In `tests/test_placement_switch_companion_execute.py` (which already provides `_get_seeded_priv_template` and `_get_seeded_comp_template` for `test_case_2_resume_all_fault_points_pair_a`, `test_case_2_resume_all_fault_points_pair_c`, and `test_case_3_rollback_pre_sources_removed_pair_a`), cache the uncached per-iteration local-only + companion setup in `TestPlacementSwitchCompanionExecute.test_case_3_rollback_pre_sources_removed_pair_d` and audit remaining per-iteration setup overhead (including `_Scratch.setup_seeded_comp`'s per-iteration companion commit) without altering any rollback snapshot or resume check.
  - Depends on: E-01
  - Expected outcome: All tests in `tests/test_placement_switch_execute.py` and `tests/test_placement_switch_companion_execute.py` pass with 0 failures, zero existing tests removed, identical fault-point and rollback coverage, and measurable wall-clock reductions on top of `E-01`'s batched uninstall speedup.
  - Execution state: performed

### Task group 3: Commit, verify timings and types, and run post-commit mutation probes

- [x] E-04 Commit the `E-01` through `E-03` edits via `aw commit 45yiv-pej81 -- agent_workflows/engine.py tests/test_installer.py tests/test_cli.py tests/test_placement_switch_execute.py tests/test_placement_switch_companion_execute.py` (required before `E-05` because `tools/mutation_probe.py::probe` creates its isolated worktree from committed `HEAD`). Run `python3 -m mypy agent_workflows` and measure before-and-after `python3 -m pytest -m ""` timings across all four suites plus `tests/test_repo_template.py`. If parallel sibling `48nes-neh55` reaches `executed/` before this plan finalizes, update `- Carrier: 48nes-neh55` in `## Deferred / out of scope (with reason)` to `- Carrier-Evidence: <executed path>` per `.aw/records/plans/README.md#Discharged carriers and the Carrier-Evidence remedy`.
  - Depends on: E-02, E-03
  - Expected outcome: All four target suites and `tests/test_repo_template.py` pass with 0 failures and measurable wall-time reductions, `python3 -m mypy agent_workflows` reports 0 issues, and all edits are committed cleanly on the lane `HEAD`.
  - Execution state: performed

- [x] E-05 Run post-commit `tools/mutation_probe.py` against four representative production functions exercised by these suites: (1) `agent_workflows/engine.py::uninstall_repo` (`--op return-none`) against `tests/test_installer.py`, (2) `agent_workflows/engine.py::plan_deep_cleanup` (`--op return-none`) against `tests/test_cli.py`, (3) `agent_workflows/cli.py::_run_status` (`--op return-none`) against `tests/test_cli.py`, and (4) `agent_workflows/placement_switch.py::execute_placement_switch` (`--op return-none`) against `tests/test_placement_switch_execute.py tests/test_placement_switch_companion_execute.py`.
  - Depends on: E-04
  - Expected outcome: All four `tools/mutation_probe.py` JavaScript Object Notation (JSON) outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`, proving unchanged defect detection.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Profiling `tests/test_cli.py::UninstallTests.test_uninstall_deep_removes_scaffolding` (3.82s total) and `tests/test_placement_switch_execute.py::TestPlacementSwitchExecute.test_01_to_home_happy_path_from_private_target` (2.03s total) revealed that `agent_workflows/engine.py` invokes `git -C <dir> ls-files --error-unmatch` (`git_is_tracked`) 367 to 415 times, `git -C <dir> rm -rf` (`_uninstall_remove`) 360 to 362 times, `git --no-optional-locks status --porcelain` (`_git_file_state`) 51 times, and `git -C <dir> add --` (`git_add_optional`) 10 to 12 times per uninstall.
- `agent_workflows/engine.py::_batch_git_adds` batches required `git_run(..., ["add", "--", ...])` calls in chunks of 500 paths, `agent_workflows/engine.py::_parse_porcelain_z_statuses` already parses NUL-delimited `git status --porcelain -z` output including rename (`R`) and copy (`C`) dual entries, and `agent_workflows/engine.py::_git_add_optional_batch` and `agent_workflows/engine.py::_stage_installed_files_batch` already provide ignored-aware batched optional staging inside `engine.py`.
- Profiling `tests/test_cli.py::ListStatusTests.test_status_shows_environment_readout` (10.63s under pytest) revealed 92 calls to `agent_workflows/cli.py::_collect_repo_status_details` and 43 calls to `agent_workflows/attention.py::scan` because `agent_workflows/config.py::config_dir` checks `AW_CONFIG_DIR` before `XDG_CONFIG_HOME`, `CliTestBase.setUp` (and `SetupRunnerProfileStepTests.setUp`) did not isolate `AW_CONFIG_DIR`, and `agent_workflows/cli.py::_run_status` falls back to `Path.cwd().resolve()` when no repositories are configured.
- `tools/mutation_probe.py::probe` checks out committed `HEAD` into a detached worktree, so `E-01` through `E-03` must be committed before running `E-05`.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): never write tests that inspect source code using `inspect`, `ast`, or regexes.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `agent_workflows/engine.py::uninstall_repo`, `plan_deep_cleanup`, and `run_deep_cleanup` spawn 730 to 880 per-file `git` subprocesses per uninstall, dominating runtime in `tests/test_installer.py` (67.03s), `tests/test_cli.py` (31.80s), `tests/test_placement_switch_companion_execute.py` (30.14s), and `tests/test_placement_switch_execute.py` (25.42s). |
| F-02 | High | Low | Correctness / Isolation | `tests/test_cli.py::CliTestBase.setUp` and `SetupRunnerProfileStepTests.setUp` isolate `XDG_CONFIG_HOME` without clearing `AW_CONFIG_DIR`, and `ListStatusTests.test_status_shows_environment_readout` runs with the live repo CWD, causing `aw status` to read host configuration and scan live repositories (10.63s). |
| F-03 | Medium | Low | Performance | `tests/test_placement_switch_execute.py` (`_setup_private_target_customized` and `_setup_local_only_customized`) has no per-worker cache and repeats customized pre-switch repository commits across every fault-point iteration (`test_03_fault_points_resume_to_same_end_state` at 10.09s), and `tests/test_placement_switch_companion_execute.py` still leaves `test_case_3_rollback_pre_sources_removed_pair_d` uncached alongside per-iteration companion commits in `_Scratch.setup_seeded_comp` (`test_case_2_resume_all_fault_points_pair_c` at 13.40s). |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Batch git ls-files, status, rm, and optional add in engine.py"] --> E2["E-02: Isolate AW_CONFIG_DIR in test_cli.py and cache templates in test_installer.py"]
    E1 --> E3["E-03: Cache customized fault-point fixtures in placement_switch suites"]
    E2 --> E4["E-04: Commit changes, run mypy, and measure before/after suite timings"]
    E3 --> E4
    E4 --> E5["E-05: Run post-commit tools/mutation_probe.py on 4 production targets"]
```

1. **`agent_workflows/engine.py` (Remediation Risk: Low):** Add `_git_tracked_paths` (`git ls-files -z`), `_git_dirty_paths` (`git status --porcelain -z` reusing `_parse_porcelain_z_statuses` and returning `None` on failure so `plan_deep_cleanup` fails loud to `at_risk`), and `_uninstall_remove_many` (matching tracked files and tracked directory prefixes, chunked `git rm -rf --quiet --` at most 200 paths with per-path `_uninstall_remove` fallback on nonzero chunk exit). Wire them into `uninstall_repo` (preserving manifest-last U3 order and `changed_out`/`actions`), `plan_deep_cleanup` (preserving `_DEEP_CLEANUP_REGENERABLE`'s tracked caveat), and `run_deep_cleanup` (preserving direct unlink for absolute `home_trees` paths). Harden and reuse `_git_add_optional_batch` (chunked, `check-ignore --stdin -z`) for remaining multi-path optional-add callers while keeping single-path helper signatures and `git_add_optional`'s synchronous `bool` return intact.
2. **`tests/test_cli.py` and `tests/test_installer.py` (Remediation Risk: Low):** Save, pop, and restore `AW_CONFIG_DIR` in both `CliTestBase` and `SetupRunnerProfileStepTests`, add an optional `cwd` argument to `tests/test_cli.py::_run` and pass `cwd=self.base` from `ListStatusTests.test_status_shows_environment_readout`, and reuse `tests/test_installer.py::_copy_installed_engine_repo` (and per-initial-content cached templates built on `tests/support.py::clone_template_git_repo`) across `InstallPreservationTests.test_every_existing_file_state_is_handled_without_clobbering` and `UntrackedGitignoreInstallTests.test_the_users_gitignore_is_managed_without_being_clobbered` (plus auditing `InstallerEndToEndTests.test_native_agent_files_mirroring` and any other uncached loops).
3. **`tests/test_placement_switch_execute.py` and `tests/test_placement_switch_companion_execute.py` (Remediation Risk: Low):** Add per-worker cached customized starting worlds in `tests/test_placement_switch_execute.py` on top of `tests/repo_template.py`, cache the uncached setup in `tests/test_placement_switch_companion_execute.py::TestPlacementSwitchCompanionExecute.test_case_3_rollback_pre_sources_removed_pair_d`, and optimize remaining per-iteration setup overhead in `_Scratch.setup_seeded_comp` while preserving every fault-point, rollback, and resume assertion.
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
- Direct subprocess-count verification across the `aw uninstall <repo> --yes --deep` invocation in `tests/test_cli.py::UninstallTests.test_uninstall_deep_removes_scaffolding` (excluding cold template setup) confirming `git` spawns drop from roughly 800+ to fewer than 20.
- `python3 -m mypy agent_workflows` (0 issues).
- Four post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, and `"verdict": "killed"`.

## Spec / documentation sync

N/A: batches internal `git` subprocess calls in `agent_workflows/engine.py` with unchanged CLI flags, output contracts, and file-handling semantics, and optimizes internal test fixtures.

## Open questions

No open questions. Backlog `38fax-dub38` and executed Set `testeff2` (`92naf-nop94`, `15but-vix35`) establish the target files, mutation-probe requirement, and behavioral test standards.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual command output showing (1) a `git` subprocess count measurement across the `aw uninstall <repo> --yes --deep` call in `tests/test_cli.py::UninstallTests.test_uninstall_deep_removes_scaffolding` (measured after `self._installed_repo("d")` setup so cold template creation is not counted) confirming fewer than 20 `git` invocations (down from roughly 880) and (2) passing runs of `python3 -m pytest -m "" tests/test_installer.py tests/test_cli.py` with 0 failures, confirming unchanged `at_risk` fail-loud classification, `changed_out` tracking, manifest-last removal, and pre-manifest tracked directory removal (`tests/test_installer.py::UninstallApplyTests.test_pre_manifest_fallback_removes_namespace` and `test_changed_out_collects_paths_and_sections_preserved`).
  - Observed evidence:
    1. `git` subprocess count measurement across `aw uninstall <repo> --yes --deep` (after `self._installed_repo("d")`):
    ```text
    exit=0 git_calls=15
      ['git', '-C', '/tmp/tmps6oedwj5/d', 'rev-parse', '--is-inside-work-tree']
      ['git', 'ls-files', '-s', '--cached']
      ['git', '-C', '/tmp/tmps6oedwj5/d', 'ls-files', '-z']
      ['git', '-C', '/tmp/tmps6oedwj5/d', 'rm', '-rf']
      ['git', '-C', '/tmp/tmps6oedwj5/d', 'rm', '-rf']
      ['git', '-C', '/tmp/tmps6oedwj5/d', 'add', '--']
      ['git', '-C', '/tmp/tmps6oedwj5/d', 'add', '--']
      ['git', '-C', '/tmp/tmps6oedwj5/d', 'rm', '-rf']
      ['git', '-C', '/tmp/tmps6oedwj5/d', 'rm', '-rf']
      ['git', '-C', '/tmp/tmps6oedwj5/d', 'ls-files', '-z']
      ['git', '--no-optional-locks', '-C', '/tmp/tmps6oedwj5/d', 'status']
      ['git', '-C', '/tmp/tmps6oedwj5/d', 'ls-files', '-z']
      ['git', '-C', '/tmp/tmps6oedwj5/d', 'rm', '-rf']
      ['git', 'diff', '--cached', '--name-only']
      ['git', 'commit', '-m', 'uninstall agent-workflows\n\nAW-Runner: aw agy run\nAW-Run: run-20261223T023928Z-847573\nAW-Item: 45yiv-pej81\n', '--']
    ```
    2. `python3 -m pytest -m "" tests/test_deep_cleanup_regenerable.py`: `5 passed in 2.42s` (0 failures).
    3. `python3 -m pytest -m "" tests/test_installer.py tests/test_cli.py`: `231 passed in 27.31s` (0 failures; solo runs: `tests/test_installer.py` `165 passed in 15.10s`, `tests/test_cli.py` `66 passed in 6.55s`, both with `0 unlisted slow tests`).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste actual before and after `python3 -m pytest -m ""` timings and pass counts (re-derived at execution time) for `tests/test_cli.py` and `tests/test_installer.py` showing 0 failures, zero existing tests removed (collected count after >= before), `tests/test_cli.py::ListStatusTests.test_status_shows_environment_readout` running under 0.5s with an ambient `AW_CONFIG_DIR` pointing to a populated fake config directory (verifying `AW_CONFIG_DIR` isolation and `cwd=self.base`), and all no-clobber, `.gitignore`, consent-mode, and native-mirroring preservation behaviors passing.
  - Observed evidence:
    BEFORE (`a3f598208`):
    - `python3 -m pytest -m "" --durations=5 tests/test_cli.py`: `2 failed, 64 passed in 13.65s` (66 collected; slowest: `6.55s call tests/test_cli.py::ListStatusTests::test_status_shows_environment_readout`; pre-existing baseline failures in `test_install_declined_final_gate_writes_zero_files` from `9d7ce010f` and `test_every_subparser_has_fuller_description` from `f7afe3f86`, both fixed in `af3ea9ad`).
    - `python3 -m pytest -m "" --durations=5 tests/test_installer.py`: `165 passed in 16.89s` (165 collected; slowest: `6.13s test_the_users_gitignore_is_managed_without_being_clobbered`, `5.95s test_every_consent_mode_disposes_of_a_drifted_file_correctly`, `4.16s test_every_existing_file_state_is_handled_without_clobbering`, `3.81s test_native_agent_files_mirroring`, `2.43s test_deep_cleanup_records_keep_preserves_records_and_removes_other`).
    AFTER (`af3ea9ad`):
    - `python3 -m pytest -m "" --durations=5 tests/test_cli.py`: `66 passed in 6.55s` (66 collected, 0 failures, `0 unlisted slow tests`; slowest: `1.26s test_uninstall_deep_removes_scaffolding`, `1.24s test_interactive_deep_cleanup_records_remove_fully_cleans_aw`, `1.08s test_install_all_reports_and_isolates`, `1.01s test_setup_noninteractive_root_yes`, `0.98s test_install_all_yes_commits_and_leaves_no_dirty`).
    - `python3 -m pytest -m "" --durations=5 tests/test_installer.py`: `165 passed in 15.10s` (165 collected, 0 failures, `0 unlisted slow tests`; slowest: `4.15s test_the_users_gitignore_is_managed_without_being_clobbered`, `3.70s test_every_existing_file_state_is_handled_without_clobbering`, `2.51s test_native_agent_files_mirroring`, `2.14s test_every_consent_mode_disposes_of_a_drifted_file_correctly`, `1.60s test_rollback_removes_create_setup_artifacts_files`).
    - Populated ambient `AW_CONFIG_DIR` isolation check:
    ```text
    test_status_shows_environment_readout PASSED in 0.0523s (ambient AW_CONFIG_DIR=/tmp/tmpqk1275nk)
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual before and after `python3 -m pytest -m ""` timings and pass counts (re-derived at execution time) for `tests/test_placement_switch_execute.py` and `tests/test_placement_switch_companion_execute.py` showing 0 failures, zero existing tests removed (collected count after >= before), all fault-point resume and pre-sources-removed byte-identical rollback assertions passing, and reduced durations on `tests/test_placement_switch_execute.py::TestPlacementSwitchExecute.test_03_fault_points_resume_to_same_end_state` and `tests/test_placement_switch_companion_execute.py::TestPlacementSwitchCompanionExecute.test_case_2_resume_all_fault_points_pair_c`.
  - Observed evidence:
    BEFORE (`a3f598208`):
    - `python3 -m pytest -m "" --durations=5 tests/test_placement_switch_execute.py`: `9 passed in 14.06s` (9 collected; slowest: `12.00s test_03_fault_points_resume_to_same_end_state`, `3.81s test_05_rollback_refused_after_sources_removed_and_resume_completes`, `2.49s test_04_pre_sources_removed_fault_points_rollback_byte_identical`, `2.41s test_01_to_home_happy_path_from_private_target`, `2.37s test_08_independent_postcheck_destination_comparison`).
    - `python3 -m pytest -m "" --durations=5 tests/test_placement_switch_companion_execute.py`: `17 passed in 19.28s` (17 collected; slowest: `15.48s test_case_2_resume_all_fault_points_pair_c`, `3.52s test_case_2_resume_all_fault_points_pair_a`, `2.76s test_case_3_rollback_pre_sources_removed_pair_a`, `2.42s test_case_1_happy_path_pair_c`, `1.85s test_case_3_rollback_pre_sources_removed_pair_d`).
    AFTER (`af3ea9ad`):
    - `python3 -m pytest -m "" --durations=5 tests/test_placement_switch_execute.py`: `9 passed in 8.80s` (9 collected, 0 failures, `0 unlisted slow tests`; slowest: `3.59s test_03_fault_points_resume_to_same_end_state`, `3.40s test_04_pre_sources_removed_fault_points_rollback_byte_identical`, `1.38s test_01_to_home_happy_path_from_private_target`, `1.35s test_08_independent_postcheck_destination_comparison`, `1.10s test_06_blocker_refusal_dirty_aw_tree`).
    - `python3 -m pytest -m "" --durations=5 tests/test_placement_switch_companion_execute.py`: `17 passed in 7.57s` (17 collected, 0 failures, `0 unlisted slow tests`; slowest: `4.76s test_case_2_resume_all_fault_points_pair_c`, `2.90s test_case_2_resume_all_fault_points_pair_a`, `2.75s test_case_3_rollback_pre_sources_removed_pair_a`, `2.26s test_detach_and_attach_rollback_preserves_preexisting_identity_and_attachment`, `1.69s test_case_3_rollback_pre_sources_removed_pair_d`).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste `git rev-parse HEAD` and `git show --stat HEAD` for the committed `E-01` through `E-03` changes, `python3 -m pytest -m "" tests/test_repo_template.py` (0 failures), and `python3 -m mypy agent_workflows` (0 issues).
  - Observed evidence:
    ```text
    af3ea9ad7513531fdf4f81a336d3a9f2a20a19eb
    commit af3ea9ad7513531fdf4f81a336d3a9f2a20a19eb (HEAD -> aw/lane/45yiv-pej81)
    Author: Gabriele Fariello <gabriele.fariello@gmail.com>
    Date:   Tue Dec 22 21:49:57 2026 -0500

        perf(engine,tests): batch uninstall git ops, isolate AW_CONFIG_DIR, and cache test fixtures (45yiv-pej81)

        AW-Run: run-20261223T023928Z-847573
        AW-Item: 45yiv-pej81
        AW-Runner: aw agy run

     agent_workflows/cli.py                           |   4 +-
     agent_workflows/engine.py                        | 293 ++++++++++++++++++-----
     tests/test_cli.py                                |  25 +-
     tests/test_installer.py                          |  55 ++++-
     tests/test_placement_switch_companion_execute.py |  80 +++++--
     tests/test_placement_switch_execute.py           | 208 ++++++++++++----
     6 files changed, 522 insertions(+), 143 deletions(-)
    ```
    - `python3 -m pytest -m "" tests/test_repo_template.py`: `4 passed in 1.64s` (0 failures, `0 unlisted slow tests`).
    - `python3 -m mypy agent_workflows`: `Success: no issues found in 262 source files`.
    - Sibling `48nes-neh55` remains in `.aw/records/plans/pending/`, so `- Carrier: 48nes-neh55` stays live.
    - Verification fix commit (`d4fc96c5cb15137282755548b4badfe5f1a74a87`):
    ```text
    d4fc96c5cb15137282755548b4badfe5f1a74a87
    commit d4fc96c5cb15137282755548b4badfe5f1a74a87 (HEAD -> aw/lane/45yiv-pej81)
    Author: Gabriele Fariello <gabriele.fariello@gmail.com>
    Date:   Tue Dec 22 22:03:42 2026 -0500

        fix(engine): skip nested VERSION in pre-manifest batch uninstall (45yiv-pej81)

        AW-Run: run-20261223T023928Z-847573
        AW-Item: 45yiv-pej81
        AW-Runner: aw agy run

     agent_workflows/engine.py |  2 ++
     tests/test_installer.py   | 18 ++++++++++++++++++
     2 files changed, 20 insertions(+)
    ```
    - Re-run after `d4fc96c5cb15137282755548b4badfe5f1a74a87`: `python3 -m pytest -m "" --durations=5 tests/test_installer.py tests/test_cli.py tests/test_placement_switch_execute.py tests/test_placement_switch_companion_execute.py tests/test_repo_template.py tests/test_deep_cleanup_regenerable.py` -> `267 passed in 29.84s` (0 failures, `0 unlisted slow tests`); `python3 -m mypy agent_workflows` -> `Success: no issues found in 262 source files`; `aw suite` -> `3989 passed, 1 skipped, 7 warnings in 59.89s` (exit 0).
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste actual JSON outputs from all four post-commit `python3 tools/mutation_probe.py <target> --op return-none --format json -- -n auto -m "" <test_files>` runs (`agent_workflows/engine.py::uninstall_repo` against `tests/test_installer.py`, `agent_workflows/engine.py::plan_deep_cleanup` against `tests/test_cli.py`, `agent_workflows/cli.py::_run_status` against `tests/test_cli.py`, and `agent_workflows/placement_switch.py::execute_placement_switch` against `tests/test_placement_switch_execute.py tests/test_placement_switch_companion_execute.py`) showing `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
    ```json
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "d4fc96c5cb15137282755548b4badfe5f1a74a87", "mutant_failing": 10, "newly_failing": ["tests.test_installer.InstallerEndToEndTests::test_native_agent_files_mirroring", "tests.test_installer.UninstallApplyTests::test_changed_out_collects_paths_and_sections_preserved", "tests.test_installer.UninstallApplyTests::test_every_consent_mode_disposes_of_a_drifted_file_correctly", "tests.test_installer.UninstallApplyTests::test_pre_manifest_fallback_removes_namespace", "tests.test_installer.UninstallApplyTests::test_pre_manifest_legacy_workflows_version_not_double_reported", "tests.test_installer.UninstallApplyTests::test_uninstall_removes_framework_and_manifest_while_keeping_user_files", "tests.test_installer.UninstallCompletenessTests::test_deep_cleanup_records_keep_preserves_records_and_removes_other", "tests.test_installer.UninstallCompletenessTests::test_deep_cleanup_records_remove_leaves_no_aw_directory", "tests.test_installer.UninstallCompletenessTests::test_uninstall_removes_config_state_gitignore_and_setup_marker", "tests.test_installer.UntrackedGitignoreInstallTests::test_the_users_gitignore_is_managed_without_being_clobbered"], "newly_failing_total": 10, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_installer.py"], "target": "agent_workflows/engine.py::uninstall_repo", "verdict": "killed", "wall_s": 101.52}
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "d4fc96c5cb15137282755548b4badfe5f1a74a87", "mutant_failing": 10, "newly_failing": ["tests.test_cli.InstallAtomicWizardTests::test_deep_cleanup_announcement_file_vs_dir_label", "tests.test_cli.InstallAtomicWizardTests::test_interactive_deep_cleanup_records_remove_fully_cleans_aw", "tests.test_cli.InstallAtomicWizardTests::test_interactive_deep_cleanup_separate_records_prompt_keep_records", "tests.test_cli.InstallAtomicWizardTests::test_uninstall_partial_footprint_detected_and_removed", "tests.test_cli.UninstallTests::test_uninstall_deep_removes_scaffolding", "tests.test_cli.UninstallTests::test_uninstall_dry_run_changes_nothing", "tests.test_cli.UninstallTests::test_uninstall_force_removes_edited_shim", "tests.test_cli.UninstallTests::test_uninstall_removes_config_entry", "tests.test_cli.UninstallTests::test_uninstall_removes_framework_keeps_user_content", "tests.test_cli.UninstallTests::test_uninstall_yes_removes_manifest_and_leaves_scaffolding"], "newly_failing_total": 10, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_cli.py"], "target": "agent_workflows/engine.py::plan_deep_cleanup", "verdict": "killed", "wall_s": 51.93}
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "d4fc96c5cb15137282755548b4badfe5f1a74a87", "mutant_failing": 1, "newly_failing": ["tests.test_cli.ListStatusTests::test_status_shows_environment_readout"], "newly_failing_total": 1, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_cli.py"], "target": "agent_workflows/cli.py::_run_status", "verdict": "killed", "wall_s": 46.09}
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "d4fc96c5cb15137282755548b4badfe5f1a74a87", "mutant_failing": 23, "newly_failing": ["tests.test_placement_switch_companion_execute.TestPlacementSwitchCompanionExecute::test_case_0_default_execute_pair_a_completes", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCompanionExecute::test_case_1_happy_path_pair_a", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCompanionExecute::test_case_1_happy_path_pair_b", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCompanionExecute::test_case_1_happy_path_pair_c", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCompanionExecute::test_case_1_happy_path_pair_d", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCompanionExecute::test_case_2_resume_all_fault_points_pair_a", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCompanionExecute::test_case_2_resume_all_fault_points_pair_c", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCompanionExecute::test_case_3_rollback_pre_sources_removed_pair_a", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCompanionExecute::test_case_3_rollback_pre_sources_removed_pair_d", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCompanionExecute::test_case_4_blocker_companion_dirty_refuses", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCompanionExecute::test_case_5_conflicting_companion_identity_refuses_preflight", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCoreBugFixes::test_detach_and_attach_rollback_preserves_preexisting_identity_and_attachment", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCoreBugFixes::test_in_place_attach_leftovers_detected_for_repository_and_home_sources", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCoreBugFixes::test_tracked_symlink_targeting_outside_repo_migrates_intact", "tests.test_placement_switch_execute.TestPlacementSwitchExecute::test_01_to_home_happy_path_from_private_target", "tests.test_placement_switch_execute.TestPlacementSwitchExecute::test_02_to_target_happy_path_from_local_only", "tests.test_placement_switch_execute.TestPlacementSwitchExecute::test_03_fault_points_resume_to_same_end_state", "tests.test_placement_switch_execute.TestPlacementSwitchExecute::test_04_pre_sources_removed_fault_points_rollback_byte_identical", "tests.test_placement_switch_execute.TestPlacementSwitchExecute::test_05_rollback_refused_after_sources_removed_and_resume_completes", "tests.test_placement_switch_execute.TestPlacementSwitchExecute::test_06_blocker_refusal_dirty_aw_tree"], "newly_failing_total": 23, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_placement_switch_execute.py", "tests/test_placement_switch_companion_execute.py"], "target": "agent_workflows/placement_switch.py::execute_placement_switch", "verdict": "killed", "wall_s": 73.32}
    ```
  - Result: pass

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
