---
id: 29cib-gic14
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/29cib-gic14.jsonl; use `aw show 29cib-gic14`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Cache resolved analytics roots across run-index discovery and file walks

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate redundant `agent_workflows/project_context.py::resolve_project_context` disk lookups during run-index refresh and file walks (backlog `60cuv-way33`). Add a pure `resolve_analytics_roots` helper and optional pre-resolved `analytics_roots` and `path_is_resolved` keyword-only parameters to `agent_workflows/runner_shared.py::path_is_within_analytics`, resolve analytics roots at most once per `refresh_run_index` call (or per standalone `discover_run_dirs`, `run_index_relevant_files`, or `compute_source_fingerprint` call) in `agent_workflows/run_index.py`, and add core-tier behavioral tests proving constant-count `resolve_project_context` calls and exact analytics-exclusion parity.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Pre-resolved analytics roots in `runner_shared`

- [x] E-01 Add `resolve_analytics_roots` and optional `analytics_roots` and `path_is_resolved` keyword-only parameters to `path_is_within_analytics` in `agent_workflows/runner_shared.py`.
  1. Add `resolve_analytics_roots(repo: Path | str | None = None, *, reference_path: Path | str | None = None, resolved_state_root: Path | str | None = None) -> tuple[Path, ...]` adjacent to `analytics_root` and `path_is_within_analytics` in `agent_workflows/runner_shared.py`:
     - Keep the helper pure and side-effect-free (it must not create any directory or file on disk) and keep the `from agent_workflows.project_context import find_project_root` import function-local per `runner_shared.py`'s import convention.
     - When `repo is not None`, resolve `r = Path(repo).expanduser().resolve()`. Build candidates from:
       - `(Path(resolved_state_root).expanduser().resolve() / ANALYTICS_DIRNAME).resolve()` when `resolved_state_root is not None`, or `analytics_root(r).resolve()` (wrapped in `try ... except Exception: pass`, matching existing `path_is_within_analytics` behavior) when `resolved_state_root is None`;
       - `(r / ".aw" / "runs" / ANALYTICS_DIRNAME).resolve()`;
       - `(r / ".agents" / "runs" / ANALYTICS_DIRNAME).resolve()`.
     - When `repo is None`, build `repo_candidates` identically to existing `path_is_within_analytics`: if `reference_path is not None`, call `find_project_root(Path(reference_path).expanduser().resolve())` inside `try ... except Exception: pass` and append `discovered.resolve()` when found, then append `Path.cwd().resolve()` if not already in `repo_candidates`.
     - For each `r` in `repo_candidates`, append `analytics_root(r).resolve()` (guarded by `try ... except Exception: pass`), `(r / ".aw" / "runs" / ANALYTICS_DIRNAME).resolve()`, and `(r / ".agents" / "runs" / ANALYTICS_DIRNAME).resolve()`. If `resolved_state_root is not None`, also append `(Path(resolved_state_root).expanduser().resolve() / ANALYTICS_DIRNAME).resolve()`.
     - Return a deduplicated `tuple[Path, ...]` preserving insertion order (`tuple(dict.fromkeys(roots))`).
  2. Update `path_is_within_analytics(path: str | Path, repo: Path | str | None = None, *, analytics_roots: Sequence[Path] | None = None, path_is_resolved: bool = False) -> bool` in `agent_workflows/runner_shared.py`:
     - Preserve the `if not path: return False` early return.
     - Compute `target_p = Path(path) if path_is_resolved else Path(path).expanduser().resolve()`.
     - Compute `roots = analytics_roots if analytics_roots is not None else resolve_analytics_roots(repo, reference_path=target_p)`.
     - Preserve both containment checks verbatim: (a) `target_p.relative_to(a_root)` for every `a_root` in `roots`, and (b) the structural fallback checking every `parent` in `(target_p, *target_p.parents)` for `parent.name == ANALYTICS_DIRNAME and parent.parent.name == "runs"`.
     - Document in the `path_is_within_analytics` docstring that `analytics_roots` entries must already be resolved `Path` objects (as returned by `resolve_analytics_roots`) and that callers may pass `path_is_resolved=True` only when `path` has already had symlinks and relative segments resolved.
     - Preserve full backward compatibility for every existing `path_is_within_analytics(path)` and `path_is_within_analytics(path, repo)` call site.
  - Depends on: none
  - Expected outcome: `agent_workflows/runner_shared.py::resolve_analytics_roots` resolves the deduplicated reserved analytics roots once without creating directories, and `agent_workflows/runner_shared.py::path_is_within_analytics` skips disk-backed project-context resolution when callers supply `analytics_roots` while producing identical boolean results across all canonical, legacy, symlink, relative-segment, sibling-name, and structural cases.
  - Execution state: performed

### Task group 2: Cache and reuse analytics roots in `run_index`

- [x] E-02 Resolve analytics roots once per `refresh_run_index` call and once per standalone walk helper call in `agent_workflows/run_index.py`, and compare resolved paths in memory.
  1. Update `_is_analytics_entry(path: Path, repo_root: Path | str | None = None, *, analytics_roots: Sequence[Path] | None = None) -> bool` to keep the fast `path.name == runner_shared.ANALYTICS_DIRNAME` check and forward `analytics_roots=analytics_roots` to `runner_shared.path_is_within_analytics`.
  2. Update `discover_run_dirs(runs_root: Path | str, repo_root: Path | str | None = None, *, analytics_roots: Sequence[Path] | None = None) -> list[Path]`:
     - Preserve the early return when `runs_root` is missing or not a directory, and preserve `child.lstat()` and unreadable `state.json` handling.
     - Keep `analytics_roots` optional and keyword-only for backward compatibility.
     - When `analytics_roots is None`, resolve `resolved_analytics_roots` lazily at most once on the first child directory whose name is not `runner_shared.ANALYTICS_DIRNAME`, calling `runner_shared.resolve_analytics_roots(repo_root, reference_path=root)`. Pass `analytics_roots=resolved_analytics_roots` into `_is_analytics_entry`.
  3. Update `run_index_relevant_files(run_dir: Path | str, *, repo_root: Path | str | None = None, analytics_roots: Sequence[Path] | None = None) -> list[Path]`:
     - Keep `analytics_roots` optional and keyword-only for backward compatibility.
     - Resolve `roots = tuple(analytics_roots) if analytics_roots is not None else runner_shared.resolve_analytics_roots(repo_root, reference_path=base)` once before `os.walk`.
     - Inside `for dirpath, dirnames, filenames in os.walk(base, topdown=True, onerror=_onerror, followlinks=False)` (preserving `_onerror` for unreadable or missing `run_dir`):
       - Compute `cur_dir_resolved = cur_dir.resolve()` once per walked directory.
       - If `runner_shared.path_is_within_analytics(cur_dir_resolved, repo_root, analytics_roots=roots, path_is_resolved=True)` returns `True`, prune `dirnames[:] = []` and `continue` (no subdirectory or regular file beneath an analytics directory can escape when `followlinks=False` and `stat.S_ISREG(lstat.st_mode)` excludes symlinks).
       - For each `dname` in `sorted(dirnames)`: skip when `dname == runner_shared.ANALYTICS_DIRNAME` or `runner_shared.path_is_within_analytics(cur_dir / dname, repo_root, analytics_roots=roots)` returns `True` (keeping `path_is_resolved=False` so a symlinked subdirectory pointing into `analytics/` is still resolved and pruned).
       - For each `fname` in `sorted(filenames)`: skip `driver.lock`, verify `stat.S_ISREG(fpath.lstat().st_mode)` (confirming `fpath` is a regular file and not a symlink), and check `runner_shared.path_is_within_analytics(cur_dir_resolved / fname, repo_root, analytics_roots=roots, path_is_resolved=True)` in memory without per-file `Path.resolve()` or `resolve_project_context()` calls.
  4. Update `compute_source_fingerprint(..., analytics_roots: Sequence[Path] | None = None) -> str` and `_extract_run_file_rows(..., analytics_roots: Sequence[Path] | None = None) -> list[dict[str, Any]]` to accept optional keyword-only `analytics_roots` and forward it to `run_index_relevant_files`.
  5. Update `refresh_run_index(conn, repo_root, *, runs_root=None, force=False) -> RunIndexRefreshResult`:
     - Immediately after `resolved_runs_root = resolve_runs_root(repo_p, runs_root=runs_root)`:
       - When `runs_root is None`, compute `analytics_roots = runner_shared.resolve_analytics_roots(repo_p, resolved_state_root=resolved_runs_root)` so `refresh_run_index` derives the canonical analytics root from `resolved_runs_root` without a second `resolve_project_context` call (1 total call across the entire refresh).
       - When `runs_root is not None`, compute `base_roots = runner_shared.resolve_analytics_roots(repo_p)` once (1 total `resolve_project_context` call) and append `custom_analytics = (resolved_runs_root / runner_shared.ANALYTICS_DIRNAME).resolve()` when not already in `base_roots`, so both the repository's canonical analytics tree and `<custom_runs_root>/analytics` are excluded in memory.
     - Pass `analytics_roots=analytics_roots` into `discover_run_dirs`, `compute_source_fingerprint`, and `_extract_run_file_rows`.
  - Depends on: E-01
  - Expected outcome: A full cold or warm no-op `refresh_run_index` over any number of runs triggers at most 1 `resolve_project_context` call (down from 926 cold and 476 warm on a 25-run, 11-file fixture), and standalone calls to `discover_run_dirs`, `run_index_relevant_files`, and `compute_source_fingerprint` each trigger at most 1 `resolve_project_context` call while preserving all analytics-exclusion and unreadable-run isolation semantics.
  - Execution state: performed

### Task group 3: Core-tier behavioral tests

- [x] E-03 Add unit tests in `tests/test_runner_shared.py::CanonicalRunsRootTests` covering `resolve_analytics_roots` and pre-resolved `path_is_within_analytics` calls.
  1. Add a test method verifying parity between `runner_shared.path_is_within_analytics(path, repo)` and `runner_shared.path_is_within_analytics(path, repo, analytics_roots=roots)` across canonical analytics paths, real run directories, symlinks pointing inside analytics, relative `..` paths entering and escaping analytics, sibling paths starting with `analytics` (`analytics_backup`, `analytics-backup`, `analytics.json`), legacy `.aw/runs/analytics` and `.agents/runs/analytics` paths, and structural `.../runs/analytics/...` paths outside `repo`, plus parity for `repo=None` using `runner_shared.resolve_analytics_roots(None, reference_path=...)` against `runner_shared.path_is_within_analytics(path)`.
  2. In the same test or a dedicated method, wrap `agent_workflows.project_context.resolve_project_context` with `unittest.mock.patch` and assert:
     - `runner_shared.path_is_within_analytics(path, repo, analytics_roots=roots)` performs zero `resolve_project_context` calls across all tested paths, including with `path_is_resolved=True` on resolved paths;
     - `runner_shared.path_is_within_analytics(path, repo, analytics_roots=())` performs zero `resolve_project_context` calls (proving an explicit empty sequence does not fall back to disk resolution) while preserving the structural `.../runs/analytics/...` fallback;
     - `runner_shared.resolve_analytics_roots(repo, resolved_state_root=runner_shared.state_root(repo))` returns the same deduplicated tuple as `runner_shared.resolve_analytics_roots(repo)` while performing zero additional `resolve_project_context` calls.
  3. Extend `test_state_root_and_analytics_resolution_is_pure_and_creates_no_directories` (or add a dedicated check in `CanonicalRunsRootTests`) to confirm `runner_shared.resolve_analytics_roots(repo)` creates no directories on an empty temporary repository.
  - Depends on: E-01
  - Expected outcome: `tests/test_runner_shared.py::CanonicalRunsRootTests` passes and proves zero disk-backed project-context calls when `analytics_roots` is reused, parity across all containment shapes, and side-effect-free purity.
  - Execution state: performed

- [x] E-04 Add regression tests in `tests/test_run_index_core.py` verifying constant-count `resolve_project_context` calls and preserved analytics exclusion across `refresh_run_index` and standalone walk helpers.
  1. Add a core-tier test using a 25-run fixture (each run containing structured files and subdirectories totaling 11 regular files per run, matching backlog `60cuv-way33`) with `agent_workflows.project_context.resolve_project_context` wrapped by a counting `monkeypatch`/`unittest.mock.patch` spy:
     - Assert cold `run_index.refresh_run_index(conn, repo)` indexes all 25 runs (`len(res.refreshed_runs) == 25`, `res.incomplete_runs == ()`) with at most 1 `resolve_project_context` call.
     - Assert warm no-op `run_index.refresh_run_index(conn, repo)` skips all 25 runs (`len(res.skipped_runs) == 25`, `res.refreshed_runs == ()`) with at most 1 `resolve_project_context` call.
     - Assert cold and warm `run_index.refresh_run_index(conn, repo, runs_root=custom_runs_root)` each invoke `resolve_project_context` at most once while indexing and skipping runs under a custom runs root.
     - Assert standalone `run_index.discover_run_dirs(runs_root, repo_root=repo)` across all 25 runs, standalone `run_index.run_index_relevant_files(run_dir, repo_root=repo)` on a multi-subdirectory run, and standalone `run_index.compute_source_fingerprint(run_dir, repo_root=repo)` each invoke `resolve_project_context` at most once, and `run_index.discover_run_dirs(empty_runs_root, repo_root=repo)` invokes `resolve_project_context` zero times.
  2. Add a core-tier test verifying preserved analytics containment under cached roots:
     - A nested `analytics/` subdirectory inside a run directory is pruned and excluded from `run_index_relevant_files` and `run_files`.
     - A symlinked subdirectory inside a run directory pointing into `<runs_root>/analytics/snapshots/...` is pruned and excluded under both canonical and custom `runs_root`.
     - A symlinked `run_dir` passed directly to `run_index_relevant_files` whose target lies inside `analytics/` returns `[]`.
     - A `runs_root` pointed directly at canonical `runner_shared.analytics_snapshots_dir(repo)` (`<canonical_runs_root>/analytics/snapshots`) discovers zero runs via `discover_run_dirs` and `refresh_run_index`.
     - Sibling paths starting with `analytics` inside a run directory (such as `analytics_backup/note.md` and `analytics.json`) are kept and indexed rather than falsely pruned.
  3. Keep all new tests purely behavioral (no `inspect`, `ast`, or source-file reads, per `GUIDING_PRINCIPLES.md` P16).
  - Depends on: E-02
  - Expected outcome: `tests/test_run_index_core.py` passes in the core tier, proves constant-count (at most 1) `resolve_project_context` calls for cold refresh, warm no-op refresh, custom-root refresh, and standalone walks, and proves full analytics-exclusion parity including symlinks and sibling names.
  - Execution state: performed

### Task group 4: Full validation and path-scoped commit

- [x] E-05 Run targeted tests, static type checks, bare core-tier pytest, structure-pin scan, repository checks, and commit only this plan's changed files through `aw commit 29cib-gic14`.
  1. Run `python3 -m pytest -v tests/test_runner_shared.py -k CanonicalRunsRootTests` and `python3 -m pytest -v tests/test_run_index_core.py tests/test_run_index_tables.py tests/test_run_index_privacy.py tests/test_run_index_cli_and_coverage.py tests/test_run_index_analyze_migration.py`.
  2. Run `python3 -m mypy agent_workflows`.
  3. Run bare `python3 -m pytest` (without `-n0`, extra `-q`, or `-p no:randomly`).
  4. Run `python3 -m tests.tools.pinscan --json`, `aw check plans 29cib-gic14 --agent`, and `aw sanitize --agent`.
  5. Inspect `git diff --cached --name-only` and commit only `agent_workflows/runner_shared.py`, `agent_workflows/run_index.py`, `tests/test_runner_shared.py`, `tests/test_run_index_core.py`, and this plan file via `aw commit 29cib-gic14 -- <paths>`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: Every targeted test suite, mypy, bare core-tier pytest, `pinscan`, `aw check plans 29cib-gic14 --agent`, and `aw sanitize --agent` exits 0, and only this plan's scope-path files land in the path-scoped commit.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::path_is_within_analytics` is the single containment authority for reserved analytics paths across the package (`agent_workflows/run_analytics_sources.py` explicitly notes that `path_is_within_analytics` is the authority rather than a second copy). It checks `analytics_root(r).resolve()`, legacy `(r / ".aw" / "runs" / ANALYTICS_DIRNAME).resolve()` and `(r / ".agents" / "runs" / ANALYTICS_DIRNAME).resolve()`, symlink targets, relative `..` segments, and a structural fallback (`parent.name == ANALYTICS_DIRNAME and parent.parent.name == "runs"`), while rejecting sibling names such as `analytics_backup` or `analytics.json`.
- `agent_workflows/runner_shared.py` keeps first-party helper imports such as `from agent_workflows.project_context import resolve_project_context` and `from agent_workflows.project_context import find_project_root` function-local (not module-level) so host-driver import graphs stay unchanged; `collections.abc.Sequence` is already imported at module scope.
- `agent_workflows/runner_shared.py::analytics_root` is defined as `state_root(repo) / ANALYTICS_DIRNAME`, and `agent_workflows/runner_shared.py::state_root` calls `agent_workflows/project_context.py::resolve_project_context(target_repo=str(target))` on every invocation.
- `agent_workflows/run_index.py::refresh_run_index` calls `resolve_runs_root(repo_p, runs_root=runs_root)` once up front (calling `runner_shared.state_root(repo_p).resolve()` when `runs_root is None`), then calls `discover_run_dirs`, `compute_source_fingerprint` (which calls `run_index_relevant_files`), and on non-skipped runs `_extract_run_file_rows` (which calls `run_index_relevant_files` a second time).
- `agent_workflows/run_index.py::discover_run_dirs` uses `child.lstat()` and skips entries that are not regular directories (`stat.S_ISDIR`), while retaining directories whose `state.json` raises `OSError` (such as `PermissionError`) so they surface in `incomplete_runs`.
- `agent_workflows/run_index.py::run_index_relevant_files` walks with `os.walk(base, topdown=True, onerror=_onerror, followlinks=False)` and filters files with `stat.S_ISREG(fpath.lstat().st_mode)`, so walked regular files are guaranteed not to be symlinks and intermediate walked directories are never symlinked.
- `tests/test_run_index_core.py` carries module-level `pytestmark = pytest.mark.core`, and `tests/test_runner_shared.py::CanonicalRunsRootTests` carries `@pytest.mark.core`. Both execute in bare `python3 -m pytest`.
- `GUIDING_PRINCIPLES.md` P16 and `tests/tools/pinscan.py` prohibit code-pinning tests (`inspect`, `ast`, or reading production source files); tests must exercise observable runtime behavior.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | Empirical probe of `agent_workflows/run_index.py::refresh_run_index` against a 25-run, 11-file-per-run temporary fixture wrapping `agent_workflows/project_context.py::resolve_project_context` | Cold build triggered 926 `resolve_project_context` calls (`533.08 ms` wall time): 1 in `resolve_runs_root`, 25 in `discover_run_dirs`, 450 in `compute_source_fingerprint` -> `run_index_relevant_files`, and 450 in `_extract_run_file_rows` -> `run_index_relevant_files`. Warm no-op refresh triggered 476 calls (`254.09 ms` wall time): 1 in `resolve_runs_root`, 25 in `discover_run_dirs`, and 450 in `compute_source_fingerprint` -> `run_index_relevant_files`. Matches backlog `60cuv-way33` (`925` extra calls, roughly `0.26s` warm no-op). |
| F-02 | `agent_workflows/runner_shared.py::path_is_within_analytics` and `agent_workflows/runner_shared.py::analytics_root` | Every call to `path_is_within_analytics` invokes `analytics_root(r).resolve()` -> `state_root(r)` -> `resolve_project_context(target_repo=str(target))`, re-reading project configuration from disk even when `repo` is unchanged across hundreds of entries. |
| F-03 | `agent_workflows/run_index.py::run_index_relevant_files` (`os.walk(..., followlinks=False)` and `stat.S_ISREG(fpath.lstat().st_mode)`) | Because `os.walk(..., followlinks=False)` never descends directory symlinks and `S_ISREG(lstat)` excludes file symlinks, once `cur_dir_resolved = cur_dir.resolve()` is computed per walked directory, `cur_dir_resolved / fname` is already the canonical resolved path for every regular file without per-file `Path.resolve()` syscalls, whereas directory entries `cur_dir / dname` can still be symlinks and must continue resolving when checked. |
| F-04 | `agent_workflows/run_index.py::refresh_run_index` (`resolve_runs_root`) | When `runs_root is None`, `resolve_runs_root` already calls `runner_shared.state_root(repo_p).resolve()`. Deriving the canonical analytics root from `(resolved_runs_root / runner_shared.ANALYTICS_DIRNAME).resolve()` via `resolve_analytics_roots(repo_p, resolved_state_root=resolved_runs_root)` eliminates even a second `resolve_project_context` call. When `runs_root` is custom, appending `(resolved_runs_root / runner_shared.ANALYTICS_DIRNAME).resolve()` alongside `resolve_analytics_roots(repo_p)` also protects `<custom_runs_root>/analytics` symlinks even when the custom root directory is not named `runs`. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add `resolve_analytics_roots` and optional pre-resolved `analytics_roots` / `path_is_resolved` keyword-only parameters to `path_is_within_analytics` in `agent_workflows/runner_shared.py`.
2. `E-02`: Resolve `analytics_roots` once in `refresh_run_index` (reusing `resolved_runs_root` when `runs_root is None`, and appending `<custom_runs_root>/analytics` when `runs_root` is custom) and once per standalone call to `discover_run_dirs`, `run_index_relevant_files`, or `compute_source_fingerprint` in `agent_workflows/run_index.py`, comparing resolved paths in memory.
3. `E-03`: Add parity, zero-re-resolution, and purity tests for `resolve_analytics_roots` and `path_is_within_analytics(..., analytics_roots=...)` in `tests/test_runner_shared.py::CanonicalRunsRootTests`.
4. `E-04`: Add 25-run call-count regression tests and analytics-exclusion parity tests (nested `analytics/`, symlinked subdirectory, symlinked `run_dir`, `analytics/snapshots` root, and sibling `analytics*` names) in `tests/test_run_index_core.py`.
5. `E-05`: Execute targeted tests, mypy, bare core-tier pytest, `pinscan`, `aw check plans 29cib-gic14 --agent`, and `aw sanitize --agent`, then commit path-scoped via `aw commit 29cib-gic14`.

### Analytics-root resolution and in-memory reuse flow in `refresh_run_index`

```mermaid
flowchart TD
    A["refresh_run_index(conn, repo_root, runs_root)"] --> B["resolved_runs_root = resolve_runs_root(repo_p, runs_root)"]
    B --> C{"runs_root is None?"}
    C -->|Yes| D["resolve_analytics_roots(repo_p, resolved_state_root=resolved_runs_root)"]
    C -->|No| E["resolve_analytics_roots(repo_p) + custom resolved_runs_root/analytics"]
    D --> F["discover_run_dirs(resolved_runs_root, repo_root=repo_p, analytics_roots=analytics_roots)"]
    E --> F
    F --> G["For each run_dir in discovered_dirs"]
    G --> H["compute_source_fingerprint(run_dir, ..., analytics_roots=analytics_roots)"]
    H --> I["run_index_relevant_files(run_dir, ..., analytics_roots=analytics_roots)"]
    I --> J{"Unchanged terminal run?"}
    J -->|Yes| K["Skip run (zero load_state or file extraction)"]
    J -->|No| L["_extract_run_file_rows(run_dir, ..., analytics_roots=analytics_roots)"]
    L --> M["run_index_relevant_files(run_dir, ..., analytics_roots=analytics_roots)"]
    K --> G
    M --> G
```

## Deferred / out of scope (with reason)

- Rewriting other low-frequency callers of `agent_workflows/runner_shared.py::path_is_within_analytics` (`run_viewer.py`, `run_cli.py`, `completion.py`, `run_analytics_cache.py`, `run_analytics_cli.py`, `run_analytics_report.py`, `run_analytics_sources.py`, `run_analytics_wizard.py`) to thread `analytics_roots`: backlog `60cuv-way33` scopes this fix to `run_index.py`'s discovery and file-walk hot path; `resolve_analytics_roots` and `path_is_within_analytics(..., analytics_roots=...)` make future adoption straightforward without expanding this bug fix's blast radius.
  - Carrier-Declined: Deliberate non-goal for backlog `60cuv-way33`; those callers are not part of the measured `run_index` hot path and continue to work unchanged through the backward-compatible `path_is_within_analytics` signature.
- Updating `tests/test_run_index_performance.py`, `docs/run-analytics.md`, or `CHANGELOG.md`: `tests/test_run_index_performance.py` and the run-index documentation and changelog entries are owned by pending approved plan `28sut-fag42`, and this internal performance bug fix introduces no public Command-Line Interface (CLI), schema, or configuration change.
  - Carrier: 28sut-fag42

## Scope check

- Over-scope: none. Only the two production modules involved in the hot path (`agent_workflows/runner_shared.py` and `agent_workflows/run_index.py`) and their two existing core-tier test modules (`tests/test_runner_shared.py` and `tests/test_run_index_core.py`) are modified.
- Under-scope: none. Every `path_is_within_analytics` call site inside `agent_workflows/run_index.py` (`_is_analytics_entry` / `discover_run_dirs`, `run_index_relevant_files` subdirectories and files, `compute_source_fingerprint`, `_extract_run_file_rows`, and `refresh_run_index`) is covered for both canonical and custom `runs_root`, and standalone callers of each public helper also resolve analytics roots at most once per call.

## Required tests / validation

- Targeted `runner_shared` tests: `python3 -m pytest -v tests/test_runner_shared.py -k CanonicalRunsRootTests` (`V-01`, `V-03`, `V-05`).
- Targeted `run_index` test suite: `python3 -m pytest -v tests/test_run_index_core.py tests/test_run_index_tables.py tests/test_run_index_privacy.py tests/test_run_index_cli_and_coverage.py tests/test_run_index_analyze_migration.py` (`V-02`, `V-04`, `V-05`).
- Static type check: `python3 -m mypy agent_workflows` (`V-05`).
- Full core-tier test suite: bare `python3 -m pytest` (`V-05`).
- Structure-pin scan: `python3 -m tests.tools.pinscan --json` (`V-05`).
- Repository checks: `aw check plans 29cib-gic14 --agent` and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- N/A: this plan fixes an internal hot-path performance bug in `agent_workflows/run_index.py` and adds a backward-compatible helper and optional keyword-only parameters in `agent_workflows/runner_shared.py`. It does not change any CLI flag, SQLite schema, privacy boundary, or specification contract (`54kat-nex28`).

## Open questions

### OQ-01: Should pre-resolved analytics-root matching live in `agent_workflows/runner_shared.py` or be duplicated inside `agent_workflows/run_index.py`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved from repository evidence (`agent_workflows/run_analytics_sources.py` and `tests/test_runner_shared.py::CanonicalRunsRootTests`). `runner_shared.path_is_within_analytics` is the single containment authority for canonical, legacy (`.aw/runs/analytics`, `.agents/runs/analytics`), symlink, relative-`..`, sibling-name, and structural `runs/analytics` checks. Adding `resolve_analytics_roots` and optional keyword-only `analytics_roots` and `path_is_resolved` parameters directly on `runner_shared.path_is_within_analytics` keeps one authoritative containment predicate with zero duplicated path-matching logic and full backward compatibility for every existing caller.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/runner_shared.py` confirming `resolve_analytics_roots` (pure, deduplicated, function-local `find_project_root` import, supporting optional `reference_path` and `resolved_state_root`) and the backward-compatible `analytics_roots` and `path_is_resolved` keyword-only parameters (with documented resolved-path preconditions) on `path_is_within_analytics`, plus pytest output from `python3 -m pytest -v tests/test_runner_shared.py -k CanonicalRunsRootTests` passing with 0 failures.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/runner_shared.py b/agent_workflows/runner_shared.py
    index f35e703a9..6f5f761a6 100644
    --- a/agent_workflows/runner_shared.py
    +++ b/agent_workflows/runner_shared.py
    @@ -551,45 +551,100 @@ def analytics_exports_dir(repo: Path | str | None = None) -> Path:
         return analytics_root(repo) / ANALYTICS_EXPORTS_SUBDIR


    -def path_is_within_analytics(path: str | Path, repo: Path | str | None = None) -> bool:
    -    """Pure containment predicate: True if `path` resolves inside a reserved analytics tree.
    +def resolve_analytics_roots(
    +    repo: Path | str | None = None,
    +    *,
    +    reference_path: Path | str | None = None,
    +    resolved_state_root: Path | str | None = None,
    +) -> tuple[Path, ...]:
    +    """Resolve the deduplicated reserved analytics roots for containment checks.

    -    Resolves symlinks and relative segments (e.g. `..`).
    -    Checks canonical resolved runs root as well as legacy roots (.aw/runs, .agents/runs).
    -    Returns False for sibling paths whose names merely start with 'analytics' (e.g. 'analytics_backup').
    -    Pure and side-effect free: does NOT create any files or directories.
    +    Pure and side-effect-free: creates no files or directories on disk.
    +    When ``repo`` and ``resolved_state_root`` are both supplied, derives the
    +    canonical analytics root from ``resolved_state_root`` instead of invoking
    +    :func:`analytics_root` again.
         """
    -    if not path:
    -        return False
    -
    -    target_p = Path(path).expanduser().resolve()
    -
    -    repo_candidates: list[Path] = []
    +    roots: list[Path] = []
         if repo is not None:
    -        repo_candidates.append(Path(repo).expanduser().resolve())
    +        r = Path(repo).expanduser().resolve()
    +        if resolved_state_root is not None:
    +            roots.append(
    +                (
    +                    Path(resolved_state_root).expanduser().resolve()
    +                    / ANALYTICS_DIRNAME
    +                ).resolve()
    +            )
    +        else:
    +            try:
    +                roots.append(analytics_root(r).resolve())
    +            except Exception:
    +                pass
    +        roots.append((r / ".aw" / "runs" / ANALYTICS_DIRNAME).resolve())
    +        roots.append((r / ".agents" / "runs" / ANALYTICS_DIRNAME).resolve())
         else:
    -        try:
    -            from agent_workflows.project_context import find_project_root
    +        repo_candidates: list[Path] = []
    +        if reference_path is not None:
    +            try:
    +                from agent_workflows.project_context import find_project_root

    -            discovered = find_project_root(target_p)
    -            if discovered:
    -                repo_candidates.append(discovered.resolve())
    -        except Exception:
    -            pass
    +                discovered = find_project_root(
    +                    Path(reference_path).expanduser().resolve()
    +                )
    +                if discovered:
    +                    repo_candidates.append(discovered.resolve())
    +            except Exception:
    +                pass
             cwd = Path.cwd().resolve()
             if cwd not in repo_candidates:
                 repo_candidates.append(cwd)

    -    analytics_roots: list[Path] = []
    -    for r in repo_candidates:
    -        try:
    -            analytics_roots.append(analytics_root(r).resolve())
    -        except Exception:
    -            pass
    -        analytics_roots.append((r / ".aw" / "runs" / ANALYTICS_DIRNAME).resolve())
    -        analytics_roots.append((r / ".agents" / "runs" / ANALYTICS_DIRNAME).resolve())
    +        for r in repo_candidates:
    +            try:
    +                roots.append(analytics_root(r).resolve())
    +            except Exception:
    +                pass
    +            roots.append((r / ".aw" / "runs" / ANALYTICS_DIRNAME).resolve())
    +            roots.append((r / ".agents" / "runs" / ANALYTICS_DIRNAME).resolve())
    +        if resolved_state_root is not None:
    +            roots.append(
    +                (
    +                    Path(resolved_state_root).expanduser().resolve()
    +                    / ANALYTICS_DIRNAME
    +                ).resolve()
    +            )
    +
    +    return tuple(dict.fromkeys(roots))
    +
    +
    +def path_is_within_analytics(
    +    path: str | Path,
    +    repo: Path | str | None = None,
    +    *,
    +    analytics_roots: Sequence[Path] | None = None,
    +    path_is_resolved: bool = False,
    +) -> bool:
    +    """Pure containment predicate: True if ``path`` resolves inside a reserved analytics tree.
    +
    +    Resolves symlinks and relative segments (for example ``..``) unless ``path_is_resolved=True``.
    +    Checks canonical resolved runs roots as well as legacy roots (``.aw/runs``, ``.agents/runs``).
    +    Returns False for sibling paths whose names merely start with ``analytics`` (for example
    +    ``analytics_backup``). Pure and side-effect-free: creates no files or directories on disk.
    +
    +    Callers supplying ``analytics_roots`` must pass already-resolved ``Path`` objects (as returned
    +    by :func:`resolve_analytics_roots`). Callers may pass ``path_is_resolved=True`` only when
    +    ``path`` has already had symlinks and relative segments resolved.
    +    """
    +    if not path:
    +        return False
    +
    +    target_p = Path(path) if path_is_resolved else Path(path).expanduser().resolve()
    +    roots: Sequence[Path] = (
    +        analytics_roots
    +        if analytics_roots is not None
    +        else resolve_analytics_roots(repo, reference_path=target_p)
    +    )

    -    for a_root in analytics_roots:
    +    for a_root in roots:
             try:
                 target_p.relative_to(a_root)
                 return True
    @@ -597,7 +652,7 @@ def path_is_within_analytics(path: str | Path, repo: Path | str | None = None) -
                 continue

         # Also structurally check if target_p has an 'analytics' directory whose parent is named 'runs'
    -    for parent in [target_p, *target_p.parents]:
    +    for parent in (target_p, *target_p.parents):
             if parent.name == ANALYTICS_DIRNAME:
                 if parent.parent.name == "runs":
                     return True
    ```
    ```text
    $ python3 -m pytest -v tests/test_runner_shared.py -k CanonicalRunsRootTests
    6 workers [5 items]
    .....                                                                    [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 5 passed in 3.87s ===============================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/run_index.py` confirming `analytics_roots` is computed once in `refresh_run_index` (reusing `resolved_runs_root` when `runs_root is None` and including `<custom_runs_root>/analytics` when `runs_root` is custom) and threaded through `discover_run_dirs`, `_is_analytics_entry`, `compute_source_fingerprint`, `_extract_run_file_rows`, and `run_index_relevant_files` (with standalone calls resolving at most once and regular files checked in memory via `cur_dir_resolved / fname` with `path_is_resolved=True`), plus pytest output from `python3 -m pytest -v tests/test_run_index_core.py` passing with 0 failures.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/run_index.py b/agent_workflows/run_index.py
    index a44652d06..8262476b6 100644
    --- a/agent_workflows/run_index.py
    +++ b/agent_workflows/run_index.py
    @@ -1165,10 +1165,17 @@ def format_runs_root(resolved_runs_root: Path, repo_root: Path | str) -> str:
             return str(resolved_runs_root)


    -def _is_analytics_entry(path: Path, repo_root: Path | str | None = None) -> bool:
    +def _is_analytics_entry(
    +    path: Path,
    +    repo_root: Path | str | None = None,
    +    *,
    +    analytics_roots: Sequence[Path] | None = None,
    +) -> bool:
         if path.name == runner_shared.ANALYTICS_DIRNAME:
             return True
    -    if runner_shared.path_is_within_analytics(path, repo_root):
    +    if runner_shared.path_is_within_analytics(
    +        path, repo_root, analytics_roots=analytics_roots
    +    ):
             return True
         return False

    @@ -1176,6 +1183,8 @@ def _is_analytics_entry(path: Path, repo_root: Path | str | None = None) -> bool
     def discover_run_dirs(
         runs_root: Path | str,
         repo_root: Path | str | None = None,
    +    *,
    +    analytics_roots: Sequence[Path] | None = None,
     ) -> list[Path]:
         """Discover direct child run directories under ``runs_root`` read-only.

    @@ -1192,6 +1201,7 @@ def discover_run_dirs(
         if not stat.S_ISDIR(root_st.st_mode):
             return []

    +    resolved_analytics_roots: Sequence[Path] | None = analytics_roots
         discovered: list[Path] = []
         for child in sorted(root.iterdir(), key=lambda p: p.name):
             try:
    @@ -1200,7 +1210,15 @@ def discover_run_dirs(
                 continue
             if not stat.S_ISDIR(child_st.st_mode):
                 continue
    -        if _is_analytics_entry(child, repo_root):
    +        if child.name == runner_shared.ANALYTICS_DIRNAME:
    +            continue
    +        if resolved_analytics_roots is None:
    +            resolved_analytics_roots = runner_shared.resolve_analytics_roots(
    +                repo_root, reference_path=root
    +            )
    +        if _is_analytics_entry(
    +            child, repo_root, analytics_roots=resolved_analytics_roots
    +        ):
                 continue
             state_path = child / "state.json"
             try:
    @@ -1220,6 +1238,7 @@ def run_index_relevant_files(
         run_dir: Path | str,
         *,
         repo_root: Path | str | None = None,
    +    analytics_roots: Sequence[Path] | None = None,
     ) -> list[Path]:
         """Return every regular file inside *run_dir* relevant to the nine run tables.

    @@ -1230,6 +1249,11 @@ def run_index_relevant_files(
         ignoring ``driver.lock`` and anything within ``analytics/``.
         """
         base = Path(run_dir)
    +    roots: tuple[Path, ...] = (
    +        tuple(analytics_roots)
    +        if analytics_roots is not None
    +        else runner_shared.resolve_analytics_roots(repo_root, reference_path=base)
    +    )
         found: list[Path] = []

         def _onerror(exc: OSError) -> None:
    @@ -1239,13 +1263,25 @@ def run_index_relevant_files(
             base, topdown=True, onerror=_onerror, followlinks=False
         ):
             cur_dir = Path(dirpath)
    +        cur_dir_resolved = cur_dir.resolve()
    +        if runner_shared.path_is_within_analytics(
    +            cur_dir_resolved,
    +            repo_root,
    +            analytics_roots=roots,
    +            path_is_resolved=True,
    +        ):
    +            dirnames[:] = []
    +            continue
    +
             # Prune analytics subtrees deterministically in place so we never descend.
             kept_dirs: list[str] = []
             for dname in sorted(dirnames):
                 sub = cur_dir / dname
                 if (
                     dname == runner_shared.ANALYTICS_DIRNAME
    -                or runner_shared.path_is_within_analytics(sub, repo_root)
    +                or runner_shared.path_is_within_analytics(
    +                    sub, repo_root, analytics_roots=roots
    +                )
                 ):
                     continue
                 kept_dirs.append(dname)
    @@ -1258,7 +1294,12 @@ def run_index_relevant_files(
                 st = fpath.lstat()
                 if not stat.S_ISREG(st.st_mode):
                     continue
    -            if runner_shared.path_is_within_analytics(fpath, repo_root):
    +            if runner_shared.path_is_within_analytics(
    +                cur_dir_resolved / fname,
    +                repo_root,
    +                analytics_roots=roots,
    +                path_is_resolved=True,
    +            ):
                     continue
                 found.append(fpath)

    @@ -1271,11 +1312,14 @@ def compute_source_fingerprint(
         *,
         run_reader_version: str = RUN_READER_VERSION,
         repo_root: Path | str | None = None,
    +    analytics_roots: Sequence[Path] | None = None,
     ) -> str:
         """Compute a deterministic SHA-256 fingerprint across all run-index inputs."""
         base = Path(run_dir)
         members: list[dict[str, Any]] = []
    -    for path in run_index_relevant_files(base, repo_root=repo_root):
    +    for path in run_index_relevant_files(
    +        base, repo_root=repo_root, analytics_roots=analytics_roots
    +    ):
             st = path.stat()
             members.append(
                 {
    @@ -1846,9 +1890,12 @@ def _extract_run_file_rows(
         run_id: str,
         *,
         ctx: PrivacyContext,
    +    analytics_roots: Sequence[Path] | None = None,
     ) -> list[dict[str, Any]]:
         rows: list[dict[str, Any]] = []
    -    for path in run_index_relevant_files(run_dir, repo_root=ctx.repo_root):
    +    for path in run_index_relevant_files(
    +        run_dir, repo_root=ctx.repo_root, analytics_roots=analytics_roots
    +    ):
             rel = PurePosixPath(path.relative_to(run_dir).as_posix())
             if _is_structured_indexed_file(rel):
                 continue
    @@ -3710,6 +3757,20 @@ def refresh_run_index(
         """Refresh all nine run tables in *conn* incrementally and read-only on *runs_root*."""
         repo_p = Path(repo_root).expanduser().resolve()
         resolved_runs_root = resolve_runs_root(repo_p, runs_root=runs_root)
    +    if runs_root is None:
    +        analytics_roots = runner_shared.resolve_analytics_roots(
    +            repo_p, resolved_state_root=resolved_runs_root
    +        )
    +    else:
    +        base_roots = runner_shared.resolve_analytics_roots(repo_p)
    +        custom_analytics = (
    +            resolved_runs_root / runner_shared.ANALYTICS_DIRNAME
    +        ).resolve()
    +        analytics_roots = (
    +            base_roots
    +            if custom_analytics in base_roots
    +            else (*base_roots, custom_analytics)
    +        )
         runs_root_key = format_runs_root(resolved_runs_root, repo_p)
         privacy_ctx = build_privacy_context(repo_p, resolved_runs_root)

    @@ -3746,7 +3807,9 @@ def refresh_run_index(
         deleted_runs: list[str] = []

         try:
    -        discovered_dirs = discover_run_dirs(resolved_runs_root, repo_root=repo_p)
    +        discovered_dirs = discover_run_dirs(
    +            resolved_runs_root, repo_root=repo_p, analytics_roots=analytics_roots
    +        )
         except OSError as exc:
             incomplete_runs.append(
                 IncompleteRun(
    @@ -3791,6 +3854,7 @@ def refresh_run_index(
                     run_dir,
                     run_reader_version=RUN_READER_VERSION,
                     repo_root=repo_p,
    +                analytics_roots=analytics_roots,
                 )
                 prev = existing_map.get(run_id)
                 if (
    @@ -3819,7 +3883,9 @@ def refresh_run_index(
                     ctx=privacy_ctx,
                 )
                 event_rows = _extract_run_event_rows(run_dir, run_id, ctx=privacy_ctx)
    -            file_rows = _extract_run_file_rows(run_dir, run_id, ctx=privacy_ctx)
    +            file_rows = _extract_run_file_rows(
    +                run_dir, run_id, ctx=privacy_ctx, analytics_roots=analytics_roots
    +            )
                 outcome_rows = _extract_run_outcomes(
                     run_dir,
                     run_id,
    ```
    ```text
    $ python3 -m pytest -vv tests/test_run_index_core.py
    6 workers [8 items]
    [gw2] [ 12%] PASSED tests/test_run_index_core.py::test_duplicate_id6_queue_positions_mismatched_attempt_id6_and_ambiguous_join
    [gw3] [ 25%] PASSED tests/test_run_index_core.py::test_recursive_privacy_filtering_and_path_relativization
    [gw5] [ 37%] PASSED tests/test_run_index_core.py::test_reserved_analytics_subtree_skipped_under_canonical_and_custom_roots
    [gw4] [ 50%] PASSED tests/test_run_index_core.py::test_read_only_guarantee_on_existing_and_absent_runs_root
    [gw2] [ 62%] PASSED tests/test_run_index_core.py::test_cached_analytics_roots_preserve_exclusion_and_sibling_files
    [gw0] [ 75%] PASSED tests/test_run_index_core.py::test_multi_host_core_tables_renames_legacy_tokens_and_collections
    [gw5] [ 87%] PASSED tests/test_run_index_core.py::test_freshness_live_lock_deletion_root_switch_version_bump_and_isolation
    [gw1] [100%] PASSED tests/test_run_index_core.py::test_constant_resolve_project_context_calls_across_refresh_and_walks
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 8 passed in 2.26s ===============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste verbose pytest output from `python3 -m pytest -v tests/test_runner_shared.py -k CanonicalRunsRootTests` naming the new `resolve_analytics_roots` and cached `path_is_within_analytics` tests passing (confirming containment parity across all shapes including `repo=None`, zero `resolve_project_context` calls when `analytics_roots` including empty `()` or `resolved_state_root` is supplied, and purity creating no directories), plus `git diff --stat -- tests/test_runner_shared.py`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -vv tests/test_runner_shared.py -k CanonicalRunsRootTests
    6 workers [5 items]
    [gw5] [ 20%] PASSED tests/test_runner_shared.py::CanonicalRunsRootTests::test_analytics_subpaths_derive_from_state_root
    [gw2] [ 40%] PASSED tests/test_runner_shared.py::CanonicalRunsRootTests::test_state_root_and_analytics_resolution_is_pure_and_creates_no_directories
    [gw4] [ 60%] PASSED tests/test_runner_shared.py::CanonicalRunsRootTests::test_state_root_resolves_through_project_context_backends
    [gw0] [ 80%] PASSED tests/test_runner_shared.py::CanonicalRunsRootTests::test_path_is_within_analytics_all_shapes
    [gw3] [100%] PASSED tests/test_runner_shared.py::CanonicalRunsRootTests::test_resolve_analytics_roots_and_cached_containment_parity
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 5 passed in 2.54s ===============================

    $ git diff --stat -- tests/test_runner_shared.py
     tests/test_runner_shared.py | 134 ++++++++++++++++++++++++++++++++++++++++++++
     1 file changed, 134 insertions(+)
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste verbose pytest output from `python3 -m pytest -v tests/test_run_index_core.py` naming the new 25-run call-count regression test (proving at most 1 `resolve_project_context` call on cold refresh, warm no-op refresh, custom-root refresh, and standalone `discover_run_dirs`/`run_index_relevant_files`/`compute_source_fingerprint`, and 0 calls on an empty `discover_run_dirs`) and the analytics-exclusion parity test (nested `analytics/`, symlinked subdirectory under canonical and custom roots, symlinked `run_dir`, canonical `runner_shared.analytics_snapshots_dir(repo)` root, and preserved `analytics*` sibling files) passing with 0 failures, plus `git diff --stat -- tests/test_run_index_core.py`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -vv tests/test_run_index_core.py
    6 workers [8 items]
    [gw2] [ 12%] PASSED tests/test_run_index_core.py::test_duplicate_id6_queue_positions_mismatched_attempt_id6_and_ambiguous_join
    [gw3] [ 25%] PASSED tests/test_run_index_core.py::test_recursive_privacy_filtering_and_path_relativization
    [gw5] [ 37%] PASSED tests/test_run_index_core.py::test_reserved_analytics_subtree_skipped_under_canonical_and_custom_roots
    [gw4] [ 50%] PASSED tests/test_run_index_core.py::test_read_only_guarantee_on_existing_and_absent_runs_root
    [gw2] [ 62%] PASSED tests/test_run_index_core.py::test_cached_analytics_roots_preserve_exclusion_and_sibling_files
    [gw0] [ 75%] PASSED tests/test_run_index_core.py::test_multi_host_core_tables_renames_legacy_tokens_and_collections
    [gw5] [ 87%] PASSED tests/test_run_index_core.py::test_freshness_live_lock_deletion_root_switch_version_bump_and_isolation
    [gw1] [100%] PASSED tests/test_run_index_core.py::test_constant_resolve_project_context_calls_across_refresh_and_walks
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 8 passed in 2.26s ===============================

    $ git diff --stat -- tests/test_run_index_core.py
     tests/test_run_index_core.py | 282 +++++++++++++++++++++++++++++++++++++++++++
     1 file changed, 282 insertions(+)
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste (a) passing summary lines from `python3 -m pytest -v tests/test_run_index_core.py tests/test_run_index_tables.py tests/test_run_index_privacy.py tests/test_run_index_cli_and_coverage.py tests/test_run_index_analyze_migration.py`, (b) `python3 -m mypy agent_workflows` summary line showing 0 errors, (c) bare `python3 -m pytest` summary line showing 0 failures, (d) `python3 -m tests.tools.pinscan --json` confirming zero new candidates in `tests/test_runner_shared.py` and `tests/test_run_index_core.py`, (e) exit-0 output of `aw check plans 29cib-gic14 --agent` and `aw sanitize --agent`, and (f) `git diff --cached --name-only` recorded immediately before `aw commit 29cib-gic14`.
  - Observed evidence:
    ```text
    (a) $ python3 -m pytest -v tests/test_run_index_core.py tests/test_run_index_tables.py tests/test_run_index_privacy.py tests/test_run_index_cli_and_coverage.py tests/test_run_index_analyze_migration.py
    6 workers [31 items]
    ...............................                                          [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 31 passed in 3.24s ==============================

    (b) $ python3 -m mypy agent_workflows
    Success: no issues found in 247 source files

    (c) $ python3 -m pytest
    NOTE: 11679 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3743 passed, 1 skipped, 7 warnings in 22.98s

    (d) $ python3 -m tests.tools.pinscan --json (filtered to modified test files)
    summary: {"total_hits": 253, "union_files": 115, "baseline_files": 61, ...}
    tests/test_runner_shared.py hits: 5 (all pre-existing lines 243, 2667, 2928, 4364, 4510; 0 hits in new code)
    tests/test_run_index_core.py hits: 1 (pre-existing line 973; 0 hits in new code)

    (e) $ aw check plans 29cib-gic14 --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"plans","findings":15,"findings_by_severity":{"error":0,"warning":0,"info":15},...}

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12464,"findings":0,"evidence":["leak-scan"],"next":null}

    (f) $ git diff --cached --name-only
    (empty output before `aw commit 29cib-gic14 -- agent_workflows/runner_shared.py agent_workflows/run_index.py tests/test_runner_shared.py tests/test_run_index_core.py .aw/records/plans/pending/20261221-runidxperf-01-29cib-gic14-cache-resolved-analytics-roots-across-run-index-discovery-an.ipd.md`)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
- Declared scope fence (inspect with `aw show 29cib-gic14`): `agent_workflows/runner_shared.py`, `agent_workflows/run_index.py`, `tests/test_runner_shared.py`, and `tests/test_run_index_core.py`, plus this plan. Do not expand scope casually; if execution genuinely requires an edit outside the fence, make the edit and justify it with `--scope-reason` (and acknowledge any declared-but-unmodified path with `--scope-ack`) during two-way scope reconciliation at finalize.
- Open questions: none blocking (`OQ-01` is resolved from repository evidence).
- Honesty rule: paste actual command output for every `V-*` item. Never claim that an unrun check passed. If any required test, type check, or repository check fails or cannot run, paste the observed output and mark that `V-*` item `failed` or `blocked`.
- Commit and push rule: inspect `git diff --cached --name-only` before committing and commit only this plan's changed files through `aw commit 29cib-gic14 -- <paths>`. Never push without explicit human instruction.
- Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), complete `E-01` through `E-05`, record all `V-01` through `V-05` evidence, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` reports conforming and every `V-*` reads `pass`, run `aw ipd finalize 29cib-gic14 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.
