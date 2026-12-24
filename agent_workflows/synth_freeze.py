"""Brief ingestion, obligation numbering, source packet freezing, idempotency, and --from-run reuse.

Implements specification ``37jip-mej96`` freeze, packet, idempotency, set-busy, and reuse rules
(``R-01``, ``R-04``, ``R-04a``, ``R-20``, ``R-21``, ``R-24``, ``R-24a``, ``R-25``, ``R-25b``,
``R-95``, ``R-110``).

Reuses existing ``agent_workflows`` seams exclusively:
- ``config.validate_setid_for_authoring`` for mnemonic and 14/24 setid validation;
- ``platform_lock.acquire`` (strictly non-blocking bounded polling) for ``.synth.lock``;
- ``run_ledger_store.compute_record_hash`` for canonical frozen request and config digests;
- ``research_contract.kebab`` and ``companion_dir_for``;
- ``runner_shared.state_root``;
- ``synth_state`` for run creation, locking, event logging, leak scanning, owner-verb publishing,
  cross-tree Set-date/NN allocation, and companion provenance mirroring.
"""

from __future__ import annotations

import contextlib
import copy
import datetime
import json
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import (
    Any,
    Callable,
    Dict,
    Iterator,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
    Union,
)

from agent_workflows import attention_contract as _attention_contract
from agent_workflows import config as _config
from agent_workflows import platform_lock as _platform_lock
from agent_workflows import research_contract as _research_contract
from agent_workflows import run_ledger_store as _run_ledger_store
from agent_workflows import runner_shared as _runner_shared
from agent_workflows import synth_config as _synth_config
from agent_workflows import synth_state as _synth_state

# ==================================================================================================
# Constants
# ==================================================================================================

MAX_BRIEF_BYTES = 256 * 1024  # 262,144 bytes
MAX_SLUG_LENGTH = 48
DEFAULT_SETID_MAX_LEN = 14

REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9-]{1,64}$")
AS_OF_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

OBLIGATION_HEADINGS: frozenset[str] = frozenset(
    {"objectives", "constraints", "acceptance", "questions"}
)

REUSE_MODES: frozenset[str] = frozenset({"generate", "refine", "none"})

CLOSED_FINDING_DISPOSITIONS: frozenset[str] = frozenset(
    {"fixed", "rejected", "duplicate", "superseded"}
)

REPO_SYNTH_LOCK_NAME = ".synth.lock"
DEFAULT_REPO_LOCK_TIMEOUT = 15.0
SYNTH_ENGINE_VERSION = "1"

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*$")
_FENCE_RE = re.compile(r"^([ ]{0,3})(`{3,}|~{3,})(.*)$")
_LIST_ITEM_RE = re.compile(
    r"^(?P<indent>[ ]*)(?P<marker>(?:[-*+]|\d+[.)]))\s+(?P<text>.*)$"
)
_EXISTING_B_PREFIX_RE = re.compile(r"^B-\d+\s*:\s*")
_WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")


# ==================================================================================================
# Error class
# ==================================================================================================


class SynthFreezeError(_synth_state.SynthStateError):
    """Fail-closed refusal for brief ingestion, packet, idempotency, set-busy, or reuse errors."""


# ==================================================================================================
# Data records
# ==================================================================================================


@dataclass(frozen=True)
class BriefObligation:
    """One numbered obligation extracted from the brief (B-1..B-n)."""

    id: str
    section: str
    text: str
    line: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "section": self.section,
            "text": self.text,
            "line": self.line,
        }


@dataclass(frozen=True)
class NumberedObligations:
    """Result of numbering obligations in a brief document."""

    obligations: Tuple[BriefObligation, ...]
    numbered_body: str
    warnings: Tuple[str, ...] = ()

    def to_companion_doc(self, *, kind: str) -> Dict[str, Any]:
        return {
            "synth_schema": _synth_state.SYNTH_SCHEMA_VERSION,
            "kind": kind,
            "warnings": list(self.warnings),
            "obligations": [o.to_dict() for o in self.obligations],
        }


@dataclass(frozen=True)
class IngestedBrief:
    """Validated brief input, derived identifiers, obligations, and metadata."""

    source_kind: str  # "file" | "stdin" | "text"
    raw_bytes: bytes
    raw_text: str
    sha256: str
    title: str
    base_slug: str
    brief_slug: str
    set_id: str
    kind: str  # "spec" | "research"
    as_of: str  # YYYY-MM-DD
    obligations: NumberedObligations
    warnings: Tuple[str, ...] = ()

    def to_brief_record_body(self) -> str:
        """Render the final brief body written to the research-prompt record."""
        body = self.obligations.numbered_body
        if self.kind == "research":
            header_line = f"As-Of: {self.as_of}"
            if header_line not in body:
                body = f"{header_line}\n\n{body}"
        return body


@dataclass(frozen=True)
class PreparedPacket:
    """Validated source packet manifest and staged external source bytes."""

    source_commit: str
    source_scope: Tuple[str, ...]
    repo_files: Tuple[Dict[str, Any], ...]
    external_sources: Tuple[Dict[str, Any], ...]
    external_payloads: Mapping[str, bytes] = field(default_factory=dict)

    def to_companion_doc(self) -> Dict[str, Any]:
        return {
            "synth_schema": _synth_state.SYNTH_SCHEMA_VERSION,
            "source_commit": self.source_commit,
            "source_scope": list(self.source_scope),
            "repo_files": [dict(r) for r in self.repo_files],
            "external_sources": [dict(e) for e in self.external_sources],
        }


@dataclass(frozen=True)
class PromptRenderContext:
    """Context passed to the injectable prompt_renderer callback during --prepare-only."""

    run_id: str
    set_id: str
    slug: str
    kind: str
    as_of: str
    brief_id6: str
    brief_body: str
    obligations: Tuple[BriefObligation, ...]
    source_commit: str
    packet: Dict[str, Any]
    resolved_config: Dict[str, Any]
    companion_dir: Path
    run_dir: Path


@dataclass(frozen=True)
class ReusedCandidateRecord:
    """Lineage summary for one candidate copied from --from-run into a fresh record."""

    old_id6: str
    old_revision: int
    reused_from: str
    new_record: _synth_state.PublishedRecord
    copied_findings: Tuple[Dict[str, Any], ...] = ()
    prior_loop_outcome: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "old_id6": self.old_id6,
            "old_revision": self.old_revision,
            "reused_from": self.reused_from,
            "new_id6": self.new_record.id6,
            "new_path": self.new_record.rel_path,
            "participant": self.new_record.participant,
            "copied_finding_count": len(self.copied_findings),
            "prior_loop_outcome": self.prior_loop_outcome,
        }


@dataclass(frozen=True)
class FreezeResult:
    """Result of freezing (or idempotently reusing) a synth run."""

    run_id: str
    run_dir: Path
    state: str
    set_id: str
    slug: str
    kind: str
    date_str: str
    as_of: str
    source_commit: str
    request_digest: str
    config_digest: str
    brief_id6: str
    brief_path: str
    companion_dir: Path
    request_id: Optional[str] = None
    request_id_reused: bool = False
    prepared_prompts: Mapping[str, Dict[str, Any]] = field(default_factory=dict)
    reused_candidates: Tuple[ReusedCandidateRecord, ...] = ()
    superseded_run_id: Optional[str] = None
    warnings: Tuple[str, ...] = ()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "run_id": self.run_id,
            "state": self.state,
            "set_id": self.set_id,
            "slug": self.slug,
            "kind": self.kind,
            "date": self.date_str,
            "as_of": self.as_of,
            "source_commit": self.source_commit,
            "request_digest": self.request_digest,
            "config_digest": self.config_digest,
            "brief_id6": self.brief_id6,
            "brief_path": self.brief_path,
            "request_id": self.request_id,
            "request_id_reused": self.request_id_reused,
            "prepared_prompts": copy.deepcopy(dict(self.prepared_prompts)),
            "reused_candidates": [r.to_dict() for r in self.reused_candidates],
            "superseded_run_id": self.superseded_run_id,
            "warnings": list(self.warnings),
        }


PromptRenderer = Callable[[PromptRenderContext], Mapping[str, str]]


# ==================================================================================================
# 1. Brief ingestion, slug/setid derivation, and obligation numbering (E-02.1, E-02.2)
# ==================================================================================================


def _read_stream_bounded(stream: Any, limit: int) -> bytes:
    """Read at most limit + 1 bytes from a text or binary stream without unbounded buffering."""
    if hasattr(stream, "buffer") and stream.buffer is not None:
        raw = stream.buffer.read(limit + 1)
        return bytes(raw) if not isinstance(raw, bytes) else raw
    chunk = stream.read(limit + 1)
    if isinstance(chunk, bytes):
        return chunk
    return str(chunk).encode("utf-8")


def _extract_title_from_brief(text: str) -> str:
    """Extract the first H1 heading or first nonempty line outside fenced code blocks."""
    in_fence = False
    fence_char = ""
    fence_len = 0
    first_nonempty: Optional[str] = None

    for raw_line in text.splitlines():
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
        stripped = raw_line.strip()
        if not stripped:
            continue
        m_head = _HEADING_RE.match(stripped)
        if m_head and len(m_head.group(1)) == 1:
            candidate = m_head.group(2).strip()
            if candidate:
                return candidate
        if first_nonempty is None:
            first_nonempty = stripped.lstrip("#").strip()

    return first_nonempty or ""


def derive_default_slug(title: str) -> str:
    """Derive a <=48-char kebab-case base slug from title; exit 2 'slug-missing' if empty."""
    k = _research_contract.kebab(title)
    if not k:
        raise SynthFreezeError(
            "slug-missing",
            "could not derive a non-empty slug from the brief heading or first line; "
            "pass --slug explicitly",
            exit_code=2,
        )
    if len(k) > MAX_SLUG_LENGTH:
        k = k[:MAX_SLUG_LENGTH].rstrip("-")
    if not k:
        raise SynthFreezeError(
            "slug-missing",
            "derived slug is empty after trimming; pass --slug explicitly",
            exit_code=2,
        )
    return k


def derive_default_setid(base_slug: str) -> str:
    """Derive default setid (<=14 chars cut back to last hyphen inside first 14, else first 14)."""
    if len(base_slug) <= DEFAULT_SETID_MAX_LEN:
        return base_slug
    prefix = base_slug[:DEFAULT_SETID_MAX_LEN]
    if "-" in prefix:
        cut = prefix[: prefix.rfind("-")].rstrip("-")
        if cut:
            return cut
    return prefix.rstrip("-")


def validate_synth_setid(
    repo_root: Path,
    set_id: str,
) -> Tuple[str, Optional[str]]:
    """Validate explicit or derived setid via config.validate_setid_for_authoring and refuse 'last'."""
    if not isinstance(set_id, str) or not set_id:
        raise SynthFreezeError(
            "invalid-setid",
            "setid must be a non-empty string",
            exit_code=2,
        )
    if set_id == "last":
        raise SynthFreezeError(
            "invalid-setid",
            "setid 'last' is reserved for the most recent synth run selector; choose another --set",
            exit_code=2,
        )
    err, warn = _config.validate_setid_for_authoring(repo_root, set_id, verb="aw synth")
    if err:
        raise SynthFreezeError("invalid-setid", err, exit_code=2)
    return set_id, warn


def validate_as_of_date(
    as_of: Optional[str],
    *,
    now_utc: Optional[datetime.datetime] = None,
) -> str:
    """Validate --as-of YYYY-MM-DD (format + calendar validity), defaulting to UTC start date."""
    if as_of is None:
        dt = now_utc or datetime.datetime.now(datetime.timezone.utc)
        return dt.strftime("%Y-%m-%d")
    raw = str(as_of).strip()
    if not AS_OF_RE.match(raw):
        raise SynthFreezeError(
            "invalid-as-of",
            f"--as-of must use YYYY-MM-DD format (got {as_of!r})",
            exit_code=2,
        )
    try:
        datetime.date.fromisoformat(raw)
    except ValueError as exc:
        raise SynthFreezeError(
            "invalid-as-of",
            f"--as-of is not a valid calendar date: {as_of!r}",
            exit_code=2,
        ) from exc
    return raw


def parse_and_number_obligations(
    text: str,
    *,
    kind: str = "spec",
    from_brief_text: bool = False,
) -> NumberedObligations:
    """Number top-level list items under Objectives/Constraints/Acceptance/Questions as B-1..B-n.

    Ignores fenced code blocks and keeps nested sub-bullets attached to their parent item.
    """
    if kind not in ("spec", "research"):
        raise SynthFreezeError(
            "invalid-config",
            f"kind must be 'spec' or 'research', got {kind!r}",
            exit_code=2,
        )

    lines = text.splitlines()
    out_lines: List[str] = []
    obligations: List[Dict[str, Any]] = []
    warnings: List[str] = []

    in_fence = False
    fence_char = ""
    fence_len = 0
    current_section: Optional[str] = None
    section_base_indent: Optional[int] = None
    active_obligation: Optional[Dict[str, Any]] = None
    questions_count = 0

    for line_no, raw_line in enumerate(lines, start=1):
        m_fence = _FENCE_RE.match(raw_line)
        if m_fence:
            marker = m_fence.group(2)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
                if not (raw_line.startswith(" ") or raw_line.startswith("\t")):
                    active_obligation = None
            elif marker[0] == fence_char and len(marker) >= fence_len:
                in_fence = False
            out_lines.append(raw_line)
            if active_obligation is not None:
                active_obligation["text_lines"].append(raw_line)
            continue

        if in_fence:
            out_lines.append(raw_line)
            if active_obligation is not None:
                active_obligation["text_lines"].append(raw_line)
            continue

        m_head = _HEADING_RE.match(raw_line.strip())
        if m_head:
            heading_norm = m_head.group(2).strip().rstrip(":").strip().lower()
            if heading_norm in OBLIGATION_HEADINGS:
                current_section = heading_norm
            else:
                current_section = None
            section_base_indent = None
            active_obligation = None
            out_lines.append(raw_line)
            continue

        if current_section is not None:
            m_item = _LIST_ITEM_RE.match(raw_line)
            if m_item:
                indent = m_item.group("indent")
                marker_tok = m_item.group("marker")
                content = m_item.group("text").strip()
                indent_len = len(indent)

                if section_base_indent is None or indent_len < section_base_indent:
                    section_base_indent = indent_len

                if indent_len == section_base_indent:
                    next_num = len(obligations) + 1
                    oid = f"B-{next_num}"
                    clean_content = _EXISTING_B_PREFIX_RE.sub("", content).strip()
                    ob: Dict[str, Any] = {
                        "id": oid,
                        "section": current_section,
                        "line": line_no,
                        "text_lines": [clean_content],
                    }
                    obligations.append(ob)
                    active_obligation = ob
                    if current_section == "questions":
                        questions_count += 1
                    out_lines.append(f"{indent}{marker_tok} {oid}: {clean_content}")
                    continue

                # Nested sub-bullet: attach to parent obligation
                if active_obligation is not None:
                    active_obligation["text_lines"].append(raw_line.strip())
                out_lines.append(raw_line)
                continue

            # Continuation or blank line within a list section
            if raw_line.strip() and active_obligation is not None:
                if raw_line.startswith(" ") or raw_line.startswith("\t"):
                    active_obligation["text_lines"].append(raw_line.strip())
                else:
                    active_obligation = None
            elif not raw_line.strip():
                # Keep section active across blank lines between list items
                pass
            out_lines.append(raw_line)
            continue

        out_lines.append(raw_line)

    if kind == "research" and questions_count == 0:
        if from_brief_text:
            clean_q = text.strip()
            ob_item = BriefObligation(
                id="B-1", section="questions", text=clean_q, line=1
            )
            numbered_body = f"## Questions\n\n- B-1: {clean_q}\n"
            return NumberedObligations(
                obligations=(ob_item,),
                numbered_body=numbered_body,
                warnings=tuple(warnings),
            )
        raise SynthFreezeError(
            "research-questions-missing",
            "research brief must contain a 'Questions' heading with at least one top-level "
            "list item (or pass --brief-text)",
            exit_code=2,
        )

    if kind == "spec" and not obligations:
        warnings.append("brief-unstructured")
        summary_text = text.strip()
        ob_item = BriefObligation(
            id="B-1", section="unstructured", text=summary_text, line=1
        )
        suffix = "" if text.endswith("\n") else "\n"
        numbered_body = f"B-1: {text.lstrip()}{suffix}"
        return NumberedObligations(
            obligations=(ob_item,),
            numbered_body=numbered_body,
            warnings=tuple(warnings),
        )

    final_obligations = tuple(
        BriefObligation(
            id=o["id"],
            section=o["section"],
            text="\n".join(o["text_lines"]).strip(),
            line=int(o["line"]),
        )
        for o in obligations
    )
    numbered_body = "\n".join(out_lines) + "\n"
    return NumberedObligations(
        obligations=final_obligations,
        numbered_body=numbered_body,
        warnings=tuple(warnings),
    )


def ingest_brief(
    *,
    repo_root: Path,
    brief_path: Optional[Union[str, Path]] = None,
    brief_text: Optional[str] = None,
    stdin_stream: Optional[Any] = None,
    slug: Optional[str] = None,
    set_id: Optional[str] = None,
    kind: str = "spec",
    as_of: Optional[str] = None,
    now_utc: Optional[datetime.datetime] = None,
    allow_leaks: bool = False,
) -> IngestedBrief:
    """Validate and ingest a brief from file, stdin ('-'), or --brief-text (E-02.1, E-02.2)."""
    is_stdin = brief_path is not None and str(brief_path) == "-"
    is_file = brief_path is not None and not is_stdin
    is_text = brief_text is not None

    source_count = int(is_stdin) + int(is_file) + int(is_text)
    if source_count > 1:
        raise SynthFreezeError(
            "brief-source-ambiguous",
            "provide exactly one brief source: file path, '-', or --brief-text",
            exit_code=2,
        )
    if source_count == 0:
        raise SynthFreezeError(
            "brief-missing",
            "no brief source provided; pass a file path, '-', or --brief-text",
            exit_code=2,
        )

    source_kind: str
    raw_bytes: bytes

    if is_stdin:
        source_kind = "stdin"
        stream = stdin_stream if stdin_stream is not None else sys.stdin
        if hasattr(stream, "isatty") and stream.isatty():
            raise SynthFreezeError(
                "stdin-is-terminal",
                "refusing to read brief from an interactive terminal; pipe input, pass a "
                "file path, or use --brief-text",
                exit_code=2,
            )
        raw_bytes = _read_stream_bounded(stream, MAX_BRIEF_BYTES)
        if len(raw_bytes) > MAX_BRIEF_BYTES:
            raise SynthFreezeError(
                "brief-too-large",
                f"brief from stdin exceeds maximum size of {MAX_BRIEF_BYTES} bytes (256 KiB)",
                exit_code=2,
            )
    elif is_file:
        source_kind = "file"
        assert brief_path is not None
        p = Path(brief_path)
        if not p.is_file():
            raise SynthFreezeError(
                "brief-missing",
                f"brief file not found: {brief_path}",
                exit_code=2,
            )
        try:
            st_size = p.stat().st_size
        except OSError as exc:
            raise SynthFreezeError(
                "brief-missing",
                f"cannot stat brief file {brief_path}: {exc}",
                exit_code=2,
            ) from exc
        if st_size > MAX_BRIEF_BYTES:
            raise SynthFreezeError(
                "brief-too-large",
                f"brief file exceeds maximum size of {MAX_BRIEF_BYTES} bytes (256 KiB): "
                f"{st_size} bytes",
                exit_code=2,
            )
        try:
            raw_bytes = p.read_bytes()
        except OSError as exc:
            raise SynthFreezeError(
                "brief-missing",
                f"cannot read brief file {brief_path}: {exc}",
                exit_code=2,
            ) from exc
        if len(raw_bytes) > MAX_BRIEF_BYTES:
            raise SynthFreezeError(
                "brief-too-large",
                f"brief file exceeds maximum size of {MAX_BRIEF_BYTES} bytes (256 KiB)",
                exit_code=2,
            )
    else:
        source_kind = "text"
        assert brief_text is not None
        raw_bytes = brief_text.encode("utf-8")
        if len(raw_bytes) > MAX_BRIEF_BYTES:
            raise SynthFreezeError(
                "brief-too-large",
                f"--brief-text exceeds maximum size of {MAX_BRIEF_BYTES} bytes (256 KiB)",
                exit_code=2,
            )

    try:
        raw_text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise SynthFreezeError(
            "brief-invalid-utf8",
            f"brief must be valid UTF-8: {exc}",
            exit_code=2,
        ) from exc

    if not raw_text.strip():
        raise SynthFreezeError("brief-missing", "brief content is empty", exit_code=2)

    if not allow_leaks:
        leak_findings = _synth_state.scan_text_for_leaks(repo_root, raw_text, "brief")
        if leak_findings:
            raise SynthFreezeError(
                "leak-detected",
                f"brief failed leak scan with {len(leak_findings)} fail-level finding(s); "
                "remove machine-local or identifying strings before freezing",
                exit_code=2,
                detail={
                    "rules": sorted(
                        {str(getattr(f, "rule", "leak")) for f in leak_findings}
                    ),
                    "finding_count": len(leak_findings),
                },
            )

    eff_as_of = validate_as_of_date(as_of, now_utc=now_utc)
    title = _extract_title_from_brief(raw_text)

    if slug is not None:
        base_slug = _research_contract.kebab(slug)
        if not base_slug:
            raise SynthFreezeError(
                "slug-missing",
                f"--slug {slug!r} produced an empty kebab-case slug",
                exit_code=2,
            )
        if len(base_slug) > MAX_SLUG_LENGTH:
            raise SynthFreezeError(
                "slug-too-long",
                f"--slug {base_slug!r} exceeds {MAX_SLUG_LENGTH} characters",
                exit_code=2,
            )
    else:
        base_slug = derive_default_slug(title)

    brief_slug = f"{base_slug}-brief"
    raw_setid = set_id if set_id is not None else derive_default_setid(base_slug)
    validated_setid, setid_warn = validate_synth_setid(repo_root, raw_setid)

    numbered = parse_and_number_obligations(
        raw_text, kind=kind, from_brief_text=(source_kind == "text")
    )

    warnings: List[str] = list(numbered.warnings)
    if setid_warn:
        warnings.append(setid_warn)

    return IngestedBrief(
        source_kind=source_kind,
        raw_bytes=raw_bytes,
        raw_text=raw_text,
        sha256=_synth_state.sha256_bytes(raw_bytes),
        title=title or base_slug,
        base_slug=base_slug,
        brief_slug=brief_slug,
        set_id=validated_setid,
        kind=kind,
        as_of=eff_as_of,
        obligations=numbered,
        warnings=tuple(warnings),
    )


# ==================================================================================================
# 2. Frozen source commit, packet manifest, and --source-scope enforcement (E-02.3)
# ==================================================================================================


def _run_git(
    repo_root: Path,
    args: Sequence[str],
    *,
    binary: bool = False,
) -> subprocess.CompletedProcess[Any]:
    return subprocess.run(
        ["git", *args],
        cwd=str(repo_root),
        capture_output=True,
        text=not binary,
        shell=False,
        check=False,
    )


def resolve_source_commit(
    repo_root: Path,
    *,
    source_commit: Optional[str] = None,
    freeze_worktree: bool = False,
) -> Tuple[str, List[str]]:
    """Resolve frozen commit via git rev-parse and check working tree cleanliness."""
    rev = (source_commit or "HEAD").strip()
    proc = _run_git(repo_root, ["rev-parse", "--verify", f"{rev}^{{commit}}"])
    if proc.returncode != 0:
        raise SynthFreezeError(
            "invalid-source-commit",
            f"cannot resolve git commit {rev!r}: {(proc.stderr or '').strip()}",
            exit_code=2,
        )
    commit_sha = str(proc.stdout).strip()

    warnings: List[str] = []
    st_proc = _run_git(repo_root, ["status", "--porcelain"])
    if st_proc.returncode == 0 and str(st_proc.stdout).strip():
        if freeze_worktree:
            raise SynthFreezeError(
                "worktree-dirty",
                "working tree has uncommitted changes and --freeze-worktree was requested",
                exit_code=2,
            )
        warnings.append("worktree-dirty-not-frozen")

    return commit_sha, warnings


def normalize_relative_repo_path(
    raw: str, *, flag_name: str = "source path"
) -> PurePosixPath:
    """Validate and normalize a repository-relative POSIX path, refusing absolute or '..' paths."""
    if not isinstance(raw, str) or not raw.strip():
        raise SynthFreezeError(
            "invalid-source-path",
            f"{flag_name} must be a non-empty relative path",
            exit_code=2,
        )
    cleaned = raw.strip().replace("\\", "/")
    if cleaned.startswith("/") or _WINDOWS_DRIVE_RE.match(cleaned):
        raise SynthFreezeError(
            "invalid-source-path",
            f"{flag_name} {raw!r} must be repository-relative, not absolute",
            exit_code=2,
        )
    p = PurePosixPath(cleaned)
    if ".." in p.parts:
        raise SynthFreezeError(
            "invalid-source-path",
            f"{flag_name} {raw!r} must not contain '..' traversal segments",
            exit_code=2,
        )
    return p


def _path_in_scopes(
    target: PurePosixPath,
    scopes: Sequence[PurePosixPath],
) -> bool:
    """PurePosixPath component-prefix containment (docs/ matches docs/a.md, refuses docs2/a.md)."""
    if not scopes:
        return True
    t_parts = target.parts
    for scope in scopes:
        s_parts = scope.parts
        if not s_parts:
            return True
        if len(t_parts) >= len(s_parts) and t_parts[: len(s_parts)] == s_parts:
            return True
    return False


def build_source_packet(
    repo_root: Path,
    *,
    source_commit: str,
    repo_paths: Sequence[str] = (),
    external_sources: Sequence[Union[str, Path]] = (),
    source_scopes: Sequence[str] = (),
    allow_leaks: bool = False,
) -> PreparedPacket:
    """Validate source paths and scopes, hash repo files at source_commit, and scan externals."""
    norm_scopes = [
        normalize_relative_repo_path(s, flag_name="--source-scope")
        for s in source_scopes
    ]
    scope_strings = tuple(sorted({s.as_posix() for s in norm_scopes}))

    repo_entries: List[Dict[str, Any]] = []
    seen_repo: set[str] = set()
    for raw_rp in repo_paths:
        norm = normalize_relative_repo_path(raw_rp, flag_name="repository source")
        posix_rel = norm.as_posix()
        if posix_rel in (".", ""):
            raise SynthFreezeError(
                "invalid-source-path",
                f"repository source {raw_rp!r} must name a file, not repository root",
                exit_code=2,
            )
        if not _path_in_scopes(norm, norm_scopes):
            raise SynthFreezeError(
                "source-out-of-scope",
                f"repository source {posix_rel!r} is outside --source-scope "
                f"({', '.join(scope_strings)})",
                exit_code=2,
                detail={"path": posix_rel, "source_scope": list(scope_strings)},
            )
        if posix_rel in seen_repo:
            continue
        seen_repo.add(posix_rel)

        show_proc = _run_git(
            repo_root, ["show", f"{source_commit}:{posix_rel}"], binary=True
        )
        if show_proc.returncode != 0:
            raise SynthFreezeError(
                "source-not-found",
                f"repository source {posix_rel!r} not found at commit {source_commit}",
                exit_code=2,
            )
        blob: bytes = bytes(show_proc.stdout)
        repo_entries.append(
            {
                "path": posix_rel,
                "sha256": _synth_state.sha256_bytes(blob),
                "bytes": len(blob),
            }
        )
    repo_entries.sort(key=lambda r: r["path"])

    ext_entries: List[Dict[str, Any]] = []
    ext_payloads: Dict[str, bytes] = {}
    for idx, raw_ext in enumerate(external_sources, start=1):
        ext_path = Path(raw_ext)
        if not ext_path.is_file():
            raise SynthFreezeError(
                "source-not-found",
                f"external source file not found: {raw_ext}",
                exit_code=2,
            )
        raw_bytes = ext_path.read_bytes()
        if not allow_leaks:
            text_for_scan = raw_bytes.decode("utf-8", errors="replace")
            leaks = _synth_state.scan_text_for_leaks(
                repo_root, text_for_scan, f"external-source:s{idx:02d}"
            )
            if leaks:
                raise SynthFreezeError(
                    "leak-detected",
                    f"external source #{idx} failed leak scan with {len(leaks)} fail-level "
                    "finding(s); scrub identifying data before freezing",
                    exit_code=2,
                    detail={
                        "source_index": idx,
                        "rules": sorted(
                            {str(getattr(f, "rule", "leak")) for f in leaks}
                        ),
                    },
                )
        src_slug = _research_contract.kebab(ext_path.stem) or f"source-{idx}"
        src_slug = src_slug[:40].rstrip("-") or f"source-{idx}"
        suffix = ext_path.suffix.lower() or ".txt"
        if not re.match(r"^\.[a-z0-9]{1,12}$", suffix):
            suffix = ".txt"
        rel_dest = f"sources/s{idx:02d}-{src_slug}{suffix}"
        ext_entries.append(
            {
                "id": f"s{idx:02d}",
                "path": rel_dest,
                "sha256": _synth_state.sha256_bytes(raw_bytes),
                "bytes": len(raw_bytes),
            }
        )
        ext_payloads[rel_dest] = raw_bytes

    return PreparedPacket(
        source_commit=source_commit,
        source_scope=scope_strings,
        repo_files=tuple(repo_entries),
        external_sources=tuple(ext_entries),
        external_payloads=ext_payloads,
    )


# ==================================================================================================
# 3. Repository-wide synth lock, request digest, --request-id, and set-busy (E-02.4, E-02.5)
# ==================================================================================================


@contextlib.contextmanager
def acquire_repo_synth_lock(
    repo_root: Path,
    *,
    timeout: float = DEFAULT_REPO_LOCK_TIMEOUT,
) -> Iterator[_platform_lock.LockHandle]:
    """Acquire repository-wide .synth.lock by bounded polling over non-blocking platform_lock."""
    if isinstance(timeout, bool) or timeout < 0:
        raise ValueError(f"timeout must be >= 0, got {timeout!r}")
    sroot = _runner_shared.state_root(repo_root)
    sroot.mkdir(parents=True, exist_ok=True)
    lock_path = sroot / REPO_SYNTH_LOCK_NAME

    deadline = time.monotonic() + float(timeout)
    poll_interval = 0.01
    while True:
        try:
            handle = _platform_lock.acquire(lock_path)
            break
        except _platform_lock.LockBusy as exc:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise SynthFreezeError(
                    "synth-lock-timeout",
                    f"timed out after {timeout:.2f}s waiting for repository synth lock",
                    exit_code=2,
                ) from exc
            time.sleep(min(poll_interval, remaining))
            poll_interval = min(poll_interval * 1.5, 0.05)

    try:
        yield handle
    finally:
        handle.release()


def validate_request_id(request_id: Optional[str]) -> Optional[str]:
    """Validate --request-id matches ^[A-Za-z0-9-]{1,64}$ when provided."""
    if request_id is None:
        return None
    if not isinstance(request_id, str) or not REQUEST_ID_RE.match(request_id):
        raise SynthFreezeError(
            "invalid-request-id",
            f"--request-id must be 1 to 64 characters from [A-Za-z0-9-] (got {request_id!r})",
            exit_code=2,
        )
    return request_id


def _normalize_config_payload(
    resolved_config: Union[_synth_config.ResolvedSynthConfig, Mapping[str, Any]],
) -> Dict[str, Any]:
    if isinstance(resolved_config, _synth_config.ResolvedSynthConfig):
        return resolved_config.to_dict()
    return copy.deepcopy(dict(resolved_config))


def _canonicalize_config_for_digest(
    resolved_config: Union[_synth_config.ResolvedSynthConfig, Mapping[str, Any]],
    *,
    budgets: Optional[Mapping[str, Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """Extract canonical semantic execution config for config/request digests (R-09, R-19a, AC-59).

    Excludes syntax/provenance-only fields (``roster_name``, ``from_frozen_config``,
    ``value_sources``, ``warnings``, ``roles.sources``, ``budget_source``,
    ``launch_provenance``, ``capability.warnings``) and embeds each participant's
    resolved budget values so concise, ``--explicit``, and ``--export-config`` ->
    ``--config`` invocations of the same run yield identical frozen digests.
    """
    raw = _normalize_config_payload(resolved_config)
    budget_keys = _synth_config.ALLOWED_BUDGET_KEYS
    eff_budgets = budgets if isinstance(budgets, Mapping) else {}

    canon_participants: List[Dict[str, Any]] = []
    for p in raw.get("participants") or []:
        if not isinstance(p, Mapping):
            continue
        lbl = str(p.get("label") or "")
        raw_b = eff_budgets.get(lbl)
        if not isinstance(raw_b, Mapping):
            p_budget = p.get("budget")
            raw_b = p_budget if isinstance(p_budget, Mapping) else {}
        b_src: Mapping[str, Any] = raw_b
        norm_budget: Dict[str, Any] = {}
        for k in sorted(budget_keys):
            if k in b_src and b_src[k] is not None:
                val = b_src[k]
                if k in ("max_input_tokens", "max_output_tokens"):
                    norm_budget[k] = int(val)
                elif k == "reserve_fraction":
                    norm_budget[k] = round(float(val), 6)
                else:
                    norm_budget[k] = str(val)
        cap = p.get("capability") if isinstance(p.get("capability"), Mapping) else {}
        canon_participants.append(
            {
                "label": lbl,
                "profile": str(p.get("profile") or ""),
                "model": str(p.get("model") or p.get("model_token") or ""),
                "runner": str(p.get("runner") or cap.get("runner") or ""),
                "ace": str(p.get("ace") or cap.get("ace") or ""),
                "model_id": str(p.get("model_id") or cap.get("model_id") or ""),
                "variant": p.get("variant"),
                "agent": p.get("agent"),
                "isolation": str(cap.get("isolation") or p.get("isolation") or ""),
                "budget": norm_budget,
            }
        )

    raw_synthesizers = raw.get("synthesizers")
    canon_synthesizers: List[str] = []
    if isinstance(raw_synthesizers, (list, tuple)):
        canon_synthesizers = [str(x) for x in raw_synthesizers if str(x)]

    roles_raw = raw.get("roles") if isinstance(raw.get("roles"), Mapping) else {}
    canon_roles: Dict[str, Any] = {
        "synthesize": roles_raw.get("synthesize"),
        "synth-refine": roles_raw.get("synth-refine") or roles_raw.get("synth_refine"),
        "verify": roles_raw.get("verify"),
        "refine_reviewers": dict(roles_raw.get("refine_reviewers") or {}),
        "explicit_refine_role": roles_raw.get("explicit_refine_role"),
    }
    if canon_synthesizers:
        canon_roles["select"] = roles_raw.get("select")

    out: Dict[str, Any] = {
        "kind": raw.get("kind"),
        "mode": raw.get("mode"),
        "gates": raw.get("gates"),
        "commit": bool(raw.get("commit", False)),
        "concurrency": int(raw.get("concurrency", 1)),
        "allow_reduced": bool(raw.get("allow_reduced", False)),
        "refine_cap": int(raw.get("refine_cap", 0)),
        "synth_refine_cap": int(raw.get("synth_refine_cap", 0)),
        "max_dispatches": int(raw.get("max_dispatches", 0)),
        "retry_budget": int(raw.get("retry_budget", 0)),
        "review": raw.get("review"),
        "verify": bool(raw.get("verify", False)),
        "has_hidden_incumbent": bool(raw.get("has_hidden_incumbent", False)),
        "distinct_model_count": int(raw.get("distinct_model_count", 0)),
        "model_diversity": raw.get("model_diversity"),
        "providers": sorted(str(x) for x in (raw.get("providers") or ())),
        "allow_uncataloged": sorted(
            str(x) for x in (raw.get("allow_uncataloged") or ())
        ),
        "participants": canon_participants,
        "roles": canon_roles,
    }
    if canon_synthesizers:
        out["synthesizers"] = canon_synthesizers
        out["selection_mode"] = str(raw.get("selection_mode") or "auto")
    return out


def compute_config_digest(
    resolved_config: Union[_synth_config.ResolvedSynthConfig, Mapping[str, Any]],
    *,
    budgets: Optional[Mapping[str, Mapping[str, Any]]] = None,
) -> str:
    """Compute canonical SHA-256 digest of the resolved synth configuration."""
    return _run_ledger_store.compute_record_hash(
        _canonicalize_config_for_digest(resolved_config, budgets=budgets)
    )


def compute_request_digest(
    *,
    brief: IngestedBrief,
    packet: PreparedPacket,
    resolved_config: Union[_synth_config.ResolvedSynthConfig, Mapping[str, Any]],
    budgets: Optional[Mapping[str, Mapping[str, Any]]] = None,
    templates: Sequence[Mapping[str, Any]] = (),
    engine_version: str = SYNTH_ENGINE_VERSION,
    from_run_id: Optional[str] = None,
    reuse: str = "none",
) -> str:
    """Compute canonical SHA-256 frozen request digest (37jip-mej96 R-20, R-04a)."""
    norm_templates = sorted(
        (
            {
                "id": str(t.get("id") or t.get("name") or ""),
                "sha256": str(t.get("sha256") or ""),
            }
            for t in templates
        ),
        key=lambda x: (x["id"], x["sha256"]),
    )
    canonical_payload: Dict[str, Any] = {
        "brief_sha256": brief.sha256,
        "obligations": [o.to_dict() for o in brief.obligations.obligations],
        "kind": brief.kind,
        "as_of": brief.as_of,
        "set_id": brief.set_id,
        "slug": brief.base_slug,
        "source_commit": packet.source_commit,
        "source_scope": list(packet.source_scope),
        "packet": {
            "repo_files": [
                {"path": r["path"], "sha256": r["sha256"]} for r in packet.repo_files
            ],
            "external_sources": [
                {"path": e["path"], "sha256": e["sha256"]}
                for e in packet.external_sources
            ],
        },
        "resolved_config": _canonicalize_config_for_digest(
            resolved_config, budgets=budgets
        ),
        "templates": norm_templates,
        "engine_version": str(engine_version),
        "from_run": from_run_id,
        "reuse": reuse,
    }
    return _run_ledger_store.compute_record_hash(canonical_payload)


def _validate_prompt_filename(name: str) -> str:
    if not isinstance(name, str) or not name.strip():
        raise SynthFreezeError(
            "invalid-prompt-name",
            "rendered prompt filename must be non-empty",
            exit_code=2,
        )
    p = PurePosixPath(name.strip().replace("\\", "/"))
    if p.is_absolute() or ".." in p.parts or len(p.parts) != 1:
        raise SynthFreezeError(
            "invalid-prompt-name",
            f"rendered prompt filename {name!r} must be a single safe filename",
            exit_code=2,
        )
    return p.name


def verify_prepared_prompts(
    run_dir: Path,
    *,
    repo_root: Optional[Path] = None,
    companion_dir: Optional[Path] = None,
) -> Dict[str, str]:
    """Verify every prompt persisted during --prepare-only still matches its recorded SHA-256."""
    rdir = Path(run_dir)
    run_file = rdir / _synth_state.RUN_FILENAME
    if not run_file.is_file():
        raise SynthFreezeError(
            "corrupt-run-state", f"missing run.json in {rdir.name}", exit_code=2
        )
    run_doc = json.loads(run_file.read_text(encoding="utf-8"))
    prompts_meta = run_doc.get("prepared_prompts")
    if not isinstance(prompts_meta, dict):
        return {}

    comp = companion_dir
    if comp is None:
        brief_info = run_doc.get("brief") or {}
        bpath = brief_info.get("path")
        if isinstance(bpath, str) and bpath:
            bp = Path(bpath)
            if not bp.is_absolute() and repo_root is not None:
                bp = Path(repo_root) / bp
            comp = _research_contract.companion_dir_for(bp)
    if comp is None or not comp.is_dir():
        raise SynthFreezeError(
            "prepared-prompt-missing",
            f"brief companion directory not found for run {rdir.name}",
            exit_code=2,
        )

    verified: Dict[str, str] = {}
    for fname, meta in sorted(prompts_meta.items()):
        safe_name = _validate_prompt_filename(fname)
        expected_sha = meta.get("sha256") if isinstance(meta, dict) else None
        p_path = comp / "prompts" / safe_name
        if not p_path.is_file():
            raise SynthFreezeError(
                "prepared-prompt-missing",
                f"prepared prompt {safe_name!r} is missing from companion directory",
                exit_code=2,
            )
        actual_sha = _synth_state.sha256_file(p_path)
        if expected_sha and actual_sha != expected_sha:
            raise SynthFreezeError(
                "prepared-prompt-changed",
                f"prepared prompt {safe_name!r} digest changed "
                f"(expected {expected_sha}, got {actual_sha})",
                exit_code=2,
            )
        verified[safe_name] = actual_sha
    return verified


# ==================================================================================================
# 4. Resume digest verification and --from-run superseding / reuse (E-03, R-25, R-25b, AC-29, AC-77)
# ==================================================================================================


def verify_resume_digests(
    run_dir: Path,
    *,
    brief_bytes: Optional[bytes] = None,
    brief_path: Optional[Union[str, Path]] = None,
    config_digest: Optional[str] = None,
    resolved_config: Optional[
        Union[_synth_config.ResolvedSynthConfig, Mapping[str, Any]]
    ] = None,
    budgets: Optional[Mapping[str, Mapping[str, Any]]] = None,
) -> Dict[str, str]:
    """Verify brief and config digests have not changed since freeze; exit 2 on mismatch (R-25)."""
    rdir = Path(run_dir)
    run_file = rdir / _synth_state.RUN_FILENAME
    if not run_file.is_file():
        raise SynthFreezeError(
            "corrupt-run-state", f"missing run.json in {rdir.name}", exit_code=2
        )
    run_doc = json.loads(run_file.read_text(encoding="utf-8"))
    frozen_brief_sha = str((run_doc.get("brief") or {}).get("sha256") or "")
    frozen_cfg_digest = str(run_doc.get("config_digest") or "")

    if brief_bytes is not None:
        actual_brief_sha = _synth_state.sha256_bytes(brief_bytes)
        if actual_brief_sha != frozen_brief_sha:
            raise SynthFreezeError(
                "brief-changed",
                f"brief content changed since run {rdir.name} was frozen; start a new run with "
                f"--from-run {rdir.name}",
                exit_code=2,
                detail={
                    "expected_sha256": frozen_brief_sha,
                    "actual_sha256": actual_brief_sha,
                },
            )
    elif brief_path is not None:
        raw = Path(brief_path).read_bytes()
        actual_brief_sha = _synth_state.sha256_bytes(raw)
        if actual_brief_sha != frozen_brief_sha:
            raise SynthFreezeError(
                "brief-changed",
                f"brief file changed since run {rdir.name} was frozen; start a new run with "
                f"--from-run {rdir.name}",
                exit_code=2,
                detail={
                    "expected_sha256": frozen_brief_sha,
                    "actual_sha256": actual_brief_sha,
                },
            )

    eff_cfg_digest = config_digest
    if eff_cfg_digest is None and resolved_config is not None:
        eff_budgets = budgets if budgets is not None else run_doc.get("budgets")
        eff_cfg_digest = compute_config_digest(resolved_config, budgets=eff_budgets)
    if eff_cfg_digest is not None and eff_cfg_digest != frozen_cfg_digest:
        raise SynthFreezeError(
            "config-changed",
            f"configuration changed since run {rdir.name} was frozen; start a new run with "
            f"--from-run {rdir.name}",
            exit_code=2,
            detail={
                "expected_config_digest": frozen_cfg_digest,
                "actual_config_digest": eff_cfg_digest,
            },
        )

    return {
        "brief_sha256": frozen_brief_sha,
        "config_digest": frozen_cfg_digest,
    }


def _load_run_doc(run_dir: Path, repo_root: Path) -> Dict[str, Any]:
    """Load run.json from run_dir (falling back to companion dir if needed)."""
    p = Path(run_dir) / _synth_state.RUN_FILENAME
    if p.is_file():
        return dict(json.loads(p.read_text(encoding="utf-8")))
    state_p = Path(run_dir) / _synth_state.STATE_FILENAME
    if state_p.is_file():
        st = json.loads(state_p.read_text(encoding="utf-8"))
        bpath = st.get("brief_path")
        if isinstance(bpath, str) and bpath:
            bp = Path(bpath)
            if not bp.is_absolute():
                bp = Path(repo_root) / bp
            comp_run = (
                _research_contract.companion_dir_for(bp) / _synth_state.RUN_FILENAME
            )
            if comp_run.is_file():
                return dict(json.loads(comp_run.read_text(encoding="utf-8")))
    raise SynthFreezeError(
        "corrupt-run-state",
        f"cannot locate run.json for run {Path(run_dir).name}",
        exit_code=2,
    )


def _resolve_old_companion(
    old_run_doc: Mapping[str, Any], repo_root: Path
) -> Optional[Path]:
    brief_info = old_run_doc.get("brief")
    if isinstance(brief_info, dict) and isinstance(brief_info.get("path"), str):
        bp = Path(brief_info["path"])
        if not bp.is_absolute():
            bp = Path(repo_root) / bp
        comp = _research_contract.companion_dir_for(bp)
        if comp.is_dir():
            return comp
        # If brief moved to reference/YYYYMM or archive/YYYYMM, search research tree by id6
        brief_id6 = brief_info.get("id6")
        if isinstance(brief_id6, str) and brief_id6:
            rroot = _research_contract.resolve_research_root(repo_root)
            if rroot.is_dir():
                for cand in rroot.rglob(f"*{brief_id6}*.md"):
                    if _research_contract.companion_owner_stem(cand, rroot) is not None:
                        continue
                    c = _research_contract.companion_dir_for(cand)
                    if c.is_dir():
                        return c
    return None


def _supersede_old_run(
    repo_root: Path,
    old_entry: _synth_state.SynthRunEntry,
    old_run_doc: Dict[str, Any],
    old_companion: Optional[Path],
    new_run_id: str,
) -> None:
    """Supersede a non-terminal prior run while holding its per-run lock (R-25b (b))."""
    replayed = _synth_state.replay_run_state(old_entry.run_dir, fail_closed_state=False)
    old_records: Dict[str, Dict[str, Any]] = {}
    if replayed.valid:
        old_records.update(replayed.records)
    if isinstance(old_run_doc.get("records"), dict):
        for rid, rinfo in old_run_doc["records"].items():
            if rid not in old_records and isinstance(rinfo, dict):
                old_records[rid] = dict(rinfo)

    # Record superseded-by and transition old run to terminal 'superseded'
    _synth_state.append_event(
        old_entry.run_dir,
        "run-superseded",
        {"superseded_by": new_run_id},
        run_id=old_entry.run_id,
        companion_dir=old_companion,
        repo_root=repo_root,
    )
    _synth_state.update_run_state_status(
        old_entry.run_dir,
        "superseded",
        reason=f"superseded by {new_run_id}",
        extra={"superseded_by": new_run_id},
    )
    updated_old_run = copy.deepcopy(old_run_doc)
    updated_old_run["state"] = "superseded"
    updated_old_run["superseded_by"] = new_run_id
    _synth_state.atomic_write_json(
        old_entry.run_dir / _synth_state.RUN_FILENAME, updated_old_run
    )
    if old_companion is not None:
        _synth_state.mirror_companion_provenance(
            old_entry.run_dir,
            old_companion,
            repo_root=repo_root,
            run_doc=updated_old_run,
        )

    from agent_workflows import artifact_meta as _artifact_meta

    meta_ctx = _artifact_meta.legacy_context(repo_root)

    for rid, rec in sorted(old_records.items()):
        rec_type = rec.get("record_type")
        kind = rec.get("kind")
        run_role = rec.get("run_role")

        if rec_type == "research":
            if kind == "research-prompt" or run_role == "brief":
                continue
            try:
                st = _artifact_meta.read(rid, project_context=meta_ctx)
            except Exception:
                continue
            cur_status = st.status
            if cur_status in _research_contract.HOT_STATUSES:
                if (
                    kind in _synth_state.DEFERRED_BODY_RESEARCH_KINDS
                    and old_companion is not None
                ):
                    _synth_state.flush_deferred_body(repo_root, rid, old_companion)
                _synth_state.transition_research_record(
                    repo_root,
                    rid,
                    "archive",
                    outcome="informational",
                )
        elif rec_type == "spec":
            try:
                st = _artifact_meta.read(rid, project_context=meta_ctx)
            except Exception:
                continue
            cur_status = st.status
            if cur_status not in ("superseded", "implemented"):
                _synth_state.transition_working_spec(
                    repo_root,
                    rid,
                    "superseded",
                    message=f"superseded by synth run {new_run_id}",
                )


def _load_old_findings(old_companion: Optional[Path]) -> List[Dict[str, Any]]:
    if old_companion is None:
        return []
    fp = old_companion / "findings.json"
    if not fp.is_file():
        return []
    try:
        doc = json.loads(fp.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if isinstance(doc, dict) and isinstance(doc.get("findings"), list):
        return [f for f in doc["findings"] if isinstance(f, dict)]
    if isinstance(doc, list):
        return [f for f in doc if isinstance(f, dict)]
    return []


def _copy_reused_candidates(
    *,
    repo_root: Path,
    new_run_id: str,
    new_run_dir: Path,
    new_companion: Path,
    set_id: str,
    base_slug: str,
    kind: str,
    date_str: str,
    old_entry: _synth_state.SynthRunEntry,
    old_run_doc: Mapping[str, Any],
    old_companion: Optional[Path],
    reuse: str,
) -> Tuple[List[ReusedCandidateRecord], List[Dict[str, Any]], Dict[str, str]]:
    """Copy reused candidate records (and open findings under --reuse refine) into new records.

    NEVER copies any working document ('spec' or 'findings') or 'reconciliation-report' matrix
    from <old> into <new> (37jip-mej96 R-25b, AC-29).
    """
    if reuse == "none":
        return [], [], {}

    replayed = _synth_state.replay_run_state(old_entry.run_dir, fail_closed_state=False)
    old_records: Dict[str, Dict[str, Any]] = {}
    if replayed.valid:
        old_records.update(replayed.records)
    if isinstance(old_run_doc.get("records"), dict):
        for rid, rinfo in old_run_doc["records"].items():
            if rid not in old_records and isinstance(rinfo, dict):
                old_records[rid] = dict(rinfo)

    old_findings = _load_old_findings(old_companion) if reuse == "refine" else []
    old_loops = (
        old_run_doc.get("loops") if isinstance(old_run_doc.get("loops"), dict) else {}
    )

    reused_records: List[ReusedCandidateRecord] = []
    new_findings_all: List[Dict[str, Any]] = []
    reused_loops: Dict[str, str] = {}

    for old_id6, rec in sorted(old_records.items()):
        # Strictly candidates only (source-draft); NEVER spec, findings, or matrix (AC-29)
        if rec.get("record_type") != "research":
            continue
        if rec.get("kind") != "source-draft":
            continue
        if rec.get("run_role") not in ("candidate", "imported-candidate"):
            continue

        target_rev = 0 if reuse == "generate" else int(rec.get("revision", 0))
        rev_key = f"r{target_rev:02d}"
        if old_companion is None:
            raise SynthFreezeError(
                "reuse-source-missing",
                f"cannot reuse candidate {old_id6}: brief companion for {old_entry.run_id} not found",
                exit_code=2,
            )
        rev_file = old_companion / "revisions" / f"{old_id6}-{rev_key}.md"
        if not rev_file.is_file():
            raise SynthFreezeError(
                "reuse-source-missing",
                f"cannot reuse candidate {old_id6}@{rev_key}: revision file missing",
                exit_code=2,
            )
        body = rev_file.read_text(encoding="utf-8")
        actual_sha = _synth_state.sha256_text(body)

        # Verify digest match against recorded digest
        expected_sha: Optional[str] = None
        rev_shas = rec.get("revision_sha256s")
        if isinstance(rev_shas, dict) and isinstance(rev_shas.get(rev_key), str):
            expected_sha = rev_shas[rev_key]
        elif target_rev == int(rec.get("revision", 0)) and isinstance(
            rec.get("body_sha256"), str
        ):
            expected_sha = rec["body_sha256"]

        if expected_sha is not None and actual_sha != expected_sha:
            raise SynthFreezeError(
                "reuse-digest-mismatch",
                f"candidate {old_id6}@{rev_key} digest mismatch "
                f"(expected {expected_sha}, got {actual_sha})",
                exit_code=2,
            )

        reused_from_ref = f"{old_id6}@r{target_rev}"
        published = _synth_state.publish_research_record(
            repo_root,
            new_run_dir,
            set_id=set_id,
            kind="source-draft",
            slug=base_slug,
            summary=f"Reused candidate from {reused_from_ref}",
            body=body,
            run_role=str(rec.get("run_role") or "candidate"),
            run_kind=kind,
            participant=rec.get("participant"),
            ace=rec.get("ace"),
            model=rec.get("model"),
            identity_class=rec.get("identity_class"),
            isolation=rec.get("isolation"),
            assurance=rec.get("assurance"),
            reused_from=reused_from_ref,
            date_str=date_str,
            companion_dir=new_companion,
            target_status="active",
            run_id=new_run_id,
        )

        copied_for_doc: List[Dict[str, Any]] = []
        prior_loop_outcome: Optional[str] = None
        if reuse == "refine":
            f_seq = 0
            for f in old_findings:
                f_doc = str(f.get("doc_id6") or "")
                f_id = str(f.get("id") or "")
                belongs = (f_doc == old_id6) or f_id.startswith(f"{old_id6}.")
                if not belongs:
                    continue
                disp = str(f.get("disposition") or "open")
                if disp in CLOSED_FINDING_DISPOSITIONS:
                    continue
                f_seq += 1
                new_f = copy.deepcopy(f)
                new_f["id"] = f"{published.id6}.F{f_seq:02d}"
                new_f["doc_id6"] = published.id6
                new_f["was"] = f_id
                copied_for_doc.append(new_f)
                new_findings_all.append(new_f)

            loop_entry = old_loops.get(old_id6)
            if isinstance(loop_entry, dict) and isinstance(
                loop_entry.get("outcome"), str
            ):
                prior_loop_outcome = loop_entry["outcome"]
            elif isinstance(loop_entry, str):
                prior_loop_outcome = loop_entry
            if prior_loop_outcome is not None:
                reused_loops[published.id6] = prior_loop_outcome

        reused_records.append(
            ReusedCandidateRecord(
                old_id6=old_id6,
                old_revision=target_rev,
                reused_from=reused_from_ref,
                new_record=published,
                copied_findings=tuple(copied_for_doc),
                prior_loop_outcome=prior_loop_outcome,
            )
        )

    return reused_records, new_findings_all, reused_loops


def _build_reused_freeze_result(
    existing: _synth_state.SynthRunEntry,
    repo_root: Path,
) -> FreezeResult:
    run_doc = _load_run_doc(existing.run_dir, repo_root)
    brief_info = run_doc.get("brief") or {}
    brief_path = str(brief_info.get("path") or existing.brief_path or "")
    bp = Path(brief_path)
    if not bp.is_absolute():
        bp = Path(repo_root) / bp
    comp = _research_contract.companion_dir_for(bp)
    return FreezeResult(
        run_id=existing.run_id,
        run_dir=existing.run_dir,
        state=existing.state,
        set_id=existing.set_id,
        slug=str(run_doc.get("slug") or ""),
        kind=existing.kind,
        date_str=str(run_doc.get("date") or ""),
        as_of=str(run_doc.get("as_of") or ""),
        source_commit=str(run_doc.get("source_commit") or ""),
        request_digest=str(
            run_doc.get("request_digest") or existing.request_digest or ""
        ),
        config_digest=str(run_doc.get("config_digest") or ""),
        brief_id6=str(brief_info.get("id6") or existing.brief_id6 or ""),
        brief_path=brief_path,
        companion_dir=comp,
        request_id=existing.request_id,
        request_id_reused=True,
        prepared_prompts=dict(run_doc.get("prepared_prompts") or {}),
        warnings=tuple(run_doc.get("warnings") or ()),
    )


# ==================================================================================================
# 5. Top-level freeze_run coordinator (E-02 & E-03)
# ==================================================================================================


def freeze_run(
    *,
    repo_root: Path,
    resolved_config: Union[_synth_config.ResolvedSynthConfig, Mapping[str, Any]],
    brief_path: Optional[Union[str, Path]] = None,
    brief_text: Optional[str] = None,
    stdin_stream: Optional[Any] = None,
    slug: Optional[str] = None,
    set_id: Optional[str] = None,
    kind: str = "spec",
    as_of: Optional[str] = None,
    source_commit: Optional[str] = None,
    freeze_worktree: bool = False,
    repo_paths: Sequence[str] = (),
    external_sources: Sequence[Union[str, Path]] = (),
    source_scopes: Sequence[str] = (),
    request_id: Optional[str] = None,
    prepare_only: bool = False,
    prompt_renderer: Optional[PromptRenderer] = None,
    templates: Sequence[Mapping[str, Any]] = (),
    from_run: Optional[str] = None,
    reuse: str = "none",
    allow_leaks: bool = False,
    engine_version: str = SYNTH_ENGINE_VERSION,
    now_utc: Optional[datetime.datetime] = None,
    repo_lock_timeout: float = DEFAULT_REPO_LOCK_TIMEOUT,
    budgets: Optional[Mapping[str, Mapping[str, Any]]] = None,
) -> FreezeResult:
    """Validate, lock, idempotently freeze, and optionally supersede/reuse a synth run.

    Enforces exact pre-freeze validation order (brief -> obligations -> --reuse commit check ->
    packet & --source-scope -> canonical request digest), then acquires the repository-wide
    non-blocking polled .synth.lock to check:
      (a) --request-id idempotency (same digest -> request_id_reused=True; different -> conflict);
      (b) set-busy (excluding --from-run);
      (c) --from-run non-blocking lock acquisition before minting <new> or mutating <old>.
    """
    repo = Path(repo_root)

    if reuse not in REUSE_MODES:
        raise SynthFreezeError(
            "invalid-reuse",
            f"--reuse must be one of {sorted(REUSE_MODES)} (got {reuse!r})",
            exit_code=2,
        )
    if from_run is None and reuse != "none":
        raise SynthFreezeError(
            "invalid-reuse",
            "--reuse requires --from-run <run>",
            exit_code=2,
        )

    validated_req_id = validate_request_id(request_id)

    # 1. Validate brief inputs, UTF-8, <=256 KiB, leaks, slug, setid, obligations, as_of
    brief = ingest_brief(
        repo_root=repo,
        brief_path=brief_path,
        brief_text=brief_text,
        stdin_stream=stdin_stream,
        slug=slug,
        set_id=set_id,
        kind=kind,
        as_of=as_of,
        now_utc=now_utc,
        allow_leaks=allow_leaks,
    )

    # 2. Resolve --from-run metadata and validate commit inheritance BEFORE mutating anything
    old_entry: Optional[_synth_state.SynthRunEntry] = None
    old_run_doc: Optional[Dict[str, Any]] = None
    old_companion: Optional[Path] = None
    eff_source_commit_arg = source_commit

    if from_run is not None:
        old_entry = _synth_state.resolve_run_selector(repo, from_run, mutating=False)
        old_run_doc = _load_run_doc(old_entry.run_dir, repo)
        old_companion = _resolve_old_companion(old_run_doc, repo)
        old_commit = str(old_run_doc.get("source_commit") or "")
        if reuse in ("generate", "refine"):
            if not old_commit:
                raise SynthFreezeError(
                    "corrupt-run-state",
                    f"prior run {old_entry.run_id} has no recorded source_commit",
                    exit_code=2,
                )
            if source_commit is not None:
                explicit_sha, _ = resolve_source_commit(
                    repo, source_commit=source_commit, freeze_worktree=False
                )
                if explicit_sha != old_commit:
                    raise SynthFreezeError(
                        "commit-mismatch-under-reuse",
                        f"--source-commit {source_commit!r} ({explicit_sha}) differs from "
                        f"prior run {old_entry.run_id}'s frozen commit ({old_commit})",
                        exit_code=2,
                        detail={
                            "old_run_id": old_entry.run_id,
                            "old_commit": old_commit,
                            "requested_commit": explicit_sha,
                        },
                    )
            eff_source_commit_arg = old_commit

    # 3. Resolve frozen commit and build source packet with --source-scope enforcement
    commit_sha, commit_warnings = resolve_source_commit(
        repo,
        source_commit=eff_source_commit_arg,
        freeze_worktree=freeze_worktree,
    )
    packet = build_source_packet(
        repo,
        source_commit=commit_sha,
        repo_paths=repo_paths,
        external_sources=external_sources,
        source_scopes=source_scopes,
        allow_leaks=allow_leaks,
    )

    # 4. Compute canonical config & request digests
    cfg_payload = _normalize_config_payload(resolved_config)
    cfg_digest = compute_config_digest(cfg_payload, budgets=budgets)
    req_digest = compute_request_digest(
        brief=brief,
        packet=packet,
        resolved_config=cfg_payload,
        budgets=budgets,
        templates=templates,
        engine_version=engine_version,
        from_run_id=old_entry.run_id if old_entry is not None else None,
        reuse=reuse,
    )

    all_warnings: List[str] = list(brief.warnings)
    for w in commit_warnings:
        if w not in all_warnings:
            all_warnings.append(w)

    # 5. Hold repo-wide .synth.lock strictly during idempotency check, set-busy, and run creation
    with acquire_repo_synth_lock(repo, timeout=repo_lock_timeout):
        existing_runs = _synth_state.list_synth_runs(repo)

        # (a) --request-id idempotency FIRST (even while first run is non-terminal on same setid)
        if validated_req_id is not None:
            for er in existing_runs:
                if er.request_id == validated_req_id:
                    if er.request_digest == req_digest:
                        return _build_reused_freeze_result(er, repo)
                    raise SynthFreezeError(
                        "request-id-conflict",
                        f"--request-id {validated_req_id!r} was already used by run {er.run_id} "
                        "with a different frozen request",
                        exit_code=2,
                        detail={
                            "request_id": validated_req_id,
                            "existing_run_id": er.run_id,
                        },
                    )

        # (b) set-busy check SECOND (excluding --from-run)
        exempt_id = old_entry.run_id if old_entry is not None else None
        busy_runs = [
            er
            for er in existing_runs
            if er.set_id == brief.set_id
            and not er.is_terminal
            and er.run_id != exempt_id
        ]
        if busy_runs:
            raise SynthFreezeError(
                "set-busy",
                f"set {brief.set_id!r} already has an active synth run "
                f"({busy_runs[0].run_id} in state {busy_runs[0].state})",
                exit_code=2,
                detail={
                    "set_id": brief.set_id,
                    "blocking_runs": [r.run_id for r in busy_runs],
                },
            )

        # (c) If --from-run is given, acquire <old>'s per-run lock non-blocking BEFORE minting <new>
        old_lock: Optional[_synth_state.RunLockHandle] = None
        if old_entry is not None:
            assert old_run_doc is not None
            old_lock = _synth_state.acquire_run_lock(old_entry.run_dir)
            try:
                old_live_state = _synth_state.load_run_state(old_entry.run_dir).get(
                    "state", old_entry.state
                )
                if old_live_state == "running":
                    raise SynthFreezeError(
                        "run-locked",
                        f"cannot supersede run {old_entry.run_id}: run is currently running",
                        exit_code=2,
                        detail={"old_run_id": old_entry.run_id, "state": "running"},
                    )
            except Exception:
                old_lock.release()
                raise

        try:
            initial_state = "prepared" if prepare_only else "running"
            new_run_id, new_run_dir = _synth_state.create_run_dir(
                repo,
                set_id=brief.set_id,
                kind=brief.kind,
                state=initial_state,
                request_id=validated_req_id,
                request_digest=req_digest,
            )

            superseded_run_id: Optional[str] = None
            if old_entry is not None and old_run_doc is not None:
                old_live_state = _synth_state.load_run_state(old_entry.run_dir).get(
                    "state", old_entry.state
                )
                if not _synth_state.is_terminal_state(str(old_live_state)):
                    _supersede_old_run(
                        repo, old_entry, old_run_doc, old_companion, new_run_id
                    )
                    superseded_run_id = old_entry.run_id

            # Resolve Set date across BOTH trees (preserving existing Set date)
            today_compact = (
                now_utc or datetime.datetime.now(datetime.timezone.utc)
            ).strftime("%Y%m%d")
            set_date = _synth_state.resolve_set_date(
                repo, brief.set_id, default_date=today_compact
            )

            # Record run-created event before publishing records
            _synth_state.append_event(
                new_run_dir,
                "run-created",
                {
                    "set_id": brief.set_id,
                    "slug": brief.base_slug,
                    "kind": brief.kind,
                    "state": initial_state,
                    "source_commit": commit_sha,
                    "request_id": validated_req_id,
                    "request_digest": req_digest,
                    "from_run": old_entry.run_id if old_entry is not None else None,
                    "reuse": reuse,
                },
                run_id=new_run_id,
                repo_root=repo,
            )

            # Publish frozen brief record via owner verb (mints id6, creates <C>)
            brief_summary = brief.title.strip()
            if not _attention_contract.is_safe_descriptive(brief_summary):
                brief_summary = brief_summary[
                    : _attention_contract.MAX_DESCRIPTIVE_LEN
                ].strip()
            if not _attention_contract.is_safe_descriptive(brief_summary):
                brief_summary = brief.base_slug

            brief_record = _synth_state.publish_research_record(
                repo,
                new_run_dir,
                set_id=brief.set_id,
                kind="research-prompt",
                slug=brief.brief_slug,
                summary=brief_summary,
                body=brief.to_brief_record_body(),
                run_role="brief",
                run_kind=brief.kind,
                date_str=set_date,
                allow_leaks=allow_leaks,
                run_id=new_run_id,
            )
            assert brief_record.companion_dir is not None
            comp_dir = brief_record.companion_dir

            # Persist <C>/obligations.json, <C>/packet.json, and <C>/sources/*
            _synth_state.atomic_write_json(
                comp_dir / "obligations.json",
                brief.obligations.to_companion_doc(kind=brief.kind),
            )
            for rel_ext, ext_bytes in packet.external_payloads.items():
                _synth_state.atomic_write_bytes(comp_dir / rel_ext, ext_bytes)
            packet_doc = packet.to_companion_doc()
            _synth_state.atomic_write_json(comp_dir / "packet.json", packet_doc)

            # Copy reused candidates (and open findings under --reuse refine)
            reused_candidates: List[ReusedCandidateRecord] = []
            reused_findings: List[Dict[str, Any]] = []
            reused_loops: Dict[str, str] = {}
            if old_entry is not None and old_run_doc is not None and reuse != "none":
                (
                    reused_candidates,
                    reused_findings,
                    reused_loops,
                ) = _copy_reused_candidates(
                    repo_root=repo,
                    new_run_id=new_run_id,
                    new_run_dir=new_run_dir,
                    new_companion=comp_dir,
                    set_id=brief.set_id,
                    base_slug=brief.base_slug,
                    kind=brief.kind,
                    date_str=set_date,
                    old_entry=old_entry,
                    old_run_doc=old_run_doc,
                    old_companion=old_companion,
                    reuse=reuse,
                )

            if reused_findings:
                _synth_state.atomic_write_json(
                    comp_dir / "findings.json",
                    {
                        "synth_schema": _synth_state.SYNTH_SCHEMA_VERSION,
                        "run_id": new_run_id,
                        "findings": reused_findings,
                    },
                )

            # Render pre-dispatch prompts under --prepare-only via injectable callback
            prepared_prompts: Dict[str, Dict[str, Any]] = {}
            if prepare_only and prompt_renderer is not None:
                render_ctx = PromptRenderContext(
                    run_id=new_run_id,
                    set_id=brief.set_id,
                    slug=brief.base_slug,
                    kind=brief.kind,
                    as_of=brief.as_of,
                    brief_id6=brief_record.id6,
                    brief_body=brief.to_brief_record_body(),
                    obligations=brief.obligations.obligations,
                    source_commit=commit_sha,
                    packet=packet_doc,
                    resolved_config=cfg_payload,
                    companion_dir=comp_dir,
                    run_dir=new_run_dir,
                )
                rendered_map = prompt_renderer(render_ctx)
                prompts_dir = comp_dir / "prompts"
                prompts_dir.mkdir(parents=True, exist_ok=True)
                for raw_fname, prompt_text in sorted(rendered_map.items()):
                    safe_fname = _validate_prompt_filename(raw_fname)
                    p_dst = prompts_dir / safe_fname
                    _synth_state.atomic_write_text(p_dst, prompt_text)
                    p_bytes = prompt_text.encode("utf-8")
                    prepared_prompts[safe_fname] = {
                        "path": f"prompts/{safe_fname}",
                        "sha256": _synth_state.sha256_bytes(p_bytes),
                        "bytes": len(p_bytes),
                    }
                _synth_state.append_event(
                    new_run_dir,
                    "prompts-prepared",
                    {
                        "count": len(prepared_prompts),
                        "prompts": copy.deepcopy(prepared_prompts),
                    },
                    run_id=new_run_id,
                    companion_dir=comp_dir,
                    repo_root=repo,
                )

            # Assemble frozen run.json
            records_index: Dict[str, Dict[str, Any]] = {
                brief_record.id6: brief_record.to_dict()
            }
            for rc in reused_candidates:
                records_index[rc.new_record.id6] = rc.new_record.to_dict()

            run_doc: Dict[str, Any] = {
                "synth_schema": _synth_state.SYNTH_SCHEMA_VERSION,
                "run_id": new_run_id,
                "state": initial_state,
                "kind": brief.kind,
                "set_id": brief.set_id,
                "slug": brief.base_slug,
                "date": set_date,
                "as_of": brief.as_of,
                "created_at": _synth_state.utc_now_iso(),
                "source_commit": commit_sha,
                "source_scope": list(packet.source_scope),
                "request_id": validated_req_id,
                "request_digest": req_digest,
                "config_digest": cfg_digest,
                "engine_version": str(engine_version),
                "brief": {
                    "id6": brief_record.id6,
                    "path": brief_record.rel_path,
                    "sha256": brief.sha256,
                    "bytes": len(brief.raw_bytes),
                    "source_kind": brief.source_kind,
                    "title": brief.title,
                    "obligation_count": len(brief.obligations.obligations),
                },
                "packet": packet_doc,
                "resolved_config": cfg_payload,
                "templates": [dict(t) for t in templates],
                "records": records_index,
                "prepared_prompts": prepared_prompts,
                "from_run": old_entry.run_id if old_entry is not None else None,
                "reuse": reuse,
                "reused_candidates": [rc.to_dict() for rc in reused_candidates],
                "loops": {
                    cid: {"outcome": outcome} for cid, outcome in reused_loops.items()
                },
                "warnings": list(all_warnings),
            }

            _synth_state.atomic_write_json(
                new_run_dir / _synth_state.RUN_FILENAME, run_doc
            )
            _synth_state.update_run_state_status(
                new_run_dir,
                initial_state,
                extra={
                    "brief_id6": brief_record.id6,
                    "brief_path": brief_record.rel_path,
                    "request_id": validated_req_id,
                    "request_digest": req_digest,
                    "config_digest": cfg_digest,
                },
            )
            _synth_state.append_event(
                new_run_dir,
                "run-frozen",
                {
                    "set_id": brief.set_id,
                    "kind": brief.kind,
                    "state": initial_state,
                    "brief_id6": brief_record.id6,
                    "brief_path": brief_record.rel_path,
                    "request_digest": req_digest,
                    "config_digest": cfg_digest,
                    "source_commit": commit_sha,
                    "reused_count": len(reused_candidates),
                },
                run_id=new_run_id,
                companion_dir=comp_dir,
                repo_root=repo,
            )
            _synth_state.mirror_companion_provenance(
                new_run_dir,
                comp_dir,
                repo_root=repo,
                run_doc=run_doc,
            )

            return FreezeResult(
                run_id=new_run_id,
                run_dir=new_run_dir,
                state=initial_state,
                set_id=brief.set_id,
                slug=brief.base_slug,
                kind=brief.kind,
                date_str=set_date,
                as_of=brief.as_of,
                source_commit=commit_sha,
                request_digest=req_digest,
                config_digest=cfg_digest,
                brief_id6=brief_record.id6,
                brief_path=brief_record.rel_path,
                companion_dir=comp_dir,
                request_id=validated_req_id,
                request_id_reused=False,
                prepared_prompts=prepared_prompts,
                reused_candidates=tuple(reused_candidates),
                superseded_run_id=superseded_run_id,
                warnings=tuple(all_warnings),
            )
        finally:
            if old_lock is not None:
                old_lock.release()
