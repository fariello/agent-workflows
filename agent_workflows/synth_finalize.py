"""Crash-safe, journaled finalization for ``aw synth`` runs (37jip-mej96, IPD 95wan-xax29).

Implements specification ``37jip-mej96`` finalization, provenance, multi-model auto-advance,
research promotion, and multi-backend lifecycle checks:

- Preview-by-default (``apply=False``) with zero file or metadata mutations (Section 3.6).
- Per-run locking via ``synth_state.acquire_run_lock`` (``R-85``) and receipt-first
  idempotency checking both ``<run_dir>/receipt.json`` and dynamically resolved
  ``<C>/receipt.json`` (``R-63a``).
- State eligibility and Section 6.4 hard-block enforcement with actionable recovery guidance.
- Hard ``R-62`` invariant: never touches ``reviews/``, never writes review gate fields or
  events, and never transitions a spec to ``reviewed``, ``approved``, ``implementing``, or
  ``implemented``.
- Deterministic ``R-63`` checks across specs and research (``aw specs check``, ``R-*`` ID
  parse, brief obligation coverage, placeholder scan, internal citation-key resolution,
  ``leak_sanitizer.scan_text`` fail-zero scan across all published records, companion JSON
  schema validation via ``synth_outcome.validate_companion_files``, and ``R-114d``..``R-114f``,
  ``R-115``, ``R-117a`` research evidence checks with zero extra dispatches).
- Crash-safe ordered publication journal (``journal.json``) with dynamic ``<C>`` resolution
  across brief promotion into ``reference/YYYYMM/<brief-stem>.data/`` (``R-63a``, ``AC-92``).
- ``R-64`` multi-model ``to-review`` auto-advance rules, ``--keep-draft`` (``R-69``),
  ``--accept-limitations --by-human`` (``R-64``, ``R-69a``), ``## Synthesis provenance``
  (``R-65``, ``R-29a``, ``R-36``), ``## Known limitations``, and exact ``Next`` output
  (``R-67``, ``R-103``).
- ``R-97`` live-body flush (``<C>/matrix.md``, ``<C>/working.md``), ``R-66`` intermediate
  outcome/promotion/archive transitions, ``R-116``..``R-118`` research finalization,
  ``R-81`` dispatch worktree cleanup, ``R-68`` no-deletion rule, ``R-88`` redaction, and
  optional path-scoped ``--commit`` via ``work_cmd.run_commit``.
- Full portability across ``repository``, ``companion``, and ``home`` record placements
  (``AC-105``).
"""

from __future__ import annotations

import argparse
import contextlib
import copy
from dataclasses import dataclass
import io
import json
from pathlib import Path
import re
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Set, Tuple

from agent_workflows import artifact_core as _artifact_core
from agent_workflows import artifact_meta as _artifact_meta
from agent_workflows import leak_sanitizer as _leak_sanitizer
from agent_workflows import production_checks as _production_checks
from agent_workflows import research_archive as _research_archive
from agent_workflows import research_cmd as _research_cmd
from agent_workflows import research_contract as _research_contract
from agent_workflows import specs as _specs
from agent_workflows import synth_dispatch as _synth_dispatch
from agent_workflows import synth_engine as _synth_engine
from agent_workflows import synth_loops as _synth_loops
from agent_workflows import synth_outcome as _synth_outcome
from agent_workflows import synth_research as _synth_research
from agent_workflows import synth_state as _synth_state
from agent_workflows import synth_synthesis as _synth_synthesis
from agent_workflows import work_cmd as _work_cmd

# ==================================================================================================
# Constants and public types
# ==================================================================================================

JOURNAL_FILENAME = "journal.json"
RECEIPT_FILENAME = "receipt.json"

ELIGIBLE_FINALIZE_STATES = frozenset(
    {"ready-to-finalize", "capped", "waiting-for-human"}
)

FORBIDDEN_SPEC_STATUSES = frozenset(
    {"reviewed", "approved", "implementing", "implemented"}
)

AUTO_ADVANCE_VALUES = frozenset(
    {"multi-model", "limitations", "not-multi-model", "kept-draft", "none"}
)

_SOFT_LIMITATION_LOOP_OUTCOMES = frozenset(
    {"capped-open", "capped-unverified", "oscillating", "failed", "skipped"}
)

_PROVENANCE_HEADING = "Synthesis provenance"
_LIMITATIONS_HEADING = "Known limitations"

_FENCE_RE = re.compile(r"^([ \t]{0,3})(`{3,}|~{3,})(.*)$")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
_FOOTNOTE_DEF_RE = re.compile(r"^\[\^([A-Za-z0-9_.-]+)\]:", re.MULTILINE)
_FOOTNOTE_REF_RE = re.compile(r"\[\^([A-Za-z0-9_.-]+)\](?!:)")
_REF_LINK_DEF_RE = re.compile(r"^\[([A-Za-z0-9 _.:/-]+)\]:\s+\S", re.MULTILINE)
_REF_LINK_USE_RE = re.compile(r"\[([^\]\n]+)\]\[([A-Za-z0-9 _.:/-]+)\]")
_ANCHOR_LINK_RE = re.compile(r"\[[^\]\n]+\]\(#([A-Za-z0-9_-]+)\)")
_SOURCE_CITE_RE = re.compile(r"(?:[\(\[])(S-\d+)(?:[\)\]])")
_SOURCE_DEF_LINE_RE = re.compile(
    r"^\s*(?:[-*+]\s+|\|\s*)?(?:\[)?(S-\d+)(?:\])?(?:\s*[:\|(\-])", re.MULTILINE
)


class SynthFinalizeError(_synth_engine.SynthEngineError):
    """Structured error raised by ``synth_finalize`` with exit code and machine-readable code."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        exit_code: int = 2,
        detail: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(code, message, exit_code=exit_code, detail=detail)


@dataclass(frozen=True)
class CheckResult:
    """One deterministic ``R-63`` / research check outcome."""

    name: str
    passed: bool
    code: Optional[str] = None
    detail: str = ""
    items: Tuple[str, ...] = ()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "passed": self.passed,
            "code": self.code,
            "detail": self.detail,
            "items": list(self.items),
        }


@dataclass(frozen=True)
class R63CheckReport:
    """Aggregated deterministic ``R-63`` check report."""

    passed: bool
    checks: Tuple[CheckResult, ...]
    blocking_codes: Tuple[str, ...]
    updated_claims_ledger: Optional[Dict[str, Any]] = None
    capped_claim_ids: Tuple[str, ...] = ()
    question_completeness: Optional[Dict[str, Any]] = None
    report_structure: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "passed": self.passed,
            "blocking_codes": list(self.blocking_codes),
            "checks": [c.to_dict() for c in self.checks],
            "capped_claim_ids": list(self.capped_claim_ids),
        }
        if self.question_completeness is not None:
            out["question_completeness"] = copy.deepcopy(self.question_completeness)
        if self.report_structure is not None:
            out["report_structure"] = copy.deepcopy(self.report_structure)
        return out


@dataclass(frozen=True)
class R64Evaluation:
    """Evaluation of ``R-64`` conditions (a) through (f) for a spec run."""

    cond_a_synthesized_multi_candidate: bool
    cond_b_distinct_models: bool
    cond_c_r63_passed: bool
    cond_d_working_loop_clean: bool
    cond_e_no_open_maintainer_conflicts: bool
    cond_f_complete_participation: bool
    distinct_model_ids: Tuple[str, ...] = ()
    surviving_candidate_count: int = 0
    total_participants: int = 0
    working_loop_outcome: str = "unknown"
    open_material_finding_ids: Tuple[str, ...] = ()
    open_maintainer_conflict_ids: Tuple[str, ...] = ()
    blocking_conditions: Tuple[str, ...] = ()
    is_single_survivor: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "a_synthesized_multi_candidate": self.cond_a_synthesized_multi_candidate,
            "b_distinct_models": self.cond_b_distinct_models,
            "c_r63_passed": self.cond_c_r63_passed,
            "d_working_loop_clean": self.cond_d_working_loop_clean,
            "e_no_open_maintainer_conflicts": self.cond_e_no_open_maintainer_conflicts,
            "f_complete_participation": self.cond_f_complete_participation,
            "distinct_model_ids": list(self.distinct_model_ids),
            "surviving_candidate_count": self.surviving_candidate_count,
            "total_participants": self.total_participants,
            "working_loop_outcome": self.working_loop_outcome,
            "open_material_finding_ids": list(self.open_material_finding_ids),
            "open_maintainer_conflict_ids": list(self.open_maintainer_conflict_ids),
            "blocking_conditions": list(self.blocking_conditions),
            "is_single_survivor": self.is_single_survivor,
        }


# ==================================================================================================
# Storage-backend-aware path and companion resolution (repository, companion, home)
# ==================================================================================================


def _meta_context(repo_root: Path) -> Any:
    return _artifact_meta.legacy_context(Path(repo_root))


def _records_root(repo_root: Path) -> Path:
    ctx = _meta_context(repo_root)
    return Path(ctx.logical_roots["records"])


def _portable_record_rel_path(
    path: Path, repo_root: Path, records_root: Optional[Path] = None
) -> str:
    """Return repo-relative POSIX path when inside ``repo_root``, else ``records_root``-relative.

    Prevents machine-local absolute paths from leaking into provenance or outputs across
    ``repository``, ``companion``, and ``home`` record placements.
    """
    p = Path(path)
    repo = Path(repo_root).resolve()
    try:
        return p.resolve().relative_to(repo).as_posix()
    except (ValueError, OSError):
        pass
    rec_root = (records_root or _records_root(repo_root)).resolve()
    try:
        return p.resolve().relative_to(rec_root).as_posix()
    except (ValueError, OSError):
        pass
    return _synth_state.repo_relative_posix(p, repo_root)


def resolve_record_path(
    repo_root: Path, id6: str, *, project_context: Any = None
) -> Optional[Path]:
    """Resolve the current physical file path for ``id6`` via MS, supporting all backends."""
    repo = Path(repo_root)
    ctx = project_context if project_context is not None else _meta_context(repo)
    rec_root = Path(ctx.logical_roots["records"])
    with contextlib.suppress(Exception):
        st = _artifact_meta.read(id6, project_context=ctx)
        if st.path:
            candidate = rec_root / st.path
            if candidate.is_file():
                return candidate
    # Fallback search under research and specs roots
    rroot = _research_contract.resolve_research_root(repo)
    if rroot.is_dir():
        for cand in sorted(rroot.rglob(f"*{id6}*.md")):
            if _research_contract.companion_owner_stem(cand, rroot) is not None:
                continue
            if cand.is_file():
                return cand
    specs_root = rec_root / "specs"
    if specs_root.is_dir():
        for cand in sorted(specs_root.rglob(f"*{id6}*.spec.md")):
            if cand.is_file():
                return cand
    return None


def resolve_brief_path(
    repo_root: Path,
    run_doc: Mapping[str, Any],
    *,
    project_context: Any = None,
) -> Optional[Path]:
    """Dynamically resolve the brief record's current physical path on disk."""
    repo = Path(repo_root)
    brief = run_doc.get("brief")
    if isinstance(brief, Mapping):
        bid6 = brief.get("id6")
        if isinstance(bid6, str) and bid6.strip():
            resolved = resolve_record_path(
                repo, bid6.strip(), project_context=project_context
            )
            if resolved is not None and resolved.is_file():
                return resolved
        bpath = brief.get("path")
        if isinstance(bpath, str) and bpath.strip():
            raw = Path(bpath)
            if raw.is_file():
                return raw
            rec_root = (
                Path(project_context.logical_roots["records"])
                if project_context is not None
                else _records_root(repo)
            )
            for base in (repo, rec_root):
                cand = base / raw
                if cand.is_file():
                    return cand
    return None


def resolve_brief_companion_dir(
    repo_root: Path,
    run_doc: Mapping[str, Any],
    *,
    project_context: Any = None,
) -> Optional[Path]:
    """Dynamically resolve ``<C>`` from the brief's current on-disk path (survives promotion)."""
    brief_path = resolve_brief_path(repo_root, run_doc, project_context=project_context)
    if brief_path is not None:
        comp = _research_contract.companion_dir_for(brief_path)
        if comp.is_dir():
            return comp
    # Fallback scan if brief moved without metadata refresh
    brief = run_doc.get("brief")
    bid6 = str(brief.get("id6") or "").strip() if isinstance(brief, Mapping) else ""
    if bid6:
        rroot = _research_contract.resolve_research_root(Path(repo_root))
        if rroot.is_dir():
            for cand in sorted(rroot.rglob(f"*{bid6}*.md")):
                if _research_contract.companion_owner_stem(cand, rroot) is not None:
                    continue
                comp = _research_contract.companion_dir_for(cand)
                if comp.is_dir():
                    return comp
    return None


def _predict_post_move_brief_and_companion(
    repo_root: Path,
    run_doc: Mapping[str, Any],
) -> Tuple[Optional[Path], Optional[Path]]:
    """Predict the brief file and ``<C>`` paths after promotion to ``reference/YYYYMM/``."""
    repo = Path(repo_root)
    brief = run_doc.get("brief")
    bid6 = str(brief.get("id6") or "").strip() if isinstance(brief, Mapping) else ""
    rroot = _research_contract.resolve_research_root(repo)
    if bid6 and rroot.is_dir():
        move, err = _research_archive.plan_transition(rroot, bid6, "reference")
        if err is None and move is not None:
            return move.new_path, _research_contract.companion_dir_for(move.new_path)
    cur_brief = resolve_brief_path(repo, run_doc)
    cur_comp = resolve_brief_companion_dir(repo, run_doc)
    return cur_brief, cur_comp


def _load_run_doc(run_dir: Path, repo_root: Path) -> Dict[str, Any]:
    """Load ``run.json`` from ``run_dir`` with fallback to the brief companion."""
    p = Path(run_dir) / _synth_state.RUN_FILENAME
    if p.is_file():
        return dict(json.loads(p.read_text(encoding="utf-8")))
    state_p = Path(run_dir) / _synth_state.STATE_FILENAME
    if state_p.is_file():
        st = json.loads(state_p.read_text(encoding="utf-8"))
        bid6 = st.get("brief_id6")
        if isinstance(bid6, str) and bid6.strip():
            bp = resolve_record_path(repo_root, bid6.strip())
            if bp is not None:
                comp_run = (
                    _research_contract.companion_dir_for(bp) / _synth_state.RUN_FILENAME
                )
                if comp_run.is_file():
                    return dict(json.loads(comp_run.read_text(encoding="utf-8")))
    raise SynthFinalizeError(
        "corrupt-run-state",
        f"cannot locate run.json for run {Path(run_dir).name}",
        exit_code=2,
    )


def _load_existing_receipt(
    run_dir: Path, companion_dir: Optional[Path]
) -> Optional[Dict[str, Any]]:
    """Load stored receipt from ``<run_dir>/receipt.json`` or ``<C>/receipt.json`` (R-63a)."""
    for candidate in (
        Path(run_dir) / RECEIPT_FILENAME,
        (companion_dir / RECEIPT_FILENAME) if companion_dir is not None else None,
    ):
        if candidate is not None and candidate.is_file():
            try:
                raw = json.loads(candidate.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    return raw
            except (OSError, ValueError):
                continue
    return None


def _load_existing_journal(
    run_dir: Path, companion_dir: Optional[Path]
) -> Optional[Dict[str, Any]]:
    """Load in-progress ``journal.json`` from ``<run_dir>`` or ``<C>``."""
    for candidate in (
        Path(run_dir) / JOURNAL_FILENAME,
        (companion_dir / JOURNAL_FILENAME) if companion_dir is not None else None,
    ):
        if candidate is not None and candidate.is_file():
            try:
                raw = json.loads(candidate.read_text(encoding="utf-8"))
                if isinstance(raw, dict) and isinstance(raw.get("steps"), list):
                    return raw
            except (OSError, ValueError):
                continue
    return None


def _persist_journal(
    run_dir: Path,
    companion_dir: Optional[Path],
    journal: Dict[str, Any],
    *,
    repo_root: Path,
) -> None:
    """Atomically write ``journal.json`` to ``<run_dir>`` and mirror to current ``<C>``."""
    journal["updated_at"] = _synth_state.utc_now_iso()
    journal.setdefault("synth_schema", _synth_state.SYNTH_SCHEMA_VERSION)
    _synth_state.atomic_write_json(Path(run_dir) / JOURNAL_FILENAME, journal)
    if companion_dir is not None and companion_dir.is_dir():
        _synth_state.mirror_companion_provenance(
            run_dir,
            companion_dir,
            repo_root=repo_root,
            journal=journal,
        )


def _persist_receipt(
    run_dir: Path,
    companion_dir: Optional[Path],
    receipt: Dict[str, Any],
    *,
    repo_root: Path,
) -> None:
    """Atomically write ``receipt.json`` to ``<run_dir>`` and mirror to current ``<C>``."""
    clean_receipt = _synth_engine._redact_payload(repo_root, dict(receipt))
    clean_receipt.setdefault("synth_schema", _synth_state.SYNTH_SCHEMA_VERSION)
    _synth_state.atomic_write_json(Path(run_dir) / RECEIPT_FILENAME, clean_receipt)
    if companion_dir is not None and companion_dir.is_dir():
        _synth_state.mirror_companion_provenance(
            run_dir,
            companion_dir,
            repo_root=repo_root,
            receipt=clean_receipt,
        )


# ==================================================================================================
# Markdown section manipulation and internal citation-key verification
# ==================================================================================================


def _strip_frontmatter(text: str) -> str:
    return _synth_synthesis.strip_yaml_frontmatter(text).lstrip("\n")


def _upsert_l2_section(
    markdown_body: str, heading_title: str, section_markdown: str
) -> str:
    """Replace an existing level-2 section matching ``heading_title`` or append it cleanly."""
    clean_section = section_markdown.strip()
    if not clean_section.startswith(f"## {heading_title}"):
        clean_section = f"## {heading_title}\n\n{clean_section}"
    lines = markdown_body.splitlines()
    target_lower = heading_title.strip().lower()

    in_fence = False
    fence_char = ""
    fence_len = 0
    start_idx: Optional[int] = None
    end_idx: Optional[int] = None

    for idx, line in enumerate(lines):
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
            continue
        if in_fence:
            continue
        hm = _HEADING_RE.match(line)
        if hm:
            lvl = len(hm.group(1))
            title = hm.group(2).strip().lower()
            if start_idx is None:
                if lvl == 2 and title == target_lower:
                    start_idx = idx
            elif lvl <= 2:
                end_idx = idx
                break

    if start_idx is not None:
        stop = end_idx if end_idx is not None else len(lines)
        prefix = "\n".join(lines[:start_idx]).rstrip()
        suffix = "\n".join(lines[stop:]).lstrip("\n")
        parts = [p for p in (prefix, clean_section, suffix) if p]
        return "\n\n".join(parts).rstrip() + "\n"

    base = markdown_body.rstrip()
    if not base:
        return clean_section + "\n"
    return base + "\n\n" + clean_section + "\n"


def _strip_code_regions(markdown_text: str) -> str:
    """Strip fenced code blocks and inline code spans for prose-only citation scanning."""
    out_lines: List[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0
    for line in markdown_text.splitlines():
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
            continue
        if in_fence:
            continue
        out_lines.append(_INLINE_CODE_RE.sub("", line))
    return "\n".join(out_lines)


def check_internal_citation_keys(
    markdown_body: str,
    *,
    known_source_ids: Optional[Set[str]] = None,
) -> List[str]:
    """Verify every internal footnote, reference link, anchor link, and source key resolves (R-63)."""
    prose = _strip_code_regions(markdown_body)
    unresolved: List[str] = []

    # 1. Footnote references [^key] -> [^key]:
    fn_defs = {m.group(1) for m in _FOOTNOTE_DEF_RE.finditer(prose)}
    for m in _FOOTNOTE_REF_RE.finditer(prose):
        key = m.group(1)
        if key not in fn_defs:
            unresolved.append(f"footnote:[^{key}]")

    # 2. Markdown reference-style links [label][key] -> [key]: url
    ref_defs = {m.group(1).strip().lower() for m in _REF_LINK_DEF_RE.finditer(prose)}
    for m in _REF_LINK_USE_RE.finditer(prose):
        key = m.group(2).strip()
        if key.lower() not in ref_defs:
            unresolved.append(f"ref-link:[{key}]")

    # 3. Internal anchor links [label](#slug) -> heading anchor in document
    anchors = _synth_synthesis.extract_markdown_anchors(markdown_body)
    for m in _ANCHOR_LINK_RE.finditer(prose):
        raw_slug = m.group(1)
        norm = _synth_synthesis.normalize_anchor(f"#{raw_slug}")
        if norm not in anchors and f"#{raw_slug.lower()}" not in anchors:
            unresolved.append(f"anchor:#{raw_slug}")

    # 4. Research source-id citations (S-1) / [S-1] when ledger or source defs are present
    doc_source_defs = {m.group(1) for m in _SOURCE_DEF_LINE_RE.finditer(prose)}
    allowed_sources: Optional[Set[str]] = None
    if known_source_ids is not None:
        allowed_sources = set(known_source_ids) | doc_source_defs
    elif doc_source_defs:
        allowed_sources = doc_source_defs
    if allowed_sources is not None:
        for m in _SOURCE_CITE_RE.finditer(prose):
            sid = m.group(1)
            if sid not in allowed_sources:
                unresolved.append(f"source:{sid}")

    return list(dict.fromkeys(unresolved))


# ==================================================================================================
# Helpers for reading current working/record bodies, obligations, ledger, dispatches
# ==================================================================================================


def _read_current_working_body(
    repo_root: Path,
    run_doc: Mapping[str, Any],
    companion_dir: Optional[Path],
) -> str:
    """Read the current working document body (preferring live ``<C>/working.md`` for research)."""
    kind = str(run_doc.get("kind") or "spec")
    working_id6 = str(run_doc.get("working_doc_id6") or "")
    if kind == "research" and companion_dir is not None:
        live = companion_dir / "working.md"
        if live.is_file():
            return _strip_frontmatter(live.read_text(encoding="utf-8"))
    if working_id6:
        rec_path = resolve_record_path(repo_root, working_id6)
        if rec_path is not None and rec_path.is_file():
            body = _strip_frontmatter(rec_path.read_text(encoding="utf-8"))
            if body.strip():
                return body
    if companion_dir is not None and working_id6:
        revs_dir = companion_dir / "revisions"
        if revs_dir.is_dir():
            rev_files = sorted(revs_dir.glob(f"{working_id6}-r*.md"))
            if rev_files:
                return _strip_frontmatter(rev_files[-1].read_text(encoding="utf-8"))
    return ""


def _load_frozen_obligations(
    run_doc: Mapping[str, Any], companion_dir: Optional[Path]
) -> List[Dict[str, Any]]:
    if companion_dir is not None:
        ob_path = companion_dir / "obligations.json"
        if ob_path.is_file():
            with contextlib.suppress(OSError, ValueError):
                raw = json.loads(ob_path.read_text(encoding="utf-8"))
                if isinstance(raw, Mapping) and isinstance(
                    raw.get("obligations"), list
                ):
                    return [
                        dict(o) for o in raw["obligations"] if isinstance(o, Mapping)
                    ]
    raw_doc = run_doc.get("obligations")
    if isinstance(raw_doc, list):
        return [dict(o) for o in raw_doc if isinstance(o, Mapping)]
    return []


def _load_dispatch_summaries(
    run_dir: Path, companion_dir: Optional[Path]
) -> Dict[str, Dict[str, Any]]:
    summaries: Dict[str, Dict[str, Any]] = {}
    if companion_dir is not None and (companion_dir / "dispatches").is_dir():
        for p in sorted((companion_dir / "dispatches").glob("d*.json")):
            with contextlib.suppress(OSError, ValueError):
                doc = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(doc, dict):
                    did = str(doc.get("dispatch_id") or p.stem)
                    summaries[did] = doc
    ddir = Path(run_dir) / "dispatches"
    if ddir.is_dir():
        for sub in sorted(ddir.iterdir()):
            sp = sub / "summary.json"
            if sp.is_file() and sub.name not in summaries:
                with contextlib.suppress(OSError, ValueError):
                    doc = json.loads(sp.read_text(encoding="utf-8"))
                    if isinstance(doc, dict):
                        summaries[sub.name] = doc
    return summaries


def _surviving_candidates(
    run_doc: Mapping[str, Any],
) -> List[Tuple[str, Dict[str, Any]]]:
    """Return ordered ``(label, info)`` pairs for surviving non-incumbent candidates."""
    cands = run_doc.get("candidates")
    if not isinstance(cands, Mapping):
        return []
    out: List[Tuple[str, Dict[str, Any]]] = []
    for label, info in cands.items():
        if not isinstance(info, Mapping):
            continue
        if info.get("incumbent"):
            continue
        if info.get("run_role") == "alternative-synthesis":
            continue
        if info.get("failed") or info.get("rejected"):
            continue
        if not info.get("id6"):
            continue
        out.append((str(label), dict(info)))
    return out


def _effective_total_participants(run_doc: Mapping[str, Any]) -> int:
    cands = (
        run_doc.get("candidates")
        if isinstance(run_doc.get("candidates"), Mapping)
        else {}
    )
    # Imported candidate runs count imported candidates as the cohort size (R-06 / AC-37b(v))
    if cands and all(
        isinstance(v, Mapping) and bool(v.get("imported"))
        for v in cands.values()
        if isinstance(v, Mapping) and not v.get("incumbent")
    ):
        return sum(
            1
            for v in cands.values()
            if isinstance(v, Mapping) and not v.get("incumbent")
        )
    cfg = (
        run_doc.get("resolved_config")
        if isinstance(run_doc.get("resolved_config"), Mapping)
        else {}
    )
    participants = cfg.get("participants")
    if isinstance(participants, list) and participants:
        return len(participants)
    return len(cands)


def _candidate_requested_model_id(
    label: str, cinfo: Mapping[str, Any], run_doc: Mapping[str, Any]
) -> Optional[str]:
    """Extract normalized requested model ID for ``R-64 (b)`` (variants collapse to one ID)."""
    identity_class = str(cinfo.get("identity_class") or "unknown").strip().lower()
    if identity_class == "unknown":
        return None

    # Imported candidates count strictly when @<ace>/<token> identity was supplied (R-06a)
    if cinfo.get("imported"):
        ace = str(cinfo.get("ace") or "").strip().lower()
        tok = str(cinfo.get("model") or "").strip().lower()
        if not cinfo.get("identity_supplied") or not ace or not tok:
            return None
        mid = str(cinfo.get("model_id") or f"{ace}/{tok}").strip().lower()
        return mid if mid and mid != "unknown" else None

    # Prefer frozen resolved_config participant launch model_id (never includes variant)
    cfg = run_doc.get("resolved_config")
    if isinstance(cfg, Mapping):
        for p in cfg.get("participants") or ():
            if isinstance(p, Mapping) and str(p.get("label") or "") == label:
                launch = p.get("launch")
                if isinstance(launch, Mapping) and launch.get("model_id"):
                    mid = str(launch["model_id"]).strip().lower()
                    if mid and mid != "unknown":
                        return mid
                for key in ("model_id", "requested_model"):
                    if p.get(key):
                        mid = str(p[key]).strip().lower()
                        if mid and mid != "unknown":
                            return mid

    raw_mid = cinfo.get("model_id") or cinfo.get("requested_model")
    if (
        isinstance(raw_mid, str)
        and raw_mid.strip()
        and raw_mid.strip().lower() != "unknown"
    ):
        return raw_mid.strip().lower()
    return None


def _extract_matrix_adopted_candidate_ids(run_doc: Mapping[str, Any]) -> Set[str]:
    """Return candidate ``id6`` values that contributed at least one ``adopted``/``adapted`` row."""
    adopted: Set[str] = set()
    rows = run_doc.get("restored_matrix")
    if isinstance(rows, Sequence) and not isinstance(rows, (str, bytes)):
        for row in rows:
            if not isinstance(row, Mapping):
                continue
            origin = str(row.get("origin") or "").strip().lower()
            if origin == "alternative-synthesis":
                continue
            disp = str(row.get("disposition") or "").strip().lower()
            if disp not in ("adopted", "adapted"):
                continue
            for src in row.get("sources") or ():
                if not isinstance(src, Mapping):
                    continue
                ref = str(src.get("ref") or "").strip()
                if not ref or ref.startswith("incumbent:"):
                    continue
                # Format: <id6>@r<rev>#anchor or <id6>@r<rev>
                base = ref.split("@", 1)[0].split("#", 1)[0].strip()
                if base:
                    adopted.add(base)
                for key in ("id6", "doc_id6", "candidate_id6"):
                    val = src.get(key)
                    if isinstance(val, str) and val.strip():
                        adopted.add(val.strip())
    return adopted


# ==================================================================================================
# Provenance and Known Limitations section renderers (E-02.1, R-29a, R-36, R-65)
# ==================================================================================================


def render_synthesis_provenance(
    repo_root: Path,
    run_dir: Path,
    run_doc: Mapping[str, Any],
    *,
    companion_dir: Optional[Path],
    post_move_companion_dir: Optional[Path],
) -> str:
    """Render ``## Synthesis provenance`` with R-29a isolation labels, R-36 fixes-unverified, and AC-58 links."""
    rec_root = _records_root(repo_root)
    run_id = str(run_doc.get("run_id") or Path(run_dir).name)
    set_id = str(run_doc.get("set_id") or "")
    cfg = (
        run_doc.get("resolved_config")
        if isinstance(run_doc.get("resolved_config"), Mapping)
        else {}
    )
    assurance = str(cfg.get("mode") or run_doc.get("assurance") or "thorough")
    brief = run_doc.get("brief") if isinstance(run_doc.get("brief"), Mapping) else {}
    brief_id6 = str(brief.get("id6") or "none")
    matrix_id6 = str(run_doc.get("matrix_id6") or "").strip() or "none"

    surviving = _surviving_candidates(run_doc)
    total_n = _effective_total_participants(run_doc)
    k = len(surviving)
    participation = (
        str(run_doc.get("participation"))
        if run_doc.get("participation")
        else f"{k} of {total_n}"
    )

    distinct_models = sorted(
        {
            mid
            for lbl, cinfo in surviving
            if (mid := _candidate_requested_model_id(lbl, cinfo, run_doc)) is not None
        }
    )
    model_diversity = str(
        run_doc.get("model_diversity")
        or cfg.get("model_diversity")
        or f"{len(distinct_models)} of {total_n}"
    )

    eff_comp_for_links = post_move_companion_dir or companion_dir
    comp_rel = (
        _portable_record_rel_path(eff_comp_for_links, repo_root, rec_root)
        if eff_comp_for_links is not None
        else "none"
    )

    lines: List[str] = [
        f"## {_PROVENANCE_HEADING}",
        "",
        f"- Run ID: `{run_id}`",
        f"- Set ID: `{set_id}`",
        f"- Brief: `{brief_id6}`",
        f"- Brief companion: `{comp_rel}`",
        f"- Matrix: `{matrix_id6}`",
        f"- Assurance: `{assurance}`",
        f"- Participation: `participation: {participation}`",
        f"- Model diversity: `model-diversity: {model_diversity}`",
        "",
    ]

    # Candidates table/list with R-29a enforced/instruction-only formatting
    lines.append("### Candidates")
    lines.append("")
    if not surviving:
        lines.append("- none")
    else:
        lines.append(
            "| Candidate ID | Participant | ACE | Model token | Identity class | Isolation | Independence | Revision |"
        )
        lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
        for lbl, cinfo in surviving:
            cid6 = str(cinfo.get("id6") or "")
            ace = str(cinfo.get("ace") or "none")
            model_tok = str(cinfo.get("model") or "none")
            id_cls = str(cinfo.get("identity_class") or "unknown")
            raw_iso = str(cinfo.get("isolation") or "instruction-only").strip().lower()
            if raw_iso not in _synth_dispatch.ISOLATION_LABELS:
                raw_iso = "instruction-only"
            raw_ind = str(cinfo.get("independence") or "independent").strip()
            formatted_ind = _synth_dispatch.format_independence_label(raw_ind, raw_iso)
            rev_num = int(cinfo.get("revision", 0))
            lines.append(
                f"| `{cid6}` | `{lbl}` | `{ace}` | `{model_tok}` | `{id_cls}` | "
                f"`isolation: {raw_iso}` | `{formatted_ind}` | `r{rev_num:02d}` |"
            )
    lines.append("")

    # Alternative syntheses and selection subsection (12sej-sef30; omitted in single-synthesizer runs)
    raw_alts = run_doc.get("alternative_syntheses")
    alt_entries: List[Dict[str, Any]] = []
    if isinstance(raw_alts, Mapping):
        for lbl, ainfo in raw_alts.items():
            if not isinstance(ainfo, Mapping):
                continue
            if ainfo.get("rejected") or ainfo.get("failed"):
                continue
            if not ainfo.get("id6"):
                continue
            entry = dict(ainfo)
            entry.setdefault("participant", str(lbl))
            alt_entries.append(entry)
    elif isinstance(raw_alts, Sequence) and not isinstance(raw_alts, (str, bytes)):
        for ainfo in raw_alts:
            if not isinstance(ainfo, Mapping):
                continue
            if ainfo.get("rejected") or ainfo.get("failed"):
                continue
            if not ainfo.get("id6"):
                continue
            alt_entries.append(dict(ainfo))

    if alt_entries:
        sel_info = (
            run_doc.get("synthesis_selection")
            if isinstance(run_doc.get("synthesis_selection"), Mapping)
            else {}
        )
        sel_id6 = str(sel_info.get("selected_id6") or "").strip()
        sel_mode = str(sel_info.get("mode") or "maintainer").strip()
        sel_ass_id6 = str(sel_info.get("assessment_id6") or "").strip()

        lines.append("### Alternative syntheses and selection")
        lines.append("")
        if sel_mode == "selector":
            s_lbl = str(sel_info.get("selector_label") or "unknown")
            s_ace = str(sel_info.get("selector_ace") or "none")
            s_tok = str(sel_info.get("selector_model_token") or "none")
            s_cls = str(sel_info.get("selector_identity_class") or "unobservable")
            s_iso = str(sel_info.get("selector_isolation") or "instruction-only")
            lines.append(
                f"- Selection mode: selector dispatch ({s_lbl}, {s_ace}/{s_tok}, {s_cls}, {s_iso})"
            )
        elif sel_mode == "sole-survivor":
            lines.append("- Selection mode: sole-survivor (reduced participation)")
        else:
            lines.append("- Selection mode: maintainer (aw synth decide)")
        if sel_ass_id6:
            lines.append(f"- Selector assessment: `{sel_ass_id6}`")
        lines.append("")
        lines.append(
            "| Record ID | Participant | ACE | Model token | Identity class | Isolation | Selection status |"
        )
        lines.append("| --- | --- | --- | --- | --- | --- | --- |")
        for ainfo in alt_entries:
            aid6 = str(ainfo.get("id6") or "")
            apart = str(ainfo.get("participant") or "unknown")
            aace = str(ainfo.get("ace") or "none")
            atok = str(ainfo.get("model_token") or ainfo.get("model") or "none")
            acls = str(ainfo.get("identity_class") or "unobservable")
            aiso = str(ainfo.get("isolation") or "instruction-only")
            status_lbl = (
                "selected"
                if (sel_id6 and aid6 == sel_id6)
                else "unselected (candidate-level source for matrix only)"
            )
            lines.append(
                f"| `{aid6}` | `{apart}` | `{aace}` | `{atok}` | `{acls}` | "
                f"`isolation: {aiso}` | `{status_lbl}` |"
            )
        lines.append("")

    # Assessments list (all non-rejected assessments retained by the run)
    records_map = (
        run_doc.get("records") if isinstance(run_doc.get("records"), Mapping) else {}
    )
    assessments: List[Tuple[str, Mapping[str, Any]]] = []
    for rid, rinfo in sorted(records_map.items()):
        if not isinstance(rinfo, Mapping):
            continue
        if (
            rinfo.get("kind") == "assessment"
            and rinfo.get("status") != "archive"
            and rinfo.get("outcome") != "rejected"
        ):
            assessments.append((str(rid), rinfo))
    if assessments:
        lines.append("### Assessments")
        lines.append("")
        for aid6, ainfo in assessments:
            part = str(ainfo.get("participant") or "unknown")
            ace = str(ainfo.get("ace") or "none")
            model_tok = str(ainfo.get("model") or "none")
            iso = str(ainfo.get("isolation") or "instruction-only")
            lines.append(
                f"- `{aid6}` (participant: `{part}`, ace: `{ace}`, model: `{model_tok}`, `isolation: {iso}`)"
            )
        lines.append("")

    # Loop outcomes (including R-36 fixes-unverified for capped-unverified loops)
    loops_raw = (
        run_doc.get("loops") if isinstance(run_doc.get("loops"), Mapping) else {}
    )
    lines.append("### Loop outcomes")
    lines.append("")
    if not loops_raw:
        lines.append("- none")
    else:
        for doc_id6, linfo in sorted(loops_raw.items()):
            if not isinstance(linfo, Mapping):
                continue
            outcome = str(linfo.get("outcome") or "unknown")
            iters = int(linfo.get("iterations", 0))
            cap = int(linfo.get("cap", 0))
            unverified = [
                str(f) for f in (linfo.get("unverified_finding_ids") or ()) if str(f)
            ]
            suffix = ""
            if outcome == "capped-unverified":
                fv = ", ".join(unverified) if unverified else "unlisted"
                suffix = f"; `fixes-unverified`: {fv}"
            lines.append(
                f"- `{doc_id6}`: `{outcome}` ({iters}/{cap} iterations){suffix}"
            )
    lines.append("")

    # Companion revision files (AC-58 end-to-end traceability walker)
    lines.append("### Companion revisions")
    lines.append("")
    rev_files: List[Path] = []
    if companion_dir is not None and (companion_dir / "revisions").is_dir():
        rev_files = sorted(
            p for p in (companion_dir / "revisions").iterdir() if p.is_file()
        )
    if not rev_files:
        lines.append("- none")
    else:
        for rf in rev_files:
            link_path = (
                f"{comp_rel}/revisions/{rf.name}"
                if comp_rel != "none"
                else f"revisions/{rf.name}"
            )
            lines.append(f"- `{link_path}`")
    lines.append("")

    # Dispatch summaries (AC-58 end-to-end traceability walker)
    lines.append("### Dispatch summaries")
    lines.append("")
    dispatch_summaries = _load_dispatch_summaries(run_dir, companion_dir)
    if not dispatch_summaries:
        lines.append("- none")
    else:
        for did in sorted(dispatch_summaries):
            dsum = dispatch_summaries[did]
            stage = str(dsum.get("stage") or "unknown")
            part = str(dsum.get("participant") or "unknown")
            status = str(dsum.get("status") or "unknown")
            link_path = (
                f"{comp_rel}/dispatches/{did}.json"
                if comp_rel != "none"
                else f"dispatches/{did}.json"
            )
            lines.append(
                f"- `{did}` ({stage}, participant `{part}`, status `{status}`): `{link_path}`"
            )

    return "\n".join(lines).rstrip() + "\n"


def render_known_limitations(
    *,
    blocking_conditions: Sequence[str],
    open_material_findings: Sequence[Mapping[str, Any]] = (),
    open_conflicts: Sequence[Mapping[str, Any]] = (),
    accept_limitations_text: Optional[str] = None,
    extra_notes: Sequence[str] = (),
) -> str:
    """Render ``## Known limitations`` listing every blocking condition and open material finding."""
    lines: List[str] = [f"## {_LIMITATIONS_HEADING}", ""]
    if accept_limitations_text:
        lines.append(f"- Human acceptance note: {accept_limitations_text.strip()}")
    if blocking_conditions:
        lines.append("### Blocking conditions")
        lines.append("")
        for cond in blocking_conditions:
            lines.append(f"- {cond}")
        lines.append("")
    if open_material_findings:
        lines.append("### Open material findings")
        lines.append("")
        for f in open_material_findings:
            fid = str(f.get("id") or "unknown")
            sev = str(f.get("severity") or "unknown")
            cls = str(f.get("class") or "unknown")
            ev = str(f.get("evidence") or "").strip()
            lines.append(f"- `{fid}` ({sev}, {cls}): {ev}")
        lines.append("")
    if open_conflicts:
        lines.append("### Open maintainer conflicts")
        lines.append("")
        for c in open_conflicts:
            cid = str(c.get("id") or "X-?")
            topic = str(c.get("topic") or "").strip()
            lines.append(f"- `{cid}` (needs: maintainer): {topic}")
        lines.append("")
    for note in extra_notes:
        lines.append(f"- {note}")
    if len(lines) == 2:
        lines.append("- None.")
    return "\n".join(lines).rstrip() + "\n"


# ==================================================================================================
# Deterministic R-63 checks (E-01.4)
# ==================================================================================================


def _run_specs_check_on_body(
    repo_root: Path,
    working_doc_id6: str,
    prepared_body: str,
    *,
    on_disk_path: Optional[Path] = None,
) -> CheckResult:
    """Run ``aw specs check`` on disk (when written) or ``specs.validate_spec`` on prepared text."""
    repo = Path(repo_root)
    spec_path = on_disk_path or resolve_record_path(repo, working_doc_id6)
    if spec_path is None or not spec_path.is_file():
        return CheckResult(
            name="aw-specs-check",
            passed=False,
            code="spec-missing",
            detail=f"working spec {working_doc_id6} does not exist on disk",
        )

    if on_disk_path is not None:
        ns = argparse.Namespace(
            dir=str(repo),
            path=str(spec_path),
            agent=False,
            json=False,
            fields=None,
            verbose=False,
            no_color=True,
            color=None,
            interactive=False,
        )
        buf_out = io.StringIO()
        buf_err = io.StringIO()
        with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
            rc = _specs.run_check(ns)
        if rc != 0:
            msg = (buf_err.getvalue() or buf_out.getvalue()).strip()
            return CheckResult(
                name="aw-specs-check",
                passed=False,
                code="aw-specs-check",
                detail=f"aw specs check exited {rc}: {msg[:300]}",
            )
        return CheckResult(
            name="aw-specs-check", passed=True, detail="aw specs check passed"
        )

    # Preview / pre-write validation without mutating the file on disk
    ctx = _meta_context(repo)
    st = None
    with contextlib.suppress(Exception):
        st = _artifact_meta.read(working_doc_id6, project_context=ctx)
    cur_status = getattr(st, "status", None) or "draft"
    mirrored = _artifact_meta.apply_in_file_mirror(
        prepared_body, working_doc_id6, "spec", status=cur_status
    )
    drift = list(_specs.validate_spec(spec_path, mirrored, repo_root=repo))
    drift.extend(
        _specs._check_spec_v2_open_questions(
            spec_path, mirrored, repo_root=repo, existing_drift=drift
        )
    )
    if _artifact_core.drift_exit_code(drift) != 0:
        details = [f"{d.rule}: {d.detail}" for d in drift]
        return CheckResult(
            name="aw-specs-check",
            passed=False,
            code="aw-specs-check",
            detail="; ".join(details[:5]),
            items=tuple(details),
        )
    return CheckResult(
        name="aw-specs-check", passed=True, detail="aw specs check passed"
    )


def _collect_all_published_texts_for_leak_scan(
    repo_root: Path,
    run_doc: Mapping[str, Any],
    companion_dir: Optional[Path],
    *,
    prepared_final_body: str,
    working_doc_id6: str,
) -> List[Tuple[str, str]]:
    """Collect ``(location, text)`` pairs for the final working body and every published record."""
    repo = Path(repo_root)
    rec_root = _records_root(repo)
    targets: List[Tuple[str, str]] = [(f"final:{working_doc_id6}", prepared_final_body)]
    seen_ids: Set[str] = {working_doc_id6}

    records_map = (
        run_doc.get("records") if isinstance(run_doc.get("records"), Mapping) else {}
    )
    for rid, rinfo in sorted(records_map.items()):
        if rid in seen_ids or not isinstance(rinfo, Mapping):
            continue
        if rinfo.get("status") == "archive" or rinfo.get("outcome") == "rejected":
            continue
        seen_ids.add(rid)
        rpath = resolve_record_path(repo, rid)
        if rpath is not None and rpath.is_file():
            with contextlib.suppress(OSError, UnicodeDecodeError):
                loc = _portable_record_rel_path(rpath, repo, rec_root)
                targets.append((loc, rpath.read_text(encoding="utf-8")))

    # Include live matrix.md and tracked <C>/alternatives/ draft matrices when present
    if companion_dir is not None:
        mpath = companion_dir / "matrix.md"
        if mpath.is_file():
            with contextlib.suppress(OSError, UnicodeDecodeError):
                targets.append(
                    ("companion:matrix.md", mpath.read_text(encoding="utf-8"))
                )
        alt_dir = companion_dir / "alternatives"
        if alt_dir.is_dir():
            for apath in sorted(alt_dir.rglob("*")):
                if not apath.is_file():
                    continue
                with contextlib.suppress(OSError, UnicodeDecodeError):
                    rel_alt = apath.relative_to(alt_dir).as_posix()
                    targets.append(
                        (
                            f"companion:alternatives/{rel_alt}",
                            apath.read_text(encoding="utf-8"),
                        )
                    )

    return targets


def _compute_investigated_questions(
    run_doc: Mapping[str, Any],
    obligations: Sequence[Mapping[str, Any]],
    surviving_labels: Sequence[str],
) -> Dict[str, List[str]]:
    """Compute per-question surviving investigating participants for ``R-117a``."""
    surv_set = set(surviving_labels)
    ob_ids = [
        str(o.get("id") or f"B-{idx + 1}").strip() for idx, o in enumerate(obligations)
    ]

    explicit = run_doc.get("investigated_questions")
    if isinstance(explicit, Mapping):
        out: Dict[str, List[str]] = {}
        for oid in ob_ids:
            vals = explicit.get(oid)
            if isinstance(vals, Sequence) and not isinstance(vals, (str, bytes)):
                out[oid] = [
                    str(v)
                    for v in vals
                    if str(v).strip() and (not surv_set or str(v) in surv_set)
                ]
            else:
                out[oid] = []
        return out

    qpart = run_doc.get("question_partition")
    if isinstance(qpart, Mapping) and isinstance(
        qpart.get("question_to_participants"), Mapping
    ):
        qmap = qpart["question_to_participants"]
        return {
            oid: [str(p) for p in (qmap.get(oid) or ()) if str(p) in surv_set]
            for oid in ob_ids
        }

    # Fall back to working_doc_coverage when present, else all surviving participants
    cov = run_doc.get("working_doc_coverage")
    if isinstance(cov, Mapping):
        out_cov: Dict[str, List[str]] = {}
        for oid in ob_ids:
            val = cov.get(oid)
            covered = (isinstance(val, str) and bool(val.strip())) or (
                isinstance(val, Sequence)
                and not isinstance(val, (str, bytes))
                and any(isinstance(x, str) and x.strip() for x in val)
            )
            out_cov[oid] = list(surviving_labels) if covered else []
        return out_cov

    return {oid: list(surviving_labels) for oid in ob_ids}


def run_r63_checks(
    repo_root: Path,
    run_doc: Mapping[str, Any],
    *,
    companion_dir: Optional[Path],
    prepared_body: str,
    scan_body_for_placeholders: Optional[str] = None,
    spec_on_disk_path: Optional[Path] = None,
) -> R63CheckReport:
    """Run every deterministic ``R-63`` and research evidence check without extra dispatches."""
    repo = Path(repo_root)
    kind = str(run_doc.get("kind") or "spec")
    working_doc_id6 = str(run_doc.get("working_doc_id6") or "")
    checks: List[CheckResult] = []
    blocking: List[str] = []

    obligations = _load_frozen_obligations(run_doc, companion_dir)
    obligation_ids = [
        str(o.get("id") or f"B-{idx + 1}").strip() for idx, o in enumerate(obligations)
    ]

    # 1. Spec-specific checks: aw specs check + at least one R-* requirement ID
    if kind == "spec":
        sc = _run_specs_check_on_body(
            repo, working_doc_id6, prepared_body, on_disk_path=spec_on_disk_path
        )
        checks.append(sc)
        if not sc.passed:
            blocking.append(sc.code or "aw-specs-check")

        req_ids, _ac_ids = _production_checks.parse_spec_requirement_ids(prepared_body)
        r_ids = sorted(rid for rid in req_ids if rid.startswith("R-"))
        if r_ids:
            checks.append(
                CheckResult(
                    name="spec-requirement-ids",
                    passed=True,
                    detail=f"parsed {len(r_ids)} R-* requirement ID(s)",
                    items=tuple(r_ids),
                )
            )
        else:
            checks.append(
                CheckResult(
                    name="spec-requirement-ids",
                    passed=False,
                    code="missing-requirement-ids",
                    detail="spec declares zero R-* requirement IDs",
                )
            )
            blocking.append("missing-requirement-ids")

    # 2. Brief obligation coverage (R-43 (d))
    if obligation_ids:
        cov = run_doc.get("working_doc_coverage")
        missing_obs = _synth_loops.check_obligation_coverage_map(cov, obligation_ids)
        if missing_obs:
            checks.append(
                CheckResult(
                    name="brief-coverage",
                    passed=False,
                    code="brief-coverage-missing",
                    detail=f"uncovered brief obligation(s): {', '.join(missing_obs)}",
                    items=tuple(missing_obs),
                )
            )
            blocking.append("brief-coverage-missing")
        else:
            checks.append(
                CheckResult(
                    name="brief-coverage",
                    passed=True,
                    detail=f"all {len(obligation_ids)} brief obligation(s) covered",
                )
            )

    # 3. Placeholder scan (TODO, TBD, <fill -> placeholder-text)
    ph_target = (
        scan_body_for_placeholders
        if scan_body_for_placeholders is not None
        else prepared_body
    )
    placeholders = _synth_loops.scan_placeholder_text(ph_target)
    if placeholders:
        checks.append(
            CheckResult(
                name="placeholder-text",
                passed=False,
                code="placeholder-text",
                detail=f"found placeholder marker(s): {', '.join(placeholders[:5])}",
                items=tuple(placeholders),
            )
        )
        blocking.append("placeholder-text")
    else:
        checks.append(
            CheckResult(
                name="placeholder-text",
                passed=True,
                detail="no placeholder markers found",
            )
        )

    # 4. Research evidence checks (R-114d..f, R-115, R-117a) with zero extra dispatches
    updated_ledger: Optional[Dict[str, Any]] = None
    capped_claim_ids: Tuple[str, ...] = ()
    completeness_dict: Optional[Dict[str, Any]] = None
    structure_dict: Optional[Dict[str, Any]] = None
    known_source_ids: Optional[Set[str]] = None

    if kind == "research":
        raw_ledger = (
            _synth_research.load_claims_ledger(companion_dir)
            if companion_dir is not None
            else None
        )
        effective_body = prepared_body
        if raw_ledger is not None:
            cap_res = _synth_research.reapply_confidence_caps_at_finalize(
                raw_ledger,
                citation_verdicts=run_doc.get("citation_verdicts"),
                candidate_max_confidence=run_doc.get("candidate_max_confidence"),
                last_checked_snapshot=run_doc.get("last_checked_snapshot"),
            )
            updated_ledger = cap_res.claims_ledger
            capped_claim_ids = tuple(
                str(c.get("claim_id") or c.get("id") or "")
                for c in cap_res.capped_claims
                if str(c.get("claim_id") or c.get("id") or "")
            )
            known_source_ids = {
                str(s.get("id")).strip()
                for s in (updated_ledger.get("sources") or ())
                if isinstance(s, Mapping) and s.get("id")
            }
            checks.append(
                CheckResult(
                    name="research-confidence-caps",
                    passed=True,
                    detail=(
                        f"re-applied R-114d..f with 0 dispatches; "
                        f"{len(capped_claim_ids)} capped claim(s)"
                    ),
                    items=capped_claim_ids,
                )
            )

        struct_res = _synth_research.validate_research_report_structure(
            effective_body,
            updated_ledger,
        )
        structure_dict = struct_res.to_dict()
        if struct_res.valid:
            checks.append(
                CheckResult(
                    name="research-report-structure",
                    passed=True,
                    detail="R-115 report structure valid",
                )
            )
        else:
            defect_msgs = [f"{d.code}: {d.message}" for d in struct_res.defects]
            checks.append(
                CheckResult(
                    name="research-report-structure",
                    passed=False,
                    code="research-structure-invalid",
                    detail="; ".join(defect_msgs[:5]),
                    items=tuple(defect_msgs),
                )
            )
            blocking.append("research-structure-invalid")

        if obligations:
            surv_labels = [lbl for lbl, _ in _surviving_candidates(run_doc)]
            investigated = _compute_investigated_questions(
                run_doc, obligations, surv_labels
            )
            answers = run_doc.get("research_answers") or run_doc.get("answers")
            comp_q = _synth_research.check_question_completeness(
                obligations,
                investigated,
                answers=answers if isinstance(answers, Mapping) else None,
                claims_ledger=updated_ledger,
            )
            completeness_dict = comp_q.to_dict()
            if comp_q.complete:
                checks.append(
                    CheckResult(
                        name="research-question-completeness",
                        passed=True,
                        detail=f"all {len(obligations)} brief question(s) answered or verified-inconclusive",
                    )
                )
            else:
                q_msgs = [f"{d.code}: {d.message}" for d in comp_q.defects]
                checks.append(
                    CheckResult(
                        name="research-question-completeness",
                        passed=False,
                        code="question-incomplete",
                        detail="; ".join(q_msgs[:5]),
                        items=tuple(q_msgs),
                    )
                )
                blocking.append("question-incomplete")

    # 5. Internal citation-key resolution
    unresolved_cites = check_internal_citation_keys(
        prepared_body, known_source_ids=known_source_ids
    )
    if unresolved_cites:
        checks.append(
            CheckResult(
                name="citation-keys",
                passed=False,
                code="unresolved-citation-key",
                detail=f"unresolved citation key(s): {', '.join(unresolved_cites[:5])}",
                items=tuple(unresolved_cites),
            )
        )
        blocking.append("unresolved-citation-key")
    else:
        checks.append(
            CheckResult(
                name="citation-keys",
                passed=True,
                detail="all internal citation keys resolve",
            )
        )

    # 6. Leak scan across all published records and final working document (R-63, R-88)
    ruleset = _leak_sanitizer.build_ruleset(repo, include_warn=False)
    leak_hits: List[str] = []
    for loc, text in _collect_all_published_texts_for_leak_scan(
        repo,
        run_doc,
        companion_dir,
        prepared_final_body=prepared_body,
        working_doc_id6=working_doc_id6,
    ):
        for finding in _leak_sanitizer.scan_text(
            text, loc, ruleset, include_warn=False
        ):
            if getattr(finding, "severity", "fail") == "fail":
                leak_hits.append(f"{finding.location} [{finding.rule}]")
    if leak_hits:
        checks.append(
            CheckResult(
                name="leak-scan",
                passed=False,
                code="leak-detected",
                detail=f"{len(leak_hits)} fail-level leak finding(s)",
                items=tuple(leak_hits),
            )
        )
        blocking.append("leak-detected")
    else:
        checks.append(
            CheckResult(
                name="leak-scan",
                passed=True,
                detail="zero fail-level leak findings across published records",
            )
        )

    # 7. Companion JSON schema validation (Section 6.6 -> companion-invalid)
    if companion_dir is not None:
        comp_val = _synth_outcome.validate_companion_files(companion_dir)
        if comp_val.valid:
            checks.append(
                CheckResult(
                    name="companion-schemas",
                    passed=True,
                    detail=f"validated {len(comp_val.checked_files)} companion JSON file(s)",
                )
            )
        else:
            diag_msgs = [
                f"{d.path}{('.' + d.field) if d.field else ''}: {d.message}"
                for d in comp_val.diagnostics
            ]
            checks.append(
                CheckResult(
                    name="companion-schemas",
                    passed=False,
                    code="companion-invalid",
                    detail="; ".join(diag_msgs[:5]),
                    items=tuple(diag_msgs),
                )
            )
            blocking.append("companion-invalid")
    else:
        checks.append(
            CheckResult(
                name="companion-schemas",
                passed=False,
                code="companion-invalid",
                detail="brief companion directory not found",
            )
        )
        blocking.append("companion-invalid")

    return R63CheckReport(
        passed=(len(blocking) == 0),
        checks=tuple(checks),
        blocking_codes=tuple(dict.fromkeys(blocking)),
        updated_claims_ledger=updated_ledger,
        capped_claim_ids=capped_claim_ids,
        question_completeness=completeness_dict,
        report_structure=structure_dict,
    )


# ==================================================================================================
# R-64 evaluation for spec runs (E-02.2, E-02.3)
# ==================================================================================================


def evaluate_r64(
    repo_root: Path,
    run_doc: Mapping[str, Any],
    *,
    r63: R63CheckReport,
    ledger: _synth_loops.FindingsLedger,
) -> R64Evaluation:
    """Evaluate ``37jip-mej96 R-64`` conditions (a) through (f) for a spec run."""
    surviving = _surviving_candidates(run_doc)
    total_n = _effective_total_participants(run_doc)
    k = len(surviving)
    working_doc_id6 = str(run_doc.get("working_doc_id6") or "")

    # (a) synthesis over >= 2 non-incumbent candidates
    matrix_present = bool(run_doc.get("matrix_id6")) or bool(
        run_doc.get("restored_matrix")
    )
    cond_a = k >= 2 and (matrix_present or bool(run_doc.get("synthesis_completed")))

    # (b) >= 2 distinct requested model IDs among surviving non-incumbent candidates
    distinct_models = sorted(
        {
            mid
            for lbl, cinfo in surviving
            if (mid := _candidate_requested_model_id(lbl, cinfo, run_doc)) is not None
        }
    )
    cond_b = cond_a and len(distinct_models) >= 2

    # (c) every R-63 check passes
    cond_c = r63.passed

    # (d) working-document loop outcome is converged, or accepted with zero open material findings
    loops_raw = (
        run_doc.get("loops") if isinstance(run_doc.get("loops"), Mapping) else {}
    )
    wloop = (
        loops_raw.get(working_doc_id6)
        if isinstance(loops_raw.get(working_doc_id6), Mapping)
        else {}
    )
    w_outcome = str(wloop.get("outcome") or "skipped")
    open_mat = (
        ledger.open_material_for_doc(working_doc_id6, repo_root)
        if working_doc_id6
        else []
    )
    open_mat_ids = tuple(str(f.get("id")) for f in open_mat if f.get("id"))
    if w_outcome == "converged":
        cond_d = len(open_mat_ids) == 0
    elif w_outcome == "accepted":
        cond_d = len(open_mat_ids) == 0
    else:
        cond_d = False

    # (e) zero open needs: maintainer conflicts
    conflicts = run_doc.get("conflicts") or []
    open_conflicts = tuple(
        str(c.get("id"))
        for c in conflicts
        if isinstance(c, Mapping)
        and c.get("needs") == "maintainer"
        and not c.get("decided")
    )
    cond_e = len(open_conflicts) == 0

    # (f) complete participation with zero dropped participants (never cleared by --allow-reduced / --continue-reduced)
    cond_f = total_n > 0 and k >= total_n
    is_single_survivor = total_n >= 2 and k == 1 and not cond_a

    blocking: List[str] = []
    if not cond_c:
        blocking.extend(r63.blocking_codes)
    if not cond_d:
        if w_outcome == "accepted" and open_mat_ids:
            blocking.append(
                f"working-loop:accepted-with-open-material ({', '.join(open_mat_ids)})"
            )
        else:
            blocking.append(f"working-loop:{w_outcome}")
    if not cond_e:
        blocking.append(f"open-maintainer-conflicts:{','.join(open_conflicts)}")
    if not cond_f:
        blocking.append(f"reduced-participation:{k}-of-{total_n}")

    return R64Evaluation(
        cond_a_synthesized_multi_candidate=cond_a,
        cond_b_distinct_models=cond_b,
        cond_c_r63_passed=cond_c,
        cond_d_working_loop_clean=cond_d,
        cond_e_no_open_maintainer_conflicts=cond_e,
        cond_f_complete_participation=cond_f,
        distinct_model_ids=tuple(distinct_models),
        surviving_candidate_count=k,
        total_participants=total_n,
        working_loop_outcome=w_outcome,
        open_material_finding_ids=open_mat_ids,
        open_maintainer_conflict_ids=open_conflicts,
        blocking_conditions=tuple(dict.fromkeys(blocking)),
        is_single_survivor=is_single_survivor,
    )


def _decide_spec_outcome(
    r64: R64Evaluation,
    *,
    run_id: str,
    working_doc_id6: str,
    keep_draft: bool,
    accept_limitations: Optional[str],
) -> Dict[str, Any]:
    """Compute spec terminal state, ``auto_advance``, exit code, and ``Next`` guidance."""
    c_to_f_all_hold = (
        r64.cond_c_r63_passed
        and r64.cond_d_working_loop_clean
        and r64.cond_e_no_open_maintainer_conflicts
        and r64.cond_f_complete_participation
    )
    c_to_e_hold = (
        r64.cond_c_r63_passed
        and r64.cond_d_working_loop_clean
        and r64.cond_e_no_open_maintainer_conflicts
    )
    multi_model_ok = (
        r64.cond_a_synthesized_multi_candidate and r64.cond_b_distinct_models
    )

    # AC-37b(ii): single-survivor of N >= 2 with (c)-(e) passing has no synthesis and cannot
    # advance via --accept-limitations; classify as not-multi-model (exit 0) while preserving
    # participation: 1 of N in provenance.
    clean_not_multi_model = (not multi_model_ok) and (
        c_to_f_all_hold or (r64.is_single_survivor and c_to_e_hold)
    )

    clean_accept_text = (
        accept_limitations.strip() if isinstance(accept_limitations, str) else None
    )

    if keep_draft:
        if c_to_f_all_hold or clean_not_multi_model:
            nxt = f"aw specs set to-review {working_doc_id6}"
            return {
                "state": "finalized-clean",
                "exit_code": 0,
                "outcome": "ok",
                "auto_advance": "kept-draft",
                "advance_to_review": False,
                "write_known_limitations": bool(clean_accept_text),
                "next": nxt,
                "next_actions": [nxt],
                "next_display": f"Next  {nxt}",
            }
        # Soft/hard R-63 limitation with --keep-draft
        if clean_accept_text and r64.cond_c_r63_passed:
            nxt = f"aw specs set to-review {working_doc_id6}"
            return {
                "state": "finalized-clean",
                "exit_code": 0,
                "outcome": "ok",
                "auto_advance": "kept-draft",
                "advance_to_review": False,
                "write_known_limitations": True,
                "next": nxt,
                "next_actions": [nxt],
                "next_display": f"Next  {nxt}",
            }
        lim_cmd = (
            f"aw synth finalize {run_id} --accept-limitations <text> --by-human --apply"
        )
        return {
            "state": "finalized-with-limitations",
            "exit_code": 1,
            "outcome": "findings",
            "auto_advance": "kept-draft",
            "advance_to_review": False,
            "write_known_limitations": True,
            "next": lim_cmd,
            "next_actions": [lim_cmd, f"aw specs set to-review {working_doc_id6}"],
            "next_display": f"Next  {lim_cmd}",
        }

    # All (a)-(f) hold -> auto-advance to to-review
    if multi_model_ok and c_to_f_all_hold:
        nxt = f"/aw-spec-review {working_doc_id6}"
        return {
            "state": "finalized-clean",
            "exit_code": 0,
            "outcome": "ok",
            "auto_advance": "multi-model",
            "advance_to_review": True,
            "write_known_limitations": False,
            "next": nxt,
            "next_actions": [nxt],
            "next_display": f"Next  {nxt}",
        }

    # (a) or (b) fails while clean (AC-37b cases i-v) -> stay draft, finalized-clean, exit 0
    if clean_not_multi_model:
        nxt = f"aw specs set to-review {working_doc_id6}"
        return {
            "state": "finalized-clean",
            "exit_code": 0,
            "outcome": "ok",
            "auto_advance": "not-multi-model",
            "advance_to_review": False,
            "write_known_limitations": bool(clean_accept_text),
            "next": nxt,
            "next_actions": [nxt],
            "next_display": f"Next  {nxt}",
        }

    # Some limitation in (c)-(f) failed
    if clean_accept_text is not None:
        # Advance to to-review ONLY when (a), (b), AND (c) hold
        if multi_model_ok and r64.cond_c_r63_passed:
            nxt = f"/aw-spec-review {working_doc_id6}"
            return {
                "state": "finalized-clean",
                "exit_code": 0,
                "outcome": "ok",
                "auto_advance": "limitations",
                "advance_to_review": True,
                "write_known_limitations": True,
                "next": nxt,
                "next_actions": [nxt],
                "next_display": f"Next  {nxt}",
            }
        # R-63 failed OR one-model run -> stays draft even under --accept-limitations --by-human
        lim_cmd = (
            f"aw synth finalize {run_id} --accept-limitations <text> --by-human --apply"
        )
        manual_cmd = f"aw specs set to-review {working_doc_id6}"
        nxt = manual_cmd if (not multi_model_ok and r64.cond_c_r63_passed) else lim_cmd
        return {
            "state": "finalized-with-limitations",
            "exit_code": 1,
            "outcome": "findings",
            "auto_advance": "none",
            "advance_to_review": False,
            "write_known_limitations": True,
            "next": nxt,
            "next_actions": list(dict.fromkeys([nxt, manual_cmd, lim_cmd])),
            "next_display": f"Next  {nxt}",
        }

    lim_cmd = (
        f"aw synth finalize {run_id} --accept-limitations <text> --by-human --apply"
    )
    return {
        "state": "finalized-with-limitations",
        "exit_code": 1,
        "outcome": "findings",
        "auto_advance": "none",
        "advance_to_review": False,
        "write_known_limitations": True,
        "next": lim_cmd,
        "next_actions": [lim_cmd, f"aw specs set to-review {working_doc_id6}"],
        "next_display": f"Next  {lim_cmd}",
    }


def _decide_research_outcome(
    repo_root: Path,
    run_doc: Mapping[str, Any],
    *,
    r63: R63CheckReport,
    ledger: _synth_loops.FindingsLedger,
    final_record_rel_path: str,
) -> Dict[str, Any]:
    """Compute research finalize terminal state, exit code, and blocking conditions (R-117, R-117a)."""
    working_doc_id6 = str(run_doc.get("working_doc_id6") or "")
    loops_raw = (
        run_doc.get("loops") if isinstance(run_doc.get("loops"), Mapping) else {}
    )
    wloop = (
        loops_raw.get(working_doc_id6)
        if isinstance(loops_raw.get(working_doc_id6), Mapping)
        else {}
    )
    w_outcome = str(wloop.get("outcome") or "skipped")
    open_mat = (
        ledger.open_material_for_doc(working_doc_id6, repo_root)
        if working_doc_id6
        else []
    )
    open_mat_ids = [str(f.get("id")) for f in open_mat if f.get("id")]

    conflicts = run_doc.get("conflicts") or []
    open_conflicts = [
        str(c.get("id"))
        for c in conflicts
        if isinstance(c, Mapping)
        and c.get("needs") == "maintainer"
        and not c.get("decided")
    ]

    blocking: List[str] = []
    if not r63.passed:
        blocking.extend(r63.blocking_codes)
    if w_outcome in _SOFT_LIMITATION_LOOP_OUTCOMES:
        blocking.append(f"working-loop:{w_outcome}")
    elif w_outcome == "accepted" and open_mat_ids:
        blocking.append(
            f"working-loop:accepted-with-open-material ({', '.join(open_mat_ids)})"
        )
    elif w_outcome != "converged" and w_outcome != "accepted":
        blocking.append(f"working-loop:{w_outcome}")
    if open_conflicts:
        blocking.append(f"open-maintainer-conflicts:{','.join(open_conflicts)}")

    blocking = list(dict.fromkeys(blocking))
    clean = len(blocking) == 0
    run_id = str(run_doc.get("run_id") or "")
    actions = [final_record_rel_path, f"aw show {working_doc_id6}"]
    if not clean:
        actions.append(f"aw synth findings {run_id} --open")
    return {
        "state": "finalized-clean" if clean else "finalized-with-limitations",
        "exit_code": 0 if clean else 1,
        "outcome": "ok" if clean else "findings",
        "auto_advance": None,
        "advance_to_review": False,
        "write_known_limitations": not clean,
        "blocking_conditions": blocking,
        "working_loop_outcome": w_outcome,
        "open_material_finding_ids": open_mat_ids,
        "open_maintainer_conflict_ids": open_conflicts,
        "next": final_record_rel_path,
        "next_actions": list(dict.fromkeys(actions)),
        "next_display": f"Next  {final_record_rel_path}",
    }


# ==================================================================================================
# Eligibility & Hard-block validation (E-01.2, Section 3.6, Section 6.4)
# ==================================================================================================


def _validate_eligibility_and_hard_blocks(
    repo_root: Path,
    run_dir: Path,
    run_doc: Mapping[str, Any],
    replayed: _synth_state.ReplayedRunState,
    companion_dir: Optional[Path],
) -> None:
    """Validate state eligibility and Section 6.4 hard blocks before any mutation."""
    run_id = str(run_doc.get("run_id") or Path(run_dir).name)
    kind = str(run_doc.get("kind") or "spec")
    brief_path = str(
        run_doc.get("original_brief_path")
        or (run_doc.get("brief") or {}).get("path")
        or "<brief>"
    )

    if not replayed.valid:
        raise SynthFinalizeError(
            "corrupt-event-log",
            f"cannot finalize run {run_id}: event log is corrupt ({replayed.error})",
            exit_code=2,
            detail={"run_id": run_id, "state": "failed"},
        )

    eff_state = str(run_doc.get("state") or replayed.state or "prepared")
    # Prefer replayed state when state.json / run.json lagged, unless run_doc explicitly holds an eligible state
    if replayed.state in (
        "failed",
        "cancelled",
        "superseded",
        "finalized-clean",
        "finalized-with-limitations",
    ):
        eff_state = replayed.state

    if eff_state not in ELIGIBLE_FINALIZE_STATES:
        nxt, acts = _synth_engine.build_next_actions(
            run_id,
            state=eff_state,
            kind=kind,
            brief_path=brief_path,
            working_doc_id6=run_doc.get("working_doc_id6"),
        )
        raise SynthFinalizeError(
            "wrong-state",
            f"cannot finalize run {run_id} in state {eff_state!r}; finalize is permitted only "
            f"from ready-to-finalize, capped, or waiting-for-human. Next: {nxt}",
            exit_code=2,
            detail={
                "run_id": run_id,
                "state": eff_state,
                "next": nxt,
                "next_actions": list(acts),
            },
        )

    surviving = _surviving_candidates(run_doc)
    working_doc_id6 = str(run_doc.get("working_doc_id6") or "").strip()
    working_path = (
        resolve_record_path(repo_root, working_doc_id6) if working_doc_id6 else None
    )
    has_working_doc = bool(
        working_doc_id6 and working_path is not None and working_path.is_file()
    )
    has_candidates = len(surviving) > 0 or has_working_doc

    has_earlier_working_revision = False
    if has_working_doc:
        if companion_dir is not None and (companion_dir / "revisions").is_dir():
            has_earlier_working_revision = any(
                (companion_dir / "revisions").glob(f"{working_doc_id6}-r*.md")
            )
        if not has_earlier_working_revision:
            body_now = _read_current_working_body(repo_root, run_doc, companion_dir)
            has_earlier_working_revision = bool(body_now.strip())

    # Check unresolved unknown-outcome dispatches regardless of waiting_reason
    unknown_dids = sorted(
        did
        for did, dinfo in replayed.dispatches.items()
        if str(dinfo.get("status") or "") == "unknown-outcome"
    )
    if unknown_dids:
        nxt, acts = _synth_engine.build_next_actions(
            run_id,
            state="waiting-for-human",
            waiting_reason="unknown-outcome",
            kind=kind,
            brief_path=brief_path,
            unknown_dispatches=unknown_dids,
        )
        raise SynthFinalizeError(
            "unknown-outcome",
            f"cannot finalize run {run_id}: unresolved unknown-outcome dispatch(es): "
            f"{', '.join(unknown_dids)}. Resolve with decide --recover-result or --abandon-attempt --by-human.",
            exit_code=2,
            detail={
                "run_id": run_id,
                "hard_block": "unknown-outcome",
                "unknown_dispatches": unknown_dids,
                "next": nxt,
                "next_actions": list(acts),
            },
        )

    # Check waiting-for-human hard block table (Section 6.4)
    waiting_reason = run_doc.get("waiting_reason") or replayed.waiting_reason
    if eff_state == "waiting-for-human" and waiting_reason:
        wr = str(waiting_reason)
        if _synth_engine.is_waiting_reason_hard_block(
            wr,
            has_candidates=has_candidates,
            has_working_doc=has_working_doc,
            has_earlier_working_revision=has_earlier_working_revision,
        ):
            pending_alts, sel_rec = _synth_engine._pending_alternatives_for_actions(
                run_doc
            )
            nxt, acts = _synth_engine.build_next_actions(
                run_id,
                state="waiting-for-human",
                waiting_reason=wr,
                kind=kind,
                brief_path=brief_path,
                pending_alternatives=pending_alts,
                selector_recommendation=sel_rec,
                has_candidates=has_candidates,
                has_working_doc=has_working_doc,
                has_earlier_working_revision=has_earlier_working_revision,
            )
            spec_wr = _synth_engine.WAITING_REASONS.get(wr)
            guidance = spec_wr.summary if spec_wr else f"Resolve hard block {wr}."
            raise SynthFinalizeError(
                wr,
                f"cannot finalize run {run_id}: hard block {wr!r}. {guidance} Next: {nxt}",
                exit_code=2,
                detail={
                    "run_id": run_id,
                    "hard_block": wr,
                    "next": nxt,
                    "next_actions": list(acts),
                },
            )

    # Zero surviving candidates hard block
    if not has_candidates:
        from_run_none = (
            f"aw synth {kind} {brief_path} --from-run {run_id} --reuse none --apply"
        )
        raise SynthFinalizeError(
            "no-candidates-available",
            f"cannot finalize run {run_id}: zero surviving candidates exist. "
            f"Start a new run with: {from_run_none}",
            exit_code=2,
            detail={
                "run_id": run_id,
                "hard_block": "no-candidates-available",
                "next": from_run_none,
                "next_actions": [
                    from_run_none,
                    f"aw synth cancel {run_id} --reason <text> --apply",
                ],
            },
        )

    # Missing working document hard block (e.g. spec run capped during generation with N >= 2)
    if not has_working_doc:
        from_run_refine = (
            f"aw synth {kind} {brief_path} --from-run {run_id} --reuse refine --apply"
        )
        actions: List[str] = []
        if len(surviving) == 1:
            cont_cmd = f"aw synth resume {run_id} --continue-reduced --apply"
            actions.append(cont_cmd)
            actions.append(from_run_refine)
            msg = (
                f"cannot finalize run {run_id}: no working {kind} record exists yet "
                f"(1 surviving candidate). Continue with `{cont_cmd}` or start a new run "
                f"with `{from_run_refine}`."
            )
        else:
            actions.append(from_run_refine)
            if len(surviving) > 1:
                actions.append(f"aw synth resume {run_id} --continue-reduced --apply")
            msg = (
                f"cannot finalize run {run_id}: no working {kind} record exists yet. "
                f"Start a new run with `{from_run_refine}`."
            )
        actions.append(f"aw synth cancel {run_id} --reason <text> --apply")
        raise SynthFinalizeError(
            "no-working-document",
            msg,
            exit_code=2,
            detail={
                "run_id": run_id,
                "hard_block": "no-working-document",
                "surviving_candidates": len(surviving),
                "next": actions[0],
                "next_actions": actions,
            },
        )


# ==================================================================================================
# Journal plan builder and step executor (E-01.5, E-03)
# ==================================================================================================


def _classify_run_research_records(
    repo_root: Path,
    run_doc: Mapping[str, Any],
) -> Dict[str, Any]:
    """Classify all research records in ``run_doc`` for R-66 transitions and R-97 flushes."""
    kind = str(run_doc.get("kind") or "spec")
    brief = run_doc.get("brief") if isinstance(run_doc.get("brief"), Mapping) else {}
    brief_id6 = str(brief.get("id6") or "").strip()
    working_doc_id6 = str(run_doc.get("working_doc_id6") or "").strip()
    matrix_id6 = str(run_doc.get("matrix_id6") or "").strip()

    records_map = (
        run_doc.get("records") if isinstance(run_doc.get("records"), Mapping) else {}
    )
    adopted_candidates = _extract_matrix_adopted_candidate_ids(run_doc)
    surviving = _surviving_candidates(run_doc)

    # Single-survivor spec run: sole candidate directly produced the spec (no matrix)
    if kind == "spec" and not matrix_id6 and len(surviving) == 1:
        sole_id6 = str(surviving[0][1].get("id6") or "")
        if sole_id6 and sole_id6 != working_doc_id6:
            adopted_candidates.add(sole_id6)

    rejected_cand_ids: Set[str] = set()
    cands = (
        run_doc.get("candidates")
        if isinstance(run_doc.get("candidates"), Mapping)
        else {}
    )
    for cinfo in cands.values():
        if isinstance(cinfo, Mapping) and (
            cinfo.get("rejected") or cinfo.get("failed")
        ):
            if cinfo.get("id6"):
                rejected_cand_ids.add(str(cinfo["id6"]))
    raw_alts_cls = run_doc.get("alternative_syntheses")
    alt_vals_cls = (
        raw_alts_cls.values()
        if isinstance(raw_alts_cls, Mapping)
        else (
            raw_alts_cls
            if isinstance(raw_alts_cls, Sequence)
            and not isinstance(raw_alts_cls, (str, bytes))
            else ()
        )
    )
    for ainfo in alt_vals_cls:
        if isinstance(ainfo, Mapping) and (
            ainfo.get("rejected") or ainfo.get("failed")
        ):
            if ainfo.get("id6"):
                rejected_cand_ids.add(str(ainfo["id6"]))
    for rid in run_doc.get("rejected_records") or ():
        if isinstance(rid, str) and rid.strip():
            rejected_cand_ids.add(rid.strip())

    sel_info_cls = run_doc.get("synthesis_selection")
    selected_alt_id6 = (
        str(sel_info_cls.get("selected_id6") or "").strip()
        if isinstance(sel_info_cls, Mapping)
        else ""
    )

    intermediates: List[Dict[str, Any]] = []
    rejected: List[str] = []
    ctx = _meta_context(repo_root)

    for rid, rinfo in sorted(records_map.items()):
        if not isinstance(rinfo, Mapping):
            continue
        rec_type = str(rinfo.get("record_type") or "research")
        if rec_type != "research":
            continue
        if rid == brief_id6:
            continue
        if kind == "research" and rid == working_doc_id6:
            continue
        if kind == "spec" and rid == working_doc_id6:
            continue

        cur_status = str(rinfo.get("status") or "")
        cur_outcome = str(rinfo.get("outcome") or "")
        run_role = str(rinfo.get("run_role") or "")
        with contextlib.suppress(Exception):
            st = _artifact_meta.read(rid, project_context=ctx)
            if st.status:
                cur_status = str(st.status)
            if st.fields.get("outcome"):
                cur_outcome = str(st.fields["outcome"])
            if not run_role and st.fields.get("run_role"):
                run_role = str(st.fields["run_role"])

        rkind = str(rinfo.get("kind") or "")
        is_rejected = (
            rid in rejected_cand_ids
            or cur_status == "archive"
            or cur_outcome == "rejected"
        )
        if is_rejected:
            if cur_status != "archive" or cur_outcome != "rejected":
                rejected.append(rid)
            continue

        if kind == "spec":
            if run_role == "alternative-synthesis":
                outcome = (
                    "adopted"
                    if (selected_alt_id6 and rid == selected_alt_id6)
                    else "informational"
                )
            elif rkind in ("assessment", "reconciliation-report"):
                outcome = "adopted"
            elif rid in adopted_candidates:
                outcome = "adopted"
            else:
                outcome = "informational"
            consumed_by: Optional[List[str]] = (
                [working_doc_id6] if working_doc_id6 else None
            )
        else:
            outcome = "informational"
            consumed_by = None

        intermediates.append(
            {
                "id6": rid,
                "kind": rkind,
                "outcome": outcome,
                "consumed_by": consumed_by,
                "current_status": cur_status,
            }
        )

    return {
        "brief_id6": brief_id6,
        "matrix_id6": matrix_id6,
        "working_doc_id6": working_doc_id6,
        "intermediates": intermediates,
        "rejected": sorted(set(rejected)),
    }


def _build_journal_steps(
    repo_root: Path,
    run_doc: Mapping[str, Any],
    *,
    classification: Mapping[str, Any],
    decision: Mapping[str, Any],
    accept_limitations: Optional[str],
    commit: bool,
) -> List[Dict[str, Any]]:
    """Build the ordered, idempotent owner-verb step plan for ``journal.json``."""
    kind = str(run_doc.get("kind") or "spec")
    run_id = str(run_doc.get("run_id") or "")
    brief_id6 = str(classification["brief_id6"])
    matrix_id6 = str(classification["matrix_id6"])
    working_doc_id6 = str(classification["working_doc_id6"])
    steps: List[Dict[str, Any]] = []

    def _add(step_key: str, op: str, target: Optional[str], **params: Any) -> None:
        entry: Dict[str, Any] = {
            "step_key": step_key,
            "op": op,
            "target": target,
            "completed": False,
            "completed_at": None,
            "result": None,
        }
        if params:
            entry["params"] = params
        steps.append(entry)

    # 1. Flush deferred companion bodies (R-97)
    if matrix_id6:
        _add(f"flush_matrix:{matrix_id6}", "flush-body", matrix_id6)

    if kind == "research" and working_doc_id6:
        _add(
            f"write_final_research:{working_doc_id6}",
            "write-final-research",
            working_doc_id6,
        )
    elif kind == "spec" and working_doc_id6:
        _add(f"write_final_spec:{working_doc_id6}", "write-final-spec", working_doc_id6)

    # 2. Set outcome + consumed-by for every non-rejected intermediate research record (R-66)
    for item in classification["intermediates"]:
        rid = str(item["id6"])
        _add(
            f"set_outcome:{rid}",
            "research-set-outcome",
            rid,
            outcome=item["outcome"],
            consumed_by=item["consumed_by"],
            clear_consumed=(item["consumed_by"] is None),
        )

    # 3. Promote every non-rejected intermediate research record to reference/YYYYMM/ (R-66)
    for item in classification["intermediates"]:
        rid = str(item["id6"])
        if item.get("current_status") != "reference":
            _add(
                f"promote_intermediate:{rid}",
                "research-promote",
                rid,
                status="reference",
            )

    # 4. Archive any unarchived rejected or cancelled outputs with outcome rejected (R-66)
    for rid in classification["rejected"]:
        _add(
            f"archive_rejected:{rid}",
            "research-archive-rejected",
            rid,
            outcome="rejected",
            status="archive",
        )

    # 5. Promote the brief research-prompt to reference/YYYYMM/ (moves <C>!)
    if brief_id6:
        ctx = _meta_context(repo_root)
        brief_status = None
        with contextlib.suppress(Exception):
            brief_status = _artifact_meta.read(brief_id6, project_context=ctx).status
        if brief_status != "reference":
            _add(
                f"promote_brief:{brief_id6}",
                "research-promote-brief",
                brief_id6,
                status="reference",
            )

    # 6. Final working-document transitions / notes
    if kind == "research" and working_doc_id6:
        _add(
            f"set_outcome_final:{working_doc_id6}",
            "research-set-outcome",
            working_doc_id6,
            outcome="informational",
            consumed_by=None,
            clear_consumed=True,
        )
        _add(
            f"promote_final:{working_doc_id6}",
            "research-promote",
            working_doc_id6,
            status="reference",
        )
    elif kind == "spec" and working_doc_id6:
        clean_accept = (
            accept_limitations.strip() if isinstance(accept_limitations, str) else None
        )
        if clean_accept:
            _add(
                f"spec_note_limitations:{working_doc_id6}",
                "specs-note",
                working_doc_id6,
                message=f"synth finalize accept-limitations: {clean_accept}",
            )
        if decision.get("advance_to_review"):
            _add(
                f"spec_set_to_review:{working_doc_id6}",
                "specs-set",
                working_doc_id6,
                status="to-review",
                message=(
                    f"synth finalize: {decision['state']} "
                    f"(auto_advance={decision['auto_advance']}, run={run_id})"
                ),
            )
        else:
            _add(
                f"spec_note_finalized:{working_doc_id6}",
                "specs-note",
                working_doc_id6,
                message=(
                    f"synth finalize: {decision['state']} "
                    f"(auto_advance={decision['auto_advance']}, run={run_id})"
                ),
            )

    # 7. Cleanup remaining dispatch worktrees (R-81)
    _add(f"cleanup_worktrees:{run_id}", "cleanup-worktrees", run_id)

    # 8. Record terminal run state in events.jsonl, state.json, and run.json
    _add(f"record_terminal_state:{run_id}", "record-terminal-state", run_id)

    # 9. Final step: write receipt.json (mirrored to post-move <C>)
    # Note: optional --commit runs immediately after the journal completes so both
    # finalized <C>/journal.json and <C>/receipt.json are committed cleanly.
    _add(f"write_receipt:{run_id}", "write-receipt", run_id)

    return steps


def _run_research_set_outcome_owner(
    repo_root: Path,
    id6: str,
    *,
    outcome: Optional[str],
    consumed_by: Optional[Sequence[str]],
    clear_consumed: bool,
    research_root: Optional[Path] = None,
) -> None:
    repo = Path(repo_root)
    resolved_research_root = (
        Path(research_root)
        if research_root is not None
        else _research_contract.resolve_research_root(repo)
    )
    consumed_str: Optional[str] = None
    if clear_consumed:
        consumed_str = "-"
    elif consumed_by is not None:
        consumed_str = ",".join(str(c) for c in consumed_by)
    ns = argparse.Namespace(
        dir=str(repo),
        research_root=str(resolved_research_root),
        id=id6,
        to=outcome,
        consumed_by=consumed_str,
        apply=True,
    )
    buf_out = io.StringIO()
    buf_err = io.StringIO()
    with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
        rc = _research_cmd.run_set_outcome(ns)
    if rc != 0:
        detail = (buf_err.getvalue() or buf_out.getvalue()).strip()
        raise SynthFinalizeError(
            "transition-failed",
            f"aw research set-outcome failed for {id6}: {detail}",
            exit_code=2,
        )


def _check_text_for_leaks(repo_root: Path, text: str, location: str) -> None:
    """Fail closed with ``leak-detected`` (exit 2) when ``text`` contains a fail-level leak."""
    ruleset = _leak_sanitizer.build_ruleset(Path(repo_root), include_warn=False)
    hits = [
        f"{f.location} [{f.rule}]"
        for f in _leak_sanitizer.scan_text(text, location, ruleset, include_warn=False)
        if getattr(f, "severity", "fail") == "fail"
    ]
    if hits:
        raise SynthFinalizeError(
            "leak-detected",
            f"fail-level leak finding(s) in {location}: {', '.join(hits[:5])}",
            exit_code=2,
            detail={"location": location, "findings": hits},
        )


def _run_research_promote_owner(
    repo_root: Path,
    id6: str,
    new_status: str,
    *,
    research_root: Optional[Path] = None,
) -> Tuple[Path, List[str]]:
    repo = Path(repo_root)
    resolved_research_root = (
        Path(research_root)
        if research_root is not None
        else _research_contract.resolve_research_root(repo)
    )
    move, err = _research_archive.plan_transition(
        resolved_research_root, id6, new_status
    )
    if err or move is None:
        raise SynthFinalizeError(
            "transition-failed",
            f"aw research promote failed for {id6} -> {new_status}: {err}",
            exit_code=2,
        )
    touched = _research_archive.apply_moves(repo, resolved_research_root, [move])
    return move.new_path, list(touched)


def _collect_finalize_commit_paths(
    repo_root: Path,
    run_doc: Mapping[str, Any],
    companion_dir: Optional[Path],
    *,
    run_dir: Optional[Path] = None,
    extra_paths: Sequence[str] = (),
) -> List[str]:
    """Collect strictly finalize-touched tracked paths inside ``repo_root`` for ``--commit``."""
    repo = Path(repo_root).resolve()
    ctx = _meta_context(repo_root)
    rec_root = Path(ctx.logical_roots["records"]).resolve()

    # In companion/home backends where records live outside repo_root, skip repo git commit
    if not rec_root.is_relative_to(repo):
        return []

    run_dir_prefix: Optional[str] = None
    if run_dir is not None:
        with contextlib.suppress(ValueError, OSError):
            run_dir_prefix = (
                Path(run_dir).resolve().relative_to(repo).as_posix().rstrip("/")
            )

    paths: List[str] = []
    for ep in extra_paths:
        if isinstance(ep, str) and ep and not ep.startswith(".."):
            with contextlib.suppress(ValueError, OSError):
                ep_p = (repo / ep).resolve()
                if ep_p.is_relative_to(repo):
                    paths.append(ep_p.relative_to(repo).as_posix())

    record_ids: Set[str] = set()
    brief = run_doc.get("brief") if isinstance(run_doc.get("brief"), Mapping) else {}
    if brief.get("id6"):
        record_ids.add(str(brief["id6"]))
    if run_doc.get("working_doc_id6"):
        record_ids.add(str(run_doc["working_doc_id6"]))
    if run_doc.get("matrix_id6"):
        record_ids.add(str(run_doc["matrix_id6"]))
    for rid in run_doc.get("records") or {}:
        record_ids.add(str(rid))

    with _artifact_meta.scan_once():
        for rid in sorted(record_ids):
            rpath = resolve_record_path(repo_root, rid, project_context=ctx)
            if rpath is not None and rpath.is_file():
                with contextlib.suppress(ValueError, OSError):
                    paths.append(rpath.resolve().relative_to(repo).as_posix())
            meta_file = rec_root / "meta" / f"{rid}.jsonl"
            if meta_file.is_file():
                with contextlib.suppress(ValueError, OSError):
                    paths.append(meta_file.resolve().relative_to(repo).as_posix())
            # Include prior path if moved inside repo so git stages both deletion and addition
            old_rel = (run_doc.get("records") or {}).get(rid, {}).get("path")
            if isinstance(old_rel, str) and old_rel and not old_rel.startswith(".."):
                old_p = (repo / old_rel).resolve()
                if old_p.is_relative_to(repo):
                    paths.append(old_rel)

    if companion_dir is not None and companion_dir.is_dir():
        for child in sorted(companion_dir.rglob("*")):
            if child.is_file():
                with contextlib.suppress(ValueError, OSError):
                    paths.append(child.resolve().relative_to(repo).as_posix())

    # Never include gitignored .aw/state/ or <run_dir> paths
    filtered: List[str] = []
    for p in dict.fromkeys(paths):
        if p.startswith(".aw/state/") or p.startswith(".."):
            continue
        if run_dir_prefix and (
            p == run_dir_prefix or p.startswith(run_dir_prefix + "/")
        ):
            continue
        filtered.append(p)
    return filtered


def _run_finalize_commit(
    repo_root: Path,
    run_doc: Mapping[str, Any],
    companion_dir: Optional[Path],
    *,
    run_dir: Optional[Path] = None,
    extra_paths: Sequence[str] = (),
) -> Dict[str, Any]:
    commit_paths = _collect_finalize_commit_paths(
        repo_root,
        run_doc,
        companion_dir,
        run_dir=run_dir,
        extra_paths=extra_paths,
    )
    if not commit_paths:
        return {"committed": False, "paths": [], "reason": "no-in-repo-tracked-paths"}
    set_id = str(run_doc.get("set_id") or "synth")
    run_id = str(run_doc.get("run_id") or "")
    c_args = argparse.Namespace(
        no_plan=True,
        message=f"synth({set_id}): finalize run {run_id}",
        path_argv=["--", *commit_paths],
        dir=str(repo_root),
        commit=True,
        no_commit=False,
        trailers=[],
    )
    buf_out = io.StringIO()
    buf_err = io.StringIO()
    with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
        rc = _work_cmd.run_commit(c_args)
    if rc != 0:
        detail = (buf_err.getvalue() or buf_out.getvalue()).strip()
        return {
            "committed": False,
            "exit_code": rc,
            "paths": commit_paths,
            "error": detail[:300],
        }
    return {"committed": True, "exit_code": 0, "paths": commit_paths}


def _result_from_receipt(
    repo_root: Path,
    receipt: Mapping[str, Any],
    *,
    applied: bool,
    idempotent_replay: bool = False,
) -> _synth_engine.EngineResult:
    """Build an ``EngineResult`` from a finalized receipt dict."""
    state = str(receipt.get("state") or "finalized-clean")
    exit_code = int(receipt.get("exit_code", 0 if state == "finalized-clean" else 1))
    outcome = str(
        receipt.get("outcome") or ("ok" if state == "finalized-clean" else "findings")
    )
    run_id = str(receipt.get("run_id") or "")
    set_id = str(receipt.get("set_id") or "")
    nxt = str(receipt.get("next") or f"aw synth status {run_id}")
    nxt_acts = tuple(str(x) for x in (receipt.get("next_actions") or (nxt,)))
    warnings = tuple(str(w) for w in (receipt.get("warnings") or ()))
    data_payload = copy.deepcopy(dict(receipt))
    data_payload["idempotent_replay"] = idempotent_replay
    return _synth_engine.EngineResult(
        cmd="synth finalize",
        exit_code=exit_code,
        outcome=outcome,
        state=state,
        applied=applied,
        verified=True,
        complete=True,
        run_id=run_id,
        set_id=set_id,
        reason=receipt.get("reason"),
        message=str(receipt.get("message") or f"Finalized run {run_id} ({state})."),
        warnings=warnings,
        next=nxt,
        next_actions=nxt_acts,
        data=_synth_engine._redact_payload(repo_root, data_payload),
    )


def _apply_followup_accept_limitations(
    repo_root: Path,
    run_dir: Path,
    run_doc: Dict[str, Any],
    companion_dir: Optional[Path],
    existing_receipt: Mapping[str, Any],
    *,
    accept_limitations: str,
    keep_draft: bool,
    apply: bool,
    commit: bool,
) -> _synth_engine.EngineResult:
    """Handle follow-up ``--accept-limitations <text> --by-human`` on a draft ``finalized-with-limitations`` spec."""
    repo = Path(repo_root)
    rec_root = _records_root(repo)
    run_id = str(run_doc.get("run_id") or Path(run_dir).name)
    set_id = str(run_doc.get("set_id") or "")
    working_doc_id6 = str(
        run_doc.get("working_doc_id6") or existing_receipt.get("working_doc_id6") or ""
    )

    r64_raw = (
        existing_receipt.get("r64")
        if isinstance(existing_receipt.get("r64"), Mapping)
        else {}
    )
    cond_a = bool(r64_raw.get("a_synthesized_multi_candidate"))
    cond_b = bool(r64_raw.get("b_distinct_models"))
    cond_c = bool(r64_raw.get("c_r63_passed"))
    can_advance = cond_a and cond_b and cond_c and not keep_draft

    blocking_conditions = [
        str(x) for x in (existing_receipt.get("blocking_conditions") or ())
    ]
    new_state = "finalized-clean" if can_advance else "finalized-with-limitations"
    new_exit = 0 if can_advance else 1
    new_outcome = "ok" if can_advance else "findings"
    if keep_draft:
        new_auto = "kept-draft"
    elif can_advance:
        new_auto = "limitations"
    else:
        new_auto = "none"

    if can_advance:
        nxt = f"/aw-spec-review {working_doc_id6}"
        nxt_acts = [nxt]
    else:
        manual = f"aw specs set to-review {working_doc_id6}"
        lim_cmd = (
            f"aw synth finalize {run_id} --accept-limitations <text> --by-human --apply"
        )
        nxt = manual if (not (cond_a and cond_b) and cond_c) else lim_cmd
        nxt_acts = list(dict.fromkeys([nxt, manual, lim_cmd]))
    nxt_display = f"Next  {nxt}"

    if not apply:
        preview_cmd = (
            f"aw synth finalize {run_id} --accept-limitations <text> --by-human --apply"
        )
        return _synth_engine.EngineResult(
            cmd="synth finalize",
            exit_code=0,
            outcome="preview",
            state=str(existing_receipt.get("state") or "finalized-with-limitations"),
            applied=False,
            verified=True,
            complete=False,
            run_id=run_id,
            set_id=set_id,
            next=preview_cmd,
            next_actions=(preview_cmd,),
            message=f"Preview: accept limitations on {run_id} -> {new_state} (auto_advance={new_auto}).",
            data=_synth_engine._redact_payload(
                repo,
                {
                    "run_id": run_id,
                    "working_doc_id6": working_doc_id6,
                    "planned_state": new_state,
                    "auto_advance": new_auto,
                    "next_after_apply": nxt,
                    "next_display": nxt_display,
                },
            ),
        )

    # Update ## Known limitations in spec body with human acceptance note
    _check_text_for_leaks(repo, accept_limitations, "flag:accept-limitations")
    wpath = resolve_record_path(repo, working_doc_id6) if working_doc_id6 else None
    followup_extra_paths: List[str] = []
    if wpath is not None and wpath.is_file():
        with contextlib.suppress(ValueError, OSError):
            followup_extra_paths.append(
                wpath.resolve().relative_to(repo.resolve()).as_posix()
            )
        ctx = _meta_context(repo)
        cur_st = (
            _artifact_meta.read(working_doc_id6, project_context=ctx).status or "draft"
        )
        body = _strip_frontmatter(wpath.read_text(encoding="utf-8"))
        ledger = (
            _synth_loops.FindingsLedger.load(companion_dir, run_id=run_id)
            if companion_dir is not None
            else _synth_loops.FindingsLedger(run_id=run_id)
        )
        open_mat = ledger.open_material_for_doc(working_doc_id6, repo)
        open_confs = [
            c
            for c in (run_doc.get("conflicts") or [])
            if isinstance(c, Mapping)
            and c.get("needs") == "maintainer"
            and not c.get("decided")
        ]
        lim_md = render_known_limitations(
            blocking_conditions=blocking_conditions,
            open_material_findings=open_mat,
            open_conflicts=open_confs,
            accept_limitations_text=accept_limitations,
        )
        updated_body = _upsert_l2_section(body, _LIMITATIONS_HEADING, lim_md)
        mirrored = _artifact_meta.apply_in_file_mirror(
            updated_body, working_doc_id6, "spec", status=cur_st
        )
        _synth_state.atomic_write_text(wpath, mirrored)

        _synth_state.note_working_spec(
            repo,
            working_doc_id6,
            f"synth finalize accept-limitations: {accept_limitations}",
        )
        if can_advance:
            _synth_state.transition_working_spec(
                repo,
                working_doc_id6,
                "to-review",
                message=f"synth finalize: {new_state} (auto_advance={new_auto}, run={run_id})",
            )

    wpath_after = (
        resolve_record_path(repo, working_doc_id6) if working_doc_id6 else None
    )
    final_rel = (
        _portable_record_rel_path(wpath_after, repo, rec_root)
        if wpath_after is not None
        else str(existing_receipt.get("working_doc_path") or "")
    )
    final_status = None
    if working_doc_id6:
        with contextlib.suppress(Exception):
            final_status = _artifact_meta.read(
                working_doc_id6, project_context=_meta_context(repo)
            ).status

    updated_receipt = copy.deepcopy(dict(existing_receipt))
    updated_receipt.update(
        {
            "state": new_state,
            "exit_code": new_exit,
            "outcome": new_outcome,
            "auto_advance": new_auto,
            "working_doc_path": final_rel,
            "working_doc_status": final_status,
            "accept_limitations": accept_limitations,
            "next": nxt,
            "next_actions": nxt_acts,
            "next_display": nxt_display,
            "message": f"Finalized run {run_id}: {new_state}. auto_advance={new_auto}. {nxt_display}",
            "finalized_at": _synth_state.utc_now_iso(),
        }
    )
    run_doc["state"] = new_state
    run_doc["auto_advance"] = new_auto
    _synth_state.atomic_write_json(run_dir / _synth_state.RUN_FILENAME, dict(run_doc))
    if companion_dir is not None and companion_dir.is_dir():
        _synth_state.mirror_companion_provenance(
            run_dir, companion_dir, repo_root=repo, run_doc=run_doc
        )
    _synth_state.update_run_state_status(
        run_dir,
        new_state,
        extra={"auto_advance": new_auto, "working_doc_path": final_rel},
    )
    _synth_state.append_event(
        run_dir,
        "run-finalized",
        {
            "state": new_state,
            "auto_advance": new_auto,
            "working_doc_id6": working_doc_id6,
            "working_doc_path": final_rel,
            "accept_limitations": accept_limitations,
        },
        run_id=run_id,
        companion_dir=companion_dir,
        repo_root=repo,
    )
    _persist_receipt(run_dir, companion_dir, updated_receipt, repo_root=repo)
    result_receipt = copy.deepcopy(updated_receipt)
    if commit:
        result_receipt["commit"] = _run_finalize_commit(
            repo,
            run_doc,
            companion_dir,
            run_dir=run_dir,
            extra_paths=followup_extra_paths,
        )
    return _result_from_receipt(
        repo, result_receipt, applied=True, idempotent_replay=False
    )


# ==================================================================================================
# Main entry point: run_finalize
# ==================================================================================================


def run_finalize(
    repo_root: Path,
    run_selector: str = "last",
    *,
    apply: bool = False,
    keep_draft: bool = False,
    accept_limitations: Optional[str] = None,
    by_human: bool = False,
    commit: bool = False,
    progress_fn: Optional[_synth_engine.ProgressFn] = None,
    on_step_complete: Optional[Callable[[str, Dict[str, Any]], None]] = None,
) -> _synth_engine.EngineResult:
    """Execute preview or crash-safe journaled finalization for an ``aw synth`` run.

    - Without ``apply=True``, performs locking check, receipt idempotency check, flag validation,
      eligibility/hard-block checks, deterministic ``R-63`` checks, and ``R-64`` / ``R-117``
      evaluation, returning the planned journal steps without mutating any file or metadata log.
    - With ``apply=True``, acquires the per-run lock, writes ``journal.json`` before the first
      owner-verb call, resumes strictly from the first unrecorded ``step_key`` on crash re-entry,
      re-resolves ``<C>`` dynamically after brief promotion, and writes ``receipt.json`` last.
    """
    repo = Path(repo_root)
    entry = _synth_state.resolve_run_selector(repo, run_selector, mutating=False)
    run_dir = entry.run_dir
    run_id = entry.run_id

    # Pre-lock read-only flag validation so invalid flags (e.g. --accept-limitations on research)
    # exit 2 without creating even a lock file on disk.
    if accept_limitations is not None:
        peek_doc = _load_run_doc(run_dir, repo)
        peek_kind = str(peek_doc.get("kind") or "spec")
        if peek_kind == "research":
            raise SynthFinalizeError(
                "not-applicable",
                "--accept-limitations is not applicable to research runs (37jip-mej96 R-117)",
                exit_code=2,
                detail={"run_id": run_id, "kind": peek_kind},
            )
        if not by_human:
            raise SynthFinalizeError(
                "missing-human-attestation",
                "--accept-limitations requires --by-human (37jip-mej96 R-64)",
                exit_code=2,
                detail={"run_id": run_id},
            )
        if not str(accept_limitations).strip():
            raise SynthFinalizeError(
                "empty-limitations-reason",
                "--accept-limitations requires a non-empty justification text",
                exit_code=2,
                detail={"run_id": run_id},
            )
        _check_text_for_leaks(repo, str(accept_limitations), "flag:accept-limitations")

    # Enforce per-run locking (R-85): preview checks lock without writing; apply acquires lock
    lock: Optional[_synth_state.RunLockHandle] = None
    if apply:
        try:
            lock = _synth_state.acquire_run_lock(run_dir)
        except _synth_state.SynthStateError as exc:
            raise SynthFinalizeError(
                exc.code, exc.message, exit_code=exc.exit_code, detail=exc.detail
            ) from exc
    else:
        if _synth_state.is_run_locked(run_dir):
            raise SynthFinalizeError(
                "run-locked",
                f"run {run_id} is locked by another live process",
                exit_code=2,
                detail={"run_id": run_id},
            )

    try:
        ctx = _meta_context(repo)
        research_root = _research_contract.resolve_research_root(repo)
        run_doc = _load_run_doc(run_dir, repo)
        kind = str(run_doc.get("kind") or "spec")
        set_id = str(run_doc.get("set_id") or entry.set_id or "")
        comp = resolve_brief_companion_dir(repo, run_doc, project_context=ctx)

        # 1. Flag validation before any mutation (R-64, R-117, Section 3.6)
        if accept_limitations is not None:
            if kind == "research":
                raise SynthFinalizeError(
                    "not-applicable",
                    "--accept-limitations is not applicable to research runs (37jip-mej96 R-117)",
                    exit_code=2,
                    detail={"run_id": run_id, "kind": kind},
                )
            if not by_human:
                raise SynthFinalizeError(
                    "missing-human-attestation",
                    "--accept-limitations requires --by-human (37jip-mej96 R-64)",
                    exit_code=2,
                    detail={"run_id": run_id},
                )
            if not str(accept_limitations).strip():
                raise SynthFinalizeError(
                    "empty-limitations-reason",
                    "--accept-limitations requires a non-empty justification text",
                    exit_code=2,
                    detail={"run_id": run_id},
                )

        # 2. Receipt-first idempotency (R-63a): check both <run_dir>/receipt.json and <C>/receipt.json
        existing_receipt = _load_existing_receipt(run_dir, comp)
        if existing_receipt is not None:
            # Allow follow-up `--accept-limitations "<text>" --by-human` on a spec run that
            # previously finalized-with-limitations in draft (per R-67 Next guidance).
            can_followup_accept = (
                kind == "spec"
                and accept_limitations is not None
                and by_human
                and existing_receipt.get("state") == "finalized-with-limitations"
                and existing_receipt.get("working_doc_status") in (None, "draft")
            )
            if not can_followup_accept:
                return _result_from_receipt(
                    repo, existing_receipt, applied=bool(apply), idempotent_replay=True
                )
            return _apply_followup_accept_limitations(
                repo,
                run_dir,
                run_doc,
                comp,
                existing_receipt,
                accept_limitations=accept_limitations.strip(),
                keep_draft=keep_draft,
                apply=apply,
                commit=commit,
            )

        # 3. Check for in-progress crash-recovery journal before re-checking eligibility.
        # Reuse one scan_once() context across strictly read-only evaluation and planning phases
        # (exiting before journal persistence and step execution so post-move lookups see fresh disk state).
        with _artifact_meta.scan_once():
            existing_journal = _load_existing_journal(run_dir, comp)
            resuming_journal = existing_journal is not None and apply

            replayed = _synth_state.replay_run_state(run_dir, fail_closed_state=False)
            if not resuming_journal:
                _validate_eligibility_and_hard_blocks(
                    repo, run_dir, run_doc, replayed, comp
                )

            # 4. Prepare final body with provenance, research contradictions, and limitations
            working_doc_id6 = str(run_doc.get("working_doc_id6") or "")
            rec_root = Path(ctx.logical_roots["records"])
            post_brief_path, post_comp_dir = _predict_post_move_brief_and_companion(
                repo, run_doc
            )

            raw_working_body = _read_current_working_body(repo, run_doc, comp)
            provenance_md = render_synthesis_provenance(
                repo,
                run_dir,
                run_doc,
                companion_dir=comp,
                post_move_companion_dir=post_comp_dir,
            )

            # For research runs: pre-apply R-114d..f caps so capped claims enter ## Contradictions and open evidence
            pre_cap_ledger: Optional[Dict[str, Any]] = None
            staged_body = raw_working_body
            if kind == "research" and comp is not None:
                raw_claims = _synth_research.load_claims_ledger(comp)
                if raw_claims is not None:
                    pre_cap = _synth_research.reapply_confidence_caps_at_finalize(
                        raw_claims,
                        citation_verdicts=run_doc.get("citation_verdicts"),
                        candidate_max_confidence=run_doc.get(
                            "candidate_max_confidence"
                        ),
                        last_checked_snapshot=run_doc.get("last_checked_snapshot"),
                    )
                    pre_cap_ledger = pre_cap.claims_ledger
                    # Ensure R-114f capped claims and unverified sources appear in ## Contradictions and open evidence
                    pre_struct = _synth_research.validate_research_report_structure(
                        staged_body, pre_cap_ledger
                    )
                    if (
                        pre_struct.missing_capped_claims
                        or pre_struct.missing_contradictions
                        or pre_struct.missing_sources
                        or any(
                            d.code
                            in (
                                "missing-contradictions-section",
                                "empty-contradictions-section",
                                "false-none-contradictions",
                            )
                            for d in pre_struct.defects
                        )
                    ):
                        contra_md = _synth_research.format_contradictions_and_open_evidence_section(
                            pre_cap_ledger
                        )
                        staged_body = _upsert_l2_section(
                            staged_body,
                            _synth_research.CONTRADICTIONS_HEADING,
                            contra_md,
                        )

            staged_with_provenance = _upsert_l2_section(
                staged_body, _PROVENANCE_HEADING, provenance_md
            )

            # Run R-63 deterministic checks on prepared final body (before writing any files)
            r63 = run_r63_checks(
                repo,
                run_doc,
                companion_dir=comp,
                prepared_body=staged_with_provenance,
                scan_body_for_placeholders=staged_with_provenance,
            )

            ledger = (
                _synth_loops.FindingsLedger.load(comp, run_id=run_id)
                if comp is not None
                else _synth_loops.FindingsLedger(run_id=run_id)
            )

            r64: Optional[R64Evaluation] = None
            if kind == "spec":
                r64 = evaluate_r64(repo, run_doc, r63=r63, ledger=ledger)
                decision = _decide_spec_outcome(
                    r64,
                    run_id=run_id,
                    working_doc_id6=working_doc_id6,
                    keep_draft=keep_draft,
                    accept_limitations=accept_limitations,
                )
                blocking_conditions = list(r64.blocking_conditions)
            else:
                # Predict promoted final findings record path
                fin_move, _ferr = _research_archive.plan_transition(
                    research_root, working_doc_id6, "reference"
                )
                if fin_move is not None:
                    final_record_rel = _portable_record_rel_path(
                        fin_move.new_path, repo, rec_root
                    )
                else:
                    cur_wpath = resolve_record_path(
                        repo, working_doc_id6, project_context=ctx
                    )
                    final_record_rel = (
                        _portable_record_rel_path(cur_wpath, repo, rec_root)
                        if cur_wpath is not None
                        else working_doc_id6
                    )
                decision = _decide_research_outcome(
                    repo,
                    run_doc,
                    r63=r63,
                    ledger=ledger,
                    final_record_rel_path=final_record_rel,
                )
                blocking_conditions = list(decision["blocking_conditions"])

            # Build warnings list (including fixes-unverified if present)
            warnings_list: List[str] = list(run_doc.get("warnings") or [])
            for linfo in (run_doc.get("loops") or {}).values():
                if (
                    isinstance(linfo, Mapping)
                    and linfo.get("outcome") == "capped-unverified"
                ):
                    if "fixes-unverified" not in warnings_list:
                        warnings_list.append("fixes-unverified")
            warnings_list = list(dict.fromkeys(warnings_list))

            # Restore persisted journal state BEFORE rendering ## Known limitations so crash
            # re-entry before write_final_* produces the exact originally journaled body.
            eff_accept_limitations = accept_limitations
            r63_dict_for_receipt = r63.to_dict()
            r64_dict_for_receipt = r64.to_dict() if r64 is not None else None
            if resuming_journal and existing_journal is not None:
                saved_dec = existing_journal.get("decision")
                if isinstance(saved_dec, Mapping):
                    decision = dict(saved_dec)
                if isinstance(existing_journal.get("blocking_conditions"), list):
                    blocking_conditions = [
                        str(x) for x in existing_journal["blocking_conditions"]
                    ]
                if isinstance(existing_journal.get("warnings"), list):
                    warnings_list = [str(x) for x in existing_journal["warnings"]]
                if isinstance(existing_journal.get("r63"), Mapping):
                    r63_dict_for_receipt = dict(existing_journal["r63"])
                if isinstance(existing_journal.get("r64"), Mapping):
                    r64_dict_for_receipt = dict(existing_journal["r64"])
                if eff_accept_limitations is None and isinstance(
                    existing_journal.get("accept_limitations"), str
                ):
                    eff_accept_limitations = existing_journal["accept_limitations"]

            # Stage ## Known limitations when applicable
            final_prepared_body = staged_with_provenance
            if decision.get("write_known_limitations"):
                open_mat = (
                    ledger.open_material_for_doc(working_doc_id6, repo)
                    if working_doc_id6
                    else []
                )
                open_confs = [
                    c
                    for c in (run_doc.get("conflicts") or [])
                    if isinstance(c, Mapping)
                    and c.get("needs") == "maintainer"
                    and not c.get("decided")
                ]
                lim_md = render_known_limitations(
                    blocking_conditions=blocking_conditions,
                    open_material_findings=open_mat,
                    open_conflicts=open_confs,
                    accept_limitations_text=eff_accept_limitations,
                )
                final_prepared_body = _upsert_l2_section(
                    final_prepared_body, _LIMITATIONS_HEADING, lim_md
                )

            classification = _classify_run_research_records(repo, run_doc)
            planned_steps = _build_journal_steps(
                repo,
                run_doc,
                classification=classification,
                decision=decision,
                accept_limitations=eff_accept_limitations,
                commit=commit,
            )

            # 5. Preview mode (apply=False): zero mutations, return planned journal & verdict
            if not apply:
                preview_cmd = f"aw synth finalize {run_id} --apply"
                preview_data = {
                    "run_id": run_id,
                    "kind": kind,
                    "set_id": set_id,
                    "working_doc_id6": working_doc_id6,
                    "planned_state": decision["state"],
                    "planned_exit_code": decision["exit_code"],
                    "auto_advance": decision["auto_advance"],
                    "blocking_conditions": blocking_conditions,
                    "next_after_apply": decision["next"],
                    "next_display": decision["next_display"],
                    "r63": r63.to_dict(),
                    "r64": r64.to_dict() if r64 is not None else None,
                    "planned_steps": [
                        {
                            "step_key": s["step_key"],
                            "op": s["op"],
                            "target": s["target"],
                        }
                        for s in planned_steps
                    ],
                    "journal": {
                        "synth_schema": _synth_state.SYNTH_SCHEMA_VERSION,
                        "run_id": run_id,
                        "kind": kind,
                        "steps": planned_steps,
                    },
                }
                return _synth_engine.EngineResult(
                    cmd="synth finalize",
                    exit_code=0,
                    outcome="preview",
                    state=str(
                        run_doc.get("state") or replayed.state or "ready-to-finalize"
                    ),
                    applied=False,
                    verified=True,
                    complete=False,
                    run_id=run_id,
                    set_id=set_id,
                    next=preview_cmd,
                    next_actions=(preview_cmd,),
                    warnings=tuple(warnings_list),
                    message=(
                        f"Preview: finalize run {run_id} -> {decision['state']} "
                        f"(auto_advance={decision['auto_advance']}, {len(planned_steps)} steps)."
                    ),
                    data=_synth_engine._redact_payload(repo, preview_data),
                )

        # 6. Apply mode: initialize or resume crash-safe journal.json
        if existing_journal is not None:
            journal = copy.deepcopy(existing_journal)
        else:
            now_iso = _synth_state.utc_now_iso()
            journal = {
                "synth_schema": _synth_state.SYNTH_SCHEMA_VERSION,
                "run_id": run_id,
                "kind": kind,
                "created_at": now_iso,
                "updated_at": now_iso,
                "decision": copy.deepcopy(decision),
                "blocking_conditions": list(blocking_conditions),
                "warnings": list(warnings_list),
                "accept_limitations": eff_accept_limitations,
                "r63": copy.deepcopy(r63_dict_for_receipt),
                "r64": copy.deepcopy(r64_dict_for_receipt),
                "steps": planned_steps,
            }
            _persist_journal(run_dir, comp, journal, repo_root=repo)

        # Execute strictly unrecorded steps in order
        promoted_records: List[str] = []
        archived_records: List[str] = []
        removed_worktrees: List[str] = []
        touched_commit_paths: List[str] = []
        commit_info: Optional[Dict[str, Any]] = None
        receipt_dict: Optional[Dict[str, Any]] = None

        for step in journal["steps"]:
            if step.get("completed") is True:
                # Reconstruct summary lists from already-completed steps on resume
                sres = step.get("result")
                if isinstance(sres, Mapping):
                    if isinstance(sres.get("touched_paths"), list):
                        touched_commit_paths.extend(
                            str(x) for x in sres["touched_paths"] if x
                        )
                    if step.get("op") in (
                        "research-promote",
                        "research-promote-brief",
                    ) and sres.get("new_path"):
                        promoted_records.append(str(sres["new_path"]))
                    elif step.get("op") == "research-archive-rejected" and sres.get(
                        "new_path"
                    ):
                        archived_records.append(str(sres["new_path"]))
                    elif step.get("op") == "cleanup-worktrees" and isinstance(
                        sres.get("removed"), list
                    ):
                        removed_worktrees.extend(str(x) for x in sres["removed"])
                    elif step.get("op") == "commit-finalized":
                        commit_info = dict(sres)
                continue

            step_key = str(step["step_key"])
            op = str(step["op"])
            target = step.get("target")
            params = (
                step.get("params") if isinstance(step.get("params"), Mapping) else {}
            )

            # Re-resolve <C> only when missing or no longer on disk (fresh runs, crash resumptions,
            # external moves) rather than rescanning on every non-moving step.
            if comp is None or not comp.is_dir():
                comp = resolve_brief_companion_dir(repo, run_doc, project_context=ctx)
            step_result: Any = None

            if op == "flush-body":
                assert isinstance(target, str) and comp is not None
                flushed_path = _synth_state.flush_deferred_body(repo, target, comp)
                step_result = {
                    "path": _portable_record_rel_path(flushed_path, repo, rec_root)
                }

            elif op == "write-final-research":
                assert isinstance(target, str)
                wpath = resolve_record_path(repo, target, project_context=ctx)
                if wpath is None:
                    raise SynthFinalizeError(
                        "working-doc-missing",
                        f"working research record {target} not found on disk",
                        exit_code=2,
                    )
                cur_st = _artifact_meta.read(target, project_context=ctx).status
                mirrored = _artifact_meta.apply_in_file_mirror(
                    final_prepared_body, target, "research", status=cur_st
                )
                _synth_state.atomic_write_text(wpath, mirrored)
                if comp is not None and (r63.updated_claims_ledger or pre_cap_ledger):
                    _synth_research.write_claims_ledger(
                        comp, r63.updated_claims_ledger or pre_cap_ledger or {}
                    )
                step_result = {
                    "path": _portable_record_rel_path(wpath, repo, rec_root),
                    "sha256": _synth_state.sha256_text(final_prepared_body),
                }

            elif op == "write-final-spec":
                assert isinstance(target, str)
                wpath = resolve_record_path(repo, target, project_context=ctx)
                if wpath is None:
                    raise SynthFinalizeError(
                        "working-doc-missing",
                        f"working spec record {target} not found on disk",
                        exit_code=2,
                    )
                cur_st = (
                    _artifact_meta.read(target, project_context=ctx).status or "draft"
                )
                mirrored = _artifact_meta.apply_in_file_mirror(
                    final_prepared_body, target, "spec", status=cur_st
                )
                _synth_state.atomic_write_text(wpath, mirrored)
                # Re-verify aw specs check on actual bytes written to disk before any to-review transition
                disk_check = _run_specs_check_on_body(
                    repo, target, final_prepared_body, on_disk_path=wpath
                )
                if not disk_check.passed and decision.get("advance_to_review"):
                    raise SynthFinalizeError(
                        "aw-specs-check",
                        f"aw specs check failed on written spec {target}: {disk_check.detail}",
                        exit_code=2,
                    )
                step_result = {
                    "path": _portable_record_rel_path(wpath, repo, rec_root),
                    "sha256": _synth_state.sha256_text(final_prepared_body),
                    "specs_check_passed": disk_check.passed,
                }

            elif op == "research-set-outcome":
                assert isinstance(target, str)
                _run_research_set_outcome_owner(
                    repo,
                    target,
                    outcome=params.get("outcome"),
                    consumed_by=params.get("consumed_by"),
                    clear_consumed=bool(params.get("clear_consumed", False)),
                    research_root=research_root,
                )
                step_result = {
                    "outcome": params.get("outcome"),
                    "consumed_by": params.get("consumed_by") or [],
                }

            elif op == "research-promote":
                assert isinstance(target, str)
                new_status = str(params.get("status") or "reference")
                new_path, touched = _run_research_promote_owner(
                    repo, target, new_status, research_root=research_root
                )
                rel_new = _portable_record_rel_path(new_path, repo, rec_root)
                promoted_records.append(rel_new)
                touched_commit_paths.extend(touched)
                if target in (run_doc.get("records") or {}):
                    run_doc["records"][target]["status"] = new_status
                    run_doc["records"][target]["path"] = rel_new
                step_result = {
                    "status": new_status,
                    "new_path": rel_new,
                    "touched_paths": touched,
                }

            elif op == "research-archive-rejected":
                assert isinstance(target, str)
                _run_research_set_outcome_owner(
                    repo,
                    target,
                    outcome="rejected",
                    consumed_by=None,
                    clear_consumed=True,
                    research_root=research_root,
                )
                new_path, touched = _run_research_promote_owner(
                    repo, target, "archive", research_root=research_root
                )
                rel_new = _portable_record_rel_path(new_path, repo, rec_root)
                archived_records.append(rel_new)
                touched_commit_paths.extend(touched)
                if target in (run_doc.get("records") or {}):
                    run_doc["records"][target]["status"] = "archive"
                    run_doc["records"][target]["outcome"] = "rejected"
                    run_doc["records"][target]["path"] = rel_new
                step_result = {
                    "status": "archive",
                    "outcome": "rejected",
                    "new_path": rel_new,
                    "touched_paths": touched,
                }

            elif op == "research-promote-brief":
                assert isinstance(target, str)
                new_path, touched = _run_research_promote_owner(
                    repo, target, "reference", research_root=research_root
                )
                rel_new = _portable_record_rel_path(new_path, repo, rec_root)
                promoted_records.append(rel_new)
                touched_commit_paths.extend(touched)
                if isinstance(run_doc.get("brief"), dict):
                    run_doc["brief"]["path"] = rel_new
                if target in (run_doc.get("records") or {}):
                    run_doc["records"][target]["status"] = "reference"
                    run_doc["records"][target]["path"] = rel_new
                # Dynamically re-resolve <C> unconditionally after brief promotion moved it!
                comp = resolve_brief_companion_dir(
                    repo, run_doc, project_context=ctx
                ) or _research_contract.companion_dir_for(new_path)
                # Update state.json brief_path so subsequent helpers never target the pre-move <C>
                _synth_state.update_run_state_status(
                    run_dir,
                    str(run_doc.get("state") or "ready-to-finalize"),
                    extra={"brief_path": rel_new},
                )
                step_result = {
                    "status": "reference",
                    "new_path": rel_new,
                    "companion_dir": _portable_record_rel_path(comp, repo, rec_root),
                    "touched_paths": touched,
                }

            elif op == "specs-note":
                assert isinstance(target, str)
                msg = str(params.get("message") or f"synth finalize ({run_id})")
                _synth_state.note_working_spec(repo, target, msg)
                step_result = {"noted": True}

            elif op == "specs-set":
                assert isinstance(target, str)
                new_status = str(params.get("status") or "to-review")
                # Hard R-62 invariant check
                if new_status in FORBIDDEN_SPEC_STATUSES:
                    raise SynthFinalizeError(
                        "forbidden-spec-status",
                        f"aw synth is forbidden from setting spec status {new_status!r} (37jip-mej96 R-62)",
                        exit_code=2,
                    )
                wpath_before = resolve_record_path(repo, target, project_context=ctx)
                old_rel = (
                    _portable_record_rel_path(wpath_before, repo, rec_root)
                    if wpath_before is not None
                    else ""
                )
                msg = str(params.get("message") or f"synth finalize ({run_id})")
                _synth_state.transition_working_spec(
                    repo, target, new_status, message=msg
                )
                wpath_after = resolve_record_path(repo, target, project_context=ctx)
                rel_after = (
                    _portable_record_rel_path(wpath_after, repo, rec_root)
                    if wpath_after is not None
                    else ""
                )
                spec_touched = [p for p in (old_rel, rel_after) if p]
                touched_commit_paths.extend(spec_touched)
                if target in (run_doc.get("records") or {}):
                    run_doc["records"][target]["status"] = new_status
                    if rel_after:
                        run_doc["records"][target]["path"] = rel_after
                step_result = {
                    "status": new_status,
                    "old_path": old_rel,
                    "new_path": rel_after,
                    "touched_paths": spec_touched,
                }

            elif op == "cleanup-worktrees":
                removed = _synth_dispatch.cleanup_run_worktrees(repo, run_id)
                rel_removed = [
                    _synth_state.repo_relative_posix(p, repo) for p in removed
                ]
                removed_worktrees.extend(rel_removed)
                step_result = {"removed": rel_removed}

            elif op == "record-terminal-state":
                if comp is None or not comp.is_dir():
                    comp = resolve_brief_companion_dir(
                        repo, run_doc, project_context=ctx
                    )
                final_state = str(decision["state"])
                run_doc["state"] = final_state
                run_doc["waiting_reason"] = None
                run_doc["auto_advance"] = decision.get("auto_advance")
                run_doc["finalized_at"] = _synth_state.utc_now_iso()
                # Refresh brief and all record paths/statuses from MS (covers resumed journals)
                with _artifact_meta.scan_once():
                    bpath_now = resolve_brief_path(repo, run_doc, project_context=ctx)
                    if bpath_now is not None and isinstance(run_doc.get("brief"), dict):
                        run_doc["brief"]["path"] = _portable_record_rel_path(
                            bpath_now, repo, rec_root
                        )
                    for rid_key, rmeta in list((run_doc.get("records") or {}).items()):
                        if not isinstance(rmeta, dict):
                            continue
                        with contextlib.suppress(Exception):
                            st_now = _artifact_meta.read(rid_key, project_context=ctx)
                            if st_now.status:
                                rmeta["status"] = st_now.status
                            if st_now.path:
                                rmeta["path"] = _portable_record_rel_path(
                                    rec_root / st_now.path, repo, rec_root
                                )
                    wpath_final = (
                        resolve_record_path(repo, working_doc_id6, project_context=ctx)
                        if working_doc_id6
                        else None
                    )
                final_rel = (
                    _portable_record_rel_path(wpath_final, repo, rec_root)
                    if wpath_final is not None
                    else ""
                )
                if (
                    working_doc_id6
                    and working_doc_id6 in (run_doc.get("records") or {})
                    and final_rel
                ):
                    run_doc["records"][working_doc_id6]["path"] = final_rel
                _synth_state.atomic_write_json(
                    run_dir / _synth_state.RUN_FILENAME, dict(run_doc)
                )
                if comp is not None and comp.is_dir():
                    _synth_state.mirror_companion_provenance(
                        run_dir, comp, repo_root=repo, run_doc=run_doc
                    )
                _synth_state.update_run_state_status(
                    run_dir,
                    final_state,
                    extra={
                        "auto_advance": decision.get("auto_advance"),
                        "working_doc_path": final_rel,
                        "brief_path": (
                            run_doc["brief"]["path"]
                            if isinstance(run_doc.get("brief"), Mapping)
                            else None
                        ),
                    },
                )
                _synth_state.append_event(
                    run_dir,
                    "run-finalized",
                    {
                        "state": final_state,
                        "auto_advance": decision.get("auto_advance"),
                        "working_doc_id6": working_doc_id6,
                        "working_doc_path": final_rel,
                        "blocking_conditions": blocking_conditions,
                    },
                    run_id=run_id,
                    companion_dir=comp,
                    repo_root=repo,
                )
                step_result = {"state": final_state, "working_doc_path": final_rel}

            elif op == "commit-finalized":
                if comp is None or not comp.is_dir():
                    comp = resolve_brief_companion_dir(
                        repo, run_doc, project_context=ctx
                    )
                commit_info = _run_finalize_commit(
                    repo,
                    run_doc,
                    comp,
                    run_dir=run_dir,
                    extra_paths=touched_commit_paths,
                )
                step_result = commit_info

            elif op == "write-receipt":
                if comp is None or not comp.is_dir():
                    comp = resolve_brief_companion_dir(
                        repo, run_doc, project_context=ctx
                    )
                with _artifact_meta.scan_once():
                    wpath_final = (
                        resolve_record_path(repo, working_doc_id6, project_context=ctx)
                        if working_doc_id6
                        else None
                    )
                    final_status = None
                    if working_doc_id6:
                        with contextlib.suppress(Exception):
                            final_status = _artifact_meta.read(
                                working_doc_id6, project_context=ctx
                            ).status
                final_rel = (
                    _portable_record_rel_path(wpath_final, repo, rec_root)
                    if wpath_final is not None
                    else ""
                )
                nxt_final = decision["next"]
                nxt_actions_final = list(decision["next_actions"])
                nxt_display_final = decision["next_display"]
                if kind == "research" and final_rel:
                    nxt_final = final_rel
                    nxt_display_final = f"Next  {final_rel}"
                    if final_rel not in nxt_actions_final:
                        nxt_actions_final = [final_rel, *nxt_actions_final]

                msg_parts = [f"Finalized run {run_id}: {decision['state']}."]
                if kind == "spec" and decision.get("auto_advance") is not None:
                    msg_parts.append(f"auto_advance={decision['auto_advance']}.")
                if (
                    blocking_conditions
                    and decision["state"] == "finalized-with-limitations"
                ):
                    msg_parts.append(f"Blocking: {', '.join(blocking_conditions)}.")
                msg_parts.append(nxt_display_final)

                receipt_dict = {
                    "synth_schema": _synth_state.SYNTH_SCHEMA_VERSION,
                    "run_id": run_id,
                    "set_id": set_id,
                    "kind": kind,
                    "state": decision["state"],
                    "exit_code": int(decision["exit_code"]),
                    "outcome": decision["outcome"],
                    "auto_advance": decision.get("auto_advance"),
                    "working_doc_id6": working_doc_id6,
                    "working_doc_path": final_rel,
                    "working_doc_status": final_status,
                    "brief_companion": (
                        _portable_record_rel_path(comp, repo, rec_root)
                        if comp is not None
                        else None
                    ),
                    "blocking_conditions": blocking_conditions,
                    "warnings": warnings_list,
                    "r63": r63_dict_for_receipt,
                    "r64": r64_dict_for_receipt,
                    "promoted_records": promoted_records,
                    "archived_records": archived_records,
                    "removed_worktrees": removed_worktrees,
                    "commit": commit_info,
                    "next": nxt_final,
                    "next_actions": nxt_actions_final,
                    "next_display": nxt_display_final,
                    "message": " ".join(msg_parts),
                    "finalized_at": _synth_state.utc_now_iso(),
                }
                _persist_receipt(run_dir, comp, receipt_dict, repo_root=repo)
                step_result = {"receipt_written": True}

            else:
                raise SynthFinalizeError(
                    "unknown-journal-op",
                    f"unknown journal operation {op!r} for step {step_key!r}",
                    exit_code=2,
                )

            # Record step completion atomically in <run_dir>/journal.json and dynamically resolved <C>/journal.json
            step["completed"] = True
            step["completed_at"] = _synth_state.utc_now_iso()
            step["result"] = _synth_engine._redact_payload(repo, step_result)
            if comp is None or not comp.is_dir():
                comp = resolve_brief_companion_dir(repo, run_doc, project_context=ctx)
            _persist_journal(run_dir, comp, journal, repo_root=repo)

            if progress_fn is not None:
                with contextlib.suppress(Exception):
                    progress_fn(
                        {
                            "run": run_id,
                            "stage": "finalize",
                            "doc": str(target) if target else None,
                            "participant": None,
                            "event": f"step-completed:{op}",
                        }
                    )

            if on_step_complete is not None:
                on_step_complete(step_key, copy.deepcopy(step))

        # Load persisted receipt for canonical return
        if comp is None or not comp.is_dir():
            comp = resolve_brief_companion_dir(repo, run_doc, project_context=ctx)
        final_receipt = receipt_dict or _load_existing_receipt(run_dir, comp)
        if final_receipt is None:
            raise SynthFinalizeError(
                "receipt-missing",
                f"finalize completed journal for {run_id} without writing receipt.json",
                exit_code=2,
            )
        # Optional path-scoped --commit runs after journal + receipt are finalized on disk
        # so pre-move tracked deletions, post-move records, <C>/journal.json, and <C>/receipt.json
        # are all committed cleanly in one commit with zero leftover tracked churn.
        result_receipt = copy.deepcopy(dict(final_receipt))
        if commit and commit_info is None:
            commit_info = _run_finalize_commit(
                repo,
                run_doc,
                comp,
                run_dir=run_dir,
                extra_paths=touched_commit_paths,
            )
            result_receipt["commit"] = commit_info
        return _result_from_receipt(
            repo, result_receipt, applied=True, idempotent_replay=False
        )
    finally:
        if lock is not None:
            lock.release()
