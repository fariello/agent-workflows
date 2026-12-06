---
id: 79gec-naq67
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/79gec-naq67.jsonl; use `aw show 79gec-naq67`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Scope and persistently cache review staleness and DB-back research reclassification

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate the two repository-wide side passes identified in backlog item `57ket-jop16` (Order 02 of Set `attdbperf`, building on `68guy-yox20`). Persist `HEAD`-keyed review-staleness verdicts in `agent_workflows/plan_readiness.py::review_staleness_index` so repeated invocations avoid spawning full-history `git log --grep=^plan-review:` walks, and replace full-corpus research and executed-artifact disk walks in `agent_workflows/research_index.py` with scoped SQLite queries backed by `artifact_meta`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Persistent HEAD-keyed and incremental review-staleness cache in plan_readiness

- [x] E-01 Add fast Git `HEAD` Secure Hash Algorithm (SHA) resolution (`_resolve_head_sha`) and integrate persistent `review_staleness_cache` reads, writes, and ancestry-verified incremental `plan-review:` commit range checks (`<prev_head>..HEAD`) into `agent_workflows/plan_readiness.py::review_staleness_index`, updating `clear_review_staleness_cache` to invalidate both in-memory and persistent entries cleanly (including across processes via a generation counter).
  - Depends on: none
  - Expected outcome: `_resolve_head_sha(repo_root)` resolves the current `HEAD` commit hash (40- or 64-hex SHA) in sub-millisecond time by reading `.git/HEAD` (reusing relative-safe `gitdir:` + `commondir` resolution and `packed-refs`, with bounded symbolic-ref traversal and `git rev-parse HEAD` fallback, returning `None` for non-git or unborn-`HEAD` directories). `review_staleness_index` short-circuits on empty `plan_paths` or missing `HEAD`, includes `head_sha` in both in-memory and SQLite cache keys `(head_sha, plan_mtime_ns, plan_size, log_mtime_ns, log_size)`, and never persists `None` on transient git failures. On a warm cache hit across a fresh Python process (clearing `_STALENESS_CACHE` alone), `review_staleness_index` spawns zero `git log` or `git cat-file` subprocesses. When `HEAD` advances on a verified ancestor commit (`git merge-base --is-ancestor <prev_head> <head_sha>` exits 0) while plan and log `(mtime_ns, size)` are unchanged, an incremental `git log --grep=^plan-review: --format=%x01%H%x00%s --name-only <prev_head>..HEAD -- <plan_and_log_paths>` check reuses cached verdicts when no `plan-review:` subject commit touched the plan or its log, and falls through to full evaluation on rebase/reset/diverged history.
  - Execution state: performed

- [x] E-02 Avoid reading candidate Markdown files from disk in `agent_workflows/plan_readiness.py::review_staleness_index` when the persistent cache hits or when cached `artifact_meta` status already excludes non-candidate plans, ensuring `review_staleness_index` processes strictly the caller-supplied `plan_paths`.
  - Depends on: E-01
  - Expected outcome: For cache hits, `review_staleness_index` performs only `stat()` checks on the plan and companion log files and opens zero Markdown files. For cache misses on metadata-v2 repositories, `review_staleness_index` batch-queries `artifact_meta.query(type="ipd", id6s=..., include_fields=True)` once for logged candidates to filter non-candidate statuses (`draft`, `to-review`, `executed`, `superseded`, `not-executed`) without opening Markdown files, while preserving the `artifact_meta.read_text` fallback (and secondary `cand_id6` extraction + cache lookup) for unlogged plans, non-conforming filenames, or missing log rows. Non-git repositories and missing files preserve the existing empty-dict fail-safe behavior.
  - Execution state: performed

### Task group 2: Scoped SQLite pipeline positions and indexed executed citations in research_index

- [x] E-03 Add `agent_workflows/research_index.py::scoped_pipeline_state(repo_root, research_root, *, set_ids=None)` backed by `artifact_meta.query(type="research", set_ids=..., include_fields=True)` and `artifact_meta.body_metrics_batch` inside `with _am.scan_once(), _am.ephemeral_if_uninitialized():` on metadata-v2 repositories, with legacy `_scan_docs` fallback when `.aw/records/meta/` is absent.
  - Depends on: none
  - Expected outcome: `scoped_pipeline_state` returns `({}, {}, set())` immediately when `research_root` does not exist or `set_ids` is empty, and otherwise returns `(entries_by_id, positions, run_sets)` covering only conforming, frontmatter-valid research docs under `research_root` for the requested `set_ids` (or all research sets when `set_ids is None`) with zero `research_root.rglob("*.md")` walks, zero `.aw/state/` creation on uninitialized repos, and zero Markdown file opens when `body_metrics` hits. On cache miss for an individual doc, it reads only that doc to compute `has_research_body`; on pre-cutover fixtures without `.aw/records/meta/`, it delegates to `_scan_docs`. Results match `derive_pipeline_positions` and `run_prompt_set_ids` identically across `unrun`, `partial`, `synthesized`, cold-shelf (`reference`/`archive`), non-conforming/ignored files, and statusless-prompt (`status=""`) cases.
  - Execution state: performed

- [x] E-04 Update `agent_workflows/research_index.py::cited_by_executed_ids` to query `artifact_meta.query_research_citations(candidate_ids=...)` inside `with _am.scan_once(), _am.ephemeral_if_uninitialized():` on metadata-v2 repositories instead of walking executed plan, spec, and backlog files on disk, retaining the `iter_scan_files` fallback when `.aw/records/meta/` is absent.
  - Depends on: E-03
  - Expected outcome: On any metadata-v2 repository, `cited_by_executed_ids(repo_root, research_root, candidate_ids=...)` executes zero `iter_scan_files` walks, creates zero `.aw/state/` files on uninitialized directories, and performs zero Markdown reads, returning the exact set of candidate research `id6`s cited by executed plans (`plans/executed/`), implemented specs (`status == "implemented"`), or done backlog items (`backlog/done/` or `status == "done"`). Existing callers (`attention._reclassify_stale_research`, `research_index.check_drift`, and `research_archive`) receive identical results in sub-millisecond time.
  - Execution state: performed

### Task group 3: Behavioral, invalidation, fallback, and timing verification

- [x] E-05 Add behavioral and performance regression tests in `tests/test_staleness_and_research_perf.py` covering persistent staleness caching across `_STALENESS_CACHE` clears, zero-arg `clear_review_staleness_cache()` cross-process invalidation, invalidation on plan edit, log edit, new `plan-review:` commit, and non-ancestor `HEAD` reset/rebase, ancestor `HEAD` advance incremental checks (including log-only `plan-review:` commits), linked-worktree `HEAD` resolution, non-git and read-only safety, zero `rglob`/`iter_scan_files` walks in `scoped_pipeline_state` and `cited_by_executed_ids`, legacy fallback parity, and live-corpus warm timings; then run all review-staleness and research-index test suites.
  - Depends on: E-02, E-04
  - Expected outcome: `tests/test_staleness_and_research_perf.py` and all existing review-staleness and research-index suites pass unchanged (with deterministic zero-subprocess/zero-walk/zero-read assertions free of `pytest-xdist` wall-clock flakes), and standalone live-repository warm timings for `review_staleness_index` (3 plans) drop from ~458 ms to `< 5 ms` with zero `git log` calls while warm `cited_by_executed_ids` / `scoped_pipeline_state` drop from ~1,059 ms to `< 5 ms` with zero disk walks.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Review-staleness contract (`tests/test_review_staleness_advisory.py`, `tests/test_cutover_log_readiness_runner_and_review_seq.py`): `review_staleness_index(repo_root, plan_paths)` must return a dict mapping repo-relative Portable Operating System Interface (`POSIX`) paths to `ReviewStaleness`, never raise on non-git or unreadable inputs, detect both `answered-blocking-question` and `substantive-edit` (including log-only `scope_paths` edits via `artifact_meta.read_at`), and invalidate immediately when either the plan Markdown file or its `meta/<id6>.jsonl` log changes.
- In-memory cache clear contract: `plan_readiness.clear_review_staleness_cache()` takes zero required arguments and is called by tests to force fresh evaluation. Keep the zero-argument signature backward-compatible (add optional `repo_root: Optional[Path] = None`; when called without `repo_root`, clear `_STALENESS_CACHE` and increment a module-level bypass counter or clear known repos' persistent rows so a test calling `clear_review_staleness_cache()` genuinely bypasses stale persistent entries on the next call).
- Research pipeline-position contract (`agent_workflows/research_index.py::derive_pipeline_positions`, `tests/test_research_index.py`): shelf statuses (`reference`, `archive`) outrank pipeline position, `LANDED` means non-prompt members with `has_body=True`, and `run_prompt_set_ids` returns sets with position `partial` or `synthesized`.
- Executed citation contract (`agent_workflows/research_index.py::cited_by_executed_ids`, `tests/test_readers_record_modules.py`): citations inside the `research/` tree itself must never count; only executed plans (`plans/executed/...`), implemented specs, and done backlog items count.
- Prerequisite (`68guy-yox20`): `artifact_meta.read_review_staleness_cache`, `write_review_staleness_cache`, `clear_review_staleness_cache_rows`, `body_metrics_batch`, `query_research_citations`, and `query(..., set_ids=...)` are provided by Order 01 (`68guy-yox20`).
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
    I -->|"Yes"| J["Verify prev_head is ancestor of HEAD; run incremental git log --grep=^plan-review: prev_head..HEAD -- plan and log paths"]
    J --> K{"New plan-review commit or non-ancestor?"}
    K -->|"No"| L["Advance cached head_sha and reuse verdict"]
    K -->|"Yes"| M["Run full git log --grep=^plan-review: + cat-file --batch for misses only"]
    I -->|"No"| M
    M --> N["Persist updated verdicts to review_staleness_cache and return results"]
```

### Ordered changes

1. **`agent_workflows/plan_readiness.py` (E-01 and E-02):**
   - Add `_resolve_head_sha(repo_root: Path) -> Optional[str]` (proposed new symbol):
     - Reuse `artifact_core._resolve_git_metadata_dirs(repo_root)` (or equivalent relative-safe resolution of `.git` directory / `gitdir:` pointer / `commondir` file, resolving relative `gitdir:` against `repo_root` and relative `commondir` against `gitdir`).
     - Read `<gitdir>/HEAD` with bounded symbolic-ref traversal (preventing ref cycles): if a valid 40- or 64-hex SHA (`_HEX_SHA_RE`), return it directly; if `ref: <refname>`, read `<gitdir>/<refname>`, `<commondir>/<refname>`, or `<commondir>/packed-refs`.
     - Fall back to `subprocess.run(["git", "rev-parse", "HEAD"], ...)` only if direct ref parsing fails (for example, reftable backend or subdirectory repo); validate the returned string against `_HEX_SHA_RE` and return `None` when not a git repository or on unborn `HEAD`.
   - Include `head_sha` in `_STALENESS_CACHE` keys so committing a new `plan-review:` revision always invalidates cached verdicts even if file mtimes stay identical.
   - Update `clear_review_staleness_cache(repo_root: Optional[Path | str] = None) -> None`:
     - Clear `_STALENESS_CACHE`.
     - Track active cached `repo_root` paths in `_SEEN_STALENESS_REPOS`, plus a module-level generation counter `_STALENESS_CLEAR_GEN` and per-repo cleared generation map `_CLEARED_REPOS_AT_GEN`.
     - When `repo_root` is given, clear persistent rows via `artifact_meta.clear_review_staleness_cache_rows(project_context=ctx)` for that repo. When called with no arguments, clear persistent rows for all `_SEEN_STALENESS_REPOS`, increment `_STALENESS_CLEAR_GEN`, and reset `_CLEARED_REPOS_AT_GEN` so the next `review_staleness_index(repo, ...)` call clears any pre-existing SQLite rows for `repo` once even in a fresh process (while direct `_STALENESS_CACHE.clear()` leaves SQLite rows intact to simulate fresh-process hits).
   - Refactor `review_staleness_index(repo_root, plan_paths)`:
     - Return `{}` immediately when `plan_paths` is empty.
     - Resolve `repo_root_path = Path(repo_root).resolve()` once and compute `head_sha = _resolve_head_sha(repo_root_path)`. If `head_sha is None`, return `{}` without reading plan files, opening SQLite, or spawning git.
     - If `_CLEARED_REPOS_AT_GEN.get(repo_root_path, 0) < _STALENESS_CLEAR_GEN`, call `artifact_meta.clear_review_staleness_cache_rows(project_context=ctx)` once and record `_CLEARED_REPOS_AT_GEN[repo_root_path] = _STALENESS_CLEAR_GEN`. Record `repo_root_path` in `_SEEN_STALENESS_REPOS`.
     - Normalize `plan_paths`, stat each plan and its companion `meta/<id6>.jsonl` log (deriving `cand_id6` from `_naming.identity_parts(abs_path.name)` without reading Markdown, and computing `log_rel` when the log sits under `repo_root_path`).
     - Check `_STALENESS_CACHE` first, then batch-read persistent entries via `artifact_meta.read_review_staleness_cache(miss_rel_paths, project_context=ctx)`. Encode non-stale (`None`) rows as `reviewed_commit=None, reasons_json="[]", question_ids_json="[]"`, and stale `ReviewStaleness` rows with JSON-encoded `reasons` and `question_ids`; treat corrupt JSON on read as a cache miss.
     - Partition misses into:
       1. Exact persistent hits (`entry["head_sha"] == head_sha` and matching `(plan_mtime_ns, plan_size, log_mtime_ns, log_size)`) -> populate `_STALENESS_CACHE` and `results` with zero Markdown reads and zero git calls.
       2. `HEAD`-moved candidates (persistent entry exists with matching `(plan_mtime_ns, plan_size, log_mtime_ns, log_size)` and valid hex `prev_head_sha != head_sha`) -> group by `prev_head_sha`. For each distinct `prev_head_sha`, first validate `_HEX_SHA_RE.match(prev_head_sha)` and run `git merge-base --is-ancestor <prev_head_sha> <head_sha>` (never trust `prev_head..HEAD` without ancestry verification, because a reset or rebase/amend produces exit 0 with misleading output). If ancestry holds (exit 0), run `git log --grep=^plan-review: --format=%x01%H%x00%s --name-only <prev_head_sha>..HEAD -- <plan_and_log_paths>` (passing BOTH `rel_posix` and `log_rel` for every candidate in the group) and parse commits whose subject starts with `"plan-review:"`. For any candidate in that group not touched (neither plan nor log) by a `plan-review:` commit, reuse its cached verdict and write the updated `head_sha` back to `review_staleness_cache`; route touched candidates and non-ancestor groups to tier 3.
       3. Remaining cold or modified candidates -> on metadata-v2 repositories, batch-load candidate `State` rows via `artifact_meta.query(type="ipd", id6s=..., include_fields=True)` first for logged candidates with `cand_id6` so non-candidate statuses (`draft`, `to-review`, `executed`, `superseded`, `not-executed`) are skipped and cached as `None` (in both `_STALENESS_CACHE` and `review_staleness_cache`) without opening Markdown files. Preserve fallback to reading Markdown + `artifact_meta.read_text(text, record_type="ipd")` (including extracting `cand_id6` via `read_mirror_id6`/`read_loose_id` and re-checking cache when filename lacked an `id6`) for unlogged plans or missing query rows. Only for true `reviewed`/`approved`/`auto-approved` misses, read Markdown text, run `git log --grep=^plan-review: --format=%x01%H%x00%s --name-only -- <miss_plan_and_log_paths>` + `git cat-file --batch` + `review_staleness_from_texts`, store in `_STALENESS_CACHE`, and persist via `artifact_meta.write_review_staleness_cache` (never persisting `None` if `git log` or `git cat-file --batch` exited non-zero).

2. **`agent_workflows/research_index.py` (E-03 and E-04):**
   - Add `scoped_pipeline_state(repo_root: Path, research_root: Path, *, set_ids: Optional[Collection[str]] = None) -> Tuple[Dict[str, DocEntry], Dict[str, str], Set[str]]` (proposed new symbol):
     - Return `({}, {}, set())` immediately when `not research_root.is_dir()` or when `set_ids is not None and not set_ids`.
     - Resolve `rroot_res = research_root.resolve()` and `ctx, records_root, scan_repo = _meta_context_for_research_root(rroot_res, repo_root=repo_root)`.
     - When `(records_root / "meta").is_dir()` (metadata-v2 repository):
       - Wrap reads in `with _am.scan_once(), _am.ephemeral_if_uninitialized():` so uninitialized directories never create `.aw/state/index.db`.
       - Deduplicate `set_ids` (when provided) and query `_am.query(type="research", set_ids=set_ids, project_context=ctx, include_fields=True)`.
       - Map each row's `st.path` via `_am.source_path(st.path, records_root_res, scan_repo_res)` and filter to files under `rroot_res` (skipping `README.md`, companion `.data/` files via `R.companion_owner_stem`, ignored paths via `_core.is_ignored_path(abs_p, rroot_res, ignored_dirs)`, and non-conforming filenames where `R.parse_name(abs_p.name, repo_root=repo_root)` is `None`).
       - Fetch cached `has_research_body` values in one batch via `_am.body_metrics_batch(paths=matched_paths, project_context=ctx)`.
       - Build the research frontmatter dict from `State` (normalizing `created` via `_normalize_created_compact`, parsing `topic`/`consumed_by` via `_parse_cached_list`, extracting `outcome = str(f.get("outcome") or "")`, mapping `st.status is None` to `""` rather than `"None"` for statusless prompts), validate with `R.validate_frontmatter(fm, repo_root=repo_root)` (skipping invalid docs to match `_doc_entry`), and construct `DocEntry` records using `BodyMetrics.has_research_body` (falling back to single-file `has_research_body(abs_p.read_text(...))` only on a cache miss) and `rel = abs_p.relative_to(rroot_res).as_posix()`.
       - Compute `positions = derive_pipeline_positions(entries)` and `run_sets = run_prompt_set_ids(entries)` and return `(by_id, positions, run_sets)`.
     - When `(records_root / "meta").is_dir()` is False (legacy pre-cutover fixture), fall back to `_scan_docs(research_root, repo_root=repo_root)` (filtering to `set_ids` when supplied) and return `(by_id, positions, run_sets)`.
   - Update `cited_by_executed_ids(repo_root: Path, research_root: Path, *, candidate_ids: Optional[Sequence[str] | set[str]] = None) -> set`:
     - Keep the early return `if remaining is not None and not remaining: return set()`.
     - Resolve `ctx = _am.legacy_context(repo_root)` and `records_root = Path(ctx.logical_roots["records"])`.
     - When `(records_root / "meta").is_dir()` (metadata-v2 repository), run `with _am.scan_once(), _am.ephemeral_if_uninitialized(): return _am.query_research_citations(candidate_ids=remaining, project_context=ctx)` (zero `iter_scan_files` walks, zero Markdown file reads, and zero `.aw/state/` creation on uninitialized repos).
     - When `(records_root / "meta").is_dir()` is False, retain the existing `iter_scan_files` implementation unchanged for legacy pre-cutover fixtures.

3. **`tests/test_staleness_and_research_perf.py` (proposed new test file, E-05):**
   - Test `review_staleness_index`:
     - Cold call populates SQLite `review_staleness_cache`; clearing `_STALENESS_CACHE` alone (simulating a fresh CLI process) serves the next call from SQLite with zero `subprocess.run` / `subprocess.Popen` calls and zero Markdown `read_text` calls.
     - Editing the plan file, editing `meta/<id6>.jsonl`, committing an unrelated change (verifying ancestor-checked incremental `prev_head..HEAD` check reuses verdict), committing a new `plan-review:` change (both plan-body and log-only, invalidating the verdict), resetting/rebasing `HEAD` to a non-ancestor (falling back to full evaluation), resolving `HEAD` in a linked git worktree (relative `commondir`), and calling zero-arg `clear_review_staleness_cache()` (even after clearing `_SEEN_STALENESS_REPOS`) all produce exact expected verdicts.
     - Non-git directories and uninitialized / read-only `.aw/state/` directories do not raise and do not create `.aw/state/`.
   - Test `research_index.scoped_pipeline_state` and `cited_by_executed_ids`:
     - Spy on `Path.rglob`, `artifact_core.iter_scan_files`, and `Path.read_text` on a metadata-v2 fixture with multiple research sets and executed plans/specs/backlog items; assert 0 `rglob` calls, 0 `iter_scan_files` calls, 0 Markdown opens on warm cache, and 0 `.aw/state/` creation on uninitialized fixtures.
     - Verify exact parity with `_scan_docs` + `derive_pipeline_positions` + `run_prompt_set_ids` across `unrun`, `partial`, `synthesized`, `reference`/`archive` cold-shelf prompts, non-conforming/invalid research files, and statusless prompts.
     - Verify `cited_by_executed_ids` returns identical results for executed plans, implemented specs, done backlog items, ignores pending/draft artifacts and research-to-research citations, and retains legacy fallback when `.aw/records/meta/` is absent.
   - Live-corpus behavioral check: when `.aw/state/index.db` exists in this repository, assert deterministic zero-subprocess / zero-walk / zero-read behavior on warm `review_staleness_index` (3 plans after clearing `_STALENESS_CACHE`), `scoped_pipeline_state` (1 set), and `cited_by_executed_ids` (avoiding brittle tight wall-clock thresholds inside parallel `pytest-xdist` workers; verify the `< 5 ms` / `< 10 ms` wall-clock targets in the standalone `V-05` timing command).

## Deferred / out of scope (with reason)

- Wiring `attention.py` to call `review_staleness_index` and `_reclassify_stale_research` only after DB-first selector filtering.
  - Carrier: 32ren-yuh36
- Pushing `aw find` and `aw ipd board` onto DB-first SQLite queries and running whole-Set `< 50 ms` validation.
  - Carrier: 61suh-hid15
- Changing `research_index.check_drift` full-repository audit rules (`frontmatter-key-repeated`, `dangling-citation`, orphaned companion checks).
  - Carrier-Declined: `aw check research` is an explicit full-tree audit command outside `57ket-jop16`'s filtered query path (though `check_drift` automatically benefits from indexed `cited_by_executed_ids`).

## Scope check

- Over-scope: Modifying `artifact_meta.py` (completed in `68guy-yox20`), modifying `attention.py` (`32ren-yuh36`), modifying `cli.py` / `plans.py` / `plans_index.py` (`61suh-hid15`), or editing existing test files.
- Under-scope: Caching staleness in memory only (which fails on every new CLI process), omitting `head_sha` from cache keys (which goes stale on new `plan-review:` commits), or leaving `cited_by_executed_ids` walking disk when a `todo` research doc is matched. All of these are covered in E-01 through E-05.

## Required tests / validation

Run the new suite plus all existing review-staleness and research-index test suites using bare `python3 -m pytest` (never passing `-n0`, extra `-q`, or `-p no:randomly`):

1. `python3 -m pytest tests/test_staleness_and_research_perf.py`
2. `python3 -m pytest tests/test_review_staleness_advisory.py tests/test_cutover_log_readiness_runner_and_review_seq.py`
3. `python3 -m pytest tests/test_research_index.py tests/test_research_index_name_fm_mismatch.py tests/test_readers_record_modules.py`
4. Capture standalone warm timings on this repository for `review_staleness_index` (3 plans after priming `review_staleness_cache` once and clearing `_STALENESS_CACHE`), `scoped_pipeline_state`, and `cited_by_executed_ids` (if `.aw/state/index.db` does not exist yet in a fresh worktree, run `aw index rebuild` once first to warm it) and paste into `V-05`.
5. Run bare `python3 -m pytest` before finalizing.

## Spec / documentation sync

N/A for user-facing docs and specifications: this plan optimizes internal staleness and research-reclassification backends while keeping all CLI flags, exit codes, and verdict semantics unchanged. Update docstrings in `agent_workflows/plan_readiness.py` and `agent_workflows/research_index.py` where cache keys or scoped helpers are added.

## Open questions

None. Persistent cache storage (`68guy-yox20`), `clear_review_staleness_cache()` compatibility, git worktree `HEAD` resolution, and research citation semantics are fully established by repository code and tests.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)(as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction)name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste `git diff agent_workflows/plan_readiness.py` for `_resolve_head_sha`, persistent cache integration, ancestry-verified incremental `<prev_head>..HEAD` checks (with plan + log paths and `plan-review:` subject filtering), and `clear_review_staleness_cache` generation-counter invalidation, plus actual `python3 -m pytest tests/test_review_staleness_advisory.py tests/test_cutover_log_readiness_runner_and_review_seq.py tests/test_staleness_and_research_perf.py` output proving zero `git log` subprocesses on persistent cache hits and exact invalidation on file, log, `plan-review:` commit, and non-ancestor `HEAD` changes.
  - Observed evidence:
    Diff excerpts from `git diff agent_workflows/plan_readiness.py`:
    ```diff
    +_HEX_SHA_RE = re.compile(r"\A(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})\Z")
    +_MAX_SYMREF_DEPTH = 16
    +_STALENESS_CACHE: Dict[Tuple[Any, ...], Optional[ReviewStaleness]] = {}
    +_SEEN_STALENESS_REPOS: Set[Path] = set()
    +_STALENESS_CLEAR_GEN: int = 0
    +_CLEARED_REPOS_AT_GEN: Dict[Path, int] = {}
    +def _resolve_head_sha(repo_root: Path) -> Optional[str]:
    +    # Reads .git/HEAD via artifact_core._resolve_git_metadata_dirs, bounded symbolic-ref traversal,
    +    # loose refs + packed-refs lookup, and git rev-parse HEAD fallback.
    +def _encode_staleness_cache_row(...) -> Dict[str, Any]: ...
    +def _decode_staleness_cache_row(...) -> Tuple[bool, Optional[ReviewStaleness]]: ...
    +def _parse_plan_review_git_log(...) -> Dict[str, str]: ...
    +def clear_review_staleness_cache(repo_root: Optional[Path | str] = None) -> None:
    +    # Clears _STALENESS_CACHE, deletes persistent rows for repo_root or _SEEN_STALENESS_REPOS,
    +    # and increments _STALENESS_CLEAR_GEN + resets _CLEARED_REPOS_AT_GEN on zero-arg clear.
    # Inside review_staleness_index:
    +    if not plan_paths: return {}
    +    head_sha = _resolve_head_sha(repo_root_path)
    +    if head_sha is None: return {}
    +    persisted = _meta.read_review_staleness_cache(list(mem_misses.keys()), project_context=ctx)
    +    # Tier 1 exact persistent hit (head_sha + plan/log mtime_ns & size) -> 0 git calls, 0 reads
    +    # Tier 2 HEAD-moved candidate -> git merge-base --is-ancestor <prev_head> <head_sha>
    +    #   + incremental git log --grep=^plan-review: <prev_head>..HEAD -- <plan_and_log_paths>
    +    # Tier 3 cold miss -> full git log + cat-file --batch; never persists None on git error
    ```
    Actual `python3 -m pytest tests/test_review_staleness_advisory.py tests/test_cutover_log_readiness_runner_and_review_seq.py tests/test_staleness_and_research_perf.py` output:
    ```text
    ...............................                                          [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    31 passed in 3.67s
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste `git diff agent_workflows/plan_readiness.py` showing cache-hit zero-read path, batched `artifact_meta.query` status prefiltering, and legacy/unlogged `read_text` fallback, plus actual `python3 -m pytest tests/test_staleness_and_research_perf.py tests/test_review_staleness_advisory.py` output proving zero Markdown opens on cache hits and strict scoping to supplied `plan_paths`.
  - Observed evidence:
    Diff excerpts from `git diff agent_workflows/plan_readiness.py`:
    ```diff
    # Tier 1 & Tier 2 hits return without opening any Markdown files.
    # Tier 3 cold misses on metadata-v2 repos batch-query artifact_meta before opening Markdown:
    +        with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
    +            has_meta_dir = (records_root / "meta").is_dir()
    +            logged_id6s = [m.cand_id6 for m in cold_misses if m.has_log and m.cand_id6]
    +            if has_meta_dir and logged_id6s:
    +                qres = _meta.query(type="ipd", id6s=logged_id6s, project_context=ctx, include_fields=True)
    +            # Non-candidate statuses (draft, to-review, executed, superseded, not-executed) are
    +            # cached as None without reading Markdown; unlogged/non-conforming filenames fall back
    +            # to read_text + read_mirror_id6/read_loose_id + secondary cache lookup.
    ```
    Actual `python3 -m pytest tests/test_staleness_and_research_perf.py tests/test_review_staleness_advisory.py` output:
    ```text
    ........................                                                 [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    24 passed in 4.82s
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste `git diff agent_workflows/research_index.py` for `scoped_pipeline_state` (including `ephemeral_if_uninitialized()`, `research_root` boundary filtering, and frontmatter validation), plus actual `python3 -m pytest tests/test_research_index.py tests/test_research_index_name_fm_mismatch.py tests/test_staleness_and_research_perf.py` output proving zero `rglob` walks, zero `.aw/state/` creation on uninitialized repos, and exact pipeline-position parity with `_scan_docs`.
  - Observed evidence:
    Diff excerpts from `git diff agent_workflows/research_index.py`:
    ```diff
    +def _log_state_to_frontmatter(st: Any, *, parsed: Optional[R.ResearchName] = None) -> Dict[str, object]: ...
    +def scoped_pipeline_state(
    +    repo_root: Path,
    +    research_root: Path,
    +    *,
    +    set_ids: Optional[Collection[str]] = None,
    +) -> Tuple[Dict[str, DocEntry], Dict[str, str], Set[str]]:
    +    if not research_root.is_dir(): return {}, {}, set()
    +    # Empty set_ids -> return {}, {}, set(); absent records/meta/ -> delegate to _scan_docs.
    +    with _am.scan_once(), _am.ephemeral_if_uninitialized():
    +        res = _am.query(type="research", set_ids=target_sets, project_context=ctx, include_fields=True)
    +        # Boundary-filter to rroot_res, skip README/ignored/companion/non-conforming/invalid FM
    +        metrics_by_path = _am.body_metrics_batch(paths=matched_paths, project_context=ctx)
    +    # Fallback to single-file has_research_body(abs_p.read_text(...)) only on individual cache miss.
    ```
    Live-corpus parity check (`167` research docs): `scan=167, db=167; by_id equal: True; positions equal: True; run_sets equal: True`.
    Actual `python3 -m pytest tests/test_research_index.py tests/test_research_index_name_fm_mismatch.py tests/test_staleness_and_research_perf.py` output:
    ```text
    ..............................................................           [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    62 passed in 6.38s
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste `git diff agent_workflows/research_index.py` for `cited_by_executed_ids` (wrapped in `scan_once()` + `ephemeral_if_uninitialized()`), plus actual `python3 -m pytest tests/test_research_index.py tests/test_readers_record_modules.py tests/test_staleness_and_research_perf.py` output proving zero `iter_scan_files` walks on metadata-v2 repositories, zero `.aw/state/` creation on uninitialized repos, and exact legacy fallback parity.
  - Observed evidence:
    Diff excerpts from `git diff agent_workflows/research_index.py`:
    ```diff
    # Inside cited_by_executed_ids:
     ctx = _am.legacy_context(repo_root)
     records_root = Path(ctx.logical_roots["records"])
    +if (records_root / "meta").is_dir():
    +    with _am.scan_once(), _am.ephemeral_if_uninitialized():
    +        return _am.query_research_citations(
    +            candidate_ids=remaining, project_context=ctx
    +        )
    # Retains iter_scan_files fallback when records/meta/ is absent.
    ```
    Actual `python3 -m pytest tests/test_research_index.py tests/test_readers_record_modules.py tests/test_staleness_and_research_perf.py` output:
    ```text
    .......................................................................  [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    71 passed in 3.50s
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Paste actual `python3 -m pytest tests/test_staleness_and_research_perf.py` output, actual standalone live-repository warm timing output for `review_staleness_index` (3 plans after priming `review_staleness_cache` and clearing `_STALENESS_CACHE`), `scoped_pipeline_state`, and `cited_by_executed_ids` (warming `.aw/state/index.db` once via `aw index rebuild` first if absent in a fresh worktree), and the final summary from bare `python3 -m pytest`.
  - Observed evidence:
    1. `aw index rebuild`:
       ```text
       ✓ CONFORMS  rebuilt .aw/state/index.db: 3701 artifacts, 32 walkthroughs, 1646 review files, 21891 events; valid: 3733, invalid: 0
       ```
    2. `python3 -m pytest tests/test_staleness_and_research_perf.py`:
       ```text
       ...........                                                              [100%]
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       11 passed in 2.43s
       ```
    3. Standalone live-repository warm timings (post-format, `.aw/state/index.db` warm):
       ```text
       review_staleness_index (3 plans) warm persistent (_STALENESS_CACHE cleared, best of 5): 2.50 ms (all: [2.6, 2.53, 2.53, 2.5, 2.53], subprocesses=0)
       scoped_pipeline_state (set=51dig-qiz30, docs=1) warm SQLite (best of 5): 1.35 ms (all: [8.6, 1.45, 1.36, 1.35, 1.35])
       cited_by_executed_ids (unfiltered, hits=228) warm SQLite (best of 5): 2.43 ms (all: [3.3, 2.72, 2.51, 2.44, 2.43])
       cited_by_executed_ids (candidates=1, hits=1) warm SQLite (best of 5): 0.06 ms (all: [0.18, 0.08, 0.07, 0.06, 0.06])
       ```
    4. `mypy agent_workflows/plan_readiness.py agent_workflows/research_index.py`: `Success: no issues found in 2 source files`.
    5. Full validation suite (`aw suite`, core tier pytest):
       ```text
       3110 passed, 1 skipped, 11 warnings in 67.28s (0:01:07)
       ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Approval and execution contract:

1. **Prerequisites:** Execution is gated on `executed:68guy-yox20`, which provides `review_staleness_cache`, `body_metrics_batch`, `query_research_citations`, and `query(..., set_ids=...)`.
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/plan_readiness.py`, `agent_workflows/research_index.py`, and `tests/test_staleness_and_research_perf.py`. Reconcile any necessary out-of-fence edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` at finalize; stop only for a genuinely unsafe condition (such as missing prerequisite symbols or an unresolvable concurrent edit conflict).
3. **Validation honesty (HARD MUST):** Paste actual test and timing runner outputs verbatim into every `V-*` `Observed evidence:` field; never claim un-run checks passed.
4. **Path-scoped commits:** Commit only changed files through `aw commit 79gec-naq67 -- <paths>`; never use `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. **Post-gate lifecycle transition:** After every `E-*` is `performed` and every `V-*` is `pass`, the lifecycle transition depends on execution mode: inside an automated runner lane (`aw oc run` / `aw agy run`), the runner owns `aw ipd finalize`; in a direct/interactive execution session, the executor runs `aw ipd finalize 79gec-naq67 --actor <agent/model> --message "<summary>" --apply`. Never hand-roll a `git mv` to `.aw/records/plans/executed/`.
