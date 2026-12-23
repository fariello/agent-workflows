---
id: 10fet-voq47
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/10fet-voq47.jsonl; use `aw show 10fet-voq47`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set tmpleak to eliminate pytest /tmp inode leaks

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate four child Implementation Plan Documents (IPDs) in plan Set `tmpleak` to resolve backlog item `40puz-wod72` so pytest suites clean up all temporary files and directories and long runner sessions cannot exhaust `/tmp` tmpfs inodes.
Child `66jop-cek67` (Order 01) adds guaranteed temporary-directory teardown to the seven dependency-gate, dependency-check, check-engine, IPD authoring/lint, priority, and backlog test suites (`aw_depgate_*`, `aw_depgate_inst_*`, `aw_depchk_*`, and `tmp*` leaks).
Child `72wes-fib69` (Order 02) adds guaranteed temporary-directory teardown to the eight IPD-set, plans archive/index, and research archive/create/index test suites (`tmp*` leaks).
Child `70ris-cok76` (Order 03) adds guaranteed temporary-directory and temporary-file teardown to the six runner, telemetry, run-recovery, fix-it-caps, gate-answer, and core-tier-selection test suites.
Child `86cub-hap72` (Order 04) hardens process-cached template directory cleanup at pytest shutdown (`conftest.py`, `tests/support.py`, `tests/repo_template.py`, `tests/conformance_matrix.py`, and `tests/record_builder.py`), wraps `agent_workflows/suite_cache.py::run_full_suite` in a per-invocation `TMPDIR`, adds behavioral zero-leak regression tests in `tests/test_tmp_inode_cleanup.py`, and executes whole-Set zero-leak and repository conformance verification on combined HEAD.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set tmpleak children

- [ ] E-01 CONFIRM 66jop-cek67 REACHED executed
  - Depends on: none
  - Expected outcome: Child `66jop-cek67` adds guaranteed teardown to `tests/test_ipd_dependency_statement_gate.py`, `tests/test_ipd_dependency_check.py`, `tests/test_check_engine.py`, `tests/test_ipd_authoring.py`, `tests/test_ipd_lint.py`, `tests/test_plan_priority_required.py`, and `tests/test_backlog.py`, verifies zero leftover entries in an isolated `TMPDIR`, and reaches `executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM 72wes-fib69 REACHED executed
  - Depends on: none
  - Expected outcome: Child `72wes-fib69` adds guaranteed teardown to `tests/test_ipd_set_plan.py`, `tests/test_ipd_set_executor.py`, `tests/test_exec_set_workflow.py`, `tests/test_plans_archive.py`, `tests/test_plans_index.py`, `tests/test_research_archive.py`, `tests/test_research_cmd_create.py`, and `tests/test_research_index.py`, verifies zero leftover entries in an isolated `TMPDIR`, and reaches `executed`.
  - Execution state: pending

- [ ] E-03 CONFIRM 70ris-cok76 REACHED executed
  - Depends on: none
  - Expected outcome: Child `70ris-cok76` adds guaranteed teardown to `tests/test_oc_runipd.py`, `tests/test_run_analytics_telemetry.py`, `tests/test_run_recovery_cli.py`, `tests/test_fix_it_global_caps.py`, `tests/test_gate_answer_record_released.py`, and `tests/test_core_tier_selection.py`, verifies zero leftover entries in an isolated `TMPDIR`, and reaches `executed`.
  - Execution state: pending

- [ ] E-04 CONFIRM 86cub-hap72 REACHED executed
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Child `86cub-hap72` wires process-cached template teardown on pytest shutdown, scopes `agent_workflows/suite_cache.py::run_full_suite` `TMPDIR` per invocation, adds behavioral regression tests in `tests/test_tmp_inode_cleanup.py`, passes whole-Set isolated-`TMPDIR` zero-leak verification across all 21 repaired modules plus bare `python3 -m pytest`, `mypy`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent`, and reaches `executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `66jop-cek67` | `20261222-tmpleak-01-66jop-cek67-add-guaranteed-teardown-to-dependency-check-engine-and-ipd-t.ipd.md` | Add guaranteed teardown to `tests/test_ipd_dependency_statement_gate.py`, `tests/test_ipd_dependency_check.py`, `tests/test_check_engine.py`, `tests/test_ipd_authoring.py`, `tests/test_ipd_lint.py`, `tests/test_plan_priority_required.py`, and `tests/test_backlog.py`. | none |
| 02 | `72wes-fib69` | `20261222-tmpleak-02-72wes-fib69-add-guaranteed-teardown-to-set-plan-set-executor-plans-and-r.ipd.md` | Add guaranteed teardown to `tests/test_ipd_set_plan.py`, `tests/test_ipd_set_executor.py`, `tests/test_exec_set_workflow.py`, `tests/test_plans_archive.py`, `tests/test_plans_index.py`, `tests/test_research_archive.py`, `tests/test_research_cmd_create.py`, and `tests/test_research_index.py`. | none |
| 03 | `70ris-cok76` | `20261222-tmpleak-03-70ris-cok76-add-guaranteed-teardown-to-runner-telemetry-gate-and-tier-se.ipd.md` | Add guaranteed teardown to `tests/test_oc_runipd.py`, `tests/test_run_analytics_telemetry.py`, `tests/test_run_recovery_cli.py`, `tests/test_fix_it_global_caps.py`, `tests/test_gate_answer_record_released.py`, and `tests/test_core_tier_selection.py`. | none |
| 04 | `86cub-hap72` | `20261222-tmpleak-04-86cub-hap72-harden-session-template-cleanup-suite-tmpdir-containment-and.ipd.md` | Drain shared process-cached template dirs at pytest shutdown, contain `suite_cache.run_full_suite` in a per-run `TMPDIR`, add `tests/test_tmp_inode_cleanup.py`, and run whole-Set zero-leak and conformance checks on combined HEAD. | `executed:66jop-cek67, executed:72wes-fib69, executed:70ris-cok76` |

### Set sequence and dependency flow

```mermaid
flowchart TD
    O1["Order 01: 66jop-cek67 (dependency, check-engine, IPD, priority, backlog tests)"] --> O4["Order 04: 86cub-hap72 (template teardown, suite TMPDIR, zero-leak regression + whole-Set verify)"]
    O2["Order 02: 72wes-fib69 (set-plan, set-executor, plans, research tests)"] --> O4
    O3["Order 03: 70ris-cok76 (runner, telemetry, recovery, gate, tier tests)"] --> O4
    O4 --> Done{"All 4 children terminal on disk?"}
    Done -->|Yes| Retire["Runner retires orchestrator 10fet-voq47 to executed"]
    Done -->|No| Hold["Orchestrator remains pending"]
```

## Completion criteria (the whole Set is done only when)

- `tests/test_ipd_dependency_statement_gate.py`, `tests/test_ipd_dependency_check.py`, `tests/test_check_engine.py`, `tests/test_ipd_authoring.py`, `tests/test_ipd_lint.py`, `tests/test_plan_priority_required.py`, and `tests/test_backlog.py` pass with zero failures and leave zero entries in an isolated `TMPDIR`. Owner: `66jop-cek67`.
- `tests/test_ipd_set_plan.py`, `tests/test_ipd_set_executor.py`, `tests/test_exec_set_workflow.py`, `tests/test_plans_archive.py`, `tests/test_plans_index.py`, `tests/test_research_archive.py`, `tests/test_research_cmd_create.py`, and `tests/test_research_index.py` pass with zero failures and leave zero entries in an isolated `TMPDIR`. Owner: `72wes-fib69`.
- `tests/test_oc_runipd.py`, `tests/test_run_analytics_telemetry.py`, `tests/test_run_recovery_cli.py`, `tests/test_fix_it_global_caps.py`, `tests/test_gate_answer_record_released.py`, and `tests/test_core_tier_selection.py` pass with zero failures and leave zero entries in an isolated `TMPDIR`. Owner: `70ris-cok76`.
- Shared process-cached template directories (`aw-test-home-*`, `aw_installed_tpl_*`, `aw_seeded_template_*`, `aw_template_repo_*`, `aw_world_tpl_*`, `aw-rb-dryrun-*`, `aw-conforming-orch-*`, `aw-init-repo-tpl-*`, `aw-template-git-repo-*`) drain deterministically at pytest shutdown (`pytest_unconfigure` plus `atexit`), `agent_workflows/suite_cache.py::run_full_suite` isolates every non-cached suite run inside a per-invocation `TMPDIR`, `tests/test_tmp_inode_cleanup.py` passes, and whole-Set verification on combined HEAD confirms zero leftover entries across all 21 repaired modules plus clean bare `python3 -m pytest`, `mypy`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent`. Owner: `86cub-hap72`.

## Cross-IPD validation

- Orders 01, 02, and 03 (`66jop-cek67`, `72wes-fib69`, and `70ris-cok76`) declare strictly disjoint `scope_paths` so they run safely in parallel, and each independently proves zero leftover entries in an isolated `TMPDIR` for its own modules before Order 04 starts. Owners: `66jop-cek67`, `72wes-fib69`, `70ris-cok76`.
- Child `86cub-hap72` validates combined HEAD after Orders 01 through 03 have all merged: running all 21 repaired test modules plus `tests/test_tmp_inode_cleanup.py` and `tests/test_suite_cache.py` in one isolated `TMPDIR` to prove zero leftover files or directories, and running bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent`. Owner: `86cub-hap72`.

## Deferred / out of scope (with reason)

- Rewriting the 74 `unittest.TestCase` classes whose `setUp` calls `tempfile.mkdtemp()` and whose matching `tearDown` already removes the exact attribute via `shutil.rmtree(..., ignore_errors=True)`: audited with zero attribute mismatches; on passing runs they leak zero entries, and any abnormal runner termination is contained by `86cub-hap72`'s per-run `TMPDIR` in `agent_workflows/suite_cache.py`.
  - Carrier-Declined: audited tearDown methods already remove every setUp mkdtemp directory on normal runs, and Order 04 (86cub-hap72) contains abnormal runner exits via suite_cache.py scoped TMPDIR.

## Scope check

- Over-scope: none. This orchestrator coordinates only Set `tmpleak` children `66jop-cek67`, `72wes-fib69`, `70ris-cok76`, and `86cub-hap72` and performs no direct code edits.
- Under-scope: none. Every audited uncleaned `tempfile.mkdtemp()` and `NamedTemporaryFile(delete=False)` test site across the repository (21 test files), shared process-cached template directory teardown, runner `TMPDIR` containment for long sessions, behavioral regression testing, and whole-Set verification are owned by concrete child plans in this Set.

## Required tests / validation

This orchestrator runs no tests directly; each child owns its own validation:

- Child `66jop-cek67`: isolated-`TMPDIR` zero-leak pytest run of `tests/test_ipd_dependency_statement_gate.py`, `tests/test_ipd_dependency_check.py`, `tests/test_check_engine.py`, `tests/test_ipd_authoring.py`, `tests/test_ipd_lint.py`, `tests/test_plan_priority_required.py`, and `tests/test_backlog.py`, plus bare `python3 -m pytest`.
- Child `72wes-fib69`: isolated-`TMPDIR` zero-leak pytest run of `tests/test_ipd_set_plan.py`, `tests/test_ipd_set_executor.py`, `tests/test_exec_set_workflow.py`, `tests/test_plans_archive.py`, `tests/test_plans_index.py`, `tests/test_research_archive.py`, `tests/test_research_cmd_create.py`, and `tests/test_research_index.py`, plus bare `python3 -m pytest`.
- Child `70ris-cok76`: isolated-`TMPDIR` zero-leak pytest run of `tests/test_oc_runipd.py`, `tests/test_run_analytics_telemetry.py`, `tests/test_run_recovery_cli.py`, `tests/test_fix_it_global_caps.py`, `tests/test_gate_answer_record_released.py`, and `tests/test_core_tier_selection.py`, plus bare `python3 -m pytest`.
- Child `86cub-hap72`: `tests/test_tmp_inode_cleanup.py`, `tests/test_suite_cache.py`, whole-Set isolated-`TMPDIR` zero-leak pytest run across all 21 repaired modules from Orders 01 through 03, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent`.

## Open questions

No open questions. Backlog `40puz-wod72` and the full-suite audit establish every leaking test module, shared template teardown gap, and runner containment requirement.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `aw show 66jop-cek67 --history` output confirming `66jop-cek67` transitioned to `executed`, plus confirmation from the executed child plan (`aw show 66jop-cek67`, or the runner's automated retirement check) that all five child validation items recorded `Result: pass`.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Pasted `aw show 72wes-fib69 --history` output confirming `72wes-fib69` transitioned to `executed`, plus confirmation from the executed child plan (`aw show 72wes-fib69`, or the runner's automated retirement check) that all five child validation items recorded `Result: pass`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Pasted `aw show 70ris-cok76 --history` output confirming `70ris-cok76` transitioned to `executed`, plus confirmation from the executed child plan (`aw show 70ris-cok76`, or the runner's automated retirement check) that all four child validation items recorded `Result: pass`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Pasted `aw show 86cub-hap72 --history` output confirming `86cub-hap72` transitioned to `executed`, plus confirmation from the executed child plan (`aw show 86cub-hap72`, or the runner's automated retirement check) that all five child validation items recorded `Result: pass`, including whole-Set isolated-`TMPDIR` zero-leak verification across all 21 repaired modules plus bare `python3 -m pytest`, `mypy`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent`.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 10fet-voq47 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: this orchestrator owns no source files; its sole declared path is `.aw/records/plans/pending/20261222-tmpleak-00-10fet-voq47-coordinate-set-tmpleak-to-eliminate-pytest-tmp-inode-leaks.ipd.md`, and all implementation work is performed by children `66jop-cek67`, `72wes-fib69`, `70ris-cok76`, and `86cub-hap72`. Justify any out-of-scope edit at finalize with `--scope-reason`; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs when verifying child completion; never claim un-run checks passed.
4. Commit and push: commit only path-scoped changes via `aw commit 10fet-voq47 -- <paths>`; never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once every child (`66jop-cek67`, `72wes-fib69`, `70ris-cok76`, and `86cub-hap72`) reaches a terminal status on disk. When running under a runner (`AW_EXECUTION_ROLE=worker` or an automated Set run), the runner retires `10fet-voq47` to `executed` automatically and a worker must not call `aw ipd finalize`; in a standalone session outside a runner, run `aw ipd finalize 10fet-voq47 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
