"""Bounded refinement loops, unit splitting, assembly, and integration review for aw synth.

Implements specification ``37jip-mej96`` refinement-loop, cap, wall-clock, unit-splitting,
assembly, integration-review, context-overflow, and Metadata Store refinement-event
requirements (``R-30``, ``R-31``, ``R-34``, ``R-35``, ``R-36``, ``R-37``, ``R-37a``,
``R-47``, ``R-52``, ``R-53``, ``R-54``, ``R-56``, ``R-131``).

Reuses existing ``agent_workflows`` seams exclusively:
- ``production_checks.parse_spec_requirement_ids`` for spec candidate requirement parsing;
- ``reviews.record_review`` and ``reviews.log_format_refusal`` for spec working-document
  refinement review events (``R-131``);
- ``runner_shared.terminate_process`` for wall-clock termination within host grace;
- ``synth_budget`` for participant token budgets and heuristic packet estimation;
- ``synth_dispatch`` for isolated fresh-session dispatches, shared dispatch counters,
  isolation labels, and host grace constants;
- ``synth_outcome`` for finding validation, allocation, materiality, and companion schemas;
- ``synth_state`` for atomic persistence, owner-verb research publication, revisions,
  and hash-chained event logging;
- ``synth_templates`` for stage prompt rendering and validation.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import re
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import (
    Any,
    Callable,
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

from agent_workflows import production_checks as _production_checks
from agent_workflows import reviews as _reviews
from agent_workflows import runner_shared as _runner_shared
from agent_workflows import synth_budget as _synth_budget
from agent_workflows import synth_config as _synth_config
from agent_workflows import synth_dispatch as _synth_dispatch
from agent_workflows import synth_freeze as _synth_freeze
from agent_workflows import synth_outcome as _synth_outcome
from agent_workflows import synth_state as _synth_state
from agent_workflows import synth_templates as _synth_templates

# ==================================================================================================
# Constants and closed vocabularies
# ==================================================================================================

SYNTH_SCHEMA_VERSION = _synth_state.SYNTH_SCHEMA_VERSION

LOOP_OUTCOMES: Tuple[str, ...] = (
    "converged",
    "accepted",
    "capped-unverified",
    "capped-open",
    "oscillating",
    "failed",
    "skipped",
)
LOOP_OUTCOME_SET: frozenset[str] = frozenset(LOOP_OUTCOMES)

INTERMEDIATE_ROUND_VERDICT = "REVIEWED - MATERIAL CHANGES APPLIED"

SMALL_TASK_OBLIGATION_LIMIT: int = _synth_budget.SMALL_TASK_OBLIGATION_LIMIT

_FENCE_RE = re.compile(r"^([ ]{0,3})(`{3,}|~{3,})(.*)$")
_SECTION_HEADING_RE = re.compile(r"^(#{2,3})\s+(.+?)\s*#*$")
_ANY_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*$")
_PLACEHOLDER_TODO_RE = re.compile(r"\bTODO\b")
_PLACEHOLDER_TBD_RE = re.compile(r"\bTBD\b")
_PLACEHOLDER_FILL_RE = re.compile(r"<fill", re.IGNORECASE)
_OBLIGATION_ID_RE = re.compile(r"^B-[1-9][0-9]*$")

# Injectable callback types
DeterministicCheckFn = Callable[
    [str, Optional[Mapping[str, Any]]],
    Sequence[Mapping[str, Any]],
]
PostReviseHookFn = Callable[
    [str, int, _synth_outcome.ValidatedOutcome],
    Sequence[Mapping[str, Any]],
]


# ==================================================================================================
# Error class
# ==================================================================================================


class SynthLoopError(_synth_config.SynthConfigError):
    """Fail-closed refusal for refinement-loop, splitting, assembly, or budget errors."""


# ==================================================================================================
# Data records
# ==================================================================================================


@dataclass(frozen=True)
class ParticipantHandle:
    """Normalized participant identity and launch specification for loop/split dispatches."""

    label: str
    runner: str  # "oc" | "agy"
    model_id: str
    model_token: str
    ace: Optional[str] = None
    profile: Optional[str] = None
    variant: Optional[str] = None
    agent: Optional[str] = None
    budget: Optional[_synth_budget.ParticipantBudget] = None
    isolation: Optional[str] = None
    identity_class: str = "unobservable"

    @property
    def effective_ace(self) -> str:
        if self.ace:
            return self.ace
        norm = _synth_dispatch.normalize_runner_name(self.runner)
        return _synth_config.RUNNER_TO_ACE.get(norm, norm)

    @property
    def effective_isolation(self) -> str:
        if self.isolation:
            return self.isolation
        return _synth_dispatch.isolation_label_for_runner(self.runner)

    def budget_summary_text(self) -> str:
        if self.budget is None:
            return "max_input_tokens=default, reserve_fraction=0.5, task_size=normal"
        return (
            f"max_input_tokens={self.budget.max_input_tokens}, "
            f"max_output_tokens={self.budget.max_output_tokens}, "
            f"reserve_fraction={self.budget.reserve_fraction}, "
            f"task_size={self.budget.task_size}"
        )


def participant_handle_from_resolved(
    resolved: _synth_config.ResolvedParticipant,
    *,
    budget: Optional[_synth_budget.ParticipantBudget] = None,
) -> ParticipantHandle:
    """Build a ParticipantHandle from a synth_config.ResolvedParticipant."""
    return ParticipantHandle(
        label=resolved.label,
        runner=resolved.runner,
        model_id=resolved.model_id,
        model_token=resolved.model_token,
        ace=resolved.ace,
        profile=resolved.profile,
        variant=resolved.launch.variant,
        agent=resolved.launch.agent,
        budget=budget,
        isolation=_synth_dispatch.isolation_label_for_runner(resolved.runner),
    )


class ActiveWallClock:
    """Tracks active run wall-clock time excluding waiting-for-human and prepared intervals (R-37a)."""

    def __init__(
        self,
        max_seconds: Optional[float] = None,
        *,
        clock_fn: Optional[_synth_dispatch.ClockFn] = None,
        initial_active_seconds: float = 0.0,
    ) -> None:
        if max_seconds is not None:
            if isinstance(max_seconds, bool) or not isinstance(
                max_seconds, (int, float)
            ):
                raise SynthLoopError(
                    "invalid-timeout",
                    f"max_seconds must be a positive number or None (got {max_seconds!r})",
                    exit_code=2,
                )
            if float(max_seconds) <= 0:
                raise SynthLoopError(
                    "invalid-timeout",
                    f"max_seconds must be positive (got {max_seconds!r})",
                    exit_code=2,
                )
        self._max_seconds: Optional[float] = (
            float(max_seconds) if max_seconds is not None else None
        )
        self._clock: _synth_dispatch.ClockFn = clock_fn or time.monotonic
        self._accumulated_active: float = max(0.0, float(initial_active_seconds))
        self._active_since: Optional[float] = self._clock()
        self._paused_reason: Optional[str] = None
        self._excluded_seconds: float = 0.0
        self._paused_since: Optional[float] = None

    @property
    def max_seconds(self) -> Optional[float]:
        return self._max_seconds

    @property
    def paused_reason(self) -> Optional[str]:
        return self._paused_reason

    def pause(self, reason: str = "waiting-for-human") -> float:
        """Pause active time accumulation (e.g. entering waiting-for-human or prepared)."""
        now = self._clock()
        if self._active_since is not None:
            self._accumulated_active += max(0.0, now - self._active_since)
            self._active_since = None
        if self._paused_since is None:
            self._paused_since = now
        self._paused_reason = reason
        return self._accumulated_active

    def resume(self) -> float:
        """Resume active time accumulation, recording excluded paused time."""
        now = self._clock()
        if self._paused_since is not None:
            self._excluded_seconds += max(0.0, now - self._paused_since)
            self._paused_since = None
        self._paused_reason = None
        if self._active_since is None:
            self._active_since = now
        return self.elapsed_active_seconds()

    def elapsed_active_seconds(self) -> float:
        """Return total active seconds spent outside waiting-for-human and prepared."""
        if self._active_since is None:
            return self._accumulated_active
        return self._accumulated_active + max(0.0, self._clock() - self._active_since)

    def excluded_seconds(self) -> float:
        """Return total excluded wall-clock seconds spent in paused states."""
        if self._paused_since is None:
            return self._excluded_seconds
        return self._excluded_seconds + max(0.0, self._clock() - self._paused_since)

    def remaining_seconds(self) -> Optional[float]:
        if self._max_seconds is None:
            return None
        return max(0.0, self._max_seconds - self.elapsed_active_seconds())

    def is_exceeded(self) -> bool:
        if self._max_seconds is None:
            return False
        return self.elapsed_active_seconds() >= self._max_seconds

    def terminate_active_dispatches(
        self,
        active_processes: Mapping[str, Tuple[subprocess.Popen[Any], str]],
    ) -> List[str]:
        """Terminate running dispatches via runner_shared.terminate_process with host grace."""
        terminated: List[str] = []
        for dispatch_id, (proc, runner) in active_processes.items():
            sigint_grace, sigterm_grace = _synth_dispatch.host_grace_constants(runner)
            _runner_shared.terminate_process(
                proc,
                sigint_grace=sigint_grace,
                sigterm_grace=sigterm_grace,
            )
            terminated.append(dispatch_id)
        return terminated


class DispatchIdSequence:
    """Monotonic dispatch ID allocator (d001, d002, ...)."""

    def __init__(self, start: int = 1) -> None:
        if isinstance(start, bool) or not isinstance(start, int) or start < 1:
            raise SynthLoopError("invalid-dispatch-id", f"invalid start {start!r}")
        self._next = start

    def next_id(self) -> str:
        val = f"d{self._next:03d}"
        self._next += 1
        return val

    @property
    def peek(self) -> int:
        return self._next


@dataclass
class FindingsLedger:
    """In-memory and atomic <C>/findings.json ledger of per-document review findings."""

    run_id: str
    findings: List[Dict[str, Any]] = field(default_factory=list)
    max_allocated: Dict[str, int] = field(default_factory=dict)

    def for_doc(self, doc_id6: str) -> List[Dict[str, Any]]:
        return [f for f in self.findings if f.get("doc_id6") == doc_id6]

    def open_material_for_doc(
        self, doc_id6: str, repo_root: Union[str, Path]
    ) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for f in self.findings:
            if f.get("doc_id6") != doc_id6:
                continue
            if f.get("disposition") != "open":
                continue
            if _synth_outcome.is_finding_material(
                str(f.get("severity", "")),
                str(f.get("class", "")),
                repo_root,
            ):
                out.append(f)
        return out

    def find_by_id(self, finding_id: str) -> Optional[Dict[str, Any]]:
        for f in self.findings:
            if f.get("id") == finding_id:
                return f
        return None

    def to_companion_dict(self) -> Dict[str, Any]:
        return {
            "synth_schema": SYNTH_SCHEMA_VERSION,
            "run_id": self.run_id,
            "max_allocated": dict(self.max_allocated),
            "findings": copy.deepcopy(self.findings),
        }

    def save(self, companion_dir: Path) -> Path:
        """Atomically persist <C>/findings.json (tempfile.mkstemp, flush, fsync, os.replace)."""
        target = Path(companion_dir) / "findings.json"
        _synth_state.atomic_write_json(target, self.to_companion_dict())
        return target

    @classmethod
    def load(cls, companion_dir: Path, *, run_id: str) -> "FindingsLedger":
        target = Path(companion_dir) / "findings.json"
        if not target.is_file():
            return cls(run_id=run_id)
        try:
            raw = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise SynthLoopError(
                "companion-invalid",
                f"cannot load {target.name}: {exc}",
                exit_code=2,
            ) from exc
        if not isinstance(raw, dict):
            raise SynthLoopError(
                "companion-invalid",
                f"{target.name} root must be a JSON object",
                exit_code=2,
            )
        findings_raw = raw.get("findings")
        if not isinstance(findings_raw, list):
            findings_raw = []
        max_alloc_raw = raw.get("max_allocated")
        max_alloc: Dict[str, int] = {}
        if isinstance(max_alloc_raw, Mapping):
            for k, v in max_alloc_raw.items():
                if isinstance(v, int) and not isinstance(v, bool) and v >= 0:
                    max_alloc[str(k)] = v
        eff_run = str(raw.get("run_id") or run_id)
        return cls(
            run_id=eff_run,
            findings=[copy.deepcopy(f) for f in findings_raw if isinstance(f, dict)],
            max_allocated=max_alloc,
        )


@dataclass(frozen=True)
class LoopResult:
    """Structured outcome of a candidate or working-document refinement loop."""

    doc_id6: str
    doc_kind: str  # "spec" | "research"
    is_working_document: bool
    outcome: str  # converged | capped-open | capped-unverified | oscillating | failed | skipped
    iterations: int
    cap: int
    final_revision: int
    final_body: str
    final_coverage: Optional[Dict[str, Any]]
    reviewer_label: Optional[str]
    independence_label: str  # independent | cross-reviewed | self-reviewed (with R-29a qualifier if needed)
    assessment_id6: Optional[str]
    open_material: int
    findings: Tuple[Dict[str, Any], ...]  # open material findings
    unverified_finding_ids: Tuple[str, ...] = ()
    warnings: Tuple[str, ...] = ()
    warning_block: Optional[str] = None
    next: Tuple[str, ...] = ()
    oscillation_detail: Optional[Dict[str, Any]] = None
    run_state: Optional[str] = None
    stop_reason: Optional[str] = None
    review_dispatch_ids: Tuple[str, ...] = ()
    revise_dispatch_ids: Tuple[str, ...] = ()
    review_events_recorded: int = 0
    blocks_clean_finalize: bool = False

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "doc_id6": self.doc_id6,
            "doc_kind": self.doc_kind,
            "is_working_document": self.is_working_document,
            "outcome": self.outcome,
            "iterations": self.iterations,
            "cap": self.cap,
            "final_revision": self.final_revision,
            "reviewer": self.reviewer_label,
            "independence": self.independence_label,
            "assessment_id6": self.assessment_id6,
            "open_material": self.open_material,
            "findings": [copy.deepcopy(f) for f in self.findings],
            "unverified_finding_ids": list(self.unverified_finding_ids),
            "warnings": list(self.warnings),
            "next": list(self.next),
            "oscillation_detail": copy.deepcopy(self.oscillation_detail),
            "run_state": self.run_state,
            "stop_reason": self.stop_reason,
            "review_dispatch_ids": list(self.review_dispatch_ids),
            "revise_dispatch_ids": list(self.revise_dispatch_ids),
            "review_events_recorded": self.review_events_recorded,
            "blocks_clean_finalize": self.blocks_clean_finalize,
        }
        if self.warning_block is not None:
            out["warning_block"] = self.warning_block
        return out


@dataclass(frozen=True)
class UnitAssignment:
    """One split generation unit carrying a subset of obligations (R-52)."""

    unit_id: str  # u01, u02, ...
    obligations: Tuple[_synth_freeze.BriefObligation, ...]
    depends_on: Tuple[str, ...] = ()
    estimated_tokens: int = 0

    @property
    def obligation_ids(self) -> Tuple[str, ...]:
        return tuple(o.id for o in self.obligations)

    def to_manifest_entry(
        self,
        *,
        path: Optional[str] = None,
        sha256: Optional[str] = None,
        dispatch_id: Optional[str] = None,
        status: str = "planned",
    ) -> Dict[str, Any]:
        return {
            "unit_id": self.unit_id,
            "obligations": list(self.obligation_ids),
            "path": path,
            "sha256": sha256,
            "dispatch_id": dispatch_id,
            "status": status,
            "depends_on": list(self.depends_on),
        }


@dataclass(frozen=True)
class UnitPartitionPlan:
    """Complete unit-splitting plan for one participant (R-52)."""

    doc_id6: str
    participant: str
    units: Tuple[UnitAssignment, ...]
    split_reason: Optional[str] = None

    @property
    def is_split(self) -> bool:
        return len(self.units) > 1

    def to_index_document(
        self,
        *,
        run_id: str,
        unit_records: Optional[Mapping[str, Mapping[str, Any]]] = None,
        assembled_sha256: Optional[str] = None,
    ) -> Dict[str, Any]:
        entries: List[Dict[str, Any]] = []
        rec_map = unit_records or {}
        for unit in self.units:
            info = rec_map.get(unit.unit_id, {})
            entries.append(
                unit.to_manifest_entry(
                    path=info.get("path"),
                    sha256=info.get("sha256"),
                    dispatch_id=info.get("dispatch_id"),
                    status=str(info.get("status", "planned")),
                )
            )
        return {
            "synth_schema": SYNTH_SCHEMA_VERSION,
            "run_id": run_id,
            "doc_id6": self.doc_id6,
            "participant": self.participant,
            "assembled_sha256": assembled_sha256,
            "units": entries,
        }


@dataclass(frozen=True)
class AssembledCandidate:
    """Result of deterministic unit assembly verification (R-53)."""

    doc_id6: str
    participant: str
    body: str
    sha256: str
    coverage: Dict[str, List[str]]
    unit_index_path: Path
    unit_ids: Tuple[str, ...]


@dataclass(frozen=True)
class IntegrationReviewResult:
    """Result of author-faceted integration review (and optional post-integration revise, R-53)."""

    doc_id6: str
    assessment_id6: str
    assessment_record: _synth_state.PublishedRecord
    dispatch_id: str
    open_material_finding_ids: Tuple[str, ...]
    revise_performed: bool
    revise_dispatch_id: Optional[str]
    final_body: str
    final_revision: int
    final_coverage: Optional[Dict[str, Any]]
    run_state: Optional[str] = None
    stop_reason: Optional[str] = None


# ==================================================================================================
# 1. Reviewer selection (R-31, R-47)
# ==================================================================================================


def select_candidate_reviewer(
    author_label: str,
    roster_labels: Sequence[str],
    *,
    available_labels: Optional[Collection[str]] = None,
    mode: str = "thorough",
    review_mode: Optional[str] = None,
    refine_role_override: Optional[str] = None,
) -> Tuple[str, str]:
    """Select reviewer and independence label for a candidate loop (37jip-mej96 R-31).

    Returns ``(reviewer_label, independence_label)`` where ``independence_label`` is
    ``"cross-reviewed"`` or ``"self-reviewed"``.
    """
    roster = [str(x).strip() for x in roster_labels if str(x).strip()]
    if not roster or author_label not in roster:
        raise SynthLoopError(
            "invalid-roster",
            f"author {author_label!r} is not present in roster {roster!r}",
            exit_code=2,
        )
    available: Set[str] = (
        set(available_labels) if available_labels is not None else set(roster)
    )

    # Explicit --role refine=<label> overrides rotation
    if refine_role_override is not None:
        override = str(refine_role_override).strip()
        if override and override in available:
            ind = "self-reviewed" if override == author_label else "cross-reviewed"
            return override, ind

    # --review self, quick mode, or N == 1 selects self-review
    if review_mode == "self" or mode == "quick" or len(roster) == 1:
        return author_label, "self-reviewed"

    # Thorough mode with N >= 2: participant (i + 1) mod N, skipping unavailable participants
    n = len(roster)
    idx = roster.index(author_label)
    for offset in range(1, n):
        cand = roster[(idx + offset) % n]
        if cand in available:
            return cand, "cross-reviewed"

    # No other participant available -> fall back to self-review
    return author_label, "self-reviewed"


def select_synth_refine_reviewer(
    synthesizer_label: str,
    roster_labels: Sequence[str],
    *,
    available_labels: Optional[Collection[str]] = None,
    synth_refine_role: Optional[str] = None,
) -> str:
    """Select the reviewer for the working-document synth-refine loop (37jip-mej96 R-47)."""
    roster = [str(x).strip() for x in roster_labels if str(x).strip()]
    if not roster:
        raise SynthLoopError(
            "invalid-roster",
            "roster_labels must be non-empty for synth-refine reviewer selection",
            exit_code=2,
        )
    available: Set[str] = (
        set(available_labels) if available_labels is not None else set(roster)
    )

    if synth_refine_role is not None:
        configured = str(synth_refine_role).strip()
        if configured and configured in available:
            return configured

    if len(roster) == 1:
        return roster[0]

    for label in roster:
        if label != synthesizer_label and label in available:
            return label

    if synthesizer_label in available:
        return synthesizer_label
    return roster[0]


# ==================================================================================================
# 2. Finding reopening, section SHA-256 oscillation, and deterministic checks (R-34, R-35)
# ==================================================================================================


def normalize_finding_text(text: str) -> str:
    """Lowercase, collapse internal whitespace, and take the first 120 characters."""
    collapsed = " ".join(str(text or "").strip().lower().split())
    return collapsed[:120]


def normalize_affects_set(affects: Sequence[str]) -> frozenset[str]:
    """Normalize a finding's affects list into a case-folded frozenset."""
    return frozenset(str(a).strip().lower() for a in affects if str(a).strip())


def _finding_match_key(finding: Mapping[str, Any]) -> Tuple[frozenset[str], str]:
    affects_raw = finding.get("affects")
    affects_seq = affects_raw if isinstance(affects_raw, Sequence) else ()
    return (
        normalize_affects_set(affects_seq),
        normalize_finding_text(str(finding.get("evidence") or "")),
    )


def merge_review_findings_into_ledger(
    ledger: FindingsLedger,
    *,
    doc_id6: str,
    proposed_findings: Sequence[Mapping[str, Any]],
    iteration: int,
    actor: str,
    repo_root: Union[str, Path],
    deduplicate_open: bool = False,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """Reopen matching fixed/rejected findings or allocate fresh IDs into ledger (R-32, R-35).

    When ``deduplicate_open`` is True, an incoming finding matching an already-``open``
    finding on the same document (by normalized ``affects`` + first 120 chars of evidence)
    updates that existing open finding instead of allocating a duplicate finding ID.

    Returns ``(new_findings, reopened_findings, double_reopen_oscillation)``.
    """
    prior_closed_by_key: Dict[Tuple[frozenset[str], str], Dict[str, Any]] = {}
    prior_open_by_key: Dict[Tuple[frozenset[str], str], Dict[str, Any]] = {}
    for existing in ledger.for_doc(doc_id6):
        disp = existing.get("disposition")
        if disp in ("fixed", "rejected"):
            prior_closed_by_key[_finding_match_key(existing)] = existing
        elif disp == "open":
            prior_open_by_key[_finding_match_key(existing)] = existing

    genuinely_new: List[Mapping[str, Any]] = []
    reopened_list: List[Dict[str, Any]] = []
    double_reopen: Optional[Dict[str, Any]] = None

    for raw in proposed_findings:
        validated = _synth_outcome.validate_finding_entry(
            raw, require_history=False, require_allocated_id=False
        )
        key = _finding_match_key(validated)
        if deduplicate_open and key in prior_open_by_key:
            open_match = prior_open_by_key[key]
            open_match["evidence"] = validated["evidence"]
            open_match["remedy"] = validated["remedy"]
            continue
        matched = prior_closed_by_key.get(key)
        if matched is not None:
            prev_reopens = int(matched.get("reopen_count") or 0)
            new_reopens = prev_reopens + 1
            matched["disposition"] = "open"
            matched["reopened"] = True
            matched["reopen_count"] = new_reopens
            matched["evidence"] = validated["evidence"]
            matched["remedy"] = validated["remedy"]
            matched["severity"] = validated["severity"]
            matched["class"] = validated["class"]
            history = matched.setdefault("history", [])
            history.append(
                {
                    "iteration": int(iteration),
                    "actor": str(actor),
                    "disposition": "open",
                    "event": "reopened",
                    "reopen_count": new_reopens,
                }
            )
            reopened_list.append(matched)
            if new_reopens >= 2 and double_reopen is None:
                double_reopen = {
                    "reason": "double-reopen",
                    "finding_id": matched["id"],
                    "reopen_count": new_reopens,
                    "iteration": int(iteration),
                }
            # Remove from closed map so two identical entries in one review don't double-count
            del prior_closed_by_key[key]
        else:
            genuinely_new.append(validated)

    allocated_new: List[Dict[str, Any]] = []
    if genuinely_new:
        prior_max = ledger.max_allocated.get(doc_id6, 0)
        alloc = _synth_outcome.allocate_findings(
            doc_id6,
            genuinely_new,
            existing_findings=ledger.for_doc(doc_id6),
            max_allocated=prior_max,
            iteration=iteration,
            actor=actor,
        )
        ledger.max_allocated[doc_id6] = alloc.max_allocated
        for rec in alloc.findings:
            ledger.findings.append(rec)
            allocated_new.append(rec)

    # Validate materiality eagerly on every finding so unknown severities/classes fail closed
    for rec in allocated_new + reopened_list:
        _synth_outcome.is_finding_material(
            str(rec["severity"]), str(rec["class"]), repo_root
        )

    return allocated_new, reopened_list, double_reopen


def extract_markdown_section_hashes(markdown_text: str) -> Dict[str, str]:
    """Compute SHA-256 digests for every level-2 and level-3 Markdown section (R-35).

    Ignores headings inside fenced code blocks. Each heading key is
    ``"h2:<normalized heading>"`` or ``"h3:<normalized heading>"`` (disambiguated by index
    if duplicate heading titles exist at the same level).
    """
    lines = markdown_text.splitlines()
    in_fence = False
    fence_char = ""
    fence_len = 0

    headings: List[Tuple[int, int, str]] = []  # (line_index, level, normalized_title)
    for idx, raw_line in enumerate(lines):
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
        m_any = _ANY_HEADING_RE.match(raw_line)
        if m_any:
            level = len(m_any.group(1))
            title = " ".join(m_any.group(2).strip().lower().split())
            headings.append((idx, level, title))

    digests: Dict[str, str] = {}
    seen_counts: Dict[str, int] = {}

    for pos, (start_idx, level, title) in enumerate(headings):
        if level not in (2, 3):
            continue
        end_idx = len(lines)
        for next_start, next_level, _ in headings[pos + 1 :]:
            if next_level <= level:
                end_idx = next_start
                break
        section_text = "\n".join(lines[start_idx:end_idx]).strip()
        base_key = f"h{level}:{title}"
        count = seen_counts.get(base_key, 0) + 1
        seen_counts[base_key] = count
        key = base_key if count == 1 else f"{base_key}#{count}"
        digests[key] = hashlib.sha256(section_text.encode("utf-8")).hexdigest()

    return digests


def detect_section_oscillation(
    revision_texts: Sequence[str],
    *,
    base_revision: int = 0,
) -> Optional[Dict[str, Any]]:
    """Detect R-35 oscillation when revision k (k >= 2) restores any L2/L3 section to rev k-2."""
    if len(revision_texts) < 3:
        return None
    k = len(revision_texts) - 1
    h_prev2 = extract_markdown_section_hashes(revision_texts[k - 2])
    h_prev1 = extract_markdown_section_hashes(revision_texts[k - 1])
    h_curr = extract_markdown_section_hashes(revision_texts[k])

    for sec_key in sorted(h_curr.keys()):
        if sec_key in h_prev2 and sec_key in h_prev1:
            if (
                h_curr[sec_key] == h_prev2[sec_key]
                and h_prev1[sec_key] != h_prev2[sec_key]
            ):
                return {
                    "reason": "section-oscillation",
                    "section": sec_key,
                    "revision": base_revision + k,
                    "restored_from": base_revision + k - 2,
                    "sha256": h_curr[sec_key],
                }
    return None


def scan_placeholder_text(markdown_text: str) -> List[str]:
    """Scan Markdown text outside fenced code blocks for TODO, TBD, or <fill placeholders."""
    hits: List[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0

    for line_no, raw_line in enumerate(markdown_text.splitlines(), start=1):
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
        for pat, label in (
            (_PLACEHOLDER_TODO_RE, "TODO"),
            (_PLACEHOLDER_TBD_RE, "TBD"),
            (_PLACEHOLDER_FILL_RE, "<fill"),
        ):
            if pat.search(raw_line):
                hits.append(f"line {line_no}: {label}")
    return hits


def check_obligation_coverage_map(
    coverage: Optional[Mapping[str, Any]],
    obligation_ids: Sequence[str],
) -> List[str]:
    """Return list of obligation IDs missing or unmapped in coverage."""
    if not isinstance(coverage, Mapping):
        return list(obligation_ids)
    missing: List[str] = []
    for ob_id in obligation_ids:
        val = coverage.get(ob_id)
        if isinstance(val, str):
            ok = bool(val.strip())
        elif isinstance(val, Sequence) and not isinstance(val, (bytes, bytearray)):
            ok = any(isinstance(x, str) and x.strip() for x in val)
        else:
            ok = False
        if not ok:
            missing.append(ob_id)
    return missing


def check_candidate_deterministic(
    document_text: str,
    *,
    kind: str,
    obligation_ids: Sequence[str],
    coverage: Optional[Mapping[str, Any]],
    end_marker_verified: bool = True,
    outcome_valid: bool = True,
) -> List[Dict[str, Any]]:
    """Run candidate-level deterministic convergence checks per R-34 (c).

    NEVER invokes ``aw specs check`` on a candidate. Uses
    ``production_checks.parse_spec_requirement_ids`` for spec candidates.
    """
    defects: List[Dict[str, Any]] = []

    if not end_marker_verified:
        defects.append(
            {
                "id": "det-end-marker",
                "severity": "high",
                "class": "completeness",
                "affects": ["document"],
                "evidence": "Candidate document did not pass end-marker verification (<!-- synth:end -->).",
                "remedy": "Ensure the candidate ends with <!-- synth:end -->.",
                "disposition": "open",
            }
        )

    if not outcome_valid:
        defects.append(
            {
                "id": "det-outcome",
                "severity": "high",
                "class": "contract",
                "affects": ["outcome.json"],
                "evidence": "Candidate outcome envelope failed validation.",
                "remedy": "Emit a schema-valid outcome.json matching dispatch metadata.",
                "disposition": "open",
            }
        )

    if obligation_ids:
        missing_obs = check_obligation_coverage_map(coverage, obligation_ids)
        if missing_obs:
            defects.append(
                {
                    "id": "det-coverage",
                    "severity": "high",
                    "class": "completeness",
                    "affects": list(missing_obs),
                    "evidence": (
                        "Candidate coverage map is missing required brief obligation(s): "
                        + ", ".join(missing_obs)
                    ),
                    "remedy": "Cover every brief obligation B-1..B-n in the document and coverage map.",
                    "disposition": "open",
                }
            )

    placeholders = scan_placeholder_text(document_text)
    if placeholders:
        defects.append(
            {
                "id": "det-placeholders",
                "severity": "high",
                "class": "completeness",
                "affects": ["placeholder-text"],
                "evidence": "Document contains placeholder text: "
                + "; ".join(placeholders[:5]),
                "remedy": "Replace all TODO, TBD, and <fill placeholders with concrete content.",
                "disposition": "open",
            }
        )

    if kind == "spec":
        req_ids, _ac_ids = _production_checks.parse_spec_requirement_ids(document_text)
        r_ids = [rid for rid in req_ids if rid.startswith("R-")]
        if not r_ids:
            defects.append(
                {
                    "id": "det-req-ids",
                    "severity": "high",
                    "class": "completeness",
                    "affects": ["requirements"],
                    "evidence": "Spec candidate declares zero R-* requirement IDs.",
                    "remedy": "Declare at least one testable R-* requirement ID.",
                    "disposition": "open",
                }
            )

    return defects


# ==================================================================================================
# 3. Section 6.4.3 Cap Warning Block formatting (R-36)
# ==================================================================================================


def build_capped_open_next_commands(
    run_id: str,
    *,
    kind: str = "spec",
    brief_path: str = "brief.md",
    cap: int = 3,
    is_working_document: bool = True,
) -> Tuple[str, ...]:
    """Return the three exact Next commands of specification 37jip-mej96 Section 6.4.3."""
    suggested_cap = max(1, int(cap)) + 2
    cap_flag = "--synth-refine-cap" if is_working_document else "--refine-cap"
    return (
        f"aw synth findings {run_id} --open",
        f"aw synth finalize {run_id} --apply",
        f"aw synth {kind} {brief_path} --from-run {run_id} --reuse refine {cap_flag} {suggested_cap} --apply",
    )


def format_capped_open_warning_block(
    *,
    doc_id6: str,
    doc_kind: str,
    is_working_document: bool,
    cap: int,
    open_material_findings: Sequence[Mapping[str, Any]],
    run_id: str,
    brief_path: str = "brief.md",
) -> Tuple[str, Tuple[str, ...]]:
    """Render the Section 6.4.3 `! CAPPED` warning block and return ``(text, next_commands)``."""
    count = len(open_material_findings)
    noun = "finding" if count == 1 else "findings"
    if is_working_document:
        doc_label = f"working {doc_kind}"
        stage_label = "synth-refine"
    else:
        doc_label = f"candidate {doc_kind}"
        stage_label = "refine"

    next_cmds = build_capped_open_next_commands(
        run_id,
        kind=doc_kind,
        brief_path=brief_path,
        cap=cap,
        is_working_document=is_working_document,
    )

    lines: List[str] = [
        f"! CAPPED  {doc_label} {doc_id6} stopped at {stage_label} cap {cap} "
        f"with {count} open material {noun}"
    ]
    for finding in open_material_findings:
        fid = str(finding.get("id") or "")
        sev = str(finding.get("severity") or "")
        cls = str(finding.get("class") or "")
        summary = " ".join(str(finding.get("evidence") or "").split())
        if len(summary) > 120:
            summary = summary[:117] + "..."
        lines.append(f"  {fid}  {sev:<7} {cls:<13} {summary}")
    lines.append("  These findings were NOT fixed. The document is not clean.")

    finalize_hint = "  (spec stays draft)" if doc_kind == "spec" else ""
    lines.append(f"Next  {next_cmds[0]}")
    lines.append(f"      {next_cmds[1]}{finalize_hint}")
    lines.append(f"      {next_cmds[2]}")
    return "\n".join(lines), next_cmds


# ==================================================================================================
# 4. Assessment rendering/publishing and MS spec refinement review events (R-31, R-131)
# ==================================================================================================


def render_assessment_body(
    *,
    doc_id6: str,
    reviewer_label: str,
    rounds: Sequence[Mapping[str, Any]],
    title: Optional[str] = None,
) -> str:
    """Render Markdown body for a per-(document, reviewer) assessment record."""
    heading = title or f"Assessment of {doc_id6} by {reviewer_label}"
    lines: List[str] = [f"# {heading}", ""]
    for rnd in rounds:
        it = rnd.get("iteration", 0)
        stage = rnd.get("stage", "review")
        rev = rnd.get("subject_revision", 0)
        lines.append(f"## Iteration {it} ({stage}, revision {rev})")
        lines.append("")
        findings = rnd.get("findings") or []
        if not findings:
            lines.append("No material findings reported in this round.")
            lines.append("")
            continue
        for f in findings:
            fid = f.get("id", "unknown")
            sev = f.get("severity", "unknown")
            cls = f.get("class", "unknown")
            disp = f.get("disposition", "open")
            affects = ", ".join(str(a) for a in (f.get("affects") or ()))
            ev = " ".join(str(f.get("evidence") or "").split())
            rem = " ".join(str(f.get("remedy") or "").split())
            lines.append(
                f"- **{fid}** ({sev}, {cls}, disposition: {disp}, affects: {affects}): "
                f"{ev} Remedy: {rem}"
            )
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _publish_or_update_assessment(
    repo_root: Path,
    run_dir: Path,
    *,
    companion_dir: Path,
    set_id: str,
    base_slug: str,
    doc_id6: str,
    reviewer: ParticipantHandle,
    rounds: Sequence[Mapping[str, Any]],
    existing_assessment_id6: Optional[str],
    is_working_document: bool,
    is_integration: bool = False,
    assurance: str = "thorough",
    identity_class: Optional[str] = None,
    observed_model: Optional[str] = None,
    observed_variant: Optional[str] = None,
    run_id: Optional[str] = None,
) -> Tuple[str, Optional[_synth_state.PublishedRecord]]:
    """Create or revise the single assessment record for a (document, reviewer) pair."""
    body = render_assessment_body(
        doc_id6=doc_id6,
        reviewer_label=reviewer.label,
        rounds=rounds,
    )
    eff_run_id = run_id or Path(run_dir).name

    if existing_assessment_id6 is not None:
        actor: Dict[str, Any] = {"tool": "aw synth", "run_id": eff_run_id}
        if observed_model:
            actor["model"] = observed_model
        if observed_variant:
            actor["variant"] = observed_variant
        _synth_state.update_revision(
            repo_root,
            run_dir,
            id6=existing_assessment_id6,
            new_body=body,
            companion_dir=companion_dir,
            actor=actor,
            run_id=eff_run_id,
        )
        return existing_assessment_id6, None

    if is_working_document:
        slug = f"{base_slug}-synth-review"
    elif is_integration:
        slug = f"{base_slug}-int-review"
    else:
        slug = f"{base_slug}-review"
    if len(slug) > 48:
        slug = slug[:48].rstrip("-")

    pub = _synth_state.publish_research_record(
        repo_root,
        run_dir,
        set_id=set_id,
        kind="assessment",
        slug=slug,
        summary=f"Assessment of {doc_id6} by {reviewer.label}",
        body=body,
        run_role="assessment",
        participant=reviewer.label,
        ace=reviewer.effective_ace,
        model=reviewer.model_token,
        identity_class=identity_class or reviewer.identity_class,
        isolation=reviewer.effective_isolation,
        assurance=assurance,
        assessment_subject=doc_id6,
        companion_dir=companion_dir,
        target_status="active",
        actor_model=observed_model,
        actor_variant=observed_variant,
        run_id=eff_run_id,
    )
    return pub.id6, pub


def record_spec_refinement_event(
    repo_root: Path,
    *,
    spec_id6: str,
    round_number: int,
    verdict: str,
    assessment_id6: str,
    run_id: str,
    reviewer_label: Optional[str] = None,
    findings_summary: Optional[str] = None,
) -> Any:
    """Record one MS refinement review event on a spec working document (R-131).

    Calls ``reviews.record_review`` with ``review_kind="refinement"``, ``readiness=None``,
    ``review_ref=assessment_id6``, and ``actor={"tool": "aw synth", "run_id": run_id}``.
    Falls back to ``aw specs note`` strictly before the MS cutover.
    """
    dormant = _reviews.log_format_refusal(repo_root, "aw meta log-review")
    if dormant:
        msg = f"synth refinement round {round_number} ({assessment_id6}): {verdict}"
        return _synth_state.note_working_spec(repo_root, spec_id6, msg)

    res = _reviews.record_review(
        repo_root,
        spec_id6,
        round_number=int(round_number),
        review_kind="refinement",
        verdict=verdict,
        readiness=None,
        reviewer=reviewer_label,
        review_ref=assessment_id6,
        findings_summary=findings_summary,
        actor={"tool": "aw synth", "run_id": run_id},
    )
    if getattr(res, "exit_code", 1) != 0:
        raise SynthLoopError(
            "refinement-event-failed",
            f"failed to record refinement review round {round_number} on spec {spec_id6}: "
            f"{getattr(res, 'summary', res)}",
            exit_code=2,
        )
    return res


def _compute_input_digest(payload: Mapping[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return f"sha256:{hashlib.sha256(raw).hexdigest()}"


def _format_obligations_block(obligations: Sequence[Any]) -> str:
    lines: List[str] = []
    for ob in obligations:
        if hasattr(ob, "id"):
            lines.append(f"- {ob.id} ({ob.section}): {ob.text}")
        elif isinstance(ob, Mapping):
            lines.append(
                f"- {ob.get('id', '')} ({ob.get('section', '')}): {ob.get('text', '')}"
            )
    return "\n".join(lines) if lines else "(none)"


def _extract_obligation_ids(obligations: Sequence[Any]) -> List[str]:
    out: List[str] = []
    for ob in obligations:
        if hasattr(ob, "id"):
            out.append(str(ob.id))
        elif isinstance(ob, Mapping) and ob.get("id"):
            out.append(str(ob["id"]))
        elif isinstance(ob, str) and ob.strip():
            out.append(ob.strip())
    return out


# ==================================================================================================
# 5. Bounded Review-Revise Refinement Loop (E-01; R-30..R-37a, R-47, R-131)
# ==================================================================================================


def run_refinement_loop(
    repo_root: Path,
    run_dir: Path,
    *,
    companion_dir: Path,
    set_id: str,
    base_slug: str,
    doc_id6: str,
    doc_kind: str,  # "spec" | "research"
    is_working_document: bool,
    initial_body: str,
    initial_revision: int = 0,
    initial_coverage: Optional[Mapping[str, Any]] = None,
    brief_text: str,
    brief_path: str = "brief.md",
    obligations: Sequence[Any],
    source_commit: str,
    author: ParticipantHandle,
    reviewer: ParticipantHandle,
    cap: int,
    mode: str = "thorough",
    independence_base: Optional[str] = None,
    ledger: Optional[FindingsLedger] = None,
    dispatch_counter: Optional[_synth_dispatch.DispatchCounter] = None,
    wall_clock: Optional[ActiveWallClock] = None,
    dispatch_id_seq: Optional[DispatchIdSequence] = None,
    existing_assessment_id6: Optional[str] = None,
    existing_assessment_rounds: Optional[Sequence[Mapping[str, Any]]] = None,
    start_round_number: int = 1,
    initial_revision_history: Optional[Sequence[str]] = None,
    deterministic_check_fn: Optional[DeterministicCheckFn] = None,
    post_revise_hook: Optional[PostReviseHookFn] = None,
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
) -> LoopResult:
    """Execute one bounded review-revise refinement loop on a candidate or working document.

    Enforces:
    - ``cap == 0`` skips the loop with outcome ``skipped`` (never ``converged``);
    - Each iteration is 1 validated review dispatch in a fresh session plus (when open
      material findings exist) 1 validated revise dispatch by the author in a fresh session;
    - Iteration counter increments only when a review validates; failed/invalid dispatches
      consume retries, never iterations;
    - Reopening of matching ``fixed``/``rejected`` findings and R-35 oscillation detection
      (L2/L3 section SHA-256 restoration at revision k >= 2 or second reopen);
    - R-34 deterministic convergence checks (recording an open material finding if a
      deterministic check fails despite zero reviewer findings);
    - R-36 cap outcomes (``capped-open`` with Section 6.4.3 block vs ``capped-unverified``
      with ``fixes-unverified``);
    - R-37 global dispatch counter and R-37a active wall-clock limit;
    - R-131 spec working-document MS ``review_kind: refinement`` events (zero for candidates
      or research subjects).
    """
    repo = Path(repo_root)
    rdir = Path(run_dir)
    comp = Path(companion_dir)
    eff_run_id = run_id or rdir.name

    if doc_kind not in ("spec", "research"):
        raise SynthLoopError(
            "invalid-loop-config",
            f"doc_kind must be 'spec' or 'research', got {doc_kind!r}",
            exit_code=2,
        )
    if isinstance(cap, bool) or not isinstance(cap, int) or cap < 0:
        raise SynthLoopError(
            "invalid-cap",
            f"refinement loop cap must be a non-negative integer (got {cap!r})",
            exit_code=2,
        )

    eff_ledger = (
        ledger if ledger is not None else FindingsLedger.load(comp, run_id=eff_run_id)
    )
    eff_seq = dispatch_id_seq if dispatch_id_seq is not None else DispatchIdSequence(1)
    eff_token = delimiter_token or _synth_templates.generate_delimiter_token()
    ob_ids = _extract_obligation_ids(obligations)
    ob_text = _format_obligations_block(obligations)

    raw_ind = (
        independence_base
        if independence_base is not None
        else ("self-reviewed" if reviewer.label == author.label else "cross-reviewed")
    )
    eff_ind = _synth_dispatch.format_independence_label(
        raw_ind, author.effective_isolation
    )

    # Cap 0 -> skipped (never converged)
    if cap == 0:
        open_mat = eff_ledger.open_material_for_doc(doc_id6, repo)
        return LoopResult(
            doc_id6=doc_id6,
            doc_kind=doc_kind,
            is_working_document=is_working_document,
            outcome="skipped",
            iterations=0,
            cap=0,
            final_revision=int(initial_revision),
            final_body=initial_body,
            final_coverage=dict(initial_coverage)
            if initial_coverage is not None
            else None,
            reviewer_label=None,
            independence_label=_synth_dispatch.format_independence_label(
                "independent", author.effective_isolation
            ),
            assessment_id6=existing_assessment_id6,
            open_material=len(open_mat),
            findings=tuple(copy.deepcopy(open_mat)),
            blocks_clean_finalize=is_working_document,
        )

    current_body = initial_body
    current_rev = int(initial_revision)
    current_coverage: Optional[Dict[str, Any]] = (
        dict(initial_coverage) if initial_coverage is not None else None
    )
    revision_texts: List[str] = (
        list(initial_revision_history)
        if initial_revision_history is not None
        else [initial_body]
    )
    if not revision_texts or revision_texts[-1] != initial_body:
        revision_texts.append(initial_body)

    assessment_id6: Optional[str] = existing_assessment_id6
    assessment_rounds: List[Dict[str, Any]] = (
        [dict(r) for r in existing_assessment_rounds]
        if existing_assessment_rounds
        else []
    )

    iterations = 0
    round_cursor = int(start_round_number) - 1
    review_dids: List[str] = []
    revise_dids: List[str] = []
    last_revise_disposed_ids: List[str] = []
    review_events_recorded = 0
    warnings: List[str] = []
    oscillation_detail: Optional[Dict[str, Any]] = None
    final_outcome = "failed"
    run_state_after: Optional[str] = None
    stop_reason_after: Optional[str] = None

    def _run_det_checks(
        body_text: str, cov: Optional[Mapping[str, Any]]
    ) -> List[Dict[str, Any]]:
        if is_working_document and deterministic_check_fn is not None:
            return [dict(d) for d in deterministic_check_fn(body_text, cov)]
        return check_candidate_deterministic(
            body_text,
            kind=doc_kind,
            obligation_ids=ob_ids,
            coverage=cov,
            end_marker_verified=True,
            outcome_valid=True,
        )

    def _record_capped_wall_clock(did_hint: Optional[str] = None) -> None:
        nonlocal run_state_after, stop_reason_after
        run_state_after = "capped"
        stop_reason_after = "max-seconds"
        if wall_clock is not None:
            _synth_state.append_event(
                rdir,
                "run-state-changed",
                {
                    "state": "capped",
                    "reason": "max-seconds",
                    "doc_id6": doc_id6,
                    "dispatch_id": did_hint,
                    "elapsed_active_s": round(wall_clock.elapsed_active_seconds(), 3),
                    "max_seconds": wall_clock.max_seconds,
                },
                run_id=eff_run_id,
                companion_dir=comp,
                repo_root=repo,
            )
            if (rdir / _synth_state.STATE_FILENAME).is_file():
                _synth_state.update_run_state_status(
                    rdir, "capped", reason="max-seconds"
                )

    def _record_capped_dispatches(did_hint: Optional[str] = None) -> None:
        nonlocal run_state_after, stop_reason_after
        run_state_after = "capped"
        stop_reason_after = "max-dispatches"
        _synth_state.append_event(
            rdir,
            "run-state-changed",
            {
                "state": "capped",
                "reason": "max-dispatches",
                "doc_id6": doc_id6,
                "dispatch_id": did_hint,
            },
            run_id=eff_run_id,
            companion_dir=comp,
            repo_root=repo,
        )
        if (rdir / _synth_state.STATE_FILENAME).is_file():
            _synth_state.update_run_state_status(
                rdir, "capped", reason="max-dispatches"
            )

    def _maybe_log_spec_event(round_num: int, verdict: str, summary_text: str) -> None:
        nonlocal review_events_recorded
        if is_working_document and doc_kind == "spec" and assessment_id6 is not None:
            record_spec_refinement_event(
                repo,
                spec_id6=doc_id6,
                round_number=round_num,
                verdict=verdict,
                assessment_id6=assessment_id6,
                run_id=eff_run_id,
                reviewer_label=reviewer.label,
                findings_summary=summary_text,
            )
            review_events_recorded += 1

    while iterations < cap:
        # Check wall-clock and dispatch counter BEFORE starting review dispatch
        if wall_clock is not None and wall_clock.is_exceeded():
            _record_capped_wall_clock()
            open_mat = eff_ledger.open_material_for_doc(doc_id6, repo)
            final_outcome = "capped-open" if open_mat else "capped-unverified"
            break
        if dispatch_counter is not None and dispatch_counter.remaining <= 0:
            _record_capped_dispatches()
            open_mat = eff_ledger.open_material_for_doc(doc_id6, repo)
            final_outcome = "capped-open" if open_mat else "capped-unverified"
            break

        # 1. Review dispatch in fresh ACE session
        review_did = eff_seq.next_id()
        prior_findings_json = json.dumps(
            eff_ledger.for_doc(doc_id6), indent=2, sort_keys=True
        )
        review_input_digest = _compute_input_digest(
            {
                "stage": "review",
                "doc_id6": doc_id6,
                "revision": current_rev,
                "body_sha256": _synth_state.sha256_text(current_body),
                "prior_findings": prior_findings_json,
            }
        )
        review_staged_paths: Optional[Dict[str, str]] = None
        review_input_files: Dict[str, Union[str, bytes]] = {
            "brief.md": brief_text,
            "obligations.md": ob_text,
            "document.md": current_body,
            "prior-findings.json": prior_findings_json,
        }
        if _synth_dispatch.normalize_runner_name(reviewer.runner) == "agy":
            prefix = _synth_templates.synth_inputs_dir_for(review_did)
            review_staged_paths = {
                "brief": f"{prefix}brief.md",
                "obligations": f"{prefix}obligations.md",
                "document": f"{prefix}document.md",
                "prior_findings": f"{prefix}prior-findings.json",
            }
        rendered_review = _synth_templates.render_prompt(
            "review",
            run_id=eff_run_id,
            dispatch_id=review_did,
            input_digest=review_input_digest,
            source_commit=source_commit,
            delimiter_token=eff_token,
            data_blocks={
                "brief": brief_text,
                "obligations": ob_text,
                "document": current_body,
                "prior_findings": prior_findings_json,
            },
            staged_input_paths=review_staged_paths,
            variables={
                "subject": doc_id6,
                "subject_revision": current_rev,
                "budget_summary": reviewer.budget_summary_text(),
            },
            runner=reviewer.runner,
            repo_root=repo,
            template_dir=template_dir,
            budget=reviewer.budget,
        )
        _synth_state.atomic_write_text(
            comp / "prompts" / f"{review_did}-review-{reviewer.label}.md",
            rendered_review.text,
        )
        review_timeout: Optional[float] = None
        if wall_clock is not None:
            rem_s = wall_clock.remaining_seconds()
            if rem_s is not None:
                review_timeout = max(0.05, rem_s)

        review_req = _synth_dispatch.DispatchRequest(
            run_id=eff_run_id,
            dispatch_id=review_did,
            stage="review",
            participant=reviewer.label,
            runner=reviewer.runner,
            model=reviewer.model_id,
            source_commit=source_commit,
            input_digest=review_input_digest,
            prompt_text=rendered_review.text,
            input_files=review_input_files,
            profile=reviewer.profile,
            variant=reviewer.variant,
            agent=reviewer.agent,
            id6=doc_id6,
            retry_budget=retry_budget,
            dispatch_timeout=review_timeout,
        )
        review_res = _synth_dispatch.run_dispatch(
            repo,
            rdir,
            review_req,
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
        review_dids.append(review_did)

        if review_res.status == "capped":
            run_state_after = "capped"
            stop_reason_after = review_res.waiting_reason or "max-dispatches"
            open_mat = eff_ledger.open_material_for_doc(doc_id6, repo)
            final_outcome = "capped-open" if open_mat else "capped-unverified"
            break
        if (
            review_res.status in ("interrupted", "cancelled")
            or review_res.waiting_reason
        ):
            run_state_after = review_res.run_state or review_res.status
            stop_reason_after = review_res.waiting_reason or review_res.status
            final_outcome = "failed"
            break
        if not review_res.ok or review_res.outcome is None:
            if wall_clock is not None and wall_clock.is_exceeded():
                _record_capped_wall_clock(review_did)
                open_mat = eff_ledger.open_material_for_doc(doc_id6, repo)
                final_outcome = "capped-open" if open_mat else "capped-unverified"
            else:
                final_outcome = "failed"
            break

        # Review validated -> increment iteration counter (R-30)
        iterations += 1
        round_cursor += 1
        review_outcome = review_res.outcome

        new_findings, reopened_findings, double_reopen = (
            merge_review_findings_into_ledger(
                eff_ledger,
                doc_id6=doc_id6,
                proposed_findings=review_outcome.findings,
                iteration=iterations,
                actor=reviewer.label,
                repo_root=repo,
            )
        )

        # Deterministic checks (R-34 (c)): if any fails despite zero reviewer findings, add material finding
        det_defects = _run_det_checks(current_body, current_coverage)
        det_allocated: List[Dict[str, Any]] = []
        if det_defects:
            det_new, det_reopened, det_double_reopen = (
                merge_review_findings_into_ledger(
                    eff_ledger,
                    doc_id6=doc_id6,
                    proposed_findings=det_defects,
                    iteration=iterations,
                    actor="deterministic-check",
                    repo_root=repo,
                    deduplicate_open=True,
                )
            )
            det_allocated.extend(det_new)
            det_allocated.extend(det_reopened)
            if double_reopen is None and det_double_reopen is not None:
                double_reopen = det_double_reopen

        eff_ledger.save(comp)

        # Publish / update assessment record for (doc_id6, reviewer)
        obs_model = (
            review_res.observed.get("model")
            if isinstance(review_res.observed, Mapping)
            else None
        )
        obs_variant = (
            review_res.observed.get("variant")
            if isinstance(review_res.observed, Mapping)
            else None
        )
        assessment_rounds.append(
            {
                "iteration": iterations,
                "stage": "review",
                "subject_revision": current_rev,
                "findings": copy.deepcopy(
                    new_findings + reopened_findings + det_allocated
                ),
            }
        )
        assessment_id6, _ = _publish_or_update_assessment(
            repo,
            rdir,
            companion_dir=comp,
            set_id=set_id,
            base_slug=base_slug,
            doc_id6=doc_id6,
            reviewer=reviewer,
            rounds=assessment_rounds,
            existing_assessment_id6=assessment_id6,
            is_working_document=is_working_document,
            assurance=mode,
            identity_class=review_res.identity_class,
            observed_model=obs_model,
            observed_variant=obs_variant,
            run_id=eff_run_id,
        )

        # Check double-reopen oscillation (R-35)
        if double_reopen is not None:
            oscillation_detail = double_reopen
            final_outcome = "oscillating"
            warnings.append("oscillating")
            _maybe_log_spec_event(
                round_cursor,
                "oscillating",
                f"finding {double_reopen['finding_id']} reopened a second time",
            )
            break

        # Evaluate R-34 convergence
        new_or_reopened_material = [
            f
            for f in (new_findings + reopened_findings + det_allocated)
            if _synth_outcome.is_finding_material(
                str(f["severity"]), str(f["class"]), repo
            )
        ]
        open_material_now = eff_ledger.open_material_for_doc(doc_id6, repo)
        if not new_or_reopened_material and not open_material_now and not det_defects:
            final_outcome = "converged"
            _maybe_log_spec_event(
                round_cursor,
                "converged",
                f"iteration {iterations}: zero open material findings; deterministic checks passed",
            )
            break

        # Check wall-clock / dispatch counter BEFORE starting revise dispatch
        if wall_clock is not None and wall_clock.is_exceeded():
            _record_capped_wall_clock()
            final_outcome = "capped-open"
            _maybe_log_spec_event(
                round_cursor,
                "capped-open",
                f"max-seconds reached before revise with {len(open_material_now)} open material finding(s)",
            )
            break
        if dispatch_counter is not None and dispatch_counter.remaining <= 0:
            _record_capped_dispatches()
            final_outcome = "capped-open"
            _maybe_log_spec_event(
                round_cursor,
                "capped-open",
                f"max-dispatches reached before revise with {len(open_material_now)} open material finding(s)",
            )
            break

        # 2. Revise dispatch by the author in a fresh ACE session
        revise_did = eff_seq.next_id()
        open_mat_ids = [str(f["id"]) for f in open_material_now]
        open_findings_json = json.dumps(open_material_now, indent=2, sort_keys=True)
        revise_input_digest = _compute_input_digest(
            {
                "stage": "revise",
                "doc_id6": doc_id6,
                "revision": current_rev,
                "body_sha256": _synth_state.sha256_text(current_body),
                "open_findings": open_findings_json,
            }
        )
        revise_staged_paths: Optional[Dict[str, str]] = None
        revise_input_files: Dict[str, Union[str, bytes]] = {
            "brief.md": brief_text,
            "obligations.md": ob_text,
            "document.md": current_body,
            "open-findings.json": open_findings_json,
        }
        if _synth_dispatch.normalize_runner_name(author.runner) == "agy":
            prefix = _synth_templates.synth_inputs_dir_for(revise_did)
            revise_staged_paths = {
                "brief": f"{prefix}brief.md",
                "obligations": f"{prefix}obligations.md",
                "document": f"{prefix}document.md",
                "open_findings": f"{prefix}open-findings.json",
            }
        rendered_revise = _synth_templates.render_prompt(
            "revise",
            run_id=eff_run_id,
            dispatch_id=revise_did,
            input_digest=revise_input_digest,
            source_commit=source_commit,
            delimiter_token=eff_token,
            data_blocks={
                "brief": brief_text,
                "obligations": ob_text,
                "document": current_body,
                "open_findings": open_findings_json,
            },
            staged_input_paths=revise_staged_paths,
            variables={
                "subject": doc_id6,
                "subject_revision": current_rev,
                "budget_summary": author.budget_summary_text(),
            },
            runner=author.runner,
            repo_root=repo,
            template_dir=template_dir,
            budget=author.budget,
        )
        _synth_state.atomic_write_text(
            comp / "prompts" / f"{revise_did}-revise-{author.label}.md",
            rendered_revise.text,
        )
        revise_timeout: Optional[float] = None
        if wall_clock is not None:
            rem_s = wall_clock.remaining_seconds()
            if rem_s is not None:
                revise_timeout = max(0.05, rem_s)

        revise_req = _synth_dispatch.DispatchRequest(
            run_id=eff_run_id,
            dispatch_id=revise_did,
            stage="revise",
            participant=author.label,
            runner=author.runner,
            model=author.model_id,
            source_commit=source_commit,
            input_digest=revise_input_digest,
            prompt_text=rendered_revise.text,
            input_files=revise_input_files,
            profile=author.profile,
            variant=author.variant,
            agent=author.agent,
            open_material_finding_ids=open_mat_ids,
            id6=doc_id6,
            retry_budget=retry_budget,
            dispatch_timeout=revise_timeout,
        )
        revise_res = _synth_dispatch.run_dispatch(
            repo,
            rdir,
            revise_req,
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
        revise_dids.append(revise_did)

        if revise_res.status == "capped":
            run_state_after = "capped"
            stop_reason_after = revise_res.waiting_reason or "max-dispatches"
            final_outcome = "capped-open"
            _maybe_log_spec_event(
                round_cursor,
                "capped-open",
                f"revise blocked by {stop_reason_after} with {len(open_material_now)} open material finding(s)",
            )
            break
        if (
            revise_res.status in ("interrupted", "cancelled")
            or revise_res.waiting_reason
        ):
            run_state_after = revise_res.run_state or revise_res.status
            stop_reason_after = revise_res.waiting_reason or revise_res.status
            final_outcome = "failed"
            break
        if (
            not revise_res.ok
            or revise_res.outcome is None
            or not revise_res.outcome.documents
        ):
            if wall_clock is not None and wall_clock.is_exceeded():
                _record_capped_wall_clock(revise_did)
                final_outcome = "capped-open"
                _maybe_log_spec_event(
                    round_cursor,
                    "capped-open",
                    f"max-seconds reached during revise with {len(open_material_now)} open material finding(s)",
                )
            else:
                final_outcome = "failed"
                _maybe_log_spec_event(
                    round_cursor,
                    "failed",
                    f"revise dispatch {revise_did} failed ({revise_res.failure_class})",
                )
            break

        # Apply validated revise dispositions and update record revision
        revise_outcome = revise_res.outcome
        last_revise_disposed_ids = []
        for disp_entry in revise_outcome.dispositions:
            fid = disp_entry["id"]
            new_disp = disp_entry["disposition"]
            target_f = eff_ledger.find_by_id(fid)
            if target_f is not None:
                target_f["disposition"] = new_disp
                if "section" in disp_entry:
                    target_f["section"] = disp_entry["section"]
                if "rationale" in disp_entry:
                    target_f["rationale"] = disp_entry["rationale"]
                if "open_question_id" in disp_entry:
                    target_f["open_question_id"] = disp_entry["open_question_id"]
                target_f.setdefault("history", []).append(
                    {
                        "iteration": iterations,
                        "actor": author.label,
                        "disposition": new_disp,
                    }
                )
            if new_disp in ("fixed", "rejected"):
                last_revise_disposed_ids.append(fid)

        new_body = revise_outcome.documents[0].publishable_text
        rev_actor: Dict[str, Any] = {"tool": "aw synth", "run_id": eff_run_id}
        if isinstance(revise_res.observed, Mapping):
            if revise_res.observed.get("model"):
                rev_actor["model"] = revise_res.observed["model"]
            if revise_res.observed.get("variant"):
                rev_actor["variant"] = revise_res.observed["variant"]

        rev_rec = _synth_state.update_revision(
            repo,
            rdir,
            id6=doc_id6,
            new_body=new_body,
            companion_dir=comp,
            actor=rev_actor,
            run_id=eff_run_id,
        )
        current_body = new_body
        current_rev = rev_rec.revision
        if revise_outcome.coverage is not None:
            current_coverage = dict(revise_outcome.coverage)
        revision_texts.append(current_body)

        # Run optional post-revise hook (e.g. synth-refine matrix target-missing check)
        if post_revise_hook is not None:
            hook_findings = list(
                post_revise_hook(current_body, current_rev, revise_outcome)
            )
            if hook_findings:
                merge_review_findings_into_ledger(
                    eff_ledger,
                    doc_id6=doc_id6,
                    proposed_findings=hook_findings,
                    iteration=iterations,
                    actor="deterministic-check",
                    repo_root=repo,
                )

        eff_ledger.save(comp)

        # Check R-35 section SHA-256 oscillation
        rev_history_base = max(0, current_rev - (len(revision_texts) - 1))
        osc = detect_section_oscillation(revision_texts, base_revision=rev_history_base)
        if osc is not None:
            oscillation_detail = osc
            final_outcome = "oscillating"
            warnings.append("oscillating")
            _maybe_log_spec_event(
                round_cursor,
                "oscillating",
                f"section {osc['section']} restored revision {osc['restored_from']} at revision {osc['revision']}",
            )
            break

        # If more iterations remain, log intermediate spec refinement event and continue
        if iterations < cap:
            _maybe_log_spec_event(
                round_cursor,
                INTERMEDIATE_ROUND_VERDICT,
                f"iteration {iterations}: revised {len(revise_outcome.dispositions)} finding(s)",
            )
            continue

        # Reached cap after revise (no later review verified these dispositions -> R-36)
        open_after = eff_ledger.open_material_for_doc(doc_id6, repo)
        if open_after:
            final_outcome = "capped-open"
        else:
            final_outcome = "capped-unverified"
        _maybe_log_spec_event(
            round_cursor,
            final_outcome,
            f"cap {cap} reached with {len(open_after)} open material finding(s)",
        )
        break

    # Finalize R-36 cap diagnostics and machine fields
    final_open_material = eff_ledger.open_material_for_doc(doc_id6, repo)
    warning_block: Optional[str] = None
    next_cmds: Tuple[str, ...] = ()
    unverified_ids: Tuple[str, ...] = ()

    if final_outcome == "capped-open":
        warning_block, next_cmds = format_capped_open_warning_block(
            doc_id6=doc_id6,
            doc_kind=doc_kind,
            is_working_document=is_working_document,
            cap=cap,
            open_material_findings=final_open_material,
            run_id=eff_run_id,
            brief_path=brief_path,
        )
    elif final_outcome == "capped-unverified":
        if "fixes-unverified" not in warnings:
            warnings.append("fixes-unverified")
        unverified_ids = tuple(last_revise_disposed_ids)

    blocks_clean = bool(is_working_document and final_outcome != "converged")

    return LoopResult(
        doc_id6=doc_id6,
        doc_kind=doc_kind,
        is_working_document=is_working_document,
        outcome=final_outcome,
        iterations=iterations,
        cap=cap,
        final_revision=current_rev,
        final_body=current_body,
        final_coverage=current_coverage,
        reviewer_label=reviewer.label,
        independence_label=eff_ind,
        assessment_id6=assessment_id6,
        open_material=len(final_open_material),
        findings=tuple(copy.deepcopy(final_open_material)),
        unverified_finding_ids=unverified_ids,
        warnings=tuple(warnings),
        warning_block=warning_block,
        next=next_cmds,
        oscillation_detail=oscillation_detail,
        run_state=run_state_after,
        stop_reason=stop_reason_after,
        review_dispatch_ids=tuple(review_dids),
        revise_dispatch_ids=tuple(revise_dids),
        review_events_recorded=review_events_recorded,
        blocks_clean_finalize=blocks_clean,
    )


# ==================================================================================================
# 6. Unit splitting, deterministic assembly, integration review, and context-overflow (E-02)
# ==================================================================================================


def _coerce_obligation(item: Any) -> _synth_freeze.BriefObligation:
    if isinstance(item, _synth_freeze.BriefObligation):
        return item
    if isinstance(item, Mapping):
        return _synth_freeze.BriefObligation(
            id=str(item["id"]),
            section=str(item.get("section") or "General"),
            text=str(item.get("text") or ""),
            line=int(item.get("line") or 0),
        )
    raise SynthLoopError(
        "invalid-obligation",
        f"unsupported obligation entry {item!r}",
        exit_code=2,
    )


def _topological_sort_ids(
    ordered_ids: Sequence[str],
    deps: Mapping[str, Sequence[str]],
) -> List[str]:
    """Kahn's topological sort preserving document order on ties; raises on cycles."""
    id_set = set(ordered_ids)
    rank = {oid: idx for idx, oid in enumerate(ordered_ids)}
    in_degree: Dict[str, int] = {oid: 0 for oid in ordered_ids}
    adj: Dict[str, List[str]] = {oid: [] for oid in ordered_ids}

    for node in ordered_ids:
        for dep in deps.get(node, ()):
            if dep == node:
                raise SynthLoopError(
                    "dependency-cycle",
                    f"obligation {node!r} declares a self-dependency cycle",
                    exit_code=2,
                    detail={"cycle": [node]},
                )
            if dep not in id_set:
                raise SynthLoopError(
                    "invalid-dependency",
                    f"obligation {node!r} depends on unknown obligation {dep!r}",
                    exit_code=2,
                    detail={"obligation": node, "dependency": dep},
                )
            adj[dep].append(node)
            in_degree[node] += 1

    ready: List[str] = sorted(
        [oid for oid, deg in in_degree.items() if deg == 0], key=lambda x: rank[x]
    )
    result: List[str] = []
    while ready:
        cur = ready.pop(0)
        result.append(cur)
        for nxt in adj[cur]:
            in_degree[nxt] -= 1
            if in_degree[nxt] == 0:
                ready.append(nxt)
                ready.sort(key=lambda x: rank[x])

    if len(result) != len(ordered_ids):
        remaining = [oid for oid in ordered_ids if in_degree[oid] > 0]
        raise SynthLoopError(
            "dependency-cycle",
            f"declared obligation dependencies contain a cycle involving: {', '.join(remaining)}",
            exit_code=2,
            detail={"cycle": remaining},
        )
    return result


def _estimate_unit_tokens(
    unit_obs: Sequence[_synth_freeze.BriefObligation],
    *,
    shared_prompt_bytes: int,
    full_obligations_bytes: int,
    per_obligation_bytes: Mapping[str, int],
    repo_files_bytes: int,
    read_factor: float,
) -> int:
    assigned_bytes = sum(per_obligation_bytes.get(o.id, 0) for o in unit_obs)
    return _synth_budget.estimate_packet_tokens(
        prompt_bytes=shared_prompt_bytes + full_obligations_bytes,
        inline_bytes=assigned_bytes,
        repo_files_bytes=repo_files_bytes,
        read_factor=read_factor,
    )


def partition_obligations_into_units(
    obligations: Sequence[Any],
    budget: _synth_budget.ParticipantBudget,
    *,
    shared_brief_bytes: int,
    prompt_overhead_bytes: int = 0,
    repo_files_bytes: int = 0,
    read_factor: float = _synth_budget.DEFAULT_READ_FACTOR,
    per_obligation_expansion_bytes: int = 0,
    dependencies: Optional[Mapping[str, Sequence[str]]] = None,
    doc_id6: str = "pending",
    participant_label: Optional[str] = None,
) -> UnitPartitionPlan:
    """Partition brief obligations B-1..B-n into the smallest valid unit count k (R-52).

    - Fits every unit within ``max_input_tokens * (1 - reserve_fraction)`` via
      ``synth_budget.estimate_packet_tokens``;
    - Enforces at most 12 obligations per unit when ``task_size == "small"`` and
      ``len(obligations) > 12``;
    - Keeps obligations under one brief heading together where possible;
    - Assigns every obligation to exactly one unit;
    - Orders units topologically by declared dependencies (failing closed on cycles or
      when a single obligation exceeds the participant's usable token budget).
    """
    if not obligations:
        raise SynthLoopError(
            "invalid-obligations",
            "cannot partition an empty obligations list",
            exit_code=2,
        )
    obs = [_coerce_obligation(o) for o in obligations]
    seen_ids: Set[str] = set()
    for o in obs:
        if not _OBLIGATION_ID_RE.match(o.id):
            raise SynthLoopError(
                "invalid-obligation",
                f"invalid obligation ID {o.id!r}; expected B-<n>",
                exit_code=2,
            )
        if o.id in seen_ids:
            raise SynthLoopError(
                "invalid-obligation",
                f"duplicate obligation ID {o.id!r}",
                exit_code=2,
            )
        seen_ids.add(o.id)

    deps_map: Dict[str, List[str]] = {
        str(k): [str(d) for d in v] for k, v in (dependencies or {}).items()
    }
    ob_by_id = {o.id: o for o in obs}
    topo_ids = _topological_sort_ids([o.id for o in obs], deps_map)
    topo_obs = [ob_by_id[oid] for oid in topo_ids]

    label = participant_label or budget.label
    usable = budget.usable_input_tokens
    full_ob_text = _format_obligations_block(obs)
    full_ob_bytes = len(full_ob_text.encode("utf-8"))
    shared_bytes = int(shared_brief_bytes) + int(prompt_overhead_bytes)

    per_ob_bytes: Dict[str, int] = {
        o.id: len(f"- {o.id} ({o.section}): {o.text}\n".encode("utf-8"))
        + max(0, int(per_obligation_expansion_bytes))
        for o in obs
    }

    # Check single-obligation feasibility (fail closed to context-overflow)
    for o in topo_obs:
        single_est = _estimate_unit_tokens(
            [o],
            shared_prompt_bytes=shared_bytes,
            full_obligations_bytes=full_ob_bytes,
            per_obligation_bytes=per_ob_bytes,
            repo_files_bytes=repo_files_bytes,
            read_factor=read_factor,
        )
        if single_est > usable:
            raise SynthLoopError(
                "context-overflow",
                f"single obligation {o.id} for {label!r} requires ~{single_est} heuristic "
                f"tokens, exceeding usable budget {usable:.0f} tokens",
                exit_code=1,
                detail={
                    "waiting_reason": "context-overflow",
                    "document": f"{doc_id6}:{o.id}",
                    "participant": label,
                    "estimated_tokens": single_est,
                    "largest_budget_tokens": usable,
                },
            )

    # Check if unsplit fits (R-56)
    total_est = _estimate_unit_tokens(
        topo_obs,
        shared_prompt_bytes=shared_bytes,
        full_obligations_bytes=full_ob_bytes,
        per_obligation_bytes=per_ob_bytes,
        repo_files_bytes=repo_files_bytes,
        read_factor=read_factor,
    )
    max_per_unit = (
        SMALL_TASK_OBLIGATION_LIMIT
        if budget.task_size == "small" and len(topo_obs) > SMALL_TASK_OBLIGATION_LIMIT
        else len(topo_obs)
    )
    if total_est <= usable and len(topo_obs) <= max_per_unit:
        return UnitPartitionPlan(
            doc_id6=doc_id6,
            participant=label,
            units=(
                UnitAssignment(
                    unit_id="u01",
                    obligations=tuple(topo_obs),
                    depends_on=(),
                    estimated_tokens=total_est,
                ),
            ),
            split_reason=None,
        )

    split_reason = (
        "packet-exceeds-budget" if total_est > usable else "small-task-obligation-limit"
    )

    def _fits_bucket(bucket: Sequence[_synth_freeze.BriefObligation]) -> bool:
        if len(bucket) > max_per_unit:
            return False
        est = _estimate_unit_tokens(
            bucket,
            shared_prompt_bytes=shared_bytes,
            full_obligations_bytes=full_ob_bytes,
            per_obligation_bytes=per_ob_bytes,
            repo_files_bytes=repo_files_bytes,
            read_factor=read_factor,
        )
        return est <= usable

    # Optimal contiguous DP partitioning: strictly minimizes unit count k first, and
    # among all k-unit partitions strictly minimizes the number of split brief headings.
    n_obs = len(topo_obs)
    inf_cost = (n_obs + 1, n_obs + 1)
    dp_cost: List[Tuple[int, int]] = [inf_cost] * (n_obs + 1)
    dp_prev: List[int] = [-1] * (n_obs + 1)
    dp_cost[0] = (0, 0)

    for end_idx in range(1, n_obs + 1):
        best_cost = inf_cost
        best_start = -1
        for start_idx in range(end_idx - 1, -1, -1):
            if end_idx - start_idx > max_per_unit:
                break
            if not _fits_bucket(topo_obs[start_idx:end_idx]):
                break
            prev_units, prev_splits = dp_cost[start_idx]
            if prev_units >= inf_cost[0]:
                continue
            heading_split = (
                1
                if (
                    start_idx > 0
                    and topo_obs[start_idx - 1].section == topo_obs[start_idx].section
                )
                else 0
            )
            cand_cost = (prev_units + 1, prev_splits + heading_split)
            if cand_cost < best_cost:
                best_cost = cand_cost
                best_start = start_idx
        dp_cost[end_idx] = best_cost
        dp_prev[end_idx] = best_start

    buckets: List[List[_synth_freeze.BriefObligation]] = []
    cur_end = n_obs
    while cur_end > 0:
        cur_start = dp_prev[cur_end]
        if cur_start < 0:
            raise SynthLoopError(
                "context-overflow",
                f"unable to partition obligations within budget for {label!r}",
                exit_code=1,
            )
        buckets.append(list(topo_obs[cur_start:cur_end]))
        cur_end = cur_start
    buckets.reverse()

    # Compute inter-unit dependencies and verify topological unit order
    ob_to_bucket: Dict[str, int] = {}
    for b_idx, bucket in enumerate(buckets):
        for o in bucket:
            ob_to_bucket[o.id] = b_idx

    unit_deps_by_idx: Dict[int, Set[int]] = {i: set() for i in range(len(buckets))}
    for b_idx, bucket in enumerate(buckets):
        for o in bucket:
            for dep_ob in deps_map.get(o.id, ()):
                dep_b = ob_to_bucket[dep_ob]
                if dep_b != b_idx:
                    unit_deps_by_idx[b_idx].add(dep_b)

    # Topological sort over unit buckets (guaranteed acyclic because buckets respect topo_obs order)
    temp_ids = [f"b{i}" for i in range(len(buckets))]
    temp_deps = {
        f"b{i}": [f"b{d}" for d in sorted(unit_deps_by_idx[i])]
        for i in range(len(buckets))
    }
    ordered_temp = _topological_sort_ids(temp_ids, temp_deps)
    old_to_new_unit_id: Dict[int, str] = {}
    ordered_buckets: List[Tuple[int, str, List[_synth_freeze.BriefObligation]]] = []
    for new_pos, t_id in enumerate(ordered_temp, start=1):
        old_idx = int(t_id[1:])
        uid = f"u{new_pos:02d}"
        old_to_new_unit_id[old_idx] = uid
        ordered_buckets.append((old_idx, uid, buckets[old_idx]))

    assignments: List[UnitAssignment] = []
    for old_idx, uid, bucket in ordered_buckets:
        dep_uids = tuple(
            sorted(old_to_new_unit_id[d] for d in unit_deps_by_idx[old_idx])
        )
        est = _estimate_unit_tokens(
            bucket,
            shared_prompt_bytes=shared_bytes,
            full_obligations_bytes=full_ob_bytes,
            per_obligation_bytes=per_ob_bytes,
            repo_files_bytes=repo_files_bytes,
            read_factor=read_factor,
        )
        assignments.append(
            UnitAssignment(
                unit_id=uid,
                obligations=tuple(bucket),
                depends_on=dep_uids,
                estimated_tokens=est,
            )
        )

    return UnitPartitionPlan(
        doc_id6=doc_id6,
        participant=label,
        units=tuple(assignments),
        split_reason=split_reason,
    )


def build_unit_assignment_context(
    plan: UnitPartitionPlan,
    unit: UnitAssignment,
    *,
    all_obligations: Sequence[Any],
) -> Dict[str, Any]:
    """Build the per-unit context giving shared brief obligations plus this unit's assigned subset."""
    return {
        "unit_id": unit.unit_id,
        "unit_count": len(plan.units),
        "assigned_obligations": [o.to_dict() for o in unit.obligations],
        "assigned_ids": list(unit.obligation_ids),
        "all_obligations": [_coerce_obligation(o).to_dict() for o in all_obligations],
        "depends_on": list(unit.depends_on),
    }


def write_unit_output(
    companion_dir: Path,
    *,
    doc_id6: str,
    unit_id: str,
    body: str,
) -> Tuple[Path, str, str]:
    """Atomically write <C>/units/<doc_id6>-<unit_id>.md and return (path, rel_path, sha256)."""
    comp = Path(companion_dir)
    rel = f"units/{doc_id6}-{unit_id}.md"
    target = comp / rel
    _synth_state.atomic_write_text(target, body)
    return target, rel, _synth_state.sha256_text(body)


def write_unit_index(
    companion_dir: Path,
    *,
    run_id: str,
    plan: UnitPartitionPlan,
    unit_records: Optional[Mapping[str, Mapping[str, Any]]] = None,
    assembled_sha256: Optional[str] = None,
) -> Path:
    """Atomically write <C>/units/<doc_id6>-index.json conforming to unit-index.json schema."""
    comp = Path(companion_dir)
    target = comp / "units" / f"{plan.doc_id6}-index.json"
    doc = plan.to_index_document(
        run_id=run_id,
        unit_records=unit_records,
        assembled_sha256=assembled_sha256,
    )
    _synth_state.atomic_write_json(target, doc)
    return target


def assemble_split_units(
    companion_dir: Path,
    *,
    doc_id6: str,
    expected_obligation_ids: Sequence[str],
    unit_coverages: Mapping[str, Mapping[str, Any]],
) -> AssembledCandidate:
    """Assemble split unit outputs in manifest order with strict completeness checks (R-53).

    Fails with:
    - ``SynthLoopError("unit-missing", ...)`` if any unit listed in ``<C>/units/<id6>-index.json``
      is missing on disk, empty, unvalidated, or digest-mismatched;
    - ``SynthLoopError("assembly-failed", ...)`` if the union of unit coverage maps does not
      partition ``expected_obligation_ids`` with zero missing or duplicated obligations.
    """
    comp = Path(companion_dir)
    index_path = comp / "units" / f"{doc_id6}-index.json"
    if not index_path.is_file():
        raise SynthLoopError(
            "unit-missing",
            f"unit index manifest not found for {doc_id6}: units/{doc_id6}-index.json",
            exit_code=1,
            detail={"doc_id6": doc_id6, "participant_failed": True},
        )

    try:
        index_doc = json.loads(index_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SynthLoopError(
            "assembly-failed",
            f"cannot parse unit index for {doc_id6}: {exc}",
            exit_code=1,
            detail={"doc_id6": doc_id6, "participant_failed": True},
        ) from exc

    units_raw = index_doc.get("units")
    if not isinstance(units_raw, list) or not units_raw:
        raise SynthLoopError(
            "assembly-failed",
            f"unit index for {doc_id6} contains no units",
            exit_code=1,
            detail={"doc_id6": doc_id6, "participant_failed": True},
        )

    participant = str(index_doc.get("participant") or "unknown")
    missing_units: List[str] = []
    unit_texts: List[str] = []
    unit_ids: List[str] = []

    for entry in units_raw:
        if not isinstance(entry, Mapping):
            raise SynthLoopError(
                "assembly-failed",
                f"malformed unit entry in index for {doc_id6}",
                exit_code=1,
                detail={"doc_id6": doc_id6, "participant_failed": True},
            )
        uid = str(entry.get("unit_id") or "")
        unit_ids.append(uid)
        status = str(entry.get("status") or "")
        rel_path = entry.get("path") or f"units/{doc_id6}-{uid}.md"
        unit_file = comp / str(rel_path)

        if (
            status not in ("finished", "validated", "published")
            or not unit_file.is_file()
        ):
            missing_units.append(uid or str(rel_path))
            continue
        body = unit_file.read_text(encoding="utf-8")
        if not body.strip():
            missing_units.append(uid or str(rel_path))
            continue
        declared_sha = entry.get("sha256")
        if isinstance(declared_sha, str) and declared_sha:
            actual_sha = _synth_state.sha256_text(body)
            if actual_sha != declared_sha:
                missing_units.append(uid)
                continue
        unit_texts.append(body.rstrip("\n"))

    if missing_units:
        raise SynthLoopError(
            "unit-missing",
            f"candidate {doc_id6} ({participant}) failed assembly: missing or unvalidated "
            f"unit(s): {', '.join(missing_units)}",
            exit_code=1,
            detail={
                "doc_id6": doc_id6,
                "participant": participant,
                "missing_units": missing_units,
                "participant_failed": True,
            },
        )

    # Verify union of unit coverage maps partitions expected_obligation_ids exactly once
    expected_set = set(expected_obligation_ids)
    merged_coverage: Dict[str, List[str]] = {}
    duplicated: List[str] = []
    unexpected: List[str] = []

    for uid in unit_ids:
        cov = unit_coverages.get(uid)
        if not isinstance(cov, Mapping):
            raise SynthLoopError(
                "assembly-failed",
                f"unit {uid} of {doc_id6} is missing a coverage map",
                exit_code=1,
                detail={
                    "doc_id6": doc_id6,
                    "participant": participant,
                    "unit_id": uid,
                    "participant_failed": True,
                },
            )
        for ob_id, anchors_raw in cov.items():
            ob_key = str(ob_id).strip()
            if isinstance(anchors_raw, str):
                anchors = [anchors_raw.strip()] if anchors_raw.strip() else []
            elif isinstance(anchors_raw, Sequence) and not isinstance(
                anchors_raw, (bytes, bytearray)
            ):
                anchors = [str(a).strip() for a in anchors_raw if str(a).strip()]
            else:
                anchors = []
            if not anchors:
                continue
            if ob_key in merged_coverage:
                duplicated.append(ob_key)
            else:
                merged_coverage[ob_key] = anchors
            if expected_set and ob_key not in expected_set:
                unexpected.append(ob_key)

    missing_obs = [oid for oid in expected_obligation_ids if oid not in merged_coverage]
    if missing_obs or duplicated or unexpected:
        parts: List[str] = []
        if missing_obs:
            parts.append(f"missing obligations: {', '.join(missing_obs)}")
        if duplicated:
            parts.append(
                f"duplicated obligations: {', '.join(sorted(set(duplicated)))}"
            )
        if unexpected:
            parts.append(
                f"unexpected obligations: {', '.join(sorted(set(unexpected)))}"
            )
        raise SynthLoopError(
            "assembly-failed",
            f"candidate {doc_id6} ({participant}) coverage partition mismatch: {'; '.join(parts)}",
            exit_code=1,
            detail={
                "doc_id6": doc_id6,
                "participant": participant,
                "missing_obligations": missing_obs,
                "duplicated_obligations": sorted(set(duplicated)),
                "unexpected_obligations": sorted(set(unexpected)),
                "participant_failed": True,
            },
        )

    assembled_body = "\n\n".join(unit_texts) + "\n"
    assembled_sha = _synth_state.sha256_text(assembled_body)
    index_doc["assembled_sha256"] = assembled_sha
    _synth_state.atomic_write_json(index_path, index_doc)

    return AssembledCandidate(
        doc_id6=doc_id6,
        participant=participant,
        body=assembled_body,
        sha256=assembled_sha,
        coverage=merged_coverage,
        unit_index_path=index_path,
        unit_ids=tuple(unit_ids),
    )


def run_integration_review(
    repo_root: Path,
    run_dir: Path,
    *,
    companion_dir: Path,
    set_id: str,
    base_slug: str,
    doc_id6: str,
    assembled_body: str,
    unit_index_path: Path,
    brief_text: str,
    obligations: Sequence[Any],
    source_commit: str,
    author: ParticipantHandle,
    refine_cap: int,
    participant_count: int,
    mode: str = "thorough",
    initial_coverage: Optional[Mapping[str, Any]] = None,
    ledger: Optional[FindingsLedger] = None,
    dispatch_counter: Optional[_synth_dispatch.DispatchCounter] = None,
    wall_clock: Optional[ActiveWallClock] = None,
    dispatch_id_seq: Optional[DispatchIdSequence] = None,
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
) -> IntegrationReviewResult:
    """Run one author-faceted integrate-review dispatch after unit assembly (R-53).

    Publishes iteration-0 findings in an ``assessment`` record carrying the author's D177
    facets (separate from any later cross-review assessment). When ``refine_cap == 0`` or
    ``participant_count == 1`` and open material findings exist, sends one author ``revise``
    dispatch (decrementing the shared dispatch counter).
    """
    repo = Path(repo_root)
    rdir = Path(run_dir)
    comp = Path(companion_dir)
    eff_run_id = run_id or rdir.name
    eff_ledger = (
        ledger if ledger is not None else FindingsLedger.load(comp, run_id=eff_run_id)
    )
    eff_seq = dispatch_id_seq if dispatch_id_seq is not None else DispatchIdSequence(1)
    eff_token = delimiter_token or _synth_templates.generate_delimiter_token()
    ob_text = _format_obligations_block(obligations)
    unit_index_text = Path(unit_index_path).read_text(encoding="utf-8")

    if wall_clock is not None and wall_clock.is_exceeded():
        _synth_state.append_event(
            rdir,
            "run-state-changed",
            {
                "state": "capped",
                "reason": "max-seconds",
                "doc_id6": doc_id6,
                "stage": "integrate-review",
            },
            run_id=eff_run_id,
            companion_dir=comp,
            repo_root=repo,
        )
        if (rdir / _synth_state.STATE_FILENAME).is_file():
            _synth_state.update_run_state_status(rdir, "capped", reason="max-seconds")
        raise SynthLoopError(
            "max-seconds",
            f"active wall-clock limit reached before integration review for {doc_id6}",
            exit_code=1,
        )

    int_did = eff_seq.next_id()
    int_input_digest = _compute_input_digest(
        {
            "stage": "integrate-review",
            "doc_id6": doc_id6,
            "body_sha256": _synth_state.sha256_text(assembled_body),
            "unit_index_sha256": _synth_state.sha256_text(unit_index_text),
        }
    )
    int_staged: Optional[Dict[str, str]] = None
    int_files: Dict[str, Union[str, bytes]] = {
        "brief.md": brief_text,
        "obligations.md": ob_text,
        "document.md": assembled_body,
        "unit-index.json": unit_index_text,
    }
    if _synth_dispatch.normalize_runner_name(author.runner) == "agy":
        prefix = _synth_templates.synth_inputs_dir_for(int_did)
        int_staged = {
            "brief": f"{prefix}brief.md",
            "obligations": f"{prefix}obligations.md",
            "document": f"{prefix}document.md",
            "unit_index": f"{prefix}unit-index.json",
        }

    rendered_int = _synth_templates.render_prompt(
        "integrate-review",
        run_id=eff_run_id,
        dispatch_id=int_did,
        input_digest=int_input_digest,
        source_commit=source_commit,
        delimiter_token=eff_token,
        data_blocks={
            "brief": brief_text,
            "obligations": ob_text,
            "document": assembled_body,
            "unit_index": unit_index_text,
        },
        staged_input_paths=int_staged,
        variables={
            "subject": doc_id6,
            "subject_revision": 0,
            "budget_summary": author.budget_summary_text(),
        },
        runner=author.runner,
        repo_root=repo,
        template_dir=template_dir,
        budget=author.budget,
    )
    _synth_state.atomic_write_text(
        comp / "prompts" / f"{int_did}-integrate-review-{author.label}.md",
        rendered_int.text,
    )

    int_timeout: Optional[float] = None
    if wall_clock is not None:
        rem_s = wall_clock.remaining_seconds()
        if rem_s is not None:
            int_timeout = max(0.05, rem_s)

    int_req = _synth_dispatch.DispatchRequest(
        run_id=eff_run_id,
        dispatch_id=int_did,
        stage="integrate-review",
        participant=author.label,
        runner=author.runner,
        model=author.model_id,
        source_commit=source_commit,
        input_digest=int_input_digest,
        prompt_text=rendered_int.text,
        input_files=int_files,
        profile=author.profile,
        variant=author.variant,
        agent=author.agent,
        id6=doc_id6,
        retry_budget=retry_budget,
        dispatch_timeout=int_timeout,
    )
    int_res = _synth_dispatch.run_dispatch(
        repo,
        rdir,
        int_req,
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
    if not int_res.ok or int_res.outcome is None:
        raise SynthLoopError(
            int_res.failure_class or "integrate-review-failed",
            f"integration review {int_did} for {doc_id6} failed ({int_res.status}/{int_res.failure_class})",
            exit_code=1,
            detail={"doc_id6": doc_id6, "dispatch_id": int_did},
        )

    new_findings, reopened_findings, _ = merge_review_findings_into_ledger(
        eff_ledger,
        doc_id6=doc_id6,
        proposed_findings=int_res.outcome.findings,
        iteration=0,
        actor=author.label,
        repo_root=repo,
    )
    eff_ledger.save(comp)

    obs_model = (
        int_res.observed.get("model") if isinstance(int_res.observed, Mapping) else None
    )
    obs_variant = (
        int_res.observed.get("variant")
        if isinstance(int_res.observed, Mapping)
        else None
    )
    assessment_id6, pub_rec = _publish_or_update_assessment(
        repo,
        rdir,
        companion_dir=comp,
        set_id=set_id,
        base_slug=base_slug,
        doc_id6=doc_id6,
        reviewer=author,
        rounds=[
            {
                "iteration": 0,
                "stage": "integrate-review",
                "subject_revision": 0,
                "findings": copy.deepcopy(new_findings + reopened_findings),
            }
        ],
        existing_assessment_id6=None,
        is_working_document=False,
        is_integration=True,
        assurance=mode,
        identity_class=int_res.identity_class,
        observed_model=obs_model,
        observed_variant=obs_variant,
        run_id=eff_run_id,
    )
    assert pub_rec is not None

    open_mat = eff_ledger.open_material_for_doc(doc_id6, repo)
    final_body = assembled_body
    final_rev = 0
    final_cov = dict(initial_coverage) if initial_coverage is not None else None
    revise_performed = False
    revise_did: Optional[str] = None
    run_state_after: Optional[str] = None
    stop_reason_after: Optional[str] = None

    # When refine_cap == 0 or N == 1 and open material integration findings exist,
    # send ONE revise dispatch to the author (R-53).
    if open_mat and (refine_cap == 0 or participant_count == 1):
        if wall_clock is not None and wall_clock.is_exceeded():
            run_state_after = "capped"
            stop_reason_after = "max-seconds"
        elif dispatch_counter is not None and dispatch_counter.remaining <= 0:
            run_state_after = "capped"
            stop_reason_after = "max-dispatches"
        else:
            revise_did = eff_seq.next_id()
            open_ids = [str(f["id"]) for f in open_mat]
            open_json = json.dumps(open_mat, indent=2, sort_keys=True)
            rev_digest = _compute_input_digest(
                {
                    "stage": "revise",
                    "doc_id6": doc_id6,
                    "revision": 0,
                    "body_sha256": _synth_state.sha256_text(assembled_body),
                    "open_findings": open_json,
                }
            )
            rev_staged: Optional[Dict[str, str]] = None
            rev_files: Dict[str, Union[str, bytes]] = {
                "brief.md": brief_text,
                "obligations.md": ob_text,
                "document.md": assembled_body,
                "open-findings.json": open_json,
            }
            if _synth_dispatch.normalize_runner_name(author.runner) == "agy":
                prefix = _synth_templates.synth_inputs_dir_for(revise_did)
                rev_staged = {
                    "brief": f"{prefix}brief.md",
                    "obligations": f"{prefix}obligations.md",
                    "document": f"{prefix}document.md",
                    "open_findings": f"{prefix}open-findings.json",
                }
            rendered_rev = _synth_templates.render_prompt(
                "revise",
                run_id=eff_run_id,
                dispatch_id=revise_did,
                input_digest=rev_digest,
                source_commit=source_commit,
                delimiter_token=eff_token,
                data_blocks={
                    "brief": brief_text,
                    "obligations": ob_text,
                    "document": assembled_body,
                    "open_findings": open_json,
                },
                staged_input_paths=rev_staged,
                variables={
                    "subject": doc_id6,
                    "subject_revision": 0,
                    "budget_summary": author.budget_summary_text(),
                },
                runner=author.runner,
                repo_root=repo,
                template_dir=template_dir,
                budget=author.budget,
            )
            _synth_state.atomic_write_text(
                comp / "prompts" / f"{revise_did}-revise-{author.label}.md",
                rendered_rev.text,
            )
            rev_timeout: Optional[float] = None
            if wall_clock is not None:
                rem_s = wall_clock.remaining_seconds()
                if rem_s is not None:
                    rev_timeout = max(0.05, rem_s)

            rev_req = _synth_dispatch.DispatchRequest(
                run_id=eff_run_id,
                dispatch_id=revise_did,
                stage="revise",
                participant=author.label,
                runner=author.runner,
                model=author.model_id,
                source_commit=source_commit,
                input_digest=rev_digest,
                prompt_text=rendered_rev.text,
                input_files=rev_files,
                profile=author.profile,
                variant=author.variant,
                agent=author.agent,
                open_material_finding_ids=open_ids,
                id6=doc_id6,
                retry_budget=retry_budget,
                dispatch_timeout=rev_timeout,
            )
            rev_res = _synth_dispatch.run_dispatch(
                repo,
                rdir,
                rev_req,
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
            if rev_res.status == "capped":
                run_state_after = "capped"
                stop_reason_after = rev_res.waiting_reason or "max-dispatches"
            elif (
                rev_res.ok and rev_res.outcome is not None and rev_res.outcome.documents
            ):
                for disp_entry in rev_res.outcome.dispositions:
                    target_f = eff_ledger.find_by_id(disp_entry["id"])
                    if target_f is not None:
                        target_f["disposition"] = disp_entry["disposition"]
                        for opt_k in ("section", "rationale", "open_question_id"):
                            if opt_k in disp_entry:
                                target_f[opt_k] = disp_entry[opt_k]
                        target_f.setdefault("history", []).append(
                            {
                                "iteration": 0,
                                "actor": author.label,
                                "disposition": disp_entry["disposition"],
                            }
                        )
                eff_ledger.save(comp)
                new_body = rev_res.outcome.documents[0].publishable_text
                rev_rec = _synth_state.update_revision(
                    repo,
                    rdir,
                    id6=doc_id6,
                    new_body=new_body,
                    companion_dir=comp,
                    actor={"tool": "aw synth", "run_id": eff_run_id},
                    run_id=eff_run_id,
                )
                final_body = new_body
                final_rev = rev_rec.revision
                if rev_res.outcome.coverage is not None:
                    final_cov = dict(rev_res.outcome.coverage)
                revise_performed = True

    remaining_open = eff_ledger.open_material_for_doc(doc_id6, repo)
    return IntegrationReviewResult(
        doc_id6=doc_id6,
        assessment_id6=assessment_id6,
        assessment_record=pub_rec,
        dispatch_id=int_did,
        open_material_finding_ids=tuple(str(f["id"]) for f in remaining_open),
        revise_performed=revise_performed,
        revise_dispatch_id=revise_did,
        final_body=final_body,
        final_revision=final_rev,
        final_coverage=final_cov,
        run_state=run_state_after,
        stop_reason=stop_reason_after,
    )


def check_stage_context_budget(
    stage: str,
    *,
    document_name: str,
    prompt_bytes: int,
    inline_bytes: int = 0,
    repo_files_bytes: int = 0,
    read_factor: float = _synth_budget.DEFAULT_READ_FACTOR,
    permitted_budgets: Mapping[str, _synth_budget.ParticipantBudget],
    run_dir: Optional[Path] = None,
    companion_dir: Optional[Path] = None,
    repo_root: Optional[Path] = None,
    run_id: Optional[str] = None,
) -> Tuple[int, str]:
    """Verify at least one permitted participant fits the unsplit stage input (R-54, R-56).

    Never splits ``synthesize`` or ``verify`` and never substitutes a summary. On overflow,
    optionally transitions ``run_dir`` to ``waiting-for-human`` with reason
    ``context-overflow`` and raises ``SynthLoopError("context-overflow", ...)`` naming the
    document, its heuristic token estimate, and the largest permitted usable budget.
    """
    if not permitted_budgets:
        raise SynthLoopError(
            "context-overflow",
            f"no permitted participants available for stage {stage!r} ({document_name})",
            exit_code=1,
            detail={
                "waiting_reason": "context-overflow",
                "stage": stage,
                "document": document_name,
                "estimated_tokens": 0,
                "largest_budget_tokens": 0,
            },
        )

    est = _synth_budget.estimate_packet_tokens(
        prompt_bytes=prompt_bytes,
        inline_bytes=inline_bytes,
        repo_files_bytes=repo_files_bytes,
        read_factor=read_factor,
    )

    largest_label = ""
    largest_usable = -1.0
    fitting_label: Optional[str] = None

    for label, budget in permitted_budgets.items():
        usable = budget.usable_input_tokens
        if usable > largest_usable:
            largest_usable = usable
            largest_label = label
        if fitting_label is None and est <= usable:
            fitting_label = label

    if fitting_label is not None:
        return est, fitting_label

    detail = {
        "waiting_reason": "context-overflow",
        "stage": stage,
        "document": document_name,
        "estimated_tokens": est,
        "estimate_label": "heuristic",
        "largest_budget_tokens": int(math.floor(largest_usable)),
        "largest_budget_participant": largest_label,
    }
    if run_dir is not None:
        rdir = Path(run_dir)
        eff_run = run_id or rdir.name
        _synth_state.append_event(
            rdir,
            "run-state-changed",
            {"state": "waiting-for-human", "reason": "context-overflow", **detail},
            run_id=eff_run,
            companion_dir=companion_dir,
            repo_root=repo_root,
        )
        if (rdir / _synth_state.STATE_FILENAME).is_file():
            _synth_state.update_run_state_status(
                rdir, "waiting-for-human", reason="context-overflow"
            )

    raise SynthLoopError(
        "context-overflow",
        f"stage {stage!r} input ({document_name}) requires ~{est} heuristic tokens, "
        f"exceeding the largest permitted usable budget ({int(math.floor(largest_usable))} "
        f"tokens on {largest_label!r}); synthesis and verify are never split or summarized",
        exit_code=1,
        detail=detail,
    )
