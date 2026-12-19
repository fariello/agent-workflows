---
id: 69xaf-fov13
status: not-executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/69xaf-fov13.jsonl; use `aw show 69xaf-fov13`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Mechanically require --by-human on aw ipd set approved for plans (spec 96kuv-bif43 OQ-03)

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement the recommendation of `OQ-03` in approved specification `96kuv-bif43` as a standalone child plan: audit and migrate in-repo callers and tests that invoke `aw ipd set approved` without `--by-human`, enforce `--by-human` mechanically in `agent_workflows/status_set.py` for non-interactive and machine-mode plan approvals (mirroring specifications), and verify the gate and quick-pipeline non-approval invariant with behavioral tests. Neither Part 1 nor Part 2 depends on this plan, so declining `OQ-03` retires this plan to `not-executed` without affecting any sibling.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Compatibility census, mechanical enforcement, and verification

- [ ] E-01 Run a fresh execution-HEAD census of every caller, help/remediation string, workflow prompt, and test fixture invoking `aw ipd set approved` without `--by-human`, and update the in-scope test fixtures and bare remediation hints (`96kuv-bif43 R-07`).
  1. Search `agent_workflows/`, `tests/`, and `.aw/system/` at execution HEAD for `ipd set approved` and `status_set` calls setting `approved` on plans without `--by-human`.
  2. Update the remediation string in `agent_workflows/status_set.py` (where `aw ipd set approved <ids>` is suggested without `--by-human`) and update test fixtures in `tests/test_plan_priority_required.py`, `tests/test_review_staleness_advisory.py`, `tests/test_dep_recovery_and_orch_approval_warning.py`, and `tests/test_runner_runnable_frontier.py` (justifying any additional test fixtures discovered at execution HEAD via `--scope-reason` at finalize) so existing legitimate tests pass `--by-human`.
  3. Record the complete compatibility census in `V-01` evidence so reviewers can verify every affected caller.
  - Depends on: none
  - Expected outcome: Every legitimate in-repo test and remediation message targeting `aw ipd set approved` passes `--by-human` and is accounted for in the census (`96kuv-bif43 R-07`).
  - Execution state: pending

- [ ] E-02 Enforce `--by-human` mechanically for plan `->approved` transitions in `agent_workflows/status_set.py` (`96kuv-bif43 R-07`).
  1. In `agent_workflows/status_set.py::validate_transition_allowed`, extend the plan (`rec.record_type == "plans"`) transition check when `norm_status == "approved"` and `old_status != "approved"`, mirroring the existing spec branch: on an interactive TTY (neither `--agent` nor `--json`), auto-set `args.by_human = True`; on a non-interactive caller or `--agent`/`--json` without `--by-human`, return `(False, ...)` naming `--by-human` so `aw ipd set approved` exits nonzero and leaves both the plan file and `.aw/records/meta/<id6>.jsonl` unchanged.
  2. Preserve `auto-approved` as the distinct automated sibling status (`ipd_schema.READY_TO_EXECUTE`): `aw ipd set auto-approved` remains unaffected by `--by-human`, and no quick-pipeline code path writes `approved`.
  - Depends on: E-01
  - Expected outcome: Non-interactive or machine-mode `aw ipd set approved <plan>` without `--by-human` fails closed with nonzero exit and zero writes, while `--by-human` (or an interactive human TTY) succeeds (`96kuv-bif43 R-07`).
  - Execution state: pending

- [ ] E-03 Write behavioral tests in `tests/test_ipd_set_approved_by_human.py` verifying mechanical refusal without `--by-human`, success with `--by-human`, and non-interference with `auto-approved` and quick-pipeline code (`96kuv-bif43 R-07`).
  1. Test that `aw ipd set approved <id6>` (non-interactive / `--agent`) without `--by-human` exits nonzero, prints a message naming `--by-human`, and leaves the plan status and metadata log unchanged.
  2. Test that `aw ipd set approved <id6> --by-human --message "approved by maintainer"` exits 0, moves the plan to `approved`, and records human approval.
  3. Test that `aw ipd quick` and quick-pipeline admission paths never write `approved` or `approval` metadata, and that `auto-approved` stays separate from `approved`.
  - Depends on: E-02
  - Expected outcome: All behavioral assertions for `OQ-03` mechanical enforcement and quick-pipeline non-approval pass (`96kuv-bif43 R-07`).
  - Execution state: pending

- [ ] E-04 Run targeted tests, type checks, bare full pytest, repository checks, and commit path-scoped via `aw commit 69xaf-fov13 -- <paths>`.
  1. Run `python3 -m pytest tests/test_ipd_set_approved_by_human.py tests/test_plan_priority_required.py tests/test_review_staleness_advisory.py tests/test_dep_recovery_and_orch_approval_warning.py tests/test_runner_runnable_frontier.py`.
  2. Run `python3 -m mypy agent_workflows/status_set.py`.
  3. Run bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent`.
  4. Commit only declared `Scope-Paths` (plus this plan, with `--scope-reason` for any additional migrated test fixture) via `aw commit 69xaf-fov13 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: Full test suite, mypy, `aw attention --check`, and `aw sanitize --agent` pass with zero regressions, and a clean path-scoped commit lands.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/status_set.py::validate_transition_allowed` already enforces `--by-human` with interactive-TTY auto-attestation for `rec.record_type == "specs"` via `attention_contract.TRANSITION_AUTHORITY`.
- `agent_workflows/status_set.py::run_approve_command` (`aw approve`) already requires `--by-human` and `--message` on non-interactive or `--agent`/`--json` calls for both plans and specs.
- Authoring-time grep over `agent_workflows/`, `tests/`, and `.aw/system/` identified bare `aw ipd set approved` remediation strings and test fixtures in `agent_workflows/status_set.py`, `tests/test_plan_priority_required.py`, `tests/test_review_staleness_advisory.py`, `tests/test_dep_recovery_and_orch_approval_warning.py`, and `tests/test_runner_runnable_frontier.py`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/status_set.py::validate_transition_allowed` (`rec.record_type == "specs"`) | Specs enforce `--by-human` mechanically in `validate_transition_allowed`, while plans fall through without requiring `--by-human`, recording `recorded via aw ipd set` instead of refusing. |
| F-02 | `rg` census of `aw ipd set approved` across `agent_workflows/` and `tests/` | Most user-facing docs and `partition.py` already print `--by-human`, while several test suites and one `status_set.py` remediation hint still omit `--by-human` and must be updated together with the gate. |
| F-03 | Spec `96kuv-bif43` Section 5.1 and `OQ-03` | `OQ-03` recommends adopting mechanical `--by-human` enforcement as a standalone child plan in this Set with a compatibility census; neither Part 1 nor Part 2 depends on it. |

## Proposed changes (ordered, validatable)

1. `E-01`: Complete the execution-HEAD compatibility census and update affected in-repo bare `aw ipd set approved` callers and tests.
2. `E-02`: Add mechanical `--by-human` enforcement for plan `->approved` transitions in `agent_workflows/status_set.py::validate_transition_allowed`.
3. `E-03`: Add `tests/test_ipd_set_approved_by_human.py`.
4. `E-04`: Run targeted pytest, mypy, bare full pytest, `aw attention --check`, and `aw sanitize --agent`, then commit path-scoped.

```mermaid
flowchart TD
    Call["aw ipd set approved <plan>"] --> Mode{"Interactive TTY and not --agent/--json?"}
    Mode -->|Yes| AutoSet["Auto-set by_human=True"]
    Mode -->|No| Flag{"--by-human supplied?"}
    Flag -->|No| Refuse["Exit nonzero; leave plan and meta log unchanged"]
    Flag -->|Yes| Gates["Run readiness and approval_refusals gates"]
    AutoSet --> Gates
    Gates -->|Pass| Apply["Transition plan to approved with human attestation"]
    Gates -->|Fail| RefuseGate["Refuse with gate diagnostic"]
```

## Deferred / out of scope (with reason)

- Part 1 schema, CLI `aw ipd quick`, and plan-side bug release-gate check: owned by sibling children `90bof-xow27` (Order 01), `39zuj-qah75` (Order 02), and `29mem-vag24` (Order 03).
  - Carrier: 90bof-xow27, 39zuj-qah75, 29mem-vag24
  - Carrier-Evidence: .aw/records/plans/executed/20261211-qpipe-01-90bof-xow27-register-pipeline-metadata-quickpipe-excluded-paths-config-a.ipd.md
- Part 2 runner auto-approval integration and simulation tests: owned by sibling children `21wid-qam78` (Order 05) and `47rut-naz27` (Order 06).
  - Carrier: 21wid-qam78, 47rut-naz27

## Scope check

- Over-scope: none. This plan is isolated to mechanical `--by-human` enforcement on `aw ipd set approved` and the caller/test compatibility updates it requires.
- Under-scope: none. Any additional bare test callers discovered at execution HEAD are included via the E-01 census and `--scope-reason`.

## Required tests / validation

- `python3 -m pytest -v tests/test_ipd_set_approved_by_human.py tests/test_plan_priority_required.py tests/test_review_staleness_advisory.py tests/test_dep_recovery_and_orch_approval_warning.py tests/test_runner_runnable_frontier.py` (`V-01`, `V-02`, `V-03`, `V-04`).
- `python3 -m mypy agent_workflows/status_set.py`, bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Updates bare `aw ipd set approved` remediation strings discovered in `E-01` to include `--by-human`. No changes to approved specification `96kuv-bif43`.

## Open questions

### OQ-01: Adopt or decline mechanical --by-human enforcement on aw ipd set approved (spec 96kuv-bif43 OQ-03)

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Specification `96kuv-bif43` `OQ-03` remains open and non-blocking with a moderate recommendation to adopt mechanical `--by-human` refusal on `aw ipd set approved` as its own child plan with a compatibility census. This plan is drafted to execute that recommended adoption when the maintainer grants human approval (`Status: approved`). Because no Part 1 or Part 2 sibling depends on this plan, if the maintainer declines `OQ-03`, the maintainer retires this plan to `not-executed` (`aw ipd set not-executed 69xaf-fov13`) and the orchestrator rolls up cleanly without it. RESOLVED 2026-12-12 by the user via /askme: Keep the existing plan approval behavior; do not require `--by-human` for non-interactive or machine-mode plan approval. No reason was given. This decision does not approve or execute this plan; its retirement remains a separate lifecycle action.
- Carrier-Declined: resolved by maintainer at human approval of this plan (adopting execution or retiring this plan to not-executed); upstream approved spec `96kuv-bif43` `OQ-03` already records the decision surface.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste the execution-HEAD `rg` census output for bare `aw ipd set approved` calls and `git diff --stat` listing every migrated caller/test fixture.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste pytest output from `python3 -m pytest -k by_human tests/test_ipd_set_approved_by_human.py` confirming non-interactive `aw ipd set approved` without `--by-human` exits nonzero and leaves the plan and metadata log unchanged, while `--by-human` succeeds. Code path: `agent_workflows/status_set.py::validate_transition_allowed` (updated by E-02).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste full verbose pytest output from `python3 -m pytest -v tests/test_ipd_set_approved_by_human.py` showing 0 failures and confirming both the `--by-human` mechanical refusal/acceptance behavior and that no quick-pipeline code path writes `approved` (`96kuv-bif43 AC-05`). Code path: `tests/test_ipd_set_approved_by_human.py` (added by E-03) driving `status_set` and `aw ipd quick`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste outputs and exit codes from `python3 -m mypy agent_workflows/status_set.py` (exit 0), bare `python3 -m pytest` (0 failures), `aw attention --check` (exit 0), `aw sanitize --agent` (clean), and `git show --stat HEAD` confirming a clean path-scoped commit via `aw commit 69xaf-fov13 -- <paths>`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Do not approve or execute this plan under the current `OQ-01` disposition: on 2026-12-12 the maintainer declined specification `96kuv-bif43` `OQ-03` via `/askme` ("Keep the existing plan approval behavior; do not require `--by-human` for non-interactive or machine-mode plan approval"). Retire this plan to `not-executed` (`aw ipd set not-executed 69xaf-fov13`) unless the maintainer explicitly reopens `OQ-03` and approves a revised plan. If reopened and executed after human approval (`Status: approved`) and prerequisite child `39zuj-qah75` (`executed`): scope fence (declared `scope_paths` in `.aw/records/meta/69xaf-fov13.jsonl`, inspected with `aw show 69xaf-fov13`) is `agent_workflows/status_set.py`, `tests/test_ipd_set_approved_by_human.py`, `tests/test_plan_priority_required.py`, `tests/test_review_staleness_advisory.py`, `tests/test_dep_recovery_and_orch_approval_warning.py`, and `tests/test_runner_runnable_frontier.py` (plus this plan); justify any additional migrated caller outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste actual command output for every verification claimed in `V-01` through `V-04`; never claim tests pass without running them. Commit only scoped changes with `aw commit 69xaf-fov13 -- <paths>`; never push. Lifecycle ownership: under a managed runner lane, the runner owns `aw ipd begin` before execution and `aw ipd finalize` after execution (worker-role processes must not invoke `begin` or `finalize`, per `C-8`); outside a managed runner lane, run `aw ipd begin 69xaf-fov13 --actor <agent/model>` before editing and finalize only through `aw ipd finalize 69xaf-fov13 --actor <agent/model> --message "<summary>" --apply` after every `E-*` is `performed` and every `V-*` is `pass` (never use a raw `git mv` to `executed/`).
