---
id: 27tay-qot73
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/27tay-qot73.jsonl; use `aw show 27tay-qot73`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix run_evidence retry deadlock, spec-trace prose capture, and escalation casing

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix four verified defects in `run_evidence.py`, `production_checks.py`, and `review_findings.py` (`BUG-13`, `BUG-14`, `BUG-15`, `BUG-16` from assess-bugs run `20261231-183550`).

```mermaid
flowchart TD
    RE["run_evidence.evaluate_completion"] --> R1["Skip EV-FAILED-EXIT for retried exit-0 commands"]
    RE --> R2["Populate unresolved_blockers from active_unresolved_corrections"]
    PC["production_checks._compute_spec_trace_coverage"] --> T["Match req/AC-ID tokens, not English prose"]
    RF["review_findings.stale_escalated_findings"] --> C["Normalize finding_id with .upper()"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Evidence completion and verification checks

- [ ] E-01 Fix `BUG-13` and `BUG-14` in `agent_workflows/run_evidence.py::evaluate_completion`: exclude `EV-FAILED-EXIT` findings for `tool_event` records succeeded by a matching `argv` exit-0 retry when computing `evidence_valid` (keeping non-retried failures failing both `evidence_valid` and `commands_green`, and keeping standalone `validate_ledger_evidence` strict), and populate `unresolved_blockers` from `active_unresolved_corrections` in Step 9 instead of appending resolved corrections unconditionally during the initial loop.
  - Depends on: none
  - Expected outcome: A ledger with a retried command ending in exit 0 and a later passing verifier decision yields `is_complete=True` and `unresolved_blockers == ()`, while non-retried failures remain failing.
  - Action receipt:
  - Execution state: pending

- [ ] E-02 Fix `BUG-15` in `agent_workflows/production_checks.py::_compute_spec_trace_coverage`: tighten `cite_pattern` so ordinary prose words immediately following a spec ID (such as `per <sid> rules.` or `<sid> is implemented`) are not captured as `unknown_refs`, while malformed requirement/AC IDs (such as `R-99` or `AC-02`) remain flagged.
  - Depends on: none
  - Expected outcome: Prose mentioning a spec ID no longer triggers false `SPEC-PLAN-TRACE` failures, while genuine unknown requirement/AC IDs remain caught.
  - Action receipt:
  - Execution state: pending

- [ ] E-03 Fix `BUG-16` in `agent_workflows/review_findings.py::_resolved_escalated_questions` and `stale_escalated_findings`: normalize finding ID lookup keys with `.upper()` (matching `check_engine.py::evaluate_review_finding_escalation`) while preserving original `block.finding_id` in emitted `StaleFinding`.
  - Depends on: none
  - Expected outcome: A review finding `PR-001` escalated via lowercase `- Finding: pr-001` and later resolved is properly surfaced by `stale_escalated_findings`.
  - Action receipt:
  - Execution state: pending

### Task group 2: Regression tests

- [ ] E-04 Add behavioral regression tests in `tests/test_evidence_and_trace_bugs_bugaudit2.py` covering `BUG-13`, `BUG-14`, `BUG-15`, and `BUG-16`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: New test file, existing `run_evidence`/trace/review-findings suites, and `mypy` pass with 0 errors.
  - Action receipt:
  - Execution state: pending

## Project conventions discovered (Step 0)

- `run_evidence.evaluate_completion` Step 8 (`commands_green`) already documents that retried command failures succeeded by exit 0 pass.
- `check_engine.evaluate_review_finding_escalation` already compares `finding.id.strip().upper()`.
- Run tests bare with `python3 -m pytest`.

## Findings

| ID | Severity | Remediation Risk | Persona | Location | Summary |
|---|---|---|---|---|---|
| BUG-13 | High | Low (functionality) | QA, software engineer | `run_evidence.py::evaluate_completion` (1033-1049 vs 1125-1154) | Step 4 rejects retried exit!=0 `tool_event` records that Step 8 allows, deadlocking completion. |
| BUG-14 | Low | Low (functionality) | QA | `run_evidence.py::evaluate_completion` (1011-1017 vs 1157-1165) | Resolved corrections stay in `unresolved_blockers`. |
| BUG-15 | Medium | Low-Medium (functionality) | QA, authoring user | `production_checks.py::_compute_spec_trace_coverage` (1071-1116) | Captures English prose words after a spec ID as `unknown_refs`. |
| BUG-16 | Medium | Low (functionality) | QA, reviewer | `review_findings.py::stale_escalated_findings` (1658) | Case-sensitive lookup mismatches `check_engine.evaluate_review_finding_escalation`. |

## Proposed changes (ordered, validatable)

1. Reconcile Step 4 retry handling and Step 9 `unresolved_blockers` in `run_evidence.py` (E-01).
2. Restrict `cite_pattern` to requirement/AC-ID-shaped tokens in `production_checks.py` (E-02).
3. Uppercase join keys in `review_findings.py` (E-03).
4. Add `tests/test_evidence_and_trace_bugs_bugaudit2.py` (E-04).

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none.
- Under-scope: confirm standalone `validate_ledger_evidence` stays strict when called directly.

## Required tests / validation

- `python3 -m pytest tests/test_evidence_and_trace_bugs_bugaudit2.py tests/test_all_finding_codes_registry.py tests/test_ipd_exec_finding_codes.py`
- `python3 -m mypy agent_workflows/run_evidence.py agent_workflows/production_checks.py agent_workflows/review_findings.py`

## Spec / documentation sync

- N/A with reason: aligns runtime behavior with Step 8's existing retry contract and `check_engine.evaluate_review_finding_escalation`.

## Open questions

None.

<!-- To add an open question that requires a human decision, run:
     aw oq add <id6> --from-json <FILE|->
     (uses the structured aw.question/v2 schema; do not write legacy ### OQ-* Markdown blocks). -->

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste pytest output showing retried exit-1 -> exit-0 `tool_event` yields `is_complete=True`, non-retried exit-1 still fails, and a superseded correction clears `unresolved_blockers`.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste pytest output showing `Implement <sid> R-01 per <sid> rules.` passes while `<sid> R-99` reports `unknown_refs == {'R-99'}`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste pytest output showing lowercase `- Finding: pr-001` resolved OQ surfaces `PR-001` in `stale_escalated_findings`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste full targeted pytest and `mypy` output showing 0 errors.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (do not execute before explicit human approval):

1. Proposed by `/assess-bugs` run `20261231-183550`. Explicit human approval is required before execution.
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/run_evidence.py`, `agent_workflows/production_checks.py`, `agent_workflows/review_findings.py`, and `tests/test_evidence_and_trace_bugs_bugaudit2.py`.
3. **Honesty rule:** Paste actual runner output for every test and mypy check.
4. **Path-scoped commits:** Commit only via `aw commit 27tay-qot73 -- <paths>`. Never push without explicit authorization.
5. **Lifecycle transition:** Let the runner finalize in a managed lane, or run `aw ipd finalize 27tay-qot73 --actor <agent/model> --message "<summary>" --apply`.
