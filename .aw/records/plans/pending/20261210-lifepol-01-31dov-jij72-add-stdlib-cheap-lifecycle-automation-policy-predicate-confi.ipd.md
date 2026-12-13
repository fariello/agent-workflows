---
id: 31dov-jij72
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/31dov-jij72.jsonl; use `aw show 31dov-jij72`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add stdlib-cheap lifecycle automation policy predicate, config reader, and transition inventory

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement the core lifecycle automation policy engine for approved specification `96neb-muh63`. Extend `agent_workflows/attention_contract.py::TRANSITION_AUTHORITY` without creating a parallel table, add the fail-reporting `.aw/config/project.json` policy reader in `agent_workflows/config.py`, and create the pure Python standard library (stdlib)-cheap, driver-agnostic predicate and automated-transition inventory table in `agent_workflows/lifecycle_policy.py`. Cover every verdict branch, contract-closed rule, invariant floor, per-branch fail direction, and import boundary with behavioral unit tests, and update `tests/test_attention_contract.py` so the existing reachability guard validates the widened `TRANSITION_AUTHORITY` table.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Extend TRANSITION_AUTHORITY and add config reader

- [x] E-01 Extend `agent_workflows/attention_contract.py::TRANSITION_AUTHORITY` to carry canonical `(artifact_type, transition)` pair-keyed authority metadata without adding a parallel table (`96neb-muh63` Section 8.1, Section 8.2, Criterion 10).
  1. Preserve every existing target-only spec key (`"->reviewed"`, `"->approved"`, `"->implementing"`, `"->implemented"`, `"->deferred"`) and its existing fields (`who`, `by_human`, `human_token`, `evidence`, `review_record`, `requires_gate`) in `attention_contract.TRANSITION_AUTHORITY` so current spec-setter callers keep working unchanged.
  2. Define the canonical singular artifact-type constants (`CANONICAL_ARTIFACT_TYPES` and `RESOLVER_TYPE_TO_ARTIFACT_TYPE` mapping plural resolver names `plans`, `specs`, `backlog`, `prompts`, `research`, `releases`, `walkthroughs` to singular names `ipd`, `spec`, `backlog`, `prompt`, `research`, `release`, `walkthrough`) in `agent_workflows/attention_contract.py` so both `attention_contract` and `lifecycle_policy` share one zero-cycle type vocabulary matching `run_selection_policy.SPEC_TYPE_BY_RESOLVER_TYPE`.
  3. Add typed pair-keyed authority entries (`<type>:<old>-><new>`, including wildcard `<type>:*->target` entries) directly in `attention_contract.TRANSITION_AUTHORITY` alongside a pure lookup helper `attention_contract.transition_authority_for(artifact_type, current_status, target_status)` covering `ipd`, `spec`, `backlog`, and `prompt` transitions. Include `contract_closed` and `automated_sibling_status` (`"auto-approved"` for `ipd` approval, referencing `ipd_schema.READY_TO_EXECUTE` / `ipd_schema.APPROVAL_STATUSES` semantics without redefining or duplicating them).
  4. Record in the docstring of `TRANSITION_AUTHORITY` that `lifecycle_policy` reads directly from this table rather than defining a parallel authority map (`96neb-muh63` Section 8.2).
  5. Update `tests/test_attention_contract.py::SpecTransitionTests.test_every_authority_key_is_a_reachable_transition` so legacy `->target` spec keys are still validated against `SPEC_TRANSITIONS` reachable targets AND pair-keyed `<type>:<src>-><target>` entries are validated against each artifact type's canonical legal status/transition graph, preserving the dead-config invariant across the widened table without weakening it.
  - Depends on: none
  - Expected outcome: `attention_contract.TRANSITION_AUTHORITY` remains the single authority table, exposes pair-keyed lookups across artifact types, preserves all legacy spec keys, reuses `auto-approved` without redefining it, and passes the updated `tests/test_attention_contract.py` reachability test.
  - Execution state: performed

- [x] E-02 Add the `.aw/config/project.json` reader `read_lifecycle_automation_policy` and validator in `agent_workflows/config.py` (`96neb-muh63` Section 4.2, Section 6.1, Section 6.4, Criterion 5, Criterion 9).
  1. Define top-level unregistered key `LIFECYCLE_AUTOMATION_POLICY_KEY = "lifecycle_automation_policy"` in `agent_workflows/config.py` following the unregistered-key precedent of `REVIEW_FINDINGS_GATE_KEY` (`review_findings_gate`) and `RELEASE_GATE_WORK_KINDS_KEY` (`release_gate_work_kinds`). This allows `project_schema.parse_portable_policy` to preserve the key in `unknown_fields` with zero changes to `CONFIG_SCHEMA`.
  2. Implement `read_lifecycle_automation_policy(repo_root)` returning a structured `LifecyclePolicyConfigResult` carrying the parsed per-`(type, transition)` rules, parsed condition rules, and a tuple of explicit `LifecyclePolicyConfigError` items. Never raise on any I/O, JSON, or schema error: when `.aw/config/project.json` is absent (`FileNotFoundError`) or omits `lifecycle_automation_policy`, return the shipped default with zero errors; when an existing `.aw/config/project.json` is unreadable (`OSError` other than `FileNotFoundError`), contains unparseable JSON, has a non-object root, or holds a non-object `lifecycle_automation_policy` value, return the shipped default together with an explicit `LifecyclePolicyConfigError` so callers fail closed rather than silently falling back to permissive.
  3. Validate every configured key and value fail-closed by recording a structured `LifecyclePolicyConfigError` rather than silently defaulting to permissive:
     - Reject any unknown subkey inside `lifecycle_automation_policy` (allow only `"transitions"` and `"conditions"`), and reject non-dict values for `"transitions"` or `"conditions"`.
     - Reject malformed `(type, transition)` pair keys, unknown artifact types or status tokens, and out-of-vocabulary transition actions (allow only `"allow"` and `"deny"`).
     - Reject any transition entry attempting to set a Section 6.4 contract-closed pair (`ipd:*->approved`, `spec:*->approved`, `spec:*->implemented`, or any concrete source status targeting those targets) to `"allow"`.
     - Reject any out-of-vocabulary condition value, unknown condition key, or ANY key naming a Section 4.1 INVARIANT (`C-4` stale begin receipt, `C-5` scope-reason demand, `C-6` `->done` release gate, `C-8` worker role or live plan holder, `C-9` actor validity, `C-10` nested tool identity).
  4. Document directly in `read_lifecycle_automation_policy`'s docstring why this reader deliberately diverges from `config.findings_gate_threshold`'s tolerant fallback: `review_findings_gate` defaults fail-closed (`high`), whereas `lifecycle_automation_policy` defaults permissive (`96neb-muh63` Section 5.2, Section 6.1, Criterion 9).
  - Depends on: E-01
  - Expected outcome: Absent config or absent key yields the shipped default with zero errors without raising; unreadable/unparseable existing config, non-dict shapes, unknown subkeys, malformed entries, contract-closed `"allow"` attempts, and invariant keys produce structured `LifecyclePolicyConfigError` records instead of silent permissive fallback; and `project_schema` round-trips the key untouched.
  - Execution state: performed

### Task group 2: Core predicate and automated-transition inventory

- [x] E-03 Create `agent_workflows/lifecycle_policy.py` with the pure, stdlib-cheap, driver-agnostic predicate, contract-closed and default-closed sets, per-branch fail-direction table, and automated-transition inventory (`96neb-muh63` Sections 3.9, 3.10, 4.1, 4.2, 5.1-5.5, 6.2-6.5, 7.1-7.4, 8.3, Criteria 1, 3, 4, 5, 6, 7, 8, 12, 13, 14).
  1. Keep imports strictly Python stdlib plus lightweight non-runner package modules (`attention_contract`, `config`, `ipd_schema`). Import NO runner module (`runner_shared`, `runners.*`, `run_*`, including `run_selection_policy`) and NO `status_set` so the module stays driver-agnostic and cannot form a circular import when `73gon-zom99` imports `lifecycle_policy` from `status_set` (`96neb-muh63` Section 7.4, Criterion 1).
  2. Define canonical pair-key helpers (`format_transition_key`, `parse_transition_key`, `matches_transition_key`) keyed on `(artifact_type, current_status, target_status)` written `<type>:<old>-><new>` with wildcard `<type>:*->target` matching (`96neb-muh63` Section 5.1, Section 6.4, Criterion 3). Consume `attention_contract.CANONICAL_ARTIFACT_TYPES` and `attention_contract.RESOLVER_TYPE_TO_ARTIFACT_TYPE` (whose singular type names `ipd`, `spec`, `backlog`, `prompt`, `research`, `release`, `walkthrough` match `run_selection_policy.SPEC_TYPE_BY_RESOLVER_TYPE`, which maps the plural resolver types returned by `status_set.canonical_type` and `status_set.detect_artifact_type` to singular names; `96neb-muh63` Section 7.1). Resolve exact `<type>:<old>-><new>` rules with precedence over wildcard `<type>:*->target` rules (subject always to `CONTRACT_CLOSED_TRANSITIONS` and invariants).
  3. Define the closed `CONTRACT_CLOSED_TRANSITIONS` wildcard tuple (`"ipd:*->approved"`, `"spec:*->approved"`, `"spec:*->implemented"`) (`96neb-muh63` Section 6.4, Criterion 6), `DEFAULT_CLOSED_TRANSITIONS` closing the three Section 6.4 contract-closed wildcard pairs per resolved `OQ-01` (`96neb-muh63` Section 5.2, Section 6.5, Criterion 13), and `POLICY_CONDITIONS` listing ONLY the Section 4.1 POLICY conditions (`C-1` unresolved blocking open question, `C-2` unresolved non-blocking open question, `C-3` unfixed review finding threshold delegating to `config.findings_gate_threshold` with an un-overridable invariant floor, `C-5` automated `--scope-reason` answering, `C-6` warned `Blocks-Release` transitions `->parked` and priority demotion, `C-7` automated terminal writes) while excluding all Section 4.1 INVARIANTS (`96neb-muh63` Section 4.1, Section 4.2, Criterion 5).
  4. Define typed input/output structures (`ConditionState`, `PolicyOverride` with `allow` and `deny` tuples, and `PolicyVerdict` with `verdict`, `closure_kind`, `reason`, `effective_target_status`, `attested_actor`, `effective_overrides`, and `remedy_flag`) and implement `evaluate_transition(artifact_type, current_status, target_status, condition_state, resolved_policy, override, actor) -> PolicyVerdict` returning exactly one of three verdicts (`PERMIT`, `REFUSE`, `PERMIT_WITH_ATTESTATION`) in this deterministic evaluation order:
     - First, check `CONTRACT_CLOSED_TRANSITIONS` (reading `attention_contract.transition_authority_for`): return `REFUSE` with `closure_kind="contract-closed"` on every Section 6.4 transition regardless of configuration errors, policy entries, or overrides, naming why no override may open it (`96neb-muh63` Section 6.3, Section 6.4, Section 7.1, Criteria 6, 13).
     - Second, check `resolved_policy.errors` and malformed inputs: return `REFUSE` with `closure_kind="config-error"` listing each configuration error fail-closed (`96neb-muh63` Section 6.1, Criterion 9).
     - Third, check invariants and automated distinguishability: validate `actor` via `attention_contract.actor_refusal` (`C-9`), refuse any automated request carrying `--by-human`, bare human-looking actor, or human `approved` / `Approval:` (`96neb-muh63` Sections 5.4, 8.3, Criterion 8), and refuse any request violating the `C-3` invariant floor (unfixed review finding at or above the effective `review_findings_gate.block_at` threshold) regardless of any loosening override (`96neb-muh63` Section 4.1 C-3).
     - Fourth, evaluate transition policy (`resolved_policy`, `DEFAULT_CLOSED_TRANSITIONS`, `POLICY_CONDITIONS`) and directional overrides (`--policy-allow` / `--policy-deny`): when both a tightening (`deny`) and a loosening (`allow`) override match the same transition or condition, tightening wins fail-closed; reject any override naming a Section 4.1 invariant; return `REFUSE` with `closure_kind="policy-closed"` and the actionable loosening flag when closed by policy, condition, or tightening override (`96neb-muh63` Sections 5.3, 6.2, 6.3, 7.1).
     - Fifth, return `PERMIT_WITH_ATTESTATION` when permitted for an automated actor or when an effective loosening override opened a policy-closed rule, carrying the automated sibling status (`auto-approved` where applicable via `ipd_schema.READY_TO_EXECUTE` / `attention_contract.transition_authority_for`), the automated actor string, and the loosening override folded into the actor and `effective_overrides` ONLY when the override actually opened a closed rule (never recording an inconsequential loosening flag and never recording a tightening override); otherwise return `PERMIT` for ordinary non-automated permitted transitions, with unlisted `(type, transition)` pairs permitted under default configuration subject to invariants and `CONTRACT_CLOSED_TRANSITIONS` (`96neb-muh63` Sections 5.1, 5.2, 5.3, 5.4, 6.2, 7.1, 8.3, Criteria 3, 7, 8).
  5. Enforce the never-raise contract with an explicit `FAIL_DIRECTIONS` table documenting per-branch fail direction (`"closed"` or `"open"`) and rationale, catching helper/accessor exceptions per branch inside `evaluate_transition` to return the documented verdict rather than raising (`96neb-muh63` Section 7.2, Criterion 12). Document and implement BOTH directions explicitly: fail **`closed`** for `contract_closed_lookup`, `config_policy_read`, `actor_validity_check`, `c3_findings_floor_check`, and `release_blocker_check` (`C-6`), and fail **`open`** for `optional_nonblocking_metadata_check` (absent or raising optional non-blocking condition metadata such as `C-2` when default-open, whose absence withholds nothing, matching `plan_readiness.approval_refusals`).
  6. Define `AUTOMATED_TRANSITION_INVENTORY` (explicit tuple of `AutomatedTransitionSite` records, modeled on `ipd_lifecycle.ROLLUP_SHARED_GATES`) and `INVENTORY_EXCLUDED_OPERATIONS` covering every automated advance from Section 3.1-3.7, Section 3.10 (`A-1` through `A-5`), and the four additional sites measured at HEAD `6249c9c8a` (re-verified unchanged at HEAD `4ea3f09a5`). Use the exact `site_id` names consumed by sibling plans `39jox-yih87` and `54rus-hug83` (`full_auto.set_plan_approved`, `runner.driver_finalize`, `runner.retire_orchestrator`, `runner.close_backlog_item`, `runner.spec_implementing`, `runner.backlog_graduated`, `runner.backlog_rollback_open`, `runner.review_orchestrator_demote`, `runner.promote_reviewed_plan`, `runner.rereview_demote`, `review_split.retire_original`, `prompt_run.mark_executed`, `oc.finalize_orchestrator_legacy`), while explicitly listing non-transition or non-automated operations (`driver_begin`, `perform_coordinator_proposal_file` per closed `OQ-06`, `runner_shared.execute_item_core` `aw specs note`, `work_cmd.run_finish` interactive CLI delegation, `ipd_lifecycle._finalize_transaction` internal transaction helper covered by `finalize`/`retire_orchestrator`, `release_readiness`, and `upgrade_rehearsal`) in `INVENTORY_EXCLUDED_OPERATIONS` (`96neb-muh63` Sections 3.9, 3.10, 5.7, Criteria 4, 14).
  - Depends on: E-01, E-02
  - Expected outcome: `agent_workflows/lifecycle_policy.py` provides the single pure predicate, typed inputs/verdict, explicit inventory data table aligned with sibling plans, contract-closed and default-closed sets, and per-branch never-raise semantics with zero runner or `status_set` imports.
  - Execution state: performed

### Task group 3: Unit tests and verification

- [x] E-04 Write comprehensive behavioral unit tests in `tests/test_lifecycle_policy.py`, `tests/test_lifecycle_policy_config.py`, and `tests/test_transition_authority_extension.py`, and verify `tests/test_attention_contract.py` covers the widened `TRANSITION_AUTHORITY` table, covering Criteria 1, 3, 5, 6, 7, 8, 9, 10, 12, and 13 (`96neb-muh63` Section 9).
  1. In `tests/test_lifecycle_policy.py`, test:
     - (a) All three verdicts (`PERMIT`, `REFUSE`, `PERMIT_WITH_ATTESTATION`) and exact-over-wildcard pair-key precedence;
     - (b) Unlisted `(type, transition)` pair resolves to permitted (Criterion 3);
     - (c) Default policy with no `project.json` closes every Section 6.4 pair and names `contract-closed` (Criterion 13);
     - (d) Every Section 6.4 wildcard pair refuses every loosening override (and even malformed configs or `"allow"` config attempts) across every legal source status, naming `contract-closed` (Criterion 6);
     - (e) Loosening override is recorded in the actor string and `effective_overrides` only when effective, tightening override is never recorded, tightening beats loosening on conflict, and `C-3` review-findings invariant floor refuses loosening overrides (Criteria 5, 7);
     - (f) Automated distinguishability refuses `--by-human`, bare human-looking actor, `Approval:` outside `approved`, and invalid actors via `attention_contract.actor_refusal` (Criterion 8);
     - (g) Every branch in `FAIL_DIRECTIONS` (both fail-closed and fail-open branches) driven with a raising helper returns its documented verdict without raising (Criterion 12);
     - (h) A fresh Python subprocess importing `agent_workflows.lifecycle_policy` asserts zero runner modules (`runner_shared`, `runners.*`, `run_*`) and zero `status_set` are loaded in `sys.modules` (Criterion 1);
     - (i) `attention_contract.RESOLVER_TYPE_TO_ARTIFACT_TYPE` matches the non-None entries of `run_selection_policy.SPEC_TYPE_BY_RESOLVER_TYPE` exactly, and `AUTOMATED_TRANSITION_INVENTORY` contains every expected `site_id` from Sections 3.1-3.7, 3.10 (`A-1`..`A-5`), and HEAD `6249c9c8a` / `4ea3f09a5` (Criteria 4, 14).
  2. In `tests/test_lifecycle_policy_config.py`, test: missing file/key yields shipped default with zero errors without raising; valid `lifecycle_automation_policy` entries load cleanly; unreadable existing file, unparseable JSON, non-dict root or policy value, unknown subkeys, malformed pair keys, contract-closed `"allow"` attempts, out-of-vocabulary values, and every Section 4.1 INVARIANT key produce explicit `LifecyclePolicyConfigError` entries without raising (never silent permissive fallback, Criteria 5, 9); and `project_schema.parse_portable_policy` round-trips `lifecycle_automation_policy` in `unknown_fields`.
  3. In `tests/test_transition_authority_extension.py` and `tests/test_attention_contract.py`, test: `attention_contract.TRANSITION_AUTHORITY` retains all existing spec entries, `transition_authority_for` resolves pair keys from that same table (no parallel table, Criterion 10), `ipd_schema.READY_TO_EXECUTE` / `auto-approved` is reused unchanged (Criterion 10), and `SpecTransitionTests.test_every_authority_key_is_a_reachable_transition` validates both legacy spec keys and widened pair-keyed entries.
  - Depends on: E-03
  - Expected outcome: All four test modules pass and directly exercise every behavioral requirement assigned to Order 01 without code-pinning source inspection.
  - Execution state: performed

- [x] E-05 Run targeted tests, type checks, full test suite, repository checks, and commit path-scoped with `aw commit 31dov-jij72 -- <paths>`.
  1. Run `python3 -m pytest tests/test_lifecycle_policy.py tests/test_lifecycle_policy_config.py tests/test_transition_authority_extension.py tests/test_attention_contract.py`.
  2. Run `python3 -m mypy agent_workflows/lifecycle_policy.py agent_workflows/attention_contract.py agent_workflows/config.py`.
  3. Run bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent`.
  4. Commit only modified files in declared `scope_paths` (plus this plan) using `aw commit 31dov-jij72 -- <paths>`.
  - Depends on: E-04
  - Expected outcome: All targeted tests, mypy, bare full pytest, `aw attention --check`, and `aw sanitize --agent` pass with zero regressions, and a clean path-scoped commit lands.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/attention_contract.py::TRANSITION_AUTHORITY` currently maps target-only spec keys (`"->reviewed"`, `"->approved"`, `"->implementing"`, `"->implemented"`, `"->deferred"`) to authority requirement dicts (`who`, `by_human`, `human_token`, `evidence`, `review_record`, `requires_gate`), and `tests/test_attention_contract.py::SpecTransitionTests.test_every_authority_key_is_a_reachable_transition` currently asserts every key starts with `"->"` and targets a reachable spec status.
- `agent_workflows/config.py::read_review_findings_gate`, `config.findings_gate_threshold`, and `config.release_gate_work_kinds` read unregistered top-level keys from `.aw/config/project.json`; `agent_workflows/project_schema.py::parse_portable_policy` preserves all unrecognized keys in `unknown_fields` on serialization without modifying `CONFIG_SCHEMA`.
- `agent_workflows/ipd_schema.py::READY_TO_EXECUTE` already defines `frozenset(("approved", "auto-approved"))`, and `APPROVAL_STATUSES` holds `"approved"` alone so human `Approval:` cannot attach to `"auto-approved"`.
- `agent_workflows/run_selection_policy.py::SPEC_TYPE_BY_RESOLVER_TYPE` defines the canonical singular type mapping (`plans -> ipd`, `specs -> spec`, `backlog -> backlog`, `prompts -> prompt`, `research -> research`, `releases -> release`, `walkthroughs -> walkthrough`), whereas `status_set.canonical_type` returns plural resolver names; `run_selection_policy` imports `status_set` at top level, so `attention_contract.py` hosts the lightweight shared mapping to avoid a circular import when `73gon-zom99` imports `lifecycle_policy` from `status_set`.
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
# AST + grep scan over agent_workflows/ at HEAD 6249c9c8a (re-verified unchanged at HEAD 4ea3f09a5) for
# pinned_module_argv, argv_builder, apply_status_change, retire_orchestrator, and run_set_command:
agent_workflows/runner_shared.py::dispatch_orchestrator_item retire_orchestrator  ipd:<pre-terminal>->executed (rollup)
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
# Deliberately excluded non-transition / non-automated sites:
agent_workflows/runner_shared.py::driver_begin                      argv_builder         aw ipd begin (authority receipt, no status write)
agent_workflows/ipd_lifecycle.py::_finalize_transaction             apply_status_change  internal finalize transaction helper (covered by ipd_lifecycle.finalize & retire_orchestrator)
agent_workflows/runner_shared.py::execute_item_core                 pinned_module_argv   aw specs note (implementing-source note, no status write)
agent_workflows/runner_shared.py::perform_coordinator_proposal_file pinned_module_argv   aw ipd scaffold / aw backlog new (OQ-06: creation out of scope)
agent_workflows/work_cmd.py::run_finish                             run_set_command      interactive CLI wrapper delegating to status_set (not an automated runner advance)
agent_workflows/release_readiness.py::gate_leak_scan                pinned_module_argv   sanitize (read-only)
agent_workflows/release_readiness.py::gate_ipd_lint                 pinned_module_argv   ipd lint (read-only)
agent_workflows/upgrade_rehearsal.py::run_install                   pinned_module_argv   install (sandbox install)
```

## Proposed changes (ordered, validatable)

1. `E-01`: Extend `agent_workflows/attention_contract.py::TRANSITION_AUTHORITY` with pair-keyed entries, `transition_authority_for`, and canonical singular type constants, preserving all legacy spec keys, reusing `ipd_schema.READY_TO_EXECUTE` / `auto-approved`, and updating `tests/test_attention_contract.py::SpecTransitionTests.test_every_authority_key_is_a_reachable_transition`.
2. `E-02`: Add `LIFECYCLE_AUTOMATION_POLICY_KEY`, `LifecyclePolicyConfigError`, `LifecyclePolicyConfigResult`, and `read_lifecycle_automation_policy` to `agent_workflows/config.py`, failing closed on unreadable/unparseable existing config, unknown subkeys, contract-closed `"allow"` attempts, malformed entries, and invariant keys, and documenting the deliberate divergence from `findings_gate_threshold`.
3. `E-03`: Create `agent_workflows/lifecycle_policy.py` with typed `ConditionState`/`PolicyOverride`/`PolicyVerdict`, the pure predicate `evaluate_transition`, `CONTRACT_CLOSED_TRANSITIONS`, `DEFAULT_CLOSED_TRANSITIONS`, `POLICY_CONDITIONS`, `FAIL_DIRECTIONS`, `AUTOMATED_TRANSITION_INVENTORY`, and `INVENTORY_EXCLUDED_OPERATIONS`.
4. `E-04`: Add unit tests in `tests/test_lifecycle_policy.py`, `tests/test_lifecycle_policy_config.py`, and `tests/test_transition_authority_extension.py`, and verify `tests/test_attention_contract.py`.
5. `E-05`: Run targeted pytest, mypy, bare full pytest, `aw attention --check`, and `aw sanitize --agent`, then commit path-scoped.

```mermaid
flowchart TD
    In["Inputs: (artifact_type, current_status, target_status), condition_state, resolved_policy, override, actor"] --> CC{"In CONTRACT_CLOSED_TRANSITIONS? (6.4)"}
    CC -->|Yes| R_CC["REFUSE: contract-closed (no override)"]
    CC -->|No| Cfg{"Malformed config, unknown subkey, or invariant key? (6.1)"}
    Cfg -->|Yes| R_Cfg["REFUSE: config-error (fail closed)"]
    Cfg -->|No| Inv{"Actor valid (C-9), automated distinguishability (5.4), and C-3 floor satisfied?"}
    Inv -->|No| R_Inv["REFUSE: invariant or distinguishability violation (fail closed)"]
    Inv -->|Yes| PC{"Policy-closed, condition-closed, or tightening override? (6.3)"}
    PC -->|Yes: effective loosening override without conflicting deny| Att1["PERMIT_WITH_ATTESTATION (fold effective override into actor)"]
    PC -->|Yes: no effective loosening override or tightening wins| R_PC["REFUSE: policy-closed (names override flag)"]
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

- Over-scope: none. Every file in `scope_paths` directly delivers the core policy module, `TRANSITION_AUTHORITY` extension, config reader, or their unit and contract tests.
- Under-scope: none. Every core data structure, verdict branch, fail-direction rule, config-error rule, inventory row, and `tests/test_attention_contract.py` update required before setter and runner wiring is included here; downstream wiring and docs belong to `73gon-zom99`, `39jox-yih87`, `54rus-hug83`, and `70suw-bas52`.

## Required tests / validation

- `python3 -m pytest tests/test_lifecycle_policy.py tests/test_lifecycle_policy_config.py tests/test_transition_authority_extension.py tests/test_attention_contract.py` (`V-01`, `V-02`, `V-03`, `V-04`, `V-05`).
- `python3 -m mypy agent_workflows/lifecycle_policy.py agent_workflows/attention_contract.py agent_workflows/config.py`, bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- Updates docstrings in `agent_workflows/attention_contract.py`, `agent_workflows/config.py` (explicitly documenting the divergence from `review_findings_gate`), and `agent_workflows/lifecycle_policy.py`.
- User-facing documentation (`docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `.aw/records/plans/README.md`, `CHANGELOG.md`) is synchronized by sibling child `70suw-bas52` (Order 05).

## Open questions

### OQ-01: Default fail-closed transition set beyond Section 6.4 contract-closed pairs (`96neb-muh63` Section 6.5)

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Specification `96neb-muh63` Section 6.5 requires the shipped default to close at minimum every Section 6.4 contract-closed wildcard pair (`ipd:*->approved`, `spec:*->approved`, `spec:*->implemented`), while Section 5.2 establishes a permissive default matching existing behavior so nothing breaks on the day the policy lands (Criteria 2 and 13). This plan sets `DEFAULT_CLOSED_TRANSITIONS` to those three Section 6.4 contract-closed wildcard pairs so zero shipped automated transitions break on day one. Note that under `--full-auto` a reviewed plan may clear to `auto-approved` without a manual approval pause; a maintainer who wants additional transitions closed by default can edit `DEFAULT_CLOSED_TRANSITIONS` or configure per-repository tightening under `lifecycle_automation_policy` in `.aw/config/project.json` at any time.

### OQ-02: Configuration key name and policy override vocabulary

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Specification `96neb-muh63` Section 6.1 places the policy under a top-level unregistered key in `.aw/config/project.json` following `review_findings_gate`, and Section 6.2 specifies directional CLI overrides. The plan author selected `"lifecycle_automation_policy"` in `.aw/config/project.json` (with `"transitions"` mapping `<type>:<old>-><new>` to `"allow"` / `"deny"`, and `"conditions"` mapping only Section 4.1 POLICY condition identifiers to their policy values) and directional CLI overrides `--policy-allow` / `--policy-deny` (wired in child `73gon-zom99`), which makes tightening vs loosening unambiguous and preserves full round-trip compatibility with `project_schema.unknown_fields`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `python3 -m pytest tests/test_transition_authority_extension.py tests/test_attention_contract.py` showing 0 failures and confirming `attention_contract.TRANSITION_AUTHORITY` retains all legacy spec entries, `attention_contract.transition_authority_for` resolves pair keys from that same table, `attention_contract.RESOLVER_TYPE_TO_ARTIFACT_TYPE` carries the canonical singular type mapping, `ipd_schema.READY_TO_EXECUTE` / `auto-approved` is reused unchanged (`96neb-muh63` Criterion 10), and `SpecTransitionTests.test_every_authority_key_is_a_reachable_transition` validates both legacy and pair-keyed entries. Code path: `agent_workflows/attention_contract.py::TRANSITION_AUTHORITY` and `transition_authority_for`, plus `tests/test_attention_contract.py` (updated by E-01).
  - Observed evidence:
    - `python3 -m pytest tests/test_transition_authority_extension.py tests/test_attention_contract.py`: `39 passed in 3.02s` (exit 0).
    - Behaviors covered: `LegacyKeyTests::test_every_legacy_spec_key_and_field_survives` (all five `->target` entries equal their HEAD `09ce37400` dicts exactly), `PairLookupTests::*` (`transition_authority_for` resolves from the same `TRANSITION_AUTHORITY` table, layers legacy then pair keys, never mutates it, and the table's `contract_closed` set equals `CONTRACT_CLOSED_TRANSITIONS`), `TypeVocabularyTests::*` (`RESOLVER_TYPE_TO_ARTIFACT_TYPE` normalization), `AutoApprovedReuseTests::test_auto_approved_is_reused_not_redefined` (`READY_TO_EXECUTE == {approved, auto-approved}`, `APPROVAL_STATUSES == {approved}`, sibling `auto-approved` in the first and not the second), and `SpecTransitionTests::test_every_authority_key_is_a_reachable_transition` (legacy keys against `SPEC_TRANSITIONS` targets, pair keys against each type's graph through `transition_legal`).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `python3 -m pytest tests/test_lifecycle_policy_config.py` showing 0 failures and confirming: (a) absent file or absent key returns shipped default with zero errors without raising, (b) unreadable existing file, unparseable JSON, non-dict root or policy value, unknown subkeys, malformed pair keys, contract-closed `"allow"` attempts, invalid values, and Section 4.1 INVARIANT keys produce `LifecyclePolicyConfigError` entries without raising rather than silent permissive defaults (`96neb-muh63` Criteria 5 and 9), (c) `project_schema.parse_portable_policy` round-trips `lifecycle_automation_policy` in `unknown_fields`, and (d) `git diff agent_workflows/config.py` shows the reader docstring explaining the deliberate divergence from `review_findings_gate`. Code path: `agent_workflows/config.py::read_lifecycle_automation_policy` (added by E-02).
  - Observed evidence:
    - `python3 -m pytest tests/test_lifecycle_policy_config.py`: `19 passed in 2.92s` (exit 0).
    - (a) `AbsentConfigTests::test_absent_file_is_default_with_zero_errors` and `test_absent_key_is_default_with_zero_errors`. (b) `ErrorTests::*`: `unreadable` (a chmod-0 file, run as uid 1000 so not skipped, plus a directory in place of the file), `unparseable`, `non-object-root`, `non-object-policy`, `unknown-subkey`, `non-object-transitions`/`non-object-conditions`, `malformed-transition-key` (six shapes), `invalid-action`, `contract-closed` for `allow` from wildcard and concrete sources, and `invariant-key` for C-4, C-5-DEMAND, C-6-DONE, C-8, C-9, C-10, with the valid remainder kept alongside errors. (c) `RoundTripTests::test_portable_policy_preserves_the_key` (`unknown_fields` and `to_dict()`). (d) `git show HEAD -- agent_workflows/config.py` adds `read_lifecycle_automation_policy` whose docstring opens "WHY THIS READER REPORTS ERRORS INSTEAD OF FALLING BACK, which is the deliberate divergence from :func:`findings_gate_threshold`" and explains the fail-closed `high` default versus this policy's PERMISSIVE default.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pytest output from `python3 -m pytest tests/test_lifecycle_policy.py` showing 0 failures across every verdict path (`PERMIT`, `REFUSE`, `PERMIT_WITH_ATTESTATION`), exact-over-wildcard pair resolution, unlisted-pair permissive default (`96neb-muh63` Criterion 3), default-closed coverage of every Section 6.4 pair with no `project.json` (`96neb-muh63` Criterion 13), contract-closed override refusals across all legal source statuses (including under malformed config) naming `contract-closed` (`96neb-muh63` Criterion 6), loosening vs tightening override recording, tightening-wins conflict precedence, `C-3` invariant floor non-overridability (`96neb-muh63` Criteria 5, 7), automated distinguishability and `actor_refusal` (`96neb-muh63` Criterion 8), per-branch raising-helper fail-closed and fail-open assertions across `FAIL_DIRECTIONS` (`96neb-muh63` Criterion 12), canonical type parity with `run_selection_policy.SPEC_TYPE_BY_RESOLVER_TYPE`, and the subprocess import check verifying zero runner modules (`runner_shared`, `runners.*`, `run_*`) and zero `status_set` load when importing `agent_workflows.lifecycle_policy` (`96neb-muh63` Criterion 1), plus output confirming `AUTOMATED_TRANSITION_INVENTORY` contains all Section 3.1-3.7, 3.10 (`A-1`..`A-5`), and HEAD `6249c9c8a` / `4ea3f09a5` rows with exact downstream `site_id` names (`96neb-muh63` Criteria 4 and 14). Code path: `agent_workflows/lifecycle_policy.py::evaluate_transition` (added by E-03).
  - Observed evidence:
    - `python3 -m pytest tests/test_lifecycle_policy.py`: `53 passed in 2.44s` (exit 0).
    - Verdicts and precedence: `VerdictTests::*` (PERMIT, PERMIT_WITH_ATTESTATION, REFUSE with remedy, exact over wildcard in both directions). Criterion 3: `PermissiveDefaultTests::test_unlisted_pairs_are_permitted_to_automation`. Criterion 13: `DefaultClosesContractClosedTests::test_default_policy_from_an_empty_repo_closes_every_6_4_row` (reads the policy from an empty temp repo, so no project.json). Criterion 6: `ContractClosedOverrideTests::test_every_6_4_pair_refuses_every_loosening_path` (every legal source, default/config-allow/malformed config, wildcard and exact `--policy-allow`, automated and human callers, all `contract-closed`). Criteria 5 and 7: `OverrideTests::*` (effective loosening recorded in `attested_actor` and `effective_overrides`, inconsequential loosening and all tightening never recorded, deny beats allow, C-3 floor and C-6 `->done` refuse every override, invariant-naming overrides rejected). Criterion 8: `DistinguishabilityTests::*`. Criterion 12: `FailDirectionTests::*` drives every `FAIL_DIRECTIONS` branch (`contract_closed_lookup`, `config_policy_read`, `actor_validity_check`, `c3_findings_floor_check`, `release_blocker_check`, `policy_condition_check`, `override_parse` closed; `optional_nonblocking_metadata_check` open, and closed once C-2 is denied) with a raising helper. Criterion 1: `ImportBoundaryTests::test_fresh_interpreter_import_loads_no_runner_or_status_set` (fresh subprocess, `sys.modules` has no `status_set`, `runner_shared`, `runners.*`, or `run_*`). Type parity and Criteria 4 and 14: `VocabularyAndInventoryTests::*` (mapping equals non-None `run_selection_policy.SPEC_TYPE_BY_RESOLVER_TYPE`; the 13 `site_id`s with exact transitions; every row and exclusion resolves to a real callable).
    - Criterion 14 re-search at HEAD `09ce37400` (`grep -rn "pinned_module_argv(\|argv_builder(\|apply_status_change(\|retire_orchestrator(\|run_set_command("` over `agent_workflows/`, definitions dropped, each hit mapped to its enclosing function by AST):

      ```text
      agent_workflows/backlog.py::run_set  hits=1                        (CLI setter delegation, not automated)
      agent_workflows/cli.py::_dispatch  hits=3                          (CLI setter delegation, not automated)
      agent_workflows/ipd_lifecycle.py::_finalize_transaction  hits=2    (excluded: internal helper)
      agent_workflows/lifecycle_policy.py::<module>  hits=1              (a comment in this plan's new module)
      agent_workflows/prompt_run.py::run_prompt_command  hits=1          prompt_run.mark_executed
      agent_workflows/release_readiness.py::gate_ipd_lint  hits=1        (excluded: read-only)
      agent_workflows/release_readiness.py::gate_leak_scan  hits=1       (excluded: read-only)
      agent_workflows/review_split.py::apply_split_graph_and_retire  hits=1  review_split.retire_original
      agent_workflows/runner_shared.py::_build_cmd  hits=1               runner.driver_finalize (nested in driver_finalize)
      agent_workflows/runner_shared.py::_promote_reviewed_plan  hits=1   runner.promote_reviewed_plan
      agent_workflows/runner_shared.py::close_backlog_item  hits=1       runner.close_backlog_item
      agent_workflows/runner_shared.py::dispatch_orchestrator_item  hits=1  runner.retire_orchestrator
      agent_workflows/runner_shared.py::driver_begin  hits=1             (excluded: receipt, no status)
      agent_workflows/runner_shared.py::execute_item_core  hits=5        runner.rereview_demote, runner.spec_implementing, runner.backlog_graduated, runner.backlog_rollback_open, plus the excluded aw specs note
      agent_workflows/runner_shared.py::handle_review_orchestrator_readiness  hits=1  runner.review_orchestrator_demote
      agent_workflows/runner_shared.py::perform_coordinator_proposal_file  hits=4  (excluded: creation, OQ-06)
      agent_workflows/runner_shared.py::set_plan_approved  hits=1        full_auto.set_plan_approved
      agent_workflows/runners/oc.py::finalize_orchestrator  hits=1       oc.finalize_orchestrator_legacy
      agent_workflows/specs.py::run_set  hits=1                          (CLI setter delegation, not automated)
      agent_workflows/status_set.py::_write_item_dependencies  hits=1    (setter internals)
      agent_workflows/status_set.py::_write_scope_paths  hits=1          (setter internals)
      agent_workflows/status_set.py::run_approve_command  hits=2         (CLI `aw approve`, delegates to run_set_command)
      agent_workflows/status_set.py::run_set_command  hits=2             (setter internals)
      agent_workflows/upgrade_rehearsal.py::run_install  hits=1          (excluded: sandbox install)
      agent_workflows/work_cmd.py::run_finish  hits=1                    (excluded: interactive CLI wrapper)
      total 37
      ```

      No automated advance outside `AUTOMATED_TRANSITION_INVENTORY` and `INVENTORY_EXCLUDED_OPERATIONS` was found; the set matches F-03 at `6249c9c8a` / `4ea3f09a5`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste full verbose pytest summary (`python3 -m pytest -v tests/test_lifecycle_policy.py tests/test_lifecycle_policy_config.py tests/test_transition_authority_extension.py tests/test_attention_contract.py`) listing each behavioral test case and showing 0 failures and 0 skipped required cases. Code path: test modules created/updated by E-01 and E-04 exercising E-01, E-02, and E-03.
  - Observed evidence:
    - `python3 -m pytest -v tests/test_lifecycle_policy.py tests/test_lifecycle_policy_config.py tests/test_transition_authority_extension.py tests/test_attention_contract.py`: `============================= 111 passed in 2.99s ==============================` (exit 0, 0 failed, 0 skipped). Per-case list (from the same command run with `-o addopts="" -n 0` to get one line per test; `111 passed in 1.59s`, 111 PASSED lines, 0 SKIPPED/FAILED):

      ```text
      tests/test_attention_contract.py::EnumAndPolicyTests::test_five_classes PASSED
      tests/test_attention_contract.py::EnumAndPolicyTests::test_nonartifact_names PASSED
      tests/test_attention_contract.py::EnumAndPolicyTests::test_tree_policy_tracked_and_excluded PASSED
      tests/test_attention_contract.py::FixtureParseTests::test_simulated_unreadable_and_symlink PASSED
      tests/test_attention_contract.py::FixtureParseTests::test_trailing_prose_status_is_rejected PASSED
      tests/test_attention_contract.py::FixtureParseTests::test_unknown_status_fixture_is_unmapped PASSED
      tests/test_attention_contract.py::FixtureParseTests::test_unsafe_field_fixture_is_unsafe PASSED
      tests/test_attention_contract.py::FixtureParseTests::test_valid_specs_have_bare_enum_status_and_map PASSED
      tests/test_attention_contract.py::GateTests::test_gate_kinds PASSED
      tests/test_attention_contract.py::GateTests::test_gate_ref_validators PASSED
      tests/test_attention_contract.py::GateTests::test_output_safety PASSED
      tests/test_attention_contract.py::HistoryTests::test_last_history_at PASSED
      tests/test_attention_contract.py::HistoryTests::test_newest_first_section_yields_its_newest_record PASSED
      tests/test_attention_contract.py::HistoryTests::test_the_newest_record_rule_is_single_sourced PASSED
      tests/test_attention_contract.py::MappingTotalityTests::test_mapping_totality_and_class_of PASSED
      tests/test_attention_contract.py::ReleaseRecordsReachTheViewTests::test_every_release_status_reaches_its_declared_class_through_scan PASSED
      tests/test_attention_contract.py::ReleaseRecordsReachTheViewTests::test_the_release_readme_is_not_an_artifact PASSED
      tests/test_attention_contract.py::ReviewsTreeIsDecidedTests::test_reviews_is_excluded_with_a_rationale PASSED
      tests/test_attention_contract.py::RuleCatalogTests::test_catalog_closed_and_named PASSED
      tests/test_attention_contract.py::RuleCatalogTests::test_detail_escaping_keeps_one_line PASSED
      tests/test_attention_contract.py::TrackedTreeReachabilityTests::test_every_tracked_tree_records_reach_the_view PASSED
      tests/test_attention_contract.py::TrackedTreeScanCoverageTests::test_every_tracked_tree_has_a_scan_root PASSED
      tests/test_attention_contract.py::TransitionAuthorityTests::test_approval_floor_states_the_review_record_requirement_and_its_limit PASSED
      tests/test_attention_contract.py::TransitionAuthorityTests::test_authority_and_floor PASSED
      tests/test_attention_contract.py::TransitionAuthorityTests::test_every_authority_key_is_a_reachable_transition PASSED
      tests/test_attention_contract.py::TransitionAuthorityTests::test_legal_and_illegal PASSED
      tests/test_attention_contract.py::TransitionAuthorityTests::test_reviewed_transition_is_attested PASSED
      tests/test_lifecycle_policy.py::ContractClosedOverrideTests::test_config_error_refuses_everything_else_and_lists_each PASSED
      tests/test_lifecycle_policy.py::ContractClosedOverrideTests::test_contract_closed_beats_config_error PASSED
      tests/test_lifecycle_policy.py::ContractClosedOverrideTests::test_every_6_4_pair_refuses_every_loosening_path PASSED
      tests/test_lifecycle_policy.py::DefaultClosesContractClosedTests::test_automated_approved_refusal_names_the_auto_approved_sibling PASSED
      tests/test_lifecycle_policy.py::DefaultClosesContractClosedTests::test_default_policy_from_an_empty_repo_closes_every_6_4_row PASSED
      tests/test_lifecycle_policy.py::DefaultClosesContractClosedTests::test_human_may_still_perform_contract_closed_transitions PASSED
      tests/test_lifecycle_policy.py::DistinguishabilityTests::test_approval_field_outside_approved_is_refused_even_for_humans PASSED
      tests/test_lifecycle_policy.py::DistinguishabilityTests::test_automated_approval_field_is_refused PASSED
      tests/test_lifecycle_policy.py::DistinguishabilityTests::test_automated_by_human_is_refused PASSED
      tests/test_lifecycle_policy.py::DistinguishabilityTests::test_bare_human_looking_automated_actor_is_refused PASSED
      tests/test_lifecycle_policy.py::DistinguishabilityTests::test_invalid_actor_is_refused_via_actor_refusal PASSED
      tests/test_lifecycle_policy.py::FailDirectionTests::test_actor_validity_check_fails_closed PASSED
      tests/test_lifecycle_policy.py::FailDirectionTests::test_c3_findings_floor_check_fails_closed PASSED
      tests/test_lifecycle_policy.py::FailDirectionTests::test_config_policy_read_fails_closed PASSED
      tests/test_lifecycle_policy.py::FailDirectionTests::test_contract_closed_lookup_fails_closed PASSED
      tests/test_lifecycle_policy.py::FailDirectionTests::test_optional_nonblocking_metadata_check_fails_closed_once_c2_is_denied PASSED
      tests/test_lifecycle_policy.py::FailDirectionTests::test_optional_nonblocking_metadata_check_fails_open_when_default_open PASSED
      tests/test_lifecycle_policy.py::FailDirectionTests::test_override_parse_fails_closed PASSED
      tests/test_lifecycle_policy.py::FailDirectionTests::test_policy_condition_check_fails_closed PASSED
      tests/test_lifecycle_policy.py::FailDirectionTests::test_release_blocker_check_fails_closed PASSED
      tests/test_lifecycle_policy.py::FailDirectionTests::test_table_documents_both_directions_with_reasons PASSED
      tests/test_lifecycle_policy.py::FailDirectionTests::test_unexpected_internal_failure_never_raises PASSED
      tests/test_lifecycle_policy.py::ImportBoundaryTests::test_fresh_interpreter_import_loads_no_runner_or_status_set PASSED
      tests/test_lifecycle_policy.py::OverrideTests::test_c3_below_threshold_is_policy_and_configurable PASSED
      tests/test_lifecycle_policy.py::OverrideTests::test_c3_floor_refuses_every_loosening_override PASSED
      tests/test_lifecycle_policy.py::OverrideTests::test_c6_done_gate_is_an_invariant PASSED
      tests/test_lifecycle_policy.py::OverrideTests::test_c7_terminal_condition_closes_automated_terminal_writes_only PASSED
      tests/test_lifecycle_policy.py::OverrideTests::test_condition_loosening_override_is_recorded_when_it_opens_c1 PASSED
      tests/test_lifecycle_policy.py::OverrideTests::test_condition_tightening_override_closes_c2 PASSED
      tests/test_lifecycle_policy.py::OverrideTests::test_effective_loosening_override_is_recorded PASSED
      tests/test_lifecycle_policy.py::OverrideTests::test_inconsequential_loosening_override_is_not_recorded PASSED
      tests/test_lifecycle_policy.py::OverrideTests::test_overrides_naming_invariants_or_unknown_tokens_are_rejected PASSED
      tests/test_lifecycle_policy.py::OverrideTests::test_tightening_beats_loosening_on_the_same_rule PASSED
      tests/test_lifecycle_policy.py::OverrideTests::test_tightening_override_refuses_any_caller_and_is_never_recorded PASSED
      tests/test_lifecycle_policy.py::PairKeyHelperTests::test_automated_sibling_status_is_auto_approved_via_ipd_schema PASSED
      tests/test_lifecycle_policy.py::PairKeyHelperTests::test_format_parse_and_match PASSED
      tests/test_lifecycle_policy.py::PairKeyHelperTests::test_policy_read_from_disk_feeds_the_predicate PASSED
      tests/test_lifecycle_policy.py::PermissiveDefaultTests::test_unlisted_pairs_are_permitted_to_automation PASSED
      tests/test_lifecycle_policy.py::VerdictTests::test_automated_permitted_transition_is_permit_with_attestation PASSED
      tests/test_lifecycle_policy.py::VerdictTests::test_exact_rule_beats_wildcard_in_both_directions PASSED
      tests/test_lifecycle_policy.py::VerdictTests::test_human_ordinary_transition_is_permit PASSED
      tests/test_lifecycle_policy.py::VerdictTests::test_invalid_inputs_refuse_without_raising PASSED
      tests/test_lifecycle_policy.py::VerdictTests::test_plural_resolver_type_is_accepted PASSED
      tests/test_lifecycle_policy.py::VerdictTests::test_policy_closed_transition_is_refuse_with_remedy PASSED
      tests/test_lifecycle_policy.py::VerdictTests::test_policy_closure_does_not_bind_a_human PASSED
      tests/test_lifecycle_policy.py::VerdictTests::test_unspecified_condition_state_is_treated_as_automated PASSED
      tests/test_lifecycle_policy.py::VocabularyAndInventoryTests::test_every_inventory_transition_is_a_legal_parseable_key PASSED
      tests/test_lifecycle_policy.py::VocabularyAndInventoryTests::test_excluded_operations_carry_reasons_and_do_not_collide PASSED
      tests/test_lifecycle_policy.py::VocabularyAndInventoryTests::test_inventory_has_every_expected_site_with_its_transitions PASSED
      tests/test_lifecycle_policy.py::VocabularyAndInventoryTests::test_inventory_resolves_to_real_symbols PASSED
      tests/test_lifecycle_policy.py::VocabularyAndInventoryTests::test_no_live_inventory_site_performs_a_contract_closed_transition PASSED
      tests/test_lifecycle_policy.py::VocabularyAndInventoryTests::test_policy_conditions_exclude_every_invariant PASSED
      tests/test_lifecycle_policy.py::VocabularyAndInventoryTests::test_resolver_mapping_matches_run_selection_policy PASSED
      tests/test_lifecycle_policy_config.py::AbsentConfigTests::test_absent_file_is_default_with_zero_errors PASSED
      tests/test_lifecycle_policy_config.py::AbsentConfigTests::test_absent_key_is_default_with_zero_errors PASSED
      tests/test_lifecycle_policy_config.py::AbsentConfigTests::test_key_name PASSED
      tests/test_lifecycle_policy_config.py::ErrorTests::test_contract_closed_allow_is_an_error_from_any_source PASSED
      tests/test_lifecycle_policy_config.py::ErrorTests::test_directory_in_place_of_file_is_an_error PASSED
      tests/test_lifecycle_policy_config.py::ErrorTests::test_every_invariant_key_is_an_error PASSED
      tests/test_lifecycle_policy_config.py::ErrorTests::test_malformed_pair_keys_are_errors PASSED
      tests/test_lifecycle_policy_config.py::ErrorTests::test_non_object_policy_value_is_an_error PASSED
      tests/test_lifecycle_policy_config.py::ErrorTests::test_non_object_root_is_an_error PASSED
      tests/test_lifecycle_policy_config.py::ErrorTests::test_non_object_transitions_or_conditions_is_an_error PASSED
      tests/test_lifecycle_policy_config.py::ErrorTests::test_out_of_vocabulary_values_are_errors PASSED
      tests/test_lifecycle_policy_config.py::ErrorTests::test_unknown_condition_is_an_error PASSED
      tests/test_lifecycle_policy_config.py::ErrorTests::test_unknown_subkey_is_an_error PASSED
      tests/test_lifecycle_policy_config.py::ErrorTests::test_unparseable_json_is_an_error PASSED
      tests/test_lifecycle_policy_config.py::ErrorTests::test_unreadable_existing_file_is_an_error PASSED
      tests/test_lifecycle_policy_config.py::ErrorTests::test_valid_remainder_survives_alongside_errors PASSED
      tests/test_lifecycle_policy_config.py::RoundTripTests::test_portable_policy_preserves_the_key PASSED
      tests/test_lifecycle_policy_config.py::ValidConfigTests::test_empty_policy_object_is_valid PASSED
      tests/test_lifecycle_policy_config.py::ValidConfigTests::test_valid_entries_load_and_normalize PASSED
      tests/test_transition_authority_extension.py::AutoApprovedReuseTests::test_auto_approved_is_reused_not_redefined PASSED
      tests/test_transition_authority_extension.py::LegacyKeyTests::test_every_legacy_spec_key_and_field_survives PASSED
      tests/test_transition_authority_extension.py::LegacyKeyTests::test_legacy_lookup_shape_still_works PASSED
      tests/test_transition_authority_extension.py::PairLookupTests::test_contract_closed_set_matches_the_table PASSED
      tests/test_transition_authority_extension.py::PairLookupTests::test_every_pair_entry_carries_the_policy_fields PASSED
      tests/test_transition_authority_extension.py::PairLookupTests::test_lookup_never_mutates_the_table PASSED
      tests/test_transition_authority_extension.py::PairLookupTests::test_lookup_reads_the_same_table PASSED
      tests/test_transition_authority_extension.py::PairLookupTests::test_spec_lookup_layers_legacy_then_pair PASSED
      tests/test_transition_authority_extension.py::PairLookupTests::test_terminal_falls_back_to_the_type_terminal_set PASSED
      tests/test_transition_authority_extension.py::PairLookupTests::test_unlisted_and_unknown_lookups_return_defaults PASSED
      tests/test_transition_authority_extension.py::TypeVocabularyTests::test_canonical_type_normalization PASSED
      tests/test_transition_authority_extension.py::TypeVocabularyTests::test_transition_legal_follows_each_graph PASSED
      ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste outputs and exit codes from `python3 -m mypy agent_workflows/lifecycle_policy.py agent_workflows/attention_contract.py agent_workflows/config.py` (exit 0), bare `python3 -m pytest` (0 failures), `aw attention --check` (exit 0), `aw sanitize --agent` (clean), and `git show --stat HEAD` confirming only declared `scope_paths` (plus this plan) were committed via `aw commit 31dov-jij72 -- <paths>`.
  - Observed evidence:
    - `python3 -m mypy agent_workflows/lifecycle_policy.py agent_workflows/attention_contract.py agent_workflows/config.py`: `Success: no issues found in 3 source files` (exit 0).
    - Bare `python3 -m pytest`: `4717 passed, 1 skipped, 11 warnings in 249.52s (0:04:09)` (exit 0; re-run `4717 passed, 1 skipped, 11 warnings in 148.33s`).
    - `aw attention --check`: `aw attention --check: the view is valid. 3992 items checked, 0 violations.` (exit 0).
    - `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12165,"findings":0,"evidence":["leak-scan"],"next":null}` (exit 0).
    - `git show --stat HEAD` (commit `d603408b5`, made by `aw commit 31dov-jij72 -- <7 paths>`):

      ```text
       agent_workflows/attention_contract.py        |  217 ++++++
       agent_workflows/config.py                    |  287 +++++++
       agent_workflows/lifecycle_policy.py          | 1062 ++++++++++++++++++++++++++
       tests/test_attention_contract.py             |   22 +-
       tests/test_lifecycle_policy.py               |  882 +++++++++++++++++++++
       tests/test_lifecycle_policy_config.py        |  224 ++++++
       tests/test_transition_authority_extension.py |  167 ++++
       7 files changed, 2859 insertions(+), 2 deletions(-)
      ```

      Only declared `scope_paths` are in that commit; this plan file is committed separately by the same verb.
    - Recovery re-validation (attempt 2, lane `aw/lane/31dov-jij72_attempt2`, base `074ea2fea`; the seven files were carried forward byte-identical from attempt-1 commit `d603408b5`, since `main` had not touched them):
      - targeted `python3 -m pytest tests/test_lifecycle_policy.py tests/test_lifecycle_policy_config.py tests/test_transition_authority_extension.py tests/test_attention_contract.py`: `111 passed in 8.79s` (exit 0).
      - mypy on the three modules: `Success: no issues found in 3 source files` (exit 0).
      - bare `python3 -m pytest`: `4736 passed, 1 skipped, 11 warnings in 128.33s (0:02:08)` (exit 0).
      - `aw attention --check`: `aw attention --check: the view is valid. 3994 items checked, 0 violations.` (exit 0).
      - `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12172,"findings":0,"evidence":["leak-scan"],"next":null}` (exit 0).
      - `git show --stat HEAD` for commit `1592af80b` (made by `aw commit 31dov-jij72 -- <7 paths>`): the same seven declared `scope_paths`, `7 files changed, 2859 insertions(+), 2 deletions(-)`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or authorized automated clear (`Status: auto-approved`). Open questions: `OQ-01` and `OQ-02` are resolved (`Status: resolved`, `Blocking: no`). Scope fence (declared `scope_paths` in `.aw/records/meta/31dov-jij72.jsonl`, inspected with `aw show 31dov-jij72`): `agent_workflows/lifecycle_policy.py`, `agent_workflows/attention_contract.py`, `agent_workflows/config.py`, `tests/test_lifecycle_policy.py`, `tests/test_lifecycle_policy_config.py`, `tests/test_transition_authority_extension.py`, `tests/test_attention_contract.py` (plus this plan); justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste actual command output for every verification claimed in `V-01` through `V-05`; never claim tests pass without running them. Commit only scoped changes with `aw commit 31dov-jij72 -- <paths>`; never push. Lifecycle ownership: under a managed runner lane, the runner owns `aw ipd begin` before execution and `aw ipd finalize` after execution (worker-role processes must not invoke `begin` or `finalize`, per `C-8`); outside a managed runner lane, run `aw ipd begin 31dov-jij72 --actor <agent/model>` before editing and finalize only through `aw ipd finalize 31dov-jij72 --actor <agent/model> --message "<summary>" --apply` after every `E-*` is `performed` and every `V-*` is `pass` (never use a raw `git mv` to `executed/`).
