---
id: 80pom-fuv26
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/80pom-fuv26.jsonl; use `aw show 80pom-fuv26`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Isolate live-repo warm staleness test from concurrent xdist index.db mutations

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Isolate `tests/test_staleness_and_research_perf.py::test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads` from concurrent `pytest-xdist` mutations to the shared `.aw/state/index.db` by running its live-repository warm-cache assertions against a worker-private SQLite snapshot. Scope the two remaining zero-argument `clear_review_staleness_cache()` calls in the test suite to their temporary test repositories so sibling workers never wipe the live repository's `review_staleness_cache`. This plan graduates open backlog item `40sij-tus70` while preserving every zero-subprocess, zero-walk, and zero-read invariant unchanged.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Isolate live-repo warm-cache assertions with a worker-private `index.db` snapshot

- [x] E-01 Add a worker-private SQLite snapshot helper in `tests/test_staleness_and_research_perf.py` and isolate `tests/test_staleness_and_research_perf.py::test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads` from concurrent mutations to the shared `.aw/state/index.db`.
  1. Add helper `_snapshot_index_db_to_private_state(repo_root: Path, private_state: Path) -> Path` in `tests/test_staleness_and_research_perf.py`:
     - Capture `base_ctx = _meta.legacy_context(repo_root)`, build `private_ctx` with `logical_roots["records"] = base_ctx.logical_roots["records"]`, `logical_roots["state"] = str(private_state)`, `repo_root = base_ctx.repo_root`, and `_resolved_records_dir = getattr(base_ctx, "_resolved_records_dir", None)`.
     - Create `private_state` and set `src_db = Path(base_ctx.logical_roots["state"]) / "index.db"` and `dst_db = private_state / "index.db"`.
     - Acquire `agent_workflows/artifact_meta.py::_cache_refresh_lock` on `src_db` only for the duration of the snapshot copy. Open `src_db` in read-only Uniform Resource Identifier (URI) mode (`f"{src_db.resolve().as_uri()}?mode=ro"`, `uri=True`, `timeout=30.0` seconds) with `PRAGMA busy_timeout=30000;` (30,000 milliseconds), open `dst_db` with `timeout=30.0` seconds, call `src_conn.backup(dst_conn)`, and close both connections in a `finally` block.
     - If the online backup raises `sqlite3.Error` or `OSError` (for example, when another process momentarily unlinks `src_db`), remove any partial `dst_db` file and any `-wal`/`-shm` sidecars, then populate `private_state / "index.db"` cleanly via `agent_workflows/artifact_meta.py::open_cache(Path(base_ctx.logical_roots["records"]), private_state, in_memory=False)` and `agent_workflows/artifact_meta.py::check_freshness(conn, Path(base_ctx.logical_roots["records"]), project_context=private_ctx, repo_root=repo_root)` (closing `conn` in a `finally` block) so the caller still receives a valid worker-private cache.
  2. Add context manager `_isolated_state_context(repo_root: Path, private_state: Path)` in `tests/test_staleness_and_research_perf.py`:
     - Capture `base_ctx = _meta.legacy_context(repo_root)` before patching, and build `private_ctx` with `logical_roots["records"] = base_ctx.logical_roots["records"]` (the live `.aw/records/` tree), `logical_roots["state"] = str(private_state)`, `repo_root = base_ctx.repo_root`, and `_resolved_records_dir = getattr(base_ctx, "_resolved_records_dir", None)`.
     - Patch `agent_workflows/artifact_meta.py::legacy_context` so calls whose resolved `repo_root` equals `repo_root.resolve()` return `private_ctx`, while calls for any other path delegate to the real `legacy_context`.
     - Save `agent_workflows/plan_readiness.py::_STALENESS_CACHE` (shallow copy), `agent_workflows/plan_readiness.py::_SEEN_STALENESS_REPOS`, `agent_workflows/plan_readiness.py::_CLEARED_REPOS_AT_GEN`, and `agent_workflows/plan_readiness.py::_STALENESS_CLEAR_GEN` on entry; clear `_STALENESS_CACHE`, `_SEEN_STALENESS_REPOS`, and `_CLEARED_REPOS_AT_GEN` and reset `_STALENESS_CLEAR_GEN = 0` before yielding so an earlier test in the same worker cannot cause the prime call to hit in-memory `_STALENESS_CACHE` (skipping private SQLite persistence) or inherit stale generation counters; and restore all four globals in a `finally` block.
  3. Update `tests/test_staleness_and_research_perf.py::test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads` to accept pytest's `tmp_path: Path` fixture, snapshot `.aw/state/index.db` into `tmp_path / "state"`, and run its query, prime, and warm-assertion blocks inside `_isolated_state_context(repo_root, tmp_path / "state")`.
  4. Keep every existing assertion unchanged:
     - Prime `agent_workflows/plan_readiness.py::review_staleness_index` once, clear only `agent_workflows/plan_readiness.py::_STALENESS_CACHE`, and assert `warm_stale == expected_stale`, `subproc_calls == []`, and `md_reads == []`.
     - Call `agent_workflows/research_index.py::scoped_pipeline_state` and `agent_workflows/research_index.py::cited_by_executed_ids` and assert `len(by_id) > 0`, `isinstance(cited, set)`, `rglob_calls == []`, `iter_scan_calls == []`, and `md_reads == []`.
  - Depends on: none
  - Expected outcome: `test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads` exercises the real live repository records, git history, and production query paths against an isolated worker-private `index.db`, with all zero-subprocess, zero-walk, and zero-read assertions intact.
  - Execution state: performed

- [x] E-02 Add deterministic behavioral regression tests in `tests/test_staleness_and_research_perf.py` covering worker-private snapshot isolation under source `index.db` clears and rebuilds, and cross-repository isolation of repo-scoped `clear_review_staleness_cache(repo_root=...)`.
  1. Add `test_private_index_snapshot_isolates_warm_staleness_from_source_clear_and_rebuild(tmp_path: Path)` (non-`livecorpus`, no `@pytest.mark.core` marker):
     - Create a synthetic metadata-v2 git repository with `_init_git_v2_repo`, add a reviewed plan with `_write_v2_plan`, create a `plan-review:` commit, and build the source `.aw/state/index.db` with `_build_index_db`.
     - Capture `source_ctx = _meta.legacy_context(repo)`, snapshot `repo / ".aw" / "state" / "index.db"` into `tmp_path / "private_state"` via `_snapshot_index_db_to_private_state`, and enter `_isolated_state_context(repo, tmp_path / "private_state")` alongside `with _meta.scan_once():` (mirroring the live-corpus test's active connection-reuse path in `_open_existing_staleness_db`).
     - Prime `expected_res = _pr.review_staleness_index(repo, [plan])` and clear only `_pr._STALENESS_CACHE`.
     - Mutate the source repository's `.aw/state/index.db` directly: call `_meta.clear_review_staleness_cache_rows(project_context=source_ctx)`, then unlink the source `index.db` (and any `-wal`/`-shm` sidecars) and rebuild it via `_build_index_db(repo)` so the source cache has a new inode and an empty `review_staleness_cache` table.
     - Run `_pr.review_staleness_index(repo, [plan])` under `subprocess.run`, `subprocess.Popen`, and `Path.read_text` spies and assert `warm_res == expected_res`, `subproc_calls == []`, and `md_reads == []`.
  2. Add `test_scoped_clear_review_staleness_cache_does_not_clear_other_repo_sqlite_rows(tmp_path: Path)` (non-`livecorpus`, no `@pytest.mark.core` marker):
     - Create two independent metadata-v2 git repositories `repo_a` and `repo_b`, each with a reviewed plan, a `plan-review:` commit, and a built `index.db`.
     - Prime `_pr.review_staleness_index(repo_a, [plan_a])`, clear only `_pr._STALENESS_CACHE`, and call `_pr.clear_review_staleness_cache(repo_root=repo_b)`.
     - Run `_pr.review_staleness_index(repo_a, [plan_a])` under `subprocess.run`, `subprocess.Popen`, and `Path.read_text` spies and assert `subproc_calls == []` and `md_reads == []`.
  3. Assert observable outputs and side effects only; do not inspect source files with `inspect`, `ast`, regular expressions, or line counting.
  - Depends on: E-01
  - Expected outcome: Both regression tests pass deterministically and fail immediately if private-snapshot isolation or repo-scoped cache clearing breaks.
  - Execution state: performed

### Task group 2: Scope remaining zero-argument `clear_review_staleness_cache()` test callers

- [x] E-03 Pass explicit `repo_root` arguments in the two remaining unisolated zero-argument `clear_review_staleness_cache()` calls in `tests/test_attention_review_context.py` and `tests/test_companion_doctor_and_carriers.py`.
  1. In `tests/test_attention_review_context.py::test_release_blocking_nogo_plan_in_markdown_board_and_stale_review`, change `pr.clear_review_staleness_cache()` to `pr.clear_review_staleness_cache(repo_root=repo)`.
  2. In `tests/test_companion_doctor_and_carriers.py::TestExternalRecordsCliAttentionAndCheckEngine.test_plan_readiness_staleness_recheck_and_check_ipd_review_stale`, change `plan_readiness.clear_review_staleness_cache()` to `plan_readiness.clear_review_staleness_cache(repo_root=target)`.
  3. Keep `tests/test_staleness_and_research_perf.py::test_zero_arg_clear_review_staleness_cache_cross_process_invalidation` unchanged because it specifically tests zero-argument invalidation inside a `try`/`finally` block that saves and restores `_SEEN_STALENESS_REPOS`, `_CLEARED_REPOS_AT_GEN`, and `_STALENESS_CLEAR_GEN`.
  - Depends on: none
  - Expected outcome: Neither test clears `review_staleness_cache` rows on other repositories (including the live checkout) or increments `_STALENESS_CLEAR_GEN`, and both tests continue to pass.
  - Execution state: performed

### Task group 3: Validate under parallel xdist and commit

- [x] E-04 Run targeted suites, parallel live-corpus concurrency validation, core-tier pytest correctness gate, static and repository checks, and commit all modified scope paths through `aw commit 80pom-fuv26`.
  1. Ensure `.aw/state/index.db` exists in the worktree (run `aw index rebuild` first if absent so the live-corpus test executes rather than skips), then run targeted suites including `livecorpus` tests:
     `python3 -m pytest tests/test_staleness_and_research_perf.py tests/test_attention_review_context.py tests/test_companion_doctor_and_carriers.py -m ""`
  2. Run a parallel xdist concurrency check combining `tests/test_staleness_and_research_perf.py` with other `livecorpus` and staleness test files:
     `python3 -m pytest tests/test_staleness_and_research_perf.py tests/test_artifact_meta_body_cache.py tests/test_attention_review_context.py tests/test_companion_doctor_and_carriers.py tests/test_verbose_flag_reach.py tests/test_fields_flag_reach.py -m ""`
  3. Run the core test suite correctness gate `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest` (without `-n0`, extra `-q`, or `-p no:randomly`; per `CONTRIBUTING.md` "load-immune cached correctness gate", budget enforcement is disabled here because this plan modifies zero `@pytest.mark.core` tests and does not depend on Set `core-tier` / backlog `15gez-jaw54`).
  4. Run `python3 -m mypy agent_workflows`, `aw check plans --agent`, `aw check citations .aw/records/plans/pending/20261223-xdistrace-01-80pom-fuv26-isolate-live-repo-warm-staleness-test-from-concurrent-xdist.ipd.md`, and `aw sanitize --agent`.
  5. Inspect `git diff --cached --name-only` to verify zero unrelated files are staged, then commit only the modified scope paths via `aw commit 80pom-fuv26 -- tests/test_staleness_and_research_perf.py tests/test_attention_review_context.py tests/test_companion_doctor_and_carriers.py`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Every test, type check, and scoped repository check passes with exit code 0 (and 0 errors/warnings in `aw check plans --agent`), and only the three declared scope paths are committed cleanly.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Backlog `40sij-tus70` names `plan_review.py` for `review_staleness_index`, but no `plan_review.py` module exists in `agent_workflows/`. The actual symbol is `agent_workflows/plan_readiness.py::review_staleness_index`, imported as `_pr` in `tests/test_staleness_and_research_perf.py`.
- `agent_workflows/plan_readiness.py::review_staleness_index`, `agent_workflows/research_index.py::scoped_pipeline_state` (via `agent_workflows/research_index.py::_meta_context_for_research_root`), and `agent_workflows/research_index.py::cited_by_executed_ids` all resolve their metadata cache location through `agent_workflows/artifact_meta.py::legacy_context`. Patching `artifact_meta.legacy_context` for `repo_root` redirects all three production code paths to a worker-private `state_root` while keeping `records_root` pointed at the real live `.aw/records/` tree.
- `agent_workflows/artifact_meta.py::open_cache` validates only `meta.schema_hash` and `meta.records_root` (not `state_root`), and `agent_workflows/artifact_meta.py::_open_existing_staleness_db` validates `meta.schema_hash` and the active `scan_once()` connection path. Therefore a snapshot of `.aw/state/index.db` placed in `tmp_path / "state" / "index.db"` opens as a valid warm cache without triggering a rebuild.
- `agent_workflows/worktree_lease.py::_seed_worktree_index_db` establishes this repository's safe Write-Ahead Logging (WAL) snapshot idiom: open the source `index.db` with `f"{src_db.resolve().as_uri()}?mode=ro"` (`uri=True`) and copy it through `sqlite3.Connection.backup`. `agent_workflows/artifact_meta.py::_cache_refresh_lock` serializes persistent `index.db` rebuild and refresh writes across concurrent processes.
- Commit `a5271149d` previously scoped most `clear_review_staleness_cache()` test calls to pass `repo_root=...` and isolated `tests/test_staleness_and_research_perf.py::test_zero_arg_clear_review_staleness_cache_cross_process_invalidation` with saved process-global state. Two callers remain unscoped: `tests/test_attention_review_context.py::test_release_blocking_nogo_plan_in_markdown_board_and_stale_review` and `tests/test_companion_doctor_and_carriers.py::TestExternalRecordsCliAttentionAndCheckEngine.test_plan_readiness_staleness_recheck_and_check_ipd_review_stale`.
- `tests/slow_allowlist.txt` lists `tests/test_staleness_and_research_perf.py::test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads`; preserving its exact node name keeps `tests/slow_allowlist.txt` valid without modifying it.
- Bare `python3 -m pytest` selects only `@pytest.mark.core` tests under a 30-second wall-time budget (`conftest.py::pytest_sessionfinish`). Leaving the two new synthetic git-based regression tests unmarked runs them in targeted file runs and `make test-all` without consuming bare core-tier wall-time budget.
- Behavioral test convention (`GEMINI.md` Rule 6): tests must execute code and assert observable outputs, exit codes, and side effects rather than inspecting Python source files with `inspect`, `ast`, regular expressions, or line counting.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Reliability / Concurrency | `tests/test_staleness_and_research_perf.py::test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads` primes and queries the shared live `.aw/state/index.db` directly. If a concurrent `pytest-xdist` worker clears `review_staleness_cache`, rebuilds `.aw/state/index.db`, or causes a lock fallback between priming and the warm read, `review_staleness_index` falls back to `git log` and fails `assert subproc_calls == []`. |
| F-02 | Medium | Low | Concurrency / Test Isolation | `tests/test_attention_review_context.py::test_release_blocking_nogo_plan_in_markdown_board_and_stale_review` and `tests/test_companion_doctor_and_carriers.py::TestExternalRecordsCliAttentionAndCheckEngine.test_plan_readiness_staleness_recheck_and_check_ipd_review_stale` call `clear_review_staleness_cache()` with no `repo_root` argument. Under `agent_workflows/plan_readiness.py::clear_review_staleness_cache`, a zero-argument call deletes `review_staleness_cache` rows for every repository in `_SEEN_STALENESS_REPOS` and increments `_STALENESS_CLEAR_GEN`, which wipes `review_staleness_cache` in the shared live `.aw/state/index.db` during sibling `livecorpus` tests. |
| F-03 | Low | Low | Quality Assurance | No existing test verifies that a worker-private snapshot of `index.db` preserves zero-subprocess warm staleness reads even after the source repository's `index.db` has its `review_staleness_cache` cleared and its file unlinked and rebuilt. |
| F-04 | Low | Low | Traceability | Backlog item `40sij-tus70` refers to a non-existent `plan_review.py` module for `review_staleness_index`, whereas the shipped symbol is `agent_workflows/plan_readiness.py::review_staleness_index`. This plan targets the actual symbol without altering the backlog item's requirements. |

## Proposed changes (ordered, validatable)

### Entities and isolation boundaries

```mermaid
erDiagram
    LIVE_RECORDS ||--|| SHARED_INDEX_DB : "indexed by"
    SHARED_INDEX_DB ||--o{ PRIVATE_INDEX_DB : "online-backed up to"
    LIVE_RECORDS ||--|| PRIVATE_INDEX_DB : "queried against via private_ctx"
    STALENESS_PERF_TEST ||--|| PRIVATE_INDEX_DB : "primes and asserts warm reads on"
    ATTENTION_CTX_TEST ||--|| TEMP_REPO_A : "clears cache scoped to repo_root"
    COMPANION_DOCTOR_TEST ||--|| TEMP_REPO_B : "clears cache scoped to repo_root"
```

### Worker-private snapshot and warm-assertion flow

```mermaid
flowchart TD
    Start["test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads"] --> CheckDB{"Shared .aw/state/index.db exists?"}
    CheckDB -->|No| Skip["pytest.skip"]
    CheckDB -->|Yes| Snap["Acquire _cache_refresh_lock and run sqlite3.Connection.backup to tmp_path/state/index.db"]
    Snap --> SnapOK{"Backup succeeded?"}
    SnapOK -->|Yes| Bind["Enter _isolated_state_context (patch legacy_context; save & reset _STALENESS_CACHE and gen counters)"]
    SnapOK -->|No| Rebuild["Remove partial copy & sidecars; populate tmp_path/state/index.db via open_cache + check_freshness(private_ctx)"]
    Rebuild --> Bind
    Bind --> Prime["Prime plan_readiness.review_staleness_index and clear _STALENESS_CACHE"]
    Prime --> WarmStale["Run warm review_staleness_index under subprocess and read_text spies"]
    WarmStale --> AssertStale["Assert warm_stale == expected_stale, subproc_calls == [], md_reads == []"]
    AssertStale --> WarmRes["Run scoped_pipeline_state and cited_by_executed_ids under rglob, iter_scan_files, and read_text spies"]
    WarmRes --> AssertRes["Assert len(by_id) > 0, rglob_calls == [], iter_scan_calls == [], md_reads == []"]
    AssertRes --> Cleanup["Restore _STALENESS_CACHE, _SEEN_STALENESS_REPOS, _CLEARED_REPOS_AT_GEN, and _STALENESS_CLEAR_GEN"]
```

1. **Worker-private `index.db` snapshot and isolation in `tests/test_staleness_and_research_perf.py` (`E-01`, Remediation Risk: Low):** Add `_snapshot_index_db_to_private_state` and `_isolated_state_context`, update `test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads` to accept `tmp_path: Path` and run against the worker-private SQLite copy while preserving every zero-subprocess, zero-walk, and zero-read assertion.
2. **Deterministic regression coverage in `tests/test_staleness_and_research_perf.py` (`E-02`, Remediation Risk: Low):** Add synthetic behavioral tests proving (a) warm staleness hits stay at zero subprocesses and zero Markdown reads even after clearing and rebuilding the source repository's `index.db`, and (b) `clear_review_staleness_cache(repo_root=repo_b)` leaves `repo_a`'s SQLite staleness cache warm.
3. **Repo-scoped cache clears in `tests/test_attention_review_context.py` and `tests/test_companion_doctor_and_carriers.py` (`E-03`, Remediation Risk: Low):** Pass `repo_root=repo` and `repo_root=target` respectively so neither test clears other repositories' `review_staleness_cache` rows or bumps `_STALENESS_CLEAR_GEN`.
4. **Validation and commit (`E-04`, Remediation Risk: Low):** Run targeted tests (with `-m ""`), a parallel xdist live-corpus concurrency pass, `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest`, `mypy`, and scoped `aw` checks, then commit only the declared scope paths through `aw commit 80pom-fuv26`.

## Deferred / out of scope (with reason)

- Changing the signature or backward-compatible zero-argument behavior of `agent_workflows/plan_readiness.py::clear_review_staleness_cache`: out of scope because existing callers and `tests/test_staleness_and_research_perf.py::test_zero_arg_clear_review_staleness_cache_cross_process_invalidation` explicitly specify and test zero-argument cross-process invalidation.
  - Carrier-Declined: The zero-argument signature is a documented backward-compatible API tested directly by test_zero_arg_clear_review_staleness_cache_cross_process_invalidation; scoping test callers and isolating the live-corpus warm-cache test resolves the xdist race without breaking the API contract.
- Adding a cross-process file lock around `agent_workflows/plan_readiness.py::review_staleness_index` in production code: declined because production reads already use SQLite WAL mode with `busy_timeout` and fail-open semantics, and holding a long cross-process lock during live-corpus tests would serialize unrelated readers instead of isolating the test.
  - Carrier-Declined: Production staleness reads intentionally stay lock-free on the hot path; worker-private snapshot isolation in the live-corpus test removes test contention without adding production lock overhead.

## Scope check

- Over-scope: none. All three declared scope paths are test files directly responsible for the observed xdist race (`tests/test_staleness_and_research_perf.py`) or for clearing the live repository's `review_staleness_cache` during parallel test runs (`tests/test_attention_review_context.py`, `tests/test_companion_doctor_and_carriers.py`). Zero production modules and zero specifications are modified.
- Under-scope: none. Exhaustive search across `tests/` confirmed that only `tests/test_attention_review_context.py`, `tests/test_companion_doctor_and_carriers.py`, and the already-isolated `tests/test_staleness_and_research_perf.py::test_zero_arg_clear_review_staleness_cache_cross_process_invalidation` call `clear_review_staleness_cache()` without `repo_root`, and that `artifact_meta.legacy_context` is the single context-resolution choke point for `plan_readiness.review_staleness_index`, `research_index.scoped_pipeline_state`, and `research_index.cited_by_executed_ids`.

## Required tests / validation

- Targeted suites (including `livecorpus` tests): `python3 -m pytest tests/test_staleness_and_research_perf.py tests/test_attention_review_context.py tests/test_companion_doctor_and_carriers.py -m ""` (`V-01`, `V-02`, `V-03`, `V-04`).
- Parallel xdist live-corpus concurrency pass: `python3 -m pytest tests/test_staleness_and_research_perf.py tests/test_artifact_meta_body_cache.py tests/test_attention_review_context.py tests/test_companion_doctor_and_carriers.py tests/test_verbose_flag_reach.py tests/test_fields_flag_reach.py -m ""` (`V-04`).
- Core test suite correctness gate: `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest` (without `-n0`, extra `-q`, or `-p no:randomly`; per `CONTRIBUTING.md` "load-immune cached correctness gate", budget enforcement is disabled because this plan modifies zero `@pytest.mark.core` tests and does not depend on Set `core-tier`) (`V-04`).
- Static and scoped repository checks: `python3 -m mypy agent_workflows`, `aw check plans --agent`, `aw check citations .aw/records/plans/pending/20261223-xdistrace-01-80pom-fuv26-isolate-live-repo-warm-staleness-test-from-concurrent-xdist.ipd.md`, and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

N/A: this plan modifies test isolation in three test modules only and introduces no changes to Command-Line Interface (CLI) contracts, metadata schemas, production Application Programming Interfaces (APIs), or user-facing documentation.

## Open questions

No open questions. Backlog item `40sij-tus70` and repository evidence completely specify the race condition, the worker-private snapshot isolation mechanism, and the two remaining unscoped `clear_review_staleness_cache()` test callers without requiring human decisions or credentials.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste (a) `git diff -- tests/test_staleness_and_research_perf.py` showing `_snapshot_index_db_to_private_state` (including `-wal`/`-shm` cleanup, `private_ctx` fallback, and connection close in `finally`), `_isolated_state_context` (saving, resetting on entry, and restoring `_STALENESS_CACHE`, `_SEEN_STALENESS_REPOS`, `_CLEARED_REPOS_AT_GEN`, and `_STALENESS_CLEAR_GEN`), and `test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads` retaining all zero-subprocess (`subproc_calls == []`), zero-walk (`rglob_calls == []`, `iter_scan_calls == []`), and zero-read (`md_reads == []`) assertions, and (b) actual pytest output from `python3 -m pytest tests/test_staleness_and_research_perf.py -k test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads -m ""` (after running `aw index rebuild` if `.aw/state/index.db` was absent in the worktree) confirming the test passed (not skipped) with exit code 0.
  - Observed evidence:
    - (a) Committed diff (`git diff 8eb784a5f..b59404df8 -- tests/test_staleness_and_research_perf.py`, relevant hunks for `_snapshot_index_db_to_private_state`, `_isolated_state_context`, and `test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads`):
      ```diff
      +def _snapshot_index_db_to_private_state(repo_root: Path, private_state: Path) -> Path:
      +    """Create a worker-private SQLite snapshot of ``repo_root``'s ``index.db``."""
      +    base_ctx = _meta.legacy_context(repo_root)
      +    records_root = Path(base_ctx.logical_roots["records"])
      +    private_ctx = type(
      +        "LegacyContext",
      +        (),
      +        {
      +            "logical_roots": {
      +                "records": base_ctx.logical_roots["records"],
      +                "state": str(private_state),
      +            },
      +            "repo_root": base_ctx.repo_root,
      +            "_resolved_records_dir": getattr(base_ctx, "_resolved_records_dir", None),
      +        },
      +    )()
      +    private_state.mkdir(parents=True, exist_ok=True)
      +    src_db = Path(base_ctx.logical_roots["state"]) / "index.db"
      +    dst_db = private_state / "index.db"
      +
      +    copied = False
      +    try:
      +        with _meta._cache_refresh_lock(src_db):
      +            src_conn: Optional[sqlite3.Connection] = None
      +            dst_conn: Optional[sqlite3.Connection] = None
      +            try:
      +                src_conn = sqlite3.connect(
      +                    f"{src_db.resolve().as_uri()}?mode=ro",
      +                    uri=True,
      +                    timeout=30.0,
      +                )
      +                src_conn.execute("PRAGMA busy_timeout=30000;")
      +                dst_conn = sqlite3.connect(str(dst_db), timeout=30.0)
      +                src_conn.backup(dst_conn)
      +                copied = True
      +            finally:
      +                if dst_conn is not None:
      +                    with contextlib.suppress(sqlite3.Error):
      +                        dst_conn.close()
      +                if src_conn is not None:
      +                    with contextlib.suppress(sqlite3.Error):
      +                        src_conn.close()
      +    except (sqlite3.Error, OSError):
      +        copied = False
      +
      +    if not copied:
      +        for candidate in (
      +            dst_db,
      +            dst_db.with_name(dst_db.name + "-wal"),
      +            dst_db.with_name(dst_db.name + "-shm"),
      +        ):
      +            with contextlib.suppress(OSError):
      +                candidate.unlink()
      +        conn = _meta.open_cache(records_root, private_state, in_memory=False)
      +        try:
      +            _meta.check_freshness(
      +                conn,
      +                records_root,
      +                project_context=private_ctx,
      +                repo_root=repo_root,
      +            )
      +        finally:
      +            conn.close()
      +
      +    return dst_db
      +
      +
      +@contextlib.contextmanager
      +def _isolated_state_context(repo_root: Path, private_state: Path) -> Iterator[Any]:
      +    """Redirect ``artifact_meta.legacy_context(repo_root)`` to ``private_state`` and isolate staleness globals."""
      +    target_root = repo_root.resolve()
      +    real_legacy_context = _meta.legacy_context
      +    base_ctx = real_legacy_context(repo_root)
      +    private_ctx = type(
      +        "LegacyContext",
      +        (),
      +        {
      +            "logical_roots": {
      +                "records": base_ctx.logical_roots["records"],
      +                "state": str(private_state),
      +            },
      +            "repo_root": base_ctx.repo_root,
      +            "_resolved_records_dir": getattr(base_ctx, "_resolved_records_dir", None),
      +        },
      +    )()
      +
      +    def _patched_legacy_context(path: Union[str, Path]) -> Any:
      +        if Path(path).resolve() == target_root:
      +            return private_ctx
      +        return real_legacy_context(path)
      +
      +    saved_cache = dict(_pr._STALENESS_CACHE)
      +    saved_seen = set(_pr._SEEN_STALENESS_REPOS)
      +    saved_cleared = dict(_pr._CLEARED_REPOS_AT_GEN)
      +    saved_gen = _pr._STALENESS_CLEAR_GEN
      +    _pr._STALENESS_CACHE.clear()
      +    _pr._SEEN_STALENESS_REPOS.clear()
      +    _pr._CLEARED_REPOS_AT_GEN.clear()
      +    _pr._STALENESS_CLEAR_GEN = 0
      +    try:
      +        with patch.object(
      +            _meta, "legacy_context", side_effect=_patched_legacy_context
      +        ):
      +            yield private_ctx
      +    finally:
      +        _pr._STALENESS_CACHE.clear()
      +        _pr._STALENESS_CACHE.update(saved_cache)
      +        _pr._SEEN_STALENESS_REPOS.clear()
      +        _pr._SEEN_STALENESS_REPOS.update(saved_seen)
      +        _pr._CLEARED_REPOS_AT_GEN.clear()
      +        _pr._CLEARED_REPOS_AT_GEN.update(saved_cleared)
      +        _pr._STALENESS_CLEAR_GEN = saved_gen
      ...
      +@pytest.mark.livecorpus
      +def test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads(
      +    tmp_path: Path,
      +) -> None:
      ...
      +    private_state = tmp_path / "state"
      +    _snapshot_index_db_to_private_state(repo_root, private_state)
      +
      +    with _isolated_state_context(repo_root, private_state):
      +        ctx = _meta.legacy_context(repo_root)
      +        with _meta.scan_once():
      ...
      +                assert warm_stale == expected_stale
      +                assert subproc_calls == []
      +                assert md_reads == []
      ...
      +                assert len(by_id) > 0
      +                assert isinstance(cited, set)
      +                assert rglob_calls == []
      +                assert iter_scan_calls == []
      +                assert md_reads == []
      ```
    - (b) `python3 -m pytest tests/test_staleness_and_research_perf.py -k test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads -m ""` (`.aw/state/index.db` present in worktree; exit code 0):
      ```text
      .                                                                        [100%]
      NOTE: 12 tests were deselected by -m/-k and did not run (no marker filter was active; deselected by -k/--deselect)
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      1 passed in 1.99s
      ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste actual pytest output from `python3 -m pytest tests/test_staleness_and_research_perf.py -k "test_private_index_snapshot_isolates_warm_staleness_from_source_clear_and_rebuild or test_scoped_clear_review_staleness_cache_does_not_clear_other_repo_sqlite_rows" -m ""` confirming both new regression tests execute and pass with 0 failures and 0 skips.
  - Observed evidence:
    - `python3 -m pytest tests/test_staleness_and_research_perf.py -k "test_private_index_snapshot_isolates_warm_staleness_from_source_clear_and_rebuild or test_scoped_clear_review_staleness_cache_does_not_clear_other_repo_sqlite_rows" -m ""` (exit code 0):
      ```text
      ..                                                                       [100%]
      NOTE: 11 tests were deselected by -m/-k and did not run (no marker filter was active; deselected by -k/--deselect)
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      2 passed in 1.79s
      ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste (a) `git diff -- tests/test_attention_review_context.py tests/test_companion_doctor_and_carriers.py` showing `repo_root=repo` and `repo_root=target` passed to `clear_review_staleness_cache`, (b) `rg -n "clear_review_staleness_cache\(\s*\)" tests/` output confirming the only remaining executable zero-argument call in `tests/` is inside `tests/test_staleness_and_research_perf.py::test_zero_arg_clear_review_staleness_cache_cross_process_invalidation`, and (c) actual pytest output from `python3 -m pytest tests/test_attention_review_context.py tests/test_companion_doctor_and_carriers.py -k "test_release_blocking_nogo_plan_in_markdown_board_and_stale_review or test_plan_readiness_staleness_recheck_and_check_ipd_review_stale" -m ""` confirming both tests pass with exit code 0.
  - Observed evidence:
    - (a) `git diff 8eb784a5f..b59404df8 -- tests/test_attention_review_context.py tests/test_companion_doctor_and_carriers.py`:
      ```diff
      diff --git a/tests/test_attention_review_context.py b/tests/test_attention_review_context.py
      index 9addbee01..12ebe32aa 100644
      --- a/tests/test_attention_review_context.py
      +++ b/tests/test_attention_review_context.py
      @@ -661,7 +661,7 @@ def test_release_blocking_nogo_plan_in_markdown_board_and_stale_review(
               ),
               encoding="utf-8",
           )
      -    pr.clear_review_staleness_cache()
      +    pr.clear_review_staleness_cache(repo_root=repo)

           rc_md, out_md, err_md = _run_cli(
               ["attention", "--dir", str(repo), "--format", "markdown", "--details"]
      diff --git a/tests/test_companion_doctor_and_carriers.py b/tests/test_companion_doctor_and_carriers.py
      index 58ff6f215..a9eec76d8 100644
      --- a/tests/test_companion_doctor_and_carriers.py
      +++ b/tests/test_companion_doctor_and_carriers.py
      @@ -1678,7 +1678,7 @@ class TestExternalRecordsCliAttentionAndCheckEngine(unittest.TestCase):
                   )
                   assert companion is not None
                   with _patched_env(env):
      -                plan_readiness.clear_review_staleness_cache()
      +                plan_readiness.clear_review_staleness_cache(repo_root=target)
                       p_rev = _write_plan(
                           target,
                           "pending",
      ```
    - (b) `rg -n "clear_review_staleness_cache\(\s*\)" tests/`:
      ```text
      tests/test_staleness_and_research_perf.py
      383:    """Zero-arg clear_review_staleness_cache() invalidates pre-existing SQLite rows even when _SEEN_STALENESS_REPOS is empty."""
      384:    # Isolate global staleness-clear bookkeeping so zero-arg clear_review_staleness_cache()
      408:        _pr.clear_review_staleness_cache()
      ```
    - (c) `python3 -m pytest tests/test_attention_review_context.py tests/test_companion_doctor_and_carriers.py -k "test_release_blocking_nogo_plan_in_markdown_board_and_stale_review or test_plan_readiness_staleness_recheck_and_check_ipd_review_stale" -m ""` (exit code 0):
      ```text
      ..                                                                       [100%]
      NOTE: 28 tests were deselected by -m/-k and did not run (no marker filter was active; deselected by -k/--deselect)
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      2 passed in 2.48s
      ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste actual command outputs from: (a) `python3 -m pytest tests/test_staleness_and_research_perf.py tests/test_attention_review_context.py tests/test_companion_doctor_and_carriers.py -m ""` (exit 0, 0 failures); (b) `python3 -m pytest tests/test_staleness_and_research_perf.py tests/test_artifact_meta_body_cache.py tests/test_attention_review_context.py tests/test_companion_doctor_and_carriers.py tests/test_verbose_flag_reach.py tests/test_fields_flag_reach.py -m ""` (exit 0, 0 failures); (c) `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest` (exit 0, 0 failures, with wall time recorded); (d) `python3 -m mypy agent_workflows` (0 issues), `aw check plans --agent` (`outcome: conforms`, 0 errors, 0 warnings), `aw check citations .aw/records/plans/pending/20261223-xdistrace-01-80pom-fuv26-isolate-live-repo-warm-staleness-test-from-concurrent-xdist.ipd.md` (exit 0, 0 unresolved), and `aw sanitize --agent` (`outcome: clean`, `findings: 0`); and (e) `git show --stat HEAD` and `git status --short` confirming only the three declared scope paths were committed through `aw commit 80pom-fuv26` with a clean working tree.
  - Observed evidence:
    - (a) `python3 -m pytest tests/test_staleness_and_research_perf.py tests/test_attention_review_context.py tests/test_companion_doctor_and_carriers.py -m ""` (exit code 0):
      ```text
      ...........................................                              [100%]
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      43 passed in 5.03s
      ```
    - (b) `python3 -m pytest tests/test_staleness_and_research_perf.py tests/test_artifact_meta_body_cache.py tests/test_attention_review_context.py tests/test_companion_doctor_and_carriers.py tests/test_verbose_flag_reach.py tests/test_fields_flag_reach.py -m ""` (exit code 0):
      ```text
      ...............................................................          [100%]
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      63 passed in 15.90s
      ```
    - (c) `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest` (exit code 0):
      ```text
      NOTE: 12023 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      3983 passed, 1 skipped, 7 warnings in 28.51s
      ```
    - (d) Static and repository checks (all exit code 0):
      - `python3 -m mypy agent_workflows`:
        ```text
        Success: no issues found in 264 source files
        ```
      - `aw check plans --agent`:
        ```json
        {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"plans","findings":8,"findings_by_severity":{"error":0,"warning":0,"info":8},"evidence":["inventory","rules"]}
        ```
      - `aw check citations .aw/records/plans/pending/20261223-xdistrace-01-80pom-fuv26-isolate-live-repo-warm-staleness-test-from-concurrent-xdist.ipd.md`:
        ```text
        0 unresolved citation(s) across 1 file(s) (75 checked)
        ```
      - `aw sanitize --agent`:
        ```json
        {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12689,"findings":0,"evidence":["leak-scan"],"next":null}
        ```
    - (e) `aw commit 80pom-fuv26` (`b59404df8cd8f85e0faaee67f73580ca53d9b534`), `git show --stat HEAD`, and `git status --short`:
      ```text
      aw commit: committed 3 path(s): b59404df8cd8f85e0faaee67f73580ca53d9b534
      commit b59404df8cd8f85e0faaee67f73580ca53d9b534 (HEAD -> aw/lane/80pom-fuv26)
      test(80pom-fuv26): isolate live-repo warm staleness test and scope cache clears

       tests/test_attention_review_context.py      |   2 +-
       tests/test_companion_doctor_and_carriers.py |   2 +-
       tests/test_staleness_and_research_perf.py   | 467 +++++++++++++++++++++-------
       3 files changed, 363 insertions(+), 108 deletions(-)
      ```
      `git status --short` returned empty output (clean working tree).
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 80pom-fuv26 --by-human --message "<reason>"`) are required before execution.

Execution contract:
1. Open questions: none blocking.
2. Scope fence: declared `scope_paths` (inspect with `aw show 80pom-fuv26`) are `tests/test_staleness_and_research_perf.py`, `tests/test_attention_review_context.py`, and `tests/test_companion_doctor_and_carriers.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any declared-but-unmodified path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, inspect `git diff --cached --name-only` before committing, commit only this plan's modified paths through `aw commit 80pom-fuv26 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 80pom-fuv26 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
