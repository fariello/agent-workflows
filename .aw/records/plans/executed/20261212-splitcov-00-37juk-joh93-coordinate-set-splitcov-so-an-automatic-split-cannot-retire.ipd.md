---
id: 37juk-joh93
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/37juk-joh93.jsonl; use `aw show 37juk-joh93`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set splitcov so an automatic split cannot retire a plan whose obligations the replacement Set dropped

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate three child Implementation Plan Documents (IPDs) in Set `splitcov` that fix backlog item `27nik-res48`. Today an automatic plan split can retire the original plan to `superseded/` even when the replacement Set dropped part of the original's work, because nothing compares the replacement with the original and a prerequisite counts as carried when any one child names the same target under any condition (findings `78vew-rik42`).
Child `60tay-niz17` adds the deterministic checks: an obligation-by-obligation `## Split coverage` map on the new orchestrator, exact prerequisite edges on every child, and a refusal when the authoring turn edits the original plan file or its metadata log.
Child `80wip-kot49` adds an independent, session-free model judgment of semantic coverage, makes retirement require a current `covered` answer, and preserves the original on every other outcome.
Child `40bas-ted77` amends spec `34var-nim29` Section 10 and Section 14, adds the CHANGELOG entry, and runs whole-Set validation against the backlog Acceptance.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set splitcov children

- [ ] E-01 CONFIRM 60tay-niz17 REACHED executed
  - Depends on: none
  - Expected outcome: Child `60tay-niz17` adds `agent_workflows/split_coverage.py` (`original_obligations`, `parse_split_coverage_table`, `check_obligation_map`), requires every child to carry every original prerequisite edge exactly in `agent_workflows/review_split.py::apply_split_graph_and_retire`, runs the map check from `review_split.validate_split_set` (new keywords `original_text` and `original_id6`, so metadata-log questions are inventoried), refuses a split whose authoring turn changed the original plan file or its metadata log in `agent_workflows/runner_shared.py::_run_post_review_split`, records `coverage_mapping` in the `review-split-failed` and `review-split-completed` events, and adds `tests/test_split_coverage.py` plus `tests/test_review_split.py` cases.
  - Execution state: pending

- [ ] E-02 CONFIRM 80wip-kot49 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `80wip-kot49` adds the split coverage judge (`split_coverage.classify_split_judge_reply`, `SplitCoverageEvidence`, `runner_shared.judge_split_coverage`), calls it in `_run_post_review_split` before the split is applied with fail-closed handling of `uncovered`, `unknown`, and `could-not-ask`, makes `review_split.apply_split_graph_and_retire` refuse without current covered evidence, writes the coverage note on the new orchestrator, builds the judge excerpt from the same obligation inventory as the map check (metadata-log questions included), and adds tests on both the `oc` and `agy` hosts that also assert `From-Spec` is unchanged on every refused split.
  - Execution state: pending

- [ ] E-03 CONFIRM 40bas-ted77 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child `40bas-ted77` amends spec `34var-nim29` Section 10 (map with the own-disposition deferral rule, the original plan and metadata-log unchanged rule, exact edges, Coverage step, fail-closed outcomes, reviewer evidence naming the shipped event keys) and Section 14 (AC-18 to AC-20), adds a `- Fixed:` CHANGELOG bullet, and records whole-Set validation with each backlog `27nik-res48` Acceptance test mapped to a passing test.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `60tay-niz17` | `20261212-splitcov-01-60tay-niz17-map-every-original-plan-obligation-to-the-replacement-set-be.ipd.md` | Adds the obligation inventory and `## Split coverage` map check, exact per-child prerequisite edges, the original-unchanged check, and their tests. | none |
| 02 | `80wip-kot49` | `20261212-splitcov-02-80wip-kot49-judge-split-coverage-with-an-independent-model-and-refuse-re.ipd.md` | Adds the independent model judge, the fail-closed retirement gate inside `apply_split_graph_and_retire`, the durable coverage note, and their tests. | 01 |
| 03 | `40bas-ted77` | `20261213-splitcov-03-40bas-ted77-amend-the-split-step-contract-record-the-change-and-validate.ipd.md` | Amends spec `34var-nim29` Sections 10 and 14, adds the CHANGELOG entry, and runs whole-Set validation. | 02 |

```mermaid
flowchart LR
    B["Backlog 27nik-res48<br/>(bug, blocks next release)"] --> C1["01 60tay-niz17<br/>(map, exact edges, original unchanged)"]
    C1 --> C2["02 80wip-kot49<br/>(independent judge, fail-closed retirement)"]
    C2 --> C3["03 40bas-ted77<br/>(spec 34var-nim29, CHANGELOG, whole-Set validation)"]
```

## Completion criteria (the whole Set is done only when)

- Child `60tay-niz17` is `executed`: an automatic split whose `## Split coverage` map omits or mis-maps an original obligation, defers or declines planned work, or re-homes an original deferral to a different carrier is refused before any record changes; an original deferral keeps its own disposition (its carrier, or Carrier `-` for a row that carried only `Carrier-Declined` or `Carrier-Evidence`); every child carries every original prerequisite edge exactly; and a split whose authoring turn changed the original plan file or its metadata log is refused.
- Child `80wip-kot49` is `executed`: the original is retired only after an independent judge answers `covered` for the current original text, and an `uncovered`, `unknown`, or `could-not-ask` answer, an oversized excerpt, an unsupported host, or stale evidence preserves the original with its provenance, release gate, dependency edges, and dependents unchanged.
- Child `40bas-ted77` is `executed`: spec `34var-nim29` Section 10 and Section 14 describe the shipped behavior and state that structural lint and new-orchestrator coverage are not proof of original coverage, `CHANGELOG.md` has the `- Fixed:` bullet, and whole-Set validation maps every backlog `27nik-res48` Acceptance test to a passing test.

## Cross-IPD validation

- Child `60tay-niz17` provides `split_coverage.py`, `SplitSetValidation.coverage_mapping`, and the `_build_valid_split_set` fixture with a covering map before child `80wip-kot49` adds the judge to the same module and passes the mapping into the judge excerpt and evidence. Owner: `60tay-niz17`.
- Child `80wip-kot49` re-runs `tests/test_review_split.py` and `tests/test_multi_from_backlog_cli_and_runner.py` with every `apply_split_graph_and_retire` caller passing covered evidence, so child `60tay-niz17`'s prerequisite tests still pass under the new retirement gate. Owner: `80wip-kot49`.
- Child `80wip-kot49` builds the `ORIGINAL PLAN` part of `split_coverage.split_judge_excerpt` from the same obligation inventory that `60tay-niz17` checks: `split_coverage.original_obligations` over `open_questions.unified_open_questions(..., artifact_id=original_id6)`. A live open question that exists only in the original's metadata log (`format: v2`) therefore reaches the judge as well as the map check. Parsing open questions from `original_text` alone would omit those questions, which is the defect `60tay-niz17` review finding `PR-001` fixed on the map side. Owner: `80wip-kot49`.
- Child `80wip-kot49`'s refusal tests (its E-04.3 and E-04.4) also assert that a `From-Spec` value on the original stays unchanged on every refused split. Backlog `27nik-res48` Acceptance names provenance, and the existing rollback tests in `tests/test_review_split.py` assert only `from_backlog` and `blocks_release` after a refusal. Without this assertion, `40bas-ted77` E-04.3 cannot map `From-Spec` preservation on refusal to a passing test. Owner: `80wip-kot49`.
- Child `40bas-ted77` writes the spec amendment from the shipped code, and the text matches the review revisions of `60tay-niz17` (its review record, Round 1, findings `PR-002` and `PR-005`): (a) an original deferral keeps its own disposition, meaning the same carrier set, or Carrier `-` for a row that carried only `Carrier-Declined` or `Carrier-Evidence`, and re-homing to another carrier is refused; (b) the split fails when the authoring turn modifies the original plan file or the original's metadata log; (c) the reviewer-evidence paragraph names the event keys as shipped: `coverage_mapping` on `review-split-failed` and `review-split-completed`, and the evidence fields (including `mapping`) on `review-split-coverage-judged`. Its E-04.3 Acceptance map also lists the declined-only deferral case and the metadata-log tamper case. Owner: `40bas-ted77`.
- Child `40bas-ted77` runs the combined suites after both code children and maps each backlog Acceptance test to a named passing test. Owner: `40bas-ted77`.
- Spec-edit acknowledgement: the Set amends spec `34var-nim29` (Section 10 and Section 14). Only `40bas-ted77` edits it. That plan lists the spec file in its `scope_paths` and gives the reason in its spec-sync section, so the runners announce the spec edit before the run and reconcile it at run end. `60tay-niz17` and `80wip-kot49` change behavior that the spec describes, but they do not edit the spec.
- Coordination with plan `54rus-hug83` (Set `lifepol`, `approved`, depends on `executed:39jox-yih87`). That plan gates the Step D retirement call of `apply_split_graph_and_retire` on lifecycle policy site `review_split.retire_original`, and its E-03 adds `tests/test_lifecycle_policy_automated_advances.py`, which calls the function. The `splitcov` checks run before Step A and raise inside the same `try` block. A refusal from either gate therefore rolls back through `rollback_split_artifacts`, in either landing order. The order is not free for tests. After `80wip-kot49` lands, a call without covered `coverage_evidence` raises `split coverage not established` before the policy gate runs. If `80wip-kot49` lands second, its E-03.3 updates every call in `tests/test_lifecycle_policy_automated_advances.py` to pass covered evidence. Owner: `80wip-kot49`, which declares `tests/test_lifecycle_policy_automated_advances.py` in scope for this reason. The opposite order is outside this Set; see `## Deferred / out of scope (with reason)`.

## Deferred / out of scope (with reason)

- Human-approved scope reduction and manual replacement of a rejected plan, the route a refused split leads to, are tracked by backlog `89xag-dey90`.
  - Carrier: 89xag-dey90
- The unidentified example-application records named in backlog `27nik-res48` (`39yif-yiv88`, `72jej-cuz38`, `55yet-heh55`, `76xex-tum59`) are not in this repository and are not modified.
  - Carrier-Declined: the backlog item excludes them; they belong to another repository.
- If plan `54rus-hug83` (Set `lifepol`) executes after `80wip-kot49`, the calls to `apply_split_graph_and_retire` in its new `tests/test_lifecycle_policy_automated_advances.py` need covered `coverage_evidence`. No `splitcov` child can edit a test file that does not exist yet, and this review does not edit the approved plan `54rus-hug83`.
  - Carrier-Declined: no follow-up record is needed. In that order, the runner's merge-and-revalidate gate runs the `54rus-hug83` tests against code that already has the coverage gate, so the missing evidence fails that plan's own validation and its executor sees the `split coverage not established` error.

## Scope check

- Over-scope: this orchestrator owns coordination only and modifies no production code, tests, specifications, or user documentation.
- Under-scope: none. Every Outcome and Acceptance line of backlog `27nik-res48` is assigned to a child: the obligation map, the prerequisite rule, the original-unchanged check, and their tests to `60tay-niz17`; the judge, fail-closed preservation (including `From-Spec` on refusal), evidence recording, and their tests to `80wip-kot49`; the contract text, the statement that lint and new-orchestrator coverage are not proof, and the Acceptance test map to `40bas-ted77`. The approved and split-born refusal cases are existing tests that `60tay-niz17` E-04.4 keeps passing.

## Required tests / validation

This orchestrator runs no tests directly. Child `40bas-ted77` runs whole-Set validation (`tests/test_split_coverage.py`, `tests/test_review_split.py`, `tests/test_multi_from_backlog_cli_and_runner.py`, `tests/test_review_sequence_runner.py`, `tests/test_review_rereview.py`, `tests/test_orchestrator_probe_quotes.py`, bare `python3 -m pytest`, `aw check meta`, `aw sanitize --agent`). `V-01` to `V-03` confirm each child reached `executed`.

## Open questions

None open on this orchestrator. Child `60tay-niz17` owns resolved `OQ-01` (prerequisites go on every child) and `OQ-02` (an automatic split may not defer or decline planned work). Child `80wip-kot49` owns resolved `OQ-01` (an independent model judges, and anything other than a current `covered` answer preserves the original). Child `40bas-ted77` owns resolved `OQ-01` (the spec amendment needs no new spec status transition).

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `aw show 60tay-niz17` confirming child `60tay-niz17` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste `aw show 80wip-kot49` confirming child `80wip-kot49` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded. In that recorded evidence, point to the passing test that shows a `format: v2` open question of the original inside the judge excerpt, and to the refused-split assertions that `From-Spec` stays unchanged.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `aw show 40bas-ted77` confirming child `40bas-ted77` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-04` evidence recorded, including its Acceptance test map. In that recorded Section 10 diff, point to the own-disposition deferral rule (Carrier `-` for a declined-only or evidence-only row), the metadata-log unchanged rule, and the event keys named in the reviewer-evidence paragraph.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: orchestration only.

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after `aw ipd coverage 37juk-joh93` records that every parent obligation is child-covered. Open questions: none open on this orchestrator. Scope fence (declared `scope_paths`, inspect with `aw show 37juk-joh93`): this plan file only; the children own every code, test, spec, and CHANGELOG edit. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 37juk-joh93 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: under `aw oc run` or `aw agy run`, the runner retires this orchestrator to `executed` once every child is terminal on disk, so no agent turn moves it. When the Set is executed by hand, after every child is `executed`, every `V-*` reads `pass`, and `aw ipd lint --phase pre-transition` conforms, run `aw ipd finalize 37juk-joh93 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.
