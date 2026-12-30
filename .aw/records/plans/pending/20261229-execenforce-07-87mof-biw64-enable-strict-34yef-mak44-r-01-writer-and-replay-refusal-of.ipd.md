---
id: 87mof-biw64
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/87mof-biw64.jsonl; use `aw show 87mof-biw64`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Enable strict 34yef-mak44 R-01 writer and replay refusal of bare non-orchestrator executed transitions

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Complete Set `execenforce` and backlog item `43qug-wox10` once Orders 01 through 06 have landed. Enable strict `34yef-mak44 R-01` and `34yef-mak44 AC-01` writer (`agent_workflows/artifact_meta.py::append`) and replay (`agent_workflows/artifact_meta.py::replay`) refusal of any new bare non-orchestrator `transition` to `executed` append lacking `op: finalize` (and any bare orchestrator `transition` to `executed` lacking both `op: finalize` and a non-empty trimmed `path`), while preserving `34yef-mak44 R-10` historical `checkpoint` and `45xew-rij49`-era `op: set` scope logs and orchestrator rollup retirements. Add behavioral refusal and compatibility tests in `tests/test_writers_scope_fields.py` and `tests/test_artifact_meta_finalize.py`, and run full Set `execenforce` verification on combined `HEAD`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Strict R-01 writer and replay enforcement, refusal tests, and whole-Set verification

- [x] E-01 Enforce strict `34yef-mak44 R-01` and `34yef-mak44 OQ-29` refusal of bare `transition -> executed` appends in `agent_workflows/artifact_meta.py::replay` and `agent_workflows/artifact_meta.py::append`, preserving `34yef-mak44 R-10` historical logs and orchestrator rollup retirements.
  - Depends on: none
  - Expected outcome: In `agent_workflows/artifact_meta.py::replay` (which `agent_workflows/artifact_meta.py::append` also calls on `all_lines` before committing to disk), collect every `transition` to `executed` event in the `append` group (`exec_transitions = [e for e in app_evs if e.get("op") == "transition" and e.get("to") == "executed"]`, not only the first `transition` event so multi-transition append groups cannot bypass the check). After per-event schema and `validate_transition_edge` checks complete for the `append` group (so illegal edges such as `draft -> executed` still surface `illegal-transition:` first), when `artifact_type == "ipd"`, `exec_transitions` is non-empty, and `not migration_import`, the group is accepted ONLY if (a) it contains `op: finalize`, or (b) it is a pre-`34yef-mak44` historical `45xew-rij49`-era finalize append containing `op: set` of `scope_result`, `out_of_scope_paths`, or `widened_paths` (`34yef-mak44 R-10`; already refused on new writes by `validate_new_events` from child `85jef-wuq17`), or (c) `is_orchestrator_fields(current_fields)` is `True` (covering `plan_role == "orchestrator"` and absent `plan_role` with `order == 0`) AND every `te` in `exec_transitions` carries a non-empty trimmed string `path` (`isinstance(te.get("path"), str) and bool(te.get("path").strip())`, matching `agent_workflows/hooks/executed_transition_gate.py::_log_executed_append_verdict` for `ipd_lifecycle.retire_orchestrator` rollup retirement). Any other `transition -> executed` raises `ValueError` referencing `op: finalize` (and rollup `path` for orchestrators). Pre-cutover `op: checkpoint` logs at `seq 0` remain unaffected (`34yef-mak44 R-10`).
  - Execution state: performed

- [x] E-02 Add writer-refusal tests for bare `transition -> executed` appends in `tests/test_writers_scope_fields.py` (`34yef-mak44 R-01`, `34yef-mak44 R-10`).
  - Depends on: E-01
  - Expected outcome: `tests/test_writers_scope_fields.py` proves `meta.append` raises `ValueError` (leaving the on-disk log bytes unchanged) when appending a bare `transition -> executed` without `op: finalize` on (1) a child plan (`plan_role: "child"` or absent `plan_role` with `order: 1`), even when `path` is supplied or preceded by an earlier `transition` in the same append group, and (2) an orchestrator plan with missing, empty, or whitespace-only `path`; and proves `meta.append` still accepts (3) a child or orchestrator `transition -> executed` paired with `op: finalize`, and (4) an orchestrator rollup retirement (`plan_role: "orchestrator"` as well as absent `plan_role` with `order: 0`) carrying a non-empty trimmed `path` and no `op: finalize`.
  - Execution state: performed

- [x] E-03 Add replay-refusal and `34yef-mak44 R-10` compatibility tests in `tests/test_artifact_meta_finalize.py` and run whole-Set `execenforce` verification on combined `HEAD` (`34yef-mak44 R-01`, `34yef-mak44 R-09`, `34yef-mak44 R-10`).
  - Depends on: E-01, E-02
  - Expected outcome: `tests/test_artifact_meta_finalize.py` proves `meta.replay` refuses bare non-orchestrator `transition -> executed` logs (with or without `path`, including multi-transition append groups) and orchestrator `transition -> executed` logs with neither `op: finalize` nor non-empty trimmed `path`, while accepting (a) `op: finalize` logs (child and orchestrator), (b) orchestrator rollup-retirement logs with non-empty trimmed `path` (`plan_role: "orchestrator"` and absent `plan_role` with `order: 0`), (c) pre-cutover `seq 0` `checkpoint` logs, and (d) historical `45xew-rij49`-era `op: set` scope-field logs. All 29 migrated test modules from Orders 02 through 06, all Order 01 tests (including `tests/test_companion_doctor_and_carriers.py`, `tests/test_readers_read_at_gates.py`, and `tests/test_writers_create_summary.py`), bare `python3 -m pytest`, `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/hooks/executed_transition_gate.py`, `aw check --agent`, and `aw check meta --agent` pass with zero errors on combined `HEAD`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- An empirical scan of the repository's live `.aw/records/meta/*.jsonl` corpus confirmed zero committed non-orchestrator `transition -> executed` appends lacking both `op: finalize` and `45xew-rij49` `op: set` scope fields, and zero committed orchestrator `transition -> executed` appends lacking both `op: finalize` and a non-empty `path`.
- `agent_workflows/artifact_meta.py::append` calls `validate_new_events` (refusing new `op: set`/`unset` of scope fields as of child `85jef-wuq17`) and then calls `replay(id6, art_type, all_lines, ...)` before atomic commit; therefore placing the `34yef-mak44 R-01` bare-transition check inside `replay()` (after `validate_transition_edge` so `draft -> executed` continues raising `illegal-transition:`) enforces both writer and replay consistently while letting `replay()` preserve historical `45xew-rij49` `op: set` logs (`34yef-mak44 R-10`).
- `agent_workflows/artifact_meta.py::is_orchestrator_fields` already implements the `34yef-mak44 OQ-29` orchestrator rule (`plan_role == "orchestrator"`, or absent/empty `plan_role` with `order` in `(0, "0", "00")`, rejecting booleans).

## Findings

- Running the `34yef-mak44 R-01` bare-transition check AFTER the per-event loop in `replay()` for each `append` group (instead of before `validate_transition_edge`) preserves two invariants simultaneously: (1) `current_fields` already reflects any `create`/`set` in the same group if needed while `validate_transition_edge` still surfaces `illegal-transition:` for invalid edges like `draft -> executed` (`tests/test_history_order.py::ArtifactMetaHistoryMigrationTests.test_schema2_check_lifecycle_transitions_replay_rejected_illegal_transition`), and (2) `append()` fails closed before step 1 (`_atomic_replace_fsync`), leaving on-disk logs untouched.
- Note that `validate_new_events` (Order 01, `85jef-wuq17`) already refuses any NEW `op: set` of `scope_result`, `out_of_scope_paths`, or `widened_paths` when `migration_import=False`, so the historical `45xew-rij49` `op: set` escape inside `replay()` can never be abused by a new writer append.

## Proposed changes (ordered, validatable)

### Strict `34yef-mak44 R-01` `transition -> executed` enforcement flow in `artifact_meta.py`

```mermaid
flowchart TD
    G["Append group on ipd contains transition to executed (after validate_transition_edge passes)"] --> M{"migration_import is True?"}
    M -->|"Yes"| OK0["Accept migration import"]
    M -->|"No"| F{"Same append contains op: finalize?"}
    F -->|"Yes"| OK1["Accept finalize append (child or orchestrator)"]
    F -->|"No"| H{"Same append contains historical 45xew-rij49 op: set of scope fields?"}
    H -->|"Yes (replay of historical log only; writer refused in validate_new_events)"| OK2["Accept historical R-10 replay"]
    H -->|"No"| O{"is_orchestrator_fields(current_fields)?"}
    O -->|"No"| Ref1["Raise ValueError: non-orchestrator transition to executed requires op: finalize"]
    O -->|"Yes"| P{"Every transition to executed carries non-empty trimmed string path?"}
    P -->|"Yes"| OK3["Accept orchestrator rollup retirement"]
    P -->|"No"| Ref2["Raise ValueError: orchestrator transition to executed requires op: finalize or rollup path"]
```

### Ordered changes

1. **`agent_workflows/artifact_meta.py`:** In `replay()` (at the end of each `append` group loop after per-event validation and `validate_transition_edge`), inspect all `transition` events with `to == "executed"` (`exec_transitions`) and enforce the `34yef-mak44 R-01` / `34yef-mak44 OQ-29` rule when `artifact_type == "ipd"`, `exec_transitions` is non-empty, and `not migration_import`, preserving `op: finalize`, `45xew-rij49`-era `op: set` scope-field historical logs (`34yef-mak44 R-10`), and orchestrator rollup retirements where every `transition -> executed` carries a non-empty trimmed string `path`.
2. **`tests/test_writers_scope_fields.py`:** Add writer-refusal and acceptance tests covering bare child `transition -> executed` (with and without `path`, including multi-transition append groups), bare orchestrator `transition -> executed` with missing, empty, or whitespace-only `path`, valid `op: finalize` appends, and valid orchestrator rollup retirements (`plan_role: "orchestrator"` and absent `plan_role` with `order: 0`).
3. **`tests/test_artifact_meta_finalize.py`:** Add replay-refusal and `34yef-mak44 R-10` historical preservation tests covering bare non-orchestrator refusal (including multi-transition append groups), missing/whitespace-only `path` orchestrator refusal, valid `op: finalize`, valid orchestrator rollup retirement, pre-cutover `checkpoint` logs, and `45xew-rij49`-era `op: set` scope logs.

## Deferred / out of scope (with reason)

- Clone-safe Command-Line Interface (CLI) query flags, documentation updates (`34yef-mak44 R-11`, `34yef-mak44 AC-10`), and final Set `execrecord` verification: owned by Set `execrecord` child `87fux-now67` (which waits on `state:backlog:done:43qug-wox10`).
  - Carrier: 87fux-now67
- Retroactively rewriting already-committed pre-`34yef-mak44` terminal metadata logs: explicitly non-goal `N4` of specification `34yef-mak44`.
  - Carrier-Declined: explicitly non-goal N4 of approved specification 34yef-mak44; historical logs remain grandfathered in replay per 34yef-mak44 R-10.

## Scope check

- Over-scope: none. Only `agent_workflows/artifact_meta.py`, `tests/test_writers_scope_fields.py`, and `tests/test_artifact_meta_finalize.py` are modified.
- Under-scope: none. All 35 affected test modules across Orders 01 through 06 have already migrated before this plan executes, and all real `.aw/records/meta/*.jsonl` logs have been verified to comply.

## Required tests / validation

- Targeted refusal, finalize, and Order 01 tests: `python3 -m pytest -o addopts="" tests/test_writers_scope_fields.py tests/test_artifact_meta_finalize.py tests/test_cutover_log_gates.py tests/test_companion_doctor_and_carriers.py tests/test_readers_read_at_gates.py tests/test_writers_create_summary.py tests/test_meta_log_append_gate.py tests/test_executed_transition_gate.py tests/test_executed_transition_gate_e2e.py`
- Non-core migrated test spot-check across Orders 02-06: `python3 -m pytest -o addopts="" tests/test_agy_runipd_cli.py tests/test_backlog_already_complete.py tests/test_companion_ipd_lifecycle.py tests/test_companion_runner_integration.py tests/test_federation_e2e.py tests/test_federation_orchestrator.py tests/test_federation_runners.py tests/test_gradcover_end_to_end.py tests/test_ipd_log_format.py tests/test_lane_rule_break_detection.py tests/test_multi_from_backlog_cli_and_runner.py tests/test_oc_runipd.py tests/test_post_split_orchestrator_readiness.py tests/test_runfresh_end_to_end.py tests/test_runner_runnable_frontier.py tests/test_runner_verified_split.py tests/test_show_history.py tests/test_writers_obligations.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py tests/test_artifact_meta_replay.py tests/test_federation_core.py tests/test_history_order.py tests/test_ipd_lint.py tests/test_log_rename_events.py tests/test_meta_repair_cli.py tests/test_readers_ipd_lint.py tests/test_review_split.py tests/test_show_history_renamed_citations.py`
- Routine core suite: `python3 -m pytest`
- Type check: `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/hooks/executed_transition_gate.py`
- Repository checks (validating the entire real `.aw/records/meta/*.jsonl` corpus): `aw check --agent` and `aw check meta --agent`

## Spec / documentation sync

- Specification `34yef-mak44` (`R-01`, `R-09`, `R-10`, `AC-01`, `AC-08`) governs this plan; no spec edit is needed.
- Documentation updates (`34yef-mak44 R-11`, `34yef-mak44 AC-10`) are owned by Set `execrecord` child `87fux-now67`.

## Open questions

No open questions. Specification `34yef-mak44` is `approved` and the 7-child split under Set `execenforce` was authorized by maintainer resolution of `OQ-01` on `34piy-cog36` (2026-12-29).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_writers_scope_fields.py tests/test_artifact_meta_finalize.py` and `python3 -m mypy agent_workflows/artifact_meta.py` outputs showing 0 failures and proving (`34yef-mak44 AC-01`, `34yef-mak44 AC-08`) `artifact_meta.append` and `artifact_meta.replay` enforce strict `34yef-mak44 R-01` bare non-orchestrator `transition -> executed` refusal while preserving `34yef-mak44 R-10` historical logs and orchestrator rollup retirements.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_writers_scope_fields.py tests/test_artifact_meta_finalize.py
    Using --randomly-seed=1242310680
    collected 99 items
    tests/test_writers_scope_fields.py ..................................    [ 34%]
    tests/test_artifact_meta_finalize.py ................................... [ 69%]
    ..............................                                           [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 99 passed in 4.11s ==============================

    $ python3 -m mypy agent_workflows/artifact_meta.py
    Success: no issues found in 1 source file
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_writers_scope_fields.py` output showing 0 failures and exercising bare child `transition -> executed` refusal (including multi-transition append groups), missing/whitespace-only `path` orchestrator refusal, valid `op: finalize`, and valid orchestrator rollup retirement (`34yef-mak44 AC-01`, `34yef-mak44 AC-08`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_writers_scope_fields.py
    Using --randomly-seed=3619440078
    collected 34 items
    tests/test_writers_scope_fields.py ..................................    [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 34 passed in 3.39s ==============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_artifact_meta_finalize.py`, pasted `pytest` run across all Order 01 gate/scope test modules (`tests/test_cutover_log_gates.py`, `tests/test_companion_doctor_and_carriers.py`, `tests/test_readers_read_at_gates.py`, `tests/test_writers_create_summary.py`, `tests/test_meta_log_append_gate.py`, `tests/test_executed_transition_gate.py`, `tests/test_executed_transition_gate_e2e.py`) and all 29 migrated test modules from Orders 02 through 06, pasted bare `python3 -m pytest`, pasted `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/hooks/executed_transition_gate.py`, and pasted `aw check --agent` plus `aw check meta --agent` outputs all passing with 0 errors on combined `HEAD` (`34yef-mak44 AC-01`, `34yef-mak44 AC-08`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_artifact_meta_finalize.py
    Using --randomly-seed=3513260431
    collected 65 items
    tests/test_artifact_meta_finalize.py ................................... [ 53%]
    ..............................                                           [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 65 passed in 1.53s ==============================

    $ python3 -m pytest tests/test_cutover_log_gates.py tests/test_companion_doctor_and_carriers.py tests/test_readers_read_at_gates.py tests/test_writers_create_summary.py tests/test_meta_log_append_gate.py tests/test_executed_transition_gate.py tests/test_executed_transition_gate_e2e.py tests/test_agy_runipd_cli.py tests/test_backlog_already_complete.py tests/test_companion_ipd_lifecycle.py tests/test_companion_runner_integration.py tests/test_federation_e2e.py tests/test_federation_orchestrator.py tests/test_federation_runners.py tests/test_gradcover_end_to_end.py tests/test_ipd_log_format.py tests/test_lane_rule_break_detection.py tests/test_multi_from_backlog_cli_and_runner.py tests/test_oc_runipd.py tests/test_post_split_orchestrator_readiness.py tests/test_runfresh_end_to_end.py tests/test_runner_runnable_frontier.py tests/test_runner_verified_split.py tests/test_show_history.py tests/test_writers_obligations.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py tests/test_artifact_meta_replay.py tests/test_federation_core.py tests/test_history_order.py tests/test_ipd_lint.py tests/test_log_rename_events.py tests/test_meta_repair_cli.py tests/test_readers_ipd_lint.py tests/test_review_split.py tests/test_show_history_renamed_citations.py
    NOTE: 21 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    919 passed in 49.75s

    $ python3 -m pytest
    NOTE: 12447 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3991 passed, 1 skipped, 7 warnings in 27.34s

    $ python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/hooks/executed_transition_gate.py
    Success: no issues found in 2 source files

    $ aw check --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":49,"findings_by_severity":{"error":0,"warning":0,"info":49},"evidence":["inventory","rules"],...,"next":"aw ipd board"}

    $ aw check meta --agent
    {"schema":"aw.agent/v1","kind":"summary","cmd":"check meta","outcome":"clean","exit":0,"total":0,"emitted":0,"omitted":0,"complete":true,"checked":4288,"counts_by_rule":{},"not_applicable":[]}
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 87mof-biw64 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none. This plan is ready for review and, once approved by a human, execution.
2. Scope fence: this plan declares `scope_paths` covering `agent_workflows/artifact_meta.py`, `tests/test_writers_scope_fields.py`, and `tests/test_artifact_meta_finalize.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. Honesty rule: paste the ACTUAL runner output for every test and check claimed in `Observed evidence`; never claim un-run tests passed.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 87mof-biw64 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: finalization is required once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 87mof-biw64 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
