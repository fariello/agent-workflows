---
subject: 32wis-suh39
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/32wis-suh39.jsonl; use `aw show 32wis-suh39`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 32wis-suh39

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `Goal`, `E-01`, `E-02`, `E-04`, `Step 0`, `F-01`, `Proposed changes`, `V-01`, `V-02` | Omitted `"supersedes"` on `REGISTRY["research"]` and omitted explicit value validation for new synth closed enums, `revision`, `assessment_subject`, and `reused_from` in `artifact_meta.validate_event` | Added `"supersedes"` (`reference`, `generic`) to `REGISTRY["research"]` (per `37jip-mej96` Sections 6.10-6.11) and specified value validation in `validate_event` for the five synth closed enums, non-negative non-bool `revision`, canonical `assessment_subject`, and `<id6>@r<k>` `reused_from`, with negative test coverage in `E-04`/`V-02` | Regenerated research candidates in sibling `18piz-mus56` require `supersedes` on `research`, and `validate_event` currently enforces only unknown field keys and `scope_result` (`PR-001`) |
| `E-02` item 5, `E-04` item 1, `Step 0`, `F-01`, `Proposed changes`, `V-02` | Referred to a nonexistent `relations` table and omitted `@r<k>` parsing in `_resolve_lineage_parent_id` | Named `_LINEAGE_RELATIONS`, `_LINEAGE_BULLET_KEYS`, `_resolve_lineage_parent_id`, `_project_lineage_rows`, and the SQLite `lineage` table; required stripping `@r<digits>` in `_resolve_lineage_parent_id` for `reused_from` so `parent_id6` resolves to `<id6>` while `parent_raw` keeps `<id6>@r<k>` | `artifact_meta.py` indexes lineage into the `lineage` table (no `relations` table exists) and `_core.is_valid_artifact_id` rejects `@r<k>` suffixes (`PR-002`) |
| `E-03`, `E-04`, `Step 0`, `F-02`, `V-03` | Left `meta_cli.py` exemption boundary and `reviews.record_review` `actor` support underspecified | Specified exact fail-closed predicate in `meta_cli.check_meta` (`review_kind == "refinement"` and `review_ref in assessment_ids` built from `kept`), added negative test cases (dangling `review_ref`, non-assessment `review_ref`, gate event with assessment `review_ref`), and added optional `actor` parameter on `reviews.record_review` | Prevents invalid or gate-kind review bindings from bypassing `meta.review-rounds-drift` and allows `aw synth` to record `actor.tool`/`actor.run_id` through the single tooled writer (`PR-003`) |
| `E-01` item 4, `E-04` item 2, `## Required tests / validation`, `V-01`, `V-03` | Cited nonexistent `tests/test_meta_cli*.py`, omitted `test_check_meta.py`/`test_artifact_meta_registry.py`/`test_spec_review_gate_kind.py`/`test_reviews_record_walkthrough_new.py`, and omitted the `spec.prose-dash` constraint on `45xew-rij49` | Replaced `tests/test_meta_cli*.py` with concrete test paths (`tests/test_artifact_meta_registry.py`, `tests/test_check_meta.py`, `tests/test_reviews_record_walkthrough_new.py`, `tests/test_spec_review_gate_kind.py`) and required zero em/en dashes (`spec.prose-dash`) in amended sections of `45xew-rij49` | Keeps validation commands runnable and avoids introducing `spec.prose-dash` warnings in `aw specs check` (`PR-004`) |
| `Goal`, `E-01`..`E-03`, `## Findings`, Mermaid `erDiagram`, `## Approval and execution gate` | Used informal symbol/section references, omitted `supersedes` in the `erDiagram`, and omitted `--scope-reason`/`--scope-ack` wording in the Scope fence | Normalized anchors to `path::Symbol` and `45xew-rij49#<Heading>`, added `supersedes` to the Mermaid `erDiagram`, and aligned Scope-fence wording with `aw ipd finalize` `--scope-reason`/`--scope-ack` rules | Satisfies Technical Writing Requirements 4, 6, 12(d)-(e), `p-proofread.md` Section 11.1, and `s7-finalize.md` (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. Yes. Amends implemented specification `45xew-rij49` (`scope_paths` includes `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`), extends `artifact_meta.REGISTRY` / `REFINEMENT_VERDICTS` / `_LINEAGE_RELATIONS` (updating SQLite per-type tables and `compute_schema_hash`), extends `reviews.record_review`, and updates `aw check meta` (`meta.review-rounds-drift`).
2. No. Does not modify private-data guards, commit helpers, worktree isolation, merge locks, or sandbox profile modules (preserves existing writer leak checks in `artifact_meta.validate_new_events`, reviewed under R3).
3. Moderate / No. Four cohesive execution items across four task groups and five declared `scope_paths` within the metadata-store subsystem, serving as the Order 03 foundation for Set `awsynth`.
4. Yes. All 5 work `scope_paths` are declared in `.aw/records/meta/32wis-suh39.jsonl` and remained unchanged in Round 1.
5. Yes. A defect in `artifact_meta.py` event validation/lineage projection or `meta_cli.py` review-round exemption could reject valid records, admit malformed metadata, or weaken `aw check meta` / gate-review attestation across the repository.
- Selected tier: `complex` (amends an implemented specification and shared metadata-store contracts consumed by Set `awsynth` children `38cay-zon70`, `32fir-xak20`, `18piz-mus56`, and `95wan-xax29`; full `R1` through `R7` applied).

AW-TIER: complex

### Step R1

- Checked: specification `37jip-mej96` (`.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md`, `R-130`, `R-131`, Sections `6.10` and `6.11`, `AC-70`, `AC-106`), implemented specification `45xew-rij49` (`.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`, Sections `4.1a`, `4.2c`, `4.6`), `agent_workflows/artifact_meta.py` (`REFINEMENT_VERDICTS` line 138, `REGISTRY["spec"]` lines 346-384, `REGISTRY["research"]` lines 419-439, `validate_event` lines 690-916, `validate_new_events` lines 1442-1560, `_LINEAGE_RELATIONS`/`_resolve_lineage_parent_id`/`_project_lineage_rows` lines 1766-1960, `replay` review and lineage handling lines 2280-2640, `compute_schema_hash`/`generate_schema` lines 3294-3545, `INTO lineage` line 5889, `query(latest_gate_review_of=...)` line 8033), `agent_workflows/reviews.py` (`build_review_event`, `record_review`, `run_record` lines 610-894), `agent_workflows/meta_cli.py` (`check_meta` lines 1460-1850), `agent_workflows/review_findings.py` (`_cached_gate_review_in_reviews_table` lines 1303-1329, `review_attestation_missing` lines 1331-1450), `agent_workflows/specs.py` (`line 1934`), `agent_workflows/status_set.py` (`line 1720`), `tests/test_artifact_meta_registry.py`, `tests/test_check_meta.py`, `tests/test_spec_review_gate_kind.py`, `tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_read.py`, `tests/test_reviews_record_walkthrough_new.py`, and live `aw specs check` on `45xew-rij49` (exit 0 with two pre-existing `spec.prose-dash` notices on line 104).
- Found five actionable defects (`PR-001` through `PR-005`); all fixed in place.

### Step R2

- Checked: E/V bijection (`E-01`..`E-04` <-> `V-01`..`V-04`), `scope_paths` (5 work paths in `.aw/records/meta/32wis-suh39.jsonl`, unchanged), `item_dependencies: none`, post-cutover qualified spec citations (`37jip-mej96 R-130`, `R-131`, `AC-106`), absence of hardcoded mutable corpus counts or test counts, runtime-demonstration reachability of all `V-*` items (`V-01` via `git diff` + `aw specs check`, `V-02` via `artifact_meta` validation/rebuild/lineage pytest, `V-03` via `reviews.record_review`, `aw check meta`, and `aw specs set reviewed` pytest, `V-04` via pytest/mypy/check meta/sanitize/git), `## Deferred / out of scope` carrier subfields (`32fir-xak20`, `43fuv-pec81`), `## Approval and execution gate` execution contract (conditional `AW_EXECUTION_ROLE=worker` vs standalone `aw ipd finalize`, `--scope-reason`/`--scope-ack` without stop-on-scope anti-pattern, `aw commit 32wis-suh39`, never-push), absence of disguised human preconditions (`IPD-Q502`), and deterministic lint checkpoints.
- Lint: `aw ipd lint --phase author --agent` returned `outcome: clean`, exit 0, 0 findings; `aw ipd lint --phase review-finalize --agent` after revisions returned `outcome: clean`, exit 0, 0 findings.

### Step R3

- Checked (full form):
  - Attestation and fail-closed boundaries: `meta_cli.py` exempts `op: review` events from `meta.review-rounds-drift` strictly when `review_kind == "refinement"` AND `review_ref` resolves to a tracked research `assessment` record (`PR-003`). Gate review events can never bypass review-file checks by naming an assessment `id6`, and `review_findings.review_attestation_missing` queries `review_kind = 'gate'` exclusively, preventing refinement events from satisfying spec `to-review -> reviewed`.
  - Input and leak hygiene: `artifact_meta.validate_event` strictly validates the new closed-enum fields, `revision`, `assessment_subject`, and `reused_from` (`PR-001`), while `artifact_meta.validate_new_events` continues scanning `actor`, `message`, `verdict`, and `findings_summary` with `leak_sanitizer` and forbidding session IDs or absolute paths.
  - No credentials, network calls, or privilege bypasses are introduced; `aw sanitize --agent` remains part of `E-04`/`V-04`.
- No unresolved security or privacy finding remains.

### Step R4

- Checked:
  - Correctness and data integrity: added missing `supersedes` on `REGISTRY["research"]`, explicit `validate_event` enforcement for all new synth fields, and `_resolve_lineage_parent_id` `<id6>@r<k>` parsing for `reused_from` into the SQLite `lineage` table (`PR-001`, `PR-002`); verified `compute_schema_hash` and `generate_schema` automatically update SQLite per-type tables and trigger clean cache rebuilds.
  - Architecture and operability: added optional `actor` parameter to `reviews.record_review` so `aw synth` uses the single tooled review writer rather than calling `artifact_meta.append` directly (`PR-003`); verified `meta_cli.check_meta` already queries `include_fields=True`, so building `assessment_ids` adds zero extra SQL queries.
  - Anti-regression and domain invariants: verified all existing `tests/test_artifact_meta*.py`, `tests/test_check_meta.py`, and `tests/test_spec_review_gate_kind.py` compute registry hashes dynamically from `meta.REGISTRY` and remain compatible; kept `validate_event` enum checks scoped to the new synth fields so legacy-import fields are not disrupted.
  - Testing and verification: replaced nonexistent `tests/test_meta_cli*.py` with concrete test modules and added negative tests for invalid field values and invalid `review_ref` bindings (`PR-001`, `PR-003`, `PR-004`).
  - KISS, right-sizing, and spec/doc sync: four cohesive E-items across 5 `scope_paths`; `45xew-rij49` is amended in `E-01` per `37jip-mej96 R-130` while user-facing research README rows are carried by sibling `43fuv-pec81`.

### Step R5

- Checked (eight reviewer personas per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`):
  1. QA / QC: Caught missing `validate_event` enforcement for closed enums/`revision`/`reused_from` and added negative test cases for dangling, non-assessment, and gate-kind `review_ref` bindings in `aw check meta`.
  2. Testing and regression: Replaced nonexistent `tests/test_meta_cli*.py` with `tests/test_check_meta.py` and added `tests/test_artifact_meta_registry.py`, `tests/test_reviews_record_walkthrough_new.py`, and `tests/test_spec_review_gate_kind.py`; verified dynamic `REGISTRY` hashing in existing cache tests.
  3. UI / UX: Preserved `aw meta log-review` CLI defaults while exposing optional `actor` on `reviews.record_review` for clean `aw synth` provenance in `aw show --history`.
  4. Architect: Caught missing `supersedes` on `REGISTRY["research"]` (required by `37jip-mej96` Sections 6.10-6.11 and sibling `18piz-mus56`) and corrected the nonexistent `relations` table reference to `_LINEAGE_RELATIONS` / `lineage`.
  5. Software engineer: Caught `_resolve_lineage_parent_id` failing to extract `parent_id6` from `reused_from`'s `<id6>@r<k>` string and confirmed `meta_cli.check_meta` already loads `include_fields=True`.
  6. Power user: Verified `aw check meta` cleanly handles assessment-backed refinement events even after assessments move to `research/reference/` or `research/archive/` at finalize/cancel.
  7. Novice: Made exact symbol anchors (`path::Symbol`), exact section headings (`45xew-rij49#...`), and concrete pytest commands explicit so a modest executor needs zero guesswork.
  8. Stakeholder: Confirmed complete, fail-closed coverage of `37jip-mej96 R-130`, `R-131`, Sections 6.10-6.11, and `AC-106`, keeping `45xew-rij49` synchronized with runtime code and introducing zero `spec.prose-dash` warnings.

### Step R6

- Checked: Conceptual density across `E-01`..`E-04` and the 5 declared `scope_paths` (one spec amendment, three tightly coupled metadata-store modules, and one test file). Each E-item addresses one clear concern executable in a single pass.
- Split-Recommended: no

### Step R7

- Checked: Set `awsynth` Order 00 orchestrator `46mam-kog69` and sibling plans `58xac-woj13` (Order 01), `38cay-zon70` (Order 05), `32fir-xak20` (Order 08), `18piz-mus56` (Order 10), `95wan-xax29` (Order 11), and `43fuv-pec81` (Order 13).
- Interface and file-partition alignment:
  - `32wis-suh39` has `item_dependencies: none` and zero file overlap with Order 01 (`58xac-woj13`) or Order 02 (`67ras-gic15`), so it can execute in parallel with them.
  - Downstream children `38cay-zon70` (`reused_from`), `32fir-xak20` (`reviews.record_review` with synth refinement verdicts and `review_ref=<assessment-id6>`), `18piz-mus56` (research `supersedes` on `run_reject`), and `95wan-xax29` (finalization and `aw check meta` after promoting assessments to `reference/`) now have every required field, relation, and writer parameter guaranteed by `32wis-suh39`.

### Step S5

- Checked: `## Open questions` (`None`), all five findings raised in Round 1 (`PR-001`..`PR-005`), and whether any decision requires human input.
- All five findings have `Overall: Low` remediation risk and were fixed in place directly from approved specification `37jip-mej96` (`R-130`, `R-131`, Sections 6.10-6.11, `AC-106`) and existing repository code/tests. Zero findings remain `OPEN` or `DEFERRED`, zero `Reversible: no` reviewer decisions exist, and zero human questions are required (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, and left zero unresolved ambiguities or new findings; `aw ipd lint --phase review-finalize --agent` returned `outcome: clean`, exit 0, 0 findings. No Pass 2 is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | UNDER-SCOPE | Missing `supersedes` in `REGISTRY["research"]` and missing `validate_event` value checks for new synth fields (R1/R4) | `agent_workflows/artifact_meta.py:419-439` (`REGISTRY["research"]`), `896-916` (`validate_event`); `37jip-mej96` Sections 6.10 (`line 1258`) and 6.11 (`line 1274`); `.aw/records/plans/pending/20261219-awsynth-10-18piz-mus56-add-aw-synth-run-engine-stage-gates-resume-cancel-reject-acc.ipd.md:60` | `REGISTRY["research"]` omits `"supersedes"`, which `37jip-mej96` Sections 6.10-6.11 and sibling `18piz-mus56` require on regenerated research candidates. In addition, `validate_event` currently checks only unknown keys and `scope_result`, so invalid enum values, non-integer/bool `revision`, invalid `assessment_subject`, and malformed `reused_from` strings would not be refused. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `"supersedes"` (`reference`, `generic`) to `REGISTRY["research"]` in `E-01`/`E-02` and specified value validation in `validate_event` for the five synth closed enums, non-negative non-bool `revision`, canonical `assessment_subject`, and `<id6>@r<k>` `reused_from`, with negative test coverage in `E-04`/`V-02`. |
| PR-002 | BLOCKER | IN-SCOPE | `E-02` item 4 misnames the `lineage` table as `relations` and omits `<id6>@r<k>` parsing in `_resolve_lineage_parent_id` (R1/R4) | `agent_workflows/artifact_meta.py:1766-1806` (`_LINEAGE_RELATIONS`, `_resolve_lineage_parent_id`, `_project_lineage_rows`), `2562`, `3415` (`CREATE TABLE lineage`), `5889` | There is no `relations` table in `artifact_meta.py`; lineage relations project from `_LINEAGE_RELATIONS` into the SQLite `lineage` table. Moreover, `_resolve_lineage_parent_id` validates raw strings with `_core.is_valid_artifact_id`, which fails on `reused_from`'s `<id6>@r<k>` format and would silently store `parent_id6 = None`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` item 5, `E-04` item 1, and `V-02` to register `"assessment_subject"` and `"reused_from"` in `_LINEAGE_RELATIONS`/`_LINEAGE_BULLET_KEYS` and update `_resolve_lineage_parent_id` to strip `@r<digits>` for `reused_from` while preserving `<id6>@r<k>` in `parent_raw`. |
| PR-003 | HIGH | IN-SCOPE | `E-03` underspecifies `meta_cli.py` fail-closed exemption boundary and omits optional `actor` on `reviews.record_review` (R1/R4) | `agent_workflows/meta_cli.py:1483`, `1510-1546`, `1760-1820` (`check_meta`); `agent_workflows/reviews.py:700-820` (`record_review`); `37jip-mej96` Section 6.10 (`line 1248`) | `E-03` did not specify building `assessment_ids` from `kept` (`include_fields=True`) or testing fail-closed refusal when `review_ref` is dangling, names a non-assessment research doc, or appears on a `review_kind == "gate"` event. Also, `reviews.record_review` hardcodes `actor={"tool": "aw meta log-review"}`, preventing `aw synth` from passing `actor.tool`/`actor.run_id`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03`, `E-04`, and `V-03` to specify the exact fail-closed predicate in `meta_cli.check_meta` (including assessments in `reference/` and `archive/`), negative tests for invalid/gate bindings, and optional `actor: Optional[Dict[str, Any]] = None` on `reviews.record_review`. |
| PR-004 | MEDIUM | IN-SCOPE | Nonexistent `tests/test_meta_cli*.py` glob, omitted core regression suites, and missing `spec.prose-dash` guardrail on `45xew-rij49` (R1/R2) | `.aw/records/plans/pending/20261219-awsynth-03-32wis-suh39-amend-metadata-store-spec-45xew-rij49-and-registry-for-synth.ipd.md` `E-01`, `E-04`, `## Required tests / validation`; `tests/test_check_meta.py`; `tests/test_artifact_meta_registry.py`; `tests/test_spec_review_gate_kind.py`; `aw specs check` on `45xew-rij49` | `tests/test_meta_cli*.py` matches zero files (the check-meta suite is `tests/test_check_meta.py`), `## Required tests / validation` omitted `test_artifact_meta_registry.py`, `test_check_meta.py`, `test_reviews_record_walkthrough_new.py`, and `test_spec_review_gate_kind.py`, and `E-01` did not note the `spec.prose-dash` rule checked by `aw specs check`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `tests/test_meta_cli*.py` with concrete existing test files across `E-04`, `## Required tests / validation`, `V-02`, and `V-03`, and added the zero-em/en-dash (`spec.prose-dash`) check to `E-01` and `V-01`. |
| PR-005 | LOW | IN-SCOPE | Proofreading, Section 11.1 citation anchors, Mermaid `erDiagram` sync, and Scope-fence wording polish (P/R1/R2) | `.aw/records/plans/pending/20261219-awsynth-03-32wis-suh39-amend-metadata-store-spec-45xew-rij49-and-registry-for-synth.ipd.md` `Goal`, `E-01`..`E-03`, `## Findings`, Mermaid `erDiagram`, `## Approval and execution gate` | Symbol and spec-section citations lacked `path::Symbol` and `45xew-rij49#<Heading>` anchors, the Mermaid `erDiagram` omitted `supersedes`, and the Scope fence omitted `--scope-reason`/`--scope-ack` guidance. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Normalized Section 11.1 anchors, added `supersedes` to the Mermaid `erDiagram`, and aligned the Scope fence with `aw ipd finalize` `--scope-reason`/`--scope-ack` rules. |
