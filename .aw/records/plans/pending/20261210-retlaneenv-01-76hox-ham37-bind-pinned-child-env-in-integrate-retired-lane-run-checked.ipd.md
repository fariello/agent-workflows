---
id: 76hox-ham37
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/76hox-ham37.jsonl; use `aw show 76hox-ham37`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Bind pinned_child_env in integrate_retired_lane run_checked calls

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix the unbound `run_checked` calls in `agent_workflows/runner_shared.py::integrate_retired_lane` recorded in graduated backlog item `97gag-fem33` (`.aw/records/backlog/graduated/20261210-integrate-01-97gag-fem33-integrate-retired-lane-run-checked-env-builder.backlog.md`). After this Implementation Plan Document (IPD) executes, `integrate_retired_lane` binds `_default_run_checked = functools.partial(run_checked, env_builder=pinned_child_env)` and passes `_default_run_checked` to both `integrate_under_repository_lock` and the `TypeError` fallback inside `_publish`, matching `agent_workflows/runner_shared.py::integrate_verified_split_lane`. Both paths then execute git commands with `pinned_child_env` instead of raising `TypeError` for a missing keyword-only `env_builder` argument.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Bind pinned_child_env in integrate_retired_lane

- [x] E-01 Bind `functools.partial(run_checked, env_builder=pinned_child_env)` inside `agent_workflows/runner_shared.py::integrate_retired_lane` and pass it to both `integrate_under_repository_lock` and the `_publish` fallback.
  - Depends on: none
  - Expected outcome:
    - In `agent_workflows/runner_shared.py::integrate_retired_lane`, define `_default_run_checked = functools.partial(run_checked, env_builder=pinned_child_env)` before `_publish`, matching `agent_workflows/runner_shared.py::integrate_verified_split_lane`.
    - Inside `_publish`'s `except TypeError:` branch, replace `run_checked=globals()["run_checked"]` with `run_checked=_default_run_checked`.
    - In the `integrate_under_repository_lock(...)` call, replace `run_checked=globals()["run_checked"]` with `run_checked=_default_run_checked`.
    - Do not change the function signature, lock ordering, `record_integration_refusal` behavior, `RETIRED_STATUS` recording, lane teardown, or `perform_coordinator_backlog_close` guard of `integrate_retired_lane`.
  - Execution state: performed

### Task group 2: Behavioral regression tests, changelog entry, and full validation

- [x] E-02 Add black-box behavioral regression tests for bound `run_checked` execution in `integrate_retired_lane` to `tests/test_inlane_retirement_lands.py`.
  - Depends on: E-01
  - Expected outcome:
    - Add observable, black-box behavioral tests to `tests/test_inlane_retirement_lands.py` asserting real return values, recorded metadata, git repository state, and filesystem outcomes (never inspect source code with `inspect`, `ast`, regex, or line counting).
    - Cover both scenarios in temporary git repositories created with `_init_repo_with_conforming_plan(repo, id6="ret001")` (matching `_state_and_item`'s `"ret001"` id) and `worktree_lease.allocate_worktree(repo, "ret001")`:
      1. **Direct `runner_shared.integrate_lane_branch` fallback succeeds and records `main_tip_in_lock` via bound `run_checked`**: in an isolated lane worktree, move the conforming plan from `.aw/records/plans/pending/` to `.aw/records/plans/superseded/` and commit the retirement on the lane branch. Record `pre_merge_head` (`git rev-parse HEAD` in `repo`). Capture `real_run_checked = runner_shared.run_checked` and wrap `runner_shared.run_checked` with a pass-through spy (`mock.patch.object(runner_shared, "run_checked", side_effect=...)` that records every `(argv, kwargs)` call and delegates to `real_run_checked` without mocking git output). Call `runner_shared.integrate_retired_lane` with `integrate_lane_branch=runner_shared.integrate_lane_branch` directly, `make_validation_runner=runner_shared.make_integration_validation_runner`, and `run_suite_check=_passing_suite`. Assert all of the following:
         - `integrate_retired_lane` returns `runner_shared.RETIRED_STATUS` without raising `TypeError`.
         - `item["status"] == runner_shared.RETIRED_STATUS` and `attempt["disposition"] == runner_shared.RETIRED_STATUS`.
         - `item["integration_serialization"]["acquired"] is True` and `item["integration_serialization"]["main_tip_in_lock"] == pre_merge_head` (a non-empty 40-character hexadecimal commit hash).
         - Anti-vacuity for `integrate_under_repository_lock`: the spy observed a `["git", "rev-parse", "HEAD"]` call with `kwargs.get("env_builder") is runner_shared.pinned_child_env` that returned `pre_merge_head` without raising `TypeError` (proving `_resolved_main_tip` succeeded through the bound `run_checked` callable rather than catching `TypeError` and falling back to `_run_git`).
         - Anti-vacuity for the `_publish` fallback: the spy observed `build_lane_outcome`'s lane-branch calls (`git rev-parse <branch>` and `git diff` commands), each receiving `kwargs.get("env_builder") is runner_shared.pinned_child_env`.
         - Observable merge outcome: the retired plan exists under `.aw/records/plans/superseded/` in `repo`, does not exist under `.aw/records/plans/pending/` or `.aw/records/plans/executed/`, and the lane worktree directory is torn down.
      2. **Host-wrapper 4-argument `integrate_lane_branch` path still resolves `main_tip_in_lock` via bound `run_checked`**: call `runner_shared.integrate_retired_lane` with a 4-argument `integrate_lane_branch` callable returning `(True, "ff", "integrated")` (so `_publish` does not enter its `TypeError` branch) while spying on `runner_shared.run_checked` as above. Assert `integrate_retired_lane` returns `runner_shared.RETIRED_STATUS`, `item["integration_serialization"]["main_tip_in_lock"] == pre_merge_head`, and the spy observed `["git", "rev-parse", "HEAD"]` called with `env_builder=runner_shared.pinned_child_env` without raising `TypeError`.
  - Execution state: performed

- [x] E-03 Record the fix in `CHANGELOG.md` and run static type checks, targeted tests, the bare repository test suite, and metadata checks.
  - Depends on: E-01, E-02
  - Expected outcome:
    - Add one concise `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` stating that `agent_workflows/runner_shared.py::integrate_retired_lane` now binds `functools.partial(run_checked, env_builder=pinned_child_env)` (matching `integrate_verified_split_lane`) for both `integrate_under_repository_lock` and the `_publish` `TypeError` fallback, so resolving `main_tip_in_lock` and calling `runner_shared.integrate_lane_branch` directly execute git commands with the pinned child environment instead of raising `TypeError` (backlog `97gag-fem33`). Use plain hyphens or colons and no em or en dashes.
    - Run `python3 -m mypy agent_workflows/runner_shared.py`, targeted pytest (`python3 -m pytest -o addopts="" -v tests/test_inlane_retirement_lands.py tests/test_unmeasured_refusal_console.py tests/test_concurrent_driver_guard.py`), bare `python3 -m pytest`, and `aw check meta`; confirm zero errors and zero test failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Sibling binding pattern**: `agent_workflows/runner_shared.py::integrate_verified_split_lane` already defines `_default_run_checked = functools.partial(run_checked, env_builder=pinned_child_env)` and passes `run_checked=_default_run_checked` to both its `_publish` `TypeError` fallback and `integrate_under_repository_lock`. `functools` is already imported at the top of `agent_workflows/runner_shared.py`.
- **Keyword-only `env_builder` contract**: `agent_workflows/runner_shared.py::run_checked` declares `*, env_builder: Callable[[dict[str, str] | None], dict[str, str]]` as a required keyword-only argument. Per-host wrappers (`agent_workflows/runners/oc.py::run_checked`, `agent_workflows/runners/agy.py::run_checked`, `agent_workflows/runners/codex.py::run_checked`, `agent_workflows/runners/kiro.py::run_checked`) bind `pinned_child_env`, whereas `runner_shared.run_checked` itself requires callers to bind `env_builder`.
- **Existing retired-lane test suite**: `tests/test_inlane_retirement_lands.py` owns behavioral tests for in-lane retirement integration and provides reusable helpers (`_init_repo_with_conforming_plan`, `_state_and_item`, `_passing_suite`).
- **Call-time global lookup**: Writing `functools.partial(run_checked, env_builder=pinned_child_env)` inside `integrate_retired_lane` resolves both `run_checked` and `pinned_child_env` at call time via module globals, so `mock.patch.object(runner_shared, "run_checked", ...)` intercepts calls during tests cleanly.
- **Concurrent pending plans check**: Inspected all plans under `.aw/records/plans/pending/`. Only `23qup-qot76` (`hostprompt` Order 02) modifies `agent_workflows/runner_shared.py` (`initialize_adhoc_prompt_run` and `run_adhoc_prompt_turn`), which is disjoint from `integrate_retired_lane`. No pending plan modifies `integrate_retired_lane` or `tests/test_inlane_retirement_lands.py`.
- **Test-suite and prose rules**: Run the full suite bare as `python3 -m pytest` (never `-n0`, extra `-q`, or `-p no:randomly`). Tests must assert observable behavior and outcomes only (no `inspect`, `ast`, regex source checks, or line counts). `CHANGELOG.md` and user-facing prose must contain no em dashes or en dashes.

## Findings

| Finding | Cause | Evidence |
| --- | --- | --- |
| F-01: `integrate_retired_lane` passes unbound `runner_shared.run_checked` to `integrate_under_repository_lock` | `agent_workflows/runner_shared.py::integrate_retired_lane` passes `run_checked=globals()["run_checked"]` to `integrate_under_repository_lock` without binding the required keyword-only `env_builder` parameter (`pinned_child_env`). | Observed in `agent_workflows/runner_shared.py::integrate_retired_lane` compared with `agent_workflows/runner_shared.py::run_checked` (`*, env_builder`). Calling `runner_shared.run_checked(["git", "rev-parse", "HEAD"], cwd=repo)` in an isolated temporary repository raised `TypeError("run_checked() missing 1 required keyword-only argument: 'env_builder'")`. |
| F-02: `_resolved_main_tip` silently masks the `TypeError` via `_run_git` fallback | Inside `integrate_under_repository_lock`, `agent_workflows/runner_shared.py::_resolved_main_tip` wraps `run_checked(["git", "rev-parse", "HEAD"], cwd=repo)` in `except Exception: pass` and then falls back to `_run_git(repo, ["rev-parse", "HEAD"])`. | Observed in `agent_workflows/runner_shared.py::_resolved_main_tip` and confirmed in a live temporary-repository probe: `item["integration_serialization"]["main_tip_in_lock"]` was still populated via `_run_git` despite `run_checked` raising `TypeError`. A behavioral test therefore must verify that `runner_shared.run_checked` itself was called with `env_builder=pinned_child_env` and succeeded, not solely that `main_tip_in_lock` is non-empty. |
| F-03: `_publish` `TypeError` fallback crashes inside `build_lane_outcome` when `integrate_lane_branch` is `runner_shared.integrate_lane_branch` directly | Inside `integrate_retired_lane::_publish`, the 4-argument call `integrate_lane_branch(repo, _handle, _item["id6"], val_runner)` raises `TypeError` when `integrate_lane_branch` is `runner_shared.integrate_lane_branch` (which requires keyword-only `host_label`, `run_checked`, `action_kind`). The `except TypeError:` fallback then passes `run_checked=globals()["run_checked"]`, which `agent_workflows/runner_shared.py::build_lane_outcome` calls without `env_builder`. | Reproduced live in an isolated temporary repository by calling `runner_shared.integrate_retired_lane(..., integrate_lane_branch=runner_shared.integrate_lane_branch)`: raised uncaught `TypeError("run_checked() missing 1 required keyword-only argument: 'env_builder'")`. |

## Proposed changes (ordered, validatable)

The flowchart below shows the post-fix execution and branching flow inside `agent_workflows/runner_shared.py::integrate_retired_lane`:

```mermaid
flowchart TD
    A["integrate_retired_lane binds _default_run_checked = functools.partial(run_checked, env_builder=pinned_child_env)"] --> B["integrate_under_repository_lock acquires repository lock"]
    B --> C["_resolved_main_tip calls _default_run_checked(['git', 'rev-parse', 'HEAD']) and records main_tip_in_lock"]
    C --> D{"_publish calls 4-argument integrate_lane_branch(repo, handle, id6, val_runner)"}
    D -->|Returns tuple| F{"integrated == True?"}
    D -->|Raises TypeError| E["Fallback calls integrate_lane_branch(..., run_checked=_default_run_checked, action_kind='execute') -> build_lane_outcome"]
    E --> F
    F -->|Yes| G["Record RETIRED_STATUS, tear down lane worktree, and evaluate backlog close"]
    F -->|No| H["record_integration_refusal and preserve lane"]
```

1. **`agent_workflows/runner_shared.py` (`E-01`)**:
   - In `integrate_retired_lane`, define `_default_run_checked = functools.partial(run_checked, env_builder=pinned_child_env)` and pass `run_checked=_default_run_checked` to both the `_publish` `TypeError` fallback and `integrate_under_repository_lock`.
2. **`tests/test_inlane_retirement_lands.py` (`E-02`)**:
   - Add black-box behavioral regression tests proving that `integrate_retired_lane` invokes `runner_shared.run_checked` with `env_builder=runner_shared.pinned_child_env`, records `main_tip_in_lock` equal to pre-merge `HEAD` without `TypeError`, and succeeds end to end (merging the retired `superseded/` plan onto `main` and tearing down the lane) when `integrate_lane_branch` is `runner_shared.integrate_lane_branch` directly, as well as on the 4-argument host-wrapper path.
3. **`CHANGELOG.md` (`E-03`)**:
   - Add one `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with no em or en dashes.

## Deferred / out of scope (with reason)

none

## Scope check

- Over-scope: none. Deliberate non-goals excluded from this plan:
  - Changing `run_checked=globals()["run_checked"]` call sites inside `agent_workflows/runner_shared.py::execute_item_core` outside `integrate_retired_lane` (outside backlog item `97gag-fem33`'s scope).
  - Modifying `integrate_under_repository_lock`, `_resolved_main_tip` (which intentionally keeps its `_run_git` fallback for callers such as the out-of-band `integrate` verb where `run_checked` is `None`), `integrate_lane_branch`, or `build_lane_outcome`.
  - Changing `integrate_verified_split_lane` (already uses `_default_run_checked = functools.partial(run_checked, env_builder=pinned_child_env)`).
- Under-scope: none. Both unbound `run_checked` pass-through sites inside `integrate_retired_lane` (`integrate_under_repository_lock` and the `_publish` `TypeError` fallback) are bound to `pinned_child_env`, and anti-vacuous behavioral tests verify both sites end to end.

## Required tests / validation

- Static type check: `python3 -m mypy agent_workflows/runner_shared.py` (must exit `0`).
- Targeted behavioral tests:
  - `python3 -m pytest -o addopts="" -v tests/test_inlane_retirement_lands.py` (every existing and newly added test passes).
  - `python3 -m pytest -o addopts="" tests/test_inlane_retirement_lands.py tests/test_unmeasured_refusal_console.py tests/test_concurrent_driver_guard.py` (zero failures).
- Repository core test suite: bare `python3 -m pytest` (zero failures; do not pass `-n0`, extra `-q`, or `-p no:randomly`).
- Metadata integrity check: `aw check meta` (must exit `0`).

## Spec / documentation sync

- `CHANGELOG.md`: updated in `E-03` with one `- Fixed:` entry under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`.
- User-facing Command-Line Interface (CLI) documentation and specifications: N/A, because this bug fix restores the documented internal `pinned_child_env` binding inside `agent_workflows/runner_shared.py::integrate_retired_lane` without changing CLI flags, output contracts, or lifecycle semantics.

## Open questions

none

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/runner_shared.py` confirming `integrate_retired_lane` defines `_default_run_checked = functools.partial(run_checked, env_builder=pinned_child_env)` and passes `run_checked=_default_run_checked` to both `_publish`'s `TypeError` fallback and `integrate_under_repository_lock`, with no changes outside `integrate_retired_lane`.
  - Observed evidence:
    - `git diff -- agent_workflows/runner_shared.py`:
      ```diff
      diff --git a/agent_workflows/runner_shared.py b/agent_workflows/runner_shared.py
      index 31f8ffddb..ee4d47e88 100644
      --- a/agent_workflows/runner_shared.py
      +++ b/agent_workflows/runner_shared.py
      @@ -56556,6 +56556,8 @@ def integrate_retired_lane(
               state, run_dir, item, suite_check=run_suite_check
           )

      +    _default_run_checked = functools.partial(run_checked, env_builder=pinned_child_env)
      +
           def _publish(_item: Any, _handle: Any) -> tuple[bool, str, str]:
               try:
                   return integrate_lane_branch(repo, _handle, _item["id6"], val_runner)
      @@ -56566,7 +56568,7 @@ def integrate_retired_lane(
                       _item["id6"],
                       val_runner,
                       host_label=host_labels.command,
      -                run_checked=globals()["run_checked"],
      +                run_checked=_default_run_checked,
                       action_kind="execute",
                   )

      @@ -56578,7 +56580,7 @@ def integrate_retired_lane(
               holder_label=integration_lock_holder_label(state),
               integrate=_publish,
               progress=integration_lock_progress_reporter(),
      -        run_checked=globals()["run_checked"],
      +        run_checked=_default_run_checked,
           )
           _record_lane_ending_facts(
               attempt, work_dir, git_head_fn=git_head, git_status_fn=git_status
      ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the complete output of `python3 -m pytest -o addopts="" -v tests/test_inlane_retirement_lands.py` showing every existing test and the new behavioral regression tests PASSED (covering direct `runner_shared.integrate_lane_branch` execution returning `RETIRED_STATUS`, landing the `superseded/` plan on `main`, tearing down the lane, recording non-empty `main_tip_in_lock == pre_merge_head`, and observing `runner_shared.run_checked` called with `env_builder=runner_shared.pinned_child_env` for both `git rev-parse HEAD` and `build_lane_outcome` commands, plus the 4-argument host-wrapper path).
  - Observed evidence:
    - `python3 -m pytest -o addopts="" -v tests/test_inlane_retirement_lands.py` (exit 0):
      ```text
      Using --randomly-seed=3315457700
      collected 12 items

      tests/test_inlane_retirement_lands.py::InLaneRetirementBacklogCloseTests::test_case_1_success_arm PASSED [  8%]
      tests/test_inlane_retirement_lands.py::InLaneRetirementBacklogCloseTests::test_case_2_failure_arm PASSED [ 16%]
      tests/test_inlane_retirement_lands.py::InLaneRetirementBacklogCloseTests::test_case_4_refusing_shape_unchanged PASSED [ 25%]
      tests/test_inlane_retirement_lands.py::InLaneRetirementBacklogCloseTests::test_case_3_missing_guard PASSED [ 33%]
      tests/test_inlane_retirement_lands.py::InLaneRetirementLandsTests::test_verified_retirement_lands_on_main_without_finalize PASSED [ 41%]
      tests/test_inlane_retirement_lands.py::InLaneRetirementLandsTests::test_unverified_retirement_does_not_land PASSED [ 50%]
      tests/test_inlane_retirement_lands.py::RetiredLaneReintegrationTests::test_finish_records_retired_not_executed PASSED [ 58%]
      tests/test_inlane_retirement_lands.py::RetiredLaneReintegrationTests::test_retired_lane_reintegrates_and_is_marked_retired PASSED [ 66%]
      tests/test_inlane_retirement_lands.py::IntegrateRetiredLaneBoundEnvTests::test_direct_integrate_lane_branch_fallback_uses_bound_pinned_child_env PASSED [ 75%]
      tests/test_inlane_retirement_lands.py::IntegrateRetiredLaneBoundEnvTests::test_four_arg_host_wrapper_resolves_main_tip_via_bound_pinned_child_env PASSED [ 83%]
      tests/test_inlane_retirement_lands.py::InLaneRetirementLandsTests::test_retired_never_satisfies_an_executed_edge PASSED [ 91%]
      tests/test_inlane_retirement_lands.py::InLaneRetirementLandsTests::test_hand_retirement_receives_fix_it_turn PASSED [100%]
      ============================== SLOW TESTS REPORT ===============================

      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ============================= 12 passed in 13.55s ==============================
      ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste `git diff -- CHANGELOG.md` confirming the single `- Fixed:` entry under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with no em or en dashes; paste the exact command and exit-0 output of `python3 -m mypy agent_workflows/runner_shared.py`, the targeted pytest command summary, the bare `python3 -m pytest` summary line, and `aw check meta` exit-0 output.
  - Observed evidence:
    - `git diff -- CHANGELOG.md`:
      ```diff
      diff --git a/CHANGELOG.md b/CHANGELOG.md
      index 724d10806..afbe2da5d 100644
      --- a/CHANGELOG.md
      +++ b/CHANGELOG.md
      @@ -24,6 +24,8 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

       Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

      +- Fixed: `agent_workflows/runner_shared.py::integrate_retired_lane` now binds `functools.partial(run_checked, env_builder=pinned_child_env)` (matching `integrate_verified_split_lane`) for both `integrate_under_repository_lock` and the `_publish` `TypeError` fallback, so resolving `main_tip_in_lock` and calling `runner_shared.integrate_lane_branch` directly execute git commands with the pinned child environment instead of raising `TypeError` (backlog `97gag-fem33`).
      +
       - Fixed: `agent_workflows/check_engine.py::check_scope_drift` now honors non-empty per-path justifications recorded in a begin receipt's `scope_justifications` map (extracted via `agent_workflows/ipd_lifecycle.py::scope_reasons_from_receipt` and matched by exact normalized repo-relative path), so out-of-scope paths justified with `aw commit --scope-reason` no longer trigger false `check.scope-drift` errors in `aw check`, `agent_workflows/hooks/precommit_scope_gate.py`, or subsequent `aw commit` calls while unjustified paths still fail closed at `error` severity and remain subject to permanent attestation at `aw ipd finalize`.
      ```
    - `python3 -m mypy agent_workflows/runner_shared.py` (exit 0):
      ```text
      Success: no issues found in 1 source file
      ```
    - `python3 -m pytest -o addopts="" -v tests/test_inlane_retirement_lands.py tests/test_unmeasured_refusal_console.py tests/test_concurrent_driver_guard.py` (exit 0):
      ```text
      Using --randomly-seed=72821939
      collected 47 items
      ...
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ============================= 47 passed in 21.64s ==============================
      ```
    - `python3 -m pytest` (bare core suite; 0 test failures, exit 1 solely on pre-existing 30s core-tier wall-time budget tracked in backlog `90kuc-tit99`, host 1-minute load average 6.34 on 12 CPUs):
      ```text
      4670 passed, 1 skipped, 11 warnings in 94.92s (0:01:34)
      ```
    - `aw suite` (core suite with `AW_CORE_BUDGET_ENFORCE=0`, exit 0):
      ```text
      4670 passed, 1 skipped, 11 warnings in 75.71s (0:01:15)
      ```
    - `aw check meta` (exit 0):
      ```text
      0 metadata drift findings across 3970 record(s)
      ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (status `approved` in `aw show 76hox-ham37`). Open questions: none open. Scope fence (declared in `.aw/records/meta/76hox-ham37.jsonl`): `agent_workflows/runner_shared.py`, `tests/test_inlane_retirement_lands.py`, `CHANGELOG.md`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` in the two-way scope reconciliation at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste actual runner and command output for every verification claimed in `V-01` through `V-03`; never claim tests or checks passed without running them. Commit only this plan's changed files path-scoped via `aw commit 76hox-ham37 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`; never push without explicit human authorization. Lifecycle transition: under a managed runner lane (`aw oc run` / `aw agy run`), the runner owns `aw ipd begin` and `aw ipd finalize` across the lane lifecycle; outside a managed runner lane, execute in an isolated git worktree under `aw ipd begin` -> `E-01`..`E-03` -> independent `V-01`..`V-03` verification -> `aw ipd finalize 76hox-ham37 --actor <agent/model> --message <summary> --apply` (never move the plan to `executed/` with raw `git mv`).
