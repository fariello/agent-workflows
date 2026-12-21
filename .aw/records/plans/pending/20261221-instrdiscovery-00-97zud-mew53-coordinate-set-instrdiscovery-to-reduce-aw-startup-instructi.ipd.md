---
id: 97zud-mew53
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/97zud-mew53.jsonl; use `aw show 97zud-mew53`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set instrdiscovery to reduce AW startup instructions and validate fresh-agent discovery

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate fourteen small, independently verifiable child Implementation Plan Documents (IPDs) in Set `instrdiscovery` to deliver backlog item `40web-nos22`: reduce the Agent Workflows (AW) startup managed block (`aw:block`) toward the 8 KiB (8,192 UTF-8 byte) target while keeping essential protections immediately visible and moving detailed procedures to shipped destinations, surface read-only instruction-truncation diagnostics in `aw doctor`, and establish a repeatable offline and live fresh-agent walk test to validate discovery and efficiency.

- Child `80hup-nib34` (Order 01) captures the repeatable startup baseline, traces generator and loading surfaces, and freezes the synthetic 32,768-byte cutoff control fixture.
- Child `57wej-riz80` (Order 02) maps every mandatory obligation across `aw:pointer`, `aw:reporting`, shims, and runner prompts to its trigger, shipped destination, enforcement check, and 8 KiB budget.
- Child `86qob-rep95` (Order 03) builds disposable W1-W10 walk-test fixtures with hidden ground truth, offline programmatic checks, and the six-measure trace scorer.
- Child `99qoz-soc17` (Order 04) implements the opt-in fresh-agent live trial runner, validates it offline with doubles, and records maintainer-authorized live control trials.
- Child `12ced-top60` (Order 05) implements the pure read-only eligible instruction-byte calculator for verified Codex precedence and unknown-cap host states.
- Child `25ceq-cav71` (Order 06) integrates read-only instruction-truncation diagnostics and remedies into `aw doctor` and `check_engine.py` once fresh installs fit under 8 KiB.
- Children `28nah-roh83` (Order 07), `86jey-zop17` (Order 08), `11juh-hev88` (Order 09), and `44zaw-pav94` (Order 10) progressively relocate detailed prose from `engine.agents_pointer_prose` to shipped workflow/template files, keep `AGENTS.md` and `.aw/system/managed-sections.json` synchronized at every step, and activate the live 8 KiB and 32,768-byte cutoff gates.
- Child `96goy-cit76` (Order 11) verifies fresh install, upgrade from the long baseline block, repeat idempotency, dry-run, local edits, opt-outs, native mirrors, uninstall, and shim/prompt non-bloat.
- Child `60rub-foq30` (Order 12) verifies packaged wheel resolution independent of the development checkout and validates legacy, companion, and clean-delta install layouts.
- Child `33qap-xaz73` (Order 13) extends the live walk-test runner for alternating paired control-versus-candidate comparisons and executes maintainer-authorized live comparison trials.
- Child `98zin-fuy39` (Order 14) updates existing operator documentation (`docs/troubleshooting.md`, `docs/benchmark.md`, `docs/recovery.md`, `docs/README.md`), runs combined-HEAD validation, and publishes the reconciled A1-A9 acceptance record.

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
  - Expected outcome: Child `12ced-top60` implements `agent_workflows/instruction_budget.py`, passes `tests/test_instruction_budget.py` across all R4 boundary, precedence, encoding, and config cases, and reaches `executed`.
  - Execution state: pending

- [ ] E-06 CONFIRM 28nah-roh83 REACHED executed
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Child `28nah-roh83` shortens the status, navigation, comms, inbox, and prompt-authoring subsections in `engine.agents_pointer_prose`, completes their shipped destinations, regenerates `AGENTS.md` and `.aw/system/managed-sections.json`, verifies W1 reachability, and reaches `executed`.
  - Execution state: pending

- [ ] E-07 CONFIRM 86jey-zop17 REACHED executed
  - Depends on: E-06
  - Expected outcome: Child `86jey-zop17` relocates plan-authoring, backlog-graduation, attestation, and orchestrator-checklist prose into `ipd-lifecycle.md` and `templates/plans-README.md`, regenerates `AGENTS.md` and `.aw/system/managed-sections.json`, updates coverage and W2/W8/W10 tests, and reaches `executed`.
  - Execution state: pending

- [ ] E-08 CONFIRM 11juh-hev88 REACHED executed
  - Depends on: E-07
  - Expected outcome: Child `11juh-hev88` relocates runner guarantees, retirement refusals, shared-checkout recovery, and integration-lock rationale into `exec-set.md` and `ipd-lifecycle.md`, regenerates `AGENTS.md` and `.aw/system/managed-sections.json`, updates W4/W5 and coverage tests, and reaches `executed`.
  - Execution state: pending

- [ ] E-09 CONFIRM 44zaw-pav94 REACHED executed
  - Depends on: E-08
  - Expected outcome: Child `44zaw-pav94` deduplicates `askme` guidance, tightens remaining startup text in `engine.agents_pointer_prose`, regenerates `AGENTS.md` and `.aw/system/managed-sections.json`, updates `askme` and review-carveout delivery tests, activates the live 8 KiB and 32,768-byte cutoff gates in `tests/test_walktest_offline.py`, and reaches `executed`.
  - Execution state: pending

- [ ] E-10 CONFIRM 25ceq-cav71 REACHED executed
  - Depends on: E-05, E-09
  - Expected outcome: Child `25ceq-cav71` registers `doctor.instruction-truncation-risk` and `doctor.instruction-file-unreadable` in `check_engine.py`, integrates `probe_instruction_budget` into `doctor.py` with human/JSON/`--agent` parity, passes `tests/test_doctor_instruction_budget.py`, and reaches `executed`.
  - Execution state: pending

- [ ] E-11 CONFIRM 96goy-cit76 REACHED executed
  - Depends on: E-01, E-09
  - Expected outcome: Child `96goy-cit76` passes `tests/test_instrdiscovery_install_upgrade.py` verifying fresh install, upgrade from the long baseline block, repeat idempotency, dry-run, local edits, opt-outs, native mirrors, uninstall, and shim/prompt non-bloat, and reaches `executed`.
  - Execution state: pending

- [ ] E-12 CONFIRM 60rub-foq30 REACHED executed
  - Depends on: E-09
  - Expected outcome: Child `60rub-foq30` passes `tests/test_instrdiscovery_packaging_layouts.py` verifying packaged wheel resolution independent of the dev checkout and legacy, companion, and clean-delta install modes, and reaches `executed`.
  - Execution state: pending

- [ ] E-13 CONFIRM 33qap-xaz73 REACHED executed
  - Depends on: E-04, E-09, E-11, E-12
  - Expected outcome: Child `33qap-xaz73` extends `agent_workflows/walktest_live.py` with alternating paired control-vs-candidate comparison, verifies regression scoring offline, runs maintainer-authorized paired live trials recording `tests/fixtures/instrdiscovery/live_candidate_comparison.json` and `.md`, and reaches `executed`.
  - Execution state: pending

- [ ] E-14 CONFIRM 98zin-fuy39 REACHED executed
  - Depends on: E-10, E-11, E-12, E-13
  - Expected outcome: Child `98zin-fuy39` updates `docs/troubleshooting.md`, `docs/benchmark.md`, `docs/recovery.md`, and `docs/README.md`, runs combined-HEAD validation (`mypy`, bare `pytest`, `make test-all`, `aw check`, `aw doctor --json`, `aw sanitize --agent`, `docs_check`), publishes `tests/fixtures/instrdiscovery/acceptance_record.md` reconciling A1-A9, and reaches `executed`.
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

- A1 baseline, historical 32,768-byte cutoff reproduction, generator/surface trace, and frozen synthetic control fixtures are captured and verified. Owner: `80hup-nib34`.
- Every mandatory rule across `aw:pointer`, `aw:reporting`, shims, and runner prompts is inventoried, deduplicated, mapped to a shipped destination, and budgeted to at most 8,192 UTF-8 bytes. Owner: `57wej-riz80`.
- Repeatable disposable W1-W10 walk-test fixtures with hidden ground truth, offline programmatic checks, and the six-measure trace scorer detect both known-good and deliberately broken examples in the routine offline suite (A6). Owner: `86qob-rep95`.
- The opt-in fresh-agent live trial runner is validated offline with doubles and executes maintainer-authorized live control baseline trials with explicit host coverage gaps and retained attempts (A7 baseline). Owner: `99qoz-soc17`.
- The read-only eligible instruction-byte calculator handles Codex precedence, overrides, fallbacks, boundary/multibyte/CRLF cases, and verified/estimated/disabled/unknown host states (A5 engine). Owner: `12ced-top60`.
- `aw doctor` surfaces `doctor.instruction-truncation-risk` and `doctor.instruction-file-unreadable` with human, `--json`, and `--agent` parity, actionable remedies, zero private-prose leaks, and non-failing behavior for unknown/disabled host caps (A5 CLI). Owner: `25ceq-cav71`.
- Status, navigation, comms, inbox, and prompt-authoring prose is shortened in `engine.agents_pointer_prose` with complete shipped destinations and verified W1 reachability (A2/A3 family 1). Owner: `28nah-roh83`.
- Plan-authoring, backlog-graduation, attestation, and orchestrator-checklist prose is relocated to `ipd-lifecycle.md` and `templates/plans-README.md` with preserved triggers and updated coverage tests (A2/A3 family 2). Owner: `86jey-zop17`.
- Runner guarantees, retirement refusals, shared-checkout recovery, and integration-lock rationale are relocated to `exec-set.md` and `ipd-lifecycle.md` with immediately visible concurrency protections and updated W4/W5 tests (A2/A3 family 3). Owner: `11juh-hev88`.
- Duplicate `askme` guidance is consolidated, remaining startup contract text is tightened, delivery tests are updated, and the complete `aw:block` passes the 8 KiB target (or documents an essential A2 exception) while keeping both representative projects' local rules visible under 32,768 bytes (A2/A3 final). Owner: `44zaw-pav94`.
- Fresh install, upgrade from the long baseline block, repeat idempotency, dry-run, local edits, missing sections, prior opt-outs, native mirrors, uninstall, and shim/prompt non-bloat pass behavioral tests (A4 lifecycle). Owner: `96goy-cit76`.
- Packaged wheel resource resolution (independent of the development checkout) and legacy, companion, and clean-delta install layouts pass behavioral verification (A4 packaging/layouts). Owner: `60rub-foq30`.
- Alternating paired live candidate-versus-control trials confirm correctness, discovery timing, authorization boundaries, and measured effort deltas across authorized hosts with all limitations preserved (A7 comparison). Owner: `33qap-xaz73`.
- Operator documentation (diagnosis, reproduction, remedies, limitations, walk-test reruns, rollback procedure), combined-HEAD full validation (`mypy`, bare `pytest`, `make test-all`, `aw check`, `aw doctor`, `aw sanitize`, `docs_check`), and the reconciled A1-A9 acceptance record are complete (A8, A9). Owner: `98zin-fuy39`.

## Cross-IPD validation

- Child `57wej-riz80` validates its rule inventory against the frozen baseline snapshot produced by child `80hup-nib34`. Owner: `57wej-riz80`.
- Child `86qob-rep95` validates W1-W10 fixtures and offline checks against the frozen baseline from `80hup-nib34` and the rule inventory from `57wej-riz80`. Owner: `86qob-rep95`.
- Child `99qoz-soc17` validates live-control trial isolation against `80hup-nib34`'s frozen baseline and `86qob-rep95`'s fixture/scorer modules. Owner: `99qoz-soc17`.
- Children `28nah-roh83`, `86jey-zop17`, `11juh-hev88`, and `44zaw-pav94` serialize edits to `engine.py`, `AGENTS.md`, and `.aw/system/managed-sections.json`, verifying `tests/test_agents_section_records.py` and `tests/test_walktest_offline.py` stay green at every step. Owner: `28nah-roh83`, `86jey-zop17`, `11juh-hev88`, `44zaw-pav94`.
- Child `25ceq-cav71` integrates `12ced-top60`'s byte calculator into `aw doctor` after `44zaw-pav94` brings fresh installs under 8 KiB, verifying `tests/test_doctor.py` and `tests/test_companion_doctor_and_carriers.py` stay clean. Owner: `25ceq-cav71`.
- Child `96goy-cit76` upgrades from `80hup-nib34`'s frozen long baseline to `44zaw-pav94`'s compact block and verifies ownership, opt-outs, and non-bloat. Owner: `96goy-cit76`.
- Child `60rub-foq30` verifies all destinations relocated by `28nah-roh83`, `86jey-zop17`, `11juh-hev88`, and `44zaw-pav94` resolve from the built wheel across legacy, companion, and clean-delta layouts. Owner: `60rub-foq30`.
- Child `33qap-xaz73` pairs `99qoz-soc17`'s live control harness with `44zaw-pav94`/`96goy-cit76`/`60rub-foq30`'s verified candidate across authorized hosts. Owner: `33qap-xaz73`.
- Child `98zin-fuy39` executes whole-Set validation on the combined revision (`mypy`, bare `pytest`, `make test-all`, `aw check`, `aw doctor --json`, `aw sanitize --agent`, `docs_check`) and reconciles every row A1 through A9 into `tests/fixtures/instrdiscovery/acceptance_record.md`. Owner: `98zin-fuy39`.

## Deferred / out of scope (with reason)

- Introducing a second workflow framework, mandatory per-directory context files, new required reading fields across all IPDs, or a universal token ceiling is explicitly excluded by backlog `40web-nos22` Scope boundaries.
  - Carrier: 40web-nos22
- Silently modifying any user's host configuration or raising host instruction limits is prohibited by backlog `40web-nos22` R4 and Scope boundaries.
  - Carrier: 40web-nos22

## Scope check

- Over-scope: this orchestrator owns coordination only and modifies no production code, tests, workflows, or documentation.
- Under-scope: none. Every requirement (R1 through R6) and acceptance item (A1 through A9) of backlog `40web-nos22` is assigned to a named child plan in this Set.

## Required tests / validation

- This orchestrator runs no tests directly. Each child runs its targeted tests, `mypy`, bare `pytest`, and `aw check` (`80hup-nib34`, `57wej-riz80`, `86qob-rep95`, `99qoz-soc17`, `12ced-top60`, `25ceq-cav71`, `28nah-roh83`, `86jey-zop17`, `11juh-hev88`, `44zaw-pav94`, `96goy-cit76`, `60rub-foq30`, `33qap-xaz73`), and child `98zin-fuy39` executes the full combined-HEAD validation suite (`python3 -m mypy agent_workflows`, bare `python3 -m pytest`, `make test-all`, `aw check`, `aw doctor --json`, `aw sanitize --agent`, and `docs_check`) and publishes the reconciled A1-A9 acceptance record. Owner: `80hup-nib34`, `57wej-riz80`, `86qob-rep95`, `99qoz-soc17`, `12ced-top60`, `25ceq-cav71`, `28nah-roh83`, `86jey-zop17`, `11juh-hev88`, `44zaw-pav94`, `96goy-cit76`, `60rub-foq30`, `33qap-xaz73`, `98zin-fuy39`.

## Open questions

None open on this orchestrator. Resolved live-trial pilot parameters are recorded on their owning children: child `99qoz-soc17` (Order 04 `OQ-01`) and child `33qap-xaz73` (Order 13 `OQ-01`) record the host priority, W1-W10 task matrix, 3-trial/3-pair pilot count, 300-second timeout, and explicit `unavailable`-cell preservation derived from backlog `40web-nos22` R5 and `aw host capabilities`, with explicit human IPD approval gating execution of live CLI runs.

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

This orchestrator coordinates Set `instrdiscovery` (`80hup-nib34`, `57wej-riz80`, `86qob-rep95`, `99qoz-soc17`, `12ced-top60`, `25ceq-cav71`, `28nah-roh83`, `86jey-zop17`, `11juh-hev88`, `44zaw-pav94`, `96goy-cit76`, `60rub-foq30`, `33qap-xaz73`, `98zin-fuy39`). It executes no code directly and retires via `ipd_lifecycle.retire_orchestrator` once all fourteen child plans reach terminal status.
