---
id: 71cer-pic18
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/71cer-pic18.jsonl; use `aw show 71cer-pic18`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Implement alternative syntheses, blind selection, matrix candidate-level provenance, engine, and finalize

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement end-to-end multi-synthesizer execution, blind selector dispatch, maintainer `aw synth decide` selection, candidate-level matrix provenance for unselected syntheses, engine stage-machine recovery, and finalization provenance in `agent_workflows/synth_synthesis.py`, `agent_workflows/synth_engine.py`, and `agent_workflows/synth_finalize.py` for backlog item `12sej-sef30`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Multi-synthesizer execution, selection, engine, and finalize

- [ ] E-01 Implement alternative synthesis execution, blind selector dispatch, and deterministic candidate-level matrix attachment in `agent_workflows/synth_synthesis.py`:
  1. Add `AlternativeSynthesis`, `SelectionDecision`, and `MultiSynthesisResult` dataclasses.
  2. Add `run_alternative_syntheses(...)`: executes one independent synthesis dispatch per named synthesizer (bounded by `concurrency`, reusing `agent_workflows/synth_synthesis.py::assign_blind_labels`, `build_blind_input_packet`, `verify_blind_input_directory`, and `validate_synthesis_provenance` against the same blind-labeled candidate + optional incumbent sources so no synthesizer sees another synthesizer's output). Publishes each validated alternative synthesis as a tracked `source-draft` research record with `run_role="alternative-synthesis"`, `participant=<label>`, and the synthesizer's D177 `ace`/`model` facets, stores its revision-0 body in `<C>/revisions/<alt-id6>-r00.md`, and archives its draft matrix in `<C>/alternatives/<alt-id6>-matrix.json` and `<C>/alternatives/<alt-id6>-matrix.md` without publishing competing `reconciliation-report` records. Supports skipping already-published alternatives on resume by passing `existing_alternatives`.
  3. Add `run_synthesis_selector(...)`: assigns run-seeded blind labels (`S-A`, `S-B`, ...) to the alternative syntheses, writes the private map only to `<run_dir>/selector-label-map.json`, scrubs synthesizer labels, ACE names, model tokens, model IDs, and filenames from the selector input directory (verified via `verify_blind_input_directory`), enforces unsplit context budget (`context-overflow`, `R-54`), dispatches `select-synthesis` to the resolved selector participant, validates the chosen blind label (or `selected: null` with `needs: "maintainer"`) and verifies every verbatim quote in `unselected_notes` (at most 200 normalized characters present in the cited unselected alternative body, retrying as `provenance-invalid` on mismatch), and publishes the selector's rationale as a tracked `assessment` research record carrying the selector's D177 facets.
  4. Add `attach_unselected_syntheses_to_matrix(...)`: deterministically appends one candidate-level source row per unselected alternative synthesis to the selected synthesis's restored matrix (`origin: "alternative-synthesis"`, `sources: [{"ref": "<alt-id6>@r0#<anchor>", "quote": "<verbatim <= 200-char quote from unselected synthesis>"}]`, `relation: "conflict"`, `disposition: "rejected"`, `target: null`, `rationale: "<selector or maintainer rationale>"`), and extends `agent_workflows/synth_synthesis.py::render_matrix_markdown` to render an `## Alternative syntheses (candidate-level sources)` table listing the selected synthesis and each unselected synthesis (`id6`, synthesizer `ace`/`model_token`/`identity_class`/`isolation`, role `selected` vs `unselected (candidate-level source)`). Never merges unselected synthesis text into the selected synthesis document body and never assigns `adopted` or `adapted` to an unselected synthesis row (`R-44`, backlog `12sej-sef30`).
  - Depends on: none
  - Expected outcome: `run_alternative_syntheses`, `run_synthesis_selector`, and `attach_unselected_syntheses_to_matrix` produce blind-isolated alternative syntheses, enforce blind selector provenance and quote verification, publish one authoritative `reconciliation-report` matrix with unselected syntheses attached strictly as candidate-level sources, and leave the selected body untouched by unselected text.
  - Execution state: pending

- [ ] E-02 Integrate multi-synthesizer selection into `agent_workflows/synth_engine.py`:
  1. Add `"synthesis-selection-needed"` to `agent_workflows/synth_engine.py::WAITING_REASONS` (`hard_block_rule="when-no-working-doc"`, `refusal_code="selection-pending"`, `required_resume_flag=None`, `can_continue_in_same_run=True`) and update `agent_workflows/synth_engine.py::build_next_actions` to emit exact `aw synth decide <run> selection --choose <alt-id6|label> --message <text> --by-human` commands listing available alternatives.
  2. In `agent_workflows/synth_engine.py::_execute_stage_machine`, when `len(synthesizers) >= 2` and `len(sources) >= 2`:
     - Run `run_alternative_syntheses` (reusing already-published alternatives on resume). If all synthesizers fail, stop with `waiting-for-human` (`stage-failed`); if one synthesizer fails and `>= 2` survive, record reduced-synthesizer warning and proceed (or pause in `reduced-participation` when `not allow_reduced`); if exactly one alternative survives and `allow_reduced` / `continue_reduced` is active, select that survivor directly and skip selection.
     - Run selection when not yet decided: if `selection_mode == "auto"` and `roles.select` is resolved (and `gates != "each"`), run `run_synthesis_selector`; if it returns `selected is None` (`needs: "maintainer"`), pause in `waiting-for-human` (`synthesis-selection-needed`) recording the selector recommendation if present. If `selection_mode == "human"`, `roles.select is None`, or `gates == "each"`, pause in `waiting-for-human` (`synthesis-selection-needed`) listing each alternative `id6` and label.
     - Once exactly one alternative is selected (by selector dispatch or maintainer `run_decide`), attach every unselected alternative synthesis via `attach_unselected_syntheses_to_matrix`, publish the single authoritative `reconciliation-report` matrix (`.reconciliation.`), create (or revise in place on redo) the working `spec` or research `findings` record strictly from the selected synthesis's body (plus research post-reconciliation ledger merge and citation checks for `kind == "research"`), record the selected synthesis's `conflicts`, and continue into `decision-wait`, `synth-refine`, `verify`, and `ready-to-finalize`.
  3. Extend `agent_workflows/synth_engine.py::run_decide` to accept `target_id == "selection"` with `--choose <alt-id6|participant-label|S-A|recommendation> --message <text> --by-human`: require `--by-human` and non-empty `--message`, validate that the run has pending alternative syntheses and is not already selected (else exit 2 `selection-not-pending` or `selection-already-decided`), resolve `--choose` unambiguously against alternative `id6`s, synthesizer labels, blind labels, or selector `recommendation` (else exit 2 `unknown-option`), append a `human-decision` event (`kind: "synthesis-selection"`), persist `<C>/decisions.json`, and record the selection in `run.json` so `aw synth resume <run> --apply` promotes the chosen synthesis and proceeds.
  4. Update `agent_workflows/synth_engine.py::run_resume` (fail closed with `selection-pending` if resuming `synthesis-selection-needed` before `decide`), `run_reject` (rejecting an alternative synthesis before selection or rejecting the working doc before synth-refine follows `R-44` redo caps and archives rejected records without deletion), `run_cancel` (archives published alternative syntheses with outcome `rejected`), `run_preview`/`run_start`/`run_import_candidates` (accept and forward `selection_mode` alongside `synthesizers`), and `format_explicit_start_command` (emit `--synthesizers`, `--role select=<label>`, and `--selection-mode` when non-default).
  - Depends on: E-01
  - Expected outcome: Both automatic selector dispatch and maintainer `aw synth decide <run> selection` complete spec and research runs cleanly, preserve crash-safe resume across interruptions, and enforce all `WAITING_REASONS` refusal codes.
  - Execution state: pending

- [ ] E-03 Update `agent_workflows/synth_finalize.py` for alternative syntheses and selector assessments:
  1. In `agent_workflows/synth_finalize.py::_classify_run_research_records`, classify `run_role == "alternative-synthesis"` records: for spec runs, assign `outcome: "adopted"` and `consumed_by: [working_doc_id6]` to the selected alternative synthesis, and `outcome: "informational"` and `consumed_by: [working_doc_id6]` to each unselected alternative synthesis (candidate-level source in the selected matrix); for research runs, assign `outcome: "informational"` and empty `consumed_by` (`R-66`). Classify the selector `assessment` record as `adopted` (spec) or `informational` (research). Promote all non-rejected records to `reference/YYYYMM/` and delete zero records (`R-68`).
  2. In `agent_workflows/synth_finalize.py::evaluate_r64`, verify `cond_a_synthesized_multi_candidate` and `cond_b_distinct_models` count only original candidates (`run_role in ("candidate", "imported-candidate")`), never inflating distinct-model counts with `alternative-synthesis` records.
  3. In `agent_workflows/synth_finalize.py::render_synthesis_provenance`, render an **Alternative syntheses and selection** block naming each alternative synthesis `id6`, synthesizer `ace`/`model_token`/`identity_class`/`isolation`, selection status (`selected` versus `unselected (candidate-level source for matrix only)`), selector mode (`selector dispatch (<label>, <ace>/<model_token>, <identity_class>, <isolation>)` or `maintainer (aw synth decide)`), and selector assessment `id6` when present.
  - Depends on: E-02
  - Expected outcome: Finalize promotes selected and unselected alternative syntheses and selector assessments cleanly through the idempotent publication journal, renders complete multi-synthesizer provenance in `## Synthesis provenance`, and keeps `R-64` distinct-model counting accurate.
  - Execution state: pending

- [ ] E-04 Add comprehensive behavioral tests across `tests/test_synth_loops_and_synthesis.py`, `tests/test_synth_engine_spec.py`, `tests/test_synth_engine_recovery_and_gates.py` (including adding `"synthesis-selection-needed"` to the `WAITING_REASONS` parity test), and `tests/test_synth_finalize.py`, then run mypy and bare `python3 -m pytest`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All four test modules, mypy on the three modified modules, and bare `python3 -m pytest` pass with zero failures.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/synth_synthesis.py::run_synthesis` already implements blind label scrubbing (`scrub_blind_body`, `verify_blind_input_directory`), provenance validation (`validate_synthesis_provenance`), and matrix publishing (`publish_reconciliation_matrix`); multi-synthesizer execution reuses those helpers directly so single-synthesizer and multi-synthesizer provenance rules cannot diverge.
- `agent_workflows/synth_engine.py::WAITING_REASONS` is the single source of truth consumed by `run_resume`, `build_next_actions`, and `agent_workflows/synth_finalize.py` hard-block validation; `tests/test_synth_engine_recovery_and_gates.py` asserts exact equality between `WAITING_REASONS.keys()` and its expected reasons map.
- `agent_workflows/synth_finalize.py::_build_journal_steps` drives every owner-verb transition idempotently from `_classify_run_research_records`, so classifying `alternative-synthesis` records there automatically inherits crash-safe journal replay (`R-63a`).

```mermaid
stateDiagram-v2
    [*] --> CandidateBarrier: Candidates generated and refined
    CandidateBarrier --> AltSynth: --synthesizers a,b (K >= 2)
    AltSynth --> SelectorDispatch: selection_mode == auto and roles.select set
    AltSynth --> SelectionWait: selection_mode == human or no non-synth selector or gates == each
    SelectorDispatch --> Selected: Selector chooses one blind label (S-A or S-B)
    SelectorDispatch --> SelectionWait: Selector escalates (selected: null, needs: maintainer)
    SelectionWait --> Selected: Maintainer runs aw synth decide <run> selection --choose ... --by-human + resume
    Selected --> MatrixAndWorking: Attach unselected as candidate-level source row in selected matrix; create working doc from selected body only
    MatrixAndWorking --> DecisionWait: Selected synthesis has needs: maintainer conflicts?
    DecisionWait --> SynthRefine: Conflicts decided or deferred
    MatrixAndWorking --> SynthRefine: No maintainer conflicts
    SynthRefine --> Verify: thorough mode
    SynthRefine --> ReadyToFinalize: quick mode
    Verify --> ReadyToFinalize
```

## Findings

- Storing each alternative synthesis's draft matrix in `<C>/alternatives/<alt-id6>-matrix.{json,md}` and publishing only ONE `reconciliation-report` record after selection avoids polluting `research_index.derive_pipeline_positions` (`R-97`) with competing reconciliation reports and keeps `matrix_id6` unambiguous.
- Enforcing `disposition: "rejected"` and `target: null` on every unselected alternative synthesis row in `attach_unselected_syntheses_to_matrix` makes the backlog invariant ("serves as a candidate-level source only for the matrix of the selected synthesis") machine-verifiable in both `matrix.json` and `matrix.md`.

## Proposed changes (ordered, validatable)

1. Implement `run_alternative_syntheses`, `run_synthesis_selector`, and `attach_unselected_syntheses_to_matrix` in `agent_workflows/synth_synthesis.py` (`E-01`).
2. Add `synthesis-selection-needed` to `WAITING_REASONS`, wire multi-synthesizer stage execution, `run_decide` (`selection`), `run_resume`, `run_reject`, `run_cancel`, and `format_explicit_start_command` in `agent_workflows/synth_engine.py` (`E-02`).
3. Update `_classify_run_research_records`, `evaluate_r64`, and `render_synthesis_provenance` in `agent_workflows/synth_finalize.py` (`E-03`).
4. Add unit and integration tests across the four test files and run pytest and mypy (`E-04`).

## Deferred / out of scope (with reason)

- CLI flag wiring (`--selection-mode`, updated `--synthesizers` help, `synth_cli.py` forwarding and error hints), `docs/synth.md`, `.aw/records/research/README.md`, and CLI/E2E tests belong to child `20pox-cox59`.
  - Carrier: 20pox-cox59

## Scope check

- Over-scope: none. Scoped strictly to 3 production modules (`synth_synthesis.py`, `synth_engine.py`, `synth_finalize.py`) and 4 corresponding test modules.
- Under-scope: none for this slice.

## Required tests / validation

- `python3 -m pytest -o addopts="" tests/test_synth_loops_and_synthesis.py tests/test_synth_engine_spec.py tests/test_synth_engine_recovery_and_gates.py tests/test_synth_finalize.py`
- `python3 -m mypy agent_workflows/synth_synthesis.py agent_workflows/synth_engine.py agent_workflows/synth_finalize.py`
- Bare `python3 -m pytest` (core merge gate)

## Spec / documentation sync

User-facing and operator documentation updates (`docs/synth.md`, `.aw/records/research/README.md`) are owned by child `20pox-cox59`.

## Open questions

No open questions. Every stage transition, blind-label scrubbing rule, matrix row schema, `decide` validation rule, and finalization classification rule is specified in `E-01` through `E-03`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: pasted `python3 -m pytest -o addopts="" tests/test_synth_loops_and_synthesis.py` output confirming `run_alternative_syntheses` produces one independent blind-labeled alternative per named synthesizer (`run_role == "alternative-synthesis"`), `run_synthesis_selector` scrubs all synthesizer identities from the selector input directory and verifies quotes in `unselected_notes`, and `attach_unselected_syntheses_to_matrix` records each unselected synthesis strictly as a `disposition: "rejected"`, `target: null` candidate-level source row in the selected synthesis's matrix without altering the selected body.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: pasted `python3 -m pytest -o addopts="" tests/test_synth_engine_spec.py tests/test_synth_engine_recovery_and_gates.py` output confirming: (a) automatic selector dispatch selects one alternative and completes both spec and research runs; (b) `selection_mode == "human"`, all-synthesizer roster default, `--gates each`, and selector `needs: "maintainer"` escalation each pause in `waiting-for-human` (`synthesis-selection-needed`); (c) `run_resume` refuses with `selection-pending` before `run_decide`; (d) `run_decide(..., "selection", choose=..., by_human=True)` resolves selection and `run_resume` promotes the chosen synthesis; (e) interruption after 1 of 2 alternative syntheses recovers without redispatching the published alternative; and (f) `WAITING_REASONS` includes `synthesis-selection-needed`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: pasted `python3 -m pytest -o addopts="" tests/test_synth_finalize.py` output confirming finalize promotes selected (`adopted` in spec runs) and unselected (`informational` with `consumed-by` in spec runs, empty `consumed-by` in research runs) alternative syntheses plus selector assessments to `reference/YYYYMM/`, deletes zero records, renders multi-synthesizer and selector lineage in `## Synthesis provenance`, and does not inflate `R-64` distinct-model counts with alternative syntheses.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: pasted output from `python3 -m mypy agent_workflows/synth_synthesis.py agent_workflows/synth_engine.py agent_workflows/synth_finalize.py` and bare `python3 -m pytest` (including the `N passed` summary line).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. Open questions: none open.
2. Scope fence: restrict edits to the declared `Scope-Paths` (`agent_workflows/synth_synthesis.py`, `agent_workflows/synth_engine.py`, `agent_workflows/synth_finalize.py`, `tests/test_synth_loops_and_synthesis.py`, `tests/test_synth_engine_spec.py`, `tests/test_synth_engine_recovery_and_gates.py`, and `tests/test_synth_finalize.py`). Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. Honesty rule: run every command listed in `V-01` through `V-04` and paste actual runner output; never claim un-run tests passed.
4. Commits: commit only this plan's changed files path-scoped through `aw commit 71cer-pic18 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Lifecycle transition: on completion, run `aw ipd finalize 71cer-pic18 --actor <agent/model> --message "<summary>" --apply`.
