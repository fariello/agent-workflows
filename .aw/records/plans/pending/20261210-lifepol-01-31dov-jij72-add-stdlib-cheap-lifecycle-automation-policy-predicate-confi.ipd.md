---
id: 31dov-jij72
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/31dov-jij72.jsonl; use `aw show 31dov-jij72`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add stdlib-cheap lifecycle automation policy predicate, config reader, and transition inventory

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement the core lifecycle automation policy engine for approved specification `96neb-muh63`: extend `attention_contract.TRANSITION_AUTHORITY` without forking it, add the fail-reporting `.aw/config/project.json` policy reader in `agent_workflows/config.py`, create the pure stdlib-cheap driver-agnostic predicate and automated-transition inventory data table in `agent_workflows/lifecycle_policy.py`, and cover every verdict branch, contract-closed rule, fail direction, and import boundary with unit tests.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Extend TRANSITION_AUTHORITY and add config reader

- [ ] E-01 Extend `agent_workflows/attention_contract.py::TRANSITION_AUTHORITY` to carry canonical `(artifact_type, transition)` pair-keyed authority metadata without adding a parallel table (`96neb-muh63` Section 8.1, Section 8.2, Criterion 10).
  1. Preserve every existing target-only key (`"->reviewed"`, `"->approved"`, `"->implementing"`, `"->implemented"`, `"->deferred"`) and its existing fields (`who`, `by_human`, `human_token`, `evidence`, `review_record`, `requires_gate`) in `attention_contract.TRANSITION_AUTHORITY` so current spec-setter callers keep working unchanged.
  2. Add typed pair-keyed authority entries and a pure lookup helper `attention_contract.transition_authority_for(artifact_type, current_status, target_status)` in `agent_workflows/attention_contract.py` that covers `ipd`, `spec`, `backlog`, and `prompt` transitions, including `contract_closed` and `automated_sibling_status` (`"auto-approved"` for `ipd` approval, reusing `ipd_schema.READY_TO_EXECUTE` without redefining or duplicating it).
  3. Record in the docstring of `TRANSITION_AUTHORITY` that `lifecycle_policy` reads directly from this table rather than defining a parallel authority map (`96neb-muh63` Section 8.2).
  - Depends on: none
  - Expected outcome: `attention_contract.TRANSITION_AUTHORITY` remains the single authority table, exposes pair-keyed lookups across artifact types, preserves all legacy spec keys, and reuses `auto-approved` without redefining it.
  - Execution state: pending

- [ ] E-02 Add the `.aw/config/project.json` reader `read_lifecycle_automation_policy` and validator in `agent_workflows/config.py` (`96neb-muh63` Section 4.2, Section 6.1, Criterion 5, Criterion 9).
  1. Define top-level unregistered key `LIFECYCLE_AUTOMATION_POLICY_KEY = "lifecycle_automation_policy"` in `agent_workflows/config.py` following the unregistered-key precedent of `REVIEW_FINDINGS_GATE_KEY` (`review_findings_gate`) and `RELEASE_GATE_WORK_KINDS_KEY` (`release_gate_work_kinds`) so `project_schema.parse_portable_policy` preserves it in `unknown_fields` with zero changes to `CONFIG_SCHEMA`.
  2. Implement `read_lifecycle_automation_policy(repo_root)` returning a structured `LifecyclePolicyConfigResult` carrying the parsed per-`(type, transition)` rules and a tuple of explicit `LifecyclePolicyConfigError` items, never raising on missing file, unparseable JSON, or missing key (returning the shipped default with zero errors).
  3. Validate every configured key and value fail-closed: reject malformed `(type, transition)` pair keys, out-of-vocabulary actions or condition values, and ANY key naming a Section 4.1 INVARIANT (`C-4` stale begin receipt, `C-5` scope-reason demand, `C-6` `->done` release gate, `C-8` worker role or live plan holder, `C-9` actor validity, `C-10` nested tool identity) by recording a structured `LifecyclePolicyConfigError` rather than silently defaulting to permissive.
  4. Document directly in `read_lifecycle_automation_policy`'s docstring why this reader deliberately diverges from `config.findings_gate_threshold`'s tolerant fallback: `review_findings_gate` defaults fail-closed (`high`), whereas `lifecycle_automation_policy` defaults permissive (`96neb-muh63` Section 5.2, Section 6.1, Criterion 9).
  - Depends on: E-01
  - Expected outcome: Absent config yields the shipped default without raising, malformed entries and invariant keys produce structured configuration errors instead of silent permissive fallback, and `project_schema` round-trips the key untouched.
  - Execution state: pending

### Task group 2: Core predicate and automated-transition inventory

- [ ] E-03 Create `agent_workflows/lifecycle_policy.py` with the pure, stdlib-cheap, driver-agnostic predicate, contract-closed and default-closed sets, per-branch fail-direction table, and automated-transition inventory (`96neb-muh63` Sections 3.9, 3.10, 4.1, 4.2, 5.1-5.5, 6.2-6.5, 7.1-7.4, 8.3, Criteria 1, 3, 4, 5, 6, 7, 8, 12, 13, 14).
  1. Keep imports strictly stdlib plus lightweight non-runner package modules (`attention_contract`, `config`, `ipd_schema`); import NO runner module (`runner_shared`, `runners.*`, `run_*`) so the module stays driver-agnostic (`96neb-muh63` Section 7.4, Criterion 1).
  2. Define canonical pair-key helpers (`format_transition_key`, `parse_transition_key`, `matches_transition_key`) keyed on `(artifact_type, current_status, target_status)` written `<type>:<old>-><new>` with wildcard `<type>:*->target` matching (`96neb-muh63` Section 5.1, Section 6.4, Criterion 3), using canonical singular type names (`ipd`, `spec`, `backlog`, `prompt`, `research`, `release`, `walkthrough`) from `run_selection_policy.SPEC_TYPE_BY_RESOLVER_TYPE` / `status_set.canonical_type` (`96neb-muh63` Section 7.1).
  3. Define the closed `CONTRACT_CLOSED_TRANSITIONS` wildcard tuple (`"ipd:*->approved"`, `"spec:*->approved"`, `"spec:*->implemented"`) (`96neb-muh63` Section 6.4, Criterion 6), `DEFAULT_CLOSED_TRANSITIONS` closing every Section 6.4 pair at minimum (`96neb-muh63` Section 6.5, Criterion 13; subject to `OQ-01`), and `POLICY_CONDITIONS` listing ONLY the Section 4.1 POLICY conditions (`C-1` unresolved blocking open question, `C-2` unresolved non-blocking open question, `C-3` unfixed review finding threshold delegating to `config.findings_gate_threshold` with invariant floor, `C-5` automated `--scope-reason` answering, `C-6` warned `Blocks-Release` transitions `->parked` and priority demotion, `C-7` automated terminal writes) while excluding all Section 4.1 INVARIANTS (`96neb-muh63` Section 4.1, Section 4.2, Criterion 5).
  4. Implement `evaluate_transition(artifact_type, current_status, target_status, condition_state, resolved_policy, override, actor) -> PolicyVerdict` returning exactly one of three verdicts (`PERMIT`, `REFUSE`, `PERMIT_WITH_ATTESTATION`):
     - Return `REFUSE` with `closure_kind="contract-closed"` on every Section 6.4 transition regardless of policy or override, naming why no override may open it (`96neb-muh63` Section 6.3, Section 6.4, Criterion 6).
     - Return `REFUSE` with `closure_kind="policy-closed"` and the actionable loosening flag when closed by configuration, condition policy, or tightening override; return `REFUSE` on malformed config errors (`96neb-muh63` Section 6.1, Section 6.3, Section 7.1, Criterion 9).
     - Return `PERMIT_WITH_ATTESTATION` when permitted for an automated actor, carrying the automated sibling status (`auto-approved` for IPD approval where applicable), the automated actor string, and the loosening override folded into the actor ONLY when the override actually opened a closed rule (never recording an inconsequential loosening flag and never recording a tightening override); refuse any automated request carrying `--by-human`, bare human-looking actor, or human `approved` / `Approval:` (`96neb-muh63` Sections 5.3, 5.4, 6.2, 8.3, Criteria 7, 8).
     - Permit unlisted `(type, transition)` pairs under default configuration subject to invariants and `CONTRACT_CLOSED_TRANSITIONS` (`96neb-muh63` Section 5.1, Section 5.2, Criterion 3).
  5. Enforce the never-raise contract with an explicit `FAIL_DIRECTIONS` table documenting per-branch fail direction (`closed` for contract-closed, config-error, release-blocker, and actor-validity checks; `open` for absent optional non-blocking condition metadata whose absence withholds nothing) and catching helper exceptions per branch to return the documented verdict rather than raising (`96neb-muh63` Section 7.2, Criterion 12).
  6. Define `AUTOMATED_TRANSITION_INVENTORY` (explicit tuple of `AutomatedTransitionSite` records, modeled on `ipd_lifecycle.ROLLUP_SHARED_GATES`) and `INVENTORY_EXCLUDED_OPERATIONS` covering every automated advance from Section 3.1-3.7, Section 3.10 (`A-1` through `A-5`), and the four additional sites measured at HEAD `6249c9c8a` (`runner_shared._promote_reviewed_plan`, `runner_shared.execute_item_core` re-review demotion, `review_split.apply_split_graph_and_retire`, `prompt_run.run_prompt_command`), while explicitly listing `driver_begin`, `perform_coordinator_proposal_file` (`aw ipd scaffold` / `aw backlog new`, excluded per closed `OQ-06`), `release_readiness`, and `upgrade_rehearsal` in `INVENTORY_EXCLUDED_OPERATIONS` (`96neb-muh63` Sections 3.9, 3.10, 5.7, Criteria 4, 14).
  - Depends on: E-01, E-02
  - Expected outcome: `agent_workflows/lifecycle_policy.py` provides the single pure predicate, explicit inventory data table, contract-closed and default-closed sets, and per-branch never-raise semantics with zero runner imports.
  - Execution state: pending

### Task group 3: Unit tests and verification

- [ ] E-04 Write comprehensive behavioral unit tests in `tests/test_lifecycle_policy.py`, `tests/test_lifecycle_policy_config.py`, and `tests/test_transition_authority_extension.py` covering Criteria 1, 3, 5, 6, 7, 8, 9, 10, 12, and 13 (`96neb-muh63` Section 9).
  1. In `tests/test_lifecycle_policy.py`, test: (a) all three verdicts (`PERMIT`, `REFUSE`, `PERMIT_WITH_ATTESTATION`), (b) unlisted `(type, transition)` pair resolves to permitted (Criterion 3), (c) default policy with no `project.json` closes every Section 6.4 pair and names `contract-closed` (Criterion 13), (d) every Section 6.4 wildcard pair refuses every loosening override across every legal source status (Criterion 6), (e) loosening override is recorded in the actor string only when effective while tightening override is never recorded (Criterion 7), (f) automated distinguishability refuses `--by-human` and `Approval:` outside `approved` (Criterion 8), (g) every branch in `FAIL_DIRECTIONS` driven with a raising helper returns its documented verdict without raising (Criterion 12), and (h) a fresh Python subprocess importing `agent_workflows.lifecycle_policy` asserts zero runner modules (`runner_shared`, `runners.*`, `run_engine`, `run_dispatch`) are loaded in `sys.modules` (Criterion 1).
  2. In `tests/test_lifecycle_policy_config.py`, test: missing file/key yields default with zero errors, valid `lifecycle_automation_policy` entries load cleanly, malformed pair keys or out-of-vocabulary values produce explicit configuration errors (never silent permissive fallback, Criterion 9), every Section 4.1 INVARIANT key is rejected as a configuration error (Criterion 5), and `project_schema.parse_portable_policy` round-trips `lifecycle_automation_policy` in `unknown_fields`.
  3. In `tests/test_transition_authority_extension.py`, test: `attention_contract.TRANSITION_AUTHORITY` retains all existing spec entries, `transition_authority_for` resolves pair keys from that same table (no parallel table, Criterion 10), and `ipd_schema.READY_TO_EXECUTE` / `auto-approved` is reused unchanged (Criterion 10).
  - Depends on: E-03
  - Expected outcome: All three test modules pass and directly exercise every behavioral requirement assigned to Order 01 without code-pinning source inspection.
  - Execution state: pending

- [ ] E-05 Run targeted tests, type checks, full test suite, repository checks, and commit path-scoped with `aw commit 31dov-jij72 -- <paths>`.
  1. Run `python3 -m pytest tests/test_lifecycle_policy.py tests/test_lifecycle_policy_config.py tests/test_transition_authority_extension.py`.
  2. Run `python3 -m mypy agent_workflows/lifecycle_policy.py agent_workflows/attention_contract.py agent_workflows/config.py`.
  3. Run bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent`.
  4. Commit only modified files in declared `scope_paths` (plus this plan) using `aw commit 31dov-jij72 -- <paths>`.
  - Depends on: E-04
  - Expected outcome: All targeted tests, mypy, bare full pytest, `aw attention --check`, and `aw sanitize --agent` pass with zero regressions, and a clean path-scoped commit lands.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/attention_contract.py::TRANSITION_AUTHORITY` currently maps target-only spec keys (`"->reviewed"`, `"->approved"`, `"->implementing"`, `"->implemented"`, `"->deferred"`) to authority requirement dicts (`who`, `by_human`, `human_token`, `evidence`, `review_record`, `requires_gate`).
- `agent_workflows/config.py::read_review_findings_gate`, `config.findings_gate_threshold`, and `config.release_gate_work_kinds` read unregistered top-level keys from `.aw/config/project.json`; `agent_workflows/project_schema.py::parse_portable_policy` preserves all unrecognized keys in `unknown_fields` on serialization without modifying `CONFIG_SCHEMA`.
- `agent_workflows/ipd_schema.py::READY_TO_EXECUTE` already defines `frozenset(("approved", "auto-approved"))`, and `APPROVAL_STATUSES` holds `"approved"` alone so human `Approval:` cannot attach to `"auto-approved"`.
- `agent_workflows/run_selection_policy.py::SPEC_TYPE_BY_RESOLVER_TYPE` defines the canonical singular type mapping (`plans -> ipd`, `specs -> spec`, `backlog -> backlog`, `prompts -> prompt`, `research -> research`, `releases -> release`, `walkthroughs -> walkthrough`) and demonstrates the pure stdlib-cheap driver-agnostic module pattern.
- `agent_workflows/ipd_lifecycle.py::ROLLUP_SHARED_GATES` and `ROLLUP_OMITTED_GATES` establish the house pattern for carrying an explicit data enumeration policed by tests.
- Tests must assert observable runtime behavior (outputs, exit codes, return values, subprocess `sys.modules` checks) and must not inspect source code with `inspect`, `ast`, or regex (`GEMINI.md` Rule 6).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/attention_contract.py::TRANSITION_AUTHORITY`, `agent_workflows/specs.py::run_set`, `agent_workflows/backlog.py::run_set`, `agent_workflows/status_set.py::run_set_command` | Both `specs.run_set` and `backlog.run_set` now delegate to `status_set.run_set_command`, eliminating the old setter fork; `TRANSITION_AUTHORITY` remains target-only for specs and needs pair-keyed extension without forking. |
| F-02 | `agent_workflows/config.py::read_review_findings_gate`, `agent_workflows/config.py::findings_gate_threshold` | `findings_gate_threshold` silently defaults invalid values to fail-closed `high`; under `96neb-muh63` Section 6.1, `lifecycle_automation_policy` defaults permissive so malformed entries MUST report a configuration error instead of silently falling back. |
| F-03 | Section 3.9 + 3.10 exhaustiveness search at HEAD `6249c9c8a` (pasted below) | Four additional automated lifecycle-status writes landed after spec `96neb-muh63`'s `ad9213cc6` audit: `runner_shared._promote_reviewed_plan` (`ipd:to-review->reviewed`), `runner_shared.execute_item_core` re-review demotion (`ipd:reviewed\|approved\|auto-approved->to-review`), `review_split.apply_split_graph_and_retire` (`ipd:*->superseded`), and `prompt_run.run_prompt_command` (`prompt:pending->executed` under `--mark-executed`). All four must appear in `AUTOMATED_TRANSITION_INVENTORY` (`96neb-muh63` Criterion 14). |
| F-04 | `agent_workflows/runners/{oc,agy,kiro,codex}.py`, `agent_workflows/runner_shared.py::HostLabels` | Host runners now live under `agent_workflows/runners/` (`oc.py`, `agy.py`, `kiro.py`, `codex.py`), each wrapping `runner_shared.set_plan_approved` with its `HostLabels.full_auto_actor`; `oc_runipd.py` and `agy_runipd.py` were already consolidated. `runners/oc.py::finalize_orchestrator` remains as the callerless 3.6 sibling. |

HEAD `6249c9c8a` exhaustiveness search evidence (`96neb-muh63` Section 3.9, Section 3.10, Criterion 14):

```text
# AST + grep scan over agent_workflows/ at HEAD 6249c9c8a for pinned_module_argv, argv_builder,
# apply_status_change, retire_orchestrator, and run_set_command:
agent_workflows/ipd_lifecycle.py::_finalize_transaction      apply_status_change  ipd:<pre-terminal>->executed
agent_workflows/runner_shared.py::dispatch_orchestrator_item retire_orchestrator  ipd:<pre-terminal>->executed (rollup)
agent_workflows/runner_shared.py::driver_begin               argv_builder         aw ipd begin (excluded: authority receipt, no status write)
agent_workflows/runner_shared.py::set_plan_approved          argv_builder         ipd:reviewed->auto-approved (queue-build & post-review)
agent_workflows/runner_shared.py::driver_finalize            argv_builder         ipd:<pre-terminal>->executed
agent_workflows/runner_shared.py::close_backlog_item         pinned_module_argv   backlog:<open|blocked|graduated>->done (3.4 & A-5)
agent_workflows/runner_shared.py::execute_item_core          pinned_module_argv   spec:approved->implementing (A-1)
agent_workflows/runner_shared.py::execute_item_core          pinned_module_argv   backlog:open->graduated (A-2)
agent_workflows/runner_shared.py::execute_item_core          pinned_module_argv   backlog:graduated->open (A-3 rollback)
agent_workflows/runner_shared.py::handle_review_orchestrator_readiness pinned_module_argv ipd:reviewed->to-review (A-4)
agent_workflows/runner_shared.py::_promote_reviewed_plan     pinned_module_argv   ipd:to-review->reviewed (new post-ad9213cc6)
agent_workflows/runner_shared.py::execute_item_core          pinned_module_argv   ipd:reviewed|approved|auto-approved->to-review (new re-review demote)
agent_workflows/review_split.py::apply_split_graph_and_retire run_set_command     ipd:*->superseded (new split retirement)
agent_workflows/prompt_run.py::run_prompt_command            run_set_command      prompt:pending->executed (--mark-executed)
agent_workflows/runners/oc.py::finalize_orchestrator         pinned_module_argv   ipd:*->executed (callerless 3.6 sibling)
# Deliberately excluded non-transition sites:
agent_workflows/runner_shared.py::perform_coordinator_proposal_file pinned_module_argv aw ipd scaffold / aw backlog new (OQ-06: creation out of scope)
agent_workflows/release_readiness.py::gate_leak_scan/gate_ipd_lint  pinned_module_argv sanitize / ipd lint (read-only)
agent_workflows/upgrade_rehearsal.py::run_install                   pinned_module_argv install (sandbox install)
```

## Proposed changes (ordered, validatable)

1. `E-01`: Extend `agent_workflows/attention_contract.py::TRANSITION_AUTHORITY` with pair-keyed entries and `transition_authority_for`, preserving all existing keys and reusing `ipd_schema.READY_TO_EXECUTE` / `auto-approved`.
2. `E-02`: Add `LIFECYCLE_AUTOMATION_POLICY_KEY`, `LifecyclePolicyConfigError`, `LifecyclePolicyConfigResult`, and `read_lifecycle_automation_policy` to `agent_workflows/config.py`, documenting the deliberate divergence from `findings_gate_threshold`.
3. `E-03`: Create `agent_workflows/lifecycle_policy.py` with the pure predicate `evaluate_transition`, `CONTRACT_CLOSED_TRANSITIONS`, `DEFAULT_CLOSED_TRANSITIONS`, `POLICY_CONDITIONS`, `FAIL_DIRECTIONS`, `AUTOMATED_TRANSITION_INVENTORY`, and `INVENTORY_EXCLUDED_OPERATIONS`.
4. `E-04`: Add unit tests in `tests/test_lifecycle_policy.py`, `tests/test_lifecycle_policy_config.py`, and `tests/test_transition_authority_extension.py`.
5. `E-05`: Run targeted pytest, mypy, bare full pytest, `aw attention --check`, and `aw sanitize --agent`, then commit path-scoped.

```mermaid
flowchart TD
    In["Inputs: (artifact_type, current_status, target_status), condition_state, resolved_policy, override, actor"] --> Cfg{"Malformed config or invariant key?"}
    Cfg -->|Yes| R_Cfg["REFUSE: configuration error (fail closed)"]
    Cfg -->|No| CC{"In CONTRACT_CLOSED_TRANSITIONS? (6.4)"}
    CC -->|Yes| R_CC["REFUSE: contract-closed (no override)"]
    CC -->|No| Dist{"Automated actor claims --by-human or Approval:?"}
    Dist -->|Yes| R_Dist["REFUSE: distinguishability violation (fail closed)"]
    Dist -->|No| PC{"Policy-closed or tightening override? (6.3)"}
    PC -->|Yes: loosening override| Att1["PERMIT_WITH_ATTESTATION (fold effective override into actor)"]
    PC -->|Yes: no loosening override| R_PC["REFUSE: policy-closed (names override flag)"]
    PC -->|No: permitted| Auto{"Automated actor or sibling status?"}
    Auto -->|Yes| Att2["PERMIT_WITH_ATTESTATION (sibling status + automated actor; no unused override)"]
    Auto -->|No| Perm["PERMIT"]
```

## Deferred / out of scope (with reason)

- Wiring CLI override flags and consulting `evaluate_transition` inside `status_set`, `ipd_lifecycle`, and `check_engine`: assigned to sibling child `73gon-zom99` (Order 02).
  - Carrier: 73gon-zom99
- Adding the shared transition performer and migrating `--full-auto` across all hosts: assigned to sibling child `39jox-yih87` (Order 03).
  - Carrier: 39jox-yih87
- Migrating remaining automated lifecycle advances and policing `AUTOMATED_TRANSITION_INVENTORY` across the codebase: assigned to sibling child `54rus-hug83` (Order 04).
  - Carrier: 54rus-hug83
- Updating user documentation (`docs/`, `.aw/records/plans/README.md`, `CHANGELOG.md`) and running whole-Set validation: assigned to sibling child `70suw-bas52` (Order 05).
  - Carrier: 70suw-bas52
- Editing `CONFIG_SCHEMA` or governing automated artifact creation (`aw ipd scaffold`, `aw backlog new`): explicitly out of scope per `96neb-muh63` Section 5.7 (`OQ-06`) and Section 10.
  - Carrier-Declined: out of scope per approved specification `96neb-muh63`.

## Scope check

- Over-scope: none. Every file in `Scope-Paths` directly delivers the core policy module, `TRANSITION_AUTHORITY` extension, config reader, or their unit tests.
- Under-scope: none. Every core data structure, verdict branch, fail-direction rule, config-error rule, and inventory row required before setter and runner wiring is included here; downstream wiring and docs belong to `73gon-zom99`, `39jox-yih87`, `54rus-hug83`, and `70suw-bas52`.

## Required tests / validation

- `python3 -m pytest tests/test_lifecycle_policy.py tests/test_lifecycle_policy_config.py tests/test_transition_authority_extension.py` (`V-01`, `V-02`, `V-03`, `V-04`, `V-05`).
- `python3 -m mypy agent_workflows/lifecycle_policy.py agent_workflows/attention_contract.py agent_workflows/config.py`, bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- Updates docstrings in `agent_workflows/attention_contract.py`, `agent_workflows/config.py` (explicitly documenting the divergence from `review_findings_gate`), and `agent_workflows/lifecycle_policy.py`.
- User-facing documentation (`docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `.aw/records/plans/README.md`, `CHANGELOG.md`) is synchronized by sibling child `70suw-bas52` (Order 05).

## Open questions

### OQ-01: Default fail-closed transition set beyond Section 6.4 contract-closed pairs (`96neb-muh63` Section 6.5)

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Specification `96neb-muh63` Section 6.5 requires the shipped default to close at minimum every Section 6.4 contract-closed wildcard pair (`ipd:*->approved`, `spec:*->approved`, `spec:*->implemented`) and assigns the implementing Set to propose, and the maintainer to settle, whether any currently-permitted automated advance should also close by default. This plan resolves the shipped default to close ONLY the three Section 6.4 contract-closed pairs in `DEFAULT_CLOSED_TRANSITIONS` so zero shipped automated transitions break on day one (matching `96neb-muh63` Section 5.2, Criterion 2, and Criterion 13). Because execution requires explicit human approval (`status: approved`), the maintainer confirms this minimum safe default at approval or directs additional default-closed pairs before approving; any later per-transition tightening is configured in `.aw/config/project.json`.

### OQ-02: Configuration key name and policy override vocabulary

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Specification `96neb-muh63` Section 6.1 places the policy under a top-level unregistered key in `.aw/config/project.json` following `review_findings_gate`, and Section 6.2 specifies directional CLI overrides. The plan author selected `"lifecycle_automation_policy"` in `.aw/config/project.json` (with `"transitions"` mapping `<type>:<old>-><new>` to `"allow"` / `"deny"`, and `"conditions"` mapping only Section 4.1 POLICY condition identifiers to their policy values) and directional CLI overrides `--policy-allow` / `--policy-deny` (wired in child `73gon-zom99`), which makes tightening vs loosening unambiguous and preserves full round-trip compatibility with `project_schema.unknown_fields`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste pytest output from `python3 -m pytest tests/test_transition_authority_extension.py` showing 0 failures and confirming `attention_contract.TRANSITION_AUTHORITY` retains all legacy spec entries, `attention_contract.transition_authority_for` resolves pair keys from that same table, and `ipd_schema.READY_TO_EXECUTE` / `auto-approved` is reused unchanged (`96neb-muh63` Criterion 10). Code path: `agent_workflows/attention_contract.py::TRANSITION_AUTHORITY` and `transition_authority_for` (added by E-01).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste pytest output from `python3 -m pytest tests/test_lifecycle_policy_config.py` showing 0 failures and confirming: (a) absent file/key returns default without raising, (b) malformed pair keys, invalid values, and Section 4.1 INVARIANT keys produce `LifecyclePolicyConfigError` entries rather than silent permissive defaults (`96neb-muh63` Criteria 5 and 9), (c) `project_schema.parse_portable_policy` round-trips `lifecycle_automation_policy` in `unknown_fields`, and (d) `git diff agent_workflows/config.py` shows the reader docstring explaining the deliberate divergence from `review_findings_gate`. Code path: `agent_workflows/config.py::read_lifecycle_automation_policy` (added by E-02).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste pytest output from `python3 -m pytest tests/test_lifecycle_policy.py` showing 0 failures across every verdict path (`PERMIT`, `REFUSE`, `PERMIT_WITH_ATTESTATION`), unlisted-pair permissive default (`96neb-muh63` Criterion 3), default-closed coverage of every Section 6.4 pair with no `project.json` (`96neb-muh63` Criterion 13), contract-closed override refusals across all legal source statuses naming `contract-closed` (`96neb-muh63` Criterion 6), loosening vs tightening override recording (`96neb-muh63` Criterion 7), automated distinguishability (`96neb-muh63` Criterion 8), per-branch raising-helper fail-direction assertions (`96neb-muh63` Criterion 12), and the subprocess import check verifying zero runner modules load when importing `agent_workflows.lifecycle_policy` (`96neb-muh63` Criterion 1), plus output confirming `AUTOMATED_TRANSITION_INVENTORY` contains all Section 3.1-3.7, 3.10 (`A-1`..`A-5`), and HEAD `6249c9c8a` rows (`96neb-muh63` Criteria 4 and 14). Code path: `agent_workflows/lifecycle_policy.py::evaluate_transition` (added by E-03).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste full verbose pytest summary (`python3 -m pytest -v tests/test_lifecycle_policy.py tests/test_lifecycle_policy_config.py tests/test_transition_authority_extension.py`) listing each behavioral test case and showing 0 failures and 0 skipped required cases. Code path: test modules created by E-04 exercising E-01, E-02, and E-03.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste outputs and exit codes from `python3 -m mypy agent_workflows/lifecycle_policy.py agent_workflows/attention_contract.py agent_workflows/config.py` (exit 0), bare `python3 -m pytest` (0 failures), `aw attention --check` (exit 0), `aw sanitize --agent` (clean), and `git show --stat HEAD` confirming only declared `Scope-Paths` (plus this plan) were committed via `aw commit 31dov-jij72 -- <paths>`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or authorized automated clear (`Status: auto-approved`). Before beginning work, run `aw ipd begin 31dov-jij72 --actor <agent/model>` to freeze scope and base HEAD. Scope fence (declared `scope_paths` in `.aw/records/meta/31dov-jij72.jsonl`, inspected with `aw show 31dov-jij72`): `agent_workflows/lifecycle_policy.py`, `agent_workflows/attention_contract.py`, `agent_workflows/config.py`, `tests/test_lifecycle_policy.py`, `tests/test_lifecycle_policy_config.py`, `tests/test_transition_authority_extension.py` (plus this plan); justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste actual command output for every verification claimed in `V-01` through `V-05`; never claim tests pass without running them. Commit only scoped changes with `aw commit 31dov-jij72 -- <paths>`; never push. Finalize only through `aw ipd finalize 31dov-jij72 --actor <agent/model> --message "<summary>" --apply` after every `E-*` is `performed` and every `V-*` is `pass` (never use a raw `git mv` to `executed/`).
