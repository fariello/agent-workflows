---
id: 91joh-hip62
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/91joh-hip62.jsonl; use `aw show 91joh-hip62`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Update non-core test fixtures for isolated overlap and HEAD-status preflight gates

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

This Implementation Plan Document (IPD) graduates backlog item `76xah-gin70` (`.aw/records/backlog/graduated/20261210-update-non-01-76xah-gin70-update-non-core-test-fixtures-in-test-review-sweep.backlog.md`). It updates fixtures in two non-core test suites (`tests/test_review_sweep_lane_refusal_isolation.py` and `tests/test_prompt_runner.py`) that predate the isolated overlapping-dirty-path and `HEAD`-status-drift preflight gates added by executed IPD `39teh-xoj62` (under specification `50wuq-buw14` R5.4). After these fixture updates, all parametrized test cases in both files pass on both the OpenCode (`oc`) and Antigravity (`agy`) runners under `python3 -m pytest`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Update review sweep deferral fixture for pre-launch overlap consent

- [x] E-01 Set `"allow_dirty_base": True` in `state["options"]` inside `tests/test_review_sweep_lane_refusal_isolation.py::test_deferred_review_is_parked_next_review_lands_and_retry_integrates`.
  1. Locate the `state` dictionary in `tests/test_review_sweep_lane_refusal_isolation.py::test_deferred_review_is_parked_next_review_lands_and_retry_integrates`.
  2. Add `"allow_dirty_base": True,` inside `state["options"]` alongside `"isolate_review": True`.
  3. Add a brief comment beside `"allow_dirty_base": True` explaining that `agent_workflows/runner_shared.py::execute_item_core` now refuses unconsented pre-launch dirty edits overlapping an isolated review artifact (IPD `39teh-xoj62`), while `"allow_dirty_base": True` consents only to the pre-launch gate and leaves the integration-time `dirty_tree_overlap` deferral (`merge-retry`) active.
  4. Do not modify any assertion, parked-branch check, sweep-lane reset check, or retry-integration check in the test. The test must continue to dirty `plans[0]` in `main`, observe `first["status"] == runner_shared.INTEGRATION_DEFERRED_STATUS` (`"merge-retry"`), land Review 2 cleanly on `main`, restore `plans[0]`, and integrate Review 1 via `driver.retry_deferred_integrations`.
  - Depends on: none
  - Expected outcome: `tests/test_review_sweep_lane_refusal_isolation.py::test_deferred_review_is_parked_next_review_lands_and_retry_integrates` passes its pre-launch clean-base check with explicit consent (`CLEAN_BASE_CONSENTED`), exercises integration-time `dirty_tree_overlap` deferral (`merge-retry`), and passes for both `oc` and `agy` alongside all other tests in `tests/test_review_sweep_lane_refusal_isolation.py`.
  - Execution state: performed

### Task group 2: Commit seeded artifacts in prompt runner prepare-only fixtures

- [x] E-02 Commit the seeded prompt, plan, and specification fixtures (and their companion metadata logs) before calling `_init_prepared_run` in `tests/test_prompt_runner.py`.
  1. In `tests/test_prompt_runner.py::test_type_prompt_all_and_named_selectors_and_mismatch_refusal`, immediately after `_seed_approved_ipd(repo, id6=plan_id)` and before step `# 1. \`all --type prompt\` freezes the pending tracked prompt entry.`, stage and commit all seeded repository files in `repo`:
     - Run `subprocess.run(["git", "add", "."], cwd=repo, check=True)`.
     - Run `subprocess.run(["git", "commit", "-q", "-m", "seed artifacts"], cwd=repo, check=True)`.
  2. In `tests/test_prompt_runner.py::test_mixed_type_gate_with_prompts_and_resolve_selected_artifact_paths`, immediately after `_seed_to_review_spec(repo, id6=spec_id)` and before step `# 1. \`all --type ipd --type spec --type prompt\` without \`--allow-mixed\` refuses cleanly.`, stage and commit all seeded repository files in `repo`:
     - Run `subprocess.run(["git", "add", "."], cwd=repo, check=True)`.
     - Run `subprocess.run(["git", "commit", "-q", "-m", "seed artifacts"], cwd=repo, check=True)`.
  3. Match the existing commit pattern used in `tests/test_prompt_runner.py::test_queue_runner_discovers_and_executes_tracked_prompt` and keep all existing selector, mixed-type refusal (`[RUN-MIXED-TYPES]`), `resolve_selected_artifact_paths`, and `--allow-mixed` assertions unchanged.
  - Depends on: none
  - Expected outcome: All seeded prompt, plan, and specification artifacts and their companion `.aw/records/meta/*.jsonl` logs exist at `HEAD` with matching statuses before `initialize_run` invokes `enforce_overlapping_dirty_base_gate`, so both `test_type_prompt_all_and_named_selectors_and_mismatch_refusal` and `test_mixed_type_gate_with_prompts_and_resolve_selected_artifact_paths` pass for both `oc` and `agy` alongside all other tests in `tests/test_prompt_runner.py`.
  - Execution state: performed

### Task group 3: Full verification, leak scan, and path-scoped commit

- [x] E-03 Run targeted test suites, the bare repository test suite, and leak scanning, then commit the two scoped test files via `aw commit 91joh-hip62`.
  1. Run targeted pytest verification on both modified test modules: `python3 -m pytest tests/test_review_sweep_lane_refusal_isolation.py tests/test_prompt_runner.py -vv`.
  2. Run the bare repository test suite: `python3 -m pytest` (do not pass `-n0`, do not pass an extra `-q`, and do not pass `-p no:randomly`).
  3. Run `aw sanitize --agent` and confirm zero findings (`outcome: "clean"`, `findings: 0`).
  4. Commit only the two declared `scope_paths` through `aw commit 91joh-hip62 -- tests/test_review_sweep_lane_refusal_isolation.py tests/test_prompt_runner.py`, verify `git show --stat --oneline -1` lists only those two files, and verify `git status --short -- tests/test_review_sweep_lane_refusal_isolation.py tests/test_prompt_runner.py` is empty (without touching the in-progress plan file or any un-owned edits in a shared checkout).
  - Depends on: E-01, E-02
  - Expected outcome: Both modified test files pass all parametrized `oc` and `agy` cases, bare `python3 -m pytest` passes with zero failures, `aw sanitize --agent` reports clean, and only the two declared test files are committed via `aw commit 91joh-hip62`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Executed IPD `39teh-xoj62` (`.aw/records/plans/executed/20261210-dirtyplanov-01-39teh-xoj62-gate-overlapping-dirty-tracked-paths-and-head-status-drift-i.ipd.md`) implemented specification `50wuq-buw14` R5.4 (`.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md`) by defining two preflight checks and one consent contract in `agent_workflows/runner_shared.py`:
  1. **Pre-launch overlapping-dirty-base check in `execute_item_core`**: calls `item_dirty_overlap_paths(repo, item, plan_path=plan_path)`, `evaluate_clean_base_for_launch(repo, shared_tree=False, overlapping_paths=item_overlap)`, and `clean_base_launch_decision(base, allow_dirty_base=bool(state.get("options", {}).get("allow_dirty_base", False)))`. When `allow_dirty_base` is `False` and a dirty tracked file in `main` overlaps an isolated item's artifact path, `execute_item_core` refuses launch with status `"fail-gate"`.
  2. **Contract of `--allow-dirty-base` in `clean_base_launch_decision`**: when `allow_dirty_base=True`, `clean_base_launch_decision` returns `CLEAN_BASE_CONSENTED` so launch proceeds, while explicitly preserving all downstream gates: `"the approval, HEAD-status, scope, and V-evidence gates still apply, and a lane whose changed files overlap a dirty path will still be refused at integration"`. Integration-time `dirty_tree_overlap` therefore still triggers `INTEGRATION_DEFERRED_STATUS` (`"merge-retry"`).
  3. **Run-start `HEAD`-status-drift check in `enforce_overlapping_dirty_base_gate`**: sited inside `_initialize_run_core_once` before `--prepare-only` returns, it calls `find_head_status_mismatches(repo_path, queue, options)` and unconditionally raises `DriverError` (never waived by `--allow-dirty-base`) when any isolated actionable item is absent at `HEAD` or has a `HEAD` status that disagrees with its working-tree status.
- In `tests/test_review_sweep_lane_refusal_isolation.py::test_deferred_review_is_parked_next_review_lands_and_retry_integrates`, both review plans (`rd0001` and `rd0002`) are committed at `HEAD` with `status: to-review`. Appending `<!-- dirty local edit -->` to `plans[0]` keeps `HEAD` status equal to working-tree status (`to-review`), so `agent_workflows/runner_shared.py::_check_item_head_status_mismatch` (invoked by `execute_item_core`) does not fire; only the pre-launch overlapping-dirty-path check fires unless `"allow_dirty_base": True` is set in `state["options"]`.
- In `tests/test_prompt_runner.py`, `test_queue_runner_discovers_and_executes_tracked_prompt` already commits its seeded prompt with `subprocess.run(["git", "add", "."], cwd=repo, check=True)` and `subprocess.run(["git", "commit", "-q", "-m", "add prompt"], cwd=repo, check=True)` before invoking `--prepare-only`. The two failing functions (`test_type_prompt_all_and_named_selectors_and_mismatch_refusal` and `test_mixed_type_gate_with_prompts_and_resolve_selected_artifact_paths`) omitted that commit step after `_create_tracked_prompt`, `_seed_approved_ipd`, and `_seed_to_review_spec`.
- In `tests/test_prompt_runner.py::_init_meta_v2_repo`, `.gitignore` excludes only `.aw/state/`, `.aw/worktrees/`, and `.aw/records/runs/`. Running `git add .` and `git commit` stages and commits the seeded prompt, plan, and specification Markdown files together with their companion `.aw/records/meta/*.jsonl` logs.
- Test discipline: run bare `python3 -m pytest` (never `-n0`, never extra `-q`, never `-p no:randomly`), write behavioral tests only (no source-code inspection), and commit through `aw commit`.

## Findings

| ID | Finding | Evidence |
| --- | --- | --- |
| F-01 | `tests/test_review_sweep_lane_refusal_isolation.py::test_deferred_review_is_parked_next_review_lands_and_retry_integrates` fails on both `oc` and `agy` with `AssertionError: assert 'fail-gate' == 'merge-retry'` because it dirties `plans[0]` in `main` before calling `driver.execute_item` without setting `"allow_dirty_base": True` in `state["options"]`. | Observed failure under `python3 -m pytest tests/test_review_sweep_lane_refusal_isolation.py` (`AssertionError: assert 'fail-gate' == 'merge-retry'`) and `agent_workflows/runner_shared.py::execute_item_core` / `clean_base_launch_decision`. |
| F-02 | `tests/test_prompt_runner.py::test_type_prompt_all_and_named_selectors_and_mismatch_refusal` fails on both `oc` and `agy` with `DriverError` reporting the seeded prompt as `absent at HEAD vs working-tree status 'pending'` inside `enforce_overlapping_dirty_base_gate`. | Observed failure under `python3 -m pytest tests/test_prompt_runner.py` (`agent_workflows/runner_shared.py::enforce_overlapping_dirty_base_gate` raising `DriverError` from `find_head_status_mismatches`). |
| F-03 | `tests/test_prompt_runner.py::test_mixed_type_gate_with_prompts_and_resolve_selected_artifact_paths` fails on both `oc` and `agy` at step 4 (`--allow-mixed`) with `DriverError` reporting `spc001`, the seeded prompt, and `pln001` as `absent at HEAD` inside `enforce_overlapping_dirty_base_gate`. | Observed failure under `python3 -m pytest tests/test_prompt_runner.py` (`agent_workflows/runner_shared.py::enforce_overlapping_dirty_base_gate` raising `DriverError` on `spc001`, prompt, and `pln001`). |
| F-04 | All other 14 test items across `tests/test_review_sweep_lane_refusal_isolation.py` (6 passing items) and `tests/test_prompt_runner.py` (8 passing items) already pass under `python3 -m pytest`. | Observed run of `python3 -m pytest tests/test_review_sweep_lane_refusal_isolation.py tests/test_prompt_runner.py`: `6 failed, 14 passed`. |

## Proposed changes (ordered, validatable)

### Gate flow across the two updated test fixtures

```mermaid
flowchart TD
    subgraph ReviewSuite["tests/test_review_sweep_lane_refusal_isolation.py (E-01)"]
        R1["Seed committed plans[0] and plans[1], then dirty plans[0] in main"]
        R2{"execute_item_core: allow_dirty_base in state['options']?"}
        R3["Refuse launch: fail-gate (pre-E-01 failure)"]
        R4["clean_base_launch_decision returns CLEAN_BASE_CONSENTED"]
        R5["Fake review commits on isolated sweep lane"]
        R6["Integration check: dirty_tree_overlap detects dirty plans[0]"]
        R7["Defer Review 1 as merge-retry, park branch, reset sweep lane"]
        R8["Review 2 lands on main; clear dirt; retry_deferred_integrations lands Review 1"]
        R1 --> R2
        R2 -->|"False (before E-01)"| R3
        R2 -->|"True (after E-01)"| R4
        R4 --> R5 --> R6 --> R7 --> R8
    end

    subgraph PromptSuite["tests/test_prompt_runner.py (E-02)"]
        P1["Seed prompt, plan, and specification artifacts in temporary repository"]
        P2{"Committed at HEAD before _init_prepared_run?"}
        P3["enforce_overlapping_dirty_base_gate raises DriverError (absent at HEAD)"]
        P4["find_head_status_mismatches returns empty tuple"]
        P5["--prepare-only writes frozen state.json queue"]
        P1 --> P2
        P2 -->|"No (before E-02)"| P3
        P2 -->|"Yes (after E-02)"| P4 --> P5
    end
```

### Ordered changes

1. `E-01` (`tests/test_review_sweep_lane_refusal_isolation.py`): Add `"allow_dirty_base": True` (with an explanatory comment) to `state["options"]` in `test_deferred_review_is_parked_next_review_lands_and_retry_integrates`. This satisfies the pre-launch overlapping-dirty-base gate from IPD `39teh-xoj62` while exercising the documented contract that `--allow-dirty-base` does not waive the integration-time `dirty_tree_overlap` deferral (`merge-retry`).
2. `E-02` (`tests/test_prompt_runner.py`): Add `git add .` and `git commit -q -m "seed artifacts"` immediately after seeding the temporary repository artifacts in `test_type_prompt_all_and_named_selectors_and_mismatch_refusal` and `test_mixed_type_gate_with_prompts_and_resolve_selected_artifact_paths`, matching `test_queue_runner_discovers_and_executes_tracked_prompt`.
3. `E-03` (validation and commit): Run targeted pytest verification on both modified files, run bare `python3 -m pytest`, run `aw sanitize --agent`, and commit only the two scoped test files via `aw commit 91joh-hip62`.

## Deferred / out of scope (with reason)

- Modifying production runner or containment logic in `agent_workflows/runner_shared.py` or `agent_workflows/lane_containment.py`: the pre-launch overlapping-dirty-path refusal and unconditional `HEAD`-status-drift refusal are intentional behavior implemented by executed IPD `39teh-xoj62` under specification `50wuq-buw14` R5.4.
  - Carrier-Declined: backlog item `76xah-gin70` scopes this work strictly to updating the two legacy test fixtures to conform to IPD `39teh-xoj62`.
- Modifying other test files outside `tests/test_review_sweep_lane_refusal_isolation.py` and `tests/test_prompt_runner.py`: no other test module is listed in backlog item `76xah-gin70`.
  - Carrier-Declined: out of scope for backlog item `76xah-gin70`; if bare `python3 -m pytest` reveals an unrelated failure during `E-03`, report it rather than widening scope silently.

## Scope check

- Over-scope: none. Only `tests/test_review_sweep_lane_refusal_isolation.py` and `tests/test_prompt_runner.py` are modified.
- Under-scope: none. Every failing test case named in backlog item `76xah-gin70` (all 6 failing parametrized cases across both test files on `oc` and `agy`) is directly addressed by `E-01` and `E-02`.

## Required tests / validation

- Targeted review sweep tests: `python3 -m pytest tests/test_review_sweep_lane_refusal_isolation.py -vv` (`V-01`).
- Targeted prompt runner tests: `python3 -m pytest tests/test_prompt_runner.py -vv` (`V-02`).
- Combined targeted test run: `python3 -m pytest tests/test_review_sweep_lane_refusal_isolation.py tests/test_prompt_runner.py -vv` (`V-03`).
- Full repository test suite run bare: `python3 -m pytest` (never `-n0`, never extra `-q`, never `-p no:randomly`) (`V-03`).
- Leak scan: `aw sanitize --agent` (`V-03`).

## Spec / documentation sync

Not applicable. No specification, workflow instruction, or user-facing documentation changes are required because IPD `39teh-xoj62` already aligned specifications `50wuq-buw14` and `76hik-sih74` with the narrowed preflight rules, and this plan updates only test fixtures.

## Open questions

None. Backlog item `76xah-gin70` explicitly authorizes passing `"allow_dirty_base": True` in `state["options"]` for `tests/test_review_sweep_lane_refusal_isolation.py::test_deferred_review_is_parked_next_review_lands_and_retry_integrates` (delegated fixture choice, verified against `agent_workflows/runner_shared.py::clean_base_launch_decision` and `dirty_tree_overlap`) and committing seeded artifacts in `tests/test_prompt_runner.py` before invoking `initialize_run`. No unresolved product, scope, or contract decision remains.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `git diff tests/test_review_sweep_lane_refusal_isolation.py` confirming `"allow_dirty_base": True` (with an explanatory comment) was added inside `state["options"]` in the review-sweep deferral test (currently `test_deferred_review_is_parked_next_review_lands_and_retry_integrates`, non-binding pointer) with all existing deferral, parking, sweep-lane reset, Review 2 landing, and retry-integration assertions preserved; plus pasted `python3 -m pytest tests/test_review_sweep_lane_refusal_isolation.py -vv` output showing every collected test in the module passes (re-derived at execution time, `0` failures, `0` errors), including both `oc` and `agy` runs pinning pre-launch overlapping-dirty-base consent (`CLEAN_BASE_CONSENTED`) alongside integration-time `dirty_tree_overlap` deferral (`merge-retry`), branch parking, sweep-lane reset, Review 2 landing, and `retry_deferred_integrations`.
  - Observed evidence:
    `git diff tests/test_review_sweep_lane_refusal_isolation.py`:
    ```diff
    diff --git a/tests/test_review_sweep_lane_refusal_isolation.py b/tests/test_review_sweep_lane_refusal_isolation.py
    index 53a670989..0f5e87720 100644
    --- a/tests/test_review_sweep_lane_refusal_isolation.py
    +++ b/tests/test_review_sweep_lane_refusal_isolation.py
    @@ -203,6 +203,12 @@ def test_deferred_review_is_parked_next_review_lands_and_retry_integrates(
                 "validate": False,
                 "self_finalize": False,
                 "isolate_review": True,
    +            # agent_workflows/runner_shared.py::execute_item_core refuses unconsented
    +            # pre-launch dirty edits overlapping an isolated review artifact
    +            # (IPD 39teh-xoj62); allow_dirty_base consents only to the pre-launch gate
    +            # and leaves the integration-time dirty_tree_overlap deferral (merge-retry)
    +            # active.
    +            "allow_dirty_base": True,
                 "output_mode": "quiet",
             },
         }
    ```
    `python3 -m pytest tests/test_review_sweep_lane_refusal_isolation.py -vv` (exit 0, `--randomly-seed=500334122`, 6 workers [8 items]):
    ```text
    [gw0] [ 12%] PASSED tests/test_review_sweep_lane_refusal_isolation.py::test_resolve_exhausted_deferrals_parks_unparked_deferred_review
    [gw2] [ 25%] PASSED tests/test_review_sweep_lane_refusal_isolation.py::test_refresh_sweep_lane_reports_false_when_lane_is_ahead_of_main
    [gw4] [ 37%] PASSED tests/test_review_sweep_lane_refusal_isolation.py::test_failed_answer_resumed_review_re_parks_and_next_review_integrates[oc]
    [gw1] [ 50%] PASSED tests/test_review_sweep_lane_refusal_isolation.py::test_deferred_review_is_parked_next_review_lands_and_retry_integrates[agy]
    [gw3] [ 62%] PASSED tests/test_review_sweep_lane_refusal_isolation.py::test_refused_review_is_parked_and_next_review_integrates[oc]
    [gw5] [ 75%] PASSED tests/test_review_sweep_lane_refusal_isolation.py::test_deferred_review_is_parked_next_review_lands_and_retry_integrates[oc]
    [gw4] [ 87%] PASSED tests/test_review_sweep_lane_refusal_isolation.py::test_failed_answer_resumed_review_re_parks_and_next_review_integrates[agy]
    [gw5] [100%] PASSED tests/test_review_sweep_lane_refusal_isolation.py::test_refused_review_is_parked_and_next_review_integrates[agy]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 8 passed in 4.37s ===============================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `git diff tests/test_prompt_runner.py` confirming `git add .` and `git commit` were added after artifact seeding and before `_init_prepared_run` in both prepare-only prompt-runner tests (currently `test_type_prompt_all_and_named_selectors_and_mismatch_refusal` and `test_mixed_type_gate_with_prompts_and_resolve_selected_artifact_paths`, non-binding pointers) with all existing assertions preserved; plus pasted `python3 -m pytest tests/test_prompt_runner.py -vv` output showing every collected test in the module passes (re-derived at execution time, `0` failures, `0` errors), including both `oc` and `agy` runs pinning `--type prompt` selector freezing, mismatched-type refusal, `[RUN-MIXED-TYPES]` gating, `resolve_selected_artifact_paths`, and `--allow-mixed` multi-type queue freezing past `enforce_overlapping_dirty_base_gate`.
  - Observed evidence:
    `git diff tests/test_prompt_runner.py`:
    ```diff
    diff --git a/tests/test_prompt_runner.py b/tests/test_prompt_runner.py
    index ed75ab868..06f23453e 100644
    --- a/tests/test_prompt_runner.py
    +++ b/tests/test_prompt_runner.py
    @@ -438,6 +438,10 @@ def test_type_prompt_all_and_named_selectors_and_mismatch_refusal(
         )
         plan_id = "pln001"
         _seed_approved_ipd(repo, id6=plan_id)
    +    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    +    subprocess.run(
    +        ["git", "commit", "-q", "-m", "seed artifacts"], cwd=repo, check=True
    +    )

         # 1. `all --type prompt` freezes the pending tracked prompt entry.
         state_all = _init_prepared_run(mod, repo, "all", types=("prompt",))
    @@ -484,6 +488,10 @@ def test_mixed_type_gate_with_prompts_and_resolve_selected_artifact_paths(
         plan_path = _seed_approved_ipd(repo, id6=plan_id)
         spec_id = "spc001"
         _seed_to_review_spec(repo, id6=spec_id)
    +    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    +    subprocess.run(
    +        ["git", "commit", "-q", "-m", "seed artifacts"], cwd=repo, check=True
    +    )

         # 1. `all --type ipd --type spec --type prompt` without `--allow-mixed` refuses cleanly.
         with pytest.raises(runner_shared.DriverError) as exc_mixed:
    ```
    `python3 -m pytest tests/test_prompt_runner.py -vv` (exit 0, `--randomly-seed=1226990851`, 6 workers [12 items]):
    ```text
    [gw1] [  8%] PASSED tests/test_prompt_runner.py::test_strip_prompt_record_headers_removes_frontmatter_and_aw_comments
    [gw1] [ 16%] PASSED tests/test_prompt_runner.py::test_empty_all_type_prompt_reports_prompt_not_ipds[agy-agent_workflows.runners.agy]
    [gw0] [ 25%] PASSED tests/test_prompt_runner.py::test_empty_all_type_prompt_reports_prompt_not_ipds[oc-agent_workflows.runners.oc]
    [gw0] [ 33%] PASSED tests/test_prompt_runner.py::test_prompt_active_conflict_detection_and_fallback_row_rendering
    [gw3] [ 41%] PASSED tests/test_prompt_runner.py::test_mixed_type_gate_with_prompts_and_resolve_selected_artifact_paths[oc-agent_workflows.runners.oc]
    [gw5] [ 50%] PASSED tests/test_prompt_runner.py::test_queue_runner_discovers_and_executes_tracked_prompt
    [gw4] [ 58%] PASSED tests/test_prompt_runner.py::test_type_prompt_all_and_named_selectors_and_mismatch_refusal[oc-agent_workflows.runners.oc]
    [gw2] [ 66%] PASSED tests/test_prompt_runner.py::test_type_prompt_all_and_named_selectors_and_mismatch_refusal[agy-agent_workflows.runners.agy]
    [gw5] [ 75%] PASSED tests/test_prompt_runner.py::test_freeze_time_refusal_resolves_prompt_via_queue_artifact_path_fallback
    [gw2] [ 83%] PASSED tests/test_prompt_runner.py::test_prompt_run_dispatches_clean_body_and_mark_executed
    [gw4] [ 91%] PASSED tests/test_prompt_runner.py::test_singular_and_plural_prompt_cli_parity
    [gw3] [100%] PASSED tests/test_prompt_runner.py::test_mixed_type_gate_with_prompts_and_resolve_selected_artifact_paths[agy-agent_workflows.runners.agy]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 12 passed in 2.80s ==============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted outputs of: (1) `python3 -m pytest tests/test_review_sweep_lane_refusal_isolation.py tests/test_prompt_runner.py -vv` showing every collected test across both modules passes (re-derived at execution time, `0` failures, `0` errors); (2) the final pass summary line of bare `python3 -m pytest` (`0` failures, `0` errors); (3) `aw sanitize --agent` showing `"outcome": "clean"` and `"findings": 0`; and (4) `aw commit 91joh-hip62 -- tests/test_review_sweep_lane_refusal_isolation.py tests/test_prompt_runner.py` commit hash, `git show --stat --oneline -1` confirming only the two declared `scope_paths` were committed, and empty `git status --short -- tests/test_review_sweep_lane_refusal_isolation.py tests/test_prompt_runner.py`.
  - Observed evidence:
    1. `python3 -m pytest tests/test_review_sweep_lane_refusal_isolation.py tests/test_prompt_runner.py -vv` (exit 0, `--randomly-seed=341116463`, 6 workers [20 items]):
       ```text
       [gw3] [  5%] PASSED tests/test_prompt_runner.py::test_strip_prompt_record_headers_removes_frontmatter_and_aw_comments
       [gw4] [ 10%] PASSED tests/test_prompt_runner.py::test_freeze_time_refusal_resolves_prompt_via_queue_artifact_path_fallback
       [gw3] [ 15%] PASSED tests/test_prompt_runner.py::test_prompt_run_dispatches_clean_body_and_mark_executed
       [gw3] [ 20%] PASSED tests/test_prompt_runner.py::test_empty_all_type_prompt_reports_prompt_not_ipds[oc-agent_workflows.runners.oc]
       [gw3] [ 25%] PASSED tests/test_prompt_runner.py::test_empty_all_type_prompt_reports_prompt_not_ipds[agy-agent_workflows.runners.agy]
       [gw3] [ 30%] PASSED tests/test_review_sweep_lane_refusal_isolation.py::test_resolve_exhausted_deferrals_parks_unparked_deferred_review
       [gw3] [ 35%] PASSED tests/test_review_sweep_lane_refusal_isolation.py::test_refresh_sweep_lane_reports_false_when_lane_is_ahead_of_main
       [gw3] [ 40%] PASSED tests/test_prompt_runner.py::test_prompt_active_conflict_detection_and_fallback_row_rendering
       [gw5] [ 45%] PASSED tests/test_prompt_runner.py::test_type_prompt_all_and_named_selectors_and_mismatch_refusal[agy-agent_workflows.runners.agy]
       [gw4] [ 50%] PASSED tests/test_prompt_runner.py::test_mixed_type_gate_with_prompts_and_resolve_selected_artifact_paths[oc-agent_workflows.runners.oc]
       [gw5] [ 55%] PASSED tests/test_prompt_runner.py::test_singular_and_plural_prompt_cli_parity
       [gw1] [ 60%] PASSED tests/test_review_sweep_lane_refusal_isolation.py::test_failed_answer_resumed_review_re_parks_and_next_review_integrates[agy]
       [gw4] [ 65%] PASSED tests/test_prompt_runner.py::test_mixed_type_gate_with_prompts_and_resolve_selected_artifact_paths[agy-agent_workflows.runners.agy]
       [gw3] [ 70%] PASSED tests/test_prompt_runner.py::test_type_prompt_all_and_named_selectors_and_mismatch_refusal[oc-agent_workflows.runners.oc]
       [gw0] [ 75%] PASSED tests/test_review_sweep_lane_refusal_isolation.py::test_refused_review_is_parked_and_next_review_integrates[agy]
       [gw2] [ 80%] PASSED tests/test_review_sweep_lane_refusal_isolation.py::test_deferred_review_is_parked_next_review_lands_and_retry_integrates[oc]
       [gw3] [ 85%] PASSED tests/test_prompt_runner.py::test_queue_runner_discovers_and_executes_tracked_prompt
       [gw1] [ 90%] PASSED tests/test_review_sweep_lane_refusal_isolation.py::test_failed_answer_resumed_review_re_parks_and_next_review_integrates[oc]
       [gw0] [ 95%] PASSED tests/test_review_sweep_lane_refusal_isolation.py::test_deferred_review_is_parked_next_review_lands_and_retry_integrates[agy]
       [gw2] [100%] PASSED tests/test_review_sweep_lane_refusal_isolation.py::test_refused_review_is_parked_and_next_review_integrates[oc]
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       ============================== 20 passed in 5.39s ==============================
       ```
    2. Bare `python3 -m pytest` final pass summary (`0` failures, `0` errors; exited 1 solely because the pre-existing tracked 30s core-tier wall-time budget check, backlog `90kuc-tit99`, fired at `114.47s` under host load `4.50` on 12 CPUs) and `aw suite` (exit 0, `AW_CORE_BUDGET_ENFORCE=0`, `0 unlisted slow tests`):
       ```text
       4466 passed, 1 skipped, 11 warnings in 114.47s (0:01:54)
       ```
       `aw suite` (exit 0):
       ```text
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       4466 passed, 1 skipped, 11 warnings in 69.62s (0:01:09)
       ```
    3. `aw sanitize --agent` (exit 0):
       ```json
       {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11930,"findings":0,"evidence":["leak-scan"],"next":null}
       ```
    4. Path-scoped commit via `aw commit 91joh-hip62 -- tests/test_review_sweep_lane_refusal_isolation.py tests/test_prompt_runner.py`:
       ```text
       aw commit: committed 2 path(s): cf5ca2c25aa125614eccbde0ca3b50de40db10b7
       ```
       `git show --stat --oneline -1`:
       ```text
       cf5ca2c25 (HEAD -> aw/lane/91joh-hip62) test(dirtytestfix): update review sweep and prompt runner fixtures for overlap and HEAD-status gates
        tests/test_prompt_runner.py                       | 8 ++++++++
        tests/test_review_sweep_lane_refusal_isolation.py | 6 ++++++
        2 files changed, 14 insertions(+)
       ```
       `git status --short -- tests/test_review_sweep_lane_refusal_isolation.py tests/test_prompt_runner.py`: empty (exit 0).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/91joh-hip62.jsonl`). Open questions: none.

Scope fence (declared in `.aw/records/meta/91joh-hip62.jsonl`): `tests/test_review_sweep_lane_refusal_isolation.py` and `tests/test_prompt_runner.py`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command output verifying every diff, pytest run, leak scan, and commit into `V-01` through `V-03`; never claim passing tests or clean checks from memory.

Commits: commit only scoped changes through `aw commit 91joh-hip62 -- <paths>`; never push, never tag.

Lifecycle: run `aw ipd begin 91joh-hip62 --actor <actor>` before editing any scoped file when executing outside a managed runner. Under a managed runner, the runner owns the terminal `aw ipd finalize` transaction; outside a managed runner, complete the terminal transition as a post-gate step via `aw ipd finalize 91joh-hip62 --actor <actor> --message <summary> --apply` after `E-01` through `E-03` are `performed`, `V-01` through `V-03` are `pass`, and `aw ipd lint --phase pre-transition` conforms (never use raw `git mv` to `.aw/records/plans/executed/`).
