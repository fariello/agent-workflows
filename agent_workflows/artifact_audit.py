"""The ONE artifact location-and-status audit: "is this artifact where its recorded status says it
should be, and does its own front matter agree?"

BOTH `aw runs` AND `aw doctor` CALL THIS MODULE, so the two diagnosis surfaces cannot drift apart.
That wording is deliberate and follows `check_engine.evaluate_review_finding_escalation`, whose
docstring exists for the same reason: an audit VERDICT that two tools compute separately is an audit
two tools will eventually disagree about. Before IPD `64bof-puw74` this predicate lived privately in
`run_viewer.py`, so `aw runs` could tell an operator that a step's plan was in the wrong directory
while `aw doctor`, the tool a human actually reaches for, could not see it at all. The in-repo
precedent for the failure this prevents is `render_stream` plus `tests/test_runner_refork_guard.py`
(deleted in `19313eed`; no live guard currently asserts this), which pinned 28 (runner, symbol) pairs
because two host drivers had already re-forked the same helpers.

WHY THE FILE LOOKUP RESOLVES THROUGH ``selectors`` RATHER THAN A PRIVATE DIRECTORY LIST.
The extracted implementation hardcoded nine directories and returned the FIRST filename containing
the queried id6. Two measured defects came with that, and carrying either into a second consumer is
what this module exists to avoid:

* THE TYPE SET. The list covered plans and specs ONLY, so an artifact of any other type carrying the
  queried id6 was invisible: a `backlog` record returned ``None``. Latent for `aw runs` (whose steps
  are plans today) and live for any second consumer. NOTE, because the motivation is easy to get
  wrong: the old list was NOT blind to archived plans. `aw plans archive` writes MONTHLY ``YYYYMM/``
  shards INSIDE the terminal directories (`plans_archive`; `artifact_core.shard_for_date` returns
  ``cleaned[:6]``), those directories were in the list, and the loop used ``rglob``, so a plan at
  ``executed/202608/...`` was already found. The nonexistent ``plans/archive`` entry and the two
  legacy ``.agents/`` paths were dead weight in a list, not blind spots.
* FIRST-MATCH-WINS WITH NO COLLISION POLICY. ``selectors.resolve`` treats an id6 matching several
  files as "a data bug to fix, not overridable by --force" (``MATCH_ID6`` is in ``UNIQUE_KINDS``);
  the private loop silently picked one. :func:`find_artifact` therefore reports a collision through
  :attr:`ArtifactLookup.collisions` instead of hiding it behind an arbitrary pick.

MATCHING SEMANTICS: EXACT DECLARED ``- Id:`` FIRST, FILENAME ID6 SECOND, and both halves are
load-bearing. The exact rule is what makes widening the type set SAFE: the old substring rule would
also match a REVIEW record, because a review carries its SUBJECT's id6 in its filename, and reviews
were previously unreachable only because the hardcoded list never searched them. A review declares
``- Subject-Id:`` and not ``- Id:``, so the exact rule skips it for free. But an exact-only rule
would REGRESS the audit, which is why the filename tier exists. HISTORICAL REASON, NOW FIXED AT THE
SOURCE: ``selectors`` used to read a HARD-CAPPED 4096-byte header, and measured on this repository
268 of 1202 records declare an ``- Id:`` BEYOND that cap (this plan's own file declares it at byte
6485), so an exact-only lookup reported 268 artifacts as ``missing_entirely`` that were plainly on
disk. That truncation was a BUG and was fixed: ``selectors._read_header`` now reads to the end of the
metadata block (see its note, and the `runnoop`/`23ruk-qaz33` incident it records), so the exact tier no
longer loses a late ``- Id:``. The filename tier is KEPT regardless, because it covers a record with
no declared ``- Id:`` at all, which is a different gap than truncation. The filename tier is
restricted to the id6 field of the clustered naming grammar (``artifact_naming.parse_clustered``),
never a bare substring, so it cannot match a review record either.

WHY IT IS LIVENESS-AWARE, and do not remove the guard. The audit maps a recorded status onto an
expected directory (terminal statuses onto their terminal directory, everything pre-terminal onto
``pending/``). A step that is RUNNING RIGHT NOW legitimately has its plan in ``pending/`` with a
status that is neither terminal nor ``pending``, so a liveness-blind consumer reports every in-flight
run as drift, which is the fastest way to make a new diagnostic ignored. Liveness is an INPUT here,
never a derivation: it is computed from a RUN DIRECTORY's PID and lock holder
(``run_viewer.inspect_run_pid_and_runtime``, ``is_live=(holder != HOLDER_NONE)``) and this module only
carries it through. ``check_engine._receipt_is_live`` is the in-repo precedent, including its
FAIL-SAFE direction: when liveness cannot be determined, do NOT report.

THE ``aw check`` DECISION (IPD `64bof-puw74` E-05, maintainer ruling 2026-09-08): NO, `aw check` does not
gain this audit as a rule, and the tracked-only alternative is not the right shape either.
`aw check` is FAIL-CLOSED in CI, while this audit's expected status comes from a RUN's recorded step
status, and run records live under ``.aw/records/runs/``, which is GITIGNORED and absent from a fresh
clone and from every isolated lane worktree the runner allocates. The same commit would therefore
produce different `aw check` results in CI than locally, and a repository-level gate whose answer
depends on untracked local state is not a gate. WHAT WOULD MAKE A CHECK RULE VIABLE is an audit keyed
ONLY on tracked artifacts (comparing a record's own ``- Status:`` against its directory, with no run
input) - but that predicate ALREADY SHIPS as ``ipd_schema._check_path_status``, surfaced as lint rule
``IPD-M105``, so building it here would duplicate a working rule. The honest remaining gap is
REACHABILITY (getting ``IPD-M105`` into the sweep), which plan `54vor-paz95` owns. The same
run-record-coupling objection applies to `aw doctor`, which is why the doctor consumer here is
TRACKED-ONLY: see :func:`audit_tracked_artifact`.
"""

from __future__ import annotations

import contextlib
import os
import re
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Sequence, Set, Tuple

from agent_workflows import artifact_core as _core
from agent_workflows import artifact_naming as _naming
from agent_workflows import selectors as _sel

# Every record type whose tree may hold an artifact this audit is asked about. `selectors.resolve`
# takes ONE `record_type` per call and there is deliberately no all-types entry point, so a caller
# that does not know the type loops this vocabulary. Ordered by PRECEDENCE, which matters only for
# the filename tier (an exact `- Id:` match is unique by contract, and a multi-type exact match is
# reported as a collision rather than silently resolved). `plans` leads because every caller today
# audits plans; `other` is last because it is a catch-all.
TYPE_PRECEDENCE: tuple[str, ...] = (
    "plans",
    "specs",
    "backlog",
    "releases",
    "roadmaps",
    "research",
    "prompts",
    "walkthroughs",
    "comms",
    "other",
)

# The recorded status values that expect their artifact in a TERMINAL directory of the same name,
# mapped onto that directory. Everything else expects `pending/`.
_TERMINAL_EXPECTED_DIR = {
    "executed": "executed",
    "superseded": "superseded",
    "not-executed": "not-executed",
    "reusable": "reusable",
}

# The recorded statuses that mean THE RUN BELIEVED IT SUCCEEDED. A difference under one of these is
# backwards-looking: the run says done, so the artifact had better be terminal.
#
# DECISION (2026-10-01, backlog `70how-kan98`, IPD `51nuf-bat79`): the question of whether `substantially-complete`
# should share `complete`'s audit tolerance was asked and ANSWERED NO on measurement.
# (a) The asymmetry the backlog item was filed about does not exist, because this set is consulted on the
# canonical status and `substantially-complete` canonicalizes to `fail-gate` while `complete` is not in
# the set either, so both statuses are flagged in the identical shape.
# (b) Adding the legacy spelling `substantially-complete` to this set is a silent NO-OP, so a future editor
# who tries it and sees green has demonstrated nothing.
# (c) Adding `fail-gate` WOULD work and is REFUSED, because `fail-gate` is also the canonical form of
# `blocked` and `failed-safely`, so the one-line change tolerates three statuses while naming one.
# (d) Fenced by tests `test_substantially_complete_and_complete_plans_lifecycle_symmetry` (E-02) and
# `test_fail_gate_family_matches_complete_reference` (E-03) in `tests/test_artifact_audit.py`.
_RUN_SUCCESS_STATUSES = frozenset({"executed"})

# The terminal dispositions that are a RETIREMENT rather than an execution. Reaching one of these is
# forward progress, but of a kind that leaves NO finalize commit (see `CLASS_RETIRED`).
_RETIREMENT_DIRS = frozenset({"superseded", "not-executed"})


# --------------------------------------------------------------------------------------
# THE DIRECTIONAL CLASSIFICATION (IPD `15gog-puf24` E-03)
# --------------------------------------------------------------------------------------
#
# WHY DIRECTION AT ALL. The three booleans above answer "do the run record and the tree differ", which
# is not the question an operator has. A run record is IMMUTABLE HISTORY: gitignored, box-local state
# whose statuses were TRUE WHEN THE RUN ENDED. When reality legitimately moves on - a lane that was
# `integration-blocked` at 11:47Z gets integrated at 14:00Z - the booleans report the CORRECT new state
# as a defect, in red. Measured on the live corpus at review: 508 rows in that table, of which
# `('reviewed','executed','executed')` was 172 and `('queued','executed','executed')` 153, both
# legitimate post-run progress. A warning that is mostly false is already being ignored, so its true
# positives are already lost.
#
# THE ONE WAY TO GET THIS WRONG IS TO CLASSIFY ON DIRECTION ALONE, and a previous design was abandoned
# for exactly that on a recorded maintainer ruling (2026-09-05). This audit reads only a parent
# directory name and one `- Status:` line, so A LEGITIMATE FINALIZE AND A HAND-EDITED
# `- Status: executed` PLUS `git mv` ARE BYTE-IDENTICAL TO IT. Inferring "resolved" from direction
# would print a reassuring verdict for precisely the bypass `hooks/executed_transition_gate` exists to
# catch. So `CLASS_RESOLVED` requires BOTH direction AND read git evidence, and everything unprovable
# is a VISIBLE `CLASS_UNKNOWN`, never a quiet pass.

#: Forward: the run had not finished with this artifact, and it has since reached `executed/` with a
#: `lifecycle(<id6>): finalize` commit inside the after-the-run range. The ONLY class that asserts a
#: difference is benign, and the only one that requires evidence.
CLASS_RESOLVED = "resolved"

#: Forward into a RETIREMENT directory (`superseded/`/`not-executed/`), evidenced by the artifact's own
#: `RETIRED` banner plus its `- Status:` agreeing with its directory.
CLASS_RETIRED = "retired"

#: Backwards: the run recorded a SUCCESS but the artifact is in neither `executed/` nor a retirement
#: directory. Evidence the finalize did not stick. This is what the red styling is FOR.
CLASS_REGRESSED = "regressed"

#: No artifact could be found at all (or an id6 collision made the lookup refuse to pick).
CLASS_MISSING = "missing"

#: The run record and the tree agree. A POSITIVE finding.
CLASS_UNCHANGED = "unchanged"

#: A difference this audit CANNOT PROVE either way. A CONFESSION, not a finding, and deliberately
#: never collapsible into `CLASS_UNCHANGED` and never suppressible: an invisible confession is
#: indistinguishable from a clean pass to every reader, which is the whole point of the 2026-09-05
#: ruling.
CLASS_UNKNOWN = "unknown"

#: Every class, in report order.
ALL_CLASSES: Tuple[str, ...] = (
    CLASS_REGRESSED,
    CLASS_MISSING,
    CLASS_UNKNOWN,
    CLASS_RESOLVED,
    CLASS_RETIRED,
    CLASS_UNCHANGED,
)

#: The classes that mean SOMETHING IS ACTUALLY WRONG. Reserved for the alarming styling, and NO code
#: path may hide a row in one of these.
ALARMING_CLASSES: frozenset = frozenset({CLASS_REGRESSED, CLASS_MISSING})

#: The classes a consumer may suppress BY DEFAULT (counts still reported). Both HAVE evidence behind
#: them. `CLASS_UNKNOWN` is deliberately absent (OQ-01).
SUPPRESSIBLE_CLASSES: frozenset = frozenset({CLASS_RESOLVED, CLASS_RETIRED})

# The `CLASS_UNKNOWN` reasons, each a DISTINCT OPERATOR SITUATION. A bare `unknown` teaches nothing,
# and collapsing two of these would assert a search that never ran.
UNKNOWN_NO_EVIDENCE = "no lifecycle finalize commit in the after-the-run range"
UNKNOWN_NO_ENDING_HEAD = (
    "the run record carries no ending_head, so the range cannot be formed"
)
UNKNOWN_HEAD_UNREACHABLE = "the run record's ending_head is not in this repository's history, so the range cannot be formed"
UNKNOWN_GIT_UNAVAILABLE = (
    "git history could not be read (not a repository, git absent, or it failed)"
)
UNKNOWN_UNATTRIBUTABLE = "the artifact found could not be attributed to this step's id6"
UNKNOWN_NO_DIRECTION = (
    "the difference has no lifecycle direction (status disagreement in place)"
)
UNKNOWN_NOT_CLASSIFIED = (
    "no evidence index was supplied, so direction could not be evidenced"
)
UNKNOWN_TRACKED_ONLY = (
    "a tracked-only sweep cannot see a run record, so direction is unknowable"
)
UNKNOWN_TYPE_CONFLICT = (
    "the queue entry's explicit artifact type conflicts with the artifact found on disk"
)


# --------------------------------------------------------------------------------------
# The READ, TIME-BOUND git evidence for a forward lifecycle move (IPD `15gog-puf24` E-02)
# --------------------------------------------------------------------------------------


@dataclass
class FinalizeEvidenceIndex:
    """One git pass worth of `lifecycle(<id6>): finalize` facts, answering every row in Python.

    ONE PASS, NOT ONE PER ROW, and that is a usability requirement rather than an optimization.
    Measured at review on the live repository (2885 commits): a full `git log --format=%s` pass is
    ~46ms and a single `--grep` ~50ms, so per-row spawning across the measured 508 rows costs roughly
    25 SECONDS for a read-only view an operator runs interactively. Re-measured in this lane (3094
    commits): the combined `%H %P %s` pass this class uses is 42ms for the WHOLE table.

    * ``available``   - False when git could not be read at all. Every row then classifies
                        `CLASS_UNKNOWN` with :data:`UNKNOWN_GIT_UNAVAILABLE`; never a quiet pass.
    * ``unavailable_detail`` - what went wrong, for the row's reason text.
    * ``finalize_commits``   - id6 -> every commit whose SUBJECT is that plan's finalize subject.
                        A LIST, never a first match: `--grep` matches the message BODY, and the manual
                        merge commits in this repository QUOTE the gate's demand in their bodies, so a
                        body grep matches them and a `head -1` hides the real finalize commit
                        underneath. This index matches on the SUBJECT only, exactly as
                        `hooks/executed_transition_gate._intree_finalize_evidence_ok` does.
    * ``parents``     - commit -> its parents, so the ancestry needed for the TIME BOUND is computed
                        in Python instead of spawning `git merge-base --is-ancestor` per row.
    * ``head_reachable`` - every commit reachable from HEAD at index time.
    """

    available: bool = False
    unavailable_detail: str = ""
    finalize_commits: Dict[str, List[str]] = field(default_factory=dict)
    # 51hum-haw53 E-03: transition(backlog) and transition(spec) commits: id6 -> [(sha, target_status)]
    transition_commits: Dict[str, List[Tuple[str, str]]] = field(default_factory=dict)
    parents: Dict[str, List[str]] = field(default_factory=dict)
    head_reachable: Set[str] = field(default_factory=set)
    _ancestor_cache: Dict[str, Set[str]] = field(default_factory=dict, repr=False)
    _commit_idx: Dict[str, int] = field(default_factory=dict, repr=False)
    _ancestor_masks: Dict[str, int] = field(default_factory=dict, repr=False)
    _mask_parents_len: int = field(default=-1, repr=False)

    def _ensure_ancestor_masks(self) -> None:
        """Build O(V+E) integer bitsets of all ancestors once so ancestry checks run in O(1)."""
        if self._mask_parents_len == len(self.parents) and self._ancestor_masks:
            return
        nodes: Dict[str, int] = {}
        for c, ps in self.parents.items():
            if c not in nodes:
                nodes[c] = len(nodes)
            for p in ps:
                if p not in nodes:
                    nodes[p] = len(nodes)
        masks: Dict[str, int] = {}
        # Iterative post-order DFS avoids recursion limits on deep histories.
        for start in nodes:
            if start in masks:
                continue
            stack: List[Tuple[str, bool]] = [(start, False)]
            in_progress: Set[str] = set()
            while stack:
                node, expanded = stack.pop()
                if node in masks:
                    continue
                if expanded:
                    m = 1 << nodes[node]
                    for p in self.parents.get(node, ()):
                        pm = masks.get(p)
                        if pm is not None:
                            m |= pm
                    masks[node] = m
                    in_progress.discard(node)
                else:
                    if node in in_progress:
                        continue
                    in_progress.add(node)
                    stack.append((node, True))
                    for p in self.parents.get(node, ()):
                        if p not in masks and p not in in_progress:
                            stack.append((p, False))
        self._commit_idx = nodes
        self._ancestor_masks = masks
        self._mask_parents_len = len(self.parents)

    def _is_ancestor(self, candidate: str, descendant: str) -> bool:
        """True if ``candidate`` equals ``descendant`` or is reachable from ``descendant``."""
        if candidate == descendant:
            return True
        if self.parents:
            self._ensure_ancestor_masks()
            c_idx = self._commit_idx.get(candidate)
            d_mask = self._ancestor_masks.get(descendant)
            if c_idx is not None and d_mask is not None:
                return bool((d_mask >> c_idx) & 1)
        return candidate in self._ancestors_of(descendant)

    def _ancestors_of(self, commit: str) -> Set[str]:
        """``commit`` plus everything reachable FROM it, memoized per distinct commit."""
        cached = self._ancestor_cache.get(commit)
        if cached is not None:
            return cached
        seen: Set[str] = set()
        stack = [commit]
        while stack:
            cur = stack.pop()
            if cur in seen:
                continue
            seen.add(cur)
            stack.extend(self.parents.get(cur, ()))
        self._ancestor_cache[commit] = seen
        return seen

    def finalize_after(self, id6: str, ending_head: str) -> Tuple[Optional[str], str]:
        """Is there a finalize commit for ``id6`` AFTER ``ending_head``? Returns (commit, reason).

        THE RANGE IS ``<ending_head>..HEAD``, MIRRORING THE HOOK'S ``HEAD..<incoming>``, and the bound
        is mandatory rather than a refinement. "Is a finalize commit reachable from HEAD" is the WRONG
        QUESTION and the gate's own suite says so: `test_finalize_commit_already_on_head_is_not_evidence`
        (`tests/test_executed_transition_gate.py`) exists because AN OLD FINALIZE MUST NOT AUTHORIZE A
        NEW TRANSITION. An unbounded check would accept a plan that was finalized long ago, later
        hand-reverted to `pending/`, and then hand-re-`git mv`d into `executed/` - its old finalize
        commit is still reachable, so the viewer would call that bypass `resolved`.

        Every unprovable case returns ``(None, <reason>)`` and NEVER falls back to the weaker
        unbounded check.
        """
        if not self.available:
            return None, self.unavailable_detail or UNKNOWN_GIT_UNAVAILABLE
        if not ending_head:
            return None, UNKNOWN_NO_ENDING_HEAD
        if ending_head not in self.head_reachable:
            # A recorded head this repository cannot see (a squashed or discarded lane, a shallow
            # clone). The range genuinely cannot be formed, which is a DIFFERENT operator situation
            # from "the range was searched and held no finalize", so it gets its own reason.
            return None, UNKNOWN_HEAD_UNREACHABLE
        candidates = self.finalize_commits.get(id6, ())
        if not candidates:
            return None, UNKNOWN_NO_EVIDENCE
        for commit in candidates:  # SUBJECT matches, in history order
            if commit in self.head_reachable and not self._is_ancestor(
                commit, ending_head
            ):
                return commit, ""
        return None, UNKNOWN_NO_EVIDENCE

    def transition_after(
        self,
        id6: str,
        ending_head: str,
        target_status: Optional[str | Sequence[str]] = None,
    ) -> Tuple[Optional[str], str]:
        """Is there a transition commit for ``id6`` (optionally matching target_status) AFTER ``ending_head``?

        Time-bounded to ``<ending_head>..HEAD`` mirroring ``finalize_after`` (51hum-haw53 E-03).
        """
        if not self.available:
            return None, self.unavailable_detail or UNKNOWN_GIT_UNAVAILABLE
        if not ending_head:
            return None, UNKNOWN_NO_ENDING_HEAD
        if ending_head not in self.head_reachable:
            return None, UNKNOWN_HEAD_UNREACHABLE
        candidates = self.transition_commits.get(id6, ())
        if not candidates:
            return None, "no lifecycle transition commit in the after-the-run range"
        targets = (
            {target_status}
            if isinstance(target_status, str)
            else (set(target_status) if target_status is not None else None)
        )
        for commit, tgt in candidates:
            if commit in self.head_reachable and not self._is_ancestor(
                commit, ending_head
            ):
                if targets is None or tgt in targets:
                    return commit, ""
        return None, "no lifecycle transition commit in the after-the-run range"


#: How long the ONE history read may take. Small on purpose: this is a read-only viewer an operator
#: runs interactively, and `runner_shared._run_git` passes no timeout of its own, so a wedged git
#: would otherwise hang the view forever. A timeout is an `unknown`, never a pass.
GIT_READ_TIMEOUT_SECONDS: float = 20.0

#: The record separator inside one `git log` line. `\x1f` (ASCII US) cannot occur in a commit subject
#: written by any `aw` verb and is not special to git's pretty formats.
_LOG_SEP = "\x1f"

_FINALIZE_SUBJECT_RE = re.compile(
    r"\A"
    + re.escape(_core.LIFECYCLE_SUBJECT_KEYWORD)
    + r"\((?P<id6>[^)]+)\):\s*finalize\b"
)

_TRANSITION_SUBJECT_RE = re.compile(
    r"\Atransition\((?P<type>backlog|specs?)\):\s*move\s+(?P<id6>[^ \t\n\r\f\v-]+)\s*->\s*(?P<target>\S+)",
    re.IGNORECASE,
)


def build_finalize_evidence_index(repo_root: Path) -> FinalizeEvidenceIndex:
    """ONE read-only git pass collecting every finalize commit and the parent graph.

    THIS IS THE AUDIT'S FIRST AND ONLY GIT DEPENDENCY, so every failure mode is handled and every one
    of them resolves to an `unknown`: not a git repository, `git` absent from PATH, a shallow clone, a
    detached HEAD, a nonzero exit, a timeout. There is deliberately no path on which an unreadable
    history produces a reassuring verdict.

    Reuses ``runner_shared._run_git`` rather than adding a fourth same-named variant (that module's own
    comment documents three genuinely different `_run_git` functions and says not to unify them), and
    imports it LAZILY so this module stays cheap for the tracked-only doctor consumer, which needs no
    git at all.
    """
    idx = FinalizeEvidenceIndex()
    try:
        from agent_workflows.runner_shared import _run_git
    except Exception as exc:  # pragma: no cover - import-time environment failure
        idx.unavailable_detail = f"{UNKNOWN_GIT_UNAVAILABLE} ({type(exc).__name__})"
        return idx

    root = Path(repo_root)
    try:
        rc, out, err = _run_git(
            root,
            [
                "log",
                f"--format=%H{_LOG_SEP}%P{_LOG_SEP}%s",
                "--all",
                "--no-color",
            ],
            timeout=GIT_READ_TIMEOUT_SECONDS,
        )
    except Exception as exc:
        # FileNotFoundError (git absent), TimeoutExpired, NotADirectoryError, any OSError.
        idx.unavailable_detail = f"{UNKNOWN_GIT_UNAVAILABLE}: {type(exc).__name__}"
        return idx
    if rc != 0:
        detail = (err or "").strip().splitlines()
        idx.unavailable_detail = f"{UNKNOWN_GIT_UNAVAILABLE}: git exited {rc}" + (
            f" ({detail[0][:120]})" if detail else ""
        )
        return idx

    for line in out.splitlines():
        parts = line.split(_LOG_SEP)
        if len(parts) != 3:
            continue
        sha, parents_raw, subject = parts
        sha = sha.strip()
        if not sha:
            continue
        idx.parents[sha] = [p for p in parents_raw.split() if p]
        m = _FINALIZE_SUBJECT_RE.match(subject.strip())
        if m:
            idx.finalize_commits.setdefault(m.group("id6"), []).append(sha)
        m_trans = _TRANSITION_SUBJECT_RE.match(subject.strip())
        if m_trans:
            idx.transition_commits.setdefault(m_trans.group("id6"), []).append(
                (sha, m_trans.group("target").strip())
            )

    # HEAD's reachable set, from the SAME pass's parent graph rather than a second subprocess. A
    # detached HEAD resolves like any other commit; a HEAD that does not resolve (an empty repository)
    # leaves the set empty, so every row is `unknown` rather than silently evidenced.
    try:
        rc_head, head_out, _e = _run_git(
            root, ["rev-parse", "HEAD"], timeout=GIT_READ_TIMEOUT_SECONDS
        )
    except Exception as exc:
        idx.unavailable_detail = f"{UNKNOWN_GIT_UNAVAILABLE}: {type(exc).__name__}"
        return idx
    if rc_head != 0 or not head_out.strip():
        idx.unavailable_detail = f"{UNKNOWN_GIT_UNAVAILABLE}: HEAD did not resolve"
        return idx
    head = head_out.strip()
    idx.available = True
    idx.head_reachable = idx._ancestors_of(head)
    return idx


@dataclass
class ArtifactLookup:
    """The result of locating one artifact, carrying the COLLISION verdict rather than hiding it.

    * ``path``       - the resolved file, or None when nothing matched.
    * ``collisions`` - every path a UNIQUE-by-contract match landed on when there was more than one.
                       Non-empty means the repository has a data bug (one id6 declared by several
                       records); ``path`` is then None, because picking one arbitrarily is exactly
                       the silent behavior this module was extracted to remove.
    * ``kind``       - how it was found: ``id6`` (exact declared ``- Id:``), ``filename-id6`` (the
                       clustered grammar's id6 field), ``configured`` (a caller-supplied path that
                       exists), or None.
    """

    path: Optional[Path] = None
    collisions: List[Path] = None  # type: ignore[assignment]
    kind: Optional[str] = None

    def __post_init__(self) -> None:
        if self.collisions is None:
            self.collisions = []

    @property
    def is_collision(self) -> bool:
        return len(self.collisions) > 1


@dataclass
class ArtifactAudit:
    """One artifact's location/status verdict.

    Field names and semantics are those of the ``StepArtifactAudit`` this replaces, so the run
    viewer's three call sites render byte-identically. ``is_live`` is carried THROUGH from the
    caller and is never derived here (see the module docstring).
    """

    id6: str
    stem: str
    run_status: str
    missing_entirely: bool = False
    location_mismatch: bool = False
    status_mismatch: bool = False
    actual_dir: Optional[str] = None
    expected_dir: Optional[str] = None
    file_status: Optional[str] = None
    actual_path: Optional[Path] = None
    is_live: bool = False
    collisions: List[Path] = None  # type: ignore[assignment]
    # THE DIRECTIONAL CLASS IS ADDED BESIDE THE THREE BOOLEANS, NEVER INSTEAD OF THEM (IPD `15gog-puf24`
    # E-03, review PR-204). `aw runs --json` and `aw runs --agent` `asdict()` this dataclass straight
    # into PUBLISHED records, and `docs/cli-agent-protocol.md`'s stability rule makes an added optional
    # field backward compatible while REMOVING `missing_entirely`/`location_mismatch`/`status_mismatch`
    # would be a breaking change requiring an `aw.agent/v2` bump. So the booleans stay populated
    # exactly as before and a consumer pinned to them keeps working unchanged.
    #
    # Defaults to `CLASS_UNKNOWN` with a reason saying WHY, so an audit built by a caller that supplies
    # no evidence index (the tracked-only doctor route, or any older construction site) can never read
    # as a reassuring `CLASS_UNCHANGED` it did not earn.
    difference_class: str = CLASS_UNKNOWN
    class_reason: str = UNKNOWN_NOT_CLASSIFIED
    #: The `lifecycle(<id6>): finalize` commit that evidenced `CLASS_RESOLVED`, when there is one.
    evidence_commit: Optional[str] = None
    #: The run attempt's `ending_head`, i.e. the time bound this row's evidence was searched against.
    evidence_range_from: Optional[str] = None
    # 51hum-haw53 E-02: typed queue entry context
    artifact_type: Optional[str] = None
    action: Optional[str] = None
    initial_status: Optional[str] = None
    expected_status: Optional[str] = None
    type_conflict: bool = False

    def __post_init__(self) -> None:
        if self.collisions is None:
            self.collisions = []

    @property
    def has_discrepancy(self) -> bool:
        """True when this audit found ANY drift worth reporting.

        DELIBERATELY UNCHANGED by the directional classification: this is the predicate the published
        `--json`/`--agent` records and the human table have always selected rows with, so narrowing it
        would change WHICH rows a machine consumer receives. What changed is how a selected row is
        CLASSIFIED and STYLED, not whether it appears (IPD `15gog-puf24` E-05).
        """
        return bool(
            self.missing_entirely or self.location_mismatch or self.status_mismatch
        )

    @property
    def is_alarming(self) -> bool:
        """True when this row means SOMETHING IS ACTUALLY WRONG, i.e. earns the red styling."""
        return self.has_discrepancy and self.difference_class in ALARMING_CLASSES


def expected_dir_for_status(status: str) -> str:
    """The directory a record with this recorded ``status`` is expected to sit in.

    Terminal and standing statuses expect their own directory; everything else (draft, to-review,
    reviewed, approved, queued, running, blocked, ...) expects ``pending/``. THE PRE-TERMINAL FALLBACK
    IS WHY A CONSUMER MUST BE LIVENESS-AWARE: a running step's plan is legitimately in ``pending/``
    while its recorded status is ``running``, so the expectation holds only because ``pending/`` is
    the catch-all.
    """
    from agent_workflows.runner_shared import canonical_terminal_status

    st = canonical_terminal_status(status)
    return _TERMINAL_EXPECTED_DIR.get(st, "pending")


def allowed_lifecycle_pairs(
    record_type: Optional[str],
    action: Optional[str],
    run_status: str,
    *,
    initial_status: Optional[str] = None,
    is_explicit_type: bool = True,
) -> List[Tuple[str, str]]:
    """Return the allowed (declared_status, directory) pairs for a step outcome.

    Derived from ``record_placement.target_subdir`` using plural canonical types (51hum-haw53 E-02).
    """
    from agent_workflows import status_set as _status_set
    from agent_workflows.record_placement import target_subdir as _target_subdir
    from agent_workflows.runner_shared import canonical_terminal_status as _canon_status

    canonical_type = (
        _status_set.canonical_type(record_type) if record_type else "plans"
    ) or "plans"
    act = (action or "execute").strip().lower()
    norm_status = _canon_status(run_status)

    if norm_status in _RUN_SUCCESS_STATUSES:
        if canonical_type == "backlog":
            if act == "execute":
                return [("done", _target_subdir("backlog", "done") or "done")]
            # plan (or default)
            return [
                ("graduated", _target_subdir("backlog", "graduated") or "graduated"),
                ("done", _target_subdir("backlog", "done") or "done"),
            ]
        if canonical_type == "specs":
            if act == "plan":
                return [
                    (
                        "implementing",
                        _target_subdir("specs", "implementing") or "implementing",
                    ),
                    (
                        "implemented",
                        _target_subdir("specs", "implemented") or "implemented",
                    ),
                ]
            if act == "review":
                return [
                    ("reviewed", _target_subdir("specs", "reviewed") or "reviewed"),
                    ("approved", _target_subdir("specs", "approved") or "approved"),
                ]
            if act == "execute":
                return [
                    (
                        "implemented",
                        _target_subdir("specs", "implemented") or "implemented",
                    )
                ]
            return [
                (
                    "implementing",
                    _target_subdir("specs", "implementing") or "implementing",
                ),
                (
                    "implemented",
                    _target_subdir("specs", "implemented") or "implemented",
                ),
            ]
        if canonical_type == "plans":
            if act == "review":
                return [("reviewed", "pending"), ("approved", "pending")]
            # execute
            return [
                ("executed", "executed"),
                ("complete", "executed"),
                ("superseded", "superseded"),
                ("not-executed", "not-executed"),
                ("reusable", "reusable"),
            ]
        # Any other type fallback
        d = _target_subdir(canonical_type, "executed") or "pending"
        return [("executed", d)]

    if norm_status == "retired":
        return [("superseded", "superseded"), ("not-executed", "not-executed")]

    if norm_status == "verified-split" and canonical_type == "plans":
        # A verified-split run lands prerequisite plans and dependency updates on main while
        # deliberately leaving the original IPD unfinalized in pending/. Later git-evidenced
        # finalization to executed/ classifies as CLASS_RESOLVED and banner-evidenced
        # retirement classifies as CLASS_RETIRED (never CLASS_REGRESSED) via classify_difference.
        return [
            (s, "pending")
            for s in (
                "approved",
                "auto-approved",
                "reviewed",
                "to-review",
                "draft",
                "queued",
                "running",
            )
        ]

    # Pre-terminal / in-flight / non-terminal outcomes (queued, running, interrupted, fail-gate, failed, etc.)
    init_st = initial_status.strip().lower() if initial_status else None
    if init_st:
        if canonical_type == "plans":
            exp_d = _target_subdir("plans", init_st) or "pending"
            pairs = [(init_st, exp_d)]
            for s in (
                "approved",
                "auto-approved",
                "to-review",
                "draft",
                "reviewed",
                "queued",
                "running",
            ):
                if s != init_st:
                    pairs.append((s, "pending"))
            return pairs
        exp_d = _target_subdir(canonical_type, init_st) or init_st
        return [(init_st, exp_d)]

    if is_explicit_type:
        # Documented fallback for typed entries lacking initial_status
        if canonical_type == "backlog":
            fallback = "open"
            return [(fallback, _target_subdir("backlog", fallback) or fallback)]
        if canonical_type == "specs":
            fallback = "approved" if act == "plan" else "to-review"
            return [(fallback, _target_subdir("specs", fallback) or fallback)]
        if canonical_type == "plans":
            fallback = "approved" if act == "execute" else "to-review"
            pairs = [(fallback, "pending")]
            for s in (
                "approved",
                "auto-approved",
                "to-review",
                "draft",
                "reviewed",
                "queued",
                "running",
            ):
                if s != fallback:
                    pairs.append((s, "pending"))
            return pairs
        return [(norm_status, _target_subdir(canonical_type, norm_status) or "pending")]

    # Legacy untyped queue records (no artifact_type, no initial_status)
    # Plans tolerate pre-terminal statuses in pending
    if canonical_type == "plans":
        return [
            (s, "pending")
            for s in (
                "approved",
                "auto-approved",
                "to-review",
                "draft",
                "reviewed",
                "queued",
                "running",
            )
        ]
    return [(_canon_status(run_status), "pending")]


def run_status_is_nonterminal(status: str) -> bool:
    """Did the run record's ``status`` mean THIS RUN WAS NOT DONE WITH THIS ARTIFACT?

    DERIVED, NOT ENUMERATED, and that is the correction that makes this plan work at all (IPD `15gog-puf24`
    E-03, review PR-201). The forward direction is defined as "the recorded status expected the
    artifact in `pending/`", read straight off :func:`expected_dir_for_status`, rather than as a
    hand-written list of statuses.

    WHY THE ENUMERATED FORM FAILS. Measured at review, the live table carried 508 rows; the
    `integration-blocked` shape the item was filed about was 4 of them, while
    `('reviewed','executed','executed')` was 172 and `('queued','executed','executed')` 153. Both of
    those dominant shapes are the SAME false alarm arriving by a different route: `initialize_run`
    DERIVES a queue entry's status as `reviewed` for anything not `to-review`/`draft`/`approved`/
    `auto-approved`, and `queued` simply means the run never dispatched the item, so a plan that
    executed in a LATER run reads as a discrepancy forever. An enumeration of the three statuses the
    item mentioned would have left 325+ of those rows exactly as red as they are today, i.e. the fix
    would not have achieved its own goal.
    WHY THE DERIVATION CATCHES THEM FOR FREE: neither `reviewed` nor `queued` is in
    ``_TERMINAL_EXPECTED_DIR``, so both map to `pending` and are forward-eligible without being named.

    `tests/test_artifact_audit.py:TestArtifactAuditEngine.test_terminal_states_tolerance_and_counterexample_trichotomy`
    pins this against `runner_shared.TERMINAL_STATES` (shared by both host drivers), in the style of
    `runner_shutdown.KNOWN_ITEM_STATUSES`, so a driver adding a status cannot drift silently.
    """
    return expected_dir_for_status(status) == "pending"


def _disposition_dir(path: Path) -> str:
    """The DISPOSITION directory a record sits in, climbing a monthly shard (`executed/202608/`)."""
    parent = path.parent.name
    if re.fullmatch(r"\d{6}", parent):
        return path.parent.parent.name
    return parent


def _has_retired_banner(path: Path) -> bool:
    """Does this record carry a `RETIRED` banner near the top?

    The banner is the retirement's OWN evidence, and it is what makes `CLASS_RETIRED` an evidenced
    class rather than an inference (see :func:`classify_difference`). Read from a bounded header, in
    the several shapes the corpus actually uses: bare, HTML-commented, blockquoted, or bolded.
    Measured on this repository: 36 of 40 records in `superseded/`/`not-executed/` carry it within the
    first 4096 bytes (the four that do not are the two trees' `README.md` files, which are not
    records, and two plans retired without a banner).
    """
    try:
        with open(path, "rb") as fh:
            header = fh.read(4096).decode("utf-8", errors="ignore")
    except OSError:
        return False
    return bool(_RETIRED_BANNER_RE.search(header))


#: The `RETIRED` banner, in the shapes the live corpus uses (bare, `<!-- -->`, `>`, `**`).
_RETIRED_BANNER_RE = re.compile(r"(?m)^[ \t]*(?:<!--[ \t]*)?(?:>[ \t]*)?\**RETIRED\b")


def classify_difference(
    audit: "ArtifactAudit",
    *,
    evidence: Optional[FinalizeEvidenceIndex] = None,
    ending_head: str = "",
) -> Tuple[str, str, Optional[str]]:
    """Classify one audit BY DIRECTION, on READ evidence. Returns (class, reason, evidence_commit).

    `CLASS_RESOLVED` REQUIRES EVIDENCE, NOT DIRECTION, and this is the entire reason the previous
    attempt at this feature was abandoned on a maintainer ruling (2026-09-05). A row earns `resolved`
    only when BOTH the lifecycle direction is forward AND a `lifecycle(<id6>): finalize` commit is found
    inside the ``ending_head..HEAD`` range. DIRECTION ALONE YIELDS `CLASS_UNKNOWN`, because a legitimate
    finalize and a hand-edited `- Status: executed` plus `git mv` are BYTE-IDENTICAL to this audit
    (it reads a parent directory name and one `- Status:` line, nothing else), so treating direction as
    proof would print a reassuring verdict for exactly the bypass
    `hooks/executed_transition_gate` exists to catch. DO NOT "simplify" the evidence check away.

    `CLASS_RETIRED` IS EVIDENCED DIFFERENTLY ON PURPOSE, and demanding a finalize commit for it would be
    wrong rather than merely strict: RETIREMENT WRITES NO FINALIZE COMMIT. Measured at review, history
    carried 190 `lifecycle(ID): finalize` subjects against exactly ONE `lifecycle(ID): retire`, while 82
    of the 508 rows had their artifact in `superseded/` (74) or `not-executed/` (8). Under a
    finalize-only evidence rule every legitimate retirement would be permanently `unknown`, and under
    the item's original `regressed` rule the six that recorded `complete` would render RED forever. Its
    evidence is instead the artifact's own `RETIRED` banner plus its `- Status:` agreeing with its
    directory.
    """
    if audit.missing_entirely:
        # Includes the id6-COLLISION case, where the lookup refused to pick between several files.
        # Either way there is no artifact to reason about, and a run pointing at nothing is a real
        # finding rather than an unprovable one.
        detail = (
            f"{len(audit.collisions)} records claim this id6"
            if audit.collisions
            else "no artifact found for this step"
        )
        return CLASS_MISSING, detail, None
    if audit.type_conflict:
        return CLASS_UNKNOWN, UNKNOWN_TYPE_CONFLICT, None
    if not audit.has_discrepancy:
        return CLASS_UNCHANGED, "the run record and the artifact agree", None

    # THE DISPOSITION, NOT THE LITERAL PARENT. `audit.actual_dir` is the parent directory NAME, which
    # for an archived plan is its monthly shard (`executed/202608/` -> `202608`); the pre-existing
    # `location_mismatch` compares that raw name and therefore already flags an archived plan. The
    # CLASSIFICATION must not repeat that: a plan archived under `executed/202608/` reached `executed`,
    # so it is classified against the disposition it actually sits in.
    actual = (
        _disposition_dir(Path(audit.actual_path))
        if audit.actual_path is not None
        else (audit.actual_dir or "")
    )
    forward = run_status_is_nonterminal(audit.run_status)

    from agent_workflows import status_set as _status_set

    eff_type = (
        _status_set.canonical_type(audit.artifact_type) if audit.artifact_type else None
    )
    if eff_type is None and audit.actual_path is not None:
        try:
            detected = _status_set.detect_artifact_type(
                Path(audit.actual_path), Path(audit.actual_path).resolve().parents[3]
            )
            eff_type = _status_set.canonical_type(detected)
        except Exception:
            pass
    if eff_type is None:
        eff_type = "plans"

    # UNATTRIBUTABLE ROWS ARE NEVER `regressed` (review PR-202/F-6e). `find_artifact`'s filename tier
    # resolves an id6 that appears in the grammar's id6 FIELD, but a caller may still hand this audit a
    # stem-resolved file, and one live row is a measured mis-resolution (step `43qeb-fip42` resolving to plan
    # `28wun-bip93`, whose SLUG contains `43qeb-fip42`). Calling that `regressed` would make a lookup defect look
    # like lost work, and under the narrowed rule below it would be the ONLY red row. `64bof-puw74` E-03
    # owns the resolver fix; this refuses to slander the row in the meantime.
    if audit.id6 and audit.actual_path is not None:
        found_id6 = _filename_id6(Path(audit.actual_path).name)
        if found_id6 and found_id6 != audit.id6:
            return CLASS_UNKNOWN, UNKNOWN_UNATTRIBUTABLE, None

    if actual in _RETIREMENT_DIRS:
        # A retirement carries its OWN evidence, so it is checked BEFORE the direction gate and does not
        # require a forward run status. THIS IS THE SIX-ROW CASE PR-205 MEASURED: those rows recorded a
        # run status of `complete` against a `superseded/` artifact, which is not forward at all, yet
        # every one was a legitimate banner-carrying retirement. Requiring forwardness here would leave
        # them permanently red (under the item's original `regressed` rule) or permanently `unknown`,
        # which is what this branch's placement prevents. Verified on the fixture corpus: with the
        # direction gate in front of this test, a `('complete','superseded','superseded')` row fell all
        # the way through to `unknown` with a "no lifecycle direction" reason.
        declared = audit.file_status or ""
        banner = audit.actual_path is not None and _has_retired_banner(
            Path(audit.actual_path)
        )
        if banner and declared == actual:
            return (
                CLASS_RETIRED,
                f"retired into {actual}/ with a RETIRED banner and an agreeing - Status:",
                None,
            )
        # A retirement directory WITHOUT that evidence is not something this audit can vouch for.
        missing_bits = []
        if not banner:
            missing_bits.append("no RETIRED banner")
        if declared != actual:
            missing_bits.append(
                f"- Status: {declared or '(none)'} does not match {actual}/"
            )
        return (
            CLASS_UNKNOWN,
            f"in {actual}/ but the retirement is unevidenced ({'; '.join(missing_bits)})",
            None,
        )

    if forward:
        declared = audit.file_status or ""
        if (
            eff_type == "backlog"
            and actual in ("graduated", "done")
            and declared == actual
        ):
            if evidence is None:
                return CLASS_UNKNOWN, UNKNOWN_NOT_CLASSIFIED, None
            commit, why = evidence.transition_after(
                audit.id6, ending_head, target_status=("graduated", "done")
            )
            if not commit:
                commit, _ = evidence.finalize_after(audit.id6, ending_head)
            if commit:
                return (
                    CLASS_RESOLVED,
                    f"transitioned after the run ended (commit {commit[:12]})",
                    commit,
                )
            return CLASS_UNKNOWN, why or UNKNOWN_NO_EVIDENCE, None

        if eff_type == "specs":
            act = (audit.action or "execute").strip().lower()
            if (
                act == "plan"
                and actual in ("implementing", "implemented")
                and declared == actual
            ):
                if evidence is None:
                    return CLASS_UNKNOWN, UNKNOWN_NOT_CLASSIFIED, None
                commit, why = evidence.transition_after(
                    audit.id6,
                    ending_head,
                    target_status=("implementing", "implemented"),
                )
                if not commit:
                    commit, _ = evidence.finalize_after(audit.id6, ending_head)
                if commit:
                    return (
                        CLASS_RESOLVED,
                        f"transitioned after the run ended (commit {commit[:12]})",
                        commit,
                    )
                return CLASS_UNKNOWN, why or UNKNOWN_NO_EVIDENCE, None
            if (
                act == "review"
                and actual in ("reviewed", "approved")
                and declared == actual
            ):
                if evidence is None:
                    return CLASS_UNKNOWN, UNKNOWN_NOT_CLASSIFIED, None
                commit, why = evidence.transition_after(
                    audit.id6, ending_head, target_status=("reviewed", "approved")
                )
                if not commit:
                    commit, _ = evidence.finalize_after(audit.id6, ending_head)
                if commit:
                    return (
                        CLASS_RESOLVED,
                        f"transitioned after the run ended (commit {commit[:12]})",
                        commit,
                    )
                return CLASS_UNKNOWN, why or UNKNOWN_NO_EVIDENCE, None

        if eff_type == "plans" and actual == "executed":
            # THE ONE CLASS THAT NEEDS READ GIT EVIDENCE, TIME-BOUND to after this run ended.
            if evidence is None:
                return CLASS_UNKNOWN, UNKNOWN_NOT_CLASSIFIED, None
            commit, why = evidence.finalize_after(audit.id6, ending_head)
            if commit:
                return (
                    CLASS_RESOLVED,
                    f"finalized after the run ended (commit {commit[:12]})",
                    commit,
                )
            return CLASS_UNKNOWN, why, None

    if audit.run_status in _RUN_SUCCESS_STATUSES:
        declared = audit.file_status or ""
        if eff_type == "backlog":
            if (
                actual not in ("graduated", "done")
                or declared not in ("graduated", "done")
                or actual != declared
            ):
                return (
                    CLASS_REGRESSED,
                    f"the run recorded {audit.run_status} ({audit.action or 'plan'}) but the artifact is in {actual or '(nowhere)'}/",
                    None,
                )
        elif eff_type == "specs":
            act = (audit.action or "execute").strip().lower()
            if act == "plan" and (
                actual not in ("implementing", "implemented")
                or declared not in ("implementing", "implemented")
                or actual != declared
            ):
                return (
                    CLASS_REGRESSED,
                    f"the run recorded {audit.run_status} (plan) but the artifact is in {actual or '(nowhere)'}/",
                    None,
                )
            elif act == "review" and (
                actual not in ("reviewed", "approved")
                or declared not in ("reviewed", "approved")
                or actual != declared
            ):
                return (
                    CLASS_REGRESSED,
                    f"the run recorded {audit.run_status} (review) but the artifact is in {actual or '(nowhere)'}/",
                    None,
                )
            elif act == "execute" and (
                actual != "implemented" or declared != "implemented"
            ):
                return (
                    CLASS_REGRESSED,
                    f"the run recorded {audit.run_status} (execute) but the artifact is in {actual or '(nowhere)'}/",
                    None,
                )
        else:
            if actual not in ("executed", *_RETIREMENT_DIRS):
                # BACKWARDS: the run recorded a SUCCESS and the artifact is in neither `executed/` nor a
                # retirement directory. Evidence the finalize did not stick, which is what the red is FOR.
                # NARROWER THAN THE ITEM'S RULE deliberately: a retirement is excluded above, and an
                # unattributable row was excluded further up.
                return (
                    CLASS_REGRESSED,
                    f"the run recorded {audit.run_status} but the artifact is in {actual or '(nowhere)'}/",
                    None,
                )

    if forward and actual == "reusable":
        # `reusable/` is a STANDING disposition, not an execution outcome, and no lifecycle commit
        # marks entry into it. Unprovable rather than wrong.
        return CLASS_UNKNOWN, f"in the standing {actual}/ disposition", None

    # Everything else is a difference with no lifecycle DIRECTION to read: most often a `- Status:`
    # disagreement inside the SAME directory, where nothing moved at all.
    return CLASS_UNKNOWN, UNKNOWN_NO_DIRECTION, None


def _filename_id6(name: str) -> Optional[str]:
    """The id6 field of a clustered artifact filename, or None when the name does not parse.

    Deliberately NOT a substring test. A bare substring would also match a review record, which
    carries its SUBJECT's id6 in its filename by convention; parsing the grammar's id6 FIELD cannot.
    """
    m = _naming.parse_clustered(name)
    if not m:
        return None
    try:
        return m.groupdict().get("id6")
    except (AttributeError, IndexError):
        return None


@dataclass
class ArtifactIndex:
    """One traversal's worth of lookup facts: every record path, and the id6 maps built from them.

    * ``paths``           - every record file found, in type-precedence order.
    * ``by_declared_id``  - id6 -> paths whose front matter DECLARES that ``- Id:`` (exact).
    * ``by_filename_id``  - id6 -> paths whose CLUSTERED FILENAME carries that id6 field.

    A map value with more than one path is a COLLISION, which the caller reports rather than
    resolving arbitrarily.
    """

    paths: List[Path]
    by_declared_id: dict
    by_filename_id: dict


# SQLITE-BACKED INDEX WITH COLLISION PRESERVATION (spec `45xew-rij49` 4.5, IPD `30nom-zax64`;
# replaces the deleted in-process LRU removed by IPD `79juq-xes15`). When a repository has a
# SQLite metadata cache (`.aw/state/index.db`) or an active `artifact_meta.scan_once()` session
# over a `meta/` tree and no traversal override (`_INCLUDE_IGNORED_DIRS` / `_MAX_DEPTH`) is set,
# `build_index` reads indexed record types from the path-keyed `files` table via
# `artifact_meta.query_record_files` (`files.declared_id6`). Keying on `files.path` preserves
# multi-file `id6` collisions that `artifacts` (`id6 TEXT PRIMARY KEY`) cannot represent, and
# `artifact_meta` owns incremental freshness so additions, deletions, moves, and in-place `- Id:`
# edits are reflected on the next call. Excluded or non-indexed trees (`comms`, `other`,
# `prompts/untracked`, and unknown or non-indexed types such as `reviews`) are supplemented via
# `selectors`, and uninitialized repositories or cache/schema errors fall back cleanly to
# `_build_index_from_walk`. A caller that audits many rows in one command (the run viewer) builds
# the index ONCE and passes it as `artifact_index=`.
#
# ONLY PATH FACTS ARE HELD IN AN `ArtifactIndex`: a record's `- Status:` is always read fresh in
# `audit_artifact`. A caller-held `ArtifactIndex` can still go stale; `find_artifact` verifies
# tier-one identity claims against disk at the point of use and re-derives via
# `_build_index_impl(..., force_refresh=True)` when one fails, forcing a fresh disk check even
# inside an active `artifact_meta.scan_once()` scope.


def _read_declared_id_for_path(p: Path) -> Optional[str]:
    """Read declared ``- Id:`` via selectors, stat-cached inside an active status_read_session."""
    session = _STATUS_READ_SESSION.get()
    if session is not None:
        try:
            st = p.stat()
        except OSError:
            return None
        key = (str(p), st.st_mtime_ns, st.st_size)
        if key in session.claimed_id_cache:
            return session.claimed_id_cache[key]
        header = _sel._read_header(p)
        did = _sel._read_id(header) if header else None
        session.claimed_id_cache[key] = did
        return did
    header = _sel._read_header(p)
    return _sel._read_id(header) if header else None


def _build_index_from_walk(
    repo_root: Path, *, record_types: Sequence[str] = TYPE_PRECEDENCE
) -> ArtifactIndex:
    """Build an :class:`ArtifactIndex` by walking ``record_types`` through ``selectors``."""
    repo_root = Path(repo_root)
    paths: List[Path] = []
    by_declared: dict = {}
    by_filename: dict = {}
    seen: set = set()
    for rt in record_types:
        try:
            candidates = sorted(_sel._iter_paths(repo_root, rt), key=str)
        except Exception:
            continue
        for p in candidates:
            k = str(p)
            if k in seen:
                continue
            seen.add(k)
            paths.append(p)
            fid = _filename_id6(p.name)
            if fid:
                by_filename.setdefault(fid, []).append(p)
            did = _read_declared_id_for_path(p)
            if did:
                by_declared.setdefault(did, []).append(p)

    return ArtifactIndex(
        paths=paths, by_declared_id=by_declared, by_filename_id=by_filename
    )


def _build_index_impl(
    repo_root: Path,
    *,
    record_types: Sequence[str] = TYPE_PRECEDENCE,
    force_refresh: bool = False,
) -> ArtifactIndex:
    """Build an :class:`ArtifactIndex`, using ``artifact_meta.query_record_files`` when eligible."""
    repo_root = Path(repo_root)
    if _sel._INCLUDE_IGNORED_DIRS or _sel._MAX_DEPTH is not None:
        return _build_index_from_walk(repo_root, record_types=record_types)

    indexed_types = [rt for rt in record_types if rt in _sel._META_TYPE_FOR_RECORD]
    if not indexed_types:
        return _build_index_from_walk(repo_root, record_types=record_types)

    try:
        from agent_workflows import artifact_meta as _am

        ctx, records_root, state_root = _am._resolve_ctx_and_roots(
            _am.legacy_context(repo_root)
        )
        conns_map = _am._SCAN_ONCE_CONNS.get()
        has_index_db = (state_root / "index.db").exists()
        has_scan_once_cache = False
        if conns_map is not None:
            cache_key = _am._scan_root_key(records_root, state_root)
            has_scan_once_cache = (
                records_root / "meta"
            ).is_dir() or cache_key in conns_map
        if not has_index_db and not has_scan_once_cache:
            return _build_index_from_walk(repo_root, record_types=record_types)

        scan_repo = _am._scan_repo_root(ctx, records_root)
        with _am.ephemeral_if_uninitialized():
            entries = _am.query_record_files(
                project_context=ctx,
                file_roles=("artifact", "walkthrough"),
                force_freshness=force_refresh,
            )
        records_root_res = records_root.resolve()
        scan_repo_res = scan_repo.resolve() if scan_repo is not None else None
    except Exception:
        return _build_index_from_walk(repo_root, record_types=record_types)

    sep = os.sep
    ordered_indexed = list(dict.fromkeys(indexed_types))
    dir_specs_by_rt: Dict[str, List[Tuple[Path, str, str]]] = {}
    for rt in ordered_indexed:
        specs: List[Tuple[Path, str, str]] = []
        try:
            rdirs = _sel.record_dirs(repo_root, rt)
        except Exception:
            rdirs = []
        for d in rdirs:
            try:
                d_res_str = os.path.normpath(str(d.resolve()))
            except OSError:
                continue
            d_pfx = d_res_str if d_res_str.endswith(sep) else d_res_str + sep
            d_disp_s = str(d)
            d_disp_pfx = d_disp_s if d_disp_s.endswith(sep) else d_disp_s + sep
            specs.append((d, d_pfx, d_disp_pfx))
        dir_specs_by_rt[rt] = specs

    buckets: Dict[str, List[Tuple[str, Path, Optional[str]]]] = {
        rt: [] for rt in ordered_indexed
    }
    rt_dir_specs: List[Tuple[str, str, str]] = [
        (rt, d_pfx, d_disp_pfx)
        for rt in ordered_indexed
        for (_d, d_pfx, d_disp_pfx) in dir_specs_by_rt.get(rt, ())
    ]
    rec_res_s = os.path.normpath(str(records_root_res))
    rec_res_pfx = rec_res_s if rec_res_s.endswith(sep) else rec_res_s + sep
    skip_names = _sel._SKIP_NAMES
    for entry in entries:
        ep = entry.path
        if (
            ep
            and not ep.startswith(("@repo/", "/"))
            and "\\" not in ep
            and "//" not in ep
            and ".." not in ep.split("/")
        ):
            res_str = rec_res_pfx + (ep.replace("/", sep) if sep != "/" else ep)
        else:
            try:
                res_p = _am.source_path(ep, records_root_res, scan_repo_res)
            except Exception:
                continue
            res_str = os.path.normpath(str(res_p))
        for rt, d_pfx, d_disp_pfx in rt_dir_specs:
            if res_str.startswith(d_pfx):
                rel_tail = res_str[len(d_pfx) :]
                base_name = rel_tail.rsplit(sep, 1)[-1]
                if base_name not in skip_names:
                    disp_str = d_disp_pfx + rel_tail
                    buckets[rt].append((disp_str, Path(disp_str), entry.declared_id6))
                break

    # Supplement prompts/untracked/ when present because artifact_meta._FRESHNESS_EXCLUDED_DIRS
    # intentionally keeps untracked/ out of index.db.
    if "prompts" in buckets:
        seen_untracked: Set[str] = set()
        for d_disp, _d_pfx, _d_disp_pfx in dir_specs_by_rt.get("prompts", ()):
            untracked_dir = d_disp / "untracked"
            if not untracked_dir.is_dir():
                continue
            try:
                for p in _sel._iter_md(untracked_dir):
                    if p.name in skip_names:
                        continue
                    try:
                        rp = str(p.resolve())
                    except OSError:
                        rp = str(p)
                    if rp in seen_untracked:
                        continue
                    seen_untracked.add(rp)
                    did = _read_declared_id_for_path(p)
                    buckets["prompts"].append((str(p), p, did))
            except Exception:
                continue

    paths: List[Path] = []
    by_declared: dict = {}
    by_filename: dict = {}
    seen: set = set()
    for rt in record_types:
        if rt in buckets:
            for k, p, did in sorted(buckets[rt], key=lambda item: item[0]):
                if k in seen:
                    continue
                seen.add(k)
                paths.append(p)
                fid = _filename_id6(p.name)
                if fid:
                    by_filename.setdefault(fid, []).append(p)
                if did:
                    by_declared.setdefault(did, []).append(p)
        else:
            try:
                candidates = sorted(_sel._iter_paths(repo_root, rt), key=str)
            except Exception:
                continue
            for p in candidates:
                k = str(p)
                if k in seen:
                    continue
                seen.add(k)
                paths.append(p)
                fid = _filename_id6(p.name)
                if fid:
                    by_filename.setdefault(fid, []).append(p)
                did = _read_declared_id_for_path(p)
                if did:
                    by_declared.setdefault(did, []).append(p)

    return ArtifactIndex(
        paths=paths, by_declared_id=by_declared, by_filename_id=by_filename
    )


def build_index(
    repo_root: Path, *, record_types: Sequence[str] = TYPE_PRECEDENCE
) -> ArtifactIndex:
    """Enumerate every record of ``record_types`` ONCE and build both id6 maps.

    When a SQLite metadata cache is eligible and no traversal override is active, reads indexed
    record types from ``artifact_meta.query_record_files`` (preserving multi-file ``declared_id6``
    collisions) and supplements excluded or non-indexed trees (``comms``, ``other``,
    ``prompts/untracked``, and unknown or non-indexed types such as ``reviews``) through
    ``selectors``. Falls back to ``_build_index_from_walk`` for bare/uninitialized repositories,
    traversal overrides, or cache/schema errors, preserving exact ``Path`` prefix parity with
    ``selectors._iter_paths``.
    """
    return _build_index_impl(repo_root, record_types=record_types)


def find_artifact(
    repo_root: Path,
    id6: str,
    stem: str = "",
    *,
    record_types: Sequence[str] = TYPE_PRECEDENCE,
    artifact_index: Optional[ArtifactIndex] = None,
    _verify_tier_one: bool = True,
) -> ArtifactLookup:
    """Locate the artifact declaring ``id6`` (or named by ``stem``), through ``selectors``.

    TWO TIERS, IN THIS ORDER, and both are needed. TIER ONE asks ``selectors.resolve`` for an EXACT
    declared ``- Id:`` match, restricted to ``MATCH_ID6`` so no other selector kind can win; a
    multi-file result is returned as a COLLISION rather than resolved. TIER TWO falls back to the
    clustered filename's id6 FIELD, because ``selectors`` reads only a bounded 4096-byte header and
    measured on this repository 268 of 1202 records declare their ``- Id:`` below that cap, so an
    exact-only lookup would report those as missing. ``stem`` is matched on the filename as a last
    resort, preserving the extracted behavior for a caller that knows a stem but no id6.

    Never raises for a missing tree or an unreadable file; an absent artifact is a verdict, not an
    error. ``selectors`` is CONSUMED here and never modified.
    """
    repo_root = Path(repo_root)
    if not id6 and not stem:
        return ArtifactLookup()

    index = (
        artifact_index
        if artifact_index is not None
        else build_index(repo_root, record_types=record_types)
    )

    # TIER ONE: exact declared `- Id:`. Hits are accumulated ACROSS types, so a cross-type id6
    # collision is reported rather than masked by the type ordering.
    if id6:
        exact = index.by_declared_id.get(id6, ())
        if exact:
            if _verify_tier_one:
                # Verify that every claimed path still declares the queried id6, reading through the
                # same selectors._read_header and selectors._read_id reader build_index used.
                # Both single hits and collision lists are verified.
                def _claims_id6(p: Path) -> bool:
                    return _read_declared_id_for_path(p) == id6

                if not all(_claims_id6(p) for p in exact):
                    # Re-derive once from a fresh index. When the caller passed artifact_index=,
                    # the caller owns that object's lifetime; we deliberately do NOT mutate the
                    # caller's ArtifactIndex, leaving it untouched while answering this query
                    # from the rebuilt index.
                    fresh = _build_index_impl(
                        repo_root, record_types=record_types, force_refresh=True
                    )
                    return find_artifact(
                        repo_root,
                        id6,
                        stem,
                        record_types=record_types,
                        artifact_index=fresh,
                        _verify_tier_one=False,
                    )

            if len(exact) == 1:
                return ArtifactLookup(path=exact[0], kind="id6")
            if len(exact) > 1:
                return ArtifactLookup(
                    path=None, collisions=sorted(exact, key=str), kind="id6"
                )

        # TIER TWO: the clustered filename's id6 FIELD (never a bare substring), which the bounded
        # header read makes necessary; see the module docstring's 268-of-1202 measurement.
        by_name = index.by_filename_id.get(id6, ())
        if len(by_name) == 1:
            return ArtifactLookup(path=by_name[0], kind="filename-id6")
        if len(by_name) > 1:
            return ArtifactLookup(
                path=None, collisions=sorted(by_name, key=str), kind="filename-id6"
            )

    # TIER THREE: the stem as a filename substring, the extracted behavior's last resort, kept for a
    # caller that knows a stem but no id6.
    if stem:
        by_stem = [p for p in index.paths if stem in p.name]
        if by_stem:
            return ArtifactLookup(path=sorted(by_stem, key=str)[0], kind="stem")
    return ArtifactLookup()


def _is_plan_path(path: Path) -> bool:
    """Return True when ``path`` identifies a plan record by facet or directory tree."""
    if path.name.endswith(".ipd.md"):
        return True
    try:
        parts = path.resolve().parts
    except OSError:
        parts = path.parts
    for i in range(len(parts) - 1):
        if parts[i : i + 3] == (".aw", "records", "plans"):
            return True
        if parts[i : i + 2] == (".agents", "plans"):
            return True
    return False


def _infer_repo_root_for_path(path: Path) -> Optional[Path]:
    """Infer the repository root owning ``path`` if it lies under a records tree."""
    try:
        p_res = path.resolve()
    except OSError:
        return None
    for cand in p_res.parents:
        cparts = cand.parts
        if len(cparts) >= 2 and cparts[-2:] == (".aw", "records"):
            return cand.parents[1]
        if cparts and cparts[-1] == ".agents":
            return cand.parent
    try:
        from agent_workflows import project_context as _proj_ctx

        return _proj_ctx.record_owner_root(p_res)
    except Exception:
        return None


@dataclass
class _StatusReadSession:
    """Per-command bulk artifact_meta snapshot + declared-status memoization."""

    repo_root_res: Path
    records_root: Path
    records_root_res: Optional[Path]
    scan_repo: Optional[Path]
    legacy_root_res: Optional[Path]
    meta_by_path: Optional[Dict[str, Any]]
    status_cache: Dict[Tuple[str, str], Optional[str]] = field(default_factory=dict)
    claimed_id_cache: Dict[Tuple[str, int, int], Optional[str]] = field(
        default_factory=dict
    )


_STATUS_READ_SESSION: ContextVar[Optional[_StatusReadSession]] = ContextVar(
    "_STATUS_READ_SESSION", default=None
)


@contextlib.contextmanager
def status_read_session(repo_root: Path) -> Iterator[None]:
    """Pre-load ``artifact_meta`` rows ONCE for a batch audit (e.g. ``aw runs``).

    Avoids re-running ``legacy_context`` + per-path SQLite queries across thousands of
    steps while keeping the cache strictly scoped to one command invocation.
    """
    from agent_workflows import artifact_meta as _am

    root = Path(repo_root)
    session: Optional[_StatusReadSession] = None
    try:
        root_res = root.resolve()
        ctx = _am.legacy_context(root)
        records_root = Path(ctx.logical_roots["records"])
        records_root_res = records_root.resolve() if records_root.is_dir() else None
        scan_repo = _am._scan_repo_root(ctx, records_root)
        legacy_dir = (scan_repo / ".agents") if scan_repo is not None else None
        legacy_root_res = (
            legacy_dir.resolve()
            if (legacy_dir is not None and legacy_dir.is_dir())
            else None
        )
        state_root = Path(ctx.logical_roots["state"])
        meta_by_path: Optional[Dict[str, Any]] = None
        if (
            (state_root / "index.db").exists()
            or (records_root / "meta").is_dir()
            or _am._SCAN_ONCE_CONNS.get() is not None
        ):
            with _am.ephemeral_if_uninitialized():
                res = _am.query(project_context=ctx)
            meta_by_path = {st.path: st for st in res.rows if getattr(st, "path", None)}
        session = _StatusReadSession(
            repo_root_res=root_res,
            records_root=records_root,
            records_root_res=records_root_res,
            scan_repo=scan_repo,
            legacy_root_res=legacy_root_res,
            meta_by_path=meta_by_path,
        )
    except Exception:
        session = None

    token = _STATUS_READ_SESSION.set(session)
    try:
        yield
    finally:
        _STATUS_READ_SESSION.reset(token)


def _cached_state_for_path(
    path: Path, *, repo_root: Optional[Path] = None
) -> Optional[Any]:
    """Return the cached ``artifact_meta.State`` for ``path``, or ``None`` if outside/unindexed."""
    from agent_workflows import artifact_meta as _am

    session = _STATUS_READ_SESSION.get()
    if session is not None and session.meta_by_path is not None:
        try:
            if repo_root is None or Path(repo_root).resolve() == session.repo_root_res:
                p_res = path.resolve()
                in_records = (
                    session.records_root_res is not None
                    and p_res.is_relative_to(session.records_root_res)
                )
                in_legacy = (
                    session.legacy_root_res is not None
                    and p_res.is_relative_to(session.legacy_root_res)
                )
                if not (in_records or in_legacy):
                    return None
                stored_p = _am.stored_path(
                    p_res, session.records_root, session.scan_repo
                )
                return session.meta_by_path.get(stored_p)
        except Exception:
            pass

    root = Path(repo_root) if repo_root is not None else _infer_repo_root_for_path(path)
    if root is None:
        return None
    try:
        p_res = path.resolve()
        ctx = _am.legacy_context(root)
        records_root = Path(ctx.logical_roots["records"])
        scan_repo = _am._scan_repo_root(ctx, records_root)
        in_records = records_root.is_dir() and p_res.is_relative_to(
            records_root.resolve()
        )
        in_legacy = (
            scan_repo is not None
            and (scan_repo / ".agents").is_dir()
            and p_res.is_relative_to((scan_repo / ".agents").resolve())
        )
        if not (in_records or in_legacy):
            return None
        state_root = Path(ctx.logical_roots["state"])
        if (
            not (state_root / "index.db").exists()
            and not (records_root / "meta").is_dir()
            and _am._SCAN_ONCE_CONNS.get() is None
        ):
            # Without a persistent index.db, log-format meta/ tree, or active scan_once() session,
            # querying under ephemeral_if_uninitialized() parses every record in the repo into a
            # throwaway :memory: DB on each call. Fall back to single-file artifact_meta.read_text.
            return None
        stored_p = _am.stored_path(p_res, records_root, scan_repo)
        with _am.ephemeral_if_uninitialized():
            res = _am.query(path=stored_p, project_context=ctx)
        for st in res.rows:
            if st.path == stored_p:
                return st
    except Exception:
        return None
    return None


def _status_from_state(st: Any, *, is_plan: bool) -> Optional[str]:
    """Extract declared status from an ``artifact_meta.State`` under decision D-1.

    PLAN records return the canonical normalized status (``plans.normalize_status`` of the first
    token, preserving single-token unrecognized statuses such as ``complete``). Non-plan records
    return their raw single-token status, or ``None`` for multi-word values.
    """
    raw = getattr(st, "legacy_raw_status", None)
    if raw is None or not str(raw).strip():
        raw = getattr(st, "status", None)
    if not raw or not str(raw).strip():
        return None
    toks = str(raw).strip().split()
    if not toks:
        return None
    if is_plan:
        from agent_workflows import plans as _plans

        norm = _plans.normalize_status(toks[0])
        if norm != _plans.LEGACY_GROUP:
            return norm
        return toks[0] if len(toks) == 1 else norm
    return toks[0] if len(toks) == 1 else None


def read_declared_status(
    path: Path,
    *,
    repo_root: Optional[Path] = None,
    record_type: Optional[str] = None,
) -> Optional[str]:
    """The record's declared ``- Status:`` value via ``artifact_meta``, or None when absent/unreadable.

    Applies decision D-1: PLAN records return the canonical normalized status (so multi-word
    executed plans normalize to ``executed``), while every other record type keeps its strict
    raw single-token status (multi-word yields ``None``).
    """
    from agent_workflows import artifact_meta as _am

    p = Path(path)
    session = _STATUS_READ_SESSION.get()
    cache_key: Optional[Tuple[str, str]] = None
    if session is not None:
        cache_key = (str(p), (record_type or "").strip().lower())
        if cache_key in session.status_cache:
            return session.status_cache[cache_key]

    result: Optional[str]
    st = _cached_state_for_path(p, repo_root=repo_root)
    if st is not None:
        if record_type is not None:
            is_plan = record_type.strip().lower() in ("ipd", "plan", "plans")
        else:
            is_plan = getattr(st, "type", None) == "ipd"
        result = _status_from_state(st, is_plan=is_plan)
    else:
        try:
            txt = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            result = None
        else:
            st = _am.read_text(txt)
            if record_type is not None:
                is_plan = record_type.strip().lower() in ("ipd", "plan", "plans")
            else:
                is_plan = _is_plan_path(p)
            result = _status_from_state(st, is_plan=is_plan)

    if session is not None and cache_key is not None:
        session.status_cache[cache_key] = result
    return result


def audit_artifact(
    repo_root: Path,
    id6: str,
    stem: str = "",
    *,
    status: str = "",
    configured_file: str = "",
    is_live: bool = False,
    record_types: Sequence[str] = TYPE_PRECEDENCE,
    evidence: Optional[FinalizeEvidenceIndex] = None,
    ending_head: str = "",
    artifact_type: Optional[str] = None,
    action: Optional[str] = None,
    initial_status: Optional[str] = None,
    artifact_index: Optional[ArtifactIndex] = None,
) -> ArtifactAudit:
    """THE audit predicate: is the artifact for ``id6`` where ``status`` says it should be?

    Takes PRIMITIVE FACTS rather than a run-viewer ``StepSummary`` (IPD `64bof-puw74` OQ-01): a step is a
    run-viewer concept carrying run-specific fields, and a doctor-side consumer has no steps and
    would have to fabricate one. Keeping the signature primitive is what makes the dependency
    one-directional; this module must never import `run_viewer`.

    ``configured_file`` short-circuits the search when the caller already knows the path and it
    exists. ``is_live`` is recorded, never derived, and never suppresses a verdict here: the CONSUMER
    decides what to do with an in-flight artifact, and the run viewer's choice (render it, tagged
    ``[in flight]``) differs from the doctor rule's (do not report it at all).

    ``evidence`` and ``ending_head`` add the DIRECTIONAL CLASSIFICATION (IPD `15gog-puf24`): the caller
    builds the evidence index ONCE for the whole table (:func:`build_finalize_evidence_index`) and
    passes each row's own run-attempt ``ending_head`` as the time bound. Both are OPTIONAL and their
    absence is safe by construction: a caller that omits them gets `CLASS_UNKNOWN` with a reason saying
    so, never a `CLASS_UNCHANGED` or `CLASS_RESOLVED` it did not earn.
    """
    stem = stem or id6
    from agent_workflows import status_set as _status_set
    from agent_workflows.record_placement import target_subdir as _target_subdir
    from agent_workflows.runner_shared import canonical_terminal_status

    recorded = canonical_terminal_status(status)

    is_explicit_type = artifact_type is not None
    canonical_queue_type = (
        _status_set.canonical_type(artifact_type) if artifact_type else None
    )
    effective_type = canonical_queue_type or "plans"
    act = (action or "execute").strip().lower()

    if act == "dispatch":
        return _classified(
            ArtifactAudit(
                id6=id6,
                stem=stem,
                run_status=recorded,
                missing_entirely=False,
                location_mismatch=False,
                status_mismatch=False,
                is_live=is_live,
                artifact_type=artifact_type,
                action=action,
                initial_status=initial_status,
                expected_status=recorded,
                type_conflict=False,
            ),
            evidence=evidence,
            ending_head=ending_head,
        )

    search_types = record_types
    if canonical_queue_type and canonical_queue_type in TYPE_PRECEDENCE:
        search_types = (
            canonical_queue_type,
            *(t for t in record_types if t != canonical_queue_type),
        )

    actual_file: Optional[Path] = None
    collisions: List[Path] = []
    if configured_file and (Path(repo_root) / configured_file).is_file():
        actual_file = Path(repo_root) / configured_file
    else:
        lookup = find_artifact(
            repo_root,
            id6,
            stem,
            record_types=search_types,
            artifact_index=artifact_index,
        )
        actual_file = lookup.path
        collisions = list(lookup.collisions)

    type_conflict = False
    if actual_file is not None:
        try:
            detected = _status_set.detect_artifact_type(actual_file, Path(repo_root))
            canonical_detected = (
                _status_set.canonical_type(detected) if detected else None
            )
        except Exception:
            canonical_detected = None

        if is_explicit_type:
            # Explicit queue type is authoritative (OQ-01)
            if canonical_detected and canonical_detected != canonical_queue_type:
                type_conflict = True
        else:
            if canonical_detected:
                effective_type = canonical_detected

    allowed_pairs = allowed_lifecycle_pairs(
        effective_type,
        act,
        recorded,
        initial_status=initial_status,
        is_explicit_type=is_explicit_type,
    )
    primary_expected_status, primary_expected_dir = (
        allowed_pairs[0] if allowed_pairs else (recorded, "pending")
    )
    expected_status = primary_expected_status
    expected_dir = primary_expected_dir

    if actual_file is None:
        return _classified(
            ArtifactAudit(
                id6=id6,
                stem=stem,
                run_status=recorded,
                missing_entirely=True,
                expected_dir=expected_dir,
                is_live=is_live,
                collisions=collisions,
                artifact_type=artifact_type,
                action=action,
                initial_status=initial_status,
                expected_status=expected_status,
                type_conflict=type_conflict,
            ),
            evidence=evidence,
            ending_head=ending_head,
        )

    actual_dir = actual_file.parent.name
    actual_disposition = _disposition_dir(actual_file)
    file_status = read_declared_status(actual_file, repo_root=repo_root)

    # A run status of `retired` (runner_shared.RETIRED_STATUS) names the CLASS of disposition, not
    # which retired directory: the plan's own declared status says whether it is `superseded` or
    # `not-executed`, so the expectation is resolved from the file rather than guessed.
    if recorded == "retired":
        expected_dir = (
            file_status if file_status in _RETIREMENT_DIRS else min(_RETIREMENT_DIRS)
        )
        if actual_disposition in _RETIREMENT_DIRS:
            expected_dir = actual_disposition
        expected_status = expected_dir

    matching_pair = None
    if not type_conflict:
        for st_cand, dir_cand in allowed_pairs:
            if file_status == st_cand and actual_disposition == dir_cand:
                matching_pair = (st_cand, dir_cand)
                break

    if matching_pair is not None:
        expected_status = matching_pair[0]
        expected_dir = (
            actual_dir if actual_dir == matching_pair[1] else matching_pair[1]
        )
        location_mismatch = False
        status_mismatch = False
    else:
        if type_conflict:
            location_mismatch = True
            status_mismatch = True
        else:
            loc_match = any(p[1] == actual_disposition for p in allowed_pairs)
            st_match = (
                any(p[0] == file_status for p in allowed_pairs)
                if file_status is not None
                else False
            )
            if loc_match and st_match:
                exp_d_for_file = _target_subdir(effective_type, file_status or "")
                location_mismatch = exp_d_for_file != actual_disposition
                status_mismatch = True
            else:
                location_mismatch = not loc_match
                status_mismatch = not st_match

    return _classified(
        ArtifactAudit(
            id6=id6,
            stem=stem,
            run_status=recorded,
            missing_entirely=False,
            location_mismatch=location_mismatch,
            status_mismatch=status_mismatch,
            actual_dir=actual_dir,
            expected_dir=expected_dir,
            file_status=file_status,
            actual_path=actual_file,
            is_live=is_live,
            collisions=collisions,
            artifact_type=artifact_type,
            action=action,
            initial_status=initial_status,
            expected_status=expected_status,
            type_conflict=type_conflict,
        ),
        evidence=evidence,
        ending_head=ending_head,
    )


def _classified(
    audit: ArtifactAudit,
    *,
    evidence: Optional[FinalizeEvidenceIndex],
    ending_head: str,
) -> ArtifactAudit:
    """Fill ``difference_class``/``class_reason``/``evidence_commit`` on a freshly built audit.

    One place, so no construction site can forget and leave the default `CLASS_UNKNOWN` on a row it
    could have classified.
    """
    cls, reason, commit = classify_difference(
        audit, evidence=evidence, ending_head=ending_head
    )
    audit.difference_class = cls
    audit.class_reason = reason
    audit.evidence_commit = commit
    audit.evidence_range_from = ending_head or None
    return audit


def audit_tracked_artifact(repo_root: Path, path: Path) -> Optional[ArtifactAudit]:
    """The TRACKED-ONLY audit a fail-safe sweeper may run: does a record's OWN declared status agree
    with the directory it sits in?

    THIS IS THE CANNOT-BE-LIVE ROUTE, and the restriction is the whole point (IPD `64bof-puw74` E-04
    route (b)). The run-shaped :func:`audit_artifact` compares a RUN's recorded step status against
    the tree, which requires reading ``.aw/records/runs/`` - gitignored, box-local state that
    `doctor.py` reads nowhere. Coupling a tracked-record sweeper to untracked state is the objection
    OQ-03 accepts as decisive against `aw check`, and it applies to `aw doctor` for the same reason:
    the rule would report nothing in a fresh clone or a lane worktree. So the doctor consumer asks
    only what a TRACKED file can answer by itself.

    Returns None (never a finding) in every case where the question cannot be answered safely:

    * the record declares no single-token ``- Status:`` (nothing to compare);
    * the record already sits where its declared status expects it;
    * the record sits in a directory this audit has no expectation about;
    * the record's declared status is PRE-TERMINAL. Such a record may be mid-flight (a running
      execution's plan legitimately carries ``approved`` in ``pending/``), and liveness cannot be
      read from tracked state at all. This is the fail-safe direction
      ``check_engine._receipt_is_live`` establishes: undeterminable means skip.
    * THE RECORD IS STILL IN ``pending/``, even with a terminal declared status. That is the shape of
      a plan CAUGHT MID-FINALIZE - ``ipd_lifecycle.finalize`` writes the status and moves the file,
      and a sweep that runs between the two would report a transaction in progress as drift. It is
      also precisely the direction the shipped ``IPD-M105`` already covers, so skipping it here costs
      no coverage and avoids duplicating a working rule.

    A finding is returned ONLY for the unambiguous, complementary case: a record sitting in a
    TERMINAL directory while its own declared status names a DIFFERENT terminal (or standing)
    disposition. That cannot describe work in progress, because a live execution has not reached a
    terminal status yet and a finalize moves a file only once. THIS IS EXACTLY THE ``IPD-M105`` BLIND
    SPOT, which is what the doctor rule adds rather than duplicates: measured 2026-09-13,
    ``ipd_lint.lint_file`` on a plan in ``executed/`` declaring ``- Status: superseded`` returns
    disposition ``legacy/not evaluated`` with ZERO diagnostics (the whole terminal tree is exempt),
    while the same file in ``pending/`` declaring ``- Status: executed`` does yield ``IPD-M105``.
    """
    path = Path(path)
    declared = read_declared_status(path, repo_root=repo_root)
    if not declared:
        return None
    expected = expected_dir_for_status(declared)
    actual_dir = path.parent.name
    # A shard directory (`executed/202608/`) is named for the month, so climb to the disposition.
    if re.fullmatch(r"\d{6}", actual_dir):
        actual_dir = path.parent.parent.name
    if actual_dir == expected:
        return None
    # FAIL SAFE: only a TERMINAL/standing declared status licenses a finding. A pre-terminal record
    # in an unexpected directory may be mid-flight, and liveness cannot be read from tracked state.
    if expected == "pending":
        return None
    # FAIL SAFE: a record still in `pending/` may be mid-finalize, and `IPD-M105` owns that direction.
    if actual_dir == "pending":
        return None
    # Only judge a record that actually lives in a terminal/standing disposition tree.
    if actual_dir not in set(_TERMINAL_EXPECTED_DIR.values()):
        return None
    # THIS ROUTE DELIBERATELY CARRIES NO DIRECTIONAL CLASS (IPD `15gog-puf24`). Direction is a comparison
    # between a RUN RECORD's recorded status and the tree, and this route reads no run record at all
    # (that coupling is exactly what E-04 route (b) refuses). So the class stays the honest
    # `CLASS_UNKNOWN` with a reason naming the limitation, rather than a class computed from a status
    # that is the record's OWN and therefore cannot disagree with itself directionally. `aw doctor`
    # renders these as advisory findings and does not read the class.
    return ArtifactAudit(
        difference_class=CLASS_UNKNOWN,
        class_reason=UNKNOWN_TRACKED_ONLY,
        id6=_filename_id6(path.name) or "",
        stem=path.name,
        run_status=declared,
        missing_entirely=False,
        location_mismatch=True,
        status_mismatch=False,
        actual_dir=actual_dir,
        expected_dir=expected,
        file_status=declared,
        actual_path=path,
        is_live=False,
    )
