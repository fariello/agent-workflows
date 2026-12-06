---
id: 28reh-guc14
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/28reh-guc14.jsonl; use `aw show 28reh-guc14`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Route artifact_meta state and lock paths to AW_HOME when records_backend is home

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Backlog `76wuk-xij49` reported that running `aw backlog new --apply --dir <target>` against a repository with `records_backend: "home"` in `.aw/config/project.json` created `<target>/.aw/state/locks/meta-<id6>.lock` inside the target checkout, causing `tests/test_records_root_accessor.py::test_home_records_reproduction_backlog` to fail with `?? .aw/state/`. Commits `5ca9a65a2` (2026-11-20), `c8a130148` (2026-11-24), and `25d2b8ea0` (2026-11-25) updated `agent_workflows/artifact_meta.py::legacy_context` to resolve `project_context` first, keep `records_backend: "companion"` on its resolved state root (so untracked `state/` is never created inside a companion git repository), and redirect `records_backend: "home"` to `records_res.parent / "state"` whenever `cand_state_res.is_relative_to(root)`, which makes `test_home_records_reproduction_backlog` pass at current HEAD. Three gaps remain: (1) `agent_workflows/meta_cli.py::meta_context` still reads `logical_roots["state"]` directly from `agent_workflows/project_context.py::resolve_project_context`, so `aw show` and `aw index rebuild` still create `<target>/.aw/state/index.db` inside a clean `records_backend: "home"` repository; (2) all 19 `agent_workflows/artifact_meta.py` reader and writer functions that read `Path(ctx.logical_roots["state"])` still bypass home-state redirection when passed a `ProjectContext` directly (such as from `agent_workflows/ipd_lint.py::_meta_context_and_state_map`); and (3) `legacy_context`'s `cand_state_res.is_relative_to(root)` check still overrides an explicit `local.json` `state_root` override that points to a custom path inside `<target>`.

## Scope

Unify `artifact_meta` metadata state-root resolution (used for `locks/meta-<key>.lock`, `operation_journal/`, and `index.db`) across `agent_workflows/artifact_meta.py::legacy_context`, all 19 `agent_workflows/artifact_meta.py` state-root call sites (`read`, `history`, `last_history_batch`, `resolve`, `query`, `query_lineage`, `body_metrics_batch`, `query_research_citations`, `_open_existing_staleness_db`, `query_review_files`, `query_review_file_paths`, `query_unindexed_record_files`, `review_rows`, `resolve_mirror_at`, `read_path_at`, `read_at`, `append`, `create`, `repair`), and `agent_workflows/meta_cli.py::meta_context`: honor any explicit `local.json` `state_root` override first (whether outside or inside `<target>`), route default `<repo>/.aw/state` to `<AW_HOME>/projects/<project_id>/state` when `records_backend` resolves to stored `home`, honor the resolved `logical_roots["state"]` for `records_backend: "companion"` (preserving commits `c8a130148` and `25d2b8ea0` so untracked `state/` is never created inside a companion git repository), preserve `_SCAN_ONCE_LEGACY_CTX` caching and `_resolved_records_dir` on `LegacyContext`, keep `agent_workflows/project_context.py::resolve_project_context` unchanged for `spec 20260810-22moq-row81-01` Section 5, keep unconfigured (`builtin_defaults`) and `repository`/`repository-untracked` repositories unchanged, and expand `tests/test_records_root_accessor.py` to pin lock/cache placement, `meta_context`/`legacy_context` parity, direct `ProjectContext` callers, and clean-target behavior.

## Goal

Ensure every `agent_workflows/artifact_meta.py` reader and writer and `agent_workflows/meta_cli.py::meta_context` place metadata locks (`locks/meta-*.lock`), operation journals, and `index.db` under `<AW_HOME>/projects/<project_id>/state` for stored `records_backend: "home"`, keep `records_backend: "companion"` on its resolved state root (never writing untracked `state/` into a companion git repository), honor explicit `local.json` `state_root` overrides (whether outside or inside `<target>`), and preserve existing `<repo>/.aw/state` behavior for unconfigured and `repository`/`repository-untracked` repositories.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Metadata state-root routing and tests

- [x] E-01 In `agent_workflows/artifact_meta.py`, add one shared helper `_meta_state_root(ctx: Any) -> Path` and update `agent_workflows/artifact_meta.py::legacy_context(repo_root)` plus all 19 `artifact_meta` functions that read `Path(ctx.logical_roots["state"])` (`read`, `history`, `last_history_batch`, `resolve`, `query`, `query_lineage`, `body_metrics_batch`, `query_research_citations`, `_open_existing_staleness_db`, `query_review_files`, `query_review_file_paths`, `query_unindexed_record_files`, `review_rows`, `resolve_mirror_at`, `read_path_at`, `read_at`, `append`, `create`, `repair`) to call `_meta_state_root(ctx)`. Apply this rule:
  1. Start from `state = Path(ctx.logical_roots["state"])`. Read `rec_prov = (getattr(ctx, "provenance", None) or {}).get("records_backend")` and extract `rec_src = rec_prov.get("source") if isinstance(rec_prov, dict) else getattr(rec_prov, "source", None)`.
  2. When `ctx` carries `target_repo` and `state.resolve() == (Path(target_repo).resolve() / ".aw" / "state").resolve()` (meaning no explicit `local.json` `state_root` override moved `state` away from the default tracked in-target path, whether outside or inside `target_repo`):
     - If `getattr(ctx, "records_backend", None) == _proj_ctx.RecordsBackend.HOME.value` and (`rec_src in ("project_durable_config", "machine_local_binding")` or `getattr(ctx, "delivery_mode", None) == "clean-delta"`), return `Path(ctx.effective_aw_home) / "projects" / ctx.project_id / "state"`.
  3. In `legacy_context(repo_root)`, preserve `_SCAN_ONCE_LEGACY_CTX` per-repo caching and `_resolved_records_dir` on `LegacyContext`. Resolve `records = Path(_proj_ctx.project_records_dir(root))` and `records_res = records.resolve()`, then call `_proj_ctx.resolve_project_context(target_repo=str(root))` (under `contextlib.suppress(Exception)`):
     - When `resolved` succeeds and `Path(resolved.logical_roots["records"]).resolve() == records_res`, compute `state = _meta_state_root(resolved)` (which honors explicit `local.json` `state_root` overrides inside or outside `root`, redirects default `<root>/.aw/state` to `<AW_HOME>/projects/<project_id>/state` for stored `home`, and keeps `companion` on its resolved state root so no untracked `state/` is created inside a companion git repository).
     - When `resolved` fails or disagrees on `records`: if `not records_res.is_relative_to(root)`, fall back to `records_res.parent / "state"`, else `root / ".aw" / "state"`.
  4. In all other cases (`records_backend == "companion"`, unconfigured repositories where `records_backend` provenance is `builtin_defaults` and `project_records_dir` returns `<repo>/.aw/records`, explicit `local.json` `state_root` overrides, `clean-delta` which already resolves to `AW_HOME`, `repository`/`repository-untracked`, and synthetic `Ctx` or `LegacyContext` objects without `records_backend`), keep `state` unchanged. Do not modify `agent_workflows/project_context.py::resolve_project_context`.
  - Depends on: none
  - Expected outcome: `agent_workflows/artifact_meta.py::legacy_context(target)` and `agent_workflows/artifact_meta.py::_meta_state_root(resolved_ctx)` both return `<AW_HOME>/projects/<project_id>/state` for stored `records_backend: "home"` (whether configured in `<target>/.aw/config/project.json`, `<target>/.aw/config/local.json`, or `<AW_HOME>/projects/<project_id>/config/project.json`), preserve the resolved state root for `companion` (never returning `<companion>/state`), honor any explicit `local.json` `state_root` binding (outside or inside `<target>`) on all backends, preserve `_SCAN_ONCE_LEGACY_CTX` caching and `_resolved_records_dir` on `LegacyContext`, and return `<target>/.aw/state` for unconfigured or `repository`/`repository-untracked` repositories; all 19 `artifact_meta` state-root call sites use `_meta_state_root(ctx)` with zero writes to `<target>/.aw/state/` for stored `home` targets.
  - Execution state: performed

- [x] E-02 In `agent_workflows/meta_cli.py`, update `meta_context(repo_root)` to delegate to `agent_workflows/artifact_meta.py::legacy_context(repo_root)` (`ctx = _meta.legacy_context(repo_root); return MetaContext(logical_roots=dict(ctx.logical_roots), repo_root=ctx.repo_root)`) instead of duplicating `project_records_dir` and `resolve_project_context` state resolution.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/meta_cli.py::meta_context` and `agent_workflows/artifact_meta.py::legacy_context` return identical `records` and `state` roots across every backend (`home`, `repository`, `repository-untracked`, `companion`, `clean-delta`, explicit `state_root`, and unconfigured), and `aw show` plus `aw index rebuild` write `index.db` under `<AW_HOME>/projects/<project_id>/state/index.db` on a stored `records_backend: "home"` repository instead of creating `<target>/.aw/state/`.
  - Execution state: performed

- [x] E-03 In `tests/test_records_root_accessor.py`, keep `test_home_records_reproduction_backlog` unmodified and add behavioral outcome tests (zero production source-code inspection) covering:
  1. `aw backlog new --apply --dir <target>` on `home_records_env` creates `meta-<id6>.lock` under `<AW_HOME>/projects/*/state/locks/` and does not create `<target>/.aw/state`.
  2. `aw backlog note --dir <target>` on `home_records_env` leaves `git status --porcelain --ignored` free of `??` entries and places its lock under `<AW_HOME>/projects/*/state/locks/`.
  3. `aw specs new --apply --dir <target>`, `aw show <id6> --dir <target>`, and `aw index rebuild --dir <target>` on `home_records_env` leave `git status --porcelain --ignored` free of `??` entries, create no `<target>/.aw/state`, and write `index.db` under `<AW_HOME>/projects/*/state/index.db`.
  4. Direct `ProjectContext` caller parity: passing `project_context.resolve_project_context(target_repo=str(target))` directly to `artifact_meta.query(project_context=ctx)` on `home_records_env` writes `index.db` under `<AW_HOME>/projects/*/state/index.db` and does not create `<target>/.aw/state`.
  5. `artifact_meta.legacy_context` and `meta_cli.meta_context` agree on `state` across: stored `project.json` `records_backend: "home"` (`delivery_mode: "tracked"`), `local.json`-only `records_backend: "home"`, `AW_HOME`-stored `project.json` `records_backend: "home"`, explicit `local.json` `state_root` override (both external and custom in-target path) on `home` and `companion` (must keep the explicit override), `records_backend: "companion"` without explicit `state_root` (must keep the resolved state root and never return `<companion>/state`), `records_backend: "repository"` (must return `<target>/.aw/state`), and unconfigured repository (must return `<target>/.aw/state`).
  6. Run a mutation proof by temporarily making `_meta_state_root` in `agent_workflows/artifact_meta.py` return `Path(ctx.logical_roots["state"])` unconditionally, confirming `test_home_records_reproduction_backlog`, the new `aw show` / `aw index rebuild` clean-target tests, and the direct `ProjectContext` `artifact_meta.query` test fail with `?? .aw/state/` (or `<target>/.aw/state` creation), and restoring the fix.
  - Depends on: E-02
  - Expected outcome: `python3 -m pytest -o addopts="" tests/test_records_root_accessor.py` passes all tests including `test_home_records_reproduction_backlog`, and the mutation proof demonstrates falsifiability across `legacy_context`, `meta_context`, and direct `ProjectContext` callers.
  - Execution state: performed

- [x] E-04 Run the targeted test modules (`python3 -m pytest -o addopts="" tests/test_records_root_accessor.py tests/test_artifact_meta_write.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_shapes.py tests/test_index_rebuild.py tests/test_project_layout.py tests/test_writers_obligations.py`), run bare `python3 -m pytest`, and run `aw sanitize --agent`. Pre-transition `aw ipd lint --phase pre-transition 28reh-guc14` is NOT part of this item: it runs post-gate after every `V-*` reads `pass` (see Approval and execution gate), because it refuses while this item is still `pending`.
  - Depends on: E-03
  - Expected outcome: All 8 targeted test modules pass, bare `python3 -m pytest` passes the core suite with zero regressions, and `aw sanitize --agent` returns `"outcome":"clean"`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Cite code by SYMBOL (`module.function`) or by a quoted content string, never by a line number alone (advisory `IPD-C801`).
- `agent_workflows/project_context.py::resolve_project_context` sets `state_root` to `<repo>/.aw/state` whenever `delivery_mode` is `tracked` (even when `records_backend` is `home`), unless `local.json` binds `state_root`. That behavior is governed by `spec 20260810-22moq-row81-01` Section 5 (tracked `state_durable` and `state_runtime` stay in the repository; only `clean-delta` moves general project state to `AW_HOME`) and is pinned for unconfigured repositories by `tests/test_project_layout.py::PhysicalPolicyMatrixTests::test_e01` and for in-place switching by `tests/test_records_root_switch_execute.py`.
- `agent_workflows/project_context.py::project_records_dir` returns `<repo>/.aw/records` for unconfigured repositories (whose `resolve_project_context` provenance for `records_backend` is `builtin_defaults`) and returns `AW_HOME/projects/<project_id>/records` only when `has_stored_records_placement` is true (`project_durable_config`, `machine_local_binding`, or `delivery_mode == "clean-delta"`).
- `tests/test_artifact_meta_write.py` covers post-cutover `artifact_meta.create`, `append`, and `repair` locking and recovery journals (replacing the pre-cutover `tests/test_artifact_meta_legacy_writer.py` deleted in `5079765c0`), and `tests/test_records_root_accessor.py::test_accessor_unconfigured` pins `<repo>/.aw/records` for unconfigured repositories.
- Record writers (`backlog.run_new`, `backlog.run_note`, `specs.run_new`, `prompts.run_new`, `research_cmd._research_legacy_context`, `artifact_adopt`, `set_records._records_legacy_context`, `status_set`) all obtain `logical_roots["state"]` from `artifact_meta.legacy_context(repo_root)`.
- Core test suite runs with bare `python3 -m pytest`; narrowed runs use `-o addopts=""`. Tests must assert observable behavior and outcomes, never inspect production source (`AGENTS.md` "TEST OUTCOMES, NOT CODE STRUCTURE").
- Commit only changed paths through `aw commit 28reh-guc14 -- <paths>`; never run `git add -A` or `git push`.

## Findings

| # | Severity | Location | Finding |
| - | -------- | -------- | ------- |
| F-01 | High | `tests/test_records_root_accessor.py::test_home_records_reproduction_backlog`, `agent_workflows/artifact_meta.py::legacy_context` | At authoring (`8a1bdc631`, 2026-11-19), `test_home_records_reproduction_backlog` failed with `?? .aw/state/` because `legacy_context` returned `<target>/.aw/state`. Commits `5ca9a65a2` (2026-11-20), `c8a130148` (2026-11-24), and `25d2b8ea0` (2026-11-25) updated `legacy_context` to resolve `resolve_project_context` first, honor the resolved state root for `companion` repos (so no untracked `state/` is created inside a companion git repo), and redirect `records_backend == "home"` to `records_res.parent / "state"` when `cand_state_res.is_relative_to(root)`. That makes `test_home_records_reproduction_backlog` pass at HEAD, but leaves `meta_cli.meta_context`, all 19 direct `ProjectContext` call sites in `artifact_meta`, and in-target `local.json` `state_root` overrides unfixed. |
| F-02 | High | `agent_workflows/artifact_meta.py::legacy_context` | Commit `25d2b8ea0`'s `cand_state_res.is_relative_to(root)` check still overrides an explicit `local.json` `state_root` pointing to a custom path inside `<target>` (measured at Round 2 review HEAD: `<target>/custom-in-target-state` gets redirected to `<AW_HOME>/projects/<id>/state`). Checking `state.resolve() == (Path(target_repo).resolve() / ".aw" / "state").resolve()` before redirecting stored `home` preserves explicit `local.json` `state_root` bindings both outside and inside `<target>` while keeping `companion` on its resolved state root (`c8a130148`/`25d2b8ea0`). |
| F-03 | High | `agent_workflows/specs.py::run_new`, `agent_workflows/prompts.py::run_new`, `agent_workflows/research_cmd.py::_research_legacy_context`, `agent_workflows/artifact_adopt.py`, `agent_workflows/set_records.py`, `agent_workflows/status_set.py` | Record writers derive `state` from `agent_workflows/artifact_meta.py::legacy_context(repo_root)`. `test_home_records_reproduction_specs` never asserted `git status --porcelain --ignored` clean on `<target>`, and no test yet pins `meta-*.lock` location under `AW_HOME`. |
| F-04 | High | `agent_workflows/meta_cli.py::meta_context`, `agent_workflows/artifact_meta.py` (`read`, `history`, `last_history_batch`, `resolve`, `query`, `query_lineage`, `body_metrics_batch`, `query_research_citations`, `_open_existing_staleness_db`, `query_review_files`, `query_review_file_paths`, `query_unindexed_record_files`, `review_rows`, `resolve_mirror_at`, `read_path_at`, `read_at`, `append`, `create`, `repair`) | `agent_workflows/meta_cli.py::meta_context` still resolves `state` directly from `resolve_project_context(...).logical_roots["state"]` (creating `index.db` under `<target>/.aw/state` during `aw show` or `aw index rebuild`), and all 19 `artifact_meta` state-root call sites still read `Path(ctx.logical_roots["state"])` directly when passed a `ProjectContext` (e.g. from `agent_workflows/ipd_lint.py::_meta_context_and_state_map`). Routing both through `_meta_state_root` prevents write locks and `index.db` from splitting across `<target>/.aw/state` and `<AW_HOME>/projects/<id>/state`. |
| F-05 | Low | Authoring-time related modules baseline | Context measured at authoring (re-derived at execution in E-04): related `artifact_meta` and `project_layout` test modules passed with zero failures before this change. |

## Proposed changes (ordered, validatable)

1. In `agent_workflows/artifact_meta.py`, add `_meta_state_root(ctx)` and route `agent_workflows/artifact_meta.py::legacy_context` (preserving `_SCAN_ONCE_LEGACY_CTX` and `_resolved_records_dir`) plus all 19 state-root call sites (`read`, `history`, `last_history_batch`, `resolve`, `query`, `query_lineage`, `body_metrics_batch`, `query_research_citations`, `_open_existing_staleness_db`, `query_review_files`, `query_review_file_paths`, `query_unindexed_record_files`, `review_rows`, `resolve_mirror_at`, `read_path_at`, `read_at`, `append`, `create`, `repair`) through it (E-01).
2. In `agent_workflows/meta_cli.py`, delegate `meta_context(repo_root)` to `agent_workflows/artifact_meta.py::legacy_context(repo_root)` so `aw show` and `aw index rebuild` share the same `records` and `state` roots (E-02).
3. Expand `tests/test_records_root_accessor.py` with lock-location, `aw backlog note`, `aw specs new`, `aw show`, `aw index rebuild`, direct `ProjectContext` `artifact_meta.query`, and `legacy_context`/`meta_context` parity tests across `home`, `companion`, `local.json` `state_root` (external and in-target), `repository`, and unconfigured repos, plus a mutation proof on `_meta_state_root` (E-03).
4. Run the 8 targeted test modules (`tests/test_records_root_accessor.py`, `tests/test_artifact_meta_write.py`, `tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_body_cache.py`, `tests/test_artifact_meta_shapes.py`, `tests/test_index_rebuild.py`, `tests/test_project_layout.py`, `tests/test_writers_obligations.py`), bare `python3 -m pytest`, and `aw sanitize --agent` (E-04). Post-gate `aw ipd lint --phase pre-transition 28reh-guc14` and finalize follow in Approval and execution gate once every `V-*` reads `pass`.

```mermaid
flowchart TD
    Start["Resolve metadata state root for repo_root / ctx"] --> CheckOverride{"state == repo_root/.aw/state?"}
    CheckOverride -->|"No (clean-delta or explicit local.json state_root)"| Keep["Keep resolved logical_roots['state']"]
    CheckOverride -->|"Yes (tracked mode default in-target state)"| CheckBackend{"Stored records_backend?"}
    CheckBackend -->|"home"| HomeState["Return AW_HOME/projects/<project_id>/state"]
    CheckBackend -->|"companion / repository / repository-untracked / unconfigured"| Keep
    HomeState --> Consumers["legacy_context, meta_context, artifact_meta._meta_state_root -> locks/, operation_journal/, index.db"]
    Keep --> Consumers
```

## Deferred / out of scope (with reason)

- Changing `project_context.resolve_project_context` `logical_roots["state"]` or `physical_classes["state_durable"]`/`["state_runtime"]` for `delivery_mode: tracked` with `records_backend: home`: governed by `spec 20260810-22moq-row81-01` Section 5 (`delivery_mode` controls `state_durable` and `state_runtime`, while `records_backend` controls `records`) and outside backlog `76wuk-xij49`.
  - Carrier-Declined: `spec 20260810-22moq-row81-01` Section 5 already defines the `tracked` vs `clean-delta` split for general project state; only `artifact_meta` locks, journals, and cache tied to `home`-backed records need `AW_HOME` routing here.
- Routing `aw specs new --apply` locks on a bare UNCONFIGURED repository (no stored `project.json`): `45jic-huq42` OQ-04 declined unifying unconfigured-repo divergence (`aw specs new` vs `aw backlog new`) as pre-existing behavior outside stored `records_backend: home`.
  - Carrier-Evidence: .aw/records/plans/executed/20261015-cleantgt-01-45jic-huq42-route-every-records-reader-and-writer-through-one-records-ro.ipd.md

## Scope check

- Over-scope: none. Every listed file directly owns `artifact_meta` state resolution (`agent_workflows/artifact_meta.py`), the CLI `MetaContext` wrapper (`agent_workflows/meta_cli.py`), or the home-records outcome suite (`tests/test_records_root_accessor.py`).
- Under-scope: none. `backlog.py`, `specs.py`, `prompts.py`, `research_cmd.py`, `artifact_adopt.py`, `set_records.py`, and `status_set.py` all obtain their state root from `artifact_meta.legacy_context`, so fixing `artifact_meta.py` covers every metadata writer and reader without touching each caller module.

## Required tests / validation

- `python3 -m pytest -o addopts="" tests/test_records_root_accessor.py` (all tests pass, including `test_home_records_reproduction_backlog` and the new lock-path, `aw show`, `aw index rebuild`, direct `ProjectContext`, and parity cases).
- Mutation proof on `_meta_state_root` in `agent_workflows/artifact_meta.py` demonstrating `test_home_records_reproduction_backlog`, the `aw show` / `aw index rebuild` clean-target tests, and the direct `ProjectContext` `artifact_meta.query` test fail with `?? .aw/state/` (or `<target>/.aw/state` creation) when disabled and pass when restored.
- `python3 -m pytest -o addopts="" tests/test_records_root_accessor.py tests/test_artifact_meta_write.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_shapes.py tests/test_index_rebuild.py tests/test_project_layout.py tests/test_writers_obligations.py`.
- Bare `python3 -m pytest` (paste actual summary line).
- `aw sanitize --agent` clean.
- Post-gate lifecycle check, after every `V-*` reads `pass`: `aw ipd lint --phase pre-transition 28reh-guc14` reports conforming.

## Spec / documentation sync

- None. `spec 45xew-rij49` Section 4.5 already states that records, `meta/*.jsonl`, and the cache follow the resolved project placement without assuming `<repo>/.aw/`. No CLI flags or user-facing documentation change.

## Open questions

### OQ-01: Should `project_context.resolve_project_context` itself move `logical_roots["state"]` to `AW_HOME` when `records_backend` is stored `home` and `delivery_mode` is `tracked`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No. Measured in `agent_workflows/project_context.py::resolve_project_context`, `agent_workflows/placement_switch.py`, `tests/test_project_layout.py::PhysicalPolicyMatrixTests::test_e01`, and `tests/test_records_root_switch_execute.py`: `delivery_mode` (`tracked` vs `clean-delta`) governs `state_durable` (`install.json`, `history/`) and `state_runtime` under `spec 20260810-22moq-row81-01` Section 5. Moving `artifact_meta`'s metadata state (`locks/meta-*.lock`, `operation_journal/`, `index.db`) in `artifact_meta.legacy_context`, `artifact_meta._meta_state_root`, and `meta_cli.meta_context` resolves `76wuk-xij49` without altering `install_history` or `placement_switch` contracts.

### OQ-02: Should `artifact_meta` keep an explicit `local.json` `state_root` override if one is present alongside `records_backend: "home"`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. In `agent_workflows/project_context.py::resolve_project_context`, `merged_local_binding.get("state_root")` takes precedence over `delivery_mode`. Checking `state.resolve() == (repo_root / ".aw" / "state").resolve()` before redirecting to `AW_HOME` ensures an explicit machine-local `state_root` binding is preserved while the default in-target `.aw/state` fallback is redirected to `AW_HOME`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/artifact_meta.py` showing `_meta_state_root`, `legacy_context` (preserving `_SCAN_ONCE_LEGACY_CTX` and `_resolved_records_dir`), and all 19 `artifact_meta` state lookups (`read`, `history`, `last_history_batch`, `resolve`, `query`, `query_lineage`, `body_metrics_batch`, `query_research_citations`, `_open_existing_staleness_db`, `query_review_files`, `query_review_file_paths`, `query_unindexed_record_files`, `review_rows`, `resolve_mirror_at`, `read_path_at`, `read_at`, `append`, `create`, `repair`) routed through `_meta_state_root` with `agent_workflows/project_context.py` untouched (`git diff agent_workflows/project_context.py` empty), plus pasted Python output showing `artifact_meta.legacy_context(target)` and `artifact_meta._meta_state_root(project_context.resolve_project_context(target_repo=str(target)))` return `<AW_HOME>/projects/<id>/state` for stored `records_backend: "home"`, keep the resolved state root (never `<companion>/state`) for `companion`, keep the explicit path when `local.json` sets `state_root` (both external and custom in-target), and return `<target>/.aw/state` for an unconfigured repo.
  - Observed evidence: `git diff agent_workflows/project_context.py | wc -l` returned `0`. All 20 `state_root` call sites in `agent_workflows/artifact_meta.py` (the 19 named functions plus internal helper `_read_log_state_at`, which sits between `read_path_at` and `read_at`) and `legacy_context` (preserving `_SCAN_ONCE_LEGACY_CTX` and `_resolved_records_dir`) now call `_meta_state_root(ctx)`:
    ```diff
    diff --git a/agent_workflows/artifact_meta.py b/agent_workflows/artifact_meta.py
    index 7760aaa08..606a81e37 100644
    --- a/agent_workflows/artifact_meta.py
    +++ b/agent_workflows/artifact_meta.py
    @@ -3974,6 +3974,49 @@ def _scan_repo_root(ctx: Any, records_root: Path) -> Optional[Path]:
         return _proj_ctx.record_git_root(records_root)


    +def _meta_state_root(ctx: Any) -> Path:
    +    """Resolve the state root for artifact metadata locks, operation journals, and index.db.
    +    ...
    +    """
    +    state = Path(ctx.logical_roots["state"])
    +    target_repo = getattr(ctx, "target_repo", None)
    +    if not target_repo:
    +        return state
    +    try:
    +        default_in_target_state = (
    +            Path(target_repo).resolve() / ".aw" / "state"
    +        ).resolve()
    +        is_default_in_target = state.resolve() == default_in_target_state
    +    except OSError:
    +        return state
    +    if not is_default_in_target:
    +        return state
    +    rec_prov = (getattr(ctx, "provenance", None) or {}).get("records_backend")
    +    rec_src = (
    +        rec_prov.get("source")
    +        if isinstance(rec_prov, dict)
    +        else getattr(rec_prov, "source", None)
    +    )
    +    if getattr(ctx, "records_backend", None) == _proj_ctx.RecordsBackend.HOME.value and (
    +        rec_src in ("project_durable_config", "machine_local_binding")
    +        or getattr(ctx, "delivery_mode", None) == "clean-delta"
    +    ):
    +        effective_aw_home = getattr(ctx, "effective_aw_home", None)
    +        project_id = getattr(ctx, "project_id", None)
    +        if effective_aw_home and project_id:
    +            return Path(effective_aw_home) / "projects" / project_id / "state"
    +    return state
    @@ -5852,7 +5895,7 @@ def read(id6: str, *, project_context: Any = None) -> State:
    -    state_root = Path(ctx.logical_roots["state"])
    +    state_root = _meta_state_root(ctx)
    # Same replacement applied in history, last_history_batch, resolve, query, query_lineage,
    # body_metrics_batch, query_research_citations, _open_existing_staleness_db,
    # query_review_files, query_review_file_paths, query_unindexed_record_files, review_rows,
    # resolve_mirror_at, read_path_at, _read_log_state_at, read_at, append, create, and repair.
    @@ -8227,25 +8270,12 @@ def legacy_context(repo_root: Union[str, Path]) -> Any:
             resolved_rec_path = Path(resolved.logical_roots["records"]).resolve()
             resolved_records_dir = str(resolved_rec_path)
             if resolved_rec_path == records_res:
    -            cand_state = Path(resolved.logical_roots["state"])
    -            ...
    -                state = cand_state
    +            state = _meta_state_root(resolved)
    ```
    Python parity verification output:
    ```text
    home: legacy=<AW_HOME>/projects/home_repo-11e6e5/state meta_cli=<AW_HOME>/projects/home_repo-11e6e5/state _meta_state_root=<AW_HOME>/projects/home_repo-11e6e5/state equal=True
    companion: legacy=<target>/.aw/state meta_cli=<target>/.aw/state _meta_state_root=<target>/.aw/state equal=True
    home_ext_override: legacy=<base>/ext_state meta_cli=<base>/ext_state _meta_state_root=<base>/ext_state equal=True
    home_in_target_override: legacy=<target>/custom-in-target-state meta_cli=<target>/custom-in-target-state _meta_state_root=<target>/custom-in-target-state equal=True
    repository: legacy=<target>/.aw/state meta_cli=<target>/.aw/state _meta_state_root=<target>/.aw/state equal=True
    unconfigured: legacy=<target>/.aw/state meta_cli=<target>/.aw/state _meta_state_root=<target>/.aw/state equal=True
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/meta_cli.py` showing `meta_context` delegating to `agent_workflows/artifact_meta.py::legacy_context`, plus pasted output showing `meta_cli.meta_context(target).state_root == Path(artifact_meta.legacy_context(target).logical_roots["state"])` for stored `records_backend: "home"`, `companion`, explicit `local.json` `state_root` (external and in-target), and `repository`-backed repos.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/meta_cli.py b/agent_workflows/meta_cli.py
    index e05ad0046..a09894026 100644
    --- a/agent_workflows/meta_cli.py
    +++ b/agent_workflows/meta_cli.py
    @@ -74,24 +74,14 @@ class MetaContext:
     def meta_context(repo_root: Path) -> MetaContext:
         """Build the `artifact_meta` project context for ``repo_root``.

    -    The records root is the one every other record verb reads (`project_context.project_records_dir`,
    -    which honors a stored records placement and otherwise uses `<repo>/.aw/records`), so `aw show`
    -    and `aw index rebuild` look at the same tree `aw find` does. The state root comes from the full
    -    project-context resolver, falling back to `<repo>/.aw/state` if that resolver refuses.
    +    Delegates to `artifact_meta.legacy_context` so `aw show`, `aw index rebuild`, and every
    +    metadata reader and writer share identical `records` and `state` roots across every
    +    records backend (`home`, `companion`, `repository`, `repository-untracked`,
    +    `clean-delta`, explicit `local.json` `state_root` overrides, and unconfigured repos).
         """
    -    from agent_workflows import project_context as _pc
    -
    -    root = Path(repo_root).resolve()
    -    records = Path(_pc.project_records_dir(root))
    -    state: Optional[Path] = None
    -    with contextlib.suppress(Exception):
    -        state = Path(
    -            _pc.resolve_project_context(target_repo=str(root)).logical_roots["state"]
    -        )
    -    if state is None:
    -        state = root / ".aw" / "state"
    +    ctx = _meta.legacy_context(repo_root)
         return MetaContext(
    -        logical_roots={"records": str(records), "state": str(state)}, repo_root=root
    +        logical_roots=dict(ctx.logical_roots), repo_root=ctx.repo_root
         )
    ```
    Parity output for `meta_cli.meta_context(target).state_root == Path(artifact_meta.legacy_context(target).logical_roots["state"])`:
    ```text
    home: legacy=<AW_HOME>/projects/home_repo-11e6e5/state meta_cli=<AW_HOME>/projects/home_repo-11e6e5/state _meta_state_root=<AW_HOME>/projects/home_repo-11e6e5/state equal=True
    companion: legacy=<target>/.aw/state meta_cli=<target>/.aw/state _meta_state_root=<target>/.aw/state equal=True
    home_ext_override: legacy=<base>/ext_state meta_cli=<base>/ext_state _meta_state_root=<base>/ext_state equal=True
    home_in_target_override: legacy=<target>/custom-in-target-state meta_cli=<target>/custom-in-target-state _meta_state_root=<target>/custom-in-target-state equal=True
    repository: legacy=<target>/.aw/state meta_cli=<target>/.aw/state _meta_state_root=<target>/.aw/state equal=True
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -o addopts="" -v tests/test_records_root_accessor.py` output showing all tests including `test_home_records_reproduction_backlog` and every added lock-location, `backlog note`, `specs new`, `aw show`, `aw index rebuild`, direct `ProjectContext` `artifact_meta.query`, and parity test PASSED (0 failures, 0 errors, 0 skips), `rg -n "^(import|from) (inspect|ast)\b" tests/test_records_root_accessor.py` exiting 1 (no code-pinning tests), plus the pasted failure output from the `_meta_state_root` mutation proof (showing `?? .aw/state/` or `<target>/.aw/state` creation) and the subsequent restored pass output.
  - Observed evidence:
    Mutation proof (temporarily making `_meta_state_root` return `Path(ctx.logical_roots["state"])` unconditionally):
    ```text
    collected 25 items / 22 deselected / 3 selected
    tests/test_records_root_accessor.py::test_home_records_reproduction_backlog FAILED [ 33%]
    tests/test_records_root_accessor.py::test_home_records_direct_project_context_query_uses_aw_home_state FAILED [ 66%]
    tests/test_records_root_accessor.py::test_home_records_show_and_index_rebuild_clean_target FAILED [100%]
    AssertionError: Target working tree not clean:
      ?? .aw/state/
    AssertionError: artifact_meta.query created target/.aw/state/index.db
    AssertionError: aw show created target/.aw/state/index.db
    ======================= 3 failed, 22 deselected in 1.76s =======================
    ```
    Restored pass output (`python3 -m pytest -o addopts="" -v tests/test_records_root_accessor.py`, seed 879095496):
    ```text
    collected 25 items
    tests/test_records_root_accessor.py::test_home_records_runner_discovery PASSED [  4%]
    tests/test_records_root_accessor.py::test_home_records_backlog_new_lock_under_aw_home PASSED [  8%]
    tests/test_records_root_accessor.py::test_accessor_companion PASSED      [ 12%]
    tests/test_records_root_accessor.py::test_accessor_cache_invalidation PASSED [ 16%]
    tests/test_records_root_accessor.py::test_accessor_local_json_only_home PASSED [ 20%]
    tests/test_records_root_accessor.py::test_home_records_specs_new_clean_target PASSED [ 24%]
    tests/test_records_root_accessor.py::test_accessor_repository_untracked PASSED [ 28%]
    tests/test_records_root_accessor.py::test_home_records_prompts_index_refuses_absent_dir PASSED [ 32%]
    tests/test_records_root_accessor.py::test_home_records_direct_project_context_query_uses_aw_home_state PASSED [ 36%]
    tests/test_records_root_accessor.py::test_accessor_stored_project_json_no_records_backend_no_preset PASSED [ 40%]
    tests/test_records_root_accessor.py::test_home_records_find_attention_check PASSED [ 44%]
    tests/test_records_root_accessor.py::test_legacy_and_meta_context_state_parity PASSED [ 48%]
    tests/test_records_root_accessor.py::test_accessor_home PASSED           [ 52%]
    tests/test_records_root_accessor.py::test_accessor_stored_completely_clean_target_no_records_key PASSED [ 56%]
    tests/test_records_root_accessor.py::test_bare_unconfigured_repo_parity PASSED [ 60%]
    tests/test_records_root_accessor.py::test_accessor_home_stored_config PASSED [ 64%]
    tests/test_records_root_accessor.py::test_is_ignored_path_external_records PASSED [ 68%]
    tests/test_records_root_accessor.py::test_home_records_backlog_note_clean_target_and_lock PASSED [ 72%]
    tests/test_records_root_accessor.py::test_home_records_reproduction_prompts_index PASSED [ 76%]
    tests/test_records_root_accessor.py::test_home_records_reproduction_history_sidecar PASSED [ 80%]
    tests/test_records_root_accessor.py::test_home_records_reproduction_specs PASSED [ 84%]
    tests/test_records_root_accessor.py::test_accessor_repository PASSED     [ 88%]
    tests/test_records_root_accessor.py::test_home_records_show_and_index_rebuild_clean_target PASSED [ 92%]
    tests/test_records_root_accessor.py::test_accessor_unconfigured PASSED   [ 96%]
    tests/test_records_root_accessor.py::test_home_records_reproduction_backlog PASSED [100%]
    ============================== 25 passed in 8.98s ==============================
    ```
    `rg -n "^(import|from) (inspect|ast)\b" tests/test_records_root_accessor.py` exited with code `1` (zero matches).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the actual summary line of `python3 -m pytest -o addopts="" tests/test_records_root_accessor.py tests/test_artifact_meta_write.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_shapes.py tests/test_index_rebuild.py tests/test_project_layout.py tests/test_writers_obligations.py`, the actual summary line of bare `python3 -m pytest`, and the clean output of `aw sanitize --agent` showing `"outcome":"clean"`.
  - Observed evidence:
    - Targeted 8 modules (`python3 -m pytest -o addopts="" tests/test_records_root_accessor.py tests/test_artifact_meta_write.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_shapes.py tests/test_index_rebuild.py tests/test_project_layout.py tests/test_writers_obligations.py`): `============================= 113 passed in 12.70s =============================`
    - Core test suite (`aw suite`, running bare `python3 -m pytest` with bounded xdist workers): `3209 passed, 1 skipped, 11 warnings in 89.53s (0:01:29)`
    - Sanitizer (`aw sanitize --agent`): `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11296,"findings":0,"evidence":["leak-scan"],"next":null}`
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 28reh-guc14`, e.g. `aw ipd set approved 28reh-guc14 --by-human`) and after all blocking open questions are resolved, under the repository execution contract:
- Isolation and ordering: execute in an isolated worktree via `aw work begin 28reh-guc14` (or under `aw oc run` / `aw agy run`), then perform E-01..E-04 in order.
- Scope fence: modify only `scope_paths` files (recorded in `.aw/records/meta/28reh-guc14.jsonl`, inspected with `aw show 28reh-guc14`) unless an additional edit is genuinely required; justify any out-of-scope edit with `--scope-reason` and any unmodified declared path with `--scope-ack` (do not stop over scope variance; stop only on an unresolvable concurrent-edit conflict or missing prerequisite symbols).
- Shared-checkout safety: uncommitted changes and untracked files you did not create are not yours; never revert, stage, commit, discard, or clean up another party's work.
- Commits and pushing: commit only files you changed through `aw commit 28reh-guc14 -- <paths>` (never `git add -A`, bare `git add`, or `git commit -a`; never push or tag without an explicit human directive).
- Verification honesty (hard MUST): paste the actual runner output for every `V-*` item; write no code-pinning tests (`inspect`/`ast`/source-reading assertions).
- Lifecycle transition: never hand-`git mv` this plan to `.aw/records/plans/executed/`. When executing under `aw oc run` or `aw agy run`, the runner owns the begin receipt and self-finalizes; leave the plan in `.aw/records/plans/pending/`. In a standalone session, start with `aw ipd begin 28reh-guc14 --actor <agent/model>` and transition to `.aw/records/plans/executed/` after the evidence commit only via `aw ipd finalize 28reh-guc14 --actor <agent/model> --message "<summary>" --apply` once every `E-*` reads `performed`, every `V-*` reads `pass`, and `aw ipd lint --phase pre-transition 28reh-guc14` reports conforming. Inherits `blocks_release: next` and `from_backlog: 76wuk-xij49` (in `.aw/records/meta/28reh-guc14.jsonl`, inspected with `aw show 28reh-guc14`) from backlog item `76wuk-xij49`.
