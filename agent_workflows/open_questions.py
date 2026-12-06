"""Library API for structured artifact open questions stored in metadata logs.

Implements specification ``95cah-bic45`` R-03 ("Standardized structured open questions and
runner prompt format"). Every read and write delegates exclusively to
``agent_workflows.artifact_meta`` (``history`` and ``append``) and never opens
``.aw/records/meta/<id>.jsonl`` directly (spec ``45xew-rij49`` 4.3). Callers
(``oq_cli``, ``runner_shared``, ``question_migration``) remain responsible for git commits.
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone
from pathlib import Path
import re
from typing import (
    Any,
    Dict,
    List,
    Mapping,
    NamedTuple,
    Optional,
    Sequence,
    Tuple,
    Union,
)

from agent_workflows import artifact_meta as _meta
from agent_workflows import question_schema as _qschema

__all__ = [
    "QuestionRecord",
    "add_question",
    "revise_question",
    "resolve_question",
    "defer_question",
    "load_question",
    "load_question_record",
    "next_qid",
    "parse_legacy_open_questions",
]

_OQ_NUMBER_RE = re.compile(r"\AOQ-([0-9]{2,})\Z", re.ASCII)
_LEGACY_OQ_SECTION_RE = re.compile(
    r"^##\s+(?:[0-9]+\.\s*)?(?:Open|Resolved)\s+questions\b", re.IGNORECASE
)
_LEGACY_OQ_HEADING_RE = re.compile(
    r"^###\s+((?:OQ|RQ)-[0-9]+|(?:OQ|RQ)-[A-Za-z0-9_-]+):?\s*(.*)$", re.IGNORECASE
)
_LEGACY_OQ_STATUS_RE = re.compile(r"^-[ \t]*Status:[ \t]*(\S+)", re.IGNORECASE)
_LEGACY_OQ_BLOCKING_RE = re.compile(r"^-[ \t]*Blocking:[ \t]*(.*)$", re.IGNORECASE)
_LEGACY_OQ_OWNER_RE = re.compile(r"^-[ \t]*Owner:[ \t]*(.*)$", re.IGNORECASE)
_LEGACY_OQ_BLOCKING_RESOLVED_RE = re.compile(
    r"^-[ \t]*Blocking:.*\(resolved\)", re.IGNORECASE
)
_LEGACY_OQ_RESOLUTION_RESOLVED_RE = re.compile(
    r"^-[ \t]*Resolution(?:\s+or\s+deferral\s+rationale)?:\s*RESOLVED\b",
    re.IGNORECASE,
)
_LEGACY_NEXT_H2_RE = re.compile(r"(?m)^##\s+")
_LEGACY_RESOLVED_WORD_RE = re.compile(r"\bRESOLVED\b", re.IGNORECASE)
_SUMMARY_MAX_LEN = 160


class QuestionRecord(NamedTuple):
    """Full replayed open-question record for one ``qid`` on an artifact."""

    state: Dict[str, Any]
    question: Dict[str, Any]
    resolution: Optional[Dict[str, Any]]


def _resolve_context(repo: Union[str, Path], project_context: Any) -> Any:
    if project_context is not None:
        return project_context
    return _meta.legacy_context(Path(repo))


def _normalize_actor(
    actor: Optional[Union[Mapping[str, Any], str]],
    default_tool: str,
) -> Dict[str, Any]:
    if actor is None:
        return {"tool": default_tool}
    if isinstance(actor, str):
        cleaned = actor.strip()
        return {"tool": cleaned or default_tool}
    if isinstance(actor, Mapping):
        return dict(actor)
    raise TypeError(
        f"actor must be a mapping, string, or None, got {type(actor).__name__}"
    )


def _replay_oq_history(
    events: Sequence[Mapping[str, Any]],
) -> Dict[str, QuestionRecord]:
    """Reconstruct per-qid compact state, active payload, and latest resolution from log events."""
    ordered = sorted(events, key=lambda e: int(e.get("seq", 0)))
    states: Dict[str, Dict[str, Any]] = {}
    questions: Dict[str, Dict[str, Any]] = {}
    resolutions: Dict[str, Optional[Dict[str, Any]]] = {}

    for ev in ordered:
        op = ev.get("op")
        if op == "oq_open":
            raw_q = ev.get("question")
            if not isinstance(raw_q, Mapping):
                continue
            q_copy = copy.deepcopy(dict(raw_q))
            qid = str(ev.get("qid") or q_copy.get("qid") or "")
            if not qid:
                continue
            states[qid] = {
                "status": "open",
                "blocking": bool(q_copy.get("blocking")),
                "active_seq": int(ev.get("seq", 0)),
                "resolution_seq": None,
                "created_at": ev.get("at"),
                "resolved_at": None,
                "resolved_by": None,
                "recommendation_strength": _meta._oq_recommendation_strength(q_copy),
                "set_id": str(q_copy.get("set_id", "")),
                "payload_digest": _meta._oq_payload_digest(q_copy),
            }
            questions[qid] = q_copy
            resolutions[qid] = None
        elif op == "oq_revise":
            raw_q = ev.get("question")
            qid = str(ev.get("qid") or "")
            if not qid or qid not in states or not isinstance(raw_q, Mapping):
                continue
            q_copy = copy.deepcopy(dict(raw_q))
            cur = states[qid]
            states[qid] = {
                "status": "open",
                "blocking": bool(q_copy.get("blocking")),
                "active_seq": int(ev.get("seq", 0)),
                "resolution_seq": None,
                "created_at": cur["created_at"],
                "resolved_at": None,
                "resolved_by": None,
                "recommendation_strength": _meta._oq_recommendation_strength(q_copy),
                "set_id": str(q_copy.get("set_id", "")),
                "payload_digest": _meta._oq_payload_digest(q_copy),
            }
            questions[qid] = q_copy
            resolutions[qid] = None
        elif op == "oq_defer":
            qid = str(ev.get("qid") or "")
            raw_res = ev.get("resolution")
            if not qid or qid not in states or not isinstance(raw_res, Mapping):
                continue
            res_copy = copy.deepcopy(dict(raw_res))
            cur = states[qid]
            cur["status"] = "deferred"
            cur["resolution_seq"] = int(ev.get("seq", 0))
            cur["resolved_at"] = res_copy.get("resolved_at")
            cur["resolved_by"] = res_copy.get("resolved_by")
            q_active = questions[qid]
            for carrier_key in ("carrier", "carrier_evidence", "carrier_declined"):
                if carrier_key in ev and ev[carrier_key] is not None:
                    q_active[carrier_key] = copy.deepcopy(ev[carrier_key])
            resolutions[qid] = res_copy
        elif op == "oq_resolve":
            qid = str(ev.get("qid") or "")
            raw_res = ev.get("resolution")
            if not qid or qid not in states or not isinstance(raw_res, Mapping):
                continue
            res_copy = copy.deepcopy(dict(raw_res))
            cur = states[qid]
            cur["status"] = "resolved"
            cur["resolution_seq"] = int(ev.get("seq", 0))
            cur["resolved_at"] = res_copy.get("resolved_at") or ev.get("at")
            cur["resolved_by"] = res_copy.get("resolved_by")
            resolutions[qid] = res_copy

    return {
        qid: QuestionRecord(
            state=states[qid],
            question=questions[qid],
            resolution=resolutions[qid],
        )
        for qid in states
    }


def load_question_record(
    repo: Union[str, Path],
    artifact_id: str,
    qid: str,
    *,
    project_context: Any = None,
) -> Optional[QuestionRecord]:
    """Return ``QuestionRecord(state, question, resolution)`` for ``qid``, or ``None`` if absent."""
    ctx = _resolve_context(repo, project_context)
    events = _meta.history(artifact_id, project_context=ctx)
    records = _replay_oq_history(events)
    return records.get(qid)


def load_question(
    repo: Union[str, Path],
    artifact_id: str,
    qid: str,
    *,
    project_context: Any = None,
) -> Optional[Dict[str, Any]]:
    """Return the active ``aw.question/v2`` payload dict for ``qid`` (with ``oq_defer`` carrier fields merged), or ``None``."""
    rec = load_question_record(repo, artifact_id, qid, project_context=project_context)
    return rec.question if rec is not None else None


def next_qid(
    repo: Union[str, Path],
    artifact_id: str,
    *,
    project_context: Any = None,
) -> str:
    """Return the next free ``OQ-NN`` identifier across existing open questions for ``artifact_id``."""
    ctx = _resolve_context(repo, project_context)
    events = _meta.history(artifact_id, project_context=ctx)
    records = _replay_oq_history(events)
    max_num = 0
    for existing_qid in records:
        m = _OQ_NUMBER_RE.match(existing_qid)
        if m:
            num = int(m.group(1))
            if num > max_num:
                max_num = num
    return f"OQ-{max_num + 1:02d}"


def add_question(
    repo: Union[str, Path],
    artifact_id: str,
    payload: Mapping[str, Any],
    *,
    actor: Optional[Union[Mapping[str, Any], str]],
    overrides: Optional[Sequence[str]] = None,
    migration_import: bool = False,
    project_context: Any = None,
) -> Dict[str, Any]:
    """Validate and append an ``oq_open`` event for ``artifact_id`` via ``artifact_meta.append``."""
    ctx = _resolve_context(repo, project_context)
    verdict = _qschema.validate_question_v2(payload, scope="artifact")
    if not verdict.ok or verdict.clean is None:
        raise ValueError(
            f"invalid aw.question/v2 payload: {'; '.join(verdict.violations)}"
        )
    if verdict.clean["artifact_id"] != artifact_id:
        raise ValueError(
            f"question artifact_id {verdict.clean['artifact_id']!r} does not match "
            f"target artifact_id {artifact_id!r}"
        )
    event: Dict[str, Any] = {
        "op": "oq_open",
        "qid": verdict.clean["qid"],
        "question": verdict.clean,
    }
    return _meta.append(
        artifact_id,
        [event],
        project_context=ctx,
        actor=_normalize_actor(actor, "aw oq add"),
        overrides=list(overrides) if overrides else None,
        migration_import=migration_import,
    )


def revise_question(
    repo: Union[str, Path],
    artifact_id: str,
    qid: str,
    payload: Mapping[str, Any],
    *,
    actor: Optional[Union[Mapping[str, Any], str]],
    blocking_change_reason: Optional[str] = None,
    project_context: Any = None,
) -> Dict[str, Any]:
    """Validate and append an ``oq_revise`` event linking ``previous_seq`` for an open ``qid``."""
    ctx = _resolve_context(repo, project_context)
    rec = load_question_record(repo, artifact_id, qid, project_context=ctx)
    if rec is None:
        raise ValueError(f"oq_revise unknown qid {qid!r} on artifact {artifact_id!r}")
    if rec.state["status"] != "open":
        raise ValueError(
            f"oq_revise refused for non-open qid {qid!r} (status={rec.state['status']!r})"
        )
    verdict = _qschema.validate_question_v2(payload, scope="artifact")
    if not verdict.ok or verdict.clean is None:
        raise ValueError(
            f"invalid aw.question/v2 payload: {'; '.join(verdict.violations)}"
        )
    if verdict.clean["qid"] != qid:
        raise ValueError(
            f"oq_revise payload qid {verdict.clean['qid']!r} does not match target qid {qid!r}"
        )
    if verdict.clean["artifact_id"] != artifact_id:
        raise ValueError(
            f"oq_revise question artifact_id {verdict.clean['artifact_id']!r} does not match "
            f"target artifact_id {artifact_id!r}"
        )
    event: Dict[str, Any] = {
        "op": "oq_revise",
        "qid": qid,
        "previous_seq": int(rec.state["active_seq"]),
        "question": verdict.clean,
    }
    if blocking_change_reason is not None:
        event["blocking_change_reason"] = blocking_change_reason
    return _meta.append(
        artifact_id,
        [event],
        project_context=ctx,
        actor=_normalize_actor(actor, "aw oq revise"),
    )


def resolve_question(
    repo: Union[str, Path],
    artifact_id: str,
    qid: str,
    *,
    answer: str,
    reason: str = "",
    resolved_by: str = "user",
    resolution_source: str = "cli",
    actor: Optional[Union[Mapping[str, Any], str]] = None,
    overrides: Optional[Sequence[str]] = None,
    migration_import: bool = False,
    project_context: Any = None,
) -> Dict[str, Any]:
    """Validate and append an ``oq_resolve`` event for ``qid`` on ``artifact_id``."""
    ctx = _resolve_context(repo, project_context)
    eff_reason = reason
    if resolved_by == "user" and (not isinstance(reason, str) or not reason.strip()):
        eff_reason = _qschema.NO_REASON_GIVEN
    raw_resolution: Dict[str, Any] = {
        "status": "resolved",
        "answer": answer,
        "reason": eff_reason,
        "resolved_by": resolved_by,
        "resolution_source": resolution_source,
        "resolved_at": datetime.now(timezone.utc).isoformat(),
    }
    verdict = _qschema.validate_resolution_v2(raw_resolution)
    if not verdict.ok or verdict.clean is None:
        raise ValueError(
            f"invalid oq_resolve resolution payload: {'; '.join(verdict.violations)}"
        )
    event: Dict[str, Any] = {
        "op": "oq_resolve",
        "qid": qid,
        "resolution": verdict.clean,
    }
    return _meta.append(
        artifact_id,
        [event],
        project_context=ctx,
        actor=_normalize_actor(actor, "aw oq resolve"),
        overrides=list(overrides) if overrides else None,
        migration_import=migration_import,
    )


def defer_question(
    repo: Union[str, Path],
    artifact_id: str,
    qid: str,
    *,
    trigger: str,
    carrier: Optional[Sequence[str]] = None,
    carrier_evidence: Optional[str] = None,
    carrier_declined: Optional[str] = None,
    resolution_source: Optional[str] = None,
    actor: Optional[Union[Mapping[str, Any], str]] = None,
    overrides: Optional[Sequence[str]] = None,
    migration_import: bool = False,
    project_context: Any = None,
) -> Dict[str, Any]:
    """Validate and append an ``oq_defer`` event for a non-blocking open ``qid``."""
    ctx = _resolve_context(repo, project_context)
    raw_resolution: Dict[str, Any] = {
        "status": "deferred",
        "defer_trigger": trigger,
    }
    if resolution_source is not None:
        raw_resolution["resolution_source"] = resolution_source
    verdict = _qschema.validate_resolution_v2(raw_resolution)
    if not verdict.ok or verdict.clean is None:
        raise ValueError(
            f"invalid oq_defer resolution payload: {'; '.join(verdict.violations)}"
        )
    event: Dict[str, Any] = {
        "op": "oq_defer",
        "qid": qid,
        "resolution": verdict.clean,
    }
    if carrier is not None:
        event["carrier"] = list(carrier)
    if carrier_evidence is not None:
        event["carrier_evidence"] = carrier_evidence
    if carrier_declined is not None:
        event["carrier_declined"] = carrier_declined
    return _meta.append(
        artifact_id,
        [event],
        project_context=ctx,
        actor=_normalize_actor(actor, "aw oq defer"),
        overrides=list(overrides) if overrides else None,
        migration_import=migration_import,
    )


def _find_legacy_oq_section_span(text: str) -> Optional[Tuple[int, int]]:
    """Return ``(start, end)`` of the first Open/Resolved questions H2 heading line, or None."""
    pos = 0 if text.startswith("##") else text.find("\n##")
    while pos != -1:
        line_start = pos if pos == 0 else pos + 1
        nl = text.find("\n", line_start)
        line = text[line_start:] if nl == -1 else text[line_start:nl]
        m = _LEGACY_OQ_SECTION_RE.match(line)
        if m:
            return line_start, line_start + m.end()
        pos = text.find("\n##", line_start + 2)
    return None


def _collapse_summary(text: str, *, max_len: int = _SUMMARY_MAX_LEN) -> str:
    """Collapse whitespace to one line and truncate to ``max_len`` characters."""
    return " ".join(text.split())[:max_len]


def parse_legacy_open_questions(text: str) -> List[Dict[str, Any]]:
    """Parse legacy Markdown ``### OQ-`` / ``### RQ-`` entries under ``## Open questions``.

    Matches the section-detection and resolved-status heuristics of
    ``attention.count_question_stats`` and the fail-closed blocking rule of
    ``plan_readiness.has_unresolved_blocking_question`` (missing or unparseable
    ``- Blocking:`` values read as ``True``). Duplicate ``qid`` headings are
    deduplicated deterministically (last occurrence wins, preserving first-seen order).
    """
    if not text:
        return []
    span = _find_legacy_oq_section_span(text)
    if span is None:
        return []
    start_idx, end_idx = span
    next_h2 = _LEGACY_NEXT_H2_RE.search(text[end_idx:])
    if next_h2:
        section_text = text[start_idx : end_idx + next_h2.start()]
    else:
        section_text = text[start_idx:]

    sec_lower = section_text.lower()
    if "oq-" not in sec_lower and "rq-" not in sec_lower:
        return []

    deduped: Dict[str, Dict[str, Any]] = {}
    in_section = False
    cur_qid: Optional[str] = None
    cur_status = "open"
    cur_explicit_status = False
    cur_raw_blocking: Optional[str] = None
    cur_owner = ""
    cur_has_owner = False
    cur_summary = ""

    def _flush() -> None:
        nonlocal \
            cur_qid, \
            cur_status, \
            cur_explicit_status, \
            cur_raw_blocking, \
            cur_owner, \
            cur_has_owner, \
            cur_summary
        if cur_qid is not None:
            blocking = cur_raw_blocking != "no"
            deduped[cur_qid] = {
                "qid": cur_qid,
                "blocking": blocking,
                "status": cur_status,
                "owner": cur_owner,
                "summary": cur_summary,
            }
        cur_qid = None
        cur_status = "open"
        cur_explicit_status = False
        cur_raw_blocking = None
        cur_owner = ""
        cur_has_owner = False
        cur_summary = ""

    for line in section_text.splitlines():
        if line.startswith("## "):
            _flush()
            in_section = bool(_LEGACY_OQ_SECTION_RE.match(line.strip()))
            continue
        if not in_section:
            continue
        if line.startswith("### "):
            _flush()
            m_h = _LEGACY_OQ_HEADING_RE.match(line.strip())
            if m_h:
                cur_qid = m_h.group(1)
                rest = m_h.group(2)
                cur_summary = _collapse_summary(rest)
                if cur_qid.upper().startswith("RQ-") or _LEGACY_RESOLVED_WORD_RE.search(
                    rest
                ):
                    cur_status = "resolved"
                else:
                    cur_status = "open"
                cur_explicit_status = False
            continue
        if cur_qid is not None:
            stripped = line.strip()
            m_s = _LEGACY_OQ_STATUS_RE.match(stripped)
            if m_s and not cur_explicit_status:
                status_val = m_s.group(1).lower().strip("[]().,")
                if status_val in ("resolved", "closed", "done", "answered"):
                    cur_status = "resolved"
                elif status_val == "deferred":
                    cur_status = "deferred"
                elif status_val in ("open", "pending", "unresolved"):
                    cur_status = "open"
                cur_explicit_status = True
            elif not cur_explicit_status:
                if _LEGACY_OQ_BLOCKING_RESOLVED_RE.search(line):
                    cur_status = "resolved"
                elif _LEGACY_OQ_RESOLUTION_RESOLVED_RE.search(line):
                    cur_status = "resolved"

            if cur_raw_blocking is None:
                m_b = _LEGACY_OQ_BLOCKING_RE.match(stripped)
                if m_b:
                    cur_raw_blocking = m_b.group(1).strip().lower()
            if not cur_has_owner:
                m_o = _LEGACY_OQ_OWNER_RE.match(stripped)
                if m_o:
                    cur_owner = m_o.group(1).strip()
                    cur_has_owner = True

    _flush()
    return list(deduped.values())
