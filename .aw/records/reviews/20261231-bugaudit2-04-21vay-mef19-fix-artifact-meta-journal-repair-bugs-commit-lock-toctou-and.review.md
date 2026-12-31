---
subject: 21vay-mef19
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/21vay-mef19.jsonl; use aw show 21vay-mef19; agents read .aw/AGENT_QUICKSTART.md -->

# Review of metadata recovery, shared writer locks and worktree isolation

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Goal and diagrams | Five bugs and a partial diagram. | Identify five complete assignments and the owner file portion of the sixth. Show the journal and commit boundary. | Preserve the roster writer handoff and distinguish failures before and after commit. |
| Actions and validation | Several operations shared a single success example. | Name the protected state, failure controls and observable outputs for each operation. | Make data loss, overlapping claims and incorrect recovery detectable. |
| Scope and gate | Short paths, a nonexistent lock function name and an informal follow-up. | Use full anchors, declare the replacement work and reconcile changed paths. | Give every obligation a verifiable owner. |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|

No outstanding wording decisions remain.

### Step P

- Checked: The original goals, diagrams, five pairs of actions and checks, six defect assignments, scope, safeguards and handoffs. Preserved headings, identifiers, pending states and release obligations.

### Step T

- Checked: Five actions, three groups, four declared files and the affected readers and writers.
1. Yes. Changes affect recovery outcomes, metadata history, ownership and command diagnostics.
2. Yes. Both the shared commit lock and worktree allocation protect other writers' work.
3. Yes. The plan covers durable records, process coordination, concurrent allocation and reporting.
4. Yes. It lists three implementation files and one proposed test file. It declares no specification edits.
5. Yes. A recovery error could overwrite a record. A race could remove another worker's branch or allow simultaneous commits.

AW-TIER: complex

### Step R1

- Checked: Author lint returned exit 0 with three IPD-Z603 advisories. Six of 28 citations lacked package directories. Verified the metadata writer, command preview, lock APIs, allocation and snapshot readers, fixtures, audit coordinator and sibling scopes. The metadata specification `45xew-rij49`, sections 4.3 and 4.7, governs recovery and divergent histories. The proposed regression file is new.

### Step R2

- Checked: Each of the five execution items has one validation item. No external prerequisite is declared. The replacements need additional paths for the command, shared lock participant, runner and existing tests. The synchronized contenders must start outside the critical section and keep the winner alive for the losing observation. Command preview, refusal, confirmed repair and retry need separate assertions. The earlier test at `tests/test_artifact_meta_write.py::test_inject_failure_before_commit_create` (285) supplies a two-argument stub. The real log call supplies the keyword `fsync`, so a signature error can mimic a disk failure.

### Step R3

- Checked: A journal supplies recovery data only. Require log agreement and a contained destination before file changes. Prevent one writer from replacing another writer's journal or releasing its lock. Keep the process check in `agent_workflows/platform_lock.py::pid_alive` (174). Preserve unknown lane ownership and existing work on ambiguous cleanup. Use controlled temporary repositories with no external credentials, real user branches or production metadata.

### Step R4

- Checked: The log replacement commits the change. A failed mirror write must remain recoverable. The shared artifact lock cannot be taken recursively. The command preview duplicates the group calculation and can currently advertise recovery without a log. Validate the confirmed candidate and preserve the committed prefix. Keep the writer guard separate from the replaceable JSON record. Preserve the existing wait budget and Windows error distinction exercised by `tests/test_ipd_lifecycle_cli.py::RollbackFailureSemanticsTests.test_windows_replace_sharing_violation_retries_as_contention` (1687). Same-process self-adoption is intentional. The snapshot must serve all readers and must never drive a destructive allocation decision. The changes restore existing contracts without migration or new flags. No visual interface changes apply.

### Step R5

- Checked: Quality assurance needs fault injection around the log replacement. Regression testers need coordinated contenders and real repositories. Command users need accurate previews and recovery messages. Architects need one shared repair calculation and one lock protocol. Implementers need explicit ownership boundaries. Script authors need stable return values. New users need actionable refusal guidance. Release owners need all six assignments accounted for.

### Step R6

- Checked: E-01 combines three separately testable operations. E-04 combines read isolation with file publication. E-05 requires unrelated recovery, process and worktree fixtures. The original scope misses production consumers.
- Split-Recommended: yes
- Proposed-Set: storeguard26
- Orchestrator-Scope: Map all five execution and validation pairs and the six assigned defect portions to the children. Preserve the next-release gate. Verify combined checks through the last child and reconcile the shared writer follow-up with the audit coordinator.
- Child-Plans:
  - 01. Protect journal creation and append under one artifact lock (BUG-17, first part of E-01 and V-01). Test competing writes, failure boundaries, previews and pending recovery. Correct fault injection in the existing write tests.
  - 02. After 01, restore committed bodies safely in the metadata module and command (BUG-18, recovery part of E-01 and V-01). Cover missing and empty data, invalid logs, file verification, retained recovery state and idempotent retries. Correct the missing-body fixture.
  - 03. After 02, unify divergent tail preview and repair (BUG-18, remaining E-01 and V-01). Preserve group boundaries and prefix bytes. Test confirmation, field changes and invalid replay.
  - 04. After 03, guard commit and finalize ownership changes together (BUG-19, E-02 and V-02). Give the shared protocol and lifecycle integration separate actions. Cover absent and stale claims, mixed writers, release, reentry and Windows errors. Coordinate the lifecycle follow-up with the successor to audit child 02.
  - 05. After 04, isolate snapshots by thread and repository throughout worktree discovery and runner reporting (BUG-21, first part of E-04 and V-04). Update the existing cache tests. Verify nested scopes, independent threads, reports and scan reuse.
  - 06. After 05, publish complete lane owner files atomically (owner part of BUG-22, rest of E-04 and V-04). Test concurrent writers, anchoring and cleanup on failure. Keep roster changes with audit child 06.
  - 07. After 06, serialize allocation from fresh inspection to protected cleanup or owner publication (BUG-20, E-03 and V-03). Test concurrent and sequential reuse, failure and sibling retention. Run the combined targeted, core and type checks for E-05 and V-05.

Recovery case is **split**. This recommendation is strong. Each child owns its part of the new regression suite and its verification. Sequence shared edits and place snapshot isolation and owner publication before allocation. Require fresh review and human approval. The runner handles replacement and retirement separately.

### Step R7

- Checked: Audit coordinator `84hic-huh62` requires this plan's execution in the dependency list, child table, completion entry, E-04 and V-04. At replacement, verify these references against the successor. Audit child `19way-xag81` owns the roster half of BUG-22. Audit child `99caw-gin82` owns the lifecycle module in the original Set. Its scope does not include writer coordination. The coordinator explicitly postpones delegation. Carry that work into the replacement lock plan and reconcile the coordinator's follow-up before claiming both writers are protected. No original sibling claims the command or runner snapshot reader. No sibling was edited.

### Step S5

- Checked: No existing open question or human-only design choice remains. The future confirmation of a particular diverged history belongs to the operator performing that repair. Testing confirmation in a temporary fixture needs no live decision. The roster handoff has an existing carrier.

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | When can the writer consume the journal? | After checking the log and verifying the complete file. | Remove it on replay alone. | Metadata specification `45xew-rij49`, section 4.3 and acceptance criterion AC-5. | yes |
| D-2 | Does empty text mean no recovery source? | Accept a supplied empty string with a matching committed log. | Treat all false values as missing. | `agent_workflows/artifact_meta.py::create` (13211, 13282) accepts a string and records it. Section 4.3 distinguishes absent payloads. | yes |
| D-3 | Does the repair command need to change? | Include preview and apply in the replacements. | Change the storage function alone. | `agent_workflows/meta_cli.py::meta_repair` (2629, 2650, 2743) decides these cases before calling storage. | yes |
| D-4 | Can the lock repair protect only commits? | Include the finalize participant in a coordinated replacement. | Leave the second writer unguarded. | `agent_workflows/commit_lock.py::lock_path` (77) and `agent_workflows/ipd_lifecycle.py::finalize_lock_path` (920) resolve to the same record. | yes |
| D-5 | Should every repeat allocation create a separate lane? | Separate overlapping requests and allow eligible later adoption. | Disable adoption or serialize only the Git command. | `agent_workflows/worktree_lease.py::lane_is_safe_to_adopt` (1016) and `tests/test_worktree_lease.py::WorktreeLeaseLayoutSeedingTests.test_allocate_worktree_seeds_matching_gitignored_layout_artifacts_on_create_and_adopt` (97). | yes |
| D-6 | Must the runner use the new snapshot reader? | Include the guard and both pruning paths. | Change only worktree inspection. | `agent_workflows/runner_shared.py::stranded_lane_records` (3062, 3105, 3117) reads the globals directly. | yes |
| D-7 | Can these changes be reviewed and delivered together? | Recommend seven focused replacements. | Keep aggregate recovery and concurrency checklists. | `.aw/system/workflows/plan-review/steps/r6-decomposition.md#Check R6: Decomposition and Splitting` and distinct failure boundaries in E-01 and E-04. | yes |

### Step S6

- Checked: The original checklist IDs, scope declaration and dependencies are unchanged. The extra files are assigned to replacement plans. Rechecked the revised obligations and cross-plan handoffs.

### Pass 1

Rechecked log authority, byte preservation, CLI parity, lock ownership, lane adoption and shared readers against the revised evidence requirements. No new question arose. Decomposition remains necessary.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | Decomposition | `.aw/records/plans/pending/20261231-bugaudit2-04-21vay-mef19-fix-artifact-meta-journal-repair-bugs-commit-lock-toctou-and.ipd.md` "Protect the metadata write and recovery steps in separate replacement plans." (50), E-04 (77), E-05 (88) | Creation, recovery and divergence share one action. Snapshot isolation and owner writes share another. The test action combines unrelated fixtures. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | REPLAN | Strong recommendation. Split into the seven children in Step R6 and keep tests with each fix. |
| PR-002 | HIGH | IN-SCOPE | Journal ownership | `agent_workflows/artifact_meta.py::append` (12925, 12931, 13073), `agent_workflows/artifact_meta.py::create` (13286), `agent_workflows/platform_lock.py::acquire` (553) | The pending check occurs before locking. Wrapping the existing append in a second acquisition would fail. A competing creator could damage a pending journal. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | E-01 requires one lock, checks inside it, ownership-aware cleanup and tests around the commit point. |
| PR-003 | HIGH | UNDER-SCOPE | Recovery | `agent_workflows/artifact_meta.py::repair` (13340, 13353), `agent_workflows/meta_cli.py::meta_repair` (2629, 2650, 2681) | The command rejects empty bodies and can report success without a log. Replay alone cannot verify the destination or recovered file. | C:Medium, U:Medium, S:Medium, F:Medium, Overall:Medium | FIXED | Require matching committed state, contained destinations, verified publication and consistent command refusals. |
| PR-004 | HIGH | UNDER-SCOPE | History repair | `agent_workflows/meta_cli.py::_compute_diverged_tail` (2239), `agent_workflows/artifact_meta.py::repair` (13393, 13402), `agent_workflows/artifact_meta.py::replay` (3484) | Preview separately splits groups. Re-encoding the winning prefix can change committed bytes. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | Share the calculation, preserve prefix bytes and test confirmed grouped repair and invalid replay. |
| PR-005 | HIGH | UNDER-SCOPE | Writer exclusion | `agent_workflows/commit_lock.py::try_acquire` (825), `agent_workflows/commit_lock.py::release` (851), `agent_workflows/ipd_lifecycle.py::acquire_finalize_lock` (1014), `agent_workflows/ipd_lifecycle.py::release_finalize_lock` (1083) | Exclusive creation alone misses stale replacement. The finalize writer and both release paths can race an uncoordinated claim. | C:Medium, U:Low, S:Medium, F:Medium, Overall:Medium | FIXED | Require a stable companion guard and the lifecycle follow-up in the replacement. Verify mixed writers and release behavior. |
| PR-006 | HIGH | IN-SCOPE | Allocation | `agent_workflows/worktree_lease.py::allocate_worktree` (1235, 1285, 1293, 1308), `agent_workflows/worktree_lease.py::lane_is_safe_to_adopt` (1016) | Serializing only through add leaves owner publication exposed. Same-process adoption can still return the first lane to the second caller. | C:Medium, U:Low, S:Medium, F:Medium, Overall:Medium | FIXED | Require fresh state, overlap tracking, protected owner publication, selective cleanup and sequential adoption controls. |
| PR-007 | HIGH | UNDER-SCOPE | Snapshot readers | `agent_workflows/worktree_lease.py::enumerate_lane_candidates` (623), `agent_workflows/runner_shared.py::stranded_lane_records` (3062, 3105, 3117), `agent_workflows/attention.py::stranded_lane_drift` (4449) | Direct global readers could break reporting or hide a stranded lane. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | Include the runner and candidate discovery. Verify nested and concurrent repository reports and fresh reads. |
| PR-008 | MEDIUM | UNDER-SCOPE | Owner records | `agent_workflows/worktree_lease.py::write_lane_owner` (875), `agent_workflows/reusable_ipd.py::_atomic_write_json` (323) | Valid JSON alone cannot prove a complete writer payload or cleanup after failure. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Require complete distinct payloads, successful writers, retained prior data and no temporary residue. |
| PR-009 | HIGH | UNDER-SCOPE | Regression coverage | `tests/test_artifact_meta_write.py::test_repair_missing_body_refusal` (398), `tests/test_worktree_lease.py::WorktreeLeaseMemoizationTests.test_registered_worktrees_memoized` (46) | Existing tests equate empty and missing bodies or inspect globals slated for removal. The proposed command omits both suites. | C:Low, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | Separate the body cases, target actual write failures and replace global assertions with behavioral checks. Run existing suites. |
| PR-010 | MEDIUM | UNDER-SCOPE | Execution contract | `.aw/records/plans/README.md#Execution contract in every plan's gate` (523), `.aw/records/plans/pending/20261231-bugaudit2-04-21vay-mef19-fix-artifact-meta-journal-repair-bugs-commit-lock-toctou-and.ipd.md#Findings` (100) | Six references failed resolution. The follow-up used a nonexistent name and the gate omitted scope reconciliation. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Repaired citations, named the roster carrier, corrected the lock reference and restored the gate. |

### Step S7

- Checked: Nine findings were fixed in the plan. PR-001 requires replanning. The verdict is **REJECT - NEEDS REPLAN** with **NO-GO** readiness. The original execution and validation states remain pending. This review grants no approval and runs no implementation tests.
