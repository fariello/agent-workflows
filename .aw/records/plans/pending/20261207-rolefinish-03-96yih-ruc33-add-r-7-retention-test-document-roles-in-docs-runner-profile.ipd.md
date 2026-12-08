---
id: 96yih-ruc33
status: auto-approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/96yih-ruc33.jsonl; use `aw show 96yih-ruc33`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add R-7 retention test, document roles in docs/runner-profiles.md, and amend spec 43hub-hab25

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add the missing behavioral test for spec `43hub-hab25` R-7 / A-9 coverage-verdict retention across a model preference change, document the top-level `roles` map and Command-Line Interface (CLI) and fallback contract in `docs/runner-profiles.md`, and amend stale claims in `.aw/records/specs/approved/20260912-peractionmodel-01-43hub-hab25-per-action-model-selection.spec.md` so the approved spec matches verified repository reality.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: R-7 / A-9 coverage retention test

- [x] E-01 Add behavioral tests in `tests/test_coverage_record.py` verifying spec `43hub-hab25` R-7 and A-9: write a coverage verdict under model A via `coverage_record.write`, change the configured model preference to model B (both in `runner_profiles` store preferences and in `state["options"]["model"]`), and assert that `coverage_record.is_current` stays `True`, `runner_shared.probe_orchestrator` serves the cached verdict with `cached=True` and `calls=0` without invoking the model asker, and both `coverage_record.read` and `ProbeOutcome.detail` still report model A as the answering model.
  - Depends on: none
  - Expected outcome: The new test in `tests/test_coverage_record.py` passes and proves that changing a model preference neither invalidates a current coverage verdict nor erases the answering model attribution.
  - Execution state: performed

### Task group 2: User-facing roles documentation

- [x] E-02 Update `docs/runner-profiles.md` (user-facing prose with no em or en dashes) to document the top-level `roles` map: the six closed role names (`write-prose`, `write-code`, `write-code-fast`, `research-online`, `check-content`, `verify`), `roles["verify"]` as tier 4 of the `verify_with` precedence chain (provenance `role-map`, above executor's own launch), reconciliation of the existing `verify_with` host note and `schema_version` 3 paragraph (documenting `roles["verify"]` routing on OpenCode and Antigravity audit turns alongside `aw profile set-role` writing `schema_version` 3 while `clear-role` preserves `cfg.schema_version`), the status of the remaining five roles, `aw profile set-role`, `aw profile clear-role`, `aw profile list` role output (human `role bindings:` footer and `--json` `data.roles`), `remove_profile` refusal for profiles referenced by `roles`, OpenCode R-6b model-unavailable-at-launch warning/fallback/run-state recording (clearly separated from pre-run refusal errors), and error-table entries for unknown role names, dangling role references, object-valued role pairs, and removing a role-referenced profile.
  - Depends on: none
  - Expected outcome: `docs/runner-profiles.md` documents the complete user contract for `roles` and `aw profile set-role`/`clear-role`, reconciles all cross-section statements without internal contradictions, contains zero em or en dashes, and matches the landed CLI and OpenCode fallback behavior from children `77daj-nez85` and `63jod-top59`.
  - Execution state: performed

### Task group 3: Spec 43hub-hab25 amendments

- [x] E-03 Amend `.aw/records/specs/approved/20260912-peractionmodel-01-43hub-hab25-per-action-model-selection.spec.md` (preserving zero em or en dashes so `aw specs check` reports zero `spec.prose-dash` findings) to correct every stale claim across Sections 3, 4.2, 4.4, 4.5, 4.6, 6, 7, 9 (including the COVERAGE summary), and 10 while preserving all settled design decisions, requirement IDs (`R-1`..`R-9`), acceptance IDs (`A-1`..`A-12`), and open question `OQ-01`, and record a dated amendment note via `aw specs note .aw/records/specs/approved/20260912-peractionmodel-01-43hub-hab25-per-action-model-selection.spec.md --message "..."` (updating `.aw/records/meta/43hub-hab25.jsonl`).
  - Depends on: E-01, E-02
  - Expected outcome: Spec `43hub-hab25` accurately cites `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/coverage_record.py`, `SCHEMA_VERSION = 3`, `docs/runner-profiles.md`, `aw profile set-role`/`clear-role`, R-6b fallback (`tests/test_model_unavailable_fallback.py`), R-7 retention (`tests/test_coverage_record.py`), and the narrowed A-12 boundary (stating `roles["verify"]` already routes a model while the remaining five roles remain unconsumed), and `aw specs check 43hub-hab25` passes with zero errors or dash notices.
  - Execution state: performed

### Task group 4: Cross-surface validation and core test suite

- [x] E-04 Run all verification checks across the Set's touched surfaces: `python3 -m pytest tests/test_coverage_record.py tests/test_runner_profiles.py tests/test_runner_profiles_verbs.py tests/test_model_unavailable_fallback.py` (confirming `0 deselected` and `0 failed`), `aw specs check 43hub-hab25`, `aw check specs --agent`, `aw check meta --agent`, `aw sanitize --agent`, a dash check confirming zero em or en dashes in `docs/runner-profiles.md`, and bare `python3 -m pytest` (the core behavioral regression tier).
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Every targeted test suite (`0 deselected`, `0 failed`), `aw specs check 43hub-hab25`, `aw check specs --agent`, `aw check meta --agent`, `aw sanitize --agent`, the dash check on `docs/runner-profiles.md`, and bare `python3 -m pytest` (the core behavioral regression tier) pass cleanly.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/coverage_record.py` (`read`, `is_current`, `write`, `_date_and_model_from_history`) stores the coverage verdict and content-only `probe_cache_digest` in the plan metadata log alongside the answering model (`actor.model`), deriving `(date, model)` from the newest `op == "coverage"` event on read; `agent_workflows/runner_shared.py` (`probe_orchestrator`) consults `coverage_record.is_current` before asking a model and returns `cached=True, calls=0` with `rec.model` in `detail`.
- `agent_workflows/runner_profiles.py` already has `SCHEMA_VERSION = 3` and `SUPPORTED_SCHEMA_VERSIONS = frozenset((1, 2, 3))` (bumped by `38xan-quv61` for `states`), and child `77daj-nez85` wires `aw profile set-role` / `clear-role` with schema version 3 writes.
- `agent_workflows/runners/oc.py` (`resolve_launch_pair`) and `agent_workflows/runners/agy.py` (`_audit_launch_options`) already consume `roles["verify"]` via `runner_profiles.resolve()`. The legacy module paths `oc_runipd.py` and `agy_runipd.py` no longer exist.
- Plans `69qiw-huk95` and `53heq-pic48` are both `executed` under `.aw/records/plans/executed/`.
- User-facing documentation (`docs/runner-profiles.md`) must contain NO em dashes (`\u2014`) or en dashes (`\u2013`) per `AGENTS.md` and `GEMINI.md`, and `aw specs check` enforces `spec.prose-dash` on specs as well.
- Recording a spec note requires the explicit spec file path (`aw specs note .aw/records/specs/approved/20260912-peractionmodel-01-43hub-hab25-per-action-model-selection.spec.md --message "..."`; `specs.run_note` reads `Path(args.path)` directly rather than resolving an `id6` selector) and appends to `.aw/records/meta/43hub-hab25.jsonl` without auto-committing.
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
     - Write a `pass` coverage record with `model="vendor/model-a"` on `self.plan_path` (`id6="abc123"`).
     - Build a `runner_profiles` store switching a profile/role preference from `vendor/model-a` to `vendor/model-b` (via `runner_profiles.set_role` / `runner_profiles.resolve` confirming the resolved preference changed to `vendor/model-b`) and construct a `state` dict with `options={"model": "vendor/model-b"}`.
     - Assert `coverage_record.is_current(...)` is `True`.
     - Construct `target = rs.ProbeTarget(id6="abc123", position=0, setid="demo", path=self.plan_path, text=plan_text)` and call `runner_shared.probe_orchestrator(state, target, repo=self.root, host="oc", retry_budget=0, asker=fail_if_called, commit=False)` with an `asker` callback that fails the test if invoked, and assert `outcome.cached is True`, `outcome.calls == 0`, `outcome.answer == rs.PROBE_ANSWER_NO_EXECUTIONS`, `"vendor/model-a"` is in `outcome.detail`, and `coverage_record.read(...).model == "vendor/model-a"`.
2. **`docs/runner-profiles.md`** (strictly zero em or en dashes):
   - In "Verifying with a different model", insert tier 4 (`roles["verify"]`, provenance `role-map`) before the fallback to executor's own launch, explain how `roles["verify"]` extends `verify_with`, reconcile the host-reach bullet so it accurately notes that OpenCode honors `verify_with` / `roles["verify"]` on verifier and audit turns while Antigravity honors `verify_with` / `roles["verify"]` on audit turns (`_audit_launch_options`, falling back cleanly on cross-runner targets) and leaves execution-turn `verify_with` OpenCode-only, and update the `schema_version` 3 paragraph to state that `aw profile set-role` (like `aw profile set-state`) writes `schema_version` 3 while `aw profile clear-role` preserves `cfg.schema_version`.
   - Add a dedicated section documenting the top-level `roles` map: the six closed role names (`write-prose`, `write-code`, `write-code-fast`, `research-online`, `check-content`, `verify`), `aw profile set-role <role> <profile>` and `aw profile clear-role <role>`, schema version 3 behavior on role writes, which role is actively routed today (`verify` on OpenCode and Antigravity audit turns) versus which five remain validated schema entries awaiting consumers, `remove_profile` refusing deletion of a profile referenced by `roles` (requiring `aw profile clear-role` first), and the intentional refusal of object-valued producing-plus-validating pairs (referencing spec `43hub-hab25` `OQ-01` and the runtime error message's `20jej-fom75` `OQ-05` citation).
   - Add a dedicated subsection (distinct from the pre-run "When something is wrong" table) documenting OpenCode's R-6b model-unavailable-at-launch behavior: loud stderr warning, preserved initial failed log (`<stem>-model-unavailable<suffix>`), durable `model-unavailable-fallback` record in `events.jsonl` and `state["model_fallbacks"]` (plus active attempt `model_fallbacks`) in `state.json`, single fallback to executor launch (`fallback_source="executor-launch"`, for verifier turns with a distinct executor model) or host default (`fallback_source="host-default"`, omitting `--model` and `--variant`), unchanged frozen `state["options"]`, no retry on ordinary nonzero exits, mid-turn failures, or `turn_bound_expiry`, and non-failing completion when the fallback succeeds.
   - Update "Host-neutral `aw profile` management", "When something is wrong", and "Quick reference" tables to include `set-role`, `clear-role`, `list` role output (human `role bindings:` footer and `--json` `data.roles`; `--agent` emits the compact `aw.agent/v1` envelope), and role validation refusals (unknown role name, dangling role reference, object-valued role pair, and removing a role-referenced profile).
3. **`.aw/records/specs/approved/20260912-peractionmodel-01-43hub-hab25-per-action-model-selection.spec.md`** (strictly zero em or en dashes):
   - Update stale module paths (`oc_runipd.py` -> `agent_workflows/runners/oc.py` in Section 3 and elsewhere; `agy_runipd.py` -> `agent_workflows/runners/agy.py` in Sections 6 and 10) and update the Section 4.2 JSON example to `"schema_version": 3`.
   - Amend Section 4.4, R-6, and A-8 to record case B as implemented in `agent_workflows/runners/oc.py` (`run_opencode`, `classify_model_unavailable`) with behavioral test coverage in `tests/test_model_unavailable_fallback.py`.
   - Amend Section 4.5, Section 6 (probe cache bullet), R-7, and A-9 to record that `69qiw-huk95` and `53heq-pic48` are `executed`, the coverage verdict store exists in `agent_workflows/coverage_record.py` (content-only `probe_cache_digest` plus answering model in the metadata log), and R-7 / A-9 is verified in `tests/test_coverage_record.py`.
   - Amend Section 4.6, R-8, and A-10 to record that `SCHEMA_VERSION` is 3 with `SUPPORTED_SCHEMA_VERSIONS = frozenset((1, 2, 3))` (bumped by `38xan-quv61` for `states`, and emitted on role writes by `set_role` / `aw profile set-role`), `docs/runner-profiles.md` now documents `roles`, and schema version 3 is pinned in `tests/test_runner_profiles.py` and `tests/test_runner_profiles_verbs.py` (the legacy end-to-end suite having been retired in `19313eed7`).
   - Amend Section 6 and A-12 to state accurately that `roles["verify"]` already routes the verifier launch (`provenance: role-map`) in `agent_workflows/runners/oc.py` (`resolve_launch_pair`) and `agent_workflows/runners/agy.py` (`_audit_launch_options`), while the remaining five roles (`write-prose`, `write-code`, `write-code-fast`, `research-online`, `check-content`) remain validated schema entries with no consumer yet (A-12 applies to those five unconsumed roles). Update the cross-host note to reflect that `agy` and `kiro` now read `runner_profiles`, while `verify_with` execution-turn routing and R-6b launch fallback remain OpenCode-specific.
   - Update Section 9's COVERAGE summary paragraph so it no longer marks A-8, A-9, and A-10 as outstanding, and update Section 10 (Implementation status) with the current verified status of R-1..R-9, A-1..A-12, and `aw profile set-role`/`clear-role`. Keep `OQ-01` (`Blocking: no`, `Status: open`) intact.
   - Run `aw specs note .aw/records/specs/approved/20260912-peractionmodel-01-43hub-hab25-per-action-model-selection.spec.md --message "..."` to append a dated amendment note in `.aw/records/meta/43hub-hab25.jsonl`.

## Deferred / out of scope (with reason)

- Implementing `aw profile set-role`/`clear-role`: owned by prerequisite child `77daj-nez85`.
  - Carrier: 77daj-nez85
  - Carrier-Evidence: .aw/records/plans/executed/20261207-rolefinish-01-77daj-nez85-add-aw-profile-set-role-and-clear-role-cli-commands-and-sche.ipd.md
- Implementing OpenCode R-6b model-unavailable-at-launch fallback: owned by prerequisite child `63jod-top59`.
  - Carrier: 63jod-top59
  - Carrier-Evidence: .aw/records/plans/executed/20261207-rolefinish-02-63jod-top59-implement-opencode-r-6b-model-unavailable-at-launch-warning.ipd.md
- Promoting spec `43hub-hab25` status to `implemented`: stays `approved` until a maintainer explicitly transitions it with full attestation.
  - Carrier-Declined: human governance gate (`aw specs set implemented` requires maintainer review and cited evidence after execution); not a software backlog obligation.
- Resolving `43hub-hab25` `OQ-01` (producing-plus-validating model pair): non-blocking maintainer design question; R-9's typed refusal stays enforced.
  - Carrier-Declined: already tracked as open non-blocking question `OQ-01` in approved spec `43hub-hab25` with owner `maintainer`, and R-9's typed refusal keeps the pair inexpressible until decided.

## Scope check

- Over-scope: none. Every declared path (`tests/test_coverage_record.py`, `docs/runner-profiles.md`, spec `43hub-hab25`, and `.aw/records/meta/43hub-hab25.jsonl`) directly delivers R-7 testing, R-8 docs, or spec amendment.
- Under-scope: none; prerequisite code changes are enforced via `Item-Dependencies: executed:77daj-nez85, executed:63jod-top59`.

## Required tests / validation

- Targeted suites (confirming `0 deselected` and `0 failed` under default `addopts`):
  - `python3 -m pytest tests/test_coverage_record.py tests/test_runner_profiles.py tests/test_runner_profiles_verbs.py tests/test_model_unavailable_fallback.py`
- Spec, metadata, dash, and leak checks:
  - `aw specs check 43hub-hab25`
  - `aw check specs --agent`
  - `aw check meta --agent`
  - `aw sanitize --agent`
  - Python one-liner verifying zero `\u2014` or `\u2013` characters in `docs/runner-profiles.md`
- Core behavioral regression tier (bare `python3 -m pytest`, the runner merge gate per `CONTRIBUTING.md` and `GEMINI.md` Rule 5; no `-n0`, no extra `-q`, no `-p no:randomly`):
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

- [x] V-01 validates E-01
  - Required evidence: Pasted output of `python3 -m pytest -v tests/test_coverage_record.py` naming the new R-7 retention test and showing it passes with zero model calls on preference change and preserved model A attribution.
  - Observed evidence:
    ```text
    $ python3 -m pytest -vv tests/test_coverage_record.py
    [gw5] [ 11%] PASSED tests/test_coverage_record.py::TestCoverageRecordReadWrite::test_read_absent
    [gw4] [ 22%] PASSED tests/test_coverage_record.py::TestCoverageRecordReadWrite::test_metadata_replacement_in_place
    [gw3] [ 33%] PASSED tests/test_coverage_record.py::TestCoverageRecordReadWrite::test_checklist_edit_makes_is_current_false
    [gw2] [ 44%] PASSED tests/test_coverage_record.py::TestCoverageRecordReadWrite::test_coverage_record_retained_across_model_preference_change
    [gw1] [ 55%] PASSED tests/test_coverage_record.py::TestCoverageRecordReadWrite::test_write_and_read_fail
    [gw2] [ 66%] PASSED tests/test_coverage_record.py::TestCoverageRecordReadWrite::test_host_default_model_token
    [gw3] [ 77%] PASSED tests/test_coverage_record.py::TestCoverageRecordReadWrite::test_fail_coverage_record_retained_across_model_preference_change
    [gw0] [ 88%] PASSED tests/test_coverage_record.py::TestCoverageFingerprintInvariance::test_fingerprints_unchanged_and_receipt_stays_current
    [gw4] [100%] PASSED tests/test_coverage_record.py::TestCoverageRecordReadWrite::test_write_pass_removes_findings_and_lints_conforming
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 9 passed in 2.91s ===============================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted diff summary of `docs/runner-profiles.md` covering `roles`, `roles["verify"]` tier 4, reconciled host-reach and `schema_version` 3 notes, `aw profile set-role`/`clear-role`/`list` output, `remove_profile` refusal for role-referenced profiles, R-6b fallback, and error-table rows, plus pasted command output proving zero `\u2014` or `\u2013` characters in `docs/runner-profiles.md`.
  - Observed evidence:
    ```text
    $ git diff --stat docs/runner-profiles.md
     docs/runner-profiles.md | 179 +++++++++++++++++++++++++++++++++++++++++++-----
     1 file changed, 160 insertions(+), 19 deletions(-)
    ```
    Updated sections in `docs/runner-profiles.md`:
    - "The short version": added `aw profile set-role verify strong` and updated `aw profile list` comment.
    - "Verifying with a different model": added tier 4 (`roles["verify"]`, provenance `role-map`), reconciled host-reach bullet across OpenCode verifier/audit turns and Antigravity audit turns (`_audit_launch_options`), and reconciled `schema_version` 3 paragraph (`set-role` writes v3; `clear-role` preserves `cfg.schema_version`).
    - Added "## Work roles (`roles` map)" with closed 6-role table, consumer status (`verify` active vs five awaiting consumers), `aw profile set-role`/`clear-role`/`list` examples and JSON shape, profile-reference rule, object-valued pair refusal (`43hub-hab25` `OQ-01` / `20jej-fom75` `OQ-05`), `remove_profile` refusal requiring `clear-role` first, and listing output (`role bindings:` footer, `--json` `data.roles`, compact `--agent` `aw.agent/v1` envelope).
    - Added "### Launch-time model unavailability on OpenCode (fallback behavior)" with Mermaid flowchart covering `<stem>-model-unavailable<suffix>`, stderr warning, `events.jsonl` and `state.json` `model_fallbacks`, `executor-launch` vs `host-default` single retry, unchanged frozen `state["options"]`, and non-retry boundaries.
    - Reconciled OS sandbox Antigravity bullet (`aw agy run` ignores `execution_profile` while reading `runner-profiles.json` for `validate` and audit-turn `verify_with`/`roles["verify"]`).
    - Updated "Host-neutral `aw profile` management", "When something is wrong" (unknown role, dangling role reference, object-valued role pair, removing role-referenced profile), and "Quick reference".
    ```text
    $ python3 -c '... count em/en dashes ...'
    docs/runner-profiles.md: em_dashes=0 en_dashes=0
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted output of `aw specs check 43hub-hab25` confirming spec `43hub-hab25` conforms with zero errors or dash notices, plus `aw show 43hub-hab25 --history` showing the appended amendment note and a summary of corrected sections (3, 4.2, 4.4, 4.5, 4.6, 6, 7, 9, 10).
  - Observed evidence:
    Corrected sections in `.aw/records/specs/approved/20260912-peractionmodel-01-43hub-hab25-per-action-model-selection.spec.md`:
    - Section 3: replaced `oc_runipd.py` with `agent_workflows/runners/oc.py` (`resolve_launch_profile`, `resolve_launch_pair`).
    - Section 4.2: updated JSON example to `"schema_version": 3`.
    - Section 4.4: recorded R-6 case B implementation in `agent_workflows/runners/oc.py` (`63jod-top59`, `tests/test_model_unavailable_fallback.py`).
    - Section 4.5: updated `53heq-pic48` and `69qiw-huk95` to `executed`, cited `agent_workflows/coverage_record.py` and `tests/test_coverage_record.py`.
    - Section 4.6: recorded `SCHEMA_VERSION = 3`, `SUPPORTED_SCHEMA_VERSIONS = frozenset((1, 2, 3))`, `aw profile set-role`/`clear-role`, `docs/runner-profiles.md`, and current test pins (noting retired e2e suite `19313eed7`).
    - Section 6: documented `roles["verify"]` consumption on OpenCode and Antigravity audit turns, five unconsumed roles, cross-host `runner_profiles` adoption across `oc`/`agy`/`kiro`, and `coverage_record.py` cache ownership.
    - Section 7: updated R-6, R-8, and R-9 references while preserving `R-1`..`R-9`.
    - Section 9: updated A-8, A-9, A-10, narrowed A-12 to the five unconsumed roles, and updated the COVERAGE summary while preserving `A-1`..`A-12` and `OQ-01`.
    - Section 10: updated implementation status with verified landed plans and kept `status: approved` and the `host_adapters.py` naming hazard.
    ```text
    $ aw specs check 43hub-hab25
    aw specs check: all specs conform. 1 specs checked.

    $ aw show 43hub-hab25 --history (tail)
       8  2026-12-08T00:10:55.062699+00:00  note        aw specs  Amended Sections 3, 4.2, 4.4, 4.5, 4.6, 6, 7, 9, and 10 per IPD 96yih-ruc33 (Set rolefinish): updated module paths to agent_workflows/runners/oc.py and agy.py, recorded SCHEMA_VERSION 3 and aw profile set-role/clear-role (77daj-nez85), OpenCode R-6b fallback (63jod-top59), coverage_record.py R-7 retention tests and docs/runner-profiles.md roles docs (96yih-ruc33), and narrowed A-12 to the five unconsumed roles; status remains approved and OQ-01 remains open.
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted output of `python3 -m pytest tests/test_coverage_record.py tests/test_runner_profiles.py tests/test_runner_profiles_verbs.py tests/test_model_unavailable_fallback.py` (confirming `0 deselected` and `0 failed`), `aw specs check 43hub-hab25`, `aw check specs --agent`, `aw check meta --agent`, `aw sanitize --agent`, and bare `python3 -m pytest` (confirming the core behavioral regression tier passes cleanly).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_coverage_record.py tests/test_runner_profiles.py tests/test_runner_profiles_verbs.py tests/test_model_unavailable_fallback.py
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    104 passed in 4.25s

    $ aw specs check 43hub-hab25
    aw specs check: all specs conform. 1 specs checked.

    $ aw check specs --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"specs","findings":1,"findings_by_severity":{"error":0,"warning":0,"info":1},"evidence":["inventory","rules"],"diagnostics":[{"location":"<collisions>","rule":"check.collisions-not-checked"}],"next":"aw specs check"}

    $ aw check meta --agent
    {"schema":"aw.agent/v1","kind":"summary","cmd":"check meta","outcome":"clean","exit":0,"total":0,"emitted":0,"omitted":0,"complete":true,"checked":3817,"counts_by_rule":{},"not_applicable":[]}

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11521,"findings":0,"evidence":["leak-scan"],"next":null}

    $ aw suite
    Core tier wall time: 82.59s exceeded budget of 30.00s.
    Host 1-minute load average: 6.97 on 12 CPUs
    Core tier budget not enforced: AW_CORE_BUDGET_ENFORCE=0
    NOTE: 9523 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3922 passed, 1 skipped, 11 warnings in 82.59s (0:01:22) [exit 0]
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan is `to-review` and requires `/plan-review` followed by explicit human approval before execution. An executing agent must not self-approve and must not hand-write a `Readiness` field.

Execution contract:
- Open questions: all open questions are resolved (`OQ-01` resolved); no blocking decision remains before execution.
- Lifecycle ownership (conditional): in a standalone or hand-run session outside a managed worker lane, run `aw ipd begin 96yih-ruc33 --actor <actor>` before editing files and finalize with `aw ipd finalize 96yih-ruc33 --actor <actor> -m "<summary>" --apply` only after every `E-*` is `performed`, every `V-*` carries pasted evidence and `Result: pass`, and `aw ipd lint --phase pre-transition` conforms. In a runner-managed worker lane (`AW_EXECUTION_ROLE=worker`), do not invoke `aw ipd begin` or `aw ipd finalize` (both refuse with `AW-LIFECYCLE-ROLE-001`); write the required lane-relative outcome JSON and let the driver perform lifecycle transitions from the coordinator role. Never hand-run `git mv` to `executed/`.
- Commit only files changed for this plan (declared `scope_paths`, inspected with `aw show 96yih-ruc33`) through `aw commit 96yih-ruc33 -- <paths>`; never use `git add -A`, `-a`, or `git push`. Any authorized out-of-scope edit or unmodified declared path requires explicit `--scope-reason` or `--scope-ack` at finalize.
- Verify the staged set with `git diff --cached --name-only` before any raw commit fallback and re-verify after any failed hook.
- Paste actual command output for every `V-*` item above; never claim a test passed without running it.
