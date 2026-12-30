"""Per-lane git worktree + fresh-session allocation and per-path exclusive leases (execset Order 03,
`45veg-qep52` E-02).

The concurrency ANALYZER (`orchestrate_isolation.analyze_concurrency_eligibility`) only decides
whether lanes MAY run in parallel and CARRIES a caller-supplied `worktree_path`/`session_id`; it
never creates a git worktree or session, and there is NO per-path exclusive-ownership lease in the
tree (the ledger's `writer_lock` is a different, single-writer-ledger concept). This module supplies
the three genuinely net-new isolation primitives:

  1. `allocate_worktree` / `teardown_worktree` - a real `git worktree add`/`git worktree remove` per
     write lane, rooted under a gitignored `.aw/worktrees/` directory.
  2. `allocate_session` - a fresh, deterministic session id per lane.
  3. `LeaseTable` - a per-path exclusive-ownership lease: a second lane cannot claim a path already
     owned by another lane (path-fencing). Workers never touch `events.jsonl`, source IPDs, history,
     backlog, walkthroughs, or the main worktree; the lease + worktree isolation is what fences them.

Integration itself is NOT re-implemented: callers gather `orchestrate_isolation.LaneOutcome`s and
call `orchestrate_isolation.execute_merge_and_revalidate_gate` (reused verbatim).

The git operations shell out via a small `_git` helper (patterned on `ipd_lifecycle._git`). The lease
table is pure in-memory state. No network or model calls.
"""

from __future__ import annotations

from contextlib import contextmanager
import errno
import json
import os
import re
import shutil
import socket
import sqlite3
import stat
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, NamedTuple, Optional, Sequence, Tuple

# Serializes concurrent in-process `git worktree` mutations (add/remove/prune) so parallel callers
# (e.g. `aw research run --concurrency N`) do not race Git for Windows when creating or removing
# `.git/worktrees/` simultaneously.
_WORKTREE_ADD_LOCK = threading.Lock()

# The gitignored in-repo layout for per-lane worktrees (matches the `.aw/worktrees/<node>` path the
# manifest compiler synthesizes in ipd_set_plan.node_to_lane_request).
# For clean-delta repositories, the root comes from worktrees_root(repo_root) under AW_HOME.
WORKTREES_SUBDIR = ".aw/worktrees"

# Where a lane's durable OWNER record lives in the in-repo layout (laneorphan-01 `72voq-qan62` E-08). Inside
# the gitignored worktrees root, so it is never committed, but OUTSIDE any lane directory, so it survives
# a `git worktree remove` and is still readable for a branch-only leftover. For clean-delta repositories,
# derived via _owner_record_path from checkout_control_root.
OWNERS_SUBDIR = WORKTREES_SUBDIR + "/.owners"

# Git ref namespace for non-destructive pre-mutation lane snapshots created before adopting a
# prior attempt's worktree on a same-run retry (backlog 49nef-hup66, IPD 27goz-zur10).
LANE_SNAPSHOT_REF_PREFIX = "refs/aw/snapshots/"


# The SUBJECT-LINE PREFIX of the preservation commit `snapshot_lane_dirty_work` writes (resumedupe
# `66cav-sud16` E-02). It lives here, in the module that WRITES the message, because a constant defined
# anywhere else would be a second spelling that can drift from the writer; the phrasing was already
# hardcoded a second time as prompt prose in the drivers, and a classifier keying on a third copy
# would have made four places to drift.
#
# THE DEPENDENCY DIRECTION PERMITS ONLY THIS HOME. This module imports neither runner and no other
# package module, while both drivers and `runner_shared` already import it, so defining the constant
# in a driver and importing it back here would create a cycle.
#
# MATCH IT AGAINST A COMMIT'S SUBJECT LINE ONLY, never as a substring of the full body: the message
# body below legitimately says "This is a preservation snapshot, NOT validated or reviewed work", so
# a body-wide substring search would classify a REAL commit that merely quotes or replies to the
# phrase as a snapshot, and a real commit misread as a snapshot is the failure that makes a resumed
# turn redo finished work. Use `commit_subject_is_interrupted_snapshot`.
INTERRUPTED_SNAPSHOT_SUBJECT_PREFIX = "WIP INTERRUPTED SNAPSHOT (not finished work):"


def commit_subject_is_interrupted_snapshot(subject: str) -> bool:
    """True when ``subject`` is the SUBJECT LINE of a driver-written preservation snapshot.

    The completeness signal a resumed turn needs (resumedupe `66cav-sud16`): a snapshot means a previous
    attempt's work was committed MID-EDIT to keep it from being lost, explicitly "NOT validated or
    reviewed work", so redoing it IS correct. A non-snapshot commit is finished work that should be
    verified and continued rather than re-executed.

    Deliberately subject-scoped and prefix-anchored (see the constant's comment): pass ONE line, not a
    whole message. A caller holding a full message must split it and pass the first line.
    """
    return subject.strip().startswith(INTERRUPTED_SNAPSHOT_SUBJECT_PREFIX)


class WorktreeError(Exception):
    """Raised when a git worktree create/teardown fails."""


class LeaseConflictError(Exception):
    """Raised when a lane tries to claim a path already exclusively owned by another lane."""


def _git(
    repo_root: Path,
    args: List[str],
    *,
    env: Optional[Dict[str, str]] = None,
) -> Tuple[int, str, str]:
    """Run a git command in ``repo_root``; return (returncode, stdout, stderr)."""
    run_env: Optional[Dict[str, str]] = None
    if env is not None:
        run_env = os.environ.copy()
        run_env.update(env)
    proc = subprocess.run(
        _gch_lockfree(args),
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        env=run_env,
    )
    return proc.returncode, proc.stdout, proc.stderr


def _lane_dirname(lane_id: str) -> str:
    """A filesystem-safe directory name for a lane id (e.g. ``abc123:E-01`` -> ``abc123_E-01``)."""
    return lane_id.replace(":", "_").replace("/", "_")


def lane_branch_name(lane_id: str) -> str:
    """The per-lane branch name for ``lane_id``.

    Callers must NOT reconstruct this by hand from an id6, because allocation may attempt-scope the
    name (see `allocate_worktree`); read `handle.branch` instead. This helper exists for the lane
    classifier and for tests that need the CANONICAL (unscoped) name.
    """
    return "aw/lane/{0}".format(_lane_dirname(lane_id))


def lane_id_from_branch(branch: str) -> Optional[str]:
    """The lane id to INSPECT for a recorded lane BRANCH name, or None if not a lane branch.

    The exact inverse of `lane_branch_name` for inspection purposes, and it is NOT the forbidden
    "reconstruct a name from an id6": it consumes a branch name that was RECORDED at allocation, so
    it designates the lane that actually exists rather than guessing one.

    MEASURED HAZARD IT EXISTS TO CLOSE (resumedupe `66cav-sud16`): `WorktreeHandle.displaced_from` holds a
    BRANCH name (`aw/lane/81tiz-kob61`), and passing it to `inspect_lane` as a lane id runs the sanitizer
    over it again, yielding branch `aw/lane/aw_lane_ntf6sx`, which does not exist and classifies
    ABSENT. A caller would then silently conclude the lane holds nothing.

    Round-tripping is exact because `_lane_dirname` is idempotent on an already-sanitized name: lane
    `abc123:attempt2` -> branch `aw/lane/abc123_attempt2` -> `abc123_attempt2`, whose own branch name
    is that same `aw/lane/abc123_attempt2`. The colon is not recovered, and it does not need to be:
    only the branch identity matters for inspection.
    """
    prefix = "aw/lane/"
    if not branch or not branch.startswith(prefix):
        return None
    rest = branch[len(prefix) :]
    return rest or None


# ---- lane classification (laneorphan-01 `72voq-qan62` E-01) -------------------------------------------
#
# Allocation, reclamation, and the liveness guard all need to know WHAT ACTUALLY EXISTS for a lane
# before touching it. `inspect_lane` is the single non-mutating substrate for all three; none of them
# may grow its own git probing.
#
# The five states are exhaustive and the STALE one is MANDATORY, not a refinement. A four-state
# scheme (ABSENT/EMPTY/HOLDS-WORK/FOREIGN) has a MEASURED HOLE: a clean leftover lane cut BEFORE main
# advanced has zero commits beyond its OWN base and a clean tree, so it looks EMPTY, yet its base does
# NOT equal the requested base, so an adopt-on-EMPTY precondition fails with nothing else matching it.
# That is exactly the state an interrupted-then-resumed run produces.

LANE_ABSENT = "ABSENT"  # nothing exists (no branch, no registered worktree)
LANE_EMPTY = (
    "EMPTY"  # exists, clean, no commits beyond base, AND base == requested base
)
LANE_STALE = (
    "STALE"  # exists, clean, no commits, but base is an ANCESTOR of the requested base
)
LANE_HOLDS_WORK = "HOLDS-WORK"  # commits beyond its base, or a dirty tree
LANE_FOREIGN = (
    "FOREIGN"  # base is NOT an ancestor of the requested base: not ours to reuse
)

LANE_STATES: Tuple[str, ...] = (
    LANE_ABSENT,
    LANE_EMPTY,
    LANE_STALE,
    LANE_HOLDS_WORK,
    LANE_FOREIGN,
)


class LaneState(NamedTuple):
    """A non-mutating reading of what exists for one lane. See `inspect_lane`."""

    lane_id: str
    state: str  # one of LANE_STATES
    branch: str  # the canonical per-lane branch name (may not exist)
    branch_exists: bool
    worktree_path: Optional[Path]  # registered worktree path, if git has one registered
    worktree_registered: bool
    head: Optional[str]  # the lane's current tip sha, if it has one
    base_sha: Optional[str]  # the lane's OWN base sha (the commit it was cut from)
    requested_base: Optional[str]  # the base sha the caller asked about
    commits_ahead: int  # commits on the lane beyond its own base
    dirty: bool  # uncommitted changes in the lane worktree
    owner: Optional[dict]  # durable owner record (E-08), if readable
    owner_live: Optional[bool]  # True/False when determinable, None when unknown
    # laneorph Order 01 (`97jan-wud58`) E-01: has this lane's work REACHED THE INTEGRATION TARGET?
    #
    # A SEPARATE QUESTION FROM `commits_ahead`, and the whole point of adding a field rather than
    # changing one. `commits_ahead` is measured against the lane's OWN creation base, so it stays
    # non-zero FOREVER after a successful merge; that figure is still the right input to the lane-REUSE
    # question (`LANE_EMPTY`/`LANE_STALE`/`LANE_FOREIGN` decide whether a lane may be adopted for a
    # fresh execution) and is deliberately left alone. This field answers the RECOVERY question
    # instead: is the lane's content already safe in the target, so nothing is lost by reclaiming it?
    #
    # DELEGATED, NEVER RE-DERIVED (spec `50wuq-buw14` R6.1). It is `runner_shared.lane_work_has_landed`'s
    # answer, the repository's ONE `git merge-base --is-ancestor <branch> <target>` landing predicate,
    # reached by a function-local import because this module deliberately imports no other package
    # module at module level (see the header note above) and `runner_shared` imports THIS one.
    #
    # THREE-VALUED SOURCE, COLLAPSED IN THE SAFE DIRECTION. `lane_work_has_landed` returns
    # `True`/`False`/`None`, `None` meaning the question could not be answered (the branch is gone, the
    # target does not resolve, an anchor cannot be established, or git failed). A `NamedTuple` boolean
    # cannot express that, so `None` maps to `False`: an UNANSWERABLE lane is never treated as recovered,
    # because this field widens `reclaimable`, and a false True there is what would authorize destroying
    # unproven work.
    merged_into_target: bool = False

    @property
    def exists(self) -> bool:
        return self.state != LANE_ABSENT

    @property
    def holds_work(self) -> bool:
        return self.state == LANE_HOLDS_WORK

    @property
    def reclaimable(self) -> bool:
        """Provably EMPTY or provably RECOVERED. NECESSARY BUT NOT SUFFICIENT for teardown.

        TWO WAYS A LANE HOLDS NOTHING WORTH KEEPING, and the second was missing until laneorph Order
        01 (`97jan-wud58`) E-02:

          * PROVABLY EMPTY: no commits beyond its own base and a clean tree (`LANE_EMPTY`/`LANE_STALE`).
          * PROVABLY RECOVERED: `merged_into_target`, i.e. every commit it holds is already reachable
            from the integration target, with a clean tree. Before E-02 such a lane was non-reclaimable
            FOREVER, because `commits_ahead` is measured against the lane's own base and so never
            returns to zero after a merge; the interrupt-path reclaimer therefore left an already-merged
            lane on disk permanently.

        NEVER TRUE FOR A DIRTY LANE, in either case: uncommitted content is invisible to every
        merged-ness test, so merged-ness alone must never satisfy this.

        THIS IS A READING, NOT AN AUTHORIZATION, and the previous docstring's "safe to tear down" was
        withdrawn at review when the predicate gained the merged case. `git status --porcelain` (the
        source of `dirty`) is BLIND TO IGNORED FILES, and `git worktree remove` does NOT refuse for an
        ignored file (measured, git 2.43.0: plain porcelain empty, `--ignored=traditional` naming the
        file, removal WITHOUT `--force` exiting 0 and deleting it). So a caller must ALSO clear the
        spec `50wuq-buw14` R5.5 inventory gate, `lane_containment.teardown_lane_if_classified`, which sees
        ignored content and an uncollected submission. That gate cannot live here: it needs the run
        directory and the item record, which this run-context-free reading has no way to obtain, and
        which this module is pinned never to take (see `inspect_lane`).
        """
        if self.dirty:
            return False
        if self.state in (LANE_EMPTY, LANE_STALE) and self.commits_ahead == 0:
            return True
        return self.merged_into_target


_WORKTREE_CACHE: Optional[Dict[str, dict]] = None
_BRANCH_CACHE: Optional[Dict[str, str]] = None
_HEAD_SHA_CACHE: Optional[str] = None


@contextmanager
def memoize_worktrees(repo_root: Path):
    """Context manager to memoize worktree registration, branch refs, and HEAD sha.

    Ensures git worktree list and branch lookups are executed at most once per sweep.
    Scoped strictly as a context manager to ensure zero stale-cache drift across distinct operations.
    """
    global _WORKTREE_CACHE, _BRANCH_CACHE, _HEAD_SHA_CACHE
    old_wt = _WORKTREE_CACHE
    old_br = _BRANCH_CACHE
    old_head = _HEAD_SHA_CACHE
    try:
        _WORKTREE_CACHE = _registered_worktrees(repo_root)
        rc, out, _ = _git(
            repo_root,
            ["for-each-ref", "--format=%(refname) %(objectname)", "refs/heads/"],
        )
        bmap: Dict[str, str] = {}
        if rc == 0:
            for line in out.splitlines():
                line = line.strip()
                if line:
                    parts = line.split()
                    if len(parts) == 2:
                        bmap[parts[0]] = parts[1]
        _BRANCH_CACHE = bmap
        rc2, out2, _ = _git(repo_root, ["rev-parse", "HEAD"])
        _HEAD_SHA_CACHE = out2.strip() if rc2 == 0 else None
        yield _WORKTREE_CACHE
    finally:
        _WORKTREE_CACHE = old_wt
        _BRANCH_CACHE = old_br
        _HEAD_SHA_CACHE = old_head


def _registered_worktrees(repo_root: Path) -> Dict[str, dict]:
    """Map branch ref -> {path, head} for every worktree git has REGISTERED.

    Uses `git worktree list --porcelain`, which is the reliable discovery surface: a lane branch can
    survive with NO worktree directory, and a directory-existence check would miss it entirely.
    """
    global _WORKTREE_CACHE
    if _WORKTREE_CACHE is not None:
        return _WORKTREE_CACHE
    rc, out, _err = _git(repo_root, ["worktree", "list", "--porcelain"])
    if rc != 0:
        return {}
    by_branch: Dict[str, dict] = {}
    cur: dict = {}
    for line in out.splitlines() + [""]:
        line = line.rstrip("\n")
        if not line:
            if cur.get("branch"):
                by_branch[cur["branch"]] = cur
            cur = {}
            continue
        if line.startswith("worktree "):
            cur["path"] = line[len("worktree ") :]
        elif line.startswith("HEAD "):
            cur["head"] = line[len("HEAD ") :]
        elif line.startswith("branch "):
            cur["branch"] = line[len("branch ") :]
        elif line == "locked" or line.startswith("locked "):
            cur["locked"] = line[len("locked ") :] if len(line) > len("locked") else ""
    return by_branch


def lane_merged_into_target(repo_root: Path, branch: str) -> bool:
    """Is `branch`'s work already reachable from the integration target? (laneorph `97jan-wud58` E-01.)

    DELEGATES to `runner_shared.lane_work_has_landed`, which is the repository's ONE landing predicate
    (`git merge-base --is-ancestor <branch> <target>`), so no second definition of "merged" exists
    (spec `50wuq-buw14` R6.1). The TARGET is that function's own `LANE_INTEGRATION_TARGET_FALLBACK`
    (`HEAD`), which is the honest default because the target is now checkout-anchored through the
    git common dir (backlog `99qor-tur53`), not because the caller is assumed to be in the main tree:
    both drivers merge a verified lane into whatever the shared checkout has checked out, so `HEAD`
    resolved against the checkout is the branch the merge would actually land on. A fork using
    `master` or `trunk` is therefore correct with no configuration, and hardcoding `"main"` would be
    the one wrong answer.

    THE IMPORT IS FUNCTION-LOCAL AND MUST STAY THAT WAY. This module deliberately imports no other
    package module at module level (see the header note on `INTERRUPTED_SNAPSHOT_SUBJECT_PREFIX`), and
    `runner_shared` already imports THIS module, so a module-level import back would be circular.
    `runner_shared` uses the same function-local pattern for its own dependency on this module.

    RETURNS A PLAIN BOOL, collapsing the delegate's three-valued answer in the SAFE direction: `None`
    (unanswerable - branch gone, target unresolvable, or git failed) becomes `False`, so an unproven
    lane is never reported as recovered. An import or call failure is treated the same way, because
    this feeds `LaneState.reclaimable` and a false True there authorizes destruction.
    """
    if not branch:
        return False
    try:
        from agent_workflows import runner_shared

        return runner_shared.lane_work_has_landed(repo_root, branch) is True
    except Exception:
        # FAIL TOWARD PRESERVATION: an unanswerable landing question is NOT-merged, never merged.
        return False


def _lane_base_sha(repo_root: Path, branch: str, head: str) -> Optional[str]:
    """The commit the lane was CUT FROM, read from the branch's creation reflog entry.

    `git branch` writes a `branch: Created from <sha>` reflog entry, so the lane's own base survives
    even after the lane commits on top of it (verified at git 2.43.0). Falls back to the merge-base
    against the default branch, and finally to the head itself.
    """
    rc, out, _err = _git(repo_root, ["reflog", "show", "--no-abbrev", branch])
    if rc == 0 and out.strip():
        lines = out.strip().splitlines()
        created = lines[-1]
        marker = "branch: Created from "
        if marker in created:
            sha = created.split(marker, 1)[1].strip()
            rc2, out2, _e2 = _git(
                repo_root, ["rev-parse", "--verify", sha + "^{commit}"]
            )
            if rc2 == 0:
                return out2.strip()
        # No creation entry (reflog trimmed): the OLDEST recorded position is the best base we have.
        first = created.split()[0]
        rc2, out2, _e2 = _git(repo_root, ["rev-parse", "--verify", first + "^{commit}"])
        if rc2 == 0:
            return out2.strip()
    return head or None


def inspect_lane(
    repo_root: Path,
    lane_id: str,
    *,
    base_commit: str = "HEAD",
) -> LaneState:
    """Classify a lane WITHOUT mutating anything (E-01). Never runs a write command.

    Reports the branch, the registered worktree, the lane head, the lane's OWN base sha (not merely a
    boolean, so callers can compare rather than re-probe), whether the tree is dirty, how far the lane
    is ahead of its base, whether its work has already reached the integration target, the durable
    owner record, and one of the five `LANE_STATES`.

    STILL RUN-CONTEXT-FREE, and it must stay that way (pinned by
    `tests/test_worktree_lease_stdlib_only.py`, which asserts importing this module pulls in
    no first-party modules beyond the package baseline). It takes no run directory and no item record, so
    the spec `50wuq-buw14` R5.5 RETENTION inventory cannot live here: measured, `inventory_lane` given
    neither answers EVERY lane unclassifiable ("no run directory or item was supplied"), so consulting
    it from this reading would make even a provably empty lane non-reclaimable. Retention
    classification belongs where the run context is, at the driver call site.
    """
    branch = lane_branch_name(lane_id)
    ref = "refs/heads/" + branch

    if _BRANCH_CACHE is not None and _WORKTREE_CACHE is not None:
        head = _BRANCH_CACHE.get(ref)
        branch_exists = head is not None
        registered = _WORKTREE_CACHE.get(ref)
        worktree_registered = registered is not None
        if head is None and registered and registered.get("head"):
            head = registered["head"]
        if not branch_exists and not worktree_registered:
            owner = read_lane_owner(repo_root, lane_id)
            owner_live = _owner_is_live(owner) if owner else None
            req_base = (
                _HEAD_SHA_CACHE
                if (base_commit == "HEAD" and _HEAD_SHA_CACHE is not None)
                else None
            )
            return LaneState(
                lane_id=lane_id,
                state=LANE_ABSENT,
                branch=branch,
                branch_exists=False,
                worktree_path=None,
                worktree_registered=False,
                head=None,
                base_sha=None,
                requested_base=req_base,
                commits_ahead=0,
                dirty=False,
                owner=owner,
                owner_live=owner_live,
            )
        requested_base = (
            _HEAD_SHA_CACHE
            if (base_commit == "HEAD" and _HEAD_SHA_CACHE is not None)
            else None
        )
        if requested_base is None:
            rc, out, _err = _git(repo_root, ["rev-parse", base_commit])
            requested_base = out.strip() if rc == 0 else None
    else:
        rc, out, _err = _git(repo_root, ["rev-parse", base_commit])
        requested_base = out.strip() if rc == 0 else None

        rc, out, _err = _git(repo_root, ["rev-parse", "--verify", branch])
        branch_exists = rc == 0
        head = out.strip() if rc == 0 else None

        registered = _registered_worktrees(repo_root).get("refs/heads/" + branch)
        worktree_registered = registered is not None
        if head is None and registered and registered.get("head"):
            head = registered["head"]

    wt_path = (
        Path(registered["path"]) if registered and registered.get("path") else None
    )
    owner = read_lane_owner(repo_root, lane_id)
    owner_live = _owner_is_live(owner) if owner else None

    if not branch_exists and not worktree_registered:
        return LaneState(
            lane_id=lane_id,
            state=LANE_ABSENT,
            branch=branch,
            branch_exists=False,
            worktree_path=None,
            worktree_registered=False,
            head=None,
            base_sha=None,
            requested_base=requested_base,
            commits_ahead=0,
            dirty=False,
            owner=owner,
            owner_live=owner_live,
        )

    base_sha = _lane_base_sha(repo_root, branch, head or "") if head else None

    commits_ahead = 0
    if head and base_sha:
        rc, out, _err = _git(
            repo_root, ["rev-list", "--count", "{0}..{1}".format(base_sha, head)]
        )
        if rc == 0 and out.strip().isdigit():
            commits_ahead = int(out.strip())

    dirty = False
    if wt_path is not None and wt_path.is_dir():
        rc, out, _err = _git(wt_path, ["status", "--porcelain"])
        dirty = rc == 0 and bool(out.strip())

    if commits_ahead > 0 or dirty:
        state = LANE_HOLDS_WORK
    elif base_sha and requested_base and base_sha == requested_base:
        state = LANE_EMPTY
    elif (
        base_sha
        and requested_base
        and _git(repo_root, ["merge-base", "--is-ancestor", base_sha, requested_base])[
            0
        ]
        == 0
    ):
        # Clean and empty, but cut from an OLDER base: adopting it would mis-attribute main's own
        # intervening commits to this execution (see `allocate_worktree`).
        state = LANE_STALE
    else:
        state = LANE_FOREIGN

    # laneorph `97jan-wud58` E-01: the RECOVERY reading, asked only for a lane whose BRANCH exists (the
    # landing predicate has nothing to resolve otherwise, and would answer `None` anyway). Recorded
    # ALONGSIDE `commits_ahead`, which is untouched above and keeps its own meaning.
    merged_into_target = (
        lane_merged_into_target(repo_root, branch) if branch_exists else False
    )

    return LaneState(
        lane_id=lane_id,
        state=state,
        branch=branch,
        branch_exists=branch_exists,
        worktree_path=wt_path,
        worktree_registered=worktree_registered,
        head=head,
        base_sha=base_sha,
        requested_base=requested_base,
        commits_ahead=commits_ahead,
        dirty=dirty,
        owner=owner,
        owner_live=owner_live,
        merged_into_target=merged_into_target,
    )


class LaneCandidate(NamedTuple):
    """A candidate lane branch for a plan execution (92nox-tiz73 `75vic-kot72` E-02)."""

    lane_id: str
    state: LaneState
    receipt_consistent: bool
    attempt: int  # 0 for canonical (unscoped), N for attemptN

    @property
    def branch(self) -> str:
        return self.state.branch

    @property
    def base_sha(self) -> Optional[str]:
        return self.state.base_sha


def enumerate_lane_candidates(
    repo_root: Path,
    plan_id: str,
    receipt_base: str,
) -> List[LaneCandidate]:
    """Enumerate and classify all candidate lane branches for ``plan_id`` (92nox-tiz73 `75vic-kot72` E-02).

    Answers which lane an execution for ``plan_id`` actually ran in, given the receipt base it was
    issued against. Discovers candidate branches from git refs rather than reconstructing a single
    name, grouping canonical and attempt-scoped branches by an anchored regex, and recovering each
    candidate's inspection lane id with :func:`lane_id_from_branch`.

    SECOND INSTANCE OF RECONSTRUCT-A-BRANCH-NAME HAZARD (92nox-tiz73 `75vic-kot72` E-05):
    ``check_engine._plan_execution_tree`` was the second measured instance of the
    reconstruct-a-branch-name-from-an-id6 hazard that :func:`lane_id_from_branch` documents. Reconstructing
    ``aw/lane/<id6>`` missed attempt-scoped executions (e.g. ``aw/lane/<id6>_attempt2``), silently
    measuring the wrong abandoned tree.

    ANCHORED PATTERN: ``^aw/lane/<re.escape(id6)>(?:_attempt(\\d+))?$`` matches the canonical lane and
    any attempt-scoped suffix minted by ``_attempt_scoped_lane_id``, while strictly rejecting foreign
    branches (e.g. ``aw/lane/review-sweep-run-...``) and near-misses.

    RECEIPT CONSISTENCY: for each candidate, tests whether the lane HEAD descends from ``receipt_base``
    via ``git merge-base --is-ancestor <receipt_base> <lane HEAD>``.

    DETERMINISTIC ORDER: candidates are sorted by attempt number with canonical (attempt 0) first.

    FAIL-SAFE: returns an empty list rather than raising if git cannot answer or if repo_root is
    invalid. Takes no run-directory or item record (stays run-context-free and stdlib-only).
    """
    if not plan_id or not receipt_base:
        return []

    try:
        repo_path = Path(repo_root)
        pattern = re.compile(rf"^aw/lane/{re.escape(plan_id)}(?:_attempt(\d+))?$")

        # Discover branch candidates matching refs/heads/aw/lane/*
        if _BRANCH_CACHE is not None:
            prefix = "refs/heads/"
            all_branches = [
                ref[len(prefix) :]
                for ref in _BRANCH_CACHE
                if ref.startswith("refs/heads/aw/lane/")
            ]
        else:
            rc, out, _err = _git(
                repo_path,
                ["for-each-ref", "--format=%(refname:short)", "refs/heads/aw/lane/*"],
            )
            if rc != 0:
                return []
            all_branches = [line.strip() for line in out.splitlines() if line.strip()]

        candidates: List[LaneCandidate] = []
        for branch in all_branches:
            m = pattern.match(branch)
            if not m:
                continue
            attempt_str = m.group(1)
            attempt = int(attempt_str) if attempt_str is not None else 0

            lane_id = lane_id_from_branch(branch)
            if not lane_id:
                continue

            state = inspect_lane(repo_path, lane_id, base_commit=receipt_base)
            if not state.exists and not state.branch_exists:
                continue

            # Run ancestry check in candidate worktree if dir exists, otherwise in repo_path
            receipt_consistent = False
            if state.worktree_path and state.worktree_path.is_dir():
                rc, _out, _err = _git(
                    state.worktree_path,
                    ["merge-base", "--is-ancestor", receipt_base, "HEAD"],
                )
                receipt_consistent = rc == 0
            elif state.head or state.branch:
                target_ref = state.head or state.branch
                rc, _out, _err = _git(
                    repo_path,
                    ["merge-base", "--is-ancestor", receipt_base, target_ref],
                )
                receipt_consistent = rc == 0

            candidates.append(
                LaneCandidate(
                    lane_id=lane_id,
                    state=state,
                    receipt_consistent=receipt_consistent,
                    attempt=attempt,
                )
            )

        candidates.sort(key=lambda c: c.attempt)
        return candidates
    except Exception:
        return []


resolve_lane_candidates = enumerate_lane_candidates


# ---- lane ownership / liveness (laneorphan-01 `72voq-qan62` E-08) -------------------------------------
#
# Adoption must never hand a LIVE driver's worktree to a second driver. This is reachable today, not
# hypothetically: the driver run lock is per-run-directory, so it does NOT serialize two concurrent
# `aw oc run` processes in one checkout, and lane names derive from the bare id6 with no run scoping,
# so two runs given the same plan produce the SAME lane name. A freshly allocated, not-yet-committed
# lane of a LIVE run classifies EMPTY at the same base, so adopt-on-EMPTY alone would collide.
#
# MECHANISM CHOSEN: a durable OWNER RECORD (json under `.aw/worktrees/.owners/<lane>.json`) carrying
# hostname, pid, and boot-scoped process identity. `git worktree lock` was the alternative and is
# available at git 2.43.0, but it is rejected here for two reasons: it is keyed on the WORKTREE, so it
# says nothing about a branch-only leftover (the likelier residue), and a lock left by a killed process
# is indistinguishable from a live one, which would make the ACTUAL target case (a dead owner)
# unadoptable. The record is readable in both cases and lets a dead owner be told from a live one.
#
# FAIL SAFE: any doubt (unreadable record, foreign host, unknown pid semantics) falls through to
# attempt-scoped allocation rather than adopting.


def _owner_record_path(repo_root: Path, lane_id: str) -> Path:
    """The durable owner record path for ``lane_id``, anchored on the checkout (IPD 99muh-toh58).

    Resolves against the checkout control root (the single authority `ipd_lifecycle.receipt_dir`
    uses) rather than composing from the caller's cwd or passed `repo_root`, so an invocation from
    inside a lane worktree reaches the SAME single store under the checkout's owner records directory
    (`<main>/.aw/worktrees/.owners/` for tracked repos, `<AW_HOME>/projects/<id>/worktrees/.owners/`
    for clean-delta repos, IPD 62ses-suh21).
    For a main checkout or a non-git directory of a tracked repo, this is provably identical to composing from `repo_root`.

    THE IMPORT IS FUNCTION-LOCAL: this module imports no first-party package module at module level
    (pinned by `tests/test_worktree_lease_stdlib_only.py`).

    THE FALLBACK IS TOTAL: if `checkout_control_root` cannot be imported or raises, falls back to
    direct composition from `repo_root`.
    """
    record_leaf = "{0}.json".format(_lane_dirname(lane_id))
    try:
        from agent_workflows import ipd_lifecycle

        # OWNERS_SUBDIR is `.aw/worktrees/.owners`.
        # checkout_control_root(repo_root) returns the checkout's `.aw` root.
        tail = Path(OWNERS_SUBDIR).relative_to(".aw")
        return (
            ipd_lifecycle.checkout_control_root(repo_root) / tail / record_leaf
        ).resolve()
    except Exception:
        return (repo_root / OWNERS_SUBDIR / record_leaf).resolve()


def worktrees_root(repo_root: Path | str) -> Path:
    """Return the root directory for per-lane worktrees (IPD 62ses-suh21 E-04).

    When ipd_lifecycle.clean_delta_control_root(repo_root) is not None, returns
    <AW_HOME>/projects/<project_id>/worktrees (the parent of the owner records
    _owner_record_path already derives from the control root).
    Otherwise returns repo_root / WORKTREES_SUBDIR (the in-repo .aw/worktrees root).

    THE IMPORT IS FUNCTION-LOCAL: this module imports no first-party package module
    at module level (pinned by tests/test_worktree_lease_stdlib_only.py).

    THE FALLBACK IS TOTAL: if clean_delta_control_root cannot be imported or raises,
    falls back to repo_root / WORKTREES_SUBDIR.
    """
    root = Path(repo_root)
    try:
        from agent_workflows import ipd_lifecycle

        cd_root = ipd_lifecycle.clean_delta_control_root(root)
        if cd_root is not None:
            return cd_root / "worktrees"
    except Exception:
        pass
    return root / WORKTREES_SUBDIR


def _ensure_clean_delta_lane_ignore(lane_path: Path | str) -> None:
    """Write <lane>/.aw/.gitignore containing '*' (create-if-absent, never overwrite; IPD 62ses-suh21 E-05).

    In clean-delta repositories, no tracked .aw/.gitignore exists. Runner scratch inside the lane
    (<lane>/.aw/lane-scratch/, <lane>/.aw/state/...) would otherwise show up as untracked in
    git status --porcelain and be committed by snapshot_lane_dirty_work.
    Total: swallows any OSError.
    """
    try:
        lane_aw = Path(lane_path) / ".aw"
        ignore_file = lane_aw / ".gitignore"
        if not ignore_file.exists():
            lane_aw.mkdir(parents=True, exist_ok=True)
            ignore_file.write_text("*\n", encoding="utf-8")
    except OSError:
        pass


def _process_start_token(pid: int) -> Optional[str]:
    """A boot-scoped token distinguishing THIS process from a later pid reuse, or None if unknown."""
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes

            class FILETIME(ctypes.Structure):
                _fields_ = [
                    ("dwLowDateTime", wintypes.DWORD),
                    ("dwHighDateTime", wintypes.DWORD),
                ]

            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.OpenProcess.restype = wintypes.HANDLE
            kernel32.OpenProcess.argtypes = [
                wintypes.DWORD,
                wintypes.BOOL,
                wintypes.DWORD,
            ]
            kernel32.GetProcessTimes.restype = wintypes.BOOL
            kernel32.GetProcessTimes.argtypes = [
                wintypes.HANDLE,
                ctypes.POINTER(FILETIME),
                ctypes.POINTER(FILETIME),
                ctypes.POINTER(FILETIME),
                ctypes.POINTER(FILETIME),
            ]
            kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

            process_query_limited_information = 0x1000
            handle = kernel32.OpenProcess(process_query_limited_information, False, pid)
            if not handle:
                return None
            try:
                creation = FILETIME()
                exit_time = FILETIME()
                kernel = FILETIME()
                user = FILETIME()
                if kernel32.GetProcessTimes(
                    handle,
                    ctypes.byref(creation),
                    ctypes.byref(exit_time),
                    ctypes.byref(kernel),
                    ctypes.byref(user),
                ):
                    return str((creation.dwHighDateTime << 32) | creation.dwLowDateTime)
            finally:
                kernel32.CloseHandle(handle)
        except Exception:
            return None
        return None

    try:
        with open(
            "/proc/{0}/stat".format(pid), "r", encoding="utf-8", errors="replace"
        ) as fh:
            fields = fh.read().rsplit(")", 1)[-1].split()
        # field 22 after the comm field is starttime (jiffies since boot)
        return fields[19]
    except FileNotFoundError:
        if os.path.exists("/proc/self/stat"):
            return None
    except Exception:
        return None

    try:
        res = subprocess.run(
            ["ps", "-p", str(pid), "-o", "lstart="],
            capture_output=True,
            text=True,
            timeout=5.0,
        )
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    except Exception:
        pass
    return None


def write_lane_owner(repo_root: Path, lane_id: str, **extra: object) -> Path:
    """Record durably that THIS process owns ``lane_id`` (E-08). Survives process exit."""
    path = _owner_record_path(repo_root, lane_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    pid = os.getpid()
    record = {
        "lane_id": lane_id,
        "host": socket.gethostname(),
        "pid": pid,
        "start_token": _process_start_token(pid),
        "allocated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    record.update({k: v for k, v in extra.items() if v is not None})
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    tmp.replace(path)
    return path


def read_lane_owner(repo_root: Path, lane_id: str) -> Optional[dict]:
    """Read a lane's durable owner record, or None when absent/unreadable."""
    path = _owner_record_path(repo_root, lane_id)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def clear_lane_owner(repo_root: Path, lane_id: str) -> None:
    """Drop a lane's owner record (called on teardown; best-effort)."""
    try:
        _owner_record_path(repo_root, lane_id).unlink()
    except Exception:
        pass


def _owner_is_live(owner: dict) -> Optional[bool]:
    """True if the recorded owner process is still running, False if gone, None if undeterminable."""
    if not isinstance(owner, dict):
        return None
    pid = owner.get("pid")
    host = owner.get("host")
    if not isinstance(pid, int):
        return None
    if host and host != socket.gethostname():
        # A record from another machine: we cannot tell, so treat as UNKNOWN (never adopt).
        return None
    from agent_workflows import platform_lock

    alive = platform_lock.pid_alive(pid)
    if not alive:
        return alive
    token = owner.get("start_token")
    if token is not None:
        current = _process_start_token(pid)
        if current is not None and current != token:
            return False  # pid was REUSED by a different process; the owner is gone
        if current is None and not platform_lock.pid_alive(pid):
            return False
    return True


_OWNER_STORE_PRESENT = "present"
_OWNER_STORE_ABSENT = "absent"
_OWNER_STORE_UNREACHABLE = "unreachable"


def _classify_owner_record(repo_root: Path, lane_id: str) -> str:
    """Classify the owner store status for ``lane_id`` (IPD 99muh-toh58 E-03).

    Returns:
      - ``_OWNER_STORE_PRESENT``: The owner record file exists on disk.
      - ``_OWNER_STORE_ABSENT``: The record does not exist, and the store is reachable (either the
        owners directory is present and searchable, or neither the directory nor record exists yet).
      - ``_OWNER_STORE_UNREACHABLE``: The owners store cannot be reached or read (permission denied,
        directory replaced by a file, or other filesystem error).

    Uses `os.stat` directly because `Path.exists()` swallows PermissionError and other OSErrors,
    collapsing unreachable stores into absent ones.
    """
    path = _owner_record_path(repo_root, lane_id)
    parent = path.parent
    try:
        os.stat(path)
        return _OWNER_STORE_PRESENT
    except FileNotFoundError:
        try:
            pst = os.stat(parent)
            if not stat.S_ISDIR(pst.st_mode) or not os.access(
                parent, os.R_OK | os.X_OK
            ):
                return _OWNER_STORE_UNREACHABLE
            return _OWNER_STORE_ABSENT
        except FileNotFoundError:
            # No owners directory yet (first allocation) is genuinely absent and adoptable.
            return _OWNER_STORE_ABSENT
        except OSError:
            return _OWNER_STORE_UNREACHABLE
    except OSError:
        return _OWNER_STORE_UNREACHABLE


def lane_owned_by_other_live_process(repo_root: Path, lane_id: str) -> bool:
    """True only when a DIFFERENT, still-running process owns this lane.

    This is the question both adoption and interrupt-time reclamation actually need to ask, and it is
    NOT "is the owner alive". A driver reclaiming its own lanes at shutdown is itself the live owner of
    every one of them, so a bare liveness test would make reclamation a no-op and leak every lane,
    which is the exact defect being fixed. Undeterminable liveness counts as owned (fail safe).
    """
    owner = read_lane_owner(repo_root, lane_id)
    if owner is None:
        status = _classify_owner_record(repo_root, lane_id)
        if status == _OWNER_STORE_ABSENT:
            return False
        # Record exists on disk but is unreadable, or store is unreachable: undeterminable liveness
        # counts as owned (fail safe).
        return True
    if owner.get("pid") == os.getpid() and owner.get("host") == socket.gethostname():
        return False
    is_live = _owner_is_live(owner)
    if is_live is True and os.name == "nt":
        # On Windows, GetExitCodeProcess can transiently return STILL_ACTIVE (259)
        # during process exit. A momentary retry avoids rejecting uninstallation
        # of lanes whose owner just exited.
        time.sleep(0.05)
        is_live = _owner_is_live(owner)
    return is_live is not False


def lane_is_safe_to_adopt(repo_root: Path, lane_id: str) -> Tuple[bool, str]:
    """Positive-evidence liveness gate (E-08): may we take over this lane's worktree?

    Returns (safe, reason). Fails SAFE: an owner that is live, or whose liveness cannot be
    determined, is NOT adoptable. A lane with no owner record at all IS adoptable, because records are
    only ever written by an allocating driver and its absence means no driver claims it.

    ADOPTION MUST STAY POSSIBLE FOR THE ACTUAL TARGET CASE, a lane whose owning process is gone, so
    this distinguishes a dead owner from a live one rather than refusing all adoption. It also treats
    THIS process as an allowed owner: a driver re-allocating its own lane (a retry inside one run) is
    the resumable case, not a collision. The hazard E-08 exists for is a DIFFERENT live process.
    """
    owner = read_lane_owner(repo_root, lane_id)
    if owner is None:
        status = _classify_owner_record(repo_root, lane_id)
        if status == _OWNER_STORE_UNREACHABLE:
            return False, "owner store unreadable; failing safe"
        if status == _OWNER_STORE_PRESENT:
            return False, "owner record present but unreadable; failing safe"
        return True, "no owner record; unclaimed"
    if owner.get("pid") == os.getpid() and owner.get("host") == socket.gethostname():
        return True, "owned by THIS process (pid {0}); self-reallocation".format(
            os.getpid()
        )
    live = _owner_is_live(owner)
    if live is True:
        return False, "owner pid {0} on {1} is LIVE".format(
            owner.get("pid"), owner.get("host")
        )
    if live is None:
        return False, "owner liveness undeterminable ({0!r}); failing safe".format(
            {k: owner.get(k) for k in ("host", "pid")}
        )
    return True, "owner pid {0} is gone".format(owner.get("pid"))


# ---- worktree allocation -------------------------------------------------------------------------

# Allocation dispositions (E-03). Reported to the CALLER rather than emitted as ledger events here:
# this module imports only stdlib and is reused to allocate disposable candidate worktrees, so an
# event hook here would both couple a low-level primitive to run context and misrecord candidates.
DISPOSITION_CREATED = "created"
DISPOSITION_ADOPTED = "adopted"
DISPOSITION_ATTEMPT_SCOPED = "attempt-scoped"


class WorktreeHandle(NamedTuple):
    lane_id: str
    path: Path  # absolute worktree path
    branch: str  # the branch created for (or adopted for) this lane's worktree
    base_commit: str
    # laneorphan-01 (`72voq-qan62`) E-03: which outcome actually occurred. Defaulted so existing
    # positional construction and unpacking keep working.
    disposition: str = DISPOSITION_CREATED
    # When attempt-scoped, the lane this allocation was DISPLACED FROM (left untouched).
    displaced_from: Optional[str] = None
    # The reason an adoption was declined, when one was.
    disposition_detail: Optional[str] = None


def _attempt_scoped_lane_id(repo_root: Path, lane_id: str, base_commit: str) -> str:
    """The next free ``<lane_id>:attemptN`` id. Rides the EXISTING name sanitizer (`:` -> `_`), so it
    needs no new naming mechanism: `abc123:attempt2` becomes branch `aw/lane/abc123_attempt2`."""
    for n in range(2, 1000):
        candidate = "{0}:attempt{1}".format(lane_id, n)
        st = inspect_lane(repo_root, candidate, base_commit=base_commit)
        if st.state == LANE_ABSENT:
            return candidate
    raise WorktreeError(
        "cannot attempt-scope lane {0!r}: 998 attempt-scoped lanes already exist".format(
            lane_id
        )
    )


def _seed_worktree_index_db(repo_root: Path, wt_path: Path) -> bool:
    """Best-effort online-backup seed of ``.aw/state/index.db`` from ``repo_root`` into ``wt_path``.

    Every stored path in ``index.db`` is repo-relative, so a newly created isolated worktree can
    reuse the primary checkout's SQLite index instead of triggering repeated ~40-50s ephemeral
    in-memory rebuilds on every read-only ``aw show`` / ``aw ipd lint`` call inside the lane.

    Guarded by ``git check-ignore`` so synthetic repos without a ``.gitignore`` rule for
    ``.aw/state/`` never receive an untracked file in the fresh worktree. Never raises.
    """
    src_db = Path(repo_root) / ".aw" / "state" / "index.db"
    dst_db = Path(wt_path) / ".aw" / "state" / "index.db"
    if not src_db.is_file() or dst_db.exists():
        return False
    try:
        ig_rc, _ig_out, _ig_err = _git(
            wt_path, ["check-ignore", "-q", ".aw/state/index.db"]
        )
        if ig_rc != 0:
            return False
    except Exception:
        return False

    tmp_db = dst_db.parent / f".index.db.seed.{os.getpid()}.tmp"
    src_conn: Optional[sqlite3.Connection] = None
    dst_conn: Optional[sqlite3.Connection] = None
    try:
        dst_db.parent.mkdir(parents=True, exist_ok=True)
        src_conn = sqlite3.connect(
            f"{src_db.resolve().as_uri()}?mode=ro", uri=True, timeout=5.0
        )
        dst_conn = sqlite3.connect(str(tmp_db), timeout=5.0)
        src_conn.backup(dst_conn)
        dst_conn.close()
        dst_conn = None
        src_conn.close()
        src_conn = None
        os.replace(str(tmp_db), str(dst_db))
        return True
    except Exception:
        for conn in (dst_conn, src_conn):
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
        try:
            if tmp_db.exists():
                tmp_db.unlink()
        except Exception:
            pass
        return False


def _seed_worktree_layout_artifacts(repo_root: Path, wt_path: Path) -> List[str]:
    """Copy version-matching gitignored layout artifacts from ``repo_root`` into ``wt_path``.

    Copies ``.aw/system/layout.json`` and ``.aw/system/layout.schema.json`` when
    ``repo_root/.aw/system/layout.json`` is valid JSON whose ``framework_version`` matches
    ``wt_path/.aw/system/VERSION``. Skips any file that already exists in ``wt_path`` or is not
    gitignored in ``wt_path`` (verified via ``git check-ignore -q``). Writes atomically with
    mode ``0o644`` via ``os.replace``. Uses only the Python standard library and never raises.
    """
    seeded: List[str] = []
    try:
        wt_version_path = Path(wt_path) / ".aw" / "system" / "VERSION"
        if not wt_version_path.is_file():
            return []
        wt_version = wt_version_path.read_text(encoding="utf-8").strip()
        if not wt_version:
            return []

        src_json = Path(repo_root) / ".aw" / "system" / "layout.json"
        if not src_json.is_file():
            return []

        doc = json.loads(src_json.read_text(encoding="utf-8"))
        if not isinstance(doc, dict):
            return []
        if str(doc.get("framework_version") or "").strip() != wt_version:
            return []

        candidates = (
            (".aw/system/layout.json", src_json),
            (
                ".aw/system/layout.schema.json",
                Path(repo_root) / ".aw" / "system" / "layout.schema.json",
            ),
        )
        for rel_path, src_path in candidates:
            dst = Path(wt_path) / rel_path
            if not src_path.is_file() or dst.exists():
                continue
            ig_rc, _ig_out, _ig_err = _git(wt_path, ["check-ignore", "-q", rel_path])
            if ig_rc != 0:
                continue

            tmp_path = dst.parent / f".{dst.name}.seed.{os.getpid()}.tmp"
            try:
                dst.parent.mkdir(parents=True, exist_ok=True)
                tmp_path.write_bytes(src_path.read_bytes())
                os.chmod(str(tmp_path), 0o644)
                os.replace(str(tmp_path), str(dst))
                seeded.append(rel_path)
            except OSError:
                try:
                    if tmp_path.exists():
                        tmp_path.unlink()
                except OSError:
                    pass
    except Exception:
        return seeded
    return seeded


def allocate_worktree(
    repo_root: Path,
    lane_id: str,
    *,
    base_commit: str = "HEAD",
    allow_adopt: bool = True,
) -> WorktreeHandle:
    """Create a REAL git worktree for a write lane, on a per-lane branch off ``base_commit``.

    IDEMPOTENT FOR THE SAME LANE IDENTITY (laneorphan-01 `72voq-qan62` E-02): a run must never be
    permanently wedged by its OWN leftovers, so this tolerates lane debris instead of raising:

      * ABSENT      -> create, exactly as before (`disposition="created"`).
      * EMPTY       -> ADOPT the existing lane (`disposition="adopted"`). A lane created by
                       `git worktree add -b <branch> <path> <base>` IS the base commit, so an empty
                       lane at the REQUESTED base is byte-identical to a fresh allocation. Gated on a
                       liveness check: a lane a LIVE process owns is never adopted.
      * STALE       -> attempt-scope. NOT adopted even though it is clean and empty, and the reason is
                       correctness, not tidiness: `aw ipd begin` freezes `base_head` at main's CURRENT
                       head and finalize computes this execution's changed set as
                       `git diff --name-only base_head..HEAD`, so committing on a lane cut from an
                       OLDER base makes main's own intervening commits appear in that delta and be
                       attributed to this execution.
      * HOLDS-WORK  -> attempt-scope. The existing lane may hold real unmerged work; leave it exactly
                       as it is and discoverable.
      * FOREIGN     -> attempt-scope. Not this run's lane to reuse.

    Attempt-scoping allocates `<lane_id>:attemptN` (branch `aw/lane/<lane>_attemptN`) ALONGSIDE the
    existing lane, which is left byte-identical. `handle.disposition` says which happened and
    `handle.displaced_from` names the lane displaced.

    Still FAILS CLOSED on a genuinely broken `git worktree add`. Note a failed add still CREATES the
    branch, so the failure path cleans that up, but ONLY when no branch existed before this call:
    a name-based delete would destroy a pre-existing lane branch that may hold unmerged commits.
    Consequently a failed allocation over a PRE-EXISTING branch legitimately leaves that branch in
    place, untouched.
    """
    rc, out, err = _git(repo_root, ["rev-parse", base_commit])
    if rc != 0:
        raise WorktreeError(
            "cannot resolve base commit {0!r}: {1}".format(base_commit, err.strip())
        )
    base_sha = out.strip()

    existing = inspect_lane(repo_root, lane_id, base_commit=base_sha)
    disposition = DISPOSITION_CREATED
    displaced_from: Optional[str] = None
    detail: Optional[str] = None
    target_lane = lane_id

    if existing.state == LANE_EMPTY and allow_adopt:
        safe, why = lane_is_safe_to_adopt(repo_root, lane_id)
        if safe and existing.worktree_registered and existing.worktree_path is not None:
            try:
                from agent_workflows import ipd_lifecycle

                if ipd_lifecycle.clean_delta_control_root(repo_root) is not None:
                    _ensure_clean_delta_lane_ignore(existing.worktree_path)
            except Exception:
                pass
            _seed_worktree_index_db(repo_root, existing.worktree_path)
            _seed_worktree_layout_artifacts(repo_root, existing.worktree_path)
            write_lane_owner(
                repo_root,
                lane_id,
                branch=existing.branch,
                worktree=str(existing.worktree_path),
                base_commit=base_sha,
                disposition=DISPOSITION_ADOPTED,
            )
            return WorktreeHandle(
                lane_id=lane_id,
                path=existing.worktree_path,
                branch=existing.branch,
                base_commit=base_sha,
                disposition=DISPOSITION_ADOPTED,
                displaced_from=None,
                disposition_detail="adopted empty lane at the requested base ({0})".format(
                    why
                ),
            )
        if not safe:
            detail = "declined to adopt: {0}".format(why)
        else:
            detail = "declined to adopt: branch exists with no registered worktree"
        target_lane = _attempt_scoped_lane_id(repo_root, lane_id, base_sha)
        disposition = DISPOSITION_ATTEMPT_SCOPED
        displaced_from = existing.branch
    elif existing.state != LANE_ABSENT:
        detail = "existing lane classified {0}; left untouched".format(existing.state)
        target_lane = _attempt_scoped_lane_id(repo_root, lane_id, base_sha)
        disposition = DISPOSITION_ATTEMPT_SCOPED
        displaced_from = existing.branch

    name = _lane_dirname(target_lane)
    wt_path = (worktrees_root(repo_root) / name).resolve()
    branch = "aw/lane/{0}".format(name)
    # Record the PRE-CALL ref state, so the failure path can clean up ONLY a branch THIS call made.
    pre_call_branch_existed = _git(repo_root, ["rev-parse", "--verify", branch])[0] == 0
    wt_path.parent.mkdir(parents=True, exist_ok=True)
    with _WORKTREE_ADD_LOCK:
        rc, _out, err = _git(
            repo_root,
            ["worktree", "add", "-b", branch, str(wt_path), base_sha],
        )
    if rc != 0:
        if not pre_call_branch_existed:
            # A failed add still creates the branch; delete the one WE created (and only that one).
            _git(repo_root, ["branch", "-D", branch])
        raise WorktreeError(
            "git worktree add failed for lane {0!r}: {1}".format(
                target_lane, err.strip()
            )
        )
    try:
        from agent_workflows import ipd_lifecycle

        if ipd_lifecycle.clean_delta_control_root(repo_root) is not None:
            _ensure_clean_delta_lane_ignore(wt_path)
    except Exception:
        pass
    _seed_worktree_index_db(repo_root, wt_path)
    _seed_worktree_layout_artifacts(repo_root, wt_path)
    write_lane_owner(
        repo_root,
        target_lane,
        branch=branch,
        worktree=str(wt_path),
        base_commit=base_sha,
        disposition=disposition,
    )
    return WorktreeHandle(
        lane_id=target_lane,
        path=wt_path,
        branch=branch,
        base_commit=base_sha,
        disposition=disposition,
        displaced_from=displaced_from,
        disposition_detail=detail,
    )


_NFS_RETRY_ERRNOS = frozenset(
    e
    for e in (
        errno.ENOTEMPTY,
        errno.EBUSY,
        errno.EACCES,
        errno.EPERM,
        getattr(errno, "ESTALE", None),
    )
    if e is not None
)


def rmtree_with_nfs_retry(
    path: Path,
    *,
    max_attempts: int = 5,
    base_delay: float = 0.25,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> None:
    """Recursively remove ``path``, retrying transient NFS ``ENOTEMPTY``/``EBUSY``/``ESTALE`` errors.

    On NFS mounts, unlinking a directory tree immediately after closing open handles (such as
    ``git worktree remove`` deleting ``.git/worktrees/<lane>`` or background tools releasing
    files) frequently leaves transient ``.nfs*`` silly-rename files that raise ``ENOTEMPTY`` on
    ``rmdir``. Retrying with linear backoff clears the directory once handles settle.
    """
    target = Path(path)
    if not target.exists() and not target.is_symlink():
        return

    target_abs = os.path.abspath(os.fspath(target))

    def _clear_readonly_and_retry(func: Any, entry: Any, _exc: Any) -> None:
        entry_str = os.fspath(entry)
        parent = os.path.dirname(entry_str)
        if parent:
            parent_abs = os.path.abspath(parent)
            try:
                if os.path.commonpath([parent_abs, target_abs]) == target_abs:
                    os.chmod(parent, stat.S_IRWXU)
            except (OSError, ValueError):
                pass
        try:
            mode = (
                stat.S_IRWXU
                if os.path.isdir(entry) and not os.path.islink(entry)
                else stat.S_IWRITE | stat.S_IREAD
            )
            os.chmod(entry, mode)
        except OSError:
            pass
        func(entry)

    attempts = max(1, int(max_attempts))
    for attempt in range(1, attempts + 1):
        try:
            if target.is_symlink() or target.is_file():
                try:
                    target.unlink()
                except PermissionError:
                    try:
                        os.chmod(target, stat.S_IWRITE | stat.S_IREAD)
                    except OSError:
                        pass
                    target.unlink()
            elif sys.version_info >= (3, 12):
                shutil.rmtree(target, onexc=_clear_readonly_and_retry)
            else:
                shutil.rmtree(target, onerror=_clear_readonly_and_retry)
            return
        except FileNotFoundError:
            return
        except OSError as exc:
            winerr = getattr(exc, "winerror", None)
            retryable = exc.errno in _NFS_RETRY_ERRNOS or winerr in (5, 32)
            if retryable and attempt < attempts:
                sleep_fn(base_delay * attempt)
                continue
            raise


def is_registered_git_worktree(repo_root: Path, worktree_path: Path) -> bool:
    """True iff ``worktree_path`` is an existing directory that is both a live git worktree
    (``git rev-parse --is-inside-work-tree`` == ``true``) and registered in ``git worktree list``.

    Queries git directly (never a memoized cache) so a half-deleted directory left behind after an
    NFS ``ENOTEMPTY`` teardown (whose ``.git`` file points at a deleted ``.git/worktrees/<lane>``)
    returns ``False`` instead of being mistaken for a usable lane.
    """
    wt = Path(worktree_path)
    if not wt.is_dir():
        return False
    rc_inside, out_inside, _err_inside = _git(
        wt, ["rev-parse", "--is-inside-work-tree"]
    )
    if rc_inside != 0 or out_inside.strip().lower() != "true":
        return False
    rc_list, out_list, _err_list = _git(repo_root, ["worktree", "list", "--porcelain"])
    if rc_list != 0:
        return False
    try:
        target_real = os.path.realpath(str(wt))
    except OSError:
        target_real = str(wt)
    for line in out_list.splitlines():
        if not line.startswith("worktree "):
            continue
        reg_raw = line[len("worktree ") :].strip()
        if not reg_raw:
            continue
        try:
            reg_real = os.path.realpath(reg_raw)
        except OSError:
            reg_real = reg_raw
        if reg_real == target_real:
            return True
    return False


_SNAPSHOT_REF_FORBIDDEN_CHARS = frozenset("~^:?*[")


def _validate_snapshot_ref_component(label: str, value: str) -> str:
    """Validate a single path component for ``lane_snapshot_ref_name``."""
    if not isinstance(value, str) or not value:
        raise ValueError(f"{label} must be a non-empty string")
    if any(ch.isspace() for ch in value):
        raise ValueError(f"{label} must not contain whitespace: {value!r}")
    if "/" in value or "\\" in value:
        raise ValueError(f"{label} must not contain path separators: {value!r}")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ValueError(
            f"{label} must not contain ASCII control characters: {value!r}"
        )
    if ".." in value:
        raise ValueError(f"{label} must not contain '..': {value!r}")
    if any(ch in _SNAPSHOT_REF_FORBIDDEN_CHARS for ch in value) or "@{" in value:
        raise ValueError(f"{label} must not contain Git ref metacharacters: {value!r}")
    if value.startswith(".") or value.endswith("."):
        raise ValueError(f"{label} must not start or end with '.': {value!r}")
    if value.endswith(".lock"):
        raise ValueError(f"{label} must not end with '.lock': {value!r}")
    return value


def lane_snapshot_ref_name(run_id: str, id6: str, prior_attempt_no: int) -> str:
    """Return the Git snapshot ref name for a prior attempt before lane adoption.

    Validates ``run_id``, ``id6``, and ``prior_attempt_no`` strictly so the returned ref
    always sits under ``LANE_SNAPSHOT_REF_PREFIX`` as
    ``refs/aw/snapshots/<run-id>/<id6>-attempt<prior_attempt_no>``.
    """
    clean_run_id = _validate_snapshot_ref_component("run_id", run_id)
    clean_id6 = _validate_snapshot_ref_component("id6", id6)
    if (
        isinstance(prior_attempt_no, bool)
        or not isinstance(prior_attempt_no, int)
        or prior_attempt_no < 1
    ):
        raise ValueError(
            f"prior_attempt_no must be an integer >= 1, got {prior_attempt_no!r}"
        )
    return f"{LANE_SNAPSHOT_REF_PREFIX}{clean_run_id}/{clean_id6}-attempt{prior_attempt_no}"


def verify_lane_worktree_healthy(
    repo_root: Path,
    lane_id: str,
    worktree_path: Path,
) -> Tuple[bool, str, Optional[str]]:
    """Run read-only Git health checks on a candidate lane worktree before adoption.

    Returns ``(True, "healthy", prior_head)`` when the lane directory exists, matches Git's
    registered worktree path for ``lane_id``, is a live registered Git worktree attached to
    the lane branch, resolves ``HEAD`` to a valid commit, and passes ``git status --porcelain``.
    Otherwise returns ``(False, "<reason>", None)`` without mutating the worktree or branch.
    """
    if not isinstance(lane_id, str) or not lane_id.strip():
        return False, "missing prior lane id", None
    wt = Path(worktree_path)
    if not wt.is_dir():
        return False, f"prior worktree path {str(wt)!r} does not exist", None

    st = inspect_lane(repo_root, lane_id)
    if not st.worktree_registered:
        return False, f"prior lane {lane_id!r} is not registered", None
    if not st.branch_exists:
        return (
            False,
            f"prior lane {lane_id!r} branch {st.branch!r} does not exist",
            None,
        )
    if st.worktree_path is None:
        return False, f"prior lane {lane_id!r} has no registered worktree path", None

    if os.path.realpath(str(st.worktree_path)) != os.path.realpath(str(wt)):
        return (
            False,
            f"prior lane {lane_id!r} registered path {str(st.worktree_path)!r} does not match {str(wt)!r}",
            None,
        )

    if not is_registered_git_worktree(repo_root, wt):
        return (
            False,
            f"prior worktree {str(wt)!r} is not a live registered git worktree",
            None,
        )

    rc_sym, out_sym, err_sym = _git(wt, ["symbolic-ref", "--quiet", "HEAD"])
    expected_ref = f"refs/heads/{st.branch}"
    if rc_sym != 0 or out_sym.strip() != expected_ref:
        detail = out_sym.strip() or err_sym.strip() or "detached HEAD"
        return (
            False,
            f"prior worktree HEAD ({detail!r}) is not attached to {expected_ref!r}",
            None,
        )

    rc_head, out_head, err_head = _git(wt, ["rev-parse", "--verify", "HEAD^{commit}"])
    prior_head = out_head.strip()
    if rc_head != 0 or not prior_head:
        return (
            False,
            f"prior worktree HEAD does not resolve to a commit: {err_head.strip() or 'invalid HEAD'}",
            None,
        )

    rc_status, _out_status, err_status = _git(wt, ["status", "--porcelain"])
    if rc_status != 0:
        return (
            False,
            f"prior worktree git status failed: {err_status.strip() or f'exit {rc_status}'}",
            None,
        )

    return True, "healthy", prior_head


def create_lane_snapshot_ref(
    repo_root: Path,
    *,
    run_id: str,
    id6: str,
    prior_attempt_no: int,
    head_sha: str,
) -> Tuple[bool, str, str]:
    """Create a non-destructive Git snapshot ref for a prior attempt's lane HEAD.

    Creates ``refs/aw/snapshots/<run-id>/<id6>-attempt<prior_attempt_no>`` atomically with
    a zero-OID old-value guard. Succeeds idempotently if the ref already points to the same
    commit, and fails closed without overwriting if the ref already points to a different commit.
    """
    try:
        ref_name = lane_snapshot_ref_name(run_id, id6, prior_attempt_no)
    except ValueError as exc:
        return False, "", str(exc)

    rc_fmt, _out_fmt, err_fmt = _git(repo_root, ["check-ref-format", ref_name])
    if rc_fmt != 0:
        return False, ref_name, err_fmt.strip() or "invalid git ref format"

    if not isinstance(head_sha, str) or not head_sha.strip():
        return False, ref_name, "invalid head commit"
    rc_rev, out_rev, err_rev = _git(
        repo_root, ["rev-parse", "--verify", f"{head_sha.strip()}^{{commit}}"]
    )
    resolved_sha = out_rev.strip()
    if rc_rev != 0 or not resolved_sha:
        return False, ref_name, err_rev.strip() or "invalid head commit"

    rc_existing, out_existing, _err_existing = _git(
        repo_root, ["rev-parse", "--verify", f"{ref_name}^{{commit}}"]
    )
    if rc_existing == 0:
        existing_sha = out_existing.strip()
        if existing_sha == resolved_sha:
            return True, ref_name, resolved_sha
        return (
            False,
            ref_name,
            f"snapshot ref {ref_name} already exists at {existing_sha}",
        )

    rc_upd, _out_upd, err_upd = _git(
        repo_root,
        [
            "update-ref",
            "-m",
            f"aw: lane snapshot before attempt {prior_attempt_no + 1} adoption",
            ref_name,
            resolved_sha,
            "0" * 40,
        ],
    )
    if rc_upd != 0:
        return False, ref_name, err_upd.strip() or "git update-ref failed"
    return True, ref_name, resolved_sha


def _is_nfs_teardown_residual_error(err: str) -> bool:
    """True when ``git worktree remove`` failed with an NFS-style residual directory error."""
    low = (err or "").lower()
    return any(
        needle in low
        for needle in (
            "directory not empty",
            "failed to delete",
            "enotempty",
            "device or resource busy",
            "stale file handle",
        )
    )


def teardown_worktree(
    repo_root: Path,
    handle: WorktreeHandle,
    *,
    force: bool = True,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> None:
    """Remove a lane's git worktree and delete its per-lane branch. Fail-loud on the worktree removal
    itself (a leaked worktree would keep a path claimed).

    DATA-SAFETY WARNING, and it is not theoretical: this deletes the per-lane BRANCH as well as the
    worktree, and `--force` also destroys UNCOMMITTED files in the lane. MEASURED: after tearing down
    a lane holding one commit, the branch is gone, `git reflog show <branch>` is EMPTY, and the commit
    survives only as an UNREFERENCED object, i.e. garbage-collectable with no ref and no reflog to
    recover it from; and uncommitted lane files are gone from git AND from disk with nothing to
    recover. So the branch deletion is a DATA-SAFETY HAZARD for any lane that holds work, NOT the
    "best-effort, not a correctness hazard" cleanup an earlier comment here claimed. An unreferenced
    commit object remains findable by `git fsck` by subject (via `runner_shared.find_dangling_commits_by_subject`)
    until git garbage collection prunes it; note the two limits: dangling objects are strictly local to this
    checkout and can expire to gc at any time. This does not make teardown safe: uncommitted files are
    still destroyed unrecoverably.

    Callers must therefore CLASSIFY FIRST and tear down only a provably-empty lane. Use
    `inspect_lane` (`LaneState.reclaimable`) or the drivers' `reclaim_lanes_on_interrupt`, which
    preserves anything holding work. Never call this on an unclassified lane.
    """
    args = ["worktree", "remove", str(handle.path)]
    if force:
        args.append("--force")
    with _WORKTREE_ADD_LOCK:
        rc, _out, err = _git(repo_root, args)
    if rc != 0:
        # On NFS checkouts, `git worktree remove` frequently deletes `.git/worktrees/<lane>`
        # first and then fails deleting the working directory with `Directory not empty`
        # (`ENOTEMPTY`). When `force` is set and either git reported that residual-delete
        # failure or the path is no longer a registered git worktree, retry recursive cleanup
        # with backoff and prune stale worktree metadata so the branch and `.owners/*.json`
        # do not leak.
        wt_path = Path(handle.path)
        can_retry_cleanup = force and (
            _is_nfs_teardown_residual_error(err)
            or not is_registered_git_worktree(repo_root, wt_path)
        )
        if can_retry_cleanup:
            try:
                rmtree_with_nfs_retry(wt_path, sleep_fn=sleep_fn)
            except OSError as rm_exc:
                raise WorktreeError(
                    "git worktree remove failed for lane {0!r}: {1} "
                    "(NFS fallback rmtree also failed: {2})".format(
                        handle.lane_id, err.strip(), rm_exc
                    )
                ) from rm_exc
            with _WORKTREE_ADD_LOCK:
                _git(repo_root, ["worktree", "prune"])
            if wt_path.exists():
                raise WorktreeError(
                    "git worktree remove failed for lane {0!r}: {1} "
                    "(path still exists after fallback cleanup)".format(
                        handle.lane_id, err.strip()
                    )
                )
        else:
            raise WorktreeError(
                "git worktree remove failed for lane {0!r}: {1}".format(
                    handle.lane_id, err.strip()
                )
            )
    with _WORKTREE_ADD_LOCK:
        _git(repo_root, ["branch", "-D", handle.branch])
    clear_lane_owner(repo_root, handle.lane_id)


def snapshot_lane_dirty_work(
    repo_root: Path,
    handle: WorktreeHandle,
    *,
    note: str = "",
    runner: Optional[str] = None,
    model: Optional[str] = None,
    run_id: Optional[str] = None,
    item_id6: Optional[str] = None,
) -> Optional[str]:
    """COMMIT a preserved lane's UNCOMMITTED work to its own lane branch, marked as an interrupted
    snapshot (laneorphan-01 `72voq-qan62` E-09). Returns the snapshot commit sha, or None when the lane
    tree was already clean (no empty snapshot is ever made).

    Why this exists: `git worktree remove --force` destroys a lane's uncommitted files from git AND
    from disk, unrecoverably and silently (measured). Merely declining to delete them leaves them one
    careless cleanup away from gone, with no record of what they were. A commit on the lane branch is
    unlosable, inspectable, and revertible by comparison.

    This is NOT the auto-stash the house rules forbid: that prohibition protects a HUMAN's checkout
    from being rewritten, whereas this writes only inside a driver-created lane whose sole content is
    that turn's work. Nothing outside the lane worktree is touched and main is never committed to.

    Two deliberate implementation choices keep it inside the execution contract. Staging is
    PATH-SCOPED to the exact paths `git status --porcelain` reports, never `git add -A`/`--all`. And
    the commit is made with PLUMBING (`write-tree` + `commit-tree` + `update-ref`) rather than
    `git commit`, so no hook runs and no `--no-verify` is needed: a hook that rejected or rewrote the
    snapshot would defeat the one thing this function exists to guarantee, which is that the work
    cannot be lost.
    """
    wt = Path(handle.path)
    if not wt.is_dir():
        return None
    rc, out, _err = _git(wt, ["status", "--porcelain"])
    if rc != 0 or not out.strip():
        return None
    paths: List[str] = []
    for line in out.splitlines():
        if not line.strip():
            continue
        entry = line[3:] if len(line) > 3 else ""
        if " -> " in entry:  # a rename: stage both sides
            old, new = entry.split(" -> ", 1)
            paths.extend([old.strip().strip('"'), new.strip().strip('"')])
        elif entry:
            paths.append(entry.strip().strip('"'))
    if not paths:
        return None
    # PATH-SCOPED staging of exactly the lane's own dirty paths (never `add -A`/`--all`).
    rc, _out, err = _git(wt, ["add", "--", *paths])
    if rc != 0:
        raise WorktreeError(
            "cannot stage interrupted snapshot for lane {0!r}: {1}".format(
                handle.lane_id, err.strip()
            )
        )
    # The subject line is built from the SHARED prefix constant (E-02), so the classifier that reads
    # this message back cannot drift from the writer that produced it.
    message = (
        INTERRUPTED_SNAPSHOT_SUBJECT_PREFIX
        + " lane {0}\n\n"
        "Recorded by the driver when the run was interrupted, so the lane's uncommitted edits\n"
        "could not be lost. This is a preservation snapshot, NOT validated or reviewed work.\n"
        "Inspect, amend, or discard it deliberately.\n".format(handle.lane_id)
    )
    if note:
        message += "\n{0}\n".format(note)
    from agent_workflows import git_commit_helper as _gch

    ident = _gch.agent_commit_identity(
        wt,
        runner=runner,
        model=model,
        run_id=run_id,
        item_id6=item_id6,
        message=message,
    )
    rc, tree, err = _git(wt, ["write-tree"])
    if rc != 0:
        raise WorktreeError(
            "cannot write interrupted-snapshot tree for lane {0!r}: {1}".format(
                handle.lane_id, err.strip()
            )
        )
    rc, parent, _err = _git(wt, ["rev-parse", "HEAD"])
    args = ["commit-tree", tree.strip()]
    if rc == 0 and parent.strip():
        args.extend(["-p", parent.strip()])
    args.extend(["-m", ident.message])
    rc, commit, err = _git(wt, args, env=ident.env)
    if rc != 0:
        raise WorktreeError(
            "cannot record interrupted snapshot for lane {0!r}: {1}".format(
                handle.lane_id, err.strip()
            )
        )
    sha = commit.strip()
    rc, _out, err = _git(
        wt, ["update-ref", "-m", "aw: interrupted lane snapshot", "HEAD", sha]
    )
    if rc != 0:
        raise WorktreeError(
            "cannot advance lane {0!r} to its interrupted snapshot: {1}".format(
                handle.lane_id, err.strip()
            )
        )
    return sha


# ---- fresh session allocation --------------------------------------------------------------------


class SessionHandle(NamedTuple):
    lane_id: str
    session_id: str


def allocate_session(lane_id: str, run_id: str) -> SessionHandle:
    """Allocate a fresh, deterministic session id for a lane (distinct per lane + run)."""
    return SessionHandle(
        lane_id=lane_id,
        session_id="sess-{0}-{1}".format(run_id, _lane_dirname(lane_id)),
    )


# ---- per-path exclusive lease --------------------------------------------------------------------


class LeaseTable:
    """A per-path exclusive-ownership lease table (net-new). At most one lane may own any given path.

    A lane claims the exact set of paths it will write (its ``files_targeted`` + generated files +
    shared surfaces). A second lane attempting to claim an already-owned path is REJECTED
    (LeaseConflictError), which is what prevents two concurrent workers from touching the same file.
    """

    def __init__(self) -> None:
        # path -> owning lane_id
        self._owner: Dict[str, str] = {}
        # lane_id -> set of paths it owns
        self._held: Dict[str, set] = {}

    def owner_of(self, path: str) -> Optional[str]:
        return self._owner.get(path)

    def held_by(self, lane_id: str) -> Tuple[str, ...]:
        return tuple(sorted(self._held.get(lane_id, set())))

    def claim(self, lane_id: str, paths: Sequence[str]) -> None:
        """Atomically claim ``paths`` for ``lane_id``. Fails closed (no partial claim) if ANY path is
        already owned by a different lane."""
        conflicts = [
            (p, self._owner[p])
            for p in paths
            if p in self._owner and self._owner[p] != lane_id
        ]
        if conflicts:
            p, other = conflicts[0]
            raise LeaseConflictError(
                "lane {0!r} cannot claim path {1!r}: already owned by lane {2!r}".format(
                    lane_id, p, other
                )
            )
        for p in paths:
            self._owner[p] = lane_id
            self._held.setdefault(lane_id, set()).add(p)

    def release(self, lane_id: str) -> None:
        """Release all paths owned by ``lane_id`` (called on lane teardown/integration)."""
        for p in list(self._held.get(lane_id, set())):
            if self._owner.get(p) == lane_id:
                del self._owner[p]
        self._held.pop(lane_id, None)

    def snapshot(self) -> Dict[str, str]:
        """A copy of the current path->owner map (for checkpointing/inspection)."""
        return dict(self._owner)


# ---- worker path-fencing -------------------------------------------------------------------------

# Paths a worker must NEVER touch (enforced by the lease + worktree isolation). These are coordinator-
# owned authoritative surfaces.
FORBIDDEN_WORKER_PATH_HINTS: Tuple[str, ...] = (
    "events.jsonl",
    ".aw/records/plans/",
    ".aw/records/backlog/",
    ".aw/records/walkthroughs/",
    ".aw/records/runs/",
)


def path_is_worker_forbidden(path: str) -> bool:
    """True if ``path`` is a coordinator-owned surface a worker lane must never write."""
    p = path.replace("\\", "/")
    return any(h in p for h in FORBIDDEN_WORKER_PATH_HINTS)


def assert_worker_scope(lane_id: str, paths: Sequence[str]) -> None:
    """Fail closed if a worker lane declares a write to a coordinator-owned surface (path-fencing)."""
    bad = [p for p in paths if path_is_worker_forbidden(p)]
    if bad:
        raise LeaseConflictError(
            "lane {0!r} declares a write to a coordinator-owned surface: {1}".format(
                lane_id, bad
            )
        )


def _gch_lockfree(args):
    """Lazy wrapper for `git_commit_helper.lockfree_git_argv` (avoids an import cycle at load)."""
    from agent_workflows.git_commit_helper import lockfree_git_argv

    return lockfree_git_argv(args)
