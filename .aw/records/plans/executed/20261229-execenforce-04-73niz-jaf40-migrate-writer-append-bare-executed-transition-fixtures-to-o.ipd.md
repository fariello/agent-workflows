---
id: 73niz-jaf40
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/73niz-jaf40.jsonl; use `aw show 73niz-jaf40`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Migrate writer-append bare executed transition fixtures to op: finalize (batch 3)

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Migrate batch 3 of six writer-append test modules (`tests/test_post_split_orchestrator_readiness.py`, `tests/test_runfresh_end_to_end.py`, `tests/test_runner_runnable_frontier.py`, `tests/test_runner_verified_split.py`, `tests/test_show_history.py`, and `tests/test_writers_obligations.py`) from bare `transition -> executed` `artifact_meta.append` calls to valid `op: finalize` appends (or orchestrator rollup retirement `path` where testing orchestrator retirement) for backlog item `43qug-wox10`. This migration lets Order 07 child `87mof-biw64` enable strict execution-record specification `34yef-mak44 R-01` / `34yef-mak44 AC-01` enforcement without breaking these tests.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Migrate six writer-append test modules to op: finalize or orchestrator rollup path

- [x] E-01 Migrate bare `transition -> executed` `artifact_meta.append` calls in `tests/test_post_split_orchestrator_readiness.py` and `tests/test_runfresh_end_to_end.py` to valid `op: finalize` appends (`34yef-mak44 R-01`).
  - Depends on: none
  - Expected outcome: `tests/test_post_split_orchestrator_readiness.py::_mark_plan_executed` and both sites in `tests/test_runfresh_end_to_end.py` (`tests/test_runfresh_end_to_end.py::_FAKE_HOST_SCRIPT` and `tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests.test_e01_pre_run_linter_drift`, keeping `"path"` omitted on `orc002`'s `transition` so `scratch_orch` stays in `pending/` for the subsequent edit) pair their `transition` to `executed` event with a schema-valid `op: finalize` event (`changed_paths: []`, `scope_result: "within"`, `out_of_scope_paths: []`, `widened_paths: []`, `items: []`, `turns: []`) in the same `append` call, preserving all existing test assertions.
  - Execution state: performed

- [x] E-02 Migrate bare `transition -> executed` `artifact_meta.append` calls in `tests/test_runner_runnable_frontier.py` and `tests/test_runner_verified_split.py` to include a valid `op: finalize` event in the same `append` group (`34yef-mak44 R-01`).
  - Depends on: none
  - Expected outcome: `tests/test_runner_runnable_frontier.py::_transition_plan_to_executed` and `tests/test_runner_verified_split.py::test_artifact_audit_verified_split_pending_resolved_and_retired` pair their `transition` to `executed` event with a schema-valid `op: finalize` event in the same `append` call, preserving all existing runnable-frontier and verified-split assertions.
  - Execution state: performed

- [x] E-03 Migrate bare `transition -> executed` `artifact_meta.append` calls in `tests/test_show_history.py` and `tests/test_writers_obligations.py` per `34yef-mak44 R-01` and `34yef-mak44 OQ-29`.
  - Depends on: none
  - Expected outcome: `tests/test_show_history.py::test_record_still_shown_after_git_mv_between_dispositions` pairs its `transition` to `executed` event with a schema-valid `op: finalize` event in the same `append` call. `tests/test_writers_obligations.py::test_rollup_retirement_strips_approval_records_finalize_actor_and_replays_log` (which tests orchestrator `orc011` rollup retirement with `plan_role: "orchestrator"`, `order: "0"`) includes `"path": "plans/executed/20261109-retset-00-orc011-orch.ipd.md"` on its `transition` to `executed` event (matching `ipd_lifecycle.retire_orchestrator` rollup retirement per `34yef-mak44 R-01` and `34yef-mak44 OQ-29`), preserving all existing assertions on `replayed_state.status`, `approval`, and `events[-2:]`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py::OP_PAYLOAD_SCHEMAS` and `agent_workflows/artifact_meta.py::_validate_finalize_event` accept minimal `op: finalize` payloads (`changed_paths: []`, `scope_result: "within"`, `out_of_scope_paths: []`, `widened_paths: []`, `items: []`, `turns: []`) paired with `transition` to `executed` in the same `append` group.
- Per `34yef-mak44 R-01` and `34yef-mak44 OQ-29`, an orchestrator (`is_orchestrator_fields(...)` is `True`) may transition to `executed` without `op: finalize` only when performing runner rollup retirement carrying a non-empty string `path` on the `transition` event.

## Findings

- `tests/test_writers_obligations.py::test_rollup_retirement_strips_approval_records_finalize_actor_and_replays_log` explicitly tests orchestrator rollup retirement (`orc011`, `plan_role: "orchestrator"`, `order: "0"`) and asserts `events[-1]["op"] == "unset"` and `events[-2]["op"] == "transition"`. Adding `"path": "plans/executed/20261109-retset-00-orc011-orch.ipd.md"` to that `transition` event satisfies `34yef-mak44 R-01` orchestrator rollup retirement without adding a third event that would break the `events[-2:]` indexing assertions.
- `tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests.test_e01_pre_run_linter_drift` transitions orchestrator `orc002` to `executed` without moving the file on disk (subsequently editing `scratch_orch` in `pending/`), so pairing that append with a minimal `op: finalize` event keeps the file at its pending path without triggering a disposition move in `artifact_meta.append`.

## Proposed changes (ordered, validatable)

### Writer-append fixture migration decision flow (batch 3)

```mermaid
flowchart TD
    S["Inspect artifact_meta.append transition to executed in test file"] --> O{"Testing orchestrator rollup retirement with disposition move?"}
    O -->|"Yes (orc011 in test_writers_obligations.py)"| P["Add non-empty executed path on transition event (no op: finalize)"]
    O -->|"No (child plan or in-place orchestrator fixture)"| F["Append minimal valid op: finalize in the SAME append event list"]
    P --> V["Run targeted pytest on all 6 migrated test modules"]
    F --> V
```

### Ordered changes

1. **`tests/test_post_split_orchestrator_readiness.py` and `tests/test_runfresh_end_to_end.py`:** Pair the `transition -> executed` events in `_mark_plan_executed`, `_FAKE_HOST_SCRIPT`, and `RunfreshEndToEndTests.test_e01_pre_run_linter_drift` (keeping `"path"` omitted on `orc002`) with minimal valid `op: finalize` events in the same `append` call.
2. **`tests/test_runner_runnable_frontier.py` and `tests/test_runner_verified_split.py`:** Pair the `transition -> executed` events in `_transition_plan_to_executed` and `test_artifact_audit_verified_split_pending_resolved_and_retired` with minimal valid `op: finalize` events in the same `append` call.
3. **`tests/test_show_history.py` and `tests/test_writers_obligations.py`:** Pair `test_record_still_shown_after_git_mv_between_dispositions` with minimal valid `op: finalize`, and add `"path": "plans/executed/20261109-retset-00-orc011-orch.ipd.md"` to the orchestrator rollup `transition` in `test_rollup_retirement_strips_approval_records_finalize_actor_and_replays_log`.

## Deferred / out of scope (with reason)

- Remaining 23 bare `transition -> executed` test files: owned by parallel siblings `52kot-tuz32` (Order 02), `95gab-vaf95` (Order 03), `39beb-jaq80` (Order 05), and `45yow-cim13` (Order 06).
  - Carrier: 87mof-biw64
- Enabling strict `34yef-mak44 R-01` writer and replay refusal in `agent_workflows/artifact_meta.py`: owned by downstream child `87mof-biw64` (Order 07).
  - Carrier: 87mof-biw64

## Scope check

- Over-scope: none. Only the 6 declared test modules are touched.
- Under-scope: none. Every bare `transition -> executed` `artifact_meta.append` call in these 6 modules is covered.

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_post_split_orchestrator_readiness.py tests/test_runfresh_end_to_end.py tests/test_runner_runnable_frontier.py tests/test_runner_verified_split.py tests/test_show_history.py tests/test_writers_obligations.py`
- Routine core suite: `python3 -m pytest`

## Spec / documentation sync

- N/A: test-fixture migration only; specification `34yef-mak44` (`R-01`, `AC-01`) needs no amendment, and documentation updates (`34yef-mak44 R-11`, `34yef-mak44 AC-10`) are owned by Set `execrecord` child `87fux-now67`.

## Open questions

No open questions. Specification `34yef-mak44` is `approved` and the 7-child split under Set `execenforce` was authorized by maintainer resolution of `OQ-01` on `34piy-cog36` (2026-12-29).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_post_split_orchestrator_readiness.py tests/test_runfresh_end_to_end.py` output showing 0 failures (`34yef-mak44 AC-01`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_post_split_orchestrator_readiness.py tests/test_runfresh_end_to_end.py
    Using --randomly-seed=2990253988
    collected 15 items
    tests/test_runfresh_end_to_end.py ......                                 [ 40%]
    tests/test_post_split_orchestrator_readiness.py .........                [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 15 passed in 19.99s ==============================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runner_runnable_frontier.py tests/test_runner_verified_split.py` output showing 0 failures (`34yef-mak44 AC-01`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_runner_runnable_frontier.py tests/test_runner_verified_split.py
    Using --randomly-seed=1140074752
    collected 52 items
    tests/test_runner_runnable_frontier.py ...........................       [ 51%]
    tests/test_runner_verified_split.py .........................            [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 52 passed in 24.03s ==============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_show_history.py tests/test_writers_obligations.py` and bare `python3 -m pytest` outputs showing 0 failures (`34yef-mak44 AC-01`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_show_history.py tests/test_writers_obligations.py
    Using --randomly-seed=4032721105
    collected 34 items
    tests/test_show_history.py .................                             [ 50%]
    tests/test_writers_obligations.py .................                      [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 34 passed in 3.69s ==============================

    $ python3 -m pytest
    NOTE: 12447 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3988 passed, 1 skipped, 7 warnings in 27.85s
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 73niz-jaf40 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none. This plan is ready for review and, once approved by a human, execution.
2. Scope fence: this plan declares `scope_paths` covering `tests/test_post_split_orchestrator_readiness.py`, `tests/test_runfresh_end_to_end.py`, `tests/test_runner_runnable_frontier.py`, `tests/test_runner_verified_split.py`, `tests/test_show_history.py`, and `tests/test_writers_obligations.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. Honesty rule: paste the ACTUAL runner output for every test and check claimed in `Observed evidence`; never claim un-run tests passed.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 73niz-jaf40 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: finalization is required once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 73niz-jaf40 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
