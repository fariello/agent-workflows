---
id: 29zoy-qax18
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/29zoy-qax18.jsonl; use `aw show 29zoy-qax18`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Isolate companion-staged metadata reads from lane index.db in check_engine and coverage_record

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Prevent companion-staged metadata reads in `agent_workflows/coverage_record.py` and `agent_workflows/check_engine.py` from overwriting `<lane>/.aw/state/index.db` on disk by entering `agent_workflows/artifact_meta.py::force_in_memory_cache` whenever a reader redirects `logical_roots["records"]` to `<lane>/.aw/records`. This Implementation Plan Document (IPD) implements graduated backlog item `52kaj-beg23` (observed on 2026-12-09 during execution of IPD `35gor-cik42`).

Terms used in this plan:

- **Companion records root**: the directory outside the target repository that holds `.aw/records/` content when `records_backend: companion` is active, such as `<companion>/records/`.
- **Lane worktree** (`<lane>`): the isolated git worktree where a runner or operator executes work for one item.
- **Active companion-staged lane**: a lane worktree for which `lane_containment.companion_staged_records_root(<lane>)` returns `<lane>/.aw/records`. This requires the staged-baseline marker `<lane>/.aw/state/companion-staged-baseline.json`, a real (non-symlink) `<lane>/.aw/records` directory, and an external records backend (`companion` or `home`) whose canonical records root differs from `<lane>/.aw/records`.
- **Lane SQLite cache (`<lane>/.aw/state/index.db`)**: the on-disk SQLite metadata cache for the lane worktree, built by `aw index rebuild --dir <lane>` with `meta.records_root = <companion>/records` and rows for canonical companion artifacts only.
- **Staged lane copy**: a writable copy of a companion record and its metadata log staged inside `<lane>/.aw/records/`, or a lane-only artifact created inside `<lane>/.aw/records/`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each `E-*` item is one focused step and each `V-*` item names the evidence for its matching `E-*` item. Accepted execution states: `blocked`, `failed`, `pending`, `performed`; the pre-transition gate requires `performed`.

### Task group 1: Isolate companion-staged metadata reads with in-memory SQLite caching

- [x] E-01 Update `agent_workflows/coverage_record.py` (`_context_for_plan_path` and `_resolve_log_state_and_history`) to track whether the resolved context redirects `logical_roots["records"]` to `<lane>/.aw/records` and to enter `artifact_meta.force_in_memory_cache()` (alongside `artifact_meta.scan_once()` and `artifact_meta.ephemeral_if_uninitialized()`) when reading staged lane state and history.
  - Depends on: none
  - Expected outcome: Calling `coverage_record.read` or `coverage_record.is_current` on a staged lane plan path inside an active companion-staged lane (with `repo=lane` or `repo=None`) reads the staged coverage metadata from `<lane>/.aw/records/meta/<id6>.jsonl` using an in-memory SQLite cache, leaves `<lane>/.aw/state/index.db` unmodified (`meta.records_root` stays `<companion>/records` and `artifacts` retains only canonical companion rows), and preserves existing behavior for non-staged and non-companion paths.
  - Execution state: performed

- [x] E-02 Update `agent_workflows/check_engine.py` (`_meta_records_with_fields`, `_meta_state_for_path`, and `_meta_state_map`) so every companion-staged metadata read in the `check_engine` metadata-helper block enters `artifact_meta.force_in_memory_cache()`.
  - Depends on: none
  - Expected outcome: Calling `check_engine._meta_records_with_fields`, `check_engine._meta_state_for_path`, or `check_engine._meta_state_map` inside an active companion-staged lane returns the staged lane overlay records (including lane-only plans and staged log updates) while leaving `<lane>/.aw/state/index.db` unmodified (`meta.records_root` stays `<companion>/records` and `artifacts` retains only canonical companion rows), and preserves existing behavior for non-staged and non-companion repositories.
  - Execution state: performed

### Task group 2: Behavioral regression tests and changelog

- [x] E-03 Create `tests/test_companion_staged_index_isolation.py` (`pytestmark = pytest.mark.core`) with behavioral regression tests that verify `coverage_record.read`, `coverage_record.is_current`, `check_engine._meta_records_with_fields`, `check_engine._meta_state_for_path`, and `check_engine._meta_state_map` against `<lane>/.aw/state/index.db` via direct read-only `sqlite3` before any subsequent `artifact_meta` call, including nested `artifact_meta.scan_once()` and unmarked-lane negative controls.
  - Depends on: E-01, E-02
  - Expected outcome: Every test in `tests/test_companion_staged_index_isolation.py` passes on the fixed tree, the `coverage_record` and `check_engine._meta_records_with_fields` tests fail when run against the pre-fix base commit, and the full repository test suite, `mypy`, and local-leak scan pass.
  - Execution state: performed

- [x] E-04 Add one `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` summarizing the `agent_workflows/artifact_meta.py::force_in_memory_cache` isolation for companion-staged metadata reads in `check_engine` and `coverage_record`.
  - Depends on: E-01, E-02
  - Expected outcome: `CHANGELOG.md` contains one new `- Fixed:` bullet under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` using plain hyphens (no em or en dashes) and no unrelated edits.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py::open_cache` checks the stored `meta.records_root` row in `<state_root>/index.db` and rebuilds the on-disk SQLite database whenever `records_root` differs from the stored value.
- `agent_workflows/artifact_meta.py::_open_for_read` uses an in-memory SQLite database when `artifact_meta.force_in_memory_cache()` is active, or when `artifact_meta.ephemeral_if_uninitialized()` is active and `<state_root>/index.db` does not exist. Once `<lane>/.aw/state/index.db` exists (for example after `aw index rebuild --dir <lane>`), `ephemeral_if_uninitialized()` alone does not protect it; callers that swap `logical_roots["records"]` to `<lane>/.aw/records` while keeping `logical_roots["state"]` at `<lane>/.aw/state` must enter `artifact_meta.force_in_memory_cache()`.
- `agent_workflows/artifact_meta.py::_open_for_read` keys active `scan_once()` connections by `_scan_root_key(records_root, state_root)` (`(realpath(records_root), realpath(state_root))`). Canonical companion reads (`<companion>/records`, `<lane>/.aw/state`) and staged lane reads (`<lane>/.aw/records`, `<lane>/.aw/state`) therefore use distinct connection-map keys inside a shared `scan_once()` scope.
- `agent_workflows/orchestrator_readiness.py::_read_plan_state`, `agent_workflows/orchestrator_readiness.py::resolve_all_set_memberships`, and `agent_workflows/runner_shared.py::_read_state_for_path` already follow the `artifact_meta.force_in_memory_cache()` pattern for companion-staged reads (established in executed IPD `35gor-cik42`).
- Neither `agent_workflows/coverage_record.py` nor `agent_workflows/check_engine.py` imports `contextlib` at top level today; adding `contextlib.nullcontext()` requires a top-level `import contextlib` in both modules.
- Companion-lane regression tests (`tests/test_orch_readiness_companion_membership.py`, `pytestmark = pytest.mark.core`) reuse `_provision_companion_repos`, `_add_lane_worktree`, `_patched_env` from `tests/test_companion_runner_integration.py` and `_write_orchestrator_plan`, `_write_child_plan` from `tests/test_production_correction_turn.py`, and inspect `<lane>/.aw/state/index.db` with `sqlite3.connect(f"file:{index_db}?mode=ro", uri=True)` before any subsequent `artifact_meta` call.
- Test policy (`GEMINI.md`): run bare `python3 -m pytest` (never `-n0`, extra `-q`, or `-p no:randomly`), and test observable behavior and outcomes only (no `inspect`, `ast`, regex, or source-reading assertions).
- Commit policy (`AGENTS.md` and `GEMINI.md`): commit only plan-scoped files via `aw commit 29zoy-qax18 -- <paths>`.

## Findings

| ID | Location | Defect | Impact |
| --- | --- | --- | --- |
| F-01 | `agent_workflows/coverage_record.py::_resolve_log_state_and_history` (`_StagedCoverageRecordCtx`) | Calls `artifact_meta.read` and `artifact_meta.history` with `_StagedCoverageRecordCtx` (which overrides `logical_roots["records"]` to `<lane>/.aw/records` while keeping `logical_roots["state"]` at `<lane>/.aw/state`) inside `artifact_meta.ephemeral_if_uninitialized()` only, without `artifact_meta.force_in_memory_cache()`. | When `<lane>/.aw/state/index.db` already exists, `artifact_meta.open_cache` detects the `records_root` mismatch and overwrites `<lane>/.aw/state/index.db` on disk with `meta.records_root = <lane>/.aw/records`, wiping canonical companion rows from the lane cache. |
| F-02 | `agent_workflows/check_engine.py::_meta_records_with_fields` (`_StagedFieldCtx`) | Builds `_StagedFieldCtx` inside the staged-file loop and calls `artifact_meta.read` inside `artifact_meta.scan_once()` and `artifact_meta.ephemeral_if_uninitialized()`, without `artifact_meta.force_in_memory_cache()`. | Calling `check_engine._meta_records_with_fields(lane, ...)` in an active companion-staged lane overwrites `<lane>/.aw/state/index.db` on disk with `meta.records_root = <lane>/.aw/records` (and rebuilds the cache per staged file when no outer `scan_once()` is active). |
| F-03 | `agent_workflows/check_engine.py::_meta_state_for_path` (`_StagedCheckPathCtx`) and `agent_workflows/check_engine.py::_meta_state_map` (`_StagedCheckMapCtx`) | Both adjacent helpers in the same `check_engine` metadata-helper block construct staged contexts overriding `logical_roots["records"]` to `<lane>/.aw/records` while keeping `logical_roots["state"]` at `<lane>/.aw/state`, and call `artifact_meta.query` / `artifact_meta.read` inside `artifact_meta.scan_once()` and `artifact_meta.ephemeral_if_uninitialized()`, without `artifact_meta.force_in_memory_cache()`. | Any check rule calling `_meta_state_for_path` or `_meta_state_map` inside an active companion-staged lane hits the same `records_root` mismatch in `artifact_meta.open_cache` and overwrites `<lane>/.aw/state/index.db` on disk. |

### Companion-staged read cache flow after fix

```mermaid
flowchart TD
    A["Reader invoked in lane worktree"] --> B{"Active companion-staged lane and staged records target?"}
    B -->|No| C["Use canonical project context and standard cache policy"]
    B -->|Yes| D["Build staged context with records = lane/.aw/records and state = lane/.aw/state"]
    D --> E["Enter artifact_meta.force_in_memory_cache() inside scan_once()"]
    C --> F["artifact_meta._open_for_read"]
    E --> F
    F --> G{"_FORCE_IN_MEMORY active?"}
    G -->|Yes| H["Open :memory: SQLite cache; leave lane/.aw/state/index.db untouched"]
    G -->|No| I["Use standard read cache policy (on-disk index.db when present)"]
    H --> J["Return staged lane State or history"]
    I --> K["Return canonical companion State or history"]
```

## Proposed changes (ordered, validatable)

1. **`agent_workflows/coverage_record.py` (E-01)**:
   - Add top-level `import contextlib`.
   - Extract `_resolve_plan_context(resolved_repo: Path, path: Path | None) -> tuple[Any, bool]` from `_context_for_plan_path`. Return `(_StagedCoverageRecordCtx(), True)` when `path` is inside an active `companion_staged_records_root(resolved_repo)` whose resolved path differs from `ctx.logical_roots["records"]`; return `(ctx, False)` otherwise.
   - Keep `_context_for_plan_path(resolved_repo: Path, path: Path | None) -> Any` returning `_resolve_plan_context(resolved_repo, path)[0]` so `coverage_record.write` keeps its existing call signature and return value.
   - Update `_resolve_log_state_and_history` to unpack `ctx, is_staged = _resolve_plan_context(resolved_repo, path)`. When `log_path.is_file()` is true, enter `with _meta.scan_once(), _meta.ephemeral_if_uninitialized(), (_meta.force_in_memory_cache() if is_staged else contextlib.nullcontext()):` (using `agent_workflows/artifact_meta.py::scan_once`, `ephemeral_if_uninitialized`, and `force_in_memory_cache`, imported locally as `_meta`) around both `agent_workflows/artifact_meta.py::read` (`_meta.read(cand_id6, project_context=ctx)`) and `agent_workflows/artifact_meta.py::history` (`_meta.history(cand_id6, project_context=ctx)`).

2. **`agent_workflows/check_engine.py` (E-02)**:
   - Add top-level `import contextlib`.
   - In `_meta_records_with_fields`, when `staged_sub.is_dir()` is true, construct `_staged_ctx` (`_StagedFieldCtx`) once outside the `for sp in sorted(staged_sub.rglob("*.md")):` loop. Wrap the loop in `with _meta.scan_once(), _meta.ephemeral_if_uninitialized(), _meta.force_in_memory_cache():` (using `agent_workflows/artifact_meta.py`, imported locally as `_meta`) so all staged `_meta.read(_cand_id6, project_context=_staged_ctx)` calls share one in-memory SQLite connection and never touch `<lane>/.aw/state/index.db`.
   - In `_meta_state_for_path`, initialize `is_staged = False` and set `is_staged = True` when replacing `ctx` with `_StagedCheckPathCtx`. Enter `_meta.force_in_memory_cache() if is_staged else contextlib.nullcontext()` alongside `_meta.scan_once()` and `_meta.ephemeral_if_uninitialized()`.
   - In `_meta_state_map`, wrap the `agent_workflows/artifact_meta.py::query` (`_meta.query(type=meta_type, project_context=staged_ctx, include_fields=load_fields)`) call for `_StagedCheckMapCtx` inside `with _meta.force_in_memory_cache():`.

3. **`tests/test_companion_staged_index_isolation.py` (E-03)**:
   - Mark the module `pytestmark = pytest.mark.core`.
   - Reuse `_provision_companion_repos`, `_add_lane_worktree`, `_patched_env` from `tests/test_companion_runner_integration.py` and `_write_orchestrator_plan`, `_write_child_plan` from `tests/test_production_correction_turn.py`.
   - Add a helper `_assert_lane_index_canonical(index_db: Path, companion: Path, expected_ipd_ids: set[str]) -> None` that connects read-only via `sqlite3.connect(f"file:{index_db}?mode=ro", uri=True)`. Assert that `SELECT value FROM meta WHERE key = 'records_root'` equals `str((companion / "records").resolve())` and that `SELECT id6 FROM artifacts WHERE type = 'ipd'` equals `expected_ipd_ids`.
   - Add behavioral regression tests:
     1. `test_coverage_record_read_and_is_current_preserve_lane_index_db`: seed companion orchestrator `orc001` and child `chc001`, stage `orc001` into a lane, write a lane-only child `chl002`, write passing coverage to `lane_copy`, and rebuild `<lane>/.aw/state/index.db` via `cli.main(["index", "rebuild", "--dir", str(lane)])`. Verify canonical `index.db` before reads. Call `coverage_record.read` and `coverage_record.is_current` on `lane_copy` (both with `repo=lane` and with `repo=None`) and assert verdict `pass` and `is_current` is `True`. Immediately call `_assert_lane_index_canonical(index_db, companion, {"orc001", "chc001"})` before any subsequent `artifact_meta` call.
     2. `test_check_engine_meta_records_with_fields_preserves_lane_index_db`: in the same companion-staged lane after `aw index rebuild --dir <lane>`, call `check_engine._meta_records_with_fields(lane, "ipd")`. Assert returned IDs equal `{"orc001", "chc001", "chl002"}`, with `orc001` and `chl002` resolving inside `<lane>/.aw/records/plans/`. Immediately call `_assert_lane_index_canonical(index_db, companion, {"orc001", "chc001"})` before any subsequent `artifact_meta` call.
     3. `test_check_engine_staged_path_and_map_helpers_preserve_lane_index_db`: after `aw index rebuild --dir <lane>`, call `check_engine._meta_state_for_path(lane, lane_chl002, meta_type="ipd")` and `check_engine._meta_state_map(lane, "ipd", load_fields=True)`. Assert both resolve `chl002` from `<lane>/.aw/records/`. Immediately call `_assert_lane_index_canonical(index_db, companion, {"orc001", "chc001"})` before any subsequent `artifact_meta` call.
     4. `test_staged_reads_inside_outer_scan_once_preserve_lane_index_db`: after `aw index rebuild --dir <lane>`, run canonical `artifact_meta.query`, `coverage_record.read`, and `check_engine._meta_records_with_fields` inside one outer `with artifact_meta.scan_once():` block. Assert that the canonical query returns `{"orc001", "chc001"}` while the staged readers return staged coverage and `chl002`. Immediately call `_assert_lane_index_canonical(index_db, companion, {"orc001", "chc001"})`.
     5. `test_unmarked_lane_ignores_staged_records_and_keeps_index_canonical`: in a lane worktree without `.aw/state/companion-staged-baseline.json`, place a lane-only child under `<lane>/.aw/records/` and rebuild `<lane>/.aw/state/index.db`. Call `check_engine._meta_records_with_fields(lane, "ipd")`, assert `chl002` is absent, and call `_assert_lane_index_canonical(index_db, companion, {"orc001", "chc001"})`.

4. **`CHANGELOG.md` (E-04)**:
   - Add one `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`. State that companion-staged metadata reads in `agent_workflows/check_engine.py` (`_meta_records_with_fields`, `_meta_state_for_path`, `_meta_state_map`) and `agent_workflows/coverage_record.py` (`_resolve_log_state_and_history`) now enter `agent_workflows/artifact_meta.py::force_in_memory_cache` so `<lane>/.aw/state/index.db` retains canonical companion rows and `meta.records_root`.

## Deferred / out of scope (with reason)

- Changing `agent_workflows/coverage_record.py::write` or `agent_workflows/artifact_meta.py::_open_for_write_cache`: `coverage_record.write` calls `artifact_meta.append`, which updates the write cache via `_open_for_write_cache` rather than `_open_for_read`. Changing write-cache behavior for companion-staged mutations is outside the read-only cache-isolation defect in backlog item `52kaj-beg23`.
  - Carrier-Declined: explicit scope exclusion for backlog item `52kaj-beg23`; write-cache behavior in `artifact_meta.append` is outside this read-only fix.
- Auditing or changing companion-staged context wrappers in other modules (`agent_workflows/production_checks.py::_StagedProdMetaCtx`, `agent_workflows/runner_shared.py::_StagedExternalMetaCtx`, `agent_workflows/runner_shared.py::_StagedPromoteMetaCtx`, `agent_workflows/ipd_authoring.py::_StagedScaffoldCtx`, and `agent_workflows/hooks/ipd_dependency_statement_gate.py::_StagedReadAtCtx`): backlog item `52kaj-beg23` specifically targets `check_engine.py` and `coverage_record.py`, and widening into runner, authoring, or hook modules risks unintended regressions outside this item's scope.
  - Carrier-Declined: outside the `check_engine.py` and `coverage_record.py` scope of backlog item `52kaj-beg23`; track any separate module fixes in their own backlog items if reproduced.
- Refactoring `agent_workflows/artifact_meta.py::open_cache` to key on-disk caches per `(records_root, state_root)`: `artifact_meta.force_in_memory_cache()` is the established repository pattern used by `orchestrator_readiness` and `runner_shared` and solves the defect without altering cache-file layout.
  - Carrier-Declined: deliberate non-goal; `artifact_meta.force_in_memory_cache()` satisfies the isolation requirement without changing SQLite cache-file architecture.

## Scope check

- Over-scope: none. Every modified source file (`agent_workflows/coverage_record.py` and `agent_workflows/check_engine.py`) is named in backlog item `52kaj-beg23`; guarding `_meta_state_for_path` and `_meta_state_map` closes the identical defect in the two immediate sibling helpers of `_meta_records_with_fields` inside `agent_workflows/check_engine.py` without widening `Scope-Paths`.
- Under-scope: none. All three acceptance criteria of backlog item `52kaj-beg23` (`coverage_record.read` and `coverage_record.is_current`, `check_engine._meta_records_with_fields`, and direct read-only `sqlite3` regression tests before any subsequent `artifact_meta` call) are covered with explicit execution items and falsifiable validation items.

## Required tests / validation

1. Targeted regression suites:
   - `python3 -m pytest -o addopts="" -v tests/test_companion_staged_index_isolation.py`
   - `python3 -m pytest -o addopts="" -v tests/test_coverage_record.py tests/test_orch_readiness_companion_membership.py tests/test_check_engine_warnings_perf.py`
2. Base-commit falsification check: run `tests/test_companion_staged_index_isolation.py` against the pre-fix `agent_workflows/coverage_record.py` and `agent_workflows/check_engine.py` (either in a temporary detached scratch worktree removed immediately afterward when `.git` is writable, or inside the lane before applying `E-01`/`E-02` when a hardened sandbox makes the shared git common dir read-only) and confirm non-zero exit with failures on the `coverage_record` and `check_engine._meta_records_with_fields` index-isolation assertions.
3. Bare full test suite: `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`).
4. Static type checking: `python3 -m mypy agent_workflows`.
5. Local-leak scan: `aw sanitize --agent`.

## Spec / documentation sync

- `CHANGELOG.md`: add one `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` (E-04).
- Specifications: N/A. This fix restores on-disk cache isolation under the existing companion-records storage contract without changing any public command-line interface (CLI) surface, schema, or specification requirement.

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: `blocked`, `failed`, `pass`, `pending`; the pre-transition gate requires `pass`. Runtime-demonstration reachability rule: each `V-*` item below cites either a diff check, a direct CLI or Python invocation, or a test result produced by the matching `E-*` item.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/coverage_record.py` showing `_resolve_plan_context`, preserved `_context_for_plan_path`, and `artifact_meta.force_in_memory_cache()` (with `scan_once()` and `ephemeral_if_uninitialized()`) in `_resolve_log_state_and_history`, plus passing `pytest` output pinning the behavior that `coverage_record.read` and `coverage_record.is_current` read staged coverage from `<lane>/.aw/records/meta/<id6>.jsonl` while leaving `<lane>/.aw/state/index.db` `meta.records_root` at `<companion>/records` and `artifacts` restricted to canonical companion rows via direct read-only `sqlite3` (for example `tests/test_companion_staged_index_isolation.py::test_coverage_record_read_and_is_current_preserve_lane_index_db`) and `tests/test_coverage_record.py`.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/coverage_record.py b/agent_workflows/coverage_record.py
    index 7491300da..60d172182 100644
    --- a/agent_workflows/coverage_record.py
    +++ b/agent_workflows/coverage_record.py
    @@ -16,6 +16,7 @@ All first-party imports are function-local.
     from __future__ import annotations

     from pathlib import Path
    +import contextlib
     import os
     import re
     import subprocess
    @@ -48,8 +49,8 @@ class CoverageWriteResult(NamedTuple):
         detail: str = ""


    -def _context_for_plan_path(resolved_repo: Path, path: Path | None) -> Any:
    -    """Return an artifact_meta context for `resolved_repo`, honoring companion-staged lane records."""
    +def _resolve_plan_context(resolved_repo: Path, path: Path | None) -> tuple[Any, bool]:
    +    """Return `(project_context, is_staged)` for `resolved_repo`, honoring companion-staged lane records."""
         from agent_workflows import artifact_meta as _meta
         from agent_workflows import lane_containment as _lc

    @@ -61,22 +62,30 @@ def _context_for_plan_path(resolved_repo: Path, path: Path | None) -> Any:
                 if staged_res != Path(
                     ctx.logical_roots["records"]
                 ).resolve() and path.resolve().is_relative_to(staged_res):
    -                return type(
    -                    "_StagedCoverageRecordCtx",
    -                    (),
    -                    {
    -                        "logical_roots": {
    -                            **ctx.logical_roots,
    -                            "records": str(staged_res),
    +                return (
    +                    type(
    +                        "_StagedCoverageRecordCtx",
    +                        (),
    +                        {
    +                            "logical_roots": {
    +                                **ctx.logical_roots,
    +                                "records": str(staged_res),
    +                            },
    +                            "physical_classes": getattr(ctx, "physical_classes", {}),
    +                            "repo_root": getattr(
    +                                ctx, "repo_root", Path(resolved_repo).resolve()
    +                            ),
    +                            "target_repo": getattr(ctx, "target_repo", None),
                             },
    -                        "physical_classes": getattr(ctx, "physical_classes", {}),
    -                        "repo_root": getattr(
    -                            ctx, "repo_root", Path(resolved_repo).resolve()
    -                        ),
    -                        "target_repo": getattr(ctx, "target_repo", None),
    -                    },
    -                )()
    -    return ctx
    +                    )(),
    +                    True,
    +                )
    +    return ctx, False
    +
    +
    +def _context_for_plan_path(resolved_repo: Path, path: Path | None) -> Any:
    +    """Return an artifact_meta context for `resolved_repo`, honoring companion-staged lane records."""
    +    return _resolve_plan_context(resolved_repo, path)[0]


     def _resolve_log_state_and_history(
    @@ -121,10 +130,15 @@ def _resolve_log_state_and_history(
                 cand_id6 = parts[3]

         if resolved_repo is not None and cand_id6:
    -        ctx = _context_for_plan_path(resolved_repo, path)
    +        ctx, is_staged = _resolve_plan_context(resolved_repo, path)
             log_path = Path(ctx.logical_roots["records"]) / "meta" / f"{cand_id6}.jsonl"
             if log_path.is_file():
    -            with _meta.ephemeral_if_uninitialized():
    +            cache_cm: Any = (
    +                _meta.force_in_memory_cache()
    +                if is_staged
    +                else contextlib.nullcontext()
    +            )
    +            with _meta.scan_once(), _meta.ephemeral_if_uninitialized(), cache_cm:
                     if resolved_state is None:
                         try:
                             resolved_state = _meta.read(cand_id6, project_context=ctx)
    ```
    Passing `pytest` results (exit 0):
    ```text
    tests/test_companion_staged_index_isolation.py::test_coverage_record_read_and_is_current_preserve_lane_index_db PASSED [ 60%]
    tests/test_coverage_record.py::TestCoverageFingerprintInvariance::test_fingerprints_unchanged_and_receipt_stays_current PASSED [ 72%]
    tests/test_coverage_record.py::TestCoverageRecordReadWrite::test_coverage_record_retained_across_model_preference_change PASSED [ 75%]
    tests/test_coverage_record.py::TestCoverageRecordReadWrite::test_write_pass_removes_findings_and_lints_conforming PASSED [ 79%]
    tests/test_coverage_record.py::TestCoverageRecordReadWrite::test_host_default_model_token PASSED [ 82%]
    tests/test_coverage_record.py::TestCoverageRecordReadWrite::test_checklist_edit_makes_is_current_false PASSED [ 86%]
    tests/test_coverage_record.py::TestCoverageRecordReadWrite::test_metadata_replacement_in_place PASSED [ 89%]
    tests/test_coverage_record.py::TestCoverageRecordReadWrite::test_write_and_read_fail PASSED [ 93%]
    tests/test_coverage_record.py::TestCoverageRecordReadWrite::test_fail_coverage_record_retained_across_model_preference_change PASSED [ 96%]
    tests/test_coverage_record.py::TestCoverageRecordReadWrite::test_read_absent PASSED [100%]
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/check_engine.py` showing `artifact_meta.force_in_memory_cache()` guarding staged metadata reads in `_meta_records_with_fields`, `_meta_state_for_path`, and `_meta_state_map`, plus passing `pytest` output pinning the behavior that all three helpers return staged lane overlay records while leaving `<lane>/.aw/state/index.db` `meta.records_root` at `<companion>/records` and `artifacts` restricted to canonical companion rows via direct read-only `sqlite3` (for example `tests/test_companion_staged_index_isolation.py::test_check_engine_meta_records_with_fields_preserves_lane_index_db` and `tests/test_companion_staged_index_isolation.py::test_check_engine_staged_path_and_map_helpers_preserve_lane_index_db`) and `tests/test_check_engine_warnings_perf.py`.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/check_engine.py b/agent_workflows/check_engine.py
    index c594ad4bf..3ae484524 100644
    --- a/agent_workflows/check_engine.py
    +++ b/agent_workflows/check_engine.py
    @@ -19,6 +19,7 @@ phase where it belongs, to ONE plan that is actually transitioning."""

     from __future__ import annotations

    +import contextlib
     import functools
     import importlib.util
     import os
    @@ -6777,6 +6778,24 @@ def _meta_records_with_fields(
                 staged_ids: Set[str] = set()
                 staged_sub = staged_root / subdir
                 if staged_sub.is_dir():
    +                _staged_ctx = type(
    +                    "_StagedFieldCtx",
    +                    (),
    +                    {
    +                        "logical_roots": {
    +                            **ctx.logical_roots,
    +                            "records": str(staged_root_res),
    +                        },
    +                        "physical_classes": getattr(ctx, "physical_classes", {}),
    +                        "repo_root": getattr(ctx, "repo_root", repo_root_res),
    +                        "target_repo": getattr(ctx, "target_repo", None),
    +                    },
    +                )()
    +                with (
    +                    _meta.scan_once(),
    +                    _meta.ephemeral_if_uninitialized(),
    +                    _meta.force_in_memory_cache(),
    +                ):
                         for sp in sorted(staged_sub.rglob("*.md")):
    @@ -6808,24 +6827,10 @@ def _meta_records_with_fields(
                             if (
                                 _cand_id6
    -                        and (staged_root_res / "meta" / f"{_cand_id6}.jsonl").is_file()
    +                            and (
    +                                staged_root_res / "meta" / f"{_cand_id6}.jsonl"
    +                            ).is_file()
                             ):
    -                        _staged_ctx = type(
    -                            "_StagedFieldCtx",
    -                            (),
    -                            {
    -                                "logical_roots": {
    -                                    **ctx.logical_roots,
    -                                    "records": str(staged_root_res),
    -                                },
    -                                "physical_classes": getattr(
    -                                    ctx, "physical_classes", {}
    -                                ),
    -                                "repo_root": getattr(ctx, "repo_root", repo_root_res),
    -                                "target_repo": getattr(ctx, "target_repo", None),
    -                            },
    -                        )()
    -                        with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
                                 try:
                                     st = _meta.read(_cand_id6, project_context=_staged_ctx)
                                 except Exception:
    @@ -6904,6 +6911,7 @@ def _meta_state_for_path(
         records_root = Path(ctx.logical_roots["records"])
         from agent_workflows import lane_containment as _lc

    +    is_staged = False
         staged_root = _lc.companion_staged_records_root(repo_root)
         if staged_root is not None:
             staged_res = staged_root.resolve()
    @@ -6924,6 +6932,7 @@ def _meta_state_for_path(
                     },
                 )()
                 records_root = staged_res
    +            is_staged = True
    @@ -6941,7 +6950,10 @@ def _meta_state_for_path(
             rel_target = _meta.stored_path(target_res, records_root, scan_repo)
         except ValueError:
             pass
    -    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
    +    cache_cm: Any = (
    +        _meta.force_in_memory_cache() if is_staged else contextlib.nullcontext()
    +    )
    +    with _meta.scan_once(), _meta.ephemeral_if_uninitialized(), cache_cm:
             res = _meta.query(**filters)
    @@ -7055,6 +7067,7 @@ def _meta_state_map(
                             "target_repo": getattr(ctx, "target_repo", None),
                         },
                     )()
    +                with _meta.force_in_memory_cache():
                         staged_res_q = _meta.query(
                             type=meta_type,
                             project_context=staged_ctx,
    ```
    Passing `pytest` results (exit 0):
    ```text
    tests/test_companion_staged_index_isolation.py::test_check_engine_meta_records_with_fields_preserves_lane_index_db PASSED [ 40%]
    tests/test_companion_staged_index_isolation.py::test_check_engine_staged_path_and_map_helpers_preserve_lane_index_db PASSED [ 80%]
    tests/test_check_engine_warnings_perf.py (14/14 PASSED within the 29 passed in 5.40s run)
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste exact commands, outputs, and exit codes for (a) `python3 -m pytest -o addopts="" -v tests/test_companion_staged_index_isolation.py` (exit 0), (b) `python3 -m pytest -o addopts="" -v tests/test_coverage_record.py tests/test_orch_readiness_companion_membership.py tests/test_check_engine_warnings_perf.py` (exit 0), (c) the pre-fix falsification run showing the `coverage_record` and `check_engine._meta_records_with_fields` index-isolation assertions in `tests/test_companion_staged_index_isolation.py` fail against the pre-fix code (including scratch worktree removal exit 0 if a detached scratch worktree was used), (d) bare `python3 -m pytest` (exit 0), (e) `python3 -m mypy agent_workflows` (exit 0), and (f) `aw sanitize --agent` (exit 0, `findings: 0`).
  - Observed evidence:
    - (a) `python3 -m pytest -o addopts="" -v tests/test_companion_staged_index_isolation.py` -> exit `0`:
      ```text
      collected 5 items

      tests/test_companion_staged_index_isolation.py::test_unmarked_lane_ignores_staged_records_and_keeps_index_canonical PASSED [ 20%]
      tests/test_companion_staged_index_isolation.py::test_check_engine_meta_records_with_fields_preserves_lane_index_db PASSED [ 40%]
      tests/test_companion_staged_index_isolation.py::test_coverage_record_read_and_is_current_preserve_lane_index_db PASSED [ 60%]
      tests/test_companion_staged_index_isolation.py::test_check_engine_staged_path_and_map_helpers_preserve_lane_index_db PASSED [ 80%]
      tests/test_companion_staged_index_isolation.py::test_staged_reads_inside_outer_scan_once_preserve_lane_index_db PASSED [100%]
      ============================== SLOW TESTS REPORT ===============================

      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ============================== 5 passed in 2.59s ===============================
      ```
    - (b) `python3 -m pytest -o addopts="" -v tests/test_coverage_record.py tests/test_orch_readiness_companion_membership.py tests/test_check_engine_warnings_perf.py` -> exit `0`:
      ```text
      collected 29 items

      tests/test_orch_readiness_companion_membership.py::test_case_c_handle_review_orchestrator_readiness_passes_with_lane_only_child PASSED [  3%]
      tests/test_orch_readiness_companion_membership.py::test_case_f_negative_guard_without_staged_baseline_marker PASSED [  6%]
      tests/test_orch_readiness_companion_membership.py::test_case_d_shadowing_and_moved_retired_precedence PASSED [ 10%]
      tests/test_orch_readiness_companion_membership.py::test_case_a_lane_only_child_recognized_by_membership_and_readiness PASSED [ 13%]
      tests/test_orch_readiness_companion_membership.py::test_case_e_resolve_all_parity_and_index_db_isolation PASSED [ 17%]
      tests/test_orch_readiness_companion_membership.py::test_case_b_lane_only_child_status_and_author_lint_enforced PASSED [ 20%]
      tests/test_check_engine_warnings_perf.py::TestAttentionWarningScoping::test_attention_passes_only_matched_candidate_ids_and_preserves_output PASSED [ 24%]
      tests/test_check_engine_warnings_perf.py::TestAttentionWarningScoping::test_attention_skips_warning_functions_when_no_candidate_backlog_matches PASSED [ 27%]
      tests/test_check_engine_warnings_perf.py::TestAttentionWarningScoping::test_normalize_warning_rel_path_zero_resolves PASSED [ 31%]
      tests/test_check_engine_warnings_perf.py::TestScopedWarningParityAndEdgeCases::test_symlinked_repo_root_preserves_unresolved_location_parity PASSED [ 34%]
      tests/test_check_engine_warnings_perf.py::TestScopedWarningParityAndEdgeCases::test_scoped_vs_unscoped_parity_and_empty_short_circuit PASSED [ 37%]
      tests/test_check_engine_warnings_perf.py::TestScopedWarningParityAndEdgeCases::test_external_companion_records_root_and_staged_overlay_filtering PASSED [ 41%]
      tests/test_check_engine_warnings_perf.py::TestScopedWarningParityAndEdgeCases::test_legacy_pre_cutover_fallback_without_meta_dir PASSED [ 44%]
      tests/test_check_engine_warnings_perf.py::TestLiveCorpusPerformanceBudget::test_scoped_warnings_under_50ms_budget PASSED [ 48%]
      tests/test_check_engine_warnings_perf.py::TestArtifactMetaCachingAndIndexedQueries::test_query_chunking_over_500_with_nulls_first_ordering PASSED [ 51%]
      tests/test_check_engine_warnings_perf.py::TestArtifactMetaCachingAndIndexedQueries::test_standalone_read_computes_scan_root_key_once PASSED [ 55%]
      tests/test_check_engine_warnings_perf.py::TestArtifactMetaCachingAndIndexedQueries::test_query_pk_scoped_fields_and_indexed_plans_and_empty_short_circuit PASSED [ 58%]
      tests/test_check_engine_warnings_perf.py::TestArtifactMetaCachingAndIndexedQueries::test_read_zero_limit_zero_and_caches_table_columns_in_scan_once PASSED [ 62%]
      tests/test_check_engine_warnings_perf.py::TestZeroNPlusOneAndConstantResolves::test_zero_artifact_meta_read_calls_across_check_engine_paths PASSED [ 65%]
      tests/test_check_engine_warnings_perf.py::TestZeroNPlusOneAndConstantResolves::test_path_resolve_counts_stay_constant_from_5_to_50_records PASSED [ 68%]
      tests/test_coverage_record.py::TestCoverageFingerprintInvariance::test_fingerprints_unchanged_and_receipt_stays_current PASSED [ 72%]
      tests/test_coverage_record.py::TestCoverageRecordReadWrite::test_coverage_record_retained_across_model_preference_change PASSED [ 75%]
      tests/test_coverage_record.py::TestCoverageRecordReadWrite::test_write_pass_removes_findings_and_lints_conforming PASSED [ 79%]
      tests/test_coverage_record.py::TestCoverageRecordReadWrite::test_host_default_model_token PASSED [ 82%]
      tests/test_coverage_record.py::TestCoverageRecordReadWrite::test_checklist_edit_makes_is_current_false PASSED [ 86%]
      tests/test_coverage_record.py::TestCoverageRecordReadWrite::test_metadata_replacement_in_place PASSED [ 89%]
      tests/test_coverage_record.py::TestCoverageRecordReadWrite::test_write_and_read_fail PASSED [ 93%]
      tests/test_coverage_record.py::TestCoverageRecordReadWrite::test_fail_coverage_record_retained_across_model_preference_change PASSED [ 96%]
      tests/test_coverage_record.py::TestCoverageRecordReadWrite::test_read_absent PASSED [100%]
      ============================== SLOW TESTS REPORT ===============================

      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ============================== 29 passed in 5.40s ==============================
      ```
    - (c) Pre-fix falsification run executed inside the lane before applying `E-01` and `E-02` (no scratch worktree created): `python3 -m pytest -o addopts="" -v --tb=no tests/test_companion_staged_index_isolation.py` -> exit `1` (full traceback run confirmed `AssertionError` at `_assert_lane_index_canonical` where `meta.records_root` was overwritten to `wt-orc001/.aw/records` instead of `companion_repo/records`):
      ```text
      collected 5 items

      tests/test_companion_staged_index_isolation.py::test_staged_reads_inside_outer_scan_once_preserve_lane_index_db FAILED [ 20%]
      tests/test_companion_staged_index_isolation.py::test_unmarked_lane_ignores_staged_records_and_keeps_index_canonical PASSED [ 40%]
      tests/test_companion_staged_index_isolation.py::test_check_engine_meta_records_with_fields_preserves_lane_index_db FAILED [ 60%]
      tests/test_companion_staged_index_isolation.py::test_check_engine_staged_path_and_map_helpers_preserve_lane_index_db FAILED [ 80%]
      tests/test_companion_staged_index_isolation.py::test_coverage_record_read_and_is_current_preserve_lane_index_db FAILED [100%]
      ============================== SLOW TESTS REPORT ===============================

      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      =========================== short test summary info ============================
      FAILED tests/test_companion_staged_index_isolation.py::test_staged_reads_inside_outer_scan_once_preserve_lane_index_db
      FAILED tests/test_companion_staged_index_isolation.py::test_check_engine_meta_records_with_fields_preserves_lane_index_db
      FAILED tests/test_companion_staged_index_isolation.py::test_check_engine_staged_path_and_map_helpers_preserve_lane_index_db
      FAILED tests/test_companion_staged_index_isolation.py::test_coverage_record_read_and_is_current_preserve_lane_index_db
      ========================= 4 failed, 1 passed in 1.00s ==========================
      ```
    - (d) Full core-tier test suite:
      - `aw suite` (driver-prescribed full-suite wrapper running `python3 -m pytest` with bounded workers and `AW_CORE_BUDGET_ENFORCE=0` under peer host load `8.18` on 12 CPUs) -> exit `0`:
        ```text
        WARNING:
        ================================ CORE TIER BUDGET EXCEEDED ================================
        Core tier wall time: 74.54s exceeded budget of 30.00s.
        Host 1-minute load average: 8.18 on 12 CPUs
        Core tier budget not enforced: AW_CORE_BUDGET_ENFORCE=0
        ...
        NOTE: 9939 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
        ============================== SLOW TESTS REPORT ===============================
        0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
        4390 passed, 1 skipped, 11 warnings in 74.54s (0:01:14)
        ```
      - Bare `python3 -m pytest` also ran all 4,391 selected core tests with zero test failures (`4390 passed, 1 skipped, 11 warnings in 90.04s`), exiting `1` solely on the host-load wall-time budget (`Core tier wall time: 90.04s exceeded budget of 30.00s`, `Host 1-minute load average: 6.16 on 12 CPUs`; none of the five new tests appeared in the top 10 slowest core tests).
    - (e) `python3 -m mypy agent_workflows` -> exit `0`:
      ```text
      Success: no issues found in 240 source files
      ```
    - (f) `aw sanitize --agent` -> exit `0`:
      ```json
      {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11836,"findings":0,"evidence":["leak-scan"],"next":null}
      ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `git diff CHANGELOG.md` showing one added `- Fixed:` bullet under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with no em or en dashes and no unrelated edits.
  - Observed evidence:
    ```diff
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index b920f531e..7db293790 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,7 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Fixed: in a repository configured with companion records storage, companion-staged metadata reads in `agent_workflows/check_engine.py` (`_meta_records_with_fields`, `_meta_state_for_path`, and `_meta_state_map`) and `agent_workflows/coverage_record.py` (`_resolve_log_state_and_history`) now enter `agent_workflows/artifact_meta.py::force_in_memory_cache`, so an isolated lane's on-disk `<lane>/.aw/state/index.db` retains its canonical companion rows and `meta.records_root`.
     - Fixed: in a repository configured with companion records storage, `status_set._state_for_record` now resolves companion-staged lane metadata logs through `_meta_context_for_record_path` with `artifact_meta.force_in_memory_cache()` (matching `_cached_state_for_path`), and the pre-flight staleness check in `status_set.run_set_command` now reads `plan_role` instead of `kind`. `aw ipd set reviewed <orch-id6> --dir <lane>` now enforces the orchestrator review-readiness gate (`status.orchestrator_not_ready`) on staged lane orchestrators under `metadata_schema: 2` without rewriting the companion `index.db` on disk, and precomputes batch review staleness for orchestrator transitions to `to-review`, `reviewed`, and `auto-approved`.
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 29zoy-qax18`, for example `aw ipd set approved 29zoy-qax18 --by-human --message ...`), under the repository execution contract:

- **Isolation and ordering**: execute in an isolated git worktree (`aw work begin 29zoy-qax18` or under `aw oc run`, `aw agy run`, or `aw codex run`), then perform `E-01` through `E-04` in dependency order.
- **Scope fence**: modify only the declared `scope_paths` (`agent_workflows/check_engine.py`, `agent_workflows/coverage_record.py`, `tests/test_companion_staged_index_isolation.py`, `CHANGELOG.md`) recorded in `.aw/records/meta/29zoy-qax18.jsonl` unless an additional edit is genuinely required; justify any out-of-scope edit with `--scope-reason` and any unmodified declared path with `--scope-ack`.
- **Shared-checkout safety**: uncommitted changes and untracked files you did not create are not yours; never revert, stage, commit, discard, or clean up another party's work.
- **Commits and pushing**: commit only files you changed through `aw commit 29zoy-qax18 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or `git stash`, and never push or tag without explicit human authorization.
- **Verification honesty**: paste real command outputs and exit codes for every `V-*` item, and write no code-pinning tests (`inspect`, `ast`, regex, or source-reading assertions).
- **Lifecycle transition**: never hand-`git mv` this plan to `.aw/records/plans/executed/`. When executing under a runner (`aw oc run`, `aw agy run`, or `aw codex run`), the runner owns the begin receipt and self-finalizes; leave the plan in `.aw/records/plans/pending/`. In a standalone session, begin with `aw ipd begin 29zoy-qax18 --actor <agent/model>` and finalize only via `aw ipd finalize 29zoy-qax18 --actor <agent/model> --message "<summary>" --apply` after every `E-*` reads `performed`, every `V-*` reads `pass`, and `aw ipd lint --phase pre-transition 29zoy-qax18` reports conforming. Inherits `blocks_release: next` and `from_backlog: 52kaj-beg23` from backlog item `52kaj-beg23`.
