---
subject: 29cib-gic14
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/29cib-gic14.jsonl; use `aw show 29cib-gic14`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 29cib-gic14

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01` item 2, `V-01` | Did not require documenting resolved-path preconditions for `analytics_roots` and `path_is_resolved=True` on `path_is_within_analytics` | Added an explicit requirement in `E-01` item 2 (and `V-01`) to document that `analytics_roots` entries must already be resolved `Path` objects and `path_is_resolved=True` may only be passed for already-resolved paths | Clarifies the caller security precondition on the package-wide containment guard (`PR-003`) |
| `E-03` items 1-2, `V-03` | Tested only `repo is not None` and non-empty `analytics_roots` | Added parity coverage for `repo=None` (`resolve_analytics_roots(None, reference_path=...)` vs. `path_is_within_analytics(path)`) and explicit empty `analytics_roots=()` asserting zero `resolve_project_context` calls while preserving structural fallback | Covers both `resolve_analytics_roots` branches and proves `is not None` handling for empty sequences (`PR-002`) |
| `E-04` item 2 bullet 4, `V-04` | Named `analytics/snapshots` without specifying the canonical root | Specified canonical `runner_shared.analytics_snapshots_dir(repo)` (`<canonical_runs_root>/analytics/snapshots`) | Prevents an executor from pointing at a custom non-`runs` parent where neither canonical roots nor structural fallback matches (`PR-003`) |
| `E-05` item 4 and Expected outcome, `Proposed changes` item 5, `Required tests / validation`, `V-05` item (e) | Required exit-0 output from repo-wide `aw check --agent` | Scoped the check to `aw check plans 29cib-gic14 --agent` alongside `aw sanitize --agent` | Repo-wide `aw check --agent` currently exits 1 due to unrelated pre-existing corpus defects (`68jot-noy13`, `31goq-xoy46`), making an exit-0 demand unsatisfiable within this plan's scope fence (`PR-001`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. Yes. Adds `agent_workflows/runner_shared.py::resolve_analytics_roots` and optional keyword-only parameters (`analytics_roots`, `path_is_resolved`) to `agent_workflows/runner_shared.py::path_is_within_analytics` (relied on by nine modules) and optional keyword-only `analytics_roots` to public `agent_workflows/run_index.py` helpers (`discover_run_dirs`, `run_index_relevant_files`, `compute_source_fingerprint`); no spec, CLI, schema, or config changes, and all existing signatures remain backward-compatible.
2. Yes. Touches `agent_workflows/runner_shared.py::path_is_within_analytics`, the package-wide containment guard protecting the reserved `analytics/` namespace (used by analytics write/delete guards and run-index exclusion); touches none of the `quickpipe.excluded_paths` files.
3. No. Five execution items across four task groups touching two closely coupled production modules (`agent_workflows/runner_shared.py`, `agent_workflows/run_index.py`) and their two core-tier test modules (`tests/test_runner_shared.py`, `tests/test_run_index_core.py`).
4. Yes. All four work paths are declared in `.aw/records/meta/29cib-gic14.jsonl` (`scope_paths`, unchanged during review).
5. Yes. A regression in `path_is_within_analytics` could allow analytics write/delete guards to misclassify paths or cause `run_index` to ingest analytics outputs or miss real run files, though git rollback is straightforward.
- Selected tier: `standard` (contract-adjacent containment predicate shared across nine modules; full `R1`, `R2`, `R3`, and `R4` checks applied).

AW-TIER: standard

### Step R1

- Checked: backlog `.aw/records/backlog/graduated/20261221-runidxperf-01-60cuv-way33-cache-analytics-root-in-run-index-walk.backlog.md`, carrier plan `.aw/records/plans/pending/20261219-runindex-05-28sut-fag42-document-run-index-measure-cold-and-warm-refresh-latency-and.ipd.md` (status `approved`, owns `docs/run-analytics.md`, `CHANGELOG.md`, `tests/test_run_index_performance.py`), specification `.aw/records/specs/implementing/20261101-specsplitidx-01-54kat-nex28-run-index.spec.md`, `agent_workflows/runner_shared.py` (`state_root` lines 457-473, `ANALYTICS_DIRNAME` line 528, `analytics_root` line 534, `path_is_within_analytics` lines 554-605, module-level `Sequence` import line 158, function-local import convention), `agent_workflows/run_index.py` (`build_privacy_context` lines 695-730, `resolve_runs_root` line 1149, `_is_analytics_entry` line 1168, `discover_run_dirs` line 1176, `run_index_relevant_files` line 1219, `compute_source_fingerprint` line 1269, `_extract_run_file_rows` line 1844, `refresh_run_index` line 3703, module-level `Sequence` import line 34), `agent_workflows/run_analytics_cache.py::run_is_terminal` lines 292-326, `agent_workflows/run_analytics_sources.py` lines 525-550, all eight other callers of `path_is_within_analytics` (`run_viewer.py`, `run_cli.py`, `completion.py`, `run_analytics_cache.py`, `run_analytics_cli.py`, `run_analytics_report.py`, `run_analytics_sources.py`, `run_analytics_wizard.py`), `tests/test_runner_shared.py::CanonicalRunsRootTests` (`@pytest.mark.core` at line 1922, lines 1960-2140), `tests/test_run_index_core.py` (`pytestmark = pytest.mark.core` line 20, lines 1-450 and 660-1087), `pyproject.toml`, `GUIDING_PRINCIPLES.md` P16, and `tests/tools/pinscan.py`.
- All code symbols, decorators, module imports, caller lists, carrier links, and metadata entries resolved accurately. Verified empirically that `pytest --collect-only` collects all five `tests/test_run_index_*.py` modules under default `addopts`, `pinscan --json` reports zero candidates in `tests/test_runner_shared.py` and `tests/test_run_index_core.py`, `aw sanitize --agent` exits 0, `aw check plans 29cib-gic14 --agent` exits 0, and repo-wide `aw check --agent` currently exits 1 due to unrelated pre-existing corpus defects (`PR-001`).

### Step R2

- Checked: `E-01`..`E-05` to `V-01`..`V-05` 1:1 bijection, `scope_paths` and `item_dependencies` (`none`) in `.aw/records/meta/29cib-gic14.jsonl`, re-derivation convention (zero hardcoded collected test counts or binding invented test names in `V-*`), runtime-demonstration reachability, evidence feasibility, `IPD-Q502` (no disguised prose preconditions), execution contract in `## Approval and execution gate` (scope-fence justification wording without stop-on-scope, honesty rule, path-scoped `aw commit 29cib-gic14`, conditional runner/standalone finalize), and `aw ipd lint --phase author --agent` / `--phase review-finalize --agent` (both `outcome: clean`, exit 0, 0 findings).
- Found and fixed `PR-001` (HIGH): `E-05` and `V-05` demanded exit 0 from repo-wide `aw check --agent`, which is unsatisfiable on HEAD (exits 1 on unrelated `68jot-noy13` and `31goq-xoy46`). Scoped to `aw check plans 29cib-gic14 --agent` and `aw sanitize --agent` across all five locations.
- Found and fixed `PR-003` (LOW): clarified canonical `runner_shared.analytics_snapshots_dir(repo)` in `E-04` item 2 bullet 4 and `V-04` so the target path is unambiguous and reachable.

### Step R3

- Checked: trust boundaries and containment semantics of `agent_workflows/runner_shared.py::path_is_within_analytics` across write/delete guards (`run_analytics_cache.py`, `run_analytics_cli.py`, `run_analytics_report.py`, `run_analytics_wizard.py`) and read-only exclusion callers (`run_index.py`, `run_viewer.py`, `run_cli.py`, `completion.py`, `run_analytics_sources.py`), symlink resolution in `run_index_relevant_files` (`os.walk(..., followlinks=False)`, `cur_dir_resolved = cur_dir.resolve()`, `stat.S_ISREG(fpath.lstat().st_mode)` guaranteeing regular non-symlink files before `path_is_resolved=True`, while keeping `path_is_resolved=False` on directory entries `cur_dir / dname`), privacy filtering in `run_index.py` (untouched), and side-effect-free purity (no directories or files created).
- Confirmed no bypass of symlink resolution, `..` traversal handling, structural `runs/analytics` fallback, or sibling-name rejection (`analytics_backup`, `analytics.json`). Added explicit docstring precondition requirement in `E-01` item 2 and `V-01` (`PR-003`) so future callers cannot safely misunderstand `analytics_roots` or `path_is_resolved=True`.

### Step R4

- Checked: correctness and data integrity (`resolve_analytics_roots` deduplication via `dict.fromkeys`, `is not None` checks rather than truthiness for `analytics_roots` and `resolved_state_root`, `resolved_runs_root` reuse when `runs_root is None` yielding 1 total `resolve_project_context` call, and appending `(resolved_runs_root / ANALYTICS_DIRNAME).resolve()` when `runs_root` is custom; verified no other function called inside `refresh_run_index` calls `resolve_project_context`), architecture and KISS (single containment authority in `runner_shared.py`, zero duplicated matching logic, function-local `find_project_root` import preserving runner import graphs), anti-regression and testing coverage (`PR-002` closed missing `E-03` tests for `repo=None` and explicit empty `analytics_roots=()`; verified behavioral-only P16 compliance and core-tier timing well below the 2s slow threshold), right-sizing (5 focused single-concern E-items across 4 scope paths; no split warranted), Mermaid flowchart alignment with prose (`technical-writing.md` requirement 12), and `## Spec / documentation sync` truthfulness (`54kat-nex28` unaffected; `28sut-fag42` owns docs/changelog/benchmark).

### Step S5

- Checked: pre-existing `OQ-01` (`Blocking: no`, `Status: resolved`, `Owner: plan author`, backed by `agent_workflows/run_analytics_sources.py:528`), `## Deferred / out of scope` carriers (`Carrier-Declined` for other callers; `Carrier: 28sut-fag42` verified on disk), and all three Round 1 findings (`PR-001`, `PR-002`, `PR-003`).
- All three findings have `Overall: Low` remediation risk and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, zero open questions were resolved or added by this review round (so `### Decisions` is omitted), and zero human decisions are needed (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, swept all cross-references (`E-01`, `E-03`, `E-04`, `E-05`, `Proposed changes`, `Required tests / validation`, `V-01`, `V-03`, `V-04`, `V-05`) with zero stale occurrences of `aw check --agent`, and passed `aw ipd lint --phase review-finalize --agent` (`outcome: clean`, exit 0, 0 findings). No Pass 2 is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | Unsatisfiable repo-wide `aw check --agent` exit-0 demand (R2) | `.aw/records/plans/pending/20261221-runidxperf-01-29cib-gic14-cache-resolved-analytics-roots-across-run-index-discovery-an.ipd.md` `E-05` item 4, `V-05` item (e); live `aw check --agent` exit 1 (`68jot-noy13` error, `31goq-xoy46` warning) | `E-05` and `V-05` required exit-0 output from repo-wide `aw check --agent`, which already exits 1 on HEAD due to unrelated pre-existing corpus defects outside this plan's scope fence. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `aw check --agent` with `aw check plans 29cib-gic14 --agent` (verified exit 0, `outcome: conforms`) alongside `aw sanitize --agent` across `E-05`, `Proposed changes`, `Required tests / validation`, and `V-05` (recommendation strength: `strong`). |
| PR-002 | MEDIUM | UNDER-SCOPE | Missing `E-03` tests for `repo=None` and explicit empty `analytics_roots=()` (R4) | `.aw/records/plans/pending/20261221-runidxperf-01-29cib-gic14-cache-resolved-analytics-roots-across-run-index-discovery-an.ipd.md` `E-01` items 1-2, `E-03` items 1-2, `V-03` | `E-01` defines the `repo=None` (`reference_path` + `find_project_root` + `Path.cwd()`) branch of `resolve_analytics_roots` and `analytics_roots is not None` handling, but `E-03` only specified tests for `repo is not None` and non-empty `analytics_roots`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `repo=None` parity assertions (`resolve_analytics_roots(None, reference_path=...)` vs. `path_is_within_analytics(path)`) and explicit empty `analytics_roots=()` zero-call assertions in `E-03` items 1-2 and `V-03` (recommendation strength: `strong`). |
| PR-003 | LOW | IN-SCOPE | Docstring security precondition in `E-01` and canonical snapshot root clarity in `E-04` (R3/R2) | `.aw/records/plans/pending/20261221-runidxperf-01-29cib-gic14-cache-resolved-analytics-roots-across-run-index-discovery-an.ipd.md` `E-01` item 2, `E-04` item 2 bullet 4, `V-01`, `V-04`; `agent_workflows/runner_shared.py:554` (`path_is_within_analytics`) | `E-01` item 2 did not require documenting resolved-path preconditions for `analytics_roots` and `path_is_resolved=True` on the shared containment guard, and `E-04` item 2 bullet 4 did not specify canonical `runner_shared.analytics_snapshots_dir(repo)`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added the docstring precondition requirement in `E-01` item 2 and `V-01`, and specified canonical `runner_shared.analytics_snapshots_dir(repo)` in `E-04` item 2 bullet 4 and `V-04` (recommendation strength: `strong`). |
