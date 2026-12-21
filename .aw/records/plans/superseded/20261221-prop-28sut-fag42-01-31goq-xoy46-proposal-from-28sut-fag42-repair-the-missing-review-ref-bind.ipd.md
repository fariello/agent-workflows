---
id: 31goq-xoy46
status: superseded
---
<!-- aw-managed: metadata lives in .aw/records/meta/31goq-xoy46.jsonl; use `aw show 31goq-xoy46`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Proposal from 28sut-fag42: Repair the missing review_ref binding for round 2 of

> RETIRED 2026-12-21: Superseded by reviewed plan 92gum-yiz22 (graduated from backlog 56buf-zut96 to add append-only review_rebind repair and fix 62qez-yen27 meta.review-rounds-drift).

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

TODO: one or two sentences on what this plan achieves and why.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: TODO

- [ ] E-01 TODO one observable action.
  - Depends on: none
  - Expected outcome: TODO observable result.
  - Execution state: pending

Add further leaves as `- [ ] E-NEW <action>` and run `aw ipd sync` to assign ids.

## Project conventions discovered (Step 0)

- TODO: relevant conventions discovered during Step 0.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

TODO: findings table or notes.

## Proposed changes (ordered, validatable)

TODO: ordered, validatable proposed changes.

## Deferred / out of scope (with reason)

TODO: deferred / out of scope, with reason (or 'none').

## Scope check

- Over-scope: none.
- Under-scope: TODO.

## Required tests / validation

TODO: how the executed plan is verified.

## Spec / documentation sync

TODO: specs/docs to update, or 'N/A with reason'.

## Open questions

### OQ-01: TODO a question

- Blocking: no
- Status: open
- Owner: none
- Resolution or deferral rationale: TODO.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: TODO falsifiable evidence.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

TODO: approval + execution gate prose (execution contract, post-gate lifecycle move).

## Agent Proposal from 28sut-fag42

- Run-Id: run-20261221T041742Z-912264
- Proposing-Item: 28sut-fag42
- Lane-Branch: aw/lane/28sut-fag42
- Blocked-By: .aw/records/meta/62qez-yen27.jsonl: meta.review-rounds-drift: logged review rounds [2] for 62qez-yen27 (ref=None) have no bound review file; .aw/records/reviews/20261213-ctrlc-flake-01-62qez-yen27-diagnose-and-fix-the-intermittent-consecutive-ctrl-c-prompt.review.md: meta.review-rounds-drift: review rounds [1, 2] disagree with logged review events [1] for 62qez-yen27 (aw check meta exit 1)
- Kind: tool-defect
- Size: small

### Why
62qez-yen27 is an unrelated executed plan already on main at starting_head 71dd73afd301 outside 28sut-fag42's scope fence, and aw meta repair 62qez-yen27 reports nothing to repair for a review event logged without review_ref in an append-only metadata log.

### Proposed Change
Repair the missing review_ref binding for round 2 of 62qez-yen27 (or teach aw meta repair / aw check meta to reconcile unbound review rounds for already-executed plans, tracked in backlog 56buf-zut96) so aw check meta exits 0 on main, then re-verify V-04 and finalize 28sut-fag42.

### Affected Paths
- .aw/records/meta/62qez-yen27.jsonl
- .aw/records/reviews/20261213-ctrlc-flake-01-62qez-yen27-diagnose-and-fix-the-intermittent-consecutive-ctrl-c-prompt.review.md
