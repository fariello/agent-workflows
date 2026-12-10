---
id: 44cot-rib46
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/44cot-rib46.jsonl; use `aw show 44cot-rib46`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix stale orchestrator coverage after review sweeps and add aw attention plan-kind filtering (Set orchcovfix)

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate the three child plans of Set `orchcovfix` (`78xey-pud52`, `56cuq-wur40`, and `42zug-gey60`) to deliver backlog item `72keg-cuc75`. Together, these child plans resolve stale parent orchestrator coverage blocking unfinished-set child runs, automatically refresh or surface one deduplicated `aw ipd coverage <id6>` next step after review sweeps, and add `--kind`/`--not-kind` plan-role filtering (`Item.plan_role`, `attention.SCHEMA_VERSION = 7`) to `aw attention`. This orchestrator confirms that all three child plans reach `executed` and carries no code, test, or documentation edits of its own.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Children

- [ ] E-01 CONFIRM 78xey-pud52 REACHED executed
  - Depends on: none
  - Expected outcome: `aw find plans 78xey-pud52` shows it under `.aw/records/plans/executed/`.
  - Execution state: pending

- [ ] E-02 CONFIRM 56cuq-wur40 REACHED executed
  - Depends on: E-01
  - Expected outcome: `aw find plans 56cuq-wur40` shows it under `.aw/records/plans/executed/`.
  - Execution state: pending

- [ ] E-03 CONFIRM 42zug-gey60 REACHED executed
  - Depends on: none
  - Expected outcome: `aw find plans 42zug-gey60` shows it under `.aw/records/plans/executed/`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `78xey-pud52` | `20261209-orchcovfix-01-78xey-pud52-add-stale-coverage-diagnostic-helpers-and-defer-code-coverag.ipd.md` | Adds stale-coverage diagnostic and discovery helpers (`diagnostic_finding_code`, `is_coverage_stale_diagnostic`, `find_stale_orchestrators_in_sets`) in `agent_workflows/orchestrator_readiness.py`, updates `agent_workflows/runner_shared.py::enforce_freeze_time_refusal` to defer `CODE_COVERAGE_STALE` only for unfinished Sets with lint-passing executable children while preserving hard `IPD-S408` refusals on direct orchestrator runs, ready-to-retire Sets, and non-stale findings, and adds behavioral tests in `tests/test_orchestrator_readiness.py` and `tests/test_freeze_time_refusal.py`. | `none` |
| 02 | `56cuq-wur40` | `20261209-orchcovfix-02-56cuq-wur40-add-post-review-sweep-orchestrator-coverage-reconciliation-a.ipd.md` | Adds post-review-sweep orchestrator coverage reconciliation (`reconcile_post_sweep_orchestrator_coverage`) in `agent_workflows/runner_shared.py` wired after `retire_review_sweep_lane` in `run_queue_core`, adds `format_stale_orchestrator_coverage_block` in `agent_workflows/render_stream.py` wired into `render_run_summary_table`, and adds end-to-end behavioral tests in `tests/test_orchestrator_stale_coverage_sweep.py` covering preserved retirement/status-advancement gates, zero-probe clean sweeps, auto-refresh, and fallback next-step reporting. | `executed:78xey-pud52` |
| 03 | `42zug-gey60` | `20261209-orchcovfix-03-42zug-gey60-expose-item-plan-role-and-add-plan-kind-filtering-to-aw-atte.ipd.md` | Exposes `plan_role` on `agent_workflows/attention.py::Item` (bumping `attention.SCHEMA_VERSION` from `6` to `7`), implements fail-closed `--kind`/`--plan-role` and `--not-kind`/`--not-plan-role` filtering across `agent_workflows/attention.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, and `docs/cli-output-contract.md` Section `16.4`, and adds behavioral tests and `schema_version` updates in `tests/test_attention.py`, `tests/test_attended_first_class_and_drain_fixes.py`, and `tests/test_review_staleness_advisory.py`. | `none` |

```mermaid
flowchart TD
    C1["01: 78xey-pud52 (orchestrator_readiness helpers + freeze-time CODE_COVERAGE_STALE deferral)"] --> C2["02: 56cuq-wur40 (post-review-sweep coverage reconciliation + render_stream next-step block)"]
    C1 --> Orch["00: 44cot-rib46 (Orchestrator rollup)"]
    C2 --> Orch
    C3["03: 42zug-gey60 (Item.plan_role, SCHEMA_VERSION 7, aw attention --kind/--not-kind)"] --> Orch
```

Order 01 (`78xey-pud52`) ships `diagnostic_finding_code`, `is_coverage_stale_diagnostic`, `find_stale_orchestrators_in_sets`, and the unfinished-set deferral in `enforce_freeze_time_refusal`. Order 02 (`56cuq-wur40`) depends on `executed:78xey-pud52` to call `find_stale_orchestrators_in_sets` during post-review-sweep reconciliation and render one deduplicated `aw ipd coverage <id6>` next-step block when automatic refresh cannot complete. Order 03 (`42zug-gey60`) is independent of Orders 01 and 02 and delivers `Item.plan_role` (`SCHEMA_VERSION = 7`) and `--kind`/`--not-kind` filtering on `aw next` / `aw attention` with zero file overlap against Orders 01 and 02.

## Completion criteria (the whole Set is done only when)

- `agent_workflows/orchestrator_readiness.py` provides `diagnostic_finding_code`, `is_coverage_stale_diagnostic`, and `find_stale_orchestrators_in_sets`, and `agent_workflows/runner_shared.py::enforce_freeze_time_refusal` distinguishes unfinished-set child execution (deferring `CODE_COVERAGE_STALE` with a stderr notice when lint-passing executable children are queued and `evaluate_set_retirement(...).eligible` is `False`) from direct orchestrator targeting, ready-to-retire Sets, and non-stale `IPD-S408` findings (all of which remain hard refusals), verified by behavioral tests in `tests/test_orchestrator_readiness.py` and `tests/test_freeze_time_refusal.py`. Owner: `78xey-pud52`.
- `agent_workflows/runner_shared.py::run_queue_core` reconciles stale parent orchestrator coverage after `retire_review_sweep_lane` via `reconcile_post_sweep_orchestrator_coverage` (zero probes when coverage-relevant text did not change, automatic refresh when a model host is reachable, and deduplicated `post_sweep_stale_orchestrators` recording otherwise) and `agent_workflows/render_stream.py::render_run_summary_table` renders one deduplicated `aw ipd coverage <id6>` next-step block via `format_stale_orchestrator_coverage_block`, while `dispatch_orchestrator_item` and `aw ipd set` continue to gate retirement and status advancement on stale coverage, verified by behavioral tests in `tests/test_orchestrator_stale_coverage_sweep.py`. Owner: `56cuq-wur40`.
- `agent_workflows/attention.py` exposes `Item.plan_role` under `SCHEMA_VERSION = 7`, `aw next` / `aw attention` supports fail-closed `--kind`/`--plan-role` and `--not-kind`/`--not-plan-role` filtering across `agent_workflows/attention.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, and `docs/cli-output-contract.md` Section `16.4`, and behavioral tests plus `schema_version == 7` assertions pass in `tests/test_attention.py`, `tests/test_attended_first_class_and_drain_fixes.py`, and `tests/test_review_staleness_advisory.py`. Owner: `42zug-gey60`.

## Cross-IPD validation

- Shared stale-coverage helper contract between `agent_workflows/orchestrator_readiness.py` (`78xey-pud52`) and `agent_workflows/runner_shared.py` / `agent_workflows/render_stream.py` (`56cuq-wur40`): `56cuq-wur40` depends on `executed:78xey-pud52`, and its `E-04` / `V-04` check executes `python3 -m pytest tests/test_orchestrator_readiness.py tests/test_freeze_time_refusal.py tests/test_orchestrator_stale_coverage_sweep.py` against the combined code.
- Whole-Set static lint, type checking, full test suite, metadata integrity, and leak hygiene: `78xey-pud52` (`E-04` / `V-04`), `56cuq-wur40` (`E-04` / `V-04`), and `42zug-gey60` (`E-05` / `V-05`) each run `python3 -m ruff check --select F`, `python3 -m mypy`, bare `python3 -m pytest`, `aw check meta`, and `aw sanitize --agent` inside their isolated lanes while the runner's merge-and-revalidate gate revalidates each merged child on `main`.

## Deferred / out of scope (with reason)

- Weakening `agent_workflows/runner_shared.py::probe_cache_digest` to exclude `child_table_rows`: declined because spec `76hik-sih74` Section 2.5e mandates that child-table edits invalidate the coverage fingerprint.
  - Carrier-Declined: spec `76hik-sih74` Section 2.5e requires `child_table_rows` in `probe_cache_digest`.
- Adding a separate runner CLI opt-out flag (such as `--ignore-stale-orchestrator-coverage`) across all four hosts: declined because automatic unfinished-set `CODE_COVERAGE_STALE` deferral (`78xey-pud52`) paired with `aw attention --kind child` / `--not-kind orchestrator` (`42zug-gey60`) unblocks child execution without leaving bare `aw oc run <set>` failing by default.
  - Carrier-Declined: covered cleanly by `78xey-pud52` and `42zug-gey60` without per-host CLI flag sprawl.

## Scope check

- Over-scope: none. This orchestrator performs no code, test, or documentation edits of its own and tracks only the three child plans (`78xey-pud52`, `56cuq-wur40`, and `42zug-gey60`) in Set `orchcovfix`.
- Under-scope: none. All four acceptance criteria of backlog item `72keg-cuc75` are assigned to `78xey-pud52`, `56cuq-wur40`, and `42zug-gey60` in the table above.

## Required tests / validation

This orchestrator plan runs no tests of its own. Each child plan executes its own static checks (`ruff`, `mypy`), targeted behavioral tests, bare `python3 -m pytest`, `aw check meta`, and `aw sanitize --agent`:
- Order 01 (`78xey-pud52`, `V-01` through `V-04`) validates stale-coverage diagnostic/discovery helpers and unfinished-set freeze-time preflight deferral via `tests/test_orchestrator_readiness.py`, `tests/test_freeze_time_refusal.py`, and bare `python3 -m pytest`.
- Order 02 (`56cuq-wur40`, `V-01` through `V-04`) validates post-review-sweep coverage reconciliation, run-summary next-step rendering, and preserved retirement/status-advancement gates via `tests/test_orchestrator_readiness.py`, `tests/test_freeze_time_refusal.py`, `tests/test_orchestrator_stale_coverage_sweep.py`, and bare `python3 -m pytest`.
- Order 03 (`42zug-gey60`, `V-01` through `V-05`) validates `Item.plan_role`, `attention.SCHEMA_VERSION = 7`, `--kind`/`--not-kind` CLI filtering, and command-surface/doc parity via `tests/test_attention.py`, `tests/test_attended_first_class_and_drain_fixes.py`, `tests/test_review_staleness_advisory.py`, `tests/test_command_surface_declarations.py`, and bare `python3 -m pytest`.

## Open questions

### OQ-01: Why is backlog item `72keg-cuc75` split into a three-child Set `orchcovfix`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Plan review finding `PR-004` (`Check R6 Decomposition`, `run-20261209T214732Z-601044`) retired monolithic plan `73sov-niy55` because it packed 13 `scope_paths` across two zero-overlap subsystems (triggering `IPD-Z603`). Splitting into Order 01 (`78xey-pud52`, 4 files), Order 02 (`56cuq-wur40`, 3 files, `executed:78xey-pud52`), and Order 03 (`42zug-gey60`, 7 files, independent) keeps every child within the `IPD-Z603` right-sizing guidelines and allows Order 03 to execute independently of Orders 01 and 02.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `aw find plans 78xey-pud52` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `aw find plans 56cuq-wur40` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `aw find plans 42zug-gey60` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`) or authorized automated clearance (`status: auto-approved`) of this orchestrator and of each child (`78xey-pud52`, `56cuq-wur40`, `42zug-gey60`). EXECUTION CONTRACT:
1. Open questions: `OQ-01` is resolved and non-blocking.
2. Scope fence: this orchestrator performs no code, test, or documentation work of its own; its declared `scope_paths` covers only this plan file (`.aw/records/plans/pending/20261209-orchcovfix-00-44cot-rib46-fix-stale-orchestrator-coverage-after-review-sweeps-and-add.ipd.md`). Each child carries its own scope fence, test evidence, and path-scoped `aw commit`.
3. Under a managed runner (`aw agy run`, `aw oc run`, `aw codex run`, or `aw kiro run`), the runner enforces dependency order (`78xey-pud52` before `56cuq-wur40`, with `42zug-gey60` independent) and owns retirement of this orchestrator once all three children reach terminal status on disk (never via a hand-rolled `git mv`).
4. When executing by hand, execute the children in dependency order, confirm each with `aw find plans <child-id6>`, and paste the actual observed command output into `V-01`, `V-02`, and `V-03` (never claim a child status you did not observe).
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/`. In a standalone manual run, once every `E-*` reads `performed`, every `V-*` reads `pass` with pasted output, and `aw ipd lint --phase pre-transition` conforms, run `aw ipd finalize 44cot-rib46 --actor <agent/model> --message "<summary>" --apply` and commit only through `aw commit 44cot-rib46 -- <paths>` (never raw `git commit`, never `git add -A`, never push). Under a managed runner, the runner owns retirement after all three children reach terminal status on disk.
