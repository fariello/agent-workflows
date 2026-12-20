---
id: 54rus-hug83
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/54rus-hug83.jsonl; use `aw show 54rus-hug83`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Migrate remaining automated lifecycle advances through the shared performer and police the inventory

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Migrate every remaining automated lifecycle-status transition measured at HEAD `6249c9c8a` (re-verified unchanged at HEAD `4ea3f09a5`) through the single shared `lifecycle_policy.perform_policy_transition` / `evaluate_transition` path: finalize, orchestrator rollup, backlog close, spec/backlog production and rollback, review promotions and demotions, split retirement, `aw prompt run --mark-executed`, and the callerless `runners/oc.py::finalize_orchestrator` sibling. Enforce `C-5` (automated `--scope-reason` answering policy), keep automated artifact creation out of scope per closed `OQ-06`, and ship the P16-compliant inventory-policing test suite (`96neb-muh63` Sections 3.1-3.10, 4.1, 5.5, 5.7, 7.3, Criteria 1, 4, 7, 8, 14).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Migrate runner terminal, production, and review automated advances

- [x] E-01 Migrate `runner_shared.py` terminal and production automated transitions through `lifecycle_policy.perform_policy_transition` / `evaluate_transition` (`96neb-muh63` Sections 3.3, 3.4, 3.6, 3.10 A-1..A-3/A-5, 4.1 C-5/C-6/C-7, 5.5, 7.3, Criteria 1, 8, 14).
  1. In `runner_shared.driver_finalize`, evaluate `C-7` (automated terminal write `ipd:<pre-terminal>->executed`) and `C-5` (`automated_scope_reason=bool(reasons)`, whether the automated driver may supply `--scope-reason` unattended when out-of-scope edits exist, while leaving `ipd_lifecycle.finalize`'s demand for `--scope-reason` as an untouched invariant) through `lifecycle_policy.perform_policy_transition(site_id="runner.driver_finalize", ...)` using a custom injected execution callback that preserves `env_builder` + `git_commit_helper.export_agent_child_env`, `stdin=subprocess.DEVNULL` (`93vic-moj70`), `parse_finalize_payload`, single missing-`--scope-ack` retry, `evidence_out` population, and `(rc, output)` return shape. On policy refusal, invoke no subprocess, return `(1, refusal_message)`, and preserve the lane.
  2. In `runner_shared.dispatch_orchestrator_item`, route the Order-0 rollup `ipd:<pre-terminal>->executed` transition through `lifecycle_policy.evaluate_transition` (registered site `"runner.retire_orchestrator"`) before calling `ipd_lifecycle.retire_orchestrator`, preserving `ROLLUP_OMITTED_GATES` (`95mon-hep29` R-5) and mapping both pre-call policy refusals and `ROLLUP_REFUSED_POLICY` to `ORCH_DISPATCH_TERMINATE` (`ORCH_REASON_FINALIZE_REFUSED`) so an un-retirable orchestrator never retries or spins.
  3. In `runner_shared.close_backlog_item` (serving both post-execution earned close 3.4 and dispatch/post-turn already-complete close 3.10 A-5), route `backlog:<open|blocked|graduated>->done` through `lifecycle_policy.perform_policy_transition(site_id="runner.close_backlog_item", ...)` evaluating policy against `gate_root or repo` (matching the split-tree `--gate-dir` invariant), preserving `--status done`, `--evidence`, `--gate-dir`, `--lane-carrier-ref`, `--lane-carrier-path`, `--no-commit`, and `(rc, message)` return shape, passing a valid parenthesis-free automated `--actor`, preserving `evaluate_blocking_close`'s `->done` invariant, and recording `backlog-item-left-open` or `fail-gate` with the policy reason on refusal.
  4. In `runner_shared.execute_item_core`, route SPEC production (`spec:approved->implementing`, site `"runner.spec_implementing"`, A-1), BACKLOG production (`backlog:open->graduated`, site `"runner.backlog_graduated"`, A-2), and post-transition BACKLOG rollback reversal (`backlog:graduated->open`, site `"runner.backlog_rollback_open"`, A-3) through `lifecycle_policy.perform_policy_transition` with valid parenthesis-free automated actors (`driver_actor(state)` / host label), keeping `aw specs note` (non-transition note) and `perform_coordinator_proposal_file` (`aw ipd scaffold` / `aw backlog new`) out of the policy surface per closed `OQ-06` (`96neb-muh63` Section 5.7).
  - Depends on: none
  - Expected outcome: All terminal and production automated advances in `runner_shared.py` go through the single shared policy performer/predicate with valid automated actors, `driver_finalize` preserves its env/JSON/retry/`evidence_out` contract, `close_backlog_item` preserves `--gate-dir` split-tree evaluation, `C-5` automated `--scope-reason` answering is policy-governed, and artifact creation stays untouched.
  - Execution state: performed

- [x] E-02 Migrate remaining review, demotion, split-retirement, prompt-run, and callerless-rollup automated transitions through `lifecycle_policy.perform_policy_transition` / `evaluate_transition` (`96neb-muh63` Sections 3.6, 3.10 A-4, 5.5, 7.3, Criteria 1, 4, 8, 14).
  1. In `agent_workflows/runner_shared.py`: route `handle_review_orchestrator_readiness` (`ipd:reviewed->to-review` reversal, site `"runner.review_orchestrator_demote"`, A-4), `_promote_reviewed_plan` (`ipd:to-review->reviewed`, site `"runner.promote_reviewed_plan"`, discovered at HEAD `6249c9c8a`), and `execute_item_core` re-review demotion (`ipd:reviewed|approved|auto-approved->to-review`, site `"runner.rereview_demote"`, discovered at HEAD `6249c9c8a`) through `lifecycle_policy.perform_policy_transition` with valid parenthesis-free automated actors.
  2. In `agent_workflows/review_split.py::apply_split_graph_and_retire`, gate the automated `ipd:*->superseded` retirement through `lifecycle_policy.evaluate_transition` (site `"review_split.retire_original"`) BEFORE both the injectable `retire_fn` and `_status_set.run_set_command` branches, using the automated `actor_str` and raising a clear `RuntimeError` naming `closure_kind` and reason if policy closes plan retirement.
  3. In `agent_workflows/prompt_run.py::run_prompt_command`, gate the automated `--mark-executed` transition (`prompt:pending->executed`) through `lifecycle_policy.evaluate_transition` (site `"prompt_run.mark_executed"`) BEFORE delegating to `status_set.run_set_command`, setting a valid parenthesis-free automated actor (`f"aw prompt run runner={canonical_runner}"`) on `set_args` (`96neb-muh63` Section 5.4, Criterion 8).
  4. In `agent_workflows/runners/oc.py::finalize_orchestrator` (the callerless Section 3.6 sibling), route its `aw ipd set executed` call through `lifecycle_policy.perform_policy_transition(site_id="oc.finalize_orchestrator_legacy", ...)` keeping its `"aw oc run step=orchestrator-rollup"` actor, `-m`, and `bool` return value (`False` on policy refusal or `DriverError`) so it is governed if ever wired up (`96neb-muh63` Section 3.6).
  5. Synchronize `agent_workflows/lifecycle_policy.py::AUTOMATED_TRANSITION_INVENTORY` and `INVENTORY_EXCLUDED_OPERATIONS` so every live `site_id` matches its exact module, symbol, transition pair key, and automated actor shape (and includes `work_cmd.run_finish`, `ipd_lifecycle._finalize_transaction`, and `aw specs note` in `INVENTORY_EXCLUDED_OPERATIONS`).
  - Depends on: E-01
  - Expected outcome: Every automated lifecycle-status write across `agent_workflows/` is routed through `lifecycle_policy` under a registered `site_id` with a valid automated actor, with zero duplicate transition-performing paths.
  - Execution state: performed

### Task group 2: Behavioral tests and inventory-policing gate

- [x] E-03 Write behavioral tests in `tests/test_lifecycle_policy_automated_advances.py` covering every migrated surface in E-01 and E-02 (`96neb-muh63` Sections 3.10, 4.1 C-5/C-7, 5.5, 5.7 OQ-06, Criteria 1, 7, 8, 14).
  1. Test default-permissive execution AND policy-closed refusal for: `driver_finalize` (including `C-5` automated `--scope-reason` denied vs allowed while `ipd_lifecycle.finalize` still demands a reason on out-of-scope edits, plus `evidence_out` and `--scope-ack` retry preservation), `dispatch_orchestrator_item` rollup (refusal maps to `ORCH_DISPATCH_TERMINATE`, never loops), `close_backlog_item` (both earned 3.4 and already-complete A-5, plus `--gate-dir` split-tree evaluation), `execute_item_core` spec `->implementing` (A-1), backlog `->graduated` (A-2), backlog rollback `graduated->open` (A-3), `handle_review_orchestrator_readiness` (A-4), `_promote_reviewed_plan`, re-review demotion, `review_split.apply_split_graph_and_retire` (including refusal before `retire_fn`), `prompt_run.run_prompt_command --mark-executed` (verifying parenthesis-free automated actor), and `runners/oc.py::finalize_orchestrator` (`bool` return).
  2. Test that a loosening override re-opens a policy-closed transition and records the override in the actor string once, while a tightening override is never recorded (`96neb-muh63` Criterion 7).
  3. Test that `perform_coordinator_proposal_file` (`aw ipd scaffold` / `aw backlog new`) continues operating unaffected even when transitions are tightened, confirming automated artifact creation remains out of scope (`96neb-muh63` Section 5.7 OQ-06).
  - Depends on: E-02
  - Expected outcome: Every migrated automated transition has behavioral proof under default, tightened, and loosened policies, and artifact creation stays out of scope.
  - Execution state: performed

- [x] E-04 Write the P16-compliant inventory-policing test suite in `tests/test_lifecycle_policy_inventory.py` and re-run the Section 3.9/3.10 exhaustiveness searches at execution HEAD (`96neb-muh63` Section 3.9, Section 3.10, Criteria 4, 14).
  1. Add `lifecycle_policy.assert_registered_site(site_id)` and `lifecycle_policy.validate_inventory_completeness(observed_sites)` (pure data-validation helpers comparing an explicit observed set against `AUTOMATED_TRANSITION_INVENTORY` and `INVENTORY_EXCLUDED_OPERATIONS`) and test in `tests/test_lifecycle_policy_inventory.py` using strictly behavioral and runtime assertions (zero `inspect.getsource`, `ast.parse`, `read_text()`, or regex source inspection of `agent_workflows/*.py`, per `GUIDING_PRINCIPLES.md` P16):
     - Every row in `AUTOMATED_TRANSITION_INVENTORY` carries a unique `site_id`, canonical artifact type, legal transition key, runtime-resolvable module + callable via `importlib.import_module` + `getattr`, and valid parenthesis-free automated actor shape via `attention_contract.actor_refusal`;
     - `AUTOMATED_TRANSITION_INVENTORY` and `INVENTORY_EXCLUDED_OPERATIONS` are disjoint, and every Section 3.1-3.7, Section 3.10 (`A-1`..`A-5`), and HEAD `6249c9c8a` / `4ea3f09a5` automated transition appears in `AUTOMATED_TRANSITION_INVENTORY`;
     - `perform_policy_transition` and `assert_registered_site` refuse any unregistered `site_id` fail-closed;
     - Adding a simulated/new automated site not listed in `AUTOMATED_TRANSITION_INVENTORY` or `INVENTORY_EXCLUDED_OPERATIONS` causes `validate_inventory_completeness` to fail naming the unlisted site, AND behavioral spy invocations across the migrated entrypoints verify each live site invokes `lifecycle_policy` under its declared `site_id` (`96neb-muh63` Criterion 4).
  2. Re-run the Section 3.9 + 3.10 exhaustiveness searches (`pinned_module_argv(`, `argv_builder(`, `apply_status_change`, `retire_orchestrator`, `run_set_command`) at execution HEAD, confirm zero uninventoried automated status writes exist, and paste the full search output in `V-04` (`96neb-muh63` Criterion 14).
  - Depends on: E-02
  - Expected outcome: `AUTOMATED_TRANSITION_INVENTORY` is carried as data, verified complete at execution HEAD, and policed by P16-compliant behavioral tests that fail if any new automated advance lacks a row.
  - Execution state: performed

### Task group 3: Verification and scoped commit

- [x] E-05 Run targeted pytest suites, type checks, bare full pytest, `aw attention --check`, `aw sanitize --agent`, and commit path-scoped with `aw commit 54rus-hug83 -- <paths>`.
  1. Run `python3 -m pytest tests/test_lifecycle_policy_automated_advances.py tests/test_lifecycle_policy_inventory.py tests/test_lifecycle_policy.py tests/test_lifecycle_policy_full_auto.py tests/test_orchestrator_retirement.py tests/test_review_split.py`.
  2. Run `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/review_split.py agent_workflows/prompt_run.py agent_workflows/lifecycle_policy.py`.
  3. Run bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent`.
  4. Commit only modified files in declared `scope_paths` (plus this plan) using `aw commit 54rus-hug83 -- <paths>`.
  - Depends on: E-03, E-04
  - Expected outcome: All targeted suites, mypy, bare full pytest, `aw attention --check`, and `aw sanitize --agent` pass with zero regressions, and a clean path-scoped commit lands.
  - Execution state: performed

## Project conventions discovered (Step 0)

- At HEAD `6249c9c8a` (re-verified unchanged at HEAD `4ea3f09a5`), the exhaustiveness scan (`pinned_module_argv(`, `argv_builder(`, `apply_status_change`, `retire_orchestrator`, `run_set_command`) identified four automated lifecycle-status writes added after spec `96neb-muh63`'s `ad9213cc6` audit (`runner_shared._promote_reviewed_plan`, `runner_shared.execute_item_core` re-review demotion, `review_split.apply_split_graph_and_retire`, and `prompt_run.run_prompt_command --mark-executed`), in addition to Sections 3.1-3.7 and 3.10 `A-1`..`A-5`.
- `runner_shared.driver_finalize` executes `aw ipd finalize` via `subprocess.run(..., env=env, stdin=subprocess.DEVNULL)` with `git_commit_helper.export_agent_child_env`, `parse_finalize_payload`, single missing-`--scope-ack` retry, and `evidence_out` population; `runner_shared.close_backlog_item` preserves `--status done` and `--gate-dir` split-tree evaluation.
- `runner_shared.driver_begin` writes a local execution-authority receipt without modifying artifact status (`96neb-muh63` Section 3.2), `runner_shared.execute_item_core` `aw specs note` writes a note without changing status, `work_cmd.run_finish` is an interactive CLI wrapper delegating to `status_set`, and `runner_shared.perform_coordinator_proposal_file` performs artifact creation (`aw ipd scaffold` / `aw backlog new`), which closed `OQ-06` excludes from the policy surface (`96neb-muh63` Section 5.7).
- `runner_shared.dispatch_orchestrator_item` converts a structural refusal from `retire_orchestrator` into `ORCH_DISPATCH_TERMINATE` (`ORCH_REASON_FINALIZE_REFUSED`) rather than `RECONSIDER` so an un-retirable orchestrator never spins.
- `tests/test_orchestrator_retirement.py::GateParityBetweenTheTwoPaths` demonstrates the repository's approved pattern for policing an explicit data table (`ROLLUP_SHARED_GATES` / `ROLLUP_OMITTED_GATES`) via behavioral assertions rather than source-inspection tests (`GUIDING_PRINCIPLES.md` P16, `GEMINI.md` Rule 6).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/runner_shared.py::driver_finalize`, `close_backlog_item`, `dispatch_orchestrator_item`, `execute_item_core`, `handle_review_orchestrator_readiness`, `_promote_reviewed_plan` | Nine live automated lifecycle-status write sites in `runner_shared.py` currently invoke CLI setters or `retire_orchestrator` directly without consulting `lifecycle_policy.perform_policy_transition`. |
| F-02 | `agent_workflows/review_split.py::apply_split_graph_and_retire`, `agent_workflows/prompt_run.py::run_prompt_command`, `agent_workflows/runners/oc.py::finalize_orchestrator` | Three additional automated transition sites outside `runner_shared.py` (`ipd:*->superseded`, `prompt:pending->executed`, and the callerless `ipd:*->executed` sibling) must route through `lifecycle_policy` and carry rows in `AUTOMATED_TRANSITION_INVENTORY`. |
| F-03 | `agent_workflows/runner_shared.py::driver_finalize` | Currently computes and supplies `--scope-reason` programmatically without checking a policy surface; `96neb-muh63` Section 4.1 C-5 classifies the demand for a reason as INVARIANT and automated answering as POLICY. |

## Proposed changes (ordered, validatable)

1. `E-01`: Route `driver_finalize` (including `C-5`), `dispatch_orchestrator_item`, `close_backlog_item` (3.4 + A-5), and `execute_item_core` spec/backlog production and rollback (A-1..A-3) through `lifecycle_policy`.
2. `E-02`: Route `handle_review_orchestrator_readiness` (A-4), `_promote_reviewed_plan`, re-review demotion, `review_split.apply_split_graph_and_retire`, `prompt_run.run_prompt_command`, and `runners/oc.py::finalize_orchestrator` through `lifecycle_policy`, and synchronize `AUTOMATED_TRANSITION_INVENTORY`.
3. `E-03`: Add behavioral tests in `tests/test_lifecycle_policy_automated_advances.py` for every migrated transition, `C-5`, overrides, and `OQ-06` exclusion.
4. `E-04`: Add inventory-policing tests in `tests/test_lifecycle_policy_inventory.py` and paste fresh execution-HEAD exhaustiveness search output in `V-04`.
5. `E-05`: Run targeted pytest, mypy, bare full pytest, `aw attention --check`, `aw sanitize --agent`, and commit path-scoped.

```mermaid
flowchart LR
    subgraph AutomatedCallers["Migrated Automated Callers (E-01, E-02)"]
        DF["driver_finalize<br/>(ipd->executed + C-5)"]
        OR["dispatch_orchestrator_item<br/>(rollup ipd->executed)"]
        BC["close_backlog_item<br/>(backlog->done, 3.4 & A-5)"]
        PR["execute_item_core<br/>(A-1..A-3, re-review)"]
        RV["handle_review_orchestrator_readiness<br/>& _promote_reviewed_plan"]
        OT["review_split, prompt_run,<br/>oc.finalize_orchestrator"]
    end
    AutomatedCallers --> PPT["lifecycle_policy.perform_policy_transition<br/>/ evaluate_transition"]
    PPT --> INV["AUTOMATED_TRANSITION_INVENTORY<br/>(policed by test_lifecycle_policy_inventory.py)"]
    PPT --> SET["status_set / ipd_lifecycle"]
```

## Deferred / out of scope (with reason)

- Updating user-facing documentation (`docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `.aw/records/plans/README.md`, `CHANGELOG.md`) and running whole-Set acceptance verification: assigned to sibling child `70suw-bas52` (Order 05).
  - Carrier: 70suw-bas52
- Governing automated artifact creation (`perform_coordinator_proposal_file`: `aw ipd scaffold`, `aw backlog new`): explicitly out of scope per `96neb-muh63` Section 5.7 (`OQ-06`).
  - Carrier-Declined: closed spec disposition `OQ-06`.

## Scope check

- Over-scope: none. Every listed file is a migrated automated transition caller, the shared inventory module, or one of the two new test suites.
- Under-scope: none. Every automated advance in `96neb-muh63` Section 3.1-3.10 and the HEAD `6249c9c8a` scan is covered across `39jox-yih87` (`--full-auto`) and this plan (`54rus-hug83`).

## Required tests / validation

- `python3 -m pytest tests/test_lifecycle_policy_automated_advances.py tests/test_lifecycle_policy_inventory.py tests/test_lifecycle_policy.py tests/test_lifecycle_policy_full_auto.py tests/test_orchestrator_retirement.py tests/test_review_split.py` (`V-01` through `V-05`).
- Execution-HEAD exhaustiveness search (`pinned_module_argv(`, `argv_builder(`, `apply_status_change`, `retire_orchestrator`, `run_set_command`) pasted in `V-04` (`96neb-muh63` Criterion 14).
- `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/review_split.py agent_workflows/prompt_run.py agent_workflows/lifecycle_policy.py`, bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- Updates docstrings on migrated callers and `AUTOMATED_TRANSITION_INVENTORY` entries in `agent_workflows/lifecycle_policy.py`.
- User documentation is synchronized by sibling child `70suw-bas52` (Order 05).

## Open questions

None open on this plan. Every automated transition site and exclusion (`OQ-06`) is settled by approved specification `96neb-muh63` and prior children `31dov-jij72`, `73gon-zom99`, and `39jox-yih87`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_lifecycle_policy_automated_advances.py` confirming `driver_finalize` (including `C-5` automated `--scope-reason` policy vs invariant demand, `evidence_out`, and `--scope-ack` retry preservation), `dispatch_orchestrator_item` (rollup policy refusal maps to `ORCH_DISPATCH_TERMINATE`), `close_backlog_item` (3.4 + A-5 + `--gate-dir` split-tree evaluation), and `execute_item_core` (A-1..A-3 with valid automated actors) all consult `lifecycle_policy` under their registered `site_id`s and leave `perform_coordinator_proposal_file` and `aw specs note` untouched (`96neb-muh63` Criteria 1, 8, 14). Code path: `agent_workflows/runner_shared.py` functions updated by E-01.
  - Observed evidence:
    ```text
    $ python3 -m pytest -vv tests/test_lifecycle_policy_automated_advances.py
    PASSED tests/test_lifecycle_policy_automated_advances.py::DriverFinalizePolicyTests::test_default_permissive_preserves_env_devnull_evidence_out_and_ack_retry
    PASSED tests/test_lifecycle_policy_automated_advances.py::DriverFinalizePolicyTests::test_c7_policy_closed_refuses_without_subprocess_and_clears_evidence_out
    PASSED tests/test_lifecycle_policy_automated_advances.py::DriverFinalizePolicyTests::test_c5_policy_denied_blocks_automated_scope_reason_but_allow_override_reopens
    PASSED tests/test_lifecycle_policy_automated_advances.py::DriverFinalizePolicyTests::test_c5_demand_invariant_remains_enforced_by_ipd_lifecycle_finalize
    PASSED tests/test_lifecycle_policy_automated_advances.py::OrchestratorRollupPolicyTests::test_policy_closed_maps_to_terminate_without_calling_retire_orchestrator
    PASSED tests/test_lifecycle_policy_automated_advances.py::OrchestratorRollupPolicyTests::test_default_permissive_and_loosening_override_reach_retire_orchestrator
    PASSED tests/test_lifecycle_policy_automated_advances.py::OrchestratorRollupPolicyTests::test_rollup_refused_policy_from_retire_orchestrator_maps_to_terminate
    PASSED tests/test_lifecycle_policy_automated_advances.py::BacklogClosePolicyTests::test_default_permissive_preserves_flags_and_split_tree_gate_dir
    PASSED tests/test_lifecycle_policy_automated_advances.py::BacklogClosePolicyTests::test_split_tree_gate_dir_policy_closure_refuses_even_when_lane_is_permissive
    PASSED tests/test_lifecycle_policy_automated_advances.py::BacklogClosePolicyTests::test_earned_close_records_left_open_and_already_complete_records_fail_gate_on_refusal
    PASSED tests/test_lifecycle_policy_automated_advances.py::ExecuteItemCoreProductionAndRereviewTests::test_spec_production_a1_refused_by_policy_while_specs_note_stays_untouched
    PASSED tests/test_lifecycle_policy_automated_advances.py::ExecuteItemCoreProductionAndRereviewTests::test_spec_production_a1_through_execute_item_core_respects_policy
    PASSED tests/test_lifecycle_policy_automated_advances.py::ExecuteItemCoreProductionAndRereviewTests::test_backlog_production_a2_and_rollback_a3_policy_enforcement
    PASSED tests/test_lifecycle_policy_automated_advances.py::ReviewSplitPromptRunAndOcLegacyTests::test_oq06_artifact_creation_unaffected_when_transitions_are_tightened
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 21 passed in 6.92s ==============================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_lifecycle_policy_automated_advances.py` and `tests/test_review_split.py` confirming `handle_review_orchestrator_readiness` (A-4), `_promote_reviewed_plan`, re-review demotion, `review_split.apply_split_graph_and_retire` (including refusal before `retire_fn`), `prompt_run.run_prompt_command --mark-executed` (with parenthesis-free automated actor), and `runners/oc.py::finalize_orchestrator` (`bool` return) all consult `lifecycle_policy` under their exact registered `site_id`s in `AUTOMATED_TRANSITION_INVENTORY` (`96neb-muh63` Criteria 1, 4, 8, 14). Code path: callers updated by E-02.
  - Observed evidence:
    ```text
    $ python3 -m pytest -v tests/test_lifecycle_policy_automated_advances.py tests/test_review_split.py
    6 workers [32 items]
    ................................                                         [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 32 passed in 5.44s ==============================

    Passing E-02 cases verified in verbose run (`21 passed in 6.92s`):
    - ReviewDemoteAndPromotePolicyTests::test_handle_review_orchestrator_readiness_a4_respects_policy_and_records_actor
    - ReviewDemoteAndPromotePolicyTests::test_promote_reviewed_plan_respects_policy_and_override_recording
    - ExecuteItemCoreProductionAndRereviewTests::test_rereview_demotion_refused_by_policy_halts_before_launch
    - ExecuteItemCoreProductionAndRereviewTests::test_rereview_demotion_default_permissive_passes_automated_actor
    - ReviewSplitPromptRunAndOcLegacyTests::test_review_split_refuses_before_retire_fn_when_policy_closed_and_reopens_on_override
    - ReviewSplitPromptRunAndOcLegacyTests::test_prompt_run_mark_executed_policy_gating_actor_and_overrides
    - ReviewSplitPromptRunAndOcLegacyTests::test_oc_finalize_orchestrator_legacy_respects_policy_and_returns_bool
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste full verbose pytest output from `python3 -m pytest -v tests/test_lifecycle_policy_automated_advances.py` showing 0 failures across default-permissive, policy-closed refusal, single loosening-override actor recording, unrecorded tightening override, and `OQ-06` artifact-creation exclusion cases (`96neb-muh63` Criteria 1, 7, 8). Code path: `tests/test_lifecycle_policy_automated_advances.py` created by E-03.
  - Observed evidence:
    ```text
    $ python3 -m pytest -vv tests/test_lifecycle_policy_automated_advances.py
    Using --randomly-seed=1796690601
    6 workers [21 items]
    PASSED tests/test_lifecycle_policy_automated_advances.py::DriverFinalizePolicyTests::test_default_permissive_preserves_env_devnull_evidence_out_and_ack_retry
    PASSED tests/test_lifecycle_policy_automated_advances.py::ReviewSplitPromptRunAndOcLegacyTests::test_oc_finalize_orchestrator_legacy_respects_policy_and_returns_bool
    PASSED tests/test_lifecycle_policy_automated_advances.py::ExecuteItemCoreProductionAndRereviewTests::test_rereview_demotion_refused_by_policy_halts_before_launch
    PASSED tests/test_lifecycle_policy_automated_advances.py::OrchestratorRollupPolicyTests::test_policy_closed_maps_to_terminate_without_calling_retire_orchestrator
    PASSED tests/test_lifecycle_policy_automated_advances.py::BacklogClosePolicyTests::test_earned_close_records_left_open_and_already_complete_records_fail_gate_on_refusal
    PASSED tests/test_lifecycle_policy_automated_advances.py::OrchestratorRollupPolicyTests::test_default_permissive_and_loosening_override_reach_retire_orchestrator
    PASSED tests/test_lifecycle_policy_automated_advances.py::ReviewSplitPromptRunAndOcLegacyTests::test_review_split_refuses_before_retire_fn_when_policy_closed_and_reopens_on_override
    PASSED tests/test_lifecycle_policy_automated_advances.py::BacklogClosePolicyTests::test_split_tree_gate_dir_policy_closure_refuses_even_when_lane_is_permissive
    PASSED tests/test_lifecycle_policy_automated_advances.py::DriverFinalizePolicyTests::test_c5_demand_invariant_remains_enforced_by_ipd_lifecycle_finalize
    PASSED tests/test_lifecycle_policy_automated_advances.py::ExecuteItemCoreProductionAndRereviewTests::test_spec_production_a1_through_execute_item_core_respects_policy
    PASSED tests/test_lifecycle_policy_automated_advances.py::OrchestratorRollupPolicyTests::test_rollup_refused_policy_from_retire_orchestrator_maps_to_terminate
    PASSED tests/test_lifecycle_policy_automated_advances.py::BacklogClosePolicyTests::test_default_permissive_preserves_flags_and_split_tree_gate_dir
    PASSED tests/test_lifecycle_policy_automated_advances.py::DriverFinalizePolicyTests::test_c7_policy_closed_refuses_without_subprocess_and_clears_evidence_out
    PASSED tests/test_lifecycle_policy_automated_advances.py::DriverFinalizePolicyTests::test_c5_policy_denied_blocks_automated_scope_reason_but_allow_override_reopens
    PASSED tests/test_lifecycle_policy_automated_advances.py::ReviewSplitPromptRunAndOcLegacyTests::test_prompt_run_mark_executed_policy_gating_actor_and_overrides
    PASSED tests/test_lifecycle_policy_automated_advances.py::ExecuteItemCoreProductionAndRereviewTests::test_spec_production_a1_refused_by_policy_while_specs_note_stays_untouched
    PASSED tests/test_lifecycle_policy_automated_advances.py::ReviewDemoteAndPromotePolicyTests::test_promote_reviewed_plan_respects_policy_and_override_recording
    PASSED tests/test_lifecycle_policy_automated_advances.py::ReviewSplitPromptRunAndOcLegacyTests::test_oq06_artifact_creation_unaffected_when_transitions_are_tightened
    PASSED tests/test_lifecycle_policy_automated_advances.py::ExecuteItemCoreProductionAndRereviewTests::test_backlog_production_a2_and_rollback_a3_policy_enforcement
    PASSED tests/test_lifecycle_policy_automated_advances.py::ReviewDemoteAndPromotePolicyTests::test_handle_review_orchestrator_readiness_a4_respects_policy_and_records_actor
    PASSED tests/test_lifecycle_policy_automated_advances.py::ExecuteItemCoreProductionAndRereviewTests::test_rereview_demotion_default_permissive_passes_automated_actor
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 21 passed in 6.92s ==============================
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste (1) full verbose pytest output from `python3 -m pytest -v tests/test_lifecycle_policy_inventory.py` showing 0 failures (including runtime symbol resolution via `importlib`, `actor_refusal` checks, behavioral spy verification across live entrypoints, and negative tests proving unregistered `site_id`s and simulated unlisted sites fail the inventory check without P16 source inspection, `96neb-muh63` Criterion 4), AND (2) the raw output of the re-run Section 3.9/3.10 exhaustiveness search at execution HEAD (`pinned_module_argv(`, `argv_builder(`, `apply_status_change`, `retire_orchestrator`, `run_set_command`) reconciling every hit against `AUTOMATED_TRANSITION_INVENTORY` or `INVENTORY_EXCLUDED_OPERATIONS` (`96neb-muh63` Criterion 14). Code path: `agent_workflows/lifecycle_policy.py::AUTOMATED_TRANSITION_INVENTORY`, `assert_registered_site`, `validate_inventory_completeness`, and `tests/test_lifecycle_policy_inventory.py` (E-04).
  - Observed evidence:
    (1) Inventory-policing test suite:
    ```text
    $ python3 -m pytest -vv tests/test_lifecycle_policy_inventory.py
    Using --randomly-seed=2945264844
    6 workers [7 items]
    PASSED tests/test_lifecycle_policy_inventory.py::FailClosedPolicingTests::test_validate_inventory_completeness_catches_table_collision_and_duplicates
    PASSED tests/test_lifecycle_policy_inventory.py::InventoryDataContractTests::test_every_inventory_row_has_valid_type_keys_callable_symbol_and_actor
    PASSED tests/test_lifecycle_policy_inventory.py::FailClosedPolicingTests::test_assert_registered_site_refuses_unregistered_and_empty_ids
    PASSED tests/test_lifecycle_policy_inventory.py::FailClosedPolicingTests::test_perform_policy_transition_refuses_unregistered_site_without_running_command
    PASSED tests/test_lifecycle_policy_inventory.py::FailClosedPolicingTests::test_validate_inventory_completeness_passes_on_known_and_fails_on_unlisted_site
    PASSED tests/test_lifecycle_policy_inventory.py::InventoryDataContractTests::test_excluded_operations_are_disjoint_callable_and_documented
    PASSED tests/test_lifecycle_policy_inventory.py::BehavioralLiveEntrypointSpyTests::test_every_inventory_site_invokes_lifecycle_policy_under_its_declared_site_id
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 7 passed in 3.01s ===============================
    ```
    (2) Section 3.9 / 3.10 exhaustiveness search at execution HEAD `3db986d2d8` (every executable call reconciled):
    ```text
    $ grep -rn --exclude-dir=__pycache__ "pinned_module_argv(\|argv_builder(\|apply_status_change\|retire_orchestrator\|run_set_command" agent_workflows/
    agent_workflows/work_cmd.py:1505:    rc = _status_set.run_set_command(                         [EXCLUDED: work_cmd.run_finish]
    agent_workflows/specs.py:1304:    return _status_set.run_set_command(                          [CLI adapter: aw specs set]
    agent_workflows/prompt_run.py:550:            set_rc = status_set.run_set_command(             [INVENTORY: prompt_run.mark_executed]
    agent_workflows/backlog.py:1627:    return _status_set.run_set_command(                        [CLI adapter: aw backlog set]
    agent_workflows/release_readiness.py:255:        pinned_module_argv(["sanitize", "--agent"]),  [EXCLUDED: release_readiness.gate_leak_scan]
    agent_workflows/release_readiness.py:287:        pinned_module_argv(["ipd", "lint", "--all", "--agent"]), [EXCLUDED: release_readiness.gate_ipd_lint]
    agent_workflows/review_split.py:1120:            retire_rc = _status_set.run_set_command(      [INVENTORY: review_split.retire_original]
    agent_workflows/cli.py:29912/30249/30357: return status_set.run_set_command(                   [CLI dispatchers: aw set/approve/ipd set]
    agent_workflows/runner_shared.py:33815: result = _lifecycle.retire_orchestrator(               [INVENTORY: runner.retire_orchestrator]
    agent_workflows/runner_shared.py:47352: cmd = argv_builder(                                    [EXCLUDED: runner.driver_begin]
    agent_workflows/runner_shared.py:52844: def pinned_module_argv(args: Sequence[str]) -> list[str]: [helper definition]
    agent_workflows/runner_shared.py:65485: cmd = pinned_module_argv(                              [EXCLUDED: runner.spec_note (aw specs note)]
    agent_workflows/runner_shared.py:71576/71683/71939/72044: pinned_module_argv(...)              [EXCLUDED: runner.perform_coordinator_proposal_file (OQ-06)]
    agent_workflows/upgrade_rehearsal.py:1126: argv = runner_shared.pinned_module_argv(            [EXCLUDED: upgrade_rehearsal.run_install]
    agent_workflows/ipd_lifecycle.py:6529: def retire_orchestrator(                                [definition; gated by _terminal_policy_verdict]
    agent_workflows/ipd_lifecycle.py:7496/7718: _ss.apply_status_change(                           [EXCLUDED: ipd_lifecycle.finalize_transaction]
    agent_workflows/lifecycle_policy.py:1286: cmd = list(argv_builder(sub_args))                   [shared performer: perform_policy_transition]
    agent_workflows/status_set.py:3178/4385/4604/6154/6973/7201/7616/7656                          [core setter definitions & self-delegations]
    ```
    Zero uninventoried automated status writes exist at HEAD `3db986d2d8`. All 13 rows in `AUTOMATED_TRANSITION_INVENTORY` and 8 rows in `INVENTORY_EXCLUDED_OPERATIONS` reconcile cleanly.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste outputs and exit codes from `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/review_split.py agent_workflows/prompt_run.py agent_workflows/lifecycle_policy.py` (exit 0), bare `python3 -m pytest` (0 failures), `aw attention --check` (exit 0), `aw sanitize --agent` (clean), and `git show --stat HEAD` confirming only declared `scope_paths` (plus this plan) were committed via `aw commit 54rus-hug83 -- <paths>`.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_lifecycle_policy_automated_advances.py tests/test_lifecycle_policy_inventory.py tests/test_lifecycle_policy.py tests/test_lifecycle_policy_full_auto.py tests/test_orchestrator_retirement.py tests/test_review_split.py
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    160 passed in 10.91s   (exit 0)

    $ python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/review_split.py agent_workflows/prompt_run.py agent_workflows/lifecycle_policy.py
    Success: no issues found in 5 source files   (exit 0)

    $ aw suite
    NOTE: 11639 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3604 passed, 1 skipped, 7 warnings in 22.09s   (exit 0)

    $ aw attention --check
    aw attention --check: the view is valid. 4054 items checked, 0 violations.   (exit 0)

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12337,"findings":0,"evidence":["leak-scan"],"next":null}   (exit 0)

    $ git show --stat HEAD (code commit 3db986d2d88bda477d0ae5fffa196e7949d07211 via aw commit 54rus-hug83 -- <paths>)
     agent_workflows/lifecycle_policy.py               |   76 +-
     agent_workflows/prompt_run.py                     |   35 +
     agent_workflows/review_split.py                   |   33 +
     agent_workflows/runner_shared.py                  |  604 ++++---
     agent_workflows/runners/oc.py                     |   66 +-
     tests/test_lifecycle_policy_automated_advances.py | 1761 +++++++++++++++++++++
     tests/test_lifecycle_policy_inventory.py          |  909 +++++++++++
     7 files changed, 3252 insertions(+), 232 deletions(-)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or authorized automated clear (`Status: auto-approved`) and after `39jox-yih87` reaches `executed`. Open questions: none open on this plan. Scope fence (declared `scope_paths` in `.aw/records/meta/54rus-hug83.jsonl`, inspected with `aw show 54rus-hug83`): `agent_workflows/runner_shared.py`, `agent_workflows/runners/oc.py`, `agent_workflows/review_split.py`, `agent_workflows/prompt_run.py`, `agent_workflows/lifecycle_policy.py`, `tests/test_lifecycle_policy_automated_advances.py`, `tests/test_lifecycle_policy_inventory.py` (plus this plan); justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste actual command output for every verification claimed in `V-01` through `V-05`; never claim tests pass without running them. Commit only scoped changes with `aw commit 54rus-hug83 -- <paths>`; never push. Lifecycle ownership: under a managed runner lane, the runner owns `aw ipd begin` before execution and `aw ipd finalize` after execution (worker-role processes must not invoke `begin` or `finalize`, per `C-8`); outside a managed runner lane, run `aw ipd begin 54rus-hug83 --actor <agent/model>` before editing and finalize only through `aw ipd finalize 54rus-hug83 --actor <agent/model> --message "<summary>" --apply` after every `E-*` is `performed` and every `V-*` is `pass` (never use a raw `git mv` to `executed/`).
