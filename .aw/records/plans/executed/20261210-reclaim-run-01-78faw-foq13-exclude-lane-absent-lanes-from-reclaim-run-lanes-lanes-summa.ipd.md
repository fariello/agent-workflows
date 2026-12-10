---
id: 78faw-foq13
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/78faw-foq13.jsonl; use `aw show 78faw-foq13`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Exclude LANE_ABSENT lanes from reclaim_run_lanes lanes_summary kept count

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix the run-end `state["lanes_summary"]` calculation in `agent_workflows/runner_shared.py::reclaim_lanes_on_interrupt` (invoked by `agent_workflows/runner_shared.py::reclaim_run_lanes`) recorded in graduated backlog item `31zen-nof97` (`.aw/records/backlog/graduated/20261210-reclaim-run-01-31zen-nof97-reclaim-run-lanes-absent-counted-kept.backlog.md`). After this Implementation Plan Document (IPD) executes, run-end lane reclamation excludes lanes whose inspected state is `worktree_lease.LANE_ABSENT` (already torn down before run end) from the `kept` count. When no present lanes remain at run end, it removes `state["lanes_summary"]`, so clean runs and resumed runs do not report already-removed lanes as `kept`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Exclude LANE_ABSENT lanes from run-end lanes_summary

- [x] E-01 Update `agent_workflows/runner_shared.py::reclaim_lanes_on_interrupt` so `mode == "run-end"` excludes `worktree_lease.LANE_ABSENT` lanes from `state["lanes_summary"]` and omits `state["lanes_summary"]` when no present lanes remain.
  - Depends on: none
  - Expected outcome:
    - At the early empty-list guard (`if not lanes:`) in `agent_workflows/runner_shared.py::reclaim_lanes_on_interrupt`, call `state.pop("lanes_summary", None)` when `mode == "run-end"` before returning `[]`, so a resumed run with no recorded lanes cannot retain a stale `lanes_summary` from an earlier run.
    - At the run-end summary block (`if mode == "run-end":`), filter to present lanes: `present_lanes = [lane for lane in lanes if lane.get("state") != worktree_lease.LANE_ABSENT]`.
    - When `present_lanes` is non-empty, compute `removed = sum(1 for lane in present_lanes if lane.get("action") == "reclaimed")` and `kept = sum(1 for lane in present_lanes if lane.get("action") != "reclaimed")`, and set `state["lanes_summary"] = f"lanes: {removed} removed, {kept} kept (aw lanes list)"`.
    - When `present_lanes` is empty, call `state.pop("lanes_summary", None)` so `state["lanes_summary"]` is absent (and any stale value from an earlier run before `--resume` is cleared) and `agent_workflows/runner_shared.py::run_queue_core` prints no `lanes:` line.
    - Keep the returned `lanes` list unchanged (it still contains every classified lane record, including `LANE_ABSENT` records).
    - Keep all existing behavior unchanged for `mode != "run-end"` (interrupt mode) and for present lanes whose disposition is `reclaimed`, `preserved`, `kept-by-operator`, `kept-for-fix-it`, `left-alone`, or `owned_by_other_live_process`.
  - Execution state: performed

### Task group 2: Behavioral regression tests, changelog entry, and full validation

- [x] E-02 Add black-box behavioral regression tests to `tests/test_lanes_prune.py` verifying run-end `lanes_summary` accounting for already-absent lanes, mixed present and absent lanes, and stale summary clearing.
  - Depends on: E-01
  - Expected outcome:
    - Add observable, black-box behavioral tests to `tests/test_lanes_prune.py` using temporary git repositories (`_init_repo`, `worktree_lease.allocate_worktree`, `worktree_lease.teardown_worktree`, and `runner_shared.reclaim_run_lanes`), asserting real `state` values, returned lane descriptors, emitted events, and git worktree/branch state (never inspect source code with `inspect`, `ast`, regex, or line counting).
    - Cover four scenarios:
      1. **All lanes already absent before run end**: allocate a lane with `worktree_lease.allocate_worktree`, tear down the worktree and branch with `worktree_lease.teardown_worktree(repo, handle, force=True)` (matching post-integration and `integrate_verified_split_lane` teardown), and call `runner_shared.reclaim_run_lanes(repo, run_dir, state)`. Assert the returned list contains one entry with `state == worktree_lease.LANE_ABSENT` and `action` unset (`None`), no worktree or lane branch remains on disk, and `"lanes_summary" not in state`.
      2. **Stale `lanes_summary` cleared when no present lanes remain**: pre-populate `state["lanes_summary"] = "lanes: 0 removed, 1 kept (aw lanes list)"` on (a) a run whose recorded lane is already `LANE_ABSENT` and (b) a run with zero recorded lanes (`queue=[]`, `lanes=[]`). Call `runner_shared.reclaim_run_lanes(repo, run_dir, state)` on each and assert `"lanes_summary" not in state`.
      3. **Mixed absent, reclaimed, and genuinely kept lanes**: in one run state include an already-torn-down `LANE_ABSENT` lane, a merged clean lane reclaimed at run end (`action == "reclaimed"`), an unmerged dirty lane preserved at run end (`action == "preserved"`), and a lane retained for a fix-it turn (`action == "kept-for-fix-it"` on a `queued` item with `recovery_next=True` and a matching `turn_correction` attempt). Call `runner_shared.reclaim_run_lanes(repo, run_dir, state)` and assert `state.get("lanes_summary") == "lanes: 1 removed, 2 kept (aw lanes list)"`, confirming the absent lane is excluded from `kept` while the reclaimed and kept lanes are counted accurately.
      4. **Mixed absent and reclaimed lanes with zero kept**: in one run state include an already-torn-down `LANE_ABSENT` lane and one merged clean lane reclaimed at run end. Call `runner_shared.reclaim_run_lanes(repo, run_dir, state)` and assert `state.get("lanes_summary") == "lanes: 1 removed, 0 kept (aw lanes list)"`.
  - Execution state: performed

- [x] E-03 Record the fix in `CHANGELOG.md` and run static type checks, targeted tests, the bare repository test suite, and metadata checks.
  - Depends on: E-01, E-02
  - Expected outcome:
    - Add one concise `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` stating that `agent_workflows/runner_shared.py::reclaim_lanes_on_interrupt` (called by `reclaim_run_lanes` across all runner hosts) now excludes already-absent `worktree_lease.LANE_ABSENT` lanes from the run-end `lanes_summary` kept count and omits (clearing any stale) `state["lanes_summary"]` when no present lanes remain at run end (backlog `31zen-nof97`). Use plain hyphens or colons and no em or en dashes.
    - Run `python3 -m mypy agent_workflows/runner_shared.py`, targeted pytest (`python3 -m pytest -o addopts="" -v tests/test_lanes_prune.py tests/test_empty_lane_answer_resume.py tests/test_lane_reclaim_decision_order.py`), bare `python3 -m pytest`, and `aw check meta`; confirm zero errors and zero test failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Single shared implementation across all four hosts**: All four runner hosts (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, and `agent_workflows/runners/kiro.py`) execute through `agent_workflows/runner_shared.py::run_queue_core`, which calls `agent_workflows/runner_shared.py::reclaim_run_lanes`, which delegates to `agent_workflows/runner_shared.py::reclaim_lanes_on_interrupt(..., mode="run-end")`. The host-level `oc.py::reclaim_run_lanes` and `agy.py::reclaim_run_lanes` wrappers also delegate directly to `runner_shared.reclaim_run_lanes`. Fixing `reclaim_lanes_on_interrupt` covers every host identically.
- **Single consumer of `state["lanes_summary"]`**: Searching `agent_workflows/` shows `state["lanes_summary"]` is written only in `agent_workflows/runner_shared.py::reclaim_lanes_on_interrupt` and read only in `agent_workflows/runner_shared.py::run_queue_core` (`if state.get("lanes_summary"): print(state["lanes_summary"])`).
- **Pre-move fingerprint safety**: The AST fingerprint harness that once read `tests/fixtures/runner_shared_premove_fingerprints.json` was removed in commit `19313eed` (documented in `tests/test_runner_shared.py` "That reading harness was deleted"), leaving that JSON file an inert historical fixture; no active test AST-pins `reclaim_lanes_on_interrupt` or `reclaim_run_lanes`.
- **Existing run-end reclamation test suite**: `tests/test_lanes_prune.py` already owns run-end reclamation tests (`test_reclaim_run_lanes_run_end_mode` and `test_interrupt_path_still_snapshots`) and provides `_init_repo` and `_git`. `tests/test_empty_lane_answer_resume.py` also verifies `state.get("lanes_summary") == "lanes: 0 removed, 1 kept (aw lanes list)"` for a genuinely preserved `awaiting-human` lane on disk.
- **Concurrent pending plans check**: Inspected all plans under `.aw/records/plans/pending/`. Three pending plans declare `agent_workflows/runner_shared.py` (`23qup-qot76` for ad-hoc prompt turns, `79rov-coh11` for citation resolver and review sequence integration, and `76hox-ham37` for `integrate_retired_lane`), all disjoint from `reclaim_lanes_on_interrupt`. No pending plan modifies `reclaim_lanes_on_interrupt`, `reclaim_run_lanes`, or `tests/test_lanes_prune.py`.
- **Test-suite and prose rules**: Run the full suite bare as `python3 -m pytest` (never `-n0`, extra `-q`, or `-p no:randomly`). Tests must assert observable behavior and outcomes only (no `inspect`, `ast`, regex source checks, or line counts). `CHANGELOG.md` and user-facing prose must contain no em dashes or en dashes.

## Findings

| Finding | Cause | Evidence |
| --- | --- | --- |
| F-01: `reclaim_lanes_on_interrupt` counts already-absent `LANE_ABSENT` lanes as `kept` in `state["lanes_summary"]` | In `agent_workflows/runner_shared.py::reclaim_lanes_on_interrupt`, the reclamation loop skips every lane with `lane["state"] == worktree_lease.LANE_ABSENT`, leaving `lane.get("action")` unset (`None`). The run-end summary block then counts `kept = sum(1 for lane in lanes if lane.get("action") != "reclaimed")` over the unfiltered `lanes` list, so every already-torn-down lane is counted as `kept`. | Reproduced in a temporary git repository by allocating a lane with `worktree_lease.allocate_worktree`, removing it with `worktree_lease.teardown_worktree(repo, handle, force=True)`, and calling `runner_shared.reclaim_run_lanes(repo, run_dir, state)`. Observed `lanes == [('item1', 'ABSENT', None)]` and `state["lanes_summary"] == 'lanes: 0 removed, 1 kept (aw lanes list)'`. |
| F-02: Omitting `state["lanes_summary"]` without popping can leave a stale summary after `--resume` | `agent_workflows/runner_shared.py::run_queue_core` prints `state["lanes_summary"]` whenever the key is truthy in `state`. If an earlier run preserved a lane (writing `state["lanes_summary"] = "lanes: 0 removed, 1 kept (aw lanes list)"`) and a resumed run later integrates and tears down that lane so every recorded lane is `LANE_ABSENT` (or `lanes` is empty), skipping assignment without `state.pop("lanes_summary", None)` would re-print the stale summary. | Observed in `agent_workflows/runner_shared.py::reclaim_lanes_on_interrupt` (the early `if not lanes: return []` path and the run-end summary block) and `agent_workflows/runner_shared.py::run_queue_core` (`if state.get("lanes_summary"): print(state["lanes_summary"])`). |
| F-03: Filtering by `lane.get("state") != worktree_lease.LANE_ABSENT` preserves all live and kept lane dispositions | `describe_lane_with_recovery` sets `lane["state"] = worktree_lease.LANE_ABSENT` only when neither a registered worktree nor the lane branch exists. Present lanes that are reclaimed at run end keep their pre-teardown non-`LANE_ABSENT` state and receive `action = "reclaimed"`; present lanes kept on disk (`preserved`, `kept-by-operator`, `kept-for-fix-it`, `left-alone`, and `owned_by_other_live_process`) keep a non-`LANE_ABSENT` state and have `action != "reclaimed"`. | Observed in `agent_workflows/runner_shared.py::reclaim_lanes_on_interrupt` and `agent_workflows/worktree_lease.py::LANE_ABSENT`. |

## Proposed changes (ordered, validatable)

The flowchart below shows the post-fix run-end summary flow inside `agent_workflows/runner_shared.py::reclaim_lanes_on_interrupt`:

```mermaid
flowchart TD
    A["reclaim_run_lanes calls reclaim_lanes_on_interrupt(..., mode='run-end')"] --> B["Classify lane_records_including_sweep(state) with describe_lane_with_recovery"]
    B --> C{"lanes empty?"}
    C -->|Yes| D["state.pop('lanes_summary', None) and return []"]
    C -->|No| E["Loop over lanes: skip LANE_ABSENT; reclaim, preserve, or keep present lanes"]
    E --> F["Filter present_lanes where lane.get('state') != worktree_lease.LANE_ABSENT"]
    F --> G{"present_lanes non-empty?"}
    G -->|Yes| H["Count removed (action == 'reclaimed') and kept (action != 'reclaimed') over present_lanes; set state['lanes_summary']"]
    G -->|No| I["state.pop('lanes_summary', None)"]
    H --> J["Return full classified lanes list"]
    I --> J
```

1. **`agent_workflows/runner_shared.py` (`E-01`)**:
   - In `reclaim_lanes_on_interrupt`, clear `state.pop("lanes_summary", None)` on the `if not lanes:` early return when `mode == "run-end"`, filter run-end summary counting to `present_lanes = [lane for lane in lanes if lane.get("state") != worktree_lease.LANE_ABSENT]`, set `state["lanes_summary"]` when `present_lanes` is non-empty, and call `state.pop("lanes_summary", None)` when `present_lanes` is empty.
2. **`tests/test_lanes_prune.py` (`E-02`)**:
   - Add black-box behavioral tests verifying all-absent lanes omit `state["lanes_summary"]`, stale `lanes_summary` entries are cleared when no present lanes remain (both all-absent and zero-lanes cases), mixed absent + reclaimed + preserved + kept-for-fix-it lanes count only present lanes, and mixed absent + reclaimed lanes report `0 kept`.
3. **`CHANGELOG.md` (`E-03`)**:
   - Add one `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with no em or en dashes.

## Deferred / out of scope (with reason)

none

## Scope check

- Over-scope: none. Deliberate non-goals excluded from this plan:
  - Changing interrupt-mode (`mode != "run-end"`) reclamation, snapshotting, or prompting behavior in `agent_workflows/runner_shared.py::reclaim_lanes_on_interrupt`.
  - Filtering `LANE_ABSENT` entries out of the `lanes` list returned by `reclaim_run_lanes` or `reclaim_lanes_on_interrupt` (callers inspecting classified lane records continue to receive the full list).
  - Changing `lanes_summary` formatting (`lanes: <N> removed, <M> kept (aw lanes list)`), `aw lanes list`, or `aw lanes prune` behavior.
- Under-scope: none. Every runner host (`oc`, `agy`, `codex`, `kiro`) shares `agent_workflows/runner_shared.py::reclaim_lanes_on_interrupt` via `reclaim_run_lanes` and `run_queue_core`, both the empty-lanes and all-absent-lanes paths clear stale `lanes_summary` values, and behavioral tests verify all present and absent combinations.

## Required tests / validation

- Static type check: `python3 -m mypy agent_workflows/runner_shared.py` (must exit `0`).
- Targeted behavioral tests:
  - `python3 -m pytest -o addopts="" -v tests/test_lanes_prune.py` (every existing and newly added test passes).
  - `python3 -m pytest -o addopts="" -v tests/test_lanes_prune.py tests/test_empty_lane_answer_resume.py tests/test_lane_reclaim_decision_order.py` (zero failures).
- Repository core test suite: bare `python3 -m pytest` (zero failures; do not pass `-n0`, extra `-q`, or `-p no:randomly`).
- Metadata integrity check: `aw check meta` (must exit `0`).

## Spec / documentation sync

- `CHANGELOG.md`: updated in `E-03` with one `- Fixed:` entry under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`.
- User-facing Command-Line Interface (CLI) documentation and specifications: N/A, because this bug fix corrects the run-end `lanes_summary` count for already-absent lanes without changing CLI flags, output schema, or lifecycle contracts.

## Open questions

none

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/runner_shared.py` confirming `reclaim_lanes_on_interrupt` clears stale `state["lanes_summary"]` when `mode == "run-end"` and `lanes` is empty, filters run-end summary counting to `lane.get("state") != worktree_lease.LANE_ABSENT`, omits (`state.pop("lanes_summary", None)`) `state["lanes_summary"]` when no present lanes remain, keeps the returned `lanes` list intact, and leaves interrupt mode and all present-lane dispositions unchanged.
  - Observed evidence:
    Committed in `a8308dd04c72ac3da8645e0f8dc358d2b7ff6ebd` (`git diff ebc68bac8ddb219e71e0eeb960f9288149489ddd..a8308dd04c72ac3da8645e0f8dc358d2b7ff6ebd -- agent_workflows/runner_shared.py`):
    ```diff
    diff --git a/agent_workflows/runner_shared.py b/agent_workflows/runner_shared.py
    index ee4d47e88..b02a685a2 100644
    --- a/agent_workflows/runner_shared.py
    +++ b/agent_workflows/runner_shared.py
    @@ -4502,6 +4502,8 @@ def reclaim_lanes_on_interrupt(
             for rec in lane_records_including_sweep(state)
         ]
         if not lanes:
    +        if mode == "run-end":
    +            state.pop("lanes_summary", None)
             return []
         if not interactive and disable_prompt is not None:
             disable_prompt()
    @@ -4999,12 +5001,20 @@ def reclaim_lanes_on_interrupt(
                         "detail": str(exc),
                     },
                 )
    -    if mode == "run-end" and lanes:
    -        removed = sum(1 for lane in lanes if lane.get("action") == "reclaimed")
    -        kept = sum(1 for lane in lanes if lane.get("action") != "reclaimed")
    -        state["lanes_summary"] = (
    -            f"lanes: {removed} removed, {kept} kept (aw lanes list)"
    -        )
    +    if mode == "run-end":
    +        present_lanes = [
    +            lane for lane in lanes if lane.get("state") != worktree_lease.LANE_ABSENT
    +        ]
    +        if present_lanes:
    +            removed = sum(
    +                1 for lane in present_lanes if lane.get("action") == "reclaimed"
    +            )
    +            kept = sum(1 for lane in present_lanes if lane.get("action") != "reclaimed")
    +            state["lanes_summary"] = (
    +                f"lanes: {removed} removed, {kept} kept (aw lanes list)"
    +            )
    +        else:
    +            state.pop("lanes_summary", None)
         return lanes
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the complete output of `python3 -m pytest -o addopts="" -v tests/test_lanes_prune.py` showing every existing test (including `test_reclaim_run_lanes_run_end_mode` and `test_interrupt_path_still_snapshots`) and all new behavioral regression tests PASSED (covering all-absent lanes omitting `lanes_summary`, stale `lanes_summary` clearing for both all-absent and zero-lanes cases, mixed absent + reclaimed + preserved + kept-for-fix-it lanes reporting `lanes: 1 removed, 2 kept (aw lanes list)`, and mixed absent + reclaimed lanes reporting `lanes: 1 removed, 0 kept (aw lanes list)`).
  - Observed evidence:
    Command: `python3 -m pytest -o addopts="" -v tests/test_lanes_prune.py` (exit 0 on commit `a8308dd04c72ac3da8645e0f8dc358d2b7ff6ebd`; local interpreter and checkout paths omitted for local-leaks hygiene):
    ```text
    Using --randomly-seed=2406506302
    collected 14 items

    tests/test_lanes_prune.py::test_lanes_prune_unaccounted_untracked_kept_and_ignored_removed PASSED [  7%]
    tests/test_lanes_prune.py::test_interrupt_path_still_snapshots PASSED    [ 14%]
    tests/test_lanes_prune.py::test_reclaim_run_lanes_clears_stale_lanes_summary_when_no_present_lanes PASSED [ 21%]
    tests/test_lanes_prune.py::test_lanes_prune_live_owned_and_no_record_kept PASSED [ 28%]
    tests/test_lanes_prune.py::test_lanes_list_verdicts PASSED               [ 35%]
    tests/test_lanes_prune.py::test_lanes_prune_gate_refusal_uncollected_submission_exit_1 PASSED [ 42%]
    tests/test_lanes_prune.py::test_lane_alias_cli PASSED                    [ 50%]
    tests/test_lanes_prune.py::test_resolve_lane_to_run PASSED               [ 57%]
    tests/test_lanes_prune.py::test_reclaim_run_lanes_mixed_absent_and_reclaimed_reports_zero_kept PASSED [ 64%]
    tests/test_lanes_prune.py::test_reclaim_run_lanes_run_end_mode PASSED    [ 71%]
    tests/test_lanes_prune.py::test_reclaim_run_lanes_omits_summary_when_all_lanes_absent PASSED [ 78%]
    tests/test_lanes_prune.py::test_lanes_prune_dry_run_and_apply PASSED     [ 85%]
    tests/test_lanes_prune.py::test_lanes_table_formatting_and_colors PASSED [ 92%]
    tests/test_lanes_prune.py::test_reclaim_run_lanes_mixed_absent_reclaimed_preserved_and_fix_it PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================

    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 14 passed in 3.22s ==============================
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste `git diff -- CHANGELOG.md` confirming the single `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with no em or en dashes; paste the exact command and exit-0 output of `python3 -m mypy agent_workflows/runner_shared.py`, the targeted pytest output for `tests/test_lanes_prune.py tests/test_empty_lane_answer_resume.py tests/test_lane_reclaim_decision_order.py`, the bare `python3 -m pytest` summary line, and `aw check meta` exit-0 output.
  - Observed evidence:
    1. `git diff ebc68bac8ddb219e71e0eeb960f9288149489ddd..a8308dd04c72ac3da8645e0f8dc358d2b7ff6ebd -- CHANGELOG.md` (no em or en dashes):
       ```diff
       diff --git a/CHANGELOG.md b/CHANGELOG.md
       index afbe2da5d..3d727e7d0 100644
       --- a/CHANGELOG.md
       +++ b/CHANGELOG.md
       @@ -24,6 +24,8 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

        Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

       +- Fixed: `agent_workflows/runner_shared.py::reclaim_lanes_on_interrupt` (called by `reclaim_run_lanes` across all runner hosts) now excludes already-absent `worktree_lease.LANE_ABSENT` lanes from the run-end `lanes_summary` kept count and removes `state["lanes_summary"]` (clearing any stale value from an earlier run) when no present lanes remain at run end (backlog `31zen-nof97`).
       +
        - Fixed: `agent_workflows/runner_shared.py::integrate_retired_lane` now binds `functools.partial(run_checked, env_builder=pinned_child_env)` (matching `integrate_verified_split_lane`) for both `integrate_under_repository_lock` and the `_publish` `TypeError` fallback, so resolving `main_tip_in_lock` and calling `runner_shared.integrate_lane_branch` directly execute git commands with the pinned child environment instead of raising `TypeError` (backlog `97gag-fem33`).
       ```
    2. `python3 -m mypy agent_workflows/runner_shared.py` (exit 0):
       ```text
       Success: no issues found in 1 source file
       ```
    3. `python3 -m pytest -o addopts="" -v tests/test_lanes_prune.py tests/test_empty_lane_answer_resume.py tests/test_lane_reclaim_decision_order.py` (exit 0; local paths omitted):
       ```text
       Using --randomly-seed=486151936
       collected 39 items
       ...
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       ============================= 39 passed in 14.56s ==============================
       ```
    4. `aw suite` (full core pytest suite, exit 0 on commit `a8308dd04c72ac3da8645e0f8dc358d2b7ff6ebd`):
       ```text
       NOTE: 10129 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       4670 passed, 1 skipped, 11 warnings in 72.59s (0:01:12)
       ```
    5. `aw check meta` (exit 0):
       ```text
       0 metadata drift findings across 3970 record(s)
       ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Do not begin execution until this plan reaches `approved` status and all open questions remain resolved (`none`). Scope fence (declared in `.aw/records/meta/78faw-foq13.jsonl`): `agent_workflows/runner_shared.py`, `tests/test_lanes_prune.py`, and `CHANGELOG.md`; do not expand scope casually, and if the work genuinely requires editing a file outside the fence, make the edit and justify it with `--scope-reason` in the two-way scope reconciliation at finalize (and acknowledge any declared path left unmodified with `--scope-ack`). Honesty rule: paste actual command and test runner output in `Observed evidence` and never claim validation that was not run. Commit only this plan's changed files through `aw commit 78faw-foq13 -- <paths>` (never `git add -A`, bare `git add`, or `git commit -a`, and never push without explicit human instruction). Lifecycle transition: under a managed runner lane (`aw oc run` / `aw agy run`), the runner owns `aw ipd begin` and `aw ipd finalize` across the lane lifecycle; outside a managed runner lane, execute in an isolated git worktree under `aw ipd begin` -> `E-01`..`E-03` -> independent `V-01`..`V-03` verification -> `aw ipd finalize 78faw-foq13 --actor <agent/model> --message <summary> --apply` (never move the plan to `executed/` with raw `git mv`).
