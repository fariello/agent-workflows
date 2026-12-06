---
subject: 93gim-xeb44
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/93gim-xeb44.jsonl; use `aw show 93gim-xeb44`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 93gim-xeb44

## Subject-Path

.aw/records/plans/pending/20261206-runneroq-04-93gim-xeb44-index-open-questions-in-the-sqlite-open-questions-table.ipd.md

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal`, `E-01`..`E-05`, `## Project conventions discovered`, `## Findings`, `## Deferred / out of scope`, `OQ-01`, `## Approval and execution gate` | unexplained acronyms (`IPD`, `OQ`, `QID`, `DDL`, `POSIX`), bare sibling IDs (`95dor-gud91`, `15dat-bor18`, `38mas-yip75`, `20zur-yer96`), and unqualified code symbols | expands acronyms on first use, grounds sibling artifact IDs with their roles, and qualifies code anchors as repo-relative `path::Symbol` citations | Check P Section 11.1 and technical-writing Requirements 1 and 4 |
| `## Proposed changes (ordered, validatable)` Mermaid diagram | showed `State.open_questions` directly supplying `v2` rows (implying prose on `State`) and omitted shadowed-legacy deletion and `oqs` (`open+deferred`) recount | shows `replay -> projection_data[open_questions]`, shadowed-legacy cleanup, `_sync_body_metrics_oq_counts`, and `qid`-deduped cold fallback | technical-writing Requirement 12(d)-(e) (diagram must match normative text) |
| `E-01`..`E-05`, `## Findings`, `## Required tests / validation`, `V-01`..`V-05` | missed `_delete_artifact_projection` legacy-row clobber, `.md`/`.jsonl` load-order and `body_metrics` overwrite hazards, `deferred` vs `count_question_stats` mismatch, cache-miss double-counting, `summary` sourcing from `projection_data`, repo-relative `source_path`, and unnecessary test-only production toggle flag | fixes incremental sync scoping, `git mv` removal safety, `open+deferred` unresolved parity, `qid`-deduped cold fallback, `projection_data["open_questions"]` summary sourcing, and clean warm-sync verification | Checks R1, R2, R4, and R7 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/93gim-xeb44.jsonl` (`plan_role: child`, `order: 4`, `set: runneroq`, `from_spec: 95cah-bic45`, `item_dependencies: executed:95dor-gud91`, 7 `scope_paths`), 5 E-items (`E-01`..`E-05`) across 2 task groups, specification `95cah-bic45` (R-04, AC-03), Set `runneroq` orchestrator `79xuv-toz41`, prerequisite `95dor-gud91`, and downstream children `15dat-bor18`, `20zur-yer96`, `38mas-yip75`, and `84qum-vin29`.
1. Yes: adds the `open_questions` SQLite cache table, bumps `LOADER_VERSION` to `"log_v4"` (rebuilding every local `.aw/state/index.db`), changes `body_metrics.oqs`/`rqs` calculation and `aw attention` counts, and defines the `artifact_meta.open_question_rows` / `open_question_counts` query API relied on by children `15dat-bor18` and `38mas-yip75`.
2. No: does not modify private-data, commit, worktree-isolation, merge-to-main, or sandbox guard modules.
3. No: focused 5 E-items across 2 task groups touching 3 production modules (`artifact_meta.py`, `open_questions.py`, `attention.py`) and 4 test files.
4. Yes: all 7 `scope_paths` are declared in `.aw/records/meta/93gim-xeb44.jsonl`.
5. Yes: an incremental-sync clobber, load-order bug, or `body_metrics`/`aw attention` count mismatch would corrupt `aw attention` and `aw oq list` across every repository and add metadata RPC overhead on HPC shared filesystems.
- AW-TIER: complex

### Step R1

- Checked: `agent_workflows/artifact_meta.py` (`LOADER_VERSION` 2440, `CACHE_TABLES_4_5A` 2443-2474, `compute_schema_hash` 2493-2517, `generate_schema` 2520-2530, `_delete_artifact_projection` 4156-4172, `_project_artifact_body` 4174-4238, `_load_sources` 4240-4680, `body_metrics_batch` 6758); `agent_workflows/attention.py` (`count_question_stats` 181-260, `_enrich_body_metrics` 1673-1799); `agent_workflows/plan_readiness.py` (`_open_question_blocks` 354-378, `has_unresolved_blocking_question` 380-409); `tests/test_artifact_meta_body_cache.py` (107-129, 249), `tests/test_artifact_meta_cache.py` (41), and `tests/test_artifact_meta_read.py` (1216-1217); Set `runneroq` plans `79xuv-toz41`, `95dor-gud91`, `15dat-bor18`, `20zur-yer96`, `38mas-yip75`, and `84qum-vin29`.
- Caught exact code interactions in `_delete_artifact_projection`, `_project_artifact_body`, `_load_sources`, `attention.count_question_stats`, and `attention._enrich_body_metrics` (`PR-001`..`PR-003`).

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, exit 0; 2 info `IPD-C802`), E/V 1:1 bijection (`E-01`..`E-05` -> `V-01`..`V-05`), qualified spec citations (`95cah-bic45` R-04 in E-items, `95cah-bic45` AC-03 in V-items), scope fence parity with `.aw/records/meta/93gim-xeb44.jsonl`, dependency declaration (`item_dependencies: executed:95dor-gud91`), runtime-demonstration reachability, and execution gate contract.

### Step R3

- Checked: parameterized SQLite queries (no SQL injection), read-only cache semantics (`.aw/state/index.db` remains gitignored and rebuildable, never authoritative), and no secret exposure or privileged bypasses.

### Step R4

- Checked: incremental sync and `git mv` safety (`PR-001`), `count_question_stats` unresolved (`open` + `deferred`) parity and cold-cache `qid` deduplication (`PR-002`), zero-extra-open `summary` projection via `replay`'s `projection_data["open_questions"]` and repo-relative POSIX `source_path` (`PR-003`), P16 test hygiene removing the unnecessary test-only production toggle flag (`PR-004`), right-sizing (5 cohesive E-items), and `## Spec / documentation sync`.

### Step R5

- Checked: all eight reviewer viewpoints (`QA/QC`, `Testing/regression`, `UI/UX`, `Architect`, `Software engineer`, `Power user`, `Novice`, `Stakeholder`) against `93gim-xeb44`, spec `95cah-bic45`, and repository code.
- Key persona catches consolidated into `PR-001`..`PR-005`: QA/QC (`PR-001` `_delete_artifact_projection` wiping untouched `legacy` rows and `.md`/`.jsonl` load-order clobber, `PR-002` `deferred` count mismatch and cold-cache double-counting), Testing/regression (`PR-004` removing test-only production toggle flag, adding `tests/test_artifact_meta_cache.py`, testing both load orders and `git mv`), UI/UX (`PR-002` identical `aw attention` counts across warm and cold caches), Architect (`PR-003` keeping `State.open_questions` prose-free via `projection_data["open_questions"]`), Software engineer (`PR-003` repo-relative POSIX `source_path` via `_records_rel_prefix` and `artifact_type` normalization), Power user (`PR-001`/`PR-004` zero added HPC filesystem RPCs on warm sync), Novice (`PR-005` acronyms, grounded sibling IDs, accurate diagram), Stakeholder (`95cah-bic45` R-04 and AC-03 full coverage).

### Step R6

- Checked: decomposition and splitting boundaries for `93gim-xeb44` within Set `runneroq`.
- No split recommended: `93gim-xeb44` is Order 04 of Set `runneroq`; table DDL, legacy parser, incremental `_load_sources` projection, and `body_metrics`/`attention` parity form one coherent cache-schema bump (`"log_v4"`).

### Step R7

- Checked: cross-plan alignment with orchestrator `79xuv-toz41`, hardened prerequisite `95dor-gud91`, and downstream children `15dat-bor18` (`aw oq list`), `20zur-yer96` (gates), `38mas-yip75` (preflight), and `84qum-vin29` (migration).
- Confirmed `open_questions.parse_legacy_open_questions` cleanly supports `84qum-vin29`'s companion `parse_legacy_open_questions_full`, `projection_data["open_questions"]` keeps `95dor-gud91`'s `State.open_questions` prose-free, and `open_question_rows` matches all filter arguments used by `15dat-bor18` and `38mas-yip75`.

### Step S5

- Checked: `OQ-01` (`Status: resolved`, `Blocking: no`, verified against `agent_workflows/artifact_meta.py::LOADER_VERSION` and `tests/test_artifact_meta_body_cache.py`), findings `PR-001`..`PR-005`, and `askme.md` three-way sort.
- No blocking open questions require human input: all 5 findings have Low Remediation Risk and were fixed in place from repository and spec `95cah-bic45` evidence, with reversible reviewer choices recorded in `### Decisions` (`D-1`..`D-3`).

### Pass 2

- Re-read revised `93gim-xeb44` in full after applying all edits (`PR-001`..`PR-005`). Confirmed Check P Section 6.1 structural preservation (front matter, H2 headings and order, `E-01`..`E-05` and `V-01`..`V-05` IDs, checkbox states, `Execution state` and `Result` values, field names, and `OQ-01` unchanged), no `scope_paths` or `item_dependencies` changes, `aw ipd lint --phase author --agent` clean (exit 0), and `aw ipd lint --phase review-finalize --agent` clean (exit 0). No new questions or findings emerged (`AW-REVIEW: DONE`).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | BLOCKER | IN-SCOPE | Incremental Sync, Load Order & `git mv` Safety (Checks R1/R4) | `agent_workflows/artifact_meta.py::_delete_artifact_projection`:4156-4172; `agent_workflows/artifact_meta.py::_project_artifact_body`:4195-4226; `agent_workflows/artifact_meta.py::_load_sources`:4315-4386,4411-4624; `93gim-xeb44` `E-03` (36-43) | Deleting all `open_questions` rows inside `_delete_artifact_projection` on `role == "log"` would wipe `format = 'legacy'` rows of untouched `.md` files; `_project_artifact_body` writing `count_question_stats(text_s)` into `body_metrics` would overwrite `v2` counts when `.md` loads after `.jsonl`; log-only updates did not recount `body_metrics`; and removing a `.md` by `artifact_id` would break `git mv` (`90pak-fox29`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Scoped `role == "log"` deletion to `format = 'v2'` plus shadowed-`qid` legacy cleanup and status/set `UPDATE`, deleted removed `.md` legacy rows by `source_path`, and routed both `role == "log"` and `_project_artifact_body` through shared `_sync_body_metrics_oq_counts` in `E-03`, `E-04`, `V-03`, and `V-04` (recommendation strength: very strong). |
| PR-002 | HIGH | IN-SCOPE | `deferred` Parity & Cold-Cache Double-Counting (Checks R1/R2/R4) | `agent_workflows/attention.py::count_question_stats`:181-260; `agent_workflows/attention.py::_enrich_body_metrics`:1754-1798; `93gim-xeb44` `E-02` (31), `E-04` (47-48), `V-02` (139) | `attention.count_question_stats` counts both `open` and `deferred` questions in `oqs` (unresolved), contradicting E-02/E-04's `status = 'open'`-only parity claim; and naively adding `v2` counts to `count_question_stats(text)` on `_enrich_body_metrics` cache miss would double-count any `v2` `qid` shadowing a legacy Markdown `qid`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Aligned `body_metrics.oqs` and `V-02` parity with `status IN ('open', 'deferred')` (and `rqs` with `status = 'resolved'`), and made `_enrich_body_metrics` cache miss deduplicate legacy vs `v2` by `qid` via `open_question_counts` in `E-02`, `E-04`, `V-02`, and `V-04` (recommendation strength: very strong). |
| PR-003 | HIGH | UNDER-SCOPE | Prose-Free `State` Summary Sourcing & `source_path` Contract (Checks R1/R4/R7) | `93gim-xeb44` `E-03` (39), `E-04` (49); hardened `95dor-gud91` `E-02` (30); `agent_workflows/artifact_meta.py::_records_rel_prefix`:7686; `95cah-bic45` R-04 (158) | `State.open_questions` holds no `subject_and_purpose` prose (to keep `rev_log_states.state_json` compact), so E-03 did not specify how `_load_sources` obtains the 160-char `summary` without re-opening the log; `path_str` inside `_load_sources` is records-root-relative rather than repo-relative POSIX as R-04 requires; and `open_question_rows` freshness sync and `"all"`/`None` filter semantics were unspecified. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified `replay` emitting `projection_data["open_questions"]` (keeping `State` prose-free), repo-relative POSIX `source_path` via `_records_rel_prefix`, `artifact_type` normalization (`"ipd"`/`"spec"`/`"backlog"`), and `open_question_rows` freshness sync and filter semantics in `E-03` and `E-04` (recommendation strength: very strong). |
| PR-004 | MEDIUM | IN-SCOPE | P16 Test Hygiene & Legacy Parser Edge Cases (Checks R2/R4/R5) | `93gim-xeb44` `E-02` (30), `E-05` (55); `tests/test_artifact_meta_cache.py`:41; `GUIDING_PRINCIPLES.md` P6, P16 | E-05 proposed adding a test-only production toggle flag to disable `open_questions` projection for the warm-sync baseline (unnecessary production complexity); E-02 did not explicitly cover `### RQ-` headings, `(resolved)` markers, or duplicate legacy `qid` headings; and `tests/test_artifact_meta_cache.py` was missing from Required tests. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed the test-only production toggle in `E-05` (verifying zero `.jsonl`/`.md` opens and zero extra directory walks directly), specified `RQ-`/resolved/duplicate-`qid` handling in `E-02`/`V-02`, and added `tests/test_artifact_meta_cache.py` to `## Required tests / validation` and `V-01` (recommendation strength: strong). |
| PR-005 | LOW | IN-SCOPE | Technical Writing, Citations & Diagram Sync (Check P) | `93gim-xeb44` lines 12, 20-56, 60-65, 77-90, 100-103, 128, 160; `.aw/system/workflows/technical-writing/technical-writing.md` Requirements 1, 4, 12(d)-(e) | Unexpanded acronyms on first use (`IPD`, `OQ`, `QID`, `DDL`, `POSIX`), bare sibling artifact IDs without role context, unqualified code citations, and Mermaid diagram needing alignment with `projection_data[open_questions]`, shadowed-legacy deletion, and `oqs` recounting. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded acronyms and grounded sibling IDs on first use, qualified code anchors as `path::Symbol`, and updated the Mermaid diagram to match normative text (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should `body_metrics.oqs` count `status IN ('open', 'deferred')` or `status = 'open'` only? | Count `status IN ('open', 'deferred')` for `body_metrics.oqs` (unresolved) and `status = 'resolved'` for `body_metrics.rqs`, preserving 100% parity with `attention.count_question_stats` across the live corpus. | Count `status = 'open'` only (disagrees with `attention.count_question_stats` on every `deferred` legacy question and fails V-02's 0-mismatch check). | `agent_workflows/attention.py:181-252`; spec `95cah-bic45` R-04 (166). | yes |
| D-2 | How should `_load_sources` obtain the 160-character `summary` for `v2` rows without re-opening the log or adding prose to `State`? | Have `artifact_meta.replay` return compact index rows (including the 160-char `summary`) in `projection_data["open_questions"]`, leaving `State.open_questions` prose-free so `rev_log_states.state_json` stays compact. | Store `summary` on `State` (adds prose to `rev_log_states.state_json`) or re-read the log inside `_load_sources` (violates zero extra opens). | Hardened `95dor-gud91` E-02; `agent_workflows/artifact_meta.py:4411,7745`; spec `95cah-bic45` R-03 (139) and R-04 (157,162). | yes |
| D-3 | Should `artifact_meta.py` add a test-only module flag to disable `open_questions` projection for the warm-sync baseline test? | No: assert directly on the second sync of an unchanged tree that zero `.jsonl`/`.md` files are opened and no extra directory scans occur beyond existing `check_freshness`. | Add a test-only kill-switch flag in production `artifact_meta.py` (violates P6 KISS). | `GUIDING_PRINCIPLES.md` P6, P16; spec `95cah-bic45` AC-03 (277). | yes |
