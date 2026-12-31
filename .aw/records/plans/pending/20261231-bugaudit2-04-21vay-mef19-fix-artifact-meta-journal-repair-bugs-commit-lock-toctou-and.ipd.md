---
id: 21vay-mef19
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/21vay-mef19.jsonl; use `aw show 21vay-mef19`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix artifact_meta journal/repair bugs, commit_lock TOCTOU, and worktree_lease races

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix five verified storage, journal recovery, locking, and worktree concurrency bugs in `artifact_meta.py`, `commit_lock.py`, and `worktree_lease.py` (`BUG-17`, `BUG-18`, `BUG-19`, `BUG-20`, `BUG-21`, and the `worktree_lease.py` half of `BUG-22` from assess-bugs run `20261231-183550`).

```mermaid
flowchart TD
    AM["artifact_meta.create / repair"] --> J["Atomic journal after lock + validate; keep until log replay passes"]
    CL["commit_lock.try_acquire"] --> OS["OS lock / O_CREAT|O_EXCL around stale check + write"]
    WL["worktree_lease.allocate_worktree"] --> L["Hold _WORKTREE_ADD_LOCK across inspect/check/add/delete"]
    WL --> C["Thread-local repo-keyed memoize_worktrees + mkstemp write_lane_owner"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Metadata journal and repair safety

- [ ] E-01 Fix `BUG-17` and `BUG-18` in `agent_workflows/artifact_meta.py::create` and `repair`: write `operation_journal/<id>.json` atomically only after acquiring the artifact lock and passing pre-commit validation (unlink on failure before Step 1 commits; retain only after `_atomic_replace_fsync` succeeds); in `repair()`, accept empty-string `body=""` (`if body is None:` instead of `if not body:`), validate/replay the log before unlinking `j_file`, refuse journal materialization when `log_path` is absent, and preserve multi-event atomic append grouping when resequencing `tail_events`.
  - Depends on: none
  - Expected outcome: Failed `create()` leaves no poison journal blocking subsequent `append()` or allowing `repair()` to overwrite/orphan; empty-body `create()` journals recover cleanly; multi-event tail groups keep shared `append` ids.
  - Action receipt:
  - Execution state: pending

### Task group 2: Lock mutual exclusion and worktree races

- [ ] E-02 Fix `BUG-19` in `agent_workflows/commit_lock.py::try_acquire`: guard stale-PID inspection, reclaim, and `_write_lock` replacement with a companion OS lock (`platform_lock`) or `os.open(..., O_CREAT | O_EXCL | O_WRONLY)` so two concurrent processes cannot both return `True`. Note: update `ipd_lifecycle._acquire_finalize_lock` only if a shared helper fits without editing `ipd_lifecycle.py` in this lane (otherwise leave a note for follow-up since Order 02 owns `ipd_lifecycle.py`).
  - Depends on: none
  - Expected outcome: Two barrier-synchronized subprocesses racing on an absent or stale lock produce exactly one `True` and one `False`.
  - Action receipt:
  - Execution state: pending

- [ ] E-03 Fix `BUG-20` in `agent_workflows/worktree_lease.py::allocate_worktree`: hold `_WORKTREE_ADD_LOCK` across `inspect_lane`, `_attempt_scoped_lane_id`, `pre_call_branch_existed`, `git worktree add`, and failure-path `git branch -D`.
  - Depends on: none
  - Expected outcome: Concurrent `allocate_worktree(repo, same_lane_id)` calls yield distinct branches without deleting a sibling thread's live lane branch.
  - Action receipt:
  - Execution state: pending

- [ ] E-04 Fix `BUG-21` and the `worktree_lease.py` half of `BUG-22` in `agent_workflows/worktree_lease.py`: store `memoize_worktrees` state in `threading.local()` (or `ContextVar`) keyed by `os.path.realpath(str(repo_root))`, and switch `write_lane_owner` from fixed `.json.tmp` to `tempfile.mkstemp` in `path.parent` with cleanup on failure before `os.replace`.
  - Depends on: none
  - Expected outcome: Nested/concurrent multi-repo `memoize_worktrees` never cross-contaminate cache entries, and concurrent `write_lane_owner` calls never raise `FileNotFoundError` or write truncated JSON.
  - Action receipt:
  - Execution state: pending

### Task group 3: Regression tests

- [ ] E-05 Add behavioral regression tests in `tests/test_storage_and_lock_bugs_bugaudit2.py` covering `BUG-17`, `BUG-18`, `BUG-19`, `BUG-20`, `BUG-21`, and `write_lane_owner` (`BUG-22`).
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: New regression suite and `mypy` pass with 0 errors.
  - Action receipt:
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/platform_lock.py` already provides cross-platform OS file locking (including safe Windows `pid_alive`).
- `agent_workflows/reusable_ipd.py::_atomic_write_json` already uses `tempfile.mkstemp` in `path.parent` with cleanup.
- Run tests bare with `python3 -m pytest`.

## Findings

| ID | Severity | Remediation Risk | Persona | Location | Summary |
|---|---|---|---|---|---|
| BUG-17 | High | Low (functionality) | Reliability, data integrity | `artifact_meta.py::create` (13274-13314) | Failed `create()` leaves poison `operation_journal/<id>.json`. |
| BUG-18 | Medium | Low (functionality) | Reliability, data integrity | `artifact_meta.py::repair` (13340-13405) | Deadlocks empty-body `create()`, unlinks journal before replay, splits tail append groups. |
| BUG-19 | High | Medium (functionality) | Concurrency, data integrity | `commit_lock.py::try_acquire` (819-848) | Read-check-replace TOCTOU race breaks mutual exclusion. |
| BUG-20 | High | Low (functionality) | Concurrency, operator | `worktree_lease.py::allocate_worktree` (1229-1296) | Branch check/delete outside `_WORKTREE_ADD_LOCK` can delete sibling live branch. |
| BUG-21 | Medium | Low (functionality) | Concurrency engineer | `worktree_lease.py::memoize_worktrees` (285-346, 444-480) | Unkeyed thread-unsafe globals leak cache across repos/threads. |
| BUG-22 (part 1) | Medium | Low (functionality) | Concurrency engineer | `worktree_lease.py::write_lane_owner` (875-879) | Fixed `.json.tmp` races under concurrent writers (`research_run.save_rosters` is in Order 06). |

## Proposed changes (ordered, validatable)

1. Make `artifact_meta.create()` journal lifecycle atomic and fix `repair()` edge cases (E-01).
2. Make `commit_lock.try_acquire()` race-free (E-02).
3. Expand `_WORKTREE_ADD_LOCK` critical section in `allocate_worktree` (E-03).
4. Make `memoize_worktrees` thread-local and repo-keyed; use `mkstemp` in `write_lane_owner` (E-04).
5. Add `tests/test_storage_and_lock_bugs_bugaudit2.py` (E-05).

## Deferred / out of scope (with reason)

- `ipd_lifecycle._acquire_finalize_lock` shares the lock file pattern with `commit_lock.try_acquire`; keep `ipd_lifecycle.py` owned exclusively by Order 02 (`99caw-gin82`) to avoid lane overlap, and address delegation as a short follow-up once Orders 02 and 04 merge.
- `research_run.save_rosters` half of `BUG-22` is handled in Order 06 (`19way-xag81`).

## Scope check

- Over-scope: none.
- Under-scope: verify Windows `PermissionError` contention retry in `commit_lock.try_acquire` stays intact.

## Required tests / validation

- `python3 -m pytest tests/test_storage_and_lock_bugs_bugaudit2.py`
- `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/commit_lock.py agent_workflows/worktree_lease.py`

## Spec / documentation sync

- N/A with reason: restores documented crash-recovery, mutual-exclusion, and repo-isolation invariants.

## Open questions

None.

<!-- To add an open question that requires a human decision, run:
     aw oq add <id6> --from-json <FILE|->
     (uses the structured aw.question/v2 schema; do not write legacy ### OQ-* Markdown blocks). -->

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste pytest output proving failed `create()` leaves no journal and does not block existing `append()`, empty-body `create()` journal recovers cleanly via `repair()`, and diverged tail multi-event group keeps shared `append` value.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste pytest output proving barrier-synchronized subprocesses racing on absent and stale `commit_lock` result in exactly one winner.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste pytest output proving concurrent `allocate_worktree` calls create distinct intact branches and worktrees.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste pytest output proving `memoize_worktrees(repo_a)` never masks `repo_b` and concurrent `write_lane_owner` calls succeed with valid JSON.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste full targeted pytest and `mypy` output showing 0 errors.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (do not execute before explicit human approval):

1. Proposed by `/assess-bugs` run `20261231-183550`. Explicit human approval is required before execution.
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/artifact_meta.py`, `agent_workflows/commit_lock.py`, `agent_workflows/worktree_lease.py`, and `tests/test_storage_and_lock_bugs_bugaudit2.py`.
3. **Honesty rule:** Paste actual runner output for every test and mypy check.
4. **Path-scoped commits:** Commit only via `aw commit 21vay-mef19 -- <paths>`. Never push without explicit authorization.
5. **Lifecycle transition:** Let the runner finalize in a managed lane, or run `aw ipd finalize 21vay-mef19 --actor <agent/model> --message "<summary>" --apply`.
