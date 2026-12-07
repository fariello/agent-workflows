---
id: 66ziz-zek55
status: auto-approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/66ziz-zek55.jsonl; use `aw show 66ziz-zek55`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Refresh post-approval text and close OQ-03/05/06 in spec 96neb-muh63

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement the post-approval prose refresh and open-question closures handed off by graduated backlog item `89wog-yoq55` (`.aw/records/backlog/graduated/20261025-specaudit-01-89wog-yoq55-96neb-muh63-post-approval-text.backlog.md`) for approved specification `96neb-muh63` (`.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md`), marking Open Questions (OQs) `OQ-03`, `OQ-05`, and `OQ-06` closed per the maintainer's 2026-10-24 `--by-human` approval recorded in `.aw/records/meta/96neb-muh63.jsonl`. This Implementation Plan Document (IPD) preserves every normative requirement, inventory row, and the `approved` status of specification `96neb-muh63`, and leaves authoring the implementing policy-engine plan Set out of scope per the backlog summary and operator scoping instructions.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Refresh stale pre-approval prose in Sections 0, 3.10, and 5.1 through 5.6

- [x] E-01 Refresh all stale pre-approval statements in `.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md` across Sections 0, 3.10, 5, 5.1, 5.5, and 5.6 without changing any normative requirement, inventory row, or status mirror.
  1. In `## 0. What this spec authorizes, and what it does not`, replace `"graduated from this spec once a human has approved it"` with post-approval wording stating that a human approved this spec on 2026-10-24 (recorded in `.aw/records/meta/96neb-muh63.jsonl`) and that implementation remains a separate follow-on Set. Preserve `"THIS SPEC AUTHORIZES NO CODE CHANGE."` and the explanation that Section 3 documents existing behavior while Sections 4 through 8 define requirements for a future implementation.
  2. In `### 3.10 Automated advances added after HEAD 2c316ef0 (re-measured at HEAD ad9213cc6)`, replace `"Whether artifact CREATION by automation belongs on the policy surface is not decided by this spec; it is recorded as OQ-06 (Section 5.7)."` with wording stating that OQ-06 (Section 5.7) closed on the 2026-10-24 approval of this spec, adopting the recommendation that automated artifact creation is out of scope for this spec.
  3. In `## 5. The five design questions, answered`, replace `"two carry the plan's reviewed RECOMMENDATION and are flagged as unattested (Section 5.6)."` with wording stating that the remaining two (`OQ-03` and `OQ-05`) were attested by the maintainer's 2026-10-24 `--by-human` approval of this spec (Section 5.6).
  4. In `### 5.1 Question 1: is the policy keyed per-TRANSITION, per-ARTIFACT-TYPE, or both?`, replace `"FROM OQ-03 (status open, owner maintainer; the recommendation, not an attested ruling)."` (preserving markdown formatting around tokens) with wording marking `OQ-03` `closed` and stating that the maintainer attested the reviewed recommendation on 2026-10-24 via `--by-human` approval of this spec (Sections 5.6 and 5.7).
  5. In `### 5.5 Question 5: does the policy govern retirement and reversal?`, replace `"FROM OQ-05 (status open, owner maintainer; the recommendation, not an attested ruling)."` with wording marking `OQ-05` `closed` and stating that the maintainer attested the reviewed recommendation on 2026-10-24 via `--by-human` approval of this spec (Sections 5.6 and 5.7).
  6. In `### 5.6 Attestation status of these five answers`:
     - Update the `1 (key shape)` table row from `OQ-03, open` and `NO. This is the plan's reviewed recommendation` to `OQ-03, closed` and `YES, 2026-10-24 (spec approval via aw set --by-human; adopted the reviewed recommendation)`.
     - Update the `5 (retirement/reversal scope)` table row from `OQ-05, open` and `NO. This is the plan's reviewed recommendation` to `OQ-05, closed` and `YES, 2026-10-24 (spec approval via aw set --by-human; adopted the reviewed recommendation)`.
     - Replace the paragraph beginning `"THIS TABLE IS WHY THE SPEC IS NOT YET approved"` with post-approval text stating that all five answers are now attested by the maintainer (`OQ-01` and `OQ-02` on 2026-09-08; `OQ-04` on 2026-09-10; `OQ-03` and `OQ-05` on 2026-10-24 via `--by-human` approval recorded in `.aw/records/meta/96neb-muh63.jsonl`), and noting that `OQ-06` closed on the same 2026-10-24 approval (Section 5.7).
  7. Leave the YAML front matter (`id: 96neb-muh63`, `status: approved`), `## Constrained-by` blocks, Sections 1 through 3.9, Section 4, Sections 5.2 through 5.4, Section 6, Section 7, Section 8, Section 9, and Section 10 unchanged.
  - Depends on: none
  - Expected outcome: Sections 0, 3.10, 5, 5.1, 5.5, and 5.6 of `.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md` accurately reflect the 2026-10-24 `--by-human` approval and contain none of the stale pre-approval phrases (`THIS TABLE IS WHY THE SPEC IS NOT YET`, `flagged as unattested`, `not an attested ruling`, `once a human has approved it`, or `open` on `OQ-03`/`OQ-05`), while all normative requirements and `status: approved` remain unchanged.
  - Execution state: performed

### Task group 2: Close OQ-03, OQ-05, and OQ-06 in Section 5.7 and proofread edited passages

- [x] E-02 Update `### 5.7 Open questions carried by this spec` in `.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md` to record `OQ-03`, `OQ-05`, and `OQ-06` as closed on 2026-10-24 approval, then proofread every edited passage against `.aw/system/workflows/technical-writing/technical-writing.md`.
  1. Replace the Section 5.7 introductory paragraph so it states in past tense that all three open questions had owner `maintainer`, carried recorded recommendations, and were closed on 2026-10-24 by the maintainer's `--by-human` approval of specification `96neb-muh63` (recorded in `.aw/records/meta/96neb-muh63.jsonl`), which adopted each recommendation.
  2. Update the `OQ-03` bullet to mark `Status: closed (2026-10-24, spec approval via aw set --by-human)` and state that the `(artifact-type, transition)` pair (Section 5.1) is adopted.
  3. Update the `OQ-05` bullet to mark `Status: closed (2026-10-24, spec approval via aw set --by-human)` and state that both retirement and reversal are adopted as in scope, with reversal permissive by default (Section 5.5), preserving the supporting note referencing Section 3.10 rows `A-3` and `A-4`.
  4. Update the `OQ-06` bullet to mark `Status: closed (2026-10-24, spec approval via aw set --by-human; raised by the 2026-10-15 spec review, finding SR-004)` and replace `"Closing evidence: a maintainer ruling, or approval of this spec (which adopts the recommendation). Until closed, the implementing Set MUST NOT add creation to the policy surface on its own authority."` with the adopted disposition: automated artifact creation (`aw ipd scaffold`, `aw backlog new` performed by `runner_shared.perform_coordinator_proposal_file`) is out of scope for this spec because creation writes an initial status, asserts no advance, and is already attributed by actor; the implementing Set must not add artifact creation to the policy surface under this spec, and the topic is revisited only if a creation route is found that writes a status past the type's initial one.
  5. Proofread every section touched by `E-01` and `E-02` against all twelve requirements of `.aw/system/workflows/technical-writing/technical-writing.md`, verifying consistent terminology, clear actor and action, preserved obligations and exact identifiers, and no remaining pre-approval contradictions across Sections 0 through 10.
  - Depends on: E-01
  - Expected outcome: Section 5.7 records `OQ-03`, `OQ-05`, and `OQ-06` as `closed` on 2026-10-24 with their adopted recommendations and closing evidence, contains none of `Closes on approval` or `Until closed`, and all edited passages conform to `.aw/system/workflows/technical-writing/technical-writing.md`.
  - Execution state: performed

### Task group 3: Append workflow-history note to specification 96neb-muh63 metadata log

- [x] E-03 Record the post-approval text refresh in `.aw/records/meta/96neb-muh63.jsonl` via `aw specs note` without changing specification `96neb-muh63`'s `approved` status.
  1. Run `aw specs note .aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md --message "Post-approval text refresh (plan 66ziz-zek55, backlog 89wog-yoq55): updated stale pre-approval prose in Sections 0, 3.10, 5, 5.1, 5.5, and 5.6 and marked OQ-03, OQ-05, and OQ-06 closed in Section 5.7 per the 2026-10-24 --by-human approval; normative requirements and approved status unchanged."`.
  2. Confirm via `aw show 96neb-muh63 --history` and `git diff .aw/records/meta/96neb-muh63.jsonl` that `agent_workflows/specs.py::run_note` appended one `op: "note"` event, left `.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md` in `approved/` with `status: approved`, and did not invoke `aw specs set` or `--by-human`.
  - Depends on: E-02
  - Expected outcome: `.aw/records/meta/96neb-muh63.jsonl` records the post-approval text-refresh note event citing plan `66ziz-zek55` and backlog `89wog-yoq55`, and specification `96neb-muh63` remains `approved` at its current path.
  - Execution state: performed

### Task group 4: Validate and commit path-scoped changes

- [x] E-04 Run spec conformance, targeted citation tests, the bare full test suite, repository checks, and leak sanitization, then commit strictly the scoped files through `aw commit`.
  1. Run `aw specs check 96neb-muh63` and confirm exit code 0 (`all specs conform`).
  2. Run `python3 -m pytest tests/test_check_engine_test_citation.py tests/test_spec_path_citations.py tests/test_spec_citation_anchors.py` and confirm zero failures.
  3. Run the full test suite bare via `python3 -m pytest` (or `aw suite`; never pass `-n0`, extra `-q`, or `-p no:randomly`) and confirm zero failures.
  4. Run `aw check all --agent` and confirm `"error": 0` in `findings_by_severity` with zero findings on `66ziz-zek55`, `96neb-muh63`, or `89wog-yoq55` (noting `aw check all --agent` may exit 1 solely on pre-existing unrelated warnings such as `check.system-layout-missing` on `.aw/system/layout.json`); run `aw sanitize --agent` and confirm `outcome: clean` (`findings: 0`).
  5. Verify `git status --short` contains only `.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md`, `.aw/records/meta/96neb-muh63.jsonl`, and this plan file, then commit via `aw commit 66ziz-zek55 -- .aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md .aw/records/meta/96neb-muh63.jsonl .aw/records/plans/pending/20261207-spec96text-01-66ziz-zek55-refresh-post-approval-text-and-close-oq-03-05-06-in-spec-96n.ipd.md` (never push).
  - Depends on: E-03
  - Expected outcome: `aw specs check 96neb-muh63` exits 0, targeted spec-citation tests and the bare full test suite pass with zero failures, `aw check all --agent` reports `"error": 0` with zero findings on `66ziz-zek55`, `96neb-muh63`, or `89wog-yoq55`, `aw sanitize --agent` reports `outcome: clean` (`findings: 0`), and the commit contains only the two declared `scope_paths` plus this plan file.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Specification `96neb-muh63` lives at `.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md` with YAML front-matter mirror `id: 96neb-muh63` and `status: approved`. Its append-only metadata log `.aw/records/meta/96neb-muh63.jsonl` records maintainer approval on `2026-10-24` (`- 2026-10-24 approved (aw set, --by-human): status set to approved`).
- `agent_workflows/specs.py::run_note` (`aw specs note <path> --message <msg>`) appends an `op: "note"` event directly to `.aw/records/meta/<id6>.jsonl` without altering the spec's status, moving the file, adding an inline workflow-history heading, or creating a git commit.
- `agent_workflows/check_engine.py::check_plan_spec_link_missing` exempts a pending plan that cites a spec id6 when that spec's repo-relative file path appears literally in `scope_paths`. Omitting `From-Spec: 96neb-muh63` on this text-refresh plan avoids falsely marking `66ziz-zek55` as an implementing graduation carrier of specification `96neb-muh63`.
- Because this plan declares a `.spec.md` file in `scope_paths`, unattended runner execution triggers the spec-edit acknowledgement gate (`agent_workflows/runner_shared.py::enforce_spec_edit_ack_gate`, satisfied by `--ack-spec-edits` or interactive confirmation).
- Run the full test suite bare with `python3 -m pytest` (or `aw suite`; never pass `-n0`, extra `-q`, or `-p no:randomly`). Commit only through `aw commit <plan-id> -- <paths>`.

## Findings

| Finding | Source checked | Observed state on `main` | Impact on this plan |
|---|---|---|---|
| Spec `96neb-muh63` was approved on 2026-10-24 by the maintainer | `.aw/records/meta/96neb-muh63.jsonl`, `aw show 96neb-muh63` | Status is `approved` under `.aw/records/specs/approved/`, with legacy history line `- 2026-10-24 approved (aw set, --by-human): status set to approved` and review round 1 recorded `2026-10-16` (`REVIEWED - OPEN QUESTIONS`; dated `2026-10-15` in the spec body prose). | All three post-approval OQ closures and text updates cite the recorded 2026-10-24 `--by-human` approval; `96neb-muh63` stays `approved`. |
| Section 5.6 still declares the spec not yet approved and lists `OQ-03` and `OQ-05` as open and unattested | `.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md` (`### 5.6 Attestation status of these five answers`) | Table rows for Question 1 (`OQ-03`) and Question 5 (`OQ-05`) read `open` / `NO. This is the plan's reviewed recommendation`, followed by `"THIS TABLE IS WHY THE SPEC IS NOT YET approved..."`. | Update both table rows and replace the stale paragraph in `E-01`. |
| Sections 0, 3.10, 5, 5.1, and 5.5 still carry matching pre-approval phrasing | `.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md` (`## 0`, `### 3.10`, `## 5`, `### 5.1`, `### 5.5`) | Section 0 says `"once a human has approved it"`; Section 3.10 says automated artifact creation `"is not decided by this spec; it is recorded as OQ-06 (Section 5.7)"`; Section 5 intro says `"two carry the plan's reviewed RECOMMENDATION and are flagged as unattested (Section 5.6)"`; Sections 5.1 and 5.5 still mark `OQ-03` and `OQ-05` `status open` and `"not an attested ruling"`. | Refresh all five passages consistently in `E-01` so no section contradicts Section 5.6 or Section 5.7. |
| Section 5.7 still lists `OQ-03`, `OQ-05`, and `OQ-06` as open pending approval | `.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md` (`### 5.7 Open questions carried by this spec`) | Intro states `"each is closed either by the maintainer's approval attestation..."`; `OQ-03` and `OQ-05` say `"Closes on approval"`; `OQ-06` says `"Until closed, the implementing Set MUST NOT add creation to the policy surface on its own authority."`. | Mark `OQ-03`, `OQ-05`, and `OQ-06` `closed` on 2026-10-24 with adopted recommendations and preserved constraints in `E-02`. |
| No test pins stale pre-approval wording in `96neb-muh63`, and `aw specs check 96neb-muh63` currently passes | `git grep` over `tests/` and `agent_workflows/`, `aw specs check 96neb-muh63`, `aw check all --agent` | Zero test references to `96neb-muh63` text; `aw specs check 96neb-muh63` reports `all specs conform`; `aw check all --agent` reports zero findings on `96neb-muh63` or `89wog-yoq55`. | No test edits are needed; verify conformance after editing via `aw specs check 96neb-muh63`, targeted citation tests, bare full `pytest`, `aw check all --agent`, and `aw sanitize --agent` in `E-04`. |

### Specification `96neb-muh63` approval and open-question disposition boundary

The state diagram below shows how specification `96neb-muh63` stays `approved` (with downstream `implementing` and `implemented` transitions out of scope) while `E-01` through `E-03` reconcile its text and open questions (`OQ-03`, `OQ-05`, `OQ-06`) with the 2026-10-24 maintainer approval. The text in `E-01` through `E-03` and `## Deferred / out of scope (with reason)` is normative.

```mermaid
stateDiagram-v2
    state "Spec 96neb-muh63 lifecycle" as spec_life {
        state "to-review" as to_review
        [*] --> to_review: 2026-09-20 authored
        to_review --> reviewed: 2026-10-16 /spec-review (OQ-06 raised)
        reviewed --> approved: 2026-10-24 aw set --by-human
        approved --> approved: E-01..E-03 refresh prose, close OQ-03/05/06, aw specs note
        approved --> implementing: out of scope (future policy-engine plan Set)
        implementing --> implemented: out of scope (post-execution closure)
    }
    state "OQ-03, OQ-05, OQ-06 text state" as oq_life {
        state "open (stale pre-approval prose)" as oq_open
        state "closed (2026-10-24 approval adopted recommendation)" as oq_closed
        [*] --> oq_open: current text in Sections 3.10, 5.1, 5.5, 5.6, 5.7
        oq_open --> oq_closed: E-01 and E-02 update prose and Section 5.7
    }
```

## Proposed changes (ordered, validatable)

1. **`.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md` (`E-01`)**: Update stale pre-approval statements in Sections 0, 3.10, 5 (intro), 5.1, 5.5, and 5.6 (both table rows and summary paragraph) to reflect the 2026-10-24 `--by-human` approval without changing any normative requirement or status mirror.
2. **`.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md` (`E-02`)**: Update Section 5.7 to mark `OQ-03`, `OQ-05`, and `OQ-06` closed on 2026-10-24 with their adopted recommendations and closing evidence, then proofread all edited passages per `.aw/system/workflows/technical-writing/technical-writing.md`.
3. **`.aw/records/meta/96neb-muh63.jsonl` (`E-03`)**: Append a dated workflow-history note via `aw specs note` recording the post-approval text refresh while keeping specification `96neb-muh63` at `status: approved`.
4. **Validation and commit (`E-04`)**: Run `aw specs check 96neb-muh63`, targeted spec-citation pytest files, bare full `python3 -m pytest` (or `aw suite`), `aw check all --agent`, and `aw sanitize --agent`, then commit strictly the scoped files and this plan file through `aw commit 66ziz-zek55`.

## Deferred / out of scope (with reason)

- Authoring or implementing the policy-engine plan Set (`policy.lifecycle.allow_auto_transitions`, single `PERMIT`/`REFUSE`/`PERMIT-WITH-ATTESTATION` predicate, widened `TRANSITION_AUTHORITY`): explicitly out of scope per backlog `89wog-yoq55`'s summary (`Refresh spec 96neb-muh63 text after approval (stale 'not yet approved' and open OQ-03/05/06)`) and operator scoping instructions restricting this plan strictly to refreshing stale pre-approval text and closing `OQ-03`/`OQ-05`/`OQ-06`.
  - Carrier-Declined: Approved specification `96neb-muh63` itself remains in `.aw/records/specs/approved/` as the authoritative live source for graduating the implementing plan Set directly (`aw <host> run 96neb-muh63` / `aw plan 96neb-muh63`) once its post-approval prose is clean.
- Re-measuring Section 3's code inventory (`agent_workflows/oc_runipd.py`, `agy_runipd.py`, `runner_shared.py` symbols and line hints) or refreshing `## Constrained-by` status labels (for example, `95mon-hep29` transitioned from `approved` to `implemented` on 2026-12-07): not part of `96neb-muh63`'s pre-approval text drift, and Section 3.10 plus Section 9 criterion 14 already require the future implementing Set to re-run the Section 3.9 exhaustiveness search at its own `HEAD`.
  - Carrier-Declined: Already owned by the future implementing plan Set per Section 3.10 and Section 9 criterion 14; editing unrelated sections widens blast radius beyond the backlog summary.
- Changing specification `96neb-muh63`'s status (`approved` -> `implementing` or `implemented`) or modifying any normative requirement in Sections 4, 6, 7, 8, 9, or 10: no policy-engine code is written by this plan, and this text refresh changes zero requirements.
  - Carrier-Declined: Lifecycle status advances occur only when the future implementing Set graduates (`implementing`) and finishes verified execution (`implemented`).
- Updating `CHANGELOG.md`: refreshing internal specification prose after approval introduces no user-facing command-line interface (CLI) or runtime behavior change.
  - Carrier-Declined: Internal specification maintenance does not warrant a user-facing changelog entry.

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md` and `.aw/records/meta/96neb-muh63.jsonl` (plus this plan file during execution).
- Under-scope: none. Every stale pre-approval passage in specification `96neb-muh63` (Sections 0, 3.10, 5, 5.1, 5.5, and 5.6) and all three open questions (`OQ-03`, `OQ-05`, and `OQ-06` in Section 5.7) are updated, recorded via `aw specs note`, and verified.

## Required tests / validation

1. Spec conformance check: `aw specs check 96neb-muh63` (exit code 0, `all specs conform`).
2. Targeted spec-citation and anchor tests: `python3 -m pytest tests/test_check_engine_test_citation.py tests/test_spec_path_citations.py tests/test_spec_citation_anchors.py` (0 failures).
3. Full test suite: bare `python3 -m pytest` (or `aw suite`; never pass `-n0`, extra `-q`, or `-p no:randomly`) (0 failures).
4. Repository conformance and leak checks: `aw check all --agent` (`"error": 0` in `findings_by_severity` with zero findings on `66ziz-zek55`, `96neb-muh63`, or `89wog-yoq55`, allowing exit 1 solely on pre-existing unrelated warnings such as `check.system-layout-missing`) and `aw sanitize --agent` (`outcome: clean`, `findings: 0`).

## Spec / documentation sync

Specification `96neb-muh63` (`.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md`) is the direct edit target of `E-01` and `E-02`, with its workflow-history note appended to `.aw/records/meta/96neb-muh63.jsonl` via `aw specs note` in `E-03`. Specification `96neb-muh63` remains `approved` with all normative requirements intact. No user-facing documentation changes.

## Open questions

### OQ-01: Should this plan also author the implementing policy-engine plan Set mentioned in the final sentence of backlog item `89wog-yoq55`?

- Blocking: no
- Status: resolved
- Owner: author
- Resolution or deferral rationale: Resolved as no per backlog item `89wog-yoq55`'s `## Summary` (`Refresh spec 96neb-muh63 text after approval (stale 'not yet approved' and open OQ-03/05/06)`) and the operator's explicit scoping instruction for `89wog-yoq55` (scope strictly to refreshing stale pre-approval text and closing `OQ-03`/`OQ-05`/`OQ-06` in spec `96neb-muh63`). The implementing policy-engine plan Set graduates separately from approved specification `96neb-muh63`.

### OQ-02: Should this plan carry `From-Spec: 96neb-muh63` in its metadata?

- Blocking: no
- Status: resolved
- Owner: author
- Resolution or deferral rationale: Resolved as no from codebase inspection (`agent_workflows/check_engine.py::check_plan_spec_link_missing` and `find_from_spec_plans`). Setting `From-Spec: 96neb-muh63` would mark this text-refresh chore as an implementing graduation carrier of specification `96neb-muh63`. Because `.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md` appears literally in `scope_paths`, `check_plan_spec_link_missing` exempts this plan cleanly while leaving `96neb-muh63` ungraduated for its future implementing Set.

### OQ-03: Should this plan also update the `## Constrained-by` path and status for `95mon-hep29` (which moved to `implemented` on 2026-12-07)?

- Blocking: no
- Status: resolved
- Owner: author
- Resolution or deferral rationale: Resolved as no to keep this plan strictly scoped to stale pre-approval text and `OQ-03`/`OQ-05`/`OQ-06` closure per the backlog summary and operator instruction. `aw check all --agent` and `aw specs check 96neb-muh63` report zero findings on `96neb-muh63`'s `## Constrained-by` blocks.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff .aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md` covering Sections 0, 3.10, 5, 5.1, 5.5, and 5.6 confirming (a) Section 0 reflects the 2026-10-24 approval while keeping `"THIS SPEC AUTHORIZES NO CODE CHANGE."`, (b) Section 3.10 states `OQ-06` closed on 2026-10-24 approval with creation out of scope, (c) Section 5 intro, 5.1, 5.5, and 5.6 record `OQ-03` and `OQ-05` as closed and attested on 2026-10-24, and (d) zero edits to front matter or Sections 1 through 3.9, 4, 5.2 through 5.4, and 6 through 10; plus pasted output of ``git grep -n -E 'THIS TABLE IS WHY THE SPEC IS NOT YET|flagged as unattested|not an attested ruling|human has approved it|decided by this spec; it is recorded as OQ-06|OQ-03, `open`|OQ-05, `open`' .aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md`` returning zero matches.
  - Observed evidence:
    Diff of `.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md` (Sections 0, 3.10, 5, 5.1, 5.5, and 5.6; zero edits to front matter or Sections 1-3.9, 4, 5.2-5.4, 6-10):

    ```diff
    diff --git a/.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md b/.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md
    index 9ec63220d..18f0d925a 100644
    --- a/.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md
    +++ b/.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md
    @@ -43,8 +43,9 @@ policy's INVENTORY without weakening or re-deciding R-5.

     THIS SPEC AUTHORIZES NO CODE CHANGE. It is a design contract produced by plan `70pim-wob95` from backlog
     item `82nuy-jaw33`, and nothing in it licenses an implementation. A later executor reading this document
    -has no permission to build from it: implementation is a follow-on Set, graduated from this spec once a
    -human has approved it, and that Set's plans are where scope, sequencing and tests are decided.
    +has no permission to build from it. A human approved this spec on 2026-10-24 (recorded in
    +`.aw/records/meta/96neb-muh63.jsonl`), and implementation remains a separate follow-on Set graduated from
    +this spec; that Set's plans decide scope, sequencing, and tests.
    @@ -326,8 +327,8 @@ EXHAUSTIVENESS SEARCH AT ITS OWN HEAD rather than trusting this list either.
     Two further `pinned_module_argv(` sites are NOT lifecycle-status writes and are excluded deliberately:
     `runner_shared.perform_coordinator_proposal_file` runs `aw ipd scaffold` and `aw backlog new` (CREATION
     of an artifact at its initial status, not a transition), and `release_readiness` runs read-only
    -`sanitize`/`ipd lint`. Whether artifact CREATION by automation belongs on the policy surface is not
    -decided by this spec; it is recorded as OQ-06 (Section 5.7).
    +`sanitize`/`ipd lint`. Open question OQ-06 (Section 5.7) closed on the 2026-10-24 approval of this spec,
    +adopting the recommendation that automated artifact creation is out of scope for this spec.
    @@ -394,11 +395,13 @@ Merging them would put a queue-shaping flag in reach of a lifecycle gate.
     Each answer names the open question it came from. NO ANSWER HERE IS THIS SPEC'S OWN AUTHORITY: two were
     resolved by the maintainer on 2026-09-08 and are transcribed; one was resolved by the maintainer on
    -2026-09-10; two carry the plan's reviewed RECOMMENDATION and are flagged as unattested (Section 5.6).
    +2026-09-10; the remaining two (OQ-03 and OQ-05) were attested by the maintainer's 2026-10-24 `--by-human`
    +approval of this spec (Section 5.6).

     ### 5.1 Question 1: is the policy keyed per-TRANSITION, per-ARTIFACT-TYPE, or both?

    -FROM OQ-03 (status `open`, owner maintainer; the recommendation, not an attested ruling).
    +FROM OQ-03 (status `closed`, owner maintainer; the maintainer attested the reviewed recommendation on
    +2026-10-24 via `--by-human` approval of this spec, Sections 5.6 and 5.7).
    @@ -500,7 +503,8 @@ THREE MECHANISMS ALREADY IMPLEMENT IT, so the ruling records existing behavior:
     ### 5.5 Question 5: does the policy govern retirement and reversal?

    -FROM OQ-05 (status `open`, owner maintainer; the recommendation, not an attested ruling).
    +FROM OQ-05 (status `closed`, owner maintainer; the maintainer attested the reviewed recommendation on
    +2026-10-24 via `--by-human` approval of this spec, Sections 5.6 and 5.7).
    @@ -527,31 +531,35 @@ its own spec section or its own spec.
     | 3 (default) | OQ-01, commit `0f0eb2b4` | YES, 2026-09-08 |
     | 2 (override direction) | OQ-02, commit `0f0eb2b4` | YES, 2026-09-08 |
     | 4 (distinguishability) | OQ-04, `/askme` | YES, 2026-09-10 |
    -| 1 (key shape) | OQ-03, `open` | NO. This is the plan's reviewed recommendation |
    -| 5 (retirement/reversal scope) | OQ-05, `open` | NO. This is the plan's reviewed recommendation |
    +| 1 (key shape) | OQ-03, `closed` | YES, 2026-10-24 (spec approval via `aw set --by-human`; adopted the reviewed recommendation) |
    +| 5 (retirement/reversal scope) | OQ-05, `closed` | YES, 2026-10-24 (spec approval via `aw set --by-human`; adopted the reviewed recommendation) |

    -THIS TABLE IS WHY THE SPEC IS NOT YET `approved`. Two of the five answers are
    -proposals. Approving this spec is the act that attests them, and it is the maintainer's
    -(`--by-human`); nothing in this document may be read as that attestation having happened.
    +All five answers are attested by the maintainer: OQ-01 and OQ-02 on 2026-09-08, OQ-04 on 2026-09-10, and
    +OQ-03 and OQ-05 on 2026-10-24 via `--by-human` approval of this spec (recorded in
    +`.aw/records/meta/96neb-muh63.jsonl`). Open question OQ-06 closed on the same 2026-10-24 approval
    +(Section 5.7).
    ```

    Stale-phrase grep output:

    ```text
    $ git grep -n -E 'THIS TABLE IS WHY THE SPEC IS NOT YET|flagged as unattested|not an attested ruling|human has approved it|decided by this spec; it is recorded as OQ-06|OQ-03, `open`|OQ-05, `open`' .aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md; echo "exit=$?"
    exit=1
    ```

  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the updated `### 5.7 Open questions carried by this spec` section from `.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md` showing `OQ-03`, `OQ-05`, and `OQ-06` marked `closed` on 2026-10-24 with adopted recommendations and preserved `OQ-06` scope constraint; plus pasted output of `git grep -n -E "Closes on approval|Until closed" .aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md` returning zero matches, and a brief note confirming proofreading of edited passages against `.aw/system/workflows/technical-writing/technical-writing.md`.
  - Observed evidence:
    Updated `### 5.7 Open questions carried by this spec` in `.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md`:

    ```markdown
    ### 5.7 Open questions carried by this spec

    All three open questions had owner `maintainer`, carried recorded recommendations, and were closed on
    2026-10-24 by the maintainer's `--by-human` approval of specification `96neb-muh63` (recorded in
    `.aw/records/meta/96neb-muh63.jsonl`), which adopted each recommendation.

    * OQ-03 (key shape). Status: `closed` (2026-10-24, spec approval via `aw set --by-human`). Adopted
      disposition: the policy is keyed on the `(artifact-type, transition)` pair (Section 5.1).
    * OQ-05 (retirement and reversal scope). Status: `closed` (2026-10-24, spec approval via
      `aw set --by-human`). Adopted disposition: both retirement and reversal are in scope, with reversal
      permissive by default (Section 5.5). Supporting note: Section 3.10 rows `A-3` and `A-4` are automated
      reversals already happening, which strengthens the case for keeping reversal in scope.
    * OQ-06 (automated artifact creation). Status: `closed` (2026-10-24, spec approval via
      `aw set --by-human`; raised by the 2026-10-15 spec review, finding `SR-004`). Question: does the
      policy govern automated artifact creation (`aw ipd scaffold`, `aw backlog new` performed by
      `runner_shared.perform_coordinator_proposal_file`), or only transitions between existing statuses?
      Adopted disposition: automated artifact creation (`aw ipd scaffold`, `aw backlog new` performed by
      `runner_shared.perform_coordinator_proposal_file`) is out of scope for this spec because creation
      writes an initial status, asserts no advance, and is already attributed by actor. The implementing
      Set must not add artifact creation to the policy surface under this spec. Revisit this topic only if
      a creation route is found that writes a status past the type's initial one.
    ```

    Grep output:

    ```text
    $ git grep -n -E "Closes on approval|Until closed" .aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md; echo "exit=$?"
    exit=1
    ```

    Proofreading check: Read `.aw/system/workflows/technical-writing/technical-writing.md` in full and proofread every edited passage in Sections 0, 3.10, 5, 5.1, 5.5, 5.6, and 5.7 against all twelve requirements. Verified short complete sentences, active actors and actions, consistent terminology (`closed`, `maintainer`, `--by-human`, `aw set --by-human`, `2026-10-24`), preserved obligations (`THIS SPEC AUTHORIZES NO CODE CHANGE.`, `must not`), preserved exact identifiers (`96neb-muh63`, `A-3`, `A-4`, `SR-004`, `runner_shared.perform_coordinator_proposal_file`), and zero remaining pre-approval contradictions across Sections 0 through 10.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the actual output of `aw specs note .aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md --message ...` (exercising `agent_workflows/specs.py::run_note` in `E-03`), `git diff .aw/records/meta/96neb-muh63.jsonl` showing the appended `op: "note"` event citing `66ziz-zek55` and `89wog-yoq55`, and `aw show 96neb-muh63 --history` confirming status remains `approved` with zero new `transition` events.
  - Observed evidence:
    `aw specs note` output:

    ```text
    aw specs note: appended a note event to .aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md
    ```

    `git diff .aw/records/meta/96neb-muh63.jsonl`:

    ```diff
    diff --git a/.aw/records/meta/96neb-muh63.jsonl b/.aw/records/meta/96neb-muh63.jsonl
    index f7c46b38d..29281d2de 100644
    --- a/.aw/records/meta/96neb-muh63.jsonl
    +++ b/.aw/records/meta/96neb-muh63.jsonl
    @@ -9,3 +9,4 @@
     {"actor":{"tool":"aw migrate metadata"},"append":0,"at":"2026-12-03T23:51:24Z","line":"- 2026-09-20 created (aw specs): One configurable, argument-overridable policy deciding how far automation may advance an artifact along the lifecycle, consulted by a single shared predicate. Specification only; authorizes no code change.","observed_day":"2026-09-20","op":"legacy","ordering_confidence":"unknown","position":7,"seq":8,"source":"history","v":1}
     {"actor":{"tool":"aw migrate metadata"},"append":0,"at":"2026-12-03T23:51:24Z","line":{"actor":"aw specs","date":"20261024","id6":"96neb-muh63","message":"approved: status set to approved","tree":"specs","workflow":"aw specs"},"observed_day":"20261024","op":"legacy","ordering_confidence":"unknown","position":397,"seq":9,"source":"sidecar","v":1}
     {"actor":{"tool":"aw migrate metadata"},"append":0,"at":"2026-12-03T23:51:24Z","legacy_verdict":"REVIEWED - OPEN QUESTIONS","observed_day":"2026-10-15","op":"review","review_kind":"gate","reviewer":"opencode/its_direct/pt3-claude-opus-5.5-1m-us","round":1,"seq":10,"v":1}
    +{"actor":{"tool":"aw specs"},"append":11,"at":"2026-12-07T20:45:46.668265+00:00","message":"Post-approval text refresh (plan 66ziz-zek55, backlog 89wog-yoq55): updated stale pre-approval prose in Sections 0, 3.10, 5, 5.1, 5.5, and 5.6 and marked OQ-03, OQ-05, and OQ-06 closed in Section 5.7 per the 2026-10-24 --by-human approval; normative requirements and approved status unchanged.","op":"note","seq":11,"v":1}
    ```

    `aw show 96neb-muh63 --history` (confirming `status approved`, seq 11 is `op: note`, zero new `transition` events):

    ```text
    == specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md (96neb-muh63, status approved)
     seq  at                         op          detail
      10  2026-12-03T23:51:24Z       review      gate round 1 REVIEWED - OPEN QUESTIONS  aw migrate metadata
      11  2026-12-07T20:45:46.668265+00:00  note        aw specs  Post-approval text refresh (plan 66ziz-zek55, backlog 89wog-yoq55): updated stale pre-approval prose in Sections 0, 3.10, 5, 5.1, 5.5, and 5.6 and marked OQ-03, OQ-05, and OQ-06 closed in Section 5.7 per the 2026-10-24 --by-human approval; normative requirements and approved status unchanged.
    ```

  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the actual outputs of `aw specs check 96neb-muh63` (exit 0, `all specs conform`), `python3 -m pytest tests/test_check_engine_test_citation.py tests/test_spec_path_citations.py tests/test_spec_citation_anchors.py` (0 failures), bare `python3 -m pytest` or `aw suite` (pass summary, 0 failures), `aw check all --agent` (`"error": 0` in `findings_by_severity` with zero findings on `66ziz-zek55`, `96neb-muh63`, or `89wog-yoq55`, noting exit 1 is acceptable only on pre-existing unrelated warnings such as `check.system-layout-missing`), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `git status --short` before commit, and the `aw commit 66ziz-zek55` commit hash.
  - Observed evidence:
    1. `aw specs check 96neb-muh63` (exit 0):

       ```text
       aw specs check: all specs conform. 1 specs checked.
       ```

    2. `python3 -m pytest tests/test_check_engine_test_citation.py tests/test_spec_path_citations.py tests/test_spec_citation_anchors.py` (exit 0):

       ```text
       .......................                                                  [100%]
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       23 passed in 2.98s
       ```

    3. `aw suite` (exit 0):

       ```text
       3919 passed, 1 skipped, 11 warnings in 79.81s (0:01:19)
       ```

    4. `aw check all --agent` (exit 1 solely on pre-existing unrelated warning `check.system-layout-missing` and unrelated info findings; `"error": 0`, zero findings on `66ziz-zek55`, `96neb-muh63`, or `89wog-yoq55`):

       ```text
       {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":48,"findings_by_severity":{"error":0,"warning":1,"info":47},"evidence":["inventory","rules"],...,"next":"run 'aw install' to regenerate the emitted layout document"}
       ```

    5. `aw sanitize --agent` (exit 0):

       ```text
       {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11494,"findings":0,"evidence":["leak-scan"],"next":null}
       ```

    6. `git status --short` before work commit:

       ```text
        M .aw/records/meta/96neb-muh63.jsonl
        M .aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md
       ```

    7. `aw commit 66ziz-zek55` work commit (spec + metadata log):

       ```text
       aw commit: committed 2 path(s): 1e7643cd23e564f1bd7ecdf570bc9bb5c5b82b1d
       ```

  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`); open questions: none open. Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/66ziz-zek55.jsonl`): only `.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md` and `.aw/records/meta/96neb-muh63.jsonl`, plus this plan file; justify any required edit outside `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste the actual runner output of every command named in `V-01` through `V-04`; never claim a result you did not run. Never change specification `96neb-muh63`'s `approved` status, never pass `--by-human`, and never author or implement policy-engine code in this plan. Commit only through `aw commit 66ziz-zek55 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`; in a hand-run session run `aw ipd finalize 66ziz-zek55 --actor <agent/model> --message <summary> --apply` (never use a raw `git mv` to `executed/`).
