---
id: 77don-noh23
status: not-executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/77don-noh23.jsonl; use `aw show 77don-noh23`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Proposal from 50kiw-pah77: Resolve tracked bug backlog items 18fin-wib10 (update the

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

## Agent Proposal from 50kiw-pah77

- Run-Id: run-20261229T100631Z-658376
- Proposing-Item: 50kiw-pah77
- Lane-Branch: aw/lane/50kiw-pah77
- Blocked-By: FAILED tests/test_agy_runipd_cli.py::AgyReviewsSelectorDocumentedTests::test_reviews_selector_documented_in_parser (AssertionError: 'IPDs only' not found) and FAILED tests/test_orchestrator_probe_payload.py::TestProbePayloadLiveCorpus::test_corpus_group_c_identity_and_disjointness (AssertionError: 1 != 0 on shared_cells_over_25 from pending orchestrator 93gan-dur25)
- Kind: different-approach
- Size: small

### Why
Both failures pre-existed on main outside Set testeff6 and outside 50kiw-pah77's declared scope_paths (tests/slow_allowlist.txt). Editing unrelated test files or another Set's pending orchestrator plan would violate scope discipline and the non-weakening rule.

### Proposed Change
Resolve tracked bug backlog items 18fin-wib10 (update the stale 'IPDs only' assertion in tests/test_agy_runipd_cli.py to match commit c2355928e) and 36fup-rar63 (fix the shared_cells_over_25 conflict between tests/test_orchestrator_probe_payload.py and pending orchestrator 93gan-dur25) on main, then re-run make test-all for 50kiw-pah77 V-02.

### Affected Paths
- tests/test_agy_runipd_cli.py
- tests/test_orchestrator_probe_payload.py
- .aw/records/plans/pending/20261229-findcodes-00-93gan-dur25-coordinate-set-findcodes-bind-or-retire-finding-codes-and-re.ipd.md
