---
subject: 89jib-din39
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/89jib-din39.jsonl; use aw show 89jib-din39; agents read .aw/AGENT_QUICKSTART.md -->

# Plan review of installer policy, recovery and rehearsal output

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Goal and diagrams | The failure branch led to a write. | Separate refusal, initialization, preview and update. Show the components that use policy. | A read failure must preserve the file. |
| Findings and execution steps | Seven references lacked the package directory. Some steps used shorthand for storage and identifiers. | Cite full symbols and explain the storage rule, identifiers and cutover dates. | Distinguish direct calls, wizard persistence and preview. |
| Verification and gate | A test summary stood in for evidence of each behavior. | Give each defect explicit controls, limits and recovery checks. State who finalizes a replacement. | Preserve all seven obligations and keep review separate from execution. |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|

### Step P

- Checked: The entire submitted plan, its findings and diagrams against the technical writing standard. No unresolved wording question remains. All five action and validation pairs retain pending states and blank receipts.

### Step T

- Checked: The original plan and its declared scope as shown by `aw show 89jib-din39`.
1. Yes. Scripts depend on exit status and the cleanup count. Users depend on policy preservation.
2. Yes. Policy controls records placement. Cleanup reports on sandbox removal. The sandbox authorization rules must stay intact.
3. Yes. Five actions in three groups cover independent installation, recovery and command behaviors.
4. Yes. The original four paths missed the wizard, the install command handler and documentation. The revised declaration includes them.
5. Yes. A failed read or restore can lose the user's policy or the last backup.

AW-TIER: complex

### Step R1

- Checked: The seven assessment claims against the writers, metadata reader, preview caller, destination resolver, rollback, rehearsal handlers and renderer. The initial citation check reported seven unresolved references among 29 checks. All seven symbols exist in the package. The new regression module is proposed. The assessment label identifies provenance. The findings here rely on repository evidence.

### Step R2

- Checked: The five execution and validation pairs, declared paths, dependencies, release gate and evidence requirements. Initial author lint exited 0 with a followability advisory (IPD-Z603). A direct install can reject invalid policy in `agent_workflows/migrations/chain.py::read_metadata_schema` (142) before either writer runs. The regression cases must exercise the writers directly. Checking for a leftover temporary file after success would miss the old rename. A pre-existing sentinel distinguishes that case.

### Step R3

- Checked: Policy and storage validation before writes, validation at persistence, path containment for removals and restores, safe retry, registry effects and unchanged sandbox authorization. Use synthetic policies and disposable targets. Do not log policy contents or add paths to the compact count. No new credentials, connections, database or privileged operations are required.

### Step R4

- Checked: Missing and malformed inputs, metadata validation, unique temporary files, preview parity, Git rule precedence, physical destinations, incomplete recovery and output serialization. The existing atomic writer prevents temporary-name collisions. It cannot protect separate read and write operations against other writers. The plan makes no such guarantee.

The guiding principles apply through repair and accurate diagnostics (1 to 3), recorded evidence (4 and 5), reuse of shared readers, writers and renderers (6 to 8), focused replacement work (9), reversible failure handling (10), deterministic checks (11), plain language (12 and 13), unchanged severity display (14), protection against accidental damage (15) and behavioral tests (16). The command surfaces have no graphical interaction changes.

### Step R5

- Checked: Quality control and regression coverage distinguish direct helper failures from earlier refusals. Operator and novice checks require actionable recovery and an honest failure status. Architecture and engineering checks track the first write and the final renderer. Automation checks parse actual output. The release owner retains a gate on all seven fixes.

### Step R6

- Checked: E-01 combines two policy entry points with preview. E-02 has one naming contract. E-03 combines three independent operations with distinct test fixtures. E-04 has one command output contract. E-05 needs evidence from every repair. Changing labels or expanding the existing checks alone cannot give the independent operations their own execution and validation boundaries.
- Split-Recommended: yes
- Proposed-Set: installguard
- Orchestrator-Scope: Preserve the next-release gate and all seven defect assignments. Track the children, their dependencies, combined checks and the handoff to the original audit coordinator. Put all implementation and testing in children.
- Child-Plans:
  - 01 Protect both configuration writers and direct engine preview and apply for BUG-23 and BUG-24. Establish the shared strict read and test fresh, legacy and invalid inputs.
  - 02 Complete E-01 after 01. Protect wizard persistence and installation error reporting. Verify policy preservation across both entry points and preview parity.
  - 03 Own E-02 after 02. Validate direct federation naming before writes and at persistence, including backend refusal and registry tests for BUG-25.
  - 04 Repair Git ignore ordering and verify actual ignored and trackable files on fresh and existing installs for BUG-26.
  - 05 Correct stale file selection, backup and removal across physical roots and Git tracking for BUG-27.
  - 06 Complete E-03 after 04 and 05. Repair rollback validation, backup retention and retry for BUG-28. Verify the three installer repairs together.
  - 07 Own E-04. Fix rehearsal results and compact removal evidence for BUG-29. Document the exit and recovery contracts with the other repair owners.
  - 08 Own E-05 after all repairs. Complete the shared regression module with combined installation and recovery tests. Run all targeted, core and static checks.

Recovery case **split**. The recommendation is strong. Sequence edits to the shared engine and test module. Use the owners 02, 03, 06, 07 and 08 for the five original actions in order. Give each original action one coverage row and make its owner verify the contributions of prerequisite children. This satisfies the single-row requirement in `agent_workflows/split_coverage.py::check_obligation_map` (376). No deferred work or open questions require transfer. The separate split step owns replacement, dependency transfer and retirement. Each replacement needs review and human approval.

### Step R7

- Checked: The audit coordinator `84hic-huh62` assigns BUG-23 through BUG-29 to this child in its fifth tracking row and requires execution and validation. This child has no prerequisite plans, source backlog or source specification. The other seven assignments do not supply an implementation prerequisite. The planning shortcut and dependency command changes in `60hix-pos26` concern different functions in the command module. Reconcile that shared path and update the coordinator's tracking row, dependency, completion criterion and verification with the replacement. Keep the release gate on the work.

### Step S5

- Checked: The plan, its metadata and approval conditions contain no unresolved owner decisions. No live user interaction is needed. The split follows the review rule and does not discard any requested behavior.

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Where must policy preservation start? | Cover the wizard and direct engine paths. | Guard only late updates. | `agent_workflows/cli.py::_run_install` (15787, 15822) persists policy before engine installation. | yes |
| D-2 | Which repositories receive new identifiers by default? | Fresh installs with neither policy nor legacy records. | Every missing policy. | Identifier specification `76yeh-wib20` AC-6 and `tests/test_install_id10_default.py::test_legacy_repo_install_does_not_stamp_id10` (466). | yes |
| D-3 | What can cleanup tests observe? | The removal count as numeric evidence in the existing compact format. | Assert on summary prose or change the shared renderer. | `agent_workflows/result_types.py::CommandResult.to_agent_record` (356) and `agent_workflows/agent_schema.py::sanitize_evidence_item` (191) encode numeric evidence. | yes |
| D-4 | How should a damaged removal record affect recovery? | Warn, skip listed removals, restore safe backups and retain the incomplete run. | Iterate a partial list or report full success. | Installation decision D85, `agent_workflows/engine.py::run_rollback` (5583) and the backup retention goal. | yes |
| D-5 | Can one plan verify the repairs independently? | Give independent changes their own plans and preserve combined verification. | Keep the five aggregate actions. | Plan review specification `34var-nim29` Section 10 and the engineering rubric's independent test criterion. | yes |

### Step S6

- Checked: The scope additions and dependency between E-01 and E-02 required another pass. The revised plan keeps all original actions. No second scope change, new owner decision or structural ambiguity arose.

### Pass 2

Rechecked proofreading, tier, references, execution and validation, security, engineering, personas, decomposition, related plans and questions. The proposed evidence now reaches real write and output paths. The seven corrections still need independent replacement work.

AW-REVIEW: DONE

### Step S7

- Checked: All bounded findings were corrected in the plan. The remaining finding requires a split. No finding was left open or deferred. The review does not authorize execution.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | BLOCKER | UNDER-SCOPE | First policy write | `agent_workflows/cli.py::_run_install` (15787), `agent_workflows/install_wizard.py::persist_project_policy` (1458, 1578) | The wizard can lose unreadable policy before the engine runs. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | Included wizard validation, atomic writes, error reporting and explicit reset controls. |
| PR-002 | HIGH | IN-SCOPE | Policy and preview | `agent_workflows/config.py::_read_json_mapping` (949), `agent_workflows/engine.py::plan_project_json_update` (5391), `agent_workflows/engine.py::_install_into_repo_impl` (10356) | The diagram led from failure to writing. A direct install test could pass before exercising either writer. | C:Low, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | Separated invalid, absent and valid policy. Required read-only preview, direct tests, replacement failure and fresh installation controls. |
| PR-003 | HIGH | UNDER-SCOPE | Federation | `agent_workflows/engine.py::_check_direct_federation_prewrite` (9973), `agent_workflows/engine.py::_persist_direct_federation_name` (10004) | One malformed installation case misses a later read failure and storage restrictions. | C:Low, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | Required early and late checks, supported storage, retained peers and registration controls. |
| PR-004 | MEDIUM | IN-SCOPE | Git ignores | `agent_workflows/engine.py::_ensure_aw_gitignore` (9540) | Inserting a missing rule leaves existing misplaced rules active. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Require repair of partial and misordered files, Git behavior and a second unchanged run. |
| PR-005 | HIGH | UNDER-SCOPE | Stale files | `agent_workflows/engine.py::prune_stale` (3352, 3432) | A directory override alone does not ensure Git removes the selected file. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | Check backups, index and distinct files at default and override destinations. |
| PR-006 | BLOCKER | UNDER-SCOPE | Rollback | `agent_workflows/engine.py::run_rollback` (5591, 5623, 5634), `agent_workflows/engine.py::git_run` (2270) | String elements can still name unsafe paths. Directory and Git failures bypass the proposed error handling. | C:Medium, U:Low, S:Medium, F:Medium, Overall:Medium | FIXED | Require complete list validation, safe restores, failure status, backup retention and retry checks. |
| PR-007 | HIGH | IN-SCOPE | Rehearsal output | `agent_workflows/upgrade_rehearsal.py::cmd_clean` (1637), `agent_workflows/result_types.py::CommandResult.to_agent_record` (356) | The proposed summary assertion cannot observe the compact record. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Expose the true count through evidence. Check parsed results, exit parity and documented behavior. |
| PR-008 | MEDIUM | UNDER-SCOPE | References and validation | `.aw/records/plans/pending/20261231-bugaudit2-05-89jib-din39-prevent-config-wipes-on-corrupt-project-json-and-fix-install.ipd.md#Findings` (102), `.aw/records/plans/README.md#Execution contract in every plan's gate` (523) | Seven references failed. The plan omitted relevant test suites and scope reconciliation. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Repaired anchors, expanded behavioral checks and restored the execution contract. |
| PR-009 | HIGH | IN-SCOPE | R6 decomposition | `.aw/records/plans/pending/20261231-bugaudit2-05-89jib-din39-prevent-config-wipes-on-corrupt-project-json-and-fix-install.ipd.md#Detailed Implementation Checklist (TODO)` (51, 70, 90) | One action bundles Git rules, stale-file deletion and rollback. The policy and regression actions also span independent checks. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | REPLAN | Strong recommendation to split as specified in Step R6. Retain all seven fixes and the release gate. |
