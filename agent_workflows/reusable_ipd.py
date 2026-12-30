"""Reusable IPD frozen instance execution records and Section 4.7 verification predicates.

Implements the core primitives required by specification ``76hik-sih74`` Section 4.7
(graduating backlog item ``75kef-gas64``, Set ``reuseipd`` Order 01):

1. Atomic persistence and reading of separate frozen instance execution records keyed by
   ``run_id`` under the gitignored ``<run_dir>/instances/<plan_id>.json`` directory
   (spec ``76hik-sih74`` Section 6.2 bullet 1 and ``DECISIONS.md`` D92).
2. Deterministic Section 4.7 verification predicates:
   - ``verify_reusable_source_stable`` (``IPD-REUSE-SOURCE-STABLE``)
   - ``verify_reusable_instance_record`` (``IPD-REUSE-INSTANCE``)
   - ``verify_reusable_no_terminal_move`` (``IPD-REUSE-NO-TERMINAL-MOVE``)
3. Exact Section 4.7 failure-message formatting.

Pure standard library (zero third-party runtime dependencies).
"""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, NamedTuple, Optional, Sequence, Set, Tuple

from agent_workflows import artifact_core as _core

REUSABLE_INSTANCE_SCHEMA_VERSION = 1

CODE_REUSE_SOURCE_STABLE = "IPD-REUSE-SOURCE-STABLE"
CODE_REUSE_INSTANCE = "IPD-REUSE-INSTANCE"
CODE_REUSE_NO_TERMINAL_MOVE = "IPD-REUSE-NO-TERMINAL-MOVE"

REUSABLE_FINDING_CODES = frozenset(
    (
        CODE_REUSE_SOURCE_STABLE,
        CODE_REUSE_INSTANCE,
        CODE_REUSE_NO_TERMINAL_MOVE,
    )
)

VALID_EVIDENCE_BINDING_KINDS = frozenset(("command", "tool", "artifact", "verifier"))
VALID_SCOPE_RESULTS = frozenset(("clean", "in-scope", "reconciled", "pass", "ok"))

_PLACEHOLDER_EVIDENCE = frozenset(
    ("todo", "tbd", "fixme", "xxx", "pending", "n/a", "none", "-")
)
_WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")
_SHA256_HEX_RE = re.compile(r"^[0-9a-fA-F]{64}$")
_COMMIT_SHA_RE = re.compile(r"^[0-9a-fA-F]{7,64}$")
_REUSABLE_PLANS_PREFIX = ".aw/records/plans/reusable/"
_EXECUTED_SEGMENT = "/executed/"


class ReuseFinding(NamedTuple):
    """One deterministic finding produced by a Section 4.7 reusable IPD predicate."""

    code: str
    where: str
    detail: str
    message: str


@dataclass(frozen=True)
class ReuseCheckResult:
    """Result returned by a Section 4.7 reusable IPD verification predicate."""

    ok: bool
    code: str
    message: str
    findings: Tuple[ReuseFinding, ...] = ()
    evidence: Dict[str, Any] = field(default_factory=dict)


def _utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def format_reuse_failure_message(
    code: str,
    plan_id: str,
    *,
    host: str = "<host>",
    run_id: Optional[str] = None,
    detail: Optional[str] = None,
) -> str:
    """Format a Section 4.7 failure message matching specification ``76hik-sih74`` verbatim.

    Preserves the exact canonical template string and recovery command; appends ``detail`` when
    supplied so operators and callers receive specific diagnostic context without altering the
    canonical prefix.
    """
    pid = (plan_id or "").strip() or "<id6>"
    host_tok = (host or "").strip() or "<host>"
    run_tok = (run_id or "").strip() or "<run-id>"
    if code == CODE_REUSE_SOURCE_STABLE:
        base = (
            f"[{CODE_REUSE_SOURCE_STABLE}] Reusable IPD {pid} was mutated or moved. "
            f"Quarantine the instance, restore the standing source, then run: "
            f"aw {host_tok} run {pid}"
        )
    elif code == CODE_REUSE_INSTANCE:
        base = (
            f"[{CODE_REUSE_INSTANCE}] Reusable IPD {pid} lacks a complete verified instance "
            f"record. Re-run missing checks, then: aw {host_tok} run resume {run_tok}"
        )
    elif code == CODE_REUSE_NO_TERMINAL_MOVE:
        base = (
            f"[{CODE_REUSE_NO_TERMINAL_MOVE}] Reusable IPD {pid} was incorrectly terminalized. "
            f"Quarantine the item, restore the standing record, then run: "
            f"aw {host_tok} run {pid}"
        )
    else:
        raise ValueError(f"unknown reusable IPD finding code: {code!r}")

    extra = (detail or "").strip()
    if extra:
        return f"{base} Details: {extra}"
    return base


def validate_repo_relative_path(path: Any, *, label: str = "path") -> str:
    """Validate and normalize a repo-relative POSIX path with no absolute/``..`` traversal.

    Raises ``ValueError`` if ``path`` is not a non-empty repo-relative path string.
    """
    if not isinstance(path, str):
        raise ValueError(f"{label} must be a string")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in path):
        raise ValueError(f"{label} must not contain control characters")
    raw = path.strip()
    if not raw:
        raise ValueError(f"{label} must not be empty")
    if raw.startswith("/") or raw.startswith("\\") or _WINDOWS_DRIVE_RE.match(raw):
        raise ValueError(f"{label} must be repo-relative (got {raw!r})")
    norm = raw.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    if not norm or norm == "." or norm.startswith("/") or _WINDOWS_DRIVE_RE.match(norm):
        raise ValueError(f"{label} must be a concrete repo-relative path (got {raw!r})")
    for seg in norm.split("/"):
        if seg == "":
            raise ValueError(
                f"{label} must not contain empty path segments (got {raw!r})"
            )
        if seg in (".", ".."):
            raise ValueError(
                f"{label} must not contain '{seg}' traversal segments (got {raw!r})"
            )
        if seg.lower() == ".git":
            raise ValueError(f"{label} must not reference '.git' (got {raw!r})")
    return norm


def instance_record_path(run_dir: Path, plan_id: str) -> Path:
    """Return ``<run_dir>/instances/<plan_id>.json`` after validating ``plan_id``.

    Validates ``plan_id`` via ``artifact_core.is_valid_artifact_id`` to prevent path traversal.
    """
    if not isinstance(plan_id, str) or not _core.is_valid_artifact_id(plan_id):
        raise ValueError(
            f"invalid artifact id for reusable instance record: {plan_id!r}"
        )
    return Path(run_dir) / "instances" / f"{plan_id}.json"


def build_reusable_instance_record(
    *,
    run_id: str,
    plan_id: str,
    source_path: str,
    source_bytes_sha256: str,
    frozen_region_digest: str,
    base_head: str,
    e_items: Mapping[str, Mapping[str, Any]],
    v_items: Mapping[str, Mapping[str, Any]],
    scope_delta: Mapping[str, Any],
    commits: Sequence[str],
    verifier_verdict: str = "not-checked",
    recorded_at: Optional[str] = None,
) -> Dict[str, Any]:
    """Build the canonical frozen reusable instance execution record dict."""
    if not isinstance(plan_id, str) or not _core.is_valid_artifact_id(plan_id):
        raise ValueError(f"invalid plan_id: {plan_id!r}")
    if not isinstance(run_id, str) or not run_id.strip():
        raise ValueError("run_id must be a non-empty string")
    norm_source_path = validate_repo_relative_path(source_path, label="source_path")

    norm_e_items: Dict[str, Dict[str, Any]] = {
        str(k): dict(v) for k, v in e_items.items()
    }
    norm_v_items: Dict[str, Dict[str, Any]] = {
        str(k): dict(v) for k, v in v_items.items()
    }
    norm_scope = dict(scope_delta)
    norm_commits = [str(c).strip() for c in commits]

    return {
        "schema_version": REUSABLE_INSTANCE_SCHEMA_VERSION,
        "run_id": run_id.strip(),
        "plan_id": plan_id,
        "source_path": norm_source_path,
        "source_bytes_sha256": str(source_bytes_sha256).strip(),
        "frozen_region_digest": str(frozen_region_digest).strip(),
        "base_head": str(base_head).strip(),
        "e_items": norm_e_items,
        "v_items": norm_v_items,
        "scope_delta": norm_scope,
        "commits": norm_commits,
        "verifier_verdict": str(verifier_verdict).strip() or "not-checked",
        "recorded_at": (recorded_at or "").strip() or _utc_now(),
    }


def _build_leak_ruleset(repo_root: Optional[Path]) -> Any:
    from agent_workflows import leak_sanitizer as _ls

    if repo_root is not None:
        return _ls.build_ruleset(Path(repo_root))
    return _ls.Ruleset(
        fail=dict(_ls._FAIL_PATTERNS),
        allow_line_substrings=_ls._ALLOWED_LINE_SUBSTRINGS,
    )


def _check_leak_free(text: str, *, label: str, ruleset: Any) -> None:
    from agent_workflows import leak_sanitizer as _ls

    if not text:
        return
    findings = _ls.scan_text(text, label, ruleset, include_warn=False)
    if findings:
        first = findings[0]
        raise ValueError(f"leak-sanitizer refused {label}: rule {first.rule!r} matched")


def _validate_record_for_write(
    record: Mapping[str, Any], *, repo_root: Optional[Path] = None
) -> Tuple[str, Dict[str, Any]]:
    if not isinstance(record, Mapping):
        raise ValueError("instance record must be a mapping")
    plan_id = record.get("plan_id")
    if not isinstance(plan_id, str) or not _core.is_valid_artifact_id(plan_id):
        raise ValueError(f"invalid plan_id in instance record: {plan_id!r}")

    payload = dict(record)
    payload["source_path"] = validate_repo_relative_path(
        payload.get("source_path"), label="source_path"
    )

    ruleset = _build_leak_ruleset(repo_root)

    scope_delta = payload.get("scope_delta")
    if scope_delta is not None:
        if not isinstance(scope_delta, Mapping):
            raise ValueError("scope_delta must be a mapping")
        clean_scope = dict(scope_delta)
        for key in ("in_scope_paths", "out_of_scope_paths", "widened_paths"):
            if key in clean_scope and clean_scope[key] is not None:
                raw_paths = clean_scope[key]
                if not isinstance(raw_paths, list):
                    raise ValueError(f"scope_delta.{key} must be a list of paths")
                clean_scope[key] = [
                    validate_repo_relative_path(p, label=f"scope_delta.{key}")
                    for p in raw_paths
                ]
        for reason_key in ("scope_reasons", "reasons"):
            raw_reasons = clean_scope.get(reason_key)
            if raw_reasons is None:
                continue
            if isinstance(raw_reasons, Mapping):
                clean_reasons: Dict[str, str] = {}
                for rpath, rtext in raw_reasons.items():
                    norm_rp = validate_repo_relative_path(
                        rpath, label=f"scope_delta.{reason_key} key"
                    )
                    if not isinstance(rtext, str):
                        raise ValueError(
                            f"scope_delta.{reason_key}[{norm_rp!r}] must be a string"
                        )
                    _check_leak_free(
                        rtext,
                        label=f"scope_delta.{reason_key}[{norm_rp}]",
                        ruleset=ruleset,
                    )
                    clean_reasons[norm_rp] = rtext
                clean_scope[reason_key] = clean_reasons
            elif isinstance(raw_reasons, list):
                for idx, item in enumerate(raw_reasons):
                    _check_leak_free(
                        str(item),
                        label=f"scope_delta.{reason_key}[{idx}]",
                        ruleset=ruleset,
                    )
            else:
                raise ValueError(f"scope_delta.{reason_key} must be a mapping or list")
        payload["scope_delta"] = clean_scope

    commits = payload.get("commits")
    if commits is not None:
        if not isinstance(commits, list):
            raise ValueError("commits must be a list")
        for idx, entry in enumerate(commits):
            if isinstance(entry, str):
                _check_leak_free(entry, label=f"commits[{idx}]", ruleset=ruleset)
            elif isinstance(entry, Mapping):
                _check_leak_free(
                    json.dumps(dict(entry), sort_keys=True),
                    label=f"commits[{idx}]",
                    ruleset=ruleset,
                )
            else:
                raise ValueError(f"commits[{idx}] must be a string or mapping")

    return plan_id, payload


def _atomic_write_json(path: Path, payload: Mapping[str, Any]) -> None:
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


def write_reusable_instance_record(
    run_dir: Path,
    record: Mapping[str, Any],
    *,
    repo_root: Optional[Path] = None,
) -> Path:
    """Validate and atomically persist a reusable IPD instance record under ``<run_dir>/instances/``."""
    plan_id, clean_payload = _validate_record_for_write(record, repo_root=repo_root)
    dest = instance_record_path(Path(run_dir), plan_id)
    _atomic_write_json(dest, clean_payload)
    return dest


def read_reusable_instance_record(
    run_dir: Path, plan_id: str
) -> Optional[Dict[str, Any]]:
    """Read a persisted reusable IPD instance record, or return ``None`` if absent/invalid."""
    dest = instance_record_path(Path(run_dir), plan_id)
    try:
        data = json.loads(dest.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    return data


def list_reusable_instance_records(run_dir: Path) -> List[Dict[str, Any]]:
    """Return all valid persisted reusable IPD instance records under ``<run_dir>/instances/``."""
    inst_dir = Path(run_dir) / "instances"
    if not inst_dir.is_dir():
        return []
    records: List[Dict[str, Any]] = []
    for path in sorted(inst_dir.glob("*.json")):
        if path.name.startswith("."):
            continue
        if not _core.is_valid_artifact_id(path.stem):
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            records.append(data)
    return records


def _git_text(repo_root: Path, args: Sequence[str]) -> Tuple[int, str, str]:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


def _git_bytes(repo_root: Path, args: Sequence[str]) -> Tuple[int, bytes, bytes]:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo_root),
        capture_output=True,
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


def _mirror_status_from_text(text: str) -> Optional[str]:
    """Read the in-file front-matter mirror status (or legacy `- Status:` bullet)."""
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import plans as _plans

    if not text:
        return None
    stripped = text.lstrip("\ufeff")
    if stripped.startswith("---"):
        try:
            parsed = _meta.parse_artifact_mirror(stripped, allow_statusless=True)
            raw = parsed.get("status")
            return _plans.normalize_status(str(raw)) if raw is not None else None
        except ValueError:
            pass
    st = _meta.read_text(_meta.metadata_region(stripped), record_type="ipd")
    raw_st = st.status or (
        st.legacy_raw_status.strip().split()[0]
        if st.legacy_raw_status and st.legacy_raw_status.strip()
        else None
    )
    return _plans.normalize_status(raw_st) if raw_st else None


def _meta_log_status_at_rev(
    work_root: Path, plan_id: str, rev: str
) -> Tuple[Optional[str], Optional[str]]:
    """Return ``(replayed_status, error)`` for ``meta/<plan_id>.jsonl`` at ``rev``."""
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import check_engine as _ce
    from agent_workflows import plans as _plans

    ctx = _ce._git_read_at_context(work_root)
    with _meta.ephemeral_if_uninitialized():
        res = _meta._read_log_state_at(plan_id, rev, project_context=ctx)
    if res.kind == "ok" and res.state is not None:
        return _plans.normalize_status(res.state.status), None
    if res.kind == "missing":
        return None, None
    return None, res.error or f"metadata log unreadable at {rev} ({res.kind})"


def verify_reusable_source_stable(
    repo_root: Path,
    plan_id: str,
    receipt: Mapping[str, Any],
    *,
    target_dir: Optional[Path] = None,
    dep_satisfied_at_start: Optional[bool] = None,
) -> ReuseCheckResult:
    """Enforce ``IPD-REUSE-SOURCE-STABLE`` (spec ``76hik-sih74`` Section 4.7).

    Verifies:
      1. The canonical plan remains at ``receipt["source_path"]`` under
         ``.aw/records/plans/reusable/``.
      2. Its metadata log status and front-matter mirror status remain ``reusable``.
      3. ``Item-Dependencies`` was satisfied at instance start (checking
         ``receipt["dependencies_satisfied_at_start"]`` or ``dep_satisfied_at_start``)
         and its statement syntax remains valid and non-``unresolved``.
      4. Exact raw file bytes SHA-256 on disk AND at candidate ``HEAD`` equal
         ``receipt["source_bytes_sha256"]``.
      5. No uncommitted modification exists on the standing source path.
    """
    from agent_workflows import ipd_lifecycle as _life
    from agent_workflows import ipd_lint as _lint
    from agent_workflows import ipd_schema as _schema
    from agent_workflows import plans as _plans

    work_root = Path(target_dir) if target_dir is not None else Path(repo_root)
    findings: List[ReuseFinding] = []
    evidence: Dict[str, Any] = {"plan_id": plan_id}

    def _add(where: str, detail: str) -> None:
        findings.append(
            ReuseFinding(
                code=CODE_REUSE_SOURCE_STABLE,
                where=where,
                detail=detail,
                message=format_reuse_failure_message(
                    CODE_REUSE_SOURCE_STABLE, plan_id, detail=detail
                ),
            )
        )

    if not isinstance(receipt, Mapping):
        _add("receipt", "missing or invalid begin receipt")
        msg = format_reuse_failure_message(
            CODE_REUSE_SOURCE_STABLE,
            plan_id,
            detail="; ".join(f.detail for f in findings),
        )
        return ReuseCheckResult(
            False, CODE_REUSE_SOURCE_STABLE, msg, tuple(findings), evidence
        )

    raw_source_path = str(
        receipt.get("source_path") or receipt.get("plan_path") or ""
    ).strip()
    source_path = ""
    try:
        source_path = validate_repo_relative_path(raw_source_path, label="source_path")
    except ValueError as exc:
        _add("source_path", str(exc))

    evidence["source_path"] = source_path
    if source_path and not (
        source_path.startswith(_REUSABLE_PLANS_PREFIX)
        and source_path.endswith(".ipd.md")
    ):
        _add(
            source_path,
            f"source_path {source_path!r} is not under {_REUSABLE_PLANS_PREFIX!r}",
        )

    expected_sha = str(receipt.get("source_bytes_sha256") or "").strip()
    evidence["expected_source_bytes_sha256"] = expected_sha
    if not expected_sha or not _SHA256_HEX_RE.match(expected_sha):
        _add(
            "receipt.source_bytes_sha256",
            "begin receipt lacks a valid source_bytes_sha256 digest",
        )

    dep_ok = (
        dep_satisfied_at_start
        if dep_satisfied_at_start is not None
        else receipt.get("dependencies_satisfied_at_start")
    )
    evidence["dependencies_satisfied_at_start"] = dep_ok
    if dep_ok is not True:
        _add(
            "receipt.dependencies_satisfied_at_start",
            "pre-instance Item-Dependencies satisfaction was not verified at start",
        )

    if source_path:
        disk_path = work_root / source_path
        if not disk_path.is_file():
            _add(
                source_path,
                f"standing reusable plan is missing on disk at {source_path}",
            )
        else:
            try:
                disk_bytes = disk_path.read_bytes()
            except OSError as exc:
                _add(source_path, f"cannot read standing reusable plan bytes: {exc}")
                disk_bytes = b""
            if disk_bytes or disk_path.stat().st_size == 0:
                disk_sha = hashlib.sha256(disk_bytes).hexdigest()
                evidence["disk_source_bytes_sha256"] = disk_sha
                if expected_sha and disk_sha != expected_sha:
                    _add(
                        source_path,
                        f"on-disk raw bytes SHA-256 ({disk_sha[:12]}) differs from frozen "
                        f"begin digest ({expected_sha[:12]})",
                    )

            disk_text = disk_bytes.decode("utf-8", errors="replace")
            mirror_status = _mirror_status_from_text(disk_text)
            evidence["mirror_status"] = mirror_status
            if mirror_status != "reusable":
                _add(
                    source_path,
                    f"front-matter mirror status is {mirror_status!r}, expected 'reusable'",
                )

            # Check metadata log on disk (when present).
            meta_log_path = work_root / ".aw" / "records" / "meta" / f"{plan_id}.jsonl"
            plan_state = _life._resolve_plan_state(
                disk_path, disk_text, repo_root=work_root
            )
            if meta_log_path.is_file():
                if plan_state is None:
                    _add(
                        f".aw/records/meta/{plan_id}.jsonl",
                        "metadata log failed to replay cleanly",
                    )
                else:
                    log_status = _plans.normalize_status(
                        getattr(plan_state, "status", None)
                    )
                    evidence["meta_log_status"] = log_status
                    if log_status != "reusable":
                        _add(
                            f".aw/records/meta/{plan_id}.jsonl",
                            f"metadata log status is {log_status!r}, expected 'reusable'",
                        )

            # Re-verify Item-Dependencies statement syntax on the standing source.
            doc = _lint.parse(disk_text, state=plan_state, path=disk_path)
            dep_raw = (
                doc.meta_fields.get(_schema.META_ITEM_DEPENDENCIES) or ""
            ).strip()
            _edges, dep_ready, dep_err = _schema.parse_item_dependencies(dep_raw)
            if dep_err or not dep_ready:
                _add(
                    source_path,
                    f"Item-Dependencies statement invalid or unresolved: {dep_err or 'unresolved'}",
                )

        # Check exact raw bytes at candidate HEAD.
        rc_head, head_bytes, head_err = _git_bytes(
            work_root, ["show", f"HEAD:{source_path}"]
        )
        if rc_head != 0:
            err_txt = head_err.decode("utf-8", errors="replace").strip()
            _add(
                source_path,
                f"standing reusable plan missing at candidate HEAD ({err_txt or 'git show failed'})",
            )
        else:
            head_sha = hashlib.sha256(head_bytes).hexdigest()
            evidence["head_source_bytes_sha256"] = head_sha
            if expected_sha and head_sha != expected_sha:
                _add(
                    source_path,
                    f"candidate HEAD raw bytes SHA-256 ({head_sha[:12]}) differs from frozen "
                    f"begin digest ({expected_sha[:12]})",
                )

        # Check metadata log status at candidate HEAD when present.
        head_log_status, head_log_err = _meta_log_status_at_rev(
            work_root, plan_id, "HEAD"
        )
        if head_log_err is not None:
            _add(
                f".aw/records/meta/{plan_id}.jsonl",
                f"metadata log at candidate HEAD is invalid: {head_log_err}",
            )
        elif head_log_status is not None and head_log_status != "reusable":
            _add(
                f".aw/records/meta/{plan_id}.jsonl",
                f"metadata log status at candidate HEAD is {head_log_status!r}, expected 'reusable'",
            )

        # Check no uncommitted modification exists on the standing source path.
        rc_st, st_out, _st_err = _git_text(
            work_root, ["status", "--porcelain", "--", source_path]
        )
        if rc_st != 0:
            _add(source_path, "cannot determine git status for standing source path")
        elif st_out.strip():
            _add(
                source_path,
                f"uncommitted modification on standing source path: {st_out.strip()}",
            )

    if not findings:
        return ReuseCheckResult(True, CODE_REUSE_SOURCE_STABLE, "", (), evidence)

    summary_detail = "; ".join(f.detail for f in findings)
    return ReuseCheckResult(
        False,
        CODE_REUSE_SOURCE_STABLE,
        format_reuse_failure_message(
            CODE_REUSE_SOURCE_STABLE, plan_id, detail=summary_detail
        ),
        tuple(findings),
        evidence,
    )


def verify_reusable_instance_record(
    repo_root: Path,
    run_dir: Path,
    plan_id: str,
    receipt: Mapping[str, Any],
    *,
    plan_path: Optional[Path] = None,
    expected_commits: Optional[Sequence[str]] = None,
    target_dir: Optional[Path] = None,
) -> ReuseCheckResult:
    """Enforce ``IPD-REUSE-INSTANCE`` (spec ``76hik-sih74`` Section 4.7).

    Verifies:
      1. Separate instance JSON exists at ``<run_dir>/instances/<plan_id>.json`` and parses cleanly.
      2. ``schema_version``, ``run_id``, ``plan_id``, ``source_path``, ``source_bytes_sha256``,
         ``frozen_region_digest``, and ``base_head`` match the begin receipt and standing source.
      3. E/V bijection (``ipd_schema.bijection_errors``) holds against the standing source plan's
         parsed ``E-*`` and ``V-*`` IDs; every ``E-*`` has ``execution_state == "performed"``;
         every ``V-*`` has ``result == "pass"``, non-empty concrete ``observed_evidence``, and
         at least one structured ``evidence_bindings`` entry (valid kind plus non-empty
         identifier and digest).
      4. ``scope_delta`` (``in_scope_paths``, ``out_of_scope_paths``, ``widened_paths``,
         ``scope_result``) is present and reconciled without unexplained out-of-scope edits.
      5. ``commits`` matches ``expected_commits`` (when supplied) and passes
         ``ipd_lifecycle.verify_run_commit_contents`` path-ownership verification when commits exist.
    """
    from agent_workflows import ipd_lifecycle as _life
    from agent_workflows import ipd_lint as _lint
    from agent_workflows import ipd_schema as _schema

    work_root = Path(target_dir) if target_dir is not None else Path(repo_root)
    receipt_run_id = (
        str(receipt.get("run_id") or "").strip() if isinstance(receipt, Mapping) else ""
    )
    findings: List[ReuseFinding] = []
    evidence: Dict[str, Any] = {"plan_id": plan_id}

    def _add(where: str, detail: str, *, run_id_override: Optional[str] = None) -> None:
        rid = run_id_override or receipt_run_id or None
        findings.append(
            ReuseFinding(
                code=CODE_REUSE_INSTANCE,
                where=where,
                detail=detail,
                message=format_reuse_failure_message(
                    CODE_REUSE_INSTANCE, plan_id, run_id=rid, detail=detail
                ),
            )
        )

    if not isinstance(plan_id, str) or not _core.is_valid_artifact_id(plan_id):
        _add("plan_id", f"invalid plan_id {plan_id!r}")
        msg = format_reuse_failure_message(
            CODE_REUSE_INSTANCE,
            str(plan_id),
            run_id=receipt_run_id or None,
            detail="; ".join(f.detail for f in findings),
        )
        return ReuseCheckResult(
            False, CODE_REUSE_INSTANCE, msg, tuple(findings), evidence
        )

    if not isinstance(receipt, Mapping):
        _add("receipt", "missing or invalid begin receipt")
        msg = format_reuse_failure_message(
            CODE_REUSE_INSTANCE,
            plan_id,
            detail="; ".join(f.detail for f in findings),
        )
        return ReuseCheckResult(
            False, CODE_REUSE_INSTANCE, msg, tuple(findings), evidence
        )

    inst_path = instance_record_path(Path(run_dir), plan_id)
    evidence["instance_path"] = f"instances/{plan_id}.json"
    if not inst_path.is_file():
        _add(evidence["instance_path"], "instance record file does not exist")
        msg = format_reuse_failure_message(
            CODE_REUSE_INSTANCE,
            plan_id,
            run_id=receipt_run_id or None,
            detail="; ".join(f.detail for f in findings),
        )
        return ReuseCheckResult(
            False, CODE_REUSE_INSTANCE, msg, tuple(findings), evidence
        )

    try:
        record = json.loads(inst_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        _add(evidence["instance_path"], f"instance record is not valid JSON: {exc}")
        msg = format_reuse_failure_message(
            CODE_REUSE_INSTANCE,
            plan_id,
            run_id=receipt_run_id or None,
            detail="; ".join(f.detail for f in findings),
        )
        return ReuseCheckResult(
            False, CODE_REUSE_INSTANCE, msg, tuple(findings), evidence
        )

    if not isinstance(record, dict):
        _add(evidence["instance_path"], "instance record root must be a JSON object")
        msg = format_reuse_failure_message(
            CODE_REUSE_INSTANCE,
            plan_id,
            run_id=receipt_run_id or None,
            detail="; ".join(f.detail for f in findings),
        )
        return ReuseCheckResult(
            False, CODE_REUSE_INSTANCE, msg, tuple(findings), evidence
        )

    rec_run_id = str(record.get("run_id") or "").strip()
    effective_run_id = receipt_run_id or rec_run_id or None
    evidence["run_id"] = rec_run_id

    if record.get("schema_version") != REUSABLE_INSTANCE_SCHEMA_VERSION:
        _add(
            "schema_version",
            f"expected schema_version {REUSABLE_INSTANCE_SCHEMA_VERSION}, got {record.get('schema_version')!r}",
            run_id_override=effective_run_id,
        )

    if not rec_run_id:
        _add("run_id", "instance record run_id must be a non-empty string")
    elif receipt_run_id and rec_run_id != receipt_run_id:
        _add(
            "run_id",
            f"instance record run_id {rec_run_id!r} does not match receipt run_id {receipt_run_id!r}",
            run_id_override=effective_run_id,
        )

    if record.get("plan_id") != plan_id:
        _add(
            "plan_id",
            f"instance record plan_id {record.get('plan_id')!r} does not match {plan_id!r}",
            run_id_override=effective_run_id,
        )

    receipt_source_path = (
        str(receipt.get("source_path") or receipt.get("plan_path") or "")
        .strip()
        .replace("\\", "/")
    )
    rec_source_path = ""
    try:
        rec_source_path = validate_repo_relative_path(
            record.get("source_path"), label="source_path"
        )
    except ValueError as exc:
        _add("source_path", str(exc), run_id_override=effective_run_id)

    if (
        rec_source_path
        and receipt_source_path
        and rec_source_path != receipt_source_path
    ):
        _add(
            "source_path",
            f"instance record source_path {rec_source_path!r} does not match receipt {receipt_source_path!r}",
            run_id_override=effective_run_id,
        )

    standing_path = (
        Path(plan_path)
        if plan_path is not None
        else (work_root / (receipt_source_path or rec_source_path))
    )
    standing_bytes = b""
    standing_text = ""
    standing_sha = ""
    standing_frozen = ""
    standing_doc = None
    if not standing_path.is_file():
        _add(
            "source_path",
            f"standing source plan not found at {standing_path.name}",
            run_id_override=effective_run_id,
        )
    else:
        standing_bytes = standing_path.read_bytes()
        standing_text = standing_path.read_text(encoding="utf-8")
        standing_sha = hashlib.sha256(standing_bytes).hexdigest()
        standing_state = _life._resolve_plan_state(
            standing_path, standing_text, repo_root=work_root
        )
        standing_frozen = _life.frozen_region_digest(
            standing_text, state=standing_state
        )
        standing_doc = _lint.parse(
            standing_text, state=standing_state, path=standing_path
        )

    rec_source_sha = str(record.get("source_bytes_sha256") or "").strip()
    receipt_source_sha = str(receipt.get("source_bytes_sha256") or "").strip()
    if not rec_source_sha or not _SHA256_HEX_RE.match(rec_source_sha):
        _add(
            "source_bytes_sha256",
            "instance record lacks a valid source_bytes_sha256 digest",
            run_id_override=effective_run_id,
        )
    else:
        if receipt_source_sha and rec_source_sha != receipt_source_sha:
            _add(
                "source_bytes_sha256",
                f"instance source_bytes_sha256 ({rec_source_sha[:12]}) does not match begin receipt ({receipt_source_sha[:12]})",
                run_id_override=effective_run_id,
            )
        if standing_sha and rec_source_sha != standing_sha:
            _add(
                "source_bytes_sha256",
                f"instance source_bytes_sha256 ({rec_source_sha[:12]}) does not match standing source ({standing_sha[:12]})",
                run_id_override=effective_run_id,
            )

    rec_frozen = str(record.get("frozen_region_digest") or "").strip()
    receipt_frozen = str(receipt.get("frozen_region_digest") or "").strip()
    if not rec_frozen:
        _add(
            "frozen_region_digest",
            "instance record lacks frozen_region_digest",
            run_id_override=effective_run_id,
        )
    else:
        if receipt_frozen and rec_frozen != receipt_frozen:
            _add(
                "frozen_region_digest",
                f"instance frozen_region_digest ({rec_frozen[:12]}) does not match begin receipt ({receipt_frozen[:12]})",
                run_id_override=effective_run_id,
            )
        if standing_frozen and rec_frozen != standing_frozen:
            _add(
                "frozen_region_digest",
                f"instance frozen_region_digest ({rec_frozen[:12]}) does not match standing source ({standing_frozen[:12]})",
                run_id_override=effective_run_id,
            )

    rec_base_head = str(record.get("base_head") or "").strip()
    receipt_base_head = str(receipt.get("base_head") or "").strip()
    if not rec_base_head or rec_base_head == "unversioned":
        _add(
            "base_head",
            "instance record lacks a valid base_head",
            run_id_override=effective_run_id,
        )
    elif receipt_base_head and rec_base_head != receipt_base_head:
        _add(
            "base_head",
            f"instance base_head ({rec_base_head[:12]}) does not match begin receipt ({receipt_base_head[:12]})",
            run_id_override=effective_run_id,
        )

    # E/V bijection and per-item completion/evidence validation against standing source.
    e_items = record.get("e_items")
    v_items = record.get("v_items")
    if not isinstance(e_items, dict):
        _add(
            "e_items",
            "instance record e_items must be an object",
            run_id_override=effective_run_id,
        )
        e_items = {}
    if not isinstance(v_items, dict):
        _add(
            "v_items",
            "instance record v_items must be an object",
            run_id_override=effective_run_id,
        )
        v_items = {}

    if standing_doc is not None:
        source_e_ids = [leaf.ident for leaf in standing_doc.exec_leaves if leaf.ident]
        source_v_targets = {
            leaf.ident: leaf.target for leaf in standing_doc.valid_leaves if leaf.ident
        }
        source_v_ids = list(source_v_targets.keys())
        evidence["e_total"] = len(source_e_ids)
        evidence["v_total"] = len(source_v_ids)

        if not source_e_ids:
            _add(
                "e_items",
                "standing source plan declares no E-* items",
                run_id_override=effective_run_id,
            )
        source_bij = _schema.bijection_errors(source_e_ids, source_v_targets)
        for berr in source_bij:
            _add(
                "bijection",
                f"standing source E/V bijection error: {berr}",
                run_id_override=effective_run_id,
            )

        missing_e = sorted(set(source_e_ids) - set(e_items.keys()))
        extra_e = sorted(set(e_items.keys()) - set(source_e_ids))
        if missing_e:
            _add(
                "e_items",
                f"missing E-* execution entries: {', '.join(missing_e)}",
                run_id_override=effective_run_id,
            )
        if extra_e:
            _add(
                "e_items",
                f"unexpected E-* execution entries not in standing source: {', '.join(extra_e)}",
                run_id_override=effective_run_id,
            )

        missing_v = sorted(set(source_v_ids) - set(v_items.keys()))
        extra_v = sorted(set(v_items.keys()) - set(source_v_ids))
        if missing_v:
            _add(
                "v_items",
                f"missing V-* validation entries: {', '.join(missing_v)}",
                run_id_override=effective_run_id,
            )
        if extra_v:
            _add(
                "v_items",
                f"unexpected V-* validation entries not in standing source: {', '.join(extra_v)}",
                run_id_override=effective_run_id,
            )

        # Verify E/V bijection on the instance record's own reported IDs.
        rec_v_targets: Dict[str, str] = {}
        for v_id, v_entry in v_items.items():
            if (
                isinstance(v_entry, dict)
                and isinstance(v_entry.get("validates"), str)
                and v_entry["validates"].strip()
            ):
                rec_v_targets[v_id] = v_entry["validates"].strip()
            elif v_id in source_v_targets:
                rec_v_targets[v_id] = source_v_targets[v_id]
        rec_bij = _schema.bijection_errors(list(e_items.keys()), rec_v_targets)
        for berr in rec_bij:
            _add(
                "bijection",
                f"instance record E/V bijection error: {berr}",
                run_id_override=effective_run_id,
            )

        for e_id in source_e_ids:
            e_entry = e_items.get(e_id)
            if not isinstance(e_entry, dict):
                if e_id in e_items:
                    _add(
                        f"e_items.{e_id}",
                        f"{e_id} entry must be an object",
                        run_id_override=effective_run_id,
                    )
                continue
            exec_state = str(e_entry.get("execution_state") or "").strip().lower()
            if exec_state != "performed":
                _add(
                    f"e_items.{e_id}",
                    f"{e_id} execution_state is {exec_state!r}, expected 'performed'",
                    run_id_override=effective_run_id,
                )

        v_passed = 0
        for v_id in source_v_ids:
            v_entry = v_items.get(v_id)
            if not isinstance(v_entry, dict):
                if v_id in v_items:
                    _add(
                        f"v_items.{v_id}",
                        f"{v_id} entry must be an object",
                        run_id_override=effective_run_id,
                    )
                continue
            v_res = str(v_entry.get("result") or "").strip().lower()
            if v_res != "pass":
                _add(
                    f"v_items.{v_id}",
                    f"{v_id} result is {v_res!r}, expected 'pass'",
                    run_id_override=effective_run_id,
                )
            obs = v_entry.get("observed_evidence")
            obs_str = obs.strip() if isinstance(obs, str) else ""
            if not obs_str or obs_str.lower() in _PLACEHOLDER_EVIDENCE:
                _add(
                    f"v_items.{v_id}",
                    f"{v_id} lacks non-empty concrete observed_evidence",
                    run_id_override=effective_run_id,
                )
            bindings = v_entry.get("evidence_bindings")
            if not isinstance(bindings, list) or not bindings:
                _add(
                    f"v_items.{v_id}",
                    f"{v_id} lacks structured evidence_bindings",
                    run_id_override=effective_run_id,
                )
            else:
                valid_binding_count = 0
                for b_idx, binding in enumerate(bindings):
                    if not isinstance(binding, dict):
                        _add(
                            f"v_items.{v_id}.evidence_bindings[{b_idx}]",
                            f"{v_id} evidence_bindings[{b_idx}] must be an object",
                            run_id_override=effective_run_id,
                        )
                        continue
                    b_kind = str(binding.get("kind") or "").strip().lower()
                    b_ref = str(
                        binding.get("ref")
                        or binding.get("id")
                        or binding.get("path")
                        or binding.get("command")
                        or ""
                    ).strip()
                    b_digest = str(
                        binding.get("sha256") or binding.get("digest") or ""
                    ).strip()
                    if b_kind not in VALID_EVIDENCE_BINDING_KINDS:
                        _add(
                            f"v_items.{v_id}.evidence_bindings[{b_idx}]",
                            f"{v_id} evidence_bindings[{b_idx}] has invalid kind {b_kind!r} "
                            f"(expected one of {sorted(VALID_EVIDENCE_BINDING_KINDS)})",
                            run_id_override=effective_run_id,
                        )
                        continue
                    if not b_ref:
                        _add(
                            f"v_items.{v_id}.evidence_bindings[{b_idx}]",
                            f"{v_id} evidence_bindings[{b_idx}] lacks a non-empty identifier/ref",
                            run_id_override=effective_run_id,
                        )
                        continue
                    if not b_digest:
                        _add(
                            f"v_items.{v_id}.evidence_bindings[{b_idx}]",
                            f"{v_id} evidence_bindings[{b_idx}] lacks a non-empty digest/sha256",
                            run_id_override=effective_run_id,
                        )
                        continue
                    valid_binding_count += 1
                if (
                    v_res == "pass"
                    and obs_str
                    and obs_str.lower() not in _PLACEHOLDER_EVIDENCE
                    and valid_binding_count == len(bindings)
                ):
                    v_passed += 1
        evidence["v_passed"] = v_passed

    # Scope delta validation and out-of-scope reconciliation check.
    scope_delta = record.get("scope_delta")
    owned_paths: List[str] = []
    if not isinstance(scope_delta, dict):
        _add(
            "scope_delta",
            "instance record lacks a scope_delta object",
            run_id_override=effective_run_id,
        )
    else:
        for required_key in (
            "in_scope_paths",
            "out_of_scope_paths",
            "widened_paths",
            "scope_result",
        ):
            if required_key not in scope_delta:
                _add(
                    f"scope_delta.{required_key}",
                    f"scope_delta is missing required field {required_key!r}",
                    run_id_override=effective_run_id,
                )

        parsed_lists: Dict[str, List[str]] = {}
        for list_key in ("in_scope_paths", "out_of_scope_paths", "widened_paths"):
            raw_val = scope_delta.get(list_key)
            if not isinstance(raw_val, list):
                if list_key in scope_delta:
                    _add(
                        f"scope_delta.{list_key}",
                        f"scope_delta.{list_key} must be a list",
                        run_id_override=effective_run_id,
                    )
                parsed_lists[list_key] = []
                continue
            clean_list: List[str] = []
            for p in raw_val:
                try:
                    clean_list.append(
                        validate_repo_relative_path(p, label=f"scope_delta.{list_key}")
                    )
                except ValueError as exc:
                    _add(
                        f"scope_delta.{list_key}",
                        str(exc),
                        run_id_override=effective_run_id,
                    )
            parsed_lists[list_key] = clean_list
            owned_paths.extend(clean_list)

        scope_result = str(scope_delta.get("scope_result") or "").strip().lower()
        evidence["scope_result"] = scope_result
        if scope_result not in VALID_SCOPE_RESULTS:
            _add(
                "scope_delta.scope_result",
                f"scope_delta.scope_result is {scope_result!r}, expected one of {sorted(VALID_SCOPE_RESULTS)}",
                run_id_override=effective_run_id,
            )

        out_of_scope = parsed_lists.get("out_of_scope_paths", [])
        if out_of_scope:
            raw_reasons = scope_delta.get("scope_reasons")
            reason_map: Dict[str, str] = {}
            if isinstance(raw_reasons, Mapping):
                for rk, rv in raw_reasons.items():
                    if isinstance(rk, str) and isinstance(rv, str) and rv.strip():
                        try:
                            reason_map[validate_repo_relative_path(rk)] = rv.strip()
                        except ValueError:
                            pass
            unexplained = [p for p in out_of_scope if p not in reason_map]
            if unexplained:
                _add(
                    "scope_delta.out_of_scope_paths",
                    f"unexplained out-of-scope path(s): {', '.join(unexplained)}",
                    run_id_override=effective_run_id,
                )

    # Commits verification (expected_commits + verify_run_commit_contents when commits exist).
    commits = record.get("commits")
    if not isinstance(commits, list):
        _add(
            "commits",
            "instance record commits must be a list",
            run_id_override=effective_run_id,
        )
        norm_commits: List[str] = []
    else:
        norm_commits = []
        for idx, c in enumerate(commits):
            if not isinstance(c, str) or not _COMMIT_SHA_RE.match(c.strip()):
                _add(
                    f"commits[{idx}]",
                    f"invalid commit SHA entry {c!r}",
                    run_id_override=effective_run_id,
                )
            else:
                norm_commits.append(c.strip())

    evidence["commits"] = list(norm_commits)
    if expected_commits is not None:
        exp_list = [str(c).strip() for c in expected_commits if str(c).strip()]
        if norm_commits != exp_list:
            _add(
                "commits",
                f"instance commits {norm_commits!r} do not match expected run-owned commits {exp_list!r}",
                run_id_override=effective_run_id,
            )

    if rec_base_head and rec_base_head != "unversioned":
        resolved_norm_commits: Set[str] = set()
        for sha in norm_commits:
            rc_t, out_t, _err_t = _git_text(work_root, ["cat-file", "-t", sha])
            if rc_t != 0 or out_t.strip() != "commit":
                _add(
                    "commits",
                    f"recorded commit {sha!r} does not exist in git repository",
                    run_id_override=effective_run_id,
                )
                continue
            rc_rp, out_rp, _err_rp = _git_text(
                work_root, ["rev-parse", "--verify", f"{sha}^{{commit}}"]
            )
            resolved_norm_commits.add(
                out_rp.strip() if rc_rp == 0 and out_rp.strip() else sha
            )
            rc_anc, _o1, _e1 = _git_text(
                work_root, ["merge-base", "--is-ancestor", sha, "HEAD"]
            )
            if rc_anc != 0:
                _add(
                    "commits",
                    f"recorded commit {sha!r} is not reachable from candidate HEAD",
                    run_id_override=effective_run_id,
                )
            rc_base, _o2, _e2 = _git_text(
                work_root, ["merge-base", "--is-ancestor", sha, rec_base_head]
            )
            if rc_base == 0:
                _add(
                    "commits",
                    f"recorded commit {sha!r} predates or equals base_head {rec_base_head[:12]}",
                    run_id_override=effective_run_id,
                )

        commit_res = _life.verify_run_commit_contents(
            work_root,
            base_head=rec_base_head,
            plan_id6=plan_id,
            owned_paths=owned_paths,
            head_ref="HEAD",
            plan_rel=receipt_source_path or rec_source_path or None,
        )
        evidence["commit_contents"] = {
            "ok": commit_res.ok,
            "detail": commit_res.detail,
            "commits": list(commit_res.commit_shas),
        }
        if not commit_res.ok:
            _add("commits", commit_res.detail, run_id_override=effective_run_id)
        elif commit_res.commit_shas:

            def _is_driver_turn_sha(commit_sha: str) -> bool:
                rc_s, out_s, _ = _git_text(
                    work_root, ["log", "-1", "--format=%s", commit_sha]
                )
                subj = out_s.strip() if rc_s == 0 else ""
                if not (subj.startswith("aw: record ") and " turn #" in subj):
                    return False
                rc_p, out_p, _ = _git_text(
                    work_root,
                    ["diff-tree", "--no-commit-id", "--name-only", "-r", commit_sha],
                )
                if rc_p != 0:
                    return False
                changed = [
                    ln.strip().replace("\\", "/")
                    for ln in out_p.splitlines()
                    if ln.strip()
                ]
                return changed == [f".aw/records/meta/{plan_id}.jsonl"]

            missing_trailered = [
                sha
                for sha in commit_res.commit_shas
                if sha not in resolved_norm_commits and not _is_driver_turn_sha(sha)
            ]
            if missing_trailered:
                _add(
                    "commits",
                    f"run-owned trailered commit(s) missing from instance record commits: "
                    f"{', '.join(missing_trailered)}",
                    run_id_override=effective_run_id,
                )

    if not findings:
        return ReuseCheckResult(True, CODE_REUSE_INSTANCE, "", (), evidence)

    summary_detail = "; ".join(f.detail for f in findings)
    return ReuseCheckResult(
        False,
        CODE_REUSE_INSTANCE,
        format_reuse_failure_message(
            CODE_REUSE_INSTANCE,
            plan_id,
            run_id=effective_run_id,
            detail=summary_detail,
        ),
        tuple(findings),
        evidence,
    )


def _parse_jsonl_events(raw_text: str) -> List[Dict[str, Any]]:
    events: List[Dict[str, Any]] = []
    for line in raw_text.splitlines():
        s = line.strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
        except ValueError:
            continue
        if isinstance(obj, dict):
            events.append(obj)
    return events


def _inspect_diff_for_executed_move(
    work_root: Path,
    diff_output: str,
    *,
    source_path: str,
    plan_id: str,
    surface_label: str,
) -> List[Tuple[str, str]]:
    """Scan ``git diff --name-status -M -C`` output for any move/copy/add of this plan to ``executed/``."""
    from agent_workflows import artifact_meta as _meta

    hits: List[Tuple[str, str]] = []
    for line in diff_output.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        code = parts[0].strip()
        if (code.startswith("R") or code.startswith("C")) and len(parts) >= 3:
            old_path = parts[1].strip().replace("\\", "/")
            new_path = parts[2].strip().replace("\\", "/")
        else:
            old_path = ""
            new_path = parts[1].strip().replace("\\", "/")

        if _EXECUTED_SEGMENT not in ("/" + new_path):
            continue
        if source_path and old_path == source_path:
            hits.append(
                (
                    new_path,
                    f"standing reusable plan moved/copied from {old_path} to {new_path} ({surface_label})",
                )
            )
            continue
        if plan_id and plan_id in Path(new_path).name:
            hits.append(
                (
                    new_path,
                    f"reusable plan {plan_id} placed in {new_path} ({surface_label})",
                )
            )
            continue
        # Check mirror id inside newly added/modified executed file on disk or in git.
        cand_file = work_root / new_path
        if cand_file.is_file():
            try:
                cand_id = _meta.read_mirror_id6(
                    cand_file.read_text(encoding="utf-8", errors="replace")
                )
            except OSError:
                cand_id = None
            if cand_id == plan_id:
                hits.append(
                    (
                        new_path,
                        f"reusable plan {plan_id} written into {new_path} ({surface_label})",
                    )
                )
    return hits


def verify_reusable_no_terminal_move(
    repo_root: Path,
    plan_id: str,
    receipt: Mapping[str, Any],
    *,
    target_dir: Optional[Path] = None,
) -> ReuseCheckResult:
    """Enforce ``IPD-REUSE-NO-TERMINAL-MOVE`` (spec ``76hik-sih74`` Section 4.7).

    Inspects git diff (``base_head..HEAD``, staged index, working tree, and untracked files
    under ``executed/``) and ``.aw/records/meta/<plan_id>.jsonl`` events appended after the
    begin baseline to prove no move or copy to ``executed/`` and no ``transition`` event to
    ``executed`` occurred.
    """
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import plans as _plans

    work_root = Path(target_dir) if target_dir is not None else Path(repo_root)
    source_path = (
        str(receipt.get("source_path") or receipt.get("plan_path") or "")
        .strip()
        .replace("\\", "/")
        if isinstance(receipt, Mapping)
        else ""
    )
    base_head = (
        str(receipt.get("base_head") or "").strip()
        if isinstance(receipt, Mapping)
        else ""
    )

    findings: List[ReuseFinding] = []
    seen_details: Set[Tuple[str, str]] = set()
    evidence: Dict[str, Any] = {
        "plan_id": plan_id,
        "source_path": source_path,
        "base_head": base_head,
    }

    def _add(where: str, detail: str) -> None:
        key = (where, detail)
        if key in seen_details:
            return
        seen_details.add(key)
        findings.append(
            ReuseFinding(
                code=CODE_REUSE_NO_TERMINAL_MOVE,
                where=where,
                detail=detail,
                message=format_reuse_failure_message(
                    CODE_REUSE_NO_TERMINAL_MOVE, plan_id, detail=detail
                ),
            )
        )

    # 1. Inspect committed range base_head..HEAD, staged index, and working tree diffs.
    diff_surfaces: List[Tuple[str, List[str]]] = [
        ("staged index", ["diff", "--cached", "--name-status", "-M", "-C"]),
        ("working tree", ["diff", "--name-status", "-M", "-C"]),
    ]
    if base_head and base_head != "unversioned":
        diff_surfaces.insert(
            0,
            (
                f"commits {base_head[:12]}..HEAD",
                ["diff", "--name-status", "-M", "-C", f"{base_head}..HEAD"],
            ),
        )

    for surface_label, git_args in diff_surfaces:
        rc_d, out_d, _err_d = _git_text(work_root, git_args)
        if rc_d == 0 and out_d.strip():
            for where, detail in _inspect_diff_for_executed_move(
                work_root,
                out_d,
                source_path=source_path,
                plan_id=plan_id,
                surface_label=surface_label,
            ):
                _add(where, detail)

    # Check untracked files dropped into executed/.
    rc_u, out_u, _err_u = _git_text(
        work_root,
        [
            "ls-files",
            "--others",
            "--exclude-standard",
            "--",
            ".aw/records/plans/executed",
        ],
    )
    if rc_u == 0 and out_u.strip():
        for rel in out_u.splitlines():
            rel_norm = rel.strip().replace("\\", "/")
            if not rel_norm:
                continue
            matched = bool(plan_id and plan_id in Path(rel_norm).name)
            if not matched:
                cand_path = work_root / rel_norm
                if cand_path.is_file():
                    try:
                        matched = (
                            _meta.read_mirror_id6(
                                cand_path.read_text(encoding="utf-8", errors="replace")
                            )
                            == plan_id
                        )
                    except OSError:
                        matched = False
            if matched:
                _add(
                    rel_norm,
                    f"untracked copy of reusable plan {plan_id} placed in {rel_norm}",
                )

    # 2. Inspect .aw/records/meta/<plan_id>.jsonl events appended after the begin baseline.
    meta_rel = f".aw/records/meta/{plan_id}.jsonl"
    base_events: List[Dict[str, Any]] = []
    if base_head and base_head != "unversioned":
        rc_bm, out_bm, _err_bm = _git_text(
            work_root, ["show", f"{base_head}:{meta_rel}"]
        )
        if rc_bm == 0 and out_bm:
            base_events = _parse_jsonl_events(out_bm)
    base_count = len(base_events)
    base_max_seq = max(
        (int(ev.get("seq", 0)) for ev in base_events if isinstance(ev.get("seq"), int)),
        default=0,
    )

    meta_versions: List[Tuple[str, Optional[str]]] = []
    rc_hm, out_hm, _err_hm = _git_text(work_root, ["show", f"HEAD:{meta_rel}"])
    if rc_hm == 0 and out_hm:
        meta_versions.append(("HEAD", out_hm))
    rc_sm, out_sm, _err_sm = _git_text(work_root, ["show", f":0:{meta_rel}"])
    if rc_sm == 0 and out_sm:
        meta_versions.append(("staged index", out_sm))
    disk_meta = work_root / meta_rel
    if disk_meta.is_file():
        try:
            meta_versions.append(
                ("working tree", disk_meta.read_text(encoding="utf-8"))
            )
        except OSError:
            pass

    for surface_label, raw_meta in meta_versions:
        if not raw_meta:
            continue
        events = _parse_jsonl_events(raw_meta)
        for idx, ev in enumerate(events):
            ev_seq = ev.get("seq")
            is_after_baseline = (
                isinstance(ev_seq, int) and ev_seq > base_max_seq
            ) or idx >= base_count
            if not is_after_baseline:
                continue
            op = ev.get("op")
            if (
                op == "transition"
                and _plans.normalize_status(str(ev.get("to") or "")) == "executed"
            ):
                _add(
                    meta_rel,
                    f"metadata log records transition to 'executed' in {surface_label}",
                )
            elif op == "finalize":
                _add(
                    meta_rel,
                    f"metadata log records finalize event on reusable plan in {surface_label}",
                )
            elif op == "rename":
                dest_p = str(ev.get("path") or ev.get("to") or "").replace("\\", "/")
                if _EXECUTED_SEGMENT in ("/" + dest_p):
                    _add(
                        meta_rel,
                        f"metadata log records rename into executed/ ({dest_p}) in {surface_label}",
                    )

    # 3. Check front-matter mirror status flip to executed on source_path (HEAD, index, disk).
    if source_path:
        mirror_surfaces: List[Tuple[str, Optional[str]]] = []
        rc_hs, out_hs, _ = _git_text(work_root, ["show", f"HEAD:{source_path}"])
        if rc_hs == 0 and out_hs:
            mirror_surfaces.append(("HEAD", out_hs))
        rc_ss, out_ss, _ = _git_text(work_root, ["show", f":0:{source_path}"])
        if rc_ss == 0 and out_ss:
            mirror_surfaces.append(("staged index", out_ss))
        disk_src = work_root / source_path
        if disk_src.is_file():
            try:
                mirror_surfaces.append(
                    (
                        "working tree",
                        disk_src.read_text(encoding="utf-8", errors="replace"),
                    )
                )
            except OSError:
                pass
        for surface_label, text in mirror_surfaces:
            if text and _mirror_status_from_text(text) == "executed":
                _add(
                    source_path,
                    f"standing source status flipped to 'executed' in {surface_label}",
                )

    if not findings:
        return ReuseCheckResult(True, CODE_REUSE_NO_TERMINAL_MOVE, "", (), evidence)

    summary_detail = "; ".join(f.detail for f in findings)
    return ReuseCheckResult(
        False,
        CODE_REUSE_NO_TERMINAL_MOVE,
        format_reuse_failure_message(
            CODE_REUSE_NO_TERMINAL_MOVE, plan_id, detail=summary_detail
        ),
        tuple(findings),
        evidence,
    )
