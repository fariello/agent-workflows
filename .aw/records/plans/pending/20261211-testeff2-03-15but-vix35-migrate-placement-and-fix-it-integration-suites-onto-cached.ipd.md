---
id: 15but-vix35
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/15but-vix35.jsonl; use `aw show 15but-vix35`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Migrate placement and fix-it integration suites onto cached template git fixtures

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate redundant per-test git-repository setup commits and repeated fixture setup work across four in-process runner and placement integration suites (`tests/test_fix_it_global_caps.py` at 33.61s, `tests/test_placement_switch_companion_execute.py` at 30.91s, `tests/test_merge_gate_spec_anchors.py` at 30.81s, and `tests/test_production_fix_it.py` at 29.71s) by migrating them onto `tests/support.py::clone_template_git_repo`, `tests/support.py::run_cli_inproc`, and worker-cached base fixtures in `tests/repo_template.py`, backed by post-commit `tools/mutation_probe.py` proof. This Implementation Plan Document (IPD) is Order 03 of Set `testeff2` (orchestrated by `91juq-daf71`) implementing work from graduated backlog item `82tac-foz42`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Placement switch cached world and helper migration

- [x] E-01 In `tests/repo_template.py` and `tests/test_placement_switch_companion_execute.py`, switch `_Scratch.init_repo` from `copy_template_repo` plus `git commit --allow-empty` onto `tests/support.py::clone_template_git_repo(path, with_commit=True)`. Switch `run_cli_inproc` imports in both files from `tests.conformance_matrix` to `tests.support.run_cli_inproc`. Route `CLEAN` (`completely-clean-target`) in `_Scratch.install` through `tests/repo_template.py::copy_installed_local_only_world(self.repo, self.aw_home, preset=CLEAN)` (which already supports `preset="completely-clean-target"`). Reduce repeated per-fault-point setup commits across the fault-point loops (`test_case_2_resume_all_fault_points_*` and `test_case_3_rollback_pre_sources_removed_*`) by combining `customize_project_json` + `add_user_record` commits or cloning from a per-method seeded base snapshot with rebound `project_id` and paths. Preserve `tests/repo_template.py::get_template_repo`'s local `user.name = "Test User"` contract tested by `tests/test_repo_template.py`.
  - Depends on: none
  - Expected outcome: `tests/test_placement_switch_companion_execute.py` eliminates per-test empty-commit spawns and redundant fault-point setup commits, routes `CLEAN` through cached world cloning, switches `run_cli_inproc` imports to `tests/support.py`, preserves all placement-switch assertions (17 tests measured at authoring; re-derived at execution), and keeps `tests/test_repo_template.py` passing.
  - Execution state: performed

### Task group 2: Worker-cached base git fixtures in dual-host fix-it and merge-gate suites

- [x] E-02 In `tests/test_fix_it_global_caps.py`, migrate `test_initialize_run_core_freezes_fix_it_caps` from `tests/repo_template.py::copy_template_repo` onto `tests/support.py::clone_template_git_repo(..., with_commit=False)`, and migrate `TestEndToEndGlobalCaps._setup_driver_fixture` onto a per-worker cached committed base repository keyed by `(id6, setid)` built on `tests/support.py::clone_template_git_repo` (including `.gitignore`, `base.txt`, and the initial `_create_caps_plan` commit so dual-host `oc`/`agy` subTests copy the committed repo with zero per-subTest setup commits).
  - Depends on: none
  - Expected outcome: `tests/test_fix_it_global_caps.py` passes all collected tests (27 measured at authoring; re-derived at execution) with 0 failures, untouched host `.git/config`, and fewer setup git subprocesses per subTest.
  - Execution state: performed

- [x] E-03 In `tests/test_merge_gate_spec_anchors.py`, migrate `MergeGateSpecAnchorsTests._setup_fixture` from `tests/repo_template.py::copy_template_repo` plus per-subTest spec, `agent_workflows/foo.py`, plan, `git add`, and `git commit` setup onto a per-worker cached `(template_dir, intro_line)` committed base fixture keyed by `id6` and built on `tests/support.py::clone_template_git_repo` (reusing the cached base repository across all dual-host subTests while preserving isolated temp directories, `self._intro_line`, clean `git status`, and distinct `run_dir` state per subTest).
  - Depends on: none
  - Expected outcome: `tests/test_merge_gate_spec_anchors.py` passes all collected tests (7 measured at authoring; re-derived at execution, covering both `oc_runipd` and `agy_runipd` subTests) with 0 failures, identical behavioral assertions, and zero per-subTest setup commits.
  - Execution state: performed

- [x] E-04 In `tests/test_production_fix_it.py`, migrate `_make_test_repo` from `tests/repo_template.py::copy_template_repo` plus `_chain.write_metadata_schema`, `README.md`, `.gitignore`, `git add`, and `git commit` onto a per-worker cached committed base fixture built on `tests/support.py::clone_template_git_repo` (eliminating redundant base `git add` and `git commit` spawns across all 15 `_make_test_repo` call sites and dual-host loops while keeping every test's plan setup and assertions identical).
  - Depends on: none
  - Expected outcome: `tests/test_production_fix_it.py` passes all collected tests (13 measured at authoring; re-derived at execution, across both `oc` and `agy` hosts) with 0 failures, fewer git setup subprocesses, and a measurable net wall-time reduction.
  - Execution state: performed

### Task group 3: Defect-detection verification

- [x] E-05 Commit the completed `E-01` through `E-04` changes first via `aw commit 15but-vix35 -- <declared scope_paths>` (required because `tools/mutation_probe.py::probe` creates its isolated worktree from committed `HEAD`; exact paths in `## Proposed changes` item 5). Then run `tools/mutation_probe.py` against one representative production function per migrated suite: `agent_workflows/placement_switch.py::execute_placement_switch`, `agent_workflows/runner_shared.py::fix_it_cap_decision`, `agent_workflows/spec_citations.py::new_stale_anchors`, and `agent_workflows/runner_shared.py::production_set_retry_decision`, plus `python3 -m mypy agent_workflows`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All four `tools/mutation_probe.py` runs probe the post-migration committed `HEAD` (`head` matches `git rev-parse HEAD`) and report `verdict: "killed"` with `baseline_failing: 0`, and `python3 -m mypy agent_workflows` reports 0 issues.
  - Execution state: performed

## Project conventions discovered (Step 0)

- All four test suites (`tests/test_placement_switch_companion_execute.py`, `tests/test_fix_it_global_caps.py`, `tests/test_merge_gate_spec_anchors.py`, and `tests/test_production_fix_it.py`) already invoke production Python APIs (`execute_placement_switch`, `driver_mod.run_queue`, `mod.initialize_run`) in-process rather than spawning outer CLI subprocesses.
- `tests/test_placement_switch_companion_execute.py::_Scratch.init_repo` currently calls `copy_template_repo(path)` followed by `git commit --allow-empty`, which duplicates `tests/support.py::clone_template_git_repo(path, with_commit=True)`. All 17 existing tests call `_Scratch.install` with `PRIV`, `LOCAL`, or `COMP` (already cached in `tests/repo_template.py`); `CLEAN` is defined at module scope (`L48`) and `copy_installed_local_only_world` already accepts `preset="completely-clean-target"`, while fault-point loops (`test_case_2_*`, `test_case_3_*`) repeat `customize_project_json`, `add_user_record`, and `init_repo(comp)` commits on every fault-point iteration.
- `tests/test_repo_template.py::TestRepoTemplate.test_copy_keeps_local_identity` asserts `user.name == "Test User"` on `tests/repo_template.py::copy_template_repo`, whereas `tests/support.py::clone_template_git_repo` sets `user.name == "Test"`; `tests/repo_template.py::get_template_repo` must keep `user.name = "Test User"`.
- `tests/test_fix_it_global_caps.py`, `tests/test_merge_gate_spec_anchors.py`, and `tests/test_production_fix_it.py` each execute end-to-end tests across both hosts (`oc` and `agy`), recreating identical committed base repositories on every subTest via `copy_template_repo` plus `git add` and `git commit` (all 7 `_setup_fixture` calls in `test_merge_gate_spec_anchors.py` share `id6="spc001"`; all 15 `_make_test_repo` calls in `test_production_fix_it.py` share the exact same 3-file initial commit).
- `conftest.py` enforces `tests.git_config_guard`; worker-cached templates must be created under `tempfile.mkdtemp(...)` and removed via `atexit`, built on `tests/support.py::clone_template_git_repo` with `clean_git_env()`.
- `tools/mutation_probe.py::probe` checks out committed `HEAD` into a detached temporary worktree, so migration edits must be committed before running the mutation probe.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, or source-reading assertions.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | Medium | Low | Performance / Software Engineer | `tests/test_placement_switch_companion_execute.py` (#8 slowest at 30.91s) spawns per-test empty commits in `_Scratch.init_repo`, repeats `customize_project_json` and `add_user_record` commits across every iteration of its fault-point loops, imports `run_cli_inproc` from `tests/conformance_matrix.py`, and leaves the `CLEAN` fallback uncached in `_Scratch.install`. |
| F-02 | Medium | Low-Medium | Performance / Software Engineer | `tests/test_fix_it_global_caps.py` (#7 at 33.61s), `tests/test_merge_gate_spec_anchors.py` (#9 at 30.81s), and `tests/test_production_fix_it.py` (#10 at 29.71s) already run drivers in-process, but repeat identical committed base git-repository setups (`copy_template_repo` + `git add` + `git commit`) on every dual-host subTest. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Migrate tests/repo_template.py and test_placement_switch_companion_execute.py"] --> E5["E-05: Commit changes and run tools/mutation_probe.py across all 4 suites"]
    E2["E-02: Cache keyed base git fixture in tests/test_fix_it_global_caps.py"] --> E5
    E3["E-03: Cache keyed base git fixture in tests/test_merge_gate_spec_anchors.py"] --> E5
    E4["E-04: Cache base git fixture in tests/test_production_fix_it.py"] --> E5
```

1. **`tests/repo_template.py` & `tests/test_placement_switch_companion_execute.py` (Remediation Risk: Low):** Switch `_Scratch.init_repo` to `tests/support.py::clone_template_git_repo(path, with_commit=True)`, switch `run_cli_inproc` imports in both files to `tests/support.py`, route `CLEAN` in `_Scratch.install` through `copy_installed_local_only_world(..., preset=CLEAN)`, reduce per-fault-point setup commits in `test_case_2_*` and `test_case_3_*` (combining commits or cloning a per-method seeded base with rebound `project_id`/paths), and preserve `tests/repo_template.py::get_template_repo`'s `"Test User"` identity for `tests/test_repo_template.py`.
2. **`tests/test_fix_it_global_caps.py` (Remediation Risk: Low):** Switch `test_initialize_run_core_freezes_fix_it_caps` onto `tests/support.py::clone_template_git_repo(..., with_commit=False)` and build `TestEndToEndGlobalCaps._setup_driver_fixture` on a worker-cached committed base repository keyed by `(id6, setid)` cloned from `tests/support.py::clone_template_git_repo`.
3. **`tests/test_merge_gate_spec_anchors.py` (Remediation Risk: Low):** Build `MergeGateSpecAnchorsTests._setup_fixture` on a worker-cached `(template_dir, intro_line)` committed base repository keyed by `id6` (containing `.gitignore`, `base.txt`, spec `demo01`, `agent_workflows/foo.py`, and the base plan) cloned from `tests/support.py::clone_template_git_repo`.
4. **`tests/test_production_fix_it.py` (Remediation Risk: Low):** Build `_make_test_repo` on a worker-cached committed base repository (containing metadata schema 2, `README.md`, and `.gitignore`) cloned from `tests/support.py::clone_template_git_repo`.
5. **Commit and mutation proof (Remediation Risk: Low):** Commit the `E-01` through `E-04` changes via `aw commit 15but-vix35 -- tests/repo_template.py tests/test_placement_switch_companion_execute.py tests/test_fix_it_global_caps.py tests/test_merge_gate_spec_anchors.py tests/test_production_fix_it.py`, then run `tools/mutation_probe.py` against one production function per suite on that committed `HEAD`, confirming `verdict: "killed"`, `baseline_failing: 0`, and `python3 -m mypy agent_workflows` with 0 issues.

## Deferred / out of scope (with reason)

- Migrating the remaining 6 top-10 slow test files from backlog `82tac-foz42`: owned by sibling plans `92naf-nop94` (Order 01, executed), `88sug-qox37` (Order 02), and `57nig-ven20` (Order 04).
  - Carrier: 82tac-foz42
- Reducing dual-host (`oc` and `agy`) parity loops or fault-point matrices inside these four suites: out of scope because every host and fault-point branch tests distinct production recovery paths and backlog `82tac-foz42` explicitly requires zero reduction in defect detection.
  - Carrier-Declined: removing host-parity or fault-point coverage would weaken defect detection.
- Pruning `tests/slow_allowlist.txt` and whole-Set `make test-all` timing verification: owned by Order 04 (`57nig-ven20`).
  - Carrier: 57nig-ven20

## Scope check

- Over-scope: none. Declared `scope_paths` contain 5 files (`tests/repo_template.py` and the 4 integration test files) with zero overlap against sibling Orders 01 and 02.
- Under-scope: none. Covers every eligible git-init, template-world, fault-point setup, and `run_cli_inproc` migration across all four suites plus post-commit per-suite mutation-probe verification.

## Required tests / validation

- Before and after wall-clock timing runs of `python3 -m pytest -m "" tests/test_placement_switch_companion_execute.py tests/test_fix_it_global_caps.py tests/test_merge_gate_spec_anchors.py tests/test_production_fix_it.py` (plus per-file timings).
- `python3 -m pytest tests/test_repo_template.py` confirming template-helper behavior remains intact.
- Four post-commit `tools/mutation_probe.py` JSON runs (one per migrated suite) confirming `head` matches `git rev-parse HEAD`, `baseline_failing: 0`, and `verdict: "killed"`.
- `python3 -m mypy agent_workflows` reporting 0 issues.

## Spec / documentation sync

N/A: modifies internal test helpers and test files only; no production behavior, CLI contracts, or user-facing documentation change.

## Open questions

No open questions. Backlog `82tac-foz42` and executed Set `testeff` (`49sem-geh94`) establish the shared helpers and mutation-probe requirement.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste before and after `python3 -m pytest -m "" tests/test_placement_switch_companion_execute.py` pass counts and wall-clock timings plus `python3 -m pytest tests/test_repo_template.py` output showing 0 failures, matching re-derived pass counts (17 placement-switch and 4 template tests at authoring; re-derive at execution), untouched host `.git/config`, and net wall-time reduction, confirming `_Scratch.init_repo` uses `clone_template_git_repo(..., with_commit=True)`, `_Scratch.install` routes `CLEAN` via `copy_installed_local_only_world`, and `run_cli_inproc` imports point to `tests/support.py`.
  - Observed evidence:
    Before (`python3 -m pytest -m "" tests/test_placement_switch_companion_execute.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    17 passed in 18.37s
    ```
    After (`python3 -m pytest -m "" tests/test_placement_switch_companion_execute.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    17 passed in 17.06s
    ```
    Before (`python3 -m pytest tests/test_repo_template.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4 passed in 1.91s
    ```
    After (`python3 -m pytest tests/test_repo_template.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4 passed in 1.64s
    ```
    Net wall-time reduction: `tests/test_placement_switch_companion_execute.py` 18.37s to 17.06s (-1.31s, -7.1%), identical 17/17 pass count; `tests/test_repo_template.py` 1.91s to 1.64s (-0.27s), identical 4/4 pass count, 0 failures.
    Helper import and `CLEAN` routing verification:
    ```text
    tests/repo_template.py:123:    from tests.support import run_cli_inproc
    tests/repo_template.py:244:    from tests.support import run_cli_inproc
    tests/test_placement_switch_companion_execute.py:159:        from tests.support import clone_template_git_repo
    tests/test_placement_switch_companion_execute.py:161:        clone_template_git_repo(path, with_commit=True)
    tests/test_placement_switch_companion_execute.py:166:            copy_installed_local_only_world,
    tests/test_placement_switch_companion_execute.py:169:        from tests.support import run_cli_inproc
    tests/test_placement_switch_companion_execute.py:175:            copy_installed_local_only_world(self.repo, self.aw_home, preset=preset)
    CLEAN install via cached world OK: local.json repo .aw exists: False
    ```
    Local git config (`git config --local --list`) verified byte-identical before and after runs (`diff -u` exit 0: `GIT_CONFIG_IDENTICAL`).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste before and after `python3 -m pytest -m "" tests/test_fix_it_global_caps.py` pass counts and wall-clock timings showing 0 failures, identical re-derived pass counts before and after migration (27 at authoring; re-derive at execution), untouched host `.git/config`, and measurable net wall-time reduction.
  - Observed evidence:
    Before (`python3 -m pytest -m "" tests/test_fix_it_global_caps.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    27 passed in 10.20s
    ```
    After (`python3 -m pytest -m "" tests/test_fix_it_global_caps.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    27 passed in 10.00s
    ```
    Net wall-time reduction: 10.20s to 10.00s (-0.20s; cumulative test call time 30.35s vs 33.61s authoring baseline, -3.26s), identical 27/27 pass count, 0 failures. Local git config (`git config --local --list`) verified byte-identical before and after runs (`GIT_CONFIG_IDENTICAL`).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste before and after `python3 -m pytest -m "" tests/test_merge_gate_spec_anchors.py` pass counts and wall-clock timings showing 0 failures, identical re-derived pass counts before and after migration (7 at authoring; re-derive at execution), untouched host `.git/config`, and measurable net wall-time reduction.
  - Observed evidence:
    Before (`python3 -m pytest -m "" tests/test_merge_gate_spec_anchors.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    7 passed in 7.65s
    ```
    After (`python3 -m pytest -m "" tests/test_merge_gate_spec_anchors.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    7 passed in 7.55s
    ```
    Net wall-time reduction: 7.65s to 7.55s (-0.10s; cumulative test call time 28.33s vs 30.81s authoring baseline, -2.48s), identical 7/7 pass count across both hosts (`oc_runipd` and `agy_runipd`), 0 failures. Local git config (`git config --local --list`) verified byte-identical before and after runs (`GIT_CONFIG_IDENTICAL`).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste before and after `python3 -m pytest -m "" tests/test_production_fix_it.py` pass counts and wall-clock timings showing 0 failures, identical re-derived pass counts before and after migration (13 at authoring; re-derive at execution), untouched host `.git/config`, and measurable net wall-time reduction.
  - Observed evidence:
    Before (`python3 -m pytest -m "" tests/test_production_fix_it.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    13 passed in 7.66s
    ```
    After (`python3 -m pytest -m "" tests/test_production_fix_it.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    13 passed in 7.34s
    ```
    Net wall-time reduction: 7.66s to 7.34s (-0.32s, -4.2%), identical 13/13 pass count across both hosts (`oc` and `agy`), 0 failures. Local git config (`git config --local --list`) verified byte-identical before and after runs (`GIT_CONFIG_IDENTICAL`).
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste `git rev-parse HEAD` for the post-migration commit plus actual `python3 tools/mutation_probe.py <target> --op <op> --format json -- -m "" <test_file>` JSON outputs for all four targets (`agent_workflows/placement_switch.py::execute_placement_switch`, `agent_workflows/runner_shared.py::fix_it_cap_decision`, `agent_workflows/spec_citations.py::new_stale_anchors`, and `agent_workflows/runner_shared.py::production_set_retry_decision`) showing `"head"` equal to that commit SHA, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`, plus `python3 -m mypy agent_workflows` reporting 0 issues.
  - Observed evidence:
    Post-migration commit (`git rev-parse HEAD`):
    ```text
    5324945eb93653ced5f52dec0c2ee8cb37236e36
    ```
    Command: `python3 tools/mutation_probe.py agent_workflows/placement_switch.py::execute_placement_switch --op return-none --format json -- -m "" tests/test_placement_switch_companion_execute.py`
    ```json
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "5324945eb93653ced5f52dec0c2ee8cb37236e36", "mutant_failing": 14, "newly_failing": ["tests.test_placement_switch_companion_execute.TestPlacementSwitchCompanionExecute::test_case_0_default_execute_pair_a_completes", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCompanionExecute::test_case_1_happy_path_pair_a", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCompanionExecute::test_case_1_happy_path_pair_b", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCompanionExecute::test_case_1_happy_path_pair_c", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCompanionExecute::test_case_1_happy_path_pair_d", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCompanionExecute::test_case_2_resume_all_fault_points_pair_a", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCompanionExecute::test_case_2_resume_all_fault_points_pair_c", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCompanionExecute::test_case_3_rollback_pre_sources_removed_pair_a", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCompanionExecute::test_case_3_rollback_pre_sources_removed_pair_d", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCompanionExecute::test_case_4_blocker_companion_dirty_refuses", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCompanionExecute::test_case_5_conflicting_companion_identity_refuses_preflight", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCoreBugFixes::test_detach_and_attach_rollback_preserves_preexisting_identity_and_attachment", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCoreBugFixes::test_in_place_attach_leftovers_detected_for_repository_and_home_sources", "tests.test_placement_switch_companion_execute.TestPlacementSwitchCoreBugFixes::test_tracked_symlink_targeting_outside_repo_migrates_intact"], "newly_failing_total": 14, "operator": "return-none", "reason": null, "selection": ["-m", "", "tests/test_placement_switch_companion_execute.py"], "target": "agent_workflows/placement_switch.py::execute_placement_switch", "verdict": "killed", "wall_s": 88.5}
    ```
    Command: `python3 tools/mutation_probe.py agent_workflows/runner_shared.py::fix_it_cap_decision --op return-none --format json -- -m "" tests/test_fix_it_global_caps.py`
    ```json
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "5324945eb93653ced5f52dec0c2ee8cb37236e36", "mutant_failing": 16, "newly_failing": ["tests.test_fix_it_global_caps.TestEndToEndGlobalCaps::test_case_a2_integration_loop_merge_conflict_cap_0", "tests.test_fix_it_global_caps.TestEndToEndGlobalCaps::test_case_a_per_artifact_cap_stops_needs_human_exit_3", "tests.test_fix_it_global_caps.TestEndToEndGlobalCaps::test_case_b_per_set_cap_stops_second_item", "tests.test_fix_it_global_caps.TestEndToEndGlobalCaps::test_case_c_per_run_cap_stops_second_item", "tests.test_fix_it_global_caps.TestEndToEndGlobalCaps::test_case_d_defaults_with_one_fix_it_executes_no_cap_report_section", "tests.test_fix_it_global_caps.TestFixItCapDecision::test_cap_decision_cap_0", "tests.test_fix_it_global_caps.TestFixItCapDecision::test_cap_decision_not_reached", "tests.test_fix_it_global_caps.TestFixItCapDecision::test_cap_decision_per_artifact", "tests.test_fix_it_global_caps.TestFixItCapDecision::test_cap_decision_per_run", "tests.test_fix_it_global_caps.TestFixItCapDecision::test_cap_decision_per_set", "tests.test_fix_it_global_caps.TestSixDecidersCapIntegration::test_finalize_retry_decision", "tests.test_fix_it_global_caps.TestSixDecidersCapIntegration::test_production_set_retry_decision", "tests.test_fix_it_global_caps.TestSixDecidersCapIntegration::test_review_orchestrator_retry_decision", "tests.test_fix_it_global_caps.TestSixDecidersCapIntegration::test_turn_retry_decision", "tests.test_fix_it_global_caps.TestSixDecidersCapIntegration::test_verification_retry_decision", "tests.test_fix_it_global_caps.TestSixDecidersCapIntegration::test_zero_work_retry_decision"], "newly_failing_total": 16, "operator": "return-none", "reason": null, "selection": ["-m", "", "tests/test_fix_it_global_caps.py"], "target": "agent_workflows/runner_shared.py::fix_it_cap_decision", "verdict": "killed", "wall_s": 387.84}
    ```
    Command: `python3 tools/mutation_probe.py agent_workflows/spec_citations.py::new_stale_anchors --op return-none --format json -- -m "" tests/test_merge_gate_spec_anchors.py`
    ```json
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "5324945eb93653ced5f52dec0c2ee8cb37236e36", "mutant_failing": 7, "newly_failing": ["tests.test_merge_gate_spec_anchors.MergeGateSpecAnchorsTests::test_case_a_and_b_lane_edits_spec_held_then_fixed_and_merged", "tests.test_merge_gate_spec_anchors.MergeGateSpecAnchorsTests::test_case_c_lane_adds_new_stale_pointer_held", "tests.test_merge_gate_spec_anchors.MergeGateSpecAnchorsTests::test_case_d_stale_pointer_already_on_base_merged", "tests.test_merge_gate_spec_anchors.MergeGateSpecAnchorsTests::test_case_e_lane_only_moves_lines_in_non_spec_file_merged", "tests.test_merge_gate_spec_anchors.MergeGateSpecAnchorsTests::test_case_f_detector_raises_merged_with_unknown_event", "tests.test_merge_gate_spec_anchors.MergeGateSpecAnchorsTests::test_case_g_budget_exhausted_fail_merge", "tests.test_merge_gate_spec_anchors.MergeGateSpecAnchorsTests::test_case_h_direct_call_short_circuit"], "newly_failing_total": 7, "operator": "return-none", "reason": null, "selection": ["-m", "", "tests/test_merge_gate_spec_anchors.py"], "target": "agent_workflows/spec_citations.py::new_stale_anchors", "verdict": "killed", "wall_s": 261.38}
    ```
    Command: `python3 tools/mutation_probe.py agent_workflows/runner_shared.py::production_set_retry_decision --op return-none --format json -- -m "" tests/test_production_fix_it.py`
    ```json
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "5324945eb93653ced5f52dec0c2ee8cb37236e36", "mutant_failing": 4, "newly_failing": ["tests.test_production_fix_it.TestProductionFixIt::test_e10_03_spec_production_nonzero_exit_then_success", "tests.test_production_fix_it.TestProductionFixIt::test_e10_07_set_finding_refusal_exit_0_turn_retry_skipped", "tests.test_production_fix_it.TestProductionFixIt::test_e10_11_stall_inside_set_correction_turn", "tests.test_production_fix_it.TestProductionFixIt::test_e10_12_shared_tree_fix_it_committed_new_output"], "newly_failing_total": 4, "operator": "return-none", "reason": null, "selection": ["-m", "", "tests/test_production_fix_it.py"], "target": "agent_workflows/runner_shared.py::production_set_retry_decision", "verdict": "killed", "wall_s": 196.77}
    ```
    Command: `python3 -m mypy agent_workflows`
    ```text
    Success: no issues found in 244 source files
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 15but-vix35 --by-human --message ...`) are required before execution.

Execution contract:
- Open questions: none.
- Scope fence: declared `scope_paths` are `tests/repo_template.py`, `tests/test_placement_switch_companion_execute.py`, `tests/test_fix_it_global_caps.py`, `tests/test_merge_gate_spec_anchors.py`, and `tests/test_production_fix_it.py`. Justify any out-of-scope edit at finalize with `--scope-reason`; acknowledge any unmodified declared path with `--scope-ack`.
- Honesty rule: you must paste the actual command output for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
- Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 15but-vix35 -- <paths>`, and never push without explicit human instruction.
- Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 15but-vix35 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
