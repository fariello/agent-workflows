---
id: 27tay-qot73
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/27tay-qot73.jsonl; use `aw show 27tay-qot73`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix run_evidence retry deadlock, spec-trace prose capture, and escalation casing

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Let a run finish after a successful command retry while preserving the failed attempt in the audit history. Report only outstanding corrections. Distinguish specification citations from ordinary prose. Match resolved questions to the correct review findings regardless of letter case.

The bug audit `20261231-183550` assigned four defects to this plan. Carry each fix and its tests into a separate replacement plan. The following diagram shows the checks that read each record.

```mermaid
classDiagram
    LedgerAudit --> RunLedger : validate every event
    Completion --> RunLedger : assess active failures
    RunShow --> Completion
    RunFinalize --> Completion
    TraceCheck --> Specification : declared identifiers
    TraceCheck --> Plan : qualified citations
    StaleFindingCheck --> Plan : resolved questions
    StaleFindingCheck --> Review : current blocking findings
```

For completion, assess each failed command separately. The independent ledger audit still reports every failed exit.

```mermaid
flowchart TD
    A["Failed command"] --> B{"Later matching command exited zero?"}
    B -->|No| C["Keep the failure and refuse completion"]
    B -->|Yes| D["Exclude only that failed exit from completion"]
    D --> E{"All other evidence and predicates pass?"}
    E -->|No| F["Report remaining failures"]
    E -->|Yes| G["Allow coordinator to finalize"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Evidence completion and verification checks

- [ ] E-01 Reconcile retry and correction results in `agent_workflows/run_evidence.py::evaluate_completion`.

  - For retries (BUG-13), use one decision per failed command for `commands_green`, `evidence_valid`, predicate details and `reasons`. Require a later `tool_event` by sequence with exit zero and identical ordered arguments in the same run and working directory. Associate findings with their source records. Suppress only the recovered record's `EV-FAILED-EXIT` for completion. Preserve all other findings, validation options, ledger history and independent verification.
  - In the retry replacement, also align the initial evidence check in `agent_workflows/run_cli.py::_run_finalize` with that completion decision. Retain structured diagnostics and exit 4 for outstanding invalid evidence. Preserve the separate checks for authority, ledger integrity and incomplete work. Keep `validate_ledger_evidence` and `aw runs verify-ledger` strict.
  - For corrections (BUG-14), build `unresolved_blockers` from the same outstanding requirements as `no_blockers`. Retain one message per affected requirement with its latest correction sequence. Clear it only after a later successful verifier decision for that requirement. Preserve the separate verifier authority check.
  - Depends on: none
  - Expected outcome: An otherwise valid run can complete after a matching successful retry. A remaining failed exit still blocks both command and evidence checks. The blocker list agrees with the correction check.
  - Action receipt:
  - Execution state: pending

- [ ] E-02 Correct the specification citation check (BUG-15) in `agent_workflows/production_checks.py::_compute_spec_trace_coverage`. Match the complete producing specification identifier followed by whitespace and a whole requirement or acceptance identifier. Preserve backticks, punctuation boundaries and the identifier families recognized by `agent_workflows/production_checks.py::_REQ_ID_RE` and `agent_workflows/production_checks.py::_AC_ID_RE`. Avoid matching a prefix inside a longer token. Ignore ordinary words and unqualified mentions. Report well-formed but undeclared identifiers from either checklist. Preserve the existing rules for pooling plans, optional and deferred declarations, and which checklist provides coverage.
  - Depends on: none
  - Expected outcome: Prose adds no unknown reference. Only qualified execution citations cover requirements. Only qualified validation citations cover acceptance criteria. An undeclared identifier still fails `SPEC-PLAN-TRACE`.
  - Action receipt:
  - Execution state: pending

- [ ] E-03 Match finding references without regard to case (BUG-16). Normalize lookup keys in both question readers in `agent_workflows/review_findings.py::_resolved_escalated_questions` and at lookup in `agent_workflows/review_findings.py::stale_escalated_findings`. Follow `agent_workflows/check_engine.py::evaluate_review_finding_escalation` for case comparison. Keep the original review identifier in `StaleFinding` and in any appended round. Preserve question status checks and current review thresholds. Do not let a resolved reference overwrite a conflicting open reference solely because their keys now match.
  - Depends on: none
  - Expected outcome: The reader reports a current blocking finding when its matching question is resolved. It preserves the review spelling and question identity. An open or unrelated question cannot clear a finding.
  - Action receipt:
  - Execution state: pending

### Task group 2: Regression tests

- [ ] E-04 Add behavioral tests for all four defects in `tests/test_evidence_and_trace_bugs_bugaudit2.py`. Each replacement owns the cases for its fix. Use isolated ledgers and temporary records. Keep all fixtures independent of the live repository. Drive the public commands as well as the underlying checks. Assert exit status, structured output and saved state.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: The new regressions, relevant existing suites, finding code checks and type checks pass.
  - Action receipt:
  - Execution state: pending

## Project conventions discovered (Step 0)

- The ledger records each attempt separately. `agent_workflows/run_evidence.py::validate_ledger_evidence` locates findings by record position. `agent_workflows/run_ledger_schema.py::validate_records` checks increasing sequence numbers. Positions and sequence numbers need not be interchangeable.
- `agent_workflows/run_ledger_schema.py::VERIFIER_RESULTS` accepts `satisfied` for a successful decision. A literal `pass` fails schema validation.
- The escalation check compares uppercase keys. `agent_workflows/review_findings.py::append_round_resolving_stale` matches the original review row by its stored identifier.

## Findings

| ID | Severity | Remediation Risk | Persona | Location | Summary |
|---|---|---|---|---|---|
| BUG-13 | High | Low (functionality) | QA, software engineer | `agent_workflows/run_evidence.py::evaluate_completion` (1033-1049 vs 1125-1154) | Step 4 still blocks completion after Step 8 accepts the retry. |
| BUG-14 | Low | Low (functionality) | QA | `agent_workflows/run_evidence.py::evaluate_completion` (1011-1017 vs 1157-1165) | Resolved corrections stay in `unresolved_blockers`. |
| BUG-15 | Medium | Low-Medium (functionality) | QA, authoring user | `agent_workflows/production_checks.py::_compute_spec_trace_coverage` (1071-1116) | Captures English prose words after a spec ID as `unknown_refs`. |
| BUG-16 | Medium | Low (functionality) | QA, reviewer | `agent_workflows/review_findings.py::stale_escalated_findings` (1658) | Case-sensitive lookup mismatches `check_engine.evaluate_review_finding_escalation`. |

## Proposed changes (ordered, validatable)

1. Reconcile retry handling across completion and finalization. Separately align the blocker report with active corrections (E-01).
2. Recognize complete, qualified specification citations in both checklists (E-02).
3. Normalize finding references and preserve original review identifiers (E-03).
4. Verify the four fixes individually and together (E-04).

## Deferred / out of scope (with reason)

None.

## Scope check

The original scope covers three modules and the new tests. The retry replacement also needs `agent_workflows/run_cli.py`, `docs/verification.md` and `docs/evidence.md`. The correction replacement updates `docs/verification.md` after the retry fix. Keep the raw audit strict. Preserve the ledger schema, retry budgets, declaration grammar, review history and gate thresholds.

## Required tests / validation

Run the relevant subset in each replacement plan. The final child runs these checks after integration. Require zero failures and no type errors.

- `python3 -m pytest -v tests/test_evidence_and_trace_bugs_bugaudit2.py tests/test_run_evidence_completion.py tests/test_run_recovery_cli.py tests/test_run_cli_agent_success_records.py tests/test_production_checks_trace.py tests/test_plan_readiness_recheck.py tests/test_open_questions_gates.py tests/test_review_findings_gate.py tests/test_all_finding_codes_registry.py tests/test_ipd_exec_finding_codes.py`
- `python3 -m mypy agent_workflows/run_evidence.py agent_workflows/run_cli.py agent_workflows/production_checks.py agent_workflows/review_findings.py tests/test_evidence_and_trace_bugs_bugaudit2.py`
- `python3 -m pytest` for the core regression gate.

## Spec / documentation sync

Explain the successful retry and outstanding correction rules in `docs/verification.md#Completion predicates`. In `docs/evidence.md#Inspecting evidence`, show how a strict audit can report a historical failed exit after the run meets its completion requirements. Keep the command syntax, output fields and exit code meanings. Update the affected function descriptions.

No specification amendment is required. The specification tracing contract `72wad-nit19`, sections 3 and 6.2, defines the identifier families and qualification rules. The runner specification `76hik-sih74`, section 4.8, defines the failure message. The review procedure already links an answered question to its finding through the declared reference.

## Open questions

None.

<!-- To add an open question that requires a human decision, run:
     aw oq add <id6> --from-json <FILE|->
     (uses the structured aw.question/v2 schema; do not write legacy ### OQ-* Markdown blocks). -->

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste named results for the retry and correction cases below. Show both completion predicates, reasons, blocker messages and command exit codes.

  - Start with a valid ledger, performed step, frozen requirements and independent `satisfied` decisions after the retry. Show that exit 1 followed by a matching exit 0 gives `is_complete=True`, no failure reason and unchanged history. Demonstrate `aw runs show` and coordinator `aw run finalize` exit 0 with one terminal transaction after finalization. On the same pre-finalization history, direct validation retains `EV-FAILED-EXIT` and `aw runs verify-ledger` exits 1.
  - Cover a missing retry, an earlier success, different arguments, another directory or run, and a new failure after success. Mix a recovered command with an unresolved one. Verify that only the latter's failed exit remains and finalization exits 4 without writing. Keep truncated output or stale evidence blocking even after retry. Check unauthorized and incomplete refusals.
  - Test a correction before and after the latest verifier decision. Include a failed decision, repeated corrections, and two requirements with only one resolved. Check the message `Correction logged at seq <seq> for <requirement>` and the list in the JSON output of `aw runs show`. After both clear, require `no_blockers` to pass and `unresolved_blockers == ()`.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste results from a specification dated on or after the cutover with declared `R-01` and `AC-01` and a linked plan. Assert that tracing is active. Use the fixture specification ID in place of `<sid>`. Cover `Implement <sid> R-01 per <sid> rules.` and `<sid> is implemented` with a valid validation citation. Require no findings. Add `<sid> R-99` or `<sid> AC-02` separately and check the exact unknown set and public diagnostic. Cover backticks, trailing punctuation, dotted and suffixed forms, other prefixes such as `F1` and `A-1`, a longer token, another specification and a bare identifier. Verify missing coverage when citations appear only on the wrong checklist.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste named results for a resolved legacy `pr-001` reference to `PR-001` and the reverse case using a structured question. Test the text-only reader as well as the repository reader. Check multiple references, the original finding ID and question ID, an open or conflicting reference, a different ID, and a finding below threshold. In a temporary repository, show that a preview writes nothing and that applying the amendment appends a round, fixes only the matching row and carries forward a still-blocking sibling.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste the actual targeted and core pytest output and mypy results with exit codes. Identify each defect's passing cases and controls. Account for skipped tests.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (do not execute before explicit human approval):

1. Do not execute this rejected plan. Resolve all open questions and obtain explicit human approval after reviewing each replacement.
2. **Scope fence:** The original declaration covers `agent_workflows/run_evidence.py`, `agent_workflows/production_checks.py`, `agent_workflows/review_findings.py` and `tests/test_evidence_and_trace_bugs_bugaudit2.py`. Declare each replacement's subset and the additions listed in Scope check. If a necessary edit goes beyond the declaration, make it and justify each extra path with `--scope-reason` at finalization. Supply `--scope-ack` for each unchanged declared path.
3. **Honesty rule:** You MUST paste the actual runner output for every check. Never claim an unrun check passed.
4. **Path-scoped commits:** Use `aw commit <plan> -- <paths>` with the executing plan's ID. Never push without explicit authorization.
5. **Lifecycle transition:** In a managed lane, report results and let the runner finalize. Otherwise the executor runs `aw ipd finalize <plan> --actor <agent/model> --message "<summary>" --apply`.
