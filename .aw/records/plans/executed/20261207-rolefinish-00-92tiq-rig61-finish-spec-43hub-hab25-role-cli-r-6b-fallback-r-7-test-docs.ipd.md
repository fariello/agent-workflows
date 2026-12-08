---
id: 92tiq-rig61
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/92tiq-rig61.jsonl; use `aw show 92tiq-rig61`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Finish spec 43hub-hab25 role CLI, R-6b fallback, R-7 test, docs, and spec amendments

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Orchestrate the three child plans in Set `rolefinish` that close every remaining gap from backlog item `98kes-mej24` and spec `43hub-hab25`: exposing `runner_profiles.set_role` through host-neutral Command-Line Interface (CLI) commands `aw profile set-role` and `aw profile clear-role` with schema version 3 role writes (`77daj-nez85`), implementing OpenCode R-6b model-unavailable-at-launch warning, fallback, and run-state recording (`63jod-top59`), and adding the R-7 coverage-retention test, `docs/runner-profiles.md` roles documentation, and spec `43hub-hab25` amendments (`96yih-ruc33`). This orchestrator holds coordination only and performs no code, test, documentation, or spec edits of its own.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Sequence the children

- [ ] E-01 CONFIRM 77daj-nez85 REACHED executed
  - Depends on: none
  - Expected outcome: Child `77daj-nez85` reads `status: executed` on disk and lives under `.aw/records/plans/executed/`.
  - Execution state: pending

- [ ] E-02 CONFIRM 63jod-top59 REACHED executed
  - Depends on: none
  - Expected outcome: Child `63jod-top59` reads `status: executed` on disk and lives under `.aw/records/plans/executed/`.
  - Execution state: pending

- [ ] E-03 CONFIRM 96yih-ruc33 REACHED executed
  - Depends on: E-01, E-02
  - Expected outcome: Child `96yih-ruc33` reads `status: executed` on disk and lives under `.aw/records/plans/executed/`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

```mermaid
flowchart TD
    C1["Order 01: 77daj-nez85 (aw profile set-role/clear-role & v3 role writes)"] --> C3["Order 03: 96yih-ruc33 (R-7 test, docs/runner-profiles.md, spec 43hub-hab25)"]
    C2["Order 02: 63jod-top59 (OpenCode R-6b model-unavailable fallback)"] --> C3
```

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `77daj-nez85` | `20261207-rolefinish-01-77daj-nez85-add-aw-profile-set-role-and-clear-role-cli-commands-and-sche.ipd.md` | Expose `runner_profiles.set_role` via `aw profile set-role` and `aw profile clear-role`, list role bindings in `aw profile list`, bump `schema_version` to 3 on role writes, update stale `runner_profiles.py` docstring, and register command-surface and conformance entries. | none |
| 02 | `63jod-top59` | `20261207-rolefinish-02-63jod-top59-implement-opencode-r-6b-model-unavailable-at-launch-warning.ipd.md` | Implement OpenCode R-6b launch-time model-unavailable detection, stderr warning, single fallback launch, durable `events.jsonl` and `state.json` recording, and behavioral tests in `tests/test_model_unavailable_fallback.py`. | none |
| 03 | `96yih-ruc33` | `20261207-rolefinish-03-96yih-ruc33-add-r-7-retention-test-document-roles-in-docs-runner-profile.ipd.md` | Add the R-7 coverage-retention test in `tests/test_coverage_record.py`, document `roles`, CLI commands, and R-6b fallback in `docs/runner-profiles.md`, and amend stale claims in spec `43hub-hab25`. | `executed:77daj-nez85, executed:63jod-top59` |

## Completion criteria (the whole Set is done only when)

- `aw profile set-role` and `aw profile clear-role` invoke `runner_profiles.set_role`, bump `schema_version` to 3 when writing a role binding, report role bindings in `aw profile list` (human `role bindings:` footer and `--json` `data.roles`, with a valid compact `aw.agent/v1` envelope in `--agent` mode), and pass CLI, command-surface, conformance, and completion tests. Owner: `77daj-nez85`.
- OpenCode turns encountering a launch-time unavailable model warn on stderr, record `model-unavailable-fallback` in `events.jsonl` and `state.json`, fall back once without mutating frozen `state["options"]`, and complete without failing the run when the fallback succeeds. Owner: `63jod-top59`.
- Behavioral tests in `tests/test_coverage_record.py` prove spec `43hub-hab25` R-7 / A-9 coverage-verdict retention across a model preference change while preserving the answering model attribution. Owner: `96yih-ruc33`.
- `docs/runner-profiles.md` documents the top-level `roles` map, `roles["verify"]` tier 4 precedence (reconciled across OpenCode and Antigravity audit turns), `aw profile set-role`/`clear-role`/`list` output, `remove_profile` refusal for role-referenced profiles, schema version 3 behavior, and R-6b fallback with zero em or en dashes. Owner: `96yih-ruc33`.
- Spec `43hub-hab25` accurately reflects current module paths, `roles["verify"]` routing, `coverage_record.py`, `SCHEMA_VERSION = 3`, R-6b fallback, R-7 test coverage, and `aw profile set-role`/`clear-role`, passes `aw specs check 43hub-hab25` with zero errors or dash notices, and carries a dated amendment note recorded in `.aw/records/meta/43hub-hab25.jsonl`. Owner: `96yih-ruc33`.

## Cross-IPD validation

- Disjoint parallel scopes for Orders 01 and 02: `77daj-nez85` touches `agent_workflows/runner_profiles.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, and profile/conformance tests, while `63jod-top59` touches only `agent_workflows/runners/oc.py` and `tests/test_model_unavailable_fallback.py`; each child validates its own surface independently (`77daj-nez85`, `63jod-top59`).
- Post-code documentation and spec accuracy: `96yih-ruc33` declares `Item-Dependencies: executed:77daj-nez85, executed:63jod-top59` and verifies in its `E-04`/`V-04` that every CLI command, fallback behavior, and test module cited in `docs/runner-profiles.md` and spec `43hub-hab25` exists and passes on the combined `HEAD` (`96yih-ruc33`).
- Schema version consistency: `77daj-nez85` verifies that `SCHEMA_VERSION == 3` and `set_role` emits version 3 on role writes; `96yih-ruc33` documents and records that exact schema version in `docs/runner-profiles.md` and spec `43hub-hab25` (`77daj-nez85`, `96yih-ruc33`).

## Deferred / out of scope (with reason)

- Wiring consumers for the five unconsumed roles (`write-prose`, `write-code`, `write-code-fast`, `research-online`, `check-content`): outside backlog item `98kes-mej24`, which scopes strictly to remaining spec `43hub-hab25` gaps and stale claims.
  - Carrier-Declined: deliberate scope boundary of backlog `98kes-mej24` and spec `43hub-hab25`; wiring future role consumers belongs to separate feature work when requested by the maintainer.
- Resolving spec `43hub-hab25` `OQ-01` (producing-plus-validating model pair): non-blocking maintainer design question; R-9's typed refusal remains enforced.
  - Carrier-Declined: already tracked as open non-blocking question `OQ-01` in approved spec `43hub-hab25` with owner `maintainer`, and R-9's typed refusal keeps the pair inexpressible until decided.
- Promoting spec `43hub-hab25` from `approved` to `implemented`: requires explicit maintainer attestation after reviewing executed work.
  - Carrier-Declined: human governance gate (`aw specs set implemented` requires maintainer review and cited evidence after execution); not a software backlog obligation.
- Extending R-6b launch-time model fallback to Antigravity or Kiro runners: backlog `98kes-mej24` and spec `43hub-hab25` scope the R-6b fallback deliverable to OpenCode.
  - Carrier-Declined: deliberate OC-only scope boundary stated in backlog `98kes-mej24`; extending launch fallback to other hosts is separate host-adapter work if later requested.

## Scope check

- Over-scope: none. This orchestrator declares only its own plan file and contributes no deliverable outside sequencing the three children.
- Under-scope: none. Every gap named in backlog `98kes-mej24` and the operator scoping note (amending stale `43hub-hab25` claims, `docs/runner-profiles.md` roles documentation, R-7 retention test, R-6b model-unavailable fallback, and CLI `set_role` caller, noting `SCHEMA_VERSION` is already 3) is owned by `77daj-nez85`, `63jod-top59`, or `96yih-ruc33`.

## Required tests / validation

This orchestrator runs no tests of its own. Whole-Set test and check ownership rests with the children:
- Profile CLI, schema version 3 role write bump, command-surface, conformance, and completion tests plus bare `python3 -m pytest` (core behavioral regression tier): owned by `77daj-nez85`.
- OpenCode R-6b model-unavailable fallback behavioral tests (`tests/test_model_unavailable_fallback.py`, `tests/test_oc_runipd.py`, confirming `0 deselected` and `0 failed`) plus bare `python3 -m pytest` (core behavioral regression tier): owned by `63jod-top59`.
- R-7 coverage retention test (`tests/test_coverage_record.py`), combined targeted suite across all Set test modules (confirming `0 deselected` and `0 failed`), `aw specs check 43hub-hab25`, `aw check specs --agent`, `aw check meta --agent`, `aw sanitize --agent`, dash check on `docs/runner-profiles.md`, and bare `python3 -m pytest` (core behavioral regression tier): owned by `96yih-ruc33`.

## Open questions

### OQ-01: Why split backlog `98kes-mej24` into three children rather than one monolithic plan?

- Blocking: no
- Status: resolved
- Owner: author
- Resolution or deferral rationale: Combining all five remaining gaps into one plan would exceed the followable guidance threshold (`IPD-Z603`: 5 E-items and 8 countable Scope-Paths) by mixing CLI/conformance wiring, OpenCode subprocess launch fallback, coverage retention tests, user documentation, and spec amendments in one approval unit. Splitting into `77daj-nez85` (CLI and `runner_profiles.py`), `63jod-top59` (OpenCode R-6b fallback), and `96yih-ruc33` (R-7 test, docs, and spec amendment) keeps every child at 4 E-items and at most 6 countable Scope-Paths, lets Orders 01 and 02 run in parallel, and guarantees Order 03 documents and amends only verified landed code.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: `aw show 77daj-nez85` showing `status: executed` and `.aw/records/plans/executed/` containing `77daj-nez85`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: `aw show 63jod-top59` showing `status: executed` and `.aw/records/plans/executed/` containing `63jod-top59`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: `aw show 96yih-ruc33` showing `status: executed` and `.aw/records/plans/executed/` containing `96yih-ruc33`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This orchestrator is `to-review` and requires `/plan-review` followed by explicit human approval before execution. An executing agent must not self-approve and must not hand-write a `Readiness` field.

Execution contract:
- Open questions: all open questions are resolved (`OQ-01` resolved); no blocking decision remains before execution.
- Child sequencing: execute children honoring dependencies (`77daj-nez85` and `63jod-top59` in parallel or either order, then `96yih-ruc33`).
- Scope fence: this orchestrator declares only its own plan file in `scope_paths` (inspected with `aw show 92tiq-rig61`) and performs no edits to code, tests, docs, or specs. Commit any manual retirement changes only through path-scoped `aw commit 92tiq-rig61 -- <paths>` (never `git add -A`, `-a`, or `git push`), and verify `git diff --cached --name-only` before any raw commit fallback and after any failed hook.
- Lifecycle ownership (conditional): under `aw oc run` or `aw agy run`, the runner retires this orchestrator automatically to `executed` once `77daj-nez85`, `63jod-top59`, and `96yih-ruc33` all read `executed` on disk; inside a managed worker lane (`AW_EXECUTION_ROLE=worker`), do not run `aw ipd begin` or `aw ipd finalize` (both refuse with `AW-LIFECYCLE-ROLE-001`). When retired by hand outside a runner lane, paste actual command output verifying `V-01` through `V-03` on disk (never claim a child is `executed` without verifying it), confirm `aw ipd lint --phase pre-transition` conforms, and run `aw ipd finalize 92tiq-rig61 --actor <actor> -m "<summary>" --apply`. Never hand-run `git mv` to `executed/`.
