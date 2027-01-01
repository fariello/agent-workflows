---
id: 21vay-mef19
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/21vay-mef19.jsonl; use `aw show 21vay-mef19`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Protect metadata recovery, writer locks and concurrent Git worktree operations

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

**Do not execute this plan.** Round 3 requires splitting this 73 KB, 11-item, 11-path plan into three domain-focused child plans under replacement Set `storlock26` (see the review record for `21vay-mef19`, Round 3 Step R6): metadata journal and repair (`BUG-17`, `BUG-18`), shared commit/finalize writer lock (`BUG-19`), and worktree snapshot, owner publication, and allocation locking (`BUG-20`, `BUG-21`, `BUG-22` part 1). Carry all eleven `E-*`/`V-*` obligations, the `docs/cli-output-contract.md` Section 15 update, the `19way-xag81` roster carrier, and `blocks_release: next` across the replacement Set. Each replacement requires fresh review and explicit human approval.

The bug audit coordinator `84hic-huh62` assigned child 04 five defects (BUG-17 through BUG-21) and the lane owner file portion of BUG-22 in assessment `20261231-183550`. Child 06 (`19way-xag81`) covers the separate research roster writer.

Protect records during creation and repair. Ensure that only one process at a time can claim the writer lock shared by commits and plan finalization. A lane is an isolated Git worktree for a task. Within one process, give overlapping requests for the same lane separate worktrees. Readers must see the correct repository snapshot and complete lane owner records.

The diagram shows which operations share locks and which records they use.

```mermaid
classDiagram
    class ArtifactLock["Lock for one artifact"]
    class Journal["Creation journal"]
    class MetadataLog["Metadata log"]
    class WriterLock["Shared writer record"]
    class Guard["Guard for changes to the owner record"]
    class LaneReport["Stranded lane report"]
    class RepositorySnapshot["Repository snapshot"]
    class OwnerRecord["Lane owner record"]
    Create --> ArtifactLock
    Append --> ArtifactLock
    Repair --> ArtifactLock
    Create --> Journal : save body and destination
    Create --> MetadataLog : commit creation
    Append --> MetadataLog : record events
    Repair --> Journal : recover body
    Repair --> MetadataLog : replay events
    Commit --> Guard
    Finalize --> Guard
    Guard --> WriterLock : check and update owner
    LaneReport --> RepositorySnapshot
    Allocation --> OwnerRecord : publish ownership
```

Replacing the metadata log commits the creation. The journal retains the body and intended destination until the writer verifies the complete file. The flow below shows when the writer can remove the journal.

```mermaid
flowchart TD
    A["Acquire the artifact lock and validate the request"] --> B{"Can creation proceed?"}
    B -->|No| C["Leave existing records unchanged"]
    B -->|Yes| D["Publish the journal and attempt to replace the log"]
    D --> E{"Did log replacement commit the creation?"}
    E -->|No| F["Remove only this attempt's journal, if present"]
    E -->|Unknown| G["Keep the journal and report the recovery state"]
    E -->|Yes| H["Write the metadata and body together"]
    H --> I{"Did the writer verify the complete file?"}
    I -->|Yes| J["Remove the journal"]
    I -->|No| K["Report the committed change and name the repair command"]
    K --> G
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: Mark an `E-*` item complete only after performing the action. Validate it separately. The accepted execution states are `blocked`, `failed`, `pending` and `performed`. Finalization requires `performed` for every action.

Keep each action focused on one concern, usually in one file, so an executor can complete it in one pass. Give each unit of work its own check in the matching `V-*` item. The sizing guidance (`IPD-Z603`) recommends about five actions and eight work paths per plan. This child keeps the work in three implementation groups with separate checks. E-05 verifies the combined changes.

Follow the checklist in document order. The numbers identify the actions and their checks. Add the corresponding behavioral tests with each change in `tests/test_storage_and_lock_bugs_bugaudit2.py` (proposed). Organize them by task group. Include the test command in each action receipt. Keep the results for the matching validation item. Use separate temporary records and real temporary Git repositories. Bound waits, collect worker errors and release all workers on every exit. Use synthetic records for fault injection and confirmation tests. Keep all link targets inside the temporary fixture. Never use live records or owner files.

### Task group 1: Metadata journal and repair safety

- [ ] E-01 Identify committed log writes and retain the creation journal when needed (BUG-17).
  - Use one artifact lock for `agent_workflows/artifact_meta.py::create` and the write path in `agent_workflows/artifact_meta.py::append`. Share a helper that assumes the caller holds the lock. Acquire the lock once per operation. Under the lock, recheck whether the destination is allowed, whether recovery is pending and whether the current sequence matches the expected sequence. Check for pending recovery under the lock during ordinary appends too. Never replace another operation's journal.
  - Validate and replay the proposed events before publishing the durable journal atomically. Keep the journal in the local, Git-ignored operation directory. Create a private, unique temporary file there, flush it to disk and close it before replacement. Clean up only this attempt's temporary file on failure. A preview leaves the journal, log and artifact unchanged. Preserve batch writes and explicit overwrite behavior.
  - Validate the actual destination before reading or writing it during creation. Make this check reusable for recovery in E-06. Apply the records root rule in `agent_workflows/artifact_meta.py::_check_path_safety` to the path used for file access. Preserve legacy reads through `agent_workflows/artifact_meta.py::source_path`. A cache path alone cannot authorize a write elsewhere. Refuse a path that resolves outside the records root even with explicit overwrite or confirmation. Keep the journal itself inside the configured state root. Refuse redirected journal files.
  - In `agent_workflows/artifact_meta.py::_atomic_replace_fsync`, use `tempfile.mkstemp` to create a unique file in the log directory. Write through the returned descriptor. Close the file and apply `agent_workflows/artifact_core.py::replacement_mode` for the destination log before replacement. This preserves existing permissions and respects the process mask for new logs. Keep journals private. On failure, remove only this attempt's temporary file. Preserve the existing flush and batch rules. For creation, append and repair, refuse a redirected log file or a log directory outside the records root before reading or replacing the log.
  - If log replacement reports an error, check the authoritative log under the same lock. Compare it with the original state and the exact proposed log. Remove only this attempt's journal if the writer confirms that creation did not commit. If the result is uncertain, retain the journal, report the uncertainty and stop before writing the body. Never repeat the append to discover whether it succeeded.
  - Apply the same log comparison to ordinary appends in the selected project. Preserve `expect_seq` and the preview result (`dry_run=True`, `committed=False`). After a real write error, return `committed=False` only for a confirmed unchanged log. If the proposed log was saved, return `committed=True` with a warning about any remaining repair. Preserve this outcome on later header or cache errors. If the result cannot be verified, raise an explicit error identifying the uncertain outcome. Callers must be able to check the log before restoring a file or retrying.
  - For creation, skip the ordinary append step that updates the metadata header of an existing document. Publish the header and new body together through `agent_workflows/artifact_core.py::atomic_write`. Compare the saved bytes with what this writer should produce, including its Markdown normalization and verbatim exceptions. Refresh or queue the log and document for indexing after publication. A cache error cannot undo a committed write.
  - Once the log matches the committed creation, keep the journal until the writer verifies the complete file. If the operation stops before verification, report that the log committed and the file still needs recovery. Preserve the existing failure signal for callers that handle a body write error.
  - In `agent_workflows/artifact_meta.py`, use a shared helper to select the directory for recovery. Include the resulting preview instruction in the creation error. Use the verified project root from the caller's context, even with companion storage. Never use journal contents to select a project. Use `aw meta repair <id6>` without a directory argument when `agent_workflows/project_context.py::resolve_verb_repo_root` selects that project by default. Otherwise supply a safely quoted `--dir`. If home path redaction would change the selection, try a quoted path relative to the original working directory. If no safe argument or verified root is available, tell the caller to enter the selected project before previewing recovery.
  - In `tests/test_artifact_meta_write.py`, make both the creation and transition failure tests accept the writer's `fsync` argument. Fail only the intended log replacement and verify that the injection ran.
  - Depends on: none
  - Expected outcome: A confirmed failure before log replacement leaves no new recovery pending. For creation, an uncertain outcome or an unverified file after commit retains the journal and blocks further changes until recovery. An ordinary append distinguishes a confirmed failure, a committed change and an uncertain result.
  - Action receipt:
  - Execution state: pending

- [ ] E-06 Recover a committed creation in `agent_workflows/artifact_meta.py::repair` (BUG-18).
  - Validate the journal and replay the authoritative log under the lock before changing the destination. For a pending creation, require a journal for this artifact. Match its destination to both the creation event and the current path after replay. Check the artifact type if present. Require a string body, including the empty string, and a Boolean `verbatim` flag if supplied. Refuse recovery if the payload is absent or invalid, the log is missing, replay fails or the destination conflicts with the journal. Preserve the recovery evidence on refusal. Reuse the path and byte checks from E-01.
  - Treat an exact match as recovered without rewriting it. If the file is missing, publish the complete file in one replacement. Preserve a conflicting file and the journal, including the old file left by an interrupted overwrite. Tell the operator to check the conflicting file and preserve it before retrying. Verify the saved file before removing the journal.
  - If journal removal fails, report pending cleanup. Repeating a completed repair must preserve later edits and add no events. Avoid rewriting an unchanged file through the ordinary mirror repair path. In `tests/test_artifact_meta_write.py`, omit the body from the missing-payload fixture and supply a matching log.
  - Depends on: E-01
  - Expected outcome: Recovery restores the intended bytes once. A refusal preserves the file and recovery data.
  - Action receipt:
  - Execution state: pending

- [ ] E-07 Reconcile divergent log histories in the metadata store (BUG-18).
  - In `agent_workflows/artifact_meta.py::repair`, build one candidate for both preview and confirmed application. Keep the original bytes alongside the decoded events. Use `agent_workflows/artifact_meta.py::_split_lf_lines_keepends` so Unicode line separators remain part of the payload.
  - The first duplicate sequence number marks the start of the losing tail. Preserve all bytes before that event. The branches share the history before the original occurrence of that sequence number. Renumber only the losing branch's unmerged events, in their original order. For each contiguous group from one original append, set every event's `append` value to the group's new first sequence number (`seq`). Preserve the actor, timestamp and all payload values except the sequence reference described below. Refuse invalid group boundaries or a history that fails replay. Return all field changes and tail notes for display. Require confirmation before replacing the log.
  - Keep each review correction (`review_rebind`) attached to the same review event. Map each original sequence in the losing tail to its new number. For a correction in that tail, update `target_seq` only when its target review moves. Keep references to the common prefix unchanged. Validate the target in the original losing history first. Refuse an invalid target or a collision before writing. Show any target renumbering in the preview.
  - Check the original sequence and group boundaries before renumbering. Validate the winning history and the losing history with its common prefix. Reject a split within an append group. Replay the combined result before atomically replacing the log through the writer from E-01.
  - If replacement raises an error, compare the log with the original and proposed bytes under the same lock as in E-01. Report an unchanged log, a committed repair or an uncertain outcome. Stop before updating the file on that error. If the log committed but the file update did not finish, retry only the remaining repair. After an uncertain outcome, restore access and preview again before deciding what remains.
  - Depends on: E-06
  - Expected outcome: The candidate preserves the committed prefix, original groups and review identities. A retry cannot renumber the tail twice.
  - Action receipt:
  - Execution state: pending

- [ ] E-08 Make `aw meta repair` preview and apply use the same decisions as direct repair (BUG-18).
  - Use the metadata store to load and replay the log and compute repair actions. Replace the separate log parsing and renumbering with that shared decision in `agent_workflows/meta_cli.py::_compute_diverged_tail` and its caller. Preserve field comparisons, tail notes, pending moves and confirmed review rebinding. Preview must leave the filesystem unchanged, including when the journal directory is absent.
  - Apply the same recovery and history repair rules in `agent_workflows/meta_cli.py::meta_repair`. During an apply invocation, recheck the inputs under the artifact lock before any move or write. Refuse if the log, journal, move source or destination changed since that invocation computed the proposed repair. Use the helpers that run under the existing lock through application and verification. Commit a confirmed tail before dependent file changes. On refusal, report the cause without moving files or claiming a repair.
  - For a pending move, validate both paths against the records root as in E-01. In `agent_workflows/meta_cli.py::_find_pending_move_source`, require one unambiguous source belonging to this artifact. Check the identifier in the file with `agent_workflows/meta_cli.py::_parse_log_backed_mirror`. A stale status is allowed. Refuse a missing or conflicting identity, a redirected source or multiple possible sources. Repeat these checks under the lock before changing the log or moving a file, even with confirmation.
  - Before applying a proposed review binding, repeat `agent_workflows/meta_cli.py::_plan_review_rebind_actions` under the artifact lock using current review files and the proposed log. Compare the full selection, including the review file, round, reference and target sequence. If the match changes or becomes ambiguous, refuse before the first write. Append confirmed corrections through the helper from E-01 without reacquiring the lock.
  - Check the outcome of each log write before proceeding. If the tail or a review correction may have been saved, distinguish confirmed writes from uncertain ones. Retain warnings from a committed append. Verify the reported sequence against the saved log before claiming success. On uncertainty or unfinished repair, stop with exit 2 and direct the caller to preview again. Never repeat a saved correction.
  - Report the record, failure stage and safe next action. Keep journal bodies, unvalidated paths and raw exception details out of diagnostics. Distinguish a refusal before mutation from a partial repair. Preserve the existing output formats and exit codes.
  - If a repair stops after a write, report the saved changes and the remaining work separately in `agent_workflows/meta_cli.py::render_meta_repair_human` and the command result. Keep the recovery instruction visible. Use the existing diagnostic `rule` and `location` to identify the failed stage and record in compact agent output. For errors at the same stage, distinguish an unchanged log, a confirmed write and an uncertain outcome through distinct diagnostic rules. Identify any earlier confirmed writes in `evidence` using the operation and saved sequence number. Supply a safe recovery command in `next`.
  - Use the E-01 helper for preview, confirmation and recovery commands. Cover the default project and an explicit `--dir` in `tests/test_review_rebind_repair.py`.
  - Check that the directory argument still resolves to the selected project after `agent_workflows/agent_schema.py::redact_home_paths` processes the command. Keep redaction enabled. If no safe argument preserves the selection, report that the command cannot supply a safe next step. Return exit 2 under section 11.4 of the command guide. Keep any original failure and saved changes visible. Direct the caller to repeat the preview from the selected project. Use a distinct diagnostic rule for this instruction and `aw meta repair --help` in `next`.
  - Update section 15 of `docs/cli-output-contract.md` using the observed command results.
  - Depends on: E-06, E-07
  - Expected outcome: Following the preview repairs the selected project with the expected file and event groups. A changed input prevents a stale write. A partial repair reports what remains.
  - Action receipt:
  - Execution state: pending

### Task group 2: Shared writer lock

- [ ] E-02 Protect changes to the shared writer lock (BUG-19). Use a separate, stable lock as a guard through `agent_workflows/platform_lock.py::held`. Keep the existing path for the JSON owner record.
  - Place the guard beside the owner record at the path returned by `agent_workflows/ipd_lifecycle.py::finalize_lock_path` so the checkout and linked worktrees use the same guard. Check both paths against the configured checkout control root before opening them. Refuse a redirected guard or owner file and a lock directory outside that root. Report an unsafe path as an error, distinct from ordinary contention.
  - In `agent_workflows/commit_lock.py::try_acquire`, hold the guard while reading the owner record, checking whether the process is alive, reclaiming a stale lock and replacing the owner record. Return busy if the guard is already held.
  - Apply the same guarded ownership check to the early reentry path in `agent_workflows/commit_lock.py::writer_lock` and release. Before comparison or a liveness check, require a positive integer process identifier (`pid`) in the platform's supported range. Reject Booleans, strings and floats without conversion. Release the guard before entering the protected operation. A nested commit must leave the outer owner's record intact.
  - In the shared operations in `agent_workflows/commit_lock.py`, distinguish an absent record from a failed read. Reclaim a recorded lock only when a valid process identifier names a process confirmed dead. If `agent_workflows/platform_lock.py::pid_alive` returns `None`, treat the lock as busy within the existing wait budget. Report an invalid record or a read error without replacing or deleting the record. Release only when the record identifies the current process as owner.
  - In `agent_workflows/commit_lock.py::release`, hold the same guard while checking ownership and removing the record. Ensure that temporary contention does not cause the live owner to abandon its record. Preserve reentry by the owning process, bounded waits, progress messages and retries for Windows sharing violations. Propagate genuine permission errors.
  - Have the shared internal operation report whether the caller acquired the record or already owned it. Keep the existing public return types. Use `agent_workflows/contention_wait.py::wait_until` for bounded retries. Report exhausted release attempts with the record location and a retry action.
  - Distinguish a busy guard, a confirmed live writer and uncertain process liveness in progress and timeout messages. Name a live owner only when verified. Give a safe retry instruction. Never advise removing a lock based on an earlier observation.
  - Depends on: none
  - Expected outcome: Only one process can acquire the commit lock. A nested commit cannot release the outer lock.
  - Action receipt:
  - Execution state: pending

- [ ] E-09 Use the same guard and ownership rules for plan finalization (BUG-19).
  - Guard both `agent_workflows/ipd_lifecycle.py::acquire_finalize_lock` and `agent_workflows/ipd_lifecycle.py::release_finalize_lock`. Use the same guarded operations for commits and finalization. Map a busy guard to the existing contention result for each caller. Release the guard before waiting between acquisition attempts. Preserve owner details, plan identity, lock order and timeout behavior. Keep the separate lifecycle checks owned by `99caw-gin82` intact.
  - Keep the root order in `agent_workflows/ipd_lifecycle.py::_finalize_lock_roots`. In `agent_workflows/ipd_lifecycle.py::finalize` and `agent_workflows/ipd_lifecycle.py::retire_orchestrator`, release only newly acquired locks, in reverse order, on every exit. Attempt all releases even if one fails. Preserve the original failure and identify any lock still held.
  - Apply E-02's timeout messages to finalization. Keep the existing live writer diagnostic. In `agent_workflows/runner_shared.py::finalize_refusal_is_lock_contention`, recognize the new guard and uncertain liveness timeouts as contention before the transaction. Preserve bounded retries. Keep invalid records, permission errors, mixed gate failures and failed releases out of that retry path.
  - If cleanup fails during contention, report both causes and prevent automatic retry. If cleanup fails after a commit, preserve the commit identifier and transaction evidence. Report the outstanding lock separately so the operator can recover without repeating the transaction. Apply the same rule when `agent_workflows/ipd_lifecycle.py::_early_recovery_result` resumes work after a commit. Keep its preview free of writer locks.
  - Depends on: E-02
  - Expected outcome: While one process holds the shared writer lock, competing commit and finalize processes cannot claim it. A non-owner cannot remove it. A later writer can acquire it after release.
  - Action receipt:
  - Execution state: pending

### Task group 3: Worktree inspection and allocation

- [ ] E-04 Isolate the repository snapshot used in one reporting sweep (BUG-21).
  - In `agent_workflows/worktree_lease.py::memoize_worktrees`, keep a separate snapshot for each thread and canonical repository working directory. Read worktree registrations, branch references and the current commit from that repository and keep them together. Restore the outer snapshot on normal return and on exception.
  - Use one lookup for the active snapshot. Reuse it for the same working directory. Distinguish an empty snapshot from no snapshot. On a failed Git query, avoid publishing partial data or silently excluding a lane. Retain the outer snapshot.
  - Use the matching snapshot in `agent_workflows/worktree_lease.py::inspect_lane` and `agent_workflows/worktree_lease.py::enumerate_lane_candidates`. In `agent_workflows/runner_shared.py::stranded_lane_records`, use it both to decide whether to start a scan and to determine which entries to skip. Preserve one registration scan per repository per sweep. Replace global cache assertions in `tests/test_worktree_lease.py` with checks of the returned lane state and Git queries.
  - Depends on: none
  - Expected outcome: Nested or concurrent readers see only their own repository. A new sweep sees current Git state.
  - Action receipt:
  - Execution state: pending

- [ ] E-10 Publish lane owner files atomically (BUG-22, lane owner portion).
  - In `agent_workflows/worktree_lease.py::write_lane_owner`, use `tempfile.mkstemp` to create a unique temporary file in the destination directory. Close it before replacing the owner file atomically. On failure, remove only this writer's temporary file. Preserve the shared owner directory used by the checkout and its lanes, the owner fields and complete JSON output. Validate the owner target against that directory before creating the temporary file. Refuse a redirected owner file or a directory that resolves outside the checkout's configured control root.
  - Keep the checkout and linked lanes on the same owner store in both tracked layouts and layouts with external control state.
  - Depends on: none
  - Expected outcome: Each completed replacement publishes a whole record. Failed writers leave other records and temporary files intact.
  - Action receipt:
  - Execution state: pending

- [ ] E-11 Limit cleanup after a failed worktree addition to the new branch (BUG-20).
  - In `agent_workflows/worktree_lease.py::allocate_worktree`, keep branch creation, worktree attachment and cleanup under the existing thread lock. Use fresh Git queries for these decisions, even within a reporting sweep.
  - Use `agent_workflows/worktree_lease.py::_git` with separate arguments. Resolve the requested base to a single commit. Validate the branch name and the target directory under `agent_workflows/worktree_lease.py::worktrees_root` before creating the branch. Refuse an unsafe target before writing. Keep the same checks for each new attempt.
  - Before creating the selected branch at the requested commit, confirm that it is absent. If the lookup fails, report the error and stop before any write. Require a successful creation result before attaching the worktree to that branch. A failed branch creation never authorizes cleanup. After a failed add, require proof that this attempt created the branch. Check registrations and the current branch tip again. Delete only the exact, unregistered branch created by this attempt while it still points to the expected commit. Never follow a symbolic reference during cleanup. Make deletion conditional on that commit so a later change cannot be lost. Preserve the branch if any check fails or ownership is uncertain. Report the failure and any retained branch.
  - After attachment, verify the registered branch and checked out commit before returning success. If registration exists or the outcome is unclear, preserve the worktree and branch and report their locations.
  - Depends on: E-04
  - Expected outcome: A failed attachment cannot remove a sibling, a registered branch or work that advanced during cleanup.
  - Action receipt:
  - Execution state: pending

- [ ] E-03 Serialize allocation decisions within one process in `agent_workflows/worktree_lease.py::allocate_worktree` (BUG-20). Track overlapping requests before they wait for the lock. Identify the shared resource by the repository and the branch from `agent_workflows/worktree_lease.py::lane_branch_name`. Treat lane names that map to the same branch as competing requests. Give a competing request a separate attempt. Clear reservations on success and failure.
  - Use the shared checkout identity for allocation reservations across linked worktrees. Reserve the branch selected by `agent_workflows/worktree_lease.py::_attempt_scoped_lane_id` as well as the original request. Skip candidates reserved by another request. Keep both reservations through owner publication. Return the actual branch and disposition in `agent_workflows/worktree_lease.py::WorktreeHandle`. For each new, alternate or adopted lane, store the resolved starting commit in `base_commit` on both the handle and the owner record. Keep that value fixed if the requested branch moves.
  - Use fresh Git state to inspect the lane, decide whether to reuse it and select an attempt. For a new branch, use the check from E-11 immediately before creation. Extend the single lock boundary from E-11 to cover these decisions, branch creation, failure cleanup and publication of the owner record. Avoid acquiring the same lock twice.
  - Keep `agent_workflows/worktree_lease.py::lane_is_safe_to_adopt` as the ownership check. Preserve intentional reuse of an eligible lane by a later request from the same process. Never adopt a lane held by another live process or one whose ownership cannot be determined. Distinguish a missing branch from a failed Git query. If inspection fails, report the error and leave the existing work intact.
  - Before copying files into a candidate for adoption or returning it to the caller, verify that its registration names the intended managed lane directory for this checkout. Exclude the primary checkout and unrelated worktrees. Check the branch, commit and working tree with fresh Git queries as in `agent_workflows/worktree_lease.py::verify_lane_worktree_healthy`. Require a successful status query with no changes and the requested commit. Leave a known foreign or dirty worktree intact and allocate a separate attempt. Stop on a failed inspection.
  - Validate the recorded process identifier before accepting self-adoption or checking liveness. Apply the integer and range rules from E-02. In `agent_workflows/worktree_lease.py::_owner_is_live`, preserve an unknown result on a second liveness check when the process start token is unavailable. Treat invalid or uncertain ownership as a reason to allocate a separate attempt. Preserve reuse when the record is genuinely absent or the previous owner is confirmed dead.
  - If owner publication fails after attachment, preserve the worktree and report the path and branch. A fresh retry must inspect that lane again. Release the reservation even on failure.
  - Depends on: E-04, E-10, E-11
  - Expected outcome: Overlapping requests for one lane in the same process receive separate, intact worktrees. A later eligible retry can adopt its empty lane. This thread lock does not coordinate separate processes.
  - Action receipt:
  - Execution state: pending

### Task group 4: Combined verification

- [ ] E-05 Run the targeted suites, type checks and core regression gate in Required tests / validation after the preceding actions. Match the results to BUG-17 through BUG-21 and the lane owner part of BUG-22.
  - Depends on: E-08, E-09, E-03
  - Expected outcome: Each fix has a positive case and a refusal or isolation control. Existing behavior suites and type checks pass.
  - Action receipt:
  - Execution state: pending

## Project conventions discovered (Step 0)

- The artifact lock is non-reentrant. By default, `agent_workflows/platform_lock.py::acquire` raises `LockBusy` immediately if the lock is held, even by the same process. `agent_workflows/platform_lock.py::pid_alive` probes Windows process liveness safely.
- `agent_workflows/artifact_meta.py::replay` checks that each append group starts at its first sequence and shares an actor and time. The log replacement commits a change.
- `agent_workflows/reusable_ipd.py::_atomic_write_json` demonstrates unique temporary files and cleanup. Keep the worktree module's standard-library import boundary.

## Findings

| ID | Severity | Remediation Risk | Persona | Location | Summary |
|---|---|---|---|---|---|
| BUG-17 | High | Low (functionality) | Reliability, data integrity | `agent_workflows/artifact_meta.py::create` (13274-13314) | A rejected creation can leave a journal that blocks later writes. |
| BUG-18 | Medium | Low (functionality) | Reliability, data integrity | `agent_workflows/artifact_meta.py::repair` (13340-13405) | Repair rejects empty bodies, removes the journal before replay and splits event groups. |
| BUG-19 | High | Medium (functionality) | Concurrency, data integrity | `agent_workflows/commit_lock.py::try_acquire` (819-848) | Two processes can observe a free lock before either writes its claim. |
| BUG-20 | High | Low (functionality) | Concurrency, operator | `agent_workflows/worktree_lease.py::allocate_worktree` (1229-1296) | The branch check and cleanup run outside `_WORKTREE_ADD_LOCK`. One request can delete another request's live branch. |
| BUG-21 | Medium | Low (functionality) | Concurrency engineer | `agent_workflows/worktree_lease.py::memoize_worktrees` (285-346, 444-480) | Global caches can return a snapshot from another repository or thread. |
| BUG-22 (part 1) | Medium | Low (functionality) | Concurrency engineer | `agent_workflows/worktree_lease.py::write_lane_owner` (875-879) | Concurrent writers use the same `.json.tmp` file. Child 06 owns the separate roster writer. |

## Proposed changes (ordered, validatable)

1. Verify creation and append outcomes and select the project for recovery (E-01), recover committed bodies (E-06), reconcile histories without redirecting review corrections (E-07) and reuse those checks in the repair command. Report completed and outstanding work separately and preserve the selected project in follow-up commands. Verify the source of a pending move and recheck the selected review before applying a correction (E-08).
2. Guard the commit owner record (E-02) and both finalization paths. Preserve the runner's bounded retries for contention (E-09).
3. Isolate reporting snapshots (E-04), publish owner records (E-10), protect branch cleanup (E-11) and serialize allocation with verified ownership and a fixed starting commit (E-03).
4. Verify all results together (E-05).

## Deferred / out of scope (with reason)

- The research runner owns the separate roster writer `agent_workflows/research_run.py::save_rosters` for BUG-22.
  - Carrier: 19way-xag81

## Scope check

This child gates the next release and has no prerequisite plan. The eleven declared paths cover six modules, three existing test files, the proposed regression file and the command guide. The existing file formats remain compatible. No migration is required.

Deliver each task group with its tests. Keep both writer implementations together. Finish any commit or finalization already using the previous locking protocol before switching writers. If interrupted, inspect the last action receipt and rerun the corresponding tests before continuing. Do not deploy a partially updated group.

- Metadata recovery and tail repair need `agent_workflows/meta_cli.py`. Update `tests/test_artifact_meta_write.py` to separate a missing body from an empty string and inject failure at the intended write.
- Plan synchronization in lifecycle child `99caw-gin82` (`E-05`, `BUG-12`) and readiness updates in evidence child `27tay-qot73` (slated for replacement Set `evtrace26`, `BUG-16`) rely on the append outcome in E-01. The readiness command directs callers to a repair preview in the selected project. E-08 preserves that selection through apply and confirmation. Verify these contracts with local fixtures, independently of either sibling.
- This child owns the shared writer protocol in `agent_workflows/ipd_lifecycle.py`. Lifecycle child `99caw-gin82` owns the separate start and completion checks. Preserve both sets of tests.
- Snapshot isolation needs `agent_workflows/runner_shared.py` and `tests/test_worktree_lease.py`. The runner also classifies writer lock timeouts for retry. Preserve the public reporting and adoption contracts.
- The runner uses the starting commit from E-03 to calculate each lane's changes. Child `19way-xag81` E-03 owns the comparison of lane starting commits at integration (BUG-33). Verify the value passed to the runner here using the existing single-lane interface.

## Required tests / validation

Run from the repository root with the test dependencies in `pyproject.toml` "[dependency-groups]". Use Python 3, Git, the configured test selection and randomization, and a filesystem that supports file locks and symbolic links. Group cases differing only in data as specified in `GUIDING_PRINCIPLES.md` "Tabulated and table-driven tests". Keep ordered races, failure recovery and retries separate. For each assigned defect, capture a failing behavioral case before the first action that changes that behavior. Run the same case after the fix and retain both results for V-05. Keep passing controls. In E-05, run all five commands on the combined changes. Require exit code 0 for each command, no test failures and no type errors.

- `python3 -m pytest -v tests/test_storage_and_lock_bugs_bugaudit2.py tests/test_artifact_meta_write.py tests/test_artifact_meta_read.py tests/test_artifact_meta_line_splitting.py tests/test_meta_repair_cli.py tests/test_review_rebind_repair.py tests/test_ipd_authoring.py`
- `python3 -m pytest -v tests/test_commit_lock.py tests/test_contention_wait.py tests/test_finalize_sendback.py::FinalizeLockContentionTests tests/test_companion_ipd_lifecycle.py::TestCompanionMetadataSelectorsAndLocking tests/test_ipd_lifecycle_cli.py::RollbackFailureSemanticsTests`
- `python3 -m pytest -v tests/test_worktree_lease.py tests/test_worktree_lease_stdlib_only.py tests/test_clean_target_control_state.py tests/test_lane_owner_record_anchoring.py tests/test_nfs_worktree_recovery.py tests/test_runner_shared.py::StrandedLanePredicateTests`
- `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/meta_cli.py agent_workflows/commit_lock.py agent_workflows/ipd_lifecycle.py agent_workflows/worktree_lease.py agent_workflows/runner_shared.py tests/test_storage_and_lock_bugs_bugaudit2.py tests/test_artifact_meta_write.py tests/test_review_rebind_repair.py tests/test_worktree_lease.py`
- `python3 -m pytest` for the core regression gate.

## Spec / documentation sync

The metadata specification `45xew-rij49`, sections 4.2, 4.3 and 4.7, requires a durable journal, confirmed tail repair and an unchanged committed prefix. In `docs/cli-output-contract.md` "aw meta repair <id6> [--apply] [--confirm]", describe both canonical and legacy identifiers. Show how to retain the selected project with `--dir` from the first creation error through preview, confirmation and recovery. Explain when to repeat the preview from the selected project because redaction would change the directory argument. Document safe retry after an interrupted creation or repair, missing and empty bodies, and preservation of conflicting files. Explain why a previous path alone cannot establish which file to move. Explain how confirmation preserves the review identified by a renumbered event and when a changed review selection requires a fresh preview. Show how a fresh preview distinguishes a saved tail or review correction from a pending change after an uncertain write. Explain how scripts can identify confirmed and uncertain writes in compact output. Retry only the remaining work. Preserve the existing command flags, exit codes and storage formats. Update the affected diagnostics and function descriptions. Explain the destination checks and when the private journal is retained or removed. Distinguish confirmed and uncertain log writes. Explain why an unknown owner status prevents lock reclamation, when allocation preserves a branch and how long a repository snapshot lasts. Describe the shared writer guard, recovery from a failed release after commit and the process-local allocation guarantee. No specification change is required.

## Open questions

None.

<!-- To add an open question that requires a human decision, run:
     aw oq add <id6> --from-json <FILE|->
     (uses the structured aw.question/v2 schema; do not write legacy ### OQ-* Markdown blocks). -->

## Validation and cross-check (verify before reporting done)

Validation-state rule: Inspect the evidence in a separate pass. Do not mark a `V-*` item complete from memory or from its matching execution checkmark. The accepted results are `blocked`, `failed`, `pass` and `pending`. Finalization requires `pass` for every check.

For each required runtime observation, such as a run, dispatch or transition, name the code path or sibling `E-*` item that produces it. Without that link, the plan lacks the scope to demonstrate the behavior. This rule does not apply to a diff, file contents or a test result.

- [ ] V-01 validates E-01
  - Required evidence: Paste named creation and append results for each failure boundary.
    - **Creation.** Exercise a dry run, a competing creator, an existing journal, a sequence mismatch and a validation failure. Inject failures during journal replacement and log replacement before the destination changes. Verify that each failure reached the intended operation. Compare the log, journal and destination before and after. Preserve existing recovery data. After a confirmed failure before commit on a fresh identifier with no prior journal or log, verify that neither file exists. Retry creation with valid inputs and then append. For an existing healthy record, append at its current sequence. In the competing case, require one creation and no change to the winner's data from the other writer.
    - Check that an existing destination survives a refusal without `overwrite`. Repeat with explicit overwrite and verify the complete new file. In `agent_workflows/artifact_meta.py::batch_writes`, create two records and append to one. Reopen both after the batch and verify their files and replayed states.
    - Inject a journal replacement failure. Verify that no temporary copy of the body remains and an unrelated file survives. For a pending journal, check owner-only access on systems that enforce Unix permissions.
    - On POSIX, create a log in a subprocess with a file creation mask of `022`. Require mode `0644`. Change the mode to `0640`, append an event and verify that the log retains `0640`. See `tests/test_atomic_write_mode.py::run_aw` for mask isolation.
    - Place an unrelated file at the temporary path the original log writer derives from the process identifier. Force an ordinary append to fail after writing the temporary log but before replacement. Verify that the unrelated file, log and header remain byte-identical and that no new temporary file remains. Test a redirected log and a log directory linked outside the records root separately. Require refusal without changing the linked target or publishing a new journal.
    - **Commit outcome.** Have the log writer replace the log and then raise an error. Require exactly one creation event and no claim that nothing changed. If the file is incomplete, verify that the journal survives and the error names the repair command. Repeat with the log temporarily unreadable during the outcome check. Verify an uncertain result, an intact journal and no body write. V-06 covers recovery after access returns.
    - **Ordinary append.** On fresh records, preview a status transition and require `dry_run=True` and `committed=False`. Separately, refuse a stale `expect_seq`. Neither operation may change the log or header. With the correct sequence, inject a failure before log replacement and require `committed=False` and unchanged bytes. Retry once and verify one transition. Separately, replace the log and then raise an error. Require `committed=True` with a warning and exactly one transition. Repeat with a header failure and a cache failure separately. Check the saved header against the reported outcome. When the log is unreadable during the outcome check, require an explicit uncertainty error. Restore access and verify the saved event count and state without another append.
    - **Body write.** Inject a body write failure after log replacement. Check that the caller receives the write error with the committed outcome and repair command. Verify that the pending journal blocks both an append and another creation attempt. With only record and state directories in the context, verify that the error directs the user to enter the selected project before previewing recovery.
    - Check the preview instruction from the creation error before running any repair. With a verified project root, test the default project and a different project whose name contains spaces. Parse the command without a shell. Verify that the short form selects the default project and the explicit directory selects the other project from the same working directory. V-08 follows the rendered commands through recovery.
    - For a fresh identifier, start an ordinary append with `expect_seq=1` and a valid transition. Pause it immediately before lock acquisition. While it waits, have another writer create the record, commit sequence 1 and fail the body write. Let that writer release the lock. Resume the append. Require a pending recovery refusal, an unchanged journal and log, and no artifact file. V-06 verifies the retry after recovery.
    - With explicit overwrite enabled, test creation with a redirected journal, a parent link outside the records root and an `@repo/` destination outside that root. Require no writes. Inject a body failure during an allowed overwrite. Verify that the old file is byte-identical and no intermediate file mixes its body with the new header.
    - Compare normal Markdown and verbatim creation with trailing spaces and extra final newlines. Inject a cache refresh error after publication. Verify one committed event, the correct file and a fresh read after restoring the cache.
  - Observed evidence:
  - Result: pending
- [ ] V-06 validates E-06
  - Required evidence: Paste direct repair results using `agent_workflows/artifact_meta.py::repair` on fresh copies of the creation fixtures.
    - Recover an empty body with a valid log. Test a verbatim body separately. On success, check the complete file, unchanged log, journal removal and result of repeating the repair. Test a missing or invalid body, a missing or invalid log, a mismatched identifier, type or destination, a destination outside the permitted root and intervening edits separately. Require a refusal, unchanged files, log and journal. Verify that a failed write preserves the recovery data. Also start with the correct complete file and a pending journal. Require verification and journal removal. Edit the body after recovery and show that another repair preserves the edit.
    - Use a temporary directory beside the fixture's records root as a protected control. Test a parent link leading there and a cache path beginning with `@repo/` that would select a file there. Use a plan record and test direct recovery for each path. Require refusal without changing the control, log, journal or artifact. Separately test a redirected journal, an invalid `verbatim` flag and a journal matching only the original path after a logged move. Preserve valid records with an omitted flag.
    - Verify that reading a repository-relative roadmap at a Git revision still returns its metadata. See `tests/test_artifact_meta_read.py::test_read_at_v2_type_specific_mirrors_all_supported_types` for a fixture.
    - Restore access after the uncertain write in V-01 and recover without a second event. Repeat with a log that never committed and require refusal. Keep a conflicting old file after interrupted overwrite, preserve it separately and retry recovery at the now vacant destination.
    - Repeat the interrupted creation with the paused append from V-01. After the refusal, repair the record and verify the original body at sequence 1. Retry the same transition at `expect_seq=1`. Require the transition at sequence 2, a matching header and no journal.
    - Interrupt journal removal after verifying the complete file. Require a visible cleanup failure. Retry and verify that only the journal disappears. Repeat with verbatim Markdown containing trailing whitespace and mixed line endings. Compare saved bytes after each retry.
  - Observed evidence:
  - Result: pending
- [ ] V-07 validates E-07
  - Required evidence: Paste the direct repair results and compare original and reconciled events.
    - Start with a valid committed prefix whose JSON has different spacing between fields from the default encoding. Begin the losing tail with a duplicate sequence. Include a multi-event append followed by a separate append and a message with literal Unicode line separators. Without confirmation require no writes. After confirmation verify exact prefix bytes, consecutive sequence numbers, one shared first sequence per group, original actors, timestamps, order and payloads for these events. Verify successful replay.
    - Give each branch a different review at sequence 3 after two common events. Add a correction at sequence 4 on the losing branch targeting its review. After repair, require the winning review at 3 to keep its reference. Require the losing review at 4 to receive the corrected reference from the event at 5 with `target_seq=4`. Check the replayed reviews and exact winning bytes. Separately verify an unchanged target in the common prefix. Reject a target that names a review only on the winning branch and a correction that creates a duplicate reference and round.
    - Test a partial group, inconsistent actors or times within a group, a sequence gap and an incompatible transition separately. Reject each before writing. Keep both histories intact.
    - Repeat the failure before log replacement and redirected log cases from V-01 during confirmed repair. Verify both histories and the protected files are unchanged. Remove the fault and verify that one retry reconciles the history.
    - On POSIX, verify that confirmed repair preserves a log mode of `0640`. Separately, replace the log and then raise an error. Require a committed tail and an untouched artifact. Repeat with the log unreadable during verification. Require an uncertain outcome and no artifact write. Restore access, preview and complete each repair. Verify that the reconciled log stays byte-identical.
    - Fail the file update after replacing the reconciled log. Require a visible committed result and a repair instruction. Reopen, retry and verify that the reconciled log stays byte-identical and the file matches replay.
  - Observed evidence:
  - Result: pending
- [ ] V-08 validates E-08
  - Required evidence: Paste named results from `aw meta repair <id6>` with exit codes. Use independent copies of V-06 and V-07 fixtures. Run a successful preview and apply with a canonical identifier and separately with a legacy six-character identifier. Compare human, `--json`, `--agent` and `--agent --verbose` results. Check agent records with `agent_workflows/agent_schema.py::validate_agent_record`.
    - Verify preview and apply for empty and verbatim bodies. Require exit 0, no preview writes and the same recovered bytes and event count as direct repair. Repeating apply must report no work without rewriting the file. On a clean fixture without a journal directory, verify preview does not create it.
    - For every invalid recovery input in V-06, require exit 2 on preview and apply without changes, even with confirmation. Use a distinct synthetic body marker and a separate marker in an invalid destination. Check that neither appears in human or JSON refusal output. Require a cause and a recovery action in both. Check the cause and recovery command in both agent modes. Apply the same privacy checks to both output streams in every mode. A write failure must report incomplete recovery and allow a fresh retry.
    - During one apply invocation, change the journal, log, pending move source or destination after the command computes the action and before the locked check. Test each separately. Require refusal without overwriting the intervening change or moving a file.
    - Start with the pending move in `tests/test_meta_repair_cli.py::test_move_repair_completes_pending_move_without_new_event`. Separately supply a different record at the old path, a source with no identifier, two distinct former paths with the same artifact identifier and a source redirected outside the records root. Require exit 2 on preview and confirmed apply. Check that the log and all sources remain unchanged and the destination remains absent. Restore the unique matching file with its old status and verify one move without a new event.
    - Preview the V-07 history. Verify every field change and tail note in human and full JSON output without mutation. Check the compact preview for `applied=false` and the confirmation command in `next`. Require `--apply` alone to exit 2 without edits. Compare `--apply --confirm` with direct confirmed repair. Verify identical logs, matching files and replayed fields. Require exit 2 and unchanged files for invalid histories. Repeat both replacement errors from V-07. Require exit 2 and distinguish the saved tail from the uncertain result. Follow the new preview through recovery and compare with direct repair.
    - Repeat the V-07 review cases with matching review files for the expected bindings. Verify that preview shows the target change from 3 to 4. Compare the saved log and both replayed bindings with direct repair after confirmation. Require no additional correction on retry and no writes for invalid histories.
    - Compare the V-07 file failure after log replacement with a refusal before any write. Require exit 2 for both. Verify that the partial report identifies the saved log and failed file update. Check the human recovery instruction and compare reported changes with the files. In both agent modes require `kind=error`, `verified=false`, `complete=false`, a diagnostic identifying the stage and record, and a recovery command in `next`. Follow the recovery instruction on the temporary repository and verify that only the file still needs repair.
    - **Project selection.** Give two temporary projects the same plan identifier and relative path. Use different logged states and stale metadata headers. Store the selected project's records in a companion directory and include a space in the project name. See `tests/test_readers_cache_parity.py::test_companion_fixture_find_cache_parity`. From the other project, run the repair preview with `--dir` and follow its apply command from the same working directory. Parse the arguments without a shell. Repeat in each output mode on fresh fixtures. Verify that only the selected header changes, both logs and reviews remain byte-identical and the other plan stays untouched.
    - Repeat with a new record in the selected project and an existing record with the same identifier in the current project. Pass the selected context from `agent_workflows/meta_cli.py::meta_context` to creation and fail the body write. Follow the preview instruction from that error and then the apply command. Verify that only the selected project recovers its body and clears its journal. Check both logs for unchanged event counts since the failure.
    - Place both projects under the same synthetic home directory inside the fixture. Include `home` followed by a synthetic user name in the path so that absolute paths trigger redaction. Check the directory in the rendered follow-up command before running it. Require the selected root in all four modes and repeat the file checks.
    - Separately simulate a preview for which no directory argument preserves the selected project after redaction. Require exit 2, unchanged files and an instruction to repeat the preview from the selected project. In both agent modes, verify the diagnostic rule, error record and `aw meta repair --help` in `next`.
    - In `tests/test_review_rebind_repair.py::test_meta_repair_review_rebind_end_to_end_none_to_str`, check the existing short confirmation command from the selected project. From another project, verify that preview and refusal without confirmation both retain the selected project and `--apply --confirm`. Follow the command and check that only the selected log gains the binding. Repeat the partial repair case across projects and verify that the recovery command still targets the selected project.
    - Fail the cache update after the review correction commits. Require exit 2, a visible warning identifying the saved correction and guidance to resume repair. Reject a claim that the earlier sequence is the verified result. Repeat with an unverifiable append after replacement. Require exit 2 and an explicit uncertainty diagnostic. Restore access and follow each recovery instruction. Verify one correction in the log and compare the final sequence with replay.
    - Compare compact agent records for a review correction that failed before replacement, one saved before the cache failure and one whose write outcome is uncertain. Check the diagnostic rules without reading verbose details. Include a confirmed tail repair before a failed correction. Verify that compact evidence identifies the saved tail and its sequence without claiming the correction was saved. Compare with the reopened log and the verbose result.
    - During confirmed application, after selecting the only eligible review and before the locked recheck, add another eligible file for the same round. Separately replace the original candidate with a different unique match. Require exit 2, a fresh preview instruction, no new event and no change to either the intervening edits or the plan. Include a pending header repair to verify it did not run first. Restore the original selection and verify one correction on retry.
    - Keep pending move and review rebinding tests passing. Compare section 15 of the guide against the recorded commands, exit codes and recovery steps.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste results from process tests with bounded waits. Use two committers. Test both a missing owner record and a record for a dead process. Synchronize two contenders before acquisition. Keep the winner alive until the other contender reports its result. Require one success, one busy result and an owner record that identifies the winner. Verify that another writer can acquire the lock after release.
    - Use `agent_workflows/commit_lock.py::writer_lock` with `timeout=0` and `required=False` for both attempts. Require the busy caller to yield false. Also test a required lock with a positive wait budget, progress and timeout diagnostics. Check non-owner release, nested entry, retry after a Windows sharing violation and refusal on a directory permission error.
    - Pause one writer inside the guard after reading the owner and before publishing its claim. Start the other outside the guard and require it to report busy before resuming the first. Repeat with the writer roles reversed. Separately hold the guard during release, let it go within the wait budget and verify that the owner removes its record. Hold the guard past the release budget, verify a visible failure with the owner record intact, then release the guard and retry.
    - Repeat the paused claim with one contender in a linked worktree of the same temporary checkout. Verify exclusion before the owner record exists. Separately redirect the guard, the owner file and the lock directory to protected fixture locations. Require acquisition and release to report errors without changing those locations or removing the owner record.
    - Hold the guard with no owner record through a required acquisition timeout. Separately simulate an owner with unknown liveness and a confirmed live owner. Capture progress and refusal messages. Require the correct cause, a safe retry instruction and a live owner claim only in the confirmed case. Check the owner record remains absent or unchanged.
    - Use otherwise valid owner records with missing, zero, negative, out-of-range, Boolean, string and floating-point process identifiers. Include the current process identifier stored as a float. Check acquisition and release. Require refusal without entering the protected operation, changing the owner bytes or treating a malformed record as a nested commit. Keep the valid nested call as a control.
    - Simulate an unreadable owner record, malformed JSON and an indeterminate liveness check for a different process. Check that acquisition fails or times out as specified in E-02, the protected operation never starts and a non-owner release leaves the original bytes intact. Restore a readable record with a confirmed dead owner and verify immediate reclamation.
  - Observed evidence:
  - Result: pending
- [ ] V-09 validates E-09
  - Required evidence: Paste results for two finalizers and for a committer competing with a finalizer. Repeat the V-02 contention and ownership cases on fresh records, including missing and dead owners. Use zero wait for the competing claim in each pair and a positive wait budget for the separate progress tests. A busy finalizer raises `TransactionLockError`. A busy optional commit yields false.
    - For progress checks here and in V-02, use a controlled clock and advance it past a reporting interval before the timeout. Check a progress message while the lock is busy, then advance to the timeout and check the refusal.
    - Check one winner for each pair, both orders for the mixed pair, non-owner release, bounded waits, progress, sharing retries, permission errors and reacquisition. Verify the outer finalizer retains its plan identifier and owner bytes after a nested commit.
    - Repeat the linked worktree and redirected path checks from V-02 with a finalizer. Verify that an unsafe path prevents the transaction and does not trigger a runner retry.
    - Pass the actual timeout messages to `agent_workflows/runner_shared.py::finalize_with_contention_retry` using a temporary run and a controlled finalizer. For each contention case, allow the next attempt to succeed. Verify one wait event and no use of the correction budget. Require no retry for an invalid record, permission error, mixed gate failure or release failure. Check the retry bound under persistent contention with `tests/test_finalize_sendback.py::FinalizeLockContentionTests`.
    - Exercise finalization and orchestrator retirement with two temporary lock roots. Fail the second acquisition with contention and separately with a permission error. Verify that the first lock is free and no transaction ran. Fail one release separately and confirm that the other still completes. Correct the fault and verify recovery. Use `tests/test_companion_ipd_lifecycle.py::TestCompanionMetadataSelectorsAndLocking` for the setup.
    - Combine contention on the second root with failure to release the first. Require both causes in the result and no runner retry. Separately fail release after a successful commit and after resuming a committed transaction. Verify that the result preserves the commit identifier and evidence, identifies the outstanding lock and triggers no automatic retry. After cleanup, check the Git history for exactly one lifecycle commit. Use `tests/test_ipd_lifecycle_cli.py::RollbackFailureSemanticsTests.test_postcommit_committed_incomplete_and_resume` for the resume setup. Verify that a preview still takes no writer lock.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste results for two temporary repositories with different commits and overlapping lane names. Check nested scopes, restoration after an exception, concurrent threads, candidate lists, the runner's stranded lane report and fresh reads after the scope ends. Verify one registration scan per repository per sweep. Compare the reported lanes, branches, registrations and requested base commits with independent Git queries for each repository. During a sweep, change a branch and verify the next sweep sees the new tip.
    - Check that a nested scan in the same repository reuses the outer snapshot. Use a repository with no lanes and another with a stranded lane. Exercise both reporting filters. Fail one registration scan and require a visible error or unknown lane requiring attention. Check that the outer snapshot still works and a fresh scan after recovery finds the lane.
  - Observed evidence:
  - Result: pending
- [ ] V-10 validates E-10
  - Required evidence: Paste named results for lane owner publication in `agent_workflows/worktree_lease.py::write_lane_owner`.
    - Verify that the checkout and a linked lane read the same owner record. Redirect the owner file and, separately, its directory to a protected location in the temporary fixture. Require the writer to refuse before creating any file there. Verify unchanged bytes at the target. Also check owner publication and discovery with external control state using `tests/test_clean_target_control_state.py::TestCleanTargetControlState`.
    - Start with a complete owner record. Synchronize two writers with distinct payloads for one lane. Pause both before replacement, then let one finish while the other waits. Call `agent_workflows/worktree_lease.py::read_lane_owner` before either replacement, between replacements and after both finish. Require the original record, the first writer's complete record and the second writer's complete record in that order. Require both writes to succeed and no temporary files to remain. Inject a replacement failure separately and verify that the previous record stays readable and the failed writer removes its temporary file.
  - Observed evidence:
  - Result: pending
- [ ] V-11 validates E-11
  - Required evidence: Paste named branch creation and cleanup results for real temporary repositories.
    - Redirect a proposed lane directory outside the temporary worktree root. Verify refusal before branch creation, owner publication or any write at the target. In a separate cleanup case, substitute a symbolic reference pointing to a sibling at the same commit. Require the sibling and its reference to survive.
    - Fail `git worktree add` after this attempt successfully creates a branch while a sibling branch already exists. Verify that the sibling survives and cleanup removes only the new unregistered branch. Retry and require normal allocation from fresh Git state. In a separate case, have another writer create the target branch just before this attempt tries to create it. Require refusal and preservation of that branch.
    - Fail the lookup of the selected branch immediately before creation. Verify that no branch, worktree or owner record changes. Separately fail the registration scan during cleanup. Then advance the new branch between the final tip check and deletion in a fresh case. Require a visible failure in each case. Inspect Git directly to verify that existing branches, the unverified branch and the advanced commit survive in their respective cases.
    - Return an error after Git registers the worktree. Require the registration and branch to survive. Separately verify that checking out an unexpected commit prevents successful allocation and the diagnostic identifies the retained work.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste results from tests with a temporary Git repository and synchronized threads. Pause the first allocation before it publishes ownership. Start a second allocation for the same lane and wait for it to register the competing request before resuming the first. Require different returned paths and branches, both at the requested commit. Check both Git registrations and each matching owner record. Test default adoption and `allow_adopt=False`. Separately, show that a later request from the same process can adopt its eligible empty lane.
    - Repeat the overlap test with two spellings that map to one branch, such as `sample:attempt2` and `sample_attempt2`. Require separate worktrees with distinct branches and owner records. For an eligible empty lane, separately simulate another live owner and an unknown owner. Require a new attempt and unchanged original worktree and owner bytes.
    - Repeat the overlapping allocations and later adoption with a separate base branch pointing to a commit older than `HEAD`. Record its full commit identifier with Git before allocation. Compare it with each lane's initial commit and the `base_commit` values in its handle and owner record. Advance only the base branch. Use `agent_workflows/runner_shared.py::build_lane_outcome` with the returned handles and real Git queries. Require the original starting commit and no changed files for the untouched lanes.
    - With another local owner and a recorded start token, simulate a live process, an unavailable token and then an inconclusive process check. Separately store the current process identifier as a float and test a Boolean identifier. Require the adoption check to refuse and allocation to leave the original lane and owner intact in each case. Confirm adoption for an eligible lane with a dead owner and separately with no record.
    - Keep work in the original `sample` lane so the allocator selects `sample:attempt2`. Pause before publishing its owner. From a linked worktree in the same temporary repository, request `sample_attempt2` with adoption enabled. Register the competing request before resuming the first. Check that the two returned handles name distinct registered branches and paths. Verify both dispositions, owner records and the original work. After both requests finish, verify that a sequential retry can adopt the eligible empty attempt.
    - Fail the initial branch lookup during lane inspection. Verify that the allocator reports the error, leaves the lane and owner unchanged and creates no new attempt. Restore inspection and verify that a fresh request can adopt the eligible empty lane.
    - Register an otherwise empty worktree on the requested lane branch outside the managed lane directory in the temporary repository. Require a separate attempt. Verify that the original worktree received no files or owner update. Separately fail the Git status query on an eligible lane. Require a visible failure with no new attempt or writes. Restore the query and verify normal adoption.
    - Repeat allocation inside a snapshot taken before a lane was created. With `allow_adopt=False`, require a fresh attempt and the original lane intact. Check that subsequent inspection outside the sweep sees both.
    - Repeat the failed add from V-11 and verify the next request can claim the original lane. Fail owner publication after successful attachment separately. Require a visible error, an intact registered branch and no stale reservation. Restore publication and verify a later eligible retry adopts the lane and writes a complete record.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste the actual targeted and core pytest output and mypy results with exit codes. Map each defect and control to cases that actually ran in this checkout. Show each original failure and the passing result after the fix. Account for skips and deselections. Run any missing required case explicitly and include its result before claiming coverage.
    - Compare the final results with V-01 and V-06 through V-08 for metadata, V-02 and V-09 for writer exclusion, and V-04, V-10, V-11 and V-03 for worktree isolation. Include the guide comparison and the affected function descriptions.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: The three implementation groups share a regression file. Each action has its own receipt. The fourth group owns combined verification. E-05 checks the repair command, competing writers and worktree allocation together after E-08, E-09 and E-03.

Execution contract (do not execute before explicit human approval):

1. Do not execute this rejected plan. Split it into the three domain-focused child plans plus Order-00 orchestrator defined in Round 3 Step R6 (`storlock26`), carrying all six defect assignments (`BUG-17` through `BUG-21` and `BUG-22` part 1), all eleven `E-*`/`V-*` obligations, the `19way-xag81` carrier, and `blocks_release: next`. Each replacement plan requires fresh review, zero open questions, and explicit human approval.
2. **Scope fence:** The declared paths are `agent_workflows/artifact_meta.py`, `agent_workflows/meta_cli.py`, `agent_workflows/commit_lock.py`, `agent_workflows/ipd_lifecycle.py`, `agent_workflows/worktree_lease.py`, `agent_workflows/runner_shared.py`, `tests/test_storage_and_lock_bugs_bugaudit2.py`, `tests/test_artifact_meta_write.py`, `tests/test_review_rebind_repair.py`, `tests/test_worktree_lease.py` and `docs/cli-output-contract.md`. Do not expand scope casually. If the work requires an extra path, make the edit and justify that path with `--scope-reason` at finalization. Supply `--scope-ack` for each unchanged declared path.
3. **Honesty rule:** You MUST paste the actual runner output for every check. Never claim an unrun test passed.
4. **Path-scoped commits:** Commit only your own changes. Use `aw commit <plan> -- <paths>` with the executing plan's ID. Never push without explicit authorization.
5. **Lifecycle transition:** After every action is performed and every validation passes, the plan must be finalized. In a managed lane, report results to the runner, which owns finalization. Otherwise the executor runs `aw ipd finalize <plan> --actor <agent/model> --message "<summary>" --apply`.
