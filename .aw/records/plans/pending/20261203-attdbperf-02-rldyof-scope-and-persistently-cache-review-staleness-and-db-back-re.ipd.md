---
id: rldyof
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/rldyof.jsonl; use `aw show rldyof`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Scope and persistently cache review staleness and DB-back research reclassification

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate the two repository-wide side passes identified in backlog item `mt4ddz` (Order 02 of Set `attdbperf`, building on `0da2wl`). Persist `HEAD`-keyed review-staleness verdicts in `agent_workflows/plan_readiness.py::review_staleness_index` so repeated invocations avoid spawning full-history `git log --grep=^plan-review:` walks, and replace full-corpus research and executed-artifact disk walks in `agent_workflows/research_index.py` with scoped SQLite queries backed by `artifact_meta`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Persistent HEAD-keyed and incremental review-staleness cache in plan_readiness

- [ ] E-01 Add fast Git `HEAD` Secure Hash Algorithm (SHA) resolution (`_resolve_head_sha`) and integrate persistent `review_staleness_cache` reads, writes, and incremental `plan-review:` commit range checks (`<prev_head>..HEAD`) into `agent_workflows/plan_readiness.py::review_staleness_index`, updating `clear_review_staleness_cache` to invalidate both in-memory and persistent entries cleanly.
  - Depends on: none
  - Expected outcome: `_resolve_head_sha(repo_root)` resolves the current `HEAD` commit hash in sub-millisecond time by reading `.git/HEAD` (including linked worktree `gitdir:` + `commondir` pointers and `packed-refs`, with `git rev-parse HEAD` fallback, returning `None` for non-git directories). `review_staleness_index` includes `head_sha` in both in-memory and SQLite cache keys `(head_sha, plan_mtime_ns, plan_size, log_mtime_ns, log_size)`. On a warm cache hit across a fresh Python process, `review_staleness_index` spawns zero `git log` or `git cat-file` subprocesses. When `HEAD` advances on an ancestor commit while plan and log `(mtime_ns, size)` are unchanged, an incremental `git log --grep=^plan-review: <prev_head>..HEAD -- <paths>` check reuses cached verdicts without walking full repository history.
  - Execution state: pending

- [ ] E-02 Avoid reading candidate Markdown files from disk in `agent_workflows/plan_readiness.py::review_staleness_index` when the persistent cache hits or when cached `artifact_meta` status already excludes non-candidate plans, ensuring `review_staleness_index` processes strictly the caller-supplied `plan_paths`.
  - Depends on: E-01
  - Expected outcome: For cache hits, `review_staleness_index` performs only `stat()` checks on the plan and companion log files and opens zero Markdown files. For cache misses on metadata-v2 repositories, `review_staleness_index` batch-queries `artifact_meta.query(type="ipd", id6s=..., include_fields=True)` once to filter non-candidate statuses (`draft`, `to-review`, `executed`, `superseded`, `not-executed`) before reading Markdown text, and falls back to `artifact_meta.read_text` only when no log exists. Non-git repositories and missing files preserve the existing empty-dict fail-safe behavior.
  - Execution state: pending

### Task group 2: Scoped SQLite pipeline positions and indexed executed citations in research_index

- [ ] E-03 Add `agent_workflows/research_index.py::scoped_pipeline_state(repo_root, research_root, *, set_ids=None)` backed by `artifact_meta.query(type="research", set_ids=..., include_fields=True)` and `artifact_meta.body_metrics_batch` on metadata-v2 repositories, with legacy `_scan_docs` fallback when `.aw/records/meta/` is absent.
  - Depends on: none
  - Expected outcome: `scoped_pipeline_state` returns `(entries_by_id, positions, run_sets)` covering only the requested research `set_ids` (or all research sets when `set_ids is None`) with zero `research_root.rglob("*.md")` walks and zero Markdown file opens when `body_metrics` hits. On cache miss for an individual doc, it reads only that doc to compute `has_research_body`; on pre-cutover fixtures without `.aw/records/meta/`, it delegates to `_scan_docs`. Results match `derive_pipeline_positions` and `run_prompt_set_ids` identically across `unrun`, `partial`, `synthesized`, cold-shelf (`reference`/`archive`), and statusless-prompt cases.
  - Execution state: pending

- [ ] E-04 Update `agent_workflows/research_index.py::cited_by_executed_ids` to query `artifact_meta.query_research_citations(candidate_ids=...)` on metadata-v2 repositories instead of walking executed plan, spec, and backlog files on disk, retaining the `iter_scan_files` fallback when `.aw/records/meta/` is absent.
  - Depends on: E-03
  - Expected outcome: On any metadata-v2 repository, `cited_by_executed_ids(repo_root, research_root, candidate_ids=...)` executes zero `iter_scan_files` walks and zero Markdown reads, returning the exact set of candidate research `id6`s cited by executed plans (`plans/executed/`), implemented specs (`status == "implemented"`), or done backlog items (`backlog/done/` or `status == "done"`). Existing callers (`attention._reclassify_stale_research`, `research_index.check_drift`, and `research_archive`) receive identical results in sub-millisecond time.
  - Execution state: pending

### Task group 3: Behavioral, invalidation, fallback, and timing verification

- [ ] E-05 Add behavioral and performance regression tests in `tests/test_staleness_and_research_perf.py` covering persistent staleness caching across cache clears / fresh reads, invalidation on plan edit, log edit, and new `plan-review:` commit, ancestor `HEAD` advance incremental checks, non-git and read-only safety, zero `rglob`/`iter_scan_files` walks in `scoped_pipeline_state` and `cited_by_executed_ids`, legacy fallback parity, and live-corpus timings; then run all review-staleness and research-index test suites.
  - Depends on: E-02, E-04
  - Expected outcome: `tests/test_staleness_and_research_perf.py` and all existing review-staleness and research-index suites pass unchanged, warm `review_staleness_index` for 3 plans drops from ~458 ms to `< 5 ms` with zero `git log` calls, and warm `cited_by_executed_ids` / `scoped_pipeline_state` drop from ~1,059 ms to `< 5 ms` with zero disk walks.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Review-staleness contract (`tests/test_review_staleness_advisory.py`, `tests/test_cutover_log_readiness_runner_and_review_seq.py`): `review_staleness_index(repo_root, plan_paths)` must return a dict mapping repo-relative Portable Operating System Interface (`POSIX`) paths to `ReviewStaleness`, never raise on non-git or unreadable inputs, detect both `answered-blocking-question` and `substantive-edit` (including log-only `scope_paths` edits via `artifact_meta.read_at`), and invalidate immediately when either the plan Markdown file or its `meta/<id6>.jsonl` log changes.
- In-memory cache clear contract: `plan_readiness.clear_review_staleness_cache()` takes zero required arguments and is called by tests to force fresh evaluation. Keep the zero-argument signature backward-compatible (add optional `repo_root: Optional[Path] = None`; when called without `repo_root`, clear `_STALENESS_CACHE` and increment a module-level bypass counter or clear known repos' persistent rows so a test calling `clear_review_staleness_cache()` genuinely bypasses stale persistent entries on the next call).
- Research pipeline-position contract (`agent_workflows/research_index.py::derive_pipeline_positions`, `tests/test_research_index.py`): shelf statuses (`reference`, `archive`) outrank pipeline position, `LANDED` means non-prompt members with `has_body=True`, and `run_prompt_set_ids` returns sets with position `partial` or `synthesized`.
- Executed citation contract (`agent_workflows/research_index.py::cited_by_executed_ids`, `tests/test_readers_record_modules.py`): citations inside the `research/` tree itself must never count; only executed plans (`plans/executed/...`), implemented specs, and done backlog items count.
- Prerequisite (`0da2wl`): `artifact_meta.read_review_staleness_cache`, `write_review_staleness_cache`, `clear_review_staleness_cache_rows`, `body_metrics_batch`, `query_research_citations`, and `query(..., set_ids=...)` are provided by Order 01 (`0da2wl`).
- Behavioral tests only: spy on `subprocess.run`, `subprocess.Popen`, `artifact_core.iter_scan_files`, and `Path.rglob`/`Path.read_text` at runtime; never inspect source code via `ast`, `inspect`, regex, or line counting.

## Findings

Baseline measurements collected in this workspace (`.aw/state/index.db` warm, 46 `reviewed`/`approved`/`auto-approved` plans, 167 research entries, 27 `todo` research items):

| Measurement | Observed baseline | Root cause |
| --- | --- | --- |
| `plan_readiness.review_staleness_index` for all 46 candidate plans (cold process) | 1,729.50 ms | Runs `git log --grep=^plan-review:` across full git history, reads all 46 plan files, runs `git cat-file --batch`, and replays 46 `artifact_meta.read_at` calls. |
| `plan_readiness.review_staleness_index` for 3 candidate plans (cold process vs in-memory warm) | 458.78 ms cold vs 4.22 ms warm | Even 3 plans pay 458 ms for `git log --grep=^plan-review:` on every fresh CLI invocation because `_STALENESS_CACHE` is process-local only. |
| `git rev-parse HEAD` subprocess cost | 1.98 ms | Lightweight fallback; direct `.git/HEAD` read takes `< 0.2 ms`. |
| `research_index._scan_docs` on `.aw/records/research` (167 docs) | 251.98 ms | Calls `research_root.rglob("*.md")` and `p.read_text()` on every research doc in the repository before filtering to matched sets. |
| `attention._reclassify_stale_research` on full repository (3,695 items) | 1,059.05 ms | Calls `_scan_docs` (252 ms) plus `cited_by_executed_ids` (~800 ms walking executed plan, spec, and backlog Markdown files on disk). |

## Proposed changes (ordered, validatable)

### Component relationships

```mermaid
erDiagram
    REVIEW_STALENESS_INDEX ||--|| RESOLVE_HEAD_SHA : "keys verdicts by"
    REVIEW_STALENESS_INDEX ||--o| REVIEW_STALENESS_CACHE : "persists via artifact_meta in"
    SCOPED_PIPELINE_STATE ||--|| ARTIFACT_META_QUERY : "queries matched research sets via"
    SCOPED_PIPELINE_STATE ||--|| BODY_METRICS_BATCH : "reads has_research_body via"
    CITED_BY_EXECUTED_IDS ||--|| QUERY_RESEARCH_CITATIONS : "queries indexed citations via"
```

### Persistent review-staleness resolution flow

```mermaid
flowchart TD
    A["Call review_staleness_index(repo_root, plan_paths)"] --> B["Resolve head_sha via _resolve_head_sha"]
    B --> C{"Valid git HEAD?"}
    C -->|"No"| D["Return {} immediately"]
    C -->|"Yes"| E["Stat candidate plans and meta/<id6>.jsonl logs"]
    E --> F["Check in-memory _STALENESS_CACHE and SQLite review_staleness_cache"]
    F --> G{"Exact hit on head_sha + plan/log mtime and size?"}
    G -->|"Yes"| H["Return cached verdict (0 file reads, 0 git log)"]
    G -->|"No"| I{"Cached prev_head_sha with unchanged plan/log mtime and size?"}
    I -->|"Yes"| J["Run incremental git log --grep=^plan-review: prev_head..HEAD -- paths"]
    J --> K{"New plan-review commit or non-ancestor?"}
    K -->|"No"| L["Advance cached head_sha and reuse verdict"]
    K -->|"Yes"| M["Run full git log --grep=^plan-review: + cat-file --batch for misses only"]
    I -->|"No"| M
    M --> N["Persist updated verdicts to review_staleness_cache and return results"]
```

### Ordered changes

1. **`agent_workflows/plan_readiness.py` (E-01 and E-02):**
   - Add `_resolve_head_sha(repo_root: Path) -> Optional[str]` (proposed new symbol):
     - Locate the repository's `.git` directory or worktree `gitdir:` file (and `commondir` when present).
     - Read `HEAD`; if detached 40-hex SHA, return it directly; if `ref: <refname>`, read `<gitdir>/<refname>`, `<commondir>/<refname>`, or `<commondir>/packed-refs`.
     - Fall back to `subprocess.run(["git", "rev-parse", "HEAD"], ...)` only if direct ref parsing fails (for example, reftable backend); return `None` when not a git repository or unborn `HEAD`.
   - Include `head_sha` in `_STALENESS_CACHE` keys so committing a new `plan-review:` revision always invalidates cached verdicts even if file mtimes stay identical.
   - Update `clear_review_staleness_cache(repo_root: Optional[Path | str] = None) -> None`:
     - Clear `_STALENESS_CACHE`.
     - Track active cached `repo_root` paths in a module set `_SEEN_STALENESS_REPOS` and clear persistent rows via `artifact_meta.clear_review_staleness_cache_rows` for `repo_root` (when given) or for all `_SEEN_STALENESS_REPOS` (when called with no arguments), preserving zero-argument backward compatibility.
   - Refactor `review_staleness_index(repo_root, plan_paths)`:
     - Resolve `repo_root_path = Path(repo_root).resolve()` once and compute `head_sha = _resolve_head_sha(repo_root_path)`. If `head_sha is None`, return `{}` without reading plan files or spawning git.
     - Normalize `plan_paths`, stat each plan and its companion `meta/<id6>.jsonl` log (deriving `cand_id6` from `_naming.identity_parts(abs_path.name)` without reading Markdown).
     - Check `_STALENESS_CACHE` first, then batch-read persistent entries via `artifact_meta.read_review_staleness_cache(miss_rel_paths, project_context=ctx)`.
     - Partition misses into:
       1. Exact persistent hits (`entry["head_sha"] == head_sha` and matching `(plan_mtime_ns, plan_size, log_mtime_ns, log_size)`) -> populate `_STALENESS_CACHE` and `results` with zero Markdown reads and zero git calls.
       2. `HEAD`-moved candidates (persistent entry exists with matching `(plan_mtime_ns, plan_size, log_mtime_ns, log_size)` and non-empty `prev_head_sha != head_sha`) -> group by `prev_head_sha` and verify ancestry + `git log --grep=^plan-review: <prev_head_sha>..HEAD --name-only -- <paths>`. If exit code is 0 and no `plan-review:` commit touched a plan or its log, reuse its cached verdict and write the updated `head_sha` back to `review_staleness_cache`.
       3. Remaining cold or modified candidates -> on metadata-v2 repositories, batch-load candidate `State` rows via `artifact_meta.query(type="ipd", id6s=..., include_fields=True)` first so non-candidate statuses (`draft`, `to-review`, `executed`, `superseded`, `not-executed`) are skipped and cached as `None` without opening Markdown files. Only for true `reviewed`/`approved`/`auto-approved` misses, read Markdown text, run `git log --grep=^plan-review: -- <miss_paths>` + `git cat-file --batch` + `review_staleness_from_texts`, store in `_STALENESS_CACHE`, and persist via `artifact_meta.write_review_staleness_cache`.

2. **`agent_workflows/research_index.py` (E-03 and E-04):**
   - Add `scoped_pipeline_state(repo_root: Path, research_root: Path, *, set_ids: Optional[Collection[str]] = None) -> Tuple[Dict[str, DocEntry], Dict[str, str], Set[str]]` (proposed new symbol):
     - Resolve `ctx, records_root, scan_repo = _meta_context_for_research_root(research_root, repo_root=repo_root)`.
     - When `(records_root / "meta").is_dir()` (metadata-v2 repository):
       - If `set_ids is not None` and empty, return `({}, {}, set())` immediately.
       - Query `artifact_meta.query(type="research", set_ids=set_ids, project_context=ctx, include_fields=True)` inside `scan_once()`.
       - Fetch cached `has_research_body` values in one batch via `artifact_meta.body_metrics_batch(paths=[st.path for st in rows if st.path], project_context=ctx)`.
       - Build `DocEntry` records directly from `State` + `BodyMetrics` (using `R.parse_name` on filename only; falling back to `has_research_body(abs_p.read_text(...))` only if a row is absent from `body_metrics`), skipping companion `.data/` files and ignored paths.
       - Compute `positions = derive_pipeline_positions(entries)` and `run_sets = run_prompt_set_ids(entries)` and return `(by_id, positions, run_sets)`.
     - When `(records_root / "meta").is_dir()` is False (legacy pre-cutover fixture), fall back to `_scan_docs(research_root, repo_root=repo_root)` and return `(by_id, positions, run_sets)`.
   - Update `cited_by_executed_ids(repo_root: Path, research_root: Path, *, candidate_ids: Optional[Sequence[str] | set[str]] = None) -> set`:
     - Keep the early return `if remaining is not None and not remaining: return set()`.
     - Resolve `ctx = _am.legacy_context(repo_root)` and `records_root = Path(ctx.logical_roots["records"])`.
     - When `(records_root / "meta").is_dir()` (metadata-v2 repository), return `_am.query_research_citations(candidate_ids=remaining, project_context=ctx)` directly (zero `iter_scan_files` walks, zero Markdown file reads).
     - When `(records_root / "meta").is_dir()` is False, retain the existing `iter_scan_files` implementation unchanged for legacy pre-cutover fixtures.

3. **`tests/test_staleness_and_research_perf.py` (proposed new test file, E-05):**
   - Test `review_staleness_index`:
     - Cold call populates SQLite `review_staleness_cache`; clearing `_STALENESS_CACHE` alone (simulating a fresh CLI process) serves the next call from SQLite with zero `subprocess.run` / `subprocess.Popen` calls and zero Markdown `read_text` calls.
     - Editing the plan file, editing `meta/<id6>.jsonl`, committing an unrelated change (verifying incremental `prev_head..HEAD` check reuses verdict), committing a new `plan-review:` change (invalidating the verdict), and calling `clear_review_staleness_cache()` all produce exact expected verdicts.
     - Non-git directories and uninitialized / read-only `.aw/state/` directories do not raise and do not create `.aw/state/`.
   - Test `research_index.scoped_pipeline_state` and `cited_by_executed_ids`:
     - Spy on `Path.rglob`, `artifact_core.iter_scan_files`, and `Path.read_text` on a metadata-v2 fixture with multiple research sets and executed plans/specs/backlog items; assert 0 `rglob` calls, 0 `iter_scan_files` calls, and 0 Markdown opens on warm cache.
     - Verify exact parity with `_scan_docs` + `derive_pipeline_positions` + `run_prompt_set_ids` across `unrun`, `partial`, `synthesized`, `reference`/`archive` cold-shelf prompts, and statusless prompts.
     - Verify `cited_by_executed_ids` returns identical results for executed plans, implemented specs, done backlog items, ignores pending/draft artifacts and research-to-research citations, and retains legacy fallback when `.aw/records/meta/` is absent.
   - Live-corpus timing test: when `.aw/state/index.db` exists in this repository, assert warm `review_staleness_index` (3 plans), `scoped_pipeline_state` (1 set), and `cited_by_executed_ids` (matched candidate IDs) each complete in `< 10 ms`.

## Deferred / out of scope (with reason)

- Wiring `attention.py` to call `review_staleness_index` and `_reclassify_stale_research` only after DB-first selector filtering.
  - Carrier: lg94q6
- Pushing `aw find` and `aw ipd board` onto DB-first SQLite queries and running whole-Set `< 50 ms` validation.
  - Carrier: iukwg4
- Changing `research_index.check_drift` full-repository audit rules (`frontmatter-key-repeated`, `dangling-citation`, orphaned companion checks).
  - Carrier-Declined: `aw check research` is an explicit full-tree audit command outside `mt4ddz`'s filtered query path (though `check_drift` automatically benefits from indexed `cited_by_executed_ids`).

## Scope check

- Over-scope: Modifying `artifact_meta.py` (completed in `0da2wl`), modifying `attention.py` (`lg94q6`), modifying `cli.py` / `plans.py` / `plans_index.py` (`iukwg4`), or editing existing test files.
- Under-scope: Caching staleness in memory only (which fails on every new CLI process), omitting `head_sha` from cache keys (which goes stale on new `plan-review:` commits), or leaving `cited_by_executed_ids` walking disk when a `todo` research doc is matched. All of these are covered in E-01 through E-05.

## Required tests / validation

Run the new suite plus all existing review-staleness and research-index test suites using bare `python3 -m pytest` (never passing `-n0`, extra `-q`, or `-p no:randomly`):

1. `python3 -m pytest tests/test_staleness_and_research_perf.py`
2. `python3 -m pytest tests/test_review_staleness_advisory.py tests/test_cutover_log_readiness_runner_and_review_seq.py`
3. `python3 -m pytest tests/test_research_index.py tests/test_research_index_name_fm_mismatch.py tests/test_readers_record_modules.py`
4. Capture warm timings on this repository for `review_staleness_index` (3 plans, fresh in-memory cache), `scoped_pipeline_state`, and `cited_by_executed_ids` and paste into `V-05`.
5. Run bare `python3 -m pytest` before finalizing.

## Spec / documentation sync

N/A for user-facing docs and specifications: this plan optimizes internal staleness and research-reclassification backends while keeping all CLI flags, exit codes, and verdict semantics unchanged. Update docstrings in `agent_workflows/plan_readiness.py` and `agent_workflows/research_index.py` where cache keys or scoped helpers are added.

## Open questions

None. Persistent cache storage (`0da2wl`), `clear_review_staleness_cache()` compatibility, git worktree `HEAD` resolution, and research citation semantics are fully established by repository code and tests.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)(as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction)name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste `git diff agent_workflows/plan_readiness.py` for `_resolve_head_sha`, persistent cache integration, incremental `<prev_head>..HEAD` checks, and `clear_review_staleness_cache`, plus actual `python3 -m pytest tests/test_review_staleness_advisory.py tests/test_cutover_log_readiness_runner_and_review_seq.py tests/test_staleness_and_research_perf.py` output proving zero `git log` subprocesses on persistent cache hits and exact invalidation on file, log, and `plan-review:` commit changes.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste `git diff agent_workflows/plan_readiness.py` showing cache-hit zero-read path and batched `artifact_meta.query` status prefiltering, plus actual `python3 -m pytest tests/test_staleness_and_research_perf.py tests/test_review_staleness_advisory.py` output proving zero Markdown opens on cache hits and strict scoping to supplied `plan_paths`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste `git diff agent_workflows/research_index.py` for `scoped_pipeline_state`, plus actual `python3 -m pytest tests/test_research_index.py tests/test_research_index_name_fm_mismatch.py tests/test_staleness_and_research_perf.py` output proving zero `rglob` walks on metadata-v2 repositories and exact pipeline-position parity with `_scan_docs`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste `git diff agent_workflows/research_index.py` for `cited_by_executed_ids`, plus actual `python3 -m pytest tests/test_research_index.py tests/test_readers_record_modules.py tests/test_staleness_and_research_perf.py` output proving zero `iter_scan_files` walks on metadata-v2 repositories and exact legacy fallback parity.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste actual `python3 -m pytest tests/test_staleness_and_research_perf.py` output, actual live-repository warm timing output for `review_staleness_index` (3 plans after clearing in-memory cache), `scoped_pipeline_state`, and `cited_by_executed_ids`, and the final summary from bare `python3 -m pytest`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Approval and execution contract:

1. **Prerequisites:** Execution is gated on `executed:0da2wl`, which provides `review_staleness_cache`, `body_metrics_batch`, `query_research_citations`, and `query(..., set_ids=...)`.
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/plan_readiness.py`, `agent_workflows/research_index.py`, and `tests/test_staleness_and_research_perf.py`. Justify any necessary out-of-fence edit at finalize (`--scope-reason`).
3. **Validation honesty (HARD MUST):** Paste actual test and timing runner outputs verbatim into every `V-*` `Observed evidence:` field; never claim un-run checks passed.
4. **Path-scoped commits:** Commit only changed files through `aw commit rldyof -- <paths>`; never push without an explicit human directive.
5. **Post-gate lifecycle transition:** After every `E-*` is `performed` and every `V-*` is `pass`, finalize via `aw ipd finalize rldyof --actor <agent/model> --message "<summary>" --apply`.
