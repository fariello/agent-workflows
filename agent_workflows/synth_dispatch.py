"""Headless dispatch runner, detached worktree isolation, identity observation, retries, and recovery for aw synth.

Implements specification ``37jip-mej96`` dispatch execution, worktree and outbox isolation,
argv-only launch safety, OpenCode permission confinement, host identity observation, split
timing and cost reporting, failure classification with bounded backoff retries, ``SIGINT``
handling, and ``unknown-outcome`` recovery (``R-08``, ``R-26``, ``R-27``, ``R-29``, ``R-29a``,
``R-37``, ``R-71``, ``R-80``, ``R-81``, ``R-83``, ``R-84``, ``R-86a``, ``R-89``).

Reuses existing ``agent_workflows`` seams exclusively:
- ``worktree_lease.worktrees_root`` and ``_process_start_token``;
- ``lane_containment.LANE_PERMISSION_POLICY``, ``OPENCODE_RUNTIME_CONFIG_ENV``,
  ``build_permission_policy_env``, ``LANE_SUBMISSION_SUBDIR``, and ``MAX_TURN_TIMEOUT``;
- ``runner_shared.StallWatchdog`` and ``terminate_process``;
- ``stall_progress.ProgressPoller``, ``SubagentProgressObserver``, and
  ``AgyTranscriptProgressObserver``;
- ``runners.oc.observe_host_model``, ``extract_session_id``, ``_SIGINT_GRACE_SECONDS``,
  and ``_SIGTERM_GRACE_SECONDS``;
- ``runners.agy._SIGINT_GRACE_SECONDS`` and ``_SIGTERM_GRACE_SECONDS``;
- ``platform_lock.pid_alive``;
- ``render_stream.scan_last_host_error``;
- ``run_viewer.extract_log_metrics``;
- ``synth_state`` event log, state.json queue, cancel request, leak scan, and companion mirror;
- ``synth_templates`` prompt and absolute-path guards;
- ``synth_outcome.validate_outcome_file``.
"""

from __future__ import annotations

import concurrent.futures
import contextlib
import copy
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import (
    Any,
    Callable,
    Collection,
    Dict,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
    Union,
)

from agent_workflows import lane_containment as _lane_containment
from agent_workflows import platform_lock as _platform_lock
from agent_workflows import render_stream as _render_stream
from agent_workflows import run_viewer as _run_viewer
from agent_workflows import runner_shared as _runner_shared
from agent_workflows import stall_progress as _stall_progress
from agent_workflows import synth_config as _synth_config
from agent_workflows import synth_outcome as _synth_outcome
from agent_workflows import synth_state as _synth_state
from agent_workflows import synth_templates as _synth_templates
from agent_workflows import worktree_lease as _worktree_lease
from agent_workflows.runners import agy as _agy_runner
from agent_workflows.runners import oc as _oc_runner

# ==================================================================================================
# Constants & closed vocabularies (37jip-mej96 R-29a, R-71, R-80, R-81, R-83, R-84, R-86a, R-89)
# ==================================================================================================

SYNTH_SCHEMA_VERSION = 1

OUTBOX_SUBDIR: str = _lane_containment.LANE_SUBMISSION_SUBDIR
SYNTH_INPUTS_SUBDIR: str = _synth_templates.SYNTH_INPUTS_SUBDIR
AGY_MAX_PROMPT_BYTES: int = _synth_templates.AGY_MAX_PROMPT_BYTES

DEFAULT_STALL_TIMEOUT: float = 1800.0
DEFAULT_GENERATE_SYNTHESIZE_TIMEOUT: float = 90.0 * 60.0
DEFAULT_OTHER_DISPATCH_TIMEOUT: float = 45.0 * 60.0
MAX_DISPATCH_TIMEOUT: float = float(_lane_containment.MAX_TURN_TIMEOUT)

GENERATE_SYNTHESIZE_STAGES: frozenset[str] = frozenset(
    {
        "generate-spec",
        "generate-research",
        "synthesize-spec",
        "synthesize-research",
    }
)

ISOLATION_ENFORCED = "enforced"
ISOLATION_INSTRUCTION_ONLY = "instruction-only"
ISOLATION_LABELS: frozenset[str] = frozenset(
    {ISOLATION_ENFORCED, ISOLATION_INSTRUCTION_ONLY}
)

IDENTITY_CLASSES: frozenset[str] = frozenset(
    {"confirmed", "echoed", "unobservable", "mismatch"}
)

FAILURE_CLASSES: Tuple[str, ...] = (
    "spawn-failure",
    "nonzero-exit",
    "timeout",
    "stall",
    "truncated",
    "malformed",
    "provenance-invalid",
    "host-auth",
    "host-rate-limit",
    "identity-mismatch",
    "leak-detected",
)
FAILURE_CLASS_SET: frozenset[str] = frozenset(FAILURE_CLASSES)

NON_RETRYABLE_FAILURE_CLASSES: frozenset[str] = frozenset(
    {"host-auth", "identity-mismatch", "leak-detected"}
)

RETRY_BACKOFF_SCHEDULE: Tuple[float, ...] = (30.0, 120.0, 300.0)
HOST_RATE_LIMIT_MIN_BACKOFF: float = 300.0

HOST_AUTH_SUBSTRINGS: Tuple[str, ...] = (
    "401",
    "403",
    "unauthorized",
    "authentication",
    "invalid api key",
)

HOST_RATE_LIMIT_SUBSTRINGS: Tuple[str, ...] = (
    "429",
    "rate limit",
    "too many requests",
    "quota",
    "overloaded",
)

CONCURRENCY_MIN = 1
CONCURRENCY_MAX = 8

DEFAULT_OC_FIXED_MESSAGE = (
    "Follow the instructions in the attached prompt file strictly and write all "
    "outputs only inside the designated outbox directory."
)

_SAFE_TOKEN_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
_SAFE_COMMIT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/@~^-]{0,127}$")
_SYNTH_DATA_BLOCK_RE = re.compile(
    r"<<<SYNTH-DATA-([0-9a-f]{16})\r?\n(.*?)\r?\nSYNTH-DATA-\1>>>(?:>)?",
    re.DOTALL,
)
_FRONTMATTER_DOC_RE = re.compile(
    r"(?:^|\n)---\r?\n(?:id|status|title|type)\s*:\s*[^\n]+\r?\n",
    re.IGNORECASE,
)
_WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")

# Type aliases for injectable seams
ProcessLauncher = Callable[..., subprocess.Popen[Any]]
ClockFn = Callable[[], float]
SleepFn = Callable[[float], None]
HostSessionProbe = Callable[[str, Optional[str]], str]
PidAliveFn = Callable[[int], Optional[bool]]
StartTokenFn = Callable[[int], Optional[str]]
PostOutcomeValidator = Callable[
    ["_synth_outcome.ValidatedOutcome", "DispatchRequest", Path], None
]


# ==================================================================================================
# Error class
# ==================================================================================================


class SynthDispatchError(_synth_config.SynthConfigError):
    """Fail-closed refusal for synth dispatch, isolation, identity, or recovery errors."""


# ==================================================================================================
# Data records
# ==================================================================================================


@dataclass(frozen=True)
class StagedInputs:
    """Paths and pre-dispatch manifest digest for one dispatch's staged inputs and outbox."""

    dispatch_id: str
    run_inputs_dir: Path
    worktree_inputs_dir: Path
    worktree_outbox_dir: Path
    worktree_inputs_rel: str
    worktree_outbox_rel: str
    manifest_sha256: str
    file_digests: Dict[str, str]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "dispatch_id": self.dispatch_id,
            "worktree_inputs_rel": self.worktree_inputs_rel,
            "worktree_outbox_rel": self.worktree_outbox_rel,
            "manifest_sha256": self.manifest_sha256,
            "file_digests": dict(self.file_digests),
        }


@dataclass(frozen=True)
class BuiltLaunch:
    """Shell-free argv, confined environment, and isolation label for one ACE dispatch."""

    runner: str
    argv: Tuple[str, ...]
    sanitized_argv: Tuple[str, ...]
    env: Dict[str, str]
    isolation: str
    prompt_rel_path: str
    prompt_sha256: str
    permission_policy_source: Optional[str] = None
    permission_policy_note: Optional[str] = None

    def to_request_dict(
        self,
        *,
        profile: Optional[str],
        model: str,
        variant: Optional[str],
        agent: Optional[str],
    ) -> Dict[str, Any]:
        return {
            "profile": profile,
            "runner": self.runner,
            "model": model,
            "variant": variant,
            "agent": agent,
            "isolation": self.isolation,
            "prompt_rel_path": self.prompt_rel_path,
            "prompt_sha256": self.prompt_sha256,
            "permission_policy_source": self.permission_policy_source,
        }


@dataclass(frozen=True)
class IdentityObservation:
    """Observed host model identity and R-71 classification."""

    identity_class: str  # confirmed | echoed | unobservable | mismatch
    observed: Optional[Dict[str, Any]]
    session_id: Optional[str] = None
    reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "identity_class": self.identity_class,
            "observed": copy.deepcopy(self.observed),
            "reason": self.reason,
        }


@dataclass(frozen=True)
class DispatchRequest:
    """Complete immutable specification of one participant stage dispatch."""

    run_id: str
    dispatch_id: str
    stage: str
    participant: str
    runner: str  # "oc" | "agy"
    model: str
    source_commit: str
    input_digest: str
    prompt_text: str
    input_files: Mapping[str, Union[str, bytes]] = field(default_factory=dict)
    profile: Optional[str] = None
    variant: Optional[str] = None
    agent: Optional[str] = None
    prompt_filename: str = "prompt.md"
    open_material_finding_ids: Optional[Sequence[str]] = None
    id6: Optional[str] = None
    position: Optional[int] = None
    fixed_message: str = DEFAULT_OC_FIXED_MESSAGE
    retry_budget: int = 2
    stall_timeout: float = DEFAULT_STALL_TIMEOUT
    dispatch_timeout: Optional[float] = None
    remove_worktree_on_finish: bool = True
    validate_outcome: bool = True


@dataclass(frozen=True)
class DispatchResult:
    """Observable outcome of executing one dispatch (including retries)."""

    dispatch_id: str
    stage: str
    participant: str
    status: str  # finished | failed | interrupted | cancelled | capped | unknown-outcome | recovered-output
    attempts: int
    exit_code: Optional[int]
    failure_class: Optional[str]
    identity_class: Optional[str]
    observed: Optional[Dict[str, Any]]
    isolation: str
    queue_wait_s: float
    dispatch_s: float
    validation_s: float
    tokens: Any  # dict[str, int] | "unknown"
    cost: Any  # float | "unknown"
    raw_log_sha256: Optional[str]
    warnings: Tuple[str, ...]
    backoff_sleeps: Tuple[float, ...]
    outcome: Optional[_synth_outcome.ValidatedOutcome] = None
    summary: Dict[str, Any] = field(default_factory=dict)
    run_state: Optional[str] = None
    waiting_reason: Optional[str] = None
    worktree_path: Optional[Path] = None
    outbox_dir: Optional[Path] = None

    @property
    def ok(self) -> bool:
        return (
            self.status in ("finished", "recovered-output")
            and self.failure_class is None
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "dispatch_id": self.dispatch_id,
            "stage": self.stage,
            "participant": self.participant,
            "status": self.status,
            "attempts": self.attempts,
            "exit_code": self.exit_code,
            "failure_class": self.failure_class,
            "identity_class": self.identity_class,
            "observed": copy.deepcopy(self.observed),
            "isolation": self.isolation,
            "queue_wait_s": self.queue_wait_s,
            "dispatch_s": self.dispatch_s,
            "validation_s": self.validation_s,
            "tokens": copy.deepcopy(self.tokens),
            "cost": self.cost,
            "raw_log_sha256": self.raw_log_sha256,
            "warnings": list(self.warnings),
            "backoff_sleeps": list(self.backoff_sleeps),
            "run_state": self.run_state,
            "waiting_reason": self.waiting_reason,
        }


@dataclass(frozen=True)
class DispatchBatchResult:
    """Result of executing a batch of dispatches under bounded concurrency."""

    results: Tuple[DispatchResult, ...]
    exit_code: int  # 0 clean, 1 interrupted/stopped/failed, 2 refusal
    interrupted: bool
    cancelled: bool
    capped: bool
    waiting_reason: Optional[str]
    totals: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "results": [r.to_dict() for r in self.results],
            "exit_code": self.exit_code,
            "interrupted": self.interrupted,
            "cancelled": self.cancelled,
            "capped": self.capped,
            "waiting_reason": self.waiting_reason,
            "totals": copy.deepcopy(self.totals),
        }


@dataclass(frozen=True)
class ReconcileResult:
    """Summary of reconciling interrupted dispatches on resume (R-86, R-86a)."""

    recovered_dispatches: Tuple[str, ...]
    lost_dispatches: Tuple[str, ...]
    unknown_outcome_dispatches: Tuple[str, ...]
    recovered_outcomes: Dict[str, _synth_outcome.ValidatedOutcome] = field(
        default_factory=dict
    )
    run_state: Optional[str] = None
    waiting_reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "recovered_dispatches": list(self.recovered_dispatches),
            "lost_dispatches": list(self.lost_dispatches),
            "unknown_outcome_dispatches": list(self.unknown_outcome_dispatches),
            "run_state": self.run_state,
            "waiting_reason": self.waiting_reason,
        }


@dataclass(frozen=True)
class RecoveredOutcomeResult:
    """Result of adopting a human-supplied recovery file for an unknown-outcome dispatch."""

    dispatch_id: str
    outcome: _synth_outcome.ValidatedOutcome
    outbox_dir: Path
    summary: Dict[str, Any]


class DispatchCounter:
    """Thread-safe shared dispatch counter enforcing R-37 across all attempts and retries."""

    def __init__(self, max_dispatches: int, *, used: int = 0) -> None:
        if (
            isinstance(max_dispatches, bool)
            or not isinstance(max_dispatches, int)
            or max_dispatches < 1
        ):
            raise SynthDispatchError(
                "invalid-dispatch-budget",
                f"max_dispatches must be a positive integer (got {max_dispatches!r})",
                exit_code=2,
            )
        if isinstance(used, bool) or not isinstance(used, int) or used < 0:
            raise SynthDispatchError(
                "invalid-dispatch-budget",
                f"used dispatches must be a non-negative integer (got {used!r})",
                exit_code=2,
            )
        self._lock = threading.Lock()
        self._max = max_dispatches
        self._used = used

    @property
    def max_dispatches(self) -> int:
        return self._max

    @property
    def used(self) -> int:
        with self._lock:
            return self._used

    @property
    def remaining(self) -> int:
        with self._lock:
            return max(0, self._max - self._used)

    def try_consume(self) -> bool:
        """Atomically consume one dispatch slot; return False when at ceiling."""
        with self._lock:
            if self._used >= self._max:
                return False
            self._used += 1
            return True


# ==================================================================================================
# 1. Token validation, isolation labels, and generation input parity (E-01)
# ==================================================================================================


def validate_safe_token(value: str, field_name: str) -> str:
    """Validate that a worktree/dispatch identifier token contains only safe path characters."""
    if not isinstance(value, str) or not value or not _SAFE_TOKEN_RE.match(value):
        raise SynthDispatchError(
            "invalid-identifier",
            f"{field_name} must contain only safe identifier tokens "
            f"(alphanumeric, '-', '_'; got {value!r})",
            exit_code=2,
            detail={"field": field_name, "value": str(value)},
        )
    return value


def _validate_safe_commit(source_commit: str) -> str:
    if (
        not isinstance(source_commit, str)
        or not source_commit.strip()
        or source_commit.startswith("-")
        or not _SAFE_COMMIT_RE.match(source_commit.strip())
    ):
        raise SynthDispatchError(
            "invalid-commit",
            f"source_commit must be a valid git revision token (got {source_commit!r})",
            exit_code=2,
            detail={"source_commit": str(source_commit)},
        )
    return source_commit.strip()


def normalize_runner_name(runner: str) -> str:
    """Normalize runner identifier to closed release-1 values ('oc' or 'agy')."""
    low = str(runner or "").strip().lower()
    if low in ("oc", "opencode"):
        return "oc"
    if low in ("agy", "antigravity"):
        return "agy"
    raise SynthDispatchError(
        "unsupported-runner",
        f"unsupported synth dispatch runner {runner!r}; expected 'oc' or 'agy'",
        exit_code=2,
        detail={"runner": str(runner)},
    )


def isolation_label_for_runner(runner: str) -> str:
    """Return the R-29a/R-80 isolation label for a runner ('enforced' vs 'instruction-only')."""
    norm = normalize_runner_name(runner)
    if norm == "oc":
        return ISOLATION_ENFORCED
    return ISOLATION_INSTRUCTION_ONLY


def format_independence_label(independence: str, isolation: str) -> str:
    """Format a candidate independence label enforcing 37jip-mej96 R-29a.

    Never returns an unqualified ``independent`` label when ``isolation`` is
    ``instruction-only``.
    """
    ind = str(independence or "").strip()
    iso = str(isolation or "").strip().lower()
    if not ind:
        raise SynthDispatchError(
            "invalid-independence-label",
            "independence label must be non-empty",
            exit_code=2,
        )
    if iso not in ISOLATION_LABELS:
        raise SynthDispatchError(
            "invalid-isolation-label",
            f"isolation label must be one of {sorted(ISOLATION_LABELS)} (got {isolation!r})",
            exit_code=2,
        )
    if iso == ISOLATION_INSTRUCTION_ONLY:
        low = ind.lower()
        if "independent" in low and ISOLATION_INSTRUCTION_ONLY not in low:
            return f"{ind} ({ISOLATION_INSTRUCTION_ONLY})"
    return ind


def host_grace_constants(runner: str) -> Tuple[float, float]:
    """Return (sigint_grace, sigterm_grace) from the launching host module."""
    norm = normalize_runner_name(runner)
    if norm == "oc":
        return (
            float(_oc_runner._SIGINT_GRACE_SECONDS),
            float(_oc_runner._SIGTERM_GRACE_SECONDS),
        )
    return (
        float(_agy_runner._SIGINT_GRACE_SECONDS),
        float(_agy_runner._SIGTERM_GRACE_SECONDS),
    )


def resolve_dispatch_timeout(
    stage: str,
    dispatch_timeout: Optional[float] = None,
) -> float:
    """Compute wall-clock dispatch timeout capped at lane_containment.MAX_TURN_TIMEOUT."""
    if dispatch_timeout is None:
        base = (
            DEFAULT_GENERATE_SYNTHESIZE_TIMEOUT
            if stage in GENERATE_SYNTHESIZE_STAGES
            else DEFAULT_OTHER_DISPATCH_TIMEOUT
        )
        return min(base, MAX_DISPATCH_TIMEOUT)
    if isinstance(dispatch_timeout, bool) or not isinstance(
        dispatch_timeout, (int, float)
    ):
        raise SynthDispatchError(
            "invalid-timeout",
            f"dispatch_timeout must be a positive number (got {dispatch_timeout!r})",
            exit_code=2,
        )
    val = float(dispatch_timeout)
    if val <= 0:
        raise SynthDispatchError(
            "invalid-timeout",
            f"dispatch_timeout must be positive (got {dispatch_timeout!r})",
            exit_code=2,
        )
    return min(val, MAX_DISPATCH_TIMEOUT)


def assert_identical_generation_inputs(
    requests: Sequence[DispatchRequest],
    *,
    shared_input_keys: Sequence[str] = (
        "brief.md",
        "obligations.json",
        "packet.json",
        "sources.json",
    ),
) -> None:
    """Verify R-26/R-27: all generation dispatches share identical brief/obligations/packet/commit
    and carry zero peer output files before the generation barrier."""
    # R-27: verify zero peer candidate files are staged into any generation dispatch
    for req in requests:
        for rel_key in req.input_files:
            low = rel_key.lower()
            if "candidate-" in low or "peer" in low or "assessment-" in low:
                raise SynthDispatchError(
                    "peer-output-before-barrier",
                    f"generation dispatch {req.dispatch_id} must not receive peer output "
                    f"{rel_key!r} before the generation barrier (R-27)",
                    exit_code=2,
                )
    if len(requests) <= 1:
        return
    baseline = requests[0]
    for req in requests[1:]:
        if req.source_commit != baseline.source_commit:
            raise SynthDispatchError(
                "generation-input-mismatch",
                f"generation dispatch {req.dispatch_id} commit {req.source_commit!r} differs "
                f"from {baseline.dispatch_id} commit {baseline.source_commit!r} (R-26)",
                exit_code=2,
            )
        if req.input_digest != baseline.input_digest:
            raise SynthDispatchError(
                "generation-input-mismatch",
                f"generation dispatch {req.dispatch_id} input_digest differs from "
                f"{baseline.dispatch_id} (R-26)",
                exit_code=2,
            )
        for key in shared_input_keys:
            b_has = key in baseline.input_files
            r_has = key in req.input_files
            if b_has != r_has:
                raise SynthDispatchError(
                    "generation-input-mismatch",
                    f"generation dispatch {req.dispatch_id} differs on shared input {key!r} (R-26)",
                    exit_code=2,
                )
            if b_has:
                b_val = _to_bytes(baseline.input_files[key])
                r_val = _to_bytes(req.input_files[key])
                if b_val != r_val:
                    raise SynthDispatchError(
                        "generation-input-mismatch",
                        f"generation dispatch {req.dispatch_id} shared input {key!r} is not "
                        f"byte-identical to {baseline.dispatch_id} (R-26)",
                        exit_code=2,
                    )


# ==================================================================================================
# 2. Detached git worktree management and cleanup (E-01.1, E-01.4, R-81)
# ==================================================================================================


def dispatch_worktree_path(
    repo_root: Path,
    *,
    run_id: str,
    label: str,
    stage: str,
) -> Path:
    """Compute and validate the detached worktree path under worktree_lease.worktrees_root."""
    safe_run = validate_safe_token(run_id, "run_id")
    safe_label = validate_safe_token(label, "label")
    safe_stage = validate_safe_token(stage, "stage")
    root = _worktree_lease.worktrees_root(Path(repo_root))
    wt = root / f"synth-{safe_run}-{safe_label}-{safe_stage}"
    resolved_root = root.resolve()
    resolved_wt = wt.resolve()
    try:
        resolved_wt.relative_to(resolved_root)
    except ValueError as exc:
        raise SynthDispatchError(
            "invalid-worktree-path",
            "worktree path resolved outside worktrees root",
            exit_code=2,
        ) from exc
    return wt


def _run_git(
    cwd: Path,
    args: Sequence[str],
    *,
    timeout: float = 120.0,
) -> subprocess.CompletedProcess[str]:
    cmd = ["git", "-C", str(cwd), *args]
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout,
    )


def ensure_dispatch_worktree(
    repo_root: Path,
    *,
    run_id: str,
    label: str,
    stage: str,
    source_commit: str,
) -> Path:
    """Create (or safely reuse across retries) a detached git worktree at source_commit."""
    repo = Path(repo_root)
    commit = _validate_safe_commit(source_commit)
    wt_path = dispatch_worktree_path(repo, run_id=run_id, label=label, stage=stage)

    # Resolve full commit hash so reuse checks compare canonical object IDs
    rev_res = _run_git(repo, ["rev-parse", "--verify", f"{commit}^{{commit}}"])
    if rev_res.returncode != 0:
        raise SynthDispatchError(
            "worktree-failed",
            f"cannot resolve source_commit {commit!r}: {rev_res.stderr.strip()}",
            exit_code=2,
        )
    target_oid = rev_res.stdout.strip()

    if wt_path.exists():
        # Reuse if it is a healthy detached worktree at the same frozen commit
        head_res = _run_git(wt_path, ["rev-parse", "--verify", "HEAD"])
        if head_res.returncode == 0 and head_res.stdout.strip() == target_oid:
            return wt_path
        remove_dispatch_worktree(repo, wt_path, prune=True)

    wt_path.parent.mkdir(parents=True, exist_ok=True)
    add_res = _run_git(repo, ["worktree", "add", "--detach", str(wt_path), target_oid])
    if add_res.returncode != 0:
        raise SynthDispatchError(
            "worktree-failed",
            f"git worktree add --detach failed: {add_res.stderr.strip() or add_res.stdout.strip()}",
            exit_code=2,
        )
    return wt_path


def remove_dispatch_worktree(
    repo_root: Path,
    worktree_path: Path,
    *,
    prune: bool = True,
) -> bool:
    """Remove a synth dispatch worktree via ``git worktree remove --force`` plus ``prune``."""
    repo = Path(repo_root)
    root = _worktree_lease.worktrees_root(repo).resolve()
    wt = Path(worktree_path)
    resolved_wt = wt.resolve()
    try:
        rel = resolved_wt.relative_to(root)
    except ValueError as exc:
        raise SynthDispatchError(
            "unsafe-worktree-path",
            "refused to remove worktree outside worktrees root",
            exit_code=2,
        ) from exc
    if not rel.parts or not rel.parts[0].startswith("synth-"):
        raise SynthDispatchError(
            "unsafe-worktree-path",
            f"refused to remove non-synth worktree directory {rel.as_posix()!r}",
            exit_code=2,
        )

    existed = wt.exists()
    rem_res = _run_git(repo, ["worktree", "remove", "--force", str(wt)])
    removed = rem_res.returncode == 0

    if wt.exists():
        shutil.rmtree(wt)
        removed = True

    if prune:
        _run_git(repo, ["worktree", "prune"])

    return existed or removed


def _list_git_worktree_paths(repo_root: Path) -> List[Path]:
    res = _run_git(Path(repo_root), ["worktree", "list", "--porcelain"])
    if res.returncode != 0:
        return []
    paths: List[Path] = []
    for line in res.stdout.splitlines():
        if line.startswith("worktree "):
            raw = line[len("worktree ") :].strip()
            if raw:
                paths.append(Path(raw))
    return paths


def cleanup_run_worktrees(
    repo_root: Path,
    run_id: str,
    *,
    keep_stages: Optional[Collection[str]] = None,
) -> List[Path]:
    """Remove all ``synth-<run_id>-*`` worktrees for a run using ``git worktree remove --force`` + ``prune``.

    When ``keep_stages`` is provided (e.g. on resume), worktrees whose stage suffix is in
    ``keep_stages`` are preserved while completed-stage worktrees are reclaimed.
    """
    safe_run = validate_safe_token(run_id, "run_id")
    prefix = f"synth-{safe_run}-"
    repo = Path(repo_root)
    root = _worktree_lease.worktrees_root(repo)
    resolved_root = root.resolve()

    candidates: Dict[Path, Path] = {}
    if root.is_dir():
        for entry in sorted(root.iterdir()):
            if entry.name.startswith(prefix):
                candidates[entry.resolve()] = entry

    for wt in _list_git_worktree_paths(repo):
        try:
            rel = wt.resolve().relative_to(resolved_root)
        except (ValueError, OSError):
            continue
        if len(rel.parts) == 1 and rel.parts[0].startswith(prefix):
            candidates[wt.resolve()] = wt

    keep_set = {str(s).strip() for s in (keep_stages or ()) if str(s).strip()}
    known_stages = (
        sorted(
            set(_synth_templates.ALLOWED_STAGES) | keep_set,
            key=len,
            reverse=True,
        )
        if keep_set
        else []
    )
    removed: List[Path] = []
    for resolved_wt, wt in sorted(candidates.items(), key=lambda kv: kv[0].name):
        name = wt.name
        if keep_set:
            # Format: synth-<run_id>-<label>-<stage> (both label and stage may contain hyphens)
            remainder = name[len(prefix) :]
            stage_part = ""
            for cand_stage in known_stages:
                if remainder.endswith(f"-{cand_stage}"):
                    stage_part = cand_stage
                    break
            if not stage_part:
                dash_idx = remainder.find("-")
                stage_part = remainder[dash_idx + 1 :] if dash_idx > 0 else ""
            if stage_part in keep_set:
                continue
        remove_dispatch_worktree(repo, wt, prune=False)
        removed.append(wt)

    _run_git(repo, ["worktree", "prune"])
    return removed


# ==================================================================================================
# 3. Input staging, directory manifest hashing, symlink-safe outbox copy, and drift detection (E-01)
# ==================================================================================================


def _to_bytes(content: Union[str, bytes]) -> bytes:
    if isinstance(content, bytes):
        return content
    return str(content).encode("utf-8")


def _validate_relative_file_path(
    raw_rel: str, *, field_name: str = "path"
) -> PurePosixPath:
    if not isinstance(raw_rel, str) or not raw_rel.strip():
        raise SynthDispatchError(
            "invalid-path",
            f"{field_name} must be a non-empty relative POSIX path",
            exit_code=2,
        )
    if "\x00" in raw_rel or "\\" in raw_rel:
        raise SynthDispatchError(
            "invalid-path",
            f"{field_name} {raw_rel!r} contains forbidden path characters",
            exit_code=2,
        )
    cleaned = raw_rel.strip()
    if cleaned.startswith("/") or _WINDOWS_DRIVE_RE.match(cleaned):
        raise SynthDispatchError(
            "invalid-path",
            f"{field_name} {cleaned!r} must be relative, not absolute",
            exit_code=2,
        )
    posix = PurePosixPath(cleaned)
    if not posix.parts or posix.as_posix() in (".", "") or ".." in posix.parts:
        raise SynthDispatchError(
            "invalid-path",
            f"{field_name} {cleaned!r} must stay strictly inside its target directory",
            exit_code=2,
        )
    return posix


def compute_directory_manifest(directory: Path) -> Tuple[str, Dict[str, str]]:
    """Compute a deterministic SHA-256 manifest digest of all files and entries in a directory.

    Detects file additions, removals, edits, empty-directory additions, and symlinks.
    """
    base = Path(directory)
    if not base.exists() or base.is_symlink() or not base.is_dir():
        return _synth_state.sha256_text("__missing_or_invalid__"), {}

    file_digests: Dict[str, str] = {}
    special_entries: List[str] = []

    def _walk(current: Path, rel_prefix: str) -> None:
        try:
            entries = sorted(os.scandir(current), key=lambda e: e.name)
        except OSError:
            special_entries.append(f"unreadable:{rel_prefix}")
            return
        for entry in entries:
            rel = f"{rel_prefix}/{entry.name}" if rel_prefix else entry.name
            if entry.is_symlink():
                special_entries.append(f"symlink:{rel}")
                continue
            if entry.is_dir(follow_symlinks=False):
                special_entries.append(f"dir:{rel}")
                _walk(Path(entry.path), rel)
            elif entry.is_file(follow_symlinks=False):
                try:
                    data = Path(entry.path).read_bytes()
                except OSError:
                    special_entries.append(f"unreadable-file:{rel}")
                else:
                    file_digests[rel] = hashlib.sha256(data).hexdigest()
            else:
                special_entries.append(f"other:{rel}")

    _walk(base, "")
    canonical = json.dumps(
        {"files": file_digests, "special": sorted(special_entries)},
        sort_keys=True,
        separators=(",", ":"),
    )
    return _synth_state.sha256_text(canonical), file_digests


def stage_dispatch_inputs(
    run_dir: Path,
    worktree_path: Path,
    dispatch_id: str,
    files: Mapping[str, Union[str, bytes]],
) -> StagedInputs:
    """Stage dispatch inputs in <run_dir>/dispatches/<did>/inputs/ and mirror to the worktree.

    Also creates and clears the worktree's sole outbox at ``.aw/state/lane-submissions/<did>/``.
    """
    safe_did = validate_safe_token(dispatch_id, "dispatch_id")
    rdir = Path(run_dir)
    wt = Path(worktree_path)

    run_inputs_dir = rdir / "dispatches" / safe_did / "inputs"
    wt_inputs_rel = f"{SYNTH_INPUTS_SUBDIR}/{safe_did}"
    wt_outbox_rel = f"{OUTBOX_SUBDIR}/{safe_did}"
    wt_inputs_dir = wt / wt_inputs_rel
    wt_outbox_dir = wt / wt_outbox_rel

    # Start from a clean per-dispatch input and outbox directory in the worktree (safe across retries)
    for target_dir in (run_inputs_dir, wt_inputs_dir, wt_outbox_dir):
        if target_dir.is_symlink():
            target_dir.unlink()
        elif target_dir.exists():
            shutil.rmtree(target_dir)
        target_dir.mkdir(parents=True, exist_ok=True)

    for rel_key, content in sorted(files.items()):
        posix_rel = _validate_relative_file_path(rel_key, field_name="input_files key")
        data = _to_bytes(content)
        run_target = run_inputs_dir / posix_rel.as_posix()
        wt_target = wt_inputs_dir / posix_rel.as_posix()
        _synth_state.atomic_write_bytes(run_target, data)
        _synth_state.atomic_write_bytes(wt_target, data)

    manifest_sha, file_digests = compute_directory_manifest(wt_inputs_dir)
    return StagedInputs(
        dispatch_id=safe_did,
        run_inputs_dir=run_inputs_dir,
        worktree_inputs_dir=wt_inputs_dir,
        worktree_outbox_dir=wt_outbox_dir,
        worktree_inputs_rel=wt_inputs_rel,
        worktree_outbox_rel=wt_outbox_rel,
        manifest_sha256=manifest_sha,
        file_digests=file_digests,
    )


def copy_outbox_safely(
    worktree_outbox_dir: Path,
    run_outbox_dir: Path,
) -> Tuple[Path, List[str]]:
    """Copy a worktree outbox into <run_dir>/dispatches/<did>/outbox/ without following symlinks.

    Rejects any symlink or any entry resolving outside ``worktree_outbox_dir`` with
    ``SynthDispatchError('malformed')`` before any output file is read or trusted.
    """
    src = Path(worktree_outbox_dir)
    dst = Path(run_outbox_dir)

    if src.is_symlink():
        raise SynthDispatchError(
            "malformed",
            "worktree outbox directory is a symlink (forbidden)",
            exit_code=2,
            detail={"reason": "outbox-symlink"},
        )

    if dst.is_symlink():
        dst.unlink()
    elif dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True, exist_ok=True)

    if not src.exists():
        return dst, []
    if not src.is_dir():
        raise SynthDispatchError(
            "malformed",
            "worktree outbox path is not a directory",
            exit_code=2,
            detail={"reason": "outbox-not-dir"},
        )

    resolved_src = src.resolve()
    copied_files: List[str] = []

    def _copy_tree(cur_src: Path, rel_prefix: str) -> None:
        for entry in sorted(os.scandir(cur_src), key=lambda e: e.name):
            rel = f"{rel_prefix}/{entry.name}" if rel_prefix else entry.name
            if entry.is_symlink():
                raise SynthDispatchError(
                    "malformed",
                    f"outbox entry {rel!r} is a symlink and was rejected",
                    exit_code=2,
                    detail={"reason": "outbox-symlink", "entry": rel},
                )
            entry_path = Path(entry.path)
            try:
                resolved_entry = entry_path.resolve()
                resolved_entry.relative_to(resolved_src)
            except (ValueError, OSError) as exc:
                raise SynthDispatchError(
                    "malformed",
                    f"outbox entry {rel!r} resolves outside the worktree outbox",
                    exit_code=2,
                    detail={"reason": "outbox-escape", "entry": rel},
                ) from exc

            if entry.is_dir(follow_symlinks=False):
                (dst / rel).mkdir(parents=True, exist_ok=True)
                _copy_tree(entry_path, rel)
            elif entry.is_file(follow_symlinks=False):
                # Read via O_NOFOLLOW where supported to close TOCTOU symlink swaps
                flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
                try:
                    fd = os.open(entry.path, flags)
                except OSError as exc:
                    raise SynthDispatchError(
                        "malformed",
                        f"refused to open outbox entry {rel!r}: {exc}",
                        exit_code=2,
                        detail={"reason": "outbox-open-failed", "entry": rel},
                    ) from exc
                try:
                    with os.fdopen(fd, "rb") as fh:
                        data = fh.read()
                except OSError as exc:
                    raise SynthDispatchError(
                        "malformed",
                        f"failed reading outbox entry {rel!r}: {exc}",
                        exit_code=2,
                        detail={"reason": "outbox-read-failed", "entry": rel},
                    ) from exc
                _synth_state.atomic_write_bytes(dst / rel, data)
                copied_files.append(rel)
            else:
                raise SynthDispatchError(
                    "malformed",
                    f"outbox entry {rel!r} is not a regular file or directory",
                    exit_code=2,
                    detail={"reason": "outbox-special-file", "entry": rel},
                )

    try:
        _copy_tree(src, "")
    except Exception:
        shutil.rmtree(dst, ignore_errors=True)
        raise
    return dst, sorted(copied_files)


def check_worktree_modifications(
    worktree_path: Path,
    *,
    dispatch_id: Optional[str] = None,
) -> Tuple[bool, List[str]]:
    """Run ``git status --porcelain`` in the worktree and flag any non-engine modification.

    Excludes only the engine's own staged input and outbox directories under
    ``.aw/state/synth-inputs/`` and ``.aw/state/lane-submissions/`` when a repository's
    ``.gitignore`` does not ignore ``.aw/state/``. Any tracked change or other untracked file
    triggers ``worktree-modified``.
    """
    wt = Path(worktree_path)
    res = _run_git(wt, ["status", "--porcelain", "--untracked-files=all"])
    if res.returncode != 0:
        return True, [f"git-status-failed:{res.returncode}"]

    ignored_prefixes: Tuple[str, ...]
    if dispatch_id:
        safe_did = validate_safe_token(dispatch_id, "dispatch_id")
        ignored_prefixes = (
            f"{SYNTH_INPUTS_SUBDIR}/{safe_did}/",
            f"{OUTBOX_SUBDIR}/{safe_did}/",
        )
    else:
        ignored_prefixes = (
            f"{SYNTH_INPUTS_SUBDIR}/",
            f"{OUTBOX_SUBDIR}/",
        )

    flagged: List[str] = []
    for raw_line in res.stdout.splitlines():
        if not raw_line.strip():
            continue
        status_code = raw_line[:2]
        path_part = raw_line[3:].strip()
        if path_part.startswith('"') and path_part.endswith('"'):
            path_part = path_part[1:-1]
        if status_code == "??" and any(
            path_part.startswith(p) for p in ignored_prefixes
        ):
            continue
        flagged.append(raw_line)
    return bool(flagged), flagged


def check_inputs_modified(
    worktree_inputs_dir: Path,
    expected_manifest_sha256: str,
) -> bool:
    """Re-hash ``.aw/state/synth-inputs/<did>/`` and return True if any file changed."""
    actual_sha, _ = compute_directory_manifest(worktree_inputs_dir)
    return actual_sha != expected_manifest_sha256


# ==================================================================================================
# 4. Shell-free argv builders and OpenCode permission confinement (E-01.2, R-80, R-83)
# ==================================================================================================


def _sanitize_binary_token(binary: str) -> str:
    raw = str(binary or "").strip()
    if not raw:
        return raw
    if raw.startswith("/") or "\\" in raw or _WINDOWS_DRIVE_RE.match(raw):
        return Path(raw).name
    return raw


def _validate_agy_prompt_text(prompt_text: str) -> None:
    """Enforce R-83 limits on Antigravity ``-p`` prompts before launch."""
    if not isinstance(prompt_text, str) or not prompt_text.strip():
        raise SynthDispatchError(
            "invalid-prompt",
            "agy prompt_text must be a non-empty string",
            exit_code=2,
        )
    utf8_bytes = len(prompt_text.encode("utf-8"))
    if utf8_bytes > AGY_MAX_PROMPT_BYTES:
        raise SynthDispatchError(
            "prompt-too-large",
            f"agy -p prompt is {utf8_bytes} UTF-8 bytes, exceeding the "
            f"{AGY_MAX_PROMPT_BYTES}-byte (96 KiB) limit (R-83)",
            exit_code=2,
            detail={
                "runner": "agy",
                "utf8_bytes": utf8_bytes,
                "max_bytes": AGY_MAX_PROMPT_BYTES,
            },
        )
    abs_hits = _synth_templates._find_absolute_paths_in_text(prompt_text)
    if abs_hits:
        raise SynthDispatchError(
            "template-unsafe",
            f"agy -p prompt must not contain absolute paths or file:// URIs "
            f"(found: {', '.join(abs_hits[:3])})",
            exit_code=2,
            detail={"runner": "agy", "reason": "absolute-path", "hits": abs_hits[:5]},
        )
    # Reject inline documents inside SYNTH-DATA blocks (must reference .aw/state/synth-inputs/...)
    for match in _SYNTH_DATA_BLOCK_RE.finditer(prompt_text):
        body = match.group(2)
        non_empty = [ln.strip() for ln in body.splitlines() if ln.strip()]
        if not non_empty:
            continue
        for ln in non_empty:
            if f"{SYNTH_INPUTS_SUBDIR}/" not in ln:
                raise SynthDispatchError(
                    "template-unsafe",
                    "agy -p prompt must reference worktree-relative files under "
                    f"{SYNTH_INPUTS_SUBDIR}/ rather than inlining document text (R-83)",
                    exit_code=2,
                    detail={"runner": "agy", "reason": "inline-document"},
                )
    # Reject raw inline front-matter documents outside blocks too
    if _FRONTMATTER_DOC_RE.search(prompt_text):
        raise SynthDispatchError(
            "template-unsafe",
            "agy -p prompt must not inline front-matter documents (R-83)",
            exit_code=2,
            detail={"runner": "agy", "reason": "inline-document"},
        )


def build_oc_launch(
    *,
    model: str,
    prompt_rel_path: str,
    prompt_sha256: str,
    variant: Optional[str] = None,
    agent: Optional[str] = None,
    oc_bin: str = "opencode",
    fixed_message: str = DEFAULT_OC_FIXED_MESSAGE,
    base_env: Optional[Mapping[str, str]] = None,
) -> BuiltLaunch:
    """Build shell-free OpenCode argv and non-destructively confined environment (R-80, R-83)."""
    if not isinstance(model, str) or not model.strip():
        raise SynthDispatchError(
            "invalid-launch", "oc launch requires a non-empty model"
        )
    rel_posix = _validate_relative_file_path(
        prompt_rel_path, field_name="prompt_rel_path"
    ).as_posix()

    argv_list: List[str] = [
        str(oc_bin),
        "run",
        "--format",
        "json",
        "--model",
        model.strip(),
    ]
    if variant and str(variant).strip():
        argv_list.extend(["--variant", str(variant).strip()])
    if agent and str(agent).strip():
        argv_list.extend(["--agent", str(agent).strip()])
    argv_list.extend(["--file", rel_posix, str(fixed_message)])

    env = dict(os.environ if base_env is None else base_env)
    operator_cfg = env.get(_lane_containment.OPENCODE_RUNTIME_CONFIG_ENV)
    policy_req = _lane_containment.build_permission_policy_env(
        operator_cfg, _lane_containment.LANE_PERMISSION_POLICY
    )
    env[_lane_containment.OPENCODE_RUNTIME_CONFIG_ENV] = policy_req.env_value

    sanitized = list(argv_list)
    sanitized[0] = _sanitize_binary_token(sanitized[0])

    return BuiltLaunch(
        runner="oc",
        argv=tuple(argv_list),
        sanitized_argv=tuple(sanitized),
        env=env,
        isolation=ISOLATION_ENFORCED,
        prompt_rel_path=rel_posix,
        prompt_sha256=prompt_sha256,
        permission_policy_source=policy_req.source,
        permission_policy_note=policy_req.note,
    )


def build_agy_launch(
    *,
    model: str,
    prompt_text: str,
    prompt_rel_path: str,
    prompt_sha256: str,
    variant: Optional[str] = None,
    agy_bin: str = "agy",
    base_env: Optional[Mapping[str, str]] = None,
) -> BuiltLaunch:
    """Build shell-free Antigravity argv enforcing R-83 prompt guards and R-29a labeling."""
    if not isinstance(model, str) or not model.strip():
        raise SynthDispatchError(
            "invalid-launch", "agy launch requires a non-empty model"
        )
    rel_posix = _validate_relative_file_path(
        prompt_rel_path, field_name="prompt_rel_path"
    ).as_posix()
    _validate_agy_prompt_text(prompt_text)

    argv_list: List[str] = [
        str(agy_bin),
        "-p",
        prompt_text,
        "--output-format",
        "stream-json",
        "--model",
        model.strip(),
    ]
    if variant and str(variant).strip():
        argv_list.extend(["--effort", str(variant).strip()])
    argv_list.append("--dangerously-skip-permissions")

    env = dict(os.environ if base_env is None else base_env)

    sanitized = list(argv_list)
    sanitized[0] = _sanitize_binary_token(sanitized[0])
    # Replace raw prompt text with worktree-relative path and SHA-256 digest (R-83 / E-02.3)
    sanitized[2] = f"{rel_posix} (sha256:{prompt_sha256})"

    return BuiltLaunch(
        runner="agy",
        argv=tuple(argv_list),
        sanitized_argv=tuple(sanitized),
        env=env,
        isolation=ISOLATION_INSTRUCTION_ONLY,
        prompt_rel_path=rel_posix,
        prompt_sha256=prompt_sha256,
    )


def build_dispatch_launch(
    request: DispatchRequest,
    *,
    prompt_rel_path: str,
    prompt_sha256: str,
    oc_bin: str = "opencode",
    agy_bin: str = "agy",
    base_env: Optional[Mapping[str, str]] = None,
) -> BuiltLaunch:
    """Build the shell-free launch specification for an ``oc`` or ``agy`` dispatch."""
    runner = normalize_runner_name(request.runner)
    if runner == "oc":
        return build_oc_launch(
            model=request.model,
            prompt_rel_path=prompt_rel_path,
            prompt_sha256=prompt_sha256,
            variant=request.variant,
            agent=request.agent,
            oc_bin=oc_bin,
            fixed_message=request.fixed_message,
            base_env=base_env,
        )
    return build_agy_launch(
        model=request.model,
        prompt_text=request.prompt_text,
        prompt_rel_path=prompt_rel_path,
        prompt_sha256=prompt_sha256,
        variant=request.variant,
        agy_bin=agy_bin,
        base_env=base_env,
    )


# ==================================================================================================
# 5. Host identity observation for oc and agy (E-02.2, R-71)
# ==================================================================================================


def _normalize_oc_observed_model(obs: Mapping[str, Any]) -> Optional[str]:
    raw_model = obs.get("host_model")
    if not isinstance(raw_model, str) or not raw_model.strip():
        return None
    model_str = raw_model.strip()
    raw_prov = obs.get("host_model_provider")
    prov_str = raw_prov.strip() if isinstance(raw_prov, str) else ""
    if prov_str and "/" not in model_str:
        return f"{prov_str}/{model_str}"
    return model_str


def _parse_agy_init_event(log_path: Path) -> Tuple[Optional[str], Optional[str]]:
    """Parse the ``init`` event directly from an Antigravity ``stream-json`` attempt log.

    Mirrors ``agent_workflows/runners/agy.py`` lines 3375-3389 because
    ``runners.agy.observe_host_model`` reads only ``_INIT_MODEL_ECHO`` populated by
    ``run_agy_turn``, which synth does not call.
    """
    p = Path(log_path)
    if not p.is_file():
        return None, None
    try:
        with p.open("r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                stripped = line.strip()
                if not stripped or not stripped.startswith("{"):
                    continue
                try:
                    ev = json.loads(stripped)
                except ValueError:
                    continue
                if not isinstance(ev, dict):
                    continue
                if ev.get("event") != "init":
                    continue
                init_data = ev.get("init")
                if not isinstance(init_data, dict):
                    continue
                raw_model = init_data.get("model")
                model_val: Optional[str] = None
                if (
                    isinstance(raw_model, str)
                    and raw_model.strip()
                    and raw_model.strip() != "antigravity"
                ):
                    model_val = raw_model.strip()
                raw_var = init_data.get("effort") or init_data.get("variant")
                var_val = (
                    raw_var.strip()
                    if isinstance(raw_var, str) and raw_var.strip()
                    else None
                )
                return model_val, var_val
    except OSError:
        return None, None
    return None, None


def observe_dispatch_identity(
    runner: str,
    *,
    log_path: Path,
    requested_model: str,
    requested_variant: Optional[str] = None,
    oc_bin: str = "opencode",
    oc_export_launcher: Optional[Callable[..., Any]] = None,
    repo_root: Optional[Path] = None,
) -> IdentityObservation:
    """Observe actual host model identity and classify per 37jip-mej96 R-71."""
    norm = normalize_runner_name(runner)
    req_model = str(requested_model or "").strip()
    req_var = (
        str(requested_variant).strip()
        if isinstance(requested_variant, str) and requested_variant.strip()
        else None
    )

    session_id = _oc_runner.extract_session_id(Path(log_path))

    if norm == "oc":
        if not session_id:
            return IdentityObservation(
                identity_class="unobservable",
                observed=None,
                session_id=None,
                reason="session-id-absent",
            )
        opts: Dict[str, Any] = {"opencode": oc_bin}
        if repo_root is not None:
            opts["repo"] = str(repo_root)
        obs = _oc_runner.observe_host_model(
            session_id,
            opts,
            launcher=oc_export_launcher,
            repo_root=repo_root,
        )
        if not isinstance(obs, Mapping):
            return IdentityObservation(
                identity_class="unobservable",
                observed=None,
                session_id=session_id,
                reason="export-unobservable",
            )
        obs_model = _normalize_oc_observed_model(obs)
        raw_obs_var = obs.get("host_model_variant")
        obs_var = (
            raw_obs_var.strip()
            if isinstance(raw_obs_var, str) and raw_obs_var.strip()
            else None
        )
        if not obs_model:
            return IdentityObservation(
                identity_class="unobservable",
                observed=None,
                session_id=session_id,
                reason="export-model-absent",
            )
        observed_record: Dict[str, Any] = {
            "model": obs_model,
            "variant": obs_var,
            "source": str(obs.get("host_model_source") or "opencode-export"),
        }
        model_matches = obs_model == req_model
        variant_matches = not (req_var and obs_var and obs_var != req_var)
        if model_matches and variant_matches:
            return IdentityObservation(
                identity_class="confirmed",
                observed=observed_record,
                session_id=session_id,
            )
        return IdentityObservation(
            identity_class="mismatch",
            observed=observed_record,
            session_id=session_id,
            reason=f"requested {req_model!r} (variant={req_var!r}) but observed "
            f"{obs_model!r} (variant={obs_var!r})",
        )

    # Antigravity: parse init event directly from stream-json attempt log
    init_model, init_var = _parse_agy_init_event(Path(log_path))
    if not init_model:
        return IdentityObservation(
            identity_class="unobservable",
            observed=None,
            session_id=session_id,
            reason="init-event-model-absent",
        )
    observed_record = {
        "model": init_model,
        "variant": init_var,
        "source": "init-event-echo",
    }
    model_matches = init_model == req_model
    variant_matches = not (req_var and init_var and init_var != req_var)
    if model_matches and variant_matches:
        return IdentityObservation(
            identity_class="echoed",
            observed=observed_record,
            session_id=session_id,
        )
    return IdentityObservation(
        identity_class="mismatch",
        observed=observed_record,
        session_id=session_id,
        reason=f"requested {req_model!r} (variant={req_var!r}) but echoed "
        f"{init_model!r} (variant={init_var!r})",
    )


# ==================================================================================================
# 6. Failure classification, backoff arithmetic, and metrics totals (E-02.3, E-03.1, E-03.2)
# ==================================================================================================


def is_failure_retryable(failure_class: str) -> bool:
    """Return True iff ``failure_class`` may be automatically retried (R-84)."""
    if failure_class not in FAILURE_CLASS_SET:
        raise SynthDispatchError(
            "invalid-failure-class",
            f"unknown failure class {failure_class!r}; expected one of {FAILURE_CLASSES}",
            exit_code=2,
        )
    return failure_class not in NON_RETRYABLE_FAILURE_CLASSES


def backoff_seconds_for_retry(retry_number: int, failure_class: str) -> float:
    """Compute required backoff delay before 1-based retry ``retry_number`` (R-84).

    Schedule: 30 s before retry 1, 120 s before retry 2, 300 s before retry 3+.
    ``host-rate-limit`` waits at least 300 s before every retry.
    """
    if retry_number < 1:
        raise SynthDispatchError(
            "invalid-retry-number",
            f"retry_number must be >= 1 (got {retry_number!r})",
            exit_code=2,
        )
    if failure_class not in FAILURE_CLASS_SET:
        raise SynthDispatchError(
            "invalid-failure-class",
            f"unknown failure class {failure_class!r}",
            exit_code=2,
        )
    idx = min(retry_number - 1, len(RETRY_BACKOFF_SCHEDULE) - 1)
    delay = RETRY_BACKOFF_SCHEDULE[idx]
    if failure_class == "host-rate-limit":
        delay = max(delay, HOST_RATE_LIMIT_MIN_BACKOFF)
    return float(delay)


def classify_host_error_text(text: str) -> Optional[str]:
    """Classify documented host-auth or host-rate-limit error substrings (R-84)."""
    low = str(text or "").lower()
    if not low.strip():
        return None
    for needle in HOST_AUTH_SUBSTRINGS:
        if needle in low:
            return "host-auth"
    for needle in HOST_RATE_LIMIT_SUBSTRINGS:
        if needle in low:
            return "host-rate-limit"
    return None


def classify_nonzero_exit(
    log_path: Optional[Path],
    *,
    stderr_text: str = "",
) -> str:
    """Classify a nonzero dispatch exit via ``render_stream.scan_last_host_error`` + stderr fallback."""
    if log_path is not None:
        host_err = _render_stream.scan_last_host_error(log_path)
        if host_err is not None:
            combined = f"{host_err[0]} {host_err[1]}"
            matched = classify_host_error_text(combined)
            if matched is not None:
                return matched
    matched_stderr = classify_host_error_text(stderr_text)
    if matched_stderr is not None:
        return matched_stderr
    return "nonzero-exit"


def extract_dispatch_metrics(log_path: Path) -> Tuple[Any, Any]:
    """Extract (cost, tokens) via ``run_viewer.extract_log_metrics`` (R-89).

    Returns ``"unknown"`` when cost or tokens are absent from the attempt log.
    """
    cost, tokens = _run_viewer.extract_log_metrics(Path(log_path))
    cost_val: Any = cost if cost is not None else "unknown"
    tokens_val: Any = dict(tokens) if tokens else "unknown"
    return cost_val, tokens_val


def summarize_dispatch_metrics(
    summaries: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    """Aggregate dispatch timings, tokens, known cost, and ``unknown_cost_dispatches`` (R-89)."""
    unknown_cost_dispatches = 0
    known_cost_total = 0.0
    has_known_cost = False
    token_totals: Dict[str, int] = {
        "total": 0,
        "input": 0,
        "output": 0,
        "cache": 0,
        "reasoning": 0,
    }
    has_tokens = False
    total_queue_wait_s = 0.0
    total_dispatch_s = 0.0
    total_validation_s = 0.0

    for item in summaries:
        cost = item.get("cost")
        if isinstance(cost, (int, float)) and not isinstance(cost, bool):
            known_cost_total += float(cost)
            has_known_cost = True
        else:
            unknown_cost_dispatches += 1

        toks = item.get("tokens")
        if isinstance(toks, Mapping):
            for k in token_totals:
                v = toks.get(k)
                if isinstance(v, int) and not isinstance(v, bool) and v > 0:
                    token_totals[k] += v
                    has_tokens = True

        timings = item.get("timings")
        t_map = timings if isinstance(timings, Mapping) else item
        q_s = t_map.get("queue_wait_s", 0.0)
        d_s = t_map.get("dispatch_s", 0.0)
        v_s = t_map.get("validation_s", 0.0)
        if isinstance(q_s, (int, float)) and not isinstance(q_s, bool):
            total_queue_wait_s += float(q_s)
        if isinstance(d_s, (int, float)) and not isinstance(d_s, bool):
            total_dispatch_s += float(d_s)
        if isinstance(v_s, (int, float)) and not isinstance(v_s, bool):
            total_validation_s += float(v_s)

    return {
        "dispatches": len(summaries),
        "known_cost_total": round(known_cost_total, 4) if has_known_cost else 0.0,
        "unknown_cost_dispatches": unknown_cost_dispatches,
        "tokens": (
            {k: v for k, v in token_totals.items() if v > 0}
            if has_tokens
            else "unknown"
        ),
        "queue_wait_s": round(total_queue_wait_s, 6),
        "dispatch_s": round(total_dispatch_s, 6),
        "validation_s": round(total_validation_s, 6),
        "wall_s": round(total_queue_wait_s + total_dispatch_s + total_validation_s, 6),
    }


# ==================================================================================================
# 7. Scoped SIGINT controller (E-02.4, R-08)
# ==================================================================================================


class InterruptController:
    """Scoped SIGINT controller restoring the previous handler in ``finally`` (R-08).

    - First SIGINT: stop queuing new dispatches and terminate all active dispatches via
      ``runner_shared.terminate_process`` using each launching host's grace constants.
    - Second SIGINT: immediately kill all active dispatches.
    """

    def __init__(self, *, install_signal: bool = True) -> None:
        self._install_signal = install_signal
        self._lock = threading.Lock()
        self._active: Dict[str, Tuple[subprocess.Popen[Any], str]] = {}
        self._reaper_threads: List[threading.Thread] = []
        self._sigint_count = 0
        self._interrupted = threading.Event()
        self._prev_handler: Any = None
        self._installed = False

    @property
    def interrupted(self) -> bool:
        return self._interrupted.is_set()

    @property
    def sigint_count(self) -> int:
        with self._lock:
            return self._sigint_count

    def register(
        self, dispatch_id: str, proc: subprocess.Popen[Any], runner: str
    ) -> None:
        should_kill = False
        should_terminate = False
        with self._lock:
            self._active[dispatch_id] = (proc, runner)
            if self._sigint_count >= 2:
                should_kill = True
            elif self._sigint_count == 1:
                should_terminate = True
        if should_kill:
            with contextlib.suppress(OSError):
                proc.kill()
        elif should_terminate:
            self._start_graceful_termination([(proc, runner)])

    def unregister(self, dispatch_id: str) -> None:
        with self._lock:
            self._active.pop(dispatch_id, None)

    def _start_graceful_termination(
        self, targets: Sequence[Tuple[subprocess.Popen[Any], str]]
    ) -> None:
        def _reap(proc: subprocess.Popen[Any], runner: str) -> None:
            sigint_grace, sigterm_grace = host_grace_constants(runner)
            with contextlib.suppress(Exception):
                _runner_shared.terminate_process(
                    proc,
                    sigint_grace=sigint_grace,
                    sigterm_grace=sigterm_grace,
                )

        for proc, runner in targets:
            t = threading.Thread(
                target=_reap,
                args=(proc, runner),
                daemon=True,
                name="aw-synth-sigint-reaper",
            )
            t.start()
            with self._lock:
                self._reaper_threads.append(t)

    def handle_sigint(self, signum: int = signal.SIGINT, frame: Any = None) -> None:
        with self._lock:
            self._sigint_count += 1
            count = self._sigint_count
            self._interrupted.set()
            targets = list(self._active.values())

        if count == 1:
            self._start_graceful_termination(targets)
        else:
            for proc, _runner in targets:
                with contextlib.suppress(OSError):
                    proc.kill()

    def terminate_all_gracefully(self) -> None:
        """Terminate all currently active processes using each host's grace constants."""
        with self._lock:
            targets = list(self._active.values())
        self._start_graceful_termination(targets)
        self.wait_for_reapers()

    def wait_for_reapers(self, timeout: float = 15.0) -> None:
        with self._lock:
            threads = list(self._reaper_threads)
            self._reaper_threads.clear()
        deadline = time.monotonic() + timeout
        for t in threads:
            rem = max(0.0, deadline - time.monotonic())
            t.join(timeout=rem)

    def __enter__(self) -> "InterruptController":
        if (
            self._install_signal
            and threading.current_thread() is threading.main_thread()
        ):
            self._prev_handler = signal.getsignal(signal.SIGINT)
            signal.signal(signal.SIGINT, self.handle_sigint)
            self._installed = True
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.wait_for_reapers()
        if self._installed:
            signal.signal(signal.SIGINT, self._prev_handler)
            self._installed = False


# ==================================================================================================
# 8. Per-dispatch private metadata and companion summary persistence (E-02.2, E-02.3)
# ==================================================================================================


def _dispatch_dir(run_dir: Path, dispatch_id: str) -> Path:
    safe_did = validate_safe_token(dispatch_id, "dispatch_id")
    return Path(run_dir) / "dispatches" / safe_did


def _write_private_request_record(
    run_dir: Path,
    request: DispatchRequest,
    built: BuiltLaunch,
) -> Path:
    ddir = _dispatch_dir(run_dir, request.dispatch_id)
    ddir.mkdir(parents=True, exist_ok=True)
    req_path = ddir / "request.json"
    payload = {
        "synth_schema": SYNTH_SCHEMA_VERSION,
        "run_id": request.run_id,
        "dispatch_id": request.dispatch_id,
        "stage": request.stage,
        "participant": request.participant,
        "input_digest": request.input_digest,
        "source_commit": request.source_commit,
        "requested": built.to_request_dict(
            profile=request.profile,
            model=request.model,
            variant=request.variant,
            agent=request.agent,
        ),
    }
    _synth_state.atomic_write_json(req_path, payload)
    return req_path


def _write_private_launch_record(
    run_dir: Path,
    *,
    request: DispatchRequest,
    attempt: int,
    pid: Optional[int],
    start_token: Optional[str],
    worktree_path: Path,
    isolation: str,
    session_id: Optional[str] = None,
) -> Path:
    ddir = _dispatch_dir(run_dir, request.dispatch_id)
    ddir.mkdir(parents=True, exist_ok=True)
    launch_path = ddir / "launch.json"
    payload = {
        "synth_schema": SYNTH_SCHEMA_VERSION,
        "run_id": request.run_id,
        "dispatch_id": request.dispatch_id,
        "stage": request.stage,
        "participant": request.participant,
        "runner": normalize_runner_name(request.runner),
        "attempt": int(attempt),
        "pid": pid,
        "start_token": start_token,
        "session_id": session_id,
        "input_digest": request.input_digest,
        "worktree_path": str(worktree_path),
        "isolation": isolation,
        "updated_at": _synth_state.utc_now_iso(),
    }
    _synth_state.atomic_write_json(launch_path, payload)
    return launch_path


def _read_json_if_dict(path: Path) -> Optional[Dict[str, Any]]:
    if not path.is_file():
        return None
    try:
        parsed = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return parsed if isinstance(parsed, dict) else None


def _build_dispatch_summary(
    *,
    run_id: str,
    dispatch_id: str,
    stage: str,
    participant: str,
    status: str,
    attempt: int,
    sanitized_argv: Sequence[str],
    exit_code: Optional[int],
    queue_wait_s: float,
    dispatch_s: float,
    validation_s: float,
    observed: Optional[Mapping[str, Any]],
    identity_class: Optional[str],
    isolation: str,
    failure_class: Optional[str],
    tokens: Any,
    cost: Any,
    raw_log_sha256: Optional[str],
    prompt_path: Optional[str],
    prompt_sha256: Optional[str],
    input_digest: Optional[str],
    id6: Optional[str],
    warnings: Sequence[str],
    repo_root: Optional[Path] = None,
) -> Dict[str, Any]:
    q_s = round(max(0.0, float(queue_wait_s)), 6)
    d_s = round(max(0.0, float(dispatch_s)), 6)
    v_s = round(max(0.0, float(validation_s)), 6)
    raw_summary: Dict[str, Any] = {
        "synth_schema": SYNTH_SCHEMA_VERSION,
        "run_id": run_id,
        "dispatch_id": dispatch_id,
        "stage": stage,
        "participant": participant,
        "status": status,
        "attempt": int(attempt),
        "argv": [str(a) for a in sanitized_argv],
        "exit_code": exit_code,
        "timings": {
            "queue_wait_s": q_s,
            "dispatch_s": d_s,
            "validation_s": v_s,
        },
        "queue_wait_s": q_s,
        "dispatch_s": d_s,
        "validation_s": v_s,
        "observed": dict(observed) if observed is not None else None,
        "identity_class": identity_class,
        "isolation": isolation,
        "failure_class": failure_class,
        "tokens": copy.deepcopy(tokens),
        "cost": cost,
        "raw_log_sha256": raw_log_sha256,
        "prompt_path": prompt_path,
        "prompt_sha256": prompt_sha256,
        "input_digest": input_digest,
        "id6": id6,
        "warnings": list(warnings),
    }
    return _synth_state.redact_run_view(raw_summary, repo_root=repo_root)


def _persist_dispatch_summary(
    run_dir: Path,
    dispatch_id: str,
    summary: Mapping[str, Any],
    *,
    companion_dir: Optional[Path] = None,
    repo_root: Optional[Path] = None,
) -> Dict[str, Any]:
    cleaned = _synth_state.redact_run_view(summary, repo_root=repo_root)
    cleaned["synth_schema"] = SYNTH_SCHEMA_VERSION
    ddir = _dispatch_dir(run_dir, dispatch_id)
    ddir.mkdir(parents=True, exist_ok=True)
    _synth_state.atomic_write_json(ddir / "summary.json", cleaned)
    if companion_dir is not None:
        comp_path = Path(companion_dir) / "dispatches" / f"{dispatch_id}.json"
        _synth_state.atomic_write_json(comp_path, cleaned)
    return cleaned


def _update_state_queue_safe(
    run_dir: Path,
    *,
    request: DispatchRequest,
    status: str,
    attempt: int,
    extra: Optional[Mapping[str, Any]] = None,
    run_state: Optional[str] = None,
    state_lock: Optional[threading.Lock] = None,
) -> None:
    if not (Path(run_dir) / _synth_state.STATE_FILENAME).is_file():
        return
    ctx = state_lock if state_lock is not None else contextlib.nullcontext()
    with ctx:
        state_doc = _synth_state.load_run_state(run_dir)
        pos = request.position
        if pos is None:
            for item in state_doc.get("queue") or []:
                if item.get("dispatch_id") == request.dispatch_id:
                    pos = item.get("position")
                    break
        if pos is None:
            pos = len(state_doc.get("queue") or []) + 1
        entry = _synth_state.make_dispatch_queue_entry(
            position=int(pos),
            dispatch_id=request.dispatch_id,
            stage=request.stage,
            participant=request.participant,
            status=status,
            id6=request.id6,
            attempt=attempt,
            extra=extra,
        )
        _synth_state.upsert_dispatch_queue_item(run_dir, entry, run_state=run_state)


def _append_event_safe(
    run_dir: Path,
    event_type: str,
    data: Optional[Mapping[str, Any]] = None,
    *,
    run_id: Optional[str] = None,
    companion_dir: Optional[Path] = None,
    repo_root: Optional[Path] = None,
    state_lock: Optional[threading.Lock] = None,
) -> Dict[str, Any]:
    ctx = state_lock if state_lock is not None else contextlib.nullcontext()
    with ctx:
        return _synth_state.append_event(
            run_dir,
            event_type,
            data,
            run_id=run_id,
            companion_dir=companion_dir,
            repo_root=repo_root,
        )


def _record_run_waiting_or_state(
    run_dir: Path,
    new_state: str,
    *,
    reason: Optional[str] = None,
    extra_event: Optional[Mapping[str, Any]] = None,
    run_id: Optional[str] = None,
    companion_dir: Optional[Path] = None,
    repo_root: Optional[Path] = None,
    state_lock: Optional[threading.Lock] = None,
) -> None:
    ev_data: Dict[str, Any] = {"to": new_state}
    if reason is not None:
        ev_data["reason"] = reason
    if extra_event:
        ev_data.update(extra_event)
    ctx = state_lock if state_lock is not None else contextlib.nullcontext()
    with ctx:
        _synth_state.append_event(
            run_dir,
            "state-changed",
            ev_data,
            run_id=run_id,
            companion_dir=companion_dir,
            repo_root=repo_root,
        )
        if (Path(run_dir) / _synth_state.STATE_FILENAME).is_file():
            _synth_state.update_run_state_status(run_dir, new_state, reason=reason)


# ==================================================================================================
# 9. Single dispatch execution with StallWatchdog, timeouts, identity, metrics, and retries
# ==================================================================================================


def _default_subprocess_launcher(
    argv: Sequence[str],
    *,
    cwd: Path,
    env: Mapping[str, str],
) -> subprocess.Popen[bytes]:
    return subprocess.Popen(
        list(argv),
        cwd=str(cwd),
        env=dict(env),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        shell=False,
    )


def _execute_single_attempt(
    *,
    repo_root: Path,
    run_dir: Path,
    request: DispatchRequest,
    built: BuiltLaunch,
    worktree_path: Path,
    staged: StagedInputs,
    attempt: int,
    enqueue_t: float,
    companion_dir: Optional[Path],
    subprocess_launcher: ProcessLauncher,
    oc_bin: str,
    oc_export_launcher: Optional[Callable[..., Any]],
    clock_fn: ClockFn,
    start_token_fn: StartTokenFn,
    interrupt_ctrl: InterruptController,
    post_outcome_validator: Optional[PostOutcomeValidator],
    state_lock: Optional[threading.Lock],
) -> Tuple[
    str,
    Optional[int],
    Optional[str],
    IdentityObservation,
    float,
    float,
    float,
    Any,
    Any,
    Optional[str],
    List[str],
    Optional[_synth_outcome.ValidatedOutcome],
    Optional[Path],
]:
    """Run one attempt of a dispatch and return structured metrics, status, and failure class."""
    ddir = _dispatch_dir(run_dir, request.dispatch_id)
    ddir.mkdir(parents=True, exist_ok=True)
    log_path = ddir / f"attempt-{attempt}.log"
    stderr_path = ddir / f"attempt-{attempt}.stderr.log"
    run_outbox_dir = ddir / "outbox"
    warnings: List[str] = []

    runner = built.runner
    sigint_grace, sigterm_grace = host_grace_constants(runner)
    effective_timeout = resolve_dispatch_timeout(
        request.stage, request.dispatch_timeout
    )
    stall_timeout = (
        float(request.stall_timeout)
        if request.stall_timeout is not None and request.stall_timeout > 0
        else 0.0
    )

    launch_t = clock_fn()
    queue_wait_s = max(0.0, launch_t - enqueue_t)

    # Write private launch placeholder and durable 'launched' event BEFORE spawning (E-02.1)
    _write_private_launch_record(
        run_dir,
        request=request,
        attempt=attempt,
        pid=None,
        start_token=None,
        worktree_path=worktree_path,
        isolation=built.isolation,
    )
    _append_event_safe(
        run_dir,
        "dispatch-launched",
        {
            "dispatch_id": request.dispatch_id,
            "stage": request.stage,
            "participant": request.participant,
            "attempt": attempt,
            "status": "launched",
            "input_digest": request.input_digest,
            "isolation": built.isolation,
        },
        run_id=request.run_id,
        companion_dir=companion_dir,
        repo_root=repo_root,
        state_lock=state_lock,
    )
    _update_state_queue_safe(
        run_dir,
        request=request,
        status="running",
        attempt=attempt,
        state_lock=state_lock,
    )

    # Spawn subprocess strictly argv-only (never shell=True)
    try:
        proc = subprocess_launcher(built.argv, cwd=worktree_path, env=built.env)
    except Exception as exc:
        exit_t = clock_fn()
        dispatch_s = max(0.0, exit_t - launch_t)
        log_path.write_text(f"spawn-failure: {exc}\n", encoding="utf-8")
        raw_log_sha = _synth_state.sha256_file(log_path)
        obs_empty = IdentityObservation(identity_class="unobservable", observed=None)
        return (
            "failed",
            None,
            "spawn-failure",
            obs_empty,
            queue_wait_s,
            dispatch_s,
            0.0,
            "unknown",
            "unknown",
            raw_log_sha,
            warnings,
            None,
            None,
        )

    proc_pid = getattr(proc, "pid", None)
    start_token = (
        start_token_fn(proc_pid) if isinstance(proc_pid, int) and proc_pid > 0 else None
    )
    _write_private_launch_record(
        run_dir,
        request=request,
        attempt=attempt,
        pid=proc_pid,
        start_token=start_token,
        worktree_path=worktree_path,
        isolation=built.isolation,
    )
    _update_state_queue_safe(
        run_dir,
        request=request,
        status="running",
        attempt=attempt,
        extra={"pid": proc_pid, "start_token": start_token},
        state_lock=state_lock,
    )

    interrupt_ctrl.register(request.dispatch_id, proc, runner)

    timed_out_event = threading.Event()

    def _host_reaper(p: subprocess.Popen[Any]) -> None:
        _runner_shared.terminate_process(
            p,
            sigint_grace=sigint_grace,
            sigterm_grace=sigterm_grace,
        )

    def _on_wall_timeout() -> None:
        if proc.poll() is None:
            timed_out_event.set()
            with contextlib.suppress(Exception):
                _host_reaper(proc)

    wall_timer = threading.Timer(effective_timeout, _on_wall_timeout)
    wall_timer.daemon = True

    stderr_chunks: List[bytes] = []

    def _drain_stderr(watchdog_ref: _runner_shared.StallWatchdog) -> None:
        stream = getattr(proc, "stderr", None)
        if stream is None:
            return
        try:
            with stderr_path.open("wb") as err_fh:
                while True:
                    chunk = stream.readline()
                    if not chunk:
                        break
                    data_bytes = (
                        chunk
                        if isinstance(chunk, bytes)
                        else str(chunk).encode("utf-8")
                    )
                    err_fh.write(data_bytes)
                    err_fh.flush()
                    stderr_chunks.append(data_bytes)
                    watchdog_ref.touch()
        except Exception:
            pass

    observer: Any
    if runner == "oc":
        observer = _stall_progress.SubagentProgressObserver(
            log_path=log_path, start_at_end=True
        )
    else:
        observer = _stall_progress.AgyTranscriptProgressObserver(
            session_log_path=log_path, start_at_end=True
        )

    watchdog = _runner_shared.StallWatchdog(
        proc,
        timeout=stall_timeout,
        reaper=_host_reaper,
    )
    poller = _stall_progress.ProgressPoller(
        observer,
        touch_callbacks=(watchdog.touch,),
        interval=1.0,
        name=f"aw-synth-progress-{request.dispatch_id}",
    )

    stderr_thread: Optional[threading.Thread] = None
    try:
        wall_timer.start()
        with watchdog, poller:
            if getattr(proc, "stderr", None) is not None:
                stderr_thread = threading.Thread(
                    target=_drain_stderr,
                    args=(watchdog,),
                    daemon=True,
                    name=f"aw-synth-stderr-{request.dispatch_id}",
                )
                stderr_thread.start()

            stdout_stream = getattr(proc, "stdout", None)
            with log_path.open("wb") as log_fh:
                if stdout_stream is not None:
                    while True:
                        line = stdout_stream.readline()
                        if not line:
                            break
                        raw = (
                            line
                            if isinstance(line, bytes)
                            else str(line).encode("utf-8")
                        )
                        log_fh.write(raw)
                        log_fh.flush()
                        watchdog.touch()
            exit_code = proc.wait()
    finally:
        wall_timer.cancel()
        interrupt_ctrl.unregister(request.dispatch_id)
        if stderr_thread is not None:
            stderr_thread.join(timeout=2.0)

    exit_t = clock_fn()
    dispatch_s = max(0.0, exit_t - launch_t)
    raw_log_sha = _synth_state.sha256_file(log_path) if log_path.is_file() else None
    stderr_text = b"".join(stderr_chunks).decode("utf-8", errors="replace")

    # Extract metrics regardless of pass/fail (R-89)
    cost_val, tokens_val = extract_dispatch_metrics(log_path)

    # Observe host identity (E-02.2, R-71)
    identity_obs = observe_dispatch_identity(
        runner,
        log_path=log_path,
        requested_model=request.model,
        requested_variant=request.variant,
        oc_bin=oc_bin,
        oc_export_launcher=oc_export_launcher,
        repo_root=repo_root,
    )

    # Persist captured session_id strictly in private launch.json
    if identity_obs.session_id:
        _write_private_launch_record(
            run_dir,
            request=request,
            attempt=attempt,
            pid=proc_pid,
            start_token=start_token,
            worktree_path=worktree_path,
            isolation=built.isolation,
            session_id=identity_obs.session_id,
        )

    # Check worktree modifications and staged-input integrity (R-81, AC-44, AC-72)
    wt_modified, _wt_lines = check_worktree_modifications(
        worktree_path, dispatch_id=request.dispatch_id
    )
    if wt_modified:
        warnings.append("worktree-modified")
    if check_inputs_modified(staged.worktree_inputs_dir, staged.manifest_sha256):
        warnings.append("inputs-modified")

    # Interrupted via SIGINT takes precedence over exit classification
    if interrupt_ctrl.interrupted:
        done_t = clock_fn()
        return (
            "interrupted",
            exit_code,
            None,
            identity_obs,
            queue_wait_s,
            dispatch_s,
            max(0.0, done_t - exit_t),
            tokens_val,
            cost_val,
            raw_log_sha,
            warnings,
            None,
            None,
        )

    # Stall or wall-clock timeout classification
    if watchdog.stalled:
        done_t = clock_fn()
        return (
            "failed",
            exit_code,
            "stall",
            identity_obs,
            queue_wait_s,
            dispatch_s,
            max(0.0, done_t - exit_t),
            tokens_val,
            cost_val,
            raw_log_sha,
            warnings,
            None,
            None,
        )

    if timed_out_event.is_set():
        done_t = clock_fn()
        return (
            "failed",
            exit_code,
            "timeout",
            identity_obs,
            queue_wait_s,
            dispatch_s,
            max(0.0, done_t - exit_t),
            tokens_val,
            cost_val,
            raw_log_sha,
            warnings,
            None,
            None,
        )

    # Nonzero exit code -> scan_last_host_error + stderr fallback
    if exit_code != 0:
        f_class = classify_nonzero_exit(log_path, stderr_text=stderr_text)
        done_t = clock_fn()
        return (
            "failed",
            exit_code,
            f_class,
            identity_obs,
            queue_wait_s,
            dispatch_s,
            max(0.0, done_t - exit_t),
            tokens_val,
            cost_val,
            raw_log_sha,
            warnings,
            None,
            None,
        )

    # Identity mismatch fails the dispatch with zero retries and stops the run (R-71, AC-41)
    if identity_obs.identity_class == "mismatch":
        done_t = clock_fn()
        return (
            "failed",
            exit_code,
            "identity-mismatch",
            identity_obs,
            queue_wait_s,
            dispatch_s,
            max(0.0, done_t - exit_t),
            tokens_val,
            cost_val,
            raw_log_sha,
            warnings,
            None,
            None,
        )

    # Copy outbox safely (non-symlink-following) BEFORE reading any output file (R-81)
    try:
        copied_outbox, _copied_files = copy_outbox_safely(
            staged.worktree_outbox_dir, run_outbox_dir
        )
    except SynthDispatchError as exc:
        f_class = exc.code if exc.code in FAILURE_CLASS_SET else "malformed"
        done_t = clock_fn()
        return (
            "failed",
            exit_code,
            f_class,
            identity_obs,
            queue_wait_s,
            dispatch_s,
            max(0.0, done_t - exit_t),
            tokens_val,
            cost_val,
            raw_log_sha,
            warnings,
            None,
            None,
        )

    validated_outcome: Optional[_synth_outcome.ValidatedOutcome] = None
    if request.validate_outcome:
        try:
            validated_outcome = _synth_outcome.validate_outcome_file(
                copied_outbox,
                expected_run=request.run_id,
                expected_dispatch=request.dispatch_id,
                expected_stage=request.stage,
                expected_input_digest=request.input_digest,
                open_material_finding_ids=request.open_material_finding_ids,
            )
            if post_outcome_validator is not None:
                post_outcome_validator(validated_outcome, request, copied_outbox)
        except _synth_config.SynthConfigError as exc:
            f_class = exc.code if exc.code in FAILURE_CLASS_SET else "malformed"
            done_t = clock_fn()
            return (
                "failed",
                exit_code,
                f_class,
                identity_obs,
                queue_wait_s,
                dispatch_s,
                max(0.0, done_t - exit_t),
                tokens_val,
                cost_val,
                raw_log_sha,
                warnings,
                None,
                copied_outbox,
            )

    done_t = clock_fn()
    return (
        "finished",
        exit_code,
        None,
        identity_obs,
        queue_wait_s,
        dispatch_s,
        max(0.0, done_t - exit_t),
        tokens_val,
        cost_val,
        raw_log_sha,
        warnings,
        validated_outcome,
        copied_outbox,
    )


def run_dispatch(
    repo_root: Path,
    run_dir: Path,
    request: DispatchRequest,
    *,
    companion_dir: Optional[Path] = None,
    dispatch_counter: Optional[DispatchCounter] = None,
    oc_bin: str = "opencode",
    agy_bin: str = "agy",
    base_env: Optional[Mapping[str, str]] = None,
    subprocess_launcher: Optional[ProcessLauncher] = None,
    oc_export_launcher: Optional[Callable[..., Any]] = None,
    clock_fn: Optional[ClockFn] = None,
    sleep_fn: Optional[SleepFn] = None,
    start_token_fn: Optional[StartTokenFn] = None,
    post_outcome_validator: Optional[PostOutcomeValidator] = None,
    interrupt_controller: Optional[InterruptController] = None,
    install_sigint_handler: bool = True,
    state_lock: Optional[threading.Lock] = None,
) -> DispatchResult:
    """Execute one synth participant dispatch with worktree isolation, monitoring, and retries."""
    repo = Path(repo_root)
    rdir = Path(run_dir)
    clock = clock_fn or time.monotonic
    sleeper = sleep_fn or time.sleep
    launcher = subprocess_launcher or _default_subprocess_launcher
    token_fn = start_token_fn or _worktree_lease._process_start_token

    validate_safe_token(request.run_id, "run_id")
    validate_safe_token(request.dispatch_id, "dispatch_id")
    validate_safe_token(request.participant, "participant")
    validate_safe_token(request.stage, "stage")
    if request.retry_budget < 0:
        raise SynthDispatchError(
            "invalid-retry-budget",
            f"retry_budget must be >= 0 (got {request.retry_budget!r})",
            exit_code=2,
        )

    enqueue_t = clock()

    # Build prompt staging payload first and validate launch BEFORE creating worktrees or spawning
    prompt_fname = _validate_relative_file_path(
        request.prompt_filename, field_name="prompt_filename"
    ).as_posix()
    prompt_sha256 = _synth_state.sha256_text(request.prompt_text)
    prompt_rel_path = f"{SYNTH_INPUTS_SUBDIR}/{request.dispatch_id}/{prompt_fname}"

    built = build_dispatch_launch(
        request,
        prompt_rel_path=prompt_rel_path,
        prompt_sha256=prompt_sha256,
        oc_bin=oc_bin,
        agy_bin=agy_bin,
        base_env=base_env,
    )

    # Record requested identity strictly in gitignored <run_dir>/dispatches/<did>/request.json
    _write_private_request_record(rdir, request, built)

    # Prepare detached worktree once (reused across retries of this stage attempt, R-81)
    wt_path = ensure_dispatch_worktree(
        repo,
        run_id=request.run_id,
        label=request.participant,
        stage=request.stage,
        source_commit=request.source_commit,
    )

    # Combine caller input_files with the prompt file (for oc --file and companion reference)
    staged_files: Dict[str, Union[str, bytes]] = dict(request.input_files)
    staged_files.setdefault(prompt_fname, request.prompt_text)

    own_ctrl = interrupt_controller is None
    ctrl = (
        interrupt_controller
        if interrupt_controller is not None
        else InterruptController(install_signal=install_sigint_handler)
    )

    backoff_sleeps: List[float] = []
    attempts = 0
    max_attempts = 1 + int(request.retry_budget)

    last_status = "failed"
    last_exit_code: Optional[int] = None
    last_failure_class: Optional[str] = None
    last_identity = IdentityObservation(identity_class="unobservable", observed=None)
    last_queue_wait_s = 0.0
    last_dispatch_s = 0.0
    last_validation_s = 0.0
    last_tokens: Any = "unknown"
    last_cost: Any = "unknown"
    last_log_sha: Optional[str] = None
    last_warnings: List[str] = []
    last_outcome: Optional[_synth_outcome.ValidatedOutcome] = None
    last_outbox: Optional[Path] = None
    run_state_after: Optional[str] = None
    waiting_reason_after: Optional[str] = None

    ctrl_cm: Any = ctrl if own_ctrl else contextlib.nullcontext(ctrl)
    try:
        with ctrl_cm:
            for attempt_num in range(1, max_attempts + 1):
                # Check cancel request or SIGINT before starting each attempt/retry
                if ctrl.interrupted:
                    last_status = "interrupted"
                    run_state_after = "interrupted"
                    break
                if _synth_state.read_cancel_request(rdir) is not None:
                    last_status = "cancelled"
                    run_state_after = "cancelled"
                    break

                # Decrement shared dispatch counter on EVERY attempt and retry (R-37)
                if dispatch_counter is not None and not dispatch_counter.try_consume():
                    last_status = "capped"
                    run_state_after = "capped"
                    waiting_reason_after = "max-dispatches"
                    _record_run_waiting_or_state(
                        rdir,
                        "capped",
                        reason="max-dispatches",
                        extra_event={"dispatch_id": request.dispatch_id},
                        run_id=request.run_id,
                        companion_dir=companion_dir,
                        repo_root=repo,
                        state_lock=state_lock,
                    )
                    break

                attempts = attempt_num
                staged = stage_dispatch_inputs(
                    rdir, wt_path, request.dispatch_id, staged_files
                )
                attempt_enqueue_t = enqueue_t if attempt_num == 1 else clock()

                (
                    status,
                    exit_code,
                    failure_class,
                    identity_obs,
                    queue_wait_s,
                    dispatch_s,
                    validation_s,
                    tokens_val,
                    cost_val,
                    raw_log_sha,
                    attempt_warnings,
                    validated_outcome,
                    copied_outbox,
                ) = _execute_single_attempt(
                    repo_root=repo,
                    run_dir=rdir,
                    request=request,
                    built=built,
                    worktree_path=wt_path,
                    staged=staged,
                    attempt=attempt_num,
                    enqueue_t=attempt_enqueue_t,
                    companion_dir=companion_dir,
                    subprocess_launcher=launcher,
                    oc_bin=oc_bin,
                    oc_export_launcher=oc_export_launcher,
                    clock_fn=clock,
                    start_token_fn=token_fn,
                    interrupt_ctrl=ctrl,
                    post_outcome_validator=post_outcome_validator,
                    state_lock=state_lock,
                )

                last_status = status
                last_exit_code = exit_code
                last_failure_class = failure_class
                last_identity = identity_obs
                last_queue_wait_s = queue_wait_s
                last_dispatch_s = dispatch_s
                last_validation_s = validation_s
                last_tokens = tokens_val
                last_cost = cost_val
                last_log_sha = raw_log_sha
                last_warnings = list(attempt_warnings)
                last_outcome = validated_outcome
                last_outbox = copied_outbox

                # Record attempt completion event
                _append_event_safe(
                    rdir,
                    "dispatch-finished",
                    {
                        "dispatch_id": request.dispatch_id,
                        "stage": request.stage,
                        "participant": request.participant,
                        "attempt": attempt_num,
                        "status": status,
                        "exit_code": exit_code,
                        "failure_class": failure_class,
                        "observed": identity_obs.observed,
                        "identity_class": identity_obs.identity_class,
                        "isolation": built.isolation,
                        "warnings": list(attempt_warnings),
                        "queue_wait_s": round(queue_wait_s, 6),
                        "dispatch_s": round(dispatch_s, 6),
                        "validation_s": round(validation_s, 6),
                    },
                    run_id=request.run_id,
                    companion_dir=companion_dir,
                    repo_root=repo,
                    state_lock=state_lock,
                )

                if status == "finished":
                    _update_state_queue_safe(
                        rdir,
                        request=request,
                        status="finished",
                        attempt=attempt_num,
                        state_lock=state_lock,
                    )
                    break

                if status == "interrupted" or ctrl.interrupted:
                    last_status = "interrupted"
                    run_state_after = "interrupted"
                    _update_state_queue_safe(
                        rdir,
                        request=request,
                        status="interrupted",
                        attempt=attempt_num,
                        run_state="interrupted",
                        state_lock=state_lock,
                    )
                    if own_ctrl:
                        _record_run_waiting_or_state(
                            rdir,
                            "interrupted",
                            reason="sigint",
                            extra_event={"dispatch_id": request.dispatch_id},
                            run_id=request.run_id,
                            companion_dir=companion_dir,
                            repo_root=repo,
                            state_lock=state_lock,
                        )
                        _append_event_safe(
                            rdir,
                            "interrupted",
                            {
                                "reason": "sigint",
                                "dispatch_id": request.dispatch_id,
                                "sigint_count": ctrl.sigint_count,
                            },
                            run_id=request.run_id,
                            companion_dir=companion_dir,
                            repo_root=repo,
                            state_lock=state_lock,
                        )
                    break

                # Non-retryable stop reasons
                if failure_class == "identity-mismatch":
                    run_state_after = "waiting-for-human"
                    waiting_reason_after = "identity-mismatch"
                    _update_state_queue_safe(
                        rdir,
                        request=request,
                        status="failed",
                        attempt=attempt_num,
                        run_state="waiting-for-human",
                        state_lock=state_lock,
                    )
                    _record_run_waiting_or_state(
                        rdir,
                        "waiting-for-human",
                        reason="identity-mismatch",
                        extra_event={
                            "dispatch_id": request.dispatch_id,
                            "observed": identity_obs.observed,
                        },
                        run_id=request.run_id,
                        companion_dir=companion_dir,
                        repo_root=repo,
                        state_lock=state_lock,
                    )
                    break

                if failure_class == "leak-detected":
                    run_state_after = "waiting-for-human"
                    waiting_reason_after = "leak-detected"
                    _update_state_queue_safe(
                        rdir,
                        request=request,
                        status="failed",
                        attempt=attempt_num,
                        run_state="waiting-for-human",
                        state_lock=state_lock,
                    )
                    _record_run_waiting_or_state(
                        rdir,
                        "waiting-for-human",
                        reason="leak-detected",
                        extra_event={"dispatch_id": request.dispatch_id},
                        run_id=request.run_id,
                        companion_dir=companion_dir,
                        repo_root=repo,
                        state_lock=state_lock,
                    )
                    break

                if failure_class is None or not is_failure_retryable(failure_class):
                    _update_state_queue_safe(
                        rdir,
                        request=request,
                        status="failed",
                        attempt=attempt_num,
                        state_lock=state_lock,
                    )
                    break

                # Retry if budget remains and no cancel/SIGINT occurred
                if attempt_num < max_attempts:
                    if ctrl.interrupted:
                        last_status = "interrupted"
                        run_state_after = "interrupted"
                        break
                    if _synth_state.read_cancel_request(rdir) is not None:
                        last_status = "cancelled"
                        run_state_after = "cancelled"
                        break
                    # Check dispatch counter before sleeping for a retry that cannot run
                    if dispatch_counter is not None and dispatch_counter.remaining <= 0:
                        last_status = "capped"
                        run_state_after = "capped"
                        waiting_reason_after = "max-dispatches"
                        _record_run_waiting_or_state(
                            rdir,
                            "capped",
                            reason="max-dispatches",
                            extra_event={"dispatch_id": request.dispatch_id},
                            run_id=request.run_id,
                            companion_dir=companion_dir,
                            repo_root=repo,
                            state_lock=state_lock,
                        )
                        break
                    delay = backoff_seconds_for_retry(attempt_num, failure_class)
                    backoff_sleeps.append(delay)
                    if sleep_fn is not None:
                        sleeper(delay)
                    else:
                        deadline = time.monotonic() + delay
                        while not ctrl.interrupted:
                            if _synth_state.read_cancel_request(rdir) is not None:
                                break
                            rem = deadline - time.monotonic()
                            if rem <= 0:
                                break
                            ctrl._interrupted.wait(timeout=min(0.25, rem))
                        if ctrl.interrupted:
                            last_status = "interrupted"
                            run_state_after = "interrupted"
                            _update_state_queue_safe(
                                rdir,
                                request=request,
                                status="interrupted",
                                attempt=attempt_num,
                                run_state="interrupted",
                                state_lock=state_lock,
                            )
                            if own_ctrl:
                                _record_run_waiting_or_state(
                                    rdir,
                                    "interrupted",
                                    reason="sigint",
                                    extra_event={"dispatch_id": request.dispatch_id},
                                    run_id=request.run_id,
                                    companion_dir=companion_dir,
                                    repo_root=repo,
                                    state_lock=state_lock,
                                )
                                _append_event_safe(
                                    rdir,
                                    "interrupted",
                                    {
                                        "reason": "sigint",
                                        "dispatch_id": request.dispatch_id,
                                        "sigint_count": ctrl.sigint_count,
                                    },
                                    run_id=request.run_id,
                                    companion_dir=companion_dir,
                                    repo_root=repo,
                                    state_lock=state_lock,
                                )
                            break
                        if _synth_state.read_cancel_request(rdir) is not None:
                            last_status = "cancelled"
                            run_state_after = "cancelled"
                            break
                else:
                    _update_state_queue_safe(
                        rdir,
                        request=request,
                        status="failed",
                        attempt=attempt_num,
                        state_lock=state_lock,
                    )
    finally:
        if request.remove_worktree_on_finish:
            with contextlib.suppress(Exception):
                remove_dispatch_worktree(repo, wt_path, prune=True)

    summary = _build_dispatch_summary(
        run_id=request.run_id,
        dispatch_id=request.dispatch_id,
        stage=request.stage,
        participant=request.participant,
        status=last_status,
        attempt=max(1, attempts),
        sanitized_argv=built.sanitized_argv,
        exit_code=last_exit_code,
        queue_wait_s=last_queue_wait_s,
        dispatch_s=last_dispatch_s,
        validation_s=last_validation_s,
        observed=last_identity.observed,
        identity_class=last_identity.identity_class,
        isolation=built.isolation,
        failure_class=last_failure_class,
        tokens=last_tokens,
        cost=last_cost,
        raw_log_sha256=last_log_sha,
        prompt_path=prompt_rel_path,
        prompt_sha256=prompt_sha256,
        input_digest=request.input_digest,
        id6=request.id6,
        warnings=last_warnings,
        repo_root=repo,
    )
    persisted_summary = _persist_dispatch_summary(
        rdir,
        request.dispatch_id,
        summary,
        companion_dir=companion_dir,
        repo_root=repo,
    )

    return DispatchResult(
        dispatch_id=request.dispatch_id,
        stage=request.stage,
        participant=request.participant,
        status=last_status,
        attempts=attempts,
        exit_code=last_exit_code,
        failure_class=last_failure_class,
        identity_class=last_identity.identity_class,
        observed=last_identity.observed,
        isolation=built.isolation,
        queue_wait_s=last_queue_wait_s,
        dispatch_s=last_dispatch_s,
        validation_s=last_validation_s,
        tokens=last_tokens,
        cost=last_cost,
        raw_log_sha256=last_log_sha,
        warnings=tuple(last_warnings),
        backoff_sleeps=tuple(backoff_sleeps),
        outcome=last_outcome,
        summary=persisted_summary,
        run_state=run_state_after,
        waiting_reason=waiting_reason_after,
        worktree_path=None if request.remove_worktree_on_finish else wt_path,
        outbox_dir=last_outbox,
    )


# ==================================================================================================
# 10. Bounded-concurrency batch runner with cancel polling and SIGINT (E-02.4, E-03.3)
# ==================================================================================================


def run_dispatch_batch(
    repo_root: Path,
    run_dir: Path,
    requests: Sequence[DispatchRequest],
    *,
    concurrency: int = 1,
    companion_dir: Optional[Path] = None,
    dispatch_counter: Optional[DispatchCounter] = None,
    oc_bin: str = "opencode",
    agy_bin: str = "agy",
    base_env: Optional[Mapping[str, str]] = None,
    subprocess_launcher: Optional[ProcessLauncher] = None,
    oc_export_launcher: Optional[Callable[..., Any]] = None,
    clock_fn: Optional[ClockFn] = None,
    sleep_fn: Optional[SleepFn] = None,
    start_token_fn: Optional[StartTokenFn] = None,
    post_outcome_validator: Optional[PostOutcomeValidator] = None,
    install_sigint_handler: bool = True,
    verify_generation_parity: bool = True,
) -> DispatchBatchResult:
    """Execute a batch of dispatches enforcing ``--concurrency`` (1..8), cancel polling, and SIGINT."""
    if (
        isinstance(concurrency, bool)
        or not isinstance(concurrency, int)
        or concurrency < CONCURRENCY_MIN
        or concurrency > CONCURRENCY_MAX
    ):
        raise SynthDispatchError(
            "invalid-concurrency",
            f"concurrency must be between {CONCURRENCY_MIN} and {CONCURRENCY_MAX} "
            f"(got {concurrency!r})",
            exit_code=2,
        )

    req_list = list(requests)
    if (
        verify_generation_parity
        and req_list
        and all(r.stage in ("generate-spec", "generate-research") for r in req_list)
    ):
        assert_identical_generation_inputs(req_list)

    repo = Path(repo_root)
    rdir = Path(run_dir)
    state_lock = threading.Lock()
    stop_queuing = threading.Event()
    cancelled = False
    capped = False
    waiting_reason: Optional[str] = None
    results_by_idx: Dict[int, DispatchResult] = {}

    with InterruptController(install_signal=install_sigint_handler) as ctrl:

        def _worker(
            idx: int, req: DispatchRequest
        ) -> Tuple[int, Optional[DispatchResult]]:
            if ctrl.interrupted or stop_queuing.is_set():
                return idx, None
            if _synth_state.read_cancel_request(rdir) is not None:
                stop_queuing.set()
                return idx, None
            res = run_dispatch(
                repo,
                rdir,
                req,
                companion_dir=companion_dir,
                dispatch_counter=dispatch_counter,
                oc_bin=oc_bin,
                agy_bin=agy_bin,
                base_env=base_env,
                subprocess_launcher=subprocess_launcher,
                oc_export_launcher=oc_export_launcher,
                clock_fn=clock_fn,
                sleep_fn=sleep_fn,
                start_token_fn=start_token_fn,
                post_outcome_validator=post_outcome_validator,
                interrupt_controller=ctrl,
                install_sigint_handler=False,
                state_lock=state_lock,
            )
            if res.status in (
                "interrupted",
                "cancelled",
                "capped",
            ) or res.waiting_reason in (
                "identity-mismatch",
                "leak-detected",
            ):
                stop_queuing.set()
            return idx, res

        if concurrency == 1:
            for idx, req in enumerate(req_list):
                if ctrl.interrupted or stop_queuing.is_set():
                    break
                if _synth_state.read_cancel_request(rdir) is not None:
                    cancelled = True
                    stop_queuing.set()
                    break
                _, res = _worker(idx, req)
                if res is not None:
                    results_by_idx[idx] = res
                    if res.status == "cancelled":
                        cancelled = True
                    elif res.status == "capped":
                        capped = True
                    if res.waiting_reason and waiting_reason is None:
                        waiting_reason = res.waiting_reason
        else:
            # Submit incrementally up to concurrency slots so stop_queuing / cancel / SIGINT
            # halts submission of queued items immediately.
            with concurrent.futures.ThreadPoolExecutor(
                max_workers=concurrency, thread_name_prefix="aw-synth-dispatch"
            ) as pool:
                in_flight: Dict[
                    concurrent.futures.Future[Tuple[int, Optional[DispatchResult]]], int
                ] = {}
                next_idx = 0

                def _fill_slots() -> None:
                    nonlocal next_idx, cancelled
                    while (
                        next_idx < len(req_list)
                        and len(in_flight) < concurrency
                        and not ctrl.interrupted
                        and not stop_queuing.is_set()
                    ):
                        if _synth_state.read_cancel_request(rdir) is not None:
                            cancelled = True
                            stop_queuing.set()
                            ctrl.terminate_all_gracefully()
                            break
                        fut = pool.submit(_worker, next_idx, req_list[next_idx])
                        in_flight[fut] = next_idx
                        next_idx += 1

                _fill_slots()
                while in_flight:
                    done, _pending = concurrent.futures.wait(
                        in_flight.keys(),
                        timeout=0.1,
                        return_when=concurrent.futures.FIRST_COMPLETED,
                    )
                    if (
                        _synth_state.read_cancel_request(rdir) is not None
                        and not cancelled
                    ):
                        cancelled = True
                        stop_queuing.set()
                        ctrl.terminate_all_gracefully()
                    for fut in done:
                        in_flight.pop(fut, None)
                        idx, res = fut.result()
                        if res is not None:
                            results_by_idx[idx] = res
                            if res.status == "cancelled":
                                cancelled = True
                            elif res.status == "capped":
                                capped = True
                            if res.waiting_reason and waiting_reason is None:
                                waiting_reason = res.waiting_reason
                    _fill_slots()

        interrupted = ctrl.interrupted
        if interrupted:
            terminated_dids = [
                r.dispatch_id
                for _, r in sorted(results_by_idx.items())
                if r.status == "interrupted"
            ]
            run_id_val = req_list[0].run_id if req_list else rdir.name
            _record_run_waiting_or_state(
                rdir,
                "interrupted",
                reason="sigint",
                extra_event={"terminated_dispatches": terminated_dids},
                run_id=run_id_val,
                companion_dir=companion_dir,
                repo_root=repo,
                state_lock=state_lock,
            )
            _append_event_safe(
                rdir,
                "interrupted",
                {
                    "reason": "sigint",
                    "terminated_dispatches": terminated_dids,
                    "sigint_count": ctrl.sigint_count,
                },
                run_id=run_id_val,
                companion_dir=companion_dir,
                repo_root=repo,
                state_lock=state_lock,
            )

    ordered_results = tuple(results_by_idx[i] for i in sorted(results_by_idx))
    totals = summarize_dispatch_metrics([r.summary for r in ordered_results])

    if interrupted or cancelled or capped or waiting_reason is not None:
        exit_code = 1
    elif len(ordered_results) != len(req_list) or any(
        not r.ok for r in ordered_results
    ):
        exit_code = 1
    else:
        exit_code = 0

    return DispatchBatchResult(
        results=ordered_results,
        exit_code=exit_code,
        interrupted=interrupted,
        cancelled=cancelled,
        capped=capped,
        waiting_reason=waiting_reason,
        totals=totals,
    )


# ==================================================================================================
# 11. Interrupted-dispatch reconciliation & unknown-outcome recovery (E-03.4, R-86, R-86a, AC-91)
# ==================================================================================================


def default_host_session_probe(host: str, session_id: Optional[str]) -> str:
    """Release-1 host session probe defaulting to ``cannot-say`` for oc and agy (R-86a)."""
    _ = host, session_id
    return "cannot-say"


def is_dispatch_process_alive(
    pid: Optional[int],
    recorded_start_token: Optional[str],
    *,
    pid_alive_fn: Optional[PidAliveFn] = None,
    start_token_fn: Optional[StartTokenFn] = None,
) -> bool:
    """Return True only when ``pid`` is alive AND its start token matches (PID-reuse safe)."""
    if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
        return False
    alive_probe = pid_alive_fn or _platform_lock.pid_alive
    if alive_probe(pid) is not True:
        return False
    if recorded_start_token is None or not str(recorded_start_token).strip():
        return False
    token_probe = start_token_fn or _worktree_lease._process_start_token
    current_token = token_probe(pid)
    if current_token is None:
        return False
    return str(current_token) == str(recorded_start_token)


def _load_dispatch_context(
    run_dir: Path,
    dispatch_id: str,
    replayed_dispatch: Mapping[str, Any],
) -> Dict[str, Any]:
    rdir = Path(run_dir)
    ddir = _dispatch_dir(rdir, dispatch_id)
    launch_doc = _read_json_if_dict(ddir / "launch.json") or {}
    req_doc = _read_json_if_dict(ddir / "request.json") or {}
    requested_sub = (
        req_doc.get("requested") if isinstance(req_doc.get("requested"), dict) else {}
    )

    queue_entry: Dict[str, Any] = {}
    if (rdir / _synth_state.STATE_FILENAME).is_file():
        with contextlib.suppress(_synth_state.SynthStateError):
            st = _synth_state.load_run_state(rdir)
            for item in st.get("queue") or []:
                if isinstance(item, dict) and item.get("dispatch_id") == dispatch_id:
                    queue_entry = item
                    break

    def _first(*vals: Any) -> Any:
        for v in vals:
            if v is not None and v != "":
                return v
        return None

    return {
        "run_id": _first(
            launch_doc.get("run_id"),
            req_doc.get("run_id"),
            rdir.name,
        ),
        "dispatch_id": dispatch_id,
        "stage": _first(
            launch_doc.get("stage"),
            req_doc.get("stage"),
            replayed_dispatch.get("stage"),
            queue_entry.get("stage"),
        ),
        "participant": _first(
            launch_doc.get("participant"),
            req_doc.get("participant"),
            replayed_dispatch.get("participant"),
            queue_entry.get("participant"),
        ),
        "runner": _first(
            launch_doc.get("runner"),
            requested_sub.get("runner"),
            replayed_dispatch.get("runner"),
            "oc",
        ),
        "attempt": int(
            _first(
                launch_doc.get("attempt"),
                replayed_dispatch.get("attempt"),
                queue_entry.get("attempt"),
                1,
            )
        ),
        "pid": _first(
            launch_doc.get("pid"),
            queue_entry.get("pid"),
            replayed_dispatch.get("pid"),
        ),
        "start_token": _first(
            launch_doc.get("start_token"),
            queue_entry.get("start_token"),
            replayed_dispatch.get("start_token"),
        ),
        "session_id": _first(
            launch_doc.get("session_id"),
            replayed_dispatch.get("session_id"),
        ),
        "input_digest": _first(
            launch_doc.get("input_digest"),
            req_doc.get("input_digest"),
            replayed_dispatch.get("input_digest"),
        ),
        "worktree_path": _first(
            launch_doc.get("worktree_path"),
            replayed_dispatch.get("worktree_path"),
        ),
        "isolation": _first(
            launch_doc.get("isolation"),
            requested_sub.get("isolation"),
            replayed_dispatch.get("isolation"),
            ISOLATION_ENFORCED,
        ),
    }


def _find_interrupted_and_unknown_dispatches(
    run_dir: Path,
) -> Tuple[str, Dict[str, Dict[str, Any]], List[str], List[str]]:
    """Inspect ``events.jsonl`` for dispatches in ``launched`` (no finish) or ``unknown-outcome``."""
    rdir = Path(run_dir)
    replayed = _synth_state.replay_run_state(rdir, fail_closed_state=True)
    if not replayed.valid:
        raise SynthDispatchError(
            "corrupt-event-log",
            f"cannot reconcile dispatches from corrupt event log: {replayed.error}",
            exit_code=2,
        )

    valid, events, _err = _synth_state.verify_event_log(
        rdir / _synth_state.EVENTS_FILENAME
    )
    if not valid:
        raise SynthDispatchError(
            "corrupt-event-log",
            "cannot reconcile dispatches from corrupt event log",
            exit_code=2,
        )

    # Track per-dispatch lifecycle directly from ordered events
    status_by_did: Dict[str, str] = {}
    info_by_did: Dict[str, Dict[str, Any]] = {}
    for ev in events:
        name = ev.get("event")
        data = ev.get("data") if isinstance(ev.get("data"), dict) else {}
        did = data.get("dispatch_id")
        if not isinstance(did, str) or not did:
            continue
        cur = info_by_did.setdefault(did, {"dispatch_id": did})
        cur.update(data)
        if name in ("dispatch-launched", "launched"):
            status_by_did[did] = "launched"
        elif name in ("dispatch-finished", "finished"):
            st = str(data.get("status") or "finished")
            status_by_did[did] = st
        elif name in ("dispatch-recovered", "recovered-output"):
            status_by_did[did] = "recovered-output"
        elif name in ("dispatch-abandoned", "abandoned"):
            status_by_did[did] = "abandoned"
        elif name == "unknown-outcome":
            status_by_did[did] = "unknown-outcome"
        elif name == "lost":
            status_by_did[did] = "lost"

    launched_open: List[str] = []
    already_unknown: List[str] = []
    for did in sorted(status_by_did):
        st = status_by_did[did]
        if st == "launched":
            launched_open.append(did)
        elif st == "unknown-outcome":
            already_unknown.append(did)

    return replayed.run_id, info_by_did, launched_open, already_unknown


def require_no_unknown_outcome(run_dir: Path) -> None:
    """Refuse bare resume with exit 2 ``unknown-outcome-unresolved`` when any dispatch is unresolved."""
    _, _, _, already_unknown = _find_interrupted_and_unknown_dispatches(run_dir)
    if already_unknown:
        raise SynthDispatchError(
            "unknown-outcome-unresolved",
            f"dispatch(es) awaiting human decision before resume: {', '.join(already_unknown)}; "
            "resolve with --recover-result or --abandon-attempt --by-human",
            exit_code=2,
            detail={"dispatches": already_unknown},
        )


def _try_validate_existing_outbox(
    run_dir: Path,
    ctx: Mapping[str, Any],
    *,
    open_material_finding_ids: Optional[Sequence[str]] = None,
) -> Optional[_synth_outcome.ValidatedOutcome]:
    did = str(ctx["dispatch_id"])
    stage = ctx.get("stage")
    input_digest = ctx.get("input_digest")
    run_id = str(ctx.get("run_id") or Path(run_dir).name)
    if not stage or not input_digest:
        return None

    run_outbox = _dispatch_dir(run_dir, did) / "outbox"
    if (run_outbox / "outcome.json").is_file():
        with contextlib.suppress(_synth_outcome.SynthOutcomeError):
            return _synth_outcome.validate_outcome_file(
                run_outbox,
                expected_run=run_id,
                expected_dispatch=did,
                expected_stage=str(stage),
                expected_input_digest=str(input_digest),
                open_material_finding_ids=open_material_finding_ids,
            )

    wt_raw = ctx.get("worktree_path")
    if isinstance(wt_raw, str) and wt_raw.strip():
        wt_outbox = Path(wt_raw) / OUTBOX_SUBDIR / did
        if wt_outbox.is_dir() and not wt_outbox.is_symlink():
            with contextlib.suppress(
                SynthDispatchError, _synth_outcome.SynthOutcomeError
            ):
                copied, _ = copy_outbox_safely(wt_outbox, run_outbox)
                if (copied / "outcome.json").is_file():
                    return _synth_outcome.validate_outcome_file(
                        copied,
                        expected_run=run_id,
                        expected_dispatch=did,
                        expected_stage=str(stage),
                        expected_input_digest=str(input_digest),
                        open_material_finding_ids=open_material_finding_ids,
                    )
    return None


def reconcile_interrupted_dispatches(
    run_dir: Path,
    *,
    repo_root: Optional[Path] = None,
    companion_dir: Optional[Path] = None,
    host_session_probe: Optional[HostSessionProbe] = None,
    pid_alive_fn: Optional[PidAliveFn] = None,
    start_token_fn: Optional[StartTokenFn] = None,
    open_material_finding_ids_by_dispatch: Optional[Mapping[str, Sequence[str]]] = None,
    refuse_existing_unknown: bool = True,
) -> ReconcileResult:
    """Reconcile interrupted dispatches (``launched`` without ``finished``) per R-86 and R-86a.

    - If a dispatch is already in ``unknown-outcome`` and ``refuse_existing_unknown`` is True,
      refuses bare resume with exit 2 ``unknown-outcome-unresolved``.
    - If a ``launched`` dispatch's PID is alive with a matching start token, refuses with
      exit 2 ``dispatch-alive``.
    - If dead and the run or worktree outbox holds a valid outcome, adopts it with
      ``recovered-output`` (no relaunch).
    - If dead and outbox holds no valid outcome, queries ``host_session_probe`` (defaulting to
      ``cannot-say``): ``ended`` marks ``lost`` (consuming one retry); otherwise marks
      ``unknown-outcome`` and stops the run in ``waiting-for-human`` (``unknown-outcome``).
    """
    rdir = Path(run_dir)
    run_id, info_by_did, launched_open, already_unknown = (
        _find_interrupted_and_unknown_dispatches(rdir)
    )

    if already_unknown and refuse_existing_unknown:
        raise SynthDispatchError(
            "unknown-outcome-unresolved",
            f"dispatch(es) remain in unknown-outcome: {', '.join(already_unknown)}; "
            "resolve with decide --recover-result or --abandon-attempt --by-human",
            exit_code=2,
            detail={"dispatches": already_unknown},
        )

    probe = host_session_probe or default_host_session_probe
    recovered: List[str] = []
    lost: List[str] = []
    unknown_now: List[str] = list(already_unknown)
    recovered_outcomes: Dict[str, _synth_outcome.ValidatedOutcome] = {}

    for did in launched_open:
        ctx = _load_dispatch_context(rdir, did, info_by_did.get(did, {}))
        pid = ctx.get("pid")
        start_token = ctx.get("start_token")

        if is_dispatch_process_alive(
            pid,
            start_token,
            pid_alive_fn=pid_alive_fn,
            start_token_fn=start_token_fn,
        ):
            raise SynthDispatchError(
                "dispatch-alive",
                f"interrupted dispatch {did} process (pid={pid}) is still running",
                exit_code=2,
                detail={"dispatch_id": did, "pid": pid},
            )

        open_ids = (
            open_material_finding_ids_by_dispatch.get(did)
            if open_material_finding_ids_by_dispatch
            else None
        )
        valid_outcome = _try_validate_existing_outbox(
            rdir, ctx, open_material_finding_ids=open_ids
        )
        if valid_outcome is not None:
            _synth_state.append_event(
                rdir,
                "dispatch-recovered",
                {
                    "dispatch_id": did,
                    "stage": ctx.get("stage"),
                    "participant": ctx.get("participant"),
                    "status": "recovered-output",
                    "input_digest": ctx.get("input_digest"),
                },
                run_id=run_id,
                companion_dir=companion_dir,
                repo_root=repo_root,
            )
            _synth_state.append_event(
                rdir,
                "recovered-output",
                {
                    "dispatch_id": did,
                    "stage": ctx.get("stage"),
                    "participant": ctx.get("participant"),
                    "status": "recovered-output",
                },
                run_id=run_id,
                companion_dir=companion_dir,
                repo_root=repo_root,
            )
            _update_queue_status_by_did(rdir, did, "recovered-output")
            recovered.append(did)
            recovered_outcomes[did] = valid_outcome
            continue

        # Dead and no valid outbox -> query host session probe
        host_verdict = (
            str(probe(str(ctx.get("runner") or "oc"), ctx.get("session_id")) or "")
            .strip()
            .lower()
        )
        if host_verdict == "ended":
            _synth_state.append_event(
                rdir,
                "dispatch-finished",
                {
                    "dispatch_id": did,
                    "stage": ctx.get("stage"),
                    "participant": ctx.get("participant"),
                    "attempt": ctx.get("attempt", 1),
                    "status": "lost",
                    "failure_class": "nonzero-exit",
                    "reason": "host-confirmed-ended",
                },
                run_id=run_id,
                companion_dir=companion_dir,
                repo_root=repo_root,
            )
            _update_queue_status_by_did(rdir, did, "lost")
            lost.append(did)
        else:
            _synth_state.append_event(
                rdir,
                "dispatch-finished",
                {
                    "dispatch_id": did,
                    "stage": ctx.get("stage"),
                    "participant": ctx.get("participant"),
                    "attempt": ctx.get("attempt", 1),
                    "status": "unknown-outcome",
                    "reason": host_verdict or "cannot-say",
                },
                run_id=run_id,
                companion_dir=companion_dir,
                repo_root=repo_root,
            )
            _update_queue_status_by_did(
                rdir, did, "unknown-outcome", run_state="waiting-for-human"
            )
            unknown_now.append(did)

    run_state_val: Optional[str] = None
    waiting_reason_val: Optional[str] = None
    if unknown_now:
        run_state_val = "waiting-for-human"
        waiting_reason_val = "unknown-outcome"
        _record_run_waiting_or_state(
            rdir,
            "waiting-for-human",
            reason="unknown-outcome",
            extra_event={"dispatches": unknown_now},
            run_id=run_id,
            companion_dir=companion_dir,
            repo_root=repo_root,
        )

    return ReconcileResult(
        recovered_dispatches=tuple(recovered),
        lost_dispatches=tuple(lost),
        unknown_outcome_dispatches=tuple(unknown_now),
        recovered_outcomes=recovered_outcomes,
        run_state=run_state_val,
        waiting_reason=waiting_reason_val,
    )


def _update_queue_status_by_did(
    run_dir: Path,
    dispatch_id: str,
    new_status: str,
    *,
    run_state: Optional[str] = None,
) -> None:
    rdir = Path(run_dir)
    if not (rdir / _synth_state.STATE_FILENAME).is_file():
        return
    st = _synth_state.load_run_state(rdir)
    queue = list(st.get("queue") or [])
    updated = False
    for item in queue:
        if isinstance(item, dict) and item.get("dispatch_id") == dispatch_id:
            item["status"] = new_status
            updated = True
            break
    if updated or run_state is not None:
        st["queue"] = queue
        if run_state is not None:
            st["state"] = run_state
        _synth_state.write_run_state(rdir, st)


def recover_unknown_outcome(
    run_dir: Path,
    dispatch_id: str,
    result_file: Union[str, Path],
    *,
    repo_root: Optional[Path] = None,
    companion_dir: Optional[Path] = None,
    open_material_finding_ids: Optional[Sequence[str]] = None,
    scan_leaks: bool = True,
) -> RecoveredOutcomeResult:
    """Validate and adopt a recovery result file for an ``unknown-outcome`` dispatch (R-86a).

    Validates the supplied outcome file against the dispatch's ``input_digest`` and ``R-28a``
    rules via ``synth_outcome``, adopts it with event ``recovered-output`` (no relaunch), and
    clears ``waiting-for-human`` once no other ``unknown-outcome`` dispatches remain.
    """
    rdir = Path(run_dir)
    safe_did = validate_safe_token(dispatch_id, "dispatch_id")
    run_id, info_by_did, _launched, already_unknown = (
        _find_interrupted_and_unknown_dispatches(rdir)
    )
    if safe_did not in already_unknown:
        raise SynthDispatchError(
            "not-unknown-outcome",
            f"dispatch {safe_did} is not in unknown-outcome state",
            exit_code=2,
            detail={"dispatch_id": safe_did},
        )

    ctx = _load_dispatch_context(rdir, safe_did, info_by_did.get(safe_did, {}))
    stage = ctx.get("stage")
    input_digest = ctx.get("input_digest")
    if not stage or not input_digest:
        raise SynthDispatchError(
            "missing-dispatch-context",
            f"dispatch {safe_did} is missing recorded stage or input_digest for recovery",
            exit_code=2,
        )

    res_path = Path(result_file)
    if res_path.is_dir():
        src_outbox = res_path
        outcome_fname = "outcome.json"
    elif res_path.is_file():
        src_outbox = res_path.parent
        outcome_fname = res_path.name
    else:
        raise SynthDispatchError(
            "recovery-file-not-found",
            f"recovery result file does not exist: {res_path.name}",
            exit_code=2,
        )

    try:
        validated = _synth_outcome.validate_outcome_file(
            src_outbox,
            expected_run=str(ctx.get("run_id") or run_id),
            expected_dispatch=safe_did,
            expected_stage=str(stage),
            expected_input_digest=str(input_digest),
            open_material_finding_ids=open_material_finding_ids,
            outcome_filename=outcome_fname,
        )
    except _synth_outcome.SynthOutcomeError as exc:
        raise SynthDispatchError(
            exc.code,
            f"recovery result failed validation for {safe_did}: {exc.message}",
            exit_code=2,
            detail=exc.detail,
        ) from exc

    if scan_leaks and repo_root is not None:
        for doc in validated.documents:
            leaks = _synth_state.scan_text_for_leaks(
                Path(repo_root), doc.publishable_text, f"recover:{safe_did}:{doc.path}"
            )
            if leaks:
                q_path = _synth_state.quarantine_leaked_text(
                    rdir,
                    label=f"recover-{safe_did}",
                    text=doc.publishable_text,
                    findings=leaks,
                    companion_dir=companion_dir,
                    repo_root=repo_root,
                )
                raise SynthDispatchError(
                    "leak-detected",
                    f"refused recovery of {safe_did}: {len(leaks)} fail-level leak(s) "
                    f"quarantined at {q_path.name}",
                    exit_code=2,
                    detail={"dispatch_id": safe_did, "quarantine_file": q_path.name},
                )

    # Copy validated outcome and declared documents safely into <run_dir>/dispatches/<did>/outbox/
    dst_outbox = _dispatch_dir(rdir, safe_did) / "outbox"
    if dst_outbox.exists():
        shutil.rmtree(dst_outbox)
    dst_outbox.mkdir(parents=True, exist_ok=True)
    _synth_state.atomic_write_bytes(
        dst_outbox / "outcome.json",
        (src_outbox / outcome_fname).read_bytes(),
    )
    for doc in validated.documents:
        _synth_state.atomic_write_bytes(
            dst_outbox / doc.path,
            (src_outbox / doc.path).read_bytes(),
        )

    _synth_state.append_event(
        rdir,
        "dispatch-recovered",
        {
            "dispatch_id": safe_did,
            "stage": stage,
            "participant": ctx.get("participant"),
            "status": "recovered-output",
            "input_digest": input_digest,
            "documents": [d.to_dict() for d in validated.documents],
        },
        run_id=run_id,
        companion_dir=companion_dir,
        repo_root=repo_root,
    )
    _synth_state.append_event(
        rdir,
        "recovered-output",
        {
            "dispatch_id": safe_did,
            "stage": stage,
            "participant": ctx.get("participant"),
            "status": "recovered-output",
        },
        run_id=run_id,
        companion_dir=companion_dir,
        repo_root=repo_root,
    )

    remaining_unknown = [d for d in already_unknown if d != safe_did]
    next_run_state = None if remaining_unknown else "interrupted"
    _update_queue_status_by_did(
        rdir, safe_did, "recovered-output", run_state=next_run_state
    )
    if not remaining_unknown:
        _record_run_waiting_or_state(
            rdir,
            "interrupted",
            reason="unknown-outcome-resolved",
            extra_event={"dispatch_id": safe_did, "resolution": "recovered-output"},
            run_id=run_id,
            companion_dir=companion_dir,
            repo_root=repo_root,
        )

    existing_summary = (
        _read_json_if_dict(_dispatch_dir(rdir, safe_did) / "summary.json") or {}
    )
    summary = _build_dispatch_summary(
        run_id=run_id,
        dispatch_id=safe_did,
        stage=str(stage),
        participant=str(ctx.get("participant") or "unknown"),
        status="recovered-output",
        attempt=int(ctx.get("attempt", 1)),
        sanitized_argv=existing_summary.get("argv") or [],
        exit_code=existing_summary.get("exit_code"),
        queue_wait_s=float(existing_summary.get("queue_wait_s", 0.0)),
        dispatch_s=float(existing_summary.get("dispatch_s", 0.0)),
        validation_s=float(existing_summary.get("validation_s", 0.0)),
        observed=existing_summary.get("observed"),
        identity_class=existing_summary.get("identity_class") or "unobservable",
        isolation=str(ctx.get("isolation") or ISOLATION_ENFORCED),
        failure_class=None,
        tokens=existing_summary.get("tokens", "unknown"),
        cost=existing_summary.get("cost", "unknown"),
        raw_log_sha256=existing_summary.get("raw_log_sha256"),
        prompt_path=existing_summary.get("prompt_path"),
        prompt_sha256=existing_summary.get("prompt_sha256"),
        input_digest=str(input_digest),
        id6=existing_summary.get("id6"),
        warnings=existing_summary.get("warnings") or [],
        repo_root=repo_root,
    )
    persisted = _persist_dispatch_summary(
        rdir, safe_did, summary, companion_dir=companion_dir, repo_root=repo_root
    )
    return RecoveredOutcomeResult(
        dispatch_id=safe_did,
        outcome=validated,
        outbox_dir=dst_outbox,
        summary=persisted,
    )


def abandon_unknown_outcome(
    run_dir: Path,
    dispatch_id: str,
    *,
    reason: str,
    by_human: bool,
    companion_dir: Optional[Path] = None,
    repo_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Record an ``unknown-outcome`` dispatch as ``abandoned`` with explicit human attestation (R-86a).

    Exits 2 (``SynthDispatchError``) if ``not by_human`` or ``reason`` is empty. Once recorded,
    the next resume may retry the stage attempt within its retry budget.
    """
    if not by_human:
        raise SynthDispatchError(
            "human-attestation-required",
            "abandoning an unknown-outcome dispatch requires --by-human (R-86a)",
            exit_code=2,
            detail={"dispatch_id": str(dispatch_id)},
        )
    if not isinstance(reason, str) or not reason.strip():
        raise SynthDispatchError(
            "reason-required",
            "abandoning an unknown-outcome dispatch requires a non-empty --reason (R-86a)",
            exit_code=2,
            detail={"dispatch_id": str(dispatch_id)},
        )

    rdir = Path(run_dir)
    safe_did = validate_safe_token(dispatch_id, "dispatch_id")
    run_id, info_by_did, _launched, already_unknown = (
        _find_interrupted_and_unknown_dispatches(rdir)
    )
    if safe_did not in already_unknown:
        raise SynthDispatchError(
            "not-unknown-outcome",
            f"dispatch {safe_did} is not in unknown-outcome state",
            exit_code=2,
            detail={"dispatch_id": safe_did},
        )

    ctx = _load_dispatch_context(rdir, safe_did, info_by_did.get(safe_did, {}))
    clean_reason = reason.strip()

    _synth_state.append_event(
        rdir,
        "dispatch-abandoned",
        {
            "dispatch_id": safe_did,
            "stage": ctx.get("stage"),
            "participant": ctx.get("participant"),
            "status": "abandoned",
            "reason": clean_reason,
            "by_human": True,
        },
        run_id=run_id,
        companion_dir=companion_dir,
        repo_root=repo_root,
    )

    remaining_unknown = [d for d in already_unknown if d != safe_did]
    next_run_state = None if remaining_unknown else "interrupted"
    _update_queue_status_by_did(rdir, safe_did, "abandoned", run_state=next_run_state)
    if not remaining_unknown:
        _record_run_waiting_or_state(
            rdir,
            "interrupted",
            reason="unknown-outcome-resolved",
            extra_event={"dispatch_id": safe_did, "resolution": "abandoned"},
            run_id=run_id,
            companion_dir=companion_dir,
            repo_root=repo_root,
        )

    existing_summary = (
        _read_json_if_dict(_dispatch_dir(rdir, safe_did) / "summary.json") or {}
    )
    summary = _build_dispatch_summary(
        run_id=run_id,
        dispatch_id=safe_did,
        stage=str(ctx.get("stage") or "generate-spec"),
        participant=str(ctx.get("participant") or "unknown"),
        status="abandoned",
        attempt=int(ctx.get("attempt", 1)),
        sanitized_argv=existing_summary.get("argv") or [],
        exit_code=existing_summary.get("exit_code"),
        queue_wait_s=float(existing_summary.get("queue_wait_s", 0.0)),
        dispatch_s=float(existing_summary.get("dispatch_s", 0.0)),
        validation_s=float(existing_summary.get("validation_s", 0.0)),
        observed=existing_summary.get("observed"),
        identity_class=existing_summary.get("identity_class") or "unobservable",
        isolation=str(ctx.get("isolation") or ISOLATION_ENFORCED),
        failure_class=existing_summary.get("failure_class"),
        tokens=existing_summary.get("tokens", "unknown"),
        cost=existing_summary.get("cost", "unknown"),
        raw_log_sha256=existing_summary.get("raw_log_sha256"),
        prompt_path=existing_summary.get("prompt_path"),
        prompt_sha256=existing_summary.get("prompt_sha256"),
        input_digest=ctx.get("input_digest"),
        id6=existing_summary.get("id6"),
        warnings=existing_summary.get("warnings") or [],
        repo_root=repo_root,
    )
    persisted = _persist_dispatch_summary(
        rdir, safe_did, summary, companion_dir=companion_dir, repo_root=repo_root
    )
    return {
        "dispatch_id": safe_did,
        "status": "abandoned",
        "reason": clean_reason,
        "by_human": True,
        "retry_allowed": True,
        "summary": persisted,
    }
