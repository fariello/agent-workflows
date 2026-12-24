"""Deterministic, idempotent documentation cleanup engine for installed aw READMEs.

IPD: 83pem-tug85 (Set doccleanup, Order 02).

Consumes the single-source scaffold README specifications from
``agent_workflows.engine.iter_scaffold_readme_specs`` and the parity classification
from ``agent_workflows.doctor.probe_installed_doc_parity`` alongside
``agent_workflows.doctor.probe_installed_doc_references`` (zero duplicated hash
tables).

Contracts:
1. Stock-outdated separation: unmodified retired stock READMEs
   (``classification == "known-stale"``) are reported in ``stock_outdated`` with
   recommended action ``aw install`` and are never overwritten here.
2. Safe mechanical edits on ``user-owned`` drifted files: outside fenced code blocks,
   rewrite unambiguous legacy inline-code path spans when the mapped live destination
   exists, and reconcile standalone retired stock boilerplate blocks against canonical
   template text decoded from ``spec.expected_bytes`` while preserving all custom
   headings, paragraphs, bullets, and repository-specific notes verbatim.
3. Ambiguous items preserved untouched: dangling links without a unique live target
   and customized sections mixing stale boilerplate with repository-specific prose
   are recorded as ``AmbiguousItem`` entries without altering their text.
4. Git-tracked diff review safety and idempotency: before writing any file,
   ``apply_doc_cleanup`` verifies every scheduled target file is tracked and clean in
   its owning git repository (supporting both ``repo_root`` and companion records
   repositories). Dirty, untracked, or non-git targets fail closed with zero writes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
import re
import subprocess
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from agent_workflows import doctor, engine


# --------------------------------------------------------------------------------------
# Typed report models (portable repo-relative / records-relative POSIX paths only)
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class StockOutdatedItem:
    """An unmodified retired stock README upgradable via ``aw install``."""

    path: str
    template_reference: str
    recommended_action: str = "aw install"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "path": self.path,
            "template_reference": self.template_reference,
            "recommended_action": self.recommended_action,
        }


@dataclass(frozen=True)
class MechanicalChange:
    """One safe mechanical edit planned or applied to a customized README."""

    path: str
    line: int
    kind: str  # "legacy-link-rewrite" | "boilerplate-reconcile"
    before: str
    after: str
    detail: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "path": self.path,
            "line": self.line,
            "kind": self.kind,
            "before": self.before,
            "after": self.after,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class AmbiguousItem:
    """A dangling link or custom-mixed section preserved untouched for human review."""

    path: str
    line: int
    kind: str  # "dangling-link" | "dangling-legacy-link" | "unmapped-legacy-link" | "custom-mixed-section"
    excerpt: str
    reason: str
    template_reference: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "path": self.path,
            "line": self.line,
            "kind": self.kind,
            "excerpt": self.excerpt,
            "reason": self.reason,
            "template_reference": self.template_reference,
        }


@dataclass
class FileCleanupPlan:
    """Cleanup plan for one customized ``user-owned`` README with detected drift."""

    path: str
    classification: str
    template_reference: str
    mechanical_changes: List[MechanicalChange] = field(default_factory=list)
    ambiguous_items: List[AmbiguousItem] = field(default_factory=list)
    updated_content: Optional[str] = None

    @property
    def will_modify(self) -> bool:
        return self.updated_content is not None and bool(self.mechanical_changes)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "path": self.path,
            "classification": self.classification,
            "template_reference": self.template_reference,
            "will_modify": self.will_modify,
            "mechanical_changes": [c.to_dict() for c in self.mechanical_changes],
            "ambiguous_items": [a.to_dict() for a in self.ambiguous_items],
        }


@dataclass
class DocCleanupReport:
    """Aggregate result returned by ``plan_doc_cleanup`` and ``apply_doc_cleanup``."""

    applied: bool
    checked_files: int
    stock_outdated: List[StockOutdatedItem] = field(default_factory=list)
    file_plans: List[FileCleanupPlan] = field(default_factory=list)
    changed_files: List[str] = field(default_factory=list)
    planned_files: List[str] = field(default_factory=list)
    mechanical_changes: List[MechanicalChange] = field(default_factory=list)
    ambiguous_items: List[AmbiguousItem] = field(default_factory=list)
    dangling_before: int = 0
    dangling_after: int = 0
    blocked_reason: Optional[str] = None
    dirty_paths: List[str] = field(default_factory=list)

    @property
    def has_drift(self) -> bool:
        return bool(
            self.stock_outdated
            or self.planned_files
            or self.ambiguous_items
            or self.dangling_before > 0
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "applied": self.applied,
            "checked_files": self.checked_files,
            "stock_outdated": [s.to_dict() for s in self.stock_outdated],
            "file_plans": [fp.to_dict() for fp in self.file_plans],
            "changed_files": list(self.changed_files),
            "planned_files": list(self.planned_files),
            "mechanical_changes": [c.to_dict() for c in self.mechanical_changes],
            "ambiguous_items": [a.to_dict() for a in self.ambiguous_items],
            "dangling_before": self.dangling_before,
            "dangling_after": self.dangling_after,
            "blocked_reason": self.blocked_reason,
            "dirty_paths": list(self.dirty_paths),
        }


# --------------------------------------------------------------------------------------
# Legacy inline-code path mapping
# --------------------------------------------------------------------------------------

# Ordered most-specific prefix first so `.aw/records/docs/prompts/` maps to
# `.aw/records/prompt-library/` before the generic `.aw/records/docs/` rule.
_LEGACY_PREFIX_MAP: Tuple[Tuple[str, str], ...] = (
    (".agents/workflows", ".aw/system/workflows"),
    (".agents/plans", ".aw/records/plans"),
    (".agents/docs/research", ".aw/records/research"),
    (".agents/docs/specs", ".aw/records/specs"),
    (".agents/docs/walkthroughs", ".aw/records/walkthroughs"),
    (".agents/docs/prompts", ".aw/records/prompt-library"),
    (".aw/records/docs/prompts", ".aw/records/prompt-library"),
    (".agents/prompts", ".aw/records/prompts"),
    (".agents/comms", ".aw/records/comms"),
    (".agents/inbox", ".aw/inbox"),
)


def _template_reference(spec: engine.ScaffoldReadmeSpec) -> str:
    """Return a portable template reference for ``spec`` including inline specs."""
    if spec.template_name:
        return spec.template_name
    if spec.rel_path.endswith("comms/README.md"):
        return "inline:comms/README.md"
    return f"inline:{spec.rel_path}"


def _map_legacy_path(token: str, layout: str) -> Optional[str]:
    """Map an unambiguous legacy path token to its canonical ``.aw/`` destination."""
    if layout != "aw":
        return None
    if token == ".agents/skills" or token.startswith(".agents/skills/"):
        return None
    if token == ".agents/README.md":
        return ".aw/records/README.md"

    for old_prefix, new_prefix in _LEGACY_PREFIX_MAP:
        if token == old_prefix:
            return new_prefix
        if token.startswith(old_prefix + "/"):
            return new_prefix + token[len(old_prefix) :]

    # Generic `.aw/records/docs/<tree>/...` -> `.aw/records/<tree>/...`
    if token.startswith(".aw/records/docs/"):
        rest = token[len(".aw/records/docs/") :]
        if rest:
            return ".aw/records/" + rest

    return None


def _target_exists(
    repo_root: Path,
    records_root: Path,
    file_path: Path,
    token: str,
) -> bool:
    """Return True when ``token`` resolves to an existing path in the repository."""
    norm = token.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    if not norm or ".." in PurePosixPath(norm).parts:
        return False
    if doctor._is_aw_records_reference(norm):
        resolved = doctor._resolve_records_token(records_root, norm)
        return resolved is not None and resolved.exists()
    return (repo_root / norm).exists() or (file_path.parent / norm).exists()


def _mapped_destination_exists(
    repo_root: Path,
    records_root: Path,
    mapped: str,
) -> bool:
    """Return True when a mapped ``.aw/`` destination exists on disk."""
    norm = mapped.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    if not norm or ".." in PurePosixPath(norm).parts:
        return False
    if doctor._is_aw_records_reference(norm):
        resolved = doctor._resolve_records_token(records_root, norm)
        return resolved is not None and resolved.exists()
    return (repo_root / norm).exists()


# --------------------------------------------------------------------------------------
# CommonMark-aligned inline code span scanner with exact character offsets
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class _CodeSpan:
    """An inline code span with exact byte/char offsets in the source text."""

    start: int  # start of inner content (after opening backtick run)
    end: int  # end of inner content (before closing backtick run)
    line: int  # 1-indexed line number where the span starts
    token: str  # CommonMark-normalized token text
    padded: bool  # True if single-space padding was stripped on both sides


def _line_offsets(content: str) -> List[int]:
    """Return the character start offset of each 0-indexed line in ``content``."""
    offsets: List[int] = [0]
    idx = 0
    while True:
        nl = content.find("\n", idx)
        if nl == -1:
            break
        offsets.append(nl + 1)
        idx = nl + 1
    return offsets


def _offset_to_line(offsets: Sequence[int], pos: int) -> int:
    """Return the 1-indexed line number containing character offset ``pos``."""
    lo = 0
    hi = len(offsets) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if offsets[mid] <= pos:
            lo = mid + 1
        else:
            hi = mid - 1
    return max(1, hi + 1)


def _iter_inline_code_spans_with_offsets(content: str) -> List[_CodeSpan]:
    """Extract CommonMark 0.31.2 inline code spans outside fenced code blocks with offsets."""
    lines = content.splitlines(keepends=True)
    offsets = _line_offsets(content)
    paragraphs: List[Tuple[int, str]] = []
    para_start: Optional[int] = None
    para_chunks: List[str] = []
    fence_char = ""
    fence_len = 0
    cursor = 0

    def _flush_para() -> None:
        nonlocal para_start
        if para_chunks and para_start is not None:
            paragraphs.append((para_start, "".join(para_chunks)))
        para_chunks.clear()
        para_start = None

    for raw_line in lines:
        line_no_nl = raw_line.rstrip("\r\n")
        if "`" in line_no_nl or "~" in line_no_nl:
            fence_char, fence_len, is_delim = doctor._fence_step(
                line_no_nl, fence_char, fence_len
            )
            if is_delim:
                _flush_para()
                cursor += len(raw_line)
                continue
        if fence_char:
            cursor += len(raw_line)
            continue
        if line_no_nl.strip() == "":
            _flush_para()
            cursor += len(raw_line)
            continue
        if para_start is None:
            para_start = cursor
        para_chunks.append(raw_line)
        cursor += len(raw_line)
    _flush_para()

    spans: List[_CodeSpan] = []
    for base_offset, para in paragraphs:
        i = 0
        n = len(para)
        unmatched_lengths: Set[int] = set()
        while i < n:
            ch = para[i]
            if ch == "\\" and i + 1 < n and para[i + 1] in ("\\", "`"):
                i += 2
                continue
            if ch != "`":
                i += 1
                continue

            j = i + 1
            while j < n and para[j] == "`":
                j += 1
            run_len = j - i
            if run_len in unmatched_lengths:
                i = j
                continue

            k = j
            close_start = -1
            close_end = -1
            while k < n:
                idx = para.find("`", k)
                if idx == -1:
                    break
                m = idx + 1
                while m < n and para[m] == "`":
                    m += 1
                if m - idx == run_len:
                    close_start = idx
                    close_end = m
                    break
                k = m

            if close_start == -1:
                unmatched_lengths.add(run_len)
                i = j
                continue

            raw = para[j:close_start]
            norm = raw.replace("\r\n", " ").replace("\n", " ").replace("\r", " ")
            padded = (
                len(norm) >= 2
                and norm[0] == " "
                and norm[-1] == " "
                and norm.strip(" ") != ""
            )
            token = norm[1:-1] if padded else norm
            abs_start = base_offset + j
            abs_end = base_offset + close_start
            spans.append(
                _CodeSpan(
                    start=abs_start,
                    end=abs_end,
                    line=_offset_to_line(offsets, base_offset + i),
                    token=token,
                    padded=padded,
                )
            )
            i = close_end

    return spans


def _rewrite_legacy_inline_links(
    content: str,
    rel_path: str,
    repo_root: Path,
    records_root: Path,
    layout: str,
) -> Tuple[str, List[MechanicalChange]]:
    """Pass 1: rewrite unambiguous legacy inline-code path spans whose live targets exist."""
    if layout != "aw":
        return content, []

    spans = _iter_inline_code_spans_with_offsets(content)
    replacements: List[Tuple[int, int, str, MechanicalChange]] = []
    for sp in spans:
        if not doctor._is_path_candidate(sp.token):
            continue
        mapped = _map_legacy_path(sp.token, layout)
        if mapped is None or mapped == sp.token:
            continue
        if not _mapped_destination_exists(repo_root, records_root, mapped):
            continue
        new_inner = f" {mapped} " if sp.padded else mapped
        replacements.append(
            (
                sp.start,
                sp.end,
                new_inner,
                MechanicalChange(
                    path=rel_path,
                    line=sp.line,
                    kind="legacy-link-rewrite",
                    before=sp.token,
                    after=mapped,
                    detail=f"Rewrite legacy path `{sp.token}` to `{mapped}`",
                ),
            )
        )

    if not replacements:
        return content, []

    updated = content
    for start, end, new_inner, _change in reversed(replacements):
        updated = updated[:start] + new_inner + updated[end:]
    changes = [change for _s, _e, _ni, change in replacements]
    return updated, changes


# --------------------------------------------------------------------------------------
# Boilerplate classification and reconciliation (Pass 2)
# --------------------------------------------------------------------------------------

# Conservative positive-allowlist patterns for standalone retired stock boilerplate.
# Any prose not strictly matching these stock shapes is treated as custom-mixed and
# preserved untouched as an AmbiguousItem.
_STOCK_INDEX_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(
        r"^(?:[-*]\s+)?(?:generated|auto-?generated)\s+(?:index|status)(?:\s+files?)?\s+"
        r"(?:live|lives|are|is)\b.*\b(?:INDEX\.md|INDEX\.json|STATUS\.md)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?:[-*]\s+)?`?(?:INDEX\.md|INDEX\.json|STATUS\.md)`?\s*(?::|-|\bis\b|\bare\b|"
        r"\blists?\b|\btracks?\b|\bsummarizes?\b).*\b(?:generated|auto-?generated|index|"
        r"status|summary|overview|maintained|updated|plans?|specs?|research|prompts?|artifacts?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?:[-*]\s+)?(?:see|consult|check)\s+`?(?:INDEX\.md|INDEX\.json|STATUS\.md)`?"
        r"(?:\s+(?:and|or)\s+`?(?:INDEX\.md|INDEX\.json|STATUS\.md)`?)*\s+for\s+"
        r"(?:the\s+|an?\s+)?(?:generated\s+|current\s+|full\s+)?(?:index|status|list|summary|overview)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?:[-*]\s+)?(?:run|use)\s+`?[^`]+`?\s+to\s+(?:regenerate|rebuild|update|refresh|generate)\s+"
        r"(?:the\s+)?`?(?:INDEX\.md|INDEX\.json|STATUS\.md)`?",
        re.IGNORECASE,
    ),
)

_STOCK_NAMING_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(
        r"^(?:[-*]\s+)?(?:named|name(?:\s+new)?\s+(?:plans?|specs?|prompts?|research(?:\s+files?)?|"
        r"walkthroughs?|files?|artifacts?|documents?)|(?:plan|spec|prompt|research|walkthrough|"
        r"artifact)?\s*filenames?(?:\s+convention)?(?:\s*:|\s+are\s+named|\s+follow(?:\s+the)?)|"
        r"naming(?:\s+convention)?\s*:|files?\s+(?:are\s+named|follow(?:\s+the)?))\s+.*YYYYMMDD-HHMM-NN-",
        re.IGNORECASE,
    ),
)

_STOCK_RECORDS_DOCS_HEADING_RE = re.compile(
    r"^#{1,3}\s+`?\.aw/records/docs(?:/[^\s`]*)?`?\s*$"
)
_STOCK_RECORDS_DOCS_PATTERNS: Tuple[re.Pattern[str], ...] = (
    _STOCK_RECORDS_DOCS_HEADING_RE,
    re.compile(
        r"^[-*]\s+`?\.aw/records/docs/?`?\s*(?::|-)\s*.*(?:research|specs?|walkthroughs?|"
        r"prompts?|docs?|documentation|reference|historical|durable)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?:[-*]\s+)?(?:durable\s+)?(?:docs|documents|research|specs|walkthroughs|prompts|"
        r"reference\s+docs)(?:\s*(?:,|and)\s*\w+)*\s+(?:live|lives|are\s+stored|are\s+kept)\s+"
        r"(?:in|under)\s+`?\.aw/records/docs/?`?\.?$",
        re.IGNORECASE,
    ),
)

_STOCK_WORKFLOW_HISTORY_HEADING_RE = re.compile(r"^##\s+Workflow history\s*$")
_STOCK_WORKFLOW_HISTORY_BODY_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"<(?:date|workflow|agent|outcome|summary|status)>", re.IGNORECASE),
    re.compile(r"YYYY-MM-DD", re.IGNORECASE),
    re.compile(
        r"^(?:[-*]\s+)?(?:each|every|plan-mutating|prompt-mutating)?\s*"
        r"(?:plan|prompt|ipd|workflow|record)s?\b.*(?:appends?|keeps?|records?|maintains?)\b.*"
        r"(?:workflow history|history)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?:[-*]\s+)?(?:appended|recorded|populated)\s+(?:automatically\s+)?by\s+workflows?\b",
        re.IGNORECASE,
    ),
)
_STOCK_WORKFLOW_HISTORY_SENTENCE_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(
        r"^(?:[-*]\s+)?(?:each|every)\s+(?:plan|prompt|ipd|record)\s+(?:also\s+)?"
        r"(?:keeps|carries|has|maintains|includes)\s+an?\s+(?:appended\s+)?"
        r"`?## Workflow history`?\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?:[-*]\s+)?(?:workflows?|agents?)\s+append\s+.*`?## Workflow history`?\b",
        re.IGNORECASE,
    ),
)

_CANONICAL_NAMING_TOKENS: Tuple[str, ...] = (
    "YYYYMMDD-<setid>-NN-<id6>-<slug>",
    "YYYYMMDD-<id6>-01-<id6>-<slug>",
    "YYYYMMDD-<set-id>-<NN>-<id6>-<slug>",
)


def _collect_expected_lines_and_sentences(
    expected_text: str,
) -> Tuple[Set[str], Set[str]]:
    """Collect stripped lines and normalized sentences from ``expected_text`` (matching doctor.py)."""
    expected_lines: Set[str] = {
        line.strip() for line in expected_text.splitlines() if line.strip()
    }
    expected_sentences: Set[str] = set()
    exp_para: List[str] = []

    def _flush() -> None:
        if not exp_para:
            return
        for s in doctor._SENTENCE_SPLIT_RE.split(" ".join(exp_para)):
            norm = " ".join(s.split())
            if norm:
                expected_sentences.add(norm)
        exp_para.clear()

    exp_fc = ""
    exp_fl = 0
    for raw in expected_text.splitlines():
        if "`" in raw or "~" in raw:
            exp_fc, exp_fl, is_delim = doctor._fence_step(raw, exp_fc, exp_fl)
            if is_delim:
                _flush()
                continue
        if exp_fc:
            continue
        st = raw.strip()
        if not st:
            _flush()
            continue
        if st.startswith("#"):
            _flush()
            expected_sentences.add(" ".join(st.split()))
            continue
        if st.startswith(("- ", "* ")):
            _flush()
            exp_para.append(st)
            continue
        exp_para.append(st)
    _flush()
    return expected_lines, expected_sentences


def _sentence_boilerplate_signals(
    seg: str,
    expected_lines: Set[str],
    expected_sentences: Set[str],
) -> List[str]:
    """Return boilerplate signal codes for one sentence, mirroring doctor._extract_boilerplate_signals."""
    seg = seg.strip()
    if not seg:
        return []
    if seg in expected_lines or " ".join(seg.split()) in expected_sentences:
        return []
    lower = seg.lower()
    signals: List[str] = []

    if not any(neg in lower for neg in doctor._INDEX_NEGATION_PHRASES):
        for match in doctor._INDEX_BOILERPLATE_RE.finditer(seg):
            sig = f"generated-index:{match.group(1)}"
            if sig not in signals:
                signals.append(sig)

    if ".aw/records/docs/" in seg:
        signals.append("retired-prefix:.aw/records/docs/")

    if (
        "YYYYMMDD-HHMM-NN-" in seg
        and "YYYYMMDD-<setid>-NN-<id6>-<slug>" not in seg
        and not any(exc in lower for exc in doctor._LEGACY_NAMING_EXCEPTION_PHRASES)
    ):
        signals.append("legacy-naming:YYYYMMDD-HHMM-NN-")

    if "## Workflow history" in seg and not any(
        neg in lower for neg in doctor._WORKFLOW_HISTORY_NEGATION_PHRASES
    ):
        signals.append("retired-section:## Workflow history")

    return signals


def _is_standalone_stock_sentence(seg: str, signals: Sequence[str]) -> bool:
    """Return True only when ``seg`` strictly matches a known retired stock boilerplate shape."""
    if not signals or len(seg) > 220:
        return False
    # Reject sentences joining multiple clauses via semicolon that may carry custom rules.
    if ";" in seg and not seg.startswith(("- ", "* ")):
        return False

    for sig in signals:
        if sig.startswith("generated-index:"):
            if not any(p.search(seg) for p in _STOCK_INDEX_PATTERNS):
                return False
        elif sig == "legacy-naming:YYYYMMDD-HHMM-NN-":
            if not any(p.search(seg) for p in _STOCK_NAMING_PATTERNS):
                return False
        elif sig == "retired-prefix:.aw/records/docs/":
            if not (
                any(p.search(seg) for p in _STOCK_RECORDS_DOCS_PATTERNS)
                or any(p.search(seg) for p in _STOCK_INDEX_PATTERNS)
            ):
                return False
        elif sig == "retired-section:## Workflow history":
            if not any(
                p.search(seg) for p in _STOCK_WORKFLOW_HISTORY_SENTENCE_PATTERNS
            ):
                return False
        else:
            return False
    return True


def _extract_canonical_naming_block(expected_text: str) -> Optional[str]:
    """Extract the canonical naming paragraph from ``expected_text`` when present."""
    paragraphs: List[str] = []
    buf: List[str] = []
    fc = ""
    fl = 0

    def _flush() -> None:
        if buf:
            paragraphs.append("\n".join(buf))
            buf.clear()

    for raw in expected_text.splitlines():
        if "`" in raw or "~" in raw:
            fc, fl, is_delim = doctor._fence_step(raw, fc, fl)
            if is_delim:
                _flush()
                continue
        if fc:
            continue
        st = raw.strip()
        if not st:
            _flush()
            continue
        if st.startswith("#"):
            _flush()
            continue
        buf.append(raw)
    _flush()

    for para in paragraphs:
        if any(tok in para for tok in _CANONICAL_NAMING_TOKENS):
            return para.strip()
    return None


def _extract_canonical_h1(expected_text: str) -> Optional[str]:
    """Return the canonical H1 heading line from ``expected_text`` if present."""
    for raw in expected_text.splitlines():
        st = raw.strip()
        if st.startswith("# "):
            return st
    return None


def _document_has_canonical_naming(content: str) -> bool:
    """Return True if ``content`` already mentions a current uniform naming grammar."""
    return any(tok in content for tok in _CANONICAL_NAMING_TOKENS)


def _is_stock_workflow_history_body(body_lines: Sequence[str]) -> bool:
    """Return True if all non-blank lines under ``## Workflow history`` are stock boilerplate."""
    non_blank = [ln.strip() for ln in body_lines if ln.strip()]
    if not non_blank:
        return True
    for line in non_blank:
        if not any(p.search(line) for p in _STOCK_WORKFLOW_HISTORY_BODY_PATTERNS):
            return False
    return True


@dataclass
class _Block:
    """One top-level structural block outside fenced code blocks."""

    kind: str  # "fence" | "blank" | "heading" | "paragraph" | "bullet" | "workflow_history_section"
    start_line: int  # 1-indexed
    lines: List[str]


def _parse_blocks(content: str) -> List[_Block]:
    """Split markdown text into structural blocks while preserving exact lines and fences."""
    raw_lines = content.splitlines()
    blocks: List[_Block] = []
    n = len(raw_lines)
    i = 0
    fence_char = ""
    fence_len = 0

    while i < n:
        line = raw_lines[i]
        if "`" in line or "~" in line:
            new_fc, new_fl, is_delim = doctor._fence_step(line, fence_char, fence_len)
            if is_delim and not fence_char:
                start = i
                fence_char, fence_len = new_fc, new_fl
                fence_lines = [line]
                i += 1
                while i < n and fence_char:
                    cur = raw_lines[i]
                    fence_lines.append(cur)
                    if "`" in cur or "~" in cur:
                        fence_char, fence_len, _d = doctor._fence_step(
                            cur, fence_char, fence_len
                        )
                    i += 1
                blocks.append(_Block("fence", start + 1, fence_lines))
                continue

        stripped = line.strip()
        if not stripped:
            start = i
            blanks: List[str] = []
            while i < n and not raw_lines[i].strip():
                blanks.append(raw_lines[i])
                i += 1
            blocks.append(_Block("blank", start + 1, blanks))
            continue

        if _STOCK_WORKFLOW_HISTORY_HEADING_RE.match(stripped):
            start = i
            sec_lines = [line]
            i += 1
            sec_fc = ""
            sec_fl = 0
            while i < n:
                cur = raw_lines[i]
                if "`" in cur or "~" in cur:
                    sec_fc, sec_fl, _d = doctor._fence_step(cur, sec_fc, sec_fl)
                if not sec_fc and re.match(r"^#{1,2}\s+", cur.strip()):
                    break
                sec_lines.append(cur)
                i += 1
            # Keep trailing blank lines outside the section block so spacing stays clean.
            trailing_blanks: List[str] = []
            while len(sec_lines) > 1 and not sec_lines[-1].strip():
                trailing_blanks.append(sec_lines.pop())
            blocks.append(_Block("workflow_history_section", start + 1, sec_lines))
            if trailing_blanks:
                blocks.append(
                    _Block(
                        "blank",
                        start + 1 + len(sec_lines),
                        list(reversed(trailing_blanks)),
                    )
                )
            continue

        if stripped.startswith("#"):
            blocks.append(_Block("heading", i + 1, [line]))
            i += 1
            continue

        if stripped.startswith(("- ", "* ")):
            start = i
            bullet_lines = [line]
            i += 1
            while i < n:
                nxt = raw_lines[i]
                nxt_st = nxt.strip()
                if (
                    not nxt_st
                    or nxt_st.startswith("#")
                    or nxt_st.startswith(("- ", "* "))
                ):
                    break
                if "`" in nxt or "~" in nxt:
                    _fc, _fl, is_delim = doctor._fence_step(nxt, "", 0)
                    if is_delim:
                        break
                if nxt[0] in (" ", "\t"):
                    bullet_lines.append(nxt)
                    i += 1
                else:
                    break
            blocks.append(_Block("bullet", start + 1, bullet_lines))
            continue

        start = i
        para_lines = [line]
        i += 1
        while i < n:
            nxt = raw_lines[i]
            nxt_st = nxt.strip()
            if not nxt_st or nxt_st.startswith("#") or nxt_st.startswith(("- ", "* ")):
                break
            if "`" in nxt or "~" in nxt:
                _fc, _fl, is_delim = doctor._fence_step(nxt, "", 0)
                if is_delim:
                    break
            para_lines.append(nxt)
            i += 1
        blocks.append(_Block("paragraph", start + 1, para_lines))

    return blocks


def _reconcile_boilerplate(
    content: str,
    expected_text: str,
    rel_path: str,
    template_ref: str,
) -> Tuple[str, List[MechanicalChange], List[AmbiguousItem], Set[int]]:
    """Pass 2: reconcile standalone retired stock boilerplate and flag custom-mixed blocks."""
    expected_lines, expected_sentences = _collect_expected_lines_and_sentences(
        expected_text
    )
    canonical_naming = _extract_canonical_naming_block(expected_text)
    canonical_h1 = _extract_canonical_h1(expected_text)
    has_canonical_naming = _document_has_canonical_naming(content)
    naming_inserted = False

    blocks = _parse_blocks(content)
    out_blocks: List[List[str]] = []
    changes: List[MechanicalChange] = []
    ambiguous: List[AmbiguousItem] = []
    replaced_lines: Set[int] = set()
    removed_any = False

    for blk in blocks:
        if blk.kind in ("fence", "blank"):
            out_blocks.append(blk.lines)
            continue

        if blk.kind == "workflow_history_section":
            heading = blk.lines[0].strip()
            if heading in expected_lines:
                out_blocks.append(blk.lines)
                continue
            body_lines = blk.lines[1:]
            if _is_stock_workflow_history_body(body_lines):
                removed_any = True
                for offset in range(len(blk.lines)):
                    replaced_lines.add(blk.start_line + offset)
                changes.append(
                    MechanicalChange(
                        path=rel_path,
                        line=blk.start_line,
                        kind="boilerplate-reconcile",
                        before="\n".join(blk.lines).strip(),
                        after="",
                        detail="Remove standalone retired `## Workflow history` boilerplate section",
                    )
                )
            else:
                out_blocks.append(blk.lines)
                ambiguous.append(
                    AmbiguousItem(
                        path=rel_path,
                        line=blk.start_line,
                        kind="custom-mixed-section",
                        excerpt=" ".join(ln.strip() for ln in blk.lines if ln.strip())[
                            :200
                        ],
                        reason=(
                            "Section `## Workflow history` mixes a retired stock heading "
                            "with repository-specific notes; review manually before editing."
                        ),
                        template_reference=template_ref,
                    )
                )
            continue

        if blk.kind == "heading":
            st = blk.lines[0].strip()
            sigs = _sentence_boilerplate_signals(st, expected_lines, expected_sentences)
            if not sigs:
                out_blocks.append(blk.lines)
                continue
            if (
                sigs == ["retired-prefix:.aw/records/docs/"]
                and _STOCK_RECORDS_DOCS_HEADING_RE.match(st)
                and canonical_h1 is not None
            ):
                replaced_lines.add(blk.start_line)
                out_blocks.append([canonical_h1])
                changes.append(
                    MechanicalChange(
                        path=rel_path,
                        line=blk.start_line,
                        kind="boilerplate-reconcile",
                        before=st,
                        after=canonical_h1,
                        detail=f"Reconcile retired heading `{st}` to `{canonical_h1}`",
                    )
                )
            else:
                out_blocks.append(blk.lines)
                ambiguous.append(
                    AmbiguousItem(
                        path=rel_path,
                        line=blk.start_line,
                        kind="custom-mixed-section",
                        excerpt=st[:200],
                        reason=(
                            f"Heading carries legacy boilerplate signal ({', '.join(sigs)}) "
                            "and could not be reconciled mechanically."
                        ),
                        template_reference=template_ref,
                    )
                )
            continue

        # Paragraph or bullet block: evaluate sentences matching doctor._extract_boilerplate_signals
        if all(ln.strip() in expected_lines for ln in blk.lines):
            out_blocks.append(blk.lines)
            continue

        joined = " ".join(ln.strip() for ln in blk.lines)
        sentences = [
            s.strip() for s in doctor._SENTENCE_SPLIT_RE.split(joined) if s.strip()
        ]
        sent_signals: List[Tuple[str, List[str]]] = [
            (s, _sentence_boilerplate_signals(s, expected_lines, expected_sentences))
            for s in sentences
        ]
        all_sigs = [sig for _s, sigs in sent_signals for sig in sigs]
        if not all_sigs:
            out_blocks.append(blk.lines)
            continue

        # Check whether every non-expected sentence in this block is standalone stock boilerplate.
        non_expected_sentences = [
            (s, sigs)
            for s, sigs in sent_signals
            if s not in expected_lines and " ".join(s.split()) not in expected_sentences
        ]
        all_standalone = bool(non_expected_sentences) and all(
            bool(sigs) and _is_standalone_stock_sentence(s, sigs)
            for s, sigs in non_expected_sentences
        )

        if not all_standalone:
            out_blocks.append(blk.lines)
            unique_sigs = sorted(set(all_sigs))
            ambiguous.append(
                AmbiguousItem(
                    path=rel_path,
                    line=blk.start_line,
                    kind="custom-mixed-section",
                    excerpt=joined[:200],
                    reason=(
                        "Customized paragraph mixes repository-specific prose with retired "
                        f"boilerplate ({', '.join(unique_sigs)}); preserved untouched for review."
                    ),
                    template_reference=template_ref,
                )
            )
            continue

        # All sentences in this block are standalone retired stock boilerplate.
        has_legacy_naming = any(
            "legacy-naming:YYYYMMDD-HHMM-NN-" in sigs
            for _s, sigs in non_expected_sentences
        )
        before_text = "\n".join(blk.lines).strip()
        for offset in range(len(blk.lines)):
            replaced_lines.add(blk.start_line + offset)

        if (
            has_legacy_naming
            and canonical_naming is not None
            and not has_canonical_naming
            and not naming_inserted
        ):
            naming_inserted = True
            out_blocks.append(canonical_naming.splitlines())
            changes.append(
                MechanicalChange(
                    path=rel_path,
                    line=blk.start_line,
                    kind="boilerplate-reconcile",
                    before=before_text,
                    after=canonical_naming,
                    detail=(
                        "Reconcile standalone legacy naming/boilerplate block against "
                        f"current template ({template_ref})"
                    ),
                )
            )
        else:
            removed_any = True
            changes.append(
                MechanicalChange(
                    path=rel_path,
                    line=blk.start_line,
                    kind="boilerplate-reconcile",
                    before=before_text,
                    after="",
                    detail=(
                        "Remove standalone retired stock boilerplate "
                        f"({', '.join(sorted(set(all_sigs)))})"
                    ),
                )
            )

    if not changes:
        return content, [], ambiguous, set()

    # Reassemble blocks, collapsing duplicate blank-line runs created by removals.
    assembled_lines: List[str] = []
    for block_lines in out_blocks:
        if not block_lines:
            continue
        is_blank_block = all(not ln.strip() for ln in block_lines)
        if is_blank_block:
            if not assembled_lines:
                continue
            if removed_any and not assembled_lines[-1].strip():
                continue
            assembled_lines.append("")
        else:
            assembled_lines.extend(block_lines)

    while assembled_lines and not assembled_lines[-1].strip():
        assembled_lines.pop()

    trailing_nl = "\n" if content.endswith("\n") or assembled_lines else ""
    new_content = "\n".join(assembled_lines) + trailing_nl
    return new_content, changes, ambiguous, replaced_lines


# --------------------------------------------------------------------------------------
# Remaining dangling / unmapped link detection (Pass 3)
# --------------------------------------------------------------------------------------


def _collect_ambiguous_links(
    content: str,
    rel_path: str,
    template_ref: str,
    repo_root: Path,
    records_root: Path,
    file_path: Path,
    layout: str,
    existing_ambiguous: Sequence[AmbiguousItem],
) -> List[AmbiguousItem]:
    """Pass 3: report dangling or unmapped legacy inline-code links without altering text."""
    lines = content.splitlines()
    mixed_lines: Set[int] = {
        a.line for a in existing_ambiguous if a.kind == "custom-mixed-section"
    }
    seen_tokens: Set[Tuple[int, str]] = set()
    items: List[AmbiguousItem] = []

    for sp in _iter_inline_code_spans_with_offsets(content):
        tok = sp.token
        if (sp.line, tok) in seen_tokens:
            continue
        seen_tokens.add((sp.line, tok))
        if not doctor._is_path_candidate(tok):
            continue
        if (
            tok in doctor._DANGLING_REF_ALLOWLIST
            or Path(tok).name in doctor._DANGLING_REF_ALLOWLIST
        ):
            continue

        line_excerpt = (
            lines[sp.line - 1].strip()[:200] if 1 <= sp.line <= len(lines) else tok
        )

        # Avoid duplicate noise when INDEX.md/INDEX.json/STATUS.md is already flagged
        # as a custom-mixed-section on the same line.
        if sp.line in mixed_lines and tok in ("INDEX.md", "INDEX.json", "STATUS.md"):
            continue

        is_legacy_agents = (
            layout == "aw"
            and tok.startswith(".agents/")
            and tok != ".agents/skills"
            and not tok.startswith(".agents/skills/")
        )
        mapped = _map_legacy_path(tok, layout)
        exists = _target_exists(repo_root, records_root, file_path, tok)

        if is_legacy_agents:
            if mapped is not None:
                items.append(
                    AmbiguousItem(
                        path=rel_path,
                        line=sp.line,
                        kind="dangling-legacy-link",
                        excerpt=line_excerpt,
                        reason=(
                            f"Legacy path `{tok}` maps to `{mapped}`, which does not "
                            "exist in this repository."
                        ),
                        template_reference=template_ref,
                    )
                )
            else:
                items.append(
                    AmbiguousItem(
                        path=rel_path,
                        line=sp.line,
                        kind="unmapped-legacy-link",
                        excerpt=line_excerpt,
                        reason=(
                            f"Legacy path `{tok}` has no unique live target under `.aw/`."
                        ),
                        template_reference=template_ref,
                    )
                )
            continue

        if not exists:
            if layout == "legacy":
                leg = doctor._map_aw_to_legacy(tok)
                if leg and _target_exists(repo_root, records_root, file_path, leg):
                    continue
            items.append(
                AmbiguousItem(
                    path=rel_path,
                    line=sp.line,
                    kind="dangling-link",
                    excerpt=line_excerpt,
                    reason=f"Referenced path `{tok}` does not exist in this repository.",
                    template_reference=template_ref,
                )
            )

    return items


# --------------------------------------------------------------------------------------
# Owning git repository cleanliness guard (Contract (d))
# --------------------------------------------------------------------------------------


def _find_owning_git_root(
    file_path: Path,
    repo_root: Path,
    records_root: Path,
) -> Optional[Path]:
    """Resolve the owning git repository root for ``file_path`` via ``engine.git_available``.

    Supports both ``repo_root`` and companion git repositories backing ``records_root``.
    Never climbs outside ``repo_root`` when ``file_path`` resides inside ``repo_root``.
    """
    resolved_file = file_path.resolve()
    resolved_repo = repo_root.resolve()
    resolved_records = records_root.resolve()

    # Case 1: file resides inside repo_root.
    try:
        resolved_file.relative_to(resolved_repo)
        in_repo = True
    except ValueError:
        in_repo = False

    if in_repo:
        cur = resolved_file.parent
        while True:
            if (cur / ".git").exists() and engine.git_available(cur):
                return cur
            if cur == resolved_repo or cur.parent == cur:
                break
            cur = cur.parent
        return None

    # Case 2: file resides inside a companion records root outside repo_root.
    cur = resolved_file.parent
    while True:
        if (cur / ".git").exists() and engine.git_available(cur):
            return cur
        if cur == resolved_records or cur.parent == cur:
            break
        cur = cur.parent
    # Also check ancestors of resolved_records in case records_root is a subdir of a companion repo.
    parent = resolved_records.parent
    while parent != parent.parent:
        if (parent / ".git").exists() and engine.git_available(parent):
            return parent
        parent = parent.parent
    return None


def _check_targets_git_clean(
    targets: Sequence[Tuple[str, Path]],
    repo_root: Path,
    records_root: Path,
) -> Tuple[Optional[str], List[str]]:
    """Verify every scheduled target file is tracked and clean in its owning git repo.

    Returns ``(blocked_reason, dirty_paths)`` using portable repo/records-relative paths.
    """
    if not targets:
        return None, []

    grouped: Dict[Path, List[Tuple[str, str]]] = {}
    non_git_paths: List[str] = []

    for portable_rel, abs_path in targets:
        git_root = _find_owning_git_root(abs_path, repo_root, records_root)
        if git_root is None:
            non_git_paths.append(portable_rel)
            continue
        try:
            git_rel = abs_path.resolve().relative_to(git_root.resolve()).as_posix()
        except ValueError:
            non_git_paths.append(portable_rel)
            continue
        grouped.setdefault(git_root, []).append((portable_rel, git_rel))

    dirty_paths: List[str] = list(non_git_paths)
    untracked_paths: List[str] = []
    modified_paths: List[str] = []

    for git_root, items in grouped.items():
        git_rels = [git_rel for _portable, git_rel in items]
        portable_by_git_rel = {git_rel: portable for portable, git_rel in items}

        try:
            status_proc = subprocess.run(
                [
                    "git",
                    "--no-optional-locks",
                    "-C",
                    str(git_root),
                    "status",
                    "--porcelain",
                    "--",
                    *git_rels,
                ],
                capture_output=True,
                text=True,
                check=False,
            )
        except OSError:
            dirty_paths.extend(portable for portable, _gr in items)
            continue

        if status_proc.returncode != 0:
            dirty_paths.extend(portable for portable, _gr in items)
            continue

        for raw_line in status_proc.stdout.splitlines():
            if len(raw_line) < 4:
                continue
            code = raw_line[:2]
            raw_path = raw_line[3:].strip()
            if " -> " in raw_path:
                raw_path = raw_path.split(" -> ", 1)[1].strip()
            if raw_path.startswith('"') and raw_path.endswith('"'):
                raw_path = raw_path[1:-1]
            portable = portable_by_git_rel.get(raw_path, raw_path)
            if code == "??":
                untracked_paths.append(portable)
            else:
                modified_paths.append(portable)
            dirty_paths.append(portable)

        # Also confirm each scheduled target is tracked in the git index (catches gitignored files).
        try:
            ls_proc = subprocess.run(
                [
                    "git",
                    "--no-optional-locks",
                    "-C",
                    str(git_root),
                    "ls-files",
                    "--",
                    *git_rels,
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            if ls_proc.returncode != 0:
                dirty_paths.extend(portable for portable, _gr in items)
            else:
                tracked = {
                    ln.strip() for ln in ls_proc.stdout.splitlines() if ln.strip()
                }
                for portable, git_rel in items:
                    if git_rel not in tracked:
                        if portable not in untracked_paths:
                            untracked_paths.append(portable)
                        dirty_paths.append(portable)
        except OSError:
            dirty_paths.extend(portable for portable, _gr in items)

    unique_dirty = sorted(set(dirty_paths))
    if not unique_dirty:
        return None, []

    reasons: List[str] = []
    if non_git_paths:
        reasons.append("outside a git work tree")
    if untracked_paths:
        reasons.append("untracked in git")
    if modified_paths:
        reasons.append("uncommitted local modifications")
    if not reasons:
        reasons.append("git status check failed")

    reason_text = (
        "Refusing to modify documentation targets because scheduled files have "
        f"{', '.join(reasons)}: {', '.join(unique_dirty)}. "
        "Track and commit or stash changes before re-running."
    )
    return reason_text, unique_dirty


# --------------------------------------------------------------------------------------
# Public entry points: plan_doc_cleanup (read-only) and apply_doc_cleanup (guarded)
# --------------------------------------------------------------------------------------


def _plan_internal(
    repo_root: Path,
    *,
    source_root: Optional[Path] = None,
) -> Tuple[DocCleanupReport, Dict[str, Path], Path]:
    """Build a read-only cleanup plan and return ``(report, path_map, records_root)``."""
    layout = engine.resolve_target_layout(repo_root)
    records_root = doctor._resolve_records_root_for_docs(repo_root)

    try:
        specs = engine.iter_scaffold_readme_specs(
            repo_root, source_root=source_root, target_layout=layout
        )
    except (SystemExit, OSError):
        specs = []
    specs_by_path = {s.rel_path: s for s in specs}

    parity_entries, _parity_drifts = doctor.probe_installed_doc_parity(
        repo_root, source_root=source_root
    )
    dangling_before = len(doctor.probe_installed_doc_references(repo_root))

    stock_outdated: List[StockOutdatedItem] = []
    file_plans: List[FileCleanupPlan] = []
    path_map: Dict[str, Path] = {}

    for entry in parity_entries:
        spec = specs_by_path.get(entry.path)
        if spec is None:
            continue
        template_ref = _template_reference(spec)

        if entry.classification == "current":
            continue

        if entry.classification == "known-stale":
            stock_outdated.append(
                StockOutdatedItem(
                    path=entry.path,
                    template_reference=template_ref,
                    recommended_action="aw install",
                )
            )
            continue

        # classification == "user-owned"
        if entry.recommended_action == "none":
            continue

        file_path = doctor._resolve_scaffold_readme_path(
            repo_root, records_root, spec.rel_path
        )
        if not file_path.is_file():
            continue
        try:
            raw_content = file_path.read_text(encoding="utf-8")
        except OSError:
            continue

        norm_content = raw_content.replace("\r\n", "\n")
        expected_text = spec.expected_bytes.decode("utf-8", errors="replace").replace(
            "\r\n", "\n"
        )

        # Pass 1: rewrite unambiguous legacy inline-code links with live targets.
        after_links, link_changes = _rewrite_legacy_inline_links(
            norm_content,
            entry.path,
            repo_root,
            records_root,
            layout,
        )

        # Pass 2: reconcile standalone retired stock boilerplate and flag custom-mixed blocks.
        after_boilerplate, bp_changes, bp_ambiguous, replaced_lines = (
            _reconcile_boilerplate(
                after_links,
                expected_text,
                entry.path,
                template_ref,
            )
        )

        # Deduplicate Pass 1 link rewrites on lines superseded by Pass 2 boilerplate reconciliation.
        kept_link_changes = [c for c in link_changes if c.line not in replaced_lines]
        all_changes = sorted(
            kept_link_changes + bp_changes,
            key=lambda c: (c.line, c.kind, c.before),
        )

        # Pass 3: collect any remaining dangling or unmapped legacy inline-code links.
        link_ambiguous = _collect_ambiguous_links(
            after_boilerplate,
            entry.path,
            template_ref,
            repo_root,
            records_root,
            file_path,
            layout,
            bp_ambiguous,
        )
        all_ambiguous = sorted(
            bp_ambiguous + link_ambiguous,
            key=lambda a: (a.line, a.kind, a.excerpt),
        )

        updated_content = (
            after_boilerplate if after_boilerplate != norm_content else None
        )
        if updated_content is not None or all_ambiguous:
            plan = FileCleanupPlan(
                path=entry.path,
                classification=entry.classification,
                template_reference=template_ref,
                mechanical_changes=all_changes,
                ambiguous_items=all_ambiguous,
                updated_content=updated_content,
            )
            file_plans.append(plan)
            path_map[entry.path] = file_path

    stock_outdated.sort(key=lambda s: s.path)
    file_plans.sort(key=lambda fp: fp.path)
    planned_files = [fp.path for fp in file_plans if fp.will_modify]
    mechanical_changes = [c for fp in file_plans for c in fp.mechanical_changes]
    ambiguous_items = [a for fp in file_plans for a in fp.ambiguous_items]

    report = DocCleanupReport(
        applied=False,
        checked_files=len(parity_entries),
        stock_outdated=stock_outdated,
        file_plans=file_plans,
        changed_files=[],
        planned_files=planned_files,
        mechanical_changes=mechanical_changes,
        ambiguous_items=ambiguous_items,
        dangling_before=dangling_before,
        dangling_after=dangling_before,
    )
    return report, path_map, records_root


def plan_doc_cleanup(
    repo_root: Path,
    *,
    source_root: Optional[Path] = None,
) -> DocCleanupReport:
    """Strictly read-only preview of mechanical documentation cleanup and ambiguous items."""
    report, _path_map, _records_root = _plan_internal(
        repo_root, source_root=source_root
    )
    return report


def apply_doc_cleanup(
    repo_root: Path,
    *,
    source_root: Optional[Path] = None,
) -> DocCleanupReport:
    """Apply safe mechanical documentation cleanup after enforcing git cleanliness guards.

    Leaves edits in the working tree for ``git diff`` review; never stages, commits,
    or pushes. Re-runs ``doctor.probe_installed_doc_references`` to record
    ``dangling_after``.
    """
    report, path_map, records_root = _plan_internal(repo_root, source_root=source_root)
    scheduled_plans = [fp for fp in report.file_plans if fp.will_modify]

    if not scheduled_plans:
        report.applied = True
        report.changed_files = []
        report.dangling_after = report.dangling_before
        return report

    targets = [(fp.path, path_map[fp.path]) for fp in scheduled_plans]
    blocked_reason, dirty_paths = _check_targets_git_clean(
        targets, repo_root, records_root
    )
    if blocked_reason is not None:
        report.applied = False
        report.changed_files = []
        report.blocked_reason = blocked_reason
        report.dirty_paths = dirty_paths
        report.dangling_after = report.dangling_before
        return report

    changed_files: List[str] = []
    for fp in scheduled_plans:
        assert fp.updated_content is not None
        target_path = path_map[fp.path]
        target_path.write_text(fp.updated_content, encoding="utf-8")
        changed_files.append(fp.path)

    report.applied = True
    report.changed_files = sorted(changed_files)
    report.dangling_after = len(doctor.probe_installed_doc_references(repo_root))
    return report
