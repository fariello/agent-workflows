---
id: 98gas-xek31
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/98gas-xek31.jsonl; use `aw show 98gas-xek31`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set execevidence: enforce IPD-EXEC action receipts and concrete V-evidence

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate three ordered child Implementation Plan Documents (IPDs) in Set `execevidence` to graduate backlog item `98vek-hot86`: enforce `E-*` action receipts or artifact bindings (`IPD-S409`) and concrete, non-gibberish `V-*` evidence validation (`IPD-S410`) in `agent_workflows/ipd_lint.py::check_checkpoint` and `agent_workflows/ipd_lifecycle.py::finalize_precheck`, route both refusals to bounded retry in `agent_workflows/runner_shared.py`, and promote `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE` from `UNBOUND_BY_DEPENDENCY` to `BOUND` in `agent_workflows/run_evidence.py::IPD_EXEC_FINDING_CODES` with full specification and documentation alignment.

```mermaid
flowchart LR
    C1["81poq-zav89 (Order 01): ipd_schema, ipd_lint IPD-S409/IPD-S410, runner_shared retry"] --> C2["99qaf-buc52 (Order 02): ipd_lifecycle candidate bindings and ipd_authoring scaffold"]
    C1 --> C3["25moy-rex59 (Order 03): bind run_evidence, sync specs and docs, whole-Set verify"]
    C2 --> C3
```

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Confirm child plan completion in dependency order

- [ ] E-01 CONFIRM 81poq-zav89 REACHED executed
  - Depends on: none
  - Expected outcome: Child plan `81poq-zav89` resides in `.aw/records/plans/executed/` with `status: executed`, implementing pure action-receipt and concrete-evidence validators in `agent_workflows/ipd_schema.py`, `IPD-S409` and `IPD-S410` pre-transition enforcement in `agent_workflows/ipd_lint.py::check_checkpoint`, retryable refusal routing in `agent_workflows/runner_shared.py`, and unit/regression tests.
  - Execution state: pending

- [ ] E-02 CONFIRM 99qaf-buc52 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child plan `99qaf-buc52` resides in `.aw/records/plans/executed/` with `status: executed`, implementing candidate-state commit and path binding verification in `agent_workflows/ipd_lifecycle.py::finalize_precheck`, `- Action receipt:` scaffolding and sync preservation in `agent_workflows/ipd_authoring.py`, and end-to-end tests.
  - Execution state: pending

- [ ] E-03 CONFIRM 25moy-rex59 REACHED executed
  - Depends on: E-01, E-02
  - Expected outcome: Child plan `25moy-rex59` resides in `.aw/records/plans/executed/` with `status: executed`, binding `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE` in `agent_workflows/run_evidence.py`, updating `tests/test_ipd_exec_finding_codes.py` and `tests/test_all_finding_codes_registry.py`, amending specs `76hik-sih74` and `41tav-mey84` and lifecycle docs, and verifying combined `HEAD`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `81poq-zav89` | `20261230-execevidence-01-81poq-zav89-enforce-e-item-action-receipts-and-concrete-v-evidence-in-ip.ipd.md` | Pure action-receipt and concrete-evidence validators in `ipd_schema`, `IPD-S409`/`IPD-S410` pre-transition checks in `ipd_lint.check_checkpoint`, retry routing and prompt guidance in `runner_shared`, and unit/corpus checks. | none |
| 02 | `99qaf-buc52` | `20261230-execevidence-02-99qaf-buc52-verify-candidate-state-evidence-bindings-in-ipd-lifecycle-an.ipd.md` | Candidate-state commit and path binding verification in `ipd_lifecycle.finalize_precheck`, `- Action receipt:` scaffolding and sync preservation in `ipd_authoring`, and end-to-end finalize tests. | `executed:81poq-zav89` |
| 03 | `25moy-rex59` | `20261230-execevidence-03-25moy-rex59-bind-ipd-exec-e-complete-and-ipd-exec-v-evidence-in-run-evid.ipd.md` | Bind `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE` in `run_evidence`, update registry tests, amend specs `76hik-sih74` and `41tav-mey84` and lifecycle docs, and run whole-Set verification on combined `HEAD`. | `executed:81poq-zav89`, `executed:99qaf-buc52` |

## Completion criteria (the whole Set is done only when)

- Pure action-receipt (`execution_receipt_error`) and concrete-evidence (`validation_evidence_error`) validators ship in `agent_workflows/ipd_schema.py`, `IPD-S409` and `IPD-S410` execute at `pre-transition` in `agent_workflows/ipd_lint.py::check_checkpoint` with zero false positives on December 2026 executed child plans, and `agent_workflows/runner_shared.py::retryable_finalize_finding_codes` routes both codes to bounded retry. Owner: `81poq-zav89`.
- Candidate-state commit and path binding verification runs inside `agent_workflows/ipd_lifecycle.py::finalize_precheck` without invalidating `frozen_region_digest`, and `agent_workflows/ipd_authoring.py` scaffolds `- Action receipt:` on child plans and preserves receipt fields on `aw ipd sync`. Owner: `99qaf-buc52`.
- `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE` are promoted to `BOUND` with `REACHABLE` predicates in `agent_workflows/run_evidence.py::IPD_EXEC_FINDING_CODES` (11/11 `IPD-EXEC-*` `BOUND`, 63/69 `SPEC_76HIK_FINDING_CODES` `BOUND`), finding-code tests and specs `76hik-sih74` and `41tav-mey84` plus lifecycle docs are synced, and combined `HEAD` passes full-suite pytest, `aw check all`, `aw check citations`, and `aw sanitize --agent`. Owner: `25moy-rex59`.

## Cross-IPD validation

- Confirm `agent_workflows/ipd_lint.py::check_checkpoint` (`81poq-zav89`) and `verify_candidate_evidence_bindings` (proposed in `agent_workflows/ipd_lifecycle.py` by `99qaf-buc52`) share one parser (`parse_action_receipt_tokens`, proposed in `agent_workflows/ipd_schema.py`) and emit the same retryable codes (`IPD-S409`, `IPD-S410`) verified by `tests/test_ipd_exec_evidence_checks.py`. Owner: `99qaf-buc52`.
- Confirm all bound predicates named by `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE` in `agent_workflows/run_evidence.py::IPD_EXEC_FINDING_CODES` resolve to shipped functions from `81poq-zav89` and `99qaf-buc52`, pass `prove_predicate_reachability` (`REACHABLE`), and match spec `76hik-sih74` Section 4.6 verbatim in `tests/test_ipd_exec_finding_codes.py` and `tests/test_all_finding_codes_registry.py`. Owner: `25moy-rex59`.
- Confirm combined `HEAD` after `81poq-zav89`, `99qaf-buc52`, and `25moy-rex59` passes bare `python3 -m pytest`, `aw check all`, `aw check citations`, and `aw sanitize --agent`. Owner: `25moy-rex59`.

## Deferred / out of scope (with reason)

- Remaining 6 `UNBOUND-BY-DEPENDENCY` Run-contract `PROMPT-*` finding codes in `agent_workflows/run_evidence.py::SPEC_76HIK_FINDING_CODES` (deferred past release `2.0.0`).
  - Carrier: 24qim-bev60
- Changing the tracked `op: finalize` JSONL schema or SQLite `LOADER_VERSION` in `agent_workflows/artifact_meta.py` (out of scope for backlog `98vek-hot86`, which follows up after structural `op: finalize` shipped via `20pic-dex34` / `34yef-mak44`).
  - Carrier-Declined: backlog `98vek-hot86` limits scope to `ipd_lint.check_checkpoint` and `IPD-EXEC-E-COMPLETE` / `IPD-EXEC-V-EVIDENCE` enforcement without modifying the shipped `op: finalize` JSONL schema.

## Scope check

- Over-scope: none. This orchestrator modifies no product, test, specification, or documentation files; all edits belong to child plans `81poq-zav89`, `99qaf-buc52`, and `25moy-rex59`.
- Under-scope: none. All deliverables required by backlog item `98vek-hot86` and specification `76hik-sih74` Section 4.6 (`IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE`) are assigned to Orders 01 through 03.

## Required tests / validation

This orchestrator executes no tests directly; child plan `25moy-rex59` runs whole-Set verification on combined `HEAD` (9-module targeted pytest run, bare `python3 -m pytest`, `aw check all`, `aw check citations`, and `aw sanitize --agent`), building on unit/corpus checks in `81poq-zav89` and candidate-state/authoring tests in `99qaf-buc52`.

## Open questions

No open questions.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: `aw show 81poq-zav89` reports `status: executed` and the file resides under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: `aw show 99qaf-buc52` reports `status: executed` and the file resides under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: `aw show 25moy-rex59` reports `status: executed` and the file resides under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (orchestrator coordination plan; do not execute product work directly from this plan):

1. **Open questions:** No open questions remain.
2. **Scope fence:** Declared `scope_paths` is `.aw/records/plans/**/20261230-execevidence-00-98gas-xek31-coordinate-set-execevidence-enforce-ipd-exec-action-receipts.ipd.md` (orchestrator coordination only; product, test, spec, and doc edits live in children `81poq-zav89`, `99qaf-buc52`, and `25moy-rex59`). Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. **Honesty rule:** Confirm each child reached `executed` through `aw show <child-id6>` before retiring this orchestrator; never claim un-run tests or un-executed children succeeded.
4. **Path-scoped commits:** Commit only this plan's changed files via `aw commit 98gas-xek31 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without explicit human direction.
5. **Lifecycle transition:** Once all three children (`81poq-zav89`, `99qaf-buc52`, and `25moy-rex59`) reach `executed`, retire this orchestrator via the runner's rollup retirement (`agent_workflows/ipd_lifecycle.py::retire_orchestrator`) or `aw ipd finalize 98gas-xek31 --actor <agent/model> --message "<summary>" --apply`. Never hand-move this file with `git mv`.
