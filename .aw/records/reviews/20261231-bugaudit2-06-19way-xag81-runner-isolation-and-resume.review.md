---
subject: 19way-xag81
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/19way-xag81.jsonl; use aw show 19way-xag81; agents read .aw/AGENT_QUICKSTART.md -->

# Plan review of runner isolation, prompt execution and session continuity

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Goal and diagrams | A list of modules and fixes. | Describe the effects on operators. Separate session handoffs from verification packets. | The records have different purposes and different validation rules. |
| Findings | Eight short references did not resolve. | Use repository-relative symbols and identify the roster portion of the shared finding. | Make responsibility and evidence checkable. |
| Actions and validation | Several success checks covered unrelated changes. | State the failure, control and expected observation for each requirement. | A test can pass without exercising a failing path. |
| Gate | The declared paths omitted existing tests and the guide. | Record the paths and the review and approval requirements for replacement work. | Retain the original obligations without claiming execution. |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|

### Step P

- Checked: All sections against the writing standard. Preserved all eight defect assignments, five action and validation pairs, pending states and blank receipts. No editorial questions remain.

### Step T

- Checked: The submitted actions and the seven original paths shown by `aw show 19way-xag81`.
1. Yes. Exit status, stored prompts and the conditions for preserving sessions affect callers.
2. Yes. The plan concerns workspace writes, integration checks and cross-worktree session isolation.
3. Yes. Six source modules and three task groups span eight distinct repairs.
4. Yes. The proposed tests alone missed existing fixtures and operator guidance. The revised scope adds these paths.
5. Yes. A wrong decision could accept a failed write, merge unresolved markers, or remove session ownership information.

AW-TIER: complex

### Step R1

- Checked: The assessment claims against all six modules, shared runner logic, tests and related records. Initial citation checking reported eight unresolved references among 25 checks. The symbols exist in the package. The regression file is proposed. The shared helper returns a changed flag, not an event. A redundant model override appends no event.

### Step R2

- Checked: Each action has a matching check. The original V-05 required only aggregate output. The revised checks name the failure and control cases. Use the default research dispatch for the overlap test. The existing parallel test substitutes the entire turn in `tests/test_research_run.py::test_research_run_three_models_parallel_and_synthesis_publishes_set` (178, 221). The direct gate accepts several lanes while `agent_workflows/runner_shared.py::integrate_lane_branch` (12026) supplies one. Packet callback evidence comes from the isolated session test double.

### Step R3

- Checked: Process arguments, sandbox propagation, output separation, host cleanup, target containment, session ownership and packet parsing. Never infer a write from an inaccessible baseline. A packet digest detects inconsistent contents and cannot establish sender identity. No new authentication or external service is involved. The existing Kiro isolation specification `72zaw-gop28` R-03 requires the same worktree and host and preservation of the session's private directory.

### Step R4

- Checked: Temporary file ownership, failure cleanup, output ordering, changed and committed files, validation order, canonical serialization, status handling and prior session history. Concurrent roster saves must publish intact documents. This does not establish that simultaneous edits to different roster names are merged.

The guiding principles apply through direct fixes and accurate operator guidance (1 to 3), durable evidence and state (4 and 5), existing shared helpers and portable fixtures (6 to 8), separate actions (9), containment and recovery (10), deterministic behavioral checks (11 and 16), clear decisions and prose (12 and 13), unchanged severity presentation (14) and protection from accidental errors (15).

### Step R5

- Checked: Quality and regression reviewers need the real adapter boundary and both positive and negative controls. Operators and new users need a reason for refusal and a safe rerun instruction. Engineering and architecture checks cover process lifetime, storage and event ownership. Automation needs accurate exits and unchanged output routing. The release owner needs all eight obligations retained.

### Step R6

- Checked: E-01 combines file replacement and parallel process management. E-02 addresses one host decision. E-03 combines Git diff and base checks with independent packet serialization. E-04 combines prompt policy with two hosts' state persistence. E-05 depends on all eight repairs. One aggregate result cannot prove those separate behaviors.
- Split-Recommended: yes
- Proposed-Set: runnerguard
- Orchestrator-Scope: Track the roster portion of BUG-22 and BUG-30 through BUG-36. Preserve the next-release gate, the audit coordinator's completion checks and the storage plan's roster reference. Put all implementation and combined checks in children.
- Child-Plans:
  - 01 Repair roster replacement for BUG-22 using the shared atomic writer. Test overlapping saves, failure cleanup and compatibility.
  - 02 Complete E-01 after 01. Isolate default research host output for BUG-30. Adapt the transport fixture and verify concurrent reports, exit handling and cleanup alongside roster tests.
  - 03 Own E-02. Require current-turn workspace evidence for BUG-31. Update the Antigravity parity fixture and exercise actual writes, refusals and warnings.
  - 04 Correct added conflict lines and every selected base for BUG-32 and BUG-33 in separate steps. Verify typed refusals and validation order.
  - 05 Complete E-03 after 04. Verify the canonical packet digest for BUG-34, exercise malformed input and callback refusal, and rerun the integration checks.
  - 06 Enforce terminal status for tracked file and positional prompt sources for BUG-35. Cover override and untracked controls.
  - 07 Complete E-04 after 06. Correct Kiro and Codex binding retention for BUG-36. Check persisted state and isolation. Verify the prompt controls and update the runner guide with the Antigravity and prompt owners.
  - 08 Own E-05 after all repairs. Complete the combined regression module, verify all eight behaviors and run the targeted, core and type checks.

Recovery case **split**. This recommendation is strong. Use one coverage row per original action with owners 02, 03, 05, 07 and 08 respectively. Each owner must verify the contributions of its prerequisites. Sequence changes to the shared regression module and recheck the combined result. The split step owns replacement, link transfer and retirement. Each replacement requires fresh review and human approval.

### Step R7

- Checked: The audit coordinator `84hic-huh62` requires this child to deliver the roster repair and BUG-30 through BUG-36. The storage child `21vay-mef19` owns only the lane owner portion of BUG-22 and names this plan as the carrier for rosters. During replacement, reconcile that carrier with the new roster owner and the coordinator's sixth row, dependency, completion and validation references with the new orchestrator. The other audit children supply no prerequisite. The plan has no source backlog, source specification or prerequisite edge to transfer.

### Step S5

- Checked: No unresolved human preference, authority, resource or live interaction is required. The review rules require decomposition. Existing evidence resolves the implementation constraints without granting permission to execute.

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should rosters be published? | Reuse the existing atomic JSON writer with the same payload. | Duplicate the temporary file code. | `agent_workflows/runner_shared.py::atomic_write_json` (1107) already sorts keys, closes the unique file, replaces and cleans up. | yes |
| D-2 | Where should parallel output be isolated? | At each default adapter's process boundary. | Serialize turns or change every host's output routing. | `agent_workflows/prompt_run.py::_prompt_adapter_for` (199) selects four adapters. `agent_workflows/research_run.py::run_research_command` (1661) requires overlapping turns. | yes |
| D-3 | Which rejected writes can count as successful? | Keep the warning only for a demonstrated workspace creation or content change. | Accept a timestamp, a path or a final dirty status alone. | Original false-error report `77xif-mud68` requires a landed write. The earlier runner port `15ceh-vom86` E-03 used existence as its proxy. BUG-31 corrects that proxy. | yes |
| D-4 | Which event authorizes clearing bindings? | Only a new clearing handoff. | Read the last historical entry or the option change flag. | `agent_workflows/runner_shared.py::apply_resume_host_and_model_switch` (26554, 26573) appends an entry only for a real switch. | yes |
| D-5 | Should the work remain one child? | Split independent changes while retaining combined verification. | Keep five aggregate actions. | The review specification `34var-nim29` Section 10 and the independent test boundaries in E-01, E-03 and E-04. | yes |

### Step S6

- Checked: Revised scope and test assumptions required a second pass. The follow-up check found no new scope change, dependency or unanswered decision.

### Pass 2

Rechecked proofreading, tier, references, executability, security, engineering, personas, decomposition, sibling ownership and questions. Distinguished a failed validator result from the exception raised by the test double. The final scope has ten paths across the proposed replacements. The structural size advisory reflects the combined plan.

AW-REVIEW: DONE

### Step S7

- Checked: The eight bounded findings were corrected in the plan. Decomposition remains required. No open or deferred finding needs an escalation. The original actions remain unexecuted.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | Roster publication | `agent_workflows/research_run.py::save_rosters` (155), `agent_workflows/runner_shared.py::atomic_write_json` (1107) | Cleanup before replacement can remove the source. Concurrent success alone misses incomplete data. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Reuse the atomic writer. Check whole documents, overlapping replacements and failure cleanup. |
| PR-002 | HIGH | UNDER-SCOPE | Parallel output | `agent_workflows/research_run.py::_default_host_turn_runner` (840), `tests/test_research_run.py::test_default_host_turn_runner_translates_exit_prompt_transport_ok` (897) | An in-process substitute cannot test child isolation or prove report and exit handling. | C:Medium, U:Low, S:Medium, F:Medium, Overall:Medium | FIXED | Require overlapping offline host processes, isolated output, transport parity and cleanup. |
| PR-003 | HIGH | IN-SCOPE | Write classification | `agent_workflows/runners/agy.py::_is_sandboxed_repo_write_rejection` (2607), `tests/test_runner_parity_capabilities.py::TestAgyWriteToFileRejectionClassification.test_benign_in_workspace_existing_file_downgrades_to_rc_0` (1189) | Timestamps can falsely confirm an untouched file. The existing positive test performs no write during the turn. | C:Medium, U:Low, S:Medium, F:Medium, Overall:Medium | FIXED | Compare against pre-launch state. Retain the negative case and make the fake host write in the positive case. |
| PR-004 | HIGH | UNDER-SCOPE | Integration | `agent_workflows/orchestrate_isolation.py::execute_merge_and_revalidate_gate` (1057, 1087), `agent_workflows/runner_shared.py::build_lane_outcome` (8937) | One marker and one stale lane test cannot verify all marker forms, refusal order or combined validation. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Test raw and added lines, benign controls and the first failing lane before validation. |
| PR-005 | HIGH | UNDER-SCOPE | Packet integrity | `agent_workflows/orchestrate_isolation.py::build_handoff_packet` (583), `agent_workflows/orchestrate_isolation.py::validate_handoff_packet` (616) | Implicit conversions can mask malformed inputs or raise before the proposed digest check. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | Share the original encoding and verify rejection for both input forms before dispatch. |
| PR-006 | MEDIUM | UNDER-SCOPE | Prompt status | `agent_workflows/prompt_run.py::run_prompt_command` (363, 390) | One executed prompt test misses other terminal states, allowed reruns and dispatch side effects. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Share one guard and check both routes, overrides and untracked files. |
| PR-007 | HIGH | IN-SCOPE | Session ownership | `agent_workflows/runner_shared.py::apply_resume_host_and_model_switch` (26573), `agent_workflows/runners/kiro.py::main` (3306), `agent_workflows/runners/codex.py::main` (3208) | The last historical handoff can clear bindings on a same-model resume. Empty history has no last entry. | C:Low, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | Gate clearing on a new entry and test persisted bindings, explicit sessions and cross-worktree refusal. |
| PR-008 | MEDIUM | UNDER-SCOPE | Evidence and scope | `.aw/records/plans/pending/20261231-bugaudit2-06-19way-xag81-fix-runner-stdout-race-agy-write-rejection-check-isolation-g.ipd.md#Findings` (97), `.aw/records/plans/README.md#Execution contract in every plan's gate` (523) | Eight citations failed. Existing fixtures, documentation, core validation and scope reconciliation were missing. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Corrected anchors, declared all ten paths and expanded the checks and completion gate. |
| PR-009 | HIGH | IN-SCOPE | R6 decomposition | `.aw/records/plans/pending/20261231-bugaudit2-06-19way-xag81-fix-runner-stdout-race-agy-write-rejection-check-isolation-g.ipd.md#Detailed Implementation Checklist (TODO)` (46, 65, 74) | Three actions combine independent repairs with different failure and verification paths. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | REPLAN | Strong recommendation to split into the eight children in Step R6 and retain the release gate. |
