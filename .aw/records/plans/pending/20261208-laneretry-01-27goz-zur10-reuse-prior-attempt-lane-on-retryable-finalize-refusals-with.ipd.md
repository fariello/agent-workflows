---
id: 27goz-zur10
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/27goz-zur10.jsonl; use `aw show 27goz-zur10`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Reuse prior attempt lane on retryable finalize refusals with a snapshot ref

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Update `agent_workflows/runner_shared.py::try_adopt_fix_it_lane`, `agent_workflows/runner_shared.py::handle_finalize_refusal`, and `agent_workflows/worktree_lease.py` to implement backlog item `49nef-hup66` across all runner hosts that share `agent_workflows/runner_shared.py::execute_item_core`. Same-run retries triggered by retryable `finalize_refused` outcomes must reuse the prior attempt's worktree lane instead of allocating an attempt-scoped `_attemptN` lane, and `try_adopt_fix_it_lane` must require `prior_session_id` only when `resume_correction_session` is enabled. Before mutating an adopted lane on attempt `N`, the driver must create a non-destructive Git ref snapshot (`refs/aw/snapshots/<run-id>/<id6>-attempt<N-1>`) pointing at the prior lane's `HEAD`, and it must still fall back to `agent_workflows/worktree_lease.py::allocate_worktree` when the prior lane is missing, unregistered, owned by another live process, corrupted, or cannot be snapshotted.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Standard-library-only lane health and Git snapshot ref helpers in `worktree_lease`

- [x] E-01 Add lane worktree health verification and non-destructive Git snapshot ref helpers to `agent_workflows/worktree_lease.py`.
  1. Define the constant `LANE_SNAPSHOT_REF_PREFIX = "refs/aw/snapshots/"` in `agent_workflows/worktree_lease.py`.
  2. Add `lane_snapshot_ref_name(run_id: str, id6: str, prior_attempt_no: int) -> str`. Validate that `run_id` and `id6` are non-empty strings containing no whitespace, no path separators (`/` or `\`), no ASCII control characters, no `..` segments, and no Git ref-syntax metacharacters (`~`, `^`, `:`, `?`, `*`, `[`, `@{`, leading/trailing `.`, or `.lock` suffix), and that `prior_attempt_no` is an `int` (explicitly rejecting `bool`) greater than or equal to `1`. Raise `ValueError` on invalid inputs; otherwise return `f"{LANE_SNAPSHOT_REF_PREFIX}{run_id}/{id6}-attempt{prior_attempt_no}"`.
  3. Add `verify_lane_worktree_healthy(repo_root: Path, lane_id: str, worktree_path: Path) -> Tuple[bool, str, Optional[str]]`. Perform read-only checks without mutating the worktree or branch:
     - Confirm `lane_id` is a non-empty string and `worktree_path` exists on disk as a directory (`worktree_path.is_dir()`).
     - Inspect the lane with `inspect_lane(repo_root, lane_id)` and confirm `st.worktree_registered` is `True`, `st.branch_exists` is `True`, and `st.worktree_path is not None`.
     - Confirm `os.path.realpath(str(st.worktree_path)) == os.path.realpath(str(worktree_path))` so a stale or mismatched directory path is rejected.
     - Confirm `is_registered_git_worktree(repo_root, worktree_path)` returns `True` (querying Git live) so a deleted or corrupted `.git` file or stale registration is rejected.
     - Run `_git(worktree_path, ["symbolic-ref", "--quiet", "HEAD"])` and confirm exit code `0` and output equal to `f"refs/heads/{st.branch}"` so a detached `HEAD` or branch-switched worktree is rejected.
     - Run `_git(worktree_path, ["rev-parse", "--verify", "HEAD^{commit}"])` and confirm exit code `0` and a non-empty commit hash (SHA) (`prior_head`) so a corrupted `HEAD`, missing commit object, or unborn branch is rejected.
     - Run `_git(worktree_path, ["status", "--porcelain"])` and confirm exit code `0` so a corrupted Git index or unreadable worktree metadata is rejected.
     - Return `(True, "healthy", prior_head)` when every check passes, or `(False, "<specific reason>", None)` when any check fails.
  4. Add `create_lane_snapshot_ref(repo_root: Path, *, run_id: str, id6: str, prior_attempt_no: int, head_sha: str) -> Tuple[bool, str, str]`:
     - Compute `ref_name = lane_snapshot_ref_name(run_id, id6, prior_attempt_no)`. Catch `ValueError` and return `(False, "", str(exc))`.
     - Validate `ref_name` with `_git(repo_root, ["check-ref-format", ref_name])`. Return `(False, ref_name, err.strip() or "invalid git ref format")` when exit code is non-zero.
     - Verify `head_sha` resolves to a commit object in `repo_root` with `_git(repo_root, ["rev-parse", "--verify", f"{head_sha}^{{commit}}"])`. Return `(False, ref_name, err.strip() or "invalid head commit")` when exit code is non-zero.
     - Check whether `ref_name` already exists via `_git(repo_root, ["rev-parse", "--verify", f"{ref_name}^{{commit}}"])`. If it already points to `resolved_sha`, return `(True, ref_name, resolved_sha)` idempotently; if it already points to a different commit, fail closed and return `(False, ref_name, f"snapshot ref {ref_name} already exists at {existing_sha}")` without overwriting it.
     - Otherwise create the snapshot ref atomically and non-destructively using the zero object identifier (OID) old-value guard: `_git(repo_root, ["update-ref", "-m", f"aw: lane snapshot before attempt {prior_attempt_no + 1} adoption", ref_name, resolved_sha, "0" * 40])`.
     - Return `(True, ref_name, resolved_sha)` on exit code `0`, or `(False, ref_name, err.strip() or "git update-ref failed")` on non-zero exit.
  5. Keep `agent_workflows/worktree_lease.py` free of module-level first-party imports so `tests/test_worktree_lease_stdlib_only.py` continues to pass.
  - Depends on: none
  - Expected outcome: `agent_workflows/worktree_lease.py` exposes `LANE_SNAPSHOT_REF_PREFIX`, `lane_snapshot_ref_name`, `verify_lane_worktree_healthy`, and `create_lane_snapshot_ref` using only standard-library imports and Git plumbing, without mutating working trees, branches, or pre-existing snapshot refs.
  - Execution state: performed

### Task group 2: Lane adoption eligibility, session-ID gating, and pre-mutation snapshot in `runner_shared`

- [x] E-02 Update `handle_finalize_refusal` and `try_adopt_fix_it_lane` in `agent_workflows/runner_shared.py`.
  1. In `agent_workflows/runner_shared.py::handle_finalize_refusal`, set `attempt["finalize_retry_scheduled"] = bool(decision.retry)` alongside `attempt["finalize_refused"] = fin_msg` before `save_state(run_dir, state)`. This records durably on the attempt record whether that finalize refusal scheduled a same-run retry, distinguishing scheduled retries from budget-exhausted, lock-contention, or non-retryable refusals.
  2. In `agent_workflows/runner_shared.py::try_adopt_fix_it_lane`, replace the existing eligibility gate (`prev_attempt.get("turn_failure_kind") and prev_attempt.get("turn_correction")`) so `prev_attempt` is admitted when `recovery` is `True`, `len(attempts) >= 2`, and either condition below holds:
     - Turn-correction retry: `bool(prev_attempt.get("turn_failure_kind") and prev_attempt.get("turn_correction"))`.
     - Retryable finalize-refusal retry: `bool(prev_attempt.get("finalize_refused"))` and `finalize_refusal_is_retryable(str(prev_attempt["finalize_refused"]))` is `True` and `prev_attempt.get("finalize_retry_scheduled") is not False` and `prev_attempt.get("disposition") != FINALIZE_RETRY_EXHAUSTED_STATUS`.
     Return `None` immediately when neither condition holds.
  3. Read `resume_session_opt = bool((state.get("options") or {}).get("resume_correction_session"))`. Require `prior_session_id` only when `resume_session_opt` is `True`:
     - When `resume_session_opt` is `True` and `not prior_session_id`, set `fallback_reason = "missing prior session id"` and fall back (return `None`).
     - When `resume_session_opt` is `True` and `prior_session_id` is present, preserve the existing `agent_workflows/runner_shared.py::_resumable_attempt_session_id(prev_attempt, state)` check after adoption so a session invalidated by a host or model switch starts a fresh session (`session_id = None`, `attempt["fix_it_session"] = "fresh"`) inside the resumed lane.
     - When `resume_session_opt` is `False`, do not block adoption when `prior_session_id` is `None` or empty; adopt the prior lane when safe and start a fresh session (`session_id = None`, `attempt["fix_it_session"] = "fresh"`).
  4. Validate prior lane safety and health before mutating the lane:
     - Require `prior_wt` to exist as a directory and `prior_lane_id` to be non-empty.
     - Call `agent_workflows/worktree_lease.py::verify_lane_worktree_healthy(repo, prior_lane_id, Path(prior_wt))` to confirm the lane exists, is registered, has its branch attached, matches the recorded worktree path, is a live Git worktree, and has a readable `HEAD` commit (`prior_head`) and Git status.
     - Call `agent_workflows/worktree_lease.py::lane_is_safe_to_adopt(repo, prior_lane_id)` to confirm no foreign live process owns the lane and the owner store is readable.
     - If any check fails, record `attempt["fix_it_lane"] = f"fresh: {fallback_reason}"` and return `None` without modifying the prior lane or its owner record, so callers fall through to `agent_workflows/runner_shared.py::allocate_isolation_worktree` (`agent_workflows/worktree_lease.py::allocate_worktree`).
  5. Before calling `agent_workflows/worktree_lease.py::write_lane_owner`, `_lifecycle.record_allocated_lane`, or returning the adopted handle, create the non-destructive Git snapshot ref:
     - Derive `run_id = str(state.get("run_id") or run_dir.name).strip()`, `item_id6 = str(item.get("id6") or "").strip()`, and `prior_attempt_no`: use `prev_attempt.get("number")` when it is a positive `int` (not `bool`), else fall back to `max(1, int(attempt.get("number") or len(attempts)) - 1)`.
     - Call `agent_workflows/worktree_lease.py::create_lane_snapshot_ref(repo, run_id=run_id, id6=item_id6, prior_attempt_no=prior_attempt_no, head_sha=prior_head)`.
     - If `create_lane_snapshot_ref` fails (`ok is False`), fail closed: set `attempt["fix_it_lane"] = f"fresh: failed to create lane snapshot ref: {snap_detail}"` and return `None` without setting `lane_snapshot_ref`/`lane_snapshot_head`, calling `write_lane_owner`, or mutating the prior lane.
     - If `create_lane_snapshot_ref` succeeds, construct `wt_handle` using `branch=prior_branch or worktree_lease.lane_branch_name(prior_lane_id)`, record `attempt["lane_snapshot_ref"] = snap_ref` and `attempt["lane_snapshot_head"] = snap_head`, append a `lane-snapshot-created` event to `run_dir / "events.jsonl"` containing `id6`, `lane_id`, `branch`, `prior_attempt`, `snapshot_ref`, and `snapshot_head`, and include `"snapshot_ref": snap_ref` and `"snapshot_head": snap_head` on the `worktree-allocated` event.
  - Depends on: E-01
  - Expected outcome: Both execute and production callers of `agent_workflows/runner_shared.py::try_adopt_fix_it_lane` across all runner hosts adopt safe prior lanes on retryable `finalize_refused` retries, adopt without `prior_session_id` when `resume_correction_session` is disabled, write `refs/aw/snapshots/<run-id>/<id6>-attempt<N-1>` at the prior lane's `HEAD` before mutating the lane, and fall back to `agent_workflows/worktree_lease.py::allocate_worktree` on any safety, health, or snapshot failure.
  - Execution state: performed

### Task group 3: Behavioral tests and validation

- [x] E-03 Update the superseded missing-session fallback test in `tests/test_turn_fix_it.py`.
  1. In `tests/test_turn_fix_it.py::TestTurnFixIt.test_09_session_and_lane_resume_including_fallback` Part B (missing prior session id), enable `state_fb["options"]["resume_correction_session"] = True` and call `mod.save_state(run_dir_fb, state_fb)` before `mod.run_queue(run_dir_fb, retry_incomplete=False)` so Part B verifies that missing `prior_session_id` triggers fallback when `resume_correction_session` is opted in.
  2. Keep Part A (opted-in session and lane resume) and `tests/test_turn_fix_it.py::TestTurnFixIt.test_10_correction_turn_reuses_lane_but_starts_a_fresh_session_by_default` intact.
  - Depends on: E-02
  - Expected outcome: `tests/test_turn_fix_it.py` passes cleanly across both `oc` and `agy` hosts with the updated opt-in session-resume fallback contract.
  - Execution state: performed

- [x] E-04 Create behavioral unit and integration tests in `tests/test_fix_it_lane_adoption_snapshot.py`.
  1. Write behavioral tests only (no production source inspection, per `GUIDING_PRINCIPLES.md` P16). Add unit tests for `agent_workflows/worktree_lease.py::lane_snapshot_ref_name`, `agent_workflows/worktree_lease.py::verify_lane_worktree_healthy`, and `agent_workflows/worktree_lease.py::create_lane_snapshot_ref` verifying:
     - exact ref naming `refs/aw/snapshots/<run-id>/<id6>-attempt<N-1>`, readable in Git via `git rev-parse --verify`, pointing at the prior lane's `HEAD`;
     - non-destructiveness and idempotency: working tree files, branch tip, and `git status --porcelain` remain unchanged after snapshot creation; re-creating the same ref at the same `head_sha` succeeds idempotently; attempting to create the same ref at a different `head_sha` fails closed without overwriting the existing snapshot ref;
     - health verification rejects empty `lane_id`, missing directory, unregistered lane, mismatched worktree path, detached `HEAD` or wrong branch, deleted or corrupted `.git` file, corrupted `HEAD`, and corrupted Git index;
     - snapshot creation fails closed on empty `run_id` or `id6`, whitespace, `/` or `\` or `..` in `run_id`/`id6`, `prior_attempt_no < 1` or `prior_attempt_no=True` (`bool`), invalid Git ref format, or unresolvable commit SHA.
  2. Add integration tests exercising `agent_workflows/runner_shared.py::handle_finalize_refusal`, `agent_workflows/runner_shared.py::try_adopt_fix_it_lane`, and full `mod.run_queue` (`oc` and `agy` hosts with `isolate=True` on real Git repositories) verifying:
     - retryable `finalize_refused` on attempt 1 (through `handle_finalize_refusal`, recording `finalize_retry_scheduled=True`) reuses the prior attempt's worktree and branch instead of creating `_attempt2`, records `fix_it_lane == "resumed"`, `lane_snapshot_ref == f"refs/aw/snapshots/{run_id}/{id6}-attempt1"`, and `lane_snapshot_head == prior_head`, emits the snapshot ref metadata to `events.jsonl`, and leaves `refs/aw/snapshots/<run-id>/<id6>-attempt1` readable in Git at attempt 1's `HEAD` after attempt 2 adds commits, finalizes, integrates, and tears down the lane;
     - consecutive retryable `finalize_refused` outcomes (attempts 1 and 2 refused, attempt 3 succeeds) create distinct readable refs `attempt1` and `attempt2` at each respective prior `HEAD`;
     - retry with `resume_correction_session` disabled (default) and `prior_session_id=None` adopts the prior lane (`fix_it_lane == "resumed"`, `fix_it_session == "fresh"`, same worktree and branch) and creates the snapshot ref;
     - retry with `resume_correction_session` enabled and `prior_session_id=None` falls back to an attempt-scoped lane (`_attempt2`) without modifying the prior lane or creating a snapshot ref;
     - non-retryable, lock-contention, and exhausted `finalize_refused` outcomes (`finalize_retry_scheduled=False`) return `None` from `try_adopt_fix_it_lane`;
     - prior lane missing, unregistered, owned by another live process (separate live child process identifier (PID) in the lane owner record), corrupted (corrupted `.git` file or corrupted `HEAD`), or blocked by a conflicting pre-existing snapshot ref falls back to `agent_workflows/worktree_lease.py::allocate_worktree` (creating `_attempt2`), leaves the prior lane's branch tip and working tree unmodified, and writes no new snapshot ref.
  - Depends on: E-01, E-02
  - Expected outcome: All unit and integration tests in `tests/test_fix_it_lane_adoption_snapshot.py` verify real observable Git and runner state and pass with zero failures.
  - Execution state: performed

- [x] E-05 Run type checks, targeted tests, the bare pytest suite, and leak scanning, then commit path-scoped via `aw commit 27goz-zur10 -- <changed paths>`.
  - Depends on: E-03, E-04
  - Expected outcome: `python3 -m mypy`, targeted pytest, bare `python3 -m pytest`, and `aw sanitize --agent` pass cleanly, and one path-scoped commit lands inside the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::try_adopt_fix_it_lane` is shared across both execute and production paths in `agent_workflows/runner_shared.py::execute_item_core`, and all three host drivers (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, and `agent_workflows/runners/kiro.py`) delegate item execution to `execute_item_core`. Fixing `try_adopt_fix_it_lane` and `handle_finalize_refusal` in `runner_shared.py` covers every host identically.
- `agent_workflows/runner_shared.py::handle_finalize_refusal` currently writes `attempt["finalize_refused"] = fin_msg` and `item["finalize_refusal"] = fin_msg` for all finalize refusals (retryable scheduled, exhausted, lock contention, and non-retryable), and emits `retry_scheduled` to `events.jsonl`, without storing `finalize_retry_scheduled` on `attempt`. Recording `attempt["finalize_retry_scheduled"] = bool(decision.retry)` lets `try_adopt_fix_it_lane` separate scheduled same-run finalize retries from exhausted or non-retryable refusals.
- `agent_workflows/runner_shared.py::try_adopt_fix_it_lane` currently returns `None` unless `prev_attempt.get("turn_failure_kind") and prev_attempt.get("turn_correction")` is truthy, and unconditionally falls back with `"missing prior session id"` when `prev_attempt.get("session_id")` is falsy even though `resume_correction_session` defaults to `False` (fresh session).
- `agent_workflows/worktree_lease.py` is pinned standard-library-only at module level by `tests/test_worktree_lease_stdlib_only.py`. It already provides `inspect_lane`, `is_registered_git_worktree`, `lane_is_safe_to_adopt`, `write_lane_owner`, `allocate_worktree`, and `_git`.
- `agent_workflows/commit_lock.py` already uses the `refs/aw/` namespace (`refs/aw/abandoned/`) via `git update-ref`, which stays invisible to `git branch -a`, `git status --porcelain`, and `refs/heads/aw/lane/*` queries in `worktree_lease.py` and `lanes_cli.py`.
- `tests/test_turn_fix_it.py::TestTurnFixIt.test_09_session_and_lane_resume_including_fallback` Part B currently runs with `resume_correction_session` unset (default `False`) and asserts that `prior_session_id=None` causes `fix_it_lane` to start with `"fresh:"`. That assertion reflects the pre-`49nef-hup66` gate and must opt in to `resume_correction_session = True` to keep testing the opt-in session-resume fallback.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/runner_shared.py::try_adopt_fix_it_lane` and `agent_workflows/runner_shared.py::handle_finalize_refusal` | `try_adopt_fix_it_lane` admits only prior attempts carrying both `turn_failure_kind` and `turn_correction`. Retryable finalize refusals set `finalize_refused` and `finalize_refusal`, so they bypass lane adoption and fall through to `agent_workflows/worktree_lease.py::allocate_worktree`, allocating `_attempt2`. |
| F-02 | `agent_workflows/runner_shared.py::try_adopt_fix_it_lane` | `try_adopt_fix_it_lane` rejects adoption whenever `prev_attempt.get("session_id")` is absent, even when `resume_correction_session` is disabled and the retry starts a fresh session. |
| F-03 | `agent_workflows/runner_shared.py::try_adopt_fix_it_lane` and `agent_workflows/worktree_lease.py` | Adopting a lane in place does not check `is_registered_git_worktree`, path alignment, attached branch, `HEAD^{commit}`, or Git status health, and does not create a non-destructive `refs/aw/snapshots/<run-id>/<id6>-attempt<N-1>` Git ref pointing at the prior lane's `HEAD` before mutating the lane. |
| F-04 | `tests/test_turn_fix_it.py::TestTurnFixIt.test_09_session_and_lane_resume_including_fallback` | Part B asserts fallback on missing `prior_session_id` without enabling `resume_correction_session`, which conflicts with backlog `49nef-hup66` requirement 2 and must be updated alongside `E-02`. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add `LANE_SNAPSHOT_REF_PREFIX`, `lane_snapshot_ref_name`, `verify_lane_worktree_healthy`, and `create_lane_snapshot_ref` (with atomic zero-OID creation and idempotent same-commit handling) to `agent_workflows/worktree_lease.py` while preserving its module-level standard-library-only invariant.
2. `E-02`: Record `attempt["finalize_retry_scheduled"]` in `agent_workflows/runner_shared.py::handle_finalize_refusal` and update `agent_workflows/runner_shared.py::try_adopt_fix_it_lane` to admit retryable `finalize_refused` retries, gate `prior_session_id` on `resume_correction_session` while preserving `_resumable_attempt_session_id`, verify worktree health and ownership safety, create `refs/aw/snapshots/<run-id>/<id6>-attempt<N-1>` before mutating the lane, and fall back to `agent_workflows/worktree_lease.py::allocate_worktree` on any failure.
3. `E-03`: Update `tests/test_turn_fix_it.py::TestTurnFixIt.test_09_session_and_lane_resume_including_fallback` Part B to enable `resume_correction_session = True` when asserting fallback on missing `prior_session_id`.
4. `E-04`: Add behavioral unit and integration tests in `tests/test_fix_it_lane_adoption_snapshot.py` covering `agent_workflows/worktree_lease.py` snapshot and health helpers, retryable `finalize_refused` lane reuse and snapshot persistence across `oc` and `agy`, fresh-session adoption without `prior_session_id`, and fail-closed fallback when the prior lane is missing, unregistered, owned by another live process, corrupted, or blocked by a conflicting snapshot ref.
5. `E-05`: Run `mypy`, targeted pytest suites, bare `python3 -m pytest`, and `aw sanitize --agent`, then commit path-scoped via `aw commit 27goz-zur10`.

```mermaid
flowchart TD
    A["Same-run retry enters try_adopt_fix_it_lane (recovery=True, attempts>=2)"] --> B{"Prior attempt has turn_failure_kind+turn_correction OR retryable finalize_refused (not exhausted)?"}
    B -->|No| FALLBACK["Return None; caller calls worktree_lease.allocate_worktree (_attemptN)"]
    B -->|Yes| C{"resume_correction_session enabled AND prior_session_id missing?"}
    C -->|Yes| FALLBACK
    C -->|No| D{"verify_lane_worktree_healthy passes (exists, registered, live worktree, attached branch, readable HEAD and status)?"}
    D -->|No| FALLBACK
    D -->|Yes| E{"lane_is_safe_to_adopt passes (no foreign live owner, readable owner store)?"}
    E -->|No| FALLBACK
    E -->|Yes| F["create_lane_snapshot_ref writes refs/aw/snapshots/{run-id}/{id6}-attempt{N-1} at prior HEAD"]
    F --> G{"Snapshot ref created or idempotently matched?"}
    G -->|No| FALLBACK
    G -->|Yes| H["Record lane_snapshot_ref, write_lane_owner, record_allocated_lane, adopt prior lane in place"]
```

## Deferred / out of scope (with reason)

- Garbage-collection or pruning command-line interface (CLI) commands for aged `refs/aw/snapshots/*` refs: outside backlog `49nef-hup66`, which requires creating readable snapshot refs on lane adoption without defining a retention or prune policy.
  - Carrier-Declined: backlog `49nef-hup66` specifies creating and keeping `refs/aw/snapshots/<run-id>/<id6>-attempt<N-1>` readable in Git and does not specify a snapshot-pruning lifecycle or CLI command.
- Cross-run lane reuse (adopting lanes left behind by a different `run_id`): deliberately excluded because `49nef-hup66` scopes lane reuse strictly to same-run retries.
  - Carrier-Declined: backlog `49nef-hup66` required outcome 1 restricts admission to same-run retries so cross-run isolation and recovery semantics stay unchanged.

## Scope check

- Over-scope: none. Only `agent_workflows/worktree_lease.py`, `agent_workflows/runner_shared.py`, `tests/test_turn_fix_it.py`, and the new test file `tests/test_fix_it_lane_adoption_snapshot.py` are touched.
- Under-scope: none. All runner hosts (`oc`, `agy`, `kiro`) execute through `agent_workflows/runner_shared.py::execute_item_core` and share `try_adopt_fix_it_lane`, `handle_finalize_refusal`, and `worktree_lease`, so no per-host file edits are needed.

## Required tests / validation

- `python3 -m pytest tests/test_fix_it_lane_adoption_snapshot.py tests/test_turn_fix_it.py tests/test_finalize_sendback.py tests/test_production_fix_it.py tests/test_worktree_lease_stdlib_only.py tests/test_lane_owner_record_anchoring.py` (`V-01`, `V-02`, `V-03`, `V-04`).
- `python3 -m mypy agent_workflows/worktree_lease.py agent_workflows/runner_shared.py`, bare `python3 -m pytest`, and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

N/A: backlog item `49nef-hup66` changes internal lane-adoption gating and adds a pre-mutation Git ref under `refs/aw/snapshots/` in `agent_workflows/worktree_lease.py` and `agent_workflows/runner_shared.py` without changing CLI flags, user-facing documentation, or external specifications.

## Open questions

None. All design details (retryable `finalize_refused` admission, `prior_session_id` gating on `resume_correction_session`, exact `refs/aw/snapshots/<run-id>/<id6>-attempt<N-1>` ref naming, worktree health checks, and fail-closed fallback to `worktree_lease.allocate_worktree`) are settled by backlog item `49nef-hup66` and verified repository evidence.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_fix_it_lane_adoption_snapshot.py` and `tests/test_worktree_lease_stdlib_only.py` exercising `agent_workflows/worktree_lease.py::lane_snapshot_ref_name`, `agent_workflows/worktree_lease.py::verify_lane_worktree_healthy`, and `agent_workflows/worktree_lease.py::create_lane_snapshot_ref` (`E-01`), proving: snapshot refs match `refs/aw/snapshots/<run-id>/<id6>-attempt<N-1>`, resolve to the prior lane's `HEAD` via `git rev-parse --verify`, leave working tree and branch state unchanged, succeed idempotently at the same commit SHA while refusing to overwrite a different commit SHA, reject missing/unregistered/mismatched/detached/corrupted worktrees and invalid ref inputs (including `bool` attempt numbers and path separators), and preserve the stdlib-only import invariant of `agent_workflows/worktree_lease.py`.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_fix_it_lane_adoption_snapshot.py tests/test_worktree_lease_stdlib_only.py
    ...................                                                      [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    19 passed in 5.37s
    ```
    Verified `agent_workflows/worktree_lease.py::LANE_SNAPSHOT_REF_PREFIX`, `lane_snapshot_ref_name`, `verify_lane_worktree_healthy`, and `create_lane_snapshot_ref`: snapshot refs format as `refs/aw/snapshots/<run-id>/<id6>-attempt<N-1>`, resolve to the prior lane `HEAD` via `git rev-parse --verify`, leave working tree and branch state untouched, succeed idempotently at the same commit SHA while refusing to overwrite a conflicting commit SHA, reject empty/missing/unregistered/mismatched/detached/wrong-branch/corrupted worktrees and invalid ref inputs (including `bool` attempt numbers, separators, and metacharacters), and preserve the stdlib-only module-level import invariant of `agent_workflows/worktree_lease.py`.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_fix_it_lane_adoption_snapshot.py`, `tests/test_finalize_sendback.py`, `tests/test_production_fix_it.py`, and `tests/test_lane_owner_record_anchoring.py` exercising `agent_workflows/runner_shared.py::handle_finalize_refusal` and `agent_workflows/runner_shared.py::try_adopt_fix_it_lane` (`E-02`), proving: retryable `finalize_refused` retries reuse the prior lane and write `refs/aw/snapshots/<run-id>/<id6>-attempt<N-1>` before mutating the lane; retries with `resume_correction_session` disabled and `prior_session_id=None` adopt the prior lane with a fresh session; opted-in `resume_correction_session` still honors `_resumable_attempt_session_id`; and non-retryable, lock-contention, exhausted, missing, unregistered, foreign-live-owned, corrupted, or unsnapshottable lanes fall back to `agent_workflows/worktree_lease.py::allocate_worktree` without modifying the prior lane.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_fix_it_lane_adoption_snapshot.py tests/test_finalize_sendback.py tests/test_production_fix_it.py tests/test_lane_owner_record_anchoring.py
    ........................................................................ [ 70%]
    ..............................                                           [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    102 passed in 12.62s
    ```
    Verified `agent_workflows/runner_shared.py::handle_finalize_refusal` records `attempt["finalize_retry_scheduled"] = bool(decision.retry)` and `try_adopt_fix_it_lane` adopts safe prior lanes on retryable `finalize_refused` retries, writes `refs/aw/snapshots/<run-id>/<id6>-attempt<N-1>` and `lane-snapshot-created`/`worktree-allocated` event fields before mutating the lane, adopts with `prior_session_id=None` when `resume_correction_session` is disabled, honors `_resumable_attempt_session_id` when opted in, and fails closed to `worktree_lease.allocate_worktree` without mutating the prior lane on non-retryable, lock-contention, exhausted, missing, unregistered, foreign-live-owned, corrupted, or conflicting-snapshot lanes.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the full `python3 -m pytest tests/test_turn_fix_it.py` output showing 0 failures across both `oc` and `agy` hosts (`E-03`), proving the fix-it suite pins: opted-in `resume_correction_session=True` resumes lane and session when `prior_session_id` exists and falls back (`fix_it_lane` starting with `"fresh:"`) when `prior_session_id` is missing; and default `resume_correction_session=False` reuses the lane with a fresh session (pointers: `tests/test_turn_fix_it.py::TestTurnFixIt.test_09_session_and_lane_resume_including_fallback` and `tests/test_turn_fix_it.py::TestTurnFixIt.test_10_correction_turn_reuses_lane_but_starts_a_fresh_session_by_default`).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_turn_fix_it.py
    ..........                                                               [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    10 passed in 5.00s
    ```
    Verified across both `oc` and `agy` hosts: `test_09_session_and_lane_resume_including_fallback` Part A (opted-in resume with prior session ID) resumes lane and session, Part B (opted-in resume with missing prior session ID) falls back with `fix_it_lane` starting with `"fresh:"`, and `test_10_correction_turn_reuses_lane_but_starts_a_fresh_session_by_default` reuses the lane with a fresh session by default.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the full `python3 -m pytest tests/test_fix_it_lane_adoption_snapshot.py` output showing all behavioral unit and integration tests pass with 0 failures (`E-04`), proving coverage of `agent_workflows/worktree_lease.py` snapshot and health helpers (including atomic zero-OID creation, idempotency, conflicting-ref refusal, detached `HEAD`, `bool` attempt rejection, and separator rejection), retryable `finalize_refused` single and multi-attempt lane reuse and readable snapshot refs across `oc` and `agy`, default fresh-session adoption with `prior_session_id=None`, opt-in session-resume fallback, lock-contention/non-retryable/exhausted refusals, and fail-closed fallback on missing, unregistered, foreign-live-owned, and corrupted lanes.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_fix_it_lane_adoption_snapshot.py
    .................                                                        [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    17 passed in 4.57s
    ```
    All 17 behavioral unit and integration tests in `tests/test_fix_it_lane_adoption_snapshot.py` passed with 0 failures and 0 unlisted slow tests, covering `worktree_lease` snapshot and health helpers, single and consecutive retryable `finalize_refused` lane reuse across `oc` and `agy`, default fresh-session adoption without `prior_session_id`, opted-in fallback and switch-invalidation handling, non-retryable/lock-contention/exhausted refusals, and fail-closed fallback on missing, unregistered, foreign-live-owned, corrupted, and conflicting-snapshot lanes.
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste actual outputs of `python3 -m mypy agent_workflows/worktree_lease.py agent_workflows/runner_shared.py` (0 issues), `python3 -m pytest tests/test_fix_it_lane_adoption_snapshot.py tests/test_turn_fix_it.py tests/test_finalize_sendback.py tests/test_production_fix_it.py tests/test_worktree_lease_stdlib_only.py tests/test_lane_owner_record_anchoring.py` (0 failures), bare `python3 -m pytest` (pass summary), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `git status --short`, and the `aw commit 27goz-zur10` commit hash.
  - Observed evidence:
    ```text
    $ python3 -m mypy agent_workflows/worktree_lease.py agent_workflows/runner_shared.py
    Success: no issues found in 2 source files

    $ python3 -m pytest tests/test_fix_it_lane_adoption_snapshot.py tests/test_turn_fix_it.py tests/test_finalize_sendback.py tests/test_production_fix_it.py tests/test_worktree_lease_stdlib_only.py tests/test_lane_owner_record_anchoring.py
    ........................................................................ [ 63%]
    ..........................................                               [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    114 passed in 13.65s

    $ python3 -m pytest
    3999 passed, 1 skipped, 11 warnings in 88.44s (0:01:28)
    (0 test failures; wall time exceeded 30.00s core budget under host load 8.48 on 12 CPUs)

    $ aw suite
    3999 passed, 1 skipped, 11 warnings in 70.06s (0:01:10)
    (exit 0)

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11631,"findings":0,"evidence":["leak-scan"],"next":null}

    $ aw commit 27goz-zur10 -m "Reuse prior attempt lane on retryable finalize refusals with a snapshot ref" -- agent_workflows/worktree_lease.py agent_workflows/runner_shared.py tests/test_turn_fix_it.py tests/test_fix_it_lane_adoption_snapshot.py
    aw commit: committed 4 path(s): 602be0462bffb779cd1ebc0a9024af0090024266

    $ git status --short
    (clean)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`); open questions: none. Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/27goz-zur10.jsonl`): only the declared work files plus this plan file; do not expand scope casually, and if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: you MUST paste the actual runner output of every command named in `V-01` through `V-05`; never claim a result you did not run. Commit only through `aw commit 27goz-zur10 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`; in a hand-run session run `aw ipd finalize 27goz-zur10 --actor <agent/model> --message <summary> --apply` (never use a raw `git mv` to `executed/`).
