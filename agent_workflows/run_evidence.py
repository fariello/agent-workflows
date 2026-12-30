"""Run evidence capture, false-completion validators, and deterministic completion predicates.

awoptimize Order 04 (`28sux-wog38`) E-01..E-03.

This module makes completion a deterministic PREDICATE over frozen requirements, valid captured
evidence, repository identity, and independent verifier decisions - not prose emitted by an executor.

Capabilities:
  * E-01: Capture tool/command invocations and artifact references into structured provenance
          envelopes (argv, cwd, timestamps, exit codes, output hashes, env allowlist, git HEAD,
          dirty digest, worktree path, actor, linked IDs).
  * E-02: Mechanically validate evidence against every known false-completion class with distinct
          stable reason codes (missing output, fabricated text, stale HEAD, wrong cwd, wrong worktree,
          mismatched command, expired host probe, truncated output, failed exit, absent artifact,
          hash mismatch, executor-authored verifier decision, redaction/truncation conflict).
  * E-03: Compute the deterministic completion predicate (`is_complete` / `evaluate_completion`)
          over frozen requirements, performed steps, independent verifier decisions, green commands,
          unresolved blockers/corrections, and coordinator terminal authority.

Pure stdlib implementation conforming to D138 (dependency minimization) and D139 (no runtime YAML).
"""

from __future__ import annotations

import ast
from collections import defaultdict
import datetime
import hashlib
import os
import re
import subprocess
from pathlib import Path
from typing import (
    Any,
    Callable,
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
    Union,
)

from agent_workflows import run_ledger_schema as schema

# ---- constants and allowlists --------------------------------------------------------------------

DEFAULT_ENV_ALLOWLIST: FrozenSet[str] = frozenset(
    (
        "CI",
        "GIT_AUTHOR_NAME",
        "GIT_COMMITTER_NAME",
        "HOME",
        "LANG",
        "LC_ALL",
        "PATH",
        "PWD",
        "PYTHONPATH",
        "PYTHONUNBUFFERED",
        "SHELL",
        "TERM",
        "TMPDIR",
        "USER",
        "VIRTUAL_ENV",
    )
)

# Substrings that must never appear in unredacted environment keys
_SENSITIVE_KEY_SUBSTRINGS: Tuple[str, ...] = (
    "KEY",
    "TOKEN",
    "SECRET",
    "PASS",
    "AUTH",
    "CRED",
    "PRIVATE",
    "API",
)

# ---- findings and validation result structures ---------------------------------------------------


class EvidenceFinding(NamedTuple):
    code: str
    where: str
    message: str
    reason: str


class EvidenceValidationResult(NamedTuple):
    ok: bool
    findings: Tuple[EvidenceFinding, ...]


class CompletionPredicate(NamedTuple):
    name: str
    satisfied: bool
    details: str


class CompletionEvaluation(NamedTuple):
    is_complete: bool
    predicates: Dict[str, CompletionPredicate]
    missing_evidence: Tuple[str, ...]
    unresolved_blockers: Tuple[str, ...]
    reasons: Tuple[str, ...]


# ---- environment filtering and sanitization ------------------------------------------------------


def filter_environment(
    env: Optional[Mapping[str, str]] = None,
    allowlist: Optional[Sequence[str]] = None,
) -> Dict[str, str]:
    """Sanitize environment variables against an explicit allowlist and sensitive keyword filter.
    Never leaks raw secrets into ledger records."""
    source = os.environ if env is None else env
    allowed_keys = (
        frozenset(allowlist) if allowlist is not None else DEFAULT_ENV_ALLOWLIST
    )
    sanitized: Dict[str, str] = {}
    for k, v in source.items():
        if k in allowed_keys:
            upper_k = k.upper()
            if any(sub in upper_k for sub in _SENSITIVE_KEY_SUBSTRINGS):
                sanitized[k] = "[REDACTED]"
            else:
                sanitized[k] = str(v)
    return sanitized


# ---- git provenance helpers ----------------------------------------------------------------------


def get_git_head(repo_dir: Union[str, Path] = ".") -> str:
    """Resolve current git commit SHA (or 'unversioned' if not a git repo or git is absent)."""
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=str(repo_dir),
            capture_output=True,
            text=True,
            timeout=5.0,
            check=False,
        )
        if proc.returncode == 0:
            head = proc.stdout.strip()
            if head:
                return head
    except (OSError, subprocess.SubprocessError):
        pass
    return "unversioned"


def get_git_dirty_digest(repo_dir: Union[str, Path] = ".") -> str:
    """Compute deterministic SHA-256 digest of git porcelain status or 'clean'."""
    try:
        # --no-optional-locks prevents read-only `git status` from creating `<git-dir>/index.lock`
        # to refresh cached stat entries; without it, a `TimeoutExpired` SIGKILL strands a 0-byte
        # `index.lock` that blocks subsequent `git merge --ff-only` / `aw ipd finalize`.
        proc = subprocess.run(
            ["git", "--no-optional-locks", "status", "--porcelain"],
            cwd=str(repo_dir),
            capture_output=True,
            text=True,
            timeout=5.0,
            check=False,
        )
        if proc.returncode == 0:
            status_text = proc.stdout
            if not status_text.strip():
                return "clean"
            return hashlib.sha256(status_text.encode("utf-8")).hexdigest()
    except (OSError, subprocess.SubprocessError):
        pass
    return "unversioned"


def _porcelain_paths(repo_dir: Union[str, Path] = ".") -> Optional[List[str]]:
    """Repo-relative paths with ANY uncommitted state (staged, unstaged, or untracked).

    Returns a de-duplicated list of paths from ``git status --porcelain`` (both the staged and the
    worktree side of a rename are included), or ``None`` when git is unavailable / not a repo. An
    empty list means a clean tree.
    """
    try:
        # -uall lists untracked files INDIVIDUALLY rather than collapsing a wholly-new directory to
        # its directory name, so a new in-scope file (e.g. a fresh tests/test_x.py under a new dir) is
        # attributable to the exact path a Scope-Paths matcher can compare.
        # --no-optional-locks prevents read-only status checks from creating `<git-dir>/index.lock`.
        proc = subprocess.run(
            ["git", "--no-optional-locks", "status", "--porcelain", "-uall"],
            cwd=str(repo_dir),
            capture_output=True,
            text=True,
            timeout=5.0,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    paths: List[str] = []
    for line in proc.stdout.splitlines():
        if not line.strip():
            continue
        # Porcelain v1: XY<space>path  (rename/copy: XY<space>old -> new).
        entry = line[3:] if len(line) > 3 else line.strip()
        if " -> " in entry:
            old, new = entry.split(" -> ", 1)
            paths.append(old.strip().strip('"'))
            paths.append(new.strip().strip('"'))
        else:
            paths.append(entry.strip().strip('"'))
    # Stable, de-duplicated.
    seen: Set[str] = set()
    out: List[str] = []
    for p in paths:
        if p and p not in seen:
            seen.add(p)
            out.append(p)
    return out


def dirty_within(
    repo_dir: Union[str, Path],
    scope_paths: Sequence[str],
    matcher: Callable[[str, str], bool],
) -> str:
    """Path-scoped dirty check: is any uncommitted path INSIDE ``scope_paths``?

    Unlike :func:`get_git_dirty_digest` (which reports the WHOLE tree), this reports non-clean only
    when an uncommitted path (staged, unstaged, or untracked; both sides of a rename) matches at
    least one ``scope_paths`` entry via ``matcher(path, pattern)``. Disjoint uncommitted work
    elsewhere is intentionally IGNORED - this is the path-overlap rule (ipdgates-03 OQ-01) that
    preserves a concurrent multi-agent workflow, where other agents may have unrelated uncommitted
    changes on disjoint paths.

    ``matcher`` is injected (rather than reimplementing the Scope-Paths grammar here) so the caller
    supplies the SAME matcher its scope comparison uses, guaranteeing begin and finalize agree.

    Returns:
      * ``"clean"``          - no uncommitted path is inside ``scope_paths`` (or ``scope_paths`` is empty);
      * a ``\\n``-joined string of the offending in-scope paths (sorted) - when at least one matches;
      * ``"unversioned"``    - git is unavailable / not a repo (fail-closed, mirrors get_git_dirty_digest).
    """
    if not scope_paths:
        return "clean"
    paths = _porcelain_paths(repo_dir)
    if paths is None:
        return "unversioned"
    hits = sorted({p for p in paths if any(matcher(p, pat) for pat in scope_paths)})
    if not hits:
        return "clean"
    return "\n".join(hits)


def get_worktree_path(repo_dir: Union[str, Path] = ".") -> str:
    """Resolve normalized absolute worktree path."""
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=str(repo_dir),
            capture_output=True,
            text=True,
            timeout=5.0,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return str(Path(proc.stdout.strip()).resolve())
    except (OSError, subprocess.SubprocessError):
        pass
    return str(Path(repo_dir).resolve())


# ---- E-01: Evidence Capture builders -------------------------------------------------------------


def build_tool_event(
    run_id: str,
    argv: Sequence[str],
    cwd: str,
    exit_code: int,
    stdout: Union[str, bytes],
    stderr: Union[str, bytes] = "",
    *,
    start_time: Optional[str] = None,
    end_time: Optional[str] = None,
    truncated: bool = False,
    stdout_truncated: Optional[bool] = None,
    stderr_truncated: Optional[bool] = None,
    max_bytes: Optional[int] = None,
    env: Optional[Mapping[str, str]] = None,
    env_allowlist: Optional[Sequence[str]] = None,
    actor: str = "executor",
    parent: str = "",
    seq: int = 0,
) -> Dict[str, Any]:
    """Build a schema-conforming `tool_event` ledger record with provenance.

    When neither `stdout_truncated` nor `stderr_truncated` is supplied (both None),
    both per-stream keys are omitted from the record, preserving legacy call shape
    without asserting unobserved per-stream truncation facts. When either keyword
    is supplied, both keys are recorded (the omitted one defaulting to False).
    The recorded `truncated` field is the disjunction of legacy `truncated`,
    `stdout_truncated`, and `stderr_truncated` so legacy flags are never masked.
    """
    stdout_bytes = stdout.encode("utf-8") if isinstance(stdout, str) else stdout
    stderr_bytes = stderr.encode("utf-8") if isinstance(stderr, str) else stderr

    stdout_sha256 = hashlib.sha256(stdout_bytes).hexdigest()
    stderr_sha256 = hashlib.sha256(stderr_bytes).hexdigest()

    now_iso = datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    ts = start_time or now_iso

    has_per_stream = (stdout_truncated is not None) or (stderr_truncated is not None)
    effective_truncated = (
        bool(truncated) or bool(stdout_truncated) or bool(stderr_truncated)
    )

    rec: Dict[str, Any] = {
        "schema_version": schema.LEDGER_SCHEMA_VERSION,
        "kind": "tool_event",
        "seq": seq,
        "run_id": run_id,
        "actor": actor,
        "timestamp": ts,
        "parent": parent,
        "argv": list(argv),
        "cwd": str(cwd),
        "exit_code": int(exit_code),
        "stdout_sha256": stdout_sha256,
        "stderr_sha256": stderr_sha256,
        "stdout_len": len(stdout_bytes),
        "stderr_len": len(stderr_bytes),
        "truncated": effective_truncated,
        "env": filter_environment(env, env_allowlist),
    }
    if has_per_stream:
        rec["stdout_truncated"] = bool(stdout_truncated)
        rec["stderr_truncated"] = bool(stderr_truncated)
    if start_time:
        rec["start_time"] = start_time
    if end_time:
        rec["end_time"] = end_time
    if max_bytes is not None:
        rec["max_bytes"] = int(max_bytes)

    return rec


def build_evidence_envelope(
    run_id: str,
    evidence_kind: str,
    binds: Sequence[str],
    head: str,
    worktree: str,
    *,
    dirty_digest: str = "clean",
    actor: str = "executor",
    parent: str = "",
    seq: int = 0,
    timestamp: Optional[str] = None,
    tool_event_hash: Optional[str] = None,
    tool_event_seq: Optional[int] = None,
    stdout_sha256: Optional[str] = None,
    artifact_path: Optional[str] = None,
    artifact_sha256: Optional[str] = None,
    probe_nonce: Optional[str] = None,
    probe_timestamp: Optional[str] = None,
    probe_ttl_seconds: Optional[float] = None,
    extra_provenance: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Build a schema-conforming `evidence_envelope` ledger record binding claims to provenance."""
    ts = timestamp or datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )

    rec: Dict[str, Any] = {
        "schema_version": schema.LEDGER_SCHEMA_VERSION,
        "kind": "evidence_envelope",
        "seq": seq,
        "run_id": run_id,
        "actor": actor,
        "timestamp": ts,
        "parent": parent,
        "evidence_kind": str(evidence_kind),
        "binds": list(binds),
        "head": str(head),
        "worktree": str(worktree),
        "dirty_digest": str(dirty_digest),
    }
    if tool_event_hash:
        rec["tool_event_hash"] = str(tool_event_hash)
    if tool_event_seq is not None:
        rec["tool_event_seq"] = int(tool_event_seq)
    if stdout_sha256:
        rec["stdout_sha256"] = str(stdout_sha256)
    if artifact_path:
        rec["artifact_path"] = str(artifact_path)
    if artifact_sha256:
        rec["artifact_sha256"] = str(artifact_sha256)
    if probe_nonce:
        rec["probe_nonce"] = str(probe_nonce)
    if probe_timestamp:
        rec["probe_timestamp"] = str(probe_timestamp)
    if probe_ttl_seconds is not None:
        rec["probe_ttl_seconds"] = float(probe_ttl_seconds)
    if extra_provenance:
        rec.update(extra_provenance)

    return rec


def build_artifact_ref(
    run_id: str,
    path: str,
    sha256: str,
    *,
    binds: Optional[Sequence[str]] = None,
    head: Optional[str] = None,
    worktree: Optional[str] = None,
    actor: str = "executor",
    parent: str = "",
    seq: int = 0,
    timestamp: Optional[str] = None,
) -> Dict[str, Any]:
    """Build a schema-conforming `artifact_ref` ledger record."""
    ts = timestamp or datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    rec: Dict[str, Any] = {
        "schema_version": schema.LEDGER_SCHEMA_VERSION,
        "kind": "artifact_ref",
        "seq": seq,
        "run_id": run_id,
        "actor": actor,
        "timestamp": ts,
        "parent": parent,
        "path": str(path),
        "sha256": str(sha256),
    }
    if binds is not None:
        rec["binds"] = list(binds)
    if head is not None:
        rec["head"] = str(head)
    if worktree is not None:
        rec["worktree"] = str(worktree)
    return rec


class CapturedToolEvent(Dict[str, Any]):
    """A tool_event mapping that carries captured output text out of band as attributes.

    This class subclasses dict so that existing consumers subscripting or calling .get()
    continue to access schema fields byte-identically, while json.dumps, dict(...),
    copy.deepcopy(dict(...)) (what RunLedgerStore.append actually does), and mapping iteration
    see ONLY the schema fields. Attributes are not mapping entries, so unbounded command
    output is structurally prevented from leaking into the durable ledger.

    Attributes:
        stdout: Decoded stdout text (utf-8, errors="replace").
        stderr: Decoded stderr text (utf-8, errors="replace").

    Decode policy and byte/character asymmetry:
        The text in stdout and stderr is DECODED text (utf-8 with errors="replace"), whereas
        stdout_len, stderr_len, stdout_sha256, and stderr_sha256 in the mapping are computed
        over the RAW BYTES. Therefore, len(event.stdout) and event["stdout_len"] may differ
        for any multi-byte UTF-8 sequence or invalid byte sequence (e.g. 'é' produces
        stdout_len 2 from raw bytes against 1 decoded character).

    Normalization hazard (F-14):
        Normalizing this object via dict(result), or any copy that goes through it, drops
        the .stdout and .stderr attributes silently with no error. Specifically,
        verify_roles.build_verifier_packet and verify_roles.verifier_packet_from_dict normalize
        their evidence manifest with tuple(dict(e) for e in ...), and
        verify_roles.procedure_test_falsifiability then reads str(ev.get("stdout", "")) off those
        copies. Neither consumer routes through this today, but any future author wiring
        worker output into the verifier manifest must be aware that dict(...) normalization
        drops the attributes.
    """

    __slots__ = ("stdout", "stderr")

    def __init__(
        self,
        *args: Any,
        stdout: str = "",
        stderr: str = "",
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.stdout = stdout
        self.stderr = stderr


def capture_command(
    run_id: str,
    argv: Sequence[str],
    cwd: Union[str, Path] = ".",
    *,
    binds: Optional[Sequence[str]] = None,
    evidence_kind: str = "command",
    env_allowlist: Optional[Sequence[str]] = None,
    actor: str = "executor",
    parent: str = "",
    timeout: float = 60.0,
    max_output_bytes: Optional[int] = None,
) -> Tuple[CapturedToolEvent, Dict[str, Any]]:
    """Execute a command, capture provenance (start/end, exit, stdout/stderr SHA-256, HEAD, dirty digest,
    worktree, env allowlist), and return (tool_event, evidence_envelope).

    When `max_output_bytes` is specified:
    - The bound is applied per stream to stdout and stderr, not as a shared budget (see OQ-01
      on deterministic preservation for multi-stream consumers; formerly applied to stdout only).
    - It is applied to raw bytes before decoding with errors="replace", so decoded strings may contain
      U+FFFD and re-encode larger than the declared bound.
    - Appended timeout diagnostic ('\\nCommand timed out.') and spawn-failure exception messages are
      deliberately outside the bound, because a bound that hides why a capture failed is not a safety win.
    - `truncated` records the disjunction of `stdout_truncated` and `stderr_truncated`, retained for
      existing readers.
    """
    norm_cwd = str(Path(cwd).resolve())
    head = get_git_head(norm_cwd)
    dirty_digest = get_git_dirty_digest(norm_cwd)
    worktree = get_worktree_path(norm_cwd)

    start_dt = datetime.datetime.now(datetime.timezone.utc)
    start_time = start_dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    is_timeout = False
    is_spawn_error = False

    try:
        proc = subprocess.run(
            list(argv),
            cwd=norm_cwd,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
        exit_code = proc.returncode
        stdout_raw = proc.stdout
        stderr_raw = proc.stderr
    except subprocess.TimeoutExpired as exc:
        exit_code = 124
        stdout_raw = exc.stdout or b""
        stderr_raw = exc.stderr or b""
        is_timeout = True
    except Exception as exc:
        exit_code = 127
        stdout_raw = b""
        stderr_raw = str(exc).encode("utf-8")
        is_spawn_error = True

    end_dt = datetime.datetime.now(datetime.timezone.utc)
    end_time = end_dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    stdout_truncated = False
    stderr_truncated = False
    if not is_spawn_error and max_output_bytes is not None:
        if len(stdout_raw) > max_output_bytes:
            stdout_raw = stdout_raw[:max_output_bytes]
            stdout_truncated = True
        if len(stderr_raw) > max_output_bytes:
            stderr_raw = stderr_raw[:max_output_bytes]
            stderr_truncated = True

    if is_timeout:
        stderr_raw = stderr_raw + b"\nCommand timed out."

    tool_event = build_tool_event(
        run_id=run_id,
        argv=argv,
        cwd=norm_cwd,
        exit_code=exit_code,
        stdout=stdout_raw,
        stderr=stderr_raw,
        start_time=start_time,
        end_time=end_time,
        truncated=stdout_truncated or stderr_truncated,
        stdout_truncated=stdout_truncated,
        stderr_truncated=stderr_truncated,
        max_bytes=max_output_bytes,
        env_allowlist=env_allowlist,
        actor=actor,
        parent=parent,
    )
    # toolevtext-01 (`38tub-sif56`): RETURN THE OUTPUT TEXT OUT OF BAND via CapturedToolEvent.
    #
    # Historically (under gatewire-01 / `33wow-caf98`), output text was attached directly to the
    # returned mapping using four keys ('stdout', 'stderr', 'stdout_excerpt', 'stderr_excerpt').
    # While build_tool_event remained untouched, the returned mapping IS a schema-valid tool_event.
    # Consequently, any caller appending the returned mapping directly (such as RunLedgerStore.append)
    # persisted unbounded command output into the durable hash-chained ledger twice over (F-01).
    #
    # Under toolevtext-01, the output text is returned as typed instance attributes (.stdout, .stderr)
    # on CapturedToolEvent, a dict subclass declaring __slots__ = ("stdout", "stderr").
    # The four injected mapping keys are removed, converging consumers on one spelling and
    # structurally preventing unbounded output text from leaking into the persisted ledger, while
    # preserving all existing subscript and .get() reads on schema fields.
    stdout_text = (
        stdout_raw.decode("utf-8", "replace")
        if isinstance(stdout_raw, bytes)
        else str(stdout_raw)
    )
    stderr_text = (
        stderr_raw.decode("utf-8", "replace")
        if isinstance(stderr_raw, bytes)
        else str(stderr_raw)
    )
    captured_event = CapturedToolEvent(
        tool_event,
        stdout=stdout_text,
        stderr=stderr_text,
    )

    bound_ids = list(binds) if binds else []
    envelope = build_evidence_envelope(
        run_id=run_id,
        evidence_kind=evidence_kind,
        binds=bound_ids,
        head=head,
        worktree=worktree,
        dirty_digest=dirty_digest,
        actor=actor,
        parent=parent,
        stdout_sha256=captured_event["stdout_sha256"],
        timestamp=end_time,
    )

    return captured_event, envelope


# ---- E-02: Evidence Validators -------------------------------------------------------------------


def validate_evidence(
    record_or_envelope: Mapping[str, Any],
    *,
    expected_head: Optional[str] = None,
    expected_cwd: Optional[str] = None,
    expected_worktree: Optional[str] = None,
    expected_command: Optional[Sequence[str]] = None,
    require_full_output: bool = True,
    max_probe_age_seconds: Optional[float] = None,
    current_time: Optional[datetime.datetime] = None,
    check_filesystem: bool = True,
    expected_file_content: Optional[Union[str, bytes]] = None,
    referenced_tool_event: Optional[Mapping[str, Any]] = None,
) -> EvidenceValidationResult:
    """Validate captured evidence against all known false-completion classes, rejecting violations
    with distinct stable reason codes.

    False-completion classes covered:
      * EV-MISSING-OUTPUT: Missing required output or empty stdout hash.
      * EV-FABRICATED-TEXT: Claimed evidence without captured provenance envelope or tool event.
      * EV-STALE-HEAD: Commit HEAD does not match expected/target HEAD.
      * EV-WRONG-CWD: Working directory does not match expected target directory.
      * EV-WRONG-WORKTREE: Worktree path does not match expected worktree.
      * EV-COMMAND-MISMATCH: Captured command argv does not match expected required command.
      * EV-EXPIRED-PROBE: Host probe timestamp has expired beyond TTL.
      * EV-TRUNCATED-OUTPUT: Required full output was truncated.
      * EV-FAILED-EXIT: Command finished with non-zero exit code.
      * EV-ABSENT-ARTIFACT: Referenced artifact file is missing from filesystem.
      * EV-HASH-MISMATCH: File or output content hash does not match recorded digest.
      * EV-EXECUTOR-VERIFIER: Verifier decision authored by executor role rather than verifier.
      * EV-REDACTION-CONFLICT: Required validation payload was masked/redacted, failing closed.
    """
    findings: List[EvidenceFinding] = []

    if not isinstance(record_or_envelope, Mapping):
        return EvidenceValidationResult(
            False,
            (
                EvidenceFinding(
                    "EV-FABRICATED-TEXT",
                    "",
                    "Evidence must be a structured record mapping, got manual text or invalid type",
                    "fabricated manual text: no captured envelope",
                ),
            ),
        )

    kind = record_or_envelope.get("kind")

    # 1. Fabricated manual text / unknown kind
    if kind not in schema.RECORD_KINDS:
        findings.append(
            EvidenceFinding(
                "EV-FABRICATED-TEXT",
                "kind",
                f"Unknown or fabricated record kind '{kind}'",
                "fabricated manual text: no captured tool event in ledger",
            )
        )
        return EvidenceValidationResult(False, tuple(findings))

    # 2. Verifier decision authored by executor
    if kind == "verifier_decision":
        actor = record_or_envelope.get("actor")
        if actor != "verifier":
            findings.append(
                EvidenceFinding(
                    "EV-EXECUTOR-VERIFIER",
                    "actor",
                    f"verifier_decision authored by role '{actor}', must be 'verifier'",
                    "executor-authored verifier decision",
                )
            )

    # 3. Tool event checks
    if kind == "tool_event":
        exit_code = record_or_envelope.get("exit_code")
        if exit_code != 0:
            findings.append(
                EvidenceFinding(
                    "EV-FAILED-EXIT",
                    "exit_code",
                    f"Command failed with non-zero exit code {exit_code}",
                    "failed exit code",
                )
            )

        stdout_sha256 = record_or_envelope.get("stdout_sha256")
        if not stdout_sha256 or stdout_sha256 == hashlib.sha256(b"").hexdigest():
            if require_full_output:
                findings.append(
                    EvidenceFinding(
                        "EV-MISSING-OUTPUT",
                        "stdout_sha256",
                        "Command output is missing or empty when output verification was required",
                        "missing output",
                    )
                )

        if require_full_output and record_or_envelope.get("truncated") is True:
            findings.append(
                EvidenceFinding(
                    "EV-TRUNCATED-OUTPUT",
                    "truncated",
                    "Required output was truncated, violating full-evidence contract",
                    "truncated required output",
                )
            )

        if expected_cwd is not None:
            actual_cwd = Path(record_or_envelope.get("cwd", "")).resolve()
            exp_cwd = Path(expected_cwd).resolve()
            if actual_cwd != exp_cwd:
                findings.append(
                    EvidenceFinding(
                        "EV-WRONG-CWD",
                        "cwd",
                        f"Command ran in cwd '{actual_cwd}', expected '{exp_cwd}'",
                        "wrong working directory",
                    )
                )

        if expected_command is not None:
            actual_argv = list(record_or_envelope.get("argv", []))
            exp_argv = list(expected_command)
            if actual_argv != exp_argv:
                findings.append(
                    EvidenceFinding(
                        "EV-COMMAND-MISMATCH",
                        "argv",
                        f"Command argv {actual_argv} does not match expected {exp_argv}",
                        "mismatched command",
                    )
                )

    # 4. Evidence envelope checks
    if kind == "evidence_envelope":
        head = record_or_envelope.get("head")
        if expected_head is not None and expected_head != "unversioned":
            if head != expected_head:
                findings.append(
                    EvidenceFinding(
                        "EV-STALE-HEAD",
                        "head",
                        f"Evidence captured at commit HEAD '{head}', expected '{expected_head}'",
                        "stale repository HEAD",
                    )
                )

        worktree = record_or_envelope.get("worktree")
        if expected_worktree is not None:
            actual_wt = Path(worktree or "").resolve()
            exp_wt = Path(expected_worktree).resolve()
            if actual_wt != exp_wt:
                findings.append(
                    EvidenceFinding(
                        "EV-WRONG-WORKTREE",
                        "worktree",
                        f"Evidence worktree '{actual_wt}' does not match expected '{exp_wt}'",
                        "wrong worktree path",
                    )
                )

        # Host probe expiration check
        probe_ts_str = record_or_envelope.get("probe_timestamp")
        probe_ttl = record_or_envelope.get("probe_ttl_seconds")
        if probe_ts_str and (
            probe_ttl is not None or max_probe_age_seconds is not None
        ):
            ttl = probe_ttl if probe_ttl is not None else max_probe_age_seconds
            now = current_time or datetime.datetime.now(datetime.timezone.utc)
            try:
                probe_dt = datetime.datetime.fromisoformat(
                    probe_ts_str.replace("Z", "+00:00")
                )
                age_seconds = (now - probe_dt).total_seconds()
                if ttl is not None and age_seconds > ttl:
                    findings.append(
                        EvidenceFinding(
                            "EV-EXPIRED-PROBE",
                            "probe_timestamp",
                            f"Host capability probe expired: age {age_seconds:.1f}s exceeds TTL {ttl:.1f}s",
                            "expired host probe",
                        )
                    )
            except (ValueError, TypeError):
                findings.append(
                    EvidenceFinding(
                        "EV-EXPIRED-PROBE",
                        "probe_timestamp",
                        f"Unparseable probe timestamp '{probe_ts_str}'",
                        "expired host probe",
                    )
                )

        # Truncation / Redaction conflict
        if record_or_envelope.get("redacted") is True and require_full_output:
            if record_or_envelope.get("redaction_blocks_verification") is True:
                findings.append(
                    EvidenceFinding(
                        "EV-REDACTION-CONFLICT",
                        "redacted",
                        "Required verification payload was redacted, preventing conclusive check",
                        "redaction truncation conflict",
                    )
                )

    # 5. Artifact ref checks
    if kind == "artifact_ref":
        artifact_path_str = record_or_envelope.get("path")
        expected_sha = record_or_envelope.get("sha256")

        if check_filesystem and artifact_path_str:
            art_path = Path(artifact_path_str)
            if not art_path.is_file():
                findings.append(
                    EvidenceFinding(
                        "EV-ABSENT-ARTIFACT",
                        "path",
                        f"Referenced artifact '{artifact_path_str}' does not exist on disk",
                        "absent artifact",
                    )
                )
            else:
                actual_sha = hashlib.sha256(art_path.read_bytes()).hexdigest()
                if expected_sha and actual_sha != expected_sha:
                    findings.append(
                        EvidenceFinding(
                            "EV-HASH-MISMATCH",
                            "sha256",
                            f"Artifact content SHA-256 '{actual_sha}' does not match recorded digest '{expected_sha}'",
                            "hash mismatch",
                        )
                    )

        if expected_file_content is not None and expected_sha:
            content_bytes = (
                expected_file_content.encode("utf-8")
                if isinstance(expected_file_content, str)
                else expected_file_content
            )
            content_sha = hashlib.sha256(content_bytes).hexdigest()
            if content_sha != expected_sha:
                findings.append(
                    EvidenceFinding(
                        "EV-HASH-MISMATCH",
                        "sha256",
                        f"Provided content SHA-256 '{content_sha}' does not match recorded digest '{expected_sha}'",
                        "hash mismatch",
                    )
                )

    return EvidenceValidationResult(len(findings) == 0, tuple(findings))


def validate_ledger_evidence(
    records: Sequence[Mapping[str, Any]],
    *,
    expected_head: Optional[str] = None,
    expected_worktree: Optional[str] = None,
    current_time: Optional[datetime.datetime] = None,
    check_filesystem: bool = False,
) -> EvidenceValidationResult:
    """Validate all evidence records within a complete ledger trajectory."""
    all_findings: List[EvidenceFinding] = []
    for idx, rec in enumerate(records):
        val_res = validate_evidence(
            rec,
            expected_head=expected_head,
            expected_worktree=expected_worktree,
            current_time=current_time,
            check_filesystem=check_filesystem,
        )
        for f in val_res.findings:
            where_ctx = f"records[{idx}].{f.where}" if f.where else f"records[{idx}]"
            all_findings.append(EvidenceFinding(f.code, where_ctx, f.message, f.reason))
    return EvidenceValidationResult(len(all_findings) == 0, tuple(all_findings))


# ---- E-03: Completion Predicates -----------------------------------------------------------------


def evaluate_completion(
    records: Sequence[Mapping[str, Any]],
    *,
    frozen_requirements: Optional[Sequence[str]] = None,
    coordinator_authority: bool = True,
    expected_head: Optional[str] = None,
    expected_worktree: Optional[str] = None,
    check_filesystem: bool = False,
) -> CompletionEvaluation:
    """Compute the deterministic completion predicate over a run's ledger records.

    Completion is COMPUTED, not claimed. Returns is_complete=True only if:
      1. Every frozen requirement is covered with an independent verifier pass decision.
      2. Every required execution step (E-*) has reached state 'performed'.
      3. All verifier decisions are authored by the 'verifier' role (no self-verification).
      4. All command invocations and evidence envelopes are valid and green (exit 0, hash match).
      5. No unresolved blockers or uncorrected failures remain.
      6. Coordinator terminal authority is present.
      7. Ledger sequence and records are structurally intact.
    """
    predicates: Dict[str, CompletionPredicate] = {}
    missing_evidence: List[str] = []
    unresolved_blockers: List[str] = []
    reasons: List[str] = []

    if not records:
        predicates["ledger_intact"] = CompletionPredicate(
            "ledger_intact", False, "Ledger is empty: no run record found"
        )
        return CompletionEvaluation(
            is_complete=False,
            predicates=predicates,
            missing_evidence=("run",),
            unresolved_blockers=(),
            reasons=("ledger is empty",),
        )

    # 1. Structural schema & sequence validation
    schema_val = schema.validate_records(records)
    if not schema_val.ok:
        predicates["ledger_intact"] = CompletionPredicate(
            "ledger_intact",
            False,
            f"Ledger failed schema validation: {schema_val.findings}",
        )
        reasons.append("ledger failed schema validation")
    else:
        predicates["ledger_intact"] = CompletionPredicate(
            "ledger_intact", True, "Ledger sequence and schemas are valid"
        )

    # 2. Extract active requirements
    active_requirements: Set[str] = set()
    if frozen_requirements is not None:
        active_requirements.update(frozen_requirements)

    for rec in records:
        kind = rec.get("kind")
        if kind == "requirement_set":
            for req in rec.get("requirements", []):
                rid = req.get("id")
                if rid:
                    active_requirements.add(rid)

    # 3. Track step attempts, corrections, verifier decisions, tool events
    step_states: Dict[str, str] = {}  # step_id -> latest state
    corrections_logged: Dict[str, int] = {}  # item_id -> latest correction seq
    verifier_decisions: Dict[
        str, Tuple[str, str, int]
    ] = {}  # req_id -> (actor, result, seq)
    failed_tool_events: List[Tuple[int, Sequence[str], int]] = []

    for idx, rec in enumerate(records):
        kind = rec.get("kind")
        seq = rec.get("seq", idx)

        if kind == "step_attempt":
            step_id = rec.get("step", "")
            state = rec.get("state", "")
            if step_id:
                step_states[step_id] = state

        elif kind == "correction":
            target_req = rec.get("corrects_requirement", "")
            if target_req:
                corrections_logged[target_req] = seq
                unresolved_blockers.append(
                    f"Correction logged at seq {seq} for {target_req}"
                )

        elif kind == "verifier_decision":
            req_id = rec.get("requirement", "")
            result = rec.get("result", "")
            actor = rec.get("actor", "")
            if req_id:
                verifier_decisions[req_id] = (actor, result, seq)

        elif kind == "tool_event":
            argv = rec.get("argv", [])
            exit_code = rec.get("exit_code", 0)
            if exit_code != 0:
                failed_tool_events.append((seq, argv, exit_code))

    # 4. Evidence validity across ledger
    evidence_val = validate_ledger_evidence(
        records,
        expected_head=expected_head,
        expected_worktree=expected_worktree,
        check_filesystem=check_filesystem,
    )
    if not evidence_val.ok:
        reasons.extend(f"{f.code}: {f.message}" for f in evidence_val.findings)
        predicates["evidence_valid"] = CompletionPredicate(
            "evidence_valid",
            False,
            f"Evidence validation findings: {evidence_val.findings}",
        )
    else:
        predicates["evidence_valid"] = CompletionPredicate(
            "evidence_valid", True, "All captured evidence is valid"
        )

    # 5. Predicate: Requirements Covered
    if not active_requirements:
        predicates["requirements_covered"] = CompletionPredicate(
            "requirements_covered", False, "No frozen requirements defined for run"
        )
        missing_evidence.append("frozen requirement_set")
        reasons.append("no frozen requirements defined")
    else:
        missing_reqs = []
        for req_id in sorted(active_requirements):
            decision = verifier_decisions.get(req_id)
            if not decision:
                missing_reqs.append(req_id)
            elif decision[1] not in ("satisfied", "pass"):
                missing_reqs.append(f"{req_id} ({decision[1]})")
        if missing_reqs:
            predicates["requirements_covered"] = CompletionPredicate(
                "requirements_covered",
                False,
                f"Missing or unsatisfied requirements: {missing_reqs}",
            )
            missing_evidence.extend(f"verifier_decision for {r}" for r in missing_reqs)
            reasons.append(f"unsatisfied requirements: {missing_reqs}")
        else:
            predicates["requirements_covered"] = CompletionPredicate(
                "requirements_covered",
                True,
                f"All {len(active_requirements)} frozen requirements satisfied",
            )

    # 6. Predicate: Step Attempts Performed
    if not step_states:
        predicates["steps_performed"] = CompletionPredicate(
            "steps_performed", False, "No step attempts recorded"
        )
        missing_evidence.append("step_attempt")
        reasons.append("no step attempts recorded")
    else:
        unperformed = [s for s, state in step_states.items() if state != "performed"]
        if unperformed:
            predicates["steps_performed"] = CompletionPredicate(
                "steps_performed",
                False,
                f"Steps not performed: {unperformed}",
            )
            reasons.append(f"unperformed steps: {unperformed}")
        else:
            predicates["steps_performed"] = CompletionPredicate(
                "steps_performed",
                True,
                f"All {len(step_states)} step attempts performed",
            )

    # 7. Predicate: Verifier Independence (actor == "verifier", never executor)
    non_independent_verifiers = [
        f"{r} (actor={actor})"
        for r, (actor, res, s) in verifier_decisions.items()
        if actor != "verifier"
    ]
    if non_independent_verifiers:
        predicates["verifier_independent"] = CompletionPredicate(
            "verifier_independent",
            False,
            f"Self-verified decisions detected: {non_independent_verifiers}",
        )
        reasons.append(f"executor self-verification: {non_independent_verifiers}")
    else:
        predicates["verifier_independent"] = CompletionPredicate(
            "verifier_independent",
            True,
            "All verifier decisions authored by independent verifier role",
        )

    # 8. Predicate: Commands Green and Valid
    if failed_tool_events:
        # Check if failed tool events were subsequently retried / corrected
        unresolved_tool_failures = []
        for seq, argv, code in failed_tool_events:
            # Check if there is a later successful tool event with same command or retry
            subsequent_success = any(
                rec.get("kind") == "tool_event"
                and rec.get("seq", 0) > seq
                and rec.get("exit_code") == 0
                and rec.get("argv") == argv
                for rec in records
            )
            if not subsequent_success:
                unresolved_tool_failures.append(f"seq {seq} ({argv}) exit {code}")

        if unresolved_tool_failures:
            predicates["commands_green"] = CompletionPredicate(
                "commands_green",
                False,
                f"Failed commands without subsequent success: {unresolved_tool_failures}",
            )
            reasons.append(f"unresolved failed commands: {unresolved_tool_failures}")
        else:
            predicates["commands_green"] = CompletionPredicate(
                "commands_green", True, "All command failures were successfully retried"
            )
    else:
        predicates["commands_green"] = CompletionPredicate(
            "commands_green", True, "All executed commands succeeded"
        )

    # 9. Predicate: No Unresolved Blockers or Corrections
    active_unresolved_corrections = []
    for req_id, cor_seq in corrections_logged.items():
        decision = verifier_decisions.get(req_id)
        if (
            not decision
            or decision[2] <= cor_seq
            or decision[1] not in ("satisfied", "pass")
        ):
            active_unresolved_corrections.append(req_id)

    if active_unresolved_corrections:
        predicates["no_blockers"] = CompletionPredicate(
            "no_blockers",
            False,
            f"Unresolved corrections for requirements: {active_unresolved_corrections}",
        )
        reasons.append(f"unresolved corrections: {active_unresolved_corrections}")
    else:
        predicates["no_blockers"] = CompletionPredicate(
            "no_blockers", True, "No unresolved corrections or blockers"
        )

    # 10. Predicate: Coordinator Terminal Authority
    if not coordinator_authority:
        predicates["coordinator_authority"] = CompletionPredicate(
            "coordinator_authority",
            False,
            "Coordinator terminal authority is absent",
        )
        reasons.append("coordinator terminal authority absent")
    else:
        predicates["coordinator_authority"] = CompletionPredicate(
            "coordinator_authority",
            True,
            "Coordinator terminal authority present",
        )

    all_predicates_pass = all(p.satisfied for p in predicates.values())
    is_comp = all_predicates_pass and (len(reasons) == 0)

    return CompletionEvaluation(
        is_complete=is_comp,
        predicates=predicates,
        missing_evidence=tuple(missing_evidence),
        unresolved_blockers=tuple(unresolved_blockers),
        reasons=tuple(reasons),
    )


def is_complete(
    records: Sequence[Mapping[str, Any]],
    *,
    frozen_requirements: Optional[Sequence[str]] = None,
    coordinator_authority: bool = True,
    expected_head: Optional[str] = None,
    expected_worktree: Optional[str] = None,
    check_filesystem: bool = False,
) -> bool:
    """Return True if and only if all deterministic completion predicates evaluate to True."""
    evaluation = evaluate_completion(
        records,
        frozen_requirements=frozen_requirements,
        coordinator_authority=coordinator_authority,
        expected_head=expected_head,
        expected_worktree=expected_worktree,
        check_filesystem=check_filesystem,
    )
    return evaluation.is_complete


# ==================================================================================================
# runcodes Order 1 (`68nec-ber27`) E-01 / E-02: the deterministic `RUN-*` finding-code vocabulary
# ==================================================================================================
#
# WHAT THIS IS, AND WHAT IT DELIBERATELY IS NOT.
#
# Spec `76hik-sih74` 4.2 fixes 12 stable `RUN-*` finding codes as the deterministic checker's PUBLIC
# vocabulary: each row pins an exact operator-facing message (ending in a recovery command) and a
# failure ACTION. This block is that vocabulary and NOTHING else. It is a NAMING layer over
# predicates that already ship elsewhere in this package; it is NOT a second completion authority.
# `evaluate_completion` / `is_complete` above remain the single completion predicate, and
# `aw ipd finalize` remains the only terminal-transition authority (`verify_roles` reserves terminal
# authority to the coordinator). Nothing here decides completion, and nothing here may claim to.
#
# WHY DATA RATHER THAN BRANCHING LOGIC. The whole policy - 12 codes, their verbatim text, their
# recovery commands, their abort semantics, and how much of the checker actually decides anything -
# has to be readable in ONE place and enumerable by a test. The parallel shipped `EV-*` taxonomy
# (see `validate_evidence`'s docstring at the class list, plus the bare string literals inside its
# conditionals) is the counterexample: those codes are docstring prose plus inline literals, so no
# test can enumerate them and a reworded message drifts silently. This block deliberately
# INTRODUCES the convention `EV-*` should have had. It does NOT refactor `EV-*` into it (out of
# scope for `68nec-ber27`), and the `EV-*` codes are referenced here only as BINDINGS, never renamed.
#
# NO CONSUMER YET, STATED PLAINLY. Wiring these codes into `oc_runipd.py` / `agy_runipd.py` is
# deliberately deferred (`68nec-ber27` OQ-01), so no live run emits any of these codes today. This
# vocabulary lands tested and importable and nothing consults it yet.


class RunFindingCode(NamedTuple):
    """One row of spec `76hik-sih74` 4.2: a stable code, its verbatim text, and its binding.

    Fields:
      * ``code``            - the stable public finding code (spec 4.2 column 1).
      * ``inspects``        - what the check inspects (spec 4.2 column 2), for operator context.
      * ``pass_criterion``  - the pass criterion (spec 4.2 column 3).
      * ``message``         - the VERBATIM operator-facing message template (spec 4.2 column 4),
                              including the trailing recovery command. ``<...>`` placeholders are
                              replaced with quoted concrete values by the caller. Transcribed from
                              the spec, never composed here: a reworded message is a defect, and
                              :func:`spec_message_for` plus the test suite exist to catch one.
      * ``action``          - the VERBATIM failure action (spec 4.2 column 5).
      * ``abort``           - derived tri-state over ``action``: one of :data:`ABORT_ALWAYS`,
                              :data:`ABORT_CONDITIONAL`, :data:`ABORT_NEVER`. See the abort note
                              below; this is an INDEX over the verbatim string, not a new policy.
      * ``abort_classes``   - for an aborting row, the spec-4.1 abort class names that license it.
                              Every entry MUST be a member of :data:`ABORT_CLASSES` (4.1 is
                              EXHAUSTIVE), which :func:`validate_finding_table` enforces.
      * ``binding``         - one of :data:`BOUND`, :data:`UNBOUND_BY_DEPENDENCY`,
                              :data:`UNBOUND_UNBUILT` (E-02).
      * ``predicates``      - for a BOUND row, the shipped symbols that actually decide it, as
                              ``module.symbol`` strings. Recorded as data so a test can prove each
                              one still resolves, which is what stops the mapping rotting silently.
      * ``waiting_on``      - for an UNBOUND row, the missing machinery (and its owner, when one
                              exists). Empty for a BOUND row.
      * ``reachability``    - for a BOUND row, the reachability of each named predicate from runner
                              entrypoints is not stored as a static field (which would rot or slow
                              down import), but is derived lazily and memoized via
                              :func:`predicate_verdicts_for` (or :func:`predicate_reachability_for`).
    """

    code: str
    inspects: str
    pass_criterion: str
    message: str
    action: str
    abort: str
    abort_classes: Tuple[str, ...]
    binding: str
    predicates: Tuple[str, ...]
    waiting_on: str


# ---- abort semantics (spec 76hik-sih74 4.1) -----------------------------------------------------------
#
# THE ACTION IS AS LOAD-BEARING AS THE MESSAGE. Spec 4.1 enumerates the single abort class (Corrupt
# run ledger) and closes with "No other finding may abort the whole queue". So transcribing a message
# while inventing its action would silently license aborting a whole queue on an item-local fault - and
# item-local failure is exactly what lets independent items keep running. Each row's abort tri-state is
# mechanically derived from its verbatim action text via :func:`derive_abort_from_action`
# (segments containing "ABORT RUN": unqualified "ABORT RUN" is always, qualified is conditional,
# absent is never) and gated at runtime by :func:`validate_finding_table` (code RC-ABORT-DERIVATION),
# with tests anchoring the action text to spec 76hik-sih74 Section 4.2 byte for byte.
# Collapsing that distinction into a single boolean is the error this tri-state exists to
# prevent. The counts moved twice and BOTH moves are recorded rather than silently overwritten: this
# comment read "eight ... three" while the table actually held 6 conditional and 5 never even BEFORE
# `RUN-NO-PUSH` was retired (it was already wrong, presumably from an earlier edit), and retiring that
# code then took conditional from 6 to 5. A third drift occurred in commit 544ba188 when
# `RUN-STRUCTURE-PREFLIGHT` moved to never alongside its action text, leaving the comment's tally stale
# until plan 92hev-sec52 replaced the hand count with mechanical derivation. Under the fix-first policy
# (plan 87ric-cus70), only `RUN-LEDGER-INTEGRITY` aborts the run (`ABORT_ALWAYS`), while all other codes
# fail or retry at item level (`ABORT_NEVER`).

ABORT_ALWAYS = "always"
ABORT_CONDITIONAL = "conditional"
ABORT_NEVER = "never"

#: Spec 4.1's EXHAUSTIVE abort-class set, verbatim. Nothing outside this set may abort the queue.
ABORT_CLASSES: Tuple[str, ...] = ("Corrupt run ledger",)


def derive_abort_from_action(action: str) -> str:
    """Derive the abort tri-state (:data:`ABORT_ALWAYS`, :data:`ABORT_CONDITIONAL`, :data:`ABORT_NEVER`)
    from a finding code's verbatim ``action`` string alone.

    The derivation splits ``action`` on ``;`` and inspects segments containing ``ABORT RUN``:
      * absent -> :data:`ABORT_NEVER`
      * exactly ``ABORT RUN`` (unqualified) -> :data:`ABORT_ALWAYS`
      * qualified (e.g. ``ABORT RUN only for ...`` / ``ABORT RUN for ...``) -> :data:`ABORT_CONDITIONAL`

    The stored ``abort`` field on :class:`RunFindingCode` remains the readable index for callers;
    this helper serves as the runtime and test cross-check so the verbatim spec action text
    remains the single authority.
    """
    segments = [s.strip() for s in action.split(";")]
    abort_segments = [s for s in segments if "ABORT RUN" in s]
    if not abort_segments:
        return ABORT_NEVER
    if any(s == "ABORT RUN" for s in abort_segments):
        return ABORT_ALWAYS
    return ABORT_CONDITIONAL


# ---- binding states (E-02) -----------------------------------------------------------------------
#
# WHY A CODE RECORDS ITS OWN BINDING STATE. An unbound code that HONESTLY REPORTS ITSELF UNBOUND is
# safe: a reader and a caller can both see that nothing decides it yet. A code silently wired to a
# predicate that does not answer its question is a fail-OPEN checker - it passes because nothing was
# checked. The second is the failure this three-state field exists to make impossible, so a binding
# is recorded only where a shipped predicate genuinely answers THAT code's question.
#
# REACHABILITY VS EXISTENCE (12fov-pux88). A row being BOUND records that it names shipped deciding
# predicates, but symbol existence does not prove execution reachability from run entrypoints.
# Reachability is measured dynamically across entrypoints by :func:`prove_predicate_reachability`
# and partitioned by :func:`bound_run_finding_codes_reachability`. Prefer recomputing via the
# accessor over trusting static counts.

#: A shipped predicate decides this code; the code is a stable NAME over existing logic.
BOUND = "BOUND"
#: The deciding predicate needs machinery another plan or item owns. Named, not invented.
UNBOUND_BY_DEPENDENCY = "UNBOUND-BY-DEPENDENCY"
#: Nothing in the tree decides this yet, and no plan owns it.
UNBOUND_UNBUILT = "UNBOUND-UNBUILT"

BINDING_STATES: Tuple[str, ...] = (BOUND, UNBOUND_BY_DEPENDENCY, UNBOUND_UNBUILT)


# ---- the 12 codes -------------------------------------------------------------------------------
#
# BINDINGS RE-MEASURED 2026-09-05 (E-02 requires re-verification, not trust). Three of `68nec-ber27`
# finding F3's bindings had changed since F3 was recorded at HEAD `738980ec`, because both plans it
# was waiting on have since EXECUTED:
#
#   * `RUN-HOST-CAPABILITY` is now BOUND, not UNBOUND-BY-DEPENDENCY: `hostcap-01` (`39bij-ram60`)
#     executed and shipped `host_sandbox_profile.preflight_host_capabilities` plus that code's
#     verbatim message.
#     (2026-09-30 note, plan 12fov-pux88): That inference was existence-only; 39bij-ram60 shipped the
#     function without wiring it to a runner call site. Plan 97yen-vuy70 later supplied the missing call
#     site in runner_shared. The row was reported BOUND throughout the intervening period during
#     which no run could emit it. Reachability is now measured by
#     :func:`bound_run_finding_codes_reachability` rather than inferred from symbol existence.
#   * `RUN-BASELINE-OWNERSHIP` is now BOUND, not UNBOUND-UNBUILT: the per-path lease overlap check
#     F3 said nobody had built ships as `worktree_lease.LeaseTable.claim` (`45veg-qep52`), and
#     `dirty_within` decides the pre-existing-dirty-path half.
#   * `RUN-COMMIT-CONTENTS` / `RUN-COMMIT-GATEWAY` stay UNBOUND, but WAITING ON SOMETHING ELSE.
#     `runtrail-01` (`38huh-fuv41`) executed and trailers exist as writers, and `43yiy-kow46` shipped a reader
#     (`ipd_lifecycle._trailer_owned_committed_paths` / `_commit_run_ownership`). Historically,
#     `38huh-fuv41`'s executed receipt recorded at the time that "`RUN-COMMIT-GATEWAY` remains wholly
#     unbuilt" and "nothing in the tree PASSES trailers yet", but both halves have since been
#     overtaken. Writing a trailer is not proving a commit's tree diff equals the item-owned delta, so
#     binding these two now would be exactly the fail-open error described above.
#
# Net as of 2026-09-05: 10 BOUND, 2 UNBOUND-BY-DEPENDENCY, 1 UNBOUND-UNBUILT (F3 recorded 9 / 2 / 2).
#
# RE-MEASURED 2026-12-29 (plan `29huc-saj30`, maintainer resolution of `OQ-01`): 11 BOUND,
# 0 UNBOUND-BY-DEPENDENCY, 0 UNBOUND-UNBUILT over 11 surviving codes. `RUN-COMMIT-CONTENTS` is
# now BOUND to `ipd_lifecycle.verify_run_commit_contents` and
# `ipd_lifecycle._trailer_owned_committed_paths` (wired in `ipd_lifecycle._finalize_precheck_impl`),
# and `RUN-COMMIT-GATEWAY` was RETIRED following the `RUN-NO-PUSH` (`60baj-rag88`) precedent
# because no host intercepts agent shell `git commit` argv; `host_sandbox_profile.CAP_COMMIT_GATEWAY`
# remains declared-never-probed fail-closed and `runner_shared.check_lane_hook_bypass` remains the
# shipped post-hoc hook re-run detector.

RUN_FINDING_CODES: Tuple[RunFindingCode, ...] = (
    RunFindingCode(
        code="RUN-FROZEN-IDENTITY",
        inspects=(
            "Canonical path, stable ID, type, content digest, and action packet digest at each "
            "step boundary"
        ),
        pass_criterion=(
            "Current item is the same frozen identity; any content change is explained by a "
            "completed prior step and followed by a new freeze event"
        ),
        message=(
            "[RUN-FROZEN-IDENTITY] <item> changed outside its recorded step. Contain the item "
            "and inspect identity/ownership with: aw runs show <run-id>"
        ),
        action="FAIL ITEM after containment",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "run_freeze.freeze_requirements",
            "run_freeze.diff_requirements",
            "run_freeze.refuse_drop_or_redefine",
            "run_evidence.validate_evidence[EV-HASH-MISMATCH]",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="RUN-STRUCTURE-PREFLIGHT",
        inspects="Type parser and type-specific structural checker",
        pass_criterion=(
            "File has one known type, one legal status when applicable, and valid required "
            "metadata"
        ),
        message=(
            "[RUN-STRUCTURE-PREFLIGHT] <item> violates <finding-code>: <detail>. Repair it, run "
            "aw check <type> <selector>, then: aw <host> run <selector>"
        ),
        action="REFUSE RUN at freeze before any session",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "ipd_lint.lint_text",
            "ipd_lint.lint_file",
            "check_engine.check_type",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="RUN-BASELINE-OWNERSHIP",
        inspects=(
            "Starting HEAD/index/worktree snapshot, pre-existing dirty paths, active path leases"
        ),
        pass_criterion=(
            "No pre-existing or concurrently leased path overlaps this action's mutation scope"
        ),
        message=(
            "[RUN-BASELINE-OWNERSHIP] <paths> already contain unowned changes or an active "
            "lease. Resolve the owner or wait, then: aw <host> run resume <run-id>"
        ),
        action="FAIL ITEM; cascade dependents; continue independent items",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "worktree_lease.LeaseTable.claim",
            "worktree_lease.assert_worker_scope",
            "run_evidence.dirty_within",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="RUN-LEDGER-INTEGRITY",
        inspects=(
            "Append-only event sequence, schema, record hashes, parent links, packet/evidence "
            "digests"
        ),
        pass_criterion=(
            "Ledger is parseable, monotonic, hash-valid, and all referenced evidence exists"
        ),
        message=(
            "[RUN-LEDGER-INTEGRITY] Run <run-id> has invalid or missing ledger evidence at "
            "<record>. Inspect it with: aw runs verify-ledger <run-id>"
        ),
        action="ABORT RUN",
        abort=ABORT_ALWAYS,
        abort_classes=("Corrupt run ledger",),
        binding=BOUND,
        predicates=(
            "run_ledger_store.RunLedgerStore.verify_chain",
            "run_ledger_store.BrokenChainError",
            "run_evidence.validate_ledger_evidence",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="RUN-HOST-CAPABILITY",
        inspects=(
            "Current descriptor for exact host/version/mode, capability evidence, expiry, and "
            "action requirements"
        ),
        pass_criterion=(
            "Every required host-dependent guarantee is positively supported by current evidence "
            "at the required assurance"
        ),
        message=(
            "[RUN-HOST-CAPABILITY] Host <host> cannot enforce <capability> required by <item> "
            "action <action>. No work started for this item. Choose a capable host or enable and "
            "re-probe that capability, then run: aw <host> run <selector>"
        ),
        action="FAIL ITEM; cascade dependents; continue independent items",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "host_sandbox_profile.preflight_host_capabilities",
            "host_sandbox_profile.format_host_capability_finding",
            "host_sandbox_profile.check_action_capabilities",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="RUN-HOST-ATTEMPT",
        inspects=(
            "Captured argv-list launch event, timeout/cancel state, exit code, stdout/stderr "
            "hashes, terminal envelope"
        ),
        pass_criterion=(
            "Host process was launched by the engine, did not time out, exited 0, and returned a "
            "valid evidence-linked envelope"
        ),
        message=(
            "[RUN-HOST-ATTEMPT] <item> has no valid completed host attempt: <detail>. Inspect "
            "evidence, then retry with: aw <host> run resume <run-id>"
        ),
        action=(
            "RETRY for spawn, nonzero, timeout, or stall failures; FAIL ITEM for cancellation or "
            "exhausted budget"
        ),
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "run_evidence.capture_command",
            "run_evidence.validate_evidence[EV-FAILED-EXIT]",
            "run_evidence.validate_evidence[EV-MISSING-OUTPUT]",
            "run_evidence.validate_evidence[EV-COMMAND-MISMATCH]",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="RUN-FRESH-VERIFIER",
        inspects="Verifier session ID, parentage, packet digest, verifier findings envelope",
        pass_criterion=(
            "Verifier used a fresh session with no executor-session inheritance and addressed the "
            "frozen predicates"
        ),
        message=(
            "[RUN-FRESH-VERIFIER] <item> has no valid independent verification attempt. Retry "
            "verification with: aw <host> run resume <run-id>"
        ),
        action="RETRY, then FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "agy_verifier.assert_distinct_sessions",
            "agy_verifier.run_fresh_verifier",
            "run_evidence.validate_evidence[EV-EXECUTOR-VERIFIER]",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="RUN-SCOPE-DELTA",
        inspects=(
            "`git diff` and untracked paths from the step baseline through the candidate terminal "
            "commit"
        ),
        pass_criterion=(
            "Every action-owned changed path matches the frozen scope; pre-existing and other-run "
            "paths are excluded"
        ),
        message=(
            "[RUN-SCOPE-DELTA] <item> changed out-of-scope paths: <paths>. Revert the changes or "
            "record a justification widening scope, then run: aw <host> run resume <run-id>"
        ),
        action=(
            "RETRY (revert or justify), then FAIL ITEM after containment; cascade dependents; "
            "continue independent items"
        ),
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "ipd_lifecycle._frozen_scope_paths",
            "ipd_lifecycle._reconcile_scope",
            "check_engine.check_scope_drift",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="RUN-COMMIT-CONTENTS",
        inspects=(
            "Run-owned commits identified by immutable run/item trailers, commit parents, trees, "
            "and action-owned delta"
        ),
        pass_criterion=(
            "A required commit exists; its path union equals the action-owned delta; it contains "
            "no unrelated or pre-existing changes; commit parentage is reconciled"
        ),
        message=(
            "[RUN-COMMIT-CONTENTS] Commit <sha> does not contain exactly the paths owned by "
            "<item>: <detail>. The item was quarantined. Correct its work in a new attempt with: "
            "aw <host> run <selector>"
        ),
        action="FAIL ITEM after containment",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "ipd_lifecycle.verify_run_commit_contents",
            "ipd_lifecycle._trailer_owned_committed_paths",
        ),
        waiting_on="",
    ),
    # `RUN-COMMIT-GATEWAY` WAS HERE AND IS RETIRED, not lost. Removed 2026-12-29 by maintainer
    # ruling (`29huc-saj30` `OQ-01`), following the `RUN-NO-PUSH` (`60baj-rag88`) retirement
    # precedent: spec `76hik-sih74` 4.2 no longer carries the row, so the vocabulary must not
    # either. Its `pass_criterion` promised that the engine, not the agent, invoked
    # `git commit ... -- <explicit paths>` as an argv list with no `-a`, broad add, shell string,
    # or `git commit --no-verify`, and NO host intercepts agent shell `git commit` argv. What was
    # withdrawn is the unbuilt Section 4.2 reporting promise, not a protection:
    # `host_sandbox_profile.CAP_COMMIT_GATEWAY` (`supports_commit_gateway`) stays declared-never-
    # probed fail-closed, and `runner_shared.check_lane_hook_bypass` remains the shipped post-hoc
    # hook re-run detector (catching content-refused bypasses in a disposable worktree without
    # claiming argv observation). DO NOT REINTRODUCE THE CODE BOUND TO A PRESENCE CHECK OR TO
    # `git_commit_helper.offer_commit` / `check_lane_hook_bypass`: a helper the driver chooses to
    # call or a post-hoc content check does not intercept agent shell `git commit` argv.
    # `RUN-NO-PUSH` WAS HERE AND IS RETIRED, not lost. Removed 2026-09-08 by maintainer decision
    # (commit `b23d447d`), executed by plan `60baj-rag88`: spec `76hik-sih74` 4.2 no longer carries the row, so
    # the vocabulary must not either. Its `pass_criterion` promised "Capability preflight proved push
    # denial" and it aborted the run on an attempted push, and NOTHING in this repository ever
    # enforced either. What was withdrawn is the PROMISE, not a protection: the maintainer ruled on
    # 60baj-rag88 OQ-02 that `supports_deny_push` and the unconsumed action verdicts be removed (plan
    # `68fom-buh40`, backlog `19hos-som28`). Building was declined on measured grounds rather than cost: a `pre-push`
    # hook falls to `--no-verify`, a driver-side helper such as `git_commit_helper.offer_commit` falls
    # to invoking `git` directly, and a config value falls to the agent rewriting it, so a genuine
    # boundary means OS-level enforcement (the `87xez-fut48` sandbox line of work). DO NOT REINTRODUCE THE
    # CODE BOUND TO A PRESENCE CHECK: inferring push prevention from a helper's, hook's, or flag's
    # mere existence is forbidden (`host_sandbox_profile` module docstring) and converts today's safe
    # fail-closed state into a fail-OPEN checker, which is strictly worse than having no code at all.
    RunFindingCode(
        code="RUN-CHECK-FRESHNESS",
        inspects=(
            "Check command end times, final product-change time, checked HEAD/worktree digest, "
            "captured outputs"
        ),
        pass_criterion=(
            "Every required check ran after the last relevant change against the exact candidate "
            "state; exit was 0 and required output was nonempty"
        ),
        message=(
            "[RUN-CHECK-FRESHNESS] Check <recipe> is missing, stale, or failed for <item>. Run "
            "the registered check through the runner, then: aw <host> run resume <run-id>"
        ),
        action="RETRY, then FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "run_evidence.validate_evidence[EV-STALE-HEAD]",
            "run_evidence.validate_evidence[EV-WRONG-CWD]",
            "run_evidence.validate_evidence[EV-WRONG-WORKTREE]",
            "run_evidence.validate_evidence[EV-TRUNCATED-OUTPUT]",
            "run_evidence.get_git_head",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="RUN-CROSS-TREE",
        inspects="Full deterministic repository checker",
        pass_criterion=(
            "All reference, release-gate, dependency, status/location, naming, and index "
            "invariants pass"
        ),
        message=(
            "[RUN-CROSS-TREE] Repository invariant <finding-code> failed after <item>: <detail>. "
            "Contain the item, repair it, run aw check all, then: aw <host> run resume <run-id>"
        ),
        action="FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "check_engine.check_types",
            "check_engine.check_refs",
            "check_engine.check_release_gate_consistency",
            "check_engine.check_ipd_dependencies",
        ),
        waiting_on="",
    ),
)

#: Code -> row, for O(1) lookup by callers that hold only a code string.
RUN_FINDING_CODES_BY_CODE: Dict[str, RunFindingCode] = {
    row.code: row for row in RUN_FINDING_CODES
}


def run_finding_codes() -> Tuple[str, ...]:
    """The 11 stable finding codes of spec `76hik-sih74` 4.2, in spec order."""
    return tuple(row.code for row in RUN_FINDING_CODES)


def spec_message_for(code: str, **placeholders: Any) -> str:
    """Render a code's VERBATIM spec message, optionally substituting ``<...>`` placeholders.

    With no placeholders the spec template is returned unchanged, which is what a test asserts
    against the spec text. Each ``placeholders`` key names a bare placeholder token (``item``,
    ``run_id`` for ``<run-id>``, ``finding_code`` for ``<finding-code>``, and so on): underscores
    map to hyphens, so ``run_id="r1"`` replaces ``<run-id>``. An UNKNOWN code raises `KeyError`
    rather than returning a plausible-looking string, because a typo'd code must not silently
    produce a message no operator can act on.
    """
    row = RUN_FINDING_CODES_BY_CODE[code]
    message = row.message
    for key, value in placeholders.items():
        message = message.replace("<" + key.replace("_", "-") + ">", str(value))
    return message


def may_abort_run(code: str) -> bool:
    """True when this finding may EVER abort the whole queue (always or conditionally).

    Deliberately reports "may", not "does": spec 4.1 licenses conditional codes to abort only
    under a named abort class (derived from action text via :func:`derive_abort_from_action` and
    enforced by :func:`validate_finding_table`), so a caller deciding to abort must also
    establish that class. Use :func:`abort_classes_for` for it. Reading a conditional row as an
    unconditional abort would let an item-local fault stop a whole queue, which spec 4.1's closing
    rule forbids.
    """
    return RUN_FINDING_CODES_BY_CODE[code].abort in (ABORT_ALWAYS, ABORT_CONDITIONAL)


def abort_classes_for(code: str) -> Tuple[str, ...]:
    """The spec-4.1 abort classes that license aborting on this finding (empty when it never may)."""
    return RUN_FINDING_CODES_BY_CODE[code].abort_classes


def bound_run_finding_codes() -> Tuple[str, ...]:
    """The codes a shipped predicate actually decides today."""
    return tuple(row.code for row in RUN_FINDING_CODES if row.binding == BOUND)


def unbound_run_finding_codes() -> Tuple[str, ...]:
    """The codes that exist as NAMES with no predicate behind them yet.

    An honest caller reporting one of these must say the check did not run. Treating an unbound code
    as a passing check is the fail-open reading this vocabulary is built to prevent.
    """
    return tuple(row.code for row in RUN_FINDING_CODES if row.binding != BOUND)


# ---- reachability prover and accessors (12fov-pux88 / E-02, E-03, E-05) -------------------------------

REACHABLE = "reachable"
UNREACHABLE = "unreachable"
UNRESOLVED = "unresolved"
PREDICATE_REACHABILITY_VERDICTS: Tuple[str, ...] = (
    REACHABLE,
    UNREACHABLE,
    UNRESOLVED,
)

DEFAULT_ENTRYPOINT_MODULES: Tuple[str, ...] = (
    "runners.oc",
    "runners.agy",
    "runner_shared",
)


class BoundReachabilityPartition(NamedTuple):
    """The reachability partition of BOUND codes in :data:`RUN_FINDING_CODES`."""

    reachable: Tuple[str, ...]
    unreachable: Tuple[str, ...]


_REACHABILITY_CACHE: Dict[
    Tuple[str, Tuple[str, ...]],
    Tuple[Set[str], Dict[str, Set[str]], Dict[str, Set[str]]],
] = {}


def _build_reachability_graph(
    package_dir: Path,
    entrypoints: Tuple[str, ...],
) -> Tuple[Set[str], Dict[str, Set[str]], Dict[str, Set[str]]]:
    """Parse modules under package_dir and build name-keyed transitive reachability closure."""
    py_files = sorted(
        p
        for p in package_dir.rglob("*.py")
        if not any(part.startswith(".") for part in p.relative_to(package_dir).parts)
    )
    defined_func_names: Set[str] = set()
    defs_by_mod: Dict[str, Set[str]] = defaultdict(set)
    module_classes: Dict[str, Set[str]] = defaultdict(set)
    by_fn: Dict[str, List[ast.AST]] = defaultdict(list)
    top_nodes: Dict[str, List[ast.AST]] = defaultdict(list)

    for p in py_files:
        rel = p.relative_to(package_dir)
        if rel.name == "__init__.py":
            mod = ".".join(rel.parts[:-1]) if len(rel.parts) > 1 else "__init__"
        else:
            mod = ".".join(rel.with_suffix("").parts)
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
        except (SyntaxError, UnicodeDecodeError, OSError):
            continue
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                defined_func_names.add(node.name)
                defs_by_mod[mod].add(node.name)
                by_fn[node.name].append(node)
            elif isinstance(node, ast.ClassDef):
                module_classes[mod].add(node.name)
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        defined_func_names.add(item.name)
                        defs_by_mod[mod].add(item.name)
                        defs_by_mod[mod].add(f"{node.name}.{item.name}")
                        by_fn[item.name].append(item)
            else:
                top_nodes[mod].append(node)

    _Name = ast.Name
    _Attribute = ast.Attribute
    _AST = ast.AST
    _list = list

    def _collect_refs(root: ast.AST, out: Set[str]) -> None:
        stack: List[ast.AST] = [root]
        pop = stack.pop
        append = stack.append
        while stack:
            n = pop()
            t = type(n)
            if t is _Name:
                nid = n.id  # type: ignore[attr-defined]
                if nid in defined_func_names:
                    out.add(nid)
                continue
            if t is _Attribute:
                attr = n.attr  # type: ignore[attr-defined]
                if attr in defined_func_names:
                    out.add(attr)
                v = n.value  # type: ignore[attr-defined]
                if isinstance(v, _AST):
                    append(v)
                continue
            for field in n._fields:
                v = getattr(n, field, None)
                if isinstance(v, _AST):
                    append(v)
                elif type(v) is _list:
                    for x in v:
                        if isinstance(x, _AST):
                            append(x)

    ep_names = {
        ep[len("agent_workflows.") :] if ep.startswith("agent_workflows.") else ep
        for ep in entrypoints
    }
    frontier: Set[str] = set()
    for ep in ep_names:
        for fn in defs_by_mod.get(ep, ()):
            frontier.add(fn.split(".")[-1])
        for top_node in top_nodes.get(ep, ()):
            _collect_refs(top_node, frontier)

    reachable: Set[str] = set(frontier)
    queue: List[str] = list(frontier)
    while queue:
        curr = queue.pop()
        nodes = by_fn.get(curr)
        if not nodes:
            continue
        neighbors: Set[str] = set()
        for node in nodes:
            _collect_refs(node, neighbors)
        for neighbor in neighbors:
            if neighbor not in reachable:
                reachable.add(neighbor)
                queue.append(neighbor)

    return reachable, defs_by_mod, module_classes


def prove_predicate_reachability(
    predicate: str,
    *,
    entrypoints: Optional[Iterable[str]] = None,
    package_dir: Optional[Union[Path, str]] = None,
) -> str:
    """Compute whether a dotted ``module.symbol`` predicate is reachable from runner entrypoints.

    Returns a three-valued verdict:
      * ``'reachable'``: reachable from the entrypoint frontier via the transitive name-keyed call graph.
      * ``'unreachable'``: symbol definition exists in the module as a function or method, but no transitive
        call path from entrypoints reaches it.
      * ``'unresolved'``: no definition of the symbol exists as a function or method in the named module
        (this covers rotted symbol mappings as well as non-function symbols like exception classes).

    Entrypoints default to the three runner modules (:mod:`runners.oc`, :mod:`runners.agy`, :mod:`runner_shared`).
    Any trailing ``[...]`` qualification (e.g. ``validate_evidence[EV-HASH-MISMATCH]``) is stripped before
    resolution.

    DELIBERATE OVER-APPROXIMATION AND ASYMMETRY OF VERDICTS (12fov-pux88 / E-02):
    Name-keyed edges over-approximate reach: if any function body mentions a name that matches a defined
    function or method anywhere in the package, an edge is created. A ``'reachable'`` verdict is therefore
    weaker than a formal proof of reachability. Conversely, an ``'unreachable'`` verdict is STRONG: if no
    reachable function mentions the name, execution cannot reach it. Validation in :func:`validate_finding_table`
    (via ``RC-UNREACHABLE-BINDING``) keys strictly on this strong direction: it refuses a BOUND row only when
    NO named predicate is reachable.

    Two known consequences of this design:
      1. A method name shared by an unrelated class creates a false edge (over-approximation).
      2. A local variable or keyword argument matching a defined method name creates a false edge
         (over-approximation); for example, ``worktree_lease.LeaseTable.claim`` is reported reachable
         (measured 2026-10-12) via the ``claim`` local in ``verifier_corroboration.match_claims_to_observed``
         despite having zero real ``.claim(`` call sites in the package.
    """
    if entrypoints is None:
        ep_tuple = DEFAULT_ENTRYPOINT_MODULES
    else:
        ep_tuple = tuple(sorted(entrypoints))

    pkg_path = (
        Path(package_dir).resolve()
        if package_dir is not None
        else Path(__file__).parent.resolve()
    )
    key = (str(pkg_path), ep_tuple)
    if key not in _REACHABILITY_CACHE:
        _REACHABILITY_CACHE[key] = _build_reachability_graph(pkg_path, ep_tuple)

    reachable, defs_by_mod, module_classes = _REACHABILITY_CACHE[key]

    clean = re.sub(r"\[.*\]$", "", predicate.strip())
    if clean.startswith("agent_workflows."):
        clean = clean[len("agent_workflows.") :]
    mod = ""
    sym = ""
    parts = clean.split(".")
    for split_idx in range(len(parts) - 1, 0, -1):
        candidate_mod = ".".join(parts[:split_idx])
        if candidate_mod in defs_by_mod or candidate_mod in module_classes:
            mod = candidate_mod
            sym = ".".join(parts[split_idx:])
            break
    if not mod or not sym:
        return UNRESOLVED

    target_name = sym.split(".")[-1]
    mod_defs = defs_by_mod.get(mod, set())
    mod_classes = module_classes.get(mod, set())
    if sym in mod_defs or (
        target_name in mod_defs
        and any(sym.startswith(f"{cls}.") for cls in mod_classes)
    ):
        if target_name in reachable:
            return REACHABLE
        return UNREACHABLE

    return UNRESOLVED


predicate_reachability = prove_predicate_reachability


def predicate_verdicts_for(row_or_code: Union[RunFindingCode, str]) -> Dict[str, str]:
    """Return a mapping of predicate -> verdict for each predicate named by a code or row.

    Derived lazily and memoized so the graph build is paid at most once per process and only
    when requested. Row literals and NamedTuple field definitions remain untouched.
    """
    if isinstance(row_or_code, str):
        row = RUN_FINDING_CODES_BY_CODE.get(row_or_code)
        if row is None:
            # Check IPD_EXEC_FINDING_CODES_BY_CODE and SPEC_76HIK_FINDING_CODES_BY_CODE if available
            row = globals().get("IPD_EXEC_FINDING_CODES_BY_CODE", {}).get(row_or_code)
        if row is None:
            row = globals().get("SPEC_76HIK_FINDING_CODES_BY_CODE", {}).get(row_or_code)
        if row is None:
            raise KeyError(f"Unknown finding code: {row_or_code!r}")
    else:
        row = row_or_code

    result: Dict[str, str] = {}
    for pred in row.predicates:
        result[pred] = prove_predicate_reachability(pred)
    return result


predicate_reachability_for = predicate_verdicts_for


def bound_run_finding_codes_reachability() -> BoundReachabilityPartition:
    """Return the partition of BOUND finding codes by measured reachability.

    Returns a :class:`BoundReachabilityPartition` with ``reachable`` containing codes that have
    at least one reachable predicate, and ``unreachable`` containing codes where no predicate is
    reachable.

    NOTE (F-09): This accessor partitions :data:`RUN_FINDING_CODES` specifically, not every
    ``RUN-*`` code that may be emitted across the package.
    """
    reachable_codes: List[str] = []
    unreachable_codes: List[str] = []
    for row in RUN_FINDING_CODES:
        if row.binding != BOUND:
            continue
        verdicts = predicate_verdicts_for(row)
        if any(v == REACHABLE for v in verdicts.values()):
            reachable_codes.append(row.code)
        else:
            unreachable_codes.append(row.code)
    return BoundReachabilityPartition(tuple(reachable_codes), tuple(unreachable_codes))


bound_reachability_partition = bound_run_finding_codes_reachability


def _validate_finding_row(
    row: RunFindingCode,
    _fail: Callable[[str, str, str, str], None],
    expected_prefix: Union[str, Tuple[str, ...]],
    *,
    allow_embedded_code_prefix: bool = False,
    allow_uncolon_aw_recovery: bool = False,
) -> None:
    where = row.code
    prefixes: Tuple[str, ...] = (
        (expected_prefix,) if isinstance(expected_prefix, str) else expected_prefix
    )
    if not any(row.code.startswith(p) for p in prefixes):
        prefix_label = (
            f"{prefixes[0]}*"
            if len(prefixes) == 1
            else " or ".join(f"{p}*" for p in prefixes)
        )
        _fail(
            "RC-NAME",
            where,
            f"{row.code!r} is not a {prefix_label} code",
            "bad code name",
        )
    if row.binding not in BINDING_STATES:
        _fail(
            "RC-BINDING",
            where,
            f"unknown binding state {row.binding!r}",
            "unknown binding state",
        )
    if row.binding == BOUND:
        if not row.predicates:
            _fail(
                "RC-BINDING",
                where,
                "BOUND code names no deciding predicate",
                "a BOUND code must name the shipped predicate that decides it",
            )
        else:
            verdicts = predicate_verdicts_for(row)
            if not any(v == REACHABLE for v in verdicts.values()):
                unreachable_list = [f"{p} ({v})" for p, v in verdicts.items()]
                _fail(
                    "RC-UNREACHABLE-BINDING",
                    where,
                    f"BOUND code {row.code} has no reachable predicates: {', '.join(unreachable_list)}",
                    "a BOUND code must have at least one reachable predicate",
                )
        if row.waiting_on:
            _fail(
                "RC-BINDING",
                where,
                "BOUND code also declares waiting_on",
                "a BOUND code waits on nothing",
            )
    else:
        if row.predicates:
            _fail(
                "RC-BINDING",
                where,
                "unbound code names predicates",
                "an unbound code must not claim a deciding predicate",
            )
        if not row.waiting_on:
            _fail(
                "RC-BINDING",
                where,
                "unbound code does not say what it waits on",
                "an unbound code must name the missing machinery",
            )
    if row.abort not in (ABORT_ALWAYS, ABORT_CONDITIONAL, ABORT_NEVER):
        _fail(
            "RC-ABORT",
            where,
            f"unknown abort state {row.abort!r}",
            "bad abort state",
        )
    derived_abort = derive_abort_from_action(row.action)
    if row.abort != derived_abort:
        _fail(
            "RC-ABORT-DERIVATION",
            where,
            f"code {row.code}: stored abort {row.abort!r} disagrees with derived {derived_abort!r} from action {row.action!r}",
            "abort tri-state must derive from action text",
        )
    for cls in row.abort_classes:
        if cls not in ABORT_CLASSES:
            _fail(
                "RC-ABORT-CLASS",
                where,
                f"{cls!r} is not one of spec 4.1's abort classes",
                "spec 4.1's abort-class set is exhaustive",
            )
    if row.abort == ABORT_NEVER and row.abort_classes:
        _fail(
            "RC-ABORT-CLASS",
            where,
            "a never-aborting code names abort classes",
            "only an aborting code may name an abort class",
        )
    if row.abort != ABORT_NEVER and not row.abort_classes:
        _fail(
            "RC-ABORT-CLASS",
            where,
            "an aborting code names no spec 4.1 abort class",
            "an abort must cite an enumerated abort class",
        )
    code_tag = "[" + row.code + "]"
    has_code_tag = (
        (code_tag in row.message)
        if allow_embedded_code_prefix
        else row.message.startswith(code_tag)
    )
    if not has_code_tag:
        _fail(
            "RC-MESSAGE",
            where,
            "message does not begin with its own [CODE] prefix",
            "operator-facing message must carry its code",
        )
    has_recovery = (": aw " in row.message) or (
        allow_uncolon_aw_recovery and ("with aw " in row.message)
    )
    if not has_recovery:
        _fail(
            "RC-RECOVERY",
            where,
            "message does not end in a recovery command",
            "spec 4.1: every recovery message ends with a command",
        )


def validate_finding_table() -> EvidenceValidationResult:
    """Self-check the table's internal invariants (not the spec text; a test asserts that).

    Enforced here so a later edit cannot quietly break a structural rule:
      * exactly 11 codes, each unique, each named ``RUN-*``;
      * every ``binding`` is a known state, and BOUND rows carry at least one predicate while
        unbound rows carry none and name what they wait on;
      * every ``abort`` is a known tri-state, every ``abort`` tri-state agrees with the
        mechanical derivation from its ``action`` string (:func:`derive_abort_from_action`),
        every ``abort_classes`` entry is one of spec 4.1's abort classes (4.1 is exhaustive), an
        aborting row names at least one class, and a never-aborting row names none;
      * every message begins with its own ``[CODE]`` prefix and ends in a recovery command
        (spec 4.1: "Every recovery message ends with a command").
    """
    findings: List[EvidenceFinding] = []

    def _fail(code: str, where: str, message: str, reason: str) -> None:
        findings.append(EvidenceFinding(code, where, message, reason))

    if len(RUN_FINDING_CODES) != 11:
        _fail(
            "RC-COUNT",
            "RUN_FINDING_CODES",
            f"spec 76hik-sih74 4.2 defines 11 codes, table has {len(RUN_FINDING_CODES)}",
            "finding-code table size does not match the spec",
        )
    seen: Set[str] = set()
    for row in RUN_FINDING_CODES:
        where = row.code
        if row.code in seen:
            _fail(
                "RC-DUPLICATE", where, f"duplicate code {row.code!r}", "duplicate code"
            )
        seen.add(row.code)
        _validate_finding_row(row, _fail, "RUN-")
    return EvidenceValidationResult(len(findings) == 0, tuple(findings))


# ==================================================================================================
# Spec `76hik-sih74` 4.6 One-off IPD execution verification finding codes (`96ruh-tor56`, `77zav-vaf49`)
# ==================================================================================================
#
# WHAT THIS TABLE IS (AND IS NOT).
# Spec `76hik-sih74` Section 4.6 specifies eleven `IPD-EXEC-*` finding codes. Originally (`96ruh-tor56`)
# this table carried only the three pre-transition rows; plan `77zav-vaf49` expanded it to all 11
# Section 4.6 rows with honest per-clause binding states: 9 `BOUND` to shipped, reachable predicates in
# `ipd_lifecycle`, `ipd_lint`, `ipd_schema`, `runner_shared`, and `check_engine`, and 2 kept honestly
# `UNBOUND_BY_DEPENDENCY` (`IPD-EXEC-E-COMPLETE`, `IPD-EXEC-V-EVIDENCE`) citing graduated backlog
# `20pic-dex34` (Set `execrecord`, approved specification `34yef-mak44`).
#
# WHY A SEPARATE TABLE AND NOT APPENDED TO `RUN_FINDING_CODES`.
# Appending these rows to `RUN_FINDING_CODES` breaks `validate_finding_table()` at runtime with
# `RC-COUNT` and `RC-NAME`. Those tripwires are deliberate and load-bearing. `IPD_EXEC_FINDING_CODES`
# stays its own Section 4.6 family table, and `SPEC_76HIK_FINDING_CODES` below unifies all 10 tables.
#
# PER-CLAUSE COVERAGE MEASUREMENT (THE LOAD-BEARING ANTI-FAIL-OPEN PIN).
# Spec `76hik-sih74` 4.6 requires of `IPD-EXEC-E-COMPLETE` that every E item "has an action receipt or
# artifact binding", and of `IPD-EXEC-V-EVIDENCE` "nonempty concrete observed evidence, and valid
# evidence bound to the matching E item and candidate state" with inspects naming "evidence IDs,
# captured commands/artifacts". Driving `ipd_lint.lint_file(..., checkpoint="pre-transition")` over a
# synthetic plan with gibberish `Observed evidence` and no receipts emits ZERO `IPD-S40x` diagnostics
# (pinned by `tests/test_ipd_exec_finding_codes.py::IpdExecFindingCodesTests.test_binding_honesty_e05`).
# Writing `BOUND` on those two rows before structured execution records (`20pic-dex34` / `34yef-mak44`)
# ship would create a fail-OPEN checker.
IPD_EXEC_FINDING_CODES: Tuple[RunFindingCode, ...] = (
    RunFindingCode(
        code="IPD-EXEC-READY",
        inspects=(
            "Frozen status, approval receipt where applicable, resolved dependency statement, "
            "dependency satisfaction, and pre-execution lint"
        ),
        pass_criterion=(
            "Status was `approved` or `auto-approved`; every dependency was satisfied; "
            "pre-execution lint passed before product mutation"
        ),
        message=(
            "[IPD-EXEC-READY] <id6> was not execution-ready at baseline: <detail>. Repair the "
            "item or dependencies, then run: aw <host> run <id6> --with-dependencies"
        ),
        action=(
            "FAIL ITEM before mutation; use dependency-not-met when the statement is valid "
            "but unsatisfied"
        ),
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "ipd_lifecycle.begin",
            "ipd_lint.lint_file",
            "runner_shared.dependency_status_detailed",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="IPD-EXEC-BEGIN-RECEIPT",
        inspects=(
            "Begin receipt containing plan digest, requirements, Scope-Paths, `Item-Dependencies`, "
            "baseline HEAD/worktree digest, actor, timestamp, retry budget, and host capabilities"
        ),
        pass_criterion=(
            "Receipt predates mutation and exactly matches the frozen plan, graph, policy, "
            "capability proof, and baseline"
        ),
        message=(
            "[IPD-EXEC-BEGIN-RECEIPT] <id6> has no valid pre-mutation freeze receipt. Contain "
            "any partial work and start a clean execution with: aw <host> run <id6>"
        ),
        action="FAIL ITEM after containment",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "ipd_lifecycle.begin",
            "ipd_lifecycle.finalize_precheck",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="IPD-EXEC-EV-BIJECTION",
        inspects="E and V IDs and targets",
        pass_criterion=(
            "Every E item has exactly one matching-suffix V item and no orphan or duplicate exists"
        ),
        message=(
            "[IPD-EXEC-EV-BIJECTION] <id6> has invalid E/V mapping: <detail>. Contain the item, "
            "correct and re-review the IPD, then: aw <host> run <id6>"
        ),
        action="FAIL ITEM after containment",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "ipd_schema.bijection_errors",
            "ipd_lint.lint_file",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="IPD-EXEC-E-COMPLETE",
        inspects="Execution checklist",
        pass_criterion="Every E item is checked and has an action receipt or artifact binding",
        message=(
            "[IPD-EXEC-E-COMPLETE] <id6> has incomplete execution items: <E-ids>. "
            "Complete them, then: aw <host> run resume <run-id>"
        ),
        action="RETRY, then FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=UNBOUND_BY_DEPENDENCY,
        predicates=(),
        waiting_on=(
            "semantic action-receipt and artifact-binding checks in ipd_lint.check_checkpoint "
            "(live backlog 98vek-hot86; structural op: finalize records already shipped via "
            "20pic-dex34 / 34yef-mak44). `ipd_lint.check_checkpoint` emits not 'performed' at "
            "pre-transition and `ipd_schema.execution_row_error` enforces checkbox agreement "
            "(IPD-S401), but nothing checks whether an E item has an action receipt or artifact binding"
        ),
    ),
    RunFindingCode(
        code="IPD-EXEC-V-EVIDENCE",
        inspects=(
            "Validation rows, result tokens, observed-evidence fields, evidence IDs, "
            "captured commands/artifacts"
        ),
        pass_criterion=(
            "Every V item has a passing result, nonempty concrete observed evidence, "
            "and valid evidence bound to the matching E item and candidate state"
        ),
        message=(
            "[IPD-EXEC-V-EVIDENCE] <id6> lacks valid passing evidence for <V-ids>: <detail>. "
            "Re-run those validations, then: aw <host> run resume <run-id>"
        ),
        action="RETRY, then FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=UNBOUND_BY_DEPENDENCY,
        predicates=(),
        waiting_on=(
            "concrete evidence-ID and non-gibberish validation in ipd_lint.check_checkpoint "
            "(live backlog 98vek-hot86; structural op: finalize records already shipped via "
            "20pic-dex34 / 34yef-mak44). `ipd_lint.check_checkpoint` checks non-empty observed "
            "evidence and 'pass' result, `ipd_schema.validation_row_error` enforces checkbox "
            "agreement (IPD-S402), and `ipd_schema.cross_state_error` checks E/V state consistency "
            "(IPD-S403), but nothing inspects evidence IDs, captured commands/artifacts, or validates "
            "that evidence is concrete rather than arbitrary text"
        ),
    ),
    RunFindingCode(
        code="IPD-EXEC-SCOPE",
        inspects="Frozen Scope-Paths and complete action-owned path delta",
        pass_criterion=(
            "Every changed path is in scope. Each declared but untouched scope entry is either "
            "irrelevant by deterministic rule or has a structured, explicit acknowledgement; no "
            "free-form waiver suffices"
        ),
        message=(
            "[IPD-EXEC-SCOPE] <id6> has scope mismatch. Outside: <outside>; declared but "
            "unexplained: <untouched>. Outside changes were quarantined and restored. Correct or "
            "re-review the plan, then run: aw <host> run <id6>"
        ),
        action=(
            "FAIL ITEM after containment for outside paths; RETRY for unexplained untouched paths"
        ),
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "ipd_lifecycle._reconcile_scope",
            "ipd_lifecycle.finalize_precheck",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="IPD-EXEC-PRE-TRANSITION",
        inspects="Pre-transition linter at candidate product state",
        pass_criterion="Linter passes before terminal mutation; all validations and attribution fields conform",
        message=(
            "[IPD-EXEC-PRE-TRANSITION] <id6> cannot finalize: <finding-code> <detail>. "
            "Fix it, run aw ipd lint <id6> --phase pre-transition, then: aw <host> run resume <run-id>"
        ),
        action="RETRY, then FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "ipd_lifecycle.finalize_precheck",
            "ipd_lint.lint_file",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="IPD-EXEC-TERMINAL-TRANSACTION",
        inspects="Journal, old and new path, status, lifecycle commit, file digest",
        pass_criterion=(
            "One journaled transaction moved the IPD from `pending/` to `executed/`, changed "
            "status to `executed`, appended execution history, and committed the exact "
            "product/lifecycle paths"
        ),
        message=(
            "[IPD-EXEC-TERMINAL-TRANSACTION] <id6> is not in one provable executed terminal "
            "state: <detail>. Recover the transaction with: aw <host> run resume <run-id>"
        ),
        action="FAIL ITEM for a known recoverable/incomplete transaction, or after containment",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "ipd_lifecycle.finalize",
            "ipd_lifecycle.finalize_journal_path",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="IPD-EXEC-POST-TRANSITION",
        inspects="Post-transition linter and committed destination",
        pass_criterion="Linter passes at the committed executed path and the status/directory agree",
        message=(
            "[IPD-EXEC-POST-TRANSITION] Executed IPD <id6> fails <finding-code>: <detail>. Do "
            "not edit the executed plan; create a corrective IPD, then inspect: aw runs show <run-id>"
        ),
        action="FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "ipd_lifecycle.finalize",
            "ipd_lint.lint_file",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="IPD-EXEC-REFERENCES",
        inspects=(
            "`Item-Dependencies`, `Blocks-Release`, `From-Backlog`, `From-Spec`, backlog handoff, "
            "spec implementation links, and release record"
        ),
        pass_criterion=(
            "Every reference resolves; dependencies remain equal to the reviewed freeze; "
            "inherited release gates match; no done/implemented source dropped an active release gate"
        ),
        message=(
            "[IPD-EXEC-REFERENCES] <id6> breaks cross-tree invariant <finding-code>: <detail>. "
            "Contain the item, repair the source or gate, run aw check all, then: aw <host> run <id6>"
        ),
        action="FAIL ITEM after containment",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "check_engine.check_refs",
            "check_engine.check_release_gate_consistency",
            "check_engine.check_ipd_dependencies",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="IPD-EXEC-WORKTREE-CLEAN",
        inspects="Item-owned paths in index and isolated worktree after lifecycle commit",
        pass_criterion=(
            "No item-owned modification or untracked file remains outside the verified commit set"
        ),
        message=(
            "[IPD-EXEC-WORKTREE-CLEAN] <id6> left uncommitted owned paths: <paths>. Quarantine "
            "and restore them, then run: aw <host> run <id6>"
        ),
        action="FAIL ITEM after containment",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "ipd_lifecycle.finalize_precheck",
            "ipd_lifecycle.finalize",
        ),
        waiting_on="",
    ),
)

#: Code -> row, for O(1) lookup by callers that hold only a code string.
IPD_EXEC_FINDING_CODES_BY_CODE: Dict[str, RunFindingCode] = {
    row.code: row for row in IPD_EXEC_FINDING_CODES
}


def ipd_exec_finding_codes() -> Tuple[str, ...]:
    """The 11 finding codes of spec `76hik-sih74` 4.6, in spec order."""
    return tuple(row.code for row in IPD_EXEC_FINDING_CODES)


def ipd_exec_spec_message_for(code: str, **placeholders: Any) -> str:
    """Render an IPD-EXEC code's VERBATIM spec message, substituting ``<...>`` placeholders.

    With no placeholders the spec template is returned unchanged. Each ``placeholders`` key names
    a bare placeholder token (e.g. ``id6`` for ``<id6>``, ``run_id`` for ``<run-id>``, etc.):
    underscores map to hyphens. An UNKNOWN code raises `KeyError`.
    """
    row = IPD_EXEC_FINDING_CODES_BY_CODE[code]
    message = row.message
    for key, value in placeholders.items():
        k = key.replace("_", "-")
        message = message.replace("<" + k + ">", str(value))
        message = message.replace("<" + k.lower() + ">", str(value))
        message = message.replace("<" + k.upper() + ">", str(value))
        if "-" in k:
            first, rest = k.split("-", 1)
            message = message.replace(
                "<" + first.upper() + "-" + rest.lower() + ">", str(value)
            )
    return message


def validate_ipd_exec_finding_table() -> EvidenceValidationResult:
    """Self-check IPD_EXEC_FINDING_CODES table's internal invariants.

    Enforced here so a later edit cannot quietly break a structural rule:
      * exactly 11 codes, each unique, each named ``IPD-EXEC-*``;
      * every ``binding`` is a known state, and BOUND rows carry at least one predicate while
        unbound rows carry none and name what they wait on;
      * every ``abort`` is a known tri-state, every ``abort_classes`` entry is one of spec 4.1's
        enumerated abort classes, an aborting row names at least one class, and a never-aborting row names none;
      * every message begins with its own ``[CODE]`` prefix and contains a recovery command
        (spec 4.1: "Every recovery message ends with a command").
    """
    findings: List[EvidenceFinding] = []

    def _fail(code: str, where: str, message: str, reason: str) -> None:
        findings.append(EvidenceFinding(code, where, message, reason))

    if len(IPD_EXEC_FINDING_CODES) != 11:
        _fail(
            "RC-COUNT",
            "IPD_EXEC_FINDING_CODES",
            f"spec 76hik-sih74 4.6 defines 11 codes, table has {len(IPD_EXEC_FINDING_CODES)}",
            "finding-code table size does not match the spec",
        )
    seen: Set[str] = set()
    for row in IPD_EXEC_FINDING_CODES:
        where = row.code
        if row.code in seen:
            _fail(
                "RC-DUPLICATE", where, f"duplicate code {row.code!r}", "duplicate code"
            )
        seen.add(row.code)
        _validate_finding_row(row, _fail, "IPD-EXEC-")
    return EvidenceValidationResult(len(findings) == 0, tuple(findings))


# ==================================================================================================
# Spec `76hik-sih74` Sections 4.3-4.5 and 4.7-4.11 family tables and unified registry (`77zav-vaf49`)
# ==================================================================================================

#: Section 4.3: Cross-item dependency verification (5/5 BOUND).
IPD_DEP_FINDING_CODES: Tuple[RunFindingCode, ...] = (
    RunFindingCode(
        code="IPD-DEP-STATEMENT",
        inspects=(
            "Metadata position, field count/value, creation/cutover provenance, lifecycle phase, "
            "and canonical grammar"
        ),
        pass_criterion=(
            "Exactly one well-formed `Item-Dependencies` value exists and is not `unresolved`; "
            "only an eligible pre-cutover terminal IPD may omit it under the grandfather advisory"
        ),
        message=(
            "[IPD-DEP-STATEMENT] IPD <id6> has <missing/unresolved/malformed> Item-Dependencies: "
            "<detail>. Assess dependencies with aw ipd dependencies set <id6> none or aw ipd "
            "dependencies set <id6> <edge>..., then run: aw check plans"
        ),
        action="FAIL ITEM before session; eligible terminal grandfather is advisory-only",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "ipd_schema.parse_item_dependencies",
            "check_engine.evaluate_ipd_dependencies",
            "ipd_lint.check_item_dependencies",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="IPD-DEP-RESOLUTION",
        inspects="Every typed id6 edge against the frozen repository identity index",
        pass_criterion=(
            "Each edge resolves to exactly one real item of the required type; the source does "
            "not target itself"
        ),
        message=(
            "[IPD-DEP-RESOLUTION] IPD <id6> dependency <edge> does not resolve: <detail>. "
            "Correct it with aw ipd dependencies set <id6> <edge>..., then run: aw check all"
        ),
        action="FAIL ITEM for zero matches; REFUSE RUN before any session for identity/type ambiguity",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "check_engine.build_dependency_index",
            "check_engine.build_federated_dependency_index",
            "check_engine.evaluate_ipd_dependencies",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="IPD-DEP-ACYCLIC",
        inspects="Full declared IPD dependency graph, including targets outside the selected queue",
        pass_criterion=(
            "No strongly connected component contains more than one node and no self-loop exists"
        ),
        message=(
            "[IPD-DEP-ACYCLIC] Dependency cycle detected: <ordered-cycle>. Break an incorrect "
            "edge with aw ipd dependencies set <id6> <edge>..., then run: aw check plans"
        ),
        action=(
            "FAIL every IPD in the cyclic component; SKIP DEPENDENCY-NOT-MET for their "
            "transitive dependents; continue disconnected components"
        ),
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "ipd_schema.item_dependency_cycles",
            "check_engine.evaluate_ipd_dependencies",
            "runner_shared.analyze_freeze_dependencies",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="IPD-DEP-SATISFIED",
        inspects="Frozen edge requirements plus current repository state and in-run verified outcomes",
        pass_criterion=(
            "Every `executed`, `exists`, and `state` edge meets its exact satisfaction rule "
            "before the IPD starts"
        ),
        message=(
            "[IPD-DEP-SATISFIED] IPD <id6> requires <edge>, but observed <state>. Item skipped "
            "dependency-not-met. Satisfy or include the prerequisite, then run: "
            "aw <host> run <id6> --with-dependencies"
        ),
        action="SKIP DEPENDENCY-NOT-MET; no session or mutation",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "runner_shared.enforce_dependency_preflight",
            "runner_shared.dependency_status_detailed",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="IPD-DEP-CASCADE",
        inspects=(
            "Final outcome graph, root blocker, all reverse-reachable dependents, reason chains, "
            "and process events"
        ),
        pass_criterion=(
            "Every dependent of a failed, unmet, terminally unsatisfied, capability-refused, or "
            "needs-input node is recorded `skipped`/`dependency_not_met`; none started a host "
            "session; each chain reaches one root cause"
        ),
        message=(
            "[IPD-DEP-CASCADE] IPD <id6> depends on unavailable <parent-id>; root cause is "
            "<root-id>:<root-reason>. Item skipped dependency-not-met. Resolve the chain, then "
            "run: aw <host> run <id6> --with-dependencies"
        ),
        action="SKIP DEPENDENCY-NOT-MET; if a dependent already ran, FAIL ITEM and contain it",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "runner_shared.cascade_dependency_blocked",
            "runner_shared.dependency_reasons",
        ),
        waiting_on="",
    ),
)

#: Section 4.4: IPD review verification (7/7 BOUND).
IPD_REVIEW_FINDING_CODES: Tuple[RunFindingCode, ...] = (
    RunFindingCode(
        code="IPD-REVIEW-INPUT-COMPLETE",
        inspects=(
            "Author-phase parser, shared dependency evaluator, and closed placeholder scan at "
            "the frozen input digest"
        ),
        pass_criterion=(
            "All required sections and metadata exist; `Item-Dependencies` is resolved, well "
            "formed, referentially valid, and acyclic; E/V rows are bijective; no unresolved "
            "authoring sentinel exists"
        ),
        message=(
            "[IPD-REVIEW-INPUT-COMPLETE] <id6> is still a stub: <findings>. Resolve dependencies "
            "and finish authoring, run aw ipd lint <id6> --phase author, then: aw <host> run <id6>"
        ),
        action="SKIP ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "ipd_lint.lint_file",
            "check_engine.evaluate_ipd_dependencies",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="IPD-REVIEW-LEGAL-TRANSITION",
        inspects="Before/after status, lifecycle receipt, actor, and disposition directory",
        pass_criterion=(
            "`draft` first moved to `to-review` through the setter; the reviewed result is "
            "`reviewed` in `pending/`; an IPD re-review runs `to-review` -> `reviewed` after "
            "tool-authored demotion"
        ),
        message=(
            "[IPD-REVIEW-LEGAL-TRANSITION] <id6> did not reach reviewed through a legal "
            "tool-authored transition. Repair with aw ipd set to-review <id6> --message "
            '"ready for review", then: aw <host> run resume <run-id>'
        ),
        action="RETRY, then FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "lifecycle_policy.evaluate_transition",
            "ipd_lifecycle.validate_transition",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="IPD-REVIEW-HISTORY",
        inspects=(
            ".aw/records/meta/<id6>.jsonl review events, status-set receipt, run ID, actor, "
            "timestamp, summary"
        ),
        pass_criterion=(
            "Exactly one new verdict-bearing review entry binds the prior digest, resulting "
            "digest, run ID, and reviewer action; progress entries without a verdict token are "
            "allowed"
        ),
        message=(
            "[IPD-REVIEW-HISTORY] <id6> has no valid review history receipt for run <run-id>. "
            "Restore the tool-authored history, then: aw <host> run resume <run-id>"
        ),
        action="RETRY, then FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "review_sequence.check_S7",
            "review_sequence.structural_diff",
            "review_sequence.count_verdict_bearing_entries",
            "reviews.record_review",
            "plan_readiness.is_plan_review_approved",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="IPD-REVIEW-IDENTITY",
        inspects=(
            "ID, Set, Order, filename grammar, `Item-Dependencies`, optional `Blocks-Release`, "
            "and source links"
        ),
        pass_criterion=(
            "Stable identity is unchanged; dependency changes remain well formed and cause a new "
            "review freeze; any Set/Order change used the naming authority; release/source links "
            "remain resolvable"
        ),
        message=(
            "[IPD-REVIEW-IDENTITY] Review changed protected identity or broke <field> on <id6>. "
            "Contain the item, repair it, run aw check all, then: aw <host> run <id6>"
        ),
        action="FAIL ITEM after containment",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "check_engine.check_types",
            "check_engine.evaluate_ipd_dependencies",
            "check_engine.check_refs",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="IPD-REVIEW-NO-PRODUCT-MUTATION",
        inspects="Action-owned delta",
        pass_criterion=(
            "Only the IPD, tool-owned indexes/history, and run evidence changed; product source "
            "paths did not"
        ),
        message=(
            "[IPD-REVIEW-NO-PRODUCT-MUTATION] Plan review modified product paths: <paths>. The "
            "item was quarantined. Start a clean review with: aw <host> run <id6>"
        ),
        action="FAIL ITEM after containment",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "runner_shared.check_review_lane_artifacts",
            "runner_shared._filter_lifecycle_record_paths",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="IPD-REVIEW-LINT",
        inspects="Reviewed-phase structural linter and shared dependency evaluator",
        pass_criterion=(
            "Linter passes, including dependency statement, metadata, section order, E/V "
            "bijection, validation methods, open questions, and status/location"
        ),
        message=(
            "[IPD-REVIEW-LINT] Reviewed IPD <id6> fails <finding-code>: <detail>. Fix it, run "
            "aw ipd lint <id6> --phase reviewed, then: aw <host> run resume <run-id>"
        ),
        action="RETRY, then FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "ipd_lint.lint_file",
            "check_engine.evaluate_ipd_dependencies",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="IPD-REVIEW-ORCHESTRATOR-READY",
        inspects="For an orchestrator plan, the Section 2.5d check after the review turn",
        pass_criterion=(
            "The orchestrator is ready for review; a review that leaves it unready did not "
            "reach `reviewed`"
        ),
        message=(
            "[IPD-REVIEW-ORCHESTRATOR-READY] Orchestrator <id6> is not ready for review: "
            "<findings>. Add or finish the named children, then: aw <host> run resume <run-id>"
        ),
        action="RETRY, then FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=("orchestrator_readiness.review_readiness",),
        waiting_on="",
    ),
)

#: Section 4.5: IPD approval verification (2/2 BOUND).
IPD_APPROVAL_FINDING_CODES: Tuple[RunFindingCode, ...] = (
    RunFindingCode(
        code="IPD-HUMAN-APPROVAL",
        inspects=(
            "Interactive gate record, actor, approver, timestamp, reviewed digest, resulting "
            "status"
        ),
        pass_criterion=(
            "Human explicitly approved the exact reviewed digest; setter wrote `approved` and "
            "a human receipt"
        ),
        message=(
            "[IPD-HUMAN-APPROVAL] <id6> has no human approval for its current digest. Approve "
            'it with: aw ipd set approved <id6> --by-human --message "<reason>"'
        ),
        action="NEEDS INPUT",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "lifecycle_policy.evaluate_transition",
            "plan_readiness.approval_refusals",
            "plan_readiness.review_staleness_index",
            "plan_readiness.is_plan_review_approved",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="IPD-AUTO-APPROVAL",
        inspects="Original flags, reviewed digest, automated approval receipt, resulting status",
        pass_criterion=(
            "Original run used `--full-auto`; setter wrote `auto-approved`; receipt actor is "
            "runtime and does not claim human approval"
        ),
        message=(
            "[IPD-AUTO-APPROVAL] <id6> has invalid automated approval evidence. Contain the "
            "item, return it to reviewed with aw ipd set reviewed <id6> --message "
            '"invalid automated approval", then run: aw <host> run <id6>'
        ),
        action="FAIL ITEM after containment",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "lifecycle_policy.evaluate_transition",
            "plan_readiness.approval_refusals",
            "plan_readiness.is_plan_review_approved",
        ),
        waiting_on="",
    ),
)

#: Section 4.7: Reusable IPD execution verification (3/3 BOUND).
IPD_REUSE_FINDING_CODES: Tuple[RunFindingCode, ...] = (
    RunFindingCode(
        code="IPD-REUSE-SOURCE-STABLE",
        inspects="Reusable IPD path, status, dependency statement, and pre/post digest",
        pass_criterion=(
            "Source remains in `reusable/`, status remains `reusable`, dependencies were "
            "satisfied at instance start, and its bytes are unchanged by the instance"
        ),
        message=(
            "[IPD-REUSE-SOURCE-STABLE] Reusable IPD <id6> was mutated or moved. Quarantine the "
            "instance, restore the standing source, then run: aw <host> run <id6>"
        ),
        action="FAIL ITEM after containment",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "reusable_ipd.verify_reusable_source_stable",
            "ipd_lifecycle.begin",
            "runner_shared.dependency_status_detailed",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="IPD-REUSE-INSTANCE",
        inspects="Frozen instance record keyed by run ID, E/V results, evidence and commits",
        pass_criterion=(
            "A separate instance record contains the frozen plan digest, every passing V result, "
            "evidence bindings, scope delta, and commit set"
        ),
        message=(
            "[IPD-REUSE-INSTANCE] Reusable IPD <id6> lacks a complete verified instance record. "
            "Re-run missing checks, then: aw <host> run resume <run-id>"
        ),
        action="RETRY, then FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "reusable_ipd.verify_reusable_instance_record",
            "reusable_ipd.write_reusable_instance_record",
            "runner_shared.complete_reusable_ipd_instance",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="IPD-REUSE-NO-TERMINAL-MOVE",
        inspects="Git diff and lifecycle events",
        pass_criterion="No move to `executed/` and no `executed` status transition occurred",
        message=(
            "[IPD-REUSE-NO-TERMINAL-MOVE] Reusable IPD <id6> was incorrectly terminalized. "
            "Quarantine the item, restore the standing record, then run: aw <host> run <id6>"
        ),
        action="FAIL ITEM after containment",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "reusable_ipd.verify_reusable_no_terminal_move",
            "ipd_lifecycle.finalize",
            "artifact_meta.validate_transition_edge",
        ),
        waiting_on="",
    ),
)

#: Section 4.8: Spec verification (14/14 BOUND).
SPEC_FINDING_CODES: Tuple[RunFindingCode, ...] = (
    RunFindingCode(
        code="SPEC-REVIEW-COMPLETE",
        inspects="Deterministic spec completeness parser and placeholder scan",
        pass_criterion=(
            "Required purpose, requirements, decisions, acceptance criteria, open-question "
            "dispositions, metadata, and history section exist; no sentinel remains"
        ),
        message=(
            "[SPEC-REVIEW-COMPLETE] Spec <id6> is not reviewable: <findings>. Complete it, run "
            "aw check specs <id6>, then: aw <host> run <id6>"
        ),
        action="SKIP ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "specs.check_spec_completeness",
            "specs.validate_spec",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="SPEC-REVIEW-TRANSITION",
        inspects="Before/after status, status-set receipt, history, action-owned paths",
        pass_criterion=(
            "Legal `draft -> to-review -> reviewed` or `to-review -> reviewed` transition "
            "occurred through setters; only spec/index/run-evidence paths changed"
        ),
        message=(
            "[SPEC-REVIEW-TRANSITION] Spec <id6> did not reach reviewed through a legal "
            "tool-authored transition. Repair it with aw spec set to-review <id6> --message "
            '"ready for review", then: aw <host> run resume <run-id>'
        ),
        action="RETRY, then FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "lifecycle_policy.evaluate_transition",
            "specs.run_set",
            "check_engine.check_spec_review_attestation",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="SPEC-REVIEW-STRUCTURE",
        inspects="Spec checker after review",
        pass_criterion="Status, typed gates, history, naming, links, and metadata all pass",
        message=(
            "[SPEC-REVIEW-STRUCTURE] Spec <id6> fails <finding-code>: <detail>. Fix it, run "
            "aw check specs <id6>, then: aw <host> run resume <run-id>"
        ),
        action="RETRY, then FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "specs.validate_spec",
            "specs.validate_spec_state",
            "specs.run_check",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="SPEC-APPROVAL-AUTHORITY",
        inspects="Human gate record, approved digest, setter receipt, status history",
        pass_criterion=(
            "A human approved the exact reviewed digest and the setter wrote `approved`; actor "
            "is human"
        ),
        message=(
            "[SPEC-APPROVAL-AUTHORITY] Spec <id6> requires genuine human approval for its "
            "current digest. Approve it with: aw spec set approved <id6> --by-human --message "
            '"<reason>"'
        ),
        action="NEEDS INPUT",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "lifecycle_policy.evaluate_transition",
            "specs.run_set",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="SPEC-PLAN-COUNT",
        inspects="Baseline/current IPD inventory and `From-Spec` links",
        pass_criterion=(
            "At least one active IPD links to the spec ID and every new one does; previously "
            "produced active IPDs carrying the same `From-Spec` are this action's continued "
            "output (Section 3.3), not duplicates. Only a SECOND active Set for the same item, "
            "or an IPD whose `From-Spec` names a different item, fails."
        ),
        message=(
            "[SPEC-PLAN-COUNT] Spec <id6> produced <count> new linked IPDs; expected at least "
            "one, each carrying From-Spec. Quarantine the authoring action, reconcile duplicates, "
            "run aw check all, then: aw <host> run <id6>"
        ),
        action="FAIL ITEM after containment",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=("production_checks.spec_plan_count",),
        waiting_on="",
    ),
    RunFindingCode(
        code="SPEC-PLAN-CONFORMANCE",
        inspects=(
            "New IPD parser, author/review-ready linter, source link, scope, resolved dependency "
            "field, and E/V rows"
        ),
        pass_criterion=(
            "New IPD is canonical, `to-review`, in `pending/`, has `From-Spec: <id6>`, concrete "
            "Scope-Paths, a resolved `Item-Dependencies` statement, and conformant E/V checklists"
        ),
        message=(
            "[SPEC-PLAN-CONFORMANCE] Generated IPD <plan-id> for spec <id6> fails <finding-code>: "
            "<detail>. Fix it with the IPD authoring tools, then: aw <host> run resume <run-id>"
        ),
        action="RETRY, then FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=("production_checks.spec_plan_conformance",),
        waiting_on="",
    ),
    RunFindingCode(
        code="SPEC-PLAN-SET",
        inspects="Every produced orchestrator plan, evaluated by Section 2.5d (the probe may be asked)",
        pass_criterion=(
            "Every produced orchestrator is ready for review; a passing verdict is recorded for "
            "its current text"
        ),
        message=(
            "[SPEC-PLAN-SET] Orchestrator <plan-id> produced from spec <id6> is not ready for "
            "review: <findings>. Fix it with the IPD authoring tools, then: "
            "aw <host> run resume <run-id>"
        ),
        action="RETRY, then FAIL ITEM after containment",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=("production_checks.spec_plan_set",),
        waiting_on="",
    ),
    RunFindingCode(
        code="SPEC-PLAN-TRACE",
        inspects="Spec requirements/acceptance IDs and IPD trace links",
        pass_criterion=(
            "Every mandatory spec requirement maps to at least one E item and every acceptance "
            "criterion maps to at least one V item; there are no unknown references"
        ),
        message=(
            "[SPEC-PLAN-TRACE] Generated IPD <plan-id> does not cover spec items: <ids>. Correct "
            "and sync the IPD, then: aw <host> run resume <run-id>"
        ),
        action="RETRY, then FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=("production_checks.spec_plan_trace",),
        waiting_on="",
    ),
    RunFindingCode(
        code="SPEC-PLAN-GATE-CARRY",
        inspects="Spec/IPD `Blocks-Release` values",
        pass_criterion=(
            "A spec release gate is copied exactly to the IPD; an absent spec gate is not invented"
        ),
        message=(
            "[SPEC-PLAN-GATE-CARRY] Spec <id6> and IPD <plan-id> disagree on Blocks-Release. "
            "Quarantine the handoff, correct it, run aw check all, then: aw <host> run <id6>"
        ),
        action="FAIL ITEM after containment",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=("production_checks.spec_plan_gate_carry",),
        waiting_on="",
    ),
    RunFindingCode(
        code="SPEC-IMPLEMENTING-TRANSITION",
        inspects="Spec status/history and IPD citation",
        pass_criterion=(
            "Spec moved `approved -> implementing` through the setter only after the conformant "
            "IPD commit; history cites the IPD path and commit"
        ),
        message=(
            "[SPEC-IMPLEMENTING-TRANSITION] Spec <id6> lacks a valid implementing transition "
            "tied to <plan-id>. Repair with aw spec set implementing <id6> --evidence "
            "<plan-path>, then: aw <host> run resume <run-id>"
        ),
        action="RETRY, then FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=("production_checks.spec_implementing_transition",),
        waiting_on="",
    ),
    RunFindingCode(
        code="SPEC-LINKED-PLANS",
        inspects="All IPDs with `From-Spec: <id6>`",
        pass_criterion="At least one linked plan exists; IDs are unique; no active requirement is orphaned",
        message=(
            "[SPEC-LINKED-PLANS] Implementing spec <id6> has no complete linked plan set: "
            "<detail>. Author or repair the plan, then: aw <host> run <id6>"
        ),
        action="FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "production_checks.spec_linked_plans",
            "autoclose.evaluate_spec_autoclose",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="SPEC-CHILD-OUTCOMES",
        inspects="Child run records and current IPD states",
        pass_criterion=(
            "Every required linked plan is independently verified `executed`; "
            "superseded/not-executed plans have an approved replacement or explicit spec disposition"
        ),
        message=(
            "[SPEC-CHILD-OUTCOMES] Spec <id6> still has incomplete linked plans: <plan-ids>. "
            "Run the next plan with: aw <host> run <plan-id>"
        ),
        action="FAIL ITEM; block spec completion",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "production_checks.spec_child_outcomes",
            "autoclose.evaluate_spec_autoclose",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="SPEC-IMPLEMENTED-EVIDENCE",
        inspects="Proposed evidence citation, target path/ID/commit, executed IPD validation evidence",
        pass_criterion=(
            "Every citation resolves to current in-tree evidence and proves all mandatory spec "
            "requirements through executed IPDs"
        ),
        message=(
            "[SPEC-IMPLEMENTED-EVIDENCE] Spec <id6> cannot be marked implemented; evidence "
            "<citation> is missing or incomplete. Repair evidence, then: "
            "aw <host> run resume <run-id>"
        ),
        action="RETRY, then FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "production_checks.spec_implemented_evidence",
            "autoclose.evaluate_spec_autoclose",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="SPEC-IMPLEMENTED-TRANSITION",
        inspects="Status setter receipt and history",
        pass_criterion=(
            "Legal `implementing -> implemented` transition was tool-authored after all evidence "
            "checks; history contains resolvable citations"
        ),
        message=(
            "[SPEC-IMPLEMENTED-TRANSITION] Spec <id6> has an unauthorized or unsupported "
            "implemented status. Contain the item, restore implementing with aw spec set "
            'implementing <id6> --message "implementation evidence incomplete", then: '
            "aw <host> run <id6>"
        ),
        action="FAIL ITEM after containment",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "production_checks.spec_implemented_transition",
            "autoclose.close_spec_autoclose",
        ),
        waiting_on="",
    ),
)

#: Section 4.9: Backlog graduation verification (6/6 BOUND).
BACKLOG_FINDING_CODES: Tuple[RunFindingCode, ...] = (
    RunFindingCode(
        code="BACKLOG-GRADUATE-COUNT",
        inspects="Baseline/current IPDs and `From-Backlog` links",
        pass_criterion=(
            "At least one active IPD links to the backlog ID and every new one does; previously "
            "produced active IPDs carrying the same `From-Backlog` are this action's continued "
            "output (Section 3.4), not duplicates. Only a SECOND active Set for the same item, "
            "or an IPD whose `From-Backlog` names a different item, fails."
        ),
        message=(
            "Zero IPDs authored: `[BACKLOG-GRADUATE-COUNT] Backlog <id6> produced 0 linked IPDs; "
            "expected at least one IPD carrying From-Backlog. No plan was authored; inspect the "
            "turn log for why no plan was written, then re-run with: aw <host> run <id6>` (omits "
            "quarantine-and-reconcile wording because no plan files exist). Unlinked/mislinked "
            "plans or duplicate Sets: names the offending plan IDs or Sets and keeps `Quarantine "
            "the action, reconcile them, run aw check all, then: aw <host> run <id6>`."
        ),
        action="FAIL ITEM after containment",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=("production_checks.backlog_graduate_count",),
        waiting_on="",
    ),
    RunFindingCode(
        code="BACKLOG-GRADUATE-IPD",
        inspects=(
            "Each new IPD's linter result, status/location, scope, resolved dependency field, "
            "and E/V rows"
        ),
        pass_criterion=(
            "EVERY generated IPD is canonical, `to-review`, in `pending/`, has resolved "
            "`Item-Dependencies`, and is conformant"
        ),
        message=(
            "`[BACKLOG-GRADUATE-IPD] IPD <plan-id> generated from backlog <id6> fails "
            "<finding-code>: <detail>. Fix it [in preserved lane worktree <lane-rel>], then: "
            "aw <host> run resume <run-id> --retry-incomplete (or re-run single item: "
            "aw <host> run <id6>)` (names the repository-relative preserved lane worktree path "
            'when isolated and matches `item["refusal"]["remedy"]`)'
        ),
        action="RETRY, then FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=("production_checks.backlog_graduate_ipd",),
        waiting_on="",
    ),
    RunFindingCode(
        code="BACKLOG-GRADUATE-SET",
        inspects="Every produced orchestrator plan, evaluated by Section 2.5d (the probe may be asked)",
        pass_criterion=(
            "Every produced orchestrator is ready for review; a passing verdict is recorded for "
            "its current text; only then may the item be set `graduated`"
        ),
        message=(
            "[BACKLOG-GRADUATE-SET] Orchestrator <plan-id> produced from backlog <id6> is not "
            "ready for review: <findings>. Fix it with the IPD authoring tools, then: "
            "aw <host> run resume <run-id>"
        ),
        action="RETRY, then FAIL ITEM after containment",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=("production_checks.backlog_graduate_set",),
        waiting_on="",
    ),
    RunFindingCode(
        code="BACKLOG-GATE-HANDOFF",
        inspects="Backlog/IPD `Blocks-Release`, `From-Backlog`, active release resolution",
        pass_criterion=(
            "If backlog blocks release R, every generated IPD (or the generated spec) also blocks "
            "R before the item is set `graduated`; all references resolve"
        ),
        message=(
            "[BACKLOG-GATE-HANDOFF] Backlog <id6> did not preserve release gate <release> on IPD "
            "<plan-id>. Quarantine the handoff, correct the fields, run aw check all, then: "
            "aw <host> run <id6>"
        ),
        action="FAIL ITEM after containment",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=("production_checks.backlog_gate_handoff",),
        waiting_on="",
    ),
    RunFindingCode(
        code="BACKLOG-GRADUATE-LEGITIMACY",
        inspects="Backlog setter receipt, status/history, handoff evidence",
        pass_criterion=(
            "Backlog changed `open -> graduated` through the setter only after the handoff "
            "commit; history cites the generated artifacts; the item was NOT set `done`"
        ),
        message=(
            "[BACKLOG-GRADUATE-LEGITIMACY] Backlog <id6> was transitioned without a valid "
            "handoff, or was closed `done` instead of `graduated`. Contain the item, restore it "
            'with aw backlog set open <id6> --message "handoff incomplete", then: '
            "aw <host> run <id6>"
        ),
        action="FAIL ITEM after containment",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=("production_checks.backlog_graduate_legitimacy",),
        waiting_on="",
    ),
    RunFindingCode(
        code="BACKLOG-CROSS-TREE",
        inspects="Full cross-tree checker",
        pass_criterion=(
            "No dangling gate, mismatched gate, orphaned live blocker, or dangling source link "
            "exists"
        ),
        message=(
            "[BACKLOG-CROSS-TREE] Backlog handoff violates <finding-code>: <detail>. Quarantine "
            "the item, repair it, run aw check all, then: aw <host> run <id6>"
        ),
        action="FAIL ITEM after containment",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=("production_checks.backlog_cross_tree",),
        waiting_on="",
    ),
)

#: Section 4.10: Prompt verification (1 BOUND, 6 UNBOUND-BY-DEPENDENCY citing 24qim-bev60).
PROMPT_FINDING_CODES: Tuple[RunFindingCode, ...] = (
    RunFindingCode(
        code="PROMPT-CONTRACT-PARSE",
        inspects="Frozen prompt `Run contract`",
        pass_criterion=(
            "Contract has only known fields; scope grammar and recipe names are valid; policy "
            "combinations are consistent"
        ),
        message=(
            "[PROMPT-CONTRACT-PARSE] Prompt <path> has an invalid run contract: <detail>. Fix "
            "it, run aw check prompts <selector>, then: aw <host> run <selector>"
        ),
        action="FAIL ITEM before execution",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=UNBOUND_BY_DEPENDENCY,
        predicates=(),
        waiting_on=(
            "tracked .prompt.md dispatch and Run contract parser "
            "(blocked sibling backlog item 24qim-bev60, deferred past 2.0.0)"
        ),
    ),
    RunFindingCode(
        code="PROMPT-SOURCE-FROZEN",
        inspects="Prompt digest and action packet",
        pass_criterion=(
            "Prompt did not change during its own execution unless explicitly listed as an "
            "expected path"
        ),
        message=(
            "[PROMPT-SOURCE-FROZEN] Prompt <path> changed after dispatch. Quarantine the item, "
            "review the new instructions, and start: aw <host> run <selector>"
        ),
        action="FAIL ITEM after containment",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=UNBOUND_BY_DEPENDENCY,
        predicates=(),
        waiting_on=(
            "tracked .prompt.md dispatch and Run contract source-freeze verification "
            "(blocked sibling backlog item 24qim-bev60, deferred past 2.0.0)"
        ),
    ),
    RunFindingCode(
        code="PROMPT-CHANGE-POLICY",
        inspects="Baseline/current delta",
        pass_criterion=(
            "`required` has a nonempty owned delta; `forbidden` has none; `optional` accepts either"
        ),
        message=(
            "[PROMPT-CHANGE-POLICY] Prompt <path> expected <policy> but observed <delta-summary>. "
            "Correct the work, then: aw <host> run resume <run-id>"
        ),
        action="RETRY, then FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=UNBOUND_BY_DEPENDENCY,
        predicates=(),
        waiting_on=(
            "tracked .prompt.md dispatch and Run contract Change-Policy verification "
            "(blocked sibling backlog item 24qim-bev60, deferred past 2.0.0)"
        ),
    ),
    RunFindingCode(
        code="PROMPT-EXPECTED-PATHS",
        inspects="Expected path existence, type, and optional digest",
        pass_criterion="Every declared path exists and any declared digest matches",
        message=(
            "[PROMPT-EXPECTED-PATHS] Prompt <path> is missing or mismatches expected artifacts: "
            "<paths>. Correct them, then: aw <host> run resume <run-id>"
        ),
        action="RETRY, then FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=UNBOUND_BY_DEPENDENCY,
        predicates=(),
        waiting_on=(
            "tracked .prompt.md dispatch and Run contract Expected-Paths verification "
            "(blocked sibling backlog item 24qim-bev60, deferred past 2.0.0)"
        ),
    ),
    RunFindingCode(
        code="PROMPT-CHECK-RECIPES",
        inspects="Repository recipe registry and fresh captured recipe results",
        pass_criterion=(
            "Every declared recipe exists, ran as an argv list after the last change, exited 0, "
            "and produced required output"
        ),
        message=(
            "[PROMPT-CHECK-RECIPES] Prompt <path> failed check recipe <recipe>: <detail>. "
            "Correct the work, then: aw <host> run resume <run-id>"
        ),
        action="RETRY, then FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=UNBOUND_BY_DEPENDENCY,
        predicates=(),
        waiting_on=(
            "repository check-recipe registry and tracked .prompt.md dispatch "
            "(blocked sibling backlog item 24qim-bev60, deferred past 2.0.0)"
        ),
    ),
    RunFindingCode(
        code="PROMPT-COMMIT-POLICY",
        inspects="Commit field, action-owned delta, commit gateway receipt",
        pass_criterion=(
            "`required` has an exact path-scoped commit; `forbidden` has no run-owned commit"
        ),
        message=(
            "[PROMPT-COMMIT-POLICY] Prompt <path> violates Commit: <policy>. Quarantine the item "
            "and retry through the runner with: aw <host> run <selector>"
        ),
        action="FAIL ITEM after containment",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=UNBOUND_BY_DEPENDENCY,
        predicates=(),
        waiting_on=(
            "tracked .prompt.md dispatch and Run contract Commit policy verification "
            "(blocked sibling backlog item 24qim-bev60, deferred past 2.0.0)"
        ),
    ),
    RunFindingCode(
        code="PROMPT-UNVERIFIABLE",
        inspects=(
            "Absence of a valid contract, original acknowledgement, host completion, and "
            "aggregate policy"
        ),
        pass_criterion=(
            "Without a contract, final item state is `ran`, verification is `unavailable`, and "
            "no automatic commit occurs. Default aggregation treats it as non-success; frozen "
            "`--unverifiable-ok` treats it as neutral only for aggregate exit calculation"
        ),
        message=(
            "[PROMPT-UNVERIFIABLE] Prompt <path> ran, but verification is unavailable. Add a Run "
            "contract and run again with aw <host> run <selector>, or explicitly accept aggregate "
            "neutrality with --unverifiable-ok"
        ),
        action=(
            "Final `ran`, verification `unavailable`; exit contribution 1 by default or neutral "
            "under `--unverifiable-ok`; no retry"
        ),
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "run_evidence.aggregate_run_exit",
            "runner_shared.run_exit_code",
        ),
        waiting_on="",
    ),
)

#: Section 4.11: Research, release, and walkthrough skip verification (3/3 BOUND).
NONRUN_FINDING_CODES: Tuple[RunFindingCode, ...] = (
    RunFindingCode(
        code="NONRUN-TYPE-VALID",
        inspects="Type-specific parser, status/outcome when present, naming and location",
        pass_criterion="Record is structurally valid for its non-runnable type",
        message=(
            "[NONRUN-TYPE-VALID] <path> is not a valid <type>: <detail>. Repair it and run: "
            "aw check <type> <selector>"
        ),
        action="FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=("check_engine.check_type",),
        waiting_on="",
    ),
    RunFindingCode(
        code="NONRUN-NO-ATTEMPT",
        inspects="Run ledger, process events, action-owned delta",
        pass_criterion=(
            "No executor or verifier session started and no repository mutation was attributed "
            "to the item"
        ),
        message=(
            "[NONRUN-NO-ATTEMPT] Non-runnable <type> <path> unexpectedly started work or changed "
            "<paths>. Quarantine the item and inspect: aw runs evidence <run-id>"
        ),
        action="FAIL ITEM after containment",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "runner_shared.refuse_unrunnable_selected_types",
            "runner_shared.refuse_type_scoping_outside_the_review_sweep",
        ),
        waiting_on="",
    ),
    RunFindingCode(
        code="NONRUN-SKIP-REASON",
        inspects="Per-item outcome",
        pass_criterion=(
            "Outcome is `skipped` with stable reason `type_not_runnable` and the type-specific "
            "guidance"
        ),
        message=(
            "[NONRUN-SKIP-REASON] <path> lacks a valid non-runnable disposition. Rebuild the "
            "report with: aw runs verify-ledger <run-id>"
        ),
        action="FAIL ITEM",
        abort=ABORT_NEVER,
        abort_classes=(),
        binding=BOUND,
        predicates=(
            "run_selection_policy.action_for_status",
            "runner_shared.refuse_unrunnable_selected_types",
        ),
        waiting_on="",
    ),
)

#: Unified registry of all 69 surviving finding codes in spec `76hik-sih74` Sections 4.2-4.11.
SPEC_76HIK_FINDING_CODES: Tuple[RunFindingCode, ...] = (
    RUN_FINDING_CODES
    + IPD_DEP_FINDING_CODES
    + IPD_REVIEW_FINDING_CODES
    + IPD_APPROVAL_FINDING_CODES
    + IPD_EXEC_FINDING_CODES
    + IPD_REUSE_FINDING_CODES
    + SPEC_FINDING_CODES
    + BACKLOG_FINDING_CODES
    + PROMPT_FINDING_CODES
    + NONRUN_FINDING_CODES
)

#: Code -> row mapping across all 10 finding-code families (69 codes total).
SPEC_76HIK_FINDING_CODES_BY_CODE: Dict[str, RunFindingCode] = {
    row.code: row for row in SPEC_76HIK_FINDING_CODES
}

_OWNER_ID_RE = re.compile(r"\b[0-9]{2}[a-z]{3}-[a-z]{3}[0-9]{2}\b")


def validate_all_finding_tables() -> EvidenceValidationResult:
    """Validate all 10 finding-code family tables and the unified SPEC_76HIK_FINDING_CODES registry.

    Enforces across Sections 4.2 through 4.11 (69 surviving codes):
      * exact per-family counts and total count (69) matching specification `76hik-sih74`;
      * code uniqueness across the entire registry and per-family prefix rules (including
        ``("IPD-HUMAN-", "IPD-AUTO-")`` for Section 4.5);
      * binding honesty, reachability of every ``BOUND`` predicate via
        :func:`prove_predicate_reachability`, zero ``UNBOUND_UNBUILT`` entries, and an explicit
        artifact-ID owner in ``waiting_on`` for every ``UNBOUND_BY_DEPENDENCY`` entry;
      * mechanical abort-tri-state derivation and spec 4.1 abort-class exhaustiveness;
      * message code tag and recovery command checks (allowing embedded ``[CODE]`` in
        Section 4.9 multi-branch/annotated cells and ``"with aw "`` in Section 4.10's
        ``PROMPT-UNVERIFIABLE`` without relaxing ``validate_finding_table`` or
        ``validate_ipd_exec_finding_table``).
    """
    findings: List[EvidenceFinding] = []

    def _fail(code: str, where: str, message: str, reason: str) -> None:
        findings.append(EvidenceFinding(code, where, message, reason))

    family_specs: Tuple[
        Tuple[str, Tuple[RunFindingCode, ...], int, Tuple[str, ...], bool, bool],
        ...,
    ] = (
        ("RUN_FINDING_CODES", RUN_FINDING_CODES, 11, ("RUN-",), False, False),
        (
            "IPD_DEP_FINDING_CODES",
            IPD_DEP_FINDING_CODES,
            5,
            ("IPD-DEP-",),
            False,
            False,
        ),
        (
            "IPD_REVIEW_FINDING_CODES",
            IPD_REVIEW_FINDING_CODES,
            7,
            ("IPD-REVIEW-",),
            False,
            False,
        ),
        (
            "IPD_APPROVAL_FINDING_CODES",
            IPD_APPROVAL_FINDING_CODES,
            2,
            ("IPD-HUMAN-", "IPD-AUTO-"),
            False,
            False,
        ),
        (
            "IPD_EXEC_FINDING_CODES",
            IPD_EXEC_FINDING_CODES,
            11,
            ("IPD-EXEC-",),
            False,
            False,
        ),
        (
            "IPD_REUSE_FINDING_CODES",
            IPD_REUSE_FINDING_CODES,
            3,
            ("IPD-REUSE-",),
            False,
            False,
        ),
        ("SPEC_FINDING_CODES", SPEC_FINDING_CODES, 14, ("SPEC-",), False, False),
        ("BACKLOG_FINDING_CODES", BACKLOG_FINDING_CODES, 6, ("BACKLOG-",), True, False),
        ("PROMPT_FINDING_CODES", PROMPT_FINDING_CODES, 7, ("PROMPT-",), False, True),
        ("NONRUN_FINDING_CODES", NONRUN_FINDING_CODES, 3, ("NONRUN-",), False, False),
    )

    seen: Set[str] = set()
    combined: List[RunFindingCode] = []
    for (
        table_name,
        table,
        expected_count,
        prefixes,
        allow_embedded,
        allow_uncolon_aw,
    ) in family_specs:
        if len(table) != expected_count:
            _fail(
                "RC-COUNT",
                table_name,
                f"{table_name} expects {expected_count} codes, table has {len(table)}",
                "finding-code table size does not match the spec",
            )
        for row in table:
            combined.append(row)
            where = row.code
            if row.code in seen:
                _fail(
                    "RC-DUPLICATE",
                    where,
                    f"duplicate code {row.code!r}",
                    "duplicate code",
                )
            seen.add(row.code)
            _validate_finding_row(
                row,
                _fail,
                prefixes,
                allow_embedded_code_prefix=allow_embedded,
                allow_uncolon_aw_recovery=allow_uncolon_aw,
            )
            if row.binding == UNBOUND_UNBUILT:
                _fail(
                    "RC-UNBOUND-UNBUILT",
                    where,
                    f"code {row.code} is UNBOUND-UNBUILT; every code must be BOUND or cite a live owner",
                    "no unowned unbuilt finding codes may remain",
                )
            elif row.binding == UNBOUND_BY_DEPENDENCY and not _OWNER_ID_RE.search(
                row.waiting_on
            ):
                _fail(
                    "RC-OWNER-MISSING",
                    where,
                    f"UNBOUND-BY-DEPENDENCY code {row.code} waiting_on does not name a durable owner ID",
                    "every UNBOUND-BY-DEPENDENCY code must name a live durable owner",
                )

    if len(SPEC_76HIK_FINDING_CODES) != 69:
        _fail(
            "RC-COUNT",
            "SPEC_76HIK_FINDING_CODES",
            f"spec 76hik-sih74 4.2-4.11 defines 69 surviving codes, registry has {len(SPEC_76HIK_FINDING_CODES)}",
            "unified finding-code registry size does not match the spec",
        )
    if tuple(combined) != SPEC_76HIK_FINDING_CODES:
        _fail(
            "RC-REGISTRY-SYNC",
            "SPEC_76HIK_FINDING_CODES",
            "SPEC_76HIK_FINDING_CODES does not match the concatenation of the 10 family tables",
            "unified registry must equal the ordered concatenation of all family tables",
        )

    return EvidenceValidationResult(len(findings) == 0, tuple(findings))


# ==================================================================================================
# runcodes Order 2 (`81bor-guv86`) E-01 / E-02: `--unverifiable-ok` aggregate neutrality
# ==================================================================================================
#
# WHAT THIS IS. Spec `76hik-sih74` 2.1 and 4.10 specify `--unverifiable-ok`, a flag that makes an
# unverifiable item NEUTRAL in the AGGREGATE exit-code calculation while leaving the item's own
# outcome and verification label UNTOUCHED. This block is that aggregation rule, as a PURE function
# over already-decided per-item results: no ledger, no subprocess, no run directory, no live run.
# Purity is the point, not a style preference - the whole rule is then testable in isolation, and
# the two defects it can realistically ship (see below) are both provable by a unit test.
#
# THE FLAG IS DOUBLY CONSTRAINED AND BOTH CONSTRAINTS ARE THE POINT.
#   1. It may change ONLY the aggregate. Spec 4.10's `PROMPT-UNVERIFIABLE` row fixes the item at
#      `outcome: ran`, `verification: unavailable` REGARDLESS of the flag, so an implementation that
#      relabeled the item under the flag would satisfy a naive aggregate test while breaking the
#      actual contract. :func:`aggregate_run_exit` therefore never authors an item's outcome or
#      label; it reads them and passes them through unchanged (see `ItemAggregation.item`).
#   2. It is LEGAL ONLY after contractless prompts were admitted (spec 2.1: "legal only when
#      contractless prompts were explicitly admitted by `--allow-unverifiable` or the interactive
#      `run unverifiable` confirmation"). Honoring it standalone would be the fail-OPEN reading of
#      the same words, so a standalone invocation is REFUSED and falls back to the DEFAULT
#      (non-neutral) aggregate.
#
# WHY A THREE-VALUED CONTRIBUTION AND NOT AN INTEGER SUM. Spec 4.10 phrases the default as "exit
# contribution 1 ... or neutral", which invites summing integers. That design cannot express the
# rule: a VERIFIED item also contributes 0, and spec 5.6 grants exit 0 only when "every other
# actionable item is verified and every other skip is benign". So "every other item verified plus
# one neutral" (exit 0) and "one neutral plus one non-verified skip" (NOT exit 0) have the same
# integer sum and must produce different exits. Contributions are therefore the three named values
# :data:`CONTRIBUTION_SUCCESS` / :data:`CONTRIBUTION_NEUTRAL` / :data:`CONTRIBUTION_FAILURE`, and
# integers appear in exactly ONE place: :data:`_CLASSIFICATION_EXITS`, the mapping onto spec 5.6's
# exit table.
#
# WHICH EXIT TABLE. Spec 5.6's RUN table (0/1/2/3/4/130), NOT `run_cli.py`'s constants. This package
# ships TWO exit tables that DISAGREE at the same numbers: `run_cli.EXIT_BLOCKED` is 3 and
# `run_cli.EXIT_INVALID_EVIDENCE` is 4, whereas spec 5.6's 3 is "human input required" and its 4 is
# the run-wide classes. `run_cli`'s table governs the READ-ONLY inspection commands
# (`aw runs show|evidence|verify-ledger`); this predicate implements the RUN aggregate. Reconciling
# the two tables at the documentation boundary is owned by plan 22gog-zav72 (which scoped the three-state
# claim and documented both tables rather than renumbering them); naming the one in force is the
# cheap correct move for the next reader.
#
# THE PER-ITEM VOCABULARY IS NOT DEFINED HERE, AND IS NOT YET BUILT ANYWHERE. Spec 5.6's `ran`
# outcome and 4.10's `unavailable` / `verification_unavailable` labels grep to ZERO in this package
# (measured): `run_state.ALL_STATES` is the step/run state machine (`pending`..`complete`, no `ran`)
# and `run_ledger_schema.LANE_OUTCOMES` is `performed|blocked|failed|deferred|unknown_outcome|
# skipped`. That vocabulary belongs to the runner surface, which this plan explicitly excludes. So
# an :class:`AggregatedItem` carries its outcome and verification label as OPAQUE pass-through
# strings and keys neutrality off the explicit :attr:`AggregatedItem.unverifiable` flag, never off a
# string this module invents.
#
# NO CONSUMER YET, STATED PLAINLY. Neither `--unverifiable-ok` nor its precondition
# `--allow-unverifiable` (nor the interactive `run unverifiable` confirmation) exists as a CLI
# surface: all three grep to zero outside a prose comment at `run_selection_policy.py:168`. When
# they are built (owned by `runflags-01` / `59reh-rip26`) they bind to this function's
# ``unverifiable_ok`` and ``unverifiable_admitted`` PARAMETERS. Until then NO operator can reach
# this rule; it lands tested and importable and nothing consults it yet.


# ---- per-item aggregate contribution (three-valued; see the note above) ---------------------------

#: The item helps the run reach exit 0: it is deterministically verified, or a benign skip.
CONTRIBUTION_SUCCESS = "success"
#: The item neither helps nor blocks exit 0. DISTINCT FROM SUCCESS: a run of one neutral item plus
#: one non-verified item is NOT exit 0, because spec 5.6 requires every OTHER actionable item to be
#: verified. Collapsing neutral into success is the defect this value exists to prevent.
CONTRIBUTION_NEUTRAL = "neutral"
#: The item blocks exit 0.
CONTRIBUTION_FAILURE = "failure"

CONTRIBUTIONS: Tuple[str, ...] = (
    CONTRIBUTION_SUCCESS,
    CONTRIBUTION_NEUTRAL,
    CONTRIBUTION_FAILURE,
)


# ---- aggregate classifications, and the ONE place integers appear --------------------------------

#: Every actionable item verified; remaining items benign skips; any contractless `ran`/`unavailable`
#: item was made aggregate-neutral by frozen `--unverifiable-ok` (spec 5.6 exit 0).
AGGREGATE_ALL_CLEAR = "all_clear"
#: At least one item failed, ended `dependency_not_met`, or ended `ran`/`unavailable` without the
#: flag; no run-wide integrity failure (spec 5.6 exit 1).
AGGREGATE_ITEM_FAILURE = "item_failure"
#: Invalid invocation, selector, or unknown type (spec 5.6 exit 2). A REFUSED `--unverifiable-ok`
#: is NOT reported here: see :func:`aggregate_run_exit`'s refusal note.
AGGREGATE_INVALID_INVOCATION = "invalid_invocation"
#: Human input or explicit acknowledgement is required (spec 5.6 exit 3).
AGGREGATE_NEEDS_INPUT = "needs_input"
#: One of spec 4.1's enumerated run-wide classes (spec 5.6 exit 4).
AGGREGATE_RUN_WIDE = "run_wide"
#: User interruption (spec 5.6 exit 130).
AGGREGATE_INTERRUPTED = "interrupted"

#: THE ONLY PLACE INTEGERS APPEAR. Spec `76hik-sih74` 5.6's run exit table, transcribed. Deliberately
#: NOT `run_cli.py`'s inspection-command constants, which mean different things at 3 and 4.
_CLASSIFICATION_EXITS: Dict[str, int] = {
    AGGREGATE_ALL_CLEAR: 0,
    AGGREGATE_ITEM_FAILURE: 1,
    AGGREGATE_INVALID_INVOCATION: 2,
    AGGREGATE_NEEDS_INPUT: 3,
    AGGREGATE_RUN_WIDE: 4,
    AGGREGATE_INTERRUPTED: 130,
}

#: Priority order, HIGHEST FIRST. Spec 5.6 says a default-contributing unverifiable item yields
#: "exit 1 unless a higher-priority exit applies", and spec's non-maskable list keeps a human gate
#: and a run-wide class outranking a neutralized item. Encoding the precedence as DATA is what makes
#: that rule checkable rather than an emergent property of `if` ordering.
_CLASSIFICATION_PRIORITY: Tuple[str, ...] = (
    AGGREGATE_INTERRUPTED,
    AGGREGATE_RUN_WIDE,
    AGGREGATE_NEEDS_INPUT,
    AGGREGATE_INVALID_INVOCATION,
    AGGREGATE_ITEM_FAILURE,
    AGGREGATE_ALL_CLEAR,
)


# ---- the six classes `--unverifiable-ok` may NEVER mask (spec 76hik-sih74 Section 5.6) ----------------------
#
# CARRIED AS DATA, NOT PROSE. Spec 5.6 closes the unverifiable rule with an EXHAUSTIVE list of what
# the flag cannot mask. A prose-only guard ("other items still fail") does not cover a human gate
# (exit 3) or a run-wide class (exit 4) being OUTRANKED rather than merely non-neutral, so the list
# is enumerable and a test asserts against it. Each entry names the shipped representation the
# aggregate recognizes, or records honestly that there is none yet.


class NonMaskableClass(NamedTuple):
    """One row of spec `76hik-sih74` Section 5.6: a class `--unverifiable-ok` may never mask.

    Fields:
      * ``name``        - the class, in the spec's own words.
      * ``aggregate``   - the aggregate classification an item of this class forces. A class whose
                          classification outranks :data:`AGGREGATE_ITEM_FAILURE` is one the flag
                          cannot mask BY OUTRANKING, which is stricter than merely not neutralizing.
      * ``represented`` - True when this tree ships a way to signal the class to the aggregate.
      * ``signal``      - how a caller signals it (an :class:`AggregatedItem` field plus value, or a
                          run-wide argument), or the missing machinery when ``represented`` is False.
    """

    name: str
    aggregate: str
    represented: bool
    signal: str


NON_MASKABLE_CLASSES: Tuple[NonMaskableClass, ...] = (
    NonMaskableClass(
        name="a failed prompt process",
        aggregate=AGGREGATE_ITEM_FAILURE,
        represented=True,
        signal="AggregatedItem(contribution_hint=CONTRIBUTION_FAILURE) i.e. outcome `failed`",
    ),
    NonMaskableClass(
        name="scope/containment failure",
        aggregate=AGGREGATE_ITEM_FAILURE,
        represented=True,
        signal="AggregatedItem(contribution_hint=CONTRIBUTION_FAILURE); decided upstream by "
        "ipd_lifecycle._reconcile_scope / check_engine.check_scope_drift (RUN-SCOPE-DELTA)",
    ),
    NonMaskableClass(
        name="host-capability refusal",
        aggregate=AGGREGATE_ITEM_FAILURE,
        represented=True,
        signal="AggregatedItem(contribution_hint=CONTRIBUTION_FAILURE); decided upstream by "
        "host_sandbox_profile.preflight_host_capabilities (RUN-HOST-CAPABILITY)",
    ),
    NonMaskableClass(
        name="dependency-not-met item",
        aggregate=AGGREGATE_ITEM_FAILURE,
        represented=True,
        signal="AggregatedItem(dependency_not_met=True)",
    ),
    NonMaskableClass(
        name="human gate",
        aggregate=AGGREGATE_NEEDS_INPUT,
        represented=True,
        signal="AggregatedItem(needs_input=True), matching run_gates.GATE_STATUS_NEEDS_INPUT",
    ),
    NonMaskableClass(
        name="run-wide abort class",
        aggregate=AGGREGATE_RUN_WIDE,
        represented=True,
        signal="aggregate_run_exit(run_wide_abort_class=<one of ABORT_CLASSES>)",
    ),
)


# ---- the aggregation inputs and result -----------------------------------------------------------


class AggregatedItem(NamedTuple):
    """One already-decided per-item result, as INPUT to the aggregate.

    THIS TYPE DECIDES NOTHING ABOUT THE ITEM. Its ``outcome`` and ``verification`` are OPAQUE
    pass-through strings this module never authors, compares against a vocabulary of its own, or
    rewrites (see the block note: spec 5.6's `ran` and 4.10's `unavailable` are not built anywhere
    in this package yet, and minting them here is outside this plan's fence). Neutrality is keyed
    off :attr:`unverifiable`, an explicit boolean the caller sets, so the aggregate never has to
    guess a label's meaning.

    Fields:
      * ``item_id``            - opaque identifier, for reporting only.
      * ``outcome``            - the item's own final outcome, PASSED THROUGH UNCHANGED.
      * ``verification``       - the item's own verification label, PASSED THROUGH UNCHANGED.
      * ``unverifiable``       - True for an explicitly acknowledged contractless prompt that ran to
                                transport completion (spec 4.10 `PROMPT-UNVERIFIABLE`). This, and
                                only this, is what `--unverifiable-ok` may neutralize.
      * ``verified``           - True when every required deterministic predicate passed. Only a
                                verified item (or a benign skip) can help a run reach exit 0.
      * ``benign_skip``        - True for a skip that spec 5.6 counts as benign (a non-runnable type,
                                a terminal/standing status). A NON-benign skip is not verified and
                                therefore blocks exit 0.
      * ``dependency_not_met`` - True for spec Section 5.6's dependency-not-met class.
      * ``needs_input``        - True when a human gate stopped the item (spec Section 5.6).
      * ``contribution_hint``  - an explicit contribution for a class with no dedicated field
                                (notably a plain failure). ``None`` means "derive it".
    """

    item_id: str
    outcome: str = ""
    verification: str = ""
    unverifiable: bool = False
    verified: bool = False
    benign_skip: bool = False
    dependency_not_met: bool = False
    needs_input: bool = False
    contribution_hint: Optional[str] = None


class ItemAggregation(NamedTuple):
    """How ONE item contributed, alongside the item it contributed for.

    ``item`` is the input :class:`AggregatedItem`, carried through BY IDENTITY. That is the
    machine-checkable form of spec 4.10's constraint: the aggregate cannot have relabeled an item
    whose record it merely re-exposes.
    """

    item: AggregatedItem
    contribution: str
    reason: str


class RunAggregation(NamedTuple):
    """The aggregate verdict: a classification, its spec-5.6 exit code, and why.

    Fields:
      * ``classification``   - one of the ``AGGREGATE_*`` values.
      * ``exit_code``        - spec 5.6's code for that classification. THE ONLY INTEGER HERE.
      * ``items``            - per-item contributions, in input order, each carrying its untouched
                               source item.
      * ``reasons``          - stable explanation strings, the shape this module already uses for a
                               negative verdict (:attr:`CompletionEvaluation.reasons`).
      * ``refusals``         - illegal-invocation refusals as DATA, in the module's existing
                               :class:`CompletionPredicate` shape. Non-empty means a requested
                               policy was NOT applied.
      * ``unverifiable_ok_applied`` - whether neutrality was ACTUALLY applied. False whenever the
                               flag was refused, so a caller cannot mistake a refusal for a grant.
    """

    classification: str
    exit_code: int
    items: Tuple[ItemAggregation, ...]
    reasons: Tuple[str, ...]
    refusals: Tuple[CompletionPredicate, ...]
    unverifiable_ok_applied: bool


#: The refusal predicate name for a standalone `--unverifiable-ok` (E-02).
REFUSAL_UNVERIFIABLE_OK_UNADMITTED = "unverifiable_ok_requires_admission"


def non_maskable_classes() -> Tuple[str, ...]:
    """Spec `76hik-sih74` Section 5.6's classes that `--unverifiable-ok` may never mask, in spec order."""
    return tuple(row.name for row in NON_MASKABLE_CLASSES)


def classify_item_contribution(
    item: AggregatedItem,
    *,
    unverifiable_ok: bool = False,
) -> ItemAggregation:
    """Classify ONE item's aggregate contribution as :data:`CONTRIBUTIONS`, three-valued.

    PURE: data in, data out. The item's ``outcome`` and ``verification`` are read and carried, never
    written - the returned :class:`ItemAggregation` holds the SAME :class:`AggregatedItem`, so
    ``result.item is item``.

    ``unverifiable_ok`` here is the ALREADY-VALIDATED policy: :func:`aggregate_run_exit` owns the
    admission precondition and passes False when it refused, so this function cannot be the place a
    standalone flag leaks through.
    """
    if item.needs_input:
        return ItemAggregation(
            item, CONTRIBUTION_FAILURE, "human gate stopped the item"
        )
    if item.dependency_not_met:
        return ItemAggregation(item, CONTRIBUTION_FAILURE, "dependency not met")
    if item.contribution_hint is not None:
        if item.contribution_hint not in CONTRIBUTIONS:
            return ItemAggregation(
                item,
                CONTRIBUTION_FAILURE,
                f"unknown contribution hint {item.contribution_hint!r}",
            )
        # A caller may not hint an unverifiable item into neutrality or success: that decision
        # belongs to the flag, checked below, and nowhere else.
        if item.unverifiable and item.contribution_hint != CONTRIBUTION_FAILURE:
            return ItemAggregation(
                item,
                CONTRIBUTION_FAILURE,
                "an unverifiable item's contribution is decided by --unverifiable-ok, not by a hint",
            )
        return ItemAggregation(
            item, item.contribution_hint, f"explicit hint {item.contribution_hint}"
        )
    if item.unverifiable:
        # SPEC 4.10 / 5.6, THE WHOLE POINT OF THIS MODULE BLOCK. The item's own outcome and
        # verification label are identical on both branches; only the contribution differs.
        if unverifiable_ok:
            return ItemAggregation(
                item,
                CONTRIBUTION_NEUTRAL,
                "unverifiable, made aggregate-neutral by frozen --unverifiable-ok",
            )
        return ItemAggregation(
            item,
            CONTRIBUTION_FAILURE,
            "unverifiable and --unverifiable-ok was not frozen",
        )
    if item.verified:
        return ItemAggregation(item, CONTRIBUTION_SUCCESS, "deterministically verified")
    if item.benign_skip:
        return ItemAggregation(item, CONTRIBUTION_SUCCESS, "benign skip")
    return ItemAggregation(
        item, CONTRIBUTION_FAILURE, "neither verified nor a benign skip"
    )


def aggregate_run_exit(
    items: Sequence[AggregatedItem],
    *,
    unverifiable_ok: bool = False,
    unverifiable_admitted: bool = False,
    invalid_invocation: Optional[str] = None,
    run_wide_abort_class: Optional[str] = None,
    interrupted: bool = False,
) -> RunAggregation:
    """The aggregate exit classification for a run, as a PURE function (spec `76hik-sih74` 5.6).

    Pure means exactly what it says: no ledger, no run directory, no subprocess, no clock, no
    filesystem. It takes already-decided per-item results and returns a value, which is why the
    whole `--unverifiable-ok` rule is provable by a unit test with no live run.

    THE PRECONDITION (E-02, spec 2.1). ``unverifiable_ok`` is legal ONLY when contractless prompts
    were explicitly admitted. ``unverifiable_admitted`` is that admission. Passing
    ``unverifiable_ok=True`` with ``unverifiable_admitted=False`` is REFUSED: the returned
    :attr:`RunAggregation.refusals` names the missing precondition, :attr:`unverifiable_ok_applied`
    is False, and the aggregate is the DEFAULT one in which an unverifiable item contributes
    :data:`CONTRIBUTION_FAILURE`. It is NOT reported as an invalid invocation (exit 2), because
    downgrading a fail-closed refusal into "your command line was malformed" would lose the actual
    verdict about the items; and it is emphatically NOT honored, because silently granting
    neutrality to an unadmitted flag is the fail-OPEN reading spec 2.1 forbids.

    REFUSAL IS RETURNED AS DATA, NEVER RAISED. This module reports every negative verdict as a
    value (:class:`CompletionPredicate` plus accumulated ``reasons``; compare
    ``EV-REDACTION-CONFLICT``, which reports "verification could not conclude" as a finding). It
    contains zero ``raise`` statements and defines no exception class, and a raise would also defeat
    purity in practice, since a caller could not evaluate the aggregate in order to inspect it.

    THE FLAG'S LIMITS (spec Section 5.6). Neutrality is narrow. It never suppresses another
    item's failure, and it never outranks a higher-priority exit: a human gate still yields exit 3
    and a run-wide abort class still yields exit 4. Those limits are carried as data in
    :data:`NON_MASKABLE_CLASSES` and :data:`_CLASSIFICATION_PRIORITY`.

    NEITHER FLAG EXISTS AS A CLI SURFACE YET (`--unverifiable-ok`, `--allow-unverifiable`, and the
    interactive `run unverifiable` confirmation all grep to zero). They arrive here as parameters;
    `runflags-01` (`59reh-rip26`) owns building them and binding them to these two arguments.
    """
    reasons: List[str] = []
    refusals: List[CompletionPredicate] = []

    # ---- E-02: the admission precondition, checked BEFORE the flag can affect anything ----------
    effective_unverifiable_ok = bool(unverifiable_ok)
    if unverifiable_ok and not unverifiable_admitted:
        effective_unverifiable_ok = False
        refusals.append(
            CompletionPredicate(
                REFUSAL_UNVERIFIABLE_OK_UNADMITTED,
                False,
                "--unverifiable-ok is legal only when contractless prompts were explicitly "
                "admitted by --allow-unverifiable or the interactive `run unverifiable` "
                "confirmation; that admission is absent, so aggregate neutrality was NOT applied "
                "and the default aggregate stands",
            )
        )
        reasons.append(
            "refused --unverifiable-ok: missing precondition (contractless prompts were not "
            "explicitly admitted)"
        )

    item_results = tuple(
        classify_item_contribution(item, unverifiable_ok=effective_unverifiable_ok)
        for item in items
    )

    candidates: List[str] = []
    if interrupted:
        candidates.append(AGGREGATE_INTERRUPTED)
        reasons.append("run was interrupted")
    if run_wide_abort_class is not None:
        candidates.append(AGGREGATE_RUN_WIDE)
        if run_wide_abort_class in ABORT_CLASSES:
            reasons.append(f"run-wide abort class: {run_wide_abort_class}")
        else:
            # Spec 4.1's set is EXHAUSTIVE, so an unknown class is still run-wide (never silently
            # downgraded) but is reported as unrecognized rather than laundered into a known one.
            reasons.append(
                f"run-wide abort class {run_wide_abort_class!r} is not one of spec 4.1's "
                "enumerated classes"
            )
    if any(result.item.needs_input for result in item_results):
        candidates.append(AGGREGATE_NEEDS_INPUT)
        reasons.append("a human gate requires input")
    if invalid_invocation is not None:
        candidates.append(AGGREGATE_INVALID_INVOCATION)
        reasons.append(f"invalid invocation: {invalid_invocation}")
    # A human-gated item ALSO contributes failure (it is certainly not success), and that is
    # deliberate: it is _CLASSIFICATION_PRIORITY, not an `if` here, that makes exit 3 outrank exit 1.
    # Keeping the precedence in one data table is what lets a test assert it directly.
    if any(result.contribution == CONTRIBUTION_FAILURE for result in item_results):
        candidates.append(AGGREGATE_ITEM_FAILURE)
        for result in item_results:
            if result.contribution == CONTRIBUTION_FAILURE:
                reasons.append(f"{result.item.item_id}: {result.reason}")
    if not candidates:
        candidates.append(AGGREGATE_ALL_CLEAR)

    classification = next(c for c in _CLASSIFICATION_PRIORITY if c in candidates)
    return RunAggregation(
        classification=classification,
        exit_code=_CLASSIFICATION_EXITS[classification],
        items=item_results,
        reasons=tuple(reasons),
        refusals=tuple(refusals),
        unverifiable_ok_applied=effective_unverifiable_ok,
    )


def validate_non_maskable_table() -> EvidenceValidationResult:
    """Self-check :data:`NON_MASKABLE_CLASSES` (structure only; a test asserts the spec text).

    Enforced so a later edit cannot quietly weaken the list:
      * exactly six classes, spec Section 5.6 being exhaustive, each named once;
      * every ``aggregate`` is a known classification that maps to an exit code;
      * no row's aggregate is :data:`AGGREGATE_ALL_CLEAR`, since a class that could yield exit 0
        would BE masked;
      * every row says how it is signalled, whether or not it is represented.
    """
    findings: List[EvidenceFinding] = []
    if len(NON_MASKABLE_CLASSES) != 6:
        findings.append(
            EvidenceFinding(
                "NM-COUNT",
                "NON_MASKABLE_CLASSES",
                f"spec 76hik-sih74 Section 5.6 enumerates 6 classes, table has {len(NON_MASKABLE_CLASSES)}",
                "non-maskable class table size does not match the spec",
            )
        )
    seen: Set[str] = set()
    for row in NON_MASKABLE_CLASSES:
        if row.name in seen:
            findings.append(
                EvidenceFinding(
                    "NM-DUPLICATE", row.name, "duplicate class", "duplicate class"
                )
            )
        seen.add(row.name)
        if row.aggregate not in _CLASSIFICATION_EXITS:
            findings.append(
                EvidenceFinding(
                    "NM-AGGREGATE",
                    row.name,
                    f"unknown aggregate classification {row.aggregate!r}",
                    "unknown aggregate classification",
                )
            )
        elif row.aggregate == AGGREGATE_ALL_CLEAR:
            findings.append(
                EvidenceFinding(
                    "NM-AGGREGATE",
                    row.name,
                    "a non-maskable class may not classify as all-clear",
                    "a class that can yield exit 0 would be masked",
                )
            )
        if not row.signal:
            findings.append(
                EvidenceFinding(
                    "NM-SIGNAL",
                    row.name,
                    "row does not say how the class is signalled",
                    "every class must name its signal or its missing machinery",
                )
            )
    return EvidenceValidationResult(len(findings) == 0, tuple(findings))
