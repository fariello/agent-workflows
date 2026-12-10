---
id: 85sof-pac55
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/85sof-pac55.jsonl; use `aw show 85sof-pac55`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set splitlaneint for runner verified mid-run IPD split integration

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

This orchestrator Implementation Plan Document (IPD) coordinates graduated backlog item `83fav-yog26` (`.aw/records/backlog/graduated/20261128-splitlaneint-01-83fav-yog26-runner-verified-split-lane-integration.backlog.md`) across two child IPDs in Set `splitlaneint`. Child `19nov-quk93` (Order 01) implements the fail-closed `VERIFIED_SPLIT` verifier verdict, `verified-split` verification disposition and runner status, deterministic split gate, verifier prompt guidance, lock-serialized non-finalizing lane integration with teardown in `agent_workflows/runner_shared.py`, and totality-guarded status registrations. Child `52yaj-taw47` (Order 02) updates `aw runs`, `aw runs watch`, dashboard summaries, analytics, and artifact audit, adds end-to-end `oc` and `agy` behavioral tests in `tests/test_runner_verified_split.py`, updates `CHANGELOG.md`, and performs whole-Set validation.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set splitlaneint children

- [ ] E-01 CONFIRM 19nov-quk93 REACHED executed
  - Depends on: none
  - Expected outcome: Child `19nov-quk93` implements `VERDICT_VERIFIED_SPLIT`, `VERIFY_DISP_VERIFIED_SPLIT`, `VERIFIED_SPLIT_STATUS`, `evaluate_verified_split_gate`, `integrate_verified_split_lane`, and `execute_item_core` wiring in `agent_workflows/runner_shared.py`, updates all totality-guarded status tables (`runner_shutdown.py`, `render_stream.py`, `lifecycle_style.py`, `attention.py`, `attention_contract.py`, `tests/test_terminal_status_vocabulary.py`, and `tests/test_outcome_word_ladder.py`), and passes its validation suite.
  - Execution state: pending

- [ ] E-02 CONFIRM 52yaj-taw47 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `52yaj-taw47` updates `run_viewer.py`, `run_dashboard.py`, `runs_watch.py`, `artifact_audit.py`, and `run_analytics.py`, adds end-to-end `oc` and `agy` behavioral tests in `tests/test_runner_verified_split.py`, updates `CHANGELOG.md`, and passes whole-Set validation across targeted suites, bare `python3 -m pytest`, `make typecheck`, `aw check all --agent`, and `aw sanitize --agent`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `19nov-quk93` | `20261210-splitlaneint-01-19nov-quk93-implement-fail-closed-verified-split-verdict-deterministic-s.ipd.md` | Implements `VERDICT_VERIFIED_SPLIT`, `VERIFY_DISP_VERIFIED_SPLIT`, `VERIFIED_SPLIT_STATUS`, `evaluate_verified_split_gate`, pure-ASCII verifier prompt guidance, lock-serialized non-finalizing `integrate_verified_split_lane` with teardown in `runner_shared.py`, and totality-guarded status table registrations. | none |
| 02 | `52yaj-taw47` | `20261210-splitlaneint-02-52yaj-taw47-add-verified-split-reporting-artifact-audit-oc-and-agy-behav.ipd.md` | Surfaces `verified-split` in `run_viewer.py`, `run_dashboard.py`, `runs_watch.py`, `artifact_audit.py`, and `run_analytics.py`, adds end-to-end `oc` and `agy` behavioral tests in `tests/test_runner_verified_split.py`, updates `CHANGELOG.md`, and runs whole-Set validation. | 01 |

The flowchart below shows the execution order across Set `splitlaneint`. The table above and `E-01` through `E-02` are normative.

```mermaid
flowchart LR
    B["Backlog 83fav-yog26"] --> C1["01 19nov-quk93 (VERIFIED_SPLIT verdict, split gate, lane integration, totality tables)"]
    C1 --> C2["02 52yaj-taw47 (aw runs, dashboard, watch, audit, oc and agy tests, CHANGELOG, whole-Set validation)"]
```

## Completion criteria (the whole Set is done only when)

- `agent_workflows/runner_shared.py` defines `VERDICT_VERIFIED_SPLIT`, `VERIFY_DISP_VERIFIED_SPLIT`, and `VERIFIED_SPLIT_STATUS` separate from `VERIFIED`, `BLOCKED`, and `fail-verify`, enforces the fail-closed deterministic split gate (recorded human gating-question answer in the current run, verifier `tests_run` evidence, clean committed lane, original IPD unfinalized in `pending/` with every newly added non-orchestrator prerequisite plan ID wired as an `executed:<pid>` edge in `Item-Dependencies`, passing `ipd_lint`, backlog validation, and tracked-tree `attention.scan`), enforces the combined-tree integration test gate (`make_integration_validation_runner(..., force_revalidate=True)`) and merges verified-split lanes under `aw integration-lock` without calling `aw ipd finalize`, removes the lane worktree and branch, cascades downstream dependents to `fail-depend`, refuses unauthorized or failing turns as `fail-verify` with preserved lanes, and keeps `DEFECT_REASK_SKIPPED_STATUSES` and every totality-guarded status table synchronized. Owner: `19nov-quk93`.
- `aw runs` (`run_viewer.py`), `aw runs watch` (`runs_watch.py`), dashboard summaries (`run_dashboard.py`), analytics (`run_analytics.py`), and `artifact_audit.py` report `verified-split` as a non-failure split outcome without `CLASS_REGRESSED` false positives (preserving `pending/`-only `allowed_lifecycle_pairs` and the 2026-09-05 finalize-evidence rule), behavioral tests in `tests/test_runner_verified_split.py` pass across both `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py` for authorized passing splits (confirming zero `attention.lane-stranded` findings post-teardown) as well as unauthorized splits, invalid split artifacts/checks, ordinary `BLOCKED` turns, and executor self-claims (all refusing as `fail-verify` with preserved lanes), `CHANGELOG.md` is updated with zero em or en dashes, and whole-Set validation (`python3 -m pytest`, `make typecheck`, `aw check all --agent`, `aw sanitize --agent`) passes cleanly. Owner: `52yaj-taw47`.

## Cross-IPD validation

- Child `19nov-quk93` lands and validates the core verified-split verdict, deterministic split gate, non-finalizing lock-serialized integration, and totality-guarded status tables (`tests/test_terminal_status_vocabulary.py`, `tests/test_outcome_word_ladder.py`, `tests/test_lifecycle_style.py`, `tests/test_attention.py`, `tests/test_retry_class_mapping.py`, `tests/test_runwire_state_translation.py`, `tests/test_run_exit_aggregate.py`, `tests/test_stranded_run_exit_code.py`, `tests/test_defect_report.py`, `tests/test_driver_prompt_ascii.py`, `tests/test_verifier_evidence.py`, `tests/test_oc_runipd.py`, and `tests/test_agy_runipd_cli.py`) before child `52yaj-taw47` begins. Owner: `19nov-quk93`.
- Child `52yaj-taw47` runs after `19nov-quk93`, verifies end-to-end integration of `19nov-quk93`'s shared runner mechanics with `run_viewer.py`, `run_dashboard.py`, `runs_watch.py`, `artifact_audit.py`, and `run_analytics.py` across both `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py` in `tests/test_runner_verified_split.py` plus the existing reporting and audit suites (`tests/test_run_viewer.py`, `tests/test_run_dashboard.py`, `tests/test_runs_watch.py`, `tests/test_artifact_audit.py`, and `tests/test_run_analytics.py`), and runs the full whole-Set validation suite (`python3 -m pytest`, `make typecheck`, `aw check all --agent`, and `aw sanitize --agent`). Owner: `52yaj-taw47`.

## Deferred / out of scope (with reason)

- Re-creating legacy top-level shims `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py`: declined in child `19nov-quk93` because active runners live under `agent_workflows/runners/`.
  - Carrier-Declined: pre-release architecture forbids restoring deprecated module shims; recorded in `19nov-quk93`.
- Supporting verified-split integration with validation disabled (`--no-validate`): declined in child `19nov-quk93` because backlog item `83fav-yog26` requires an independent verifier verdict after auditing the lane.
  - Carrier-Declined: conflicts with backlog `83fav-yog26` acceptance criteria; recorded in `19nov-quk93`.
- Amending approved specification `76hik-sih74` or implemented specification `40guz-bip54`, or mutating historical run logs from `run-20261128T034644Z-479405`: declined in child `52yaj-taw47`.
  - Carrier-Declined: out of scope for backlog `83fav-yog26` and historical runs are immutable; recorded in `52yaj-taw47`.

## Scope check

- Over-scope: this orchestrator owns coordination only and modifies no production code, tests, specifications, or changelog files.
- Under-scope: none. Every acceptance criterion of backlog item `83fav-yog26` is assigned to child `19nov-quk93` or child `52yaj-taw47` in `## Child IPDs, sequence, and dependencies`.

## Required tests / validation

This orchestrator runs no tests directly. Child `19nov-quk93` validates the shared runner vocabulary, deterministic split gate, verifier prompt ASCII and bijection invariants, non-finalizing integration, and totality-guarded status tables (`tests/test_terminal_status_vocabulary.py`, `tests/test_outcome_word_ladder.py`, `tests/test_lifecycle_style.py`, `tests/test_attention.py`, `tests/test_retry_class_mapping.py`, `tests/test_runwire_state_translation.py`, `tests/test_run_exit_aggregate.py`, `tests/test_stranded_run_exit_code.py`, `tests/test_defect_report.py`, `tests/test_driver_prompt_ascii.py`, `tests/test_verifier_evidence.py`, `tests/test_oc_runipd.py`, `tests/test_agy_runipd_cli.py`, bare `python3 -m pytest`, `make typecheck`, `aw check all --agent`, and `aw sanitize --agent`). Child `52yaj-taw47` executes the end-to-end `oc` and `agy` behavioral suite (`tests/test_runner_verified_split.py`), reporting and artifact-audit suites (`tests/test_run_viewer.py`, `tests/test_run_dashboard.py`, `tests/test_runs_watch.py`, `tests/test_artifact_audit.py`, and `tests/test_run_analytics.py`), whole-Set regression suites, and final whole-Set validation (`python3 -m pytest`, `make typecheck`, `aw check all --agent`, and `aw sanitize --agent`).

## Open questions

None. All token names, fail-closed gate conditions, non-finalizing integration mechanics, reporting surfaces, and `oc`/`agy` behavioral test cases are resolved from backlog item `83fav-yog26` and existing repository contracts (`RETIRED_STATUS`, `_VERDICT_TABLE`, `question_inbox`, and `integrate_retired_lane`).

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: pasted `aw show 19nov-quk93` (optionally supplemented by `aw ipd board --set splitlaneint`) confirming child `19nov-quk93` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: pasted `aw show 52yaj-taw47` (optionally supplemented by `aw ipd board --set splitlaneint`) confirming child `52yaj-taw47` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-04` evidence recorded.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: orchestration only.

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/85sof-pac55.jsonl`) and after `aw ipd coverage 85sof-pac55` records that every parent obligation is child-covered. Open questions: none.

Scope fence (declared in `.aw/records/meta/85sof-pac55.jsonl`): `.aw/records/plans/pending/20261210-splitlaneint-00-85sof-pac55-coordinate-set-splitlaneint-for-runner-verified-mid-run-ipd.ipd.md`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command output verifying child statuses into `V-01` and `V-02`; never claim child execution without verifying it on disk.

Commits: commit only scoped changes through `aw commit 85sof-pac55 -- <paths>`; never push, never tag.

Lifecycle: under a managed runner, the runner retires this orchestrator automatically once both children (`19nov-quk93`, `52yaj-taw47`) reach a terminal status (`executed`, `superseded`, or `not-executed`) on disk; outside a managed runner, finalize only through `aw ipd finalize 85sof-pac55 --actor <agent/model> --message <summary> --apply` after both children are `executed`, every `V-*` is `pass`, and `aw ipd lint --phase pre-transition` conforms (never use raw `git mv` to `executed/`).
