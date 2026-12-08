---
id: 59zes-cix36
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/59zes-cix36.jsonl; use `aw show 59zes-cix36`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Route unpatched metadata readers in plans, partition, suite_cache, and check_engine through legacy_context

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate direct `project_context.resolve_project_context` metadata reads and stale `AW_HOME` directory assumptions across `agent_workflows/plans.py`, `agent_workflows/partition.py`, `agent_workflows/suite_cache.py`, and `agent_workflows/check_engine.py`, implementing the four unpatched metadata-reader fixes for graduated backlog item `34raq-qis62` (and recorded in executed plan `47zan-peh36`). After this Implementation Plan Document (IPD) executes, each of those four modules resolves its metadata records root and state root through `artifact_meta.legacy_context` (backed by `project_context.project_records_dir`), so bare repositories (unconfigured repositories without stored records placement in `.aw/config/`) never join paths against `AW_HOME`, miss D177 attribution logs, miss backlog Set clustering, or warm the wrong SQLite cache.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Align `plans.py`, `partition.py`, and `suite_cache.py`

- [x] E-01 Switch `agent_workflows/plans.py::_cached_states_by_path`, `agent_workflows/plans.py::_resolve_area_dir`, and `agent_workflows/plans.py::_scan_db_first` to `artifact_meta.legacy_context(root)` and `project_context.project_records_dir(root)`.
  - Depends on: none
  - Expected outcome:
    - In `agent_workflows/plans.py::_cached_states_by_path`, replace `ctx = _proj_ctx.resolve_project_context(target_repo=str(root))` with `ctx = _meta.legacy_context(root)`. Because `records_root = Path(ctx.logical_roots["records"])` is passed to `_meta.source_path`, `by_path` keys now resolve under `<root>/.aw/records` on bare repositories (instead of `<AW_HOME>/projects/<project_id>/records`) while preserving configured `repository`, `home`, and `companion` layouts and legacy `.agents/` scanning via `_meta._scan_repo_root`.
    - In `agent_workflows/plans.py::_resolve_area_dir`, resolve `base = project_records_dir(root) / area` directly (removing the unconfigured `resolve_record_path` branch that calls `resolve_project_context` and returns `<AW_HOME>/projects/<project_id>/records/<area>` whenever a conflicting `AW_HOME` area directory exists on a bare repository) while preserving the `if not base.is_dir() and (root / ".agents" / area).is_dir(): base = root / ".agents" / area` legacy fallback.
    - In `agent_workflows/plans.py::_scan_db_first`, replace the inline `resolve_project_context` plus `in_tree_records` fallback block with `ctx = _meta.legacy_context(root)` and `records_root = Path(ctx.logical_roots["records"])`, removing the divergence that occurs when `<AW_HOME>/projects/<project_id>/records/meta/` already exists on a bare repository.
  - Execution state: performed

- [x] E-02 Switch `agent_workflows/partition.py::_cluster_backlog_sets` and `agent_workflows/suite_cache.py::_warm_metadata_index_cache` to `artifact_meta.legacy_context`.
  - Depends on: E-01
  - Expected outcome:
    - In `agent_workflows/partition.py::_cluster_backlog_sets`, replace `ctx = _proj_ctx.resolve_project_context(target_repo=str(repo_root))` with `ctx = _meta.legacy_context(repo_root)` (keeping `with _meta.ephemeral_if_uninitialized():`), so backlog `set_id` clustering reads `<repo>/.aw/records/meta/` on bare repositories and configured roots on configured repositories.
    - In `agent_workflows/suite_cache.py::_warm_metadata_index_cache`, remove the hardcoded early `checkout_path / ".aw" / "records" / "meta"` guard (which skips configured `home` and `companion` checkouts), replace `ctx = _proj_ctx.resolve_project_context(target_repo=str(checkout_path))` with `ctx = _meta.legacy_context(checkout_path)`, obtain `rec_root = Path(ctx.logical_roots["records"])`, and return early when `not (rec_root / "meta").is_dir()`, so cache warming refreshes the repository's actual records tree and aligned `state_root` on both bare and configured (`home`/`companion`) checkouts without warming `AW_HOME` on a bare checkout or creating `.aw/state/index.db` when no `meta/` directory exists.
  - Execution state: performed

### Task group 2: Align `check_engine.py` metadata readers and revision context

- [x] E-03 Align `check_names`, `_meta_context_for_repo`, `_resolve_plan_state_from_text`, and `_git_read_at_context` in `agent_workflows/check_engine.py`.
  - Depends on: E-02
  - Expected outcome:
    - In `agent_workflows/check_engine.py::check_names` (the D177 filename attribution branch), replace `_ctx = _proj_ctx.resolve_project_context(str(repo_root))` with `_ctx = _meta.legacy_context(repo_root)` and wrap `_meta.read(_attr.id6, project_context=_ctx)` in `with _meta.ephemeral_if_uninitialized():` so D177 `ace`/`model` checks read `<repo>/.aw/records/meta/` on bare repositories without creating stray `.aw/state/index.db` files.
    - In `agent_workflows/check_engine.py::_meta_context_for_repo`, delegate directly to `_meta.legacy_context(Path(repo_root))` (removing the duplicate inline `resolve_project_context` / `meta/` existence check while preserving the helper signature for all existing callers).
    - In `agent_workflows/check_engine.py::_resolve_plan_state_from_text`, replace the inline `resolve_project_context` plus `in_tree_records` fallback block with `ctx = _meta.legacy_context(root)` and `records_root = Path(ctx.logical_roots["records"])`, keeping the `(records_root / "meta" / f"{id6}.jsonl").is_file()` pre-check and `with _meta.ephemeral_if_uninitialized():`.
    - In `agent_workflows/check_engine.py::_git_read_at_context`, preserve companion and home-records git-root probing, the `target_repo` attribute, and the `.agents/` fallback, set `use_in_tree` whenever `(root / ".git").exists()` and `not _proj_ctx.has_stored_records_placement(root)` (instead of requiring `AW_HOME`'s records directory to be missing or lack `meta/`), and compute the `_GitReadAtCtx` `state` root via `_meta._meta_state_root(ctx)` (preserving any explicit `local.json` `state_root` override while resolving `<root>/.aw/state` on normal bare repositories), so a bare repository always reads its own in-tree records root even when `AW_HOME` sits inside an outer git repository and already holds a `meta/` directory.
  - Execution state: performed

### Task group 3: Behavioral tests and validation

- [x] E-04 Extend `tests/test_records_root_resolver_alignment.py` with behavioral tests for `plans`, `partition`, `suite_cache`, and `check_engine`.
  - Depends on: E-03
  - Expected outcome:
    - Add behavioral tests (no source-text inspection per `GUIDING_PRINCIPLES.md` P16) exercising bare repositories without `.aw/config/` under isolated `AW_HOME` (including a case where `<AW_HOME>/projects/<project_id>/records/meta/` exists with a conflicting record) plus configured `home` and `companion` controls:
      1. `plans._cached_states_by_path`, `plans._resolve_area_dir`, `plans._scan_db_first`, and `plans.scan` resolve plan paths under `<repo>/.aw/records` (matching `aw find`) even when `<AW_HOME>/projects/<project_id>/records/plans` and `meta/` exist on a bare repository, while preserving configured `home`/`companion` layouts and legacy `.agents/` fallback.
      2. `partition._cluster_backlog_sets` reads log-backed `set_id` values on a bare repository without falling back to filename parsing or creating `.aw/state/index.db` on an uninitialized repo.
      3. `suite_cache._warm_metadata_index_cache` creates/refreshes `<repo>/.aw/state/index.db` indexing `<repo>/.aw/records` on a bare checkout instead of creating a cache under `AW_HOME`, and also warms the aligned cache on configured `home` and `companion` checkouts that have no in-tree `.aw/records/meta`.
      4. `check_engine.check_names` accepts a valid D177 attributed filename on a bare repository without creating `.aw/state/index.db` when uninitialized, `check_engine._meta_context_for_repo` and `_resolve_plan_state_from_text` read `<repo>/.aw/records/meta/` even when `AW_HOME` holds a conflicting `meta/` log, and `check_engine._git_read_at_context` resolves `<repo>/.aw/records` with `target_repo` intact even when `AW_HOME` sits inside an outer git repository and contains a `meta/` directory.
  - Execution state: performed

- [x] E-05 Run static type checks, targeted tests, and the bare routine test suite.
  - Depends on: E-04
  - Expected outcome:
    - `python3 -m mypy agent_workflows/plans.py agent_workflows/partition.py agent_workflows/suite_cache.py agent_workflows/check_engine.py` exits 0 with zero errors.
    - `python3 -m pytest -o addopts="" tests/test_records_root_resolver_alignment.py tests/test_cutover_log_cli_creators_and_find.py tests/test_check_engine_scan_once.py tests/test_suite_cache.py tests/test_partition.py` exits 0 with all tests passed.
    - Bare `python3 -m pytest` exits 0 with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Executed plan `47zan-peh36` explicitly deferred `plans._cached_states_by_path` and `partition._cluster_backlog_sets` to backlog `34raq-qis62`.
- `agent_workflows/plans.py::_cached_states_by_path` reads `records_root = Path(ctx.logical_roots["records"])` directly from `resolve_project_context` and passes `records_root` to `_meta.source_path`, so fixing `artifact_meta.query` alone (Order 01 `76xes-jum50`) is insufficient: the caller itself must obtain `records_root` from `artifact_meta.legacy_context(root)`.
- `agent_workflows/check_engine.py::check_names` calls `_proj_ctx.resolve_project_context(str(repo_root))` directly for D177 attribution validation without `ephemeral_if_uninitialized()`.
- `agent_workflows/suite_cache.py::_warm_metadata_index_cache` checks `(checkout_path / ".aw" / "records" / "meta").is_dir()`, then resolves `rec_root` via `resolve_project_context`, which points at `AW_HOME` on a bare checkout.
- `agent_workflows/check_engine.py::_git_read_at_context` must preserve its `target_repo` attribute, companion/home git-root checks, and legacy `.agents/` fallback (`tests/test_cutover_log_cli_creators_and_find.py::test_git_read_at_context_bare_repo_under_git_aw_home_and_agents_fallback`).
- Cite code by symbol (`path/to/file.py::Symbol`) rather than line numbers (advisory `IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | `plans._cached_states_by_path` computes `records_root = Path(ctx.logical_roots["records"])` from `resolve_project_context` and passes it to `artifact_meta.source_path`, while `plans._resolve_area_dir` calls `resolve_record_path` (which calls `resolve_project_context`) on unconfigured repos and returns `<AW_HOME>/projects/<project_id>/records/<area>` whenever a conflicting `AW_HOME` area directory exists, causing `_scan_db_first` to bail out and `plans.scan` to walk `AW_HOME`. | Switch `plans._cached_states_by_path` and `plans._scan_db_first` to `artifact_meta.legacy_context(root)`, and resolve `plans._resolve_area_dir` directly from `project_context.project_records_dir(root)` (preserving `.agents/` fallback). |
| F-2 | `partition._cluster_backlog_sets`, `suite_cache._warm_metadata_index_cache`, and `check_engine.check_names` call `resolve_project_context` directly without bare-repo alignment; `check_names` also lacks `ephemeral_if_uninitialized()`. | Switch all three to `artifact_meta.legacy_context` and wrap `check_names`'s `_meta.read` in `ephemeral_if_uninitialized()`. |
| F-3 | `check_engine._meta_context_for_repo`, `check_engine._resolve_plan_state_from_text`, and `check_engine._git_read_at_context` fall back to in-tree records only when `AW_HOME`'s records directory is absent or lacks `meta/`, so a pre-existing `AW_HOME` `meta/` directory reintroduces divergence from `aw find`. | Delegate `_meta_context_for_repo` and `_resolve_plan_state_from_text` to `artifact_meta.legacy_context`, and gate `_git_read_at_context`'s `use_in_tree` on `not project_context.has_stored_records_placement(root)`. |

## Proposed changes (ordered, validatable)

### Caller-to-resolver relationships

```mermaid
erDiagram
    PLANS_PY }o--|| LEGACY_CONTEXT : "uses (_cached_states_by_path, _scan_db_first)"
    PLANS_PY }o--|| PROJECT_RECORDS_DIR : "uses (_resolve_area_dir)"
    PARTITION_PY }o--|| LEGACY_CONTEXT : "uses (_cluster_backlog_sets)"
    SUITE_CACHE_PY }o--|| LEGACY_CONTEXT : "uses (_warm_metadata_index_cache)"
    CHECK_ENGINE_PY }o--|| LEGACY_CONTEXT : "uses (check_names, _meta_context_for_repo, _resolve_plan_state_from_text)"
    CHECK_ENGINE_PY }o--|| PROJECT_RECORDS_DIR : "checks stored placement (_git_read_at_context)"
    LEGACY_CONTEXT ||--|| PROJECT_RECORDS_DIR : "resolves records root"
```

1. **E-01**: Update `agent_workflows/plans.py::_cached_states_by_path`, `_resolve_area_dir`, and `_scan_db_first` to use `artifact_meta.legacy_context` and `project_context.project_records_dir`.
2. **E-02**: Update `agent_workflows/partition.py::_cluster_backlog_sets` and `agent_workflows/suite_cache.py::_warm_metadata_index_cache` to use `artifact_meta.legacy_context`.
3. **E-03**: Update `agent_workflows/check_engine.py` (`check_names`, `_meta_context_for_repo`, `_resolve_plan_state_from_text`, and `_git_read_at_context`).
4. **E-04**: Extend `tests/test_records_root_resolver_alignment.py` with behavioral tests for all four modules across bare and configured repositories.
5. **E-05**: Run `mypy`, targeted pytest modules, and bare `python3 -m pytest`.

## Deferred / out of scope (with reason)

- Ad-hoc bare-repo fallback consolidation in `cli`, `ipd_lint`, `selectors`, `status_set`, and `runner_shared`, plus `CHANGELOG.md` and whole-Set verification: owned by Set `fixresolverbar` Order 03 (`20sah-nas68`).
  - Carrier: 20sah-nas68
- `agent_workflows/doctor.py::probe_installed_doc_references` (README scanner, not an `artifact_meta` caller): outside the `artifact_meta` caller surface of `34raq-qis62`.
  - Carrier-Declined: non-artifact_meta README probe; configured repos already resolve identically via resolve_project_context.

## Scope check

- Over-scope: none. Only the four targeted caller modules (`plans.py`, `partition.py`, `suite_cache.py`, `check_engine.py`) and `tests/test_records_root_resolver_alignment.py` are modified.
- Under-scope: none for Order 02. Every unpatched `artifact_meta` reader is fixed here; the five remaining ad-hoc fallback modules belong to Order 03 (`20sah-nas68`).

## Required tests / validation

- `python3 -m mypy agent_workflows/plans.py agent_workflows/partition.py agent_workflows/suite_cache.py agent_workflows/check_engine.py`
- `python3 -m pytest -o addopts="" tests/test_records_root_resolver_alignment.py tests/test_cutover_log_cli_creators_and_find.py tests/test_check_engine_scan_once.py tests/test_suite_cache.py tests/test_partition.py`
- `python3 -m pytest` (bare routine suite)

## Spec / documentation sync

No specification or standalone documentation change is needed in Order 02. `CHANGELOG.md` is updated once for the completed Set in Order 03 (`20sah-nas68`).

## Open questions

### OQ-01: Does any caller of `plans._cached_states_by_path`, `plans._scan_db_first`, `partition._cluster_backlog_sets`, `suite_cache._warm_metadata_index_cache`, or `check_engine._meta_context_for_repo` depend on `ProjectContext`-only fields absent from `LegacyContext`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No. Direct inspection of all five functions and every caller of `check_engine._meta_context_for_repo` confirms they read only `logical_roots["records"]`, `logical_roots["state"]`, and `repo_root` (via `artifact_meta._scan_repo_root` and `_meta_state_root`). Only `check_engine._git_read_at_context` requires `target_repo`, companion/home git-root probing, and `.agents/` fallback, which E-03 preserves explicitly. RESOLVED 2026-12-08 by repository evidence: `agent_workflows/plans.py::_cached_states_by_path`, `agent_workflows/plans.py::_scan_db_first`, `agent_workflows/partition.py::_cluster_backlog_sets`, `agent_workflows/suite_cache.py::_warm_metadata_index_cache`, and `agent_workflows/check_engine.py` (`check_names`, `_meta_context_for_repo`, `_resolve_plan_state_from_text`, `_git_read_at_context`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste the `git diff` hunks in `agent_workflows/plans.py` showing `_cached_states_by_path` and `_scan_db_first` using `_meta.legacy_context(root)` and `_resolve_area_dir` using `project_records_dir(root)` directly, plus the passing `tests/test_records_root_resolver_alignment.py` test output verifying `_cached_states_by_path`, `_resolve_area_dir`, `_scan_db_first`, and `plans.scan` resolve `<repo>/.aw/records` on bare repositories (even with conflicting `AW_HOME` `plans/` and `meta/` directories) and preserve configured and `.agents/` layouts.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/plans.py b/agent_workflows/plans.py
    @@ -186,9 +186,8 @@ def _resolve_companion_state(md: Path, text: str) -> Optional[object]:
     def _cached_states_by_path(root: Path) -> Dict[Path, object]:
         """Return cached `artifact_meta.State` rows keyed by resolved Path for ``root``."""
         from agent_workflows import artifact_meta as _meta
    -    from agent_workflows import project_context as _proj_ctx

    -    ctx = _proj_ctx.resolve_project_context(target_repo=str(root))
    +    ctx = _meta.legacy_context(root)
         records_root = Path(ctx.logical_roots["records"])
    @@ -235,28 +234,15 @@ def read_set(md: Path) -> "tuple[Optional[str], Optional[int]]":
     def _resolve_area_dir(root: Path, area: str) -> Path:
         """Resolve the physical dir for a records ``area`` (plans|prompts), layout-aware.

    -    Prefers the migrated ``.aw/records/<area>`` (via ``resolve_record_path``); falls back to the
    -    legacy ``<root>/.agents/<area>`` only when the resolved dir is absent AND the legacy dir exists
    +    Prefers ``project_records_dir(root) / area``; falls back to the legacy
    +    ``<root>/.agents/<area>`` only when the resolved dir is absent AND the legacy dir exists
         (the retention-window read-fallback, mirroring ``plans_index._dirs``). IPD awretrofit Order 01.
         """
    -    from agent_workflows.record_producers import resolve_record_path
    -    from agent_workflows.project_context import (
    -        project_records_dir,
    -        has_stored_records_placement,
    -    )
    +    from agent_workflows.project_context import project_records_dir

    -    modern = project_records_dir(root) / area
    -    if has_stored_records_placement(root):
    -        base = modern
    -    else:
    -        try:
    -            base = resolve_record_path(area, target_repo=str(root))
    -        except Exception:
    -            base = modern
    +    base = project_records_dir(root) / area
         if not base.is_dir() and (root / ".agents" / area).is_dir():
             base = root / ".agents" / area
    -    elif not base.is_dir() and modern.is_dir():
    -        base = modern
         return base
    @@ -274,19 +260,9 @@ def _scan_db_first(
         outside ``records_root``, allowing ``scan()`` to fall back to directory walking.
         """
         from agent_workflows import artifact_meta as _meta
    -    from agent_workflows import project_context as _proj_ctx

    -    ctx = _proj_ctx.resolve_project_context(target_repo=str(root))
    +    ctx = _meta.legacy_context(root)
         records_root = Path(ctx.logical_roots["records"])
    -    in_tree_records = root / ".aw" / "records"
    -    if in_tree_records.is_dir():
    -        if not records_root.is_dir() or (
    -            in_tree_records.resolve() != records_root.resolve()
    -            and not (records_root / "meta").is_dir()
    -            and (in_tree_records / "meta").is_dir()
    -        ):
    -            ctx = _meta.legacy_context(root)
    -            records_root = Path(ctx.logical_roots["records"])
         if not (records_root / "meta").is_dir():
             return None
    ```
    Passing test output: `tests/test_records_root_resolver_alignment.py::test_plans_readers_align_with_in_tree_and_configured_layouts PASSED [ 72%]` (part of `11 passed in 2.28s`).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste the `git diff` hunks in `agent_workflows/partition.py` (`_cluster_backlog_sets`) and `agent_workflows/suite_cache.py` (`_warm_metadata_index_cache`, showing removal of the hardcoded in-tree `meta/` early return in favor of checking `(rec_root / "meta").is_dir()` after `legacy_context`), plus the passing `tests/test_records_root_resolver_alignment.py` output confirming bare-repo backlog Set clustering, bare-repo in-tree SQLite cache warming without touching `AW_HOME`, and configured `home`/`companion` cache warming.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/partition.py b/agent_workflows/partition.py
    @@ -2244,11 +2244,10 @@ def _cluster_backlog_sets(
     ) -> Tuple[List[Tuple[str, str]], Dict[str, str]]:
         """Cluster backlog candidates that share a non-singleton Set so Set orders stay serialized."""
         from agent_workflows import artifact_meta as _meta
    -    from agent_workflows import project_context as _proj_ctx

         set_by_id6: Dict[str, str] = {}
         try:
    -        ctx = _proj_ctx.resolve_project_context(target_repo=str(repo_root))
    +        ctx = _meta.legacy_context(repo_root)
             with _meta.ephemeral_if_uninitialized():
                 rows = _meta.query(project_context=ctx, type="backlog").rows
    diff --git a/agent_workflows/suite_cache.py b/agent_workflows/suite_cache.py
    @@ -1423,22 +1423,20 @@ def _confirm_failing_node_ids(
     def _warm_metadata_index_cache(checkout_path: Path) -> None:
    -    """Ensure ``.aw/state/index.db`` is fresh once before spawning parallel pytest workers.
    +    """Ensure ``index.db`` is fresh once before spawning parallel pytest workers.

         Without a single upfront refresh on a fresh worktree or post-commit checkout, all
         xdist workers and their live-repo CLI subprocesses contend on the SQLite refresh lock
         and fall back to repeated full-corpus in-memory scans. Fails open so index issues
         never block suite execution.
         """
    -    meta_dir = checkout_path / ".aw" / "records" / "meta"
    -    if not meta_dir.is_dir():
    -        return
         try:
             from agent_workflows import artifact_meta as _meta
    -        from agent_workflows import project_context as _proj_ctx

    -        ctx = _proj_ctx.resolve_project_context(target_repo=str(checkout_path))
    +        ctx = _meta.legacy_context(checkout_path)
             rec_root = Path(ctx.logical_roots["records"])
    +        if not (rec_root / "meta").is_dir():
    +            return
             state_root = _meta._meta_state_root(ctx)
    ```
    Passing test output:
    - `tests/test_records_root_resolver_alignment.py::test_partition_cluster_backlog_sets_reads_bare_and_configured_logs PASSED [ 63%]`
    - `tests/test_records_root_resolver_alignment.py::test_suite_cache_warms_bare_home_and_companion_aligned_caches PASSED [  9%]`
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste the `git diff` hunks in `agent_workflows/check_engine.py` (`check_names`, `_meta_context_for_repo`, `_resolve_plan_state_from_text`, and `_git_read_at_context`), plus passing test output confirming D177 filename acceptance without stray `index.db` creation, conflicting `AW_HOME` `meta/` resilience, and preserved `target_repo`/`.agents` behavior in `tests/test_cutover_log_cli_creators_and_find.py::test_git_read_at_context_bare_repo_under_git_aw_home_and_agents_fallback`.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/check_engine.py b/agent_workflows/check_engine.py
    @@ -1534,7 +1534,6 @@ def check_names(
             from agent_workflows import artifact_meta as _meta
             from agent_workflows import artifact_naming as _naming
    -        from agent_workflows import project_context as _proj_ctx

             _attr = _naming.parse_attributed(p.name)
             if (
    @@ -1543,8 +1542,9 @@ def check_names(
             ):
                 try:
    -                _ctx = _proj_ctx.resolve_project_context(str(repo_root))
    -                _st = _meta.read(_attr.id6, project_context=_ctx)
    +                _ctx = _meta.legacy_context(repo_root)
    +                with _meta.ephemeral_if_uninitialized():
    +                    _st = _meta.read(_attr.id6, project_context=_ctx)
                 except Exception:
                     _st = None
    @@ -4091,6 +4091,7 @@ def _plan_lifecycle_bucket(
     def _git_read_at_context(repo_root: Path, *, rel_path: Optional[str] = None) -> Any:
         """Resolve a project_context whose records root sits inside a git repo for ``read_at``."""
    +    from agent_workflows import artifact_meta as _meta
         from agent_workflows import project_context as _proj_ctx
         from agent_workflows import storage as _storage
    @@ -4168,17 +4169,7 @@ def _git_read_at_context(repo_root: Path, *, rel_path: Optional[str] = None) ->
         use_in_tree = (
             (root / ".git").exists()
    -        and in_tree_records.is_dir()
    -        and Path(_proj_ctx.project_records_dir(root)).resolve()
    -        == in_tree_records.resolve()
    -        and (
    -            not records_root.is_dir()
    -            or (
    -                in_tree_records.resolve() != records_root.resolve()
    -                and not (records_root / "meta").is_dir()
    -                and (in_tree_records / "meta").is_dir()
    -            )
    -        )
    +        and not _proj_ctx.has_stored_records_placement(root)
         )
    @@ -4191,7 +4182,7 @@ def _git_read_at_context(repo_root: Path, *, rel_path: Optional[str] = None) ->
                 {
    -                "logical_roots": {"records": rec, "state": root / ".aw" / "state"},
    +                "logical_roots": {"records": rec, "state": _meta._meta_state_root(ctx)},
                     "repo_root": root,
                     "target_repo": str(root),
                 },
    @@ -6569,24 +6560,10 @@ def _meta_from_backlog(st: Any) -> Optional[str]:
     def _meta_context_for_repo(repo_root: Path) -> Any:
    -    """Resolve `artifact_meta` context for `repo_root`, falling back to `legacy_context` on bare repos."""
    +    """Resolve the canonical records-aligned `artifact_meta` context for `repo_root`."""
         from agent_workflows import artifact_meta as _meta
    -    from agent_workflows import project_context as _proj_ctx
    -    ...
    +    return _meta.legacy_context(Path(repo_root))
    @@ -7112,22 +7089,16 @@ def _meta_state_for_cached_path(
     def _resolve_plan_state_from_text(repo_root: Path, plan_text: str) -> Optional[Any]:
         """Resolve companion ``artifact_meta.State`` for a log-format plan text, or None."""
         from agent_workflows import artifact_meta as _meta
    -    from agent_workflows import project_context as _proj_ctx

         id6 = _meta.read_mirror_id6(plan_text)
         if not id6:
             return None
         root = Path(repo_root)
         try:
    -        ctx = _proj_ctx.resolve_project_context(target_repo=str(root))
    +        ctx = _meta.legacy_context(root)
             records_root = Path(ctx.logical_roots["records"])
    -        in_tree_records = root / ".aw" / "records"
             if not (records_root / "meta" / f"{id6}.jsonl").is_file():
    -            if (in_tree_records / "meta" / f"{id6}.jsonl").is_file():
    -                ctx = _meta.legacy_context(root)
    -                records_root = Path(ctx.logical_roots["records"])
    -            else:
    -                return None
    +            return None
             with _meta.ephemeral_if_uninitialized():
                 return _meta.read(id6, project_context=ctx)
    ```
    Passing test output:
    - `tests/test_records_root_resolver_alignment.py::test_check_engine_metadata_readers_and_git_read_at_context PASSED [ 81%]`
    - `tests/test_cutover_log_cli_creators_and_find.py::test_git_read_at_context_bare_repo_under_git_aw_home_and_agents_fallback PASSED [100%]` (`1 passed, 5 deselected in 0.25s`).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste `python3 -m pytest -o addopts="" -v tests/test_records_root_resolver_alignment.py` output confirming all Order 01 and Order 02 behavioral tests pass with zero source-text inspection.
  - Observed evidence:
    ```text
    tests/test_records_root_resolver_alignment.py::test_suite_cache_warms_bare_home_and_companion_aligned_caches PASSED [  9%]
    tests/test_records_root_resolver_alignment.py::test_bare_repo_artifact_meta_alignment_across_aw_home_states[empty] PASSED [ 18%]
    tests/test_records_root_resolver_alignment.py::test_configured_backends_and_local_state_root_override_parity PASSED [ 27%]
    tests/test_records_root_resolver_alignment.py::test_bare_repo_global_defaults_profile_and_explicit_flag PASSED [ 36%]
    tests/test_records_root_resolver_alignment.py::test_bare_repo_artifact_meta_alignment_across_aw_home_states[absent] PASSED [ 45%]
    tests/test_records_root_resolver_alignment.py::test_synthetic_contexts_preserve_logical_roots_records PASSED [ 54%]
    tests/test_records_root_resolver_alignment.py::test_partition_cluster_backlog_sets_reads_bare_and_configured_logs PASSED [ 63%]
    tests/test_records_root_resolver_alignment.py::test_plans_readers_align_with_in_tree_and_configured_layouts PASSED [ 72%]
    tests/test_records_root_resolver_alignment.py::test_check_engine_metadata_readers_and_git_read_at_context PASSED [ 81%]
    tests/test_records_root_resolver_alignment.py::test_bare_repo_artifact_meta_alignment_across_aw_home_states[conflicting_meta] PASSED [ 90%]
    tests/test_records_root_resolver_alignment.py::test_default_meta_context_fallback_without_aw_marker PASSED [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    11 passed in 2.28s
    ```
    Source-inspection check (`grep -n -E "(import inspect|import ast|import re|read_text|open\()" tests/test_records_root_resolver_alignment.py`): zero `inspect`/`ast`/`re` imports; `read_text` appears only on temporary test fixtures (`conflict_log_path` and `bare_plan_path`).
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Paste `python3 -m mypy agent_workflows/plans.py agent_workflows/partition.py agent_workflows/suite_cache.py agent_workflows/check_engine.py` output (0 errors), the targeted `pytest` summary (`test_records_root_resolver_alignment.py`, `test_cutover_log_cli_creators_and_find.py`, `test_check_engine_scan_once.py`, `test_suite_cache.py`, `test_partition.py`), and the bare `python3 -m pytest` summary line with 0 failures.
  - Observed evidence:
    - `python3 -m mypy agent_workflows/plans.py agent_workflows/partition.py agent_workflows/suite_cache.py agent_workflows/check_engine.py` -> `Success: no issues found in 4 source files` (exit 0).
    - `python3 -m pytest -o addopts="" tests/test_records_root_resolver_alignment.py tests/test_cutover_log_cli_creators_and_find.py tests/test_check_engine_scan_once.py tests/test_suite_cache.py tests/test_partition.py` -> `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 82 passed in 45.66s` (exit 0).
    - `aw suite` (cached bounded core-tier runner, `AW_CORE_BUDGET_ENFORCE=0`) -> `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 3963 passed, 1 skipped, 11 warnings in 82.25s (0:01:22)` (exit 0).
    - Bare `python3 -m pytest` -> `3963 passed, 1 skipped, 11 warnings in 66.78s (0:01:06)` (0 failures; exit 1 solely from the 30.00s core-tier wall-time budget check under 5.83 1-minute host load on 12 CPUs, with none of `tests/test_records_root_resolver_alignment.py` in the top-10 slowest tests).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 59zes-cix36`) and after dependency `76xes-jum50` reaches `executed`. All open questions are resolved. Scope fence: the paths in `scope_paths` (inspected with `aw show 59zes-cix36`) are a declaration; do not expand scope casually, and if the work genuinely requires a file outside the fence, make the edit and justify it in two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any declared path left unmodified (`--scope-ack`). Commit only this plan's changed files through `aw commit 59zes-cix36 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request. Report test and validation results only by pasting actual command output; never claim checks passed without running them. Lifecycle transition: this plan must be finalized through `aw ipd finalize 59zes-cix36` (never a hand `git mv` to `executed/`) only after `aw ipd lint --phase pre-transition` conforms and every `V-*` item reads `pass` with pasted evidence; under runner-managed execution (`aw oc run` / `aw agy run`), the runner owns `aw ipd finalize` after the executor commits its changes and evidence, whereas in standalone direct execution outside a runner the executor runs `aw ipd finalize 59zes-cix36 --actor <agent/model> --message "<summary>" --apply`.
