---
subject: 37juk-joh93
subject_type: ipd
ref: .aw/records/reviews/20261212-splitcov-00-37juk-joh93-coordinate-set-splitcov-so-an-automatic-split-cannot-retire.review.md
---
<!-- aw-managed: review metadata lives in .aw/records/meta/37juk-joh93.jsonl; use `aw show 37juk-joh93`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 37juk-joh93

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal`, child `60tay-niz17` sentence | Refuses when the authoring turn "edits the original" | Names the original plan file or its metadata log | Matches `60tay-niz17` E-03.1 after its review finding `PR-005` (`PR-001`) |
| `E-01` Expected outcome | No `original_id6`, metadata-log comparison, or event mapping | Adds the `original_text`/`original_id6` keywords, the metadata-log comparison, and `coverage_mapping` in both split events | Rollup matches the revised child (`PR-001`) |
| `E-02` Expected outcome | No excerpt-inventory or `From-Spec` duties | Adds the shared obligation inventory for the judge excerpt and `From-Spec` refusal assertions | `PR-002`, `PR-003` |
| `E-03` Expected outcome | Section 10 list without the deferral rule or tamper rule | Adds the own-disposition deferral rule, the metadata-log unchanged rule, and shipped event keys | `PR-004` |
| `## Completion criteria`, `60tay-niz17` bullet | No deferral-disposition or metadata-log condition | Adds re-homing refusal, Carrier `-` for declined-only or evidence-only rows, and the metadata-log condition | `PR-001` |
| `## Cross-IPD validation` | Four bullets; the `54rus-hug83` bullet said "either landing order rolls back the same way" with no test-order consequence | Adds bullets for the excerpt inventory, `From-Spec`, the `40bas-ted77` amendment text, and the spec-edit acknowledgement; rewrites the `54rus-hug83` bullet with its status and dependency and the test-order consequence | `PR-002` to `PR-006` |
| `## Deferred / out of scope (with reason)` | Two rows | Adds the `54rus-hug83`-lands-second row with `Carrier-Declined` | Coverage repair attempt 1 (`PR-006`) |
| `## Scope check`, Under-scope | No original-unchanged, `From-Spec`, or approved/split-born mapping | Assigns each to its child | `PR-003`, `PR-007` |
| `V-02`, `V-03` | Status-only demands | Each also points to the specific recorded evidence for the new cross-plan duties | E/V parity with the revised `E-02` and `E-03` |
| `## Approval and execution gate` | No scope fence, honesty rule, commit and never-push rule, or runner versus manual finalize wording | Full execution contract | S7 gate contract (`PR-008`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. The two `IPD-C802` advisories are in the scaffold's standard validation-rule paragraph, which was left unchanged. | None | None | strong |

### Step R1

- Checked: backlog `27nik-res48` (`.aw/records/backlog/graduated/20261211-revrecover-01-27nik-res48-split-original-coverage.backlog.md`) Problem, Outcome, and Acceptance; findings `78vew-rik42` (the four example-application ids are recorded there as unavailable in this repository); spec `34var-nim29` `## 10. Split step` (steps 1 to 7; step 3 bullet "The original's prerequisites move to the child plans that need them."; step 5 "If step 2 or 3 fails") and `## 14.` AC-11 and AC-12; `agent_workflows/review_split.py::TRANSFER_FIELDS` (`from_backlog`, `from_spec`, `blocks_release`), `review_split.SplitSetValidation` (no `coverage_mapping` today), `review_split.apply_split_graph_and_retire` (prerequisite check "if sig not in child_edge_sigs and sig[3] not in child_target_ids:", Step A to Step D labels, `retire_fn` seam); `review_split._edge_signature`; `agent_workflows/runner_shared.py::_run_post_review_split` (`orig_plan_bytes`, `orig_meta_bytes`, `_record_split_failure`, the single `validate_split_set` and `apply_split_graph_and_retire` call sites); `runner_shared.frozen_retry_budget`, `_host_key_for_labels`, `probe_argv`, `probe_reply_text`, `_assert_probe_spawn_is_permitted`, `ask_orchestrator_probe`, `classify_probe_reply`; `agent_workflows/open_questions.py::unified_open_questions` (legacy-only when no artifact id resolves); `agent_workflows/lifecycle_policy.py` site `review_split.retire_original`; `tests/test_review_split.py` (`_create_plan_record` `from_spec` keyword, rollback tests that assert only `from_backlog` and `blocks_release`); existing test files named in `## Required tests / validation` (all present except `tests/test_split_coverage.py`, which `60tay-niz17` creates); plan `54rus-hug83` E-02.2 and E-03 (status `approved`, `item_dependencies: executed:39jox-yih87`, `39jox-yih87` `approved`); backlog `89xag-dey90` (open); review record of `60tay-niz17` Round 1.
- Every cited symbol, file, record, and section resolved. No citation was rejected.

### Step R2

- Checked: E/V bijection (E-01 to E-03 against V-01 to V-03, one each); `plan_role: orchestrator`, `order: 0`, `set: splitcov`; `scope_paths` (this plan only, correct for orchestration); `item_dependencies: none` (correct: children carry the chain `none`, `executed:60tay-niz17`, `executed:80wip-kot49`); child table rows against each child's id6, filename, order, and dependency; `from_backlog: 27nik-res48`, `blocks_release: next`, `work_kind: bug` on the orchestrator and all three children, so the release gate travels; V-items name `aw show` output, a file and record state, so no runtime-demonstration reachability question arises.
- `IPD-S407`: `aw ipd lint --phase author --agent` and `--phase review-finalize --agent` both returned no `IPD-S407`; zero repair attempts were needed.
- `IPD-S408` coverage repair loop (budget 2):
  - Attempt 0 (before edits): `aw ipd coverage 37juk-joh93 --no-commit --agent` returned `ready: true` (cached).
  - Attempt 1: after the Cross-IPD edits, `aw ipd coverage` returned `coverage-fail`, quoting "If `54rus-hug83` lands second, its tests run against code that already has the coverage gate, so its executor must pass covered evidence in those calls." `review-finalize` lint reported `IPD-S408`. Change: the sentence assigned work to a plan outside the Set, so it was removed from `## Cross-IPD validation` and recorded as a `## Deferred / out of scope (with reason)` row with `Carrier-Declined`, and the tool-written `## Coverage findings` block was removed. Checklist rows: 3 -> 3.
  - Result: `aw ipd coverage` returned `ready: true`, `calls: 1`, recorded as `coverage: pass` in the metadata log. `aw ipd lint --phase review-finalize --agent` returned `outcome: clean`, exit 0, 0 errors, 0 warnings, 2 info `IPD-C802`.
- The gate lacked the scope fence, honesty rule, commit and never-push rule, and finalize ownership (`PR-008`). No disguised human precondition (`IPD-Q502`).

### Step R7

- Checked: the whole Set against backlog `27nik-res48`, including the review revisions to `60tay-niz17` (Round 1, findings `PR-001` to `PR-011`, decisions `D-1` and `D-2`).
- Dependency chain, release gates, and provenance roll up correctly; no execution dependency changed.
- Revisions to `60tay-niz17` that the orchestrator rollup and the siblings had not absorbed:
  - `PR-005` (metadata-log tamper check) and `PR-001` (`original_id6`): missing from the orchestrator Goal, E-01, and completion criteria (`PR-001` of this review).
  - `PR-001` (`v2` questions): `80wip-kot49` E-01.1 builds the judge excerpt from "every live open question heading" with no inventory source, so a `v2`-only question can reach the map check but not the judge (`PR-002`).
  - `PR-002` and `D-1` (own-disposition deferral): `40bas-ted77` E-01.1 still reads "only to the carrier it already had". The `60tay-niz17` spec-sync note tells `40bas-ted77` to cover this, but `40bas-ted77` itself does not. E-01.4 omits the metadata-log tamper case. E-01.5 says both events carry `coverage_mapping`, while `80wip-kot49` E-02.3 records "every field" of the evidence, where the field is `mapping` (`PR-004`).
- Backlog Acceptance "Tests cover ... provenance": no child asserts `From-Spec` on refusal; `40bas-ted77` E-04.3 nonetheless must map it to a passing test (`PR-003`).
- Coordination with `54rus-hug83`: the stated "either landing order rolls back the same way" is true for rollback but omits that the plan landing second must pass covered evidence in its tests (`PR-006`).
- Specification-edit acknowledgement: `40bas-ted77` lists the spec in `scope_paths` and gives the reason in its spec-sync section; the orchestrator did not state it (`PR-005`).
- Sibling plans are reviewed in their own lanes. This review states each cross-plan contract in this plan's `## Cross-IPD validation`, naming the owning child, and does not edit the siblings.

### Step S5

- Checked: the orchestrator's `## Open questions` (none open) and the resolved questions it cites in `60tay-niz17` (OQ-01, OQ-02), `80wip-kot49` (OQ-01), and `40bas-ted77` (OQ-01); questions raised by the findings.
- Each finding was settled from repository evidence: the shipped symbols and the `60tay-niz17` review record. No human decision is needed. The outcome file records no question.
- Every finding is `FIXED`; no escalation is needed. The new `Carrier-Declined` deferred row has a carrier, as `check.ipd-uncarried-obligation` requires.

### Step S6

- Checked: whether review edits added or removed `E-*` or `V-*` items or changed `scope_paths` or `item_dependencies`. They did not. Edits changed text inside existing items and sections, added one deferred row, and extended the gate. Coverage and `review-finalize` lint were re-run on the final text and pass. A search for stale wording ("either landing order rolls back the same way", "edits the original", "## Coverage findings") found none. One pass is sufficient.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | Rollup accuracy | `.aw/records/reviews/20261212-splitcov-01-60tay-niz17-map-every-original-plan-obligation-to-the-replacement-set-be.review.md` Round 1 `PR-001`, `PR-002`, `PR-005`; `runner_shared._run_post_review_split` `orig_meta_bytes` | The orchestrator Goal, E-01, and completion criteria described `60tay-niz17` before its review: no metadata-log tamper check, no `original_id6`, no own-disposition deferral rule, no event mapping. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Goal, E-01 Expected outcome, and the `60tay-niz17` completion criterion now state each revised behavior. |
| PR-002 | HIGH | UNDER-SCOPE | Cross-plan contract | `80wip-kot49` E-01.1 "every live open question heading"; `open_questions.unified_open_questions` returns legacy questions only when no artifact id resolves | The judge excerpt had no stated inventory source, so a `v2` question that exists only in the original's metadata log would be checked by the map but never shown to the semantic judge. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Cross-IPD bullet makes `80wip-kot49` build the excerpt from `split_coverage.original_obligations` over `unified_open_questions(..., artifact_id=original_id6)`; E-02 and V-02 roll it up. |
| PR-003 | MEDIUM | UNDER-SCOPE | Acceptance coverage | `review_split.TRANSFER_FIELDS` includes `from_spec`; `tests/test_review_split.py` rollback assertions check only `from_backlog` and `blocks_release`; `40bas-ted77` E-04.3 "provenance (`From-Backlog`, `From-Spec`) ... preserved on refusal" | No child asserted `From-Spec` preservation on refusal, so the `40bas-ted77` Acceptance map had no test to cite for it. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Cross-IPD bullet assigns the assertion to `80wip-kot49` E-04.3 and E-04.4; Scope check, E-02, and V-02 roll it up. |
| PR-004 | MEDIUM | IN-SCOPE | Spec amendment accuracy | `40bas-ted77` E-01.1 "only to the carrier it already had"; `40bas-ted77` E-01.4 (no metadata-log case); `40bas-ted77` E-01.5 "each carrying `coverage_mapping`"; `80wip-kot49` E-02.3 evidence field `mapping` | The planned spec text would not match `60tay-niz17` after review: it omits the Carrier `-` rule for declined-only or evidence-only rows and the metadata-log refusal, and names an event key the judged event does not carry. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Cross-IPD bullet tells `40bas-ted77` to write (a) to (c) from the shipped code and to add both cases to its Acceptance map; E-03 and V-03 roll it up. |
| PR-005 | LOW | UNDER-SCOPE | Spec-edit acknowledgement | AGENTS.md "A PLAN MAY AMEND A SPEC, AND MUST DECLARE IT"; `aw show 40bas-ted77` `scope_paths` | The orchestrator did not state which child edits spec `34var-nim29` or that the edit is declared. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Cross-IPD bullet names `40bas-ted77` as the only spec editor, its declared scope path, and its spec-sync reason. |
| PR-006 | MEDIUM | IN-SCOPE | Cross-Set coordination | `54rus-hug83` E-03 creates `tests/test_lifecycle_policy_automated_advances.py`; `80wip-kot49` E-03.1 raises "split coverage not established" when `coverage_evidence` is `None` | "Either landing order rolls back the same way" omitted that, after `80wip-kot49` lands, the second-landing plan's tests must pass covered evidence. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | The bullet states both orders; the `54rus-hug83`-second order is a `Carrier-Declined` deferred row, because the merge-and-revalidate gate enforces it and this review does not edit an approved plan in another Set. |
| PR-007 | LOW | IN-SCOPE | Scope check completeness | Backlog `27nik-res48` Acceptance "approved and split-born refusal cases"; `60tay-niz17` E-04.4 | The Under-scope claim did not assign the approved and split-born refusal cases or the original-unchanged check. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Under-scope now assigns each. |
| PR-008 | LOW | IN-SCOPE | Execution contract | `steps/s7-finalize.md` gate requirements | The gate lacked a scope fence, the honesty rule, commit and never-push wording, and runner versus manual finalize ownership. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Gate paragraph extended; it names runner retirement of the orchestrator and `aw ipd finalize` for a manual run. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Where are the cross-plan contracts recorded, given that the sibling plans are reviewed in their own lanes? | In this orchestrator's `## Cross-IPD validation`, each naming its owning child. | Edit `80wip-kot49` and `40bas-ted77` directly (outside this lane's review target, and may conflict with their concurrent review lanes). | `steps/_findings.md` 2.4 "fix it in the owning plan and cross-reference it"; `steps/r7-cross-plan.md`; AGENTS.md shared-checkout rule. | yes |
| D-2 | How is the `54rus-hug83`-lands-second test obligation carried? | A `Carrier-Declined` deferred row: the merge-and-revalidate gate enforces it on that plan's own validation. | Edit approved plan `54rus-hug83` (operator forbids approving and the plan is outside the Set); file a new backlog item (redundant with the gate). | AGENTS.md "merge-and-revalidate gate"; `54rus-hug83` E-05.1 runs `tests/test_lifecycle_policy_automated_advances.py` and `tests/test_review_split.py`, and its V-02 demands that output. | yes |
