---
id: 62gey-hos57
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/62gey-hos57.jsonl; use `aw show 62gey-hos57`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Move spec-to-implemented out of contract-closed policy with worker-role guard and amend spec 96neb-muh63

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Move `spec:*->implemented` from `CONTRACT_CLOSED_TRANSITIONS` to a policy-governed terminal transition under condition `C-7` in `agent_workflows/attention_contract.py` and `agent_workflows/lifecycle_policy.py` so deterministic tool-owned closeout can advance completed specifications without bypassing the single lifecycle policy predicate (backlog `24nub-wum69`). Enforce a fail-closed worker-role invariant (`AW_EXECUTION_ROLE=worker`) on `spec:*->implemented` in `agent_workflows/status_set.py` so managed worker agents still cannot self-declare specifications implemented, amend specification `96neb-muh63` to record this ownership change, and update the lifecycle-policy test suite to pin the updated contract.

```mermaid
flowchart TD
    A["Caller invokes spec -> implemented transition"] --> B{"AW_EXECUTION_ROLE == worker?"}
    B -->|Yes| C["Refuse fail-closed (worker-role C-8 invariant, no override)"]
    B -->|No| D{"Evidence resolvable and zero [Deferred] IDs?"}
    D -->|No| E["Refuse fail-closed (evidence or deferred-ID invariant)"]
    D -->|Yes| F{"lifecycle_policy evaluates C-7 and spec:*->implemented rule"}
    F -->|Deny without --policy-allow| G["Refuse policy-closed with remedy flag"]
    F -->|Allow| H["Permit transition with actor attestation"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Align transition authority and lifecycle policy for deterministic spec closeout

- [ ] E-01 Update `agent_workflows/attention_contract.py` and `agent_workflows/lifecycle_policy.py` so `spec:*->implemented` is governed by policy condition `C-7` instead of `CONTRACT_CLOSED_TRANSITIONS`.
  1. In `agent_workflows/attention_contract.py`, update `TRANSITION_AUTHORITY["spec:*->implemented"]`: set `"contract_closed": False`, keep `"evidence": True`, `"terminal": True`, `"by_human": False`, `"human_token": False`, and update the adjacent comment to explain that deterministic tool-owned closeout (backlog `24nub-wum69`) governs `spec:*->implemented` under `C-7` while managed workers (`AW_EXECUTION_ROLE=worker`) remain blocked by the C-8 worker-role invariant.
  2. In `agent_workflows/lifecycle_policy.py`, remove `"spec:*->implemented"` from `CONTRACT_CLOSED_TRANSITIONS`, leaving `("ipd:*->approved", "spec:*->approved")` as the two contract-closed human-approval transitions (`DEFAULT_CLOSED_TRANSITIONS` continues to alias `CONTRACT_CLOSED_TRANSITIONS`). Update the docstring comment on `CONTRACT_CLOSED_TRANSITIONS` to cite backlog `24nub-wum69` and the amended Section 6.4 of specification `96neb-muh63`.
  3. Preserve `agent_workflows/lifecycle_policy.py::evaluate_transition` order and behavior for `ipd:*->approved`, `spec:*->approved`, `C-7`, `spec:*->implemented` configured rules (`allow`/`deny`), and `--policy-allow`/`--policy-deny` overrides.
  - Depends on: none
  - Expected outcome: `attention_contract.TRANSITION_AUTHORITY["spec:*->implemented"]["contract_closed"]` is `False`, `lifecycle_policy.CONTRACT_CLOSED_TRANSITIONS` contains exactly `("ipd:*->approved", "spec:*->approved")`, and `evaluate_transition("spec", "implementing", "implemented", ...)` returns `PERMIT_WITH_ATTESTATION` for an automated non-worker caller under the default policy while still refusing under configured `spec:*->implemented: deny` or `C-7: deny`.
  - Execution state: pending

- [ ] E-02 Enforce a fail-closed worker-role invariant on `spec:*->implemented` in `agent_workflows/status_set.py` so managed worker lanes cannot mark specifications implemented.
  1. In `agent_workflows/status_set.py::validate_transition_allowed`, inside the `rec.record_type == "specs"` branch when `old_status != norm_status` and `norm_status == "implemented"`, check `ipd_lifecycle.worker_role_active(os.environ if env is None else env)` (threading an optional `env` parameter or reading `os.environ` consistently with `evaluate_status_policy`).
  2. When worker role is active, refuse with a clear fail-closed message naming the worker-role invariant (C-8) and stating that a managed worker lane may not mark a specification `implemented`, regardless of `--evidence` or `--policy-allow`.
  3. Verify that all three CLI spellings (`aw specs set implemented <id6>`, `aw specs set <path> --status implemented`, and `aw set implemented <id6>`) traverse `validate_transition_allowed` and return exit code 1 without modifying the specification file or its metadata log when `AW_EXECUTION_ROLE=worker` is set.
  - Depends on: E-01
  - Expected outcome: Every `aw specs set` and `aw set` spelling refuses `spec:*->implemented` fail-closed when `AW_EXECUTION_ROLE=worker` is active, even when valid `--evidence` and `--policy-allow spec:*->implemented` are passed, while coordinator and direct CLI callers without worker role are evaluated by `lifecycle_policy` under `C-7`.
  - Execution state: pending

### Task group 2: Amend specification 96neb-muh63 and update policy tests

- [ ] E-03 Amend `.aw/records/specs/implemented/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md` to document the ownership change for `spec:*->implemented`.
  1. Update Section 6.4 ("The contract-closed set") to remove the `spec:*->implemented` row from the contract-closed table, leaving `ipd:*->approved` and `spec:*->approved`, and add a note in the paragraph below the table stating that `spec:*->implemented` (like `ipd:*->executed` and `backlog:*->done`) is governed as a policy condition `C-7` transition for deterministic tool-owned closeout (backlog `24nub-wum69`), while managed workers (`AW_EXECUTION_ROLE=worker`) remain blocked by the C-8 worker-role invariant and the `--evidence` and `[Deferred]`-ID invariants remain non-overridable.
  2. Update Section 3 (spec transition summary) and Section 4.1 (`C-7` / `C-8` rows) so they agree with Section 6.4 and do not claim `spec:*->implemented` is contract-closed.
  3. Record an amendment note on `96neb-muh63` via `aw specs note 96neb-muh63 --message "..."` (keeping its `implemented` status unchanged).
  - Depends on: E-01, E-02
  - Expected outcome: Specification `96neb-muh63` internally agrees across Sections 3, 4.1, and 6.4 on `spec:*->implemented` being policy-governed under `C-7` with a C-8 worker-role invariant, and `aw specs check` reports zero findings on `96neb-muh63`.
  - Execution state: pending

- [ ] E-04 Update lifecycle-policy and transition-authority behavioral tests across `tests/test_lifecycle_policy.py`, `tests/test_lifecycle_policy_config.py`, `tests/test_lifecycle_policy_setters.py`, and `tests/test_transition_authority_extension.py`.
  1. In `tests/test_lifecycle_policy.py`: update `ContractClosedOverrideTests` (`test_every_6_4_pair_refuses_every_loosening_path` and `test_contract_closed_beats_config_error`) to test the two remaining contract-closed pairs (`ipd:*->approved` and `spec:*->approved`), and add a behavioral test proving `spec:implementing->implemented` is permitted for an automated non-worker caller under the default policy, refused policy-closed under `spec:*->implemented: deny` or `C-7: deny`, and re-opened by `--policy-allow spec:implementing->implemented` or `--policy-allow C-7`.
  2. In `tests/test_lifecycle_policy_config.py`: update `test_contract_closed_allow_is_an_error_from_any_source` so `spec:*->implemented` and `spec:implementing->implemented` are accepted as valid configurable transition rules (matching `ipd:*->executed` and `backlog:*->done`), while `ipd:*->approved` and `spec:*->approved` remain rejected as `contract-closed`.
  3. In `tests/test_lifecycle_policy_setters.py`: update `test_worker_spec_implemented_is_contract_closed` (or rename clearly while preserving coverage) so it asserts that `AW_EXECUTION_ROLE=worker` still refuses `aw specs set implemented` and `aw specs set --status implemented` fail-closed (exit 1, spec stays `implementing`) even with `--policy-allow spec:*->implemented` and valid `--evidence`, and add a test proving an automated non-worker caller (`--actor "aw driver run step=spec-close"`) succeeds under default policy and refuses policy-closed when `lifecycle_automation_policy` sets `spec:*->implemented: deny` or `C-7: deny`.
  4. In `tests/test_transition_authority_extension.py`: update the `spec:*->implemented` assertions to verify `contract_closed is False`, `evidence is True`, `terminal is True`, and `closed == set(lp.CONTRACT_CLOSED_TRANSITIONS)`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All four test modules pass, `python3 -m mypy agent_workflows` passes, and bare `python3 -m pytest` shows zero regressions.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Run tests bare with `python3 -m pytest` (never pass `-n0`, extra `-q`, or `-p no:randomly`). Use `-o addopts=""` only for narrowed single-file runs.
- Tests must verify observable behavior, exit codes, and side effects; never inspect source code via `ast`, `inspect`, regex, or line counting (`GEMINI.md` rule 6).
- Commit through `aw commit 62gey-hos57 -- <paths>`; never use raw `git commit` and never push.
- `agent_workflows/lifecycle_policy.py` must import only stdlib plus `attention_contract`, `config`, and `ipd_schema` (no `runner_shared`, `status_set`, or `ipd_lifecycle`).
- Cite code by repository-relative path and symbol, never bare line numbers.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | `lifecycle_policy.CONTRACT_CLOSED_TRANSITIONS` and `attention_contract.TRANSITION_AUTHORITY["spec:*->implemented"]` currently mark `spec:*->implemented` as `contract_closed: True`. | `agent_workflows/lifecycle_policy.py::CONTRACT_CLOSED_TRANSITIONS`, `agent_workflows/attention_contract.py::TRANSITION_AUTHORITY` | Any automated closeout site registered in `AUTOMATED_TRANSITION_INVENTORY` would fail `test_no_live_inventory_site_performs_a_contract_closed_transition` and be refused at runtime unless `spec:*->implemented` moves to `C-7` policy governance. |
| F-02 | `tests/test_lifecycle_policy_setters.py::ContractClosedPairsRefuseAutomatedActors::test_worker_spec_implemented_is_contract_closed` relies on `AW_EXECUTION_ROLE=worker` to block a managed agent from calling `aw specs set implemented`. | `tests/test_lifecycle_policy_setters.py` | Moving `spec:*->implemented` out of `CONTRACT_CLOSED_TRANSITIONS` without adding a C-8 worker-role invariant in `status_set.validate_transition_allowed` would allow managed LLM workers to self-certify specs as implemented. |
| F-03 | `status_set.run_set_command` is the single dispatch target for `aw specs set implemented`, `aw specs set --status implemented`, and `aw set implemented`. | `agent_workflows/specs.py::run_set`, `agent_workflows/status_set.py::validate_transition_allowed` | Placing the worker-role check inside `status_set.validate_transition_allowed` covers every spec-setter spelling in one choke point. |

## Proposed changes (ordered, validatable)

1. Update `TRANSITION_AUTHORITY["spec:*->implemented"]` in `agent_workflows/attention_contract.py` (`contract_closed: False`) and remove `"spec:*->implemented"` from `CONTRACT_CLOSED_TRANSITIONS` in `agent_workflows/lifecycle_policy.py` (E-01).
2. Add the fail-closed `AW_EXECUTION_ROLE=worker` guard on `spec:*->implemented` in `agent_workflows/status_set.py::validate_transition_allowed` (E-02).
3. Amend specification `96neb-muh63` Sections 3, 4.1, and 6.4 and record an amendment note via `aw specs note` (E-03).
4. Update the four policy/authority test files and add behavioral coverage for worker-role refusal and `C-7` policy control on `spec:*->implemented` (E-04).

## Deferred / out of scope (with reason)

- Implementing `agent_workflows/autoclose.py` and registering its `AUTOMATED_TRANSITION_INVENTORY` sites is owned by Set `autoclose` Order 02 (`17kad-cid50`).
  - Carrier: 17kad-cid50
- Wiring deterministic auto-closeout into direct `aw ipd` lifecycle commands is owned by Set `autoclose` Order 03 (`24miw-ken50`).
  - Carrier: 24miw-ken50
- Wiring deterministic auto-closeout into managed runners and updating `AGENTS.md` and end-user documentation is owned by Set `autoclose` Order 04 (`35qif-yar39`).
  - Carrier: 35qif-yar39

## Scope check

- Over-scope: none. Every listed file directly owns `spec:*->implemented` policy authority, worker-role enforcement, the governing policy spec, or tests pinning that authority.
- Under-scope: none for policy alignment. `agent_workflows/config.py::read_lifecycle_automation_policy` reads `authority.get("contract_closed")` dynamically from `attention_contract.transition_authority_for`, so it requires no edit.

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_lifecycle_policy.py tests/test_lifecycle_policy_config.py tests/test_lifecycle_policy_setters.py tests/test_transition_authority_extension.py tests/test_specs_evidence_gate_parity.py tests/test_specs_set_gate_parity.py`
- Type check: `python3 -m mypy agent_workflows`
- Full suite: bare `python3 -m pytest`
- Repo check: `aw check`

## Spec / documentation sync

- Amends `.aw/records/specs/implemented/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md` Sections 3, 4.1, and 6.4 in E-03.
- Updates to `agent_workflows/engine.py`, `AGENTS.md`, `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, and `.aw/records/specs/README.md` are deferred to child `35qif-yar39` so user-facing docs reflect the completed feature only once all hooks ship.

## Open questions

### OQ-01: How should deterministic tool-owned `spec:*->implemented` closeout reconcile with `spec 96neb-muh63` Section 6.4 (`CONTRACT_CLOSED_TRANSITIONS`)?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved from backlog `24nub-wum69` (Expected Outcome items 2 and 4) and `spec 96neb-muh63` Criteria 1 and 4. Backlog `24nub-wum69` requires deterministic tool-owned `implementing -> implemented` closeout and explicitly directs updating ownership rules to align with deterministic tool-owned closeout. Specification `96neb-muh63` forbids bypassing `lifecycle_policy.evaluate_transition` or registering a live `AUTOMATED_TRANSITION_INVENTORY` site on a contract-closed transition (`test_no_live_inventory_site_performs_a_contract_closed_transition`). Moving `spec:*->implemented` out of `CONTRACT_CLOSED_TRANSITIONS` to `C-7` policy governance (matching `ipd:*->executed` and `backlog:*->done`) while enforcing a fail-closed C-8 worker-role invariant (`AW_EXECUTION_ROLE=worker`) in `status_set.validate_transition_allowed` satisfies both contracts: deterministic `aw` closeout works under maintainer-configurable `C-7` policy, and managed LLM workers remain barred from self-declaring specifications implemented.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/attention_contract.py agent_workflows/lifecycle_policy.py` and pytest output for `tests/test_lifecycle_policy.py` and `tests/test_transition_authority_extension.py` confirming `CONTRACT_CLOSED_TRANSITIONS == ("ipd:*->approved", "spec:*->approved")` and `spec:implementing->implemented` is governed by `C-7`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `git diff -- agent_workflows/status_set.py` and pytest output from `tests/test_lifecycle_policy_setters.py` demonstrating that `AW_EXECUTION_ROLE=worker` refuses `aw specs set implemented` and `aw specs set --status implemented` with exit 1 even with valid `--evidence` and `--policy-allow spec:*->implemented`, while a non-worker automated caller follows `C-7` policy.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `git diff -- .aw/records/specs/implemented/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md`, `aw show 96neb-muh63 --history` tail showing the amendment note, and `aw specs check` output showing zero findings on `96neb-muh63`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste passing output of the targeted pytest command, `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, and `aw check` exit code 0.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan must be reviewed and approved before execution. After all `E-*` items are `performed` and all `V-*` items are `pass` with pasted evidence, commit through `aw commit 62gey-hos57 -- <paths>` and finalize via `aw ipd finalize 62gey-hos57`.
