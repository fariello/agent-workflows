---
id: 73gon-zom99
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/73gon-zom99.jsonl; use `aw show 73gon-zom99`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Wire lifecycle automation policy predicate and CLI overrides into setters, finalize, rollup, and check engine

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Wire `lifecycle_policy.evaluate_transition` (shipped by `31dov-jij72`) and directional Command-Line Interface (CLI) overrides (`--policy-allow` and `--policy-deny`) into every core lifecycle status-setting and checking surface (`status_set`, `ipd_lifecycle` finalize and orchestrator rollup, `check_engine`, `cli`, and `command_surface`) so every CLI and in-process transition consults one authority, refuses contract-closed overrides and malformed configs fail-closed, records only effective loosening overrides in the actor string, and exposes zero Section 4.1 invariants on the CLI.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: CLI override flags and command surface

- [ ] E-01 Register `--policy-allow` (loosening) and `--policy-deny` (tightening) CLI override arguments on lifecycle transition verbs in `agent_workflows/cli.py` and update `agent_workflows/command_surface.py` (`96neb-muh63` Section 4.2, Section 5.3, Section 6.2, Criteria 5, 7).
  1. In `agent_workflows/cli.py::_build_parser`, register repeatable `--policy-allow` and `--policy-deny` options (accepting a transition pair key or a Section 4.1 POLICY condition identifier) on `aw set`, `aw ipd set`, `aw specs set`, `aw backlog set`, and `aw ipd finalize`, using plain hyphens and zero em or en dashes in all help text.
  2. Ensure zero Section 4.1 INVARIANT keys (`C-4` stale begin receipt, `C-5` scope-reason demand, `C-6` `->done` release gate, `C-8` worker role or plan holder, `C-9` actor validity, `C-10` nested tool identity) appear as CLI flags or accepted override values (`96neb-muh63` Section 4.2, Criterion 5).
  3. Update `agent_workflows/command_surface.py::COMMAND_INVENTORY` if any declared command metadata requires synchronization with the parser leaves so `tests/test_command_surface_declarations.py` and `tests/test_usage_refusal_agent_record.py` remain green.
  - Depends on: none
  - Expected outcome: Every lifecycle transition verb accepts `--policy-allow` and `--policy-deny`, help text is free of em/en dashes, no invariant is expressible on the CLI, and parser/command-surface conformance passes.
  - Execution state: pending

### Task group 2: Core setter, finalize, rollup, and check-engine wiring

- [ ] E-02 Wire `lifecycle_policy.evaluate_transition` into `agent_workflows/status_set.py` (`validate_transition_allowed` and `apply_status_change`), governing `aw set`, `aw ipd set`, `aw specs set` (via `specs.run_set`), and `aw backlog set` (via `backlog.run_set`) (`96neb-muh63` Sections 3.7, 5.3, 5.4, 6.1-6.4, 7.1, 7.3, 8.3, Criteria 1, 5, 6, 7, 8, 9).
  1. In `status_set.validate_transition_allowed`, read the repository's `lifecycle_automation_policy` via `config.read_lifecycle_automation_policy(eff_root)`, build `condition_state` from existing artifact checks (unresolved blocking open questions `C-1`, unresolved non-blocking open questions `C-2`, `review_findings_gate` `C-3`, `Blocks-Release` warned transitions `C-6`, terminal target `C-7`), parse `--policy-allow` / `--policy-deny` overrides, and call `lifecycle_policy.evaluate_transition`.
  2. On `REFUSE`: return `(False, reason)` before any file mutation, explicitly distinguishing `contract-closed` (un-overridable), `policy-closed` (naming the loosening flag), and malformed configuration errors (never silently defaulting to permissive) (`96neb-muh63` Sections 6.1, 6.3, 6.4, Criteria 6, 9).
  3. In `status_set.apply_status_change`: apply `PERMIT_WITH_ATTESTATION` by folding effective loosening overrides into the recorded actor string and `event_overrides` list (matching `--allow-open-questions`), suppressing override recording when the flag had no effect, never recording `--policy-deny` tightening overrides, and enforcing Section 5.4 / 8.3 distinguishability (refusing automated `--by-human`, automated human `approved`, and `Approval:` outside `approved`) (`96neb-muh63` Sections 5.3, 5.4, 6.2, 8.3, Criteria 7, 8).
  - Depends on: E-01
  - Expected outcome: Every `aw set`, `aw ipd set`, `aw specs set`, and `aw backlog set` invocation consults `lifecycle_policy.evaluate_transition` as its single authority, refuses contract-closed and malformed-config cases fail-closed, records only effective loosening overrides, and preserves human-vs-automated distinguishability.
  - Execution state: pending

- [ ] E-03 Wire `lifecycle_policy.evaluate_transition` into `agent_workflows/ipd_lifecycle.py` for `finalize` (`ipd:<pre-terminal>->executed`) and `retire_orchestrator` (Order-0 rollup `ipd:<pre-terminal>->executed`) (`96neb-muh63` Sections 3.2, 3.3, 3.6, 4.1, 7.3, Criteria 1, 5, 6, 7, 8, 9).
  1. In `ipd_lifecycle.finalize` (and `run_finalize`), evaluate `lifecycle_policy.evaluate_transition` for `ipd:<current>->executed` with `condition_state` carrying `C-7` (automated terminal write) and `C-5` (whether an automated actor is supplying `--scope-reason` values) plus any `--policy-allow` / `--policy-deny` overrides, while keeping `C-4` (stale begin receipt), `C-5` (the demand for `--scope-reason`), `C-8` (worker role and live holder), and `C-9` (actor validity) strictly as untouched invariants.
  2. In `ipd_lifecycle.retire_orchestrator`, evaluate `lifecycle_policy.evaluate_transition` for the Order-0 rollup `ipd:<current>->executed` transition alongside the existing `ROLLUP_SHARED_GATES` without adding the deliberately omitted `pre-transition` `E-*`/`V-*` checkpoint (`ROLLUP_OMITTED_GATES`, spec `95mon-hep29` R-5), and return a typed refusal when policy closes automated terminal writes or configuration is malformed.
  3. Record any effective loosening override in the recorded workflow-history actor string via the same `PERMIT_WITH_ATTESTATION` mechanism, never recording tightening overrides.
  - Depends on: E-02
  - Expected outcome: Both `aw ipd finalize` and `ipd_lifecycle.retire_orchestrator` consult `lifecycle_policy.evaluate_transition`, preserve every Section 4.1 invariant and spec `95mon-hep29` R-5, and honor policy closures and recorded overrides cleanly.
  - Execution state: pending

- [ ] E-04 Wire `lifecycle_policy.evaluate_transition` into `agent_workflows/check_engine.py` for `C-6` warned `Blocks-Release` transitions and malformed-policy diagnostics (`96neb-muh63` Sections 3.5, 4.1 C-6, 6.1, 7.3, Criteria 1, 5, 9).
  1. In `check_engine.evaluate_blocking_close`, keep `backlog:*->done` strictly fail-closed as an invariant (`C-6`), and consult `lifecycle_policy.evaluate_transition` on the warned branches (`backlog:*->parked` and blocker priority demotion) so a repository policy closing those transitions upgrades the verdict from warning to refusal consistently across the backlog setter, `aw check`, and the pre-commit hook.
  2. Add a check rule in `agent_workflows/check_engine.py` (invoked by `aw check`) that calls `config.read_lifecycle_automation_policy(repo_root)` and reports any `LifecyclePolicyConfigError` as an explicit error finding rather than ignoring malformed `.aw/config/project.json` policy entries (`96neb-muh63` Section 6.1, Criterion 9).
  - Depends on: E-02
  - Expected outcome: `evaluate_blocking_close` honors policy tightening on `->parked` and priority demotion without relaxing `->done`, and `aw check` surfaces malformed `lifecycle_automation_policy` config entries as errors.
  - Execution state: pending

### Task group 3: Behavioral tests and verification

- [ ] E-05 Add behavioral tests in `tests/test_lifecycle_policy_setters.py` and `tests/test_lifecycle_policy_cli_overrides.py`, run CLI conformance, mypy, full pytest, `aw attention --check`, `aw sanitize --agent`, and commit path-scoped with `aw commit 73gon-zom99 -- <paths>`.
  1. In `tests/test_lifecycle_policy_setters.py`, test `aw set`, `aw ipd set`, `aw specs set` (both flag and positional spellings), `aw backlog set`, `aw ipd finalize`, `ipd_lifecycle.retire_orchestrator`, and `check_engine.evaluate_blocking_close` under default policy, policy-closed config, malformed config (error reported in setter and `aw check`), and contract-closed override attempts (`ipd:*->approved`, `spec:*->approved`, `spec:*->implemented`).
  2. In `tests/test_lifecycle_policy_cli_overrides.py`, test `--policy-allow` (recorded in history actor ONLY when effective; suppressed when inconsequential), `--policy-deny` (blocks transition, never recorded in actor), rejection of Section 4.1 invariant names on `--policy-allow` / `--policy-deny`, and distinguishability enforcement (automated actor refused on `--by-human` and `Approval:` outside `approved`).
  3. Run `python3 -m pytest tests/test_lifecycle_policy_setters.py tests/test_lifecycle_policy_cli_overrides.py tests/test_command_surface_declarations.py tests/test_usage_refusal_agent_record.py tests/test_exit_contract_conformance.py tests/test_orchestrator_retirement.py`, `python3 -m mypy agent_workflows/status_set.py agent_workflows/ipd_lifecycle.py agent_workflows/check_engine.py agent_workflows/cli.py agent_workflows/command_surface.py`, bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent`.
  4. Commit only modified files in declared `scope_paths` (plus this plan) using `aw commit 73gon-zom99 -- <paths>`.
  - Depends on: E-03, E-04
  - Expected outcome: Every setter, finalize, rollup, check-engine, and CLI-override behavioral test passes alongside CLI conformance, mypy, full pytest, attention check, and sanitize, and a clean path-scoped commit lands.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/specs.py::run_set` and `agent_workflows/backlog.py::run_set` are thin adapters delegating directly into `agent_workflows/status_set.py::run_set_command`, so wiring `status_set.validate_transition_allowed` and `status_set.apply_status_change` covers both flag and positional spellings for specs, backlog, plans, and prompts from one place (`96neb-muh63` Section 3.7, Section 7.3).
- `agent_workflows/status_set.py::apply_status_change` already implements the exact override-recording pattern (`actor = f"{actor}, --allow-open-questions"` plus `event_overrides.append(...)`) and suppresses recording when the flag had no effect (see `--allow-unreviewed` and `--allow-terminal-reopen`).
- `agent_workflows/ipd_lifecycle.py::ROLLUP_SHARED_GATES` and `ROLLUP_OMITTED_GATES` are policed by `tests/test_orchestrator_retirement.py`; any gate added to `retire_orchestrator` must preserve `ROLLUP_OMITTED_GATES` (`pre-transition` E/V checkpoint) per spec `95mon-hep29` R-5.
- `agent_workflows/check_engine.py::evaluate_blocking_close` is the shared predicate consumed by `status_set`, `aw check`, and `hooks/backlog_blocking_close_gate.py`.
- `agent_workflows/cli.py` and `agent_workflows/command_surface.py` are policed by `tests/test_command_surface_declarations.py`, `tests/test_usage_refusal_agent_record.py`, and `tests/test_exit_contract_conformance.py`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/specs.py::run_set`, `agent_workflows/backlog.py::run_set`, `agent_workflows/status_set.py::run_set_command` | All four status-setter CLI verbs (`aw set`, `aw ipd set`, `aw specs set`, `aw backlog set`) funnel through `status_set.run_set_command`, so wiring `validate_transition_allowed` and `apply_status_change` prevents spelling-based bypasses (`96neb-muh63` Section 3.7). |
| F-02 | `agent_workflows/ipd_lifecycle.py::finalize`, `agent_workflows/ipd_lifecycle.py::retire_orchestrator` | Both terminal IPD transitions invoke `status_set.apply_status_change` internally after running lifecycle gates; consulting `lifecycle_policy.evaluate_transition` before transaction start ensures a policy refusal leaves the working tree and finalize journal untouched. |
| F-03 | `agent_workflows/check_engine.py::evaluate_blocking_close` | Currently enforces `->done` fail-closed and emits warnings on `->parked` and blocker priority demotion; consulting `lifecycle_policy.evaluate_transition` on the warned branches fulfills `96neb-muh63` Section 4.1 C-6 without weakening the `->done` invariant. |

## Proposed changes (ordered, validatable)

1. `E-01`: Register `--policy-allow` and `--policy-deny` on lifecycle transition verbs in `agent_workflows/cli.py` and synchronize `agent_workflows/command_surface.py`.
2. `E-02`: Consult `lifecycle_policy.evaluate_transition` in `agent_workflows/status_set.py::validate_transition_allowed` and record effective loosening overrides in `status_set.apply_status_change`.
3. `E-03`: Consult `lifecycle_policy.evaluate_transition` in `agent_workflows/ipd_lifecycle.py::finalize` and `retire_orchestrator`.
4. `E-04`: Consult `lifecycle_policy.evaluate_transition` on warned `Blocks-Release` transitions and surface malformed policy config errors in `agent_workflows/check_engine.py`.
5. `E-05`: Add setter and CLI-override behavioral tests, run conformance, mypy, full pytest, `aw attention --check`, `aw sanitize --agent`, and commit path-scoped.

```mermaid
flowchart LR
    CLI["cli.py: --policy-allow / --policy-deny<br/>(set, ipd set, specs set, backlog set, finalize)"] --> SS["status_set.py<br/>validate_transition_allowed & apply_status_change"]
    CLI --> FIN["ipd_lifecycle.py<br/>finalize & retire_orchestrator"]
    SS --> PRED["lifecycle_policy.py<br/>evaluate_transition (from 31dov-jij72)"]
    FIN --> PRED
    CE["check_engine.py<br/>evaluate_blocking_close & aw check"] --> PRED
```

## Deferred / out of scope (with reason)

- Adding the single shared automated transition performer and migrating `--full-auto` across hosts: assigned to sibling child `39jox-yih87` (Order 03).
  - Carrier: 39jox-yih87
- Migrating remaining runner, split, and prompt automated advances and shipping the inventory-policing test: assigned to sibling child `54rus-hug83` (Order 04).
  - Carrier: 54rus-hug83
- Updating `docs/`, `.aw/records/plans/README.md`, and `CHANGELOG.md`, and running whole-Set validation: assigned to sibling child `70suw-bas52` (Order 05).
  - Carrier: 70suw-bas52

## Scope check

- Over-scope: none. Every declared file is required to expose the CLI overrides and enforce the single predicate across all core setters, finalize, rollup, and check-engine gates.
- Under-scope: none. Runner and other automated callers are wired in Orders 03 (`39jox-yih87`) and 04 (`54rus-hug83`) once this setter layer lands.

## Required tests / validation

- `python3 -m pytest tests/test_lifecycle_policy_setters.py tests/test_lifecycle_policy_cli_overrides.py tests/test_command_surface_declarations.py tests/test_usage_refusal_agent_record.py tests/test_exit_contract_conformance.py tests/test_orchestrator_retirement.py` (`V-01` through `V-05`).
- `python3 -m mypy agent_workflows/status_set.py agent_workflows/ipd_lifecycle.py agent_workflows/check_engine.py agent_workflows/cli.py agent_workflows/command_surface.py`, bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- Updates CLI `--help` text in `agent_workflows/cli.py` with zero em or en dashes.
- User documentation (`docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `.aw/records/plans/README.md`, `CHANGELOG.md`) is updated by sibling child `70suw-bas52` (Order 05).

## Open questions

None open on this plan. Child `31dov-jij72` (Order 01) owns `OQ-01` (default fail-closed transition set beyond Section 6.4) and `OQ-02` (resolved config key and `--policy-allow` / `--policy-deny` flag names); this plan depends on `executed:31dov-jij72` and consumes the shipped predicate and vocabulary directly.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `--help` outputs for `python3 -m agent_workflows set --help`, `ipd set --help`, `specs set --help`, `backlog set --help`, and `ipd finalize --help` showing `--policy-allow` and `--policy-deny` with zero invariant flags and zero em/en dashes (`96neb-muh63` Criterion 5), plus `python3 -m pytest tests/test_command_surface_declarations.py tests/test_usage_refusal_agent_record.py tests/test_exit_contract_conformance.py` passing with 0 failures. Code path: `agent_workflows/cli.py::_build_parser` and `agent_workflows/command_surface.py` (updated by E-01).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste pytest output from `python3 -m pytest -v tests/test_lifecycle_policy_setters.py tests/test_lifecycle_policy_cli_overrides.py` showing 0 failures for `aw set`, `aw ipd set`, `aw specs set` (both spellings), and `aw backlog set`, proving contract-closed override refusals name `contract-closed` (`96neb-muh63` Criterion 6), loosening overrides record in the actor only when effective and tightening overrides never record (`96neb-muh63` Criterion 7), automated distinguishability is enforced (`96neb-muh63` Criterion 8), and malformed config refuses explicitly (`96neb-muh63` Criterion 9). Code path: `agent_workflows/status_set.py::validate_transition_allowed` and `apply_status_change` (updated by E-02).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste pytest output from `python3 -m pytest tests/test_lifecycle_policy_setters.py tests/test_orchestrator_retirement.py` confirming `aw ipd finalize` and `ipd_lifecycle.retire_orchestrator` consult `lifecycle_policy.evaluate_transition`, refuse when policy closes automated terminal writes (`C-7`) or automated `--scope-reason` (`C-5`), preserve every Section 4.1 invariant (`C-4`, `C-5` demand, `C-8`, `C-9`), and preserve `ROLLUP_OMITTED_GATES` (spec `95mon-hep29` R-5). Code path: `agent_workflows/ipd_lifecycle.py::finalize` and `retire_orchestrator` (updated by E-03).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste pytest output from `tests/test_lifecycle_policy_setters.py` confirming `check_engine.evaluate_blocking_close` upgrades `->parked` and priority demotion from warning to refusal when policy closes them while keeping `->done` fail-closed unconditionally (`96neb-muh63` Section 4.1 C-6), and confirming `aw check` reports malformed `lifecycle_automation_policy` entries as error findings (`96neb-muh63` Criterion 9). Code path: `agent_workflows/check_engine.py::evaluate_blocking_close` and the new policy config check rule (updated by E-04).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste outputs and exit codes from `python3 -m mypy agent_workflows/status_set.py agent_workflows/ipd_lifecycle.py agent_workflows/check_engine.py agent_workflows/cli.py agent_workflows/command_surface.py` (exit 0), bare `python3 -m pytest` (0 failures), `aw attention --check` (exit 0), `aw sanitize --agent` (clean), and `git show --stat HEAD` confirming only declared `Scope-Paths` (plus this plan) were committed via `aw commit 73gon-zom99 -- <paths>`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or authorized automated clear (`Status: auto-approved`) and after `31dov-jij72` reaches `executed`. Before beginning work, run `aw ipd begin 73gon-zom99 --actor <agent/model>` to freeze scope and base HEAD. Scope fence (declared `scope_paths` in `.aw/records/meta/73gon-zom99.jsonl`, inspected with `aw show 73gon-zom99`): `agent_workflows/status_set.py`, `agent_workflows/ipd_lifecycle.py`, `agent_workflows/check_engine.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `tests/test_lifecycle_policy_setters.py`, `tests/test_lifecycle_policy_cli_overrides.py` (plus this plan); justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste actual command output for every verification claimed in `V-01` through `V-05`; never claim tests pass without running them. Commit only scoped changes with `aw commit 73gon-zom99 -- <paths>`; never push. Finalize only through `aw ipd finalize 73gon-zom99 --actor <agent/model> --message "<summary>" --apply` after every `E-*` is `performed` and every `V-*` is `pass` (never use a raw `git mv` to `executed/`).
