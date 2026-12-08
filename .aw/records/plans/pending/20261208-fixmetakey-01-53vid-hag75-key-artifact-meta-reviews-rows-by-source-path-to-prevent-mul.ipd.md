---
id: 53vid-hag75
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/53vid-hag75.jsonl; use `aw show 53vid-hag75`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Key artifact_meta reviews rows by source_path to prevent multi-file round overwrites

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Prevent multiple legacy review files for the same subject from overwriting or deleting each other's rows in the SQLite metadata cache (`reviews` table in `.aw/state/index.db`), implementing graduated backlog item `34nav-hab38`. After this Implementation Plan Document (IPD) executes, the `reviews` table keys rows by `(subject_id6, source_path, seq)` with `source_path TEXT NOT NULL DEFAULT ''`, incremental updates and deletions scope legacy rows strictly by `source_path`, `agent_workflows/meta_cli.py::check_meta` checks legacy review rounds per `source_path`, and `agent_workflows/artifact_meta.py::LOADER_VERSION` advances to `"log_v5"` so existing caches rebuild automatically.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Cache schema, index, and loader version bump

- [x] E-01 Update the `reviews` table schema, add the `source_path` index, and advance `LOADER_VERSION` in `agent_workflows/artifact_meta.py`.
  - Depends on: none
  - Expected outcome:
    - Advance `agent_workflows/artifact_meta.py::LOADER_VERSION` from `"log_v4"` to `"log_v5"` with a brief comment explaining that `"log_v5"` adds `reviews.source_path` and keys `reviews` by `(subject_id6, source_path, seq)`, causing `compute_schema_hash` to rebuild pre-existing `.aw/state/index.db` caches automatically.
    - In `agent_workflows/artifact_meta.py::generate_schema`, add `source_path TEXT NOT NULL DEFAULT ''` to the `reviews` table definition and change its primary key from `PRIMARY KEY (subject_id6, seq)` to `PRIMARY KEY (subject_id6, source_path, seq)`.
    - Keep `CREATE INDEX IF NOT EXISTS idx_reviews_subject_kind_seq ON reviews(subject_id6, review_kind, seq);` intact and add `CREATE INDEX IF NOT EXISTS idx_reviews_source_path ON reviews(source_path);`.
    - Keep `CACHE_TABLES_4_5A` unchanged (31 sorted table names).
  - Execution state: performed

### Task group 2: Populate and scope `reviews.source_path` across loader and history queries

- [x] E-02 Populate `source_path` in `replay` and `load_legacy_review`, scope review row deletes and inserts by `source_path` in `_load_sources`, and make `history` order deterministic in `agent_workflows/artifact_meta.py`.
  - Depends on: E-01
  - Expected outcome:
    - In `agent_workflows/artifact_meta.py::replay`, include `"source_path": ""` in every `op == "review"` dict appended to `reviews_rows`.
    - In `agent_workflows/artifact_meta.py::load_legacy_review`, include `"source_path": rel_path` in every dict appended to `reviews_list`, leaving `review_ref` computation unchanged (`NULL` for legacy files named by the subject's own `id6` with no explicit `- Ref:` bullet, per specification `45xew-rij49` Section 4.1a K4).
    - In `agent_workflows/artifact_meta.py::_load_sources`:
      - For `role == "log"`, write `source_path` (`rrow.get("source_path", "")`, which is `""`) in the `INSERT OR REPLACE INTO reviews` statement.
      - For `role == "review"`, delete prior legacy rows owned by the file using `DELETE FROM reviews WHERE source_path = ?` for non-empty `path_str` (and for non-empty `rf_row["path"]` as well if it differs from `path_str`) instead of `DELETE FROM reviews WHERE subject_id6 = ? AND review_ref IS ?`. Execute this `source_path` cleanup unconditionally for every loaded review file before the `if not is_mirror_review and not has_subject_log:` insert block, so reducing rounds, changing `Subject-Id`, or converting a legacy file in place to a YAML mirror clears stale rows for that file without affecting sibling review files or log-sourced rows (`source_path == ""`). Include `rrow["source_path"]` in the legacy `INSERT OR REPLACE INTO reviews` statement.
      - For `role == "removed"` when `prior_role == "review"`, remove the now-redundant `review_files` lookup and `has_subject_log` guard, and replace `DELETE FROM reviews WHERE subject_id6 = ? AND review_ref IS ?` with `if path_str: conn.execute("DELETE FROM reviews WHERE source_path = ?", (path_str,))` alongside `DELETE FROM review_files WHERE path = ?`, so deleting one legacy review file deletes only its own rows and never deletes a sibling review file's rows or any log-sourced row (`source_path == ""`).
    - In `agent_workflows/artifact_meta.py::history`, update the legacy fallback query `FROM reviews r WHERE r.subject_id6 = ?` to `ORDER BY r.source_path, r.seq` so rounds from multiple legacy review files for one subject return grouped deterministically per file.
    - In `agent_workflows/artifact_meta.py::review_rows`, update the docstring to remove the outdated parenthetical claiming two subject-named files collide in `reviews` (and the stale open-backlog note from `24nef-poc55`), while retaining the explanation that `review_rows` reads `review_files` for one row per file with `parse_ok`, `round_count`, and per-file `review_kind_of_file`.
  - Execution state: performed

### Task group 3: Per-file legacy round verification in `aw check meta`

- [x] E-03 Key `legacy_review_rounds` by `source_path` in `agent_workflows/meta_cli.py::check_meta`.
  - Depends on: E-02
  - Expected outcome:
    - In `agent_workflows/meta_cli.py::check_meta`, change `legacy_review_rounds` from `Dict[Tuple[str, Optional[str]], List[int]]` to `Dict[str, List[int]]` populated from `SELECT source_path, round FROM reviews WHERE source_path != '' ORDER BY source_path, seq`.
    - In the non-log subject branch (`not subject_has_log`), look up `expected_rounds = legacy_review_rounds.get(rf_path, [])` instead of `legacy_review_rounds.get(binding, [])`, so two legacy review files sharing `(subject_id6, None)` compare their headings against their own cached rows instead of concatenated sibling rounds.
    - Leave `logged_review_rounds` (for subjects with a metadata log) keyed by `(subject_id6, review_ref)` unchanged, preserving specification `45xew-rij49` Section 4.1a K4 and Section 4.6 checks.
  - Execution state: performed

### Task group 4: Behavioral regression tests and cache-version updates

- [x] E-04 Add behavioral regression tests and update `LOADER_VERSION` assertions across `tests/test_artifact_meta_legacy.py`, `tests/test_artifact_meta_read.py`, `tests/test_open_questions_index.py`, and `tests/test_check_meta.py`.
  - Depends on: E-03
  - Expected outcome:
    - In `tests/test_artifact_meta_legacy.py`, add end-to-end SQLite cache tests verifying that:
      1. Two legacy 5-bullet review files for the same subject without a metadata log, both named with the subject's `id6` (`review_ref IS NULL`) and having overlapping round numbers, retain all rows in `reviews` with distinct `source_path` values, and `artifact_meta.history` returns all rounds in deterministic `(source_path, seq)` order.
      2. Editing one of those two `review_ref IS NULL` files to remove a round updates only that file's rows in `reviews` and preserves the sibling file's rows.
      3. Deleting one of those two `review_ref IS NULL` files removes only that file's rows from `reviews` and preserves the surviving file's rows.
      4. Two legacy review files for the same subject without a metadata log that carry distinct non-null `review_ref` values (both numbered from `seq = 1`) survive in `reviews` without primary-key collision.
      5. Mixed `gate` and `refinement` legacy review files both named with the subject's `id6` (`review_ref IS NULL`) for a subject that has an orphan `.md` file and no metadata log do not overwrite each other in `reviews`, and `artifact_meta.query(latest_gate_review_of=subject_id6, include_invalid=True, project_context=ctx)` still finds the subject after loading the refinement file second (`include_invalid=True` is required because `query` defaults to `valid = 1`, whereas a subject without a metadata log is indexed as `valid = 0` so `_load_sources` populates legacy `reviews` rows).
      6. Editing a legacy review file's `Subject-Id` clears stale rows under the previous subject via `source_path` and stores rows under the new subject.
      7. Converting a legacy review file in place to a YAML mirror clears its legacy rows in `reviews` without affecting sibling legacy files or log-sourced rows.
      8. Log-sourced `reviews` rows store `source_path == ""` and survive `.review.md` add, edit, and remove operations.
    - In `tests/test_artifact_meta_read.py`, update `test_loader_version_bump_rebuilds_preexisting_rev_mirrors_cache` so its version check accepts `log_v5` (`int(meta.LOADER_VERSION.removeprefix("log_v")) >= 3`), keep the `idx_reviews_subject_kind_seq` covering-index `EXPLAIN QUERY PLAN` test (and its 3-column `INSERT INTO reviews` using `DEFAULT ''`) passing unchanged, and add a `test_log_v4_cache_rebuilds_cleanly_to_log_v5` test asserting `meta.LOADER_VERSION == "log_v5"`, `PRAGMA table_info(reviews)` primary key columns `["subject_id6", "source_path", "seq"]` with `source_path` `notnull == 1` and default `''`, `idx_reviews_source_path`, and automatic rebuild from a `log_v4`-stamped cache holding the legacy 2-column primary key `reviews` table.
    - In `tests/test_open_questions_index.py`, update `test_open_questions_table_schema_indexes_and_registry` to assert `int(meta.LOADER_VERSION.removeprefix("log_v")) >= 4` so the `log_v4` open-questions schema test does not pin an outdated upper bound.
    - In `tests/test_check_meta.py`, add a behavioral test proving `aw check meta` reports zero `meta.review-rounds-drift` findings when a subject without a metadata log has two legacy review files both named by the subject's `id6` (`review_ref IS NULL`), and still reports `meta.review-rounds-drift` if one of those files contains duplicate round headings.
    - No test reads production source text (`GUIDING_PRINCIPLES.md` P16).
  - Execution state: performed

### Task group 5: Changelog entry and full validation

- [x] E-05 Add a changelog entry in `CHANGELOG.md` and run static type checks, targeted tests, the bare routine test suite, and `aw check meta`.
  - Depends on: E-04
  - Expected outcome:
    - Add a `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` (containing no em or en dashes) stating that `artifact_meta` now keys `reviews` cache rows by `(subject_id6, source_path, seq)` so multiple legacy review files for one subject do not overwrite or delete each other's rounds, and that `.aw/state/index.db` rebuilds automatically because `LOADER_VERSION` advanced from `"log_v4"` to `"log_v5"`.
    - `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/meta_cli.py` exits 0 with zero errors.
    - Targeted pytest modules, bare `python3 -m pytest`, and `aw check meta` pass with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py::generate_schema` defines `reviews` with `PRIMARY KEY (subject_id6, seq)` and `idx_reviews_subject_kind_seq ON reviews(subject_id6, review_kind, seq)`.
- `agent_workflows/artifact_meta.py::load_legacy_review` sets `review_ref = None` when a legacy 5-bullet review file is named by the subject's own `id6` and carries no `- Ref:` bullet (per specification `45xew-rij49` Section 4.1a K4), and numbers each file's rounds starting at `seq = 1`.
- `agent_workflows/artifact_meta.py::_load_sources` runs `DELETE FROM reviews WHERE subject_id6 = ? AND review_ref IS ?` before inserting legacy review rows (`role == "review"`) and when removing a legacy review file (`role == "removed"`), then executes `INSERT OR REPLACE INTO reviews` on `(subject_id6, seq)`. Both operations collide across multiple legacy review files for the same subject.
- `agent_workflows/artifact_meta.py::review_rows` already avoids joining `reviews` and notes the open backlog filed by executed plan `24nef-poc55` (`34nav-hab38`).
- `agent_workflows/artifact_meta.py::compute_schema_hash` hashes `LAYOUT_VERSION`, `LOADER_VERSION` (currently `"log_v4"`), and `REGISTRY`; bumping `LOADER_VERSION` to `"log_v5"` forces `open_cache` to rebuild existing `.aw/state/index.db` files cleanly.
- `agent_workflows/meta_cli.py::check_meta` groups cached `reviews` rows into `legacy_review_rounds` keyed by `(subject_id6, review_ref)`, which merges rounds from two `review_ref IS NULL` legacy files for the same subject without a metadata log and triggers false `meta.review-rounds-drift` errors.
- `tests/test_artifact_meta_read.py::test_loader_version_bump_rebuilds_preexisting_rev_mirrors_cache` and `tests/test_open_questions_index.py::test_open_questions_table_schema_indexes_and_registry` currently assert exact `meta.LOADER_VERSION == "log_v4"`, and `tests/test_artifact_meta_read.py` inserts directly into `reviews (subject_id6, seq, review_kind)` to test the `idx_reviews_subject_kind_seq` covering-index query plan.
- Cite code by symbol (`path/to/file.py::Symbol`) rather than line offsets (`IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | `reviews` uses `PRIMARY KEY (subject_id6, seq)` while `load_legacy_review` numbers each file's rounds from `seq = 1`, so a second legacy review file for the same subject overwrites the first file's rounds via `INSERT OR REPLACE` (both when `review_ref` is `NULL` and when two legacy files have distinct `review_ref` values). | Add `source_path TEXT NOT NULL DEFAULT ''` to `reviews` and change the primary key to `(subject_id6, source_path, seq)`. Log-sourced rows store `source_path = ""` and legacy rows store `rf_row["path"]`. |
| F-2 | `_load_sources` deletes legacy rows using `WHERE subject_id6 = ? AND review_ref IS ?` on both review reload (`role == "review"`) and deletion (`role == "removed"`), so updating or removing one `review_ref IS NULL` file wipes sibling `review_ref IS NULL` files for the same subject, and changing `Subject-Id` leaves stale rows on the old subject. | Replace both deletes with `DELETE FROM reviews WHERE source_path = ?` and add `idx_reviews_source_path ON reviews(source_path)`. Non-empty review file paths never match log-sourced rows (`source_path = ""`) or sibling files. |
| F-3 | `agent_workflows/meta_cli.py::check_meta` aggregates `legacy_review_rounds` by `(subject_id6, review_ref)`, concatenating rounds from sibling `review_ref IS NULL` legacy files and causing false `meta.review-rounds-drift` errors once both files survive in `reviews`. | Key `legacy_review_rounds` by `source_path` (`WHERE source_path != ''`) and look up by `rf_path` for subjects without a metadata log while leaving `logged_review_rounds` keyed by `(subject_id6, review_ref)`. |
| F-4 | `agent_workflows/artifact_meta.py::history` orders legacy `reviews` fallback rows by `ORDER BY r.seq`, which interleaves `seq = 1` rows nondeterministically across multiple legacy files for one subject. | Change the legacy fallback query to `ORDER BY r.source_path, r.seq`. |
| F-5 | Existing `.aw/state/index.db` files on disk hold the old 2-column primary key `reviews` table, and two existing tests pin `LOADER_VERSION == "log_v4"`. | Advance `LOADER_VERSION` to `"log_v5"`, update the two existing version assertions to lower-bound checks, and add a dedicated `log_v4 -> log_v5` automatic rebuild test. |

## Proposed changes (ordered, validatable)

### Cache entity relationships

```mermaid
erDiagram
    ARTIFACTS {
        text id6 PK
        text path
        text status
    }
    REVIEW_FILES {
        text path PK
        text subject_id6
        text review_ref
        int round_count
        int parse_ok
    }
    REVIEWS {
        text subject_id6 PK
        text source_path PK "Empty string for log-sourced rows; review_files.path for legacy rows"
        int seq PK
        text review_ref "NULL for sole or subject-named default files per 45xew-rij49 4.1a K4"
        int round
        text review_kind
    }
    ARTIFACTS |o--o{ REVIEW_FILES : "is reviewed in"
    ARTIFACTS |o--o{ REVIEWS : "has review rows"
    REVIEW_FILES |o--o{ REVIEWS : "owns legacy rows by source_path"
```

### Loader and check_meta dispatch flow

```mermaid
flowchart TD
    SRC["Changed source in _load_sources"] --> ROLE{"Source role?"}
    ROLE -->|log| DEL_LOG["DELETE FROM reviews WHERE subject_id6 = id6"]
    DEL_LOG --> INS_LOG["INSERT reviews with source_path = '' and event seq"]
    ROLE -->|review| DEL_FILE["DELETE FROM reviews WHERE source_path = path_str"]
    DEL_FILE --> LEG{"Legacy 5-bullet AND no subject log?"}
    LEG -->|Yes| INS_LEG["INSERT reviews with source_path = rel_path and file seq"]
    LEG -->|No| RF_ONLY["Update review_files only; skip legacy reviews insert"]
    ROLE -->|removed review| DEL_RM["DELETE FROM reviews WHERE source_path = path_str"]
    INS_LOG --> CHK["meta_cli.check_meta"]
    INS_LEG --> CHK
    CHK --> HASLOG{"Subject has metadata log?"}
    HASLOG -->|Yes| CMP_LOG["Compare file rounds against logged_review_rounds by subject_id6 and review_ref"]
    HASLOG -->|No| CMP_LEG["Compare file rounds against legacy_review_rounds by rf_path"]
```

1. Update `agent_workflows/artifact_meta.py` cache schema (`reviews` table `source_path TEXT NOT NULL DEFAULT ''`, `PRIMARY KEY (subject_id6, source_path, seq)`, `idx_reviews_source_path`) and advance `LOADER_VERSION` from `"log_v4"` to `"log_v5"` (E-01).
2. Populate `source_path` in `replay` (`""`) and `load_legacy_review` (`rel_path`), scope `_load_sources` deletes and inserts by `source_path`, order legacy `history` rows by `(source_path, seq)`, and update the `review_rows` docstring (E-02).
3. Key `legacy_review_rounds` by `source_path` in `agent_workflows/meta_cli.py::check_meta` while preserving `(subject_id6, review_ref)` checks for log-backed subjects (E-03).
4. Add behavioral regression tests across `tests/test_artifact_meta_legacy.py`, `tests/test_artifact_meta_read.py`, `tests/test_open_questions_index.py`, and `tests/test_check_meta.py` (E-04).
5. Add the `CHANGELOG.md` entry and run `mypy`, targeted pytest suites, bare `python3 -m pytest`, and `aw check meta` (E-05).

## Deferred / out of scope (with reason)

- Changing `review_ref` assignment rules under specification `45xew-rij49` Section 4.1a K4 (for example synthesizing non-null `review_ref` values for subject-named files): deliberately out of scope because `NULL` is the spec-defined permanent default binding for sole subject-named review files, and post-cutover subjects already enforce distinct `ref:` values via `aw check meta`.
  - Carrier-Declined: specification 45xew-rij49 Section 4.1a K4 defines NULL review_ref as the permanent default binding; keying cache rows by source_path fixes the multi-file overwrite bug without altering K4 semantics.
- Amending implemented specification `45xew-rij49` prose diagrams for rebuildable cache-only columns: out of scope because `45xew-rij49` is `implemented` and Section 4.2 treats the SQLite cache as rebuildable (consistent with `log_v2`, `log_v3`, and `log_v4` cache additions).
  - Carrier-Declined: rebuildable cache-only column addition preserves all 45xew-rij49 normative log formats and minimum indexes without changing the implemented specification.

## Scope check

- Over-scope: none. No log format, front-matter mirror format, `review_ref` semantics, or unrelated cache tables are modified.
- Under-scope: none. Every write, delete, read, drift-check, cache-rebuild, and test path affected by `reviews` keying and `LOADER_VERSION` bump is included in declared `scope_paths`.

## Required tests / validation

- `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/meta_cli.py`
- `python3 -m pytest -o addopts="" tests/test_artifact_meta_legacy.py tests/test_artifact_meta_read.py tests/test_open_questions_index.py tests/test_check_meta.py tests/test_cutover_log_reviews_prompts_and_checks.py tests/test_show_history.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_body_cache.py`
- `python3 -m pytest` (bare routine suite)
- `aw check meta`

## Spec / documentation sync

Update `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` (E-05) and update the stale collision note in `agent_workflows/artifact_meta.py::review_rows` (E-02). No specification update is required because specification `45xew-rij49` Section 4.1a K4 and Section 4.5a log semantics and minimum indexes remain unchanged, and `source_path` is a rebuildable SQLite cache column (as in `log_v2` through `log_v4`).

## Open questions

### OQ-01: Should `reviews` be keyed by `(subject_id6, source_path, seq)` with `source_path = ''` for log-sourced rows instead of synthesizing non-null `review_ref` values?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Key `reviews` by `(subject_id6, source_path, seq)` with `source_path TEXT NOT NULL DEFAULT ''`, storing an empty string for log-sourced rows and `review_files.path` for legacy review-file rows. This key prevents primary-key collisions both for two `review_ref IS NULL` legacy files and for two legacy files with distinct `review_ref` values that each start at `seq = 1`. It scopes incremental updates and deletions strictly to one file without affecting sibling files or log-sourced rows. It also preserves specification `45xew-rij49` Section 4.1a K4 `review_ref = NULL` semantics and keeps existing 3-column test `INSERT INTO reviews (subject_id6, seq, review_kind)` statements valid via `DEFAULT ''`. Synthesizing non-null `review_ref` values would violate Section 4.1a K4 stability across incremental single-file loads and removals. RESOLVED 2026-12-08 by repository evidence: specification `45xew-rij49` Section 4.1a K4, `agent_workflows/artifact_meta.py::load_legacy_review`, `agent_workflows/artifact_meta.py::_load_sources`, and `tests/test_artifact_meta_read.py`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest -o addopts="" tests/test_artifact_meta_cache.py tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_read.py tests/test_open_questions_index.py` output showing passing checks that `LOADER_VERSION == "log_v5"`, `PRAGMA table_info(reviews)` reports primary key columns `["subject_id6", "source_path", "seq"]` with `source_path` default `''`, `idx_reviews_subject_kind_seq` covering-index plan and `idx_reviews_source_path` exist, `CACHE_TABLES_4_5A` has 31 tables, and a `log_v4`-stamped cache with the old 2-column primary key `reviews` table rebuilds automatically to `log_v5`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_artifact_meta_cache.py tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_read.py tests/test_open_questions_index.py
    Using --randomly-seed=4051246723
    collected 59 items
    tests/test_artifact_meta_cache.py ................                       [ 27%]
    tests/test_artifact_meta_body_cache.py ...........                       [ 45%]
    tests/test_open_questions_index.py ........                              [ 59%]
    tests/test_artifact_meta_read.py ........................                [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 59 passed in 2.49s ==============================
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest -o addopts="" tests/test_artifact_meta_legacy.py tests/test_cutover_log_reviews_prompts_and_checks.py tests/test_show_history.py` output showing passing tests for all eight E-04 legacy and log-sourced `reviews` scenarios (two `review_ref IS NULL` files coexisting, edit of one preserving the sibling, delete of one preserving the sibling, two distinct `review_ref` files starting at `seq = 1` coexisting, mixed `gate` plus `refinement` preserving `query(latest_gate_review_of=..., include_invalid=True)` on an orphan subject without a metadata log, `Subject-Id` reassignment cleanup, in-place conversion to YAML mirror cleanup, and log-sourced `source_path == ""` preservation), plus the `git diff` hunk showing the updated `review_rows` docstring.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_artifact_meta_legacy.py tests/test_cutover_log_reviews_prompts_and_checks.py tests/test_show_history.py
    Using --randomly-seed=1401999504
    collected 59 items
    tests/test_artifact_meta_legacy.py ..................................... [ 62%]
    tests/test_cutover_log_reviews_prompts_and_checks.py .....               [ 71%]
    tests/test_show_history.py .................                             [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 59 passed in 2.15s ==============================
    ```
    Updated `review_rows` docstring diff hunk (`agent_workflows/artifact_meta.py`):
    ```diff
    -    The read behind the `->reviewed` attestation (plan 24nef-poc55 E-12, spec 4.4 SR-601). It reads the
    -    `review_files` table, which has one row per file, rather than joining `reviews`: two files that
    -    are both named by the subject's own id6 share a NULL `review_ref` and so collide in `reviews`
    -    (backlog filed by 24nef-poc55), which would let one file's kind stand in for the other's. The kind is
    -    the loader's own per-file rule (:func:`review_kind_of_file`). The freshness check runs first, so a
    -    review file that is still uncommitted in a lane worktree is seen exactly as it is on disk."""
    +    The read behind the `->reviewed` attestation (plan 24nef-poc55 E-12, spec 4.4 SR-601). It reads
    +    the `review_files` table directly to return one row per file with `parse_ok`, `round_count`,
    +    and the loader's per-file `review_kind` (:func:`review_kind_of_file`). The freshness check runs
    +    first, so a review file that is still uncommitted in a lane worktree is seen exactly as it is
    +    on disk."""
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste `python3 -m pytest -o addopts="" tests/test_check_meta.py` output showing passing tests that `aw check meta` reports zero `meta.review-rounds-drift` errors for a subject without a metadata log that has two legacy `review_ref IS NULL` review files, reports `meta.review-rounds-drift` on duplicate round headings in one of those files, and keeps all existing log-backed `meta.review-rounds-drift` checks passing.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_check_meta.py
    Using --randomly-seed=332335384
    collected 23 items
    tests/test_check_meta.py .......................                         [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 23 passed in 1.25s ==============================
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste the summary output of `python3 -m pytest -o addopts="" tests/test_artifact_meta_legacy.py tests/test_artifact_meta_read.py tests/test_open_questions_index.py tests/test_check_meta.py` confirming every new and updated test passes with zero source-text inspection.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_artifact_meta_legacy.py tests/test_artifact_meta_read.py tests/test_open_questions_index.py tests/test_check_meta.py
    Using --randomly-seed=294673530
    collected 92 items
    tests/test_check_meta.py .......................                         [ 25%]
    tests/test_open_questions_index.py ........                              [ 33%]
    tests/test_artifact_meta_legacy.py ..................................... [ 73%]
    tests/test_artifact_meta_read.py ........................                [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 92 passed in 3.13s ==============================
    ```
    All new and updated tests execute `artifact_meta`, SQLite `PRAGMA`/queries, and `aw check meta` directly with zero production source-text inspection.
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Paste the added `CHANGELOG.md` bullet confirming no em or en dashes, the `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/meta_cli.py` output (0 issues), the bare `python3 -m pytest` summary line with 0 failures, and `aw check meta` output showing 0 findings.
  - Observed evidence:
    Added `CHANGELOG.md` bullet (no em or en dashes):
    ```markdown
    - Fixed: `artifact_meta` now keys `reviews` cache rows by `(subject_id6, source_path, seq)` (and scopes legacy review updates, deletions, and `aw check meta` round checks by `source_path`) so multiple legacy review files for one subject do not overwrite or delete each other's rounds, and `.aw/state/index.db` rebuilds automatically because `LOADER_VERSION` advanced from `"log_v4"` to `"log_v5"`.
    ```
    Static type check, full routine suite (`aw suite`), and metadata check outputs:
    ```text
    $ python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/meta_cli.py
    Success: no issues found in 2 source files

    $ aw suite
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3952 passed, 1 skipped, 11 warnings in 84.02s (0:01:24)

    $ aw check meta
    0 metadata drift findings across 3844 record(s)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 53vid-hag75`). All open questions are resolved. Scope fence: the paths in `scope_paths` (inspected with `aw show 53vid-hag75`) are a declaration; do not expand scope casually, and if the work genuinely requires a file outside the fence, make the edit and justify it in two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any declared path left unmodified (`--scope-ack`). Commit only this plan's changed files through `aw commit 53vid-hag75 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request. Report test and validation results only by pasting actual command output; never claim checks passed without running them. Lifecycle transition: this plan must be finalized through `aw ipd finalize 53vid-hag75` (never a hand `git mv` to `executed/`) only after `aw ipd lint --phase pre-transition` conforms and every `V-*` item reads `pass` with pasted evidence; under runner-managed execution (`aw oc run` / `aw agy run`), the runner owns `aw ipd finalize` after the executor commits its changes and evidence, whereas in standalone direct execution outside a runner the executor runs `aw ipd finalize 53vid-hag75 --actor <agent/model> --message "<summary>" --apply`.
