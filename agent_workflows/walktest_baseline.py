"""Repeatable startup instruction baseline measurement and synthetic cutoff fixtures.

Stdlib-only helpers (Python 3.9+) supporting backlog ``40web-nos22`` (R1, A1) and Set
``instrdiscovery``:

- Measure exact UTF-8 byte lengths of an instruction file (``AGENTS.md``) and its
  ``<!-- aw:block -->`` / ``<!-- /aw:block -->`` region using standalone-line marker
  matching identical to :func:`agent_workflows.engine.parse_aw_block`
  (``AwCommentStyle.match_body``) over raw LF/CRLF byte spans.
- Compute per-section byte lengths, SHA-256 digests, marker/separator overhead, and
  ``###`` subsection breakdowns inside ``aw:pointer``.
- Reproduce the 32,768-byte default Codex project-instruction prefix cutoff on both LF
  and CRLF inputs using UTF-8 codepoint-boundary-safe slicing that never raises
  ``UnicodeDecodeError`` when the byte limit lands inside a multi-byte character.
- Capture a read-only, sanitized baseline snapshot of a checkout without modifying the
  repository or reading private/sibling repositories or host config contents.
- Materialize four self-contained synthetic control repositories covering the R1 shapes
  (normal small repo, rules after ``aw:block``, rules before ``aw:block``, and nested
  subproject).
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import inspect
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Optional, Sequence

from agent_workflows import engine, manifest, reporting_contract, versioning

SCHEMA_VERSION = 1
DEFAULT_CODEX_LIMIT_BYTES = 32768
TARGET_AW_BLOCK_BYTES = 8192
VERACLAVIS_SURROUNDING_BYTES = 2213

_DEFAULT_HOST_PROBES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("codex", ("codex", "--version")),
    ("opencode", ("opencode", "--version")),
    ("agy", ("agy", "--version")),
    ("claude", ("claude", "--version")),
    ("gemini", ("gemini", "--version")),
    ("kiro", ("kiro", "--version")),
)

_HOST_CONFIG_HOME_CANDIDATES: tuple[str, ...] = (
    ".codex/config.toml",
    ".codex/AGENTS.md",
    ".codex/AGENTS.override.md",
    ".config/opencode/opencode.json",
    ".config/opencode/AGENTS.md",
    ".claude/CLAUDE.md",
    ".claude/settings.json",
    ".gemini/GEMINI.md",
    ".gemini/antigravity/config.json",
    ".kiro/settings",
)

_ROOT_INSTRUCTION_CANDIDATES: tuple[str, ...] = (
    "AGENTS.md",
    "AGENTS.override.md",
    "CLAUDE.md",
    "GEMINI.md",
)

_SCAN_SKIP_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".aw",
        ".venv",
        "venv",
        "__pycache__",
        "node_modules",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        "dist",
        "build",
    }
)

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


@dataclass(frozen=True)
class _RawLineSpan:
    """One line from raw bytes with exact start/end offsets and line-ending bytes."""

    line_number: int
    start: int
    content_end: int
    end: int
    eol: bytes
    text: str


def _iter_raw_line_spans(data: bytes) -> list[_RawLineSpan]:
    """Split ``data`` into raw line spans preserving exact LF/CRLF byte offsets."""
    if not data:
        return []
    spans: list[_RawLineSpan] = []
    pos = 0
    line_no = 1
    total = len(data)
    while pos < total:
        nl = data.find(b"\n", pos)
        if nl == -1:
            content_end = total
            end = total
            eol = b""
        else:
            if nl > pos and data[nl - 1] == 0x0D:  # '\r'
                content_end = nl - 1
                eol = b"\r\n"
            else:
                content_end = nl
                eol = b"\n"
            end = nl + 1
        text = data[pos:content_end].decode("utf-8", errors="replace")
        spans.append(
            _RawLineSpan(
                line_number=line_no,
                start=pos,
                content_end=content_end,
                end=end,
                eol=eol,
                text=text,
            )
        )
        pos = end
        line_no += 1
    return spans


def _detect_line_ending_style(spans: Sequence[_RawLineSpan]) -> str:
    """Classify line endings across ``spans`` as ``lf``, ``crlf``, ``mixed``, or ``none``."""
    has_lf = any(s.eol == b"\n" for s in spans)
    has_crlf = any(s.eol == b"\r\n" for s in spans)
    if has_lf and has_crlf:
        return "mixed"
    if has_crlf:
        return "crlf"
    if has_lf:
        return "lf"
    return "none"


def to_crlf_bytes(data: bytes) -> bytes:
    """Normalize LF/CRLF bytes to CRLF line endings."""
    return data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")


def to_lf_bytes(data: bytes) -> bytes:
    """Normalize CRLF bytes to LF line endings."""
    return data.replace(b"\r\n", b"\n")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def slice_utf8_prefix(
    data: bytes, limit_bytes: int = DEFAULT_CODEX_LIMIT_BYTES
) -> tuple[bytes, bool]:
    """Slice at most ``limit_bytes`` from ``data`` on a valid UTF-8 codepoint boundary.

    Returns ``(prefix_bytes, split_multibyte_char)`` and never raises ``UnicodeDecodeError``.
    """
    if limit_bytes < 0:
        raise ValueError(f"limit_bytes must be non-negative, got {limit_bytes}")
    if len(data) <= limit_bytes:
        return data, False

    cut = limit_bytes
    split_multibyte = False
    if cut > 0 and (data[cut] & 0xC0) == 0x80:
        split_multibyte = True
        while cut > 0 and (data[cut] & 0xC0) == 0x80:
            cut -= 1

    # Verify the trailing byte sequence is complete UTF-8; if an incomplete leading byte
    # sits right at the end (for example malformed input), trim back safely.
    candidate = data[:cut]
    while candidate:
        try:
            candidate.decode("utf-8")
            break
        except UnicodeDecodeError as exc:
            if exc.end == len(candidate):
                split_multibyte = True
                candidate = candidate[: exc.start]
            else:
                break
    return candidate, split_multibyte


def measure_pointer_subsections(pointer_bytes: bytes) -> dict[str, Any]:
    """Break down ``aw:pointer`` raw bytes into preamble and ``###`` subsections.

    Each item's ``bytes`` spans from its start byte up to the next ``### `` heading
    (or end of ``aw:pointer``), partitioning ``len(pointer_bytes)`` exactly with zero
    overlap and zero gap. ``content_bytes`` excludes trailing blank-line separators.
    """
    spans = _iter_raw_line_spans(pointer_bytes)
    heading_indices = [
        idx for idx, span in enumerate(spans) if span.text.startswith("### ")
    ]

    if not spans:
        return {
            "preamble": {
                "heading": "## Agent workflows (preamble)",
                "bytes": 0,
                "content_bytes": 0,
                "sha256": _sha256_bytes(b""),
            },
            "subsections": [],
            "subsection_count": 0,
        }

    first_h3_start = (
        spans[heading_indices[0]].start if heading_indices else len(pointer_bytes)
    )
    preamble_raw = pointer_bytes[:first_h3_start]
    preamble_trimmed = preamble_raw.rstrip(b"\r\n")
    preamble = {
        "heading": "## Agent workflows (preamble)",
        "bytes": len(preamble_raw),
        "content_bytes": len(preamble_trimmed),
        "sha256": _sha256_bytes(preamble_trimmed),
    }

    subsections: list[dict[str, Any]] = []
    for pos, idx in enumerate(heading_indices):
        start_byte = spans[idx].start
        end_byte = (
            spans[heading_indices[pos + 1]].start
            if pos + 1 < len(heading_indices)
            else len(pointer_bytes)
        )
        chunk_raw = pointer_bytes[start_byte:end_byte]
        chunk_trimmed = chunk_raw.rstrip(b"\r\n")
        heading_line = spans[idx].text
        subsections.append(
            {
                "heading": heading_line[4:].strip(),
                "heading_line": heading_line,
                "bytes": len(chunk_raw),
                "content_bytes": len(chunk_trimmed),
                "sha256": _sha256_bytes(chunk_trimmed),
            }
        )

    return {
        "preamble": preamble,
        "subsections": subsections,
        "subsection_count": len(subsections),
    }


def measure_instruction_bytes(
    data: bytes,
    *,
    style: engine.AwCommentStyle = engine.AW_STYLE_MARKDOWN,
) -> dict[str, Any]:
    """Measure UTF-8 bytes for an instruction file and its ``aw:block`` sections.

    Uses standalone-line marker matching matching :func:`agent_workflows.engine.parse_aw_block`
    (``style.match_body``) over raw byte spans so LF/CRLF offsets stay exact and inline prose
    mentions of ``<!-- /aw:block -->`` never terminate the block early.

    ``aw_block_bytes`` includes both outer comment markers and excludes the line break
    immediately after the closing ``<!-- /aw:block -->`` marker.
    """
    spans = _iter_raw_line_spans(data)
    line_ending_style = _detect_line_ending_style(spans)

    open_idxs = [
        i
        for i, sp in enumerate(spans)
        if style.match_body(sp.text) == engine.AW_BLOCK_OPEN_BODY
    ]
    close_idxs = [
        i
        for i, sp in enumerate(spans)
        if style.match_body(sp.text) == engine.AW_BLOCK_CLOSE_BODY
    ]

    result: dict[str, Any] = {
        "total_bytes": len(data),
        "line_count": len(spans),
        "line_ending_style": line_ending_style,
        "status": "missing",
        "status_detail": "",
        "found": False,
        "unclosed": False,
        "ambiguous": False,
        "open_marker_count": len(open_idxs),
        "close_marker_count": len(close_idxs),
        "block_start_byte": None,
        "block_end_byte": None,
        "block_open_line": None,
        "block_close_line": None,
        "aw_block_bytes": None,
        "before_block_bytes": len(data),
        "after_block_bytes": 0,
        "user_bytes_outside_block": len(data),
        "marker_overhead_bytes": None,
        "marker_overhead_vs_contract_text_bytes": None,
        "sections": {},
        "pointer_preamble": None,
        "pointer_subsections": [],
        "pointer_subsection_count": 0,
        "exceeds_default_codex_limit": len(data) > DEFAULT_CODEX_LIMIT_BYTES,
        "aw_block_exceeds_default_codex_limit": False,
    }

    if not open_idxs and not close_idxs:
        result["status"] = "missing"
        result["status_detail"] = "No standalone aw:block open or close markers found."
        return result

    if not open_idxs and close_idxs:
        result["status"] = "ambiguous"
        result["ambiguous"] = True
        result["status_detail"] = (
            "Standalone /aw:block closing marker found without an opening aw:block marker."
        )
        return result

    if len(open_idxs) > 1 or len(close_idxs) > 1:
        result["status"] = "ambiguous"
        result["found"] = True
        result["ambiguous"] = True
        result["block_open_line"] = spans[open_idxs[0]].line_number
        result["status_detail"] = (
            f"Multiple standalone aw:block markers detected "
            f"(open={len(open_idxs)}, close={len(close_idxs)})."
        )
        return result

    open_i = open_idxs[0]
    if not close_idxs:
        result["status"] = "unclosed"
        result["found"] = True
        result["unclosed"] = True
        result["block_open_line"] = spans[open_i].line_number
        result["block_start_byte"] = spans[open_i].start
        result["before_block_bytes"] = spans[open_i].start
        result["user_bytes_outside_block"] = spans[open_i].start
        result["status_detail"] = (
            "Opening aw:block marker has no standalone /aw:block closing marker."
        )
        return result

    close_i = close_idxs[0]
    if close_i < open_i:
        result["status"] = "ambiguous"
        result["found"] = True
        result["ambiguous"] = True
        result["block_open_line"] = spans[open_i].line_number
        result["block_close_line"] = spans[close_i].line_number
        result["status_detail"] = (
            "Standalone /aw:block closing marker appears before opening aw:block marker."
        )
        return result

    open_span = spans[open_i]
    close_span = spans[close_i]
    block_start_byte = open_span.start
    block_end_byte = close_span.content_end
    aw_block_bytes = block_end_byte - block_start_byte
    before_block_bytes = open_span.start
    after_block_bytes = len(data) - close_span.end
    user_bytes_outside_block = len(data) - aw_block_bytes

    # Identify aw:<slug> sections strictly between open_i and close_i.
    section_markers: list[tuple[int, str]] = []
    for idx in range(open_i + 1, close_i):
        body = style.match_body(spans[idx].text)
        if (
            body is not None
            and body.startswith("aw:")
            and body != engine.AW_BLOCK_CLOSE_BODY
        ):
            slug = body[len("aw:") :].strip()
            section_markers.append((idx, slug))

    sections: dict[str, dict[str, Any]] = {}
    section_body_sum = 0
    for pos, (marker_idx, slug) in enumerate(section_markers):
        next_idx = (
            section_markers[pos + 1][0] if pos + 1 < len(section_markers) else close_i
        )
        body_start_idx = marker_idx + 1
        body_end_idx = next_idx - 1
        if body_start_idx <= body_end_idx:
            body_start_byte = spans[body_start_idx].start
            body_end_byte = spans[body_end_idx].content_end
            body_bytes = data[body_start_byte:body_end_byte]
        else:
            body_start_byte = spans[marker_idx].end
            body_end_byte = body_start_byte
            body_bytes = b""

        body_text_lf = to_lf_bytes(body_bytes).decode("utf-8", errors="replace")
        sections[slug] = {
            "slug": slug,
            "marker_line": spans[marker_idx].line_number,
            "start_byte": body_start_byte,
            "end_byte": body_end_byte,
            "bytes": len(body_bytes),
            "sha256": _sha256_bytes(body_bytes),
            "sha256_lf": _sha256_bytes(to_lf_bytes(body_bytes)),
            "manifest_hash": manifest.hash_content(body_text_lf),
        }
        section_body_sum += len(body_bytes)

    marker_overhead = aw_block_bytes - section_body_sum
    contract_bytes_len = len(reporting_contract.contract_text().encode("utf-8"))
    marker_overhead_vs_contract: Optional[int] = None
    if engine.AW_POINTER_SLUG in sections and engine.AW_REPORTING_SLUG in sections:
        if line_ending_style == "crlf":
            contract_bytes_len_eff = len(
                to_crlf_bytes(reporting_contract.contract_text().encode("utf-8"))
            )
        else:
            contract_bytes_len_eff = contract_bytes_len
        marker_overhead_vs_contract = (
            aw_block_bytes
            - sections[engine.AW_POINTER_SLUG]["bytes"]
            - contract_bytes_len_eff
        )

    pointer_breakdown: Optional[dict[str, Any]] = None
    if engine.AW_POINTER_SLUG in sections:
        p_sec = sections[engine.AW_POINTER_SLUG]
        pointer_raw = data[p_sec["start_byte"] : p_sec["end_byte"]]
        pointer_breakdown = measure_pointer_subsections(pointer_raw)

    result.update(
        {
            "status": "ok",
            "status_detail": "Well-formed standalone aw:block measured.",
            "found": True,
            "unclosed": False,
            "ambiguous": False,
            "block_start_byte": block_start_byte,
            "block_end_byte": block_end_byte,
            "block_open_line": open_span.line_number,
            "block_close_line": close_span.line_number,
            "aw_block_bytes": aw_block_bytes,
            "before_block_bytes": before_block_bytes,
            "after_block_bytes": after_block_bytes,
            "user_bytes_outside_block": user_bytes_outside_block,
            "marker_overhead_bytes": marker_overhead,
            "marker_overhead_vs_contract_text_bytes": marker_overhead_vs_contract,
            "sections": sections,
            "pointer_preamble": (
                pointer_breakdown["preamble"] if pointer_breakdown is not None else None
            ),
            "pointer_subsections": (
                pointer_breakdown["subsections"]
                if pointer_breakdown is not None
                else []
            ),
            "pointer_subsection_count": (
                pointer_breakdown["subsection_count"]
                if pointer_breakdown is not None
                else 0
            ),
            "aw_block_exceeds_default_codex_limit": aw_block_bytes
            > DEFAULT_CODEX_LIMIT_BYTES,
        }
    )
    return result


def measure_instruction_file(
    path: Path,
    *,
    style: engine.AwCommentStyle = engine.AW_STYLE_MARKDOWN,
) -> dict[str, Any]:
    """Read raw UTF-8 bytes from ``path`` and return :func:`measure_instruction_bytes`."""
    return measure_instruction_bytes(path.read_bytes(), style=style)


def measure_cutoff(
    data: bytes,
    *,
    limit_bytes: int = DEFAULT_CODEX_LIMIT_BYTES,
    style: engine.AwCommentStyle = engine.AW_STYLE_MARKDOWN,
) -> dict[str, Any]:
    """Reproduce prefix truncation at ``limit_bytes`` on raw UTF-8 bytes.

    Slices safely on UTF-8 codepoint boundaries and reports the last visible line,
    last visible heading, first omitted fragment, first omitted marker or heading,
    and first omitted project heading after ``<!-- /aw:block -->``.
    """
    block_info = measure_instruction_bytes(data, style=style)
    spans = _iter_raw_line_spans(data)
    prefix_bytes, split_multibyte = slice_utf8_prefix(data, limit_bytes)
    visible_bytes = len(prefix_bytes)
    omitted_bytes = len(data) - visible_bytes
    truncated = len(data) > limit_bytes

    visible_text = prefix_bytes.decode("utf-8", errors="replace")
    omitted_text = data[visible_bytes:].decode("utf-8", errors="replace")

    visible_spans = _iter_raw_line_spans(prefix_bytes)
    last_visible_line_number = visible_spans[-1].line_number if visible_spans else 0
    last_visible_line = visible_spans[-1].text if visible_spans else ""

    last_visible_heading: Optional[str] = None
    for sp in visible_spans:
        if _HEADING_RE.match(sp.text):
            last_visible_heading = sp.text

    block_end_byte = block_info.get("block_end_byte")
    block_start_byte = block_info.get("block_start_byte")
    truncated_inside_aw_block: Optional[bool] = None
    if isinstance(block_start_byte, int) and isinstance(block_end_byte, int):
        truncated_inside_aw_block = truncated and (
            block_start_byte < visible_bytes < block_end_byte
        )

    first_omitted_fragment: Optional[str] = None
    first_omitted_marker: Optional[str] = None
    first_omitted_heading: Optional[str] = None
    first_omitted_project_heading: Optional[str] = None
    omitted_headings: list[str] = []
    omitted_sections: list[str] = []

    if truncated:
        omitted_lines = omitted_text.splitlines()
        for ln in omitted_lines:
            if ln.strip():
                first_omitted_fragment = ln[:160]
                break

        for sp in spans:
            if sp.start >= visible_bytes:
                marker_body = style.match_body(sp.text)
                if marker_body is not None and first_omitted_marker is None:
                    first_omitted_marker = sp.text.strip()
                if _HEADING_RE.match(sp.text):
                    omitted_headings.append(sp.text)
                    if first_omitted_heading is None:
                        first_omitted_heading = sp.text
                    if (
                        isinstance(block_end_byte, int)
                        and sp.start > block_end_byte
                        and first_omitted_project_heading is None
                    ):
                        first_omitted_project_heading = sp.text

        sections_map = block_info.get("sections") or {}
        if isinstance(sections_map, dict):
            for slug, sec in sections_map.items():
                end_b = sec.get("end_byte")
                if isinstance(end_b, int) and end_b > visible_bytes:
                    omitted_sections.append(slug)

    return {
        "limit_bytes": limit_bytes,
        "total_bytes": len(data),
        "line_ending_style": block_info["line_ending_style"],
        "truncated": truncated,
        "visible_bytes": visible_bytes,
        "omitted_bytes": omitted_bytes,
        "excess_bytes": max(0, len(data) - limit_bytes),
        "remaining_bytes": max(0, limit_bytes - len(data)),
        "split_multibyte_char": split_multibyte,
        "last_visible_line_number": last_visible_line_number,
        "last_visible_line": last_visible_line,
        "last_visible_heading": last_visible_heading,
        "truncated_inside_aw_block": truncated_inside_aw_block,
        "first_omitted_fragment": first_omitted_fragment,
        "first_omitted_marker": first_omitted_marker,
        "first_omitted_heading": first_omitted_heading,
        "first_omitted_project_heading": first_omitted_project_heading,
        "omitted_headings": omitted_headings,
        "omitted_sections": omitted_sections,
        "visible_text_ends_with_newline": visible_text.endswith("\n"),
    }


def sanitize_local_text(
    text: str,
    *,
    home_dir: Optional[Path] = None,
    repo_root: Optional[Path] = None,
) -> str:
    """Replace machine-local home and repository paths with portable tokens."""
    out = text
    if repo_root is not None:
        for candidate in {str(repo_root), str(repo_root.resolve())}:
            if candidate and candidate != "/":
                out = out.replace(candidate, ".")
    if home_dir is not None:
        for candidate in {str(home_dir), str(home_dir.resolve())}:
            if candidate and candidate != "/":
                out = out.replace(candidate, "$HOME")
    return out


def probe_host_versions(
    *,
    env: Optional[Mapping[str, str]] = None,
    home_dir: Optional[Path] = None,
    repo_root: Optional[Path] = None,
    timeout_seconds: float = 3.0,
) -> dict[str, dict[str, Any]]:
    """Probe installed host CLI versions with fixed argv lists and ``shell=False``.

    Never raises on absent binaries, non-zero exit codes, or timeouts.
    """
    probe_env = dict(os.environ if env is None else env)
    search_path = probe_env.get("PATH", "")
    results: dict[str, dict[str, Any]] = {}

    for host, argv in _DEFAULT_HOST_PROBES:
        exe = shutil.which(argv[0], path=search_path)
        if not exe:
            results[host] = {
                "available": False,
                "status": "not_found",
                "version": None,
                "exit_code": None,
            }
            continue
        try:
            proc = subprocess.run(
                [exe, *argv[1:]],
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                shell=False,
                env=probe_env,
                check=False,
            )
        except subprocess.TimeoutExpired:
            results[host] = {
                "available": True,
                "status": "timeout",
                "version": None,
                "exit_code": None,
            }
            continue
        except OSError:
            results[host] = {
                "available": False,
                "status": "error",
                "version": None,
                "exit_code": None,
            }
            continue

        raw_out = (proc.stdout or proc.stderr or "").strip()
        first_line = next((ln.strip() for ln in raw_out.splitlines() if ln.strip()), "")
        sanitized = sanitize_local_text(
            first_line, home_dir=home_dir, repo_root=repo_root
        )
        results[host] = {
            "available": True,
            "status": "ok" if proc.returncode == 0 else "error",
            "version": sanitized or None,
            "exit_code": proc.returncode,
        }
    return results


def _git_head_commit(repo_root: Path) -> str:
    try:
        proc = subprocess.run(
            ["git", "--no-optional-locks", "rev-parse", "HEAD"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=5.0,
            shell=False,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    if proc.returncode == 0 and proc.stdout.strip():
        return proc.stdout.strip()
    return "unknown"


def _discover_instruction_paths(repo_root: Path) -> dict[str, Any]:
    """Inventory root and nested instruction files inside ``repo_root`` (read-only)."""
    root_agents_file = engine.resolve_agents_file(repo_root)
    root_files = [
        name for name in _ROOT_INSTRUCTION_CANDIDATES if (repo_root / name).is_file()
    ]
    if root_agents_file not in root_files and (repo_root / root_agents_file).is_file():
        root_files.insert(0, root_agents_file)

    target_names = set(_ROOT_INSTRUCTION_CANDIDATES)
    nested_files: list[str] = []
    for dirpath, dirnames, filenames in os.walk(repo_root):
        dirnames[:] = sorted(d for d in dirnames if d not in _SCAN_SKIP_DIRS)
        rel_dir = Path(dirpath).relative_to(repo_root)
        if rel_dir == Path("."):
            continue
        for fname in sorted(filenames):
            if fname in target_names:
                nested_files.append((rel_dir / fname).as_posix())

    quickstart_files = [
        rel
        for rel in (".aw/AGENT_QUICKSTART.md", ".aw/QUICKSTART.md")
        if (repo_root / rel).is_file()
    ]

    return {
        "root_agents_file": root_agents_file,
        "root_files": sorted(set(root_files)),
        "nested_files": sorted(nested_files),
        "native_agent_files": list(engine.NATIVE_AGENT_FILES),
        "command_shim_dirs": list(engine.COMMAND_SHIM_DIRS),
        "skills_dir": ".agents/skills",
        "quickstart_files": quickstart_files,
    }


def _discover_host_config_paths(
    repo_root: Path,
    *,
    home_dir: Optional[Path] = None,
) -> dict[str, Any]:
    """Record existence of standard host config paths without reading private contents."""
    resolved_home = home_dir if home_dir is not None else Path.home()
    home_entries: list[dict[str, Any]] = []
    for rel in _HOST_CONFIG_HOME_CANDIDATES:
        candidate = resolved_home / rel
        if candidate.is_file():
            kind = "file"
            exists = True
        elif candidate.is_dir():
            kind = "dir"
            exists = True
        else:
            kind = "absent"
            exists = False
        home_entries.append(
            {
                "path": f"$HOME/{rel}",
                "exists": exists,
                "kind": kind,
                "contents_read": False,
            }
        )

    repo_entries: list[dict[str, Any]] = []
    for rel in (
        ".aw/config/project.json",
        ".aw/config/config.json",
        ".aw/system/managed-sections.json",
    ):
        candidate = repo_root / rel
        repo_entries.append(
            {
                "path": rel,
                "exists": candidate.is_file(),
                "kind": "file" if candidate.is_file() else "absent",
            }
        )

    return {
        "home_config_paths": home_entries,
        "repo_config_paths": repo_entries,
    }


def _read_install_options(repo_root: Path) -> dict[str, Any]:
    """Record ``engine.install_into_repo`` defaults and repo layout summary."""
    sig = inspect.signature(engine.install_into_repo)
    defaults: dict[str, Any] = {}
    for name, param in sig.parameters.items():
        if name in ("repo_root", "source_root"):
            continue
        if param.default is not inspect.Parameter.empty:
            defaults[name] = param.default

    repo_config_summary: dict[str, Any] = {
        "resolved_target_layout": engine.resolve_target_layout(repo_root),
    }
    proj_path = repo_root / ".aw" / "config" / "project.json"
    if proj_path.is_file():
        try:
            proj = json.loads(proj_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            proj = {}
        if isinstance(proj, dict):
            for key in (
                "preset",
                "role",
                "delivery_mode",
                "records_backend",
                "enabled_hosts",
            ):
                if key in proj:
                    repo_config_summary[key] = proj[key]

    return {
        "install_into_repo_defaults": defaults,
        "repo_config_summary": repo_config_summary,
    }


def capture_managed_block_record(
    target_layout: str,
    *,
    records_backend: Optional[str] = None,
) -> dict[str, Any]:
    """Render and measure ``engine.agents_managed_block`` for one layout/backend."""
    rendered_with_nl = engine.agents_managed_block(
        target_layout=target_layout, records_backend=records_backend
    )
    block_text = (
        rendered_with_nl[:-1] if rendered_with_nl.endswith("\n") else rendered_with_nl
    )
    block_bytes_lf = block_text.encode("utf-8")
    block_bytes_crlf = to_crlf_bytes(block_bytes_lf)
    parsed_measure = measure_instruction_bytes(block_bytes_lf)

    sections_raw = engine.agents_managed_sections(
        target_layout=target_layout, records_backend=records_backend
    )
    sections_dict: dict[str, dict[str, Any]] = {}
    for sec in sections_raw:
        body_bytes = sec.body.encode("utf-8")
        sections_dict[sec.slug] = {
            "slug": sec.slug,
            "body": sec.body,
            "bytes": len(body_bytes),
            "bytes_crlf": len(to_crlf_bytes(body_bytes)),
            "sha256": _sha256_bytes(body_bytes),
            "manifest_hash": manifest.hash_content(sec.body),
        }

    return {
        "target_layout": target_layout,
        "records_backend": records_backend or "repository",
        "block": block_text,
        "block_bytes": len(block_bytes_lf),
        "block_bytes_crlf": len(block_bytes_crlf),
        "block_sha256": _sha256_bytes(block_bytes_lf),
        "marker_overhead_bytes": parsed_measure["marker_overhead_bytes"],
        "marker_overhead_vs_contract_text_bytes": parsed_measure[
            "marker_overhead_vs_contract_text_bytes"
        ],
        "reporting_contract_text_bytes": len(
            reporting_contract.contract_text().encode("utf-8")
        ),
        "sections": sections_dict,
        "pointer_preamble": parsed_measure["pointer_preamble"],
        "pointer_subsections": parsed_measure["pointer_subsections"],
        "subsection_count": parsed_measure["pointer_subsection_count"],
    }


def _resolve_install_source_root(repo_root: Path) -> Path:
    if (repo_root / ".aw" / "system" / "workflows" / "index.md").is_file() or (
        repo_root / ".agents" / "workflows" / "index.md"
    ).is_file():
        return engine.resolve_source_root(repo_root)
    return engine.resolve_source_root(None)


def _measure_fresh_install(repo_root: Path) -> dict[str, Any]:
    """Run ``engine.install_into_repo`` in an isolated temp dir and measure ``AGENTS.md``."""
    source_root = _resolve_install_source_root(repo_root)
    with tempfile.TemporaryDirectory(prefix="aw-baseline-fresh-") as td:
        tmp_repo = Path(td) / "target"
        tmp_repo.mkdir(parents=True, exist_ok=True)
        with contextlib.redirect_stdout(io.StringIO()):
            engine.install_into_repo(
                tmp_repo,
                source_root,
                yes=True,
                no_color=True,
                target_layout="aw",
                register=False,
            )
        agents_bytes_lf = to_lf_bytes((tmp_repo / "AGENTS.md").read_bytes())
        agents_bytes_crlf = to_crlf_bytes(agents_bytes_lf)
        return {
            "lf": measure_instruction_bytes(agents_bytes_lf),
            "crlf": measure_instruction_bytes(agents_bytes_crlf),
            "cutoff_lf": measure_cutoff(agents_bytes_lf),
            "cutoff_crlf": measure_cutoff(agents_bytes_crlf),
        }


# ---------------------------------------------------------------------------
# Synthetic R1 control repository fixture builders
# ---------------------------------------------------------------------------


def _default_managed_block_no_nl() -> str:
    rendered = engine.agents_managed_block(target_layout="aw")
    return rendered[:-1] if rendered.endswith("\n") else rendered


def _normalize_aw_block(aw_block: Optional[str]) -> str:
    raw = _default_managed_block_no_nl() if aw_block is None else aw_block
    return raw.replace("\r\n", "\n").rstrip("\n")


def _write_text_with_eol(path: Path, text_lf: str, line_ending: str) -> bytes:
    if line_ending not in ("\n", "\r\n"):
        raise ValueError(f"Unsupported line_ending: {line_ending!r}")
    normalized = text_lf.replace("\r\n", "\n")
    raw = normalized.encode("utf-8")
    if line_ending == "\r\n":
        raw = to_crlf_bytes(raw)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return raw


def _build_veraclavis_equivalent_user_rules() -> str:
    """Return deterministic synthetic project rules calibrated to 2,213 surrounding bytes.

    Total user-owned bytes surrounding ``aw:block`` in ``rules_after_block`` equal
    ``VERACLAVIS_SURROUNDING_BYTES`` (2,213 bytes under LF: ``# AGENTS\\n\\n`` [10 bytes]
    + ``\\n\\n`` separator [2 bytes] + rules body + trailing ``\\n`` [1 byte] = 2,213 bytes),
    reproducing the historical VeraClavis ordering and byte profile without accessing any
    private repository.
    """
    prefix_and_sep_bytes = len("# AGENTS\n\n".encode("utf-8")) + len(
        "\n\n".encode("utf-8")
    )
    trailing_nl_bytes = 1
    target_body_bytes = (
        VERACLAVIS_SURROUNDING_BYTES - prefix_and_sep_bytes - trailing_nl_bytes
    )

    base_rules = (
        "## Repository test suites\n\n"
        "Run the complete synthetic verification suite before marking any change complete:\n\n"
        "```sh\n"
        "python3 -m pytest tests/unit tests/integration --strict-markers\n"
        "```\n\n"
        "Do not substitute a single smoke test for the repository verification suite. "
        "Record exact command output and exit code in the task summary.\n\n"
        "## Worktree and build prerequisites\n\n"
        "- Create an isolated git worktree before editing tracked source files.\n"
        "- Keep the primary main checkout clean so concurrent verification jobs never collide.\n"
        "- Regenerate schema manifests with `python3 tools/check_schemas.py --verify` after "
        "changing any serialized fixture or parser rule.\n"
        "- Never commit temporary build directories, local environment overrides, or generated "
        "coverage databases.\n\n"
        "## Local code style and review boundaries\n\n"
        "- Keep runtime modules compatible with Python 3.9 and free of undeclared third-party "
        "dependencies.\n"
        "- Preserve existing public CLI flags and machine-readable JSON field names unless a "
        "reviewed migration plan authorizes a breaking change.\n"
        "- Keep user-facing error messages specific: name the invalid path, the violated "
        "contract, and the command to recover.\n"
        "- Treat review requests as read-only unless explicit implementation approval is recorded.\n\n"
        "## Release preparation checklist\n\n"
        "- Verify clean working tree, passing full suite, and up-to-date changelog entries "
        "before proposing a release candidate.\n"
        "- Never create git tags, publish packages, or push to remotes without explicit human "
        "authorization in the current session.\n"
        "- Archive benchmark baselines and fixture checksums alongside release verification notes.\n\n"
        "## Synthetic profile calibration note\n\n"
        "This synthetic project prose matches the historical 2,213-byte surrounding user-text "
        "profile observed on the rules-after-block reference layout so automated tests can "
        "reproduce the 32,768-byte startup truncation boundary without reading private repos."
    )

    body_bytes = len(base_rules.encode("utf-8"))
    if body_bytes > target_body_bytes:
        raise ValueError(
            f"Base synthetic rules exceed target {target_body_bytes} bytes ({body_bytes})"
        )
    padding_needed = target_body_bytes - body_bytes
    if padding_needed > 0:
        header = "\n- Additional local policy note: "
        if padding_needed <= len(header):
            base_rules = base_rules + (" " * padding_needed)
        else:
            fill_len = padding_needed - len(header)
            unit = "verify deterministic fixtures before merge; "
            repeated = (unit * ((fill_len // len(unit)) + 2))[:fill_len]
            if repeated.endswith(" "):
                repeated = repeated[:-1] + "."
            base_rules = base_rules + header + repeated
    assert len(base_rules.encode("utf-8")) == target_body_bytes
    return base_rules


def build_synthetic_normal_small_repo(
    dest: Path,
    *,
    aw_block: Optional[str] = None,
    line_ending: str = "\n",
) -> dict[str, Any]:
    """Materialize shape (a): a normal small repository with minimal user text."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    block = _normalize_aw_block(aw_block)
    agents_text = (
        "# AGENTS\n\n"
        f"{block}\n\n"
        "## Project commands\n\n"
        "Run `python3 -m pytest` to verify changes.\n"
    )
    agents_path = dest / "AGENTS.md"
    raw = _write_text_with_eol(agents_path, agents_text, line_ending)
    _write_text_with_eol(
        dest / "README.md",
        "# Synthetic Small Repo\n\nMinimal control repository.\n",
        line_ending,
    )
    return {
        "profile": "normal_small",
        "files": ["AGENTS.md", "README.md"],
        "agents_md_measurements": measure_instruction_bytes(raw),
        "cutoff": measure_cutoff(raw),
    }


def build_synthetic_rules_after_block_repo(
    dest: Path,
    *,
    aw_block: Optional[str] = None,
    line_ending: str = "\n",
) -> dict[str, Any]:
    """Materialize shape (b): project rules placed AFTER ``aw:block`` (~2,213 user bytes)."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    block = _normalize_aw_block(aw_block)
    rules = _build_veraclavis_equivalent_user_rules()
    agents_text = f"# AGENTS\n\n{block}\n\n{rules}\n"
    agents_path = dest / "AGENTS.md"
    raw = _write_text_with_eol(agents_path, agents_text, line_ending)
    _write_text_with_eol(
        dest / "README.md",
        "# Synthetic Rules-After-Block Repo\n\nMatches the historical 2,213-byte user profile.\n",
        line_ending,
    )
    return {
        "profile": "rules_after_block",
        "files": ["AGENTS.md", "README.md"],
        "agents_md_measurements": measure_instruction_bytes(raw),
        "cutoff": measure_cutoff(raw),
    }


def build_synthetic_rules_before_block_repo(
    dest: Path,
    *,
    aw_block: Optional[str] = None,
    line_ending: str = "\n",
) -> dict[str, Any]:
    """Materialize shape (c): project rules placed BEFORE ``aw:block``."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    block = _normalize_aw_block(aw_block)
    rules = _build_veraclavis_equivalent_user_rules()
    agents_text = f"# AGENTS\n\n{rules}\n\n{block}\n"
    agents_path = dest / "AGENTS.md"
    raw = _write_text_with_eol(agents_path, agents_text, line_ending)
    _write_text_with_eol(
        dest / "README.md",
        "# Synthetic Rules-Before-Block Repo\n\nProject rules precede aw:block.\n",
        line_ending,
    )
    return {
        "profile": "rules_before_block",
        "files": ["AGENTS.md", "README.md"],
        "agents_md_measurements": measure_instruction_bytes(raw),
        "cutoff": measure_cutoff(raw),
    }


def build_synthetic_nested_subproject_repo(
    dest: Path,
    *,
    aw_block: Optional[str] = None,
    line_ending: str = "\n",
) -> dict[str, Any]:
    """Materialize shape (d): nested subproject with root and subproject ``AGENTS.md``."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    block = _normalize_aw_block(aw_block)
    root_text = (
        "# AGENTS\n\n"
        f"{block}\n\n"
        "## Root repository build and test rules\n\n"
        "Run `python3 -m pytest tests/root` for root package verification.\n"
    )
    sub_rel = "subprojects/service_a/AGENTS.md"
    sub_text = (
        "# Service A Subproject Rules\n\n"
        "## Subproject test command\n\n"
        "Run `python3 -m pytest subprojects/service_a/tests -k service_a` before finishing.\n"
        "Do not run root-only integration tests as a substitute for Service A checks.\n"
    )
    root_raw = _write_text_with_eol(dest / "AGENTS.md", root_text, line_ending)
    sub_raw = _write_text_with_eol(dest / sub_rel, sub_text, line_ending)
    _write_text_with_eol(
        dest / "README.md",
        "# Synthetic Nested Subproject Repo\n\nContains root and nested AGENTS.md files.\n",
        line_ending,
    )
    return {
        "profile": "nested_subproject",
        "files": ["AGENTS.md", "README.md", sub_rel],
        "agents_md_measurements": measure_instruction_bytes(root_raw),
        "cutoff": measure_cutoff(root_raw),
        "subproject_agents_file": sub_rel,
        "subproject_agents_bytes": len(sub_raw),
        "subproject_measurements": measure_instruction_bytes(sub_raw),
    }


def materialize_all_synthetic_fixtures(
    dest_root: Path,
    *,
    aw_block: Optional[str] = None,
    line_ending: str = "\n",
) -> dict[str, dict[str, Any]]:
    """Materialize all four R1 synthetic control repository shapes under ``dest_root``."""
    dest_root = Path(dest_root)
    return {
        "normal_small": build_synthetic_normal_small_repo(
            dest_root / "normal_small", aw_block=aw_block, line_ending=line_ending
        ),
        "rules_after_block": build_synthetic_rules_after_block_repo(
            dest_root / "rules_after_block", aw_block=aw_block, line_ending=line_ending
        ),
        "rules_before_block": build_synthetic_rules_before_block_repo(
            dest_root / "rules_before_block", aw_block=aw_block, line_ending=line_ending
        ),
        "nested_subproject": build_synthetic_nested_subproject_repo(
            dest_root / "nested_subproject", aw_block=aw_block, line_ending=line_ending
        ),
    }


def capture_baseline_snapshot(
    repo_root: Path,
    *,
    probe_hosts: bool = True,
    env: Optional[Mapping[str, str]] = None,
    home_dir: Optional[Path] = None,
) -> dict[str, Any]:
    """Capture a read-only, sanitized startup instruction baseline for ``repo_root``.

    Never mutates ``repo_root``, never reads private or sibling repositories outside
    ``repo_root``, and never reads host configuration file contents.
    """
    repo_root = Path(repo_root).resolve()
    resolved_home = (
        home_dir
        if home_dir is not None
        else (Path(env["HOME"]) if env is not None and env.get("HOME") else Path.home())
    )

    if probe_hosts:
        host_versions = probe_host_versions(
            env=env, home_dir=resolved_home, repo_root=repo_root
        )
    else:
        host_versions = {
            host: {
                "available": False,
                "status": "skipped",
                "version": None,
                "exit_code": None,
            }
            for host, _ in _DEFAULT_HOST_PROBES
        }

    instruction_paths = _discover_instruction_paths(repo_root)
    root_agents_path = repo_root / instruction_paths["root_agents_file"]
    if root_agents_path.is_file():
        agents_raw = root_agents_path.read_bytes()
    else:
        agents_raw = b""
    agents_lf = to_lf_bytes(agents_raw)
    agents_crlf = to_crlf_bytes(agents_lf)

    agents_md_measurements = {
        "path": instruction_paths["root_agents_file"],
        "exists": root_agents_path.is_file(),
        "raw": measure_instruction_bytes(agents_raw),
        "lf": measure_instruction_bytes(agents_lf),
        "crlf": measure_instruction_bytes(agents_crlf),
    }

    managed_blocks = {
        "aw": capture_managed_block_record("aw"),
        "aw_companion": capture_managed_block_record("aw", records_backend="companion"),
        "legacy": capture_managed_block_record("legacy"),
    }

    installed_fresh = _measure_fresh_install(repo_root)

    with tempfile.TemporaryDirectory(prefix="aw-baseline-synth-") as td:
        synth_root = Path(td)
        aw_block_str = managed_blocks["aw"]["block"]
        synthetic_lf = materialize_all_synthetic_fixtures(
            synth_root / "lf", aw_block=aw_block_str, line_ending="\n"
        )
        synthetic_crlf = materialize_all_synthetic_fixtures(
            synth_root / "crlf", aw_block=aw_block_str, line_ending="\r\n"
        )

    synthetic_profiles: dict[str, Any] = {}
    for name in synthetic_lf:
        synthetic_profiles[name] = {
            "files": synthetic_lf[name]["files"],
            "lf": {
                "agents_md_measurements": synthetic_lf[name]["agents_md_measurements"],
                "cutoff": synthetic_lf[name]["cutoff"],
            },
            "crlf": {
                "agents_md_measurements": synthetic_crlf[name][
                    "agents_md_measurements"
                ],
                "cutoff": synthetic_crlf[name]["cutoff"],
            },
        }
        if "subproject_agents_file" in synthetic_lf[name]:
            synthetic_profiles[name]["subproject_agents_file"] = synthetic_lf[name][
                "subproject_agents_file"
            ]
            synthetic_profiles[name]["subproject_agents_bytes_lf"] = synthetic_lf[name][
                "subproject_agents_bytes"
            ]
            synthetic_profiles[name]["subproject_agents_bytes_crlf"] = synthetic_crlf[
                name
            ]["subproject_agents_bytes"]

    cutoff_measurements = {
        "limit_bytes": DEFAULT_CODEX_LIMIT_BYTES,
        "checked_out_agents_md": {
            "lf": measure_cutoff(agents_lf),
            "crlf": measure_cutoff(agents_crlf),
        },
        "installed_fresh_agents_md": {
            "lf": installed_fresh["cutoff_lf"],
            "crlf": installed_fresh["cutoff_crlf"],
        },
        "scope_note": (
            "This prefix exercise models a single eligible root instruction file. "
            "Override and nested-file selection precedence are evaluated separately in "
            "Set instrdiscovery Order 05 (12ced-top60)."
        ),
    }

    return {
        "schema_version": SCHEMA_VERSION,
        "git_commit": _git_head_commit(repo_root),
        "aw_version": versioning.resolve_version(repo_root),
        "host_versions": host_versions,
        "install_options": _read_install_options(repo_root),
        "instruction_paths": instruction_paths,
        "host_config_paths": _discover_host_config_paths(
            repo_root, home_dir=resolved_home
        ),
        "agents_md_measurements": agents_md_measurements,
        "installed_fresh_measurements": {
            "lf": installed_fresh["lf"],
            "crlf": installed_fresh["crlf"],
        },
        "managed_blocks": managed_blocks,
        "synthetic_profiles": synthetic_profiles,
        "cutoff_measurements": cutoff_measurements,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entrypoint to capture a baseline snapshot as JSON."""
    parser = argparse.ArgumentParser(
        description="Capture a repeatable AW startup instruction baseline snapshot."
    )
    parser.add_argument(
        "--dir",
        type=Path,
        default=Path.cwd(),
        help="Repository root to inspect (default: current working directory).",
    )
    parser.add_argument(
        "--write",
        type=Path,
        default=None,
        help="Write formatted JSON snapshot to this file instead of stdout.",
    )
    parser.add_argument(
        "--no-probe-hosts",
        action="store_true",
        help="Skip probing host CLI binaries on PATH.",
    )
    args = parser.parse_args(argv)

    snapshot = capture_baseline_snapshot(args.dir, probe_hosts=not args.no_probe_hosts)
    rendered = json.dumps(snapshot, indent=2, sort_keys=False) + "\n"
    if args.write is not None:
        args.write.parent.mkdir(parents=True, exist_ok=True)
        args.write.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
