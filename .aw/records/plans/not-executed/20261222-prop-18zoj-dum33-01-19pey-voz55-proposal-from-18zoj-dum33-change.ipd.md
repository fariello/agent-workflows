---
id: 19pey-voz55
status: not-executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/19pey-voz55.jsonl; use `aw show 19pey-voz55`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Proposal from 18zoj-dum33: Change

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

## Agent Proposal from 18zoj-dum33

- Run-Id: run-20261222T210056Z-3411878
- Proposing-Item: 18zoj-dum33
- Lane-Branch: aw/lane/18zoj-dum33
- Blocked-By: aw check --agent exited 1 with findings_by_severity={"error":0,"warning":1,"info":49} on .aw/records/plans/pending/20261222-prop-56bik-muh48-01-59jiq-seb70-proposal-from-56bik-muh48-update.ipd.md (rule: check.setid-length-warn)
- Kind: tool-defect
- Size: small

### Why
The warning comes from an unrelated pending proposal plan (59jiq-seb70) scaffolded onto main at starting_head 54bbe0e7ccda397eb566cb7e7008de28e4f462b9 by agent_workflows/runner_shared.py::perform_coordinator_proposal_file using setid = f"prop-{item_id6}" (16 chars > 14). Editing runner_shared.py or renaming 59jiq-seb70 is outside 18zoj-dum33's declared Scope-Paths.

### Proposed Change
Change agent_workflows/runner_shared.py::perform_coordinator_proposal_file to generate a <= 14-character set id (for example f"p-{item_id6}", 13 characters for 11-character proquint IDs) and regroup existing pending plan 59jiq-seb70 to a <= 14-character set id with aw group plans.

### Affected Paths
- agent_workflows/runner_shared.py
- .aw/records/plans/pending/20261222-prop-56bik-muh48-01-59jiq-seb70-proposal-from-56bik-muh48-update.ipd.md
