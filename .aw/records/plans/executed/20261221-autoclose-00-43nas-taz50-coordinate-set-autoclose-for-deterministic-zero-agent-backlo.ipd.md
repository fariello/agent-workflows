---
id: 43nas-taz50
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/43nas-taz50.jsonl; use `aw show 43nas-taz50`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set autoclose for deterministic zero-agent backlog and spec auto-closeout

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate four child Implementation Plan Documents (IPDs) in Set `autoclose` to deliver backlog item `24nub-wum69` (deterministic, zero-agent backlog and specification auto-closeout across both direct `aw ipd` lifecycle commands and managed runners).
Child `62gey-hos57` moves `spec:*->implemented` from `CONTRACT_CLOSED_TRANSITIONS` to policy condition `C-7`, enforces the fail-closed `AW_EXECUTION_ROLE=worker` (C-8) guard on `spec:*->implemented` in `agent_workflows/status_set.py`, amends specification `96neb-muh63`, and updates the lifecycle-policy test suite.
Child `17kad-cid50` implements the pure-graph deterministic closeout engine in `agent_workflows/autoclose.py`, registers its three `AUTOMATED_TRANSITION_INVENTORY` sites in `agent_workflows/lifecycle_policy.py`, and proves all eligibility, replacement-graph, cascade, and fail-closed refusal behaviors in `tests/test_autoclose_engine.py`.
Child `24miw-ken50` wires `autoclose.run_autoclose_for_plan` into direct `aw ipd finalize`, `ipd_lifecycle.retire_orchestrator`, and `aw ipd set superseded` / `aw ipd set not-executed` with `--no-auto-close` opt-out and behavioral tests in `tests/test_autoclose_lifecycle_hooks.py`.
Child `35qif-yar39` integrates deterministic backlog and spec auto-closeout across `agent_workflows/runner_shared.py`, synchronizes `agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, `.aw/records/specs/README.md`, `docs/artifact-lifecycles.md`, and `docs/cli-output-contract.md`, adds `tests/test_autoclose_runner.py`, and executes whole-Set validation (`mypy`, bare `pytest`, scoped `aw check plans`, `aw specs check 96neb-muh63`, and `aw sanitize --agent`).

```mermaid
flowchart LR
    C1["62gey-hos57: Policy C-7 alignment, worker-role guard, spec 96neb-muh63 amendment"] --> C2["17kad-cid50: agent_workflows/autoclose.py engine and inventory registration"]
    C2 --> C3["24miw-ken50: Direct aw ipd finalize, retire_orchestrator, and retirement hooks"]
    C2 --> C4["35qif-yar39: Managed runner hooks, AGENTS.md/docs sync, whole-Set validation"]
    C3 --> C4
```

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set autoclose children

- [ ] E-01 CONFIRM 62gey-hos57 REACHED executed
  - Depends on: none
  - Expected outcome: Child `62gey-hos57` moves `spec:*->implemented` from `CONTRACT_CLOSED_TRANSITIONS` to `C-7` policy governance, enforces the fail-closed `AW_EXECUTION_ROLE=worker` guard in `agent_workflows/status_set.py`, amends specification `96neb-muh63`, updates the four policy/authority test files, and reaches `executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM 17kad-cid50 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `17kad-cid50` implements `agent_workflows/autoclose.py`, registers `autoclose.close_backlog_item`, `autoclose.spec_implementing`, and `autoclose.spec_implemented` in `lifecycle_policy.AUTOMATED_TRANSITION_INVENTORY`, updates `tests/test_lifecycle_policy.py` and `tests/test_lifecycle_policy_inventory.py`, adds `tests/test_autoclose_engine.py`, and reaches `executed`.
  - Execution state: pending

- [ ] E-03 CONFIRM 24miw-ken50 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child `24miw-ken50` wires deterministic auto-closeout into `ipd_lifecycle.finalize`, `ipd_lifecycle.retire_orchestrator`, and `status_set.run_set_command` (`superseded` and `not-executed`), adds `--no-auto-close` in `agent_workflows/cli.py`, adds `tests/test_autoclose_lifecycle_hooks.py`, and reaches `executed`.
  - Execution state: pending

- [ ] E-04 CONFIRM 35qif-yar39 REACHED executed
  - Depends on: E-02, E-03
  - Expected outcome: Child `35qif-yar39` integrates deterministic backlog and spec auto-closeout across `agent_workflows/runner_shared.py`, updates `agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, `.aw/records/specs/README.md`, `docs/artifact-lifecycles.md`, and `docs/cli-output-contract.md`, adds `tests/test_autoclose_runner.py`, passes whole-Set `mypy`, bare `pytest`, scoped `aw check plans`, `aw specs check 96neb-muh63`, and `aw sanitize --agent`, and reaches `executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `62gey-hos57` | `20261221-autoclose-01-62gey-hos57-move-spec-to-implemented-out-of-contract-closed-policy-with.ipd.md` | Moves `spec:*->implemented` out of `CONTRACT_CLOSED_TRANSITIONS` to `C-7` policy, enforces `AW_EXECUTION_ROLE=worker` refusal in `status_set.py`, amends spec `96neb-muh63`, and updates policy tests. | none |
| 02 | `17kad-cid50` | `20261221-autoclose-02-17kad-cid50-implement-shared-zero-agent-deterministic-closeout-engine-an.ipd.md` | Implements shared zero-agent deterministic closeout engine in `agent_workflows/autoclose.py`, registers its three `AUTOMATED_TRANSITION_INVENTORY` sites, and adds `tests/test_autoclose_engine.py`. | `executed:62gey-hos57` |
| 03 | `24miw-ken50` | `20261221-autoclose-03-24miw-ken50-wire-deterministic-auto-closeout-into-direct-aw-ipd-finalize.ipd.md` | Wires deterministic auto-closeout into `ipd_lifecycle.finalize`, `ipd_lifecycle.retire_orchestrator`, and `status_set.run_set_command` (`superseded` and `not-executed`), adds `--no-auto-close`, and adds `tests/test_autoclose_lifecycle_hooks.py`. | `executed:17kad-cid50` |
| 04 | `35qif-yar39` | `20261221-autoclose-04-35qif-yar39-wire-deterministic-auto-closeout-into-managed-runners-update.ipd.md` | Integrates deterministic auto-closeout into `runner_shared.py`, updates `engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, and docs, adds `tests/test_autoclose_runner.py`, and runs whole-Set validation. | `executed:17kad-cid50`, `executed:24miw-ken50` |

## Completion criteria (the whole Set is done only when)

- `spec:*->implemented` is governed under lifecycle policy condition `C-7` (configurable and overridable per `lifecycle_automation_policy`), managed worker lanes (`AW_EXECUTION_ROLE=worker`) remain refused fail-closed on every spec-setter spelling, and specification `96neb-muh63` is amended to match. Owner: `62gey-hos57`.
- `agent_workflows/autoclose.py` evaluates parent backlog items (`from_backlog` and `graduated_to`) and parent specs (`from_spec` and `graduated_to`) over pure tracked metadata, handles `supersedes`/`split_from` replacement graphs and mixed spec->backlog cascades, enforces `check_engine.evaluate_blocking_close`, `specs._deferred_ids_refusal`, and `production_checks.spec_uncited_trace_ids`, fails closed on pending or unreplaced carriers, and registers its three automated sites in `lifecycle_policy.AUTOMATED_TRANSITION_INVENTORY`. Owner: `17kad-cid50`.
- Direct `aw ipd finalize`, `ipd_lifecycle.retire_orchestrator`, `aw ipd set superseded`, and `aw ipd set not-executed` run deterministic zero-agent backlog and spec auto-closeout with `--no-auto-close` opt-out and behavioral tests in `tests/test_autoclose_lifecycle_hooks.py`. Owner: `24miw-ken50`.
- Managed runners (`agent_workflows/runner_shared.py` covering `oc`, `agy`, `codex`, and `kiro`) run deterministic zero-agent backlog and spec auto-closeout across merge, non-isolated, reintegration, retired-lane, and orchestrator-retirement paths without invoking any LLM, agent subprocess, or network call; `agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, `.aw/records/specs/README.md`, `docs/artifact-lifecycles.md`, and `docs/cli-output-contract.md` are synchronized; and `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, scoped `aw check plans`, `aw specs check 96neb-muh63`, and `aw sanitize --agent` pass with 0 regressions. Owner: `35qif-yar39`.

## Cross-IPD validation

- Child `17kad-cid50` registers `autoclose.close_backlog_item`, `autoclose.spec_implementing`, and `autoclose.spec_implemented` against the `C-7` policy contract established by child `62gey-hos57` and verifies `tests/test_lifecycle_policy.py` and `tests/test_lifecycle_policy_inventory.py` pass together. Owner: `17kad-cid50`.
- Child `24miw-ken50` integrates `autoclose.run_autoclose_for_plan` (from child `17kad-cid50`) into `ipd_lifecycle.py`, `status_set.py`, and `cli.py` and proves direct finalize, orchestrator retirement, and plan retirement hooks in `tests/test_autoclose_lifecycle_hooks.py`. Owner: `24miw-ken50`.
- Child `35qif-yar39` integrates `runner_shared.py` with both the engine from child `17kad-cid50` and the `--no-auto-close` / `auto_close=False` flags from child `24miw-ken50`, verifies `tests/test_agents_section_records.py` against `AGENTS.md` and `.aw/system/managed-sections.json`, and runs the combined Set test suite, `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, scoped `aw check plans`, `aw specs check 96neb-muh63`, and `aw sanitize --agent`. Owner: `35qif-yar39`.

## Deferred / out of scope (with reason)

- Retroactive manual or `/aw-drain` closeout of historical already-completed specs or backlog items is operational cleanup outside this Set's code scope and is handled by operators or `/aw-drain` once the deterministic hooks ship.
  - Carrier-Declined: Deliberate non-goal for Set `autoclose`; historical already-completed records are operational cleanup handled by operators or `/aw-drain` after Set `autoclose` closes backlog `24nub-wum69`, not a tracked code obligation.

## Scope check

- Over-scope: this orchestrator owns coordination only and modifies no production code, tests, specifications, or user documentation.
- Under-scope: none. Every problem statement, expected outcome, and acceptance criterion of backlog `24nub-wum69` is assigned to a child plan in this Set.

## Required tests / validation

- This orchestrator runs no tests directly. Child `62gey-hos57` runs policy/authority validation, child `17kad-cid50` runs `tests/test_autoclose_engine.py` and `tests/test_lifecycle_policy_inventory.py`, child `24miw-ken50` runs `tests/test_autoclose_lifecycle_hooks.py`, and child `35qif-yar39` runs the combined whole-Set measurement (`tests/test_autoclose_engine.py`, `tests/test_autoclose_lifecycle_hooks.py`, `tests/test_autoclose_runner.py`, policy and backlog-close suites, `tests/test_agents_section_records.py`, `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, scoped `aw check plans`, `aw specs check 96neb-muh63`, and `aw sanitize --agent`). Owner: `62gey-hos57`, `17kad-cid50`, `24miw-ken50`, `35qif-yar39`.

## Open questions

None open on this orchestrator. Resolved design decisions are recorded on their owning children: child `62gey-hos57` records resolved `OQ-01` (reconciling `spec:*->implemented` with specification `96neb-muh63` Section 6.4 under `C-7` plus the C-8 worker-role invariant), and child `17kad-cid50` records resolved `OQ-01` (retired-carrier replacement rules via `supersedes`/`split_from` and executed-orchestrator Set coverage).

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `aw show 62gey-hos57` confirming child `62gey-hos57` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-04` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `aw show 17kad-cid50` confirming child `17kad-cid50` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `aw show 24miw-ken50` confirming child `24miw-ken50` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-04` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `aw show 35qif-yar39` confirming child `35qif-yar39` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded, including whole-Set `mypy`, bare `pytest`, scoped `aw check plans`, `aw specs check 96neb-muh63`, and `aw sanitize --agent` passing results.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
- Declared scope fence (inspect with `aw show 43nas-taz50`): `.aw/records/plans/pending/20261221-autoclose-00-43nas-taz50-coordinate-set-autoclose-for-deterministic-zero-agent-backlo.ipd.md` only. This orchestrator coordinates Set `autoclose` (`62gey-hos57`, `17kad-cid50`, `24miw-ken50`, `35qif-yar39`) and modifies no production code, tests, specifications, or user documentation directly.
- Open questions: none blocking on this orchestrator (`62gey-hos57` and `17kad-cid50` each carry a resolved non-blocking `OQ-01`; explicit human approval is required before execution because child `62gey-hos57` amends implemented specification `96neb-muh63`).
- Honesty rule: paste observed `aw show <child-id6>` output for `V-01` through `V-04` when verifying manually; never mark a child executed without on-disk terminal status in `.aw/records/plans/executed/`.
- Commit and push rule: commit orchestrator metadata/plan updates only through `aw commit` or `ipd_lifecycle.retire_orchestrator`; never push without explicit human instruction.
- Lifecycle transition: when running in a managed runner, the runner retires this orchestrator automatically to `executed` via `ipd_lifecycle.retire_orchestrator` once all four child plans reach terminal status on disk (no agent turn). When retiring standalone after all four children reach `executed`, run `ipd_lifecycle.retire_orchestrator` rather than moving this plan file manually.
