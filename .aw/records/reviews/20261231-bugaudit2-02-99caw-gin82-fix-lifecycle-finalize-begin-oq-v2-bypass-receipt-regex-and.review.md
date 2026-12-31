---
subject: 99caw-gin82
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/99caw-gin82.jsonl; use aw show 99caw-gin82; agents read .aw/AGENT_QUICKSTART.md -->

# Review of plan startup, finalization, questions, evidence and synchronization

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Goal and diagrams | Five function names and an unconditional restore. | Describe the user outcomes, shared checks and recovery branches. | Distinguish confirmed failure from a committed update. |
| Actions and validation | Several happy paths and one failed append. | Separate control cases, refusals, actual outputs and persistent effects. | Prove which check changed the result. |
| Findings and gate | Five abbreviated file references and an incomplete scope rule. | Use full anchors and explain finalization and scope reconciliation. | Make evidence and ownership verifiable. |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|

No unresolved wording questions remain.

### Step P

- Checked: The goal, diagrams, five action and validation pairs, defect table, scope, specification references and execution rules. Preserved identifiers, pending states and the original release obligation.

### Step T

- Checked: The proposed behavior, five declared files, three groups and five actions.
1. Yes. The changes affect which starts, completions, questions and receipts the commands accept.
2. Yes. The completion check assigns Git changes to the correct plan.
3. Yes. Four production modules cover independent operations and failure modes.
4. Yes. The original scope names four modules and a proposed regression file. It declares no specification changes.
5. Yes. A mistaken restore can lose changes and a broad exemption can hide missing work or unsafe evidence.

AW-TIER: complex

### Step R1

- Checked: The tracked plan, metadata, coordinator, four implementation modules, shared checks and six existing test modules. Author lint returned zero findings. The initial citation check could not resolve five of 25 references. Each symbol exists under the package directory. The new test file is an intended deliverable.

### Step R2

- Checked: Each action has one matching validation item. The plan declares no prerequisites. The reusable check follows lint and precedes prerequisite satisfaction. The legacy completion case needs empty scope in the receipt. The status commands share the question checker. The two receipt scans precede command extraction. A new action makes synchronization update the highest assigned number. Assigning an ID alone does not exercise that update.

### Step R3

- Checked: Trust boundaries for dependency errors, cross-plan commits, embedded paths and recovery writes. Keep verification of declared files and commit ancestry. Parse evidence as data. Check actual file operands even when a pattern is allowed. Preserve concurrent edits and the authoritative log. No credentials, external services, new permissions or user interface controls are needed.

### Step R4

- Checked: The default severity in `agent_workflows/artifact_core.py::Drift` (1708), the blocked dependency in `agent_workflows/check_engine.py::_evaluate_ipd_dependencies_impl` (11747), the foreign commit refusal in `tests/test_run_commit_contents.py::TestRunCommitContents.test_05_foreign_only_trailered_commits_fail_closed` (296), and the precedence test in `tests/test_open_questions_gates.py::test_resolved_v2_supersedes_legacy_blocking_block` (982). The evidence check at `agent_workflows/ipd_schema.py::execution_receipt_error` (2846) needs safe input and a concrete reference. The log commits at replacement. A later repair warning preserves that commit. Reuse the existing atomic writer and test observable outputs, failure, retry and compatibility. No migration, new syntax or specification change is needed. Passing the count check leaves independent delivery and verification concerns in E-01 and E-05.

### Step R5

- Checked: Quality assurance needs distinct positive and negative controls. Regression testers need real history and a failed real append after a successful preview. Interface users need actionable errors. Architects need one question checker and one recovery path. Implementers need reachable fixtures. Script authors need stable exit codes. New users need the correction command. Release owners need evidence for each defect before the next release.

### Step R6

- Checked: E-01 combines two independent gate changes. E-05 joins five unrelated test setups. Each defect can be implemented and validated separately.
- Split-Recommended: yes
- Proposed-Set: ipdguard26
- Orchestrator-Scope: Map all five defects and the original execution and validation pairs to the children. Preserve the next-release gate and confirm combined verification through the final child. Retarget the audit coordinator and the dependency plan's reference to the reusable start fix.
- Child-Plans:
  - 01. Fix reusable start severity handling (BUG-02, first part of E-01 and V-01). Test refusals before receipt creation, warnings, source stability and prerequisite satisfaction.
  - 02. After 01, fix commit ownership only for empty receipt scope (BUG-09, rest of E-01 and V-01). Test foreign, shared, unknown and declared paths and ancestry with real Git history.
  - 03. After 02, retain legacy question evidence and check it in the shared lint consumer (BUG-10, E-02 and V-02). Declare both modules. Verify both status spellings, date boundaries and resolution precedence.
  - 04. After 03, distinguish command patterns and labels from unsafe paths in both receipt scans (BUG-11, E-03 and V-03). Test token extraction and evidence safety.
  - 05. After 04, recover failed number updates in both synchronization branches (BUG-12, E-04 and V-04). Test retry, concurrent edits and post-commit warnings. Run the combined targeted, core and type checks for E-05 and V-05.

Recovery case is **split**. This is a strong recommendation. Each child owns its part of E-05 and V-05 in the proposed regression file. Serialize those edits and preserve the absence of external prerequisites. Require fresh review and human approval. The runner handles replacement and retirement separately.

### Step R7

- Checked: The audit coordinator `84hic-huh62` expects execution of this plan in its dependency, child table, completion row, E-02 and V-02. The dependency plan `60hix-pos26` names this plan for BUG-02. At replacement, verify these references against the new coordinator and responsible child, including any successor to the dependency plan. A retired plan cannot fulfill an execution requirement. The metadata child `21vay-mef19` owns separate lock work. No sibling owns the shared lint consumer. This review changes no sibling.

### Step S5

- Checked: No outstanding questions or human choices. The existing contracts settle the compatibility and failure cases. The split follows the review procedure. No finding is deferred or open.

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Which paths can be excluded? | Exclude foreign-only files for empty receipt scope. | Exclude them for every plan. | `tests/test_run_commit_contents.py::TestRunCommitContents.test_05_foreign_only_trailered_commits_fail_closed` (296) requires refusal for a declared file. | yes |
| D-2 | How should a duplicate question be checked? | Preserve structured resolution and pass legacy evidence to the shared format check. | Return two active questions or replace the structured owner. | `agent_workflows/ipd_lint.py::check_open_questions_list` (1585) owns enforcement. `agent_workflows/open_questions.py::unified_open_questions` (1138) owns precedence. | yes |
| D-3 | Which command text can be exempt? | Recognize only clear labels, literal text and the pattern operand. | Ignore the entire command. | The requested positive examples and `agent_workflows/ipd_schema.py::parse_action_receipt_tokens` (2738) require real file operands to stay checked. | yes |
| D-4 | When should recovery restore the plan? | Restore only after confirmed failure with no newer edit. | Always rewrite the original text. | `agent_workflows/artifact_meta.py::append` (13073, 13202) distinguishes failure from a committed change with a warning. | yes |
| D-5 | How should delivery be organized? | Split the five fixes and keep tests with each. | Keep the aggregate test action. | `.aw/system/workflows/plan-review/steps/r6-decomposition.md#Check R6: Decomposition and Splitting` and the two independently verifiable parts of E-01. | yes |

### Step S6

- Checked: No change to action or validation IDs, declared scope or dependencies. The additional consumer belongs in the replacement plan. Rechecked the revised checklist and scope boundaries.

### Pass 1

Checked compatibility controls, the two command spellings, both receipt checks, the required metadata target and the split mapping. No new question or structural ambiguity remains. The independent fixes still require replacement plans.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | Decomposition | `.aw/records/plans/pending/20261231-bugaudit2-02-99caw-gin82-fix-lifecycle-finalize-begin-oq-v2-bypass-receipt-regex-and.ipd.md` "Separate the two lifecycle fixes in the replacement plans." (50), E-05 (81) | E-01 combines reusable starts and one-off completion. E-05 combines five independent test setups. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | REPLAN | Strong recommendation. Split into the five plans in Step R6 with tests for each fix. |
| PR-002 | MEDIUM | UNDER-SCOPE | Start checks | `agent_workflows/ipd_lifecycle.py::begin` (2689, 2712, 2758) | A generic failed start can pass the proposed test without reaching the reusable severity check. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | E-01 and V-01 require valid initial lint, the precise finding, no receipt and separate satisfaction controls. |
| PR-003 | HIGH | IN-SCOPE | Commit ownership | `agent_workflows/ipd_lifecycle.py::_finalize_precheck_impl` (5364, 5370) | Unconditional subtraction can hide work missing from a plan with declared paths. | C:Medium, U:Low, S:Medium, F:Medium, Overall:Medium | FIXED | E-01 and V-01 restrict the exclusion to empty scope and retain declared and shared path checks. |
| PR-004 | HIGH | UNDER-SCOPE | Question enforcement | `agent_workflows/open_questions.py::unified_open_questions` (1024, 1138), `agent_workflows/status_set.py::validate_transition_allowed` (2031), `agent_workflows/ipd_lint.py::check_open_questions_list` (1585) | The merger lacks the enforcement flag. Returning both questions can reopen a resolved decision. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | E-02 and V-02 separate legacy diagnostics from effective status and assign the shared checker to the successor. |
| PR-005 | HIGH | IN-SCOPE | Receipt safety | `agent_workflows/ipd_schema.py::parse_action_receipt_tokens` (2738, 2747, 2764) | A second scan still rejects the examples. Masking a complete command would hide unsafe file arguments. | C:Medium, U:Low, S:Medium, F:Medium, Overall:Medium | FIXED | E-03 and V-03 require both scans to distinguish the pattern from file operands and preserve concrete tokens. |
| PR-006 | HIGH | IN-SCOPE | Recovery | `agent_workflows/ipd_authoring.py::run_sync` (1749, 1858), `agent_workflows/artifact_core.py::atomic_write` (871), `agent_workflows/artifact_meta.py::append` (13073, 13202) | Restoring normalized text can lose bytes, overwrite a newer edit or contradict a committed log. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | E-04 and V-04 require verbatim recovery, commit checks, conflict handling and retry evidence. |
| PR-007 | HIGH | UNDER-SCOPE | Failure tests | `agent_workflows/ipd_authoring.py::run_sync` (1689, 1706, 1753, 1862), `agent_workflows/artifact_meta.py::file_id6` (12871) | An ID-only update can skip the append. A failed preview never reaches recovery. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | V-04 requires a new action, a usable log and successful preview before both failure modes in both branches. E-05 includes regression controls. |
| PR-008 | MEDIUM | UNDER-SCOPE | Traceability | `.aw/records/plans/README.md#Execution contract in every plan's gate` (523), `.aw/records/plans/pending/20261231-bugaudit2-02-99caw-gin82-fix-lifecycle-finalize-begin-oq-v2-bypass-receipt-regex-and.ipd.md#Findings` (93) | Five source references failed resolution. The gate omitted question resolution and scope reconciliation. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Restored file anchors, diagrams, explicit gate conditions and the scope reconciliation steps. |

### Step S7

- Checked: All five defects retain execution and validation obligations. Seven findings were fixed in the plan. PR-001 requires a split. The gate verdict is **REJECT - NEEDS REPLAN** with **NO-GO** readiness. This review grants no approval and records no implementation or test execution.
