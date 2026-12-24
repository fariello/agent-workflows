"""Outcome envelope, end-marker, quality-objective, finding, and companion JSON validators.

Implements specification ``37jip-mej96`` outcome validation, finding allocation, materiality,
and companion schema verification requirements (``R-22``, ``R-28``, ``R-28a``, ``R-32``,
``R-33``, ``R-39``, Section 6.6, Section 7.1).

Pure stdlib plus existing ``agent_workflows`` seams:
- ``review_findings.SEVERITIES`` and ``review_findings.is_gating``;
- ``config.findings_gate_threshold``;
- ``synth_config.SynthConfigError``;
- ``synth_templates`` allowlists and packaged JSON schemas under
  ``agent_workflows/data/synth/schemas/``.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import (
    Any,
    Dict,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
    Union,
)

from agent_workflows import config as _config
from agent_workflows import review_findings as _review_findings
from agent_workflows import synth_config as _synth_config
from agent_workflows import synth_templates as _synth_templates

# ==================================================================================================
# Constants and closed vocabularies
# ==================================================================================================

SYNTH_OUTCOME_VERSION = 1
SYNTH_SCHEMA_VERSION = 1

END_MARKER: str = _synth_templates.END_MARKER
ALLOWED_STAGES: Tuple[str, ...] = _synth_templates.ALLOWED_STAGES
DOCUMENT_PRODUCING_STAGES: frozenset[str] = _synth_templates.DOCUMENT_PRODUCING_STAGES
GENERATION_STAGES: frozenset[str] = frozenset({"generate-spec", "generate-research"})
SYNTHESIS_STAGES: frozenset[str] = frozenset({"synthesize-spec", "synthesize-research"})

QUALITY_OBJECTIVE_IDS: Tuple[str, ...] = tuple(
    qid for qid, _ in _synth_templates.QUALITY_OBJECTIVES
)
QUALITY_OBJECTIVE_STATUSES: frozenset[str] = frozenset({"applies", "not-applicable"})

FINDING_SEVERITIES: Tuple[str, ...] = _review_findings.SEVERITIES
FINDING_CLASSES: Tuple[str, ...] = (
    "correctness",
    "completeness",
    "consistency",
    "contract",
    "security",
    "feasibility",
    "clarity",
    "style",
)
FINDING_DISPOSITIONS: Tuple[str, ...] = (
    "open",
    "fixed",
    "rejected",
    "deferred",
    "duplicate",
    "superseded",
)
REVISE_DISPOSITIONS: frozenset[str] = frozenset({"fixed", "rejected", "deferred"})
CITATION_VERDICTS: frozenset[str] = frozenset(
    {"verified", "unsupported", "inaccessible", "not-checked"}
)
SELECTION_NEEDS_VALUES: frozenset[str] = frozenset({"maintainer", "none"})
MAX_SELECTION_QUOTE_CHARS: int = 200

ENVELOPE_KEYS: frozenset[str] = frozenset(
    {
        "synth_outcome",
        "run",
        "dispatch",
        "stage",
        "input_digest",
        "subject",
        "subject_revision",
        "documents",
        "findings",
        "dispositions",
        "coverage",
        "matrix",
        "conflicts",
        "claims",
        "sources",
        "quality_objectives",
        "citation_verdicts",
        "selection",
        "notes",
    }
)

REQUIRED_ENVELOPE_KEYS: frozenset[str] = frozenset(
    {"synth_outcome", "run", "dispatch", "stage", "input_digest", "documents"}
)

REQUIRED_COMPANION_FILES: Tuple[Tuple[str, str], ...] = (
    ("run.json", "run.json"),
    ("packet.json", "packet.json"),
    ("obligations.json", "obligations.json"),
)

OPTIONAL_COMPANION_FILES: Tuple[Tuple[str, str], ...] = (
    ("findings.json", "findings.json"),
    ("claims.json", "claims.json"),
    ("journal.json", "journal.json"),
)

_FORBIDDEN_COMPANION_DISPATCH_KEYS: frozenset[str] = frozenset(
    {"session_id", "session_ids"}
)

_SHA256_HEX_RE = re.compile(r"^(?:sha256:)?([0-9a-fA-F]{64})$")
_WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")
_ALLOCATED_FINDING_ID_RE = re.compile(r"^(?P<doc>[a-z0-9-]+)\.F(?P<num>\d{2,})$")
_DOC_ID6_RE = re.compile(r"^[a-z0-9-]+$")
_DISPATCH_COMPANION_RE = re.compile(r"^d\d{3,}\.json$")


# ==================================================================================================
# Error class
# ==================================================================================================


class SynthOutcomeError(_synth_config.SynthConfigError):
    """Fail-closed refusal for malformed, truncated, or invalid synth outcomes and findings."""


# ==================================================================================================
# Data records
# ==================================================================================================


@dataclass(frozen=True)
class OutcomeWarning:
    """Non-fatal warning emitted while validating an outcome envelope."""

    code: str
    field: str
    message: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "code": self.code,
            "field": self.field,
            "message": self.message,
        }


@dataclass(frozen=True)
class ValidatedDocument:
    """One verified outbox document with raw digest and publishable (stripped) text."""

    path: str
    raw_bytes: int
    raw_sha256: str
    publishable_text: str
    end_marker_stripped: bool

    def to_dict(self) -> Dict[str, Any]:
        return {
            "path": self.path,
            "bytes": self.raw_bytes,
            "sha256": self.raw_sha256,
            "end_marker_stripped": self.end_marker_stripped,
        }


@dataclass(frozen=True)
class ValidatedOutcome:
    """Validated stage outcome envelope with warnings and publishable documents."""

    run: str
    dispatch: str
    stage: str
    input_digest: str
    subject: Optional[str]
    subject_revision: Optional[int]
    documents: Tuple[ValidatedDocument, ...]
    findings: Tuple[Dict[str, Any], ...]
    dispositions: Tuple[Dict[str, Any], ...]
    coverage: Optional[Dict[str, Any]]
    matrix: Optional[List[Dict[str, Any]]]
    conflicts: Optional[List[Dict[str, Any]]]
    claims: Optional[List[Dict[str, Any]]]
    sources: Optional[List[Dict[str, Any]]]
    quality_objectives: Optional[Dict[str, Dict[str, str]]]
    citation_verdicts: Optional[Dict[str, str]]
    notes: Optional[str]
    warnings: Tuple[OutcomeWarning, ...] = ()
    ignored_fields: Tuple[str, ...] = ()
    selection: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "synth_outcome": SYNTH_OUTCOME_VERSION,
            "run": self.run,
            "dispatch": self.dispatch,
            "stage": self.stage,
            "input_digest": self.input_digest,
            "subject": self.subject,
            "subject_revision": self.subject_revision,
            "documents": [d.to_dict() for d in self.documents],
            "findings": [copy.deepcopy(f) for f in self.findings],
            "dispositions": [copy.deepcopy(d) for d in self.dispositions],
            "coverage": copy.deepcopy(self.coverage),
            "matrix": copy.deepcopy(self.matrix),
            "conflicts": copy.deepcopy(self.conflicts),
            "claims": copy.deepcopy(self.claims),
            "sources": copy.deepcopy(self.sources),
            "quality_objectives": copy.deepcopy(self.quality_objectives),
            "citation_verdicts": copy.deepcopy(self.citation_verdicts),
            "selection": copy.deepcopy(self.selection),
            "notes": self.notes,
            "warnings": [w.to_dict() for w in self.warnings],
            "ignored_fields": list(self.ignored_fields),
        }


@dataclass(frozen=True)
class AllocationResult:
    """Result of allocating per-document finding IDs (<doc-id6>.F<nn>)."""

    findings: Tuple[Dict[str, Any], ...]
    id_map: Dict[str, str]
    max_allocated: int


@dataclass(frozen=True)
class CompanionDiagnostic:
    """One companion-invalid finding naming the companion-relative path and offending field."""

    path: str
    message: str
    field: Optional[str] = None
    code: str = "companion-invalid"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "code": self.code,
            "path": self.path,
            "field": self.field,
            "message": self.message,
        }


@dataclass(frozen=True)
class CompanionValidationResult:
    """Aggregated companion schema validation result for status --verbose and finalize."""

    valid: bool
    checked_files: Tuple[str, ...]
    diagnostics: Tuple[CompanionDiagnostic, ...]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "valid": self.valid,
            "checked_files": list(self.checked_files),
            "diagnostics": [d.to_dict() for d in self.diagnostics],
        }


# ==================================================================================================
# 1. End-marker validation and outbox path confinement (E-03.1, E-03.2)
# ==================================================================================================


def strip_and_validate_end_marker(
    raw_text: str,
    *,
    doc_label: str = "document",
) -> str:
    """Verify END_MARKER is the final non-empty line, reject mid-document/empty bodies, and strip.

    Allows trailing whitespace or blank lines after the end marker. Fails as 'truncated' if the
    end marker is absent, buried before trailing non-empty content, repeated earlier in the body,
    or leaves an empty body after removal.
    """
    if not isinstance(raw_text, str) or not raw_text.strip():
        raise SynthOutcomeError(
            "truncated",
            f"{doc_label} is empty",
            exit_code=2,
            detail={"document": doc_label, "reason": "empty"},
        )

    lines = raw_text.splitlines()
    last_nonempty_idx: Optional[int] = None
    for idx in range(len(lines) - 1, -1, -1):
        if lines[idx].strip():
            last_nonempty_idx = idx
            break

    if last_nonempty_idx is None:
        raise SynthOutcomeError(
            "truncated",
            f"{doc_label} is empty",
            exit_code=2,
            detail={"document": doc_label, "reason": "empty"},
        )

    final_line = lines[last_nonempty_idx].strip()
    if final_line != END_MARKER:
        raise SynthOutcomeError(
            "truncated",
            f"{doc_label} must end with {END_MARKER!r} as its final non-empty line",
            exit_code=2,
            detail={"document": doc_label, "reason": "missing-end-marker"},
        )

    body_lines = lines[:last_nonempty_idx]
    for line in body_lines:
        if END_MARKER in line:
            raise SynthOutcomeError(
                "truncated",
                f"{doc_label} contains {END_MARKER!r} before the end of the document",
                exit_code=2,
                detail={"document": doc_label, "reason": "mid-document-end-marker"},
            )

    body = "\n".join(body_lines).rstrip("\n")
    if not body.strip():
        raise SynthOutcomeError(
            "truncated",
            f"{doc_label} has an empty body after removing {END_MARKER!r}",
            exit_code=2,
            detail={"document": doc_label, "reason": "marker-only"},
        )

    return body + "\n"


def _resolve_confined_outbox_path(
    outbox_dir: Path,
    raw_path: Any,
    *,
    field_name: str = "documents[].path",
) -> Tuple[str, Path]:
    """Enforce strict outbox confinement BEFORE any file existence or digest check ('malformed')."""
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise SynthOutcomeError(
            "malformed",
            f"{field_name} must be a non-empty relative POSIX path",
            exit_code=2,
            detail={"field": field_name},
        )
    if "\x00" in raw_path:
        raise SynthOutcomeError(
            "malformed",
            f"{field_name} contains a NUL byte",
            exit_code=2,
            detail={"field": field_name},
        )
    cleaned = raw_path.strip()
    if "\\" in cleaned:
        raise SynthOutcomeError(
            "malformed",
            f"{field_name} {cleaned!r} must be a POSIX relative path without backslashes",
            exit_code=2,
            detail={"field": field_name, "path": cleaned},
        )
    if cleaned.startswith("/") or _WINDOWS_DRIVE_RE.match(cleaned):
        raise SynthOutcomeError(
            "malformed",
            f"{field_name} {cleaned!r} must be relative to the outbox, not absolute",
            exit_code=2,
            detail={"field": field_name, "path": cleaned},
        )

    posix = PurePosixPath(cleaned)
    if not posix.parts or posix.as_posix() in (".", ""):
        raise SynthOutcomeError(
            "malformed",
            f"{field_name} {cleaned!r} must name a file inside the outbox",
            exit_code=2,
            detail={"field": field_name, "path": cleaned},
        )
    if ".." in posix.parts:
        raise SynthOutcomeError(
            "malformed",
            f"{field_name} {cleaned!r} must not contain '..' traversal segments",
            exit_code=2,
            detail={"field": field_name, "path": cleaned},
        )

    resolved_outbox = Path(outbox_dir).resolve()
    walk = Path(outbox_dir)
    for part in posix.parts:
        walk = walk / part
        if walk.is_symlink():
            raise SynthOutcomeError(
                "malformed",
                f"{field_name} {cleaned!r} traverses a symlink inside the outbox",
                exit_code=2,
                detail={"field": field_name, "path": cleaned},
            )

    try:
        resolved_target = walk.resolve()
    except OSError as exc:
        raise SynthOutcomeError(
            "malformed",
            f"cannot resolve {field_name} {cleaned!r}: {exc}",
            exit_code=2,
            detail={"field": field_name, "path": cleaned},
        ) from exc

    try:
        rel = resolved_target.relative_to(resolved_outbox)
    except ValueError:
        raise SynthOutcomeError(
            "malformed",
            f"{field_name} {cleaned!r} resolves outside the outbox directory",
            exit_code=2,
            detail={"field": field_name, "path": cleaned},
        ) from None

    if not rel.parts:
        raise SynthOutcomeError(
            "malformed",
            f"{field_name} {cleaned!r} resolves to the outbox directory itself",
            exit_code=2,
            detail={"field": field_name, "path": cleaned},
        )

    return posix.as_posix(), resolved_target


def _normalize_sha256_hex(raw: Any, *, field_name: str) -> str:
    if not isinstance(raw, str):
        raise SynthOutcomeError(
            "malformed",
            f"{field_name} must be a 64-character hexadecimal SHA-256 string",
            exit_code=2,
            detail={"field": field_name},
        )
    m = _SHA256_HEX_RE.match(raw.strip())
    if not m:
        raise SynthOutcomeError(
            "malformed",
            f"{field_name} is not a valid SHA-256 hex digest: {raw!r}",
            exit_code=2,
            detail={"field": field_name},
        )
    return m.group(1).lower()


# ==================================================================================================
# 2. Quality objectives Q-1..Q-9 and citation verdicts (E-03.3, E-03.4)
# ==================================================================================================


def validate_quality_objectives(raw: Any) -> Dict[str, Dict[str, str]]:
    """Validate Q-1..Q-9 applies/not-applicable declarations with a one-sentence reason each."""
    if raw is None:
        raise SynthOutcomeError(
            "malformed",
            "generation outcome must include quality_objectives for Q-1 through Q-9",
            exit_code=2,
            detail={"field": "quality_objectives"},
        )

    normalized_input: Dict[str, Any] = {}
    if isinstance(raw, Mapping):
        for k, v in raw.items():
            normalized_input[str(k)] = v
    elif isinstance(raw, list):
        for idx, item in enumerate(raw):
            if not isinstance(item, Mapping):
                raise SynthOutcomeError(
                    "malformed",
                    f"quality_objectives[{idx}] must be an object",
                    exit_code=2,
                    detail={"field": f"quality_objectives[{idx}]"},
                )
            qid = item.get("id")
            if not isinstance(qid, str) or not qid.strip():
                raise SynthOutcomeError(
                    "malformed",
                    f"quality_objectives[{idx}].id must be a non-empty string",
                    exit_code=2,
                    detail={"field": f"quality_objectives[{idx}].id"},
                )
            clean_qid = qid.strip()
            if clean_qid in normalized_input:
                raise SynthOutcomeError(
                    "malformed",
                    f"duplicate quality objective {clean_qid!r}",
                    exit_code=2,
                    detail={"field": "quality_objectives", "id": clean_qid},
                )
            normalized_input[clean_qid] = item
    else:
        raise SynthOutcomeError(
            "malformed",
            "quality_objectives must be an object keyed by Q-1..Q-9 (or a list of entries)",
            exit_code=2,
            detail={"field": "quality_objectives"},
        )

    unknown = sorted(set(normalized_input.keys()) - set(QUALITY_OBJECTIVE_IDS))
    if unknown:
        raise SynthOutcomeError(
            "malformed",
            f"unknown quality objective key(s): {', '.join(unknown)}",
            exit_code=2,
            detail={"field": "quality_objectives", "unknown": unknown},
        )

    missing = [qid for qid in QUALITY_OBJECTIVE_IDS if qid not in normalized_input]
    if missing:
        raise SynthOutcomeError(
            "malformed",
            f"quality_objectives is missing required objective(s): {', '.join(missing)}",
            exit_code=2,
            detail={"field": "quality_objectives", "missing": missing},
        )

    result: Dict[str, Dict[str, str]] = {}
    for qid in QUALITY_OBJECTIVE_IDS:
        entry = normalized_input[qid]
        if not isinstance(entry, Mapping):
            raise SynthOutcomeError(
                "malformed",
                f"quality_objectives.{qid} must be an object with 'status' and 'reason'",
                exit_code=2,
                detail={"field": f"quality_objectives.{qid}"},
            )
        raw_status = entry.get("status")
        if (
            not isinstance(raw_status, str)
            or raw_status.strip().lower() not in QUALITY_OBJECTIVE_STATUSES
        ):
            raise SynthOutcomeError(
                "malformed",
                f"quality_objectives.{qid}.status must be 'applies' or 'not-applicable' "
                f"(got {raw_status!r})",
                exit_code=2,
                detail={"field": f"quality_objectives.{qid}.status"},
            )
        raw_reason = entry.get("reason")
        if (
            not isinstance(raw_reason, str)
            or not raw_reason.strip()
            or "\n" in raw_reason.strip()
        ):
            raise SynthOutcomeError(
                "malformed",
                f"quality_objectives.{qid}.reason must be a non-empty one-sentence string",
                exit_code=2,
                detail={"field": f"quality_objectives.{qid}.reason"},
            )
        result[qid] = {
            "status": raw_status.strip().lower(),
            "reason": raw_reason.strip(),
        }

    return result


def validate_citation_verdicts(raw: Any) -> Optional[Dict[str, str]]:
    """Validate optional verify citation_verdicts against the closed 4-value enum."""
    if raw is None:
        return None
    out: Dict[str, str] = {}
    if isinstance(raw, Mapping):
        for sid, val in raw.items():
            clean_sid = str(sid).strip()
            if not clean_sid:
                raise SynthOutcomeError(
                    "malformed",
                    "citation_verdicts keys must be non-empty source IDs",
                    exit_code=2,
                    detail={"field": "citation_verdicts"},
                )
            verdict_val = val.get("verdict") if isinstance(val, Mapping) else val
            if (
                not isinstance(verdict_val, str)
                or verdict_val.strip().lower() not in CITATION_VERDICTS
            ):
                raise SynthOutcomeError(
                    "malformed",
                    f"citation_verdicts.{clean_sid} has invalid verdict {verdict_val!r}; "
                    f"expected one of {sorted(CITATION_VERDICTS)}",
                    exit_code=2,
                    detail={"field": f"citation_verdicts.{clean_sid}"},
                )
            out[clean_sid] = verdict_val.strip().lower()
        return out

    if isinstance(raw, list):
        for idx, item in enumerate(raw):
            if not isinstance(item, Mapping):
                raise SynthOutcomeError(
                    "malformed",
                    f"citation_verdicts[{idx}] must be an object",
                    exit_code=2,
                    detail={"field": f"citation_verdicts[{idx}]"},
                )
            sid = item.get("source_id") or item.get("id")
            if not isinstance(sid, str) or not sid.strip():
                raise SynthOutcomeError(
                    "malformed",
                    f"citation_verdicts[{idx}] missing non-empty source_id/id",
                    exit_code=2,
                    detail={"field": f"citation_verdicts[{idx}].source_id"},
                )
            verdict_val = item.get("verdict")
            if (
                not isinstance(verdict_val, str)
                or verdict_val.strip().lower() not in CITATION_VERDICTS
            ):
                raise SynthOutcomeError(
                    "malformed",
                    f"citation_verdicts[{idx}].verdict {verdict_val!r} is not in "
                    f"{sorted(CITATION_VERDICTS)}",
                    exit_code=2,
                    detail={"field": f"citation_verdicts[{idx}].verdict"},
                )
            out[sid.strip()] = verdict_val.strip().lower()
        return out

    raise SynthOutcomeError(
        "malformed",
        "citation_verdicts must be an object or list of verdict objects",
        exit_code=2,
        detail={"field": "citation_verdicts"},
    )


def validate_selection_payload(raw: Any) -> Dict[str, Any]:
    """Validate a select-synthesis 'selection' payload and return a normalized copy."""
    if not isinstance(raw, Mapping):
        raise SynthOutcomeError(
            "malformed",
            "outcome.json 'selection' must be a JSON object",
            exit_code=2,
            detail={"field": "selection"},
        )

    if "selected" not in raw:
        raise SynthOutcomeError(
            "malformed",
            "selection must include required key 'selected'",
            exit_code=2,
            detail={"field": "selection.selected"},
        )
    if "rationale" not in raw:
        raise SynthOutcomeError(
            "malformed",
            "selection must include required key 'rationale'",
            exit_code=2,
            detail={"field": "selection.rationale"},
        )

    raw_rationale = raw.get("rationale")
    if not isinstance(raw_rationale, str) or not raw_rationale.strip():
        raise SynthOutcomeError(
            "malformed",
            "selection.rationale must be a non-empty string",
            exit_code=2,
            detail={"field": "selection.rationale"},
        )
    clean_rationale = raw_rationale.strip()

    raw_needs = raw.get("needs")
    clean_needs: Optional[str] = None
    if raw_needs is not None:
        if (
            not isinstance(raw_needs, str)
            or raw_needs.strip().lower() not in SELECTION_NEEDS_VALUES
        ):
            raise SynthOutcomeError(
                "malformed",
                f"selection.needs must be 'maintainer', 'none', or null (got {raw_needs!r})",
                exit_code=2,
                detail={"field": "selection.needs"},
            )
        clean_needs = raw_needs.strip().lower()

    raw_selected = raw.get("selected")
    clean_selected: Optional[str] = None
    if raw_selected is not None:
        if not isinstance(raw_selected, str) or not raw_selected.strip():
            raise SynthOutcomeError(
                "malformed",
                "selection.selected must be a non-empty string or null",
                exit_code=2,
                detail={"field": "selection.selected"},
            )
        clean_selected = raw_selected.strip()

    if clean_selected is None:
        if clean_needs != "maintainer":
            raise SynthOutcomeError(
                "malformed",
                "selection.selected is null without selection.needs == 'maintainer'",
                exit_code=2,
                detail={"field": "selection.selected"},
            )
    else:
        if clean_needs == "maintainer":
            raise SynthOutcomeError(
                "malformed",
                "selection cannot set both a non-null 'selected' label and needs == 'maintainer'",
                exit_code=2,
                detail={"field": "selection.needs"},
            )

    raw_recommendation = raw.get("recommendation")
    clean_recommendation: Optional[str] = None
    if raw_recommendation is not None:
        if not isinstance(raw_recommendation, str) or not raw_recommendation.strip():
            raise SynthOutcomeError(
                "malformed",
                "selection.recommendation must be a non-empty string or null",
                exit_code=2,
                detail={"field": "selection.recommendation"},
            )
        clean_recommendation = raw_recommendation.strip()

    raw_notes = raw.get("unselected_notes")
    normalized_notes: Optional[List[Dict[str, Any]]] = None
    if raw_notes is not None:
        if not isinstance(raw_notes, list):
            raise SynthOutcomeError(
                "malformed",
                "selection.unselected_notes must be a list or null",
                exit_code=2,
                detail={"field": "selection.unselected_notes"},
            )
        normalized_notes = []
        for idx, item in enumerate(raw_notes):
            prefix = f"selection.unselected_notes[{idx}]"
            if not isinstance(item, Mapping):
                raise SynthOutcomeError(
                    "malformed",
                    f"{prefix} must be a JSON object",
                    exit_code=2,
                    detail={"field": prefix},
                )
            raw_label = item.get("label")
            if not isinstance(raw_label, str) or not raw_label.strip():
                raise SynthOutcomeError(
                    "malformed",
                    f"{prefix}.label must be a non-empty string",
                    exit_code=2,
                    detail={"field": f"{prefix}.label"},
                )
            raw_item_rat = item.get("rationale")
            if not isinstance(raw_item_rat, str) or not raw_item_rat.strip():
                raise SynthOutcomeError(
                    "malformed",
                    f"{prefix}.rationale must be a non-empty string",
                    exit_code=2,
                    detail={"field": f"{prefix}.rationale"},
                )
            raw_topic = item.get("topic")
            clean_topic: Optional[str] = None
            if raw_topic is not None:
                if not isinstance(raw_topic, str):
                    raise SynthOutcomeError(
                        "malformed",
                        f"{prefix}.topic must be a string or null",
                        exit_code=2,
                        detail={"field": f"{prefix}.topic"},
                    )
                clean_topic = raw_topic.strip() or None

            raw_anchor = item.get("anchor")
            clean_anchor: Optional[str] = None
            if raw_anchor is not None:
                if not isinstance(raw_anchor, str):
                    raise SynthOutcomeError(
                        "malformed",
                        f"{prefix}.anchor must be a string or null",
                        exit_code=2,
                        detail={"field": f"{prefix}.anchor"},
                    )
                clean_anchor = raw_anchor.strip() or None

            raw_quote = item.get("quote")
            clean_quote: Optional[str] = None
            if raw_quote is not None:
                if not isinstance(raw_quote, str):
                    raise SynthOutcomeError(
                        "malformed",
                        f"{prefix}.quote must be a string or null",
                        exit_code=2,
                        detail={"field": f"{prefix}.quote"},
                    )
                norm_quote = " ".join(raw_quote.strip().split())
                if len(norm_quote) > MAX_SELECTION_QUOTE_CHARS:
                    raise SynthOutcomeError(
                        "malformed",
                        f"{prefix}.quote exceeds {MAX_SELECTION_QUOTE_CHARS} "
                        f"whitespace-normalized characters (got {len(norm_quote)})",
                        exit_code=2,
                        detail={
                            "field": f"{prefix}.quote",
                            "length": len(norm_quote),
                            "max_length": MAX_SELECTION_QUOTE_CHARS,
                        },
                    )
                clean_quote = norm_quote or None

            normalized_notes.append(
                {
                    "label": raw_label.strip(),
                    "rationale": raw_item_rat.strip(),
                    "topic": clean_topic,
                    "quote": clean_quote,
                    "anchor": clean_anchor,
                }
            )

    return {
        "selected": clean_selected,
        "rationale": clean_rationale,
        "needs": clean_needs,
        "recommendation": clean_recommendation,
        "unselected_notes": normalized_notes,
    }


# ==================================================================================================
# 3. Findings validation, per-document allocation, materiality, and revise dispositions (E-03.5)
# ==================================================================================================


def validate_finding_entry(
    raw: Any,
    *,
    require_history: bool = False,
    require_allocated_id: bool = False,
    field_prefix: str = "finding",
) -> Dict[str, Any]:
    """Validate one finding record and return a normalized copy ('malformed' on any defect)."""
    if not isinstance(raw, Mapping):
        raise SynthOutcomeError(
            "malformed",
            f"{field_prefix} must be a JSON object",
            exit_code=2,
            detail={"field": field_prefix},
        )

    fid = raw.get("id")
    if not isinstance(fid, str) or not fid.strip():
        raise SynthOutcomeError(
            "malformed",
            f"{field_prefix}.id must be a non-empty string",
            exit_code=2,
            detail={"field": f"{field_prefix}.id"},
        )
    clean_id = fid.strip()
    if require_allocated_id and not _ALLOCATED_FINDING_ID_RE.match(clean_id):
        raise SynthOutcomeError(
            "malformed",
            f"{field_prefix}.id {clean_id!r} must match '<doc-id6>.F<nn>'",
            exit_code=2,
            detail={"field": f"{field_prefix}.id"},
        )

    raw_sev = raw.get("severity")
    if not isinstance(raw_sev, str) or not raw_sev.strip():
        raise SynthOutcomeError(
            "malformed",
            f"{field_prefix}.severity must be a non-empty string",
            exit_code=2,
            detail={"field": f"{field_prefix}.severity"},
        )
    sev = raw_sev.strip().lower()
    if sev not in FINDING_SEVERITIES:
        raise SynthOutcomeError(
            "malformed",
            f"{field_prefix}.severity {raw_sev!r} is not in {FINDING_SEVERITIES}",
            exit_code=2,
            detail={"field": f"{field_prefix}.severity", "severity": raw_sev},
        )

    raw_cls = raw.get("class")
    if not isinstance(raw_cls, str) or not raw_cls.strip():
        raise SynthOutcomeError(
            "malformed",
            f"{field_prefix}.class must be a non-empty string",
            exit_code=2,
            detail={"field": f"{field_prefix}.class"},
        )
    cls = raw_cls.strip().lower()
    if cls not in FINDING_CLASSES:
        raise SynthOutcomeError(
            "malformed",
            f"{field_prefix}.class {raw_cls!r} is not in {FINDING_CLASSES}",
            exit_code=2,
            detail={"field": f"{field_prefix}.class", "class": raw_cls},
        )

    raw_affects = raw.get("affects")
    if not isinstance(raw_affects, list) or not raw_affects:
        raise SynthOutcomeError(
            "malformed",
            f"{field_prefix}.affects must be a non-empty list of strings",
            exit_code=2,
            detail={"field": f"{field_prefix}.affects"},
        )
    affects: List[str] = []
    for idx, item in enumerate(raw_affects):
        if not isinstance(item, str) or not item.strip():
            raise SynthOutcomeError(
                "malformed",
                f"{field_prefix}.affects[{idx}] must be a non-empty string",
                exit_code=2,
                detail={"field": f"{field_prefix}.affects[{idx}]"},
            )
        affects.append(item.strip())

    raw_evidence = raw.get("evidence")
    if not isinstance(raw_evidence, str) or not raw_evidence.strip():
        raise SynthOutcomeError(
            "malformed",
            f"{field_prefix}.evidence must be a non-empty string",
            exit_code=2,
            detail={"field": f"{field_prefix}.evidence"},
        )

    raw_remedy = raw.get("remedy")
    if not isinstance(raw_remedy, str) or not raw_remedy.strip():
        raise SynthOutcomeError(
            "malformed",
            f"{field_prefix}.remedy must be a non-empty string",
            exit_code=2,
            detail={"field": f"{field_prefix}.remedy"},
        )

    raw_disp = raw.get("disposition")
    if not isinstance(raw_disp, str) or not raw_disp.strip():
        raise SynthOutcomeError(
            "malformed",
            f"{field_prefix}.disposition must be a non-empty string",
            exit_code=2,
            detail={"field": f"{field_prefix}.disposition"},
        )
    disp = raw_disp.strip().lower()
    if disp not in FINDING_DISPOSITIONS:
        raise SynthOutcomeError(
            "malformed",
            f"{field_prefix}.disposition {raw_disp!r} is not in {FINDING_DISPOSITIONS}",
            exit_code=2,
            detail={"field": f"{field_prefix}.disposition"},
        )

    raw_history = raw.get("history")
    if raw_history is None:
        if require_history:
            raise SynthOutcomeError(
                "malformed",
                f"{field_prefix}.history is required and must be a list",
                exit_code=2,
                detail={"field": f"{field_prefix}.history"},
            )
        history: List[Any] = []
    elif isinstance(raw_history, list):
        history = copy.deepcopy(raw_history)
    else:
        raise SynthOutcomeError(
            "malformed",
            f"{field_prefix}.history must be a list",
            exit_code=2,
            detail={"field": f"{field_prefix}.history"},
        )

    normalized: Dict[str, Any] = dict(raw)
    normalized["id"] = clean_id
    normalized["severity"] = sev
    normalized["class"] = cls
    normalized["affects"] = affects
    normalized["evidence"] = raw_evidence.strip()
    normalized["remedy"] = raw_remedy.strip()
    normalized["disposition"] = disp
    normalized["history"] = history
    return normalized


def is_finding_material(
    severity: str,
    finding_class: str,
    repo_root: Union[str, Path],
) -> bool:
    """Return True iff finding is material under repo policy threshold and not class 'style'.

    Validates severity strictly against review_findings.SEVERITIES before calling is_gating so
    unknown severity typos fail closed ('malformed') rather than failing open.
    """
    if not isinstance(severity, str) or not severity.strip():
        raise SynthOutcomeError(
            "malformed",
            f"severity must be a non-empty string (got {severity!r})",
            exit_code=2,
        )
    sev = severity.strip().lower()
    if sev not in FINDING_SEVERITIES:
        raise SynthOutcomeError(
            "malformed",
            f"unknown finding severity {severity!r}; expected one of {FINDING_SEVERITIES}",
            exit_code=2,
            detail={"severity": severity},
        )
    if not isinstance(finding_class, str) or not finding_class.strip():
        raise SynthOutcomeError(
            "malformed",
            f"finding class must be a non-empty string (got {finding_class!r})",
            exit_code=2,
        )
    cls = finding_class.strip().lower()
    if cls not in FINDING_CLASSES:
        raise SynthOutcomeError(
            "malformed",
            f"unknown finding class {finding_class!r}; expected one of {FINDING_CLASSES}",
            exit_code=2,
            detail={"class": finding_class},
        )
    threshold = _config.findings_gate_threshold(repo_root)
    return bool(_review_findings.is_gating(sev, threshold) and cls != "style")


def highest_allocated_finding_number(
    doc_id6: str,
    existing_findings: Sequence[Mapping[str, Any]] = (),
    *,
    max_allocated: int = 0,
) -> int:
    """Compute highest previously allocated F<nn> number for doc_id6 (never reused)."""
    if (
        isinstance(max_allocated, bool)
        or not isinstance(max_allocated, int)
        or max_allocated < 0
    ):
        raise SynthOutcomeError(
            "malformed",
            f"max_allocated must be a non-negative integer (got {max_allocated!r})",
            exit_code=2,
        )
    high = max_allocated
    prefix = f"{doc_id6}.F"
    for item in existing_findings:
        raw_id = item.get("id")
        if not isinstance(raw_id, str) or not raw_id.startswith(prefix):
            continue
        suffix = raw_id[len(prefix) :]
        if suffix.isdigit():
            high = max(high, int(suffix))
    return high


def allocate_findings(
    doc_id6: str,
    proposed_findings: Sequence[Mapping[str, Any]],
    *,
    existing_findings: Sequence[Mapping[str, Any]] = (),
    max_allocated: int = 0,
    iteration: int = 1,
    actor: str = "reviewer",
) -> AllocationResult:
    """Validate and monotonically allocate permanent <doc-id6>.F<nn> IDs from max_allocated + 1.

    Maps participant temporary IDs (such as 'new-1') to permanent IDs, never reuses any prior
    number, and populates a history entry on each allocated finding.
    """
    clean_doc = str(doc_id6 or "").strip()
    if not _DOC_ID6_RE.match(clean_doc):
        raise SynthOutcomeError(
            "malformed",
            f"invalid doc_id6 for finding allocation: {doc_id6!r}",
            exit_code=2,
        )

    high = highest_allocated_finding_number(
        clean_doc, existing_findings, max_allocated=max_allocated
    )
    allocated: List[Dict[str, Any]] = []
    id_map: Dict[str, str] = {}
    seen_temp: set[str] = set()

    for idx, raw in enumerate(proposed_findings):
        validated = validate_finding_entry(
            raw,
            require_history=False,
            require_allocated_id=False,
            field_prefix=f"findings[{idx}]",
        )
        temp_id = validated["id"]
        if temp_id in seen_temp:
            raise SynthOutcomeError(
                "malformed",
                f"duplicate temporary finding id {temp_id!r} in proposed findings",
                exit_code=2,
                detail={"id": temp_id},
            )
        seen_temp.add(temp_id)

        high += 1
        perm_id = f"{clean_doc}.F{high:02d}"
        id_map[temp_id] = perm_id

        record = copy.deepcopy(validated)
        record["id"] = perm_id
        record["doc_id6"] = clean_doc
        if not record["history"]:
            record["history"] = [
                {
                    "iteration": int(iteration),
                    "actor": str(actor),
                    "disposition": record["disposition"],
                }
            ]
        allocated.append(record)

    return AllocationResult(
        findings=tuple(allocated),
        id_map=id_map,
        max_allocated=high,
    )


def validate_revise_dispositions(
    raw_dispositions: Any,
    *,
    open_material_finding_ids: Optional[Sequence[str]] = None,
) -> Tuple[Dict[str, Any], ...]:
    """Validate revise stage dispositions per R-33 ('fixed'+section, 'rejected'+rationale, 'deferred'+open_question_id)."""
    if not isinstance(raw_dispositions, list):
        raise SynthOutcomeError(
            "malformed",
            "revise outcome must include a 'dispositions' list",
            exit_code=2,
            detail={"field": "dispositions"},
        )

    validated: List[Dict[str, Any]] = []
    seen_ids: set[str] = set()

    for idx, raw in enumerate(raw_dispositions):
        prefix = f"dispositions[{idx}]"
        if not isinstance(raw, Mapping):
            raise SynthOutcomeError(
                "malformed",
                f"{prefix} must be a JSON object",
                exit_code=2,
                detail={"field": prefix},
            )
        fid = raw.get("id")
        if not isinstance(fid, str) or not fid.strip():
            raise SynthOutcomeError(
                "malformed",
                f"{prefix}.id must be a non-empty finding id",
                exit_code=2,
                detail={"field": f"{prefix}.id"},
            )
        clean_id = fid.strip()
        if clean_id in seen_ids:
            raise SynthOutcomeError(
                "malformed",
                f"duplicate disposition for finding {clean_id!r}",
                exit_code=2,
                detail={"field": prefix, "id": clean_id},
            )
        seen_ids.add(clean_id)

        raw_disp = raw.get("disposition")
        if (
            not isinstance(raw_disp, str)
            or raw_disp.strip().lower() not in REVISE_DISPOSITIONS
        ):
            raise SynthOutcomeError(
                "malformed",
                f"{prefix}.disposition must be one of {sorted(REVISE_DISPOSITIONS)} "
                f"(got {raw_disp!r})",
                exit_code=2,
                detail={"field": f"{prefix}.disposition", "id": clean_id},
            )
        disp = raw_disp.strip().lower()

        entry: Dict[str, Any] = {"id": clean_id, "disposition": disp}
        if disp == "fixed":
            sec = raw.get("section")
            if not isinstance(sec, str) or not sec.strip():
                raise SynthOutcomeError(
                    "malformed",
                    f"{prefix} ({clean_id}) disposition 'fixed' requires non-empty 'section'",
                    exit_code=2,
                    detail={"field": f"{prefix}.section", "id": clean_id},
                )
            entry["section"] = sec.strip()
        elif disp == "rejected":
            rat = raw.get("rationale")
            if not isinstance(rat, str) or not rat.strip():
                raise SynthOutcomeError(
                    "malformed",
                    f"{prefix} ({clean_id}) disposition 'rejected' requires non-empty 'rationale'",
                    exit_code=2,
                    detail={"field": f"{prefix}.rationale", "id": clean_id},
                )
            entry["rationale"] = rat.strip()
        elif disp == "deferred":
            oq = raw.get("open_question_id")
            if not isinstance(oq, str) or not oq.strip():
                raise SynthOutcomeError(
                    "malformed",
                    f"{prefix} ({clean_id}) disposition 'deferred' requires non-empty 'open_question_id'",
                    exit_code=2,
                    detail={"field": f"{prefix}.open_question_id", "id": clean_id},
                )
            entry["open_question_id"] = oq.strip()

        validated.append(entry)

    if open_material_finding_ids is not None:
        required_ids = [
            str(x).strip() for x in open_material_finding_ids if str(x).strip()
        ]
        missing = [fid for fid in required_ids if fid not in seen_ids]
        if missing:
            raise SynthOutcomeError(
                "malformed",
                f"revise dispositions missing open material finding(s): {', '.join(missing)}",
                exit_code=2,
                detail={"field": "dispositions", "missing": missing},
            )

    return tuple(validated)


# ==================================================================================================
# 4. Outcome envelope validation (E-03.1..E-03.4)
# ==================================================================================================


def validate_outcome_payload(
    payload: Any,
    *,
    outbox_dir: Path,
    expected_run: str,
    expected_dispatch: str,
    expected_stage: str,
    expected_input_digest: str,
    open_material_finding_ids: Optional[Sequence[str]] = None,
) -> ValidatedOutcome:
    """Validate a parsed outcome.json mapping against the dispatch contract and outbox files."""
    if expected_stage not in ALLOWED_STAGES:
        raise SynthOutcomeError(
            "malformed",
            f"unknown expected stage {expected_stage!r}",
            exit_code=2,
        )
    if not isinstance(payload, Mapping):
        raise SynthOutcomeError(
            "malformed",
            "outcome.json must contain a JSON object",
            exit_code=2,
        )

    # 1. Ignore undefined keys (e.g. score, rating, complete) and emit 'ignored-field' warnings
    warnings: List[OutcomeWarning] = []
    ignored_fields: List[str] = []
    for k in sorted(payload.keys()):
        ks = str(k)
        if ks not in ENVELOPE_KEYS:
            ignored_fields.append(ks)
            warnings.append(
                OutcomeWarning(
                    code="ignored-field",
                    field=ks,
                    message=f"undefined outcome key {ks!r} was ignored (R-39)",
                )
            )

    # 2. Validate version and required top-level envelope keys
    raw_version = payload.get("synth_outcome")
    if isinstance(raw_version, bool) or raw_version != SYNTH_OUTCOME_VERSION:
        raise SynthOutcomeError(
            "malformed",
            f"outcome.json synth_outcome must be integer {SYNTH_OUTCOME_VERSION} "
            f"(got {raw_version!r})",
            exit_code=2,
            detail={"field": "synth_outcome"},
        )

    missing_keys = sorted(k for k in REQUIRED_ENVELOPE_KEYS if k not in payload)
    if missing_keys:
        raise SynthOutcomeError(
            "malformed",
            f"outcome.json missing required key(s): {', '.join(missing_keys)}",
            exit_code=2,
            detail={"missing": missing_keys},
        )

    run_val = payload.get("run")
    if not isinstance(run_val, str) or run_val != expected_run:
        raise SynthOutcomeError(
            "malformed",
            f"outcome.json run mismatch: expected {expected_run!r}, got {run_val!r}",
            exit_code=2,
            detail={"field": "run", "expected": expected_run, "actual": run_val},
        )

    dispatch_val = payload.get("dispatch")
    if not isinstance(dispatch_val, str) or dispatch_val != expected_dispatch:
        raise SynthOutcomeError(
            "malformed",
            f"outcome.json dispatch mismatch: expected {expected_dispatch!r}, got {dispatch_val!r}",
            exit_code=2,
            detail={
                "field": "dispatch",
                "expected": expected_dispatch,
                "actual": dispatch_val,
            },
        )

    stage_val = payload.get("stage")
    if not isinstance(stage_val, str) or stage_val != expected_stage:
        raise SynthOutcomeError(
            "malformed",
            f"outcome.json stage mismatch: expected {expected_stage!r}, got {stage_val!r}",
            exit_code=2,
            detail={"field": "stage", "expected": expected_stage, "actual": stage_val},
        )

    digest_val = payload.get("input_digest")
    if not isinstance(digest_val, str) or digest_val != expected_input_digest:
        raise SynthOutcomeError(
            "malformed",
            f"outcome.json input_digest mismatch: expected {expected_input_digest!r}, "
            f"got {digest_val!r}",
            exit_code=2,
            detail={
                "field": "input_digest",
                "expected": expected_input_digest,
                "actual": digest_val,
            },
        )

    # Subject & subject_revision
    subject_val = payload.get("subject")
    if subject_val is not None and (
        not isinstance(subject_val, str) or not subject_val.strip()
    ):
        raise SynthOutcomeError(
            "malformed",
            "outcome.json 'subject' must be a non-empty string or null",
            exit_code=2,
            detail={"field": "subject"},
        )
    subject_rev_val = payload.get("subject_revision")
    if subject_rev_val is not None and (
        isinstance(subject_rev_val, bool)
        or not isinstance(subject_rev_val, int)
        or subject_rev_val < 0
    ):
        raise SynthOutcomeError(
            "malformed",
            "outcome.json 'subject_revision' must be a non-negative integer or null",
            exit_code=2,
            detail={"field": "subject_revision"},
        )

    if expected_stage in ("review", "revise"):
        if not subject_val:
            raise SynthOutcomeError(
                "malformed",
                f"stage {expected_stage!r} requires non-empty 'subject'",
                exit_code=2,
                detail={"field": "subject"},
            )
        if subject_rev_val is None:
            raise SynthOutcomeError(
                "malformed",
                f"stage {expected_stage!r} requires integer 'subject_revision'",
                exit_code=2,
                detail={"field": "subject_revision"},
            )
    elif expected_stage == "integrate-review" and not subject_val:
        raise SynthOutcomeError(
            "malformed",
            "stage 'integrate-review' requires non-empty 'subject'",
            exit_code=2,
            detail={"field": "subject"},
        )

    # 3. Documents: strict outbox confinement FIRST ('malformed'), raw bytes/sha256 & end marker SECOND ('truncated')
    raw_docs = payload.get("documents")
    if not isinstance(raw_docs, list):
        raise SynthOutcomeError(
            "malformed",
            "outcome.json 'documents' must be a list",
            exit_code=2,
            detail={"field": "documents"},
        )
    is_doc_stage = expected_stage in DOCUMENT_PRODUCING_STAGES
    if is_doc_stage and not raw_docs:
        raise SynthOutcomeError(
            "truncated",
            f"document-producing stage {expected_stage!r} declared zero documents",
            exit_code=2,
            detail={"field": "documents"},
        )
    if not is_doc_stage and raw_docs:
        raise SynthOutcomeError(
            "malformed",
            f"non-document stage {expected_stage!r} must declare an empty 'documents' list",
            exit_code=2,
            detail={"field": "documents"},
        )

    validated_docs: List[ValidatedDocument] = []
    seen_doc_paths: set[str] = set()
    for idx, doc_entry in enumerate(raw_docs):
        if not isinstance(doc_entry, Mapping):
            raise SynthOutcomeError(
                "malformed",
                f"documents[{idx}] must be an object with path, bytes, and sha256",
                exit_code=2,
                detail={"field": f"documents[{idx}]"},
            )
        rel_posix, resolved_file = _resolve_confined_outbox_path(
            outbox_dir,
            doc_entry.get("path"),
            field_name=f"documents[{idx}].path",
        )
        if rel_posix in seen_doc_paths:
            raise SynthOutcomeError(
                "malformed",
                f"duplicate document path in outcome.json: {rel_posix!r}",
                exit_code=2,
                detail={"field": f"documents[{idx}].path", "path": rel_posix},
            )
        seen_doc_paths.add(rel_posix)

        declared_bytes = doc_entry.get("bytes")
        if (
            isinstance(declared_bytes, bool)
            or not isinstance(declared_bytes, int)
            or declared_bytes <= 0
        ):
            raise SynthOutcomeError(
                "malformed",
                f"documents[{idx}].bytes must be a positive integer",
                exit_code=2,
                detail={"field": f"documents[{idx}].bytes"},
            )
        declared_sha = _normalize_sha256_hex(
            doc_entry.get("sha256"), field_name=f"documents[{idx}].sha256"
        )

        # Disk verification (raw pre-strip file) -> 'truncated' on missing, empty, or mismatch
        if not resolved_file.is_file():
            raise SynthOutcomeError(
                "truncated",
                f"declared outbox document is missing: {rel_posix}",
                exit_code=2,
                detail={"path": rel_posix, "reason": "missing-file"},
            )
        try:
            raw_bytes = resolved_file.read_bytes()
        except OSError as exc:
            raise SynthOutcomeError(
                "truncated",
                f"cannot read declared outbox document {rel_posix}: {exc}",
                exit_code=2,
                detail={"path": rel_posix, "reason": "read-error"},
            ) from exc

        if not raw_bytes:
            raise SynthOutcomeError(
                "truncated",
                f"declared outbox document is empty: {rel_posix}",
                exit_code=2,
                detail={"path": rel_posix, "reason": "empty-file"},
            )

        actual_bytes = len(raw_bytes)
        if actual_bytes != declared_bytes:
            raise SynthOutcomeError(
                "truncated",
                f"outbox document {rel_posix} byte count mismatch: "
                f"declared {declared_bytes}, actual {actual_bytes}",
                exit_code=2,
                detail={
                    "path": rel_posix,
                    "declared_bytes": declared_bytes,
                    "actual_bytes": actual_bytes,
                },
            )

        actual_sha = hashlib.sha256(raw_bytes).hexdigest()
        if actual_sha != declared_sha:
            raise SynthOutcomeError(
                "truncated",
                f"outbox document {rel_posix} sha256 mismatch: "
                f"declared {declared_sha}, actual {actual_sha}",
                exit_code=2,
                detail={
                    "path": rel_posix,
                    "declared_sha256": declared_sha,
                    "actual_sha256": actual_sha,
                },
            )

        try:
            raw_text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise SynthOutcomeError(
                "malformed",
                f"outbox document {rel_posix} is not valid UTF-8: {exc}",
                exit_code=2,
                detail={"path": rel_posix},
            ) from exc

        if is_doc_stage:
            publishable = strip_and_validate_end_marker(raw_text, doc_label=rel_posix)
            stripped = True
        else:
            publishable = raw_text
            stripped = False

        validated_docs.append(
            ValidatedDocument(
                path=rel_posix,
                raw_bytes=actual_bytes,
                raw_sha256=actual_sha,
                publishable_text=publishable,
                end_marker_stripped=stripped,
            )
        )

    # 4. Stage-specific required structures
    quality_objectives: Optional[Dict[str, Dict[str, str]]] = None
    if expected_stage in GENERATION_STAGES:
        quality_objectives = validate_quality_objectives(
            payload.get("quality_objectives")
        )
    elif payload.get("quality_objectives") is not None:
        quality_objectives = validate_quality_objectives(
            payload.get("quality_objectives")
        )

    coverage = payload.get("coverage")
    if expected_stage in GENERATION_STAGES or expected_stage in SYNTHESIS_STAGES:
        if not isinstance(coverage, Mapping):
            raise SynthOutcomeError(
                "malformed",
                f"stage {expected_stage!r} requires a 'coverage' object mapping obligations to anchors",
                exit_code=2,
                detail={"field": "coverage"},
            )
    elif coverage is not None and not isinstance(coverage, Mapping):
        raise SynthOutcomeError(
            "malformed",
            "outcome.json 'coverage' must be an object or null",
            exit_code=2,
            detail={"field": "coverage"},
        )

    matrix = payload.get("matrix")
    conflicts = payload.get("conflicts")
    if expected_stage in SYNTHESIS_STAGES:
        if not isinstance(matrix, list):
            raise SynthOutcomeError(
                "malformed",
                f"stage {expected_stage!r} requires a 'matrix' list",
                exit_code=2,
                detail={"field": "matrix"},
            )
        if not isinstance(conflicts, list):
            raise SynthOutcomeError(
                "malformed",
                f"stage {expected_stage!r} requires a 'conflicts' list",
                exit_code=2,
                detail={"field": "conflicts"},
            )
    else:
        if matrix is not None and not isinstance(matrix, list):
            raise SynthOutcomeError(
                "malformed",
                "outcome.json 'matrix' must be a list or null",
                exit_code=2,
                detail={"field": "matrix"},
            )
        if conflicts is not None and not isinstance(conflicts, list):
            raise SynthOutcomeError(
                "malformed",
                "outcome.json 'conflicts' must be a list or null",
                exit_code=2,
                detail={"field": "conflicts"},
            )

    claims = payload.get("claims")
    sources = payload.get("sources")
    if expected_stage in ("generate-research", "synthesize-research"):
        if not isinstance(claims, list):
            raise SynthOutcomeError(
                "malformed",
                f"stage {expected_stage!r} requires a 'claims' list",
                exit_code=2,
                detail={"field": "claims"},
            )
        if not isinstance(sources, list):
            raise SynthOutcomeError(
                "malformed",
                f"stage {expected_stage!r} requires a 'sources' list",
                exit_code=2,
                detail={"field": "sources"},
            )
    else:
        if claims is not None and not isinstance(claims, list):
            raise SynthOutcomeError(
                "malformed",
                "outcome.json 'claims' must be a list or null",
                exit_code=2,
                detail={"field": "claims"},
            )
        if sources is not None and not isinstance(sources, list):
            raise SynthOutcomeError(
                "malformed",
                "outcome.json 'sources' must be a list or null",
                exit_code=2,
                detail={"field": "sources"},
            )

    # 5. Findings
    raw_findings = payload.get("findings")
    if expected_stage in ("review", "integrate-review", "verify"):
        if not isinstance(raw_findings, list):
            raise SynthOutcomeError(
                "malformed",
                f"stage {expected_stage!r} requires a 'findings' list",
                exit_code=2,
                detail={"field": "findings"},
            )
    elif raw_findings is not None and not isinstance(raw_findings, list):
        raise SynthOutcomeError(
            "malformed",
            "outcome.json 'findings' must be a list or null",
            exit_code=2,
            detail={"field": "findings"},
        )

    validated_findings: List[Dict[str, Any]] = []
    for idx, f_entry in enumerate(raw_findings or []):
        validated_findings.append(
            validate_finding_entry(
                f_entry,
                require_history=False,
                require_allocated_id=False,
                field_prefix=f"findings[{idx}]",
            )
        )

    # 6. Dispositions
    raw_dispositions = payload.get("dispositions")
    if expected_stage == "revise":
        validated_dispositions = validate_revise_dispositions(
            raw_dispositions,
            open_material_finding_ids=open_material_finding_ids,
        )
    elif raw_dispositions is not None:
        if not isinstance(raw_dispositions, list):
            raise SynthOutcomeError(
                "malformed",
                "outcome.json 'dispositions' must be a list or null",
                exit_code=2,
                detail={"field": "dispositions"},
            )
        validated_dispositions = (
            validate_revise_dispositions(raw_dispositions) if raw_dispositions else ()
        )
    else:
        validated_dispositions = ()

    # 7. Citation verdicts (accepted on verify without 'ignored-field')
    citation_verdicts = validate_citation_verdicts(payload.get("citation_verdicts"))

    # 8. Selection (required on select-synthesis; validated whenever non-null on any stage)
    selection_val: Optional[Dict[str, Any]] = None
    if expected_stage == "select-synthesis":
        selection_val = validate_selection_payload(payload.get("selection"))
    elif payload.get("selection") is not None:
        selection_val = validate_selection_payload(payload.get("selection"))

    notes_val = payload.get("notes")
    if notes_val is not None and not isinstance(notes_val, str):
        raise SynthOutcomeError(
            "malformed",
            "outcome.json 'notes' must be a string or null",
            exit_code=2,
            detail={"field": "notes"},
        )

    return ValidatedOutcome(
        run=run_val,
        dispatch=dispatch_val,
        stage=stage_val,
        input_digest=digest_val,
        subject=subject_val.strip() if isinstance(subject_val, str) else None,
        subject_revision=subject_rev_val,
        documents=tuple(validated_docs),
        findings=tuple(validated_findings),
        dispositions=validated_dispositions,
        coverage=dict(coverage) if isinstance(coverage, Mapping) else None,
        matrix=copy.deepcopy(list(matrix)) if isinstance(matrix, list) else None,
        conflicts=copy.deepcopy(list(conflicts))
        if isinstance(conflicts, list)
        else None,
        claims=copy.deepcopy(list(claims)) if isinstance(claims, list) else None,
        sources=copy.deepcopy(list(sources)) if isinstance(sources, list) else None,
        quality_objectives=quality_objectives,
        citation_verdicts=citation_verdicts,
        notes=notes_val,
        warnings=tuple(warnings),
        ignored_fields=tuple(ignored_fields),
        selection=selection_val,
    )


def validate_outcome_file(
    outbox_dir: Path,
    *,
    expected_run: str,
    expected_dispatch: str,
    expected_stage: str,
    expected_input_digest: str,
    open_material_finding_ids: Optional[Sequence[str]] = None,
    outcome_filename: str = "outcome.json",
) -> ValidatedOutcome:
    """Read and validate <outbox_dir>/outcome.json and its declared outbox documents."""
    outbox = Path(outbox_dir)
    _, resolved_outcome = _resolve_confined_outbox_path(
        outbox, outcome_filename, field_name="outcome_filename"
    )
    if not resolved_outcome.is_file():
        raise SynthOutcomeError(
            "malformed",
            f"outcome file not found in outbox: {outcome_filename}",
            exit_code=2,
            detail={"file": outcome_filename},
        )
    try:
        raw_text = resolved_outcome.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise SynthOutcomeError(
            "malformed",
            f"cannot read outcome file {outcome_filename}: {exc}",
            exit_code=2,
            detail={"file": outcome_filename},
        ) from exc

    try:
        payload = json.loads(raw_text)
    except ValueError as exc:
        raise SynthOutcomeError(
            "malformed",
            f"outcome file {outcome_filename} contains invalid JSON: {exc}",
            exit_code=2,
            detail={"file": outcome_filename},
        ) from exc

    return validate_outcome_payload(
        payload,
        outbox_dir=outbox,
        expected_run=expected_run,
        expected_dispatch=expected_dispatch,
        expected_stage=expected_stage,
        expected_input_digest=expected_input_digest,
        open_material_finding_ids=open_material_finding_ids,
    )


# ==================================================================================================
# 5. Pure-stdlib JSON Schema evaluator & companion file validator (E-03.6, Section 6.6)
# ==================================================================================================


def _matches_json_type(value: Any, expected_type: str) -> bool:
    if expected_type == "null":
        return value is None
    if expected_type == "boolean":
        return isinstance(value, bool)
    if expected_type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected_type == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected_type == "string":
        return isinstance(value, str)
    if expected_type == "array":
        return isinstance(value, list)
    if expected_type == "object":
        return isinstance(value, dict)
    return True


def validate_against_schema(
    instance: Any,
    schema: Mapping[str, Any],
    *,
    field_path: str = "",
) -> List[Tuple[str, str]]:
    """Pure-stdlib subset JSON Schema validator returning list of (field_path, message)."""
    errors: List[Tuple[str, str]] = []

    if "type" in schema:
        raw_t = schema["type"]
        allowed_types = [raw_t] if isinstance(raw_t, str) else list(raw_t)
        if not any(_matches_json_type(instance, t) for t in allowed_types):
            errors.append(
                (
                    field_path or "<root>",
                    f"expected type {'|'.join(allowed_types)}, got {type(instance).__name__}",
                )
            )
            return errors

    if "const" in schema:
        expected_const = schema["const"]
        if type(instance) is not type(expected_const) or instance != expected_const:
            errors.append(
                (
                    field_path or "<root>",
                    f"expected constant value {expected_const!r}, got {instance!r}",
                )
            )

    if "enum" in schema:
        enum_vals = schema["enum"]
        matched = False
        for ev in enum_vals:
            if (ev is None and instance is None) or (
                type(instance) is type(ev) and instance == ev
            ):
                matched = True
                break
        if not matched:
            errors.append(
                (
                    field_path or "<root>",
                    f"value {instance!r} is not in allowed enum {enum_vals!r}",
                )
            )

    if isinstance(instance, str):
        min_len = schema.get("minLength")
        if isinstance(min_len, int) and len(instance) < min_len:
            errors.append(
                (
                    field_path or "<root>",
                    f"string length {len(instance)} is below minLength {min_len}",
                )
            )
        pat = schema.get("pattern")
        if isinstance(pat, str) and not re.search(pat, instance):
            errors.append(
                (
                    field_path or "<root>",
                    f"string {instance!r} does not match pattern {pat!r}",
                )
            )

    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        min_val = schema.get("minimum")
        if isinstance(min_val, (int, float)) and instance < min_val:
            errors.append(
                (
                    field_path or "<root>",
                    f"value {instance!r} is below minimum {min_val!r}",
                )
            )

    if isinstance(instance, list):
        min_items = schema.get("minItems")
        if isinstance(min_items, int) and len(instance) < min_items:
            errors.append(
                (
                    field_path or "<root>",
                    f"array length {len(instance)} is below minItems {min_items}",
                )
            )
        item_schema = schema.get("items")
        if isinstance(item_schema, Mapping):
            for idx, elem in enumerate(instance):
                child_path = f"{field_path}[{idx}]" if field_path else f"[{idx}]"
                errors.extend(
                    validate_against_schema(elem, item_schema, field_path=child_path)
                )

    if isinstance(instance, dict):
        required = schema.get("required")
        if isinstance(required, list):
            for req_key in required:
                if req_key not in instance:
                    child_path = (
                        f"{field_path}.{req_key}" if field_path else str(req_key)
                    )
                    errors.append((child_path, f"missing required field {req_key!r}"))

        props = schema.get("properties")
        props_map = props if isinstance(props, Mapping) else {}
        addl = schema.get("additionalProperties", True)

        for key, val in instance.items():
            child_path = f"{field_path}.{key}" if field_path else str(key)
            if key in props_map and isinstance(props_map[key], Mapping):
                errors.extend(
                    validate_against_schema(val, props_map[key], field_path=child_path)
                )
            elif addl is False:
                errors.append((child_path, f"unexpected additional field {key!r}"))
            elif isinstance(addl, Mapping):
                errors.extend(validate_against_schema(val, addl, field_path=child_path))

    return errors


def _validate_one_companion_json(
    file_path: Path,
    rel_posix: str,
    schema_name: str,
    schemas: Mapping[str, Dict[str, Any]],
) -> List[CompanionDiagnostic]:
    diags: List[CompanionDiagnostic] = []
    try:
        raw_text = file_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [
            CompanionDiagnostic(
                path=rel_posix,
                field=None,
                message=f"cannot read companion file: {exc}",
            )
        ]

    try:
        data = json.loads(raw_text)
    except ValueError as exc:
        return [
            CompanionDiagnostic(
                path=rel_posix,
                field=None,
                message=f"invalid JSON: {exc}",
            )
        ]

    if not isinstance(data, dict):
        return [
            CompanionDiagnostic(
                path=rel_posix,
                field="<root>",
                message="companion JSON root must be an object",
            )
        ]

    schema = schemas[schema_name]
    for fpath, msg in validate_against_schema(data, schema):
        diags.append(CompanionDiagnostic(path=rel_posix, field=fpath, message=msg))

    if schema_name == "dispatch-summary.json":
        for forbidden in sorted(_FORBIDDEN_COMPANION_DISPATCH_KEYS):
            if forbidden in data:
                diags.append(
                    CompanionDiagnostic(
                        path=rel_posix,
                        field=forbidden,
                        message=f"companion dispatch summary must not contain {forbidden!r}",
                    )
                )

    return diags


def validate_companion_files(companion_dir: Path) -> CompanionValidationResult:
    """Validate required and optional companion JSON files against shipped synth_schema: 1 schemas.

    Required on frozen runs: run.json, packet.json, obligations.json.
    Optional when present: findings.json, claims.json, journal.json,
    dispatches/d<NNN>.json, and units/<id6>-index.json.
    """
    comp = Path(companion_dir)
    schemas = _synth_templates.load_all_schemas()
    checked: List[str] = []
    diagnostics: List[CompanionDiagnostic] = []

    if not comp.is_dir():
        return CompanionValidationResult(
            valid=False,
            checked_files=(),
            diagnostics=(
                CompanionDiagnostic(
                    path=".",
                    field=None,
                    message="companion directory does not exist",
                ),
            ),
        )

    # 1. Required frozen companion files
    for rel_name, schema_name in REQUIRED_COMPANION_FILES:
        fpath = comp / rel_name
        if not fpath.is_file():
            diagnostics.append(
                CompanionDiagnostic(
                    path=rel_name,
                    field=None,
                    message=f"required companion file {rel_name!r} is missing",
                )
            )
            continue
        checked.append(rel_name)
        diagnostics.extend(
            _validate_one_companion_json(fpath, rel_name, schema_name, schemas)
        )

    # 2. Optional top-level companion JSON files
    for rel_name, schema_name in OPTIONAL_COMPANION_FILES:
        fpath = comp / rel_name
        if not fpath.is_file():
            continue
        checked.append(rel_name)
        diagnostics.extend(
            _validate_one_companion_json(fpath, rel_name, schema_name, schemas)
        )

    # 3. Optional dispatches/d<NNN>.json summaries
    dispatches_dir = comp / "dispatches"
    if dispatches_dir.is_dir():
        for entry in sorted(dispatches_dir.iterdir(), key=lambda p: p.name):
            if not entry.is_file() or not entry.name.endswith(".json"):
                continue
            rel_posix = f"dispatches/{entry.name}"
            if not _DISPATCH_COMPANION_RE.match(entry.name):
                diagnostics.append(
                    CompanionDiagnostic(
                        path=rel_posix,
                        field=None,
                        message=f"unexpected dispatch summary filename {entry.name!r}",
                    )
                )
                continue
            checked.append(rel_posix)
            diagnostics.extend(
                _validate_one_companion_json(
                    entry, rel_posix, "dispatch-summary.json", schemas
                )
            )

    # 4. Optional units/<id6>-index.json manifests
    units_dir = comp / "units"
    if units_dir.is_dir():
        for entry in sorted(units_dir.iterdir(), key=lambda p: p.name):
            if not entry.is_file() or not entry.name.endswith("-index.json"):
                continue
            rel_posix = f"units/{entry.name}"
            checked.append(rel_posix)
            diagnostics.extend(
                _validate_one_companion_json(
                    entry, rel_posix, "unit-index.json", schemas
                )
            )

    return CompanionValidationResult(
        valid=(len(diagnostics) == 0),
        checked_files=tuple(checked),
        diagnostics=tuple(diagnostics),
    )
