---
id: 21vay-mef19
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/21vay-mef19.jsonl; use `aw show 21vay-mef19`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix artifact_meta journal/repair bugs, commit_lock TOCTOU, and worktree_lease races

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Protect records during creation and repair. Prevent competing processes from claiming the same writer lock. Keep concurrent lane allocations, repository snapshots and owner files independent. The bug audit `20261231-183550` assigned five complete defects and the lane owner part of a sixth to this plan. Carry the following obligations and tests into the replacement plans.

```mermaid
classDiagram
    Create --> ArtifactLock
    Append --> ArtifactLock
    Repair --> ArtifactLock
    Create --> Journal : retain body
    Repair --> Journal : recover body
    Repair --> MetadataLog : replay
    Commit --> WriterLock
    Finalize --> WriterLock
    LaneReport --> RepositorySnapshot
    Allocation --> OwnerRecord
```

The metadata log determines whether creation committed. The journal supplies the body needed for recovery.

```mermaid
flowchart TD
    A["Take artifact lock and validate"] --> B{"Ready to create?"}
    B -->|No| C["Leave existing records unchanged"]
    B -->|Yes| D["Publish journal and attempt log replacement"]
    D --> E{"Did the log commit?"}
    E -->|No| F["Remove only this attempt's journal"]
    E -->|Unknown| G["Retain journal and report recovery state"]
    E -->|Yes| H["Write and verify the file with its metadata"]
    H --> I{"File verified?"}
    I -->|Yes| J["Remove journal"]
    I -->|No| G
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Metadata journal and repair safety

- [ ] E-01 Protect the metadata write and recovery steps in separate replacement plans.

  - Creation (BUG-17). Share one artifact lock across `agent_workflows/artifact_meta.py::create` and the write path in `agent_workflows/artifact_meta.py::append`. Avoid nested acquisition. Recheck destination policy, pending recovery and current sequence under the lock. Check pending recovery inside ordinary appends too. Refuse to replace another operation's journal. Validate and replay before atomically publishing the durable journal. Leave the journal, log and artifact unchanged on preview. Remove only this attempt's journal on confirmed failure before log replacement. After replacement, report a committed change if file creation fails and name the repair command. Keep the journal until the complete file is verified. Preserve batch and explicit overwrite behavior.
  - Recovery (BUG-18). In `agent_workflows/artifact_meta.py::repair`, validate the journal and replay the authoritative log under the lock before touching the destination. Require a matching artifact ID, create event, type when present and contained destination. Accept an empty string as a body. Refuse an absent or invalid payload, missing log, conflicting destination or invalid replay without destroying evidence. Treat an already correct file as recovered. Publish the correct metadata and body together. Honor verbatim writes, verify the result and only then consume the journal. Retrying a completed recovery must preserve user edits and add no events.
  - Divergent histories (BUG-18). Share the proposed repair between the command preview and apply. Split records only at line feed boundaries. Keep the winning prefix byte-identical. Renumber only the losing tail in order. Give each original contiguous append group its new first sequence as its shared append number. Preserve actor, timestamp and payload. Refuse invalid group boundaries or replay. Show all field changes and require confirmation before replacement.
  - Use the same rules in `agent_workflows/meta_cli.py::meta_repair`. Recheck inputs under lock before applying a preview. Report refusals without claiming a repair or moving files first.
  - Depends on: none
  - Expected outcome: Pre-commit failures leave no new pending recovery. A failed file write after commit blocks later mutations until repair. Preview and apply agree on the recovered file and event groups.
  - Action receipt:
  - Execution state: pending

### Task group 2: Lock mutual exclusion and worktree races

- [ ] E-02 Serialize writer ownership changes (BUG-19). Protect the read, live process check, stale reclaim and owner replacement in `agent_workflows/commit_lock.py::try_acquire` with a separate stable lock through `agent_workflows/platform_lock.py::held`. Keep the existing JSON owner path. Return busy on guard contention. Protect ownership checks and removal in `agent_workflows/commit_lock.py::release` with the same guard. Ensure release handles temporary contention without abandoning the live owner's record. Preserve process reentry, bounded waits, progress messages and Windows sharing retries. Propagate real permission errors.

  - The replacement must include the follow-up for `agent_workflows/ipd_lifecycle.py::acquire_finalize_lock` and `agent_workflows/ipd_lifecycle.py::release_finalize_lock`. Use the same guarded operations for both writers. Do not hold the guard during the wait between attempts. Preserve owner details, plan identity, lock order and timeout behavior. Coordinate that edit with the lifecycle plan's successor.
  - Depends on: none
  - Expected outcome: While one process holds the shared writer lock, competing commit and finalize processes cannot claim it. A non-owner cannot remove it. A later writer can acquire it after release.
  - Action receipt:
  - Execution state: pending

- [ ] E-03 Serialize allocation decisions in `agent_workflows/worktree_lease.py::allocate_worktree` (BUG-20). Use fresh Git state for inspection, adoption, attempt selection and the pre-add branch check. Extend the existing process-local critical section through branch creation, failure cleanup and ownership publication. Avoid acquiring the same lock twice. Track overlapping requests for the same repository and lane before they queue for the lock. Use a separate attempt for a competing request. Clear reservations on success and failure. Preserve intentional sequential adoption by the same process. On failure, delete only an unregistered branch proven to belong to this attempt. Preserve pre-existing, changed or uncertain branches and report the failure.
  - Depends on: none
  - Expected outcome: Overlapping allocations for one lane receive distinct intact worktrees. A later eligible retry can adopt its empty lane. The thread lock makes no guarantee about other processes.
  - Action receipt:
  - Execution state: pending

- [ ] E-04 Separate repository snapshot isolation from owner file publication.

  - For BUG-21, scope `agent_workflows/worktree_lease.py::memoize_worktrees` to the current thread and canonical working directory of the repository. Keep registrations, branch references and the current commit together. Populate from the correct repository. Restore outer snapshots on return and exception. Update `agent_workflows/worktree_lease.py::inspect_lane`, `agent_workflows/worktree_lease.py::enumerate_lane_candidates` and the recursion guard and pruning in `agent_workflows/runner_shared.py::stranded_lane_records` to use the matching snapshot. Preserve the one-scan behavior.
  - For the lane owner part of BUG-22, use `tempfile.mkstemp` for a unique temporary file in the destination directory in `agent_workflows/worktree_lease.py::write_lane_owner`. Close it before atomic replacement. Clean up only that writer's temporary file on failure. Preserve path resolution, owner fields and complete JSON output.
  - Depends on: none
  - Expected outcome: Nested or concurrent readers cannot see another repository's state. Owner updates publish one complete record, including when writers overlap.
  - Action receipt:
  - Execution state: pending

### Task group 3: Regression tests

- [ ] E-05 Add behavioral regressions for BUG-17 through BUG-21 and the owner writer in BUG-22 in `tests/test_storage_and_lock_bugs_bugaudit2.py`. Each replacement owns its cases. Use temporary records, real Git repositories and bounded synchronization. Capture worker errors and release workers on every exit. Correct the existing recovery fixtures and replace tests that inspect global cache variables with observable behavior.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: Each fix has a positive case and a refusal or isolation control. Existing behavior suites and type checks pass.
  - Action receipt:
  - Execution state: pending

## Project conventions discovered (Step 0)

- The artifact lock is non-reentrant. `agent_workflows/platform_lock.py::acquire` raises `LockBusy` by default. `agent_workflows/platform_lock.py::pid_alive` probes Windows process liveness safely.
- `agent_workflows/artifact_meta.py::replay` checks that each append group starts at its first sequence and shares an actor and time. The log replacement commits a change.
- `agent_workflows/reusable_ipd.py::_atomic_write_json` demonstrates unique temporary files and cleanup. Keep the worktree module's standard-library import boundary.

## Findings

| ID | Severity | Remediation Risk | Persona | Location | Summary |
|---|---|---|---|---|---|
| BUG-17 | High | Low (functionality) | Reliability, data integrity | `agent_workflows/artifact_meta.py::create` (13274-13314) | A rejected creation can leave a journal that blocks later writes. |
| BUG-18 | Medium | Low (functionality) | Reliability, data integrity | `agent_workflows/artifact_meta.py::repair` (13340-13405) | Repair rejects empty bodies, removes the journal before replay and splits event groups. |
| BUG-19 | High | Medium (functionality) | Concurrency, data integrity | `agent_workflows/commit_lock.py::try_acquire` (819-848) | Two processes can observe a free lock before either writes its claim. |
| BUG-20 | High | Low (functionality) | Concurrency, operator | `agent_workflows/worktree_lease.py::allocate_worktree` (1229-1296) | Branch check/delete outside `_WORKTREE_ADD_LOCK` can delete sibling live branch. |
| BUG-21 | Medium | Low (functionality) | Concurrency engineer | `agent_workflows/worktree_lease.py::memoize_worktrees` (285-346, 444-480) | Unkeyed thread-unsafe globals leak cache across repos/threads. |
| BUG-22 (part 1) | Medium | Low (functionality) | Concurrency engineer | `agent_workflows/worktree_lease.py::write_lane_owner` (875-879) | Fixed `.json.tmp` races under concurrent writers (`research_run.save_rosters` is in Order 06). |

## Proposed changes (ordered, validatable)

1. Protect creation, recover committed bodies and preserve groups during tail repair (E-01).
2. Guard both users of the shared writer lock (E-02).
3. Serialize allocation and protect sibling work (E-03).
4. Isolate repository snapshots and publish complete owner records (E-04).
5. Carry the regression cases with their fixes and run the combined checks (E-05).

## Deferred / out of scope (with reason)

- The research runner owns the separate roster writer `agent_workflows/research_run.py::save_rosters` for BUG-22.
  - Carrier: 19way-xag81

## Scope check

The original declaration covers three modules and the new regression file. Add the following paths to the corresponding replacements.

- Metadata recovery and tail repair need `agent_workflows/meta_cli.py`. Update `tests/test_artifact_meta_write.py` to separate a missing body from an empty string and inject failure at the intended write.
- The shared lock follow-up needs `agent_workflows/ipd_lifecycle.py`. The original audit coordinator assigns this module to lifecycle child `99caw-gin82`. Keep its existing fixes separate and account for the follow-up when replacing the plans.
- Snapshot isolation needs `agent_workflows/runner_shared.py` and `tests/test_worktree_lease.py`. Preserve the public reporting and adoption contracts.

## Required tests / validation

Run the relevant subset in each replacement. The last child runs the combined checks after integration. Require no failed tests or type errors.

- `python3 -m pytest -v tests/test_storage_and_lock_bugs_bugaudit2.py tests/test_artifact_meta_write.py tests/test_artifact_meta_line_splitting.py tests/test_meta_repair_cli.py tests/test_review_rebind_repair.py`
- `python3 -m pytest -v tests/test_commit_lock.py tests/test_contention_wait.py tests/test_ipd_lifecycle_cli.py::RollbackFailureSemanticsTests`
- `python3 -m pytest -v tests/test_worktree_lease.py tests/test_worktree_lease_stdlib_only.py tests/test_lane_owner_record_anchoring.py tests/test_nfs_worktree_recovery.py tests/test_runner_shared.py::StrandedLanePredicateTests`
- `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/meta_cli.py agent_workflows/commit_lock.py agent_workflows/ipd_lifecycle.py agent_workflows/worktree_lease.py agent_workflows/runner_shared.py tests/test_storage_and_lock_bugs_bugaudit2.py tests/test_artifact_meta_write.py tests/test_worktree_lease.py`
- `python3 -m pytest` for the core regression gate.

## Spec / documentation sync

The metadata specification `45xew-rij49`, sections 4.3 and 4.7, requires a durable journal, confirmed tail repair and an unchanged committed prefix. Preserve the existing command flags and storage formats. Update the affected command diagnostics and function descriptions to explain the commit point, shared writer guard, process-local allocation guarantee and snapshot lifetime. No specification change is required.

## Open questions

None.

<!-- To add an open question that requires a human decision, run:
     aw oq add <id6> --from-json <FILE|->
     (uses the structured aw.question/v2 schema; do not write legacy ### OQ-* Markdown blocks). -->

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste named test results for each boundary.

  - Exercise a dry run, competing creator, existing journal, sequence mismatch, validation failure and injected failures during journal and log replacement. Verify original bytes and later append eligibility where no recovery was pending. Inject a body write failure after log replacement. Verify the pending journal blocks an append and another create.
  - Test direct repair and `aw meta repair` preview and apply. Recover an empty body with a valid log and test a verbatim body. Check the complete file, unchanged log, journal removal and repeat repair. Refuse missing payload, absent or invalid log, mismatched destination and intervening edits. Preserve recovery data on write failure. Require a nonzero command result on refusal.
  - Test a duplicate sequence with a multi-event losing group followed by a separate group. Include Unicode line separators inside a message. Verify preview field changes, unchanged files before confirmation, `--apply --confirm`, exact prefix bytes, group numbers and successful replay. Reject a nonreplayable tail without changing either history.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste results from bounded process tests for an absent owner and a dead owner. Synchronize two contenders before acquisition. Keep the winner alive until the loser reports. Require one success and one busy result, a matching owner record and successful reacquisition after release. Test two committers, two finalizers and a mixed pair with zero wait for the competing attempt. Check non-owner release, nested writer entry, timeout diagnostics, Windows sharing retry and directory permission failure.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste results from tests with a temporary Git repository and synchronized threads. Force overlapping requests for the same lane and verify both returned paths, branch tips, registrations and owner records. Cover default adoption and `allow_adopt=False`. Show separate sequential self-adoption. Force a failed add with a pre-existing sibling and a partial new branch. Check sibling work survives and only a proven leftover is cleaned. Repeat allocation inside a stale read snapshot.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste results for two temporary repositories with different commits and overlapping lane names. Check nested scopes, exception unwinding, concurrent threads, candidate lists, the runner's stranded lane report and fresh reads after exit. Verify one registration scan per sweep. Synchronize two owner writers with distinct payloads for one lane. Require both to finish, every observed record to match a complete payload, and no temporary residue. Inject a replacement failure and check the prior owner remains readable.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste the actual targeted and core pytest output and mypy results with exit codes. Identify each defect's test and control. Explain any skipped checks.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (do not execute before explicit human approval):

1. Do not execute the rejected plan. Review the replacements, resolve all open questions and obtain explicit human approval before execution.
2. **Scope fence:** The original declaration covers `agent_workflows/artifact_meta.py`, `agent_workflows/commit_lock.py`, `agent_workflows/worktree_lease.py` and `tests/test_storage_and_lock_bugs_bugaudit2.py`. Declare each replacement's subset and the additions in Scope check. Make necessary extra edits and justify each extra path with `--scope-reason` at finalization. Supply `--scope-ack` for each unchanged declared path.
3. **Honesty rule:** You MUST paste the actual runner output for every check. Never claim an unrun test passed.
4. **Path-scoped commits:** Use `aw commit <plan> -- <paths>` with the executing plan's ID. Never push without explicit authorization.
5. **Lifecycle transition:** In a managed lane, report results and let the runner finalize. Otherwise the executor runs `aw ipd finalize <plan> --actor <agent/model> --message "<summary>" --apply`.
