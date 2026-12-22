---
id: 86pac-diy28
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/86pac-diy28.jsonl; use `aw show 86pac-diy28`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Complete Stage 2 of the runner-driven tiered plan review (spec 34var-nim29)

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate the five Stage 2 child plans of specification `34var-nim29` (Plan Review Redesign, Section 15 Orders 03, 05-rest, 06, 07, and 08) under Set `revsteps2` following the maintainer's 2026-10-26 BUILD THE REST ruling on Stage 1 pilot `53kuj-pem47` (research report `84yew-jey44`), and confirm that every child reaches `executed`. This orchestrator carries no code, test, or documentation edits of its own.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Children

- [ ] E-01 CONFIRM 79rov-coh11 REACHED executed
  - Depends on: none
  - Expected outcome: `aw find plans 79rov-coh11` shows it under `.aw/records/plans/executed/`.
  - Execution state: pending

- [ ] E-02 CONFIRM 72gor-hay50 REACHED executed
  - Depends on: none
  - Expected outcome: `aw find plans 72gor-hay50` shows it under `.aw/records/plans/executed/`.
  - Execution state: pending

- [ ] E-03 CONFIRM 34daj-tek48 REACHED executed
  - Depends on: none
  - Expected outcome: `aw find plans 34daj-tek48` shows it under `.aw/records/plans/executed/`.
  - Execution state: pending

- [ ] E-04 CONFIRM 63gij-nek86 REACHED executed
  - Depends on: none
  - Expected outcome: `aw find plans 63gij-nek86` shows it under `.aw/records/plans/executed/`.
  - Execution state: pending

- [ ] E-05 CONFIRM 26yaj-mek30 REACHED executed
  - Depends on: E-01
  - Expected outcome: `aw find plans 26yaj-mek30` shows it under `.aw/records/plans/executed/`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `79rov-coh11` | `20261208-revsteps2-01-79rov-coh11-implement-citation-resolver-review-and-begin-integration-and.ipd.md` | Spec `34var-nim29` Section 15 Order 03: advisory `aw check citations` resolver, steps-mode review pre-pass and R1 integration, `aw ipd begin` and execution prompt integration, and spec `41tav-mey84` (`20260802-1904`) Section 10.2 amendment (`34var-nim29 G5`, `34var-nim29 R1`, `34var-nim29 AC-13`). | `executed:53kuj-pem47`, `executed:87poz-yew40`, `executed:17wuj-buc76` |
| 02 | `72gor-hay50` | `20261208-revsteps2-02-72gor-hay50-implement-section-9-4-no-go-clearing-path-with-aw-material-m.ipd.md` | Spec `34var-nim29` Section 15 Order 05 (rest): Section 9.4 `no-go` clearing path with `AW-MATERIAL: yes\|no` marker, reviewed-contract hash and metadata-v2 `scope_paths` test, programmatic `apply_recheck_with_stale_findings` / `recheck_readiness` fast path (`go-pending-approval` or `nogo-recheck-refused`), and targeted Section 8.3 re-review (`34var-nim29 G1`, `34var-nim29 G2`, `34var-nim29 AC-10`). | `executed:53kuj-pem47`, `executed:87poz-yew40`, `executed:89mir-deq42` |
| 03 | `34daj-tek48` | `20261208-revsteps2-03-34daj-tek48-implement-automated-plan-split-step-graph-transfer-and-retir.ipd.md` | Spec `34var-nim29` Section 15 Order 06: automated post-review split step after R6 `no-go`, approved-plan and prior-split refusals, transactional `artifact_meta` graph transfer and rollback, and automatic `RETIRED YYYY-MM-DD: <reason>` header on `aw ipd set superseded` (`34var-nim29 R6`, `34var-nim29 AC-11`, `34var-nim29 AC-12`). | `executed:53kuj-pem47`, `executed:87poz-yew40` |
| 04 | `63gij-nek86` | `20261208-revsteps2-04-63gij-nek86-retire-plan-review-long-workflow-shims-index-installer-entri.ipd.md` | Spec `34var-nim29` Section 15 Order 07: retire `/plan-review-long` from workflows, command shims, skills, `index.md`, `managed-sections.json`, migration inventory, current docs, and tests, verified by scratch-repository installation (`34var-nim29 G1`, `34var-nim29 MD-4`, `34var-nim29 AC-15`). | `executed:53kuj-pem47`, `executed:17wuj-buc76`, `executed:87poz-yew40` |
| 05 | `26yaj-mek30` | `20261208-revsteps2-05-26yaj-mek30-add-read-tree-readme-pointers-to-records-readmes-and-agents.ipd.md` | Spec `34var-nim29` Section 15 Order 08: add read-tree-README pointers and durable citation guidance to `AGENTS.md` (via `agent_workflows/engine.py::agents_pointer_prose` and `tools/regen_agents_block.py`), `.aw/records/README.md`, all eleven tracked tree READMEs, and scaffold templates (`34var-nim29 G5`). | `executed:53kuj-pem47`, `executed:17wuj-buc76`, `executed:79rov-coh11` |

```mermaid
flowchart TD
    S1["Executed Stage 1 Set revsteps (17wuj-buc76, 34xuv-kep69, 87poz-yew40, 89mir-deq42, 53kuj-pem47)"]
    S1 --> C1["01: 79rov-coh11 (Spec Order 03: Citation resolver)"]
    S1 --> C2["02: 72gor-hay50 (Spec Order 05-rest: No-go clearing)"]
    S1 --> C3["03: 34daj-tek48 (Spec Order 06: Split step & RETIRED header)"]
    S1 --> C4["04: 63gij-nek86 (Spec Order 07: Retire /plan-review-long)"]
    S1 --> C5["05: 26yaj-mek30 (Spec Order 08: Records README & AGENTS.md pointers)"]
    C1 --> C5
    C1 --> Orch["00: 86pac-diy28 (Orchestrator rollup)"]
    C2 --> Orch
    C3 --> Orch
    C4 --> Orch
    C5 --> Orch
```

All five Stage 1 plans in Set `revsteps` (`17wuj-buc76`, `34xuv-kep69`, `87poz-yew40`, `89mir-deq42`, `53kuj-pem47`) are already `executed`. Within Set `revsteps2`, Orders 01 through 04 (`79rov-coh11`, `72gor-hay50`, `34daj-tek48`, `63gij-nek86`) may run independently in parallel lanes, while Order 05 (`26yaj-mek30`) executes after `79rov-coh11` so the `aw check citations` command it documents is live before its tests run. Every plan in Set `revsteps2` targets the shipped `45xew-rij49` append-only metadata-log format (spec `34var-nim29` Section 12).

## Completion criteria (the whole Set is done only when)

- The advisory code-citation resolver (`aw check citations`) exists, integrates into review pre-pass/R1 and `aw ipd begin`/execution prompts, amends spec `41tav-mey84` Section 10.2, and satisfies `34var-nim29 AC-13`. Owner: `79rov-coh11`.
- Answering a blocking question on a `reviewed` + `no-go` plan invokes programmatic `apply_recheck_with_stale_findings` / `recheck_readiness(..., apply=True)` with zero review prompts when the `plan-review:` baseline is verified, the reviewed-contract hash and metadata-v2 `scope_paths` are unchanged, and `AW-MATERIAL: no` is returned (clearing to `go-pending-approval` when all clearing conditions hold, or logging `nogo-recheck-refused` otherwise), and dispatches a targeted Section 8.3 re-review otherwise, satisfying `34var-nim29 AC-10`. Owner: `72gor-hay50`.
- An eligible R6 `no-go` split recommendation triggers the automated split step with transactional `artifact_meta` graph transfer, dependent rewriting, rollback on failure, and `RETIRED` banner insertion on `aw ipd set superseded`, while pre-approved and split-born plans are refused, satisfying `34var-nim29 AC-11` and `34var-nim29 AC-12`. Owner: `34daj-tek48`.
- `/plan-review-long` is completely removed from installed workflows, command shims, skills, `index.md`, `managed-sections.json`, migration inventory, current docs, and workflow tests, verified by a fresh scratch-repository installation satisfying `34var-nim29 AC-15`. Owner: `63gij-nek86`.
- `AGENTS.md` (via `agent_workflows/engine.py::agents_pointer_prose` and `tools/regen_agents_block.py`), `.aw/records/README.md`, all eleven tracked tree READMEs, and the matching scaffold templates carry the read-tree-README pointer and durable citation guidance. Owner: `26yaj-mek30`.

## Cross-IPD validation

- Citation resolver CLI contract and documentation agreement: `26yaj-mek30` depends on `executed:79rov-coh11`, and its `V-01`, `V-02`, `V-03`, and `V-04` checks verify that the `aw check citations` pointers added to `AGENTS.md`, `.aw/records/*/README.md`, and `.aw/system/workflows/templates/` match the resolver delivered by `79rov-coh11`.
- Shared review-runner integration across Stage 2 children: `79rov-coh11` (`V-03`, `V-06`) and `72gor-hay50` (`V-02`, `V-03`, `V-05`) run `tests/test_review_sequence.py` and `tests/test_review_sequence_runner.py`, `34daj-tek48` (`V-04`, `V-06`) runs `tests/test_review_split.py` and `tests/test_status_set.py`, and all three run bare `python3 -m pytest` inside their isolated lanes while the runner's merge-and-revalidate gate revalidates each merged child on `main`.
- Clean installation without `/plan-review-long` alongside updated templates and `AGENTS.md`: `63gij-nek86` (`V-05`) and `26yaj-mek30` (`V-04`) each verify fresh scratch-repository installation via `agent_workflows/engine.py::install_into_repo` and bare `python3 -m pytest`.
- Spec `34var-nim29` full-suite closure: once `79rov-coh11`, `72gor-hay50`, `34daj-tek48`, `63gij-nek86`, and `26yaj-mek30` all reach `executed` (together with executed Stage 1 Set `revsteps`), every Stage 1 and Stage 2 acceptance criterion of `34var-nim29` is evidenced by those children's `V-*` records.

## Deferred / out of scope (with reason)

- Optional sized grouping experiment (spec `34var-nim29` Section 13.3 stage 2, carrying `OQ-10`): deferred unless the maintainer later allocates budget and requests a sized run; `single-12` remains the default `complex` variant per `84yew-jey44` and spec Section 13.5.
  - Carrier-Declined: optional follow-up explicitly gated on a separate maintainer request per spec `34var-nim29` Section 13.3 and Section 15 Order 09.
- Switching `--review-mode` CLI default from `single` to `steps` in `agent_workflows/runner_shared.py::add_run_label_flags`: not requested by backlog item `43hiw-kiz68` or spec `34var-nim29` Section 15 Orders 03, 05-rest, 06, 07, and 08.
  - Carrier-Declined: outside the scope of backlog item `43hiw-kiz68`.

## Scope check

- Over-scope: none. This orchestrator performs no edits of its own and tracks only the five Stage 2 child plans in Set `revsteps2`.
- Under-scope: none. All five Stage 2 targets listed in backlog item `43hiw-kiz68` and spec `34var-nim29` Section 15 (Orders 03, 05-rest, 06, 07, and 08) and their remaining acceptance criteria (`34var-nim29 AC-10`, `34var-nim29 AC-11`, `34var-nim29 AC-12`, `34var-nim29 AC-13`, `34var-nim29 AC-15`) are assigned to child plans in the table above.

## Required tests / validation

This orchestrator plan runs no tests of its own. Each child executes its own targeted behavioral test suites, `aw check all`, and bare `python3 -m pytest`: `79rov-coh11` (`V-01` to `V-06`) validates `34var-nim29 AC-13`; `72gor-hay50` (`V-01` to `V-05`) validates `34var-nim29 AC-10`; `34daj-tek48` (`V-01` to `V-06`) validates `34var-nim29 AC-11` and `34var-nim29 AC-12`; `63gij-nek86` (`V-01` to `V-05`) validates `34var-nim29 AC-15`; and `26yaj-mek30` (`V-01` to `V-04`) validates `AGENTS.md` and records README pointers.

## Open questions

### OQ-01: Why does Stage 2 use Set `revsteps2` instead of reusing executed Set `revsteps`?

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Stage 1 Set `revsteps` already has an executed Order-00 orchestrator (`46zoq-jix14`) and executed children at Orders 01, 02, 04, 05, and 09. Per operator instruction on backlog item `43hiw-kiz68`, Stage 2 is authored as a clean short Set `revsteps2` (9 characters, <= 14) with its own Order-00 orchestrator (`86pac-diy28`) and every plan linked to both `--from-backlog 43hiw-kiz68` and `--from-spec 34var-nim29`. Recommendation strength: very strong.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `aw find plans 79rov-coh11` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `aw find plans 72gor-hay50` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `aw find plans 34daj-tek48` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `aw find plans 63gij-nek86` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `aw find plans 26yaj-mek30` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`) of this orchestrator and of each child (with this orchestrator's `OQ-01` resolved and after `79rov-coh11` `OQ-01` is resolved by the maintainer). EXECUTION CONTRACT: this orchestrator performs no code, test, or documentation work of its own; its declared `scope_paths` (inspected via `aw show 86pac-diy28`) covers only this plan file (justify any out-of-scope edit with `--scope-reason` and any unmodified declared path with `--scope-ack`), and each child carries its own scope fence, test evidence, and path-scoped `aw commit`. Under `aw oc run` / `aw agy run`, the runner enforces dependency order and retires this orchestrator automatically once all five children reach terminal status on disk (all five must reach `executed` for Set completion), never via a hand-rolled `git mv`. When executing by hand, execute the children in dependency order, confirm each with `aw find plans <child-id6>`, and paste the actual observed command output into every `V-01` to `V-05` item (hard MUST: never claim a child status you did not observe); once every `V-*` reads `pass` and `aw ipd lint --phase pre-transition` conforms, run `aw ipd finalize 86pac-diy28 --actor <agent/model> --message "<summary>" --apply` and commit only through `aw commit 86pac-diy28 -- <paths>` (never raw `git commit`, never push).
