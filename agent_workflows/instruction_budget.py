"""Read-only project instruction discovery and UTF-8 byte-budget calculator.

Stdlib-only module (Python 3.9+, DECISIONS.md D138) supporting backlog ``40web-nos22``
(R4, A5) and Set ``instrdiscovery`` (Orders 05 and 06):

- Models verified Codex project-instruction loading rules: Git-root (supporting both
  ``.git`` directories and ``.git`` worktree files without spawning ``git``) to ``cwd``
  walk, per-directory non-empty file selection (``AGENTS.override.md``, ``AGENTS.md``,
  then validated ``project_doc_fallback_filenames``), and read-only ``config.toml``
  resolution across user and repo-local layers.
- Provides a Python 3.11+ ``tomllib`` reader with a dedicated Python 3.9/3.10 stdlib
  fallback parser (:func:`parse_codex_config_toml_fallback`) for top-level
  ``project_doc_max_bytes`` and ``project_doc_fallback_filenames``.
- Measures raw on-disk UTF-8 bytes preserving LF/CRLF line endings and multibyte UTF-8
  characters, attributing ``aw_block_bytes`` via standalone-line marker matching using
  :class:`agent_workflows.engine.AwCommentStyle` semantics so
  ``aw_block_bytes + project_owned_bytes == total_bytes`` on both LF and CRLF files.
- Classifies host limits strictly into ``verified``, ``estimated``, ``disabled``, and
  ``unknown`` without inventing caps, mutating files, or exposing private prose or
  unsanitized local home paths.
"""

from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from agent_workflows import engine

_tomllib: Any = None
if sys.version_info >= (3, 11):
    try:
        import tomllib as _tomllib
    except ImportError:  # pragma: no cover - stdlib in Python 3.11+
        _tomllib = None

# Verified Codex CLI and loader specification reference (backlog 40web-nos22 R4).
CODEX_SPEC_VERSION: str = (
    "codex-cli 0.180.0 "
    "(developers.openai.com/codex/guides/agents-md; "
    "codex-rs/core/src/agents_md.rs)"
)
CODEX_DEFAULT_MAX_BYTES: int = 32768
AW_TARGET_BLOCK_BYTES: int = 8192
CODEX_PRIMARY_FILENAMES: Tuple[str, ...] = ("AGENTS.override.md", "AGENTS.md")

LIMIT_STATE_VERIFIED: str = "verified"
LIMIT_STATE_ESTIMATED: str = "estimated"
LIMIT_STATE_DISABLED: str = "disabled"
LIMIT_STATE_UNKNOWN: str = "unknown"
VALID_LIMIT_STATES: frozenset[str] = frozenset(
    (
        LIMIT_STATE_VERIFIED,
        LIMIT_STATE_ESTIMATED,
        LIMIT_STATE_DISABLED,
        LIMIT_STATE_UNKNOWN,
    )
)

PRIMARY_CAUSE_NONE: str = "none"
PRIMARY_CAUSE_AW_EXCESS: str = "aw_excess"
PRIMARY_CAUSE_PROJECT_OWNED: str = "project_owned"
PRIMARY_CAUSE_COMBINED: str = "combined"
VALID_PRIMARY_CAUSES: frozenset[str] = frozenset(
    (
        PRIMARY_CAUSE_NONE,
        PRIMARY_CAUSE_AW_EXCESS,
        PRIMARY_CAUSE_PROJECT_OWNED,
        PRIMARY_CAUSE_COMBINED,
    )
)

VERIFIED_CAP_HOSTS: frozenset[str] = frozenset(("codex",))

# Best-effort instruction file names measured for hosts without a verified byte cap.
_UNKNOWN_HOST_CANDIDATES: Mapping[str, Tuple[str, ...]] = {
    "claude": ("CLAUDE.md", "AGENTS.md"),
    "claude-code": ("CLAUDE.md", "AGENTS.md"),
    "gemini": ("GEMINI.md", "AGENTS.md"),
    "agy": ("GEMINI.md", "AGENTS.md"),
    "antigravity": ("GEMINI.md", "AGENTS.md"),
    "opencode": ("AGENTS.md",),
    "kiro": ("AGENTS.md",),
}
_DEFAULT_UNKNOWN_HOST_CANDIDATES: Tuple[str, ...] = ("AGENTS.md",)

_TOML_INT_RE = re.compile(r"^[+-]?(?:0|[1-9](?:_?[0-9])*)$")
_TOML_BARE_KEY_RE = re.compile(r"[A-Za-z0-9_-]+")
_TOML_HEX_RE = re.compile(r"^[0-9A-Fa-f]+$")


@dataclass(frozen=True)
class _RawLineSpan:
    """One line from raw UTF-8 bytes with exact start/end byte offsets."""

    start: int
    content_end: int
    end: int
    eol: bytes
    text: str


@dataclass(frozen=True)
class EligibleInstructionFile:
    """Measured byte metadata for one eligible instruction file (no prose retained)."""

    path: str
    total_bytes: int
    aw_block_bytes: int
    project_owned_bytes: int
    start_offset: int
    end_offset: int
    line_ending_style: str
    aw_block_status: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "path": self.path,
            "total_bytes": self.total_bytes,
            "aw_block_bytes": self.aw_block_bytes,
            "project_owned_bytes": self.project_owned_bytes,
            "start_offset": self.start_offset,
            "end_offset": self.end_offset,
            "line_ending_style": self.line_ending_style,
            "aw_block_status": self.aw_block_status,
        }


@dataclass(frozen=True)
class UnreadableInstructionFile:
    """Metadata for an eligible instruction file that could not be read."""

    path: str
    error: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "path": self.path,
            "error": self.error,
        }


@dataclass(frozen=True)
class CodexConfigResolution:
    """Resolved read-only Codex configuration for project instruction discovery."""

    effective_limit_bytes: int
    limit_state: str
    limit_source_note: str
    fallback_filenames: Tuple[str, ...] = ()
    rejected_fallback_count: int = 0
    config_paths_consulted: Tuple[str, ...] = ()


@dataclass(frozen=True)
class InstructionBudgetResult:
    """Structured read-only instruction-byte budget evaluation result."""

    host: str
    repo_root: str
    cwd: str
    codex_spec_version: str
    eligible_files: Tuple[EligibleInstructionFile, ...]
    unreadable_files: Tuple[UnreadableInstructionFile, ...]
    total_bytes: int
    aw_block_bytes: int
    project_owned_bytes: int
    effective_limit_bytes: Optional[int]
    limit_state: str
    limit_source_note: str
    excess_bytes: int
    remaining_bytes: Optional[int]
    first_affected_file: Optional[str]
    omitted_later_files: Tuple[str, ...]
    primary_cause: str

    @property
    def has_truncation_risk(self) -> bool:
        """Return True when total bytes exceed a verified or estimated cap."""
        return (
            self.limit_state in (LIMIT_STATE_VERIFIED, LIMIT_STATE_ESTIMATED)
            and self.excess_bytes > 0
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "host": self.host,
            "repo_root": self.repo_root,
            "cwd": self.cwd,
            "codex_spec_version": self.codex_spec_version,
            "eligible_files": [item.to_dict() for item in self.eligible_files],
            "unreadable_files": [item.to_dict() for item in self.unreadable_files],
            "total_bytes": self.total_bytes,
            "aw_block_bytes": self.aw_block_bytes,
            "project_owned_bytes": self.project_owned_bytes,
            "effective_limit_bytes": self.effective_limit_bytes,
            "limit_state": self.limit_state,
            "limit_source_note": self.limit_source_note,
            "excess_bytes": self.excess_bytes,
            "remaining_bytes": self.remaining_bytes,
            "first_affected_file": self.first_affected_file,
            "omitted_later_files": list(self.omitted_later_files),
            "primary_cause": self.primary_cause,
        }


def is_safe_fallback_filename(name: str) -> bool:
    """Return True when ``name`` is a plain filename safe to join under a directory.

    Rejects empty values, NUL bytes, path separators (``/`` or ``\\``), parent traversal
    (``..``), single-dot entries (``.``), absolute path prefixes, and Windows drive
    prefixes so untrusted repository configuration cannot read outside the directory chain.
    """
    if not isinstance(name, str) or not name or not name.strip():
        return False
    if "\x00" in name or "\n" in name or "\r" in name:
        return False
    if "/" in name or "\\" in name:
        return False
    if os.sep in name or (os.altsep and os.altsep in name):
        return False
    if name in (".", "..") or ".." in name:
        return False
    if os.path.isabs(name):
        return False
    if PurePosixPath(name).is_absolute():
        return False
    win_path = PureWindowsPath(name)
    if win_path.is_absolute() or win_path.drive:
        return False
    if Path(name).name != name or len(Path(name).parts) != 1:
        return False
    return True


def _sanitize_text(
    text: str,
    *,
    home_dir: Optional[Path] = None,
    repo_root: Optional[Path] = None,
) -> str:
    """Replace local home and repository prefixes in ``text`` with portable tokens."""
    out = text
    if repo_root is not None:
        repo_candidates: list[str] = []
        for candidate in (str(repo_root), str(repo_root.resolve())):
            if candidate and candidate != "/" and candidate not in repo_candidates:
                repo_candidates.append(candidate)
        for candidate in sorted(repo_candidates, key=len, reverse=True):
            out = out.replace(candidate, ".")
    if home_dir is not None:
        home_candidates: list[str] = []
        for candidate in (str(home_dir), str(home_dir.resolve())):
            if candidate and candidate != "/" and candidate not in home_candidates:
                home_candidates.append(candidate)
        for candidate in sorted(home_candidates, key=len, reverse=True):
            out = out.replace(candidate, "$HOME")
    return out


def _format_display_path(
    path: Path,
    *,
    repo_root: Path,
    home_dir: Path,
    prefer_repo_relative: bool = True,
) -> str:
    """Format ``path`` as repo-relative POSIX inside ``repo_root`` or ``$HOME``-sanitized."""
    resolved = path.resolve()
    resolved_repo = repo_root.resolve()
    if prefer_repo_relative:
        try:
            rel = resolved.relative_to(resolved_repo)
            rel_posix = rel.as_posix()
            return "." if rel_posix in ("", ".") else rel_posix
        except ValueError:
            pass

    for home_candidate in (home_dir.resolve(), home_dir):
        try:
            rel_home = resolved.relative_to(home_candidate)
            rel_posix = rel_home.as_posix()
            return "$HOME" if rel_posix in ("", ".") else f"$HOME/{rel_posix}"
        except ValueError:
            continue

    return _sanitize_text(resolved.as_posix(), home_dir=home_dir)


def _format_os_error(exc: OSError, *, home_dir: Path, repo_root: Path) -> str:
    """Format an ``OSError`` without leaking local home paths or private contents."""
    err_name = type(exc).__name__
    reason = exc.strerror if exc.strerror else str(exc)
    sanitized = _sanitize_text(reason, home_dir=home_dir, repo_root=repo_root)
    return f"{err_name}: {sanitized}" if sanitized else err_name


def find_git_root(start_dir: Path) -> Optional[Path]:
    """Walk upward from ``start_dir`` to find the nearest ``.git`` directory or file.

    Detects both regular Git repositories (``.git`` directory) and Git worktrees or
    submodules (``.git`` file) without spawning ``git``. Returns ``None`` if no ancestor
    contains a ``.git`` entry.
    """
    current = start_dir.resolve()
    for candidate in (current, *current.parents):
        marker = candidate / ".git"
        try:
            if marker.is_dir() or marker.is_file():
                return candidate
        except OSError:
            continue
    return None


def discover_directory_chain(cwd: Path) -> Tuple[Optional[Path], List[Path]]:
    """Return ``(git_root, directories)`` walking from ``git_root`` down to ``cwd``.

    Falls back to ``(None, [cwd.resolve()])`` when no ``.git`` ancestor exists.
    """
    resolved_cwd = cwd.resolve()
    git_root = find_git_root(resolved_cwd)
    if git_root is None:
        return None, [resolved_cwd]

    chain: List[Path] = []
    current = resolved_cwd
    while True:
        chain.append(current)
        if current == git_root:
            break
        parent = current.parent
        if parent == current:
            break
        current = parent
    chain.reverse()
    return git_root, chain


def _iter_raw_line_spans(data: bytes) -> List[_RawLineSpan]:
    """Split raw bytes into line spans preserving exact LF/CRLF byte offsets."""
    if not data:
        return []
    spans: List[_RawLineSpan] = []
    pos = 0
    total = len(data)
    while pos < total:
        nl = data.find(b"\n", pos)
        if nl == -1:
            content_end = total
            end = total
            eol = b""
        else:
            if nl > pos and data[nl - 1] == 0x0D:
                content_end = nl - 1
                eol = b"\r\n"
            else:
                content_end = nl
                eol = b"\n"
            end = nl + 1
        text = data[pos:content_end].decode("utf-8", errors="replace")
        spans.append(
            _RawLineSpan(
                start=pos,
                content_end=content_end,
                end=end,
                eol=eol,
                text=text,
            )
        )
        pos = end
    return spans


def _detect_line_ending_style(spans: Sequence[_RawLineSpan]) -> str:
    """Classify line endings across ``spans`` as ``lf``, ``crlf``, ``mixed``, or ``none``."""
    has_lf = any(sp.eol == b"\n" for sp in spans)
    has_crlf = any(sp.eol == b"\r\n" for sp in spans)
    if has_lf and has_crlf:
        return "mixed"
    if has_crlf:
        return "crlf"
    if has_lf:
        return "lf"
    return "none"


def measure_raw_instruction_bytes(
    data: bytes,
    *,
    style: engine.AwCommentStyle = engine.AW_STYLE_MARKDOWN,
) -> Tuple[int, int, int, str, str]:
    """Measure ``(total_bytes, aw_block_bytes, project_owned_bytes, eol_style, status)``.

    Matches standalone ``<!-- aw:block -->`` and ``<!-- /aw:block -->`` lines using
    :meth:`agent_workflows.engine.AwCommentStyle.match_body` semantics over raw byte spans
    (including outer comment markers and excluding the line break after the closing
    marker). Preserves LF/CRLF byte offsets so
    ``aw_block_bytes + project_owned_bytes == total_bytes`` always holds.
    """
    total_bytes = len(data)
    spans = _iter_raw_line_spans(data)
    eol_style = _detect_line_ending_style(spans)

    open_idxs = [
        idx
        for idx, sp in enumerate(spans)
        if style.match_body(sp.text) == engine.AW_BLOCK_OPEN_BODY
    ]
    close_idxs = [
        idx
        for idx, sp in enumerate(spans)
        if style.match_body(sp.text) == engine.AW_BLOCK_CLOSE_BODY
    ]

    if not open_idxs and not close_idxs:
        return total_bytes, 0, total_bytes, eol_style, "missing"

    if not open_idxs and close_idxs:
        return total_bytes, 0, total_bytes, eol_style, "ambiguous"

    if len(open_idxs) > 1 or len(close_idxs) > 1:
        return total_bytes, 0, total_bytes, eol_style, "ambiguous"

    open_i = open_idxs[0]
    if not close_idxs:
        return total_bytes, 0, total_bytes, eol_style, "unclosed"

    close_i = close_idxs[0]
    if close_i < open_i:
        return total_bytes, 0, total_bytes, eol_style, "ambiguous"

    aw_block_bytes = spans[close_i].content_end - spans[open_i].start
    project_owned_bytes = total_bytes - aw_block_bytes
    return total_bytes, aw_block_bytes, project_owned_bytes, eol_style, "ok"


# ---------------------------------------------------------------------------
# Python 3.9/3.10 stdlib-only TOML fallback parser for Codex config.toml
# ---------------------------------------------------------------------------


def _skip_ws_and_comments(text: str, pos: int, *, allow_newlines: bool) -> int:
    n = len(text)
    while pos < n:
        ch = text[pos]
        if ch in (" ", "\t"):
            pos += 1
        elif allow_newlines and ch in ("\r", "\n"):
            pos += 1
        elif ch == "#":
            while pos < n and text[pos] != "\n":
                pos += 1
            if not allow_newlines:
                break
        else:
            break
    return pos


def _parse_basic_string(text: str, pos: int) -> Tuple[str, int]:
    """Parse a TOML basic string (``"..."`` or ``\"\"\"...\"\"\"``) starting at ``pos``."""
    n = len(text)
    multiline = text.startswith('"""', pos)
    if multiline:
        pos += 3
        if pos < n and text[pos] == "\r" and pos + 1 < n and text[pos + 1] == "\n":
            pos += 2
        elif pos < n and text[pos] == "\n":
            pos += 1
    else:
        pos += 1

    chars: List[str] = []
    while pos < n:
        ch = text[pos]
        if multiline and text.startswith('"""', pos):
            # Handle up to two extra quotes immediately before closing """.
            end_quotes = pos
            while end_quotes < n and text[end_quotes] == '"':
                end_quotes += 1
            run_len = end_quotes - pos
            if run_len > 5:
                raise ValueError(
                    "Too many consecutive quotes in multiline basic string"
                )
            if run_len > 3:
                chars.append('"' * (run_len - 3))
            return "".join(chars), end_quotes
        if not multiline and ch == '"':
            return "".join(chars), pos + 1
        if not multiline and ch in ("\n", "\r"):
            raise ValueError("Unterminated basic string")
        if ch == "\\":
            pos += 1
            if pos >= n:
                raise ValueError("Unterminated escape sequence in basic string")
            esc = text[pos]
            if multiline and esc in (" ", "\t", "\r", "\n"):
                while pos < n and text[pos] in (" ", "\t"):
                    pos += 1
                if (
                    pos < n
                    and text[pos] == "\r"
                    and pos + 1 < n
                    and text[pos + 1] == "\n"
                ):
                    pos += 2
                elif pos < n and text[pos] == "\n":
                    pos += 1
                else:
                    raise ValueError("Invalid line-ending backslash escape")
                while pos < n and text[pos] in (" ", "\t", "\r", "\n"):
                    pos += 1
                continue
            simple_escapes = {
                '"': '"',
                "\\": "\\",
                "b": "\b",
                "t": "\t",
                "n": "\n",
                "f": "\f",
                "r": "\r",
            }
            if esc in simple_escapes:
                chars.append(simple_escapes[esc])
                pos += 1
            elif esc in ("u", "U"):
                width = 4 if esc == "u" else 8
                hex_part = text[pos + 1 : pos + 1 + width]
                if len(hex_part) != width or not _TOML_HEX_RE.match(hex_part):
                    raise ValueError("Invalid unicode escape in basic string")
                codepoint = int(hex_part, 16)
                if codepoint > 0x10FFFF or 0xD800 <= codepoint <= 0xDFFF:
                    raise ValueError("Invalid unicode scalar value in basic string")
                chars.append(chr(codepoint))
                pos += 1 + width
            else:
                raise ValueError(
                    f"Unsupported escape sequence '\\{esc}' in basic string"
                )
        else:
            chars.append(ch)
            pos += 1
    raise ValueError("Unterminated basic string")


def _parse_literal_string(text: str, pos: int) -> Tuple[str, int]:
    """Parse a TOML literal string (``'...'`` or ``'''...'''``) starting at ``pos``."""
    n = len(text)
    multiline = text.startswith("'''", pos)
    if multiline:
        pos += 3
        if pos < n and text[pos] == "\r" and pos + 1 < n and text[pos + 1] == "\n":
            pos += 2
        elif pos < n and text[pos] == "\n":
            pos += 1
        end = text.find("'''", pos)
        if end == -1:
            raise ValueError("Unterminated multiline literal string")
        end_quotes = end
        while end_quotes < n and text[end_quotes] == "'":
            end_quotes += 1
        run_len = end_quotes - end
        if run_len > 5:
            raise ValueError("Too many consecutive quotes in multiline literal string")
        extra = "'" * (run_len - 3)
        return text[pos:end] + extra, end_quotes

    pos += 1
    start = pos
    while pos < n:
        ch = text[pos]
        if ch == "'":
            return text[start:pos], pos + 1
        if ch in ("\n", "\r"):
            raise ValueError("Unterminated literal string")
        pos += 1
    raise ValueError("Unterminated literal string")


def _parse_toml_string(text: str, pos: int) -> Tuple[str, int]:
    if pos >= len(text):
        raise ValueError("Unexpected end of input while reading string")
    if text[pos] == '"':
        return _parse_basic_string(text, pos)
    if text[pos] == "'":
        return _parse_literal_string(text, pos)
    raise ValueError("Expected quoted TOML string")


def _parse_key(text: str, pos: int) -> Tuple[str, int]:
    """Parse a TOML key (bare, quoted, or dotted) and return ``(key_str, next_pos)``."""
    n = len(text)
    parts: List[str] = []
    while True:
        pos = _skip_ws_and_comments(text, pos, allow_newlines=False)
        if pos >= n:
            raise ValueError("Unexpected end of input while reading key")
        ch = text[pos]
        if ch in ('"', "'"):
            if text.startswith('"""', pos) or text.startswith("'''", pos):
                raise ValueError("Multiline string is not valid as a TOML key")
            part, pos = _parse_toml_string(text, pos)
            parts.append(part)
        else:
            match = _TOML_BARE_KEY_RE.match(text, pos)
            if not match:
                raise ValueError("Invalid TOML key")
            parts.append(match.group(0))
            pos = match.end()
        pos = _skip_ws_and_comments(text, pos, allow_newlines=False)
        if pos < n and text[pos] == ".":
            pos += 1
            continue
        break
    return ".".join(parts), pos


def _parse_toml_int(text: str, pos: int) -> Tuple[int, int]:
    """Parse a top-level TOML decimal integer supporting underscores (e.g. ``65_536``)."""
    n = len(text)
    start = pos
    while pos < n and text[pos] not in (" ", "\t", "\r", "\n", "#"):
        pos += 1
    token = text[start:pos]
    if not token or not _TOML_INT_RE.match(token):
        raise ValueError("Invalid TOML integer value")
    return int(token.replace("_", "")), pos


def _parse_toml_string_array(text: str, pos: int) -> Tuple[List[str], int]:
    """Parse a single- or multi-line TOML array of strings."""
    n = len(text)
    if pos >= n or text[pos] != "[":
        raise ValueError("Expected '[' to start TOML array")
    pos += 1
    items: List[str] = []
    while True:
        pos = _skip_ws_and_comments(text, pos, allow_newlines=True)
        if pos >= n:
            raise ValueError("Unterminated TOML array")
        if text[pos] == "]":
            return items, pos + 1
        item, pos = _parse_toml_string(text, pos)
        items.append(item)
        pos = _skip_ws_and_comments(text, pos, allow_newlines=True)
        if pos >= n:
            raise ValueError("Unterminated TOML array")
        if text[pos] == ",":
            pos += 1
            continue
        if text[pos] == "]":
            return items, pos + 1
        raise ValueError("Expected ',' or ']' in TOML array")


def _skip_toml_value(text: str, pos: int) -> int:
    """Skip an arbitrary TOML value for unrelated top-level keys."""
    n = len(text)
    if pos >= n:
        raise ValueError("Missing TOML value")
    ch = text[pos]
    if ch in ('"', "'"):
        _, pos = _parse_toml_string(text, pos)
        return pos
    if ch == "[":
        depth = 0
        while pos < n:
            pos = _skip_ws_and_comments(text, pos, allow_newlines=True)
            if pos >= n:
                raise ValueError("Unterminated TOML array")
            cur = text[pos]
            if cur in ('"', "'"):
                _, pos = _parse_toml_string(text, pos)
            elif cur == "[":
                depth += 1
                pos += 1
            elif cur == "]":
                depth -= 1
                pos += 1
                if depth == 0:
                    return pos
            else:
                pos += 1
        raise ValueError("Unterminated TOML array")
    if ch == "{":
        depth = 0
        while pos < n:
            cur = text[pos]
            if cur in ("\r", "\n"):
                raise ValueError("Inline TOML table cannot span multiple lines")
            if cur in ('"', "'"):
                _, pos = _parse_toml_string(text, pos)
            elif cur == "{":
                depth += 1
                pos += 1
            elif cur == "}":
                depth -= 1
                pos += 1
                if depth == 0:
                    return pos
            else:
                pos += 1
        raise ValueError("Unterminated inline TOML table")
    start = pos
    while pos < n and text[pos] not in ("\r", "\n", "#"):
        pos += 1
    if not text[start:pos].strip():
        raise ValueError("Missing TOML scalar value")
    return pos


def parse_codex_config_toml_fallback(text: str) -> Dict[str, Any]:
    """Parse top-level Codex project-doc settings without ``tomllib`` (Python 3.9/3.10).

    Reads top-level ``project_doc_max_bytes`` and ``project_doc_fallback_filenames``
    before the first ``[table]`` header. Strips inline ``#`` comments outside strings,
    supports decimal integer underscores (such as ``65_536``), and parses single- or
    multi-line string arrays. Raises :class:`ValueError` on malformed top-level syntax.
    """
    if text.startswith("\ufeff"):
        text = text[1:]
    n = len(text)
    pos = 0
    parsed: Dict[str, Any] = {}

    while pos < n:
        pos = _skip_ws_and_comments(text, pos, allow_newlines=True)
        if pos >= n:
            break
        if text[pos] == "[":
            # Stop before the first [table] or [[array_of_tables]] header, verifying
            # the header line itself is closed with ']' outside quoted strings.
            line_end = text.find("\n", pos)
            header_line = text[pos:] if line_end == -1 else text[pos:line_end]
            scan = 0
            in_quote: Optional[str] = None
            comment_idx = len(header_line)
            while scan < len(header_line):
                c = header_line[scan]
                if in_quote is not None:
                    if in_quote == '"' and c == "\\":
                        scan += 2
                        continue
                    if c == in_quote:
                        in_quote = None
                else:
                    if c in ('"', "'"):
                        in_quote = c
                    elif c == "#":
                        comment_idx = scan
                        break
                scan += 1
            header_stripped = header_line[:comment_idx].strip()
            if header_stripped.startswith("[["):
                if not header_stripped.endswith("]]") or len(header_stripped) <= 4:
                    raise ValueError("Malformed array-of-tables header in TOML")
            elif not header_stripped.endswith("]") or len(header_stripped) <= 2:
                raise ValueError("Malformed table header in TOML")
            break

        key, pos = _parse_key(text, pos)
        pos = _skip_ws_and_comments(text, pos, allow_newlines=False)
        if pos >= n or text[pos] != "=":
            raise ValueError("Expected '=' after TOML key")
        pos += 1
        pos = _skip_ws_and_comments(text, pos, allow_newlines=False)
        if pos >= n or text[pos] in ("\r", "\n", "#"):
            raise ValueError("Missing TOML value")

        if key == "project_doc_max_bytes":
            if key in parsed:
                raise ValueError("Duplicate project_doc_max_bytes key")
            value_int, pos = _parse_toml_int(text, pos)
            parsed[key] = value_int
        elif key == "project_doc_fallback_filenames":
            if key in parsed:
                raise ValueError("Duplicate project_doc_fallback_filenames key")
            value_list, pos = _parse_toml_string_array(text, pos)
            parsed[key] = value_list
        else:
            pos = _skip_toml_value(text, pos)

        pos = _skip_ws_and_comments(text, pos, allow_newlines=False)
        if pos < n:
            if text[pos] == "\r":
                pos += 1
                if pos < n and text[pos] == "\n":
                    pos += 1
            elif text[pos] == "\n":
                pos += 1
            else:
                raise ValueError("Unexpected trailing content on TOML assignment line")

    return parsed


def _parse_codex_config_toml(
    text: str, *, use_fallback: bool = False
) -> Dict[str, Any]:
    """Parse Codex ``config.toml`` using ``tomllib`` on 3.11+ or the stdlib fallback."""
    if not use_fallback and _tomllib is not None:
        loaded = _tomllib.loads(text)
        if not isinstance(loaded, dict):
            raise ValueError("TOML root must be a table")
        return loaded
    return parse_codex_config_toml_fallback(text)


# ---------------------------------------------------------------------------
# Codex configuration resolution and budget evaluation
# ---------------------------------------------------------------------------


def _expand_user_with_home(raw_path: str, home_dir: Path) -> Path:
    """Expand a leading ``~`` against ``home_dir`` without consulting process HOME."""
    if raw_path == "~":
        return home_dir
    if raw_path.startswith("~/") or raw_path.startswith("~\\"):
        return home_dir / raw_path[2:]
    return Path(raw_path)


def _resolve_codex_config(
    directory_chain: Sequence[Path],
    *,
    repo_root: Path,
    home_dir: Path,
    env: Mapping[str, str],
    read_bytes_fn: Callable[[Path], bytes],
    use_fallback_parser: bool = False,
) -> CodexConfigResolution:
    """Resolve Codex ``project_doc_max_bytes`` and ``project_doc_fallback_filenames``.

    Reads user config (``$CODEX_HOME/config.toml`` when ``CODEX_HOME`` is set, otherwise
    ``<home_dir>/.codex/config.toml``) followed by repo-local ``.codex/config.toml`` files
    along ``directory_chain`` so nearer directories override outer and user config.
    """
    codex_home_raw = env.get("CODEX_HOME", "").strip()
    if codex_home_raw:
        user_cfg = _expand_user_with_home(codex_home_raw, home_dir) / "config.toml"
        user_cfg_label = "$CODEX_HOME/config.toml"
    else:
        user_cfg = home_dir / ".codex" / "config.toml"
        user_cfg_label = "$HOME/.codex/config.toml"

    candidates: List[Tuple[Path, str]] = [(user_cfg, user_cfg_label)]
    seen_resolved: set[Path] = {user_cfg.resolve()}
    for directory in directory_chain:
        repo_cfg = directory / ".codex" / "config.toml"
        repo_cfg_resolved = repo_cfg.resolve()
        if repo_cfg_resolved not in seen_resolved:
            seen_resolved.add(repo_cfg_resolved)
            label = _format_display_path(
                repo_cfg, repo_root=repo_root, home_dir=home_dir
            )
            candidates.append((repo_cfg, label))

    effective_limit_bytes: int = CODEX_DEFAULT_MAX_BYTES
    limit_state: str = LIMIT_STATE_ESTIMATED
    limit_source: Optional[str] = None
    fallback_filenames: Tuple[str, ...] = ()
    rejected_fallback_count: int = 0
    consulted: List[str] = []
    notes: List[str] = []

    for cfg_path, cfg_label in candidates:
        try:
            exists = cfg_path.is_file()
        except OSError:
            exists = False
        if not exists:
            continue

        consulted.append(cfg_label)
        try:
            raw_bytes = read_bytes_fn(cfg_path)
        except OSError:
            effective_limit_bytes = CODEX_DEFAULT_MAX_BYTES
            limit_state = LIMIT_STATE_ESTIMATED
            limit_source = None
            notes.append(
                f"Could not read {cfg_label}; using documented Codex default "
                f"({CODEX_DEFAULT_MAX_BYTES} bytes)."
            )
            continue

        try:
            raw_text = raw_bytes.decode("utf-8")
            data = _parse_codex_config_toml(raw_text, use_fallback=use_fallback_parser)
        except (UnicodeDecodeError, ValueError):
            effective_limit_bytes = CODEX_DEFAULT_MAX_BYTES
            limit_state = LIMIT_STATE_ESTIMATED
            limit_source = None
            notes.append(
                f"Malformed TOML in {cfg_label}; using documented Codex default "
                f"({CODEX_DEFAULT_MAX_BYTES} bytes)."
            )
            continue

        if "project_doc_max_bytes" in data:
            raw_limit = data["project_doc_max_bytes"]
            if isinstance(raw_limit, int) and not isinstance(raw_limit, bool):
                if raw_limit <= 0:
                    effective_limit_bytes = 0
                    limit_state = LIMIT_STATE_DISABLED
                    limit_source = cfg_label
                else:
                    effective_limit_bytes = raw_limit
                    limit_state = LIMIT_STATE_VERIFIED
                    limit_source = cfg_label
            else:
                effective_limit_bytes = CODEX_DEFAULT_MAX_BYTES
                limit_state = LIMIT_STATE_ESTIMATED
                limit_source = None
                notes.append(
                    f"Invalid project_doc_max_bytes type in {cfg_label}; using "
                    f"documented Codex default ({CODEX_DEFAULT_MAX_BYTES} bytes)."
                )

        if "project_doc_fallback_filenames" in data:
            raw_fallbacks = data["project_doc_fallback_filenames"]
            if isinstance(raw_fallbacks, list) and all(
                isinstance(entry, str) for entry in raw_fallbacks
            ):
                safe_entries: List[str] = []
                for entry in raw_fallbacks:
                    if is_safe_fallback_filename(entry):
                        if entry not in safe_entries:
                            safe_entries.append(entry)
                    else:
                        rejected_fallback_count += 1
                fallback_filenames = tuple(safe_entries)
            else:
                notes.append(
                    f"Ignored invalid project_doc_fallback_filenames in {cfg_label}."
                )

    if rejected_fallback_count > 0:
        notes.append(
            f"Rejected {rejected_fallback_count} unsafe project_doc_fallback_filenames "
            f"entry(ies) containing path separators, traversal, or absolute prefixes."
        )

    if limit_state == LIMIT_STATE_VERIFIED and limit_source is not None:
        primary_note = (
            f"Configured project_doc_max_bytes={effective_limit_bytes} "
            f"from {limit_source}."
        )
    elif limit_state == LIMIT_STATE_DISABLED and limit_source is not None:
        primary_note = (
            f"Project instruction loading disabled (project_doc_max_bytes <= 0) "
            f"in {limit_source}."
        )
    elif notes:
        primary_note = ""
    else:
        primary_note = (
            f"Using documented Codex default ({CODEX_DEFAULT_MAX_BYTES} bytes); "
            f"no project_doc_max_bytes override configured."
        )

    combined_notes = [n for n in [primary_note, *notes] if n]
    return CodexConfigResolution(
        effective_limit_bytes=effective_limit_bytes,
        limit_state=limit_state,
        limit_source_note=" ".join(combined_notes),
        fallback_filenames=fallback_filenames,
        rejected_fallback_count=rejected_fallback_count,
        config_paths_consulted=tuple(consulted),
    )


def _classify_primary_cause(
    *,
    limit_state: str,
    excess_bytes: int,
    aw_block_bytes: int,
    project_owned_bytes: int,
) -> str:
    """Classify truncation cause into ``none``, ``aw_excess``, ``project_owned``, or ``combined``."""
    if limit_state in (LIMIT_STATE_DISABLED, LIMIT_STATE_UNKNOWN) or excess_bytes <= 0:
        return PRIMARY_CAUSE_NONE
    aw_overage = max(0, aw_block_bytes - AW_TARGET_BLOCK_BYTES)
    if aw_overage >= excess_bytes or (aw_block_bytes > 0 and project_owned_bytes == 0):
        return PRIMARY_CAUSE_AW_EXCESS
    if aw_overage == 0:
        return PRIMARY_CAUSE_PROJECT_OWNED
    return PRIMARY_CAUSE_COMBINED


def _collect_codex_files(
    directory_chain: Sequence[Path],
    *,
    fallback_filenames: Sequence[str],
    repo_root: Path,
    home_dir: Path,
    read_bytes_fn: Callable[[Path], bytes],
) -> Tuple[List[EligibleInstructionFile], List[UnreadableInstructionFile]]:
    """Collect at most one non-empty eligible instruction file per directory in order."""
    candidate_names: List[str] = list(CODEX_PRIMARY_FILENAMES)
    for name in fallback_filenames:
        if is_safe_fallback_filename(name) and name not in candidate_names:
            candidate_names.append(name)

    eligible: List[EligibleInstructionFile] = []
    unreadable: List[UnreadableInstructionFile] = []
    running_offset = 0

    for directory in directory_chain:
        for filename in candidate_names:
            candidate = directory / filename
            try:
                is_file = candidate.is_file()
            except OSError as exc:
                unreadable.append(
                    UnreadableInstructionFile(
                        path=_format_display_path(
                            candidate, repo_root=repo_root, home_dir=home_dir
                        ),
                        error=_format_os_error(
                            exc, home_dir=home_dir, repo_root=repo_root
                        ),
                    )
                )
                break
            if not is_file:
                continue

            try:
                raw_bytes = read_bytes_fn(candidate)
            except OSError as exc:
                unreadable.append(
                    UnreadableInstructionFile(
                        path=_format_display_path(
                            candidate, repo_root=repo_root, home_dir=home_dir
                        ),
                        error=_format_os_error(
                            exc, home_dir=home_dir, repo_root=repo_root
                        ),
                    )
                )
                break

            if len(raw_bytes) == 0:
                # Codex ignores empty (0-byte) files and falls through to the next candidate.
                continue

            (
                file_total,
                file_aw,
                file_project,
                eol_style,
                aw_status,
            ) = measure_raw_instruction_bytes(raw_bytes)
            eligible.append(
                EligibleInstructionFile(
                    path=_format_display_path(
                        candidate, repo_root=repo_root, home_dir=home_dir
                    ),
                    total_bytes=file_total,
                    aw_block_bytes=file_aw,
                    project_owned_bytes=file_project,
                    start_offset=running_offset,
                    end_offset=running_offset + file_total,
                    line_ending_style=eol_style,
                    aw_block_status=aw_status,
                )
            )
            running_offset += file_total
            break

    return eligible, unreadable


def _collect_unknown_host_files(
    directory_chain: Sequence[Path],
    *,
    host: str,
    repo_root: Path,
    home_dir: Path,
    read_bytes_fn: Callable[[Path], bytes],
) -> Tuple[List[EligibleInstructionFile], List[UnreadableInstructionFile]]:
    """Measure present non-empty instruction files for a host without a verified byte cap."""
    candidate_names = _UNKNOWN_HOST_CANDIDATES.get(
        host, _DEFAULT_UNKNOWN_HOST_CANDIDATES
    )
    eligible: List[EligibleInstructionFile] = []
    unreadable: List[UnreadableInstructionFile] = []
    running_offset = 0

    for directory in directory_chain:
        for filename in candidate_names:
            candidate = directory / filename
            try:
                is_file = candidate.is_file()
            except OSError as exc:
                unreadable.append(
                    UnreadableInstructionFile(
                        path=_format_display_path(
                            candidate, repo_root=repo_root, home_dir=home_dir
                        ),
                        error=_format_os_error(
                            exc, home_dir=home_dir, repo_root=repo_root
                        ),
                    )
                )
                continue
            if not is_file:
                continue

            try:
                raw_bytes = read_bytes_fn(candidate)
            except OSError as exc:
                unreadable.append(
                    UnreadableInstructionFile(
                        path=_format_display_path(
                            candidate, repo_root=repo_root, home_dir=home_dir
                        ),
                        error=_format_os_error(
                            exc, home_dir=home_dir, repo_root=repo_root
                        ),
                    )
                )
                continue

            if len(raw_bytes) == 0:
                continue

            (
                file_total,
                file_aw,
                file_project,
                eol_style,
                aw_status,
            ) = measure_raw_instruction_bytes(raw_bytes)
            eligible.append(
                EligibleInstructionFile(
                    path=_format_display_path(
                        candidate, repo_root=repo_root, home_dir=home_dir
                    ),
                    total_bytes=file_total,
                    aw_block_bytes=file_aw,
                    project_owned_bytes=file_project,
                    start_offset=running_offset,
                    end_offset=running_offset + file_total,
                    line_ending_style=eol_style,
                    aw_block_status=aw_status,
                )
            )
            running_offset += file_total

    return eligible, unreadable


def evaluate_instruction_budget(
    repo_root: Path,
    cwd: Optional[Path] = None,
    *,
    host: str = "codex",
    home_dir: Optional[Path] = None,
    env: Optional[Mapping[str, str]] = None,
    read_bytes_fn: Optional[Callable[[Path], bytes]] = None,
    use_fallback_parser: bool = False,
) -> InstructionBudgetResult:
    """Evaluate eligible startup instruction bytes and truncation exposure (read-only).

    Parameters
    ----------
    repo_root:
        Repository root directory used as the base for relative paths and as the default
        working directory when ``cwd`` is omitted.
    cwd:
        Working directory to evaluate. Relative paths are resolved against ``repo_root``.
    host:
        Host identifier (case-insensitive). ``"codex"`` uses verified Codex loading rules;
        any other host is classified as ``limit_state="unknown"`` without inventing a cap.
    home_dir:
        Injectable home directory for isolated configuration resolution and ``$HOME``
        sanitization. Defaults to :meth:`pathlib.Path.home`.
    env:
        Injectable environment mapping for isolated ``CODEX_HOME`` resolution. Defaults
        to :data:`os.environ`.
    read_bytes_fn:
        Optional reader seam ``(Path) -> bytes`` used to read instruction and config files
        (defaults to :meth:`pathlib.Path.read_bytes`).
    use_fallback_parser:
        When True, forces the Python 3.9/3.10 stdlib TOML fallback parser even on
        Python 3.11+.
    """
    resolved_repo_arg = Path(repo_root).resolve()
    if cwd is None:
        resolved_cwd = resolved_repo_arg
    else:
        cwd_path = Path(cwd)
        resolved_cwd = (
            cwd_path.resolve()
            if cwd_path.is_absolute()
            else (resolved_repo_arg / cwd_path).resolve()
        )

    effective_home = (Path.home() if home_dir is None else Path(home_dir)).resolve()
    effective_env: Mapping[str, str] = os.environ if env is None else env
    reader: Callable[[Path], bytes] = (
        (lambda p: p.read_bytes()) if read_bytes_fn is None else read_bytes_fn
    )

    normalized_host = host.strip().lower() or "unknown"
    git_root, directory_chain = discover_directory_chain(resolved_cwd)
    effective_repo_root = git_root if git_root is not None else resolved_repo_arg

    display_repo_root = _format_display_path(
        effective_repo_root,
        repo_root=effective_repo_root,
        home_dir=effective_home,
        prefer_repo_relative=False,
    )
    display_cwd = _format_display_path(
        resolved_cwd,
        repo_root=effective_repo_root,
        home_dir=effective_home,
        prefer_repo_relative=True,
    )

    if normalized_host in VERIFIED_CAP_HOSTS:
        cfg = _resolve_codex_config(
            directory_chain,
            repo_root=effective_repo_root,
            home_dir=effective_home,
            env=effective_env,
            read_bytes_fn=reader,
            use_fallback_parser=use_fallback_parser,
        )
        eligible, unreadable = _collect_codex_files(
            directory_chain,
            fallback_filenames=cfg.fallback_filenames,
            repo_root=effective_repo_root,
            home_dir=effective_home,
            read_bytes_fn=reader,
        )
        effective_limit_bytes: Optional[int] = cfg.effective_limit_bytes
        limit_state = cfg.limit_state
        limit_source_note = cfg.limit_source_note
    else:
        eligible, unreadable = _collect_unknown_host_files(
            directory_chain,
            host=normalized_host,
            repo_root=effective_repo_root,
            home_dir=effective_home,
            read_bytes_fn=reader,
        )
        effective_limit_bytes = None
        limit_state = LIMIT_STATE_UNKNOWN
        limit_source_note = (
            f"Host '{normalized_host}' has no verified documented instruction byte cap; "
            f"reporting measurable instruction bytes only without inventing a threshold."
        )

    total_bytes = sum(item.total_bytes for item in eligible)
    aw_block_bytes = sum(item.aw_block_bytes for item in eligible)
    project_owned_bytes = sum(item.project_owned_bytes for item in eligible)

    first_affected_file: Optional[str] = None
    omitted_later_files: List[str] = []

    if (
        limit_state in (LIMIT_STATE_VERIFIED, LIMIT_STATE_ESTIMATED)
        and effective_limit_bytes is not None
        and effective_limit_bytes > 0
    ):
        excess_bytes = max(0, total_bytes - effective_limit_bytes)
        remaining_bytes: Optional[int] = max(0, effective_limit_bytes - total_bytes)
        if excess_bytes > 0:
            for item in eligible:
                if (
                    first_affected_file is None
                    and item.end_offset > effective_limit_bytes
                ):
                    first_affected_file = item.path
                if item.start_offset >= effective_limit_bytes:
                    omitted_later_files.append(item.path)
    else:
        excess_bytes = 0
        remaining_bytes = None

    primary_cause = _classify_primary_cause(
        limit_state=limit_state,
        excess_bytes=excess_bytes,
        aw_block_bytes=aw_block_bytes,
        project_owned_bytes=project_owned_bytes,
    )

    return InstructionBudgetResult(
        host=normalized_host,
        repo_root=display_repo_root,
        cwd=display_cwd,
        codex_spec_version=CODEX_SPEC_VERSION,
        eligible_files=tuple(eligible),
        unreadable_files=tuple(unreadable),
        total_bytes=total_bytes,
        aw_block_bytes=aw_block_bytes,
        project_owned_bytes=project_owned_bytes,
        effective_limit_bytes=effective_limit_bytes,
        limit_state=limit_state,
        limit_source_note=limit_source_note,
        excess_bytes=excess_bytes,
        remaining_bytes=remaining_bytes,
        first_affected_file=first_affected_file,
        omitted_later_files=tuple(omitted_later_files),
        primary_cause=primary_cause,
    )
