---
id: 24rer-jij55
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/24rer-jij55.jsonl; use `aw show 24rer-jij55`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set planfambls for Set-shared baselines across isolated lane worktrees

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

This orchestrator Implementation Plan Document (IPD) coordinates graduated backlog item `19doz-tev11` (`.aw/records/backlog/graduated/20261124-planfambls-01-19doz-tev11-plan-family-baselines-kept-under-gitignored-aw-sta.backlog.md`) across two child IPDs in Set `planfambls`. Child `65raf-qok76` (Order 01) implements Set-shared baseline staging, write-once integration promotion, manifest-backed lane retention, runner prompt and lifecycle wiring, `aw work begin` parity, and behavioral regression tests. Child `97kaw-naw76` (Order 02) amends specification `50wuq-buw14` Section R5 (`R5.8`), appends the architectural decision to `DECISIONS.md`, updates `.aw/records/plans/README.md`, and performs whole-Set validation.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set planfambls children

- [ ] E-01 CONFIRM 65raf-qok76 REACHED executed
  - Depends on: none
  - Expected outcome: Child `65raf-qok76` implements `stage_set_baselines`, `promote_set_baselines`, and manifest-backed retention accounting in `agent_workflows/lane_containment.py`, wires staging, pure-ASCII lane-relative prompt guidance, and post-integration promotion into `agent_workflows/runner_shared.py` and `agent_workflows/work_cmd.py`, and passes behavioral tests in `tests/test_set_baselines.py` plus the core test suite.
  - Execution state: pending

- [ ] E-02 CONFIRM 97kaw-naw76 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `97kaw-naw76` amends specification `50wuq-buw14` Section R5 (`R5.8`, with `aw specs note 50wuq-buw14`), appends the decision entry to `DECISIONS.md`, updates `.aw/records/plans/README.md`, and passes whole-Set validation across targeted tests, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `65raf-qok76` | `20261210-planfambls-01-65raf-qok76-implement-set-shared-baselines-staging-integration-promotion.ipd.md` | Implements Set-shared baseline staging, write-once integration promotion, and lane retention in `lane_containment.py`, wires runner prompt/lifecycle and `aw work begin`, and adds behavioral tests in `tests/test_set_baselines.py`. | none |
| 02 | `97kaw-naw76` | `20261210-planfambls-02-97kaw-naw76-document-set-shared-baselines-in-spec-50wuq-buw14-decisions.ipd.md` | Amends specification `50wuq-buw14` Section R5 (`R5.8`), records the decision in `DECISIONS.md`, updates `.aw/records/plans/README.md`, and runs whole-Set validation (`pytest`, `aw check all --agent`, `aw sanitize --agent`). | 01 |

The flowchart below shows the execution order across Set `planfambls`. The table above and `E-01` through `E-02` are normative.

```mermaid
flowchart LR
    B["Backlog 19doz-tev11"] --> C1["01 65raf-qok76 (staging, promotion, retention, runners, work begin, tests)"]
    C1 --> C2["02 97kaw-naw76 (spec 50wuq-buw14 R5.8, DECISIONS.md, plans README, whole-Set validation)"]
```

## Completion criteria (the whole Set is done only when)

- Set-shared baselines under `.aw/state/set-baselines/<set_id>/` (backed by `agent_workflows/ipd_lifecycle.py::control_state_dir`) are staged read-only (`0444`) into isolated execute lanes and `aw work begin` worktrees, promoted write-once on successful integration in `execute_item_core`, `retry_deferred_integrations`, and `reintegrate_lane`, accounted for cleanly in `driver_written_lane_paths` and `inventory_lane` (preserving unpromoted, modified, and conflicting files), and verified across both `oc` and `agy` in `tests/test_set_baselines.py`. Owner: `65raf-qok76`.
- Specification `50wuq-buw14` Section R5 (`R5.8`, with `aw specs note 50wuq-buw14` and `aw specs check`), `DECISIONS.md`, and `.aw/records/plans/README.md` document the Set-shared baselines contract, and whole-Set validation (`pytest`, `aw specs check`, `aw check all --agent`, `aw sanitize --agent`) passes cleanly. Owner: `97kaw-naw76`.

## Cross-IPD validation

- Child `65raf-qok76` lands and verifies the runtime Set-shared baselines implementation (`agent_workflows/lane_containment.py`, `agent_workflows/runner_shared.py`, `agent_workflows/work_cmd.py`, and `tests/test_set_baselines.py`) before child `97kaw-naw76` documents it. Owner: `65raf-qok76`.
- Child `97kaw-naw76` runs after `65raf-qok76`, reconciles specification `50wuq-buw14` Section R5 (`R5.8`), `DECISIONS.md`, and `.aw/records/plans/README.md` against the implemented behavior of `65raf-qok76`, and runs the combined validation suite (`tests/test_set_baselines.py`, `tests/test_lane_local_inputs.py`, `tests/test_lane_prompt_purity.py`, `tests/test_driver_prompt_ascii.py`, `tests/test_runner_shared.py`, bare `python3 -m pytest`, `aw specs check`, `aw check all --agent`, and `aw sanitize --agent`). Owner: `97kaw-naw76`.

## Deferred / out of scope (with reason)

- Cross-machine or remote-CI replication of Set baselines via git commits: declined in child `65raf-qok76` to preserve `DECISIONS.md` D92 leak containment and avoid permanent git history bloat.
  - Carrier-Declined: out of scope for backlog 19doz-tev11; recorded in `65raf-qok76` Deferred section.
- Retroactively editing historical executed `metastore` plans (`87gaf-tes26`, `51pen-dov24`, `60cix-dum52`, `65fan-nod14`): declined in child `97kaw-naw76` because executed plans are immutable historical records.
  - Carrier-Declined: executed plans are immutable historical records; recorded in `97kaw-naw76` Deferred section.

## Scope check

- Over-scope: this orchestrator owns coordination only and modifies no production code, specifications, documentation, or tests.
- Under-scope: none. Every requirement of backlog item `19doz-tev11` is assigned to a child plan in `## Child IPDs, sequence, and dependencies` (`65raf-qok76` or `97kaw-naw76`).

## Required tests / validation

This orchestrator runs no tests directly. Child `65raf-qok76` validates Set-shared baseline staging, write-once integration promotion, retention preservation, clean-delta routing, `oc` and `agy` two-plan Set runs, `retry_deferred_integrations`, `reintegrate_lane`, `aw work begin`, and prompt purity (`tests/test_set_baselines.py`, `tests/test_lane_local_inputs.py`, `tests/test_lane_prompt_purity.py`, `tests/test_driver_prompt_ascii.py`, `tests/test_runner_shared.py`, bare `python3 -m pytest`, `aw check meta`). Child `97kaw-naw76` performs the final whole-Set validation across all targeted test modules, bare `python3 -m pytest`, `aw specs check`, `aw check all --agent`, and `aw sanitize --agent`.

## Open questions

None. Both child scopes, the dependency edge (`97kaw-naw76` depends on `executed:65raf-qok76`), and the gitignored lane-shared baseline architecture are established from backlog item `19doz-tev11`, `.aw/.gitignore`, `DECISIONS.md` D92 and D176, specification `50wuq-buw14`, and `agent_workflows/ipd_lifecycle.py::control_state_dir`.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: pasted `aw show 65raf-qok76` (or `aw ipd board --set planfambls`) confirming child `65raf-qok76` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: pasted `aw show 97kaw-naw76` (or `aw ipd board --set planfambls`) confirming child `97kaw-naw76` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-04` evidence recorded.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: orchestration only.

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/24rer-jij55.jsonl`) and after `aw ipd coverage 24rer-jij55` records that every parent obligation is child-covered. Open questions: none. Note for Set execution: child `65raf-qok76` is unattended-runnable first; child `97kaw-naw76` depends on `executed:65raf-qok76` and amends implemented specification `50wuq-buw14`, so unattended execution of `97kaw-naw76` may require `--ack-spec-edits <justification>` per specification `76hik-sih74` Section 2.5c.

Scope fence (declared in `.aw/records/meta/24rer-jij55.jsonl`): `.aw/records/plans/pending/20261210-planfambls-00-24rer-jij55-coordinate-set-planfambls-for-set-shared-baselines-across-is.ipd.md`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command output verifying child statuses into `V-01` and `V-02`; never claim child execution without verifying it on disk.

Commits: commit only scoped changes through `aw commit 24rer-jij55 -- <paths>`; never push, never tag.

Lifecycle: under a managed runner, the runner retires this orchestrator automatically once both children (`65raf-qok76`, `97kaw-naw76`) reach a terminal status (`executed`, `superseded`, or `not-executed`) on disk; outside a managed runner, finalize only through `aw ipd finalize 24rer-jij55 --actor <agent/model> --message <summary> --apply` after both children are `executed`, every `V-*` is `pass`, and `aw ipd lint --phase pre-transition` conforms (never use raw `git mv` to `executed/`).
