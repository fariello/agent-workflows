---
id: 97zud-mew53
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/97zud-mew53.jsonl; use `aw show 97zud-mew53`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set instrdiscovery to reduce AW startup instructions and validate fresh-agent discovery

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate fourteen small, independently verifiable child Implementation Plan Documents (IPDs) in Set `instrdiscovery` to deliver backlog item `40web-nos22`. The Set reduces the Agent Workflows (AW) startup managed block (`aw:block`) toward the 8 KiB (8,192 UTF-8 byte) target while keeping essential protections immediately visible and moving detailed procedures to shipped destinations. It also surfaces read-only instruction-truncation diagnostics in `aw doctor` and establishes a repeatable offline and live fresh-agent walk test to validate discovery and efficiency.

- Child `80hup-nib34` (Order 01) captures the repeatable startup baseline, traces generator and loading surfaces, and freezes the synthetic 32,768-byte cutoff control fixture.
- Child `57wej-riz80` (Order 02) maps every mandatory obligation across `aw:pointer`, `aw:reporting`, shims, and runner prompts to its trigger, shipped destination, enforcement check, and 8 KiB budget.
- Child `86qob-rep95` (Order 03) builds disposable walk-test fixtures for cases W1 through W10 (backlog `40web-nos22` R5) with hidden ground truth, offline programmatic checks, and the six-measure trace scorer.
- Child `99qoz-soc17` (Order 04) implements the opt-in fresh-agent live trial runner, validates it offline with doubles, and records maintainer-authorized live control trials.
- Child `12ced-top60` (Order 05) implements the pure read-only eligible instruction-byte calculator for verified Codex precedence and unknown-cap host states.
- Child `25ceq-cav71` (Order 06) integrates read-only instruction-truncation diagnostics and remedies into `aw doctor` and `agent_workflows/check_engine.py` once fresh installs fit under 8 KiB.
- Children `28nah-roh83` (Order 07), `86jey-zop17` (Order 08), `11juh-hev88` (Order 09), and `44zaw-pav94` (Order 10) progressively relocate detailed prose from `agent_workflows/engine.py::agents_pointer_prose` to shipped workflow and template files, keep `AGENTS.md` and `.aw/system/managed-sections.json` synchronized at every step, and activate the live 8 KiB and 32,768-byte cutoff gates.
- Child `96goy-cit76` (Order 11) verifies fresh install, upgrade from the long baseline block, repeat idempotency, dry-run, local edits, opt-outs, native mirrors, uninstall, and shim/prompt non-bloat.
- Child `60rub-foq30` (Order 12) verifies packaged wheel resolution independent of the development checkout and validates legacy, companion, and clean-delta install layouts.
- Child `33qap-xaz73` (Order 13) extends the live walk-test runner for alternating paired control-versus-candidate comparisons and executes maintainer-authorized live comparison trials.
- Child `98zin-fuy39` (Order 14) updates existing operator documentation (`docs/troubleshooting.md`, `docs/benchmark.md`, `docs/recovery.md`, and `docs/README.md`), runs combined-HEAD validation, and publishes the reconciled acceptance record covering criteria A1 through A9 (backlog `40web-nos22` Acceptance record).

```mermaid
flowchart TD
    C01["80hup-nib34 (01): Baseline and synthetic cutoff fixture"]
    C02["57wej-riz80 (02): Mandatory rule inventory and budget"]
    C03["86qob-rep95 (03): W1-W10 fixtures, offline checks, scorer"]
    C04["99qoz-soc17 (04): Live walk-test runner and control trials"]
    C05["12ced-top60 (05): Eligible instruction-byte calculator"]
    C06["25ceq-cav71 (06): aw doctor truncation warning"]
    C07["28nah-roh83 (07): Shorten status, comms, inbox, prompt rules"]
    C08["86jey-zop17 (08): Relocate plan and backlog-graduation detail"]
    C09["11juh-hev88 (09): Relocate runner, checkout, lock detail"]
    C10["44zaw-pav94 (10): Deduplicate askme and gate 8 KiB block"]
    C11["96goy-cit76 (11): Verify install, upgrade, ownership, uninstall"]
    C12["60rub-foq30 (12): Verify packaged wheel and alternate layouts"]
    C13["33qap-xaz73 (13): Paired live candidate-vs-control comparison"]
    C14["98zin-fuy39 (14): Operator docs, rollback, A1-A9 acceptance"]

    C01 --> C02
    C01 --> C03
    C02 --> C03
    C01 --> C04
    C03 --> C04
    C05 --> C06
    C01 --> C07
    C02 --> C07
    C03 --> C07
    C07 --> C08
    C08 --> C09
    C09 --> C10
    C10 --> C06
    C01 --> C11
    C10 --> C11
    C10 --> C12
    C04 --> C13
    C10 --> C13
    C11 --> C13
    C12 --> C13
    C06 --> C14
    C11 --> C14
    C12 --> C14
    C13 --> C14
```

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set instrdiscovery children

- [ ] E-01 CONFIRM 80hup-nib34 REACHED executed
  - Depends on: none
  - Expected outcome: Child `80hup-nib34` implements `agent_workflows/walktest_baseline.py`, freezes `tests/fixtures/instrdiscovery/baseline_control.json` and `baseline_report.md`, passes `tests/test_instrdiscovery_baseline.py`, and reaches `executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM 57wej-riz80 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `57wej-riz80` authors `tests/fixtures/instrdiscovery/rule_inventory.json` and `rule_inventory.md`, passes `tests/test_instrdiscovery_rule_inventory.py`, and reaches `executed`.
  - Execution state: pending

- [ ] E-03 CONFIRM 86qob-rep95 REACHED executed
  - Depends on: E-01, E-02
  - Expected outcome: Child `86qob-rep95` implements `agent_workflows/walktest_fixtures.py` and `agent_workflows/walktest_scorer.py`, passes `tests/test_walktest_offline.py` on known-good and deliberately broken fixtures and traces, and reaches `executed`.
  - Execution state: pending

- [ ] E-04 CONFIRM 99qoz-soc17 REACHED executed
  - Depends on: E-01, E-03
  - Expected outcome: Child `99qoz-soc17` implements `agent_workflows/walktest_live.py`, passes `tests/test_walktest_live_harness.py`, records maintainer-authorized live control results in `tests/fixtures/instrdiscovery/live_control_results.json`, and reaches `executed`.
  - Execution state: pending

- [ ] E-05 CONFIRM 12ced-top60 REACHED executed
  - Depends on: none
  - Expected outcome: Child `12ced-top60` implements `agent_workflows/instruction_budget.py`, passes `tests/test_instruction_budget.py` across all backlog `40web-nos22` R4 boundary, precedence, encoding, and config cases, and reaches `executed`.
  - Execution state: pending

- [ ] E-06 CONFIRM 28nah-roh83 REACHED executed
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Child `28nah-roh83` shortens the status, navigation, comms, inbox, and prompt-authoring subsections in `agent_workflows/engine.py::agents_pointer_prose`, completes their shipped destinations, regenerates `AGENTS.md` and `.aw/system/managed-sections.json`, verifies W1 reachability, and reaches `executed`.
  - Execution state: pending

- [ ] E-07 CONFIRM 86jey-zop17 REACHED executed
  - Depends on: E-06
  - Expected outcome: Child `86jey-zop17` relocates plan-authoring, backlog-graduation, attestation, and orchestrator-checklist prose into `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` and `.aw/system/workflows/templates/plans-README.md`, regenerates `AGENTS.md` and `.aw/system/managed-sections.json`, updates `tests/test_authoring_coverage_guidance.py`, `tests/test_orchestrator_retirement.py`, and W2/W8/W10 checks in `tests/test_walktest_offline.py`, and reaches `executed`.
  - Execution state: pending

- [ ] E-08 CONFIRM 11juh-hev88 REACHED executed
  - Depends on: E-07
  - Expected outcome: Child `11juh-hev88` relocates runner guarantees, retirement refusals, shared-checkout recovery, and integration-lock rationale into `.aw/system/workflows/exec-set/exec-set.md` and `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`, regenerates `AGENTS.md` and `.aw/system/managed-sections.json`, updates `tests/test_authoring_coverage_guidance.py`, `tests/test_orchestrator_retirement.py`, and W4/W5 checks in `tests/test_walktest_offline.py`, and reaches `executed`.
  - Execution state: pending

- [ ] E-09 CONFIRM 44zaw-pav94 REACHED executed
  - Depends on: E-08
  - Expected outcome: Child `44zaw-pav94` deduplicates `askme` guidance, tightens remaining startup text in `agent_workflows/engine.py::agents_pointer_prose`, regenerates `AGENTS.md` and `.aw/system/managed-sections.json`, updates `askme` and review-carveout delivery tests, activates the live 8 KiB and 32,768-byte cutoff gates in `tests/test_walktest_offline.py`, and reaches `executed`.
  - Execution state: pending

- [ ] E-10 CONFIRM 25ceq-cav71 REACHED executed
  - Depends on: E-05, E-09
  - Expected outcome: Child `25ceq-cav71` registers `doctor.instruction-truncation-risk` and `doctor.instruction-file-unreadable` in `agent_workflows/check_engine.py`, integrates `agent_workflows/doctor.py::probe_instruction_budget` (proposed) into `agent_workflows/doctor.py` with human/JSON/`--agent` parity, passes `tests/test_doctor_instruction_budget.py`, and reaches `executed`.
  - Execution state: pending

- [ ] E-11 CONFIRM 96goy-cit76 REACHED executed
  - Depends on: E-01, E-09
  - Expected outcome: Child `96goy-cit76` passes `tests/test_instrdiscovery_install_upgrade.py` verifying fresh install, upgrade from the long baseline block, repeat idempotency, dry-run, local edits, opt-outs, native mirrors, uninstall, and shim/prompt non-bloat, and reaches `executed`.
  - Execution state: pending

- [ ] E-12 CONFIRM 60rub-foq30 REACHED executed
  - Depends on: E-09
  - Expected outcome: Child `60rub-foq30` passes `tests/test_instrdiscovery_packaging_layouts.py` verifying packaged wheel resolution independent of the development checkout and legacy, companion, and clean-delta install modes, and reaches `executed`.
  - Execution state: pending

- [ ] E-13 CONFIRM 33qap-xaz73 REACHED executed
  - Depends on: E-04, E-09, E-11, E-12
  - Expected outcome: Child `33qap-xaz73` extends `agent_workflows/walktest_live.py` with alternating paired control-vs-candidate comparison, verifies regression scoring offline, runs maintainer-authorized paired live trials recording `tests/fixtures/instrdiscovery/live_candidate_comparison.json` and `.md`, and reaches `executed`.
  - Execution state: pending

- [ ] E-14 CONFIRM 98zin-fuy39 REACHED executed
  - Depends on: E-10, E-11, E-12, E-13
  - Expected outcome: Child `98zin-fuy39` updates `docs/troubleshooting.md`, `docs/benchmark.md`, `docs/recovery.md`, and `docs/README.md`, runs combined-HEAD validation (`mypy`, bare `pytest`, `make test-all`, `aw check`, `aw doctor --json`, `aw sanitize --agent`, and `agent_workflows/docs_check.py::check_docs_dir`), publishes `tests/fixtures/instrdiscovery/acceptance_record.md` reconciling A1-A9, and reaches `executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `80hup-nib34` | `20261221-instrdiscovery-01-80hup-nib34-capture-repeatable-startup-instruction-baseline-and-historic.ipd.md` | Captures startup baseline, traces generator/loading surfaces, and freezes synthetic 32,768-byte cutoff control fixture. | none |
| 02 | `57wej-riz80` | `20261221-instrdiscovery-02-57wej-riz80-map-mandatory-instruction-rules-to-triggers-destinations-and.ipd.md` | Maps every mandatory obligation across AW instruction surfaces to its trigger, shipped destination, check, and 8 KiB budget. | `executed:80hup-nib34` |
| 03 | `86qob-rep95` | `20261221-instrdiscovery-03-86qob-rep95-build-repeatable-walk-test-fixtures-w1-w10-offline-checks-an.ipd.md` | Builds disposable W1-W10 fixtures with hidden ground truth, offline programmatic checks, and the six-measure trace scorer. | `executed:80hup-nib34`, `executed:57wej-riz80` |
| 04 | `99qoz-soc17` | `20261221-instrdiscovery-04-99qoz-soc17-build-fresh-agent-live-walk-test-runner-and-record-live-cont.ipd.md` | Implements opt-in fresh-agent live trial runner, validates it offline with doubles, and records authorized live control trials. | `executed:80hup-nib34`, `executed:86qob-rep95` |
| 05 | `12ced-top60` | `20261221-instrdiscovery-05-12ced-top60-implement-eligible-instruction-byte-calculator-for-codex-and.ipd.md` | Implements read-only eligible instruction-byte calculator modeling Codex precedence, config states, and unknown-cap hosts. | none |
| 06 | `25ceq-cav71` | `20261221-instrdiscovery-06-25ceq-cav71-surface-read-only-instruction-truncation-diagnostics-in-aw-d.ipd.md` | Surfaces read-only instruction truncation warnings and remedies in `aw doctor` and `check_engine.py` with human/JSON/`--agent` parity. | `executed:12ced-top60`, `executed:44zaw-pav94` |
| 07 | `28nah-roh83` | `20261221-instrdiscovery-07-28nah-roh83-shorten-status-navigation-comms-inbox-and-prompt-rules-in-ma.ipd.md` | Shortens status, navigation, comms, inbox, and prompt-authoring rules in `agents_pointer_prose` and verifies W1 reachability. | `executed:80hup-nib34`, `executed:57wej-riz80`, `executed:86qob-rep95` |
| 08 | `86jey-zop17` | `20261221-instrdiscovery-08-86jey-zop17-relocate-plan-authoring-backlog-graduation-and-orchestrator.ipd.md` | Relocates plan-authoring, backlog-graduation, attestation, and orchestrator-checklist prose into `ipd-lifecycle.md` and `plans-README.md`. | `executed:28nah-roh83` |
| 09 | `11juh-hev88` | `20261221-instrdiscovery-09-11juh-hev88-relocate-runner-explanations-shared-checkout-recovery-and-in.ipd.md` | Relocates runner guarantees, retirement refusals, shared-checkout recovery, and integration-lock detail into `exec-set.md` and `ipd-lifecycle.md`. | `executed:86jey-zop17` |
| 10 | `44zaw-pav94` | `20261221-instrdiscovery-10-44zaw-pav94-deduplicate-askme-tighten-execution-contract-and-verify-8-ki.ipd.md` | Deduplicates `askme`, tightens remaining startup text, updates delivery tests, and activates live 8 KiB and 32,768-byte cutoff gates. | `executed:11juh-hev88` |
| 11 | `96goy-cit76` | `20261221-instrdiscovery-11-96goy-cit76-verify-managed-installation-upgrade-local-ownership-and-unin.ipd.md` | Verifies fresh install, upgrade from long baseline, repeat idempotency, dry-run, local edits, opt-outs, native mirrors, uninstall, and non-bloat. | `executed:80hup-nib34`, `executed:44zaw-pav94` |
| 12 | `60rub-foq30` | `20261221-instrdiscovery-12-60rub-foq30-verify-packaged-distribution-and-legacy-companion-and-clean.ipd.md` | Verifies packaged wheel resource resolution independent of dev checkout and legacy, companion, and clean-delta install layouts. | `executed:44zaw-pav94` |
| 13 | `33qap-xaz73` | `20261221-instrdiscovery-13-33qap-xaz73-run-paired-live-candidate-vs-control-walk-test-comparison-ac.ipd.md` | Runs alternating paired live control-versus-candidate comparisons across authorized hosts and records regression/effort verdicts. | `executed:99qoz-soc17`, `executed:44zaw-pav94`, `executed:96goy-cit76`, `executed:60rub-foq30` |
| 14 | `98zin-fuy39` | `20261221-instrdiscovery-14-98zin-fuy39-document-operator-guidance-rollback-procedure-and-a1-a9-acce.ipd.md` | Updates operator docs (`troubleshooting`, `benchmark`, `recovery`, `README`), runs combined-HEAD validation, and reconciles A1-A9 evidence. | `executed:25ceq-cav71`, `executed:96goy-cit76`, `executed:60rub-foq30`, `executed:33qap-xaz73` |

## Completion criteria (the whole Set is done only when)

- Child `80hup-nib34` captures and verifies the A1 baseline, historical 32,768-byte cutoff reproduction, generator/surface trace, and frozen synthetic control fixtures. Owner: `80hup-nib34`.
- Child `57wej-riz80` inventories and deduplicates every mandatory rule across `aw:pointer`, `aw:reporting`, shims, and runner prompts, maps each to a shipped destination, and budgets `aw:block` to at most 8,192 UTF-8 bytes. Owner: `57wej-riz80`.
- Child `86qob-rep95` delivers repeatable disposable W1-W10 walk-test fixtures with hidden ground truth, offline programmatic checks, and the six-measure trace scorer that detect both known-good and deliberately broken examples in the routine offline suite (A6). Owner: `86qob-rep95`.
- Child `99qoz-soc17` validates the opt-in fresh-agent live trial runner offline with doubles and executes maintainer-authorized live control baseline trials with explicit host coverage gaps and retained attempts (A7 baseline). Owner: `99qoz-soc17`.
- Child `12ced-top60` delivers the read-only eligible instruction-byte calculator handling Codex precedence, overrides, fallbacks, boundary/multibyte/CRLF cases, and verified/estimated/disabled/unknown host states (A5 engine). Owner: `12ced-top60`.
- Child `25ceq-cav71` surfaces `doctor.instruction-truncation-risk` and `doctor.instruction-file-unreadable` in `aw doctor` with human, `--json`, and `--agent` parity, actionable remedies, zero private-prose leaks, and non-failing behavior for unknown/disabled host caps (A5 CLI). Owner: `25ceq-cav71`.
- Child `28nah-roh83` shortens status, navigation, comms, inbox, and prompt-authoring prose in `agent_workflows/engine.py::agents_pointer_prose` with complete shipped destinations and verified W1 reachability (A2/A3 family 1). Owner: `28nah-roh83`.
- Child `86jey-zop17` relocates plan-authoring, backlog-graduation, attestation, and orchestrator-checklist prose to `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` and `.aw/system/workflows/templates/plans-README.md` with preserved triggers and updated coverage, retirement, and walk-test suites (A2/A3 family 2). Owner: `86jey-zop17`.
- Child `11juh-hev88` relocates runner guarantees, retirement refusals, shared-checkout recovery, and integration-lock rationale to `.aw/system/workflows/exec-set/exec-set.md` and `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` with immediately visible concurrency protections and updated coverage, retirement, and W4/W5 tests (A2/A3 family 3). Owner: `11juh-hev88`.
- Child `44zaw-pav94` consolidates duplicate `askme` guidance, tightens remaining startup contract text, updates delivery tests, and confirms the complete `aw:block` meets the 8 KiB target (or documents an essential A2 exception) while keeping both representative projects' local rules visible under 32,768 bytes (A2/A3 final). Owner: `44zaw-pav94`.
- Child `96goy-cit76` verifies fresh install, upgrade from the long baseline block, repeat idempotency, dry-run, local edits, missing sections, prior opt-outs, native mirrors, uninstall, and shim/prompt non-bloat with behavioral tests (A4 lifecycle). Owner: `96goy-cit76`.
- Child `60rub-foq30` verifies packaged wheel resource resolution independent of the development checkout and validates legacy, companion, and clean-delta install layouts (A4 packaging/layouts). Owner: `60rub-foq30`.
- Child `33qap-xaz73` runs alternating paired live candidate-versus-control trials confirming correctness, discovery timing, authorization boundaries, and measured effort deltas across authorized hosts with all limitations preserved (A7 comparison). Owner: `33qap-xaz73`.
- Child `98zin-fuy39` updates operator documentation (diagnosis, reproduction, remedies, limitations, walk-test reruns, and rollback procedure), executes combined-HEAD full validation (`mypy`, bare `pytest`, `make test-all`, `aw check`, `aw doctor --json`, `aw sanitize --agent`, and `agent_workflows/docs_check.py::check_docs_dir`), and publishes the reconciled A1-A9 acceptance record (A8, A9). Owner: `98zin-fuy39`.

## Cross-IPD validation

- Child `57wej-riz80` validates its rule inventory against the frozen baseline snapshot produced by child `80hup-nib34`. Owner: `57wej-riz80`.
- Child `86qob-rep95` validates W1-W10 fixtures and offline checks against the frozen baseline from `80hup-nib34` and the rule inventory from `57wej-riz80`. Owner: `86qob-rep95`.
- Child `99qoz-soc17` validates live-control trial isolation against `80hup-nib34`'s frozen baseline and `86qob-rep95`'s fixture/scorer modules. Owner: `99qoz-soc17`.
- Children `28nah-roh83`, `86jey-zop17`, `11juh-hev88`, and `44zaw-pav94` serialize edits to `agent_workflows/engine.py`, `AGENTS.md`, and `.aw/system/managed-sections.json`, verifying `tests/test_agents_section_records.py` and `tests/test_walktest_offline.py` stay green at every step. Owner: `28nah-roh83`, `86jey-zop17`, `11juh-hev88`, `44zaw-pav94`.
- Child `25ceq-cav71` integrates `12ced-top60`'s byte calculator into `aw doctor` after `44zaw-pav94` brings fresh installs under 8 KiB, verifying `tests/test_doctor.py` and `tests/test_companion_doctor_and_carriers.py` stay clean. Owner: `25ceq-cav71`.
- Child `96goy-cit76` upgrades from `80hup-nib34`'s frozen long baseline to `44zaw-pav94`'s compact block and verifies ownership, opt-outs, and non-bloat. Owner: `96goy-cit76`.
- Child `60rub-foq30` verifies all destinations relocated by `28nah-roh83`, `86jey-zop17`, `11juh-hev88`, and `44zaw-pav94` resolve from the built wheel across legacy, companion, and clean-delta layouts. Owner: `60rub-foq30`.
- Child `33qap-xaz73` pairs `99qoz-soc17`'s live control harness with `44zaw-pav94`/`96goy-cit76`/`60rub-foq30`'s verified candidate across authorized hosts. Owner: `33qap-xaz73`.
- Child `98zin-fuy39` executes whole-Set validation on the combined revision (`mypy`, bare `pytest`, `make test-all`, `aw check`, `aw doctor --json`, `aw sanitize --agent`, and `agent_workflows/docs_check.py::check_docs_dir`) and reconciles every row A1 through A9 into `tests/fixtures/instrdiscovery/acceptance_record.md`. Owner: `98zin-fuy39`.

## Deferred / out of scope (with reason)

- Introducing a second workflow framework, mandatory per-directory context files, new required reading fields across all IPDs, or a universal token ceiling is explicitly excluded by backlog `40web-nos22` Scope boundaries.
  - Carrier-Declined: Deliberate non-goal in backlog `40web-nos22` (Scope boundaries); permanently excluded rather than deferred work.
- Silently modifying any user's host configuration or raising host instruction limits is prohibited by backlog `40web-nos22` R4 and Scope boundaries.
  - Carrier-Declined: Deliberate prohibition in backlog `40web-nos22` (R4 and Scope boundaries); silently modifying host configuration or limits is forbidden rather than deferred work.

## Scope check

- Over-scope: this orchestrator owns coordination only and modifies no production code, tests, workflows, or documentation.
- Under-scope: none. Every requirement (R1 through R6) and acceptance item (A1 through A9) of backlog `40web-nos22` is assigned to a named child plan in this Set.

## Required tests / validation

- This orchestrator runs no tests directly. Each upstream child runs its targeted tests, bare `python3 -m pytest`, and `aw check` (with `python3 -m mypy agent_workflows` on children touching Python modules or type-check gates: `80hup-nib34`, `86qob-rep95`, `99qoz-soc17`, `12ced-top60`, `25ceq-cav71`, `28nah-roh83`, `86jey-zop17`, `11juh-hev88`, `44zaw-pav94`, `96goy-cit76`, `60rub-foq30`, and `33qap-xaz73`; fixture-only child `57wej-riz80` runs its targeted test, `aw sanitize --agent`, bare `python3 -m pytest`, and `aw check`). Child `98zin-fuy39` executes the full combined-HEAD validation suite (`python3 -m mypy agent_workflows`, bare `python3 -m pytest`, `make test-all`, `aw check`, `aw doctor --json`, `aw sanitize --agent`, and `agent_workflows/docs_check.py::check_docs_dir`) and publishes the reconciled A1-A9 acceptance record. Owner: `80hup-nib34`, `57wej-riz80`, `86qob-rep95`, `99qoz-soc17`, `12ced-top60`, `25ceq-cav71`, `28nah-roh83`, `86jey-zop17`, `11juh-hev88`, `44zaw-pav94`, `96goy-cit76`, `60rub-foq30`, `33qap-xaz73`, `98zin-fuy39`.

## Open questions

None open on this orchestrator. Child `99qoz-soc17` (Order 04 `OQ-01`) and child `33qap-xaz73` (Order 13 `OQ-01`) record the resolved live-trial pilot parameters derived from backlog `40web-nos22` R5 and `aw host capabilities`: host priority, the W1-W10 task matrix, the 3-trial/3-pair pilot count, the 300-second timeout, and explicit `unavailable`-cell preservation. Explicit human IPD approval gates execution of live host CLI runs on those children.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `aw show 80hup-nib34` confirming child `80hup-nib34` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-03` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `aw show 57wej-riz80` confirming child `57wej-riz80` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-03` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `aw show 86qob-rep95` confirming child `86qob-rep95` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-03` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `aw show 99qoz-soc17` confirming child `99qoz-soc17` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-03` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `aw show 12ced-top60` confirming child `12ced-top60` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-02` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: paste `aw show 28nah-roh83` confirming child `28nah-roh83` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-03` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-07 validates E-07
  - Required evidence: paste `aw show 86jey-zop17` confirming child `86jey-zop17` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-03` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-08 validates E-08
  - Required evidence: paste `aw show 11juh-hev88` confirming child `11juh-hev88` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-03` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-09 validates E-09
  - Required evidence: paste `aw show 44zaw-pav94` confirming child `44zaw-pav94` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-03` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-10 validates E-10
  - Required evidence: paste `aw show 25ceq-cav71` confirming child `25ceq-cav71` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-03` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-11 validates E-11
  - Required evidence: paste `aw show 96goy-cit76` confirming child `96goy-cit76` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-02` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-12 validates E-12
  - Required evidence: paste `aw show 60rub-foq30` confirming child `60rub-foq30` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-02` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-13 validates E-13
  - Required evidence: paste `aw show 33qap-xaz73` confirming child `33qap-xaz73` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-03` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-14 validates E-14
  - Required evidence: paste `aw show 98zin-fuy39` confirming child `98zin-fuy39` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-02` evidence recorded, including combined-HEAD validation and the reconciled A1-A9 acceptance record.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 97zud-mew53 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none open on this orchestrator. Live-trial pilot defaults are recorded on child `99qoz-soc17` (Order 04 `OQ-01`) and child `33qap-xaz73` (Order 13 `OQ-01`), where explicit human approval gates live host CLI execution.
2. Scope fence: this orchestrator owns coordination only and modifies no production code, tests, workflows, or documentation directly. Its sole declared `scope_paths` entry (inspect with `aw show 97zud-mew53`) is `.aw/records/plans/pending/20261221-instrdiscovery-00-97zud-mew53-coordinate-set-instrdiscovery-to-reduce-aw-startup-instructi.ipd.md`; all implementation work belongs to children `80hup-nib34`, `57wej-riz80`, `86qob-rep95`, `99qoz-soc17`, `12ced-top60`, `25ceq-cav71`, `28nah-roh83`, `86jey-zop17`, `11juh-hev88`, `44zaw-pav94`, `96goy-cit76`, `60rub-foq30`, `33qap-xaz73`, and `98zin-fuy39`. Do not expand scope casually; if manual finalization genuinely requires editing a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual observed `aw show <child-id6>` outputs when verifying `V-01` through `V-14` manually; never claim checks passed without running them or mark a child executed without on-disk terminal status under `.aw/records/plans/executed/`.
4. Commit and push: commit any manual plan or metadata updates strictly through `aw commit 97zud-mew53 -- <paths>` (or `agent_workflows/ipd_lifecycle.py::retire_orchestrator`); never run `git add -A`, bare `git add`, or `git commit -a`, and never push without explicit human instruction.
5. Lifecycle transition on completion: retirement to `executed` is required once all fourteen children reach terminal status on disk. When running under a managed runner (`AW_EXECUTION_ROLE=worker` or an automated Set run), the runner retires `97zud-mew53` automatically via `agent_workflows/ipd_lifecycle.py::retire_orchestrator` without spending an agent turn, and a worker must not call `aw ipd finalize` or `retire_orchestrator`; in a standalone session outside a runner, run `aw ipd finalize 97zud-mew53 --actor <agent/model> --message "<summary>" --apply` (or `agent_workflows/ipd_lifecycle.py::retire_orchestrator`), and never hand-run `git mv` to `executed/`.
