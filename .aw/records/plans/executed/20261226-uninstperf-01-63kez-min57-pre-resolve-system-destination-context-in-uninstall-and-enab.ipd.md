---
id: 63kez-min57
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/63kez-min57.jsonl; use `aw show 63kez-min57`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Pre-resolve system destination context in uninstall and enable existing-file fast path

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate redundant per-file destination resolution in `agent_workflows/engine.py::plan_uninstall`, `agent_workflows/engine.py::uninstall_repo`, and `agent_workflows/engine.py::_system_member_destination` so `aw uninstall` and re-installs over existing files do not repeat `project_system_dir`, `_clean_delta_home_trees`, `_canonical_path`, and `_is_safe_subpath` work on every manifest entry while preserving exact symlink-containment safety. This Implementation Plan Document (IPD) is Order 01 of singleton plan Set `uninstperf`, graduating bug backlog item `42gaw-xak57` (release gate `next`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Safe existing-file fast path and shared pre-resolution helper in `agent_workflows/engine.py`

- [x] E-01 Add a shared destination pre-resolution helper and update `agent_workflows/engine.py::_system_member_destination`, `agent_workflows/engine.py::write_file`, and `agent_workflows/engine.py::install_all` so the fast path safely handles both existing regular files and non-existent files:
  1. Add a private helper (for example, `_resolve_system_destination_context`) in `agent_workflows/engine.py` accepting `repo_root`, optional `home_trees`, optional `side`, and `home_trees_resolved: bool = False` (or an `_UNSET` sentinel for `home_trees`) that resolves `sys_dir`, `canon_root`, `sys_dir_in_tree`, and `sys_dir_disjoint_from_root` once per operation, preserving exact precedence:
     - When `side == "target"`, set `sys_dir = repo_root / AW_SYSTEM_DIR` without calling `agent_workflows/engine.py::_clean_delta_home_trees` or `agent_workflows/project_context.py::project_system_dir`.
     - Otherwise, when `home_trees` is provided and contains `"system"`, set `sys_dir = home_trees["system"]`.
     - Otherwise, when `home_trees is None` and `not home_trees_resolved`, call `_clean_delta_home_trees(repo_root)` once; if that returns a mapping with `"system"`, use it, else call `project_system_dir(repo_root)` once.
     - Otherwise (when `home_trees` was already resolved to `None` or passed as a mapping without `"system"`), call `project_system_dir(repo_root)` once without re-calling `_clean_delta_home_trees(repo_root)`.
     - Compute `canon_root = _canonical_path(repo_root)`, `canon_sys_dir = _canonical_path(sys_dir)`, `sys_dir_in_tree = _is_safe_subpath(canon_sys_dir, canon_root)`, and `sys_dir_disjoint_from_root = (not sys_dir_in_tree) and (not _is_safe_subpath(canon_root, canon_sys_dir))`.
  2. Update `agent_workflows/engine.py::_system_member_destination` to keep all existing optional keyword parameters (`home_trees`, `side`, `sys_dir_override`, `canon_root_override`, `sys_dir_in_tree_override`) backward-compatible and add optional keyword-only parameters for `sys_dir_disjoint_override: Optional[bool] = None` and `verified_dirs: Optional[set[Path]] = None`.
  3. Replace the `not dest.exists()` fast-path check in `_system_member_destination` with fail-closed `os.lstat` ancestor and leaf non-symlink verification that applies to both existing and non-existent destinations:
     - Require `canon_root_override is not None`, non-empty `relative_posix`, no backslashes (`"\\"`), non-absolute path, and no empty, `"."`, or `".."` path segments.
     - For `relative_posix == AW_SYSTEM_DIR`, return `(dest, sys_dir_in_tree_override)` only when `sys_dir_in_tree_override is not None` and `sys_dir == sys_dir_override`.
     - For a path under `AW_SYSTEM_DIR/`, select `base = sys_dir`, `sub_parts = tail.split("/")`, and require `sys_dir == sys_dir_override` and `sys_dir_in_tree_override is not None`; allow the fast path when `sys_dir_in_tree_override` is `True` or when `sys_dir_in_tree_override` is `False` and `sys_dir_disjoint_override` is `True` (so a pathological `sys_dir` that is an ancestor of `repo_root` takes the exact fallback).
     - For a non-system path, select `base = repo_root`, `sub_parts = relative_posix.split("/")`, and `base_in_tree = True`.
     - Walk each intermediate directory top-down from `base` through `sub_parts[:-1]` (ending at `dest.parent`): skip any `cur` already present in `verified_dirs`, otherwise inspect `cur` with `os.lstat(cur)` (not `os.path.islink`, which swallows `OSError` and fails open):
       - on `FileNotFoundError` or `NotADirectoryError`, no deeper component or `dest` can exist or be a symlink, so return `(dest, base_in_tree)` immediately without adding `cur` to `verified_dirs`;
       - if `stat.S_ISLNK(st.st_mode)` is `True` or any other `OSError` (such as `PermissionError` or `ELOOP`) occurs, fall back immediately to `_is_safe_subpath(_canonical_path(dest), canon_root)` without caching `cur`;
       - otherwise, if `stat.S_ISDIR(st.st_mode)` and `verified_dirs is not None`, add `cur` to `verified_dirs`.
     - Inspect the leaf `dest` with `os.lstat(dest)`: on `FileNotFoundError` or `NotADirectoryError`, return `(dest, base_in_tree)`; if `stat.S_ISLNK(st.st_mode)` is `True` or any other `OSError` occurs, fall back to `_is_safe_subpath(_canonical_path(dest), canon_root)`; otherwise return `(dest, base_in_tree)`.
  4. Update `agent_workflows/engine.py::write_file` (optional keyword-only `sys_dir_disjoint_override` and `verified_dirs`) and `agent_workflows/engine.py::install_all` to build one destination context and one `verified_dirs: set[Path]` per `install_all` call and forward them on every `write_file` call.
  - Depends on: none
  - Expected outcome: Re-installs over existing files and fresh installs both execute the fail-closed `os.lstat` fast path in `_system_member_destination` without repeating `_canonical_path` and `_is_safe_subpath` per file, while every symlinked leaf, symlinked intermediate directory, unexpected `OSError`, traversal segment, or ancestor-root edge case falls back to `_is_safe_subpath(_canonical_path(dest), canon_root)`.
  - Execution state: performed

### Task group 2: Pre-resolve and forward destination context in `plan_uninstall` and `uninstall_repo`

- [x] E-02 Update `agent_workflows/engine.py::plan_uninstall` and `agent_workflows/engine.py::uninstall_repo` to pre-resolve the destination context once and forward it on every `_system_member_destination` call:
  1. Keep the public signatures of `plan_uninstall` and `uninstall_repo` backward-compatible; accept optional private keyword-only override parameters on `plan_uninstall` so `uninstall_repo` can pass its already-resolved destination context and `verified_dirs` cache without recomputing `project_system_dir`, `_clean_delta_home_trees`, or `_canonical_path(repo_root)` a second time.
  2. When `plan_uninstall` is called directly (for example from `agent_workflows/cli.py::_uninstall_dry_run_report` or tests), after confirming `manifest_path.is_file()` and resolving `home_trees` (respecting `side == "target"`, which keeps `home_trees = None` and `sys_dir = repo_root / AW_SYSTEM_DIR`), call the shared pre-resolution helper once with `home_trees_resolved=True`, create one `verified_dirs: set[Path]`, and forward all override arguments to `_system_member_destination` inside the manifest loop.
  3. In `uninstall_repo`, after resolving `home_trees` (keeping `home_trees = None` when `side == "target"`) and completing clean-delta worktree preflight and teardown (right before calling `plan_uninstall`), call the shared pre-resolution helper once with `home_trees_resolved=True`, create one `verified_dirs: set[Path]`, forward the resolved context and `verified_dirs` to `plan_uninstall`, and reuse the same override arguments and `verified_dirs` across both `_system_member_destination` loops (`plan.remove` and `plan.drifted`).
  4. Verify that clean-delta home-tree uninstalls (`home_trees` with out-of-tree `"system"`), `side == "target"` retirements (`agent_workflows/placement_switch.py::retire_footprint`), `preserve` filtering, and drift-decision handling keep identical observable outcomes.
  - Depends on: E-01
  - Expected outcome: A single `uninstall_repo` call resolves `project_system_dir`, `_clean_delta_home_trees`, and `_canonical_path(repo_root)` at most once instead of ~700 times across `plan_uninstall` and `uninstall_repo`, and direct `plan_uninstall` calls resolve them once instead of ~350 times.
  - Execution state: performed

### Task group 3: Behavioral regression, symlink-safety, and performance tests in `tests/test_installer.py`

- [x] E-03 Add behavioral tests in `tests/test_installer.py` covering `_system_member_destination` fast-path correctness, symlink containment edge cases, and uninstall/re-install behavior:
  1. Add a focused test class in `tests/test_installer.py` exercising `agent_workflows/engine.py::_system_member_destination` with pre-resolved overrides and a shared `verified_dirs` set across:
     - an existing regular file inside `repo_root` (in-tree `True`) and under an in-tree `.aw/system/` directory (in-tree `True`), confirming `verified_dirs` records verified existing parent directories without poisoning non-existent directories;
     - a non-existent file inside `repo_root` (both under an existing parent and under a missing nested parent directory, both in-tree `True`);
     - a symlinked leaf file pointing outside `repo_root` (must return `is_in_tree == False`);
     - a symlinked intermediate directory pointing outside `repo_root` for both an existing child file and a non-existent child path (both must return `is_in_tree == False`, closing the latent gap in the prior `not dest.exists()` fast path);
     - a relative path with a `".."` traversal segment escaping `repo_root` (must return `is_in_tree == False`);
     - `side="target"` overriding `home_trees` and `sys_dir_override` so destination resolves under `repo_root / ".aw/system"`;
     - an out-of-tree `sys_dir` (clean-delta home placement) returning `is_in_tree == False`, plus the edge case where `sys_dir` is an ancestor directory of `repo_root` and a subpath re-enters `repo_root` (must fall back and return `is_in_tree == True`).
  2. Add a behavioral test confirming that `plan_uninstall` and `uninstall_repo` agree with `_system_member_destination` across three cases:
     - a symlinked leaf inside `repo_root` pointing to a file outside `repo_root` (classified out-of-tree; a drifted external target is preserved and an unmodified matching entry unlinks only the symlink while leaving the external target file intact);
     - `side="target"` retirements (removing only in-tree targets while ignoring home trees);
     - clean-delta `home_trees` installs (removing unmodified out-of-tree system files while preserving drifted or `preserve`-listed files).
  3. Keep all existing tests in `tests/test_installer.py` intact (zero removed tests, rows, or assertions) and follow the behavioral-testing contract (no `inspect`, `ast`, regex, or line-count code-pinning checks).
  - Depends on: E-01, E-02
  - Expected outcome: All new and existing tests in `tests/test_installer.py` pass with 0 failures and directly exercise every fast-path and fallback branch of `_system_member_destination`, `plan_uninstall`, and `uninstall_repo`.
  - Execution state: performed

### Task group 4: Type checks, validation suites, timing verification, and path-scoped commit

- [x] E-04 Verify type safety, behavioral test suites, and before-and-after uninstall and re-install timings and resolution call counts, then commit the two declared paths:
  1. In an isolated temporary repository (with isolated `AW_HOME` and `XDG_CONFIG_HOME`), measure warm end-to-end `aw uninstall <repo> --yes`, in-process `plan_uninstall` and `uninstall_repo`, and re-install (`install_into_repo` over an existing install) timings, confirming material latency reduction relative to the Step-0 baselines (`plan_uninstall` ~251ms, `uninstall_repo` ~417ms-435ms, end-to-end `aw uninstall --yes` ~596ms-635ms, re-install ~426ms). In the same isolated temporary repository, run `cProfile` over in-process `plan_uninstall`, `uninstall_repo`, and re-install (`install_into_repo`) and confirm that `project_system_dir` and `_clean_delta_home_trees` each run at most once per operation and that `_canonical_path` and `_is_safe_subpath` are not invoked per manifest entry on non-symlink paths.
  2. Run `python3 -m mypy agent_workflows`, targeted installer/uninstall/placement suites (`tests/test_installer.py`, `tests/test_uninstall_layout_artifacts.py`, `tests/test_placement_switch_retire.py`, `tests/test_instrdiscovery_install_upgrade.py`, `tests/test_cli.py`), and bare `python3 -m pytest` (core merge gate).
  3. Commit only the two declared paths with `aw commit 63kez-min57 -- agent_workflows/engine.py tests/test_installer.py`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, all targeted test suites and bare `python3 -m pytest` pass with 0 failures, measured uninstall and re-install timings drop substantially with redundant per-entry resolution calls eliminated, and the path-scoped commit succeeds cleanly.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Baseline profiling on an isolated temporary repository (357 manifest file/shim entries across 171 unique parent directories) confirms backlog `42gaw-xak57`:
  - Unprofiled `agent_workflows/engine.py::plan_uninstall` takes ~251ms; unprofiled `agent_workflows/engine.py::uninstall_repo` takes ~435ms (~417ms in backlog measurement; end-to-end warm `aw uninstall <repo> --yes` takes ~596ms-635ms).
  - Under `cProfile`, 714 calls to `agent_workflows/engine.py::_system_member_destination` account for 869ms of 986ms (~88% of `uninstall_repo` central processing unit (CPU) time): 716 calls to `agent_workflows/project_context.py::project_system_dir`, 352 calls to `agent_workflows/engine.py::_clean_delta_home_trees` (because `home_trees` is `None` for standard in-tree installs, causing `_system_member_destination` to re-run `_clean_delta_home_trees` on every `.aw/system/` entry), and 6,433 calls to `agent_workflows/project_context.py::_canonical_path` (from `project_system_dir`, `_system_member_destination`, and `agent_workflows/project_context.py::_is_safe_subpath`, which re-canonicalizes both arguments).
  - On re-install (`agent_workflows/engine.py::install_into_repo` over an already-installed repo, ~426ms), `agent_workflows/engine.py::install_all` already passes `sys_dir_override`, `canon_root_override`, and `sys_dir_in_tree_override` to `agent_workflows/engine.py::write_file`, but `_system_member_destination`'s fast path checks `not dest.exists()`, missing all 357 existing files and spending 126ms of 220ms `install_all` CPU time inside `_system_member_destination` (1,483 `_canonical_path` calls).
- Precedence contract: when `side == "target"` (used by `agent_workflows/placement_switch.py::retire_footprint`), `plan_uninstall`, `uninstall_repo`, and `_system_member_destination` force `home_trees = None` and `sys_dir = repo_root / AW_SYSTEM_DIR` without consulting `_clean_delta_home_trees` or `project_system_dir`.
- Behavioral testing rule (`GEMINI.md` Rule 6 and `AGENTS.md`): tests must assert observable outputs, return values, filesystem effects, and exit codes, with no `inspect`, `ast`, regex, or line-count code-pinning checks.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `agent_workflows/engine.py::plan_uninstall` and `agent_workflows/engine.py::uninstall_repo` invoke `agent_workflows/engine.py::_system_member_destination` ~700 times per uninstall without pre-resolving and forwarding `sys_dir_override`, `canon_root_override`, and `sys_dir_in_tree_override`, spending ~70%-88% of `uninstall_repo` CPU time repeating `project_system_dir`, `_clean_delta_home_trees`, `_canonical_path`, and `_is_safe_subpath` (~290ms of a ~600ms warm `aw uninstall <repo> --yes`). |
| F-02 | Medium | Low | Performance / Security | `agent_workflows/engine.py::_system_member_destination`'s fast path requires `not dest.exists()`, causing every existing file during re-installs (`install_all`) and uninstalls to miss the fast path and re-run `_canonical_path` and `_is_safe_subpath`, while also failing to check intermediate parent directories for symlinks on non-existent destinations. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    Start["Caller invokes _system_member_destination"] --> Resolve["Resolve sys_dir, dest, and is_sys_rel"]
    Resolve --> Gate{"Overrides valid, clean relative path, and base eligible?"}
    Gate -- "No" --> Fallback["Exact fallback: _is_safe_subpath(_canonical_path(dest), canon_root)"]
    Gate -- "Yes" --> ExactSys{"relative_posix == AW_SYSTEM_DIR?"}
    ExactSys -- "Yes" --> FastSys["Return (dest, sys_dir_in_tree_override)"]
    ExactSys -- "No" --> Walk["Walk intermediate dirs top-down from base to dest.parent"]
    Walk --> DirCheck{"In verified_dirs or os.lstat(cur) status?"}
    DirCheck -- "Symlink or other OSError" --> Fallback
    DirCheck -- "Missing or NotADirectoryError" --> FastReturn["Return (dest, base_in_tree)"]
    DirCheck -- "Verified dir (cache S_ISDIR)" --> Leaf{"os.lstat(dest) status?"}
    Leaf -- "Symlink or other OSError" --> Fallback
    Leaf -- "Regular, missing, or non-symlink" --> FastReturn
    Fallback --> ExactReturn["Return (dest, is_in_tree)"]
```

1. **`agent_workflows/engine.py` (`E-01`, Remediation Risk: Low):** Add the shared destination pre-resolution helper (with `home_trees_resolved` distinction), update `_system_member_destination` to verify intermediate directories (memoizing verified existing directories in optional `verified_dirs`) and the leaf via fail-closed `os.lstat` for both existing and non-existent paths with exact `_is_safe_subpath` fallback on any symlink, unexpected `OSError`, or boundary edge case, and thread the shared context and `verified_dirs` through `write_file` and `install_all`.
2. **`agent_workflows/engine.py` (`E-02`, Remediation Risk: Low):** Pre-resolve the destination context once in `plan_uninstall` and `uninstall_repo` (sharing the resolved context and `verified_dirs` from `uninstall_repo` into `plan_uninstall`), forwarding all overrides to `_system_member_destination` while preserving `side == "target"` and `home_trees` precedence.
3. **`tests/test_installer.py` (`E-03`, Remediation Risk: Low):** Add behavioral tests covering existing files, non-existent files, symlinked leaves, symlinked intermediate directories (existing and non-existent targets), `".."` traversal, `side="target"` precedence, out-of-tree `home_trees` (disjoint and ancestor-dir edge cases), and `plan_uninstall`/`uninstall_repo` consistency.
4. **Validation and commit (`E-04`, Remediation Risk: Low):** Run timing verification, `mypy`, targeted installer/uninstall/placement/CLI test suites, and bare `python3 -m pytest`, then commit `agent_workflows/engine.py` and `tests/test_installer.py` via `aw commit`.

## Deferred / out of scope (with reason)

- Pre-resolving destination context in low-volume or infrequent callers of `agent_workflows/engine.py::_system_member_destination` (`prune_stale`, `_diff_member_destination`, `run_rollback`, `emit_layout_artifacts`, and the two-file layout pre-existence probe in `_install_into_repo_impl`): these either inspect 2 files or execute only on rare orphan-pruning, `--diff`, or `--undo` rollback paths rather than routine `aw uninstall` or re-install hot paths, and remain fully compatible with `_system_member_destination`'s default arguments.
  - Carrier-Declined: Low-volume or rare callers (2-file layout checks, orphan pruning, --diff, and --undo rollback) are outside the uninstall and reinstall hot paths measured in backlog 42gaw-xak57 and need no follow-up ticket.

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `agent_workflows/engine.py` and `tests/test_installer.py`.
- Under-scope: none. Covers both halves of backlog `42gaw-xak57` (`plan_uninstall`/`uninstall_repo` pre-resolution and `_system_member_destination`'s existing-file fast path for re-installs and uninstalls), symlink-containment regression tests, and warm end-to-end timing verification.

## Required tests / validation

- Targeted new and existing installer tests: `python3 -m pytest -m "" tests/test_installer.py`.
- Uninstall, placement retirement, instruction-discovery upgrade, and CLI suites: `python3 -m pytest -m "" tests/test_uninstall_layout_artifacts.py tests/test_placement_switch_retire.py tests/test_instrdiscovery_install_upgrade.py tests/test_cli.py`.
- Static type check: `python3 -m mypy agent_workflows` (0 issues).
- Routine core merge gate: bare `python3 -m pytest` (pasting the `N passed` summary line).
- Warm timing and `cProfile` call-count verification in an isolated temporary repository (isolated `AW_HOME` and `XDG_CONFIG_HOME`) for `aw uninstall <repo> --yes`, `agent_workflows/engine.py::plan_uninstall`, `agent_workflows/engine.py::uninstall_repo`, and re-install via `agent_workflows/engine.py::install_into_repo`.

## Spec / documentation sync

N/A: internal performance optimization and symlink-containment hardening in `agent_workflows/engine.py`; no command-line interface (CLI) flags, output formats, manifest schemas, or user-facing documentation change.

## Open questions

No open questions. Backlog `42gaw-xak57`, `agent_workflows/engine.py::install_all`'s existing override pattern, and `agent_workflows/engine.py::_system_member_destination`'s containment contract establish all requirements.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual output from running the new `_system_member_destination` containment tests in `tests/test_installer.py` (re-derived by running the new test class via `python3 -m pytest -o addopts="" tests/test_installer.py -k <new_test_class> -v`) confirming 0 failures across existing files, non-existent files (under existing and missing parent directories), `verified_dirs` directory-only caching, symlinked leaves, symlinked intermediate directories (existing and non-existent targets), `".."` traversal, `side="target"` precedence, and out-of-tree `home_trees` (disjoint and ancestor-dir cases), plus actual output confirming re-install preservation and no-clobber behavior in `tests/test_installer.py` (non-binding pointer: `InstallPreservationTests`) passes with 0 failures.
  - Observed evidence:
    - `python3 -m pytest -o addopts="" tests/test_installer.py -k SystemMemberDestinationFastPathTests -v` (exit 0, verified on committed HEAD `49a69ad1a5626b01757ebecada42411fde8f6bca`):
      - `tests/test_installer.py::SystemMemberDestinationFastPathTests::test_existing_and_nonexistent_in_tree_paths_and_verified_dirs_caching PASSED [ 25%]`
      - `tests/test_installer.py::SystemMemberDestinationFastPathTests::test_symlink_containment_traversal_and_lstat_oserror_fallback PASSED [ 50%]`
      - `tests/test_installer.py::SystemMemberDestinationFastPathTests::test_plan_uninstall_and_uninstall_repo_symlink_side_target_and_clean_delta PASSED [ 75%]`
      - `tests/test_installer.py::SystemMemberDestinationFastPathTests::test_side_target_precedence_and_out_of_tree_and_ancestor_sys_dir PASSED [100%]`
      - `4 passed, 174 deselected in 0.62s` (`0 unlisted slow tests`)
    - `python3 -m pytest -o addopts="" tests/test_installer.py -k InstallPreservationTests -v` (exit 0):
      - `tests/test_installer.py::InstallPreservationTests::test_no_generated_shim_is_ever_flagged_as_customized PASSED [ 33%]`
      - `tests/test_installer.py::InstallPreservationTests::test_every_existing_file_state_is_handled_without_clobbering PASSED [ 66%]`
      - `tests/test_installer.py::InstallPreservationTests::test_customization_detection_predicates PASSED [100%]`
      - `3 passed, 175 deselected in 4.04s` (`0 unlisted slow tests`)
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste actual output from `python3 -m pytest -m "" tests/test_uninstall_layout_artifacts.py tests/test_placement_switch_retire.py tests/test_instrdiscovery_install_upgrade.py` and the uninstall drift-disposition and `.gitignore` preservation behavioral tests in `tests/test_installer.py` (non-binding pointers: `UninstallApplyTests` and `UntrackedGitignoreInstallTests`), confirming 0 failures across standard in-tree uninstalls, `side="target"` retirements, and clean-delta `home_trees` uninstalls.
  - Observed evidence:
    - `python3 -m pytest -m "" tests/test_uninstall_layout_artifacts.py tests/test_placement_switch_retire.py tests/test_instrdiscovery_install_upgrade.py` (exit 0): `27 passed in 4.39s` (`0 unlisted slow tests`).
    - `python3 -m pytest -o addopts="" tests/test_installer.py -k "UninstallApplyTests or UntrackedGitignoreInstallTests" -v` (exit 0):
      - `tests/test_installer.py::UninstallApplyTests::test_section_entries_are_never_file_removal_candidates PASSED [  9%]`
      - `tests/test_installer.py::UninstallApplyTests::test_plan_uninstall_classifies_remove_drifted_and_missing PASSED [ 18%]`
      - `tests/test_installer.py::UninstallApplyTests::test_uninstall_removes_framework_and_manifest_while_keeping_user_files PASSED [ 27%]`
      - `tests/test_installer.py::UninstallApplyTests::test_every_consent_mode_disposes_of_a_drifted_file_correctly PASSED [ 36%]`
      - `tests/test_installer.py::UninstallApplyTests::test_changed_out_collects_paths_and_sections_preserved PASSED [ 45%]`
      - `tests/test_installer.py::UninstallApplyTests::test_pre_manifest_legacy_workflows_version_not_double_reported PASSED [ 54%]`
      - `tests/test_installer.py::UninstallApplyTests::test_pre_manifest_fallback_removes_namespace PASSED [ 63%]`
      - `tests/test_installer.py::UninstallApplyTests::test_pre_manifest_repo_has_no_manifest PASSED [ 72%]`
      - `tests/test_installer.py::UntrackedGitignoreInstallTests::test_the_installed_patterns_really_do_make_git_ignore_files PASSED [ 81%]`
      - `tests/test_installer.py::UntrackedGitignoreInstallTests::test_manifest_records_untracked_section PASSED [ 90%]`
      - `tests/test_installer.py::UntrackedGitignoreInstallTests::test_the_users_gitignore_is_managed_without_being_clobbered PASSED [100%]`
      - `11 passed, 167 deselected in 6.98s` (`0 unlisted slow tests`)
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual output from `python3 -m pytest -m "" tests/test_installer.py` confirming 0 failures, plus `git diff tests/test_installer.py` showing additive behavioral tests pinning every E-03 fast-path, symlink-containment, traversal, `side="target"`, clean-delta `home_trees`, and uninstall/re-install behavior, with zero deleted existing tests, rows, or assertions and zero code-pinning checks (`inspect`, `ast`, regex, or line-count checks).
  - Observed evidence:
    - `python3 -m pytest -m "" tests/test_installer.py` (exit 0): `178 passed in 13.21s` (`0 unlisted slow tests`).
    - `git diff 76bad21bf..49a69ad1a --numstat -- tests/test_installer.py`: `427	0	tests/test_installer.py` (strictly additive `SystemMemberDestinationFastPathTests` covering existing/non-existent files, `verified_dirs` directory-only caching, symlinked leaves, symlinked intermediate directories for existing and missing targets, `..` traversal, `os.lstat` `PermissionError` fallback, `side="target"` precedence, disjoint and ancestor out-of-tree `sys_dir`, and `plan_uninstall`/`uninstall_repo` consistency across symlinked leaves, `side="target"`, and clean-delta `home_trees`; 0 deleted lines, tests, rows, or assertions; 0 `inspect`/`ast`/regex/line-count checks).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste actual outputs from: (1) warm timing run and `cProfile` call-count run on an isolated temporary repository invoking `aw uninstall <repo> --yes` (CLI code path `agent_workflows/cli.py::_run_uninstall` -> `agent_workflows/engine.py::uninstall_repo` -> `plan_uninstall`), in-process `agent_workflows/engine.py::plan_uninstall`, in-process `agent_workflows/engine.py::uninstall_repo`, and re-install via `agent_workflows/engine.py::install_into_repo` showing material wall-time reduction relative to the Step-0 baselines (~596ms-635ms CLI uninstall, ~251ms `plan_uninstall`, ~417ms-435ms `uninstall_repo`, ~426ms re-install) and confirming `project_system_dir` and `_clean_delta_home_trees` each run at most once per operation without per-entry `_canonical_path` / `_is_safe_subpath` calls on non-symlink entries; (2) `python3 -m mypy agent_workflows` (0 issues); (3) `python3 -m pytest -m "" tests/test_cli.py`; (4) bare `python3 -m pytest` including the `N passed` summary line; and (5) `git status --short` and `git show --stat HEAD` after `aw commit 63kez-min57 -- agent_workflows/engine.py tests/test_installer.py` showing only the two declared paths committed.
  - Observed evidence:
    - (1) Isolated temporary repository (isolated `AW_HOME` and `XDG_CONFIG_HOME`, 357 manifest entries removed):
      - Before (same host): `reinstall=222.2ms plan_uninstall=202.6ms uninstall_repo=410.1ms cli_uninstall=621.8ms` (`plan_uninstall`: `project_system_dir nc=358`, `_clean_delta_home_trees nc=176`, `_canonical_path nc=3212`, `_is_safe_subpath nc=357`; `uninstall_repo`: `project_system_dir nc=716`, `_clean_delta_home_trees nc=352`, `_canonical_path nc=6433`, `_is_safe_subpath nc=714`; `reinstall`: `_canonical_path nc=1466`, `_is_safe_subpath nc=363`).
      - After (same host, warm): `aw_uninstall_cli=279.0ms plan_uninstall=36.1ms uninstall_repo=84.2ms reinstall_install_into_repo=185.7ms`.
      - After `cProfile plan_uninstall`: `engine.py:_clean_delta_home_trees nc=1`, `project_context.py:project_system_dir nc=1`, `project_context.py:_is_safe_subpath nc=1`, `project_context.py:_canonical_path nc=10`, `engine.py:_system_member_destination nc=357`.
      - After `cProfile uninstall_repo`: `engine.py:_clean_delta_home_trees nc=1`, `project_context.py:project_system_dir nc=1`, `project_context.py:_is_safe_subpath nc=1`, `project_context.py:_canonical_path nc=20`, `engine.py:_system_member_destination nc=714`.
      - After `cProfile reinstall_install_all` (hot path of `install_into_repo`): `engine.py:_clean_delta_home_trees nc=1`, `project_context.py:project_system_dir nc=1`, `project_context.py:_is_safe_subpath nc=1`, `project_context.py:_canonical_path nc=12`, `engine.py:_system_member_destination nc=357` (whole `install_into_repo`: `_is_safe_subpath nc=6` down from 363, `_canonical_path nc=395` down from 1466).
    - (2) `python3 -m mypy agent_workflows` (exit 0): `Success: no issues found in 268 source files` (re-checked `agent_workflows/engine.py` on committed HEAD `49a69ad1a5626b01757ebecada42411fde8f6bca`: `Success: no issues found in 1 source file`).
    - (3) `python3 -m pytest -m "" tests/test_cli.py` (exit 0): `66 passed in 5.75s` (`0 unlisted slow tests`).
    - (4) Bare `python3 -m pytest` (exit 0): `3893 passed, 1 skipped, 7 warnings in 26.39s` (`0 unlisted slow tests`, within 30.00s core wall-time budget).
    - (5) `aw commit 63kez-min57 -- agent_workflows/engine.py tests/test_installer.py`: `aw commit: committed 2 path(s): 49a69ad1a5626b01757ebecada42411fde8f6bca`; `git status --short` empty immediately after commit; `git show --stat HEAD`: `agent_workflows/engine.py | 310 +++++++++++++++++++++++++++------`, `tests/test_installer.py | 427 ++++++++++++++++++++++++++++++++++++++++++++++`, `2 files changed, 682 insertions(+), 55 deletions(-)`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 63kez-min57 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/engine.py` and `tests/test_installer.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 63kez-min57 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 63kez-min57 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
