---
id: 82xar-sek97
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/82xar-sek97.jsonl; use `aw show 82xar-sek97`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set multifrombk for multi-ID From-Backlog and discharged artifact gate visibility

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

This orchestrator Implementation Plan Document (IPD) coordinates graduated backlog item `20voc-xoc18` (`.aw/records/backlog/graduated/20261129-multifrombk-01-20voc-xoc18-multi-from-backlog-and-discharged-gates.backlog.md`) across three child IPDs in Set `multifrombk`. Child `34yew-cit60` (Order 01) implements multi-ID `From-Backlog` schema parsing, metadata lineage projection, cross-tree checking, and carrier indexing. Child `54may-zog54` (Order 02) implements multi-ID `--from-backlog` Command Line Interface (CLI) authoring and setters, production-check membership, and multi-item runner backlog close. Child `87qas-dah17` (Order 03) implements read-only discharged artifact gate visibility in `aw attention` (schema v8), report-only runner discharged-gate follow-up notices, the consolidated `CHANGELOG.md` entry, and whole-Set validation.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set multifrombk children

- [ ] E-01 CONFIRM 34yew-cit60 REACHED executed
  - Depends on: none
  - Expected outcome: Child `34yew-cit60` implements multi-ID `From-Backlog` parsing in `agent_workflows/ipd_schema.py`, lineage projection in `agent_workflows/artifact_meta.py`, multi-token validation in `agent_workflows/releases.py`, and multi-ID carrier indexing in `agent_workflows/check_engine.py`, and passes `tests/test_from_backlog_cardinality.py`, `tests/test_artifact_meta_legacy.py`, `tests/test_cutover_log_checkers.py`, `tests/test_multi_from_backlog_core.py`, and the full repository validation gates.
  - Execution state: pending

- [ ] E-02 CONFIRM 54may-zog54 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `54may-zog54` implements multi-ID `--from-backlog` support in `agent_workflows/ipd_authoring.py`, `agent_workflows/status_set.py`, and `agent_workflows/cli.py`, updates membership checks in `agent_workflows/production_checks.py`, implements independent multi-item backlog close and unclosed-item reporting in `agent_workflows/runner_shared.py`, and passes `tests/test_readers_review_modules.py`, `tests/test_from_backlog_cardinality.py`, `tests/test_multi_from_backlog_cli_and_runner.py`, and the full repository validation gates.
  - Execution state: pending

- [ ] E-03 CONFIRM 87qas-dah17 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child `87qas-dah17` adds read-only discharged artifact gate visibility (`Item.gate_discharged`, `SCHEMA_VERSION = 8`) in `agent_workflows/attention.py`, adds report-only discharged `Gate-Ref` backlog-item notices on plan execution in `agent_workflows/runner_shared.py`, updates `SCHEMA_VERSION` test pins and adds `tests/test_discharged_gate_visibility_and_runner.py`, updates `CHANGELOG.md`, and passes whole-Set validation across all Set `multifrombk` test suites and repository gates.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `34yew-cit60` | `20261210-multifrombk-01-34yew-cit60-support-multi-id-from-backlog-in-schema-metadata-lineage-che.ipd.md` | Implements multi-ID `From-Backlog` classification in `ipd_schema.py`, lineage projection in `artifact_meta.py`, multi-ID checking in `releases.py`, carrier indexing in `check_engine.py`, and behavioral tests in `tests/test_from_backlog_cardinality.py` and `tests/test_multi_from_backlog_core.py`. | none |
| 02 | `54may-zog54` | `20261210-multifrombk-02-54may-zog54-support-multi-id-from-backlog-in-cli-authoring-setters-produ.ipd.md` | Implements multi-ID `--from-backlog` authoring/setters in `ipd_authoring.py`, `status_set.py`, and `cli.py`, membership checks in `production_checks.py`, multi-item runner backlog close in `runner_shared.py`, and behavioral tests in `tests/test_multi_from_backlog_cli_and_runner.py`. | 01 |
| 03 | `87qas-dah17` | `20261210-multifrombk-03-87qas-dah17-surface-discharged-artifact-gates-in-aw-attention-and-runner.ipd.md` | Adds discharged artifact gate visibility in `attention.py` (`SCHEMA_VERSION = 8`), report-only runner discharged-gate follow-up notices in `runner_shared.py`, behavioral tests in `tests/test_discharged_gate_visibility_and_runner.py`, `CHANGELOG.md`, and whole-Set validation. | 02 |

The flowchart below shows the execution order across Set `multifrombk`. The table above and `E-01` through `E-03` are normative.

```mermaid
flowchart LR
    B["Backlog 20voc-xoc18"] --> C1["01 34yew-cit60 (schema, lineage, checkers, carrier index)"]
    C1 --> C2["02 54may-zog54 (CLI scaffold/set, production_checks, runner close)"]
    C2 --> C3["03 87qas-dah17 (aw attention discharged gates, runner notices, CHANGELOG, whole-Set validation)"]
```

## Completion criteria (the whole Set is done only when)

- A plan carrying two or more comma-separated backlog IDs in `- From-Backlog:` (and its companion metadata log) passes `aw ipd lint`, `aw check`, and `aw attention --check`, projects one `from_backlog` lineage row per ID, indexes under every listed backlog item in carrier and graduation lookups, and fails closed on malformed tokens, empty segments, duplicates, or dangling IDs. Owner: `34yew-cit60`.
- `aw ipd scaffold --from-backlog`, `aw ipd set --from-backlog`, and `aw specs set --from-backlog` accept comma-separated backlog IDs with deterministic inheritance and conflict refusal, `production_checks` verifies ID membership on multi-ID plans, and executing a multi-ID `From-Backlog` plan in `runner_shared` closes every graduated backlog carrier whose carriers are all `executed` while leaving carriers with unexecuted sibling plans open with `waiting-on-carriers`. Owner: `54may-zog54`.
- When a `blocked` backlog item (or `deferred` specification) carries `- Gate-Kind: artifact` pointing to an artifact in a terminal `DONE` state (`executed`, `implemented`, or `done`), `aw attention` distinguishes it from an active blocker across compact row, uncolored board, table, JSON (`SCHEMA_VERSION = 8` + `gate_discharged`), `--check --json`, and `--agent` (`discharged-gates` evidence) outputs without mutating repository files; strictly after a referenced plan lands as `executed` (via `execute_item_core` or `dispatch_orchestrator_item`), the runner reports discharged `Gate-Ref` backlog items in `events.jsonl`, console output, and `execution-report.md` using sanitized repo-relative/logical evidence paths without mutating blocked records; `CHANGELOG.md` is updated; and whole-Set validation passes cleanly. Owner: `87qas-dah17`.

## Cross-IPD validation

- Child `34yew-cit60` establishes and verifies the shared multi-ID `From-Backlog` parser (`ipd_schema.classify_from_backlog` and `parse_from_backlog_ids`), lineage projection, checker, and carrier index before child `54may-zog54` builds CLI authoring, setters, production checks, and runner close on top of them. Owner: `34yew-cit60`.
- Child `54may-zog54` runs after `34yew-cit60`, validates CLI authoring, setters, `production_checks`, and multi-item `runner_shared` backlog close against the Order 01 carrier index, restores three-way multi-ID reader parity in `tests/test_from_backlog_cardinality.py`, and verifies existing and new multi-ID suites (`tests/test_from_backlog_cardinality.py`, `tests/test_multi_from_backlog_core.py`, `tests/test_readers_review_modules.py`, `tests/test_multi_from_backlog_cli_and_runner.py`). Owner: `54may-zog54`.
- Child `87qas-dah17` runs after `54may-zog54`, adds strictly post-land discharged-gate reporting in `agent_workflows/runner_shared.py` (`execute_item_core` and `dispatch_orchestrator_item`, orthogonal to Order 02's `process_backlog_close`), verifies `aw attention` discharged artifact gate visibility alongside `tests/test_gate_ref_resolution.py`, adds the consolidated `CHANGELOG.md` bullet, and runs whole-Set validation (`tests/test_from_backlog_cardinality.py`, `tests/test_multi_from_backlog_core.py`, `tests/test_multi_from_backlog_cli_and_runner.py`, `tests/test_discharged_gate_visibility_and_runner.py`, `tests/test_gate_ref_resolution.py`, `tests/test_attention.py`, `tests/test_review_staleness_advisory.py`, `tests/test_attended_first_class_and_drain_fixes.py`, bare `python3 -m pytest`, `make typecheck`, `aw check all --agent`, and `aw sanitize --agent`). Owner: `87qas-dah17`.

## Deferred / out of scope (with reason)

- Multi-ID `From-Spec` support: declined in child `34yew-cit60` because backlog item `20voc-xoc18` scopes multi-ID support to `From-Backlog` only.
  - Carrier-Declined: out of scope for backlog `20voc-xoc18`; recorded in `34yew-cit60` Deferred section.
- Automatic runner mutation of `blocked` backlog items to `open` or `done` when a referenced plan executes: declined in child `87qas-dah17` in favor of report-only notices (tracked as non-blocking `OQ-01` in `87qas-dah17`) to preserve explicit human disposition and prevent duplicate re-planning of already-fixed sibling items.
  - Carrier-Declined: report-only default recorded in `87qas-dah17` Deferred and Open questions sections.

## Scope check

- Over-scope: this orchestrator owns coordination only and modifies no production code, documentation, or tests.
- Under-scope: none. Every requirement and acceptance criterion of backlog item `20voc-xoc18` is assigned to a child plan in `## Child IPDs, sequence, and dependencies` (`34yew-cit60`, `54may-zog54`, or `87qas-dah17`).

## Required tests / validation

This orchestrator runs no tests directly. Child `34yew-cit60` validates multi-ID `From-Backlog` schema parsing, lineage projection, `aw ipd lint`, `aw check`, `aw attention --check`, and carrier indexing (`tests/test_from_backlog_cardinality.py`, `tests/test_artifact_meta_legacy.py`, `tests/test_cutover_log_checkers.py`, `tests/test_multi_from_backlog_core.py`, `tests/test_check_engine.py`, `tests/test_artifact_id_checks_and_lint.py`, bare `python3 -m pytest`, `make typecheck`, `aw check all --agent`, `aw sanitize --agent`). Child `54may-zog54` validates multi-ID CLI authoring/setters, `production_checks`, three-way multi-ID reader parity, and multi-item runner backlog close (`tests/test_multi_from_backlog_cli_and_runner.py`, `tests/test_readers_review_modules.py`, `tests/test_from_backlog_cardinality.py`, `tests/test_runner_backlog_close_behavior.py`, `tests/test_orchestrator_retire_closes_backlog.py`, `tests/test_backlog_close_host_label.py`, `tests/test_unclosed_report_grouping.py`, `tests/test_specs_releases_descriptive_safety.py`, `tests/test_artifact_id_tree_readers.py`, `tests/test_multi_from_backlog_core.py`, bare `python3 -m pytest`, `make typecheck`, `aw check all --agent`, `aw sanitize --agent`). Child `87qas-dah17` validates discharged artifact gate rendering in `aw attention` and post-land runner reporting and performs final whole-Set validation across all Set `multifrombk` test suites, `tests/test_gate_ref_resolution.py`, `tests/test_attention.py`, `tests/test_review_staleness_advisory.py`, `tests/test_attended_first_class_and_drain_fixes.py`, bare `python3 -m pytest`, `make typecheck`, `aw check all --agent`, and `aw sanitize --agent`.

## Open questions

None on this orchestrator. Child `87qas-dah17` carries non-blocking `OQ-01` (`Owner: maintainer`) noting the report-only default versus automatic `blocked -> open` unblock for discharged `Gate-Ref` backlog items on plan execution (backlog `20voc-xoc18` Desired Outcome #3).

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: pasted `aw show 34yew-cit60` (optionally supplemented by `aw ipd board --set multifrombk`) confirming child `34yew-cit60` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-04` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: pasted `aw show 54may-zog54` (optionally supplemented by `aw ipd board --set multifrombk`) confirming child `54may-zog54` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: pasted `aw show 87qas-dah17` (optionally supplemented by `aw ipd board --set multifrombk`) confirming child `87qas-dah17` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: orchestration only.

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/82xar-sek97.jsonl`) and after `aw ipd coverage 82xar-sek97` records that every parent obligation is child-covered. Open questions: none on this orchestrator (non-blocking `OQ-01` lives on child `87qas-dah17`).

Scope fence (declared in `.aw/records/meta/82xar-sek97.jsonl`): `.aw/records/plans/pending/20261210-multifrombk-00-82xar-sek97-coordinate-set-multifrombk-for-multi-id-from-backlog-and-dis.ipd.md`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command output verifying child statuses into `V-01`, `V-02`, and `V-03`; never claim child execution without verifying it on disk.

Commits: commit only scoped changes through `aw commit 82xar-sek97 -- <paths>`; never push, never tag.

Lifecycle: under a managed runner, the runner retires this orchestrator automatically once all three children (`34yew-cit60`, `54may-zog54`, `87qas-dah17`) reach a terminal status (`executed`, `superseded`, or `not-executed`) on disk; outside a managed runner, finalize only through `aw ipd finalize 82xar-sek97 --actor <agent/model> --message <summary> --apply` after all children are `executed`, every `V-*` is `pass`, and `aw ipd lint --phase pre-transition` conforms (never use raw `git mv` to `executed/`).
