---
id: 93gim-xeb44
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/93gim-xeb44.jsonl; use `aw show 93gim-xeb44`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Index open questions in the SQLite open_questions table

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add a rebuildable `open_questions` table to the local metadata cache `.aw/state/index.db` (specification `95cah-bic45` R-04, "Standardized structured open questions and runner prompt format"). The cache is a gitignored SQLite file that `agent_workflows/artifact_meta.py` keeps in sync with the tracked records, re-reading only files whose `(mtime_ns, size)` changed. After this child implementation plan document (IPD), one query answers "which open questions (OQs) are open or blocking, in which artifact or Set" for both structured `v2` questions (from metadata logs, child `95dor-gud91`, metadata-log open-question events) and legacy Markdown `## Open questions` entries, without scanning Markdown. `body_metrics` counts and `aw attention` agree with the table under both warm and cold caches.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Table and legacy parser

- [x] E-01 Add the `open_questions` table and its three indexes to `agent_workflows/artifact_meta.py::generate_schema`, register `"open_questions"` in `agent_workflows/artifact_meta.py::CACHE_TABLES_4_5A`, and bump `agent_workflows/artifact_meta.py::LOADER_VERSION` from `"log_v3"` to `"log_v4"` (`95cah-bic45` R-04).
  - Depends on: none
  - Expected outcome:
    - The `CREATE TABLE IF NOT EXISTS open_questions` data definition language (DDL) statement has the exact 15 columns (`artifact_id`, `qid`, `set_id`, `artifact_type`, `artifact_status`, `format`, `status`, `blocking`, `recommendation_strength`, `created_at`, `resolved_at`, `resolved_by`, `summary`, `source_path`, `source_seq`) and `PRIMARY KEY (artifact_id, qid)` listed in spec `95cah-bic45` R-04. Indexes exist on `(status, blocking)`, `(set_id, status)`, and `(artifact_id)`.
    - `CACHE_TABLES_4_5A` contains 31 sorted entries including `"open_questions"`. `tests/test_artifact_meta_body_cache.py` is updated from `30` to `31`, and `tests/test_artifact_meta_read.py` from `"log_v3"` to `"log_v4"`.
    - Opening an existing `.aw/state/index.db` built under `"log_v3"` automatically rebuilds it through `agent_workflows/artifact_meta.py::compute_schema_hash`.
  - Execution state: performed
- [x] E-02 Add `agent_workflows/open_questions.py::parse_legacy_open_questions(text)` returning one compact record per legacy Markdown `### <qid>:` heading inside `## Open questions` (`95cah-bic45` R-04).
  - Depends on: E-01
  - Expected outcome:
    - Parses both `### OQ-` and `### RQ-` headings inside `## Open questions` across plan, spec, and backlog bodies, using the same section-detection and resolved-status heuristics as `agent_workflows/attention.py::count_question_stats` (`RQ-` prefix, `\bRESOLVED\b` in heading, `- Status:` in `resolved`/`closed`/`done`/`answered` -> `status="resolved"`, `- Status: deferred` -> `status="deferred"`, other open/pending/unresolved or absent status -> `status="open"`, `- Blocking: ... (resolved)` and `- Resolution...: RESOLVED` -> `status="resolved"`).
    - Each record holds question identifier (`qid`), `blocking` (`bool`, from `- Blocking:`; a missing or unparseable value reads as `True`, matching `agent_workflows/plan_readiness.py::_open_question_blocks` / `has_unresolved_blocking_question`), `status` (`"open"`, `"resolved"`, or `"deferred"`), `owner` (from `- Owner:`, or `""`), and `summary` (heading text after `qid`, collapsed to one line and truncated to `<= 160` characters). If a legacy Markdown body repeats the same `qid` heading, duplicates are deduplicated deterministically so `INSERT OR REPLACE` never fails on `PRIMARY KEY (artifact_id, qid)`.
    - Over every plan, spec, and backlog record in this repository, the unresolved count (`status in ("open", "deferred")`) equals `attention.count_question_stats(text)[0]` and the resolved count (`status == "resolved"`) equals `attention.count_question_stats(text)[1]` (zero mismatches; checked in `V-02`).
  - Execution state: performed

### Task group 2: Incremental sync and counts

- [x] E-03 Populate `open_questions` incrementally inside `agent_workflows/artifact_meta.py::_load_sources`, `replay`, and `_project_artifact_body` with zero extra file opens and full load-order independence (`95cah-bic45` R-04).
  - Depends on: E-02
  - Expected outcome:
    - `agent_workflows/artifact_meta.py::replay` emits `projection_data["open_questions"]` (compact index rows including the 160-char single-line `summary` extracted from the active `oq_open`/`oq_revise` event's `subject_and_purpose` during the single replay pass, WITHOUT storing prose on `State.open_questions` so `rev_log_states.state_json` remains prose-free).
    - When a log (`role == "log"`) is loaded in `_load_sources`:
      - `_delete_artifact_projection(conn, id6)` does NOT wipe `format = 'legacy'` rows in `open_questions` (preserving legacy rows when only the metadata log changed and the `.md` file was untouched).
      - The log path deletes `open_questions WHERE artifact_id = ? AND format = 'v2'`, inserts the new `format = 'v2'` rows from `proj["open_questions"]` (with `source_path` as the repo-relative Portable Operating System Interface (POSIX) path via `_records_rel_prefix`, e.g. `.aw/records/meta/<id>.jsonl`, and `source_seq = active_seq`), deletes any `format = 'legacy'` rows for `artifact_id` whose `qid` now exists in `v2` (so load order between `.md` and `.jsonl` never matters), and runs `UPDATE open_questions SET artifact_status = ?, set_id = ?, artifact_type = ? WHERE artifact_id = ?` so surviving `legacy` rows reflect status/set changes without re-reading `.md`.
    - When a plan, spec, or backlog `.md` file is projected in `_project_artifact_body`, it deletes `open_questions WHERE artifact_id = ? AND format = 'legacy'` (when `file_id6` is known; or `WHERE source_path = ? AND format = 'legacy'`), looks up existing `format = 'v2'` `qid`s for `file_id6` and `(type, status, set_id)` from `artifacts` (defaulting `artifact_type` to `"ipd"`/`"spec"`/`"backlog"` when the `.md` loads before its log), and inserts `format = 'legacy'` rows from `parse_legacy_open_questions(text_s)` (skipping any `qid` already present in `v2`, using the already-decoded `text_s` and repo-relative POSIX `source_path`).
    - When a source is removed (`role == "removed"`): removing a `.jsonl` log deletes `open_questions WHERE artifact_id = ? AND format = 'v2'` (and all rows if the artifact has no remaining `.md` source); removing a `.md` file deletes `open_questions WHERE source_path = ? AND format = 'legacy'` (preserving newly moved rows during `git mv`, matching `90pak-fox29`).
    - Unchanged files incur zero opens and zero added `stat()`/`readdir()` calls: `open_questions` updates run only on the existing changed-source paths inside `_load_sources`.
  - Execution state: performed
- [x] E-04 Reconcile `body_metrics.oqs`/`rqs` with `open_questions`, update the uncached fallback in `agent_workflows/attention.py::_enrich_body_metrics`, and add `open_question_rows` and `open_question_counts` to `agent_workflows/artifact_meta.py` (`95cah-bic45` R-04).
  - Depends on: E-03
  - Expected outcome:
    - A shared helper `_sync_body_metrics_oq_counts(conn, artifact_id)` recomputes `oqs` (count of `open_questions` rows for `artifact_id` with `status IN ('open', 'deferred')`, matching `attention.count_question_stats`'s unresolved count) and `rqs` (count with `status = 'resolved'`) and writes them to `body_metrics WHERE id6 = ?`. Both the `role == "log"` path (when a log changes without modifying `.md`) and `_project_artifact_body` (after updating `legacy` rows, so `.md` loading after `.jsonl` never overwrites `v2` counts) call this helper, eliminating double-counting and order-dependence.
    - `agent_workflows/artifact_meta.py::open_question_counts(id6s, *, project_context=None)` returns per-artifact `v2` question statuses keyed by `(artifact_id -> dict[qid, status])` (reading via `artifact_meta` without requiring a warm `body_metrics` row). `agent_workflows/attention.py::_enrich_body_metrics` cache-miss path merges `parse_legacy_open_questions(text)` with those `v2` statuses using the exact `v2`-over-`legacy` precedence (`v2` shadows any legacy entry with the same `qid`, never double-counting), so `aw attention` returns identical `oqs`/`rqs` with a warm cache and after deleting `.aw/state/index.db`.
    - `agent_workflows/artifact_meta.py::open_question_rows(*, status=None, blocking=None, set_id=None, artifact_id=None, fmt=None, project_context=None)` syncs freshness through the standard read path and returns matching `open_questions` rows as dicts carrying all 15 columns (accepting `status="all"` or `None` as unfiltered, `fmt="all"` or `None` as unfiltered, and `blocking` as `bool` or `None`) for children `15dat-bor18` (`aw oq list`) and `38mas-yip75` (runner preflight).
  - Execution state: performed
- [x] E-05 Add behavioral tests in `tests/test_open_questions_index.py` and update `tests/test_artifact_meta_body_cache.py`, `tests/test_artifact_meta_read.py`, and `tests/test_attention.py` (`95cah-bic45` R-04).
  - Depends on: E-04
  - Expected outcome:
    - On a temporary repository containing a plan, a spec, and a backlog item with legacy questions (including `open`, `deferred`, and `resolved`), a plan with `v2` questions written via `open_questions.add_question`, and one `v2` question shadowing a legacy `qid`, tests assert: all 15 columns and `PRIMARY KEY (artifact_id, qid)`, the three indexes (`PRAGMA index_list(open_questions)`), `v2`-over-`legacy` deduplication under both `.md`-before-`.jsonl` and `.jsonl`-before-`.md` load orders, `artifact_status`/`set_id` refresh on both row formats after `aw ipd set`, `git mv` + removal cleanup without wiping moved rows, `open_question_rows` filters, and exact parity between `open_questions`, `body_metrics`, and `aw attention --format json` (both warm cache and deleted-cache cold fallback, with zero double-counting on shadowed `qid`s).
    - A warm-sync test runs cache sync twice on an unchanged tree while counting `builtins.open`, `os.scandir`, and `os.stat` calls during the second sync (without adding any test-only production toggle flag) and asserts zero `.jsonl`/`.md` file opens and zero extra directory walks beyond the existing `check_freshness` directory scan.
    - No test reads production source text or pins docstrings (`GUIDING_PRINCIPLES.md` P16).
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py::LOADER_VERSION` is `"log_v3"`. `CACHE_TABLES_4_5A` lists 30 tables; `tests/test_artifact_meta_body_cache.py` asserts `len(CACHE_TABLES_4_5A) == 30`, `tests/test_artifact_meta_cache.py` checks `sorted(CACHE_TABLES_4_5A)`, and `tests/test_artifact_meta_read.py` asserts `LOADER_VERSION == "log_v3"`.
- `agent_workflows/artifact_meta.py::_load_sources` is the single loader entry point. It reads each changed source once into `pre_reads`, calls `_delete_artifact_projection` when `owns_projection` is true, replays logs via `replay`, and calls `_project_artifact_body` with already-decoded Markdown text ("zero extra file opens").
- `agent_workflows/artifact_meta.py::_project_artifact_body` currently computes `oqs, rqs = attention.count_question_stats(text_s)` and writes `body_metrics`.
- `agent_workflows/attention.py::count_question_stats` counts `status` in `("open", "deferred", "pending", "unresolved")` as `oqs` (unresolved) and `status` in `("resolved", "closed", "done", "answered")` (or `RQ-` headings) as `rqs` (resolved).
- `agent_workflows/attention.py::_enrich_body_metrics` reads `artifact_meta.body_metrics_batch` and, on a cache miss, reads the file lazily and calls `count_question_stats`.
- `agent_workflows/plan_readiness.py::_open_question_blocks` and `has_unresolved_blocking_question` treat a missing or unparseable `Blocking:` value as blocking.
- Cite code by SYMBOL (`path::Symbol`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | `artifact_meta._load_sources` calls `_delete_artifact_projection` on `role == "log"` and can load `.md` and `.jsonl` in either order during cold rebuilds, while `_project_artifact_body` writes `body_metrics` from Markdown alone. | `_delete_artifact_projection` must preserve `format = 'legacy'` rows on log-only updates; `role == "log"` replaces only `v2` rows, drops shadowed `legacy` rows, updates `artifact_status`/`set_id`, and recounts `body_metrics`; `_project_artifact_body` also recounts `body_metrics` from `open_questions` so load order never clobbers counts. |
| F-2 | `State.open_questions` (child `95dor-gud91`) holds no prose so `rev_log_states.state_json` stays compact. | `replay` emits the 160-char `summary` in `projection_data["open_questions"]` during the single replay pass without re-opening the log or putting prose on `State`. |
| F-3 | `attention.count_question_stats` counts both `open` and `deferred` questions in `oqs` (unresolved), and `aw attention`'s cache-miss path would double-count shadowed `qid`s if it naively summed legacy + `v2` counts. | `body_metrics.oqs` counts `status IN ('open', 'deferred')` and `rqs` counts `status = 'resolved'`, and `_enrich_body_metrics` deduplicates legacy vs `v2` by `qid` on cache miss. |
| F-4 | `git mv` loads the new path before removing the old path (`90pak-fox29`). | Removed `.md` cleanup deletes legacy rows by `source_path = ?` rather than `artifact_id = ?`, avoiding deletion of newly moved rows. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    LOG["changed meta/<id>.jsonl"] --> RP["artifact_meta.replay -> projection_data[open_questions]"]
    MD["changed artifact .md"] --> PB["artifact_meta._project_artifact_body"]
    PB --> PL["open_questions.parse_legacy_open_questions"]
    RP --> V2ROWS["replace format=v2 rows + delete shadowed legacy qids"]
    RP --> ST["UPDATE artifact_status, set_id, artifact_type for all rows of artifact"]
    PL --> LROWS["replace format=legacy rows (skip qids already in v2)"]
    V2ROWS --> BM["_sync_body_metrics_oq_counts -> body_metrics.oqs (open+deferred) / rqs (resolved)"]
    LROWS --> BM
    BM --> ATT["aw attention (warm cache + qid-deduped cold fallback)"]
    V2ROWS --> API["artifact_meta.open_question_rows (aw oq list, preflight)"]
    LROWS --> API
```

1. Add the `open_questions` table, three indexes, `CACHE_TABLES_4_5A` entry, and `LOADER_VERSION = "log_v4"` (E-01).
2. Add `open_questions.parse_legacy_open_questions` with exact `count_question_stats` parity (E-02).
3. Project `v2` and `legacy` rows incrementally in `_load_sources`, `replay`, and `_project_artifact_body` with load-order and `git mv` safety (E-03).
4. Reconcile `body_metrics.oqs`/`rqs` on both paths, update `_enrich_body_metrics` with `qid`-deduped cold fallback, and add `open_question_rows` and `open_question_counts` (E-04).
5. Add and update behavioral tests across the index, cache, and attention suites (E-05).

## Deferred / out of scope (with reason)

- `aw oq list` output formatting is owned by child `15dat-bor18` (`aw oq` command group).
  - Carrier: 15dat-bor18
- Moving readiness and lint gates onto the unified open-questions read is owned by child `20zur-yer96` (unified gate adapter).
  - Carrier: 20zur-yer96

## Scope check

- Over-scope: none. No production-code test toggles are added.
- Under-scope: none. Every column, index, sync rule, load-order/removal edge case, `open_question_rows` API, and `body_metrics`/`aw attention` parity of spec `95cah-bic45` R-04 are covered.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q tests/test_open_questions_index.py tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py tests/test_attention.py`
- `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/open_questions.py agent_workflows/attention.py`
- `aw index rebuild` then `aw attention --format json` (exit 0)
- `python3 -m pytest` (core tier)

## Spec / documentation sync

N/A. This child implements spec `95cah-bic45` R-04 as written.

## Open questions

### OQ-01: Which LOADER_VERSION value does this child use?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: `"log_v4"`, the next value after `"log_v3"`. `tests/test_artifact_meta_body_cache.py` asserts the `log_v<N>` shape and `N >= 2`, so the next integer keeps that contract. If another plan bumps the version first, use the next free integer. RESOLVED 2026-12-06 by evidence: `agent_workflows/artifact_meta.py::LOADER_VERSION` and `tests/test_artifact_meta_body_cache.py`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Covers `95cah-bic45` AC-03 (table, indexes, rebuild). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_open_questions_index.py tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py` output showing passing tests that `open_questions` has the 15 spec columns and primary key, that `PRAGMA index_list(open_questions)` names the three indexes, that `len(CACHE_TABLES_4_5A) == 31`, and that a cache built under `"log_v3"` rebuilds cleanly on open.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" -q tests/test_open_questions_index.py tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py` (includes `test_open_questions_table_schema_indexes_and_registry`, `test_log_v3_cache_rebuilds_cleanly_to_log_v4`, `test_schema_tables_indexes_and_loader_version`): `58 passed in 4.06s` (`0 unlisted slow tests`).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Covers `95cah-bic45` AC-03 (legacy rows across plans, specs, and backlog items). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_open_questions_index.py` output showing `parse_legacy_open_questions` tests for a plan, a spec, and a backlog body (covering `OQ-`, `RQ-`, `open`, `deferred`, `resolved`, missing `Blocking:` read as blocking, and duplicate `qid` deduplication). Also paste the output of a one-off script, run from the repository root, that compares `(count(status in ('open','deferred')), count(status == 'resolved'))` from `parse_legacy_open_questions` against `attention.count_question_stats` on every `.md` file under `.aw/records/plans`, `.aw/records/specs`, and `.aw/records/backlog` and prints the number of files checked and mismatches (mismatches must be 0).
  - Observed evidence: Ran `python3 -m pytest -o addopts="" -q tests/test_open_questions_index.py` (includes `test_parse_legacy_open_questions_plan_spec_backlog_and_dedup`): `8 passed in 0.87s` (`0 unlisted slow tests`). Ran the repository-wide parity script across `.aw/records/plans`, `.aw/records/specs`, and `.aw/records/backlog`: `files_checked=3565 mismatches=0`.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Covers `95cah-bic45` AC-03 (v2 and legacy rows, status refresh, load-order independence, removal, warm sync). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_open_questions_index.py` output showing passing tests that: a mixed repository yields the exact expected rows and repo-relative POSIX `source_path` for both formats; a `v2` question shadowing a legacy `qid` leaves one `v2` row regardless of whether `.md` or `.jsonl` loads first; after a plan transition both its `v2` and `legacy` rows carry the new `artifact_status` without re-reading `.md`; removing a `.md` deletes only its legacy rows without breaking `git mv`; and the warm-sync probe records zero `.jsonl`/`.md` opens and zero extra directory walks on the second sync.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" -q tests/test_open_questions_index.py` (includes `test_mixed_repo_index_v2_and_legacy_rows_and_load_order_independence`, `test_status_and_set_refresh_without_rereading_markdown`, `test_git_mv_and_removal_cleanup_preserve_moved_rows`, `test_warm_sync_opens_zero_source_files_and_adds_no_extra_walks`): `8 passed in 0.87s` (`0 unlisted slow tests`).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Covers `95cah-bic45` AC-03 (parity with `body_metrics` and `aw attention`). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_open_questions_index.py tests/test_attention.py` output showing that: `body_metrics.oqs` (`open` + `deferred`) and `rqs` (`resolved`) match `open_questions` counts after both log-only and `.md` updates; `aw attention --format json` reports identical counts with a warm cache and after deleting `.aw/state/index.db` (including on an artifact where a `v2` `qid` shadows a legacy Markdown `qid`, proving zero double-counting); and `open_question_rows` filters correctly by `status`, `blocking`, `set_id`, `artifact_id`, and `fmt`.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" -q tests/test_open_questions_index.py tests/test_attention.py` (includes `test_body_metrics_attention_parity_and_open_question_rows_filters` and `TestEnrichBodyMetricsV2OpenQuestionsFallback::test_cache_miss_deduplicates_shadowed_v2_qid_matching_warm_cache`): `102 passed in 8.00s` (`0 unlisted slow tests`).
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Covers `95cah-bic45` AC-03 (whole child). Paste the actual output of the Required tests pytest command with its `N passed` line, naming the passing tests for each unit: the table schema (E-01), `parse_legacy_open_questions` (E-02), `_load_sources` projection of both formats (E-03), `body_metrics` and `aw attention` parity plus `open_question_rows` (E-04). Paste `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/open_questions.py agent_workflows/attention.py` exiting 0, `aw index rebuild` followed by `aw attention --format json` exiting 0 on this repository, and the core-tier `python3 -m pytest` summary line.
  - Observed evidence: Required pytest command (`python3 -m pytest -o addopts="" -q tests/test_open_questions_index.py tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py tests/test_attention.py`): `152 passed in 10.02s` (E-01: `test_open_questions_table_schema_indexes_and_registry`, `test_log_v3_cache_rebuilds_cleanly_to_log_v4`, `test_schema_tables_indexes_and_loader_version`; E-02: `test_parse_legacy_open_questions_plan_spec_backlog_and_dedup`; E-03: `test_mixed_repo_index_v2_and_legacy_rows_and_load_order_independence`, `test_status_and_set_refresh_without_rereading_markdown`, `test_git_mv_and_removal_cleanup_preserve_moved_rows`, `test_warm_sync_opens_zero_source_files_and_adds_no_extra_walks`; E-04: `test_body_metrics_attention_parity_and_open_question_rows_filters`, `TestEnrichBodyMetricsV2OpenQuestionsFallback::test_cache_miss_deduplicates_shadowed_v2_qid_matching_warm_cache`). Type check (`python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/open_questions.py agent_workflows/attention.py`): `Success: no issues found in 3 source files` (exit 0). Live rebuild (`aw index rebuild`): `✓ CONFORMS rebuilt .aw/state/index.db: 3759 artifacts, 32 walkthroughs, 1695 review files, 22824 events; valid: 3791, invalid: 0` (exit 0), followed by `aw attention --format json`: `valid=True items=3758` (exit 0). Full core-tier suite (`aw suite`): `3997 passed, 1 skipped, 11 warnings in 64.72s (0:01:04)` (exit 0).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval and after child `95dor-gud91` (metadata-log `oq_*` events and `open_questions.py` library) reaches `executed` (`item_dependencies: executed:95dor-gud91`). Scope fence (declared in `.aw/records/meta/93gim-xeb44.jsonl`): `agent_workflows/artifact_meta.py`, `agent_workflows/open_questions.py`, `agent_workflows/attention.py`, `tests/test_open_questions_index.py`, `tests/test_artifact_meta_body_cache.py`, `tests/test_artifact_meta_read.py`, `tests/test_attention.py`; justify any edit outside these paths with `--scope-reason` (and any declared-but-unmodified path with `--scope-ack`) at finalize. Hard-MUST honesty rule: paste the actual command output for every test and type-check claimed in the `V-*` items; never claim success you did not run. Commit only scoped changes with `aw commit 93gim-xeb44 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 93gim-xeb44 --actor <agent/model> --message <summary> --apply` after every validation item passes.
