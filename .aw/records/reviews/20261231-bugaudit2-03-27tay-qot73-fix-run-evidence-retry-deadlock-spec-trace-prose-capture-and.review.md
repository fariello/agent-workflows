---
subject: 27tay-qot73
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/27tay-qot73.jsonl; use aw show 27tay-qot73; agents read .aw/AGENT_QUICKSTART.md -->

# Review of command retries, correction reporting, specification citations and review references

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Goal and diagrams | Four function edits. | Identify the records, consumers and decision for each failed command. | A successful retry affects completion while the audit preserves both attempts. |
| Actions and validation | A passing decision and several examples without fixture conditions. | Name schema-valid decisions, active tracing, case variants and refusal controls. | Ensure the intended check runs. |
| Scope, references and gate | Abbreviated paths, no documentation work and a partial execution contract. | Supply full anchors, replacement scopes, user documentation and reconciliation rules. | Identify what must change before execution. |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|

No unresolved wording questions remain.

### Step P

- Checked: The goal, diagrams, four original defects, actions, validation evidence, scope and gate. Retained the original checklist identifiers, headings and pending states. The examples R-99 and AC-02 are well-formed identifiers that a particular specification may omit.

### Step T

- Checked: The four declared files, four actions, two groups, command behavior and stored evidence.
1. Yes. Completion, diagnostic output, citation acceptance and review amendments affect public commands.
2. Yes. Completion checks include evidence bound to the expected worktree and commit. A stale finding can affect a readiness gate.
3. Yes. The plan combines command history, correction state, specification parsing and review records.
4. Yes. It lists three production modules and a proposed regression file. It lists no specification changes.
5. Yes. A broad exclusion can permit false completion or an incorrect review amendment.

AW-TIER: complex

### Step R1

- Checked: The tracked plan, metadata, coordinator, ledger schema, engine, command handlers, tracing contract, review readers and regression suites. Author lint reported zero findings. The initial citation check reported five unresolved references out of 21. The symbols exist in the package. The proposed regression file is new. Both original test targets exist but mainly check finding registries.

### Step R2

- Checked: Four execution items pair with four validation items. The original plan has no prerequisites. `tests/test_run_evidence_completion.py::_sample_run_records` (34) supplies the frozen requirements, performed step and independent decisions. `agent_workflows/run_ledger_schema.py::VERIFIER_RESULTS` (126) accepts `satisfied`. The word `pass` fails schema validation. `tests/test_production_checks_trace.py::TestSpecPlanTraceVerifier.test_full_coverage_passes` (340) checks that a successful result actually exercised tracing. `tests/test_plan_readiness_recheck.py::StaleEscalationTests` (514) supplies a real amendment path.

### Step R3

- Checked: Preserve role checks, chain verification, record provenance, redaction, output integrity and independent verification. `agent_workflows/run_ledger_schema.py::validate_records` (523) checks increasing sequence numbers. Matching argument lists alone cannot establish that two commands belong to the same run or working directory. The amendment must preserve unanswered gates. Test on isolated records without credentials, network access or real terminal changes.

### Step R4

- Checked: `agent_workflows/run_evidence.py::validate_ledger_evidence` (912) prefixes evidence locations with the record index. Completion uses event sequence for ordering and also requires empty reasons. The two checks must share one retry decision. `agent_workflows/run_engine.py::RunEngine.complete_run` (472) computes completion again before the terminal write. The audit keeps original findings. The corrected blocker report retains its message shape. The tracing specification `72wad-nit19`, sections 3 and 6.2, supplies both namespaces and the qualification rule. `agent_workflows/review_findings.py::append_round_resolving_stale` (1712) needs the original row ID. No schema migration, new interface, external dependency or visual control is needed. The checklists now require successful cases and refusals, including mixed histories and an unchanged audit trail.

### Step R5

- Checked: Quality assurance needs isolated failures. Regression testers need valid ledgers and active tracing. Command users need an explanation of differing audit and completion results. Architects need one retry rule. Implementers need precise record identity. Script authors need stable fields and exit codes. New users need accurate blocker messages. Release owners need evidence for each of the four fixes.

### Step R6

- Checked: E-01 combines recovery of failed commands and reporting of corrections. E-02 and E-03 read unrelated records. E-04 joins four independent test setups.
- Split-Recommended: yes
- Proposed-Set: evtrace26
- Orchestrator-Scope: Account for BUG-13 through BUG-16 and the original action and validation pairs. Retain the next-release gate and verify combined results through the last child. Check that the audit coordinator tracks the replacement.
- Child-Plans:
  - 01. Fix per-command retry handling for completion and coordinator finalization (BUG-13, first part of E-01 and V-01). Give the evidence module, run command handler and documentation separate steps. Test strict audit, successful completion, mixed failures and refusal codes.
  - 02. After 01, report only active corrections in the completion result and run display (BUG-14, remainder of E-01 and V-01). Test ordering, repeated corrections and independent requirements. Update the verification guide.
  - 03. After 02, recognize only qualified specification identifiers in both checklists (BUG-15, E-02 and V-02). Test prose, complete tokens, coverage and unknown references with tracing active.
  - 04. After 03, match finding references across case variants in both readers and preserve original review IDs (BUG-16, E-03 and V-03). Test reporting and amendments. Run the combined regression and type checks for E-04 and V-04.

Recovery case is **split**. This is a strong recommendation. Each replacement owns its part of E-04 and V-04. Order the shared regression file edits and preserve the absence of external prerequisites. Require fresh reviews and human approval. The runner handles replacement and retirement separately.

### Step R7

- Checked: The bug audit coordinator `84hic-huh62` lists `executed:27tay-qot73`, the dependency on this plan's execution, and assigns all four defects to child 03. At replacement, verify that its dependency, tracking row, child table, completion entry and validation refer to the successor. All seven sibling scope declarations are separate. Child 01 edits the module that checks escalation. Child 02 edits the unified question reader. Use those interfaces without changing their contracts. No sibling claims the extra run command handler or documentation paths.

### Step S5

- Checked: No existing open questions, disguised approvals or decisions requiring human input. The plan requires strict direct validation and completion after a successful retry. These objectives determine which checks must agree. No finding is open or deferred.

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should the retry fix cover coordinator finalization? | Include the initial evidence check in the replacement. Preserve the independent audit. | Change only the displayed result or weaken the raw validator. | `agent_workflows/run_cli.py::_run_finalize` (2566), `docs/verification.md#Completion predicates` and `docs/evidence.md#Inspecting evidence`. | yes |
| D-2 | Can an identical command in a different directory count as recovery? | Require the same run and working directory as well as the same arguments. | Compare arguments alone. | `agent_workflows/run_evidence.py::build_tool_event` (332) records these fields. `agent_workflows/run_evidence.py::validate_evidence` (754) treats a wrong directory as invalid. | yes |
| D-3 | Which correction should a user see? | Retain the latest outstanding sequence and the existing message for each requirement. | List every correction or return only bare IDs. | `agent_workflows/run_evidence.py::evaluate_completion` (1014, 1157) and `agent_workflows/run_cli.py::_run_show` (1470). | yes |
| D-4 | Which tokens are traceable? | Use the established requirement and acceptance families. | Restrict matches to R and AC or accept any word. | Specification tracing contract `72wad-nit19`, sections 3.1, 3.2 and 6.2b. | yes |
| D-5 | Should the reported finding change case? | Normalize the comparison only. Preserve the stored ID. | Rewrite the returned ID. | `agent_workflows/review_findings.py::append_round_resolving_stale` (1712, 1718) joins by the original spelling. | yes |
| D-6 | Should all four fixes ship under one approval? | Recommend four replacement plans. | Keep one test action and one approval. | `.aw/system/workflows/plan-review/steps/r6-decomposition.md#Check R6: Decomposition and Splitting` and the independent outcomes in E-01 through E-04. | yes |

### Step S6

- Checked: The original identifiers, declared scope paths and dependencies are unchanged. Additional paths belong in the proposed replacements. Rechecked behavior and scope after revision.

### Pass 1

Rechecked the two completion callers, separate strict audit, correction output, qualified identifier rules, amendment identity, test commands and split coverage. No new ambiguity or decision arose. The split is still necessary.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | Decomposition | `.aw/records/plans/pending/20261231-bugaudit2-03-27tay-qot73-fix-run-evidence-retry-deadlock-spec-trace-prose-capture-and.ipd.md` "Reconcile retry and correction results in" (46), E-04 (70) | One action combines two independent completion changes. The test action spans four distinct behaviors. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | REPLAN | Strong recommendation. Split as described in Step R6 and keep each fix with its tests. |
| PR-002 | HIGH | UNDER-SCOPE | Finalization | `agent_workflows/run_cli.py::_run_finalize` (2566, 2588), `agent_workflows/run_cli.py::_run_verify_ledger` (1696) | The command refuses the historical failure before evaluating completion. A successful display could still leave the run unfinished. | C:Medium, U:Medium, S:Medium, F:Medium, Overall:Medium | FIXED | Require the successor to align finalization with completion, document the strict audit and test the terminal transaction and refusal codes. |
| PR-003 | HIGH | IN-SCOPE | Retry identity | `agent_workflows/run_evidence.py::evaluate_completion` (1040, 1130, 1195) | Updating only the predicate leaves failure reasons. A broad filter could hide unrelated errors or accept the same command in another directory. | C:Medium, U:Low, S:Medium, F:Medium, Overall:Medium | FIXED | E-01 and V-01 bind the exception to one recovered exit and verify mixed histories and independent evidence errors. |
| PR-004 | MEDIUM | UNDER-SCOPE | Corrections | `agent_workflows/run_evidence.py::evaluate_completion` (1015, 1157), `agent_workflows/run_cli.py::_run_show` (1470) | Checking only an empty list would allow an implementation that discards every blocker. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Require exact outstanding messages, repeated corrections and partial resolution across requirements. |
| PR-005 | HIGH | UNDER-SCOPE | Specification tracing | `agent_workflows/production_checks.py::_REQ_ID_RE` (848), `agent_workflows/production_checks.py::_compute_spec_trace_coverage` (1029, 1071, 1109) | The examples miss valid identifier families and validation citations. A specification exempt from tracing can pass without exercising the change. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | E-02 and V-02 require active tracing, complete tokens, positive coverage and precise unknown references in both checklists. |
| PR-006 | HIGH | UNDER-SCOPE | Finding identity | `agent_workflows/review_findings.py::_resolved_escalated_questions` (1592, 1616), `agent_workflows/review_findings.py::stale_escalated_findings` (1658), `agent_workflows/review_findings.py::append_round_resolving_stale` (1718) | One uppercase review example cannot prove original spelling survives the amendment or that a conflicting open question stays protected. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | E-03 and V-03 exercise both readers, reverse case, unresolved references and the appended round. |
| PR-007 | HIGH | UNDER-SCOPE | Regression coverage | `tests/test_run_evidence_completion.py::_sample_run_records` (34), `tests/test_production_checks_trace.py::TestSpecPlanTraceVerifier` (265), `tests/test_open_questions_gates.py::test_recheck_readiness_stale_findings_on_v2_escalation` (1269) | The listed test command omitted the existing behavior suites promised by the plan. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Retained registry checks and added completion, command, tracing, escalation and amendment tests and complete type checks. |
| PR-008 | MEDIUM | UNDER-SCOPE | Execution contract | `.aw/records/plans/README.md#Execution contract in every plan's gate` (523), `.aw/records/plans/pending/20261231-bugaudit2-03-27tay-qot73-fix-run-evidence-retry-deadlock-spec-trace-prose-capture-and.ipd.md#Findings` (82) | Five anchors failed resolution and the gate lacked question resolution and two-way scope reconciliation. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Repaired references and diagrams and restored the execution safeguards. |

### Step S7

- Checked: All four original defects retain validation obligations. Seven findings were corrected in the plan. PR-001 requires replanning. The gate verdict is **REJECT - NEEDS REPLAN** and readiness is **NO-GO**. No execution, approval or implementation test results are claimed.
