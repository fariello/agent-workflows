---
id: 27tay-qot73
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/27tay-qot73.jsonl; use `aw show 27tay-qot73`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix run_evidence retry deadlock, spec-trace prose capture, and escalation casing

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

**Do not execute this plan.** The bug audit coordinator `84hic-huh62` lists BUG-13 through BUG-16 under child 03 for assessment `20261231-183550`. Round 4 reaffirms splitting this 60 KB, 10-item, 9-path plan into three independent, parallel child plans under replacement Set `evtrace26` (see the review record for `27tay-qot73`, Round 4 Step R6) so each subsystem stays within the modest-executor bar and `E-10` can be unbundled cleanly. Keep all ten actions, validations, documentation updates, and the next-release gate intact across the replacement Set. Each replacement requires its own review and explicit human approval.

- BUG-13. Allow an active run to finish once after a matching command succeeds on retry. Preserve any earlier cancellation. Keep the failed attempt in the run ledger, the record of all attempts.
- BUG-14. Report only corrections that still need a successful verifier decision.
- BUG-15. Distinguish specification citations from ordinary prose.
- BUG-16. Match resolved questions to review findings regardless of letter case.

The diagram shows which records each check reads. `aw runs show` reports whether the completion checks pass. `aw runs status` reads the saved run state. Only finalization records a successful completion. The ledger audit checks every attempt independently.

```mermaid
classDiagram
    class LedgerAudit["Ledger audit"]
    class RunLedger["Run ledger"]
    class RunShow["aw runs show"]
    class RunStatus["aw runs status"]
    class RunFinalize["aw run finalize"]
    class Completion["Completion check"]
    class TraceCheck["Specification citation check"]
    class StaleFindingCheck["Stale finding check"]
    class ReadinessRecheck["Readiness check"]
    class SubjectLog["Plan metadata log"]
    LedgerAudit --> RunLedger : all attempts
    Completion --> RunLedger : commands and corrections
    RunShow --> Completion
    RunStatus --> RunLedger : saved state
    RunFinalize --> TerminalCheck : coordinator request
    TerminalCheck --> RunLedger : check and append under one lock
    TerminalCheck --> Completion
    TraceCheck --> Specification : declared identifiers
    TraceCheck --> Plan : qualified citations
    StaleFindingCheck --> Plan : resolved questions
    StaleFindingCheck --> Review : current blocking findings
    ReadinessRecheck --> StaleFindingCheck : select and recheck matches
    ReadinessRecheck --> Review : serialize writes by plan and review
    ReadinessRecheck --> SubjectLog : one event per saved round
```

A retry matches only when both attempts reliably identify the same command in the same working directory and belong to the ledger's run. Redaction can make different commands look identical. Only a later, unambiguous success can clear the failed exit for completion. The ledger audit still reports every failed exit.

```mermaid
flowchart TD
    A{"Any failed command left to check?"} -->|Yes| B{"Did a later matching retry exit with code 0?"}
    B -->|No| C["Keep this failed exit as a reason to refuse completion"]
    B -->|Yes| D["Exclude only this failed exit from the completion check"]
    C --> A
    D --> A
    A -->|No| E{"Do all completion checks pass with no remaining reasons?"}
    E -->|No| F["Report remaining failures and refuse completion"]
    E -->|Yes| K{"Does the locked ledger match the requested run?"}
    K -->|No| F
    K -->|Yes| G{"Does the locked ledger already have a terminal decision?"}
    G -->|Cancelled| H["Refuse completion"]
    G -->|Complete| I["Return the verified result without writing"]
    G -->|No| J["Append one completion as coordinator"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: Mark an `E-*` item complete only after performing its action. Validate it separately. The accepted execution states are `blocked`, `failed`, `pending` and `performed`. Finalization requires `performed` for every action.

Keep each action focused on one concern, usually in one file, so an executor can complete it in one pass. Give each unit of work a separate check in the matching `V-*` item. Aim for about five actions and eight work paths per plan under the sizing guidance (`IPD-Z603`). Use additional child plans for larger independent changes. Update each affected function description with its implementation.

Follow the checklist in document order. The numbers are stable identifiers. With each code change, add its behavioral tests to `tests/test_evidence_and_trace_bugs_bugaudit2.py` (proposed). Start each scenario with fresh temporary records. When a check refers to an earlier setup, recreate it. Keep the same ledger within a scenario when testing a sequence of events. Never use live repository records as fixtures. Exercise public commands and their underlying checks. Use synthetic data without credentials or live host turns. For tracing, call the production verifier and planning predicate on linked records. E-04 owns the combined checks and E-05 owns the guide review.

### Task group 1: Run completion and finalization

- [ ] E-06 Protect the terminal transaction for BUG-13 in `agent_workflows/run_engine.py::RunEngine.complete_run` and `agent_workflows/run_engine.py::RunEngine.cancel_run`. Hold the existing writer lock from the verified read through the transition check and append. Use `agent_workflows/run_ledger_store.py::RunLedgerStore.append_held` under that lock, as in `agent_workflows/run_engine.py::RunEngine.start_step`. Recheck completion on the locked records. Preserve actor restrictions for both operations. Check authority before returning a completed snapshot. Preserve the verified-to-complete check for active runs. Refuse to change a terminal state. A coordinator repeating a valid completion returns the completed snapshot without writing.
  - Under the lock, compare the engine's `run_id` and the run identifier of any terminal transaction with the opening record. Refuse a mismatch before either operation can write or report success.
  - When evidence or another completion predicate fails under the lock, return the findings or failed predicates and reasons from that snapshot to the caller through an exception compatible with `agent_workflows/run_state.py::PredicateUnsatisfiedError`. Preserve the distinct errors for unauthorized actors and illegal transitions.
  - Depends on: none
  - Expected outcome: Concurrent requests can append only one terminal transaction. Cancellation cannot be reversed by finalization or vice versa.
  - Action receipt:
  - Execution state: pending

- [ ] E-01 Reconcile retry results in `agent_workflows/run_evidence.py::evaluate_completion`.
  - For each failed command (BUG-13), look for a `tool_event` with a higher sequence number (`seq`), exit code 0 and the same `run_id`, working directory (`cwd`) and ordered arguments (`argv`). Use the same decision for `commands_green`, `evidence_valid`, their details and `reasons`.
  - Require both events to belong to the run named in the opening ledger record. Compare the recorded values exactly. Require a nonempty directory and a list of strings with a nonempty command name. If either tool event is marked `redacted`, leave the failed exit unresolved. The record does not identify which fields were masked. Never recover or store the original values to make a match.
  - Identify an unresolved command by sequence number and exit code in predicate details and refusal reasons. Omit its arguments, directory and environment from these diagnostics.
  - Associate each finding with its source record. For completion, exclude only the `EV-FAILED-EXIT` finding for a failure with a matching successful retry. Preserve all other findings, validation options, ledger history and independent verification.
  - Compute the recovered record positions once per evaluation. Share one completion-specific evidence filter with the finalization command. Keep direct calls to `validate_ledger_evidence` and the `aw runs verify-ledger` audit strict.
  - Depends on: E-06
  - Expected outcome: An otherwise valid run can complete after a matching successful retry. A remaining failed exit still blocks both command and evidence checks.
  - Action receipt:
  - Execution state: pending

- [ ] E-07 Apply the shared completion evidence check to `agent_workflows/run_cli.py::_run_finalize` (BUG-13). Preserve the authority and integrity checks before it and the incomplete-work check after it. Return structured findings and exit code 4 for remaining invalid evidence. Leave the final decision and write to the engine.
  - If the ledger changes after the initial checks, report the engine's refusal using the same exit code and fields as an initial refusal for that cause. Use the result from the locked check. A later read could reflect another change.
  - In the human output of `agent_workflows/run_cli.py::_run_show`, label the outcome as the result of the completion checks. Direct users to `aw runs status <run-id-or-path>` to confirm the saved state. Keep the existing outcome labels, machine fields and exit codes.
  - Preserve the output contracts of `agent_workflows/run_cli.py::_emit_result` and `agent_workflows/run_cli.py::_emit_error`. Agent mode uses a result record for exits 0 and 1. Invalid evidence (4), ledger corruption (5) and operational refusals (6) retain their plain JSON responses.
  - Depends on: E-01
  - Expected outcome: The coordinator can finalize after a matching successful retry. Refusals identify the correct cause and leave the ledger unchanged. Users can distinguish passing checks from recorded completion.
  - Action receipt:
  - Execution state: pending

- [ ] E-08 Report active corrections in `agent_workflows/run_evidence.py::evaluate_completion` (BUG-14). Derive `unresolved_blockers` from the same outstanding requirements as `no_blockers`. Report one message per affected requirement using its latest correction sequence number. Clear the message only if the correction and the latest verifier decision for that requirement both belong to the run named in the opening record. The decision must follow the correction and have result `satisfied`. Preserve the separate check of verifier authority.
  - Depends on: E-01
  - Expected outcome: The returned tuple and run display agree with the correction check, including after a later reversal.
  - Action receipt:
  - Execution state: pending

### Task group 2: Specification tracing

- [ ] E-02 Correct the specification citation check (BUG-15) in `agent_workflows/production_checks.py::_compute_spec_trace_coverage`. A qualified citation consists of the full identifier of the specification that produced the plan, whitespace and a complete requirement or acceptance criterion identifier. Match the specification identifier literally as a complete token. Preserve the existing case rules. Preserve optional backticks, punctuation boundaries and the identifier families recognized by `agent_workflows/production_checks.py::_REQ_ID_RE` and `agent_workflows/production_checks.py::_AC_ID_RE`. Search the opening line and parsed field values of each eligible checklist item. A specification identifier and the identifier it qualifies must occur together in the same line or field. Do not join separate fields to form a citation. Ignore ordinary words, parts of longer tokens and unqualified mentions. Report well-formed but undeclared identifiers in qualified citations from either checklist. Keep the existing rules for combining linked plans, handling optional and deferred declarations and counting coverage by checklist.
  - Depends on: none
  - Expected outcome: Ordinary prose adds no unknown reference. Only qualified execution citations cover requirements. Only qualified validation citations cover acceptance criteria. A qualified citation of an undeclared identifier in either checklist still fails `SPEC-PLAN-TRACE`.
  - Action receipt:
  - Execution state: pending

### Task group 3: Review findings and amendments

Check the reader directly in E-03 and the review writer directly in E-09. E-10 connects both to the command and runner. Once E-10 is in place, run the public cases in V-03 and V-09 alongside V-10. Compare each caller's report with the saved review and log before checking the combined report for several plans.

- [ ] E-03 Match finding references without regard to case (BUG-16). Normalize keys in both the text-only and repository readers in `agent_workflows/review_findings.py::_resolved_escalated_questions`. Apply the same normalization at lookup in `agent_workflows/review_findings.py::stale_escalated_findings`. Compare uppercase keys as in `agent_workflows/check_engine.py::evaluate_review_finding_escalation`. Keep the finding identifier exactly as the review spells it in `StaleFinding` and in any appended round.
  - In the repository reader, use the questions returned by `agent_workflows/open_questions.py::unified_open_questions`. When a structured question and a legacy block share a question identifier, use only the structured status and finding references. The text-only reader still uses legacy text alone. If a separate question about the same finding remains open, keep the finding blocking regardless of question order.
  - Preserve the current review thresholds. Check uniqueness across all current blocking rows for the same plan before grouping amendments by review file. If multiple rows share an uppercase key, leave them unchanged, even if their original spellings are identical. Continue processing unambiguous matches.
  - Depends on: none
  - Expected outcome: The reader reports a uniquely matched blocking finding when the question that refers to it is resolved and no separate question about it remains open. It preserves the review spelling and question identity. An open or unrelated question cannot clear a finding.
  - Action receipt:
  - Execution state: pending

- [ ] E-09 Protect review history when applying a newly recognized match (BUG-16) in `agent_workflows/review_findings.py::append_round_resolving_stale`.
  - Use `agent_workflows/platform_lock.py::held` on a separate runtime lock keyed to the resolved review path. Give direct calls and E-10 one shared way to acquire the review lock and apply an amendment under it. Acquire it once per review, before the initial read. Never lock the review file itself. If the lock is busy, refuse without writing. Release it on every exit. Preserve the read-only preview even when another writer holds the lock.
  - Build the new round from one snapshot. Keep every prior round intact. Apply each match only to the selected review and subject. Match the original identifier, severity and decision from `StaleFinding` to one current unresolved row. Preserve all other unresolved rows, including those below the threshold. Require a current match before writing.
  - Accept the repository and plan paths as optional keyword arguments. When supplied, repeat E-03 under the lock before replacement. Read current questions and blocking rows without reusing cached results. Refuse the amendment if any selected match has changed or cannot be verified. Preserve existing calls without these arguments.
  - Before replacing the file, refuse if the original bytes have changed. Replace one review file at a time using `agent_workflows/artifact_core.py::atomic_write` with `verbatim=True`. Give E-10 a distinct reason for a changed match or snapshot. Keep lock and file errors distinguishable. Preserve the existing return values for success and a replay with nothing left to amend.
  - Hold the review lock through replacement for direct calls. For the command and runner, keep it through the E-10 append and any recovery. If the append fails, check the authoritative log before undoing anything. Restore the original review atomically only if the event did not commit and the file still contains exactly this attempt's replacement. Preserve competing edits and committed rounds. If the outcome is uncertain, report it and require reconciliation before retrying.
  - Depends on: E-03
  - Expected outcome: An interrupted replacement leaves the original review intact. Reapplying a resolved match adds no round.
  - Action receipt:
  - Execution state: pending

- [ ] E-10 Coordinate the readiness check for BUG-16 in `agent_workflows/readiness_recheck.py::_run_stale_findings`. Share one outcome between `agent_workflows/readiness_recheck.py::run_recheck_readiness` and `agent_workflows/readiness_recheck.py::apply_recheck_with_stale_findings`. Pass the repository and plan paths to the E-09 writer.
  - **Serialize writes.** Resolve the project selected by the command or runner with `agent_workflows/artifact_meta.py::legacy_context`. Use its records and state roots for reads, locks, appends and recovery. For both callers, use `agent_workflows/platform_lock.py::held` on a separate runtime lock per plan identifier in the project state directory. Hold it from the first check of current records through the last write or rollback, even when stale finding removal is disabled. Acquire the plan lock first. Use the E-09 writer under one review lock at a time. Never reacquire that lock inside the writer. Let the metadata writer take its own lock. Refuse contention without writing. Release locks on every exit. Keep preview read-only and available.
  - **Check the inputs.** For a plan with metadata, pass fresh events from `agent_workflows/artifact_meta.py::history` to `agent_workflows/artifact_meta.py::replay`. Require an `ipd` whose logged path resolves to the selected plan under the project records root. Use `agent_workflows/artifact_meta.py::source_path` for companion records too. A copy with the same identifier cannot authorize a write.
  - Check the saved gate review rounds against the replayed events. Match by plan, stable review reference and round. If a saved round lacks a unique event, refuse even when no stale finding remains. Identify the review in every mode and the round in the full diagnostic and runner refusal. Direct the user to `aw check meta` and require reconciliation before retrying. Never reconstruct the missing event from a fixed finding.
  - Under the E-09 lock, verify that the selected review belongs to this plan. For a plan with a metadata log, require a unique gate event for the file's current round before replacement. Use the sequence from that verified log for the append. Refuse a refinement review.
  - For amendments, use `--actor` if supplied, then `AW_IPD_AUTHOR` if set, otherwise the default label. In `agent_workflows/readiness_recheck.py::_actor`, distinguish omission from an explicit blank. Reject empty and whitespace-only labels from the selected source or the runner without falling back to another identity. Validate the original label with `agent_workflows/artifact_meta.py::validate_actor_string` before either write. Give a safe reason and recovery instruction without quoting the rejected value or raw exception.
  - **Record the amendment.** For each amendment with a plan log, use `agent_workflows/artifact_meta.py::append` with the verified sequence. Record one gate review event for the new round under the plan identifier. Use the file's stable `review_ref` or omit it for the default file. Identify the actor as `aw ipd recheck-readiness` and use the validated label for the reviewer. Preserve the current gate verdict. If the verdict or file reference cannot be established, refuse before writing. Never infer a verdict from a resolved question.
  - Record each saved round even when another finding blocks readiness or a later write fails. Before the last append, clear cached reads with `agent_workflows/selectors.py::drop_scan` and use `agent_workflows/plan_readiness.py::recheck_conditions`. Only if all amendments succeed and the checks permit it, include the existing recheck evidence and `go-pending-approval` in that event. Avoid a second event from `agent_workflows/plan_readiness.py::recheck_readiness`. Use the ordinary path under the plan lock when no amendment is needed and the input checks pass. Never grant approval.
  - **Recover and report.** Return only confirmed amendments. A refusal or failure before commitment leaves readiness unchanged. Return the reason and any earlier successes to the runner. If the response is lost or carries a warning, clear cached reads and verify the event, saved readiness and plan front matter against the log. A confirmed commit survives recovery. If the cache update alone failed, a fresh read that confirms the event and matching mirror permits success. If the plan mirror is missing or inconsistent, stop, report the committed changes and actual readiness, exit 2 and return a runner refusal with `aw meta repair <id6>` as the next command. Never repeat the append to repair the mirror. If the commit cannot be verified, follow E-09 and report the uncertainty.
  - **Report each result.** Use the existing renderers. A changed match or snapshot, a refinement review or a round without a unique event causes a completed refusal with exit 0. Invalid plan identity, invalid reviewer attribution and lock, file or log errors that prevent a write exit 2. Name the cause and recovery action.
  - For amendment refusals and errors, set the diagnostic `location` to the affected review. Identify the plan for a plan lock, identity or mirror failure. Use distinct `rule` values for invalid plan identity, invalid attribution, a refinement review, changed inputs, a round without a unique event, lock contention, replacement failure, log failure and mirror failure. Supply the recovery command in `next` for agent output. If the caller selected another project, include its safely quoted `--dir` argument in recovery commands, including `aw check meta` and `aw meta repair <id6>`. Keep ordinary readiness refusals unchanged.
  - When checking several plans, retain each result and all confirmed changes. Return the highest exit code across the plans (0 or 2). Give each cause its recovery instruction in human and full structured output. For the agent record's single `next` command, use the recovery action for the first error that caused exit 2. If there was no such error, use the first available recovery action.
  - Depends on: E-09
  - Expected outcome: The command and runner explain the refusal. A retry can finish the remaining work without duplicating an earlier round.
  - Action receipt:
  - Execution state: pending

### Task group 4: Combined checks and documentation

- [ ] E-04 Compare the retry, finalization and correction results. Run the combined regression and type checks in Required tests / validation. Exercise one ledger with both a successful retry and an outstanding correction. Resolve the correction independently and retry finalization. Keep the strict audit result visible throughout.
  - Depends on: E-07, E-08, E-02, E-10
  - Expected outcome: The new regressions, relevant existing suites, finding code checks and type checks pass.
  - Action receipt:
  - Execution state: pending

- [ ] E-05 Document the completion rules in `docs/verification.md#Completion predicates` and the independent audit in `docs/evidence.md#Inspecting evidence`. Use the retry and correction examples from the regression tests. Explain why a masked command cannot establish a retry match and how to locate an unresolved attempt by sequence number. Show how to check the saved state after an interrupted finalization. Explain when the coordinator can retry and when the recorded state requires no further action.
  - Depends on: E-04
  - Expected outcome: Readers can explain why a completed run can fail the ledger audit and which correction messages remain after the verifier accepts a requirement.
  - Action receipt:
  - Execution state: pending

## Project conventions discovered (Step 0)

- The ledger records each attempt separately. `agent_workflows/run_evidence.py::validate_ledger_evidence` locates findings by record position. `agent_workflows/run_ledger_schema.py::validate_records` checks increasing sequence numbers. Use the position to identify the record and the sequence number to compare event order. The two numbers can differ.
- `agent_workflows/run_ledger_schema.py::VERIFIER_RESULTS` accepts `satisfied` for a successful decision. A literal `pass` fails schema validation.
- The escalation check compares uppercase keys. `agent_workflows/review_findings.py::append_round_resolving_stale` matches the original review row by its stored identifier.

## Findings

| ID | Severity | Remediation Risk | Persona | Location | Summary |
|---|---|---|---|---|---|
| BUG-13 | High | Low (functionality) | Quality assurance (QA), software engineer | `agent_workflows/run_evidence.py::evaluate_completion` (1033-1049 vs 1125-1154) | The evidence check rejects a failed exit even when the command check accepts a successful retry. |
| BUG-14 | Low | Low (functionality) | QA | `agent_workflows/run_evidence.py::evaluate_completion` (1011-1017 vs 1157-1165) | The completion result retains resolved corrections in `unresolved_blockers`. |
| BUG-15 | Medium | Low-Medium (functionality) | QA, authoring user | `agent_workflows/production_checks.py::_compute_spec_trace_coverage` (1071-1116) | The citation check adds ordinary words after a specification identifier to `unknown_refs`. |
| BUG-16 | Medium | Low (functionality) | QA, reviewer | `agent_workflows/review_findings.py::stale_escalated_findings` (1658) | The stale finding check compares identifiers case-sensitively while the escalation check ignores case. |

## Proposed changes (ordered, validatable)

Reconcile retry and correction results in separate steps so each change has its own regression checks.

1. Protect the terminal write (E-06). Reconcile retry results without exposing arguments (E-01) and reuse that decision in the command. Report refusals from the check that failed. Distinguish the check result from the saved run state (E-07).
2. Clear a correction only on a later successful verifier decision for that requirement in the same run (E-08). Keep this decision independent of retries.
3. Recognize qualified citations on both checklists (E-02).
4. Select the current version of each question before matching resolved questions to unique findings (E-03). Serialize both callers per plan (E-10). Lock each review, recheck the match before writing and preserve earlier rounds (E-09). Verify the plan path, gate review, saved rounds and reviewer label before writing. Report refusals and completed amendments to the command and runner (E-10).
5. Verify all four fixes together (E-04) and compare both guides with the results (E-05).

## Deferred / out of scope (with reason)

None.

## Scope check

The gate lists nine paths. Each action owns the change and tests for its behavior. Keep the terminal guard, retry rule and command change together for delivery. Deliver finding detection, amendment and readiness reporting together. If interrupted, inspect the last receipt and rerun its behavioral checks before continuing. Preserve the independent audit, ledger schema, redaction, retry budgets, declaration grammar, review history and gate thresholds. No stored record needs migration.

This child retains the next-release gate and has no external prerequisite plan. E-06, E-01 and E-07 cover BUG-13. E-08 covers BUG-14. Both fixes affect the same completion check. E-02 covers BUG-15. E-03, E-09 and E-10 cover BUG-16. All four fixes share the regression file. E-04 checks them together after all four fixes are in place. E-05 uses the run results to update both guides.

The dependency plan `60hix-pos26` owns companion log lookup for dependency edits. E-10 uses the existing metadata interface for readiness changes. V-10 checks project selection without relying on the dependency changes.

The lifecycle plan `99caw-gin82` owns diagnostics for legacy question blocks in BUG-10. E-03 uses the structured version of a question even when lint must report the older block. V-03 checks that contract without requiring the lifecycle changes. The audit coordinator `84hic-huh62` requires the results of all four fixes in its V-03, including the corrected blocker list from V-08.

## Required tests / validation

Run from the repository root with the Python test dependencies in `pyproject.toml` "[dependency-groups]". Keep the configured test selection and randomization. For each defect, demonstrate a failing case on the original behavior, then show the same case passing after the fix. Keep passing controls for existing behavior. Group cases that vary only by data as specified in `GUIDING_PRINCIPLES.md` "Tabulated and table-driven tests". Keep ordered recovery scenarios separate. In E-04, run all three commands after implementing the fixes and their tests. Require exit code 0 for every command, no test failures and no type errors.

- `python3 -m pytest -v tests/test_evidence_and_trace_bugs_bugaudit2.py tests/test_run_evidence_completion.py tests/test_run_state_engine.py tests/test_run_recovery_cli.py tests/test_run_cli_agent_success_records.py tests/test_run_cli_wide_exit_refusal_shape.py tests/test_production_checks_trace.py tests/test_implementing_spec_replan.py tests/test_plan_readiness_recheck.py tests/test_migrated_nogo_clearing.py tests/test_cutover_log_readiness_status_refs_adopt.py tests/test_open_questions_gates.py tests/test_review_findings_gate.py tests/test_all_finding_codes_registry.py tests/test_ipd_exec_finding_codes.py`
- `python3 -m mypy agent_workflows/run_evidence.py agent_workflows/run_engine.py agent_workflows/run_cli.py agent_workflows/production_checks.py agent_workflows/review_findings.py agent_workflows/readiness_recheck.py tests/test_evidence_and_trace_bugs_bugaudit2.py`
- `python3 -m pytest` for the core regression gate.

## Spec / documentation sync

Explain retry identity, redaction and when a verifier decision in the same run clears an outstanding correction in `docs/verification.md#Completion predicates`. In `docs/evidence.md#Inspecting evidence`, correct the description of `aw runs show` to say it reports completion checks. Show how a strict audit can report a historical failed exit after the run meets its completion requirements. In `docs/verification.md#Inspecting a verdict`, contrast `aw runs show` with `aw runs status` before finalization, after completion and after cancellation. Explain that `is_complete` describes the checks and `run_state` identifies the saved state. The `complete` field on an agent result describes the response. Keep the command syntax, output fields and exit code meanings. Update the affected function descriptions.

Document the amendment refusal and recovery behavior for single plans and sweeps in the readiness functions changed by E-10. Explain how to keep the selected project when checking metadata, previewing a repair and applying it. Preserve the command's exit contract in `agent_workflows/command_surface.py` "ipd recheck-readiness" and the error response in `docs/cli-output-contract.md#11.4 Error States and No-Silent-Failure Rule`.
For the link between each review round and the plan metadata log, follow the metadata specification `45xew-rij49`, sections 4.1a, 4.3 and 4.6. Document how to check the saved round and its event after an interrupted amendment. Explain how to distinguish a busy plan from an incomplete write and when to preview mirror repair.

No specification amendment is required. The specification tracing contract `72wad-nit19` defines the identifier families and markers in section 3, the checklist scope in section 6.1 and qualified citations in sections 6.2a and 6.2b. The original tracing plan `49cod-cab33` chose to include parsed field values. The runner specification `76hik-sih74`, section 4.8, defines the `SPEC-PLAN-TRACE` failure message. The review procedure already links an answered question to its finding through the declared reference. Preserve the current-round rules in `.aw/records/reviews/README.md#Rounds` and terminal state immutability in `agent_workflows/run_state.py::validate_transition`.

## Open questions

None.

<!-- To add an open question that requires a human decision, run:
     aw oq add <id6> --from-json <FILE|->
     (uses the structured aw.question/v2 schema; do not write legacy ### OQ-* Markdown blocks). -->

## Validation and cross-check (verify before reporting done)

Validation-state rule: Inspect the evidence in a separate pass. Do not mark a `V-*` item complete from memory or from its execution checkmark. The accepted validation results are `blocked`, `failed`, `pass` and `pending`. Finalization requires `pass` for every check.

For each required runtime observation, such as a run, dispatch or transition, identify the code path or sibling `E-*` item that produces it. Without that link the plan lacks the scope to demonstrate the behavior. This rule does not apply to a diff, file contents or a test result.

- [ ] V-06 validates E-06
  - Required evidence: Use two engines with separate stores on the same valid temporary ledger. Start with a satisfied run that has no failed attempts. Show that repeating coordinator completion returns the same completed state without adding another transaction. Test cancellation first and completion first on separate ledgers. Require the opposite operation to raise `IllegalTransitionError` without changing the ledger.
    - On the completed ledger, call `RunEngine.complete_run` directly as `executor` and then as `runtime`. Require `UnauthorizedActorError` for the executor and `PredicateUnsatisfiedError` for the runtime because it lacks coordinator authority. Verify unchanged ledger bytes after each refusal.
    - Point an engine for another run at a fresh, active ledger that meets all completion checks. Require completion and cancellation to refuse without writing. Repeat the completion check after the correct engine completes the run. Separately, supply a terminal transaction for another run. Require refusal in place of a successful replay. Verify unchanged bytes in each refusal case.
    - Start competing coordinators with a barrier and bounded waits. Cover two completions and a completion racing cancellation. Reopen the ledger, verify its chain and require exactly one terminal transaction agreeing with the winning state. Require a losing cancellation or completion against a different state to refuse. Hold the writer lock from another store and verify that a short timeout raises `LedgerLockError` without writing. Release it and verify recovery.
  - Observed evidence:
  - Result: pending
- [ ] V-01 validates E-01
  - Required evidence: Paste named results for the retry cases. Show `commands_green`, `evidence_valid`, any refusal reasons and blocker messages, and the exit codes for the display and audit commands.
    - Use `agent_workflows/run_ledger_store.py::RunLedgerStore.append` to create a temporary ledger with a run record, frozen requirements and a performed step. Supply complete, nonempty standard output for both commands so that only the first exit fails evidence validation. Record exit code 1 followed by a matching retry with exit code 0, then independent verifier decisions of `satisfied`. Verify `is_complete=True`, no failure reasons and unchanged history.
    - Before finalization, show that `aw runs show` exits with code 0. On the same ledger, direct validation retains `EV-FAILED-EXIT` and `aw runs verify-ledger` exits with code 1. Check its JSON output for `chain_clean=true`, `is_complete=true`, `evidence_valid=false` and the historical `EV-FAILED-EXIT` at the original record.
    - Check that a failure remains unresolved if the retry is missing, the success came earlier or the arguments, directory or run differ. Check a new failure after a success. Combine a recovered command with an unresolved one. For completion, only the unresolved command's failed exit remains. Also test `evaluate_completion` directly with increasing, nonconsecutive sequence numbers. Keep stored ledgers consecutive as required by `agent_workflows/run_ledger_store.py::RunLedgerStore.verify_chain`.
    - Test two events that match each other but belong to a different run from the opening record. Separately try an empty directory and an empty argument list. Use `agent_workflows/run_ledger_store.py::RedactionPolicy` to mask two distinct synthetic arguments to the same value before appending. Confirm that the stored lists match. Repeat with only one event masked at a time, using the literal mask as the other event's argument. For each case, require both command and evidence checks to fail, `EV-FAILED-EXIT` to remain and completion to fail. Keep an unmasked matching pair as a positive control.
    - Give an unresolved command distinct synthetic values for an argument, its directory and an allowed environment variable. Verify that the command predicate and refusal reasons show the sequence number and exit code. Check that all three synthetic values stay out of the diagnostics. Check the direct result and both human and JSON output from `aw runs show`.
    - Mark the failed attempt itself as truncated and follow it with a valid matching success. Require `commands_green` to pass and `evidence_valid` to fail. Require `EV-TRUNCATED-OUTPUT` at the original record and no recovered exit finding for completion. Direct validation must retain both findings.
    - Check stale evidence separately by passing a mismatched `expected_head` to `evaluate_completion` with an evidence envelope. Require `EV-STALE-HEAD` to block completion after retry. Repeat with only a mismatched `expected_worktree` and require `EV-WRONG-WORKTREE`. In a separate case, set `redacted` and `redaction_blocks_verification` on the envelope and require `EV-REDACTION-CONFLICT`. For each case, retain the successful retry and require `evidence_valid` to fail.
  - Observed evidence:
  - Result: pending
- [ ] V-07 validates E-07
  - Required evidence: Recreate the successful retry from V-01 on a fresh ledger. Paste named command results with exit codes. Before finalization, require `aw runs show` to exit 0 with passing checks. Require `aw runs status` to exit 1 with `run_state=running`. Confirm neither command writes. Run `aw run finalize` as coordinator. Verify exit code 0 and exactly one terminal transaction. Repeat from a fresh process or command invocation and require the same success with identical ledger bytes. On a separate recovered ledger, cancel first. Require finalization to exit 6 without changing the cancelled state. Check `aw runs status <run-id-or-path> --json` on each ledger. Expect `run_state=complete` and exit 0 on the first ledger, `run_state=cancelled` and exit 3 on the second. Check that the human `show` output explains the check result and points to the status command without claiming that a cancelled run was finalized.
    - For the unresolved, mixed, foreign, empty and masked cases in V-01, require code 4 without writing. Inspect the JSON findings. Require `EV-FAILED-EXIT` only for unresolved failures and identify the original record in `where`. For the recovered truncated attempt, require code 4 with `EV-TRUNCATED-OUTPUT` at that record and no recovered exit finding.
    - Verify separate finalization refusals for an unauthorized actor (6), a broken ledger chain (5) and incomplete work with valid evidence (1). No refusal may append a terminal transaction.
    - On a recovered ledger, use a second store to append a new failed command after the initial checks and before the engine takes the lock. Give it complete output. Require exit 4 and `EV-FAILED-EXIT` at the new record. Repeat with a new outstanding correction instead. Require exit 1 with the failed `no_blockers` predicate and the correction reason. In both cases compare the immediate refusal with a repeat on the same ledger in both output modes below. Neither invocation may change the bytes left by the second writer.
    - Compare `--agent` with `--json` on equivalent ledgers. For successful and incomplete finalization, require a single agent result that passes `agent_workflows/agent_schema.py::validate_agent_record` with `exit` equal to the process code. In both modes, check `finalized=true` on success and the refusal reasons on exit 1. Check the `next` status command in the exit 1 agent record. Keep `--json` responses free of the agent envelope. For exits 4, 5 and 6, verify plain JSON in both modes, the matching `exit_code` and the same cause. On exit 4 compare the finding codes and record locations.
  - Observed evidence:
  - Result: pending
- [ ] V-08 validates E-08
  - Required evidence: Paste named results for the correction cases. Show `commands_green`, `evidence_valid`, any refusal reasons, blocker messages and display exit codes. Test a correction before and after the latest verifier decision. Include repeated corrections and two requirements with only one correction resolved. If a `satisfied` decision after a correction is followed by `failed` for the same requirement, verify that the latest correction appears again and `no_blockers` fails. Check that `aw runs show` lists one message per outstanding requirement in the JSON field `unresolved_blockers`. The message is `Correction logged at seq <seq> for <requirement>` with the latest correction sequence number. After both corrections clear, require `no_blockers` to pass and the completion result to contain `unresolved_blockers == ()`. Check the display exit code before and after resolution (1 then 0 on an otherwise valid ledger). Verify the final JSON list is empty.
    - After a correction, supply a `satisfied` decision for the same requirement from a different run. Require `no_blockers` to fail, the correction to stay visible and finalization to refuse without writing. Repeat with only the correction assigned to another run and require the same refusal. On a fresh ledger with both records in the correct run, verify that the correction clears.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste results for a specification dated on or after the tracing cutover. Declare `R-01` and `AC-01`. Set the test plan's `from_spec` to the specification identifier and require `is_traceable=True`. Substitute the test specification's identifier for `<sid>`. In the execution checklist, include `Implement <sid> R-01 per <sid> rules.` and `<sid> is implemented`. Cite `<sid> AC-01` in the validation checklist. Require no findings. Add `<sid> R-99` and `<sid> AC-02` one at a time. Test each in both checklists. Require `unknown_refs` to contain only that identifier and `agent_workflows/production_checks.py::spec_plan_trace` to report it under `SPEC-PLAN-TRACE`. Cover backticks, trailing punctuation, dotted and suffixed identifiers and other prefixes such as `F1` and `A-1`. Check that a longer token, a citation of another specification and a bare identifier do not count. Verify missing coverage when citations appear only on the wrong checklist.
    - Verify that a longer word ending with the specification identifier cannot qualify a citation. With the sole requirement citation written as `prefix<sid> R-01`, require only `R-01` missing. With full coverage restored, add `prefix<sid> R-99` and require no unknown reference. Put ordinary prose before a valid citation on the same line and verify it still counts.
    - Put the only requirement citation in `Expected outcome` and the only acceptance citation in `Required evidence`. Verify full coverage. See `tests/test_production_checks_trace.py::TestSpecPlanTraceVerifier.test_subfield_citation_is_recognized` for the requirement example. In a separate case, end the validation item's opening line with `<sid>` and start its first field, `Required evidence`, with bare `AC-01`. Remove any other acceptance citation. Verify that `AC-01` remains uncovered and that `unknown_refs` is empty.
    - For a linked plan with full coverage and a specification in `implementing` status, check `agent_workflows/production_checks.py::spec_uncited_trace_ids` and `agent_workflows/run_selection_policy.py::implementing_spec_needs_plan`. Expect an empty list and a false planning decision. Adding ordinary prose must leave both results unchanged. Adding `<sid> R-99` must fail the trace check but still leave both results unchanged. Remove that extra citation. Replace the only valid requirement citation with `<sid> R-01extra`. Expect exactly `R-01` missing, no unknown reference and a true planning decision. Restore the citation and verify both results return to their original values.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste named results for a resolved legacy question that cites `pr-001` when the review uses `PR-001`. Reverse the spellings for a resolved structured question. Exercise the text-only reader with legacy text and the repository reader with both formats. Check multiple references and verify the original finding and question identifiers. Include an open question, a different identifier and a finding below the blocking threshold. In a temporary repository, use a reviewed plan with `no-go` readiness and two blocking findings. Preview with `aw ipd recheck-readiness <id6> --stale-findings` and show that it reports the matching finding without changing the plan, review or metadata. Repeat with `--apply`. Verify that the new round marks only that finding fixed, preserves the other blocker and leaves readiness at `no-go`. Both calls can exit 0 even if readiness does not change. Inspect the saved records.
    - In a separate temporary fixture, make the mixed-case match the only blocker. Before the command, create the review and a reviewed plan with `no-go` readiness, a recorded `REVIEWED - OPEN QUESTIONS` verdict and no open questions. Verify that the finding blocks before applying the amendment. After applying, read the saved review and metadata. Require the finding to be fixed and readiness to change only to `go-pending-approval`. Repeat with a `REJECT - NEEDS REPLAN` verdict. Require the finding to close but readiness to remain `no-go`. Neither case grants approval.
    - In a temporary repository, give a legacy block and a structured question the same identifier. Have both cite `PR-001` with different casing. With the legacy block open and the structured question resolved, require preview to report the unique match and apply to fix it. Reverse the statuses on a fresh fixture. Require no match and no new round. In a third case, resolve both versions. Let the legacy block cite only `PR-002` and the structured question cite only `pr-001`. Start with both findings blocking. Require preview and apply to select only `PR-001` and verify that `PR-002` still blocks. See `tests/test_open_questions_gates.py::test_unified_adapter_plan_both_formats_and_v2_supersedes_legacy` for the setup.
    - Have two questions with distinct identifiers cite the same finding with different casing. Leave one question open and resolve the other. Test both orders. Neither order permits an amendment for that finding. Separately, give one resolved question the reference `Pr-001` while `PR-001` and `pr-001` both block. Verify that neither row is reported as stale or marked fixed, even when the amendment closes another uniquely matched finding.
    - Give two review files for the same plan a current blocking row named `PR-001` in each. Resolve a question referencing `pr-001`. Preview and apply must leave both rows blocking. Repeat with the second file assigned to a different plan. Require the amendment to close the first plan's row. Verify that the other file stays unchanged.
  - Observed evidence:
  - Result: pending
- [ ] V-09 validates E-09
  - Required evidence: Recreate the V-03 example with two blocking findings and one unique match. Preview and apply the amendment through the public command. Require unchanged earlier rounds, no duplicate amendment on a second apply and a still-blocking sibling after reopening. Also retry with the original stale result directly and require no write. Arrange a competing edit between reading and rechecking the snapshot. Verify refusal and preservation of the edit. Simulate a failure of the file replacement in a temporary repository. Show the failure is visible, the original bytes and readiness remain unchanged and a fresh retry appends exactly one valid round.
    - Call the writer with the repository and plan paths. After selecting the match but before applying it, reopen the linked question without editing the review. In a separate case, add an identically named blocker in another review of the same plan. Require refusal in both cases. Check that the selected review and readiness remain unchanged and the original finding still blocks.
    - At a `high` blocking threshold, put two open rows with the same original identifier in one review. Give one high severity and the other low severity. Resolve a question using the opposite case. Verify that preview selects only the high row and apply fixes only that row. Reopen the review and check that the low-severity finding remains open with every table cell unchanged.
    - Start with three blockers. In separate calls to the amendment function, target the first and second findings individually. Pause the first writer before replacement. Verify that preview still works without writing. Attempt the second write with a bounded wait. Require refusal without changes. Finish the first write and retry the second from fresh records. Reopen the file and verify that each amendment added one round, the first amendment remains intact and only the third finding still blocks.
  - Observed evidence:
  - Result: pending
- [ ] V-10 validates E-10
  - Required evidence: Repeat the V-09 refusal cases through `aw ipd recheck-readiness <id6> --stale-findings --apply` and the runner helper in E-10. Use fresh fixtures. Check the affected review, cause and recovery instruction. Verify unchanged readiness, no false claim of a fix and no traceback.
    - Compare human, `--json`, `--agent` and `--agent --verbose` results. Require exit 0 for a changed match or snapshot and exit 2 for a busy lock or failed replacement. Validate agent records with `agent_workflows/agent_schema.py::validate_agent_record`. Check the review location, cause and recovery command in compact output without relying on the verbose detail. On exit 2, require an error record.
    - **Check the inputs.** Pass a copy of the plan to the command by path and to the runner helper. Keep the identifier and resolve the legacy question only in the copy. Require command exit 2 and a runner refusal. Separately, give the recorded plan a gate review and a refinement review. Resolve a question that matches only a finding in the refinement review. Require a refusal from both callers, command exit 0 and no new gate event. In both cases verify unchanged plan, review and log bytes. As a control, resolve the question in the recorded plan for a unique gate finding and verify that the amendment succeeds.
    - Test empty, whitespace-only and multiline reviewer labels and a synthetic absolute path through `--actor`, `AW_IPD_AUTHOR` and the runner helper. Set a valid environment label when testing a blank option. Require command exit 2, runner refusal, unchanged review and log bytes and no disclosure of rejected values. On fresh fixtures, verify the reviewer in both the round and event for a valid option overriding the environment, the environment alone and both sources absent.
    - **Check both locks.** Save the selected match before applying. Pause the command after it replaces the last blocking review and before it appends the event. Use bounded waits. Attempt a second apply for that plan without `--stale-findings` and repeat with the runner helper using `clear_stale_findings=False`. Require a plan lock diagnostic, command exit 2, runner refusal and no change by either contender.
    - During the same pause, call the E-09 writer directly with the saved match and `apply=True`. Require a busy review lock and unchanged review and log bytes. A stale match alone would not prove that the lock is held. Preview must remain available. Fail the paused append before commitment. Verify that the blocker returns, readiness stays at `no-go` and a fresh retry succeeds exactly once.
    - **Check partial writes.** Create two reviews of one plan. Give each a different blocker and one resolved question that cites it. Allow the first replacement and fail the second. Require the runner helper to return a result with `may_write=False` and a refusal naming the second review. Check that the list of amendments contains only the first review. Verify both files. Retry after removing the failure. Only the second review gains a round on retry. Check the saved readiness under the V-03 verdict rules.
    - Repeat the two-review failure through the command on fresh fixtures. In each output mode, verify that the command reports only the first review as changed, identifies the second as failed and exits 2. Compare the report with both files and confirm readiness stayed unchanged.
    - Start with matching review rounds and log events. Use a default review and a second review with an explicit reference. Run `agent_workflows/meta_cli.py::check_meta` on the temporary repository before applying, after the partial failure and after retry. Require exit 0 and one event per saved round under the correct reference. Repeat the metadata check for the V-03 cases with a remaining blocker, a cleared last blocker and a rejection. Verify that the verdict and approval stay unchanged.
    - **Check recovery.** Simulate a log append failure before commitment and a lost response after commitment. In the first case require unchanged review bytes and readiness, command exit 2, a runner refusal and a successful retry. In the second, verify that recovery reports and preserves the committed event and round. Repeating the command must not duplicate either. Require the metadata check to return 0 after recovery in both cases.
    - After the last event commits, simulate a failed cache update and then a failed plan mirror update on separate fixtures. Verify success after a fresh read for the cache case. Leave the plan status in the mirror behind the log in the second case. Require exit 2 and a runner refusal. Check the saved round, actual readiness and repair command in the full diagnostic and runner refusal. Verify the affected plan and repair command in compact output. Preview and apply the temporary mirror repair with `agent_workflows/meta_cli.py::meta_repair` and retry. Require unchanged log bytes, no duplicate round and a clean metadata check.
    - Repeat the mirror failure with two temporary projects that have the same plan identifier and relative plan path. From the other project, select the project with companion records using `--dir`. Repeat through the runner helper on fresh fixtures. Require only the companion review and log to gain a round and its event. From the original working directory, run the reported repair preview. It must identify the selected plan's stale mirror. Keep the other project's plan, review and log byte-identical. See `tests/test_readers_cache_parity.py::test_companion_fixture_find_cache_parity` for the layout.
    - Model a process that stops before it can handle the failure. Start with the last blocker and the `REVIEWED - OPEN QUESTIONS` verdict in V-03. Use the E-09 writer alone to save the closing round without its event. Confirm there is no stale match and `aw check meta` reports `meta.review-rounds-drift`. On fresh copies, retry through the command and runner. Require a completed refusal (command exit 0, runner `may_write=False`), the affected review, the round in the full diagnostic and runner refusal, and the instruction to run `aw check meta`. Verify unchanged review and log bytes, no reported amendments and readiness still at `no-go`.
    - **Check the combined report.** On fresh fixtures, select three plans in one command. Apply a valid amendment, encounter a round without its event and then fail the third plan's mirror update after commitment. Compare all four output modes with the saved records. Require exit 2, both confirmed amendments and both diagnostics. Check that human, JSON and verbose agent diagnostics give the appropriate recovery for each plan. Both agent modes must put the third plan's repair preview in `next`. Omit the third plan on a fresh run and require exit 0 with `aw check meta` as the next command.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste the actual targeted and core pytest output and mypy results with exit codes. Map each defect and its controls to cases that ran in this checkout. Account for skips and deselections. If a required case did not run, run it explicitly and include its result before claiming coverage. Compare the retry checks from V-01, the command results from V-07 and the correction messages from V-08. On the combined ledger, show that the recovered exit leaves the correction blocking with code 1. After the verifier resolves it, require finalization to succeed exactly once. The strict audit must retain the failed exit and return 1 at both stages.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Cite the revised sections of both guides and compare their examples with the V-01, V-07 and V-08 results. Show that the verification guide explains which retry qualifies, why a masked match remains unresolved and why only a later successful decision for the same requirement and run can clear a correction. Show that the evidence guide explains how the same ledger can support completion while the audit still reports the original failed exit. Compare the documented commands, output fields and exit codes with the captured results. Follow the recovery example with fresh copies of the V-07 fixtures. Verify that it directs the coordinator to check the saved state first, retry only on an eligible active run and leave completed and cancelled runs alone.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: The ten actions keep run completion, specification tracing and review amendments in separate groups. Each code change includes its own tests. The last group compares results, runs the combined checks and verifies both guides.

1. Do not execute this rejected plan. Split it into the three independent child plans plus Order-00 orchestrator defined in Round 4 Step R6 (`evtrace26`), carrying all four defects (`BUG-13` through `BUG-16`), all ten `E-*`/`V-*` obligations, both user guides, and the next-release gate. Each replacement plan requires fresh review, zero open questions, and explicit human approval.
2. **Scope fence:** The declared paths are `agent_workflows/run_evidence.py`, `agent_workflows/run_engine.py`, `agent_workflows/run_cli.py`, `agent_workflows/production_checks.py`, `agent_workflows/review_findings.py`, `agent_workflows/readiness_recheck.py`, `tests/test_evidence_and_trace_bugs_bugaudit2.py`, `docs/verification.md` and `docs/evidence.md`. Do not expand scope casually. If a necessary edit goes beyond the declaration, make it and justify each extra path with `--scope-reason` at finalization. Supply `--scope-ack` for each unchanged declared path.
3. **Honesty rule:** You MUST paste the actual runner output for every check. Never claim an unrun check passed.
4. **Path-scoped commits:** Commit only your own changes with `aw commit <plan> -- <paths>` using the executing plan's identifier. Never push without explicit authorization.
5. **Lifecycle transition:** After all actions are performed and every validation passes, the implementing plan must be finalized. In a managed lane, report results to the runner, which owns finalization. Otherwise the executor runs `aw ipd finalize <plan> --actor <agent/model> --message "<summary>" --apply`.
