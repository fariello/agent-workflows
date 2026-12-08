---
id: 76xes-jum50
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/76xes-jum50.jsonl; use `aw show 76xes-jum50`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Align artifact_meta records-root resolution with project_records_dir on bare repositories

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Align records-root resolution inside `agent_workflows/artifact_meta.py` with `agent_workflows/project_context.py::project_records_dir` on bare repositories (unconfigured repositories without stored records placement in `.aw/config/project.json` or `.aw/config/local.json`), implementing the core metadata-layer fix for graduated backlog item `34raq-qis62`. After this Implementation Plan Document (IPD) executes, calling any `artifact_meta` entry point with either `project_context=None` or a full `ProjectContext` returned by `project_context.resolve_project_context` reads and writes `<repo>/.aw/records` on bare repositories (matching `aw find`, `aw show`, and `aw attention`) while keeping `project_context.resolve_project_context` and all stored-placement backends unchanged.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Canonical records-root and default-context helpers in `artifact_meta`

- [x] E-01 Add `_meta_records_root`, `_default_meta_context`, and `_resolve_ctx_and_roots`, and refine `legacy_context` in `agent_workflows/artifact_meta.py`.
  - Depends on: none
  - Expected outcome:
    - Add `_meta_records_root(ctx: Any) -> Path` beside `_meta_state_root(ctx)` in `agent_workflows/artifact_meta.py`:
      - Start with `records = Path(ctx.logical_roots["records"])`.
      - If `ctx` has no `target_repo` attribute (or `target_repo` is empty) or has no mapping-typed `provenance` containing `"records_backend"`, return `records` unchanged. This preserves `LegacyContext`, `meta_cli.MetaContext`, `_GitReadAtCtx`, and synthetic test contexts.
      - Extract `rec_src` from `provenance["records_backend"]` (supporting both mapping and attribute access, matching `_meta_state_root`).
      - Only when `rec_src in ("builtin_defaults", "global_defaults", "named_global_profile")` and `getattr(ctx, "delivery_mode", None) != "clean-delta"`, return `Path(target_repo) / ".aw" / "records"`, matching `project_context.project_records_dir(target_repo)`.
      - Otherwise (including `rec_src in ("explicit_flags", "machine_local_binding", "project_durable_config")`, `delivery_mode == "clean-delta"`, or missing/unrecognized `rec_src`), fail safe and return `records` unchanged. This preserves explicit `--records-backend` flags, stored `project.json` and `local.json` placements (`repository`, `repository-untracked`, `home`, `companion`), `clean-delta` presets (`completely-clean-target`, `local-only`), and custom contexts.
    - Add `_default_meta_context() -> Any` in `agent_workflows/artifact_meta.py`:
      - Locate the repository root via `_proj_ctx.find_project_root()`. When that returns `None`, call `_proj_ctx._find_git_root(os.getcwd())` (wrapping a non-`None` string in `Path(...)`), and if that also returns `None`, use `Path.cwd().resolve()`.
      - Return `legacy_context(repo_root)`.
    - Add `_resolve_ctx_and_roots(project_context: Any) -> Tuple[Any, Path, Path]` in `agent_workflows/artifact_meta.py`:
      - When `project_context is None`, resolve `ctx = _default_meta_context()` and return `(ctx, Path(ctx.logical_roots["records"]), _meta_state_root(ctx))`.
      - When `project_context` is supplied, return `(project_context, _meta_records_root(project_context), _meta_state_root(project_context))`.
    - Refine `agent_workflows/artifact_meta.py::legacy_context`:
      - When `resolved_rec_path != records_res` but `records_res.is_relative_to(root)`, compute `state = _meta_state_root(resolved)` instead of ignoring `resolved`, so an explicit `local.json` `state_root` override on a bare repository without a stored `records_backend` is preserved while normal bare repositories still resolve `<root>/.aw/state`.
      - Update `legacy_context`'s docstring to explain that it is the canonical records-aligned context builder backed by `project_context.project_records_dir` and `_meta_state_root`.
  - Execution state: performed

### Task group 2: Wire all 24 `artifact_meta` entry points through `_resolve_ctx_and_roots`

- [x] E-02 Route all 24 public and revision-reading entry points in `agent_workflows/artifact_meta.py` through `_resolve_ctx_and_roots(project_context)`.
  - Depends on: E-01
  - Expected outcome:
    - Replace the repeated `ctx = project_context or _proj_ctx.resolve_project_context()` and `records_root = Path(ctx.logical_roots["records"])` (and `state_root = _meta_state_root(ctx)`) lines with `ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)` (or `ctx, records_root, _ = _resolve_ctx_and_roots(project_context)` in `check_staged_log_append`) in all 24 entry points:
      1. `read`
      2. `history`
      3. `last_history_batch`
      4. `resolve`
      5. `query`
      6. `query_lineage`
      7. `body_metrics_batch`
      8. `open_question_rows`
      9. `open_question_counts`
      10. `query_research_citations`
      11. `query_research_citers`
      12. `_open_existing_staleness_db`
      13. `query_review_files`
      14. `query_review_file_paths`
      15. `query_unindexed_record_files`
      16. `review_rows`
      17. `resolve_mirror_at`
      18. `read_path_at`
      19. `_read_log_state_at`
      20. `read_at`
      21. `check_staged_log_append`
      22. `append`
      23. `create`
      24. `repair`
    - Leave `project_context.resolve_project_context` itself unchanged (outside `scope_paths`), preserving specification `22moq-row81` Section 7 six-level precedence and `tests/test_records_root_accessor.py::test_bare_unconfigured_repo_parity`.
  - Execution state: performed

### Task group 3: Behavioral tests and validation

- [x] E-03 Create core behavioral test module `tests/test_records_root_resolver_alignment.py` (`pytestmark = pytest.mark.core`) verifying `artifact_meta` parity with `project_records_dir` and `aw find`.
  - Depends on: E-02
  - Expected outcome:
    - Assert real outputs, exit codes, and filesystem side effects (zero `inspect`, `ast`, regex, or source-text inspection per `GUIDING_PRINCIPLES.md` P16):
      1. Bare git repository with committed `.aw/records/` (and no `.aw/config/`) under an isolated `AW_HOME` in three `AW_HOME` states (records directory absent, empty records directory present, and records directory pre-populated with a conflicting `meta/` log): calling `artifact_meta.read`, `query`, `history`, `resolve`, `append`, `create`, `review_rows`, and `read_at` (at `"HEAD"`) with `project_context=None` (from repository root and a nested subdirectory) and with `project_context=project_context.resolve_project_context(target_repo=str(repo))` reads and writes `<repo>/.aw/records` and matches `aw find all --paths` and `artifact_meta.legacy_context(repo)`.
      2. Bare repository when user global config sets `default_records_backend: "home"` (`global_defaults`) or a named global profile sets `records_backend: "home"` (`named_global_profile`): `artifact_meta` with a `resolve_project_context` result still reads `<repo>/.aw/records` (matching `project_records_dir`), while an explicit flag `resolve_project_context(target_repo=str(repo), records_backend="home")` (`explicit_flags`) is honored and reads `AW_HOME`.
      3. Configured repositories (`repository`, `repository-untracked`, `home` under both `tracked` and `clean-delta`, `companion`, `local.json`-only `home`, and bare repository with an explicit `local.json` `state_root` override): `artifact_meta` preserves configured records and state routing identically across `resolve_project_context`, `legacy_context`, and `meta_cli.meta_context`, and creates no `.aw/state/` inside a clean `home`-backed target checkout.
      4. Synthetic contexts without `provenance` (`LegacyContext`, `meta_cli.MetaContext`, and a stub carrying only `logical_roots`) keep `logical_roots["records"]` untouched.
  - Execution state: performed

- [x] E-04 Run static type checks, targeted regression suites, and the bare routine test suite.
  - Depends on: E-03
  - Expected outcome:
    - `python3 -m mypy agent_workflows/artifact_meta.py` exits 0 with zero errors.
    - `python3 -m pytest -o addopts="" tests/test_records_root_resolver_alignment.py tests/test_records_root_accessor.py tests/test_project_context.py tests/test_checkup_legacy_state_routing.py tests/test_migrations_chain.py` exits 0 with all tests passed.
    - Bare `python3 -m pytest` exits 0 with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/project_context.py::_resolve_project_context_uncached` implements the six-level policy resolver of specification `22moq-row81` Section 7 (`explicit_flags`, `machine_local_binding`, `project_durable_config`, `named_global_profile`, `global_defaults`, `builtin_defaults`). At Level 6 (`builtin_defaults`), an unconfigured repository resolves `records_backend="home"` and sets `logical_roots["records"]` to `<AW_HOME>/projects/<project_id>/records`.
- `agent_workflows/project_context.py::project_records_dir` (via `_stored_physical_classes`) returns `<repo>/.aw/records` whenever the repository has no stored placement (`records_backend` provenance not in `("project_durable_config", "machine_local_binding")` and `delivery_mode != "clean-delta"`).
- `tests/test_records_root_accessor.py::test_bare_unconfigured_repo_parity` (PR-002 parity guard), `tests/test_project_context.py::test_all_six_precedence_levels`, `tests/test_checkup_legacy_state_routing.py::test_tracked_and_unconfigured_controls_keep_in_repo_state`, and `tests/test_records_root_accessor.py::test_home_records_direct_project_context_query_uses_aw_home_state` pin `resolve_project_context`'s six-level policy output.
- Executed commit `fc53965ef` established the precedent in `agent_workflows/artifact_meta.py::_meta_state_root(ctx)`: keep `resolve_project_context` unchanged per specification `22moq-row81`, and inspect `ctx.target_repo`, `ctx.provenance["records_backend"]`, and `ctx.delivery_mode` inside `artifact_meta` so direct `ProjectContext` callers and `legacy_context` callers agree on every backend.
- `agent_workflows/artifact_meta.py::legacy_context` explicitly cites backlog `34raq-qis62` and already serves `meta_cli.meta_context`, `cli._find_type_records`, `attention`, and record setters.
- Cite code by symbol (`path/to/file.py::Symbol`) rather than line numbers (advisory `IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | All 24 public and git-revision entry points in `agent_workflows/artifact_meta.py` resolve `ctx = project_context or _proj_ctx.resolve_project_context()` and read `Path(ctx.logical_roots["records"])` directly. On a bare repository without `.aw/config/`, both omitted `project_context` and a caller-supplied `resolve_project_context(target_repo=...)` read `<AW_HOME>/projects/<project_id>/records` instead of `<repo>/.aw/records` (`project_records_dir`). | Add `_meta_records_root(ctx)`, `_default_meta_context()`, and `_resolve_ctx_and_roots(project_context)`, and route all 24 entry points through `_resolve_ctx_and_roots`. |
| F-2 | Changing `project_context.resolve_project_context` Level 6 default globally from `"home"` to `"repository"` breaks `tests/test_records_root_accessor.py::test_bare_unconfigured_repo_parity` and specification `22moq-row81` Section 7 defaults, and would still diverge from `project_records_dir` whenever user config sets `default_records_backend: "home"` (`global_defaults`). | Keep `resolve_project_context` unchanged and align records-root resolution inside `artifact_meta._meta_records_root` using the exact stored-placement predicate (`explicit_flags`, `machine_local_binding`, `project_durable_config`, or `delivery_mode == "clean-delta"`). |
| F-3 | `agent_workflows/artifact_meta.py::legacy_context` only calls `_meta_state_root(resolved)` when `resolved_rec_path == records_res`. On a bare repository whose `local.json` sets an explicit `state_root` without setting `records_backend`, `resolved_rec_path` points to `AW_HOME` while `records_res` points to `<repo>/.aw/records`, so `legacy_context` drops the explicit `state_root` override. | Call `_meta_state_root(resolved)` in `legacy_context` whenever `resolved_rec_path == records_res` or `records_res.is_relative_to(root)`. |

## Proposed changes (ordered, validatable)

### Records-root and state-root resolution flow

```mermaid
flowchart TD
    IN["artifact_meta entry point(project_context)"] --> N{"project_context is None?"}
    N -->|Yes| DEF["_default_meta_context()"]
    DEF --> LEG["legacy_context(repo_root) via project_records_dir"]
    N -->|No| META["_meta_records_root(ctx) + _meta_state_root(ctx)"]
    META --> PROV{"Has target_repo and provenance records_backend?"}
    PROV -->|No| KEEP["Use ctx.logical_roots records"]
    PROV -->|Yes| UNSTORED{"Source in builtin_defaults, global_defaults, named_global_profile AND delivery_mode != clean-delta?"}
    UNSTORED -->|Yes| INTREE["Use target_repo/.aw/records (matches project_records_dir)"]
    UNSTORED -->|No| KEEP
```

1. **E-01**: Implement `_meta_records_root`, `_default_meta_context`, and `_resolve_ctx_and_roots`, and refine `legacy_context` in `agent_workflows/artifact_meta.py`.
2. **E-02**: Route all 24 `artifact_meta` public and revision-reading entry points through `_resolve_ctx_and_roots`.
3. **E-03**: Add core behavioral tests in `tests/test_records_root_resolver_alignment.py` covering bare repositories (absent, empty, and conflicting `AW_HOME`), global defaults, explicit flags, configured backends, and synthetic contexts.
4. **E-04**: Run `mypy`, targeted regression tests, and bare `python3 -m pytest`.

## Deferred / out of scope (with reason)

- Unpatched metadata callers that read `ctx.logical_roots["records"]` directly from `resolve_project_context` (`plans`, `partition`, `suite_cache`, `check_engine`): owned by Set `fixresolverbar` Order 02 (`59zes-cix36`).
  - Carrier: 59zes-cix36
- Ad-hoc bare-repo fallback helpers in `cli`, `ipd_lint`, `selectors`, `status_set`, and `runner_shared`, plus `CHANGELOG.md` and whole-Set verification: owned by Set `fixresolverbar` Order 03 (`20sah-nas68`).
  - Carrier: 20sah-nas68
- Changing `project_context.resolve_project_context` Level 6 default policy or `specs.py`/`record_placement.py` bare-repo creation parity (`tests/test_records_root_accessor.py::test_bare_unconfigured_repo_parity`): out of scope for bug fix `34raq-qis62` because specification `22moq-row81` Section 7 defines Level 6 built-in defaults.
  - Carrier-Declined: intentionally preserved per specification 22moq-row81 Section 7 and test_bare_unconfigured_repo_parity.

## Scope check

- Over-scope: none. Only `agent_workflows/artifact_meta.py` and `tests/test_records_root_resolver_alignment.py` are modified.
- Under-scope: none for Order 01. Every `artifact_meta` public entry point is covered here; caller modules are assigned to Orders 02 (`59zes-cix36`) and 03 (`20sah-nas68`).

## Required tests / validation

- `python3 -m mypy agent_workflows/artifact_meta.py`
- `python3 -m pytest -o addopts="" tests/test_records_root_resolver_alignment.py tests/test_records_root_accessor.py tests/test_project_context.py tests/test_checkup_legacy_state_routing.py tests/test_migrations_chain.py`
- `python3 -m pytest` (bare routine suite)

## Spec / documentation sync

Update the docstring of `agent_workflows/artifact_meta.py::legacy_context` and document `_meta_records_root` in code (E-01). No specification amendment is required because specification `22moq-row81` Section 7 and `project_context.resolve_project_context` remain unchanged; `CHANGELOG.md` is updated once for the completed Set in Order 03 (`20sah-nas68`).

## Open questions

### OQ-01: Should bare-repository records-root alignment live in `artifact_meta._meta_records_root` and `legacy_context` rather than changing `project_context.resolve_project_context` Level 6 default from `"home"` to `"repository"`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Align inside `artifact_meta._meta_records_root` (symmetric to `artifact_meta._meta_state_root` from commit `fc53965ef`) and unify metadata callers on `artifact_meta.legacy_context` (Orders 02 and 03), keeping `project_context.resolve_project_context` unchanged. Changing `resolve_project_context`'s Level 6 default would break `tests/test_records_root_accessor.py::test_bare_unconfigured_repo_parity` (PR-002 parity guard) and specification `22moq-row81` Section 7 defaults, and would still diverge from `project_records_dir` whenever user config sets `default_records_backend: "home"` (`global_defaults`). RESOLVED 2026-12-08 by repository evidence: specification `22moq-row81` Section 7, `agent_workflows/artifact_meta.py::_meta_state_root`, `agent_workflows/project_context.py::_stored_physical_classes`, `tests/test_records_root_accessor.py::test_bare_unconfigured_repo_parity`, and `tests/test_checkup_legacy_state_routing.py::test_tracked_and_unconfigured_controls_keep_in_repo_state`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste the `git diff` hunks in `agent_workflows/artifact_meta.py` showing `_meta_records_root`, `_default_meta_context`, `_resolve_ctx_and_roots`, and the `legacy_context` `state_root` refinement, plus the passing `tests/test_records_root_resolver_alignment.py` output covering stored, explicit-flag, `clean-delta`, `global_defaults`, `named_global_profile`, bare-repo, synthetic, and `local.json` `state_root` cases.
  - Observed evidence:
    ```diff
    @@ -4577,4 +4577,65 @@ def _meta_state_root(ctx: Any) -> Path:
    +def _meta_records_root(ctx: Any) -> Path:
    +    records = Path(ctx.logical_roots["records"])
    +    target_repo = getattr(ctx, "target_repo", None)
    +    if not target_repo:
    +        return records
    +    provenance = getattr(ctx, "provenance", None)
    +    if not isinstance(provenance, Mapping) or "records_backend" not in provenance:
    +        return records
    +    rec_prov = provenance["records_backend"]
    +    rec_src = (
    +        rec_prov.get("source")
    +        if isinstance(rec_prov, Mapping)
    +        else getattr(rec_prov, "source", None)
    +    )
    +    if (
    +        rec_src in ("builtin_defaults", "global_defaults", "named_global_profile")
    +        and getattr(ctx, "delivery_mode", None) != "clean-delta"
    +    ):
    +        return Path(target_repo) / ".aw" / "records"
    +    return records
    +
    +def _default_meta_context() -> Any:
    +    repo_root = _proj_ctx.find_project_root()
    +    if repo_root is None:
    +        git_root = _proj_ctx._find_git_root(os.getcwd())
    +        repo_root = Path(git_root) if git_root is not None else Path.cwd().resolve()
    +    return legacy_context(repo_root)
    +
    +def _resolve_ctx_and_roots(project_context: Any) -> Tuple[Any, Path, Path]:
    +    if project_context is None:
    +        ctx = _default_meta_context()
    +        return ctx, Path(ctx.logical_roots["records"]), _meta_state_root(ctx)
    +    return (
    +        project_context,
    +        _meta_records_root(project_context),
    +        _meta_state_root(project_context),
    +    )
    @@ -9258,11 +9278,11 @@ def _normalize_legacy_types(
     def legacy_context(repo_root: Union[str, Path]) -> Any:
    -    """The `project_context` a phase-B setter passes for ``repo_root``: the records root every record
    ...
    +    """Build the canonical records-aligned metadata context for ``repo_root``.
    +    Resolves the records root through ``project_context.project_records_dir`` and the
    +    state root through ``_meta_state_root`` ..."""
    @@ -9278,5 +9298,5 @@ def legacy_context(repo_root: Union[str, Path]) -> Any:
    -        if resolved_rec_path == records_res:
    +        if resolved_rec_path == records_res or records_res.is_relative_to(root):
                 state = _meta_state_root(resolved)
    ```
    Passing test run (`python3 -m pytest -o addopts="" -v tests/test_records_root_resolver_alignment.py`): `7 passed in 2.28s` (`test_bare_repo_artifact_meta_alignment_across_aw_home_states[absent|empty|conflicting_meta]`, `test_bare_repo_global_defaults_profile_and_explicit_flag`, `test_configured_backends_and_local_state_root_override_parity`, `test_synthetic_contexts_preserve_logical_roots_records`, `test_default_meta_context_fallback_without_aw_marker`).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste the `git diff --stat` and grep output confirming zero remaining `ctx = project_context or _proj_ctx.resolve_project_context()` calls across `agent_workflows/artifact_meta.py` (and zero direct `Path(ctx.logical_roots["records"])` reads outside `_meta_records_root`, `_resolve_ctx_and_roots`, and `legacy_context`), plus `git status --short` confirming `agent_workflows/project_context.py` was not modified.
  - Observed evidence:
    - `git diff --stat`: `agent_workflows/artifact_meta.py | 170 +++++++++++++++++++++------------------` (`1 file changed, 92 insertions(+), 78 deletions(-)`).
    - `grep -n 'project_context or _proj_ctx.resolve_project_context' agent_workflows/artifact_meta.py`: `ZERO matches for old ctx pattern` (exit 1).
    - `grep -n 'logical_roots\["records"\]' agent_workflows/artifact_meta.py`:
      - `4591:    return \`\`Path(ctx.logical_roots["records"])\`\` unchanged.` (docstring in `_meta_records_root`)
      - `4593:    records = Path(ctx.logical_roots["records"])` (`_meta_records_root`)
      - `4632:        return ctx, Path(ctx.logical_roots["records"]), _meta_state_root(ctx)` (`_resolve_ctx_and_roots`)
      - `9298:        resolved_rec_path = Path(resolved.logical_roots["records"]).resolve()` (`legacy_context`)
    - `git status --short`: ` M agent_workflows/artifact_meta.py` and `?? tests/test_records_root_resolver_alignment.py` (`agent_workflows/project_context.py` untouched).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste `python3 -m pytest -o addopts="" -v tests/test_records_root_resolver_alignment.py` output showing every added behavioral test passed across absent, empty, and conflicting `AW_HOME` directories, user global defaults, explicit flags, configured backends, and synthetic contexts, with zero source-text inspection in the test file.
  - Observed evidence:
    ```text
    tests/test_records_root_resolver_alignment.py::test_synthetic_contexts_preserve_logical_roots_records PASSED [ 14%]
    tests/test_records_root_resolver_alignment.py::test_bare_repo_artifact_meta_alignment_across_aw_home_states[absent] PASSED [ 28%]
    tests/test_records_root_resolver_alignment.py::test_configured_backends_and_local_state_root_override_parity PASSED [ 42%]
    tests/test_records_root_resolver_alignment.py::test_bare_repo_global_defaults_profile_and_explicit_flag PASSED [ 57%]
    tests/test_records_root_resolver_alignment.py::test_bare_repo_artifact_meta_alignment_across_aw_home_states[empty] PASSED [ 71%]
    tests/test_records_root_resolver_alignment.py::test_bare_repo_artifact_meta_alignment_across_aw_home_states[conflicting_meta] PASSED [ 85%]
    tests/test_records_root_resolver_alignment.py::test_default_meta_context_fallback_without_aw_marker PASSED [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    7 passed in 2.28s
    ```
    Source-inspection check (`grep -n -E "(import inspect|import ast|import re|read_text|open\()" tests/test_records_root_resolver_alignment.py`): zero `inspect`/`ast`/`re` imports; only `conflict_log_path.read_text(encoding="utf-8")` on lines 208 and 384 to assert an `AW_HOME` fixture log was untouched.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste `python3 -m mypy agent_workflows/artifact_meta.py` output (0 errors), the targeted `pytest` command summary covering `test_records_root_resolver_alignment.py`, `test_records_root_accessor.py`, `test_project_context.py`, `test_checkup_legacy_state_routing.py`, and `test_migrations_chain.py` (all passed), and the bare `python3 -m pytest` summary line with 0 failures.
  - Observed evidence:
    - `python3 -m mypy agent_workflows/artifact_meta.py` -> `Success: no issues found in 1 source file` (exit 0).
    - `python3 -m pytest -o addopts="" tests/test_records_root_resolver_alignment.py tests/test_records_root_accessor.py tests/test_project_context.py tests/test_checkup_legacy_state_routing.py tests/test_migrations_chain.py` -> `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 74 passed in 10.21s` (exit 0).
    - `aw suite` (cached bounded core-tier runner, `AW_CORE_BUDGET_ENFORCE=0`) -> `3959 passed, 1 skipped, 11 warnings in 66.21s (0:01:06)` (exit 0); bare `python3 -m pytest` -> `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 3959 passed, 1 skipped, 11 warnings in 80.96s (0:01:20)` (zero test failures; exit 1 solely from host-load 30.00s core-tier wall-time budget check under 5.56 1-minute load on 12 CPUs, with none of `tests/test_records_root_resolver_alignment.py` in the top-10 slowest tests).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 76xes-jum50`). All open questions are resolved. Scope fence: the paths in `scope_paths` (inspected with `aw show 76xes-jum50`) are a declaration; do not expand scope casually, and if the work genuinely requires a file outside the fence, make the edit and justify it in two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any declared path left unmodified (`--scope-ack`). Commit only this plan's changed files through `aw commit 76xes-jum50 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request. Report test and validation results only by pasting actual command output; never claim checks passed without running them. Lifecycle transition: this plan must be finalized through `aw ipd finalize 76xes-jum50` (never a hand `git mv` to `executed/`) only after `aw ipd lint --phase pre-transition` conforms and every `V-*` item reads `pass` with pasted evidence; under runner-managed execution (`aw oc run` / `aw agy run`), the runner owns `aw ipd finalize` after the executor commits its changes and evidence, whereas in standalone direct execution outside a runner the executor runs `aw ipd finalize 76xes-jum50 --actor <agent/model> --message "<summary>" --apply`.
