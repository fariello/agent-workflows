---
id: 71cer-pic18
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/71cer-pic18.jsonl; use `aw show 71cer-pic18`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Implement alternative syntheses, blind selection, matrix candidate-level provenance, engine, and finalize

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement end-to-end multi-synthesizer execution, blind selector dispatch, maintainer `aw synth decide` selection, candidate-level matrix provenance for unselected syntheses, engine stage-machine recovery and configuration plumbing, and finalization provenance in `agent_workflows/synth_synthesis.py`, `agent_workflows/synth_engine.py`, and `agent_workflows/synth_finalize.py` for backlog item `12sej-sef30` (post-release-1 multi-synthesizer selection moved from specification `37jip-mej96` `R-45`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Multi-synthesizer execution, selection, engine, and finalize

- [ ] E-01 Implement alternative synthesis execution, blind selector dispatch, and deterministic candidate-level matrix attachment in `agent_workflows/synth_synthesis.py`:
  1. Add `AlternativeSynthesis`, `SelectionDecision`, and `MultiSynthesisResult` dataclasses plus `POST_SELECTION_MATRIX_ORIGINS` (extending `MATRIX_ORIGINS` with `"alternative-synthesis"` strictly for post-selection attachment, while keeping `validate_synthesis_provenance` restricted to `MATRIX_ORIGINS = {"candidate", "incumbent", "new"}` on raw synthesizer output).
  2. Add `run_alternative_syntheses(...)`: assigns the run-seeded candidate `BlindLabelMap` once (writing `<run_dir>/blind-label-map.json`), builds a single verified blind input packet directory (`assign_blind_labels`, `build_blind_input_packet`, `verify_blind_input_directory`) over the blind-labeled candidate and optional incumbent sources so no synthesizer sees another synthesizer's output, pre-allocates sequential `dispatch_id`s before concurrent worker launch, and executes one independent synthesis dispatch per named synthesizer bounded by `concurrency` (reusing `validate_synthesis_provenance`, `dispatch_counter`, `wall_clock`, and `interrupt_controller`). Publishes each validated alternative synthesis via `agent_workflows/synth_state.py::publish_research_record` as a tracked `source-draft` research record with `run_role="alternative-synthesis"`, `participant=<label>`, and the synthesizer's `DECISIONS.md` `D177` Agent Coding Environment (ACE) and model facets (which automatically writes revision 0 to `<C>/revisions/<alt-id6>-r00.md`, where `<C>` is the brief companion directory), archives its draft matrix in `<C>/alternatives/<alt-id6>-matrix.json` (storing `id6`, `participant`, `dispatch_id`, `ace`, `model_token`, `identity_class`, `isolation`, `restored_matrix`, `coverage`, `conflicts`, `maintainer_conflicts`, `same_model_warnings`, and `model_diversity` so cross-process `decide` and crash `resume` reconstruct state from disk without redispatch) and `<C>/alternatives/<alt-id6>-matrix.md` without publishing competing `reconciliation-report` records, invokes an optional `on_alternative_published` callback immediately after each alternative publishes for incremental persistence, and skips already-published alternatives on resume when passed `existing_alternatives`.
  3. Add `run_synthesis_selector(...)`: assigns run-seeded blind labels (`S-A`, `S-B`, ...) to the alternative syntheses, writes the private map only to `<run_dir>/selector-label-map.json`, constructs `SynthesisSource` wrappers for every alternative synthesis (carrying its `doc_id6`, `participant_label`, `ace`, `model_token`, `model_id`, and `filename`), scrubs all synthesizer labels, ACE names, model tokens, model IDs, alternative `id6`s, and filenames from the selector input directory (verified via `verify_blind_input_directory` against those wrappers plus `all_participants`), enforces the unsplit context budget (`context-overflow`, `37jip-mej96` `R-54`), supplies worktree-relative `staged_input_paths` (`brief`, `obligations`, `alternatives`) under `.aw/state/synth-inputs/<dispatch_id>/` when the selector runner is `agy` (`37jip-mej96` `R-83`), dispatches `select-synthesis` to the resolved selector participant, validates via `post_outcome_validator` that the chosen blind label is valid (or `selected: null` with `needs: "maintainer"`) and that every `unselected_notes` entry names a known *unselected* blind label, has a valid `anchor` in `extract_markdown_anchors(alt.body)` when non-null, and has a verbatim `quote` (`<= 200` whitespace-normalized characters via `normalize_quote`) present in `normalize_quote(strip_yaml_frontmatter(alt.body))` when non-null (retrying as `provenance-invalid` on mismatch), and publishes the selector's rationale as a tracked `assessment` research record carrying the selector's `D177` facets.
  4. Add `attach_unselected_syntheses_to_matrix(...)`: allocates non-colliding `M-<n>` row IDs strictly above the highest existing row ID in the selected synthesis's restored matrix and deterministically appends one candidate-level source row per unselected alternative synthesis (`origin: "alternative-synthesis"`, `sources: [{"ref": "<alt-id6>@r0#<anchor>", "quote": "<verbatim <= 200-char quote from unselected synthesis>"}]`, `relation: "conflict"`, `disposition: "rejected"`, `target: null`, `rationale: "<selector note rationale, selector overall rationale, or maintainer --message>"`). When `unselected_notes` omits an unselected alternative or omits `quote`/`anchor` (including every maintainer `aw synth decide` selection where no selector ran), deterministically fall back to the first heading anchor (`extract_markdown_l2_headings`, else first heading or `#top`) and a verbatim `<= 200`-char whitespace-normalized excerpt from `normalize_quote(strip_yaml_frontmatter(alt.body))`. Extend `agent_workflows/synth_synthesis.py::render_matrix_markdown` to accept optional alternative-synthesis metadata and render an `## Alternative syntheses (candidate-level sources)` table listing the selected synthesis and each unselected synthesis (`id6`, synthesizer `ace`/`model_token`/`identity_class`/`isolation`, role `selected` vs `unselected (candidate-level source)`), keeping single-synthesizer rendering unchanged and ensuring thorough-mode `verify` blind scrubbing (`build_blind_input_packet(matrix_text=...)`) scrubs the extended matrix without false `blind-packet-leak` errors. Never merge unselected synthesis text into the selected synthesis document body and never assign `adopted` or `adapted` to an unselected synthesis row (`37jip-mej96` `R-44`, backlog `12sej-sef30`).
  - Depends on: none
  - Expected outcome: `run_alternative_syntheses`, `run_synthesis_selector`, and `attach_unselected_syntheses_to_matrix` produce blind-isolated alternative syntheses, enforce blind selector scrubbing (`oc` and `agy`), provenance, and quote/anchor verification, handle missing `unselected_notes` and maintainer selections with deterministic verbatim quote/anchor fallbacks, publish one authoritative `reconciliation-report` matrix with unselected syntheses attached strictly as `disposition: "rejected"`, `target: null` candidate-level sources, and leave the selected body untouched by unselected text.
  - Execution state: pending

- [ ] E-02 Integrate multi-synthesizer selection, recovery, and config plumbing into `agent_workflows/synth_engine.py`:
  1. Add `"synthesis-selection-needed"` to `agent_workflows/synth_engine.py::WAITING_REASONS` (`hard_block_rule="when-no-working-doc"`, `refusal_code="selection-pending"`, `required_resume_flag=None`, `can_continue_in_same_run=True`), extend `agent_workflows/synth_engine.py::build_next_actions` with optional pending-alternative and selector-recommendation parameters to emit exact `aw synth decide <run> selection --choose <alt-id6|label> --message <text> --by-human` commands (plus `--choose recommendation` when the selector supplied one), thread those fields from `_stop_result`, `run_status`, and `synth_finalize._validate_eligibility_and_hard_blocks`, and expose `alternative_syntheses` and `synthesis_selection` in `run_status` `data` when present.
  2. In `agent_workflows/synth_engine.py::_execute_stage_machine`, when `len(synthesizers) >= 2` and `len(sources) >= 2`:
     - Reconstruct any already-published non-rejected alternatives from `run_doc["alternative_syntheses"]` and `replayed.records` (`run_role == "alternative-synthesis"`) paired with `<C>/alternatives/<alt-id6>-matrix.json` and `<C>/revisions/<alt-id6>-r00.md`, then run `run_alternative_syntheses` (persisting each published alternative into `run_doc["alternative_syntheses"]` and `run_doc["records"]` via `on_alternative_published` so interruptions never lose or redispatch completed alternatives).
     - Handle synthesizer failures fail-closed: if all synthesizers fail, stop in `waiting-for-human` (`stage-failed`); if one or more fail and `>= 2` survive, record a reduced-synthesizer warning and proceed when `allow_reduced` or `continue_reduced_confirmed` is active (else pause in `waiting-for-human` `reduced-participation`); if exactly 1 alternative survives and neither `allow_reduced` nor `continue_reduced_confirmed` is active, pause in `waiting-for-human` (`reduced-participation`); once `allow_reduced` or `continue_reduced_confirmed` is active with 1 surviving alternative, select that survivor directly and skip selection.
     - Run selection when not yet decided: if `selection_mode == "auto"` and `roles.select` is resolved (and `gates != "each"`), run `run_synthesis_selector` and register its `assessment` record in `run_doc["records"]`; if it returns `selected is None` (`needs: "maintainer"`), store the selector assessment ID, rationale, and optional recommendation in `run_doc["synthesis_selection"]` and pause in `waiting-for-human` (`synthesis-selection-needed`). If `selection_mode == "human"`, `roles.select is None`, or `gates == "each"`, pause in `waiting-for-human` (`synthesis-selection-needed`) listing each alternative `id6` and synthesizer label.
     - Once exactly one alternative is selected (by selector dispatch, sole-survivor reduced fallback, or maintainer `run_decide` reloaded across processes from `<C>/alternatives/<alt-id6>-matrix.json` and `<C>/revisions/<alt-id6>-r00.md`), apply research split-partition single-source annotations if applicable, attach every unselected alternative synthesis via `attach_unselected_syntheses_to_matrix`, publish the single authoritative `reconciliation-report` matrix (`.reconciliation.`, attaching `supersedes: prior_rejected_matrix` on redo), create (or revise in place on redo) the working `spec` or research `findings` record strictly from the selected synthesis's body using the selected synthesizer handle's `model_id`/`variant`/`isolation`, record the selected synthesis's `conflicts` and `working_doc_coverage`, run research post-reconciliation ledger merge and citation checks for `kind == "research"`, and continue into `decision-wait`, `synth-refine` (resolving Stage 7 `author_wdoc_h` from the selected synthesizer's `participant` when `synthesis_selection` is present so the winning synthesizer owns revisions and `select_synth_refine_reviewer` avoids self-review), `verify`, and `ready-to-finalize`.
  3. Extend `agent_workflows/synth_engine.py::run_decide` to branch on `target_id.strip().lower() == "selection"` before `_CONFLICT_ID_RE`: refuse terminal or already-finalized runs (`already-finalized` / `run-terminal`), require `--by-human` (`human-attestation-required`) and non-empty `--message` (`message-required`), validate that the run has pending alternative syntheses and is not already selected (else exit 2 `selection-not-pending` or `selection-already-decided`), resolve `--choose` unambiguously against alternative `id6`s, synthesizer participant labels, selector blind labels (`S-A`, `S-B`, ... loaded from `<run_dir>/selector-label-map.json` only when present), or `"recommendation"` (resolving `synthesis_selection["recommendation"]` through `selector-label-map.json`, else exit 2 `unknown-option`), append a `human-decision` event (`kind: "synthesis-selection"`), persist `<C>/decisions.json` (without touching `<C>/matrix.md` or calling `note_working_spec`, which do not exist yet), and record the selection in `run_doc["synthesis_selection"]` so `aw synth resume <run> --apply` promotes the chosen synthesis and proceeds.
  4. Update `agent_workflows/synth_engine.py`:
     - `run_resume`: fail closed with exit 2 `selection-pending` if resuming `waiting-for-human` (`synthesis-selection-needed`) before `synthesis_selection["selected_id6"]` is recorded.
     - `run_reject`: allow rejecting an alternative synthesis (`run_role == "alternative-synthesis"`) before `synth_refine_started` (within `MAX_SYNTHESIS_REJECTIONS`, else `stage-rejected-cap`), archiving it with `outcome="rejected"` without deletion, marking it rejected in `alternative_syntheses`, clearing any pending `synthesis_selection`, and transitioning to `interrupted` so `resume` regenerates the missing alternative with `supersedes`; when rejecting the matrix or working document in a multi-synthesizer run before `synth_refine_started`, also archive all active `alternative_syntheses` and any selector `assessment` record with `outcome="rejected"` and clear `alternative_syntheses` and `synthesis_selection` so redo re-runs synthesis cleanly.
     - `run_cancel` / `_perform_cancel_teardown`: ensure every published alternative synthesis and selector assessment is present in `run_doc["records"]` so cancel teardown archives all of them with `outcome="rejected"` and deletes zero files (`37jip-mej96` `R-68`).
     - Config, template, and export plumbing: accept and forward `selection_mode: Optional[str] = None` in `_validate_and_plan_start`, `run_preview`, and `run_start`; accept and forward both `synthesizers: Optional[Sequence[str]] = None` and `selection_mode: Optional[str] = None` in `run_import_candidates`; include `"select-synthesis"` in `stages_needed` inside `_validate_and_plan_start` whenever `len(resolved_cfg.synthesizers) >= 2 and resolved_cfg.roles.select is not None` (`37jip-mej96` `R-23`); update `_export_frozen_config_from_run_doc` to pass `select=roles_d.get("select")` to `ResolvedStageRoles` and `synthesizers=tuple(cfg.get("synthesizers") or ())` and `selection_mode=str(cfg.get("selection_mode") or "auto")` to `ResolvedSynthConfig` (`37jip-mej96` `AC-59`); and update `format_explicit_start_command` to emit `--synthesizers`, `--role select=<label>`, and `--selection-mode` when non-default.
  - Depends on: E-01
  - Expected outcome: Automatic selector dispatch, maintainer `aw synth decide <run> selection`, `run_import_candidates`, `run_status --export-config`, `run_reject`, `run_cancel`, and Stage 7 `synth-refine` complete spec and research runs cleanly, preserve crash-safe resume across interruptions, and enforce all `WAITING_REASONS` refusal codes.
  - Execution state: pending

- [ ] E-03 Update `agent_workflows/synth_finalize.py` for alternative syntheses, selector assessments, leak scanning, and provenance:
  1. In `agent_workflows/synth_finalize.py::_classify_run_research_records`, read `run_role` (from `rinfo.get("run_role")` falling back to `artifact_meta.read(rid).fields.get("run_role")`) and classify `run_role == "alternative-synthesis"` records using `run_doc.get("synthesis_selection", {}).get("selected_id6")`: for spec runs, assign `outcome: "adopted"` and `consumed_by: [working_doc_id6]` to the selected alternative synthesis, and `outcome: "informational"` and `consumed_by: [working_doc_id6]` to each unselected alternative synthesis (candidate-level source in the selected matrix); for research runs, assign `outcome: "informational"` and empty `consumed_by` (`37jip-mej96` `R-66`). Classify the selector `assessment` record as `adopted` (spec) or `informational` (research). Promote all non-rejected records to `reference/YYYYMM/` and delete zero records (`37jip-mej96` `R-68`). Defensively ignore `origin == "alternative-synthesis"` rows in `_extract_matrix_adopted_candidate_ids`.
  2. In `agent_workflows/synth_finalize.py::_collect_all_published_texts_for_leak_scan`, include tracked files under `<C>/alternatives/` (draft `.json` and `.md` matrices committed alongside `<C>`) so `R-63` / `R-88` leak scanning covers every tracked multi-synthesizer artifact.
  3. In `agent_workflows/synth_finalize.py::_surviving_candidates` and `agent_workflows/synth_finalize.py::evaluate_r64`, verify `cond_a_synthesized_multi_candidate` and `cond_b_distinct_models` count only original candidates (`run_role in ("candidate", "imported-candidate")`, excluding any `alternative-synthesis` record), never inflating distinct-model counts with alternative syntheses.
  4. In `agent_workflows/synth_finalize.py::render_synthesis_provenance`, render a `### Alternative syntheses and selection` subsection when `alternative_syntheses` is non-empty, naming each alternative synthesis `id6`, synthesizer `ace`/`model_token`/`identity_class`/`isolation`, selection status (`selected` versus `unselected (candidate-level source for matrix only)`), selector mode (`selector dispatch (<label>, <ace>/<model_token>, <identity_class>, <isolation>)` or `maintainer (aw synth decide)`), and selector assessment `id6` when present (leaving single-synthesizer provenance unchanged).
  - Depends on: E-02
  - Expected outcome: Finalize promotes selected and unselected alternative syntheses and selector assessments cleanly through the idempotent publication journal, scans `<C>/alternatives/` for leaks, renders complete multi-synthesizer provenance in `## Synthesis provenance`, and keeps `R-64` distinct-model counting accurate.
  - Execution state: pending

- [ ] E-04 Add comprehensive behavioral tests across `tests/test_synth_loops_and_synthesis.py`, `tests/test_synth_engine_spec.py`, `tests/test_synth_engine_recovery_and_gates.py` (including adding `"synthesis-selection-needed"` to the `WAITING_REASONS` parity test), and `tests/test_synth_finalize.py`, then run mypy and bare `python3 -m pytest`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All four test modules, mypy on the three modified modules, and bare `python3 -m pytest` pass with zero failures.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/synth_synthesis.py::run_synthesis` already implements blind label scrubbing (`scrub_blind_body`, `verify_blind_input_directory`), provenance validation (`validate_synthesis_provenance`), and matrix publishing (`publish_reconciliation_matrix`); multi-synthesizer execution reuses those helpers directly so single-synthesizer and multi-synthesizer provenance rules cannot diverge.
- `agent_workflows/synth_state.py::publish_research_record` already acquires `artifact_allocation_lock(repo)` and writes `<C>/revisions/<id6>-r00.md` automatically when passed `companion_dir`.
- `agent_workflows/synth_engine.py::WAITING_REASONS` is the single source of truth consumed by `run_resume`, `build_next_actions`, and `agent_workflows/synth_finalize.py` hard-block validation; `tests/test_synth_engine_recovery_and_gates.py` asserts exact equality between `WAITING_REASONS.keys()` and its expected reasons map.
- `agent_workflows/synth_engine.py::_export_frozen_config_from_run_doc` reconstructs `ResolvedStageRoles` and `ResolvedSynthConfig` for `aw synth status <run> --export-config` and must pass `select`, `synthesizers`, and `selection_mode` so frozen config exports preserve multi-synthesizer digests (`37jip-mej96` `AC-59`).
- `agent_workflows/synth_finalize.py::_build_journal_steps` drives every owner-verb transition idempotently from `_classify_run_research_records`, so classifying `alternative-synthesis` records there automatically inherits crash-safe journal replay (`37jip-mej96` `R-63a`).

```mermaid
stateDiagram-v2
    [*] --> CandidateBarrier: Candidates generated and refined
    CandidateBarrier --> AltSynth: --synthesizers a,b (K >= 2)
    AltSynth --> StageFailed: All synthesizers fail
    AltSynth --> ReducedWait: 1+ fail and not allow_reduced
    ReducedWait --> AltSynth: resume --continue-reduced
    AltSynth --> MatrixAndWorking: 1 survives and allow_reduced (skip selection)
    AltSynth --> SelectorDispatch: >= 2 survive, selection_mode == auto, roles.select set, gates != each
    AltSynth --> SelectionWait: >= 2 survive, selection_mode == human or roles.select None or gates == each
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

- Storing each alternative synthesis's draft matrix in `<C>/alternatives/<alt-id6>-matrix.{json,md}` and publishing only ONE `reconciliation-report` record after selection avoids polluting `agent_workflows/research_index.py::derive_pipeline_positions` (`37jip-mej96` `R-97`) with competing reconciliation reports and keeps `matrix_id6` unambiguous while providing full disk state for cross-process `decide` and crash `resume`.
- Enforcing `disposition: "rejected"` and `target: null` on every unselected alternative synthesis row in `attach_unselected_syntheses_to_matrix` makes the backlog `12sej-sef30` invariant ("serves as a candidate-level source only for the matrix of the selected synthesis") machine-verifiable in both `matrix.json` and `matrix.md`.

## Proposed changes (ordered, validatable)

1. Implement `run_alternative_syntheses`, `run_synthesis_selector`, `attach_unselected_syntheses_to_matrix`, and extended `render_matrix_markdown` in `agent_workflows/synth_synthesis.py` (`E-01`).
2. Add `synthesis-selection-needed` to `WAITING_REASONS`, wire multi-synthesizer stage execution, `run_decide` (`selection`), `run_resume`, `run_reject`, `run_cancel`, `run_status`, `run_import_candidates`, `_validate_and_plan_start` (`select-synthesis` template manifest), `_export_frozen_config_from_run_doc`, Stage 7 selected-author resolution, and `format_explicit_start_command` in `agent_workflows/synth_engine.py` (`E-02`).
3. Update `_classify_run_research_records`, `_collect_all_published_texts_for_leak_scan`, `_surviving_candidates`/`evaluate_r64`, and `render_synthesis_provenance` in `agent_workflows/synth_finalize.py` (`E-03`).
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

No open questions. Every stage transition, blind-label scrubbing rule, matrix row schema, fallback rule, `decide`/`reject`/`resume` validation rule, config plumbing rule, and finalization classification rule is specified in `E-01` through `E-03`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: pasted `python3 -m pytest -o addopts="" tests/test_synth_loops_and_synthesis.py` output confirming `run_alternative_syntheses` produces one independent blind-labeled alternative per named synthesizer (`run_role == "alternative-synthesis"`) with `<C>/alternatives/<alt-id6>-matrix.{json,md}` persisted, `run_synthesis_selector` scrubs all synthesizer identities, filenames, and alternative `id6`s from the selector input directory (including `agy` staged paths) and verifies `unselected_notes` labels, anchors, and quotes (retrying as `provenance-invalid` on mismatch), and `attach_unselected_syntheses_to_matrix` records each unselected synthesis strictly as a `disposition: "rejected"`, `target: null`, non-colliding `M-<n>` candidate-level source row (including deterministic verbatim quote/anchor fallback when `unselected_notes` is absent) without altering the selected body or breaking thorough-mode `verify` blind scrubbing.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: pasted `python3 -m pytest -o addopts="" tests/test_synth_engine_spec.py tests/test_synth_engine_recovery_and_gates.py` output confirming: (a) automatic selector dispatch selects one alternative, resolves Stage 7 `synth-refine` author from the selected synthesizer, and completes both spec and research runs; (b) `selection_mode == "human"`, all-synthesizer roster default, `--gates each`, and selector `needs: "maintainer"` escalation each pause in `waiting-for-human` (`synthesis-selection-needed`) with actionable `decide` commands in `next_actions` and `run_status`; (c) `run_resume` refuses with `selection-pending` before `run_decide`, and `run_decide(..., "selection", choose=..., by_human=True)` validates terminal/pending/option states (including `S-A` and `recommendation` when selector ran and refusing them when selector did not run) and lets `run_resume` promote the chosen synthesis across processes; (d) interruption after 1 of 2 alternative syntheses recovers without redispatching the published alternative, and single-survivor synthesizer failure pauses in `reduced-participation` unless `allow_reduced` / `--continue-reduced` is active; (e) `run_reject` handles alternative synthesis and multi-synthesizer matrix/working-doc rejection under `MAX_SYNTHESIS_REJECTIONS` without deleting records, and `run_cancel` archives all published alternative syntheses and selector assessments; (f) `_validate_and_plan_start` freezes `select-synthesis` in `templates`, `run_import_candidates` accepts `synthesizers` and `selection_mode`, and `run_status --export-config` preserves `synthesizers`, `selection_mode`, and `roles.select`; and (g) `WAITING_REASONS` includes `synthesis-selection-needed`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: pasted `python3 -m pytest -o addopts="" tests/test_synth_finalize.py` output confirming finalize promotes selected (`adopted` in spec runs) and unselected (`informational` with `consumed-by` in spec runs, empty `consumed-by` in research runs) alternative syntheses plus selector assessments to `reference/YYYYMM/`, deletes zero records, scans `<C>/alternatives/` for leaks during `R-63`, renders multi-synthesizer and selector lineage in `## Synthesis provenance`, and does not inflate `R-64` distinct-model counts with alternative syntheses.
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
5. Lifecycle transition: every completed plan must transition to `executed` through `aw ipd finalize 71cer-pic18 --actor <agent/model> --message "<summary>" --apply` (never a hand-rolled `git mv` to `executed/`). When invoked by a runner that handles finalization (for example with `--no-self-finalize`), leave finalization to the runner as instructed by the run prompt; otherwise run `aw ipd finalize` on completion.
