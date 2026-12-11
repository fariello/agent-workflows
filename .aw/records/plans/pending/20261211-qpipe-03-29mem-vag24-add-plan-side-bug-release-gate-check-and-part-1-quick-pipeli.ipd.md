---
id: 29mem-vag24
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/29mem-vag24.jsonl; use `aw show 29mem-vag24`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add plan-side bug release-gate check and Part 1 quick-pipeline documentation

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Close the plan-side bug release-gate loophole and complete Part 1 of approved specification `96kuv-bif43`. Add `check_live_plan_bug_gate` (`check.live-plan-bug-ungated`) to `agent_workflows/check_engine.py`, verify it alongside Part 1 standard-path fallback behavior in `tests/test_plan_bug_release_gate.py`, and synchronize the IPD structure specification, `.aw/records/plans/README.md`, and `docs/artifact-lifecycles.md`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Plan-side bug release gate, tests, and Part 1 documentation

- [ ] E-01 Implement `check_live_plan_bug_gate` in `agent_workflows/check_engine.py` and register it in the release-gate family (`96kuv-bif43 R-11`).
  1. Define `_LIVE_PLAN_BUG_GATE_RULE = "check.live-plan-bug-ungated"` and add `check_live_plan_bug_gate(repo_root: Path) -> List[_core.Drift]` beside `check_live_bug_gate` in `agent_workflows/check_engine.py`.
  2. Scan every plan under `.aw/records/plans/pending/` via `_meta_records_with_fields` (covering all pending plans, not only `pipeline: quick`, because `aw ipd scaffold` without `--from-backlog` opens the same loophole). Flag any pending plan whose `work_kind` is in `config.release_gate_work_kinds(repo_root)` (default `bug`) and which carries no `blocks_release` value, providing enriched `observed`, `required`, and `recovery` (`aw ipd set <status> <id6> --blocks-release next`) fields.
  3. Never flag plans in `executed/`, `superseded/`, `not-executed/`, or any terminal directory, matching `check_live_bug_gate`'s exclusion of `done`.
  4. Append `"check.live-plan-bug-ungated"` to `check_engine.RELEASE_GATE_RULES` and invoke `check_live_plan_bug_gate(repo_root)` inside `check_engine.check_release_gates` so `aw check`, `aw check release-gates`, `run_preflight`, and `production_checks` enforce it through the single aggregator.
  - Depends on: none
  - Expected outcome: `aw check` and `aw check release-gates` flag every ungated pending plan whose `work_kind` is in `release_gate_work_kinds` under `check.live-plan-bug-ungated` and never flag gated pending plans or executed/retired plans (`96kuv-bif43 R-11`).
  - Execution state: pending

- [ ] E-02 Add behavioral tests in `tests/test_plan_bug_release_gate.py` verifying the plan-side bug gate and Part 1 record-retention and standard-path behavior (`96kuv-bif43 R-04`, `96kuv-bif43 R-05`, `96kuv-bif43 R-10`, `96kuv-bif43 R-11`).
  1. Test `check_live_plan_bug_gate` and `aw check release-gates` in fixture repositories: (a) pending plan with `work_kind: bug` and no `blocks_release` is flagged under `check.live-plan-bug-ungated` (both quick and standard plans), (b) pending bug plan with `blocks_release: next` is clean, (c) executed bug plan without `blocks_release` is clean, (d) non-bug pending plan without `blocks_release` is clean, and (e) custom `release_gate_work_kinds` (e.g. `["bug", "security"]`) in `.aw/config/project.json` is honored.
  2. Test Part 1 end-to-end standard-path preservation on a plan created with `aw ipd quick`: record a gate review with `review_depth: standard` and verify that the plan stays at `reviewed` awaiting normal approval, its `review_depth`, workflow history events, review record, and `E-*`/`V-*` checklists are preserved untouched by quick-pipeline code, and `aw attention` surfaces the plan directly without any backlog item.
  - Depends on: E-01
  - Expected outcome: All fixture cases pass for both `check.live-plan-bug-ungated` and Part 1 standard-path fallback and record retention (`96kuv-bif43 R-04`, `96kuv-bif43 R-05`, `96kuv-bif43 R-10`, `96kuv-bif43 R-11`).
  - Execution state: pending

- [ ] E-03 Synchronize Part 1 documentation across `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`, `.aw/records/plans/README.md`, and `docs/artifact-lifecycles.md` (`96kuv-bif43 R-06`, `96kuv-bif43 R-11`, `96kuv-bif43 R-12`).
  1. In `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`, document the `Pipeline` (`pipeline` in JSONL metadata) optional recognized field (`standard` | `quick`), its `IPD-M104` error on invalid values, and the non-blocking `IPD-M114` advisory on post-creation quick-admission violations.
  2. In `.aw/records/plans/README.md`, document `aw ipd quick` (and `aw ipd scaffold --quick`), the `pipeline: quick` field, `quickpipe.excluded_paths` in `.aw/config/project.json`, the Section 3.2 admission limits, and the `check.live-plan-bug-ungated` check.
  3. In `docs/artifact-lifecycles.md`, document the Part 1 quick-plan authoring path (skipping backlog creation while retaining review, approval, and finalize gates) and `check.live-plan-bug-ungated` for pending bug plans.
  4. Proofread all edited prose per `.aw/system/workflows/technical-writing/technical-writing.md` and verify zero em or en dashes in user-facing prose (`GEMINI.md` Rule 3).
  - Depends on: E-01, E-02
  - Expected outcome: All three documentation files accurately reflect the shipped Part 1 quick-pipeline behavior with zero em or en dashes in user-facing prose (`96kuv-bif43 R-06`, `96kuv-bif43 R-11`, `96kuv-bif43 R-12`).
  - Execution state: pending

- [ ] E-04 Run targeted tests, type checks, live repository release-gate checks, bare full pytest, and commit path-scoped via `aw commit 29mem-vag24 -- <paths>`.
  1. Run `python3 -m pytest tests/test_plan_bug_release_gate.py tests/test_ipd_quick_cli.py tests/test_quick_pipeline_admission.py`.
  2. Run `python3 -m mypy agent_workflows/check_engine.py`.
  3. Run `aw check release-gates`, bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent`.
  4. Commit only declared `Scope-Paths` (plus this plan) via `aw commit 29mem-vag24 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: All Part 1 suites, mypy, `aw check release-gates` (0 new findings on this repository), bare full pytest, `aw attention --check`, and `aw sanitize --agent` pass, and a clean path-scoped commit lands.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/check_engine.py::check_live_bug_gate` scans backlog items via `_meta_records_with_fields`, reads `config.release_gate_work_kinds(repo_root)`, and is aggregated in `check_engine.check_release_gates` alongside `RELEASE_GATE_RULES`.
- Measured on this repository at authoring time: exactly 2 pending plans carry `work_kind: bug` (`69nih-xed58` and `41jud-vog96`), and both already carry `blocks_release: next`, so `check.live-plan-bug-ungated` produces zero findings on arrival.
- `GEMINI.md` Rule 3 forbids em dashes and en dashes in user-facing prose (`.aw/records/plans/README.md`, `docs/artifact-lifecycles.md`); `.aw/system/workflows/technical-writing/technical-writing.md` governs all technical prose.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/check_engine.py::check_live_bug_gate` and `check_engine.check_release_gates` | `check_live_bug_gate` inspects only `"backlog"` records; adding `check_live_plan_bug_gate` to `RELEASE_GATE_RULES` and `check_release_gates` wires the plan-side rule into `aw check`, `aw check release-gates`, `run_preflight`, and `production_checks` in one place. |
| F-02 | Live `artifact_meta.query(type="ipd")` scan of `.aw/records/plans/pending/` | Only two pending plans currently carry `work_kind: bug` (`69nih-xed58`, `41jud-vog96`), and both carry `blocks_release: next`; enabling `check.live-plan-bug-ungated` introduces zero pre-existing failures. |
| F-03 | Spec `96kuv-bif43` Section 7.2 Orders 01 and 02 documentation column | Part 1 documentation sync covers `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`, `.aw/records/plans/README.md`, and `docs/artifact-lifecycles.md`. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add `check_live_plan_bug_gate` (`check.live-plan-bug-ungated`) to `agent_workflows/check_engine.py`, `RELEASE_GATE_RULES`, and `check_release_gates`.
2. `E-02`: Add behavioral tests in `tests/test_plan_bug_release_gate.py`.
3. `E-03`: Update `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`, `.aw/records/plans/README.md`, and `docs/artifact-lifecycles.md`.
4. `E-04`: Run targeted pytest, mypy, `aw check release-gates`, bare full pytest, `aw attention --check`, and `aw sanitize --agent`, then commit path-scoped.

```mermaid
flowchart TD
    Scan["Scan plan records via artifact_meta"] --> Pending{"Plan under plans/pending/?"}
    Pending -->|No| Skip1["Skip executed or retired plan"]
    Pending -->|Yes| Kind{"work_kind in config.release_gate_work_kinds?"}
    Kind -->|No| Skip2["No gate required"]
    Kind -->|Yes| Gate{"blocks_release present?"}
    Gate -->|Yes| Pass["Clean"]
    Gate -->|No| Flag["Emit check.live-plan-bug-ungated finding"]
```

## Deferred / out of scope (with reason)

- Registering `Pipeline`, `quickpipe.excluded_paths`, `quick_pipeline.py`, `IPD-M114`, and `aw ipd quick`: completed by prerequisite children `90bof-xow27` (Order 01) and `39zuj-qah75` (Order 02).
  - Carrier: 90bof-xow27, 39zuj-qah75
- Mechanical `--by-human` enforcement on `aw ipd set approved` (spec `96kuv-bif43` OQ-03): assigned to sibling child `69xaf-fov13` (Order 04).
  - Carrier: 69xaf-fov13
- Part 2 runner auto-approval integration, its `docs/artifact-lifecycles.md` Part 2 update, and Part 2 simulation tests: assigned to sibling children `21wid-qam78` (Order 05) and `47rut-naz27` (Order 06).
  - Carrier: 21wid-qam78, 47rut-naz27

## Scope check

- Over-scope: none. Every file in `Scope-Paths` implements `check.live-plan-bug-ungated`, tests it, or updates the three Part 1 documentation files named in spec `96kuv-bif43` Section 7.2.
- Under-scope: none. All Part 1 release-gate checks and Part 1 documentation obligations are covered here.

## Required tests / validation

- `python3 -m pytest -v tests/test_plan_bug_release_gate.py` (`V-01`, `V-02`, `V-04`).
- `python3 -m mypy agent_workflows/check_engine.py`, `aw check release-gates`, bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Updates `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`, `.aw/records/plans/README.md`, and `docs/artifact-lifecycles.md` per spec `96kuv-bif43` Section 7.2 Orders 01 and 02.

## Open questions

No open questions. Plan-side release gating for pending bug plans is mandated by spec `96kuv-bif43` Section 6.2 and `R-11`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste pytest output from `python3 -m pytest -k bug_gate tests/test_plan_bug_release_gate.py` and `aw check release-gates` output on this repository showing exit 0 with zero false positives on current pending plans. Code path: `agent_workflows/check_engine.py::check_live_plan_bug_gate` and `check_release_gates` (updated by E-01).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste full verbose pytest output from `python3 -m pytest -v tests/test_plan_bug_release_gate.py` showing 0 failures across: (a) `aw check` flagging a pending ungated bug plan under `check.live-plan-bug-ungated`, passing a gated pending bug plan, and ignoring an executed ungated bug plan (`96kuv-bif43 AC-08`), and (b) a `pipeline: quick` plan with recorded tier `standard` stopping at `reviewed` with unchanged `review_depth`, workflow history, and review record (`96kuv-bif43 AC-04`). Code path: `tests/test_plan_bug_release_gate.py` (added by E-02) driving `check_engine.check_release_gates` and `aw ipd quick`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `git diff --stat -- .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md .aw/records/plans/README.md docs/artifact-lifecycles.md` plus a regex scan command output confirming zero em or en dashes in the modified sections of `.aw/records/plans/README.md` and `docs/artifact-lifecycles.md`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste outputs and exit codes from `python3 -m pytest tests/test_plan_bug_release_gate.py tests/test_ipd_quick_cli.py tests/test_quick_pipeline_admission.py` (0 failures), `python3 -m mypy agent_workflows/check_engine.py` (exit 0), `aw check release-gates` (exit 0), bare `python3 -m pytest` (0 failures), `aw attention --check` (exit 0), `aw sanitize --agent` (clean), and `git show --stat HEAD` confirming only declared `Scope-Paths` (plus this plan) were committed via `aw commit 29mem-vag24 -- <paths>`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or authorized automated clear (`Status: auto-approved`) and after prerequisite child `39zuj-qah75` reaches `executed`. Before beginning work, run `aw ipd begin 29mem-vag24 --actor <agent/model>` to freeze scope and base HEAD. Scope fence (declared `scope_paths` in `.aw/records/meta/29mem-vag24.jsonl`, inspected with `aw show 29mem-vag24`): `agent_workflows/check_engine.py`, `tests/test_plan_bug_release_gate.py`, `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`, `.aw/records/plans/README.md`, `docs/artifact-lifecycles.md` (plus this plan); justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste actual command output for every verification claimed in `V-01` through `V-04`; never claim tests pass without running them. Commit only scoped changes with `aw commit 29mem-vag24 -- <paths>`; never push. Finalize only through `aw ipd finalize 29mem-vag24 --actor <agent/model> --message "<summary>" --apply` after every `E-*` is `performed` and every `V-*` is `pass` (never use a raw `git mv` to `executed/`).
