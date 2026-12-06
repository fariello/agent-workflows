"""Per-run question and answer inbox through one shared answer writer.

Spec 21bis-mex58 R9.1, R9.2, R4a.1, R5.4, R5.6 (qchan-03 19niq-dom55).
Provides durable per-question files under ``questions/<qid>.json``, guarded answers under
``answers/<qid>.json``, status transitions (open -> answered | stale), projection rendering
to ``open-questions.md``, and atomic concurrency controls.
"""

from __future__ import annotations

import json
import os
import re
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, NamedTuple, Optional, Sequence

from filelock import FileLock

from agent_workflows import question_schema, set_records

# Run-scoped question id grammar (defined once in question_schema.RUN_QID_PATTERN):
# e.g. '01-19niq-dom55-a1-q1', '04-57xaf-ruv70-a2-cache_size', '01-43bim-tox82-a1-topic'
QID_PATTERN = question_schema.RUN_QID_PATTERN
QID_RE = question_schema.RUN_QID_RE

QUESTION_SCHEMA_V1 = "aw.question/v1"
QUESTION_SCHEMA = question_schema.QUESTION_SCHEMA_V2
ANSWER_SCHEMA = "aw.answer/v1"

QUESTION_STATUS_OPEN = "open"
QUESTION_STATUS_ANSWERED = "answered"
QUESTION_STATUS_STALE = "stale"
VALID_QUESTION_STATUSES = frozenset(
    (QUESTION_STATUS_OPEN, QUESTION_STATUS_ANSWERED, QUESTION_STATUS_STALE)
)

MAX_ANSWER_LENGTH = 4000
MAX_CHANNEL_LENGTH = 200
MAX_SENDER_LENGTH = 200


question_fingerprint_v2 = question_schema.question_fingerprint_v2


def question_fingerprint(text: str, options: Any = None) -> str:
    """Compute question fingerprint using shared implementation.

    Extracts option label strings when ``options`` contains ``aw.question/v2``
    option mappings so v1 string lists and v2 object lists yield identical
    fingerprints while preserving delegation to ``runner_shared.question_fingerprint``.
    """
    from agent_workflows import runner_shared

    normalized_options = options
    if (
        isinstance(options, Sequence)
        and not isinstance(options, (str, bytes))
        and any(isinstance(opt, Mapping) for opt in options)
    ):
        normalized_options = question_schema.option_labels({"options": options})
    return runner_shared.question_fingerprint(text, normalized_options)


class AnswerResult(NamedTuple):
    """Result of attempting to write an answer to a question."""

    status: str  # "recorded", "already", "rejected"
    reason: str
    path: Optional[Path] = None
    answer: Optional[dict[str, Any]] = None

    @property
    def recorded(self) -> bool:
        return self.status == "recorded"

    @property
    def already(self) -> bool:
        return self.status == "already"

    @property
    def rejected(self) -> bool:
        return self.status == "rejected"


class QuestionGroupMember(dict):
    """A member question in a QuestionGroup."""

    def __init__(
        self,
        question_id: str,
        artifact_id6: str,
        action: str,
        artifact_hash: str,
        position: int = 0,
        **extra: Any,
    ) -> None:
        super().__init__(
            question_id=question_id,
            artifact_id6=artifact_id6,
            action=action,
            artifact_hash=artifact_hash,
            position=position,
            **extra,
        )

    @property
    def question_id(self) -> str:
        return self["question_id"]

    @property
    def artifact_id6(self) -> str:
        return self["artifact_id6"]

    @property
    def action(self) -> str:
        return self["action"]

    @property
    def artifact_hash(self) -> str:
        return self["artifact_hash"]

    @property
    def position(self) -> int:
        return self.get("position", 0)

    @property
    def raw(self) -> dict[str, Any]:
        val = self.get("raw")
        return val if isinstance(val, dict) else self

    @property
    def blocking(self) -> bool:
        return bool(self.get("blocking", True))


class QuestionGroup:
    """A deduplicated group of questions sharing a fingerprint and collision guard."""

    def __init__(
        self,
        group_id: str,
        fingerprint: str,
        text: str,
        options: list[str] | None,
        allow_free_text: bool,
        members: list[Any],
        unblock_count: int = 0,
        option_details: list[str] | None = None,
        recommendation: str | None = None,
        recommendation_strength: str | None = None,
        uncertainty: str | None = None,
        evidence: list[str] | None = None,
        *,
        subject_and_purpose: str | None = None,
        question_kind: str | None = None,
        options_v2: list[dict[str, str]] | None = None,
        recommendation_obj: dict[str, Any] | None = None,
        recommendation_absence_reason: str | None = None,
        set_id: str = "",
        schema: str = QUESTION_SCHEMA_V1,
    ) -> None:
        self.group_id = group_id
        self.fingerprint = fingerprint
        self.subject_and_purpose = (
            subject_and_purpose if subject_and_purpose is not None else text
        )
        self.text = text if text else self.subject_and_purpose
        self.options = options
        self.allow_free_text = allow_free_text
        self.members = [
            m if isinstance(m, QuestionGroupMember) else QuestionGroupMember(**m)
            for m in members
        ]
        self.unblock_count = unblock_count
        self.option_details = list(option_details) if option_details else None
        self.recommendation = recommendation or None
        self.recommendation_strength = recommendation_strength or None
        self.uncertainty = uncertainty or None
        self.evidence = list(evidence) if evidence else []
        self.question_kind = (
            question_kind
            if question_kind is not None
            else ("choice" if options else "free_text")
        )
        self.options_v2: list[dict[str, str]] = (
            [dict(o) for o in options_v2] if options_v2 else []
        )
        self.recommendation_obj: dict[str, Any] | None = (
            dict(recommendation_obj)
            if isinstance(recommendation_obj, Mapping)
            else None
        )
        self.recommendation_absence_reason: str | None = (
            recommendation_absence_reason or None
        )
        self.set_id = str(set_id or "")
        self.schema = str(schema or QUESTION_SCHEMA_V1)

    @property
    def raisers(self) -> list[str]:
        return sorted({m.artifact_id6 for m in self.members if m.artifact_id6})

    @property
    def member_count(self) -> int:
        return len(self.members)

    @property
    def oq_id(self) -> str:
        return self.members[0].question_id if self.members else ""

    @property
    def heading(self) -> str:
        return self.text

    @property
    def artifact_id6(self) -> str:
        return self.members[0].artifact_id6 if self.members else ""

    @property
    def blocking(self) -> bool:
        return any(m.blocking for m in self.members)

    def __getitem__(self, key: str) -> Any:
        return getattr(self, key)

    def get(self, key: str, default: Any = None) -> Any:
        return getattr(self, key, default)

    def __repr__(self) -> str:
        return (
            f"QuestionGroup(group_id={self.group_id!r}, "
            f"members={len(self.members)}, unblock_count={self.unblock_count})"
        )


def format_question_group_for_terminal(group: Any) -> str:
    """Render a QuestionGroup with all askme context (options, details, recommendation, uncertainty, evidence)."""
    from agent_workflows import term

    lines: list[str] = [term.strip_ansi(str(getattr(group, "text", "") or ""))]
    opts = getattr(group, "options", None) or []
    opt_details = getattr(group, "option_details", None) or []
    if opts:
        lines.append("")
        lines.append("Options:")
        for idx, opt in enumerate(opts, 1):
            lines.append(f"  {idx}. {term.strip_ansi(str(opt))}")
            if idx - 1 < len(opt_details) and str(opt_details[idx - 1]).strip():
                lines.append(
                    f"     {term.strip_ansi(str(opt_details[idx - 1]).strip())}"
                )

    rec = getattr(group, "recommendation", None)
    rec_str = getattr(group, "recommendation_strength", None)
    if rec:
        strength_lbl = f" ({term.strip_ansi(str(rec_str))})" if rec_str else ""
        lines.append("")
        lines.append(f"Recommendation{strength_lbl}: {term.strip_ansi(str(rec))}")

    unc = getattr(group, "uncertainty", None)
    if unc:
        lines.append(f"Uncertainty: {term.strip_ansi(str(unc))}")

    ev_list = getattr(group, "evidence", None) or []
    if ev_list:
        lines.append("")
        lines.append("Evidence:")
        for ev in ev_list:
            ev_clean = term.strip_ansi(str(ev)).strip()
            if ev_clean:
                lines.append(f"  - {ev_clean}")

    return "\n".join(lines)


class GroupAnswerResult(NamedTuple):
    """Result of writing an answer to a question group."""

    status: str  # "recorded", "already", "rejected"
    reason: str
    group_id: str
    results: dict[str, AnswerResult]
    applied_to: list[dict[str, str]]

    @property
    def recorded(self) -> bool:
        return self.status == "recorded"

    @property
    def already(self) -> bool:
        return self.status == "already"

    @property
    def rejected(self) -> bool:
        return self.status == "rejected"

    @property
    def recorded_count(self) -> int:
        return sum(1 for r in self.results.values() if r.recorded)

    @property
    def already_count(self) -> int:
        return sum(1 for r in self.results.values() if r.already)

    @property
    def refused_count(self) -> int:
        return sum(1 for r in self.results.values() if not r.recorded and not r.already)

    @property
    def refused_reasons(self) -> list[str]:
        return [
            r.reason
            for r in self.results.values()
            if not r.recorded and not r.already and r.reason
        ]


def utc_now() -> str:
    """Current UTC timestamp in ISO 8601 format."""
    return datetime.now(timezone.utc).isoformat()


def is_valid_qid(qid: str) -> bool:
    """Check whether a question ID matches the run-scoped grammar."""
    return bool(isinstance(qid, str) and QID_RE.match(qid))


def validate_qid(qid: str) -> None:
    """Raise ValueError if a question ID does not match the run-scoped grammar."""
    if not is_valid_qid(qid):
        raise ValueError(f"Invalid question_id {qid!r}; must match {QID_PATTERN}")


def resolve_question_path(run_dir: Path, qid: str) -> Path:
    """Resolve a question file path, verifying it stays within questions/."""
    validate_qid(qid)
    questions_dir = (run_dir / "questions").resolve()
    target = (questions_dir / f"{qid}.json").resolve()
    if target.parent != questions_dir:
        raise ValueError(f"Path traversal detected in question_id {qid!r}")
    return target


def resolve_answer_path(run_dir: Path, qid: str) -> Path:
    """Resolve an answer file path, verifying it stays within answers/."""
    validate_qid(qid)
    answers_dir = (run_dir / "answers").resolve()
    target = (answers_dir / f"{qid}.json").resolve()
    if target.parent != answers_dir:
        raise ValueError(f"Path traversal detected in question_id {qid!r}")
    return target


_has_disallowed_control_chars = question_schema.has_disallowed_control_chars


def _append_jsonl(path: Path, payload: Mapping[str, Any]) -> None:
    """Append a JSON line with fsync."""
    from agent_workflows import runner_shared

    runner_shared.append_jsonl(path, payload)


_READ_QUESTION_V2_ENVELOPE_KEYS: tuple[str, ...] = (
    "question_id",
    "run_id",
    "artifact_id6",
    "artifact_path",
    "artifact_hash",
    "fingerprint",
    "action",
    "created_at",
    "status",
    "oq_id",
    "format",
    "position",
)

_V2_CONTENT_KEYS: tuple[str, ...] = (
    "question_kind",
    "subject_and_purpose",
    "evidence",
    "evidence_none_reason",
    "options",
    "recommendation",
    "recommendation_strength",
    "recommendation_absence_reason",
    "uncertainty",
    "blocking",
    "allow_free_text",
    "owner",
    "finding_ids",
    "carrier",
    "carrier_evidence",
    "carrier_declined",
)


def read_question_v2(record: Mapping[str, Any]) -> dict[str, Any]:
    """Return an ``aw.question/v2`` dict for a stored v2 or legacy v1 run-inbox record.

    Returns a copy unchanged when ``record.get("schema") == QUESTION_SCHEMA``.
    Otherwise normalizes the legacy v1 record via ``question_schema.normalize_v1_question``
    and merges the run-envelope keys. Never raises on a v1 record.
    """
    if not isinstance(record, Mapping):
        raise TypeError("record must be a mapping")
    if record.get("schema") == QUESTION_SCHEMA:
        return dict(record)
    normalized = question_schema.normalize_v1_question(record)
    for key in _READ_QUESTION_V2_ENVELOPE_KEYS:
        if key in record:
            normalized[key] = record[key]
    return normalized


def write_question(
    run_dir: Path | str,
    item: Mapping[str, Any],
    question: Mapping[str, Any],
    *,
    attempt: int | None = None,
    repo: Path | None = None,
) -> Path:
    """Write ``questions/<qid>.json`` in ``aw.question/v2`` at park time (spec 95cah-bic45 R-02).

    Accepts both v2 payloads and legacy v1 caller dicts (normalizing genuine v1 dicts
    first via ``question_schema.normalize_v1_question``). Validates the assembled payload
    through ``question_schema.validate_question_v2(payload, scope="run")`` BEFORE creating
    any temp file or calling ``os.link``; raises ``ValueError`` listing every violation if
    invalid, leaving ``questions/`` untouched.

    Uses O_EXCL semantics: creates a temp file then links it to the final name.
    If the question file already exists, ``FileExistsError`` is raised and the original
    file remains untouched.
    """
    from agent_workflows import runner_shared

    run_dir = Path(run_dir).resolve()
    questions_dir = run_dir / "questions"

    position = int(item.get("position", 1))
    id6 = str(item.get("id6") or "").strip().lower()

    if attempt is not None:
        attempt_val = int(attempt)
    elif item.get("current_attempt"):
        attempt_val = int(item["current_attempt"])
    elif (
        item.get("attempts")
        and isinstance(item["attempts"], (list, tuple))
        and len(item["attempts"]) > 0
    ):
        last_att = item["attempts"][-1]
        if isinstance(last_att, Mapping) and "number" in last_att:
            attempt_val = int(last_att["number"])
        else:
            attempt_val = len(item["attempts"])
    else:
        attempt_val = 1

    worker_qid = str(question.get("qid") or question.get("question_id") or "").strip()
    if is_valid_qid(worker_qid):
        qid = worker_qid
    else:
        qid = f"{position:02d}-{id6}-a{attempt_val}-{worker_qid}"

    target_file = resolve_question_path(run_dir, qid)

    # Resolve repo if not provided
    if repo is None:
        if "repo" in item and item["repo"]:
            repo = Path(item["repo"]).resolve()
        else:
            from agent_workflows import project_context as _pc

            owner = _pc.record_owner_root(run_dir)
            if owner is not None and owner.is_dir():
                repo = owner.resolve()
            if repo is None:
                cfg = item.get("configured_file")
                if cfg and Path(cfg).is_absolute():
                    owner_cfg = _pc.record_owner_root(Path(cfg))
                    if owner_cfg is not None and owner_cfg.is_dir():
                        repo = owner_cfg.resolve()
            if repo is None:
                cur = run_dir
                while cur.parent != cur:
                    if (cur / ".git").exists() or (cur / ".aw").is_dir():
                        repo = cur
                        break
                    cur = cur.parent
            if repo is None:
                cfg = item.get("configured_file")
                if cfg and Path(cfg).is_absolute():
                    cur = Path(cfg).parent
                    while cur.parent != cur:
                        if (cur / ".git").exists() or (cur / ".aw").is_dir():
                            repo = cur
                            break
                        cur = cur.parent
            if repo is None:
                repo = Path.cwd().resolve()

    # Resolve artifact path and hash against main checkout
    art_path: Path | None = None
    if "artifact_path" in item and item["artifact_path"]:
        cand = Path(item["artifact_path"])
        if not cand.is_absolute() and repo:
            cand = repo / cand
        if cand.is_file():
            art_path = cand.resolve()
    if art_path is None:
        try:
            art_path = runner_shared.queue_artifact_path(repo, item)
        except Exception:
            cfg = item.get("configured_file")
            if cfg:
                p_cfg = Path(cfg)
                if not p_cfg.is_absolute() and repo:
                    p_cfg = repo / p_cfg
                if p_cfg.is_file():
                    art_path = p_cfg.resolve()
            if art_path is None:
                raise

    try:
        rel_art_path = art_path.relative_to(repo).as_posix()
    except ValueError:
        rel_art_path = str(art_path)

    if question.get("artifact_hash"):
        artifact_hash = str(question["artifact_hash"])
    else:
        artifact_hash = runner_shared.sha256_file(art_path)

    run_id = str(item.get("run_id") or run_dir.name)
    action = str(question.get("action") or item.get("action", "execute"))
    created_at = str(question.get("created_at") or utc_now())

    # Normalize genuine legacy v1 caller dicts; pass v2 (or explicit non-v1 schema) directly.
    raw_schema = question.get("schema")
    if (
        raw_schema in (None, QUESTION_SCHEMA_V1)
        and "subject_and_purpose" not in question
        and "text" in question
    ):
        source: dict[str, Any] = question_schema.normalize_v1_question(question)
    else:
        source = dict(question)

    raw_set_id = source.get("set_id")
    if raw_set_id is not None and not isinstance(raw_set_id, str):
        effective_set_id: Any = raw_set_id
    else:
        effective_set_id = (
            str(raw_set_id)
            if raw_set_id
            else str(item.get("set") or item.get("setid") or "")
        )

    payload: dict[str, Any] = {
        "schema": source["schema"] if "schema" in source else QUESTION_SCHEMA,
        "qid": qid,
        "question_id": qid,
        "artifact_id": id6,
        "artifact_id6": id6,
        "set_id": effective_set_id,
        "run_id": run_id,
        "artifact_path": rel_art_path,
        "artifact_hash": artifact_hash,
        "action": action,
        "created_at": created_at,
        "status": QUESTION_STATUS_OPEN,
    }
    for key in _V2_CONTENT_KEYS:
        if key in source:
            payload[key] = source[key]
    if question.get("fingerprint"):
        payload["fingerprint"] = str(question["fingerprint"])
    if question.get("oq_id"):
        payload["oq_id"] = str(question["oq_id"])
    if question.get("format"):
        payload["format"] = str(question["format"])

    verdict = question_schema.validate_question_v2(payload, scope="run")
    if not verdict.ok or verdict.clean is None:
        raise ValueError(
            "Invalid aw.question/v2 payload: " + "; ".join(verdict.violations)
        )

    final_payload = dict(verdict.clean)
    final_payload["artifact_id6"] = id6
    if not final_payload.get("fingerprint"):
        final_payload["fingerprint"] = question_fingerprint(
            final_payload["subject_and_purpose"],
            final_payload["options"],
        )

    questions_dir.mkdir(parents=True, exist_ok=True)
    # Write temp file and link atomically with O_EXCL semantics
    tmp_path = questions_dir / f".tmp_{qid}_{os.getpid()}_{time.time_ns()}"
    try:
        with tmp_path.open("w", encoding="utf-8") as handle:
            handle.write(json.dumps(final_payload, indent=2) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.link(str(tmp_path), str(target_file))
    finally:
        if tmp_path.exists():
            tmp_path.unlink()

    return target_file


def read_questions(
    run_dir: Path | str,
    *,
    status: str | None = None,
) -> list[dict[str, Any]]:
    """Read questions from questions/, optionally filtered by status."""
    run_dir = Path(run_dir)
    questions_dir = run_dir / "questions"
    if not questions_dir.is_dir():
        return []
    res: list[dict[str, Any]] = []
    for p in sorted(questions_dir.glob("*.json")):
        if p.name.startswith("."):
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                if status is None or data.get("status") == status:
                    res.append(data)
        except Exception:
            pass
    return res


def read_open_questions(run_dir: Path | str) -> list[dict[str, Any]]:
    """Read all questions with status 'open' from questions/."""
    return read_questions(run_dir, status=QUESTION_STATUS_OPEN)


def read_question(run_dir: Path | str, qid: str) -> dict[str, Any] | None:
    """Read a specific question file by qid."""
    try:
        p = resolve_question_path(Path(run_dir), qid)
    except ValueError:
        return None
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def read_answers(run_dir: Path | str) -> list[dict[str, Any]]:
    """Read all answer files from answers/."""
    run_dir = Path(run_dir)
    answers_dir = run_dir / "answers"
    if not answers_dir.is_dir():
        return []
    res: list[dict[str, Any]] = []
    for p in sorted(answers_dir.glob("*.json")):
        if p.name.startswith("."):
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                res.append(data)
        except Exception:
            pass
    return res


def read_answer(run_dir: Path | str, qid: str) -> dict[str, Any] | None:
    """Read a specific answer file by qid."""
    try:
        p = resolve_answer_path(Path(run_dir), qid)
    except ValueError:
        return None
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def _record_rejection(
    run_dir: Path,
    qid: str,
    reason: str,
    actor: str,
    channel: str,
    sender: str,
    answer: Any,
    choice: Any,
    *,
    status: str = "rejected",
) -> None:
    """Record an answer rejection or duplicate attempt to answers/<qid>.rejected.jsonl and events.jsonl."""
    answers_dir = run_dir / "answers"
    answers_dir.mkdir(parents=True, exist_ok=True)
    rej_file = answers_dir / f"{qid}.rejected.jsonl"
    rejection_entry = {
        "at": utc_now(),
        "question_id": qid,
        "status": status,
        "reason": reason,
        "actor": actor,
        "channel": channel,
        "sender": sender,
        "answer": answer,
        "choice": choice,
    }
    _append_jsonl(rej_file, rejection_entry)
    if status == "rejected":
        _append_jsonl(
            run_dir / "events.jsonl",
            {
                "at": utc_now(),
                "event": "answer-rejected",
                "question_id": qid,
                "reason": reason,
                "actor": actor,
                "channel": channel,
                "sender": sender,
            },
        )


def _is_answer_consumed(run_dir: Path, qid: str) -> bool:
    """Return True if events.jsonl already contains an answer-consumed event for qid."""
    events_file = run_dir / "events.jsonl"
    if not events_file.is_file():
        return False
    try:
        with events_file.open("r", encoding="utf-8") as handle:
            for raw_line in handle:
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    ev = json.loads(line)
                except Exception:
                    continue
                if (
                    isinstance(ev, dict)
                    and ev.get("event") == "answer-consumed"
                    and ev.get("question_id") == qid
                ):
                    return True
    except OSError:
        return False
    return False


def write_answer(
    run_dir: Path | str,
    qid: str,
    *,
    answer: str | None = None,
    choice: int | None = None,
    channel: str,
    sender: str,
    actor: str,
    applied_to: list[dict[str, Any]] | None = None,
    replace: bool = False,
) -> AnswerResult:
    """Write answers/<qid>.json as the ONLY answer writer (spec 21bis-mex58 R9.2, E-02).

    Enforces:
    - qid matching QID_RE and residing inside questions/
    - question exists and has status 'open'
    - actor == 'human' (RL-E051)
    - choice valid within question options
    - free text permitted only when allow_free_text is true
    - length limits: answer <= 4000, channel/sender <= 200
    - control character rejection (only newline and tab allowed)
    - per-question lock (default replace=False preserves first-answer-wins with
      status 'already'; explicit replace=True atomically overwrites an unconsumed
      open answer and records an 'answer-replaced' audit event, refusing if status
      is not 'open' or 'answer-consumed' is already logged)
    - atomic write
    - events.jsonl ledger records (human_answer, question_disposition)
    - projection update
    """
    run_dir = Path(run_dir).resolve()

    # 1. Validate qid grammar and path
    if not is_valid_qid(qid):
        return AnswerResult(
            status="rejected",
            reason=f"malformed question_id: {qid!r}",
        )
    questions_dir = (run_dir / "questions").resolve()
    q_file = (questions_dir / f"{qid}.json").resolve()
    if q_file.parent != questions_dir:
        return AnswerResult(
            status="rejected",
            reason=f"malformed question_id: traversal detected in {qid!r}",
        )
    if not q_file.is_file():
        return AnswerResult(
            status="rejected",
            reason=f"unknown question_id: {qid!r} not found in questions/",
        )

    # 2. Check actor == 'human' (RL-E051)
    if actor != "human":
        reason = (
            f"RL-E051: human_answer must be authored by the 'human' role, got {actor!r}"
        )
        _record_rejection(run_dir, qid, reason, actor, channel, sender, answer, choice)
        return AnswerResult(status="rejected", reason=reason)

    # 3. Read question data
    try:
        q_data = json.loads(q_file.read_text(encoding="utf-8"))
    except Exception as exc:
        reason = f"failed to read question file: {exc}"
        _record_rejection(run_dir, qid, reason, actor, channel, sender, answer, choice)
        return AnswerResult(status="rejected", reason=reason)

    # 4. Check question status is open
    q_status = q_data.get("status")
    if q_status != QUESTION_STATUS_OPEN:
        reason = f"question status is not open: {q_status!r}"
        _record_rejection(run_dir, qid, reason, actor, channel, sender, answer, choice)
        return AnswerResult(status="rejected", reason=reason)

    # 5. Validate choice and allow_free_text
    opt_labels = question_schema.option_labels(q_data)
    allow_free_text = q_data.get("allow_free_text", True)

    effective_answer = answer
    if choice is not None:
        if isinstance(choice, bool) or not isinstance(choice, int):
            reason = f"choice must be an integer index, got {type(choice).__name__}"
            _record_rejection(
                run_dir, qid, reason, actor, channel, sender, answer, choice
            )
            return AnswerResult(status="rejected", reason=reason)
        if not (0 <= choice < len(opt_labels)):
            reason = f"choice index {choice} outside options (count: {len(opt_labels)})"
            _record_rejection(
                run_dir, qid, reason, actor, channel, sender, answer, choice
            )
            return AnswerResult(status="rejected", reason=reason)
        if effective_answer is None or not str(effective_answer).strip():
            effective_answer = opt_labels[choice]
    else:
        if not allow_free_text:
            reason = "free-text answer not allowed when allow_free_text is false"
            _record_rejection(
                run_dir, qid, reason, actor, channel, sender, answer, choice
            )
            return AnswerResult(status="rejected", reason=reason)
        if effective_answer is None or not str(effective_answer).strip():
            reason = "answer text required when no choice is provided"
            _record_rejection(
                run_dir, qid, reason, actor, channel, sender, answer, choice
            )
            return AnswerResult(status="rejected", reason=reason)

    # 6. Validate length bounds and control characters
    str_answer = str(effective_answer)
    if len(str_answer) > MAX_ANSWER_LENGTH:
        reason = (
            f"answer length {len(str_answer)} exceeds {MAX_ANSWER_LENGTH} characters"
        )
        _record_rejection(run_dir, qid, reason, actor, channel, sender, answer, choice)
        return AnswerResult(status="rejected", reason=reason)
    if _has_disallowed_control_chars(str_answer):
        reason = "answer contains disallowed control characters"
        _record_rejection(run_dir, qid, reason, actor, channel, sender, answer, choice)
        return AnswerResult(status="rejected", reason=reason)

    str_channel = str(channel)
    if not str_channel or len(str_channel) > MAX_CHANNEL_LENGTH:
        reason = f"channel length must be 1..{MAX_CHANNEL_LENGTH} characters"
        _record_rejection(run_dir, qid, reason, actor, channel, sender, answer, choice)
        return AnswerResult(status="rejected", reason=reason)
    if _has_disallowed_control_chars(str_channel):
        reason = "channel contains disallowed control characters"
        _record_rejection(run_dir, qid, reason, actor, channel, sender, answer, choice)
        return AnswerResult(status="rejected", reason=reason)

    str_sender = str(sender)
    if not str_sender or len(str_sender) > MAX_SENDER_LENGTH:
        reason = f"sender length must be 1..{MAX_SENDER_LENGTH} characters"
        _record_rejection(run_dir, qid, reason, actor, channel, sender, answer, choice)
        return AnswerResult(status="rejected", reason=reason)
    if _has_disallowed_control_chars(str_sender):
        reason = "sender contains disallowed control characters"
        _record_rejection(run_dir, qid, reason, actor, channel, sender, answer, choice)
        return AnswerResult(status="rejected", reason=reason)

    # 7. Acquire per-question lock on answers/<qid>.lock
    answers_dir = run_dir / "answers"
    answers_dir.mkdir(parents=True, exist_ok=True)
    lock_file = answers_dir / f"{qid}.lock"

    with FileLock(str(lock_file)):
        # Re-check question status inside the lock before inspecting answers/<qid>.json
        try:
            q_data_locked = json.loads(q_file.read_text(encoding="utf-8"))
        except Exception as exc:
            reason = f"failed to read question file: {exc}"
            _record_rejection(
                run_dir, qid, reason, actor, channel, sender, answer, choice
            )
            return AnswerResult(status="rejected", reason=reason)

        if q_data_locked.get("status") != QUESTION_STATUS_OPEN:
            reason = f"question status is not open: {q_data_locked.get('status')!r}"
            _record_rejection(
                run_dir, qid, reason, actor, channel, sender, answer, choice
            )
            return AnswerResult(status="rejected", reason=reason)

        ans_file = answers_dir / f"{qid}.json"
        replacing = False
        existing_answer: dict[str, Any] | None = None
        if ans_file.exists():
            if not replace:
                _record_rejection(
                    run_dir,
                    qid,
                    "already answered",
                    actor,
                    channel,
                    sender,
                    answer,
                    choice,
                    status="already",
                )
                return AnswerResult(
                    status="already",
                    reason="already answered",
                    path=ans_file,
                )
            if _is_answer_consumed(run_dir, qid):
                reason = f"answer already consumed for question_id: {qid!r}"
                _record_rejection(
                    run_dir, qid, reason, actor, channel, sender, answer, choice
                )
                return AnswerResult(status="rejected", reason=reason)
            replacing = True
            try:
                raw_prev = json.loads(ans_file.read_text(encoding="utf-8"))
                if isinstance(raw_prev, dict):
                    existing_answer = raw_prev
            except Exception:
                existing_answer = {}

        artifact_hash = str(q_data_locked.get("artifact_hash", ""))
        answered_at = utc_now()
        effective_applied_to = applied_to
        if effective_applied_to is None:
            effective_applied_to = [
                {
                    "question_id": qid,
                    "artifact_id6": str(
                        q_data_locked.get("artifact_id6")
                        or q_data_locked.get("artifact_id")
                        or ""
                    ),
                }
            ]
        ans_record = {
            "schema": ANSWER_SCHEMA,
            "question_id": qid,
            "answer": str_answer,
            "choice": choice,
            "actor": actor,
            "channel": str_channel,
            "sender": str_sender,
            "artifact_hash": artifact_hash,
            "applied_to": effective_applied_to,
            "answered_at": answered_at,
        }

        # Atomic write with temp file in same directory
        tmp_ans = answers_dir / f".tmp_{qid}_{os.getpid()}_{time.time_ns()}"
        try:
            with tmp_ans.open("w", encoding="utf-8") as handle:
                handle.write(json.dumps(ans_record, indent=2) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(str(tmp_ans), str(ans_file))
        finally:
            if tmp_ans.exists():
                tmp_ans.unlink()

        if replacing:
            prev = existing_answer or {}
            _append_jsonl(
                run_dir / "events.jsonl",
                {
                    "at": answered_at,
                    "event": "answer-replaced",
                    "question_id": qid,
                    "previous_answer": prev.get("answer"),
                    "previous_choice": prev.get("choice"),
                    "previous_answered_at": prev.get("answered_at"),
                    "answer": str_answer,
                    "choice": choice,
                    "actor": actor,
                    "channel": str_channel,
                    "sender": str_sender,
                },
            )

        # Append human_answer and question_disposition events
        _append_jsonl(
            run_dir / "events.jsonl",
            {
                "at": answered_at,
                "event": "human_answer",
                "kind": "human_answer",
                "question_id": qid,
                "answer": str_answer,
                "actor": "human",
                "channel": str_channel,
                "sender": str_sender,
                "applied_to": effective_applied_to,
            },
        )
        _append_jsonl(
            run_dir / "events.jsonl",
            {
                "at": answered_at,
                "event": "question_disposition",
                "kind": "question_disposition",
                "question_id": qid,
                "disposition": "answered_by_human",
                "actor": "human",
            },
        )

        # Refresh projection
        write_projection(run_dir)

        return AnswerResult(
            status="recorded",
            reason="recorded",
            path=ans_file,
            answer=ans_record,
        )


def set_question_status(
    run_dir: Path | str,
    qid: str,
    status: str,
    *,
    reason: str,
) -> bool:
    """Set a question file's status after creation (spec 21bis-mex58 E-05).

    Accepts ONLY 'answered' and 'stale' from 'open' and nothing else.
    Acquires answers/<qid>.lock, updates the file atomically, logs a
    'question-status' event, and refreshes the open-questions.md projection.
    """
    run_dir = Path(run_dir).resolve()
    if status not in (QUESTION_STATUS_ANSWERED, QUESTION_STATUS_STALE):
        return False

    try:
        q_file = resolve_question_path(run_dir, qid)
    except ValueError:
        return False
    if not q_file.is_file():
        return False

    answers_dir = run_dir / "answers"
    answers_dir.mkdir(parents=True, exist_ok=True)
    lock_file = answers_dir / f"{qid}.lock"

    with FileLock(str(lock_file)):
        try:
            q_data = json.loads(q_file.read_text(encoding="utf-8"))
        except Exception:
            return False

        if q_data.get("status") != QUESTION_STATUS_OPEN:
            return False

        q_data["status"] = status
        q_data["status_reason"] = str(reason)
        q_data["status_updated_at"] = utc_now()

        # Atomic write
        tmp_q = q_file.parent / f".tmp_{qid}_{os.getpid()}_{time.time_ns()}"
        try:
            with tmp_q.open("w", encoding="utf-8") as handle:
                handle.write(json.dumps(q_data, indent=2) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(str(tmp_q), str(q_file))
        finally:
            if tmp_q.exists():
                tmp_q.unlink()

        _append_jsonl(
            run_dir / "events.jsonl",
            {
                "at": utc_now(),
                "event": "question-status",
                "question_id": qid,
                "status": status,
                "reason": str(reason),
            },
        )

        write_projection(run_dir)
        return True


def write_projection(run_dir: Path | str) -> Path | None:
    """Write run_dir/open-questions.md using set_records.render_open_questions (E-03).

    Atomic write under questions/.projection.lock.
    Catches OSError and appends 'projection-write-failed' event so runner loop is never broken.
    """
    run_dir = Path(run_dir).resolve()
    questions_dir = run_dir / "questions"
    questions_dir.mkdir(parents=True, exist_ok=True)
    lock_file = questions_dir / ".projection.lock"

    try:
        with FileLock(str(lock_file)):
            records: list[dict[str, Any]] = []

            # Gather question records
            if questions_dir.is_dir():
                for q_file in sorted(questions_dir.glob("*.json")):
                    if q_file.name.startswith("."):
                        continue
                    try:
                        q_data = json.loads(q_file.read_text(encoding="utf-8"))
                        if isinstance(q_data, dict):
                            qid = (
                                q_data.get("question_id")
                                or q_data.get("qid")
                                or q_file.stem
                            )
                            art_id6 = q_data.get("artifact_id") or q_data.get(
                                "artifact_id6"
                            )
                            q_context = q_data.get("subject_and_purpose") or q_data.get(
                                "text", ""
                            )
                            records.append(
                                {
                                    "kind": "question_raised",
                                    "question_id": qid,
                                    "context": q_context,
                                    "affected_nodes": [art_id6] if art_id6 else [],
                                    "timestamp": q_data.get("created_at", ""),
                                    "actor": "worker",
                                }
                            )
                            if q_data.get("status") in (
                                QUESTION_STATUS_ANSWERED,
                                QUESTION_STATUS_STALE,
                            ):
                                records.append(
                                    {
                                        "kind": "question_disposition",
                                        "question_id": qid,
                                    }
                                )
                    except Exception:
                        pass

            # Gather answer records
            answers_dir = run_dir / "answers"
            if answers_dir.is_dir():
                for a_file in sorted(answers_dir.glob("*.json")):
                    if a_file.name.startswith("."):
                        continue
                    try:
                        a_data = json.loads(a_file.read_text(encoding="utf-8"))
                        if isinstance(a_data, dict):
                            ans_qid = a_data.get("question_id") or a_file.stem
                            records.append(
                                {
                                    "kind": "human_answer",
                                    "question_id": ans_qid,
                                }
                            )
                    except Exception:
                        pass

            content = set_records.render_open_questions(records)
            out_file = run_dir / set_records.OPEN_QUESTIONS_FILE

            tmp_out = (
                run_dir
                / f".tmp_{set_records.OPEN_QUESTIONS_FILE}_{os.getpid()}_{time.time_ns()}"
            )
            with tmp_out.open("w", encoding="utf-8") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(str(tmp_out), str(out_file))
            return out_file
    except OSError as err:
        try:
            _append_jsonl(
                run_dir / "events.jsonl",
                {
                    "at": utc_now(),
                    "event": "projection-write-failed",
                    "error": str(err),
                },
            )
        except Exception:
            pass
        return None


def group_questions(
    records: Sequence[Any],
    state: Mapping[str, Any] | None = None,
) -> list[QuestionGroup]:
    """Group questions by fingerprint and collision guard, ordered by unblock count and action (E-01).

    Group key: question_fingerprint(text, options) AND exact equality of normalized text,
    normalized options, and allow_free_text. Stable group_id: g-<fingerprint> plus -<n> suffix
    only for collision splits.
    Unblock count: size of UNION over group's raisers of {the raiser} plus every queue item
    transitively depending on it that is still queued or awaiting-human.
    Order: unblock count descending; ANY execute member precedes only review/preflight; lowest member queue position.
    """
    from agent_workflows import runner_shared

    if not records:
        return []

    # 1. Normalize each record into the v2 representation
    norm_records: list[dict[str, Any]] = []
    for r in records:
        if isinstance(r, Mapping):
            v2 = read_question_v2(r)
            q_id = str(v2.get("question_id") or v2.get("qid") or v2.get("oq_id") or "")
            art_id6 = str(v2.get("artifact_id") or v2.get("artifact_id6") or "")
            action = str(v2.get("action") or "execute")
            art_hash = str(v2.get("artifact_hash") or "")
            text = str(v2.get("subject_and_purpose") or r.get("heading") or "")
            opt_labels = question_schema.option_labels(v2)
            options = opt_labels if opt_labels else None
            allow_free = bool(v2.get("allow_free_text", True))
            blocking = bool(v2.get("blocking", True))
            fp = v2.get("fingerprint")
            pos = int(v2.get("position", 0))
            raw_schema = str(r.get("schema") or QUESTION_SCHEMA_V1)
        else:
            q_id = str(
                getattr(r, "question_id", None)
                or getattr(r, "qid", None)
                or getattr(r, "oq_id", None)
                or ""
            )
            art_id6 = str(
                getattr(r, "artifact_id", None)
                or getattr(r, "artifact_id6", None)
                or ""
            )
            action = str(
                getattr(r, "action", None)
                or (
                    "preflight"
                    if isinstance(r, runner_shared.PreflightQuestion)
                    else "execute"
                )
            )
            art_hash = str(getattr(r, "artifact_hash", None) or "")
            text = str(
                getattr(r, "subject_and_purpose", None)
                or getattr(r, "text", None)
                or getattr(r, "heading", None)
                or ""
            )
            raw_opts = getattr(r, "options", None)
            opt_labels = question_schema.option_labels({"options": raw_opts})
            options = opt_labels if opt_labels else None
            allow_free = bool(getattr(r, "allow_free_text", True))
            blocking = bool(getattr(r, "blocking", getattr(r, "gates_verdict", True)))
            fp = getattr(r, "fingerprint", None)
            pos = int(getattr(r, "position", 0))
            raw_schema = str(getattr(r, "schema", None) or QUESTION_SCHEMA_V1)
            v2 = {
                "schema": QUESTION_SCHEMA,
                "qid": q_id,
                "artifact_id": art_id6,
                "set_id": str(getattr(r, "set_id", None) or ""),
                "question_kind": "choice" if options else "free_text",
                "subject_and_purpose": text,
                "options": [
                    {"label": lbl, "description": lbl} for lbl in (options or [])
                ],
                "blocking": blocking,
                "allow_free_text": allow_free,
                "recommendation": None,
                "recommendation_strength": question_schema.RECOMMENDATION_STRENGTH_NONE,
                "recommendation_absence_reason": None,
                "uncertainty": getattr(r, "uncertainty", None),
                "evidence": list(getattr(r, "evidence", None) or []),
            }

        if not fp:
            fp = question_fingerprint(text, v2.get("options"))

        if pos <= 0 and q_id:
            m_pos = re.match(r"^(\d+)-", q_id)
            if m_pos:
                pos = int(m_pos.group(1))

        norm_text = runner_shared._normalize_question_text(text)
        if options is not None:
            norm_opts: tuple[str, ...] | None = tuple(
                runner_shared._normalize_question_text(opt) for opt in options
            )
        else:
            norm_opts = None

        norm_records.append(
            {
                "record": r,
                "v2": v2,
                "raw_schema": raw_schema,
                "question_id": q_id,
                "artifact_id6": art_id6,
                "action": action,
                "artifact_hash": art_hash,
                "text": text,
                "options": options,
                "allow_free_text": allow_free,
                "blocking": blocking,
                "fingerprint": fp,
                "norm_text": norm_text,
                "norm_opts": norm_opts,
                "position": pos,
            }
        )

    # 2. Group by collision key: (fingerprint, norm_text, norm_opts, allow_free_text)
    subgroups: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    for nr in norm_records:
        collision_key = (
            nr["fingerprint"],
            nr["norm_text"],
            nr["norm_opts"],
            nr["allow_free_text"],
        )
        subgroups.setdefault(collision_key, []).append(nr)

    # 3. Group subgroups by fingerprint to detect collision splits
    by_fp: dict[str, list[tuple[Any, ...]]] = {}
    for col_key in subgroups.keys():
        fp = col_key[0]
        by_fp.setdefault(fp, []).append(col_key)

    # 4. Assign stable group_id: g-<fp> or g-<fp>-<n>
    group_items_map: dict[str, list[dict[str, Any]]] = {}
    for fp, col_keys in by_fp.items():
        if len(col_keys) == 1:
            group_items_map[f"g-{fp}"] = subgroups[col_keys[0]]
        else:
            # Sort collision splits deterministically
            sorted_keys = sorted(
                col_keys,
                key=lambda k: (k[1], k[2] or (), k[3]),
            )
            for idx, k in enumerate(sorted_keys, 1):
                group_items_map[f"g-{fp}-{idx}"] = subgroups[k]

    # 5. Build queue metadata from state for unblock counts
    queue: list[Mapping[str, Any]] = []
    if isinstance(state, Mapping):
        q = state.get("queue")
        if isinstance(q, Sequence):
            queue = [it for it in q if isinstance(it, Mapping)]

    status_by_id: dict[str, str] = {}
    pos_by_id: dict[str, int] = {}
    dependents: dict[str, set[str]] = {}

    for idx, it in enumerate(queue):
        it_id = str(it.get("id6") or "")
        if it_id:
            status_by_id[it_id] = str(it.get("status") or "")
            pos_by_id[it_id] = int(it.get("position", idx + 1))
            deps = it.get("dependencies") or []
            if isinstance(deps, Sequence):
                for dep in deps:
                    target_id = runner_shared.dependency_target_id6(str(dep))
                    if target_id:
                        dependents.setdefault(target_id, set()).add(it_id)

    # 6. Construct QuestionGroup objects
    groups: list[QuestionGroup] = []
    for gid, member_dicts in group_items_map.items():
        # Prefer a native v2 member as representative when a group mixes v1 and v2 records
        # so richer v2 fields (options_v2, recommendation_obj, set_id) are preserved.
        rep = next(
            (m for m in member_dicts if m["raw_schema"] == QUESTION_SCHEMA),
            member_dicts[0],
        )
        rep_v2: Mapping[str, Any] = rep["v2"]
        fp = rep["fingerprint"]
        subject_and_purpose = str(rep_v2.get("subject_and_purpose") or rep["text"])
        text = subject_and_purpose
        rep_question_kind = str(
            rep_v2.get("question_kind") or ("choice" if rep["options"] else "free_text")
        )
        raw_opts_v2 = rep_v2.get("options") or []
        rep_options_v2: list[dict[str, str]] = [
            {
                "label": str(o.get("label") or ""),
                "description": str(o.get("description") or ""),
            }
            for o in raw_opts_v2
            if isinstance(o, Mapping)
        ]
        opt_labels = question_schema.option_labels(rep_v2)
        options = (
            opt_labels
            if (opt_labels or rep_question_kind != "free_text") and opt_labels
            else None
        )
        rep_opt_details = (
            [o["description"] for o in rep_options_v2] if rep_options_v2 else None
        )
        allow_free = rep["allow_free_text"]

        members = []
        for m in member_dicts:
            rec_dict = (
                dict(m.get("record")) if isinstance(m.get("record"), Mapping) else {}
            )
            kw = dict(rec_dict)
            kw["question_id"] = m["question_id"]
            kw["artifact_id6"] = m["artifact_id6"]
            kw["action"] = m["action"]
            kw["artifact_hash"] = m["artifact_hash"]
            kw["position"] = pos_by_id.get(m["artifact_id6"], m["position"])
            kw["blocking"] = m["blocking"]
            kw["raw"] = rec_dict
            members.append(QuestionGroupMember(**kw))

        raisers = {m.artifact_id6 for m in members if m.artifact_id6}
        if queue:
            # Transitive dependents BFS
            candidates = set(raisers)
            bfs_q = list(raisers)
            visited = set(raisers)
            while bfs_q:
                curr = bfs_q.pop(0)
                for child in dependents.get(curr, ()):
                    if child not in visited:
                        visited.add(child)
                        candidates.add(child)
                        bfs_q.append(child)

            unblocked_set = {
                cid
                for cid in candidates
                if status_by_id.get(cid)
                in ("queued", runner_shared.AWAITING_HUMAN_STATUS)
            }
            unblock_count = len(unblocked_set)
        else:
            unblock_count = len(raisers)

        raw_rec_obj = rep_v2.get("recommendation")
        rep_rec_obj: dict[str, Any] | None = None
        rep_rec_absence: str | None = None
        rep_rec_str: str | None = None
        rep_rec_strength: str | None = None

        if isinstance(raw_rec_obj, Mapping):
            rep_rec_obj = dict(raw_rec_obj)
            opt_ref = rep_rec_obj.get("option")
            if (
                isinstance(opt_ref, int)
                and not isinstance(opt_ref, bool)
                and 1 <= opt_ref <= len(rep_options_v2)
            ):
                opt_display = rep_options_v2[opt_ref - 1]["label"]
            else:
                opt_display = str(opt_ref or "").strip()
            reason_display = str(rep_rec_obj.get("reason") or "").strip()
            if opt_display and reason_display and opt_display != reason_display:
                rep_rec_str = f"{opt_display}: {reason_display}"
            else:
                rep_rec_str = reason_display or opt_display or None
            rep_rec_strength = (
                str(
                    rep_rec_obj.get("strength")
                    or rep_v2.get("recommendation_strength")
                    or ""
                ).strip()
                or None
            )
        else:
            raw_abs = rep_v2.get("recommendation_absence_reason")
            rep_rec_absence = str(raw_abs).strip() if raw_abs is not None else None
            if not rep_rec_absence:
                rep_rec_absence = None
            rep_rec_str = (
                None
                if rep_rec_absence == question_schema.V1_NO_RECOMMENDATION_REASON
                else rep_rec_absence
            )
            rep_rec_strength = (
                str(rep_v2.get("recommendation_strength") or "").strip() or None
            )

        raw_unc = rep_v2.get("uncertainty")
        rep_unc = (
            str(raw_unc).strip()
            if raw_unc is not None and str(raw_unc).strip()
            else None
        )
        rep_set_id = str(rep_v2.get("set_id") or "")
        rep_schema = rep["raw_schema"]

        rep_evidence: list[str] = []
        seen_ev: set[str] = set()
        for item_nr in member_dicts:
            evs = item_nr["v2"].get("evidence")
            if isinstance(evs, (list, tuple)):
                for ev in evs:
                    ev_s = str(ev).strip()
                    if ev_s and ev_s not in seen_ev:
                        seen_ev.add(ev_s)
                        rep_evidence.append(ev_s)

        groups.append(
            QuestionGroup(
                group_id=gid,
                fingerprint=fp,
                text=text,
                options=options,
                allow_free_text=allow_free,
                members=members,
                unblock_count=unblock_count,
                option_details=rep_opt_details,
                recommendation=rep_rec_str,
                recommendation_strength=rep_rec_strength,
                uncertainty=rep_unc,
                evidence=rep_evidence,
                subject_and_purpose=subject_and_purpose,
                question_kind=rep_question_kind,
                options_v2=rep_options_v2,
                recommendation_obj=rep_rec_obj,
                recommendation_absence_reason=rep_rec_absence,
                set_id=rep_set_id,
                schema=rep_schema,
            )
        )

    # 7. Sort groups by unblock count, action rank, lowest queue pos, and group_id
    def _group_sort_key(grp: QuestionGroup):
        # 1. unblock count descending
        # 2. ANY execute member precedes only review/preflight
        has_execute = any(m.action == "execute" for m in grp.members)
        action_rank = 0 if has_execute else 1
        # 3. lowest member queue position
        min_pos = min(
            (m.position for m in grp.members if m.position > 0), default=999999
        )
        # 4. lowest member question_id (natural ordering of questions within item)
        min_qid = min((m.question_id for m in grp.members if m.question_id), default="")
        # 5. stable group_id
        return (-grp.unblock_count, action_rank, min_pos, min_qid, grp.group_id)

    groups.sort(key=_group_sort_key)
    return groups


def group_open_questions(
    run_dir: Path | str,
    state: Mapping[str, Any] | None = None,
) -> list[QuestionGroup]:
    """Group all open questions belonging to the current park of awaiting-human items (E-01).

    Reads run-scoped qids (item['question_ids']) stored on each awaiting-human item
    in state['queue'], loads those question files from questions/, filters to status 'open',
    and passes them to group_questions.
    """
    run_dir = Path(run_dir).resolve()
    records: list[dict[str, Any]] = []

    if (
        isinstance(state, Mapping)
        and "queue" in state
        and isinstance(state["queue"], Sequence)
    ):
        for item in state["queue"]:
            if isinstance(item, Mapping) and item.get("status") == "awaiting-human":
                qids = item.get("question_ids") or []
                if not qids and item.get("questions"):
                    # Fallback to questions list
                    qids = [
                        q.get("question_id") or q.get("qid")
                        for q in item["questions"]
                        if isinstance(q, Mapping)
                        and (q.get("question_id") or q.get("qid"))
                    ]
                for qid in qids:
                    if not qid:
                        continue
                    q_data = read_question(run_dir, qid)
                    if q_data and q_data.get("status") == QUESTION_STATUS_OPEN:
                        if "position" in item and "position" not in q_data:
                            q_data["position"] = item["position"]
                        records.append(q_data)
    if not records:
        # Fallback if state has no awaiting-human items or no queue: read all open questions in questions/
        records = read_open_questions(run_dir)

    return group_questions(records, state)


def write_group_answer(
    run_dir: Path | str,
    state: Mapping[str, Any] | None,
    group_id: str,
    *,
    answer: str | None = None,
    choice: int | None = None,
    channel: str,
    sender: str,
    actor: str,
    replace: bool = False,
) -> GroupAnswerResult:
    """Write an answer to all open questions in a question group (spec 21bis-mex58 R4.2, R9.2, E-02).

    Under answers/.group.lock:
    - recomputes the group with group_open_questions
    - refuses an unknown group_id
    - calls write_answer once per member, passing applied_to naming all members
    - returns per-member results and aggregate status
    """
    run_dir = Path(run_dir).resolve()
    answers_dir = run_dir / "answers"
    answers_dir.mkdir(parents=True, exist_ok=True)
    group_lock_file = answers_dir / ".group.lock"

    with FileLock(str(group_lock_file)):
        groups = group_open_questions(run_dir, state)
        matched_group = None
        for g in groups:
            if g.group_id == group_id:
                matched_group = g
                break

        if matched_group is None:
            return GroupAnswerResult(
                status="rejected",
                reason=f"unknown group_id: {group_id!r}",
                group_id=group_id,
                results={},
                applied_to=[],
            )

        applied_to = [
            {"question_id": m.question_id, "artifact_id6": m.artifact_id6}
            for m in matched_group.members
        ]

        results: dict[str, AnswerResult] = {}
        recorded_count = 0
        already_count = 0
        first_rejection_reason = "rejected"

        for m in matched_group.members:
            qid = m.question_id
            res = write_answer(
                run_dir,
                qid,
                answer=answer,
                choice=choice,
                channel=channel,
                sender=sender,
                actor=actor,
                applied_to=applied_to,
                replace=replace,
            )
            results[qid] = res
            if res.recorded:
                recorded_count += 1
            elif res.already:
                already_count += 1
            else:
                if first_rejection_reason == "rejected":
                    first_rejection_reason = res.reason

        if recorded_count > 0:
            status = "recorded"
            reason = "recorded"
        elif already_count == len(matched_group.members):
            status = "already"
            reason = "already answered"
        else:
            status = "rejected"
            reason = first_rejection_reason

        return GroupAnswerResult(
            status=status,
            reason=reason,
            group_id=group_id,
            results=results,
            applied_to=applied_to,
        )


def _clean_worker_text_for_answers_file(text: str) -> str:
    """Clean worker-authored text for answers.md: strip ANSI and control characters."""
    from agent_workflows import term

    s = term.strip_ansi(str(text))
    cleaned: list[str] = []
    for ch in s:
        if ch in ("\n", "\t") or (
            ord(ch) >= 32 and ord(ch) != 127 and unicodedata.category(ch) != "Cc"
        ):
            cleaned.append(ch)
    return "".join(cleaned)


def write_answers_file(
    run_dir: Path | str,
    state: Mapping[str, Any] | None = None,
    *,
    resume_command: str,
) -> Path:
    """Write <run_dir>/answers.md atomically (spec 21bis-mex58 R5.1, R5.2, E-03)."""
    run_dir = Path(run_dir).resolve()
    groups = group_open_questions(run_dir, state)

    run_id = str(
        (state.get("run_id") if isinstance(state, Mapping) else None) or run_dir.name
    )
    distinct_count = len(groups)
    all_artifacts = sorted({art for g in groups for art in g.raisers})
    artifact_count = len(all_artifacts)
    total_unblock = sum(g.unblock_count for g in groups)

    lines: list[str] = [
        f"# Answers for Run {run_id}",
        "",
        f"- Distinct questions: {distinct_count}",
        f"- Artifacts affected: {artifact_count}",
        f"- Total unblock count: {total_unblock}",
        "",
        "## How to answer",
        "",
        "Edit this file and fill in the `Answer:` line for any question group below, or run:",
        f"  aw runs answer {run_id}",
        "",
        "To resume the run after editing answers:",
        "```sh",
        f"{resume_command}",
        "```",
        "",
    ]

    for g in groups:
        lines.append(f"<!-- aw:group {g.group_id} -->")
        lines.append(f"### Group {g.group_id}")
        lines.append("")
        qids_str = ", ".join(m.question_id for m in g.members)
        lines.append(f"- Question IDs: {qids_str}")
        lines.append(f"- Raisers ({len(g.raisers)}): {', '.join(g.raisers)}")
        lines.append(f"- Unblocks: {g.unblock_count} item(s)")
        if g.options:
            lines.append("- Options:")
            opt_details = g.option_details or []
            for idx, opt in enumerate(g.options, 1):
                clean_opt = _clean_worker_text_for_answers_file(opt)
                lines.append(f"  {idx}. {clean_opt}")
                if idx - 1 < len(opt_details) and str(opt_details[idx - 1]).strip():
                    clean_det = _clean_worker_text_for_answers_file(
                        opt_details[idx - 1]
                    )
                    lines.append(f"     {clean_det}")
        if g.recommendation:
            strength_lbl = (
                f" ({_clean_worker_text_for_answers_file(g.recommendation_strength)})"
                if g.recommendation_strength
                else ""
            )
            lines.append(
                f"- Recommendation{strength_lbl}: {_clean_worker_text_for_answers_file(g.recommendation)}"
            )
        if g.uncertainty:
            lines.append(
                f"- Uncertainty: {_clean_worker_text_for_answers_file(g.uncertainty)}"
            )
        if g.evidence:
            lines.append("- Evidence:")
            for ev in g.evidence:
                clean_ev = _clean_worker_text_for_answers_file(ev)
                if clean_ev:
                    lines.append(f"  - {clean_ev}")
        lines.append("")

        # Quoted worker text: every line prefixed `> `
        cleaned_text = _clean_worker_text_for_answers_file(g.text)
        text_lines = cleaned_text.splitlines() if cleaned_text else [""]
        for tl in text_lines:
            lines.append(f"> {tl}" if tl else ">")
        lines.append("")
        lines.append("Answer: ")
        lines.append("")

    target_file = run_dir / "answers.md"
    content = "\n".join(lines) + "\n"

    tmp_file = run_dir / f".tmp_answers_{os.getpid()}_{time.time_ns()}.md"
    try:
        with tmp_file.open("w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(str(tmp_file), str(target_file))
    finally:
        if tmp_file.exists():
            tmp_file.unlink()

    return target_file


def ingest_answers_file(
    run_dir: Path | str,
    state: Mapping[str, Any] | None = None,
) -> int:
    """Ingest answers filled into <run_dir>/answers.md (spec 21bis-mex58 R5.1, R5.2, E-03).

    Reads only the unquoted Answer: line directly following each group's quoted block
    under an <!-- aw:group <group_id> --> marker. Ignores empty answer lines.
    Writes non-empty answers through write_group_answer with channel="answers-file",
    actor="human", sender=getpass.getuser().
    Returns the count of answers recorded.
    """
    import getpass

    run_dir = Path(run_dir).resolve()
    answers_md = run_dir / "answers.md"
    if not answers_md.is_file():
        return 0

    try:
        content = answers_md.read_text(encoding="utf-8")
    except Exception:
        return 0

    recorded_count = 0
    pattern = re.compile(r"<!--\s*aw:group\s+([A-Za-z0-9._-]+)\s*-->", re.MULTILINE)
    matches = list(pattern.finditer(content))
    for i, match in enumerate(matches):
        group_id = match.group(1).strip()
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(content)
        section = content[start:end]

        lines = section.splitlines()
        found_quoted = False
        answer_text = None
        for line in lines:
            stripped = line.strip()
            if stripped.startswith(">"):
                found_quoted = True
            elif found_quoted and stripped.startswith("Answer:"):
                ans_val = stripped[len("Answer:") :].strip()
                if ans_val:
                    answer_text = ans_val
                break

        if answer_text:
            res = write_group_answer(
                run_dir,
                state,
                group_id,
                answer=answer_text,
                channel="answers-file",
                actor="human",
                sender=getpass.getuser(),
            )
            if res.recorded:
                recorded_count += 1

    return recorded_count
