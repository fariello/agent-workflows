"""Advisory durable code, document, and record citation resolver.

Implements spec 34var-nim29 Section 11.1 and Section 11.2 (MD-5, MD-10, MD-18;
Set revsteps2 IPD 79rov-coh11 E-01).

Supported citation forms:
  1. Python symbols: ``path::Name``, ``path::Class.method``, ``path::outer.inner``,
     ``path::CONSTANT`` (resolved via Python ``ast``; SyntaxError degrades cleanly
     to ``not-found``). Non-Python ``path::Symbol`` targets fall back to text
     search and report ``match_kind="search-match"``.
  2. Markdown headings: ``path#Heading text`` matching exact ATX heading text
     outside fenced code blocks (1 match -> ``ok``, >1 -> ``ambiguous``, 0 -> ``not-found``).
  3. Quoted text: `` `path` "text" `` with single-pass left-to-right unescaping
     of ``\\"`` and ``\\\\`` only (MD-18); multi-line strings are rejected and a
     unique single-line occurrence is required.
  4. Record identifiers: ``<id10>`` / ``<id6>`` and ``<id> <item>`` resolved via
     ``agent_workflows.artifact_meta.resolve`` / ``query`` under
     ``ephemeral_if_uninitialized()``, same-plan leaves (``E-04``, ``V-04``), and
     ``D<N>`` decision identifiers resolved against ``DECISIONS.md``.
  5. Generated files: cited via their generator ``path::Symbol`` (handled by form 1).

Proposed targets marked with trailing ``(proposed)`` immediately after the
citation (case-insensitive, separated by whitespace, tolerant of trailing
sentence punctuation, per resolved OQ-01) are exempted with ``status="ok"`` and
``match_kind="proposed"``.

All file targets enforce strict repository-root containment: absolute paths,
``..`` escapes, and symlinks leaving ``repo_root`` are reported as
``file-missing`` without reading outside ``repo_root``.
"""

from __future__ import annotations

import ast
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from agent_workflows import artifact_core

STATUS_OK = "ok"
STATUS_NOT_FOUND = "not-found"
STATUS_AMBIGUOUS = "ambiguous"
STATUS_FILE_MISSING = "file-missing"
STATUS_MOVED_TO = "moved-to"

VALID_STATUSES = (
    STATUS_OK,
    STATUS_NOT_FOUND,
    STATUS_AMBIGUOUS,
    STATUS_FILE_MISSING,
    STATUS_MOVED_TO,
)

MATCH_KIND_SYMBOL = "symbol"
MATCH_KIND_SEARCH = "search-match"
MATCH_KIND_HEADING = "heading"
MATCH_KIND_QUOTED = "quoted-text"
MATCH_KIND_RECORD = "record"
MATCH_KIND_PROPOSED = "proposed"

_PYTHON_SUFFIXES = frozenset({".py", ".pyi"})
_MARKDOWN_SUFFIXES = frozenset({".md", ".markdown", ".rst", ".txt"})

# Common 6-char alphanumeric technical tokens that are not legacy artifact id6 handles.
_LEGACY_ID6_STOPLIST = frozenset(
    {
        "sha256",
        "sha384",
        "sha512",
        "base32",
        "base36",
        "base64",
        "utf16b",
        "utf16l",
        "latin1",
        "py310x",
        "py311x",
        "py312x",
        "py313x",
        "win32x",
        "x86_64",
        "arm64e",
        "bzip2x",
        "http11",
        "http20",
        "tls12x",
        "tls13x",
    }
)

_FENCE_RE = re.compile(r"^([ \t]*)(`{3,}|~{3,})(.*)$")


def _fence_step(raw: str, fence_char: str, fence_len: int) -> Tuple[str, int, bool]:
    """Advance fenced code block state by one line, supporting list-indented fences.

    Matches ``agent_workflows/ipd_lint.py::_fence_step``: recognizes fenced code
    blocks at any leading indentation (such as 4-space-indented ``Observed evidence:``
    transcripts in IPDs), refuses to open a backtick fence when the info string
    contains another backtick, and closes only on a matching fence of at least
    ``fence_len`` characters followed solely by whitespace.
    """
    m = _FENCE_RE.match(raw)
    if not m:
        return fence_char, fence_len, False
    run = m.group(2)
    rest = m.group(3)
    if not fence_char:
        if run[0] == "`" and "`" in rest:
            return "", 0, False
        return run[0], len(run), True
    if run[0] == fence_char and len(run) >= fence_len and rest.strip() == "":
        return "", 0, True
    return fence_char, fence_len, False


_TRACEBACK_START_RE = re.compile(r"^\s*Traceback \(most recent call last\):\s*$")
_TRACEBACK_FILE_RE = re.compile(r'^\s*File "[^"]+", line \d+')
_DIAGNOSTIC_LINE_RE = re.compile(
    r"^\s*[\w./-]+(?:\.[A-Za-z0-9]+)?:\d+(?::\d+)?(?::\s*|\s+)"
    r"(?:IPD-[A-Z]\d+|check\.[a-z0-9-]+|error:|warning:|info:|note:)",
    re.IGNORECASE,
)
_HTML_COMMENT_INLINE_RE = re.compile(r"<!--.*?-->")
_ATX_HEADING_RE = re.compile(r"^ {0,3}#{1,6}[ \t]+(.+?)(?:[ \t]+#+[ \t]*)?$")
_DECISION_HEADING_RE = re.compile(r"^ {0,3}#{1,6}[ \t]+(D[1-9]\d*)\b")
_LEAF_DEF_RE = re.compile(r"^[ \t]*-[ \t]+\[[ xX]\][ \t]+((?:E|V)-\d+)\b")

_LINE_HINT_AFTER_RE = re.compile(
    r"^[ \t]*\((?:lines?|L)[ \t]*(\d+)(?:[ \t]*-[ \t]*\d+)?\)", re.IGNORECASE
)
_LINE_HINT_COLON_RE = re.compile(r"^:(\d+)(?:-\d+)?(?![\w.])")
_PROPOSED_AFTER_RE = re.compile(
    r"^[ \t]+\(proposed\)(?=[.,;:!?)\]}\"'\s]|$)", re.IGNORECASE
)

_BACKTICK_SPAN_RE = re.compile(r"(?<!`)`([^`\n]+)`(?!`)")
_SYMBOL_BACKTICK_RE = re.compile(
    r"(?<!`)`([^`\s]+)::([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)(?::(\d+)(?:-\d+)?)?`(?!`)"
)
_SYMBOL_BARE_RE = re.compile(
    r"(?<![\w/`])"
    r"((?:\.{1,2}/|/|[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+\.[A-Za-z0-9]+|(?:\.{1,2}/|/)[A-Za-z0-9_./-]+)"
    r"::([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)(?::(\d+)(?:-\d+)?)?"
    r"(?![\w])"
)
_HEADING_BACKTICK_RE = re.compile(r"(?<!`)`([^`\s#]+)#([^`\n]+?)`(?!`)")
_HEADING_BARE_RE = re.compile(
    r"(?<!\]\()(?<![\w/`-])"
    r"((?:\.{1,2}/|/|[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+\.(?:md|markdown))"
    r"#([A-Za-z0-9_.-]+)"
    r"(?![\w#])"
)

_RECORD_ITEM_PATTERN = (
    r"(?:R-?\d+|AC-\d+|E-\d+|V-\d+|OQ-\d+|G\d+|MD-\d+|Section[ \t]+\d+(?:\.\d+)*)"
)
_ID10_BACKTICK_RE = re.compile(
    rf"(?<!`)`({artifact_core.ID10_PATTERN})(?:[ \t]+({_RECORD_ITEM_PATTERN}))?`(?!`)",
    re.ASCII,
)
_ID10_BARE_RE = re.compile(
    rf"(?<![\w/-])({artifact_core.ID10_PATTERN})(?![\w/-])(?:[ \t]+(R-?\d+|AC-\d+|E-\d+|V-\d+|OQ-\d+|G\d+|MD-\d+))?",
    re.ASCII,
)
_LEGACY_ID6_PAIR_BACKTICK_RE = re.compile(
    rf"(?<!`)`([0-9a-z]{{6}})[ \t]+({_RECORD_ITEM_PATTERN})`(?!`)",
    re.ASCII,
)
_LEGACY_ID6_KEYWORD_RE = re.compile(
    r"\b(?:spec|plan|ipd|backlog|research|release|prompt|walkthrough|roadmap|record)[ \t]+"
    r"`?([0-9a-z]{6})`?(?:[ \t]+(R-?\d+|AC-\d+|E-\d+|V-\d+|OQ-\d+|G\d+|MD-\d+))?",
    re.IGNORECASE | re.ASCII,
)
_LEGACY_ID6_DEP_RE = re.compile(
    r"\b(?:executed|reviewed|approved|implemented|done):([0-9a-z]{6})(?![\w-])",
    re.ASCII,
)
_SAME_PLAN_LEAF_RE = re.compile(r"(?<![A-Za-z0-9_-])((?:E|V)-\d+)(?![A-Za-z0-9_-])")
_DECISION_ID_RE = re.compile(r"(?<![A-Za-z0-9_-])(D[1-9]\d*)(?![A-Za-z0-9_-])")
_FILE_TOKEN_RE = re.compile(
    r"(?:https?://\S+|(?:\.{1,2}/|/|[A-Za-z0-9_.-]+/)[A-Za-z0-9_./-]+|"
    r"[A-Za-z0-9_.-]+\.(?:md|jsonl|py|pyi|json|yaml|yml|toml|txt|sh|js|ts|rs|go))"
)


@dataclass(frozen=True)
class CitationEntry:
    """A single extracted citation from a technical artifact."""

    source_path: str
    line: int
    raw: str
    kind: str  # "symbol", "heading", "quoted-text", "record"
    target_path: Optional[str]
    anchor: str
    line_hint: Optional[int] = None
    proposed: bool = False


@dataclass(frozen=True)
class CitationResult:
    """Resolution result for a single extracted citation."""

    entry: CitationEntry
    status: str  # "ok", "not-found", "ambiguous", "file-missing", "moved-to"
    detail: str
    resolved_path: Optional[str] = None
    match_kind: str = ""

    @property
    def status_label(self) -> str:
        if self.status == STATUS_MOVED_TO and self.resolved_path:
            return f"moved-to {self.resolved_path}"
        return self.status

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source_path": self.entry.source_path,
            "line": self.entry.line,
            "raw": self.entry.raw,
            "kind": self.entry.kind,
            "target_path": self.entry.target_path,
            "anchor": self.entry.anchor,
            "line_hint": self.entry.line_hint,
            "proposed": self.entry.proposed,
            "status": self.status,
            "status_label": self.status_label,
            "detail": self.detail,
            "resolved_path": self.resolved_path,
            "match_kind": self.match_kind,
        }


def _looks_like_file_path(token: str) -> bool:
    """Return True if ``token`` looks like a repository or traversal file path, not prose or a URL."""
    if not token or "://" in token or token.startswith("mailto:"):
        return False
    if any(ch.isspace() for ch in token):
        return False
    if "/" in token or "\\" in token:
        return True
    # Bare filename with an extension (e.g. cli.py, README.md, Cargo.toml)
    dot_idx = token.rfind(".")
    if dot_idx > 0 and dot_idx < len(token) - 1:
        ext = token[dot_idx + 1 :]
        if ext.isalnum() and 1 <= len(ext) <= 8:
            return True
    return False


def _looks_like_heading_target(token: str) -> bool:
    """Return True if ``token`` looks like a Markdown/doc path for a ``path#Heading`` citation."""
    if not _looks_like_file_path(token):
        return False
    suffix = PurePosixPath(token.replace("\\", "/")).suffix.lower()
    if suffix in _MARKDOWN_SUFFIXES:
        return True
    if token.startswith(("/", "../", "./")) and "." in token:
        return True
    return False


def _is_plausible_legacy_id6(token: str) -> bool:
    """Return True for a 6-char lowercase alphanumeric legacy id6 with both digit and letter."""
    if len(token) != 6 or not artifact_core.is_valid_id6(token):
        return False
    if token in _LEGACY_ID6_STOPLIST:
        return False
    has_digit = any(c.isdigit() for c in token)
    has_alpha = any(c.isalpha() for c in token)
    return has_digit and has_alpha


def _overlaps(spans: Sequence[Tuple[int, int]], start: int, end: int) -> bool:
    for s, e in spans:
        if start < e and end > s:
            return True
    return False


def _parse_quoted_literal(text: str, quote_start: int) -> Optional[Tuple[str, int]]:
    """Parse a double-quoted literal starting at ``text[quote_start] == '"'``.

    Unescapes ONLY ``\\"`` and ``\\\\`` in a single left-to-right pass (MD-18).
    Rejects multi-line strings (literal newline/CR inside quotes) and empty strings.
    Returns ``(unescaped_text, end_index_after_closing_quote)`` or ``None``.
    """
    if quote_start >= len(text) or text[quote_start] != '"':
        return None
    out: List[str] = []
    i = quote_start + 1
    n = len(text)
    while i < n:
        ch = text[i]
        if ch in ("\n", "\r"):
            return None
        if ch == "\\":
            if i + 1 < n and text[i + 1] in ('"', "\\"):
                out.append(text[i + 1])
                i += 2
                continue
            out.append("\\")
            i += 1
            continue
        if ch == '"':
            decoded = "".join(out)
            if not decoded:
                return None
            return (decoded, i + 1)
        out.append(ch)
        i += 1
    return None


def _parse_trailing_hint_and_proposed(
    line: str, pos: int, existing_hint: Optional[int] = None
) -> Tuple[Optional[int], bool, int]:
    """Consume optional trailing line hint and ``(proposed)`` marker (OQ-01) after ``pos``."""
    hint = existing_hint
    proposed = False
    cur = pos

    if hint is None:
        m_col = _LINE_HINT_COLON_RE.match(line[cur:])
        if m_col:
            hint = int(m_col.group(1))
            cur += m_col.end()
        else:
            m_par = _LINE_HINT_AFTER_RE.match(line[cur:])
            if m_par:
                hint = int(m_par.group(1))
                cur += m_par.end()

    m_prop = _PROPOSED_AFTER_RE.match(line[cur:])
    if m_prop:
        proposed = True
        cur += m_prop.end()
    else:
        # Also allow `(proposed)` directly after an unconsumed optional line hint
        if hint is None:
            m_par2 = _LINE_HINT_AFTER_RE.match(line[cur:])
            if m_par2:
                hint = int(m_par2.group(1))
                cur += m_par2.end()
                m_prop2 = _PROPOSED_AFTER_RE.match(line[cur:])
                if m_prop2:
                    proposed = True
                    cur += m_prop2.end()

    return hint, proposed, cur


def _mask_html_comments(lines: Sequence[str]) -> List[str]:
    """Replace HTML comments ``<!-- ... -->`` with spaces while preserving line numbers."""
    out: List[str] = []
    in_comment = False
    for line in lines:
        if not in_comment and "<!--" not in line:
            out.append(line)
            continue
        buf = list(line)
        i = 0
        n = len(buf)
        while i < n:
            if in_comment:
                if (
                    i + 2 < n
                    and buf[i] == "-"
                    and buf[i + 1] == "-"
                    and buf[i + 2] == ">"
                ):
                    buf[i] = buf[i + 1] = buf[i + 2] = " "
                    i += 3
                    in_comment = False
                else:
                    buf[i] = " "
                    i += 1
            else:
                if (
                    i + 3 < n
                    and buf[i] == "<"
                    and buf[i + 1] == "!"
                    and buf[i + 2] == "-"
                    and buf[i + 3] == "-"
                ):
                    buf[i] = buf[i + 1] = buf[i + 2] = buf[i + 3] = " "
                    i += 4
                    in_comment = True
                else:
                    i += 1
        out.append("".join(buf))
    return out


def _defined_plan_leaves(lines: Sequence[str]) -> Set[str]:
    """Return the set of ``E-*`` and ``V-*`` leaf ids defined in a plan outside fenced blocks."""
    leaves: Set[str] = set()
    fence_char = ""
    fence_len = 0
    for line in lines:
        fence_char, fence_len, is_delim = _fence_step(line, fence_char, fence_len)
        if is_delim or fence_char:
            continue
        m_leaf = _LEAF_DEF_RE.match(line)
        if m_leaf:
            leaves.add(m_leaf.group(1))
    return leaves


def extract_citations(
    text: str,
    *,
    source_path: str = "<text>",
) -> List[CitationEntry]:
    """Extract all five durable citation forms from Markdown text.

    Ignores leading YAML front matter, fenced code blocks (```` ``` ```` / ``~~~``),
    HTML comments, pasted Python tracebacks, and diagnostic output lines.
    """
    if not text:
        return []

    raw_lines = text.splitlines()
    masked_lines = _mask_html_comments(raw_lines)
    defined_leaves = _defined_plan_leaves(raw_lines)
    is_plan_doc = source_path.endswith(".ipd.md") or bool(defined_leaves)

    entries: List[CitationEntry] = []
    fence_char = ""
    fence_len = 0

    # Skip leading YAML front-matter block if present.
    start_idx = 0
    if raw_lines and raw_lines[0].strip() == "---":
        for j in range(1, len(raw_lines)):
            if raw_lines[j].strip() in ("---", "..."):
                start_idx = j + 1
                break

    for idx in range(start_idx, len(masked_lines)):
        line_no = idx + 1
        line = masked_lines[idx]
        raw_line = raw_lines[idx]

        # Track fenced code blocks (including list-indented fences such as IPD evidence blocks).
        fence_char, fence_len, is_delim = _fence_step(raw_line, fence_char, fence_len)
        if is_delim or fence_char:
            continue

        # Ignore pasted tracebacks and diagnostic lines.
        if (
            _TRACEBACK_START_RE.match(raw_line)
            or _TRACEBACK_FILE_RE.match(raw_line)
            or _DIAGNOSTIC_LINE_RE.match(raw_line)
        ):
            continue

        consumed: List[Tuple[int, int]] = []

        # 1. Quoted text citations: `path` "text"
        for m_bt in _BACKTICK_SPAN_RE.finditer(line):
            if _overlaps(consumed, m_bt.start(), m_bt.end()):
                continue
            cand_path = m_bt.group(1)
            if (
                "::" in cand_path
                or "#" in cand_path
                or not _looks_like_file_path(cand_path)
            ):
                continue
            # Must be followed by space(s) and an opening double quote.
            pos = m_bt.end()
            space_end = pos
            while space_end < len(line) and line[space_end] in (" ", "\t"):
                space_end += 1
            if space_end == pos or space_end >= len(line) or line[space_end] != '"':
                continue
            parsed = _parse_quoted_literal(line, space_end)
            if parsed is None:
                continue
            decoded_text, quote_end = parsed
            hint, proposed, end_pos = _parse_trailing_hint_and_proposed(line, quote_end)
            raw_cit = line[m_bt.start() : quote_end]
            entries.append(
                CitationEntry(
                    source_path=source_path,
                    line=line_no,
                    raw=raw_cit,
                    kind="quoted-text",
                    target_path=cand_path,
                    anchor=decoded_text,
                    line_hint=hint,
                    proposed=proposed,
                )
            )
            consumed.append((m_bt.start(), end_pos))

        # 2a. Backticked symbol citations: `path::Symbol[:line]`
        for m_sym in _SYMBOL_BACKTICK_RE.finditer(line):
            if _overlaps(consumed, m_sym.start(), m_sym.end()):
                continue
            cand_path = m_sym.group(1)
            if not _looks_like_file_path(cand_path):
                continue
            sym = m_sym.group(2)
            inline_hint = int(m_sym.group(3)) if m_sym.group(3) else None
            hint, proposed, end_pos = _parse_trailing_hint_and_proposed(
                line, m_sym.end(), existing_hint=inline_hint
            )
            raw_cit = m_sym.group(0)
            entries.append(
                CitationEntry(
                    source_path=source_path,
                    line=line_no,
                    raw=raw_cit,
                    kind="symbol",
                    target_path=cand_path,
                    anchor=sym,
                    line_hint=hint,
                    proposed=proposed,
                )
            )
            consumed.append((m_sym.start(), end_pos))

        # 2b. Unbackticked symbol citations: path::Symbol[:line]
        for m_sym in _SYMBOL_BARE_RE.finditer(line):
            if _overlaps(consumed, m_sym.start(), m_sym.end()):
                continue
            cand_path = m_sym.group(1)
            if not _looks_like_file_path(cand_path):
                continue
            sym = m_sym.group(2)
            inline_hint = int(m_sym.group(3)) if m_sym.group(3) else None
            hint, proposed, end_pos = _parse_trailing_hint_and_proposed(
                line, m_sym.end(), existing_hint=inline_hint
            )
            raw_cit = m_sym.group(0)
            entries.append(
                CitationEntry(
                    source_path=source_path,
                    line=line_no,
                    raw=raw_cit,
                    kind="symbol",
                    target_path=cand_path,
                    anchor=sym,
                    line_hint=hint,
                    proposed=proposed,
                )
            )
            consumed.append((m_sym.start(), end_pos))

        # 3a. Backticked Markdown heading citations: `path#Heading text`
        for m_hd in _HEADING_BACKTICK_RE.finditer(line):
            if _overlaps(consumed, m_hd.start(), m_hd.end()):
                continue
            cand_path = m_hd.group(1)
            heading_text = m_hd.group(2).strip()
            if not heading_text or not _looks_like_heading_target(cand_path):
                continue
            hint, proposed, end_pos = _parse_trailing_hint_and_proposed(
                line, m_hd.end()
            )
            raw_cit = m_hd.group(0)
            entries.append(
                CitationEntry(
                    source_path=source_path,
                    line=line_no,
                    raw=raw_cit,
                    kind="heading",
                    target_path=cand_path,
                    anchor=heading_text,
                    line_hint=hint,
                    proposed=proposed,
                )
            )
            consumed.append((m_hd.start(), end_pos))

        # 3b. Unbackticked Markdown heading citations: path.md#Heading
        for m_hd in _HEADING_BARE_RE.finditer(line):
            if _overlaps(consumed, m_hd.start(), m_hd.end()):
                continue
            cand_path = m_hd.group(1)
            heading_text = m_hd.group(2).strip()
            if not heading_text or not _looks_like_heading_target(cand_path):
                continue
            hint, proposed, end_pos = _parse_trailing_hint_and_proposed(
                line, m_hd.end()
            )
            raw_cit = m_hd.group(0)
            entries.append(
                CitationEntry(
                    source_path=source_path,
                    line=line_no,
                    raw=raw_cit,
                    kind="heading",
                    target_path=cand_path,
                    anchor=heading_text,
                    line_hint=hint,
                    proposed=proposed,
                )
            )
            consumed.append((m_hd.start(), end_pos))

        # Mask file-path / URL tokens on the line before scanning record identifiers
        # so embedded id6/id10 substrings inside filenames are not double-extracted.
        file_spans: List[Tuple[int, int]] = list(consumed)
        for m_ft in _FILE_TOKEN_RE.finditer(line):
            if not _overlaps(file_spans, m_ft.start(), m_ft.end()):
                file_spans.append((m_ft.start(), m_ft.end()))

        # 4a. Backticked canonical id10 / `id10 <item>`
        for m_id in _ID10_BACKTICK_RE.finditer(line):
            if _overlaps(file_spans, m_id.start(), m_id.end()):
                continue
            id_tok = m_id.group(1)
            item_tok = m_id.group(2)
            anchor = f"{id_tok} {item_tok}" if item_tok else id_tok
            hint, proposed, end_pos = _parse_trailing_hint_and_proposed(
                line, m_id.end()
            )
            entries.append(
                CitationEntry(
                    source_path=source_path,
                    line=line_no,
                    raw=m_id.group(0),
                    kind="record",
                    target_path=None,
                    anchor=anchor,
                    line_hint=hint,
                    proposed=proposed,
                )
            )
            file_spans.append((m_id.start(), end_pos))

        # 4b. Unbackticked canonical id10 / id10 <item>
        for m_id in _ID10_BARE_RE.finditer(line):
            if _overlaps(file_spans, m_id.start(), m_id.end()):
                continue
            id_tok = m_id.group(1)
            item_tok = m_id.group(2)
            anchor = f"{id_tok} {item_tok}" if item_tok else id_tok
            hint, proposed, end_pos = _parse_trailing_hint_and_proposed(
                line, m_id.end()
            )
            entries.append(
                CitationEntry(
                    source_path=source_path,
                    line=line_no,
                    raw=m_id.group(0),
                    kind="record",
                    target_path=None,
                    anchor=anchor,
                    line_hint=hint,
                    proposed=proposed,
                )
            )
            file_spans.append((m_id.start(), end_pos))

        # 4c. Legacy 6-char id6 paired with an item in backticks: `k7m2xq R-3`
        for m_id in _LEGACY_ID6_PAIR_BACKTICK_RE.finditer(line):
            if _overlaps(file_spans, m_id.start(), m_id.end()):
                continue
            id_tok = m_id.group(1)
            if not _is_plausible_legacy_id6(id_tok):
                continue
            item_tok = m_id.group(2)
            hint, proposed, end_pos = _parse_trailing_hint_and_proposed(
                line, m_id.end()
            )
            entries.append(
                CitationEntry(
                    source_path=source_path,
                    line=line_no,
                    raw=m_id.group(0),
                    kind="record",
                    target_path=None,
                    anchor=f"{id_tok} {item_tok}",
                    line_hint=hint,
                    proposed=proposed,
                )
            )
            file_spans.append((m_id.start(), end_pos))

        # 4d. Keyword-introduced legacy id6: `spec k7m2xq`, `plan abc123 E-01`
        for m_id in _LEGACY_ID6_KEYWORD_RE.finditer(line):
            if _overlaps(file_spans, m_id.start(1), m_id.end()):
                continue
            id_tok = m_id.group(1)
            if not _is_plausible_legacy_id6(id_tok):
                continue
            item_tok = m_id.group(2)
            anchor = f"{id_tok} {item_tok}" if item_tok else id_tok
            hint, proposed, end_pos = _parse_trailing_hint_and_proposed(
                line, m_id.end()
            )
            entries.append(
                CitationEntry(
                    source_path=source_path,
                    line=line_no,
                    raw=line[m_id.start(1) : m_id.end()],
                    kind="record",
                    target_path=None,
                    anchor=anchor,
                    line_hint=hint,
                    proposed=proposed,
                )
            )
            file_spans.append((m_id.start(1), end_pos))

        # 4e. Dependency-edge legacy id6: `executed:k7m2xq`
        for m_id in _LEGACY_ID6_DEP_RE.finditer(line):
            if _overlaps(file_spans, m_id.start(1), m_id.end(1)):
                continue
            id_tok = m_id.group(1)
            if not _is_plausible_legacy_id6(id_tok):
                continue
            hint, proposed, end_pos = _parse_trailing_hint_and_proposed(
                line, m_id.end(1)
            )
            entries.append(
                CitationEntry(
                    source_path=source_path,
                    line=line_no,
                    raw=m_id.group(0),
                    kind="record",
                    target_path=None,
                    anchor=id_tok,
                    line_hint=hint,
                    proposed=proposed,
                )
            )
            file_spans.append((m_id.start(), end_pos))

        # 4f. Same-plan E-*/V-* leaf references (skipping the leaf's own definition token).
        if is_plan_doc:
            def_span: Optional[Tuple[int, int]] = None
            m_ldef = _LEAF_DEF_RE.match(raw_line)
            if m_ldef:
                def_span = (m_ldef.start(1), m_ldef.end(1))
            for m_lv in _SAME_PLAN_LEAF_RE.finditer(line):
                if (
                    def_span
                    and m_lv.start(1) == def_span[0]
                    and m_lv.end(1) == def_span[1]
                ):
                    continue
                if _overlaps(file_spans, m_lv.start(1), m_lv.end(1)):
                    continue
                leaf_id = m_lv.group(1)
                # Respect backticked wrapper if directly enclosed
                after_idx = m_lv.end(1)
                if after_idx < len(line) and line[after_idx] == "`":
                    after_idx += 1
                hint, proposed, end_pos = _parse_trailing_hint_and_proposed(
                    line, after_idx
                )
                entries.append(
                    CitationEntry(
                        source_path=source_path,
                        line=line_no,
                        raw=leaf_id,
                        kind="record",
                        target_path=None,
                        anchor=leaf_id,
                        line_hint=hint,
                        proposed=proposed,
                    )
                )
                file_spans.append((m_lv.start(1), end_pos))

        # 4g. Decision identifiers: D<N> resolved against DECISIONS.md
        for m_dec in _DECISION_ID_RE.finditer(line):
            if _overlaps(file_spans, m_dec.start(1), m_dec.end(1)):
                continue
            dec_id = m_dec.group(1)
            after_idx = m_dec.end(1)
            if after_idx < len(line) and line[after_idx] == "`":
                after_idx += 1
            hint, proposed, end_pos = _parse_trailing_hint_and_proposed(line, after_idx)
            entries.append(
                CitationEntry(
                    source_path=source_path,
                    line=line_no,
                    raw=dec_id,
                    kind="record",
                    target_path=None,
                    anchor=dec_id,
                    line_hint=hint,
                    proposed=proposed,
                )
            )
            file_spans.append((m_dec.start(1), end_pos))

    return entries


def _resolve_contained_path(
    repo_root: Path, raw_target: str
) -> Tuple[Optional[Path], Optional[str], Optional[str]]:
    """Validate that ``raw_target`` stays strictly within ``repo_root``.

    Returns ``(resolved_path, rel_posix, error_reason)``. On containment violation,
    returns ``(None, None, reason)`` without reading outside ``repo_root``.
    """
    if not raw_target:
        return None, None, "empty target path"
    if raw_target.startswith(("/", "\\")):
        return (
            None,
            None,
            f"absolute path rejected outside repository root: {raw_target}",
        )
    if len(raw_target) >= 2 and raw_target[1] == ":" and raw_target[0].isalpha():
        return (
            None,
            None,
            f"drive-qualified path rejected outside repository root: {raw_target}",
        )
    norm_str = raw_target.replace("\\", "/")
    posix = PurePosixPath(norm_str)
    if posix.is_absolute() or ".." in posix.parts:
        return (
            None,
            None,
            f"path traversal rejected outside repository root: {raw_target}",
        )

    root_resolved = repo_root.resolve()
    try:
        candidate = (root_resolved / posix).resolve(strict=False)
    except OSError as exc:
        return None, None, f"cannot resolve path {raw_target}: {exc}"

    try:
        rel = candidate.relative_to(root_resolved).as_posix()
    except ValueError:
        return None, None, f"path escapes repository root: {raw_target}"

    return candidate, rel, None


def _read_text_guarded(path: Path) -> Tuple[Optional[str], Optional[str]]:
    """Read UTF-8 text from ``path``, rejecting binary or unreadable files safely."""
    try:
        raw_bytes = path.read_bytes()
    except OSError as exc:
        return None, f"file unreadable: {exc}"
    if b"\x00" in raw_bytes:
        return None, "binary file cannot be searched as text"
    try:
        return raw_bytes.decode("utf-8"), None
    except UnicodeDecodeError:
        return None, "file is not valid UTF-8 text"


def _iter_scope_statements(stmts: Sequence[ast.stmt]) -> List[ast.stmt]:
    """Flatten control-flow wrappers (If/Try/With/For/While) within one lexical scope."""
    flat: List[ast.stmt] = []
    for stmt in stmts:
        flat.append(stmt)
        if isinstance(stmt, ast.If):
            flat.extend(_iter_scope_statements(stmt.body))
            flat.extend(_iter_scope_statements(stmt.orelse))
        elif isinstance(
            stmt, (ast.With, ast.AsyncWith, ast.For, ast.AsyncFor, ast.While)
        ):
            flat.extend(_iter_scope_statements(stmt.body))
            if hasattr(stmt, "orelse"):
                flat.extend(_iter_scope_statements(stmt.orelse))
        elif isinstance(stmt, ast.Try):
            flat.extend(_iter_scope_statements(stmt.body))
            for handler in stmt.handlers:
                flat.extend(_iter_scope_statements(handler.body))
            flat.extend(_iter_scope_statements(stmt.orelse))
            flat.extend(_iter_scope_statements(stmt.finalbody))
        elif hasattr(ast, "TryStar") and isinstance(stmt, ast.TryStar):
            flat.extend(_iter_scope_statements(stmt.body))
            for handler in stmt.handlers:
                flat.extend(_iter_scope_statements(handler.body))
            flat.extend(_iter_scope_statements(stmt.orelse))
            flat.extend(_iter_scope_statements(stmt.finalbody))
    return flat


def _assigned_names(target: ast.AST) -> List[str]:
    if isinstance(target, ast.Name):
        return [target.id]
    if isinstance(target, (ast.Tuple, ast.List)):
        names: List[str] = []
        for elt in target.elts:
            names.extend(_assigned_names(elt))
        return names
    return []


def _class_init_attrs(class_node: ast.ClassDef) -> Set[str]:
    """Return ``self.<attr>`` attribute names assigned inside ``__init__``."""
    attrs: Set[str] = set()
    for stmt in _iter_scope_statements(class_node.body):
        if (
            isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef))
            and stmt.name == "__init__"
        ):
            for sub in ast.walk(stmt):
                if isinstance(sub, ast.Assign):
                    for tgt in sub.targets:
                        if (
                            isinstance(tgt, ast.Attribute)
                            and isinstance(tgt.value, ast.Name)
                            and tgt.value.id == "self"
                        ):
                            attrs.add(tgt.attr)
                elif isinstance(sub, ast.AnnAssign):
                    tgt = sub.target
                    if (
                        isinstance(tgt, ast.Attribute)
                        and isinstance(tgt.value, ast.Name)
                        and tgt.value.id == "self"
                    ):
                        attrs.add(tgt.attr)
    return attrs


def _find_python_symbol(tree: ast.Module, parts: Sequence[str]) -> bool:
    """Resolve dotted Python symbol ``parts`` (e.g. ``['Class', 'method']``) via ``ast``."""
    if not parts:
        return False

    def _search(
        stmts: Sequence[ast.stmt], idx: int, parent_class: Optional[ast.ClassDef]
    ) -> bool:
        target = parts[idx]
        is_last = idx == len(parts) - 1
        scoped = _iter_scope_statements(stmts)
        for stmt in scoped:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if stmt.name == target:
                    if is_last:
                        return True
                    if _search(stmt.body, idx + 1, None):
                        return True
            elif isinstance(stmt, ast.ClassDef):
                if stmt.name == target:
                    if is_last:
                        return True
                    if _search(stmt.body, idx + 1, stmt):
                        return True
            elif is_last and isinstance(stmt, ast.Assign):
                for t in stmt.targets:
                    if target in _assigned_names(t):
                        return True
            elif is_last and isinstance(stmt, ast.AnnAssign):
                if target in _assigned_names(stmt.target):
                    return True
            elif is_last and isinstance(stmt, (ast.Import, ast.ImportFrom)):
                for alias in stmt.names:
                    bound = alias.asname or alias.name.split(".")[0]
                    if bound == target:
                        return True
        if is_last and parent_class is not None:
            if target in _class_init_attrs(parent_class):
                return True
        return False

    return _search(tree.body, 0, None)


def _extract_markdown_headings(text: str) -> List[str]:
    """Return exact ATX heading texts outside fenced code blocks."""
    headings: List[str] = []
    fence_char = ""
    fence_len = 0
    for line in text.splitlines():
        fence_char, fence_len, is_delim = _fence_step(line, fence_char, fence_len)
        if is_delim or fence_char:
            continue
        m_h = _ATX_HEADING_RE.match(line)
        if m_h:
            headings.append(m_h.group(1).strip())
    return headings


def _run_git_readonly(repo_root: Path, argv: Sequence[str]) -> Optional[str]:
    """Run an argv-only read-only git command; return stdout or None on failure."""
    try:
        proc = subprocess.run(
            ["git", "-c", "core.quotepath=false", *argv],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            shell=False,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout


def _find_moved_path(repo_root: Path, rel_path: str) -> Optional[str]:
    """Check git rename history (argv-only) for where ``rel_path`` moved."""
    # 1. Direct --follow rename probe per spec/plan contract.
    follow_out = _run_git_readonly(
        repo_root,
        [
            "log",
            "--follow",
            "--diff-filter=R",
            "--name-status",
            "--format=",
            "--",
            rel_path,
        ],
    )
    if follow_out:
        for line in follow_out.splitlines():
            parts = line.split("\t")
            if len(parts) >= 3 and parts[0].startswith("R") and parts[1] == rel_path:
                cand_rel = parts[2].strip()
                cand_path, norm_rel, err = _resolve_contained_path(repo_root, cand_rel)
                if err is None and cand_path is not None and cand_path.is_file():
                    return norm_rel

    # 2. Forward commit-scoped rename chain follower (handles deleted old paths cleanly).
    cur = rel_path
    seen: Set[str] = {cur}
    for _ in range(10):
        commit = _run_git_readonly(
            repo_root,
            ["log", "-1", "--format=%H", "--", cur],
        )
        commit_sha = (commit or "").strip()
        if not commit_sha:
            break
        diff_out = _run_git_readonly(
            repo_root,
            [
                "diff-tree",
                "--no-commit-id",
                "-r",
                "-M",
                "--diff-filter=R",
                "--name-status",
                commit_sha,
            ],
        )
        nxt: Optional[str] = None
        if diff_out:
            for line in diff_out.splitlines():
                parts = line.split("\t")
                if len(parts) >= 3 and parts[0].startswith("R") and parts[1] == cur:
                    nxt = parts[2].strip()
                    break
        if not nxt or nxt in seen:
            break
        seen.add(nxt)
        cur = nxt
        cand_path, norm_rel, err = _resolve_contained_path(repo_root, cur)
        if err is None and cand_path is not None and cand_path.is_file():
            return norm_rel

    # 3. Staged (uncommitted) rename check.
    cached_out = _run_git_readonly(
        repo_root,
        ["diff", "--cached", "-M", "--diff-filter=R", "--name-status"],
    )
    if cached_out:
        for line in cached_out.splitlines():
            parts = line.split("\t")
            if len(parts) >= 3 and parts[0].startswith("R") and parts[1] == rel_path:
                cand_rel = parts[2].strip()
                cand_path, norm_rel, err = _resolve_contained_path(repo_root, cand_rel)
                if err is None and cand_path is not None and cand_path.is_file():
                    return norm_rel

    return None


class _ResolutionCache:
    """Per-call cache for parsed files, ASTs, headings, decisions, and git renames."""

    def __init__(self, repo_root: Path, source_leaves: Set[str]) -> None:
        self.repo_root = repo_root.resolve()
        self.source_leaves = source_leaves
        self._text_cache: Dict[str, Tuple[Optional[str], Optional[str]]] = {}
        self._ast_cache: Dict[str, Tuple[Optional[ast.Module], Optional[str]]] = {}
        self._headings_cache: Dict[str, List[str]] = {}
        self._moved_cache: Dict[str, Optional[str]] = {}
        self._decisions_loaded = False
        self._decisions_exists = False
        self._decision_ids: Set[str] = set()
        self._record_cache: Dict[str, Optional[Path]] = {}

    def read_text(
        self, rel_path: str, abs_path: Path
    ) -> Tuple[Optional[str], Optional[str]]:
        if rel_path not in self._text_cache:
            self._text_cache[rel_path] = _read_text_guarded(abs_path)
        return self._text_cache[rel_path]

    def parse_ast(
        self, rel_path: str, abs_path: Path
    ) -> Tuple[Optional[ast.Module], Optional[str]]:
        if rel_path not in self._ast_cache:
            text, err = self.read_text(rel_path, abs_path)
            if err is not None or text is None:
                self._ast_cache[rel_path] = (None, err or "unreadable file")
            else:
                try:
                    tree = ast.parse(text, filename=rel_path)
                    self._ast_cache[rel_path] = (tree, None)
                except (SyntaxError, ValueError) as exc:
                    self._ast_cache[rel_path] = (
                        None,
                        f"Python SyntaxError in {rel_path}: {exc.msg if hasattr(exc, 'msg') else exc}",
                    )
        return self._ast_cache[rel_path]

    def headings(self, rel_path: str, text: str) -> List[str]:
        if rel_path not in self._headings_cache:
            self._headings_cache[rel_path] = _extract_markdown_headings(text)
        return self._headings_cache[rel_path]

    def moved_to(self, rel_path: str) -> Optional[str]:
        if rel_path not in self._moved_cache:
            self._moved_cache[rel_path] = _find_moved_path(self.repo_root, rel_path)
        return self._moved_cache[rel_path]

    def decisions(self) -> Tuple[bool, Set[str]]:
        if not self._decisions_loaded:
            self._decisions_loaded = True
            dec_path = self.repo_root / "DECISIONS.md"
            if dec_path.is_file():
                self._decisions_exists = True
                text, err = _read_text_guarded(dec_path)
                if err is None and text is not None:
                    for line in text.splitlines():
                        m = _DECISION_HEADING_RE.match(line)
                        if m:
                            self._decision_ids.add(m.group(1))
        return self._decisions_exists, self._decision_ids

    def resolve_record_id(self, id_token: str) -> Optional[Path]:
        if id_token in self._record_cache:
            return self._record_cache[id_token]
        resolved_file: Optional[Path] = None
        try:
            from agent_workflows import artifact_meta

            meta_ctx = artifact_meta.legacy_context(self.repo_root)
            records_root = Path(meta_ctx.logical_roots["records"])
            with artifact_meta.ephemeral_if_uninitialized():
                rel = artifact_meta.resolve(id_token, project_context=meta_ctx)
                if not rel:
                    qres = artifact_meta.query(
                        id6=id_token,
                        include_invalid=True,
                        project_context=meta_ctx,
                    )
                    if qres.rows:
                        rel = getattr(qres.rows[0], "path", None)
                if rel:
                    cand = (records_root / rel).resolve(strict=False)
                    if cand.is_relative_to(self.repo_root) and cand.is_file():
                        resolved_file = cand
                    else:
                        cand2 = (self.repo_root / rel).resolve(strict=False)
                        if cand2.is_relative_to(self.repo_root) and cand2.is_file():
                            resolved_file = cand2
        except Exception:
            resolved_file = None
        self._record_cache[id_token] = resolved_file
        return resolved_file


def _resolve_entry(entry: CitationEntry, cache: _ResolutionCache) -> CitationResult:
    """Resolve a single ``CitationEntry`` against ``cache.repo_root``."""
    if entry.proposed:
        return CitationResult(
            entry=entry,
            status=STATUS_OK,
            detail="proposed target (exempt per OQ-01)",
            resolved_path=entry.target_path,
            match_kind=MATCH_KIND_PROPOSED,
        )

    if entry.kind == "record":
        return _resolve_record_entry(entry, cache)

    # File-backed citations: symbol, heading, quoted-text.
    assert entry.target_path is not None
    abs_path, rel_path, err = _resolve_contained_path(
        cache.repo_root, entry.target_path
    )
    if err is not None or abs_path is None or rel_path is None:
        return CitationResult(
            entry=entry,
            status=STATUS_FILE_MISSING,
            detail=err or f"file not found: {entry.target_path}",
            resolved_path=None,
            match_kind="",
        )

    if not abs_path.is_file():
        moved = cache.moved_to(rel_path)
        if moved is not None:
            return CitationResult(
                entry=entry,
                status=STATUS_MOVED_TO,
                detail=f"file moved from {rel_path} to {moved}",
                resolved_path=moved,
                match_kind="",
            )
        return CitationResult(
            entry=entry,
            status=STATUS_FILE_MISSING,
            detail=f"file not found: {rel_path}",
            resolved_path=None,
            match_kind="",
        )

    if entry.kind == "symbol":
        suffix = abs_path.suffix.lower()
        if suffix in _PYTHON_SUFFIXES:
            tree, ast_err = cache.parse_ast(rel_path, abs_path)
            if ast_err is not None or tree is None:
                return CitationResult(
                    entry=entry,
                    status=STATUS_NOT_FOUND,
                    detail=ast_err or f"cannot parse Python file {rel_path}",
                    resolved_path=rel_path,
                    match_kind=MATCH_KIND_SYMBOL,
                )
            parts = [p for p in entry.anchor.split(".") if p]
            if _find_python_symbol(tree, parts):
                return CitationResult(
                    entry=entry,
                    status=STATUS_OK,
                    detail=f"resolved Python symbol {entry.anchor} in {rel_path}",
                    resolved_path=rel_path,
                    match_kind=MATCH_KIND_SYMBOL,
                )
            return CitationResult(
                entry=entry,
                status=STATUS_NOT_FOUND,
                detail=f"Python symbol {entry.anchor!r} not found in {rel_path}",
                resolved_path=rel_path,
                match_kind=MATCH_KIND_SYMBOL,
            )

        # Non-Python target: text search fallback reported explicitly as search-match.
        text, read_err = cache.read_text(rel_path, abs_path)
        if read_err is not None or text is None:
            return CitationResult(
                entry=entry,
                status=STATUS_NOT_FOUND,
                detail=read_err or f"cannot read {rel_path}",
                resolved_path=rel_path,
                match_kind=MATCH_KIND_SEARCH,
            )
        pat = re.compile(rf"(?<!\w){re.escape(entry.anchor)}(?!\w)")
        matches = pat.findall(text)
        if not matches and "." in entry.anchor:
            leaf_sym = entry.anchor.rsplit(".", 1)[-1]
            matches = re.findall(rf"(?<!\w){re.escape(leaf_sym)}(?!\w)", text)
        if matches:
            return CitationResult(
                entry=entry,
                status=STATUS_OK,
                detail=f"text search match ({len(matches)} hit(s)) for {entry.anchor!r} in {rel_path} (not an AST-resolved symbol)",
                resolved_path=rel_path,
                match_kind=MATCH_KIND_SEARCH,
            )
        return CitationResult(
            entry=entry,
            status=STATUS_NOT_FOUND,
            detail=f"text search found no match for {entry.anchor!r} in {rel_path}",
            resolved_path=rel_path,
            match_kind=MATCH_KIND_SEARCH,
        )

    if entry.kind == "heading":
        text, read_err = cache.read_text(rel_path, abs_path)
        if read_err is not None or text is None:
            return CitationResult(
                entry=entry,
                status=STATUS_NOT_FOUND,
                detail=read_err or f"cannot read {rel_path}",
                resolved_path=rel_path,
                match_kind=MATCH_KIND_HEADING,
            )
        headings = cache.headings(rel_path, text)
        count = sum(1 for h in headings if h == entry.anchor)
        if count == 1:
            return CitationResult(
                entry=entry,
                status=STATUS_OK,
                detail=f"matched heading {entry.anchor!r} in {rel_path}",
                resolved_path=rel_path,
                match_kind=MATCH_KIND_HEADING,
            )
        if count > 1:
            return CitationResult(
                entry=entry,
                status=STATUS_AMBIGUOUS,
                detail=f"heading {entry.anchor!r} matched {count} times in {rel_path}",
                resolved_path=rel_path,
                match_kind=MATCH_KIND_HEADING,
            )
        return CitationResult(
            entry=entry,
            status=STATUS_NOT_FOUND,
            detail=f"heading {entry.anchor!r} not found in {rel_path}",
            resolved_path=rel_path,
            match_kind=MATCH_KIND_HEADING,
        )

    if entry.kind == "quoted-text":
        if "\n" in entry.anchor or "\r" in entry.anchor:
            return CitationResult(
                entry=entry,
                status=STATUS_NOT_FOUND,
                detail="multi-line quoted-text citations are not supported",
                resolved_path=rel_path,
                match_kind=MATCH_KIND_QUOTED,
            )
        text, read_err = cache.read_text(rel_path, abs_path)
        if read_err is not None or text is None:
            return CitationResult(
                entry=entry,
                status=STATUS_NOT_FOUND,
                detail=read_err or f"cannot read {rel_path}",
                resolved_path=rel_path,
                match_kind=MATCH_KIND_QUOTED,
            )
        count = sum(line.count(entry.anchor) for line in text.splitlines())
        if count == 1:
            return CitationResult(
                entry=entry,
                status=STATUS_OK,
                detail=f"unique single-line quoted-text match in {rel_path}",
                resolved_path=rel_path,
                match_kind=MATCH_KIND_QUOTED,
            )
        if count > 1:
            return CitationResult(
                entry=entry,
                status=STATUS_AMBIGUOUS,
                detail=f"quoted text matched {count} times in {rel_path}",
                resolved_path=rel_path,
                match_kind=MATCH_KIND_QUOTED,
            )
        return CitationResult(
            entry=entry,
            status=STATUS_NOT_FOUND,
            detail=f"quoted text not found in {rel_path}",
            resolved_path=rel_path,
            match_kind=MATCH_KIND_QUOTED,
        )

    return CitationResult(
        entry=entry,
        status=STATUS_NOT_FOUND,
        detail=f"unsupported citation kind: {entry.kind}",
        resolved_path=rel_path,
        match_kind="",
    )


def _resolve_record_entry(
    entry: CitationEntry, cache: _ResolutionCache
) -> CitationResult:
    """Resolve record identifiers: ``<id>``, ``<id> <item>``, same-plan ``E-*/V-*``, and ``D<N>``."""
    anchor = entry.anchor.strip()

    # Same-plan leaf (E-04, V-04)
    if re.fullmatch(r"(?:E|V)-\d+", anchor):
        if anchor in cache.source_leaves:
            return CitationResult(
                entry=entry,
                status=STATUS_OK,
                detail=f"same-plan leaf {anchor} exists in {entry.source_path}",
                resolved_path=entry.source_path,
                match_kind=MATCH_KIND_RECORD,
            )
        return CitationResult(
            entry=entry,
            status=STATUS_NOT_FOUND,
            detail=f"same-plan leaf {anchor} not defined in {entry.source_path}",
            resolved_path=entry.source_path,
            match_kind=MATCH_KIND_RECORD,
        )

    # Decision identifier (D153)
    if re.fullmatch(r"D[1-9]\d*", anchor):
        dec_exists, dec_ids = cache.decisions()
        if not dec_exists:
            return CitationResult(
                entry=entry,
                status=STATUS_FILE_MISSING,
                detail=f"DECISIONS.md not found for decision {anchor}",
                resolved_path=None,
                match_kind=MATCH_KIND_RECORD,
            )
        if anchor in dec_ids:
            return CitationResult(
                entry=entry,
                status=STATUS_OK,
                detail=f"decision {anchor} found in DECISIONS.md",
                resolved_path="DECISIONS.md",
                match_kind=MATCH_KIND_RECORD,
            )
        return CitationResult(
            entry=entry,
            status=STATUS_NOT_FOUND,
            detail=f"decision {anchor} not found in DECISIONS.md",
            resolved_path="DECISIONS.md",
            match_kind=MATCH_KIND_RECORD,
        )

    # Artifact id or `<id> <item>`
    parts = anchor.split(None, 1)
    id_tok = parts[0]
    item_tok = parts[1].strip() if len(parts) > 1 else None
    target_file = cache.resolve_record_id(id_tok)
    if target_file is None:
        return CitationResult(
            entry=entry,
            status=STATUS_NOT_FOUND,
            detail=f"record id {id_tok!r} not found in metadata store",
            resolved_path=None,
            match_kind=MATCH_KIND_RECORD,
        )

    try:
        rel_resolved = target_file.relative_to(cache.repo_root).as_posix()
    except ValueError:
        rel_resolved = target_file.name

    if not item_tok:
        return CitationResult(
            entry=entry,
            status=STATUS_OK,
            detail=f"resolved record {id_tok} to {rel_resolved}",
            resolved_path=rel_resolved,
            match_kind=MATCH_KIND_RECORD,
        )

    # Verify `<item>` exists inside the resolved record file.
    text, read_err = cache.read_text(rel_resolved, target_file)
    if read_err is not None or text is None:
        return CitationResult(
            entry=entry,
            status=STATUS_NOT_FOUND,
            detail=read_err or f"cannot read record {rel_resolved}",
            resolved_path=rel_resolved,
            match_kind=MATCH_KIND_RECORD,
        )

    if item_tok.lower().startswith("section "):
        sec_num = item_tok.split(None, 1)[1].strip()
        sec_pat = re.compile(rf"(?<!\d){re.escape(sec_num)}(?!\d)")
        found = bool(sec_pat.search(text))
    else:
        item_pat = re.compile(rf"(?<!\w){re.escape(item_tok)}(?!\w)")
        found = bool(item_pat.search(text))

    if found:
        return CitationResult(
            entry=entry,
            status=STATUS_OK,
            detail=f"resolved {id_tok} item {item_tok!r} in {rel_resolved}",
            resolved_path=rel_resolved,
            match_kind=MATCH_KIND_RECORD,
        )
    return CitationResult(
        entry=entry,
        status=STATUS_NOT_FOUND,
        detail=f"item {item_tok!r} not found in record {id_tok} ({rel_resolved})",
        resolved_path=rel_resolved,
        match_kind=MATCH_KIND_RECORD,
    )


def resolve_text(
    repo_root: Path,
    text: str,
    *,
    source_path: str = "<text>",
    _cache: Optional[_ResolutionCache] = None,
) -> List[CitationResult]:
    """Extract and resolve all citations in ``text`` against ``repo_root``."""
    entries = extract_citations(text, source_path=source_path)
    if not entries:
        return []
    leaves = _defined_plan_leaves(text.splitlines())
    if _cache is not None:
        cache = _cache
        cache.source_leaves = leaves
        return [_resolve_entry(entry, cache) for entry in entries]

    from agent_workflows import artifact_meta

    cache = _ResolutionCache(Path(repo_root), leaves)
    with artifact_meta.scan_once():
        return [_resolve_entry(entry, cache) for entry in entries]


def resolve_file(
    repo_root: Path,
    path: Path,
    *,
    _cache: Optional[_ResolutionCache] = None,
) -> List[CitationResult]:
    """Extract and resolve all citations in ``path`` against ``repo_root``.

    Never raises an unhandled error on missing, binary, or syntactically invalid
    target files. Uses strictly repo-relative ``source_path`` when ``path`` is
    inside ``repo_root``.
    """
    root = Path(repo_root).resolve()
    target = Path(path)
    try:
        rel_source = target.resolve().relative_to(root).as_posix()
    except (OSError, ValueError):
        rel_source = target.name

    text, err = _read_text_guarded(target)
    if err is not None or text is None:
        return []
    return resolve_text(root, text, source_path=rel_source, _cache=_cache)


def resolve_files(repo_root: Path, paths: Sequence[Path]) -> List[CitationResult]:
    """Resolve citations across multiple files, sharing AST, metadata, and rename caches."""
    if not paths:
        return []
    from agent_workflows import artifact_meta

    root = Path(repo_root).resolve()
    cache = _ResolutionCache(root, set())
    results: List[CitationResult] = []
    with artifact_meta.scan_once():
        for path in paths:
            results.extend(resolve_file(root, path, _cache=cache))
    return results


def render_citation_report(
    results: Sequence[CitationResult],
    *,
    only_unresolved: bool = False,
) -> str:
    """Render a compact Markdown advisory citation report with repo-relative paths.

    Returns an empty string when ``only_unresolved=True`` and all citations are ``ok``.
    """
    unresolved = [r for r in results if r.status != STATUS_OK]
    if only_unresolved and not unresolved:
        return ""

    lines: List[str] = ["## Citation Check Report (advisory)", ""]
    total = len(results)
    if not unresolved:
        lines.append(f"Checked {total} citation(s): all resolved ok.")
        return "\n".join(lines)

    lines.append(
        f"Checked {total} citation(s): {len(unresolved)} unresolved (advisory only; does not block)."
    )
    lines.append("")
    for r in unresolved:
        lines.append(
            f"- `{r.entry.source_path}:{r.entry.line}` [{r.status_label}] `{r.entry.raw}`: {r.detail}"
        )
    return "\n".join(lines)
