---
id: 62gey-hos57
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/62gey-hos57.jsonl; use `aw show 62gey-hos57`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Move spec-to-implemented out of contract-closed policy with worker-role guard and amend spec 96neb-muh63

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Move `spec:*->implemented` from `agent_workflows/lifecycle_policy.py::CONTRACT_CLOSED_TRANSITIONS` to a policy-governed terminal transition under policy condition `C-7` (automated terminal-status writes) in `agent_workflows/attention_contract.py::TRANSITION_AUTHORITY` and `agent_workflows/lifecycle_policy.py::CONTRACT_CLOSED_TRANSITIONS` so deterministic tool-owned closeout can advance completed specifications without bypassing the single lifecycle policy predicate (backlog `24nub-wum69`). Enforce a fail-closed worker-role invariant (`AW_EXECUTION_ROLE=worker`, invariant `C-8`) on `spec:*->implemented` in `agent_workflows/status_set.py::validate_transition_allowed` and `agent_workflows/status_set.py::_prepare_status_change` so managed worker lanes still cannot self-declare specifications implemented, amend specification `96neb-muh63` to record this ownership change, and update the lifecycle-policy test suite to verify the updated contract.

```mermaid
flowchart TD
    A["Caller invokes spec -> implemented transition"] --> L{"Transition legal per SPEC_TRANSITIONS (implementing -> implemented)?"}
    L -->|No| LR["Refuse fail-closed (illegal spec transition)"]
    L -->|Yes| B{"AW_EXECUTION_ROLE == worker?"}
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

- [x] E-01 Update `agent_workflows/attention_contract.py` and `agent_workflows/lifecycle_policy.py` so `spec:*->implemented` is governed by policy condition `C-7` instead of `CONTRACT_CLOSED_TRANSITIONS`.
  1. In `agent_workflows/attention_contract.py::TRANSITION_AUTHORITY`, update the `"spec:*->implemented"` entry: set `"contract_closed": False`, keep `"evidence": True`, `"terminal": True`, `"by_human": False`, and `"human_token": False`, and update the adjacent comment to explain that deterministic tool-owned closeout (backlog `24nub-wum69`) governs `spec:*->implemented` under condition `C-7` while managed workers (`AW_EXECUTION_ROLE=worker`) remain blocked by the `C-8` worker-role invariant.
  2. In `agent_workflows/lifecycle_policy.py::CONTRACT_CLOSED_TRANSITIONS`, remove `"spec:*->implemented"`, leaving `("ipd:*->approved", "spec:*->approved")` as the two contract-closed human-approval transitions (`agent_workflows/lifecycle_policy.py::DEFAULT_CLOSED_TRANSITIONS` continues to alias `CONTRACT_CLOSED_TRANSITIONS`). Update the docstring comment on `CONTRACT_CLOSED_TRANSITIONS` to cite backlog `24nub-wum69` and the amended Section 6.4 of specification `96neb-muh63`.
  3. Preserve `agent_workflows/lifecycle_policy.py::evaluate_transition` order and behavior for `ipd:*->approved`, `spec:*->approved`, `C-7`, configured `spec:*->implemented` rules (`allow` or `deny`), and `--policy-allow` / `--policy-deny` overrides.
  - Depends on: none
  - Expected outcome: `agent_workflows/attention_contract.py::TRANSITION_AUTHORITY["spec:*->implemented"]["contract_closed"]` is `False`, `agent_workflows/lifecycle_policy.py::CONTRACT_CLOSED_TRANSITIONS` contains exactly `("ipd:*->approved", "spec:*->approved")`, and `agent_workflows/lifecycle_policy.py::evaluate_transition("spec", "implementing", "implemented", ...)` returns `PERMIT_WITH_ATTESTATION` for an automated non-worker caller under the default policy while still refusing under configured `spec:*->implemented: deny` or `C-7: deny`.
  - Execution state: performed

- [x] E-02 Enforce a fail-closed worker-role invariant (`C-8`) on `spec:*->implemented` in `agent_workflows/status_set.py` across both the CLI pre-flight gate and the direct-mutation backstop so managed worker lanes cannot mark specifications implemented.
  1. Add a shared helper in `agent_workflows/status_set.py` (for example `_spec_implemented_worker_refusal(rec, norm_status, *, env=None)`) that returns a clear fail-closed refusal message naming the worker-role invariant (`C-8`, `AW_EXECUTION_ROLE=worker`) and stating that a managed worker lane may not mark a specification `implemented` regardless of `--evidence` or `--policy-allow`, whenever `rec.record_type == "specs"`, `norm_status == "implemented"`, and `agent_workflows/ipd_lifecycle.py::worker_role_active(os.environ if env is None else env)` is `True`; return `None` otherwise.
  2. Add an optional keyword-only `env: Mapping[str, str] | None = None` parameter to `agent_workflows/status_set.py::validate_transition_allowed` (defaulting to `None` for full backward compatibility and forwarding `env=env` to `agent_workflows/status_set.py::evaluate_status_policy`). Inside the `rec.record_type == "specs"` branch when `old_status and old_status != norm_status`, immediately after `ac.transition_allowed(old_status, norm_status)` and before the `--evidence` and `[Deferred]`-ID checks, invoke the worker-role helper and return `(False, reason)` when it refuses.
  3. Call the same worker-role helper in `agent_workflows/status_set.py::_prepare_status_change` (the fail-closed backstop for direct callers of `agent_workflows/status_set.py::apply_status_change` that skip `validate_transition_allowed`), guarded by `not is_same_status`, raising `ValueError(reason)` when it refuses (preserving no-op same-status notes on an already-`implemented` spec).
  4. Verify that all three command-line interface (CLI) spellings (`aw specs set implemented <id6>`, `aw specs set <path> --status implemented`, and `aw set implemented <id6>`) traverse `validate_transition_allowed` and exit `1` without modifying the specification file or its metadata log when `AW_EXECUTION_ROLE=worker` is set, and that direct `apply_status_change` raises `ValueError` under the same role.
  - Depends on: E-01
  - Expected outcome: Every `aw specs set` and `aw set` spelling refuses `spec:*->implemented` fail-closed (exit `1`, no file or metadata-log write) when `AW_EXECUTION_ROLE=worker` is active, even when valid `--evidence` and `--policy-allow spec:*->implemented` are passed; direct `status_set.apply_status_change` refuses with `ValueError` under `AW_EXECUTION_ROLE=worker`; and coordinator or direct CLI callers without worker role are evaluated by `lifecycle_policy` under `C-7`.
  - Execution state: performed

### Task group 2: Amend specification 96neb-muh63 and update policy tests

- [x] E-03 Amend `.aw/records/specs/implemented/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md` and log an amendment note in `.aw/records/meta/96neb-muh63.jsonl` to document the ownership change for `spec:*->implemented`.
  1. Update Section 6.4 (`#6.4 The contract-closed set`): remove the `/ ->implemented` reference in the paragraph above the table so it cites `->approved`, remove the `spec:*->implemented` row from the contract-closed table leaving `ipd:*->approved` and `spec:*->approved`, and update the paragraph below the table to state that `spec:*->implemented` (alongside `ipd:*->executed` and `backlog:*->done`) is governed as a policy condition `C-7` transition for deterministic tool-owned closeout (backlog `24nub-wum69`), while managed workers (`AW_EXECUTION_ROLE=worker`) remain blocked by the `C-8` worker-role invariant and the `--evidence` and `[Deferred]`-ID invariants remain non-overridable.
  2. Update Section 4.1 (`#4.1 The classification`) `C-7` and `C-8` rows so `C-7` notes deterministic spec closeout alongside `3.3, 3.4, 3.6` (keeping "the two transitions" in Section 6.4) and `C-8` names `status_set` (`spec:*->implemented` worker-role refusal) alongside `begin`, `finalize`, and `retire_orchestrator`; add a brief post-amendment status note under Section 3.7 (`#3.7 The spec status setter, on TWO forked surfaces`) preserving the HEAD `2c316ef0` snapshot while recording that `spec:*->implemented` is now governed under `C-7` plus the `C-8` worker-role invariant.
  3. Record an amendment note on `96neb-muh63` via `aw specs note 96neb-muh63 --message "..."` (which appends a `note` event to `.aw/records/meta/96neb-muh63.jsonl` while keeping `implemented` status unchanged) and include `.aw/records/meta/96neb-muh63.jsonl` in the task commit.
  - Depends on: E-01, E-02
  - Expected outcome: Specification `96neb-muh63` internally agrees across Sections 3.7, 4.1, and 6.4 on `spec:*->implemented` being policy-governed under `C-7` with a `C-8` worker-role invariant, `.aw/records/meta/96neb-muh63.jsonl` carries the amendment note, and `aw specs check 96neb-muh63` reports zero findings.
  - Execution state: performed

- [x] E-04 Update lifecycle-policy and transition-authority behavioral tests across `tests/test_lifecycle_policy.py`, `tests/test_lifecycle_policy_config.py`, `tests/test_lifecycle_policy_setters.py`, and `tests/test_transition_authority_extension.py` (method names below are non-binding pointers to existing test locations).
  1. In `tests/test_lifecycle_policy.py`:
     - In `ContractClosedOverrideTests` (`test_every_6_4_pair_refuses_every_loosening_path`), replace `"spec:*->implemented": "allow"` in the `config-allow` case with `"spec:*->approved": "allow"` so the test exercises the two remaining contract-closed pairs (`ipd:*->approved` and `spec:*->approved`).
     - In `ContractClosedOverrideTests::test_contract_closed_beats_config_error`, switch the probe pair from `("spec", "approved", "implemented")` to a remaining contract-closed pair (`"spec", "reviewed", "approved"`).
     - In `DefaultClosesContractClosedTests::test_human_may_still_perform_contract_closed_transitions`, cover both remaining contract-closed pairs (`ipd:reviewed->approved` and `spec:reviewed->approved`).
     - Add a behavioral test proving `spec:implementing->implemented` is permitted (`PERMIT_WITH_ATTESTATION`) for an automated non-worker caller under the default policy, refused `policy-closed` under `spec:*->implemented: deny` or `C-7: deny`, and re-opened by `--policy-allow spec:implementing->implemented` or `--policy-allow C-7`.
  2. In `tests/test_lifecycle_policy_config.py`: update `test_contract_closed_allow_is_an_error_from_any_source` so `spec:*->implemented` and `spec:implementing->implemented` are accepted as valid configurable transition rules (matching `ipd:*->executed` and `backlog:*->done`), while `ipd:*->approved`, `ipd:reviewed->approved`, `ipd:to-review->approved`, `spec:*->approved`, and `spec:reviewed->approved` remain rejected as `contract-closed`.
  3. In `tests/test_lifecycle_policy_setters.py`:
     - Update `ContractClosedPairsRefuseAutomatedActors` docstring (listing `ipd:*->approved` and `spec:*->approved`) and update `test_worker_spec_implemented_is_contract_closed` (or rename clearly while preserving coverage) so it asserts that `AW_EXECUTION_ROLE=worker` refuses all three CLI spellings (`aw specs set implemented <id6>`, `aw specs set <id6> --status implemented`, and `aw set implemented <id6>`) fail-closed (exit `1`, naming the `C-8` worker-role invariant, spec stays `implementing`) even with `--policy-allow spec:*->implemented` and valid `--evidence`, AND asserts that direct `status_set.apply_status_change` raises `ValueError` under `AW_EXECUTION_ROLE=worker`.
     - Add a behavioral test driving `aw set implemented <id6> --yes --actor "aw driver run step=spec-close" --evidence <executed-ipd>` (using `aw set`, because `aw specs set` does not expose `--actor`) in coordinator role (`support.declare_execution_role(self)`) proving an automated non-worker caller succeeds under the default policy, refuses `policy-closed` when `lifecycle_automation_policy` sets `spec:*->implemented: deny` or `C-7: deny`, and succeeds when opened with `--policy-allow spec:implementing->implemented` or `--policy-allow C-7`.
  4. In `tests/test_transition_authority_extension.py`: update `PairLookupTests::test_spec_lookup_layers_legacy_then_pair` to assert `contract_closed is False`, `evidence is True`, and `terminal is True` for `spec:implementing->implemented`, while preserving `closed == set(lp.CONTRACT_CLOSED_TRANSITIONS)`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All four test modules plus the spec-setter parity suites pass, `python3 -m mypy agent_workflows` passes, bare `python3 -m pytest` passes with zero regressions, and scoped `aw check plans 62gey-hos57`, `aw specs check 96neb-muh63`, and `aw sanitize --agent` exit `0`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Run tests bare with `python3 -m pytest` (never pass `-n0`, extra `-q`, or `-p no:randomly`). Use `-o addopts=""` only for narrowed single-file runs.
- Tests must verify observable behavior, exit codes, and side effects; never inspect source code via `ast`, `inspect`, regex, or line counting (`GEMINI.md` rule 6).
- Commit through `aw commit 62gey-hos57 -- <paths>`; never use raw `git commit` and never push.
- `agent_workflows/lifecycle_policy.py` must import only stdlib plus `attention_contract`, `config`, and `ipd_schema` (no `runner_shared`, `status_set`, or `ipd_lifecycle`).
- `aw specs set` does not accept `--actor`; automated non-worker CLI calls that pass `--actor` use `aw set`.
- `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed` implicitly allows only the finalized plan's own metadata log (`.aw/records/meta/62gey-hos57.jsonl`); `.aw/records/meta/96neb-muh63.jsonl` must be declared in `scope_paths` and committed alongside the spec amendment.
- Cite code by repository-relative path and symbol, never bare line numbers.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | `agent_workflows/lifecycle_policy.py::CONTRACT_CLOSED_TRANSITIONS` and `agent_workflows/attention_contract.py::TRANSITION_AUTHORITY["spec:*->implemented"]` currently mark `spec:*->implemented` as `contract_closed: True`. | `agent_workflows/lifecycle_policy.py::CONTRACT_CLOSED_TRANSITIONS`, `agent_workflows/attention_contract.py::TRANSITION_AUTHORITY` | Any automated closeout site registered in `AUTOMATED_TRANSITION_INVENTORY` would fail `tests/test_lifecycle_policy.py::InventoryTests.test_no_live_inventory_site_performs_a_contract_closed_transition` and be refused at runtime unless `spec:*->implemented` moves to `C-7` policy governance. |
| F-02 | `tests/test_lifecycle_policy_setters.py::ContractClosedPairsRefuseAutomatedActors.test_worker_spec_implemented_is_contract_closed` relies on `AW_EXECUTION_ROLE=worker` to block a managed agent from calling `aw specs set implemented`, and `agent_workflows/status_set.py::_prepare_status_change` re-evaluates `evaluate_status_policy` as a fail-closed backstop for direct `apply_status_change` callers. | `tests/test_lifecycle_policy_setters.py`, `agent_workflows/status_set.py::_prepare_status_change` | Moving `spec:*->implemented` out of `CONTRACT_CLOSED_TRANSITIONS` without adding a `C-8` worker-role invariant in both `status_set.validate_transition_allowed` and `status_set._prepare_status_change` would allow managed LLM workers to self-certify specs as implemented via CLI or direct `apply_status_change`. |
| F-03 | `agent_workflows/status_set.py::run_set_command` is the single dispatch target for `aw specs set implemented`, `aw specs set --status implemented`, and `aw set implemented`; `aw specs set` does not expose `--actor`, whereas `aw set` does. | `agent_workflows/specs.py::run_set`, `agent_workflows/status_set.py::validate_transition_allowed`, `aw specs set --help`, `aw set --help` | Placing the worker-role check inside `status_set.validate_transition_allowed` (with a matching backstop in `_prepare_status_change`) covers every spec-setter spelling and direct call, and automated non-worker CLI tests passing `--actor` must invoke `aw set implemented`. |
| F-04 | `agent_workflows/specs.py::run_note` writes note events to `.aw/records/meta/96neb-muh63.jsonl`, and `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed` excludes other artifacts' metadata logs from implicit scope allowances. | `agent_workflows/specs.py::run_note`, `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed` | `.aw/records/meta/96neb-muh63.jsonl` must be declared in `scope_paths` and committed with `E-03` so `aw ipd finalize` reconciles cleanly with zero out-of-scope paths. |

## Proposed changes (ordered, validatable)

1. Update `agent_workflows/attention_contract.py::TRANSITION_AUTHORITY["spec:*->implemented"]` (`contract_closed: False`) and remove `"spec:*->implemented"` from `agent_workflows/lifecycle_policy.py::CONTRACT_CLOSED_TRANSITIONS` (E-01).
2. Add the fail-closed `AW_EXECUTION_ROLE=worker` (`C-8`) guard on `spec:*->implemented` via a shared helper called in both `agent_workflows/status_set.py::validate_transition_allowed` and `agent_workflows/status_set.py::_prepare_status_change` (E-02).
3. Amend specification `96neb-muh63` Sections 3.7, 4.1, and 6.4 and record an amendment note via `aw specs note 96neb-muh63` in `.aw/records/meta/96neb-muh63.jsonl` (E-03).
4. Update the four policy and authority test files and add behavioral coverage for worker-role refusal across all three CLI spellings plus direct `apply_status_change`, and `C-7` policy control for automated non-worker callers via `aw set implemented --actor ...` (E-04).

## Deferred / out of scope (with reason)

- Implementing `agent_workflows/autoclose.py` and registering its `AUTOMATED_TRANSITION_INVENTORY` sites is owned by Set `autoclose` Order 02 (`17kad-cid50`).
  - Carrier: 17kad-cid50
- Wiring deterministic auto-closeout into direct `aw ipd` lifecycle commands is owned by Set `autoclose` Order 03 (`24miw-ken50`).
  - Carrier: 24miw-ken50
- Wiring deterministic auto-closeout into managed runners and updating `AGENTS.md` and end-user documentation is owned by Set `autoclose` Order 04 (`35qif-yar39`).
  - Carrier: 35qif-yar39

## Scope check

- Over-scope: none. Every listed file directly owns `spec:*->implemented` policy authority, worker-role enforcement, the governing policy spec (and its companion metadata log for `aw specs note`), or tests pinning that authority.
- Under-scope: none for policy alignment. `agent_workflows/config.py::read_lifecycle_automation_policy` reads `authority.get("contract_closed")` dynamically from `agent_workflows/attention_contract.py::transition_authority_for`, so it requires no edit.

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_lifecycle_policy.py tests/test_lifecycle_policy_config.py tests/test_lifecycle_policy_setters.py tests/test_transition_authority_extension.py tests/test_specs_evidence_gate_parity.py tests/test_specs_set_gate_parity.py`
- Type check: `python3 -m mypy agent_workflows`
- Full suite: bare `python3 -m pytest`
- Scoped repo and spec checks (aligned with orchestrator `43nas-taz50`): `aw check plans 62gey-hos57`, `aw specs check 96neb-muh63`, and `aw sanitize --agent`

## Spec / documentation sync

- Amends `.aw/records/specs/implemented/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md` Sections 3.7, 4.1, and 6.4 and appends an amendment note in `.aw/records/meta/96neb-muh63.jsonl` in E-03.
- Updates to `agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, and `.aw/records/specs/README.md` are deferred to child `35qif-yar39` so user-facing docs reflect the completed feature only once all hooks ship.

## Open questions

### OQ-01: How should deterministic tool-owned `spec:*->implemented` closeout reconcile with `spec 96neb-muh63` Section 6.4 (`CONTRACT_CLOSED_TRANSITIONS`)?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved from backlog `24nub-wum69` (Expected Outcome items 2 and 4) and `spec 96neb-muh63` Criteria 1 and 4. Backlog `24nub-wum69` requires deterministic tool-owned `implementing -> implemented` closeout and explicitly directs updating ownership rules to align with deterministic tool-owned closeout. Specification `96neb-muh63` forbids bypassing `lifecycle_policy.evaluate_transition` or registering a live `AUTOMATED_TRANSITION_INVENTORY` site on a contract-closed transition (`test_no_live_inventory_site_performs_a_contract_closed_transition`). Moving `spec:*->implemented` out of `CONTRACT_CLOSED_TRANSITIONS` to `C-7` policy governance (matching `ipd:*->executed` and `backlog:*->done`) while enforcing a fail-closed C-8 worker-role invariant (`AW_EXECUTION_ROLE=worker`) in `status_set.validate_transition_allowed` and `status_set._prepare_status_change` satisfies both contracts: deterministic `aw` closeout works under maintainer-configurable `C-7` policy, and managed LLM workers remain barred from self-declaring specifications implemented.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/attention_contract.py agent_workflows/lifecycle_policy.py` and re-derived execution-time pytest output for `tests/test_lifecycle_policy.py` and `tests/test_transition_authority_extension.py` confirming `CONTRACT_CLOSED_TRANSITIONS == ("ipd:*->approved", "spec:*->approved")`, `TRANSITION_AUTHORITY["spec:*->implemented"]["contract_closed"] is False`, and `spec:implementing->implemented` is permitted under default `C-7` policy and refused policy-closed under `spec:*->implemented: deny` or `C-7: deny`.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/attention_contract.py b/agent_workflows/attention_contract.py
    index 5d86ab77d..5e461cd21 100644
    --- a/agent_workflows/attention_contract.py
    +++ b/agent_workflows/attention_contract.py
    @@ -672,14 +672,17 @@ TRANSITION_AUTHORITY: Dict[str, Dict[str, object]] = {
             "contract_closed": True,
             "automated_sibling_status": None,
         },
    -    # An agent may not set `implemented` (Section 6.4 row 3).
    +    # Deterministic tool-owned spec closeout (backlog 24nub-wum69; spec 96neb-muh63 Section 6.4
    +    # amendment): governed by policy condition C-7 (not contract-closed), while managed worker
    +    # lanes (AW_EXECUTION_ROLE=worker) remain blocked fail-closed by the C-8 worker-role invariant
    +    # in status_set, and the --evidence and [Deferred]-ID invariants remain non-overridable.
         "spec:*->implemented": {
             "who": "executor",
             "by_human": False,
             "human_token": False,
             "evidence": True,
             "terminal": True,
    -        "contract_closed": True,
    +        "contract_closed": False,
             "automated_sibling_status": None,
         },
         # Automated backlog close (Sections 3.4, 3.5, 3.10 A-5): POLICY (C-7) plus the C-6 `->done` invariant.
    diff --git a/agent_workflows/lifecycle_policy.py b/agent_workflows/lifecycle_policy.py
    index 32201a7c7..c2877bbd2 100644
    --- a/agent_workflows/lifecycle_policy.py
    +++ b/agent_workflows/lifecycle_policy.py
    @@ -88,12 +88,13 @@ DENY = "deny"
     # Transition sets (spec Sections 6.4 and 6.5)
     # --------------------------------------------------------------------------------------

    -#: The CLOSED contract-closed enumeration of Section 6.4. Adding a row is a spec amendment. Each row is
    -#: a wildcard-source key, evaluated against every legal source for its type.
    +#: The CLOSED contract-closed enumeration of amended Section 6.4 of specification ``96neb-muh63``
    +#: (backlog ``24nub-wum69`` moved ``spec:*->implemented`` to policy condition ``C-7`` with a
    +#: fail-closed ``C-8`` worker-role invariant in ``status_set``). Adding a row is a spec amendment.
    +#: Each row is a wildcard-source key, evaluated against every legal source for its type.
     CONTRACT_CLOSED_TRANSITIONS: Tuple[str, ...] = (
         "ipd:*->approved",
         "spec:*->approved",
    -    "spec:*->implemented",
     )
    ```
    ```text
    $ python3 -m pytest -o addopts="" tests/test_lifecycle_policy.py tests/test_transition_authority_extension.py
    Using --randomly-seed=2972557347
    collected 66 items
    tests/test_transition_authority_extension.py ............                [ 18%]
    tests/test_lifecycle_policy.py ......................................... [ 80%]
    .............                                                            [100%]
    ============================== 66 passed in 0.60s ==============================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff -- agent_workflows/status_set.py` and re-derived execution-time pytest output from `tests/test_lifecycle_policy_setters.py` demonstrating that `AW_EXECUTION_ROLE=worker` refuses all three CLI spellings (`aw specs set implemented`, `aw specs set --status implemented`, and `aw set implemented`) with exit `1` and refuses direct `status_set.apply_status_change` with `ValueError` even with valid `--evidence` and `--policy-allow spec:*->implemented`, while an automated non-worker caller (`aw set implemented ... --actor "aw driver run step=spec-close"`) follows `C-7` and `spec:*->implemented` policy rules.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/status_set.py b/agent_workflows/status_set.py
    index fe703f0c4..e355cf340 100644
    --- a/agent_workflows/status_set.py
    +++ b/agent_workflows/status_set.py
    @@ -1563,11 +1563,41 @@ def format_policy_refusal(verdict: Any) -> str:
         return text


    +def _spec_implemented_worker_refusal(
    +    rec: ArtifactRecord,
    +    norm_status: str,
    +    *,
    +    env: Mapping[str, str] | None = None,
    +) -> str | None:
    +    """Return a fail-closed refusal when a managed worker lane attempts ``spec:*->implemented``.
    +
    +    Invariant C-8 (spec ``96neb-muh63`` Sections 4.1 and 6.4; backlog ``24nub-wum69``): a managed
    +    worker lane (``AW_EXECUTION_ROLE=worker``) must not self-declare a specification implemented,
    +    regardless of ``--evidence`` or ``--policy-allow``.
    +    """
    +    if rec.record_type != "specs" or norm_status.strip().lower() != "implemented":
    +        return None
    +    import os as _os
    +
    +    from agent_workflows import ipd_lifecycle as _life
    +
    +    if not _life.worker_role_active(_os.environ if env is None else env):
    +        return None
    +    return (
    +        "refusing spec -> implemented under worker-role invariant C-8 "
    +        "(AW_EXECUTION_ROLE=worker): a managed worker lane may not mark a specification "
    +        "implemented regardless of --evidence or --policy-allow; deterministic tool-owned "
    +        "closeout or a non-worker caller owns this transition"
    +    )
    +
    +
     def validate_transition_allowed(
         rec: ArtifactRecord,
         target_status: str,
         args: argparse.Namespace,
         repo_root: Path | None = None,
    +    *,
    +    env: Mapping[str, str] | None = None,
     ) -> tuple[bool, str | None]:
         """Validate that the target status is valid and permitted for the record.

    @@ -1693,6 +1723,11 @@ def validate_transition_allowed(
             if old_status and old_status != norm_status:
                 if not ac.transition_allowed(old_status, norm_status):
                     return False, f"Illegal spec transition {old_status} -> {norm_status}"
    +            worker_refusal = _spec_implemented_worker_refusal(
    +                rec, norm_status, env=env
    +            )
    +            if worker_refusal is not None:
    +                return False, worker_refusal
                 auth = ac.TRANSITION_AUTHORITY.get(f"->{norm_status}", {})
                 if (auth.get("by_human") or auth.get("human_token")) and not getattr(
                     args, "by_human", False
    @@ -1961,7 +1996,7 @@ def validate_transition_allowed(
         # Consulted LAST, after every shipped gate above has had its say, so an existing refusal keeps its
         # own wording and the policy only adds closures. Refused here, in the shared pre-flight, so a batch
         # containing one refused record writes none of them.
    -    _verdict = evaluate_status_policy(rec, target_status, args, repo_root)
    +    _verdict = evaluate_status_policy(rec, target_status, args, repo_root, env=env)
         if _verdict is not None and not _verdict.permitted:
             return False, format_policy_refusal(_verdict)

    @@ -2680,6 +2715,11 @@ def _prepare_status_change(
             else:
                 message = f"{default_message} (override: {_sentinel_override})"

    +    if not is_same_status:
    +        _worker_spec_refusal = _spec_implemented_worker_refusal(rec, norm_status)
    +        if _worker_spec_refusal is not None:
    +            raise ValueError(_worker_spec_refusal)
    +
         # lifepol `73gon-zom99` E-02 step 3: the policy verdict, re-evaluated here as the fail-closed
    ```
    ```text
    $ python3 -m pytest -o addopts="" tests/test_lifecycle_policy_setters.py
    Using --randomly-seed=1791185672
    collected 32 items
    tests/test_lifecycle_policy_setters.py ................................  [100%]
    ============================== 32 passed in 3.82s ==============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `git diff -- .aw/records/specs/implemented/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md`, the tail of `aw show 96neb-muh63 --history` showing the amendment note in `.aw/records/meta/96neb-muh63.jsonl`, and passing output of `aw specs check 96neb-muh63` showing zero findings.
  - Observed evidence:
    ```diff
    diff --git a/.aw/records/specs/implemented/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md b/.aw/records/specs/implemented/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md
    index 7da5b2773..0193f08a4 100644
    --- a/.aw/records/specs/implemented/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md
    +++ b/.aw/records/specs/implemented/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md
    @@ -243,6 +243,13 @@ transition-performing call and not only the decision.
     NOTE THIS SETTER IS ALSO WHERE THE `draft` -> `to-review` PROMOTION WOULD HAPPEN if the runner's draft
     admission gate ever performed one; Section 4.4 records that it currently does not.

    +POST-AMENDMENT STATUS (plan `62gey-hos57`, backlog `24nub-wum69`): the table above preserves the HEAD
    +`2c316ef0` snapshot. Both spec-setting CLI spellings now delegate to `status_set.run_set_command`, and
    +`spec:*->implemented` is governed under policy condition `C-7` (Section 6.4) while managed worker
    +lanes (`AW_EXECUTION_ROLE=worker`) remain blocked fail-closed by the `C-8` worker-role invariant in
    +`status_set.validate_transition_allowed` and `status_set._prepare_status_change`. The `--evidence`
    +and `[Deferred]`-ID invariants remain non-overridable.
    +
     ### 3.8 Three measured divergences the policy must not inherit
    @@ -348,8 +355,8 @@ A condition on the policy surface is, by construction, one a maintainer can turn
     | C-4 | A stale `aw ipd begin` receipt | `ipd_lifecycle.finalize_precheck` (`:1919-1963`) | INVARIANT | A stale receipt means the frozen contract the execution was authorized against is not the contract now written down, so the scope delta finalize computes is meaningless. This is not a risk appetite question; it is a correctness precondition for the computation. Note the ONE accepted mismatch class (an additive `Scope-Paths` widening with every other frozen category byte-identical) is already specified and is not an override |
     | C-5 | Out-of-scope changed paths needing `--scope-reason` | `ipd_lifecycle.finalize` (`:3437-3460`), `_compute_scope_reconciliation` on the driver side (`oc_runipd.py:1355`) | INVARIANT that the DEMAND is made; POLICY whether an automated actor may ANSWER it | The demand for a reason is not negotiable: a silent out-of-scope edit is the thing the gate exists to surface. But TODAY the driver answers it programmatically and unattended, which is a real automation decision presently hardcoded. That half belongs on the policy surface |
     | C-6 | A `Blocks-Release` gate on the artifact | `check_engine.evaluate_blocking_close` (`:2539`), three surfaces | INVARIANT for `->done`; POLICY for the warned transitions | The `->done` branch fails closed and offers three explicit fixes, one of which (`--blocks-release -`) already de-gates deliberately. An override that let automation close a gated item WITHOUT one of the three fixes would make the release-blocker set unreliable, which is the one property the field exists to provide. The `->parked` and priority-demotion branches already only WARN, and whether they should refuse is a genuine policy question |
    -| C-7 | Whether an automated actor may write a TERMINAL state at all | Nowhere as a single question; answered per site (3.3, 3.4, 3.6) | POLICY | This is the item's sharpest question and it is a policy one: automation writes terminal states today (3.6), a maintainer might reasonably forbid it, and both postures are coherent. Section 6.4 keeps the two transitions that must never be automated out of reach regardless |
    -| C-8 | The worker/coordinator ROLE and plan HOLDER status | `ipd_lifecycle.worker_role_active` and `runner_shared.plan_holder` in `begin`, `finalize`, and `retire_orchestrator` | INVARIANT | A worker-role process must not create lifecycle authority, and a plan held by a live run refuses lifecycle transitions for any other caller unless overridden with `--take-over`. These are containment and concurrency invariants (spec `50wuq-buw14`), not lifecycle-advance judgements, and a policy that could relax them would let a lane grant itself authority its container denies or let two runs clobber each other's plans |
    +| C-7 | Whether an automated actor may write a TERMINAL state at all | Nowhere as a single question at HEAD `2c316ef0`; answered per site (3.3, 3.4, 3.6, plus deterministic spec closeout per backlog `24nub-wum69`) | POLICY | This is the item's sharpest question and it is a policy one: automation writes terminal states today (3.6, plus deterministic spec closeout), a maintainer might reasonably forbid it, and both postures are coherent. Section 6.4 keeps the two transitions that must never be automated out of reach regardless |
    +| C-8 | The worker/coordinator ROLE and plan HOLDER status | `ipd_lifecycle.worker_role_active` and `runner_shared.plan_holder` in `begin`, `finalize`, and `retire_orchestrator`, plus `status_set` (`spec:*->implemented` worker-role refusal) | INVARIANT | A worker-role process must not create lifecycle authority or self-declare a specification `implemented`, and a plan held by a live run refuses lifecycle transitions for any other caller unless overridden with `--take-over`. These are containment and concurrency invariants (spec `50wuq-buw14`), not lifecycle-advance judgements, and a policy that could relax them would let a lane grant itself authority its container denies or let two runs clobber each other's plans |
    @@ -614,21 +621,24 @@ pair is PERMITTED, so a row naming only one source would leave every other legal
     target open to automation: `attention_contract.SPEC_TRANSITIONS` admits `deferred -> approved` as well
     as `reviewed -> approved`, and `ipd_lifecycle._LEGAL_BACKWARD_EDGES` lets a plan re-enter earlier
     statuses from which another route to `approved` exists. The shipped enforcement already has this shape
    -(`TRANSITION_AUTHORITY` is keyed `->approved` / `->implemented`, independent of source), so the
    -wildcard matches today's behavior rather than tightening it. A wildcard here is the `*` source of the
    -5.1 pair key, and an implementation MUST evaluate it against every legal source for that type.
    +(`TRANSITION_AUTHORITY` is keyed `->approved`, independent of source), so the wildcard matches today's
    +behavior rather than tightening it. A wildcard here is the `*` source of the 5.1 pair key, and an
    +implementation MUST evaluate it against every legal source for that type.

     | Transition | Why no override may open it |
     |---|---|
     | `ipd:*->approved` (human `approved`, from ANY source status) | `approved` REQUIRES the human `Approval:` field (`ipd_schema.py:400-405`) and `->approved` carries `by_human: True` in `TRANSITION_AUTHORITY`. An automated actor writing it asserts a human approved something no human approved. The honest automated route already exists and is `auto-approved` |
     | `spec:*->approved` (from ANY source status, e.g. `reviewed` and `deferred`) | The anti-self-approval FLOOR. `aw specs set` refuses without `--by-human` on BOTH surfaces (`specs.py:525-540`, `status_set.py:523-540`), and the floor's own text says a plain set without it "stops and refuses" |
    -| `spec:*->implemented` (from ANY source status) | An agent may not set `implemented`; it requires a resolvable evidence citation (`specs.py:543-549`), and the repository instructions state the prohibition directly |

     NOTE WHAT IS NOT IN THIS SET, because the omissions are deliberate and each is a judgement a reviewer
     may dispute. `ipd:*->executed` is NOT contract-closed: automation performs it today through the gated
     `finalize` (3.3) and through the rollup retirement (3.6), and both are attributed honestly. Neither is
    -`backlog:*->done` (3.4). Those are POLICY questions (C-7), so a maintainer may close them and a
    -recorded override may reopen them.
    +`backlog:*->done` (3.4), nor is `spec:*->implemented` (amended by plan `62gey-hos57` for backlog
    +`24nub-wum69`). All three are POLICY questions under condition `C-7`, so deterministic tool-owned
    +closeout can advance completed specifications under maintainer-configurable policy, a maintainer may
    +close them, and a recorded override may reopen them. For `spec:*->implemented`, managed worker lanes
    +(`AW_EXECUTION_ROLE=worker`) remain blocked fail-closed by the `C-8` worker-role invariant in
    +`status_set`, and the `--evidence` and `[Deferred]`-ID invariants remain non-overridable.
    ```
    ```text
    $ aw show 96neb-muh63 --history | tail -n 5
      10  2026-12-03T23:51:24Z       review      gate round 1 REVIEWED - OPEN QUESTIONS  aw migrate metadata
      11  2026-12-07T20:45:46.668265+00:00  note        aw specs  Post-approval text refresh (plan 66ziz-zek55, backlog 89wog-yoq55): updated stale pre-approval prose in Sections 0, 3.10, 5, 5.1, 5.5, and 5.6 and marked OQ-03, OQ-05, and OQ-06 closed in Section 5.7 per the 2026-10-24 --by-human approval; normative requirements and approved status unchanged.
      12  2026-12-11T05:00:33.170949+00:00  transition  approved -> implementing  aw specs  produced by run run-20261211T044351Z-3003261: 31dov-jij72, 39jox-yih87, 54rus-hug83, 64dir-guv21, 70suw-bas52, 73gon-zom99
      13  2026-12-20T23:18:01.228932+00:00  transition  implementing -> implemented  aw specs  status set to implemented
      14  2026-12-21T16:27:35.578684+00:00  note        aw specs  Amended Sections 3.7, 4.1, and 6.4 (plan 62gey-hos57, backlog 24nub-wum69): moved spec:*->implemented from CONTRACT_CLOSED_TRANSITIONS to policy condition C-7 for deterministic tool-owned closeout while enforcing a fail-closed C-8 worker-role invariant (AW_EXECUTION_ROLE=worker) in status_set.

    $ aw specs check 96neb-muh63
    aw specs check: all specs conform. 1 specs checked.
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste passing re-derived execution-time output of the targeted pytest command (`tests/test_lifecycle_policy.py`, `tests/test_lifecycle_policy_config.py`, `tests/test_lifecycle_policy_setters.py`, `tests/test_transition_authority_extension.py`, `tests/test_specs_evidence_gate_parity.py`, `tests/test_specs_set_gate_parity.py`), `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, and exit code `0` for `aw check plans 62gey-hos57`, `aw specs check 96neb-muh63`, and `aw sanitize --agent`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_lifecycle_policy.py tests/test_lifecycle_policy_config.py tests/test_lifecycle_policy_setters.py tests/test_transition_authority_extension.py tests/test_specs_evidence_gate_parity.py tests/test_specs_set_gate_parity.py
    Using --randomly-seed=2398963920
    collected 133 items
    tests/test_specs_set_gate_parity.py ........                             [  6%]
    tests/test_specs_evidence_gate_parity.py ........                        [ 12%]
    tests/test_transition_authority_extension.py ............                [ 21%]
    tests/test_lifecycle_policy_config.py ...................                [ 35%]
    tests/test_lifecycle_policy.py ......................................... [ 66%]
    .............                                                            [ 75%]
    tests/test_lifecycle_policy_setters.py ................................  [100%]
    ============================= 133 passed in 6.14s ==============================

    $ python3 -m mypy agent_workflows
    Success: no issues found in 248 source files

    $ python3 -m pytest
    3764 passed, 1 skipped, 7 warnings in 23.03s

    $ aw check plans 62gey-hos57  # exit 0
    AW check  plans
    ✓ CONFORMS  66 plans checked
    errors  0   warnings  0   info  12

    $ aw specs check 96neb-muh63  # exit 0
    aw specs check: all specs conform. 1 specs checked.

    $ aw sanitize --agent  # exit 0
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12482,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
- Declared scope fence (inspect with `aw show 62gey-hos57`): `agent_workflows/attention_contract.py`, `agent_workflows/lifecycle_policy.py`, `agent_workflows/status_set.py`, `tests/test_lifecycle_policy.py`, `tests/test_lifecycle_policy_config.py`, `tests/test_lifecycle_policy_setters.py`, `tests/test_transition_authority_extension.py`, `.aw/records/specs/implemented/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md`, and `.aw/records/meta/96neb-muh63.jsonl`. Any out-of-scope modification must be justified via `--scope-reason` and any unmodified declared path acknowledged via `--scope-ack` at finalize time.
- Open questions and approval: `OQ-01` is resolved non-blocking; explicit human approval (`aw ipd set approved 62gey-hos57 --by-human`) is required before execution because this plan amends implemented specification `96neb-muh63` Section 6.4.
- Honesty rule: every `V-*` item MUST carry pasted, actually observed command and test output produced during execution; never mark a `V-*` item `pass` from memory or without running the stated validation.
- Commit and push rule: commit only paths modified for this plan through `aw commit 62gey-hos57 -- <paths>` (never raw `git commit`), and never push.
- Lifecycle transition: when executing inside a managed runner lane (`AW_EXECUTION_ROLE=worker`), leave all `E-*` items `performed` and all `V-*` items `pass` with pasted evidence and commit your work so the runner coordinator runs `aw ipd finalize 62gey-hos57` (do not invoke `aw ipd finalize` or `git mv` inside a worker lane). When executing standalone outside a managed runner lane, finalize through `aw ipd finalize 62gey-hos57 --apply` rather than moving the plan file by hand.
