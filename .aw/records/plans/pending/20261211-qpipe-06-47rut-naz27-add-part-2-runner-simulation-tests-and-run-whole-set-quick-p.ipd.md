---
id: 47rut-naz27
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/47rut-naz27.jsonl; use `aw show 47rut-naz27`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add Part 2 runner simulation tests and run whole-Set quick-pipeline verification

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Deliver end-to-end Part 2 runner simulation tests in `tests/test_quick_pipeline_simulation.py` verifying review-to-execution ledger separation, isolated worktree execution, `standard`-tier fallback preservation, the resolved 2026-12-12 `OQ-05` Option (a) opt-in rule, and `lifecycle_policy` gating, and run whole-Set validation across all shipped quick-pipeline suites for approved specification `96kuv-bif43`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: End-to-end runner simulation and whole-Set verification

- [x] E-01 Create end-to-end runner simulation tests in `tests/test_quick_pipeline_simulation.py` driving a scratch git repository with stubbed host turns (zero live LLM spawns) through the real `runner_shared` queue, state ledger, and worktree lifecycle (`96kuv-bif43 R-08`, `96kuv-bif43 R-09`, `96kuv-bif43 R-10`).
  1. Simulate a quick plan created via `aw ipd quick` whose review turn records `review_depth: standard` and approving readiness: assert the plan stops at `reviewed` for normal approval (or standard `--full-auto`), and assert its `review_depth`, event-log workflow history, and review record are unchanged by any quick-pipeline code.
  2. Simulate the Part 2 auto-approval matrix under the resolved 2026-12-12 `OQ-05` Option (a) rule implemented in `21wid-qam78` (`quickpipe.auto_approve_without_full_auto: true` in `.aw/config/project.json` without `--full-auto`, while keeping `--full-auto` unchanged): assert that a qualifying `simple` quick plan with approving readiness and opt-in enabled transitions to `auto-approved` (never `approved`, attributed to `quick-pipeline` rather than `--full-auto`) and emits `ipd-auto-approved` in `events.jsonl`; assert that the same plan when `quickpipe.auto_approve_without_full_auto` is absent or `false` (without `--full-auto`), with `readiness: no-go`, with `review_depth: standard`, without `pipeline: quick`, edited after creation to fail a Section 3.2 rule (for example 3 `E-*` items, an excluded path, or an unresolved `format: v2` metadata-log blocking open question), or under a `.aw/config/project.json` `lifecycle_policy` denying `ipd:reviewed->auto-approved` is NOT auto-approved and remains `reviewed` (and on `lifecycle_policy` denial logs `ipd-auto-approve-refused` and does not re-dispatch `action: execute`).
  3. Simulate a contiguous review-then-execute run (without `--full-auto`, opt-in enabled) on a qualifying `simple` quick plan: assert the run ledger (`state.json` `attempts`) records two distinct attempts (review attempt followed by execution attempt), the execution attempt runs in its own isolated lane worktree (`isolate_worktree`, distinct from the main checkout), and the finalized plan keeps its `.ipd.md` file, event-log workflow history, review record, and `E-*`/`V-*` evidence intact.
  - Depends on: none
  - Expected outcome: End-to-end runner simulation tests verify fallback preservation, every Part 2 opt-in, auto-approval, and refusal branch (including `format: v2` blocking open questions and `lifecycle_policy` denial), separate review/execution ledger attempts, isolated lane worktree execution, and full artifact retention (`96kuv-bif43 R-08`, `96kuv-bif43 R-09`, `96kuv-bif43 R-10`).
  - Execution state: performed

- [x] E-02 Run whole-Set validation across all Part 1 and Part 2 quick-pipeline test suites, static type checks, repository health checks, and commit path-scoped via `aw commit 47rut-naz27 -- <paths>` (`96kuv-bif43 R-01`, `96kuv-bif43 R-10`).
  1. Run `python3 -m pytest -v tests/test_quick_pipeline_admission.py tests/test_ipd_quick_cli.py tests/test_plan_bug_release_gate.py tests/test_quick_pipeline_runner.py tests/test_quick_pipeline_simulation.py` (plus `tests/test_ipd_set_approved_by_human.py` only if optional sibling `69xaf-fov13` was reopened and reached `executed`).
  2. Run `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, `aw check release-gates`, `aw attention --check`, and `aw sanitize --agent`.
  3. Confirm every executed child plan in Set `qpipe` (`90bof-xow27`, `39zuj-qah75`, `29mem-vag24`, `21wid-qam78`) executed strictly through the approved-plan lifecycle (`96kuv-bif43 R-01`; optional sibling `69xaf-fov13` was declined per the 2026-12-12 `OQ-03` decision and is retired `not-executed`), and commit `tests/test_quick_pipeline_simulation.py` (plus this plan) via `aw commit 47rut-naz27 -- <paths>`.
  - Depends on: E-01
  - Expected outcome: Combined Set `qpipe` tests, full mypy, bare full pytest, `aw check release-gates`, `aw attention --check`, and `aw sanitize --agent` pass with zero failures, and a clean path-scoped commit lands (`96kuv-bif43 R-01`, `96kuv-bif43 R-10`).
  - Execution state: performed

## Project conventions discovered (Step 0)

- Runner simulation tests in this repository use temporary git repositories with stubbed host execution callbacks driving `runner_shared.initialize_run_core`, `runner_shared.execute_item_core`, and real `git worktree` isolation, without invoking live LLM hosts.
- `runner_shared.execute_item_core` appends per-attempt records to `item["attempts"]` in `state.json` and writes `ipd-auto-approved` events to `events.jsonl`.
- Bare `python3 -m pytest` uses `pyproject.toml`'s xdist and randomization defaults (`GEMINI.md` Rule 5).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | Spec `96kuv-bif43` Section 7.2 Order 04 and Section 9 (`AC-04`, `AC-06`, `AC-07`) | Part 1 CLI/admission/bug-gate tests ship with Orders 01, 02, and 03 (`90bof-xow27`, `39zuj-qah75`, `29mem-vag24`), while Part 2 runner simulation (`AC-04`, `AC-06`, `AC-07`) and whole-Set verification belong here after Order 05 (`21wid-qam78`). |
| F-02 | `agent_workflows/runner_shared.py::execute_item_core` | A contiguous review-then-execute run records separate attempts in `state.json` and isolates execution in its own worktree lane; simulation tests can assert both directly from `state.json` and the worktree path passed to the stubbed executor. |

## Proposed changes (ordered, validatable)

1. `E-01`: Create `tests/test_quick_pipeline_simulation.py` covering `AC-04`, `AC-06`, and `AC-07` in a scratch git repository with stubbed host turns.
2. `E-02`: Run combined Set `qpipe` pytest suites, `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, `aw check release-gates`, `aw attention --check`, and `aw sanitize --agent`, then commit path-scoped.

```mermaid
flowchart LR
    P1["Part 1 Artifacts (90bof-xow27, 39zuj-qah75, 29mem-vag24)"] --> Sim["Runner Simulation (tests/test_quick_pipeline_simulation.py)"]
    P2["Part 2 Runner Wiring (21wid-qam78)"] --> Sim
    Sim --> AC["Verify AC-04, AC-06, AC-07 (fallback, policy matrix, ledger attempts, lane worktree)"]
    AC --> Gate["Whole-Set Gate: pytest, mypy, check release-gates, attention, sanitize"]
```

## Deferred / out of scope (with reason)

- Production code for Part 1 (`ipd_schema`, `config`, `quick_pipeline`, `ipd_lint`, `ipd_authoring`, `cli`, `command_surface`, `check_engine`) and Part 2 (`config`, `quick_pipeline`, `runner_shared`): owned by prerequisite children `90bof-xow27`, `39zuj-qah75`, `29mem-vag24`, and `21wid-qam78`.
  - Carrier: 90bof-xow27, 39zuj-qah75, 29mem-vag24, 21wid-qam78
  - Carrier-Evidence: .aw/records/plans/executed/20261211-qpipe-01-90bof-xow27-register-pipeline-metadata-quickpipe-excluded-paths-config-a.ipd.md
- Mechanical `--by-human` enforcement on `aw ipd set approved` (declined by the maintainer on 2026-12-12 under `96kuv-bif43` `OQ-03`): optional sibling child `69xaf-fov13` (Order 04) was retired `not-executed`.
  - Carrier-Declined: spec 96kuv-bif43 OQ-03 declined by the maintainer on 2026-12-12; plan 69xaf-fov13 retired not-executed.
- Transitioning specification `96kuv-bif43` to `implemented`: human-only transition with executed-Set evidence (`96neb-muh63` Section 6.4).
  - Carrier-Declined: maintainer-only transition outside automated plan execution.

## Scope check

- Over-scope: none. Only `tests/test_quick_pipeline_simulation.py` (plus this plan) is modified.
- Under-scope: none. Every Part 2 acceptance criterion (`AC-04`, `AC-06`, `AC-07`) and whole-Set verification check is covered here.

## Required tests / validation

- `python3 -m pytest -v tests/test_quick_pipeline_simulation.py` (`V-01`, `V-02`).
- Combined Set `qpipe` test suites, `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, `aw check release-gates`, `aw attention --check`, and `aw sanitize --agent` (`V-02`).

## Spec / documentation sync

- None; this plan adds simulation tests and runs whole-Set validation only. Part 1 and Part 2 documentation updates live in `29mem-vag24` (Order 03) and `21wid-qam78` (Order 05).

## Open questions

No open questions on this plan. Prerequisite child `21wid-qam78` (Order 05) carries `OQ-01` for spec `96kuv-bif43` `OQ-05`, which the maintainer resolved on 2026-12-12 (`e3ebb605d`) selecting Option (a) (off-by-default repository opt-in governed by `lifecycle_policy`, keeping existing `--full-auto` behavior unchanged).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste full verbose pytest output from `python3 -m pytest -v tests/test_quick_pipeline_simulation.py` showing 0 failures across: (a) `standard`-tier quick plan stopping at `reviewed` with unchanged `review_depth`, workflow history, and review record (`96kuv-bif43 AC-04`), (b) Part 2 auto-approval matrix under resolved `OQ-05` Option (a) covering qualifying `simple` plan with opt-in enabled (`auto-approved`, attributed to `quick-pipeline`, never `approved`), opt-in absent/false without `--full-auto`, `no-go`, `standard` tier, non-quick plan, post-creation Section 3.2 violation (including a `format: v2` metadata-log blocking open question), and `96neb-muh63` `lifecycle_policy` denial (`ipd-auto-approve-refused`, no re-dispatch) (`96kuv-bif43 AC-06`), and (c) contiguous run ledger (`state.json` attempts and worktree path) proving review and execution are separate attempts with execution in its own isolated lane worktree (`96kuv-bif43 AC-07`). Code path: `tests/test_quick_pipeline_simulation.py` (added by E-01) driving `agent_workflows/runner_shared.py`, `agent_workflows/quick_pipeline.py`, and `agent_workflows/config.py`.
  - Observed evidence:
    - `python3 -m pytest -v tests/test_quick_pipeline_simulation.py` (exit 0):
      ```text
      6 workers [13 items]
      .............                                                            [100%]
      ============================== 13 passed in 4.77s ==============================
      ```
    - Per-test verbose run `python3 -m pytest -o addopts="" -v tests/test_quick_pipeline_simulation.py` after committing `tests/test_quick_pipeline_simulation.py` (exit 0):
      ```text
      collected 13 items

      tests/test_quick_pipeline_simulation.py::test_simulation_part2_disqualifying_matrix_remains_reviewed_without_execute[post_creation_v2_blocking_oq-project_cfg7-True-simple-go-pending-approval-None-True] PASSED [  7%]
      tests/test_quick_pipeline_simulation.py::test_simulation_part2_disqualifying_matrix_remains_reviewed_without_execute[post_creation_3_e_items-project_cfg5-True-simple-go-pending-approval-_mutate_add_three_e_items-False] PASSED [ 15%]
      tests/test_quick_pipeline_simulation.py::test_simulation_lifecycle_policy_denial_logs_refusal_and_blocks_execute PASSED [ 23%]
      tests/test_quick_pipeline_simulation.py::test_simulation_part2_qualifying_simple_quick_plan_auto_approves_without_full_auto PASSED [ 30%]
      tests/test_quick_pipeline_simulation.py::test_simulation_standard_tier_fallback_preserves_depth_history_and_review_record PASSED [ 38%]
      tests/test_quick_pipeline_simulation.py::test_simulation_full_auto_behavior_unchanged_with_quick_opt_in_disabled PASSED [ 46%]
      tests/test_quick_pipeline_simulation.py::test_simulation_part2_disqualifying_matrix_remains_reviewed_without_execute[opt_in_false-project_cfg1-True-simple-go-pending-approval-None-False] PASSED [ 53%]
      tests/test_quick_pipeline_simulation.py::test_simulation_part2_disqualifying_matrix_remains_reviewed_without_execute[readiness_no_go-project_cfg2-True-simple-no-go-None-False] PASSED [ 61%]
      tests/test_quick_pipeline_simulation.py::test_simulation_part2_disqualifying_matrix_remains_reviewed_without_execute[review_depth_standard-project_cfg3-True-standard-go-pending-approval-None-False] PASSED [ 69%]
      tests/test_quick_pipeline_simulation.py::test_simulation_contiguous_review_then_execute_ledger_worktree_and_retention PASSED [ 76%]
      tests/test_quick_pipeline_simulation.py::test_simulation_part2_disqualifying_matrix_remains_reviewed_without_execute[without_pipeline_quick-project_cfg4-False-simple-go-pending-approval-None-False] PASSED [ 84%]
      tests/test_quick_pipeline_simulation.py::test_simulation_part2_disqualifying_matrix_remains_reviewed_without_execute[post_creation_excluded_path-project_cfg6-True-simple-go-pending-approval-_mutate_add_excluded_scope-False] PASSED [ 92%]
      tests/test_quick_pipeline_simulation.py::test_simulation_part2_disqualifying_matrix_remains_reviewed_without_execute[opt_in_absent-None-True-simple-go-pending-approval-None-False] PASSED [100%]
      ============================= 13 passed in 14.04s ==============================
      ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste outputs and exit codes from the combined Set `qpipe` pytest run (`tests/test_quick_pipeline_admission.py`, `tests/test_ipd_quick_cli.py`, `tests/test_plan_bug_release_gate.py`, `tests/test_quick_pipeline_runner.py`, `tests/test_quick_pipeline_simulation.py`, plus `tests/test_ipd_set_approved_by_human.py` only if `69xaf-fov13` was reopened and executed), `python3 -m mypy agent_workflows` (exit 0), bare `python3 -m pytest` (0 failures), `aw check release-gates` (exit 0), `aw attention --check` (exit 0), `aw sanitize --agent` (clean), and `git show --stat HEAD` confirming only declared `scope_paths` (plus this plan) were committed via `aw commit 47rut-naz27 -- <paths>`.
  - Observed evidence:
    - Combined Set `qpipe` pytest run (`python3 -m pytest -v tests/test_quick_pipeline_admission.py tests/test_ipd_quick_cli.py tests/test_plan_bug_release_gate.py tests/test_quick_pipeline_runner.py tests/test_quick_pipeline_simulation.py`; optional sibling `69xaf-fov13` remains `not-executed` per 2026-12-12 `OQ-03` decision): exit 0, `188 passed in 9.80s`.
    - `python3 -m mypy agent_workflows`: exit 0, `Success: no issues found in 249 source files`.
    - Bare `python3 -m pytest`: exit 0, `3788 passed, 1 skipped, 7 warnings in 26.62s` (`0 unlisted slow tests`, within 30.00s core wall-time budget).
    - `aw check release-gates`: exit 0, `CONFORMS  84 release-gates checked` (`backlog 19, specs 5, plans 59, releases 1; errors 0, warnings 0, info 0`).
    - `aw attention --check`: exit 0, `aw attention --check: the view is valid. 4100 items checked, 0 violations.`
    - `aw sanitize --agent`: exit 0, `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12490,"findings":0,"evidence":["leak-scan"],"next":null}`.
    - Set `qpipe` child lifecycle audit (`aw show <id6> --history`): `90bof-xow27`, `39zuj-qah75`, `29mem-vag24`, and `21wid-qam78` all moved strictly through `draft -> to-review -> reviewed -> approved -> executed`; optional sibling `69xaf-fov13` moved `draft -> to-review -> reviewed -> not-executed`.
    - `git show --stat HEAD` after `aw commit 47rut-naz27 -- tests/test_quick_pipeline_simulation.py` (`05425fb6608dcbd13a4bbd1e76c260e0cc983f5d`):
      ```text
      commit 05425fb6608dcbd13a4bbd1e76c260e0cc983f5d (HEAD -> aw/lane/47rut-naz27)
          test(qpipe): add Part 2 runner simulation tests (47rut-naz27)
       tests/test_quick_pipeline_simulation.py | 1160 +++++++++++++++++++++++++++++++
       1 file changed, 1160 insertions(+)
      ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or authorized automated clear (`Status: auto-approved`) and after prerequisite children `29mem-vag24` (Order 03) and `21wid-qam78` (Order 05) reach `executed`. Open questions: none open on this plan (`OQ-05` resolved 2026-12-12 selecting Option (a)). Scope fence (declared `scope_paths` in `.aw/records/meta/47rut-naz27.jsonl`, inspected with `aw show 47rut-naz27`): `tests/test_quick_pipeline_simulation.py` (plus this plan); justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste actual command output for every verification claimed in `V-01` and `V-02`; never claim tests pass without running them. Commit only scoped changes with `aw commit 47rut-naz27 -- <paths>`; never push. Lifecycle ownership: under a managed runner lane, the runner owns `aw ipd begin` before execution and `aw ipd finalize` after execution (worker-role processes must not invoke `begin` or `finalize`, per `C-8`); outside a managed runner lane, run `aw ipd begin 47rut-naz27 --actor <agent/model>` before editing and finalize only through `aw ipd finalize 47rut-naz27 --actor <agent/model> --message "<summary>" --apply` after every `E-*` is `performed` and every `V-*` is `pass` (never use a raw `git mv` to `executed/`).
