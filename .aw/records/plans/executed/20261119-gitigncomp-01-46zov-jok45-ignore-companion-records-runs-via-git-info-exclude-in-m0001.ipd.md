---
id: 46zov-jok45
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/46zov-jok45.jsonl; use `aw show 46zov-jok45`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Ignore companion records/runs via git info/exclude in m0001_metadata_v2._ensure_state_gitignored_via_exclude

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Resolve the git repository root of `agent_workflows/runner_shared.py::integration_lock_path(repo_path)` via `agent_workflows/project_context.py::record_git_root` inside `agent_workflows/migrations/m0001_metadata_v2.py::_ensure_state_gitignored_via_exclude` so `aw migrate metadata --apply` excludes `records/runs/` in `companion_backend` companion repositories via `info/exclude` when unignored.

## Scope

Update `agent_workflows/migrations/m0001_metadata_v2.py::_ensure_state_gitignored_via_exclude` (and its docstring) so `apply=True` resolves the git root of `lock_path` via `agent_workflows/project_context.py::record_git_root(lock_path)` and excludes the relative `lock_path.parent` directory via `<git_common_dir>/info/exclude` when `git check-ignore` reports it unignored; add behavioral tests in `tests/test_m0001_layout_stage.py`; tighten the `companion_backend` `git status` assertion in `tests/test_m0001_any_repo.py::test_ac42_corpus_shapes_end_to_end_migration` by removing `--untracked-files=no`; and add one `- Fixed:` entry in `CHANGELOG.md`. EXCLUDES: modifying `agent_workflows/runner_shared.py::integration_lock_path`, `agent_workflows/project_context.py::record_git_root`, `agent_workflows/migrations/m0001_preflight.py::acquire_apply_integration_lock`, `aw install`, or `.gitignore` templates in tracked repositories.

## Goal

Prevent `aw migrate metadata --apply` (`agent_workflows/migrations/m0001_metadata_v2.py::run(..., apply=True)`) from leaving an untracked `records/runs/` directory in a `companion_backend` companion repository whose `.gitignore` lacks `records/runs/`. Resolve the git root of `lock_path` with `agent_workflows/project_context.py::record_git_root` and exclude its relative runs directory via `<git_common_dir>/info/exclude` when unignored.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Exclude integration lock runs directory in owning git root and verify behavior

- [x] E-01 Before editing any tracked file, save `aw check --agent > .aw/state/46zov-jok45/check-before.jsonl` (`mkdir -p .aw/state/46zov-jok45`). In `agent_workflows/migrations/m0001_metadata_v2.py::_ensure_state_gitignored_via_exclude`, replace the `<repo_path>/.aw/records/runs` containment check under `if apply:` with resolving `lock_git_root = project_context.record_git_root(lock_path)` (`agent_workflows/project_context.py::record_git_root`), computing `rel_runs = lock_path.parent.resolve().relative_to(lock_git_root.resolve()).as_posix()` (guarding `OSError`, `ValueError`, empty string, and `"."`), running `git -C <lock_git_root> check-ignore -q -- <rel_runs>/`, and calling `agent_workflows/migrations/m0001_metadata_v2.py::_append_git_info_exclude(lock_git_root, f"/{rel_runs}/")` when `returncode != 0`. Update the `_ensure_state_gitignored_via_exclude` docstring to describe resolving the integration lock git root rather than only `<repo>/.aw/records/runs`.
  - Depends on: none
  - Expected outcome: `agent_workflows/migrations/m0001_metadata_v2.py::_ensure_state_gitignored_via_exclude(..., apply=True)` excludes `/.aw/records/runs/` on repository-backed checkouts, excludes `/records/runs/` on unignored `companion_backend` companion repositories, preserves `.gitignore` overrides, and is a clean no-op when `lock_git_root` is `None` (`home` backend).
  - Execution state: performed

- [x] E-02 Add behavioral fixture tests in `tests/test_m0001_layout_stage.py` using isolated `tmp_path` git repositories (with zero source-code inspection via `inspect`, `ast`, or regex) to verify: (a) on `companion_backend` with no `.gitignore` entry for `records/runs/`, dry-run (`m0001_metadata_v2.run(..., apply=False)`) does not modify `<companion_common_dir>/info/exclude`, whereas `m0001_metadata_v2.run(..., apply=True)` writes `/records/runs/` to `<companion_common_dir>/info/exclude`, `git -C companion check-ignore -q -- records/runs/` exits `0`, `git -C companion status --porcelain` is empty, and repeated `_ensure_state_gitignored_via_exclude(..., apply=True)` calls do not duplicate `/records/runs/`; (b) when a committed `companion/.gitignore` already ignores `records/runs/`, `<companion_common_dir>/info/exclude` is not modified (byte-identical or still absent) and `git -C companion status --porcelain` is empty; (c) on a `repository`-backed checkout lacking `.aw/.gitignore` (`no_sidecar`), `/.aw/records/runs/` is still written to `<repo_common_dir>/info/exclude`; and (d) on a `home` backend (`agent_workflows/project_context.py::record_git_root(lock_path) is None`), `m0001_metadata_v2.run(..., apply=True)` succeeds without writing any `runs/` lock-directory entry to `<repo_common_dir>/info/exclude` (noting that `/.aw/state/` may still be written for `journal_dir` when the target repository lacks `.aw/.gitignore`).
  - Depends on: E-01
  - Expected outcome: All new and existing behavioral tests in `tests/test_m0001_layout_stage.py` pass under `python3 -m pytest`.
  - Execution state: performed

- [x] E-03 Update `tests/test_m0001_any_repo.py::test_ac42_corpus_shapes_end_to_end_migration` so the `shape == "companion_backend"` check asserts `_git(companion_dir, "status", "--porcelain").stdout.strip() == ""` without `--untracked-files=no`, confirming that `aw migrate metadata --apply` leaves zero untracked `records/runs/` files in the companion repository.
  - Depends on: E-01
  - Expected outcome: All parameterized `CORPUS_SHAPES` cases in `tests/test_m0001_any_repo.py::test_ac42_corpus_shapes_end_to_end_migration` (including `companion_backend`) pass with clean untracked `git status` on `companion_dir`.
  - Execution state: performed

- [x] E-04 Add one `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` (with no em or en dashes): `aw migrate metadata --apply` now detects the git repository that holds the integration lock and excludes its relative `runs/` directory via `info/exclude` when unignored, so companion record repositories without a `.gitignore` entry do not retain an untracked `records/runs/` directory. Run `python3 -m pytest tests/test_m0001_layout_stage.py tests/test_m0001_any_repo.py tests/test_m0001_preflight.py`, `aw suite`, `make typecheck`, `aw check --agent` (diffed by `(location, rule)` against `.aw/state/46zov-jok45/check-before.jsonl` with zero added error or warning pairs), `aw ipd lint --phase pre-transition --agent` on this plan, and `aw sanitize --agent`; commit only the modified `Scope-Paths` via `aw commit 46zov-jok45 -- <paths>`. Never push.
  - Depends on: E-02, E-03
  - Expected outcome: All targeted and full-core tests, `make typecheck`, `aw check --agent`, `aw ipd lint --phase pre-transition --agent`, and `aw sanitize --agent` pass with zero regressions, and one path-scoped commit is recorded.
  - Execution state: performed

Add further leaves as `- [ ] E-NEW <action>` and run `aw ipd sync` to assign ids.

## Project conventions discovered (Step 0)

- `agent_workflows/migrations/m0001_metadata_v2.py::run` calls `_ensure_state_gitignored_via_exclude(repo_path, journal_dir, apply=apply)` after step-1 preflight and step-2 sidecar checks clear, immediately before `_make_rebound_manager` and `m0001_preflight.acquire_apply_integration_lock(repo_path, apply=apply, ...)`.
- `agent_workflows/migrations/m0001_metadata_v2.py::_ensure_state_gitignored_via_exclude` currently handles `journal_dir` under `<repo_path>/.aw/state` unconditionally and, when `apply=True`, resolves `lock_path = runner_shared.integration_lock_path(repo_path)` but checks only whether `lock_path` lies under `repo_path / ".aw" / "records" / "runs"`.
- `agent_workflows/runner_shared.py::integration_lock_path` returns `state_root(runs_repo_root(Path(repo))) / INTEGRATION_LOCK_FILENAME`, where `runner_shared.state_root` resolves `<records_root>/runs`. On a `companion_backend` repository, `lock_path` is `<companion>/records/runs/integration.lock`, which lies outside `repo_path / ".aw" / "records" / "runs"`.
- `agent_workflows/project_context.py::record_git_root` resolves `Path(path).resolve()` (which works even when `lock_path` and `lock_path.parent` do not yet exist on disk) and returns the nearest ancestor directory containing `.git`, or `None` when the path is outside any git repository (such as the `home` backend under `AW_HOME`).
- `agent_workflows/migrations/m0001_metadata_v2.py::_append_git_info_exclude` resolves `<git_common_dir>` via `ipd_lifecycle.checkout_git_common_dir(repo_path)`, creates `info/exclude` if missing, and idempotently appends the pattern if none of the normalized stripped/bare forms already appear in `info/exclude`.
- `tests/migration_corpus.py::companion_backend` creates `target` and `companion` git repositories without a `.gitignore` entry for `records/runs/` in `companion`. Because `_ensure_state_gitignored_via_exclude` skipped `companion/records/runs`, `tests/test_m0001_any_repo.py::test_ac42_corpus_shapes_end_to_end_migration` previously passed `--untracked-files=no` to `_git(companion_dir, "status", ...)` on `companion_backend`.
- `AGENTS.md` forbids code-pinning tests (`inspect`, `ast`, regex, or source substring assertions) and forbids em or en dashes in user-facing prose (`CHANGELOG.md`).

## Findings

| Id | Finding | Evidence |
| --- | --- | --- |
| F-01 | `_ensure_state_gitignored_via_exclude` checks only `<repo_path>/.aw/records/runs` when `apply=True`. | `agent_workflows/migrations/m0001_metadata_v2.py::_ensure_state_gitignored_via_exclude` tests `within_repo_runs` against `repo_path / ".aw" / "records" / "runs"`, so external companion `lock_path` values (`<companion>/records/runs/integration.lock`) always skip `git check-ignore` and `_append_git_info_exclude`. |
| F-02 | Acquiring the apply-time integration lock creates `companion/records/runs/` as an untracked directory when `companion/.gitignore` lacks `records/runs/`. | `agent_workflows/migrations/m0001_preflight.py::acquire_apply_integration_lock` acquires `agent_workflows/runner_shared.py::integration_lock_path(repo_path)`, creating `<companion>/records/runs/integration.lock`, and `tests/test_m0001_any_repo.py::test_ac42_corpus_shapes_end_to_end_migration` previously suppressed untracked files via `--untracked-files=no` when checking `companion_dir`. |
| F-03 | `agent_workflows/project_context.py::record_git_root(lock_path)` handles repository, companion, linked worktree, and home backends uniformly. | `agent_workflows/project_context.py::record_git_root` returns `<repo>` for `repository` backend, `<companion>` for `companion` backend, and `None` for `home` backend (`AW_HOME`), and `agent_workflows/ipd_lifecycle.py::checkout_git_common_dir(lock_git_root)` resolves the owning common git directory for `info/exclude`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["apply=True in _ensure_state_gitignored_via_exclude"] --> B["Resolve lock_path = runner_shared.integration_lock_path(repo_path)"]
    B --> C["Resolve lock_git_root = project_context.record_git_root(lock_path)"]
    C --> D{"lock_git_root is not None?"}
    D -->|No: home or non-git backend| Z["Skip info/exclude update"]
    D -->|Yes| E["Compute rel_runs = lock_path.parent relative to lock_git_root (guard OSError/ValueError)"]
    E --> F{"rel_runs non-empty and not '.'?"}
    F -->|No| Z
    F -->|Yes| G["Run git -C lock_git_root check-ignore -q -- rel_runs/"]
    G --> H{"returncode != 0 (unignored)?"}
    H -->|No: already ignored| Z
    H -->|Yes| I["Call _append_git_info_exclude(lock_git_root, /rel_runs/)"]
```

1. **Exclude lock runs directory in its owning git root (`E-01`)**: Update `agent_workflows/migrations/m0001_metadata_v2.py::_ensure_state_gitignored_via_exclude` (and its docstring) so `apply=True` resolves `lock_git_root = project_context.record_git_root(lock_path)` (`agent_workflows/project_context.py::record_git_root`), computes `rel_runs` from `lock_path.parent.resolve()` relative to `lock_git_root.resolve()`, runs `git -C <lock_git_root> check-ignore -q -- <rel_runs>/`, and calls `agent_workflows/migrations/m0001_metadata_v2.py::_append_git_info_exclude(lock_git_root, f"/{rel_runs}/")` when unignored.
2. **Add behavioral backend, dry-run, and idempotency tests (`E-02`)**: Add tests in `tests/test_m0001_layout_stage.py` covering `companion_backend` dry-run (`apply=False` leaves `info/exclude` untouched) and `apply=True` without `.gitignore` (including idempotency), `companion_backend` with committed `.gitignore` already ignoring `records/runs/`, `repository` backend non-regression (`/.aw/records/runs/`), and `home` backend (`record_git_root(lock_path) is None`, verifying no `runs/` exclude entry is written).
3. **Verify clean untracked status in AC-42 companion corpus (`E-03`)**: Remove `--untracked-files=no` from the `companion_dir` `git status` assertion in `tests/test_m0001_any_repo.py::test_ac42_corpus_shapes_end_to_end_migration`.
4. **Update `CHANGELOG.md` and run gates (`E-04`)**: Add one user-facing `- Fixed:` line in `CHANGELOG.md` (no em or en dashes), run targeted pytest suites, `aw suite`, `make typecheck`, `aw check --agent`, `aw ipd lint --phase pre-transition --agent`, and `aw sanitize --agent`, and commit via `aw commit 46zov-jok45`.

## Deferred / out of scope (with reason)

- Modifying `aw install` or `tests/migration_corpus.py::companion_backend` to write `.gitignore` entries in companion repositories: backlog `73juf-yun82` specifically requires handling unignored companion `records/runs/` via `info/exclude` inside `agent_workflows/migrations/m0001_metadata_v2.py::_ensure_state_gitignored_via_exclude`, without creating or modifying tracked `.gitignore` files during migration.
  - Carrier-Declined: Intentionally out of scope; modifying tracked `.gitignore` files violates `m0001`'s `info/exclude` contract for unignored state/runs directories.
- Changing `agent_workflows/runner_shared.py::integration_lock_path` or `agent_workflows/project_context.py::record_git_root`: both primitives already return the expected paths and require no behavior change.
  - Carrier-Declined: Intentionally out of scope; existing path and git-root resolution primitives already provide the contract needed by `_ensure_state_gitignored_via_exclude`.

## Scope check

- Over-scope: none. Only `agent_workflows/migrations/m0001_metadata_v2.py`, `tests/test_m0001_layout_stage.py`, `tests/test_m0001_any_repo.py`, `CHANGELOG.md`, and this plan are modified.
- Under-scope: none. Resolving `lock_git_root` via `agent_workflows/project_context.py::record_git_root(lock_path)` covers `companion_backend` companion repositories, custom companion subpaths, `repository` backends (main checkouts and linked worktrees), and `home` backends without changing caller signatures.

## Required tests / validation

- Targeted suite: `python3 -m pytest tests/test_m0001_layout_stage.py tests/test_m0001_any_repo.py tests/test_m0001_preflight.py`
- Full core suite: `aw suite`
- Static type check: `make typecheck`
- Repo integrity check: `aw check --agent` compared by `(location, rule)` against `.aw/state/46zov-jok45/check-before.jsonl`
- Plan lint and leak check: `aw ipd lint --phase pre-transition --agent` on this plan and `aw sanitize --agent`

## Spec / documentation sync

- Aligns `agent_workflows/migrations/m0001_metadata_v2.py::_ensure_state_gitignored_via_exclude` with artifact metadata store spec `45xew-rij49` (`.aw/records/specs/approved/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`) Section `5.2a` (generic any-repository migration), `AC-18` (companion and home external records roots), and `AC-42` (end-to-end migration across all corpus shapes, exercised by `E-03`). User-facing note: one `- Fixed:` bullet in `CHANGELOG.md` (`E-04`).

## Open questions

None. Backlog item `73juf-yun82` specifies the exact behavior change (`agent_workflows/project_context.py::record_git_root(lock_path)` and excluding its relative path via `info/exclude` when unignored inside `agent_workflows/migrations/m0001_metadata_v2.py::_ensure_state_gitignored_via_exclude`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/migrations/m0001_metadata_v2.py` showing the updated `_ensure_state_gitignored_via_exclude` implementation (using `project_context.record_git_root(lock_path)`, computing `rel_runs`, running `git -C <lock_git_root> check-ignore -q -- <rel_runs>/`, and calling `_append_git_info_exclude(lock_git_root, f"/{rel_runs}/")`) and updated docstring.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/migrations/m0001_metadata_v2.py b/agent_workflows/migrations/m0001_metadata_v2.py
    index 44375b9f4..f9da862e7 100644
    --- a/agent_workflows/migrations/m0001_metadata_v2.py
    +++ b/agent_workflows/migrations/m0001_metadata_v2.py
    @@ -579,15 +579,18 @@ def _append_git_info_exclude(repo_path: Path, pattern: str) -> None:
     def _ensure_state_gitignored_via_exclude(
         repo_path: Path, journal_dir: Path, *, apply: bool = False
     ) -> None:
    -    """Ensure ``.aw/state/`` (and apply-time ``.aw/records/runs/``) are gitignored via ``info/exclude``.
    +    """Ensure ``.aw/state/`` and the apply-time integration lock runs directory are ignored via ``info/exclude``.

         On ``.agents/``-only repositories, ``<repo>/.aw/.gitignore`` does not exist during dry run
         or after stage-one rollback. When ``journal_dir`` lives under ``<repo>/.aw/state`` and
         ``git check-ignore`` reports it is not ignored, idempotently append ``/.aw/state/`` to
         ``<git_common_dir>/info/exclude`` without creating an untracked ``.aw/.gitignore``.
    -    Likewise, when ``apply=True`` acquires the integration lock inside ``<repo>/.aw/records/runs``
    -    on a repository lacking ``.aw/.gitignore`` (e.g. ``no_sidecar``), keep ``/.aw/records/runs/``
    -    out of ``git status``.
    +    When ``apply=True``, resolve the git repository root that owns the integration lock via
    +    ``project_context.record_git_root(lock_path)`` (covering repository-backed checkouts and
    +    external companion record repositories, and skipping non-git backends such as ``home``).
    +    If ``git check-ignore`` reports that the lock parent directory is not ignored in that
    +    repository, idempotently append ``/<rel_runs>/`` to its ``<git_common_dir>/info/exclude``
    +    so acquiring the lock leaves no untracked ``runs/`` directory in ``git status``.
         """
         aw_state = repo_path / ".aw" / "state"
         try:
    @@ -609,29 +612,32 @@ def _ensure_state_gitignored_via_exclude(
             from agent_workflows import runner_shared

             lock_path = runner_shared.integration_lock_path(repo_path)
    -        runs_dir = repo_path / ".aw" / "records" / "runs"
    -        try:
    -            l_res = lock_path.resolve()
    -            r_res = runs_dir.resolve()
    -            within_repo_runs = l_res == r_res or r_res in l_res.parents
    -        except OSError:
    -            within_repo_runs = False
    -        if within_repo_runs:
    -            ign_runs = subprocess.run(
    -                [
    -                    "git",
    -                    "-C",
    -                    str(repo_path),
    -                    "check-ignore",
    -                    "-q",
    -                    "--",
    -                    ".aw/records/runs/",
    -                ],
    -                capture_output=True,
    -                check=False,
    -            )
    -            if ign_runs.returncode != 0:
    -                _append_git_info_exclude(repo_path, "/.aw/records/runs/")
    +        lock_git_root = project_context.record_git_root(lock_path)
    +        if lock_git_root is not None:
    +            try:
    +                rel_runs = (
    +                    lock_path.parent.resolve()
    +                    .relative_to(lock_git_root.resolve())
    +                    .as_posix()
    +                )
    +            except (OSError, ValueError):
    +                rel_runs = ""
    +            if rel_runs and rel_runs != ".":
    +                ign_runs = subprocess.run(
    +                    [
    +                        "git",
    +                        "-C",
    +                        str(lock_git_root),
    +                        "check-ignore",
    +                        "-q",
    +                        "--",
    +                        f"{rel_runs}/",
    +                    ],
    +                    capture_output=True,
    +                    check=False,
    +                )
    +                if ign_runs.returncode != 0:
    +                    _append_git_info_exclude(lock_git_root, f"/{rel_runs}/")
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `python3 -m pytest -v tests/test_m0001_layout_stage.py` output showing the new `companion_backend` (dry-run non-mutation, unignored apply, already-ignored `.gitignore` preservation, idempotency), `repository`-backend non-regression, and `home`-backend (no `runs/` exclude entry) test node ids PASSED with zero failures, plus `rg -n "^(import|from) (inspect|ast)\b" tests/test_m0001_layout_stage.py` exiting `1` (no code-pinning imports).
  - Observed evidence:
    ```text
    $ python3 -m pytest -vv --no-header tests/test_m0001_layout_stage.py
    6 workers [16 items]
    [gw4] [  6%] PASSED tests/test_m0001_layout_stage.py::test_stage1_embedded_apply_backfill_false_and_snapshot_rollback
    [gw1] [ 12%] PASSED tests/test_m0001_layout_stage.py::test_home_backend_apply_skips_runs_info_exclude_entry
    [gw0] [ 18%] PASSED tests/test_m0001_layout_stage.py::test_no_sidecar_skip_notice_and_apply_without_force
    [gw3] [ 25%] PASSED tests/test_m0001_layout_stage.py::test_m0001_stage2_failure_rollback_restores_workflow_artifacts_and_prunes_aw_dir
    [gw4] [ 31%] PASSED tests/test_m0001_layout_stage.py::test_companion_backend_external_records_root_in_place_migration_and_query
    [gw0] [ 37%] PASSED tests/test_m0001_layout_stage.py::test_repository_backend_without_aw_gitignore_excludes_runs_via_info_exclude
    [gw2] [ 43%] PASSED tests/test_m0001_layout_stage.py::test_legacy_agents_cli_fault_injection_stage2_failure_rollback
    [gw1] [ 50%] PASSED tests/test_m0001_layout_stage.py::test_companion_backend_info_exclude_dry_run_apply_and_idempotency
    [gw1] [ 56%] PASSED tests/test_m0001_layout_stage.py::test_stage1_embedded_preserves_configured_companion_backend
    [gw4] [ 62%] PASSED tests/test_m0001_layout_stage.py::test_home_backend_external_records_root_in_place_migration_and_query
    [gw0] [ 68%] PASSED tests/test_m0001_layout_stage.py::test_companion_backend_preserves_existing_gitignore_without_editing_info_exclude
    [gw5] [ 75%] PASSED tests/test_m0001_layout_stage.py::test_legacy_agents_two_stage_dry_run_id_stability_apply_and_skills_preserved
    [gw5] [ 81%] PASSED tests/test_m0001_layout_stage.py::test_stage1_embedded_plan_backend_selection_and_scratch_projection
    [gw2] [ 87%] PASSED tests/test_m0001_layout_stage.py::test_m0001_two_stage_routes_legacy_workflow_artifacts_untracked_and_validates_attention
    [gw3] [ 93%] PASSED tests/test_m0001_layout_stage.py::test_two_stage_interrupt_mid_apply_and_resume_matches_uninterrupted
    [gw3] [100%] PASSED tests/test_m0001_layout_stage.py::test_mixed_layout_two_stage_dry_run_apply_and_cli_stage2_failure_rollback
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 16 passed in 4.79s ==============================

    $ rg -n "^(import|from) (inspect|ast)\b" tests/test_m0001_layout_stage.py; echo "rg_exit=$?"
    rg_exit=1
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_m0001_any_repo.py` output showing all parameterized `CORPUS_SHAPES` cases of `test_ac42_corpus_shapes_end_to_end_migration` PASSED (including `companion_backend`) and the `git diff tests/test_m0001_any_repo.py` hunk removing `--untracked-files=no` from the `companion_dir` `git status` assertion.
  - Observed evidence:
    ```text
    $ python3 -m pytest -vv --no-header tests/test_m0001_any_repo.py
    6 workers [5 items]
    [gw5] [ 20%] PASSED tests/test_m0001_any_repo.py::test_ac42_corpus_shapes_end_to_end_migration[no_sidecar]
    [gw1] [ 40%] PASSED tests/test_m0001_any_repo.py::test_ac42_corpus_shapes_end_to_end_migration[idless_prose]
    [gw3] [ 60%] PASSED tests/test_m0001_any_repo.py::test_ac42_corpus_shapes_end_to_end_migration[mixed_layout]
    [gw2] [ 80%] PASSED tests/test_m0001_any_repo.py::test_ac42_corpus_shapes_end_to_end_migration[companion_backend]
    [gw4] [100%] PASSED tests/test_m0001_any_repo.py::test_ac42_corpus_shapes_end_to_end_migration[legacy_agents_layout]
    NOTE: 1 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 5 passed in 4.98s ===============================
    ```
    ```diff
    diff --git a/tests/test_m0001_any_repo.py b/tests/test_m0001_any_repo.py
    index 003be8267..f22664963 100644
    --- a/tests/test_m0001_any_repo.py
    +++ b/tests/test_m0001_any_repo.py
    @@ -320,12 +320,7 @@ def test_ac42_corpus_shapes_end_to_end_migration(

         if shape == "companion_backend":
             companion_dir = repo.parent / "companion"
    -        assert (
    -            _git(
    -                companion_dir, "status", "--untracked-files=no", "--porcelain"
    -            ).stdout.strip()
    -            == ""
    -        )
    +        assert _git(companion_dir, "status", "--porcelain").stdout.strip() == ""
             assert not (repo / ".aw" / "records").exists()
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the `CHANGELOG.md` diff hunk (confirming no em or en dashes), `python3 -m pytest tests/test_m0001_layout_stage.py tests/test_m0001_any_repo.py tests/test_m0001_preflight.py` output, `aw suite` core tier summary, `make typecheck` output (zero added errors), the `(location, rule)` diff of `aw check --agent` against `.aw/state/46zov-jok45/check-before.jsonl` (zero added errors or warnings), `aw ipd lint --phase pre-transition --agent` output on this plan, `aw sanitize --agent` output (`outcome: "clean"`), and `aw commit 46zov-jok45` output.
  - Observed evidence:
    ```diff
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index c403158d6..91fcda94b 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,7 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Fixed: `aw migrate metadata --apply` now detects the git repository that holds the integration lock and excludes its relative `runs/` directory via `info/exclude` when unignored, so companion record repositories without a `.gitignore` entry do not retain an untracked `records/runs/` directory.
     - Fixed: `artifact_meta.check_freshness` now skips `README.md` (via `layout.RECORD_SCAN_SKIP_NAMES`) in the `records_root` walk so repository and migrated `README.md` files are not indexed as id-less artifacts.
    ```
    ```text
    $ python3 -m pytest tests/test_m0001_layout_stage.py tests/test_m0001_any_repo.py tests/test_m0001_preflight.py
    ..................................                                       [100%]
    NOTE: 1 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    34 passed in 7.61s

    $ aw suite
    3080 passed, 1 skipped, 11 warnings in 139.52s (0:02:19)

    $ make typecheck
    python3 -m mypy agent_workflows
    agent_workflows/cli.py:1142: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    Success: no issues found in 234 source files

    $ aw check --agent (diffed by (location, rule) against .aw/state/46zov-jok45/check-before.jsonl)
    before_findings_by_severity: {'error': 67, 'warning': 2, 'info': 94}
    after_findings_by_severity: {'error': 67, 'warning': 2, 'info': 94}
    added_pairs: 0 []
    removed_pairs: 0 []

    $ aw ipd lint --phase pre-transition --agent .aw/records/plans/pending/20261119-gitigncomp-01-46zov-jok45-ignore-companion-records-runs-via-git-info-exclude-in-m0001.ipd.md
    {"schema":"aw.agent/v1","kind":"result","cmd":"ipd lint","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":2,"findings_by_severity":{"error":0,"warning":0,"info":2},"evidence":["plans-lint"],"diagnostics":[{"location":".aw/records/plans/pending/20261119-gitigncomp-01-46zov-jok45-ignore-companion-records-runs-via-git-info-exclude-in-m0001.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261119-gitigncomp-01-46zov-jok45-ignore-companion-records-runs-via-git-info-exclude-in-m0001.ipd.md","rule":"IPD-C802"}],"next":null}

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11193,"findings":0,"evidence":["leak-scan"],"next":null}

    $ aw commit 46zov-jok45 -m "46zov-jok45: ignore integration lock runs dir in owning git root via info/exclude" -- agent_workflows/migrations/m0001_metadata_v2.py tests/test_m0001_layout_stage.py tests/test_m0001_any_repo.py CHANGELOG.md
    aw commit: committed 4 path(s): f3e07f81f4e1f7dec457140090d987d0b17f32de
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

- **Preconditions**: Execute only after human approval (`- Status: approved`) and with all blocking open questions resolved (none currently open).
- **Scope fence**: Intended edits are declared in `- Scope-Paths:`. Do not stop over a scope variance; if execution requires editing an undeclared path or leaving a declared path unmodified, complete the work and supply `--scope-reason` per out-of-scope path or `--scope-ack` per unmodified path at finalization.
- **Honesty rule**: You MUST paste the actual runner output for every test, lint, typecheck, and verification claim in `Observed evidence:`. Never claim a check passed without running it.
- **Shared-checkout safety and commit**: Never revert, stage, commit, discard, reformat, or clean up another party's uncommitted changes or untracked files. Verify staged paths and commit only files modified for this plan through `aw commit 46zov-jok45 -- <paths>` (never `git add -A`, `git commit -a`, or `--no-verify`, and never push without explicit human direction).
- **Lifecycle transition**: When dispatched by `aw oc run` or `aw agy run`, leave terminal finalization to the runner; when executed directly by hand, run `aw ipd finalize 46zov-jok45` after all `E-*` items are `performed` and all `V-*` items are `pass` (never hand-roll `git mv` to `executed/`). After finalization and verification, close backlog item `73juf-yun82` via `aw backlog set done 73juf-yun82 --carrier-evidence ...` as a separate post-finalization step (outside this plan's `- Scope-Paths:`).
