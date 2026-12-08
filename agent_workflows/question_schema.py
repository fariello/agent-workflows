"""Shared validator, v1 normalizer, and fingerprint for ``aw.question/v2``.

Implements specification ``95cah-bic45`` R-02 ("Standardized structured open questions and
runner prompt format") as a leaf module so ``artifact_meta``, ``question_inbox``,
``runner_shared``, and CLI surfaces share one schema definition without import cycles.

Package imports are intentionally restricted to ``agent_workflows.artifact_core`` and
``agent_workflows.term`` alongside standard-library modules.
"""

from __future__ import annotations

import hashlib
import json
import re
import string
import unicodedata
from datetime import datetime, timedelta
from typing import Any, Mapping, NamedTuple, Optional, Sequence

from agent_workflows import artifact_core, term

# --------------------------------------------------------------------------------------
# Schema version, closed enums, and limits (spec 95cah-bic45 R-02)
# --------------------------------------------------------------------------------------

QUESTION_SCHEMA_V2 = "aw.question/v2"

QUESTION_KINDS: frozenset[str] = frozenset({"choice", "free_text"})

RECOMMENDATION_STRENGTHS: frozenset[str] = frozenset(
    {"very weak", "weak", "medium", "strong", "very strong"}
)
RECOMMENDATION_STRENGTH_NONE = "none"

QUESTION_STATUSES: frozenset[str] = frozenset({"open", "resolved", "deferred", "stale"})
RESOLVED_BY_VALUES: frozenset[str] = frozenset({"user", "evidence"})
RESOLUTION_SOURCES: frozenset[str] = frozenset({"runner", "askme", "cli", "migration"})

NO_REASON_GIVEN = "No reason was given."

VALID_SCOPES: frozenset[str] = frozenset({"artifact", "worker", "run"})

# Length and count limits from spec 95cah-bic45 R-02.
MAX_SUBJECT_AND_PURPOSE_LENGTH = 2000
MIN_EVIDENCE_ITEMS = 1
MAX_EVIDENCE_ITEMS = 12
MAX_EVIDENCE_ITEM_LENGTH = 400
MAX_EVIDENCE_NONE_REASON_LENGTH = 400
MIN_OPTIONS_COUNT = 2
MAX_OPTIONS_COUNT = 8
MAX_OPTION_LABEL_LENGTH = 140
MAX_OPTION_DESCRIPTION_LENGTH = 800
MAX_RECOMMENDATION_REASON_LENGTH = 800
MAX_RECOMMENDATION_ABSENCE_REASON_LENGTH = 800
MAX_UNCERTAINTY_LENGTH = 600
MAX_OWNER_LENGTH = 120
MAX_CARRIER_DECLINED_LENGTH = 400
MAX_ANSWER_LENGTH = 4000
MAX_DEFER_TRIGGER_LENGTH = 400
MAX_CLARIFIES_QUESTION_ID_LENGTH = 120

# Deterministic v1 fallback strings when migrating/normalizing aw.question/v1 records.
V1_NO_RECOMMENDATION_REASON = (
    "Recorded under aw.question/v1; no recommendation was recorded."
)
V1_NO_EVIDENCE_REASON = "Recorded under aw.question/v1; no evidence list was recorded."

# --------------------------------------------------------------------------------------
# Scoped QID patterns (anchored with \A...\Z and re.ASCII to reject trailing newlines)
# --------------------------------------------------------------------------------------

ARTIFACT_QID_PATTERN = r"\A(?:OQ-[0-9]{2,}|[A-Za-z0-9][A-Za-z0-9._-]{1,39})\Z"
ARTIFACT_QID_RE = re.compile(ARTIFACT_QID_PATTERN, re.ASCII)

WORKER_QID_PATTERN = r"\A[A-Za-z0-9._-]{1,40}\Z"
WORKER_QID_RE = re.compile(WORKER_QID_PATTERN, re.ASCII)

# Run-scoped question id grammar (re-exported by question_inbox.QID_PATTERN):
# e.g. '01-19niq-dom55-a1-q1', '04-57xaf-ruv70-a2-cache_size'
RUN_QID_PATTERN = (
    rf"\A[0-9]{{2,}}-(?:{artifact_core.ARTIFACT_ID_PATTERN})"
    r"-a[0-9]+-[A-Za-z0-9._-]{1,40}\Z"
)
RUN_QID_RE = re.compile(RUN_QID_PATTERN, re.ASCII)

_SCOPE_QID_PATTERNS: Mapping[str, re.Pattern[str]] = {
    "artifact": ARTIFACT_QID_RE,
    "worker": WORKER_QID_RE,
    "run": RUN_QID_RE,
}

# Run-envelope keys preserved in clean output when scope == "run".
RUN_ENVELOPE_KEYS: frozenset[str] = frozenset(
    {
        "question_id",
        "run_id",
        "artifact_path",
        "artifact_hash",
        "fingerprint",
        "status",
        "action",
        "created_at",
        "oq_id",
        "format",
        "clarifies_question_id",
    }
)

_WINDOWS_DRIVE_RE = re.compile(r"\A[A-Za-z]:", re.ASCII)


# --------------------------------------------------------------------------------------
# Result container
# --------------------------------------------------------------------------------------


class QuestionVerdict(NamedTuple):
    """Structured validation result returned by v2 question and resolution validators."""

    ok: bool
    violations: tuple[str, ...]
    clean: Optional[dict[str, Any]]


# --------------------------------------------------------------------------------------
# Control-character and option helpers
# --------------------------------------------------------------------------------------


def _is_disallowed_control_char(ch: str) -> bool:
    if ch in ("\n", "\t"):
        return False
    code = ord(ch)
    return code < 32 or code == 127 or unicodedata.category(ch) == "Cc"


def _is_any_control_char(ch: str) -> bool:
    code = ord(ch)
    return code < 32 or code == 127 or unicodedata.category(ch) == "Cc"


def has_disallowed_control_chars(text: str) -> bool:
    """Return True if ``text`` contains control characters other than ``\\n`` and ``\\t``."""
    for ch in text:
        if _is_disallowed_control_char(ch):
            return True
    return False


def strip_disallowed_control_chars(text: str) -> str:
    """Remove all control characters other than ``\\n`` and ``\\t`` from ``text``."""
    if not has_disallowed_control_chars(text):
        return text
    return "".join(ch for ch in text if not _is_disallowed_control_char(ch))


def option_labels(record: Mapping[str, Any]) -> list[str]:
    """Return option label strings for either v2 ``{label, description}`` dicts or v1 strings.

    Returns an empty list when ``options`` is absent, ``None``, or not a sequence.
    """
    if not isinstance(record, Mapping):
        return []
    opts = record.get("options")
    if not isinstance(opts, Sequence) or isinstance(opts, (str, bytes)):
        return []
    labels: list[str] = []
    for opt in opts:
        if isinstance(opt, Mapping):
            label = opt.get("label")
            if isinstance(label, str):
                labels.append(label)
            elif label is not None:
                labels.append(str(label))
        elif isinstance(opt, str):
            labels.append(opt)
        elif opt is not None:
            labels.append(str(opt))
    return labels


# --------------------------------------------------------------------------------------
# Internal field validators
# --------------------------------------------------------------------------------------


def _clean_text_field(
    raw: Any,
    field: str,
    violations: list[str],
    *,
    max_length: Optional[int] = None,
    allow_empty: bool = False,
) -> Optional[str]:
    """Validate and clean a text field: strip ANSI SGR first, reject disallowed controls, then check bounds."""
    if not isinstance(raw, str):
        violations.append(f"{field} must be a string")
        return None
    no_ansi = term.strip_ansi(raw)
    if has_disallowed_control_chars(no_ansi):
        violations.append(f"{field} contains disallowed control characters")
        return None
    cleaned = no_ansi.strip()
    if not allow_empty and not cleaned:
        violations.append(f"{field} must be non-empty")
        return None
    if max_length is not None and len(cleaned) > max_length:
        violations.append(
            f"{field} length {len(cleaned)} exceeds {max_length} characters"
        )
        return None
    return cleaned


def _validate_carrier_evidence(raw: Any, violations: list[str]) -> Optional[str]:
    """Validate ``carrier_evidence`` as a safe repo-relative POSIX path with no control characters."""
    if not isinstance(raw, str):
        violations.append("carrier_evidence must be a string")
        return None
    if any(_is_any_control_char(ch) for ch in raw):
        violations.append("carrier_evidence must not contain control characters")
        return None
    cleaned = raw.strip()
    if not cleaned:
        violations.append("carrier_evidence must be non-empty")
        return None
    if cleaned.startswith("/"):
        violations.append(
            "carrier_evidence must be a repo-relative POSIX path (no leading '/')"
        )
        return None
    if "\\" in cleaned:
        violations.append(
            "carrier_evidence must be a repo-relative POSIX path (no '\\')"
        )
        return None
    if _WINDOWS_DRIVE_RE.match(cleaned):
        violations.append("carrier_evidence must not contain a Windows drive prefix")
        return None
    if ".." in cleaned.split("/"):
        violations.append("carrier_evidence must not contain '..' path segments")
        return None
    return cleaned


def _parse_iso_utc(raw: Any, field: str, violations: list[str]) -> Optional[str]:
    """Validate an ISO-8601 UTC timestamp string (Python 3.9+ compatible)."""
    if not isinstance(raw, str):
        violations.append(f"{field} must be an ISO-8601 UTC timestamp string")
        return None
    if not raw or any(_is_any_control_char(ch) for ch in raw):
        violations.append(f"{field} must be a valid ISO-8601 UTC timestamp")
        return None
    parse_target = f"{raw[:-1]}+00:00" if raw.endswith(("Z", "z")) else raw
    try:
        dt = datetime.fromisoformat(parse_target)
    except ValueError:
        violations.append(f"{field} is not a valid ISO-8601 timestamp: {raw!r}")
        return None
    if dt.tzinfo is None or dt.utcoffset() != timedelta(0):
        violations.append(f"{field} must be a UTC timestamp with zero offset: {raw!r}")
        return None
    return raw


# --------------------------------------------------------------------------------------
# Public validators (E-01, E-02, E-03)
# --------------------------------------------------------------------------------------


def validate_question_v2(payload: Any, *, scope: str) -> QuestionVerdict:
    """Validate an ``aw.question/v2`` payload for ``scope`` (``'artifact'``, ``'worker'``, or ``'run'``).

    Raises ``ValueError`` if ``scope`` is not one of the three valid scopes. Never raises on
    malformed ``payload``; returns :class:`QuestionVerdict` with ``clean=None`` on refusal.
    """
    if scope not in VALID_SCOPES:
        raise ValueError(
            f"invalid scope {scope!r}; expected one of {sorted(VALID_SCOPES)}"
        )
    if not isinstance(payload, Mapping):
        return QuestionVerdict(
            ok=False,
            violations=("payload must be a mapping",),
            clean=None,
        )

    violations: list[str] = []
    clean: dict[str, Any] = {}

    # 1. schema
    if "schema" not in payload or payload["schema"] is None:
        violations.append("schema is required")
    elif payload["schema"] != QUESTION_SCHEMA_V2:
        violations.append(
            f"schema must be {QUESTION_SCHEMA_V2!r}, got {payload['schema']!r}"
        )
    else:
        clean["schema"] = QUESTION_SCHEMA_V2

    # 2. qid
    qid_re = _SCOPE_QID_PATTERNS[scope]
    if "qid" not in payload or payload["qid"] is None:
        violations.append("qid is required")
    else:
        raw_qid = payload["qid"]
        if not isinstance(raw_qid, str) or not qid_re.match(raw_qid):
            violations.append(f"qid {raw_qid!r} does not match {scope} QID pattern")
        else:
            clean["qid"] = raw_qid

    # 3. artifact_id
    if "artifact_id" not in payload or payload["artifact_id"] is None:
        violations.append("artifact_id is required")
    else:
        raw_aid = payload["artifact_id"]
        if not isinstance(raw_aid, str) or not artifact_core.is_valid_artifact_id(
            raw_aid
        ):
            violations.append(
                f"artifact_id {raw_aid!r} is not a valid canonical artifact ID"
            )
        else:
            clean["artifact_id"] = raw_aid

    # 4. set_id (required string; empty "" allowed for standalone records)
    if "set_id" not in payload or payload["set_id"] is None:
        violations.append("set_id is required")
    else:
        clean_set_id = _clean_text_field(
            payload["set_id"], "set_id", violations, allow_empty=True
        )
        if clean_set_id is not None:
            clean["set_id"] = clean_set_id

    # 5. question_kind (optional; defaults to "choice" when omitted)
    question_kind: Optional[str] = None
    if "question_kind" not in payload:
        question_kind = "choice"
        clean["question_kind"] = question_kind
    else:
        raw_kind = payload["question_kind"]
        if not isinstance(raw_kind, str) or raw_kind not in QUESTION_KINDS:
            violations.append(
                f"question_kind must be one of {sorted(QUESTION_KINDS)}, got {raw_kind!r}"
            )
        else:
            question_kind = raw_kind
            clean["question_kind"] = question_kind

    # 6. subject_and_purpose
    if "subject_and_purpose" not in payload or payload["subject_and_purpose"] is None:
        violations.append("subject_and_purpose is required")
    else:
        clean_subj = _clean_text_field(
            payload["subject_and_purpose"],
            "subject_and_purpose",
            violations,
            max_length=MAX_SUBJECT_AND_PURPOSE_LENGTH,
        )
        if clean_subj is not None:
            clean["subject_and_purpose"] = clean_subj

    # 7. blocking
    if "blocking" not in payload or payload["blocking"] is None:
        violations.append("blocking is required")
    elif not isinstance(payload["blocking"], bool):
        violations.append("blocking must be a boolean")
    else:
        clean["blocking"] = payload["blocking"]

    # 8. allow_free_text (optional; defaults to True when omitted; worker scope requires True)
    if "allow_free_text" not in payload:
        clean["allow_free_text"] = True
    elif not isinstance(payload["allow_free_text"], bool):
        violations.append("allow_free_text must be a boolean")
    elif scope == "worker" and payload["allow_free_text"] is False:
        violations.append(
            "allow_free_text must be true for worker questions surfaced to a human"
        )
    else:
        clean["allow_free_text"] = payload["allow_free_text"]

    # 9. evidence & evidence_none_reason
    if "evidence" not in payload or payload["evidence"] is None:
        violations.append("evidence is required")
    else:
        raw_ev = payload["evidence"]
        if not isinstance(raw_ev, list):
            violations.append("evidence must be a list")
        else:
            if len(raw_ev) > MAX_EVIDENCE_ITEMS:
                violations.append(
                    f"evidence must contain at most {MAX_EVIDENCE_ITEMS} items, got {len(raw_ev)}"
                )
            clean_ev: list[str] = []
            for idx, ev_item in enumerate(raw_ev):
                cleaned_ev = _clean_text_field(
                    ev_item,
                    f"evidence[{idx}]",
                    violations,
                    max_length=MAX_EVIDENCE_ITEM_LENGTH,
                )
                if cleaned_ev is not None:
                    clean_ev.append(cleaned_ev)
            clean["evidence"] = clean_ev

            raw_ev_none = payload.get("evidence_none_reason")
            if len(raw_ev) == 0:
                if raw_ev_none is None:
                    violations.append(
                        "evidence_none_reason is required when evidence is empty"
                    )
                else:
                    clean_ev_none = _clean_text_field(
                        raw_ev_none,
                        "evidence_none_reason",
                        violations,
                        max_length=MAX_EVIDENCE_NONE_REASON_LENGTH,
                    )
                    if clean_ev_none is not None:
                        clean["evidence_none_reason"] = clean_ev_none
            else:
                if raw_ev_none is not None:
                    violations.append(
                        "evidence_none_reason must be omitted or null when evidence is non-empty"
                    )

    # 10. options
    clean_options: list[dict[str, str]] = []
    options_count: Optional[int] = None
    if "options" not in payload or payload["options"] is None:
        violations.append("options is required")
    else:
        raw_opts = payload["options"]
        if not isinstance(raw_opts, list):
            violations.append("options must be a list")
        else:
            options_count = len(raw_opts)
            if question_kind == "free_text":
                if len(raw_opts) != 0:
                    violations.append(
                        "options must be empty ([]) when question_kind is 'free_text'"
                    )
                clean["options"] = []
            elif question_kind == "choice":
                if (
                    len(raw_opts) < MIN_OPTIONS_COUNT
                    or len(raw_opts) > MAX_OPTIONS_COUNT
                ):
                    violations.append(
                        f"options must contain {MIN_OPTIONS_COUNT} to {MAX_OPTIONS_COUNT} items "
                        f"for question_kind 'choice', got {len(raw_opts)}"
                    )
                for idx, opt in enumerate(raw_opts):
                    if not isinstance(opt, Mapping):
                        violations.append(
                            f"options[{idx}] must be a mapping with 'label' and 'description'"
                        )
                        continue
                    if "label" not in opt or opt["label"] is None:
                        violations.append(f"options[{idx}].label is required")
                        clean_label = None
                    else:
                        clean_label = _clean_text_field(
                            opt["label"],
                            f"options[{idx}].label",
                            violations,
                            max_length=MAX_OPTION_LABEL_LENGTH,
                        )
                    if "description" not in opt or opt["description"] is None:
                        violations.append(f"options[{idx}].description is required")
                        clean_desc = None
                    else:
                        clean_desc = _clean_text_field(
                            opt["description"],
                            f"options[{idx}].description",
                            violations,
                            max_length=MAX_OPTION_DESCRIPTION_LENGTH,
                        )
                    if clean_label is not None and clean_desc is not None:
                        clean_options.append(
                            {"label": clean_label, "description": clean_desc}
                        )
                clean["options"] = clean_options

    # 11. recommendation, recommendation_strength, recommendation_absence_reason
    if "recommendation" not in payload:
        violations.append("recommendation is required")
    else:
        raw_rec = payload["recommendation"]
        raw_top_strength = payload.get("recommendation_strength")
        raw_absence = payload.get("recommendation_absence_reason")

        if raw_rec is None:
            if raw_top_strength != RECOMMENDATION_STRENGTH_NONE:
                violations.append(
                    "recommendation_strength must be 'none' when recommendation is null"
                )
            if raw_absence is None:
                violations.append(
                    "recommendation_absence_reason is required when recommendation is null"
                )
                clean_absence = None
            else:
                clean_absence = _clean_text_field(
                    raw_absence,
                    "recommendation_absence_reason",
                    violations,
                    max_length=MAX_RECOMMENDATION_ABSENCE_REASON_LENGTH,
                )
            clean["recommendation"] = None
            clean["recommendation_strength"] = RECOMMENDATION_STRENGTH_NONE
            if clean_absence is not None:
                clean["recommendation_absence_reason"] = clean_absence
        elif isinstance(raw_rec, Mapping):
            if question_kind == "free_text":
                violations.append(
                    "recommendation must be null when question_kind is 'free_text'"
                )

            # recommendation.option
            clean_rec_option: Any = None
            if "option" not in raw_rec or raw_rec["option"] is None:
                violations.append("recommendation.option is required")
            else:
                raw_opt_ref = raw_rec["option"]
                if isinstance(raw_opt_ref, bool):
                    violations.append(
                        "recommendation.option must be a 1-based integer or option label string, not bool"
                    )
                elif isinstance(raw_opt_ref, int):
                    if options_count is not None:
                        if not (1 <= raw_opt_ref <= options_count):
                            violations.append(
                                f"recommendation.option index {raw_opt_ref} is out of range 1..{options_count}"
                            )
                        else:
                            clean_rec_option = raw_opt_ref
                elif isinstance(raw_opt_ref, str):
                    cleaned_ref = _clean_text_field(
                        raw_opt_ref,
                        "recommendation.option",
                        violations,
                        max_length=MAX_OPTION_LABEL_LENGTH,
                    )
                    if cleaned_ref is not None:
                        valid_labels = {o["label"] for o in clean_options}
                        if cleaned_ref not in valid_labels:
                            violations.append(
                                f"recommendation.option {cleaned_ref!r} does not match any options[].label"
                            )
                        else:
                            clean_rec_option = cleaned_ref
                else:
                    violations.append(
                        "recommendation.option must be a 1-based integer or option label string"
                    )

            # recommendation.reason
            clean_rec_reason: Optional[str] = None
            if "reason" not in raw_rec or raw_rec["reason"] is None:
                violations.append("recommendation.reason is required")
            else:
                clean_rec_reason = _clean_text_field(
                    raw_rec["reason"],
                    "recommendation.reason",
                    violations,
                    max_length=MAX_RECOMMENDATION_REASON_LENGTH,
                )

            # recommendation.strength
            clean_rec_strength: Optional[str] = None
            if "strength" not in raw_rec or raw_rec["strength"] is None:
                violations.append("recommendation.strength is required")
            else:
                raw_strength = raw_rec["strength"]
                if (
                    not isinstance(raw_strength, str)
                    or raw_strength not in RECOMMENDATION_STRENGTHS
                ):
                    violations.append(
                        f"recommendation.strength must be one of {sorted(RECOMMENDATION_STRENGTHS)}, "
                        f"got {raw_strength!r}"
                    )
                else:
                    clean_rec_strength = raw_strength

            # top-level recommendation_strength consistency
            if raw_top_strength is not None:
                if clean_rec_strength is not None:
                    if raw_top_strength != clean_rec_strength:
                        violations.append(
                            f"recommendation_strength {raw_top_strength!r} disagrees with "
                            f"recommendation.strength {clean_rec_strength!r}"
                        )
                elif (
                    not isinstance(raw_top_strength, str)
                    or raw_top_strength not in RECOMMENDATION_STRENGTHS
                ):
                    violations.append(
                        f"recommendation_strength must be one of {sorted(RECOMMENDATION_STRENGTHS)}, "
                        f"got {raw_top_strength!r}"
                    )

            # top-level recommendation_absence_reason refusal
            if raw_absence is not None:
                violations.append(
                    "recommendation_absence_reason must be omitted or null when recommendation is an object"
                )

            if (
                clean_rec_option is not None
                and clean_rec_reason is not None
                and clean_rec_strength is not None
            ):
                clean["recommendation"] = {
                    "option": clean_rec_option,
                    "reason": clean_rec_reason,
                    "strength": clean_rec_strength,
                }
                clean["recommendation_strength"] = clean_rec_strength
        else:
            violations.append("recommendation must be a mapping or null")

    # 12. uncertainty (optional; blank strings normalize to None)
    raw_unc = payload.get("uncertainty")
    if raw_unc is None:
        clean["uncertainty"] = None
    elif not isinstance(raw_unc, str):
        violations.append("uncertainty must be a string or null")
    else:
        no_ansi_unc = term.strip_ansi(raw_unc)
        if has_disallowed_control_chars(no_ansi_unc):
            violations.append("uncertainty contains disallowed control characters")
        else:
            cleaned_unc = no_ansi_unc.strip()
            if not cleaned_unc:
                clean["uncertainty"] = None
            elif len(cleaned_unc) > MAX_UNCERTAINTY_LENGTH:
                violations.append(
                    f"uncertainty length {len(cleaned_unc)} exceeds {MAX_UNCERTAINTY_LENGTH} characters"
                )
            else:
                clean["uncertainty"] = cleaned_unc

    # 13. Optional governance fields
    raw_owner = payload.get("owner")
    if raw_owner is not None:
        clean_owner = _clean_text_field(
            raw_owner, "owner", violations, max_length=MAX_OWNER_LENGTH
        )
        if clean_owner is not None:
            clean["owner"] = clean_owner

    raw_fids = payload.get("finding_ids")
    if raw_fids is not None:
        if not isinstance(raw_fids, list):
            violations.append("finding_ids must be a list")
        else:
            clean_fids: list[str] = []
            for idx, fid in enumerate(raw_fids):
                cleaned_fid = _clean_text_field(fid, f"finding_ids[{idx}]", violations)
                if cleaned_fid is not None:
                    clean_fids.append(cleaned_fid)
            clean["finding_ids"] = clean_fids

    raw_carrier = payload.get("carrier")
    if raw_carrier is not None:
        if not isinstance(raw_carrier, list):
            violations.append("carrier must be a list")
        else:
            clean_carrier: list[str] = []
            for idx, cid in enumerate(raw_carrier):
                if not isinstance(cid, str) or not artifact_core.is_valid_artifact_id(
                    cid
                ):
                    violations.append(
                        f"carrier[{idx}] {cid!r} is not a valid canonical artifact ID"
                    )
                else:
                    clean_carrier.append(cid)
            clean["carrier"] = clean_carrier

    raw_carrier_ev = payload.get("carrier_evidence")
    if raw_carrier_ev is not None:
        clean_carrier_ev = _validate_carrier_evidence(raw_carrier_ev, violations)
        if clean_carrier_ev is not None:
            clean["carrier_evidence"] = clean_carrier_ev

    raw_carrier_decl = payload.get("carrier_declined")
    if raw_carrier_decl is not None:
        clean_carrier_decl = _clean_text_field(
            raw_carrier_decl,
            "carrier_declined",
            violations,
            max_length=MAX_CARRIER_DECLINED_LENGTH,
        )
        if clean_carrier_decl is not None:
            clean["carrier_declined"] = clean_carrier_decl

    # 13b. Optional clarification linkage (validated across all scopes; None/omitted stays absent)
    raw_clarifies = payload.get("clarifies_question_id")
    if raw_clarifies is not None:
        if not isinstance(raw_clarifies, str):
            violations.append("clarifies_question_id must be a string or null")
        elif any(_is_any_control_char(ch) for ch in raw_clarifies):
            violations.append(
                "clarifies_question_id must not contain control characters"
            )
        elif not raw_clarifies:
            violations.append("clarifies_question_id must be non-empty")
        elif len(raw_clarifies) > MAX_CLARIFIES_QUESTION_ID_LENGTH:
            violations.append(
                f"clarifies_question_id length {len(raw_clarifies)} exceeds "
                f"{MAX_CLARIFIES_QUESTION_ID_LENGTH} characters"
            )
        elif not (
            RUN_QID_RE.match(raw_clarifies) or WORKER_QID_RE.match(raw_clarifies)
        ):
            violations.append(
                f"clarifies_question_id {raw_clarifies!r} does not match run or worker QID pattern"
            )
        else:
            clean["clarifies_question_id"] = raw_clarifies

    # 14. Preserve run-envelope keys for scope="run"
    if scope == "run":
        for key in RUN_ENVELOPE_KEYS:
            if key == "clarifies_question_id":
                continue
            if key in payload:
                clean[key] = payload[key]

    if violations:
        return QuestionVerdict(ok=False, violations=tuple(violations), clean=None)
    return QuestionVerdict(ok=True, violations=(), clean=clean)


def validate_resolution_v2(payload: Any) -> QuestionVerdict:
    """Validate ``aw.question/v2`` resolution fields (spec ``95cah-bic45`` R-02).

    Never raises on malformed ``payload``; returns :class:`QuestionVerdict`.
    """
    if not isinstance(payload, Mapping):
        return QuestionVerdict(
            ok=False,
            violations=("payload must be a mapping",),
            clean=None,
        )

    violations: list[str] = []
    clean: dict[str, Any] = {}

    # 1. status
    status: Optional[str] = None
    if "status" not in payload or payload["status"] is None:
        violations.append("status is required")
    else:
        raw_status = payload["status"]
        if not isinstance(raw_status, str) or raw_status not in QUESTION_STATUSES:
            violations.append(
                f"status must be one of {sorted(QUESTION_STATUSES)}, got {raw_status!r}"
            )
        else:
            status = raw_status
            clean["status"] = status

    is_resolved = status == "resolved"
    is_deferred = status == "deferred"

    # 2. answer
    raw_answer = payload.get("answer")
    if raw_answer is None:
        if is_resolved:
            violations.append("answer is required when status is 'resolved'")
    else:
        clean_answer = _clean_text_field(
            raw_answer, "answer", violations, max_length=MAX_ANSWER_LENGTH
        )
        if clean_answer is not None:
            clean["answer"] = clean_answer

    # 3. resolved_by
    resolved_by: Optional[str] = None
    raw_resolved_by = payload.get("resolved_by")
    if raw_resolved_by is None:
        if is_resolved:
            violations.append("resolved_by is required when status is 'resolved'")
    else:
        if (
            not isinstance(raw_resolved_by, str)
            or raw_resolved_by not in RESOLVED_BY_VALUES
        ):
            violations.append(
                f"resolved_by must be one of {sorted(RESOLVED_BY_VALUES)}, got {raw_resolved_by!r}"
            )
        else:
            resolved_by = raw_resolved_by
            clean["resolved_by"] = resolved_by

    # 4. resolution_source
    raw_source = payload.get("resolution_source")
    if raw_source is None:
        if is_resolved:
            violations.append("resolution_source is required when status is 'resolved'")
    else:
        if not isinstance(raw_source, str) or raw_source not in RESOLUTION_SOURCES:
            violations.append(
                f"resolution_source must be one of {sorted(RESOLUTION_SOURCES)}, got {raw_source!r}"
            )
        else:
            clean["resolution_source"] = raw_source

    # 5. resolved_at (ISO-8601 UTC)
    raw_resolved_at = payload.get("resolved_at")
    if raw_resolved_at is None:
        if is_resolved:
            violations.append("resolved_at is required when status is 'resolved'")
    else:
        clean_ts = _parse_iso_utc(raw_resolved_at, "resolved_at", violations)
        if clean_ts is not None:
            clean["resolved_at"] = clean_ts

    # 6. reason (ANSI stripped + control-char checked; user default vs evidence citation rule)
    raw_reason = payload.get("reason")
    reason_valid_str = False
    cleaned_reason = ""
    if raw_reason is not None:
        if not isinstance(raw_reason, str):
            violations.append("reason must be a string")
        else:
            no_ansi_reason = term.strip_ansi(raw_reason)
            if has_disallowed_control_chars(no_ansi_reason):
                violations.append("reason contains disallowed control characters")
            else:
                reason_valid_str = True
                cleaned_reason = no_ansi_reason.strip()

    if resolved_by == "user":
        if raw_reason is None or (reason_valid_str and not cleaned_reason):
            clean["reason"] = NO_REASON_GIVEN
        elif reason_valid_str:
            clean["reason"] = cleaned_reason
    elif resolved_by == "evidence":
        if raw_reason is None:
            violations.append(
                "reason is required when resolved_by is 'evidence' and must cite an approved decision rule"
            )
        elif reason_valid_str:
            if not cleaned_reason or cleaned_reason == NO_REASON_GIVEN:
                violations.append(
                    "reason must cite an approved decision rule when resolved_by is 'evidence' "
                    f"(blank or {NO_REASON_GIVEN!r} is refused)"
                )
            else:
                clean["reason"] = cleaned_reason
    else:
        if reason_valid_str and cleaned_reason:
            clean["reason"] = cleaned_reason

    # 7. defer_trigger
    raw_defer = payload.get("defer_trigger")
    if raw_defer is None:
        if is_deferred:
            violations.append("defer_trigger is required when status is 'deferred'")
    else:
        clean_defer = _clean_text_field(
            raw_defer,
            "defer_trigger",
            violations,
            max_length=MAX_DEFER_TRIGGER_LENGTH,
        )
        if clean_defer is not None:
            clean["defer_trigger"] = clean_defer

    if violations:
        return QuestionVerdict(ok=False, violations=tuple(violations), clean=None)
    return QuestionVerdict(ok=True, violations=(), clean=clean)


# --------------------------------------------------------------------------------------
# v1 -> v2 normalizer and v2 fingerprint (E-04)
# --------------------------------------------------------------------------------------


def normalize_v1_question(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Normalize an ``aw.question/v1`` run record to the in-memory ``aw.question/v2`` shape.

    Returns a shallow copy unchanged when ``raw.get("schema") == QUESTION_SCHEMA_V2``.
    Never truncates text fields so historical reads and fingerprints stay lossless.
    """
    if not isinstance(raw, Mapping):
        raise TypeError("raw question record must be a mapping")
    if raw.get("schema") == QUESTION_SCHEMA_V2:
        return dict(raw)

    raw_text = raw.get("text")
    if raw_text is None:
        raw_text = raw.get("subject_and_purpose", "")
    subject_and_purpose = str(raw_text) if raw_text is not None else ""

    if "gates_verdict" in raw and raw["gates_verdict"] is not None:
        blocking = bool(raw["gates_verdict"])
    elif "blocking" in raw and raw["blocking"] is not None:
        blocking = bool(raw["blocking"])
    else:
        blocking = True

    qid_val = raw.get("question_id")
    if qid_val is None or qid_val == "":
        qid_val = raw.get("qid", "")
    qid = str(qid_val) if qid_val is not None else ""

    aid_val = raw.get("artifact_id6")
    if aid_val is None or aid_val == "":
        aid_val = raw.get("artifact_id", "")
    artifact_id = str(aid_val) if aid_val is not None else ""

    set_id = str(raw.get("set_id") or "")

    raw_aft = raw.get("allow_free_text")
    allow_free_text = True if raw_aft is None else bool(raw_aft)

    raw_unc = raw.get("uncertainty")
    if raw_unc is None:
        uncertainty: Optional[str] = None
    else:
        unc_str = str(raw_unc).strip()
        uncertainty = unc_str if unc_str else None

    # Pair parallel options / option_details into v2 {label, description} objects.
    raw_opts = raw.get("options")
    raw_details = raw.get("option_details")
    details_list: list[Any] = (
        list(raw_details)
        if isinstance(raw_details, Sequence)
        and not isinstance(raw_details, (str, bytes))
        else []
    )

    options_v2: list[dict[str, str]] = []
    if (
        isinstance(raw_opts, Sequence)
        and not isinstance(raw_opts, (str, bytes))
        and len(raw_opts) > 0
    ):
        for idx, opt in enumerate(raw_opts):
            if isinstance(opt, Mapping):
                label = str(opt.get("label") or "").strip()
                desc = str(opt.get("description") or "").strip() or label
            else:
                label = str(opt).strip()
                raw_det = details_list[idx] if idx < len(details_list) else None
                det = str(raw_det).strip() if raw_det is not None else ""
                desc = det if det else label
            options_v2.append({"label": label, "description": desc})

    question_kind = "choice" if options_v2 else "free_text"

    result: dict[str, Any] = {
        "schema": QUESTION_SCHEMA_V2,
        "qid": qid,
        "artifact_id": artifact_id,
        "set_id": set_id,
        "question_kind": question_kind,
        "subject_and_purpose": subject_and_purpose,
        "options": options_v2,
        "blocking": blocking,
        "allow_free_text": allow_free_text,
        "uncertainty": uncertainty,
    }

    # Evidence
    raw_ev = raw.get("evidence")
    ev_list: list[str] = []
    if isinstance(raw_ev, Sequence) and not isinstance(raw_ev, (str, bytes)):
        for item in raw_ev:
            if item is not None and str(item).strip():
                ev_list.append(str(item))
    result["evidence"] = ev_list
    if not ev_list:
        result["evidence_none_reason"] = V1_NO_EVIDENCE_REASON

    # Recommendation
    raw_rec = raw.get("recommendation")
    rec_text = raw_rec.strip() if isinstance(raw_rec, str) else ""
    raw_strength = raw.get("recommendation_strength")
    norm_strength = (
        raw_strength.strip().lower() if isinstance(raw_strength, str) else ""
    )
    option_label_set = {opt["label"] for opt in options_v2}

    if (
        question_kind == "choice"
        and rec_text
        and rec_text in option_label_set
        and norm_strength in RECOMMENDATION_STRENGTHS
    ):
        result["recommendation"] = {
            "option": rec_text,
            "reason": rec_text,
            "strength": norm_strength,
        }
        result["recommendation_strength"] = norm_strength
    else:
        result["recommendation"] = None
        result["recommendation_strength"] = RECOMMENDATION_STRENGTH_NONE
        result["recommendation_absence_reason"] = (
            rec_text if rec_text else V1_NO_RECOMMENDATION_REASON
        )

    # Preserve run-envelope and optional governance keys when present on the source record.
    for key in RUN_ENVELOPE_KEYS:
        if key in raw:
            if key == "clarifies_question_id" and raw[key] is None:
                continue
            result[key] = raw[key]
    for gov_key in (
        "owner",
        "finding_ids",
        "carrier",
        "carrier_evidence",
        "carrier_declined",
    ):
        if gov_key in raw and raw[gov_key] is not None:
            result[gov_key] = raw[gov_key]

    return result


def _normalize_question_text(text: str) -> str:
    """Normalize question text: Unicode NFKC, casefold, collapse whitespace, strip trailing punctuation."""
    s = unicodedata.normalize("NFKC", str(text)).casefold()
    s = " ".join(s.split())
    while s and (
        s[-1].isspace()
        or unicodedata.category(s[-1]).startswith("P")
        or s[-1] in string.punctuation
    ):
        s = s[:-1].rstrip()
    return s


def question_fingerprint_v2(payload: Mapping[str, Any]) -> str:
    """Compute the 16-hex-char SHA-256 fingerprint for an ``aw.question/v2`` (or v1) payload.

    Uses the exact NFKC, casefold, whitespace-collapse, trailing-punctuation-strip, and
    sorted-option-label algorithm of ``runner_shared.question_fingerprint`` over
    ``(payload["subject_and_purpose"], option_labels(payload))`` using stdlib only.
    """
    text = payload.get("subject_and_purpose")
    if text is None:
        text = payload.get("text", "")
    norm_text = _normalize_question_text(str(text))
    labels = option_labels(payload)
    sorted_options = (
        sorted(_normalize_question_text(label) for label in labels) if labels else []
    )
    payload_dict = {
        "options": sorted_options,
        "text": norm_text,
    }
    encoded = json.dumps(
        payload_dict,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()[:16]
