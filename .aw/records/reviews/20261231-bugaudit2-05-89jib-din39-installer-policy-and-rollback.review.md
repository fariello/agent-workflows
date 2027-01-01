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


## Round 2

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Goal, Checklist intro, E-03, E-05, Gate item 1 | Referenced Round 1's per-bug replacement split ("Give each a separate replacement plan"). | State the 3-child domain split under replacement Set `instguard26` and keep all five `E-*`/`V-*` obligations and `blocks_release: next` explicit. | Align plan prose with Round 2 Step R6 without losing any obligation. |
| E-01 items 1 & 5, V-01 | Omitted `UnicodeDecodeError` gap in `_read_json_mapping`, early `mkdir` in `persist_project_policy`, and companion attachment / multi-repo error isolation in `_run_install`. | State `FileNotFoundError` vs `UnicodeDecodeError`/non-regular-file/`PermissionError` handling, pre-side-effect validation, and per-target `ConfigError`/`PolicyError` isolation in `_run_install`. | Prevent silent tracebacks or partial side effects on corrupt `project.json`. |
| E-03 item 3, V-03(c) | Checked symlink escapes on restore destinations only; omitted symlinked backup entries and resolved in-repo Git paths. | Reject symlinked backup entries and symlinked removal/restore targets or ancestors, and pass resolved in-repo paths to Git. | Close rollback symlink-read/unlink and custom-root Git path gaps. |
| Scope check | Referred generically to sibling `cli.py` work without status. | Name sibling `60hix-pos26` (`reviewed`, `APPROVE WITH REVISIONS APPLIED`) and `84hic-huh62`. | Keep cross-plan coordination accurate. |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|

### Step P

- Checked: The full plan text, Mermaid diagrams, citations, and all five `E-*`/`V-*` pairs against `.aw/system/workflows/technical-writing/technical-writing.md` (including requirement 12). Every structural preservation constraint holds (front matter, H2 order, `E-*`/`V-*` IDs and `pending` states, blank receipts/evidence). No unresolved wording ambiguity remains.

### Step T

- Checked: Plan body, `aw show 89jib-din39 --history`, and declared `scope_paths` (7 work paths).
1. Yes. Changes installer CLI error handling, `aw upgrade-test` exit codes and `aw.agent/v1` compact evidence, and `docs/cli-output-contract.md#3. Exit Code Semantics`.
2. Yes. Guards `.aw/config/project.json` placement/backend policy, `.aw/.gitignore` rules, rollback file deletions/restores, and rehearsal sandbox cleanup reporting.
3. Yes. Bundles 7 defects across 5 production modules, 1 output-contract doc, and 10 targeted test suites (9 distinct implementation concerns when unbundled).
4. Yes. `scope_paths` declares 7 work paths (`agent_workflows/config.py`, `agent_workflows/engine.py`, `agent_workflows/install_wizard.py`, `agent_workflows/cli.py`, `agent_workflows/upgrade_rehearsal.py`, `tests/test_installer_and_config_bugs_bugaudit2.py`, `docs/cli-output-contract.md`).
5. Yes. A mistake can wipe `project.json`, delete wrong files during `prune_stale` or `run_rollback`, discard the last backup on failed rollback, or emit false-clean exit codes in CI/automation.

AW-TIER: complex

### Step R1

- Checked: Ran `aw check citations` (49 checked, 0 unresolved) and statically verified every cited symbol and behavior against repository source and tests: `agent_workflows/config.py::_read_json_mapping` (L949), `_write_json_mapping_atomic` (L961), `stamp_artifact_ids_mode_on_install` (L3735), `sync_cutovers_on_install` (L2270); `agent_workflows/migrations/chain.py::read_metadata_schema` (L142); `agent_workflows/engine.py::plan_project_json_update` (L5372), `_check_direct_federation_prewrite` (L9958), `_persist_direct_federation_name` (L9993), `_install_into_repo_impl` (L10110), `_run_repo_roots` (L10557), `_ensure_aw_gitignore` (L9478), `prune_stale` (L3313), `_system_member_destination` (L2523), `_is_clean_relative_posix` (L2464), `run_rollback` (L5540), `git_run` (L2253); `agent_workflows/install_wizard.py::persist_project_policy` (L1371); `agent_workflows/cli.py::_run_install` (L15310); `agent_workflows/upgrade_rehearsal.py::cmd_new` (L1384), `cmd_clean` (L1591), `clean` (L1244), `_emit_agent` (L1320); `agent_workflows/result_types.py::CommandResult.to_agent_record` (L356); `agent_workflows/agent_schema.py::sanitize_evidence_item` (L191); `agent_workflows/project_schema.py::check_federation_backend_supported`; `docs/cli-output-contract.md#3. Exit Code Semantics`; specs `76yeh-wib20` AC-6 and `13yeb-tub67` AC-16; and `DECISIONS.md` D85. Found concrete code-level omissions recorded as PR-202 and PR-203.

### Step R2

- Checked: E/V 1:1 bijection (`E-01`..`E-05` to `V-01`..`V-05`), `scope_paths`, `item_dependencies` (`none`), `blocks_release: next`, execution contract in gate, runtime-demonstration reachability, and `aw ipd lint --phase author --agent` (exit 0, conforming). Verified `agent_workflows/agent_schema.py::sanitize_evidence_item` (L201-202) renders numeric `Evidence(key="removed", value=1)` as `"removed:1"` in compact `aw.agent/v1` output, and verified `tests/test_installer.py::InstallCorrectnessTests.test_rollback_survives_corrupt_created_files_record` (L2316) asserts no `JSONDecodeError` without pinning exit `0`, so returning nonzero on an unusable `.created-files.json` does not conflict with existing tests.

### Step R3

- Checked: Trust-boundary validation on `project.json` (no content leakage in diagnostics; `UnicodeDecodeError`, non-regular files, and `PermissionError` handled fail-closed), federation backend restriction (`check_federation_backend_supported` returns `federation-unsupported-backend:unknown` on `None`/empty), rollback path containment against traversal, symlinked backup entries, and symlinked removal/restore targets/ancestors (PR-203), and unchanged rehearsal sandbox marker gate in `agent_workflows/upgrade_rehearsal.py::clean` (L1260).

### Step R4

- Checked: Atomicity (`_write_json_mapping_atomic`), pre-side-effect validation in `persist_project_policy` and `_run_install` (PR-202), idempotent `.aw/.gitignore` ordering, `prune_stale` physical/Git parity, `run_rollback` `SystemExit` handling and backup retention, `upgrade_rehearsal` exit/evidence parity across human/`--json`/`--agent`, and `docs/cli-output-contract.md#3. Exit Code Semantics` sync. Right-sizing check: 5 E-items and 7 work paths mask 9 distinct implementation concerns and ~45 behavioral verification scenarios across 3 unrelated domains (`E-01` spans 4 files; `E-03` bundles 3 unrelated bugs with distinct fixtures), triggering R6 decomposition comparison.

### Step R5

- Checked: Evaluated through all eight personas (QA/QC, Testing and regression, UI/UX, Architect, Software engineer, Power user, Novice, Stakeholder). QA/QC and Testing require isolated regression fixtures per domain rather than one overloaded checklist; Architect and Software engineer flag companion-attachment ordering in `_run_install` (PR-202) and rollback symlink/Git-path gaps (PR-203); Power user and Automation require `--json`/`--agent` exit parity and stdout hygiene (`cmd_new` size notice off machine stdout); Stakeholder retains `blocks_release: next` across all 7 bugs.

### Step R6

- Checked: Compared (A) keeping the submitted 5-item plan (unexecutable as submitted and packs 3 unrelated bugs into `E-03` and 4 files into `E-01`), (B) unbundling in place into 9 E-items across 7 work paths and 3 unrelated domains (exceeds the 8-item scrutiny threshold, retains high modest-executor omission risk across ~45 test cases, couples BUG-26..29 to `cli.py` contention with `60hix-pos26`, and forces rollback fault-injection retries to block independent fixes), (C1) Round 1's 8-child split `installguard` (over-fragmented with an unjustified test-only Child 08 and artificial triple serialization of BUG-23..25 and BUG-26..28), and (C2) a 3-child domain split under `instguard26` where each child owns its code, tests, and verification at 4-5 E-items and 2-5 work paths.
- Split-Recommended: yes
- Proposed-Set: instguard26
- Orchestrator-Scope: Coordinate replacement Set `instguard26`, preserve `blocks_release: next` and all seven bug assignments (`BUG-23` through `BUG-29`), map original `E-01`..`E-05` 1:1 in `## Split coverage`, and track Orders 01 through 03 to execution before superseding `89jib-din39`. Put all code, docs, and tests in children.
- Child-Plans:
  - 01 Independent. Policy and direct federation integrity (`BUG-23`, `BUG-24`, `BUG-25`; owns original `E-01` and `E-02` plus their behavioral regression tests, targeted suites, and `mypy`). Scope: `agent_workflows/config.py`, `agent_workflows/engine.py`, `agent_workflows/install_wizard.py`, `agent_workflows/cli.py`, and `tests/test_policy_federation_integrity_bugaudit2.py` (proposed).
  - 02 Independent (no semantic prerequisite on 01; runner per-path leasing handles shared `engine.py`). Installer `.aw/.gitignore` ordering, `prune_stale` override destination, and `run_rollback` validation, symlink containment, and retry safety (`BUG-26`, `BUG-27`, `BUG-28`; owns original `E-03` plus its behavioral regression tests, targeted suites, and `mypy`). Scope: `agent_workflows/engine.py` and `tests/test_installer_gitignore_prune_rollback_bugaudit2.py` (proposed).
  - 03 Waits on `executed:<01>` and `executed:<02>`. Upgrade rehearsal CLI exit/evidence contract (`BUG-29`), shared `docs/cli-output-contract.md#3. Exit Code Semantics` update (covering invalid-policy recovery from 01, incomplete-rollback recovery from 02, and rehearsal exit/count contract from 03), BUG-29 regression tests, and combined cross-suite, `mypy`, and full `python3 -m pytest` validation (owns original `E-04` and `E-05`). Scope: `agent_workflows/upgrade_rehearsal.py`, `docs/cli-output-contract.md`, and `tests/test_upgrade_rehearsal_contract_bugaudit2.py` (proposed).

Recovery case **split** (recommendation strength: `strong`). Compared to Round 1's 8-child `installguard`, `instguard26` eliminates the test-only child and artificial serialization while preserving clean single-owner `agent_workflows/split_coverage.py::check_obligation_map` rows (`E-01` -> 01, `E-02` -> 01, `E-03` -> 02, `E-04` -> 03, `E-05` -> 03), keeping each child at 4-5 E-items and 2-5 work paths.

### Step R7

- Checked: Cross-checked audit coordinator `84hic-huh62` (Order 00, `reviewed`, assigns `BUG-23`..`BUG-29` to `89jib-din39` in `E-05`/`V-05`) and sibling `60hix-pos26` (Order 01, `reviewed` with `APPROVE WITH REVISIONS APPLIED`, touches dependency commands and host planning alias in `agent_workflows/cli.py`). Only Order 01 of `instguard26` touches `agent_workflows/cli.py` (`_run_install`), isolating Orders 02 and 03 from `cli.py` merge contention. Verified `instguard26` is unused across `.aw/records/`.

### Step S5

- Checked: No open human decisions, no disguised prose preconditions (`IPD-Q502`), and no `attended: required` live interaction needed. All 4 findings are either fixed in place (PR-202..PR-204) or classified `REPLAN` (PR-201, recovery case `split`). Recorded one reversible evidence-based decision (`D-1`).

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How many child plans should replace `89jib-din39`? | 3 domain-focused children under `instguard26` (each owning its own tests; Order 03 owning BUG-29, shared doc contract, and combined validation after 01 and 02). | Keep 1 monolithic plan (9 unbundled E-items); keep Round 1's 8-child split `installguard` (test-only child 08 and triple serialization). | `.aw/system/workflows/plan-review/steps/r6-decomposition.md#Shared grouping rule` and `agent_workflows/split_coverage.py::check_obligation_map`. | yes |

### Step S6

- Checked: In-place edits tightened E-01, E-03, E-05, V-01, V-03, Goal, Scope check, and Gate without adding/removing `E-*`/`V-*` items or changing `scope_paths` or `item_dependencies`. Re-verified all edited prose against the technical writing standard and code evidence. No further pass needed.

AW-REVIEW: DONE

### Step S7

- Checked: PR-202, PR-203, and PR-204 are fixed in place; PR-201 records `REPLAN` (recovery case `split`, Set `instguard26`). No finding is left `OPEN` or `DEFERRED`. Verified `aw ipd lint --phase review-finalize --agent` and `aw check citations` pass cleanly before recording the Round 2 gate review event (`REJECT - NEEDS REPLAN`, `no-go`, `complex`) and transitioning status to `reviewed`.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-201 | HIGH | IN-SCOPE | R6 decomposition | `.aw/records/plans/pending/20261231-bugaudit2-05-89jib-din39-prevent-config-wipes-on-corrupt-project-json-and-fix-install.ipd.md#Detailed Implementation Checklist (TODO)` (45-84) | Plan bundles 7 defects (9 unbundled implementation concerns and ~45 test cases) across 3 unrelated domains, coupling independent fixes to `cli.py` contention and `run_rollback` retry risk; Round 1's 8-child split over-fragmented the work with a test-only child. | C:Medium; U:Low; S:Low; F:Medium; Overall:Medium | REPLAN | Strong recommendation: split into 3 domain-focused child plans under replacement Set `instguard26` as specified in Round 2 Step R6, preserving `blocks_release: next` and all 7 bug obligations. |
| PR-202 | HIGH | UNDER-SCOPE | Policy validation and side-effect ordering | `agent_workflows/config.py::_read_json_mapping:949-958`, `agent_workflows/install_wizard.py::persist_project_policy:1440-1510`, `agent_workflows/cli.py::_run_install:15727-15795` | `_read_json_mapping` leaves `UnicodeDecodeError` uncaught and `is_file()` swallows `PermissionError`/non-regular files; `persist_project_policy` creates directories before validating `project.json`; `_run_install` runs companion attachment before `persist_project_policy` and lacks per-target `ConfigError`/`PolicyError` handling. | C:Low; U:Low; S:Low; F:Medium; Overall:Medium | FIXED | Tightened E-01 items 1 & 5 and V-01 to require strict `FileNotFoundError` vs `UnicodeDecodeError`/non-regular-file/`PermissionError` handling, pre-side-effect validation, and per-target error isolation in `_run_install`. |
| PR-203 | MEDIUM | UNDER-SCOPE | Rollback symlink containment and Git path | `agent_workflows/engine.py::run_rollback:5591-5634` | `run_rollback` does not reject symlinked entries inside the backup directory or symlinked removal/restore targets, and passes logical `rel` instead of the target's resolved in-repo path to Git. | C:Low; U:Low; S:Medium; F:Low; Overall:Medium | FIXED | Updated E-03 item 3 and V-03(c) to reject symlinked backup entries and symlinked targets/ancestors and pass the resolved in-repo path to Git when `_is_dest_in_repo` holds. |
| PR-204 | LOW | IN-SCOPE | Cross-plan consistency and split alignment | `.aw/records/plans/pending/20261231-bugaudit2-05-89jib-din39-prevent-config-wipes-on-corrupt-project-json-and-fix-install.ipd.md#Detailed Implementation Checklist (TODO)` (64), `.aw/records/plans/pending/20261231-bugaudit2-05-89jib-din39-prevent-config-wipes-on-corrupt-project-json-and-fix-install.ipd.md#Scope check` (127) | E-03 carried Round 1's per-bug split directive contradicting the 3-child domain split, and Scope check omitted sibling `60hix-pos26`'s reviewed status. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Aligned Goal, Checklist intro, E-03, E-05, Scope check, and Gate with the 3-child `instguard26` split and `60hix-pos26`'s current state. |
