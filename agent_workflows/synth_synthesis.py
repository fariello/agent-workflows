"""Blind-labeled synthesis, deterministic provenance checks, conflicts, and verify dispatch.

Implements specification ``37jip-mej96`` synthesis, blind labeling, matrix provenance,
same-model corroboration, conflict extraction, and ``thorough``-mode verification
requirements (``R-15``, ``R-29``, ``R-29a``, ``R-40``, ``R-41``, ``R-42``, ``R-43``,
``R-46``, ``R-48``).

Reuses existing ``agent_workflows`` seams exclusively:
- ``production_checks.parse_spec_requirement_ids`` for candidate spec requirement parsing;
- ``synth_dispatch.format_independence_label`` for ``R-29a`` isolation-qualified labels;
- ``synth_dispatch.run_dispatch`` with ``post_outcome_validator`` so ``provenance-invalid``
  failures consume a retry rather than an iteration;
- ``synth_loops`` for context-overflow checks, deterministic checks, findings ledger,
  cap warning formatting, and ``synth-refine`` reopening;
- ``synth_state`` for atomic persistence, owner-verb matrix/assessment publication
  (``<C>/matrix.md`` staging), and event logging;
- ``synth_templates`` for ``synthesize-spec``, ``synthesize-research``, and ``verify``
  prompt rendering and validation.
"""

from __future__ import annotations

import concurrent.futures
import contextlib
import copy
import hashlib
import json
import random
import re
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import (
    Any,
    Callable,
    Dict,
    List,
    Mapping,
    Optional,
    Sequence,
    Set,
    Tuple,
    Union,
)

from agent_workflows import artifact_naming as _artifact_naming
from agent_workflows import production_checks as _production_checks
from agent_workflows import synth_budget as _synth_budget
from agent_workflows import synth_config as _synth_config
from agent_workflows import synth_dispatch as _synth_dispatch
from agent_workflows import synth_loops as _synth_loops
from agent_workflows import synth_outcome as _synth_outcome
from agent_workflows import synth_state as _synth_state
from agent_workflows import synth_templates as _synth_templates

# ==================================================================================================
# Constants and closed vocabularies
# ==================================================================================================

MATRIX_RELATIONS: frozenset[str] = frozenset(
    {"same", "compatible", "conflict", "unique"}
)
MATRIX_DISPOSITIONS: frozenset[str] = frozenset(
    {"adopted", "adapted", "deduplicated", "rejected", "unresolved"}
)
MATRIX_ORIGINS: frozenset[str] = frozenset({"candidate", "incumbent", "new"})
POST_SELECTION_MATRIX_ORIGINS: frozenset[str] = MATRIX_ORIGINS | frozenset(
    {"alternative-synthesis"}
)

MAX_QUOTE_CHARS = 200
BLIND_LABEL_MAP_FILENAME = "blind-label-map.json"
SELECTOR_LABEL_MAP_FILENAME = "selector-label-map.json"

_MATRIX_ID_RE = re.compile(r"^M-[1-9][0-9]*$")
_CONFLICT_ID_RE = re.compile(r"^X-[1-9][0-9]*$")
_FENCE_RE = re.compile(r"^([ ]{0,3})(`{3,}|~{3,})(.*)$")
_ANY_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*$")
_L2_HEADING_RE = re.compile(r"^##\s+(.+?)\s*#*$")
_FRONTMATTER_RE = re.compile(r"\A---\r?\n.*?\r?\n---(?:\r?\n|\Z)", re.DOTALL)
_AW_MANAGED_RE = re.compile(
    r"^\s*<!--\s*aw-managed:[^>]*-->\s*(?:\r?\n)?", re.MULTILINE
)
_EXPLICIT_ANCHOR_RE = re.compile(
    r"(?:\{#([A-Za-z0-9._-]+)\}|<a\s+[^>]*\bid=[\"']([A-Za-z0-9._-]+)[\"'][^>]*>)",
    re.IGNORECASE,
)
_REF_PARSE_RE = re.compile(
    r"^(?P<src>(?:incumbent(?::[A-Za-z0-9-]+)?)|[A-Za-z0-9-]+)"
    r"(?:@r(?P<rev>\d+))?"
    r"(?:#(?P<anchor>[^\s]+))?$"
)
_CONSENSUS_CLAIM_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"\bmulti-model\s+consensus\b", re.IGNORECASE),
    re.compile(
        r"\bconsensus\s+(?:across|among|between)\s+(?:all\s+)?(?:models|candidates|participants)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:all|multiple)\s+(?:models|candidates)\s+(?:agreed|converged|concurred)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bindependent(?:ly)?\s+(?:corroborat|agree|confirm)\w*\s+(?:across|by)\s+(?:multiple\s+)?(?:models|candidates)\b",
        re.IGNORECASE,
    ),
)
_SAME_MODEL_CORROBORATION_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"\bindependent\s+corroboration\b", re.IGNORECASE),
    re.compile(r"\bindependently\s+corroborat\w*\b", re.IGNORECASE),
    re.compile(
        r"\bindependent\s+(?:agreement|confirmation|consensus)\b", re.IGNORECASE
    ),
    re.compile(
        r"\bindependently\s+(?:agreed|confirmed|concurred|converged)\b", re.IGNORECASE
    ),
    re.compile(
        r"\bindependent\s+(?:models|candidates|sources)\s+(?:agree|confirm|corroborat)\w*\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bagree\s+independently\b", re.IGNORECASE),
)
_REVIEWER_LINE_RE = re.compile(
    r"^(\s*(?:[-*]\s*)?(?:reviewer|reviewed\s+by)\s*:\s*).*$",
    re.IGNORECASE | re.MULTILINE,
)
_IDENTITY_HEADER_LINE_RE = re.compile(
    r"^\s*(?:[-*]\s*)?(?:participant|author|ace|model|model[_\s-]?token|model[_\s-]?id|"
    r"identity[_\s-]?class|isolation|profile|runner)\s*:\s*.*$",
    re.IGNORECASE | re.MULTILINE,
)
_ASSESSMENT_TITLE_BY_RE = re.compile(
    r"^(#\s+Assessment\s+of\s+)([^\n]+?)\s+by\s+([^\n]+)$",
    re.IGNORECASE | re.MULTILINE,
)


# ==================================================================================================
# Error class
# ==================================================================================================


class SynthSynthesisError(_synth_config.SynthConfigError):
    """Fail-closed refusal for synthesis provenance, blind-packet leak, or verify errors."""


# ==================================================================================================
# Data records
# ==================================================================================================


@dataclass(frozen=True)
class SourceAssessment:
    """One assessment body attached to a synthesis candidate."""

    body: str
    reviewer_label: Optional[str] = None
    reviewer_ace: Optional[str] = None
    reviewer_model_token: Optional[str] = None
    reviewer_model_id: Optional[str] = None
    reviewer_identity_class: Optional[str] = None
    filename: Optional[str] = None


@dataclass(frozen=True)
class SynthesisSource:
    """One candidate or incumbent source entering synthesis or verify."""

    doc_id6: str
    source_kind: str  # "candidate" | "incumbent"
    revision: int
    body: str
    rev0_sha256: str
    participant_label: Optional[str] = None
    ace: Optional[str] = None
    model_token: Optional[str] = None
    model_id: Optional[str] = None
    identity_class: str = "unobservable"
    isolation: str = _synth_dispatch.ISOLATION_ENFORCED
    independence: str = "independent"
    filename: Optional[str] = None
    assessments: Tuple[SourceAssessment, ...] = ()

    @property
    def is_incumbent(self) -> bool:
        return self.source_kind == "incumbent"


@dataclass(frozen=True)
class BlindLabelMap:
    """Run-seeded mapping between blind labels (A, B, ..., incumbent) and real sources."""

    run_id: str
    seed: str
    ordered_labels: Tuple[str, ...]
    label_to_source: Mapping[str, SynthesisSource]
    doc_id_to_label: Mapping[str, str]
    rev0_digests: Mapping[str, str]

    def to_private_json(self) -> Dict[str, Any]:
        """Serialize private label map for <run_dir>/blind-label-map.json only (never <C>)."""
        entries: Dict[str, Dict[str, Any]] = {}
        for label in self.ordered_labels:
            src = self.label_to_source[label]
            entries[label] = {
                "doc_id6": src.doc_id6,
                "source_kind": src.source_kind,
                "revision": src.revision,
                "rev0_sha256": src.rev0_sha256,
                "participant": src.participant_label,
                "ace": src.ace,
                "model_token": src.model_token,
                "model_id": src.model_id,
                "identity_class": src.identity_class,
                "isolation": src.isolation,
                "independence": src.independence,
            }
        return {
            "synth_schema": _synth_state.SYNTH_SCHEMA_VERSION,
            "run_id": self.run_id,
            "seed": self.seed,
            "ordered_labels": list(self.ordered_labels),
            "entries": entries,
        }

    def resolve_source(self, token: str) -> Optional[SynthesisSource]:
        """Resolve either a blind label ('A', 'incumbent'), 'incumbent:<id6>', or real doc_id6."""
        tok = token.strip()
        if tok in self.label_to_source:
            return self.label_to_source[tok]
        if tok.startswith("incumbent:"):
            if "incumbent" in self.label_to_source:
                inc = self.label_to_source["incumbent"]
                rest = tok.split(":", 1)[1].strip()
                if not rest or rest == inc.doc_id6:
                    return inc
        if tok in self.doc_id_to_label:
            return self.label_to_source[self.doc_id_to_label[tok]]
        return None


@dataclass(frozen=True)
class BlindPacket:
    """Verified leak-free blind input directory staged for synthesis or verify."""

    directory: Path
    files: Mapping[str, str]  # relative filename -> text content
    candidates_text: str
    assessments_text: str
    incumbent_text: str
    manifest: Dict[str, Any]


@dataclass(frozen=True)
class ProvenanceDefect:
    """One deterministic provenance defect aggregated into provenance-invalid."""

    code: str
    message: str
    row_id: Optional[str] = None
    source: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "row_id": self.row_id,
            "source": self.source,
        }


@dataclass(frozen=True)
class ProvenanceCheckResult:
    """Result of deterministic synthesis provenance and conflict validation."""

    valid: bool
    defects: Tuple[ProvenanceDefect, ...]
    same_model_warnings: Tuple[Dict[str, Any], ...] = ()
    all_conflicts: Tuple[Dict[str, Any], ...] = ()
    maintainer_conflicts: Tuple[Dict[str, Any], ...] = ()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "valid": self.valid,
            "defects": [d.to_dict() for d in self.defects],
            "same_model_warnings": [copy.deepcopy(w) for w in self.same_model_warnings],
            "all_conflicts": [copy.deepcopy(c) for c in self.all_conflicts],
            "maintainer_conflicts": [
                copy.deepcopy(c) for c in self.maintainer_conflicts
            ],
        }


@dataclass(frozen=True)
class SynthesisResult:
    """Result of the synthesis stage (or skip when sources < 2)."""

    skipped: bool
    merged_body: str
    coverage: Optional[Dict[str, Any]]
    matrix: Tuple[Dict[str, Any], ...]
    restored_matrix: Tuple[Dict[str, Any], ...]
    conflicts: Tuple[Dict[str, Any], ...]
    maintainer_conflicts: Tuple[Dict[str, Any], ...]
    model_diversity: str
    distinct_models: int
    total_candidates: int
    label_map: Optional[BlindLabelMap] = None
    matrix_record: Optional[_synth_state.PublishedRecord] = None
    matrix_body: Optional[str] = None
    blind_packet_dir: Optional[Path] = None
    dispatch_id: Optional[str] = None
    dispatch_attempts: int = 0
    same_model_warnings: Tuple[Dict[str, Any], ...] = ()
    consensus_warnings: Tuple[str, ...] = ()
    run_state: Optional[str] = None
    waiting_reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "skipped": self.skipped,
            "matrix_id6": self.matrix_record.id6 if self.matrix_record else None,
            "model_diversity": self.model_diversity,
            "distinct_models": self.distinct_models,
            "total_candidates": self.total_candidates,
            "dispatch_id": self.dispatch_id,
            "dispatch_attempts": self.dispatch_attempts,
            "conflict_count": len(self.conflicts),
            "maintainer_conflict_count": len(self.maintainer_conflicts),
            "same_model_warnings": [copy.deepcopy(w) for w in self.same_model_warnings],
            "consensus_warnings": list(self.consensus_warnings),
            "run_state": self.run_state,
            "waiting_reason": self.waiting_reason,
        }


@dataclass(frozen=True)
class VerifyResult:
    """Result of the thorough-mode verify dispatch (R-48)."""

    ran: bool
    already_ran: bool
    dispatch_id: Optional[str]
    assessment_id6: Optional[str]
    appended_to_synth_assessment: bool
    findings: Tuple[Dict[str, Any], ...]
    open_material_findings: Tuple[Dict[str, Any], ...]
    citation_verdicts: Optional[Dict[str, str]]
    blind_packet_dir: Optional[Path]
    reopen_synth_refine: bool
    final_loop_outcome: str
    promoted_from_capped_unverified: bool = False
    warning_block: Optional[str] = None
    next: Tuple[str, ...] = ()
    run_state: Optional[str] = None
    stop_reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "ran": self.ran,
            "already_ran": self.already_ran,
            "dispatch_id": self.dispatch_id,
            "assessment_id6": self.assessment_id6,
            "appended_to_synth_assessment": self.appended_to_synth_assessment,
            "findings_count": len(self.findings),
            "open_material": len(self.open_material_findings),
            "reopen_synth_refine": self.reopen_synth_refine,
            "final_loop_outcome": self.final_loop_outcome,
            "promoted_from_capped_unverified": self.promoted_from_capped_unverified,
            "next": list(self.next),
            "run_state": self.run_state,
            "stop_reason": self.stop_reason,
        }
        if self.warning_block is not None:
            out["warning_block"] = self.warning_block
        return out


@dataclass(frozen=True)
class AlternativeSynthesis:
    """One validated independent synthesis produced by a named synthesizer participant."""

    id6: str
    participant: str
    dispatch_id: Optional[str]
    merged_body: str
    coverage: Optional[Dict[str, Any]]
    matrix: Tuple[Dict[str, Any], ...]
    restored_matrix: Tuple[Dict[str, Any], ...]
    conflicts: Tuple[Dict[str, Any], ...]
    maintainer_conflicts: Tuple[Dict[str, Any], ...]
    same_model_warnings: Tuple[Dict[str, Any], ...]
    model_diversity: str
    distinct_models: int
    total_candidates: int
    ace: Optional[str] = None
    model_token: Optional[str] = None
    model_id: Optional[str] = None
    identity_class: str = "unobservable"
    isolation: str = _synth_dispatch.ISOLATION_ENFORCED
    record: Optional[_synth_state.PublishedRecord] = None
    matrix_json_path: Optional[Path] = None
    matrix_md_path: Optional[Path] = None
    filename: Optional[str] = None
    dispatch_attempts: int = 0

    def to_metadata_dict(self) -> Dict[str, Any]:
        """Serialize durable run metadata for run.json and provenance rendering."""
        return {
            "id6": self.id6,
            "participant": self.participant,
            "dispatch_id": self.dispatch_id,
            "ace": self.ace,
            "model_token": self.model_token,
            "model_id": self.model_id,
            "identity_class": self.identity_class,
            "isolation": self.isolation,
            "filename": self.filename,
            "model_diversity": self.model_diversity,
            "distinct_models": self.distinct_models,
            "total_candidates": self.total_candidates,
            "conflict_count": len(self.conflicts),
            "maintainer_conflict_count": len(self.maintainer_conflicts),
            "rejected": False,
            "failed": False,
        }

    def to_archive_matrix_dict(self) -> Dict[str, Any]:
        """Serialize full draft matrix state for <C>/alternatives/<alt-id6>-matrix.json."""
        return {
            "synth_schema": _synth_state.SYNTH_SCHEMA_VERSION,
            "id6": self.id6,
            "participant": self.participant,
            "dispatch_id": self.dispatch_id,
            "ace": self.ace,
            "model_token": self.model_token,
            "model_id": self.model_id,
            "identity_class": self.identity_class,
            "isolation": self.isolation,
            "filename": self.filename,
            "restored_matrix": [copy.deepcopy(r) for r in self.restored_matrix],
            "coverage": copy.deepcopy(self.coverage)
            if self.coverage is not None
            else None,
            "conflicts": [copy.deepcopy(c) for c in self.conflicts],
            "maintainer_conflicts": [
                copy.deepcopy(c) for c in self.maintainer_conflicts
            ],
            "same_model_warnings": [copy.deepcopy(w) for w in self.same_model_warnings],
            "model_diversity": self.model_diversity,
            "distinct_models": self.distinct_models,
            "total_candidates": self.total_candidates,
        }


@dataclass(frozen=True)
class SelectionDecision:
    """Selection outcome choosing one alternative synthesis (or escalating to maintainer)."""

    selected_id6: Optional[str]
    selected_participant: Optional[str]
    selected_blind_label: Optional[str]
    rationale: str
    mode: str  # "selector" | "maintainer" | "sole-survivor"
    needs: Optional[str] = None
    recommendation_blind_label: Optional[str] = None
    recommendation_id6: Optional[str] = None
    unselected_notes: Tuple[Dict[str, Any], ...] = ()
    selector_label: Optional[str] = None
    selector_ace: Optional[str] = None
    selector_model_token: Optional[str] = None
    selector_identity_class: Optional[str] = None
    selector_isolation: Optional[str] = None
    assessment_record: Optional[_synth_state.PublishedRecord] = None
    assessment_id6: Optional[str] = None
    dispatch_id: Optional[str] = None
    dispatch_attempts: int = 0
    selector_label_map_path: Optional[Path] = None
    blind_packet_dir: Optional[Path] = None

    def to_dict(self) -> Dict[str, Any]:
        eff_assessment_id6 = (
            self.assessment_record.id6
            if self.assessment_record is not None
            else self.assessment_id6
        )
        return {
            "selected_id6": self.selected_id6,
            "selected_participant": self.selected_participant,
            "selected_blind_label": self.selected_blind_label,
            "rationale": self.rationale,
            "mode": self.mode,
            "needs": self.needs,
            "recommendation": self.recommendation_blind_label,
            "recommendation_blind_label": self.recommendation_blind_label,
            "recommendation_id6": self.recommendation_id6,
            "unselected_notes": [copy.deepcopy(n) for n in self.unselected_notes],
            "selector_label": self.selector_label,
            "selector_ace": self.selector_ace,
            "selector_model_token": self.selector_model_token,
            "selector_identity_class": self.selector_identity_class,
            "selector_isolation": self.selector_isolation,
            "assessment_id6": eff_assessment_id6,
            "dispatch_id": self.dispatch_id,
            "dispatch_attempts": self.dispatch_attempts,
        }


@dataclass(frozen=True)
class MultiSynthesisResult:
    """Result of executing independent alternative syntheses across named synthesizers."""

    alternatives: Tuple[AlternativeSynthesis, ...]
    failed_synthesizers: Mapping[str, Dict[str, Any]]
    label_map: BlindLabelMap
    blind_packet_dir: Path
    model_diversity: str
    distinct_models: int
    total_candidates: int
    selection: Optional[SelectionDecision] = None
    interrupted: bool = False
    capped: bool = False
    waiting_reason: Optional[str] = None
    run_state: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "alternatives": [a.to_metadata_dict() for a in self.alternatives],
            "failed_synthesizers": {
                k: copy.deepcopy(v) for k, v in self.failed_synthesizers.items()
            },
            "model_diversity": self.model_diversity,
            "distinct_models": self.distinct_models,
            "total_candidates": self.total_candidates,
            "selection": self.selection.to_dict()
            if self.selection is not None
            else None,
            "interrupted": self.interrupted,
            "capped": self.capped,
            "waiting_reason": self.waiting_reason,
            "run_state": self.run_state,
        }


# ==================================================================================================
# 1. Source selection, model diversity, consensus & same-model corroboration (R-15, R-40)
# ==================================================================================================


def should_run_synthesis(sources: Sequence[SynthesisSource]) -> bool:
    """Return True iff two or more sources (including any hidden incumbent) exist (R-40)."""
    return len(sources) >= 2


def compute_model_diversity(sources: Sequence[SynthesisSource]) -> Tuple[int, int, str]:
    """Compute (distinct_model_ids, total_candidates, 'X of Y') over candidate sources (R-15)."""
    candidates = [s for s in sources if not s.is_incumbent]
    total = len(candidates)
    distinct_ids: Set[str] = set()
    for src in candidates:
        mid = (src.model_id or "").strip().lower()
        if mid and src.identity_class != "unknown":
            distinct_ids.add(mid)
    distinct = len(distinct_ids)
    return distinct, total, f"{distinct} of {total}"


def check_no_consensus_claim(document_text: str) -> List[str]:
    """Flag any phrase claiming multi-model consensus when synthesis was skipped (R-40)."""
    hits: List[str] = []
    for pat in _CONSENSUS_CLAIM_PATTERNS:
        for m in pat.finditer(document_text):
            hits.append(m.group(0))
    return hits


def check_same_model_corroboration(
    *,
    distinct_models: int,
    total_candidates: int,
    matrix: Sequence[Mapping[str, Any]],
    merged_text: str,
) -> List[Dict[str, Any]]:
    """Detect R-15 same-model-corroboration claims when model-diversity < total_candidates."""
    if total_candidates < 2 or distinct_models >= total_candidates:
        return []

    findings: List[Dict[str, Any]] = []
    for row in matrix:
        if not isinstance(row, Mapping):
            continue
        rid = str(row.get("id") or "matrix")
        rationale = str(row.get("rationale") or "")
        for pat in _SAME_MODEL_CORROBORATION_PATTERNS:
            m = pat.search(rationale)
            if m:
                findings.append(
                    {
                        "code": "same-model-corroboration",
                        "location": f"matrix:{rid}.rationale",
                        "match": m.group(0),
                        "message": (
                            f"matrix row {rid} claims {m.group(0)!r} despite "
                            f"model-diversity {distinct_models} of {total_candidates} (R-15)"
                        ),
                    }
                )
                break

    for pat in _SAME_MODEL_CORROBORATION_PATTERNS:
        for m in pat.finditer(merged_text):
            findings.append(
                {
                    "code": "same-model-corroboration",
                    "location": "merged-document",
                    "match": m.group(0),
                    "message": (
                        f"merged document claims {m.group(0)!r} despite "
                        f"model-diversity {distinct_models} of {total_candidates} (R-15)"
                    ),
                }
            )
            break

    return findings


# ==================================================================================================
# 2. Blind labeling, stripping, and zero-leak input-directory builder (R-29, R-41, R-48)
# ==================================================================================================


def _blind_letter_for_index(idx: int) -> str:
    """Return A..Z (then AA..AZ) for 0-based index."""
    if idx < 26:
        return chr(ord("A") + idx)
    q, r = divmod(idx, 26)
    return chr(ord("A") + q - 1) + chr(ord("A") + r)


def assign_blind_labels(
    sources: Sequence[SynthesisSource],
    *,
    run_id: str,
) -> BlindLabelMap:
    """Assign run-seeded deterministic random blind labels A, B, C, ... (incumbent stays 'incumbent')."""
    candidates = [s for s in sources if not s.is_incumbent]
    incumbents = [s for s in sources if s.is_incumbent]
    if len(incumbents) > 1:
        raise SynthSynthesisError(
            "invalid-sources",
            "at most one incumbent source may enter synthesis",
            exit_code=2,
        )

    seed = hashlib.sha256(f"aw-synth-blind:{run_id}".encode("utf-8")).hexdigest()
    rng = random.Random(seed)
    shuffled = list(candidates)
    rng.shuffle(shuffled)

    ordered_labels: List[str] = []
    label_to_source: Dict[str, SynthesisSource] = {}
    doc_id_to_label: Dict[str, str] = {}
    rev0_digests: Dict[str, str] = {}

    for idx, src in enumerate(shuffled):
        lbl = _blind_letter_for_index(idx)
        ordered_labels.append(lbl)
        label_to_source[lbl] = src
        doc_id_to_label[src.doc_id6] = lbl
        rev0_digests[lbl] = src.rev0_sha256

    if incumbents:
        inc = incumbents[0]
        ordered_labels.append("incumbent")
        label_to_source["incumbent"] = inc
        doc_id_to_label[inc.doc_id6] = "incumbent"
        rev0_digests["incumbent"] = inc.rev0_sha256

    return BlindLabelMap(
        run_id=run_id,
        seed=seed,
        ordered_labels=tuple(ordered_labels),
        label_to_source=label_to_source,
        doc_id_to_label=doc_id_to_label,
        rev0_digests=rev0_digests,
    )


def strip_yaml_frontmatter(text: str) -> str:
    """Strip leading YAML front matter and aw-managed HTML comments from a Markdown body."""
    cleaned = _FRONTMATTER_RE.sub("", text)
    cleaned = _AW_MANAGED_RE.sub("", cleaned)
    return cleaned.lstrip("\n")


def _collect_sensitive_tokens(
    sources: Sequence[SynthesisSource],
    participants: Sequence[_synth_loops.ParticipantHandle] = (),
) -> Tuple[List[str], List[str], List[str]]:
    """Collect (literal_filenames, word_boundary_tokens, single_char_labels) to scrub/verify."""
    filenames: Set[str] = set()
    tokens: Set[str] = set()
    single_char_labels: Set[str] = set()

    # Closed ACE names and aliases are always sensitive inside blind packets
    for ace_name in _artifact_naming.ACES:
        tokens.add(ace_name)
    tokens.add("antigravity")

    def _add_label(lbl: Optional[str]) -> None:
        if not lbl:
            return
        clean = lbl.strip()
        if not clean:
            return
        if len(clean) == 1:
            single_char_labels.add(clean)
        else:
            tokens.add(clean)

    def _add_model_id(mid: Optional[str]) -> None:
        if not mid:
            return
        clean = mid.strip()
        if not clean:
            return
        tokens.add(clean)
        if "/" in clean:
            _prov, seg = clean.split("/", 1)
            if len(seg) >= 3:
                tokens.add(seg)

    for src in sources:
        if src.filename:
            filenames.add(src.filename.strip())
            filenames.add(Path(src.filename.strip()).name)
        _add_label(src.participant_label)
        if src.ace:
            tokens.add(src.ace.strip())
        if src.model_token:
            tokens.add(src.model_token.strip())
        _add_model_id(src.model_id)
        for ass in src.assessments:
            if ass.filename:
                filenames.add(ass.filename.strip())
                filenames.add(Path(ass.filename.strip()).name)
            _add_label(ass.reviewer_label)
            if ass.reviewer_ace:
                tokens.add(ass.reviewer_ace.strip())
            if ass.reviewer_model_token:
                tokens.add(ass.reviewer_model_token.strip())
            _add_model_id(ass.reviewer_model_id)

    for p in participants:
        _add_label(p.label)
        tokens.add(p.effective_ace)
        if p.model_token:
            tokens.add(p.model_token.strip())
        _add_model_id(p.model_id)
        if p.profile and len(p.profile.strip()) >= 3:
            tokens.add(p.profile.strip())

    # Sort longest-first so compound strings (e.g. provider/model) scrub before substrings
    sorted_files = sorted((f for f in filenames if f), key=len, reverse=True)
    sorted_tokens = sorted((t for t in tokens if len(t) >= 2), key=len, reverse=True)
    sorted_singles = sorted(single_char_labels)
    return sorted_files, sorted_tokens, sorted_singles


def scrub_blind_body(
    raw_text: str,
    *,
    sources: Sequence[SynthesisSource],
    participants: Sequence[_synth_loops.ParticipantHandle] = (),
    assessment_for_label: Optional[str] = None,
    doc_id6_replacements: Optional[Mapping[str, str]] = None,
) -> str:
    """Strip front matter, filenames, and all participant/ACE/model/identity tokens (R-41)."""
    text = strip_yaml_frontmatter(raw_text)

    if assessment_for_label is not None:
        text = _ASSESSMENT_TITLE_BY_RE.sub(
            rf"\1candidate {assessment_for_label} by reviewer of {assessment_for_label}",
            text,
        )
        text = _REVIEWER_LINE_RE.sub(
            rf"\1reviewer of {assessment_for_label}",
            text,
        )

    # Remove explicit identity metadata header lines (ACE, Model, Identity-Class, Participant, ...)
    text = _IDENTITY_HEADER_LINE_RE.sub("", text)

    # Replace any real doc_id6 references with their blind label when requested
    if doc_id6_replacements:
        for real_id, blind_lbl in sorted(
            doc_id6_replacements.items(), key=lambda kv: len(kv[0]), reverse=True
        ):
            if real_id:
                text = re.sub(
                    r"(?<![A-Za-z0-9-])" + re.escape(real_id) + r"(?![A-Za-z0-9-])",
                    blind_lbl,
                    text,
                )

    filenames, tokens, single_char_labels = _collect_sensitive_tokens(
        sources, participants
    )

    for fname in filenames:
        text = text.replace(fname, "[REDACTED-FILE]")

    for tok in tokens:
        pat = re.compile(
            r"(?<![A-Za-z0-9_])" + re.escape(tok) + r"(?![A-Za-z0-9_])",
            re.IGNORECASE,
        )
        text = pat.sub("[REDACTED]", text)

    # Scrub single-character participant labels only in attribution/bracketed/code contexts
    for ch in single_char_labels:
        esc = re.escape(ch)
        for pat_str in (
            rf"(\b(?:by|from|author|participant|reviewer|candidate)\s+){esc}\b",
            rf"`{esc}`",
            rf"\({esc}\)",
            rf"\[{esc}\]",
        ):
            pat = re.compile(pat_str, re.IGNORECASE)
            if pat_str.startswith("("):
                text = pat.sub(r"\1[REDACTED]", text)
            else:
                text = pat.sub("[REDACTED]", text)

    # Scrub standalone identity_class attribution mentions and table cells
    text = re.sub(
        r"\bidentity[_\s-]?class\s*[:=]\s*(?:confirmed|echoed|unobservable|mismatch|unknown)\b",
        "[REDACTED]",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"\|\s*(?:confirmed|echoed|unobservable|mismatch)\s*\|",
        "| [REDACTED] |",
        text,
        flags=re.IGNORECASE,
    )

    # Collapse excessive blank lines left by removed header lines
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


def verify_blind_input_directory(
    input_dir: Path,
    *,
    sources: Sequence[SynthesisSource],
    participants: Sequence[_synth_loops.ParticipantHandle] = (),
) -> None:
    """Deterministically verify zero filenames, front matter, or identity tokens remain (R-41, AC-78)."""
    root = Path(input_dir)
    if not root.is_dir():
        raise SynthSynthesisError(
            "blind-packet-leak",
            f"blind input directory does not exist: {root}",
            exit_code=2,
        )

    filenames, tokens, single_char_labels = _collect_sensitive_tokens(
        sources, participants
    )
    candidate_doc_ids = sorted(
        {
            src.doc_id6.strip()
            for src in sources
            if not src.is_incumbent and src.doc_id6.strip()
        },
        key=len,
        reverse=True,
    )
    leaks: List[str] = []

    for fpath in sorted(root.rglob("*")):
        if not fpath.is_file():
            continue
        rel = fpath.relative_to(root).as_posix()

        # Check filename neutrality
        for fname in filenames:
            if fname and fname in rel:
                leaks.append(f"{rel}: filename contains source filename {fname!r}")
        for cid in candidate_doc_ids:
            if re.search(
                r"(?<![A-Za-z0-9-])" + re.escape(cid) + r"(?![A-Za-z0-9-])", rel
            ):
                leaks.append(f"{rel}: filename contains candidate record ID {cid!r}")
        for tok in tokens:
            if re.search(
                r"(?<![A-Za-z0-9_])" + re.escape(tok) + r"(?![A-Za-z0-9_])",
                rel,
                re.IGNORECASE,
            ):
                leaks.append(f"{rel}: filename contains sensitive token {tok!r}")

        content = fpath.read_text(encoding="utf-8")

        # Zero YAML front-matter blocks
        if _FRONTMATTER_RE.match(content):
            leaks.append(f"{rel}: contains YAML front-matter block")

        # Zero source filenames
        for fname in filenames:
            if fname and fname in content:
                leaks.append(f"{rel}: contains source filename {fname!r}")

        # Zero candidate record IDs
        for cid in candidate_doc_ids:
            if re.search(
                r"(?<![A-Za-z0-9-])" + re.escape(cid) + r"(?![A-Za-z0-9-])",
                content,
            ):
                leaks.append(f"{rel}: contains candidate record ID {cid!r}")

        # Zero participant/ACE/model tokens
        for tok in tokens:
            if re.search(
                r"(?<![A-Za-z0-9_])" + re.escape(tok) + r"(?![A-Za-z0-9_])",
                content,
                re.IGNORECASE,
            ):
                leaks.append(f"{rel}: contains sensitive token {tok!r}")

        # Zero attributed single-char labels
        for ch in single_char_labels:
            esc = re.escape(ch)
            if re.search(
                rf"\b(?:participant|author|reviewer)\s*:\s*{esc}\b",
                content,
                re.IGNORECASE,
            ):
                leaks.append(f"{rel}: contains attributed participant label {ch!r}")

        # Zero explicit identity_class lines
        if re.search(
            r"\bidentity[_\s-]?class\s*[:=]\s*(?:confirmed|echoed|unobservable|mismatch|unknown)\b",
            content,
            re.IGNORECASE,
        ):
            leaks.append(f"{rel}: contains identity_class disclosure")

    if leaks:
        raise SynthSynthesisError(
            "blind-packet-leak",
            f"blind input directory failed zero-leak verification ({len(leaks)} issue(s)): "
            + "; ".join(leaks[:5]),
            exit_code=2,
            detail={"leaks": leaks},
        )


def build_blind_input_packet(
    output_dir: Path,
    *,
    label_map: BlindLabelMap,
    brief_text: str,
    obligations_text: str,
    participants: Sequence[_synth_loops.ParticipantHandle] = (),
    matrix_text: Optional[str] = None,
    working_doc_text: Optional[str] = None,
    claims_text: Optional[str] = None,
) -> BlindPacket:
    """Build and deterministically verify a blind input directory for synthesize or verify (R-41, R-48)."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    sources = [label_map.label_to_source[lbl] for lbl in label_map.ordered_labels]

    files: Dict[str, str] = {}
    clean_brief = scrub_blind_body(
        brief_text,
        sources=sources,
        participants=participants,
        doc_id6_replacements=label_map.doc_id_to_label,
    )
    files["brief.md"] = clean_brief
    files["obligations.md"] = obligations_text.strip() + "\n"

    candidate_sections: List[str] = []
    assessment_sections: List[str] = []
    incumbent_section = "(none)"

    manifest_entries: List[Dict[str, Any]] = []

    for lbl in label_map.ordered_labels:
        src = label_map.label_to_source[lbl]
        clean_body = scrub_blind_body(
            src.body,
            sources=sources,
            participants=participants,
            doc_id6_replacements=label_map.doc_id_to_label,
        )
        if src.is_incumbent:
            fname = "incumbent.md"
            files[fname] = clean_body
            incumbent_section = (
                f"#### incumbent (revision {src.revision})\n\n{clean_body}"
            )
            manifest_entries.append(
                {
                    "label": "incumbent",
                    "file": fname,
                    "revision": src.revision,
                    "rev0_sha256": src.rev0_sha256,
                }
            )
            continue

        fname = f"candidate-{lbl}.md"
        files[fname] = clean_body
        candidate_sections.append(
            f"#### Candidate {lbl} (revision {src.revision}, rev0_sha256: {src.rev0_sha256})\n\n"
            f"{clean_body}"
        )
        ass_files: List[str] = []
        for idx, ass in enumerate(src.assessments, start=1):
            afname = f"candidate-{lbl}-assessment-{idx}.md"
            clean_ass = scrub_blind_body(
                ass.body,
                sources=sources,
                participants=participants,
                assessment_for_label=lbl,
                doc_id6_replacements=label_map.doc_id_to_label,
            )
            files[afname] = clean_ass
            ass_files.append(afname)
            assessment_sections.append(
                f"#### Assessment {idx} for Candidate {lbl} (reviewer of {lbl})\n\n{clean_ass}"
            )
        manifest_entries.append(
            {
                "label": lbl,
                "file": fname,
                "revision": src.revision,
                "rev0_sha256": src.rev0_sha256,
                "assessments": ass_files,
            }
        )

    if matrix_text is not None:
        files["matrix.md"] = scrub_blind_body(
            matrix_text,
            sources=sources,
            participants=participants,
            doc_id6_replacements=label_map.doc_id_to_label,
        )
    if working_doc_text is not None:
        files["working-document.md"] = scrub_blind_body(
            working_doc_text,
            sources=sources,
            participants=participants,
            doc_id6_replacements=label_map.doc_id_to_label,
        )
    if claims_text is not None:
        files["claims.json"] = scrub_blind_body(
            claims_text,
            sources=sources,
            participants=participants,
            doc_id6_replacements=label_map.doc_id_to_label,
        )

    manifest = {
        "synth_schema": _synth_state.SYNTH_SCHEMA_VERSION,
        "candidates": manifest_entries,
    }
    files["manifest.json"] = json.dumps(manifest, indent=2, sort_keys=True) + "\n"

    for rel_name, content in sorted(files.items()):
        _synth_state.atomic_write_text(out_dir / rel_name, content)

    verify_blind_input_directory(out_dir, sources=sources, participants=participants)

    return BlindPacket(
        directory=out_dir,
        files=files,
        candidates_text="\n\n".join(candidate_sections)
        if candidate_sections
        else "(none)",
        assessments_text="\n\n".join(assessment_sections)
        if assessment_sections
        else "(none)",
        incumbent_text=incumbent_section,
        manifest=manifest,
    )


# ==================================================================================================
# 3. Markdown anchors, L2 headings, quotes, and R-42/R-43 provenance verification
# ==================================================================================================


def slugify_heading_anchor(heading_text: str) -> str:
    """Convert a Markdown heading title into a GitHub-style '#anchor' string."""
    cleaned = re.sub(r"\{#[A-Za-z0-9._-]+\}", "", heading_text).strip().lower()
    cleaned = re.sub(r"[^a-z0-9\s-]", "", cleaned)
    cleaned = re.sub(r"\s+", "-", cleaned).strip("-")
    return f"#{cleaned}" if cleaned else "#"


def normalize_anchor(anchor: str) -> str:
    """Normalize an anchor string to '#lowercase-slug'."""
    tok = str(anchor or "").strip().lower()
    if not tok:
        return ""
    return tok if tok.startswith("#") else f"#{tok}"


def extract_markdown_l2_headings(markdown_text: str) -> List[Tuple[str, str]]:
    """Extract every level-2 heading ('## ') outside fenced code blocks as (title, '#anchor')."""
    headings: List[Tuple[str, str]] = []
    in_fence = False
    fence_char = ""
    fence_len = 0

    for raw_line in markdown_text.splitlines():
        m_fence = _FENCE_RE.match(raw_line)
        if m_fence:
            marker = m_fence.group(2)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len:
                in_fence = False
            continue
        if in_fence:
            continue
        m_l2 = _L2_HEADING_RE.match(raw_line)
        if m_l2:
            title = m_l2.group(1).strip()
            headings.append((title, slugify_heading_anchor(title)))
    return headings


def extract_markdown_anchors(markdown_text: str) -> Set[str]:
    """Extract all valid heading anchors (H1..H6) and explicit {#id} anchors outside fences."""
    anchors: Set[str] = set()
    in_fence = False
    fence_char = ""
    fence_len = 0

    for raw_line in markdown_text.splitlines():
        m_fence = _FENCE_RE.match(raw_line)
        if m_fence:
            marker = m_fence.group(2)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len:
                in_fence = False
            continue
        if in_fence:
            continue
        m_head = _ANY_HEADING_RE.match(raw_line)
        if m_head:
            title = m_head.group(2).strip()
            anchors.add(slugify_heading_anchor(title))
        for m_exp in _EXPLICIT_ANCHOR_RE.finditer(raw_line):
            aid = m_exp.group(1) or m_exp.group(2)
            if aid:
                anchors.add(f"#{aid.strip().lower()}")
    return anchors


def normalize_quote(text: str) -> str:
    """Collapse internal whitespace for normalized verbatim quote checks (R-42)."""
    return " ".join(str(text or "").strip().split())


def _parse_source_ref(ref: str) -> Tuple[Optional[str], Optional[int], Optional[str]]:
    """Parse '<src>[@r<rev>][#<anchor>]' into (src_token, rev_or_none, anchor_or_none)."""
    m = _REF_PARSE_RE.match(str(ref or "").strip())
    if not m:
        return None, None, None
    src = m.group("src")
    rev_raw = m.group("rev")
    rev = int(rev_raw) if rev_raw is not None else None
    anchor = m.group("anchor")
    return src, rev, (f"#{anchor.lower()}" if anchor else None)


def validate_and_extract_conflicts(
    raw_conflicts: Optional[Sequence[Mapping[str, Any]]],
    *,
    matrix: Sequence[Mapping[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[ProvenanceDefect]]:
    """Validate conflict entries per R-46 and separate needs=='maintainer' conflicts."""
    if raw_conflicts is None:
        return [], [], []
    if not isinstance(raw_conflicts, Sequence) or isinstance(
        raw_conflicts, (str, bytes)
    ):
        return (
            [],
            [],
            [
                ProvenanceDefect(
                    code="conflict-invalid",
                    message="conflicts must be a JSON list",
                )
            ],
        )

    matrix_ids: Set[str] = {
        str(r.get("id")).strip()
        for r in matrix
        if isinstance(r, Mapping) and isinstance(r.get("id"), str)
    }
    defects: List[ProvenanceDefect] = []
    all_conflicts: List[Dict[str, Any]] = []
    maintainer_conflicts: List[Dict[str, Any]] = []
    seen_ids: Set[str] = set()

    for idx, raw in enumerate(raw_conflicts):
        if not isinstance(raw, Mapping):
            defects.append(
                ProvenanceDefect(
                    code="conflict-invalid",
                    message=f"conflicts[{idx}] must be an object",
                )
            )
            continue
        cid = str(raw.get("id") or "").strip()
        if not _CONFLICT_ID_RE.match(cid):
            defects.append(
                ProvenanceDefect(
                    code="conflict-invalid",
                    message=f"conflicts[{idx}].id {cid!r} must match X-<n>",
                )
            )
            continue
        if cid in seen_ids:
            defects.append(
                ProvenanceDefect(
                    code="conflict-duplicate",
                    message=f"duplicate conflict ID {cid!r}",
                    row_id=cid,
                )
            )
            continue
        seen_ids.add(cid)

        options = raw.get("options")
        if not isinstance(options, list) or len(options) < 2:
            defects.append(
                ProvenanceDefect(
                    code="conflict-invalid",
                    message=f"conflict {cid} must define at least 2 options",
                    row_id=cid,
                )
            )
        else:
            for oidx, opt in enumerate(options):
                if not isinstance(opt, Mapping):
                    defects.append(
                        ProvenanceDefect(
                            code="conflict-invalid",
                            message=f"conflict {cid} options[{oidx}] must be an object",
                            row_id=cid,
                        )
                    )
                    continue
                row_refs = opt.get("rows") or opt.get("source_rows") or []
                if not isinstance(row_refs, list) or not row_refs:
                    defects.append(
                        ProvenanceDefect(
                            code="conflict-invalid",
                            message=f"conflict {cid} options[{oidx}] must reference at least one source matrix row",
                            row_id=cid,
                        )
                    )
                else:
                    unknown_rows = [
                        str(rr) for rr in row_refs if str(rr).strip() not in matrix_ids
                    ]
                    if unknown_rows:
                        defects.append(
                            ProvenanceDefect(
                                code="conflict-invalid",
                                message=(
                                    f"conflict {cid} options[{oidx}] references unknown matrix "
                                    f"row(s): {', '.join(unknown_rows)}"
                                ),
                                row_id=cid,
                            )
                        )

        rec = raw.get("recommendation")
        if not isinstance(rec, str) or not rec.strip():
            defects.append(
                ProvenanceDefect(
                    code="conflict-invalid",
                    message=f"conflict {cid} requires a non-empty 'recommendation'",
                    row_id=cid,
                )
            )
        basis = raw.get("basis")
        if not isinstance(basis, str) or not basis.strip():
            defects.append(
                ProvenanceDefect(
                    code="conflict-invalid",
                    message=f"conflict {cid} requires a non-empty 'basis'",
                    row_id=cid,
                )
            )

        entry = copy.deepcopy(dict(raw))
        entry["id"] = cid
        all_conflicts.append(entry)
        needs_val = str(raw.get("needs") or "").strip().lower()
        if needs_val == "maintainer":
            maintainer_conflicts.append(entry)

    return all_conflicts, maintainer_conflicts, defects


def validate_synthesis_provenance(
    *,
    matrix: Sequence[Mapping[str, Any]],
    merged_text: str,
    coverage: Optional[Mapping[str, Any]],
    label_map: BlindLabelMap,
    obligation_ids: Sequence[str],
    conflicts: Optional[Sequence[Mapping[str, Any]]] = None,
    kind: str = "spec",
    distinct_models: Optional[int] = None,
    total_candidates: Optional[int] = None,
    raise_on_error: bool = True,
) -> ProvenanceCheckResult:
    """Validate synthesis matrix, quotes, coverage, anchors, origins, and conflicts (R-42, R-43).

    Aggregates EVERY failing defect into a single ``SynthSynthesisError("provenance-invalid")``
    when ``raise_on_error`` is True, so a single retry receives all defects at once.
    """
    defects: List[ProvenanceDefect] = []

    if (
        not isinstance(matrix, Sequence)
        or isinstance(matrix, (str, bytes))
        or not matrix
    ):
        defects.append(
            ProvenanceDefect(
                code="matrix-empty",
                message="synthesis matrix must be a non-empty list of rows",
            )
        )
        if raise_on_error:
            raise SynthSynthesisError(
                "provenance-invalid",
                "synthesis provenance failed: matrix is empty",
                exit_code=2,
                detail={"defects": [d.to_dict() for d in defects]},
            )
        return ProvenanceCheckResult(valid=False, defects=tuple(defects))

    merged_anchors = extract_markdown_anchors(merged_text)

    # Precompute normalized source bodies (without YAML front matter) for verbatim quote checks
    norm_source_bodies: Dict[str, str] = {}
    for lbl in label_map.ordered_labels:
        src = label_map.label_to_source[lbl]
        norm_source_bodies[src.doc_id6] = normalize_quote(
            strip_yaml_frontmatter(src.body)
        )

    rows_by_id: Dict[str, Mapping[str, Any]] = {}
    row_source_labels: Dict[str, Set[str]] = {}
    # Coverage tracking per candidate doc_id6
    candidate_covered_text: Dict[str, List[str]] = {
        src.doc_id6: []
        for src in label_map.label_to_source.values()
        if not src.is_incumbent
    }
    candidate_covered_anchors: Dict[str, Set[str]] = {
        src.doc_id6: set()
        for src in label_map.label_to_source.values()
        if not src.is_incumbent
    }

    for idx, row in enumerate(matrix):
        if not isinstance(row, Mapping):
            defects.append(
                ProvenanceDefect(
                    code="row-invalid",
                    message=f"matrix[{idx}] must be an object",
                )
            )
            continue

        rid = str(row.get("id") or "").strip()
        if not _MATRIX_ID_RE.match(rid):
            defects.append(
                ProvenanceDefect(
                    code="row-invalid",
                    message=f"matrix[{idx}].id {rid!r} must match M-<n>",
                )
            )
            rid = f"matrix[{idx}]"
        elif rid in rows_by_id:
            defects.append(
                ProvenanceDefect(
                    code="row-duplicate-id",
                    message=f"duplicate matrix row id {rid!r}",
                    row_id=rid,
                )
            )
        else:
            rows_by_id[rid] = row

        topic = row.get("topic")
        if not isinstance(topic, str) or not topic.strip():
            defects.append(
                ProvenanceDefect(
                    code="row-invalid",
                    message=f"matrix row {rid} requires a non-empty 'topic'",
                    row_id=rid,
                )
            )

        relation = str(row.get("relation") or "").strip().lower()
        if relation not in MATRIX_RELATIONS:
            defects.append(
                ProvenanceDefect(
                    code="row-invalid",
                    message=f"matrix row {rid} relation {relation!r} not in {sorted(MATRIX_RELATIONS)}",
                    row_id=rid,
                )
            )

        disposition = str(row.get("disposition") or "").strip().lower()
        if disposition not in MATRIX_DISPOSITIONS:
            defects.append(
                ProvenanceDefect(
                    code="row-invalid",
                    message=f"matrix row {rid} disposition {disposition!r} not in {sorted(MATRIX_DISPOSITIONS)}",
                    row_id=rid,
                )
            )

        origin = str(row.get("origin") or "").strip().lower()
        if origin not in MATRIX_ORIGINS:
            defects.append(
                ProvenanceDefect(
                    code="row-invalid",
                    message=f"matrix row {rid} origin {origin!r} not in {sorted(MATRIX_ORIGINS)}",
                    row_id=rid,
                )
            )

        rationale = row.get("rationale")
        if not isinstance(rationale, str) or not rationale.strip():
            defects.append(
                ProvenanceDefect(
                    code="row-invalid",
                    message=f"matrix row {rid} requires a non-empty 'rationale'",
                    row_id=rid,
                )
            )

        sources_raw = row.get("sources")
        if not isinstance(sources_raw, list):
            defects.append(
                ProvenanceDefect(
                    code="row-invalid",
                    message=f"matrix row {rid} 'sources' must be a list",
                    row_id=rid,
                )
            )
            sources_raw = []

        # R-43 (e): origin attribution rules
        if origin == "new":
            if sources_raw:
                defects.append(
                    ProvenanceDefect(
                        code="origin-new-has-sources",
                        message=f"matrix row {rid} has origin 'new' but lists non-empty sources",
                        row_id=rid,
                    )
                )
            proposed_by = (
                str(row.get("proposed_by") or row.get("author") or "").strip().lower()
            )
            if proposed_by and proposed_by not in ("synthesizer", "synthesis"):
                defects.append(
                    ProvenanceDefect(
                        code="origin-new-misattributed",
                        message=(
                            f"matrix row {rid} has origin 'new' but attributes proposal to "
                            f"{proposed_by!r} instead of synthesizer"
                        ),
                        row_id=rid,
                    )
                )
        elif origin in ("candidate", "incumbent"):
            if not sources_raw:
                defects.append(
                    ProvenanceDefect(
                        code="origin-missing-sources",
                        message=(
                            f"matrix row {rid} has origin {origin!r} but empty sources "
                            "(synthesizer-introduced ideas must use origin 'new')"
                        ),
                        row_id=rid,
                    )
                )

        # R-43 (a): every source reference carries a <=200 char verbatim quote in cited revision
        cited_labels: Set[str] = set()
        for s_idx, s_entry in enumerate(sources_raw):
            if not isinstance(s_entry, Mapping):
                defects.append(
                    ProvenanceDefect(
                        code="source-ref-invalid",
                        message=f"matrix row {rid} sources[{s_idx}] must be an object with 'ref' and 'quote'",
                        row_id=rid,
                    )
                )
                continue
            ref_str = str(s_entry.get("ref") or "").strip()
            quote_raw = s_entry.get("quote")
            if not ref_str:
                defects.append(
                    ProvenanceDefect(
                        code="source-ref-invalid",
                        message=f"matrix row {rid} sources[{s_idx}] missing 'ref'",
                        row_id=rid,
                    )
                )
                continue
            src_tok, rev_num, ref_anchor = _parse_source_ref(ref_str)
            if src_tok is None:
                defects.append(
                    ProvenanceDefect(
                        code="source-ref-invalid",
                        message=f"matrix row {rid} has malformed source ref {ref_str!r}",
                        row_id=rid,
                        source=ref_str,
                    )
                )
                continue
            resolved_src = label_map.resolve_source(src_tok)
            if resolved_src is None:
                defects.append(
                    ProvenanceDefect(
                        code="source-unknown",
                        message=f"matrix row {rid} cites unknown source {src_tok!r}",
                        row_id=rid,
                        source=ref_str,
                    )
                )
                continue
            if rev_num is not None and rev_num != resolved_src.revision:
                defects.append(
                    ProvenanceDefect(
                        code="source-revision-mismatch",
                        message=(
                            f"matrix row {rid} cites revision r{rev_num} of {src_tok!r}, "
                            f"expected r{resolved_src.revision}"
                        ),
                        row_id=rid,
                        source=ref_str,
                    )
                )
            if not isinstance(quote_raw, str) or not normalize_quote(quote_raw):
                defects.append(
                    ProvenanceDefect(
                        code="quote-missing",
                        message=f"matrix row {rid} source {ref_str!r} is missing a verbatim quote",
                        row_id=rid,
                        source=ref_str,
                    )
                )
                continue
            norm_q = normalize_quote(quote_raw)
            if len(norm_q) > MAX_QUOTE_CHARS:
                defects.append(
                    ProvenanceDefect(
                        code="quote-too-long",
                        message=(
                            f"matrix row {rid} quote for {ref_str!r} is {len(norm_q)} chars "
                            f"(max {MAX_QUOTE_CHARS})"
                        ),
                        row_id=rid,
                        source=ref_str,
                    )
                )
            src_norm_body = norm_source_bodies.get(resolved_src.doc_id6, "")
            if norm_q not in src_norm_body:
                defects.append(
                    ProvenanceDefect(
                        code="quote-not-found",
                        message=(
                            f"matrix row {rid} quote {norm_q!r} does not occur verbatim in "
                            f"cited source {ref_str!r}"
                        ),
                        row_id=rid,
                        source=ref_str,
                    )
                )
            else:
                cited_labels.add(label_map.doc_id_to_label[resolved_src.doc_id6])
                if not resolved_src.is_incumbent:
                    parts = [norm_q, str(topic or ""), str(rationale or "")]
                    covers = row.get("covers")
                    if isinstance(covers, list):
                        parts.extend(str(c) for c in covers)
                    candidate_covered_text[resolved_src.doc_id6].append(" ".join(parts))
                    if ref_anchor:
                        candidate_covered_anchors[resolved_src.doc_id6].add(ref_anchor)
                    if isinstance(covers, list):
                        for c in covers:
                            cs = str(c).strip()
                            if cs.startswith("#"):
                                candidate_covered_anchors[resolved_src.doc_id6].add(
                                    cs.lower()
                                )

        row_source_labels[rid] = cited_labels

        # R-43 (c): adopted/adapted target must resolve to an existing anchor in merged_text
        if disposition in ("adopted", "adapted"):
            target_raw = row.get("target")
            if not isinstance(target_raw, str) or not target_raw.strip():
                defects.append(
                    ProvenanceDefect(
                        code="target-missing",
                        message=f"matrix row {rid} ({disposition}) is missing 'target' section anchor",
                        row_id=rid,
                    )
                )
            else:
                norm_target = normalize_anchor(target_raw)
                if norm_target not in merged_anchors:
                    defects.append(
                        ProvenanceDefect(
                            code="target-not-found",
                            message=(
                                f"matrix row {rid} ({disposition}) target {target_raw!r} "
                                "does not resolve to any section anchor in the merged document"
                            ),
                            row_id=rid,
                        )
                    )

    # Deduplicated row verification: must reference surviving M-<k> carrying quotes from all merged candidates
    for row in matrix:
        if not isinstance(row, Mapping):
            continue
        if str(row.get("disposition") or "").strip().lower() != "deduplicated":
            continue
        rid = str(row.get("id") or "matrix").strip()
        surv_id = str(row.get("merged_into") or row.get("target") or "").strip()
        if not _MATRIX_ID_RE.match(surv_id) or surv_id not in rows_by_id:
            defects.append(
                ProvenanceDefect(
                    code="deduplicated-target-invalid",
                    message=(
                        f"deduplicated row {rid} must reference an existing surviving M-<k> "
                        f"row (got {surv_id!r})"
                    ),
                    row_id=rid,
                )
            )
            continue
        surv_row = rows_by_id[surv_id]
        if str(surv_row.get("disposition") or "").strip().lower() == "deduplicated":
            defects.append(
                ProvenanceDefect(
                    code="deduplicated-target-invalid",
                    message=f"deduplicated row {rid} references another deduplicated row {surv_id}",
                    row_id=rid,
                )
            )
            continue
        merged_labels = row_source_labels.get(rid, set())
        surv_labels = row_source_labels.get(surv_id, set())
        missing_merged = sorted(merged_labels - surv_labels)
        if missing_merged:
            defects.append(
                ProvenanceDefect(
                    code="deduplicated-quotes-missing",
                    message=(
                        f"surviving row {surv_id} referenced by deduplicated row {rid} "
                        f"is missing quotes from merged candidate(s): {', '.join(missing_merged)}"
                    ),
                    row_id=rid,
                )
            )

    # R-43 (b): every candidate requirement ID (spec) and every L2 heading covered by >=1 row
    for lbl in label_map.ordered_labels:
        src = label_map.label_to_source[lbl]
        if src.is_incumbent:
            continue
        covered_blob = "\n".join(candidate_covered_text.get(src.doc_id6, ()))
        covered_blob_lower = covered_blob.lower()
        covered_anchors = candidate_covered_anchors.get(src.doc_id6, set())

        if kind == "spec":
            req_ids, _ac_ids = _production_checks.parse_spec_requirement_ids(src.body)
            for req_id in sorted(req_ids):
                pat = re.compile(
                    r"(?<![A-Za-z0-9-])" + re.escape(req_id) + r"(?![A-Za-z0-9-])"
                )
                if not pat.search(covered_blob):
                    defects.append(
                        ProvenanceDefect(
                            code="candidate-requirement-uncovered",
                            message=(
                                f"candidate {lbl} ({src.doc_id6}) requirement {req_id} "
                                "is not covered by any matrix row"
                            ),
                            source=lbl,
                        )
                    )

        for h_title, h_anchor in extract_markdown_l2_headings(src.body):
            norm_h = normalize_quote(h_title).lower()
            anchor_hit = h_anchor in covered_anchors
            title_hit = bool(norm_h) and norm_h in covered_blob_lower
            if not anchor_hit and not title_hit:
                defects.append(
                    ProvenanceDefect(
                        code="candidate-heading-uncovered",
                        message=(
                            f"candidate {lbl} ({src.doc_id6}) level-2 heading "
                            f"'## {h_title}' ({h_anchor}) is not covered by any matrix row"
                        ),
                        source=lbl,
                    )
                )

    # R-43 (d): every frozen brief obligation B-1..B-n covered by merged document coverage map
    if obligation_ids:
        missing_obs = _synth_loops.check_obligation_coverage_map(
            coverage, obligation_ids
        )
        for ob_id in missing_obs:
            defects.append(
                ProvenanceDefect(
                    code="obligation-uncovered",
                    message=f"brief obligation {ob_id} is missing from merged document coverage map",
                )
            )
        if isinstance(coverage, Mapping):
            for ob_id in obligation_ids:
                if ob_id in missing_obs:
                    continue
                anchors_raw = coverage.get(ob_id)
                anchors_list = (
                    [anchors_raw]
                    if isinstance(anchors_raw, str)
                    else list(anchors_raw)
                    if isinstance(anchors_raw, Sequence)
                    else []
                )
                for anc in anchors_list:
                    anc_s = str(anc).strip()
                    if (
                        anc_s.startswith("#")
                        and normalize_anchor(anc_s) not in merged_anchors
                    ):
                        defects.append(
                            ProvenanceDefect(
                                code="coverage-anchor-not-found",
                                message=(
                                    f"coverage anchor {anc_s!r} for obligation {ob_id} "
                                    "does not exist in merged document"
                                ),
                            )
                        )

    # R-46 conflict validation
    all_conflicts, maintainer_conflicts, conflict_defects = (
        validate_and_extract_conflicts(conflicts, matrix=matrix)
    )
    defects.extend(conflict_defects)

    # R-15 same-model-corroboration check
    eff_distinct = distinct_models
    eff_total = total_candidates
    if eff_distinct is None or eff_total is None:
        eff_distinct, eff_total, _ = compute_model_diversity(
            list(label_map.label_to_source.values())
        )
    same_model_warnings = check_same_model_corroboration(
        distinct_models=eff_distinct,
        total_candidates=eff_total,
        matrix=matrix,
        merged_text=merged_text,
    )

    if defects and raise_on_error:
        summary = "; ".join(f"[{d.code}] {d.message}" for d in defects)
        raise SynthSynthesisError(
            "provenance-invalid",
            f"synthesis provenance failed with {len(defects)} defect(s): {summary}",
            exit_code=2,
            detail={
                "defect_count": len(defects),
                "defects": [d.to_dict() for d in defects],
            },
        )

    return ProvenanceCheckResult(
        valid=(len(defects) == 0),
        defects=tuple(defects),
        same_model_warnings=tuple(same_model_warnings),
        all_conflicts=tuple(all_conflicts),
        maintainer_conflicts=tuple(maintainer_conflicts),
    )


def check_matrix_targets_after_revise(
    *,
    matrix: Sequence[Mapping[str, Any]],
    revised_text: str,
) -> List[Dict[str, Any]]:
    """Verify every adopted/adapted matrix target still exists after synth-refine (Section 7.3).

    Emits one open material ``target-missing`` finding dict for every removed target anchor.
    """
    anchors = extract_markdown_anchors(revised_text)
    findings: List[Dict[str, Any]] = []
    for row in matrix:
        if not isinstance(row, Mapping):
            continue
        disp = str(row.get("disposition") or "").strip().lower()
        if disp not in ("adopted", "adapted"):
            continue
        rid = str(row.get("id") or "M-?").strip()
        target_raw = str(row.get("target") or "").strip()
        if not target_raw:
            continue
        if normalize_anchor(target_raw) not in anchors:
            findings.append(
                {
                    "id": f"target-missing-{rid}",
                    "severity": "high",
                    "class": "completeness",
                    "affects": [rid, target_raw],
                    "code": "target-missing",
                    "evidence": (
                        f"target-missing: matrix row {rid} ({disp}) target {target_raw!r} "
                        "no longer exists in the revised working document."
                    ),
                    "remedy": (
                        f"Restore section {target_raw!r} or reconcile matrix row {rid} "
                        "without dropping adopted content."
                    ),
                    "disposition": "open",
                }
            )
    return findings


# ==================================================================================================
# 4. Restoring identities and publishing the reconciliation matrix (R-29, R-29a, R-41, R-74)
# ==================================================================================================


def restore_matrix_identities(
    matrix: Sequence[Mapping[str, Any]],
    label_map: BlindLabelMap,
) -> List[Dict[str, Any]]:
    """Restore blind labels A/B/C/incumbent in matrix source refs to real candidate id6s."""
    restored: List[Dict[str, Any]] = []
    for row in matrix:
        new_row = copy.deepcopy(dict(row))
        new_sources: List[Dict[str, Any]] = []
        for s_entry in row.get("sources") or []:
            if not isinstance(s_entry, Mapping):
                continue
            new_s = copy.deepcopy(dict(s_entry))
            ref_str = str(s_entry.get("ref") or "").strip()
            src_tok, rev_num, ref_anchor = _parse_source_ref(ref_str)
            if src_tok is not None:
                resolved = label_map.resolve_source(src_tok)
                if resolved is not None:
                    if resolved.is_incumbent:
                        base = f"incumbent:{resolved.doc_id6}"
                    else:
                        eff_rev = rev_num if rev_num is not None else resolved.revision
                        base = f"{resolved.doc_id6}@r{eff_rev}"
                    new_s["ref"] = f"{base}{ref_anchor or ''}"
            new_sources.append(new_s)
        new_row["sources"] = new_sources
        restored.append(new_row)
    return restored


def render_matrix_markdown(
    *,
    restored_matrix: Sequence[Mapping[str, Any]],
    conflicts: Sequence[Mapping[str, Any]],
    label_map: BlindLabelMap,
    coverage: Optional[Mapping[str, Any]],
    obligation_ids: Sequence[str],
    run_id: str,
    model_diversity: str,
    same_model_warnings: Sequence[Mapping[str, Any]] = (),
    alternative_syntheses: Sequence[Mapping[str, Any]] = (),
    selected_alternative_id6: Optional[str] = None,
) -> str:
    """Render the reconciliation matrix Markdown body with restored identities and R-29a labels."""
    lines: List[str] = [
        f"# Synthesis Reconciliation Matrix ({run_id})",
        "",
        "## Source Summary",
        "",
        f"- model-diversity: {model_diversity}",
        "",
        "| Blind label | Record ID | Kind | Participant | ACE | Model token | Identity class | Isolation | Independence | Revision | Rev-0 SHA-256 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for lbl in label_map.ordered_labels:
        src = label_map.label_to_source[lbl]
        ind_label = _synth_dispatch.format_independence_label(
            src.independence, src.isolation
        )
        lines.append(
            f"| {lbl} | {src.doc_id6} | {src.source_kind} | "
            f"{src.participant_label or '-'} | {src.ace or '-'} | "
            f"{src.model_token or '-'} | {src.identity_class} | "
            f"{src.isolation} | {ind_label} | r{src.revision} | `{src.rev0_sha256}` |"
        )

    if alternative_syntheses:
        lines.extend(
            [
                "",
                "## Alternative syntheses (candidate-level sources)",
                "",
                "| Record ID | Participant | ACE | Model token | Identity class | Isolation | Role |",
                "| --- | --- | --- | --- | --- | --- | --- |",
            ]
        )
        for alt in alternative_syntheses:
            alt_id6 = str(alt.get("id6") or "-")
            alt_part = str(alt.get("participant") or "-")
            alt_ace = str(alt.get("ace") or "-")
            alt_tok = str(alt.get("model_token") or alt.get("model") or "-")
            alt_id_cls = str(alt.get("identity_class") or "unobservable")
            alt_iso = str(alt.get("isolation") or _synth_dispatch.ISOLATION_ENFORCED)
            is_sel = bool(
                selected_alternative_id6 is not None
                and alt_id6 == selected_alternative_id6
            )
            role_txt = "selected" if is_sel else "unselected (candidate-level source)"
            lines.append(
                f"| {alt_id6} | {alt_part} | {alt_ace} | {alt_tok} | "
                f"{alt_id_cls} | {alt_iso} | {role_txt} |"
            )

    lines.extend(["", "## Obligation Coverage", ""])
    cov_map = coverage if isinstance(coverage, Mapping) else {}
    for ob_id in obligation_ids:
        anchors = cov_map.get(ob_id)
        if isinstance(anchors, list):
            anc_disp = ", ".join(str(a) for a in anchors)
        elif isinstance(anchors, str):
            anc_disp = anchors
        else:
            anc_disp = "(missing)"
        lines.append(f"- {ob_id}: {anc_disp}")

    if same_model_warnings:
        lines.extend(["", "## Warnings", ""])
        for w in same_model_warnings:
            lines.append(
                f"- `{w.get('code', 'warning')}` ({w.get('location', '-')}): {w.get('message', '')}"
            )

    lines.extend(
        [
            "",
            "## Reconciliation Matrix",
            "",
            "| ID | Topic | Sources | Relation | Disposition | Target | Origin | Rationale | Conflict |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    for row in restored_matrix:
        src_parts: List[str] = []
        for s in row.get("sources") or []:
            ref = str(s.get("ref") or "")
            quote = normalize_quote(str(s.get("quote") or "")).replace("|", "\\|")
            src_parts.append(f'`{ref}`: "{quote}"')
        src_cell = "; ".join(src_parts) if src_parts else "-"
        topic = str(row.get("topic") or "").replace("|", "\\|")
        rationale = str(row.get("rationale") or "").replace("|", "\\|")
        target = str(row.get("target") or "-")
        conflict = str(row.get("conflict") or "-")
        lines.append(
            f"| {row.get('id', '')} | {topic} | {src_cell} | {row.get('relation', '')} | "
            f"{row.get('disposition', '')} | {target} | {row.get('origin', '')} | "
            f"{rationale} | {conflict} |"
        )

    lines.extend(["", "## Conflicts", ""])
    if not conflicts:
        lines.append("None.")
    else:
        for conf in conflicts:
            cid = conf.get("id", "X-?")
            topic = conf.get("topic", "")
            needs = conf.get("needs") or "resolved"
            rec = conf.get("recommendation", "")
            basis = conf.get("basis", "")
            lines.append(f"### {cid}: {topic} (needs: {needs})")
            lines.append("")
            for opt in conf.get("options") or []:
                olbl = opt.get("label", "")
                orows = ", ".join(
                    str(r) for r in (opt.get("rows") or opt.get("source_rows") or ())
                )
                osumm = opt.get("summary", "")
                lines.append(f"- Option `{olbl}` (rows: {orows}): {osumm}")
            lines.append(f"- Recommendation: `{rec}`")
            lines.append(f"- Basis: {basis}")
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def publish_reconciliation_matrix(
    repo_root: Path,
    run_dir: Path,
    *,
    set_id: str,
    base_slug: str,
    companion_dir: Path,
    matrix_body: str,
    assurance: str = "thorough",
    run_id: Optional[str] = None,
) -> _synth_state.PublishedRecord:
    """Publish reconciliation-report record (.reconciliation., no ACE facet, body in <C>/matrix.md)."""
    slug = f"{base_slug}-matrix"
    if len(slug) > 48:
        slug = slug[:48].rstrip("-")
    return _synth_state.publish_research_record(
        repo_root,
        run_dir,
        set_id=set_id,
        kind="reconciliation-report",
        slug=slug,
        summary=f"Synthesis reconciliation matrix for {set_id}",
        body=matrix_body,
        run_role="reconciliation",
        ace=None,
        model="reconciliation",
        multi_contributor=True,
        assurance=assurance,
        companion_dir=companion_dir,
        target_status="active",
        run_id=run_id,
    )


# ==================================================================================================
# 5. Synthesis stage execution (R-15, R-29, R-29a, R-40..R-43, R-46, R-54)
# ==================================================================================================


def run_synthesis(
    repo_root: Path,
    run_dir: Path,
    *,
    companion_dir: Path,
    set_id: str,
    base_slug: str,
    kind: str,  # "spec" | "research"
    sources: Sequence[SynthesisSource],
    synthesizer: _synth_loops.ParticipantHandle,
    permitted_budgets: Optional[Mapping[str, _synth_budget.ParticipantBudget]] = None,
    all_participants: Sequence[_synth_loops.ParticipantHandle] = (),
    brief_text: str,
    obligations: Sequence[Any],
    source_commit: str,
    as_of: str = "2026-01-01",
    mode: str = "thorough",
    claims_text: Optional[str] = None,
    dispatch_counter: Optional[_synth_dispatch.DispatchCounter] = None,
    wall_clock: Optional[_synth_loops.ActiveWallClock] = None,
    dispatch_id_seq: Optional[_synth_loops.DispatchIdSequence] = None,
    retry_budget: int = 2,
    delimiter_token: Optional[str] = None,
    template_dir: Optional[Union[str, Path]] = None,
    subprocess_launcher: Optional[_synth_dispatch.ProcessLauncher] = None,
    oc_export_launcher: Optional[Callable[..., Any]] = None,
    clock_fn: Optional[_synth_dispatch.ClockFn] = None,
    sleep_fn: Optional[_synth_dispatch.SleepFn] = None,
    start_token_fn: Optional[_synth_dispatch.StartTokenFn] = None,
    interrupt_controller: Optional[_synth_dispatch.InterruptController] = None,
    install_sigint_handler: bool = False,
    run_id: Optional[str] = None,
) -> SynthesisResult:
    """Execute blind-labeled synthesis or skip cleanly when fewer than two sources exist.

    - When ``len(sources) < 2`` (R-40): skips synthesis, emits no matrix record, and checks
      the single candidate for prohibited consensus language.
    - When ``len(sources) >= 2``:
      1. Assigns run-seeded blind labels (A, B, ..., incumbent) and persists the private
         label map only in ``<run_dir>/blind-label-map.json``;
      2. Builds and verifies the zero-leak blind input directory (R-41);
      3. Enforces unsplit context budget (R-54, R-56) stopping with ``context-overflow``;
      4. Runs ``synthesize-spec`` or ``synthesize-research`` via ``synth_dispatch.run_dispatch``
         with ``validate_synthesis_provenance`` wired as ``post_outcome_validator`` so every
         defect aggregates into ``provenance-invalid`` and consumes a retry;
      5. Publishes the restored ``reconciliation-report`` matrix staged in ``<C>/matrix.md``;
      6. Pauses the run in ``waiting-for-human`` with reason ``decision-needed`` if any
         ``needs: "maintainer"`` conflict exists (R-46).
    """
    repo = Path(repo_root)
    rdir = Path(run_dir)
    comp = Path(companion_dir)
    eff_run_id = run_id or rdir.name

    if kind not in ("spec", "research"):
        raise SynthSynthesisError(
            "invalid-config",
            f"synthesis kind must be 'spec' or 'research', got {kind!r}",
            exit_code=2,
        )
    if not sources:
        raise SynthSynthesisError(
            "no-candidates-available",
            "cannot run synthesis with zero sources",
            exit_code=2,
        )

    distinct_models, total_candidates, diversity_str = compute_model_diversity(sources)

    # R-40: skip synthesis when only 1 source exists
    if not should_run_synthesis(sources):
        sole = sources[0]
        consensus_hits = check_no_consensus_claim(sole.body)
        return SynthesisResult(
            skipped=True,
            merged_body=sole.body,
            coverage=None,
            matrix=(),
            restored_matrix=(),
            conflicts=(),
            maintainer_conflicts=(),
            model_diversity=diversity_str,
            distinct_models=distinct_models,
            total_candidates=total_candidates,
            consensus_warnings=tuple(consensus_hits),
        )

    eff_seq = (
        dispatch_id_seq
        if dispatch_id_seq is not None
        else _synth_loops.DispatchIdSequence(1)
    )
    eff_token = delimiter_token or _synth_templates.generate_delimiter_token()
    ob_ids = _synth_loops._extract_obligation_ids(obligations)
    ob_text = _synth_loops._format_obligations_block(obligations)

    # Assign run-seeded blind labels and keep map strictly in <run_dir>
    label_map = assign_blind_labels(sources, run_id=eff_run_id)
    _synth_state.atomic_write_json(
        rdir / BLIND_LABEL_MAP_FILENAME, label_map.to_private_json()
    )

    synth_did = eff_seq.next_id()
    blind_dir = rdir / "blind-packets" / synth_did
    participants_for_scrub = list(all_participants) or [synthesizer]
    blind_packet = build_blind_input_packet(
        blind_dir,
        label_map=label_map,
        brief_text=brief_text,
        obligations_text=ob_text,
        participants=participants_for_scrub,
        claims_text=claims_text,
    )

    # Enforce unsplit synthesis context budget BEFORE launching (R-54, R-56)
    stage_name = "synthesize-spec" if kind == "spec" else "synthesize-research"
    budgets_map: Dict[str, _synth_budget.ParticipantBudget] = {}
    if permitted_budgets:
        budgets_map.update(permitted_budgets)
    elif synthesizer.budget is not None:
        budgets_map[synthesizer.label] = synthesizer.budget

    combined_inline_bytes = sum(
        len(v.encode("utf-8")) for v in blind_packet.files.values()
    )
    if budgets_map:
        _synth_loops.check_stage_context_budget(
            stage_name,
            document_name=f"synthesis:{set_id}",
            prompt_bytes=len(brief_text.encode("utf-8")) + len(ob_text.encode("utf-8")),
            inline_bytes=combined_inline_bytes,
            permitted_budgets=budgets_map,
            run_dir=rdir,
            companion_dir=comp,
            repo_root=repo,
            run_id=eff_run_id,
        )

    # Check wall-clock / dispatch counter before launch
    if wall_clock is not None and wall_clock.is_exceeded():
        _synth_state.append_event(
            rdir,
            "run-state-changed",
            {"state": "capped", "reason": "max-seconds", "stage": stage_name},
            run_id=eff_run_id,
            companion_dir=comp,
            repo_root=repo,
        )
        if (rdir / _synth_state.STATE_FILENAME).is_file():
            _synth_state.update_run_state_status(rdir, "capped", reason="max-seconds")
        raise SynthSynthesisError(
            "max-seconds",
            "active wall-clock limit reached before synthesis dispatch",
            exit_code=1,
        )

    synth_input_digest = _synth_loops._compute_input_digest(
        {
            "stage": stage_name,
            "manifest": blind_packet.manifest,
            "brief_sha256": _synth_state.sha256_text(blind_packet.files["brief.md"]),
            "obligations_sha256": _synth_state.sha256_text(ob_text),
        }
    )

    data_blocks: Dict[str, Optional[str]] = {
        "brief": blind_packet.files["brief.md"],
        "obligations": blind_packet.files["obligations.md"],
        "candidates": blind_packet.candidates_text,
        "assessments": blind_packet.assessments_text,
    }
    if kind == "spec":
        data_blocks["incumbent"] = blind_packet.incumbent_text
    else:
        data_blocks["claims"] = blind_packet.files.get("claims.json") or "(none)"

    staged_paths: Optional[Dict[str, str]] = None
    if _synth_dispatch.normalize_runner_name(synthesizer.runner) == "agy":
        prefix = _synth_templates.synth_inputs_dir_for(synth_did)
        staged_paths = {
            "brief": f"{prefix}brief.md",
            "obligations": f"{prefix}obligations.md",
            "candidates": f"{prefix}manifest.json",
            "assessments": f"{prefix}manifest.json",
        }
        if kind == "spec":
            staged_paths["incumbent"] = (
                f"{prefix}incumbent.md"
                if "incumbent.md" in blind_packet.files
                else f"{prefix}manifest.json"
            )
        else:
            staged_paths["claims"] = (
                f"{prefix}claims.json"
                if "claims.json" in blind_packet.files
                else f"{prefix}manifest.json"
            )

    rendered_synth = _synth_templates.render_prompt(
        stage_name,
        run_id=eff_run_id,
        dispatch_id=synth_did,
        input_digest=synth_input_digest,
        source_commit=source_commit,
        delimiter_token=eff_token,
        data_blocks=data_blocks,
        staged_input_paths=staged_paths,
        variables={
            "as_of": as_of,
            "budget_summary": synthesizer.budget_summary_text(),
        },
        runner=synthesizer.runner,
        repo_root=repo,
        template_dir=template_dir,
        budget=synthesizer.budget,
    )
    _synth_state.atomic_write_text(
        comp / "prompts" / f"{synth_did}-{stage_name}-{synthesizer.label}.md",
        rendered_synth.text,
    )

    last_prov_result: List[ProvenanceCheckResult] = []
    last_prov_error: List[SynthSynthesisError] = []

    def _provenance_post_validator(
        outcome: _synth_outcome.ValidatedOutcome,
        _req: _synth_dispatch.DispatchRequest,
        _outbox: Path,
    ) -> None:
        merged_doc = outcome.documents[0].publishable_text if outcome.documents else ""
        try:
            res = validate_synthesis_provenance(
                matrix=outcome.matrix or (),
                merged_text=merged_doc,
                coverage=outcome.coverage,
                label_map=label_map,
                obligation_ids=ob_ids,
                conflicts=outcome.conflicts,
                kind=kind,
                distinct_models=distinct_models,
                total_candidates=total_candidates,
                raise_on_error=True,
            )
        except SynthSynthesisError as exc:
            last_prov_error.clear()
            last_prov_error.append(exc)
            raise
        last_prov_result.clear()
        last_prov_result.append(res)

    synth_timeout: Optional[float] = None
    if wall_clock is not None:
        rem_s = wall_clock.remaining_seconds()
        if rem_s is not None:
            synth_timeout = max(0.05, rem_s)

    synth_req = _synth_dispatch.DispatchRequest(
        run_id=eff_run_id,
        dispatch_id=synth_did,
        stage=stage_name,
        participant=synthesizer.label,
        runner=synthesizer.runner,
        model=synthesizer.model_id,
        source_commit=source_commit,
        input_digest=synth_input_digest,
        prompt_text=rendered_synth.text,
        input_files=dict(blind_packet.files),
        profile=synthesizer.profile,
        variant=synthesizer.variant,
        agent=synthesizer.agent,
        retry_budget=retry_budget,
        dispatch_timeout=synth_timeout,
    )
    synth_res = _synth_dispatch.run_dispatch(
        repo,
        rdir,
        synth_req,
        companion_dir=comp,
        dispatch_counter=dispatch_counter,
        subprocess_launcher=subprocess_launcher,
        oc_export_launcher=oc_export_launcher,
        clock_fn=clock_fn,
        sleep_fn=sleep_fn,
        start_token_fn=start_token_fn,
        post_outcome_validator=_provenance_post_validator,
        interrupt_controller=interrupt_controller,
        install_sigint_handler=install_sigint_handler,
    )

    if not synth_res.ok or synth_res.outcome is None or not synth_res.outcome.documents:
        if synth_res.failure_class == "provenance-invalid" and last_prov_error:
            raise last_prov_error[0]
        if wall_clock is not None and wall_clock.is_exceeded():
            _synth_state.append_event(
                rdir,
                "run-state-changed",
                {"state": "capped", "reason": "max-seconds", "stage": stage_name},
                run_id=eff_run_id,
                companion_dir=comp,
                repo_root=repo,
            )
            if (rdir / _synth_state.STATE_FILENAME).is_file():
                _synth_state.update_run_state_status(
                    rdir, "capped", reason="max-seconds"
                )
            raise SynthSynthesisError(
                "max-seconds",
                f"active wall-clock limit reached during synthesis dispatch {synth_did}",
                exit_code=1,
            )
        raise SynthSynthesisError(
            synth_res.failure_class or synth_res.status or "synthesis-failed",
            f"synthesis dispatch {synth_did} failed ({synth_res.status}/{synth_res.failure_class})",
            exit_code=1,
            detail={
                "dispatch_id": synth_did,
                "attempts": synth_res.attempts,
                "failure_class": synth_res.failure_class,
                "status": synth_res.status,
            },
        )

    outcome = synth_res.outcome
    merged_body = outcome.documents[0].publishable_text
    raw_matrix = list(outcome.matrix or [])
    prov_result = (
        last_prov_result[0]
        if last_prov_result
        else validate_synthesis_provenance(
            matrix=raw_matrix,
            merged_text=merged_body,
            coverage=outcome.coverage,
            label_map=label_map,
            obligation_ids=ob_ids,
            conflicts=outcome.conflicts,
            kind=kind,
            distinct_models=distinct_models,
            total_candidates=total_candidates,
            raise_on_error=True,
        )
    )

    restored_matrix = restore_matrix_identities(raw_matrix, label_map)
    matrix_body = render_matrix_markdown(
        restored_matrix=restored_matrix,
        conflicts=prov_result.all_conflicts,
        label_map=label_map,
        coverage=outcome.coverage,
        obligation_ids=ob_ids,
        run_id=eff_run_id,
        model_diversity=diversity_str,
        same_model_warnings=prov_result.same_model_warnings,
    )
    matrix_pub = publish_reconciliation_matrix(
        repo,
        rdir,
        set_id=set_id,
        base_slug=base_slug,
        companion_dir=comp,
        matrix_body=matrix_body,
        assurance=mode,
        run_id=eff_run_id,
    )

    run_state_after: Optional[str] = None
    waiting_reason_after: Optional[str] = None
    if prov_result.maintainer_conflicts:
        run_state_after = "waiting-for-human"
        waiting_reason_after = "decision-needed"
        _synth_state.append_event(
            rdir,
            "run-state-changed",
            {
                "state": "waiting-for-human",
                "reason": "decision-needed",
                "conflicts": [c["id"] for c in prov_result.maintainer_conflicts],
                "matrix_id6": matrix_pub.id6,
            },
            run_id=eff_run_id,
            companion_dir=comp,
            repo_root=repo,
        )
        if (rdir / _synth_state.STATE_FILENAME).is_file():
            _synth_state.update_run_state_status(
                rdir,
                "waiting-for-human",
                reason="decision-needed",
                extra={
                    "open_conflicts": [
                        c["id"] for c in prov_result.maintainer_conflicts
                    ]
                },
            )

    return SynthesisResult(
        skipped=False,
        merged_body=merged_body,
        coverage=dict(outcome.coverage) if outcome.coverage is not None else None,
        matrix=tuple(raw_matrix),
        restored_matrix=tuple(restored_matrix),
        conflicts=prov_result.all_conflicts,
        maintainer_conflicts=prov_result.maintainer_conflicts,
        model_diversity=diversity_str,
        distinct_models=distinct_models,
        total_candidates=total_candidates,
        label_map=label_map,
        matrix_record=matrix_pub,
        matrix_body=matrix_body,
        blind_packet_dir=blind_dir,
        dispatch_id=synth_did,
        dispatch_attempts=synth_res.attempts,
        same_model_warnings=prov_result.same_model_warnings,
        run_state=run_state_after,
        waiting_reason=waiting_reason_after,
    )


# ==================================================================================================
# 5b. Multi-synthesizer alternative syntheses, blind selector, and matrix attachment (12sej-sef30)
# ==================================================================================================


def _first_markdown_heading_anchor(markdown_text: str) -> str:
    """Return the first L2 heading anchor, else first H1..H6 heading anchor, else '#top'."""
    l2_headings = extract_markdown_l2_headings(markdown_text)
    if l2_headings:
        return l2_headings[0][1]

    in_fence = False
    fence_char = ""
    fence_len = 0
    for raw_line in markdown_text.splitlines():
        m_fence = _FENCE_RE.match(raw_line)
        if m_fence:
            marker = m_fence.group(2)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len:
                in_fence = False
            continue
        if in_fence:
            continue
        m_head = _ANY_HEADING_RE.match(raw_line)
        if m_head:
            anchor = slugify_heading_anchor(m_head.group(2).strip())
            if anchor and anchor != "#":
                return anchor
    return "#top"


def _deterministic_verbatim_quote(markdown_text: str) -> str:
    """Return a deterministic verbatim <=200-char whitespace-normalized excerpt."""
    norm_body = normalize_quote(strip_yaml_frontmatter(markdown_text))
    if not norm_body:
        return ""
    if len(norm_body) <= MAX_QUOTE_CHARS:
        return norm_body
    return norm_body[:MAX_QUOTE_CHARS].rstrip()


def load_alternative_synthesis_from_disk(
    companion_dir: Path,
    alt_id6: str,
    *,
    fallback_body: Optional[str] = None,
) -> Optional[AlternativeSynthesis]:
    """Reconstruct an AlternativeSynthesis from <C>/alternatives/<id6>-matrix.json and <C>/revisions/<id6>-r00.md."""
    comp = Path(companion_dir)
    mat_json_path = comp / "alternatives" / f"{alt_id6}-matrix.json"
    mat_md_path = comp / "alternatives" / f"{alt_id6}-matrix.md"
    if not mat_json_path.is_file():
        return None
    try:
        raw = json.loads(mat_json_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(raw, Mapping):
        return None

    rev0_path = comp / "revisions" / f"{alt_id6}-r00.md"
    body = ""
    if rev0_path.is_file():
        with contextlib.suppress(OSError, UnicodeDecodeError):
            body = strip_yaml_frontmatter(rev0_path.read_text(encoding="utf-8"))
    if not body and fallback_body:
        body = strip_yaml_frontmatter(fallback_body)

    restored_rows = tuple(
        copy.deepcopy(dict(r))
        for r in (raw.get("restored_matrix") or ())
        if isinstance(r, Mapping)
    )
    conflicts = tuple(
        copy.deepcopy(dict(c))
        for c in (raw.get("conflicts") or ())
        if isinstance(c, Mapping)
    )
    maintainer_conflicts = tuple(
        copy.deepcopy(dict(c))
        for c in (raw.get("maintainer_conflicts") or ())
        if isinstance(c, Mapping)
    )
    same_model_warnings = tuple(
        copy.deepcopy(dict(w))
        for w in (raw.get("same_model_warnings") or ())
        if isinstance(w, Mapping)
    )
    raw_cov = raw.get("coverage")
    coverage = copy.deepcopy(dict(raw_cov)) if isinstance(raw_cov, Mapping) else None

    return AlternativeSynthesis(
        id6=str(raw.get("id6") or alt_id6),
        participant=str(raw.get("participant") or ""),
        dispatch_id=(
            str(raw["dispatch_id"]) if raw.get("dispatch_id") is not None else None
        ),
        merged_body=body,
        coverage=coverage,
        matrix=restored_rows,
        restored_matrix=restored_rows,
        conflicts=conflicts,
        maintainer_conflicts=maintainer_conflicts,
        same_model_warnings=same_model_warnings,
        model_diversity=str(raw.get("model_diversity") or "0 of 0"),
        distinct_models=int(raw.get("distinct_models") or 0),
        total_candidates=int(raw.get("total_candidates") or 0),
        ace=str(raw["ace"]) if raw.get("ace") is not None else None,
        model_token=(
            str(raw["model_token"]) if raw.get("model_token") is not None else None
        ),
        model_id=str(raw["model_id"]) if raw.get("model_id") is not None else None,
        identity_class=str(raw.get("identity_class") or "unobservable"),
        isolation=str(raw.get("isolation") or _synth_dispatch.ISOLATION_ENFORCED),
        record=None,
        matrix_json_path=mat_json_path,
        matrix_md_path=mat_md_path if mat_md_path.is_file() else None,
        filename=str(raw["filename"]) if raw.get("filename") is not None else None,
    )


def run_alternative_syntheses(
    repo_root: Path,
    run_dir: Path,
    *,
    companion_dir: Path,
    set_id: str,
    base_slug: str,
    kind: str,  # "spec" | "research"
    sources: Sequence[SynthesisSource],
    synthesizers: Sequence[_synth_loops.ParticipantHandle],
    permitted_budgets: Optional[Mapping[str, _synth_budget.ParticipantBudget]] = None,
    all_participants: Sequence[_synth_loops.ParticipantHandle] = (),
    brief_text: str,
    obligations: Sequence[Any],
    source_commit: str,
    as_of: str = "2026-01-01",
    mode: str = "thorough",
    date_str: Optional[str] = None,
    claims_text: Optional[str] = None,
    concurrency: int = 1,
    existing_alternatives: Optional[
        Union[Sequence[AlternativeSynthesis], Mapping[str, AlternativeSynthesis]]
    ] = None,
    skip_participants: Sequence[str] = (),
    supersedes_by_participant: Optional[Mapping[str, str]] = None,
    on_alternative_published: Optional[Callable[[AlternativeSynthesis], None]] = None,
    dispatch_counter: Optional[_synth_dispatch.DispatchCounter] = None,
    wall_clock: Optional[_synth_loops.ActiveWallClock] = None,
    dispatch_id_seq: Optional[_synth_loops.DispatchIdSequence] = None,
    retry_budget: int = 2,
    delimiter_token: Optional[str] = None,
    template_dir: Optional[Union[str, Path]] = None,
    subprocess_launcher: Optional[_synth_dispatch.ProcessLauncher] = None,
    oc_export_launcher: Optional[Callable[..., Any]] = None,
    clock_fn: Optional[_synth_dispatch.ClockFn] = None,
    sleep_fn: Optional[_synth_dispatch.SleepFn] = None,
    start_token_fn: Optional[_synth_dispatch.StartTokenFn] = None,
    interrupt_controller: Optional[_synth_dispatch.InterruptController] = None,
    install_sigint_handler: bool = False,
    run_id: Optional[str] = None,
) -> MultiSynthesisResult:
    """Execute independent blind-labeled syntheses for each named synthesizer (12sej-sef30).

    - Assigns the run-seeded candidate BlindLabelMap once (<run_dir>/blind-label-map.json) and
      builds a single verified blind input packet directory so no synthesizer sees another's output;
    - Pre-allocates sequential dispatch_ids before concurrent worker launch bounded by concurrency;
    - Publishes each validated alternative as a tracked source-draft (run_role='alternative-synthesis')
      and archives its draft matrix in <C>/alternatives/<alt-id6>-matrix.{json,md};
    - Invokes on_alternative_published immediately after each publication and skips already-published
      alternatives supplied in existing_alternatives on resume.
    """
    repo = Path(repo_root)
    rdir = Path(run_dir)
    comp = Path(companion_dir)
    eff_run_id = run_id or rdir.name

    if kind not in ("spec", "research"):
        raise SynthSynthesisError(
            "invalid-config",
            f"synthesis kind must be 'spec' or 'research', got {kind!r}",
            exit_code=2,
        )
    if len(sources) < 2:
        raise SynthSynthesisError(
            "synthesizers-requires-multiple-sources",
            "multi-synthesizer execution requires at least 2 sources",
            exit_code=2,
        )
    if len(synthesizers) < 2:
        raise SynthSynthesisError(
            "invalid-synthesizers",
            "run_alternative_syntheses requires at least 2 synthesizer participants",
            exit_code=2,
        )
    if (
        isinstance(concurrency, bool)
        or not isinstance(concurrency, int)
        or concurrency < _synth_dispatch.CONCURRENCY_MIN
        or concurrency > _synth_dispatch.CONCURRENCY_MAX
    ):
        raise SynthSynthesisError(
            "invalid-concurrency",
            f"concurrency must be between {_synth_dispatch.CONCURRENCY_MIN} and "
            f"{_synth_dispatch.CONCURRENCY_MAX} (got {concurrency!r})",
            exit_code=2,
        )

    distinct_models, total_candidates, diversity_str = compute_model_diversity(sources)
    eff_seq = (
        dispatch_id_seq
        if dispatch_id_seq is not None
        else _synth_loops.DispatchIdSequence(1)
    )
    eff_token = delimiter_token or _synth_templates.generate_delimiter_token()
    ob_ids = _synth_loops._extract_obligation_ids(obligations)
    ob_text = _synth_loops._format_obligations_block(obligations)

    existing_by_label: Dict[str, AlternativeSynthesis] = {}
    if isinstance(existing_alternatives, Mapping):
        for k, v in existing_alternatives.items():
            if isinstance(v, AlternativeSynthesis):
                existing_by_label[str(k)] = v
    elif existing_alternatives is not None:
        for alt in existing_alternatives:
            existing_by_label[alt.participant] = alt

    # Assign run-seeded candidate blind labels once and persist privately in <run_dir>
    label_map = assign_blind_labels(sources, run_id=eff_run_id)
    _synth_state.atomic_write_json(
        rdir / BLIND_LABEL_MAP_FILENAME, label_map.to_private_json()
    )

    skip_set = {str(p).strip() for p in skip_participants if str(p).strip()}
    pending_synths = [
        s
        for s in synthesizers
        if s.label not in existing_by_label and s.label not in skip_set
    ]

    # Pre-allocate sequential dispatch_ids BEFORE concurrent worker launch
    allocated_dids: Dict[str, str] = {}
    for s in pending_synths:
        allocated_dids[s.label] = eff_seq.next_id()

    packet_suffix = (
        allocated_dids[pending_synths[0].label] if pending_synths else "reuse"
    )
    blind_dir = rdir / "blind-packets" / f"alternatives-{packet_suffix}"
    participants_for_scrub: List[_synth_loops.ParticipantHandle] = list(
        all_participants
    ) or list(synthesizers)
    blind_packet = build_blind_input_packet(
        blind_dir,
        label_map=label_map,
        brief_text=brief_text,
        obligations_text=ob_text,
        participants=participants_for_scrub,
        claims_text=claims_text,
    )

    if not pending_synths:
        ordered_existing = tuple(
            existing_by_label[s.label]
            for s in synthesizers
            if s.label in existing_by_label
        )
        return MultiSynthesisResult(
            alternatives=ordered_existing,
            failed_synthesizers={},
            label_map=label_map,
            blind_packet_dir=blind_dir,
            model_diversity=diversity_str,
            distinct_models=distinct_models,
            total_candidates=total_candidates,
        )

    stage_name = "synthesize-spec" if kind == "spec" else "synthesize-research"
    budgets_map: Dict[str, _synth_budget.ParticipantBudget] = {}
    if permitted_budgets:
        budgets_map.update(permitted_budgets)
    else:
        for s in synthesizers:
            if s.budget is not None:
                budgets_map[s.label] = s.budget

    combined_inline_bytes = sum(
        len(v.encode("utf-8")) for v in blind_packet.files.values()
    )
    if budgets_map:
        _synth_loops.check_stage_context_budget(
            stage_name,
            document_name=f"synthesis:{set_id}",
            prompt_bytes=len(brief_text.encode("utf-8")) + len(ob_text.encode("utf-8")),
            inline_bytes=combined_inline_bytes,
            permitted_budgets=budgets_map,
            run_dir=rdir,
            companion_dir=comp,
            repo_root=repo,
            run_id=eff_run_id,
        )

    if wall_clock is not None and wall_clock.is_exceeded():
        _synth_state.append_event(
            rdir,
            "run-state-changed",
            {"state": "capped", "reason": "max-seconds", "stage": stage_name},
            run_id=eff_run_id,
            companion_dir=comp,
            repo_root=repo,
        )
        if (rdir / _synth_state.STATE_FILENAME).is_file():
            _synth_state.update_run_state_status(rdir, "capped", reason="max-seconds")
        raise SynthSynthesisError(
            "max-seconds",
            "active wall-clock limit reached before alternative synthesis dispatches",
            exit_code=1,
        )

    synth_input_digest = _synth_loops._compute_input_digest(
        {
            "stage": stage_name,
            "manifest": blind_packet.manifest,
            "brief_sha256": _synth_state.sha256_text(blind_packet.files["brief.md"]),
            "obligations_sha256": _synth_state.sha256_text(ob_text),
        }
    )

    data_blocks: Dict[str, Optional[str]] = {
        "brief": blind_packet.files["brief.md"],
        "obligations": blind_packet.files["obligations.md"],
        "candidates": blind_packet.candidates_text,
        "assessments": blind_packet.assessments_text,
    }
    if kind == "spec":
        data_blocks["incumbent"] = blind_packet.incumbent_text
    else:
        data_blocks["claims"] = blind_packet.files.get("claims.json") or "(none)"

    # Build DispatchRequest per pending synthesizer using its pre-allocated dispatch_id
    pending_requests: List[
        Tuple[_synth_loops.ParticipantHandle, _synth_dispatch.DispatchRequest]
    ] = []
    for synth in pending_synths:
        did = allocated_dids[synth.label]
        staged_paths: Optional[Dict[str, str]] = None
        if _synth_dispatch.normalize_runner_name(synth.runner) == "agy":
            prefix = _synth_templates.synth_inputs_dir_for(did)
            staged_paths = {
                "brief": f"{prefix}brief.md",
                "obligations": f"{prefix}obligations.md",
                "candidates": f"{prefix}manifest.json",
                "assessments": f"{prefix}manifest.json",
            }
            if kind == "spec":
                staged_paths["incumbent"] = (
                    f"{prefix}incumbent.md"
                    if "incumbent.md" in blind_packet.files
                    else f"{prefix}manifest.json"
                )
            else:
                staged_paths["claims"] = (
                    f"{prefix}claims.json"
                    if "claims.json" in blind_packet.files
                    else f"{prefix}manifest.json"
                )

        rendered = _synth_templates.render_prompt(
            stage_name,
            run_id=eff_run_id,
            dispatch_id=did,
            input_digest=synth_input_digest,
            source_commit=source_commit,
            delimiter_token=eff_token,
            data_blocks=data_blocks,
            staged_input_paths=staged_paths,
            variables={
                "as_of": as_of,
                "budget_summary": synth.budget_summary_text(),
            },
            runner=synth.runner,
            repo_root=repo,
            template_dir=template_dir,
            budget=synth.budget,
        )
        pfname = f"{did}-{stage_name}-{synth.label}.md"
        _synth_state.atomic_write_text(comp / "prompts" / pfname, rendered.text)

        synth_timeout: Optional[float] = None
        if wall_clock is not None:
            rem_s = wall_clock.remaining_seconds()
            if rem_s is not None:
                synth_timeout = max(0.05, rem_s)

        req = _synth_dispatch.DispatchRequest(
            run_id=eff_run_id,
            dispatch_id=did,
            stage=stage_name,
            participant=synth.label,
            runner=synth.runner,
            model=synth.model_id,
            source_commit=source_commit,
            input_digest=synth_input_digest,
            prompt_text=rendered.text,
            input_files=dict(blind_packet.files),
            profile=synth.profile,
            variant=synth.variant,
            agent=synth.agent,
            prompt_filename=pfname,
            retry_budget=retry_budget,
            dispatch_timeout=synth_timeout,
        )
        pending_requests.append((synth, req))

    state_lock = threading.Lock()
    stop_queuing = threading.Event()
    published_by_label: Dict[str, AlternativeSynthesis] = dict(existing_by_label)
    failed_synthesizers: Dict[str, Dict[str, Any]] = {}
    interrupted_flag = False
    capped_flag = False
    stop_waiting_reason: Optional[str] = None
    stop_run_state: Optional[str] = None
    sup_map = dict(supersedes_by_participant or {})

    def _run_one(
        synth: _synth_loops.ParticipantHandle,
        req: _synth_dispatch.DispatchRequest,
    ) -> None:
        nonlocal interrupted_flag, capped_flag, stop_waiting_reason, stop_run_state
        if stop_queuing.is_set() or (
            interrupt_controller is not None and interrupt_controller.interrupted
        ):
            with state_lock:
                if (
                    interrupt_controller is not None
                    and interrupt_controller.interrupted
                ):
                    interrupted_flag = True
                    stop_run_state = stop_run_state or "interrupted"
            return
        if _synth_state.read_cancel_request(rdir) is not None:
            stop_queuing.set()
            return
        if wall_clock is not None and wall_clock.is_exceeded():
            stop_queuing.set()
            with state_lock:
                capped_flag = True
                stop_run_state = "capped"
                stop_waiting_reason = "max-seconds"
            return

        last_prov_result: List[ProvenanceCheckResult] = []
        last_prov_error: List[SynthSynthesisError] = []

        def _prov_validator(
            outcome: _synth_outcome.ValidatedOutcome,
            _req: _synth_dispatch.DispatchRequest,
            _outbox: Path,
        ) -> None:
            merged_doc = (
                outcome.documents[0].publishable_text if outcome.documents else ""
            )
            try:
                res = validate_synthesis_provenance(
                    matrix=outcome.matrix or (),
                    merged_text=merged_doc,
                    coverage=outcome.coverage,
                    label_map=label_map,
                    obligation_ids=ob_ids,
                    conflicts=outcome.conflicts,
                    kind=kind,
                    distinct_models=distinct_models,
                    total_candidates=total_candidates,
                    raise_on_error=True,
                )
            except SynthSynthesisError as exc:
                last_prov_error.clear()
                last_prov_error.append(exc)
                raise
            last_prov_result.clear()
            last_prov_result.append(res)

        dres = _synth_dispatch.run_dispatch(
            repo,
            rdir,
            req,
            companion_dir=comp,
            dispatch_counter=dispatch_counter,
            subprocess_launcher=subprocess_launcher,
            oc_export_launcher=oc_export_launcher,
            clock_fn=clock_fn,
            sleep_fn=sleep_fn,
            start_token_fn=start_token_fn,
            post_outcome_validator=_prov_validator,
            interrupt_controller=interrupt_controller,
            install_sigint_handler=False,
            state_lock=state_lock,
        )

        if dres.status == "interrupted" or (
            interrupt_controller is not None and interrupt_controller.interrupted
        ):
            stop_queuing.set()
            with state_lock:
                interrupted_flag = True
                stop_run_state = "interrupted"
                stop_waiting_reason = "sigint"
            return

        if dres.status == "capped" or dres.run_state == "capped":
            stop_queuing.set()
            with state_lock:
                capped_flag = True
                stop_run_state = "capped"
                stop_waiting_reason = dres.waiting_reason or "max-dispatches"
            return

        if dres.waiting_reason in ("leak-detected", "identity-mismatch"):
            stop_queuing.set()
            with state_lock:
                stop_run_state = "waiting-for-human"
                stop_waiting_reason = dres.waiting_reason
                failed_synthesizers[synth.label] = {
                    "participant": synth.label,
                    "dispatch_id": req.dispatch_id,
                    "status": dres.status,
                    "failure_class": dres.failure_class or dres.waiting_reason,
                    "waiting_reason": dres.waiting_reason,
                }
            return

        if not dres.ok or dres.outcome is None or not dres.outcome.documents:
            err_msg = (
                last_prov_error[0].message
                if (dres.failure_class == "provenance-invalid" and last_prov_error)
                else f"alternative synthesis dispatch {req.dispatch_id} failed ({dres.status}/{dres.failure_class})"
            )
            with state_lock:
                failed_synthesizers[synth.label] = {
                    "participant": synth.label,
                    "dispatch_id": req.dispatch_id,
                    "status": dres.status,
                    "failure_class": dres.failure_class
                    or dres.status
                    or "stage-failed",
                    "error": err_msg,
                    "attempts": dres.attempts,
                }
            return

        outcome = dres.outcome
        merged_body = outcome.documents[0].publishable_text
        raw_matrix = list(outcome.matrix or [])
        prov_result = (
            last_prov_result[0]
            if last_prov_result
            else validate_synthesis_provenance(
                matrix=raw_matrix,
                merged_text=merged_body,
                coverage=outcome.coverage,
                label_map=label_map,
                obligation_ids=ob_ids,
                conflicts=outcome.conflicts,
                kind=kind,
                distinct_models=distinct_models,
                total_candidates=total_candidates,
                raise_on_error=True,
            )
        )
        restored_matrix = restore_matrix_identities(raw_matrix, label_map)
        draft_matrix_md = render_matrix_markdown(
            restored_matrix=restored_matrix,
            conflicts=prov_result.all_conflicts,
            label_map=label_map,
            coverage=outcome.coverage,
            obligation_ids=ob_ids,
            run_id=eff_run_id,
            model_diversity=diversity_str,
            same_model_warnings=prov_result.same_model_warnings,
        )

        obs_model = (
            dres.observed.get("model") if isinstance(dres.observed, Mapping) else None
        )
        obs_variant = (
            dres.observed.get("variant") if isinstance(dres.observed, Mapping) else None
        )
        eff_id_class = dres.identity_class or synth.identity_class
        alt_slug = base_slug[:48].rstrip("-")

        with state_lock:
            try:
                alt_pub = _synth_state.publish_research_record(
                    repo,
                    rdir,
                    set_id=set_id,
                    kind="source-draft",
                    slug=alt_slug,
                    summary=f"Alternative synthesis by {synth.label}",
                    body=merged_body,
                    run_role="alternative-synthesis",
                    run_kind=kind,
                    participant=synth.label,
                    ace=synth.effective_ace,
                    model=synth.model_token,
                    identity_class=eff_id_class,
                    isolation=synth.effective_isolation,
                    assurance=mode,
                    supersedes=sup_map.get(synth.label),
                    date_str=date_str,
                    companion_dir=comp,
                    target_status="active",
                    actor_model=obs_model or synth.model_id,
                    actor_variant=obs_variant or synth.variant,
                    run_id=eff_run_id,
                )
            except _synth_state.SynthStateError as exc:
                if exc.code == "leak-detected":
                    stop_queuing.set()
                    stop_run_state = "waiting-for-human"
                    stop_waiting_reason = "leak-detected"
                    failed_synthesizers[synth.label] = {
                        "participant": synth.label,
                        "dispatch_id": req.dispatch_id,
                        "status": "failed",
                        "failure_class": "leak-detected",
                        "waiting_reason": "leak-detected",
                        "error": exc.message,
                    }
                    return
                raise

            alt_dir = comp / "alternatives"
            alt_dir.mkdir(parents=True, exist_ok=True)
            mat_json_path = alt_dir / f"{alt_pub.id6}-matrix.json"
            mat_md_path = alt_dir / f"{alt_pub.id6}-matrix.md"

            alt_obj = AlternativeSynthesis(
                id6=alt_pub.id6,
                participant=synth.label,
                dispatch_id=req.dispatch_id,
                merged_body=merged_body,
                coverage=dict(outcome.coverage)
                if outcome.coverage is not None
                else None,
                matrix=tuple(raw_matrix),
                restored_matrix=tuple(restored_matrix),
                conflicts=prov_result.all_conflicts,
                maintainer_conflicts=prov_result.maintainer_conflicts,
                same_model_warnings=prov_result.same_model_warnings,
                model_diversity=diversity_str,
                distinct_models=distinct_models,
                total_candidates=total_candidates,
                ace=synth.effective_ace,
                model_token=synth.model_token,
                model_id=synth.model_id,
                identity_class=eff_id_class,
                isolation=synth.effective_isolation,
                record=alt_pub,
                matrix_json_path=mat_json_path,
                matrix_md_path=mat_md_path,
                filename=Path(alt_pub.rel_path).name,
                dispatch_attempts=dres.attempts,
            )
            _synth_state.atomic_write_json(
                mat_json_path, alt_obj.to_archive_matrix_dict()
            )
            _synth_state.atomic_write_text(mat_md_path, draft_matrix_md)
            published_by_label[synth.label] = alt_obj
            if on_alternative_published is not None:
                on_alternative_published(alt_obj)

    if concurrency == 1:
        for synth, req in pending_requests:
            if stop_queuing.is_set() or (
                interrupt_controller is not None and interrupt_controller.interrupted
            ):
                break
            _run_one(synth, req)
    else:
        with concurrent.futures.ThreadPoolExecutor(
            max_workers=concurrency, thread_name_prefix="aw-synth-altsyn"
        ) as pool:
            futs = [
                pool.submit(_run_one, synth, req) for synth, req in pending_requests
            ]
            for fut in concurrent.futures.as_completed(futs):
                fut.result()

    ordered_alts = tuple(
        published_by_label[s.label]
        for s in synthesizers
        if s.label in published_by_label
    )
    return MultiSynthesisResult(
        alternatives=ordered_alts,
        failed_synthesizers=failed_synthesizers,
        label_map=label_map,
        blind_packet_dir=blind_dir,
        model_diversity=diversity_str,
        distinct_models=distinct_models,
        total_candidates=total_candidates,
        interrupted=interrupted_flag,
        capped=capped_flag,
        waiting_reason=stop_waiting_reason,
        run_state=stop_run_state,
    )


def assign_selector_blind_labels(
    alternatives: Sequence[AlternativeSynthesis],
    *,
    run_id: str,
) -> BlindLabelMap:
    """Assign run-seeded deterministic random blind labels S-A, S-B, ... to alternative syntheses."""
    if len(alternatives) < 2:
        raise SynthSynthesisError(
            "invalid-sources",
            "selector blind labeling requires at least 2 alternative syntheses",
            exit_code=2,
        )
    seed = hashlib.sha256(
        f"aw-synth-selector-blind:{run_id}".encode("utf-8")
    ).hexdigest()
    rng = random.Random(seed)
    shuffled = list(alternatives)
    rng.shuffle(shuffled)

    ordered_labels: List[str] = []
    label_to_source: Dict[str, SynthesisSource] = {}
    doc_id_to_label: Dict[str, str] = {}
    rev0_digests: Dict[str, str] = {}

    for idx, alt in enumerate(shuffled):
        lbl = f"S-{_blind_letter_for_index(idx)}"
        body_sha = _synth_state.sha256_text(alt.merged_body)
        src = SynthesisSource(
            doc_id6=alt.id6,
            source_kind="candidate",
            revision=0,
            body=alt.merged_body,
            rev0_sha256=body_sha,
            participant_label=alt.participant,
            ace=alt.ace,
            model_token=alt.model_token,
            model_id=alt.model_id,
            identity_class=alt.identity_class,
            isolation=alt.isolation,
            independence="independent",
            filename=alt.filename,
        )
        ordered_labels.append(lbl)
        label_to_source[lbl] = src
        doc_id_to_label[alt.id6] = lbl
        rev0_digests[lbl] = body_sha

    return BlindLabelMap(
        run_id=run_id,
        seed=seed,
        ordered_labels=tuple(ordered_labels),
        label_to_source=label_to_source,
        doc_id_to_label=doc_id_to_label,
        rev0_digests=rev0_digests,
    )


def run_synthesis_selector(
    repo_root: Path,
    run_dir: Path,
    *,
    companion_dir: Path,
    set_id: str,
    base_slug: str,
    kind: str,  # "spec" | "research"
    alternatives: Sequence[AlternativeSynthesis],
    selector: _synth_loops.ParticipantHandle,
    permitted_budgets: Optional[Mapping[str, _synth_budget.ParticipantBudget]] = None,
    all_participants: Sequence[_synth_loops.ParticipantHandle] = (),
    brief_text: str,
    obligations: Sequence[Any],
    source_commit: str,
    mode: str = "thorough",
    date_str: Optional[str] = None,
    dispatch_counter: Optional[_synth_dispatch.DispatchCounter] = None,
    wall_clock: Optional[_synth_loops.ActiveWallClock] = None,
    dispatch_id_seq: Optional[_synth_loops.DispatchIdSequence] = None,
    retry_budget: int = 2,
    delimiter_token: Optional[str] = None,
    template_dir: Optional[Union[str, Path]] = None,
    subprocess_launcher: Optional[_synth_dispatch.ProcessLauncher] = None,
    oc_export_launcher: Optional[Callable[..., Any]] = None,
    clock_fn: Optional[_synth_dispatch.ClockFn] = None,
    sleep_fn: Optional[_synth_dispatch.SleepFn] = None,
    start_token_fn: Optional[_synth_dispatch.StartTokenFn] = None,
    interrupt_controller: Optional[_synth_dispatch.InterruptController] = None,
    install_sigint_handler: bool = False,
    run_id: Optional[str] = None,
) -> SelectionDecision:
    """Dispatch the blind select-synthesis selector over blind-labeled alternative syntheses (S-A, S-B, ...)."""
    repo = Path(repo_root)
    rdir = Path(run_dir)
    comp = Path(companion_dir)
    eff_run_id = run_id or rdir.name

    if len(alternatives) < 2:
        raise SynthSynthesisError(
            "invalid-sources",
            "run_synthesis_selector requires at least 2 alternative syntheses",
            exit_code=2,
        )

    eff_seq = (
        dispatch_id_seq
        if dispatch_id_seq is not None
        else _synth_loops.DispatchIdSequence(1)
    )
    eff_token = delimiter_token or _synth_templates.generate_delimiter_token()
    ob_text = _synth_loops._format_obligations_block(obligations)

    sel_label_map = assign_selector_blind_labels(alternatives, run_id=eff_run_id)
    sel_map_path = rdir / SELECTOR_LABEL_MAP_FILENAME
    _synth_state.atomic_write_json(sel_map_path, sel_label_map.to_private_json())

    alt_by_id6: Dict[str, AlternativeSynthesis] = {a.id6: a for a in alternatives}
    alt_by_blind: Dict[str, AlternativeSynthesis] = {
        lbl: alt_by_id6[sel_label_map.label_to_source[lbl].doc_id6]
        for lbl in sel_label_map.ordered_labels
    }
    alt_sources = [
        sel_label_map.label_to_source[lbl] for lbl in sel_label_map.ordered_labels
    ]
    participants_for_scrub = list(all_participants) or [selector]

    sel_did = eff_seq.next_id()
    blind_dir = rdir / "blind-packets" / sel_did
    blind_dir.mkdir(parents=True, exist_ok=True)

    files: Dict[str, str] = {}
    files["brief.md"] = scrub_blind_body(
        brief_text,
        sources=alt_sources,
        participants=participants_for_scrub,
        doc_id6_replacements=sel_label_map.doc_id_to_label,
    )
    files["obligations.md"] = scrub_blind_body(
        ob_text,
        sources=alt_sources,
        participants=participants_for_scrub,
        doc_id6_replacements=sel_label_map.doc_id_to_label,
    )

    alt_sections: List[str] = []
    manifest_entries: List[Dict[str, Any]] = []
    for s_lbl in sel_label_map.ordered_labels:
        src = sel_label_map.label_to_source[s_lbl]
        clean_alt_body = scrub_blind_body(
            src.body,
            sources=alt_sources,
            participants=participants_for_scrub,
            doc_id6_replacements=sel_label_map.doc_id_to_label,
        )
        afname = f"alternative-{s_lbl}.md"
        files[afname] = clean_alt_body
        alt_sections.append(f"#### Alternative {s_lbl}\n\n{clean_alt_body}")
        manifest_entries.append(
            {
                "label": s_lbl,
                "file": afname,
                "rev0_sha256": src.rev0_sha256,
            }
        )

    manifest = {
        "synth_schema": _synth_state.SYNTH_SCHEMA_VERSION,
        "alternatives": manifest_entries,
    }
    files["manifest.json"] = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    alternatives_text = "\n\n".join(alt_sections)
    files["alternatives.md"] = alternatives_text

    for rel_name, content in sorted(files.items()):
        _synth_state.atomic_write_text(blind_dir / rel_name, content)

    verify_blind_input_directory(
        blind_dir, sources=alt_sources, participants=participants_for_scrub
    )

    # Enforce unsplit context budget (37jip-mej96 R-54)
    budgets_map: Dict[str, _synth_budget.ParticipantBudget] = {}
    if permitted_budgets:
        budgets_map.update(permitted_budgets)
    elif selector.budget is not None:
        budgets_map[selector.label] = selector.budget

    combined_inline_bytes = sum(len(v.encode("utf-8")) for v in files.values())
    if budgets_map:
        _synth_loops.check_stage_context_budget(
            "select-synthesis",
            document_name=f"select-synthesis:{set_id}",
            prompt_bytes=len(files["brief.md"].encode("utf-8"))
            + len(files["obligations.md"].encode("utf-8")),
            inline_bytes=combined_inline_bytes,
            permitted_budgets=budgets_map,
            run_dir=rdir,
            companion_dir=comp,
            repo_root=repo,
            run_id=eff_run_id,
        )

    if wall_clock is not None and wall_clock.is_exceeded():
        _synth_state.append_event(
            rdir,
            "run-state-changed",
            {"state": "capped", "reason": "max-seconds", "stage": "select-synthesis"},
            run_id=eff_run_id,
            companion_dir=comp,
            repo_root=repo,
        )
        if (rdir / _synth_state.STATE_FILENAME).is_file():
            _synth_state.update_run_state_status(rdir, "capped", reason="max-seconds")
        raise SynthSynthesisError(
            "max-seconds",
            "active wall-clock limit reached before select-synthesis dispatch",
            exit_code=1,
        )

    sel_input_digest = _synth_loops._compute_input_digest(
        {
            "stage": "select-synthesis",
            "manifest": manifest,
            "brief_sha256": _synth_state.sha256_text(files["brief.md"]),
            "obligations_sha256": _synth_state.sha256_text(files["obligations.md"]),
        }
    )

    staged_paths: Optional[Dict[str, str]] = None
    if _synth_dispatch.normalize_runner_name(selector.runner) == "agy":
        prefix = _synth_templates.synth_inputs_dir_for(sel_did)
        staged_paths = {
            "brief": f"{prefix}brief.md",
            "obligations": f"{prefix}obligations.md",
            "alternatives": f"{prefix}alternatives.md",
        }

    rendered_sel = _synth_templates.render_prompt(
        "select-synthesis",
        run_id=eff_run_id,
        dispatch_id=sel_did,
        input_digest=sel_input_digest,
        source_commit=source_commit,
        delimiter_token=eff_token,
        data_blocks={
            "brief": files["brief.md"],
            "obligations": files["obligations.md"],
            "alternatives": alternatives_text,
        },
        staged_input_paths=staged_paths,
        variables={
            "budget_summary": selector.budget_summary_text(),
        },
        runner=selector.runner,
        repo_root=repo,
        template_dir=template_dir,
        budget=selector.budget,
    )
    pfname = f"{sel_did}-select-synthesis-{selector.label}.md"
    _synth_state.atomic_write_text(comp / "prompts" / pfname, rendered_sel.text)

    valid_labels: Set[str] = set(sel_label_map.ordered_labels)
    alt_anchors_by_blind: Dict[str, Set[str]] = {
        lbl: extract_markdown_anchors(alt.merged_body)
        for lbl, alt in alt_by_blind.items()
    }
    alt_norm_bodies_by_blind: Dict[str, str] = {
        lbl: normalize_quote(strip_yaml_frontmatter(alt.merged_body))
        for lbl, alt in alt_by_blind.items()
    }
    last_sel_error: List[SynthSynthesisError] = []

    def _selector_post_validator(
        outcome: _synth_outcome.ValidatedOutcome,
        _req: _synth_dispatch.DispatchRequest,
        _outbox: Path,
    ) -> None:
        sel_payload = outcome.selection
        defects: List[ProvenanceDefect] = []
        if not isinstance(sel_payload, Mapping):
            defects.append(
                ProvenanceDefect(
                    code="selection-missing",
                    message="select-synthesis outcome is missing 'selection' payload",
                )
            )
        else:
            chosen_lbl = sel_payload.get("selected")
            needs_val = sel_payload.get("needs")
            if chosen_lbl is None:
                if needs_val != "maintainer":
                    defects.append(
                        ProvenanceDefect(
                            code="selection-invalid",
                            message="selection.selected is null without needs == 'maintainer'",
                        )
                    )
            elif str(chosen_lbl) not in valid_labels:
                defects.append(
                    ProvenanceDefect(
                        code="selection-unknown-label",
                        message=(
                            f"selection.selected {chosen_lbl!r} is not a valid blind label "
                            f"(expected one of {sorted(valid_labels)})"
                        ),
                    )
                )

            rec_lbl = sel_payload.get("recommendation")
            if rec_lbl is not None and str(rec_lbl) not in valid_labels:
                defects.append(
                    ProvenanceDefect(
                        code="recommendation-unknown-label",
                        message=(
                            f"selection.recommendation {rec_lbl!r} is not a valid blind label "
                            f"(expected one of {sorted(valid_labels)})"
                        ),
                    )
                )

            raw_notes = sel_payload.get("unselected_notes") or []
            for n_idx, note in enumerate(raw_notes):
                if not isinstance(note, Mapping):
                    continue
                n_lbl = str(note.get("label") or "").strip()
                if n_lbl not in valid_labels:
                    defects.append(
                        ProvenanceDefect(
                            code="unselected-note-unknown-label",
                            message=(
                                f"unselected_notes[{n_idx}].label {n_lbl!r} is not a valid blind label"
                            ),
                            source=n_lbl,
                        )
                    )
                    continue
                if chosen_lbl is not None and n_lbl == str(chosen_lbl):
                    defects.append(
                        ProvenanceDefect(
                            code="unselected-note-names-selected",
                            message=(
                                f"unselected_notes[{n_idx}].label {n_lbl!r} names the selected "
                                "alternative rather than an unselected alternative"
                            ),
                            source=n_lbl,
                        )
                    )
                    continue
                raw_anc = note.get("anchor")
                if raw_anc is not None:
                    norm_anc = normalize_anchor(str(raw_anc))
                    if norm_anc not in alt_anchors_by_blind.get(n_lbl, set()):
                        defects.append(
                            ProvenanceDefect(
                                code="unselected-note-anchor-not-found",
                                message=(
                                    f"unselected_notes[{n_idx}].anchor {raw_anc!r} does not exist "
                                    f"in alternative {n_lbl}"
                                ),
                                source=n_lbl,
                            )
                        )
                raw_q = note.get("quote")
                if raw_q is not None:
                    norm_q = normalize_quote(str(raw_q))
                    if len(norm_q) > MAX_QUOTE_CHARS:
                        defects.append(
                            ProvenanceDefect(
                                code="unselected-note-quote-too-long",
                                message=(
                                    f"unselected_notes[{n_idx}].quote is {len(norm_q)} chars "
                                    f"(max {MAX_QUOTE_CHARS})"
                                ),
                                source=n_lbl,
                            )
                        )
                    elif norm_q not in alt_norm_bodies_by_blind.get(n_lbl, ""):
                        defects.append(
                            ProvenanceDefect(
                                code="unselected-note-quote-not-found",
                                message=(
                                    f"unselected_notes[{n_idx}].quote {norm_q!r} does not occur "
                                    f"verbatim in alternative {n_lbl}"
                                ),
                                source=n_lbl,
                            )
                        )

        if defects:
            summary = "; ".join(f"[{d.code}] {d.message}" for d in defects)
            err = SynthSynthesisError(
                "provenance-invalid",
                f"select-synthesis provenance failed with {len(defects)} defect(s): {summary}",
                exit_code=2,
                detail={
                    "defect_count": len(defects),
                    "defects": [d.to_dict() for d in defects],
                },
            )
            last_sel_error.clear()
            last_sel_error.append(err)
            raise err

    sel_timeout: Optional[float] = None
    if wall_clock is not None:
        rem_s = wall_clock.remaining_seconds()
        if rem_s is not None:
            sel_timeout = max(0.05, rem_s)

    sel_req = _synth_dispatch.DispatchRequest(
        run_id=eff_run_id,
        dispatch_id=sel_did,
        stage="select-synthesis",
        participant=selector.label,
        runner=selector.runner,
        model=selector.model_id,
        source_commit=source_commit,
        input_digest=sel_input_digest,
        prompt_text=rendered_sel.text,
        input_files=dict(files),
        profile=selector.profile,
        variant=selector.variant,
        agent=selector.agent,
        prompt_filename=pfname,
        retry_budget=retry_budget,
        dispatch_timeout=sel_timeout,
    )
    sel_res = _synth_dispatch.run_dispatch(
        repo,
        rdir,
        sel_req,
        companion_dir=comp,
        dispatch_counter=dispatch_counter,
        subprocess_launcher=subprocess_launcher,
        oc_export_launcher=oc_export_launcher,
        clock_fn=clock_fn,
        sleep_fn=sleep_fn,
        start_token_fn=start_token_fn,
        post_outcome_validator=_selector_post_validator,
        interrupt_controller=interrupt_controller,
        install_sigint_handler=install_sigint_handler,
    )

    if not sel_res.ok or sel_res.outcome is None or sel_res.outcome.selection is None:
        if sel_res.failure_class == "provenance-invalid" and last_sel_error:
            raise last_sel_error[0]
        if sel_res.status == "interrupted" or (
            interrupt_controller is not None and interrupt_controller.interrupted
        ):
            raise SynthSynthesisError(
                "interrupted",
                f"select-synthesis dispatch {sel_did} interrupted",
                exit_code=1,
            )
        if sel_res.status == "capped" or sel_res.run_state == "capped":
            raise SynthSynthesisError(
                sel_res.waiting_reason or "max-dispatches",
                f"select-synthesis dispatch {sel_did} reached cap",
                exit_code=1,
            )
        if sel_res.waiting_reason in ("leak-detected", "identity-mismatch"):
            raise SynthSynthesisError(
                sel_res.waiting_reason,
                f"select-synthesis dispatch {sel_did} stopped with {sel_res.waiting_reason}",
                exit_code=1,
            )
        if wall_clock is not None and wall_clock.is_exceeded():
            _synth_state.append_event(
                rdir,
                "run-state-changed",
                {
                    "state": "capped",
                    "reason": "max-seconds",
                    "stage": "select-synthesis",
                },
                run_id=eff_run_id,
                companion_dir=comp,
                repo_root=repo,
            )
            if (rdir / _synth_state.STATE_FILENAME).is_file():
                _synth_state.update_run_state_status(
                    rdir, "capped", reason="max-seconds"
                )
            raise SynthSynthesisError(
                "max-seconds",
                f"active wall-clock limit reached during select-synthesis dispatch {sel_did}",
                exit_code=1,
            )
        raise SynthSynthesisError(
            sel_res.failure_class or sel_res.status or "selector-failed",
            f"select-synthesis dispatch {sel_did} failed ({sel_res.status}/{sel_res.failure_class})",
            exit_code=1,
            detail={
                "dispatch_id": sel_did,
                "attempts": sel_res.attempts,
                "failure_class": sel_res.failure_class,
                "status": sel_res.status,
            },
        )

    sel_payload = sel_res.outcome.selection
    chosen_blind = sel_payload.get("selected")
    chosen_alt: Optional[AlternativeSynthesis] = (
        alt_by_blind.get(str(chosen_blind)) if chosen_blind is not None else None
    )
    rec_blind = sel_payload.get("recommendation")
    rec_alt: Optional[AlternativeSynthesis] = (
        alt_by_blind.get(str(rec_blind)) if rec_blind is not None else None
    )
    rationale = str(sel_payload.get("rationale") or "").strip()
    needs_val = sel_payload.get("needs")

    translated_notes: List[Dict[str, Any]] = []
    for raw_note in sel_payload.get("unselected_notes") or ():
        if not isinstance(raw_note, Mapping):
            continue
        n_lbl = str(raw_note.get("label") or "").strip()
        n_alt = alt_by_blind.get(n_lbl)
        translated_notes.append(
            {
                "blind_label": n_lbl,
                "id6": n_alt.id6 if n_alt is not None else None,
                "participant": n_alt.participant if n_alt is not None else None,
                "topic": raw_note.get("topic"),
                "quote": raw_note.get("quote"),
                "anchor": raw_note.get("anchor"),
                "rationale": raw_note.get("rationale"),
            }
        )

    # Render and publish the selector's rationale as a tracked assessment record
    ass_lines: List[str] = [
        f"# Synthesis Selection Assessment ({eff_run_id})",
        "",
        f"- Selector participant: `{selector.label}`",
        f"- Dispatch: `{sel_did}`",
    ]
    if chosen_alt is not None:
        ass_lines.append(
            f"- Selected alternative: `{chosen_alt.id6}` (participant `{chosen_alt.participant}`, blind label `{chosen_blind}`)"
        )
    else:
        ass_lines.append("- Selected alternative: none (escalated to maintainer)")
    if rec_alt is not None:
        ass_lines.append(
            f"- Recommendation: `{rec_alt.id6}` (participant `{rec_alt.participant}`, blind label `{rec_blind}`)"
        )
    ass_lines.extend(["", "## Selection Rationale", "", rationale, ""])
    if translated_notes:
        ass_lines.extend(["## Unselected Alternative Notes", ""])
        for tn in translated_notes:
            ass_lines.append(
                f"- `{tn.get('id6') or tn.get('blind_label')}` "
                f"({tn.get('participant') or '-'}, blind `{tn.get('blind_label')}`): "
                f"{tn.get('rationale') or ''}"
            )
        ass_lines.append("")

    obs_model = (
        sel_res.observed.get("model") if isinstance(sel_res.observed, Mapping) else None
    )
    obs_variant = (
        sel_res.observed.get("variant")
        if isinstance(sel_res.observed, Mapping)
        else None
    )
    eff_sel_id_class = sel_res.identity_class or selector.identity_class
    sel_slug = f"{base_slug}-select"
    if len(sel_slug) > 48:
        sel_slug = sel_slug[:48].rstrip("-")

    ass_pub = _synth_state.publish_research_record(
        repo,
        rdir,
        set_id=set_id,
        kind="assessment",
        slug=sel_slug,
        summary=f"Blind synthesis selection assessment by {selector.label}",
        body="\n".join(ass_lines).rstrip() + "\n",
        run_role="assessment",
        run_kind=kind,
        participant=selector.label,
        ace=selector.effective_ace,
        model=selector.model_token,
        identity_class=eff_sel_id_class,
        isolation=selector.effective_isolation,
        assurance=mode,
        assessment_subject=chosen_alt.id6 if chosen_alt is not None else None,
        date_str=date_str,
        companion_dir=comp,
        target_status="active",
        actor_model=obs_model or selector.model_id,
        actor_variant=obs_variant or selector.variant,
        run_id=eff_run_id,
    )

    return SelectionDecision(
        selected_id6=chosen_alt.id6 if chosen_alt is not None else None,
        selected_participant=(
            chosen_alt.participant if chosen_alt is not None else None
        ),
        selected_blind_label=str(chosen_blind) if chosen_blind is not None else None,
        rationale=rationale,
        mode="selector",
        needs=str(needs_val) if needs_val is not None else None,
        recommendation_blind_label=str(rec_blind) if rec_blind is not None else None,
        recommendation_id6=rec_alt.id6 if rec_alt is not None else None,
        unselected_notes=tuple(translated_notes),
        selector_label=selector.label,
        selector_ace=selector.effective_ace,
        selector_model_token=selector.model_token,
        selector_identity_class=eff_sel_id_class,
        selector_isolation=selector.effective_isolation,
        assessment_record=ass_pub,
        assessment_id6=ass_pub.id6,
        dispatch_id=sel_did,
        dispatch_attempts=sel_res.attempts,
        selector_label_map_path=sel_map_path,
        blind_packet_dir=blind_dir,
    )


def attach_unselected_syntheses_to_matrix(
    restored_matrix: Sequence[Mapping[str, Any]],
    *,
    selected: AlternativeSynthesis,
    unselected: Sequence[AlternativeSynthesis],
    selection_decision: Optional[SelectionDecision] = None,
    fallback_rationale: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Deterministically attach every unselected synthesis as a candidate-level source row.

    Enforces 37jip-mej96 R-44 and backlog 12sej-sef30 invariants:
    - Allocates non-colliding M-<n> row IDs strictly above the highest existing row ID;
    - Records every unselected synthesis strictly with origin='alternative-synthesis',
      relation='conflict', disposition='rejected', and target=None;
    - Never merges unselected synthesis text into the selected synthesis body;
    - Falls back deterministically to the first heading anchor and a verbatim <=200-char
      whitespace-normalized quote when unselected_notes omits an alternative or quote/anchor.
    """
    rows: List[Dict[str, Any]] = [copy.deepcopy(dict(r)) for r in restored_matrix]
    max_num = 0
    for row in rows:
        rid = str(row.get("id") or "").strip()
        m = re.match(r"^M-([1-9][0-9]*)$", rid)
        if m:
            max_num = max(max_num, int(m.group(1)))

    notes_by_id6: Dict[str, Mapping[str, Any]] = {}
    notes_by_participant: Dict[str, Mapping[str, Any]] = {}
    if selection_decision is not None:
        for note in selection_decision.unselected_notes:
            if not isinstance(note, Mapping):
                continue
            nid = note.get("id6")
            if isinstance(nid, str) and nid.strip():
                notes_by_id6[nid.strip()] = note
            npart = note.get("participant")
            if isinstance(npart, str) and npart.strip():
                notes_by_participant[npart.strip()] = note

    overall_rationale = (
        selection_decision.rationale.strip()
        if (selection_decision is not None and selection_decision.rationale.strip())
        else ""
    )
    clean_fallback = (fallback_rationale or "").strip()

    for alt in unselected:
        if alt.id6 == selected.id6:
            continue
        max_num += 1
        row_id = f"M-{max_num}"
        note = notes_by_id6.get(alt.id6) or notes_by_participant.get(alt.participant)

        alt_anchors = extract_markdown_anchors(alt.merged_body)
        alt_norm_body = normalize_quote(strip_yaml_frontmatter(alt.merged_body))

        anchor = ""
        if note is not None and isinstance(note.get("anchor"), str):
            cand_anc = normalize_anchor(str(note["anchor"]))
            if cand_anc and cand_anc in alt_anchors:
                anchor = cand_anc
        if not anchor:
            anchor = _first_markdown_heading_anchor(alt.merged_body)

        quote = ""
        if note is not None and isinstance(note.get("quote"), str):
            cand_q = normalize_quote(str(note["quote"]))
            if cand_q and len(cand_q) <= MAX_QUOTE_CHARS and cand_q in alt_norm_body:
                quote = cand_q
        if not quote:
            quote = _deterministic_verbatim_quote(alt.merged_body) or alt.id6

        note_rationale = (
            str(note.get("rationale") or "").strip() if note is not None else ""
        )
        rationale = (
            note_rationale
            or overall_rationale
            or clean_fallback
            or f"Alternative synthesis {alt.id6} ({alt.participant}) was not selected."
        )
        note_topic = str(note.get("topic") or "").strip() if note is not None else ""
        topic = note_topic or f"Alternative synthesis {alt.id6} ({alt.participant})"

        rows.append(
            {
                "id": row_id,
                "topic": topic,
                "sources": [
                    {
                        "ref": f"{alt.id6}@r0{anchor}",
                        "quote": quote,
                    }
                ],
                "relation": "conflict",
                "disposition": "rejected",
                "target": None,
                "origin": "alternative-synthesis",
                "rationale": rationale,
                "conflict": None,
            }
        )

    return rows


# ==================================================================================================
# 6. Thorough-mode Verify Dispatch (R-41, R-48, R-54, R-56)
# ==================================================================================================


def _has_verify_already_run(run_dir: Path) -> bool:
    """Check events.jsonl to enforce AT MOST ONE verify dispatch per run (R-48)."""
    valid, records, _err = _synth_state.verify_event_log(
        Path(run_dir) / _synth_state.EVENTS_FILENAME
    )
    if not valid:
        return False
    for rec in records:
        if rec.get("event") == "verify-completed":
            return True
    return False


def run_verify_dispatch(
    repo_root: Path,
    run_dir: Path,
    *,
    companion_dir: Path,
    set_id: str,
    base_slug: str,
    working_doc_id6: str,
    working_doc_kind: str,  # "spec" | "research"
    working_doc_body: str,
    working_doc_revision: int,
    working_doc_coverage: Optional[Mapping[str, Any]],
    matrix_body: str,
    label_map: BlindLabelMap,
    verify_participant: _synth_loops.ParticipantHandle,
    synth_refine_reviewer_label: Optional[str],
    synth_refine_assessment_id6: Optional[str],
    synth_refine_assessment_rounds: Optional[Sequence[Mapping[str, Any]]] = None,
    synth_refine_loop_outcome: str,
    synth_refine_iterations: int,
    synth_refine_cap: int,
    brief_text: str,
    brief_path: str = "brief.md",
    obligations: Sequence[Any],
    source_commit: str,
    all_participants: Sequence[_synth_loops.ParticipantHandle] = (),
    permitted_budgets: Optional[Mapping[str, _synth_budget.ParticipantBudget]] = None,
    claims_text: Optional[str] = None,
    verify_already_ran: bool = False,
    deterministic_check_fn: Optional[_synth_loops.DeterministicCheckFn] = None,
    ledger: Optional[_synth_loops.FindingsLedger] = None,
    dispatch_counter: Optional[_synth_dispatch.DispatchCounter] = None,
    wall_clock: Optional[_synth_loops.ActiveWallClock] = None,
    dispatch_id_seq: Optional[_synth_loops.DispatchIdSequence] = None,
    retry_budget: int = 2,
    delimiter_token: Optional[str] = None,
    template_dir: Optional[Union[str, Path]] = None,
    subprocess_launcher: Optional[_synth_dispatch.ProcessLauncher] = None,
    oc_export_launcher: Optional[Callable[..., Any]] = None,
    clock_fn: Optional[_synth_dispatch.ClockFn] = None,
    sleep_fn: Optional[_synth_dispatch.SleepFn] = None,
    start_token_fn: Optional[_synth_dispatch.StartTokenFn] = None,
    interrupt_controller: Optional[_synth_dispatch.InterruptController] = None,
    install_sigint_handler: bool = False,
    run_id: Optional[str] = None,
) -> VerifyResult:
    """Execute the single thorough-mode verify dispatch (R-48).

    - Enforces AT MOST ONE verify dispatch per run (checks flag + ``events.jsonl``);
    - Uses the identical R-41 blind-packet builder (brief, blind candidates, blind matrix,
      working document) verified leak-free before launch;
    - Appends findings into the synthesis assessment when ``verify`` and ``synth-refine``
      share a participant, otherwise publishes a separate verify assessment with the verify
      participant's D177 facets;
    - Reopens ``synth-refine`` when material verify findings are reported and both
      ``synth_refine_iterations < synth_refine_cap`` and global budgets allow (otherwise
      marks the loop outcome ``capped-open`` with Section 6.4.3 diagnostics);
    - Upgrades ``capped-unverified`` to ``converged`` when verify reports zero material
      findings on the latest revision and R-34 (c) deterministic checks pass.
    """
    repo = Path(repo_root)
    rdir = Path(run_dir)
    comp = Path(companion_dir)
    eff_run_id = run_id or rdir.name

    if verify_already_ran or _has_verify_already_run(rdir):
        return VerifyResult(
            ran=False,
            already_ran=True,
            dispatch_id=None,
            assessment_id6=synth_refine_assessment_id6,
            appended_to_synth_assessment=False,
            findings=(),
            open_material_findings=(),
            citation_verdicts=None,
            blind_packet_dir=None,
            reopen_synth_refine=False,
            final_loop_outcome=synth_refine_loop_outcome,
        )

    if wall_clock is not None and wall_clock.is_exceeded():
        _synth_state.append_event(
            rdir,
            "run-state-changed",
            {"state": "capped", "reason": "max-seconds", "stage": "verify"},
            run_id=eff_run_id,
            companion_dir=comp,
            repo_root=repo,
        )
        if (rdir / _synth_state.STATE_FILENAME).is_file():
            _synth_state.update_run_state_status(rdir, "capped", reason="max-seconds")
        return VerifyResult(
            ran=False,
            already_ran=False,
            dispatch_id=None,
            assessment_id6=synth_refine_assessment_id6,
            appended_to_synth_assessment=False,
            findings=(),
            open_material_findings=(),
            citation_verdicts=None,
            blind_packet_dir=None,
            reopen_synth_refine=False,
            final_loop_outcome=synth_refine_loop_outcome,
            run_state="capped",
            stop_reason="max-seconds",
        )

    eff_ledger = (
        ledger
        if ledger is not None
        else _synth_loops.FindingsLedger.load(comp, run_id=eff_run_id)
    )
    eff_seq = (
        dispatch_id_seq
        if dispatch_id_seq is not None
        else _synth_loops.DispatchIdSequence(1)
    )
    eff_token = delimiter_token or _synth_templates.generate_delimiter_token()
    ob_ids = _synth_loops._extract_obligation_ids(obligations)
    ob_text = _synth_loops._format_obligations_block(obligations)

    verify_did = eff_seq.next_id()
    blind_dir = rdir / "blind-packets" / verify_did
    participants_for_scrub = list(all_participants) or [verify_participant]
    blind_packet = build_blind_input_packet(
        blind_dir,
        label_map=label_map,
        brief_text=brief_text,
        obligations_text=ob_text,
        participants=participants_for_scrub,
        matrix_text=matrix_body,
        working_doc_text=working_doc_body,
        claims_text=claims_text,
    )

    # Never split verify (R-54, R-56)
    budgets_map: Dict[str, _synth_budget.ParticipantBudget] = {}
    if permitted_budgets:
        budgets_map.update(permitted_budgets)
    elif verify_participant.budget is not None:
        budgets_map[verify_participant.label] = verify_participant.budget

    if budgets_map:
        combined_inline = sum(
            len(v.encode("utf-8")) for v in blind_packet.files.values()
        )
        _synth_loops.check_stage_context_budget(
            "verify",
            document_name=f"verify:{working_doc_id6}",
            prompt_bytes=len(brief_text.encode("utf-8")) + len(ob_text.encode("utf-8")),
            inline_bytes=combined_inline,
            permitted_budgets=budgets_map,
            run_dir=rdir,
            companion_dir=comp,
            repo_root=repo,
            run_id=eff_run_id,
        )

    verify_input_digest = _synth_loops._compute_input_digest(
        {
            "stage": "verify",
            "doc_id6": working_doc_id6,
            "revision": working_doc_revision,
            "working_sha256": _synth_state.sha256_text(
                blind_packet.files["working-document.md"]
            ),
            "matrix_sha256": _synth_state.sha256_text(blind_packet.files["matrix.md"]),
        }
    )

    verify_staged: Optional[Dict[str, str]] = None
    if _synth_dispatch.normalize_runner_name(verify_participant.runner) == "agy":
        prefix = _synth_templates.synth_inputs_dir_for(verify_did)
        verify_staged = {
            "brief": f"{prefix}brief.md",
            "obligations": f"{prefix}obligations.md",
            "candidates": f"{prefix}manifest.json",
            "matrix": f"{prefix}matrix.md",
            "document": f"{prefix}working-document.md",
            "claims": (
                f"{prefix}claims.json"
                if "claims.json" in blind_packet.files
                else f"{prefix}manifest.json"
            ),
        }

    rendered_verify = _synth_templates.render_prompt(
        "verify",
        run_id=eff_run_id,
        dispatch_id=verify_did,
        input_digest=verify_input_digest,
        source_commit=source_commit,
        delimiter_token=eff_token,
        data_blocks={
            "brief": blind_packet.files["brief.md"],
            "obligations": blind_packet.files["obligations.md"],
            "candidates": blind_packet.candidates_text,
            "matrix": blind_packet.files["matrix.md"],
            "document": blind_packet.files["working-document.md"],
            "claims": blind_packet.files.get("claims.json") or "(none)",
        },
        staged_input_paths=verify_staged,
        variables={
            "subject": working_doc_id6,
            "subject_revision": working_doc_revision,
            "budget_summary": verify_participant.budget_summary_text(),
        },
        runner=verify_participant.runner,
        repo_root=repo,
        template_dir=template_dir,
        budget=verify_participant.budget,
    )
    _synth_state.atomic_write_text(
        comp / "prompts" / f"{verify_did}-verify-{verify_participant.label}.md",
        rendered_verify.text,
    )

    verify_timeout: Optional[float] = None
    if wall_clock is not None:
        rem_s = wall_clock.remaining_seconds()
        if rem_s is not None:
            verify_timeout = max(0.05, rem_s)

    verify_req = _synth_dispatch.DispatchRequest(
        run_id=eff_run_id,
        dispatch_id=verify_did,
        stage="verify",
        participant=verify_participant.label,
        runner=verify_participant.runner,
        model=verify_participant.model_id,
        source_commit=source_commit,
        input_digest=verify_input_digest,
        prompt_text=rendered_verify.text,
        input_files=dict(blind_packet.files),
        profile=verify_participant.profile,
        variant=verify_participant.variant,
        agent=verify_participant.agent,
        id6=working_doc_id6,
        retry_budget=retry_budget,
        dispatch_timeout=verify_timeout,
    )
    verify_res = _synth_dispatch.run_dispatch(
        repo,
        rdir,
        verify_req,
        companion_dir=comp,
        dispatch_counter=dispatch_counter,
        subprocess_launcher=subprocess_launcher,
        oc_export_launcher=oc_export_launcher,
        clock_fn=clock_fn,
        sleep_fn=sleep_fn,
        start_token_fn=start_token_fn,
        interrupt_controller=interrupt_controller,
        install_sigint_handler=install_sigint_handler,
    )
    if not verify_res.ok or verify_res.outcome is None:
        raise SynthSynthesisError(
            verify_res.failure_class or verify_res.status or "verify-failed",
            f"verify dispatch {verify_did} failed ({verify_res.status}/{verify_res.failure_class})",
            exit_code=1,
            detail={"dispatch_id": verify_did, "status": verify_res.status},
        )

    outcome = verify_res.outcome
    new_findings, reopened_findings, _ = _synth_loops.merge_review_findings_into_ledger(
        eff_ledger,
        doc_id6=working_doc_id6,
        proposed_findings=outcome.findings,
        iteration=synth_refine_iterations + 1,
        actor=verify_participant.label,
        repo_root=repo,
    )
    eff_ledger.save(comp)

    all_verify_findings = new_findings + reopened_findings
    material_verify = [
        f
        for f in all_verify_findings
        if _synth_outcome.is_finding_material(str(f["severity"]), str(f["class"]), repo)
    ]

    # Publish / append verify assessment
    obs_model = (
        verify_res.observed.get("model")
        if isinstance(verify_res.observed, Mapping)
        else None
    )
    obs_variant = (
        verify_res.observed.get("variant")
        if isinstance(verify_res.observed, Mapping)
        else None
    )
    same_as_synth_reviewer = bool(
        synth_refine_assessment_id6
        and synth_refine_reviewer_label
        and verify_participant.label == synth_refine_reviewer_label
    )

    verify_round_entry = {
        "iteration": synth_refine_iterations + 1,
        "stage": "verify",
        "subject_revision": working_doc_revision,
        "findings": copy.deepcopy(all_verify_findings),
    }

    if same_as_synth_reviewer and synth_refine_assessment_id6 is not None:
        combined_rounds = list(synth_refine_assessment_rounds or ()) + [
            verify_round_entry
        ]
        assessment_id6, _ = _synth_loops._publish_or_update_assessment(
            repo,
            rdir,
            companion_dir=comp,
            set_id=set_id,
            base_slug=base_slug,
            doc_id6=working_doc_id6,
            reviewer=verify_participant,
            rounds=combined_rounds,
            existing_assessment_id6=synth_refine_assessment_id6,
            is_working_document=True,
            assurance="thorough",
            identity_class=verify_res.identity_class,
            observed_model=obs_model,
            observed_variant=obs_variant,
            run_id=eff_run_id,
        )
    else:
        verify_slug = f"{base_slug}-verify"
        if len(verify_slug) > 48:
            verify_slug = verify_slug[:48].rstrip("-")
        verify_body = _synth_loops.render_assessment_body(
            doc_id6=working_doc_id6,
            reviewer_label=verify_participant.label,
            rounds=[verify_round_entry],
            title=f"Verification Assessment of {working_doc_id6} by {verify_participant.label}",
        )
        pub = _synth_state.publish_research_record(
            repo,
            rdir,
            set_id=set_id,
            kind="assessment",
            slug=verify_slug,
            summary=f"Verify assessment of {working_doc_id6} by {verify_participant.label}",
            body=verify_body,
            run_role="assessment",
            participant=verify_participant.label,
            ace=verify_participant.effective_ace,
            model=verify_participant.model_token,
            identity_class=verify_res.identity_class
            or verify_participant.identity_class,
            isolation=verify_participant.effective_isolation,
            assurance="thorough",
            assessment_subject=working_doc_id6,
            companion_dir=comp,
            target_status="active",
            actor_model=obs_model,
            actor_variant=obs_variant,
            run_id=eff_run_id,
        )
        assessment_id6 = pub.id6

    # Record durable verify-completed event so verify can never run twice in the same run
    _synth_state.append_event(
        rdir,
        "verify-completed",
        {
            "dispatch_id": verify_did,
            "doc_id6": working_doc_id6,
            "revision": working_doc_revision,
            "assessment_id6": assessment_id6,
            "material_findings": len(material_verify),
        },
        run_id=eff_run_id,
        companion_dir=comp,
        repo_root=repo,
    )

    reopen = False
    final_outcome = synth_refine_loop_outcome
    promoted = False
    warning_block: Optional[str] = None
    next_cmds: Tuple[str, ...] = ()
    run_state_after: Optional[str] = None
    stop_reason_after: Optional[str] = None

    if material_verify:
        has_cap = synth_refine_iterations < synth_refine_cap
        has_dispatches = dispatch_counter is None or dispatch_counter.remaining > 0
        has_time = wall_clock is None or not wall_clock.is_exceeded()
        if has_cap and has_dispatches and has_time:
            reopen = True
            final_outcome = "open"
        else:
            final_outcome = "capped-open"
            all_open_mat = eff_ledger.open_material_for_doc(working_doc_id6, repo)
            warning_block, next_cmds = _synth_loops.format_capped_open_warning_block(
                doc_id6=working_doc_id6,
                doc_kind=working_doc_kind,
                is_working_document=True,
                cap=synth_refine_cap,
                open_material_findings=all_open_mat,
                run_id=eff_run_id,
                brief_path=brief_path,
            )
            if not has_dispatches:
                run_state_after = "capped"
                stop_reason_after = "max-dispatches"
            elif not has_time:
                run_state_after = "capped"
                stop_reason_after = "max-seconds"
    else:
        # Clean verify on latest revision: check R-34 (c) deterministic checks
        if deterministic_check_fn is not None:
            det_defects = list(
                deterministic_check_fn(working_doc_body, working_doc_coverage)
            )
        else:
            det_defects = _synth_loops.check_candidate_deterministic(
                working_doc_body,
                kind=working_doc_kind,
                obligation_ids=ob_ids,
                coverage=working_doc_coverage,
                end_marker_verified=True,
                outcome_valid=True,
            )
        open_mat_all = eff_ledger.open_material_for_doc(working_doc_id6, repo)
        if not det_defects and not open_mat_all:
            if synth_refine_loop_outcome == "capped-unverified":
                final_outcome = "converged"
                promoted = True

    return VerifyResult(
        ran=True,
        already_ran=False,
        dispatch_id=verify_did,
        assessment_id6=assessment_id6,
        appended_to_synth_assessment=same_as_synth_reviewer,
        findings=tuple(copy.deepcopy(all_verify_findings)),
        open_material_findings=tuple(copy.deepcopy(material_verify)),
        citation_verdicts=outcome.citation_verdicts,
        blind_packet_dir=blind_dir,
        reopen_synth_refine=reopen,
        final_loop_outcome=final_outcome,
        promoted_from_capped_unverified=promoted,
        warning_block=warning_block,
        next=next_cmds,
        run_state=run_state_after,
        stop_reason=stop_reason_after,
    )
