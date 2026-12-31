"""Single-IPD execution lifecycle: the fail-closed `aw ipd begin` execution-start receipt.

IPD ipdgates Order 03 (`44xay-vis40`). Before an approved IPD's execution begins, there must be a durable,
independently-inspectable proof that the plan passed the `pre-execution` gate at a known base HEAD,
with its requirements and `Scope-Paths` FROZEN. `aw ipd begin <plan> --actor <agent/model>` produces
that proof: a LOCAL, gitignored receipt under ``.aw/state/ipd-lifecycle/<id6>.receipt.json``.

Fail-closed contract (the whole point): ANY failure mode - a non-conforming `pre-execution` lint
(exit 1) or an unrunnable lint (exit 2), a dirty/ambiguous baseline, a missing/empty ``--actor``, an
unresolvable/duplicate plan selector, or an interrupted write - MUST leave NO valid receipt and
therefore NO execution authority. The receipt is written ATOMICALLY (temp file + ``os.replace``) so an
interrupted write can never leave a partial/valid receipt, and it is RESUMABLE (re-reading returns the
same receipt deterministically).

Receipt binding (OQ-01 resolved): {plan Id, plan content digest, frozen requirement/scope digest,
base HEAD, actor/model, timestamp, frozen ``Scope-Paths``}. LIFETIME (OQ-01, human-resolved): the
receipt PERSISTS across unrelated intervening commits (HEAD movement does NOT invalidate it, so a
concurrent multi-agent workflow on disjoint file sets never needs a needless re-``begin``); it is
invalidated only by (a) a change to the plan's own content digest, or (b) an intervening commit that
touched a path INSIDE this plan's ``Scope-Paths``. This module records the base HEAD + frozen
``Scope-Paths`` that make (b)'s path-overlap collision check possible; ENFORCING that check is Order 04
(`aw ipd finalize`), not here.

Scope fence (Order 03): this module produces ONLY the begin receipt. It does NOT finalize, transition,
or remove any bypass; it does not mutate the plan or any tracked file.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import (
    Any,
    Callable,
    Collection,
    Dict,
    FrozenSet,
    Iterable,
    List,
    Mapping,
    NamedTuple,
    Optional,
    Sequence,
    Set,
    Tuple,
)

from agent_workflows import contention_wait
from agent_workflows.artifact_core import (
    repo_relative_posix,
    replacement_mode,
)

# --------------------------------------------------------------------------------------
# Execution ROLE (wtiso-03 `49tov-xit60` E-04). 87xez-fut48 Section 2 "Receipt ownership does not mean agent
# tool compliance" + Section 3 `AW-LIFECYCLE-ROLE-001`.
#
# The runner owns begin/finalize for a managed lane. Receipt OWNERSHIP alone does not stop an in-lane
# agent from running `aw ipd begin`/`aw ipd finalize` itself, which forks a SECOND receipt and a second
# lifecycle transaction the driver cannot see; the in-lane receipt copy then hides the split. So a
# process that identifies as a managed WORKER refuses these two verbs outright and says what to do
# instead.
#
# HONEST LIMIT: this is an environment SELECTOR, i.e. the operational-default guidance layer, not a
# hardened boundary. A same-user worker with shell access can unset the variable. Per GUIDING_PRINCIPLES
# P15, this check guards against an honest mistake (a managed worker accidentally running lifecycle
# transitions and forking a second receipt), not a malicious agent.
# --------------------------------------------------------------------------------------

# The env selector the runner exports into a managed worker's child environment.
EXECUTION_ROLE_ENV = "AW_EXECUTION_ROLE"
ROLE_WORKER = "worker"

LIFECYCLE_ROLE_ERROR = (
    "AW-LIFECYCLE-ROLE-001: the runner owns begin/finalize for managed lanes; a worker-role "
    "process must not run them"
)

ROLLUP_REFUSED_WORKER_ROLE = "worker-role"
ROLLUP_REFUSED_PLAN_HELD = "plan-held-by-live-run"


def runner_owns_lifecycle_notice(
    driver_owns_transition: bool, run_id: Optional[str] = None
) -> str:
    """The turn-start ADVERTISEMENT of the rule :data:`LIFECYCLE_ROLE_ERROR` enforces at turn end.

    roleadv-01 (`36res-fev61`) E-02/E-03, from backlog `81xuy-wey73`. Returns the prompt block when the DRIVER
    owns the lifecycle transition, and the delegated transition instructions when it does not (lifegate
    13sej-kiz72 E-10 / PR-104). ONE definition, so every prompt surface on every host renders byte-identical
    text and no host can drift from the other on an AUTHORITY rule.

    WHY IT IS ADVERTISED AT ALL, since the rule was already enforced. `_refuse_worker_role_verb`
    states the rule correctly but only at the END of a turn, in the agent's face, after the work is
    done; the prompt that OPENED the turn said nothing about who owns the transition and its only
    mention of finalize presupposed the agent performed it. Measured cost: plan `79boq-raf31` completed
    every `E-*` and `V-*` item with evidence and then spent its terminal output reasoning at length
    about a refusal that is the expected path. Enforcement and advertisement are not alternatives;
    enforcing an unadvertised rule bills a whole agent turn to teach it.

    WHY IT IS CONDITIONAL, which is the load-bearing half. `--no-self-finalize` is a shipped run
    option whose own help text says "the agent must move the plan itself", and under it the runner
    never calls `driver_begin`/`driver_finalize`. An UNCONDITIONAL statement would therefore tell the
    one agent that MUST transition its own plan not to, leaving the plan in `pending/` transitioned by
    nobody: strictly worse than the wasted turn this fixes. The caller passes the run's OWN frozen
    `options.self_finalize` (default True, matching the shipped default), never an environment probe:
    at prompt-build time `os.environ` is the DRIVER's environment, not the child's, and
    `lane_root is not None` answers "am I isolated", which is a different question (a non-isolated
    turn under `--no-isolate-worktree` still gets a driver finalize).

    WHAT IT DELIBERATELY DOES NOT SAY: that the driver WILL transition the plan. Ownership is not
    outcome. A driver finalize additionally requires the integration gate to be earned, which under
    the default `--validate=false` needs a passing driver-run suite; measured over 47 runs whose
    outcomes mention this token, 22 items never reached `executed`. So this states OWNERSHIP and the
    agent's own terminal OBLIGATION, and promises nothing about the result.

    Pure and ASCII-only: the prompts that embed it were asserted pure ASCII by
    `tests/test_reporting_contract.py::DriverPromptTests::test_prompts_are_pure_ascii`
    (removed in `19313eed`; the property is now asserted behaviorally by
    `tests/test_driver_prompt_ascii.py`).
    """
    if not driver_owns_transition:
        run_flag = f" --run-id {run_id}" if run_id else " --run-id <run-id>"
        return (
            "## Who performs the lifecycle transition\n"
            "\n"
            "This run delegates the lifecycle transition to you (--no-self-finalize). You must run\n"
            "`aw ipd begin` and `aw ipd finalize` yourself.\n"
            f"Because this run holds the plan in its queue, pass{run_flag} to both `aw ipd begin`\n"
            "and `aw ipd finalize` to identify your execution with this run.\n"
        )
    return (
        "## Who performs the lifecycle transition\n"
        "\n"
        "The runner performs `aw ipd begin` and `aw ipd finalize` for this run. Do NOT run them\n"
        "yourself: a worker-role process is refused with `AW-LIFECYCLE-ROLE-001`, because a second\n"
        "receipt and a second lifecycle transaction the driver cannot see would fork the plan's\n"
        "authority. Your terminal obligation is to write the outcome file named above and stop.\n"
    )


def worker_role_active(env: "Mapping[str, str]") -> bool:
    """True iff ``env`` marks this process as a MANAGED WORKER lane (``AW_EXECUTION_ROLE=worker``).

    Pure: reads the passed mapping only, never ``os.environ`` directly, so the predicate is testable
    without mutating global process state. Any other value (absent, empty, ``coordinator``) is NOT a
    worker, so a normal human/agent invocation outside a managed lane is unaffected.
    """
    return str(env.get(EXECUTION_ROLE_ENV) or "").strip() == ROLE_WORKER


def _resolve_plan_records_roots(
    plan_path: Path, *, repo_root: Optional[Path] = None
) -> Tuple[List[Path], Optional[Path]]:
    """Return ordered candidate records roots and inferred owner repo root for ``plan_path``."""
    from agent_workflows import project_context as _pc

    candidates: List[Path] = []
    seen: Set[Path] = set()

    def _add(p: Optional[Path]) -> None:
        if p is None:
            return
        try:
            res = p.resolve()
        except OSError:
            res = p
        if res not in seen:
            seen.add(res)
            candidates.append(res)

    try:
        resolved = plan_path.resolve()
    except OSError:
        resolved = plan_path

    for parent in resolved.parents:
        if parent.name == "plans":
            _add(parent.parent)
            break

    owner: Optional[Path] = repo_root.resolve() if repo_root is not None else None
    if owner is None and candidates:
        rr = candidates[0]
        if rr.name == "records" and rr.parent.name == ".aw":
            owner = rr.parent.parent
        elif rr.name == ".agents":
            owner = rr.parent
        else:
            for anc in [rr] + list(rr.parents):
                if (
                    (anc / ".aw").is_dir()
                    or (anc / ".agents").is_dir()
                    or (anc / ".git").exists()
                ):
                    owner = anc
                    break
            if owner is None:
                owner = rr

    if owner is not None:
        try:
            _add(_pc.project_records_dir(owner))
        except Exception:
            pass
        _add(owner / ".aw" / "records")
        legacy_agents = owner / ".agents"
        if legacy_agents.is_dir():
            _add(legacy_agents)

    return candidates, owner


def _records_context(records_root: Path, owner: Optional[Path]) -> Any:
    """Build a lightweight project context pointing ``records`` at ``records_root``."""
    from agent_workflows import artifact_meta as _meta

    rr = records_root.resolve()
    repo = owner.resolve() if owner is not None else rr
    base_ctx = _meta.legacy_context(repo)
    return type(
        "LegacyContext",
        (),
        {
            "logical_roots": {
                "records": str(rr),
                "state": base_ctx.logical_roots["state"],
            },
            "repo_root": repo,
        },
    )()


def _resolve_plan_state(
    plan_path: Path,
    text: str,
    *,
    repo_root: Optional[Path] = None,
) -> Optional[Any]:
    """Resolve optional companion ``artifact_meta.State`` for ``plan_path`` if a log exists.

    Reads ``id6`` via ``artifact_meta.read_mirror_id6(text)`` and loads ``meta/<id6>.jsonl``
    inside ``artifact_meta.ephemeral_if_uninitialized()``. Lets ``MetadataSchemaError``
    propagate untouched; returns ``None`` for unlogged legacy text or an unreadable log.
    """
    from agent_workflows import artifact_core as _core
    from agent_workflows import artifact_meta as _meta

    id6 = _meta.read_mirror_id6(text)
    if not id6 or not _core.is_valid_artifact_id(id6):
        return None
    candidates, owner = _resolve_plan_records_roots(plan_path, repo_root=repo_root)
    for rr in candidates:
        log_path = rr / "meta" / f"{id6}.jsonl"
        if log_path.is_file():
            ctx = _records_context(rr, owner)
            try:
                with _meta.ephemeral_if_uninitialized():
                    return _meta.read(id6, project_context=ctx)
            except ValueError:
                return None
    return None


def _companion_meta_log_path(plans_dir: Path, plan_id: str) -> Optional[Path]:
    """Return ``<records_root>/meta/<plan_id>.jsonl`` if present beside ``plans_dir``."""
    if not plan_id:
        return None
    cand = plans_dir.parent / "meta" / f"{plan_id}.jsonl"
    return cand if cand.is_file() else None


def _companion_meta_log_rel(
    base_root: Path, plans_dir: Path, plan_id: str
) -> Optional[str]:
    """Return the POSIX path of ``meta/<plan_id>.jsonl`` relative to ``base_root``, or ``None``."""
    cand = _companion_meta_log_path(plans_dir, plan_id)
    if cand is None or not _is_subpath(cand, base_root):
        return None
    return cand.resolve().relative_to(base_root.resolve()).as_posix()


def _extract_plan_id(
    plan_path: Path,
    *,
    repo_root: Optional[Path] = None,
) -> Optional[str]:
    """Extract the - Id: id6 from an IPD plan path, or fallback to filename parse."""
    if plan_path.is_file():
        from agent_workflows.migrations.chain import MetadataSchemaError

        try:
            from agent_workflows import ipd_lint as _lint

            text = plan_path.read_text(encoding="utf-8")
            state = _resolve_plan_state(plan_path, text, repo_root=repo_root)
            doc = _lint.parse(text, state=state, path=plan_path)
            pid = (doc.meta_fields.get("Id") or "").strip()
            if pid:
                return pid
        except MetadataSchemaError:
            raise
        except Exception:
            pass
    from agent_workflows import artifact_naming as _naming

    parts = _naming.identity_parts(plan_path.name)
    return parts[3] if parts else None


def _format_plan_holder_refusal(verb_label: str, plan_id: str, res: Any) -> str:
    """Deterministic refusal message for a plan held by a live run or with undeterminable status."""
    from agent_workflows import runner_shared as _rs

    if res.verdict == _rs.PLAN_HOLDER_HELD:
        held_run = res.run_id or "unknown"
        return (
            f"refused: {verb_label}: plan '{plan_id}' is held by live run '{held_run}'. "
            f"To proceed, either wait for run '{held_run}' to finish, stop it with "
            f"'aw oc run stop {held_run}' or 'aw agy run stop {held_run}', "
            f"or override with --take-over '<reason>'."
        )
    if res.verdict == _rs.PLAN_HOLDER_UNDETERMINABLE:
        if res.reason_code == "foreign-machine":
            foreign_host = res.host or "unknown"
            held_run = res.run_id or "unknown"
            return (
                f"refused: {verb_label}: plan '{plan_id}' holder status is undeterminable because run '{held_run}' was created on foreign machine '{foreign_host}'. "
                f"To proceed, either wait for run '{held_run}' on machine '{foreign_host}', stop it with "
                f"'aw oc run stop {held_run}' or 'aw agy run stop {held_run}', "
                f"or override with --take-over '<reason>'."
            )
        held_run_part = f" for run '{res.run_id}'" if res.run_id else ""
        return (
            f"refused: {verb_label}: plan '{plan_id}' holder status is undeterminable{held_run_part}: {res.reason}. "
            f"To proceed, resolve the condition, stop any conflicting run with "
            f"'aw oc run stop <run-id>' or 'aw agy run stop <run-id>', "
            f"or override with --take-over '<reason>'."
        )
    return f"refused: {verb_label}: plan '{plan_id}' holder check failed: {res.reason}"


def _refuse_worker_role_verb(verb: str) -> int:
    """Emit the deterministic ``AW-LIFECYCLE-ROLE-001`` refusal for a driver-only lifecycle verb.

    Writes the corrective error to STDERR (the diagnostic channel, so a caller parsing stdout for
    structured output is unaffected) and returns :data:`EXIT_CANNOT_RUN`. Called BEFORE any selector
    resolution, gate, receipt write, or plan mutation, so a refused invocation has NO side effect
    whatsoever - that is the point: a forked worker receipt is exactly what this prevents.

    THE EXPECTED-PATH FRAMING (roleadv-01 `36res-fev61` E-05) exists because this is a NON-ERROR path for a
    managed lane that READS as a hard failure: stderr plus a nonzero exit. An agent that hits it after
    doing everything right has historically spent its terminal output explaining a refusal that was
    simply the normal handoff (measured: plan `79boq-raf31` reported `substantially-complete` with a long
    `incomplete_requirements` entry, every word correct and none of it necessary).

    IT SAYS OBLIGATION DISCHARGED, NEVER OUTCOME GUARANTEED, and the distinction is deliberate. This
    function runs in the AGENT's process, which cannot see the run's options, and a driver finalize
    needs more than ownership: the integration gate must be earned, which under the default
    `--validate=false` requires a passing driver-run suite. Measured over 47 runs whose outcomes
    mention this token, 22 items never reached `executed`. So "you have nothing further to do" is true
    (the agent genuinely may not act), while "the driver will now transition the plan" would be a
    promise broken in roughly a fifth of real cases, and an agent that believed it would claim success
    it did not earn.

    THE CHANNEL AND THE EXIT CODE ARE UNCHANGED AND LOAD-BEARING. A "this is fine" message on exit 0
    would be a real regression: the verb genuinely did not do what was asked, and a scripted
    `aw ipd finalize` inside a lane must fail rather than appear to succeed.
    """
    import sys as _sys

    print(
        f"{LIFECYCLE_ROLE_ERROR} (refused: aw ipd {verb}). "
        "The runner performs begin/finalize for this lane; report your result instead "
        "(write the outcome file the prompt names) and let the driver transition the plan. "
        "THIS IS THE EXPECTED PATH FOR A MANAGED LANE, not a failure of your work: once your "
        "outcome file is written your obligation is discharged and NO FURTHER ACTION is required "
        "from you here.",
        file=_sys.stderr,
    )
    return EXIT_CANNOT_RUN


# Receipt schema version (bump on an incompatible receipt-shape change).
#
# v2 (wtiso-03 `49tov-xit60` E-02): adds ``frozen_region_digest``, which REPLACES ``plan_content_digest``
# as the receipt's validity key (see :func:`frozen_region_digest` and backlog `91dud-zak19`).
# ``plan_content_digest`` is still WRITTEN, so the shape is additive and every existing reader keeps
# working; a v1 receipt that predates the field falls back to the old whole-file rule in
# :func:`receipt_is_current`, so an old receipt is never spuriously accepted.
#
# v3 (65cew-woy62 `69sar-dic27` E-02): adds an additive, OPTIONAL ``lane`` block (``branch``, ``lane_id``,
# ``base_commit``, ``disposition``, ``recorded_at``) recorded by :func:`record_allocated_lane`.
# The change is additive and the ``lane`` block is optional; its absence is a legal and expected shape
# taking the unchanged fallback path. Note the counter-precedent: ``record_scope_reasons`` (commit
# ``f3e833039``, 2026-10-01) added the additive ``scope_justifications``/``scope_justifications_audit``
# keys without a schema version bump, so local practice is not uniform. ``check_engine.check_scope_drift``
# now also reads ``scope_justifications`` via :func:`scope_reasons_from_receipt` to omit already-justified
# paths while leaving ``RECEIPT_SCHEMA_VERSION`` at 3 because the key is already additive and optional.
# The distinguishing reason for the v3 bump was the one v2 also had: a checked-in reader
# (:func:`check_engine._plan_execution_tree` via :func:`check_engine.check_scope_drift`) selected a
# different code path on the ``lane`` field's presence, exactly as :func:`receipt_is_current` does on
# ``frozen_region_digest``. No reader branches on ``schema_version`` itself today, so the
# bump is documentation and changes no behavior. Note the most common post-change shape: after this bump
# ``begin`` stamps every new receipt with ``schema_version: 3``, but only an isolated self-finalize
# execution ever gains a ``lane`` block, so a v3 receipt without ``lane`` (a non-isolated run, a refused
# update, or the window between begin and allocation) is ordinary and takes the fallback.
RECEIPT_SCHEMA_VERSION = 3

# Exit-code convention shared with `aw ipd lint` (0 ok / 1 findings / 2 cannot-run).
EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_CANNOT_RUN = 2

_RECEIPT_SUBDIR = ("state", "ipd-lifecycle")

# --------------------------------------------------------------------------------------
# Finalize transaction journal + lock (Order 72vir-voh28). Reuses the repository's canonical
# crash-safe pattern from layout_migration.MigrationManager: an exclusive writer lock + an
# atomically-checkpointed transaction journal under the gitignored .aw/state/runtime/ tree, with
# idempotent resume/rollback driven by the persisted phase (never volatile in-memory snapshots).
# --------------------------------------------------------------------------------------

FINALIZE_JOURNAL_SCHEMA_VERSION = 1

# Journal phases (a monotonic-ish enum; ``unknown-outcome`` is a fail-closed terminal-ambiguous
# state). BEFORE the lifecycle commit everything is recoverable to the pre-finalize state; AFTER a
# commit the transaction is either ``committed-incomplete`` (resumable, no history rewrite) or
# ``complete``.
PHASE_PREPARED = "prepared"  # journal written, no mutation yet
PHASE_MUTATING = (
    "mutating"  # plan bytes/status/move/index being written (working-tree only)
)
PHASE_READY_TO_COMMIT = (
    "ready-to-commit"  # all pre-commit mutations staged; about to commit
)
PHASE_COMMITTED_INCOMPLETE = (
    "committed-incomplete"  # lifecycle commit exists; post-lint pending
)
PHASE_UNKNOWN_OUTCOME = (
    "unknown-outcome"  # ambiguous/corrupt evidence; fail closed, never success
)
PHASE_COMPLETE = "complete"  # post-transition passed; receipt + journal finalized

_PRE_COMMIT_PHASES = frozenset((PHASE_PREPARED, PHASE_MUTATING, PHASE_READY_TO_COMMIT))


class TransactionLockError(RuntimeError):
    """Raised when the finalize writer lock is held by another live process."""


class _InjectedFault(RuntimeError):
    """Test-only fault injected at a named finalize checkpoint to exercise rollback/recovery."""


class _CommitRefused(RuntimeError):
    """The lifecycle commit itself was REJECTED (a hook said no), as distinct from an internal error.

    Carried as its own type so the transaction can hand a hook rejection to the SAME observed-state
    classification a git failure has always taken (which diagnoses a concurrent-writer cause and fails
    closed), instead of collapsing it into the generic "mutation failed" branch and losing that
    diagnosis.
    """


# Memoized checkout -> control-root resolutions (E-07). Keyed on the RESOLVED ``start`` path, so two
# different start paths that resolve differently can never share an entry; the value is the resolved
# control root. Only a POSITIVE resolution (git answered and a main worktree was established) is
# cached, deliberately:
#
# * a FALLBACK must stay recomputable, because it can mean "this directory is not a git checkout YET"
#   (a test that later runs `git init` in it) or "the git spawn transiently failed" (E-06's EAGAIN
#   path). Caching either would turn a momentary condition into a permanent wrong answer.
# * a positive resolution is stable for the life of a checkout, which is what makes it safe to keep.
#
# HONEST LIMIT: a cached entry is stale if the very same absolute path stops being that checkout (a
# temp dir removed and recreated at an identical name, which is what a per-case real-worktree test
# fixture effectively does). Such tests must call :func:`clear_checkout_control_root_cache` in
# ``setUp``; the cache is process-local, so nothing persists past the process.
_CONTROL_ROOT_CACHE: Dict[str, Path] = {}

# Bound the cache so a long test session that builds thousands of throwaway checkouts cannot grow it
# without limit. A real process sees a handful of checkouts, so the cap is never reached in practice
# and a plain clear-on-overflow is adequate (no LRU bookkeeping for a cache this small).
_CONTROL_ROOT_CACHE_MAX = 256

# Memoize _aw_state_is_gitignored(anchor) per resolved anchor so hot paths (checkup, aw work leases,
# suite-baseline lookups) do not repeatedly spawn `git check-ignore` on the same checkout.
_AW_STATE_GITIGNORED_CACHE: Dict[str, bool] = {}
_AW_STATE_GITIGNORED_CACHE_MAX = 256

_AW_STATE_IGNORE_POSITIVE = frozenset({"/state/", "state/", "/state", "state", "*"})
_AW_STATE_IGNORE_NEGATION = frozenset({"!/state", "!/state/", "!state", "!state/"})


def clear_checkout_control_root_cache() -> None:
    """Drop every memoized checkout->control-root and state-gitignore entry.

    Call this from a test fixture that creates a FRESH checkout or ``git worktree`` per case, so a
    new tree at a previously-seen path cannot read the earlier tree's cached answer. Production code
    should not need it: a checkout's control root does not move while the process runs.
    """
    _CONTROL_ROOT_CACHE.clear()
    _AW_STATE_GITIGNORED_CACHE.clear()


def checkout_git_common_dir(start: Path) -> Optional[Path]:
    """The checkout's shared git common directory (backlog ``99qor-tur53`` / spec ``50wuq-buw14`` R6.1).

    Returns the checkout's ABSOLUTE git common directory (``Path``), or ``None`` when:
    * ``start`` is not a directory
    * git cannot be spawned (``OSError``)
    * git exits nonzero (not inside a git repository)
    * git output is empty

    Every linked worktree of a checkout shares one common dir, whose ``HEAD`` is the main worktree's
    HEAD. Unlike :func:`checkout_control_root`, this primitive answers for ANY layout whose common dir
    exists (normal checkout, ``git init --separate-git-dir``, submodule, and bare repository with linked
    worktrees), without enforcing that the common dir be named ``.git`` or that its parent be a directory.
    """
    base = Path(start)
    if not base.is_dir():
        return None
    try:
        rc, out, _err = _git(
            base, ["rev-parse", "--path-format=absolute", "--git-common-dir"]
        )
    except OSError:
        # git is absent or the OS refused to spawn it.
        return None
    if rc != 0:
        return None
    raw = (out or "").strip()
    if not raw:
        return None
    common_dir = Path(raw)
    if not common_dir.is_absolute():
        common_dir = (base / common_dir).resolve()
    if not common_dir.is_dir():
        return None
    return common_dir


checkout_common_dir = checkout_git_common_dir


def clean_delta_control_root(start: Path | str) -> Optional[Path]:
    """Return the project control root under AW_HOME if start is in a clean-delta checkout, else None.

    Single predicate-accessor for clean-delta checkouts (IPD 62ses-suh21, PR-005).
    Resolves the main worktree exactly as checkout_control_root does (common dir named .git -> its parent)
    and returns clean_delta_project_dir(main), or None for a non-clean-delta checkout, a non-git dir,
    a bare repo, or any OSError/ValueError/RuntimeError (TOTAL).
    """
    try:
        base = Path(start)
        if not base.is_dir():
            return None
        try:
            key = str(base.resolve())
        except OSError:
            key = ""
        if key:
            cached = _CONTROL_ROOT_CACHE.get(key)
            if cached is not None:
                if cached.name != ".aw":
                    return cached
                return None
        common_dir = checkout_git_common_dir(base)
        if (
            common_dir is not None
            and common_dir.name == ".git"
            and common_dir.parent.is_dir()
        ):
            from agent_workflows.project_context import clean_delta_project_dir

            main_root = common_dir.parent
            cd_dir = clean_delta_project_dir(main_root)
            if key:
                if len(_CONTROL_ROOT_CACHE) >= _CONTROL_ROOT_CACHE_MAX:
                    _CONTROL_ROOT_CACHE.clear()
                _CONTROL_ROOT_CACHE[key] = (
                    cd_dir if cd_dir is not None else main_root / ".aw"
                )
            return cd_dir
        return None
    except (OSError, ValueError, RuntimeError):
        return None


def checkout_control_root(start: Path) -> Path:
    """The checkout's ONE control root for any path inside it (backlog ``25gej-zok13``, IPD ``62ses-suh21``).

    Control state (begin receipts, the finalize writer lock, finalize transaction journals) belongs
    to the CHECKOUT, not to whichever worktree happens to be the caller's cwd. This function is the
    single place that decides where that root lives, so a linked ``git worktree`` (a driver "lane")
    and the main tree resolve to the SAME location.

    The control root is the ``.aw``-equivalent root of the checkout, which is ``<main>/.aw`` for every
    mode except clean-delta, where it is the project's home directory ``<AW_HOME>/projects/<project_id>``
    (cite 34mag-kig60 OQ-04, resolved 2026-10-15, and IPD 62ses-suh21).

    Behavior, and the honest limits of it:

    * INSIDE a Git checkout -> ``<AW_HOME>/projects/<project_id>`` for clean-delta repositories, or the
      MAIN worktree's ``.aw`` derived from :func:`checkout_git_common_dir` for all other modes. That
      collapse IS the fix.
    * NOT in a Git checkout, or a bare/exotic ``GIT_DIR`` where no main worktree can be established
      -> ``start/.aw`` unchanged. There is no checkout identity to collapse to, hence no fork to
      fix, and this keeps temp-directory callers (much of the test suite) byte-compatible.
    * GIT COULD NOT EVEN BE SPAWNED (git absent, or the OS refused a fork) -> ``start/.aw``, the same
      fallback the nonzero-returncode branch takes. This function must be TOTAL: its callers
      (:func:`receipt_dir`, :func:`finalize_lock_path`, :func:`finalize_journal_path`) were PURE path
      composition before ``25gej-zok13`` and are called from loops and from error-message formatting, so a
      raise here would surface in places that cannot handle it. The case that matters most is
      :func:`release_finalize_lock`, which runs from a ``finally:`` during finalize: a raise there
      both LEAKS the writer lock and REPLACES the real in-flight exception with a confusing git
      error. Only ``OSError`` is caught (it covers ``FileNotFoundError`` for a missing git and
      ``BlockingIOError``/EAGAIN for a fork failure), so a genuine programming error still surfaces.
      An exception from the clean-delta lookup falls back to ``<main>/.aw`` and is NOT cached.

    Nothing is invented and no worktree path is hashed: the fallback is "use exactly what you were
    given", which cannot fork because only one tree is involved.

    The resolution is MEMOIZED (see :data:`_CONTROL_ROOT_CACHE`), so a repeated lookup does not spawn
    a git subprocess; only a positive resolution is cached, and
    :func:`clear_checkout_control_root_cache` drops the memo.
    """
    base = Path(start)
    if not base.is_dir():
        return base / ".aw"
    try:
        key = str(base.resolve())
    except OSError:
        # A path that cannot be resolved is simply not cacheable; fall through uncached rather than
        # fail a path accessor.
        key = ""
    if key:
        cached = _CONTROL_ROOT_CACHE.get(key)
        if cached is not None:
            return cached
    common_dir = checkout_git_common_dir(base)
    # For a normal (non-bare) checkout the common dir is `<main>/.git`, so the main worktree is its
    # parent. Anything else (bare repo, GIT_DIR override) has no product worktree to anchor on, so
    # fall back rather than guess a location.
    if (
        common_dir is not None
        and common_dir.name == ".git"
        and common_dir.parent.is_dir()
    ):
        main_root = common_dir.parent
        try:
            from agent_workflows.project_context import clean_delta_project_dir

            clean_dir = clean_delta_project_dir(main_root)
        except Exception:
            # An exception from the clean-delta lookup falls back to <main>/.aw and is NOT cached.
            return main_root / ".aw"

        resolved = clean_dir if clean_dir is not None else main_root / ".aw"
        if key:
            if len(_CONTROL_ROOT_CACHE) >= _CONTROL_ROOT_CACHE_MAX:
                _CONTROL_ROOT_CACHE.clear()
            _CONTROL_ROOT_CACHE[key] = resolved
        return resolved
    return base / ".aw"


def _aw_state_is_gitignored(anchor: Path) -> bool:
    """Return True if ``.aw/state/`` is gitignored under ``anchor``.

    Inspects ``anchor / ".aw" / ".gitignore"`` directly first to avoid spawning a subprocess on the
    common case, then falls back to ``git check-ignore -q -- .aw/state/`` when ``anchor / ".git"``
    exists so root ``.gitignore``, ``.git/info/exclude``, nested ``.aw/.gitignore`` patterns, and
    global ignore rules are honored. Probes the ``.aw/state/`` directory itself (trailing slash) so
    a subtree-only rule such as ``/.aw/state/checkup/`` does not count as protecting the entire
    runtime state tree. Memoized per resolved ``anchor`` and cleared by
    :func:`clear_checkout_control_root_cache`. Total: catches ``OSError`` and returns ``False``.
    """
    try:
        try:
            key = str(anchor.resolve())
        except OSError:
            key = ""
        if key:
            cached = _AW_STATE_GITIGNORED_CACHE.get(key)
            if cached is not None:
                return cached

        result = False
        aw_gitignore = anchor / ".aw" / ".gitignore"
        if aw_gitignore.is_file():
            raw_lines = aw_gitignore.read_text(
                encoding="utf-8", errors="replace"
            ).splitlines()
            has_positive = False
            has_negation = False
            for raw in raw_lines:
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                if line in _AW_STATE_IGNORE_POSITIVE:
                    has_positive = True
                elif line in _AW_STATE_IGNORE_NEGATION:
                    has_negation = True
            if has_positive and not has_negation:
                result = True

        if not result and (anchor / ".git").exists():
            rc, _out, _err = _git(anchor, ["check-ignore", "-q", "--", ".aw/state/"])
            result = rc == 0

        if key:
            if len(_AW_STATE_GITIGNORED_CACHE) >= _AW_STATE_GITIGNORED_CACHE_MAX:
                _AW_STATE_GITIGNORED_CACHE.clear()
            _AW_STATE_GITIGNORED_CACHE[key] = result
        return result
    except OSError:
        return False


def home_state_project_root(repo_root: Path | str) -> Optional[Path]:
    """Return ``<AW_HOME>/projects/<project_id>`` when runtime state must route to AW_HOME.

    Routes runtime control state under ``AW_HOME`` when any of three conditions holds
    (IPD 10guy-tug80, backlog 49rug-seh68):
    1. The repository is a clean-delta checkout (:func:`clean_delta_control_root` is not ``None``).
    2. The primary checkout has a legacy ``.agents/`` layout without a canonical ``.aw/`` layout.
    3. The primary checkout explicitly configures ``records_backend == "home"`` (from
       ``project_durable_config`` or ``machine_local_binding``) and ``.aw/state/`` is not
       gitignored.

    Returns ``None`` for all other repositories and for non-existent paths. Total: catches
    ``OSError``, ``ValueError``, ``RuntimeError``, and ``ProjectContextError``.
    """
    root = Path(repo_root)
    cd_root = clean_delta_control_root(root)
    if cd_root is not None:
        return cd_root
    if not root.is_dir():
        return None
    from agent_workflows import project_context
    from agent_workflows.project_schema import PrecedenceLevel, RecordsBackend

    try:
        anchor = project_context.checkout_main_root(root) or root
        has_aw_layout = project_context._is_project_marker(anchor / ".aw")
        has_legacy_agents = project_context._is_project_marker(
            anchor / ".agents", legacy=True
        )
        if not has_aw_layout and has_legacy_agents:
            ctx = project_context.resolve_project_context(target_repo=str(anchor))
            return Path(ctx.effective_aw_home) / "projects" / ctx.project_id

        ctx = project_context.resolve_project_context(target_repo=str(anchor))
        rec_prov = ctx.provenance.get("records_backend")
        rec_source = (
            rec_prov.get("source")
            if isinstance(rec_prov, dict)
            else getattr(rec_prov, "source", None)
        )
        if (
            ctx.records_backend == RecordsBackend.HOME.value
            and rec_source
            in (
                PrecedenceLevel.PROJECT_DURABLE_CONFIG.value,
                PrecedenceLevel.MACHINE_LOCAL_BINDING.value,
            )
            and not _aw_state_is_gitignored(anchor)
        ):
            return Path(ctx.effective_aw_home) / "projects" / ctx.project_id
        return None
    except (OSError, ValueError, RuntimeError, project_context.ProjectContextError):
        return None


def control_state_dir(repo_root: Path | str, *parts: str | Path) -> Path:
    """Return the control state directory for runtime state (IPD 62ses-suh21 E-06, IPD 10guy-tug80 E-01).

    Routes to ``<AW_HOME>/projects/<project_id>/state/...`` via :func:`home_state_project_root`
    for:
    - clean-delta repositories,
    - legacy ``.agents/`` repositories without a canonical ``.aw/`` layout, and
    - explicitly configured ``Backend: home`` repositories (``project_durable_config`` or
      ``machine_local_binding``) whose ``.aw/state/`` directory is not gitignored.

    For all other repositories, resolves to ``repo_root / '.aw' / 'state' / parts``
    byte-identically (deliberately NOT collapsed to the main checkout for tracked lanes).
    """
    root = Path(repo_root)
    home_root = home_state_project_root(root)
    if home_root is not None:
        base = home_root / "state"
    else:
        base = root / ".aw" / "state"
    if parts:
        return base.joinpath(*parts)
    return base


# ---- LIFECYCLE LANE NUDGE (lifegate 60ton-hiy38 E-02 / E-03, backlog 63faz-gir86 D1) -----------------------
# When begin or finalize runs in the main checkout while a lane for that plan exists, print ONE advisory
# line saying that finalizing there keeps main cleaner. It is advisory ONLY: it never changes an exit
# code, never withholds a transition, never gates anything, and never asks a question.
# Making it a refusal would reintroduce the location rule Order 02 deleted, in a politer costume.

LIFECYCLE_LANE_NUDGE_PREFIX = "aw: a lane for this plan exists"


def format_lane_nudge_advisory(lane_id: str) -> str:
    """Format the advisory line recommending execution in the lane.

    Backlog 63faz-gir86 D1 / lifegate 60ton-hiy38 E-03: This is D1's nudge, NEVER a refusal.
    Making it a refusal would reintroduce the location rule Order 02 deleted,
    in a politer costume.
    """
    return f"{LIFECYCLE_LANE_NUDGE_PREFIX} ({lane_id}); finalizing there keeps main cleaner"


def is_main_checkout(repo_root: Path) -> bool:
    """True iff repo_root resolves to the repository's main worktree.

    lifegate 60ton-hiy38 E-03 / PR-203 / D-3, IPD 62ses-suh21 E-03.
    Decided by a concrete test on repo_root (the --dir target), not on cwd.
    Preferred: checkout_git_common_dir(repo_root).parent equals git rev-parse --show-toplevel.
    Any error or non-git directory returns False (F-8).
    """
    try:
        root_path = Path(repo_root)
        if not root_path.is_dir():
            return False
        common_dir = checkout_git_common_dir(root_path)
        if (
            common_dir is None
            or common_dir.name != ".git"
            or not common_dir.parent.is_dir()
        ):
            return False
        main_root = common_dir.parent.resolve()
        rc, out, _err = _git(root_path, ["rev-parse", "--show-toplevel"])
        if rc != 0:
            return False
        top_level = Path(out.strip()).resolve()
        return top_level == main_root
    except Exception:
        return False


def find_lane_candidate_for_plan(repo_root: Path, plan_id: str) -> Optional[str]:
    """Find an unmerged lane candidate for plan_id, if one exists.

    Backlog 63faz-gir86 D1 / lifegate 60ton-hiy38 E-02 (PR-202).
    Reuses worktree_lease.enumerate_lane_candidates with receipt_base='HEAD'.
    Filters out any candidate whose work has already landed (merged_into_target=True).
    Fail-safe: returns None on any error and never raises (F-8).
    Makes NO liveness claim and does not call Order 01's holder predicate (F-3).
    """
    if not plan_id:
        return None
    try:
        from agent_workflows import worktree_lease as _wl

        candidates = _wl.enumerate_lane_candidates(repo_root, plan_id, "HEAD")
        for cand in candidates:
            if not getattr(cand.state, "merged_into_target", False):
                return cand.lane_id
    except Exception:
        return None
    return None


def maybe_emit_lane_nudge(
    repo_root: Path,
    plan_id: Optional[str],
    *,
    file: Any = None,
) -> bool:
    """Emit the advisory line on stderr if in main checkout and an unmerged lane exists.

    Returns True if emitted, False otherwise. Total: never raises.
    Backlog 63faz-gir86 D1 / lifegate 60ton-hiy38 E-03: Advisory ONLY, never changes exit codes,
    never withholds transitions.
    """
    if not plan_id:
        return False
    try:
        import sys

        if not is_main_checkout(repo_root):
            return False
        lane_id = find_lane_candidate_for_plan(repo_root, plan_id)
        if not lane_id:
            return False
        dest = file if file is not None else sys.stderr
        print(format_lane_nudge_advisory(lane_id), file=dest)
        return True
    except Exception:
        return False


def _runtime_dir(repo_root: Path) -> Path:
    """``<checkout control root>/state/runtime`` - the finalize lock and transaction journals.

    Routed through :func:`checkout_control_root` (``25gej-zok13``): the old ``repo_root/.aw/state/runtime``
    gave each linked worktree its OWN lock and journal directory, so two lanes could each hold "the"
    exclusive finalize lock at once and neither could observe the other's in-flight transaction.
    """
    return checkout_control_root(repo_root) / "state" / "runtime"


def finalize_lock_path(repo_root: Path) -> Path:
    """The exclusive finalize writer lock over the shared plan manifest."""
    return _runtime_dir(repo_root) / "locks" / "ipd_finalize_writer.lock"


def finalize_journal_path(repo_root: Path, plan_id: str) -> Path:
    """The per-plan finalize transaction journal under the runtime transaction area."""
    return _runtime_dir(repo_root) / "transactions" / f"ipd_finalize_{plan_id}.json"


def _atomic_write_json_at(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(data)
        os.replace(tmp, str(path))
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


#: How long ``acquire_finalize_lock`` WAITS for a LIVE holder before refusing, in seconds.
#:
#: WHY IT WAITS AT ALL. This lock file is SHARED with ``commit_lock.writer_lock`` (``aw commit``,
#: ``aw set``, the runners' self-commits), and it used to be checked exactly ONCE. With several
#: drivers in one checkout that single check lost ordinary races: measured 2026-09-27, run
#: ``run-20260927T001634Z-258437`` had TWO verified items (``53beh-vow13``, ``21xoz-nij91``) refused
#: ``fail-gate`` because a peer's commit held the lock at the instant finalize looked, and both
#: holder PIDs had exited moments later.
#:
#: SHARED TIMEOUT POLICY. Both ``acquire_finalize_lock`` and ``writer_lock`` share the same
#: ``contention_wait.TIMEOUT_SECONDS`` budget. A self-commit or a finalize transaction can run
#: hooks and lint over multiple seconds, so queueing callers wait for the active holder rather than
#: failing on an ordinary race. The bound stays finite: a genuinely stuck holder still refuses with
#: the diagnostic below, it just no longer refuses on a race it would have won a moment later.
FINALIZE_LOCK_WAIT_SECONDS = contention_wait.TIMEOUT_SECONDS
FINALIZE_LOCK_POLL_SECONDS = contention_wait.POLL_SECONDS
FINALIZE_LOCK_BUSY_SUMMARY = "ipd finalize writer lock held by active PID"


def _finalize_lock_live_holder(lock: Path) -> Optional[Dict[str, Any]]:
    """The recorded holder of ``lock`` if it is ANOTHER LIVE process, else None (free or stale)."""
    if not lock.exists():
        return None
    try:
        data = json.loads(lock.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    pid = data.get("pid") if isinstance(data, dict) else None
    if not pid or pid == os.getpid():
        return None
    # `platform_lock.pid_alive`, NOT `os.kill(pid, 0)`: on Windows `os.kill` calls TerminateProcess,
    # so the liveness idiom would KILL the live lock holder. Same POSIX classification as before (EPERM
    # alive, ESRCH stale); an undeterminable answer stays "stale", exactly as the old catch-all
    # `except OSError` did.
    from agent_workflows import platform_lock as _platform_lock

    return data if _platform_lock.pid_alive(pid) is True else None


def acquire_finalize_lock(
    repo_root: Path,
    plan_id: str,
    *,
    timeout: Optional[float] = None,
    sleep: Optional[Callable[[float], None]] = None,
    now: Optional[Callable[[], float]] = None,
) -> None:
    """Acquire the exclusive finalize lock, WAITING (bounded) for a live holder to finish.

    Polls every :data:`FINALIZE_LOCK_POLL_SECONDS` for up to ``timeout`` seconds (default
    :data:`FINALIZE_LOCK_WAIT_SECONDS`) while ANOTHER LIVE process holds it, then raises
    TransactionLockError with an actionable owner/retry diagnostic. ``timeout=0`` restores the old
    check-once behavior. A stale lock (its recorded PID is not alive) is reclaimed at once rather than
    blindly deleted.
    """
    import time as _time

    _sleep = sleep if sleep is not None else _time.sleep
    _now = now if now is not None else _time.monotonic

    lock = finalize_lock_path(repo_root)
    lock.parent.mkdir(parents=True, exist_ok=True)
    budget = FINALIZE_LOCK_WAIT_SECONDS if timeout is None else max(0.0, float(timeout))

    last_holder: Optional[Dict[str, Any]] = None

    def _try_acquire() -> tuple[bool, Any]:
        nonlocal last_holder
        holder = _finalize_lock_live_holder(lock)
        if holder is None:
            payload = {
                "plan_id": plan_id,
                "pid": os.getpid(),
                "timestamp": _utc_now(),
            }
            try:
                _atomic_write_json_at(lock, payload)
            except PermissionError as exc:
                # On Windows, os.replace raises WinError 5/32 (PermissionError with
                # filename2 set to the destination path) when another process briefly
                # holds the lock file open for reading, writing, or unlinking. Treat
                # that target-file sharing violation as contention so wait_until retries
                # within its bounded budget; still fail fast on directory PermissionError
                # (where filename2 is None).
                if sys.platform == "win32" and exc.filename2 is not None:
                    return False, None
                raise
            return True, None
        last_holder = holder
        return False, None

    def _holder_desc() -> Optional[str]:
        holder = _finalize_lock_live_holder(lock) or last_holder
        if not holder:
            return None
        pid = holder.get("pid")
        plan = holder.get("plan_id")
        owner = holder.get("owner")
        if plan and owner:
            d = f"plan {plan}; owner {owner}"
        elif plan:
            d = f"plan {plan}"
        elif owner:
            d = f"owner {owner}"
        else:
            d = "plan None"
        return f"PID {pid} ({d})"

    res = contention_wait.wait_until(
        _try_acquire,
        what="ipd finalize writer lock",
        holder=_holder_desc,
        timeout=budget,
        poll=FINALIZE_LOCK_POLL_SECONDS,
        sleep=_sleep,
        now=_now,
    )

    if not res.ok:
        holder = _finalize_lock_live_holder(lock) or last_holder or {}
        pid = holder.get("pid")
        plan = holder.get("plan_id")
        owner = holder.get("owner")
        if plan and owner:
            holder_desc = f"plan {plan}; owner {owner}"
        elif plan:
            holder_desc = f"plan {plan}"
        elif owner:
            holder_desc = f"owner {owner}"
        else:
            holder_desc = "plan None"
        raise TransactionLockError(
            f"{FINALIZE_LOCK_BUSY_SUMMARY} {pid} ({holder_desc}) for longer "
            f"than {budget:.0f}s; wait for it to finish or, if that process is dead, remove {lock}"
        )


def release_finalize_lock(repo_root: Path) -> None:
    """Release the finalize lock iff this process owns it."""
    lock = finalize_lock_path(repo_root)
    if not lock.exists():
        return
    try:
        data = json.loads(lock.read_text(encoding="utf-8"))
        if data.get("pid") == os.getpid():
            lock.unlink()
    except (OSError, ValueError):
        try:
            lock.unlink()
        except OSError:
            pass


def _finalize_lock_roots(repo_root: Path, tx_git_root: Optional[Path]) -> List[Path]:
    """Return canonical sorted lock roots for deadlock-free multi-repo finalize locking.

    When ``tx_git_root`` is a distinct git repository from ``repo_root`` (for example a companion
    records repo or a home local-git repo), both locks are acquired in sorted POSIX path order
    and released in reverse order so ``commit_lock.writer_lock`` and ``ipd_lifecycle`` serialize
    on the same lock files without deadlocking.
    """
    roots = {repo_root.resolve()}
    if tx_git_root is not None:
        roots.add(tx_git_root.resolve())
    ordered = sorted(roots, key=lambda p: p.as_posix())
    unique_roots: List[Path] = []
    seen_locks: Set[Path] = set()
    for root in ordered:
        try:
            lp = finalize_lock_path(root).resolve()
        except OSError:
            lp = finalize_lock_path(root)
        if lp not in seen_locks:
            seen_locks.add(lp)
            unique_roots.append(root)
    return unique_roots


def read_finalize_journal(repo_root: Path, plan_id: str) -> Optional[Dict[str, Any]]:
    """Load the finalize journal for ``plan_id`` (None if absent/unreadable)."""
    p = finalize_journal_path(repo_root, plan_id)
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _write_finalize_journal(repo_root: Path, journal: Dict[str, Any]) -> None:
    """Persist the journal atomically, appending the phase to a phase-history trail."""
    journal["updated_at"] = _utc_now()
    _atomic_write_json_at(finalize_journal_path(repo_root, journal["plan_id"]), journal)


def _clear_finalize_journal(repo_root: Path, plan_id: str) -> None:
    p = finalize_journal_path(repo_root, plan_id)
    try:
        p.unlink()
    except OSError:
        pass


def _git_index_entries(repo_root: Path, paths: List[str]) -> Dict[str, str]:
    """The exact staged Git-index entry line (`git ls-files --stage`) for each owned path.

    Captures ``<mode> <object> <stage>\\t<path>`` so rollback can restore precisely the prior index
    state for lifecycle-owned paths without touching any disjoint staged/dirty work.
    """
    out: Dict[str, str] = {}
    if not paths:
        return out
    rc, text, _err = _git(repo_root, ["ls-files", "--stage", "--", *paths])
    if rc != 0:
        return out
    for line in text.splitlines():
        if "\t" in line:
            _meta, p = line.split("\t", 1)
            out[p.strip()] = line
    return out


class BeginResult(NamedTuple):
    """The outcome of an `aw ipd begin` attempt.

    ``exit_code`` follows the shared convention. ``receipt`` is the written receipt dict on success
    (EXIT_OK), else None. ``receipt_path`` is where a receipt was (or would be) written. ``message``
    is a human-readable summary/diagnostic. ``findings`` carries structured lint findings when the
    gate failed.
    """

    exit_code: int
    receipt: Optional[Dict[str, Any]]
    receipt_path: Optional[Path]
    message: str
    findings: Tuple[str, ...] = ()
    citation_advisories: Tuple[str, ...] = ()


# --------------------------------------------------------------------------------------
# Pure helpers
# --------------------------------------------------------------------------------------


def _repo_root(start: Path) -> Path:
    """Resolve the PRODUCT tree for ``start``: the git worktree top-level, or ``start`` if not a repo.

    This deliberately returns the WORKTREE, and for a managed lane that is CORRECT: callers use it for
    product operations that must target the tree the agent actually edited (resolving the plan file,
    freezing ``HEAD``, the path-scoped finalize commit, the plan's own ``git mv``). Collapsing this to
    the main checkout would make finalize commit into the wrong tree.

    What it must NOT decide is the CONTROL root. That is :func:`checkout_control_root`; see ``25gej-zok13``.
    Before that split, the value returned here was also concatenated into ``.aw/state/...``, so a
    lane's product tree silently became its control root.
    """
    from agent_workflows.run_evidence import get_worktree_path

    return Path(get_worktree_path(str(start)))


def receipt_dir(repo_root: Path) -> Path:
    """The gitignored directory holding begin receipts: ``<checkout>/.aw/state/ipd-lifecycle/``.

    Anchored on the CHECKOUT via :func:`checkout_control_root`, not on the passed tree. Called with a
    linked lane worktree this used to return ``<lane>/.aw/state/ipd-lifecycle/``, i.e. a second
    receipt store the driver could not see and teardown destroyed (backlog ``25gej-zok13``). Outside a Git
    checkout it still returns ``repo_root/.aw/state/ipd-lifecycle/``, unchanged.
    """
    return checkout_control_root(repo_root).joinpath(*_RECEIPT_SUBDIR)


def receipt_path_for(repo_root: Path, plan_id: str) -> Path:
    """The receipt path for a plan id6: ``.aw/state/ipd-lifecycle/<id6>.receipt.json``."""
    return receipt_dir(repo_root) / f"{plan_id}.receipt.json"


def plan_content_digest(text: str) -> str:
    """A stable sha256 over the plan's exact bytes (identity of the plan content at begin time)."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def frozen_region_digest(text: str, *, state: Optional[Any] = None) -> str:
    """A stable sha256 over ONLY the plan invariants that must not change mid-execution.

    wtiso-03 (`49tov-xit60`) E-01, fixing backlog `91dud-zak19`. The receipt's ORIGINAL validity key was the
    whole-file ``plan_content_digest``, which made the receipt go stale on every CORRECT execution: a
    conforming executor MUST edit the plan it is executing (mark each E item performed, fill each V
    ``Observed evidence``/``Result``, append a ``## Workflow history`` line), so the byte digest always
    changed and ``finalize_precheck`` refused with "the begin receipt ... is STALE". The frozen
    CONTRACT, however, did not change at all.

    So this digest covers the reviewed contract and nothing else:

      * the frozen ``Scope-Paths`` allowlist (via :func:`_frozen_scope_paths`), and
      * the requirement categories (via :func:`_requirements_from_plan`): scope, each E-item's action
        block, and each V-item's action block.

    THE ACTION-BLOCK EXTRACTION (backlog `57mod-vak74`, IPD `67vev-yaj13`):
    Previously, this digest read only opening lines via `Leaf.text`. The claim that "changing ... an
    E/V requirement line DOES invalidate the receipt" was FALSE for every continuation line from the day
    it was written: rewriting an item's continuation lines left the digest identical at
    `d6bbbc732bcdbdcb...` and `receipt_is_current` still returned True.
    The block extraction rule lives in :func:`agent_workflows.ipd_lint.leaf_action_blocks`, shared
    verbatim with the orchestrator probe cache key in :func:`agent_workflows.runner_shared.e_item_action_blocks`.
    It reads forward from each leaf's line anchor across continuation lines until a blank line, a new leaf,
    a heading, a sub-field, or a non-indented line.

    It DELIBERATELY excludes the mutable execution/validation STATE (``Execution state:``,
    ``Result:``, ``Observed evidence:``), the ``## Workflow history``, and the ``[ ]``/``[x]`` checkbox
    marks. Those exclusions are structural rather than textual: ``ipd_lint.parse`` puts a leaf's
    indented ``- Key: value`` sub-fields in ``Leaf.fields`` and its checkbox in ``Leaf.checked``, while
    ``ipd_lint.leaf_action_blocks`` stops before sub-fields. Prose sections (``## Findings``,
    ``## Proposed changes``) are likewise outside the requirement set, so editing them does not invalidate
    a receipt (OQ-01: they are not part of the reviewed contract).

    The result is a guard that stays TIGHT on what matters - changing a ``Scope-Paths`` entry or any
    line of an E/V requirement action block DOES invalidate the receipt, because that is a different plan
    than the one the gate approved - while no longer punishing a legitimate self-execution.

    ONE-TIME INVALIDATION AND REFUSAL OF A VERSIONED DIGEST (E-05):
    Widening the requirement extraction changes every digest, so every already-minted v2 receipt goes
    stale at once. This one-time invalidation is accepted deliberately, and NOT worked around with a
    dual-digest or a `digest_version` field, for four measured reasons:
      1. FAIL-SAFE: A stale receipt refuses (`receipt_is_current` returns False, `finalize_precheck`
         emits `FINDING_RECEIPT_STALE`), so nothing is mistakenly cleared.
      2. BOUNDED BLAST RADIUS: Of the 24 receipts in `.aw/state/ipd-lifecycle/` at the time of authoring,
         21 are schema v1 carrying no `frozen_region_digest` at all and take the legacy whole-file branch
         in `receipt_is_current`, untouched by this change.
      3. HISTORICAL V2 RECEIPTS ARE DEAD: All 3 v2 receipts present at authoring (`89tiv-pec73`, `13bit-nig43`,
         `30kov-nac14`) recorded `plan_path` under `plans/pending/` and none exists there now (`89tiv-pec73` is in
         `executed/`, `13bit-nig43` and `30kov-nac14` in `superseded/`), so `check_engine._receipt_is_live` rejects
         all three as TERMINAL PLAN regardless of this change.
      4. ANSWERABLE REFUSAL: The refusal produced by rule-change staleness is the no-scope-delta contract
         rewrite message, and `runner_shared.finalize_refusal_is_retryable` returns True for it, so the
         runner can prompt or re-begin rather than stranding work.
    A versioned or dual digest was refused because it would require keeping the defective first-line-only
    payload builder permanently reachable inside the safety gate in order to validate old receipts under
    the old defective rule.

    Serialization is deterministic (``sort_keys=True`` over a mapping of sorted category lists) so the
    digest is stable across runs and dict-ordering changes.

    THE PAYLOAD IS BUILT BY :func:`_frozen_region_payload`, NOT INLINE (rcptwiden `89tiv-pec73` E-03), and
    that indirection is load-bearing rather than tidy: :func:`frozen_region_comparison` reproduces this
    exact payload with the RECEIPT's stored scope substituted in, and a second hand-written copy of the
    literal would silently drift from this one. A drifted copy would make the substitution never
    reproduce the stored digest, so the widening accept would never fire and the drift would present as
    "the feature does not work" rather than as a diff.
    """
    serialized = json.dumps(
        _frozen_region_payload(text, state=state), sort_keys=True, ensure_ascii=True
    )
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _frozen_region_payload(
    text: str,
    *,
    scope_paths_override: Optional[Sequence[str]] = None,
    state: Optional[Any] = None,
) -> Dict[str, Any]:
    """THE ONE payload shape the frozen-region digest hashes (rcptwiden `89tiv-pec73` E-03).

    Extracted from :func:`frozen_region_digest` so exactly one construction of the
    ``{"scope_paths": ..., "requirements": {...}}`` literal exists. Two callers share it and MUST
    share it:

    * :func:`frozen_region_digest`, with no override, which is the receipt's validity key; and
    * :func:`frozen_region_comparison`, with ``scope_paths_override`` set to the RECEIPT's stored
      ``scope_paths``, which is the SUBSTITUTION TEST that decides whether anything OTHER than scope
      changed.

    ``scope_paths_override`` replaces BOTH scope inputs, and that is deliberate: the digest hashes the
    scope twice, once as the top-level ``scope_paths`` allowlist and once inside
    ``requirements["scope"]``, and for a non-grandfathered plan those two carry the same entries.
    Substituting only one would leave the other reflecting the CURRENT plan, so the comparison would
    never reproduce the stored digest and every widening would read as a requirement change. See
    :func:`frozen_region_comparison` for why a GRANDFATHERED plan (where the two are NOT the same
    field) is excluded from the substitution entirely rather than reasoned about here.
    """
    requirements = {
        category: sorted(values)
        for category, values in sorted(
            _requirements_from_plan(text, state=state).items()
        )
    }
    scope_paths = sorted(_frozen_scope_paths(text, state=state))
    if scope_paths_override is not None:
        scope_paths = sorted(scope_paths_override)
        # The `scope` requirement category mirrors the allowlist for a non-grandfathered plan, so it
        # must be substituted in lockstep. `_requirements_from_plan` omits an EMPTY category, so an
        # override of `[]` removes the key rather than writing an empty list, matching what
        # `frozen_region_digest` would have produced for a plan with no declared allowlist.
        if scope_paths:
            requirements["scope"] = list(scope_paths)
        else:
            requirements.pop("scope", None)
    return {"scope_paths": scope_paths, "requirements": requirements}


def _requirements_from_plan(
    text: str,
    *,
    state: Optional[Any] = None,
    doc: Optional[Any] = None,
) -> Dict[str, List[str]]:
    """Extract the freezable requirement categories from an IPD's parsed structure.

    Maps the IPD's own structure onto the four `run_freeze` categories:
      * ``scope``      = the declared ``Scope-Paths`` entries (or the free-form ``Scope:`` prose when
                          the plan is grandfathered / declares no real allowlist), so the frozen scope
                          fence is bound into the receipt digest;
      * ``must``       = each execution leaf's full action block (the E-* items, via :func:`ipd_lint.leaf_action_blocks`);
      * ``validation`` = each validation leaf's full action block (the V-* items, via :func:`ipd_lint.leaf_action_blocks`).
    An ``output`` category is intentionally omitted (IPDs do not declare it structurally).
    """
    from agent_workflows import ipd_lint as _lint
    from agent_workflows import ipd_schema as _schema

    parsed_doc = doc if doc is not None else _lint.parse(text, state=state)

    scope: List[str] = []
    sp_value = parsed_doc.meta_fields.get(_schema.META_SCOPE_PATHS)
    if sp_value:
        paths, is_grandfathered, _errs = _schema.parse_scope_paths(sp_value)
        if is_grandfathered:
            # Freeze the sentinel plus the free-form Scope: prose so the scope fence is still bound.
            scope.append("grandfathered")
            free_scope = parsed_doc.meta_fields.get("Scope")
            if free_scope:
                scope.append(free_scope)
        else:
            scope.extend(paths)
    else:
        free_scope = parsed_doc.meta_fields.get("Scope")
        if free_scope:
            scope.append(free_scope)

    must = list(
        _lint.leaf_action_blocks(
            text, [lf for lf in parsed_doc.exec_leaves if lf.kind == "E"]
        )
    )
    validation = list(
        _lint.leaf_action_blocks(
            text, [lf for lf in parsed_doc.valid_leaves if lf.kind == "V"]
        )
    )

    requirements: Dict[str, List[str]] = {}
    if scope:
        requirements["scope"] = scope
    if must:
        requirements["must"] = must
    if validation:
        requirements["validation"] = validation
    return requirements


def _frozen_scope_paths(
    text: str,
    *,
    state: Optional[Any] = None,
    doc: Optional[Any] = None,
) -> List[str]:
    """The plan's declared ``Scope-Paths`` entries (empty list for a grandfathered/absent value).

    This is the concrete path allowlist Order 04's finalize compares against; for a grandfathered
    plan there is no machine allowlist, so an empty list is recorded (finalize treats that as
    'no declared path fence to reconcile' and relies on the free-form scope in the frozen digest).
    """
    from agent_workflows import ipd_schema as _schema
    from agent_workflows import ipd_lint as _lint

    parsed_doc = doc if doc is not None else _lint.parse(text, state=state)
    sp_value = parsed_doc.meta_fields.get(_schema.META_SCOPE_PATHS)
    if not sp_value:
        return []
    paths, is_grandfathered, _errs = _schema.parse_scope_paths(sp_value)
    if is_grandfathered:
        return []
    return list(paths)


# --------------------------------------------------------------------------------------
# Event-derived lifecycle state (agentadhere Phase 3, IPD 15joj-tuk98 E-01).
#
# Findings 12res-cap84 7.3: a freely-editable `- Status:` is trivially hand-editable, so the lifecycle
# state should be DERIVED from a validated event stream. We build ON the EXISTING history (no
# parallel log, DECISION 16-15joj-tuk98-D1): for a PLAN the events are its inline `## Workflow history`
# records (record_history owns/defers to them; plans are excluded from the sidecar), for other
# trees they are the sidecar records. The derived status runs ALONGSIDE the authoritative
# `- Status:` read (OQ-01) - it validates/cross-checks, it does not replace the field this phase.
#
# HONEST LIMIT (findings 5.4/7.3): the local event stream is FORGEABLE by a privileged local agent
# (it can rewrite the inline history or the sidecar). This derivation is a consistency + validity
# check, NOT a tamper-proof authority boundary; non-forgeable provenance is the deferred
# external-signing set.

# The logical lifecycle stages (findings 7.3), mapped from the concrete plan status vocabulary.
LIFECYCLE_EVENTS: Tuple[str, ...] = (
    "IPD_CREATED",
    "WORK_STARTED",
    "TEST_EVIDENCE_RECORDED",
    "REVIEWED",
    "FINALIZED",
)

# The canonical plan status RANKS (a status may only advance forward through these ranks; the
# terminal `executed` state closes the sequence). Mirrors the plan status vocabulary used by
# `aw set`/`aw ipd set` and ipd_schema. `approved` and `auto-approved` share a rank (they are two
# ways to reach the ready-to-execute stage, NOT sequential steps), so `approved -> executed` is a
# valid single forward step, not a skip.
_PLAN_STATUS_RANKS: Dict[str, int] = {
    "draft": 0,
    "to-review": 1,
    "reviewed": 2,
    "approved": 3,
    "auto-approved": 3,
    "executed": 4,
}
# The rank-ordered status labels (one representative per rank) for skip-diagnostic messages.
_PLAN_STATUS_ORDER: Tuple[str, ...] = (
    "draft",
    "to-review",
    "reviewed",
    "approved",
    "executed",
)
# Terminal statuses whose transition is AUTHORITATIVE (only `aw ipd finalize` may perform it).
_TERMINAL_STATUSES: FrozenSet[str] = frozenset(("executed",))
# The actor `aw ipd finalize` records for the terminal transition; a terminal transition by any
# other actor path is an UNAUTHORIZED terminal transition (rejected).
_FINALIZE_ACTORS: FrozenSet[str] = frozenset(
    ("aw ipd finalize", "aw finalize", "ipd finalize")
)

# The legal backward lifecycle transitions (spec ipd-spec E.1 as amended 2026-10-04, plan 10sob-wiq40).
# Permits every backward pair among draft, to-review, reviewed, approved, auto-approved (nine pairs).
# A backward move into a terminal status, and any move out of a terminal status, stays illegal.
_LEGAL_BACKWARD_EDGES: FrozenSet[Tuple[str, str]] = frozenset(
    (
        ("approved", "reviewed"),
        ("approved", "to-review"),
        ("approved", "draft"),
        ("auto-approved", "reviewed"),
        ("auto-approved", "to-review"),
        ("auto-approved", "draft"),
        ("reviewed", "to-review"),
        ("reviewed", "draft"),
        ("to-review", "draft"),
    )
)


class TransitionCheck(NamedTuple):
    """Result of validating one lifecycle transition (E-01)."""

    ok: bool
    reason: str  # "" when ok; else the specific rejection reason


def _status_rank(status: str) -> int:
    """The rank of a plan status, or -1 for an unknown/off-sequence status."""
    return _PLAN_STATUS_RANKS.get(status, -1)


def validate_transition(
    from_status: Optional[str],
    to_status: str,
    *,
    actor: Optional[str] = None,
    tree_id_current: Optional[str] = None,
    tree_id_evidence: Optional[str] = None,
    evidence: Optional[Dict[str, Any]] = None,
    require_evidence: bool = False,
) -> TransitionCheck:
    """Validate ONE lifecycle transition; return (ok, reason). Rejects (findings 7.3):

    * MISSING PREDECESSOR - a transition that skips a required earlier status (e.g. draft -> executed
      without the intervening reviewed/approved), or a backwards move.
    * STALE TREE ID - the transition cites evidence bound to a tree that is not the current tree.
    * INVALID ACTOR - an empty/malformed actor string.
    * MALFORMED EVIDENCE - ``require_evidence`` is set but the evidence is absent/not a mapping/lacks
      a bound ``git_tree``.
    * UNAUTHORIZED TERMINAL - a terminal (``executed``) transition performed by an actor that is not
      the finalize path.

    This is a pure validity predicate over ALREADY-known facts; it is NOT tamper-proof (the caller's
    inputs are locally forgeable). Order matters: actor and terminal-authority are checked first so
    an unauthorized terminal transition is reported as such rather than as a predecessor gap.
    """
    to_status = (to_status or "").strip()
    from_status = (from_status or "").strip() or None

    # INVALID ACTOR: an empty/whitespace actor is never a valid transition author.
    if actor is not None and not actor.strip():
        return TransitionCheck(False, "invalid actor: empty actor string")

    # UNAUTHORIZED TERMINAL: only the finalize path may perform the terminal transition.
    if to_status in _TERMINAL_STATUSES:
        if actor is not None and actor.strip() not in _FINALIZE_ACTORS:
            return TransitionCheck(
                False,
                f"unauthorized terminal transition to {to_status!r} by actor "
                f"{actor.strip()!r}: only `aw ipd finalize` may perform it",
            )

    # STALE TREE ID: evidence must be bound to the current tree.
    if tree_id_evidence is not None and tree_id_current is not None:
        if tree_id_evidence != tree_id_current:
            return TransitionCheck(
                False,
                f"stale tree id: evidence bound to {tree_id_evidence[:12]!r} but current tree is "
                f"{tree_id_current[:12]!r}",
            )

    # MALFORMED EVIDENCE: when evidence is required, it must be a mapping with a bound git_tree.
    if require_evidence:
        if not isinstance(evidence, dict) or not evidence.get("git_tree"):
            return TransitionCheck(
                False,
                "malformed evidence: missing or non-mapping evidence with no bound git_tree",
            )

    # MISSING PREDECESSOR: the lifecycle only moves FORWARD. A forward move MAY skip an optional
    # intermediate stage (real workflows go `draft -> reviewed` directly when `/plan-review` sets
    # reviewed without a separate `to-review` step), so a forward skip is ALLOWED; only a BACKWARDS
    # move is a missing-predecessor violation. The one exception is the terminal `executed`
    # transition, which additionally REQUIRES a sufficiently-advanced predecessor (at least
    # `reviewed`) so a raw `draft -> executed` jump is caught. An unknown target is off-sequence.
    to_rank = _status_rank(to_status)
    if to_rank < 0:
        return TransitionCheck(False, f"unknown target status {to_status!r}")
    from_rank = _status_rank(from_status) if from_status else -1
    if from_status is None:
        # A first recorded event must start at the sequence head (draft); starting mid-sequence with
        # no predecessor is a missing-predecessor violation.
        if to_rank != 0:
            return TransitionCheck(
                False,
                f"missing predecessor: cannot start the lifecycle at {to_status!r} "
                f"(expected {_PLAN_STATUS_ORDER[0]!r})",
            )
        return TransitionCheck(True, "")
    if (from_status, to_status) in _LEGAL_BACKWARD_EDGES:
        return TransitionCheck(True, "")
    if to_rank < from_rank:
        return TransitionCheck(
            False,
            f"missing predecessor: backwards transition {from_status!r} -> {to_status!r}",
        )
    # Terminal `executed` requires a sufficiently-advanced predecessor (>= reviewed).
    if to_status in _TERMINAL_STATUSES and from_rank < _PLAN_STATUS_RANKS["reviewed"]:
        return TransitionCheck(
            False,
            f"missing predecessor: terminal transition {from_status!r} -> {to_status!r} "
            f"requires at least 'reviewed'",
        )
    return TransitionCheck(True, "")


# The full plan status vocabulary a history line's leading token may legitimately be (a STATUS
# transition). A history line whose token is NOT one of these is a workflow NOTE (e.g.
# `/plan-review:`, `authored`, `note`, `created`), NOT a status transition, and is IGNORED by the
# event derivation - so annotations never masquerade as (invalid) transitions.
_PLAN_STATUS_VOCAB: FrozenSet[str] = frozenset(
    (
        "draft",
        "to-review",
        "reviewed",
        "approved",
        "auto-approved",
        "executed",
        "superseded",
        "not-executed",
        "reusable",
        "parked",
    )
)


def _plan_status_events(text: str) -> List[Tuple[str, str, str]]:
    """The plan's STATUS-TRANSITION events as (date, status, actor), OLDEST-first, from its INLINE
    history.

    Reuses ``record_history``'s inline parser (no parallel log). A plan history line
    ``- <date> <status> (<actor>): <msg>`` yields (date, status, actor); the ``workflow`` token in
    that grammar is the new status ONLY when it is a known plan status (``_PLAN_STATUS_VOCAB``). A
    line whose token is a workflow NOTE (``/plan-review``, ``authored``, ``note``, ``created`` with a
    non-status shape, ...) is NOT a transition and is skipped, so annotations never masquerade as
    transitions.
    """
    from agent_workflows import record_history as _rh

    events: List[Tuple[str, str, str]] = []
    for line in _rh._inline_history_records(text):
        date, workflow, actor, _msg = _rh._parse_record_line(line)
        token = (workflow or "").strip()
        if token in _PLAN_STATUS_VOCAB:
            events.append((date, token, actor.strip()))
    # Inline history is stored newest-first; reverse to oldest-first for derivation.
    # NOTE (IPD 51fov-giy11 / F-7): this reversal is preserved deliberately for `derive_plan_status`
    # and must NOT be changed here. The reversal is wrong for transition ordering (writers and
    # authors disagree on direction), but it is the shipped derivation behavior that cross-checks
    # `- Status:`. `check_engine.check_lifecycle_transitions` uses `_plan_status_event_groups`
    # instead, which detects direction per block and yields an explicit unordered state for ties.
    # The two readers answer different questions.
    events.reverse()
    return events


def _group_inline_history_blocks(
    blocks: Sequence[Sequence[str]],
) -> List[Tuple[str, List[Tuple[str, str]], bool]]:
    """Group inline history record blocks by date, oldest-first.

    Each block is a contiguous sequence of inline ``## Workflow history`` record
    lines. Per block, direction is classified from adjacent record dates across
    all records in the block:
      * only ascending steps -> oldest-first
      * only descending steps -> newest-first
      * both -> mixed
      * none (single date / 1 record) -> unknown

    Returns a list of ``(date, [(status, actor), ...], ordered)`` tuples. Within
    a single date, ``ordered`` is ``True`` only when the date has one distinct
    status or all events on that date belong to one block of known direction.
    """
    from agent_workflows import record_history as _rh

    status_events_by_date: Dict[str, List[Tuple[str, str, int, int, str]]] = {}

    for block_idx, block in enumerate(blocks):
        parsed_records = [_rh._parse_record_line(line) for line in block]
        dates = [pr[0] for pr in parsed_records]

        has_asc = False
        has_desc = False
        for i in range(len(dates) - 1):
            if dates[i] < dates[i + 1]:
                has_asc = True
            elif dates[i] > dates[i + 1]:
                has_desc = True

        if has_asc and not has_desc:
            direction = "oldest-first"
        elif has_desc and not has_asc:
            direction = "newest-first"
        elif has_asc and has_desc:
            direction = "mixed"
        else:
            direction = "unknown"

        for in_block_ordinal, (date, workflow, actor, _msg) in enumerate(
            parsed_records
        ):
            token = (workflow or "").strip()
            if token in _PLAN_STATUS_VOCAB:
                if date not in status_events_by_date:
                    status_events_by_date[date] = []
                status_events_by_date[date].append(
                    (token, actor.strip(), block_idx, in_block_ordinal, direction)
                )

    result: List[Tuple[str, List[Tuple[str, str]], bool]] = []
    for date in sorted(status_events_by_date.keys()):
        evs = status_events_by_date[date]
        distinct_statuses = {e[0] for e in evs}
        block_indices = {e[2] for e in evs}
        single_block = len(block_indices) == 1
        block_dir = evs[0][4] if single_block else "mixed"

        if len(distinct_statuses) == 1:
            ordered = True
            ordered_evs = [(e[0], e[1]) for e in evs]
        elif single_block and block_dir in ("oldest-first", "newest-first"):
            ordered = True
            if block_dir == "oldest-first":
                sorted_evs = sorted(evs, key=lambda e: e[3])
            else:
                sorted_evs = sorted(evs, key=lambda e: e[3], reverse=True)
            ordered_evs = [(e[0], e[1]) for e in sorted_evs]
        else:
            ordered = False
            ordered_evs = [(e[0], e[1]) for e in evs]

        result.append((date, ordered_evs, ordered))

    return result


def _history_event_actor_label(actor: Any) -> str:
    """Extract a normalized actor label from a structured or string history actor."""
    if isinstance(actor, Mapping):
        return str(
            actor.get("tool") or actor.get("model") or actor.get("host") or ""
        ).strip()
    if isinstance(actor, str):
        return actor.strip()
    return ""


def _history_event_day(ev: Mapping[str, Any]) -> str:
    """Return the leading ``YYYY-MM-DD`` date string from a history event, or ``""``."""
    observed_day = ev.get("observed_day")
    if isinstance(observed_day, str) and observed_day.strip():
        return observed_day.strip()[:10]
    at = ev.get("at")
    if isinstance(at, str):
        at_s = at.strip()
        if len(at_s) >= 10:
            return at_s[:10]
    return ""


def _plan_status_event_groups(
    text: str,
) -> List[Tuple[str, List[Tuple[str, str]], bool]]:
    """The plan's status-transition events grouped by date, OLDEST-first, from inline history.

    Returns a list of date groups: ``(date, [(status, actor), ...], ordered)``.
    Delegates block-direction classification and date grouping to
    ``_group_inline_history_blocks``.
    """
    from agent_workflows import artifact_meta as _meta

    return _group_inline_history_blocks(_meta.history_record_blocks(text))


def _plan_status_event_groups_from_history(
    events: Sequence[Mapping[str, Any]],
) -> List[Tuple[str, List[Tuple[str, str]], bool]]:
    """Build chronological plan status-event groups from ``artifact_meta.history`` events.

    Returns a list of ``(date, [(status, actor), ...], ordered)`` groups in
    execution order: migrated legacy inline history lines (grouped via
    ``_group_inline_history_blocks``, ignoring ``source == "sidecar"``) followed
    by post-cutover structured events (``create``, ``checkpoint`` when no legacy
    groups exist, and ``transition``) in caller-supplied ``seq`` ascending order.
    """
    from agent_workflows import artifact_meta as _meta

    legacy_lines: List[str] = []
    for ev in events:
        if not isinstance(ev, Mapping):
            continue
        if ev.get("op") != "legacy":
            continue
        if ev.get("source") not in (None, "", "history"):
            continue
        raw_line = ev.get("line")
        if not isinstance(raw_line, str) or not raw_line:
            payload = ev.get("payload")
            if isinstance(payload, Mapping):
                raw_line = payload.get("line")
        if isinstance(raw_line, str) and _meta.is_history_record(raw_line):
            legacy_lines.append(raw_line)

    legacy_groups: List[Tuple[str, List[Tuple[str, str]], bool]] = (
        _group_inline_history_blocks([legacy_lines]) if legacy_lines else []
    )

    structured_groups: List[Tuple[str, List[Tuple[str, str]], bool]] = []
    for ev in events:
        if not isinstance(ev, Mapping):
            continue
        op = ev.get("op")
        if op == "create":
            fields = ev.get("fields")
            status = str(
                (fields if isinstance(fields, Mapping) else {}).get("status") or ""
            ).strip()
            if status in _PLAN_STATUS_VOCAB:
                structured_groups.append(
                    (
                        _history_event_day(ev),
                        [(status, _history_event_actor_label(ev.get("actor")))],
                        True,
                    )
                )
        elif op == "checkpoint" and not legacy_groups:
            fields = ev.get("fields")
            status = str(
                (fields if isinstance(fields, Mapping) else {}).get("status") or ""
            ).strip()
            if status in _PLAN_STATUS_VOCAB:
                structured_groups.append(
                    (
                        _history_event_day(ev),
                        [(status, _history_event_actor_label(ev.get("actor")))],
                        True,
                    )
                )
        elif op == "transition":
            to_status = str(ev.get("to") or "").strip()
            from_status = str(ev.get("from") or "").strip()
            if to_status in _PLAN_STATUS_VOCAB:
                day = _history_event_day(ev)
                if (
                    not structured_groups
                    and from_status in _PLAN_STATUS_VOCAB
                    and (not legacy_groups or not legacy_groups[-1][2])
                ):
                    structured_groups.append((day, [(from_status, "")], True))
                structured_groups.append(
                    (
                        day,
                        [(to_status, _history_event_actor_label(ev.get("actor")))],
                        True,
                    )
                )

    return legacy_groups + structured_groups


def derive_status_from_events(events: List[Tuple[str, str, str]]) -> Optional[str]:
    """Derive the visible lifecycle status from an OLDEST-first (date, status, actor) event list.

    The derived status is the LAST status in the event stream that lies on the canonical plan-status
    sequence (an off-sequence token such as a `parked`/`superseded` note is ignored for the forward
    derivation). Returns None for an empty/derivation-less stream. This is the DERIVED cross-check of
    the authoritative `- Status:` field; it never mutates anything.
    """
    derived: Optional[str] = None
    for _date, status, _actor in events:
        if _status_rank(status) >= 0:
            derived = status
    return derived


def derive_plan_status(text: str) -> Optional[str]:
    """Convenience: derive a plan's status from its inline history events (E-01)."""
    return derive_status_from_events(_plan_status_events(text))


def _atomic_write_json(path: Path, payload: Dict[str, Any]) -> None:
    """Write ``payload`` as pretty JSON atomically (temp file in the same dir + ``os.replace``).

    An interrupted write leaves the temp file (cleaned up) and NEVER a partial destination file, so
    a crash mid-write cannot produce a partial/valid receipt.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".receipt-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(data)
        os.replace(tmp, str(path))
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def read_receipt(repo_root: Path, plan_id: str) -> Optional[Dict[str, Any]]:
    """Return the stored receipt for ``plan_id`` (or None if absent/unreadable/corrupt)."""
    p = receipt_path_for(repo_root, plan_id)
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def consume_begin_receipt(repo_root: Path, plan_id: str) -> bool:
    """Remove the consumed begin receipt for ``plan_id`` without running ``finalize``.

    Used after verified reusable IPD instance completion so subsequent instances start cleanly
    against the standing source without terminalizing it. Validates ``plan_id`` via
    ``artifact_core.is_valid_artifact_id`` and returns True iff a receipt existed and was removed.
    """
    from agent_workflows import artifact_core as _core

    if not _core.is_valid_artifact_id(plan_id):
        raise ValueError(f"invalid artifact id for begin receipt: {plan_id!r}")
    p = receipt_path_for(repo_root, plan_id)
    try:
        if p.exists():
            p.unlink()
            return True
    except OSError:
        return False
    return False


#: Section 4.7 non-terminalization finding code for standing reusable IPDs.
FINDING_REUSE_NO_TERMINAL_MOVE = "IPD-REUSE-NO-TERMINAL-MOVE"
#: Section 4.7 source-stability finding code for standing reusable IPDs.
FINDING_REUSE_SOURCE_STABLE = "IPD-REUSE-SOURCE-STABLE"


def _format_reuse_no_terminal_move_message(plan_id: str) -> str:
    pid = (plan_id or "").strip() or "<id6>"
    return (
        f"[{FINDING_REUSE_NO_TERMINAL_MOVE}] Reusable IPD {pid} was incorrectly terminalized. "
        f"Quarantine the item, restore the standing record, then run: aw <host> run {pid}"
    )


def _detect_reusable_plan(
    plan_path: Path,
    *,
    plan_state: Optional[Any] = None,
    doc: Optional[Any] = None,
    plan_text: Optional[str] = None,
) -> Tuple[bool, Optional[str], Optional[str], Optional[str]]:
    """Inspect ``plan_path`` bucket, metadata log status, and in-file mirror status.

    Returns ``(is_reusable_candidate, bucket, state_status, mirror_status)``.
    Reads the raw YAML front-matter mirror status when ``plan_text`` carries a front-matter
    block so ``plan_state`` overlay in ``ipd_lint.parse`` cannot mask log-vs-mirror drift.
    """
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import plans as _plans
    from agent_workflows import runner_shared as _rs

    bucket = _rs.plan_bucket(plan_path)
    state_status = (
        _plans.normalize_status(getattr(plan_state, "status", None))
        if plan_state is not None
        else None
    )
    mirror_status: Optional[str] = None
    if plan_text is not None:
        stripped = plan_text.lstrip("\ufeff")
        if stripped.startswith("---"):
            try:
                parsed_mirror = _meta.parse_artifact_mirror(
                    stripped, allow_statusless=True
                )
                raw_m = parsed_mirror.get("status")
                if raw_m is not None:
                    mirror_status = _plans.normalize_status(str(raw_m))
            except ValueError:
                mirror_status = None
    if mirror_status is None and doc is not None:
        mirror_status = _plans.normalize_status(doc.meta_fields.get("Status"))
    is_candidate = (
        bucket == "reusable"
        or state_status == "reusable"
        or mirror_status == "reusable"
    )
    return is_candidate, bucket, state_status, mirror_status


# --------------------------------------------------------------------------------------
# RECEIPT-ABSENCE CLASSIFICATION (finidem `42sux-ciq36` E-02, backlog `19zud-hiq33`).
#
# THE RECEIPT IS DELIBERATELY SINGLE-USE and that is NOT what is being changed here: a successful
# finalize consumes it (see the "Consume the begin receipt" step in `_complete_after_commit`), which
# is what makes it a PROOF of a completed transaction rather than a flag. What WAS wrong is that ONE
# condition (`receipt is None`) was mapped onto a message asserting ONE specific cause, so three
# situations with OPPOSITE meanings were indistinguishable:
#
#   * NEVER-ISSUED    - begin never ran. "No execution authority" is TRUE; `aw ipd begin` is the
#                       correct remedy; the refusal is correct and its wording is unchanged.
#   * ALREADY-FINALIZED - begin ran, the transition SUCCEEDED, and the success consumed the receipt.
#                       "No execution authority" is FALSE, and the prescribed remedy is actively
#                       HARMFUL: running `aw ipd begin` again would mint fresh authority for work
#                       that is already complete and committed.
#   * STALE           - a receipt exists but the reviewed contract moved. Untouched by this change.
#
# Measured cost of the conflation, in run `run-20260917T210518Z-1714328` (IPD `89tiv-pec73`): the agent
# finalized its own plan, the driver's `driver_finalize` ran finalize a SECOND time 5m38s later, and
# the false "no execution authority" refusal left a COMPLETE, COMMITTED, already-`executed/` item
# recorded `substantially-complete` with its lane preserved as not-integrated. A human merged it by
# hand.
#
# WHY A POSITIVE OBSERVATION AND NOT "THE RECEIPT IS GONE" (OQ-02, non-negotiable). "No receipt = no
# execution authority" is FAIL-CLOSED, and keying success on ABSENCE would invert it into FAIL-OPEN:
# every path that lost or never wrote a receipt would read as success. So ALREADY-FINALIZED is
# recognized only from evidence that the transition DEMONSTRABLY HAPPENED.
# --------------------------------------------------------------------------------------

#: The three DISTINCT finding ids a caller branches on, so no one has to match refusal PROSE. Kept as
#: separate module constants (not an enum) to match the finding vocabulary already in this module
#: (`ROLLUP_REFUSED_*`).
FINDING_RECEIPT_NEVER_ISSUED = "receipt-never-issued"
FINDING_RECEIPT_ALREADY_FINALIZED = "receipt-consumed-already-finalized"

#: THE STALE BRANCH KEEPS ITS EXISTING TEXT AS ITS ID, deliberately, and that is why this constant is
#: a sentence rather than a token like its two siblings. The plan requires the STALE branch's behavior
#: to be UNCHANGED from HEAD (V-02), and this exact string is already its first finding and is already
#: pinned as such by `tests/test_finalize_sendback.py`'s `STALE_RECEIPT_REFUSAL`. Minting a new token
#: for it would either change the emitted findings (breaking that pin and the "unchanged" requirement)
#: or add a fourth string nothing emits. So the constant NAMES the shipped behavior instead of
#: replacing it, which is what gives a caller a third thing to branch on at zero behavioral cost.
FINDING_RECEIPT_STALE = "plan content digest no longer matches the receipt"

#: A prior finalize attempt wedged the transaction journal in unknown-outcome (ambiguous/corrupt
#: evidence; fail closed, never success). Emitted by `finalize_precheck` so callers can branch on
#: the wedged journal refusal without matching prose (E-03).
FINDING_FINALIZE_JOURNAL_UNKNOWN_OUTCOME = "finalize-journal-unknown-outcome"

#: A prior finalize attempt reached committed-incomplete (lifecycle commit already landed;
#: a no-apply preview reports and preserves the receipt instead of completing it; E-05).
FINDING_FINALIZE_JOURNAL_COMMITTED_INCOMPLETE = "finalize-journal-committed-incomplete"

#: THE CONTRACT REDUCTION FINDING NAMES ITS INVARIANT TEXT AS ITS ID, following the precedent
#: set by FINDING_RECEIPT_STALE above. Because the emitted string is composed with a singular/plural
#: stem ("Scope-Paths entry..." vs "Scope-Paths entries..."), this constant names the invariant
#: text shared by both spellings so no emitted byte changes while callers have a stable id to branch on.
FINDING_SCOPE_REDUCED_INVARIANT = (
    "REMOVED since begin (a contract reduction, never accepted as a widening)"
)
FINDING_SCOPE_REDUCED = FINDING_SCOPE_REDUCED_INVARIANT

#: THE CONTRACT-REWRITE FINDING'S INVARIANT TEXT, named so a caller can branch on it (same precedent as
#: the two constants above). Emitted when Scope-Paths gained entries AND a frozen requirement changed.
#: It is ANSWERABLE, not terminal (maintainer ruling 2026-09-27): the runner hands it back to the agent
#: to justify or undo rather than stranding verified work.
FINDING_CONTRACT_REWRITE = (
    "a frozen REQUIREMENT also changed, so this is a contract rewrite"
)


class AlreadyFinalizedVerdict(NamedTuple):
    """Did this plan's terminal transition ALREADY happen? Plus the evidence that says so.

    ``already``           the verdict, and the ONLY field a gate may branch on.
    ``bucket``            the plan's lifecycle DIRECTORY (`runner_shared.plan_bucket`), for the
                          message and the recorded evidence.
    ``lifecycle_commit``  the plan-bound ``lifecycle(<id6>): finalize`` commit when resolvable from
                          this checkout, else None. STRONGER evidence than the directory because it
                          is plan-bound by construction, and it is already the pre-commit gate's own
                          proof of a genuine finalize (`hooks/executed_transition_gate.py`).
    """

    already: bool
    bucket: Optional[str]
    lifecycle_commit: Optional[str]


def plan_already_finalized(
    repo_root: Path, plan_path: Path, plan_id: str
) -> AlreadyFinalizedVerdict:
    """True iff ``plan_path``'s terminal transition DEMONSTRABLY already happened.

    THE PREDICATE IS THE ``executed`` BUCKET, optionally corroborated by the plan-bound lifecycle
    commit. Both signals are POSITIVE observations about this specific plan, which is the property
    OQ-02 requires; neither is "the receipt is absent".

    ``run_selection_policy.is_in_terminal_directory`` IS NOT USABLE HERE and must never be
    substituted, which is why this function exists rather than that one being reused.
    ``TERMINAL_DIRECTORY_SEGMENTS`` contains FOUR segments and the fourth is ``/reusable/``, which is
    NOT a completed disposition: ``.aw/records/plans/reusable/README.md`` says "Not a terminal state"
    and ``run_selection_policy._IPD_ACTIONS["reusable"]`` is ``ACTION_EXECUTE``, so a reusable plan is
    one the runner DISPATCHES REPEATEDLY. Measured: ``is_in_terminal_directory`` returns True for a
    ``/reusable/`` path. Keying on it would therefore make EVERY reusable-plan run read a
    never-issued receipt as "already finalized" and proceed with no execution authority at all - the
    exact fail-open inversion this classification exists to avoid, delivered by the predicate that
    looks safest. ``tests/test_finidem_reusable_not_finalized.ReusablePlanIsNotAlreadyFinalized`` fails if
    the substitution is ever made.

    THE COMMIT IS CORROBORATION, NOT A REQUIREMENT, and the asymmetry is deliberate. A plan can sit in
    ``executed/`` with its lifecycle commit unreachable from THIS checkout's HEAD, because finalize
    legitimately ran on a lane branch that was never merged here - which is precisely the measured
    incident's own shape, where the driver asked this question from the main checkout about a lane
    that had finalized. Requiring the commit would therefore refuse the exact case this fix is for.
    The bucket alone is the weakest ADMISSIBLE signal; the commit is reported when available because
    a message citing it is far more useful to a human than one citing a directory.

    Cheap by construction: one path inspection, and ONE ``git log`` only when the bucket already says
    `executed`, so the common (non-terminal) case costs no subprocess at all.
    """
    from agent_workflows import artifact_core as _core
    from agent_workflows import runner_shared as _rs

    bucket = _rs.plan_bucket(plan_path)
    if bucket != "executed":
        return AlreadyFinalizedVerdict(False, bucket, None)
    commit: Optional[str] = None
    if plan_id:
        storage_ctx = _plan_storage_context(repo_root, plan_path)
        if storage_ctx.git_root is not None:
            subject = _core.finalize_commit_subject(plan_id)
            # `--grep` is anchored with `^` because the reader contract is "STARTS WITH this subject"
            # (the producer appends `<id6> -> executed`); a looser match would let an ordinary work
            # commit naming the plan pass as finalize evidence, which the pre-commit gate's OQ-02
            # already rejected for the same reason.
            rc, out, _err = _git(
                storage_ctx.git_root,
                [
                    "log",
                    "--format=%H",
                    "-1",
                    "--extended-regexp",
                    f"--grep=^{re.escape(subject)}",
                ],
            )
            if rc == 0 and out.strip():
                commit = out.strip().splitlines()[0].strip()
        if read_receipt(repo_root, plan_id) is not None:
            return AlreadyFinalizedVerdict(False, bucket, commit)
    return AlreadyFinalizedVerdict(True, bucket, commit)


def receipt_is_current(
    receipt: Dict[str, Any], plan_text: str, *, state: Optional[Any] = None
) -> bool:
    """True when ``receipt`` still matches the plan's FROZEN REQUIREMENT+SCOPE contract.

    INVARIANT (wtiso-03 `49tov-xit60` E-03, fixing backlog `91dud-zak19`): a receipt is current iff the plan's
    reviewed CONTRACT is unchanged - its frozen ``Scope-Paths`` plus its E/V requirement text - NOT
    iff the plan's bytes are unchanged.

    Why this changed: the previous whole-file ``plan_content_digest`` key was self-defeating. A
    CORRECT execution is REQUIRED to edit its own plan (mark each E item performed, fill each V
    ``Observed evidence``/``Result``, append a ``## Workflow history`` line), which always changed the
    byte digest, so :func:`finalize_precheck` refused every self-finalizing run with "the begin receipt
    ... is STALE" and left the work substantially-complete. Keying on the frozen region instead means a
    legitimate self-execution stays valid while a change to the reviewed contract - a different
    ``Scope-Paths`` entry, a rewritten E/V requirement - still invalidates the receipt, because that is
    genuinely a different plan than the one the pre-execution gate approved.

    LEGACY FALLBACK: a v1 receipt written before the field existed carries no
    ``frozen_region_digest``, so it is judged by the OLD whole-file rule. That is deliberate - a
    pre-Phase-2 receipt must not be spuriously ACCEPTED by a rule it was never bound under.

    OQ-01 rule (a) (digest invalidation) is what this predicate enforces; the path-overlap collision
    rule (b) remains Order 04's finalize responsibility, not this function's.

    UNCHANGED BY rcptwiden `89tiv-pec73`, deliberately. That plan lets finalize ACCEPT one specific class of
    difference (an additive scope widening) with a recorded reason, but it does so by asking
    :func:`frozen_region_comparison` a SECOND question AFTER this predicate has already said False. This
    predicate keeps meaning exactly "is the frozen contract byte-identical", so every other caller
    (`wtiso_gate`'s receipt-vs-attempt narrative, the `check.scope-drift` liveness read, every existing
    test) sees what it always saw.
    """
    stored_frozen = receipt.get("frozen_region_digest")
    if stored_frozen is None:
        # Legacy (schema v1) receipt: no frozen-region binding to compare, so fall back to the
        # original whole-file rule rather than accepting it under a key it never recorded.
        return receipt.get("plan_content_digest") == plan_content_digest(plan_text)
    return stored_frozen == frozen_region_digest(plan_text, state=state)


# --------------------------------------------------------------------------------------
# The additive-widening comparison (rcptwiden `89tiv-pec73` E-03/E-08/E-09)
# --------------------------------------------------------------------------------------
#
# WHY THIS EXISTS. `frozen_region_digest` hashes ONE opaque payload, so a plan that honestly DECLARED a
# newly-needed path and a plan that REWROTE its reviewed requirements are indistinguishable: both yield
# one False from `receipt_is_current` and both are refused as STALE. Measured 2026-09-16/17 in run
# `run-20260917T023628Z-4108757`, that refusal stranded three of twelve items (`83seh-wew76`, `10mey-yew84`,
# `27map-vos14`) whose ONLY frozen difference was an ADDED `Scope-Paths` entry, costing $95.71 and 3h10m and
# cascading into a `dependency-blocked` orchestrator. Meanwhile the CONCEALED edit finalized: an
# undeclared uncommitted path is DISREGARDED as unowned and demands no reason at all (measured:
# `out_of_scope_paths: []`, `disregarded_unowned_paths: ['tests/test_extra.py']`, precheck rc=0). So the
# system refused the honest act and waved through the concealed one.
#
# THE FIX IS A NARROWING, NOT A REMOVAL, exactly as `receipt_is_current`'s own history was: the original
# whole-file digest "refused every self-finalizing run" and was narrowed to the frozen region. This
# finishes that narrowing for the one false-positive class it left.


class FrozenRegionComparison(NamedTuple):
    """WHICH frozen-region categories differ, instead of one opaque boolean.

    ``added`` / ``removed`` are the ``Scope-Paths`` entry-set delta between the receipt's stored scope
    and the plan's CURRENT scope, compared AS SETS OF ENTRY STRINGS (E-05): the declared order is not
    semantic, so a pure reordering must read as unchanged rather than as a removal-plus-addition.

    ``non_scope_identical`` is the SUBSTITUTION TEST's answer: True iff substituting the receipt's
    stored ``scope_paths`` into the current plan's payload reproduces the stored
    ``frozen_region_digest``. Because that digest is a collision-resistant hash over the WHOLE payload,
    equality PROVES every non-scope requirement category (each E-item's action text, each V-item's row)
    is byte-identical, without storing anything new.

    ``eligible`` is the fail-closed gate on whether an additive-widening ACCEPT may even be considered,
    and ``ineligible_reason`` names why not. It is False for every receipt/plan SHAPE this was not
    reasoned about (E-09) and for a fence-neutering addition (E-08). When it is False the caller must
    behave exactly as it did before this existed.
    """

    added: Tuple[str, ...]
    removed: Tuple[str, ...]
    non_scope_identical: bool
    eligible: bool
    ineligible_reason: str


def scope_entry_is_literal_file(entry: str) -> bool:
    """Is this ``Scope-Paths`` entry a LITERAL FILE PATH (the only widening-eligible shape)?

    E-08, from F-11: a STRICT SUPERSET is not a safe accept condition on its own, because ONE added
    entry can neuter the entire fence. Measured against :func:`_scope_match`: adding ``tests/`` admits
    every file under ``tests/``; adding the bare directory ``agent_workflows`` admits the whole package
    (a literal entry matches by PREFIX, see that function's last line); adding ``*`` admits
    ``tests/test_secret.py``, ``agent_workflows/check_engine.py``, ``RELEASING.md`` and a spec file all
    at once. An agent could therefore convert a four-file fence into a repo-wide one with one added
    entry and one reason string, after which nothing is out of scope and nothing demands a reason. That
    is strictly WORSE than the bug being fixed, because today's refusal at least stops.

    So eligibility mirrors the CLASSIFICATION :func:`_scope_match` branches on, rather than inventing a
    parallel notion of "looks like a file":

    * a trailing ``/`` (``tests/``) is directory-bounded -> NOT eligible;
    * a trailing ``/**`` (``agent_workflows/**``) is directory-bounded -> NOT eligible;
    * any of ``*``, ``?``, ``[`` is a glob (``*``, ``tests/test_*.py``) -> NOT eligible;
    * a BARE DIRECTORY (``agent_workflows``) contains no glob character yet matches by prefix, so it is
      NOT eligible either. This is the case a naive "has no glob char" rule gets wrong, and it is
      checked by the caller (which alone can see the filesystem) via :func:`_entry_is_bare_directory`.

    Everything else is a literal file path and IS eligible. Pure: takes no filesystem.
    """
    e = entry.strip().replace("\\", "/")
    if not e:
        return False
    if e.endswith("/") or e.endswith("/**"):
        return False
    if any(ch in e for ch in "*?["):
        return False
    return True


def _entry_is_bare_directory(repo_root: Optional[Path], entry: str) -> bool:
    """Does ``entry`` name an existing DIRECTORY, so ``_scope_match`` would admit the tree under it?

    Separated from :func:`scope_entry_is_literal_file` because it is the one part of the eligibility
    question that needs the filesystem, and the pure classifier must stay unit-testable without one.
    Fails CLOSED in the direction that matters: with no ``repo_root`` to consult, an entry that cannot
    be checked is NOT treated as a directory here, because the pure classifier has already rejected
    every SHAPE that is directory-bounded without a filesystem (``tests/``, ``agent_workflows/**``,
    globs); this only catches a bare name that HAPPENS to be a directory on disk.
    """
    if repo_root is None:
        return False
    e = entry.strip().replace("\\", "/")
    if not e:
        return False
    try:
        return (Path(repo_root) / e).is_dir()
    except OSError:
        return False


def frozen_region_comparison(
    receipt: Dict[str, Any],
    plan_text: str,
    *,
    repo_root: Optional[Path] = None,
    state: Optional[Any] = None,
) -> FrozenRegionComparison:
    """Decompose a frozen-region MISMATCH into scope delta + "did anything else change?" (E-03).

    PURE apart from the optional directory probe: takes the receipt dict and the plan TEXT, so it is
    unit-testable with no git fixture. ``repo_root`` is used ONLY by
    :func:`_entry_is_bare_directory` and may be omitted.

    THE SUBSTITUTION TEST, and why it needs no new receipt state. ``begin`` already writes the frozen
    ``scope_paths`` VERBATIM beside the digest, and ``finalize_precheck`` already reads that field. So
    take the CURRENT plan text, replace its scope with the RECEIPT's stored scope, re-serialize with
    :func:`_frozen_region_payload` (the SAME builder :func:`frozen_region_digest` uses, never a second
    copy), and compare to the stored digest. Equality proves every non-scope category is byte-identical.
    Verified against all three measured incidents: the substitution reproduces the stored digest for
    `83seh-wew76`, `10mey-yew84` and `27map-vos14`, while a control that also rewrites an E-item's action text does not.

    THE THREE INELIGIBLE SHAPES (E-09), each fail-closed and each named in ``ineligible_reason``:

    (a) A LEGACY v1 receipt carries no ``frozen_region_digest`` and is deliberately bound to the
        whole-file rule, which must "not be spuriously ACCEPTED by a rule it was never bound under".
        The substitution is not even ATTEMPTED on it.
    (b) A GRANDFATHERED plan has ``_frozen_scope_paths() == []`` while ``requirements["scope"]`` is
        ``["grandfathered", <the free-form Scope prose>]``, so the two scope inputs are NOT the same
        field. "Adding a path" there is not a widening of an allowlist, it is a CONVERSION from
        no-fence to fence, i.e. a changed scope MODEL rather than an extended one.
    (c) The MIRROR of (b): a plan that BECOMES grandfathered mid-execution empties the allowlist. That
        must read as a REMOVAL, never as an unchanged empty set.

    AND THE FENCE-NEUTERING CASE (E-08): if any ADDED entry is a directory or a glob, the comparison is
    ineligible, so the caller refuses with today's message. See :func:`scope_entry_is_literal_file`.

    A REMOVAL is reported but never eligible-by-itself (E-05): a contract REDUCTION can retroactively
    make an already-made edit out-of-scope and is how a plan could be quietly re-fenced around whatever
    it happened to touch. The caller's accept condition therefore also demands ``not removed``.
    """
    stored_digest = receipt.get("frozen_region_digest")
    if stored_digest is None:
        # (a) legacy v1: bound to the whole-file rule. Do NOT run the substitution at all.
        return FrozenRegionComparison(
            (),
            (),
            False,
            False,
            "legacy v1 receipt (no frozen_region_digest): bound to the whole-file rule",
        )

    stored_scope = list(receipt.get("scope_paths") or [])
    current_scope = _frozen_scope_paths(plan_text, state=state)
    current_is_grandfathered = _plan_is_grandfathered(plan_text, state=state)

    added = tuple(sorted(set(current_scope) - set(stored_scope)))
    removed = tuple(sorted(set(stored_scope) - set(current_scope)))

    if current_is_grandfathered:
        # (c) the plan BECAME grandfathered: the allowlist is gone. `_frozen_scope_paths` returns []
        #     for a grandfathered plan, so `removed` above already names every previously declared
        #     path; report that rather than an unchanged empty set, and refuse.
        return FrozenRegionComparison(
            (),
            tuple(sorted(stored_scope)),
            False,
            False,
            "the plan BECAME grandfathered mid-execution: its declared allowlist was emptied, "
            "which is a scope REMOVAL and a changed scope model",
        )
    if not stored_scope and added:
        # (b) the receipt was issued for a plan with NO machine allowlist (grandfathered or absent).
        #     Declaring paths now CONVERTS the scope model rather than extending an allowlist.
        return FrozenRegionComparison(
            added,
            removed,
            False,
            False,
            "the receipt was issued for a plan with no declared allowlist (grandfathered/absent): "
            "declaring paths now CHANGES the scope model rather than widening it",
        )

    # The substitution test: does anything OTHER than scope differ?
    substituted = json.dumps(
        _frozen_region_payload(
            plan_text, scope_paths_override=stored_scope, state=state
        ),
        sort_keys=True,
        ensure_ascii=True,
    )
    non_scope_identical = (
        hashlib.sha256(substituted.encode("utf-8")).hexdigest() == stored_digest
    )

    ineligible: List[str] = []
    for entry in added:
        if not scope_entry_is_literal_file(entry):
            ineligible.append(entry)
        elif _entry_is_bare_directory(repo_root, entry):
            ineligible.append(entry)
    if ineligible:
        return FrozenRegionComparison(
            added,
            removed,
            non_scope_identical,
            False,
            "added Scope-Paths entr"
            + ("ies" if len(ineligible) > 1 else "y")
            + " would widen the fence to a DIRECTORY or GLOB rather than a literal file: "
            + ", ".join(ineligible),
        )

    return FrozenRegionComparison(added, removed, non_scope_identical, True, "")


def _plan_is_grandfathered(
    text: str,
    *,
    state: Optional[Any] = None,
    doc: Optional[Any] = None,
) -> bool:
    """True when the plan's ``Scope-Paths`` is exactly the reserved ``grandfathered`` sentinel.

    Needed because :func:`_frozen_scope_paths` returns ``[]`` for BOTH a grandfathered plan and a plan
    with no ``Scope-Paths`` field at all, and the widening comparison must tell those apart from a plan
    that genuinely declares nothing.
    """
    from agent_workflows import ipd_lint as _lint
    from agent_workflows import ipd_schema as _schema

    parsed_doc = doc if doc is not None else _lint.parse(text, state=state)
    sp_value = parsed_doc.meta_fields.get(_schema.META_SCOPE_PATHS)
    if not sp_value:
        return False
    _paths, is_grandfathered, _errs = _schema.parse_scope_paths(sp_value)
    return bool(is_grandfathered)


def widening_is_acceptable(cmp_result: FrozenRegionComparison) -> bool:
    """THE accept condition, stated in ONE place so no caller can paraphrase it loosely.

    An additive widening is acceptable iff ALL of:

    * ``eligible`` - the receipt/plan shape was reasoned about and no added entry neuters the fence;
    * ``non_scope_identical`` - the substitution test proved nothing but scope changed;
    * ``not removed`` - no contract REDUCTION, including inside a mixed add-and-remove (E-05); and
    * ``added`` - there IS something added, so this never excuses a mismatch with no scope delta.

    A reason per added path is demanded SEPARATELY, by the finalize path, because this predicate is pure
    and knows nothing about the supplied ``--scope-reason`` map.
    """
    return bool(
        cmp_result.eligible
        and cmp_result.non_scope_identical
        and not cmp_result.removed
        and cmp_result.added
    )


# --------------------------------------------------------------------------------------
# The begin transaction
# --------------------------------------------------------------------------------------


def _baseline_ambiguity(
    repo_root: Path,
    scope_paths: List[str],
    *,
    isolated_baseline: bool = False,
) -> str:
    """Is this plan's frozen ``scope_paths`` content AMBIGUOUS in the baseline the turn will use?

    Returns the same three-way vocabulary as :func:`run_evidence.dirty_within` so ``begin``'s ordered
    checks are unchanged: ``"clean"``, ``"unversioned"`` (fail-closed), or a ``\\n``-joined list of the
    offending in-scope paths.

    Two baselines, selected by the CALLER because only the caller knows where the turn will run
    (lanetruth-02, 38pot-jir54):

      * ``isolated_baseline=False`` - the turn executes in THIS working tree, so the tree is the
        baseline and its in-scope uncommitted state is the ambiguity. This delegates to ``dirty_within``
        against ``repo_root`` exactly as ``begin`` always has.
      * ``isolated_baseline=True`` - the turn executes in a FRESH worktree cut at this repository's
        current commit (``worktree_lease.allocate_worktree`` runs ``git worktree add -b <branch> <path>
        <base_sha>``), whose tracked content therefore IS that commit. Uncommitted work in THIS tree
        cannot reach that lane and so cannot make its baseline ambiguous; measuring it would withhold
        authority over state the turn will never see. What CAN make a commit-shaped baseline ambiguous
        is the commit itself being unreadable, so that is what is measured. Git is still consulted (a
        non-repo still fails closed as ``unversioned``); this is a different measurement, not a skipped
        one.

    Note the asymmetry is deliberate and narrow: an isolated turn is NOT exempted from scope
    discipline. Its writes are still reconciled against the frozen ``scope_paths`` by ``finalize``, and
    an intervening commit touching an in-scope path is still refused there.
    """
    from agent_workflows.run_evidence import dirty_within

    if not isolated_baseline:
        return dirty_within(str(repo_root), scope_paths, _scope_match)
    if not scope_paths:
        return "clean"
    # Fail closed identically to dirty_within when git cannot speak for this tree: without a readable
    # commit there is no frozen base to cut a lane from, so the baseline IS ambiguous.
    rc, _out, _err = _git(repo_root, ["rev-parse", "--verify", "HEAD"])
    if rc != 0:
        return "unversioned"
    return "clean"


def begin(
    repo_root: Path,
    plan_path: Path,
    actor: str,
    *,
    timestamp: str,
    isolated_baseline: bool = False,
    run_id: Optional[str] = None,
    take_over: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> BeginResult:
    """Run the fail-closed pre-execution gate and, on success, write the atomic begin receipt.

    Ordered fail-closed checks (each leaves NO valid receipt on failure):
      0. worker-role check (wtiso-03 E-05 / lifegate 13sej-kiz72 E-02): a managed WORKER may not create
         lifecycle authority. Checked FIRST, before any actor check, gate, or receipt write;
      0b. plan-scoped holder check (lifegate 13sej-kiz72 E-03 / E-05 / E-07): refuses when another live
         run holds this plan or holder status is undeterminable;
      1. ``--actor`` is present, non-empty, and passes ``attention_contract.actor_refusal`` (the
         same shape finalize enforces, so a turn is never spent on an unfinalizable actor);
      2. the plan file exists and parses to a valid ``- Id:`` id6;
      3. the ``pre-execution`` lint disposition is ``conforming`` (else exit 1; an unrunnable lint or
         internal error is exit 2);
      4. the base HEAD is versioned and unambiguous (an unversioned/absent HEAD is refused);
      5. the plan requirements + ``Scope-Paths`` freeze successfully;
      6. the baseline is clean WITHIN this plan's frozen ``Scope-Paths`` (path-overlap rule,
         ipdgates-03 OQ-01): an uncommitted change to an in-scope path is refused, while disjoint
         uncommitted work elsewhere is IGNORED so a concurrent multi-agent workflow is not thrashed.
         The finalize scope reconciliation remains the enforcement point for the out-of-scope changes
         THIS execution owns (scopeattrib Order 01 aligned it with this same disjoint-unowned rule).
    Only when all pass is the receipt built and written atomically. Steps 5 and 6 are ordered so the
    baseline check can scope itself to the frozen ``Scope-Paths``.

    ``isolated_baseline`` (lanetruth-02, 38pot-jir54) selects WHICH BASELINE step 6 measures, separating
    "where the receipt lives" from "what the turn will actually execute against":

      * ``False`` (the default, and every non-isolated turn): the caller's own WORKING TREE at
        ``repo_root`` is the execution tree, so its in-scope uncommitted state genuinely does make the
        frozen base ambiguous and is refused, exactly as before. Behavior is unchanged.
      * ``True``: the caller declares the turn will execute in a FRESH worktree cut at the frozen base
        COMMIT (``git worktree add -b <branch> <path> <base_sha>``), not in this working tree. Such a
        tree's tracked content IS that commit and is clean by construction, so uncommitted work in
        THIS tree cannot make that baseline ambiguous and must not withhold execution authority. The
        commit-shaped baseline is measured instead (see :func:`_baseline_ambiguity`), which is a real
        measurement rather than a skipped check.

    ``isolated_baseline`` deliberately does NOT influence ``base_head``. The receipt's ``base_head`` is
    always captured from ``repo_root`` because finalize consumes it as a GIT REVISION
    (``_paths_changed_by_this_execution`` diffs ``base..HEAD``, and ``_intervening_commits_touching``
    re-diffs the same range); a lane's HEAD is not this tree's HEAD and is not even its ancestor, so
    sourcing both from one "execution tree" would silently corrupt the finalize delta.
    """
    from agent_workflows import ipd_lint as _lint
    from agent_workflows import ipd_schema as _schema
    from agent_workflows import run_freeze
    from agent_workflows.run_evidence import get_git_head

    # wtiso-03 E-05 / lifegate 13sej-kiz72 E-02: a managed WORKER may not create lifecycle authority.
    # Checked FIRST, before any actor check, gate, or receipt write, so a refused call has NO
    # side effect.
    if worker_role_active(os.environ if env is None else env):
        return BeginResult(
            EXIT_CANNOT_RUN,
            None,
            None,
            f"{LIFECYCLE_ROLE_ERROR} (refused: pre-execution begin receipt). The runner performs "
            "begin/finalize for this lane from the coordinator role; report your result instead "
            "(write the outcome file the prompt names) and let the driver transition the plan.",
            findings=(ROLLUP_REFUSED_WORKER_ROLE,),
        )

    # lifegate 13sej-kiz72 E-03 / E-05 / E-07: plan-scoped holder check. Sited immediately after the role gate.
    # FENCE (13sej-kiz72 E-05): The holder exception MUST come from the explicit `run_id` argument and
    # MUST NEVER be defaulted from `AW_RUN_ID` or any other environment variable. Both hosts export
    # `AW_RUN_ID` into the worker child environment for commit trailers; defaulting from the
    # environment would silently grant the worker the exception that D2 denies it.
    if take_over is not None and not take_over.strip():
        return BeginResult(
            EXIT_CANNOT_RUN,
            None,
            None,
            "--take-over requires a non-empty reason.",
        )

    take_over_data: Optional[Dict[str, Any]] = None
    plan_id_for_holder = _extract_plan_id(plan_path, repo_root=repo_root)
    if plan_id_for_holder:
        from agent_workflows import runner_shared as _rs

        holder_res = _rs.plan_holder(
            repo_root, plan_id_for_holder, exclude_run_id=run_id
        )
        if holder_res.verdict in (_rs.PLAN_HOLDER_HELD, _rs.PLAN_HOLDER_UNDETERMINABLE):
            if take_over and take_over.strip():
                take_over_data = {
                    "reason": take_over.strip(),
                    "overridden_run_id": holder_res.run_id,
                    "host": holder_res.host,
                }
            else:
                return BeginResult(
                    EXIT_CANNOT_RUN,
                    None,
                    None,
                    _format_plan_holder_refusal(
                        "pre-execution begin receipt", plan_id_for_holder, holder_res
                    ),
                    findings=(ROLLUP_REFUSED_PLAN_HELD,),
                )

    # 1. actor required (non-empty).
    if not actor or not actor.strip():
        return BeginResult(
            EXIT_CANNOT_RUN,
            None,
            None,
            "aw ipd begin requires a non-empty --actor <agent/model> (no execution authority "
            "without an attributed actor).",
        )
    actor = actor.strip()
    # 1b. The SAME actor shape finalize enforces, checked HERE, before any execution authority is
    # granted. Measured 2026-09-26: begin accepted `aw agy run model=Gemini 3.8 Flash (High)` and
    # finalize refused it, so every execute item in the run spent a full agent turn on work that
    # could not be finalized. Refusing at begin moves that failure to before the turn, where it is
    # free. It is the one shared validator, so begin and finalize cannot disagree.
    from agent_workflows import attention_contract as _ac

    _actor_problem = _ac.actor_refusal(actor)
    if _actor_problem is not None:
        return BeginResult(
            EXIT_CANNOT_RUN, None, None, f"aw ipd begin: {_actor_problem}"
        )

    # 2. plan file must exist and carry a valid id6.
    if not plan_path.is_file():
        return BeginResult(
            EXIT_CANNOT_RUN, None, None, f"plan file not found: {plan_path}"
        )
    try:
        plan_raw_bytes = plan_path.read_bytes()
        plan_text = plan_path.read_text(encoding="utf-8")
    except OSError as exc:
        return BeginResult(
            EXIT_CANNOT_RUN, None, None, f"cannot read plan file {plan_path}: {exc}"
        )
    plan_state = _resolve_plan_state(plan_path, plan_text, repo_root=repo_root)
    doc = _lint.parse(plan_text, state=plan_state, path=plan_path)
    plan_id = (doc.meta_fields.get("Id") or "").strip()
    if not plan_id or not _schema._core.is_valid_artifact_id(plan_id):
        return BeginResult(
            EXIT_CANNOT_RUN,
            None,
            None,
            f"plan {plan_path} has no valid artifact Id ('- Id:' handle); cannot bind a receipt."
            f" Add one with `aw ipd sync {plan_path} --apply` (it mints a repository-unique id6 and changes nothing else).",
        )

    rcpt_path = receipt_path_for(repo_root, plan_id)

    # 2b. Standing reusable IPD path/status alignment check (fail closed on mismatch).
    is_reusable_plan, reuse_bucket, reuse_state_status, reuse_doc_status = (
        _detect_reusable_plan(
            plan_path, plan_state=plan_state, doc=doc, plan_text=plan_text
        )
    )
    if is_reusable_plan:
        effective_reuse_status = reuse_state_status or reuse_doc_status
        mismatch_reasons: List[str] = []
        if reuse_bucket != "reusable":
            mismatch_reasons.append(
                f"expected bucket 'reusable', found {reuse_bucket!r}"
            )
        if effective_reuse_status != "reusable":
            mismatch_reasons.append(
                f"expected status 'reusable', found {effective_reuse_status!r}"
            )
        if (
            reuse_state_status is not None
            and reuse_doc_status is not None
            and reuse_state_status != reuse_doc_status
        ):
            mismatch_reasons.append(
                f"metadata log status {reuse_state_status!r} disagrees with mirror status {reuse_doc_status!r}"
            )
        if mismatch_reasons:
            detail = "; ".join(mismatch_reasons)
            return BeginResult(
                EXIT_FINDINGS,
                None,
                rcpt_path,
                f"[{FINDING_REUSE_SOURCE_STABLE}] Reusable IPD {plan_id} was mutated or moved "
                f"({detail}). Quarantine the instance, restore the standing source, then run: "
                f"aw <host> run {plan_id}",
                findings=(FINDING_REUSE_SOURCE_STABLE, detail),
            )

    # 3. pre-execution gate (invoke the linter; never reimplement it).
    try:
        lint_res = _lint.lint_file(plan_path, checkpoint="pre-execution")
    except Exception as exc:  # unrunnable/internal linter failure = cannot-run.
        return BeginResult(
            EXIT_CANNOT_RUN,
            None,
            rcpt_path,
            f"pre-execution lint could not run (treated as fail-closed): {exc}",
        )
    if not lint_res.passing:
        finding_lines = tuple(f"{d.code} {d.message}" for d in lint_res.diagnostics)
        return BeginResult(
            EXIT_FINDINGS,
            None,
            rcpt_path,
            f"pre-execution gate did NOT conform ({lint_res.disposition}); no receipt written. "
            "Repair the plan and re-run.",
            findings=finding_lines,
        )

    # 3b. Standing reusable IPD pre-instance dependency validation & satisfaction check.
    parsed_dep_tokens: List[str] = []
    if is_reusable_plan:
        from agent_workflows import check_engine as _ce
        from agent_workflows import runner_shared as _rs

        dep_drifts = _ce.evaluate_ipd_dependencies(
            repo_root,
            phase="pre-execution",
            plans=[(plan_path, plan_text)],
        )
        dep_errors = [
            d for d in dep_drifts if getattr(d, "severity", "error") == "error"
        ]
        if dep_errors:
            dep_err_lines = tuple(
                f"{getattr(d, 'rule', 'check.ipd-dep')} {getattr(d, 'detail', '')}".strip()
                for d in dep_errors
            )
            return BeginResult(
                EXIT_FINDINGS,
                None,
                rcpt_path,
                f"reusable IPD {plan_id} failed pre-instance dependency validation: "
                + "; ".join(dep_err_lines),
                findings=dep_err_lines,
            )

        dep_raw = (doc.meta_fields.get(_schema.META_ITEM_DEPENDENCIES) or "").strip()
        dep_edges, dep_ready, dep_err = _schema.parse_item_dependencies(dep_raw)
        if dep_err or not dep_ready:
            dep_problem = dep_err or "Item-Dependencies is unresolved"
            return BeginResult(
                EXIT_FINDINGS,
                None,
                rcpt_path,
                f"reusable IPD {plan_id} has invalid or unresolved Item-Dependencies: {dep_problem}",
                findings=(dep_problem,),
            )
        parsed_dep_tokens = [e.canonical() for e in dep_edges]
        set_id = (doc.meta_fields.get("Set") or "").strip()
        synthetic_item = {
            "id6": plan_id,
            "action": "execute",
            "dependencies": parsed_dep_tokens,
            "setid": set_id,
        }
        empty_state = {"repo": str(repo_root), "queue": []}
        deps_ok, unsatisfied_deps, dep_reasons = _rs.dependency_status_detailed(
            synthetic_item, empty_state
        )
        if not deps_ok:
            unsat_findings = tuple(
                f"{tok}: {dep_reasons.get(tok, 'dependency not satisfied')}"
                for tok in unsatisfied_deps
            )
            return BeginResult(
                EXIT_FINDINGS,
                None,
                rcpt_path,
                f"pre-instance dependencies for reusable IPD {plan_id} are not satisfied: "
                + "; ".join(unsat_findings),
                findings=unsat_findings,
            )

    # 4. unambiguous, versioned base HEAD.
    head = get_git_head(str(repo_root))
    if head == "unversioned":
        return BeginResult(
            EXIT_CANNOT_RUN,
            None,
            rcpt_path,
            "cannot capture a base HEAD (not a git repo, or git unavailable); baseline is "
            "ambiguous, refusing to issue a receipt.",
        )

    # 5. freeze requirements + Scope-Paths (BEFORE the baseline check, which scopes to these paths).
    try:
        frozen = run_freeze.freeze_requirements(
            _requirements_from_plan(plan_text, state=plan_state, doc=doc)
        )
    except ValueError as exc:
        return BeginResult(
            EXIT_CANNOT_RUN,
            None,
            rcpt_path,
            f"cannot freeze the plan's requirements/scope: {exc}",
        )

    # 6. baseline clean WITHIN this plan's frozen Scope-Paths (path-overlap rule, ipdgates-03 OQ-01).
    #    Disjoint uncommitted work elsewhere is intentionally ignored so a concurrent multi-agent
    #    workflow is not thrashed. Finalize's scope reconciliation still catches the out-of-scope
    #    changes THIS EXECUTION made (its commits since the frozen base, plus dirty paths it can be
    #    shown to own); since scopeattrib Order 01 it no longer demands a reason for a disjoint
    #    UNOWNED dirty path, which is exactly the rule applied here, so the two gates now agree.
    #    WHICH baseline is measured depends on `isolated_baseline` (lanetruth-02, 38pot-jir54): this tree
    #    when the turn will execute here, the frozen base COMMIT when it will execute in a fresh lane.
    scope_paths = _frozen_scope_paths(plan_text, state=plan_state, doc=doc)
    in_scope_dirty = _baseline_ambiguity(
        repo_root, scope_paths, isolated_baseline=isolated_baseline
    )
    if in_scope_dirty == "unversioned":
        return BeginResult(
            EXIT_CANNOT_RUN,
            None,
            rcpt_path,
            "cannot read the worktree status (not a git repo, or git unavailable); baseline is "
            "ambiguous, refusing to issue a receipt.",
        )
    if in_scope_dirty != "clean":
        offending = in_scope_dirty.replace("\n", ", ")
        measured = (
            "the frozen base commit this turn will execute against"
            if isolated_baseline
            else f"the working tree at {repo_root}"
        )
        return BeginResult(
            EXIT_CANNOT_RUN,
            None,
            rcpt_path,
            "refusing to begin: uncommitted changes to paths INSIDE this plan's Scope-Paths make "
            f"the frozen base ambiguous: {offending}. Measured baseline: {measured}. If those "
            "changes are YOURS, land or set them aside and re-run `aw ipd begin`. If they belong to "
            "another agent or human sharing this checkout, do NOT touch their work: either re-run "
            "this plan under worktree isolation, so the turn executes against a clean frozen base, "
            "or wait for the owning party to land it. (Uncommitted work on paths OUTSIDE this "
            "plan's Scope-Paths is allowed and does not block begin.)",
        )

    receipt: Dict[str, Any] = {
        "schema_version": RECEIPT_SCHEMA_VERSION,
        "kind": "ipd_begin_receipt",
        "plan_id": plan_id,
        "plan_path": _repo_relative(repo_root, plan_path),
        # Retained for readers/tests and for the legacy fallback, but NO LONGER the validity key.
        "plan_content_digest": plan_content_digest(plan_text),
        # The validity key as of schema v2 (wtiso-03 E-02, fixing 91dud-zak19): the frozen
        # requirements+scope contract, which a correct self-execution does not change.
        "frozen_region_digest": frozen_region_digest(plan_text, state=plan_state),
        "requirement_digest": frozen.requirement_digest,
        "scope_paths": _frozen_scope_paths(plan_text, state=plan_state, doc=doc),
        "base_head": head,
        "actor": actor,
        "timestamp": timestamp,
        "pre_execution": {
            "disposition": lint_res.disposition,
            "advisories": [f"{a.code} {a.message}" for a in lint_res.advisories],
        },
    }
    if is_reusable_plan:
        source_bytes_sha256 = hashlib.sha256(plan_raw_bytes).hexdigest()
        receipt["is_reusable"] = True
        receipt["source_path"] = _repo_relative(repo_root, plan_path)
        receipt["source_status"] = "reusable"
        receipt["source_bytes_sha256"] = source_bytes_sha256
        receipt["run_id"] = run_id
        receipt["item_dependencies"] = list(parsed_dep_tokens)
        receipt["dependencies_satisfied_at_start"] = True
    if take_over_data is not None:
        receipt["take_over"] = take_over_data

    # E-07 (61jex-fod77): preserve existing scope justifications and audit across recovery begins.
    existing_receipt = read_receipt(repo_root, plan_id)
    if existing_receipt and isinstance(existing_receipt, dict):
        if existing_receipt.get("scope_justifications") is not None:
            receipt["scope_justifications"] = existing_receipt["scope_justifications"]
        if existing_receipt.get("scope_justifications_audit") is not None:
            receipt["scope_justifications_audit"] = existing_receipt[
                "scope_justifications_audit"
            ]

    # Atomic write - an interrupted write leaves no valid receipt.
    _atomic_write_json(rcpt_path, receipt)

    # revsteps2 Order 01 (79rov-coh11 E-04, spec 34var-nim29 Section 11.2 / MD-10):
    # advisory citation check at execution start; never fails closed or alters exit 0.
    citation_advisories: Tuple[str, ...] = ()
    try:
        from agent_workflows import citation_resolver as _cr

        _cit_results = _cr.resolve_file(repo_root, plan_path)
        citation_advisories = tuple(
            f"{r.entry.source_path}:{r.entry.line}: [{r.status_label}] {r.entry.raw} ({r.detail})"
            for r in _cit_results
            if r.status != _cr.STATUS_OK
        )
    except Exception:
        citation_advisories = ()

    return BeginResult(
        EXIT_OK,
        receipt,
        rcpt_path,
        f"begin receipt written for {plan_id} at base {head[:12]} (actor {actor}).",
        citation_advisories=citation_advisories,
    )


def refreeze_receipt(
    repo_root: Path, plan_path: Path, *, actor: str, reason: str, timestamp: str
) -> Tuple[bool, str]:
    """Re-freeze an EXISTING begin receipt to the plan as it stands NOW, keeping its ``base_head``.

    The DRIVER's half of the justify-or-undo loop (maintainer ruling 2026-09-27). When finalize
    refuses a receipt as STALE, the runner hands the item back to the agent with the findings; the
    agent either restores the original text or keeps the change and records why. Before that
    correction turn is finalized, the driver calls this so finalize compares against the plan the
    agent chose to defend rather than against the one it changed.

    WHY NOT JUST RE-RUN ``begin``, which would also rewrite the digest: ``begin`` records the CURRENT
    HEAD as ``base_head``, and finalize attributes changed paths by ``base_head..HEAD``. In a lane that
    has already committed its work, a fresh ``begin`` would therefore make every path the item changed
    INVISIBLE to the scope reconciliation. So this keeps ``base_head``, ``actor`` and the original
    timestamp, rewrites only the digests and ``scope_paths``, and appends an auditable
    ``refrozen`` record carrying the previous digests and the reason, so the change is never silent.

    Returns ``(ok, detail)``. Refuses (``ok=False``) when no receipt exists, because re-freezing is only
    meaningful for a plan the driver already began.
    """
    from agent_workflows import ipd_lint as _lint
    from agent_workflows import run_freeze

    try:
        plan_text = plan_path.read_text(encoding="utf-8")
    except OSError as exc:
        return False, f"could not read plan {plan_path}: {exc}"
    plan_state = _resolve_plan_state(plan_path, plan_text, repo_root=repo_root)
    doc = _lint.parse(plan_text, state=plan_state, path=plan_path)
    plan_id = (doc.meta_fields.get("Id") or "").strip()
    if not plan_id:
        return (
            False,
            f"plan {plan_path} has no '- Id:'; cannot locate its receipt."
            f" Add one with `aw ipd sync {plan_path} --apply` (it mints a repository-unique id6 and changes nothing else).",
        )
    rcpt_path = receipt_path_for(repo_root, plan_id)
    try:
        receipt = json.loads(rcpt_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False, f"no readable begin receipt at {rcpt_path} to re-freeze"
    try:
        frozen = run_freeze.freeze_requirements(
            _requirements_from_plan(plan_text, state=plan_state, doc=doc)
        )
    except ValueError as exc:
        return False, f"the plan's requirements could not be frozen: {exc}"
    previous = {
        "plan_content_digest": receipt.get("plan_content_digest"),
        "frozen_region_digest": receipt.get("frozen_region_digest"),
        "requirement_digest": receipt.get("requirement_digest"),
        "scope_paths": receipt.get("scope_paths"),
    }
    receipt["plan_content_digest"] = plan_content_digest(plan_text)
    receipt["frozen_region_digest"] = frozen_region_digest(plan_text, state=plan_state)
    receipt["requirement_digest"] = frozen.requirement_digest
    receipt["scope_paths"] = _frozen_scope_paths(plan_text, state=plan_state, doc=doc)
    receipt.setdefault("refrozen", []).append(
        {"at": timestamp, "actor": actor, "reason": reason, "previous": previous}
    )
    _atomic_write_json(rcpt_path, receipt)
    return (
        True,
        f"begin receipt re-frozen for {plan_id} (base_head kept); reason: {reason}",
    )


def record_scope_reasons(
    repo_root: Path,
    plan_id: str,
    reasons: Dict[str, str],
    *,
    timestamp: Optional[str] = None,
) -> Tuple[bool, str]:
    """Merge commit-time scope justifications into the plan's EXISTING begin receipt.

    Keeps ``base_head`` untouched, merges ``reasons`` into the additive
    ``scope_justifications`` key, appends an auditable entry to
    ``scope_justifications_audit``, and writes via ``_atomic_write_json`` at
    ``receipt_path_for(repo_root, plan_id)``.

    Returns ``(ok, detail)``. If no readable receipt exists, returns ``(False, reason)``
    without creating a new receipt (never mints execution authority).
    """
    if not plan_id:
        return False, "no plan_id provided"
    rcpt_path = receipt_path_for(repo_root, plan_id)
    try:
        receipt = json.loads(rcpt_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False, f"no readable begin receipt at {rcpt_path}"

    if not isinstance(receipt, dict):
        return False, f"invalid receipt format at {rcpt_path}"

    # base_head is kept untouched: a fresh begin would make already-committed paths
    # invisible to scope reconciliation.
    current_reasons = receipt.setdefault("scope_justifications", {})
    if not isinstance(current_reasons, dict):
        current_reasons = {}
        receipt["scope_justifications"] = current_reasons

    from datetime import datetime, timezone

    ts = timestamp or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    audit_entries = []
    for path, reason in sorted(reasons.items()):
        previous_reason = current_reasons.get(path)
        current_reasons[path] = reason
        audit_entries.append(
            {
                "path": path,
                "reason": reason,
                "previous_reason": previous_reason,
                "timestamp": ts,
            }
        )

    receipt.setdefault("scope_justifications_audit", []).extend(audit_entries)
    _atomic_write_json(rcpt_path, receipt)
    return (
        True,
        f"recorded {len(reasons)} scope reason(s) in begin receipt for {plan_id}",
    )


def scope_reasons_from_receipt(
    receipt: Optional[Mapping[str, Any]],
) -> Dict[str, str]:
    """Extract non-empty, exact normalized per-path scope justifications from a begin receipt.

    Returns ``{}`` when ``receipt`` or ``receipt.get("scope_justifications")`` is not a
    ``Mapping``. Skips any entry whose key or value is not a ``str`` (avoiding stringifying
    ``None`` to ``"None"``), whose normalized path is empty, or whose value is blank after
    stripping whitespace. Keys are normalized via :func:`_normalize_reconcile_rel_path` without
    expanding globs or directories, and non-empty reason strings are preserved verbatim.
    """
    if not isinstance(receipt, Mapping):
        return {}
    justifications = receipt.get("scope_justifications")
    if not isinstance(justifications, Mapping):
        return {}
    out: Dict[str, str] = {}
    for key, value in justifications.items():
        if not isinstance(key, str) or not isinstance(value, str):
            continue
        normalized_path = _normalize_reconcile_rel_path(key.strip())
        if not normalized_path or not value.strip():
            continue
        out[normalized_path] = value
    return out


def read_scope_reasons(repo_root: Path, plan_id: str) -> Dict[str, str]:
    """Read commit-time scope justifications recorded in the begin receipt for ``plan_id``."""
    return scope_reasons_from_receipt(read_receipt(repo_root, plan_id))


def record_allocated_lane(
    repo_root: Path,
    plan_id: str,
    branch: str,
    lane_id: str,
    base_commit: str,
    disposition: str = "created",
    *,
    recorded_at: Optional[str] = None,
) -> Tuple[bool, str]:
    """Record an allocated lane mapping onto the plan's EXISTING begin receipt (65cew-woy62 `69sar-dic27` E-02).

    WHY AN UPDATE AND NOT A ``begin`` PARAMETER:
    ``runner_shared.execute_item_core`` calls ``driver_begin`` BEFORE ``allocate_isolation_worktree``
    on the self-finalize path, so no lane exists when the receipt is issued and ``begin`` has nothing
    to record.

    HAZARD AND COMPOSITION:
    Inference by branch name was the second measured instance of the reconstruct-a-branch-name
    hazard documented in :func:`worktree_lease.enumerate_lane_candidates` ("SECOND INSTANCE OF
    RECONSTRUCT-A-BRANCH-NAME HAZARD"). Candidate enumeration repaired the canonical-name
    reconstruction, but still misattributes in F-13 shapes (an abandoned sibling holding work beats
    a live lane that has none yet, and a reused low attempt number loses to an abandoned higher one).
    Recording the allocated lane identity directly on the begin receipt turns "which lane" into a
    recorded fact. The recorded route serves receipts written after this change; candidate
    enumeration remains the fallback for pre-existing receipts and for lanes allocated without a
    receipt (such as ``aw work begin`` leases).

    PROHIBITION:
    Leaves ``base_head``, ``plan_content_digest``, ``frozen_region_digest``, ``requirement_digest``,
    and ``scope_paths`` completely untouched: disturbing ``base_head`` would make committed paths
    invisible to finalize scope reconciliation.

    FAIL-SAFE:
    Returns ``(ok, detail)``. Refuses (``ok=False``) when no readable receipt exists without raising,
    so recording metadata on the runner's happy path can never fail a turn. Writes atomically via
    ``_atomic_write_json``.
    """
    if not plan_id:
        return False, "no plan_id provided"
    rcpt_path = receipt_path_for(repo_root, plan_id)
    try:
        receipt = json.loads(rcpt_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False, f"no readable begin receipt at {rcpt_path}"

    if not isinstance(receipt, dict):
        return False, f"invalid receipt format at {rcpt_path}"

    from datetime import datetime, timezone

    ts = recorded_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    receipt["lane"] = {
        "branch": branch,
        "lane_id": lane_id,
        "base_commit": base_commit,
        "disposition": disposition,
        "recorded_at": ts,
    }
    _atomic_write_json(rcpt_path, receipt)
    return True, f"recorded allocated lane {branch} in begin receipt for {plan_id}"


def _repo_relative(repo_root: Path, path: Path) -> str:
    """Return ``path`` relative to ``repo_root`` (POSIX).

    Delegates to :func:`artifact_core.repo_relative_posix` (IPD ``90bov-cak69``).
    The returned path is an IDENTITY key (``plan_rel`` feeds ``repo_root / plan_rel``,
    ``coord.path / plan_rel``, ``git checkout HEAD -- plan_rel``, and the owned commit paths)
    which is only sound for an in-root path; companion/external plans resolve their git
    ownership and relative path through :func:`_plan_storage_context`.
    """
    return repo_relative_posix(path, repo_root)


class _PlanStorage(NamedTuple):
    """Ownership and git-commit target for a plan relative to ``repo_root``.

    Modes:
      * ``"in-tree"``: under ``repo_root`` (not a staged companion lane copy). Lifecycle git
        operations run on ``repo_root``.
      * ``"companion-lane-staged"``: ``repo_root`` has an external ``project_records_dir`` and
        ``plan_path`` is a lane-local copy under ``repo_root / ".aw" / "records"``. Finalize
        updates and moves on disk inside the lane without committing to the target branch so
        ``integrate_lane_branch`` can route the executed plan to the companion repo on merge.
      * ``"companion-git"``: under ``project_records_dir(repo_root)`` (outside ``repo_root``)
        inside a companion git repository (``record_git_root``). Code scope auditing runs on
        ``repo_root`` while lifecycle commits run on ``git_root``.
      * ``"external-unversioned"``: under ``project_records_dir(repo_root)`` outside any git
        repository (for example ``AW_HOME``). Lifecycle updates and moves on disk directly.
      * ``"outside"``: outside both ``repo_root`` and ``project_records_dir(repo_root)``.
    """

    owned: bool
    mode: str
    git_root: Optional[Path]
    plan_git_rel: str


def _is_subpath(child: Path, parent: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except (ValueError, OSError):
        return False


def _plan_storage_context(repo_root: Path, plan_path: Path) -> _PlanStorage:
    """Classify where ``plan_path`` lives relative to ``repo_root`` and its records backend."""
    from agent_workflows import project_context as _pc

    root_res = Path(repo_root).resolve()
    plan_res = Path(plan_path).resolve()
    try:
        records_dir = _pc.project_records_dir(repo_root).resolve()
    except Exception:
        records_dir = (root_res / ".aw" / "records").resolve()

    external_records = not _is_subpath(records_dir, root_res)

    try:
        rel_in_repo = plan_res.relative_to(root_res).as_posix()
    except ValueError:
        rel_in_repo = None

    if rel_in_repo is not None:
        if external_records and (
            rel_in_repo == ".aw/records" or rel_in_repo.startswith(".aw/records/")
        ):
            return _PlanStorage(True, "companion-lane-staged", None, rel_in_repo)
        return _PlanStorage(True, "in-tree", repo_root, rel_in_repo)

    if external_records and _is_subpath(plan_res, records_dir):
        try:
            comp_git = _pc.record_git_root(plan_res)
        except Exception:
            comp_git = None
        if comp_git is not None and _is_subpath(plan_res, comp_git):
            comp_root = comp_git.resolve()
            comp_rel = plan_res.relative_to(comp_root).as_posix()
            return _PlanStorage(True, "companion-git", comp_root, comp_rel)
        return _PlanStorage(
            True, "external-unversioned", None, _repo_relative(repo_root, plan_path)
        )

    return _PlanStorage(False, "outside", None, _repo_relative(repo_root, plan_path))


def _resolve_staged_companion_lane_plan(repo_root: Path, plan_path: Path) -> Path:
    """Resolve a companion plan to its staged writable copy inside an isolated lane worktree.

    When an isolated lane stages a companion plan under ``repo_root / ".aw" / "records"`` (marked
    by ``.aw/state/companion-staged-baseline.json``), selector resolution against ``repo_root``
    still finds the untouched source file in the companion records root. This read-only resolver
    maps that companion source path to the lane's staged copy (either in its staged disposition
    or already moved to ``executed/`` inside the lane) without staging or overwriting anything.
    """
    from agent_workflows import project_context as _pc

    baseline_path = Path(repo_root) / ".aw" / "state" / "companion-staged-baseline.json"
    if not baseline_path.is_file():
        return plan_path

    root_res = Path(repo_root).resolve()
    plan_res = Path(plan_path).resolve()
    if _is_subpath(plan_res, root_res):
        return plan_path

    try:
        records_dir = _pc.project_records_dir(repo_root).resolve()
    except Exception:
        return plan_path
    if _is_subpath(records_dir, root_res) or not _is_subpath(plan_res, records_dir):
        return plan_path

    rel = plan_res.relative_to(records_dir)
    staged = Path(repo_root) / ".aw" / "records" / rel
    if staged.is_file():
        return staged

    if rel.parts and rel.parts[0] == "plans" and len(rel.parts) >= 3:
        tail = Path(*rel.parts[2:])
        staged_exec = Path(repo_root) / ".aw" / "records" / "plans" / "executed" / tail
        if staged_exec.is_file():
            return staged_exec
        flat_exec = (
            Path(repo_root) / ".aw" / "records" / "plans" / "executed" / plan_path.name
        )
        if flat_exec.is_file():
            return flat_exec

    return plan_path


def _normalize_finalize_diff_path(raw: str) -> str:
    """Normalize a git diff path to repo-relative POSIX form without leading './'."""
    p = raw.replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    return p


def _compute_finalize_changed_paths(
    repo_root: Path,
    base_head: str,
    *,
    plan_rel: str,
    plan_id: str,
    exclude_paths: Collection[str],
) -> Tuple[Optional[List[Dict[str, str]]], Optional[str]]:
    """Compute sorted ``op: finalize`` ``changed_paths`` from ``base_head..HEAD`` with rename detection.

    Verifies that ``base_head`` resolves to a real git commit and fails closed (returning
    ``(None, error)``) if the commit is missing/unreadable or ``git diff`` exits nonzero,
    rather than inventing an empty list. Excludes ``exclude_paths`` (the plan's pending and
    executed ``.md`` paths) and the plan's own metadata log via :func:`is_own_meta_log_path`
    across both ``path`` and ``from_path``.
    """
    base = (base_head or "").strip()
    if not base or base == "unversioned":
        return None, "missing or unversioned base commit"

    rc_v, _out_v, err_v = _git(
        repo_root, ["rev-parse", "--verify", f"{base}^{{commit}}"]
    )
    if rc_v != 0:
        detail = err_v.strip() or f"git rev-parse exited {rc_v}"
        return None, f"base commit {base!r} is not a valid git commit ({detail})"

    rc_d, out_d, err_d = _git(
        repo_root,
        [
            "-c",
            "core.quotepath=false",
            "-c",
            "diff.renames=true",
            "diff",
            "--name-status",
            "-M",
            "-z",
            f"{base}..HEAD",
        ],
    )
    if rc_d != 0:
        detail = err_d.strip() or f"git diff exited {rc_d}"
        return (
            None,
            f"git diff --name-status -M -z {base}..HEAD failed ({detail})",
        )

    excluded_norm: Set[str] = {
        _normalize_finalize_diff_path(p) for p in exclude_paths if p
    }

    def _is_excluded(path_str: str) -> bool:
        return path_str in excluded_norm or is_own_meta_log_path(
            path_str, plan_rel, plan_id=plan_id
        )

    if not out_d:
        return [], None

    tokens = out_d.split("\0")
    entries_by_path: Dict[str, Dict[str, str]] = {}
    idx = 0
    n_tok = len(tokens)
    while idx < n_tok:
        status_tok = tokens[idx]
        if not status_tok:
            idx += 1
            continue
        code = status_tok[0]
        if code in ("R", "C"):
            if idx + 2 >= n_tok:
                return (
                    None,
                    f"malformed git diff -z record for status {status_tok!r}",
                )
            from_norm = _normalize_finalize_diff_path(tokens[idx + 1])
            to_norm = _normalize_finalize_diff_path(tokens[idx + 2])
            idx += 3
            if (
                not to_norm
                or _is_excluded(to_norm)
                or (from_norm and _is_excluded(from_norm))
            ):
                continue
            if code == "R" and from_norm and from_norm != to_norm:
                entries_by_path[to_norm] = {
                    "path": to_norm,
                    "change": "renamed",
                    "from_path": from_norm,
                }
            elif code == "R":
                entries_by_path[to_norm] = {"path": to_norm, "change": "modified"}
            else:
                entries_by_path[to_norm] = {"path": to_norm, "change": "added"}
        else:
            if idx + 1 >= n_tok:
                return (
                    None,
                    f"malformed git diff -z record for status {status_tok!r}",
                )
            path_norm = _normalize_finalize_diff_path(tokens[idx + 1])
            idx += 2
            if not path_norm or _is_excluded(path_norm):
                continue
            if code == "A":
                change = "added"
            elif code in ("M", "T"):
                change = "modified"
            elif code == "D":
                change = "deleted"
            else:
                return (
                    None,
                    f"unsupported git diff status {status_tok!r} for {path_norm!r}",
                )
            entries_by_path[path_norm] = {"path": path_norm, "change": change}

    changed_paths = [entries_by_path[p] for p in sorted(entries_by_path)]
    return changed_paths, None


def _collect_prior_turn_seqs(meta_log_path: Optional[Path]) -> List[int]:
    """Read sorted unique ``seq`` integers for prior ``op: turn`` events directly from JSONL.

    Reads ``<records_root>/meta/<plan_id>.jsonl`` line-by-line without opening
    ``.aw/state/index.db`` so finalize never triggers cross-worktree cache scans.
    Returns ``[]`` when the log file is absent or contains no ``op: turn`` events.
    """
    if meta_log_path is None or not meta_log_path.is_file():
        return []
    seqs: Set[int] = set()
    try:
        raw = meta_log_path.read_text(encoding="utf-8")
    except OSError:
        return []
    for line in raw.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        try:
            ev = json.loads(stripped)
        except ValueError:
            continue
        if not isinstance(ev, dict) or ev.get("op") != "turn":
            continue
        seq = ev.get("seq")
        if isinstance(seq, int) and not isinstance(seq, bool) and seq >= 1:
            seqs.add(seq)
    return sorted(seqs)


def _build_finalize_transition_inputs(
    actor: str,
    message: str,
    evidence: Dict[str, Any],
    *,
    run_id: Optional[str] = None,
    plan_text: Optional[str] = None,
    plan_path: Optional[Path] = None,
    plan_state: Any = None,
    meta_log_path: Optional[Path] = None,
    verifier_verdict: str = "not-checked",
    decided_by: str = "human",
    decision: str = "verified",
) -> Tuple[Any, Optional[List[Dict[str, Any]]]]:
    """Build the `status_set` args namespace and ``op: finalize`` event for finalize transitions."""
    import argparse

    from agent_workflows import artifact_meta as _am
    from agent_workflows import status_set as _ss

    extra_events: Optional[List[Dict[str, Any]]] = None
    if evidence.get("transition") == "orchestrator-rollup":
        evidence["finalize_scope_fields"] = None
    else:
        scope_recon = evidence.get("scope_reconciliation", {}) or {}
        recon_reasons = scope_recon.get("reasons", {}) or {}
        widened_set = set(scope_recon.get("widened_paths", []) or [])
        out_of_scope_paths = [
            {"path": p, "reason": str(recon_reasons[p])}
            for p in sorted(recon_reasons)
            if p not in widened_set
        ]
        widened_paths = [
            {"path": p, "reason": str(recon_reasons.get(p, ""))}
            for p in sorted(widened_set)
        ]
        scope_result = (
            "exceeded"
            if out_of_scope_paths
            else ("widened" if widened_paths else "within")
        )
        scope_fields: Dict[str, Any] = {
            "scope_result": scope_result,
            "out_of_scope_paths": out_of_scope_paths,
            "widened_paths": widened_paths,
        }
        evidence["finalize_scope_fields"] = scope_fields

        raw_items = _am.extract_plan_items_from_text(
            plan_text or "",
            state=plan_state,
            path=plan_path,
        )
        finalize_items: List[Dict[str, Any]] = []
        for row in raw_items:
            if row.get("item_kind") == "execution":
                finalize_items.append(
                    {
                        "item_id": row["item_id"],
                        "item_kind": "execution",
                        "execution_state": row.get("execution_state") or "pending",
                    }
                )
            else:
                ev_present = bool(row.get("evidence_present"))
                ev_digest = row.get("evidence_digest") if ev_present else None
                finalize_items.append(
                    {
                        "item_id": row["item_id"],
                        "item_kind": "validation",
                        "validates": list(row.get("validates") or []),
                        "result": row.get("result") or "pending",
                        "verification": {
                            "evidence_present": ev_present,
                            "evidence_digest": ev_digest,
                            "verifier_verdict": verifier_verdict,
                            "decided_by": decided_by,
                            "decision": decision,
                        },
                    }
                )

        prior_turns = _collect_prior_turn_seqs(meta_log_path)
        finalize_changed_paths = [
            dict(entry) for entry in (evidence.get("finalize_changed_paths") or [])
        ]
        extra_events = [
            {
                "op": "finalize",
                "changed_paths": finalize_changed_paths,
                "scope_result": scope_result,
                "out_of_scope_paths": out_of_scope_paths,
                "widened_paths": widened_paths,
                "items": finalize_items,
                "turns": prior_turns,
            }
        ]

    evidence["finalize_actor"] = _ss._build_event_actor(
        actor, default_tool="aw ipd finalize", run_id=run_id
    )
    ns = argparse.Namespace(actor=actor, message=message, by_human=False, run_id=run_id)
    # The effective loosening overrides from the lifecycle policy gate, so the transition event
    # carries the structured `policy-allow` token; the message already carries the note.
    ns.lifecycle_policy_effective_overrides = list(
        (evidence.get("lifecycle_policy") or {}).get("effective_overrides") or ()
    )
    return ns, extra_events


# --------------------------------------------------------------------------------------
# The finalize transaction (Order 93quh-zoq35): atomic terminal transition + scope comparison
# --------------------------------------------------------------------------------------


class FinalizeResult(NamedTuple):
    """The outcome of an `aw ipd finalize` attempt.

    ``exit_code`` follows the shared 0/1/2 convention. ``commit`` is the lifecycle commit hash on
    success. ``evidence`` carries the captured pre-execution/pre-transition/post-transition gate
    outputs and the scope comparison. ``findings`` lists refusal reasons.
    """

    exit_code: int
    commit: Optional[str]
    message: str
    evidence: Dict[str, Any] = {}
    findings: Tuple[str, ...] = ()


def _git(
    repo_root: Path,
    args: List[str],
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Tuple[int, str, str]:
    """Run a git command in ``repo_root``; return (returncode, stdout, stderr).

    Delegates to the single canonical git-subprocess runner in ``git_commit_helper`` (the shared
    "commit-what-I-changed" leaf) so there is exactly one git wrapper across the codebase.
    """
    from .git_commit_helper import (
        _git as _shared_git,
        call_git_with_env as _call_git,
    )

    if env is not None:
        return _call_git(_shared_git, repo_root, args, env)
    return _shared_git(repo_root, args)


class ChangedPathSources(NamedTuple):
    """The two SOURCES of "paths this execution changed", kept apart by OWNERSHIP EVIDENCE.

    They are not interchangeable, which is why they are no longer collapsed at the point of
    collection (scopeattrib Order 01, 47wew-dam97 E-01):

    * ``committed`` - `git diff --name-only --no-renames <base>..HEAD`. A commit EXISTS for each of
      these paths, so the change is durably attributable (to *someone*: see the honest bound below).
      Rename detection is disabled (`--no-renames`) so both the deleted source path and the added
      destination path of a `git mv` are emitted; literal file, directory, and glob `Scope-Paths`
      entries whose tracked files were moved away therefore count as modified rather than
      `in_scope_unmodified`.
    * ``working_tree`` - `git status --porcelain --no-renames --untracked-files=all` (staged +
      unstaged + untracked). Passing `--untracked-files=all` makes Git expand new untracked
      directories into individual repo-relative file paths while honoring `.gitignore` (so
      gitignored files such as `__pycache__/*.pyc` inside new directories are omitted). Rename
      detection is disabled so staged renames emit separate `D  <old>` and `A  <new>` rows (with
      defensive parsing for any `R` rename pair containing ` -> `), including rename source paths
      while keeping copy (`C`) sources unmarked. Carries NO author at all. In a SHARED checkout a
      concurrent agent's dirty file is indistinguishable from this execution's own, which is the
      whole defect scopeattrib Order 01 fixes.

    HONEST BOUND: ``committed`` is attributable to a COMMIT, not to an AGENT. Every agent in a
    shared checkout may commit under one git identity, so this split does NOT let finalize tell a
    co-worker's commit from its own.

    WHAT SCOPEATTR `70fuq-nos46` DID ABOUT THAT BOUND, since Order 01 left it open (historically
    tracked in backlog `18hik-vey30`): it does not lift it, and no honest reading of git can. Instead it
    uses the one thing a commit DOES record, the COMMIT BOUNDARY, to decide whether a committed path
    belongs to this execution's work (see :func:`_execution_cohesive_committed_paths`). That is a
    heuristic with a stated cost, not the proof a commit trailer gives: the trailer fix has landed
    (`43yiy-kow46`, read via :func:`_trailer_owned_committed_paths`) and is consulted ahead of cohesion,
    while cohesion remains the fallback for untrailered and foreign commits.
    """

    committed: Tuple[str, ...]
    working_tree: Tuple[str, ...]

    def union(self) -> List[str]:
        """The sorted union - byte-identical to the pre-split ``_paths_changed_by_this_execution``."""
        return sorted(set(self.committed) | set(self.working_tree))


def _changed_path_sources(repo_root: Path, base_head: str) -> ChangedPathSources:
    """Collect the committed and working-tree change sources SEPARATELY (no union here).

    Working-tree discovery uses ``git status --porcelain --no-renames --untracked-files=all`` so
    Git expands untracked directories into individual repo-relative file paths while honoring
    ``.gitignore``. Includes git rename source paths (via ``--no-renames`` and defensive ``R`` vs
    ``C`` porcelain parsing) so literal file, directory, and glob ``Scope-Paths`` entries whose
    tracked files were moved away count as modified rather than ``in_scope_unmodified``. See
    :class:`ChangedPathSources` for why the two halves must stay distinguishable.
    """
    committed: set = set()
    rc, out, _err = _git(
        repo_root, ["diff", "--name-only", "--no-renames", f"{base_head}..HEAD"]
    )
    if rc == 0:
        committed.update(ln.strip() for ln in out.splitlines() if ln.strip())
    working_tree: set = set()
    rc, out, _err = _git(
        repo_root, ["status", "--porcelain", "--no-renames", "--untracked-files=all"]
    )
    if rc == 0:
        for ln in out.splitlines():
            # porcelain: 'XY <path>' or (defensively) 'XY <old> -> <new>' for renames/copies.
            status_xy = ln[:2] if len(ln) > 3 else ""
            body = ln[3:] if len(ln) > 3 else ln.strip()
            if " -> " in body:
                src_raw, dst_raw = body.split(" -> ", 1)
                src_p = src_raw.strip().strip('"')
                dst_p = dst_raw.strip().strip('"')
                if "R" in status_xy:
                    if src_p:
                        working_tree.add(src_p)
                    if dst_p:
                        working_tree.add(dst_p)
                elif "C" in status_xy:
                    if dst_p:
                        working_tree.add(dst_p)
                else:
                    if dst_p:
                        working_tree.add(dst_p)
            else:
                p = body.strip().strip('"')
                if p:
                    working_tree.add(p)
    return ChangedPathSources(tuple(sorted(committed)), tuple(sorted(working_tree)))


def _paths_changed_by_this_execution(repo_root: Path, base_head: str) -> List[str]:
    """Repo-relative paths this execution changed: committed since base + current working tree.

    Union of `git diff --name-only --no-renames <base>..HEAD` (commits made since the frozen base)
    and `git status --porcelain --no-renames --untracked-files=all` (staged + unstaged + untracked
    working-tree changes, with Git expanding untracked directories into individual file paths while
    honoring `.gitignore`). This is the set of paths the CURRENT worktree presents relative to the
    frozen base.

    IT IS A TIME WINDOW, NOT AN ATTRIBUTION, and callers must not read it as one. In a shared
    checkout the range ``base..HEAD`` also contains every concurrent agent's commit, and the porcelain
    also contains their dirty files, so this set OVERSTATES what this execution produced. It said so
    itself before scopeattr `70fuq-nos46` ("unrelated concurrent commits on disjoint paths are handled by
    the intervening-commit collision check, not here"), and that concession was the defect: MEASURED
    2026-09-07, finalizing `78jim-foc28` demanded ten scope reasons of which eight were other agents'
    commits. Attribution now happens where the two halves are still distinguishable, using
    :func:`_changed_path_sources` plus :func:`_working_tree_path_is_owned` and
    :func:`_execution_cohesive_committed_paths`.

    Kept as the UNION-returning surface, unchanged in SHAPE and in VALUE, so every existing caller
    (notably ``check_engine.check_scope_drift``, which wants the broad time window and is deliberately
    NOT ownership-filtered) is unaffected. Callers that must distinguish the two halves by ownership
    evidence use :func:`_changed_path_sources` instead.
    """
    return _changed_path_sources(repo_root, base_head).union()


#: The legacy roots `aw migrate-layout` moves into `.aw/` (`layout_migration._LEGACY_LEFTOVER_ROOTS`).
_LAYOUT_LEGACY_ROOTS = (".agents/", "workflow-artifacts/")


def _pure_layout_renames(repo_root: Path, base_head: str) -> FrozenSet[str]:
    """Both endpoints of every PURE layout-migration rename in ``base..HEAD`` (legacyfin `75wun-hin58`).

    A pure rename is one git reports at 100% similarity (`R100`, asked for with
    `--find-renames=100%`) whose source is under a legacy root and whose destination is under `.aw/`.
    That is the shape `aw migrate-layout` produces and nothing else is excused: a rename that also
    changed content falls below 100% and is reported as a modification, so it is judged as usual.
    Returns an empty set when git cannot answer (fail closed: nothing is excused).
    """

    rc, out, _err = _git(
        repo_root,
        [
            "diff",
            "--name-status",
            "-M",
            "--find-renames=100%",
            f"{base_head}..HEAD",
        ],
    )
    if rc != 0:
        return frozenset()
    found: set = set()
    for ln in out.splitlines():
        parts = ln.split("\t")
        if len(parts) != 3 or parts[0] != "R100":
            continue
        src, dst = parts[1], parts[2]
        if src.startswith(_LAYOUT_LEGACY_ROOTS) and dst.startswith(".aw/"):
            found.update((src, dst))
    return frozenset(found)


def _intervening_commits_touching(
    repo_root: Path, base_head: str, scope_paths: List[str]
) -> List[str]:
    """Paths inside ``scope_paths`` that an intervening commit (base..HEAD) modified.

    Per OQ-01 rule (b): a commit made SINCE the frozen base that touched a path INSIDE the plan's
    Scope-Paths is a same-file collision (another actor edited this plan's declared territory), which
    finalize must refuse. Returns the offending in-scope paths (empty when none / no allowlist).
    """
    if not scope_paths:
        return []
    rc, out, _err = _git(
        repo_root, ["diff", "--name-only", "--no-renames", f"{base_head}..HEAD"]
    )
    if rc != 0:
        return []
    committed = [ln.strip() for ln in out.splitlines() if ln.strip()]
    hits = [p for p in committed if any(_scope_match(p, pat) for pat in scope_paths)]
    return sorted(set(hits))


class CommittedAttribution(NamedTuple):
    """What COMMIT COHESION could establish about the committed half. See the helper below.

    ``anchored`` is the FAIL-CLOSED switch and is the reason this is a pair rather than a bare set. It
    is True only when at least one commit in ``base..HEAD`` touched a declared path, i.e. when this
    execution has a recognizable commit footprint at all. When it is False the caller must NOT filter
    the committed half: an empty ``paths`` would otherwise mean "nothing is owned", which would excuse
    EVERY committed path on no evidence whatsoever, the exact inversion of what this is for.
    """

    anchored: bool
    paths: FrozenSet[str]


def _run_record_committed_paths(
    repo_root: Path, id6: str, base_head: str
) -> CommittedAttribution:
    """Committed paths attributable to THIS execution by its RUN RECORD's exact SHAs (`45jav-jab67` E-01).

    THE EVIDENCE COHESION LACKS. :func:`_execution_cohesive_committed_paths` infers ownership from the
    commit BOUNDARY, because it has no channel naming this execution's commits. But the driver ALREADY
    WRITES exactly that: each run's ``outcomes/<pos>-<id6>.json`` carries ``commits[]`` for that item.
    Reading it turns a heuristic into an exact answer for any tree that has a run corpus.

    MEASURED 2026-09-14, the incident that motivated this. Ten lanes stranded by an unrelated red test
    were recovered into `main` in one pass. Finalizing `69qiw-huk95` (declaring its plan file,
    ``agent_workflows/runner_shared.py`` and ``tests/test_orchestrator_probe_cache.py``) demanded ~19
    ``--scope-reason`` answers, because FIVE non-merge commits in range touched the shared hot file
    ``runner_shared.py`` and FOUR of them belong to other plans (`15gog-puf24`, `28wun-bip93`, `23cok-mih99`,
    `33har-xoy25`). Cohesion therefore attributed all four foreign commits' full path sets to `69qiw-huk95`.
    Answering that demand would have written into `69qiw-huk95`'s PERMANENT finalize record a claim that it
    deliberately edited ``cli.py`` and ``run_viewer.py``, which it never touched. This function reduces
    that same case to the three paths that are genuinely its own.

    WHY THE RUN CORPUS IS REACHABLE AT ALL, since it is gitignored: :func:`checkout_control_root`
    resolves a linked worktree (a driver "lane") to the MAIN worktree's ``.aw`` (backlog ``25gej-zok13``),
    so an in-lane finalize reads the same records the driver wrote. This adds no new state location and
    uses the accessor `69qiw-huk95`'s probe store already uses.

    TWO FILTERS, both load-bearing, neither cosmetic:

    * ANCESTOR OF HEAD. A run record may name a SHA from an abandoned or unmerged lane attempt
      (measured: `34mub-hud84` records SEVEN SHAs across two attempts). An abandoned attempt must not be
      able to launder a path into "owned", so a SHA that is not an ancestor of HEAD contributes
      nothing.
    * INSIDE ``base_head..HEAD``. Attribution answers a question about THIS execution's window. A SHA
      predating the frozen base is already in the baseline and is not part of what finalize is
      reconciling.

    FAIL-CLOSED, PRESERVING :class:`CommittedAttribution`'s inversion-guard EXACTLY. ``anchored`` is
    True only when at least one qualifying SHA was found. A missing corpus (fresh clone, CI, a tree
    that never ran a driver), an unreadable or malformed record, or a record naming zero commits for
    this ``id6`` all return ``anchored=False``, which makes the caller fall through to cohesion rather
    than treat an empty set as "nothing is owned". That distinction is the whole reason this returns a
    pair: a bare empty set would excuse EVERY committed path on absent evidence, the precise inversion
    of the gate's purpose.

    HONEST LIMIT (`45jav-jab67` OQ-02). The run record is locally writable, so this is not tamper-proof
    provenance. That is acceptable HERE and only because this gate is already explicitly "a
    deterministic consistency check, NOT a tamper-proof authority boundary" (see the derived-status
    note above), and because the failure mode is ASYMMETRIC: a corrupted record can only cause a
    MISSING demand for a path the plan did commit, which is the same false EXCUSE cohesion already
    accepts and documents, never a false CLAIM written into permanent history. Non-forgeable
    attribution is supplemented by commit trailers (stamped via ``15goj-neb82`` and read via ``43yiy-kow46``),
    which land as an additive demand source ahead of cohesion; they compose with the run record
    instead of deciding alone because a trailer can only ADD a demand.
    """
    if not id6:
        return CommittedAttribution(False, frozenset())

    runs_roots: List[Path] = []
    seen_runs_roots: Set[Path] = set()

    def _add_runs_root(cand: Path) -> None:
        try:
            res = cand.resolve()
        except OSError:
            res = cand
        if res not in seen_runs_roots and cand.is_dir():
            seen_runs_roots.add(res)
            runs_roots.append(cand)

    try:
        from agent_workflows import project_context as _pc

        _add_runs_root(_pc.project_records_dir(repo_root) / "runs")
    except Exception:
        pass
    _add_runs_root(checkout_control_root(repo_root) / "records" / "runs")
    if not runs_roots:
        return CommittedAttribution(False, frozenset())

    # Collect every SHA any run recorded for THIS item. A plan can legitimately appear in several runs
    # (a re-dispatch, a resume, a retried attempt), so this is a union across the corpus rather than a
    # single lookup, and the two filters below are what keep that union honest.
    shas: Set[str] = set()
    outcome_files: List[Path] = []
    for runs_root in runs_roots:
        try:
            outcome_files.extend(sorted(runs_root.glob("*/outcomes/*.json")))
        except OSError:
            continue
    for path in outcome_files:
        # Cheap name filter first: the file is `<position>-<id6>.json`, so a corpus of hundreds is
        # narrowed without parsing JSON for every entry.
        if not path.stem.endswith(f"-{id6}"):
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            # A single malformed record must not deny attribution that other records can still supply.
            continue
        if not isinstance(payload, Mapping) or str(payload.get("id6") or "") != id6:
            continue
        for entry in payload.get("commits") or ():
            # BOTH SHAPES ARE REAL in the shipped corpus: some records write a bare string (sometimes
            # "<sha> <subject>"), others a mapping. Measured across the 2026-09-14 runs. Reading only
            # one shape would silently attribute nothing for half the corpus.
            if isinstance(entry, Mapping):
                raw = entry.get("sha") or entry.get("commit") or ""
            else:
                raw = str(entry or "").strip().split(" ", 1)[0]
            token = str(raw or "").strip()
            if token:
                shas.add(token)
    if not shas:
        return CommittedAttribution(False, frozenset())

    owned: Set[str] = set()
    anchored = False
    for sha in sorted(shas):
        # FILTER 1: must be an ancestor of HEAD (it actually landed on this branch).
        rc, _out, _err = _git(repo_root, ["merge-base", "--is-ancestor", sha, "HEAD"])
        if rc != 0:
            continue
        # FILTER 2: must be inside this execution's WINDOW, i.e. reachable from HEAD but NOT already
        # in the frozen baseline. Expressed as "not an ancestor of base_head", which combined with
        # FILTER 1 is exactly membership of `base_head..HEAD`.
        #
        # DO NOT "SIMPLIFY" THIS TO `rev-list -1 base..HEAD <sha>`. That was the first implementation
        # and it is WRONG: a trailing revision argument is an additional START-POINT for the walk, not
        # a filter, so it prints a commit for a PRE-BASE sha and silently admits paths from before the
        # window. Caught by `test_a_sha_predating_the_frozen_base_contributes_nothing`, which is why
        # that test exists.
        rc, _out, _err = _git(
            repo_root, ["merge-base", "--is-ancestor", sha, base_head]
        )
        if rc == 0:
            continue
        rc, out, _err = _git(
            repo_root,
            ["show", "--no-merges", "--no-renames", "--format=", "--name-only", sha],
        )
        if rc != 0:
            continue
        anchored = True
        owned.update(ln.strip() for ln in out.splitlines() if ln.strip())
    # `anchored` is True when a qualifying commit was READ, even if it listed no files (a merge or an
    # empty commit), because "this execution's commit footprint was found" is the question. Returning
    # False there would fall back to cohesion and re-admit the foreign paths.
    return CommittedAttribution(anchored, frozenset(owned))


def _execution_cohesive_committed_paths(
    repo_root: Path, base_head: str, scope_paths: Sequence[str]
) -> CommittedAttribution:
    """Committed paths attributable to THIS execution by COMMIT COHESION (scopeattr `70fuq-nos46` E-02).

    THE PROBLEM THIS SOLVES, and why the obvious answers are all unavailable. A committed path in
    ``base..HEAD`` may belong to this execution or to a co-worker who committed to the same tree, and
    finalize has no channel that says which:

    * git AUTHORSHIP cannot partition actors here, because every agent commits under the maintainer's
      identity (measured: identical ``%an``/``%ae`` across the incident's own and foreign commits);
    * the RUN RECORD (``last_outcome.commits[].sha``) is unreachable, being gitignored, absent from a
      lane worktree, and never handed a run id by finalize; and
    * COMMIT TRAILERS (``AW-Item:`` stamped by ``aw commit`` and read via
      :func:`_trailer_owned_committed_paths`) are now read ahead of cohesion as an additive
      demand-only source; untrailered and foreign commits still fall back to cohesion.

    WHAT GIT DOES RECORD is the COMMIT BOUNDARY, and that is enough to be useful. A commit is one
    atomic act by one actor, so the paths inside it share an author whoever that author was. This
    execution DECLARED its territory in the frozen ``Scope-Paths``, so a commit that touched a
    declared path is this execution's commit, and every path in that commit is therefore attributable
    to it, including the ones outside the fence. Those are exactly the paths a ``--scope-reason``
    should be demanded for. A commit that touched NO declared path is not this execution's, and its
    paths are not this plan's to justify.

    So this returns the union of the paths of every ANCHORED commit in ``base..HEAD``: anchored
    meaning it touched at least one path matching ``scope_paths``. Merges are excluded
    (``--no-merges``): a merge's name-only listing is not a single actor's edit.

    ACCEPTED COST, stated because it is real and is the reason the fail-closed tests matter. Cohesion
    is a HEURISTIC, not proof of authorship, and it errs in both directions. A co-worker who touches
    one of this plan's declared paths in the same commit as unrelated files makes those files look
    like this plan's (a false DEMAND, which is fail-closed and merely annoying). An executor who
    commits an out-of-scope path in a commit containing NO declared path escapes the reason
    requirement (a false EXCUSE, and the genuine weakening). The mitigation is the execution
    contract's path-scoped commits, which keep a plan's work in commits anchored by its declared
    paths. This is the same shape of trade the working-tree half already accepted and documented.

    FAIL-CLOSED WHEN THERE IS NO FOOTPRINT, which is why the result carries ``anchored`` alongside the
    paths. If NO commit in the range touched a declared path, this execution has no recognizable commit
    footprint and cohesion knows NOTHING; the caller must then leave the committed half unfiltered.
    Returning a bare empty set here would read as "nothing is owned" and excuse every committed path on
    no evidence at all. MEASURED: without this switch, a plan whose ONLY commit was out-of-scope (the
    ``65seb-xud22`` counterexample, ``tests/test_ipd_lifecycle_cli.py``) stopped being refused, which is the
    precise inversion of the gate's purpose. The same applies when there is no fence (a grandfathered
    plan has nothing to anchor to) or when git fails.
    """
    if not scope_paths:
        return CommittedAttribution(False, frozenset())
    rc, out, _err = _git(
        repo_root,
        [
            "log",
            "--no-merges",
            "--no-renames",
            "--format=%H",
            "--name-only",
            f"{base_head}..HEAD",
        ],
    )
    if rc != 0:
        return CommittedAttribution(False, frozenset())

    cohesive: Set[str] = set()
    current: List[str] = []

    def _flush(paths: List[str]) -> None:
        if paths and any(_scope_match(p, pat) for p in paths for pat in scope_paths):
            cohesive.update(paths)

    for raw in out.splitlines():
        line = raw.strip()
        if not line:
            continue
        # A 40-char hex line is a commit header (`--format=%H`), not a path; a path never looks like
        # one, because git prints paths relative to the repo root and they always carry an extension
        # or a separator in practice. Checked structurally rather than by position so a commit with
        # NO files (possible with `--name-only`) does not desynchronize the grouping.
        if len(line) == 40 and all(c in "0123456789abcdef" for c in line):
            _flush(current)
            current = []
            continue
        current.append(line)
    _flush(current)
    # `anchored` is exactly "at least one commit touched declared territory", which is what a non-empty
    # cohesive set means: `_flush` only ever adds paths from an anchored commit.
    return CommittedAttribution(bool(cohesive), frozenset(cohesive))


class TrailerAttribution(NamedTuple):
    """Counts and paths classified by commit trailers in base_head..head_ref (Set trailread, 43yiy-kow46)."""

    paths: FrozenSet[str]
    owned: int
    foreign: int
    unknown: int
    foreign_paths: FrozenSet[str] = frozenset()
    unknown_paths: FrozenSet[str] = frozenset()
    owned_commit_shas: Tuple[str, ...] = ()
    owned_commits: Tuple[Tuple[str, FrozenSet[str]], ...] = ()


def _classify_item_trailer_value(raw_item: str, plan_id6: str) -> str:
    """Classify an extracted AW-Item trailer value as 'owned', 'foreign', or 'unknown'.

    Splits on ',' and on newlines, strips whitespace, and drops empty tokens to handle
    multi-valued (comma-separated) and folded (continuation lines) trailers.
    """
    tokens = [
        tok.strip()
        for part in raw_item.split(",")
        for tok in part.splitlines()
        if tok.strip()
    ]
    if not tokens:
        return "unknown"
    if plan_id6 and any(tok == plan_id6 for tok in tokens):
        return "owned"
    return "foreign"


def _commit_run_ownership(repo_root: Path, sha: str, plan_id6: str) -> str:
    """Classify commit SHA as 'owned', 'foreign', or 'unknown' for plan_id6.

    Reads AW-Item and AW-Run trailers via git log. Rules:
    - no AW-Item value -> 'unknown' (whatever AW-Run says, because an ownership claim
      without an item cannot name this plan);
    - any AW-Item value equal to plan_id6 -> 'owned';
    - AW-Item present but none equal -> 'foreign';
    - a git failure -> 'unknown'.

    AW-Run is parsed and returned in evidence only: finalize is never handed a run id
    (the run record is never handed a run id by finalize), so the ITEM is the key that
    names this execution.

    FAIL-CLOSED RULE: 'unknown' is NEVER treated as 'foreign', because the corpus
    permanently contains untrailered commits (backlog 43jez-fon62, 39xok-bew39 OQ-03), and a trailer
    is a consistency record, not tamper-proof provenance (the same honest limit
    _run_record_committed_paths states).
    """
    if not plan_id6 or not sha:
        return "unknown"
    from .git_commit_helper import TRAILER_KEY_ITEM, TRAILER_KEY_RUN

    fmt = f"%(trailers:key={TRAILER_KEY_ITEM},valueonly,separator=%x2C)%x00%(trailers:key={TRAILER_KEY_RUN},valueonly,separator=%x2C)"
    rc, out, _err = _git(repo_root, ["log", "-1", f"--format={fmt}", sha])
    if rc != 0:
        return "unknown"
    parts = out.split("\x00", 1)
    raw_item = parts[0]
    return _classify_item_trailer_value(raw_item, plan_id6)


def _trailer_owned_committed_paths(
    repo_root: Path,
    base_head: str,
    plan_id6: str,
    *,
    head_ref: str = "HEAD",
) -> TrailerAttribution:
    """Committed paths in base_head..head_ref from commits classified 'owned' by AW-Item trailer.

    Uses a single git log invocation with a record-delimited format (0x1e record separator,
    0x1f field separator) to avoid multi-line trailer folding corrupting commit boundaries.
    Classifies each commit via _classify_item_trailer_value.

    Empty plan_id6, no range, or a git failure returns an empty result with zero counts
    (no demand added, preserving existing behavior).
    """
    if (
        not plan_id6
        or not base_head
        or base_head == "unversioned"
        or not head_ref
        or head_ref == "unversioned"
    ):
        return TrailerAttribution(frozenset(), 0, 0, 0)
    from .git_commit_helper import TRAILER_KEY_ITEM

    fmt = f"%x1e%H%x00%(trailers:key={TRAILER_KEY_ITEM},valueonly,separator=%x2C)%x1f"
    rc, out, _err = _git(
        repo_root,
        [
            "log",
            "--no-merges",
            "--no-renames",
            f"--format={fmt}",
            "--name-only",
            f"{base_head}..{head_ref}",
        ],
    )
    if rc != 0:
        return TrailerAttribution(frozenset(), 0, 0, 0)

    owned_paths: Set[str] = set()
    foreign_paths: Set[str] = set()
    unknown_paths: Set[str] = set()
    owned_commit_shas: List[str] = []
    owned_commits: List[Tuple[str, FrozenSet[str]]] = []
    owned_count = 0
    foreign_count = 0
    unknown_count = 0

    records = out.split("\x1e")
    for r in records:
        if not r.strip():
            continue
        parts = r.split("\x1f", 1)
        header = parts[0]
        body = parts[1] if len(parts) > 1 else ""
        h_parts = header.split("\x00", 1)
        sha = h_parts[0].strip()
        raw_item = h_parts[1] if len(h_parts) > 1 else ""
        classification = _classify_item_trailer_value(raw_item, plan_id6)
        paths = [ln.strip() for ln in body.splitlines() if ln.strip()]

        if classification == "owned":
            owned_count += 1
            owned_paths.update(paths)
            if sha:
                owned_commit_shas.append(sha)
                owned_commits.append((sha, frozenset(paths)))
        elif classification == "foreign":
            foreign_count += 1
            foreign_paths.update(paths)
        else:
            unknown_count += 1
            unknown_paths.update(paths)

    return TrailerAttribution(
        frozenset(owned_paths),
        owned_count,
        foreign_count,
        unknown_count,
        frozenset(foreign_paths),
        frozenset(unknown_paths),
        tuple(owned_commit_shas),
        tuple(owned_commits),
    )


class CommitContentsResult(NamedTuple):
    """Result of verifying run-owned commit parentage and path-union contents (RUN-COMMIT-CONTENTS)."""

    ok: bool
    detail: str
    commit_shas: Tuple[str, ...] = ()
    extra_paths: Tuple[str, ...] = ()
    missing_paths: Tuple[str, ...] = ()


def verify_run_commit_contents(
    repo_root: Path,
    *,
    base_head: str,
    plan_id6: str,
    owned_paths: Iterable[str],
    head_ref: str = "HEAD",
    plan_rel: Optional[str] = None,
) -> CommitContentsResult:
    """Verify RUN-COMMIT-CONTENTS for ``plan_id6`` over ``base_head..head_ref``.

    Checks:
      (a) ``base_head`` is an ancestor of ``head_ref`` via ``git merge-base --is-ancestor``
          (reconciled commit parentage, enforced unconditionally regardless of trailers).
      (b) When ``owned == 0``: fails closed when non-implicit ``owned_paths`` is non-empty and
          all commits in range are trailered to foreign items (``foreign > 0`` and
          ``unknown == 0``); degrades honestly (``ok=True``) when untrailered commits exist
          (``unknown > 0``) or zero trailered commits exist (legacy untrailered compatibility).
      (c) When ``owned > 0``: every non-implicit path across ``plan_id6``-owned commits belongs
          to ``owned_paths`` (reporting offending commit SHAs for extra paths) and the union of
          ``plan_id6``-owned commits covers every non-implicit path in ``owned_paths``.
    """
    plan_rel_str = (plan_rel or "").strip().replace("\\", "/")

    def _norm(p: str) -> str:
        return p.strip().replace("\\", "/")

    expected_owned: Set[str] = {
        np
        for p in owned_paths
        if (np := _norm(p))
        and not _is_implicitly_allowed(np, plan_rel_str, plan_id=plan_id6)
    }

    if (
        not base_head
        or base_head == "unversioned"
        or not head_ref
        or head_ref == "unversioned"
    ):
        return CommitContentsResult(
            False,
            f"invalid git ref for commit parentage check: base_head={base_head!r}, head_ref={head_ref!r}",
            (),
            (),
            tuple(sorted(expected_owned)),
        )

    anc_rc, _anc_out, anc_err = _git(
        repo_root, ["merge-base", "--is-ancestor", base_head, head_ref]
    )
    if anc_rc != 0:
        suffix = f" ({anc_err.strip()})" if anc_err.strip() else ""
        return CommitContentsResult(
            False,
            f"commit parentage is not reconciled: {base_head} is not an ancestor of {head_ref}{suffix}",
            (),
            (),
            tuple(sorted(expected_owned)),
        )

    trailered = _trailer_owned_committed_paths(
        repo_root, base_head, plan_id6, head_ref=head_ref
    )
    if trailered.owned == 0:
        if expected_owned and trailered.foreign > 0 and trailered.unknown == 0:
            missing = tuple(sorted(expected_owned))
            return CommitContentsResult(
                False,
                (
                    f"no commit in {base_head}..{head_ref} carries AW-Item: {plan_id6} "
                    f"({trailered.foreign} foreign-trailered commit(s), 0 untrailered); "
                    f"missing owned path(s): {', '.join(missing)}"
                ),
                (),
                (),
                missing,
            )
        return CommitContentsResult(
            True,
            "commit parentage reconciled; no AW-Item-trailered commits for this plan (untrailered legacy compatibility)",
            (),
            (),
            (),
        )

    actual_owned: Set[str] = set()
    offending_shas: List[str] = []
    offending_by_path: Dict[str, List[str]] = {}
    for sha, commit_paths in trailered.owned_commits:
        filtered = {
            np
            for p in commit_paths
            if (np := _norm(p))
            and not _is_implicitly_allowed(np, plan_rel_str, plan_id=plan_id6)
        }
        actual_owned.update(filtered)
        commit_extras = sorted(filtered - expected_owned)
        if commit_extras:
            offending_shas.append(sha)
            for ep in commit_extras:
                offending_by_path.setdefault(ep, []).append(sha)

    extra = tuple(sorted(actual_owned - expected_owned))
    missing = tuple(sorted(expected_owned - actual_owned))
    if extra or missing:
        detail_parts: List[str] = []
        if extra:
            extra_desc = ", ".join(
                f"{ep} (commit {', '.join(offending_by_path.get(ep, []))})"
                for ep in extra
            )
            detail_parts.append(
                f"extra unrelated path(s) in owned commit(s) {', '.join(offending_shas)}: {extra_desc}"
            )
        if missing:
            detail_parts.append(
                f"owned path(s) missing from AW-Item-trailered commits: {', '.join(missing)}"
            )
        report_shas = (
            tuple(offending_shas) if offending_shas else trailered.owned_commit_shas
        )
        return CommitContentsResult(
            False,
            "; ".join(detail_parts),
            report_shas,
            extra,
            missing,
        )

    return CommitContentsResult(
        True,
        f"verified {len(trailered.owned_commit_shas)} AW-Item-owned commit(s) matching {len(expected_owned)} owned path(s)",
        trailered.owned_commit_shas,
        (),
        (),
    )


@lru_cache(maxsize=1024)
def _glob_segments_match(
    path_segments: tuple[str, ...], pattern_segments: tuple[str, ...]
) -> bool:
    """Pure segment-aware glob matcher with whole-segment '**' recursion and memoization.

    A pattern segment exactly '**' matches zero or more whole path segments. Every other pattern
    segment is matched against exactly one path segment with fnmatch.fnmatch (so '*', '?', '[...]'
    cannot cross '/'). The match succeeds only when both sequences are fully consumed.
    """
    import fnmatch

    if not pattern_segments:
        return not path_segments

    pat_head = pattern_segments[0]
    pat_tail = pattern_segments[1:]

    if pat_head == "**":
        # '**' matches 0 or more whole path segments: try 0 first, then consume 1 if available.
        if _glob_segments_match(path_segments, pat_tail):
            return True
        if path_segments:
            return _glob_segments_match(path_segments[1:], pattern_segments)
        return False

    if not path_segments:
        return False

    if fnmatch.fnmatch(path_segments[0], pat_head):
        return _glob_segments_match(path_segments[1:], pat_tail)

    return False


def _scope_match(path: str, pattern: str) -> bool:
    """Match a repo-relative path against a Scope-Paths entry (literal, dir-bounded, or glob).

    A trailing-slash directory entry (`tests/`) or a bare directory (`agent_workflows`) matches any
    path beneath it; an entry containing a glob is matched per-segment where `**` matches zero or
    more whole path segments, other glob tokens (`*`, `?`, `[...]`) match within a single segment,
    and trailing segments after `**` must match; a literal file matches exactly. This mirrors the
    Scope-Paths grammar (Order 74set-jog30).
    """
    p = path.strip().replace("\\", "/")
    pat = pattern.strip().replace("\\", "/")
    if not pat:
        return False
    # Directory-bounded: `dir/` or `dir/**` matches anything under dir/.
    if pat.endswith("/"):
        return p == pat[:-1] or p.startswith(pat)
    if pat.endswith("/**"):
        base = pat[:-3]
        return p == base or p.startswith(base + "/")
    if "*" in pat or "?" in pat or "[" in pat:
        # Segment-aware matching: '**' matches zero or more whole segments; single '*' stays within one.
        return _glob_segments_match(tuple(p.split("/")), tuple(pat.split("/")))
    # Literal path: exact match, or a directory prefix (a bare `agent_workflows` covers the tree).
    return p == pat or p.startswith(pat + "/")


def is_own_meta_log_path(
    path: str, plan_rel: str = "", *, plan_id: Optional[str] = None
) -> bool:
    """True when ``path`` is the finalized plan's own ``meta/<id6>.jsonl`` event log (spec 45xew-rij49 4.4).

    Only the plan's own log is admitted; another artifact's ``meta/<other>.jsonl`` returns False.
    When ``plan_id`` is omitted, derives the id6 from ``plan_rel``'s filename via
    ``artifact_naming.identity_parts``. Fails closed (False) when no valid id6 is known.
    """
    from agent_workflows import artifact_naming as _naming
    from agent_workflows import ipd_schema as _schema

    p = path.strip().replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    if not p.endswith(".jsonl"):
        return False
    own_id = (plan_id or "").strip()
    if not own_id and plan_rel:
        parts = _naming.identity_parts(Path(plan_rel).name)
        if parts:
            own_id = parts[3]
    if not own_id or not _schema._core.is_valid_artifact_id(own_id):
        return False
    expected_name = f"{own_id}.jsonl"
    if p == f".aw/records/meta/{expected_name}":
        return True
    norm_plan = plan_rel.strip().replace("\\", "/")
    while norm_plan.startswith("./"):
        norm_plan = norm_plan[2:]
    if "/plans/" in norm_plan:
        records_prefix = norm_plan.split("/plans/", 1)[0]
        if p == f"{records_prefix}/meta/{expected_name}":
            return True
    elif norm_plan.startswith("plans/") or not norm_plan:
        if p == f"meta/{expected_name}":
            return True
    return False


def _is_implicitly_allowed(
    path: str, plan_rel: str, *, plan_id: Optional[str] = None
) -> bool:
    """True when ``path`` is an implicit lifecycle-artifact allowance (Order 74set-jog30), the plan file,
    or the plan's own ``meta/<id6>.jsonl`` event log (spec 45xew-rij49 4.4).

    The plan's own file (moving through the lifecycle), its own metadata event log, and the
    plans/records index refresh are always in scope and need not be declared. Another artifact's
    metadata log is NOT implicitly allowed.
    """
    from agent_workflows import ipd_schema as _schema

    p = path.strip().replace("\\", "/")
    if p == plan_rel:
        return True
    # The plan file's destination (executed/…) and its pending origin both count as the plan itself.
    if p.startswith(".aw/records/plans/") and p.endswith(Path(plan_rel).name):
        return True
    if is_own_meta_log_path(p, plan_rel, plan_id=plan_id):
        return True
    for spec in _schema.scope_paths_implicit_allowances():
        if _scope_match(p, spec):
            return True
    return False


def _working_tree_path_is_owned(
    path: str,
    *,
    scope_paths: List[str],
    committed: Sequence[str],
    plan_rel: str,
    cohesive_committed: Optional[Collection[str]] = None,
    plan_id: Optional[str] = None,
) -> bool:
    """Is this changed path attributable to THIS execution? (Order 01 E-02; scopeattr `70fuq-nos46` E-02.)

    NOW JUDGES BOTH HALVES, so the name is a historical misnomer kept deliberately: it is asserted as
    a source substring by the ownership test-suite and renaming it would churn a proven surface for
    cosmetics. Read it as "path is owned", not "working-tree path is owned".

    Neither change source carries an author that finalize can use. A ``git status --porcelain`` entry
    has none at all, and a COMMIT has one that does not discriminate, because every agent in this
    repository commits under the maintainer's identity. So ownership is inferred from POSITIVE
    EVIDENCE in both halves. This execution OWNS a path when any of the following holds:

    * it matches the plan's frozen ``Scope-Paths`` (the plan declared this territory);
    * it also appears in the COMMITTED half (this execution already committed that path, so a dirty
      entry is a further edit of its own work). This clause is why a caller judging the COMMITTED
      half must NOT pass that half as ``committed``: doing so is a tautology that would excuse every
      committed path. Such a caller passes ``committed=()`` and supplies ``cohesive_committed``;
    * it is COHESIVE with this execution's commits, i.e. it shares a commit with a declared path (see
      :func:`_execution_cohesive_committed_paths`); or
    * it is an implicit lifecycle allowance (the plan file, the plans index).

    A path matching NONE of those is UNOWNED: in a shared checkout it is almost certainly a concurrent
    agent's work, and demanding a ``--scope-reason`` for it would force this plan to either write a
    false claim into its permanent record or block on a condition it does not control. Note this only
    ever REMOVES paths from the out-of-scope set; it never adds any.

    ACCEPTED COST, in two parts, both mitigated by the same thing and both kept VISIBLE in the
    evidence rather than silently dropped:

    * (Order 01 OQ-01/F3) an executor's OWN uncommitted out-of-scope edit is byte-identical to a
      co-worker's, so it is disregarded too; and
    * (scopeattr `70fuq-nos46`) an executor's own COMMITTED out-of-scope path escapes the reason
      requirement when it rides in an UNTRAILERED commit containing no declared path.

    The mitigation for both is the execution contract's path-scoped commits, which keep a plan's real
    work in commits anchored by its declared paths, where the reason requirement still fires. The
    second cost is now removed for trailered commits (read via ``_trailer_owned_committed_paths``, Set
    ``trailread``, ``43yiy-kow46``), but remains for untrailered commits and for raw ``git commit``; this
    is the strongest attribution available, and it is deliberately weaker than a proof.
    """
    if _is_implicitly_allowed(path, plan_rel, plan_id=plan_id):
        return True
    if path in set(committed):
        return True
    if cohesive_committed is not None and path in set(cohesive_committed):
        return True
    return any(_scope_match(path, pat) for pat in scope_paths)


# --------------------------------------------------------------------------------------------------
# Finalizing a plan that has no begin receipt (legacyfin `60vux-heg35` E-03/E-04)
# --------------------------------------------------------------------------------------------------

RECEIPT_SOURCE_BEGIN = "begin-receipt"
RECEIPT_SOURCE_LEGACY = "git-derived-legacy"
RECEIPT_SOURCE_WITHOUT = "without-receipt"


class DerivedBaseline(NamedTuple):
    """The commit a receiptless finalize measures from, and the plan as it stood there."""

    sha: str
    date: str  # committer date, ISO-8601
    plan_text: str
    path_at_sha: str
    state: Any = None


def derive_baseline(
    repo_root: Path, plan_path: Path, *, base: Optional[str] = None
) -> Optional[DerivedBaseline]:
    """Reconstruct the begin baseline from git: the commit that APPROVED the plan.

    That is the oldest commit (following renames, so a `git mv` by `aw migrate-layout` does not hide
    history) whose version of the plan carries `- Status: approved`; a plan born approved resolves to
    its adding commit. With ``base`` the caller names the commit instead, and the plan text is read
    there (falling back to the current text when the plan did not exist at that commit).

    THE STATED LIMIT: the receipt froze the base at execution START, which follows approval. Work
    committed between approval and the real start is therefore inside the measured window (it is
    attributed to this plan's scope audit), and work done BEFORE approval escapes it. Callers record
    the commit used so a reviewer can judge it. Returns None when git cannot answer.
    """

    storage_ctx = _plan_storage_context(repo_root, plan_path)
    if not storage_ctx.owned:
        return None
    rel = storage_ctx.plan_git_rel

    def _show(sha: str, path: str) -> Optional[str]:
        rc, out, _e = _git(repo_root, ["show", f"{sha}:{path}"])
        return out if rc == 0 else None

    def _date(sha: str) -> str:
        rc, out, _e = _git(repo_root, ["show", "-s", "--format=%cI", sha])
        return out.strip() if rc == 0 else ""

    if base:
        rc, out, _e = _git(repo_root, ["rev-parse", "--verify", f"{base}^{{commit}}"])
        if rc != 0 or not out.strip():
            return None
        sha = out.strip()
        text = _show(sha, rel) if storage_ctx.mode == "in-tree" else None
        base_state: Any = None
        if text is not None:
            from agent_workflows import artifact_meta as _meta
            from agent_workflows import check_engine as _ce

            with _meta.ephemeral_if_uninitialized():
                base_state, _bh, _bid = _ce._read_plan_state_at(repo_root, sha, rel)
        else:
            try:
                text = plan_path.read_text(encoding="utf-8")
            except OSError:
                return None
            base_state = _resolve_plan_state(plan_path, text, repo_root=repo_root)
        return DerivedBaseline(sha, _date(sha), text, rel, state=base_state)

    if storage_ctx.mode != "in-tree":
        return None

    # The plan's own history, newest-first, tracing renames BACKWARDS by hand. `git log --follow` was
    # measured missing the `aw migrate-layout` rename (a small plan that also gained an Id line), so
    # walk every rename/add/modify of the current path in the whole log instead: when a commit renamed
    # OLD -> CURRENT, keep following OLD in older commits.
    rc, out, _e = _git(
        repo_root,
        ["log", "-M", "--format=%x01%H", "--name-status", "--diff-filter=AMR"],
    )
    if rc != 0:
        return None
    touching: List[
        Tuple[str, str]
    ] = []  # (sha, path the plan had in that commit), newest-first
    current = rel
    for chunk in out.split("\x01"):
        lines = [ln for ln in chunk.splitlines() if ln.strip()]
        if not lines:
            continue
        sha = lines[0].strip()
        for ln in lines[1:]:
            parts = ln.split("\t")
            status = parts[0]
            if status.startswith("R") and len(parts) == 3 and parts[2] == current:
                touching.append((sha, current))
                current = parts[1]
                break
            if status in ("A", "M") and len(parts) == 2 and parts[1] == current:
                touching.append((sha, current))
                break
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import check_engine as _ce

    with _meta.ephemeral_if_uninitialized():
        for sha, path_at in reversed(
            touching
        ):  # oldest-first: the FIRST approved version wins
            st, _hist, _decl_id = _ce._read_plan_state_at(repo_root, sha, path_at)
            st_status = _ce._plan_status_from_state(st)
            if st_status in ("approved", "auto-approved"):
                text = _show(sha, path_at)
                if text is not None:
                    return DerivedBaseline(sha, _date(sha), text, path_at, state=st)
    return None


def _no_cutover_hint(repo_root: Path, feature: str) -> str:
    """A sentence naming a MISSING cutover, or "" when the repo has one (legacyfin `75wun-hin58` E-03).

    The legacy predicate fails closed when the repository never stamped ``feature``, so every plan
    reads as current and a pre-cutover plan gets the strict path. MEASURED in a migrated repository:
    finalize ran before any cutover existed, refused 34 format findings and demanded a receipt, and
    nothing said the remedy was one `aw install`. Naming it turns a silent fail-closed into a choice.
    """

    try:
        from agent_workflows import config as _config

        if _config.resolve_cutover_date(repo_root, feature):
            return ""
    except Exception:
        return ""
    return (
        f" NOTE: this repository has no `{feature}` cutover in .aw/config/project.json, so no plan "
        "is treated as legacy. If this repository predates agent-workflows, run `aw install` "
        "(it stamps the cutovers) and re-run this command."
    )


def _synthetic_receipt(
    plan_id: str,
    plan_rel: str,
    baseline: DerivedBaseline,
    source: str,
    *,
    state: Optional[Any] = None,
) -> Dict[str, Any]:
    """An IN-MEMORY receipt equivalent to the one `begin` would have written at ``baseline``.

    Built from the same pure helpers `begin` uses, so every downstream consumer (currency check,
    widening, scope audit) treats it exactly like a real receipt. It is NEVER written to disk: a
    receipt on disk is a claim that `begin` ran, and that claim would be false.
    """

    text = baseline.plan_text
    use_state = state if state is not None else baseline.state
    return {
        "schema_version": RECEIPT_SCHEMA_VERSION,
        "kind": "ipd_begin_receipt",
        "plan_id": plan_id,
        "plan_path": plan_rel,
        "plan_content_digest": plan_content_digest(text),
        "frozen_region_digest": frozen_region_digest(text, state=use_state),
        "scope_paths": _frozen_scope_paths(text, state=use_state),
        "base_head": baseline.sha,
        "actor": None,
        "timestamp": baseline.date,
        "pre_execution": {"disposition": "not-recorded", "advisories": []},
        "source": source,
    }


def receiptless_history_note(evidence: Dict[str, Any]) -> str:
    """The history note a receiptless finalize appends, or "" for a normal one."""

    src = evidence.get("receipt_source")
    base = str(evidence.get("receipt_base") or "")[:12]
    if src == RECEIPT_SOURCE_LEGACY:
        return (
            f"no begin receipt (plan predates begin receipts in this repo); baseline derived from "
            f"git: approval commit {base}"
        )
    if src == RECEIPT_SOURCE_WITHOUT:
        return (
            f"finalized WITHOUT a begin receipt (aw ipd begin was skipped); baseline {base}; "
            f"reason: {evidence.get('without_receipt_reason')}"
        )
    return ""


def receiptless_notice(evidence: Dict[str, Any]) -> str:
    """The loud one-paragraph NOTICE a receiptless finalize prints, or "" for a normal one.

    Addressed to whoever reads it next, human or agent: it says what was done instead of the normal
    gate, from which commit, and what to do differently next time.
    """

    src = evidence.get("receipt_source")
    base = str(evidence.get("receipt_base") or "")[:12]
    if src == RECEIPT_SOURCE_LEGACY:
        return (
            f"NOTICE: no begin receipt. This plan was approved before begin receipts existed in this "
            f"repo, so its baseline was derived from git (approval commit {base}) and the scope check "
            "ran from there. This is recorded in the plan's history. New plans must run "
            "`aw ipd begin <plan> --actor <you>` before work starts."
        )
    if src == RECEIPT_SOURCE_WITHOUT:
        return (
            f"NOTICE: finalized WITHOUT a begin receipt. `aw ipd begin` was skipped, so the baseline "
            f"was derived from git (commit {base}) and the reason given is recorded in the plan's "
            "history. Run `aw ipd begin <plan> --actor <you>` before executing next time."
        )
    return ""


_CANDIDATE_COMMIT_SHA_RE = re.compile(r"[0-9a-fA-F]{7,40}")
_CANDIDATE_PATH_ANCHOR_SUFFIX_RE = re.compile(
    r"(?:::[A-Za-z_][A-Za-z0-9_.]*|#[A-Za-z0-9_.-]+|:\d+(?:-\d+)?)$"
)
_CANDIDATE_GIT_TIMEOUT_SECONDS = 15.0


def _strip_candidate_path_anchor(relpath: str) -> str:
    """Strip durable ``::Symbol``, ``#Heading``, and optional ``:line[-end]`` suffixes."""
    clean = (relpath or "").strip().replace("\\", "/")
    while clean.startswith("./"):
        clean = clean[2:]
    while True:
        stripped = _CANDIDATE_PATH_ANCHOR_SUFFIX_RE.sub("", clean)
        if stripped == clean:
            break
        clean = stripped
    return clean


def _candidate_commit_resolves(repo_root: Path, sha: str) -> bool:
    """Verify ``sha`` resolves to a real git commit in ``repo_root`` (fail closed)."""
    if _CANDIDATE_COMMIT_SHA_RE.fullmatch(sha) is None:
        return False
    from . import git_commit_helper as _gch

    sub_env: Optional[Dict[str, str]] = None
    if _gch._SCOPED_GIT_ENV is not None:
        sub_env = dict(_gch._SCOPED_GIT_ENV)
        _gch._ensure_essential_os_env(sub_env)
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}"],
            cwd=str(repo_root),
            env=sub_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            shell=False,
            timeout=_CANDIDATE_GIT_TIMEOUT_SECONDS,
        )
    except (subprocess.TimeoutExpired, OSError):
        return False
    return proc.returncode == 0


def verify_candidate_evidence_bindings(
    repo_root: Path,
    plan_text: str,
    *,
    base_head: str,
    changed_paths: Sequence[Mapping[str, Any]],
    state: Optional[Any] = None,
    path: Optional[Path] = None,
) -> List[str]:
    """Verify candidate-state commit and repo-relative path bindings on E-* and V-* leaves.

    Delegates cutover and orchestrator gating to :func:`agent_workflows.ipd_lint.exec_evidence_applies`
    and parses structured tokens with :func:`agent_workflows.ipd_schema.parse_action_receipt_tokens`.
    Returns retryable ``IPD-S409`` (for ``E-*``) and ``IPD-S410`` (for ``V-*``) diagnostic strings
    whenever a cited commit fails to resolve or a cited path escapes ``repo_root`` or exists neither
    in the candidate checkout nor in ``changed_paths`` (matching ``path`` or ``from_path``).
    """
    _ = base_head
    from agent_workflows import ipd_lint as _lint
    from agent_workflows import ipd_schema as _schema

    doc = _lint.parse(plan_text, state=state, path=path)
    if not _lint.exec_evidence_applies(doc, state=state, path=path):
        return []

    repo_resolved = Path(repo_root).resolve()
    known_changed: Set[str] = set()
    for entry in changed_paths or ():
        if not isinstance(entry, Mapping):
            continue
        for key in ("path", "from_path"):
            raw = entry.get(key)
            if isinstance(raw, str) and raw.strip():
                norm = _normalize_finalize_diff_path(raw)
                if norm:
                    known_changed.add(norm)

    commit_cache: Dict[str, bool] = {}
    findings: List[str] = []

    def _check_commit(sha: str) -> bool:
        key = sha.lower()
        if key not in commit_cache:
            commit_cache[key] = _candidate_commit_resolves(repo_resolved, sha)
        return commit_cache[key]

    def _verify_leaf(leaf: Any, field_names: Sequence[str], code: str) -> None:
        seen_tokens: Set[Tuple[str, str]] = set()
        for fld in field_names:
            raw_val = leaf.fields.get(fld, "").strip()
            if not raw_val:
                continue
            tokens, parse_errors = _schema.parse_action_receipt_tokens(raw_val)
            if parse_errors:
                findings.append(
                    f"{code} {leaf.ident}: unsafe {fld} binding: {'; '.join(parse_errors)}"
                )
            for kind, ref in tokens:
                pair = (kind, ref)
                if pair in seen_tokens:
                    continue
                seen_tokens.add(pair)
                if kind == "commit":
                    if not _check_commit(ref):
                        findings.append(
                            f"{code} {leaf.ident}: cited commit {ref!r} does not resolve in candidate repository"
                        )
                elif kind == "path":
                    clean_path = _strip_candidate_path_anchor(ref)
                    if (
                        not clean_path
                        or clean_path.startswith("/")
                        or Path(clean_path).is_absolute()
                        or ".." in Path(clean_path).parts
                    ):
                        findings.append(
                            f"{code} {leaf.ident}: cited path {ref!r} escapes repository root"
                        )
                        continue
                    candidate = repo_resolved / clean_path
                    try:
                        resolved_candidate = candidate.resolve(strict=False)
                    except (OSError, RuntimeError) as exc:
                        findings.append(
                            f"{code} {leaf.ident}: cited path {ref!r} could not be resolved ({exc})"
                        )
                        continue
                    if not resolved_candidate.is_relative_to(repo_resolved):
                        findings.append(
                            f"{code} {leaf.ident}: cited path {ref!r} resolves outside repository root"
                        )
                        continue
                    if not (candidate.exists() or clean_path in known_changed):
                        findings.append(
                            f"{code} {leaf.ident}: cited path {ref!r} does not exist in candidate checkout or changed_paths"
                        )

    for lf in doc.exec_leaves:
        if lf.kind == "E":
            _verify_leaf(lf, _schema.ACTION_RECEIPT_FIELDS, _lint.C_EXEC_RECEIPT)

    for lf in doc.valid_leaves:
        if lf.kind == "V":
            _verify_leaf(lf, _schema.EVIDENCE_BINDING_FIELDS, _lint.C_VALID_EVIDENCE)

    return findings


def finalize_precheck(
    repo_root: Path,
    plan_path: Path,
    *,
    without_receipt: Optional[str] = None,
    base: Optional[str] = None,
) -> Tuple[int, str, Dict[str, Any], Tuple[str, ...]]:
    """E-01: validate the begin receipt + pre-transition lint + scope comparison. No mutation.

    Returns ``(exit_code, message, evidence, findings)``. exit_code 0 means the precheck PASSED and
    the forward transition may proceed; 1 means a refusal (findings explain it); 2 means cannot-run.
    Leaves the plan unmoved in every case.
    """
    from agent_workflows import selectors as _selectors

    with _selectors.scan_once():
        return _finalize_precheck_impl(
            repo_root,
            plan_path,
            without_receipt=without_receipt,
            base=base,
        )


def _finalize_precheck_impl(
    repo_root: Path,
    plan_path: Path,
    *,
    without_receipt: Optional[str] = None,
    base: Optional[str] = None,
) -> Tuple[int, str, Dict[str, Any], Tuple[str, ...]]:
    from agent_workflows import ipd_lint as _lint

    evidence: Dict[str, Any] = {}

    if not plan_path.is_file():
        return EXIT_CANNOT_RUN, f"plan file not found: {plan_path}", evidence, ()
    try:
        plan_text = plan_path.read_text(encoding="utf-8")
    except OSError as exc:
        return (
            EXIT_CANNOT_RUN,
            f"cannot read plan file {plan_path}: {exc}",
            evidence,
            (),
        )
    plan_state = _resolve_plan_state(plan_path, plan_text, repo_root=repo_root)
    doc = _lint.parse(plan_text, state=plan_state, path=plan_path)
    plan_id = (doc.meta_fields.get("Id") or "").strip()
    if not plan_id:
        return (
            EXIT_CANNOT_RUN,
            f"plan {plan_path} has no '- Id:' handle."
            f" Add one with `aw ipd sync {plan_path} --apply` (it mints a repository-unique id6 and changes nothing else).",
            evidence,
            (),
        )
    evidence["plan_id"] = plan_id

    journal = read_finalize_journal(repo_root, plan_id)
    if journal is not None and journal.get("phase") == PHASE_UNKNOWN_OUTCOME:
        # PRECEDENCE DECISION: siting this gate before the receipt read PREEMPTS both receipt
        # refusals (receipt-never-issued and receipt-consumed-already-finalized) for a plan that
        # carries a wedged journal. This preemption is INTENDED and matches `finalize`, which was
        # measured returning exit 2 with the unknown-outcome journal message for both states (F-12).
        # Yielding to the receipt refusals would re-open the very disagreement this gate closes.
        return (
            EXIT_CANNOT_RUN,
            f"finalize journal for {plan_id} is in unknown-outcome (ambiguous prior "
            f"attempt); resolve manually and clear "
            f"{finalize_journal_path(repo_root, plan_id)}.",
            evidence,
            (FINDING_FINALIZE_JOURNAL_UNKNOWN_OUTCOME,),
        )

    # 1. matching begin receipt must exist and still match the plan digest.
    #
    # RECEIPT ABSENCE IS CLASSIFIED, NOT ASSUMED (finidem `42sux-ciq36` E-02/E-03, backlog `19zud-hiq33`). Both
    # branches still REFUSE with `EXIT_FINDINGS` - this function's verdict is unchanged and no gate is
    # weakened here - but they now carry DISTINCT finding ids and say what is actually true, so the
    # driver's finalize step can be idempotent (E-04) without ever keying on receipt ABSENCE.
    is_reusable_plan, _rb, _rs_st, _rd_st = _detect_reusable_plan(
        plan_path, plan_state=plan_state, doc=doc, plan_text=plan_text
    )
    receipt = read_receipt(repo_root, plan_id)
    if is_reusable_plan and (receipt is not None or without_receipt is not None):
        evidence["reusable_non_terminal"] = True
        return (
            EXIT_FINDINGS,
            _format_reuse_no_terminal_move_message(plan_id),
            evidence,
            (FINDING_REUSE_NO_TERMINAL_MOVE,),
        )
    if receipt is None:
        finalized = plan_already_finalized(repo_root, plan_path, plan_id)
        if finalized.already:
            evidence["already_finalized"] = {
                "bucket": finalized.bucket,
                "lifecycle_commit": finalized.lifecycle_commit,
                "note": (
                    "the receipt is absent because a SUCCESSFUL finalize consumed it; the terminal "
                    "transition already happened, so there is nothing left to authorize."
                ),
            }
            where = (
                f"the lifecycle commit {finalized.lifecycle_commit[:12]}"
                if finalized.lifecycle_commit
                else f"the {finalized.bucket}/ directory"
            )
            # DO NOT PRESCRIBE `aw ipd begin` HERE (E-03). Minting fresh authority for work that is
            # already finalized and committed is the actively harmful remedy the old wording
            # recommended, and it is what made this refusal worse than merely uninformative.
            return (
                EXIT_FINDINGS,
                f"{plan_id} is ALREADY FINALIZED: its terminal transition already succeeded (see "
                f"{where}) and that success consumed the begin receipt. Nothing remains to "
                "transition; treat this as done rather than re-authorizing it.",
                evidence,
                (FINDING_RECEIPT_ALREADY_FINALIZED,),
            )
        # NO RECEIPT, NOT FINALIZED (legacyfin `60vux-heg35` E-04). Two legitimate ways forward, and the
        # line between them is whether `aw ipd begin` was AVAILABLE when the plan was approved:
        #   * LEGACY: approved before this repo's `ipd_begin_receipt` cutover, so nobody skipped
        #     anything. Proceed on a baseline derived from git, loudly, with no flag.
        #   * SKIPPED: approved after it. Refuse unless the caller says why (`--without-receipt`).
        # Either way the scope audit below still runs, from the derived commit.
        reason = (
            (without_receipt or "").strip() if without_receipt is not None else None
        )
        if without_receipt is not None and not reason:
            return (
                EXIT_CANNOT_RUN,
                "--without-receipt needs a non-empty reason (it is recorded in the plan's history).",
                evidence,
                (),
            )
        baseline = derive_baseline(repo_root, plan_path, base=base)
        from agent_workflows import config as _config

        approval_date = baseline.date if baseline else doc.meta_fields.get("Date")
        legacy = _config.plan_predates_cutover(
            repo_root, "ipd_begin_receipt", approval_date
        )
        if baseline is not None and (legacy or reason):
            source = RECEIPT_SOURCE_WITHOUT if reason else RECEIPT_SOURCE_LEGACY
            receipt = _synthetic_receipt(
                plan_id, _repo_relative(repo_root, plan_path), baseline, source
            )
            evidence["receipt_source"] = source
            evidence["receipt_base"] = baseline.sha
            evidence["receipt_base_date"] = baseline.date
            if reason:
                evidence["without_receipt_reason"] = reason
        elif legacy or reason:
            return (
                EXIT_FINDINGS,
                f"no begin receipt for {plan_id}, and git cannot find the commit that approved it "
                "(no version of the plan reads `- Status: approved`). Name the baseline yourself: "
                f'`aw ipd finalize {plan_id} --without-receipt "<why>" --base <commit>`.',
                evidence,
                (FINDING_RECEIPT_NEVER_ISSUED,),
            )
        else:
            return (
                EXIT_FINDINGS,
                f"no begin receipt for {plan_id}: `aw ipd begin` was available when this plan was "
                "approved but was not run, so no baseline was frozen. For new work, run "
                f"`aw ipd begin {plan_id} --actor <you>` BEFORE executing. To finalize this plan "
                "anyway on a baseline derived from git, add "
                '`--without-receipt "<why begin was skipped>"` (recorded in the plan\'s history).'
                + _no_cutover_hint(repo_root, "ipd_begin_receipt"),
                evidence,
                (
                    FINDING_RECEIPT_NEVER_ISSUED,
                    f"missing begin receipt at {receipt_path_for(repo_root, plan_id)}",
                ),
            )
    else:
        evidence["receipt_source"] = RECEIPT_SOURCE_BEGIN
    if is_reusable_plan:
        evidence["reusable_non_terminal"] = True
        return (
            EXIT_FINDINGS,
            _format_reuse_no_terminal_move_message(plan_id),
            evidence,
            (FINDING_REUSE_NO_TERMINAL_MOVE,),
        )
    widened_paths: List[str] = []
    if not receipt_is_current(receipt, plan_text, state=plan_state):
        # THE ONE MISMATCH CLASS THAT IS A DECLARATION, NOT A CONTRACT REWRITE (rcptwiden `89tiv-pec73`
        # E-04). The digest is still the fast path and still the authority for "unchanged"; this
        # structural comparison runs ONLY here, after the digest has already said "different", so an
        # unchanged plan costs nothing new. An ADDITIVE widening of `Scope-Paths` whose every other
        # frozen category is byte-identical is the honest declaration of a path the execution turned
        # out to need, and refusing it is what stranded three lanes in run
        # `run-20260917T023628Z-4108757` while the CONCEALED equivalent finalized. Every other
        # mismatch - a removal, a mixed add-and-remove, a rewritten requirement, a directory/glob
        # addition, an ineligible receipt shape - still refuses with the identical message below.
        cmp_result = frozen_region_comparison(
            receipt, plan_text, repo_root=repo_root, state=plan_state
        )
        if not widening_is_acceptable(cmp_result):
            # `FINDING_RECEIPT_STALE` IS this shipped string (see the constant), so naming it here
            # changes no emitted byte while giving a caller the third id to branch on.
            stale_findings: List[str] = [FINDING_RECEIPT_STALE]
            if cmp_result.ineligible_reason:
                stale_findings.append(cmp_result.ineligible_reason)
            if cmp_result.removed:
                # E-05: a contract REDUCTION is named, because it can retroactively make an
                # already-made edit out-of-scope and is how a plan could be quietly re-fenced.
                stale_findings.append(
                    "Scope-Paths entr"
                    + ("ies" if len(cmp_result.removed) > 1 else "y")
                    + f" {FINDING_SCOPE_REDUCED_INVARIANT}: "
                    + ", ".join(cmp_result.removed)
                )
            if (
                not cmp_result.added
                and not cmp_result.removed
                and not cmp_result.ineligible_reason
            ):
                # A frozen requirement changed with NO scope delta at all. Name it with the SAME
                # invariant text as the widening case, so the runner's answerable class recognises it
                # and hands it back to the agent to justify or undo (maintainer ruling 2026-09-27).
                stale_findings.append(
                    "Scope-Paths unchanged but "
                    + FINDING_CONTRACT_REWRITE.replace("also changed", "changed")
                    + " of the reviewed plan"
                )
            if cmp_result.added and not cmp_result.non_scope_identical:
                stale_findings.append(
                    "Scope-Paths gained "
                    + ", ".join(cmp_result.added)
                    + " but a frozen REQUIREMENT also changed, so this is a contract rewrite rather "
                    "than an additive widening"
                )
            return (
                EXIT_FINDINGS,
                f"the begin receipt for {plan_id} is STALE: the plan content changed since begin; "
                "re-run `aw ipd begin`.",
                evidence,
                tuple(stale_findings),
            )
        widened_paths = list(cmp_result.added)
        evidence["frozen_region_widening"] = {
            "accepted": True,
            "added_paths": list(cmp_result.added),
            "non_scope_identical": True,
            "note": (
                "ADDITIVE Scope-Paths widening accepted: every frozen requirement category is "
                "byte-identical and no declared path was removed. Each added path requires its own "
                "--scope-reason (rcptwiden 89tiv-pec73)."
            ),
        }
    evidence["pre_execution"] = receipt.get("pre_execution", {})
    base_head = str(receipt.get("base_head") or "").strip()
    if not base_head or base_head == "unversioned":
        return (
            EXIT_CANNOT_RUN,
            f"the begin receipt for {plan_id} has no usable base HEAD; cannot compute a scope delta.",
            evidence,
            (),
        )
    evidence["base_head"] = base_head
    scope_paths: List[str] = list(receipt.get("scope_paths") or [])
    evidence["scope_paths"] = scope_paths

    plan_rel = _repo_relative(repo_root, plan_path)
    plans_dir_for_diff = _plans_dir_of(repo_root, plan_path)
    exclude_diff_paths: Set[str] = set()
    for cand_p in (
        plan_path,
        plans_dir_for_diff / "pending" / plan_path.name,
        plans_dir_for_diff / "executed" / plan_path.name,
    ):
        if _is_subpath(cand_p, repo_root):
            exclude_diff_paths.add(_repo_relative(repo_root, cand_p))
    finalize_changed_paths, cp_err = _compute_finalize_changed_paths(
        repo_root,
        base_head,
        plan_rel=plan_rel,
        plan_id=plan_id,
        exclude_paths=exclude_diff_paths,
    )
    if cp_err is not None or finalize_changed_paths is None:
        return (
            EXIT_CANNOT_RUN,
            f"cannot compute finalize changed_paths for {plan_id}: {cp_err}",
            evidence,
            (),
        )
    evidence["finalize_changed_paths"] = finalize_changed_paths

    # 2. pre-transition lint (fail closed).
    try:
        lint_res = _lint.lint_file(plan_path, checkpoint="pre-transition")
    except Exception as exc:
        return (
            EXIT_CANNOT_RUN,
            f"pre-transition lint could not run (fail-closed): {exc}",
            evidence,
            (),
        )
    evidence["pre_transition"] = {
        "disposition": lint_res.disposition,
        "diagnostics": [f"{d.code} {d.message}" for d in lint_res.diagnostics],
    }

    # 3. scope comparison against the frozen base + literal Scope-Paths (OQ-01 path-overlap rule).
    sources = _changed_path_sources(repo_root, base_head)
    changed = sources.union()
    evidence["changed_paths"] = changed

    # (a) OUT-OF-SCOPE paths: paths THIS execution changed that are outside Scope-Paths. Order 04
    #     refused these outright; Order 05 (62hom-hab21) turns that into two-way RECONCILIATION - a
    #     recorded per-path REASON legitimizes the edit (proceed), an empty/missing reason refuses.
    #     A grandfathered plan (empty literal allowlist) has NO machine path fence, so there is no
    #     out-of-scope set (Order 74set-jog30: grandfathered = advisory); only implicit lifecycle
    #     allowances + free-form scope apply.
    #
    #     ATTRIBUTE BY OWNERSHIP, NOT BY A TIME WINDOW (scopeattrib Order 01 47wew-dam97 E-02, extended to
    #     the committed half by scopeattr `70fuq-nos46` E-02). BOTH change sources are now judged by the
    #     SAME ownership predicate, because neither carries an author finalize can use: a porcelain
    #     entry has none, and a commit's author is the maintainer for EVERY agent here. What differs
    #     is the positive evidence each half can offer:
    #       * WORKING-TREE half: owned when the path matches Scope-Paths, appears in the COMMITTED
    #         half, or is an implicit lifecycle allowance. Otherwise DISREGARDED, because in a shared
    #         checkout it belongs to a concurrent agent and this plan can neither honestly justify it
    #         nor wait it out.
    #       * COMMITTED half: owned when the path matches Scope-Paths, is an implicit allowance, or is
    #         COHESIVE with this execution's commits (it shares a commit with a declared path, so the
    #         same atomic act produced both). Otherwise DISREGARDED, for the same reason: demanding a
    #         reason for another agent's commit forces a FALSE claim into this plan's permanent record.
    #         Note `committed=()` for this half deliberately: passing the committed half as its own
    #         ownership evidence is a tautology that would excuse every committed path.
    #     WHY THIS MATTERS BEYOND ANNOYANCE (measured 2026-09-07 finalizing `78jim-foc28`): the gate
    #     demanded TEN reasons of which EIGHT were other agents' commits, and those reasons are
    #     written into the plan's permanent finalize evidence, so an executed plan asserted it edited
    #     files it never touched. Cohesion reduces that same case to the TWO genuinely its own.
    #     ACCEPTED COST (the honest bound, see `_working_tree_path_is_owned`): cohesion is a heuristic,
    #     not proof of authorship, so an executor's OWN committed out-of-scope path escapes the reason
    #     requirement when it rides in an UNTRAILERED commit containing no declared path. With commit
    #     trailers (Set `trailread`, `43yiy-kow46`), this cost applies ONLY to untrailered commits.
    #     Under a runner/driver, `runner_shared.compute_scope_reconciliation` maps every path in
    #     `out_of_scope_paths` to a standard reconciliation reason and hands it to finalize, so under
    #     `aw oc run` / `aw agy run` the newly-demanded path is satisfied without stopping the run.
    #     This auto-reasoning is correct rather than a hole: a trailer-owned path IS this execution's
    #     own work and the auto-reason asserts exactly that (unlike cohesion, where auto-reasoning could
    #     assert a co-worker's path). The user-visible effect of this plan under a runner is therefore
    #     a truer permanent record (the path is recorded as reconciled rather than silently disregarded),
    #     not a new stop.
    #     This is also what makes finalize CONSISTENT with begin, which already ignores disjoint
    #     uncommitted work so a concurrent multi-agent workflow is not thrashed.
    out_of_scope: List[str] = []
    disregarded_unowned: List[str] = []
    trailered = TrailerAttribution(frozenset(), 0, 0, 0)
    # PURE LAYOUT-MIGRATION RENAMES ARE NOBODY'S WORK (legacyfin `75wun-hin58` E-05). A legacy plan's
    # baseline is its approval commit, which predates the `.agents/` -> `.aw/` move, so every moved
    # file sat in `base..HEAD`: measured, 464 renames each demanding its own `--scope-reason`. Only a
    # rename at 100% similarity, from a legacy root into `.aw/`, is excused; any content change since
    # makes it a modification and it is judged as before. Counted in the audit, never silent.
    layout_renamed = (
        _pure_layout_renames(repo_root, base_head) if scope_paths else frozenset()
    )
    if scope_paths:
        committed_set = set(sources.committed)
        # EXACT ATTRIBUTION FIRST, COHESION AS THE FALLBACK (`45jav-jab67` E-02). The run record names this
        # execution's own commits, so when it is available it answers the ownership question outright
        # and cohesion's commit-boundary heuristic is not consulted at all.
        #
        # IT DECIDES ALONE RATHER THAN BEING UNIONED WITH COHESION (`45jav-jab67` OQ-01). A union would
        # re-admit every foreign path the exact source exists to exclude: measured on the 2026-09-14
        # recovery, unioning keeps all ~19 demanded paths for `69qiw-huk95` while the exact source alone
        # yields its 3. Strictly better evidence must not be diluted by weaker evidence.
        #
        # THE FALL-THROUGH IS THE FAIL-CLOSED DIRECTION, not a convenience: an absent, unreadable, or
        # empty run record leaves `anchored` False and lands on exactly today's behavior, so a tree
        # with no run corpus (fresh clone, CI) is unaffected and no gate is weakened.
        exact = _run_record_committed_paths(repo_root, plan_id, base_head)
        cohesive = (
            exact
            if exact.anchored
            else _execution_cohesive_committed_paths(repo_root, base_head, scope_paths)
        )
        trailered = _trailer_owned_committed_paths(repo_root, base_head, plan_id)
        evidence["trailer_attribution"] = {
            "owned_commits": trailered.owned,
            "foreign_commits": trailered.foreign,
            "unknown_commits": trailered.unknown,
            "owned_paths": sorted(trailered.paths),
        }
        # E-03: record WHICH evidence decided, so a human reading a demanded `--scope-reason` can tell
        # an exact attribution from a heuristic one. A demand backed by cohesion may legitimately name
        # a co-worker's path and is worth a second look; one backed by the run record should not.
        evidence["attribution_source"] = (
            "run-record-exact"
            if exact.anchored
            else ("commit-cohesion" if cohesive.anchored else "none-fail-closed")
        )
        for p in changed:
            if _is_implicitly_allowed(p, plan_rel, plan_id=plan_id):
                continue
            if any(_scope_match(p, pat) for pat in scope_paths):
                continue
            if p in layout_renamed:
                continue
            if p in committed_set:
                # COMMITTED half: trailer ownership comes first and is demand-only (E-04);
                # cohesion is the fallback for untrailered and foreign commits. `committed=()`
                # avoids the self-referential clause (see the predicate's docstring).
                #
                # FAIL CLOSED WHEN COHESION KNOWS NOTHING. With no anchored commit this execution has
                # no recognizable commit footprint, so treat the committed path exactly as before the
                # fix (owned, therefore reason required) rather than excusing it on absent evidence.
                # This is what keeps a plan whose ONLY commit is out-of-scope refused.
                owned = (
                    True
                    if p in trailered.paths
                    else (
                        _working_tree_path_is_owned(
                            p,
                            scope_paths=scope_paths,
                            committed=(),
                            plan_rel=plan_rel,
                            cohesive_committed=cohesive.paths,
                            plan_id=plan_id,
                        )
                        if cohesive.anchored
                        else True
                    )
                )
            else:
                owned = _working_tree_path_is_owned(
                    p,
                    scope_paths=scope_paths,
                    committed=sources.committed,
                    plan_rel=plan_rel,
                    plan_id=plan_id,
                )
            if not owned:
                # Not attributable to this execution: not this plan's to justify.
                disregarded_unowned.append(p)
                continue
            out_of_scope.append(p)
    disregarded_foreign = [
        p for p in disregarded_unowned if p in trailered.foreign_paths
    ]
    disregarded_no_evidence = [
        p
        for p in disregarded_unowned
        if p in trailered.unknown_paths
        or (p not in trailered.foreign_paths and p not in trailered.unknown_paths)
    ]
    # (b') IN-SCOPE-UNMODIFIED paths (Order 05, the MISSING-work direction): a Scope-Paths entry the
    #      execution did NOT touch. Requires the receipt's LITERAL declared Scope-Paths (Order 03/04).
    #      Acknowledge-and-proceed (a declared-but-unneeded file is normal, not a failure).
    in_scope_unmodified: List[str] = []
    if scope_paths:
        for pat in scope_paths:
            if not any(_scope_match(c, pat) for c in changed):
                in_scope_unmodified.append(pat)
    # (b) intervening-commit COMPUTATION: which in-Scope-Paths paths were touched by a commit since
    #     base. Substrate for Order 06's authorship-aware collision enforcement; COMPUTED + surfaced
    #     here (not a blanket refusal, so the normal single-actor begin->commit->finalize flow works).
    collisions = _intervening_commits_touching(repo_root, base_head, scope_paths)
    collisions = [
        c
        for c in collisions
        if not _is_implicitly_allowed(c, plan_rel, plan_id=plan_id)
        and c not in layout_renamed
    ]

    evidence["scope_audit"] = {
        "grandfathered": not scope_paths,
        "in_scope": bool(scope_paths) and not out_of_scope,
        "out_of_scope_paths": list(out_of_scope),
        "in_scope_unmodified": list(in_scope_unmodified),
        "all_declared_unmodified": bool(scope_paths)
        and len(in_scope_unmodified) == len(scope_paths),
        "intervening_in_scope_commits": collisions,
        # E-03: what the ownership filter DISREGARDED, kept visible rather than silently dropped.
        # Paths this execution cannot be shown to own: a concurrent agent's in-flight work, or (since
        # scopeattr `70fuq-nos46`) a commit that touched none of this plan's declared paths. They demand no
        # reason, but they stay on the record. ONE key covers BOTH halves deliberately, so the audit
        # trail has a single shape; `committed_paths`/`working_tree_paths` below already say which
        # half any given path came from, so no second key is needed to tell them apart.
        "disregarded_unowned_paths": list(disregarded_unowned),
        "disregarded_foreign_owned_paths": list(disregarded_foreign),
        "disregarded_no_evidence_paths": list(disregarded_no_evidence),
        "committed_paths": list(sources.committed),
        "working_tree_paths": list(sources.working_tree),
        # rcptwiden `89tiv-pec73` E-04: the paths this execution ADDED to `Scope-Paths` after begin, under
        # the accepted additive widening. Its OWN key, for two reasons measured rather than assumed.
        # FIRST, the demand cannot ride on `out_of_scope_paths`: this whole audit judges paths against
        # the RECEIPT's frozen fence, so a newly-added path that is only UNCOMMITTED lands in
        # `disregarded_unowned_paths` and `out_of_scope_paths` is EMPTY (measured), which would make a
        # reason requirement expressed through that set silently vacuous. SECOND, the runner reads this
        # key to auto-reason the widening (`runner_shared.compute_scope_reconciliation`), because all
        # three incidents this fixes were finalized by the RUNNER and not by hand.
        "widened_paths": list(widened_paths),
        # legacyfin `75wun-hin58` E-05: pure `.agents/`|`workflow-artifacts/` -> `.aw/` renames in range,
        # excused from the out-of-scope set. A count, so a 688-path migration does not bloat the plan.
        "layout_migration_renames_excused": len(
            [p for p in layout_renamed if p.startswith(".aw/")]
        ),
    }

    if not scope_paths:
        trailered = _trailer_owned_committed_paths(repo_root, base_head, plan_id)
    unknown_only_paths = (
        set(trailered.unknown_paths) - set(trailered.paths)
        if trailered.unknown > 0
        else set()
    )
    committed_owned = {
        p
        for p in sources.committed
        if not _is_implicitly_allowed(p, plan_rel, plan_id=plan_id)
        and p not in layout_renamed
        and p not in disregarded_unowned
    } - unknown_only_paths
    commit_contents_res = verify_run_commit_contents(
        repo_root,
        base_head=base_head,
        plan_id6=plan_id,
        owned_paths=committed_owned,
        plan_rel=plan_rel,
    )
    evidence["commit_contents"] = {
        "ok": commit_contents_res.ok,
        "detail": commit_contents_res.detail,
        "commit_shas": list(commit_contents_res.commit_shas),
        "extra_paths": list(commit_contents_res.extra_paths),
        "missing_paths": list(commit_contents_res.missing_paths),
    }

    if not lint_res.passing:
        return (
            EXIT_FINDINGS,
            f"pre-transition gate did NOT conform ({lint_res.disposition}); plan left unmoved.",
            evidence,
            tuple(f"{d.code} {d.message}" for d in lint_res.diagnostics),
        )

    binding_findings = verify_candidate_evidence_bindings(
        repo_root,
        plan_text,
        base_head=base_head,
        changed_paths=finalize_changed_paths,
        state=plan_state,
        path=plan_path,
    )
    if binding_findings:
        evidence["pre_transition"]["disposition"] = "error"
        evidence["pre_transition"]["diagnostics"].extend(binding_findings)
        return (
            EXIT_FINDINGS,
            "pre-transition gate did NOT conform (error); plan left unmoved.",
            evidence,
            tuple(binding_findings),
        )

    if not commit_contents_res.ok:
        from agent_workflows.run_evidence import spec_message_for

        sha_label = (
            commit_contents_res.commit_shas[0]
            if commit_contents_res.commit_shas
            else base_head
        )
        finding_msg = spec_message_for(
            "RUN-COMMIT-CONTENTS",
            sha=sha_label,
            item=plan_id,
            detail=commit_contents_res.detail,
            selector=plan_id,
        )
        return (
            EXIT_FINDINGS,
            finding_msg,
            evidence,
            (finding_msg,),
        )

    # The precheck itself no longer REFUSES on out-of-scope paths; that decision now belongs to the
    # two-way reconciliation in `finalize` (Order 05), which legitimizes an out-of-scope edit with a
    # recorded reason and refuses only a MISSING reason. The precheck returns EXIT_OK with the
    # computed two-way delta in evidence so `finalize` can reconcile it.
    msg = "precheck passed (receipt valid, pre-transition conforming; scope delta computed)."
    if disregarded_unowned:
        # OPERATOR-FACING, so it states only what the code can substantiate: that the path is outside
        # this plan's declared Scope-Paths and could not be attributed to this execution. It names NO
        # sha and blames NO actor, because nothing available here identifies who committed a path
        # (every agent commits under one git identity), and asserting otherwise would be a fabricated
        # attribution claim. The word "uncommitted" was dropped when the committed half became
        # filterable too; the wording now holds for both halves.
        msg += (
            " Disregarded "
            + str(len(disregarded_unowned))
            + " path(s) not owned by this execution (no reason required, recorded in "
            "the scope audit): " + ", ".join(disregarded_unowned) + "."
        )
    return (
        EXIT_OK,
        msg,
        evidence,
        (),
    )


def _pre_commit_phase_leaves_manifests_untouched() -> str:
    """The invariant that lets :func:`_rollback_precommit` restore the manifests by NOT writing them.

    Stated as one named, testable claim rather than left implicit in a comment, because the whole
    correctness of plan `34roz-bib41`'s fix rests on it and a future change could silently break it. If the
    pre-commit phase ever starts writing the shared static index manifests again, this claim becomes
    false and a rollback would once more have real damage to repair - at which point the journal
    snapshot that `34roz-bib41` OQ-01 considered (`index_json_before`/`index_md_before`) becomes the right
    mechanism after all. The test that pins this is what should fail first in that future.

    THE CLAIM: between `PHASE_PREPARED` and the ff-only merge, nothing writes the SHARED checkout's
    plans manifests. It holds for two independent reasons, both structural:

    * the status edit and the `git mv` happen in a coordinator-owned WORKTREE (`64yor-yes38`), not the
      shared checkout; and
    * the manifests are GITIGNORED, so a fresh worktree never receives them and any regeneration
      inside one is discarded with the worktree (see :func:`_finalize_transaction`).

    The SUCCESS path writes them no longer either (plan `85bek-qan38`, spec `45xew-rij49` 4.5 and AC-26): a
    finalize regenerates no INDEX file at all, because the SQLite metadata cache replaces the INDEX
    files and its own freshness rule keeps readers current. So no phase of the transaction, success or
    failure, writes the shared manifests.
    """
    return (
        "the pre-commit phase performs its mutations in a coordinator worktree and the plans "
        "manifests are gitignored, and no phase of finalize regenerates them, so the SHARED "
        "static index manifests are never written; a rollback therefore restores them by not writing them."
    )


# --------------------------------------------------------------------------------------
# Landing a lifecycle commit made in a coordinator-owned worktree (plan `64yor-yes38`).
#
# WHAT THIS BUYS AND WHAT IT DOES NOT. The transaction's status edit, plan move and commit happen in a
# throwaway worktree on its own branch, so the SHARED checkout is never mid-move and is never the tree
# `pre-commit` stashes. But a ref that advanced with the shared working tree left behind is WORSE than
# today's window, not better: measured, HEAD then says `executed/` while the tree still holds
# `pending/`, which reads as an unexplained REVERSE rename. So the shared tree must still be brought
# into line, and the honest mechanism is a fast-forward that GIT performs and that REFUSES rather than
# clobbers.
#
# THE FF-ONLY MERGE MUST BE THE THING THAT ADVANCES THE BRANCH. Do not move the ref first and then
# reconcile: measured twice, `git merge --ff-only <landed>` after the ref already points at `<landed>`
# prints "Already up to date." and exits 0 WITHOUT touching the working tree, leaving a staged
# `D `/`A ` pair for the plan's two paths while REPORTING SUCCESS, and git never performs the
# would-be-overwritten check, so the peer-protecting refusal becomes unreachable.
# --------------------------------------------------------------------------------------

#: The shared checkout was fast-forwarded onto the landed commit; the branch advanced.
RECONCILED_OK = "reconciled"
#: Git REFUSED because landing would overwrite a local change (or an untracked squatter) in the shared
#: tree. rc=1, `error:` prefix, tree DIRTY at the objecting path, branch NOT advanced, commit NOT
#: reachable from the branch. The peer's bytes are intact and MUST be left that way.
RECONCILED_REFUSED = "refused-would-overwrite"
#: A peer COMMIT landed on the branch since the worktree's snapshot, so no fast-forward exists. rc=128,
#: `fatal:` prefix, tree typically CLEAN, branch NOT advanced. Same condition `commit_isolated` reports
#: as `ISO_RACED`, so the vocabulary is deliberately reused: the work exists as a reachable commit and
#: the operator retries.
RECONCILED_RACED = "raced"


class ReconcileLanding(NamedTuple):
    """The outcome of landing a worktree commit into the shared checkout by fast-forward.

    ``status`` is one of :data:`RECONCILED_OK`, :data:`RECONCILED_REFUSED`, :data:`RECONCILED_RACED`.
    ``returncode`` is git's OWN exit code, which is how the two failure arms are told apart (1 for the
    would-be-overwritten refusal, 128 for divergence); never string-match git's prose, which differs
    between them and across versions. ``paths`` names what git objected to on the refusal arm.
    """

    status: str
    returncode: int
    detail: str
    paths: Tuple[str, ...] = ()


_MERGE_REFUSAL_MARKERS = (
    "would be overwritten by merge",
    "would be overwritten by checkout",
)


def _parse_merge_refusal_paths(text: str) -> Tuple[str, ...]:
    """The paths git named in a would-be-overwritten refusal (best effort, for the operator).

    Deliberately best-effort and NEVER load-bearing: the ARM is decided by the exit code, and this
    only enriches the message a human reads. Git lists the offending paths one per line, tab-indented,
    between its `error:` line and its `Please ...` advice.
    """
    paths: List[str] = []
    collecting = False
    for line in (text or "").splitlines():
        low = line.lower()
        if any(marker in low for marker in _MERGE_REFUSAL_MARKERS):
            collecting = True
            continue
        if collecting:
            if line.startswith(("\t", "    ")):
                candidate = line.strip()
                if candidate:
                    paths.append(candidate)
                continue
            break
    return tuple(paths)


def _resolve_index_lock_path(repo_root: Path) -> Optional[Path]:
    """Return ``<git-dir>/index.lock`` for ``repo_root`` without spawning git, or ``None``."""
    dot_git = Path(repo_root) / ".git"
    try:
        if dot_git.is_dir():
            return dot_git / "index.lock"
        if dot_git.is_file():
            raw = dot_git.read_text(encoding="utf-8", errors="replace").strip()
            if raw.startswith("gitdir:"):
                gitdir = raw[len("gitdir:") :].strip()
                gitdir_path = Path(gitdir)
                if not gitdir_path.is_absolute():
                    gitdir_path = (Path(repo_root) / gitdir_path).resolve()
                return gitdir_path / "index.lock"
    except OSError:
        return None
    return None


def _is_lockfile_open_by_live_process(lock_path: Path) -> Optional[bool]:
    """Return True if a live same-UID process holds ``lock_path`` open, False if none does,
    or None when live process inspection is unavailable."""
    proc_root = Path("/proc")
    if proc_root.is_dir():
        try:
            target_stat = lock_path.stat()
            target_key = (target_stat.st_dev, target_stat.st_ino)
        except OSError:
            return False
        uid = os.getuid() if hasattr(os, "getuid") else None
        try:
            entries = list(os.scandir(proc_root))
        except OSError:
            return None
        for entry in entries:
            if not entry.name.isdigit():
                continue
            try:
                if uid is not None and entry.stat(follow_symlinks=False).st_uid != uid:
                    continue
                fd_dir = proc_root / entry.name / "fd"
                for fd_entry in os.scandir(fd_dir):
                    try:
                        st = fd_entry.stat(follow_symlinks=True)
                        if (st.st_dev, st.st_ino) == target_key:
                            return True
                    except OSError:
                        continue
            except OSError:
                continue
        return False

    if sys.platform == "darwin":
        try:
            res = subprocess.run(
                ["lsof", "-t", "--", str(lock_path)],
                capture_output=True,
                timeout=1.0,
            )
            return res.returncode == 0 and bool(res.stdout.strip())
        except Exception:
            return None

    if sys.platform == "win32":
        try:
            with lock_path.open("r+b"):
                pass
            return False
        except OSError:
            return True

    return None


def _clear_stale_or_wait_index_lock(
    repo_root: Path,
    *,
    max_wait_seconds: float = 2.0,
    poll_seconds: float = 0.05,
    stale_age_seconds: float = 2.0,
) -> Optional[str]:
    """Wait briefly for a live ``index.lock`` holder or reclaim an orphaned 0-byte ``index.lock``.

    A read-only ``git status`` killed by ``SIGKILL`` on timeout (if invoked without
    ``--no-optional-locks``) leaves a 0-byte ``<git-dir>/index.lock`` with no open file descriptor.
    Because coordinator mutations happen in a throwaway worktree, ``aw ipd finalize`` only hits the
    target worktree's ``index.lock`` at ``_release_own_plan_edit_before_landing`` and
    ``land_worktree_commit`` (``git merge --ff-only``).

    Safety invariants:
      * Fast path: if ``<git-dir>/index.lock`` does not exist, returns ``None`` immediately with no
        subprocess call and no ``/proc`` scan.
      * Never unlinks a non-empty ``index.lock`` (``st_size > 0`` means a writer wrote index bytes).
      * Never unlinks a lockfile held open by a live process (verified via ``/proc/<pid>/fd`` inode
        match on Linux, or by requiring ``age >= stale_age_seconds`` when ``/proc`` is unavailable).
    """
    lock_path = _resolve_index_lock_path(repo_root)
    if lock_path is None or not lock_path.exists():
        return None

    deadline = time.monotonic() + max(0.0, float(max_wait_seconds))
    while True:
        try:
            st = lock_path.stat()
        except OSError:
            return None

        if st.st_size == 0:
            held = _is_lockfile_open_by_live_process(lock_path)
            age = max(0.0, time.time() - st.st_mtime)
            if held is False or (held is None and age >= stale_age_seconds):
                try:
                    lock_path.unlink()
                    return f"reclaimed orphaned 0-byte {lock_path.name}"
                except OSError:
                    return None

        if time.monotonic() >= deadline:
            return None
        time.sleep(poll_seconds)


def _release_own_plan_edit_before_landing(
    repo_root: Path,
    plan_rel: str,
    *,
    landed: str,
    dest_rel: str,
    mirrored_bytes: str,
    committed_bytes: Optional[str],
) -> Optional[str]:
    """Clear the transaction's OWN uncommitted plan edit from the shared tree, or leave it alone.

    WHY THIS IS NECESSARY AND IS NOT A FORCED MERGE. THIS WAS FOUND BY A TEST WRITTEN FOR THIS CHANGE,
    not predicted: an executing agent normally ticks its own `E-*` items and fills its `V-*` evidence
    and has NOT COMMITTED those edits when finalize runs. MEASURED on the pre-change code, finalize
    succeeded and carried those uncommitted bytes into the lifecycle commit. With the mutation moved
    into a coordinator worktree, the shared tree still holds that dirty plan file, so
    `git merge --ff-only` REFUSES ("Your local changes to the following files would be overwritten by
    merge"), and the single most common finalize in the repository would start failing.

    THE DISTINCTION THAT MAKES THIS SAFE, and it is the whole point. The refusal exists to protect
    bytes that would be LOST. Here they cannot be lost, and that is PROVED rather than assumed before
    anything is written:

    * the shared tree's bytes at the plan's original path are EXACTLY the bytes this transaction
      mirrored into its worktree, i.e. the INPUT to the commit that just landed; and
    * the landed commit's blob at the plan's destination path is EXACTLY what the worktree produced
      from those bytes.

    So the content is carried by the coordinator commit (which becomes durable once landed; if
    landing refuses, rollback restores these bytes provided no peer wrote to the origin), and dropping
    the working-tree copy at the OLD path is precisely what "the plan moved" means. If EITHER check fails
    the bytes are somebody else's (or are not accounted for), and this function writes NOTHING and
    returns None, leaving :func:`land_worktree_commit` to refuse and report - which is exactly the
    contended arm, and it must keep refusing.

    NARROW BY CONSTRUCTION: it touches ONE path, the plan's own original path, and never inspects or
    clears anything else in the tree. A co-worker's unrelated dirty file needs no clearing anyway,
    because a fast-forward that does not write it does not care that it is dirty (measured).

    Returns the operation performed (for the record), or None when nothing was cleared.
    """
    plan_abs = repo_root / plan_rel
    try:
        current = plan_abs.read_text(encoding="utf-8")
    except OSError:
        return None  # absent: nothing of ours to clear, and the merge decides
    if current.replace("\r\n", "\n") != mirrored_bytes.replace("\r\n", "\n"):
        return None  # somebody else's content: refuse to touch it
    if committed_bytes is None:
        return None
    rc, blob, _err = _git(repo_root, ["show", f"{landed}:{dest_rel}"])
    if rc != 0 or blob.replace("\r\n", "\n") != committed_bytes.replace("\r\n", "\n"):
        # The landed commit does not demonstrably carry these bytes, so clearing them could lose
        # content. Fail closed: leave the tree alone and let the merge refuse.
        return None
    _clear_stale_or_wait_index_lock(repo_root)
    # THE MINIMAL OPERATION: restore this ONE path to what HEAD already says, which is the state the
    # fast-forward expects to rename FROM. It is not `reset --hard`, not `checkout -f`, and not a
    # forced merge: it is a single path whose current content is provably carried by the commit about
    # to land, so nothing can be lost.
    rc, _out, _err = _git(repo_root, ["checkout", "HEAD", "--", plan_rel])
    if rc == 0:
        return f"released this transaction's own uncommitted edit at {plan_rel}"
    return None


def land_worktree_commit(
    repo_root: Path, landed: str, *, expected_base: Optional[str] = None
) -> ReconcileLanding:
    """Advance the shared checkout onto ``landed`` with a REFUSING fast-forward, and classify.

    THE SINGLE OPERATION, deliberately: `git merge --ff-only <landed>` moves the ref AND updates the
    working tree at once, and it is the operation whose refusal protects a co-worker. Never
    `update-ref` first (see the module comment above), and never resolve a refusal by forcing it
    (`git checkout -f`, `git reset --hard`, or a manual file move): git's refusal is protecting a
    co-worker's uncommitted bytes and destroying them is the exact harm this change exists to stop.

    THE THREE ARMS, each measured rather than inferred:

    * CLEAN (rc=0): "Updating <old>..<new> / Fast-forward". An unrelated peer's dirty or staged file
      is untouched and its bytes are verbatim.
    * REFUSED (rc=1, `error:`): a local change to (or an untracked squatter at) a path the merge would
      write, or an active `index.lock` that could not be acquired. HEAD is NOT advanced and the working
      tree keeps the peer's content.
    * RACED (rc=128, `fatal: Not possible to fast-forward`): a peer commit landed since the snapshot,
      so the branch DIVERGED and no fast-forward exists. HEAD is NOT advanced and the tree is clean.

    ``expected_base`` is optional and diagnostic only: when given and the branch has already moved off
    it, the RACED detail says so explicitly instead of leaving the operator to infer it.
    """
    _clear_stale_or_wait_index_lock(repo_root)
    rc, out, err = _git(repo_root, ["merge", "--ff-only", landed])
    combined = f"{out}\n{err}".strip()
    if rc == 0:
        # "Already up to date." means the ref ALREADY pointed at (or past) `landed`, so this call did
        # not land anything and the working tree was not touched. That is the no-op ordering bug, and
        # it must not be reported as a successful reconciliation.
        if "already up to date" in combined.lower():
            return ReconcileLanding(
                RECONCILED_RACED,
                rc,
                (
                    f"the branch already pointed at or past {landed[:12]}, so the fast-forward was a "
                    "NO-OP and the shared working tree was NOT updated. Something advanced the ref "
                    "before this reconciliation ran (a separate `update-ref` is the classic cause); "
                    f"git said: {combined}"
                ),
            )
        return ReconcileLanding(RECONCILED_OK, rc, combined or "fast-forwarded")

    lowered = combined.lower()
    if any(marker in lowered for marker in _MERGE_REFUSAL_MARKERS):
        paths = _parse_merge_refusal_paths(combined)
        named = ", ".join(paths) if paths else "(git named no path)"
        return ReconcileLanding(
            RECONCILED_REFUSED,
            rc,
            (
                f"git REFUSED to fast-forward the shared checkout onto {landed[:12]} because landing "
                f"it would overwrite local changes at: {named}. The branch was NOT advanced and those "
                "bytes are intact; that refusal is CORRECT and must not be forced. Those bytes belong "
                "to another party and under repository rules this agent may not commit or stash them. "
                "Re-running the same command once the contention clears is sufficient (re-run the "
                f"command once contention clears). Coordinator commit: {landed[:12]}. git said: {combined}"
            ),
            paths,
        )

    if "index.lock" in lowered:
        return ReconcileLanding(
            RECONCILED_REFUSED,
            rc,
            (
                f"git REFUSED to fast-forward the shared checkout onto {landed[:12]} because the git "
                "index lock (index.lock) was held in the target checkout. The branch was NOT advanced "
                "and the working tree is intact; that refusal is CORRECT and must not be forced. "
                "Re-running the same command once the contention clears is sufficient (re-run the "
                f"command once contention clears). Coordinator commit: {landed[:12]}. git said: {combined}"
            ),
            ("index.lock",),
        )

    detail = (
        f"the shared branch could not be fast-forwarded onto {landed[:12]}: it has DIVERGED, so a peer "
        f"commit landed since this transaction's snapshot. Coordinator commit: "
        f"{landed[:12]} (cherry-pick or retry); the branch was NOT moved. git said: {combined}"
    )
    if expected_base:
        rc_now, now, _e = _git(repo_root, ["rev-parse", "HEAD"])
        current = now.strip() if rc_now == 0 else ""
        if current and current != expected_base:
            detail += f" The branch moved from {expected_base[:12]} to {current[:12]} meanwhile."
    return ReconcileLanding(RECONCILED_RACED, rc, detail)


_OPEN_BACKLOG_PREFIX = ".aw/records/backlog/open/"
_META_LOG_PREFIX = ".aw/records/meta/"
_BACKLOG_SUMMARY_CTRL_RE = re.compile(r"[\x00-\x1f\x7f]")


def _normalize_reconcile_rel_path(raw_path: str) -> str:
    """Normalize separators to POSIX slashes and strip leading ``./`` prefixes."""
    norm = raw_path.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    return norm


def _extract_markdown_summary_paragraph(text: str) -> str:
    """Return the first non-empty paragraph under a ``## Summary`` heading, or ``""``."""
    lines = text.lstrip("\ufeff").splitlines()
    in_summary = False
    para_lines: List[str] = []
    for line in lines:
        stripped = line.strip()
        if not in_summary:
            if re.match(r"^##[ \t]+Summary[ \t]*$", stripped, re.IGNORECASE):
                in_summary = True
            continue
        if stripped.startswith("#"):
            break
        if not stripped:
            if para_lines:
                break
            continue
        para_lines.append(stripped)
    return " ".join(para_lines).strip()


def _sanitize_backlog_summary(raw: Optional[str]) -> str:
    """Sanitize a backlog item summary for metadata-log output safety."""
    if not raw:
        return ""
    cleaned = str(raw).replace("\u2014", "-").replace("\u2013", "-")
    cleaned = re.sub(r"[\r\n\t\v\f]+", " ", cleaned)
    cleaned = _BACKLOG_SUMMARY_CTRL_RE.sub("", cleaned)
    cleaned = (
        unicodedata.normalize("NFKD", cleaned).encode("ascii", "ignore").decode("ascii")
    )
    cleaned = _BACKLOG_SUMMARY_CTRL_RE.sub("", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) > 120:
        cleaned = cleaned[:117] + "..."
    return cleaned


def auto_reconcile_new_open_backlog_paths(
    repo_root: Path,
    base_head: str,
    out_of_scope: Sequence[str],
    *,
    source_label: str = "aw ipd finalize",
) -> Dict[str, str]:
    """Return audited scope-reconciliation reasons for newly added open backlog items.

    Inspects ``out_of_scope`` for direct children under ``.aw/records/backlog/open/*.backlog.md``
    that did not exist at ``base_head`` (along with their optional newly added companion metadata
    logs ``.aw/records/meta/<id6>.jsonl``). Fails closed and excludes any modified, deleted, moved,
    symlinked, unreadable, malformed, non-``open``, or corrupt-log path, and excludes any orphan
    metadata log.
    """
    from agent_workflows import artifact_core as _core
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import artifact_naming as _naming
    from agent_workflows import backlog as _backlog
    from agent_workflows.migrations.chain import MetadataSchemaError

    base = (base_head or "").strip()
    if not base or base == "unversioned" or base.startswith("-") or not out_of_scope:
        return {}

    repo_root = Path(repo_root)
    try:
        repo_resolved = repo_root.resolve()
    except OSError:
        return {}

    out_of_scope_by_norm: Dict[str, List[str]] = {}
    raw_backlog_entries: List[Tuple[str, str, str]] = []
    for raw_path in out_of_scope:
        if not isinstance(raw_path, str):
            continue
        norm_path = _normalize_reconcile_rel_path(raw_path)
        out_of_scope_by_norm.setdefault(norm_path, []).append(raw_path)
        if not norm_path.startswith(_OPEN_BACKLOG_PREFIX):
            continue
        filename = norm_path[len(_OPEN_BACKLOG_PREFIX) :]
        if (
            not filename
            or "/" in filename
            or not filename.endswith(".backlog.md")
            or filename == ".backlog.md"
            or ".." in norm_path.split("/")
        ):
            continue
        raw_backlog_entries.append((raw_path, norm_path, filename))

    if not raw_backlog_entries:
        return {}

    candidates: List[Tuple[str, str, str, str, Any, Optional[bool]]] = []
    for raw_path, norm_path, filename in raw_backlog_entries:
        try:
            full_path = repo_root / norm_path
            if not full_path.is_file() or full_path.is_symlink():
                continue
            resolved_full = full_path.resolve()
            try:
                resolved_full.relative_to(repo_resolved)
            except ValueError:
                continue

            text = full_path.read_text(encoding="utf-8")

            mirror_id_raw = _meta.read_mirror_id6(text)
            if mirror_id_raw and _core.is_valid_artifact_id(mirror_id_raw):
                mirror_meta_path = (
                    repo_root / f"{_META_LOG_PREFIX}{mirror_id_raw}.jsonl"
                )
                if mirror_meta_path.is_symlink():
                    try:
                        mirror_meta_path.resolve().relative_to(repo_resolved)
                    except ValueError:
                        continue

            st, log_has_history, log_error = _backlog.read_item_state(
                full_path, text, repo_root=repo_root
            )
            if log_error is not None:
                continue

            fname_parts = _naming.identity_parts(filename)
            fname_id: Optional[str] = None
            if fname_parts and fname_parts[3]:
                cand_f = fname_parts[3].strip().lower()
                if _core.is_valid_artifact_id(cand_f):
                    fname_id = cand_f

            content_id_raw: Optional[str] = mirror_id_raw
            if (
                not content_id_raw
                and st is not None
                and not getattr(st, "id_derived", False)
            ):
                st_id = getattr(st, "id6", None)
                if isinstance(st_id, str) and st_id.strip():
                    content_id_raw = st_id

            content_id: Optional[str] = None
            if content_id_raw is not None and content_id_raw.strip():
                cand_c = content_id_raw.strip().lower()
                if not _core.is_valid_artifact_id(cand_c):
                    continue
                content_id = cand_c

            if fname_id and content_id and fname_id != content_id:
                continue

            bid6 = content_id or fname_id
            if not bid6 or not _core.is_valid_artifact_id(bid6):
                continue

            if log_has_history is None:
                meta_disk = repo_root / f"{_META_LOG_PREFIX}{bid6}.jsonl"
                if meta_disk.is_file() and not meta_disk.is_symlink():
                    try:
                        meta_disk.resolve().relative_to(repo_resolved)
                    except ValueError:
                        continue
                    ctx = _meta.legacy_context(repo_root)
                    with _meta.ephemeral_if_uninitialized():
                        _meta.read(bid6, project_context=ctx)
                        _meta.history(bid6, project_context=ctx)

            candidates.append((raw_path, norm_path, bid6, text, st, log_has_history))
        except (OSError, UnicodeDecodeError, ValueError, MetadataSchemaError):
            continue

    if not candidates:
        return {}

    query_set: Set[str] = set()
    for _raw_path, norm_path, bid6, _text, _st, _log_has_history in candidates:
        query_set.add(norm_path)
        query_set.add(f"{_META_LOG_PREFIX}{bid6}.jsonl")
    query_paths = sorted(query_set)

    rc, stdout, _stderr = _git(
        repo_root,
        ["ls-tree", "-r", "-z", "--name-only", base, "--", *query_paths],
    )
    if rc != 0:
        return {}
    existed_at_base: Set[str] = {
        _normalize_reconcile_rel_path(entry) for entry in stdout.split("\x00") if entry
    }

    label = (source_label or "aw ipd finalize").strip() or "aw ipd finalize"
    reasons: Dict[str, str] = {}
    for raw_path, norm_path, bid6, text, st, log_has_history in candidates:
        meta_norm = f"{_META_LOG_PREFIX}{bid6}.jsonl"
        if norm_path in existed_at_base or meta_norm in existed_at_base:
            continue

        raw_summary: Optional[str] = None
        try:
            if log_has_history is not None and st is not None:
                raw_summary = _backlog.item_from_state(st).summary
            else:
                raw_summary = _backlog.item_from_text(text).summary
        except (OSError, ValueError, MetadataSchemaError):
            raw_summary = None
        if not (raw_summary or "").strip():
            raw_summary = _extract_markdown_summary_paragraph(text)
        summary = _sanitize_backlog_summary(raw_summary)

        if summary:
            backlog_reason = (
                f"newly added open backlog item {bid6}: {summary} "
                f"(auto-reconciled by {label})"
            )
            meta_reason = (
                f"metadata log for newly added open backlog item {bid6}: {summary} "
                f"(auto-reconciled by {label})"
            )
        else:
            backlog_reason = (
                f"newly added open backlog item {bid6} (auto-reconciled by {label})"
            )
            meta_reason = (
                f"metadata log for newly added open backlog item {bid6} "
                f"(auto-reconciled by {label})"
            )

        reasons[raw_path] = backlog_reason

        meta_raw_paths = out_of_scope_by_norm.get(meta_norm)
        if meta_raw_paths:
            try:
                meta_full = repo_root / meta_norm
                if meta_full.is_file() and not meta_full.is_symlink():
                    meta_full.resolve().relative_to(repo_resolved)
                    for meta_raw in meta_raw_paths:
                        reasons[meta_raw] = meta_reason
            except (OSError, ValueError):
                pass

    return reasons


class ReconcileOutcome(NamedTuple):
    """The result of the two-way scope reconciliation (Order 05, 62hom-hab21).

    ``ok`` is True when every out-of-scope path has a recorded reason and every in-scope-unmodified
    path has an acknowledgment (so finalize may proceed). ``reasons``/``acks`` are the collected
    answers to write verbatim into the terminal record. ``missing`` lists the unanswered items when
    ``ok`` is False (headless fail-closed). ``needs_input_command`` is the exact re-invocation to
    supply them.
    """

    ok: bool
    reasons: Dict[str, str]
    acks: Dict[str, str]
    missing_reasons: Tuple[str, ...]
    missing_acks: Tuple[str, ...]
    needs_input_command: str


def _reconcile_scope(
    plan_selector: str,
    actor: str,
    message: str,
    out_of_scope: List[str],
    in_scope_unmodified: List[str],
    *,
    scope_reasons: Optional[Dict[str, str]] = None,
    scope_acks: Optional[Dict[str, str]] = None,
    interactive: bool = False,
    prompt=None,
    widened: Optional[Sequence[str]] = None,
) -> ReconcileOutcome:
    """Reconcile the two-way scope delta (Order 05 62hom-hab21). SURFACES + ATTRIBUTES; does not judge.

    For each OUT-OF-SCOPE changed path a non-empty REASON is required (recorded -> proceed; empty ->
    refuse). For each IN-SCOPE-UNMODIFIED declared path a one-word ACKNOWLEDGMENT is required
    (acknowledge -> proceed). Answers come from the ``--scope-reason``/``--scope-ack`` flag maps
    (headless) or, on a TTY, from ONE batched ``prompt`` callback. A headless run with a non-empty
    delta and MISSING answers is fail-closed (``ok=False``) and names the exact re-invocation.

    ``widened`` (rcptwiden `89tiv-pec73` E-04) is the set of paths this execution ADDED to ``Scope-Paths``
    after begin, under the accepted additive widening. Each one requires a reason UNCONDITIONALLY,
    which is a demand this function must make ITSELF rather than inherit from ``out_of_scope``:
    ``finalize_precheck`` judges out-of-scope against the RECEIPT's OLD fence, so an added path that is
    only UNCOMMITTED never enters ``out_of_scope`` at all (measured: ``out_of_scope_paths: []``,
    ``disregarded_unowned_paths: ['tests/test_extra.py']``). Expressing the requirement through that
    set would therefore have shipped the LENIENT form while the plan claimed the strict one.

    IT MUST ALSO NOT DOUBLE-DEMAND. In the COMMITTED-cohesive case the same path DOES appear in
    ``out_of_scope``, so the two demands would otherwise both fire for one path and the terminal record
    would name it twice. The requirement is therefore an ORDERED UNION, keyed by path, so ONE
    ``--scope-reason`` per path satisfies both in either variant.
    """
    reasons: Dict[str, str] = dict(scope_reasons or {})
    acks: Dict[str, str] = dict(scope_acks or {})
    widened_paths: List[str] = list(widened or [])

    # ONE demand per path: every out-of-scope path plus every widened path, order-stable, deduped.
    reason_required: List[str] = list(out_of_scope)
    for p in widened_paths:
        if p not in reason_required:
            reason_required.append(p)

    # Clean delta: nothing to reconcile.
    if not reason_required and not in_scope_unmodified:
        return ReconcileOutcome(True, {}, {}, (), (), "")

    # Interactive: collect only still-missing answers via ONE batched prompt (TTY).
    if interactive and prompt is not None:
        unanswered_reasons = [
            p for p in reason_required if not reasons.get(p, "").strip()
        ]
        unanswered_acks = [
            p
            for p in in_scope_unmodified
            if p not in acks and p not in set(widened_paths)
        ]
        if unanswered_reasons or unanswered_acks:
            collected = prompt(unanswered_reasons, unanswered_acks)
            # prompt returns ({path: reason}, {path: ack}); empty/None reason means "not given".
            for p, why in (collected.get("reasons") or {}).items():
                if why is not None and str(why).strip():
                    reasons[p] = str(why).strip()
            for p, note in (collected.get("acks") or {}).items():
                acks[p] = (
                    str(note).strip()
                    if note is not None and str(note).strip()
                    else "acknowledged"
                )

    missing_reasons = tuple(
        p for p in reason_required if not reasons.get(p, "").strip()
    )
    # An in-scope-unmodified path is acknowledge-and-proceed; a missing ack in headless mode is
    # still surfaced (fail-closed) so the deviation cannot be silently skipped, but any non-empty
    # note (default "not-needed"/"acknowledged") satisfies it.
    #
    # A WIDENED path is NEVER also demanded as an ack. It was added to `Scope-Paths` precisely because
    # the execution needed to touch it, so it is by construction not "declared but unmodified"; and if
    # it somehow were, the widening reason already covers it. Demanding both for one path would make
    # the honest declaration cost two answers where the concealed edit costs none.
    missing_acks = tuple(
        p for p in in_scope_unmodified if p not in acks and p not in set(widened_paths)
    )

    # Build the exact re-invocation to supply the missing answers headlessly.
    parts = [
        f"aw ipd finalize {plan_selector} --actor {actor!r} --message {message!r} --apply"
    ]
    widened_set = set(widened_paths)
    for p in missing_reasons:
        if p in widened_set:
            parts.append(
                f"--scope-reason {p}=<why-this-path-had-to-be-added-to-Scope-Paths>"
            )
        else:
            parts.append(f"--scope-reason {p}=<why-this-out-of-scope-edit-was-needed>")
    for p in missing_acks:
        parts.append(f"--scope-ack {p}[=not-needed]")
    needs_cmd = " ".join(parts)

    ok = not missing_reasons and not missing_acks
    return ReconcileOutcome(ok, reasons, acks, missing_reasons, missing_acks, needs_cmd)


def _reconciliation_history_note(
    reasons: Dict[str, str],
    acks: Dict[str, str],
    widened: Optional[Sequence[str]] = None,
) -> str:
    """Render the reconciliation answers as a compact, verbatim note for the terminal record.

    A path this execution ADDED to ``Scope-Paths`` is labelled ``widened-scope`` rather than
    ``out-of-scope`` (rcptwiden `89tiv-pec73` E-04), because those are different acts and the permanent
    record should not conflate them: an out-of-scope edit went OUTSIDE the declared fence, while a
    widened path was DECLARED before the finalize that accepted it. Each path appears exactly ONCE
    even when it is both (the committed-cohesive case), so one supplied reason reads as one record.
    """
    widened_set = set(widened or [])

    def _one_line(text: object) -> str:
        # A history record is ONE line, so an operator-supplied reason with a line break is
        # collapsed here (as `artifact_meta._format_scope_exceeded_value` already does for the metadata field).
        # Without it the reason broke the history line, and since 24nef-poc55 the metadata writer
        # refuses such a message outright, which rolled the whole finalize back.
        return re.sub(r"\s+", " ", str(text or "")).strip()

    bits: List[str] = []
    for p in sorted(reasons):
        label = "widened-scope" if p in widened_set else "out-of-scope"
        bits.append(f"{label} {p}: {_one_line(reasons[p])}")
    for p in sorted(acks):
        bits.append(f"in-scope-unmodified {p}: {_one_line(acks[p])}")
    if not bits:
        return ""
    return "Scope reconciliation - " + "; ".join(bits)


# --------------------------------------------------------------------------------------
# RECORDING ONLY, VERDICT UNCHANGED (IPD 88yaf-xib71, backlog 76zec-hek51, OQ-01, OQ-02).
#
# WHY THIS PLAN RECORDS RATHER THAN RE-DECIDES:
# It rests on the measured asymmetry the repository already relies on in _run_record_committed_paths:
# a weak-evidence failure can only cause a missing demand, never a false claim written into permanent
# history. F-07 directly measured the opposite direction: a false demand is auto-answered by the
# runner and writes "changed by the plan's approved execution" into immutable history for a path
# the plan never touched (a fabricated claim). By recording the disregarded paths instead of demanding
# reasons, the verdict is unchanged and no false claims are manufactured.
#
# WHAT THIS DOES NOT FIX:
# The path is still excused and no reason is demanded for it. A reader who believes the
# justify-or-refuse loop is closed end to end would be wrong. Backlog item 76zec-hek51 and OQ-01
# remain the residue's carriers for the maintainer ruling on whether unattributable paths should
# ultimately be demanded or excused.
# --------------------------------------------------------------------------------------


def _disregarded_history_note(
    paths: Sequence[str],
    attribution_source: Optional[str] = None,
) -> str:
    """Render the no-evidence disregarded class as a compact, capped note for the terminal record.

    Per E-03: Names at most the first 5 paths in sorted order, always stating the total count
    unconditionally. Capped to prevent unbounded history lines in shared checkouts (PR-301, F-06).
    When empty, returns empty string.
    """
    if not paths:
        return ""
    sorted_paths = sorted(paths)
    total = len(sorted_paths)
    source = attribution_source or "unknown"
    head = sorted_paths[:5]
    named = ", ".join(head)
    if total > 5:
        residual = total - 5
        named = f"{named} (... and {residual} more; see disregarded_no_evidence_paths in the finalize evidence)"
    return (
        f"Scope attribution - {total} changed path(s) OUTSIDE Scope-Paths were DISREGARDED as not "
        f"attributable to this execution (evidence: {source}), so no --scope-reason was demanded for them: {named}"
    )


# --------------------------------------------------------------------------------------
# WARN AND RECORD ONLY, VERDICT UNCHANGED (IPD 31rut-ras68, backlog 86war-yoq51, OQ-01).
#
# WHY THIS WARNS RATHER THAN REFUSES:
# Across the executed corpus, 6 finalizes were auto-acknowledged with every declared path
# unmodified, and every one of them legitimately landed work (committed before the begin
# baseline, or declared paths later deleted by their own attributed commits). A bare refusal
# keyed on this predicate would therefore have refused 6 valid executions while catching 0
# real losses. Worked example: 20260824-8t5ghsgi-01-13biq-kus49 states in its own recorded ack:
# "committed in b78501b before the begin baseline".
#
# WHAT THIS DOES NOT FIX:
# The finalize still succeeds (the verdict is unchanged), the auto-ack is unchanged, and
# an execution that genuinely did nothing is still recorded executed. The refuse-or-warn
# direction awaits the maintainer; OQ-01 and backlog 86war-yoq51 remain the residue's carriers.
# Separately, the sibling loss mechanism (work modified but never committed, which actually
# affected 13not-xay60) is NOT this gate's and is carried by 97guk-cox12, so a reader does not conflate
# the two.
# --------------------------------------------------------------------------------------


def _empty_declared_scope_history_note(
    all_declared_unmodified: bool,
    paths: Sequence[str],
) -> str:
    """Render the all-declared-unmodified scope delta fact as a compact, capped note.

    Per IPD 31rut-ras68 E-02:
    Names at most the first 5 paths in sorted order, always stating the total count
    unconditionally. Capped to prevent unbounded history lines in shared checkouts.
    When all_declared_unmodified is False, returns empty string.
    """
    if not all_declared_unmodified:
        return ""
    sorted_paths = sorted(paths)
    total = len(sorted_paths)
    head = sorted_paths[:5]
    named = ", ".join(head)
    if total > 5:
        residual = total - 5
        named = f"{named} (... and {residual} more; see in_scope_unmodified in the finalize evidence)"
    return (
        f"Scope delta - no declared Scope-Paths were modified since the frozen base "
        f"({total} declared path(s) unmodified; work may have landed before the begin baseline or not at all): {named}"
    )


def _disregarded_history_note_compact(
    paths: Sequence[str],
    attribution_source: Optional[str],
    max_len: int,
) -> str:
    """Count-only fallback for ``_disregarded_history_note`` when history message nears the cap."""
    if not paths:
        return ""
    total = len(paths)
    source = attribution_source or "unknown"
    return (
        f"Scope attribution - {total} changed path(s) OUTSIDE Scope-Paths were DISREGARDED as not "
        f"attributable to this execution (evidence: {source}; sample paths omitted to stay within "
        f"{max_len}-character cap; see disregarded_no_evidence_paths in finalize evidence)"
    )


def _empty_declared_scope_history_note_compact(
    all_declared_unmodified: bool,
    paths: Sequence[str],
    max_len: int,
) -> str:
    """Count-only fallback for ``_empty_declared_scope_history_note`` when history message nears the cap."""
    if not all_declared_unmodified:
        return ""
    total = len(paths)
    return (
        f"Scope delta - no declared Scope-Paths were modified since the frozen base "
        f"({total} declared path(s) unmodified; sample paths omitted to stay within "
        f"{max_len}-character cap; see in_scope_unmodified in finalize evidence)"
    )


def _join_history_notes(base_message: str, notes: Sequence[str]) -> str:
    """Append each non-empty bracketed note to ``base_message`` in order."""
    out = base_message
    for note in notes:
        if note:
            out = f"{out} [{note}]"
    return out


class _ComposedHistoryMessage(NamedTuple):
    """Result of composing the bounded metadata history message and unabridged commit body."""

    history_message: str
    full_message: str
    reduced: bool
    reduction: Optional[Dict[str, Any]]


def _compose_finalize_history_message(
    base_message: str,
    *,
    reasons: Dict[str, str],
    acks: Dict[str, str],
    widened: Sequence[str],
    disregarded_paths: Sequence[str],
    attribution_source: Optional[str],
    all_declared_unmodified: bool,
    in_scope_unmodified: Sequence[str],
    receiptless_note: str,
    has_lifecycle_commit: bool,
    run_id: Optional[str],
    max_len: Optional[int] = None,
) -> _ComposedHistoryMessage:
    """Compose the finalize history message within ``MAX_PROSE_DESCRIPTIVE_LEN``.

    Preserves exact verbatim output when the composed message is at most ``max_len`` characters.
    Never silently truncates the caller's bare ``base_message``: if ``base_message`` alone exceeds
    ``max_len`` or leaves insufficient room for the minimal count-only summary and reduction
    notice, returns the unabridged message unchanged so ``artifact_meta._check_string_safety``
    refuses fail-closed.

    When auto-assembled scope notes push the composed message over ``max_len``, summarizes the
    reconciliation note (and falls back disregarded/empty-declared notes to counts-only if needed)
    with explicit inline and structured content-alteration recording pointing only to durable
    locations that actually exist for this finalize.
    """
    from agent_workflows import attention_contract as _ac

    cap = _ac.MAX_PROSE_DESCRIPTIVE_LEN if max_len is None else max_len

    recon_note = _reconciliation_history_note(reasons, acks, widened)
    disregarded_note = _disregarded_history_note(disregarded_paths, attribution_source)
    empty_declared_note = _empty_declared_scope_history_note(
        all_declared_unmodified, in_scope_unmodified
    )
    full_message = _join_history_notes(
        base_message,
        (recon_note, disregarded_note, empty_declared_note, receiptless_note),
    )
    original_length = len(full_message)

    if original_length <= cap:
        return _ComposedHistoryMessage(full_message, full_message, False, None)

    # Never silently truncate a caller's bare message.
    if len(base_message) > cap:
        return _ComposedHistoryMessage(full_message, full_message, False, None)

    widened_set = set(widened or [])

    def _one_line(text: object) -> str:
        return re.sub(r"\s+", " ", str(text or "")).strip()

    out_of_scope_entries = [
        f"out-of-scope {p}: {_one_line(reasons[p])}"
        for p in sorted(reasons)
        if p not in widened_set
    ]
    widened_entries = [
        f"widened-scope {p}: {_one_line(reasons[p])}"
        for p in sorted(reasons)
        if p in widened_set
    ]
    unmodified_entries = [
        f"in-scope-unmodified {p}: {_one_line(acks[p])}" for p in sorted(acks)
    ]

    categorized: Tuple[Tuple[str, str, List[str]], ...] = (
        ("out_of_scope", "out-of-scope", out_of_scope_entries),
        ("widened_scope", "widened-scope", widened_entries),
        ("in_scope_unmodified", "in-scope-unmodified", unmodified_entries),
    )
    total_counts: Dict[str, int] = {
        key: len(entries) for key, _label, entries in categorized
    }
    all_entries: List[Tuple[str, str]] = [
        (key, entry) for key, _label, entries in categorized for entry in entries
    ]

    full_record_locations: List[str] = []
    if has_lifecycle_commit:
        full_record_locations.append("lifecycle commit message")
    full_record_locations.append("finalize evidence (scope_reconciliation)")
    clean_run_id = _one_line(run_id) if run_id else ""
    if clean_run_id:
        full_record_locations.append(f"run record ({clean_run_id})")
    if reasons:
        full_record_locations.append("meta log out_of_scope_paths/widened_paths")
    locations_str = ", ".join(full_record_locations)

    count_parts = [
        f"{label}={len(entries)}" for _key, label, entries in categorized if entries
    ]
    counts_summary = ", ".join(count_parts)

    def _counts_for(
        included_items: Sequence[Tuple[str, str]],
    ) -> Tuple[Dict[str, int], Dict[str, int]]:
        inc: Dict[str, int] = {
            "out_of_scope": 0,
            "widened_scope": 0,
            "in_scope_unmodified": 0,
        }
        for cat_key, _entry in included_items:
            inc[cat_key] += 1
        omit: Dict[str, int] = {
            k: total_counts[k] - inc[k]
            for k in ("out_of_scope", "widened_scope", "in_scope_unmodified")
        }
        return inc, omit

    def _render_summarized_recon(included_items: Sequence[Tuple[str, str]]) -> str:
        _inc, omit = _counts_for(included_items)
        total_omit = sum(omit.values())
        omit_parts = [
            f"{label}={omit[k]}" for k, label, _entries in categorized if omit[k] > 0
        ]
        omit_str = (
            f"{total_omit} omitted ({', '.join(omit_parts)})"
            if total_omit > 0
            else "0 omitted"
        )
        notice = (
            f"history message reduced from {original_length} to fit {cap}-character cap; "
            f"{omit_str}; full verbatim list in {locations_str}"
        )
        if included_items:
            entries_str = "; ".join(entry for _cat_key, entry in included_items)
            return (
                f"Scope reconciliation (summarized: {counts_summary}) - "
                f"{entries_str}; ({notice})"
            )
        return f"Scope reconciliation (summarized: {counts_summary}) - {notice}"

    has_recon = bool(all_entries)
    min_recon = _render_summarized_recon(()) if has_recon else ""

    cur_disregarded = disregarded_note
    cur_empty = empty_declared_note

    def _candidate_len(r_note: str, d_note: str, e_note: str) -> int:
        return len(
            _join_history_notes(
                base_message, (r_note, d_note, e_note, receiptless_note)
            )
        )

    if _candidate_len(min_recon, cur_disregarded, cur_empty) > cap and cur_empty:
        cur_empty = _empty_declared_scope_history_note_compact(
            all_declared_unmodified, in_scope_unmodified, cap
        )
    if _candidate_len(min_recon, cur_disregarded, cur_empty) > cap and cur_disregarded:
        cur_disregarded = _disregarded_history_note_compact(
            disregarded_paths, attribution_source, cap
        )

    # If minimal fallback notes still cannot fit, do not slice base_message; let artifact_meta refuse.
    if _candidate_len(min_recon, cur_disregarded, cur_empty) > cap:
        return _ComposedHistoryMessage(full_message, full_message, False, None)

    if has_recon:
        if (
            cur_disregarded != disregarded_note or cur_empty != empty_declared_note
        ) and _candidate_len(recon_note, cur_disregarded, cur_empty) <= cap:
            best_recon = recon_note
            included_counts = dict(total_counts)
            omitted_counts = {
                "out_of_scope": 0,
                "widened_scope": 0,
                "in_scope_unmodified": 0,
            }
        else:
            included: List[Tuple[str, str]] = []
            best_recon = min_recon
            for entry in all_entries:
                trial_included = included + [entry]
                trial_recon = _render_summarized_recon(trial_included)
                if _candidate_len(trial_recon, cur_disregarded, cur_empty) <= cap:
                    included = trial_included
                    best_recon = trial_recon
                else:
                    break
            included_counts, omitted_counts = _counts_for(included)
    else:
        best_recon = ""
        included_counts = dict(total_counts)
        omitted_counts = {
            "out_of_scope": 0,
            "widened_scope": 0,
            "in_scope_unmodified": 0,
        }

    history_message = _join_history_notes(
        base_message,
        (best_recon, cur_disregarded, cur_empty, receiptless_note),
    )
    reduction: Dict[str, Any] = {
        "reason": f"composed finalize history message exceeded {cap}-character metadata cap",
        "original_length": original_length,
        "final_length": len(history_message),
        "cap": cap,
        "total_counts": total_counts,
        "included_counts": included_counts,
        "omitted_counts": omitted_counts,
        "full_record_locations": full_record_locations,
    }
    return _ComposedHistoryMessage(history_message, full_message, True, reduction)


def classify_commit_refusal(
    repo_root: Path, git_stderr: str, staged: Sequence[str]
) -> Optional[str]:
    """Name a commit failure caused by something OTHER than this transaction, or None.

    WHY THIS EXISTS (measured 2026-09-06, run `run-20260906T222302Z-2985274`). Orchestrator `37sah-piw87`
    was fully eligible for retirement, the transition ran, and its lifecycle commit was rejected by
    `pre-commit` with `local-leaks ... Failed - files were modified by this hook` while that hook's own
    output said `No local leaks found.` The refusal was recorded as the generic `finalize-refused`, so
    the operator could not tell an eligibility problem from an unrelated one, and the honest retry was
    invisible. The actual cause was a CONCURRENT AGENT writing an unrelated plan file inside
    `pre-commit`'s stash/restore window: pre-commit stashes unstaged changes, runs the hooks, and
    compares tree state afterwards, so a co-worker's write during that window is attributed to
    whichever hook happened to be running. `local-leaks` was an innocent bystander (it is
    `always_run: true, pass_filenames: false`, exits nonzero only on real findings, and its only file
    write is behind `--fix`, which the hook never passes).

    This DIAGNOSES only. The caller still fails closed and still rolls back; the point is that the
    recorded reason names a transient, unrelated cause and says a retry is safe, instead of implying
    the plan or its Set was at fault. Returns a human-readable cause, or None when the failure is not
    recognizably foreign (in which case the caller keeps its existing generic message: an unrecognized
    failure must NEVER be reported as a benign race).
    """
    text = git_stderr or ""
    owned = {str(p) for p in staged}

    # pre-commit's own signature for "the tree changed under me". Its wording is stable across
    # versions; match the distinctive half rather than the full sentence.
    hook_modified = "files were modified by this hook" in text
    if not hook_modified:
        return None

    # A hook that legitimately REWRITES an owned path (a formatter fixing our own file) is NOT a
    # foreign cause: the correct response there is to re-stage and retry, which the operator does by
    # re-running. Only claim a foreign cause when a path OUTSIDE the staged set is dirty.
    rc, out, _err = _git(repo_root, ["status", "--porcelain", "--untracked-files=no"])
    if rc != 0:
        return None
    foreign: List[str] = []
    for line in out.splitlines():
        if len(line) < 4:
            continue
        entry = line[3:].strip()
        if " -> " in entry:
            entry = entry.split(" -> ", 1)[1].strip()
        if entry and entry not in owned:
            foreign.append(entry)
    if not foreign:
        return None

    shown = ", ".join(sorted(foreign)[:4])
    more = "" if len(foreign) <= 4 else f" (+{len(foreign) - 4} more)"
    return (
        "the pre-commit hooks reported the working tree changed while they ran, and "
        f"{len(foreign)} dirty path(s) outside this transaction's staged set are present: "
        f"{shown}{more}. That is the signature of a CONCURRENT WRITER (another agent or a running "
        "driver) editing a file inside pre-commit's stash/restore window, not a problem with this "
        "plan or its Set. Nothing was committed and the transaction rolled back cleanly, so a RETRY "
        "is safe once the tree settles. Note the hook named in the pre-commit output is whichever one "
        "was running when the tree changed; it is not necessarily the cause."
    )


def _lifecycle_commit_exists(
    repo_root: Path, pre_head: str, plan_id: str
) -> Optional[str]:
    """Return the lifecycle commit hash if HEAD advanced past ``pre_head`` with our commit, else None.

    Observed-state classification (E-03): we identify OUR lifecycle commit by (a) HEAD != pre_head
    and (b) the tip commit's subject carrying the deterministic `lifecycle(<id>): finalize ...`
    marker. This reads repository evidence rather than trusting that the commit subprocess ran.

    The marker grammar is `artifact_core.lifecycle_commit_prefix` (IPD `15gog-puf24` E-02), shared with the
    producer, the pre-commit gate's matcher and the run viewer's evidence reader. Deliberately the
    PREFIX and not the full finalize subject: this classifier recognizes any lifecycle verb's own
    commit, which is looser than the gate's finalize-only demand and must stay so.
    """
    from agent_workflows import artifact_core as _core

    rc, head, _err = _git(repo_root, ["rev-parse", "HEAD"])
    if rc != 0:
        return None
    head = head.strip()
    if head == pre_head:
        return None
    rc, subj, _err = _git(repo_root, ["log", "-1", "--format=%s", head])
    if rc == 0 and subj.strip().startswith(_core.lifecycle_commit_prefix(plan_id)):
        return head
    # HEAD moved but not via our marker: ambiguous - the caller classifies unknown-outcome.
    return None


def _rollback_precommit(
    repo_root: Path,
    journal: Dict[str, Any],
    *,
    shared_tree_untouched: Optional[bool] = None,
) -> Tuple[bool, str]:
    """Idempotent pre-commit rollback driven by the journal (E-02). Returns (ok, message).

    Restores the plan to its original bytes+path, removes the moved destination, and restores the
    exact prior Git-index entries for lifecycle-owned paths (never touching disjoint staged/dirty
    work). Byte-equality with the snapshot is required only when no concurrent plan-state change
    occurred; an incompatible concurrent change is classified `unknown-outcome` and stopped WITHOUT
    a destructive restore.

    IT DELIBERATELY DOES NOT TOUCH THE PLANS MANIFESTS, AND THAT IS WHAT MAKES A FAILED TRANSITION
    LEAVE NO TRACE (plan `34roz-bib41`). It used to "regenerate the plans index from the CURRENT corpus"
    as its last step, which WROTE the retired static index manifests rather than restoring whatever state they
    were in. MEASURED at HEAD `daa48f42` with `fault_injection="after_move"` against a tree that had
    no manifests: the plan was correctly restored to `pending/`, the `executed/` copy was removed and
    HEAD was unmoved, yet `git status --porcelain` went from `''` to
    untracked plans index manifest files. A rollback whose documented
    job is to restore the tree it started from was itself the only thing changing it.

    WHY NOT WRITING IS THE COMPLETE FIX, rather than snapshotting the manifests in the journal and
    restoring them. Since the mutations moved into a coordinator-owned worktree (`64yor-yes38`) and the
    manifests are GITIGNORED (so a fresh worktree never receives them and a regeneration there dies
    with it), NOTHING in the pre-commit phase writes the shared manifests. MEASURED at all three
    pre-commit fault points x both prior-state cases: at the instant this function is ENTERED the
    shared manifests are still byte-identical to their pre-attempt state in every case (absent stays
    absent, present stays byte-identical). So there is no damage here to repair, this step was the
    SOLE creator of the residue, and "restore the prior state" and "do not write" have the same
    postcondition - the second needing no journal keys, no three-state absent/present logic and no
    delete-to-restore. `_pre_commit_phase_leaves_manifests_untouched` states that invariant for the
    test that pins it, so a future change that makes the pre-commit phase write them FAILS here
    instead of silently restoring this bug.

    IT ALSO STOPS A MEASURED PEER-CLOBBER, which a restore would not have. Pre-fix, a peer that wrote
    the manifests inside the transaction window had those bytes replaced by the regeneration
    (measured: peer content gone). Not writing leaves them intact, and unlike a guarded restore it
    does not have to REFUSE (`unknown-outcome`) over a regenerable generated view, which would wedge
    an otherwise clean rollback on the last-resort path.

    CONSEQUENCE, STATED PLAINLY (plan `34roz-bib41` E-01): a rollback NO LONGER FAILS because of manifest
    trouble. The old step 4 raised through the fail-loud plans-index refresh and became
    `(False, "rollback index regeneration failed: ...")`; that arm is gone with its subject. Since
    plan `85bek-qan38` the SUCCESS path regenerates no INDEX file either (spec `45xew-rij49` 4.5: the SQLite
    metadata cache replaces the INDEX files, and AC-26's cache freshness rule replaces the refresh),
    so no finalize path writes the manifests. An absent manifest is not drift at all (plan `40bic-mav34`
    deleted the INDEX-file drift rules with the files), and escalating a rollback to
    `PHASE_UNKNOWN_OUTCOME` over a file nothing reads any more would block an operator for no safety
    gain. This function's own failure arms (destination changed, origin holds a peer's
    content, cannot remove/restore) are unaffected and still report `unknown-outcome`.

    IT DOES NOT UNDO THE FF-ONLY MERGE, AND MUST NOT LEARN TO (plan `64yor-yes38` E-08). Two cases, both
    already settled elsewhere: if the reconciliation SUCCEEDED then the lifecycle commit has landed and
    this is not the right tool at all (`_resume_post_commit` resumes a landed commit and deliberately
    never reverts one); if it REFUSED then nothing was written to the shared tree and there is nothing
    to restore. So do not add a "helpful" `git reset`/`checkout` here.

    BOTH RESTORES ARE NOW CONCURRENCY-GUARDED, which the destination's always was and the ORIGIN's was
    not. Since the transaction performs its mutations in a coordinator-owned worktree, the shared-tree
    file at ``original_path`` is NEVER TOUCHED by this transaction, so an unconditional write there
    would overwrite whatever a peer currently has. MEASURED before the guard existed: a peer's
    uncommitted edit (`- Status: approved\\nPEER EDIT IN FLIGHT, uncommitted\\n`) was replaced by the
    snapshot bytes and the peer's content was gone, and because the destructive write happens before
    the later steps, even a rollback that REPORTS failure had already destroyed it.

    ON A REFUSED RECONCILIATION (`shared_tree_untouched=True`), git provably never touched the shared
    checkout: HEAD is unmoved, MERGE_HEAD is absent, and the shared tree was never written by the
    merge. When foreign bytes exist at the origin on this arm, they belong to a peer's in-flight edit:
    step 2 leaves them untouched and rollback reports success rather than unknown-outcome, so the
    journal is cleared and a re-run works the moment contention clears. Conversely, if this transaction
    released its own uncommitted evidence before landing, `origin_written_bytes` records the released
    state and step 2 safely restores that evidence when no peer wrote over it, while leaving a peer's
    bytes intact when one did.
    """
    if not shared_tree_untouched:
        shared_tree_untouched = bool(journal.get("shared_tree_untouched", False))

    plan_root = (
        Path(journal["plan_git_root"]) if journal.get("plan_git_root") else repo_root
    )
    plan_git_mode = str(journal.get("plan_git_mode") or "in-tree")
    orig_rel = journal["original_path"]
    dest_rel = journal.get("dest_path")
    orig_abs = plan_root / orig_rel
    orig_bytes = journal["original_bytes"]
    # The bytes this transaction believes it left at the ORIGIN. Absent (the ordinary case now) means
    # the transaction never wrote there, so the correct default is to leave the file alone entirely.
    origin_written = journal.get("origin_written_bytes")

    # 1. Remove the moved destination (if the move happened) unless a concurrent change altered it.
    if dest_rel and dest_rel != orig_rel:
        dest_abs = plan_root / dest_rel
        if dest_abs.exists():
            # Only remove a destination that matches what THIS transaction wrote (our plan bytes),
            # so we never clobber a concurrent writer that legitimately owns that path.
            try:
                cur = dest_abs.read_text(encoding="utf-8")
            except OSError:
                cur = None
            expected = journal.get("moved_bytes")
            if expected is not None and cur is not None and cur != expected:
                return (
                    False,
                    "unknown-outcome: the finalize destination {0} changed since the checkpoint; "
                    "refusing a destructive restore.".format(dest_rel),
                )
            try:
                dest_abs.unlink()
            except OSError as exc:
                return (False, f"rollback could not remove {dest_rel}: {exc}")

    # 2. Restore the plan's original bytes at its original path (atomic) - but ONLY when this
    #    transaction is the party that changed that path, or the file is simply missing.
    #
    #    THE GUARD, and why it is the same shape step 1 already had. Step 1 refuses to delete a
    #    DESTINATION whose bytes are not the ones it wrote, so it cannot clobber a concurrent writer
    #    that legitimately owns that path. The ORIGIN needed no such guard while the transaction moved
    #    the file itself: nothing else could be there. Now that the move happens in a coordinator
    #    worktree, the shared-tree origin is untouched by us, so an unconditional write is an
    #    unconditional overwrite of a peer's in-flight edit. Restore only when (a) the file is absent
    #    (a genuine half-move to undo), (b) the current bytes are already what we would write (a no-op
    #    that keeps the rollback idempotent), or (c) the current bytes are exactly what THIS
    #    transaction recorded writing there. Anything else is somebody else's content: refuse with
    #    unknown-outcome naming the path, exactly as step 1 does, rather than destroy it.
    try:
        current_origin: Optional[str] = orig_abs.read_text(encoding="utf-8")
    except OSError:
        current_origin = None
    if current_origin is None:
        restore_origin = True
    elif current_origin == orig_bytes:
        restore_origin = False  # already correct; writing would be a no-op
    elif origin_written is not None and current_origin == origin_written:
        restore_origin = True  # our own mutation, so undoing it is ours to do
    elif shared_tree_untouched:
        # On a refused reconciliation the shared tree was never written by the merge.
        # Foreign bytes here belong to a peer's in-flight edit: do NOT overwrite them,
        # and do NOT report unknown-outcome because nothing was mutated by us to undo.
        restore_origin = False
    else:
        return (
            False,
            "unknown-outcome: the plan's original path {0} holds content this transaction did not "
            "write (a concurrent writer's in-flight edit); refusing a destructive restore. Those "
            "bytes are intact and were NOT overwritten.".format(orig_rel),
        )
    if restore_origin:
        try:
            orig_abs.parent.mkdir(parents=True, exist_ok=True)
            mode = journal.get("original_mode")
            if mode is None:
                mode = replacement_mode(orig_abs)
            fd, tmp = tempfile.mkstemp(
                dir=str(orig_abs.parent), prefix=".rb-", suffix=".md"
            )
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(orig_bytes)
            os.chmod(tmp, mode)
            os.replace(tmp, str(orig_abs))
        except OSError as exc:
            return (False, f"rollback could not restore {orig_rel}: {exc}")

    # 2b. Restore companion `meta/<plan_id>.jsonl` to its pre-mutation bytes when snapshotted
    #     (non-git / companion-lane-staged direct mutation). Never deletes a pre-existing log;
    #     refuses with unknown-outcome if a concurrent writer altered the log outside our write.
    meta_rel = journal.get("meta_log_path")
    meta_orig_bytes = journal.get("meta_log_original_bytes")
    if meta_rel and isinstance(meta_orig_bytes, str):
        meta_p = Path(meta_rel)
        meta_abs = meta_p if meta_p.is_absolute() else (plan_root / meta_rel)
        meta_written = journal.get("meta_log_written_bytes")
        try:
            current_meta: Optional[str] = meta_abs.read_text(encoding="utf-8")
        except OSError:
            current_meta = None
        if current_meta is None:
            restore_meta = True
        elif current_meta == meta_orig_bytes:
            restore_meta = False
        elif isinstance(meta_written, str) and current_meta == meta_written:
            restore_meta = True
        elif meta_written is None and current_meta.startswith(meta_orig_bytes):
            restore_meta = True
        elif shared_tree_untouched:
            restore_meta = False
        else:
            return (
                False,
                "unknown-outcome: the plan's companion metadata log {0} holds content this "
                "transaction did not write (a concurrent writer's in-flight edit); refusing a "
                "destructive restore. Those bytes are intact and were NOT overwritten.".format(
                    meta_rel
                ),
            )
        if restore_meta:
            try:
                meta_abs.parent.mkdir(parents=True, exist_ok=True)
                meta_mode = journal.get("meta_log_original_mode")
                if meta_mode is None:
                    meta_mode = replacement_mode(meta_abs)
                fd, tmp = tempfile.mkstemp(
                    dir=str(meta_abs.parent), prefix=".rb-meta-", suffix=".jsonl"
                )
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    fh.write(meta_orig_bytes)
                os.chmod(tmp, meta_mode)
                os.replace(tmp, str(meta_abs))
            except OSError as exc:
                return (
                    False,
                    f"rollback could not restore companion metadata log {meta_rel}: {exc}",
                )

    # 3. Restore the exact prior Git-index entries for lifecycle-owned paths (no disjoint work).
    #    Since mutations moved into a coordinator-owned worktree (plan `64yor-yes38`), the shared index
    #    is normally untouched, so the common case is a no-op that writes nothing (F-5). When an
    #    owned path's index entry differs from the journal's recording, restore the exact recorded
    #    line via `git update-index --index-info`.
    import subprocess

    if plan_git_mode not in ("companion-lane-staged", "external-unversioned"):
        owned = journal.get("owned_paths", [])
        prior_index = journal.get("git_index_entries", {})
        for p in owned:
            current_entry = _git_index_entries(plan_root, [p]).get(p)
            prior_entry = prior_index.get(p)
            if current_entry == prior_entry:
                # Case 1: current index entry already matches recorded state (including both absent).
                # Do nothing; leaves the shared index untouched.
                continue
            elif p in prior_index:
                # Case 2: path has a recorded prior index entry. Restore the exact line via update-index.
                line = prior_index[p]
                res = subprocess.run(
                    ["git", "update-index", "--index-info"],
                    cwd=plan_root,
                    input=line + "\n",
                    text=True,
                    capture_output=True,
                )
                if res.returncode != 0:
                    err = res.stderr.strip()
                    return (
                        False,
                        f"rollback could not restore the index entry for {p}: {err}",
                    )
            else:
                # Case 3: absent-evidence guard (p not in prior_index). Write NOTHING.
                # An unrecorded path must never be force-removed: `git update-index --force-remove` on a
                # path in the index stages a deletion (`D  <path>`), and `_git_index_entries` returns `{}`
                # both when unindexed and when `git ls-files` fails. Absence is evidence absence, not
                # evidence of absence; writing would invert the refuse-rather-than-overwrite discipline
                # of steps 1 and 2 ("refusing a destructive restore").
                pass

    # 4. The plans manifests are DELIBERATELY NOT TOUCHED. See this function's docstring for the
    #    measurement: nothing in the pre-commit phase writes the shared static index manifests, so
    #    they are already in their pre-attempt state by the time we get here, and regenerating them
    #    (which is what this step used to do) is the ONLY thing that made a failed transition leave
    #    untracked index manifest files behind in a tree that had none. Do not "helpfully" restore
    #    the refresh here: a rollback that writes a generated view cannot leave the tree as it found
    #    it, and on the ABSENT path it cannot even tell created-and-ignored from never-existed.
    #    The success path's fail-loud refresh is the one that matters and is untouched.
    return (
        True,
        "pre-commit state restored (plan bytes/path + owned Git-index; plans manifests left "
        "untouched, so the tree is as it was found).",
    )


def _early_recovery_result(
    repo_root: Path,
    plan_path: Path,
    evidence: Dict[str, Any],
    *,
    apply: bool = True,
) -> Optional[FinalizeResult]:
    """EARLY CRASH RECOVERY, shared by `finalize` and `retire_orchestrator` (Order 72vir-voh28).

    Resolve the plan id from whatever path resolved (a committed-incomplete plan lives in
    ``executed/``, where precheck/begin do not apply) and resume/rollback a prior interrupted
    transaction BEFORE any fresh precheck. Returns a `FinalizeResult` when the caller must STOP and
    return it; None when there is nothing to recover and the caller should proceed.

    EXTRACTED rather than duplicated (orchretire-02 `69sir-fof11`). The rollup transition must perform
    this same recovery, and OQ-01's accepted cost of a second transition path is that the two can
    DRIFT; sharing the one implementation removes this gate from the drift surface entirely instead of
    relying on a test to notice a copy going stale.

    A PRE-COMMIT phase deliberately returns None: the plan is still in its origin directory, and the
    transaction's own resume-rollback (in `_finalize_transaction`) handles it.
    """
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import ipd_lint as _lint0

    try:
        plan_text = plan_path.read_text(encoding="utf-8")
    except OSError:
        return None
    plan_state = _resolve_plan_state(plan_path, plan_text, repo_root=repo_root)
    early_id = (
        _lint0.parse(plan_text, state=plan_state, path=plan_path).meta_fields.get("Id")
        or _meta.read_mirror_id6(plan_text)
        or ""
    ).strip()
    if not early_id:
        return None
    journal = read_finalize_journal(repo_root, early_id)
    if journal is None:
        return None
    phase = journal.get("phase")
    if phase == PHASE_COMMITTED_INCOMPLETE:
        # 34met-wut21 98nin-bat19 E-04: when apply is False, report the recoverable committed-incomplete state
        # instead of performing the resume. The apply test cannot simply be moved ahead of early
        # recovery in finalize: that would also skip the PHASE_UNKNOWN_OUTCOME refusal, so a preview
        # of an ambiguously-wedged plan would report the ordinary precheck result and tell the operator
        # to proceed, which converts this bug into a worse fail-OPEN one.
        # Site this check before acquire_finalize_lock so a preview takes no writer lock.
        if not apply:
            lifecycle_commit = journal.get("lifecycle_commit") or "unknown"
            return FinalizeResult(
                EXIT_OK,
                None,
                f"WOULD RESUME: finalize for {early_id} is in committed-incomplete "
                f"(prior lifecycle commit {lifecycle_commit} already landed). "
                f"Nothing changed and begin receipt was NOT consumed; "
                f"re-invoke with --apply to complete post-commit steps.",
                evidence,
                (FINDING_FINALIZE_JOURNAL_COMMITTED_INCOMPLETE,),
            )
        try:
            acquire_finalize_lock(repo_root, early_id)
        except TransactionLockError as exc:
            return FinalizeResult(EXIT_CANNOT_RUN, None, str(exc), evidence)
        try:
            return _resume_post_commit(repo_root, journal, early_id, evidence)
        finally:
            release_finalize_lock(repo_root)
    if phase == PHASE_UNKNOWN_OUTCOME:
        return FinalizeResult(
            EXIT_CANNOT_RUN,
            None,
            f"finalize journal for {early_id} is in unknown-outcome (ambiguous prior "
            f"attempt); resolve manually and clear "
            f"{finalize_journal_path(repo_root, early_id)}.",
            evidence,
            tuple(journal.get("findings", ())),
        )
    return None


# --------------------------------------------------------------------------------------
# The RUNNER-OWNED ORCHESTRATOR ROLLUP RETIREMENT (orchretire-02 `69sir-fof11`; spec `95mon-hep29` R-4/R-5/R-6)
#
# WHY A SEPARATE TRANSITION EXISTS AT ALL, and why `ipd_lint.py` was deliberately NOT touched.
#
# Under `aw oc|agy run` an Order-0 orchestrator is NEVER agent-executed: the runner itself enforces
# the ordering, the isolation and the per-child merge gate that the orchestrator's own `E-*`/`V-*`
# items describe. So those items are, by design, performed by NOBODY. Two gates on the main
# `finalize` path are therefore unpassable for it, and both are structural rather than incidental:
#
#   1. the `pre-transition` E/V checkpoint (`ipd_lint.check_checkpoint`) requires EVERY `E-*`
#      `performed` and EVERY `V-*` `pass` with nonempty evidence, UNCONDITIONALLY; and
#   2. `finalize_precheck` requires a `begin` receipt, which nothing ever mints for a plan no agent
#      executes.
#
# Measured consequence: across 102 durable run records, `orchestrator-finalized` fired 0 times and
# `orchestrator-deferred` fired 28 times across 15 orchestrators. The rollup has never once worked.
#
# SPEC `95mon-hep29` OQ-1 offered two shapes and THE MAINTAINER CHOSE (b), THIS ONE: a separate
# runner-owned transition. He REJECTED (a), teaching `ipd_lint.py` a `Kind: orchestrator` exemption,
# for a stated reason: a safety check that learns one narrow exception is how it quietly stops
# protecting anything, because a later reader sees the exception and widens it. `ipd_lint.py` is
# consequently OUT OF BOUNDS for this plan and its diff is asserted EMPTY by
# `tests/test_orchestrator_retirement.py`. DO NOT "simplify" this into the linter exemption that was
# rejected, and do not merge it back into `finalize`: if you believe (a) is better, raise it with the
# maintainer rather than substituting your judgement for his.
#
# HE ALSO ACCEPTED THE COST EXPLICITLY: two transition paths CAN DRIFT. Two things manage that. The
# gates that can be SHARED are shared as code (`_early_recovery_result`, `acquire_finalize_lock`,
# `_finalize_transaction`, `_complete_after_commit`), so they are
# not on the drift surface at all; and `ROLLUP_SHARED_GATES` / `ROLLUP_OMITTED_GATES` below name the
# full gate set explicitly so a test can FAIL when one path gains a gate the other lacks.
# --------------------------------------------------------------------------------------

#: The gates the rollup transition performs, SHARED with the main `finalize` path. Named explicitly
#: (not derived by inspection) so `tests/test_orchestrator_retirement.py` can assert the two paths
#: agree, and so a reviewer can read the contract without re-deriving it from control flow.
#:
#: THIS ENUMERATION IS LONGER THAN IT LOOKS, and the length is the point. An earlier draft of this
#: plan listed five gates (status legality, the plan move, the index refresh, the commit, the
#: post-transition lint); `finalize` performs at least nine. A drift test built from the short list
#: would have PASSED while the rollup silently ran with no exclusive lock, no transaction journal and
#: no crash recovery, inside a live runner sharing this checkout with other agents.
ROLLUP_SHARED_GATES: Tuple[str, ...] = (
    # A worker-role process may not create lifecycle authority (wtiso-03 `49tov-xit60` E-05). NOT
    # inherited: `worker_role_active` is checked in the CLI wrappers `run_begin`/`run_finalize`, not
    # inside `finalize()`, so this path had to check it itself. See E-06.
    "worker-role-refusal",
    # Live holder refusal (lifegate-02 `13sej-kiz72` E-06). Checked inside all core transitions so
    # a plan held by a live run refuses both rollup retirement and finalize unless passed the holder's
    # run id or overridden with --take-over.
    "plan-holder-refusal",
    # Non-empty actor and message (`finalize` :1730-1737): an unattributed terminal record is not a
    # record.
    "actor-and-message-required",
    # EARLY CRASH RECOVERY: resume or roll back a prior interrupted transaction BEFORE anything else
    # (`_early_recovery_result`, shared code).
    "early-crash-recovery",
    # The EXCLUSIVE finalize writer lock over the shared plans tree (`acquire_finalize_lock`),
    # released in a `finally:`. Mandatory here, not optional: the rollup runs INSIDE a live runner
    # that may be finalizing a child concurrently, in a checkout shared with other agents.
    "exclusive-finalize-lock",
    # The two-phase transaction JOURNAL (prepared -> mutating -> ready-to-commit ->
    # committed-incomplete -> complete) with idempotent pre-commit rollback
    # (`_finalize_transaction`, `_rollback_precommit`), shared code.
    "transaction-journal",
    # Status legality: the plan must not ALREADY be terminal
    # (`ipd_schema.checkpoint_allows_status('pre-transition', ...)`).
    "status-legality",
    # The plan file move into `executed/` (`status_set.apply_status_change`). PERFORMED IN A
    # COORDINATOR-OWNED WORKTREE since plan `64yor-yes38`, not in the shared checkout, so the shared tree is
    # never mid-move; the shared tree is then brought into line by the refusing fast-forward below.
    "plan-move",
    # NO PLANS-INDEX REFRESH (plan `85bek-qan38`). Neither path regenerates static index manifests any
    # more: spec `45xew-rij49` 4.5 replaces the INDEX files with the SQLite metadata cache, and AC-26 makes
    # finalize rely on that cache's freshness rule instead, so there is no index gate to share.
    # The single PATH-SCOPED lifecycle commit over exactly `owned_paths` (never `git add -A`), produced
    # in the coordinator worktree and landed in the shared checkout by the fast-forward below.
    "path-scoped-lifecycle-commit",
    # The REFUSING fast-forward that lands that commit (`land_worktree_commit`, plan `64yor-yes38` E-06).
    # It is the SINGLE step that advances the branch AND updates the shared working tree, and it is
    # deliberately the operation whose REFUSAL protects a co-worker's uncommitted bytes: never forced,
    # and never preceded by an `update-ref` (which makes it a no-op that reports success and makes the
    # refusal unreachable). Named as a gate because a change that forced it, or that advanced the ref
    # some other way, would silently remove the protection while every other gate still passed.
    "refusing-fast-forward-reconciliation",
    # `post-transition` lint on the committed plan, INCLUDING the terminal attribution rule
    # (`_check_terminal_attribution`), which is what forces the honest history entry of E-04.
    "post-transition-lint",
    # The lifecycle automation policy (lifepol `73gon-zom99` E-03, spec `96neb-muh63` 3.6, 7.3): both
    # paths call `_terminal_policy_verdict` before any mutation, so a repository that closes C-7
    # (an automated terminal write) closes the rollup exactly as it closes `finalize`.
    "lifecycle-policy",
)

#: The gates the rollup DELIBERATELY does not perform, each with the reason. A gate may appear here
#: ONLY with a justification; that is the whole discipline this pair of tuples enforces.
ROLLUP_OMITTED_GATES: Dict[str, str] = {
    "pre-transition-ev-checkpoint": (
        "THE ONE DELIBERATE DIFFERENCE, and the entire reason this transition exists. The "
        "`pre-transition` checkpoint requires every `E-*` performed and every `V-*` evidenced. Under "
        "`aw run` an orchestrator's items are performed by NOBODY (the runner supersedes its "
        "coordination role), so the requirement is unsatisfiable by construction rather than "
        "unsatisfied by neglect. Spec `95mon-hep29` R-5, resolved by the maintainer to shape (b): skip the "
        "checkpoint HERE, in one narrowly-gated place, rather than teach `ipd_lint.py` an exemption "
        "that a later reader would widen. Every OTHER `pre-transition` structural check still runs "
        "via the `post-transition` lint after the commit, and the E/V requirement is untouched for "
        "CHILD plans, which this route refuses outright."
    ),
    "begin-receipt-requirement": (
        "Spec `95mon-hep29` R-6. An orchestrator has no `begin` receipt BY CONSTRUCTION: nothing calls "
        "`aw ipd begin` for a plan no agent executes, which is the literal refusal measured today "
        "('no begin receipt for 60vaf-qeb84'). The rollup does not require one and MINTS NONE, so no "
        "artifact is left behind claiming an execution that did not happen."
    ),
    "scope-delta-reconciliation": (
        "A CONSEQUENCE of omitting the receipt, stated rather than discovered. `finalize_precheck` "
        "reads `base_head` FROM the receipt (:1355-1364) and that is the baseline the entire scope "
        "delta is computed against (`_changed_path_sources`), plus the receipt's frozen "
        "`scope_paths`. No receipt therefore means no scope reconciliation. That is SAFE here only "
        "because a rollup makes NO code edits at all: its only changed paths are the lifecycle "
        "artifacts the transaction itself owns. The rollup does not merely ASSUME that - "
        "`_assert_rollup_touched_only_owned_paths` VERIFIES it before committing and refuses if the "
        "orchestrator's own file was edited, so the property that makes dropping `base_head` safe is "
        "checked rather than trusted."
    ),
}

#: The refusal reasons `retire_orchestrator` can return, as a typed vocabulary (the same discipline
#: child 01 applied to `RetirementDecision.reason`: a caller must not have to string-match prose).
ROLLUP_REFUSED_NOT_ORCHESTRATOR = "not-an-orchestrator"
ROLLUP_REFUSED_SET_INELIGIBLE = "set-ineligible"
ROLLUP_REFUSED_ALREADY_TERMINAL = "already-terminal"
ROLLUP_REFUSED_WORKER_ROLE = "worker-role"
ROLLUP_REFUSED_PLAN_HELD = "plan-held-by-live-run"
ROLLUP_REFUSED_UNOWNED_EDIT = "unowned-edit-to-plan"
ROLLUP_REFUSED_NONCONFORMING_ROWS = "nonconforming-orchestrator-rows"
#: lifepol `73gon-zom99` E-03: the lifecycle automation policy refused the terminal write (spec
#: `96neb-muh63` 4.1 C-7, 6.1). Shared by `finalize` and the rollup so both report one vocabulary.
ROLLUP_REFUSED_POLICY = "lifecycle-policy-refused"

#: The single canonical sentence stating that an orchestrator's items were superseded by retirement.
#: Reused by rollup_history_message and written into the retired plan body (IPD 69mah-cuq26 E-03).
ROLLUP_SUPERSEDED_STATEMENT = "Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate."


def _insert_rollup_checklist_statement(plan_text: str) -> str:
    """Insert the honest superseded statement into the checklist section of a retired orchestrator.

    Per spec 95mon-hep29 / IPD 69mah-cuq26 E-03: The file is the durable record and must state beside its
    checklist that its items were superseded and not performed by an agent, without ticking any checkbox.
    """
    from agent_workflows import ipd_schema as _schema

    pattern = re.compile(
        r"^(##\s+" + re.escape(_schema.H_EXECUTION) + r"\s*)$",
        re.MULTILINE | re.IGNORECASE,
    )
    m = pattern.search(plan_text)
    if not m:
        pattern = re.compile(
            r"^(##\s+Detailed Implementation Checklist.*)$",
            re.MULTILINE | re.IGNORECASE,
        )
        m = pattern.search(plan_text)
    if not m:
        return plan_text
    heading_end = m.end()
    # Check if the section following the heading already contains the superseded statement
    after_heading = plan_text[heading_end:]
    next_h2 = re.search(r"^##\s+", after_heading, re.MULTILINE)
    section_content = after_heading[: next_h2.start()] if next_h2 else after_heading
    if ROLLUP_SUPERSEDED_STATEMENT in section_content:
        return plan_text
    note_block = f"\n\n> {ROLLUP_SUPERSEDED_STATEMENT}\n"
    return plan_text[:heading_end] + note_block + plan_text[heading_end:]


def rollup_history_message(
    *,
    setid: str,
    run_id: Optional[str],
    children: Sequence[str],
) -> str:
    """The HONEST terminal history summary for a retired orchestrator (spec `95mon-hep29` R-4).

    It must say three things and must NOT say a fourth:
      * that the plan was RETIRED as a rollup step of a runner Set completion, not executed;
      * the RUN ID that retired it (so the durable run record can be found); and
      * the CHILDREN whose execution justified it (the actual evidence).
    It must NOT claim the orchestrator's own `E-*`/`V-*` items were performed, because under
    `aw run` they were not. The word "retired" is deliberately first; a reader skimming history sees
    the nature of the transition before its justification.

    There is NO wording to preserve: the existing string in `oc_runipd.finalize_orchestrator`
    ("Orchestrator rollup: all children of set X executed ...") has never once been written to a
    plan, because the transition it belongs to has never succeeded. Note that string also overstated
    the case, asserting "all children of set X executed" without naming them.

    PARENTHESIS-FREE BY CONTRACT, in the ACTOR the caller pairs with this message. The terminal
    history line is `- <date> <status> (<actor>): <msg>`, and the actor is rendered `key=value`-style
    as `driver_actor` does. The MESSAGE may contain parentheses safely (it is the trailing capture),
    but the actor may not.

    THE REASON CHANGED, and the rule did not (plan 58vog-kom81). This used to say the readers' actor
    capture was bounded by `[^)]*` so a parenthesized actor MISPARSED; that is no longer true -
    `ipd_lint._HISTORY_ATTRIB_RE`, `plan_readiness._HISTORY_RECORD_PARTS_RE` and
    `record_history._TAIL_RE` all capture the actor LAZILY now and parse either shape. The
    parenthesis-free rule stands anyway, and is now ENFORCED at the setter
    (`attention_contract.actor_refusal`): every writer in the toolkit emits one shape, one shape is
    cheaper to read and grep than two, and refusing at the setter keeps the failure BEFORE the
    lifecycle commit instead of after it.
    """
    named = ", ".join(children) if children else "none"
    run_part = f"run {run_id}" if run_id else "an unrecorded run"
    return (
        f"RETIRED as the orchestrator rollup step of a runner Set completion, not executed by an "
        f"agent: every child of Set {setid} reached executed, so the runner ({run_part}) retired "
        f"this Order-0 plan as bookkeeping. {ROLLUP_SUPERSEDED_STATEMENT} "
        f"Justifying children: {named}."
    )


def _assert_rollup_touched_only_owned_paths(
    repo_root: Path,
    plan_rel: str,
    *,
    meta_rel: Optional[str] = None,
) -> Optional[str]:
    """Refuse if the orchestrator's own plan file or companion log is DIRTY before the rollup mutates anything.

    THE PROPERTY THIS DEFENDS, per `ROLLUP_OMITTED_GATES['scope-delta-reconciliation']`. Dropping the
    receipt drops `base_head`, hence the whole scope delta. That is safe only because a rollup makes
    no code edits, so its only changed paths are the lifecycle artifacts the transaction owns. This
    verifies the one part of that which could be false: someone (an agent mid-edit, a human) having
    uncommitted changes to the very plan or companion `meta/<id6>.jsonl` log the rollup is about to
    rewrite and commit. Committing that would sweep another party's work into a lifecycle commit and
    attribute it to the runner.

    Deliberately NARROW. It does NOT inspect the rest of the working tree, because in a shared
    checkout a co-worker's unrelated dirty file is expected, is not the rollup's business, and is
    exactly what `_working_tree_path_is_owned` already declines to judge on the main path. Returns a
    refusal string, or None when clean.
    """
    if meta_rel is None:
        plan_abs = repo_root / plan_rel
        if plan_abs.is_file():
            try:
                from agent_workflows import artifact_meta as _meta

                pid = _meta.read_mirror_id6(plan_abs.read_text(encoding="utf-8"))
                if pid:
                    meta_rel = _companion_meta_log_rel(
                        repo_root, _plans_dir_of(repo_root, plan_abs), pid
                    )
            except Exception:
                meta_rel = None
    paths = [plan_rel] + ([meta_rel] if meta_rel else [])
    rc, out, _err = _git(repo_root, ["status", "--porcelain", "--", *paths])
    if rc != 0:
        return None  # not a git repo / git unavailable: the commit step reports authoritatively
    dirty = [ln for ln in out.splitlines() if ln.strip()]
    if not dirty:
        return None
    target_desc = (
        f"the orchestrator's own plan file {plan_rel} or companion metadata log {meta_rel}"
        if meta_rel
        else f"the orchestrator's own plan file {plan_rel}"
    )
    return (
        f"{target_desc} has UNCOMMITTED changes "
        f"({'; '.join(s.strip() for s in dirty)}). A rollup makes no code edits, so it performs no "
        "scope reconciliation (it has no begin receipt and therefore no base_head to diff against); "
        "committing a dirty plan file or companion log would sweep someone else's in-flight edit into a lifecycle "
        "commit and attribute it to the runner. Land or set that edit aside and re-run."
    )


def _terminal_policy_verdict(
    repo_root: Path,
    plan_path: Path,
    actor: str,
    *,
    policy_allow: Optional[Sequence[str]] = None,
    policy_deny: Optional[Sequence[str]] = None,
    scope_reason_answered: bool = False,
    env: Optional[Mapping[str, str]] = None,
) -> Any:
    """The lifecycle-policy verdict for an `ipd:<current>->executed` terminal write (lifepol `73gon-zom99` E-03).

    One helper for BOTH terminal paths (`finalize` and `retire_orchestrator`), so the rollup cannot
    drift from the main path (spec `96neb-muh63` 7.3). C-7 is present whenever the caller is automated,
    and C-5 is present when an automated caller is ANSWERING a scope-reason demand. The C-4, C-5 demand,
    C-8 and C-9 invariants stay where they are enforced today, untouched. Never raises: the predicate
    turns its own failures into a REFUSE verdict.
    """
    from agent_workflows import config as _cfg
    from agent_workflows import lifecycle_policy as _lp
    from agent_workflows import status_set as _ss

    current = "approved"
    try:
        rec = _ss.read_artifact_record(plan_path, repo_root, default_type="plans")
        if rec is not None and rec.status:
            current = _ss.normalize_target_status(rec.status, "plans").strip().lower()
    except Exception:  # noqa: BLE001
        pass
    automated = _ss.policy_caller_is_automated(
        actor,
        by_human=False,
        target_status="executed",
        env=os.environ if env is None else env,
    )
    return _lp.evaluate_transition(
        "ipd",
        current,
        "executed",
        _lp.ConditionState(
            is_automated=automated,
            automated_scope_reason=bool(automated and scope_reason_answered),
        ),
        lambda: _cfg.read_lifecycle_automation_policy(repo_root),
        _lp.PolicyOverride(
            allow=tuple(str(t) for t in (policy_allow or ()) if str(t).strip()),
            deny=tuple(str(t) for t in (policy_deny or ()) if str(t).strip()),
        ),
        actor=actor,
    )


def _policy_attestation_note(verdict: Any) -> str:
    """The message suffix recording each EFFECTIVE loosening override (decision D2); empty otherwise."""
    return " ".join(
        f"[lifecycle policy override: --policy-allow {tok}]"
        for tok in (getattr(verdict, "effective_overrides", ()) or ())
    )


def _serialize_autoclose_item(item: Any) -> Dict[str, Any]:
    """Serialize one ``autoclose.AutoCloseItemResult`` into JSON-safe evidence."""
    return {
        "artifact_type": str(getattr(item, "artifact_type", "") or ""),
        "id6": str(getattr(item, "id6", "") or ""),
        "closed": bool(getattr(item, "closed", False)),
        "previous_status": getattr(item, "previous_status", None),
        "new_status": getattr(item, "new_status", None),
        "evidence": getattr(item, "evidence", None),
        "commit_sha": getattr(item, "commit_sha", None),
        "touched_paths": list(getattr(item, "touched_paths", ()) or ()),
        "reason": str(getattr(item, "reason", "") or ""),
        "diagnostics": list(getattr(item, "diagnostics", ()) or ()),
    }


def _serialize_autoclose_pass(ac_res: Any) -> Dict[str, Any]:
    """Serialize one ``autoclose.AutoClosePassResult`` into JSON-safe evidence."""
    return {
        "plan_id6": str(getattr(ac_res, "plan_id6", "") or ""),
        "backlog_results": [
            _serialize_autoclose_item(r)
            for r in (getattr(ac_res, "backlog_results", ()) or ())
        ],
        "spec_results": [
            _serialize_autoclose_item(r)
            for r in (getattr(ac_res, "spec_results", ()) or ())
        ],
        "touched_paths": list(getattr(ac_res, "touched_paths", ()) or ()),
        "diagnostics": list(getattr(ac_res, "diagnostics", ()) or ()),
    }


def format_autoclose_lines(ac_summary: Optional[Mapping[str, Any]]) -> List[str]:
    """Render concise human-readable lines for one serialized auto-closeout summary."""
    if not ac_summary:
        return []
    lines: List[str] = []
    for item in list(ac_summary.get("spec_results") or ()) + list(
        ac_summary.get("backlog_results") or ()
    ):
        kind = str(item.get("artifact_type") or "artifact")
        id6 = str(item.get("id6") or "")
        if item.get("closed"):
            new_status = str(item.get("new_status") or "")
            ev = str(item.get("evidence") or "")
            sha = str(item.get("commit_sha") or "").strip()
            parts: List[str] = []
            if ev:
                parts.append(f"evidence: {ev}")
            if sha:
                parts.append(f"commit {sha[:12]}")
            suffix = f" ({', '.join(parts)})" if parts else ""
            lines.append(f"auto-closed {kind} {id6} -> {new_status}{suffix}")
        else:
            reason = str(item.get("reason") or "not eligible")
            lines.append(f"auto-closeout left {kind} {id6} open: {reason}")
    if not lines:
        for diag in ac_summary.get("diagnostics") or ():
            if diag:
                lines.append(f"auto-closeout: {diag}")
    return lines


def _run_post_finalize_autoclose(
    repo_root: Path,
    *,
    plan_path: Path,
    plan_id: str,
    storage_ctx: _PlanStorage,
    result: FinalizeResult,
    run_id: Optional[str] = None,
    policy_allow: Optional[Sequence[str]] = None,
    policy_deny: Optional[Sequence[str]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> None:
    """Run deterministic parent closeout after a committed plan transition releases its locks.

    Catches unexpected errors fail-closed so an already-committed finalize or orchestrator
    retirement still returns ``EXIT_OK``.
    """
    from agent_workflows import artifact_meta as _am
    from agent_workflows import autoclose as _ac
    from agent_workflows import git_commit_helper as _gch
    from agent_workflows import selectors as _sel

    try:
        _am.drop_scan_freshness()
        _sel.drop_scan()
        plans_dir = _plans_dir_of(repo_root, plan_path)
        dest_candidate = plans_dir / "executed" / Path(plan_path).name
        eff_plan_path = dest_candidate if dest_candidate.is_file() else plan_path

        if (
            storage_ctx.git_root is not None
            and storage_ctx.mode not in ("external-unversioned", "companion-git")
            and _git(storage_ctx.git_root, ["rev-parse", "HEAD"])[0] == 0
        ):
            commit_mode = "worktree"
        else:
            commit_mode = "defer"

        ac_res = _ac.run_autoclose_for_plan(
            repo_root,
            plan_id,
            plan_path=eff_plan_path,
            actor=_ac.DEFAULT_AUTOCLOSE_ACTOR,
            run_id=run_id,
            commit_mode=commit_mode,
            policy_allow=policy_allow,
            policy_deny=policy_deny,
            env=env,
        )
        summary = _serialize_autoclose_pass(ac_res)

        if (
            storage_ctx.mode == "companion-git"
            and storage_ctx.git_root is not None
            and ac_res.touched_paths
        ):
            comp_root = storage_ctx.git_root.resolve()
            comp_paths: List[str] = []
            for raw_tp in ac_res.touched_paths:
                tp = Path(raw_tp)
                abs_tp = (
                    tp.resolve() if tp.is_absolute() else (repo_root / tp).resolve()
                )
                try:
                    rel_tp = abs_tp.relative_to(comp_root).as_posix()
                except ValueError:
                    continue
                if rel_tp not in comp_paths:
                    comp_paths.append(rel_tp)
            if comp_paths:
                outcome = _gch.offer_commit(
                    comp_root,
                    comp_paths,
                    message=f"chore(autoclose): close parent records after plan {plan_id}",
                    assume_yes=True,
                    interactive=False,
                    trailers=_gch.run_item_trailers(run_id, plan_id),
                )
                if outcome.status == _gch.STATUS_COMMITTED and outcome.commit:
                    for group_key in ("spec_results", "backlog_results"):
                        for entry in summary[group_key]:
                            if entry.get("closed") and not entry.get("commit_sha"):
                                entry["commit_sha"] = outcome.commit

        result.evidence["autoclose"] = summary
    except Exception as exc:  # noqa: BLE001 - never fail an already-committed finalize
        err_msg = f"auto-closeout failed after plan {plan_id} finalized: {exc}"
        result.evidence["autoclose"] = {
            "plan_id6": plan_id,
            "backlog_results": [],
            "spec_results": [],
            "touched_paths": [],
            "diagnostics": [err_msg],
            "error": str(exc),
        }


def retire_orchestrator(
    repo_root: Path,
    plan_path: Path,
    actor: str,
    *,
    setid: str,
    run_id: Optional[str] = None,
    children: Sequence[str] = (),
    eligibility=None,
    apply: bool = False,
    auto_close: bool = True,
    fault_injection: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
    take_over: Optional[str] = None,
    policy_allow: Optional[Sequence[str]] = None,
    policy_deny: Optional[Sequence[str]] = None,
) -> FinalizeResult:
    """RETIRE an Order-0 orchestrator as a runner rollup step (spec `95mon-hep29` R-4/R-5/R-6).

    THIS IS NOT `finalize` WITH A GATE REMOVED, it is a narrower transition for a plan the main path
    structurally cannot serve. It performs every gate in :data:`ROLLUP_SHARED_GATES` and omits
    exactly those in :data:`ROLLUP_OMITTED_GATES`, each for a recorded reason.

    IT IS GATED ON TWO INDEPENDENT FACTS, and requiring both is the point:

      * ``Kind: orchestrator``. A `Kind: child` plan is REFUSED outright, so this route cannot be
        aimed at an ordinary plan at all and adds NO path by which one reaches `executed` without
        evidence.
      * The Set is ELIGIBLE per child 01's `runner_shared.evaluate_set_retirement`, re-checked HERE
        rather than trusted from the caller. Kind alone is NOT authority: `oc_runipd.action_for`
        returns `orchestrate` from `reviewed` onward, so a Kind-only route would retire whatever it
        was pointed at and the only thing preventing a premature retirement would be a caller
        remembering to ask. Defense in depth is cheap; the failure it prevents (asserting a
        completion that never happened) is the one this Set must never cause. Pass ``eligibility`` to
        reuse a decision the caller already computed; it is VALIDATED, not trusted, and a
        non-eligible verdict refuses.

    ``apply=False`` (the default) is a dry run: every gate is evaluated and NOTHING is mutated.

    ``env`` defaults to ``os.environ`` and exists so the worker-role refusal is testable without
    mutating global process state, mirroring `worker_role_active`'s own design.

    WHERE THE WRITES HAPPEN, AND WHAT REMAINS IN THE SHARED CHECKOUT (plan `64yor-yes38`). The status edit,
    the plan move and the commit all happen in a THROWAWAY WORKTREE ON ITS OWN BRANCH, created and
    owned by the COORDINATOR, so the shared checkout is never mid-move and is never the tree
    ``pre-commit`` stashes. Two shared-checkout writes REMAIN, and this docstring names them rather
    than letting a reader infer a stronger property than is true:

    * the ``git merge --ff-only`` that LANDS the commit, which is the single step that advances the
      branch and updates the working tree together, and which REFUSES rather than clobbers when a
      peer's uncommitted change is in the way (:func:`land_worktree_commit`); and
      * the post-reconciliation plans-manifest refresh, which writes only GITIGNORED generated views.

    THE ROLE IS STILL ``coordinator``, and the worktree does not change that. The first gate below
    refuses when ``AW_EXECUTION_ROLE=worker``; the scratch worktree is a coordinator-owned tree, NOT a
    worker lane, and the role variable is neither set nor emulated in it.

    DO NOT REINTRODUCE SHARED-TREE MUTATION, and do not read this as atomicity: a ref update alone was
    MEASURED to leave the shared tree dirty in the INVERSE direction (HEAD at ``executed/`` while the
    working tree still holds ``pending/``), which is worse than the window it replaces. The window is
    SHORTER and its one remaining write is git's own refusing fast-forward; it is not gone.
    """
    from agent_workflows import ipd_lint as _lint
    from agent_workflows import ipd_schema as _schema
    from agent_workflows import runner_shared as _rs
    from agent_workflows import status_set as _ss

    evidence: Dict[str, Any] = {"transition": "orchestrator-rollup", "setid": setid}

    # --- GATE: worker role. FIRST, before selector resolution, any other gate, or any mutation, so a
    # refused invocation has NO side effect (E-06). The refusal is NOT inherited from the CLI
    # wrappers: `worker_role_active` is called in `run_begin` (:2223) and `run_finalize` (:2403), NOT
    # in `finalize()`, so a new transition function starts with no role guard whatsoever and a
    # managed worker could otherwise create lifecycle authority through it.
    if worker_role_active(os.environ if env is None else env):
        return FinalizeResult(
            EXIT_CANNOT_RUN,
            None,
            f"{LIFECYCLE_ROLE_ERROR} (refused: orchestrator rollup retirement). The runner "
            "performs this transition from the coordinator role; a worker-role process must not.",
            evidence,
            (ROLLUP_REFUSED_WORKER_ROLE,),
        )

    # PR-002: Reusing `run_id` for both the provenance record in `rollup_history_message` and the
    # holder exception in `plan_holder(..., exclude_run_id=run_id)` is safe and deliberate here:
    # `retire_orchestrator` is called solely by the runner coordinator during rollup for the active run,
    # so the retiring runner is identically the holding run; the two meanings cannot diverge.
    #
    # FENCE (13sej-kiz72 E-05): The holder exception MUST come from the explicit `run_id` argument and
    # MUST NEVER be defaulted from `AW_RUN_ID` or any other environment variable. Both hosts export
    # `AW_RUN_ID` into the worker child environment for commit trailers; defaulting from the
    # environment would silently grant the worker the exception that D2 denies it.
    if take_over is not None and not take_over.strip():
        return FinalizeResult(
            EXIT_CANNOT_RUN,
            None,
            "--take-over requires a non-empty reason.",
            evidence,
        )

    take_over_data: Optional[Dict[str, Any]] = None
    plan_id_for_holder = _extract_plan_id(plan_path, repo_root=repo_root)
    if plan_id_for_holder:
        from agent_workflows import runner_shared as _rs

        holder_res = _rs.plan_holder(
            repo_root, plan_id_for_holder, exclude_run_id=run_id
        )
        if holder_res.verdict in (_rs.PLAN_HOLDER_HELD, _rs.PLAN_HOLDER_UNDETERMINABLE):
            if take_over and take_over.strip():
                take_over_data = {
                    "reason": take_over.strip(),
                    "overridden_run_id": holder_res.run_id,
                    "host": holder_res.host,
                }
            else:
                return FinalizeResult(
                    EXIT_CANNOT_RUN,
                    None,
                    _format_plan_holder_refusal(
                        "orchestrator rollup retirement", plan_id_for_holder, holder_res
                    ),
                    evidence,
                    (ROLLUP_REFUSED_PLAN_HELD,),
                )

    # --- GATE: actor required (mirrors `finalize`). The message is DERIVED here rather than passed
    # in, because R-4 fixes what it must say; there is no caller-supplied wording to validate.
    #
    # The empty-actor wording stays LOCAL because it names this transition ("orchestrator rollup
    # retirement requires..."), which is more useful than a generic string and is pinned by
    # `tests/test_orchestrator_retirement.py::test_an_empty_actor_is_refused`. The PARENTHESIS refusal
    # now comes from the ONE shared validator (`attention_contract.actor_refusal`, plan 58vog-kom81 E-01)
    # so that this path, `finalize`, and the shared history writer cannot drift into two definitions
    # of a valid actor. See that helper for why the refusal remains correct now that the READERS
    # tolerate a parenthesized actor.
    if not actor or not actor.strip():
        return FinalizeResult(
            EXIT_CANNOT_RUN,
            None,
            "orchestrator rollup retirement requires a non-empty --actor.",
            evidence,
        )
    actor = actor.strip()
    from agent_workflows import attention_contract as _ac

    _actor_problem = _ac.actor_refusal(actor)
    if _actor_problem is not None:
        return FinalizeResult(EXIT_CANNOT_RUN, None, _actor_problem, evidence)
    from agent_workflows import artifact_meta as _am

    try:
        _am.validate_actor_string("actor", actor, repo_root=repo_root)
    except ValueError as exc:
        return FinalizeResult(EXIT_CANNOT_RUN, None, str(exc), evidence)
    if not plan_path.is_file():
        return FinalizeResult(
            EXIT_CANNOT_RUN, None, f"plan file not found: {plan_path}", evidence
        )

    try:
        plan_text = plan_path.read_text(encoding="utf-8")
    except OSError as exc:
        return FinalizeResult(
            EXIT_CANNOT_RUN, None, f"cannot read plan: {exc}", evidence
        )
    plan_state = _resolve_plan_state(plan_path, plan_text, repo_root=repo_root)
    doc = _lint.parse(plan_text, state=plan_state, path=plan_path)
    meta = doc.meta_fields
    plan_id = (meta.get("Id") or "").strip()
    if not plan_id:
        return FinalizeResult(
            EXIT_CANNOT_RUN,
            None,
            f"plan {plan_path} has no '- Id:' handle. Add one with "
            f"`aw ipd sync {plan_path} --apply` (it mints a repository-unique id6 and changes "
            "nothing else).",
            evidence,
        )
    evidence["plan_id"] = plan_id

    # --- GATE: Kind must be `orchestrator`. Reads `Kind` first and falls back to `Order == 0` for
    # the 74 legacy plans in this repo that carry `Order: 0` with no `Kind:` bullet (the same rule
    # child 01's `SetMember.is_orchestrator` applies, kept consistent deliberately).
    kind = (meta.get("Kind") or "").strip()
    raw_order = (meta.get("Order") or "").strip()
    is_orchestrator = (
        kind == _schema.KIND_ORCHESTRATOR if kind else raw_order in ("0", "00")
    )
    if not is_orchestrator:
        return FinalizeResult(
            EXIT_FINDINGS,
            None,
            f"REFUSED: {plan_id} is not an orchestrator (Kind={kind or '<absent>'!r}, "
            f"Order={raw_order or '<absent>'!r}). The rollup retirement exists ONLY for an Order-0 "
            "plan whose E-*/V-* items the runner supersedes; an ordinary plan must earn `executed` "
            "through `aw ipd finalize`, with its evidence.",
            evidence,
            (ROLLUP_REFUSED_NOT_ORCHESTRATOR,),
        )

    # --- GATE: status legality. `pre-transition`'s own coarse rule (`checkpoint_allows_status`):
    # the plan must not ALREADY be terminal. Shared as the same predicate, not a re-listed tuple.
    status = (meta.get("Status") or "").strip()
    if not _schema.checkpoint_allows_status("pre-transition", status):
        return FinalizeResult(
            EXIT_FINDINGS,
            None,
            f"REFUSED: {plan_id} carries Status {status!r}, which is already terminal; there is "
            "nothing to retire.",
            evidence,
            (ROLLUP_REFUSED_ALREADY_TERMINAL,),
        )

    # --- GATE: the Set must be ELIGIBLE. Re-checked here even when the caller supplies a verdict.
    decision = eligibility
    if decision is None:
        decision = _rs.evaluate_set_retirement(repo_root, setid)
    evidence["eligibility"] = {
        "eligible": bool(getattr(decision, "eligible", False)),
        "reason": getattr(decision, "reason", "<no reason>"),
        "detail": getattr(decision, "detail", ""),
        "unfinished": list(getattr(decision, "unfinished", ()) or ()),
        "unauthored_rows": list(getattr(decision, "unauthored_rows", ()) or ()),
    }
    if not getattr(decision, "eligible", False):
        return FinalizeResult(
            EXIT_FINDINGS,
            None,
            f"REFUSED: Set {setid!r} is not retirement-eligible "
            f"({getattr(decision, 'reason', 'unknown')}): "
            f"{getattr(decision, 'detail', '')}",
            evidence,
            (ROLLUP_REFUSED_SET_INELIGIBLE,),
        )

    # --- GATE: early crash recovery, via the SAME shared helper `finalize` uses.
    early = _early_recovery_result(repo_root, plan_path, evidence, apply=apply)
    if early is not None:
        return early

    # --- The scope-delta consequence, ASSERTED rather than assumed (see ROLLUP_OMITTED_GATES).
    storage_ctx = _plan_storage_context(repo_root, plan_path)
    plan_rel = _repo_relative(repo_root, plan_path)
    if storage_ctx.git_root is not None:
        rollup_meta_rel = _companion_meta_log_rel(
            storage_ctx.git_root, _plans_dir_of(repo_root, plan_path), plan_id
        )
        unowned = _assert_rollup_touched_only_owned_paths(
            storage_ctx.git_root, storage_ctx.plan_git_rel, meta_rel=rollup_meta_rel
        )
        if unowned is not None:
            return FinalizeResult(
                EXIT_FINDINGS,
                None,
                f"REFUSED: {unowned}",
                evidence,
                (ROLLUP_REFUSED_UNOWNED_EDIT,),
            )

    # --- GATE: orchestrator row conformance (IPD-S407).
    # Audited before retirement so an orchestrator cannot reach executed carrying untyped or
    # uncovered checklist rows (spec 95mon-hep29 / IPD 69mah-cuq26 E-02).
    row_result = _lint.orchestrator_row_conformance(
        plan_text, doc=_lint.parse(plan_text, state=plan_state, path=plan_path)
    )
    if row_result.applies and not row_result.conforming:
        finding_messages = "; ".join(r.message for r in row_result.findings)
        return FinalizeResult(
            EXIT_FINDINGS,
            None,
            f"REFUSED: {plan_id} carries non-conforming orchestrator checklist rows: {finding_messages}",
            evidence,
            (ROLLUP_REFUSED_NONCONFORMING_ROWS,),
        )

    # The honest R-4 record. Children default to the eligibility decision's own evidence, so the
    # named children are the ones the predicate actually verified rather than a caller's assertion.
    justifying = list(children) or [
        m.id6 for m in _rs.read_set_membership(repo_root, setid).children
    ]
    message = rollup_history_message(setid=setid, run_id=run_id, children=justifying)
    if take_over_data is not None:
        overridden_id = take_over_data["overridden_run_id"] or "<unknown>"
        message = f"{message}; override: live holder run '{overridden_id}' overridden: {take_over_data['reason']}"

    # --- GATE: the lifecycle automation policy (lifepol `73gon-zom99` E-03), before any mutation and
    # in the dry run too, so a closed C-7 is reported by the preview rather than discovered at apply.
    policy_verdict = _terminal_policy_verdict(
        repo_root,
        plan_path,
        actor,
        policy_allow=policy_allow,
        policy_deny=policy_deny,
        env=env,
    )
    evidence["lifecycle_policy"] = {
        "verdict": policy_verdict.verdict,
        "closure_kind": policy_verdict.closure_kind,
        "reason": policy_verdict.reason,
        "effective_overrides": list(policy_verdict.effective_overrides),
    }
    if not policy_verdict.permitted:
        return FinalizeResult(
            EXIT_FINDINGS,
            None,
            f"REFUSED: {_ss.format_policy_refusal(policy_verdict)}",
            evidence,
            (ROLLUP_REFUSED_POLICY,),
        )
    policy_note = _policy_attestation_note(policy_verdict)
    if policy_note:
        message = f"{message} {policy_note}"
    evidence["history_message"] = message
    evidence["shared_gates"] = list(ROLLUP_SHARED_GATES)
    evidence["omitted_gates"] = dict(ROLLUP_OMITTED_GATES)

    if not apply:
        return FinalizeResult(
            EXIT_OK,
            None,
            f"rollup retirement gates PASSED for orchestrator {plan_id} of Set {setid} "
            f"({len(justifying)} executed child(ren)); re-run with apply=True to perform it.",
            evidence,
            (),
        )

    rec = _ss.read_artifact_record(plan_path, repo_root, default_type="plans")
    if rec is None:
        return FinalizeResult(
            EXIT_CANNOT_RUN,
            None,
            f"could not read plan record for {plan_path}.",
            evidence,
        )

    # --- GATE: the EXCLUSIVE finalize writer lock, then the SAME journaled two-phase transaction the
    # main path runs (`_finalize_transaction` performs the journal, the plan move, the fail-loud index
    # refresh, the path-scoped commit and the post-transition lint). Taking the same lock is
    # mandatory, not defensive: this runs inside a live runner that may be finalizing a child at the
    # same moment, in a checkout shared with other agents.
    lock_roots = _finalize_lock_roots(repo_root, storage_ctx.git_root)
    acquired_locks: List[Path] = []
    try:
        for lock_root in lock_roots:
            acquire_finalize_lock(lock_root, plan_id)
            acquired_locks.append(lock_root)
    except TransactionLockError as exc:
        for lock_root in reversed(acquired_locks):
            release_finalize_lock(lock_root)
        return FinalizeResult(EXIT_CANNOT_RUN, None, str(exc), evidence)
    try:
        result = _finalize_transaction(
            repo_root,
            plan_path,
            plan_rel,
            plan_id,
            rec,
            actor,
            message,
            evidence,
            fault_injection,
            run_id=run_id,
            item_id6=plan_id,
            env=env,
        )
    finally:
        for lock_root in reversed(acquired_locks):
            release_finalize_lock(lock_root)

    if (
        apply
        and auto_close
        and result.exit_code == EXIT_OK
        and storage_ctx.mode != "companion-lane-staged"
    ):
        _run_post_finalize_autoclose(
            repo_root,
            plan_path=plan_path,
            plan_id=plan_id,
            storage_ctx=storage_ctx,
            result=result,
            run_id=run_id,
            policy_allow=policy_allow,
            policy_deny=policy_deny,
            env=env,
        )
    return result


def finalize(
    repo_root: Path,
    plan_path: Path,
    actor: str,
    message: str,
    *,
    apply: bool = False,
    auto_close: bool = True,
    scope_reasons: Optional[Dict[str, str]] = None,
    scope_acks: Optional[Dict[str, str]] = None,
    interactive: bool = False,
    prompt=None,
    plan_selector: Optional[str] = None,
    fault_injection: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
    run_id: Optional[str] = None,
    take_over: Optional[str] = None,
    without_receipt: Optional[str] = None,
    base: Optional[str] = None,
    policy_allow: Optional[Sequence[str]] = None,
    policy_deny: Optional[Sequence[str]] = None,
    verifier_verdict: str = "not-checked",
    decided_by: str = "human",
    decision: str = "verified",
) -> FinalizeResult:
    """The atomic terminal transaction for one IPD (precheck + two-way reconciliation + transition).

    On the happy path (``apply=True``): validate receipt + pre-transition lint + scope-delta
    computation (Order 04); reconcile the two-way scope delta (Order 05: out-of-scope edits need a
    recorded reason, in-scope-unmodified declared paths need an acknowledgment - via ``scope_reasons``
    / ``scope_acks`` or the TTY ``prompt``); then append the attributed history entry (INCLUDING the
    verbatim reconciliation note), set terminal status, move the plan, refresh the owned index
    fail-loud, create the path-scoped lifecycle commit, run post-transition lint, and report the
    commit + three-phase gate evidence. A missing reason/ack fails closed naming the exact
    re-invocation. (Rollback/failure semantics are Order 06.)

    ``env`` defaults to ``os.environ`` and exists so the worker-role refusal below is testable without
    mutating global process state, mirroring `worker_role_active`'s and `retire_orchestrator`'s design.
    """
    from agent_workflows import status_set as _ss

    evidence: Dict[str, Any] = {}

    # --- GATE: worker role. FIRST, before the actor gate, the file-exists check, crash recovery, the
    # precheck, or any mutation, so a refused invocation has NO side effect at all (finidem `42sux-ciq36`
    # E-06, closing the hole F-10b measured).
    #
    # WHY IT HAD TO MOVE HERE RATHER THAN BEING LEFT TO THE CLI. `worker_role_active` was checked in
    # the CLI WRAPPERS `run_begin`/`run_finalize` ONLY, and `status_set` contains ZERO references to
    # it, so `aw set executed <plan>` / `aw ipd set executed` - which delegate STRAIGHT into
    # `_delegate_plan_executed_to_finalize` -> this function - performed a FULL terminal transaction
    # from a managed worker lane with no role refusal whatsoever. Measured at authoring:
    # `worker_role_active` present in `run_finalize` True, in `finalize` False, in `status_set` False.
    #
    # `retire_orchestrator` had the IDENTICAL gap and closed it the same way, by checking the
    # predicate itself rather than hoping to inherit it; `ROLLUP_SHARED_GATES` records that as
    # `"worker-role-refusal"` with the note that it is NOT inherited. Putting the check at THIS choke
    # point is strictly better than a third copy in `status_set`, because this one site covers all
    # THREE callers (the CLI, the rollup's delegation, and `aw set executed`) and no future caller can
    # reach the transaction around it. `ROLLUP_REFUSED_WORKER_ROLE` is REUSED as the finding id so the
    # two transition paths report one vocabulary rather than two.
    #
    # HONEST LIMIT, stated rather than implied: unsetting `AW_EXECUTION_ROLE` remains possible for
    # a same-user worker with shell access. Per GUIDING_PRINCIPLES P15 and backlog `63faz-gir86` D7,
    # this check guards against honest workflow errors rather than a hostile agent; OS-level
    # containment (`66moy-pap31`) is optional isolation an operator may choose, not a required fix.
    if worker_role_active(os.environ if env is None else env):
        return FinalizeResult(
            EXIT_CANNOT_RUN,
            None,
            f"{LIFECYCLE_ROLE_ERROR} (refused: terminal finalize transaction). The runner performs "
            "begin/finalize for this lane from the coordinator role; report your result instead "
            "(write the outcome file the prompt names) and let the driver transition the plan.",
            evidence,
            (ROLLUP_REFUSED_WORKER_ROLE,),
        )

    # Resolve staged companion lane copy once at the finalize choke point so direct CLI
    # (`aw ipd finalize`), Python callers, and `status_set._delegate_plan_executed_to_finalize`
    # (`aw set executed` / `aw ipd set executed`) all operate on the lane's staged copy instead
    # of mutating the live companion repository.
    plan_path = _resolve_staged_companion_lane_plan(repo_root, plan_path)

    # FENCE (13sej-kiz72 E-05): The holder exception MUST come from the explicit `run_id` argument and
    # MUST NEVER be defaulted from `AW_RUN_ID` or any other environment variable. Both hosts export
    # `AW_RUN_ID` into the worker child environment for commit trailers; defaulting from the
    # environment would silently grant the worker the exception that D2 denies it.
    if take_over is not None and not take_over.strip():
        return FinalizeResult(
            EXIT_CANNOT_RUN,
            None,
            "--take-over requires a non-empty reason.",
            evidence,
        )

    take_over_data: Optional[Dict[str, Any]] = None
    plan_id_for_holder = _extract_plan_id(plan_path, repo_root=repo_root)
    if plan_id_for_holder:
        from agent_workflows import runner_shared as _rs

        holder_res = _rs.plan_holder(
            repo_root, plan_id_for_holder, exclude_run_id=run_id
        )
        if holder_res.verdict in (_rs.PLAN_HOLDER_HELD, _rs.PLAN_HOLDER_UNDETERMINABLE):
            if take_over and take_over.strip():
                take_over_data = {
                    "reason": take_over.strip(),
                    "overridden_run_id": holder_res.run_id,
                    "host": holder_res.host,
                }
            else:
                return FinalizeResult(
                    EXIT_CANNOT_RUN,
                    None,
                    _format_plan_holder_refusal(
                        "terminal finalize transaction", plan_id_for_holder, holder_res
                    ),
                    evidence,
                    (ROLLUP_REFUSED_PLAN_HELD,),
                )

    if not actor or not actor.strip():
        return FinalizeResult(
            EXIT_CANNOT_RUN, None, "finalize requires a non-empty --actor."
        )
    # THE FINALIZE CHOKE POINT (plan 58vog-kom81 E-02). This one site covers all THREE callers - the CLI
    # (`run_finalize`), `retire_orchestrator`'s rollup path, and `status_set`'s
    # `_delegate_plan_executed_to_finalize`, which is what `aw set executed` / `aw ipd set executed`
    # take - and it sits BEFORE any journal write, status write, move, or commit, which is the
    # property that matters: the defect being closed is a formatting failure detected AFTER the
    # lifecycle commit, leaving the transaction `committed-incomplete` with a resume instruction that
    # could not succeed. `finalize_precheck` is deliberately NOT guarded: it receives no actor at all,
    # so it never was a hole.
    from agent_workflows import attention_contract as _ac

    _actor_problem = _ac.actor_refusal(actor)
    if _actor_problem is not None:
        return FinalizeResult(EXIT_CANNOT_RUN, None, f"finalize: {_actor_problem}")
    if not message or not message.strip():
        return FinalizeResult(
            EXIT_CANNOT_RUN, None, "finalize requires a non-empty --message."
        )
    from agent_workflows import artifact_meta as _am

    if (
        not isinstance(verifier_verdict, str)
        or verifier_verdict not in _am.FINALIZE_VERIFIER_VERDICTS
    ):
        return FinalizeResult(
            EXIT_CANNOT_RUN,
            None,
            f"finalize: invalid --verifier-verdict {verifier_verdict!r}; "
            f"expected one of {sorted(_am.FINALIZE_VERIFIER_VERDICTS)}.",
            evidence,
        )
    if not isinstance(decided_by, str) or decided_by not in _am.FINALIZE_DECIDED_BY:
        return FinalizeResult(
            EXIT_CANNOT_RUN,
            None,
            f"finalize: invalid --decided-by {decided_by!r}; "
            f"expected one of {sorted(_am.FINALIZE_DECIDED_BY)}.",
            evidence,
        )
    if not isinstance(decision, str) or decision not in _am.FINALIZE_DECISIONS:
        return FinalizeResult(
            EXIT_CANNOT_RUN,
            None,
            f"finalize: invalid --decision {decision!r}; "
            f"expected one of {sorted(_am.FINALIZE_DECISIONS)}.",
            evidence,
        )
    if take_over_data is not None:
        overridden_id = take_over_data["overridden_run_id"] or "<unknown>"
        message = f"{message} (override: live holder run '{overridden_id}' overridden: {take_over_data['reason']})"
    if not plan_path.is_file():
        return FinalizeResult(
            EXIT_CANNOT_RUN, None, f"plan file not found: {plan_path}"
        )

    # Standing reusable IPD non-terminalization guard (spec 76hik-sih74 Section 4.7,
    # IPD-REUSE-NO-TERMINAL-MOVE): unconditionally refuse finalizing any plan in `reusable/`
    # or with status `reusable` before any journal, status change, move, or commit.
    try:
        _fin_text = plan_path.read_text(encoding="utf-8")
    except OSError as exc:
        return FinalizeResult(
            EXIT_CANNOT_RUN, None, f"cannot read plan file {plan_path}: {exc}", evidence
        )
    from agent_workflows import ipd_lint as _fin_lint

    _fin_state = _resolve_plan_state(plan_path, _fin_text, repo_root=repo_root)
    _fin_doc = _fin_lint.parse(_fin_text, state=_fin_state, path=plan_path)
    _fin_is_reusable, _fin_bucket, _fin_st_status, _fin_doc_status = (
        _detect_reusable_plan(
            plan_path, plan_state=_fin_state, doc=_fin_doc, plan_text=_fin_text
        )
    )
    if _fin_is_reusable:
        _fin_plan_id = (
            _fin_doc.meta_fields.get("Id") or plan_id_for_holder or ""
        ).strip()
        evidence["plan_id"] = _fin_plan_id
        evidence["reusable_non_terminal"] = True
        return FinalizeResult(
            EXIT_FINDINGS,
            None,
            _format_reuse_no_terminal_move_message(_fin_plan_id),
            evidence,
            (FINDING_REUSE_NO_TERMINAL_MOVE,),
        )

    # --- Early recovery: a prior interrupted/committed-incomplete transaction (Order 72vir-voh28). ---
    # EXTRACTED into `_early_recovery_result` (orchretire-02 `69sir-fof11` E-01/E-02) so the runner-owned
    # rollup transition performs the IDENTICAL recovery, shared by construction rather than by a
    # second copy that could drift from this one.
    early = _early_recovery_result(repo_root, plan_path, evidence, apply=apply)
    if early is not None:
        return early

    exit_code, msg, evidence, findings = finalize_precheck(
        repo_root, plan_path, without_receipt=without_receipt, base=base
    )
    if exit_code != EXIT_OK:
        return FinalizeResult(exit_code, None, msg, evidence, findings)
    # legacyfin `60vux-heg35` E-05: a receiptless finalize is announced on EVERY result (preview,
    # refusal later in the flow, success), so neither a human nor an agent can miss it.
    receiptless_note = receiptless_history_note(evidence)

    # --- Order 05: two-way scope reconciliation (surfaces + attributes both deltas) ---
    audit = evidence.get("scope_audit", {})
    out_of_scope = list(audit.get("out_of_scope_paths", []))
    in_scope_unmodified = list(audit.get("in_scope_unmodified", []))
    # rcptwiden `89tiv-pec73` E-04: paths ADDED to `Scope-Paths` under an accepted additive widening each
    # demand their own reason, unconditionally and independently of `out_of_scope`.
    widened = list(audit.get("widened_paths", []))
    plan_id = str(evidence.get("plan_id") or "")
    if not plan_id and plan_path.is_file():
        try:
            from agent_workflows import ipd_lint as _lint

            p_text = plan_path.read_text(encoding="utf-8")
            p_state = _resolve_plan_state(plan_path, p_text, repo_root=repo_root)
            plan_id = (
                _lint.parse(p_text, state=p_state, path=plan_path).meta_fields.get("Id")
                or ""
            ).strip()
        except OSError:
            plan_id = ""
    receipt_reasons = read_scope_reasons(repo_root, plan_id) if plan_id else {}
    auto_backlog_reasons = auto_reconcile_new_open_backlog_paths(
        repo_root,
        str(evidence.get("base_head") or "").strip(),
        out_of_scope,
        source_label="aw ipd finalize",
    )
    effective_scope_reasons = {
        **auto_backlog_reasons,
        **receipt_reasons,
        **{k: v for k, v in (scope_reasons or {}).items() if str(v).strip()},
    }
    reconcile = _reconcile_scope(
        plan_selector or (plan_path.name),
        actor,
        message,
        out_of_scope,
        in_scope_unmodified,
        scope_reasons=effective_scope_reasons,
        scope_acks=scope_acks,
        interactive=interactive,
        prompt=prompt,
        widened=widened,
    )
    evidence["scope_reconciliation"] = {
        "reasons": reconcile.reasons,
        "acks": reconcile.acks,
        "resolved": reconcile.ok,
        "widened_paths": list(widened),
        "auto_reconciled_backlog_paths": sorted(auto_backlog_reasons),
    }
    if not reconcile.ok:
        findings_list: List[str] = []
        widened_set = set(widened)
        for p in reconcile.missing_reasons:
            if p in widened_set:
                # rcptwiden `89tiv-pec73` E-04: name the act accurately. This path was DECLARED, so calling
                # it out-of-scope would misdescribe the honest thing the executor did.
                findings_list.append(
                    "path ADDED to Scope-Paths after begin needs a --scope-reason: " + p
                )
            else:
                findings_list.append(f"out-of-scope path needs a --scope-reason: {p}")
        for p in reconcile.missing_acks:
            findings_list.append(
                f"declared-but-unmodified path needs a --scope-ack: {p}"
            )
        # `45jav-jab67` E-03: name the evidence that produced the demand. A demand backed by
        # `commit-cohesion` may legitimately include a CO-WORKER's path (the heuristic's documented
        # false-DEMAND cost), so a reader who knows that can check before writing a reason they would
        # be asserting falsely. A demand backed by `run-record-exact` came from this execution's own
        # recorded commits and needs no such second look. Appended to the refusal a human actually
        # reads, not only to the evidence dict, because the whole point is to inform the person
        # composing the reasons.
        source = str(evidence.get("attribution_source") or "unknown")
        source_note = {
            "run-record-exact": (
                "attribution: run-record-exact (this execution's own recorded commit SHAs; "
                "every path below is genuinely this plan's)"
            ),
            "commit-cohesion": (
                "attribution: commit-cohesion (HEURISTIC fallback, no run record for this item). "
                "A path below MAY belong to a concurrent agent whose commit touched one of this "
                "plan's declared paths; verify before writing a reason you would be asserting"
            ),
            "none-fail-closed": (
                "attribution: none (fail-closed). No ownership evidence was available, so every "
                "out-of-scope path is demanded rather than excused"
            ),
        }.get(source, f"attribution: {source}")
        return FinalizeResult(
            EXIT_FINDINGS,
            None,
            "finalize needs scope reconciliation answers (plan left unmoved).\n  "
            + source_note
            + "\nSupply them with:\n  "
            + reconcile.needs_input_command,
            evidence,
            tuple(findings_list),
        )

    # --- GATE: the lifecycle automation policy (lifepol `73gon-zom99` E-03, spec `96neb-muh63` 3.3,
    # 4.1 C-5/C-7). AFTER reconciliation, because C-5 is whether an automated caller is answering a
    # scope-reason demand; BEFORE the preview return and any journal write, so a refusal is side-effect
    # free and a dry run reports it.
    policy_verdict = _terminal_policy_verdict(
        repo_root,
        plan_path,
        actor,
        policy_allow=policy_allow,
        policy_deny=policy_deny,
        scope_reason_answered=bool(reconcile.reasons),
        env=env,
    )
    evidence["lifecycle_policy"] = {
        "verdict": policy_verdict.verdict,
        "closure_kind": policy_verdict.closure_kind,
        "reason": policy_verdict.reason,
        "effective_overrides": list(policy_verdict.effective_overrides),
    }
    if not policy_verdict.permitted:
        return FinalizeResult(
            EXIT_FINDINGS,
            None,
            f"finalize refused: {_ss.format_policy_refusal(policy_verdict)} (plan left unmoved).",
            evidence,
            (ROLLUP_REFUSED_POLICY,),
        )
    # The override is recorded ONCE, here, in the caller's message, which the composer then fits to
    # the history cap. `status_set` skips the policy for a plan `->executed`, so it cannot append it
    # again (no double suffix).
    policy_note = _policy_attestation_note(policy_verdict)
    if policy_note:
        message = f"{message} {policy_note}"

    if not apply:
        return FinalizeResult(
            EXIT_OK,
            None,
            "precheck + reconciliation passed; re-run with --apply to perform the terminal transaction.",
            evidence,
            (),
        )

    # Resolve storage context before composing the finalize history message so reduction metadata
    # cites "lifecycle commit message" only when a lifecycle git commit will actually be written.
    storage_ctx = _plan_storage_context(repo_root, plan_path)

    # Compose the metadata history message within MAX_PROSE_DESCRIPTIVE_LEN while preserving the
    # complete unabridged message body for the lifecycle git commit.
    composed = _compose_finalize_history_message(
        message,
        reasons=reconcile.reasons,
        acks=reconcile.acks,
        widened=widened,
        disregarded_paths=evidence.get("scope_audit", {}).get(
            "disregarded_no_evidence_paths", []
        ),
        attribution_source=evidence.get("attribution_source"),
        all_declared_unmodified=evidence.get("scope_audit", {}).get(
            "all_declared_unmodified", False
        ),
        in_scope_unmodified=evidence.get("scope_audit", {}).get(
            "in_scope_unmodified", []
        ),
        receiptless_note=receiptless_note,
        has_lifecycle_commit=storage_ctx.git_root is not None,
        run_id=run_id,
    )
    evidence["scope_reconciliation"]["history_message_reduced"] = composed.reduced
    if composed.reduction is not None:
        evidence["scope_reconciliation"]["history_message_reduction"] = (
            composed.reduction
        )

    # --- E-02/E-03 forward transition, wrapped in the durable two-phase journal (Order 72vir-voh28) ---
    rec = _ss.read_artifact_record(plan_path, repo_root, default_type="plans")
    if rec is None:
        return FinalizeResult(
            EXIT_CANNOT_RUN,
            None,
            f"could not read plan record for {plan_path}.",
            evidence,
        )
    plan_id = (rec.id6 or "").strip() or Path(plan_path).name
    plan_rel = _repo_relative(repo_root, plan_path)

    # Acquire the exclusive finalize lock(s) in canonical root order (a live second writer fails
    # with a retry diagnostic; any already-acquired lock is released if a subsequent one fails).
    lock_roots = _finalize_lock_roots(repo_root, storage_ctx.git_root)
    acquired_locks: List[Path] = []
    try:
        for lock_root in lock_roots:
            acquire_finalize_lock(lock_root, plan_id)
            acquired_locks.append(lock_root)
    except TransactionLockError as exc:
        for lock_root in reversed(acquired_locks):
            release_finalize_lock(lock_root)
        return FinalizeResult(EXIT_CANNOT_RUN, None, str(exc), evidence)

    try:
        result = _finalize_transaction(
            repo_root,
            plan_path,
            plan_rel,
            plan_id,
            rec,
            actor,
            composed.history_message,
            evidence,
            fault_injection,
            run_id=run_id,
            item_id6=plan_id,
            env=env,
            commit_message_body=composed.full_message,
            verifier_verdict=verifier_verdict,
            decided_by=decided_by,
            decision=decision,
        )
    finally:
        for lock_root in reversed(acquired_locks):
            release_finalize_lock(lock_root)

    if (
        apply
        and auto_close
        and result.exit_code == EXIT_OK
        and storage_ctx.mode != "companion-lane-staged"
    ):
        _run_post_finalize_autoclose(
            repo_root,
            plan_path=plan_path,
            plan_id=plan_id,
            storage_ctx=storage_ctx,
            result=result,
            run_id=run_id,
            policy_allow=policy_allow,
            policy_deny=policy_deny,
            env=env,
        )
    return result


def _finalize_transaction(
    repo_root: Path,
    plan_path: Path,
    plan_rel: str,
    plan_id: str,
    rec,
    actor: str,
    message: str,
    evidence: Dict[str, Any],
    fault_injection: Optional[str],
    *,
    run_id: Optional[str] = None,
    item_id6: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
    commit_message_body: Optional[str] = None,
    verifier_verdict: str = "not-checked",
    decided_by: str = "human",
    decision: str = "verified",
) -> FinalizeResult:
    """The journaled two-phase terminal transaction (called under the finalize lock).

    Phases: PREPARED (snapshot) -> MUTATING (status edit + plan move, IN A COORDINATOR-OWNED
    WORKTREE) -> READY_TO_COMMIT -> commit THERE -> land in the shared checkout by a REFUSING
    fast-forward -> classify by OBSERVED state -> post-reconciliation index refresh ->
    post-transition -> COMPLETE. Any pre-commit failure/interrupt rolls back idempotently; a
    committed-incomplete transaction resumes via the SAME command with no history rewrite; ambiguous
    evidence is unknown-outcome (fail closed).

    WHERE THE MUTATIONS HAPPEN, AND WHAT THAT DOES AND DOES NOT BUY (plan `64yor-yes38`). The status edit,
    the plan move and the commit all happen in a throwaway worktree on its OWN branch, created and
    owned by the coordinator, so the SHARED checkout is never mid-move and is never the tree
    ``pre-commit`` stashes. MEASURED BEFORE the change, sampling `git status --porcelain` in the
    shared tree at two instants of a successful retirement: post-move it read
    ``RM <pending> -> <executed>`` and pre-commit ``R  <same>`` plus the two untracked manifests.

    THE WINDOW SHRINKS, IT DOES NOT VANISH, and this docstring says so because the stronger claim was
    measured FALSE. A ref that advances while the shared working tree still holds the old layout is
    WORSE than the window it replaces: HEAD says ``executed/`` while the tree holds ``pending/``,
    which reads as an unexplained REVERSE rename. So the shared tree is still written, by exactly ONE
    step: a ``git merge --ff-only`` that git itself performs, that updates the ref and the tree
    together, and that REFUSES rather than clobbers when a peer's uncommitted change is in the way
    (see :func:`land_worktree_commit`). Plus the post-reconciliation manifest refresh, which writes
    only gitignored generated views.

    WHICH LAYER COVERS WHICH FAILURE, since the journal and the worktree are complementary and
    deleting either would be a mistake:

    * THE WORKTREE shortens the WITHIN-INVOCATION exposure of the shared checkout. It cannot classify
      anything, and it does not survive the process.
    * THE JOURNAL covers ACROSS-INVOCATION crashes. ``PHASE_PREPARED``/``PHASE_MUTATING``/
      ``PHASE_READY_TO_COMMIT`` are rolled back idempotently on the next invocation;
      ``PHASE_COMMITTED_INCOMPLETE`` is RESUMED, never reverted; ``PHASE_UNKNOWN_OUTCOME`` fails
      closed. A compare-and-swap or a fast-forward can express none of that.

    A REFUSED RECONCILIATION IS NOT ``PHASE_COMMITTED_INCOMPLETE``. In this ordering the ff-only merge
    IS the branch advance, so a refusal leaves the lifecycle commit UNREACHABLE from the branch:
    nothing is committed as far as the branch is concerned, so the transaction rolls back and reports
    the refusal (or the race) honestly. ``PHASE_COMMITTED_INCOMPLETE`` is reached only AFTER the merge
    succeeded, which is also why a post-commit manifest-refresh failure lands there rather than being
    rolled back.
    """
    from agent_workflows import artifact_core as _core
    from agent_workflows import status_set as _ss

    storage_ctx = _plan_storage_context(repo_root, plan_path)
    plans_dir = _plans_dir_of(repo_root, plan_path)
    evidence["plan_storage_mode"] = storage_ctx.mode
    if storage_ctx.mode == "companion-lane-staged":
        evidence["companion_lane_staged"] = True

    def _fault(tag: str) -> None:
        if fault_injection == tag:
            raise _InjectedFault(tag)

    # --- RESUME: an existing journal means a prior attempt was interrupted. ---
    existing = read_finalize_journal(repo_root, plan_id)
    if existing is not None:
        phase = existing.get("phase")
        if phase in _PRE_COMMIT_PHASES:
            # Interrupted before the commit: finish rollback idempotently, then start fresh below.
            ok, msg = _rollback_precommit(repo_root, existing)
            if not ok:
                existing["phase"] = PHASE_UNKNOWN_OUTCOME
                existing["rollback_error"] = msg
                _write_finalize_journal(repo_root, existing)
                return FinalizeResult(
                    EXIT_CANNOT_RUN,
                    None,
                    f"prior interrupted finalize could not be rolled back ({msg}); journal retained "
                    "for recovery. NOT restored.",
                    evidence,
                )
            _clear_finalize_journal(repo_root, plan_id)
            # fall through to a fresh attempt
        elif phase == PHASE_COMMITTED_INCOMPLETE:
            return _resume_post_commit(repo_root, existing, plan_id, evidence)
        elif phase == PHASE_UNKNOWN_OUTCOME:
            return FinalizeResult(
                EXIT_CANNOT_RUN,
                None,
                f"finalize journal for {plan_id} is in unknown-outcome (ambiguous prior attempt); "
                f"resolve manually and clear {finalize_journal_path(repo_root, plan_id)}.",
                evidence,
                tuple(existing.get("findings", ())),
            )
        # PHASE_COMPLETE: a stale complete journal - clear and proceed fresh.
        else:
            _clear_finalize_journal(repo_root, plan_id)

    try:
        original_bytes = plan_path.read_text(encoding="utf-8")
    except OSError as exc:
        return FinalizeResult(
            EXIT_CANNOT_RUN, None, f"cannot read plan: {exc}", evidence
        )

    # --- Non-git / companion-lane-staged transition: move & update on disk without committing to
    #     the target git branch. For `companion-lane-staged`, `.aw/records/` is gitignored inside
    #     the lane and `integrate_lane_branch` atomically routes the executed plan to the companion
    #     repository after target code validation and merge succeed. ---
    if storage_ctx.git_root is None:
        plan_root = (
            repo_root if storage_ctx.mode == "companion-lane-staged" else plans_dir
        )
        orig_rel = (
            storage_ctx.plan_git_rel
            if storage_ctx.mode == "companion-lane-staged"
            else plan_path.resolve().relative_to(plans_dir.resolve()).as_posix()
        )
        dest_rel = (
            (plans_dir / "executed" / Path(plan_path).name)
            .resolve()
            .relative_to(plan_root.resolve())
            .as_posix()
        )
        rc, pre_head, _err = _git(repo_root, ["rev-parse", "HEAD"])
        pre_head = pre_head.strip() if rc == 0 else "unversioned"
        meta_abs = _companion_meta_log_path(plans_dir, plan_id)
        meta_rel: Optional[str] = None
        meta_orig_bytes: Optional[str] = None
        meta_orig_mode: Optional[int] = None
        if meta_abs is not None:
            try:
                meta_orig_bytes = meta_abs.read_text(encoding="utf-8")
            except OSError as exc:
                return FinalizeResult(
                    EXIT_CANNOT_RUN,
                    None,
                    f"cannot read companion metadata log {meta_abs}: {exc}",
                    evidence,
                )
            meta_orig_mode = replacement_mode(meta_abs)
            meta_rel = (
                meta_abs.resolve().relative_to(plan_root.resolve()).as_posix()
                if _is_subpath(meta_abs, plan_root)
                else str(meta_abs.resolve())
            )
        nongit_owned = [orig_rel, dest_rel] + ([meta_rel] if meta_rel else [])
        journal: Dict[str, Any] = {
            "schema_version": FINALIZE_JOURNAL_SCHEMA_VERSION,
            "plan_id": plan_id,
            "plan_digest": plan_content_digest(original_bytes),
            "original_path": orig_rel,
            "original_bytes": original_bytes,
            "original_mode": replacement_mode(plan_path),
            "dest_path": dest_rel,
            "pre_head": pre_head,
            "owned_paths": nongit_owned,
            "git_index_entries": {},
            "plan_git_mode": storage_ctx.mode,
            "receipt_id": plan_id,
            "actor": actor,
            "message": message,
            "phase": PHASE_PREPARED,
            "created_at": _utc_now(),
        }
        if meta_rel is not None and meta_orig_bytes is not None:
            journal["meta_log_path"] = meta_rel
            journal["meta_log_original_bytes"] = meta_orig_bytes
            journal["meta_log_original_mode"] = meta_orig_mode
        if plan_root.resolve() != repo_root.resolve():
            journal["plan_git_root"] = str(plan_root.resolve())
        _write_finalize_journal(repo_root, journal)

        def _rollback_nongit(
            reason: str, exit_code: int = EXIT_CANNOT_RUN
        ) -> FinalizeResult:
            cur = read_finalize_journal(repo_root, plan_id) or journal
            ok, msg = _rollback_precommit(repo_root, cur)
            if not ok:
                cur["phase"] = PHASE_UNKNOWN_OUTCOME
                cur["rollback_error"] = msg
                _write_finalize_journal(repo_root, cur)
                return FinalizeResult(
                    exit_code,
                    None,
                    f"{reason}; rollback FAILED ({msg}); journal retained, repository NOT reported "
                    "restored.",
                    evidence,
                )
            _clear_finalize_journal(repo_root, plan_id)
            return FinalizeResult(
                exit_code,
                None,
                f"{reason}; rolled back to pre-finalize state.",
                evidence,
            )

        journal["phase"] = PHASE_MUTATING
        _write_finalize_journal(repo_root, journal)
        try:
            _fault("before_mutation")
            plan_state_nongit = _resolve_plan_state(
                plan_path, original_bytes, repo_root=repo_root
            )
            ns, extra_events = _build_finalize_transition_inputs(
                actor,
                message,
                evidence,
                run_id=run_id,
                plan_text=original_bytes,
                plan_path=plan_path,
                plan_state=plan_state_nongit,
                meta_log_path=meta_abs,
                verifier_verdict=verifier_verdict,
                decided_by=decided_by,
                decision=decision,
            )
            dest_path, _norm = _ss.apply_status_change(
                rec, "executed", repo_root, ns, extra_events=extra_events
            )
            from agent_workflows import selectors as _fin_sel

            _fin_sel.drop_scan()
            if evidence.get("transition") == "orchestrator-rollup":
                moved_text = dest_path.read_text(encoding="utf-8")
                updated_text = _insert_rollup_checklist_statement(moved_text)
                if updated_text != moved_text:
                    dest_path.write_text(updated_text, encoding="utf-8")
            dest_rel = dest_path.resolve().relative_to(plan_root.resolve()).as_posix()
            try:
                journal["moved_bytes"] = dest_path.read_text(encoding="utf-8")
            except OSError:
                journal["moved_bytes"] = None
            if meta_abs is not None and meta_abs.is_file():
                try:
                    journal["meta_log_written_bytes"] = meta_abs.read_text(
                        encoding="utf-8"
                    )
                except OSError:
                    journal["meta_log_written_bytes"] = None
            journal["dest_path"] = dest_rel
            journal["owned_paths"] = [orig_rel, dest_rel] + (
                [meta_rel] if meta_rel else []
            )
            _write_finalize_journal(repo_root, journal)
            _fault("after_move")
        except _InjectedFault as exc:
            return _rollback_nongit(f"fault-injected finalize failure ({exc})")
        except Exception as exc:
            return _rollback_nongit(f"finalize mutation failed ({exc})")

        commit_ref = pre_head
        journal["phase"] = PHASE_COMMITTED_INCOMPLETE
        journal["lifecycle_commit"] = commit_ref
        _write_finalize_journal(repo_root, journal)
        return _complete_after_commit(
            repo_root, dest_path, plan_id, commit_ref, actor, evidence
        )

    tx_git_root = storage_ctx.git_root
    tx_plan_rel = storage_ctx.plan_git_rel
    dest_rel = (
        (plans_dir / "executed" / Path(plan_path).name)
        .resolve()
        .relative_to(tx_git_root.resolve())
        .as_posix()
    )
    meta_rel = _companion_meta_log_rel(tx_git_root, plans_dir, plan_id)
    # The retired static plans manifests are deliberately ABSENT here. Finalize no
    # longer writes them at all (plan `85bek-qan38`, spec `45xew-rij49` 4.5: the SQLite metadata cache replaces
    # them), and they are generated output that no `aw` verb commits, so naming
    # them here would (a) put a gitignored path in the `git add` set, which exits 1 and stages
    # NOTHING, wedging the whole transaction, and (b) make `_rollback_precommit`'s
    # `git restore --staged -- <p>` emit a spurious "pathspec did not match" error for an untracked
    # path, precisely when something has already gone wrong. `aw index plans --check` byte-compares
    # a rebuild against the file ON DISK, never against git, so it is unaffected.
    owned_paths = [tx_plan_rel, dest_rel] + ([meta_rel] if meta_rel else [])

    # --- PREPARED: snapshot everything needed to roll back, atomically, before any mutation. ---
    rc, pre_head, _err = _git(tx_git_root, ["rev-parse", "HEAD"])
    pre_head = pre_head.strip() if rc == 0 else "unversioned"

    # NOTE: the journal deliberately carries no `index_json_before`/`index_md_before` content
    # snapshot, and it STILL does not need one after plan `34roz-bib41` - but the REASON changed, so read
    # this before reinstating them. Those keys once existed to restore the plans manifests on
    # rollback and nothing read them, because rollback regenerated the manifests from the corpus
    # instead; they were dead weight describing a restore that never happened, and they were removed
    # in `674f2c68`. `34roz-bib41` then measured that the REGENERATION was itself the bug: it left
    # untracked index manifest files in a tree that had none, so a failed transition did not leave
    # the tree as it found it. The fix removed the regeneration rather than adding a restore, because
    # NOTHING in the pre-commit phase writes the shared manifests (they are gitignored and the
    # mutations happen in a coordinator worktree - see
    # `_pre_commit_phase_leaves_manifests_untouched`), so there is nothing to restore and a snapshot
    # would be ~200 KB rewritten on every one of the journal's phase transitions.
    # WHEN A SNAPSHOT WOULD BECOME CORRECT: only if that invariant is broken, i.e. if some future
    # step writes the shared manifests BEFORE the commit. The test pinning the invariant is designed
    # to fail first in that case; do not add the keys back without breaking it.
    journal = {
        "schema_version": FINALIZE_JOURNAL_SCHEMA_VERSION,
        "plan_id": plan_id,
        "plan_digest": plan_content_digest(original_bytes),
        "original_path": tx_plan_rel,
        "original_bytes": original_bytes,
        "original_mode": replacement_mode(plan_path),
        "dest_path": dest_rel,
        "pre_head": pre_head,
        "owned_paths": owned_paths,
        "git_index_entries": _git_index_entries(tx_git_root, owned_paths),
        "plan_git_mode": storage_ctx.mode,
        "receipt_id": plan_id,
        "actor": actor,
        "message": message,
        "phase": PHASE_PREPARED,
        "created_at": _utc_now(),
    }
    if tx_git_root.resolve() != repo_root.resolve():
        journal["plan_git_root"] = str(tx_git_root.resolve())
    _write_finalize_journal(repo_root, journal)

    def _rollback_and_return(
        reason: str,
        exit_code: int = EXIT_CANNOT_RUN,
        *,
        shared_tree_untouched: bool = False,
    ) -> FinalizeResult:
        cur = read_finalize_journal(repo_root, plan_id) or journal
        if shared_tree_untouched:
            cur["shared_tree_untouched"] = True
        ok, msg = _rollback_precommit(repo_root, cur)
        if not ok:
            cur["phase"] = PHASE_UNKNOWN_OUTCOME
            cur["rollback_error"] = msg
            _write_finalize_journal(repo_root, cur)
            return FinalizeResult(
                exit_code,
                None,
                f"{reason}; rollback FAILED ({msg}); journal retained, repository NOT reported "
                "restored.",
                evidence,
            )
        _clear_finalize_journal(repo_root, plan_id)
        return FinalizeResult(
            exit_code, None, f"{reason}; rolled back to pre-finalize state.", evidence
        )

    from agent_workflows import git_commit_helper as _gch

    # The subject grammar is `artifact_core`'s (IPD `15gog-puf24` E-02), not a local literal: the pre-commit
    # gate and the run viewer's discrepancy classifier both MATCH what is produced here, and a
    # hand-written copy in any one of them drifts silently (see `artifact_core.finalize_commit_subject`).
    raw_commit_msg = (
        f"{_core.finalize_commit_subject(plan_id)} {plan_id} -> executed"
        f"\n\n{commit_message_body or message}\n\n"
        f"Executed by {actor} via aw ipd finalize."
    )
    _fin_model = _gch.model_from_actor(actor)
    _fin_ident = _gch.agent_commit_identity(
        tx_git_root,
        model=_fin_model,
        run_id=run_id,
        item_id6=item_id6 or plan_id,
        message=raw_commit_msg,
        base_env=env,
    )
    commit_msg = _fin_ident.message

    # --- MUTATING + READY_TO_COMMIT + the commit, ALL IN A COORDINATOR-OWNED WORKTREE (`64yor-yes38`). ---
    #
    # WHAT MOVED AND WHY. These three used to happen in the SHARED checkout: the status edit and the
    # `git mv` there, then `commit_isolated` copying those paths into a private DETACHED worktree to
    # keep `pre-commit`'s stash off the shared tree. That left a real window in which the shared tree
    # held a moved-but-uncommitted plan (measured: `RM <pending> -> <executed>` at the post-move
    # instant). Now the mutation happens in the worktree too, so the shared tree is never mid-move.
    #
    # WHY NOT `commit_isolated`, which already exists for this. Its copy direction is SHARED ->
    # WORKTREE (`shutil.copy2(src, dst)` per named path, propagating a deletion when the shared source
    # is absent), so a mutation performed in a DIFFERENT worktree is invisible to it and the paths it
    # would be told to commit do not exist in the shared tree at all. MEASURED: it returns
    # `error` / "git add failed in isolated worktree: fatal: pathspec '<executed path>' did not match
    # any files", HEAD unmoved, nothing committed. It also performs the ref advance itself, under a
    # CAS, which is precisely the step that must NOT precede the fast-forward below. It is therefore
    # left entirely alone (it still backs `git_commit_helper.offer_commit`, the shared self-commit path
    # behind every other `aw` verb) and this path uses the `coordinator_worktree` sibling instead.
    #
    # THE PLAN'S CURRENT BYTES ARE MIRRORED IN, not read from HEAD, and that is behavior-preserving
    # rather than a nicety: MEASURED on the pre-change code, an executing agent's UNCOMMITTED evidence
    # edits to its own plan file are carried into the lifecycle commit today. Snapshotting HEAD instead
    # would silently drop them.
    from agent_workflows import commit_lock as _clock

    journal["phase"] = PHASE_MUTATING
    _write_finalize_journal(repo_root, journal)

    landed: Optional[str] = None
    landing: Optional[ReconcileLanding] = None
    stage = list(owned_paths)
    try:
        with _clock.coordinator_worktree(
            tx_git_root, label=plan_id, base=pre_head
        ) as coord:
            _fault("before_mutation")
            # Mirror the plan's CURRENT shared-tree bytes to the worktree copy, so an uncommitted
            # in-progress edit rides the transition exactly as it does today.
            wt_plan = coord.path / tx_plan_rel
            wt_plan.parent.mkdir(parents=True, exist_ok=True)
            wt_plan.write_text(original_bytes, encoding="utf-8")
            wt_rec = _ss.read_artifact_record(wt_plan, coord.path, default_type="plans")
            if wt_rec is None:
                raise RuntimeError(
                    f"could not read the plan record inside the coordinator worktree ({wt_plan})"
                )
            from agent_workflows import artifact_meta as _am

            try:
                _records_rel_in_tx = plans_dir.parent.resolve().relative_to(
                    tx_git_root.resolve()
                )
                wt_records_root = (coord.path / _records_rel_in_tx).resolve()
            except ValueError:
                wt_records_root = (
                    (coord.path / "records")
                    if tx_git_root.resolve() != repo_root.resolve()
                    else (coord.path / ".aw" / "records")
                ).resolve()
            wt_meta_log: Optional[Path] = wt_records_root / "meta" / f"{plan_id}.jsonl"
            if wt_meta_log is not None and not wt_meta_log.is_file():
                wt_meta_log = _companion_meta_log_path(plans_dir, plan_id)
            plan_state_wt = _resolve_plan_state(
                plan_path, original_bytes, repo_root=repo_root
            )
            ns, extra_events = _build_finalize_transition_inputs(
                actor,
                message,
                evidence,
                run_id=run_id,
                plan_text=original_bytes,
                plan_path=plan_path,
                plan_state=plan_state_wt,
                meta_log_path=wt_meta_log,
                verifier_verdict=verifier_verdict,
                decided_by=decided_by,
                decision=decision,
            )
            target_state_root = _am.legacy_context(repo_root).logical_roots["state"]
            wt_meta_ctx = type(
                "_CoordWorktreeMetaCtx",
                (),
                {
                    "logical_roots": {
                        "records": str(wt_records_root),
                        "state": str(target_state_root),
                    },
                    "repo_root": repo_root.resolve(),
                },
            )()
            wt_dest, _norm = _ss.apply_status_change(
                wt_rec,
                "executed",
                repo_root,
                ns,
                extra_events=extra_events,
                project_context=wt_meta_ctx,
            )
            from agent_workflows import selectors as _fin_sel_wt

            _fin_sel_wt.drop_scan()
            if evidence.get("transition") == "orchestrator-rollup":
                moved_text = wt_dest.read_text(encoding="utf-8")
                updated_text = _insert_rollup_checklist_statement(moved_text)
                if updated_text != moved_text:
                    wt_dest.write_text(updated_text, encoding="utf-8")
            dest_rel = wt_dest.resolve().relative_to(coord.path.resolve()).as_posix()
            # Record the moved bytes so rollback can distinguish our write from a concurrent one, and
            # so the post-reconciliation checks read the same content the commit carries.
            try:
                journal["moved_bytes"] = wt_dest.read_text(encoding="utf-8")
            except OSError:
                journal["moved_bytes"] = None
            journal["dest_path"] = dest_rel
            journal["worktree_branch"] = coord.branch
            _write_finalize_journal(repo_root, journal)
            _fault("after_move")

            # Stage only paths that still EXIST: `git mv` already staged the rename and removed the
            # old path from disk, and `git add` on a vanished path exits 128 ("pathspec did not match
            # any files"), which would abort the whole transaction. The rename is already in this
            # worktree's index, so the commit carries BOTH halves of the move.
            wt_meta_rel = (
                _companion_meta_log_rel(coord.path, wt_dest.parent.parent, plan_id)
                or meta_rel
            )
            owned_paths = [tx_plan_rel, dest_rel] + (
                [wt_meta_rel] if wt_meta_rel else []
            )
            stage = list(owned_paths)
            add_paths = [p for p in owned_paths if (coord.path / p).exists()]
            if add_paths:
                rc, _out, err = _git(coord.path, ["add", "--", *add_paths])
                if rc != 0:
                    raise RuntimeError(
                        f"git add failed in the coordinator worktree ({err.strip()})"
                    )
            journal["phase"] = PHASE_READY_TO_COMMIT
            journal["staged"] = stage
            journal["owned_paths"] = owned_paths
            _write_finalize_journal(repo_root, journal)
            _fault("before_commit")

            # The REAL commit, hooks and all, in a tree nothing else writes to. `pre-commit` stashes
            # and restores HERE, so a peer's in-flight write in the shared tree cannot be clobbered by
            # us. NO pathspec: this worktree's index holds exactly our own rename.
            rc, out, err = _gch.call_git_with_env(
                _git, coord.path, ["commit", "-m", commit_msg], _fin_ident.env
            )
            if rc != 0:
                combined = f"{out}\n{err}".strip()
                raise _CommitRefused(
                    f"the lifecycle commit was rejected in the coordinator worktree (hooks ran): "
                    f"{combined}"
                )
            rc, sha, err = _git(coord.path, ["rev-parse", "HEAD"])
            if rc != 0:
                raise RuntimeError(f"cannot resolve the worktree commit: {err.strip()}")
            landed = sha.strip()
            journal["worktree_commit"] = landed
            _write_finalize_journal(repo_root, journal)

            # Release THIS TRANSACTION'S OWN uncommitted edit to the plan file, and nothing else, so
            # the fast-forward is not blocked by the very bytes it is landing. Provably lossless (the
            # bytes are verified to be our own mirror input AND to be carried by the landed commit) and
            # a no-op in every other case, including a peer's edit, which must keep refusing below.
            released = _release_own_plan_edit_before_landing(
                tx_git_root,
                tx_plan_rel,
                landed=landed,
                dest_rel=dest_rel,
                mirrored_bytes=original_bytes,
                committed_bytes=journal.get("moved_bytes"),
            )
            if released:
                evidence.setdefault("reconciliation_prep", []).append(released)
                try:
                    journal["origin_written_bytes"] = (
                        tx_git_root / tx_plan_rel
                    ).read_text(encoding="utf-8")
                except OSError:
                    journal["origin_written_bytes"] = None
                _write_finalize_journal(repo_root, journal)

            # --- LAND IT: the ff-only merge is the SINGLE step that advances the branch AND updates
            # the shared working tree. Never `update-ref` first (that makes this a reporting-success
            # no-op and hides the peer-protecting refusal), and never force a refusal.
            landing = land_worktree_commit(tx_git_root, landed, expected_base=pre_head)
    except _InjectedFault as exc:
        return _rollback_and_return(f"fault-injected finalize failure ({exc})")
    except _CommitRefused as exc:
        # A hook rejection. Nothing landed and the branch never moved, so the shape the classification
        # below expects is a nonzero rc plus operator-facing text.
        rc, err = 1, str(exc)
    except Exception as exc:
        return _rollback_and_return(f"finalize mutation failed ({exc})")
    else:
        assert landing is not None
        if landing.status == RECONCILED_OK:
            rc, err = 0, ""
        else:
            # REFUSED or RACED. In this ordering the ff-only merge IS the branch advance, so the
            # lifecycle commit is NOT reachable from the branch and nothing is committed as far as the
            # branch is concerned: rolling back is correct and loses nothing, because the coordinator
            # worktree's commit was deliberately abandoned with its branch.
            ref_name = _clock.abandoned_ref_name(landed)
            rc_v, _, _ = _git(tx_git_root, ["rev-parse", "--verify", ref_name])
            if rc_v == 0:
                recovery_text = (
                    f"Abandoned coordinator commit {landed[:12]} retained at {ref_name} "
                    f"(inspect: git show {ref_name} ; apply: git cherry-pick {ref_name})."
                )
                evidence["abandoned_commit"] = landed
                evidence["retained_ref"] = ref_name
                evidence["recovery_commands"] = {
                    "show": f"git show {ref_name}",
                    "cherry_pick": f"git cherry-pick {ref_name}",
                }
            else:
                recovery_text = (
                    f"Coordinator commit {landed[:12]} was NOT retained under a ref; "
                    "git fsck is the only recovery route."
                )
                evidence["abandoned_commit"] = landed
                evidence["retained_ref"] = None
                evidence["recovery_route"] = "fsck-only"

            rc, err = 1, f"{landing.detail} {recovery_text}"
            evidence["reconciliation"] = {
                "status": landing.status,
                "returncode": landing.returncode,
                "paths": list(landing.paths),
                "detail": landing.detail,
                "retained_ref": ref_name if rc_v == 0 else None,
                "recovery_text": recovery_text,
            }
            if landing.status == RECONCILED_REFUSED:
                journal["shared_tree_untouched"] = True
                _write_finalize_journal(repo_root, journal)

    dest_path = tx_git_root / journal["dest_path"]

    # --- CLASSIFY the commit boundary by OBSERVED repository state (E-03). ---
    lifecycle_commit = _lifecycle_commit_exists(tx_git_root, pre_head, plan_id)
    rc_head, cur_head, _e = _git(tx_git_root, ["rev-parse", "HEAD"])
    cur_head = cur_head.strip() if rc_head == 0 else pre_head
    if lifecycle_commit is None:
        if cur_head == pre_head:
            # No lifecycle commit: pure pre-commit failure -> rollback.
            # Diagnose a FOREIGN cause (a concurrent writer inside pre-commit's stash window) so the
            # recorded reason does not imply this plan or its Set was at fault. Still fails closed.
            foreign = classify_commit_refusal(tx_git_root, err, stage)
            base = f"lifecycle commit did not happen (git rc={rc}: {err.strip()})"
            untouched = landing is not None and landing.status == RECONCILED_REFUSED
            return _rollback_and_return(
                f"{base}\nDIAGNOSIS: {foreign}" if foreign else base,
                EXIT_CANNOT_RUN,
                shared_tree_untouched=untouched,
            )
        # HEAD moved but not via our marker: ambiguous -> unknown-outcome (fail closed).
        journal["phase"] = PHASE_UNKNOWN_OUTCOME
        journal["observed_head"] = cur_head
        _write_finalize_journal(repo_root, journal)
        return FinalizeResult(
            EXIT_CANNOT_RUN,
            None,
            f"unknown-outcome: HEAD moved to {cur_head[:12]} but not via this finalize's lifecycle "
            f"commit ({err.strip()}); journal retained at {finalize_journal_path(repo_root, plan_id)}.",
            evidence,
        )

    # The lifecycle commit exists -> committed-incomplete until post-transition passes.
    journal["phase"] = PHASE_COMMITTED_INCOMPLETE
    journal["lifecycle_commit"] = lifecycle_commit
    _write_finalize_journal(repo_root, journal)

    # NO PLANS-INDEX REFRESH HERE (plan `85bek-qan38`). Finalize used to regenerate static index manifests
    # at this point and fail the transaction when they did not converge. Spec `45xew-rij49` 4.5 replaces the
    # INDEX files with the SQLite metadata cache, and AC-26 makes finalize rely on that cache's
    # freshness rule instead, so a landed lifecycle commit goes straight to post-transition lint.
    return _complete_after_commit(
        repo_root, dest_path, plan_id, lifecycle_commit, actor, evidence
    )


def _complete_after_commit(
    repo_root: Path,
    dest_path: Path,
    plan_id: str,
    commit_hash: str,
    actor: str,
    evidence: Dict[str, Any],
) -> FinalizeResult:
    """Run post-transition lint on the committed plan; mark COMPLETE on pass, else committed-incomplete."""
    from agent_workflows import ipd_lint as _lint

    try:
        post = _lint.lint_file(dest_path, checkpoint="post-transition")
        evidence["post_transition"] = {
            "disposition": post.disposition,
            "diagnostics": [f"{d.code} {d.message}" for d in post.diagnostics],
        }
        post_ok = post.passing
    except Exception as exc:
        evidence["post_transition"] = {"error": str(exc)}
        post_ok = False

    if not post_ok:
        # committed-incomplete: do NOT amend/reset/re-commit; report the same-command resume.
        return FinalizeResult(
            EXIT_FINDINGS,
            commit_hash,
            f"finalize is COMMITTED-INCOMPLETE for {plan_id}: the lifecycle commit {commit_hash[:12]} "
            "exists but post-transition validation failed. Re-run the SAME command "
            f"`aw ipd finalize {plan_id} --actor <a> --message <m> --apply` to resume (no second "
            "commit); if it still fails, open a corrective follow-up IPD citing it.",
            evidence,
            tuple(evidence.get("post_transition", {}).get("diagnostics", ())),
        )

    # COMPLETE: post-transition passed. Finalize the journal + consume the receipt.
    journal = read_finalize_journal(repo_root, plan_id)
    if journal is not None:
        journal["phase"] = PHASE_COMPLETE
        _write_finalize_journal(repo_root, journal)
    _clear_finalize_journal(repo_root, plan_id)
    # Consume the begin receipt (the transaction is cleanly complete).
    try:
        receipt_path_for(repo_root, plan_id).unlink()
    except OSError:
        pass

    return FinalizeResult(
        EXIT_OK,
        commit_hash,
        f"finalized {plan_id} -> executed at {commit_hash[:12]} (actor {actor})."
        + _disregarded_unowned_note(evidence),
        evidence,
    )


def _disregarded_unowned_note(evidence: Dict[str, Any]) -> str:
    """Render the E-03 disregarded-unowned paths for a human message (empty when there are none).

    Surfaces what the ownership filter set aside so it is visible in the terminal output, not only
    in the recorded scope audit. Says DISREGARDED, not "in scope": these paths were neither
    justified nor attributed to this execution.

    Like the precheck's twin message, it states only what the code can substantiate: that the path is
    outside the declared ``Scope-Paths`` and could not be attributed to this execution. It names no
    sha and blames no actor, because nothing available identifies who committed a path. The word
    "uncommitted" was dropped when scopeattr `70fuq-nos46` made the COMMITTED half filterable too.
    """
    paths = list(
        (evidence.get("scope_audit", {}) or {}).get("disregarded_unowned_paths", [])
        or []
    )
    if not paths:
        return ""
    return (
        " Disregarded "
        + str(len(paths))
        + " path(s) not owned by this execution (left untouched, recorded in the scope "
        "audit): " + ", ".join(paths) + "."
    )


def _resume_post_commit(
    repo_root: Path, journal: Dict[str, Any], plan_id: str, evidence: Dict[str, Any]
) -> FinalizeResult:
    """Resume a COMMITTED-INCOMPLETE transaction by the SAME command: verify + re-run post-transition.

    Performs NO second lifecycle mutation/commit. Verifies the recorded commit still exists, then
    reruns only post-transition validation on the executed plan; marks complete on pass.
    """
    commit_hash = journal.get("lifecycle_commit")
    dest_rel = journal.get("dest_path")
    if not commit_hash or not dest_rel:
        journal["phase"] = PHASE_UNKNOWN_OUTCOME
        _write_finalize_journal(repo_root, journal)
        return FinalizeResult(
            EXIT_CANNOT_RUN,
            None,
            f"committed-incomplete journal for {plan_id} is missing commit/dest evidence; "
            "unknown-outcome (fail closed).",
            evidence,
        )
    plan_root = (
        Path(journal["plan_git_root"]) if journal.get("plan_git_root") else repo_root
    )
    plan_git_mode = str(journal.get("plan_git_mode") or "in-tree")
    if plan_git_mode not in ("companion-lane-staged", "external-unversioned"):
        # Verify the recorded lifecycle commit still exists in history.
        rc, _out, _err = _git(
            plan_root, ["cat-file", "-e", f"{commit_hash}^{{commit}}"]
        )
        if rc != 0:
            journal["phase"] = PHASE_UNKNOWN_OUTCOME
            _write_finalize_journal(repo_root, journal)
            return FinalizeResult(
                EXIT_CANNOT_RUN,
                None,
                f"recorded lifecycle commit {commit_hash[:12]} for {plan_id} not found; unknown-outcome.",
                evidence,
            )
    dest_path = plan_root / dest_rel
    if not dest_path.is_file():
        journal["phase"] = PHASE_UNKNOWN_OUTCOME
        _write_finalize_journal(repo_root, journal)
        return FinalizeResult(
            EXIT_CANNOT_RUN,
            None,
            f"executed plan {dest_rel} not found on resume; unknown-outcome.",
            evidence,
        )
    return _complete_after_commit(
        repo_root,
        dest_path,
        plan_id,
        commit_hash,
        journal.get("actor", "unknown"),
        evidence,
    )


def _plans_dir_of(repo_root: Path, plan_path: Path) -> Path:
    """The plans root (parent of the disposition dir) for ``plan_path``."""
    return plan_path.parent.parent


# --------------------------------------------------------------------------------------
# CLI entry (`aw ipd begin`)
# --------------------------------------------------------------------------------------


def run_begin(args) -> int:
    """Entry point for `aw ipd begin <plan> --actor <agent/model>`. Returns 0/1/2."""
    from agent_workflows import selectors

    with selectors.scan_once():
        return _run_begin_impl(args)


def _run_begin_impl(args) -> int:
    from agent_workflows import selectors
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Diagnostic as OutDiag,
        select_output,
    )

    # wtiso-03 E-05: a managed WORKER may not create lifecycle authority. Checked FIRST, before any
    # selector resolution / gate / receipt write, so the refusal has no side effect at all. The
    # driver's own in-process `driver_begin` runs in the COORDINATOR role and is unaffected.
    if worker_role_active(os.environ):
        return _refuse_worker_role_verb("begin")

    ctx = select_output(args)

    selector = getattr(args, "plan", None)
    actor = getattr(args, "actor", None)
    repo_root = _repo_root(Path(getattr(args, "dir", None) or "."))
    now = getattr(args, "_now", None) or _utc_now()

    def _emit(exit_code: int, status: str, summary: str, diags=None, data=None) -> int:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="ipd begin",
                status=status,
                exit_code=exit_code,
                summary=summary,
                diagnostics=list(diags or []),
                data=data or {},
            )
            return get_renderer(ctx).emit(res, ctx)
        prefix = {EXIT_OK: "", EXIT_FINDINGS: "findings: ", EXIT_CANNOT_RUN: "error: "}[
            exit_code
        ]
        print(f"{prefix}{summary}")
        for d in diags or []:
            print(f"  {d.rule} {d.detail}")
        return exit_code

    # lanetruth-02 (38pot-jir54): the DRIVER, not this process, knows whether the turn it is gating will
    # execute in a fresh isolated worktree or in this very tree, so the caller must be able to declare
    # it. The transport is the `AW_ISOLATED_BASELINE` env var rather than a new CLI flag: OQ-02
    # resolved that `--dir` must keep meaning "the repo root" (the receipt stays under the main repo's
    # state root), and this plan's scope fence excludes `agent_workflows/cli.py`, where a new flag
    # would have to be declared. Absent or any value other than "1" means today's behavior, so an
    # operator's plain `aw ipd begin` is unaffected and the gate stays fail-closed by default.
    isolated_baseline = os.environ.get("AW_ISOLATED_BASELINE") == "1"

    # Resolve the plan selector (must resolve to exactly one plan).
    if not selector:
        return _emit(
            EXIT_CANNOT_RUN, "cannot-run", "aw ipd begin requires a <plan> selector."
        )
    resolution = selectors.resolve(repo_root, "plans", selector)
    if not resolution.paths:
        return _emit(
            EXIT_CANNOT_RUN,
            "cannot-run",
            f"no plan matched selector {selector!r}.",
        )
    if len(resolution.paths) > 1:
        cand = ", ".join(p.name for p in resolution.paths)
        return _emit(
            EXIT_CANNOT_RUN,
            "cannot-run",
            f"selector {selector!r} is ambiguous ({resolution.kind}); matched: {cand}.",
        )
    plan_path = resolution.paths[0]
    plan_rel = _repo_relative(repo_root, plan_path)
    if not _plan_storage_context(repo_root, plan_path).owned:
        return _emit(
            EXIT_CANNOT_RUN,
            "cannot-run",
            f"plan {plan_rel!r} is not inside repo root; run the verb from the checkout that owns the plan.",
        )

    # lifegate 60ton-hiy38 E-03: emit the D1 advisory nudge when running in main while a lane exists.
    # This is advisory ONLY, never a refusal, and never alters the exit code.
    if not (ctx.is_agent or ctx.is_json):
        maybe_emit_lane_nudge(
            repo_root, _extract_plan_id(plan_path, repo_root=repo_root)
        )

    result = begin(
        repo_root,
        plan_path,
        actor or "",
        timestamp=now,
        isolated_baseline=isolated_baseline,
        run_id=getattr(args, "run_id", None),
        take_over=getattr(args, "take_over", None),
    )

    if result.exit_code == EXIT_OK and result.receipt is not None:
        receipt = result.receipt
        rcpt_path = result.receipt_path or receipt_path_for(
            repo_root, receipt["plan_id"]
        )
        advisory_diags = [
            OutDiag(
                location=plan_rel,
                rule="check.citation-unresolved",
                detail=adv,
                severity="info",
            )
            for adv in result.citation_advisories
        ]
        return _emit(
            EXIT_OK,
            "clean",
            result.message,
            diags=advisory_diags,
            data={
                "receipt_path": repo_relative_posix(
                    rcpt_path, checkout_control_root(repo_root).parent
                ),
                "plan_id": receipt["plan_id"],
                "base_head": receipt["base_head"],
                "requirement_digest": receipt["requirement_digest"],
                "citation_advisories": list(result.citation_advisories),
            },
        )
    if result.exit_code == EXIT_FINDINGS:
        diags = [
            OutDiag(
                location=str(plan_path), rule="IPD-BEGIN", detail=f, severity="error"
            )
            for f in result.findings
        ]
        return _emit(EXIT_FINDINGS, "findings", result.message, diags=diags)
    return _emit(EXIT_CANNOT_RUN, "cannot-run", result.message)


def _utc_now() -> str:
    """An ISO-8601 UTC timestamp (deterministic format; value depends on the clock)."""
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --------------------------------------------------------------------------------------
# CLI entry (`aw ipd finalize`)
# --------------------------------------------------------------------------------------


def _parse_scope_reason_flags(values: Optional[List[str]]) -> Dict[str, str]:
    """Parse repeatable ``--scope-reason <path>=<why>`` flags into {path: why}."""
    out: Dict[str, str] = {}
    for raw in values or []:
        if "=" not in raw:
            continue
        path, why = raw.split("=", 1)
        path = path.strip()
        why = why.strip()
        if path and why:
            out[path] = why
    return out


def _parse_scope_ack_flags(values: Optional[List[str]]) -> Dict[str, str]:
    """Parse repeatable ``--scope-ack <path>[=<note>]`` flags into {path: note-or-'acknowledged'}."""
    out: Dict[str, str] = {}
    for raw in values or []:
        if "=" in raw:
            path, note = raw.split("=", 1)
            path = path.strip()
            note = note.strip() or "acknowledged"
        else:
            path = raw.strip()
            note = "acknowledged"
        if path:
            out[path] = note
    return out


def _tty_scope_prompt(
    out_of_scope: List[str], in_scope_unmodified: List[str]
) -> Dict[str, Any]:
    """ONE batched TTY prompt collecting all reasons (out-of-scope) + acks (in-scope-unmodified)."""
    reasons: Dict[str, str] = {}
    acks: Dict[str, str] = {}
    if out_of_scope:
        print(
            "Scope reconciliation - these paths were changed but are OUTSIDE the reviewed "
            "Scope-Paths. Give a short reason for each (empty = refuse):"
        )
        for p in out_of_scope:
            try:
                why = input(f"  reason for {p}: ").strip()
            except EOFError:
                why = ""
            if why:
                reasons[p] = why
    if in_scope_unmodified:
        print(
            "These paths were DECLARED in Scope-Paths but NOT modified. Acknowledge each "
            "(e.g. 'not-needed'; blank = 'acknowledged'):"
        )
        for p in in_scope_unmodified:
            try:
                note = input(f"  acknowledge {p}: ").strip()
            except EOFError:
                note = ""
            acks[p] = note or "acknowledged"
    return {"reasons": reasons, "acks": acks}


def run_finalize(args) -> int:
    """Entry point for `aw ipd finalize <plan> --actor --message [--apply]`. Returns 0/1/2."""
    from agent_workflows import selectors

    with selectors.scan_once():
        return _run_finalize_impl(args)


def _run_finalize_impl(args) -> int:
    from agent_workflows import selectors
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Diagnostic as OutDiag,
        select_output,
    )

    # wtiso-03 E-05: see `run_begin`. Checked FIRST so a worker-role finalize performs NO transition,
    # commit, or plan move. The driver's own `driver_finalize` runs in the coordinator role.
    if worker_role_active(os.environ):
        return _refuse_worker_role_verb("finalize")

    ctx = select_output(args)
    selector = getattr(args, "plan", None)
    actor = getattr(args, "actor", None)
    message = getattr(args, "message", None)
    apply = bool(getattr(args, "apply", False))
    repo_root = _repo_root(Path(getattr(args, "dir", None) or "."))

    def _emit(exit_code: int, status: str, summary: str, diags=None, data=None) -> int:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="ipd finalize",
                status=status,
                exit_code=exit_code,
                summary=summary,
                diagnostics=list(diags or []),
                data=data or {},
            )
            return get_renderer(ctx).emit(res, ctx)
        prefix = {EXIT_OK: "", EXIT_FINDINGS: "refused: ", EXIT_CANNOT_RUN: "error: "}[
            exit_code
        ]
        print(f"{prefix}{summary}")
        for d in diags or []:
            print(f"  {d.rule} {d.detail}")
        return exit_code

    if not selector:
        return _emit(
            EXIT_CANNOT_RUN, "cannot-run", "aw ipd finalize requires a <plan> selector."
        )
    resolution = selectors.resolve(repo_root, "plans", selector)
    if not resolution.paths:
        return _emit(
            EXIT_CANNOT_RUN, "cannot-run", f"no plan matched selector {selector!r}."
        )
    if len(resolution.paths) > 1:
        cand = ", ".join(p.name for p in resolution.paths)
        return _emit(
            EXIT_CANNOT_RUN,
            "cannot-run",
            f"selector {selector!r} is ambiguous ({resolution.kind}); matched: {cand}.",
        )
    plan_path = _resolve_staged_companion_lane_plan(repo_root, resolution.paths[0])
    plan_rel = _repo_relative(repo_root, plan_path)
    if not _plan_storage_context(repo_root, plan_path).owned:
        return _emit(
            EXIT_CANNOT_RUN,
            "cannot-run",
            f"plan {plan_rel!r} is not inside repo root; run the verb from the checkout that owns the plan.",
        )

    # lifegate 60ton-hiy38 E-03: emit the D1 advisory nudge when running in main while a lane exists.
    # This is advisory ONLY, never a refusal, and never alters the exit code.
    if not (ctx.is_agent or ctx.is_json):
        maybe_emit_lane_nudge(
            repo_root, _extract_plan_id(plan_path, repo_root=repo_root)
        )

    # Order 05: collect the non-interactive reconciliation answers from repeatable flags.
    scope_reasons = _parse_scope_reason_flags(getattr(args, "scope_reason", None))
    scope_acks = _parse_scope_ack_flags(getattr(args, "scope_ack", None))
    # Interactive ONLY on a real TTY in the human (non-agent/json) output mode.
    #
    # ttywedge Order 01 (93vic-moj70): stdin.isatty() ALONE is not consent. A driver spawns this command
    # with stdout/stderr piped but stdin INHERITED, so the child sees the operator's terminal, decides
    # it may prompt, and blocks on input() forever for an answer nobody can type, because the prompt
    # itself went into a pipe. That wedged a real finalize for 1h49m holding its run lock, leaving the
    # plan `approved` in pending/ while the run reported `complete`. Hence two extra conditions:
    #   - stdout must ALSO be a TTY: if the prompt is not readable by a human, do not ask.
    #   - an explicit AW_NONINTERACTIVE/CI signal forces non-interactive regardless of the streams.
    # These only ADD conditions, so a genuine human terminal session still prompts exactly as before.
    # Non-interactive here is fail-CLOSED: finalize returns the scope-reconciliation refusal naming the
    # required --scope-reason/--scope-ack flags, which is recoverable, instead of hanging, which is not.
    from agent_workflows import term as _term

    interactive = not (ctx.is_agent or ctx.is_json) and _term.is_interactive()
    prompt = _tty_scope_prompt if interactive else None

    _vv = getattr(args, "verifier_verdict", None)
    _db = getattr(args, "decided_by", None)
    _dec = getattr(args, "decision", None)
    result = finalize(
        repo_root,
        plan_path,
        actor or "",
        message or "",
        apply=apply,
        auto_close=not bool(getattr(args, "no_auto_close", False)),
        scope_reasons=scope_reasons,
        scope_acks=scope_acks,
        interactive=interactive,
        prompt=prompt,
        plan_selector=selector,
        run_id=getattr(args, "run_id", None),
        take_over=getattr(args, "take_over", None),
        without_receipt=getattr(args, "without_receipt", None),
        base=getattr(args, "base", None),
        policy_allow=getattr(args, "policy_allow", None),
        policy_deny=getattr(args, "policy_deny", None),
        verifier_verdict="not-checked" if _vv is None else _vv,
        decided_by="human" if _db is None else _db,
        decision="verified" if _dec is None else _dec,
    )

    notice = receiptless_notice(result.evidence or {})
    if notice and not (ctx.is_agent or ctx.is_json):
        print(notice, file=sys.stderr)

    if result.exit_code == EXIT_OK:
        diags = [
            OutDiag(
                location=str(plan_path),
                rule="IPD-FINALIZE",
                detail=f,
                severity="warning",
            )
            for f in result.findings
        ]
        if notice:
            diags.append(
                OutDiag(
                    location=str(plan_path),
                    rule="IPD-FINALIZE-NO-RECEIPT",
                    detail=notice,
                    severity="warning",
                )
            )
        rc = _emit(
            EXIT_OK,
            "clean",
            result.message,
            diags=diags,
            data={"commit": result.commit, "evidence": result.evidence},
        )
        if not (ctx.is_agent or ctx.is_json):
            for ac_line in format_autoclose_lines(
                (result.evidence or {}).get("autoclose")
            ):
                print(ac_line)
        return rc
    if result.exit_code == EXIT_FINDINGS:
        diags = [
            OutDiag(
                location=str(plan_path), rule="IPD-FINALIZE", detail=f, severity="error"
            )
            for f in result.findings
        ]
        return _emit(EXIT_FINDINGS, "findings", result.message, diags=diags)
    return _emit(EXIT_CANNOT_RUN, "cannot-run", result.message)
