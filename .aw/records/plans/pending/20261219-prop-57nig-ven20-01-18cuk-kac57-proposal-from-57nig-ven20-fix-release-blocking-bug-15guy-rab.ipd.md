---
id: 18cuk-kac57
status: draft
---
<!-- aw-managed: metadata lives in .aw/records/meta/18cuk-kac57.jsonl; use `aw show 18cuk-kac57`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Proposal from 57nig-ven20: Fix release-blocking bug 15guy-rab31 (update expected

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

## Agent Proposal from 57nig-ven20

- Run-Id: run-20261219T061909Z-672157
- Proposing-Item: 57nig-ven20
- Lane-Branch: aw/lane/57nig-ven20
- Blocked-By: FAILED tests/test_ipd_scope_cli.py::test_scope_verbs_and_early_m106_gate_end_to_end
FAILED tests/test_ipd_scope_cli.py::test_lint_blocks_todo_scope_placeholder_at_to_review_and_reviewed
FAILED tests/test_packaging_distribution.py::WheelPackagingDistributionTests::test_wheel_registers_three_console_scripts
- Kind: different-approach
- Size: small

### Why
All three failures are pre-existing bugs on main (from commits b0b65d470 and cd6ad1e0a) in files outside 57nig-ven20's declared scope_paths (tests/test_ipd_lint.py and tests/slow_allowlist.txt). Modifying failing out-of-scope tests violates the scope fence and execution contract.

### Proposed Change
Fix release-blocking bug 15guy-rab31 (update expected console_scripts in tests/test_packaging_distribution.py to include aw-model-compare) and execute graduated bug 82tad-xar27 (switch tests/test_ipd_scope_cli.py from removed 'aw reviews record' to 'aw meta log-review'), then re-run make test-all on 57nig-ven20 to pass V-04 and finalize Set testeff2.

### Affected Paths
- tests/test_packaging_distribution.py
- tests/test_ipd_scope_cli.py
