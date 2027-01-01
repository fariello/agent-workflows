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


## Round 2

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Goal, Checklist intro, E-01, E-04, E-05, Findings, Gate item 1 | Echoed Round 1's 8-child over-split and omitted `21vay-mef19`'s `storlock26` split status. | State the 4-child zero-source-overlap split under replacement Set `runguard26`, keep all five `E-*`/`V-*` obligations and `blocks_release: next` explicit, and note `21vay-mef19` (`storlock26`). | Align plan prose with Round 2 Step R6 and sibling review state. |
| E-01 item 2 | Specified parent package invocation without naming canonical subprocess helpers or pre-spawn runner validation. | Name `agent_workflows/runner_shared.py::pinned_module_argv`, `agent_workflows/runner_shared.py::pinned_child_env`, pre-spawn `agent_workflows/prompt_run.py::_prompt_adapter_for` validation, and `start_new_session=True` on POSIX. | Prevent checkout-import drift and orphaned host child processes. |
| E-03 item 3, E-04 items 1 & 2 | Omitted non-ASCII `hmac.compare_digest` `TypeError` guard, `prompt_kind == "research"` parity on `--file`, and defensive list/dict guards on `resume_handoffs`. | Require UTF-8/ASCII-safe `hmac.compare_digest` and `(TypeError, ValueError)` capture, unified tracked-prompt guard + `research`-kind notice before body read, and list/dict checks on `resume_handoffs`. | Prevent runtime exceptions and route drift during execution. |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|

### Step P

- Checked: All sections, Mermaid diagrams, citations, and all five `E-*`/`V-*` pairs against `.aw/system/workflows/technical-writing/technical-writing.md` (including requirement 12). Preserved front matter, H2 order, `E-*`/`V-*` IDs and `pending` states, and blank receipts/evidence. No editorial ambiguity remains.

### Step T

- Checked: Plan body, `aw show 19way-xag81 --history`, and declared `scope_paths` (10 work paths, triggering `IPD-Z603`).
1. Yes. Changes tracked prompt `--file` exit-2 enforcement, Antigravity rejection classification, handoff packet validation, Kiro/Codex session-binding preservation, and `docs/runner-profiles.md#When something is wrong`.
2. Yes. Touches workspace write verification, integration merge/conflict/stale-base gates, and cross-worktree session/scratch isolation (`72zaw-gop28` R-03).
3. Yes. Bundles 8 defects across 6 disjoint production modules, 10 work paths, and 10 targeted test suites (9+ distinct concerns when unbundled).
4. Yes. `scope_paths` declares 10 work paths (`agent_workflows/research_run.py`, `agent_workflows/runners/agy.py`, `agent_workflows/orchestrate_isolation.py`, `agent_workflows/prompt_run.py`, `agent_workflows/runners/kiro.py`, `agent_workflows/runners/codex.py`, `tests/test_runner_and_isolation_bugs_bugaudit2.py`, `tests/test_research_run.py`, `tests/test_runner_parity_capabilities.py`, `docs/runner-profiles.md`).
5. Yes. A mistake can corrupt rosters, cross-contaminate parallel research output, downgrade a failed Antigravity write to exit 0, merge conflict markers or stale lanes, or erase session worktree bindings.

AW-TIER: complex

### Step R1

- Checked: Ran `aw check citations` (45 checked, 0 unresolved) and statically verified every cited symbol and test fixture: `agent_workflows/research_run.py::save_rosters` (L151), `_default_host_turn_runner` (L801); `agent_workflows/runner_shared.py::atomic_write_json` (L1107), `apply_resume_host_and_model_switch` (L26445), `pinned_module_argv` (L55570), `pinned_child_env` (L55549); `agent_workflows/runner_shutdown.py::tracked_child` (L698), `terminate_process` (L235); `agent_workflows/runners/agy.py::_is_sandboxed_repo_write_rejection` (L2574), `run_agy_turn` (L2614); `agent_workflows/orchestrate_isolation.py::diff_has_conflict_markers` (L61), `execute_merge_and_revalidate_gate` (L982), `build_handoff_packet` (L558), `validate_handoff_packet` (L616), `run_isolated_session_double` (L650); `agent_workflows/prompt_run.py::_prompt_adapter_for` (L199), `_build_host_prompt_argv` (L223), `run_prompt_command` (L313); `agent_workflows/runners/kiro.py::main` (L3286); `agent_workflows/runners/codex.py::main` (L3188); `docs/runner-profiles.md#When something is wrong`; spec `72zaw-gop28`; and existing tests in `tests/test_orchestrate_isolation.py`, `tests/test_research_run.py`, and `tests/test_runner_parity_capabilities.py`. Verified `_is_sandboxed_repo_write_rejection` has only one caller (`agent_workflows/runners/agy.py` L3307) and `oc.py`/`agy.py` do not clear session-worktree maps on resume switch. Found concrete implementation gaps recorded in PR-202 and PR-203.

### Step R2

- Checked: E/V 1:1 bijection, `scope_paths`, `item_dependencies` (`none`), `blocks_release: next`, execution contract in gate, runtime-demonstration reachability, and `aw ipd lint --phase author --agent` (exit 0, conforming, 1 info advisory `IPD-Z603` for 10 scope paths). Confirmed `tests/test_orchestrate_isolation.py` uses real `build_handoff_packet` digests so enforcing SHA-256 verification does not break existing tests.

### Step R3

- Checked: Process isolation without shell, POSIX process-group cleanup (`start_new_session=True`), workspace containment and fail-closed baseline verification (refusing gitignored/unreadable/non-regular/escaped targets), constant-time non-ASCII-safe SHA-256 packet digest verification before session callback dispatch, unified terminal-prompt refusal before reading file body, and Kiro/Codex session-worktree and scratch containment (`72zaw-gop28` R-03).

### Step R4

- Checked: Atomic JSON replacement (`atomic_write_json`), checkout-pinned child dispatch (`pinned_module_argv` + `pinned_child_env`), pre-launch Git-tree + dirty/untracked SHA-256 baseline covering committed-during-turn edits, unified-diff added-marker regex (`^\+?(?:<{7}|={7}|>{7})(?:\s|$)`), all-lane stale-base refusal before validation, canonical handoff digest validation, unified prompt status guard, and `docs/runner-profiles.md#When something is wrong` sync. Right-sizing check: 10 work paths (`IPD-Z603`) and 8 bugs across 6 disjoint production modules (9+ unbundled concerns) exceed R6 scrutiny thresholds.

### Step R5

- Checked: Evaluated across all eight personas (QA/QC, Testing and regression, UI/UX, Architect, Software engineer, Power user, Novice, Stakeholder). QA/QC and Testing benefit from four zero-source-overlap children with isolated offline fixtures; Architect and Software engineer caught canonical checkout-pinning (`pinned_module_argv`, PR-202), non-ASCII `hmac.compare_digest` safety, and `resume_handoffs` type guards (PR-203); Operator and Novice retain clear exit-2 guidance and runner-guide docs; Stakeholder retains `blocks_release: next` and `BUG-22` roster coverage.

### Step R6

- Checked: Compared (A) keeping the submitted 5-item, 10-path plan (unexecutable as submitted, triggers `IPD-Z603`, bundles 8 unrelated bugs across 6 production modules), (B) unbundling in place into 9-10 E-items across 10 work paths (exceeds both 8+ E-item and 9+ work-path thresholds, prevents parallel execution of completely disjoint source files, and couples unrelated retries), (C1) Round 1's 8-child split `runnerguard` (over-fragmented with an unjustified test-only Child 08 and artificial serialization inside `research_run.py` and `orchestrate_isolation.py`), and (C2) a 4-child zero-source-overlap domain split under `runguard26` at 3-5 E-items and 2-5 work paths per child.
- Split-Recommended: yes
- Proposed-Set: runguard26
- Orchestrator-Scope: Coordinate replacement Set `runguard26`, preserve `blocks_release: next`, the `BUG-22` roster carrier link with `21vay-mef19` (`storlock26`), and all eight bug assignments (`BUG-22` part 2 and `BUG-30` through `BUG-36`), map original `E-01`..`E-05` 1:1 in `## Split coverage`, and track Orders 01 through 04 to execution before superseding `19way-xag81`. Put all code, docs, and tests in children.
- Child-Plans:
  - 01 Independent. Concurrent research turn stdout isolation and atomic roster saves (`BUG-22` part 2, `BUG-30`; owns original `E-01` plus its regression tests, `tests/test_research_run.py` fixture update, `tests/test_codex_workflows_parity.py`, and `mypy`). Scope: `agent_workflows/research_run.py`, `tests/test_research_run.py`, and `tests/test_research_concurrency_bugaudit2.py` (proposed).
  - 02 Independent. Antigravity pre-launch baseline verification for sandboxed write rejections (`BUG-31`; owns original `E-02` plus its regression tests, `tests/test_runner_parity_capabilities.py` fixture update, `tests/test_agy_runipd_cli.py`, and `mypy`). Scope: `agent_workflows/runners/agy.py`, `tests/test_runner_parity_capabilities.py`, and `tests/test_agy_write_rejection_bugaudit2.py` (proposed).
  - 03 Independent. Orchestration isolation gates: unified-diff conflict markers, all-lane stale-base detection, and canonical handoff packet SHA-256 digest validation (`BUG-32`, `BUG-33`, `BUG-34`; owns original `E-03` plus its regression tests, `tests/test_orchestrate_isolation.py`, `tests/test_ipd_set_executor.py`, and `mypy`). Scope: `agent_workflows/orchestrate_isolation.py` and `tests/test_orchestrate_isolation_bugs_bugaudit2.py` (proposed).
  - 04 Waits on `executed:<01>`, `executed:<02>`, and `executed:<03>`. Unified tracked-prompt terminal status guard (`BUG-35`), Kiro and Codex same-model resume session-binding preservation (`BUG-36`), shared `docs/runner-profiles.md#When something is wrong` update, BUG-35/BUG-36 regression tests, and combined cross-suite, `mypy`, and full `python3 -m pytest` validation (owns original `E-04` and `E-05`). Scope: `agent_workflows/prompt_run.py`, `agent_workflows/runners/kiro.py`, `agent_workflows/runners/codex.py`, `docs/runner-profiles.md`, and `tests/test_prompt_resume_bugs_bugaudit2.py` (proposed).

Recovery case **split** (recommendation strength: `strong`). Compared to Round 1's 8-child `runnerguard`, `runguard26` gives Orders 01, 02, and 03 zero source-file overlap and full parallelism, eliminates the test-only child, keeps every child at 3-5 E-items and 2-5 work paths, and maps every original obligation cleanly 1:1 in `agent_workflows/split_coverage.py::check_obligation_map` (`E-01` -> 01, `E-02` -> 02, `E-03` -> 03, `E-04` -> 04, `E-05` -> 04).

### Step R7

- Checked: Cross-checked audit coordinator `84hic-huh62` (Order 00, `reviewed`, assigns `BUG-22` part 2 and `BUG-30`..`BUG-36` to `19way-xag81` in `E-06`/`V-06`) and storage sibling `21vay-mef19` (Order 04, `reviewed` in Round 3 for replacement Set `storlock26`, which cites `19way-xag81` as the carrier for `save_rosters` / `BUG-22` part 2). Order 01 of `runguard26` inherits the `BUG-22` roster obligation cleanly. Verified `runguard26` is unused across `.aw/records/`.

### Step S5

- Checked: No open human decisions, no disguised prose preconditions (`IPD-Q502`), and no `attended: required` live interaction needed. All 4 findings are either fixed in place (PR-202..PR-204) or classified `REPLAN` (PR-201, recovery case `split`). Recorded one reversible evidence-based decision (`D-1`).

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How many child plans should replace `19way-xag81`? | 4 zero-source-overlap domain children under `runguard26` (01 research, 02 agy, 03 isolation gates, 04 after 01..03 prompt/resume/docs/combined validation). | Keep 1 monolithic 10-path plan; keep Round 1's 8-child split `runnerguard` (test-only child 08 and intra-file serialization). | `.aw/system/workflows/plan-review/steps/r6-decomposition.md#Shared grouping rule` and `agent_workflows/split_coverage.py::check_obligation_map`. | yes |

### Step S6

- Checked: In-place edits tightened E-01, E-03, E-04, E-05, Goal, Findings, and Gate without adding or removing `E-*`/`V-*` items or changing `scope_paths` or `item_dependencies`. Re-verified all edited prose against the technical writing standard and code evidence. No further pass needed.

AW-REVIEW: DONE

### Step S7

- Checked: PR-202, PR-203, and PR-204 are fixed in place; PR-201 records `REPLAN` (recovery case `split`, Set `runguard26`). No finding is left `OPEN` or `DEFERRED`. Verified `aw ipd lint --phase review-finalize --agent` and `aw check citations` pass cleanly before recording the Round 2 gate review event (`REJECT - NEEDS REPLAN`, `no-go`, `complex`) and transitioning status to `reviewed`.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-201 | HIGH | IN-SCOPE | R6 decomposition | `.aw/records/plans/pending/20261231-bugaudit2-06-19way-xag81-fix-runner-stdout-race-agy-write-rejection-check-isolation-g.ipd.md#Detailed Implementation Checklist (TODO)` (44-91) | Plan bundles 8 defects across 6 disjoint production modules and 10 work paths (`IPD-Z603`, 9+ unbundled concerns), while Round 1's 8-child split over-fragmented the work with an unjustified test-only child and intra-file serialization. | C:Medium; U:Low; S:Low; F:Medium; Overall:Medium | REPLAN | Strong recommendation: split into 4 zero-source-overlap domain child plans under replacement Set `runguard26` as specified in Round 2 Step R6, preserving `blocks_release: next`, all 8 bug obligations, and the `BUG-22` roster carrier handoff. |
| PR-202 | MEDIUM | UNDER-SCOPE | Canonical subprocess pinning | `agent_workflows/research_run.py::_default_host_turn_runner` (801-844), `agent_workflows/runner_shared.py::pinned_module_argv` (55570), `agent_workflows/runner_shared.py::pinned_child_env` (55549) | E-01 item 2 did not name the canonical `pinned_module_argv`/`pinned_child_env` checkout-pinning helpers, pre-spawn `_prompt_adapter_for` validation, or POSIX `start_new_session=True` for process-group termination. | C:Low; U:Low; S:Low; F:Medium; Overall:Medium | FIXED | Updated E-01 item 2 in place to require `pinned_module_argv`, `pinned_child_env`, pre-spawn `_prompt_adapter_for` validation, and POSIX `start_new_session=True`. |
| PR-203 | MEDIUM | UNDER-SCOPE | Packet digest and resume/prompt edge cases | `agent_workflows/orchestrate_isolation.py::validate_handoff_packet` (616-647), `agent_workflows/prompt_run.py::run_prompt_command` (353-395), `agent_workflows/runners/kiro.py::main` (3286-3315), `agent_workflows/runners/codex.py::main` (3188-3217) | `hmac.compare_digest` raises `TypeError` on non-ASCII strings; `--file` prompt route omitted the `research`-kind notice and read body before status guard; `resume_handoffs` length check lacked list/dict guards. | C:Low; U:Low; S:Low; F:Medium; Overall:Medium | FIXED | Updated E-03 item 3 and E-04 items 1 and 2 in place with UTF-8/ASCII-safe `hmac.compare_digest` and `(TypeError, ValueError)` capture, unified prompt guard + `research`-kind notice before body read, and defensive `resume_handoffs` type checks. |
| PR-204 | LOW | IN-SCOPE | Cross-plan consistency and split alignment | `.aw/records/plans/pending/20261231-bugaudit2-06-19way-xag81-fix-runner-stdout-race-agy-write-rejection-check-isolation-g.ipd.md#Goal` (11), `.aw/records/plans/pending/20261231-bugaudit2-06-19way-xag81-fix-runner-stdout-race-agy-write-rejection-check-isolation-g.ipd.md#Detailed Implementation Checklist (TODO)` (46, 74) | E-01 and E-04 echoed Round 1's per-bug split wording contradicting the 4-child domain split, and Findings did not reflect `21vay-mef19`'s `storlock26` split status. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Aligned Goal, Checklist intro, E-01, E-04, E-05, Findings, and Gate item 1 with `runguard26` and updated the `21vay-mef19` (`storlock26`) note. |
