---
subject: 53vid-hag75
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/53vid-hag75.jsonl; use `aw show 53vid-hag75`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 53vid-hag75

## Subject-Path

.aw/records/plans/pending/20261208-fixmetakey-01-53vid-hag75-key-artifact-meta-reviews-rows-by-source-path-to-prevent-mul.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-08 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited code, tests, records, and specifications (`agent_workflows/artifact_meta.py`, `agent_workflows/meta_cli.py`, `tests/test_artifact_meta_legacy.py`, `tests/test_artifact_meta_read.py`, `tests/test_open_questions_index.py`, `tests/test_check_meta.py`, `tests/test_artifact_meta_cache.py`, `tests/test_cutover_log_reviews_prompts_and_checks.py`, `tests/test_show_history.py`, `CHANGELOG.md`, `GUIDING_PRINCIPLES.md`, backlog `34nav-hab38`, and spec `45xew-rij49` Sections 4.1a K4, 4.2, 4.5a, and 4.6) were verified directly from repository files. Four findings (`PR-001`..`PR-004`) were identified, all with `Low` overall Remediation Risk, and fixed in place across the plan. Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `E-04` item 5, `V-02` | Required `artifact_meta.query(latest_gate_review_of=subject_id6)` to find a subject without a metadata log after loading gate and refinement legacy review files | Specifies an orphan subject `.md` file (no metadata log) and `artifact_meta.query(latest_gate_review_of=subject_id6, include_invalid=True, project_context=ctx)` so `has_subject_log` stays `False` while `query()` includes the `valid = 0` subject row | Check R4 Correctness & R2 Executability (`PR-001`) |
| `## Approval and execution gate` | Unconditionally instructed the executor to run `aw ipd finalize 53vid-hag75 ... --apply`, and used legacy `Status: approved` / `Scope-Paths` labels | States conditional runner/executor finalize ownership (runner owns `aw ipd finalize` under `aw oc run`/`aw agy run`; direct executor runs it only standalone, never hand `git mv`) and normalizes `status: approved` and `scope_paths` | Check R2 Executability & S7 Execution Contract (`PR-002`) |
| `E-02` (`_load_sources` review and removed branches) | Left dead `review_files`/`has_subject_log` guard in `prior_role == "review"` removal and did not guard against empty `source_path` in review-file deletes | Removes the redundant `review_files`/`has_subject_log` guard on removal and requires non-empty `path_str` / `rf_row["path"]` guards on `DELETE FROM reviews WHERE source_path = ?` | Check R4 Correctness & R3 Safety (`PR-003`) |
| `## Goal`, `E-04`, `E-05`, `## Findings` F-3/F-4, `## Proposed changes` diagrams, `## Scope check`, `## Spec / documentation sync` | Called `34nav-hab38` "open" (it is `graduated`), omitted `notnull == 1` and default `''` check in `E-04` (required by `V-01`), omitted `agent_workflows/` prefix in F-3/F-4, truncated `CHANGELOG.md` heading, used mandatory `ARTIFACTS \|\|--o{ REVIEWS` cardinality and narrow `RF_ONLY` label in diagrams, and wrote `Scope-Paths` in `## Scope check` | Aligns all descriptions, citations, `E-04`/`V-01` assertions, Mermaid diagrams (requirement 12(d)), and metadata-v2 `scope_paths` terminology | Check P, Check R1 References & Check R2 Consistency (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/53vid-hag75.jsonl` (`plan_role: child`, `order: 1`, `set: fixmetakey`, `from_backlog: 34nav-hab38`, `blocks_release: next`, `item_dependencies: none`, `work_kind: bug`, 7 `scope_paths`), plan file (5 `E-*` items across 5 task groups, 5 `V-*` items, 1 resolved non-blocking `OQ-01`).

1. No - changes the internal rebuildable SQLite metadata cache schema (`reviews` table primary key and `source_path` column) and `LOADER_VERSION` (`"log_v4"` -> `"log_v5"`), without changing specifications, CLI flags, output formats, or persisted metadata log/mirror formats.
2. No - does not touch leak sanitization, commit helpers, commit locks, lane containment, egress policy, or sandbox profiles; touches `agent_workflows/artifact_meta.py` and `agent_workflows/meta_cli.py`.
3. No - bounded 5-item bugfix across 2 focused production modules, 4 test modules, and `CHANGELOG.md` (7 declared `scope_paths`).
4. Yes - `scope_paths` in `.aw/records/meta/53vid-hag75.jsonl` declares all 7 modified files (`agent_workflows/artifact_meta.py`, `agent_workflows/meta_cli.py`, `tests/test_artifact_meta_legacy.py`, `tests/test_artifact_meta_read.py`, `tests/test_open_questions_index.py`, `tests/test_check_meta.py`, `CHANGELOG.md`).
5. Yes - a mistake in `reviews` keying, `DELETE FROM reviews WHERE source_path = ?` scoping, `LOADER_VERSION` cache rebuild, or `meta_cli.py::check_meta` could wipe log-sourced review rows in the metadata cache, break `query(latest_gate_review_of=...)`, or cause false `meta.review-rounds-drift` errors.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/artifact_meta.py` (`LOADER_VERSION` L2969, `CACHE_TABLES_4_5A` L2972-3004, `compute_schema_hash` L3023-3048, `generate_schema` L3050-3318, `reviews` DDL L3219-3233, `idx_reviews_subject_kind_seq` L3308, `replay` L1776, L2104-2139, `stored_path` L4462-4495, `load_legacy_review` L4573-4690, `_delete_artifact_projection` L4764-4784, `_load_sources` L4926-5560, `check_freshness` L5664-5915, `history` L6779-6872, `query` L7039-7340, `review_rows` L8192-8233), `agent_workflows/meta_cli.py` (`check_meta` L1201-1638, `legacy_review_rounds` L1270, L1282-1286, L1540-1552), `tests/test_artifact_meta_read.py` (L295-365, L1177-1223), `tests/test_open_questions_index.py` (L218-295), `tests/test_artifact_meta_cache.py` (L25-98), `tests/test_artifact_meta_legacy.py` (L369-605), `tests/test_check_meta.py` (L426-495), `tests/test_cutover_log_reviews_prompts_and_checks.py` (L240-275), `tests/test_show_history.py` (L515-552), `CHANGELOG.md` (L7), `GUIDING_PRINCIPLES.md` (P16), backlog `34nav-hab38` (`graduated`), and spec `45xew-rij49` (Sections 4.1a K4, 4.2, 4.5a, 4.6). Also ran a repo-wide grep across `agent_workflows/**/*.py` and `tests/**/*.py` confirming no other callers pin `LOADER_VERSION == "log_v4"` or write to `reviews`. Fixed unqualified symbol paths in F-3/F-4, `CHANGELOG.md` heading citation, and `34nav-hab38` status wording (`PR-004`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` map 1:1 to `V-01`..`V-05`), `scope_paths` (all 7 declared paths match planned changes with zero undeclared callers found), `item_dependencies` (`none`), `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` (both clean, exit 0), re-derivation convention (no hardcoded live-artifact counts or binding test-count pins), runtime-demonstration reachability (fixed `E-04` item 5 / `V-02` reachability for `query(latest_gate_review_of=..., include_invalid=True)` under `PR-001`, and aligned `E-04` with `V-01` on `source_path` `notnull == 1` and default `''` under `PR-004`), and execution contract in `## Approval and execution gate` (fixed unconditional `aw ipd finalize` wording to conditional runner/executor ownership under `PR-002`).

### Step R3

- Checked: Parameterized SQL queries throughout (`?` placeholders only, no string interpolation in SQL), repo/records-relative `source_path` normalization via `stored_path` (no local absolute paths), non-empty `source_path` guard on `DELETE FROM reviews WHERE source_path = ?` (`PR-003`) ensuring an empty string can never wipe log-sourced gate review attestations (`source_path == ""`), and preservation of `logged_review_rounds` verification in `meta_cli.py::check_meta`. No secrets, credentials, network calls, or privilege boundaries are affected.

### Step R4

- Checked: Data integrity and schema migration (`source_path TEXT NOT NULL DEFAULT ''`, `PRIMARY KEY (subject_id6, source_path, seq)`, `idx_reviews_source_path`, preserved `idx_reviews_subject_kind_seq` covering index and 3-column `INSERT INTO reviews` compatibility, `LOADER_VERSION` `"log_v4"` -> `"log_v5"` automatic rebuild via `compute_schema_hash`, deterministic `ORDER BY r.source_path, r.seq` in `history`), `_load_sources` batch ordering and unconditional `source_path` cleanup on `role == "review"` and `role == "removed"` (`PR-003`), `query(latest_gate_review_of=..., include_invalid=True)` semantics for subjects without a metadata log (`PR-001`), P16 behavioral tests without source-text inspection, right-sizing (5 focused E-items, 7 `scope_paths`, single cohesive bugfix), and truthful `## Spec / documentation sync` (`CHANGELOG.md` with no em/en dashes and `review_rows` docstring update; no spec amendment needed for rebuildable cache-only column).

### Step S5

- Checked: Pre-existing resolved open question `OQ-01` (`Blocking: no`, `Status: resolved`, `Owner: plan author`, grounded in spec `45xew-rij49` Section 4.1a K4 and verified code) and all four findings (`PR-001`..`PR-004`, all `Low` overall Remediation Risk and fixed in place). Recorded two reversible review decisions (`D-1`, `D-2`) in `### Decisions`. Zero open or deferred findings remain; zero human decisions required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R4 Correctness / R2 Executability | `agent_workflows/artifact_meta.py:5439,5512-5559,7093-7094,7258-7264` (`_load_sources`, `query`), plan `E-04` item 5 (`L64`), `V-02` (`L202`) | `E-04` item 5 and `V-02` demanded calling bare `artifact_meta.query(latest_gate_review_of=subject_id6)` for a subject without a metadata log after loading gate and refinement legacy review files. In `artifact_meta.py::query`, `include_invalid` defaults to `False` (`WHERE a.valid = 1`), whereas `_load_sources` marks any artifact without `meta/<id6>.jsonl` as `valid = 0` (and skips legacy `reviews` inserts when `meta/<id6>.jsonl` exists), so bare `query(latest_gate_review_of=subject_id6)` would always return `[]`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-04` item 5 and `V-02` to specify an orphan subject `.md` file (no metadata log) and `artifact_meta.query(latest_gate_review_of=subject_id6, include_invalid=True, project_context=ctx)` so the SQL `EXISTS` predicate is exercised on the legacy-backed subject row (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | R2 Executability / S7 Execution Contract | `.aw/system/workflows/plan-review/steps/r2-executability.md:59-62`, `.aw/system/workflows/plan-review/steps/s7-finalize.md:31-36`, plan `## Approval and execution gate` (`L223`) | `## Approval and execution gate` unconditionally instructed the executor to run `aw ipd finalize 53vid-hag75 ... --apply` instead of stating conditional runner/executor finalize ownership, and used legacy `Status: approved` and `Scope-Paths` labels. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Reworded `## Approval and execution gate` to state conditional runner/executor finalize ownership (`aw oc run`/`aw agy run` owns `aw ipd finalize`; direct executor runs it only standalone, never hand `git mv`) and normalized `status: approved` and `scope_paths` (recommendation strength: very strong). |
| PR-003 | MEDIUM | IN-SCOPE | R4 Correctness / R3 Safety | `agent_workflows/artifact_meta.py:5079-5099,5439-5445` (`_load_sources`), plan `E-02` (`L38-39`) | In `_load_sources` (`role == "removed"`, `prior_role == "review"`), the existing `review_files` query and `has_subject_log` check exist solely to guard the old `(subject_id6, review_ref)` delete from wiping log-sourced rows; `E-02` did not specify removing that dead guard or guarding `DELETE FROM reviews WHERE source_path = ?` against an empty `source_path` (`""`, which owns log-sourced rows) in both `role == "review"` and `role == "removed"`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` to remove the redundant `review_files`/`has_subject_log` guard in `prior_role == "review"` removal and require non-empty `path_str` / `rf_row["path"]` guards before `DELETE FROM reviews WHERE source_path = ?` in both branches (recommendation strength: strong). |
| PR-004 | LOW | IN-SCOPE | Check P / R1 References / R2 Consistency | `agent_workflows/artifact_meta.py:6779`, `agent_workflows/meta_cli.py:1201`, `CHANGELOG.md:7`, `tests/test_show_history.py:526`, `aw show 34nav-hab38`, plan `L12,L68,L79,L101-102,L132,L146,L171,L182` | Minor precision and cross-section mismatches: `## Goal` called graduated backlog `34nav-hab38` "open"; `E-04` omitted asserting `source_path` `notnull == 1` and default `''` demanded by `V-01`; F-3/F-4 omitted the `agent_workflows/` prefix; `E-05` and `## Spec / documentation sync` truncated the `CHANGELOG.md` heading; `erDiagram` showed mandatory `ARTIFACTS \|\|--o{ REVIEWS` despite orphan/subjectless legacy review files and flowchart node `RF_ONLY` assumed a log existed on the `No` branch; `## Scope check` wrote legacy `Scope-Paths`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Aligned `## Goal`, `E-04`, `E-05`, F-3/F-4, `## Proposed changes` diagrams, `## Scope check`, and `## Spec / documentation sync` with verified repository facts and technical writing requirement 12(d) (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `E-04` item 5 test `artifact_meta.query(latest_gate_review_of=subject_id6)` for mixed `gate` and `refinement` legacy review files without a metadata log? | Seed an orphan subject `.md` file (no metadata log so `_load_sources` inserts legacy `reviews` rows) and call `artifact_meta.query(latest_gate_review_of=subject_id6, include_invalid=True, project_context=ctx)`. | Creating a metadata log for the subject (which sets `has_subject_log = True` and bypasses legacy `.review.md` row insertion) or dropping the `query(latest_gate_review_of=...)` assertion altogether. | `agent_workflows/artifact_meta.py:5439,5512-5559,7093-7094,7258-7264`. | yes |
| D-2 | Should `prior_role == "review"` removal in `_load_sources` retain the `review_files` / `has_subject_log` lookup before `DELETE FROM reviews WHERE source_path = ?`? | Remove the dead `review_files` / `has_subject_log` lookup and guard `DELETE FROM reviews WHERE source_path = ?` on non-empty `path_str` alongside `DELETE FROM review_files WHERE path = ?`. | Keeping the `review_files` / `has_subject_log` query around the `source_path`-scoped delete, which adds dead SQL queries and skips cleanup if `review_files` was absent. | `agent_workflows/artifact_meta.py:5079-5099`. | yes |
