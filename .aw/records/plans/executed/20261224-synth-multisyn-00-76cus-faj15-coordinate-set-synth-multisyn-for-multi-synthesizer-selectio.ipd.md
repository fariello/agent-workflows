---
id: 76cus-faj15
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/76cus-faj15.jsonl; use `aw show 76cus-faj15`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set synth-multisyn for multi-synthesizer selection in aw synth

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate four child Implementation Plan Documents (IPDs) in Set `synth-multisyn` to graduate backlog item `12sej-sef30` (post-release-1 multi-synthesizer selection moved from specification `37jip-mej96` `R-45`).
When invoked with `--synthesizers a,b`, `aw synth` must produce one alternative synthesis per named participant, then select exactly one alternative through either a blind selector dispatch or a maintainer decision via `aw synth decide`, while treating every unselected synthesis as a candidate-level source only for the reconciliation matrix of the selected synthesis:

- Child `37ker-jap79` (Order 01) adds the `alternative-synthesis` research `run_role` in `agent_workflows/artifact_meta.py`, replaces the release-1 `deferred-feature` refusal in `agent_workflows/synth_config.py` with `--synthesizers`, `--selection-mode`, and `select` stage-role resolution, updates multi-synthesizer dispatch and two-digit Set order (`NN`) planning in `agent_workflows/synth_budget.py`, and binds multi-synthesizer fields into the canonical freeze digest in `agent_workflows/synth_freeze.py`.
- Child `38sey-cez63` (Order 02) ships the packaged blind selector prompt template (`agent_workflows/data/synth/templates/select-synthesis.v1.md`), extends `agent_workflows/data/synth/schemas/outcome.json`, `agent_workflows/data/synth/schemas/run.json`, and `agent_workflows/data/synth/schemas/dispatch-summary.json`, and updates `agent_workflows/synth_templates.py` and `agent_workflows/synth_outcome.py` to render and validate `select-synthesis` dispatches and companion summaries.
- Child `71cer-pic18` (Order 03) implements parallel alternative synthesis execution, blind selector dispatch, deterministic candidate-level matrix attachment for unselected syntheses, engine stage-machine, `aw synth decide`, `import`, `--export-config`, Stage-7 selected-author, and crash-safe resume integration, plus finalization leak scanning (`<C>/alternatives/`) and provenance in `agent_workflows/synth_synthesis.py`, `agent_workflows/synth_engine.py`, and `agent_workflows/synth_finalize.py`.
- Child `20pox-cox59` (Order 04) exposes `--synthesizers`, `--selection-mode`, `--role select`, and `aw synth decide <run> selection` in `agent_workflows/cli.py` and `agent_workflows/synth_cli.py`, updates `docs/synth.md` and `.aw/records/research/README.md`, adds end-to-end (E2E) behavioral tests in `tests/test_synth_e2e.py`, and runs whole-Set verification.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set synth-multisyn children

- [ ] E-01 CONFIRM 37ker-jap79 REACHED executed
  - Depends on: none
  - Expected outcome: Child `37ker-jap79` adds `alternative-synthesis` to `agent_workflows/artifact_meta.py::_SYNTH_RUN_ROLE_VALUES`, implements `--synthesizers`, `--selection-mode`, and `select` stage-role resolution in `agent_workflows/synth_config.py`, extends multi-synthesizer dispatch and `NN` capacity planning in `agent_workflows/synth_budget.py`, binds multi-synthesizer fields in `agent_workflows/synth_freeze.py::_canonicalize_config_for_digest`, and passes its unit tests and merge gate.
  - Execution state: pending

- [ ] E-02 CONFIRM 38sey-cez63 REACHED executed
  - Depends on: none
  - Expected outcome: Child `38sey-cez63` ships `agent_workflows/data/synth/templates/select-synthesis.v1.md`, extends `agent_workflows/data/synth/schemas/outcome.json`, `agent_workflows/data/synth/schemas/run.json`, and `agent_workflows/data/synth/schemas/dispatch-summary.json`, updates `agent_workflows/synth_templates.py` and `agent_workflows/synth_outcome.py` for `select-synthesis` rendering, `selection` envelope validation, and companion validation, and passes `tests/test_synth_templates_and_outcome.py`, mypy, and the core merge gate.
  - Execution state: pending

- [ ] E-03 CONFIRM 71cer-pic18 REACHED executed
  - Depends on: E-01, E-02
  - Expected outcome: Child `71cer-pic18` implements parallel alternative syntheses, blind selector dispatch, and candidate-level matrix attachment for unselected syntheses in `agent_workflows/synth_synthesis.py`, integrates `synthesis-selection-needed`, `aw synth decide <run> selection`, `import`, `--export-config`, Stage-7 selected-author resolution, and resume/reject/cancel/status handling in `agent_workflows/synth_engine.py`, updates `agent_workflows/synth_finalize.py` classification, `<C>/alternatives/` leak scanning, `R-64` counting, and `## Synthesis provenance`, and passes `tests/test_synth_loops_and_synthesis.py`, `tests/test_synth_engine_spec.py`, `tests/test_synth_engine_recovery_and_gates.py`, `tests/test_synth_finalize.py`, mypy, and the core merge gate.
  - Execution state: pending

- [ ] E-04 CONFIRM 20pox-cox59 REACHED executed
  - Depends on: E-03
  - Expected outcome: Child `20pox-cox59` wires `--synthesizers`, `--selection-mode`, `--role select`, and `aw synth decide <run> selection` in `agent_workflows/cli.py` and `agent_workflows/synth_cli.py`, updates `docs/synth.md` and `.aw/records/research/README.md`, adds scripted E2E tests in `tests/test_synth_e2e.py`, and completes whole-Set validation across pytest, mypy, CLI conformance gates, documentation checks, metadata/citation checks, and leak sanitization.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `37ker-jap79` | `20261224-synth-multisyn-01-37ker-jap79-add-multi-synthesizer-metadata-role-config-budgets-and-freeze-digest.ipd.md` | Adds `alternative-synthesis` `run_role`, `--synthesizers` / `--selection-mode` / `select` role config resolution, multi-synthesizer dispatch and `NN` planning, and canonical freeze digest binding. | none |
| 02 | `38sey-cez63` | `20261224-synth-multisyn-02-38sey-cez63-add-blind-synthesis-selector-template-outcome-envelope-and-r.ipd.md` | Ships `select-synthesis.v1.md` template, updates `outcome.json`, `run.json`, and `dispatch-summary.json` schemas, and extends `synth_templates.py` and `synth_outcome.py` for blind selection rendering and envelope validation. | none |
| 03 | `71cer-pic18` | `20261224-synth-multisyn-03-71cer-pic18-implement-alternative-syntheses-blind-selection-matrix-candi.ipd.md` | Implements alternative synthesis execution, blind selector dispatch, candidate-level matrix attachment for unselected syntheses, engine stage-machine, `import`/`--export-config`/`aw synth decide` selection integration, and finalize leak scan and provenance. | `executed:37ker-jap79, executed:38sey-cez63` |
| 04 | `20pox-cox59` | `20261224-synth-multisyn-04-20pox-cox59-wire-multi-synthesizer-cli-flags-update-docs-and-run-end-to.ipd.md` | Wires CLI flags and protocol output, updates `docs/synth.md` and `.aw/records/research/README.md`, adds E2E tests, and runs whole-Set validation. | `executed:71cer-pic18` |

```mermaid
flowchart TD
    B["Backlog 12sej-sef30 (multi-synthesizer selection)"] --> C01["01 37ker-jap79 (metadata, config, budgets, freeze)"]
    B --> C02["02 38sey-cez63 (select-synthesis template and schemas)"]
    C01 --> C03["03 71cer-pic18 (alternative syntheses, selector, engine, finalize)"]
    C02 --> C03
    C03 --> C04["04 20pox-cox59 (CLI, docs, E2E, whole-Set validation)"]
    C04 --> Done{"All 4 children terminal on disk?"}
    Done -->|Yes| Retire["Runner retires orchestrator 76cus-faj15 to executed"]
    Done -->|No| Hold["Orchestrator remains pending"]
```

## Completion criteria (the whole Set is done only when)

- Child `37ker-jap79` is `executed`: `alternative-synthesis` is a registered `run_role`, `--synthesizers a,b` and `--selection-mode auto|human` and `--role select=<label>` resolve and round-trip through frozen config export/import and freeze digests without breaking single-synthesizer runs, and multi-synthesizer `Q`/`W`/`M` and `NN` bounds enforce fail-closed limits. Owner: `37ker-jap79`.
- Child `38sey-cez63` is `executed`: `agent_workflows/data/synth/templates/select-synthesis.v1.md` is packaged and validated, `outcome.json`, `run.json`, and `dispatch-summary.json` carry the additive selection fields and stage enum entry, and `synth_templates.py` and `synth_outcome.py` enforce `SYNTH-DATA` isolation, `ValidatedOutcome.selection` preservation, and `selection` envelope validation. Owner: `38sey-cez63`.
- Child `71cer-pic18` is `executed`: `aw synth` produces one independent blind-labeled alternative synthesis per named synthesizer, chooses exactly one via blind selector dispatch or maintainer `aw synth decide <run> selection --choose ... --by-human`, records every unselected synthesis strictly as a candidate-level source in the selected synthesis's reconciliation matrix without merging unselected text into the working document or feeding syntheses into later syntheses (`37jip-mej96` `R-44`), preserves all records through finalization (`37jip-mej96` `R-68`), scans `<C>/alternatives/` for leaks, and reports full multi-synthesizer lineage in `## Synthesis provenance`. Owner: `71cer-pic18`.
- Child `20pox-cox59` is `executed`: `aw synth spec`, `aw synth research`, `aw synth import`, and `aw synth decide` expose the full multi-synthesizer Command-Line Interface (CLI) and `aw.agent/v1` protocol, `docs/synth.md` and `.aw/records/research/README.md` are updated with zero em or en dashes in user-facing prose, scripted E2E tests pass for both automatic selector dispatch and maintainer selection across spec and research runs, and whole-Set verification passes. Owner: `20pox-cox59`.

## Cross-IPD validation

- Child `37ker-jap79` and child `38sey-cez63` touch strictly disjoint files and establish the `alternative-synthesis` metadata role, resolved configuration contract (`synthesizers`, `selection_mode`, `roles.select`), budget/NN formulas, `select-synthesis.v1.md` template, `outcome.json`/`run.json`/`dispatch-summary.json` schemas, and `selection` outcome envelope before child `71cer-pic18` implements multi-synthesizer execution, selection, and finalization. Owner: `37ker-jap79`, `38sey-cez63`, `71cer-pic18`.
- Edits to `tests/test_synth_cli_and_protocol.py` are strictly serialized from child `37ker-jap79` (updating the superseded release-1 `deferred-feature` refusal assertion so the merge gate stays green) through child `71cer-pic18` to child `20pox-cox59` (adding full CLI/protocol tests for `--synthesizers`, `--selection-mode`, `--role select`, and `aw synth decide <run> selection`). Owner: `37ker-jap79`, `20pox-cox59`.
- Child `20pox-cox59` verifies cross-child integration end-to-end on the combined `HEAD` by running `tests/test_synth_*.py`, CLI conformance gates (`tests/test_command_surface_declarations.py`, `tests/test_conformance_matrix_structure.py`, `tests/test_cli_dest_shadowing.py`, `tests/test_cli_lazy_startup.py`, `tests/test_cli_parser_conflict_policy.py`, `tests/test_agent_surface_conformance.py`, `tests/test_exit_contract_conformance.py`), bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `agent_workflows/docs_check.py::check_docs_dir` on `docs/` plus `agent_workflows/docs_check.py::check_doc` on `.aw/records/research/README.md`, `aw check --agent`, `aw check citations`, and `aw sanitize --agent`. Owner: `20pox-cox59`.

## Deferred / out of scope (with reason)

- Amending the already-`implemented` specification `45xew-rij49` prose table to list `alternative-synthesis` under `run_role` is out of scope for this Set because `45xew-rij49` is terminal (`implemented`) and editing an implemented specification requires separate maintainer `--ack-spec-edits` authorization; runtime enforcement lives in `agent_workflows/artifact_meta.py` (child `37ker-jap79`) and operator documentation lives in `.aw/records/research/README.md` (child `20pox-cox59`).
  - Carrier-Declined: `45xew-rij49` is already `implemented`; runtime validation in `artifact_meta.py` and `.aw/records/research/README.md` provide full operational coverage without reopening an implemented specification.
- Recursive merging of one synthesis's body text into another synthesis's body text remains explicitly forbidden by specification `37jip-mej96` `R-44` and backlog item `12sej-sef30` ("The unselected synthesis serves as a candidate-level source only for the matrix of the selected synthesis").
  - Carrier-Declined: Explicitly prohibited by `37jip-mej96` `R-44` and backlog item `12sej-sef30`.
- Codex and Claude Code native Agent Coding Environment (ACE) dispatch adapters, token/cost caps, and `--detach` background runs remain separate post-release-1 deferrals unrelated to `12sej-sef30`.
  - Carrier-Declined: Outside backlog item `12sej-sef30` scope.

## Scope check

- Over-scope: this orchestrator owns Set coordination only and modifies no production code, tests, specifications, or documentation.
- Under-scope: none. Every requirement of backlog item `12sej-sef30` (producing one alternative synthesis per participant named by `--synthesizers a,b`, selecting exactly one via selector dispatch or maintainer `aw synth decide`, recording unselected syntheses as candidate-level sources only for the selected synthesis's matrix, replacing the release-1 `deferred-feature` refusal, and updating CLI, docs, and E2E tests) is assigned to a child plan in this Set.

## Required tests / validation

This orchestrator runs no tests directly. Child `37ker-jap79` validates metadata registry, config resolution, dispatch/NN planning, freeze digests, mypy, and bare `python3 -m pytest`; child `38sey-cez63` validates `select-synthesis.v1.md`, `outcome.json`, `run.json`, `dispatch-summary.json`, prompt rendering, `selection` outcome validation, mypy, and bare `python3 -m pytest`; child `71cer-pic18` validates parallel alternative syntheses, blind selector dispatch, candidate-level matrix attachment, engine `decide`/`resume`/`reject`/`cancel`/`status`/`import`/`--export-config`, finalization leak scan and provenance, mypy, and bare `python3 -m pytest`; and child `20pox-cox59` validates CLI flags, `aw.agent/v1` protocol output, documentation checks (`check_docs_dir` on `docs/` and `check_doc` on `.aw/records/research/README.md`), scripted E2E flows, bare `python3 -m pytest`, `mypy`, `aw check --agent`, `aw check citations`, and `aw sanitize --agent`. `V-01` through `V-04` confirm each child reached `executed`.

## Open questions

No open questions. Backlog item `12sej-sef30` specifies the required behavior (`--synthesizers a,b` produces one alternative synthesis per named participant, one selector dispatch or the maintainer with `aw synth decide` chooses exactly one, and unselected syntheses serve as candidate-level sources only for the matrix of the selected synthesis), and every interface detail aligns directly with shipped `aw synth` contracts (`37jip-mej96`): `--role select=<label>` extends `agent_workflows/synth_config.py::STAGE_ROLES`, `--selection-mode auto|human` selects automatic blind dispatch (default when a non-synthesizer participant is available and `--gates` is `exceptions`) versus maintainer pause (`waiting-for-human` with reason `synthesis-selection-needed`), and `aw synth decide <run> selection --choose <alt-id6|label|S-A|recommendation> --message <text> --by-human` records maintainer selection.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: pasted `aw show 37ker-jap79 --history` output confirming child `37ker-jap79` reached `executed` under `.aw/records/plans/executed/`, plus confirmation from the executed child plan file (`aw show 37ker-jap79`, or the runner's automated retirement check) that all five child validation items recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: pasted `aw show 38sey-cez63 --history` output confirming child `38sey-cez63` reached `executed` under `.aw/records/plans/executed/`, plus confirmation from the executed child plan file (`aw show 38sey-cez63`, or the runner's automated retirement check) that all four child validation items recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: pasted `aw show 71cer-pic18 --history` output confirming child `71cer-pic18` reached `executed` under `.aw/records/plans/executed/`, plus confirmation from the executed child plan file (`aw show 71cer-pic18`, or the runner's automated retirement check) that all four child validation items recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: pasted `aw show 20pox-cox59 --history` output confirming child `20pox-cox59` reached `executed` under `.aw/records/plans/executed/`, plus confirmation from the executed child plan file (`aw show 20pox-cox59`, or the runner's automated retirement check) that all four child validation items recorded `Result: pass`, including combined-HEAD bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw check citations`, and `aw sanitize --agent`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 76cus-faj15 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: all design decisions are resolved; no blocking open questions remain.
2. Scope fence: this orchestrator modifies only its own plan record (`.aw/records/plans/pending/20261224-synth-multisyn-00-76cus-faj15-coordinate-set-synth-multisyn-for-multi-synthesizer-selectio.ipd.md`). All implementation work belongs to children `37ker-jap79`, `38sey-cez63`, `71cer-pic18`, and `20pox-cox59`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: paste actual command and test runner output as observed evidence; never claim un-run checks passed.
4. Commits: commit only this plan's changed files path-scoped via `aw commit 76cus-faj15 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Lifecycle transition: do not execute this orchestrator directly as implementation work. Finalization is required once all four child plans (`37ker-jap79`, `38sey-cez63`, `71cer-pic18`, and `20pox-cox59`) reach a terminal status on disk. When running under a runner (`AW_EXECUTION_ROLE=worker` or an automated Set run), the runner retires `76cus-faj15` to `executed` automatically and a worker must not call `aw ipd finalize`; in a standalone session outside a runner, run `aw ipd finalize 76cus-faj15 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
