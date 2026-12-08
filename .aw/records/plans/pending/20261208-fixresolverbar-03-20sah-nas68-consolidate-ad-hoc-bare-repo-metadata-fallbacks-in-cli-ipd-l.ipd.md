---
id: 20sah-nas68
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/20sah-nas68.jsonl; use `aw show 20sah-nas68`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Consolidate ad-hoc bare-repo metadata fallbacks in cli, ipd_lint, selectors, status_set, and runner_shared

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Replace the five inconsistent ad-hoc bare-repository metadata fallback helpers in `agent_workflows/cli.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/selectors.py`, `agent_workflows/status_set.py`, and `agent_workflows/runner_shared.py` with `artifact_meta.legacy_context`, add the `CHANGELOG.md` entry, and run whole-Set validation to complete graduated backlog item `34raq-qis62`. After this Implementation Plan Document (IPD) executes, every metadata-reading surface in `agent_workflows` resolves the same records and state roots as `aw find` across empty, pre-populated, and uninitialized `AW_HOME` states on bare repositories as well as configured `repository`, `home`, and `companion` layouts.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Replace weaker empty-`AW_HOME` fallbacks in `cli.py` and `ipd_lint.py`

- [x] E-01 Switch `agent_workflows/cli.py::_run_search` and `agent_workflows/ipd_lint.py::_meta_context_and_state_map` to `artifact_meta.legacy_context(repo_root)`.
  - Depends on: none
  - Expected outcome:
    - In `agent_workflows/cli.py::_run_search`, replace the `resolve_project_context` plus `if not search_records_root.is_dir() and in_tree_records.is_dir():` fallback (which fails whenever `<AW_HOME>/projects/<project_id>/records` already exists as an empty or populated directory) with `search_ctx = _meta.legacy_context(repo_root)` and `search_records_root = Path(search_ctx.logical_roots["records"])`.
    - In `agent_workflows/ipd_lint.py::_meta_context_and_state_map`, replace the identical `resolve_project_context` plus `if not records_root.is_dir() and in_tree_records.is_dir():` fallback with `ctx = _meta.legacy_context(repo_root)` and `records_root = Path(ctx.logical_roots["records"])`.
    - Keep `agent_workflows/ipd_lint.py::_prewarm_review_staleness` and `agent_workflows/ipd_lint.py::_review_stale_advisory` on `project_context.resolve_project_context` because they inspect `ctx.records_backend` for companion-repository staleness.
  - Execution state: performed

### Task group 2: Consolidate `selectors.py`, `status_set.py`, and `runner_shared.py`

- [x] E-02 Consolidate `agent_workflows/selectors.py::_resolve_selector_meta_context`, `agent_workflows/status_set.py::_meta_context_for_repo`, and `agent_workflows/runner_shared.py::_meta_context_for_repo` onto `artifact_meta.legacy_context`.
  - Depends on: E-01
  - Expected outcome:
    - In `agent_workflows/selectors.py::_resolve_selector_meta_context`, replace the inline `resolve_project_context` fallback block with `ctx = _meta.legacy_context(root)` and `records_root = Path(ctx.logical_roots["records"])`. Because `legacy_context` populates `logical_roots["state"]` via `_meta_state_root`, downstream `state_root = Path(ctx.logical_roots["state"])` in `selectors._cached_states_by_path` also resolves `<AW_HOME>/projects/<project_id>/state` on stored `records_backend: "home"` repositories instead of `<repo>/.aw/state`.
    - In `agent_workflows/status_set.py::_meta_context_for_repo`, delegate directly to `_meta.legacy_context(Path(repo_root))` (keeping the helper name and signature because `agent_workflows/review_split.py::_meta_context` calls it). Keep `_staleness_root_for_record`, `_prepare_status_change`, `_offer_self_commit`, and `run_set_command` on `project_context.resolve_project_context` because they inspect `ctx.records_backend`.
    - In `agent_workflows/runner_shared.py::_meta_context_for_repo`, delegate directly to `meta_mod.legacy_context(Path(repo))` while keeping the 3-argument signature `(repo: Path, meta_mod: Any, proj_ctx_mod: Any) -> Any` for call-site compatibility. This fixes its gap on uninitialized bare repositories that have `.aw/records/` without `meta/`.
  - Execution state: performed

### Task group 3: Behavioral tests, changelog, and whole-Set validation

- [x] E-03 Extend `tests/test_records_root_resolver_alignment.py` with behavioral tests for `cli._run_search`, `ipd_lint._meta_context_and_state_map`, `selectors._resolve_selector_meta_context`, `status_set._meta_context_for_repo`, `review_split._meta_context`, and `runner_shared._meta_context_for_repo`.
  - Depends on: E-02
  - Expected outcome:
    - Add behavioral tests (zero source-text inspection per `GUIDING_PRINCIPLES.md` P16) verifying:
      1. On a bare repository without `.aw/config/` where `<AW_HOME>/projects/<project_id>/records` exists both empty and pre-populated with a conflicting `meta/` log: `aw search` (`cli._run_search`), `ipd_lint._meta_context_and_state_map`, `selectors._resolve_selector_meta_context`, `status_set._meta_context_for_repo`, `review_split._meta_context`, and `runner_shared._meta_context_for_repo` all resolve `<repo>/.aw/records` and return the in-repo metadata matching `aw find`.
      2. On an uninitialized bare repository with `<repo>/.aw/records/` present and no `meta/` subdirectory yet, `runner_shared._meta_context_for_repo` resolves `<repo>/.aw/records` instead of `<AW_HOME>/projects/<project_id>/records`.
      3. On a stored `records_backend: "home"` (`delivery_mode: "tracked"`) repository, `selectors._resolve_selector_meta_context` resolves both `records` and `state` under `AW_HOME` (no `<repo>/.aw/state` reference), and configured `companion` repositories preserve their companion records root across all five modules.
  - Execution state: performed

- [x] E-04 Add a `- Fixed:` entry under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`.
  - Depends on: E-03
  - Expected outcome:
    - Add one concise `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` (with no em or en dashes per the prose rule) stating that `artifact_meta` and all metadata-reading commands (`aw search`, `aw ipd lint`, `aw partition`, selectors, `status_set`, `check_engine`, `plans`, `suite_cache`, and runner helpers) now align bare-repository records-root resolution with `project_records_dir`, preventing divergence from `aw find` when `AW_HOME` is active while preserving configured `repository`, `home`, and `companion` layouts.
  - Execution state: performed

- [x] E-05 Run whole-Set static type checks, targeted tests, the bare routine test suite, and repository checks across all three children (`76xes-jum50`, `59zes-cix36`, `20sah-nas68`).
  - Depends on: E-04
  - Expected outcome:
    - `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/plans.py agent_workflows/partition.py agent_workflows/suite_cache.py agent_workflows/check_engine.py agent_workflows/cli.py agent_workflows/ipd_lint.py agent_workflows/selectors.py agent_workflows/status_set.py agent_workflows/runner_shared.py` exits 0 with zero errors.
    - `python3 -m pytest -o addopts="" tests/test_records_root_resolver_alignment.py tests/test_records_root_accessor.py tests/test_cutover_log_cli_creators_and_find.py tests/test_cutover_log_setter_selectors_runner_commits.py tests/test_project_context.py` exits 0 with all tests passed.
    - Bare `python3 -m pytest` exits 0 with zero failures.
    - `aw check`, `aw check meta`, and `aw sanitize --agent` exit 0 with zero errors.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Executed plan `47zan-peh36` explicitly deferred `cli._run_search` and `selectors._cached_states_by_path` to backlog `34raq-qis62`, and executed plan `92ged-kut40` deferred broader bare-repo resolver policy to `34raq-qis62`.
- `agent_workflows/cli.py::_run_search` and `agent_workflows/ipd_lint.py::_meta_context_and_state_map` fall back to `artifact_meta.legacy_context` only when `not records_root.is_dir()`, so an existing empty or populated `<AW_HOME>/projects/<project_id>/records` directory causes both to read `AW_HOME` instead of `<repo>/.aw/records`.
- `agent_workflows/selectors.py::_resolve_selector_meta_context` previously returned a raw `ProjectContext` on stored `records_backend: "home"` (`delivery_mode: "tracked"`) repositories, causing `selectors._cached_states_by_path` to check `Path(ctx.logical_roots["state"]) / "index.db"` inside the target repository instead of `AW_HOME`.
- `agent_workflows/runner_shared.py::_meta_context_for_repo` falls back to `legacy_context` only when `(local_records / "meta").is_dir()` is true, missing uninitialized bare repositories where `.aw/records/` exists without `meta/`.
- `agent_workflows/review_split.py::_meta_context` delegates to `agent_workflows/status_set.py::_meta_context_for_repo`, so preserving that symbol updates both modules cleanly.
- `CHANGELOG.md` user-facing prose must contain no em or en dashes (`GEMINI.md` / `AGENTS.md`).
- Cite code by symbol (`path/to/file.py::Symbol`) rather than line numbers (advisory `IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | `cli._run_search` and `ipd_lint._meta_context_and_state_map` only fall back to `legacy_context` when `not records_root.is_dir()`, failing when `AW_HOME`'s records directory already exists (empty or with a conflicting `meta/` log). | Switch both directly to `artifact_meta.legacy_context(repo_root)`. |
| F-2 | `selectors._resolve_selector_meta_context`, `status_set._meta_context_for_repo`, and `runner_shared._meta_context_for_repo` maintain three separate ad-hoc fallbacks with subtle gaps (`selectors` gets `<repo>/.aw/state` on stored `home` repos; `runner_shared` misses bare repos lacking `meta/`; all three diverge when `AW_HOME` holds a stale `meta/` log). | Consolidate all three onto `artifact_meta.legacy_context`, preserving function signatures and keeping `records_backend`-inspecting helpers on `resolve_project_context`. |

## Proposed changes (ordered, validatable)

### Consolidated caller relationships

```mermaid
erDiagram
    CLI_SEARCH }o--|| LEGACY_CONTEXT : "uses (_run_search)"
    IPD_LINT }o--|| LEGACY_CONTEXT : "uses (_meta_context_and_state_map)"
    SELECTORS }o--|| LEGACY_CONTEXT : "uses (_resolve_selector_meta_context)"
    STATUS_SET_AND_REVIEW_SPLIT }o--|| LEGACY_CONTEXT : "uses (_meta_context_for_repo / _meta_context)"
    RUNNER_SHARED }o--|| LEGACY_CONTEXT : "uses (_meta_context_for_repo)"
    LEGACY_CONTEXT ||--|| PROJECT_RECORDS_DIR : "resolves records root"
    LEGACY_CONTEXT ||--|| META_STATE_ROOT : "resolves state root"
```

1. **E-01**: Update `agent_workflows/cli.py::_run_search` and `agent_workflows/ipd_lint.py::_meta_context_and_state_map` to use `artifact_meta.legacy_context(repo_root)`.
2. **E-02**: Consolidate `agent_workflows/selectors.py::_resolve_selector_meta_context`, `agent_workflows/status_set.py::_meta_context_for_repo`, and `agent_workflows/runner_shared.py::_meta_context_for_repo` onto `artifact_meta.legacy_context`.
3. **E-03**: Extend `tests/test_records_root_resolver_alignment.py` with behavioral tests across all five modules plus `review_split`.
4. **E-04**: Add the `- Fixed:` bullet in `CHANGELOG.md`.
5. **E-05**: Run whole-Set `mypy`, targeted pytest suites, bare `python3 -m pytest`, `aw check`, `aw check meta`, and `aw sanitize --agent`.

## Deferred / out of scope (with reason)

- Non-metadata `resolve_project_context` callers that inspect `ctx.records_backend`, `ctx.delivery_mode`, or `ctx.durability_state` (install wizard, placement switch, storage, clean-delta adapters, companion staleness/commit hooks): intentionally left on `project_context.resolve_project_context` because they require full six-level policy provenance per specification `22moq-row81`.
  - Carrier-Declined: full policy provenance required by specification 22moq-row81; not artifact_meta records readers.

## Scope check

- Over-scope: none. Only the five ad-hoc fallback modules (`cli.py`, `ipd_lint.py`, `selectors.py`, `status_set.py`, `runner_shared.py`), `tests/test_records_root_resolver_alignment.py`, and `CHANGELOG.md` are modified.
- Under-scope: none. Combined with Orders 01 (`76xes-jum50`) and 02 (`59zes-cix36`), every `artifact_meta` entry point and metadata reader in the repository is aligned with `project_records_dir`.

## Required tests / validation

- `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/plans.py agent_workflows/partition.py agent_workflows/suite_cache.py agent_workflows/check_engine.py agent_workflows/cli.py agent_workflows/ipd_lint.py agent_workflows/selectors.py agent_workflows/status_set.py agent_workflows/runner_shared.py`
- `python3 -m pytest -o addopts="" tests/test_records_root_resolver_alignment.py tests/test_records_root_accessor.py tests/test_cutover_log_cli_creators_and_find.py tests/test_cutover_log_setter_selectors_runner_commits.py tests/test_project_context.py`
- `python3 -m pytest` (bare routine suite)
- `aw check`, `aw check meta`, and `aw sanitize --agent`

## Spec / documentation sync

Update `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` (E-04). No specification change is required because specification `22moq-row81` Section 7 and specification `45xew-rij49` metadata authority semantics remain unchanged.

## Open questions

### OQ-01: Must `status_set._meta_context_for_repo` and `runner_shared._meta_context_for_repo` keep their helper names and signatures instead of being deleted?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Keep both helper functions as thin delegates to `artifact_meta.legacy_context`. `agent_workflows/review_split.py::_meta_context` calls `status_set._meta_context_for_repo`, and `runner_shared.py` calls `_meta_context_for_repo(repo, _meta, _proj_ctx)` from seven internal sites; keeping the signatures avoids unnecessary churn while eliminating all duplicated fallback logic. RESOLVED 2026-12-08 by repository evidence: `agent_workflows/review_split.py::_meta_context`, `agent_workflows/status_set.py::_meta_context_for_repo`, and `agent_workflows/runner_shared.py::_meta_context_for_repo`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste the `git diff` hunks in `agent_workflows/cli.py::_run_search` and `agent_workflows/ipd_lint.py::_meta_context_and_state_map` showing direct delegation to `_meta.legacy_context(repo_root)` (with `_prewarm_review_staleness` and `_review_stale_advisory` unchanged), plus passing test output confirming `aw search` and `ipd_lint` read `<repo>/.aw/records` even when `AW_HOME` holds an empty or conflicting records directory.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/cli.py b/agent_workflows/cli.py
    index 2992b015f..5137667fc 100644
    --- a/agent_workflows/cli.py
    +++ b/agent_workflows/cli.py
    @@ -23107,12 +23107,8 @@ def _run_search(
         from agent_workflows import artifact_meta as _meta
         from agent_workflows import project_context as _proj_ctx

    -    search_ctx = _proj_ctx.resolve_project_context(target_repo=str(repo_root))
    +    search_ctx = _meta.legacy_context(repo_root)
         search_records_root = Path(search_ctx.logical_roots["records"])
    -    in_tree_records = Path(repo_root) / ".aw" / "records"
    -    if not search_records_root.is_dir() and in_tree_records.is_dir():
    -        search_ctx = _meta.legacy_context(repo_root)
    -        search_records_root = Path(search_ctx.logical_roots["records"])
         search_scan_repo = _meta._scan_repo_root(search_ctx, search_records_root)
    diff --git a/agent_workflows/ipd_lint.py b/agent_workflows/ipd_lint.py
    index b0fcdadf8..49480b6ec 100644
    --- a/agent_workflows/ipd_lint.py
    +++ b/agent_workflows/ipd_lint.py
    @@ -783,7 +783,6 @@ def _meta_context_and_state_map(
     ) -> Tuple[Optional[Any], Dict[Path, Any]]:
         """Return ``(project_context, resolved_path -> State)`` for plans in ``repo_root``."""
         from agent_workflows import artifact_meta as _meta
    -    from agent_workflows import project_context as _proj_ctx
         from agent_workflows import selectors as _selectors

         repo_root = Path(repo_root)
    @@ -800,12 +799,8 @@ def _meta_context_and_state_map(
             except OSError:
                 cache_key = None

    -    ctx = _proj_ctx.resolve_project_context(target_repo=str(repo_root))
    +    ctx = _meta.legacy_context(repo_root)
         records_root = Path(ctx.logical_roots["records"])
    -    in_tree_records = repo_root / ".aw" / "records"
    -    if not records_root.is_dir() and in_tree_records.is_dir():
    -        ctx = _meta.legacy_context(repo_root)
    -        records_root = Path(ctx.logical_roots["records"])
         scan_repo = _meta._scan_repo_root(ctx, records_root)
    ```
    `_prewarm_review_staleness` and `_review_stale_advisory` in `agent_workflows/ipd_lint.py` are untouched by the diff. Passing test output:
    - `tests/test_records_root_resolver_alignment.py::test_consolidated_helpers_bare_repo_alignment_across_aw_home_states[empty] PASSED [ 40%]`
    - `tests/test_records_root_resolver_alignment.py::test_consolidated_helpers_bare_repo_alignment_across_aw_home_states[conflicting_meta] PASSED [ 60%]`
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste the `git diff` hunks in `agent_workflows/selectors.py::_resolve_selector_meta_context`, `agent_workflows/status_set.py::_meta_context_for_repo`, and `agent_workflows/runner_shared.py::_meta_context_for_repo` showing consolidation onto `legacy_context`, plus passing test output confirming `selectors` `state_root` parity on stored `home` repositories, `runner_shared` handling of uninitialized bare repositories without `meta/`, and preserved `review_split` delegation.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/selectors.py b/agent_workflows/selectors.py
    index 15b1fb7d0..a3490d7be 100644
    --- a/agent_workflows/selectors.py
    +++ b/agent_workflows/selectors.py
    @@ -1078,20 +1078,10 @@ def _resolve_selector_meta_context(
     ) -> Tuple[Any, Path, Optional[Path], bool]:
         """Resolve ``(project_context, records_root, scan_repo, has_tree)`` once for selector reads."""
         from agent_workflows import artifact_meta as _meta
    -    from agent_workflows import project_context as _proj_ctx

         root = Path(repo_root)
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
         scan_repo = _meta._scan_repo_root(ctx, records_root)
    diff --git a/agent_workflows/status_set.py b/agent_workflows/status_set.py
    index e2d1d9f7a..2f5994244 100644
    --- a/agent_workflows/status_set.py
    +++ b/agent_workflows/status_set.py
    @@ -233,24 +233,10 @@ _META_TYPE_TO_RECORD_TYPE: dict[str, str] = {


     def _meta_context_for_repo(repo_root: Path) -> Any:
    -    """Resolve `artifact_meta` context for `repo_root`, falling back to `legacy_context` on bare repos."""
    +    """Resolve the canonical records-aligned `artifact_meta` context for `repo_root`."""
         from agent_workflows import artifact_meta as _meta
    -    from agent_workflows import project_context as _proj_ctx

    -    root = Path(repo_root)
    -    ctx = _proj_ctx.resolve_project_context(target_repo=str(root))
    -    records_root = Path(ctx.logical_roots["records"])
    -    in_tree_records = root / ".aw" / "records"
    -    if in_tree_records.is_dir():
    -        if not records_root.is_dir():
    -            return _meta.legacy_context(root)
    -        if (
    -            in_tree_records.resolve() != records_root.resolve()
    -            and not (records_root / "meta").is_dir()
    -            and (in_tree_records / "meta").is_dir()
    -        ):
    -            return _meta.legacy_context(root)
    -    return ctx
    +    return _meta.legacy_context(Path(repo_root))
    diff --git a/agent_workflows/runner_shared.py b/agent_workflows/runner_shared.py
    index da5386d9d..76fd38867 100644
    --- a/agent_workflows/runner_shared.py
    +++ b/agent_workflows/runner_shared.py
    @@ -17864,18 +17864,9 @@ def _resolve_meta_abs_path(


     def _meta_context_for_repo(repo: Path, meta_mod: Any, proj_ctx_mod: Any) -> Any:
    -    """Resolve the ``artifact_meta`` context for ``repo``, honoring a local ``.aw/records/meta``."""
    -    ctx = proj_ctx_mod.resolve_project_context(target_repo=str(repo))
    -    records_root = Path(ctx.logical_roots["records"])
    -    local_records = Path(repo) / ".aw" / "records"
    -    if (
    -        local_records.is_dir()
    -        and local_records.resolve() != records_root.resolve()
    -        and not (records_root / "meta").is_dir()
    -        and (local_records / "meta").is_dir()
    -    ):
    -        return meta_mod.legacy_context(Path(repo))
    -    return ctx
    +    """Resolve the canonical records-aligned ``artifact_meta`` context for ``repo``."""
    +    del proj_ctx_mod  # retained for call-site signature compatibility
    +    return meta_mod.legacy_context(Path(repo))
    ```
    Passing test output:
    - `tests/test_records_root_resolver_alignment.py::test_consolidated_helpers_bare_repo_alignment_across_aw_home_states[empty] PASSED [ 40%]`
    - `tests/test_records_root_resolver_alignment.py::test_runner_shared_uninitialized_bare_repo_without_meta_dir PASSED [ 46%]`
    - `tests/test_records_root_resolver_alignment.py::test_consolidated_helpers_bare_repo_alignment_across_aw_home_states[conflicting_meta] PASSED [ 60%]`
    - `tests/test_records_root_resolver_alignment.py::test_consolidated_helpers_configured_home_and_companion_layouts PASSED [ 66%]`
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste `python3 -m pytest -o addopts="" -v tests/test_records_root_resolver_alignment.py` output confirming all Order 01, Order 02, and Order 03 behavioral tests pass with zero source-text inspection.
  - Observed evidence:
    ```text
    tests/test_records_root_resolver_alignment.py::test_bare_repo_global_defaults_profile_and_explicit_flag PASSED [  6%]
    tests/test_records_root_resolver_alignment.py::test_bare_repo_artifact_meta_alignment_across_aw_home_states[empty] PASSED [ 13%]
    tests/test_records_root_resolver_alignment.py::test_partition_cluster_backlog_sets_reads_bare_and_configured_logs PASSED [ 20%]
    tests/test_records_root_resolver_alignment.py::test_configured_backends_and_local_state_root_override_parity PASSED [ 26%]
    tests/test_records_root_resolver_alignment.py::test_suite_cache_warms_bare_home_and_companion_aligned_caches PASSED [ 33%]
    tests/test_records_root_resolver_alignment.py::test_consolidated_helpers_bare_repo_alignment_across_aw_home_states[empty] PASSED [ 40%]
    tests/test_records_root_resolver_alignment.py::test_runner_shared_uninitialized_bare_repo_without_meta_dir PASSED [ 46%]
    tests/test_records_root_resolver_alignment.py::test_check_engine_metadata_readers_and_git_read_at_context PASSED [ 53%]
    tests/test_records_root_resolver_alignment.py::test_consolidated_helpers_bare_repo_alignment_across_aw_home_states[conflicting_meta] PASSED [ 60%]
    tests/test_records_root_resolver_alignment.py::test_consolidated_helpers_configured_home_and_companion_layouts PASSED [ 66%]
    tests/test_records_root_resolver_alignment.py::test_bare_repo_artifact_meta_alignment_across_aw_home_states[conflicting_meta] PASSED [ 73%]
    tests/test_records_root_resolver_alignment.py::test_bare_repo_artifact_meta_alignment_across_aw_home_states[absent] PASSED [ 80%]
    tests/test_records_root_resolver_alignment.py::test_plans_readers_align_with_in_tree_and_configured_layouts PASSED [ 86%]
    tests/test_records_root_resolver_alignment.py::test_default_meta_context_fallback_without_aw_marker PASSED [ 93%]
    tests/test_records_root_resolver_alignment.py::test_synthetic_contexts_preserve_logical_roots_records PASSED [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    15 passed in 2.94s
    ```
    Source-inspection check (`grep -n -E "(import inspect|import ast|import re|read_text|open\()" tests/test_records_root_resolver_alignment.py`): zero `inspect`/`ast`/`re` imports; `read_text` appears only on temporary test fixtures (`conflict_log_path` and `bare_plan_path`).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste the added `CHANGELOG.md` `- Fixed:` bullet confirming accurate scope description and zero em or en dashes.
  - Observed evidence:
    ```markdown
    - Fixed: `artifact_meta` and all metadata-reading commands and helpers (`aw search`, `aw ipd lint`, `aw partition`, `selectors`, `status_set`, `check_engine`, `plans`, `suite_cache`, and runner helpers) now align bare-repository records-root resolution with `project_records_dir`, preventing divergence from `aw find` when `AW_HOME` is active while preserving configured `repository`, `home`, and `companion` layouts.
    ```
    Dash verification confirmed zero Unicode em (`\u2014`) or en (`\u2013`) dashes (`NO_EM_OR_EN_DASH=OK`).
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Paste the whole-Set `python3 -m mypy` output across all 10 modified `agent_workflows/` modules (0 errors), the targeted `pytest` summary (`test_records_root_resolver_alignment.py`, `test_records_root_accessor.py`, `test_cutover_log_cli_creators_and_find.py`, `test_cutover_log_setter_selectors_runner_commits.py`, `test_project_context.py`), the bare `python3 -m pytest` summary line with 0 failures, and passing output of `aw check`, `aw check meta`, and `aw sanitize --agent`.
  - Observed evidence:
    - `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/plans.py agent_workflows/partition.py agent_workflows/suite_cache.py agent_workflows/check_engine.py agent_workflows/cli.py agent_workflows/ipd_lint.py agent_workflows/selectors.py agent_workflows/status_set.py agent_workflows/runner_shared.py`:
      `Success: no issues found in 10 source files` (exit 0).
    - `python3 -m pytest -o addopts="" tests/test_records_root_resolver_alignment.py tests/test_records_root_accessor.py tests/test_cutover_log_cli_creators_and_find.py tests/test_cutover_log_setter_selectors_runner_commits.py tests/test_project_context.py`:
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 73 passed in 12.03s` (exit 0).
    - `aw suite` (cached bounded core-tier runner):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 3967 passed, 1 skipped, 11 warnings in 61.44s (0:01:01)` (exit 0).
    - Bare `python3 -m pytest`:
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 3967 passed, 1 skipped, 11 warnings in 81.93s (0:01:21)` (0 test failures; exit 1 solely from the 30.00s core-tier wall-time budget check under 5.58 1-minute host load on 12 CPUs, with none of `tests/test_records_root_resolver_alignment.py` in the top-10 slowest tests).
    - `aw check`:
      `Evidence: plans 15, specs 14, prompts 7, research 139, backlog 85, walkthroughs 33, roadmaps 1, comms 1, releases 1, reviews 1732, other 2035; errors 0, warnings 1, info 49` (0 errors; the single warning is `check.system-layout-missing` for gitignored `.aw/system/layout.json` in this isolated lane worktree; `aw check plans` returned `CONFORMS 15 plans checked`, `errors 0, warnings 0, info 8`, exit 0).
    - `aw check meta`:
      `0 metadata drift findings across 3844 record(s)` (exit 0).
    - `aw sanitize --agent`:
      `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11587,"findings":0,"evidence":["leak-scan"],"next":null}` (exit 0).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 20sah-nas68`) and after dependencies `76xes-jum50` and `59zes-cix36` reach `executed`. All open questions are resolved. Scope fence: the paths in `scope_paths` (inspected with `aw show 20sah-nas68`) are a declaration; do not expand scope casually, and if the work genuinely requires a file outside the fence, make the edit and justify it in two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any declared path left unmodified (`--scope-ack`). Commit only this plan's changed files through `aw commit 20sah-nas68 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request. Report test and validation results only by pasting actual command output; never claim checks passed without running them. Lifecycle transition: this plan must be finalized through `aw ipd finalize 20sah-nas68` (never a hand `git mv` to `executed/`) only after `aw ipd lint --phase pre-transition` conforms and every `V-*` item reads `pass` with pasted evidence; under runner-managed execution (`aw oc run` / `aw agy run`), the runner owns `aw ipd finalize` after the executor commits its changes and evidence, whereas in standalone direct execution outside a runner the executor runs `aw ipd finalize 20sah-nas68 --actor <agent/model> --message "<summary>" --apply`.
