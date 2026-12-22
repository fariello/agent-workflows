---
id: 32wis-suh39
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/32wis-suh39.jsonl; use `aw show 32wis-suh39`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Amend metadata store spec 45xew-rij49 and registry for synth fields, relations, and refinement review events

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Amend the implemented Artifact Metadata Store specification (`45xew-rij49`) and its runtime implementation (`agent_workflows/artifact_meta.py`, `agent_workflows/meta_cli.py`, and `agent_workflows/reviews.py`) so the metadata registry supports `aw synth` fields, lineage relations (`assessment_subject`, `reused_from`, and research `supersedes`), refinement loop verdicts, and assessment-backed refinement review events without triggering review-file round-count drift or satisfying gate-review attestation.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Amend specification `45xew-rij49`

- [x] E-01 Amend `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` Sections 4.1a, 4.2c, and 4.6 for `aw synth` metadata (`37jip-mej96 R-130`).
  1. Amend `45xew-rij49#4.2c Field registry obligations (round 2, finding SR-106)` (and the field/relation registry tables) to register the synth fields `run_kind`, `run_role`, `participant`, `revision`, `identity_class`, `isolation`, and `assurance`, the new lineage relations `assessment_subject` and `reused_from` (`<id6>@r<k>`), and `supersedes` on `research` records (matching `37jip-mej96` Sections 6.10 and 6.11), citing specification `37jip-mej96` (`R-130`).
  2. Amend `45xew-rij49#4.1a Review records are events in their SUBJECT's log` (K3) to add the synth refinement loop verdict vocabulary (`converged`, `accepted`, `capped-unverified`, `capped-open`, `oscillating`, `failed`, `skipped`) alongside the existing legacy refinement verdicts.
  3. Amend `45xew-rij49#4.1a Review records are events in their SUBJECT's log` (K4) and `45xew-rij49#4.6 Mirrors and drift (`aw check meta`)` to state explicitly that an `op: review` event with `review_kind: refinement` may name a tracked research `assessment` `id6` as `review_ref`, must not carry `readiness`, and is skipped by the Section 4.6 review-file round-count rule (which applies only to events bound to files under `reviews/`), while gate review events and events with dangling or non-assessment `review_ref` values remain checked.
  4. Proofread the amended sections per `.aw/system/workflows/technical-writing/technical-writing.md` with zero em or en dashes in added or edited text (`spec.prose-dash`) and without altering any unrelated requirement of `45xew-rij49`.
  - Depends on: none
  - Expected outcome: Specification `45xew-rij49` documents the synth registry fields, `assessment_subject`, `reused_from`, and research `supersedes` lineage relations, synth refinement verdict vocabulary, and assessment-backed refinement review-event round-count exemption with zero new `aw specs check` findings.
  - Execution state: performed

### Task group 2: Update `artifact_meta.py` registry and review event validation

- [x] E-02 Register the synth fields, lineage relations, value validations, and refinement verdicts in `agent_workflows/artifact_meta.py` (`37jip-mej96 R-130`).
  1. Add the synth registry fields and research `supersedes` to `agent_workflows/artifact_meta.py::REGISTRY["research"]`:
     - `run_kind` (`closed enum`, `generic`, `frozenset(("spec", "research"))`);
     - `run_role` (`closed enum`, `generic`, `frozenset(("brief", "candidate", "imported-candidate", "assessment", "reconciliation", "final"))`);
     - `participant` (`string`, `generic`);
     - `revision` (`integer`, `generic`);
     - `identity_class` (`closed enum`, `generic`, `frozenset(("confirmed", "echoed", "unobservable", "mismatch", "unknown"))`);
     - `isolation` (`closed enum`, `generic`, `frozenset(("enforced", "instruction-only"))`);
     - `assurance` (`closed enum`, `generic`, `frozenset(("quick", "thorough"))`);
     - `supersedes` (`reference`, `generic`, required by `37jip-mej96` Sections 6.10 and 6.11 for regenerated research candidates);
     - `assessment_subject` (`reference`, `generic`);
     - `reused_from` (`string`, `generic`, accepting `<id6>@r<k>`).
  2. Add `revision` (`integer`, `generic`) and `assurance` (`closed enum`, `generic`, `frozenset(("quick", "thorough"))`) to `agent_workflows/artifact_meta.py::REGISTRY["spec"]` so working and final specs created by `aw synth` store their revision and assurance through owner verbs. (`compute_schema_hash` and `generate_schema` derive SQLite columns and automatic cache rebuilds from `REGISTRY`.)
  3. Enforce value validation for the new synth fields inside `agent_workflows/artifact_meta.py::validate_event` when values are non-`None`: validate closed-enum membership against `FieldDef.allowed_values` for `run_kind`, `run_role`, `identity_class`, `isolation`, and `assurance`; require `revision` to be a non-negative `int` (not `bool`); require `assessment_subject` to be a valid canonical artifact ID (`artifact_core.is_valid_artifact_id`); and require `reused_from` to match `<valid-artifact-id>@r<non-negative-int>`.
  4. Extend `agent_workflows/artifact_meta.py::REFINEMENT_VERDICTS` to admit the synth loop verdict tokens (`"converged"`, `"accepted"`, `"capped-unverified"`, `"capped-open"`, `"oscillating"`, `"failed"`, `"skipped"`) while keeping the existing two legacy refinement verdicts intact. Keep the invariant that a `review_kind == "refinement"` event must not carry `readiness`.
  5. Add `"assessment_subject"` and `"reused_from"` to `agent_workflows/artifact_meta.py::_LINEAGE_RELATIONS` (and matching entries in `_LINEAGE_BULLET_KEYS`), and update `_resolve_lineage_parent_id` so that for `relation == "reused_from"` it strips the trailing `@r<digits>` revision suffix to resolve `parent_id6` while `_project_lineage_rows` preserves the full `<id6>@r<k>` string in `parent_raw` inside the SQLite `lineage` table.
  - Depends on: E-01
  - Expected outcome: `artifact_meta` validates and rejects malformed values for all new synth fields, persists and round-trips valid fields through SQLite cache rebuilds, projects `assessment_subject`, `reused_from` (with resolved `parent_id6`), and research `supersedes` into the `lineage` table, and accepts all synth refinement verdicts while refusing `readiness` on refinement events.
  - Execution state: performed

### Task group 3: Refinement review writer and `aw check meta` round-count rule

- [x] E-03 Update `agent_workflows/reviews.py` and `agent_workflows/meta_cli.py` to support assessment-backed refinement review events (`37jip-mej96 R-130`, `37jip-mej96 R-131`).
  1. Verify and extend `agent_workflows/reviews.py::record_review` (and `build_review_event`) so callers (including `aw synth`) can append one `op: review` event with `review_kind="refinement"`, a synth refinement `verdict` from `REFINEMENT_VERDICTS`, `readiness=None`, `review_ref=<assessment-id6>`, and an optional `actor: Optional[Dict[str, Any]] = None` (defaulting to `{"tool": "aw meta log-review"}` so `aw synth` can pass `{"tool": "aw synth", "run_id": ...}` per `37jip-mej96` Section 6.10) onto a working spec's metadata log, while continuing to refuse `readiness` on refinement events and refusing to record review events on research subjects.
  2. Update the Section 10 review-round check (`meta.review-rounds-drift`) in `agent_workflows/meta_cli.py::check_meta`: build `assessment_ids = {st.id6 for st in kept if st.type == "research" and st.fields.get("research_kind") == "assessment"}` from the already-fetched `include_fields=True` rows, and skip an `op: review` event when populating `logged_review_rounds` only when `ev.get("review_kind") == "refinement"` AND `ev.get("review_ref") in assessment_ids`. Keep gate review events (even if pointing at an assessment `id6`), review-file-backed refinement events under `reviews/`, and refinement events whose `review_ref` is missing or names a non-assessment record strictly checked so invalid bindings still fail closed with `meta.review-rounds-drift`.
  3. Confirm that `agent_workflows/review_findings.py::review_attestation_missing` (via `artifact_meta.query(latest_gate_review_of=...)`, which filters `review_kind = 'gate'`) and `aw specs set reviewed <spec-id6>` ignore `review_kind == "refinement"` events and continue to refuse `to-review -> reviewed` when no gate review record exists.
  - Depends on: E-02
  - Expected outcome: A refinement round on a working spec writes an `op: review` event with `review_kind: refinement`, no `readiness`, optional custom `actor`, and `review_ref` naming a tracked research `assessment` `id6`; `aw check meta` reports zero round-count drift for valid assessment bindings while failing closed on dangling, non-assessment, or gate-kind bindings; and `aw specs set reviewed <spec-id6>` still refuses without a gate review.
  - Execution state: performed

### Task group 4: Behavioral tests and verification

- [x] E-04 Add `tests/test_synth_metastore_amendment.py`, run full verification, and commit path-scoped (`37jip-mej96 R-130`, `37jip-mej96 R-131`).
  1. Create `tests/test_synth_metastore_amendment.py` (marked `pytestmark = pytest.mark.core`) proving:
     - every new synth field (`run_kind`, `run_role`, `participant`, `revision`, `identity_class`, `isolation`, `assurance`), `supersedes` on `research`, and both new lineage relations (`assessment_subject`, `reused_from`) round-trip cleanly through `artifact_meta` append, SQLite cache rebuild, `read()`, and the `lineage` table (with `reused_from` preserving `<id6>@r<k>` in `parent_raw` and resolving `<id6>` in `parent_id6`);
     - invalid enum values, non-integer or boolean `revision`, invalid `assessment_subject`, and malformed `reused_from` values are refused by `artifact_meta.validate_event`;
     - `reviews.record_review` appends an `op: review` event with `review_kind="refinement"`, each of the seven synth verdicts, no `readiness`, `review_ref=<assessment-id6>`, and custom `actor` onto a spec log, while refusing `readiness` on refinement events and refusing research subjects;
     - `aw check meta` reports zero `meta.review-rounds-drift` defects for assessment-backed refinement events (including assessments in `research/reference/` or `research/archive/`), while still reporting `meta.review-rounds-drift` for a dangling `review_ref`, a non-assessment research `review_ref`, a `review_kind="gate"` event with an assessment `review_ref`, and genuine drift on file-backed gate reviews;
     - `aw specs set reviewed <spec-id6>` refuses when the spec has only assessment-backed refinement events and no gate review record.
  2. Run targeted pytest (`tests/test_synth_metastore_amendment.py`, `tests/test_artifact_meta_registry.py`, `tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_read.py`, `tests/test_check_meta.py`, `tests/test_reviews_record_walkthrough_new.py`, `tests/test_spec_review_gate_kind.py`), `mypy`, bare `python3 -m pytest`, `aw check meta`, and `aw sanitize --agent`, verify `git diff --cached --name-only`, and commit via `aw commit 32wis-suh39 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: All targeted tests, `aw check meta`, full test suite, type checks, and leak sanitizer pass cleanly, and one path-scoped commit lands.
  - Execution state: performed

## Project conventions discovered (Step 0)

- The Artifact Metadata Store (`45xew-rij49`) cutover is already implemented in this repository (`.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`, `agent_workflows/artifact_meta.py`, `agent_workflows/meta_cli.py`, `agent_workflows/reviews.py`).
- `agent_workflows/artifact_meta.py::REFINEMENT_VERDICTS` currently admits only two legacy strings; `validate_event` rejects `readiness` on `review_kind == "refinement"` and checks unknown field keys, but does not yet check `FieldDef.allowed_values`, `integer` typing, or `<id6>@r<k>` format on generic fields.
- `agent_workflows/artifact_meta.py::REGISTRY["research"]` currently lacks `"supersedes"`, even though `37jip-mej96` Sections 6.10 and 6.11 require `supersedes` on regenerated research candidates.
- `agent_workflows/artifact_meta.py::_LINEAGE_RELATIONS`, `_resolve_lineage_parent_id`, and `_project_lineage_rows` project lineage fields into the SQLite `lineage` table; `_resolve_lineage_parent_id` does not yet parse `<id6>@r<k>` revision suffixes for `reused_from`.
- `agent_workflows/artifact_meta.py::compute_schema_hash` and `generate_schema` derive per-type table columns (`research`, `spec`) and cache invalidation automatically from `REGISTRY`.
- `agent_workflows/meta_cli.py::check_meta` fetches `rows = _meta.query(project_context=ctx, include_fields=True)` and compares `logged_review_rounds` (parsed from `events WHERE op = 'review'`) against `review_files_rows`, currently flagging any `op: review` event whose `review_ref` is not backed by a file in `review_files`.
- `agent_workflows/reviews.py::record_review` is the existing tooled review event writer (`aw meta log-review`), currently hardcoding `actor={"tool": "aw meta log-review"}`.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `agent_workflows/artifact_meta.py::REGISTRY`, `REFINEMENT_VERDICTS`, `validate_event`, `_LINEAGE_RELATIONS`, `_resolve_lineage_parent_id` | Neither the seven synth registry fields, research `supersedes`, the two synth lineage relations (`assessment_subject`, `reused_from` with `@r<k>` parent resolution), value validation for the new synth fields, nor the seven synth loop verdicts are registered yet. |
| F-02 | `agent_workflows/meta_cli.py::check_meta` (`meta.review-rounds-drift`) and `agent_workflows/reviews.py::record_review` | Every `op: review` event is currently matched against `review_files`, so an assessment-backed refinement event (`review_ref=<assessment-id6>`) would trigger false `meta.review-rounds-drift` until exempted per `37jip-mej96 R-130` (failing closed for dangling, non-assessment, or gate-kind bindings); `record_review` also hardcodes `actor={"tool": "aw meta log-review"}`. |
| F-03 | `37jip-mej96` `R-130` and Sections `6.10`-`6.11` | `R-130` explicitly requires listing `45xew-rij49` in this plan's `Scope-Paths` and amending it alongside the runtime registry (`45xew-rij49` currently passes `aw specs check` with exit 0 and two pre-existing `spec.prose-dash` notes on line 104, so amended text must introduce zero em or en dashes). |

## Proposed changes (ordered, validatable)

1. `E-01`: Amend `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` Sections 4.1a, 4.2c, and 4.6 (with zero em or en dashes).
2. `E-02`: Add the synth fields, research `supersedes`, value validations, `lineage` relation projections (`assessment_subject` and `reused_from` with `@r<k>` parent resolution), and synth refinement verdict vocabulary to `agent_workflows/artifact_meta.py`.
3. `E-03`: Add optional `actor` support to `agent_workflows/reviews.py::record_review` and exempt tracked research-assessment-backed refinement events from `meta.review-rounds-drift` in `agent_workflows/meta_cli.py::check_meta` while failing closed on invalid bindings.
4. `E-04`: Add `tests/test_synth_metastore_amendment.py`, run full verification, and commit path-scoped.

```mermaid
erDiagram
    WORKING_SPEC ||--o{ REFINEMENT_EVENT : "records in meta log"
    REFINEMENT_EVENT }o--|| RESEARCH_ASSESSMENT : "review_ref"
    RESEARCH_ASSESSMENT }o--|| WORKING_SPEC : "assessment_subject"
    RESEARCH_CANDIDATE }o--o| RESEARCH_CANDIDATE : "reused_from or supersedes"
```

## Deferred / out of scope (with reason)

- Calling `reviews.record_review` automatically during synth-refine rounds on working specs is assigned to sibling child `32fir-xak20` (Order 08) and `18piz-mus56` (Order 10).
  - Carrier: 32fir-xak20
- Updating `.aw/records/research/README.md` with documentation rows for the new synth research fields is assigned to sibling child `43fuv-pec81` (Order 13).
  - Carrier: 43fuv-pec81

## Scope check

- Over-scope: none. Every declared path is either `45xew-rij49` (explicitly mandated by `R-130`), the three metadata-store runtime modules, or the new test file.
- Under-scope: none.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_metastore_amendment.py tests/test_artifact_meta_registry.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py tests/test_check_meta.py tests/test_reviews_record_walkthrough_new.py tests/test_spec_review_gate_kind.py` (`V-01` through `V-04`).
- `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/meta_cli.py agent_workflows/reviews.py` (`V-04`).
- Bare `python3 -m pytest`, `aw specs check .aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`, `aw check meta`, and `aw sanitize --agent` (`V-01`, `V-04`).

## Spec / documentation sync

- Implements specification `37jip-mej96` requirements `R-130` and `R-131` and amends implemented specification `45xew-rij49` Sections 4.1a, 4.2c, and 4.6 as authorized by `37jip-mej96 R-130`.

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- .aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` and `aw specs check .aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` confirming Sections 4.1a, 4.2c, and 4.6 document all seven fields, `assessment_subject`, `reused_from`, research `supersedes`, the synth refinement verdict vocabulary, and the round-count exemption with zero new `spec.prose-dash` or other findings.
  - Observed evidence:
    ```diff
    diff --git a/.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md b/.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md
    index d0089d149..74d085f55 100644
    --- a/.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md
    +++ b/.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md
    @@ -492,6 +492,11 @@ K3. An iterative refinement pipeline writes `refinement` events. The `verdict` o
        least the two `60tad-deg11` values. A `refinement` event NEVER has `readiness`. A `refinement` event
        alone never satisfies the transition authority for `->reviewed` (4.4). A subject can have any
        number of refinement rounds. The round number orders rounds within one review file, and `seq` orders all events for the subject.
    +   AMENDED 2026-12-22 (spec `37jip-mej96` `R-130` and `R-131`, plan `32wis-suh39`): the closed
    +   `refinement` verdict vocabulary adds the `aw synth` refinement loop outcomes `converged`,
    +   `accepted`, `capped-unverified`, `capped-open`, `oscillating`, `failed`, and `skipped` alongside
    +   the existing legacy refinement verdicts. A `refinement` event must not carry `readiness` and
    +   never satisfies gate-review attestation for `->reviewed`.
     @@ -521,6 +526,14 @@ K4. How each event is matched to its review file (`review_ref`):
        mismatched or omitted `--review-ref` before writing to the log. An orphaned historical binding
        may be corrected append-only by appending `op: review_rebind` through confirmed `aw meta repair
        <id6> --apply --confirm` without modifying any prior log line.
    +   AMENDED 2026-12-22 (spec `37jip-mej96` `R-130` and `R-131`, plan `32wis-suh39`): an `op: review`
    +   event with `review_kind: refinement` may name a tracked `research` record whose `research_kind`
    +   is `assessment` by its canonical `id6` as `review_ref`. Such an event must not carry `readiness`,
    +   and the Section 4.6 review-file round-count rule skips it because that rule applies only to
    +   events bound to review files under `reviews/`. Gate review events (even if `review_ref` names an
    +   assessment `id6`), review-file-backed refinement events under `reviews/`, and refinement events
    +   whose `review_ref` is missing, dangling, or names a non-assessment record remain checked by
    +   Section 4.6.
    @@ -895,11 +908,16 @@ registry must also include:
     | `plan_role` legacy values | plans | `Kind` | Values other than `child` and `orchestrator` (2 at r18: `different-approach`, `tool-defect`) and an absent `Kind` (102 plans) are kept as migrated values under 4.2a; the census lists them; an absent role uses the orchestrator rule of `ipd_lifecycle.retire_orchestrator` (no `plan_role` and `order` 0; spec `95mon-hep29`). |
    +| `run_kind` (`spec`, `research`), `run_role` (`brief`, `candidate`, `imported-candidate`, `assessment`, `reconciliation`, `final`), `participant`, `identity_class` (`confirmed`, `echoed`, `unobservable`, `mismatch`, `unknown`), `isolation` (`enforced`, `instruction-only`) | research | spec `37jip-mej96` (`R-130`, Sections 6.10 and 6.11), plan `32wis-suh39` | Amended 2026-12-22. Generic registry fields on `research` records written through owner verbs. `run_kind`, `run_role`, `identity_class`, and `isolation` are closed enums validated by `artifact_meta.validate_event`; `participant` is a string. |
    +| `revision`, `assurance` (`quick`, `thorough`) | research, specs | spec `37jip-mej96` (`R-130`, Sections 6.10 and 6.11), plan `32wis-suh39` | Amended 2026-12-22. Generic registry fields on `research` and `spec` records. `revision` is a non-negative integer (not boolean); `assurance` is a closed enum validated by `artifact_meta.validate_event`. |
    +| `assessment_subject`, `reused_from` (`<id6>@r<k>`), `supersedes` (on `research`) | research | spec `37jip-mej96` (`R-130`, Sections 6.10 and 6.11), plan `32wis-suh39` | Amended 2026-12-22. Generic registry fields and `lineage` relations on `research` records. `assessment_subject` and `supersedes` are canonical artifact ID references (`artifact_core.is_valid_artifact_id`). `reused_from` accepts `<valid-artifact-id>@r<non-negative-int>`; `lineage` preserves the full `<id6>@r<k>` string in `parent_raw` and resolves `parent_id6` by stripping the trailing `@r<k>` suffix. |
    @@ -1272,7 +1290,7 @@ column for each registry field of that type, generated from the registry.
    -| `lineage` | (`child_id6`, `relation`, `parent_raw`) PK, `parent_id6` | `relation` is `from_backlog`, `from_spec`, `from_plan` or `supersedes`. These are individual artifact-origin links. Explicit `graduated-to` Set declarations remain separate in `graduation_targets`; reversing lineage does not replace them (OQ-15). |
    +| `lineage` | (`child_id6`, `relation`, `parent_raw`) PK, `parent_id6` | `relation` is `from_backlog`, `from_spec`, `from_plan`, `supersedes` (including `research` records per the 2026-12-22 amendment, spec `37jip-mej96` `R-130`), `assessment_subject`, or `reused_from`. For `reused_from`, `parent_raw` preserves `<id6>@r<k>` and `parent_id6` resolves `<id6>` by stripping the trailing `@r<k>` suffix. These are individual artifact-origin links. Explicit `graduated-to` Set declarations remain separate in `graduation_targets`; reversing lineage does not replace them (OQ-15). |
    @@ -1347,7 +1365,7 @@ and `aw meta repair --apply` can repair each one.
    -| Review rounds | 4.1a | Every `## Round <n>` has exactly one matching `review` event for the stable file binding, and every such event has a matching round. Missing, duplicate or different round numbers fail even when the counts match (4.1a K4). Amended 2026-12-21 (backlog `56buf-zut96`, plan `92gum-yiz22`): `aw check meta` reads effective replayed bindings from the SQLite `reviews` table (`source_path = ''`), and `aw meta repair <id6> --apply --confirm` appends `review_rebind` when an orphaned logged binding has exactly one eligible candidate review file (failing closed on 0 or >1 candidates). |
    +| Review rounds | 4.1a | Every `## Round <n>` has exactly one matching `review` event for the stable file binding, and every such event has a matching round. Missing, duplicate or different round numbers fail even when the counts match (4.1a K4). Amended 2026-12-21 (backlog `56buf-zut96`, plan `92gum-yiz22`): `aw check meta` reads effective replayed bindings from the SQLite `reviews` table (`source_path = ''`), and `aw meta repair <id6> --apply --confirm` appends `review_rebind` when an orphaned logged binding has exactly one eligible candidate review file (failing closed on 0 or >1 candidates). Amended 2026-12-22 (spec `37jip-mej96` `R-130` and `R-131`, plan `32wis-suh39`): this review-file round-count rule applies only to `op: review` events bound to files under `reviews/` and skips an `op: review` event when `review_kind` is `refinement` and `review_ref` names a tracked `research` record whose `research_kind` is `assessment`. Gate review events (even if `review_ref` names an assessment `id6`), review-file-backed refinement events under `reviews/`, and refinement events with a missing, dangling, or non-assessment `review_ref` remain checked and fail closed with `meta.review-rounds-drift`. |
    @@ -1538,7 +1556,7 @@ erDiagram
    -        text relation PK "from_backlog, from_spec, from_plan or supersedes."
    +        text relation PK "from_backlog, from_spec, from_plan, supersedes, assessment_subject, or reused_from."
    ```
    ```text
    $ aw specs check .aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md
    .aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md: spec.prose-dash: line 104, col 727: prose contains em dash (U+2014) (spec 26suj-qic41 R-07)
    .aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md: spec.prose-dash: line 104, col 822: prose contains em dash (U+2014) (spec 26suj-qic41 R-07)
    aw specs check: 1 specs checked. (exit 0; zero new findings beyond the two pre-existing line-104 notes)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_metastore_amendment.py` and `tests/test_artifact_meta_registry.py` confirming all seven synth fields (`run_kind`, `run_role`, `participant`, `revision`, `identity_class`, `isolation`, `assurance`), research `supersedes`, both new lineage relations (`assessment_subject`, `reused_from` with `parent_raw="<id6>@r<k>"` and `parent_id6="<id6>"` in the `lineage` table), and all seven synth refinement verdicts validate and round-trip through `artifact_meta`, and malformed field values are refused.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v -n auto tests/test_synth_metastore_amendment.py tests/test_artifact_meta_registry.py
    PASSED tests/test_synth_metastore_amendment.py::test_synth_fields_and_lineage_round_trip_through_cache_rebuild
    PASSED tests/test_synth_metastore_amendment.py::test_synth_field_validation_accepts_every_allowed_enum_and_valid_formats
    PASSED tests/test_synth_metastore_amendment.py::test_synth_field_validation_refuses_malformed_values[...] (25 parametrized refusal cases)
    PASSED tests/test_synth_metastore_amendment.py::test_record_review_supports_synth_verdicts_custom_actor_and_refusals
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 67 passed in 2.10s ============================== (exit 0)
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_synth_metastore_amendment.py`, `tests/test_check_meta.py`, and `tests/test_spec_review_gate_kind.py` proving a refinement round on a working spec writes one `op: review` event with `review_kind: refinement`, no `readiness`, custom `actor`, and `review_ref` naming a tracked research `assessment` `id6`; `aw check meta` reports zero round-count defects for it while flagging dangling, non-assessment, and gate-kind assessment bindings as `meta.review-rounds-drift`; and `aw specs set reviewed <id6>` is refused when no gate review exists (`37jip-mej96 AC-106`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v -n auto tests/test_synth_metastore_amendment.py tests/test_check_meta.py tests/test_spec_review_gate_kind.py
    PASSED tests/test_synth_metastore_amendment.py::test_record_review_supports_synth_verdicts_custom_actor_and_refusals
    PASSED tests/test_synth_metastore_amendment.py::test_check_meta_exempts_assessment_backed_refinement_events_across_shelves
    PASSED tests/test_synth_metastore_amendment.py::test_check_meta_fails_closed_on_invalid_refinement_and_gate_bindings
    PASSED tests/test_synth_metastore_amendment.py::test_spec_set_reviewed_refused_with_only_assessment_backed_refinement_events
    PASSED tests/test_spec_review_gate_kind.py::test_refinement_only_spec_is_refused_reviewed_by_the_flag_spelling
    PASSED tests/test_spec_review_gate_kind.py::test_refinement_only_spec_is_refused_reviewed_by_the_positional_spelling
    PASSED tests/test_check_meta.py::test_drift_review_rounds
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 58 passed in 2.52s ============================== (exit 0)
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste final summary lines of the targeted pytest run, `python3 -m mypy`, bare `python3 -m pytest`, `aw check meta`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 32wis-suh39`.
  - Observed evidence:
    ```text
    Targeted pytest: 176 passed in 3.87s (exit 0)
    python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/meta_cli.py agent_workflows/reviews.py: Success: no issues found in 3 source files (exit 0)
    Bare python3 -m pytest: 3886 passed, 1 skipped, 7 warnings in 29.89s (exit 0)
    aw check meta: 0 metadata drift findings across 4142 record(s) (exit 0)
    aw sanitize --agent: {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12519,"findings":0,"evidence":["leak-scan"],"next":null}
    git diff --cached --name-only (verified empty prior to path-scoped `aw commit 32wis-suh39 -- <6 declared scope paths>`):
    .aw/records/plans/pending/20261219-awsynth-03-32wis-suh39-amend-metadata-store-spec-45xew-rij49-and-registry-for-synth.ipd.md
    .aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md
    agent_workflows/artifact_meta.py
    agent_workflows/meta_cli.py
    agent_workflows/reviews.py
    tests/test_synth_metastore_amendment.py
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`). Scope fence (declared `scope_paths`, inspect with `aw show 32wis-suh39`): `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`, `agent_workflows/artifact_meta.py`, `agent_workflows/meta_cli.py`, `agent_workflows/reviews.py`, `tests/test_synth_metastore_amendment.py`, plus this plan; justify any out-of-scope edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` on `aw ipd finalize`. This plan has no prerequisite plans and no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 32wis-suh39 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 32wis-suh39 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.
