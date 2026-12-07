---
id: 96yih-ruc33
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/96yih-ruc33.jsonl; use `aw show 96yih-ruc33`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add R-7 retention test, document roles in docs/runner-profiles.md, and amend spec 43hub-hab25

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add the missing behavioral test for spec `43hub-hab25` R-7 / A-9 coverage-verdict retention across a model preference change, document the top-level `roles` map and CLI/fallback contract in `docs/runner-profiles.md`, and amend stale claims in `.aw/records/specs/approved/20260912-peractionmodel-01-43hub-hab25-per-action-model-selection.spec.md` so the approved spec matches verified repository reality.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: R-7 / A-9 coverage retention test

- [ ] E-01 Add behavioral tests in `tests/test_coverage_record.py` verifying spec `43hub-hab25` R-7 and A-9: write a coverage verdict under model A via `coverage_record.write`, change the configured model preference to model B (both in `runner_profiles` store preferences and in `state["options"]["model"]`), and assert that `coverage_record.is_current` stays `True`, `runner_shared.probe_orchestrator` serves the cached verdict with `cached=True` and `calls=0` without invoking the model asker, and both `coverage_record.read` and `ProbeOutcome.detail` still report model A as the answering model.
  - Depends on: none
  - Expected outcome: The new test in `tests/test_coverage_record.py` passes and proves that changing a model preference neither invalidates a current coverage verdict nor erases the answering model attribution.
  - Execution state: pending

### Task group 2: User-facing roles documentation

- [ ] E-02 Update `docs/runner-profiles.md` (user-facing prose with no em or en dashes) to document the top-level `roles` map: the six closed role names (`write-prose`, `write-code`, `write-code-fast`, `research-online`, `check-content`, `verify`), `roles["verify"]` as tier 4 of the `verify_with` precedence chain (provenance `role-map`, above executor's own launch) and the status of the remaining five roles, `aw profile set-role`, `aw profile clear-role`, and `aw profile list` role output, `schema_version` 3 writes when setting roles, OpenCode R-6b model-unavailable-at-launch warning/fallback/run-state recording, and error-table entries for unknown role names, dangling role references, and object-valued role pairs.
  - Depends on: none
  - Expected outcome: `docs/runner-profiles.md` documents the complete user contract for `roles` and `aw profile set-role`/`clear-role`, contains zero em or en dashes, and matches the landed CLI and OpenCode fallback behavior from children `77daj-nez85` and `63jod-top59`.
  - Execution state: pending

### Task group 3: Spec 43hub-hab25 amendments

- [ ] E-03 Amend `.aw/records/specs/approved/20260912-peractionmodel-01-43hub-hab25-per-action-model-selection.spec.md` to correct every stale claim while preserving all settled design decisions, requirement IDs (`R-1`..`R-9`), acceptance IDs (`A-1`..`A-12`), and open question `OQ-01`, and record a dated amendment note via `aw specs note 43hub-hab25` (updating `.aw/records/meta/43hub-hab25.jsonl`).
  - Depends on: E-01, E-02
  - Expected outcome: Spec `43hub-hab25` accurately cites `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/coverage_record.py`, `SCHEMA_VERSION = 3`, `docs/runner-profiles.md`, `aw profile set-role`/`clear-role`, R-6b fallback (`tests/test_model_unavailable_fallback.py`), R-7 retention (`tests/test_coverage_record.py`), and the narrowed A-12 boundary (stating `roles["verify"]` already routes a model while the remaining five roles remain unconsumed), and `aw specs check` passes with zero errors.
  - Execution state: pending

### Task group 4: Cross-surface validation and full test suite

- [ ] E-04 Run all verification checks across the Set's touched surfaces: `tests/test_coverage_record.py`, `tests/test_runner_profiles.py`, `tests/test_runner_profiles_verbs.py`, `tests/test_model_unavailable_fallback.py`, `aw specs check`, `aw check`, `aw sanitize --agent`, a dash check confirming zero em or en dashes in `docs/runner-profiles.md`, and bare `python3 -m pytest`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Every targeted test suite, `aw specs check`, `aw check`, `aw sanitize --agent`, the dash check on `docs/runner-profiles.md`, and bare `python3 -m pytest` pass cleanly.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/coverage_record.py` (`read`, `is_current`, `write`) stores the coverage verdict and content-only `probe_cache_digest` in the plan metadata log alongside the answering model (`actor.model`), and `agent_workflows/runner_shared.py` (`probe_orchestrator`) consults `coverage_record.is_current` before asking a model and returns `cached=True, calls=0` with `rec.model` in `detail`.
- `agent_workflows/runner_profiles.py` already has `SCHEMA_VERSION = 3` and `SUPPORTED_SCHEMA_VERSIONS = frozenset((1, 2, 3))` (bumped by `38xan-quv61` for `states`), and child `77daj-nez85` wires `aw profile set-role` / `clear-role` with schema v3 writes.
- `agent_workflows/runners/oc.py` (`resolve_launch_pair`) and `agent_workflows/runners/agy.py` (`_audit_launch_options`) already consume `roles["verify"]` via `runner_profiles.resolve()`. The legacy module paths `oc_runipd.py` and `agy_runipd.py` no longer exist.
- Plans `69qiw-huk95` and `53heq-pic48` are both `executed` under `.aw/records/plans/executed/`.
- User-facing documentation (`docs/runner-profiles.md`) must contain NO em dashes (`\u2014`) or en dashes (`\u2013`) per `AGENTS.md` and `GEMINI.md`.
- Recording a spec note via `aw specs note 43hub-hab25 --message "..."` appends to `.aw/records/meta/43hub-hab25.jsonl` without auto-committing.
- Do NOT change spec `43hub-hab25`'s status from `approved` to `implemented` unless every cited requirement and acceptance criterion is empirically verified; keep `43hub-hab25` at `approved` and leave status promotion to the maintainer.

## Findings

| Id | Observation | Impact |
|---|---|---|
| F-01 | `agent_workflows/coverage_record.py` implements R-7 in practice (content-only `probe_cache_digest`, answering model stored in metadata log), but `tests/test_coverage_record.py` has no test asserting retention across a model preference change. | Acceptance criterion A-9 lacks explicit behavioral test evidence. |
| F-02 | `docs/runner-profiles.md` never mentions `roles`, omits `roles["verify"]` from the `verify_with` precedence list, omits `aw profile set-role`/`clear-role`, and omits R-6b model-unavailable fallback. | Spec `43hub-hab25` R-8 / A-10 documentation deliverable is incomplete. |
| F-03 | Spec `43hub-hab25` contains multiple stale claims from 2026-09-13: cites deleted paths `oc_runipd.py` and `agy_runipd.py`; Section 4.5 claims `69qiw-huk95` and `53heq-pic48` are unexecuted and no verdict store exists; Section 4.6 and Section 10 claim `SCHEMA_VERSION` is 2; Section 6 and A-12 claim a populated role map routes no model and `agy` has zero `runner_profiles` calls; Section 9 marks A-8, A-9, and A-10 outstanding. | Readers and spec audits see false claims that conflict with current `main`. |

## Proposed changes (ordered, validatable)

```mermaid
erDiagram
    SPEC_43HUB_HAB25 ||--o{ COVERAGE_RECORD_TESTS : "R-7 / A-9 verified by"
    SPEC_43HUB_HAB25 ||--o{ RUNNER_PROFILES_DOC : "R-8 / A-10 documented in"
    SPEC_43HUB_HAB25 ||--o{ OC_FALLBACK_TESTS : "R-6b / A-8 verified by"
    SPEC_43HUB_HAB25 ||--o{ PROFILE_CLI_TESTS : "set-role / v3 verified by"
```

1. **`tests/test_coverage_record.py`**:
   - Add a test method (e.g. `test_coverage_record_retained_across_model_preference_change`) in `TestCoverageRecordReadWrite`:
     - Write a `pass` coverage record with `model="vendor/model-a"` on an orchestrator plan.
     - Build a `runner_profiles` store switching a role/profile preference from `vendor/model-a` to `vendor/model-b` and construct a `state` dict with `options={"model": "vendor/model-b"}`.
     - Assert `coverage_record.is_current(...)` is `True`.
     - Call `runner_shared.probe_orchestrator` with an `asker` callback that fails the test if invoked, and assert `outcome.cached is True`, `outcome.calls == 0`, `outcome.answer == rs.PROBE_ANSWER_NO_EXECUTIONS`, `"vendor/model-a"` is in `outcome.detail`, and `coverage_record.read(...).model == "vendor/model-a"`.
2. **`docs/runner-profiles.md`** (strictly zero em or en dashes):
   - In "Verifying with a different model", insert tier 4 (`roles["verify"]`, provenance `role-map`) before the fallback to executor's own launch, and explain how `roles["verify"]` extends `verify_with`.
   - Add a dedicated section documenting the top-level `roles` map: the six closed role names (`write-prose`, `write-code`, `write-code-fast`, `research-online`, `check-content`, `verify`), `aw profile set-role <role> <profile>` and `aw profile clear-role <role>`, schema version 3 behavior on role writes, which role is actively routed today (`verify` on OpenCode and Antigravity audit turns) versus which five remain validated schema entries awaiting consumers, and the intentional refusal of object-valued producing-plus-validating pairs (referencing spec `43hub-hab25` OQ-01).
   - Document OpenCode's R-6b model-unavailable-at-launch behavior: loud stderr warning, durable `model-unavailable-fallback` record in `events.jsonl` and `state.json`, single fallback to executor launch (for verifier turns) or host default, and non-failing completion when the fallback succeeds.
   - Update "Host-neutral `aw profile` management", "When something is wrong", and "Quick reference" tables to include `set-role`, `clear-role`, `list` role output, and role validation refusals.
3. **`.aw/records/specs/approved/20260912-peractionmodel-01-43hub-hab25-per-action-model-selection.spec.md`**:
   - Update stale module paths (`oc_runipd.py` -> `agent_workflows/runners/oc.py`; `agy_runipd.py` -> `agent_workflows/runners/agy.py`).
   - Amend Section 4.4, R-6, and A-8 to record case B as implemented in `agent_workflows/runners/oc.py` (`run_opencode`, `classify_model_unavailable`) with behavioral test coverage in `tests/test_model_unavailable_fallback.py`.
   - Amend Section 4.5, R-7, and A-9 to record that `69qiw-huk95` and `53heq-pic48` are `executed`, the coverage verdict store exists in `agent_workflows/coverage_record.py` (content-only `probe_cache_digest` plus answering model in the metadata log), and R-7 / A-9 is verified in `tests/test_coverage_record.py`.
   - Amend Section 4.6, R-8, and A-10 to record that `SCHEMA_VERSION` is 3 with `SUPPORTED_SCHEMA_VERSIONS = frozenset((1, 2, 3))` (bumped by `38xan-quv61` for `states`, and emitted on role writes by `set_role` / `aw profile set-role`), `docs/runner-profiles.md` now documents `roles`, and schema version 3 is pinned in `tests/test_runner_profiles.py` and `tests/test_runner_profiles_verbs.py` (the legacy end-to-end suite having been retired in `19313eed7`).
   - Amend Section 6 and A-12 to state accurately that `roles["verify"]` already routes the verifier launch (`provenance: role-map`) in `agent_workflows/runners/oc.py` (`resolve_launch_pair`) and `agent_workflows/runners/agy.py` (`_audit_launch_options`), while the remaining five roles (`write-prose`, `write-code`, `write-code-fast`, `research-online`, `check-content`) remain validated schema entries with no consumer yet (A-12 applies to those five unconsumed roles). Update the cross-host note to reflect that `agy` and `kiro` now read `runner_profiles`, while `verify_with` execution-turn routing and R-6b launch fallback remain OpenCode-specific.
   - Update Section 10 (Implementation status) with the current verified status of R-1..R-9, A-1..A-12, and `aw profile set-role`/`clear-role`. Keep `OQ-01` (`Blocking: no`, `Status: open`) intact.
   - Run `aw specs note 43hub-hab25 --message "..."` to append a dated amendment note in `.aw/records/meta/43hub-hab25.jsonl`.

## Deferred / out of scope (with reason)

- Implementing `aw profile set-role`/`clear-role`: owned by prerequisite child `77daj-nez85`.
  - Carrier: 77daj-nez85
- Implementing OpenCode R-6b model-unavailable-at-launch fallback: owned by prerequisite child `63jod-top59`.
  - Carrier: 63jod-top59
- Promoting spec `43hub-hab25` status to `implemented`: stays `approved` until a maintainer explicitly transitions it with full attestation.
  - Carrier-Declined: human governance gate (`aw specs set implemented` requires maintainer review and cited evidence after execution); not a software backlog obligation.
- Resolving `43hub-hab25` `OQ-01` (producing-plus-validating model pair): non-blocking maintainer design question; R-9's typed refusal stays enforced.
  - Carrier-Declined: already tracked as open non-blocking question `OQ-01` in approved spec `43hub-hab25` with owner `maintainer`, and R-9's typed refusal keeps the pair inexpressible until decided.

## Scope check

- Over-scope: none. Every declared path (`tests/test_coverage_record.py`, `docs/runner-profiles.md`, spec `43hub-hab25`, and `.aw/records/meta/43hub-hab25.jsonl`) directly delivers R-7 testing, R-8 docs, or spec amendment.
- Under-scope: none; prerequisite code changes are enforced via `Item-Dependencies: executed:77daj-nez85, executed:63jod-top59`.

## Required tests / validation

- Targeted suites:
  - `python3 -m pytest tests/test_coverage_record.py tests/test_runner_profiles.py tests/test_runner_profiles_verbs.py tests/test_model_unavailable_fallback.py`
- Spec, repository, dash, and leak checks:
  - `aw specs check`
  - `aw check`
  - `aw sanitize --agent`
  - Python one-liner verifying zero `\u2014` or `\u2013` characters in `docs/runner-profiles.md`
- Full repository suite (bare):
  - `python3 -m pytest`

## Spec / documentation sync

- This child directly performs the `docs/runner-profiles.md` documentation update and the `.aw/records/specs/approved/20260912-peractionmodel-01-43hub-hab25-per-action-model-selection.spec.md` amendment (plus its companion note in `.aw/records/meta/43hub-hab25.jsonl`) for the entire `rolefinish` Set.

## Open questions

### OQ-01: Should this plan preserve `A-12` by narrowing it to the five unconsumed roles rather than deleting `A-12`?

- Blocking: no
- Status: resolved
- Owner: author
- Resolution or deferral rationale: Narrow `A-12` in place rather than deleting it. Preserving stable acceptance criterion IDs (`A-1`..`A-12`) prevents dangling cross-references in reviews and audit tools (`tests/test_production_checks_trace.py`), while narrowing `A-12` to the five unconsumed roles (`write-prose`, `write-code`, `write-code-fast`, `research-online`, `check-content`) keeps its original intent accurate now that `roles["verify"]` routes the verifier launch.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted output of `python3 -m pytest tests/test_coverage_record.py` naming the new R-7 retention test and showing it passes with zero model calls on preference change and preserved model A attribution.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted diff summary of `docs/runner-profiles.md` covering `roles`, `roles["verify"]` tier 4, `aw profile set-role`/`clear-role`, R-6b fallback, and error-table rows, plus pasted command output proving zero `\u2014` or `\u2013` characters in `docs/runner-profiles.md`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted output of `aw specs check` confirming spec `43hub-hab25` conforms, plus `aw show 43hub-hab25 --history` showing the appended amendment note and a summary of corrected sections (4.4, 4.5, 4.6, 6, 7, 9, 10).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted output of `python3 -m pytest tests/test_coverage_record.py tests/test_runner_profiles.py tests/test_runner_profiles_verbs.py tests/test_model_unavailable_fallback.py`, `aw check`, `aw sanitize --agent`, and bare `python3 -m pytest`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan is `to-review` and requires `/plan-review` followed by explicit human approval before execution. An executing agent must not self-approve and must not hand-write a `Readiness` field.

Execution contract:
- Run `aw ipd begin 96yih-ruc33 --actor <actor>` before editing files.
- Commit only files changed for this plan through `aw commit 96yih-ruc33 -- <paths>`; never use `git add -A`, `-a`, or `git push`.
- Verify the staged set with `git diff --cached --name-only` before any raw commit fallback and re-verify after any failed hook.
- Paste actual command output for every `V-*` item above; never claim a test passed without running it.

Post-gate lifecycle move: after every `E-*` is `performed` and every `V-*` carries pasted evidence and `Result: pass`, confirm `aw ipd lint --phase pre-transition` conforms, then finalize with `aw ipd finalize 96yih-ruc33 --actor <actor> -m "<summary>" --apply` (do not run `aw ipd finalize` inside a managed worker lane where the driver owns finalization).
