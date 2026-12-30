---
id: 52kot-tuz32
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/52kot-tuz32.jsonl; use `aw show 52kot-tuz32`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Migrate writer-append bare executed transition fixtures to op: finalize (batch 1)

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Migrate batch 1 of six writer-append test modules (`tests/test_agy_runipd_cli.py`, `tests/test_backlog_already_complete.py`, `tests/test_companion_ipd_lifecycle.py`, `tests/test_companion_runner_integration.py`, `tests/test_federation_e2e.py`, and `tests/test_federation_orchestrator.py`) from bare non-orchestrator `transition -> executed` `artifact_meta.append` calls to valid `op: finalize` appends for backlog item `43qug-wox10`. This migration lets Order 07 child `87mof-biw64` enable strict execution-record specification `34yef-mak44 R-01` / `34yef-mak44 AC-01` enforcement without breaking these tests.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Migrate six writer-append test modules to op: finalize

- [x] E-01 Migrate bare `transition -> executed` `artifact_meta.append` calls in `tests/test_agy_runipd_cli.py` and `tests/test_backlog_already_complete.py` to include a valid `op: finalize` event in the same `append` group (`34yef-mak44 R-01`).
  - Depends on: none
  - Expected outcome: `tests/test_agy_runipd_cli.py::AgyFailClosedIntegrationGuardTests.test_deferred_reattempt_backlog_close_reaches_coordinator_worktree_performer` and `tests/test_backlog_already_complete.py::_mark_plan_executed` pair their `transition` to `executed` event with a schema-valid `op: finalize` event (`changed_paths: []`, `scope_result: "within"`, `out_of_scope_paths: []`, `widened_paths: []`, `items: []`, `turns: []`) in the same `append` call, preserving all existing test assertions.
  - Execution state: performed

- [x] E-02 Migrate bare `transition -> executed` `artifact_meta.append` calls in `tests/test_companion_ipd_lifecycle.py` and `tests/test_companion_runner_integration.py` to include a valid `op: finalize` event in the same `append` group (`34yef-mak44 R-01`).
  - Depends on: none
  - Expected outcome: `tests/test_companion_ipd_lifecycle.py::TestUntooledExecutedMoveGate._run_untooled_lane_case` (`mode == "meta-log-executed"` inside `_fake_worker`, keeping `"path"` omitted on the `transition` event so the plan file stays in `plans/pending/` while mutating only the lane metadata log) and `tests/test_companion_runner_integration.py::TestCompanionRunnerBugFixes.test_backlog_close_release_gated_companion_closes_post_integration_via_coordinator` pair their `transition` to `executed` event with a schema-valid `op: finalize` event in the same `append` call (so `_fake_worker` still succeeds at mutating the lane metadata log for `runner_shared` to catch the unauthorized worker-side transition to `executed`, and the companion runner integration fixture cleanly reaches `executed`), preserving all existing test assertions.
  - Execution state: performed

- [x] E-03 Migrate bare `transition -> executed` `artifact_meta.append` calls in `tests/test_federation_e2e.py` and `tests/test_federation_orchestrator.py` to include a valid `op: finalize` event in the same `append` group (`34yef-mak44 R-01`).
  - Depends on: none
  - Expected outcome: `tests/test_federation_e2e.py::_move_plan_to_executed` and `tests/test_federation_orchestrator.py::test_execute_set_peer_gates_d2_collision_and_zero_peer_lanes` pair their `transition` to `executed` event with a schema-valid `op: finalize` event in the same `append` call, preserving all existing federation test assertions.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py::OP_PAYLOAD_SCHEMAS` and `agent_workflows/artifact_meta.py::_validate_finalize_event` (shipped in `42buh-dik66`) already accept the minimal valid `op: finalize` payload `{"op": "finalize", "changed_paths": [], "scope_result": "within", "out_of_scope_paths": [], "widened_paths": [], "items": [], "turns": []}` whenever paired with `{"op": "transition", "from": "<non-terminal>", "to": "executed", ...}` in the same `append` call on an `ipd` artifact.
- All six test modules in this batch have `scope_paths` strictly disjoint from Orders 01 and 03 through 06, allowing parallel execution across the Set.

## Findings

- Each of the six test modules has exactly one bare `transition -> executed` `artifact_meta.append` call without `op: finalize`, used solely to set up an executed child-plan state (or, in `tests/test_companion_ipd_lifecycle.py::TestUntooledExecutedMoveGate._run_untooled_lane_case`, to have `_fake_worker` mutate a lane plan log to `executed` without moving the file before `runner_shared` catches the unauthorized worker finalization). Adding the minimal `op: finalize` event in the same `append` call satisfies `34yef-mak44 R-01` without altering what each test verifies.

## Proposed changes (ordered, validatable)

### Ordered changes

1. **`tests/test_agy_runipd_cli.py` and `tests/test_backlog_already_complete.py`:** Add minimal valid `op: finalize` to the `transition -> executed` `artifact_meta.append` event lists in `test_deferred_reattempt_backlog_close_reaches_coordinator_worktree_performer` and `_mark_plan_executed`.
2. **`tests/test_companion_ipd_lifecycle.py` and `tests/test_companion_runner_integration.py`:** Add minimal valid `op: finalize` to the `transition -> executed` `artifact_meta.append` event lists in `TestUntooledExecutedMoveGate._run_untooled_lane_case` (`_fake_worker`, `mode == "meta-log-executed"`, keeping `"path"` omitted on the `transition` event) and `test_backlog_close_release_gated_companion_closes_post_integration_via_coordinator`.
3. **`tests/test_federation_e2e.py` and `tests/test_federation_orchestrator.py`:** Add minimal valid `op: finalize` to the `transition -> executed` `artifact_meta.append` event lists in `_move_plan_to_executed` and `test_execute_set_peer_gates_d2_collision_and_zero_peer_lanes`.

## Deferred / out of scope (with reason)

- Remaining 23 bare `transition -> executed` test files: owned by parallel siblings `95gab-vaf95` (Order 03), `73niz-jaf40` (Order 04), `39beb-jaq80` (Order 05), and `45yow-cim13` (Order 06).
  - Carrier: 87mof-biw64
- Enabling strict `34yef-mak44 R-01` writer and replay refusal in `agent_workflows/artifact_meta.py`: owned by downstream child `87mof-biw64` (Order 07).
  - Carrier: 87mof-biw64

## Scope check

- Over-scope: none. Only the 6 declared test modules are touched.
- Under-scope: none. Every bare `transition -> executed` `artifact_meta.append` call in these 6 modules is covered.

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_agy_runipd_cli.py tests/test_backlog_already_complete.py tests/test_companion_ipd_lifecycle.py tests/test_companion_runner_integration.py tests/test_federation_e2e.py tests/test_federation_orchestrator.py`
- Routine core suite: `python3 -m pytest`

## Spec / documentation sync

- N/A: test-fixture migration only; specification `34yef-mak44` (`R-01`, `AC-01`) needs no amendment, and documentation updates (`34yef-mak44 R-11`, `34yef-mak44 AC-10`) are owned by Set `execrecord` child `87fux-now67`.

## Open questions

No open questions. Specification `34yef-mak44` is `approved` and the 7-child split under Set `execenforce` was authorized by maintainer resolution of `OQ-01` on `34piy-cog36` (2026-12-29).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_agy_runipd_cli.py tests/test_backlog_already_complete.py` output showing 0 failures (`34yef-mak44 AC-01`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_agy_runipd_cli.py tests/test_backlog_already_complete.py
    Using --randomly-seed=268368196
    collected 72 items
    tests/test_backlog_already_complete.py .........                         [ 12%]
    tests/test_agy_runipd_cli.py ....                                        [ 18%]
    tests/test_backlog_already_complete.py ....                              [ 23%]
    tests/test_agy_runipd_cli.py ........................................... [ 83%]
    ............                                                             [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 72 passed in 34.47s ==============================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_companion_ipd_lifecycle.py tests/test_companion_runner_integration.py` output showing 0 failures (`34yef-mak44 AC-01`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_companion_ipd_lifecycle.py tests/test_companion_runner_integration.py
    Using --randomly-seed=559132643
    collected 41 items
    tests/test_companion_runner_integration.py .                             [  2%]
    tests/test_companion_ipd_lifecycle.py .                                  [  4%]
    tests/test_companion_runner_integration.py ...................           [ 51%]
    tests/test_companion_ipd_lifecycle.py ....................               [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 41 passed in 24.56s ==============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_federation_e2e.py tests/test_federation_orchestrator.py` and bare `python3 -m pytest` outputs showing 0 failures (`34yef-mak44 AC-01`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_federation_e2e.py tests/test_federation_orchestrator.py
    Using --randomly-seed=2119994798
    collected 33 items
    tests/test_federation_e2e.py .                                           [  3%]
    tests/test_federation_orchestrator.py .................                  [ 54%]
    tests/test_federation_e2e.py ...............                             [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 33 passed in 11.13s ==============================

    $ python3 -m pytest
    NOTE: 12447 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3988 passed, 1 skipped, 7 warnings in 28.04s
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 52kot-tuz32 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none. This plan is ready for review and, once approved by a human, execution.
2. Scope fence: this plan declares `scope_paths` covering `tests/test_agy_runipd_cli.py`, `tests/test_backlog_already_complete.py`, `tests/test_companion_ipd_lifecycle.py`, `tests/test_companion_runner_integration.py`, `tests/test_federation_e2e.py`, and `tests/test_federation_orchestrator.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. Honesty rule: paste the ACTUAL runner output for every test and check claimed in `Observed evidence`; never claim un-run tests passed.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 52kot-tuz32 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: finalization is required once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 52kot-tuz32 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
