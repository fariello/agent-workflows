---
id: 64dir-guv21
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/64dir-guv21.jsonl; use `aw show 64dir-guv21`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set lifepol to implement the lifecycle automation policy (spec 96neb-muh63)

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate five child Implementation Plan Documents (IPDs) in Set `lifepol` to implement specification `96neb-muh63` (approved 2026-10-24; currently `implementing`), which defines a configurable, argument-overridable per-`(artifact-type, transition)` lifecycle automation policy.
Child `31dov-jij72` builds the core Python standard library (stdlib)-cheap policy predicate, fail-reporting `.aw/config/project.json` reader, widened `TRANSITION_AUTHORITY` table, and automated-transition inventory data table.
Child `73gon-zom99` adds directional Command-Line Interface (CLI) overrides and wires the single predicate into `status_set`, `ipd_lifecycle`, `check_engine`, `cli`, and `command_surface`.
Child `39jox-yih87` adds the single shared driver-agnostic transition performer and migrates `--full-auto` first across all runner hosts (executing the `96neb-muh63` Criterion 11 sequencing decision).
Child `54rus-hug83` migrates all remaining automated lifecycle advances and ships the behavioral inventory-policing test suite.
Child `70suw-bas52` synchronizes user documentation and runs whole-Set validation across all 14 acceptance criteria.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set lifepol children

- [ ] E-01 CONFIRM 31dov-jij72 REACHED executed
  - Depends on: none
  - Expected outcome: Child `31dov-jij72` extends `agent_workflows/attention_contract.py::TRANSITION_AUTHORITY` (updating `tests/test_attention_contract.py`), adds the fail-reporting `.aw/config/project.json` reader `agent_workflows/config.py::read_lifecycle_automation_policy`, creates the pure driver-agnostic predicate, contract-closed and default-closed sets, per-branch fail directions, and automated-transition inventory data table in `agent_workflows/lifecycle_policy.py` with zero runner or `status_set` imports, and passes all unit tests (`96neb-muh63` Criteria 1, 3, 4, 5, 6, 7, 8, 9, 10, 12, 13, 14).
  - Execution state: pending

- [ ] E-02 CONFIRM 73gon-zom99 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `73gon-zom99` registers `--policy-allow` and `--policy-deny` on lifecycle transition verbs in `agent_workflows/cli.py` and `agent_workflows/command_surface.py` (with zero `96neb-muh63` Section 4.1 invariants exposed), wires `agent_workflows/lifecycle_policy.py::evaluate_transition` into `agent_workflows/status_set.py` (covering `aw set`, `aw approve`, `aw ipd set`, `aw specs set`, `aw backlog set`, and `aw prompts set`, recording effective loosening overrides in the actor string and `event_overrides`), `agent_workflows/ipd_lifecycle.py` (`finalize` and `retire_orchestrator`), and `agent_workflows/check_engine.py` (`evaluate_blocking_close` and `check.lifecycle-policy-config-invalid`), and passes all setter, override, and CLI conformance tests (`96neb-muh63` Criteria 1, 5, 6, 7, 8, 9).
  - Execution state: pending

- [ ] E-03 CONFIRM 39jox-yih87 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child `39jox-yih87` adds `agent_workflows/lifecycle_policy.py::perform_policy_transition` (the single shared driver-agnostic transition performer), migrates `--full-auto` first across all four runner hosts (`oc`, `agy`, `kiro`, `codex`) covering queue-build clear, post-review clear, and post-review queue re-dispatch to `action: execute`, and proves `--full-auto` behavior is unchanged under the default policy (`96neb-muh63` Criteria 1, 2, 7, 8, 11).
  - Execution state: pending

- [ ] E-04 CONFIRM 54rus-hug83 REACHED executed
  - Depends on: E-03
  - Expected outcome: Child `54rus-hug83` routes every remaining automated lifecycle advance measured at HEAD `6249c9c8a` (re-verified unchanged at HEAD `4ea3f09a5`: `agent_workflows/runner_shared.py::driver_finalize` including `96neb-muh63` Section 4.1 `C-5`, `agent_workflows/runner_shared.py::dispatch_orchestrator_item`, `agent_workflows/runner_shared.py::close_backlog_item` for `96neb-muh63` Section 3.4 and Section 3.10 `A-5` with `--gate-dir` split-tree policy evaluation, `agent_workflows/runner_shared.py::execute_item_core` for `96neb-muh63` Section 3.10 `A-1`..`A-3` and re-review demotion, `agent_workflows/runner_shared.py::handle_review_orchestrator_readiness` for `A-4`, `agent_workflows/runner_shared.py::_promote_reviewed_plan`, `agent_workflows/review_split.py::apply_split_graph_and_retire`, `agent_workflows/prompt_run.py::run_prompt_command --mark-executed`, and `agent_workflows/runners/oc.py::finalize_orchestrator`) through `agent_workflows/lifecycle_policy.py`, leaves artifact creation out of scope (`96neb-muh63` Section 5.7 `OQ-06`), and ships the P16-compliant behavioral inventory-policing test suite plus execution-HEAD search evidence (`96neb-muh63` Criteria 1, 4, 7, 8, 14).
  - Execution state: pending

- [ ] E-05 CONFIRM 70suw-bas52 REACHED executed
  - Depends on: E-04
  - Expected outcome: Child `70suw-bas52` documents the lifecycle automation policy in `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `.aw/records/plans/README.md`, and `CHANGELOG.md` with zero em or en dashes, and runs whole-Set validation across all 14 acceptance criteria of `96neb-muh63` (`python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw specs check`, `aw attention --check`, `aw check all --agent`, and `aw sanitize --agent`).
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `31dov-jij72` | `20261210-lifepol-01-31dov-jij72-add-stdlib-cheap-lifecycle-automation-policy-predicate-confi.ipd.md` | Extends `TRANSITION_AUTHORITY` (updating `tests/test_attention_contract.py`), adds fail-reporting `project.json` config reader, creates pure stdlib-cheap `lifecycle_policy` predicate and automated-transition inventory data table, and adds unit tests. | none |
| 02 | `73gon-zom99` | `20261210-lifepol-02-73gon-zom99-wire-lifecycle-automation-policy-predicate-and-cli-overrides.ipd.md` | Adds `--policy-allow` / `--policy-deny` CLI flags and wires `lifecycle_policy.evaluate_transition` into `status_set` (`aw set`, `aw approve`, `aw ipd/specs/backlog/prompts set`), `ipd_lifecycle` (`finalize`, `retire_orchestrator`), and `check_engine`. | 01 |
| 03 | `39jox-yih87` | `20261210-lifepol-03-39jox-yih87-add-shared-policy-governed-transition-performer-and-migrate.ipd.md` | Adds single driver-agnostic transition performer `perform_policy_transition` and migrates `--full-auto` first across `oc`, `agy`, `kiro`, and `codex` (proving Criterion 2 parity before migrating remaining callers per Criterion 11). | 02 |
| 04 | `54rus-hug83` | `20261210-lifepol-04-54rus-hug83-migrate-remaining-automated-lifecycle-advances-through-the-s.ipd.md` | Migrates all remaining automated advances (`driver_finalize` + `C-5`, rollup, backlog close, spec/backlog production/rollback, review demotions/promotions, split, prompt run, callerless rollup sibling) through `lifecycle_policy` and ships the P16-compliant behavioral inventory-policing test suite. | 03 |
| 05 | `70suw-bas52` | `20261210-lifepol-05-70suw-bas52-document-the-lifecycle-automation-policy-and-run-whole-set-v.ipd.md` | Updates `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `.aw/records/plans/README.md`, and `CHANGELOG.md`, and runs whole-Set validation across all 14 acceptance criteria of `96neb-muh63`. | 04 |

```mermaid
flowchart LR
    S["Spec 96neb-muh63 (implementing)"] --> C1["01 31dov-jij72<br/>(Predicate, config reader, TRANSITION_AUTHORITY, inventory)"]
    C1 --> C2["02 73gon-zom99<br/>(CLI overrides, status_set, ipd_lifecycle, check_engine)"]
    C2 --> C3["03 39jox-yih87<br/>(Shared performer + --full-auto across hosts)"]
    C3 --> C4["04 54rus-hug83<br/>(Remaining automated advances + inventory policing)"]
    C4 --> C5["05 70suw-bas52<br/>(User docs, CHANGELOG, whole-Set validation)"]
```

## Completion criteria (the whole Set is done only when)

- `agent_workflows/lifecycle_policy.py` provides the single pure stdlib-cheap driver-agnostic predicate (`evaluate_transition`) importing zero runner modules or `status_set`, extends `agent_workflows/attention_contract.py::TRANSITION_AUTHORITY` without a parallel table (with `tests/test_attention_contract.py` updated), and reuses `agent_workflows/ipd_schema.py::READY_TO_EXECUTE` and `auto-approved`. Unlisted `(type, transition)` pairs default to permitted while every Section 6.4 wildcard pair closes by default with no `project.json` present, unreadable/unparseable existing configs, unknown subkeys, contract-closed `"allow"` attempts, malformed entries, and Section 4.1 invariant keys report explicit `LifecyclePolicyConfigError` records fail-closed, and raising-helper tests prove per-branch fail directions (`96neb-muh63` Criteria 1, 3, 5, 6, 7, 8, 9, 10, 12, 13). Owner: `31dov-jij72`.
- Every core lifecycle transition surface (`aw set`, `aw approve`, `aw ipd set`, `aw specs set`, `aw backlog set`, `aw prompts set`, `aw ipd finalize`, `agent_workflows/ipd_lifecycle.py::retire_orchestrator`, and `agent_workflows/check_engine.py::evaluate_blocking_close` / `aw check`) consults `agent_workflows/lifecycle_policy.py::evaluate_transition` and exposes `--policy-allow` and `--policy-deny` with zero Section 4.1 invariants on the CLI. Overrides on Section 6.4 contract-closed transitions refuse naming `contract-closed`, effective loosening overrides are recorded in the actor string and `event_overrides` while tightening or inconsequential flags are never recorded, malformed policy entries surface as `check.lifecycle-policy-config-invalid` error findings, human-vs-automated distinguishability holds, and all CLI conformance tests pass (`96neb-muh63` Criteria 1, 5, 6, 7, 8, 9). Owner: `73gon-zom99`.
- `agent_workflows/lifecycle_policy.py::perform_policy_transition` is the single shared driver-agnostic transition performer. `--full-auto` (queue-build clear, post-review clear, and post-review queue re-dispatch to `action: execute`) migrates first across `oc`, `agy`, `kiro`, and `codex`, proving default-policy behavioral parity and clean non-re-dispatch refusal when policy-closed (`96neb-muh63` Criteria 1, 2, 7, 8, 11). Owner: `39jox-yih87`.
- Every remaining automated lifecycle advance from `96neb-muh63` Sections 3.1-3.10 and the HEAD `6249c9c8a` / `4ea3f09a5` exhaustiveness search routes through `agent_workflows/lifecycle_policy.py` under a registered `site_id`, with split-tree `--gate-dir` policy evaluation in `close_backlog_item` and policy-governed `C-5` automated `--scope-reason` answering keeping the demand invariant intact. Automated artifact creation stays out of scope (`96neb-muh63` Section 5.7 `OQ-06`), and P16-compliant behavioral tests in `tests/test_lifecycle_policy_inventory.py` plus fresh execution-HEAD search output police `AUTOMATED_TRANSITION_INVENTORY` against unlisted automated advances (`96neb-muh63` Criteria 1, 4, 7, 8, 14). Owner: `54rus-hug83`.
- `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `.aw/records/plans/README.md`, and `CHANGELOG.md` accurately document the shipped lifecycle automation policy with zero em or en dashes. Whole-Set validation (`tests/test_lifecycle_policy*.py`, `tests/test_transition_authority_extension.py`, CLI conformance suites, `tests/test_orchestrator_retirement.py`, `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, `aw specs check`, `aw attention --check`, `aw check all --agent`, and `aw sanitize --agent`) passes cleanly across the combined Set (`96neb-muh63` Criteria 1-14). Owner: `70suw-bas52`.

## Cross-IPD validation

- Child `31dov-jij72` establishes the canonical `lifecycle_policy` types, predicate, `agent_workflows/config.py::read_lifecycle_automation_policy`, `agent_workflows/attention_contract.py::TRANSITION_AUTHORITY` extension (with `tests/test_attention_contract.py` updated), and initial `AUTOMATED_TRANSITION_INVENTORY` before child `73gon-zom99` wires setters and CLI flags against them. Owner: `31dov-jij72`.
- Child `73gon-zom99` verifies that all CLI setters (`status_set`, `ipd_lifecycle`, `check_engine`, `cli`, `command_surface`, including `tests/test_check_engine_release_gate.py`) enforce the predicate and directional overrides before child `39jox-yih87` routes runner `--full-auto` calls into them. Owner: `73gon-zom99`.
- Child `39jox-yih87` proves the single `perform_policy_transition` contract and multi-host `--full-auto` parity (Criterion 2, including `tests/test_runner_fullauto_and_sweep_fixes.py` and `tests/test_runner_fallback_bindings.py`) before child `54rus-hug83` adopts the same performer across all remaining automated transition sites. Owner: `39jox-yih87`.
- Child `54rus-hug83` verifies end-to-end automated transitions (including `tests/test_review_split.py`) and polices `AUTOMATED_TRANSITION_INVENTORY` via P16-compliant behavioral tests plus a fresh execution-HEAD exhaustiveness search before child `70suw-bas52` documents the final surface. Owner: `54rus-hug83`.
- Child `70suw-bas52` validates the complete combined Set across all 14 criteria of `96neb-muh63` with combined pytest, mypy, `aw specs check`, `aw attention --check`, `aw check all --agent`, and `aw sanitize --agent`. Owner: `70suw-bas52`.

## Deferred / out of scope (with reason)

- Editing `agent_workflows/config.py::CONFIG_SCHEMA` or `.aw/config/project.json` `schema_version` 2: `agent_workflows/project_schema.py::parse_portable_policy` preserves unregistered keys in `unknown_fields`, and `96neb-muh63` Section 10 excludes schema edits.
  - Carrier-Declined: out of scope per `96neb-muh63` Section 10.
- Governing automated artifact creation (`aw ipd scaffold`, `aw backlog new` in `agent_workflows/runner_shared.py::perform_coordinator_proposal_file`): explicitly excluded by closed `OQ-06` in `96neb-muh63` Section 5.7.
  - Carrier-Declined: closed spec disposition `96neb-muh63` Section 5.7 `OQ-06`.
- Governing runner queue-admission gates (mixed-type, draft admission, orchestrator coverage): owned by approved specification `76hik-sih74` (`96neb-muh63` Section 4.4, Section 10).
  - Carrier-Declined: separate authority per `96neb-muh63` Section 4.4.
- Transitioning specification `96neb-muh63` to `implemented`: `spec:*->implemented` is contract-closed for automated actors (`96neb-muh63` Section 6.4) and requires maintainer review with executed-Set evidence.
  - Carrier-Declined: maintainer-only transition per `96neb-muh63` Section 6.4.

## Scope check

- Over-scope: this orchestrator owns coordination only and modifies no production code, tests, specifications, or user documentation.
- Under-scope: none. Every requirement and all 14 acceptance criteria of specification `96neb-muh63` (approved 2026-10-24; currently `implementing`) are assigned to one of the five child plans (`31dov-jij72`, `73gon-zom99`, `39jox-yih87`, `54rus-hug83`, `70suw-bas52`).

## Required tests / validation

This orchestrator runs no tests directly. Child `70suw-bas52` performs whole-Set validation across all 14 acceptance criteria of `96neb-muh63` (all seven `tests/test_lifecycle_policy*.py` suites and `tests/test_transition_authority_extension.py`, CLI conformance suites, `tests/test_orchestrator_retirement.py`, `python3 -m mypy agent_workflows`, bare `python3 -m pytest` covering every per-child regression suite, `aw specs check`, `aw attention --check`, `aw check all --agent`, and `aw sanitize --agent`) after children `31dov-jij72`, `73gon-zom99`, `39jox-yih87`, and `54rus-hug83` reach `executed`.

## Open questions

None open on this orchestrator. Child `31dov-jij72` (Order 01) owns resolved non-blocking `OQ-01` (`Status: resolved`, `Owner: plan author`, setting `DEFAULT_CLOSED_TRANSITIONS` to close only the three Section 6.4 contract-closed wildcard pairs so zero shipped automated transitions break on day one, per `96neb-muh63` Section 6.5; under `--full-auto`, a reviewed plan may clear to `auto-approved` without a manual approval pause, and a maintainer who wants additional transitions closed by default can edit `DEFAULT_CLOSED_TRANSITIONS` or configure `.aw/config/project.json` tightening at any time) and resolved `OQ-02` (`Status: resolved`, `Owner: plan author`, selecting `lifecycle_automation_policy` in `.aw/config/project.json` and `--policy-allow` / `--policy-deny` CLI override flags).

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: paste `aw show 31dov-jij72` (optionally supplemented by `aw ipd board --set lifepol`) confirming child `31dov-jij72` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `aw show 73gon-zom99` (optionally supplemented by `aw ipd board --set lifepol`) confirming child `73gon-zom99` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `aw show 39jox-yih87` (optionally supplemented by `aw ipd board --set lifepol`) confirming child `39jox-yih87` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `aw show 54rus-hug83` (optionally supplemented by `aw ipd board --set lifepol`) confirming child `54rus-hug83` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `aw show 70suw-bas52` (optionally supplemented by `aw ipd board --set lifepol`) confirming child `70suw-bas52` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: orchestration only.

Execute only after human approval (`Status: approved`) or authorized automated clear (`Status: auto-approved`) and after `aw ipd coverage 64dir-guv21` records that every parent obligation is child-covered. Open questions: none open on this orchestrator (child `31dov-jij72` owns resolved non-blocking `OQ-01` for Section 6.5 default-closed pairs and resolved `OQ-02` for config key and override flag naming). Scope fence (declared `scope_paths` in `.aw/records/meta/64dir-guv21.jsonl`, inspected with `aw show 64dir-guv21`): `.aw/records/plans/pending/20261210-lifepol-00-64dir-guv21-coordinate-set-lifepol-to-implement-the-lifecycle-automation.ipd.md`; justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste the actual command output for any verification claimed in `V-01` through `V-05`; never claim child execution or test success without verifying it on disk. Commit only scoped changes with `aw commit 64dir-guv21 -- <paths>`; never push. Under a managed runner, the runner retires this orchestrator automatically once all five children in `## Child IPDs, sequence, and dependencies` (`31dov-jij72`, `73gon-zom99`, `39jox-yih87`, `54rus-hug83`, `70suw-bas52`) are `executed` on disk; outside a managed runner lane, run `aw ipd begin 64dir-guv21 --actor <agent/model>` before starting and finalize only through `aw ipd finalize 64dir-guv21 --actor <agent/model> --message "<summary>" --apply` after all five children are `executed` and every validation item passes (never use a raw `git mv` to `executed/`).
