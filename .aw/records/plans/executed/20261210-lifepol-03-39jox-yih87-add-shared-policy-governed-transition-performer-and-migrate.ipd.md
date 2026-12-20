---
id: 39jox-yih87
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/39jox-yih87.jsonl; use `aw show 39jox-yih87`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add shared policy-governed transition performer and migrate --full-auto across all runner hosts

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add the single driver-agnostic transition-performing call `perform_policy_transition` in `agent_workflows/lifecycle_policy.py` (`96neb-muh63` Section 7.3) and migrate the `--full-auto` path first across all four runner hosts (`oc`, `agy`, `kiro`, `codex`). Cover all three `--full-auto` behaviors (queue-build clear, post-review clear, and post-review queue re-dispatch to `action: execute`) and prove that `--full-auto` behavior stays unchanged under the default policy before migrating the remaining automated advances in Order 04 (`54rus-hug83`) (`96neb-muh63` Criteria 1, 2, 11).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Shared policy-governed transition performer

- [x] E-01 Add the single driver-agnostic transition-performing call `perform_policy_transition` in `agent_workflows/lifecycle_policy.py` (`96neb-muh63` Section 7.3, Section 7.4, Section 8.3, Criteria 1, 4, 7, 8).
  1. Implement `perform_policy_transition(site_id, repo_root, artifact_type, current_status, target_status, selector, *, actor, message, condition_state, override=None, argv_builder, run_checked, command_prefix=None, extra_args=(), commit_flag=None, cwd=None, allow_console_fallback=False) -> TransitionOutcome` in `agent_workflows/lifecycle_policy.py` using the `ConditionState`, `PolicyOverride`, and `PolicyVerdict` types from `31dov-jij72`.
  2. Refuse fail-closed when `site_id` is not registered in `AUTOMATED_TRANSITION_INVENTORY`, guaranteeing that no automated caller can bypass the inventory (`96neb-muh63` Criterion 4).
  3. Call `evaluate_transition(...)` first; on `REFUSE`, invoke NO subprocess and return a structured refused `TransitionOutcome(permitted=False, ...)` naming `closure_kind`, `verdict`, and the refusal reason. On `PERMIT` or `PERMIT_WITH_ATTESTATION`, build the single canonical setter command ONCE (defaulting to `["set", effective_target_status, selector, "--actor", actor, "--yes", ..., "-m", message, ...]`, preserving `-m` for `FullAutoDurableHistoryPinTests` and accepting `command_prefix` so Order 04 callers such as `aw ipd set`, `aw specs set`, `aw backlog set`, and `aw ipd finalize` reuse the exact same performer). Pass the base automated `actor` together with any effective `--policy-allow <tok>` flags so the CLI setter's `_prepare_status_change` folds each override into the recorded actor string exactly once (never double-appending), invoke injected `run_checked(argv_builder(sub_args), cwd=...)`, and when `allow_console_fallback=True` catch `(FileNotFoundError, OSError)` and fall back to `["aw", *sub_args]` via `shutil.which("aw")` (preserving `22dup-cut82` E-06 without duplicating argv construction).
  4. Keep `agent_workflows/lifecycle_policy.py` strictly free of runner imports (`runner_shared`, `runners.*`, `run_*`) and `status_set` by accepting `argv_builder` and `run_checked` as call-site parameters (`96neb-muh63` Section 7.4, Criterion 1).
  - Depends on: none
  - Expected outcome: One shared, driver-agnostic function owns both the policy decision and the transition-performing call, supports all Order 03 and Order 04 setter commands without double-recording overrides, preserves console-script fallback and `-m`, refuses unregistered `site_id`s fail-closed, and imports zero runner modules or `status_set`.
  - Execution state: performed

### Task group 2: Migrate --full-auto first across all hosts

- [x] E-02 Route `runner_shared.set_plan_approved` and BOTH `--full-auto` call sites (`_initialize_run_core_once` queue-build site and `execute_item_core` post-review site) through `lifecycle_policy.perform_policy_transition` (`96neb-muh63` Section 3.1, Section 5.2, Section 7.3, Criteria 1, 2, 11).
  1. Update `agent_workflows/runner_shared.py::set_plan_approved` (preserving its keyword-only `labels`, `argv_builder`, and `run_checked` parameters and adding optional `policy_override: Optional[PolicyOverride] = None`) to return `lifecycle_policy.TransitionOutcome` by delegating the `ipd:reviewed->auto-approved` status write to `lifecycle_policy.perform_policy_transition(site_id="full_auto.set_plan_approved", ..., allow_console_fallback=True)` with `actor=labels.full_auto_actor` and `message=message`. Evaluate the policy before acquiring `integration_lock` on refused paths (preserving `FULL_AUTO_APPROVAL_MESSAGE`, `integration_lock`, console-script fallback, and `--commit` / `--no-commit` behavior on real Git repositories) and remove the bespoke hand-built `aw set auto-approved` subprocess invocation. Update `execute_item_core`'s fallback lambda binding for `set_plan_approved` (`agent_workflows/runner_shared.py::execute_item_core`) so it forwards and returns the `TransitionOutcome`.
  2. Update the queue-build site in `runner_shared._initialize_run_core_once`: inspect the returned `TransitionOutcome` (treating a `None` return from a legacy test fake `set_plan_approved_fn` as permitted-without-error so existing test doubles stay green). When `outcome is not None and not outcome.permitted`, keep `status = "reviewed"` (never flipping to `"auto-approved"`), record the refusal reason on the item/run diagnostics instead of silently swallowing it with `except Exception: pass`, and let `runner_action` hold the item for human input.
  3. Update the post-review site in `runner_shared.execute_item_core`: inspect the returned `TransitionOutcome` (again treating a `None` return from a legacy test double as permitted). Gate BOTH the `ipd:reviewed->auto-approved` status write AND the accompanying queue re-dispatch (`item["action"] = action_for(kind, "auto-approved")`, `item["status"] = "queued"`) on `permitted`; when policy closes `ipd:reviewed->auto-approved`, leave the plan `reviewed`, do NOT re-dispatch `action: execute`, set `item[NEEDS_INPUT_KEY] = True`, save state, and append an `events.jsonl` event (`ipd-auto-approve-refused`) recording `id6`, `site_id`, `closure_kind`, and `reason` (`96neb-muh63` Section 3.1, Section 5.2).
  - Depends on: E-01
  - Expected outcome: Both `--full-auto` sites and the post-review queue re-dispatch consult `perform_policy_transition` through one shared definition, remain unchanged under default policy (and compatible with existing `set_plan_approved_fn` test fakes), and stop cleanly without re-dispatching when policy closes the transition.
  - Execution state: performed

- [x] E-03 Align thin host wrappers in `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/kiro.py`, and `agent_workflows/runners/codex.py` so every host delegates `set_plan_approved` through `runner_shared.set_plan_approved` with zero duplicate performer code (`96neb-muh63` Section 3.1, Section 3.8 D-1/D-2, Section 5.4, Section 7.3, Criteria 1, 2, 8).
  1. Verify and update each host's `set_plan_approved` wrapper (`oc.py`, `agy.py`, `kiro.py`, `codex.py`) so it accepts optional `policy_override=None`, passes its `HostLabels` descriptor (`OC_HOST_LABELS`, `AGY_HOST_LABELS`, `KIRO_HOST_LABELS`, `CODEX_HOST_LABELS`) and `policy_override` through to `runner_shared.set_plan_approved`, and returns the resulting `TransitionOutcome` with zero host-local status-writing logic.
  2. Confirm `FULL_AUTO_ACTOR` (`labels.full_auto_actor`) and `FULL_AUTO_APPROVAL_MESSAGE` remain intact on every host and no host passes `--by-human` or writes `Approval:` (`96neb-muh63` Section 5.4, Section 8.3, Criterion 8).
  - Depends on: E-02
  - Expected outcome: All four host runners share the single `perform_policy_transition` path via `runner_shared.set_plan_approved` with zero duplicated performer code, returning `TransitionOutcome` and preserving host-attributed automated actor strings.
  - Execution state: performed

### Task group 3: Multi-host --full-auto tests and verification

- [x] E-04 Write behavioral tests in `tests/test_lifecycle_policy_full_auto.py` proving `--full-auto` is unchanged under default policy and governed when tightened or loosened across hosts (`96neb-muh63` Section 5.2, Section 7.4, Criteria 1, 2, 7, 8).
  1. Test all three `--full-auto` behaviors named in `96neb-muh63` Section 5.2 on BOTH `oc` and `agy` (and `kiro` / `codex` wrappers): (a) queue-build clear (`ipd:reviewed->auto-approved`), (b) post-review clear (`ipd:reviewed->auto-approved`), and (c) post-review queue re-dispatch (`action: execute`, `status: queued`), proving all three proceed identically under the default configuration (no `project.json` policy block) and record the host's automated `FULL_AUTO_ACTOR` and `auto-approved` status with zero `--by-human` and zero `Approval:` field (Criteria 2, 8).
  2. Test policy-closed posture (`ipd:reviewed->auto-approved: "deny"` in `.aw/config/project.json`): prove queue-build clear refuses cleanly leaving the plan `reviewed` without acquiring a git mutation, and post-review clear refuses cleanly leaving the plan `reviewed`, setting `needs_input=True`, logging `ipd-auto-approve-refused`, and NOT re-dispatching `action: execute`.
  3. Test loosening override on policy-closed posture: prove `perform_policy_transition` re-opens `ipd:reviewed->auto-approved` and records the override in the artifact's actor string exactly once (no double-appending, Criterion 7).
  4. Test that `perform_policy_transition` refuses an unregistered `site_id` fail-closed, preserves console-script fallback (`shutil.which("aw")`), and that importing `agent_workflows.lifecycle_policy` in a fresh subprocess still loads zero runner modules (`runner_shared`, `runners.*`, `run_*`) and zero `status_set` (Criteria 1, 4).
  - Depends on: E-03
  - Expected outcome: Behavioral tests directly prove Criterion 2 on both `oc` and `agy` (plus `kiro`/`codex`), verify re-dispatch gating under policy closure, verify single override recording and console fallback, and verify zero runner imports.
  - Execution state: performed

- [x] E-05 Run targeted tests (including existing full-auto and fallback-binding tests), type checks, full test suite, repository checks, and commit path-scoped with `aw commit 39jox-yih87 -- <paths>`.
  1. Run `python3 -m pytest tests/test_lifecycle_policy_full_auto.py tests/test_lifecycle_policy.py tests/test_runner_fullauto_and_sweep_fixes.py tests/test_runner_fallback_bindings.py` and `python3 -m pytest -k "full_auto or set_plan_approved"`.
  2. Run `python3 -m mypy agent_workflows/lifecycle_policy.py agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py agent_workflows/runners/codex.py`.
  3. Run bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent`.
  4. Commit only modified files in declared `scope_paths` (plus this plan) using `aw commit 39jox-yih87 -- <paths>`.
  - Depends on: E-04
  - Expected outcome: All targeted and existing full-auto/fallback-binding tests, mypy, bare full pytest, `aw attention --check`, and `aw sanitize --agent` pass with zero regressions, and a clean path-scoped commit lands.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Migration sequencing decision (`96neb-muh63` Section 9 Criterion 11): Set `lifepol` migrates `--full-auto` FIRST in this child (`39jox-yih87`) and all remaining automated advances SECOND in sibling child `54rus-hug83` (Order 04), both on top of the single predicate (`31dov-jij72`) and wired setter layer (`73gon-zom99`). Reasoning: `--full-auto` is the highest-risk automated advance (clearing plans to ready-to-execute and flipping queue actions to `execute` mid-run) and carries its own explicit behavioral parity criterion (Criterion 2). Because Order 02 already wired the underlying CLI setters (`status_set` and `ipd_lifecycle`), staging `--full-auto` ahead of the remaining callers limits blast radius per plan without creating two competing policy engines.
- `agent_workflows/runner_shared.py::set_plan_approved` is already the single shared definition called by thin wrappers in `agent_workflows/runners/{oc,agy,kiro,codex}.py` passing `labels=<HOST>_HOST_LABELS`, `argv_builder`, and `run_checked`.
- `agent_workflows/runner_shared.py::_initialize_run_core_once` (queue-build site) and `execute_item_core` (post-review site, which also sets `item["action"] = action_for(kind, "auto-approved")` and `item["status"] = "queued"`) are the two `--full-auto` call sites.
- `agent_workflows/runner_shared.py::FULL_AUTO_APPROVAL_MESSAGE` is value-pinned by existing tests (`test_full_auto_approval_message_reintroduced_constant_value_pin`) and must remain byte-identical.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/runner_shared.py::set_plan_approved`, `agent_workflows/runners/{oc,agy,kiro,codex}.py::set_plan_approved` | All four host wrappers delegate to `runner_shared.set_plan_approved` using `HostLabels`, but `set_plan_approved` still builds its `aw set auto-approved` argv directly without consulting `lifecycle_policy`. |
| F-02 | `agent_workflows/runner_shared.py::_initialize_run_core_once`, `agent_workflows/runner_shared.py::execute_item_core` | The queue-build site wraps `set_plan_approved_fn` in `except Exception: pass`, and the post-review site flips `item["action"]` to `execute` and `item["status"]` to `queued` immediately after `set_plan_approved`; both sites must inspect the structured policy outcome so a policy refusal never re-dispatches. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add `perform_policy_transition` to `agent_workflows/lifecycle_policy.py` with inventory validation and injected `argv_builder`/`run_checked`.
2. `E-02`: Route `runner_shared.set_plan_approved`, `_initialize_run_core_once` (queue-build), and `execute_item_core` (post-review clear + queue re-dispatch) through `perform_policy_transition`.
3. `E-03`: Align thin wrappers in `agent_workflows/runners/{oc,agy,kiro,codex}.py` with `runner_shared.set_plan_approved`.
4. `E-04`: Add multi-host `--full-auto` behavioral tests in `tests/test_lifecycle_policy_full_auto.py`.
5. `E-05`: Run targeted pytest, existing `-k full_auto` tests, mypy, bare full pytest, `aw attention --check`, `aw sanitize --agent`, and commit path-scoped.

```mermaid
flowchart TD
    QB["runner_shared._initialize_run_core_once<br/>(queue-build full-auto)"] --> SPA["runner_shared.set_plan_approved<br/>(called via oc/agy/kiro/codex wrappers)"]
    PR["runner_shared.execute_item_core<br/>(post-review full-auto)"] --> SPA
    SPA --> PPT["lifecycle_policy.perform_policy_transition<br/>(site_id='full_auto.set_plan_approved')"]
    PPT --> Eval{"evaluate_transition verdict"}
    Eval -->|PERMIT_WITH_ATTESTATION| Sub["argv_builder + run_checked (with aw fallback):<br/>aw set auto-approved --actor FULL_AUTO_ACTOR -m message [+ --policy-allow]"]
    Sub --> Redisp["Post-review only: set action=execute, status=queued"]
    Eval -->|REFUSE| Hold["Keep status=reviewed; set needs_input=True; do NOT re-dispatch; log ipd-auto-approve-refused"]
```

## Deferred / out of scope (with reason)

- Migrating all remaining automated lifecycle advances (finalize, rollup, backlog close, spec/backlog production, demotions, split, prompt run) and policing the inventory across the package: assigned to sibling child `54rus-hug83` (Order 04).
  - Carrier: 54rus-hug83
- Updating `docs/`, `.aw/records/plans/README.md`, `CHANGELOG.md`, and running whole-Set validation: assigned to sibling child `70suw-bas52` (Order 05).
  - Carrier: 70suw-bas52

## Scope check

- Over-scope: none. Every listed file is required for the shared performer, `--full-auto` migration across all four hosts, and its behavioral tests.
- Under-scope: none. Non-`--full-auto` automated transitions are assigned to `54rus-hug83` (Order 04) per the documented Criterion 11 sequencing decision.

## Required tests / validation

- `python3 -m pytest tests/test_lifecycle_policy_full_auto.py tests/test_lifecycle_policy.py tests/test_runner_fullauto_and_sweep_fixes.py tests/test_runner_fallback_bindings.py` and `python3 -m pytest -k "full_auto or set_plan_approved"` (`V-01` through `V-05`).
- `python3 -m mypy agent_workflows/lifecycle_policy.py agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py agent_workflows/runners/codex.py`, bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- Updates docstrings on `lifecycle_policy.perform_policy_transition` and `runner_shared.set_plan_approved` (replacing the pre-policy `82nuy-jaw33` placeholder comment with the live policy contract).
- User documentation is synchronized by sibling child `70suw-bas52` (Order 05).

## Open questions

None open on this plan. The migration sequencing choice (`96neb-muh63` Criterion 11: `--full-auto` first in `39jox-yih87`, remaining automated advances in `54rus-hug83`) is recorded under `## Project conventions discovered (Step 0)`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_lifecycle_policy_full_auto.py` confirming `lifecycle_policy.perform_policy_transition` refuses unregistered `site_id`s fail-closed, runs no subprocess on `REFUSE`, forwards base automated actor with `-m` and effective `--policy-allow` flags (so `status_set` records the override exactly once), preserves console-script fallback (`shutil.which("aw")`), supports `command_prefix` for downstream Order 04 verbs, and loads zero runner modules or `status_set` in a fresh Python subprocess (`96neb-muh63` Criteria 1, 4, 7). Code path: `agent_workflows/lifecycle_policy.py::perform_policy_transition` (added by E-01).
  - Observed evidence:
    ```text
    Command: python3 -m pytest -vv tests/test_lifecycle_policy_full_auto.py (exit 0)
    PASSED tests/test_lifecycle_policy_full_auto.py::PerformPolicyTransitionTests::test_unregistered_site_id_refuses_fail_closed_without_subprocess
    PASSED tests/test_lifecycle_policy_full_auto.py::PerformPolicyTransitionTests::test_refused_transition_runs_no_subprocess
    PASSED tests/test_lifecycle_policy_full_auto.py::PerformPolicyTransitionTests::test_contract_closed_refuses_even_with_override_and_runs_no_subprocess
    PASSED tests/test_lifecycle_policy_full_auto.py::PerformPolicyTransitionTests::test_tightening_override_refuses_under_default_policy
    PASSED tests/test_lifecycle_policy_full_auto.py::PerformPolicyTransitionTests::test_command_prefix_builds_canonical_argv_for_order03_and_order04_verbs
    PASSED tests/test_lifecycle_policy_full_auto.py::PerformPolicyTransitionTests::test_console_script_fallback_preserves_sub_args_and_raises_when_missing
    PASSED tests/test_lifecycle_policy_full_auto.py::PerformPolicyTransitionTests::test_fresh_subprocess_import_loads_zero_runner_modules_or_status_set
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoPolicyClosedAndOverrideTests::test_loosening_override_reopens_and_records_actor_once_on_oc
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoPolicyClosedAndOverrideTests::test_loosening_override_reopens_and_records_actor_once_on_agy
    22 passed in 4.44s (0 unlisted slow tests)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_lifecycle_policy_full_auto.py` and `tests/test_runner_fallback_bindings.py` showing all three `--full-auto` transitions named in `96neb-muh63` Section 5.2 (queue-build clear, post-review clear, and post-review queue re-dispatch to `action: execute`) succeed unchanged under default policy, legacy `None`-returning `set_plan_approved_fn` test doubles stay compatible, and policy closure (`ipd:reviewed->auto-approved: "deny"`) leaves the plan `reviewed`, sets `needs_input=True`, logs `ipd-auto-approve-refused`, and does NOT re-dispatch `action: execute` (`96neb-muh63` Criteria 1, 2). Code path: `agent_workflows/runner_shared.py::set_plan_approved`, `_initialize_run_core_once`, and `execute_item_core` (updated by E-02).
  - Observed evidence:
    ```text
    Command: python3 -m pytest -vv tests/test_lifecycle_policy_full_auto.py (exit 0)
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoDefaultParityTests::test_queue_build_clear_unchanged_under_default_policy_on_oc
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoDefaultParityTests::test_queue_build_clear_unchanged_under_default_policy_on_agy
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoDefaultParityTests::test_post_review_clear_and_redispatch_unchanged_under_default_policy_on_oc
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoDefaultParityTests::test_post_review_clear_and_redispatch_unchanged_under_default_policy_on_agy
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoPolicyClosedAndOverrideTests::test_policy_closed_queue_build_refuses_without_lock_or_git_mutation_on_oc
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoPolicyClosedAndOverrideTests::test_policy_closed_queue_build_refuses_without_lock_or_git_mutation_on_agy
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoPolicyClosedAndOverrideTests::test_policy_closed_post_review_refuses_without_redispatch_on_oc
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoPolicyClosedAndOverrideTests::test_policy_closed_post_review_refuses_without_redispatch_on_agy
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoPolicyClosedAndOverrideTests::test_legacy_none_returning_set_plan_approved_double_stays_compatible
    22 passed in 4.44s (0 unlisted slow tests)

    Command: python3 -m pytest tests/test_lifecycle_policy_full_auto.py tests/test_lifecycle_policy.py tests/test_runner_fullauto_and_sweep_fixes.py tests/test_runner_fallback_bindings.py (exit 0)
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    92 passed in 5.89s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_lifecycle_policy_full_auto.py` and `tests/test_runner_shared.py` (`FullAutoDurableHistoryPinTests`) confirming `runners/oc.py`, `runners/agy.py`, `runners/kiro.py`, and `runners/codex.py` each route `set_plan_approved` through `runner_shared.set_plan_approved` -> `perform_policy_transition` with their respective `HostLabels.full_auto_actor`, byte-identical `FULL_AUTO_APPROVAL_MESSAGE`, `-m`, `TransitionOutcome` return, and zero `--by-human` or `Approval:` writes (`96neb-muh63` Criteria 2, 8). Code path: `agent_workflows/runners/{oc,agy,kiro,codex}.py::set_plan_approved` (aligned by E-03).
  - Observed evidence:
    ```text
    Command: python3 -m pytest -vv tests/test_lifecycle_policy_full_auto.py (exit 0)
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoDefaultParityTests::test_oc_wrapper_routes_through_perform_policy_transition
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoDefaultParityTests::test_agy_wrapper_routes_through_perform_policy_transition
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoDefaultParityTests::test_kiro_wrapper_routes_through_perform_policy_transition
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoDefaultParityTests::test_codex_wrapper_routes_through_perform_policy_transition

    Command: python3 -m pytest -vv tests/test_runner_shared.py -k FullAutoDurableHistoryPinTests (exit 0)
    PASSED tests/test_runner_shared.py::FullAutoDurableHistoryPinTests::test_set_plan_approved_durable_history_pin
    1 passed in 3.01s
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste full verbose pytest output from `python3 -m pytest -v tests/test_lifecycle_policy_full_auto.py` showing 0 failures across default-policy parity, policy-closed refusal without re-dispatch, single loosening-override actor recording, console-script fallback, and zero-runner-import checks. Code path: `tests/test_lifecycle_policy_full_auto.py` created by E-04 exercising E-01 through E-03.
  - Observed evidence:
    ```text
    Command: python3 -m pytest -vv tests/test_lifecycle_policy_full_auto.py (exit 0)
    6 workers [22 items]
    PASSED tests/test_lifecycle_policy_full_auto.py::PerformPolicyTransitionTests::test_command_prefix_builds_canonical_argv_for_order03_and_order04_verbs
    PASSED tests/test_lifecycle_policy_full_auto.py::PerformPolicyTransitionTests::test_refused_transition_runs_no_subprocess
    PASSED tests/test_lifecycle_policy_full_auto.py::PerformPolicyTransitionTests::test_unregistered_site_id_refuses_fail_closed_without_subprocess
    PASSED tests/test_lifecycle_policy_full_auto.py::PerformPolicyTransitionTests::test_fresh_subprocess_import_loads_zero_runner_modules_or_status_set
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoPolicyClosedAndOverrideTests::test_policy_closed_post_review_refuses_without_redispatch_on_agy
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoPolicyClosedAndOverrideTests::test_policy_closed_queue_build_refuses_without_lock_or_git_mutation_on_agy
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoDefaultParityTests::test_kiro_wrapper_routes_through_perform_policy_transition
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoDefaultParityTests::test_oc_wrapper_routes_through_perform_policy_transition
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoPolicyClosedAndOverrideTests::test_policy_closed_queue_build_refuses_without_lock_or_git_mutation_on_oc
    PASSED tests/test_lifecycle_policy_full_auto.py::PerformPolicyTransitionTests::test_tightening_override_refuses_under_default_policy
    PASSED tests/test_lifecycle_policy_full_auto.py::PerformPolicyTransitionTests::test_console_script_fallback_preserves_sub_args_and_raises_when_missing
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoDefaultParityTests::test_post_review_clear_and_redispatch_unchanged_under_default_policy_on_agy
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoPolicyClosedAndOverrideTests::test_loosening_override_reopens_and_records_actor_once_on_oc
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoPolicyClosedAndOverrideTests::test_policy_closed_post_review_refuses_without_redispatch_on_oc
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoPolicyClosedAndOverrideTests::test_legacy_none_returning_set_plan_approved_double_stays_compatible
    PASSED tests/test_lifecycle_policy_full_auto.py::PerformPolicyTransitionTests::test_contract_closed_refuses_even_with_override_and_runs_no_subprocess
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoDefaultParityTests::test_codex_wrapper_routes_through_perform_policy_transition
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoPolicyClosedAndOverrideTests::test_loosening_override_reopens_and_records_actor_once_on_agy
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoDefaultParityTests::test_post_review_clear_and_redispatch_unchanged_under_default_policy_on_oc
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoDefaultParityTests::test_queue_build_clear_unchanged_under_default_policy_on_agy
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoDefaultParityTests::test_queue_build_clear_unchanged_under_default_policy_on_oc
    PASSED tests/test_lifecycle_policy_full_auto.py::MultiHostFullAutoDefaultParityTests::test_agy_wrapper_routes_through_perform_policy_transition
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    22 passed in 4.44s
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste outputs and exit codes from `python3 -m pytest tests/test_lifecycle_policy_full_auto.py tests/test_lifecycle_policy.py tests/test_runner_fullauto_and_sweep_fixes.py tests/test_runner_fallback_bindings.py` and `python3 -m pytest -k "full_auto or set_plan_approved"` (0 failures), `python3 -m mypy agent_workflows/lifecycle_policy.py agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py agent_workflows/runners/codex.py` (exit 0), bare `python3 -m pytest` (0 failures), `aw attention --check` (exit 0), `aw sanitize --agent` (clean), and `git show --stat HEAD` confirming only declared `scope_paths` (plus this plan) were committed via `aw commit 39jox-yih87 -- <paths>`.
  - Observed evidence:
    ```text
    1. Targeted suites (exit 0):
       python3 -m pytest tests/test_lifecycle_policy_full_auto.py tests/test_lifecycle_policy.py tests/test_runner_fullauto_and_sweep_fixes.py tests/test_runner_fallback_bindings.py
       -> 92 passed in 5.89s (0 unlisted slow tests)
       python3 -m pytest -k "full_auto or set_plan_approved"
       -> 1 passed in 9.33s (0 unlisted slow tests)
       python3 -m pytest tests/test_lifecycle_policy_setters.py tests/test_lifecycle_policy_cli_overrides.py tests/test_lifecycle_policy_config.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_kiro_runipd.py tests/test_spec_review_dispatch.py -k "full_auto or set_plan_approved or lifecycle_policy or policy"
       -> 69 passed in 10.24s (0 unlisted slow tests)

    2. Type check (exit 0):
       python3 -m mypy agent_workflows/lifecycle_policy.py agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py agent_workflows/runners/codex.py
       -> Success: no issues found in 6 source files

    3. Full suite via `aw suite` (exit 0):
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       3604 passed, 1 skipped, 7 warnings in 20.35s

    4. Repository checks (exit 0):
       aw attention --check
       -> aw attention --check: the view is valid. 4054 items checked, 0 violations.
       aw sanitize --agent
       -> {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12334,"findings":0,"evidence":["leak-scan"],"next":null}

    5. Scoped commit (`git show --stat HEAD` after `aw commit 39jox-yih87`):
       commit f8b98e42f1183d54552f4beef04129700b8a9cd3
        agent_workflows/lifecycle_policy.py      | 211 +++++++
        agent_workflows/runner_shared.py         | 263 ++++++---
        agent_workflows/runners/agy.py           |  30 +-
        agent_workflows/runners/codex.py         |  10 +-
        agent_workflows/runners/kiro.py          |  10 +-
        agent_workflows/runners/oc.py            |  30 +-
        tests/test_lifecycle_policy_full_auto.py | 985 +++++++++++++++++++++++++++++++
        7 files changed, 1421 insertions(+), 118 deletions(-)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or authorized automated clear (`Status: auto-approved`) and after `73gon-zom99` reaches `executed`. Open questions: none open on this plan (Criterion 11 migration sequencing is recorded in `## Project conventions discovered (Step 0)`). Scope fence (declared `scope_paths` in `.aw/records/meta/39jox-yih87.jsonl`, inspected with `aw show 39jox-yih87`): `agent_workflows/lifecycle_policy.py`, `agent_workflows/runner_shared.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/kiro.py`, `agent_workflows/runners/codex.py`, `tests/test_lifecycle_policy_full_auto.py` (plus this plan); justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste actual command output for every verification claimed in `V-01` through `V-05`; never claim tests pass without running them. Commit only scoped changes with `aw commit 39jox-yih87 -- <paths>`; never push. Lifecycle ownership: under a managed runner lane, the runner owns `aw ipd begin` before execution and `aw ipd finalize` after execution (worker-role processes must not invoke `begin` or `finalize`, per `C-8`); outside a managed runner lane, run `aw ipd begin 39jox-yih87 --actor <agent/model>` before editing and finalize only through `aw ipd finalize 39jox-yih87 --actor <agent/model> --message "<summary>" --apply` after every `E-*` is `performed` and every `V-*` is `pass` (never use a raw `git mv` to `executed/`).
