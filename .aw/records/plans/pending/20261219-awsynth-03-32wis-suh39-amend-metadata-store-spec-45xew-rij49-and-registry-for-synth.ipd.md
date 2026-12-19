---
id: 32wis-suh39
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/32wis-suh39.jsonl; use `aw show 32wis-suh39`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Amend metadata store spec 45xew-rij49 and registry for synth fields, relations, and refinement review events

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Amend the implemented Artifact Metadata Store specification (`45xew-rij49`) and its runtime implementation (`artifact_meta.py`, `meta_cli.py`, and `reviews.py`) so the metadata registry supports `aw synth` fields, relations, refinement loop verdicts, and assessment-backed refinement review events without triggering review-file round-count drift or satisfying gate-review attestation.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Amend specification `45xew-rij49`

- [ ] E-01 Amend `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` Sections 4.1a, 4.2c, and 4.6 for `aw synth` metadata (`37jip-mej96 R-130`).
  1. Amend Section 4.2c (and the field/relation registry tables) to register the synth fields `run_kind`, `run_role`, `participant`, `revision`, `identity_class`, `isolation`, and `assurance`, and the relations `assessment_subject` and `reused_from`, citing specification `37jip-mej96` (`R-130`).
  2. Amend Section 4.1a (K3) to add the synth refinement loop verdict vocabulary (`converged`, `accepted`, `capped-unverified`, `capped-open`, `oscillating`, `failed`, `skipped`) alongside the existing legacy refinement verdicts.
  3. Amend Section 4.1a (K4) and Section 4.6 to state explicitly that an `op: review` event with `review_kind: refinement` may name a research assessment `id6` as `review_ref`, must not carry `readiness`, and is skipped by the Section 4.6 review-file round-count rule (which applies only to events bound to files under `reviews/`), while gate review events continue referencing review files.
  4. Proofread the amended sections per `.aw/system/workflows/technical-writing/technical-writing.md` without altering any unrelated requirement of `45xew-rij49`.
  - Depends on: none
  - Expected outcome: Specification `45xew-rij49` documents the synth registry fields, `assessment_subject` and `reused_from` relations, synth refinement verdict vocabulary, and assessment-backed refinement review-event round-count exemption.
  - Execution state: pending

### Task group 2: Update `artifact_meta.py` registry and review event validation

- [ ] E-02 Register the synth fields, relations, and refinement verdicts in `agent_workflows/artifact_meta.py` (`37jip-mej96 R-130`).
  1. Add the synth registry fields to `REGISTRY["research"]`:
     - `run_kind` (`closed enum`, `generic`, `frozenset(("spec", "research"))`);
     - `run_role` (`closed enum`, `generic`, `frozenset(("brief", "candidate", "imported-candidate", "assessment", "reconciliation", "final"))`);
     - `participant` (`string`, `generic`);
     - `revision` (`integer`, `generic`);
     - `identity_class` (`closed enum`, `generic`, `frozenset(("confirmed", "echoed", "unobservable", "mismatch", "unknown"))`);
     - `isolation` (`closed enum`, `generic`, `frozenset(("enforced", "instruction-only"))`);
     - `assurance` (`closed enum`, `generic`, `frozenset(("quick", "thorough"))`);
     - `assessment_subject` (`reference`, `generic`);
     - `reused_from` (`string`, `generic`, accepting `<id6>@r<k>`).
  2. Add `revision` (`integer`, `generic`) and `assurance` (`closed enum`, `generic`, `frozenset(("quick", "thorough"))`) to `REGISTRY["spec"]` so working and final specs created by `aw synth` store their revision and assurance through owner verbs.
  3. Extend `REFINEMENT_VERDICTS` in `agent_workflows/artifact_meta.py` to admit the synth loop verdict tokens (`"converged"`, `"accepted"`, `"capped-unverified"`, `"capped-open"`, `"oscillating"`, `"failed"`, `"skipped"`) while keeping the existing two legacy refinement verdicts intact. Keep the invariant that a `review_kind == "refinement"` event must not carry `readiness`.
  4. Register `assessment_subject` and `reused_from` in relation extraction (if `artifact_meta` indexes typed relations into the `relations` table) so `aw show` and graph queries surface them cleanly.
  - Depends on: E-01
  - Expected outcome: `artifact_meta` validates and stores all synth fields, relations, and refinement verdicts without rejecting them as unknown keys or invalid verdicts.
  - Execution state: pending

### Task group 3: Refinement review writer and `aw check meta` round-count rule

- [ ] E-03 Update `agent_workflows/reviews.py` and `agent_workflows/meta_cli.py` to support assessment-backed refinement review events (`37jip-mej96 R-130`, `37jip-mej96 R-131`).
  1. Verify and extend `agent_workflows/reviews.py::record_review` (and its helper `build_review_event`) so callers (including `aw synth`) can append one `op: review` event with `review_kind="refinement"`, a synth refinement `verdict` from `REFINEMENT_VERDICTS`, `readiness=None`, and `review_ref=<assessment-id6>` onto a working spec's metadata log, while refusing `readiness` on refinement events and refusing to record review events on research subjects.
  2. Update the review-round check in `agent_workflows/meta_cli.py` (Section 10, `meta.review-rounds-drift`) so `op: review` events with `review_kind == "refinement"` whose `review_ref` resolves to a tracked research `assessment` record are excluded from `logged_review_rounds` (the file-backed `review_files` round-count comparison), while gate review events and review-file-backed refinement events remain strictly checked.
  3. Confirm that `review_findings.review_attestation_missing` and `aw specs set reviewed <spec-id6>` ignore `review_kind == "refinement"` events and continue to refuse `to-review -> reviewed` when no gate review record exists.
  - Depends on: E-02
  - Expected outcome: A refinement round on a working spec writes an `op: review` event with `review_kind: refinement`, no `readiness`, and `review_ref` naming an assessment `id6`; `aw check meta` reports zero round-count drift; and `aw specs set reviewed <spec-id6>` still refuses without a gate review.
  - Execution state: pending

### Task group 4: Behavioral tests and verification

- [ ] E-04 Add `tests/test_synth_metastore_amendment.py`, run full verification, and commit path-scoped (`37jip-mej96 R-130`, `37jip-mej96 R-131`).
  1. Create `tests/test_synth_metastore_amendment.py` (marked `pytestmark = pytest.mark.core`) proving:
     - every new synth field (`run_kind`, `run_role`, `participant`, `revision`, `identity_class`, `isolation`, `assurance`) and relation (`assessment_subject`, `reused_from`) round-trips cleanly through `artifact_meta` append, cache rebuild, and `read()`;
     - `reviews.record_review` appends an `op: review` event with `review_kind="refinement"`, `verdict="converged"` (and all seven synth verdicts), no `readiness`, and `review_ref=<assessment-id6>` onto a spec log, while rejecting `readiness` on refinement events;
     - `aw check meta` reports zero `meta.review-rounds-drift` defects for assessment-backed refinement events while still catching genuine drift on file-backed gate reviews;
     - `aw specs set reviewed <spec-id6>` refuses when the spec has only assessment-backed refinement events and no gate review file.
  2. Run targeted pytest (`tests/test_synth_metastore_amendment.py`, `tests/test_artifact_meta*.py`, `tests/test_meta_cli*.py`, `tests/test_reviews*.py`), `mypy`, bare `python3 -m pytest`, `aw check meta`, and `aw sanitize --agent`, verify `git diff --cached --name-only`, and commit via `aw commit 32wis-suh39 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: All targeted tests, `aw check meta`, full test suite, type checks, and leak sanitizer pass cleanly, and one path-scoped commit lands.
  - Execution state: pending

## Project conventions discovered (Step 0)

- The Artifact Metadata Store (`45xew-rij49`) cutover is already implemented in this repository (`.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`, `agent_workflows/artifact_meta.py`, `agent_workflows/meta_cli.py`, `agent_workflows/reviews.py`).
- `agent_workflows/artifact_meta.py::REFINEMENT_VERDICTS` currently admits only two legacy strings; `validate_event` already rejects `readiness` on `review_kind == "refinement"`.
- `agent_workflows/meta_cli.py` compares `logged_review_rounds` (built from all `events WHERE op = 'review'`) against `review_files_rows`, which currently flags any `op: review` event whose `review_ref` is not backed by a file in `review_files`.
- `agent_workflows/reviews.py::record_review` is the existing tooled review event writer (`aw meta log-review`).

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `artifact_meta.py::REGISTRY` and `REFINEMENT_VERDICTS` | Neither the seven synth registry fields nor the two synth relations nor the seven synth loop verdicts are registered yet. |
| F-02 | `meta_cli.py` review-rounds check (`meta.review-rounds-drift`) | Every `op: review` event is currently matched against `review_files`, so an assessment-backed refinement event (`review_ref=<assessment-id6>`) would trigger false `meta.review-rounds-drift` until exempted per `R-130`. |
| F-03 | `37jip-mej96` `R-130` | `R-130` explicitly requires listing `45xew-rij49` in this plan's `Scope-Paths` and amending it alongside the runtime registry. |

## Proposed changes (ordered, validatable)

1. `E-01`: Amend `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` Sections 4.1a, 4.2c, and 4.6.
2. `E-02`: Add the synth fields, relations, and refinement verdict vocabulary to `agent_workflows/artifact_meta.py`.
3. `E-03`: Enable assessment-backed refinement events in `agent_workflows/reviews.py` and exempt them from review-file round-count drift in `agent_workflows/meta_cli.py`.
4. `E-04`: Add `tests/test_synth_metastore_amendment.py`, run full verification, and commit path-scoped.

```mermaid
erDiagram
    WORKING_SPEC ||--o{ REFINEMENT_EVENT : "records in meta log"
    REFINEMENT_EVENT }o--|| RESEARCH_ASSESSMENT : "review_ref"
    RESEARCH_ASSESSMENT }o--|| WORKING_SPEC : "assessment_subject"
    RESEARCH_CANDIDATE }o--o| RESEARCH_CANDIDATE : "reused_from"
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

- `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_metastore_amendment.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py` (`V-01` through `V-04`).
- `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/meta_cli.py agent_workflows/reviews.py` (`V-04`).
- Bare `python3 -m pytest`, `aw check meta`, and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Implements specification `37jip-mej96` requirements `R-130` and `R-131` and amends implemented specification `45xew-rij49` Sections 4.1a, 4.2c, and 4.6 as authorized by `37jip-mej96 R-130`.

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff -- .aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` and `aw specs check .aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` confirming Sections 4.1a, 4.2c, and 4.6 document all seven fields, both relations, the synth refinement verdict vocabulary, and the round-count exemption.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_metastore_amendment.py` confirming all seven synth fields (`run_kind`, `run_role`, `participant`, `revision`, `identity_class`, `isolation`, `assurance`), both relations (`assessment_subject`, `reused_from`), and all seven synth refinement verdicts validate and round-trip through `artifact_meta`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_synth_metastore_amendment.py` proving a refinement round on a working spec writes one `op: review` event with `review_kind: refinement`, no `readiness`, and `review_ref` naming a research assessment `id6`; `aw check meta` reports zero round-count defects for it; and `aw specs set reviewed <id6>` is refused when no gate review exists (`37jip-mej96 AC-106`).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste final summary lines of the targeted pytest run, `python3 -m mypy`, bare `python3 -m pytest`, `aw check meta`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 32wis-suh39`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`). Scope fence (declared `scope_paths`, inspect with `aw show 32wis-suh39`): `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`, `agent_workflows/artifact_meta.py`, `agent_workflows/meta_cli.py`, `agent_workflows/reviews.py`, `tests/test_synth_metastore_amendment.py`, plus this plan; do not expand scope casually. This plan has no prerequisite plans and no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 32wis-suh39 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 32wis-suh39 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.
