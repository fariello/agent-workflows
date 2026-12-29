"""Run directory storage, state.json queue, hash-chained event log, locks, and publishing for aw synth.

Implements specification ``37jip-mej96`` state, locking, selector, owner-verb publication,
revision preservation, leak quarantine, and brief-companion provenance mirroring requirements
(``R-68``, ``R-70``, ``R-72``, ``R-74``, ``R-75``, ``R-77``, ``R-81a``, ``R-85``, ``R-88``,
``R-97``).

Reuses existing ``agent_workflows`` seams exclusively:
- ``runner_shared.state_root``, ``mint_run_dir``, and ``load_state``;
- ``run_viewer.discover_run_dirs`` for synth run discovery;
- ``run_ledger_store.compute_record_hash`` and ``GENESIS_HASH`` for canonical JSON SHA-256 chains;
- ``platform_lock.acquire`` (strictly non-blocking) and ``probe_free``;
- ``worktree_lease._process_start_token`` for PID-reuse-safe cancellation signaling;
- ``leak_sanitizer.build_ruleset`` and ``scan_text`` for fail-level leak quarantine;
- ``project_context.redact_public_context`` for machine-readable run views;
- ``artifact_core.artifact_allocation_lock`` and ``global_artifact_ids``;
- ``artifact_meta.append``, ``apply_in_file_mirror``, ``read``, and ``legacy_context``;
- ``research_cmd.plan_new``, ``_write_planned_research_file``, and ``run_set_outcome``;
- ``research_archive.plan_transition`` and ``apply_moves``;
- ``specs.run_new``, ``run_set``, ``run_note``, and ``artifact_rename.run_group_specs``.
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import datetime
import hashlib
import io
import json
import os
import re
import signal
import socket
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import (
    Any,
    Callable,
    Dict,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
)

from agent_workflows import artifact_core as _artifact_core
from agent_workflows import artifact_meta as _artifact_meta
from agent_workflows import artifact_naming as _artifact_naming
from agent_workflows import artifact_rename as _artifact_rename
from agent_workflows import leak_sanitizer as _leak_sanitizer
from agent_workflows import platform_lock as _platform_lock
from agent_workflows import record_placement as _record_placement
from agent_workflows import research_archive as _research_archive
from agent_workflows import research_cmd as _research_cmd
from agent_workflows import research_contract as _research_contract
from agent_workflows import run_ledger_store as _run_ledger_store
from agent_workflows import run_viewer as _run_viewer
from agent_workflows import runner_shared as _runner_shared
from agent_workflows import specs as _specs
from agent_workflows import synth_config as _synth_config
from agent_workflows import worktree_lease as _worktree_lease

# ==================================================================================================
# Constants & closed run-state partition (37jip-mej96 Section 6.4, R-81a, R-85)
# ==================================================================================================

SYNTH_SCHEMA_VERSION = 1
DRIVER_ID = "synth"

TERMINAL_RUN_STATES: frozenset[str] = frozenset(
    {
        "finalized-clean",
        "finalized-with-limitations",
        "superseded",
        "cancelled",
    }
)

NON_TERMINAL_RUN_STATES: frozenset[str] = frozenset(
    {
        "prepared",
        "running",
        "waiting-for-human",
        "capped",
        "interrupted",
        "ready-to-finalize",
        "failed",
    }
)

ALL_RUN_STATES: frozenset[str] = TERMINAL_RUN_STATES | NON_TERMINAL_RUN_STATES

FORBIDDEN_SPEC_STATUSES: frozenset[str] = frozenset(
    {"reviewed", "approved", "implementing", "implemented"}
)

DEFERRED_BODY_RESEARCH_KINDS: frozenset[str] = frozenset(
    {"reconciliation-report", "findings"}
)

STATE_FILENAME = "state.json"
RUN_FILENAME = "run.json"
EVENTS_FILENAME = "events.jsonl"
LOCK_FILENAME = "synth.lock"
LOCK_SIDECAR_FILENAME = "lock.json"
CANCEL_REQUEST_FILENAME = "cancel-requested.json"

MIN_RUN_PREFIX_LENGTH = 12

_PRIVATE_COMPANION_KEYS: frozenset[str] = frozenset(
    {
        "session_id",
        "session_ids",
        "start_token",
        "requester_pid",
        "pid",
        "host",
        "hostname",
        "username",
        "user",
        "raw_log",
        "raw_log_path",
    }
)

_WINDOWS_ABS_RE = re.compile(r"^[A-Za-z]:[\\/]")
_HOME_PATH_RE = re.compile(r"(?:^|[\s'\"(=])(/(?:home|Users|root)/[^\s'\")]*)")


# ==================================================================================================
# Error class
# ==================================================================================================


class SynthStateError(_synth_config.SynthConfigError):
    """Fail-closed refusal for synth state, event log, locking, selector, or publishing errors."""


# ==================================================================================================
# Data records
# ==================================================================================================


@dataclass(frozen=True)
class SynthRunEntry:
    """Summary of one discovered synth run directory."""

    run_id: str
    run_dir: Path
    state: str
    set_id: str
    kind: str
    created_at: str
    updated_at: str
    brief_id6: Optional[str] = None
    brief_path: Optional[str] = None
    request_id: Optional[str] = None
    request_digest: Optional[str] = None

    @property
    def is_terminal(self) -> bool:
        return self.state in TERMINAL_RUN_STATES

    def to_dict(self) -> Dict[str, Any]:
        return {
            "run_id": self.run_id,
            "state": self.state,
            "set_id": self.set_id,
            "kind": self.kind,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "brief_id6": self.brief_id6,
            "brief_path": self.brief_path,
            "request_id": self.request_id,
            "request_digest": self.request_digest,
        }


@dataclass(frozen=True)
class ReplayedRunState:
    """Deterministic state reconstructed from a synth run's hash-chained events.jsonl."""

    run_id: str
    state: str
    valid: bool
    error: Optional[str] = None
    waiting_reason: Optional[str] = None
    set_id: Optional[str] = None
    kind: Optional[str] = None
    brief_id6: Optional[str] = None
    brief_path: Optional[str] = None
    working_doc_id6: Optional[str] = None
    working_doc_type: Optional[str] = None
    matrix_id6: Optional[str] = None
    superseded_by: Optional[str] = None
    cancel_reason: Optional[str] = None
    records: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    dispatches: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    decisions: List[Dict[str, Any]] = field(default_factory=list)
    leaks: List[Dict[str, Any]] = field(default_factory=list)
    event_count: int = 0
    last_seq: int = 0
    last_hash: str = _run_ledger_store.GENESIS_HASH

    def to_dict(self) -> Dict[str, Any]:
        return {
            "run_id": self.run_id,
            "state": self.state,
            "valid": self.valid,
            "error": self.error,
            "waiting_reason": self.waiting_reason,
            "set_id": self.set_id,
            "kind": self.kind,
            "brief_id6": self.brief_id6,
            "brief_path": self.brief_path,
            "working_doc_id6": self.working_doc_id6,
            "working_doc_type": self.working_doc_type,
            "matrix_id6": self.matrix_id6,
            "superseded_by": self.superseded_by,
            "cancel_reason": self.cancel_reason,
            "records": copy.deepcopy(self.records),
            "dispatches": copy.deepcopy(self.dispatches),
            "decisions": copy.deepcopy(self.decisions),
            "leaks": copy.deepcopy(self.leaks),
            "event_count": self.event_count,
            "last_seq": self.last_seq,
            "last_hash": self.last_hash,
        }


@dataclass(frozen=True)
class CancelRequestResult:
    """Outcome of requesting cancellation on a locked or running synth run."""

    run_id: str
    cancel_file: Path
    signaled: bool
    target_pid: Optional[int]
    reason: str
    stale_or_mismatch: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "run_id": self.run_id,
            "signaled": self.signaled,
            "target_pid": self.target_pid,
            "reason": self.reason,
            "stale_or_mismatch": self.stale_or_mismatch,
        }


@dataclass(frozen=True)
class PublishedRecord:
    """Result of publishing a new tracked research or spec record via owner verbs."""

    id6: str
    record_type: str  # "research" | "spec"
    path: Path
    rel_path: str
    set_id: str
    order: int
    date_str: str
    kind: Optional[str]
    run_role: str
    revision: int
    body_sha256: str
    deferred_body: bool
    companion_dir: Optional[Path] = None
    revision_path: Optional[Path] = None
    live_body_path: Optional[Path] = None
    participant: Optional[str] = None
    ace: Optional[str] = None
    model: Optional[str] = None
    reused_from: Optional[str] = None
    supersedes: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id6": self.id6,
            "record_type": self.record_type,
            "path": self.rel_path,
            "set_id": self.set_id,
            "order": self.order,
            "date": self.date_str,
            "kind": self.kind,
            "run_role": self.run_role,
            "revision": self.revision,
            "body_sha256": self.body_sha256,
            "deferred_body": self.deferred_body,
            "participant": self.participant,
            "ace": self.ace,
            "model": self.model,
            "reused_from": self.reused_from,
            "supersedes": self.supersedes,
        }


@dataclass(frozen=True)
class RevisionRecord:
    """Result of updating an existing synth record to a new revision."""

    id6: str
    record_type: str
    path: Path
    rel_path: str
    revision: int
    body_sha256: str
    revision_path: Path
    deferred_body: bool
    live_body_path: Optional[Path] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id6": self.id6,
            "record_type": self.record_type,
            "path": self.rel_path,
            "revision": self.revision,
            "body_sha256": self.body_sha256,
            "deferred_body": self.deferred_body,
        }


# ==================================================================================================
# Pure helpers: atomic I/O, hashing, timestamps, and redaction
# ==================================================================================================


def is_terminal_state(state: str) -> bool:
    """Return True when state belongs to the closed terminal run-state partition."""
    return state in TERMINAL_RUN_STATES


def utc_now_iso() -> str:
    """Return current UTC timestamp in RFC 3339 seconds precision."""
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def atomic_write_bytes(path: Path, data: bytes) -> None:
    """Write bytes atomically via tempfile.mkstemp, flush, os.fsync, and os.replace."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(target.parent), prefix=f".{target.name}.", suffix=".tmp"
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, target)
    except Exception:
        with contextlib.suppress(OSError):
            tmp_path.unlink()
        raise


def atomic_write_text(path: Path, text: str) -> None:
    """Write UTF-8 text atomically."""
    atomic_write_bytes(path, text.encode("utf-8"))


def atomic_write_json(path: Path, obj: Any) -> None:
    """Write canonical indented JSON atomically."""
    atomic_write_text(path, json.dumps(obj, indent=2, sort_keys=True) + "\n")


def repo_relative_posix(path: Path, repo_root: Path) -> str:
    """Convert a path inside repo_root to a repo-relative POSIX string, never leaking abs paths."""
    p = Path(path)
    root = Path(repo_root).resolve()
    try:
        return p.resolve().relative_to(root).as_posix()
    except (ValueError, OSError):
        pass
    try:
        return p.relative_to(Path(repo_root)).as_posix()
    except ValueError:
        pass
    return _artifact_core.repo_relative_posix(p)


def _looks_like_absolute_path(value: str) -> bool:
    if not value:
        return False
    if value.startswith("/") or value.startswith("file://"):
        return True
    if _WINDOWS_ABS_RE.match(value):
        return True
    return False


def _is_path_like_provenance_detail(val: Any) -> bool:
    s = str(val)
    s_low = s.lower()
    return "/" in s or "\\" in s or "~" in s or "home" in s_low or "user" in s_low


def _redact_public_context_in_place(
    cleaned: Dict[str, Any],
    raw: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Apply project_context.redact_public_context rules in-place on a freshly built dict."""
    if "target_repo" in cleaned:
        cleaned["target_repo"] = "<REDACTED_LOCAL_PATH>"
    if "effective_aw_home" in cleaned:
        cleaned["effective_aw_home"] = "<REDACTED_LOCAL_PATH>"

    logical_roots = cleaned.get("logical_roots")
    if isinstance(logical_roots, dict):
        for k in logical_roots:
            logical_roots[k] = "<REDACTED_LOCAL_PATH>"

    physical_classes = cleaned.get("physical_classes")
    if isinstance(physical_classes, dict):
        for k in physical_classes:
            physical_classes[k] = "<REDACTED_LOCAL_PATH>"

    permitted = cleaned.get("permitted_commit_destinations")
    if isinstance(permitted, dict):
        raw_permitted = (
            raw.get("permitted_commit_destinations")
            if isinstance(raw, Mapping)
            else None
        )
        raw_permitted_by_str: Optional[Dict[str, Any]] = None
        if isinstance(raw_permitted, Mapping):
            raw_permitted_by_str = {str(rk): rv for rk, rv in raw_permitted.items()}
        for k, v in permitted.items():
            raw_v = (
                raw_permitted_by_str.get(k)
                if raw_permitted_by_str is not None
                else None
            )
            if v or raw_v:
                permitted[k] = "<REDACTED_LOCAL_PATH>"

    provenance = cleaned.get("provenance")
    if isinstance(provenance, dict):
        raw_prov = raw.get("provenance") if isinstance(raw, Mapping) else None
        raw_prov_by_str: Optional[Dict[str, Any]] = None
        if isinstance(raw_prov, Mapping):
            raw_prov_by_str = {str(rk): rv for rk, rv in raw_prov.items()}
        for field_name, prov in provenance.items():
            if isinstance(prov, dict) and "detail" in prov:
                raw_entry = (
                    raw_prov_by_str.get(field_name)
                    if raw_prov_by_str is not None
                    else None
                )
                raw_detail_path_like = False
                if isinstance(raw_entry, Mapping):
                    for pk, pval in raw_entry.items():
                        if str(pk) == "detail" and _is_path_like_provenance_detail(
                            pval
                        ):
                            raw_detail_path_like = True
                            break
                if raw_detail_path_like or _is_path_like_provenance_detail(
                    prov["detail"]
                ):
                    prov["detail"] = "<REDACTED_LOCAL_PATH>"

    return cleaned


def _sanitize_value(
    value: Any,
    *,
    repo_root: Optional[Path] = None,
    strip_private_keys: bool = True,
    _repo_root_resolved: Optional[Path] = None,
) -> Any:
    """Recursively strip private run-only keys and redact machine-local absolute paths."""
    resolved_root = _repo_root_resolved
    if resolved_root is None and repo_root is not None:
        try:
            resolved_root = Path(repo_root).resolve()
        except OSError:
            resolved_root = None
    if isinstance(value, Mapping):
        cleaned: Dict[str, Any] = {}
        for k, v in value.items():
            ks = str(k)
            if strip_private_keys and ks in _PRIVATE_COMPANION_KEYS:
                continue
            cleaned[ks] = _sanitize_value(
                v,
                repo_root=repo_root,
                strip_private_keys=strip_private_keys,
                _repo_root_resolved=resolved_root,
            )
        return _redact_public_context_in_place(cleaned, raw=value)
    if isinstance(value, list):
        return [
            _sanitize_value(
                item,
                repo_root=repo_root,
                strip_private_keys=strip_private_keys,
                _repo_root_resolved=resolved_root,
            )
            for item in value
        ]
    if isinstance(value, tuple):
        return [
            _sanitize_value(
                item,
                repo_root=repo_root,
                strip_private_keys=strip_private_keys,
                _repo_root_resolved=resolved_root,
            )
            for item in value
        ]
    if isinstance(value, Path):
        if repo_root is not None:
            if resolved_root is None:
                return "<REDACTED_LOCAL_PATH>"
            try:
                return value.resolve().relative_to(resolved_root).as_posix()
            except (ValueError, OSError):
                return "<REDACTED_LOCAL_PATH>"
        return "<REDACTED_LOCAL_PATH>" if value.is_absolute() else value.as_posix()
    if isinstance(value, str):
        if _looks_like_absolute_path(value):
            if repo_root is not None and not value.startswith("file://"):
                if resolved_root is None:
                    return "<REDACTED_LOCAL_PATH>"
                try:
                    return Path(value).resolve().relative_to(resolved_root).as_posix()
                except (ValueError, OSError):
                    return "<REDACTED_LOCAL_PATH>"
            return "<REDACTED_LOCAL_PATH>"
        if _HOME_PATH_RE.search(value):
            return _HOME_PATH_RE.sub(
                lambda m: m.group(0).replace(m.group(1), "<REDACTED_LOCAL_PATH>"),
                value,
            )
        return value
    return value


def redact_run_view(
    payload: Mapping[str, Any],
    *,
    repo_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Pass a machine-readable synth run view through project_context.redact_public_context
    rules and strip session IDs, usernames, hostnames, and machine-local absolute paths (R-81a, R-88)."""
    repo_root_resolved = Path(repo_root).resolve() if repo_root is not None else None
    result = _sanitize_value(
        payload,
        repo_root=repo_root,
        strip_private_keys=True,
        _repo_root_resolved=repo_root_resolved,
    )
    assert isinstance(result, dict)
    return result


# ==================================================================================================
# 1. Run directory creation & state.json queue management (E-01.1, R-81a, AC-100)
# ==================================================================================================


def create_run_dir(
    repo_root: Path,
    *,
    set_id: str,
    kind: str,
    run_id: Optional[str] = None,
    state: str = "prepared",
    request_id: Optional[str] = None,
    request_digest: Optional[str] = None,
    extra: Optional[Mapping[str, Any]] = None,
) -> Tuple[str, Path]:
    """Create a synth run directory exclusively via runner_shared.mint_run_dir and write state.json."""
    if state not in ALL_RUN_STATES:
        raise SynthStateError(
            "invalid-run-state",
            f"invalid synth run state {state!r}; expected one of {sorted(ALL_RUN_STATES)}",
        )
    if kind not in ("spec", "research"):
        raise SynthStateError(
            "invalid-config",
            f"synth run kind must be 'spec' or 'research', got {kind!r}",
        )
    minted_id, run_dir = _runner_shared.mint_run_dir(repo_root, run_id=run_id)
    now = utc_now_iso()
    payload: Dict[str, Any] = {
        "schema_version": SYNTH_SCHEMA_VERSION,
        "run_id": minted_id,
        "driver": {"id": DRIVER_ID},
        "kind": kind,
        "setid": set_id,
        "state": state,
        "created_at": now,
        "updated_at": now,
        "queue": [],
    }
    if request_id is not None:
        payload["request_id"] = request_id
    if request_digest is not None:
        payload["request_digest"] = request_digest
    if extra:
        for k, v in extra.items():
            if k not in ("driver", "queue", "run_id"):
                payload[k] = copy.deepcopy(v)
    write_run_state(run_dir, payload)
    return minted_id, run_dir


def write_run_state(run_dir: Path, state_doc: Mapping[str, Any]) -> Dict[str, Any]:
    """Atomically persist state.json conforming to runner_shared.load_state."""
    doc = copy.deepcopy(dict(state_doc))
    if "driver" not in doc or not isinstance(doc["driver"], dict):
        doc["driver"] = {"id": DRIVER_ID}
    else:
        doc["driver"].setdefault("id", DRIVER_ID)
    if "queue" not in doc or not isinstance(doc["queue"], list):
        raise SynthStateError(
            "invalid-run-state", "state.json must contain a list 'queue'"
        )
    doc["updated_at"] = utc_now_iso()
    atomic_write_json(Path(run_dir) / STATE_FILENAME, doc)
    return doc


def load_run_state(run_dir: Path) -> Dict[str, Any]:
    """Load state.json through runner_shared.load_state."""
    try:
        return _runner_shared.load_state(Path(run_dir))
    except Exception as exc:
        raise SynthStateError(
            "corrupt-run-state",
            f"failed to load state.json in {run_dir}: {exc}",
        ) from exc


def make_dispatch_queue_entry(
    *,
    position: int,
    dispatch_id: str,
    stage: str,
    participant: str,
    status: str = "queued",
    id6: Optional[str] = None,
    setid: Optional[str] = None,
    attempt: int = 1,
    extra: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Build one state.json queue entry with action='dispatch' compatible with run_viewer (R-81a)."""
    entry: Dict[str, Any] = {
        "position": int(position),
        "dispatch_id": str(dispatch_id),
        "action": "dispatch",
        "stage": str(stage),
        "participant": str(participant),
        "status": str(status),
        "id6": id6,
        "attempt": int(attempt),
    }
    if setid is not None:
        entry["setid"] = str(setid)
    if extra:
        for k, v in extra.items():
            if k not in ("action",):
                entry[k] = copy.deepcopy(v)
    return entry


def upsert_dispatch_queue_item(
    run_dir: Path,
    entry: Mapping[str, Any],
    *,
    run_state: Optional[str] = None,
) -> Dict[str, Any]:
    """Insert or update a dispatch entry in state.json's queue list atomically."""
    state_doc = load_run_state(run_dir)
    queue: List[Dict[str, Any]] = list(state_doc.get("queue") or [])
    new_item = copy.deepcopy(dict(entry))
    new_item["action"] = "dispatch"
    if "setid" not in new_item and state_doc.get("setid"):
        new_item["setid"] = state_doc["setid"]

    did = new_item.get("dispatch_id")
    pos = new_item.get("position")
    replaced = False
    for i, existing in enumerate(queue):
        if did is not None and existing.get("dispatch_id") == did:
            queue[i] = new_item
            replaced = True
            break
        if did is None and pos is not None and existing.get("position") == pos:
            queue[i] = new_item
            replaced = True
            break
    if not replaced:
        if "position" not in new_item or new_item["position"] is None:
            new_item["position"] = len(queue) + 1
        queue.append(new_item)

    state_doc["queue"] = queue
    if run_state is not None:
        if run_state not in ALL_RUN_STATES:
            raise SynthStateError(
                "invalid-run-state", f"invalid synth run state {run_state!r}"
            )
        state_doc["state"] = run_state
    return write_run_state(run_dir, state_doc)


def update_run_state_status(
    run_dir: Path,
    new_state: str,
    *,
    reason: Optional[str] = None,
    extra: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Update top-level run state in state.json atomically."""
    if new_state not in ALL_RUN_STATES:
        raise SynthStateError(
            "invalid-run-state",
            f"invalid synth run state {new_state!r}; expected one of {sorted(ALL_RUN_STATES)}",
        )
    state_doc = load_run_state(run_dir)
    state_doc["state"] = new_state
    if reason is not None:
        state_doc["reason"] = reason
    if extra:
        for k, v in extra.items():
            if k not in ("driver", "queue", "run_id"):
                state_doc[k] = copy.deepcopy(v)
    return write_run_state(run_dir, state_doc)


# ==================================================================================================
# 2. Hash-chained event log (events.jsonl), replay, and atomic companion mirror (E-01.2)
# ==================================================================================================


def _canonical_json_line(record: Mapping[str, Any]) -> str:
    return json.dumps(record, sort_keys=True, separators=(",", ":"))


def _resolve_companion_from_run_dir(
    run_dir: Path, repo_root: Optional[Path] = None
) -> Optional[Path]:
    """Locate <C> from run.json or state.json if already bound to a brief record."""
    for fname in (RUN_FILENAME, STATE_FILENAME):
        p = Path(run_dir) / fname
        if not p.is_file():
            continue
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(doc, dict):
            continue
        brief_path = doc.get("brief_path")
        if not brief_path and isinstance(doc.get("brief"), dict):
            brief_path = doc["brief"].get("path")
        if isinstance(brief_path, str) and brief_path.strip():
            bp = Path(brief_path)
            if not bp.is_absolute() and repo_root is not None:
                bp = Path(repo_root) / bp
            comp = _research_contract.companion_dir_for(bp)
            if comp.is_dir():
                return comp
    return None


def verify_event_log(
    events_path: Path,
) -> Tuple[bool, List[Dict[str, Any]], Optional[str]]:
    """Verify 1-based monotonic seq and SHA-256 prev_hash chain in events.jsonl.

    Reuses run_ledger_store.compute_record_hash and GENESIS_HASH.
    Returns (valid, records, error_message).
    """
    path = Path(events_path)
    if not path.exists():
        return True, [], None
    try:
        raw_lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        return False, [], f"cannot read event log {path.name}: {exc}"

    records: List[Dict[str, Any]] = []
    expected_seq = 1
    expected_prev = _run_ledger_store.GENESIS_HASH

    for line_no, raw_line in enumerate(raw_lines, start=1):
        if not raw_line.strip():
            return False, [], f"blank/corrupt line at line {line_no} in {path.name}"
        try:
            rec = json.loads(raw_line)
        except ValueError as exc:
            return (
                False,
                [],
                f"corrupt JSON at line {line_no} in {path.name}: {exc}",
            )
        if not isinstance(rec, dict):
            return (
                False,
                [],
                f"non-object JSON record at line {line_no} in {path.name}",
            )
        seq = rec.get("seq")
        if isinstance(seq, bool) or not isinstance(seq, int) or seq != expected_seq:
            return (
                False,
                [],
                f"sequence gap at line {line_no}: expected seq {expected_seq}, got {seq!r}",
            )
        prev_hash = rec.get("prev_hash")
        if not isinstance(prev_hash, str) or prev_hash != expected_prev:
            return (
                False,
                [],
                f"broken hash chain at seq {seq}: expected prev_hash {expected_prev!r}, "
                f"got {prev_hash!r}",
            )
        if not isinstance(rec.get("event"), str) or not rec["event"].strip():
            return False, [], f"missing event name at seq {seq}"
        expected_prev = _run_ledger_store.compute_record_hash(rec)
        expected_seq += 1
        records.append(rec)

    return True, records, None


def mirror_events_to_companion(run_dir: Path, companion_dir: Path) -> Optional[Path]:
    """Atomically mirror <run_dir>/events.jsonl to <companion_dir>/events.jsonl."""
    src = Path(run_dir) / EVENTS_FILENAME
    if not src.is_file():
        return None
    dst = Path(companion_dir) / EVENTS_FILENAME
    atomic_write_bytes(dst, src.read_bytes())
    return dst


def append_event(
    run_dir: Path,
    event_type: str,
    data: Optional[Mapping[str, Any]] = None,
    *,
    run_id: Optional[str] = None,
    companion_dir: Optional[Path] = None,
    repo_root: Optional[Path] = None,
    at: Optional[str] = None,
) -> Dict[str, Any]:
    """Append one hash-chained canonical JSON event to <run_dir>/events.jsonl and mirror to <C>."""
    if not isinstance(event_type, str) or not event_type.strip():
        raise SynthStateError("invalid-event", "event_type must be a non-empty string")
    rdir = Path(run_dir)
    events_path = rdir / EVENTS_FILENAME
    valid, existing, err = verify_event_log(events_path)
    if not valid:
        if (rdir / STATE_FILENAME).is_file():
            with contextlib.suppress(SynthStateError):
                update_run_state_status(rdir, "failed", reason=err)
        raise SynthStateError(
            "corrupt-event-log",
            f"cannot append to corrupt event log: {err}",
        )

    if existing:
        next_seq = len(existing) + 1
        prev_hash = _run_ledger_store.compute_record_hash(existing[-1])
    else:
        next_seq = 1
        prev_hash = _run_ledger_store.GENESIS_HASH

    eff_run_id = run_id or rdir.name
    sanitized_data = _sanitize_value(
        dict(data or {}), repo_root=repo_root, strip_private_keys=True
    )
    record: Dict[str, Any] = {
        "seq": next_seq,
        "prev_hash": prev_hash,
        "at": at or utc_now_iso(),
        "run_id": eff_run_id,
        "event": event_type.strip(),
        "data": sanitized_data,
    }
    line = _canonical_json_line(record) + "\n"
    events_path.parent.mkdir(parents=True, exist_ok=True)
    with open(events_path, "a", encoding="utf-8") as fh:
        fh.write(line)
        fh.flush()
        os.fsync(fh.fileno())

    eff_companion = companion_dir or _resolve_companion_from_run_dir(
        rdir, repo_root=repo_root
    )
    if eff_companion is not None:
        mirror_events_to_companion(rdir, eff_companion)

    return record


def replay_run_state(
    run_dir: Path,
    *,
    events_path: Optional[Path] = None,
    fail_closed_state: bool = True,
) -> ReplayedRunState:
    """Deterministically reconstruct run state from events.jsonl.

    Fails closed with state='failed' (and updates state.json when present) on any chain break,
    sequence gap, or corrupt JSON line.
    """
    rdir = Path(run_dir)
    epath = Path(events_path) if events_path is not None else (rdir / EVENTS_FILENAME)
    valid, records, err = verify_event_log(epath)
    run_id = rdir.name

    if not valid:
        if fail_closed_state and (rdir / STATE_FILENAME).is_file():
            with contextlib.suppress(SynthStateError):
                update_run_state_status(rdir, "failed", reason=err)
        return ReplayedRunState(
            run_id=run_id,
            state="failed",
            valid=False,
            error=err,
        )

    state = "prepared"
    waiting_reason: Optional[str] = None
    set_id: Optional[str] = None
    kind: Optional[str] = None
    brief_id6: Optional[str] = None
    brief_path: Optional[str] = None
    working_doc_id6: Optional[str] = None
    working_doc_type: Optional[str] = None
    matrix_id6: Optional[str] = None
    superseded_by: Optional[str] = None
    cancel_reason: Optional[str] = None
    pub_records: Dict[str, Dict[str, Any]] = {}
    dispatches: Dict[str, Dict[str, Any]] = {}
    decisions: List[Dict[str, Any]] = []
    leaks: List[Dict[str, Any]] = []
    last_hash = _run_ledger_store.GENESIS_HASH

    for rec in records:
        last_hash = _run_ledger_store.compute_record_hash(rec)
        if isinstance(rec.get("run_id"), str) and rec["run_id"]:
            run_id = rec["run_id"]
        ev = rec["event"]
        d = rec.get("data") if isinstance(rec.get("data"), dict) else {}

        if ev in ("run-created", "run-frozen"):
            if isinstance(d.get("set_id"), str):
                set_id = d["set_id"]
            if isinstance(d.get("kind"), str):
                kind = d["kind"]
            if isinstance(d.get("state"), str) and d["state"] in ALL_RUN_STATES:
                state = d["state"]
            if isinstance(d.get("brief_id6"), str):
                brief_id6 = d["brief_id6"]
            if isinstance(d.get("brief_path"), str):
                brief_path = d["brief_path"]
        elif ev == "state-changed":
            new_st = d.get("to") or d.get("state")
            if isinstance(new_st, str) and new_st in ALL_RUN_STATES:
                state = new_st
            if state == "waiting-for-human":
                waiting_reason = d.get("reason")
            else:
                waiting_reason = None
        elif ev == "record-published":
            rid = d.get("id6")
            if isinstance(rid, str) and rid:
                rec_entry = {
                    "id6": rid,
                    "record_type": d.get("record_type"),
                    "kind": d.get("kind"),
                    "run_role": d.get("run_role"),
                    "path": d.get("path"),
                    "order": d.get("order"),
                    "revision": int(d.get("revision", 0)),
                    "body_sha256": d.get("body_sha256"),
                    "revision_sha256s": {
                        f"r{int(d.get('revision', 0)):02d}": d.get("body_sha256")
                    },
                    "deferred_body": bool(d.get("deferred_body", False)),
                    "participant": d.get("participant"),
                    "ace": d.get("ace"),
                    "model": d.get("model"),
                    "identity_class": d.get("identity_class"),
                    "isolation": d.get("isolation"),
                    "assurance": d.get("assurance"),
                    "reused_from": d.get("reused_from"),
                    "supersedes": d.get("supersedes"),
                    "status": d.get("status"),
                }
                pub_records[rid] = rec_entry
                if d.get("run_role") == "brief":
                    brief_id6 = rid
                    if isinstance(d.get("path"), str):
                        brief_path = d["path"]
                elif d.get("run_role") == "reconciliation":
                    matrix_id6 = rid
                elif d.get("record_type") == "spec" or (
                    d.get("kind") == "findings" and d.get("run_role") == "final"
                ):
                    working_doc_id6 = rid
                    working_doc_type = str(d.get("record_type") or "research")
        elif ev == "record-revised":
            rid = d.get("id6")
            if isinstance(rid, str) and rid in pub_records:
                rev = int(d.get("revision", pub_records[rid]["revision"] + 1))
                pub_records[rid]["revision"] = rev
                pub_records[rid]["body_sha256"] = d.get("body_sha256")
                pub_records[rid].setdefault("revision_sha256s", {})[f"r{rev:02d}"] = (
                    d.get("body_sha256")
                )
        elif ev in (
            "dispatch-planned",
            "dispatch-launched",
            "dispatch-finished",
            "dispatch-recovered",
            "dispatch-abandoned",
        ):
            did = d.get("dispatch_id")
            if isinstance(did, str) and did:
                cur = dispatches.setdefault(did, {"dispatch_id": did})
                cur.update(d)
        elif ev == "leak-detected":
            state = "waiting-for-human"
            waiting_reason = "leak-detected"
            leaks.append(dict(d))
        elif ev == "human-decision":
            decisions.append(dict(d))
        elif ev == "run-superseded":
            state = "superseded"
            waiting_reason = None
            superseded_by = d.get("superseded_by")
        elif ev == "run-cancelled":
            state = "cancelled"
            waiting_reason = None
            cancel_reason = d.get("reason")
        elif ev == "run-finalized":
            fin_st = d.get("state")
            if fin_st in ("finalized-clean", "finalized-with-limitations"):
                state = fin_st
                waiting_reason = None

    return ReplayedRunState(
        run_id=run_id,
        state=state,
        valid=True,
        error=None,
        waiting_reason=waiting_reason,
        set_id=set_id,
        kind=kind,
        brief_id6=brief_id6,
        brief_path=brief_path,
        working_doc_id6=working_doc_id6,
        working_doc_type=working_doc_type,
        matrix_id6=matrix_id6,
        superseded_by=superseded_by,
        cancel_reason=cancel_reason,
        records=pub_records,
        dispatches=dispatches,
        decisions=decisions,
        leaks=leaks,
        event_count=len(records),
        last_seq=len(records),
        last_hash=last_hash,
    )


# ==================================================================================================
# 3. Per-run non-blocking lock, lock.json sidecar, and cross-terminal cancel (E-01.3, R-85, AC-47)
# ==================================================================================================


class RunLockHandle:
    """Exclusive per-run lock backed by non-blocking platform_lock.acquire + lock.json sidecar."""

    def __init__(
        self,
        run_dir: Path,
        lock_handle: _platform_lock.LockHandle,
        sidecar_path: Path,
        metadata: Dict[str, Any],
    ) -> None:
        self.run_dir = Path(run_dir)
        self._lock_handle = lock_handle
        self.sidecar_path = sidecar_path
        self.metadata = dict(metadata)
        self._released = False

    def release(self) -> None:
        if self._released:
            return
        self._released = True
        with contextlib.suppress(OSError):
            self.sidecar_path.unlink()
        self._lock_handle.release()

    def __enter__(self) -> "RunLockHandle":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.release()


def read_run_lock_info(run_dir: Path) -> Optional[Dict[str, Any]]:
    """Read <run_dir>/lock.json sidecar safely without acquiring the lock."""
    sidecar = Path(run_dir) / LOCK_SIDECAR_FILENAME
    if not sidecar.is_file():
        return None
    try:
        data = json.loads(sidecar.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def is_run_locked(run_dir: Path) -> bool:
    """Non-mutating probe for whether another process holds <run_dir>/synth.lock."""
    lock_path = Path(run_dir) / LOCK_FILENAME
    free = _platform_lock.probe_free(lock_path)
    if free is False:
        return True
    if free is True:
        return False
    # Undetermined on unsupported platform: check sidecar PID liveness conservatively
    info = read_run_lock_info(run_dir)
    if info and isinstance(info.get("pid"), int):
        alive = _platform_lock.pid_alive(info["pid"])
        return bool(alive)
    return False


def acquire_run_lock(
    run_dir: Path,
    *,
    holder_info: Optional[Mapping[str, Any]] = None,
) -> RunLockHandle:
    """Acquire the exclusive per-run lock strictly non-blocking (never blocking=True).

    Translates platform_lock.LockBusy into exit 2 SynthStateError('run-locked').
    Writes a readable <run_dir>/lock.json sidecar with PID, host, and _process_start_token.
    """
    rdir = Path(run_dir)
    lock_path = rdir / LOCK_FILENAME
    sidecar_path = rdir / LOCK_SIDECAR_FILENAME
    try:
        handle = _platform_lock.acquire(lock_path)
    except _platform_lock.LockBusy as exc:
        existing_info = read_run_lock_info(rdir) or {}
        detail: Dict[str, Any] = {"run_id": rdir.name}
        if existing_info.get("pid") is not None:
            detail["holder_pid"] = existing_info["pid"]
        raise SynthStateError(
            "run-locked",
            f"synth run {rdir.name} is locked by another process",
            exit_code=2,
            detail=detail,
        ) from exc

    pid = os.getpid()
    start_token = _worktree_lease._process_start_token(pid)
    meta: Dict[str, Any] = {
        "synth_schema": SYNTH_SCHEMA_VERSION,
        "run_id": rdir.name,
        "pid": pid,
        "host": socket.gethostname(),
        "start_token": start_token,
        "acquired_at": utc_now_iso(),
    }
    if holder_info:
        for k, v in holder_info.items():
            if k not in ("pid", "start_token", "run_id"):
                meta[k] = v
    try:
        atomic_write_json(sidecar_path, meta)
    except Exception:
        handle.release()
        raise

    return RunLockHandle(rdir, handle, sidecar_path, meta)


def read_cancel_request(run_dir: Path) -> Optional[Dict[str, Any]]:
    """Read <run_dir>/cancel-requested.json if present (used by live holder polling)."""
    p = Path(run_dir) / CANCEL_REQUEST_FILENAME
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def request_cancel_locked_run(
    run_dir: Path,
    *,
    reason: str = "",
    signal_fn: Optional[Callable[[int, int], None]] = None,
    start_token_fn: Optional[Callable[[int], Optional[str]]] = None,
) -> CancelRequestResult:
    """Request cancellation of a locked run without waiting on its per-run lock (R-85, AC-47b).

    Atomically writes <run_dir>/cancel-requested.json and sends SIGTERM to the PID recorded
    in <run_dir>/lock.json ONLY when the live process start token matches the recorded token.
    """
    rdir = Path(run_dir)
    cancel_path = rdir / CANCEL_REQUEST_FILENAME
    payload: Dict[str, Any] = {
        "synth_schema": SYNTH_SCHEMA_VERSION,
        "run_id": rdir.name,
        "requested_at": utc_now_iso(),
        "reason": str(reason),
        "requester_pid": os.getpid(),
    }
    atomic_write_json(cancel_path, payload)

    lock_info = read_run_lock_info(rdir)
    if not lock_info:
        return CancelRequestResult(
            run_id=rdir.name,
            cancel_file=cancel_path,
            signaled=False,
            target_pid=None,
            reason=str(reason),
            stale_or_mismatch=False,
        )

    raw_pid = lock_info.get("pid")
    recorded_token = lock_info.get("start_token")
    if isinstance(raw_pid, bool) or not isinstance(raw_pid, int) or raw_pid <= 0:
        return CancelRequestResult(
            run_id=rdir.name,
            cancel_file=cancel_path,
            signaled=False,
            target_pid=None,
            reason=str(reason),
            stale_or_mismatch=True,
        )

    token_probe = start_token_fn or _worktree_lease._process_start_token
    current_token = token_probe(raw_pid)
    if (
        recorded_token is None
        or current_token is None
        or str(current_token) != str(recorded_token)
    ):
        return CancelRequestResult(
            run_id=rdir.name,
            cancel_file=cancel_path,
            signaled=False,
            target_pid=raw_pid,
            reason=str(reason),
            stale_or_mismatch=True,
        )

    killer = signal_fn or os.kill
    signaled = False
    try:
        killer(raw_pid, signal.SIGTERM)
        signaled = True
    except (ProcessLookupError, PermissionError, OSError):
        signaled = False

    return CancelRequestResult(
        run_id=rdir.name,
        cancel_file=cancel_path,
        signaled=signaled,
        target_pid=raw_pid,
        reason=str(reason),
        stale_or_mismatch=not signaled,
    )


# ==================================================================================================
# 4. Synth run discovery and <run> / <doc-id6> selector resolution (E-01.4, Section 3.3)
# ==================================================================================================


def _load_synth_run_entry(run_dir: Path) -> Optional[SynthRunEntry]:
    state_file = run_dir / STATE_FILENAME
    if not state_file.is_file():
        return None
    try:
        state_doc = json.loads(state_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(state_doc, dict):
        return None
    driver = state_doc.get("driver")
    if not isinstance(driver, dict) or driver.get("id") != DRIVER_ID:
        return None

    run_doc: Dict[str, Any] = {}
    run_file = run_dir / RUN_FILENAME
    if run_file.is_file():
        with contextlib.suppress(OSError, ValueError):
            parsed_run = json.loads(run_file.read_text(encoding="utf-8"))
            if isinstance(parsed_run, dict):
                run_doc = parsed_run

    run_id = str(state_doc.get("run_id") or run_dir.name)
    state = str(state_doc.get("state") or run_doc.get("state") or "prepared")
    set_id = str(state_doc.get("setid") or run_doc.get("set_id") or "")
    kind = str(state_doc.get("kind") or run_doc.get("kind") or "spec")
    created_at = str(state_doc.get("created_at") or run_doc.get("created_at") or "")
    updated_at = str(state_doc.get("updated_at") or created_at)
    brief_id6 = state_doc.get("brief_id6")
    brief_path = state_doc.get("brief_path")
    if isinstance(run_doc.get("brief"), dict):
        brief_id6 = brief_id6 or run_doc["brief"].get("id6")
        brief_path = brief_path or run_doc["brief"].get("path")
    request_id = state_doc.get("request_id") or run_doc.get("request_id")
    request_digest = state_doc.get("request_digest") or run_doc.get("request_digest")

    return SynthRunEntry(
        run_id=run_id,
        run_dir=run_dir,
        state=state,
        set_id=set_id,
        kind=kind,
        created_at=created_at,
        updated_at=updated_at,
        brief_id6=str(brief_id6) if isinstance(brief_id6, str) and brief_id6 else None,
        brief_path=(
            str(brief_path) if isinstance(brief_path, str) and brief_path else None
        ),
        request_id=(
            str(request_id) if isinstance(request_id, str) and request_id else None
        ),
        request_digest=(
            str(request_digest)
            if isinstance(request_digest, str) and request_digest
            else None
        ),
    )


def list_synth_runs(repo_root: Path) -> List[SynthRunEntry]:
    """Discover all synth runs (driver.id == 'synth' only), sorted most-recently-started first."""
    seen: Dict[Path, SynthRunEntry] = {}
    candidate_dirs: List[Path] = []
    with contextlib.suppress(Exception):
        candidate_dirs.extend(_run_viewer.discover_run_dirs(Path(repo_root)))
    sroot = _runner_shared.state_root(repo_root)
    if sroot.is_dir():
        for child in sorted(sroot.iterdir()):
            if child.is_dir() and child.name.startswith("run-"):
                candidate_dirs.append(child)

    for rdir in candidate_dirs:
        resolved = rdir.resolve()
        if resolved in seen:
            continue
        entry = _load_synth_run_entry(rdir)
        if entry is not None:
            seen[resolved] = entry

    entries = list(seen.values())
    entries.sort(key=lambda e: (e.created_at, e.run_id), reverse=True)
    return entries


def resolve_run_selector(
    repo_root: Path,
    selector: str,
    *,
    mutating: bool = False,
) -> SynthRunEntry:
    """Resolve <run> over synth runs following spec 37jip-mej96 Section 3.3 precedence.

    1. Exact run ID.
    2. Unique prefix of a run ID (>= 12 chars).
    3. Literal 'last' (most recently started synth run).
    4. Setid disambiguation:
       - mutating=True: requires exactly one non-terminal match;
       - mutating=False: sole match, else sole non-terminal match, else most recent terminal match.
    """
    raw = (selector or "").strip()
    if not raw:
        raise SynthStateError("run-not-found", "empty run selector", exit_code=2)

    runs = list_synth_runs(repo_root)

    # 1. Exact run_id match
    for entry in runs:
        if entry.run_id == raw:
            return entry

    # 2. Unique prefix of >= 12 characters
    if len(raw) >= MIN_RUN_PREFIX_LENGTH:
        prefix_matches = [e for e in runs if e.run_id.startswith(raw)]
        if len(prefix_matches) == 1:
            return prefix_matches[0]
        if len(prefix_matches) > 1:
            names = [e.run_id for e in prefix_matches]
            raise SynthStateError(
                "run-ambiguous",
                f"run prefix {raw!r} matches multiple synth runs: {', '.join(names)}",
                exit_code=2,
                detail={"matches": names},
            )

    # 3. Literal 'last'
    if raw == "last":
        if not runs:
            raise SynthStateError(
                "run-not-found", "no synth runs found for selector 'last'", exit_code=2
            )
        return runs[0]

    # 4. Setid match
    set_matches = [e for e in runs if e.set_id == raw]
    if not set_matches:
        raise SynthStateError(
            "run-not-found",
            f"no synth run matched selector {raw!r}",
            exit_code=2,
        )

    non_terminal = [e for e in set_matches if not e.is_terminal]
    if mutating:
        if len(non_terminal) == 1:
            return non_terminal[0]
        names = [f"{e.run_id} ({e.state})" for e in set_matches]
        if len(non_terminal) == 0:
            raise SynthStateError(
                "run-not-active",
                f"setid {raw!r} has no non-terminal synth run (matches: {', '.join(names)})",
                exit_code=2,
                detail={"matches": [e.run_id for e in set_matches]},
            )
        raise SynthStateError(
            "run-ambiguous",
            f"setid {raw!r} matches multiple non-terminal synth runs: {', '.join(names)}",
            exit_code=2,
            detail={"matches": [e.run_id for e in non_terminal]},
        )

    # Read verb disambiguation
    if len(set_matches) == 1:
        return set_matches[0]
    if len(non_terminal) == 1:
        return non_terminal[0]
    if len(non_terminal) > 1:
        names = [f"{e.run_id} ({e.state})" for e in non_terminal]
        raise SynthStateError(
            "run-ambiguous",
            f"setid {raw!r} matches multiple non-terminal synth runs: {', '.join(names)}",
            exit_code=2,
            detail={"matches": [e.run_id for e in non_terminal]},
        )
    # All matches are terminal: pick most recent terminal match (unless tied on exact created_at)
    top_created = set_matches[0].created_at
    tied_top = [e for e in set_matches if e.created_at == top_created]
    if len(tied_top) > 1 and not top_created:
        names = [e.run_id for e in tied_top]
        raise SynthStateError(
            "run-ambiguous",
            f"setid {raw!r} matches multiple terminal synth runs with unknown timestamps: "
            f"{', '.join(names)}",
            exit_code=2,
            detail={"matches": names},
        )
    return set_matches[0]


def resolve_doc_in_run(run_dir: Path, doc_id6: str) -> Dict[str, Any]:
    """Resolve <doc-id6> strictly among records published by run_dir; exit 2 'not-in-run' else."""
    target = (doc_id6 or "").strip()
    if not target:
        raise SynthStateError("not-in-run", "document id6 is required", exit_code=2)

    replayed = replay_run_state(run_dir, fail_closed_state=False)
    if replayed.valid and target in replayed.records:
        return copy.deepcopy(replayed.records[target])

    run_file = Path(run_dir) / RUN_FILENAME
    if run_file.is_file():
        with contextlib.suppress(OSError, ValueError):
            run_doc = json.loads(run_file.read_text(encoding="utf-8"))
            if isinstance(run_doc, dict):
                recs = run_doc.get("records")
                if isinstance(recs, dict) and target in recs:
                    return copy.deepcopy(recs[target])
                brief = run_doc.get("brief")
                if isinstance(brief, dict) and brief.get("id6") == target:
                    return copy.deepcopy(brief)

    raise SynthStateError(
        "not-in-run",
        f"record {target!r} was not published by synth run {Path(run_dir).name}",
        exit_code=2,
        detail={"run_id": Path(run_dir).name, "doc_id6": target},
    )


# ==================================================================================================
# 5. Cross-tree Set date & NN allocation, leak scan, and owner-verb publishing (E-01.5)
# ==================================================================================================


def _iter_set_clustered_matches(
    repo_root: Path, set_id: str
) -> List[Tuple[str, int, Path]]:
    """Scan BOTH research (excluding .data companions) and specs trees for set_id."""
    repo = Path(repo_root)
    matches: List[Tuple[str, int, Path]] = []

    research_root = _research_contract.resolve_research_root(repo)
    if research_root.is_dir():
        for path in sorted(research_root.rglob("*.md")):
            if _research_contract.companion_owner_stem(path, research_root) is not None:
                continue
            m = _artifact_naming.parse_clustered_prefix(path.name)
            if m is None or m.group("set") != set_id:
                continue
            matches.append((m.group("date"), int(m.group("nn")), path))

    specs_root = _record_placement.resolve_type_dir("specs", repo)
    if specs_root.is_dir():
        for path in sorted(specs_root.rglob("*.md")):
            m = _artifact_naming.parse_clustered_prefix(path.name)
            if m is None or m.group("set") != set_id:
                continue
            matches.append((m.group("date"), int(m.group("nn")), path))

    return matches


def resolve_set_date(
    repo_root: Path,
    set_id: str,
    *,
    default_date: Optional[str] = None,
) -> str:
    """Derive the 8-digit YYYYMMDD date prefix for set_id across BOTH research and specs trees."""
    matches = _iter_set_clustered_matches(repo_root, set_id)
    if matches:
        dates = sorted({d for d, _nn, _p in matches})
        return dates[0]
    if default_date is not None:
        compact = default_date.replace("-", "").strip()
        if not re.match(r"^\d{8}$", compact):
            raise SynthStateError(
                "invalid-date",
                f"default_date must be YYYYMMDD or YYYY-MM-DD (got {default_date!r})",
            )
        datetime.date(int(compact[:4]), int(compact[4:6]), int(compact[6:8]))
        return compact
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d")


def set_date_to_iso(date_compact: str) -> str:
    """Convert YYYYMMDD to YYYY-MM-DD."""
    s = date_compact.replace("-", "").strip()
    if not re.match(r"^\d{8}$", s):
        raise SynthStateError(
            "invalid-date", f"expected 8-digit YYYYMMDD date, got {date_compact!r}"
        )
    return f"{s[:4]}-{s[4:6]}-{s[6:8]}"


def allocate_next_nn(
    repo_root: Path,
    set_id: str,
    *,
    kind: Optional[str] = None,
) -> int:
    """Allocate the next 2-digit Set order (NN) across BOTH research and specs trees."""
    matches = _iter_set_clustered_matches(repo_root, set_id)
    if not matches:
        return 0 if kind == "research-prompt" else 1
    highest = max(nn for _d, nn, _p in matches)
    next_nn = highest + 1
    if next_nn > 99:
        raise SynthStateError(
            "nn-exhausted",
            f"Set {set_id!r} already reached NN={highest:02d}; cannot allocate NN={next_nn}",
            exit_code=2,
        )
    return next_nn


def scan_text_for_leaks(
    repo_root: Path,
    text: str,
    location_prefix: str,
) -> List[Any]:
    """Scan Markdown text using leak_sanitizer.scan_text with include_warn=False (R-88)."""
    ruleset = _leak_sanitizer.build_ruleset(Path(repo_root), include_warn=False)
    findings = _leak_sanitizer.scan_text(
        text, location_prefix, ruleset, include_warn=False
    )
    return [f for f in findings if getattr(f, "severity", "fail") == "fail"]


def quarantine_leaked_text(
    run_dir: Path,
    *,
    label: str,
    text: str,
    findings: Sequence[Any],
    companion_dir: Optional[Path] = None,
    repo_root: Optional[Path] = None,
) -> Path:
    """Quarantine leaked text under <run_dir>/quarantine/, record leak-detected, and stop."""
    rdir = Path(run_dir)
    qdir = rdir / "quarantine"
    qdir.mkdir(parents=True, exist_ok=True)
    safe_label = _research_contract.kebab(label) or "output"
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    q_path = qdir / f"{stamp}-{safe_label}.md"
    atomic_write_text(q_path, text)

    finding_summaries = [
        {
            "rule": str(getattr(f, "rule", "leak")),
            "severity": str(getattr(f, "severity", "fail")),
            "location": str(getattr(f, "location", safe_label)),
        }
        for f in findings
    ]
    atomic_write_json(
        qdir / f"{stamp}-{safe_label}.findings.json",
        {
            "synth_schema": SYNTH_SCHEMA_VERSION,
            "label": safe_label,
            "findings": finding_summaries,
        },
    )

    append_event(
        rdir,
        "leak-detected",
        {
            "label": safe_label,
            "quarantine_file": f"quarantine/{q_path.name}",
            "finding_count": len(finding_summaries),
            "rules": sorted({f["rule"] for f in finding_summaries}),
        },
        companion_dir=companion_dir,
        repo_root=repo_root,
    )
    if (rdir / STATE_FILENAME).is_file():
        update_run_state_status(rdir, "waiting-for-human", reason="leak-detected")
    return q_path


def _enforce_d177_facets(
    *,
    kind: str,
    ace: Optional[str],
    model: Optional[str],
    multi_contributor: bool,
) -> Tuple[Optional[str], Optional[str]]:
    """Enforce Decision D177 ACE/model facet rules (37jip-mej96 R-74, AC-42)."""
    if kind == "reconciliation-report" or multi_contributor:
        if ace is not None:
            raise SynthStateError(
                "invalid-facet",
                f"multi-contributor record ({kind}) must use '.reconciliation.' with no ACE facet "
                f"(got ace={ace!r})",
            )
        if model is not None and model != "reconciliation":
            raise SynthStateError(
                "invalid-facet",
                f"multi-contributor record ({kind}) must use model='reconciliation' "
                f"(got model={model!r})",
            )
        return None, "reconciliation"

    if ace is not None:
        if ace not in _research_contract.ACES:
            raise SynthStateError(
                "invalid-facet",
                f"ACE {ace!r} is not in closed list {list(_research_contract.ACES)}",
            )
        if not model:
            raise SynthStateError(
                "invalid-facet",
                "ACE facet requires a model token (D177)",
            )
        return ace, model

    if model is not None:
        return None, model

    return None, None


def _build_synth_actor(
    run_id: str,
    *,
    model: Optional[str] = None,
    variant: Optional[str] = None,
) -> Dict[str, Any]:
    actor: Dict[str, Any] = {"tool": "aw synth", "run_id": run_id}
    if model:
        actor["model"] = model
    if variant:
        actor["variant"] = variant
    return actor


def _capture_call(
    fn: Callable[..., Any], *args: Any, **kwargs: Any
) -> Tuple[Any, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        res = fn(*args, **kwargs)
    return res, out.getvalue(), err.getvalue()


def publish_research_record(
    repo_root: Path,
    run_dir: Path,
    *,
    set_id: str,
    kind: str,
    slug: str,
    summary: str,
    body: str,
    run_role: str,
    run_kind: Optional[str] = None,
    participant: Optional[str] = None,
    ace: Optional[str] = None,
    model: Optional[str] = None,
    multi_contributor: bool = False,
    identity_class: Optional[str] = None,
    isolation: Optional[str] = None,
    assurance: Optional[str] = None,
    assessment_subject: Optional[str] = None,
    reused_from: Optional[str] = None,
    supersedes: Optional[str] = None,
    topic: Optional[Sequence[str]] = None,
    date_str: Optional[str] = None,
    order: Optional[int] = None,
    companion_dir: Optional[Path] = None,
    target_status: Optional[str] = None,
    actor_model: Optional[str] = None,
    actor_variant: Optional[str] = None,
    allow_leaks: bool = False,
    run_id: Optional[str] = None,
) -> PublishedRecord:
    """Publish a research record through owner verbs while holding artifact_allocation_lock.

    Enforces leak scanning (quarantining on fail without creating any tracked record),
    D177 ACE facet rules (R-74), cross-tree NN/Set-date allocation, Section 6.10 MS fields,
    R-97 front-matter-only live matrix/working records, and <C>/revisions/<id6>-r00.md storage.
    """
    repo = Path(repo_root)
    rdir = Path(run_dir)
    eff_run_id = run_id or rdir.name

    eff_ace, eff_model = _enforce_d177_facets(
        kind=kind, ace=ace, model=model, multi_contributor=multi_contributor
    )

    if not allow_leaks:
        leak_findings = scan_text_for_leaks(repo, body, f"publish:{kind}:{slug}")
        if leak_findings:
            q_path = quarantine_leaked_text(
                rdir,
                label=f"{kind}-{slug}",
                text=body,
                findings=leak_findings,
                companion_dir=companion_dir,
                repo_root=repo,
            )
            raise SynthStateError(
                "leak-detected",
                f"refused to publish {kind} ({slug}): {len(leak_findings)} fail-level leak(s) "
                f"quarantined at {q_path.name}",
                exit_code=2,
                detail={
                    "quarantine_file": f"quarantine/{q_path.name}",
                    "finding_count": len(leak_findings),
                },
            )

    if kind == "research-prompt":
        eff_status: Optional[str] = None
    else:
        eff_status = target_status if target_status is not None else "active"
        if eff_status not in _research_contract.STATUSES:
            raise SynthStateError(
                "invalid-status",
                f"invalid research status {eff_status!r}",
            )

    is_deferred_body = (
        kind in DEFERRED_BODY_RESEARCH_KINDS
        and eff_status in _research_contract.HOT_STATUSES
    )

    research_root = _research_contract.resolve_research_root(repo)
    research_root.mkdir(parents=True, exist_ok=True)
    meta_ctx = _artifact_meta.legacy_context(repo)

    with _artifact_core.artifact_allocation_lock(repo):
        eff_date = resolve_set_date(repo, set_id, default_date=date_str)
        eff_order = (
            int(order)
            if order is not None
            else allocate_next_nn(repo, set_id, kind=kind)
        )
        existing_ids = set(_artifact_core.global_artifact_ids(repo)) | {set_id}
        planned, err = _research_cmd.plan_new(
            research_root=research_root,
            kind=kind,
            slug=slug,
            summary=summary,
            set_id=set_id,
            model=eff_model,
            ace=eff_ace,
            topic=list(topic or ()),
            date_str=eff_date,
            existing_ids=existing_ids,
            order=eff_order,
        )
        if err or not planned:
            raise SynthStateError(
                "publish-failed",
                f"research plan_new failed for {kind} ({slug}): {err or 'no plan returned'}",
            )
        pf = planned[0]
        assert pf.id6 is not None
        id6 = pf.id6
        init_status = pf.fields.get("status") if pf.fields else None
        tracked_body = "" if is_deferred_body else body
        mirrored_content = _artifact_meta.apply_in_file_mirror(
            tracked_body, id6, "research", status=init_status
        )
        updated_pf = _research_cmd.PlannedFile(
            path=pf.path,
            content=mirrored_content,
            fields=dict(pf.fields) if pf.fields is not None else None,
            id6=id6,
        )
        _research_cmd._write_planned_research_file(
            updated_pf, research_root=research_root, overwrite=False
        )

    # Append MS Section 6.10 synth registry fields via artifact_meta.append
    synth_fields: Dict[str, Any] = {
        "run_role": run_role,
        "revision": 0,
    }
    if run_kind is not None:
        synth_fields["run_kind"] = run_kind
    if participant is not None:
        synth_fields["participant"] = participant
    if identity_class is not None:
        synth_fields["identity_class"] = identity_class
    if isolation is not None:
        synth_fields["isolation"] = isolation
    if assurance is not None:
        synth_fields["assurance"] = assurance
    if assessment_subject is not None:
        synth_fields["assessment_subject"] = assessment_subject
    if reused_from is not None:
        synth_fields["reused_from"] = reused_from
    if supersedes is not None:
        synth_fields["supersedes"] = supersedes

    actor = _build_synth_actor(eff_run_id, model=actor_model, variant=actor_variant)
    append_res = _artifact_meta.append(
        id6,
        [{"op": "set", "fields": synth_fields}],
        project_context=meta_ctx,
        actor=actor,
    )
    if not append_res.get("committed"):
        raise SynthStateError(
            "publish-failed",
            f"failed to append synth metadata for {id6}: {append_res.get('error')}",
        )

    final_path = pf.path
    if kind != "research-prompt" and eff_status is not None and eff_status != "todo":
        move, trans_err = _research_archive.plan_transition(
            research_root, id6, eff_status
        )
        if trans_err or move is None:
            raise SynthStateError(
                "publish-failed",
                f"failed to transition {id6} to {eff_status}: {trans_err}",
            )
        _research_archive.apply_moves(repo, research_root, [move])
        final_path = move.new_path

    eff_companion = companion_dir
    if kind == "research-prompt" and eff_companion is None:
        eff_companion = _research_contract.companion_dir_for(final_path)
    if eff_companion is not None:
        eff_companion.mkdir(parents=True, exist_ok=True)

    rev_path: Optional[Path] = None
    live_body_path: Optional[Path] = None
    if eff_companion is not None:
        rev_path = eff_companion / "revisions" / f"{id6}-r00.md"
        atomic_write_text(rev_path, body)
        if is_deferred_body:
            live_name = "matrix.md" if kind == "reconciliation-report" else "working.md"
            live_body_path = eff_companion / live_name
            atomic_write_text(live_body_path, body)

    body_digest = sha256_text(body)
    rel_path = repo_relative_posix(final_path, repo)

    append_event(
        rdir,
        "record-published",
        {
            "id6": id6,
            "record_type": "research",
            "kind": kind,
            "run_role": run_role,
            "path": rel_path,
            "order": eff_order,
            "date": eff_date,
            "revision": 0,
            "body_sha256": body_digest,
            "deferred_body": is_deferred_body,
            "status": eff_status,
            "participant": participant,
            "ace": eff_ace,
            "model": eff_model,
            "identity_class": identity_class,
            "isolation": isolation,
            "assurance": assurance,
            "reused_from": reused_from,
            "supersedes": supersedes,
        },
        run_id=eff_run_id,
        companion_dir=eff_companion,
        repo_root=repo,
    )

    return PublishedRecord(
        id6=id6,
        record_type="research",
        path=final_path,
        rel_path=rel_path,
        set_id=set_id,
        order=eff_order,
        date_str=eff_date,
        kind=kind,
        run_role=run_role,
        revision=0,
        body_sha256=body_digest,
        deferred_body=is_deferred_body,
        companion_dir=eff_companion,
        revision_path=rev_path,
        live_body_path=live_body_path,
        participant=participant,
        ace=eff_ace,
        model=eff_model,
        reused_from=reused_from,
        supersedes=supersedes,
    )


def group_working_spec(
    repo_root: Path,
    id6: str,
    *,
    set_id: str,
    order: int,
) -> Path:
    """Group and rename a working spec via artifact_rename.run_group_specs (--rename --apply)."""
    repo = Path(repo_root)
    ns = argparse.Namespace(
        dir=str(repo),
        ids=[id6],
        set=set_id,
        order=int(order),
        rename=True,
        no_refs=False,
        apply=True,
        agent=False,
        json=False,
    )
    res, _out, _err = _capture_call(
        _artifact_rename.run_group_specs, ns, emit_human=False
    )
    if getattr(res, "rc", 1) != 0:
        detail = "; ".join(
            getattr(d, "detail", str(d)) for d in getattr(res, "diagnostics", ())
        )
        raise SynthStateError(
            "publish-failed",
            f"aw group specs failed for {id6}: {detail or 'non-zero exit'}",
        )
    meta_ctx = _artifact_meta.legacy_context(repo)
    st = _artifact_meta.read(id6, project_context=meta_ctx)
    if not st.path:
        raise SynthStateError(
            "publish-failed",
            f"working spec {id6} has no recorded path in metadata store",
        )
    records_root = Path(meta_ctx.logical_roots["records"])
    return records_root / st.path


def publish_working_spec(
    repo_root: Path,
    run_dir: Path,
    *,
    set_id: str,
    slug: str,
    title: str,
    body: str,
    summary: str = "",
    companion_dir: Optional[Path] = None,
    date_str: Optional[str] = None,
    order: Optional[int] = None,
    assurance: Optional[str] = None,
    from_spec: Optional[str] = None,
    use_group_rename: bool = False,
    actor_model: Optional[str] = None,
    actor_variant: Optional[str] = None,
    allow_leaks: bool = False,
    run_id: Optional[str] = None,
) -> PublishedRecord:
    """Publish a working spec record via specs.run_new (--date, --set, --order) + artifact_meta.

    Note: specs.run_new acquires artifact_allocation_lock internally via allocate_and_create,
    so callers must not pre-acquire the non-re-entrant artifact_allocation_lock before calling it.
    """
    repo = Path(repo_root)
    rdir = Path(run_dir)
    eff_run_id = run_id or rdir.name

    if not allow_leaks:
        leak_findings = scan_text_for_leaks(repo, body, f"publish:spec:{slug}")
        if leak_findings:
            q_path = quarantine_leaked_text(
                rdir,
                label=f"spec-{slug}",
                text=body,
                findings=leak_findings,
                companion_dir=companion_dir,
                repo_root=repo,
            )
            raise SynthStateError(
                "leak-detected",
                f"refused to publish working spec ({slug}): {len(leak_findings)} fail-level "
                f"leak(s) quarantined at {q_path.name}",
                exit_code=2,
                detail={
                    "quarantine_file": f"quarantine/{q_path.name}",
                    "finding_count": len(leak_findings),
                },
            )

    eff_date = resolve_set_date(repo, set_id, default_date=date_str)
    date_iso = set_date_to_iso(eff_date)
    eff_order = (
        int(order) if order is not None else allocate_next_nn(repo, set_id, kind="spec")
    )

    specs_dir = _record_placement.resolve_type_dir("specs", repo)
    before_files = (
        {p.resolve() for p in specs_dir.rglob("*.spec.md")}
        if specs_dir.is_dir()
        else set()
    )

    new_ns = argparse.Namespace(
        dir=str(repo),
        title=title,
        slug=slug,
        summary=summary,
        set=None if use_group_rename else set_id,
        order=1 if use_group_rename else eff_order,
        date=date_iso,
        apply=True,
        agent=False,
        json=False,
        fields=None,
        verbose=False,
        color=None,
        interactive=False,
    )
    rc, out_str, err_str = _capture_call(_specs.run_new, new_ns)
    if rc != 0:
        raise SynthStateError(
            "publish-failed",
            f"aw specs new failed (exit {rc}): {(err_str or out_str).strip()}",
        )

    after_files = (
        {p.resolve() for p in specs_dir.rglob("*.spec.md")}
        if specs_dir.is_dir()
        else set()
    )
    created_files = sorted(after_files - before_files)
    if len(created_files) != 1:
        raise SynthStateError(
            "publish-failed",
            f"could not uniquely locate newly created spec (found {len(created_files)})",
        )
    spec_path = created_files[0]
    m_prefix = _artifact_naming.parse_clustered_prefix(spec_path.name)
    if m_prefix is None:
        raise SynthStateError(
            "publish-failed",
            f"created spec name {spec_path.name!r} failed clustered prefix parse",
        )
    id6 = m_prefix.group("id6")

    if use_group_rename:
        spec_path = group_working_spec(repo, id6, set_id=set_id, order=eff_order)

    # Write full body preserving the two-key front-matter mirror
    mirrored = _artifact_meta.apply_in_file_mirror(body, id6, "spec", status="draft")
    atomic_write_text(spec_path, mirrored)

    meta_ctx = _artifact_meta.legacy_context(repo)
    spec_fields: Dict[str, Any] = {"revision": 0}
    if assurance is not None:
        spec_fields["assurance"] = assurance
    actor = _build_synth_actor(eff_run_id, model=actor_model, variant=actor_variant)
    append_res = _artifact_meta.append(
        id6,
        [{"op": "set", "fields": spec_fields}],
        project_context=meta_ctx,
        actor=actor,
    )
    if not append_res.get("committed"):
        raise SynthStateError(
            "publish-failed",
            f"failed to append synth metadata for working spec {id6}: {append_res.get('error')}",
        )

    if from_spec is not None:
        transition_working_spec(
            repo,
            id6,
            "draft",
            from_spec=from_spec,
        )

    rev_path: Optional[Path] = None
    if companion_dir is not None:
        companion_dir.mkdir(parents=True, exist_ok=True)
        rev_path = companion_dir / "revisions" / f"{id6}-r00.md"
        atomic_write_text(rev_path, body)

    body_digest = sha256_text(body)
    rel_path = repo_relative_posix(spec_path, repo)

    append_event(
        rdir,
        "record-published",
        {
            "id6": id6,
            "record_type": "spec",
            "kind": "spec",
            "run_role": "final",
            "path": rel_path,
            "order": eff_order,
            "date": eff_date,
            "revision": 0,
            "body_sha256": body_digest,
            "deferred_body": False,
            "status": "draft",
            "assurance": assurance,
            "from_spec": from_spec,
        },
        run_id=eff_run_id,
        companion_dir=companion_dir,
        repo_root=repo,
    )

    return PublishedRecord(
        id6=id6,
        record_type="spec",
        path=spec_path,
        rel_path=rel_path,
        set_id=set_id,
        order=eff_order,
        date_str=eff_date,
        kind="spec",
        run_role="final",
        revision=0,
        body_sha256=body_digest,
        deferred_body=False,
        companion_dir=companion_dir,
        revision_path=rev_path,
    )


def update_revision(
    repo_root: Path,
    run_dir: Path,
    *,
    id6: str,
    new_body: str,
    companion_dir: Path,
    actor: Optional[Mapping[str, Any]] = None,
    allow_leaks: bool = False,
    run_id: Optional[str] = None,
) -> RevisionRecord:
    """Publish a new revision of an existing synth record while keeping id6 and filename unchanged.

    Stores the new body atomically in <C>/revisions/<id6>-r<NN>.md, updates non-deferred-body
    records preserving the two-key front-matter mirror via artifact_meta.apply_in_file_mirror,
    keeps R-97 live matrix/working records front-matter-only while updating <C>/matrix.md or
    <C>/working.md, appends one set event {revision: k}, and records body SHA-256 in events.jsonl.
    """
    repo = Path(repo_root)
    rdir = Path(run_dir)
    comp = Path(companion_dir)
    eff_run_id = run_id or rdir.name

    if not allow_leaks:
        leak_findings = scan_text_for_leaks(repo, new_body, f"revise:{id6}")
        if leak_findings:
            q_path = quarantine_leaked_text(
                rdir,
                label=f"revise-{id6}",
                text=new_body,
                findings=leak_findings,
                companion_dir=comp,
                repo_root=repo,
            )
            raise SynthStateError(
                "leak-detected",
                f"refused to revise {id6}: {len(leak_findings)} fail-level leak(s) "
                f"quarantined at {q_path.name}",
                exit_code=2,
                detail={
                    "quarantine_file": f"quarantine/{q_path.name}",
                    "finding_count": len(leak_findings),
                },
            )

    meta_ctx = _artifact_meta.legacy_context(repo)
    st = _artifact_meta.read(id6, project_context=meta_ctx)
    record_type = st.type
    fields = st.fields
    current_rev = fields.get("revision")
    next_rev = (
        int(current_rev) + 1
        if isinstance(current_rev, int) and not isinstance(current_rev, bool)
        else 1
    )
    status = st.status
    research_kind = fields.get("research_kind")
    if not st.path:
        raise SynthStateError(
            "revise-failed", f"record {id6} has no recorded path in metadata store"
        )
    records_root = Path(meta_ctx.logical_roots["records"])
    record_path = records_root / st.path

    is_deferred = (
        record_type == "research"
        and research_kind in DEFERRED_BODY_RESEARCH_KINDS
        and status in _research_contract.HOT_STATUSES
    )

    rev_path = comp / "revisions" / f"{id6}-r{next_rev:02d}.md"
    atomic_write_text(rev_path, new_body)

    live_body_path: Optional[Path] = None
    if is_deferred:
        live_name = (
            "matrix.md" if research_kind == "reconciliation-report" else "working.md"
        )
        live_body_path = comp / live_name
        atomic_write_text(live_body_path, new_body)
    else:
        mirrored = _artifact_meta.apply_in_file_mirror(
            new_body, id6, record_type, status=status
        )
        atomic_write_text(record_path, mirrored)

    eff_actor = dict(actor) if actor is not None else _build_synth_actor(eff_run_id)
    append_res = _artifact_meta.append(
        id6,
        [{"op": "set", "fields": {"revision": next_rev}}],
        project_context=meta_ctx,
        actor=eff_actor,
    )
    if not append_res.get("committed"):
        raise SynthStateError(
            "revise-failed",
            f"failed to record revision {next_rev} on {id6}: {append_res.get('error')}",
        )

    body_digest = sha256_text(new_body)
    rel_path = repo_relative_posix(record_path, repo)

    append_event(
        rdir,
        "record-revised",
        {
            "id6": id6,
            "record_type": record_type,
            "path": rel_path,
            "revision": next_rev,
            "body_sha256": body_digest,
            "revision_file": f"revisions/{id6}-r{next_rev:02d}.md",
            "deferred_body": is_deferred,
        },
        run_id=eff_run_id,
        companion_dir=comp,
        repo_root=repo,
    )

    return RevisionRecord(
        id6=id6,
        record_type=record_type,
        path=record_path,
        rel_path=rel_path,
        revision=next_rev,
        body_sha256=body_digest,
        revision_path=rev_path,
        deferred_body=is_deferred,
        live_body_path=live_body_path,
    )


def flush_deferred_body(
    repo_root: Path,
    id6: str,
    companion_dir: Path,
) -> Path:
    """Write a live companion body (<C>/matrix.md or <C>/working.md) into its research record."""
    repo = Path(repo_root)
    comp = Path(companion_dir)
    meta_ctx = _artifact_meta.legacy_context(repo)
    st = _artifact_meta.read(id6, project_context=meta_ctx)
    research_kind = st.fields.get("research_kind")
    status = st.status
    if not st.path:
        raise SynthStateError(
            "flush-failed", f"record {id6} has no recorded path in metadata store"
        )
    records_root = Path(meta_ctx.logical_roots["records"])
    record_path = records_root / st.path

    live_name = (
        "matrix.md" if research_kind == "reconciliation-report" else "working.md"
    )
    live_path = comp / live_name
    if live_path.is_file():
        body = live_path.read_text(encoding="utf-8")
        mirrored = _artifact_meta.apply_in_file_mirror(
            body, id6, "research", status=status
        )
        atomic_write_text(record_path, mirrored)
    return record_path


def transition_research_record(
    repo_root: Path,
    id6: str,
    new_status: str,
    *,
    outcome: Optional[str] = None,
    consumed_by: Optional[Sequence[str]] = None,
    clear_consumed: bool = False,
) -> Path:
    """Set outcome/consumed-by via research_cmd.run_set_outcome and transition via research_archive."""
    repo = Path(repo_root)
    research_root = _research_contract.resolve_research_root(repo)

    if outcome is not None or consumed_by is not None or clear_consumed:
        consumed_str: Optional[str] = None
        if clear_consumed:
            consumed_str = "-"
        elif consumed_by is not None:
            consumed_str = ",".join(str(c) for c in consumed_by)
        ns = argparse.Namespace(
            dir=str(repo),
            research_root=str(research_root),
            id=id6,
            to=outcome,
            consumed_by=consumed_str,
            apply=True,
        )
        rc, out_str, err_str = _capture_call(_research_cmd.run_set_outcome, ns)
        if rc != 0:
            raise SynthStateError(
                "transition-failed",
                f"aw research set-outcome failed for {id6}: {(err_str or out_str).strip()}",
            )

    move, err = _research_archive.plan_transition(research_root, id6, new_status)
    if err or move is None:
        raise SynthStateError(
            "transition-failed",
            f"aw research promote failed for {id6} -> {new_status}: {err}",
        )
    _research_archive.apply_moves(repo, research_root, [move])
    return move.new_path


def transition_working_spec(
    repo_root: Path,
    id6: str,
    new_status: str,
    *,
    message: Optional[str] = None,
    from_spec: Optional[str] = None,
) -> int:
    """Transition a working spec via specs.run_set while refusing R-62 forbidden statuses."""
    if new_status in FORBIDDEN_SPEC_STATUSES:
        raise SynthStateError(
            "forbidden-spec-status",
            f"aw synth is forbidden from setting spec status {new_status!r} (37jip-mej96 R-62)",
            exit_code=2,
        )
    repo = Path(repo_root)
    ns = argparse.Namespace(
        dir=str(repo),
        status=new_status,
        args=[id6],
        path=None,
        message=message,
        from_spec=from_spec,
        by_human=False,
        gate_kind=None,
        gate_ref=None,
        evidence=None,
        blocks_release=None,
        from_backlog=None,
        date=None,
        history_date=None,
        actor="aw synth",
        agent=False,
        json=False,
        fields=None,
        verbose=False,
        color=None,
        interactive=False,
    )
    rc, out_str, err_str = _capture_call(_specs.run_set, ns)
    if rc != 0:
        raise SynthStateError(
            "transition-failed",
            f"aw specs set {new_status} {id6} failed (exit {rc}): {(err_str or out_str).strip()}",
        )
    return rc


def note_working_spec(repo_root: Path, id6: str, message: str) -> int:
    """Append a note event to a working spec via specs.run_note."""
    repo = Path(repo_root)
    ns = argparse.Namespace(
        dir=str(repo),
        path=id6,
        message=message,
        date=None,
    )
    rc, out_str, err_str = _capture_call(_specs.run_note, ns)
    if rc != 0:
        raise SynthStateError(
            "note-failed",
            f"aw specs note {id6} failed (exit {rc}): {(err_str or out_str).strip()}",
        )
    return rc


# ==================================================================================================
# 6. Durable brief-companion provenance mirroring (E-01.5, R-68, R-77, AC-71)
# ==================================================================================================


def mirror_companion_provenance(
    run_dir: Path,
    companion_dir: Path,
    *,
    repo_root: Path,
    run_doc: Optional[Mapping[str, Any]] = None,
    dispatch_summaries: Optional[Mapping[str, Mapping[str, Any]]] = None,
    findings: Optional[Mapping[str, Any]] = None,
    claims: Optional[Mapping[str, Any]] = None,
    decisions: Optional[Mapping[str, Any]] = None,
    journal: Optional[Mapping[str, Any]] = None,
    receipt: Optional[Mapping[str, Any]] = None,
    matrix_body: Optional[str] = None,
    working_body: Optional[str] = None,
) -> Dict[str, str]:
    """Atomically mirror durable provenance into <C> using repo-relative paths and zero session IDs.

    Never deletes any existing file in <C> (R-68). Survives deletion of <run_dir> (AC-71).
    Returns mapping of companion-relative POSIX path -> SHA-256 hex digest.
    """
    rdir = Path(run_dir)
    comp = Path(companion_dir)
    repo = Path(repo_root)
    comp.mkdir(parents=True, exist_ok=True)
    written: Dict[str, str] = {}

    def _write_json_clean(rel_name: str, data: Mapping[str, Any]) -> None:
        cleaned = redact_run_view(data, repo_root=repo)
        cleaned.setdefault("synth_schema", SYNTH_SCHEMA_VERSION)
        target = comp / rel_name
        atomic_write_json(target, cleaned)
        written[rel_name] = sha256_file(target)

    if run_doc is not None:
        _write_json_clean(RUN_FILENAME, run_doc)

    if dispatch_summaries is not None:
        for did, summary in sorted(dispatch_summaries.items()):
            _write_json_clean(f"dispatches/{did}.json", summary)

    if findings is not None:
        _write_json_clean("findings.json", findings)

    if claims is not None:
        _write_json_clean("claims.json", claims)

    if decisions is not None:
        _write_json_clean("decisions.json", decisions)

    if journal is not None:
        _write_json_clean("journal.json", journal)

    if receipt is not None:
        _write_json_clean("receipt.json", receipt)

    if matrix_body is not None:
        target = comp / "matrix.md"
        atomic_write_text(target, matrix_body)
        written["matrix.md"] = sha256_file(target)

    if working_body is not None:
        target = comp / "working.md"
        atomic_write_text(target, working_body)
        written["working.md"] = sha256_file(target)

    mirrored_events = mirror_events_to_companion(rdir, comp)
    if mirrored_events is not None:
        written[EVENTS_FILENAME] = sha256_file(mirrored_events)

    return written
