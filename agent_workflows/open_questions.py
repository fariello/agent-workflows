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
    FrozenSet,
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
    "NON_HUMAN_OQ_OWNERS",
    "QuestionRecord",
    "add_question",
    "revise_question",
    "resolve_question",
    "defer_question",
    "is_non_human_oq_owner",
    "load_question",
    "load_question_record",
    "next_qid",
    "parse_legacy_open_questions",
    "parse_legacy_open_questions_full",
    "plan_requires_v2_open_questions",
    "unified_open_questions",
]

NON_HUMAN_OQ_OWNERS: FrozenSet[str] = frozenset(
    {"executor", "agent", "worker", "runner", "bot", "automation"}
)
_OWNER_LEADING_TOKEN_RE = re.compile(r"\A([a-z0-9_-]+)", re.ASCII)
_COMPACT_DATE_RE = re.compile(r"\A[0-9]{8}\Z", re.ASCII)
_ISO_DATE_RE = re.compile(r"\A[0-9]{4}-[0-9]{2}-[0-9]{2}\Z", re.ASCII)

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
_LEGACY_STRUCTURED_BULLET_RE = re.compile(
    r"^-[ \t]*(Blocking|Status|Owner|Resolution(?:\s+or\s+deferral\s+rationale)?|Finding|Carrier|Carrier-Evidence|Carrier-Declined):[ \t]*(.*)$",
    re.IGNORECASE,
)
_FINDING_SPLIT_RE = re.compile(r"[,;\s]+")
_SUMMARY_MAX_LEN = 160


def is_non_human_oq_owner(owner: Optional[str]) -> bool:
    """Return True iff ``owner`` names a non-human actor rather than a human decision-maker.

    Matches exact case-insensitive tokens and leading or slash-separated tokens in
    :data:`NON_HUMAN_OQ_OWNERS` (for example ``executor``, ``agent``, ``worker``, ``runner``,
    ``executor (agent)``, ``agent/executor``) while returning False for human or role owners
    (for example ``human``, ``maintainer``, ``user``, ``plan author``, ``ops team``,
    ``test author``, ``none``, or empty/None).
    """
    if not isinstance(owner, str):
        return False
    cleaned = owner.strip().strip("`'\"").strip().lower()
    if not cleaned or cleaned == "none":
        return False
    if cleaned in NON_HUMAN_OQ_OWNERS:
        return True
    for segment in cleaned.split("/"):
        seg = segment.strip().strip("`'\"").strip()
        if not seg:
            continue
        if seg in NON_HUMAN_OQ_OWNERS:
            return True
        m = _OWNER_LEADING_TOKEN_RE.match(seg)
        if m and m.group(1) in NON_HUMAN_OQ_OWNERS:
            return True
    return False


def _normalize_compact_date(value: Optional[str]) -> Optional[str]:
    """Normalize ``YYYY-MM-DD`` or ``YYYYMMDD`` to an 8-digit ASCII ``YYYYMMDD`` string."""
    if not isinstance(value, str):
        return None
    raw = value.strip()
    if _ISO_DATE_RE.match(raw):
        return raw.replace("-", "")
    if _COMPACT_DATE_RE.match(raw):
        return raw
    return None


def plan_requires_v2_open_questions(
    repo_root: Optional[Union[str, Path]],
    plan_date: Optional[str],
) -> bool:
    """Return True iff ``plan_date`` is on or after the repository's ``open_questions_v2`` cutover.

    Fails open (returns False) when ``repo_root`` is None, ``plan_date`` is None or unparseable,
    the repository has no resolved ``open_questions_v2`` cutover date, or the normalized plan date
    is strictly earlier than the compact cutover date.
    """
    if repo_root is None or plan_date is None:
        return False
    normalized_plan_date = _normalize_compact_date(plan_date)
    if normalized_plan_date is None:
        return False
    from agent_workflows import config as _config

    try:
        cutover = _config.resolve_cutover_date(
            repo_root, "open_questions_v2", compact=True
        )
    except Exception:
        return False
    normalized_cutover = _normalize_compact_date(cutover)
    if normalized_cutover is None:
        return False
    return normalized_plan_date >= normalized_cutover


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


def parse_legacy_open_questions_full(text: str) -> List[Dict[str, Any]]:
    """Parse full legacy Markdown ``### OQ-`` / ``### RQ-`` entries for ``aw migrate questions``.

    Shares the exact section, heading, status, and fail-closed blocking rules of
    :func:`parse_legacy_open_questions` (including numbered ``## <N>. Open questions`` and
    ``## Resolved questions`` headings). Parses multiline indented continuations on structured
    ``- <Field>:`` bullets and excludes those structured metadata bullets from ``body_prose``
    so migrated ``subject_and_purpose`` payloads do not duplicate structured fields.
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

    from agent_workflows import ipd_schema as _ipd_schema

    deduped: Dict[str, Dict[str, Any]] = {}
    in_section = False
    cur_qid: Optional[str] = None
    cur_heading = ""
    cur_status = "open"
    cur_explicit_status = False
    cur_raw_blocking: Optional[str] = None
    field_lines: Dict[str, List[str]] = {}
    body_lines: List[str] = []
    active_field: Optional[str] = None
    active_indent = 0
    pending_blanks: List[str] = []

    def _join_field(key: str, sep: str = "\n") -> str:
        lines = field_lines.get(key)
        if not lines:
            return ""
        return sep.join(lines).strip()

    def _flush() -> None:
        nonlocal \
            cur_qid, \
            cur_heading, \
            cur_status, \
            cur_explicit_status, \
            cur_raw_blocking, \
            field_lines, \
            body_lines, \
            active_field, \
            active_indent, \
            pending_blanks
        if cur_qid is not None:
            blocking = cur_raw_blocking != "no"
            owner = _join_field("owner")
            rationale = _join_field("rationale")
            carrier_declined = _join_field("carrier_declined")
            entry_warnings: List[str] = []

            raw_finding = _join_field("finding", sep=" ")
            finding_ids: List[str] = []
            seen_findings: set[str] = set()
            if raw_finding:
                for token in _FINDING_SPLIT_RE.split(raw_finding):
                    tok = token.strip().strip(".`")
                    if tok and tok not in seen_findings:
                        seen_findings.add(tok)
                        finding_ids.append(tok)

            raw_carrier = _join_field("carrier", sep=", ")
            good_carriers, bad_carriers = _ipd_schema.parse_carrier_ids(raw_carrier)
            if bad_carriers:
                entry_warnings.append(
                    f"ignored malformed Carrier token(s): {', '.join(bad_carriers)}"
                )

            raw_carrier_ev = _join_field("carrier_evidence", sep=" ")
            carrier_evidence = ""
            if raw_carrier_ev:
                unquoted_ev = raw_carrier_ev.strip().strip("`").strip()
                if unquoted_ev:
                    ev_violations: List[str] = []
                    cleaned_ev = _qschema._validate_carrier_evidence(
                        unquoted_ev, ev_violations
                    )
                    if cleaned_ev is not None and not ev_violations:
                        carrier_evidence = cleaned_ev
                    else:
                        entry_warnings.append(
                            "omitted invalid Carrier-Evidence "
                            f"({'; '.join(ev_violations) or 'invalid path'})"
                        )

            body_prose = "\n".join(body_lines).strip()
            deduped[cur_qid] = {
                "qid": cur_qid,
                "heading": cur_heading,
                "body_prose": body_prose,
                "blocking": blocking,
                "status": cur_status,
                "owner": owner,
                "finding_ids": finding_ids,
                "carrier": list(good_carriers),
                "carrier_evidence": carrier_evidence,
                "carrier_declined": carrier_declined,
                "rationale": rationale,
                "warnings": entry_warnings,
            }

        cur_qid = None
        cur_heading = ""
        cur_status = "open"
        cur_explicit_status = False
        cur_raw_blocking = None
        field_lines = {}
        body_lines = []
        active_field = None
        active_indent = 0
        pending_blanks = []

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
                cur_heading = rest.strip()
                if cur_qid.upper().startswith("RQ-") or _LEGACY_RESOLVED_WORD_RE.search(
                    rest
                ):
                    cur_status = "resolved"
                else:
                    cur_status = "open"
                cur_explicit_status = False
            continue
        if cur_qid is None:
            continue

        stripped = line.strip()
        m_field = _LEGACY_STRUCTURED_BULLET_RE.match(stripped)
        if m_field:
            pending_blanks.clear()
            raw_label = m_field.group(1).strip().lower()
            raw_val = m_field.group(2).strip()
            if raw_label.startswith("resolution"):
                canon = "rationale"
            elif raw_label == "carrier-evidence":
                canon = "carrier_evidence"
            elif raw_label == "carrier-declined":
                canon = "carrier_declined"
            else:
                canon = raw_label
            active_field = canon
            active_indent = len(line) - len(line.lstrip(" \t"))
            field_lines.setdefault(canon, [])
            if raw_val:
                field_lines[canon].append(raw_val)

            if canon == "status" and not cur_explicit_status:
                m_s = _LEGACY_OQ_STATUS_RE.match(stripped)
                if m_s:
                    status_val = m_s.group(1).lower().strip("[]().,")
                    if status_val in ("resolved", "closed", "done", "answered"):
                        cur_status = "resolved"
                    elif status_val == "deferred":
                        cur_status = "deferred"
                    elif status_val in ("open", "pending", "unresolved"):
                        cur_status = "open"
                    cur_explicit_status = True
            elif canon == "blocking":
                if cur_raw_blocking is None:
                    cur_raw_blocking = raw_val.lower()
                if not cur_explicit_status and _LEGACY_OQ_BLOCKING_RESOLVED_RE.search(
                    line
                ):
                    cur_status = "resolved"
            elif canon == "rationale":
                if not cur_explicit_status and _LEGACY_OQ_RESOLUTION_RESOLVED_RE.search(
                    line
                ):
                    cur_status = "resolved"
            continue

        if active_field is not None:
            if not stripped:
                pending_blanks.append("")
                continue
            cur_indent = len(line) - len(line.lstrip(" \t"))
            if cur_indent > active_indent:
                if pending_blanks and field_lines.get(active_field):
                    field_lines[active_field].extend(pending_blanks)
                pending_blanks.clear()
                field_lines.setdefault(active_field, []).append(stripped)
                continue
            if body_lines and pending_blanks:
                body_lines.extend(pending_blanks)
            pending_blanks.clear()
            active_field = None

        body_lines.append(line)

    _flush()
    return list(deduped.values())


def _legacy_entries_from_text(
    text: str,
    *,
    parsed_open_questions: Optional[Sequence[Mapping[str, Any]]] = None,
) -> List[Dict[str, str]]:
    """Return legacy Markdown open-question dicts in ``ipd_lint.parse`` shape with ``format`` and ``heading``."""
    if not text:
        return []
    out: List[Dict[str, str]] = []
    raw_oqs: Sequence[Mapping[str, Any]]
    if parsed_open_questions is not None:
        raw_oqs = parsed_open_questions
    else:
        try:
            from agent_workflows import ipd_lint as _lint

            parsed = _lint.parse(text)
            raw_oqs = parsed.open_questions
        except Exception:
            raw_oqs = []

    if raw_oqs:
        lines = text.splitlines()
        for oq in raw_oqs:
            entry: Dict[str, str] = {str(k): str(v) for k, v in oq.items()}
            try:
                lno = int(entry.get("line", "0") or 0)
            except (TypeError, ValueError):
                lno = 0
            heading = (entry.get("heading") or "").strip()
            if not heading and 0 < lno <= len(lines):
                heading = lines[lno - 1].strip()
            entry["heading"] = heading
            entry["format"] = "legacy"
            out.append(entry)
        return out

    # Fallback for specs and backlog items whose legacy Markdown uses numbered H2 headings
    # (for example `## 10. Open questions`) or `### RQ-` headings.
    for row in parse_legacy_open_questions(text):
        out.append(
            {
                "id": str(row.get("qid") or ""),
                "line": "0",
                "Blocking": "yes" if row.get("blocking") else "no",
                "Status": str(row.get("status") or "open"),
                "Owner": str(row.get("owner") or ""),
                "Resolution or deferral rationale": "",
                "Finding": "",
                "Carrier": "",
                "Carrier-Evidence": "",
                "Carrier-Declined": "",
                "heading": str(row.get("summary") or ""),
                "format": "legacy",
            }
        )
    return out


def _resolve_artifact_id_for_oq(
    artifact_path: Optional[Union[str, Path]],
    text: str,
    *,
    artifact_id: Optional[str],
    ctx: Any,
    records_root: Path,
) -> Optional[str]:
    """Resolve the canonical artifact id from explicit id, text mirror/bullet, path, or metadata index."""
    if artifact_id is not None:
        cleaned = str(artifact_id).strip()
        if cleaned:
            return cleaned

    if text:
        mirror_id = _meta.read_mirror_id6(text)
        if mirror_id:
            return mirror_id
        loose_id = _meta.read_loose_id(text)
        if loose_id:
            return loose_id

    if artifact_path is not None:
        from agent_workflows import artifact_naming as _naming

        p = Path(artifact_path)
        parts = _naming.identity_parts(p.name)
        if parts and parts[3]:
            return parts[3]

        try:
            rel_candidates: List[str] = []
            try:
                rel_candidates.append(
                    p.resolve().relative_to(records_root.resolve()).as_posix()
                )
            except Exception:
                pass
            rel_candidates.append(str(artifact_path).replace("\\", "/"))
            with _meta.ephemeral_if_uninitialized():
                for cand in rel_candidates:
                    resolved_rel = _meta.resolve(cand, project_context=ctx)
                    if resolved_rel:
                        rparts = _naming.identity_parts(Path(resolved_rel).name)
                        if rparts and rparts[3]:
                            return rparts[3]
                        qres = _meta.query(path=resolved_rel, project_context=ctx)
                        if qres.rows and qres.rows[0].id6:
                            return str(qres.rows[0].id6)
        except Exception:
            pass

    return None


def _v2_rationale_text(status: str, resolution: Optional[Mapping[str, Any]]) -> str:
    """Format the non-empty resolution or deferral rationale text for a ``v2`` question."""
    if not resolution:
        return ""
    if status == "resolved":
        answer = str(resolution.get("answer") or "").strip()
        reason = str(resolution.get("reason") or "").strip()
        if answer and reason and reason != answer:
            return f"{answer}; {reason}"
        return answer or reason
    if status == "deferred":
        return str(resolution.get("defer_trigger") or "").strip()
    return ""


def _v2_record_to_gate_dict(
    qid: str,
    rec: QuestionRecord,
    *,
    source_path: str,
) -> Dict[str, str]:
    """Convert one replayed ``v2`` ``QuestionRecord`` into the shared gate dict shape."""
    state_entry = rec.state
    active_payload = rec.question
    status = str(state_entry.get("status") or "open")
    blocking = "yes" if bool(state_entry.get("blocking")) else "no"
    subj = str(active_payload.get("subject_and_purpose") or "")
    heading = next((ln.strip() for ln in subj.splitlines() if ln.strip()), "")
    finding_ids = [
        str(fid).strip()
        for fid in (active_payload.get("finding_ids") or ())
        if str(fid).strip()
    ]
    carriers = [
        str(cid).strip()
        for cid in (active_payload.get("carrier") or ())
        if str(cid).strip()
    ]
    return {
        "id": qid,
        "line": "0",
        "Blocking": blocking,
        "Status": status,
        "Owner": str(active_payload.get("owner") or ""),
        "Resolution or deferral rationale": _v2_rationale_text(status, rec.resolution),
        "Finding": ", ".join(finding_ids),
        "Carrier": ", ".join(carriers),
        "Carrier-Evidence": str(active_payload.get("carrier_evidence") or ""),
        "Carrier-Declined": str(active_payload.get("carrier_declined") or ""),
        "heading": heading,
        "format": "v2",
        "source_path": source_path,
    }


def unified_open_questions(
    repo_root: Optional[Union[str, Path]],
    artifact_path: Optional[Union[str, Path]],
    text: str,
    *,
    artifact_id: Optional[str] = None,
    project_context: Any = None,
    parsed_open_questions: Optional[Sequence[Mapping[str, Any]]] = None,
) -> List[Dict[str, str]]:
    """Return unified ``v2`` (metadata-log) and ``legacy`` (Markdown) open questions for an artifact.

    Returns dicts in the shape ``ipd_lint.parse(...).open_questions`` produces today, plus
    ``format`` (``"v2"`` or ``"legacy"``), ``heading``, and (for ``v2``) ``source_path``
    (the repo-relative metadata log path). A ``v2`` entry replaces a ``legacy`` entry sharing
    the same ``qid``. Never raises when ``repo_root`` or the metadata log is absent.
    """
    legacy_entries = _legacy_entries_from_text(
        text or "",
        parsed_open_questions=parsed_open_questions,
    )
    if repo_root is None and project_context is None:
        return legacy_entries

    try:
        eff_repo = (
            Path(repo_root)
            if repo_root is not None
            else Path(getattr(project_context, "repo_root", "."))
        )
        ctx = _resolve_context(eff_repo, project_context)
        records_root = Path(ctx.logical_roots["records"])
    except Exception:
        return legacy_entries

    art_id = _resolve_artifact_id_for_oq(
        artifact_path,
        text or "",
        artifact_id=artifact_id,
        ctx=ctx,
        records_root=records_root,
    )
    if not art_id:
        return legacy_entries

    log_abs = records_root / "meta" / f"{art_id}.jsonl"
    if not log_abs.is_file():
        return legacy_entries

    from agent_workflows import agent_schema as _agent_schema

    default_source_path = _agent_schema.normalize_repo_path(log_abs, eff_repo)

    v2_qids: List[str] = []
    source_paths_by_qid: Dict[str, str] = {}
    fallback_records: Optional[Dict[str, QuestionRecord]] = None

    try:
        with _meta.ephemeral_if_uninitialized():
            rows = _meta.open_question_rows(
                artifact_id=art_id,
                fmt="v2",
                project_context=ctx,
            )
        for row in rows:
            qid = str(row.get("qid") or "").strip()
            if not qid:
                continue
            v2_qids.append(qid)
            raw_sp = str(row.get("source_path") or "").strip()
            source_paths_by_qid[qid] = (
                _agent_schema.normalize_repo_path(raw_sp, eff_repo)
                if raw_sp
                else default_source_path
            )
    except Exception:
        try:
            with _meta.ephemeral_if_uninitialized():
                events = _meta.history(art_id, project_context=ctx)
            fallback_records = _replay_oq_history(events)
            v2_qids = sorted(fallback_records.keys())
            for qid in v2_qids:
                source_paths_by_qid[qid] = default_source_path
        except Exception:
            return legacy_entries

    if not v2_qids:
        return legacy_entries

    v2_entries: List[Dict[str, str]] = []
    for qid in v2_qids:
        rec: Optional[QuestionRecord] = None
        if fallback_records is not None:
            rec = fallback_records.get(qid)
        else:
            try:
                with _meta.ephemeral_if_uninitialized():
                    rec = load_question_record(
                        eff_repo, art_id, qid, project_context=ctx
                    )
            except Exception:
                rec = None
        if rec is None:
            continue
        v2_entries.append(
            _v2_record_to_gate_dict(
                qid,
                rec,
                source_path=source_paths_by_qid.get(qid, default_source_path),
            )
        )

    if not v2_entries:
        return legacy_entries

    v2_by_qid = {entry["id"]: entry for entry in v2_entries}
    merged: List[Dict[str, str]] = []
    emitted_v2: set[str] = set()
    for leg in legacy_entries:
        qid = str(leg.get("id") or "")
        if qid in v2_by_qid:
            if qid not in emitted_v2:
                merged.append(v2_by_qid[qid])
                emitted_v2.add(qid)
        else:
            merged.append(leg)
    for entry in v2_entries:
        qid = str(entry.get("id") or "")
        if qid not in emitted_v2:
            merged.append(entry)
            emitted_v2.add(qid)
    return merged
