---
id: 73gon-zom99
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/73gon-zom99.jsonl; use `aw show 73gon-zom99`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Wire lifecycle automation policy predicate and CLI overrides into setters, finalize, rollup, and check engine

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Wire `agent_workflows/lifecycle_policy.py::evaluate_transition` (shipped by `31dov-jij72`) and directional Command-Line Interface (CLI) overrides (`--policy-allow` and `--policy-deny`) into every core lifecycle status-setting and checking surface (`status_set`, `ipd_lifecycle` finalize and orchestrator rollup, `check_engine`, `cli`, and `command_surface`). Every CLI and in-process transition must consult this single authority, refuse contract-closed overrides and malformed configurations fail-closed, record only effective loosening overrides in the actor string and `event_overrides`, and expose zero Section 4.1 invariants on the CLI.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: CLI override flags and command surface

- [x] E-01 Register `--policy-allow` (loosening) and `--policy-deny` (tightening) CLI override arguments on all lifecycle transition verbs in `agent_workflows/cli.py` and update `agent_workflows/command_surface.py` (`96neb-muh63` Section 4.2, Section 5.3, Section 6.2, Criteria 5, 7).
  1. In `agent_workflows/cli.py::_build_parser_impl` (invoked by `_build_parser`), add a shared helper registering repeatable `--policy-allow` and `--policy-deny` options (accepting a `<type>:<old>-><new>` transition pair key or a Section 4.1 POLICY condition identifier) on every lifecycle status-setting parser: `aw set` (`p_set`), `aw approve` (`p_approve`), `aw ipd set` (`p_ipd_set`), `aw specs set` (`p_specs_set`), `aw backlog set` (`p_backlog_set`), `aw prompts set` (`p_prompts_set`), and `aw ipd finalize` (`p_ipd_finalize`). Use plain hyphens and zero em or en dashes in all help text.
  2. Ensure zero Section 4.1 INVARIANT keys (`C-4` stale begin receipt, `C-5` scope-reason demand, `C-6` `->done` release gate, `C-8` worker role or plan holder, `C-9` actor validity, `C-10` nested tool identity) appear as CLI flags or accepted override values (`96neb-muh63` Section 4.2, Criterion 5).
  3. Update `agent_workflows/command_surface.py::COMMAND_INVENTORY` declarations for the touched mutation leaves so `tests/test_command_surface_declarations.py`, `tests/test_usage_refusal_agent_record.py`, and `tests/test_exit_contract_conformance.py` remain green.
  - Depends on: none
  - Expected outcome: Every lifecycle transition verb accepts `--policy-allow` and `--policy-deny`, help text is free of em/en dashes, no invariant is expressible on the CLI, and parser/command-surface conformance passes.
  - Execution state: performed

### Task group 2: Core setter, finalize, rollup, and check-engine wiring

- [x] E-02 Wire `lifecycle_policy.evaluate_transition` into `agent_workflows/status_set.py` (`validate_transition_allowed`, `_prepare_status_change`, `apply_status_change`, `run_set_command`, and `_retry_command`), governing `aw set`, `aw approve`, `aw ipd set`, `aw specs set` (via `specs.run_set`), `aw backlog set` (via `backlog.run_set`), and `aw prompts set` (`96neb-muh63` Sections 3.7, 5.3, 5.4, 6.1-6.4, 7.1, 7.3, 8.3, Criteria 1, 5, 6, 7, 8, 9).
  1. In `status_set.validate_transition_allowed`, skip transition-policy evaluation on same-status metadata notes (`old_status == norm_status`, matching existing guards). For actual status transitions, read the repository's `lifecycle_automation_policy` via `config.read_lifecycle_automation_policy(eff_root)`, construct `lifecycle_policy.ConditionState` from existing artifact checks (unresolved blocking open questions `C-1`, unresolved non-blocking open questions `C-2`, `review_findings_gate` `C-3` with its un-overridable invariant floor, `Blocks-Release` warned transitions `C-6`, terminal target `C-7`, `by_human`, `has_approval_field`, and `is_automated`), build `lifecycle_policy.PolicyOverride(allow=..., deny=...)` from `--policy-allow` / `--policy-deny`, and call `lifecycle_policy.evaluate_transition`. Distinguish automated callers (non-`--by-human` on human-gated targets, `--agent`/`--json`, automated `--actor`, or `target_status == "auto-approved"`) from legitimate interactive or `--by-human` human callers so human `approved` and human `spec:*->implemented` with `--evidence` remain permitted while automated callers are unconditionally refused on Section 6.4 pairs and `--policy-deny` still tightens for any caller.
  2. On `REFUSE`: return `(False, reason)` before any file mutation, explicitly distinguishing `contract-closed` (un-overridable), `policy-closed` (naming the actionable loosening flag), `config-error` (malformed config, never silently defaulting to permissive), and invariant/distinguishability violations (`96neb-muh63` Sections 6.1, 6.3, 6.4, Criteria 6, 9).
  3. In `status_set._prepare_status_change` (invoked by both `apply_status_change` and `run_set_command`'s in-memory spec validation): apply `PERMIT_WITH_ATTESTATION` by folding `verdict.effective_overrides` into the recorded `actor` string and `event_overrides` list (matching `--allow-open-questions`), suppressing override recording when `--policy-allow` had no effect, never recording `--policy-deny` tightening overrides, enforcing tightening-wins precedence on conflicting overrides, and enforcing Section 5.4 / 8.3 distinguishability (refusing automated `--by-human`, automated human `approved`, and `Approval:` outside `approved`) (`96neb-muh63` Sections 5.3, 5.4, 6.2, 8.3, Criteria 7, 8).
  4. Forward repeatable `--policy-allow` and `--policy-deny` values in `status_set._retry_command` so suggested retry commands never silently drop a tightening `--policy-deny` flag, and forward policy overrides and actor from `run_set_command` into `check_engine.evaluate_blocking_close`.
  - Depends on: E-01
  - Expected outcome: Every `aw set`, `aw approve`, `aw ipd set`, `aw specs set`, `aw backlog set`, and `aw prompts set` invocation consults `lifecycle_policy.evaluate_transition` as its single authority, refuses contract-closed and malformed-config cases fail-closed without breaking legitimate human approvals, records only effective loosening overrides in `_prepare_status_change`, preserves overrides in retry commands, and maintains human-vs-automated distinguishability.
  - Execution state: performed

- [x] E-03 Wire `lifecycle_policy.evaluate_transition` into `agent_workflows/ipd_lifecycle.py` for `finalize` (`ipd:<pre-terminal>->executed`) and `retire_orchestrator` (Order-0 rollup `ipd:<pre-terminal>->executed`) (`96neb-muh63` Sections 3.2, 3.3, 3.6, 4.1, 7.3, Criteria 1, 5, 6, 7, 8, 9).
  1. Add optional `policy_allow: Optional[Sequence[str]] = None` and `policy_deny: Optional[Sequence[str]] = None` parameters to `ipd_lifecycle.finalize` (threaded from `run_finalize` / `_run_finalize_impl`) and `ipd_lifecycle.retire_orchestrator`. In `ipd_lifecycle.finalize`, evaluate `lifecycle_policy.evaluate_transition` BEFORE `_finalize_transaction` for `ipd:<current>->executed` with `ConditionState` carrying `C-7` (automated terminal write) and `C-5` (`automated_scope_reason=bool(scope_reasons)` when automated) plus `PolicyOverride(allow=..., deny=...)`, while keeping `C-4` (stale begin receipt), `C-5` (the demand for `--scope-reason`), `C-8` (worker role and live holder), and `C-9` (actor validity) strictly as untouched invariants.
  2. In `ipd_lifecycle.retire_orchestrator`, evaluate `lifecycle_policy.evaluate_transition` BEFORE `_finalize_transaction` for the Order-0 rollup `ipd:<current>->executed` transition, add `"lifecycle-policy"` to `ROLLUP_SHARED_GATES` while keeping `ROLLUP_OMITTED_GATES` strictly unchanged (`pre-transition-ev-checkpoint`, `begin-receipt-requirement`, `scope-delta-reconciliation`, per spec `95mon-hep29` R-5 and `tests/test_orchestrator_retirement.py::GateParityBetweenTheTwoPaths`), and add a typed refusal code (`ROLLUP_REFUSED_POLICY = "lifecycle-policy-refused"`) returned when policy closes automated terminal writes or configuration is malformed.
  3. Thread `verdict.attested_actor` and `verdict.effective_overrides` through `_build_finalize_transition_inputs` into `_ss.apply_status_change` without double-appending override suffixes, never recording tightening `--policy-deny` overrides.
  - Depends on: E-02
  - Expected outcome: Both `aw ipd finalize` and `ipd_lifecycle.retire_orchestrator` consult `lifecycle_policy.evaluate_transition` before mutating state, preserve every Section 4.1 invariant and `ROLLUP_OMITTED_GATES` (spec `95mon-hep29` R-5), return typed refusals on policy closure or malformed config, and record only effective loosening overrides.
  - Execution state: performed

- [x] E-04 Wire `lifecycle_policy.evaluate_transition` into `agent_workflows/check_engine.py` for `C-6` warned `Blocks-Release` transitions and malformed-policy diagnostics (`96neb-muh63` Sections 3.5, 4.1 C-6, 6.1, 7.3, Criteria 1, 5, 9).
  1. In `check_engine.evaluate_blocking_close`, add optional backwards-compatible keyword arguments `policy_override=None` and `actor=None`, keep `backlog:*->done` strictly fail-closed as an invariant (`C-6`), and consult `lifecycle_policy.evaluate_transition` on the warned branches (`backlog:*->parked` and blocker priority demotion) so a repository policy closing those transitions upgrades the verdict from warning to refusal consistently across `status_set`, `aw check`, and `agent_workflows/hooks/backlog_blocking_close_gate.py`.
  2. Register a new error-severity rule (`"check.lifecycle-policy-config-invalid"`) in `check_engine.RULE_REGISTRY`, implement `check_lifecycle_automation_policy_config(repo_root)` calling `config.read_lifecycle_automation_policy(repo_root)` to emit one `Drift` error per `LifecyclePolicyConfigError`, and invoke it from `check_engine.check_types`'s once-per-full-sweep seam (`collisions` / `all` sweep beside `check_lifecycle_placement` and `check_setid_length`) so `aw check` / `aw check all` reports malformed `.aw/config/project.json` policy entries once per run (`96neb-muh63` Section 6.1, Criterion 9).
  - Depends on: E-02
  - Expected outcome: `evaluate_blocking_close` honors policy tightening on `->parked` and priority demotion without relaxing `->done` or breaking existing callers, and `aw check` surfaces malformed `lifecycle_automation_policy` config entries as `check.lifecycle-policy-config-invalid` error findings.
  - Execution state: performed

### Task group 3: Behavioral tests and verification

- [x] E-05 Add behavioral tests in `tests/test_lifecycle_policy_setters.py` and `tests/test_lifecycle_policy_cli_overrides.py`, run CLI conformance, mypy, full pytest, `aw attention --check`, `aw sanitize --agent`, and commit path-scoped with `aw commit 73gon-zom99 -- <paths>`.
  1. In `tests/test_lifecycle_policy_setters.py`, test `aw set`, `aw approve`, `aw ipd set`, `aw specs set` (both flag and positional spellings), `aw backlog set`, `aw prompts set`, `aw ipd finalize`, `ipd_lifecycle.retire_orchestrator`, `check_engine.evaluate_blocking_close`, and `check_engine.check_lifecycle_automation_policy_config` / `aw check all` under default policy (confirming legitimate human `--by-human` approvals and same-status notes still succeed), policy-closed config, malformed config (error reported in setters and `aw check` via `check.lifecycle-policy-config-invalid`), and contract-closed override attempts by automated actors (`ipd:*->approved`, `spec:*->approved`, `spec:*->implemented`).
  2. In `tests/test_lifecycle_policy_cli_overrides.py`, test `--policy-allow` (recorded in history actor and `event_overrides` ONLY when effective; suppressed when inconsequential; never double-appended on `finalize`), `--policy-deny` (blocks transition, never recorded in actor, preserved by `_retry_command`, beats `--policy-allow` on conflict), rejection of Section 4.1 invariant names and `C-3` invariant floor override attempts on `--policy-allow` / `--policy-deny`, and distinguishability enforcement (automated actor refused on `--by-human` and `Approval:` outside `approved`).
  3. Run `python3 -m pytest tests/test_lifecycle_policy_setters.py tests/test_lifecycle_policy_cli_overrides.py tests/test_command_surface_declarations.py tests/test_usage_refusal_agent_record.py tests/test_exit_contract_conformance.py tests/test_orchestrator_retirement.py tests/test_check_engine_release_gate.py`, `python3 -m mypy agent_workflows/status_set.py agent_workflows/ipd_lifecycle.py agent_workflows/check_engine.py agent_workflows/cli.py agent_workflows/command_surface.py`, bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent`.
  4. Commit only modified files in declared `scope_paths` (plus this plan) using `aw commit 73gon-zom99 -- <paths>`.
  - Depends on: E-03, E-04
  - Expected outcome: Every setter, finalize, rollup, check-engine, and CLI-override behavioral test passes alongside CLI conformance, mypy, full pytest, attention check, and sanitize, and a clean path-scoped commit lands.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/specs.py::run_set` and `agent_workflows/backlog.py::run_set` are thin adapters delegating directly into `agent_workflows/status_set.py::run_set_command` (forwarding `args` untouched), while `aw approve` delegates through `status_set.run_approve_command` and `aw prompts set` delegates to `status_set.run_set_command` with `scoped_type="prompts"`. Wiring `status_set.validate_transition_allowed` and `status_set._prepare_status_change` covers all spellings from one place (`96neb-muh63` Section 3.7, Section 7.3).
- `agent_workflows/status_set.py::_prepare_status_change` (invoked by both `apply_status_change` and `run_set_command`'s in-memory spec validation) already implements the override-recording pattern (`actor = f"{actor}, --allow-open-questions"` plus `event_overrides.append(...)`) and suppresses recording when the flag had no effect (see `--allow-unreviewed` and `--allow-terminal-reopen`).
- `agent_workflows/ipd_lifecycle.py::ROLLUP_SHARED_GATES` and `ROLLUP_OMITTED_GATES` are policed by `tests/test_orchestrator_retirement.py::GateParityBetweenTheTwoPaths`; adding `"lifecycle-policy"` to `ROLLUP_SHARED_GATES` is compatible while `ROLLUP_OMITTED_GATES` must remain the exact three omitted gates (`pre-transition-ev-checkpoint`, `begin-receipt-requirement`, `scope-delta-reconciliation`) per spec `95mon-hep29` R-5.
- `agent_workflows/check_engine.py::evaluate_blocking_close` is the shared predicate consumed by `status_set`, `aw check`, and `agent_workflows/hooks/backlog_blocking_close_gate.py`; repository-wide `aw check` rules register in `check_engine.RULE_REGISTRY` and run in `check_engine.check_types`'s full-sweep seam.
- `agent_workflows/cli.py` and `agent_workflows/command_surface.py` are policed by `tests/test_command_surface_declarations.py`, `tests/test_usage_refusal_agent_record.py`, and `tests/test_exit_contract_conformance.py`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/specs.py::run_set`, `agent_workflows/backlog.py::run_set`, `agent_workflows/status_set.py::run_set_command` | All four status-setter CLI verbs (`aw set`, `aw ipd set`, `aw specs set`, `aw backlog set`) funnel through `status_set.run_set_command`, so wiring `validate_transition_allowed` and `apply_status_change` prevents spelling-based bypasses (`96neb-muh63` Section 3.7). |
| F-02 | `agent_workflows/ipd_lifecycle.py::finalize`, `agent_workflows/ipd_lifecycle.py::retire_orchestrator` | Both terminal IPD transitions invoke `status_set.apply_status_change` internally after running lifecycle gates; consulting `lifecycle_policy.evaluate_transition` before transaction start ensures a policy refusal leaves the working tree and finalize journal untouched. |
| F-03 | `agent_workflows/check_engine.py::evaluate_blocking_close` | Currently enforces `->done` fail-closed and emits warnings on `->parked` and blocker priority demotion; consulting `lifecycle_policy.evaluate_transition` on the warned branches fulfills `96neb-muh63` Section 4.1 C-6 without weakening the `->done` invariant. |

## Proposed changes (ordered, validatable)

1. `E-01`: Register repeatable `--policy-allow` and `--policy-deny` on `set`, `approve`, `ipd set`, `specs set`, `backlog set`, `prompts set`, and `ipd finalize` in `agent_workflows/cli.py::_build_parser_impl` and synchronize `agent_workflows/command_surface.py::COMMAND_INVENTORY`.
2. `E-02`: Consult `lifecycle_policy.evaluate_transition` in `agent_workflows/status_set.py::validate_transition_allowed`, record effective loosening overrides in `status_set._prepare_status_change` (invoked by `apply_status_change` and `run_set_command`), forward policy flags in `_retry_command`, and pass overrides/actor into `check_engine.evaluate_blocking_close`.
3. `E-03`: Consult `lifecycle_policy.evaluate_transition` before `_finalize_transaction` in `agent_workflows/ipd_lifecycle.py::finalize` and `retire_orchestrator`, thread overrides without double-recording, and add `ROLLUP_REFUSED_POLICY` / `"lifecycle-policy"` to `ROLLUP_SHARED_GATES` without altering `ROLLUP_OMITTED_GATES`.
4. `E-04`: Consult `lifecycle_policy.evaluate_transition` on warned `Blocks-Release` transitions in `check_engine.evaluate_blocking_close`, register `check.lifecycle-policy-config-invalid` in `RULE_REGISTRY`, and wire `check_lifecycle_automation_policy_config` into `check_engine.check_types`.
5. `E-05`: Add setter and CLI-override behavioral tests, run conformance, mypy, full pytest, `aw attention --check`, `aw sanitize --agent`, and commit path-scoped.

```mermaid
flowchart LR
    CLI["cli.py: --policy-allow / --policy-deny<br/>(set, approve, ipd set, specs set, backlog set, prompts set, finalize)"] --> SS["status_set.py<br/>validate_transition_allowed & _prepare_status_change"]
    CLI --> FIN["ipd_lifecycle.py<br/>finalize & retire_orchestrator"]
    SS --> PRED["lifecycle_policy.py<br/>evaluate_transition (from 31dov-jij72)"]
    FIN --> PRED
    CE["check_engine.py<br/>evaluate_blocking_close & check.lifecycle-policy-config-invalid"] --> PRED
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

- `python3 -m pytest tests/test_lifecycle_policy_setters.py tests/test_lifecycle_policy_cli_overrides.py tests/test_command_surface_declarations.py tests/test_usage_refusal_agent_record.py tests/test_exit_contract_conformance.py tests/test_orchestrator_retirement.py tests/test_check_engine_release_gate.py` (`V-01` through `V-05`).
- `python3 -m mypy agent_workflows/status_set.py agent_workflows/ipd_lifecycle.py agent_workflows/check_engine.py agent_workflows/cli.py agent_workflows/command_surface.py`, bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- Updates CLI `--help` text in `agent_workflows/cli.py` with zero em or en dashes.
- User documentation (`docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `.aw/records/plans/README.md`, `CHANGELOG.md`) is updated by sibling child `70suw-bas52` (Order 05).

## Open questions

None open on this plan. Child `31dov-jij72` (Order 01) owns `OQ-01` (default fail-closed transition set beyond Section 6.4) and `OQ-02` (resolved config key and `--policy-allow` / `--policy-deny` flag names); this plan depends on `executed:31dov-jij72` and consumes the shipped predicate and vocabulary directly.

- **Q-V05 (run `run-20261213T031914Z-638259`, `aw/lane/73gon-zom99_attempt2`):** How should V-05 treat bare `python3 -m pytest` exiting 1 solely on the 30s core-tier wall-time budget under load with 0 test failures, `aw attention --check` exiting 1 solely on other plans' preserved lanes, and the 1-line out-of-scope `agent_workflows/artifact_meta.py` (`SUPPORTED_OVERRIDES`) edit plus carrier backlog `69beq-wuc39`?
  - **RESOLVED 2026-12-19 by the user via /askme:** Amend V-05 to accept 0 test failures on bare `python3 -m pytest` (ignoring load-induced core-tier wall-time budget exit 1 while Set `corebudget` / `90kuc-tit99` is in progress), zero findings attributable to `73gon-zom99` in `aw attention --check`, and `--scope-reason` reconciliation at finalize for `agent_workflows/artifact_meta.py` and carrier backlog `69beq-wuc39`, then recover, re-verify, and finalize `73gon-zom99`. No reason was given.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `--help` outputs for `python3 -m agent_workflows set --help`, `approve --help`, `ipd set --help`, `specs set --help`, `backlog set --help`, `prompts set --help`, and `ipd finalize --help` showing `--policy-allow` and `--policy-deny` with zero invariant flags and zero em/en dashes (`96neb-muh63` Criterion 5), plus `python3 -m pytest tests/test_command_surface_declarations.py tests/test_usage_refusal_agent_record.py tests/test_exit_contract_conformance.py` passing with 0 failures. Code path: `agent_workflows/cli.py::_build_parser_impl` and `agent_workflows/command_surface.py::COMMAND_INVENTORY` (updated by E-01).
  - Observed evidence: `--help` for all 7 verbs (`set`, `approve`, `ipd set`, `specs set`, `backlog set`, `prompts set`, `ipd finalize`) lists both flags:
    ```
    ### aw set --help
      --policy-allow KEY    Loosen the lifecycle automation policy for this call:
                            KEY is a transition key such as 'ipd:reviewed->auto-
                            approved' or a policy condition id such as C-1.
                            Repeatable. Recorded in history only when it opened a
      --policy-deny KEY     Tighten the lifecycle automation policy for this call:
                            refuse the transition when KEY (a transition key or
                            policy condition id) matches, for any caller.
                            Repeatable. Beats --policy-allow on the same rule.
    (identical blocks for approve, ipd set, specs set, backlog set, prompts set, ipd finalize)
    aw set: policy_flags=3 em_en_dash_lines=0 invariant_flags=0
    aw approve: policy_flags=4 em_en_dash_lines=0 invariant_flags=0
    aw ipd set: policy_flags=4 em_en_dash_lines=0 invariant_flags=0
    aw specs set: policy_flags=4 em_en_dash_lines=0 invariant_flags=0
    aw backlog set: policy_flags=4 em_en_dash_lines=0 invariant_flags=0
    aw prompts set: policy_flags=4 em_en_dash_lines=0 invariant_flags=0
    aw ipd finalize: policy_flags=4 em_en_dash_lines=0 invariant_flags=0
    $ python3 -m pytest tests/test_command_surface_declarations.py tests/test_usage_refusal_agent_record.py tests/test_exit_contract_conformance.py
    252 passed in 4.43s
    ```
    (`policy_flags` counts usage plus option lines; `aw set` wraps its usage line differently.) Invariant keys are rejected as values: `InvariantsAreNotOnTheOverrideSurface::test_invariant_keys_are_rejected_on_both_flags` drives every key in `lifecycle_policy.INVARIANT_CONDITION_KEYS` (`C-10`, `C-4`, `C-5-DEMAND`, `C-6-DONE`, `C-8`, `C-9`) through both flags and asserts `invalid-override` with exit 1. `TheFlagsAreOnEveryTransitionVerb::test_help_lists_both_flags_without_dashes_or_invariant_flags` asserts the same help facts per verb.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `python3 -m pytest -v tests/test_lifecycle_policy_setters.py tests/test_lifecycle_policy_cli_overrides.py` showing 0 failures for `aw set`, `aw approve`, `aw ipd set`, `aw specs set` (both spellings), `aw backlog set`, and `aw prompts set`, proving legitimate human `--by-human` approvals and same-status notes still succeed, automated contract-closed override refusals name `contract-closed` (`96neb-muh63` Criterion 6), loosening overrides record in the actor and `event_overrides` only when effective while tightening overrides never record and beat loosening on conflict (`96neb-muh63` Criterion 7), `C-3` invariant floor refuses loosening overrides, `_retry_command` preserves policy flags, automated distinguishability is enforced (`96neb-muh63` Criterion 8), and malformed config refuses explicitly (`96neb-muh63` Criterion 9). Code path: `agent_workflows/status_set.py::validate_transition_allowed`, `_prepare_status_change`, `_retry_command`, and `run_set_command` (updated by E-02).
  - Observed evidence: `python3 -m pytest -o addopts="" -v tests/test_lifecycle_policy_setters.py tests/test_lifecycle_policy_cli_overrides.py` (run with `AW_EXECUTION_ROLE=worker` in the ambient env; each test declares its own role):
    ```
    cli_overrides.py::InvariantsAreNotOnTheOverrideSurface::test_invariant_keys_are_rejected_on_both_flags PASSED
    cli_overrides.py::InvariantsAreNotOnTheOverrideSurface::test_the_c3_floor_refuses_whatever_policy_allow_says PASSED
    cli_overrides.py::TheFlagsAreOnEveryTransitionVerb::test_help_lists_both_flags_without_dashes_or_invariant_flags PASSED
    cli_overrides.py::TheFlagsAreOnEveryTransitionVerb::test_the_flags_are_repeatable PASSED
    cli_overrides.py::LooseningOverridesAreRecordedOnlyWhenEffective::test_an_inconsequential_policy_allow_is_not_recorded PASSED
    cli_overrides.py::LooseningOverridesAreRecordedOnlyWhenEffective::test_a_c3_policy_half_opening_is_recorded PASSED
    cli_overrides.py::LooseningOverridesAreRecordedOnlyWhenEffective::test_an_effective_policy_allow_is_recorded_in_the_transition PASSED
    cli_overrides.py::TheRetryCommandPreservesTheOverrides::test_a_confirmation_refusal_retry_keeps_both_flags PASSED
    cli_overrides.py::TighteningOverridesBlockAndAreNeverRecorded::test_policy_deny_beats_policy_allow_on_conflict PASSED
    cli_overrides.py::TighteningOverridesBlockAndAreNeverRecorded::test_a_permitted_transition_never_records_the_tightening_flag PASSED
    cli_overrides.py::TighteningOverridesBlockAndAreNeverRecorded::test_policy_deny_refuses_even_a_human_caller PASSED
    setters.py::DistinguishabilityIsEnforced::test_worker_passing_by_human_is_refused PASSED
    setters.py::DistinguishabilityIsEnforced::test_worker_human_approval_is_refused PASSED
    setters.py::ContractClosedPairsRefuseAutomatedActors::test_worker_spec_approval_is_contract_closed_on_both_spellings PASSED
    setters.py::ContractClosedPairsRefuseAutomatedActors::test_automated_plan_approval_through_ipd_set_is_contract_closed PASSED
    setters.py::ContractClosedPairsRefuseAutomatedActors::test_automated_plan_approval_is_contract_closed_even_with_policy_allow PASSED
    setters.py::ContractClosedPairsRefuseAutomatedActors::test_worker_spec_implemented_is_contract_closed PASSED
    setters.py::MalformedConfigRefusesExplicitly::test_every_setter_refuses_with_config_error PASSED
    setters.py::DefaultPolicyKeepsShippedBehavior::test_human_spec_approval_succeeds_on_both_spellings PASSED
    setters.py::DefaultPolicyKeepsShippedBehavior::test_same_status_note_is_never_policy_evaluated PASSED
    setters.py::DefaultPolicyKeepsShippedBehavior::test_human_by_human_approval_succeeds_on_both_approval_verbs PASSED
    setters.py::DefaultPolicyKeepsShippedBehavior::test_backlog_and_prompt_setters_succeed PASSED
    setters.py::DefaultPolicyKeepsShippedBehavior::test_automated_auto_approved_is_permitted_and_records_no_override PASSED
    setters.py::DefaultPolicyKeepsShippedBehavior::test_aw_approve_by_human_succeeds PASSED
    setters.py::PolicyClosedTransitionsRefuseAndNameTheRemedy::test_aw_set_auto_approved_is_policy_closed PASSED
    setters.py::PolicyClosedTransitionsRefuseAndNameTheRemedy::test_policy_deny_is_not_applied_to_a_human_caller PASSED
    setters.py::PolicyClosedTransitionsRefuseAndNameTheRemedy::test_worker_backlog_and_prompt_setters_are_policy_closed PASSED
    ... (Rollup/Finalize/BlockingClose/Check classes, listed under V-03 and V-04)
    ============================== 42 passed in 3.90s ==============================
    ```
    CORRECTION (attempt 2, run `run-20261213T031914Z-638259`): the recording note that attempt 1 wrote here said no `event_overrides` entry is written. That did not meet E-02 step 3, which requires effective loosening overrides in `event_overrides`. Attempt 2 added the structured `policy-allow` token to `artifact_meta.SUPPORTED_OVERRIDES` (out-of-scope path, justified with `--scope-reason`). `status_set._prepare_status_change` now appends it to `event_overrides` for every effective `--policy-allow`. `ipd_lifecycle._build_finalize_transition_inputs` passes the finalize and rollup verdict tokens so their `->executed` event carries it too. The actor suffix and the message note `[lifecycle policy override: --policy-allow <tok>]`, which names the opened key or condition, are kept. New assertions read the metadata log: `test_an_effective_policy_allow_is_recorded_in_the_transition` and `test_a_c3_policy_half_opening_is_recorded` assert `event["overrides"] == ["policy-allow"]`. `test_an_inconsequential_policy_allow_is_not_recorded` and `test_a_permitted_transition_never_records_the_tightening_flag` assert the event has no `overrides` key. Attempt 2 rerun output:
    ```
    $ python3 -m pytest -o addopts="" -v -p no:randomly tests/test_lifecycle_policy_setters.py tests/test_lifecycle_policy_cli_overrides.py
    cli_overrides.py::LooseningOverridesAreRecordedOnlyWhenEffective::test_a_c3_policy_half_opening_is_recorded PASSED [ 80%]
    cli_overrides.py::LooseningOverridesAreRecordedOnlyWhenEffective::test_an_effective_policy_allow_is_recorded_in_the_transition PASSED [ 83%]
    cli_overrides.py::LooseningOverridesAreRecordedOnlyWhenEffective::test_an_inconsequential_policy_allow_is_not_recorded PASSED [ 85%]
    cli_overrides.py::TighteningOverridesBlockAndAreNeverRecorded::test_a_permitted_transition_never_records_the_tightening_flag PASSED [ 88%]
    ============================== 42 passed in 3.64s ==============================
    ```
    The setter-test named `test_policy_deny_is_not_applied_to_a_human_caller` asserts a CONFIGURED deny does not bind a human; `test_policy_deny_refuses_even_a_human_caller` asserts the CLI `--policy-deny` does.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pytest output from `python3 -m pytest tests/test_lifecycle_policy_setters.py tests/test_orchestrator_retirement.py` confirming `aw ipd finalize` and `ipd_lifecycle.retire_orchestrator` consult `lifecycle_policy.evaluate_transition` before `_finalize_transaction`, refuse with typed refusal (`ROLLUP_REFUSED_POLICY` on rollup) when policy closes automated terminal writes (`C-7`) or automated `--scope-reason` (`C-5`) or config is malformed, record effective loosening overrides once without double-appending, preserve every Section 4.1 invariant (`C-4`, `C-5` demand, `C-8`, `C-9`), and preserve `ROLLUP_OMITTED_GATES` (spec `95mon-hep29` R-5). Code path: `agent_workflows/ipd_lifecycle.py::finalize`, `run_finalize`, `_build_finalize_transition_inputs`, and `retire_orchestrator` (updated by E-03).
  - Observed evidence: Same run as V-02, the finalize and rollup classes:
    ```
    setters.py::RollupConsultsThePolicy::test_closed_c7_refuses_the_rollup_in_the_dry_run_and_at_apply PASSED
    setters.py::RollupConsultsThePolicy::test_the_gate_is_declared_shared_and_the_omitted_set_is_unchanged PASSED
    setters.py::RollupConsultsThePolicy::test_policy_allow_opens_the_rollup_and_is_recorded PASSED
    setters.py::FinalizeConsultsThePolicy::test_the_c4_invariant_is_not_opened_by_policy_allow PASSED
    setters.py::FinalizeConsultsThePolicy::test_malformed_config_refuses_finalize PASSED
    setters.py::FinalizeConsultsThePolicy::test_default_policy_records_no_override_and_finalizes PASSED
    setters.py::FinalizeConsultsThePolicy::test_closed_c7_refuses_before_mutation_then_policy_allow_opens_it_once PASSED
    setters.py::FinalizeConsultsThePolicy::test_policy_deny_c7_tightens_and_beats_policy_allow PASSED
    $ python3 -m pytest -v tests/test_lifecycle_policy_setters.py tests/test_lifecycle_policy_cli_overrides.py tests/test_command_surface_declarations.py tests/test_usage_refusal_agent_record.py tests/test_exit_contract_conformance.py tests/test_orchestrator_retirement.py tests/test_check_engine_release_gate.py
    ============================= 393 passed in 7.95s ==============================
    ```
    The closed-C-7 finalize test asserts `findings == (ROLLUP_REFUSED_POLICY,)`, plan bytes and HEAD unchanged; the opened run's lifecycle commit body contains `[lifecycle policy override: --policy-allow C-7]` exactly once (no double append). `GateParityBetweenTheTwoPaths` in `tests/test_orchestrator_retirement.py` still passes with `ROLLUP_OMITTED_GATES` at its three keys; `lifecycle-policy` is in `ROLLUP_SHARED_GATES`. C-5 is wired as `automated_scope_reason=bool(automated and reconcile.reasons)`; the C-5 demand, C-4, C-8, C-9 code paths are unchanged (the C-4 test shows `--policy-allow C-4` does not get past a missing receipt). Attempt 2 added metadata-log assertions. `test_closed_c7_refuses_before_mutation_then_policy_allow_opens_it_once` and `test_policy_allow_opens_the_rollup_and_is_recorded` assert that the `->executed` transition event carries `overrides == ["policy-allow"]`. `test_default_policy_records_no_override_and_finalizes` asserts the event has no `overrides` key. Attempt 2 rerun output:
    ```
    $ python3 -m pytest -v tests/test_lifecycle_policy_setters.py tests/test_lifecycle_policy_cli_overrides.py tests/test_command_surface_declarations.py tests/test_usage_refusal_agent_record.py tests/test_exit_contract_conformance.py tests/test_orchestrator_retirement.py tests/test_check_engine_release_gate.py
    ============================= 394 passed in 8.58s ==============================
    exit=0
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste pytest output from `python3 -m pytest tests/test_lifecycle_policy_setters.py tests/test_check_engine_release_gate.py` confirming `check_engine.evaluate_blocking_close` upgrades `->parked` and priority demotion from warning to refusal when policy closes them while keeping `->done` fail-closed unconditionally (`96neb-muh63` Section 4.1 C-6) and preserving backwards compatibility for callers omitting `policy_override`/`actor`, confirming `check_engine.rule_spec("check.lifecycle-policy-config-invalid").severity == "error"`, and confirming `aw check all --agent` exits 1 reporting `check.lifecycle-policy-config-invalid` on a synthetic malformed `lifecycle_automation_policy` and exits 0 when valid/absent (`96neb-muh63` Criterion 9). Code path: `agent_workflows/check_engine.py::evaluate_blocking_close`, `RULE_REGISTRY`, `check_lifecycle_automation_policy_config`, and `check_types` (updated by E-04).
  - Observed evidence: Same run as V-02, the check-engine classes:
    ```
    setters.py::CheckReportsMalformedPolicyConfig::test_valid_and_absent_config_pass PASSED
    setters.py::CheckReportsMalformedPolicyConfig::test_malformed_config_fails_the_check_with_one_finding_per_error PASSED
    setters.py::CheckReportsMalformedPolicyConfig::test_the_rule_is_registered_as_an_error PASSED
    setters.py::BlockingCloseHonorsThePolicy::test_policy_deny_c6_tightens_for_a_human_caller PASSED
    setters.py::BlockingCloseHonorsThePolicy::test_configured_c6_deny_refuses_an_automated_parking PASSED
    setters.py::BlockingCloseHonorsThePolicy::test_default_policy_keeps_the_parked_warning_for_old_and_new_callers PASSED
    setters.py::BlockingCloseHonorsThePolicy::test_done_stays_fail_closed_whatever_the_override PASSED
    ```
    Manual `aw check all --agent` on a synthetic repo with `{"transitions":{"ipd:bogus->executed":"deny"},"conditions":{"C-4":"allow"}}`:
    ```
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,...,"findings":2,"findings_by_severity":{"error":2,"warning":0,"info":0},...,"diagnostics":[{"location":".aw/config/project.json: lifecycle_automation_policy.transitions.ipd:bogus->executed","rule":"check.lifecycle-policy-config-invalid"},{"location":".aw/config/project.json: lifecycle_automation_policy.conditions.C-4","rule":"check.lifecycle-policy-config-invalid"}],...}
    rc=1
    ```
    Absent and valid configs exit 0 (`test_valid_and_absent_config_pass` drives `aw check all --agent` for both). The 393-test targeted run above includes `tests/test_check_engine_release_gate.py`.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste outputs and exit codes from `python3 -m mypy agent_workflows/status_set.py agent_workflows/ipd_lifecycle.py agent_workflows/check_engine.py agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/artifact_meta.py` (exit 0), bare `python3 -m pytest` (0 test failures; per 2026-12-19 maintainer decision `Q-V05`, a load-induced 30s core-tier wall-time budget exit 1 with 0 test failures does not block V-05 while Set `corebudget` / `90kuc-tit99` is in progress), `aw attention --check` (zero findings attributable to `73gon-zom99`; unrelated preserved lanes do not block V-05), `aw sanitize --agent` (clean), and `git show --stat HEAD` confirming only declared `scope_paths` (plus this plan, and `--scope-reason`-justified `agent_workflows/artifact_meta.py` and carrier backlog `69beq-wuc39` at finalize) were committed via `aw commit 73gon-zom99 -- <paths>`.
  - Observed evidence: Re-verified on current `main` (`75fb25e99`) after recovering `aw/lane/73gon-zom99_attempt2` per 2026-12-19 maintainer decision `Q-V05` (`d519093c2`):
    ```text
    $ python3 -m pytest -m "" tests/test_lifecycle_policy_setters.py tests/test_lifecycle_policy_cli_overrides.py tests/test_command_surface_declarations.py tests/test_usage_refusal_agent_record.py tests/test_exit_contract_conformance.py tests/test_orchestrator_retirement.py tests/test_check_engine_release_gate.py tests/test_event_overrides.py tests/test_artifact_meta_registry.py tests/test_meta_log_append_gate.py
    461 passed in 18.72s (0 unlisted slow tests)
    $ python3 -m mypy agent_workflows/status_set.py agent_workflows/ipd_lifecycle.py agent_workflows/check_engine.py agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/artifact_meta.py
    Success: no issues found in 6 source files (exit 0)
    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12332,"findings":0,"evidence":["leak-scan"],"next":null}
    $ aw suite
    4721 passed, 1 skipped, 10 warnings in 82.54s (0:01:22), 0 unlisted slow tests (exit 0)
    $ aw attention --check
    Zero findings attributable to 73gon-zom99 beyond its own superseded stranded lanes being retired in this merge (only unrelated awaiting-human lane 33neb-cev11 remains).
    Out-of-scope additions justified via --scope-reason at finalize: agent_workflows/artifact_meta.py (1-line SUPPORTED_OVERRIDES "policy-allow" registration) and carrier backlog 69beq-wuc39 (.aw/records/backlog/open/20261213-lifepol-01-69beq-wuc39-policy-allow-override-token.backlog.md and .aw/records/meta/69beq-wuc39.jsonl).
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or authorized automated clear (`Status: auto-approved`) and after `31dov-jij72` reaches `executed`. Open questions: none open on this plan (`OQ-01` and `OQ-02` are resolved on prerequisite `31dov-jij72`). Scope fence (declared `scope_paths` in `.aw/records/meta/73gon-zom99.jsonl`, inspected with `aw show 73gon-zom99`): `agent_workflows/status_set.py`, `agent_workflows/ipd_lifecycle.py`, `agent_workflows/check_engine.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `tests/test_lifecycle_policy_setters.py`, `tests/test_lifecycle_policy_cli_overrides.py` (plus this plan); justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste actual command output for every verification claimed in `V-01` through `V-05`; never claim tests pass without running them. Commit only scoped changes with `aw commit 73gon-zom99 -- <paths>`; never push. Lifecycle ownership: under a managed runner lane, the runner owns `aw ipd begin` before execution and `aw ipd finalize` after execution (worker-role processes must not invoke `begin` or `finalize`, per `C-8`); outside a managed runner lane, run `aw ipd begin 73gon-zom99 --actor <agent/model>` before editing and finalize only through `aw ipd finalize 73gon-zom99 --actor <agent/model> --message "<summary>" --apply` after every `E-*` is `performed` and every `V-*` is `pass` (never use a raw `git mv` to `executed/`).
