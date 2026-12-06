---
id: 70buq-tir66
status: superseded
---
<!-- aw-managed: metadata lives in .aw/records/meta/70buq-tir66.jsonl; use `aw show 70buq-tir66`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Proposal from 99vep-riv91: Cherry-pick or land the prepared commits from branch

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

TODO.

## Scope

TODO.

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

## Agent Proposal from 99vep-riv91

- Run-Id: run-20261125T031842Z-2538031
- Proposing-Item: 99vep-riv91
- Lane-Branch: aw/lane/9o83cr_attempt2
- Blocked-By: Plan 99vep-riv91 now depends on executed:70buv-fis55 per maintainer decision OQ-06, and 70buv-fis55 (Order 300, status to-review) has not yet landed its flipped dependency on main or been reviewed, approved, and executed.
- Kind: different-approach
- Size: small

### Why
This lane executes only 99vep-riv91 and cannot merge an unexecuted lane to main or execute 70buv-fis55 in place.

### Proposed Change
Cherry-pick or land the prepared commits from branch aw/lane/9o83cr_attempt2 (HEAD 3ef9552926dfd415ce3a96c4569769e704df0eeb: tests/test_metadata_single_owner.py, backlog items 24qiv-fuz47/35zaz-haz77/41vad-vec58/20bak-ket80, and the flipped dependencies on 99vep-riv91 and 70buv-fis55) onto main under aw integration-lock, sync 49hok-bak49's child table rows for 99vep-riv91 and 70buv-fis55 with a coverage refresh, review/approve/execute 70buv-fis55 (which removes the 19 survivors), close 24qiv-fuz47, and then re-run 99vep-riv91 so V-14 passes cleanly.

### Affected Paths
- tests/test_metadata_single_owner.py
- .aw/records/plans/pending/20261124-metastore-300-70buv-fis55-delete-surviving-legacy-metadata-parsers-and-writers-found-b.ipd.md
- .aw/records/plans/pending/20261102-metastore-11-99vep-riv91-delete-index-and-status-code-and-every-legacy-parser-outside.ipd.md
- .aw/records/plans/pending/20261102-metastore-00-49hok-bak49-build-the-artifact-metadata-store-of-spec-45xew-rij49-orchestrato.ipd.md
- .aw/records/backlog/open/20261124-plandeadlocks-01-24qiv-fuz47-plan-70buv-fis55-deadlocks-on-executed-99vep-riv91-while-9o8.backlog.md
- .aw/records/backlog/open/20261124-survivehist-01-35zaz-haz77-surviving-workflow-history-section-readers-outside.backlog.md
- .aw/records/backlog/open/20261124-survivingaw-01-41vad-vec58-surviving-aw-prompt-and-aw-managed-prompt-parsers.backlog.md
- .aw/records/backlog/open/20261124-survivingpaths-01-20bak-ket80-surviving-scope-paths-bullet-writer-artifact-refs.backlog.md
