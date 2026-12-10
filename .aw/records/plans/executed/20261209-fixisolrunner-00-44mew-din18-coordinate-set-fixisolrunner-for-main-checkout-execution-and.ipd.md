---
id: 44mew-din18
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/44mew-din18.jsonl; use `aw show 44mew-din18`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set fixisolrunner for main-checkout execution and local-input staging on attended plans

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

This orchestrator Implementation Plan Document (IPD) coordinates graduated backlog item `61yor-giy46` (`.aw/records/backlog/graduated/20261130-fixisolrunner-01-61yor-giy46-runner-attended-plans-isolated-worktree-missing-st.backlog.md`, `Prevent aw agy run and aw oc run from isolating Attended: required plans that require main-checkout gitignored files`) across three child IPDs in Set `fixisolrunner`. Child `40yav-sod75` (Order 01) registers the optional `main_checkout` (`required`, paired with `attended: required`) and `local_inputs` (list of concrete repo-relative file paths) IPD metadata fields in the metadata registry, schema validator, linter, and authoring/setter Command-Line Interface (CLI). Child `32gob-zos43` (Order 02) implements non-isolated main-checkout execution for `main_checkout: required` attended plans (with hardened-profile, active-peer-driver, and clean-tracked-base fail-closed guards) and read-only `local_inputs` lane staging across `agent_workflows/lane_containment.py`, `agent_workflows/runner_shared.py` (driving both `aw agy run` and `aw oc run`), and `agent_workflows/work_cmd.py` (`aw work begin`). Child `76dar-zut26` (Order 03) amends specification `41tav-mey84` Section 4.4, `DECISIONS.md` D176, and `.aw/records/plans/README.md`, and performs whole-Set automated validation.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set fixisolrunner children

- [ ] E-01 CONFIRM 40yav-sod75 REACHED executed
  - Depends on: none
  - Expected outcome: Child `40yav-sod75` registers `main_checkout` and `local_inputs` in `agent_workflows/artifact_meta.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/ipd_authoring.py`, `agent_workflows/status_set.py`, `agent_workflows/cli.py`, and `agent_workflows/command_surface.py`, updates `tests/test_ipd_schema.py`, and passes all schema, lint, authoring, command-surface, and core tests.
  - Execution state: pending

- [ ] E-02 CONFIRM 32gob-zos43 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `32gob-zos43` implements `stage_local_inputs` and manifest-backed `driver_written_lane_paths` accounting in `agent_workflows/lane_containment.py`, wires `main_checkout: required` non-isolated execution (with hardened-profile and peer-driver guards) and `local_inputs` lane staging into `agent_workflows/runner_shared.py` and `agent_workflows/work_cmd.py`, and proves both `oc` and `agy` runners plus `aw work begin` in `tests/test_attended_session.py` and `tests/test_lane_local_inputs.py`.
  - Execution state: pending

- [ ] E-03 CONFIRM 76dar-zut26 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child `76dar-zut26` amends specification `41tav-mey84` Section 4.4 (recording the note via `aw specs note 41tav-mey84`), adds the dated addendum to `DECISIONS.md` D176, updates `.aw/records/plans/README.md`, and passes whole-Set validation across all targeted tests, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `40yav-sod75` | `20261209-fixisolrunner-01-40yav-sod75-register-main-checkout-and-local-inputs-ipd-metadata-fields.ipd.md` | Registers `main_checkout` and `local_inputs` IPD metadata fields, `IPD-M104` validation rules, `_STATE_FIELD_TO_META` lint wiring, and `--main-checkout` / `--local-inputs` CLI flags with behavioral tests. | none |
| 02 | `32gob-zos43` | `20261209-fixisolrunner-02-32gob-zos43-honor-main-checkout-non-isolated-execution-and-stage-local-i.ipd.md` | Implements `local_inputs` staging and teardown manifest accounting in `lane_containment.py`, `main_checkout: required` non-isolated execution with fail-closed guards in `runner_shared.py`, and parity in `work_cmd.py`, verified across both `oc` and `agy`. | 01 |
| 03 | `76dar-zut26` | `20261209-fixisolrunner-03-76dar-zut26-document-main-checkout-and-local-inputs-in-spec-41tav-mey84.ipd.md` | Amends specification `41tav-mey84` Section 4.4, `DECISIONS.md` D176, and `.aw/records/plans/README.md`, and runs whole-Set validation (`pytest`, `aw check all --agent`, `aw sanitize --agent`). | 02 |

The flowchart below shows the execution order across Set `fixisolrunner`. The table above and `E-01` through `E-03` are normative.

```mermaid
flowchart LR
    B["Backlog 61yor-giy46"] --> C1["01 40yav-sod75 (metadata schema, lint, CLI)"]
    C1 --> C2["02 32gob-zos43 (runner isolation, local_inputs staging, aw work begin)"]
    C2 --> C3["03 76dar-zut26 (spec 41tav-mey84, DECISIONS.md, plans README, whole-Set validation)"]
```

## Completion criteria (the whole Set is done only when)

- `main_checkout` (`required`, paired with `attended: required`) and `local_inputs` (list of concrete repo-relative file paths) are registered in `agent_workflows/artifact_meta.py::REGISTRY["ipd"]`, validated by `agent_workflows/ipd_schema.py` and `agent_workflows/ipd_lint.py`, and exposed on `aw ipd scaffold`, `aw ipd set`, and `aw set` with command-surface parity and behavioral regression tests. Owner: `40yav-sod75`.
- `aw agy run`, `aw oc run` (via `agent_workflows/runner_shared.py`), and `aw work begin` (`agent_workflows/work_cmd.py`) run `main_checkout: required` attended plans directly in the main checkout without worktree isolation (subject to clean-tracked-base, hardened-profile, and active-peer-driver fail-closed guards), keep ordinary `attended: required` plans isolated by default, and stage declared `local_inputs` atomically (`0444` copies with SHA-256 manifest `.aw/state/local-inputs-staged.json` and fail-closed `local-input-missing` refusal) into isolated lane worktrees. Owner: `32gob-zos43`.
- Specification `41tav-mey84` Section 4.4 (with `aw specs note 41tav-mey84`), `DECISIONS.md` D176, and `.aw/records/plans/README.md` document `main_checkout` and `local_inputs`, and whole-Set validation (`pytest`, `aw check all --agent`, `aw sanitize --agent`) passes cleanly. Owner: `76dar-zut26`.

## Cross-IPD validation

- Child `40yav-sod75` establishes the metadata registry entries, `ipd_schema` parsers/validators, `_STATE_FIELD_TO_META` lint wiring, and CLI flags before child `32gob-zos43` consumes them in `lane_containment.py`, `runner_shared.py`, and `work_cmd.py`. Owner: `40yav-sod75`.
- Child `32gob-zos43` runs after `40yav-sod75` and verifies end-to-end `main_checkout: required` non-isolated execution, ordinary `attended: required` isolated execution, fail-closed guards, and `local_inputs` staging and teardown across both `oc` and `agy` runners and `aw work begin`. Owner: `32gob-zos43`.
- Child `76dar-zut26` runs after `32gob-zos43`, reconciles specification `41tav-mey84` Section 4.4, `DECISIONS.md` D176, and `.aw/records/plans/README.md` against the implemented behavior of `40yav-sod75` and `32gob-zos43`, and executes the combined automated validation suite (`tests/test_ipd_schema.py`, `tests/test_ipd_lint.py`, `tests/test_ipd_authoring.py`, `tests/test_command_surface_declarations.py`, `tests/test_cli_dest_shadowing.py`, `tests/test_attended_session.py`, `tests/test_lane_local_inputs.py`, `tests/test_isolation_per_action.py`, `tests/test_attended_first_class_and_drain_fixes.py`, `tests/test_runner_shared.py`, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`). Owner: `76dar-zut26`.

## Deferred / out of scope (with reason)

- Interactive attended session dispatch in `agent_workflows/runners/codex.py` and `agent_workflows/runners/kiro.py`: neither runner currently dispatches `ATTENDED_KEY` to `run_attended_turn`, and backlog `61yor-giy46` scopes the fix to `runner_shared`, `agy`, and `oc` (`codex` and `kiro` automatically inherit `effective_item_isolation` and `stage_local_inputs` via `runner_shared.py::execute_item_core`).
  - Carrier-Declined: out of scope for backlog 61yor-giy46; tracked in `32gob-zos43` Deferred section as a declined extension.

## Scope check

- Over-scope: this orchestrator owns coordination only and modifies no production code, specifications, documentation, or tests.
- Under-scope: none. Every requirement of backlog item `61yor-giy46` is assigned to a child plan in `## Child IPDs, sequence, and dependencies` (`40yav-sod75`, `32gob-zos43`, or `76dar-zut26`).

## Required tests / validation

This orchestrator runs no tests directly. Child `40yav-sod75` validates metadata registry, schema, lint, CLI authoring/setters, and command-surface tests (`tests/test_ipd_schema.py`, `tests/test_ipd_lint.py`, `tests/test_ipd_authoring.py`, `tests/test_command_surface_declarations.py`, `tests/test_cli_dest_shadowing.py`, `tests/test_attended_first_class_and_drain_fixes.py`, bare `python3 -m pytest`, `aw check meta`); child `32gob-zos43` validates runner isolation, fail-closed guards, `local_inputs` staging and teardown, and `aw work begin` across both `oc` and `agy` (`tests/test_attended_session.py`, `tests/test_lane_local_inputs.py`, `tests/test_isolation_per_action.py`, `tests/test_attended_first_class_and_drain_fixes.py`, `tests/test_runner_shared.py`, bare `python3 -m pytest`, `aw check meta`); and child `76dar-zut26` performs the final whole-Set validation across all targeted test modules, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`.

## Open questions

None. All three child scopes, dependency edges, isolation defaults (`DECISIONS.md` D176, `GEMINI.md` Rule 1), and fail-closed guards are established from backlog item `61yor-giy46` and repository evidence.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: pasted `aw show 40yav-sod75` (or `aw ipd board --set fixisolrunner`) confirming child `40yav-sod75` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: pasted `aw show 32gob-zos43` (or `aw ipd board --set fixisolrunner`) confirming child `32gob-zos43` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: pasted `aw show 76dar-zut26` (or `aw ipd board --set fixisolrunner`) confirming child `76dar-zut26` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-04` evidence recorded.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: orchestration only.

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/44mew-din18.jsonl`) and after `aw ipd coverage 44mew-din18` records that every parent obligation is child-covered. Open questions: none. Note for Set execution: children `40yav-sod75` and `32gob-zos43` are unattended-runnable in sequence (`32gob-zos43` depends on `40yav-sod75`); child `76dar-zut26` depends on `32gob-zos43` and edits implemented specification `41tav-mey84`, so unattended execution of `76dar-zut26` may require `--ack-spec-edits <justification>` per specification `76hik-sih74` Section 2.5c.

Scope fence (declared in `.aw/records/meta/44mew-din18.jsonl`): `.aw/records/plans/pending/20261209-fixisolrunner-00-44mew-din18-coordinate-set-fixisolrunner-for-main-checkout-execution-and.ipd.md`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command output verifying child statuses into `V-01` through `V-03`; never claim child execution without verifying it on disk.

Commits: commit only scoped changes through `aw commit 44mew-din18 -- <paths>`; never push, never tag.

Lifecycle: under a managed runner, the runner retires this orchestrator automatically once all three children (`40yav-sod75`, `32gob-zos43`, `76dar-zut26`) reach a terminal status (`executed`, `superseded`, or `not-executed`) on disk; outside a managed runner, finalize only through `aw ipd finalize 44mew-din18 --actor <agent/model> --message <summary> --apply` after all three children are `executed`, every `V-*` is `pass`, and `aw ipd lint --phase pre-transition` conforms (never use raw `git mv` to `executed/`).
