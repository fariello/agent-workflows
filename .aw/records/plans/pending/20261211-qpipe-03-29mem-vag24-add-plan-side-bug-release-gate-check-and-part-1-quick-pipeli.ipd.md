---
id: 29mem-vag24
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/29mem-vag24.jsonl; use `aw show 29mem-vag24`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add plan-side bug release-gate check and Part 1 quick-pipeline documentation

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Close the plan-side bug release-gate loophole and complete Part 1 of specification `96kuv-bif43` (approved 2026-10-25; currently `implementing`). Register and implement `check_live_plan_bug_gate` (`check.live-plan-bug-ungated`) in `agent_workflows/check_engine.py`, verify it alongside Part 1 standard-path fallback behavior in `tests/test_plan_bug_release_gate.py`, and synchronize the Implementation Plan Document (IPD) structure specification (`41tav-mey84`), `.aw/records/plans/README.md`, and `docs/artifact-lifecycles.md`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Plan-side bug release gate, tests, and Part 1 documentation

- [ ] E-01 Implement `check_live_plan_bug_gate` in `agent_workflows/check_engine.py` and register it in `RULE_REGISTRY` and the release-gate family (`96kuv-bif43 R-11`).
  1. Register `"check.live-plan-bug-ungated": RuleSpec("error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07")` in `check_engine.RULE_REGISTRY` (beside `"check.live-bug-ungated"`), define `_LIVE_PLAN_BUG_GATE_RULE = "check.live-plan-bug-ungated"`, and add `@_with_scan_once` `check_live_plan_bug_gate(repo_root: Path) -> List[_core.Drift]` beside `check_live_bug_gate` in `agent_workflows/check_engine.py`.
  2. Inside `with _meta.scan_once(), _meta.ephemeral_if_uninitialized():`, scan pending plans via `_meta_records_with_fields(repo_root, "ipd", suffix=".md", parent_dirs=frozenset(("pending",)))` (covering all pending plans, not only `pipeline: quick`, because `aw ipd scaffold` without `--from-backlog` opens the same loophole). Using `_meta_single_token` and `_meta_declared_id6(st)`, flag any pending plan whose `work_kind` is in `config.release_gate_work_kinds(repo_root)` (default `bug`), which carries no `blocks_release` value, and which carries no valid typed release exemption (`release_exempt_kind` in `attention_contract.GATE_KINDS` with valid `attention_contract.validate_gate_ref`, mirroring `check_live_bug_gate`), providing `enrich_drift` `observed`, `required`, and `recovery` (`aw ipd set <status> <id6> --blocks-release next`) fields.
  3. Never flag plans in `executed/`, `superseded/`, `not-executed/`, `reusable/`, or any non-`pending/` directory, matching `check_live_bug_gate`'s exclusion of `done` and `parked`.
  4. Append `"check.live-plan-bug-ungated"` to `check_engine.RELEASE_GATE_RULES` and invoke `check_live_plan_bug_gate(repo_root)` inside `check_engine.check_release_gates` wrapped in `try: ... except MetadataSchemaError: raise except Exception: pass` (matching `check_live_bug_gate`) so `aw check`, `aw check release-gates`, `run_preflight`, and `production_checks` enforce it through the single aggregator without masking `MetadataSchemaError`.
  - Depends on: none
  - Expected outcome: `check_engine.rule_spec("check.live-plan-bug-ungated")` resolves to a registered `error` `RuleSpec`, and `aw check` / `aw check release-gates` flag every ungated non-exempt pending plan whose `work_kind` is in `release_gate_work_kinds` while never flagging gated, exempt, or executed/retired plans (`96kuv-bif43 R-11`).
  - Execution state: pending

- [ ] E-02 Add behavioral tests in `tests/test_plan_bug_release_gate.py` verifying the plan-side bug gate and Part 1 record-retention and standard-path behavior (`96kuv-bif43 R-04`, `96kuv-bif43 R-05`, `96kuv-bif43 R-10`, `96kuv-bif43 R-11`).
  1. Test `check_engine.rule_spec("check.live-plan-bug-ungated")` (registered non-default `RuleSpec` with `severity == "error"`), `check_live_plan_bug_gate`, and `aw check release-gates` in fixture repositories: (a) pending plan with `work_kind: bug` and no `blocks_release` is flagged under `check.live-plan-bug-ungated` (both quick and standard plans), (b) pending bug plan with `blocks_release: next` is clean, (c) pending bug plan with valid `release_exempt_kind` + `release_exempt_ref` is clean, (d) executed or retired bug plan without `blocks_release` is clean, (e) non-bug pending plan without `blocks_release` is clean, and (f) custom `release_gate_work_kinds` (e.g. `["bug", "security"]`) in `.aw/config/project.json` is honored.
  2. Test Part 1 end-to-end standard-path preservation on a plan created with `aw ipd quick`: record a gate review with `review_depth: standard` and verify that the plan stays at `reviewed` awaiting normal approval, its `review_depth`, workflow history events, review record, and `E-*`/`V-*` checklists are preserved untouched by quick-pipeline code, and `aw attention` surfaces the plan directly without any backlog item.
  - Depends on: E-01
  - Expected outcome: All fixture cases pass for `RULE_REGISTRY` registration, `check.live-plan-bug-ungated`, and Part 1 standard-path fallback and record retention (`96kuv-bif43 R-04`, `96kuv-bif43 R-05`, `96kuv-bif43 R-10`, `96kuv-bif43 R-11`).
  - Execution state: pending

- [ ] E-03 Synchronize Part 1 documentation across `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`, `.aw/records/plans/README.md`, and `docs/artifact-lifecycles.md` (`96kuv-bif43 R-06`, `96kuv-bif43 R-11`, `96kuv-bif43 R-12`).
  1. In `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` (`### 4.4 Plan metadata, front-matter mirror, and event log` and `## 10. Deterministic linter contract`), document the `Pipeline` (`pipeline` in JSONL metadata) optional recognized field (`standard` | `quick`), its `IPD-M104` error on invalid values, and the non-blocking `IPD-M114` advisory on post-creation quick-admission violations (advisory-only, leaving pre-existing rules such as `IPD-Q501` unchanged).
  2. In `.aw/records/plans/README.md`, document `aw ipd quick` (and `aw ipd scaffold --quick` with auto-Order selection and `--blocks-release` defaulting / `-` opt-out), the `pipeline: quick` field, `quickpipe.excluded_paths` in `.aw/config/project.json`, the Section 3.2 admission limits (including literal paths without `*`, `?`, `[`, `]`, or leading `:`), and the `check.live-plan-bug-ungated` check.
  3. In `docs/artifact-lifecycles.md`, document the Part 1 quick-plan authoring path (skipping backlog creation while retaining review, approval, and finalize gates) and `check.live-plan-bug-ungated` for pending bug plans.
  4. Proofread all edited prose per `.aw/system/workflows/technical-writing/technical-writing.md` and verify zero em or en dashes in added lines across all three modified files (`GEMINI.md` Rule 3 and `spec.prose-dash`).
  - Depends on: E-01, E-02
  - Expected outcome: All three documentation and specification files accurately reflect the shipped Part 1 quick-pipeline behavior with zero em or en dashes in added prose (`96kuv-bif43 R-06`, `96kuv-bif43 R-11`, `96kuv-bif43 R-12`).
  - Execution state: pending

- [ ] E-04 Run targeted tests, release-gate conformance tests, type checks, live repository checks, bare full pytest, and commit path-scoped via `aw commit 29mem-vag24 -- <paths>`.
  1. Run `python3 -m pytest tests/test_plan_bug_release_gate.py tests/test_ipd_quick_cli.py tests/test_quick_pipeline_admission.py tests/test_check_engine_release_gate.py tests/test_check_release_gates_schema_error.py tests/test_drift_rule_registration.py`.
  2. Run `python3 -m mypy agent_workflows/check_engine.py`.
  3. Re-derive current pending `work_kind: bug` plans at execution HEAD and run `aw check release-gates`, `aw specs check`, bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent`.
  4. Verify `git status --short` and `git diff --name-only` show only declared `scope_paths` (plus this plan) and commit path-scoped via `aw commit 29mem-vag24 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: All Part 1 and release-gate suites, mypy, `aw check release-gates`, `aw specs check`, bare full pytest, `aw attention --check`, and `aw sanitize --agent` pass, and a clean path-scoped commit lands.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/check_engine.py::check_live_bug_gate` is registered in `RULE_REGISTRY` (`RuleSpec("error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07")`), decorated with `@_with_scan_once`, scans backlog items via `_meta_records_with_fields` under `_meta.scan_once()`/`ephemeral_if_uninitialized()`, honors valid typed release exemptions (`attention_contract.GATE_KINDS` / `validate_gate_ref`), and is invoked inside `check_release_gates` wrapped with `except MetadataSchemaError: raise except Exception: pass`.
- Authoring-time context (re-derive at execution time): 2 pending plans carried `work_kind: bug` (`69nih-xed58` and `41jud-vog96`), and both carried `blocks_release: next`.
- `GEMINI.md` Rule 3 forbids em dashes and en dashes in user-facing prose (`.aw/records/plans/README.md`, `docs/artifact-lifecycles.md`), and `aw specs check` flags em/en dashes in specs (`spec.prose-dash`); `.aw/system/workflows/technical-writing/technical-writing.md` governs all technical prose.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/check_engine.py::RULE_REGISTRY:491`, `check_live_bug_gate:9831-9950`, `RELEASE_GATE_RULES:9952`, and `check_release_gates:9966-10020` | `check_live_bug_gate` inspects only `"backlog"` records; registering `"check.live-plan-bug-ungated"` in `RULE_REGISTRY`, appending to `RELEASE_GATE_RULES`, and calling `check_live_plan_bug_gate` inside `check_release_gates` (propagating `MetadataSchemaError`) wires the plan-side rule into `aw check`, `aw check release-gates`, `run_preflight`, and `production_checks` in one place. |
| F-02 | Live `_meta_records_with_fields(..., "ipd", parent_dirs=frozenset(("pending",)))` authoring-time scan | At authoring time, the two pending plans with `work_kind: bug` (`69nih-xed58`, `41jud-vog96`) both carried `blocks_release: next`; execution must re-verify live pending plans via `aw check release-gates`. |
| F-03 | Spec `96kuv-bif43` Section 7.2 Orders 01 and 02 documentation column and `41tav-mey84` Sections `4.4` and `10` | Part 1 documentation sync covers `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` (Sections `4.4` and `10`), `.aw/records/plans/README.md`, and `docs/artifact-lifecycles.md`. |

## Proposed changes (ordered, validatable)

1. `E-01`: Register `"check.live-plan-bug-ungated"` in `check_engine.RULE_REGISTRY`, add `check_live_plan_bug_gate` (mirroring `check_live_bug_gate`'s `parent_dirs` and release-exemption checks), append to `RELEASE_GATE_RULES`, and invoke inside `check_release_gates` propagating `MetadataSchemaError`.
2. `E-02`: Add behavioral tests in `tests/test_plan_bug_release_gate.py`.
3. `E-03`: Update `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` (Sections `4.4` and `10`), `.aw/records/plans/README.md`, and `docs/artifact-lifecycles.md`.
4. `E-04`: Run targeted and release-gate pytest suites, mypy, `aw check release-gates`, `aw specs check`, bare full pytest, `aw attention --check`, and `aw sanitize --agent`, then commit path-scoped.

```mermaid
flowchart TD
    Scan["Scan plan records via _meta_records_with_fields(pending)"] --> Kind{"work_kind in config.release_gate_work_kinds?"}
    Kind -->|No| Skip1["No gate required"]
    Kind -->|Yes| Gate{"blocks_release or valid release exemption present?"}
    Gate -->|Yes| Pass["Clean"]
    Gate -->|No| Flag["Emit check.live-plan-bug-ungated error finding"]
```

## Deferred / out of scope (with reason)

- Registering `Pipeline`, `quickpipe.excluded_paths`, `quick_pipeline.py`, `IPD-M114`, and `aw ipd quick`: completed by prerequisite children `90bof-xow27` (Order 01) and `39zuj-qah75` (Order 02).
  - Carrier: 90bof-xow27, 39zuj-qah75
  - Carrier-Evidence: .aw/records/plans/executed/20261211-qpipe-01-90bof-xow27-register-pipeline-metadata-quickpipe-excluded-paths-config-a.ipd.md
- Mechanical `--by-human` enforcement on `aw ipd set approved` (spec `96kuv-bif43` OQ-03): declined by the maintainer on 2026-12-12; optional sibling child `69xaf-fov13` (Order 04) was retired `not-executed`.
  - Carrier-Declined: spec 96kuv-bif43 OQ-03 declined by the maintainer on 2026-12-12; plan 69xaf-fov13 retired not-executed.
- Part 2 runner auto-approval integration, its `docs/artifact-lifecycles.md` Part 2 update, and Part 2 simulation tests: assigned to sibling children `21wid-qam78` (Order 05) and `47rut-naz27` (Order 06).
  - Carrier: 21wid-qam78, 47rut-naz27

## Scope check

- Over-scope: none. Every file in `scope_paths` implements `check.live-plan-bug-ungated`, tests it, or updates the three Part 1 documentation files named in spec `96kuv-bif43` Section 7.2.
- Under-scope: none. All Part 1 release-gate checks, `RULE_REGISTRY` registration, and Part 1 documentation obligations are covered here.

## Required tests / validation

- `python3 -m pytest -v tests/test_plan_bug_release_gate.py tests/test_check_engine_release_gate.py tests/test_check_release_gates_schema_error.py tests/test_drift_rule_registration.py` (`V-01`, `V-02`, `V-04`).
- `python3 -m mypy agent_workflows/check_engine.py`, `aw check release-gates`, `aw specs check`, bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Updates `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` (Sections `4.4` and `10`), `.aw/records/plans/README.md`, and `docs/artifact-lifecycles.md` per spec `96kuv-bif43` Section 7.2 Orders 01 and 02.

## Open questions

No open questions. Plan-side release gating for pending bug plans is mandated by spec `96kuv-bif43` Section 6.2 and `R-11`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste pytest output from `python3 -m pytest -k bug_gate tests/test_plan_bug_release_gate.py` and `python3 -m pytest tests/test_check_engine_release_gate.py tests/test_check_release_gates_schema_error.py tests/test_drift_rule_registration.py` confirming `check_engine.rule_spec("check.live-plan-bug-ungated")` is registered at `error` severity, `MetadataSchemaError` propagates through `check_release_gates`, and `aw check release-gates` passes cleanly against re-derived live pending plans on this repository. Code path: `agent_workflows/check_engine.py::RULE_REGISTRY`, `check_live_plan_bug_gate`, `RELEASE_GATE_RULES`, and `check_release_gates` (updated by E-01).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste full verbose pytest output from `python3 -m pytest -v tests/test_plan_bug_release_gate.py` showing 0 failures across: (a) `aw check` flagging a pending ungated non-exempt bug plan under `check.live-plan-bug-ungated`, passing a gated or validly exempted pending bug plan, ignoring an executed or retired ungated bug plan, and honoring custom `release_gate_work_kinds` (`96kuv-bif43 AC-08`), and (b) a `pipeline: quick` plan with recorded tier `standard` stopping at `reviewed` with unchanged `review_depth`, workflow history, and review record (`96kuv-bif43 AC-04`). Code path: `tests/test_plan_bug_release_gate.py` (added by E-02) driving `check_engine.check_release_gates` and `aw ipd quick`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `git diff --stat -- .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md .aw/records/plans/README.md docs/artifact-lifecycles.md` plus a Python check on added diff lines confirming 0 em dashes (`\u2014`) and 0 en dashes (`\u2013`) across all three edited files.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste outputs and exit codes from `python3 -m pytest tests/test_plan_bug_release_gate.py tests/test_ipd_quick_cli.py tests/test_quick_pipeline_admission.py tests/test_check_engine_release_gate.py tests/test_check_release_gates_schema_error.py tests/test_drift_rule_registration.py` (0 failures), `python3 -m mypy agent_workflows/check_engine.py` (exit 0), `aw check release-gates` (exit 0), `aw specs check` (exit 0), bare `python3 -m pytest` (0 failures), `aw attention --check` (exit 0), `aw sanitize --agent` (clean), and `git status --short` + `git show --stat HEAD` confirming only declared `scope_paths` (plus this plan) were committed via `aw commit 29mem-vag24 -- <paths>`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or authorized automated clear (`Status: auto-approved`) and after prerequisite child `39zuj-qah75` reaches `executed`. Open questions: none open on this plan. Scope fence (declared `scope_paths` in `.aw/records/meta/29mem-vag24.jsonl`, inspected with `aw show 29mem-vag24`): `agent_workflows/check_engine.py`, `tests/test_plan_bug_release_gate.py`, `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`, `.aw/records/plans/README.md`, `docs/artifact-lifecycles.md` (plus this plan); justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste actual command output for every verification claimed in `V-01` through `V-04`; never claim tests pass without running them. Commit only scoped changes with `aw commit 29mem-vag24 -- <paths>`; never push. Lifecycle ownership: under a managed runner lane, the runner owns `aw ipd begin` before execution and `aw ipd finalize` after execution (worker-role processes must not invoke `begin` or `finalize`, per `C-8`); outside a managed runner lane, run `aw ipd begin 29mem-vag24 --actor <agent/model>` before editing and finalize only through `aw ipd finalize 29mem-vag24 --actor <agent/model> --message "<summary>" --apply` after every `E-*` is `performed` and every `V-*` is `pass` (never use a raw `git mv` to `executed/`).
