---
id: 59jiq-seb70
status: not-executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/59jiq-seb70.jsonl; use `aw show 59jiq-seb70`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Proposal from 56bik-muh48: Update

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

## Agent Proposal from 56bik-muh48

- Run-Id: run-20261222T210056Z-3411878
- Proposing-Item: 56bik-muh48
- Lane-Branch: aw/lane/56bik-muh48
- Blocked-By: FAILED tests/test_companion_record_owner_root.py::test_custom_companion_dir_from_target_cwd — line 370: AssertionError: assert project_context.record_owner_root(plan_path) is None
- Kind: gate-change
- Size: small

### Why
Commit 9d7ce010f (IPD 70qiz-veg50) wired aw install auto-registration into AW_HOME/config/registry.json, so the c2_custom_companion fixture is already registered before line 370 runs. tests/test_companion_record_owner_root.py is outside IPD 56bik-muh48's declared scope fence and must not be modified to force V-05(a) green.

### Proposed Change
Update tests/test_companion_record_owner_root.py::test_custom_companion_dir_from_target_cwd to clear or isolate the AW_HOME registry before asserting the unregistered custom-companion None case (and explicitly assert the new post-install auto-registration behavior), then re-run V-05(a) on branch aw/lane/56bik-muh48.

### Affected Paths
- tests/test_companion_record_owner_root.py
