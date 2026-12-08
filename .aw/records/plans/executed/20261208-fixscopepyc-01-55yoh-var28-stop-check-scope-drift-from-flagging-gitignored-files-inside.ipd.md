---
id: 55yoh-var28
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/55yoh-var28.jsonl; use `aw show 55yoh-var28`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Stop check.scope-drift from flagging gitignored files inside new directories

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix the false-positive `check.scope-drift` advisory recorded in graduated backlog item `88tad-gud39`. After this Implementation Plan Document (IPD) executes, `agent_workflows/ipd_lifecycle.py::_changed_path_sources` expands untracked directories through `git status --porcelain --untracked-files=all` (which honors `.gitignore`), and `agent_workflows/check_engine.py::check_scope_drift` consumes those paths directly without its `.gitignore`-blind `Path.rglob("*")` filesystem walk. As a result, gitignored files such as Python bytecode (`__pycache__/*.pyc`) inside new untracked directories never trigger `check.scope-drift` during `aw commit` or `aw check`, while genuinely undeclared non-ignored files inside those directories are still reported.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Expand untracked directories through Git instead of a raw filesystem walk

- [x] E-01 Pass `--untracked-files=all` to `git status --porcelain` in `agent_workflows/ipd_lifecycle.py::_changed_path_sources` and update the change-discovery docstrings.
  - Depends on: none
  - Expected outcome:
    - In `agent_workflows/ipd_lifecycle.py::_changed_path_sources`, append `"--untracked-files=all"` to the `git status --porcelain` argument list (preserving any existing flags in that list, such as `--no-renames` if concurrent pending plan `54zad-tiy67` lands before this plan executes).
    - Keep the existing porcelain line parsing (`XY <path>` and rename handling) intact so `ChangedPathSources.working_tree` returns individual repo-relative paths for untracked non-ignored files and omits all gitignored files (including `__pycache__/*.pyc` inside new untracked directories).
    - Update the docstrings of `ChangedPathSources`, `_changed_path_sources`, and `_paths_changed_by_this_execution` in `agent_workflows/ipd_lifecycle.py` to state that working-tree discovery uses `git status --porcelain --untracked-files=all` so Git expands untracked directories into individual file paths while honoring `.gitignore`.
  - Execution state: performed

- [x] E-02 Remove the `.gitignore`-blind `Path.rglob("*")` directory-expansion loop from `agent_workflows/check_engine.py::check_scope_drift`.
  - Depends on: E-01
  - Expected outcome:
    - In `agent_workflows/check_engine.py::check_scope_drift`, remove the `expanded_changed` list and the `c_norm.endswith("/") and (exec_tree / c_norm).is_dir()` block that walked untracked directories with `Path.rglob("*")`.
    - Have the `out_of_scope` comprehension iterate directly over `changed` returned by `_life._paths_changed_by_this_execution(exec_tree, base_head)`.
    - Preserve all existing filters and behavior in `check_scope_drift`: the defensive `.aw/state/` and `.aw/worktrees/` prefix exclusion, `_life._is_implicitly_allowed(c, plan_rel)`, `_life._scope_match(c, pat)`, and one-finding-per-plan collapse.
  - Execution state: performed

### Task group 2: Behavioral regression tests, changelog entry, and full validation

- [x] E-03 Add behavioral regression tests for gitignored files in new untracked directories to `tests/test_check_scope_drift.py`.
  - Depends on: E-01, E-02
  - Expected outcome:
    - Add observable, black-box behavioral tests to `tests/test_check_scope_drift.py` (testing real outputs, exit codes, and git state; no source-code inspection). Use a committed `.gitignore` containing `.aw/state/`, `.aw/worktrees/`, and `__pycache__/` on the base commit (with the begin receipt `base_head` and lane worktree fast-forwarded to that base commit) so `.gitignore` itself is not a working-tree change.
    - Cover all five scenarios:
      1. **New untracked package with gitignored bytecode is silent**: declare `Scope-Paths` as `agent_workflows/migrations/__init__.py, agent_workflows/migrations/chain.py`; create those two files plus gitignored `agent_workflows/migrations/__pycache__/__init__.cpython-314.pyc` and `agent_workflows/migrations/__pycache__/chain.cpython-314.pyc` in the isolated lane; assert `check_engine.check_scope_drift(root)` emits zero `check.scope-drift` findings.
      2. **Anti-vacuity control with an undeclared non-ignored file**: in the same arrangement, add one undeclared non-ignored file `agent_workflows/migrations/extra.py` alongside the two `.pyc` files; assert `check_engine.check_scope_drift(root)` emits exactly one `check.scope-drift` finding whose detail names `agent_workflows/migrations/extra.py` and does not name either `.pyc` file.
      3. **Nested subdirectory bytecode and ignored-only new directory are silent**: create gitignored files inside a nested subdirectory (`agent_workflows/migrations/sub/__pycache__/helper.cpython-314.pyc`) and inside a new directory containing only gitignored files (`orphan_pkg/__pycache__/only.cpython-314.pyc`); assert `check_engine.check_scope_drift(root)` emits zero `check.scope-drift` findings.
      4. **Direct `_changed_path_sources` expansion**: call `ipd_lifecycle._changed_path_sources(lane, base_head)` directly on the lane containing the new untracked package and gitignored `.pyc` files; assert `working_tree` contains `"agent_workflows/migrations/__init__.py"` and `"agent_workflows/migrations/chain.py"`, does not contain `"agent_workflows/migrations/"`, and does not contain any `__pycache__` or `.pyc` path.
      5. **End-to-end `aw commit` without mocked engine checks**: invoke `work_cmd.run_commit` (or `cli.main(["commit", ...])`) against the isolated lane to commit `agent_workflows/migrations/__init__.py` and `agent_workflows/migrations/chain.py` while gitignored `__pycache__/*.pyc` files exist in `agent_workflows/migrations/__pycache__/`; assert exit code `0`, no `check.scope-drift` advisory on stdout, and `git show --name-only HEAD` containing only the two requested `.py` files.
  - Execution state: performed

- [x] E-04 Record the fix in `CHANGELOG.md` and run static type checks, targeted tests, the bare test suite, and metadata checks.
  - Depends on: E-01, E-02, E-03
  - Expected outcome:
    - Add one concise `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` explaining that `agent_workflows/ipd_lifecycle.py::_changed_path_sources` now passes `--untracked-files=all` to `git status --porcelain` and `agent_workflows/check_engine.py::check_scope_drift` no longer walks untracked directories with `Path.rglob("*")`, so gitignored files such as `__pycache__/*.pyc` inside new directories no longer trigger false `check.scope-drift` advisories during `aw commit` or `aw check`. Use plain hyphens or colons and no em or en dashes.
    - Run `python3 -m mypy agent_workflows/ipd_lifecycle.py agent_workflows/check_engine.py`, targeted pytest (`python3 -m pytest -o addopts="" tests/test_check_scope_drift.py tests/test_work_gate_severity.py tests/test_scope_drift_lane_resolution.py tests/test_ipd_lifecycle_cli.py`), bare `python3 -m pytest`, and `aw check meta`; confirm zero errors and zero test failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Shared change-discovery helper**: `agent_workflows/check_engine.py::check_scope_drift` states in its docstring that it reuses the finalize scope helpers (`agent_workflows/ipd_lifecycle.py::_paths_changed_by_this_execution`, `_scope_match`, `_frozen_scope_paths`, and `_is_implicitly_allowed`) with no forked comparator. `_paths_changed_by_this_execution` delegates directly to `agent_workflows/ipd_lifecycle.py::_changed_path_sources(repo_root, base_head).union()`, which `agent_workflows/ipd_lifecycle.py::finalize_precheck` also calls directly (so expanding untracked directories with `--untracked-files=all` also lets `finalize_precheck` match literal `Scope-Paths` inside new untracked directories without flagging gitignored files).
- **Existing `--untracked-files=all` precedent**: Other porcelain consumers in this repository already pass `--untracked-files=all` (or `-uall`) specifically because Git's default porcelain collapses untracked directories to a single trailing-slash directory entry:
  - `agent_workflows/git_commit_helper.py::_contained_files` uses `["status", "--porcelain", "-z", "-uall", "--", *dir_paths]`.
  - `agent_workflows/runner_shared.py::UNTRACKED_REPORT_STATUS_ARGS` uses `("status", "--porcelain", "--untracked-files=all")`.
  - `agent_workflows/lane_containment.py::LANE_INVENTORY_STATUS_ARGS` uses `--untracked-files=all` so nested untracked files are reported individually.
- **Concurrent pending work on `_changed_path_sources`**: Pending plan `54zad-tiy67` (`E-01`) also edits `agent_workflows/ipd_lifecycle.py::_changed_path_sources` to add `--no-renames` to `git status --porcelain`. Neither plan depends on the other (`item_dependencies: none`), because `--no-renames` and `--untracked-files=all` compose cleanly in Git. When applying `E-01`, append `"--untracked-files=all"` to the existing `status` argument list rather than replacing it, so `--no-renames` survives if `54zad-tiy67` lands first.
- **Commit-gate call path**: `agent_workflows/work_cmd.py::run_commit` runs `_validate_plan_via_engine(repo_root, plan_path)` before staging or committing, which runs `check_engine.check_type(repo_root, "plans")` and routes `check_engine._SCOPE_DRIFT_RULE` (`check.scope-drift`) to the advisory list printed to stdout. `work_cmd.py` performs no directory `rglob` of its own.
- **Test-suite and test-style rules**: Run the repository suite bare as `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`). Tests must assert observable behavior, outputs, exit codes, and side effects, never source-code inspection (`inspect`, `ast`, regex, or line counts).
- **Prose rule for user-facing files**: `CHANGELOG.md` must contain no em dashes or en dashes (use plain hyphens, colons, or parentheses).

## Findings

| Finding | Cause | Evidence |
| --- | --- | --- |
| F-01: `git status --porcelain` collapses new untracked directories | `agent_workflows/ipd_lifecycle.py::_changed_path_sources` runs `git status --porcelain` without `--untracked-files=all`. When a plan creates a new untracked directory such as `agent_workflows/migrations/`, Git emits a single directory token (`?? agent_workflows/migrations/`) instead of individual non-ignored files. | Observed in `agent_workflows/ipd_lifecycle.py::_changed_path_sources` (`_git(repo_root, ["status", "--porcelain"])`). |
| F-02: `check_scope_drift` expands trailing-slash directories with a `.gitignore`-blind `rglob("*")` | Commit `7c6682f56` (`t38a4o`) added an `expanded_changed` loop inside `agent_workflows/check_engine.py::check_scope_drift` that expands any trailing-slash directory entry with `(exec_tree / c_norm).rglob("*")`. Because `Path.rglob("*")` walks the filesystem without consulting `.gitignore`, it returns gitignored files inside the new directory (such as `agent_workflows/migrations/__pycache__/__init__.cpython-314.pyc` and `agent_workflows/migrations/__pycache__/chain.cpython-314.pyc`), which fail `_scope_match` against specific file entries in `Scope-Paths` (as in executed plan `26rom-xas30`, backlog `88tad-gud39`). | Observed in `agent_workflows/check_engine.py::check_scope_drift` (`expanded_changed` / `.rglob("*")`) and `git show 7c6682f56 -- agent_workflows/check_engine.py`; incident recorded in `.aw/records/backlog/graduated/20261116-fixscopepyc-01-88tad-gud39-check-scope-drift-flags-gitignored-pycache-pyc-ins.backlog.md`. |
| F-03: Git's `--untracked-files=all` solves both problems natively | `git status --porcelain --untracked-files=all` enumerates every untracked non-ignored file individually at any nesting depth while honoring root `.gitignore`, nested `.gitignore`, `.git/info/exclude`, global excludes, and negation rules, and omits directories that contain only gitignored files. Removing the `rglob("*")` loop in `check_scope_drift` also eliminates the risk of walking `.git/` internals if a nested git repository appears as a trailing-slash entry. | Confirmed by `agent_workflows/git_commit_helper.py::_contained_files`, `agent_workflows/runner_shared.py::UNTRACKED_REPORT_STATUS_ARGS`, and `agent_workflows/lane_containment.py::LANE_INVENTORY_STATUS_ARGS`. |
| F-04: No existing test expects collapsed directory tokens or mocks the old `status --porcelain` argv | Searching `tests/` for `_changed_path_sources`, `_paths_changed_by_this_execution`, and `ipd_lifecycle._git` shows zero tests pinning the unexpanded `status --porcelain` argv. Existing `tests/test_check_scope_drift.py::TestCheckScopeDrift::test_core_contract_table` writes `other/a.txt`, `other/b.txt`, and `other/c.txt` into an untracked directory and expects all three file paths in the single collapsed finding, which `--untracked-files=all` returns directly. | Confirmed via `git grep` across `tests/` and inspection of `tests/test_check_scope_drift.py`. |

## Proposed changes (ordered, validatable)

The flowchart below shows the post-fix path discovery and filtering process from `aw commit` or `aw check` through `check_engine.check_scope_drift`:

```mermaid
flowchart TD
    A["aw commit or aw check calls check_scope_drift"] --> B["Resolve live begin receipt and isolated lane worktree"]
    B --> C["Call ipd_lifecycle._paths_changed_by_this_execution"]
    C --> D["ipd_lifecycle._changed_path_sources runs git diff and git status --porcelain --untracked-files=all"]
    D --> E{"Is untracked file ignored by .gitignore?"}
    E -->|Yes| F["Omitted by Git before Python sees it"]
    E -->|No| G["Included as individual repo-relative path in changed"]
    G --> H{"Matches .aw/state/ or .aw/worktrees/, _is_implicitly_allowed, or _scope_match?"}
    H -->|Yes| I["In scope: no finding"]
    H -->|No| J["Collected into offenders for one collapsed check.scope-drift finding"]
```

1. **`agent_workflows/ipd_lifecycle.py` (`E-01`)**:
   - In `_changed_path_sources`, pass `"--untracked-files=all"` to `git status --porcelain` (appending to the existing argument list so any concurrent flag such as `--no-renames` from `54zad-tiy67` is preserved).
   - Update the docstrings of `ChangedPathSources`, `_changed_path_sources`, and `_paths_changed_by_this_execution` to document `--untracked-files=all`.
2. **`agent_workflows/check_engine.py` (`E-02`)**:
   - In `check_scope_drift`, remove the `expanded_changed` / `Path.rglob("*")` directory-expansion loop and evaluate `out_of_scope` directly over `changed`.
3. **`tests/test_check_scope_drift.py` (`E-03`)**:
   - Add behavioral tests proving gitignored `__pycache__/*.pyc` files in new untracked directories (flat, nested, and ignored-only) are silent under both `check_scope_drift` and end-to-end `aw commit`, while an undeclared non-ignored sibling file still fires `check.scope-drift`, and `_changed_path_sources` returns individual non-ignored file paths.
4. **`CHANGELOG.md` (`E-04`)**:
   - Add one `- Fixed:` entry under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with no em or en dashes.

## Deferred / out of scope (with reason)

none

## Scope check

- Over-scope: none. Deliberate non-goals excluded from this plan:
  - Switching `_changed_path_sources` from line-oriented `--porcelain` to NUL-delimited `-z` parsing (not needed to fix gitignored-file reporting; keeping line-oriented `--porcelain` preserves parser compatibility with concurrent plan `54zad-tiy67`).
  - Modifying `agent_workflows/work_cmd.py` (it delegates scope-drift validation to `check_engine.check_type` and does not walk directories itself).
  - Modifying `tests/support.py::scope_drift_repo` (new tests commit `__pycache__/` in `.gitignore` on their own temporary fixture repository to avoid altering shared test fixtures).
- Under-scope: none. Both the root cause (`_changed_path_sources` omitting `--untracked-files=all`) and the defective workaround (`check_scope_drift` walking directories with `Path.rglob("*")`) are fixed together, both direct (`check_scope_drift`, `_changed_path_sources`) and end-to-end (`aw commit`) call paths are covered by behavioral tests, and the other `_changed_path_sources` consumer (`agent_workflows/ipd_lifecycle.py::finalize_precheck`) benefits consistently without regression (covered by `tests/test_ipd_lifecycle_cli.py`).

## Required tests / validation

- Static type check: `python3 -m mypy agent_workflows/ipd_lifecycle.py agent_workflows/check_engine.py` (must exit `0`).
- Targeted behavioral tests:
  - `python3 -m pytest -o addopts="" -v tests/test_check_scope_drift.py` (all existing and newly added tests pass).
  - `python3 -m pytest -o addopts="" tests/test_check_scope_drift.py tests/test_work_gate_severity.py tests/test_scope_drift_lane_resolution.py tests/test_ipd_lifecycle_cli.py` (zero failures).
- Repository core test suite: bare `python3 -m pytest` (zero failures; do not pass `-n0`, extra `-q`, or `-p no:randomly`).
- Metadata integrity check: `aw check meta` (must exit `0`).

## Spec / documentation sync

- `CHANGELOG.md`: updated in `E-04` with a `- Fixed:` entry under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`.
- `docs/cli-output-contract.md`: N/A, because this fix removes false-positive findings for gitignored files without changing the `check.scope-drift` rule ID, severity (`error`), advisory routing at `aw commit`, or output format.

## Open questions

none

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/ipd_lifecycle.py` confirming `"--untracked-files=all"` is passed to `git status --porcelain` in `_changed_path_sources` (preserving any concurrent flags such as `--no-renames`) and confirming updated docstrings on `ChangedPathSources`, `_changed_path_sources`, and `_paths_changed_by_this_execution`; also paste the PASSED node id from `tests/test_check_scope_drift.py` for the direct `ipd_lifecycle._changed_path_sources` test.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/ipd_lifecycle.py b/agent_workflows/ipd_lifecycle.py
    index 59177762d..c1662cf89 100644
    --- a/agent_workflows/ipd_lifecycle.py
    +++ b/agent_workflows/ipd_lifecycle.py
    @@ -3005,12 +3005,15 @@ class ChangedPathSources(NamedTuple):
           destination path of a `git mv` are emitted; literal file, directory, and glob `Scope-Paths`
           entries whose tracked files were moved away therefore count as modified rather than
           `in_scope_unmodified`.
    -    * ``working_tree`` - `git status --porcelain --no-renames` (staged + unstaged + untracked).
    -      Rename detection is disabled so staged renames emit separate `D  <old>` and `A  <new>` rows
    -      (with defensive parsing for any `R` rename pair containing ` -> `), including rename source
    -      paths while keeping copy (`C`) sources unmarked. Carries NO author at all. In a SHARED
    -      checkout a concurrent agent's dirty file is indistinguishable from this execution's own,
    -      which is the whole defect scopeattrib Order 01 fixes.
    +    * ``working_tree`` - `git status --porcelain --no-renames --untracked-files=all` (staged +
    +      unstaged + untracked). Passing `--untracked-files=all` makes Git expand new untracked
    +      directories into individual repo-relative file paths while honoring `.gitignore` (so
    +      gitignored files such as `__pycache__/*.pyc` inside new directories are omitted). Rename
    +      detection is disabled so staged renames emit separate `D  <old>` and `A  <new>` rows (with
    +      defensive parsing for any `R` rename pair containing ` -> `), including rename source paths
    +      while keeping copy (`C`) sources unmarked. Carries NO author at all. In a SHARED checkout a
    +      concurrent agent's dirty file is indistinguishable from this execution's own, which is the
    +      whole defect scopeattrib Order 01 fixes.
    @@ -3036,10 +3039,12 @@ class ChangedPathSources(NamedTuple):
     def _changed_path_sources(repo_root: Path, base_head: str) -> ChangedPathSources:
         """Collect the committed and working-tree change sources SEPARATELY (no union here).

    -    Includes git rename source paths (via ``--no-renames`` and defensive ``R`` vs ``C`` porcelain
    -    parsing) so literal file, directory, and glob ``Scope-Paths`` entries whose tracked files were
    -    moved away count as modified rather than ``in_scope_unmodified``. See :class:`ChangedPathSources`
    -    for why the two halves must stay distinguishable.
    +    Working-tree discovery uses ``git status --porcelain --no-renames --untracked-files=all`` so
    +    Git expands untracked directories into individual repo-relative file paths while honoring
    +    ``.gitignore``. Includes git rename source paths (via ``--no-renames`` and defensive ``R`` vs
    +    ``C`` porcelain parsing) so literal file, directory, and glob ``Scope-Paths`` entries whose
    +    tracked files were moved away count as modified rather than ``in_scope_unmodified``. See
    +    :class:`ChangedPathSources` for why the two halves must stay distinguishable.
         """
         committed: set = set()
         rc, out, _err = _git(
    @@ -3048,7 +3053,9 @@ def _changed_path_sources(repo_root: Path, base_head: str) -> ChangedPathSources
         if rc == 0:
             committed.update(ln.strip() for ln in out.splitlines() if ln.strip())
         working_tree: set = set()
    -    rc, out, _err = _git(repo_root, ["status", "--porcelain", "--no-renames"])
    +    rc, out, _err = _git(
    +        repo_root, ["status", "--porcelain", "--no-renames", "--untracked-files=all"]
    +    )
    @@ -3079,9 +3086,11 @@ def _changed_path_sources(repo_root: Path, base_head: str) -> ChangedPathSources
     def _paths_changed_by_this_execution(repo_root: Path, base_head: str) -> List[str]:
         """Repo-relative paths this execution changed: committed since base + current working tree.

    -    Union of `git diff --name-only <base>..HEAD` (commits made since the frozen base) and
    -    `git status --porcelain` (staged + unstaged + untracked working-tree changes). This is the set
    -    of paths the CURRENT worktree presents relative to the frozen base.
    +    Union of `git diff --name-only --no-renames <base>..HEAD` (commits made since the frozen base)
    +    and `git status --porcelain --no-renames --untracked-files=all` (staged + unstaged + untracked
    +    working-tree changes, with Git expanding untracked directories into individual file paths while
    +    honoring `.gitignore`). This is the set of paths the CURRENT worktree presents relative to the
    +    frozen base.
    ```
    ```text
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_changed_path_sources_expands_untracked_dir_honoring_gitignore PASSED [  9%]
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste `git diff -- agent_workflows/check_engine.py` confirming removal of the `expanded_changed` / `Path.rglob("*")` loop in `check_scope_drift` and confirming that `out_of_scope` iterates directly over `changed` while preserving the `.aw/state/`, `.aw/worktrees/`, `_is_implicitly_allowed`, and `_scope_match` filters; also paste the PASSED node ids from `tests/test_check_scope_drift.py` for the gitignored-directory silence test and the undeclared-file anti-vacuity control.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/check_engine.py b/agent_workflows/check_engine.py
    index b558c5783..ba8a0caa7 100644
    --- a/agent_workflows/check_engine.py
    +++ b/agent_workflows/check_engine.py
    @@ -5822,24 +5822,9 @@ def check_scope_drift(
                         )
                 continue  # not lane-isolated (or the lane's base is unusable) -> no honest subject
             changed = _life._paths_changed_by_this_execution(exec_tree, base_head)
    -        expanded_changed: List[str] = []
    -        for c in changed:
    -            c_norm = c.replace("\\", "/")
    -            if c_norm.endswith("/") and (exec_tree / c_norm).is_dir():
    -                subfiles = [
    -                    str(f.relative_to(exec_tree)).replace("\\", "/")
    -                    for f in (exec_tree / c_norm).rglob("*")
    -                    if f.is_file()
    -                ]
    -                if subfiles:
    -                    expanded_changed.extend(subfiles)
    -                else:
    -                    expanded_changed.append(c)
    -            else:
    -                expanded_changed.append(c)
             out_of_scope = [
                 c
    -            for c in expanded_changed
    +            for c in changed
                 # `.aw/state/` and `.aw/worktrees/` are gitignored RUNTIME scratch (receipts, journals,
                 # per-lane worktrees) - never part of a declared scope; exclude defensively in case a
                 # repo has not gitignored them (git status normally elides them).
    ```
    ```text
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_new_untracked_package_with_gitignored_bytecode_is_silent PASSED [ 90%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_new_untracked_package_undeclared_sibling_fires_without_naming_pyc PASSED [ 36%]
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the complete output of `python3 -m pytest -o addopts="" -v tests/test_check_scope_drift.py` showing every existing test and all five new behavioral test cases PASSED (new package with `__pycache__/*.pyc` silent, anti-vacuity undeclared sibling file firing without naming `.pyc`, nested and ignored-only directories silent, direct `_changed_path_sources` expansion, and end-to-end `aw commit` via `agent_workflows/work_cmd.py::run_commit` -> `_validate_plan_via_engine` -> `check_engine.check_scope_drift` returning exit code `0` with no `check.scope-drift` advisory and committing only the requested files).
  - Observed evidence:
    ```text
    Command: python3 -m pytest -o addopts="" -v tests/test_check_scope_drift.py
    ============================= test session starts ==============================
    platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0
    Using --randomly-seed=1301007037
    configfile: pyproject.toml
    plugins: anyio-4.14.1, randomly-4.1.0, cov-7.1.0, xdist-3.8.0
    collected 11 items

    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_changed_path_sources_expands_untracked_dir_honoring_gitignore PASSED [  9%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_liveness_pending_twin_fires PASSED [ 18%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_liveness_unreachable_base_silent_via_lane_only_commit PASSED [ 27%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_new_untracked_package_undeclared_sibling_fires_without_naming_pyc PASSED [ 36%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_aw_commit_end_to_end_silent_with_gitignored_bytecode_in_new_dir PASSED [ 45%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_liveness_terminal_plan_silent PASSED [ 54%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_core_contract_table PASSED [ 63%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_wrong_tree_main_dirty_lane_clean_silent PASSED [ 72%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_nested_subdir_bytecode_and_ignored_only_new_directory_are_silent PASSED [ 81%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_new_untracked_package_with_gitignored_bytecode_is_silent PASSED [ 90%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_liveness_sharded_terminal_plan_silent PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================

    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 11 passed in 1.96s ==============================
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the actual outputs of: (a) `git diff -- CHANGELOG.md` showing the new `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with no em or en dashes; (b) `python3 -m mypy agent_workflows/ipd_lifecycle.py agent_workflows/check_engine.py` exiting `0`; (c) `python3 -m pytest -o addopts="" tests/test_check_scope_drift.py tests/test_work_gate_severity.py tests/test_scope_drift_lane_resolution.py tests/test_ipd_lifecycle_cli.py` with `0` failures; (d) bare `python3 -m pytest` summary line with `0` failures; and (e) `aw check meta` exiting `0`.
  - Observed evidence:
    ```text
    (a) git diff -- CHANGELOG.md:
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index d7df03274..2dd5679c1 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,7 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Fixed: `agent_workflows/ipd_lifecycle.py::_changed_path_sources` now passes `--untracked-files=all` to `git status --porcelain`, and `agent_workflows/check_engine.py::check_scope_drift` no longer walks untracked directories with `Path.rglob("*")`. Gitignored files such as `__pycache__/*.pyc` inside new untracked directories no longer trigger false `check.scope-drift` advisories during `aw commit` or `aw check`, while undeclared non-ignored files in those directories are still reported.
     - Fixed: `aw oc run`, `aw agy run`, `aw kiro run`, and their `aw <host> review` aliases now exclude implicit Set-member orchestrators whose derived legality action is not `review` (`orchestrate` or `skip`) under `--action review`, report each skipped orchestrator on `stderr` and in `events.jsonl` (`implicit-orchestrator-skipped`), fail closed when no reviewable items remain or when an orchestrator is named explicitly or carries an unknown status, and run `--action` legality checks before interactive confirmation prompts (`re-review` and `run drafts`) so operators are never prompted to confirm a run that is guaranteed to be refused.

    (b) python3 -m mypy agent_workflows/ipd_lifecycle.py agent_workflows/check_engine.py:
    Success: no issues found in 2 source files (exit 0)

    (c) python3 -m pytest -o addopts="" tests/test_check_scope_drift.py tests/test_work_gate_severity.py tests/test_scope_drift_lane_resolution.py tests/test_ipd_lifecycle_cli.py:
    collected 104 items
    tests/test_ipd_lifecycle_cli.py .                                        [  0%]
    tests/test_scope_drift_lane_resolution.py ......                         [  6%]
    tests/test_check_scope_drift.py ...........                              [ 17%]
    tests/test_ipd_lifecycle_cli.py ........................................ [ 55%]
    ................................                                         [ 86%]
    tests/test_work_gate_severity.py ..............                          [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    104 passed in 28.26s (exit 0)
    (Also ran tests/test_finalize_rename_and_message_cap.py alongside the 4 files: 116 passed in 36.04s, exit 0.)

    (d) aw suite (core tier bare pytest wrapper):
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3969 passed, 1 skipped, 11 warnings in 66.80s (0:01:06) (exit 0)

    (e) aw check meta:
    0 metadata drift findings across 3850 record(s) (exit 0)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved`, via `aw ipd set approved 55yoh-var28 --by-human --message "<approval>"`). All open questions are resolved and `item_dependencies` is `none`. Stop and report without overwriting if a concurrent edit modifies `agent_workflows/ipd_lifecycle.py::_changed_path_sources` or `agent_workflows/check_engine.py::check_scope_drift` incompatibly; if `54zad-tiy67` has already added `--no-renames` to `_changed_path_sources`, keep `--no-renames` alongside `--untracked-files=all`.

Scope fence: declared `scope_paths` in `.aw/records/meta/55yoh-var28.jsonl` are `agent_workflows/ipd_lifecycle.py`, `agent_workflows/check_engine.py`, `tests/test_check_scope_drift.py`, and `CHANGELOG.md`. Justify any required edit outside this fence at finalize with `--scope-reason`, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty rule: execute every required command (`mypy`, targeted `pytest`, bare `python3 -m pytest`, and `aw check meta`) and paste actual captured outputs into `Observed evidence`. Never claim a test or check passed without running it.

Commits: commit only through `aw commit 55yoh-var28 -- <paths>` inside an isolated worktree; never use `git add -A`, bare `git add`, raw `git commit`, or `git push`.

Lifecycle transition: move this plan to `.aw/records/plans/executed/` only through `aw ipd finalize` (never a hand `git mv` or bare `aw ipd set executed`), and only after `aw ipd lint --phase pre-transition` reports conforming and every `V-*` item reads `pass` with pasted evidence. When a managed runner (`aw oc run`, `aw agy run`, or `aw kiro run`) executes this plan, the runner coordinator owns `aw ipd begin` and `aw ipd finalize`; a standalone executor runs `aw ipd begin 55yoh-var28 --actor <actor>` before editing and `aw ipd finalize 55yoh-var28 --actor <actor> --message "<summary>" --apply` after verification.
