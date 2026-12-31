---
id: 25moy-rex59
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/25moy-rex59.jsonl; use `aw show 25moy-rex59`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Bind IPD-EXEC-E-COMPLETE and IPD-EXEC-V-EVIDENCE in run_evidence, sync specs and docs, and run whole-Set verification

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Complete Set `execevidence` on combined `HEAD` after child Implementation Plan Documents (IPDs) `81poq-zav89` and `99qaf-buc52` reach `executed` by promoting `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE` in `agent_workflows/run_evidence.py::IPD_EXEC_FINDING_CODES` from `UNBOUND_BY_DEPENDENCY` to `BOUND`, updating finding-code registry tests, amending specifications `76hik-sih74` and `41tav-mey84` and workflow/user documentation, and running whole-Set verification on combined `HEAD`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Bind `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE` and update registry tests

- [x] E-01 Promote `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE` to `BOUND` in `agent_workflows/run_evidence.py`
  - Depends on: none
  - Expected outcome: In `agent_workflows/run_evidence.py::IPD_EXEC_FINDING_CODES`, both rows switch from `binding=UNBOUND_BY_DEPENDENCY`, `predicates=()`, `waiting_on="..."` to `binding=BOUND`, `waiting_on=""`, preserving `code`, `inspects`, `pass_criterion`, `message`, `action`, `abort`, and `abort_classes` byte-for-byte against specification `76hik-sih74` Section 4.6:
    1. `IPD-EXEC-E-COMPLETE` binds `("ipd_lint.check_checkpoint", "ipd_schema.execution_row_error", "ipd_schema.execution_receipt_error", "ipd_lifecycle.verify_candidate_evidence_bindings")`;
    2. `IPD-EXEC-V-EVIDENCE` binds `("ipd_lint.check_checkpoint", "ipd_schema.validation_row_error", "ipd_schema.cross_state_error", "ipd_schema.validation_evidence_error", "ipd_lifecycle.verify_candidate_evidence_bindings")`.
    The module comment block above `IPD_EXEC_FINDING_CODES` updates to reflect `11/11 BOUND` (`0 UNBOUND_BY_DEPENDENCY` in Section 4.6), `agent_workflows/run_evidence.py::validate_ipd_exec_finding_table()` and `agent_workflows/run_evidence.py::validate_all_finding_tables()` return `ok=True` with zero findings, and `agent_workflows/run_evidence.py::predicate_verdicts_for` returns `REACHABLE` for every predicate on both codes.
  - Action receipt: commit:78d887196, agent_workflows/run_evidence.py::IPD_EXEC_FINDING_CODES
  - Execution state: performed

- [x] E-02 Update `tests/test_ipd_exec_finding_codes.py` and `tests/test_all_finding_codes_registry.py`
  - Depends on: E-01
  - Expected outcome:
    1. In `tests/test_ipd_exec_finding_codes.py::IpdExecFindingCodesTests` (`test_binding_honesty_e05`): assert that all 11 rows of `IPD_EXEC_FINDING_CODES` are `BOUND` with callable predicates; materialize a post-cutover (`2026-12-30`) synthetic plan with a dated clustered filename (`20261230-...ipd.md`) or `RecordBuilder(Path(td)).plan(..., when="2026-12-30")` (so `ipd_lint.exec_evidence_applies` resolves `Date = "2026-12-30"` rather than undated `None`) carrying missing `Action receipt:` and `Observed evidence: qqq gibberish, no receipt, no artifact, no command`, and assert BOTH `"IPD-S409"` and `"IPD-S410"` are emitted at `ipd_lint.lint_file(..., checkpoint="pre-transition")` (proving the coverage hole closed); and drive a post-cutover dated plan with valid `- Action receipt:` and concrete `Observed evidence:` to assert zero `IPD-S4xx` diagnostics. Keep negative validator tests in `test_accessors_and_validator_e03` passing.
    2. In `tests/test_all_finding_codes_registry.py::TestAllFindingCodesRegistry`: update the partition counts in `test_validate_all_finding_tables_passes_and_partition_counts_match` to `63` `BOUND`, `6` `UNBOUND-BY-DEPENDENCY`, and `0` `UNBOUND-UNBUILT`; update `test_every_unbound_by_dependency_row_names_live_non_terminal_owner` to assert `len(unbound_rows) == 6` (the 6 `PROMPT-*` codes citing blocked backlog `24qim-bev60`); and add `test_all_eleven_ipd_exec_codes_are_bound_and_reachable` asserting all 11 `IPD_EXEC_FINDING_CODES` rows are `BOUND` with empty `waiting_on`, resolving symbols, and `REACHABLE` verdicts.
  - Action receipt: commit:78d887196, tests/test_ipd_exec_finding_codes.py::IpdExecFindingCodesTests, tests/test_all_finding_codes_registry.py::TestAllFindingCodesRegistry
  - Execution state: performed

### Task group 2: Sync specifications, workflow docs, and run whole-Set verification

- [x] E-03 Amend specification `76hik-sih74` preamble and Section 4.6 binding notes
  - Depends on: E-01
  - Expected outcome: `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` updates ONLY:
    1. Its document preamble measurement block (before `## Scope`) to record the 2026-12-30 Set `execevidence` (`81poq-zav89`, `99qaf-buc52`, `25moy-rex59`) re-measurement: `63` `BOUND` (`IPD-EXEC-*` `11/11` in Section 4.6), `6` `UNBOUND-BY-DEPENDENCY` (only the 6 Run-contract `PROMPT-*` codes citing blocked backlog `24qim-bev60`), and `0` `UNBOUND-UNBUILT`, updating both the bullet list and the immediately following `"treat the 6 UNBOUND-BY-DEPENDENCY codes..."` sentence.
    2. Section 4.6's post-table `Shipped enforcers` paragraph to record `11/11 BOUND` and name the shipped enforcers for `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE` (`agent_workflows/ipd_lint.py::check_checkpoint`, `agent_workflows/ipd_schema.py::execution_row_error`, `execution_receipt_error` (proposed in `agent_workflows/ipd_schema.py` by `81poq-zav89`), `agent_workflows/ipd_schema.py::validation_row_error`, `agent_workflows/ipd_schema.py::cross_state_error`, `validation_evidence_error` (proposed in `agent_workflows/ipd_schema.py` by `81poq-zav89`), and `verify_candidate_evidence_bindings` (proposed in `agent_workflows/ipd_lifecycle.py` by `99qaf-buc52`)).
    Zero Markdown table cells in Sections 4.2 through 4.11 are modified (preserving byte-for-byte parity in `tests/test_all_finding_codes_registry.py` and `tests/test_ipd_exec_finding_codes.py`).
  - Action receipt: commit:78d887196, .aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md
  - Execution state: performed

- [x] E-04 Amend specification `41tav-mey84`, workflow instructions, and `docs/artifact-lifecycles.md`
  - Depends on: E-01
  - Expected outcome:
    1. `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` documents: (a) optional-until-pre-transition `Action receipt:` (and alias `Artifact binding:`) on child `E-*` rows in Section 5.2; (b) concrete observed evidence validation and optional `Evidence binding:` / `Evidence ID:` / `Evidence ref:` on `V-*` rows in Sections 5.3 and 5.4 while preserving Section 10.1's honest boundary (structural concreteness and candidate-state binding, not semantic truth); (c) the updated `pre-transition` row in Section 9.2; and (d) deterministic lint rule item 23 in Section 10 naming `IPD-S409`, `IPD-S410`, `EXEC_EVIDENCE_CUTOVER_DATE`, `exec_evidence_applies` (pre-cutover, undated-fixture, and orchestrator exemptions), and candidate-state binding verification in `ipd_lifecycle.finalize_precheck`.
    2. `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` (`## Execute` and `## Checkpoint 2: pre-transition gate`) documents populating `- Action receipt:` on each `E-*` item and concrete `Observed evidence:` on each `V-*` item before running `aw ipd finalize`.
    3. `docs/artifact-lifecycles.md` (`Execute` and `Finalize` steps) documents `- Action receipt:`, concrete `Observed evidence:`, `IPD-S409`/`IPD-S410`, and candidate-state binding verification using plain ASCII hyphens (zero Unicode em or en dashes per `AGENTS.md` and `GUIDING_PRINCIPLES.md` P13). (Note: `.aw/system/workflows/assess/templates/ipd.md` is already regenerated in lockstep with `ipd_authoring.py` in prerequisite `99qaf-buc52` and verified by `tests/test_ipd_templates.py` in `E-05`.)
  - Action receipt: commit:78d887196, .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md, .aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md, docs/artifact-lifecycles.md
  - Execution state: performed

- [x] E-05 Run whole-Set verification on combined `HEAD`
  - Depends on: E-02, E-03, E-04
  - Expected outcome: All whole-Set checks pass on combined `HEAD` with actual output captured:
    1. Targeted Set test run over `tests/test_ipd_exec_evidence_checks.py`, `tests/test_ipd_exec_finding_codes.py`, `tests/test_all_finding_codes_registry.py`, `tests/test_ipd_lint.py`, `tests/test_ipd_schema.py`, `tests/test_ipd_authoring.py`, `tests/test_ipd_templates.py`, `tests/test_record_builder.py`, `tests/test_finalize_sendback.py`, `tests/test_quick_pipeline_simulation.py`, `tests/test_ipd_lifecycle_cli.py`, `tests/test_driver_prompt_ascii.py`, and `tests/test_prompt_required_evidence.py` exits `0`.
    2. Bare `python3 -m pytest` exits `0` with zero failures.
    3. `aw check all`, `aw check citations`, and `aw sanitize --agent` exit `0` with zero errors or leak hits.
  - Action receipt: commit:78d887196, cmd:python3 -m pytest, cmd:aw check all, cmd:aw check citations, cmd:aw sanitize --agent
  - Execution state: performed

## Project conventions discovered (Step 0)

- Precedent: executed plan `92pig-ser24` (Set `reuseipd`, Order 03) established the exact pattern for promoting `SPEC_76HIK_FINDING_CODES` rows from `UNBOUND_BY_DEPENDENCY` to `BOUND`, updating `tests/test_all_finding_codes_registry.py`, and amending spec `76hik-sih74`'s preamble and section binding note without modifying any Markdown table cell.
- `tests/test_all_finding_codes_registry.py::TestAllFindingCodesRegistry` pins all 69 finding-code rows across spec `76hik-sih74` Sections 4.2 through 4.11 byte-for-byte against `agent_workflows/run_evidence.py::SPEC_76HIK_FINDING_CODES`.
- `AGENTS.md` and `GUIDING_PRINCIPLES.md` P13 prohibit Unicode em and en dashes in user-facing prose (`docs/artifact-lifecycles.md`).
- Running bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`) is required by `GEMINI.md` and `AGENTS.md` for full-suite verification.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/run_evidence.py::IPD_EXEC_FINDING_CODES` | Once Orders 01 (`81poq-zav89`) and 02 (`99qaf-buc52`) land, both `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE` have shipped, reachable predicates enforcing every clause of spec `76hik-sih74` Section 4.6 and can be honestly promoted to `BOUND`. |
| F-02 | `tests/test_all_finding_codes_registry.py::TestAllFindingCodesRegistry` | Hardcodes the `61` `BOUND` / `8` `UNBOUND-BY-DEPENDENCY` partition in two test methods; both must update to `63` / `6` in lockstep with `run_evidence.py`. |
| F-03 | `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` | Preamble measurement block and Section 4.6 binding note currently report `9/11 BOUND` and cite `20pic-dex34` / `34yef-mak44` for `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE`; they must be synced to `11/11 BOUND` (`63` `BOUND`, `6` `UNBOUND-BY-DEPENDENCY`). |
| F-04 | `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`, `docs/artifact-lifecycles.md` | Execution docs must teach `- Action receipt:` and concrete `Observed evidence:` so future agents and operators pass `IPD-S409`/`IPD-S410` on the first try (`.aw/system/workflows/assess/templates/ipd.md` is regenerated in lockstep with `ipd_authoring.py` in prerequisite `99qaf-buc52`). |

## Proposed changes (ordered, validatable)

```mermaid
erDiagram
    RUN_EVIDENCE ||--|| SPEC_76HIK : "pins 11/11 IPD-EXEC BOUND"
    RUN_EVIDENCE ||--o{ REGISTRY_TESTS : "verified by"
    SPEC_41TAV ||--|| LIFECYCLE_DOCS : "defines IPD-S409 and IPD-S410 for"
```

1. **Finding-code registry (`agent_workflows/run_evidence.py`)**: bind `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE` to shipped reachable predicates and update the Section 4.6 comment block to `11/11 BOUND`.
2. **Registry tests (`tests/test_ipd_exec_finding_codes.py`, `tests/test_all_finding_codes_registry.py`)**: assert 11/11 `BOUND` and `REACHABLE`, pin that gibberish / missing receipts on a dated `2026-12-30` plan trigger `IPD-S409` + `IPD-S410`, and update unified partition counts to `63` / `6` / `0`.
3. **Specification sync (`76hik-sih74`, `41tav-mey84`)**: update measurement notes in `76hik-sih74` (zero table cell edits) and add `Action receipt:` / `IPD-S409` / `IPD-S410` / `exec_evidence_applies` rules to `41tav-mey84`.
4. **Workflow and user documentation (`.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`, `docs/artifact-lifecycles.md`)**: document `- Action receipt:` and concrete `Observed evidence:` with zero em or en dashes in user-facing prose.
5. **Whole-Set verification**: run targeted tests, bare `python3 -m pytest`, `aw check all`, `aw check citations`, and `aw sanitize --agent` on combined `HEAD`.

## Deferred / out of scope (with reason)

- Remaining 6 `UNBOUND-BY-DEPENDENCY` `PROMPT-*` finding codes in `agent_workflows/run_evidence.py::SPEC_76HIK_FINDING_CODES` (owned by blocked sibling backlog item `24qim-bev60`, deferred past release `2.0.0`).
  - Carrier: 24qim-bev60
- Modifying `.aw/system/workflows/templates/plans-README.md` or `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES` (the repository's execution checklist rules live in `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`, `.aw/system/workflows/assess/templates/ipd.md` via `99qaf-buc52`, and `docs/artifact-lifecycles.md`; leaving `plans-README.md` unchanged avoids unnecessary scaffold-hash churn).
  - Carrier-Declined: execution checklist rules are documented in `ipd-lifecycle.md`, `assess/templates/ipd.md`, and `docs/artifact-lifecycles.md` rather than `templates/plans-README.md`.

## Scope check

- Over-scope: none. Touches `agent_workflows/run_evidence.py`, `tests/test_ipd_exec_finding_codes.py`, `tests/test_all_finding_codes_registry.py`, `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`, `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`, `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`, and `docs/artifact-lifecycles.md` (7 declared `scope_paths`; 5 countable work paths excluding the 2 `.spec.md` files).
- Under-scope: none. Completes all finding-code bindings, spec synchronization, workflow/user documentation, and whole-Set verification for backlog item `98vek-hot86`.

## Required tests / validation

Run and paste actual output from:

1. `python3 -m pytest tests/test_ipd_exec_evidence_checks.py tests/test_ipd_exec_finding_codes.py tests/test_all_finding_codes_registry.py tests/test_ipd_lint.py tests/test_ipd_schema.py tests/test_ipd_authoring.py tests/test_ipd_templates.py tests/test_record_builder.py tests/test_finalize_sendback.py tests/test_quick_pipeline_simulation.py tests/test_ipd_lifecycle_cli.py tests/test_driver_prompt_ascii.py tests/test_prompt_required_evidence.py`
2. `python3 -m pytest`
3. `aw check all`
4. `aw check citations`
5. `aw sanitize --agent`

## Spec / documentation sync

Covered directly by E-03 (spec `76hik-sih74`) and E-04 (spec `41tav-mey84`, `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`, and `docs/artifact-lifecycles.md`; `.aw/system/workflows/assess/templates/ipd.md` is synced in prerequisite `99qaf-buc52`).

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual Python verification output calling `run_evidence.validate_ipd_exec_finding_table()`, `run_evidence.validate_all_finding_tables()`, `run_evidence.predicate_verdicts_for("IPD-EXEC-E-COMPLETE")`, and `run_evidence.predicate_verdicts_for("IPD-EXEC-V-EVIDENCE")` showing `ok=True`, zero findings, and `reachable` for every predicate.
  - Observed evidence: Ran Python verification on commit:78d887196 (exit 0):
    ```text
    validate_ipd_exec_finding_table: EvidenceValidationResult(ok=True, findings=())
    validate_all_finding_tables: EvidenceValidationResult(ok=True, findings=())
    IPD-EXEC-E-COMPLETE: {'ipd_lint.check_checkpoint': 'reachable', 'ipd_schema.execution_row_error': 'reachable', 'ipd_schema.execution_receipt_error': 'reachable', 'ipd_lifecycle.verify_candidate_evidence_bindings': 'reachable'}
    IPD-EXEC-V-EVIDENCE: {'ipd_lint.check_checkpoint': 'reachable', 'ipd_schema.validation_row_error': 'reachable', 'ipd_schema.cross_state_error': 'reachable', 'ipd_schema.validation_evidence_error': 'reachable', 'ipd_lifecycle.verify_candidate_evidence_bindings': 'reachable'}
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste actual `python3 -m pytest tests/test_ipd_exec_finding_codes.py tests/test_all_finding_codes_registry.py` output (exit 0) proving all 11 `IPD-EXEC-*` rows are `BOUND` and reachable, gibberish/no-receipt on a dated `2026-12-30` plan triggers `IPD-S409` + `IPD-S410`, and unified registry partition counts are `63` `BOUND`, `6` `UNBOUND-BY-DEPENDENCY`, `0` `UNBOUND-UNBUILT`.
  - Observed evidence: Ran `python3 -m pytest tests/test_ipd_exec_finding_codes.py tests/test_all_finding_codes_registry.py` on commit:78d887196 (exit 0):
    ```text
    .............                                                            [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    13 passed in 17.41s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual `git diff -- .aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` summary and `python3 -m pytest tests/test_all_finding_codes_registry.py tests/test_ipd_exec_finding_codes.py` output (exit 0) confirming preamble (both the bullet list and following `6 UNBOUND-BY-DEPENDENCY` sentence) and Section 4.6 binding notes updated with zero table cell drift.
  - Observed evidence: Ran `git diff --stat 05e2ec788..78d887196 -- .aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` (exit 0): `1 file changed, 11 insertions(+), 11 deletions(-)` updating only the preamble measurement block (`63 BOUND`, `IPD-EXEC-* 11/11`, `6 UNBOUND-BY-DEPENDENCY`, and `"treat the 6 UNBOUND-BY-DEPENDENCY codes..."`) and Section 4.6 `Shipped enforcers (11/11 BOUND ...)` paragraph (zero Markdown table cells modified); and `python3 -m pytest tests/test_ipd_exec_finding_codes.py tests/test_all_finding_codes_registry.py` (exit 0): `13 passed in 17.41s` (`0 unlisted slow tests`).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste actual `git diff --stat` over spec `41tav-mey84`, `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`, and `docs/artifact-lifecycles.md`, `aw check citations` output (exit 0), and a check confirming zero Unicode em (`\u2014`) or en (`\u2013`) dashes in `docs/artifact-lifecycles.md`.
  - Observed evidence: Ran on commit:78d887196 (all exit 0):
    1. `git diff --stat 05e2ec788..78d887196 -- .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md .aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md docs/artifact-lifecycles.md`:
       ```text
        ...-01-41tav-mey84-ipd-structure-and-linting.spec.md | 12 ++++++++++--
        .aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md  | 20 +++++++++++++-------
        docs/artifact-lifecycles.md                          | 18 +++++++++++++-----
        3 files changed, 36 insertions(+), 14 deletions(-)
       ```
    2. Dash check on `docs/artifact-lifecycles.md`: `em_dashes=0 en_dashes=0`.
    3. `aw check citations`: `0 unresolved citation(s) across 2 file(s) (147 checked)`.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste actual outputs (all exit 0) on combined `HEAD` from: (1) targeted pytest over `tests/test_ipd_exec_evidence_checks.py`, `tests/test_ipd_exec_finding_codes.py`, `tests/test_all_finding_codes_registry.py`, `tests/test_ipd_lint.py`, `tests/test_ipd_schema.py`, `tests/test_ipd_authoring.py`, `tests/test_ipd_templates.py`, `tests/test_record_builder.py`, `tests/test_finalize_sendback.py`, `tests/test_quick_pipeline_simulation.py`, `tests/test_ipd_lifecycle_cli.py`, `tests/test_driver_prompt_ascii.py`, and `tests/test_prompt_required_evidence.py`; (2) bare `python3 -m pytest`; (3) `aw check all`; (4) `aw check citations`; and (5) `aw sanitize --agent`.
  - Observed evidence: Ran all five checks on committed `HEAD` commit:78d887196 (all exit 0):
    1. Targeted 13-module pytest: `365 passed in 27.81s` (`NOTE: 11 tests were deselected by -m/-k`, `0 unlisted slow tests`).
    2. Bare `python3 -m pytest`: `4068 passed, 1 skipped, 7 warnings in 28.84s` (`NOTE: 12579 tests were deselected by core filter/-m/-k`, `0 unlisted slow tests`, within 30.00s core wall-time budget).
    3. `aw check all`: `AW check  all` -> `CONFORMS  4571 all checked`, `errors 0 warnings 0 info 47`.
    4. `aw check citations`: `0 unresolved citation(s) across 2 file(s) (147 checked)`.
    5. `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":13066,"findings":0,"evidence":["leak-scan"],"next":null}`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (do not execute until status is `approved` or `auto-approved` and prerequisites `81poq-zav89` and `99qaf-buc52` are `executed`):

1. **Open questions:** No open questions remain.
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/run_evidence.py`, `tests/test_ipd_exec_finding_codes.py`, `tests/test_all_finding_codes_registry.py`, `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`, `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`, `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`, and `docs/artifact-lifecycles.md`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. **Honesty rule:** Run every required validation command and paste the actual runner output in `Observed evidence:`; never claim un-run tests passed. Populate `- Action receipt:` on every `E-*` item and concrete `Observed evidence:` on every `V-*` item before finalize (`IPD-S409` and `IPD-S410` are active from `81poq-zav89`).
4. **Path-scoped commits:** Commit only this plan's changed files via `aw commit 25moy-rex59 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without explicit human direction.
5. **Lifecycle transition:** After all `E-*` items are `performed` with valid `- Action receipt:` entries and all `V-*` items are `pass` with concrete `Observed evidence:`, run `aw ipd finalize 25moy-rex59 --actor <agent/model> --message "<summary>" --apply` (in a managed lane, commit product work and report completion so the driver runs finalize). Never hand-move this file with `git mv`.
