---
id: 69nih-xed58
status: not-executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/69nih-xed58.jsonl; use `aw show 69nih-xed58`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate mandatory /askme across instructions, workflows, and live host trials

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

This orchestrator Implementation Plan Document (IPD) coordinates backlog item `34xiw-boc63` (`.aw/records/backlog/graduated/20261026-askmerequired-01-34xiw-boc63-mandatory-askme-for-human-decisions.backlog.md`, `Make /askme mandatory for substantive human questions and decisions`) across five child IPDs in Set `askmerequired`. Child `11tum-xoy32` (Order 01) updates `agent_workflows/engine.py::agents_pointer_prose`, `.aw/system/workflows/askme/askme.md`, `.aw/system/workflows/askme/rationale.md`, `AGENTS.md`, `.aw/system/managed-sections.json`, `GUIDING_PRINCIPLES.md`, `tests/test_askme_command_delivery.py`, and `CHANGELOG.md`. Children `57vef-dug56` (Order 02), `65roj-yiy41` (Order 03), and `25cix-suh33` (Order 04) route all 23 interactive workflows through `askme.md` and add consolidated installed-target routing and upgrade tests. Attended child `41jud-vog96` (Order 05) executes multi-host live conversation trials and a temporary target-repository install, upgrade, and conversation probe, recording actual prompts, observed failures, and honest compliance limits.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set askmerequired children

- [ ] E-01 CONFIRM 11tum-xoy32 REACHED executed
  - Depends on: none
  - Expected outcome: Child `11tum-xoy32` updates `agent_workflows/engine.py::agents_pointer_prose`, `.aw/system/workflows/askme/askme.md`, `.aw/system/workflows/askme/rationale.md`, `AGENTS.md`, `.aw/system/managed-sections.json`, `GUIDING_PRINCIPLES.md`, `tests/test_askme_command_delivery.py`, and `CHANGELOG.md`, and passes delivery, target-neutrality, section-record, and core test checks.
  - Execution state: pending

- [ ] E-02 CONFIRM 57vef-dug56 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `57vef-dug56` routes `spec-review`, `plan-review` (`steps/s5-questions.md`), `plan-review-long` (`03-resolve-and-finalize.md`), `spec`, `advise`, and `release-review` (`00-run-protocol.md`, `07-implementation.md`, `09-release-execution.md`) through `askme.md`, removing conflicting `"one to three"` batching while preserving workflow-specific ownership and recording rules.
  - Execution state: pending

- [ ] E-03 CONFIRM 65roj-yiy41 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `65roj-yiy41` routes `getting-started`, `assess`, `assess-all`, `assess/lenses/local-leaks.md`, `assess/lenses/accessibility.md`, `assess/lenses/prose.md`, `migrate`, and `whatnext` through `askme.md` and verifies every installed relative `askme.md` link resolves on disk.
  - Execution state: pending

- [ ] E-04 CONFIRM 25cix-suh33 REACHED executed
  - Depends on: E-02, E-03
  - Expected outcome: Child `25cix-suh33` routes `setup-repo`, `benchmark`, `scaffold`, `release-notes`, `incident`, `research-prompt`, and `handoff` through `askme.md`, adds installed-target routing and consent-case-1 upgrade behavioral tests across all 23 routed workflows in `tests/test_plan_review_step_files.py`, and validates the whole deterministic corpus (`test_plan_review_step_files.py`, `test_plan_review_feasibility_rule.py`, `test_spec_review_attestation.py`, `test_workflow_bodies_writing_standard.py`, `test_askme_command_delivery.py`, `test_agents_block_target_neutral.py`, `test_agents_section_records.py`, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`).
  - Execution state: pending

- [ ] E-05 CONFIRM 41jud-vog96 REACHED executed
  - Depends on: E-04
  - Expected outcome: Attended child `41jud-vog96` executes live agent conversations across all in-use supported hosts covering all six required scenarios (`S1`..`S6`) plus a live temporary target-repository install, consent-case-1 upgrade, and `S1` probe, records actual rendered prompts, verdicts, observed failures, and remaining limits in a findings document under `.aw/records/research/`, and files review-ready corrective IPDs for any distinct observed failures.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `11tum-xoy32` | `20261207-askmerequired-01-11tum-xoy32-make-askme-mandatory-in-engine-pointer-prose-askme-workflow.ipd.md` | Makes `/askme` mandatory in `engine.agents_pointer_prose`, `askme.md`, `rationale.md`, `AGENTS.md`, `managed-sections.json`, `GUIDING_PRINCIPLES.md`, `tests/test_askme_command_delivery.py`, and `CHANGELOG.md`. | none |
| 02 | `57vef-dug56` | `20261207-askmerequired-02-57vef-dug56-route-review-spec-advise-and-release-review-workflows-throug.ipd.md` | Routes `spec-review`, `plan-review`, `plan-review-long`, `spec`, `advise`, and `release-review` workflows through `askme.md`, removing batching conflicts while retaining ownership rules. | 01 |
| 03 | `65roj-yiy41` | `20261207-askmerequired-03-65roj-yiy41-route-discovery-assess-migrate-and-whatnext-workflows-throug.ipd.md` | Routes `getting-started`, `assess`, `assess-all`, interactive assess lenses, `migrate`, and `whatnext` through `askme.md`. | 01 |
| 04 | `25cix-suh33` | `20261207-askmerequired-04-25cix-suh33-route-guided-workflows-through-askme-md-and-verify-installed.ipd.md` | Routes `setup-repo`, `benchmark`, `scaffold`, `release-notes`, `incident`, `research-prompt`, and `handoff` through `askme.md` and adds whole-corpus installed-target routing and upgrade tests. | 02, 03 |
| 05 | `41jud-vog96` | `20261207-askmerequired-05-41jud-vog96-run-attended-multi-host-live-conversation-trials-and-target.ipd.md` | Runs attended multi-host live conversation trials (`S1`..`S6`) and a temporary target-repo install/upgrade probe, records actual outputs and honest limits, and files corrective IPDs for any observed failures. | 04 |

The flowchart below shows the execution order and dependency branches across Set `askmerequired`. The table above and `E-01` through `E-05` are normative.

```mermaid
flowchart LR
    B["Backlog 34xiw-boc63"] --> C1["01 11tum-xoy32 (engine, askme.md, AGENTS.md, delivery tests)"]
    C1 --> C2["02 57vef-dug56 (review, spec, advise, release-review)"]
    C1 --> C3["03 65roj-yiy41 (getting-started, assess, migrate, whatnext)"]
    C2 --> C4["04 25cix-suh33 (guided workflows & installed routing tests)"]
    C3 --> C4
    C4 --> C5["05 41jud-vog96 (attended live host trials & target-repo probe)"]
```

## Completion criteria (the whole Set is done only when)

- `agent_workflows/engine.py::agents_pointer_prose` (both `"aw"` and `"legacy"` layouts), `.aw/system/workflows/askme/askme.md`, `.aw/system/workflows/askme/rationale.md`, `AGENTS.md`, `.aw/system/managed-sections.json`, `GUIDING_PRINCIPLES.md`, `tests/test_askme_command_delivery.py`, and `CHANGELOG.md` require `/askme` automatically for substantive human questions while preserving existing authorization, rewrite-command rules, concrete examples, explanation-request handling, and target neutrality. Owner: `11tum-xoy32`.
- Core review, specification, advisory, and release-review workflows (`spec-review`, `plan-review/steps/s5-questions.md`, `plan-review-long/03-resolve-and-finalize.md`, `spec`, `advise`, and `release-review`) route interactive human questions through `askme.md` without conflicting `"one to three"` batching while retaining workflow-specific decision ownership and recording rules. Owner: `57vef-dug56`.
- Discovery, assessment, migration, and next-action workflows (`getting-started`, `assess`, `assess-all`, `local-leaks`, `accessibility`, `prose`, `migrate`, and `whatnext`) route human pickers, consults, and confirmations through `askme.md` with every installed relative `askme.md` link resolving on disk. Owner: `65roj-yiy41`.
- Guided wizard and producer workflows (`setup-repo`, `benchmark`, `scaffold`, `release-notes`, `incident`, `research-prompt`, and `handoff`) route human questions and confirmations through `askme.md`, and `tests/test_plan_review_step_files.py` verifies fresh install and consent-case-1 upgrade routing across all 23 routed workflows plus whole-corpus automated checks. Owner: `25cix-suh33`.
- Attended live conversation trials across all in-use supported hosts (covering all six required scenarios: initial decision without `/askme`, explanation request, unclear-question complaint, plain-text `/askme` invocation, multiple pending decisions, and an already-authorized case) and a live temporary target-repository install/upgrade probe have run, actual rendered prompts, behavior, observed failures, and remaining limits are recorded in a findings document, and any distinct observed failure has a review-ready corrective IPD. Owner: `41jud-vog96`.

## Cross-IPD validation

- Child `11tum-xoy32` establishes the updated generator (`agent_workflows/engine.py::agents_pointer_prose`) and shared authority (`.aw/system/workflows/askme/askme.md`) and proves fresh-install, idempotent re-install, and pre-change upgrade delivery, target neutrality, and section-record parity before any workflow-routing child (`57vef-dug56`, `65roj-yiy41`, `25cix-suh33`) executes. Owner: `11tum-xoy32`.
- Children `57vef-dug56` and `65roj-yiy41` touch disjoint workflow directories, and after `11tum-xoy32` lands each verifies via a temporary target-repository `engine.install_into_repo` link-resolution check that every backticked `*askme/askme.md` reference across its eight modified workflows resolves to `<target>/.aw/system/workflows/askme/askme.md` (`57vef-dug56` also validates the four workflow-contract test suites). Owners: `57vef-dug56`, `65roj-yiy41`.
- Child `25cix-suh33` runs after both `57vef-dug56` and `65roj-yiy41`, verifies installed-target fresh install and consent-case-1 upgrade routing across all 23 workflows modified by Orders 02, 03, and 04, and executes the combined automated suite (`test_plan_review_step_files.py`, `test_plan_review_feasibility_rule.py`, `test_spec_review_attestation.py`, `test_workflow_bodies_writing_standard.py`, `test_askme_command_delivery.py`, `test_agents_block_target_neutral.py`, `test_agents_section_records.py`, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`). Owner: `25cix-suh33`.
- Child `41jud-vog96` runs after `25cix-suh33` and verifies end-to-end live behavior across supported hosts and an installed/updated temporary target repository against the combined output of Orders 01 through 04. Owner: `41jud-vog96`.

## Deferred / out of scope (with reason)

- Metadata-store schema changes: explicitly excluded by backlog item `34xiw-boc63` (`## Scope limits`).
  - Carrier-Declined: explicitly out of scope in backlog item 34xiw-boc63.
- Runner-channel structured question rendering and clarification loop (`runner_shared.py`, `question_inbox.py`): tracked separately in open backlog item `14maq-vav20`.
  - Carrier: 14maq-vav20
- Remediating any model-compliance failure discovered during live host trials: child `41jud-vog96` files one review-ready corrective IPD per distinct observed failure.
  - Carrier: 41jud-vog96

## Scope check

- Over-scope: this orchestrator owns coordination only and modifies no production code, workflow bodies, documentation, or tests.
- Under-scope: none. Every requirement and acceptance-evidence obligation of backlog item `34xiw-boc63` is assigned to a child plan in `## Child IPDs, sequence, and dependencies` (`11tum-xoy32`, `57vef-dug56`, `65roj-yiy41`, `25cix-suh33`, or `41jud-vog96`).

## Required tests / validation

This orchestrator runs no tests directly. Child `11tum-xoy32` validates the instruction generator, `askme.md`, `AGENTS.md`, `.aw/system/managed-sections.json`, and delivery, upgrade, target-neutral, and section-record tests; children `57vef-dug56` and `65roj-yiy41` validate their routed workflows and resolving installed `askme.md` links (`57vef-dug56` also runs the four workflow-contract test suites); child `25cix-suh33` performs whole-Set automated validation across all 23 routed workflows (`test_plan_review_step_files.py`, `test_plan_review_feasibility_rule.py`, `test_spec_review_attestation.py`, `test_workflow_bodies_writing_standard.py`, `test_askme_command_delivery.py`, `test_agents_block_target_neutral.py`, `test_agents_section_records.py`, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`); and attended child `41jud-vog96` performs the live multi-host conversation trials and temporary target-repository install/upgrade probe.

## Open questions

None. All five child scopes, dependency edges, target-neutral constraints, and live-trial scenarios are fully established by backlog item `34xiw-boc63` and repository evidence.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: pasted `aw show 11tum-xoy32` (or `aw ipd board --set askmerequired`) confirming child `11tum-xoy32` reached `executed` under `.aw/records/plans/executed/` with `V-01`..`V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: pasted `aw show 57vef-dug56` (or `aw ipd board --set askmerequired`) confirming child `57vef-dug56` reached `executed` under `.aw/records/plans/executed/` with `V-01`..`V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: pasted `aw show 65roj-yiy41` (or `aw ipd board --set askmerequired`) confirming child `65roj-yiy41` reached `executed` under `.aw/records/plans/executed/` with `V-01`..`V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: pasted `aw show 25cix-suh33` (or `aw ipd board --set askmerequired`) confirming child `25cix-suh33` reached `executed` under `.aw/records/plans/executed/` with `V-01`..`V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: pasted `aw show 41jud-vog96` (or `aw ipd board --set askmerequired`) confirming child `41jud-vog96` reached `executed` under `.aw/records/plans/executed/` with `V-01`..`V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: orchestration only.

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/69nih-xed58.jsonl`) and after `aw ipd coverage 69nih-xed58` records that every parent obligation is child-covered. Note for Set execution: children `11tum-xoy32`, `57vef-dug56`, `65roj-yiy41`, and `25cix-suh33` are unattended-runnable (`57vef-dug56` and `65roj-yiy41` can run in parallel after `11tum-xoy32`), while child `41jud-vog96` carries `attended: required` so unattended runners hold it via `agent_workflows/runner_shared.py::hold_attended_plan` and interactive managed-runner queues open an attended session via `agent_workflows/runner_shared.py::run_attended_turn`. Open questions: none.

Scope fence (declared in `.aw/records/meta/69nih-xed58.jsonl`): `.aw/records/plans/pending/20261207-askmerequired-00-69nih-xed58-coordinate-mandatory-askme-across-instructions-workflows-and.ipd.md`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command output verifying child statuses into `V-01`..`V-05`; never claim child execution without verifying it on disk.

Commits: commit only scoped changes through `aw commit 69nih-xed58 -- <paths>`; never push, never tag.

Lifecycle: under a managed runner, the runner retires this orchestrator automatically once all five children (`11tum-xoy32`, `57vef-dug56`, `65roj-yiy41`, `25cix-suh33`, `41jud-vog96`) reach a terminal status (`executed`, `superseded`, or `not-executed`) on disk; outside a managed runner, finalize only through `aw ipd finalize 69nih-xed58 --actor <agent/model> --message <summary> --apply` after all five children are `executed`, every `V-*` is `pass`, and `aw ipd lint --phase pre-transition` conforms (never use raw `git mv` to `executed/`).
