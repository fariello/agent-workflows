"""Research evidence engine, question partitioning, origin corroboration, and confidence caps.

Implements specification ``37jip-mej96`` research-specific workflow semantics:
- question partitioning (``--partition same|split``) and ``single-source`` matrix validation
  (``R-111``);
- per-candidate claims and sources validation, safe locator verification, and ``--as-of``
  ``after-as-of`` tagging without dropping sources (``R-110``, ``R-112``, ``R-88``);
- canonical URL and repository-locator origin normalization, primary-origin corroboration
  counting, merged claims ledger construction, and atomic ``<C>/claims.json`` persistence
  (``R-113``);
- ``quick``/``thorough`` citation-check selection, closed-enum ``citation_verdicts`` validation,
  ``not-checked`` defaults (including no-web-access URLs), checked-ledger snapshotting, and
  deterministic, idempotent confidence-cap enforcement across ``synth-refine`` edits
  (``R-114`` through ``R-114f``, Section 7.5);
- final research report structure validation (``R-115``) and verified inconclusive-answer
  completeness checking (``R-117a``);
- research ``findings`` working-document staging via ``synth_state.publish_research_record``
  with Decision D177 single- versus multi-author facets and ``<C>/working.md`` staging
  (``R-74``, ``R-97``, ``R-118``).

Pure stdlib plus existing ``agent_workflows`` seams:
- ``artifact_naming.ACES`` for Decision D177 Agent Coding Environment (ACE) validation;
- ``synth_config.SynthConfigError`` as the typed refusal error base;
- ``synth_freeze.BriefObligation`` and ``validate_as_of_date`` for obligation and UTC date shapes;
- ``synth_outcome.CITATION_VERDICTS`` and ``SYNTH_SCHEMA_VERSION`` for schema alignment;
- ``synth_state.atomic_write_json``, ``publish_research_record``, and ``update_revision`` for
  atomic persistence and owner-verb publication.
"""

from __future__ import annotations

import copy
import datetime
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import (
    Any,
    Collection,
    Dict,
    List,
    Mapping,
    Optional,
    Sequence,
    Set,
    Tuple,
    Union,
)
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from agent_workflows import artifact_naming as _artifact_naming
from agent_workflows import synth_config as _synth_config
from agent_workflows import synth_freeze as _synth_freeze
from agent_workflows import synth_outcome as _synth_outcome
from agent_workflows import synth_state as _synth_state

# ==================================================================================================
# Constants and closed vocabularies
# ==================================================================================================

SYNTH_SCHEMA_VERSION: int = _synth_outcome.SYNTH_SCHEMA_VERSION
CLAIMS_FILENAME = "claims.json"

PARTITION_MODES: Tuple[str, ...] = ("same", "split")
PARTITION_MODE_SET: frozenset[str] = frozenset(PARTITION_MODES)

CLAIM_TYPES: Tuple[str, ...] = ("fact", "inference", "recommendation")
CLAIM_TYPE_SET: frozenset[str] = frozenset(CLAIM_TYPES)

CONFIDENCE_LEVELS: Tuple[str, ...] = ("low", "medium", "high")
CONFIDENCE_RANK: Mapping[str, int] = {"low": 0, "medium": 1, "high": 2}
RANK_TO_CONFIDENCE: Mapping[int, str] = {0: "low", 1: "medium", 2: "high"}

IMPACT_LEVELS: Tuple[str, ...] = ("high", "normal")
IMPACT_LEVEL_SET: frozenset[str] = frozenset(IMPACT_LEVELS)

CITATION_VERDICTS: frozenset[str] = _synth_outcome.CITATION_VERDICTS
UNVERIFIED_VERDICTS: frozenset[str] = frozenset(
    {"unsupported", "inaccessible", "not-checked"}
)

CITATION_PHASES: frozenset[str] = frozenset(
    {"pre-reconciliation", "post-reconciliation"}
)
ASSURANCE_MODES: frozenset[str] = frozenset({"quick", "thorough"})
FINDINGS_STAGE_KINDS: frozenset[str] = frozenset(
    {"generate", "synthesize", "single-survivor"}
)

AFTER_AS_OF_TAG = "after-as-of"
INTRODUCED_BY_SYNTHESIS = "synthesis"
CONTRADICTIONS_HEADING = "Contradictions and open evidence"

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_COMMIT_HEX_RE = re.compile(r"^[0-9a-fA-F]{7,40}$")
_SCHEME_WITH_SLASHES_RE = re.compile(r"^(?P<scheme>[A-Za-z][A-Za-z0-9+.-]*)://")
_FORBIDDEN_INLINE_SCHEME_RE = re.compile(
    r"^(?:file|javascript|data|vbscript|mailto|about|blob):", re.IGNORECASE
)
_WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:[/\\]")
_OBLIGATION_REF_RE = re.compile(r"\b(B-[1-9][0-9]*)\b")
_FENCE_RE = re.compile(r"^([ ]{0,3})(`{3,}|~{3,})(.*)$")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*$")
_FRONTMATTER_RE = re.compile(r"\A---\r?\n.*?\r?\n---(?:\r?\n|\Z)", re.DOTALL)

_SINGLE_SOURCE_AGREEMENT_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(
        r"(?<![A-Za-z0-9-])(?:(?:cross-candidate|multi-model|multi-participant)\s+)?consensus\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?<![A-Za-z0-9-])(?:(?:cross-candidate|multi-model|candidate|participant)\s+)?agreement\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:candidates|participants|models)\s+(?:all\s+)?(?:agreed|agree|concurred|concur|converged)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:both|all|multiple)\s+(?:candidates|participants|models)\s+(?:agreed|agree|confirm\w*|corroborat\w*|support\w*)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bindependent(?:ly)?\s+(?:corroborat|agree|confirm)\w*\s+(?:across|by)\s+(?:multiple\s+)?(?:candidates|participants|models)\b",
        re.IGNORECASE,
    ),
)


def _find_single_source_agreement_claim(text: str) -> Optional[str]:
    """Return matched agreement/consensus phrase unless negated in the same clause."""
    for pat in _SINGLE_SOURCE_AGREEMENT_PATTERNS:
        for m in pat.finditer(text):
            clause_prefix = re.split(r"[.;,:\n]", text[: m.start()])[-1]
            if re.search(
                r"\b(?:no|not|without|zero|never|neither)\b",
                clause_prefix,
                re.IGNORECASE,
            ):
                continue
            return m.group(0)
    return None


_INCONCLUSIVE_TEXT_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"\bcannot\s+be\s+decided\b", re.IGNORECASE),
    re.compile(r"\bcannot\s+be\s+determined\b", re.IGNORECASE),
    re.compile(r"\binconclusive\b", re.IGNORECASE),
    re.compile(r"\binsufficient\s+evidence\s+to\s+decide\b", re.IGNORECASE),
)

# ==================================================================================================
# Error class
# ==================================================================================================


class SynthResearchError(_synth_config.SynthConfigError):
    """Fail-closed refusal for research partitioning, claims/sources, or evidence errors."""


# ==================================================================================================
# Data records
# ==================================================================================================


@dataclass(frozen=True)
class ResearchDefect:
    """One deterministic research validation finding."""

    code: str
    message: str
    subject: Optional[str] = None
    field: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "subject": self.subject,
            "field": self.field,
        }


@dataclass(frozen=True)
class CanonicalLocator:
    """Validated and canonicalized source locator (URL or repo-relative path plus commit)."""

    kind: str  # "url" | "repo"
    raw: str
    canonical: str
    canonical_origin_key: str
    repo_path: Optional[str] = None
    commit: Optional[str] = None

    @property
    def is_url(self) -> bool:
        return self.kind == "url"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "kind": self.kind,
            "raw": self.raw,
            "canonical": self.canonical,
            "canonical_origin_key": self.canonical_origin_key,
            "repo_path": self.repo_path,
            "commit": self.commit,
        }


@dataclass(frozen=True)
class QuestionPartitionPlan:
    """Deterministic mapping between frozen research questions and roster participants."""

    mode: str
    obligation_ids: Tuple[str, ...]
    participants: Tuple[str, ...]
    participant_to_questions: Mapping[str, Tuple[str, ...]]
    question_to_participants: Mapping[str, Tuple[str, ...]]
    single_source_questions: frozenset[str]

    def single_source_for_survivors(
        self, surviving_participants: Sequence[str]
    ) -> frozenset[str]:
        """Return questions answered by exactly one surviving participant."""
        survivor_set = {
            str(p).strip() for p in surviving_participants if str(p).strip()
        }
        single: Set[str] = set()
        for qid in self.obligation_ids:
            answering = [
                p for p in self.question_to_participants[qid] if p in survivor_set
            ]
            if len(answering) == 1:
                single.add(qid)
        return frozenset(single)

    def uninvestigated_for_survivors(
        self, surviving_participants: Sequence[str]
    ) -> Tuple[str, ...]:
        """Return questions that zero surviving participants were assigned to investigate."""
        survivor_set = {
            str(p).strip() for p in surviving_participants if str(p).strip()
        }
        return tuple(
            qid
            for qid in self.obligation_ids
            if not any(p in survivor_set for p in self.question_to_participants[qid])
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "mode": self.mode,
            "obligation_ids": list(self.obligation_ids),
            "participants": list(self.participants),
            "participant_to_questions": {
                k: list(v) for k, v in self.participant_to_questions.items()
            },
            "question_to_participants": {
                k: list(v) for k, v in self.question_to_participants.items()
            },
            "single_source_questions": sorted(self.single_source_questions),
        }


@dataclass(frozen=True)
class SingleSourceMatrixCheckResult:
    """Result of validating matrix rows for single-source questions."""

    valid: bool
    defects: Tuple[ResearchDefect, ...]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "valid": self.valid,
            "defects": [d.to_dict() for d in self.defects],
        }


@dataclass(frozen=True)
class ValidatedCandidateLedger:
    """Validated and as-of-tagged claims and sources ledger for one research candidate."""

    candidate: Optional[str]
    as_of: str
    claims: Tuple[Dict[str, Any], ...]
    sources: Tuple[Dict[str, Any], ...]
    after_as_of_source_ids: Tuple[str, ...]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "candidate": self.candidate,
            "as_of": self.as_of,
            "claims": [copy.deepcopy(c) for c in self.claims],
            "sources": [copy.deepcopy(s) for s in self.sources],
            "after_as_of_source_ids": list(self.after_as_of_source_ids),
        }


@dataclass(frozen=True)
class CitationCheckSelection:
    """Sources selected for verify-role citation checks and default not-checked assignments."""

    phase: str
    mode: str
    has_web_access: bool
    selected_claim_ids: Tuple[str, ...]
    sources_to_check: Tuple[str, ...]
    skipped_url_sources: Tuple[str, ...]
    unselected_sources: Tuple[str, ...]
    default_verdicts: Mapping[str, str]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "phase": self.phase,
            "mode": self.mode,
            "has_web_access": self.has_web_access,
            "selected_claim_ids": list(self.selected_claim_ids),
            "sources_to_check": list(self.sources_to_check),
            "skipped_url_sources": list(self.skipped_url_sources),
            "unselected_sources": list(self.unselected_sources),
            "default_verdicts": dict(self.default_verdicts),
        }


@dataclass(frozen=True)
class ConfidenceCapResult:
    """Deterministic result of enforcing R-114a through R-114f confidence caps."""

    claims_ledger: Dict[str, Any]
    contradictions: Tuple[Dict[str, Any], ...]
    capped_claims: Tuple[Dict[str, Any], ...]
    dispatches_added: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "claims_ledger": copy.deepcopy(self.claims_ledger),
            "contradictions": [copy.deepcopy(c) for c in self.contradictions],
            "capped_claims": [copy.deepcopy(c) for c in self.capped_claims],
            "dispatches_added": self.dispatches_added,
        }


@dataclass(frozen=True)
class ResearchReportStructureResult:
    """Result of validating R-115 final research report structure."""

    valid: bool
    defects: Tuple[ResearchDefect, ...]
    sections_found: Mapping[str, str]
    missing_sources: Tuple[str, ...] = ()
    missing_capped_claims: Tuple[str, ...] = ()
    missing_contradictions: Tuple[str, ...] = ()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "valid": self.valid,
            "defects": [d.to_dict() for d in self.defects],
            "sections_found": dict(self.sections_found),
            "missing_sources": list(self.missing_sources),
            "missing_capped_claims": list(self.missing_capped_claims),
            "missing_contradictions": list(self.missing_contradictions),
        }


@dataclass(frozen=True)
class QuestionCompletenessResult:
    """Result of checking R-117a question completeness across surviving participants."""

    complete: bool
    limitations_required: bool
    answered_questions: Tuple[str, ...]
    inconclusive_verified_questions: Tuple[str, ...]
    unanswered_questions: Tuple[str, ...]
    uninvestigated_questions: Tuple[str, ...]
    unsupported_inconclusive_questions: Tuple[str, ...]
    defects: Tuple[ResearchDefect, ...]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "complete": self.complete,
            "limitations_required": self.limitations_required,
            "answered_questions": list(self.answered_questions),
            "inconclusive_verified_questions": list(
                self.inconclusive_verified_questions
            ),
            "unanswered_questions": list(self.unanswered_questions),
            "uninvestigated_questions": list(self.uninvestigated_questions),
            "unsupported_inconclusive_questions": list(
                self.unsupported_inconclusive_questions
            ),
            "defects": [d.to_dict() for d in self.defects],
        }


# ==================================================================================================
# Internal helpers
# ==================================================================================================


def _has_control_chars(text: str) -> bool:
    return any(ord(ch) < 32 or ord(ch) == 127 for ch in text)


def _extract_obligation_id(item: Any, *, idx: int) -> str:
    if isinstance(item, _synth_freeze.BriefObligation):
        raw_id = item.id
    elif isinstance(item, Mapping):
        raw_id = item.get("id")
    elif isinstance(item, str):
        raw_id = item
    else:
        raw_id = getattr(item, "id", None)
    if not isinstance(raw_id, str) or not raw_id.strip():
        raise SynthResearchError(
            "invalid-obligations",
            f"obligation[{idx}] must have a non-empty string id",
            exit_code=2,
            detail={"index": idx},
        )
    return raw_id.strip()


def _extract_participant_label(item: Any, *, idx: int) -> str:
    if isinstance(item, str):
        raw_label = item
    elif isinstance(item, Mapping):
        raw_label = item.get("label")
    else:
        raw_label = getattr(item, "label", None)
    if not isinstance(raw_label, str) or not raw_label.strip():
        raise SynthResearchError(
            "invalid-participants",
            f"participant[{idx}] must have a non-empty string label",
            exit_code=2,
            detail={"index": idx},
        )
    return raw_label.strip()


def _validate_iso_date(
    raw: Any, *, field_name: str, allow_unknown: bool = False
) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise SynthResearchError(
            "malformed",
            f"{field_name} must be a YYYY-MM-DD date"
            + (" or 'unknown'" if allow_unknown else ""),
            exit_code=2,
            detail={"field": field_name},
        )
    cleaned = raw.strip()
    if allow_unknown and cleaned == "unknown":
        return "unknown"
    if not _DATE_RE.match(cleaned):
        raise SynthResearchError(
            "malformed",
            f"{field_name} {raw!r} must be a YYYY-MM-DD date"
            + (" or 'unknown'" if allow_unknown else ""),
            exit_code=2,
            detail={"field": field_name, "value": raw},
        )
    try:
        datetime.date.fromisoformat(cleaned)
    except ValueError as exc:
        raise SynthResearchError(
            "malformed",
            f"{field_name} {raw!r} is not a valid calendar date: {exc}",
            exit_code=2,
            detail={"field": field_name, "value": raw},
        ) from exc
    return cleaned


def _normalize_url_path(raw_path: str) -> str:
    if not raw_path:
        return "/"
    stack: List[str] = []
    for seg in raw_path.split("/"):
        if seg == "" or seg == ".":
            continue
        if seg == "..":
            if stack:
                stack.pop()
            continue
        stack.append(seg)
    if not stack:
        return "/"
    return "/" + "/".join(stack)


# ==================================================================================================
# 1. Question partitioning and single-source matrix validation (E-01.1, R-111)
# ==================================================================================================


def partition_questions(
    obligations: Sequence[Any],
    participants: Sequence[Any],
    mode: str = "same",
) -> QuestionPartitionPlan:
    """Assign frozen research questions to participants under --partition same|split (R-111).

    Under ``same``, every participant receives every question. Under ``split``, questions are
    assigned round-robin in roster order (``participants[i % len(participants)]``), leaving
    extra participants with empty assignments when ``len(participants) > len(obligations)``.
    Every question answered by only one participant is recorded in ``single_source_questions``.
    """
    if not isinstance(mode, str) or mode.strip() not in PARTITION_MODE_SET:
        raise SynthResearchError(
            "invalid-partition-mode",
            f"partition mode must be one of {PARTITION_MODES}, got {mode!r}",
            exit_code=2,
            detail={"mode": mode},
        )
    eff_mode = mode.strip()

    if not obligations:
        raise SynthResearchError(
            "invalid-obligations",
            "obligations must be non-empty for research question partitioning",
            exit_code=2,
        )
    if not participants:
        raise SynthResearchError(
            "invalid-participants",
            "participants must be non-empty for research question partitioning",
            exit_code=2,
        )

    ob_ids: List[str] = []
    seen_obs: Set[str] = set()
    for idx, item in enumerate(obligations):
        oid = _extract_obligation_id(item, idx=idx)
        if oid in seen_obs:
            raise SynthResearchError(
                "invalid-obligations",
                f"duplicate obligation id {oid!r}",
                exit_code=2,
                detail={"obligation_id": oid},
            )
        seen_obs.add(oid)
        ob_ids.append(oid)

    part_labels: List[str] = []
    seen_parts: Set[str] = set()
    for idx, item in enumerate(participants):
        label = _extract_participant_label(item, idx=idx)
        if label in seen_parts:
            raise SynthResearchError(
                "invalid-participants",
                f"duplicate participant label {label!r}",
                exit_code=2,
                detail={"participant": label},
            )
        seen_parts.add(label)
        part_labels.append(label)

    p_to_q: Dict[str, List[str]] = {p: [] for p in part_labels}
    q_to_p: Dict[str, List[str]] = {q: [] for q in ob_ids}

    if eff_mode == "same":
        for p in part_labels:
            p_to_q[p] = list(ob_ids)
        for q in ob_ids:
            q_to_p[q] = list(part_labels)
    else:
        n_parts = len(part_labels)
        for idx, q in enumerate(ob_ids):
            assignee = part_labels[idx % n_parts]
            p_to_q[assignee].append(q)
            q_to_p[q].append(assignee)

    single_source = frozenset(
        q for q, assignees in q_to_p.items() if len(assignees) == 1
    )

    return QuestionPartitionPlan(
        mode=eff_mode,
        obligation_ids=tuple(ob_ids),
        participants=tuple(part_labels),
        participant_to_questions={p: tuple(qs) for p, qs in p_to_q.items()},
        question_to_participants={q: tuple(ps) for q, ps in q_to_p.items()},
        single_source_questions=single_source,
    )


def compute_single_source_questions(
    question_answering_participants: Mapping[str, Sequence[str]],
) -> frozenset[str]:
    """Return every question answered by strictly one distinct participant."""
    result: Set[str] = set()
    for qid, assignees in question_answering_participants.items():
        distinct = {str(p).strip() for p in assignees if str(p).strip()}
        if len(distinct) == 1:
            result.add(str(qid).strip())
    return frozenset(result)


def _row_question_ids(
    row: Mapping[str, Any],
    *,
    anchor_to_questions: Optional[Mapping[str, Set[str]]] = None,
) -> Set[str]:
    found: Set[str] = set()
    for key in ("question", "question_id", "obligation", "obligation_id"):
        val = row.get(key)
        if isinstance(val, str) and val.strip():
            found.add(val.strip())
    for key in (
        "questions",
        "question_ids",
        "obligations",
        "obligation_ids",
        "affects",
    ):
        vals = row.get(key)
        if isinstance(vals, (list, tuple, set, frozenset)):
            for item in vals:
                if isinstance(item, str) and item.strip():
                    found.add(item.strip())
    topic = row.get("topic")
    if isinstance(topic, str):
        for m in _OBLIGATION_REF_RE.finditer(topic):
            found.add(m.group(1))
    if anchor_to_questions:
        target = row.get("target")
        if isinstance(target, str) and target.strip():
            norm_target = target.strip().lstrip("#").lower()
            found.update(anchor_to_questions.get(norm_target, set()))
    return found


def _row_has_single_source_marker(row: Mapping[str, Any]) -> bool:
    if row.get("single_source") is True or row.get("single-source") is True:
        return True
    for key in (
        "corroboration",
        "source_scope",
        "label",
        "relation",
        "provenance_label",
    ):
        val = row.get(key)
        if isinstance(val, str) and val.strip().lower() == "single-source":
            return True
    for key in ("tags", "labels"):
        vals = row.get(key)
        if isinstance(vals, (list, tuple, set, frozenset)):
            if any(
                isinstance(v, str) and v.strip().lower() == "single-source"
                for v in vals
            ):
                return True
    return False


def annotate_single_source_matrix(
    matrix_rows: Sequence[Mapping[str, Any]],
    single_source_questions: Collection[str],
    *,
    coverage: Optional[Mapping[str, Sequence[str]]] = None,
) -> List[Dict[str, Any]]:
    """Return a copy of matrix rows with single-source markings applied to matching rows."""
    single_set = {str(q).strip() for q in single_source_questions if str(q).strip()}
    anchor_map: Dict[str, Set[str]] = {}
    if coverage:
        for qid, anchors in coverage.items():
            for anc in anchors:
                if isinstance(anc, str) and anc.strip():
                    anchor_map.setdefault(anc.strip().lstrip("#").lower(), set()).add(
                        str(qid).strip()
                    )

    annotated: List[Dict[str, Any]] = []
    for row in matrix_rows:
        entry = copy.deepcopy(dict(row))
        qids = _row_question_ids(entry, anchor_to_questions=anchor_map)
        if qids & single_set:
            entry["single_source"] = True
            tags = list(entry.get("tags") or [])
            if "single-source" not in tags:
                tags.append("single-source")
            entry["tags"] = tags
        annotated.append(entry)
    return annotated


def validate_single_source_matrix(
    matrix_rows: Sequence[Mapping[str, Any]],
    single_source_questions: Collection[str],
    *,
    coverage: Optional[Mapping[str, Sequence[str]]] = None,
    require_label: bool = True,
    raise_on_error: bool = False,
) -> SingleSourceMatrixCheckResult:
    """Validate that single-source matrix rows are marked and never claim agreement/consensus."""
    single_set = {str(q).strip() for q in single_source_questions if str(q).strip()}
    anchor_map: Dict[str, Set[str]] = {}
    if coverage:
        for qid, anchors in coverage.items():
            for anc in anchors:
                if isinstance(anc, str) and anc.strip():
                    anchor_map.setdefault(anc.strip().lstrip("#").lower(), set()).add(
                        str(qid).strip()
                    )

    defects: List[ResearchDefect] = []
    for idx, row in enumerate(matrix_rows):
        row_id = str(row.get("id") or f"row[{idx}]")
        qids = _row_question_ids(row, anchor_to_questions=anchor_map)
        is_single = bool(qids & single_set) or _row_has_single_source_marker(row)
        if not is_single:
            continue

        matched_qids = sorted(qids & single_set)
        q_label = ", ".join(matched_qids) if matched_qids else row_id

        if require_label and not _row_has_single_source_marker(row):
            defects.append(
                ResearchDefect(
                    code="missing-single-source-label",
                    subject=row_id,
                    field="single_source",
                    message=(
                        f"matrix row {row_id} covers single-source question(s) ({q_label}) "
                        f"but is not marked 'single-source'"
                    ),
                )
            )

        raw_rel = row.get("relation")
        if isinstance(raw_rel, str) and raw_rel.strip().lower() in (
            "same",
            "agreement",
            "consensus",
        ):
            defects.append(
                ResearchDefect(
                    code="single-source-agreement",
                    subject=row_id,
                    field="relation",
                    message=(
                        f"matrix row {row_id} reports relation {raw_rel!r} (agreement) "
                        f"for single-source question(s) ({q_label})"
                    ),
                )
            )

        raw_disp = row.get("disposition")
        if isinstance(raw_disp, str) and raw_disp.strip().lower() == "deduplicated":
            defects.append(
                ResearchDefect(
                    code="single-source-agreement",
                    subject=row_id,
                    field="disposition",
                    message=(
                        f"matrix row {row_id} reports disposition 'deduplicated' "
                        f"for single-source question(s) ({q_label})"
                    ),
                )
            )

        for flag_key in ("agreement", "consensus"):
            flag_val = row.get(flag_key)
            if flag_val is True or (
                isinstance(flag_val, str)
                and flag_val.strip().lower() not in ("", "none", "false", "no")
            ):
                defects.append(
                    ResearchDefect(
                        code="single-source-agreement",
                        subject=row_id,
                        field=flag_key,
                        message=(
                            f"matrix row {row_id} claims {flag_key} on single-source "
                            f"question(s) ({q_label})"
                        ),
                    )
                )

        for text_field in ("rationale", "notes", "summary", "topic"):
            text_val = row.get(text_field)
            if not isinstance(text_val, str) or not text_val.strip():
                continue
            matched_phrase = _find_single_source_agreement_claim(text_val)
            if matched_phrase is not None:
                defects.append(
                    ResearchDefect(
                        code="single-source-agreement",
                        subject=row_id,
                        field=text_field,
                        message=(
                            f"matrix row {row_id} {text_field} claims agreement or consensus "
                            f"({matched_phrase!r}) for single-source question(s) ({q_label})"
                        ),
                    )
                )

    result = SingleSourceMatrixCheckResult(
        valid=(len(defects) == 0),
        defects=tuple(defects),
    )
    if raise_on_error and not result.valid:
        raise SynthResearchError(
            "single-source-agreement",
            "; ".join(d.message for d in defects),
            exit_code=2,
            detail={"defects": [d.to_dict() for d in defects]},
        )
    return result


# ==================================================================================================
# 2. Locator and origin canonicalization (E-01.2, E-01.3, R-88, R-112, R-113)
# ==================================================================================================


def canonicalize_url(raw_url: str, *, field_name: str = "locator") -> str:
    """Validate and canonicalize an http/https URL.

    Lowercases scheme and host, strips default ports (:80 for http, :443 for https),
    normalizes dot segments and trailing slashes, sorts query parameters, and strips fragments.
    """
    if not isinstance(raw_url, str) or not raw_url.strip():
        raise SynthResearchError(
            "malformed",
            f"{field_name} URL must be a non-empty string",
            exit_code=2,
            detail={"field": field_name},
        )
    cleaned = raw_url.strip()
    if _has_control_chars(cleaned) or any(ch.isspace() for ch in cleaned):
        raise SynthResearchError(
            "malformed",
            f"{field_name} URL contains control characters or whitespace",
            exit_code=2,
            detail={"field": field_name},
        )

    parts = urlsplit(cleaned)
    scheme = parts.scheme.lower()
    if scheme not in ("http", "https"):
        raise SynthResearchError(
            "malformed",
            f"{field_name} URL scheme {parts.scheme!r} is not allowed; expected http or https",
            exit_code=2,
            detail={"field": field_name, "scheme": parts.scheme},
        )
    host = parts.hostname
    if not host:
        raise SynthResearchError(
            "malformed",
            f"{field_name} URL must include a non-empty host",
            exit_code=2,
            detail={"field": field_name},
        )
    try:
        port = parts.port
    except ValueError as exc:
        raise SynthResearchError(
            "malformed",
            f"{field_name} URL has an invalid port: {exc}",
            exit_code=2,
            detail={"field": field_name},
        ) from exc

    if port is not None and not (1 <= port <= 65535):
        raise SynthResearchError(
            "malformed",
            f"{field_name} URL port {port} is out of range 1..65535",
            exit_code=2,
            detail={"field": field_name, "port": port},
        )

    host_fmt = f"[{host.lower()}]" if ":" in host else host.lower()
    is_default_port = (scheme == "http" and port == 80) or (
        scheme == "https" and port == 443
    )
    userinfo = ""
    if parts.username is not None:
        userinfo = parts.username
        if parts.password is not None:
            userinfo += f":{parts.password}"
        userinfo += "@"

    netloc = f"{userinfo}{host_fmt}"
    if port is not None and not is_default_port:
        netloc = f"{netloc}:{port}"

    norm_path = _normalize_url_path(parts.path)
    if parts.query:
        query_pairs = sorted(
            parse_qsl(parts.query, keep_blank_values=True),
            key=lambda kv: (kv[0], kv[1]),
        )
        norm_query = urlencode(query_pairs, doseq=True)
    else:
        norm_query = ""

    return urlunsplit((scheme, netloc, norm_path, norm_query, ""))


def canonicalize_repo_locator(
    raw_path: str,
    commit: str,
    *,
    field_name: str = "locator",
) -> Tuple[str, str]:
    """Validate and canonicalize a POSIX repo-relative path and 7-to-40 hex commit hash."""
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise SynthResearchError(
            "malformed",
            f"{field_name} repository path must be a non-empty string",
            exit_code=2,
            detail={"field": field_name},
        )
    if not isinstance(commit, str) or not commit.strip():
        raise SynthResearchError(
            "malformed",
            f"{field_name} repository locator must include a 7-to-40-character hex commit hash",
            exit_code=2,
            detail={"field": field_name},
        )
    path_s = raw_path.strip()
    commit_s = commit.strip()

    if _has_control_chars(path_s) or _has_control_chars(commit_s):
        raise SynthResearchError(
            "malformed",
            f"{field_name} contains control characters",
            exit_code=2,
            detail={"field": field_name},
        )
    if "\\" in path_s:
        raise SynthResearchError(
            "malformed",
            f"{field_name} repository path must use POSIX forward slashes",
            exit_code=2,
            detail={"field": field_name},
        )
    if path_s.startswith("/") or _WINDOWS_DRIVE_RE.match(path_s):
        raise SynthResearchError(
            "malformed",
            f"{field_name} repository path must be relative, not absolute",
            exit_code=2,
            detail={"field": field_name},
        )
    if _FORBIDDEN_INLINE_SCHEME_RE.match(path_s) or _SCHEME_WITH_SLASHES_RE.match(
        path_s
    ):
        raise SynthResearchError(
            "malformed",
            f"{field_name} uses a forbidden URI scheme",
            exit_code=2,
            detail={"field": field_name},
        )

    raw_segments = path_s.split("/")
    if ".." in raw_segments:
        raise SynthResearchError(
            "malformed",
            f"{field_name} repository path must not contain '..' traversal segments",
            exit_code=2,
            detail={"field": field_name},
        )
    clean_segments = [seg for seg in raw_segments if seg not in ("", ".")]
    if not clean_segments:
        raise SynthResearchError(
            "malformed",
            f"{field_name} repository path must name a file inside the repository",
            exit_code=2,
            detail={"field": field_name},
        )

    if not _COMMIT_HEX_RE.match(commit_s):
        raise SynthResearchError(
            "malformed",
            f"{field_name} commit hash {commit!r} must be 7 to 40 hexadecimal characters",
            exit_code=2,
            detail={"field": field_name, "commit": commit},
        )

    return "/".join(clean_segments), commit_s.lower()


def validate_source_locator(
    locator: Any,
    *,
    commit: Optional[str] = None,
    field_name: str = "locator",
) -> CanonicalLocator:
    """Validate and canonicalize a source locator (http/https URL or repo path + commit)."""
    if isinstance(locator, Mapping):
        raw_p = locator.get("path")
        raw_c = locator.get("commit") if commit is None else commit
        if not isinstance(raw_p, str) or not isinstance(raw_c, str):
            raise SynthResearchError(
                "malformed",
                f"{field_name} object must contain string 'path' and 'commit' fields",
                exit_code=2,
                detail={"field": field_name},
            )
        norm_path, norm_commit = canonicalize_repo_locator(
            raw_p, raw_c, field_name=field_name
        )
        canonical_str = f"{norm_path}@{norm_commit}"
        return CanonicalLocator(
            kind="repo",
            raw=canonical_str,
            canonical=canonical_str,
            canonical_origin_key=f"repo:{canonical_str}",
            repo_path=norm_path,
            commit=norm_commit,
        )

    if not isinstance(locator, str) or not locator.strip():
        raise SynthResearchError(
            "malformed",
            f"{field_name} must be a non-empty http/https URL or repo path plus commit",
            exit_code=2,
            detail={"field": field_name},
        )
    cleaned = locator.strip()
    if _has_control_chars(cleaned):
        raise SynthResearchError(
            "malformed",
            f"{field_name} contains control characters",
            exit_code=2,
            detail={"field": field_name},
        )

    # Check schemes and forbidden forms first
    if _FORBIDDEN_INLINE_SCHEME_RE.match(cleaned):
        raise SynthResearchError(
            "malformed",
            f"{field_name} uses a forbidden URI scheme",
            exit_code=2,
            detail={"field": field_name},
        )

    scheme_m = _SCHEME_WITH_SLASHES_RE.match(cleaned)
    if scheme_m:
        scheme = scheme_m.group("scheme").lower()
        if scheme not in ("http", "https"):
            raise SynthResearchError(
                "malformed",
                f"{field_name} scheme {scheme!r} is not allowed; expected http or https",
                exit_code=2,
                detail={"field": field_name, "scheme": scheme},
            )
        canonical_url = canonicalize_url(cleaned, field_name=field_name)
        return CanonicalLocator(
            kind="url",
            raw=cleaned,
            canonical=canonical_url,
            canonical_origin_key=canonical_url,
        )

    if cleaned.startswith("/") or _WINDOWS_DRIVE_RE.match(cleaned):
        raise SynthResearchError(
            "malformed",
            f"{field_name} must not be an absolute local path",
            exit_code=2,
            detail={"field": field_name},
        )

    # Parse repository path + commit
    if commit is not None:
        raw_path, raw_commit = cleaned, commit
    elif "@" in cleaned:
        raw_path, raw_commit = cleaned.rsplit("@", 1)
    elif ":" in cleaned:
        raw_path, raw_commit = cleaned.rsplit(":", 1)
    else:
        raise SynthResearchError(
            "malformed",
            f"{field_name} {cleaned!r} must be an http/https URL or a repo-relative path "
            f"paired with a 7-to-40-character hexadecimal commit hash",
            exit_code=2,
            detail={"field": field_name},
        )

    norm_path, norm_commit = canonicalize_repo_locator(
        raw_path, raw_commit, field_name=field_name
    )
    canonical_str = f"{norm_path}@{norm_commit}"
    return CanonicalLocator(
        kind="repo",
        raw=cleaned,
        canonical=canonical_str,
        canonical_origin_key=f"repo:{canonical_str}",
        repo_path=norm_path,
        commit=norm_commit,
    )


def canonicalize_origin(
    origin: Optional[str],
    canonical_locator: CanonicalLocator,
    *,
    field_name: str = "origin",
) -> str:
    """Canonicalize an explicit primary origin or fall back to the source's canonical locator.

    URL and repository-locator origins use the exact same canonicalizer as ``locator`` so a
    direct primary citation and a secondary citation naming that primary source collapse to
    one origin. Non-locator origin strings are trimmed, whitespace-collapsed, and case-folded.
    """
    if origin is None:
        return canonical_locator.canonical_origin_key
    if not isinstance(origin, str):
        raise SynthResearchError(
            "malformed",
            f"{field_name} must be a string or null",
            exit_code=2,
            detail={"field": field_name},
        )
    cleaned = origin.strip()
    if not cleaned:
        return canonical_locator.canonical_origin_key
    if _has_control_chars(cleaned):
        raise SynthResearchError(
            "malformed",
            f"{field_name} contains control characters",
            exit_code=2,
            detail={"field": field_name},
        )
    if _FORBIDDEN_INLINE_SCHEME_RE.match(cleaned):
        raise SynthResearchError(
            "malformed",
            f"{field_name} uses a forbidden URI scheme",
            exit_code=2,
            detail={"field": field_name},
        )

    scheme_m = _SCHEME_WITH_SLASHES_RE.match(cleaned)
    if scheme_m:
        scheme = scheme_m.group("scheme").lower()
        if scheme not in ("http", "https"):
            raise SynthResearchError(
                "malformed",
                f"{field_name} scheme {scheme!r} is not allowed; expected http or https",
                exit_code=2,
                detail={"field": field_name, "scheme": scheme},
            )
        return canonicalize_url(cleaned, field_name=field_name)

    # Check if origin looks like a repo path + commit locator (e.g. path@commit or path:commit)
    for sep in ("@", ":"):
        if sep in cleaned:
            maybe_path, maybe_commit = cleaned.rsplit(sep, 1)
            if _COMMIT_HEX_RE.match(maybe_commit.strip()) and not any(
                ch.isspace() for ch in maybe_path.strip()
            ):
                norm_path, norm_commit = canonicalize_repo_locator(
                    maybe_path, maybe_commit, field_name=field_name
                )
                return f"repo:{norm_path}@{norm_commit}"

    # Non-locator origin label: trim, collapse internal whitespace, and case-fold
    return " ".join(cleaned.split()).casefold()


def is_after_as_of(published: str, as_of: str) -> bool:
    """Return True strictly when published is a concrete YYYY-MM-DD date later than as_of."""
    if published == "unknown":
        return False
    pub_d = datetime.date.fromisoformat(published)
    as_of_d = datetime.date.fromisoformat(as_of)
    return pub_d > as_of_d


# ==================================================================================================
# 3. Candidate claims/sources validation and merged ledger persistence (E-01.2, E-01.3)
# ==================================================================================================


def validate_source_entry(
    raw_source: Any,
    *,
    as_of: str,
    field_prefix: str = "sources[]",
) -> Tuple[Dict[str, Any], CanonicalLocator]:
    """Validate one research source object and apply R-110 after-as-of tagging without dropping."""
    if not isinstance(raw_source, Mapping):
        raise SynthResearchError(
            "malformed",
            f"{field_prefix} must be a JSON object",
            exit_code=2,
            detail={"field": field_prefix},
        )

    raw_id = raw_source.get("id")
    if not isinstance(raw_id, str) or not raw_id.strip():
        raise SynthResearchError(
            "malformed",
            f"{field_prefix}.id must be a non-empty string",
            exit_code=2,
            detail={"field": f"{field_prefix}.id"},
        )
    sid = raw_id.strip()

    commit_opt = raw_source.get("commit")
    if commit_opt is not None and not isinstance(commit_opt, str):
        raise SynthResearchError(
            "malformed",
            f"{field_prefix}.commit must be a string when provided",
            exit_code=2,
            detail={"field": f"{field_prefix}.commit"},
        )
    loc = validate_source_locator(
        raw_source.get("locator"),
        commit=commit_opt,
        field_name=f"{field_prefix}.locator",
    )

    for req_text_key in ("title", "publisher"):
        val = raw_source.get(req_text_key)
        if not isinstance(val, str) or not val.strip():
            raise SynthResearchError(
                "malformed",
                f"{field_prefix}.{req_text_key} must be a non-empty string",
                exit_code=2,
                detail={"field": f"{field_prefix}.{req_text_key}"},
            )

    published = _validate_iso_date(
        raw_source.get("published"),
        field_name=f"{field_prefix}.published",
        allow_unknown=True,
    )
    accessed = _validate_iso_date(
        raw_source.get("accessed"),
        field_name=f"{field_prefix}.accessed",
        allow_unknown=False,
    )

    raw_origin = raw_source.get("origin")
    origin_val: Optional[str]
    if raw_origin is None:
        origin_val = None
    elif isinstance(raw_origin, str):
        origin_val = raw_origin.strip() or None
    else:
        raise SynthResearchError(
            "malformed",
            f"{field_prefix}.origin must be a string or null",
            exit_code=2,
            detail={"field": f"{field_prefix}.origin"},
        )
    canonical_origin_key = canonicalize_origin(
        origin_val, loc, field_name=f"{field_prefix}.origin"
    )

    raw_verdict = raw_source.get("verdict")
    verdict_val: Optional[str] = None
    if raw_verdict is not None:
        if (
            not isinstance(raw_verdict, str)
            or raw_verdict.strip().lower() not in CITATION_VERDICTS
        ):
            raise SynthResearchError(
                "malformed",
                f"{field_prefix}.verdict {raw_verdict!r} is not in {sorted(CITATION_VERDICTS)}",
                exit_code=2,
                detail={"field": f"{field_prefix}.verdict"},
            )
        verdict_val = raw_verdict.strip().lower()

    after = is_after_as_of(published, as_of)
    existing_tags = raw_source.get("tags")
    tags: List[str] = []
    if isinstance(existing_tags, list):
        for t in existing_tags:
            if isinstance(t, str) and t.strip() and t.strip() != AFTER_AS_OF_TAG:
                if t.strip() not in tags:
                    tags.append(t.strip())
    if after:
        tags.append(AFTER_AS_OF_TAG)

    normalized: Dict[str, Any] = {
        "id": sid,
        "locator": loc.canonical if loc.kind == "repo" else loc.raw,
        "canonical_locator": loc.canonical,
        "locator_kind": loc.kind,
        "title": str(raw_source["title"]).strip(),
        "publisher": str(raw_source["publisher"]).strip(),
        "published": published,
        "accessed": accessed,
        "origin": origin_val,
        "canonical_origin": canonical_origin_key,
        "verdict": verdict_val,
        "after_as_of": after,
        "tags": tags,
    }
    return normalized, loc


def validate_candidate_ledger(
    claims: Any,
    sources: Any,
    *,
    as_of: str,
    candidate_label: Optional[str] = None,
) -> ValidatedCandidateLedger:
    """Validate one research candidate's claims and sources ledgers (R-110, R-112, R-88)."""
    eff_as_of = _validate_iso_date(as_of, field_name="as_of", allow_unknown=False)

    if not isinstance(sources, list):
        raise SynthResearchError(
            "malformed",
            "candidate sources must be a list",
            exit_code=2,
            detail={"field": "sources", "candidate": candidate_label},
        )
    if not isinstance(claims, list):
        raise SynthResearchError(
            "malformed",
            "candidate claims must be a list",
            exit_code=2,
            detail={"field": "claims", "candidate": candidate_label},
        )

    validated_sources: List[Dict[str, Any]] = []
    sources_by_id: Dict[str, Dict[str, Any]] = {}
    after_ids: List[str] = []

    for idx, raw_src in enumerate(sources):
        src_entry, _loc = validate_source_entry(
            raw_src, as_of=eff_as_of, field_prefix=f"sources[{idx}]"
        )
        sid = src_entry["id"]
        if sid in sources_by_id:
            raise SynthResearchError(
                "malformed",
                f"duplicate source id {sid!r} at sources[{idx}]",
                exit_code=2,
                detail={"field": f"sources[{idx}].id", "source_id": sid},
            )
        if candidate_label is not None:
            src_entry["candidate"] = candidate_label
        sources_by_id[sid] = src_entry
        validated_sources.append(src_entry)
        if src_entry["after_as_of"]:
            after_ids.append(sid)

    validated_claims: List[Dict[str, Any]] = []
    seen_claim_ids: Set[str] = set()

    for idx, raw_claim in enumerate(claims):
        prefix = f"claims[{idx}]"
        if not isinstance(raw_claim, Mapping):
            raise SynthResearchError(
                "malformed",
                f"{prefix} must be a JSON object",
                exit_code=2,
                detail={"field": prefix},
            )
        raw_cid = raw_claim.get("id")
        if not isinstance(raw_cid, str) or not raw_cid.strip():
            raise SynthResearchError(
                "malformed",
                f"{prefix}.id must be a non-empty string",
                exit_code=2,
                detail={"field": f"{prefix}.id"},
            )
        cid = raw_cid.strip()
        if cid in seen_claim_ids:
            raise SynthResearchError(
                "malformed",
                f"duplicate claim id {cid!r} at {prefix}",
                exit_code=2,
                detail={"field": f"{prefix}.id", "claim_id": cid},
            )
        seen_claim_ids.add(cid)

        raw_text = raw_claim.get("text")
        if not isinstance(raw_text, str) or not raw_text.strip():
            raise SynthResearchError(
                "malformed",
                f"{prefix}.text must be a non-empty string",
                exit_code=2,
                detail={"field": f"{prefix}.text"},
            )

        raw_type = raw_claim.get("type")
        if (
            not isinstance(raw_type, str)
            or raw_type.strip().lower() not in CLAIM_TYPE_SET
        ):
            raise SynthResearchError(
                "malformed",
                f"{prefix}.type {raw_type!r} must be one of {CLAIM_TYPES}",
                exit_code=2,
                detail={"field": f"{prefix}.type"},
            )
        claim_type = raw_type.strip().lower()

        raw_conf = raw_claim.get("confidence")
        if (
            not isinstance(raw_conf, str)
            or raw_conf.strip().lower() not in CONFIDENCE_RANK
        ):
            raise SynthResearchError(
                "malformed",
                f"{prefix}.confidence {raw_conf!r} must be one of {CONFIDENCE_LEVELS}",
                exit_code=2,
                detail={"field": f"{prefix}.confidence"},
            )
        conf = raw_conf.strip().lower()

        raw_basis = raw_claim.get("basis")
        if not isinstance(raw_basis, str) or not raw_basis.strip():
            raise SynthResearchError(
                "malformed",
                f"{prefix}.basis must be a non-empty string",
                exit_code=2,
                detail={"field": f"{prefix}.basis"},
            )

        raw_impact = raw_claim.get("impact")
        if (
            not isinstance(raw_impact, str)
            or raw_impact.strip().lower() not in IMPACT_LEVEL_SET
        ):
            raise SynthResearchError(
                "malformed",
                f"{prefix}.impact {raw_impact!r} must be one of {IMPACT_LEVELS}",
                exit_code=2,
                detail={"field": f"{prefix}.impact"},
            )
        impact = raw_impact.strip().lower()

        raw_src_ids = raw_claim.get("sources")
        if not isinstance(raw_src_ids, list) or not raw_src_ids:
            raise SynthResearchError(
                "malformed",
                f"{prefix}.sources must be a non-empty list of source IDs",
                exit_code=2,
                detail={"field": f"{prefix}.sources"},
            )
        src_ids: List[str] = []
        seen_ref: Set[str] = set()
        for s_idx, raw_ref in enumerate(raw_src_ids):
            if not isinstance(raw_ref, str) or not raw_ref.strip():
                raise SynthResearchError(
                    "malformed",
                    f"{prefix}.sources[{s_idx}] must be a non-empty source ID string",
                    exit_code=2,
                    detail={"field": f"{prefix}.sources[{s_idx}]"},
                )
            ref_id = raw_ref.strip()
            if ref_id not in sources_by_id:
                raise SynthResearchError(
                    "malformed",
                    f"{prefix}.sources[{s_idx}] references unknown source ID {ref_id!r}",
                    exit_code=2,
                    detail={"field": f"{prefix}.sources[{s_idx}]", "source_id": ref_id},
                )
            if ref_id in seen_ref:
                raise SynthResearchError(
                    "malformed",
                    f"{prefix}.sources contains duplicate source ID {ref_id!r}",
                    exit_code=2,
                    detail={"field": f"{prefix}.sources", "source_id": ref_id},
                )
            seen_ref.add(ref_id)
            src_ids.append(ref_id)

        raw_quotes = raw_claim.get("quotes")
        if not isinstance(raw_quotes, Mapping):
            raise SynthResearchError(
                "malformed",
                f"{prefix}.quotes must be a mapping from source ID to verbatim quote",
                exit_code=2,
                detail={"field": f"{prefix}.quotes"},
            )
        quotes: Dict[str, str] = {}
        for q_key, q_val in raw_quotes.items():
            q_sid = str(q_key).strip()
            if q_sid not in seen_ref:
                raise SynthResearchError(
                    "malformed",
                    f"{prefix}.quotes contains unreferenced source ID {q_sid!r}",
                    exit_code=2,
                    detail={"field": f"{prefix}.quotes.{q_sid}", "source_id": q_sid},
                )
            if not isinstance(q_val, str) or not q_val.strip():
                raise SynthResearchError(
                    "malformed",
                    f"{prefix}.quotes.{q_sid} must be a non-empty verbatim quote",
                    exit_code=2,
                    detail={"field": f"{prefix}.quotes.{q_sid}", "source_id": q_sid},
                )
            quotes[q_sid] = q_val.strip()

        missing_quotes = [sid for sid in src_ids if sid not in quotes]
        if missing_quotes:
            raise SynthResearchError(
                "malformed",
                f"{prefix}.quotes is missing verbatim quote(s) for source ID(s): "
                f"{', '.join(missing_quotes)}",
                exit_code=2,
                detail={"field": f"{prefix}.quotes", "missing": missing_quotes},
            )

        contradicting_ids: List[str] = []
        raw_contra = raw_claim.get("contradicting_sources")
        if raw_contra is not None:
            if not isinstance(raw_contra, list):
                raise SynthResearchError(
                    "malformed",
                    f"{prefix}.contradicting_sources must be a list when provided",
                    exit_code=2,
                    detail={"field": f"{prefix}.contradicting_sources"},
                )
            for c_idx, item in enumerate(raw_contra):
                csid = item.get("source_id") if isinstance(item, Mapping) else item
                if not isinstance(csid, str) or not csid.strip():
                    raise SynthResearchError(
                        "malformed",
                        f"{prefix}.contradicting_sources[{c_idx}] must name a source ID",
                        exit_code=2,
                        detail={"field": f"{prefix}.contradicting_sources[{c_idx}]"},
                    )
                clean_csid = csid.strip()
                if clean_csid not in sources_by_id:
                    raise SynthResearchError(
                        "malformed",
                        f"{prefix}.contradicting_sources[{c_idx}] references unknown source "
                        f"ID {clean_csid!r}",
                        exit_code=2,
                        detail={
                            "field": f"{prefix}.contradicting_sources[{c_idx}]",
                            "source_id": clean_csid,
                        },
                    )
                contradicting_ids.append(clean_csid)

        claim_entry: Dict[str, Any] = {
            "id": cid,
            "text": raw_text.strip(),
            "type": claim_type,
            "sources": src_ids,
            "quotes": quotes,
            "confidence": conf,
            "basis": raw_basis.strip(),
            "impact": impact,
        }
        if contradicting_ids:
            claim_entry["contradicting_sources"] = contradicting_ids
        if candidate_label is not None:
            claim_entry["candidate"] = candidate_label
        for opt_key in ("question_id", "questions", "affects"):
            if opt_key in raw_claim and raw_claim[opt_key] is not None:
                claim_entry[opt_key] = copy.deepcopy(raw_claim[opt_key])
        validated_claims.append(claim_entry)

    return ValidatedCandidateLedger(
        candidate=candidate_label,
        as_of=eff_as_of,
        claims=tuple(validated_claims),
        sources=tuple(validated_sources),
        after_as_of_source_ids=tuple(after_ids),
    )


def _normalize_source_ref_entry(
    raw: Any,
    *,
    sources_by_id: Mapping[str, Mapping[str, Any]],
    default_candidate: Optional[str],
    field_name: str,
) -> Dict[str, Any]:
    if isinstance(raw, str):
        sid = raw.strip()
        cand = default_candidate
        verdict_override: Optional[str] = None
    elif isinstance(raw, Mapping):
        raw_sid = raw.get("source_id") or raw.get("id")
        if not isinstance(raw_sid, str) or not raw_sid.strip():
            raise SynthResearchError(
                "malformed",
                f"{field_name} entry must contain a non-empty 'source_id'",
                exit_code=2,
                detail={"field": field_name},
            )
        sid = raw_sid.strip()
        raw_cand = raw.get("candidate")
        cand = (
            raw_cand.strip()
            if isinstance(raw_cand, str) and raw_cand.strip()
            else default_candidate
        )
        raw_v = raw.get("verdict")
        if raw_v is not None:
            if (
                not isinstance(raw_v, str)
                or raw_v.strip().lower() not in CITATION_VERDICTS
            ):
                raise SynthResearchError(
                    "malformed",
                    f"{field_name}.verdict {raw_v!r} is not in {sorted(CITATION_VERDICTS)}",
                    exit_code=2,
                    detail={"field": f"{field_name}.verdict"},
                )
            verdict_override = raw_v.strip().lower()
        else:
            verdict_override = None
    else:
        raise SynthResearchError(
            "malformed",
            f"{field_name} entry must be a source ID string or object",
            exit_code=2,
            detail={"field": field_name},
        )

    if sid not in sources_by_id:
        raise SynthResearchError(
            "malformed",
            f"{field_name} references unknown source ID {sid!r}",
            exit_code=2,
            detail={"field": field_name, "source_id": sid},
        )
    src = sources_by_id[sid]
    eff_cand = cand or src.get("candidate")
    eff_verdict = (
        verdict_override if verdict_override is not None else src.get("verdict")
    )
    return {
        "source_id": sid,
        "candidate": eff_cand,
        "canonical_locator": src["canonical_locator"],
        "canonical_origin": src["canonical_origin"],
        "verdict": eff_verdict,
    }


def compute_corroboration(
    supporting_entries: Sequence[Mapping[str, Any]],
    sources_by_id: Mapping[str, Mapping[str, Any]],
    verdicts_by_source: Optional[Mapping[str, str]] = None,
) -> Tuple[int, List[str]]:
    """Count distinct canonical origins among verified supporting sources only (R-113)."""
    origins: Set[str] = set()
    for entry in supporting_entries:
        sid = str(entry["source_id"])
        entry_verdict = entry.get("verdict")
        if entry_verdict is None and verdicts_by_source is not None:
            entry_verdict = verdicts_by_source.get(sid)
        if entry_verdict is None and sid in sources_by_id:
            entry_verdict = sources_by_id[sid].get("verdict")
        if entry_verdict != "verified":
            continue
        origin = entry.get("canonical_origin")
        if not origin and sid in sources_by_id:
            origin = sources_by_id[sid].get("canonical_origin")
        if isinstance(origin, str) and origin:
            origins.add(origin)
    sorted_origins = sorted(origins)
    return len(sorted_origins), sorted_origins


def merge_claims_ledger(
    candidate_ledgers: Mapping[str, Union[ValidatedCandidateLedger, Mapping[str, Any]]],
    *,
    as_of: str,
    merged_claims: Optional[Sequence[Mapping[str, Any]]] = None,
    merged_sources: Optional[Sequence[Mapping[str, Any]]] = None,
    citation_verdicts: Optional[Any] = None,
    run_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Merge per-candidate research ledgers into a canonical claims.json document (R-113).

    Lists every supporting and contradicting source on each claim with its candidate of origin,
    canonicalizes URLs, repository locators, and primary origins identically, and counts
    corroboration strictly as distinct canonical origins among ``verified`` supporting sources.
    """
    eff_as_of = _validate_iso_date(as_of, field_name="as_of", allow_unknown=False)
    verdicts_map: Dict[str, str] = (
        validate_citation_verdicts(citation_verdicts)
        if citation_verdicts is not None
        else {}
    )

    validated_cands: Dict[str, ValidatedCandidateLedger] = {}
    for cand_label, raw_ledger in candidate_ledgers.items():
        if isinstance(raw_ledger, ValidatedCandidateLedger):
            validated_cands[cand_label] = raw_ledger
        elif isinstance(raw_ledger, Mapping):
            validated_cands[cand_label] = validate_candidate_ledger(
                raw_ledger.get("claims"),
                raw_ledger.get("sources"),
                as_of=eff_as_of,
                candidate_label=cand_label,
            )
        else:
            raise SynthResearchError(
                "malformed",
                f"candidate ledger for {cand_label!r} must be a ValidatedCandidateLedger or mapping",
                exit_code=2,
                detail={"candidate": cand_label},
            )

    sources_by_id: Dict[str, Dict[str, Any]] = {}
    # Map (candidate_label, orig_source_id) -> merged_source_id
    cand_source_id_map: Dict[Tuple[str, str], str] = {}

    if merged_sources is not None:
        for idx, raw_src in enumerate(merged_sources):
            src_entry, _loc = validate_source_entry(
                raw_src, as_of=eff_as_of, field_prefix=f"merged_sources[{idx}]"
            )
            sid = src_entry["id"]
            if sid in sources_by_id:
                raise SynthResearchError(
                    "malformed",
                    f"duplicate source id {sid!r} in merged_sources",
                    exit_code=2,
                    detail={"field": f"merged_sources[{idx}].id", "source_id": sid},
                )
            raw_cand = (
                raw_src.get("candidate") if isinstance(raw_src, Mapping) else None
            )
            if isinstance(raw_cand, str) and raw_cand.strip():
                src_entry["candidate"] = raw_cand.strip()
            raw_cands = (
                raw_src.get("candidates") if isinstance(raw_src, Mapping) else None
            )
            if isinstance(raw_cands, list):
                src_entry["candidates"] = sorted(
                    {str(c).strip() for c in raw_cands if str(c).strip()}
                )
            elif src_entry.get("candidate"):
                src_entry["candidates"] = [src_entry["candidate"]]
            if sid in verdicts_map:
                src_entry["verdict"] = verdicts_map[sid]
            sources_by_id[sid] = src_entry
    else:
        # Collect candidate sources, namespacing on ID collision with different locator/origin
        id_keys: Dict[str, Set[Tuple[str, str]]] = {}
        for cand_label, cledger in validated_cands.items():
            for src in cledger.sources:
                id_keys.setdefault(src["id"], set()).add(
                    (src["canonical_locator"], src["canonical_origin"])
                )

        for cand_label, cledger in validated_cands.items():
            for src in cledger.sources:
                orig_sid = src["id"]
                collides = len(id_keys.get(orig_sid, set())) > 1
                merged_sid = f"{cand_label}:{orig_sid}" if collides else orig_sid
                cand_source_id_map[(cand_label, orig_sid)] = merged_sid
                if merged_sid not in sources_by_id:
                    entry = copy.deepcopy(src)
                    entry["id"] = merged_sid
                    entry["candidate"] = cand_label
                    entry["candidates"] = [cand_label]
                    if merged_sid in verdicts_map:
                        entry["verdict"] = verdicts_map[merged_sid]
                    elif orig_sid in verdicts_map and not collides:
                        entry["verdict"] = verdicts_map[orig_sid]
                    sources_by_id[merged_sid] = entry
                else:
                    existing = sources_by_id[merged_sid]
                    cands_list = list(existing.get("candidates") or [])
                    if cand_label not in cands_list:
                        cands_list.append(cand_label)
                        existing["candidates"] = sorted(cands_list)

    # Also ensure any candidate source not in merged_sources is mapped if merged_sources was provided
    if merged_sources is not None:
        for cand_label, cledger in validated_cands.items():
            for src in cledger.sources:
                if src["id"] in sources_by_id:
                    cand_source_id_map[(cand_label, src["id"])] = src["id"]

    # Track candidate maximum confidence per claim ID across all candidate ledgers
    cand_max_conf: Dict[str, str] = {}
    cand_impacts: Dict[str, Set[str]] = {}
    cand_confidences_seen: Dict[str, Set[str]] = {}
    for _cand_label, cledger in validated_cands.items():
        for c in cledger.claims:
            cid = c["id"]
            conf = c["confidence"]
            cand_impacts.setdefault(cid, set()).add(c["impact"])
            cand_confidences_seen.setdefault(cid, set()).add(conf)
            if (
                cid not in cand_max_conf
                or CONFIDENCE_RANK[conf] > CONFIDENCE_RANK[cand_max_conf[cid]]
            ):
                cand_max_conf[cid] = conf

    out_claims: List[Dict[str, Any]] = []

    if merged_claims is not None:
        seen_ids: Set[str] = set()
        for idx, raw_claim in enumerate(merged_claims):
            prefix = f"merged_claims[{idx}]"
            if not isinstance(raw_claim, Mapping):
                raise SynthResearchError(
                    "malformed",
                    f"{prefix} must be a JSON object",
                    exit_code=2,
                    detail={"field": prefix},
                )
            cid = str(raw_claim.get("id") or "").strip()
            if not cid:
                raise SynthResearchError(
                    "malformed",
                    f"{prefix}.id must be a non-empty string",
                    exit_code=2,
                    detail={"field": f"{prefix}.id"},
                )
            if cid in seen_ids:
                raise SynthResearchError(
                    "malformed",
                    f"duplicate claim id {cid!r} in merged_claims",
                    exit_code=2,
                    detail={"field": f"{prefix}.id", "claim_id": cid},
                )
            seen_ids.add(cid)

            text = str(raw_claim.get("text") or "").strip()
            if not text:
                raise SynthResearchError(
                    "malformed",
                    f"{prefix}.text must be a non-empty string",
                    exit_code=2,
                    detail={"field": f"{prefix}.text"},
                )
            ctype = str(raw_claim.get("type") or "").strip().lower()
            if ctype not in CLAIM_TYPE_SET:
                raise SynthResearchError(
                    "malformed",
                    f"{prefix}.type {raw_claim.get('type')!r} must be one of {CLAIM_TYPES}",
                    exit_code=2,
                    detail={"field": f"{prefix}.type"},
                )
            conf = str(raw_claim.get("confidence") or "").strip().lower()
            if conf not in CONFIDENCE_RANK:
                raise SynthResearchError(
                    "malformed",
                    f"{prefix}.confidence {raw_claim.get('confidence')!r} must be one of {CONFIDENCE_LEVELS}",
                    exit_code=2,
                    detail={"field": f"{prefix}.confidence"},
                )
            basis = str(raw_claim.get("basis") or "").strip()
            if not basis:
                raise SynthResearchError(
                    "malformed",
                    f"{prefix}.basis must be a non-empty string",
                    exit_code=2,
                    detail={"field": f"{prefix}.basis"},
                )
            impact = str(raw_claim.get("impact") or "").strip().lower()
            if impact not in IMPACT_LEVEL_SET:
                raise SynthResearchError(
                    "malformed",
                    f"{prefix}.impact {raw_claim.get('impact')!r} must be one of {IMPACT_LEVELS}",
                    exit_code=2,
                    detail={"field": f"{prefix}.impact"},
                )

            raw_sup = raw_claim.get("supporting_sources")
            if raw_sup is None:
                raw_sup = raw_claim.get("sources") or []
            if not isinstance(raw_sup, list):
                raise SynthResearchError(
                    "malformed",
                    f"{prefix}.supporting_sources must be a list",
                    exit_code=2,
                    detail={"field": f"{prefix}.supporting_sources"},
                )
            sup_entries: List[Dict[str, Any]] = [
                _normalize_source_ref_entry(
                    item,
                    sources_by_id=sources_by_id,
                    default_candidate=None,
                    field_name=f"{prefix}.supporting_sources[{s_idx}]",
                )
                for s_idx, item in enumerate(raw_sup)
            ]

            raw_contra = raw_claim.get("contradicting_sources") or []
            if not isinstance(raw_contra, list):
                raise SynthResearchError(
                    "malformed",
                    f"{prefix}.contradicting_sources must be a list",
                    exit_code=2,
                    detail={"field": f"{prefix}.contradicting_sources"},
                )
            contra_entries: List[Dict[str, Any]] = [
                _normalize_source_ref_entry(
                    item,
                    sources_by_id=sources_by_id,
                    default_candidate=None,
                    field_name=f"{prefix}.contradicting_sources[{c_idx}]",
                )
                for c_idx, item in enumerate(raw_contra)
            ]

            # Apply verdict overrides
            for entry in sup_entries + contra_entries:
                sid = entry["source_id"]
                if sid in verdicts_map:
                    entry["verdict"] = verdicts_map[sid]

            explicit_cands = raw_claim.get("candidates")
            if isinstance(explicit_cands, list):
                cands = sorted(
                    {str(c).strip() for c in explicit_cands if str(c).strip()}
                )
            else:
                inferred_cands: Set[str] = set()
                for entry in sup_entries + contra_entries:
                    if entry.get("candidate"):
                        inferred_cands.add(str(entry["candidate"]))
                cands = sorted(inferred_cands)

            sup_source_ids: List[str] = []
            for entry in sup_entries:
                if entry["source_id"] not in sup_source_ids:
                    sup_source_ids.append(entry["source_id"])

            raw_quotes = raw_claim.get("quotes")
            quotes: Dict[str, str] = {}
            if isinstance(raw_quotes, Mapping):
                for qk, qv in raw_quotes.items():
                    if isinstance(qv, str) and qv.strip():
                        quotes[str(qk).strip()] = qv.strip()

            corr_count, corr_origins = compute_corroboration(
                sup_entries, sources_by_id, verdicts_by_source=verdicts_map
            )

            intro_by = raw_claim.get("introduced-by") or raw_claim.get("introduced_by")
            if not intro_by and not cands:
                intro_by = INTRODUCED_BY_SYNTHESIS

            merged_entry: Dict[str, Any] = {
                "id": cid,
                "text": text,
                "type": ctype,
                "sources": sup_source_ids,
                "supporting_sources": sup_entries,
                "contradicting_sources": contra_entries,
                "candidates": cands,
                "quotes": quotes,
                "confidence": conf,
                "basis": basis,
                "impact": impact,
                "corroboration_count": corr_count,
                "corroborating_origins": corr_origins,
                "introduced_by": intro_by,
                "introduced-by": intro_by,
            }
            if cid in cand_impacts:
                merged_entry["participant_impacts"] = sorted(cand_impacts[cid])
            if cid in cand_confidences_seen:
                merged_entry["candidate_confidences"] = sorted(
                    cand_confidences_seen[cid], key=lambda x: CONFIDENCE_RANK[x]
                )
            for opt_key in ("question_id", "questions", "affects"):
                if opt_key in raw_claim and raw_claim[opt_key] is not None:
                    merged_entry[opt_key] = copy.deepcopy(raw_claim[opt_key])
            out_claims.append(merged_entry)
    else:
        # Programmatically merge candidate claims by claim id
        grouped: Dict[str, List[Tuple[str, Dict[str, Any]]]] = {}
        claim_order: List[str] = []
        for cand_label, cledger in validated_cands.items():
            for claim in cledger.claims:
                cid = claim["id"]
                if cid not in grouped:
                    grouped[cid] = []
                    claim_order.append(cid)
                grouped[cid].append((cand_label, claim))

        for cid in claim_order:
            items = grouped[cid]
            first_claim = items[0][1]
            sup_entries_prog: List[Dict[str, Any]] = []
            contra_entries_prog: List[Dict[str, Any]] = []
            quotes_prog: Dict[str, str] = {}
            cands_set: Set[str] = set()
            max_conf = "low"
            any_high_impact = False
            impacts_seen: Set[str] = set()
            confs_seen: Set[str] = set()

            for cand_label, claim in items:
                cands_set.add(cand_label)
                confs_seen.add(claim["confidence"])
                impacts_seen.add(claim["impact"])
                if CONFIDENCE_RANK[claim["confidence"]] > CONFIDENCE_RANK[max_conf]:
                    max_conf = claim["confidence"]
                if claim["impact"] == "high":
                    any_high_impact = True

                for orig_sid in claim["sources"]:
                    msid = cand_source_id_map[(cand_label, orig_sid)]
                    src_obj = sources_by_id[msid]
                    sup_entries_prog.append(
                        {
                            "source_id": msid,
                            "candidate": cand_label,
                            "canonical_locator": src_obj["canonical_locator"],
                            "canonical_origin": src_obj["canonical_origin"],
                            "verdict": src_obj.get("verdict"),
                        }
                    )
                    if orig_sid in claim["quotes"] and msid not in quotes_prog:
                        quotes_prog[msid] = claim["quotes"][orig_sid]

                for orig_csid in claim.get("contradicting_sources") or ():
                    mcsid = cand_source_id_map[(cand_label, orig_csid)]
                    src_obj = sources_by_id[mcsid]
                    contra_entries_prog.append(
                        {
                            "source_id": mcsid,
                            "candidate": cand_label,
                            "canonical_locator": src_obj["canonical_locator"],
                            "canonical_origin": src_obj["canonical_origin"],
                            "verdict": src_obj.get("verdict"),
                        }
                    )

            sup_source_ids_prog: List[str] = []
            for e in sup_entries_prog:
                if e["source_id"] not in sup_source_ids_prog:
                    sup_source_ids_prog.append(e["source_id"])

            corr_count, corr_origins = compute_corroboration(
                sup_entries_prog, sources_by_id, verdicts_by_source=verdicts_map
            )
            merged_prog: Dict[str, Any] = {
                "id": cid,
                "text": first_claim["text"],
                "type": first_claim["type"],
                "sources": sup_source_ids_prog,
                "supporting_sources": sup_entries_prog,
                "contradicting_sources": contra_entries_prog,
                "candidates": sorted(cands_set),
                "quotes": quotes_prog,
                "confidence": max_conf,
                "basis": first_claim["basis"],
                "impact": "high" if any_high_impact else "normal",
                "corroboration_count": corr_count,
                "corroborating_origins": corr_origins,
                "introduced_by": None,
                "introduced-by": None,
                "participant_impacts": sorted(impacts_seen),
                "candidate_confidences": sorted(
                    confs_seen, key=lambda x: CONFIDENCE_RANK[x]
                ),
            }
            for opt_key in ("question_id", "questions", "affects"):
                if opt_key in first_claim and first_claim[opt_key] is not None:
                    merged_prog[opt_key] = copy.deepcopy(first_claim[opt_key])
            out_claims.append(merged_prog)

    ledger: Dict[str, Any] = {
        "synth_schema": SYNTH_SCHEMA_VERSION,
        "as_of": eff_as_of,
        "claims": out_claims,
        "sources": list(sources_by_id.values()),
        "contradictions": [],
        "capped_claims": [],
        "last_checked_snapshot": None,
    }
    if run_id is not None:
        ledger["run_id"] = run_id
    if cand_max_conf:
        ledger["candidate_max_confidence"] = dict(cand_max_conf)
    return ledger


def write_claims_ledger(
    companion_dir: Path,
    claims_ledger: Mapping[str, Any],
) -> Path:
    """Persist <C>/claims.json atomically (mkstemp, flush, fsync, replace) conforming to schema."""
    payload = copy.deepcopy(dict(claims_ledger))
    payload["synth_schema"] = SYNTH_SCHEMA_VERSION
    if not isinstance(payload.get("claims"), list):
        raise SynthResearchError(
            "malformed",
            "claims ledger must contain a 'claims' list",
            exit_code=2,
            detail={"field": "claims"},
        )
    if not isinstance(payload.get("sources"), list):
        raise SynthResearchError(
            "malformed",
            "claims ledger must contain a 'sources' list",
            exit_code=2,
            detail={"field": "sources"},
        )
    target = Path(companion_dir) / CLAIMS_FILENAME
    _synth_state.atomic_write_json(target, payload)
    return target


def load_claims_ledger(companion_dir: Path) -> Dict[str, Any]:
    """Load <C>/claims.json from the brief companion directory."""
    target = Path(companion_dir) / CLAIMS_FILENAME
    if not target.is_file():
        raise SynthResearchError(
            "claims-missing",
            f"claims ledger not found at {target.name}",
            exit_code=2,
        )
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SynthResearchError(
            "malformed",
            f"cannot parse {target.name}: {exc}",
            exit_code=2,
        ) from exc
    if not isinstance(data, dict):
        raise SynthResearchError(
            "malformed",
            f"{target.name} root must be a JSON object",
            exit_code=2,
        )
    return data


# ==================================================================================================
# 4. Citation-check scoping, verdicts, snapshot, and confidence caps (E-02, R-114..R-114f)
# ==================================================================================================


def validate_citation_verdicts(
    raw_verdicts: Any,
    *,
    known_source_ids: Optional[Collection[str]] = None,
) -> Dict[str, str]:
    """Validate verify-role citation_verdicts against the closed 4-value enum ('malformed')."""
    if raw_verdicts is None:
        return {}
    try:
        parsed = _synth_outcome.validate_citation_verdicts(raw_verdicts) or {}
    except _synth_outcome.SynthOutcomeError as exc:
        raise SynthResearchError(
            "malformed",
            exc.message,
            exit_code=2,
            detail=exc.detail,
        ) from exc

    if known_source_ids is not None:
        known = {str(s).strip() for s in known_source_ids}
        unknown = sorted(set(parsed.keys()) - known)
        if unknown:
            raise SynthResearchError(
                "malformed",
                f"citation_verdicts references unknown source ID(s): {', '.join(unknown)}",
                exit_code=2,
                detail={"field": "citation_verdicts", "unknown": unknown},
            )
    return parsed


def _claim_qualifies_for_citation_check(claim: Mapping[str, Any], mode: str) -> bool:
    if mode == "quick":
        if str(claim.get("impact") or "").strip().lower() == "high":
            return True
        p_impacts = claim.get("participant_impacts")
        if isinstance(p_impacts, list) and any(
            str(x).strip().lower() == "high" for x in p_impacts
        ):
            return True
        return False

    # thorough mode: any claim given confidence medium or high by any candidate
    if str(claim.get("confidence") or "").strip().lower() in ("medium", "high"):
        return True
    c_confs = claim.get("candidate_confidences")
    if isinstance(c_confs, list) and any(
        str(x).strip().lower() in ("medium", "high") for x in c_confs
    ):
        return True
    return False


def _claim_all_source_ids(claim: Mapping[str, Any]) -> List[str]:
    ids: List[str] = []
    seen: Set[str] = set()

    def _add(sid: str) -> None:
        if sid and sid not in seen:
            seen.add(sid)
            ids.append(sid)

    for raw in claim.get("sources") or ():
        if isinstance(raw, str):
            _add(raw.strip())
    for list_key in ("supporting_sources", "contradicting_sources"):
        for item in claim.get(list_key) or ():
            if isinstance(item, str):
                _add(item.strip())
            elif isinstance(item, Mapping):
                sid = item.get("source_id") or item.get("id")
                if isinstance(sid, str):
                    _add(sid.strip())
    return ids


def select_citation_check_sources(
    claims: Sequence[Mapping[str, Any]],
    sources: Sequence[Mapping[str, Any]],
    *,
    mode: str = "quick",
    has_web_access: bool = True,
    phase: str = "pre-reconciliation",
) -> CitationCheckSelection:
    """Select sources for verify-role citation checks and default all others to not-checked.

    - ``quick`` mode selects claims marked ``impact == 'high'`` by any participant;
    - ``thorough`` mode selects every claim given ``confidence`` in ``('medium', 'high')``
      by any candidate;
    - every source on unselected claims defaults to ``not-checked``;
    - every URL source defaults to ``not-checked`` when the verify ACE lacks web access
      (repository path+commit sources remain eligible for local verification).
    """
    if not isinstance(mode, str) or mode.strip() not in ASSURANCE_MODES:
        raise SynthResearchError(
            "invalid-mode",
            f"assurance mode must be 'quick' or 'thorough', got {mode!r}",
            exit_code=2,
            detail={"mode": mode},
        )
    eff_mode = mode.strip()
    if not isinstance(phase, str) or phase.strip() not in CITATION_PHASES:
        raise SynthResearchError(
            "invalid-phase",
            f"citation check phase must be one of {sorted(CITATION_PHASES)}, got {phase!r}",
            exit_code=2,
            detail={"phase": phase},
        )
    eff_phase = phase.strip()

    selected_claims: List[str] = []
    selected_source_ids: Set[str] = set()
    for claim in claims:
        if _claim_qualifies_for_citation_check(claim, eff_mode):
            cid = str(claim.get("id") or "").strip()
            if cid:
                selected_claims.append(cid)
            selected_source_ids.update(_claim_all_source_ids(claim))

    to_check: List[str] = []
    skipped_urls: List[str] = []
    unselected: List[str] = []
    default_verdicts: Dict[str, str] = {}

    for src in sources:
        sid = str(src.get("id") or "").strip()
        if not sid:
            continue
        loc_kind = src.get("locator_kind")
        if loc_kind not in ("url", "repo"):
            loc = validate_source_locator(
                src.get("locator"), field_name=f"source.{sid}.locator"
            )
            is_url = loc.is_url
        else:
            is_url = loc_kind == "url"

        if sid not in selected_source_ids:
            unselected.append(sid)
            default_verdicts[sid] = "not-checked"
        elif is_url and not has_web_access:
            skipped_urls.append(sid)
            default_verdicts[sid] = "not-checked"
        else:
            to_check.append(sid)

    return CitationCheckSelection(
        phase=eff_phase,
        mode=eff_mode,
        has_web_access=bool(has_web_access),
        selected_claim_ids=tuple(selected_claims),
        sources_to_check=tuple(to_check),
        skipped_url_sources=tuple(skipped_urls),
        unselected_sources=tuple(unselected),
        default_verdicts=default_verdicts,
    )


def merge_citation_verdicts(
    selection: CitationCheckSelection,
    incoming_verdicts: Any,
    *,
    existing_verdicts: Optional[Mapping[str, str]] = None,
) -> Dict[str, str]:
    """Validate incoming verify verdicts and merge with selection defaults (not-checked)."""
    known_ids = (
        set(selection.sources_to_check)
        | set(selection.skipped_url_sources)
        | set(selection.unselected_sources)
    )
    if existing_verdicts:
        known_ids.update(existing_verdicts.keys())

    validated_incoming = validate_citation_verdicts(
        incoming_verdicts, known_source_ids=known_ids if known_ids else None
    )

    merged: Dict[str, str] = {}
    if existing_verdicts:
        for k, v in existing_verdicts.items():
            merged[str(k)] = str(v)

    for sid, def_v in selection.default_verdicts.items():
        if sid not in merged:
            merged[sid] = def_v

    for sid, verdict in validated_incoming.items():
        merged[sid] = verdict

    # Enforce not-checked on skipped URLs when verify ACE lacks web access
    for sid in selection.skipped_url_sources:
        if not selection.has_web_access:
            merged[sid] = "not-checked"

    for sid in selection.sources_to_check:
        merged.setdefault(sid, "not-checked")

    return merged


def _source_signature(
    src_obj: Optional[Mapping[str, Any]],
    quote: Optional[str],
) -> Dict[str, Any]:
    if src_obj is None:
        return {"canonical_locator": None, "canonical_origin": None, "quote": quote}
    return {
        "canonical_locator": src_obj.get("canonical_locator") or src_obj.get("locator"),
        "canonical_origin": src_obj.get("canonical_origin") or src_obj.get("origin"),
        "quote": quote,
    }


def capture_last_checked_snapshot(
    claims_ledger: Mapping[str, Any],
    citation_verdicts: Optional[Any] = None,
) -> Dict[str, Any]:
    """Capture an immutable snapshot of the claims ledger right after the final citation check."""
    verdicts_map = (
        validate_citation_verdicts(citation_verdicts)
        if citation_verdicts is not None
        else {}
    )
    sources_snap: Dict[str, Dict[str, Any]] = {}
    for src in claims_ledger.get("sources") or ():
        if not isinstance(src, Mapping):
            continue
        sid = str(src.get("id") or "").strip()
        if not sid:
            continue
        eff_v = verdicts_map.get(sid) or src.get("verdict") or "not-checked"
        sources_snap[sid] = {
            "id": sid,
            "locator": src.get("locator"),
            "canonical_locator": src.get("canonical_locator") or src.get("locator"),
            "canonical_origin": src.get("canonical_origin") or src.get("origin"),
            "published": src.get("published"),
            "verdict": eff_v,
        }

    claims_snap: Dict[str, Dict[str, Any]] = {}
    for claim in claims_ledger.get("claims") or ():
        if not isinstance(claim, Mapping):
            continue
        cid = str(claim.get("id") or "").strip()
        if not cid:
            continue
        quotes = claim.get("quotes") if isinstance(claim.get("quotes"), Mapping) else {}
        sup_list = _extract_claim_source_entries(
            claim, "supporting_sources", sources_snap, verdicts_map
        )
        contra_list = _extract_claim_source_entries(
            claim, "contradicting_sources", sources_snap, verdicts_map
        )
        sup_sigs: Dict[str, Dict[str, Any]] = {}
        sup_verdicts: Dict[str, str] = {}
        for entry in sup_list:
            sid = entry["source_id"]
            sup_sigs[sid] = _source_signature(sources_snap.get(sid), quotes.get(sid))
            sup_verdicts[sid] = entry["verdict"] or "not-checked"
        contra_sigs: Dict[str, Dict[str, Any]] = {}
        contra_verdicts: Dict[str, str] = {}
        for entry in contra_list:
            sid = entry["source_id"]
            contra_sigs[sid] = _source_signature(sources_snap.get(sid), quotes.get(sid))
            contra_verdicts[sid] = entry["verdict"] or "not-checked"

        claims_snap[cid] = {
            "id": cid,
            "text": str(claim.get("text") or "").strip(),
            "confidence": str(claim.get("confidence") or "low").strip().lower(),
            "supporting_sources": sup_sigs,
            "supporting_verdicts": sup_verdicts,
            "contradicting_sources": contra_sigs,
            "contradicting_verdicts": contra_verdicts,
            "candidates": sorted(
                {
                    str(c).strip()
                    for c in (claim.get("candidates") or ())
                    if str(c).strip()
                }
            ),
            "introduced_by": claim.get("introduced-by") or claim.get("introduced_by"),
        }

    return {
        "synth_schema": SYNTH_SCHEMA_VERSION,
        "claims": claims_snap,
        "sources": sources_snap,
    }


def _extract_claim_source_entries(
    claim: Mapping[str, Any],
    key: str,
    sources_by_id: Mapping[str, Mapping[str, Any]],
    verdicts_map: Mapping[str, str],
) -> List[Dict[str, Any]]:
    raw_list = claim.get(key)
    if raw_list is None and key == "supporting_sources":
        raw_list = claim.get("sources") or []
    if not isinstance(raw_list, list):
        return []
    out: List[Dict[str, Any]] = []
    for item in raw_list:
        if isinstance(item, str):
            sid = item.strip()
            src = sources_by_id.get(sid, {})
            verdict = verdicts_map.get(sid) or src.get("verdict") or "not-checked"
            out.append(
                {
                    "source_id": sid,
                    "candidate": src.get("candidate"),
                    "canonical_locator": src.get("canonical_locator")
                    or src.get("locator"),
                    "canonical_origin": src.get("canonical_origin")
                    or src.get("origin"),
                    "verdict": verdict,
                }
            )
        elif isinstance(item, Mapping):
            sid = str(item.get("source_id") or item.get("id") or "").strip()
            src = sources_by_id.get(sid, {})
            # Preserve an explicit per-claim not-checked verdict if already set, else use verdicts_map
            verdict = (
                verdicts_map.get(sid)
                if sid in verdicts_map
                else (item.get("verdict") or src.get("verdict") or "not-checked")
            )
            entry = dict(item)
            entry["source_id"] = sid
            entry.setdefault("candidate", src.get("candidate"))
            entry.setdefault(
                "canonical_locator", src.get("canonical_locator") or src.get("locator")
            )
            entry.setdefault(
                "canonical_origin", src.get("canonical_origin") or src.get("origin")
            )
            entry["verdict"] = verdict
            out.append(entry)
    return out


def _claim_has_candidate_of_origin(
    claim: Mapping[str, Any],
    supporting_entries: Sequence[Mapping[str, Any]],
    candidate_max_confidence: Optional[Mapping[str, str]],
) -> bool:
    intro = claim.get("introduced-by") or claim.get("introduced_by")
    if isinstance(intro, str) and intro.strip().lower() == INTRODUCED_BY_SYNTHESIS:
        return False
    cands = claim.get("candidates")
    if isinstance(cands, list):
        if any(str(c).strip() for c in cands):
            return True
        # Explicitly empty candidates list means no candidate of origin
        return False
    cand_single = claim.get("candidate")
    if isinstance(cand_single, str) and cand_single.strip():
        return True
    if any(
        isinstance(e.get("candidate"), str) and str(e.get("candidate")).strip()
        for e in supporting_entries
    ):
        return True
    cid = str(claim.get("id") or "").strip()
    if candidate_max_confidence is not None and cid in candidate_max_confidence:
        return True
    return False


def enforce_confidence_caps(
    claims_ledger: Mapping[str, Any],
    citation_verdicts: Optional[Any] = None,
    candidate_max_confidence: Optional[Mapping[str, str]] = None,
    last_checked_snapshot: Optional[Mapping[str, Any]] = None,
) -> ConfidenceCapResult:
    """Enforce deterministic confidence caps (R-114a..R-114f) idempotently with zero dispatches.

    - ``R-114a``: cap any claim with zero ``verified`` supporting sources at ``low``;
    - ``R-114b``: list every claim with a ``verified`` contradicting source in contradictions;
    - ``R-114c``: cap final confidence at the highest confidence any candidate originally assigned;
    - ``R-114d``: idempotent on repeated invocations with zero extra dispatches;
    - ``R-114e``: detect post-citation-check ``synth-refine`` edits against
      ``last_checked_snapshot`` (text edits mark all claim sources ``not-checked``; unchanged-text
      source edits mark only new/modified sources ``not-checked``; confidence raises re-apply
      ``R-114a``/``R-114c``; claims with no candidate of origin receive ``introduced-by: synthesis``
      and are capped at ``low`` regardless of verdicts);
    - ``R-114f``: return every claim capped under ``R-114e`` for inclusion under
      ``## Contradictions and open evidence``.
    """
    ledger = copy.deepcopy(dict(claims_ledger))
    verdicts_map = (
        validate_citation_verdicts(citation_verdicts)
        if citation_verdicts is not None
        else {}
    )

    eff_cand_max: Dict[str, str] = {}
    ledger_cand_max = ledger.get("candidate_max_confidence")
    if isinstance(ledger_cand_max, Mapping):
        for k, v in ledger_cand_max.items():
            eff_cand_max[str(k)] = str(v).strip().lower()
    if candidate_max_confidence is not None:
        for k, v in candidate_max_confidence.items():
            v_norm = str(v).strip().lower()
            if v_norm not in CONFIDENCE_RANK:
                raise SynthResearchError(
                    "malformed",
                    f"candidate_max_confidence[{k!r}] {v!r} is not in {CONFIDENCE_LEVELS}",
                    exit_code=2,
                    detail={"field": f"candidate_max_confidence.{k}"},
                )
            eff_cand_max[str(k)] = v_norm

    eff_snapshot: Optional[Mapping[str, Any]] = (
        last_checked_snapshot
        if last_checked_snapshot is not None
        else ledger.get("last_checked_snapshot")
    )
    snap_claims: Mapping[str, Any] = (
        eff_snapshot.get("claims")
        if isinstance(eff_snapshot, Mapping)
        and isinstance(eff_snapshot.get("claims"), Mapping)
        else {}
    )
    snap_sources: Mapping[str, Any] = (
        eff_snapshot.get("sources")
        if isinstance(eff_snapshot, Mapping)
        and isinstance(eff_snapshot.get("sources"), Mapping)
        else {}
    )

    # Index sources and ensure canonical fields + verdict defaults
    sources_list: List[Dict[str, Any]] = list(ledger.get("sources") or [])
    sources_by_id: Dict[str, Dict[str, Any]] = {}
    for src in sources_list:
        if not isinstance(src, dict):
            continue
        sid = str(src.get("id") or "").strip()
        if not sid:
            continue
        if "canonical_locator" not in src or "canonical_origin" not in src:
            loc = validate_source_locator(
                src.get("locator"),
                commit=src.get("commit"),
                field_name=f"source.{sid}.locator",
            )
            src.setdefault("canonical_locator", loc.canonical)
            src.setdefault("locator_kind", loc.kind)
            src.setdefault(
                "canonical_origin",
                canonicalize_origin(
                    src.get("origin"), loc, field_name=f"source.{sid}.origin"
                ),
            )
        if sid in verdicts_map:
            src["verdict"] = verdicts_map[sid]
        elif not src.get("verdict"):
            src["verdict"] = "not-checked"
        sources_by_id[sid] = src

    # Mark any newly added or modified source (relative to snapshot) as not-checked at source level
    if eff_snapshot is not None:
        for sid, src in sources_by_id.items():
            prev_src = snap_sources.get(sid)
            if prev_src is None:
                src["verdict"] = "not-checked"
            else:
                prev_loc = prev_src.get("canonical_locator") or prev_src.get("locator")
                prev_ori = prev_src.get("canonical_origin") or prev_src.get("origin")
                cur_loc = src.get("canonical_locator") or src.get("locator")
                cur_ori = src.get("canonical_origin") or src.get("origin")
                if prev_loc != cur_loc or prev_ori != cur_ori:
                    src["verdict"] = "not-checked"

    contradictions: List[Dict[str, Any]] = []
    capped_claims: List[Dict[str, Any]] = []
    claims_list: List[Dict[str, Any]] = list(ledger.get("claims") or [])

    # Track per-source verdicts observed across claims so top-level source verdict stays honest
    source_verified_on_any_claim: Set[str] = set()
    source_invalidated_on_any_claim: Set[str] = set()

    for claim in claims_list:
        if not isinstance(claim, dict):
            continue
        cid = str(claim.get("id") or "").strip()
        raw_conf = str(claim.get("confidence") or "low").strip().lower()
        if raw_conf not in CONFIDENCE_RANK:
            raise SynthResearchError(
                "malformed",
                f"claim {cid!r} has invalid confidence {claim.get('confidence')!r}",
                exit_code=2,
                detail={"claim_id": cid, "field": "confidence"},
            )
        quotes = claim.get("quotes") if isinstance(claim.get("quotes"), Mapping) else {}

        # Build supporting and contradicting entries with baseline verdicts
        sup_entries = _extract_claim_source_entries(
            claim, "supporting_sources", sources_by_id, verdicts_map
        )
        contra_entries = _extract_claim_source_entries(
            claim, "contradicting_sources", sources_by_id, verdicts_map
        )

        # Preserve previously recorded R-114e reasons for idempotency (R-114d)
        prev_r114e_reasons: List[str] = [
            str(r)
            for r in (claim.get("r114e_reasons") or ())
            if isinstance(r, str) and r.strip()
        ]
        r114e_reasons: List[str] = list(prev_r114e_reasons)

        def _add_r114e_reason(reason: str) -> None:
            if reason not in r114e_reasons:
                r114e_reasons.append(reason)

        # Check candidate of origin (synthesis-introduced claims)
        has_candidate = _claim_has_candidate_of_origin(
            claim, sup_entries, eff_cand_max if eff_cand_max else None
        )
        is_synthesis_origin = not has_candidate
        if is_synthesis_origin:
            claim["introduced_by"] = INTRODUCED_BY_SYNTHESIS
            claim["introduced-by"] = INTRODUCED_BY_SYNTHESIS
            _add_r114e_reason("introduced-by: synthesis")

        # Diff against last_checked_snapshot (R-114e)
        post_check_text_changed = False
        post_check_sources_changed = False
        post_check_conf_raised = False
        post_check_new_claim = False

        if eff_snapshot is not None:
            prev_claim = snap_claims.get(cid)
            if prev_claim is None:
                post_check_new_claim = True
                for entry in sup_entries + contra_entries:
                    entry["verdict"] = "not-checked"
                    sid = entry["source_id"]
                    if sid in sources_by_id and sid not in snap_sources:
                        sources_by_id[sid]["verdict"] = "not-checked"
                _add_r114e_reason("added-after-citation-check")
            else:
                prev_text = str(prev_claim.get("text") or "").strip()
                cur_text = str(claim.get("text") or "").strip()
                prev_conf = str(prev_claim.get("confidence") or "low").strip().lower()
                prev_sup_sigs: Mapping[str, Any] = (
                    prev_claim.get("supporting_sources") or {}
                )
                prev_sup_verdicts: Mapping[str, str] = (
                    prev_claim.get("supporting_verdicts") or {}
                )
                prev_contra_sigs: Mapping[str, Any] = (
                    prev_claim.get("contradicting_sources") or {}
                )
                prev_contra_verdicts: Mapping[str, str] = (
                    prev_claim.get("contradicting_verdicts") or {}
                )

                if cur_text != prev_text:
                    post_check_text_changed = True
                    for entry in sup_entries + contra_entries:
                        entry["verdict"] = "not-checked"
                        source_invalidated_on_any_claim.add(entry["source_id"])
                    _add_r114e_reason("text-changed-after-citation-check")
                else:
                    # Text unchanged: check each supporting & contradicting source individually
                    for entry in sup_entries:
                        sid = entry["source_id"]
                        cur_sig = _source_signature(
                            sources_by_id.get(sid), quotes.get(sid)
                        )
                        if sid not in prev_sup_sigs or prev_sup_sigs[sid] != cur_sig:
                            entry["verdict"] = "not-checked"
                            source_invalidated_on_any_claim.add(sid)
                            post_check_sources_changed = True
                        else:
                            # Unchanged source retains its checked verdict
                            checked_v = (
                                prev_sup_verdicts.get(sid)
                                or verdicts_map.get(sid)
                                or sources_by_id.get(sid, {}).get("verdict")
                                or "not-checked"
                            )
                            entry["verdict"] = checked_v

                    for entry in contra_entries:
                        sid = entry["source_id"]
                        cur_sig = _source_signature(
                            sources_by_id.get(sid), quotes.get(sid)
                        )
                        if (
                            sid not in prev_contra_sigs
                            or prev_contra_sigs[sid] != cur_sig
                        ):
                            entry["verdict"] = "not-checked"
                            source_invalidated_on_any_claim.add(sid)
                            post_check_sources_changed = True
                        else:
                            checked_v = (
                                prev_contra_verdicts.get(sid)
                                or verdicts_map.get(sid)
                                or sources_by_id.get(sid, {}).get("verdict")
                                or "not-checked"
                            )
                            entry["verdict"] = checked_v

                if CONFIDENCE_RANK[raw_conf] > CONFIDENCE_RANK[prev_conf]:
                    post_check_conf_raised = True

        # Track verified sources for top-level source verdict consistency
        for entry in sup_entries + contra_entries:
            if entry.get("verdict") == "verified":
                source_verified_on_any_claim.add(entry["source_id"])

        # Recompute corroboration strictly from verified supporting sources
        corr_count, corr_origins = compute_corroboration(sup_entries, sources_by_id)
        verified_supporting = [e for e in sup_entries if e.get("verdict") == "verified"]
        verified_contradicting = [
            e for e in contra_entries if e.get("verdict") == "verified"
        ]

        # Enforce caps (R-114a, R-114c, R-114e)
        eff_conf = raw_conf
        cap_reasons: List[str] = []

        # Synthesis-origin claims are always capped at low regardless of verdicts
        if is_synthesis_origin:
            eff_conf = "low"
            cap_reasons.append("introduced-by: synthesis")

        # R-114a: zero verified supporting sources -> cap at low
        if not verified_supporting:
            if CONFIDENCE_RANK[eff_conf] > CONFIDENCE_RANK["low"]:
                eff_conf = "low"
            if "no-verified-supporting-source" not in cap_reasons:
                cap_reasons.append("no-verified-supporting-source")
            if post_check_sources_changed:
                _add_r114e_reason("sources-changed-after-citation-check")

        # R-114c: never exceed highest confidence any candidate originally assigned
        if cid in eff_cand_max:
            cmax = eff_cand_max[cid]
            if CONFIDENCE_RANK[eff_conf] > CONFIDENCE_RANK[cmax]:
                eff_conf = cmax
                cap_reasons.append(f"candidate-max-confidence:{cmax}")

        # If confidence was raised after citation check and capped back down, record under R-114e
        if (
            post_check_conf_raised
            and CONFIDENCE_RANK[eff_conf] < CONFIDENCE_RANK[raw_conf]
        ):
            _add_r114e_reason("confidence-raised-after-citation-check")

        # Determine whether this claim is capped under R-114e (for R-114f)
        # Note: if text was unchanged and a new source was added while another supporting source
        # stayed verified, post_check_sources_changed is True, verified_supporting is non-empty,
        # and no R-114e cap fired -> NOT added to capped_claims!
        claim_capped_under_r114e = bool(
            is_synthesis_origin
            or post_check_new_claim
            or post_check_text_changed
            or (post_check_sources_changed and not verified_supporting)
            or (
                post_check_conf_raised
                and CONFIDENCE_RANK[eff_conf] < CONFIDENCE_RANK[raw_conf]
            )
            or bool(prev_r114e_reasons)
        )

        # R-114b: verified contradicting source -> list under contradictions
        if verified_contradicting:
            contradictions.append(
                {
                    "claim_id": cid,
                    "text": claim.get("text", ""),
                    "confidence": eff_conf,
                    "supporting_sources": copy.deepcopy(sup_entries),
                    "contradicting_sources": copy.deepcopy(verified_contradicting),
                }
            )

        claim["confidence"] = eff_conf
        claim["supporting_sources"] = sup_entries
        claim["contradicting_sources"] = contra_entries
        claim["corroboration_count"] = corr_count
        claim["corroborating_origins"] = corr_origins
        if r114e_reasons:
            claim["r114e_reasons"] = list(r114e_reasons)

        if claim_capped_under_r114e:
            capped_entry = {
                "claim_id": cid,
                "text": claim.get("text", ""),
                "confidence": eff_conf,
                "introduced_by": claim.get("introduced_by"),
                "reasons": list(r114e_reasons) or list(cap_reasons),
            }
            capped_claims.append(capped_entry)

    # Update top-level source verdicts when invalidated on a claim and not verified elsewhere
    for sid in source_invalidated_on_any_claim:
        if sid not in source_verified_on_any_claim and sid in sources_by_id:
            sources_by_id[sid]["verdict"] = "not-checked"

    ledger["synth_schema"] = SYNTH_SCHEMA_VERSION
    ledger["claims"] = claims_list
    ledger["sources"] = sources_list
    ledger["contradictions"] = contradictions
    ledger["capped_claims"] = capped_claims
    if eff_cand_max:
        ledger["candidate_max_confidence"] = eff_cand_max
    if eff_snapshot is not None:
        ledger["last_checked_snapshot"] = copy.deepcopy(dict(eff_snapshot))

    return ConfidenceCapResult(
        claims_ledger=ledger,
        contradictions=tuple(contradictions),
        capped_claims=tuple(capped_claims),
        dispatches_added=0,
    )


def reapply_confidence_caps_at_finalize(
    claims_ledger: Mapping[str, Any],
    *,
    citation_verdicts: Optional[Any] = None,
    candidate_max_confidence: Optional[Mapping[str, str]] = None,
    last_checked_snapshot: Optional[Mapping[str, Any]] = None,
) -> ConfidenceCapResult:
    """Idempotent finalize hook re-applying R-114a through R-114f with zero dispatches (R-114d)."""
    return enforce_confidence_caps(
        claims_ledger,
        citation_verdicts=citation_verdicts,
        candidate_max_confidence=candidate_max_confidence,
        last_checked_snapshot=last_checked_snapshot,
    )


# ==================================================================================================
# 5. Final research report structure validation (E-03.1, R-115)
# ==================================================================================================


def _parse_markdown_sections(markdown_text: str) -> List[Tuple[int, str, str]]:
    """Return ordered list of (heading_level, heading_title, section_body) skipping code fences."""
    body = _FRONTMATTER_RE.sub("", markdown_text, count=1)
    lines = body.splitlines()
    sections: List[Tuple[int, str, List[str]]] = []
    in_fence = False
    fence_char = ""
    fence_len = 0

    for line in lines:
        fm = _FENCE_RE.match(line)
        if fm:
            marker = fm.group(2)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            elif (
                marker[0] == fence_char
                and len(marker) >= fence_len
                and not fm.group(3).strip()
            ):
                in_fence = False
                fence_char = ""
                fence_len = 0
            if sections:
                sections[-1][2].append(line)
            continue

        if not in_fence:
            hm = _HEADING_RE.match(line)
            if hm:
                level = len(hm.group(1))
                title = hm.group(2).strip()
                sections.append((level, title, []))
                continue

        if sections:
            sections[-1][2].append(line)

    return [(lvl, title, "\n".join(buf).strip()) for lvl, title, buf in sections]


def _extract_l2_section_body(
    markdown_text: str, target_title_lower: str
) -> Optional[str]:
    """Extract full content under an L2 heading up to the next L1/L2 heading."""
    body = _FRONTMATTER_RE.sub("", markdown_text, count=1)
    lines = body.splitlines()
    in_fence = False
    fence_char = ""
    fence_len = 0
    capturing = False
    buf: List[str] = []

    for line in lines:
        fm = _FENCE_RE.match(line)
        if fm:
            marker = fm.group(2)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            elif (
                marker[0] == fence_char
                and len(marker) >= fence_len
                and not fm.group(3).strip()
            ):
                in_fence = False
                fence_char = ""
                fence_len = 0
            if capturing:
                buf.append(line)
            continue

        if not in_fence:
            hm = _HEADING_RE.match(line)
            if hm:
                level = len(hm.group(1))
                title = hm.group(2).strip().lower()
                if level == 2 and title == target_title_lower:
                    capturing = True
                    buf = []
                    continue
                if capturing and level <= 2:
                    break
        if capturing:
            buf.append(line)

    if not capturing:
        return None
    return "\n".join(buf).strip()


def _is_literal_none_body(text: str) -> bool:
    cleaned = text.strip()
    if not cleaned:
        return False
    # Strip optional leading bullet and trailing punctuation
    cleaned = re.sub(r"^[-*+]\s*", "", cleaned).strip()
    cleaned = cleaned.rstrip(".").strip().lower()
    return cleaned == "none"


def _token_present(text: str, token: str) -> bool:
    if not token:
        return False
    escaped = re.escape(token)
    return bool(re.search(rf"(?<![A-Za-z0-9_-]){escaped}(?![A-Za-z0-9_-])", text))


def _classify_r115_section(title: str) -> Optional[str]:
    """Return 'facts', 'inferences', or 'recommendations' strictly when the heading is dedicated."""
    low = title.lower()
    has_facts = bool(re.search(r"\bfacts?\b", low))
    has_inferences = bool(re.search(r"\binferences?\b", low))
    has_recs = bool(re.search(r"\brecommendations?\b", low))
    matched = [
        name
        for name, flag in (
            ("facts", has_facts),
            ("inferences", has_inferences),
            ("recommendations", has_recs),
        )
        if flag
    ]
    if len(matched) == 1:
        return matched[0]
    return None


def validate_research_report_structure(
    report_markdown: str,
    claims_ledger: Optional[Mapping[str, Any]] = None,
    *,
    contradictions: Optional[Sequence[Mapping[str, Any]]] = None,
    capped_claims: Optional[Sequence[Mapping[str, Any]]] = None,
) -> ResearchReportStructureResult:
    """Validate R-115 final research report structure and explicit open-evidence listings."""
    defects: List[ResearchDefect] = []
    sections_found: Dict[str, str] = {}

    if not isinstance(report_markdown, str) or not report_markdown.strip():
        return ResearchReportStructureResult(
            valid=False,
            defects=(
                ResearchDefect(
                    code="empty-report",
                    message="research report markdown must not be empty",
                ),
            ),
            sections_found={},
        )

    parsed_sections = _parse_markdown_sections(report_markdown)
    for level, title, _body in parsed_sections:
        if level in (2, 3):
            cat = _classify_r115_section(title)
            if cat and cat not in sections_found:
                sections_found[cat] = title

    for req_cat in ("facts", "inferences", "recommendations"):
        if req_cat not in sections_found:
            defects.append(
                ResearchDefect(
                    code=f"missing-{req_cat}-section",
                    field="sections",
                    message=(
                        f"research report must contain a separate section dedicated to {req_cat}"
                    ),
                )
            )

    contra_body = _extract_l2_section_body(
        report_markdown, CONTRADICTIONS_HEADING.lower()
    )
    if contra_body is None:
        defects.append(
            ResearchDefect(
                code="missing-contradictions-section",
                field="sections",
                message=f"research report must contain a '## {CONTRADICTIONS_HEADING}' section",
            )
        )
    else:
        sections_found["contradictions"] = CONTRADICTIONS_HEADING

    ledger = claims_ledger if isinstance(claims_ledger, Mapping) else {}
    eff_contradictions: List[Mapping[str, Any]] = (
        list(contradictions)
        if contradictions is not None
        else list(ledger.get("contradictions") or ())
    )
    eff_capped: List[Mapping[str, Any]] = (
        list(capped_claims)
        if capped_claims is not None
        else list(ledger.get("capped_claims") or ())
    )

    # Collect every inaccessible, unsupported, or not-checked source from ledger and claim entries
    unverified_sources: Dict[str, Dict[str, Any]] = {}
    sources_by_id: Dict[str, Mapping[str, Any]] = {}
    for src in ledger.get("sources") or ():
        if isinstance(src, Mapping) and src.get("id"):
            sid = str(src["id"]).strip()
            sources_by_id[sid] = src
            verdict = str(src.get("verdict") or "not-checked").strip().lower()
            if verdict in UNVERIFIED_VERDICTS:
                unverified_sources[sid] = {
                    "id": sid,
                    "locator": str(src.get("locator") or ""),
                    "canonical_locator": str(src.get("canonical_locator") or ""),
                    "verdict": verdict,
                }
    for claim in ledger.get("claims") or ():
        if not isinstance(claim, Mapping):
            continue
        for key in ("supporting_sources", "contradicting_sources"):
            for entry in claim.get(key) or ():
                if not isinstance(entry, Mapping):
                    continue
                sid = str(entry.get("source_id") or entry.get("id") or "").strip()
                verdict = str(entry.get("verdict") or "not-checked").strip().lower()
                if (
                    sid
                    and verdict in UNVERIFIED_VERDICTS
                    and sid not in unverified_sources
                ):
                    src = sources_by_id.get(sid, {})
                    unverified_sources[sid] = {
                        "id": sid,
                        "locator": str(src.get("locator") or ""),
                        "canonical_locator": str(
                            src.get("canonical_locator")
                            or entry.get("canonical_locator")
                            or ""
                        ),
                        "verdict": verdict,
                    }

    missing_contradictions: List[str] = []
    missing_capped: List[str] = []
    missing_sources: List[str] = []

    if contra_body is not None:
        if not contra_body.strip():
            defects.append(
                ResearchDefect(
                    code="empty-contradictions-section",
                    field="contradictions",
                    message=(
                        f"'## {CONTRADICTIONS_HEADING}' must not be blank "
                        f"(use 'none' only when zero contradictions and zero capped claims exist)"
                    ),
                )
            )
        elif _is_literal_none_body(contra_body):
            if eff_contradictions or eff_capped:
                defects.append(
                    ResearchDefect(
                        code="false-none-contradictions",
                        field="contradictions",
                        message=(
                            f"'## {CONTRADICTIONS_HEADING}' states 'none' while "
                            f"{len(eff_contradictions)} contradiction(s) and "
                            f"{len(eff_capped)} R-114e capped claim(s) exist"
                        ),
                    )
                )

        for c_item in eff_contradictions:
            cid = str(c_item.get("claim_id") or c_item.get("id") or "").strip()
            if cid and not _token_present(contra_body, cid):
                missing_contradictions.append(cid)
                defects.append(
                    ResearchDefect(
                        code="missing-contradiction-claim",
                        subject=cid,
                        field="contradictions",
                        message=(
                            f"contradicted claim {cid!r} is not listed under "
                            f"'## {CONTRADICTIONS_HEADING}'"
                        ),
                    )
                )

        for cap_item in eff_capped:
            cid = str(cap_item.get("claim_id") or cap_item.get("id") or "").strip()
            if cid and not _token_present(contra_body, cid):
                missing_capped.append(cid)
                defects.append(
                    ResearchDefect(
                        code="missing-capped-claim",
                        subject=cid,
                        field="capped_claims",
                        message=(
                            f"R-114e capped claim {cid!r} is not listed under "
                            f"'## {CONTRADICTIONS_HEADING}'"
                        ),
                    )
                )

    for sid, sinfo in sorted(unverified_sources.items()):
        loc = sinfo["locator"]
        canon = sinfo["canonical_locator"]
        listed = (
            _token_present(report_markdown, sid)
            or (bool(loc) and loc in report_markdown)
            or (bool(canon) and canon in report_markdown)
        )
        if not listed:
            missing_sources.append(sid)
            defects.append(
                ResearchDefect(
                    code="missing-unverified-source",
                    subject=sid,
                    field="sources",
                    message=(
                        f"{sinfo['verdict']} source {sid!r} ({loc or canon}) is not "
                        f"explicitly listed in the research report"
                    ),
                )
            )

    return ResearchReportStructureResult(
        valid=(len(defects) == 0),
        defects=tuple(defects),
        sections_found=sections_found,
        missing_sources=tuple(missing_sources),
        missing_capped_claims=tuple(missing_capped),
        missing_contradictions=tuple(missing_contradictions),
    )


def format_contradictions_and_open_evidence_section(
    claims_ledger: Mapping[str, Any],
) -> str:
    """Render a compliant '## Contradictions and open evidence' section from a claims ledger."""
    contradictions = list(claims_ledger.get("contradictions") or ())
    capped_claims = list(claims_ledger.get("capped_claims") or ())
    unverified_by_id: Dict[str, Dict[str, Any]] = {}
    sources_by_id: Dict[str, Mapping[str, Any]] = {}
    for src in claims_ledger.get("sources") or ():
        if not isinstance(src, Mapping) or not src.get("id"):
            continue
        sid = str(src["id"]).strip()
        sources_by_id[sid] = src
        verdict = str(src.get("verdict") or "not-checked").strip().lower()
        if verdict in UNVERIFIED_VERDICTS:
            unverified_by_id[sid] = {
                "id": sid,
                "verdict": verdict,
                "locator": str(
                    src.get("locator") or src.get("canonical_locator") or ""
                ),
            }
    for claim in claims_ledger.get("claims") or ():
        if not isinstance(claim, Mapping):
            continue
        for key in ("supporting_sources", "contradicting_sources"):
            for entry in claim.get(key) or ():
                if not isinstance(entry, Mapping):
                    continue
                sid = str(entry.get("source_id") or entry.get("id") or "").strip()
                verdict = str(entry.get("verdict") or "not-checked").strip().lower()
                if (
                    sid
                    and verdict in UNVERIFIED_VERDICTS
                    and sid not in unverified_by_id
                ):
                    src = sources_by_id.get(sid, {})
                    unverified_by_id[sid] = {
                        "id": sid,
                        "verdict": verdict,
                        "locator": str(
                            src.get("locator")
                            or src.get("canonical_locator")
                            or entry.get("canonical_locator")
                            or ""
                        ),
                    }
    unverified: List[Mapping[str, Any]] = list(unverified_by_id.values())

    lines: List[str] = [f"## {CONTRADICTIONS_HEADING}", ""]
    if not contradictions and not capped_claims and not unverified:
        lines.append("none")
        return "\n".join(lines) + "\n"

    if contradictions:
        lines.append("### Contradictions")
        lines.append("")
        for item in contradictions:
            cid = item.get("claim_id", "")
            text = item.get("text", "")
            contra_ids = ", ".join(
                str(s.get("source_id", ""))
                for s in (item.get("contradicting_sources") or ())
            )
            lines.append(
                f"- {cid}: {text} (verified contradicting source(s): {contra_ids})"
            )
        lines.append("")

    if capped_claims:
        lines.append("### Capped claims (R-114e)")
        lines.append("")
        for item in capped_claims:
            cid = item.get("claim_id", "")
            conf = item.get("confidence", "low")
            reasons = ", ".join(str(r) for r in (item.get("reasons") or ()))
            intro = item.get("introduced_by")
            intro_note = f"; introduced-by: {intro}" if intro else ""
            lines.append(f"- {cid}: capped at {conf} ({reasons}{intro_note})")
        lines.append("")

    if unverified:
        lines.append("### Unverified and inaccessible sources")
        lines.append("")
        for src in unverified:
            sid = src.get("id", "")
            verdict = src.get("verdict") or "not-checked"
            locator = src.get("locator", "")
            lines.append(f"- {sid} ({verdict}): {locator}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


# ==================================================================================================
# 6. Question completeness checking (E-03.2, R-117a)
# ==================================================================================================


def _answer_is_inconclusive(answer: Mapping[str, Any]) -> bool:
    status = str(answer.get("status") or "").strip().lower()
    if status == "inconclusive":
        return True
    if answer.get("inconclusive") is True:
        return True
    text = answer.get("text")
    if isinstance(text, str) and text.strip():
        return any(pat.search(text) for pat in _INCONCLUSIVE_TEXT_PATTERNS)
    return False


def _count_verified_sources_for_question(
    qid: str,
    answer: Optional[Mapping[str, Any]],
    claims_ledger: Optional[Mapping[str, Any]],
) -> int:
    verified_ids: Set[str] = set()
    sources_by_id: Dict[str, Mapping[str, Any]] = {}
    claims_by_id: Dict[str, Mapping[str, Any]] = {}

    if isinstance(claims_ledger, Mapping):
        for src in claims_ledger.get("sources") or ():
            if isinstance(src, Mapping) and src.get("id"):
                sources_by_id[str(src["id"]).strip()] = src
        for claim in claims_ledger.get("claims") or ():
            if isinstance(claim, Mapping) and claim.get("id"):
                claims_by_id[str(claim["id"]).strip()] = claim

    def _check_source_id(sid: str) -> None:
        src = sources_by_id.get(sid)
        if (
            src is not None
            and str(src.get("verdict") or "").strip().lower() == "verified"
        ):
            verified_ids.add(sid)

    def _check_claim_obj(claim: Mapping[str, Any]) -> None:
        sup = claim.get("supporting_sources")
        if isinstance(sup, list) and sup:
            for entry in sup:
                if isinstance(entry, Mapping):
                    sid = str(entry.get("source_id") or entry.get("id") or "").strip()
                    verdict = entry.get("verdict")
                    if verdict is None and sid in sources_by_id:
                        verdict = sources_by_id[sid].get("verdict")
                    if sid and str(verdict or "").strip().lower() == "verified":
                        verified_ids.add(sid)
                elif isinstance(entry, str):
                    _check_source_id(entry.strip())
        else:
            for sid in claim.get("sources") or ():
                if isinstance(sid, str):
                    _check_source_id(sid.strip())

    explicit_refs_provided = False
    if isinstance(answer, Mapping):
        has_v = bool(answer.get("verified_source_ids"))
        has_s = bool(answer.get("source_ids"))
        has_c = bool(answer.get("claim_ids"))
        explicit_refs_provided = has_v or has_s or has_c
        for vsid in answer.get("verified_source_ids") or ():
            if isinstance(vsid, str) and vsid.strip():
                clean_vsid = vsid.strip()
                if claims_ledger is not None:
                    _check_source_id(clean_vsid)
                else:
                    verified_ids.add(clean_vsid)
        for sid in answer.get("source_ids") or ():
            if isinstance(sid, str) and sid.strip():
                _check_source_id(sid.strip())
        for cid in answer.get("claim_ids") or ():
            if isinstance(cid, str) and cid.strip() in claims_by_id:
                _check_claim_obj(claims_by_id[cid.strip()])

    # When the answer did not supply explicit source/claim refs, fall back to claims linked to qid
    if not explicit_refs_provided:
        for claim in claims_by_id.values():
            linked: Set[str] = set()
            if isinstance(claim.get("question_id"), str):
                linked.add(claim["question_id"].strip())
            for lk in ("questions", "affects"):
                vals = claim.get(lk)
                if isinstance(vals, list):
                    linked.update(str(v).strip() for v in vals if str(v).strip())
            if qid in linked:
                _check_claim_obj(claim)

    return len(verified_ids)


def check_question_completeness(
    frozen_obligations: Sequence[Any],
    investigated_questions: Union[Mapping[str, Sequence[str]], Collection[str]],
    *,
    answers: Optional[Mapping[str, Mapping[str, Any]]] = None,
    claims_ledger: Optional[Mapping[str, Any]] = None,
) -> QuestionCompletenessResult:
    """Check R-117a completeness against frozen brief questions and surviving participants.

    - Any brief question that zero surviving participants investigated (including dropped
      ``--partition split`` assignments) is flagged unanswered (``limitations_required=True``).
    - An inconclusive answer stating a question cannot be decided is accepted as complete
      strictly when backed by at least one ``verified`` cited supporting source; an
      inconclusive answer with zero ``verified`` sources is rejected.
    """
    ob_ids = [
        _extract_obligation_id(item, idx=idx)
        for idx, item in enumerate(frozen_obligations)
    ]
    if not ob_ids:
        raise SynthResearchError(
            "invalid-obligations",
            "frozen_obligations must be non-empty",
            exit_code=2,
        )

    investigated_set: Set[str] = set()
    if isinstance(investigated_questions, Mapping):
        for qid, participants in investigated_questions.items():
            if any(str(p).strip() for p in participants):
                investigated_set.add(str(qid).strip())
    else:
        for qid in investigated_questions:
            if str(qid).strip():
                investigated_set.add(str(qid).strip())

    answered: List[str] = []
    inconclusive_verified: List[str] = []
    unanswered: List[str] = []
    uninvestigated: List[str] = []
    unsupported_inconclusive: List[str] = []
    defects: List[ResearchDefect] = []

    answers_map = answers or {}

    for qid in ob_ids:
        if qid not in investigated_set:
            uninvestigated.append(qid)
            unanswered.append(qid)
            defects.append(
                ResearchDefect(
                    code="question-uninvestigated",
                    subject=qid,
                    message=(
                        f"brief question {qid} was not investigated by any surviving participant"
                    ),
                )
            )
            continue

        ans = answers_map.get(qid)
        if isinstance(ans, Mapping):
            ans_status = str(ans.get("status") or "").strip().lower()
            if ans_status == "unanswered":
                unanswered.append(qid)
                defects.append(
                    ResearchDefect(
                        code="question-unanswered",
                        subject=qid,
                        message=f"brief question {qid} is marked unanswered",
                    )
                )
                continue
            if _answer_is_inconclusive(ans):
                v_count = _count_verified_sources_for_question(qid, ans, claims_ledger)
                if v_count >= 1:
                    inconclusive_verified.append(qid)
                    answered.append(qid)
                else:
                    unsupported_inconclusive.append(qid)
                    unanswered.append(qid)
                    defects.append(
                        ResearchDefect(
                            code="unsupported-inconclusive-answer",
                            subject=qid,
                            message=(
                                f"inconclusive answer for brief question {qid} has zero "
                                f"verified cited supporting sources (R-117a)"
                            ),
                        )
                    )
                continue

        answered.append(qid)

    complete = len(unanswered) == 0 and len(unsupported_inconclusive) == 0
    return QuestionCompletenessResult(
        complete=complete,
        limitations_required=(not complete),
        answered_questions=tuple(answered),
        inconclusive_verified_questions=tuple(inconclusive_verified),
        unanswered_questions=tuple(unanswered),
        uninvestigated_questions=tuple(uninvestigated),
        unsupported_inconclusive_questions=tuple(unsupported_inconclusive),
        defects=tuple(defects),
    )


def check_research_working_deterministic(
    report_markdown: str,
    claims_ledger: Mapping[str, Any],
    *,
    frozen_obligations: Optional[Sequence[Any]] = None,
    investigated_questions: Optional[
        Union[Mapping[str, Sequence[str]], Collection[str]]
    ] = None,
    answers: Optional[Mapping[str, Mapping[str, Any]]] = None,
    citation_verdicts: Optional[Any] = None,
    candidate_max_confidence: Optional[Mapping[str, str]] = None,
    last_checked_snapshot: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Combined deterministic check helper (R-34 (c), R-114d..f, R-115, R-117a) for engine/finalize."""
    cap_res = reapply_confidence_caps_at_finalize(
        claims_ledger,
        citation_verdicts=citation_verdicts,
        candidate_max_confidence=candidate_max_confidence,
        last_checked_snapshot=last_checked_snapshot,
    )
    struct_res = validate_research_report_structure(
        report_markdown,
        cap_res.claims_ledger,
    )
    completeness_res: Optional[QuestionCompletenessResult] = None
    if frozen_obligations is not None and investigated_questions is not None:
        completeness_res = check_question_completeness(
            frozen_obligations,
            investigated_questions,
            answers=answers,
            claims_ledger=cap_res.claims_ledger,
        )
    all_defects: List[Dict[str, Any]] = [d.to_dict() for d in struct_res.defects]
    if completeness_res is not None:
        all_defects.extend(d.to_dict() for d in completeness_res.defects)

    return {
        "valid": struct_res.valid
        and (completeness_res.complete if completeness_res is not None else True),
        "cap_result": cap_res,
        "structure_result": struct_res,
        "completeness_result": completeness_res,
        "defects": all_defects,
    }


# ==================================================================================================
# 7. Research findings working-document staging (E-03.3, R-74, R-97, R-118)
# ==================================================================================================


def stage_research_findings(
    repo_root: Path,
    run_dir: Path,
    *,
    set_id: str,
    slug: str,
    summary: str,
    body: str,
    companion_dir: Path,
    stage: str,
    participant_count: int,
    has_incumbent: bool = False,
    participant: Optional[str] = None,
    ace: Optional[str] = None,
    model: Optional[str] = None,
    identity_class: Optional[str] = None,
    isolation: Optional[str] = None,
    assurance: Optional[str] = None,
    topic: Optional[Sequence[str]] = None,
    date_str: Optional[str] = None,
    order: Optional[int] = None,
    actor_model: Optional[str] = None,
    actor_variant: Optional[str] = None,
    allow_leaks: bool = False,
    run_id: Optional[str] = None,
) -> _synth_state.PublishedRecord:
    """Create the live research ``findings`` working document via synth_state.publish_research_record.

    - ``stage == 'synthesize'`` (``N >= 2`` or ``N == 1`` with incumbent): multi-contributor
      ``model='reconciliation'``, ``ace=None`` (``.reconciliation.findings.md``).
    - ``stage == 'generate'`` (``N == 1`` without incumbent) or ``stage == 'single-survivor'``
      (``R-61`` sole-survivor fallback before ``synth-refine``): single-author Decision D177
      facets (known ACE + model, model-only, or unattributed; never ``.reconciliation.``).
    - Keeps the tracked ``.findings.md`` front-matter-only at status ``active`` while staging
      the live body atomically in ``<C>/working.md`` and ``r00`` in ``<C>/revisions/``.
    """
    if stage not in FINDINGS_STAGE_KINDS:
        raise SynthResearchError(
            "invalid-stage",
            f"findings creation stage must be one of {sorted(FINDINGS_STAGE_KINDS)}, got {stage!r}",
            exit_code=2,
            detail={"stage": stage},
        )
    if participant_count < 1:
        raise SynthResearchError(
            "invalid-participants",
            f"participant_count must be >= 1, got {participant_count!r}",
            exit_code=2,
            detail={"participant_count": participant_count},
        )

    eff_ace: Optional[str]
    eff_model: Optional[str]
    multi_contributor: bool

    if stage == "synthesize":
        if participant_count < 2 and not has_incumbent:
            raise SynthResearchError(
                "invalid-stage",
                "synthesize findings creation requires N >= 2 or an incumbent",
                exit_code=2,
                detail={
                    "stage": stage,
                    "participant_count": participant_count,
                    "has_incumbent": has_incumbent,
                },
            )
        if ace is not None:
            raise SynthResearchError(
                "invalid-facet",
                f"multi-contributor findings record must not carry an ACE facet (got {ace!r})",
                exit_code=2,
                detail={"ace": ace},
            )
        if model is not None and model != "reconciliation":
            raise SynthResearchError(
                "invalid-facet",
                f"multi-contributor findings record must use model='reconciliation' (got {model!r})",
                exit_code=2,
                detail={"model": model},
            )
        multi_contributor = True
        eff_ace = None
        eff_model = "reconciliation"
    else:
        if stage == "generate" and (participant_count != 1 or has_incumbent):
            raise SynthResearchError(
                "invalid-stage",
                "generate findings creation applies only when N == 1 without an incumbent",
                exit_code=2,
                detail={
                    "stage": stage,
                    "participant_count": participant_count,
                    "has_incumbent": has_incumbent,
                },
            )
        if model == "reconciliation":
            raise SynthResearchError(
                "invalid-facet",
                "single-author findings record must never use '.reconciliation.'",
                exit_code=2,
                detail={"stage": stage, "model": model},
            )
        if ace is not None:
            if ace not in _artifact_naming.ACES:
                raise SynthResearchError(
                    "invalid-facet",
                    f"ACE {ace!r} is not in closed list {list(_artifact_naming.ACES)}",
                    exit_code=2,
                    detail={"ace": ace},
                )
            if not model:
                raise SynthResearchError(
                    "invalid-facet",
                    "ACE facet requires a model token (D177)",
                    exit_code=2,
                    detail={"ace": ace},
                )
        multi_contributor = False
        eff_ace = ace
        eff_model = model

    return _synth_state.publish_research_record(
        repo_root,
        run_dir,
        set_id=set_id,
        kind="findings",
        slug=slug,
        summary=summary,
        body=body,
        run_role="final",
        run_kind="research",
        participant=participant,
        ace=eff_ace,
        model=eff_model,
        multi_contributor=multi_contributor,
        identity_class=identity_class,
        isolation=isolation,
        assurance=assurance,
        topic=topic,
        date_str=date_str,
        order=order,
        companion_dir=companion_dir,
        target_status="active",
        actor_model=actor_model,
        actor_variant=actor_variant,
        allow_leaks=allow_leaks,
        run_id=run_id,
    )


def update_research_findings_revision(
    repo_root: Path,
    run_dir: Path,
    *,
    id6: str,
    new_body: str,
    companion_dir: Path,
    actor: Optional[Mapping[str, Any]] = None,
    allow_leaks: bool = False,
    run_id: Optional[str] = None,
) -> _synth_state.RevisionRecord:
    """Update a staged research findings record in <C>/working.md and <C>/revisions/ (R-97)."""
    return _synth_state.update_revision(
        repo_root,
        run_dir,
        id6=id6,
        new_body=new_body,
        companion_dir=companion_dir,
        actor=actor,
        allow_leaks=allow_leaks,
        run_id=run_id,
    )
