---
id: 75buc-tex18
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/75buc-tex18.jsonl; use `aw show 75buc-tex18`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Stage, commit, and report per-lane .gitignore deletions in aw install

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement this Implementation Plan Document (IPD) for graduated backlog item `86xok-kab66` (`.aw/records/backlog/graduated/20261211-installgit-01-86xok-kab66-install-unstaged-gitignore-deletes.backlog.md`) so `aw install` reports, stages, and commits every legacy per-lane `.gitignore` file it removes under `.aw/records/`:

1. Update `agent_workflows/engine.py::migrate_local_lanes_to_untracked` so it records every removed `.aw/records/*/.gitignore` path as a repository-relative Portable Operating System Interface (POSIX) path, supports dry-run inspection without mutating disk, and removes stale `.aw/records/*/.gitignore` files even before `untracked/` directories exist on disk.
2. Thread those removed paths through `agent_workflows/engine.py::create_setup_artifacts`, `agent_workflows/engine.py::_install_into_repo_impl`, and `agent_workflows/engine.py::print_summary` so tracked deletions are staged in Git, included in the installer sync commit via `agent_workflows/engine.py::prompt_and_run_commit`, and listed in installer output both with and without committing (including under `--no-prune`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work `scope_paths`, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Report and safely remove per-lane `.gitignore` files in `migrate_local_lanes_to_untracked`

- [x] E-01 Update `agent_workflows/engine.py::migrate_local_lanes_to_untracked` to report every removed per-lane `.gitignore` file as a repository-relative POSIX path, support `dry_run`, and handle repositories where `.aw/records/*/.gitignore` exists before `untracked/` is created.
  - Depends on: none
  - Expected outcome: `agent_workflows/engine.py::migrate_local_lanes_to_untracked` accepts optional keyword-only parameters `removed: list[str] | None = None` and `dry_run: bool = False`, while keeping its positional signature `(repo_root: Path, dirs: dict)` and its `list[str]` return value of renamed lane paths unchanged so existing callers (`agent_workflows/cli.py` `normalize-lanes` and existing tests) remain compatible. For each candidate lane base from `_lane_bases(repo_root, dirs or {})`:
    1. When `old` (`base / "local"`) is a directory: if `not dry_run`, rename `old` to `new` (`base / "untracked"`) or merge recursively with `_merge_tree(old, new)`; append the repository-relative POSIX path of `new` to `renamed` (using the existing `relative_to` fallback chain).
    2. Compute `rel` and `in_repo` for `base` before checking `new.is_dir()`. Set `lane_present = new.is_dir() or (dry_run and old.is_dir())`.
    3. When `in_repo` is `True` and `rel.startswith(".aw/records/")`: check `stale = base / ".gitignore"` and `has_stale = stale.is_file()`. If `lane_present or has_stale`, set `want_aw_gitignore = True`. If `has_stale`, compute `stale_rel = f"{rel}/.gitignore"`; if `not dry_run`, call `stale.unlink()`; if `removed is not None` and `stale_rel not in removed`, append `stale_rel` to `removed`.
    4. When `lane_present` is `True`, `in_repo` is `True`, `not is_canonical_aw`, and `rel == ".agents"` or `rel.startswith(".agents/")`: if `not dry_run`, call `_ensure_untracked_gitignore(base)`.
    5. At the end of the function, when `want_aw_gitignore` is `True`, `not dry_run`, and `not _is_clean_delta_install(repo_root)`: call `_ensure_aw_gitignore(repo_root)`.
    6. Update the function docstring to document `removed` and `dry_run`.
  - Execution state: performed

### Task group 2: Stage deletions, wire into `pruned`, and list removed files in `print_summary`

- [x] E-02 Update `agent_workflows/engine.py::create_setup_artifacts`, `agent_workflows/engine.py::_install_into_repo_impl`, and `agent_workflows/engine.py::print_summary` so removed per-lane `.gitignore` paths are staged in Git, passed to `prompt_and_run_commit`, and displayed by `print_summary` in all commit and pruning modes.
  - Depends on: E-01
  - Expected outcome:
    1. In `agent_workflows/engine.py::create_setup_artifacts`, add an optional keyword-only parameter `pruned: list[str] | None = None`.
    2. On the `dry_run=True` branch of `create_setup_artifacts`: call `migrate_local_lanes_to_untracked(repo_root, dirs, removed=removed_gitignores, dry_run=True)`. For each `stale_rel` in `removed_gitignores`, compute `how = "git rm" if (use_git and git_is_tracked(repo_root, stale_rel)) else "rm"`, and when `pruned is not None`, append `f"{stale_rel} [{how}, dry-run]"` to `pruned` before returning `created`.
    3. On the apply branch (`dry_run=False`) of `create_setup_artifacts`: pass `removed=removed_gitignores` to `migrate_local_lanes_to_untracked(repo_root, dirs, removed=removed_gitignores)`. For each `stale_rel` in `removed_gitignores`, check `tracked = use_git and git_is_tracked(repo_root, stale_rel)`. Note that `git ls-files --error-unmatch` reads the Git index, so `git_is_tracked` remains `True` after `stale.unlink()` until the deletion is staged. When `tracked` is `True`, stage the deletion with `git_run(repo_root, ["rm", "--cached", "--quiet", "--ignore-unmatch", "--", stale_rel])` and set `how = "git rm"`; otherwise set `how = "rm"`. When `pruned is not None`, append `f"{stale_rel} [{how}]"` to `pruned`.
    4. In `agent_workflows/engine.py::_install_into_repo_impl`, pass `pruned=pruned` into the `create_setup_artifacts(...)` call. Because `_install_into_repo_impl` already returns `"pruned": pruned`, both `agent_workflows/engine.py::run` and `agent_workflows/cli.py::_install_one_impl` pass these entries directly to `print_summary(..., pruned=...)` and `prompt_and_run_commit(..., pruned=...)` without changing return-dictionary keys or caller signatures.
    5. In `agent_workflows/engine.py::print_summary`, keep printing `pruned` items with `format_output_item(item, term)` under `Pruned (stale framework files):` when `plan.prune` is `True`. When `plan.prune` is `False` (`--no-prune`) and `pruned` is non-empty, print `Removed (legacy per-lane .gitignore):` after `Pruned: disabled by --no-prune` and print each item with `format_output_item(item, term)` so `--no-prune` never hides removed per-lane `.gitignore` files.
  - Execution state: performed

### Task group 3: Behavioral regression tests

- [x] E-03 Add behavioral regression tests in `tests/test_install_gitignore_deletions.py` covering tracked per-lane `.gitignore` deletion with commit enabled, with commit declined or disabled, on rerun, under `--no-prune`, under `--dry-run`, and for untracked stale `.gitignore` files.
  - Depends on: E-01, E-02
  - Expected outcome: Create `tests/test_install_gitignore_deletions.py` marked `pytestmark = pytest.mark.core`. Every test must use real temporary Git repositories with isolated `HOME`, `AW_HOME`, `AW_NO_REEXEC=1`, and repository-local Git identity (`user.name`, `user.email`, `commit.gpgsign=false`), invoke `cli.main(...)` in-process (keeping total file runtime well within the 30-second core budget), and assert observable filesystem, Git, and command-line interface (CLI) outputs with zero source-code inspection (`inspect`, abstract syntax tree (`ast`), or regex over source files). Include tests covering all acceptance criteria from backlog item `86xok-kab66`:
    1. **Commit-enabled install (fresh layout without pre-existing `untracked/` and already-installed layout with pre-existing `untracked/`):** create a temporary Git repository with tracked `.aw/records/prompts/.gitignore` and `.aw/records/comms/.gitignore` files containing `local/`; run `cli.main(["install", str(repo), "--preset", "private-target", "-y", "--no-interactive"])`; assert exit code `0`, both `.gitignore` files absent from the working tree, `git show --name-status --format= HEAD` contains deletions for both `.aw/records/prompts/.gitignore` and `.aw/records/comms/.gitignore`, captured output names both removed files, and `git status --porcelain` is empty.
    2. **Commit-disabled / declined install (default pruning and `--no-prune`):** create the same temporary Git repository with both tracked per-lane `.gitignore` files; run `cli.main(["install", str(repo), "--preset", "private-target", "--no-interactive"])` (without `-y`, so commit is declined) and a separate case with `--no-prune`; assert exit code `0`, both files absent from the working tree, captured stdout names both `.aw/records/prompts/.gitignore` and `.aw/records/comms/.gitignore` (including in `print_summary` and in the staged-not-committed output), and `git status --porcelain` shows both deletions staged (`D  .aw/records/prompts/.gitignore` and `D  .aw/records/comms/.gitignore`). Also assert that `print_summary` names both files when `use_git=False`.
    3. **Idempotent rerun:** rerun `cli.main(["install", str(repo), "--preset", "private-target", "-y", "--no-interactive"])` on the already-migrated repository from case 1; assert exit code `0`, `HEAD` commit hash is unchanged, and `git status --porcelain` is empty.
    4. **Direct `migrate_local_lanes_to_untracked` and `--dry-run`:** call `engine.migrate_local_lanes_to_untracked(repo, dirs, removed=removed_list, dry_run=True)` and verify both files remain on disk while `removed_list` receives `[".aw/records/prompts/.gitignore", ".aw/records/comms/.gitignore"]` and the return value remains a `list[str]` of renamed lanes; then run `cli.main(["install", str(repo), "--preset", "private-target", "--dry-run", "--no-interactive"])` and verify both files remain tracked and present while stdout previews both removals.
    5. **Untracked stale `.gitignore` file:** create an untracked `.aw/records/prompts/.gitignore` in an already-installed clean Git repository, run `aw install` with `-y --no-interactive`, and assert exit code `0`, the file is deleted, stdout lists `.aw/records/prompts/.gitignore`, and `git status --porcelain` is empty without a `"no changes added to commit"` failure.
  - Execution state: performed

### Task group 4: Validation and path-scoped commit

- [x] E-04 Run targeted installer tests, the full repository test suite, repository conformance checks, and leak checks; verify `git diff --stat` against declared `scope_paths`; and commit path-scoped via `aw commit 75buc-tex18`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Targeted suites (`tests/test_install_gitignore_deletions.py`, `tests/test_engine_restored_behavior.py`, `tests/test_install_commit.py`, `tests/test_install_report_truth.py`, `tests/test_cli.py`, `tests/test_companion_containment_and_storage.py`, `tests/test_home_isolation.py` with `-m ""` so slow suites execute), bare `python3 -m pytest`, `aw check`, `aw check meta`, `aw attention --check`, and `aw sanitize --agent` all exit `0` with zero failures or findings. `git diff --stat` matches `agent_workflows/engine.py` and `tests/test_install_gitignore_deletions.py`, and all changes are committed via `aw commit 75buc-tex18 -- agent_workflows/engine.py tests/test_install_gitignore_deletions.py`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Caller compatibility of `agent_workflows/engine.py::migrate_local_lanes_to_untracked`:** Existing callers (`agent_workflows/cli.py` `normalize-lanes`, `tests/test_engine_restored_behavior.py`, `tests/test_companion_containment_and_storage.py`, and `tests/test_home_isolation.py`) call `migrate_local_lanes_to_untracked(repo_root, dirs)` with two positional arguments and assert on its `list[str]` return value of renamed lanes. Adding keyword-only parameters `removed: list[str] | None = None` and `dry_run: bool = False` preserves full backward compatibility and matches the existing keyword-only out-parameter pattern (`installed`, `skipped`) already used by `agent_workflows/engine.py::create_setup_artifacts`.
- **Single shared installer pipeline:** Both `agent_workflows/engine.py::run` and `agent_workflows/cli.py::_install_one_impl` call `agent_workflows/engine.py::install_into_repo` (which delegates to `_install_into_repo_impl`) and pass `result["pruned"]` into both `print_summary` and `prompt_and_run_commit`. `tests/test_cli.py` mocks `install_into_repo` with a fixed result-dictionary shape (`installed`, `skipped`, `pruned`, `migrated`, `artifacts`, `agents_status`, `gitignore_status`, `backups_ignore_status`, `use_git`, `version`). Appending `f"{stale_rel} [git rm]"` or `f"{stale_rel} [rm]"` to `pruned` requires no new result-dictionary keys and works across all installer entry points (`aw install`, `aw install all`, `aw setup`, and `engine.run`).
- **Format contract shared by `prune_stale`, `format_output_item`, and `prompt_and_run_commit`:** `agent_workflows/engine.py::prune_stale` formats removed entries as `f"{rel} [{how}]"` (or `f"{rel} [{how}, dry-run]"`), where `how` is `"git rm"` for tracked files and `"rm"` for untracked files. `format_output_item` renders `"git rm"` and `"rm"` as `[removed  ] <path>` (with ` (dry-run)` suffix when dry-run). `prompt_and_run_commit` parses `pruned` entries, skips `"dry-run"` entries, maps each remaining path to `"removed"`, filters against `git status --porcelain -z -uall`, commits tracked deletions with `git commit --only -- <paths>`, and on decline prints `[removed  ] <path>` plus `"Changes are STAGED but NOT committed."` and the manual `git commit` command.
- **Staging deletions after unlink:** `agent_workflows/engine.py::git_is_tracked` runs `git ls-files --error-unmatch`, which checks the Git index rather than the working tree. Running `git_run(repo_root, ["rm", "--cached", "--quiet", "--ignore-unmatch", "--", stale_rel])` after `stale.unlink()` flushes `_DEFERRED_GIT_ADDS` cleanly, stages the deletion in the index (`D  <stale_rel>`), and avoids failing if the file previously had local working-tree modifications.
- **First-run behavior when `untracked/` does not exist yet:** In `agent_workflows/engine.py::create_setup_artifacts`, `migrate_local_lanes_to_untracked` runs before the `mkdir` calls that create `untracked/`. Checking for stale `.aw/records/*/.gitignore` files before skipping on `not new.is_dir()` guarantees that a repository cloned from Git (which has tracked `.aw/records/prompts/.gitignore` and `.aw/records/comms/.gitignore` but no ignored `untracked/` directories on disk yet) removes, stages, and commits both deletions on the very first `aw install` pass.
- **Testing and prose rules:** Tests must run under bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`), must test observable behavior on temporary Git repositories (no source inspection per `GEMINI.md` Rule 6), and must never modify the shared repository `.git/config`. User-facing strings must contain no em or en dashes (`GEMINI.md` Rule 3).

## Findings

| ID | Location | Finding | Plan item |
| --- | --- | --- | --- |
| F-01 | `agent_workflows/engine.py::migrate_local_lanes_to_untracked` | Deletes `base / ".gitignore"` under `.aw/records/` via `stale.unlink()` without recording or reporting the removed repository-relative path, has no `dry_run` mode, and skips the stale `.gitignore` check via `if not new.is_dir(): continue` when `untracked/` has not yet been created on disk. | E-01, E-03 |
| F-02 | `agent_workflows/engine.py::create_setup_artifacts`, `agent_workflows/engine.py::_install_into_repo_impl` | Discards the result of `migrate_local_lanes_to_untracked`, does not stage deleted tracked per-lane `.gitignore` files in Git, and does not append them to `pruned`, so `prompt_and_run_commit` omits them from the installer sync commit and leaves the working tree dirty. | E-02, E-03 |
| F-03 | `agent_workflows/engine.py::print_summary` | Prints `pruned` only when `plan.prune` is `True`; when `--no-prune` is passed, `print_summary` prints only `Pruned: disabled by --no-prune`, which would hide per-lane `.gitignore` deletions performed during setup migration. | E-02, E-03 |

## Proposed changes (ordered, validatable)

### Target flow

```mermaid
flowchart TD
    Start["Run aw install via install_into_repo"] --> Setup["create_setup_artifacts calls migrate_local_lanes_to_untracked"]
    Setup --> StaleCheck{"Stale .aw/records/*/.gitignore present?"}
    StaleCheck -->|No| NoRemoval["removed list stays empty"]
    StaleCheck -->|Yes| DryCheck{"dry_run enabled?"}
    DryCheck -->|Yes| DryRecord["Keep file on disk; append path to removed and [git rm/rm, dry-run] to pruned"]
    DryCheck -->|No| Unlink["Unlink stale .gitignore; ensure .aw/.gitignore; append repo-relative path to removed"]
    Unlink --> TrackedCheck{"use_git and git_is_tracked?"}
    TrackedCheck -->|Yes| StageDel["Run git rm --cached --quiet --ignore-unmatch; append [git rm] to pruned"]
    TrackedCheck -->|No| UntrackedRec["Append [rm] to pruned"]
    NoRemoval --> Summary
    DryRecord --> Summary
    StageDel --> Summary
    UntrackedRec --> Summary
    Summary["print_summary displays pruned entries"] --> PruneFlag{"plan.prune is True?"}
    PruneFlag -->|Yes| PrintPruned["Print under Pruned (stale framework files):"]
    PruneFlag -->|No| PrintNoPrune["Print Pruned: disabled by --no-prune and, if pruned non-empty, Removed (legacy per-lane .gitignore):"]
    PrintPruned --> CommitGate{"use_git, not dry_run, and tracked changes exist?"}
    PrintNoPrune --> CommitGate
    CommitGate -->|No| ReturnEarly["prompt_and_run_commit returns without committing"]
    CommitGate -->|Yes| CommitDecision{"Commit enabled and confirmed?"}
    CommitDecision -->|Yes| RunCommit["git commit --only includes deletions; working tree is clean"]
    CommitDecision -->|No| PrintStaged["Print removed paths, STAGED but NOT committed, and manual git commit command"]
```

1. **`agent_workflows/engine.py::migrate_local_lanes_to_untracked` (E-01):**
   - Add optional keyword-only parameters `removed: list[str] | None = None` and `dry_run: bool = False` while retaining the existing `list[str]` return value of renamed lanes.
   - Compute `rel` and `in_repo` before skipping on `not new.is_dir()`, so stale `.aw/records/*/.gitignore` files are detected and removed (and `want_aw_gitignore` is set to `True`) even when `untracked/` has not been materialized yet.
   - Record each removed `.aw/records/*/.gitignore` path as `f"{rel}/.gitignore"` in `removed` when `removed is not None`, and skip all filesystem writes/unlinks when `dry_run` is `True`.
   - Keep legacy `.agents/` `.gitignore` creation gated on `lane_present and in_repo and not is_canonical_aw and not dry_run`, and keep external companion and `AW_HOME` records trees untouched (`in_repo is False`).
2. **`agent_workflows/engine.py::create_setup_artifacts`, `_install_into_repo_impl`, and `print_summary` (E-02):**
   - Add optional keyword-only `pruned: list[str] | None = None` to `create_setup_artifacts` and pass `pruned=pruned` from `_install_into_repo_impl`.
   - On `dry_run=True`, call `migrate_local_lanes_to_untracked(repo_root, dirs, removed=removed_gitignores, dry_run=True)` and append `f"{stale_rel} [{how}, dry-run]"` entries to `pruned` when `pruned is not None`.
   - On `dry_run=False`, pass `removed=removed_gitignores` to `migrate_local_lanes_to_untracked`, stage each tracked removal via `git_run(repo_root, ["rm", "--cached", "--quiet", "--ignore-unmatch", "--", stale_rel])`, and append `f"{stale_rel} [{how}]"` (`"git rm"` when tracked, `"rm"` otherwise) to `pruned` when `pruned is not None`.
   - In `print_summary`, when `plan.prune` is `False` and `pruned` is non-empty, print `Removed (legacy per-lane .gitignore):` and each formatted entry after `Pruned: disabled by --no-prune`.
3. **`tests/test_install_gitignore_deletions.py` (E-03):**
   - Add core-tier behavioral regression tests verifying commit-enabled install (both fresh and pre-installed fixtures), commit-declined/disabled install (default and `--no-prune`, plus `use_git=False`), idempotent rerun, direct `migrate_local_lanes_to_untracked` + `--dry-run`, and untracked stale `.gitignore` removal.
4. **Validation and commit (E-04):**
   - Run targeted tests, bare `python3 -m pytest`, `aw check`, `aw check meta`, `aw attention --check`, and `aw sanitize --agent`; verify `git diff --stat`; and commit path-scoped with `aw commit 75buc-tex18`.

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Only `agent_workflows/engine.py` and `tests/test_install_gitignore_deletions.py` are modified or added. `agent_workflows/cli.py` requires no edits because `_install_one_impl` already forwards `result["pruned"]` from `engine.install_into_repo` to both `engine.print_summary` and `engine.prompt_and_run_commit`, and `normalize-lanes` continues to work unchanged with the optional `removed` parameter.
- Under-scope: none. All four required changes and all four acceptance criteria of backlog item `86xok-kab66` map directly to `E-01` through `E-04` and `V-01` through `V-04`.

## Required tests / validation

1. Run targeted installer and lane-migration tests (with `-m ""` so `tests/test_install_report_truth.py` and `tests/test_cli.py`, which are marked `slow`, execute rather than being deselected by `pyproject.toml` `addopts`) with `aw test 75buc-tex18 -- python3 -m pytest -m "" tests/test_install_gitignore_deletions.py tests/test_engine_restored_behavior.py tests/test_install_commit.py tests/test_install_report_truth.py tests/test_cli.py tests/test_companion_containment_and_storage.py tests/test_home_isolation.py`.
2. Run the full repository test suite with `aw test 75buc-tex18 -- python3 -m pytest` (bare invocation; no `-n0`, no extra `-q`, no `-p no:randomly`).
3. Run `aw check`, `aw check meta`, `aw attention --check`, and `aw sanitize --agent`.
4. Verify `git diff --stat` matches the two declared `scope_paths`.

## Spec / documentation sync

- Not applicable: no repository specification or user documentation requires updates. The defect is an internal omission in `agent_workflows/engine.py` where `aw install` violated the existing installer guarantee that no unreported or uncommitted changes remain after a sync commit.

## Open questions

No open questions. Every required change and acceptance criterion in backlog item `86xok-kab66` is unambiguous, and the application programming interface (API) compatibility and wiring choices are settled by existing `agent_workflows/engine.py` and `agent_workflows/cli.py` conventions documented in `## Project conventions discovered (Step 0)`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_install_gitignore_deletions.py tests/test_engine_restored_behavior.py tests/test_companion_containment_and_storage.py tests/test_home_isolation.py` showing that `agent_workflows/engine.py::migrate_local_lanes_to_untracked` reports removed `.aw/records/prompts/.gitignore` and `.aw/records/comms/.gitignore` paths in `removed` as repository-relative POSIX paths (including when `untracked/` did not pre-exist), respects `dry_run=True` without mutating disk, preserves its `list[str]` return value of renamed lanes, and leaves legacy `.agents/` and external-records behavior intact (via `agent_workflows/engine.py::migrate_local_lanes_to_untracked`, created by `E-01` and exercised by `E-03`).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_install_gitignore_deletions.py tests/test_engine_restored_behavior.py tests/test_companion_containment_and_storage.py tests/test_home_isolation.py
    78 passed in 16.03s
    ```
    `test_migrate_dry_run_reports_without_mutating` drives `engine.migrate_local_lanes_to_untracked(repo, dirs, removed=removed, dry_run=True)` on a repo with no `untracked/` lanes: `removed` equals `[".aw/records/prompts/.gitignore", ".aw/records/comms/.gitignore"]`, the return value is `[".aw/records/prompts/untracked"]`, both files and `local/note.md` stay on disk, and neither `untracked/` nor `.aw/.gitignore` is created. The non-dry-run call removes both files and returns the same renamed list, and the two-argument call returns `[]`. The existing `.agents/` and external-records tests in the other three files pass unchanged. Negative control: all 9 new tests FAIL against the unmodified `6b7861a6f` tree (`9 failed in 4.46s`).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste pytest output from `python3 -m pytest -m "" tests/test_install_gitignore_deletions.py tests/test_install_commit.py tests/test_install_report_truth.py tests/test_cli.py` plus captured command output and `git show --name-status --format= HEAD` / `git status --porcelain` snippets from the behavioral tests demonstrating: (a) commit-enabled `aw install -y` deletes both tracked per-lane `.gitignore` files, includes both deletions in the installer sync commit, lists both files in `print_summary`, and leaves `git status --porcelain` empty; (b) commit-declined `aw install --no-interactive` (both with default pruning and with `--no-prune`) stages both deletions and names both files in `print_summary` and the staged-not-committed report; and (c) rerunning `aw install -y` on the already-migrated repository makes no commit and leaves `git status --porcelain` empty (via `agent_workflows/engine.py::create_setup_artifacts`, `_install_into_repo_impl`, `print_summary`, and `prompt_and_run_commit`, wired by `E-02` and exercised by `E-03`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -m "" tests/test_install_gitignore_deletions.py tests/test_install_commit.py tests/test_install_report_truth.py tests/test_cli.py
    105 passed, 1 xpassed in 22.10s
    ```
    (a) Commit-enabled `aw install --preset private-target --no-interactive -y` on a repo with both tracked lane files (in-process `cli.main`, committed code):
    ```text
    aw install -y exit: 0
      stdout: Pruned (stale framework files):
      stdout: [removed  ] .aw/records/prompts/.gitignore
      stdout: [removed  ] .aw/records/comms/.gitignore
      stdout:   [removed  ] .aw/records/comms/.gitignore
      stdout:   [removed  ] .aw/records/prompts/.gitignore
    $ git show --name-status --format= HEAD | grep records/.*/.gitignore
    D	.aw/records/comms/.gitignore
    D	.aw/records/prompts/.gitignore
    $ git status --porcelain -> ''
    ```
    (b) Commit declined (attended install answering `n` to "Would you like the installer to commit these changes?"; see D-01 for why `--no-interactive` without `-y` cannot reach this path):
    ```text
    declined aw install exit: 0
      stdout: Pruned (stale framework files):
      stdout: [removed  ] .aw/records/prompts/.gitignore
      stdout: [removed  ] .aw/records/comms/.gitignore
      stdout:   [removed  ] .aw/records/comms/.gitignore
      stdout:   [removed  ] .aw/records/prompts/.gitignore
      stdout: Changes are STAGED but NOT committed.
    $ git status --porcelain | grep records/.*/.gitignore
    D  .aw/records/comms/.gitignore
    D  .aw/records/prompts/.gitignore
    declined aw install --no-prune exit: 0
      stdout: Pruned: disabled by --no-prune
      stdout: Removed (legacy per-lane .gitignore):
      stdout: [removed  ] .aw/records/prompts/.gitignore
      stdout: [removed  ] .aw/records/comms/.gitignore
      stdout:   [removed  ] .aw/records/comms/.gitignore
      stdout:   [removed  ] .aw/records/prompts/.gitignore
      stdout: Changes are STAGED but NOT committed.
    $ git status --porcelain | grep records/.*/.gitignore
    D  .aw/records/comms/.gitignore
    D  .aw/records/prompts/.gitignore
    ```
    (c) Rerun on the migrated repo:
    ```text
    rerun aw install -y exit: 0 HEAD unchanged: True status: ''
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste the full pytest pass summary from `python3 -m pytest -v tests/test_install_gitignore_deletions.py` showing every new behavioral test case (commit-enabled fresh and pre-installed fixtures, commit-declined default and `--no-prune`, `use_git=False`, idempotent rerun, `migrate_local_lanes_to_untracked` + `--dry-run`, and untracked stale `.gitignore`) passes with zero failures and zero source-inspection assertions.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v -p no:cacheprovider tests/test_install_gitignore_deletions.py
    tests/test_install_gitignore_deletions.py::test_commit_enabled_install_commits_lane_gitignore_deletions[fresh] PASSED [ 11%]
    tests/test_install_gitignore_deletions.py::test_migrate_dry_run_reports_without_mutating PASSED [ 22%]
    tests/test_install_gitignore_deletions.py::test_rerun_after_migration_makes_no_commit_and_leaves_tree_clean PASSED [ 33%]
    tests/test_install_gitignore_deletions.py::test_summary_names_removed_lane_gitignores_without_git PASSED [ 44%]
    tests/test_install_gitignore_deletions.py::test_declined_commit_stages_and_reports_lane_gitignore_deletions[no-prune] PASSED [ 55%]
    tests/test_install_gitignore_deletions.py::test_untracked_stale_lane_gitignore_is_removed_without_commit_failure PASSED [ 66%]
    tests/test_install_gitignore_deletions.py::test_install_dry_run_previews_lane_gitignore_removals PASSED [ 77%]
    tests/test_install_gitignore_deletions.py::test_commit_enabled_install_commits_lane_gitignore_deletions[installed] PASSED [ 88%]
    tests/test_install_gitignore_deletions.py::test_declined_commit_stages_and_reports_lane_gitignore_deletions[prune] PASSED [100%]
    ============================== 9 passed in 5.78s ===============================
    ```
    The file imports no `inspect` or `ast` and reads no source files; every assertion is on exit codes, captured stdout, the working tree, `git show`, `git ls-files`, and `git status --porcelain`. The `use_git=False` case is `test_summary_names_removed_lane_gitignores_without_git` (target is not a git repo; stdout shows `Git: not a git repo; filesystem only` and lists both removals).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste actual command outputs and exit codes for `aw test 75buc-tex18 -- python3 -m pytest` (bare full suite pass summary), `aw check`, `aw check meta`, `aw attention --check`, `aw sanitize --agent`, `git diff --stat` matching `agent_workflows/engine.py` and `tests/test_install_gitignore_deletions.py`, and the `aw commit 75buc-tex18` commit hash.
  - Observed evidence:
    ```text
    $ aw test 75buc-tex18 -- python3 -m pytest
    aw test: recorded evidence for 75buc-tex18 (exit 0, PASS) bound to tree eca574774cb3; local-forgeable, not a CI-reproduced authority boundary
    (evidence stdout tail) 4726 passed, 1 skipped, 11 warnings in 196.82s (0:03:16)
    $ aw test 75buc-tex18 -- python3 -m pytest -m "" tests/test_install_gitignore_deletions.py tests/test_engine_restored_behavior.py tests/test_install_commit.py tests/test_install_report_truth.py tests/test_cli.py tests/test_companion_containment_and_storage.py tests/test_home_isolation.py
    aw test: recorded evidence for 75buc-tex18 (exit 0, PASS) bound to tree eca574774cb3; local-forgeable, not a CI-reproduced authority boundary
    $ aw check            -> exit=0; errors  0   warnings  0   info  51
    $ aw check meta       -> exit=0; 0 metadata drift findings across 4030 record(s)
    $ aw attention --check -> exit=0; aw attention --check: the view is valid. 3993 items checked, 0 violations.
    $ aw sanitize --agent -> exit=0; {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12169,"findings":0,"evidence":["leak-scan"],"next":null}
    $ git show --stat --format= 312a2156a
     agent_workflows/engine.py                 |  89 +++++++--
     tests/test_install_gitignore_deletions.py | 320 ++++++++++++++++++++++++++++++
     2 files changed, 393 insertions(+), 16 deletions(-)
    $ aw commit 75buc-tex18 -m "install: stage, commit, and report removed per-lane .gitignore files (75buc-tex18)" -- agent_workflows/engine.py tests/test_install_gitignore_deletions.py
    aw commit: committed 2 path(s): 312a2156ae85b86522cde6d5aa240b73ccc11a7e
    ```
    One intermediate `aw check` run printed `errors  1` immediately before the commit; two reruns (human and `--agent`) both reported `errors 0` with `outcome: conforms`, so the error was transient (cause unknown, likely concurrent index activity).
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval:** Execute this plan only after human approval (status `approved` or `auto-approved`).
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/engine.py` and `tests/test_install_gitignore_deletions.py`. Do not expand scope casually; if execution genuinely requires an out-of-scope edit or leaves a declared path unmodified, justify each path via `--scope-reason` or `--scope-ack` at finalization.
3. **Verification honesty:** Every `Observed evidence:` field must contain verbatim pasted command output from real execution in this lane (never paraphrased claims or unrun test results), recorded through `aw test 75buc-tex18 -- <cmd>` where applicable. Every test must verify observable behavior on temporary Git repositories (never `inspect`, `ast`, or source-code scanning).
4. **Commits and push:** Commit only this plan's changed paths through `aw commit 75buc-tex18 -- <paths>`. Never revert, stage, or commit another party's uncommitted changes, and never push without explicit human authorization.
5. **Lifecycle transition:** Every `E-*` item must reach `performed` and every `V-*` item must reach `pass` before finalization. Never move the plan to `executed/` with raw `git mv`. Under a managed runner lane (`aw oc run`, `aw agy run`, `aw codex run`, or `aw kiro run`), leave `aw ipd begin` and `aw ipd finalize 75buc-tex18` to the driver; outside a managed runner lane, run `aw ipd begin 75buc-tex18 --actor <actor>` before editing and `aw ipd finalize 75buc-tex18 --actor <actor> -m "<message>" --apply` after all validation passes.
