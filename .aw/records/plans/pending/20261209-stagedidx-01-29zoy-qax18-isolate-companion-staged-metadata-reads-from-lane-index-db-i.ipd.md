---
id: 29zoy-qax18
status: approved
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

- [ ] E-01 Update `agent_workflows/coverage_record.py` (`_context_for_plan_path` and `_resolve_log_state_and_history`) to track whether the resolved context redirects `logical_roots["records"]` to `<lane>/.aw/records` and to enter `artifact_meta.force_in_memory_cache()` (alongside `artifact_meta.scan_once()` and `artifact_meta.ephemeral_if_uninitialized()`) when reading staged lane state and history.
  - Depends on: none
  - Expected outcome: Calling `coverage_record.read` or `coverage_record.is_current` on a staged lane plan path inside an active companion-staged lane (with `repo=lane` or `repo=None`) reads the staged coverage metadata from `<lane>/.aw/records/meta/<id6>.jsonl` using an in-memory SQLite cache, leaves `<lane>/.aw/state/index.db` unmodified (`meta.records_root` stays `<companion>/records` and `artifacts` retains only canonical companion rows), and preserves existing behavior for non-staged and non-companion paths.
  - Execution state: pending

- [ ] E-02 Update `agent_workflows/check_engine.py` (`_meta_records_with_fields`, `_meta_state_for_path`, and `_meta_state_map`) so every companion-staged metadata read in the `check_engine` metadata-helper block enters `artifact_meta.force_in_memory_cache()`.
  - Depends on: none
  - Expected outcome: Calling `check_engine._meta_records_with_fields`, `check_engine._meta_state_for_path`, or `check_engine._meta_state_map` inside an active companion-staged lane returns the staged lane overlay records (including lane-only plans and staged log updates) while leaving `<lane>/.aw/state/index.db` unmodified (`meta.records_root` stays `<companion>/records` and `artifacts` retains only canonical companion rows), and preserves existing behavior for non-staged and non-companion repositories.
  - Execution state: pending

### Task group 2: Behavioral regression tests and changelog

- [ ] E-03 Create `tests/test_companion_staged_index_isolation.py` (`pytestmark = pytest.mark.core`) with behavioral regression tests that verify `coverage_record.read`, `coverage_record.is_current`, `check_engine._meta_records_with_fields`, `check_engine._meta_state_for_path`, and `check_engine._meta_state_map` against `<lane>/.aw/state/index.db` via direct read-only `sqlite3` before any subsequent `artifact_meta` call, including nested `artifact_meta.scan_once()` and unmarked-lane negative controls.
  - Depends on: E-01, E-02
  - Expected outcome: Every test in `tests/test_companion_staged_index_isolation.py` passes on the fixed tree, the `coverage_record` and `check_engine._meta_records_with_fields` tests fail when run against the pre-fix base commit, and the full repository test suite, `mypy`, and local-leak scan pass.
  - Execution state: pending

- [ ] E-04 Add one `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` summarizing the `agent_workflows/artifact_meta.py::force_in_memory_cache` isolation for companion-staged metadata reads in `check_engine` and `coverage_record`.
  - Depends on: E-01, E-02
  - Expected outcome: `CHANGELOG.md` contains one new `- Fixed:` bullet under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` using plain hyphens (no em or en dashes) and no unrelated edits.
  - Execution state: pending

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

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/coverage_record.py` showing `_resolve_plan_context`, preserved `_context_for_plan_path`, and `artifact_meta.force_in_memory_cache()` (with `scan_once()` and `ephemeral_if_uninitialized()`) in `_resolve_log_state_and_history`, plus passing `pytest` output pinning the behavior that `coverage_record.read` and `coverage_record.is_current` read staged coverage from `<lane>/.aw/records/meta/<id6>.jsonl` while leaving `<lane>/.aw/state/index.db` `meta.records_root` at `<companion>/records` and `artifacts` restricted to canonical companion rows via direct read-only `sqlite3` (for example `tests/test_companion_staged_index_isolation.py::test_coverage_record_read_and_is_current_preserve_lane_index_db`) and `tests/test_coverage_record.py`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/check_engine.py` showing `artifact_meta.force_in_memory_cache()` guarding staged metadata reads in `_meta_records_with_fields`, `_meta_state_for_path`, and `_meta_state_map`, plus passing `pytest` output pinning the behavior that all three helpers return staged lane overlay records while leaving `<lane>/.aw/state/index.db` `meta.records_root` at `<companion>/records` and `artifacts` restricted to canonical companion rows via direct read-only `sqlite3` (for example `tests/test_companion_staged_index_isolation.py::test_check_engine_meta_records_with_fields_preserves_lane_index_db` and `tests/test_companion_staged_index_isolation.py::test_check_engine_staged_path_and_map_helpers_preserve_lane_index_db`) and `tests/test_check_engine_warnings_perf.py`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste exact commands, outputs, and exit codes for (a) `python3 -m pytest -o addopts="" -v tests/test_companion_staged_index_isolation.py` (exit 0), (b) `python3 -m pytest -o addopts="" -v tests/test_coverage_record.py tests/test_orch_readiness_companion_membership.py tests/test_check_engine_warnings_perf.py` (exit 0), (c) the pre-fix falsification run showing the `coverage_record` and `check_engine._meta_records_with_fields` index-isolation assertions in `tests/test_companion_staged_index_isolation.py` fail against the pre-fix code (including scratch worktree removal exit 0 if a detached scratch worktree was used), (d) bare `python3 -m pytest` (exit 0), (e) `python3 -m mypy agent_workflows` (exit 0), and (f) `aw sanitize --agent` (exit 0, `findings: 0`).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `git diff CHANGELOG.md` showing one added `- Fixed:` bullet under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with no em or en dashes and no unrelated edits.
  - Observed evidence:
  - Result: pending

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
