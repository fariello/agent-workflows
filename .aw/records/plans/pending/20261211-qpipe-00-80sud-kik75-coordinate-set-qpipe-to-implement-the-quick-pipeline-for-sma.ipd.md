---
id: 80sud-kik75
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/80sud-kik75.jsonl; use `aw show 80sud-kik75`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set qpipe to implement the quick pipeline for small changes (spec 96kuv-bif43)

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate six child Implementation Plan Documents (IPDs) in Set `qpipe` to implement specification `96kuv-bif43` (the quick pipeline for small changes; approved 2026-10-25, currently `implementing`) in two independent parts plus the optional standalone `OQ-03` enforcement plan. Part 1 delivers `Pipeline` metadata, `quickpipe.excluded_paths` configuration, pure Section 3.2 admission rules, and `IPD-M114` lint fallback advisories (`90bof-xow27`), the `aw ipd quick` Command-Line Interface (CLI) verb and `aw ipd scaffold --quick` alias with `backlog.decide_gate_default` (`39zuj-qah75`), and the `check.live-plan-bug-ungated` release-gate check plus Part 1 documentation (`29mem-vag24`). Standalone child `69xaf-fov13` covers `OQ-03` mechanical `--by-human` enforcement on `aw ipd set approved` if adopted by the maintainer. Part 2 delivers runner auto-approval integration through `lifecycle_policy` (`21wid-qam78`) plus end-to-end simulation and whole-Set verification (`47rut-naz27`) once Set `lifepol` executes and the maintainer answers `OQ-05`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set qpipe children

- [ ] E-01 CONFIRM 90bof-xow27 REACHED executed
  - Depends on: none
  - Expected outcome: Child `90bof-xow27` registers `Pipeline` in `ipd_schema.META_RECOGNIZED` with `IPD-M104` validation, adds `config.quickpipe_excluded_paths` seeded in `.aw/config/project.json`, creates `agent_workflows/quick_pipeline.py` with creation-time and current-text Section 3.2 admission evaluation, wires non-blocking `IPD-M114` fallback advisories in `ipd_lint.py`, and passes all unit tests.
  - Execution state: pending

- [ ] E-02 CONFIRM 39zuj-qah75 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `39zuj-qah75` implements `aw ipd quick` and `aw ipd scaffold --quick` via one shared authoring path with lowest-free child Order selection, creation-time admission refusals, and `backlog.decide_gate_default` release-gate assignment, registers `ipd quick` in `cli.py` and `command_surface.py`, and passes all behavioral CLI tests.
  - Execution state: pending

- [ ] E-03 CONFIRM 29mem-vag24 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child `29mem-vag24` adds `check_live_plan_bug_gate` (`check.live-plan-bug-ungated`) to `check_engine.py`, verifies the bug release gate and Part 1 standard-path retention in `tests/test_plan_bug_release_gate.py`, and updates the IPD structure spec, `.aw/records/plans/README.md`, and `docs/artifact-lifecycles.md`.
  - Execution state: pending

- [ ] E-04 CONFIRM 69xaf-fov13 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child `69xaf-fov13` (if adopted under `OQ-03`; otherwise retired `not-executed` by maintainer decision) completes the caller/test compatibility census, enforces `--by-human` mechanically on `aw ipd set approved` in `status_set.py`, and passes all tests.
  - Execution state: pending

- [ ] E-05 CONFIRM 21wid-qam78 REACHED executed
  - Depends on: E-01, E-02
  - Expected outcome: Child `21wid-qam78` (after `53kuj-pem47`, `54rus-hug83`, and maintainer confirmation of `OQ-05`; otherwise retired `not-executed` if Part 2 is dropped) adds `qualifies_for_quick_auto_approval` in `quick_pipeline.py`, wires Part 2 quick auto-approval through `lifecycle_policy` in `runner_shared.py`, updates `docs/artifact-lifecycles.md`, and passes all runner unit tests.
  - Execution state: pending

- [ ] E-06 CONFIRM 47rut-naz27 REACHED executed
  - Depends on: E-03, E-05
  - Expected outcome: Child `47rut-naz27` (or retired `not-executed` with `21wid-qam78` if Part 2 is dropped) adds Part 2 runner simulation tests in `tests/test_quick_pipeline_simulation.py` and runs whole-Set validation across all Set `qpipe` suites, mypy, bare pytest, `aw check release-gates`, `aw attention --check`, and `aw sanitize --agent`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `90bof-xow27` | `20261211-qpipe-01-90bof-xow27-register-pipeline-metadata-quickpipe-excluded-paths-config-a.ipd.md` | Registers `Pipeline` in `ipd_schema`, adds `quickpipe.excluded_paths` config and `.aw/config/project.json` seed, creates `quick_pipeline.py` admission evaluator, adds `IPD-M114` lint advisories, and adds unit tests (Part 1). | none |
| 02 | `39zuj-qah75` | `20261211-qpipe-02-39zuj-qah75-add-aw-ipd-quick-cli-entry-point-scaffold-quick-alias-and-re.ipd.md` | Implements `aw ipd quick` and `aw ipd scaffold --quick` via one shared path with auto-Order selection, creation-time refusals, `backlog.decide_gate_default`, `cli.py` and `command_surface.py` wiring, and CLI tests (Part 1). | 01 |
| 03 | `29mem-vag24` | `20261211-qpipe-03-29mem-vag24-add-plan-side-bug-release-gate-check-and-part-1-quick-pipeli.ipd.md` | Adds `check.live-plan-bug-ungated` in `check_engine.py`, tests the bug gate and Part 1 record retention, and syncs IPD structure spec, `.aw/records/plans/README.md`, and `docs/artifact-lifecycles.md` (Part 1). | 02 |
| 04 | `69xaf-fov13` | `20261211-qpipe-04-69xaf-fov13-mechanically-require-by-human-on-aw-ipd-set-approved-for-pla.ipd.md` | Audits bare callers and mechanically requires `--by-human` on `aw ipd set approved` for plans (standalone `OQ-03` plan; independent of Part 1 and Part 2). | 02 |
| 05 | `21wid-qam78` | `20261211-qpipe-05-21wid-qam78-integrate-part-2-quick-pipeline-auto-approval-in-runner-shar.ipd.md` | Adds `qualifies_for_quick_auto_approval`, wires Part 2 quick auto-approval in `runner_shared.py` via `lifecycle_policy` under `OQ-05` (also depends on external `53kuj-pem47` and `54rus-hug83`), updates `docs/artifact-lifecycles.md`, and adds unit tests (Part 2). | 01, 02 |
| 06 | `47rut-naz27` | `20261211-qpipe-06-47rut-naz27-add-part-2-runner-simulation-tests-and-run-whole-set-quick-p.ipd.md` | Adds Part 2 runner simulation tests covering `AC-04`, `AC-06`, and `AC-07` and runs whole-Set validation across all quick-pipeline suites (Part 2). | 03, 05 |

```mermaid
flowchart LR
    Spec["Approved Spec 96kuv-bif43"] --> C1["01 90bof-xow27<br/>(Part 1: Pipeline, config, admission, IPD-M114)"]
    C1 --> C2["02 39zuj-qah75<br/>(Part 1: aw ipd quick, scaffold --quick, gate default)"]
    C1 --> C5["05 21wid-qam78<br/>(Part 2: runner_shared + lifecycle_policy)"]
    C2 --> C3["03 29mem-vag24<br/>(Part 1: check.live-plan-bug-ungated, Part 1 docs)"]
    C2 --> C4["04 69xaf-fov13<br/>(OQ-03: --by-human on aw ipd set approved)"]
    C2 --> C5
    Ext1["Executed 53kuj-pem47<br/>(34var-nim29 pilot)"] --> C5
    Ext2["Pending 54rus-hug83<br/>(Set lifepol / 96neb-muh63)"] --> C5
    C3 --> C6["06 47rut-naz27<br/>(Part 2 simulation + whole-Set validation)"]
    C5 --> C6
```

## Completion criteria (the whole Set is done only when)

- `ipd_schema.META_RECOGNIZED` includes `Pipeline` (`{standard, quick}`, `IPD-M104` on invalid values), `config.quickpipe_excluded_paths` reads `.aw/config/project.json` (seeded with the seven guarded modules), `agent_workflows/quick_pipeline.py` enforces all eight Section 3.2 mechanical admission rules, and `ipd_lint.py` emits visible non-blocking `IPD-M114` advisories on post-creation violations while preserving standard-pipeline eligibility. Owner: `90bof-xow27`.
- `aw ipd quick` and its `aw ipd scaffold --quick` alias create backlog-free `child` `draft` plans with `pipeline: quick`, auto-assign the lowest free child Order when `--order` is omitted, refuse every creation-time admission violation with nonzero exit and zero files written, default `blocks_release` through `backlog.decide_gate_default`, register in `cli.py` and `command_surface.py`, and pass all CLI tests. Owner: `39zuj-qah75`.
- `check_engine.check_live_plan_bug_gate` (`check.live-plan-bug-ungated`) flags ungated pending plans whose `work_kind` is in `release_gate_work_kinds` without flagging gated or executed plans, Part 1 standard-path record retention is verified, and the IPD structure spec, `.aw/records/plans/README.md`, and `docs/artifact-lifecycles.md` are updated with zero em or en dashes in user-facing prose. Owner: `29mem-vag24`.
- Mechanical `--by-human` enforcement on `aw ipd set approved` is implemented with its caller/test compatibility census (or cleanly retired `not-executed` if the maintainer declines `OQ-03`), while the unconditional non-approval invariant (`no quick-pipeline code path writes approved`, `96kuv-bif43 AC-05`) is verified regardless of `OQ-03`. Owner: `69xaf-fov13` (and `39zuj-qah75` for the unconditional Part 1 creation invariant).
- Part 2 runner integration evaluates `qualifies_for_quick_auto_approval` on current plan text, clears qualifying `simple` quick plans to `auto-approved` exclusively through `lifecycle_policy` under the maintainer's `OQ-05` choice, leaves non-qualifying and non-`simple` plans unchanged at `reviewed`, updates `docs/artifact-lifecycles.md`, and passes runner unit tests (or is retired `not-executed` if the maintainer selects `OQ-05` option (d)). Owner: `21wid-qam78`.
- Part 2 end-to-end runner simulation tests verify `standard`-tier fallback preservation, the full `auto-approved` and policy-denial matrix, separate review and execution ledger attempts, and isolated worktree execution, and whole-Set validation passes across all quick-pipeline suites, mypy, bare pytest, `aw check release-gates`, `aw attention --check`, and `aw sanitize --agent` (or is retired `not-executed` alongside `21wid-qam78` if Part 2 is dropped). Owner: `47rut-naz27`.

## Cross-IPD validation

- Child `90bof-xow27` verifies `Pipeline` metadata validation, `quickpipe.excluded_paths` config normalization, Section 3.2 admission rules, and `IPD-M114` lint advisories before child `39zuj-qah75` builds `aw ipd quick` on top of them. Owner: `90bof-xow27`.
- Child `39zuj-qah75` verifies CLI creation, alias parity, auto-Order selection, creation-time refusals, and `backlog.decide_gate_default` behavior before children `29mem-vag24`, `69xaf-fov13`, and `21wid-qam78` build on quick-created plans. Owner: `39zuj-qah75`.
- Child `29mem-vag24` verifies `check.live-plan-bug-ungated`, Part 1 standard-path retention, and Part 1 documentation sync so Part 1 is completely usable independent of Part 2 and `OQ-03`. Owner: `29mem-vag24`.
- Child `69xaf-fov13` verifies compatibility of every in-repo `aw ipd set approved` caller and test fixture if `OQ-03` is adopted. Owner: `69xaf-fov13`.
- Child `21wid-qam78` verifies Part 2 runner auto-approval and `lifecycle_policy` governance after `53kuj-pem47` and `54rus-hug83` before child `47rut-naz27` runs full multi-turn simulation tests. Owner: `21wid-qam78`.
- Child `47rut-naz27` validates the combined Set end-to-end with simulation tests, combined quick-pipeline pytest suites, full `mypy`, bare `pytest`, `aw check release-gates`, `aw attention --check`, and `aw sanitize --agent`. Owner: `47rut-naz27`.

## Deferred / out of scope (with reason)

- Modifying `/plan-review` step files or review tier rubrics: owned by specification `34var-nim29` (explicitly out of scope per spec `96kuv-bif43` Section 10).
  - Carrier-Declined: out of scope per spec `96kuv-bif43` Section 10.
- Implementing the core `lifecycle_policy` engine: owned by specification `96neb-muh63` and Set `lifepol` (`64dir-guv21`, `31dov-jij72`, `73gon-zom99`, `39jox-yih87`, `54rus-hug83`, `70suw-bas52`).
  - Carrier: 64dir-guv21
- Retrofitting executed or existing pending plans with `pipeline: standard`: absent `Pipeline` defaults to `standard` by contract (spec `96kuv-bif43` Section 10).
  - Carrier-Declined: explicitly out of scope per spec `96kuv-bif43` Section 10.
- Transitioning specification `96kuv-bif43` to `implemented`: human-only transition with executed-Set evidence (`96neb-muh63` Section 6.4).
  - Carrier-Declined: maintainer-only transition outside automated plan execution.

## Scope check

- Over-scope: this orchestrator owns coordination only and modifies no production code, tests, specifications, or user documentation.
- Under-scope: none. Every requirement (`R-01` through `R-12`) and acceptance criterion (`AC-01` through `AC-08`) of approved specification `96kuv-bif43` is assigned across the six child plans (`90bof-xow27`, `39zuj-qah75`, `29mem-vag24`, `69xaf-fov13`, `21wid-qam78`, `47rut-naz27`).

## Required tests / validation

This orchestrator runs no tests directly. Part 1 test verification is performed by children `90bof-xow27` (`tests/test_quick_pipeline_admission.py`, `tests/test_ipd_schema.py`), `39zuj-qah75` (`tests/test_ipd_quick_cli.py` and the six CLI conformance suites), and `29mem-vag24` (`tests/test_plan_bug_release_gate.py`, release-gate conformance suites, `aw check release-gates`, and `aw specs check`); `OQ-03` test verification is performed by child `69xaf-fov13` (`tests/test_ipd_set_approved_by_human.py` and migrated approval-caller suites); Part 2 runner unit verification is performed by child `21wid-qam78` (`tests/test_quick_pipeline_runner.py` and `lifecycle_policy` inventory/full-auto suites); and whole-Set simulation and combined verification (`tests/test_quick_pipeline_simulation.py`, all quick-pipeline suites, `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, `aw check release-gates`, `aw attention --check`, and `aw sanitize --agent`) is performed by child `47rut-naz27`.

## Open questions

None open on this orchestrator. Part 1 (`90bof-xow27`, `39zuj-qah75`, `29mem-vag24`) has zero open questions and can execute immediately upon approval. Maintainer decisions `OQ-03` and `OQ-05` from specification `96kuv-bif43` do not block Part 1 and are carried as open `OQ-01` items gating the specific child plans they govern: `69xaf-fov13` (Order 04, for `OQ-03`) and `21wid-qam78` (Order 05, for `OQ-05`).

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: paste `aw show 90bof-xow27` (and optionally `aw ipd board --set qpipe`) confirming child `90bof-xow27` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `aw show 39zuj-qah75` (and optionally `aw ipd board --set qpipe`) confirming child `39zuj-qah75` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-04` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `aw show 29mem-vag24` (and optionally `aw ipd board --set qpipe`) confirming child `29mem-vag24` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-04` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `aw show 69xaf-fov13` (and optionally `aw ipd board --set qpipe`) confirming child `69xaf-fov13` reached `executed` (or maintainer-retired `not-executed` if `OQ-03` was declined) with recorded disposition evidence.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `aw show 21wid-qam78` (and optionally `aw ipd board --set qpipe`) confirming child `21wid-qam78` reached `executed` (or maintainer-retired `not-executed` if `OQ-05` option (d) was chosen) with recorded disposition evidence.
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: paste `aw show 47rut-naz27` (and optionally `aw ipd board --set qpipe`) confirming child `47rut-naz27` reached `executed` (or maintainer-retired `not-executed` alongside `21wid-qam78` if Part 2 was dropped) with recorded disposition evidence.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: orchestration only.

Execute only after human approval (`Status: approved`) or authorized automated clear (`Status: auto-approved`) and after `aw ipd coverage 80sud-kik75` records that every parent obligation is child-covered. Open questions: none open on this orchestrator (`69xaf-fov13` owns `OQ-01` for `OQ-03`, and `21wid-qam78` owns `OQ-01` for `OQ-05`). Scope fence (declared `scope_paths` in `.aw/records/meta/80sud-kik75.jsonl`, inspected with `aw show 80sud-kik75`): `.aw/records/plans/pending/20261211-qpipe-00-80sud-kik75-coordinate-set-qpipe-to-implement-the-quick-pipeline-for-sma.ipd.md`; justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste the actual command output for any verification claimed in `V-01` through `V-06`; never claim child execution or test success without verifying it on disk. Commit only scoped changes with `aw commit 80sud-kik75 -- <paths>`; never push. Lifecycle ownership: under a managed runner, the runner retires this orchestrator automatically once all six children in `## Child IPDs, sequence, and dependencies` (`90bof-xow27`, `39zuj-qah75`, `29mem-vag24`, `69xaf-fov13`, `21wid-qam78`, `47rut-naz27`) reach a terminal status on disk (worker-role processes must not invoke `begin` or `finalize`, per `C-8`); outside a managed runner lane, run `aw ipd begin 80sud-kik75 --actor <agent/model>` before editing and finalize only through `aw ipd finalize 80sud-kik75 --actor <agent/model> --message "<summary>" --apply` after all children are terminal and every validation item passes (never use a raw `git mv` to `executed/`).
