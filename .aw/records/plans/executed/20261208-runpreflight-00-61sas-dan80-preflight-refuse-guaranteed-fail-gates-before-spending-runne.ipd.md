---
id: 61sas-dan80
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/61sas-dan80.jsonl; use `aw show 61sas-dan80`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Preflight-refuse guaranteed fail-gates before spending runner turns (Set runpreflight)

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate the two child plans of Set `runpreflight` (`91caz-qon19` and `67gaq-zij25`) to deliver graduated backlog item `87hum-dez85`. Together, these child plans ensure `aw agy run`, `aw oc run`, and `aw kiro run` refuse pre-existing guaranteed fail-gates before creating lane worktrees or spending agent turns, and this orchestrator confirms that both child plans reach `executed`. This orchestrator carries no code, test, or documentation edits of its own.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Children

- [ ] E-01 CONFIRM 91caz-qon19 REACHED executed
  - Depends on: none
  - Expected outcome: `aw find plans 91caz-qon19` shows it under `.aw/records/plans/executed/`.
  - Execution state: pending

- [ ] E-02 CONFIRM 67gaq-zij25 REACHED executed
  - Depends on: E-01
  - Expected outcome: `aw find plans 67gaq-zij25` shows it under `.aw/records/plans/executed/`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `91caz-qon19` | `20261208-runpreflight-01-91caz-qon19-fix-worktree-relative-drift-matching-and-add-shared-runner-g.ipd.md` | Fixes worktree-relative drift path matching and release-sentinel attribution in `agent_workflows/production_checks.py::backlog_cross_tree`, creates the shared deterministic preflight module `agent_workflows/run_preflight.py` (Category A repo-wide and Category B item-level guaranteed fail-gates vs. Category C agent-satisfied exclusions), and adds behavioral unit tests in `tests/test_run_preflight.py`. | `none` |
| 02 | `67gaq-zij25` | `20261208-runpreflight-02-67gaq-zij25-wire-guaranteed-fail-gate-preflight-into-freeze-time-refusal.ipd.md` | Fixes the twin worktree-path substring bug in `agent_workflows/runner_shared.py::execute_item_core`, wires `agent_workflows/run_preflight.py` and non-`conforming` `ipd_lint` refusal into `agent_workflows/runner_shared.py::enforce_freeze_time_refusal`, adds the pre-dispatch Category A circuit-breaker and Category B item refusal in `agent_workflows/runner_shared.py::run_queue_core`, and adds multi-host behavioral tests in `tests/test_runner_preflight_fail_gates.py` across `aw agy run`, `aw oc run`, and `aw kiro run`. | `executed:91caz-qon19` |

```mermaid
flowchart TD
    C1["01: 91caz-qon19 (backlog_cross_tree worktree fix + run_preflight.py)"] --> C2["02: 67gaq-zij25 (runner_shared freeze-time & circuit-breaker wiring)"]
    C1 --> Orch["00: 61sas-dan80 (Orchestrator rollup)"]
    C2 --> Orch
```

Order 01 (`91caz-qon19`) runs first to ship `agent_workflows/production_checks.py::drift_location_rel_to_repo` and `agent_workflows/run_preflight.py`. Order 02 (`67gaq-zij25`) depends on `executed:91caz-qon19` and wires those shared primitives into `agent_workflows/runner_shared.py` so `aw agy run`, `aw oc run`, and `aw kiro run` inherit the freeze-time refusal and queue-loop circuit-breaker with zero host-wrapper duplication.

## Completion criteria (the whole Set is done only when)

- `agent_workflows/production_checks.py::backlog_cross_tree` matches drift locations relative to the repository root (via `agent_workflows/production_checks.py::drift_location_rel_to_repo`) instead of matching isolated worktree directory prefixes, and attributes `'next'` sentinel failures when the target item or a produced plan declares `- Blocks-Release: next`. `agent_workflows/run_preflight.py` evaluates every deterministic Category A (repo-wide) and Category B (item-level) guaranteed fail-gate while excluding Category C (agent-satisfied) checks and `info`-severity advisories. Owner: `91caz-qon19`.
- `agent_workflows/runner_shared.py` wires `agent_workflows/run_preflight.py` into `agent_workflows/runner_shared.py::enforce_freeze_time_refusal` (whole-run pre-durable refusal before `agent_workflows/runner_shared.py::mint_run_dir`, plus non-`conforming` `ipd_lint` refusal) and `agent_workflows/runner_shared.py::run_queue_core` (pre-dispatch Category A circuit-breaker halting cascading futile dispatches and Category B zero-turn item refusal for both orchestrator and non-orchestrator items). It also fixes the twin worktree-path substring bug in `agent_workflows/runner_shared.py::execute_item_core` release-gate warnings, and passes multi-host behavioral tests across `aw agy run`, `aw oc run`, and `aw kiro run` covering the concrete `87hum-dez85` 3-ungated-bugs plus 3-features backlog Set scenario. Owner: `67gaq-zij25`.

## Cross-IPD validation

- Shared helper and API contract alignment across `agent_workflows/production_checks.py`, `agent_workflows/run_preflight.py`, and `agent_workflows/runner_shared.py`: `67gaq-zij25` depends on `executed:91caz-qon19`. Its `V-01` through `V-04` checks execute `tests/test_runner_preflight_fail_gates.py` and `tests/test_freeze_time_refusal.py`, and its `V-05` check executes all seven targeted suites (`tests/test_runner_preflight_fail_gates.py`, `tests/test_run_preflight.py`, `tests/test_freeze_time_refusal.py`, `tests/test_backlog_production.py`, `tests/test_spec_production.py`, `tests/test_runner_shared.py`, and `tests/test_runner_delegation_and_host_independence.py`) against the combined code.
- Whole-Set static type safety, full test suite, and local leak hygiene: `91caz-qon19` (`V-05`) and `67gaq-zij25` (`V-05`) each run `python3 -m mypy`, bare `python3 -m pytest`, and `python3 -m agent_workflows check-local-leaks --agent` inside their isolated lanes while the runner's merge-and-revalidate gate revalidates each merged child on `main`.

## Deferred / out of scope (with reason)

- Preflight gating for uncommitted tracked edits on `main` overlapping queued plans or their `Scope-Paths`: already tracked by dedicated open backlog item `51roq-tew40` (`dirtyplanov`).
  - Carrier: 51roq-tew40
- Fixing `agent_workflows/check_engine.py::stale_record_scope_paths` false positives on net-new literal files under `.aw/records/`: already tracked by dedicated graduated backlog item `32saq-nid92` (`stalegatefix`).
  - Carrier: 32saq-nid92
- Bounded correction turns for post-turn `BACKLOG-GRADUATE-IPD` failures and remedy text alignment: already tracked by dedicated open backlog item `64nov-jep56` (`fixipdremedy`).
  - Carrier: 64nov-jep56
- Running whole-tree `aw check all`, `aw attention --check`, `check-local-leaks`, or synchronous `python3 -m pytest` inside startup preflight: declined to avoid false-positive refusals on non-gating warnings or historical stranded lanes and to preserve sub-second runner startup latency.
  - Carrier-Declined: only deterministic checks whose violation guarantees a runner `fail-gate` belong in `agent_workflows/run_preflight.py`.
- Wiring `aw ipd execute-set` automatic worker launch: declined because automatic worker launching is disabled in `agent_workflows/ipd_set_plan.py::run_execute_set` in this build.
  - Carrier-Declined: `aw ipd execute-set` does not launch agent turns in the current build.

## Scope check

- Over-scope: none. This orchestrator performs no edits of its own and tracks only the two child plans (`91caz-qon19` and `67gaq-zij25`) in Set `runpreflight`.
- Under-scope: none. Every requirement of graduated backlog item `87hum-dez85` (preflight refusal before creating worktrees or spending turns, codebase-wide guaranteed-fail-gate audit converted into deterministic Category A and B checks with Category C exclusions, and preventing cascading futile dispatches on repo-wide invariants across `aw agy run`, `aw oc run`, and `aw kiro run`) is assigned to `91caz-qon19` and `67gaq-zij25` in the table above.

## Required tests / validation

This orchestrator plan runs no tests of its own. Each child executes its own targeted behavioral suites, `python3 -m mypy`, bare `python3 -m pytest`, and leak scanning. Order 01 (`91caz-qon19`, `V-01` through `V-05`) validates `agent_workflows/production_checks.py::backlog_cross_tree` worktree-relative matching and `agent_workflows/run_preflight.py` Category A, B, and C behavior via `tests/test_run_preflight.py` and `tests/test_backlog_production.py`. Order 02 (`67gaq-zij25`, `V-01` through `V-05`) validates `agent_workflows/runner_shared.py` freeze-time refusal, `agent_workflows/runner_shared.py::run_queue_core` Category A circuit-breaking, Category B zero-turn item refusal, and `agent_workflows/runner_shared.py::execute_item_core` worktree warning filtering across `aw agy run`, `aw oc run`, and `aw kiro run` via `tests/test_runner_preflight_fail_gates.py`, `tests/test_run_preflight.py`, `tests/test_freeze_time_refusal.py`, `tests/test_backlog_production.py`, `tests/test_spec_production.py`, `tests/test_runner_shared.py`, `tests/test_runner_delegation_and_host_independence.py`, and bare `python3 -m pytest`.

## Open questions

### OQ-01: Why is backlog item `87hum-dez85` split into two child plans under Set `runpreflight`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Splitting into Order 01 (`91caz-qon19`, `agent_workflows/production_checks.py` fix, standalone `agent_workflows/run_preflight.py`, and unit tests) and Order 02 (`67gaq-zij25`, `agent_workflows/runner_shared.py` freeze-time and circuit-breaker wiring, and multi-host end-to-end tests) keeps each child at 5 E-items and 2 to 3 work `Scope-Paths` per the `IPD-Z603` right-sizing rule, while preserving clean review and validation boundaries.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `aw find plans 91caz-qon19` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `aw find plans 67gaq-zij25` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`) or authorized automated clearance (`status: auto-approved`) of this orchestrator and of each child (`91caz-qon19`, `67gaq-zij25`). EXECUTION CONTRACT: (1) All open questions (`OQ-01`) are resolved above. (2) Scope fence: this orchestrator performs no code, test, or documentation work of its own; its declared `scope_paths` covers only this plan file (do not expand scope casually; justify any out-of-scope edit with `--scope-reason` and any unmodified declared path with `--scope-ack` at finalize), and each child carries its own scope fence, test evidence, and path-scoped `aw commit`. (3) Under a managed runner (`aw agy run`, `aw oc run`, or `aw kiro run`), the runner enforces dependency order (`91caz-qon19` before `67gaq-zij25`) and owns retirement of this orchestrator once both children reach terminal status on disk (never via a hand-rolled `git mv`). (4) When executing by hand, execute the children in dependency order, confirm each with `aw find plans <child-id6>`, and paste the actual observed command output into `V-01` and `V-02` (hard MUST: never claim a child status you did not observe). (5) Lifecycle transition: this orchestrator MUST be retired to `executed/` (never via a hand-rolled `git mv`). In a standalone manual run, once every `E-*` reads `performed`, every `V-*` reads `pass` with pasted output, and `aw ipd lint --phase pre-transition` conforms, run `aw ipd finalize 61sas-dan80 --actor <agent/model> --message "<summary>" --apply` and commit only through `aw commit 61sas-dan80 -- <paths>` (never raw `git commit`, never `git add -A`, never push); under a managed runner (`aw agy run`, `aw oc run`, or `aw kiro run`), the runner owns retirement after both children reach terminal status on disk.
