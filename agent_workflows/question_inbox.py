"""Per-run question and answer inbox through one shared answer writer.

Spec 21bis-mex58 R9.1, R9.2, R4a.1, R5.4, R5.6 (qchan-03 19niq-dom55).
Provides durable per-question files under ``questions/<qid>.json``, guarded answers under
``answers/<qid>.json``, status transitions (open -> answered | stale), projection rendering
to ``open-questions.md``, and atomic concurrency controls.
"""

from __future__ import annotations

import json
import os
import re
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, NamedTuple, Optional, Sequence

from filelock import FileLock

from agent_workflows import question_schema, set_records

# Run-scoped question id grammar (defined once in question_schema.RUN_QID_PATTERN):
# e.g. '01-19niq-dom55-a1-q1', '04-57xaf-ruv70-a2-cache_size', '01-43bim-tox82-a1-topic'
QID_PATTERN = question_schema.RUN_QID_PATTERN
QID_RE = question_schema.RUN_QID_RE

QUESTION_SCHEMA_V1 = "aw.question/v1"
QUESTION_SCHEMA = question_schema.QUESTION_SCHEMA_V2
ANSWER_SCHEMA = "aw.answer/v1"

QUESTION_STATUS_OPEN = "open"
QUESTION_STATUS_ANSWERED = "answered"
QUESTION_STATUS_STALE = "stale"
VALID_QUESTION_STATUSES = frozenset(
    (QUESTION_STATUS_OPEN, QUESTION_STATUS_ANSWERED, QUESTION_STATUS_STALE)
)

MAX_ANSWER_LENGTH = 4000
MAX_CHANNEL_LENGTH = 200
MAX_SENDER_LENGTH = 200


question_fingerprint_v2 = question_schema.question_fingerprint_v2


def question_fingerprint(text: str, options: Any = None) -> str:
    """Compute question fingerprint using shared implementation.

    Extracts option label strings when ``options`` contains ``aw.question/v2``
    option mappings so v1 string lists and v2 object lists yield identical
    fingerprints while preserving delegation to ``runner_shared.question_fingerprint``.
    """
    from agent_workflows import runner_shared

    normalized_options = options
    if (
        isinstance(options, Sequence)
        and not isinstance(options, (str, bytes))
        and any(isinstance(opt, Mapping) for opt in options)
    ):
        normalized_options = question_schema.option_labels({"options": options})
    return runner_shared.question_fingerprint(text, normalized_options)


class AnswerResult(NamedTuple):
    """Result of attempting to write an answer to a question."""

    status: str  # "recorded", "already", "rejected"
    reason: str
    path: Optional[Path] = None
    answer: Optional[dict[str, Any]] = None

    @property
    def recorded(self) -> bool:
        return self.status == "recorded"

    @property
    def already(self) -> bool:
        return self.status == "already"

    @property
    def rejected(self) -> bool:
        return self.status == "rejected"


class QuestionGroupMember(dict):
    """A member question in a QuestionGroup."""

    def __init__(
        self,
        question_id: str,
        artifact_id6: str,
        action: str,
        artifact_hash: str,
        position: int = 0,
        **extra: Any,
    ) -> None:
        super().__init__(
            question_id=question_id,
            artifact_id6=artifact_id6,
            action=action,
            artifact_hash=artifact_hash,
            position=position,
            **extra,
        )

    @property
    def question_id(self) -> str:
        return self["question_id"]

    @property
    def artifact_id6(self) -> str:
        return self["artifact_id6"]

    @property
    def action(self) -> str:
        return self["action"]

    @property
    def artifact_hash(self) -> str:
        return self["artifact_hash"]

    @property
    def position(self) -> int:
        return self.get("position", 0)

    @property
    def raw(self) -> dict[str, Any]:
        val = self.get("raw")
        return val if isinstance(val, dict) else self

    @property
    def blocking(self) -> bool:
        return bool(self.get("blocking", True))


class QuestionGroup:
    """A deduplicated group of questions sharing a fingerprint and collision guard."""

    def __init__(
        self,
        group_id: str,
        fingerprint: str,
        text: str,
        options: list[str] | None,
        allow_free_text: bool,
        members: list[Any],
        unblock_count: int = 0,
        option_details: list[str] | None = None,
        recommendation: str | None = None,
        recommendation_strength: str | None = None,
        uncertainty: str | None = None,
        evidence: list[str] | None = None,
        *,
        subject_and_purpose: str | None = None,
        question_kind: str | None = None,
        options_v2: list[dict[str, str]] | None = None,
        recommendation_obj: dict[str, Any] | None = None,
        recommendation_absence_reason: str | None = None,
        set_id: str = "",
        schema: str = QUESTION_SCHEMA_V1,
    ) -> None:
        self.group_id = group_id
        self.fingerprint = fingerprint
        self.subject_and_purpose = (
            subject_and_purpose if subject_and_purpose is not None else text
        )
        self.text = text if text else self.subject_and_purpose
        self.options = options
        self.allow_free_text = allow_free_text
        self.members = [
            m if isinstance(m, QuestionGroupMember) else QuestionGroupMember(**m)
            for m in members
        ]
        self.unblock_count = unblock_count
        self.option_details = list(option_details) if option_details else None
        self.recommendation = recommendation or None
        self.recommendation_strength = recommendation_strength or None
        self.uncertainty = uncertainty or None
        self.evidence = list(evidence) if evidence else []
        self.question_kind = (
            question_kind
            if question_kind is not None
            else ("choice" if options else "free_text")
        )
        self.options_v2: list[dict[str, str]] = (
            [dict(o) for o in options_v2] if options_v2 else []
        )
        self.recommendation_obj: dict[str, Any] | None = (
            dict(recommendation_obj)
            if isinstance(recommendation_obj, Mapping)
            else None
        )
        self.recommendation_absence_reason: str | None = (
            recommendation_absence_reason or None
        )
        self.set_id = str(set_id or "")
        self.schema = str(schema or QUESTION_SCHEMA_V1)

    @property
    def raisers(self) -> list[str]:
        return sorted({m.artifact_id6 for m in self.members if m.artifact_id6})

    @property
    def member_count(self) -> int:
        return len(self.members)

    @property
    def oq_id(self) -> str:
        return self.members[0].question_id if self.members else ""

    @property
    def heading(self) -> str:
        return self.text

    @property
    def artifact_id6(self) -> str:
        return self.members[0].artifact_id6 if self.members else ""

    @property
    def blocking(self) -> bool:
        return any(m.blocking for m in self.members)

    def __getitem__(self, key: str) -> Any:
        return getattr(self, key)

    def get(self, key: str, default: Any = None) -> Any:
        return getattr(self, key, default)

    def __repr__(self) -> str:
        return (
            f"QuestionGroup(group_id={self.group_id!r}, "
            f"members={len(self.members)}, unblock_count={self.unblock_count})"
        )


class ArtifactContext(NamedTuple):
    """Resolved display metadata for one artifact referenced by a QuestionGroupMember."""

    set_id: str
    artifact_id: str
    title: str
    artifact_type: str
    rel_path: str
    summary: str = ""


MAX_ARTIFACT_SUMMARY_LENGTH = 240

_HEADING_TYPE_PREFIX_RE = re.compile(
    r"^(?:IPD|Spec|Specification|Backlog|Research|Release):\s*", re.IGNORECASE
)
_FILENAME_PARTS_RE = re.compile(
    r"^[0-9]{8}-(?P<set_id>[A-Za-z0-9_-]+)-[0-9]{2,}-(?P<aid>[A-Za-z0-9-]+?)(?:-(?P<slug>.+))?$"
)
_SHORT_DESC_BULLET_RE = re.compile(r"^-\s*Short-Description:\s*(.+)$", re.IGNORECASE)
_SUMMARY_SECTION_RE = re.compile(r"^##\s+(Summary|Goal|Scope)\s*$", re.IGNORECASE)
_INLINE_HTML_COMMENT_RE = re.compile(r"<!--.*?-->")
_SENTENCE_END_RE = re.compile(r"[.!?][\"'\)\]]*(?=\s|$)")


def format_artifact_type_label(artifact_type: Any) -> str:
    """Map internal artifact type names to plain-language labels (14maq-vav20 R2.3)."""
    from agent_workflows import question_render

    return question_render.format_artifact_type_label(artifact_type)


def _cap_artifact_summary(
    text: Any, *, max_len: int = MAX_ARTIFACT_SUMMARY_LENGTH
) -> str:
    """Collapse an artifact summary onto one safe line capped cleanly at ``max_len`` chars."""
    clean = _clean_single_line_for_answers_file(text)
    if len(clean) <= max_len:
        return clean
    cut = clean[: max_len - 3].rstrip()
    if " " in cut:
        word_cut = cut.rsplit(" ", 1)[0].rstrip(" ,;:-")
        if len(word_cut) >= max_len // 2:
            cut = word_cut
    return f"{cut}..."


def _extract_first_sentence(
    text: str, *, max_len: int = MAX_ARTIFACT_SUMMARY_LENGTH
) -> str:
    """Return the first plain-language sentence from ``text``, capped at ``max_len`` chars."""
    clean = _clean_single_line_for_answers_file(text)
    if not clean:
        return ""
    sentence = clean
    for match in _SENTENCE_END_RE.finditer(clean):
        prefix = clean[: match.end()].strip()
        low = prefix.lower()
        if low.endswith((" e.g.", " i.e.", " vs.")) or low in ("e.g.", "i.e.", "vs."):
            continue
        sentence = prefix
        break
    return _cap_artifact_summary(sentence, max_len=max_len)


def _extract_artifact_summary(disk_path: Path) -> str:
    """Extract a one-sentence plain-language summary from an artifact Markdown file.

    Prefers ``- Short-Description:``, then the first plain-language sentence under
    ``## Summary``, ``## Goal``, or ``## Scope`` (skipping YAML front matter, HTML
    comments such as ``<!-- aw-managed: ... -->``, fenced code blocks, and ``> ``
    blockquote notes). Returns ``""`` on unreadable files or when no summary is found.
    """
    short_desc = ""
    section_paragraphs: dict[str, list[str]] = {}
    section_closed: set[str] = set()
    active_section: str | None = None
    in_frontmatter = False
    in_html_comment = False
    in_code_fence = False

    try:
        with disk_path.open("r", encoding="utf-8", errors="replace") as handle:
            for idx, raw_line in enumerate(handle):
                if idx > 250:
                    break
                stripped = raw_line.strip()

                if idx == 0 and stripped == "---":
                    in_frontmatter = True
                    continue
                if in_frontmatter:
                    if stripped == "---":
                        in_frontmatter = False
                    continue

                if in_html_comment:
                    if "-->" in stripped:
                        after = stripped.split("-->", 1)[1].strip()
                        in_html_comment = False
                        if not after:
                            continue
                        stripped = after
                    else:
                        continue

                if "<!--" in stripped:
                    stripped = _INLINE_HTML_COMMENT_RE.sub("", stripped).strip()
                    if "<!--" in stripped:
                        before = stripped.split("<!--", 1)[0].strip()
                        in_html_comment = True
                        if not before:
                            continue
                        stripped = before
                    if not stripped:
                        continue

                if stripped.startswith("```"):
                    if active_section and section_paragraphs.get(active_section):
                        section_closed.add(active_section)
                    in_code_fence = not in_code_fence
                    continue
                if in_code_fence:
                    continue

                if stripped.startswith(">"):
                    if active_section and section_paragraphs.get(active_section):
                        section_closed.add(active_section)
                    continue

                if not short_desc:
                    m_short = _SHORT_DESC_BULLET_RE.match(stripped)
                    if m_short:
                        cand = _cap_artifact_summary(m_short.group(1))
                        if cand:
                            short_desc = cand
                        continue

                if stripped.startswith("#"):
                    m_sec = _SUMMARY_SECTION_RE.match(stripped)
                    active_section = m_sec.group(1).lower() if m_sec else None
                    continue

                if active_section is None or active_section in section_closed:
                    continue

                if not stripped:
                    if section_paragraphs.get(active_section):
                        section_closed.add(active_section)
                    continue

                if stripped.startswith(("|", "---", "***")):
                    if section_paragraphs.get(active_section):
                        section_closed.add(active_section)
                    continue

                line_text = stripped
                if line_text.startswith(("- ", "* ")):
                    if section_paragraphs.get(active_section):
                        section_closed.add(active_section)
                        continue
                    line_text = line_text[2:].strip()
                    if not line_text:
                        continue

                section_paragraphs.setdefault(active_section, []).append(line_text)
    except OSError:
        return ""

    if short_desc:
        return short_desc
    for key in ("summary", "goal", "scope"):
        lines = section_paragraphs.get(key)
        if lines:
            extracted = _extract_first_sentence(" ".join(lines))
            if extracted:
                return extracted
    return ""


def _infer_artifact_type_from_path(rel_path: str) -> str:
    low = rel_path.lower().replace("\\", "/")
    if low.endswith(".ipd.md") or "/plans/" in f"/{low}":
        return "ipd"
    if low.endswith(".spec.md") or "/specs/" in f"/{low}":
        return "spec"
    if low.endswith(".backlog.md") or "/backlog/" in f"/{low}":
        return "backlog"
    if low.endswith(".research.md") or "/research/" in f"/{low}":
        return "research"
    if low.endswith(".release.md") or "/releases/" in f"/{low}":
        return "release"
    return ""


def _extract_heading_title(path: Path) -> str:
    try:
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            in_frontmatter = False
            for idx, raw_line in enumerate(handle):
                if idx > 80:
                    break
                stripped = raw_line.strip()
                if idx == 0 and stripped == "---":
                    in_frontmatter = True
                    continue
                if in_frontmatter:
                    if stripped == "---":
                        in_frontmatter = False
                    continue
                if stripped.startswith("# "):
                    heading = stripped[2:].strip()
                    heading = _HEADING_TYPE_PREFIX_RE.sub("", heading).strip()
                    if heading:
                        return heading
    except OSError:
        return ""
    return ""


def _parse_filename_fallbacks(rel_path: str, artifact_id: str) -> tuple[str, str]:
    """Return ``(set_id_guess, title_guess)`` from a conforming artifact filename."""
    name = Path(rel_path).name
    for suffix in (
        ".ipd.md",
        ".spec.md",
        ".backlog.md",
        ".research.md",
        ".release.md",
        ".md",
    ):
        if name.lower().endswith(suffix):
            name = name[: -len(suffix)]
            break
    if artifact_id and f"-{artifact_id}-" in name:
        prefix, slug = name.split(f"-{artifact_id}-", 1)
        title_guess = slug.replace("-", " ").strip()
        prefix_parts = prefix.split("-")
        set_guess = ""
        if len(prefix_parts) >= 3 and prefix_parts[0].isdigit():
            cand = "-".join(prefix_parts[1:-1]).strip()
            if cand and cand != artifact_id:
                set_guess = cand
        return set_guess, title_guess
    match = _FILENAME_PARTS_RE.match(name)
    if match:
        cand_set = (match.group("set_id") or "").strip()
        cand_aid = (match.group("aid") or "").strip()
        slug = (match.group("slug") or "").strip()
        set_guess = "" if cand_set == cand_aid else cand_set
        return set_guess, slug.replace("-", " ").strip()
    return "", ""


def _to_repo_relative(raw_path: str, repo_path: Path | None) -> str:
    if not raw_path:
        return ""
    p = Path(raw_path)
    if repo_path is not None and p.is_absolute():
        try:
            return p.resolve().relative_to(repo_path).as_posix()
        except ValueError:
            return p.as_posix()
    return raw_path.replace("\\", "/")


def resolve_group_artifact_context(
    group: Any,
    *,
    state: Mapping[str, Any] | None = None,
    repo: Path | str | None = None,
) -> list[ArtifactContext]:
    """Resolve ``(set_id, artifact_id, title, artifact_type, rel_path, summary)`` for each group member.

    Consults the member's raw record, ``state["queue"]``, and ``.aw/records/meta/<id>.jsonl``
    via ``agent_workflows.artifact_meta`` when present, falling back to Markdown ``# `` headings,
    ``- Short-Description:`` / section summaries, and filename conventions. Never raises on
    missing or malformed files.
    """
    repo_path: Path | None = None
    if repo is not None:
        try:
            repo_path = Path(repo).resolve()
        except OSError:
            repo_path = None
    elif isinstance(state, Mapping) and state.get("repo"):
        try:
            repo_path = Path(str(state["repo"])).resolve()
        except OSError:
            repo_path = None

    queue_by_id: dict[str, Mapping[str, Any]] = {}
    if isinstance(state, Mapping) and isinstance(state.get("queue"), Sequence):
        for entry in state["queue"]:
            if isinstance(entry, Mapping):
                eid = str(entry.get("id6") or entry.get("artifact_id") or "").strip()
                if eid:
                    queue_by_id[eid] = entry

    group_set_id = str(getattr(group, "set_id", "") or "").strip()
    members = getattr(group, "members", None) or []
    contexts: list[ArtifactContext] = []

    for member in members:
        raw = getattr(member, "raw", None)
        raw_map: Mapping[str, Any] = (
            raw
            if isinstance(raw, Mapping)
            else (member if isinstance(member, Mapping) else {})
        )
        artifact_id = str(
            getattr(member, "artifact_id6", "")
            or raw_map.get("artifact_id")
            or raw_map.get("artifact_id6")
            or ""
        ).strip()
        q_entry = queue_by_id.get(artifact_id)

        set_id = str(
            raw_map.get("set_id")
            or (
                (q_entry.get("set") or q_entry.get("setid"))
                if q_entry is not None
                else ""
            )
            or group_set_id
            or ""
        ).strip()
        raw_rel = str(
            raw_map.get("artifact_path")
            or (
                (q_entry.get("configured_file") or q_entry.get("artifact_path"))
                if q_entry is not None
                else ""
            )
            or ""
        ).strip()
        rel_path = _to_repo_relative(raw_rel, repo_path)
        title = str(
            raw_map.get("title")
            or (q_entry.get("title") if q_entry is not None else "")
            or ""
        ).strip()
        artifact_type = str(
            raw_map.get("artifact_type")
            or (
                (q_entry.get("artifact_type") or q_entry.get("type"))
                if q_entry is not None
                else ""
            )
            or ""
        ).strip()
        summary = str(
            raw_map.get("short_description")
            or raw_map.get("summary")
            or (
                (q_entry.get("short_description") or q_entry.get("summary"))
                if q_entry is not None
                else ""
            )
            or ""
        ).strip()

        if repo_path is not None and artifact_id:
            try:
                from agent_workflows import artifact_meta as _meta

                ctx = _meta.legacy_context(repo_path)
                records_root = Path(ctx.logical_roots["records"])
                meta_file = records_root / "meta" / f"{artifact_id}.jsonl"
                if meta_file.is_file():
                    st = _meta.read(artifact_id, project_context=ctx)
                    if not set_id and st.set_id:
                        set_id = str(st.set_id).strip()
                    if not title and st.title:
                        title = str(st.title).strip()
                    if not artifact_type and st.type:
                        artifact_type = str(st.type).strip()
                    if not summary and st.short_description:
                        summary = str(st.short_description).strip()
                    if not rel_path and st.path:
                        rel_path = _to_repo_relative(
                            str((records_root / st.path).resolve()), repo_path
                        )
            except Exception:
                pass

        disk_path: Path | None = None
        if raw_rel:
            p_raw = Path(raw_rel)
            if p_raw.is_absolute():
                disk_path = p_raw
            elif repo_path is not None:
                disk_path = repo_path / p_raw
        elif rel_path and repo_path is not None:
            disk_path = repo_path / rel_path

        if not title and disk_path is not None and disk_path.is_file():
            title = _extract_heading_title(disk_path)

        if not summary and disk_path is not None and disk_path.is_file():
            summary = _extract_artifact_summary(disk_path)

        if summary:
            summary = _cap_artifact_summary(summary)

        if not artifact_type and rel_path:
            artifact_type = _infer_artifact_type_from_path(rel_path)

        if (not set_id or not title) and rel_path:
            fn_set, fn_title = _parse_filename_fallbacks(rel_path, artifact_id)
            if not set_id and fn_set:
                set_id = fn_set
            if not title and fn_title:
                title = fn_title

        contexts.append(
            ArtifactContext(
                set_id=set_id,
                artifact_id=artifact_id,
                title=title,
                artifact_type=artifact_type,
                rel_path=rel_path,
                summary=summary,
            )
        )

    return contexts


def format_group_affects(
    group: Any,
    *,
    state: Mapping[str, Any] | None = None,
    repo: Path | str | None = None,
) -> list[str]:
    """Format ``"<set-id or none>/<id> (<title>)"`` labels for multi-member groups."""
    contexts = resolve_group_artifact_context(group, state=state, repo=repo)
    labels: list[str] = []
    seen: set[str] = set()
    for ctx in contexts:
        set_disp = ctx.set_id or "none"
        aid_disp = ctx.artifact_id or "unknown"
        entry = (
            f"{set_disp}/{aid_disp} ({ctx.title})"
            if ctx.title
            else f"{set_disp}/{aid_disp}"
        )
        if entry not in seen:
            seen.add(entry)
            labels.append(entry)
    return labels


def group_to_question_v2(
    group: Any,
    *,
    state: Mapping[str, Any] | None = None,
    repo: Path | str | None = None,
) -> dict[str, Any]:
    """Convert a ``QuestionGroup`` to an ``aw.question/v2`` dict via ``read_question_v2``.

    Reads the primary member's raw record through ``read_question_v2`` when present,
    falling back cleanly to the group's attributes when ``members`` is empty or raw
    content is absent.
    """
    members = getattr(group, "members", None) or []
    primary = next(
        (
            m
            for m in members
            if isinstance(getattr(m, "raw", None), Mapping)
            and m.raw.get("schema") == QUESTION_SCHEMA
        ),
        members[0] if members else None,
    )

    contexts = (
        resolve_group_artifact_context(group, state=state, repo=repo) if members else []
    )
    primary_ctx = contexts[0] if contexts else None
    if primary is not None and contexts:
        for m, ctx in zip(members, contexts):
            if m is primary:
                primary_ctx = ctx
                break

    raw_primary = getattr(primary, "raw", None) if primary is not None else None
    if isinstance(raw_primary, Mapping) and (
        raw_primary.get("schema") == QUESTION_SCHEMA
        or "subject_and_purpose" in raw_primary
        or "text" in raw_primary
    ):
        v2 = read_question_v2(raw_primary)
        if not v2.get("qid"):
            v2["qid"] = str(
                v2.get("question_id")
                or getattr(primary, "question_id", "")
                or getattr(group, "oq_id", "")
                or ""
            )
        if not v2.get("artifact_id"):
            v2["artifact_id"] = str(
                v2.get("artifact_id6")
                or getattr(primary, "artifact_id6", "")
                or getattr(group, "artifact_id6", "")
                or ""
            )
        if not v2.get("set_id"):
            v2["set_id"] = str(
                getattr(group, "set_id", "")
                or (primary_ctx.set_id if primary_ctx else "")
                or ""
            )
        group_evidence = list(getattr(group, "evidence", None) or [])
        if group_evidence and not v2.get("evidence"):
            v2["evidence"] = group_evidence
            v2.pop("evidence_none_reason", None)
        elif group_evidence and len(group_evidence) > len(v2.get("evidence") or []):
            v2["evidence"] = group_evidence
        return v2

    # Fallback when members is empty or member.raw carries no question body
    raw_opts_v2 = getattr(group, "options_v2", None)
    if raw_opts_v2:
        options_v2: list[dict[str, str]] = [dict(o) for o in raw_opts_v2]
    else:
        opts = getattr(group, "options", None) or []
        details = getattr(group, "option_details", None) or []
        options_v2 = [
            {
                "label": str(opt),
                "description": str(details[idx]) if idx < len(details) else "",
            }
            for idx, opt in enumerate(opts)
        ]

    q_kind = str(
        getattr(group, "question_kind", None)
        or ("choice" if options_v2 else "free_text")
    )
    evidence = list(getattr(group, "evidence", None) or [])
    rec_obj = getattr(group, "recommendation_obj", None)
    rec_strength = getattr(group, "recommendation_strength", None)
    rec_absence = getattr(group, "recommendation_absence_reason", None)
    if rec_obj is None and not rec_absence:
        rec_text = getattr(group, "recommendation", None)
        rec_absence = (
            str(rec_text) if rec_text else question_schema.V1_NO_RECOMMENDATION_REASON
        )

    v2_fallback: dict[str, Any] = {
        "schema": QUESTION_SCHEMA,
        "qid": str(
            (getattr(primary, "question_id", "") if primary is not None else "")
            or getattr(group, "oq_id", "")
            or ""
        ),
        "artifact_id": str(
            (getattr(primary, "artifact_id6", "") if primary is not None else "")
            or getattr(group, "artifact_id6", "")
            or ""
        ),
        "set_id": str(
            getattr(group, "set_id", "")
            or (primary_ctx.set_id if primary_ctx else "")
            or ""
        ),
        "question_kind": q_kind,
        "subject_and_purpose": str(
            getattr(group, "subject_and_purpose", None)
            or getattr(group, "text", "")
            or ""
        ),
        "evidence": evidence,
        "options": options_v2,
        "recommendation": dict(rec_obj) if isinstance(rec_obj, Mapping) else None,
        "recommendation_strength": str(
            rec_strength or question_schema.RECOMMENDATION_STRENGTH_NONE
        ),
        "uncertainty": getattr(group, "uncertainty", None),
        "blocking": bool(getattr(group, "blocking", True)),
        "allow_free_text": bool(getattr(group, "allow_free_text", True)),
    }
    if not evidence:
        v2_fallback["evidence_none_reason"] = question_schema.V1_NO_EVIDENCE_REASON
    if v2_fallback["recommendation"] is None:
        v2_fallback["recommendation_absence_reason"] = str(
            rec_absence or question_schema.V1_NO_RECOMMENDATION_REASON
        )
    return v2_fallback


def format_question_group_for_terminal(
    group: Any,
    *,
    state: Mapping[str, Any] | None = None,
    repo: Path | str | None = None,
) -> str:
    """Render a QuestionGroup in the shared bordered question box (spec 95cah-bic45 R-05)."""
    from agent_workflows import question_render

    q_v2 = group_to_question_v2(group, state=state, repo=repo)
    artifact_contexts = resolve_group_artifact_context(group, state=state, repo=repo)
    affects = (
        format_group_affects(group, state=state, repo=repo)
        if not artifact_contexts and len(getattr(group, "members", [])) > 1
        else None
    )
    return question_render.render_question_box(
        q_v2,
        position=1,
        total=1,
        affects=affects,
        artifact_contexts=artifact_contexts or None,
    )


class GroupAnswerResult(NamedTuple):
    """Result of writing an answer to a question group."""

    status: str  # "recorded", "already", "rejected"
    reason: str
    group_id: str
    results: dict[str, AnswerResult]
    applied_to: list[dict[str, str]]

    @property
    def recorded(self) -> bool:
        return self.status == "recorded"

    @property
    def already(self) -> bool:
        return self.status == "already"

    @property
    def rejected(self) -> bool:
        return self.status == "rejected"

    @property
    def recorded_count(self) -> int:
        return sum(1 for r in self.results.values() if r.recorded)

    @property
    def already_count(self) -> int:
        return sum(1 for r in self.results.values() if r.already)

    @property
    def refused_count(self) -> int:
        return sum(1 for r in self.results.values() if not r.recorded and not r.already)

    @property
    def refused_reasons(self) -> list[str]:
        return [
            r.reason
            for r in self.results.values()
            if not r.recorded and not r.already and r.reason
        ]


def utc_now() -> str:
    """Current UTC timestamp in ISO 8601 format."""
    return datetime.now(timezone.utc).isoformat()


def is_valid_qid(qid: str) -> bool:
    """Check whether a question ID matches the run-scoped grammar."""
    return bool(isinstance(qid, str) and QID_RE.match(qid))


def validate_qid(qid: str) -> None:
    """Raise ValueError if a question ID does not match the run-scoped grammar."""
    if not is_valid_qid(qid):
        raise ValueError(f"Invalid question_id {qid!r}; must match {QID_PATTERN}")


def resolve_question_path(run_dir: Path, qid: str) -> Path:
    """Resolve a question file path, verifying it stays within questions/."""
    validate_qid(qid)
    questions_dir = (run_dir / "questions").resolve()
    target = (questions_dir / f"{qid}.json").resolve()
    if target.parent != questions_dir:
        raise ValueError(f"Path traversal detected in question_id {qid!r}")
    return target


def resolve_answer_path(run_dir: Path, qid: str) -> Path:
    """Resolve an answer file path, verifying it stays within answers/."""
    validate_qid(qid)
    answers_dir = (run_dir / "answers").resolve()
    target = (answers_dir / f"{qid}.json").resolve()
    if target.parent != answers_dir:
        raise ValueError(f"Path traversal detected in question_id {qid!r}")
    return target


_has_disallowed_control_chars = question_schema.has_disallowed_control_chars


def _append_jsonl(path: Path, payload: Mapping[str, Any]) -> None:
    """Append a JSON line with fsync."""
    from agent_workflows import runner_shared

    runner_shared.append_jsonl(path, payload)


_READ_QUESTION_V2_ENVELOPE_KEYS: tuple[str, ...] = (
    "question_id",
    "run_id",
    "artifact_id6",
    "artifact_path",
    "artifact_hash",
    "fingerprint",
    "action",
    "created_at",
    "status",
    "oq_id",
    "format",
    "position",
    "clarifies_question_id",
)

_V2_CONTENT_KEYS: tuple[str, ...] = (
    "question_kind",
    "subject_and_purpose",
    "evidence",
    "evidence_none_reason",
    "options",
    "recommendation",
    "recommendation_strength",
    "recommendation_absence_reason",
    "uncertainty",
    "blocking",
    "allow_free_text",
    "owner",
    "finding_ids",
    "carrier",
    "carrier_evidence",
    "carrier_declined",
    "clarifies_question_id",
)

MAX_QUESTION_THREAD_DEPTH = 20


def read_question_v2(record: Mapping[str, Any]) -> dict[str, Any]:
    """Return an ``aw.question/v2`` dict for a stored v2 or legacy v1 run-inbox record.

    Returns a copy unchanged when ``record.get("schema") == QUESTION_SCHEMA``.
    Otherwise normalizes the legacy v1 record via ``question_schema.normalize_v1_question``
    and merges the run-envelope keys. Never raises on a v1 record.
    """
    if not isinstance(record, Mapping):
        raise TypeError("record must be a mapping")
    if record.get("schema") == QUESTION_SCHEMA:
        return dict(record)
    normalized = question_schema.normalize_v1_question(record)
    for key in _READ_QUESTION_V2_ENVELOPE_KEYS:
        if key in record:
            if key == "clarifies_question_id" and record[key] is None:
                continue
            normalized[key] = record[key]
    return normalized


def write_question(
    run_dir: Path | str,
    item: Mapping[str, Any],
    question: Mapping[str, Any],
    *,
    attempt: int | None = None,
    repo: Path | None = None,
) -> Path:
    """Write ``questions/<qid>.json`` in ``aw.question/v2`` at park time (spec 95cah-bic45 R-02).

    Accepts both v2 payloads and legacy v1 caller dicts (normalizing genuine v1 dicts
    first via ``question_schema.normalize_v1_question``). Validates the assembled payload
    through ``question_schema.validate_question_v2(payload, scope="run")`` BEFORE creating
    any temp file or calling ``os.link``; raises ``ValueError`` listing every violation if
    invalid, leaving ``questions/`` untouched.

    Uses O_EXCL semantics: creates a temp file then links it to the final name.
    If the question file already exists, ``FileExistsError`` is raised and the original
    file remains untouched.
    """
    from agent_workflows import runner_shared

    run_dir = Path(run_dir).resolve()
    questions_dir = run_dir / "questions"

    position = int(item.get("position", 1))
    id6 = str(item.get("id6") or "").strip().lower()

    if attempt is not None:
        attempt_val = int(attempt)
    elif item.get("current_attempt"):
        attempt_val = int(item["current_attempt"])
    elif (
        item.get("attempts")
        and isinstance(item["attempts"], (list, tuple))
        and len(item["attempts"]) > 0
    ):
        last_att = item["attempts"][-1]
        if isinstance(last_att, Mapping) and "number" in last_att:
            attempt_val = int(last_att["number"])
        else:
            attempt_val = len(item["attempts"])
    else:
        attempt_val = 1

    worker_qid = str(question.get("qid") or question.get("question_id") or "").strip()
    if is_valid_qid(worker_qid):
        qid = worker_qid
    else:
        qid = f"{position:02d}-{id6}-a{attempt_val}-{worker_qid}"

    target_file = resolve_question_path(run_dir, qid)

    # Resolve repo if not provided
    if repo is None:
        if "repo" in item and item["repo"]:
            repo = Path(item["repo"]).resolve()
        else:
            from agent_workflows import project_context as _pc

            owner = _pc.record_owner_root(run_dir)
            if owner is not None and owner.is_dir():
                repo = owner.resolve()
            if repo is None:
                cfg = item.get("configured_file")
                if cfg and Path(cfg).is_absolute():
                    owner_cfg = _pc.record_owner_root(Path(cfg))
                    if owner_cfg is not None and owner_cfg.is_dir():
                        repo = owner_cfg.resolve()
            if repo is None:
                cur = run_dir
                while cur.parent != cur:
                    if (cur / ".git").exists() or (cur / ".aw").is_dir():
                        repo = cur
                        break
                    cur = cur.parent
            if repo is None:
                cfg = item.get("configured_file")
                if cfg and Path(cfg).is_absolute():
                    cur = Path(cfg).parent
                    while cur.parent != cur:
                        if (cur / ".git").exists() or (cur / ".aw").is_dir():
                            repo = cur
                            break
                        cur = cur.parent
            if repo is None:
                repo = Path.cwd().resolve()

    # Resolve artifact path and hash against main checkout
    art_path: Path | None = None
    if "artifact_path" in item and item["artifact_path"]:
        cand = Path(item["artifact_path"])
        if not cand.is_absolute() and repo:
            cand = repo / cand
        if cand.is_file():
            art_path = cand.resolve()
    if art_path is None:
        try:
            art_path = runner_shared.queue_artifact_path(repo, item)
        except Exception:
            cfg = item.get("configured_file")
            if cfg:
                p_cfg = Path(cfg)
                if not p_cfg.is_absolute() and repo:
                    p_cfg = repo / p_cfg
                if p_cfg.is_file():
                    art_path = p_cfg.resolve()
            if art_path is None:
                raise

    try:
        rel_art_path = art_path.relative_to(repo).as_posix()
    except ValueError:
        rel_art_path = str(art_path)

    if question.get("artifact_hash"):
        artifact_hash = str(question["artifact_hash"])
    else:
        artifact_hash = runner_shared.sha256_file(art_path)

    run_id = str(item.get("run_id") or run_dir.name)
    action = str(question.get("action") or item.get("action", "execute"))
    created_at = str(question.get("created_at") or utc_now())

    # Normalize genuine legacy v1 caller dicts; pass v2 (or explicit non-v1 schema) directly.
    raw_schema = question.get("schema")
    if (
        raw_schema in (None, QUESTION_SCHEMA_V1)
        and "subject_and_purpose" not in question
        and "text" in question
    ):
        source: dict[str, Any] = question_schema.normalize_v1_question(question)
    else:
        source = dict(question)

    raw_set_id = source.get("set_id")
    if raw_set_id is not None and not isinstance(raw_set_id, str):
        effective_set_id: Any = raw_set_id
    else:
        effective_set_id = (
            str(raw_set_id)
            if raw_set_id
            else str(item.get("set") or item.get("setid") or "")
        )

    payload: dict[str, Any] = {
        "schema": source["schema"] if "schema" in source else QUESTION_SCHEMA,
        "qid": qid,
        "question_id": qid,
        "artifact_id": id6,
        "artifact_id6": id6,
        "set_id": effective_set_id,
        "run_id": run_id,
        "artifact_path": rel_art_path,
        "artifact_hash": artifact_hash,
        "action": action,
        "created_at": created_at,
        "status": QUESTION_STATUS_OPEN,
    }
    for key in _V2_CONTENT_KEYS:
        if key in source:
            payload[key] = source[key]
    if question.get("fingerprint"):
        payload["fingerprint"] = str(question["fingerprint"])
    if question.get("oq_id"):
        payload["oq_id"] = str(question["oq_id"])
    if question.get("format"):
        payload["format"] = str(question["format"])

    verdict = question_schema.validate_question_v2(payload, scope="run")
    if not verdict.ok or verdict.clean is None:
        raise ValueError(
            "Invalid aw.question/v2 payload: " + "; ".join(verdict.violations)
        )

    final_payload = dict(verdict.clean)
    final_payload["artifact_id6"] = id6
    if not final_payload.get("fingerprint"):
        final_payload["fingerprint"] = question_fingerprint(
            final_payload["subject_and_purpose"],
            final_payload["options"],
        )

    questions_dir.mkdir(parents=True, exist_ok=True)
    # Write temp file and link atomically with O_EXCL semantics
    tmp_path = questions_dir / f".tmp_{qid}_{os.getpid()}_{time.time_ns()}"
    try:
        with tmp_path.open("w", encoding="utf-8") as handle:
            handle.write(json.dumps(final_payload, indent=2) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.link(str(tmp_path), str(target_file))
    finally:
        if tmp_path.exists():
            tmp_path.unlink()

    return target_file


def read_questions(
    run_dir: Path | str,
    *,
    status: str | None = None,
) -> list[dict[str, Any]]:
    """Read questions from questions/, optionally filtered by status."""
    run_dir = Path(run_dir)
    questions_dir = run_dir / "questions"
    if not questions_dir.is_dir():
        return []
    res: list[dict[str, Any]] = []
    for p in sorted(questions_dir.glob("*.json")):
        if p.name.startswith("."):
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                if status is None or data.get("status") == status:
                    res.append(data)
        except Exception:
            pass
    return res


def read_open_questions(run_dir: Path | str) -> list[dict[str, Any]]:
    """Read all questions with status 'open' from questions/."""
    return read_questions(run_dir, status=QUESTION_STATUS_OPEN)


def read_question(run_dir: Path | str, qid: str) -> dict[str, Any] | None:
    """Read a specific question file by qid."""
    try:
        p = resolve_question_path(Path(run_dir), qid)
    except ValueError:
        return None
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def read_answers(run_dir: Path | str) -> list[dict[str, Any]]:
    """Read all answer files from answers/."""
    run_dir = Path(run_dir)
    answers_dir = run_dir / "answers"
    if not answers_dir.is_dir():
        return []
    res: list[dict[str, Any]] = []
    for p in sorted(answers_dir.glob("*.json")):
        if p.name.startswith("."):
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                res.append(data)
        except Exception:
            pass
    return res


def read_answer(run_dir: Path | str, qid: str) -> dict[str, Any] | None:
    """Read a specific answer file by qid."""
    try:
        p = resolve_answer_path(Path(run_dir), qid)
    except ValueError:
        return None
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def _read_json_dict_safe(path: Path) -> dict[str, Any] | None:
    """Read a JSON object from ``path``, returning ``None`` on missing or invalid files."""
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def resolve_question_thread(
    run_dir: Path | str,
    qid: str,
) -> list[dict[str, Any]]:
    """Walk ``clarifies_question_id`` backward from ``qid`` and return prior exchanges.

    Uses ``resolve_question_path`` and ``resolve_answer_path`` for path-traversal safety,
    guards against cycles with a visited set, caps traversal depth at
    ``MAX_QUESTION_THREAD_DEPTH`` (20), and returns prior rounds in chronological order
    (oldest first, excluding ``qid`` itself). Never raises on malformed IDs or files.
    """
    if not isinstance(qid, str) or not qid.strip():
        return []
    try:
        run_dir_p = Path(run_dir).resolve()
        current_path = resolve_question_path(run_dir_p, qid)
    except (ValueError, OSError):
        return []

    current = _read_json_dict_safe(current_path)
    if current is None:
        return []

    visited: set[str] = {qid}
    chain: list[dict[str, Any]] = []
    prior_qid = current.get("clarifies_question_id")
    depth = 0

    while (
        isinstance(prior_qid, str) and prior_qid and depth < MAX_QUESTION_THREAD_DEPTH
    ):
        if prior_qid in visited:
            break
        visited.add(prior_qid)
        depth += 1

        try:
            prior_q_path = resolve_question_path(run_dir_p, prior_qid)
        except (ValueError, OSError):
            break
        prior_q = _read_json_dict_safe(prior_q_path)
        if prior_q is None:
            break

        prior_a: dict[str, Any] | None = None
        try:
            prior_a_path = resolve_answer_path(run_dir_p, prior_qid)
            prior_a = _read_json_dict_safe(prior_a_path)
        except (ValueError, OSError):
            prior_a = None

        raw_subj = prior_q.get("subject_and_purpose")
        if raw_subj is None or not str(raw_subj).strip():
            raw_subj = prior_q.get("text") or ""

        raw_ans = prior_a.get("answer") if prior_a is not None else None
        raw_ch = prior_a.get("channel") if prior_a is not None else None
        raw_at = prior_a.get("answered_at") if prior_a is not None else None

        chain.append(
            {
                "question_id": str(
                    prior_q.get("question_id") or prior_q.get("qid") or prior_qid
                ),
                "subject_and_purpose": str(raw_subj).strip(),
                "answer": str(raw_ans) if raw_ans is not None else "",
                "channel": str(raw_ch) if raw_ch is not None else "",
                "answered_at": str(raw_at) if raw_at is not None else "",
            }
        )
        prior_qid = prior_q.get("clarifies_question_id")

    chain.reverse()
    return chain


def _record_rejection(
    run_dir: Path,
    qid: str,
    reason: str,
    actor: str,
    channel: str,
    sender: str,
    answer: Any,
    choice: Any,
    *,
    status: str = "rejected",
) -> None:
    """Record an answer rejection or duplicate attempt to answers/<qid>.rejected.jsonl and events.jsonl."""
    answers_dir = run_dir / "answers"
    answers_dir.mkdir(parents=True, exist_ok=True)
    rej_file = answers_dir / f"{qid}.rejected.jsonl"
    rejection_entry = {
        "at": utc_now(),
        "question_id": qid,
        "status": status,
        "reason": reason,
        "actor": actor,
        "channel": channel,
        "sender": sender,
        "answer": answer,
        "choice": choice,
    }
    _append_jsonl(rej_file, rejection_entry)
    if status == "rejected":
        _append_jsonl(
            run_dir / "events.jsonl",
            {
                "at": utc_now(),
                "event": "answer-rejected",
                "question_id": qid,
                "reason": reason,
                "actor": actor,
                "channel": channel,
                "sender": sender,
            },
        )


def _is_answer_consumed(run_dir: Path, qid: str) -> bool:
    """Return True if events.jsonl already contains an answer-consumed event for qid."""
    events_file = run_dir / "events.jsonl"
    if not events_file.is_file():
        return False
    try:
        with events_file.open("r", encoding="utf-8") as handle:
            for raw_line in handle:
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    ev = json.loads(line)
                except Exception:
                    continue
                if (
                    isinstance(ev, dict)
                    and ev.get("event") == "answer-consumed"
                    and ev.get("question_id") == qid
                ):
                    return True
    except OSError:
        return False
    return False


def write_answer(
    run_dir: Path | str,
    qid: str,
    *,
    answer: str | None = None,
    choice: int | None = None,
    channel: str,
    sender: str,
    actor: str,
    applied_to: list[dict[str, Any]] | None = None,
    replace: bool = False,
) -> AnswerResult:
    """Write answers/<qid>.json as the ONLY answer writer (spec 21bis-mex58 R9.2, E-02).

    Enforces:
    - qid matching QID_RE and residing inside questions/
    - question exists and has status 'open'
    - actor == 'human' (RL-E051)
    - choice is a 0-based index into opt_labels (callers accepting 1-based user input must subtract 1)
    - free text permitted only when allow_free_text is true
    - length limits: answer <= 4000, channel/sender <= 200
    - control character rejection (only newline and tab allowed)
    - per-question lock (default replace=False preserves first-answer-wins with
      status 'already'; explicit replace=True atomically overwrites an unconsumed
      open answer and records an 'answer-replaced' audit event, refusing if status
      is not 'open' or 'answer-consumed' is already logged)
    - atomic write
    - events.jsonl ledger records (human_answer, question_disposition)
    - projection update
    """
    run_dir = Path(run_dir).resolve()

    # 1. Validate qid grammar and path
    if not is_valid_qid(qid):
        return AnswerResult(
            status="rejected",
            reason=f"malformed question_id: {qid!r}",
        )
    questions_dir = (run_dir / "questions").resolve()
    q_file = (questions_dir / f"{qid}.json").resolve()
    if q_file.parent != questions_dir:
        return AnswerResult(
            status="rejected",
            reason=f"malformed question_id: traversal detected in {qid!r}",
        )
    if not q_file.is_file():
        return AnswerResult(
            status="rejected",
            reason=f"unknown question_id: {qid!r} not found in questions/",
        )

    # 2. Check actor == 'human' (RL-E051)
    if actor != "human":
        reason = (
            f"RL-E051: human_answer must be authored by the 'human' role, got {actor!r}"
        )
        _record_rejection(run_dir, qid, reason, actor, channel, sender, answer, choice)
        return AnswerResult(status="rejected", reason=reason)

    # 3. Read question data
    try:
        q_data = json.loads(q_file.read_text(encoding="utf-8"))
    except Exception as exc:
        reason = f"failed to read question file: {exc}"
        _record_rejection(run_dir, qid, reason, actor, channel, sender, answer, choice)
        return AnswerResult(status="rejected", reason=reason)

    # 4. Check question status is open
    q_status = q_data.get("status")
    if q_status != QUESTION_STATUS_OPEN:
        reason = f"question status is not open: {q_status!r}"
        _record_rejection(run_dir, qid, reason, actor, channel, sender, answer, choice)
        return AnswerResult(status="rejected", reason=reason)

    # 5. Validate choice and allow_free_text
    opt_labels = question_schema.option_labels(q_data)
    allow_free_text = q_data.get("allow_free_text", True)

    effective_answer = answer
    if choice is not None:
        if isinstance(choice, bool) or not isinstance(choice, int):
            reason = f"choice must be an integer index, got {type(choice).__name__}"
            _record_rejection(
                run_dir, qid, reason, actor, channel, sender, answer, choice
            )
            return AnswerResult(status="rejected", reason=reason)
        if not (0 <= choice < len(opt_labels)):
            reason = f"choice index {choice} outside options (count: {len(opt_labels)})"
            _record_rejection(
                run_dir, qid, reason, actor, channel, sender, answer, choice
            )
            return AnswerResult(status="rejected", reason=reason)
        if effective_answer is None or not str(effective_answer).strip():
            effective_answer = opt_labels[choice]
    else:
        if not allow_free_text:
            reason = "free-text answer not allowed when allow_free_text is false"
            _record_rejection(
                run_dir, qid, reason, actor, channel, sender, answer, choice
            )
            return AnswerResult(status="rejected", reason=reason)
        if effective_answer is None or not str(effective_answer).strip():
            reason = "answer text required when no choice is provided"
            _record_rejection(
                run_dir, qid, reason, actor, channel, sender, answer, choice
            )
            return AnswerResult(status="rejected", reason=reason)

    # 6. Validate length bounds and control characters
    str_answer = str(effective_answer)
    if len(str_answer) > MAX_ANSWER_LENGTH:
        reason = (
            f"answer length {len(str_answer)} exceeds {MAX_ANSWER_LENGTH} characters"
        )
        _record_rejection(run_dir, qid, reason, actor, channel, sender, answer, choice)
        return AnswerResult(status="rejected", reason=reason)
    if _has_disallowed_control_chars(str_answer):
        reason = "answer contains disallowed control characters"
        _record_rejection(run_dir, qid, reason, actor, channel, sender, answer, choice)
        return AnswerResult(status="rejected", reason=reason)

    str_channel = str(channel)
    if not str_channel or len(str_channel) > MAX_CHANNEL_LENGTH:
        reason = f"channel length must be 1..{MAX_CHANNEL_LENGTH} characters"
        _record_rejection(run_dir, qid, reason, actor, channel, sender, answer, choice)
        return AnswerResult(status="rejected", reason=reason)
    if _has_disallowed_control_chars(str_channel):
        reason = "channel contains disallowed control characters"
        _record_rejection(run_dir, qid, reason, actor, channel, sender, answer, choice)
        return AnswerResult(status="rejected", reason=reason)

    str_sender = str(sender)
    if not str_sender or len(str_sender) > MAX_SENDER_LENGTH:
        reason = f"sender length must be 1..{MAX_SENDER_LENGTH} characters"
        _record_rejection(run_dir, qid, reason, actor, channel, sender, answer, choice)
        return AnswerResult(status="rejected", reason=reason)
    if _has_disallowed_control_chars(str_sender):
        reason = "sender contains disallowed control characters"
        _record_rejection(run_dir, qid, reason, actor, channel, sender, answer, choice)
        return AnswerResult(status="rejected", reason=reason)

    # 7. Acquire per-question lock on answers/<qid>.lock
    answers_dir = run_dir / "answers"
    answers_dir.mkdir(parents=True, exist_ok=True)
    lock_file = answers_dir / f"{qid}.lock"

    with FileLock(str(lock_file)):
        # Re-check question status inside the lock before inspecting answers/<qid>.json
        try:
            q_data_locked = json.loads(q_file.read_text(encoding="utf-8"))
        except Exception as exc:
            reason = f"failed to read question file: {exc}"
            _record_rejection(
                run_dir, qid, reason, actor, channel, sender, answer, choice
            )
            return AnswerResult(status="rejected", reason=reason)

        if q_data_locked.get("status") != QUESTION_STATUS_OPEN:
            reason = f"question status is not open: {q_data_locked.get('status')!r}"
            _record_rejection(
                run_dir, qid, reason, actor, channel, sender, answer, choice
            )
            return AnswerResult(status="rejected", reason=reason)

        ans_file = answers_dir / f"{qid}.json"
        replacing = False
        existing_answer: dict[str, Any] | None = None
        if ans_file.exists():
            if not replace:
                _record_rejection(
                    run_dir,
                    qid,
                    "already answered",
                    actor,
                    channel,
                    sender,
                    answer,
                    choice,
                    status="already",
                )
                return AnswerResult(
                    status="already",
                    reason="already answered",
                    path=ans_file,
                )
            if _is_answer_consumed(run_dir, qid):
                reason = f"answer already consumed for question_id: {qid!r}"
                _record_rejection(
                    run_dir, qid, reason, actor, channel, sender, answer, choice
                )
                return AnswerResult(status="rejected", reason=reason)
            replacing = True
            try:
                raw_prev = json.loads(ans_file.read_text(encoding="utf-8"))
                if isinstance(raw_prev, dict):
                    existing_answer = raw_prev
            except Exception:
                existing_answer = {}

        artifact_hash = str(q_data_locked.get("artifact_hash", ""))
        answered_at = utc_now()
        effective_applied_to = applied_to
        if effective_applied_to is None:
            effective_applied_to = [
                {
                    "question_id": qid,
                    "artifact_id6": str(
                        q_data_locked.get("artifact_id6")
                        or q_data_locked.get("artifact_id")
                        or ""
                    ),
                }
            ]
        ans_record = {
            "schema": ANSWER_SCHEMA,
            "question_id": qid,
            "answer": str_answer,
            "choice": choice,
            "actor": actor,
            "channel": str_channel,
            "sender": str_sender,
            "artifact_hash": artifact_hash,
            "applied_to": effective_applied_to,
            "answered_at": answered_at,
        }

        # Atomic write with temp file in same directory
        tmp_ans = answers_dir / f".tmp_{qid}_{os.getpid()}_{time.time_ns()}"
        try:
            with tmp_ans.open("w", encoding="utf-8") as handle:
                handle.write(json.dumps(ans_record, indent=2) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(str(tmp_ans), str(ans_file))
        finally:
            if tmp_ans.exists():
                tmp_ans.unlink()

        if replacing:
            prev = existing_answer or {}
            _append_jsonl(
                run_dir / "events.jsonl",
                {
                    "at": answered_at,
                    "event": "answer-replaced",
                    "question_id": qid,
                    "previous_answer": prev.get("answer"),
                    "previous_choice": prev.get("choice"),
                    "previous_answered_at": prev.get("answered_at"),
                    "answer": str_answer,
                    "choice": choice,
                    "actor": actor,
                    "channel": str_channel,
                    "sender": str_sender,
                },
            )

        # Append human_answer and question_disposition events
        _append_jsonl(
            run_dir / "events.jsonl",
            {
                "at": answered_at,
                "event": "human_answer",
                "kind": "human_answer",
                "question_id": qid,
                "answer": str_answer,
                "actor": "human",
                "channel": str_channel,
                "sender": str_sender,
                "applied_to": effective_applied_to,
            },
        )
        _append_jsonl(
            run_dir / "events.jsonl",
            {
                "at": answered_at,
                "event": "question_disposition",
                "kind": "question_disposition",
                "question_id": qid,
                "disposition": "answered_by_human",
                "actor": "human",
            },
        )

        # Refresh projection
        write_projection(run_dir)

        return AnswerResult(
            status="recorded",
            reason="recorded",
            path=ans_file,
            answer=ans_record,
        )


def refresh_question_artifact_hash(
    run_dir: Path | str,
    qid: str,
    new_hash: str,
    *,
    reopen_if_stale: bool = False,
    reason: str = "",
) -> bool:
    """Update a question's (and any recorded answer's) ``artifact_hash`` atomically.

    Used when a benign non-substantive update (such as sibling ``- Carrier-Evidence:``
    lines appended to a parked plan) changed the raw file hash without altering any
    substantive plan text. When ``reopen_if_stale`` is True and the question was
    marked ``stale``, restores ``status`` to ``open`` so the recorded answer can be
    consumed on resume.
    """
    run_dir = Path(run_dir).resolve()
    if not new_hash:
        return False
    try:
        q_file = resolve_question_path(run_dir, qid)
    except ValueError:
        return False
    if not q_file.is_file():
        return False

    answers_dir = run_dir / "answers"
    answers_dir.mkdir(parents=True, exist_ok=True)
    lock_file = answers_dir / f"{qid}.lock"

    with FileLock(str(lock_file)):
        try:
            q_data = json.loads(q_file.read_text(encoding="utf-8"))
        except Exception:
            return False
        if not isinstance(q_data, dict):
            return False

        old_hash = q_data.get("artifact_hash")
        old_status = q_data.get("status")
        q_data["artifact_hash"] = new_hash
        if reopen_if_stale and old_status == QUESTION_STATUS_STALE:
            q_data["status"] = QUESTION_STATUS_OPEN
            q_data.pop("status_reason", None)

        tmp_q = q_file.parent / f".tmp_{qid}_{os.getpid()}_{time.time_ns()}.json"
        try:
            with tmp_q.open("w", encoding="utf-8") as handle:
                handle.write(json.dumps(q_data, indent=2) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(str(tmp_q), str(q_file))
        finally:
            if tmp_q.exists():
                tmp_q.unlink()

        ans_file = answers_dir / f"{qid}.json"
        if ans_file.is_file():
            try:
                ans_data = json.loads(ans_file.read_text(encoding="utf-8"))
                if isinstance(ans_data, dict):
                    ans_data["artifact_hash"] = new_hash
                    tmp_a = (
                        answers_dir
                        / f".tmp_ans_{qid}_{os.getpid()}_{time.time_ns()}.json"
                    )
                    try:
                        with tmp_a.open("w", encoding="utf-8") as handle:
                            handle.write(json.dumps(ans_data, indent=2) + "\n")
                            handle.flush()
                            os.fsync(handle.fileno())
                        os.replace(str(tmp_a), str(ans_file))
                    finally:
                        if tmp_a.exists():
                            tmp_a.unlink()
            except Exception:
                pass

        _append_jsonl(
            run_dir / "events.jsonl",
            {
                "at": utc_now(),
                "event": "question-hash-refreshed",
                "question_id": qid,
                "old_hash": old_hash,
                "new_hash": new_hash,
                "reopened": bool(
                    reopen_if_stale and old_status == QUESTION_STATUS_STALE
                ),
                "reason": reason,
            },
        )
        write_projection(run_dir)
    return True


def set_question_status(
    run_dir: Path | str,
    qid: str,
    status: str,
    *,
    reason: str,
) -> bool:
    """Set a question file's status after creation (spec 21bis-mex58 E-05).

    Accepts ONLY 'answered' and 'stale' from 'open' and nothing else.
    Acquires answers/<qid>.lock, updates the file atomically, logs a
    'question-status' event, and refreshes the open-questions.md projection.
    """
    run_dir = Path(run_dir).resolve()
    if status not in (QUESTION_STATUS_ANSWERED, QUESTION_STATUS_STALE):
        return False

    try:
        q_file = resolve_question_path(run_dir, qid)
    except ValueError:
        return False
    if not q_file.is_file():
        return False

    answers_dir = run_dir / "answers"
    answers_dir.mkdir(parents=True, exist_ok=True)
    lock_file = answers_dir / f"{qid}.lock"

    with FileLock(str(lock_file)):
        try:
            q_data = json.loads(q_file.read_text(encoding="utf-8"))
        except Exception:
            return False

        if q_data.get("status") != QUESTION_STATUS_OPEN:
            return False

        q_data["status"] = status
        q_data["status_reason"] = str(reason)
        q_data["status_updated_at"] = utc_now()

        # Atomic write
        tmp_q = q_file.parent / f".tmp_{qid}_{os.getpid()}_{time.time_ns()}"
        try:
            with tmp_q.open("w", encoding="utf-8") as handle:
                handle.write(json.dumps(q_data, indent=2) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(str(tmp_q), str(q_file))
        finally:
            if tmp_q.exists():
                tmp_q.unlink()

        _append_jsonl(
            run_dir / "events.jsonl",
            {
                "at": utc_now(),
                "event": "question-status",
                "question_id": qid,
                "status": status,
                "reason": str(reason),
            },
        )

        write_projection(run_dir)
        return True


def _annotate_open_questions_clarifications(
    content: str,
    run_dir: Path,
    clarifies_by_qid: Mapping[str, str],
) -> str:
    """Post-process rendered ``open-questions.md`` to append linkage and earlier-exchange lines."""
    if not clarifies_by_qid:
        return content

    had_trailing_nl = content.endswith("\n")
    in_lines = content.splitlines()
    out_lines: list[str] = []
    current_qid: str | None = None

    def _emit_linkage(qid: str) -> None:
        clarifies_id = clarifies_by_qid.get(qid, "")
        prior_exchanges = resolve_question_thread(run_dir, qid)
        if not clarifies_id and not prior_exchanges:
            return
        if clarifies_id:
            clean_cid = _clean_single_line_for_answers_file(clarifies_id)
            if clean_cid:
                out_lines.append(f"- Clarifies: {clean_cid}")
        if prior_exchanges:
            out_lines.append("- Earlier exchange:")
            for ex_idx, ex in enumerate(prior_exchanges, 1):
                ex_qid = _clean_single_line_for_answers_file(ex.get("question_id"))
                ex_q = _clean_single_line_for_answers_file(
                    ex.get("subject_and_purpose")
                )
                ex_ans = _clean_single_line_for_answers_file(ex.get("answer"))
                head = f"Round {ex_idx} ({ex_qid})" if ex_qid else f"Round {ex_idx}"
                q_part = ex_q or "(question text unavailable)"
                if ex_ans:
                    out_lines.append(f"  - {head}: {q_part} | Reply: {ex_ans}")
                else:
                    out_lines.append(f"  - {head}: {q_part}")

    seen_raised = False
    for line in in_lines:
        if line.startswith("## "):
            if current_qid is not None:
                _emit_linkage(current_qid)
            current_qid = line[3:].strip()
            seen_raised = False
            out_lines.append(line)
        elif line.startswith("- Raised: ") and current_qid is not None:
            out_lines.append(line)
            seen_raised = True
        elif line == "" and current_qid is not None and seen_raised:
            _emit_linkage(current_qid)
            current_qid = None
            seen_raised = False
            out_lines.append(line)
        else:
            out_lines.append(line)

    if current_qid is not None:
        _emit_linkage(current_qid)

    result = "\n".join(out_lines)
    if had_trailing_nl:
        result += "\n"
    return result


def write_projection(run_dir: Path | str) -> Path | None:
    """Write run_dir/open-questions.md using set_records.render_open_questions (E-03).

    Atomic write under questions/.projection.lock.
    Catches OSError and appends 'projection-write-failed' event so runner loop is never broken.
    """
    run_dir = Path(run_dir).resolve()
    questions_dir = run_dir / "questions"
    questions_dir.mkdir(parents=True, exist_ok=True)
    lock_file = questions_dir / ".projection.lock"

    try:
        with FileLock(str(lock_file)):
            records: list[dict[str, Any]] = []
            clarifies_by_qid: dict[str, str] = {}

            # Gather question records
            if questions_dir.is_dir():
                for q_file in sorted(questions_dir.glob("*.json")):
                    if q_file.name.startswith("."):
                        continue
                    try:
                        q_data = json.loads(q_file.read_text(encoding="utf-8"))
                        if isinstance(q_data, dict):
                            qid = (
                                q_data.get("question_id")
                                or q_data.get("qid")
                                or q_file.stem
                            )
                            raw_cid = q_data.get("clarifies_question_id")
                            if isinstance(raw_cid, str) and raw_cid.strip():
                                clarifies_by_qid[str(qid)] = raw_cid.strip()
                            art_id6 = q_data.get("artifact_id") or q_data.get(
                                "artifact_id6"
                            )
                            q_context = q_data.get("subject_and_purpose") or q_data.get(
                                "text", ""
                            )
                            records.append(
                                {
                                    "kind": "question_raised",
                                    "question_id": qid,
                                    "context": q_context,
                                    "affected_nodes": [art_id6] if art_id6 else [],
                                    "timestamp": q_data.get("created_at", ""),
                                    "actor": "worker",
                                }
                            )
                            if q_data.get("status") in (
                                QUESTION_STATUS_ANSWERED,
                                QUESTION_STATUS_STALE,
                            ):
                                records.append(
                                    {
                                        "kind": "question_disposition",
                                        "question_id": qid,
                                    }
                                )
                    except Exception:
                        pass

            # Gather answer records
            answers_dir = run_dir / "answers"
            if answers_dir.is_dir():
                for a_file in sorted(answers_dir.glob("*.json")):
                    if a_file.name.startswith("."):
                        continue
                    try:
                        a_data = json.loads(a_file.read_text(encoding="utf-8"))
                        if isinstance(a_data, dict):
                            ans_qid = a_data.get("question_id") or a_file.stem
                            records.append(
                                {
                                    "kind": "human_answer",
                                    "question_id": ans_qid,
                                }
                            )
                    except Exception:
                        pass

            content = set_records.render_open_questions(records)
            content = _annotate_open_questions_clarifications(
                content, run_dir, clarifies_by_qid
            )
            out_file = run_dir / set_records.OPEN_QUESTIONS_FILE

            tmp_out = (
                run_dir
                / f".tmp_{set_records.OPEN_QUESTIONS_FILE}_{os.getpid()}_{time.time_ns()}"
            )
            with tmp_out.open("w", encoding="utf-8") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(str(tmp_out), str(out_file))
            return out_file
    except OSError as err:
        try:
            _append_jsonl(
                run_dir / "events.jsonl",
                {
                    "at": utc_now(),
                    "event": "projection-write-failed",
                    "error": str(err),
                },
            )
        except Exception:
            pass
        return None


def group_questions(
    records: Sequence[Any],
    state: Mapping[str, Any] | None = None,
) -> list[QuestionGroup]:
    """Group questions by fingerprint and collision guard, ordered by unblock count and action (E-01).

    Group key: question_fingerprint(text, options) AND exact equality of normalized text,
    normalized options, and allow_free_text. Stable group_id: g-<fingerprint> plus -<n> suffix
    only for collision splits.
    Unblock count: size of UNION over group's raisers of {the raiser} plus every queue item
    transitively depending on it that is still queued or awaiting-human.
    Order: unblock count descending; ANY execute member precedes only review/preflight; lowest member queue position.
    """
    from agent_workflows import runner_shared

    if not records:
        return []

    # 1. Normalize each record into the v2 representation
    norm_records: list[dict[str, Any]] = []
    for r in records:
        if isinstance(r, Mapping):
            v2 = read_question_v2(r)
            q_id = str(v2.get("question_id") or v2.get("qid") or v2.get("oq_id") or "")
            art_id6 = str(v2.get("artifact_id") or v2.get("artifact_id6") or "")
            action = str(v2.get("action") or "execute")
            art_hash = str(v2.get("artifact_hash") or "")
            text = str(v2.get("subject_and_purpose") or r.get("heading") or "")
            opt_labels = question_schema.option_labels(v2)
            options = opt_labels if opt_labels else None
            allow_free = bool(v2.get("allow_free_text", True))
            blocking = bool(v2.get("blocking", True))
            fp = v2.get("fingerprint")
            pos = int(v2.get("position", 0))
            raw_schema = str(r.get("schema") or QUESTION_SCHEMA_V1)
        else:
            q_id = str(
                getattr(r, "question_id", None)
                or getattr(r, "qid", None)
                or getattr(r, "oq_id", None)
                or ""
            )
            art_id6 = str(
                getattr(r, "artifact_id", None)
                or getattr(r, "artifact_id6", None)
                or ""
            )
            action = str(
                getattr(r, "action", None)
                or (
                    "preflight"
                    if isinstance(r, runner_shared.PreflightQuestion)
                    else "execute"
                )
            )
            art_hash = str(getattr(r, "artifact_hash", None) or "")
            text = str(
                getattr(r, "subject_and_purpose", None)
                or getattr(r, "text", None)
                or getattr(r, "heading", None)
                or ""
            )
            raw_opts = getattr(r, "options", None)
            opt_labels = question_schema.option_labels({"options": raw_opts})
            options = opt_labels if opt_labels else None
            allow_free = bool(getattr(r, "allow_free_text", True))
            blocking = bool(getattr(r, "blocking", getattr(r, "gates_verdict", True)))
            fp = getattr(r, "fingerprint", None)
            pos = int(getattr(r, "position", 0))
            raw_schema = str(getattr(r, "schema", None) or QUESTION_SCHEMA_V1)
            v2 = {
                "schema": QUESTION_SCHEMA,
                "qid": q_id,
                "artifact_id": art_id6,
                "set_id": str(getattr(r, "set_id", None) or ""),
                "question_kind": "choice" if options else "free_text",
                "subject_and_purpose": text,
                "options": [
                    {"label": lbl, "description": lbl} for lbl in (options or [])
                ],
                "blocking": blocking,
                "allow_free_text": allow_free,
                "recommendation": None,
                "recommendation_strength": question_schema.RECOMMENDATION_STRENGTH_NONE,
                "recommendation_absence_reason": None,
                "uncertainty": getattr(r, "uncertainty", None),
                "evidence": list(getattr(r, "evidence", None) or []),
            }

        if not fp:
            fp = question_fingerprint(text, v2.get("options"))

        if pos <= 0 and q_id:
            m_pos = re.match(r"^(\d+)-", q_id)
            if m_pos:
                pos = int(m_pos.group(1))

        norm_text = runner_shared._normalize_question_text(text)
        if options is not None:
            norm_opts: tuple[str, ...] | None = tuple(
                runner_shared._normalize_question_text(opt) for opt in options
            )
        else:
            norm_opts = None

        norm_records.append(
            {
                "record": r,
                "v2": v2,
                "raw_schema": raw_schema,
                "question_id": q_id,
                "artifact_id6": art_id6,
                "action": action,
                "artifact_hash": art_hash,
                "text": text,
                "options": options,
                "allow_free_text": allow_free,
                "blocking": blocking,
                "fingerprint": fp,
                "norm_text": norm_text,
                "norm_opts": norm_opts,
                "position": pos,
            }
        )

    # 2. Group by collision key: (fingerprint, norm_text, norm_opts, allow_free_text)
    subgroups: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    for nr in norm_records:
        collision_key = (
            nr["fingerprint"],
            nr["norm_text"],
            nr["norm_opts"],
            nr["allow_free_text"],
        )
        subgroups.setdefault(collision_key, []).append(nr)

    # 3. Group subgroups by fingerprint to detect collision splits
    by_fp: dict[str, list[tuple[Any, ...]]] = {}
    for col_key in subgroups.keys():
        fp = col_key[0]
        by_fp.setdefault(fp, []).append(col_key)

    # 4. Assign stable group_id: g-<fp> or g-<fp>-<n>
    group_items_map: dict[str, list[dict[str, Any]]] = {}
    for fp, col_keys in by_fp.items():
        if len(col_keys) == 1:
            group_items_map[f"g-{fp}"] = subgroups[col_keys[0]]
        else:
            # Sort collision splits deterministically
            sorted_keys = sorted(
                col_keys,
                key=lambda k: (k[1], k[2] or (), k[3]),
            )
            for idx, k in enumerate(sorted_keys, 1):
                group_items_map[f"g-{fp}-{idx}"] = subgroups[k]

    # 5. Build queue metadata from state for unblock counts
    queue: list[Mapping[str, Any]] = []
    if isinstance(state, Mapping):
        q = state.get("queue")
        if isinstance(q, Sequence):
            queue = [it for it in q if isinstance(it, Mapping)]

    status_by_id: dict[str, str] = {}
    pos_by_id: dict[str, int] = {}
    dependents: dict[str, set[str]] = {}

    for idx, it in enumerate(queue):
        it_id = str(it.get("id6") or "")
        if it_id:
            status_by_id[it_id] = str(it.get("status") or "")
            pos_by_id[it_id] = int(it.get("position", idx + 1))
            deps = it.get("dependencies") or []
            if isinstance(deps, Sequence):
                for dep in deps:
                    target_id = runner_shared.dependency_target_id6(str(dep))
                    if target_id:
                        dependents.setdefault(target_id, set()).add(it_id)

    # 6. Construct QuestionGroup objects
    groups: list[QuestionGroup] = []
    for gid, member_dicts in group_items_map.items():
        # Prefer a native v2 member as representative when a group mixes v1 and v2 records
        # so richer v2 fields (options_v2, recommendation_obj, set_id) are preserved.
        rep = next(
            (m for m in member_dicts if m["raw_schema"] == QUESTION_SCHEMA),
            member_dicts[0],
        )
        rep_v2: Mapping[str, Any] = rep["v2"]
        fp = rep["fingerprint"]
        subject_and_purpose = str(rep_v2.get("subject_and_purpose") or rep["text"])
        text = subject_and_purpose
        rep_question_kind = str(
            rep_v2.get("question_kind") or ("choice" if rep["options"] else "free_text")
        )
        raw_opts_v2 = rep_v2.get("options") or []
        rep_options_v2: list[dict[str, str]] = [
            {
                "label": str(o.get("label") or ""),
                "description": str(o.get("description") or ""),
            }
            for o in raw_opts_v2
            if isinstance(o, Mapping)
        ]
        opt_labels = question_schema.option_labels(rep_v2)
        options = (
            opt_labels
            if (opt_labels or rep_question_kind != "free_text") and opt_labels
            else None
        )
        rep_opt_details = (
            [o["description"] for o in rep_options_v2] if rep_options_v2 else None
        )
        allow_free = rep["allow_free_text"]

        members = []
        for m in member_dicts:
            rec_dict = (
                dict(m.get("record")) if isinstance(m.get("record"), Mapping) else {}
            )
            kw = dict(rec_dict)
            kw["question_id"] = m["question_id"]
            kw["artifact_id6"] = m["artifact_id6"]
            kw["action"] = m["action"]
            kw["artifact_hash"] = m["artifact_hash"]
            kw["position"] = pos_by_id.get(m["artifact_id6"], m["position"])
            kw["blocking"] = m["blocking"]
            kw["raw"] = rec_dict
            members.append(QuestionGroupMember(**kw))

        raisers = {m.artifact_id6 for m in members if m.artifact_id6}
        if queue:
            # Transitive dependents BFS
            candidates = set(raisers)
            bfs_q = list(raisers)
            visited = set(raisers)
            while bfs_q:
                curr = bfs_q.pop(0)
                for child in dependents.get(curr, ()):
                    if child not in visited:
                        visited.add(child)
                        candidates.add(child)
                        bfs_q.append(child)

            unblocked_set = {
                cid
                for cid in candidates
                if status_by_id.get(cid)
                in ("queued", runner_shared.AWAITING_HUMAN_STATUS)
            }
            unblock_count = len(unblocked_set)
        else:
            unblock_count = len(raisers)

        raw_rec_obj = rep_v2.get("recommendation")
        rep_rec_obj: dict[str, Any] | None = None
        rep_rec_absence: str | None = None
        rep_rec_str: str | None = None
        rep_rec_strength: str | None = None

        if isinstance(raw_rec_obj, Mapping):
            rep_rec_obj = dict(raw_rec_obj)
            opt_ref = rep_rec_obj.get("option")
            if (
                isinstance(opt_ref, int)
                and not isinstance(opt_ref, bool)
                and 1 <= opt_ref <= len(rep_options_v2)
            ):
                opt_display = rep_options_v2[opt_ref - 1]["label"]
            else:
                opt_display = str(opt_ref or "").strip()
            reason_display = str(rep_rec_obj.get("reason") or "").strip()
            if opt_display and reason_display and opt_display != reason_display:
                rep_rec_str = f"{opt_display}: {reason_display}"
            else:
                rep_rec_str = reason_display or opt_display or None
            rep_rec_strength = (
                str(
                    rep_rec_obj.get("strength")
                    or rep_v2.get("recommendation_strength")
                    or ""
                ).strip()
                or None
            )
        else:
            raw_abs = rep_v2.get("recommendation_absence_reason")
            rep_rec_absence = str(raw_abs).strip() if raw_abs is not None else None
            if not rep_rec_absence:
                rep_rec_absence = None
            rep_rec_str = (
                None
                if rep_rec_absence == question_schema.V1_NO_RECOMMENDATION_REASON
                else rep_rec_absence
            )
            rep_rec_strength = (
                str(rep_v2.get("recommendation_strength") or "").strip() or None
            )

        raw_unc = rep_v2.get("uncertainty")
        rep_unc = (
            str(raw_unc).strip()
            if raw_unc is not None and str(raw_unc).strip()
            else None
        )
        rep_set_id = str(rep_v2.get("set_id") or "")
        rep_schema = rep["raw_schema"]

        rep_evidence: list[str] = []
        seen_ev: set[str] = set()
        for item_nr in member_dicts:
            evs = item_nr["v2"].get("evidence")
            if isinstance(evs, (list, tuple)):
                for ev in evs:
                    ev_s = str(ev).strip()
                    if ev_s and ev_s not in seen_ev:
                        seen_ev.add(ev_s)
                        rep_evidence.append(ev_s)

        groups.append(
            QuestionGroup(
                group_id=gid,
                fingerprint=fp,
                text=text,
                options=options,
                allow_free_text=allow_free,
                members=members,
                unblock_count=unblock_count,
                option_details=rep_opt_details,
                recommendation=rep_rec_str,
                recommendation_strength=rep_rec_strength,
                uncertainty=rep_unc,
                evidence=rep_evidence,
                subject_and_purpose=subject_and_purpose,
                question_kind=rep_question_kind,
                options_v2=rep_options_v2,
                recommendation_obj=rep_rec_obj,
                recommendation_absence_reason=rep_rec_absence,
                set_id=rep_set_id,
                schema=rep_schema,
            )
        )

    # 7. Sort groups by unblock count, action rank, lowest queue pos, and group_id
    def _group_sort_key(grp: QuestionGroup):
        # 1. unblock count descending
        # 2. ANY execute member precedes only review/preflight
        has_execute = any(m.action == "execute" for m in grp.members)
        action_rank = 0 if has_execute else 1
        # 3. lowest member queue position
        min_pos = min(
            (m.position for m in grp.members if m.position > 0), default=999999
        )
        # 4. lowest member question_id (natural ordering of questions within item)
        min_qid = min((m.question_id for m in grp.members if m.question_id), default="")
        # 5. stable group_id
        return (-grp.unblock_count, action_rank, min_pos, min_qid, grp.group_id)

    groups.sort(key=_group_sort_key)
    return groups


def group_open_questions(
    run_dir: Path | str,
    state: Mapping[str, Any] | None = None,
) -> list[QuestionGroup]:
    """Group all open questions belonging to the current park of awaiting-human items (E-01).

    Reads run-scoped qids (item['question_ids']) stored on each awaiting-human item
    in state['queue'], loads those question files from questions/, filters to status 'open',
    and passes them to group_questions.
    """
    run_dir = Path(run_dir).resolve()
    records: list[dict[str, Any]] = []

    if (
        isinstance(state, Mapping)
        and "queue" in state
        and isinstance(state["queue"], Sequence)
    ):
        for item in state["queue"]:
            if isinstance(item, Mapping) and item.get("status") == "awaiting-human":
                qids = item.get("question_ids") or []
                if not qids and item.get("questions"):
                    # Fallback to questions list
                    qids = [
                        q.get("question_id") or q.get("qid")
                        for q in item["questions"]
                        if isinstance(q, Mapping)
                        and (q.get("question_id") or q.get("qid"))
                    ]
                for qid in qids:
                    if not qid:
                        continue
                    q_data = read_question(run_dir, qid)
                    if q_data and q_data.get("status") == QUESTION_STATUS_OPEN:
                        if "position" in item and "position" not in q_data:
                            q_data["position"] = item["position"]
                        records.append(q_data)
    if not records:
        # Fallback if state has no awaiting-human items or no queue: read all open questions in questions/
        records = read_open_questions(run_dir)

    return group_questions(records, state)


def write_group_answer(
    run_dir: Path | str,
    state: Mapping[str, Any] | None,
    group_id: str,
    *,
    answer: str | None = None,
    choice: int | None = None,
    channel: str,
    sender: str,
    actor: str,
    replace: bool = False,
) -> GroupAnswerResult:
    """Write an answer to all open questions in a question group (spec 21bis-mex58 R4.2, R9.2, E-02).

    ``choice`` is a 0-based index into ``opt_labels`` passed through to ``write_answer``;
    callers accepting 1-based user input must subtract 1.

    Under answers/.group.lock:
    - recomputes the group with group_open_questions
    - refuses an unknown group_id
    - calls write_answer once per member, passing applied_to naming all members
    - returns per-member results and aggregate status
    """
    run_dir = Path(run_dir).resolve()
    answers_dir = run_dir / "answers"
    answers_dir.mkdir(parents=True, exist_ok=True)
    group_lock_file = answers_dir / ".group.lock"

    with FileLock(str(group_lock_file)):
        groups = group_open_questions(run_dir, state)
        matched_group = None
        for g in groups:
            if g.group_id == group_id:
                matched_group = g
                break

        if matched_group is None:
            return GroupAnswerResult(
                status="rejected",
                reason=f"unknown group_id: {group_id!r}",
                group_id=group_id,
                results={},
                applied_to=[],
            )

        applied_to = [
            {"question_id": m.question_id, "artifact_id6": m.artifact_id6}
            for m in matched_group.members
        ]

        results: dict[str, AnswerResult] = {}
        recorded_count = 0
        already_count = 0
        first_rejection_reason = "rejected"

        for m in matched_group.members:
            qid = m.question_id
            res = write_answer(
                run_dir,
                qid,
                answer=answer,
                choice=choice,
                channel=channel,
                sender=sender,
                actor=actor,
                applied_to=applied_to,
                replace=replace,
            )
            results[qid] = res
            if res.recorded:
                recorded_count += 1
            elif res.already:
                already_count += 1
            else:
                if first_rejection_reason == "rejected":
                    first_rejection_reason = res.reason

        if recorded_count > 0:
            status = "recorded"
            reason = "recorded"
        elif already_count == len(matched_group.members):
            status = "already"
            reason = "already answered"
        else:
            status = "rejected"
            reason = first_rejection_reason

        return GroupAnswerResult(
            status=status,
            reason=reason,
            group_id=group_id,
            results=results,
            applied_to=applied_to,
        )


def _clean_worker_text_for_answers_file(text: str) -> str:
    """Clean worker-authored text for answers.md: strip ANSI, control chars, and comment markers."""
    from agent_workflows import term

    s = term.strip_ansi(str(text))
    cleaned: list[str] = []
    for ch in s:
        if ch in ("\n", "\t") or (
            ord(ch) >= 32 and ord(ch) != 127 and unicodedata.category(ch) != "Cc"
        ):
            cleaned.append(ch)
    return "".join(cleaned).replace("<!--", "&lt;!--")


def _clean_single_line_for_answers_file(text: Any) -> str:
    """Sanitize a metadata value onto one line safe for answers.md headers and bullets."""
    cleaned = _clean_worker_text_for_answers_file("" if text is None else str(text))
    return " ".join(cleaned.replace("\n", " ").replace("\t", " ").split())


def _quote_worker_lines_for_answers_file(
    text: str,
    *,
    first_prefix: str = "",
    cont_prefix: str = "",
) -> list[str]:
    """Sanitize worker-authored text and prefix every emitted line with ``> ``."""
    cleaned = _clean_worker_text_for_answers_file(text)
    raw_lines = cleaned.splitlines() if cleaned else [""]
    out: list[str] = []
    for idx, raw_line in enumerate(raw_lines):
        prefix = first_prefix if idx == 0 else cont_prefix
        combined = f"{prefix}{raw_line}"
        out.append(f"> {combined}" if combined else ">")
    return out


def write_answers_file(
    run_dir: Path | str,
    state: Mapping[str, Any] | None = None,
    *,
    resume_command: str,
) -> Path:
    """Write <run_dir>/answers.md atomically with aw.question/v2 sections (spec 95cah-bic45 R-05)."""
    from agent_workflows import question_render

    run_dir = Path(run_dir).resolve()
    groups = group_open_questions(run_dir, state)

    run_id = str(
        (state.get("run_id") if isinstance(state, Mapping) else None) or run_dir.name
    )
    repo_p = (
        Path(str(state["repo"])).resolve()
        if isinstance(state, Mapping) and state.get("repo")
        else None
    )
    distinct_count = len(groups)
    all_artifacts = sorted({art for g in groups for art in g.raisers})
    artifact_count = len(all_artifacts)
    total_unblock = sum(g.unblock_count for g in groups)

    lines: list[str] = [
        f"# Answers for Run {run_id}",
        "",
        f"- Distinct questions: {distinct_count}",
        f"- Artifacts affected: {artifact_count}",
        f"- Total unblock count: {total_unblock}",
        "",
        "## How to answer",
        "",
        "Edit this file and fill in the `Answer:` line for any question below. "
        "Enter an option number, or type a free-text answer (a decision, a question, "
        "or a request for more context). You can also run:",
        f"  aw runs answer {run_id}",
        "",
        "To resume the run after editing answers:",
        "```sh",
        f"{resume_command}",
        "```",
        "",
    ]

    for idx, g in enumerate(groups, 1):
        q_v2 = group_to_question_v2(g, state=state, repo=repo_p)
        contexts = resolve_group_artifact_context(g, state=state, repo=repo_p)

        set_disp = _clean_single_line_for_answers_file(q_v2.get("set_id")) or "none"
        art_disp = (
            _clean_single_line_for_answers_file(
                q_v2.get("artifact_id") or q_v2.get("artifact_id6")
            )
            or "none"
        )
        qid_disp = (
            _clean_single_line_for_answers_file(
                q_v2.get("qid") or q_v2.get("question_id") or q_v2.get("oq_id")
            )
            or "none"
        )

        lines.append(f"<!-- aw:group {g.group_id} -->")
        lines.append(
            f"### Question {idx} of {distinct_count}: Set: {set_disp} ID: {art_disp} QID: {qid_disp}"
        )
        lines.append("")
        if contexts:
            lines.append("- Artifacts affected:")
            for ctx in contexts:
                c_set = _clean_single_line_for_answers_file(ctx.set_id) or "none"
                c_id = _clean_single_line_for_answers_file(ctx.artifact_id) or "unknown"
                c_title = _clean_single_line_for_answers_file(ctx.title) or "unknown"
                c_type = (
                    _clean_single_line_for_answers_file(
                        format_artifact_type_label(ctx.artifact_type)
                    )
                    or "unknown"
                )
                c_path = _clean_single_line_for_answers_file(ctx.rel_path) or "unknown"
                c_summary = _clean_single_line_for_answers_file(ctx.summary)
                bullet = f"  - Set: {c_set} | ID: {c_id} | Title: {c_title} | Type: {c_type} | Path: {c_path}"
                if c_summary:
                    bullet += f" | Summary: {c_summary}"
                lines.append(bullet)
        lines.append(f"- Unblocks: {g.unblock_count} item(s)")
        lines.append("")

        primary_qid = g.members[0].question_id if g.members else ""
        prior_exchanges = (
            resolve_question_thread(run_dir, primary_qid) if primary_qid else []
        )
        if prior_exchanges:
            lines.append("#### Earlier exchange")
            lines.append("")
            for ex_idx, ex in enumerate(prior_exchanges, 1):
                ex_qid = _clean_single_line_for_answers_file(ex.get("question_id"))
                ex_q = str(ex.get("subject_and_purpose") or "").strip()
                ex_ans = str(ex.get("answer") or "").strip()
                round_prefix = (
                    f"Round {ex_idx} ({ex_qid}): " if ex_qid else f"Round {ex_idx}: "
                )
                lines.extend(
                    _quote_worker_lines_for_answers_file(
                        ex_q or "(question text unavailable)",
                        first_prefix=round_prefix,
                        cont_prefix="  ",
                    )
                )
                lines.extend(
                    _quote_worker_lines_for_answers_file(
                        ex_ans or "(no reply recorded)",
                        first_prefix="  Your reply: ",
                        cont_prefix="    ",
                    )
                )
            lines.append("")

        # Subject and purpose (every worker line prefixed `> `)
        lines.append("#### Subject and purpose")
        lines.append("")
        subject = str(q_v2.get("subject_and_purpose") or g.text or "")
        lines.extend(_quote_worker_lines_for_answers_file(subject))
        lines.append("")

        # Evidence (or evidence_none_reason)
        lines.append("#### Evidence")
        lines.append("")
        raw_ev = q_v2.get("evidence")
        ev_items = (
            [str(ev) for ev in raw_ev if str(ev).strip()]
            if isinstance(raw_ev, Sequence) and not isinstance(raw_ev, (str, bytes))
            else []
        )
        if ev_items:
            for ev in ev_items:
                lines.extend(
                    _quote_worker_lines_for_answers_file(
                        ev, first_prefix="- ", cont_prefix="  "
                    )
                )
        else:
            ev_none = str(
                q_v2.get("evidence_none_reason") or "No repository evidence recorded."
            )
            lines.extend(_quote_worker_lines_for_answers_file(ev_none))
        lines.append("")

        # Options (omitted for free_text or empty options)
        q_kind = str(q_v2.get("question_kind") or "").strip()
        raw_opts = q_v2.get("options")
        opts_list: list[tuple[str, str]] = []
        if isinstance(raw_opts, Sequence) and not isinstance(raw_opts, (str, bytes)):
            for opt in raw_opts:
                if isinstance(opt, Mapping):
                    lbl = str(opt.get("label") or "").strip()
                    desc = str(opt.get("description") or "").strip()
                else:
                    lbl = str(opt).strip()
                    desc = ""
                if lbl:
                    opts_list.append((lbl, desc))
        has_options = q_kind != "free_text" and bool(opts_list)
        if has_options:
            lines.append("#### Options")
            lines.append("")
            for opt_idx, (opt_label, opt_desc) in enumerate(opts_list, 1):
                lines.extend(
                    _quote_worker_lines_for_answers_file(
                        opt_label, first_prefix=f"{opt_idx}. ", cont_prefix="   "
                    )
                )
                if opt_desc:
                    lines.extend(
                        _quote_worker_lines_for_answers_file(
                            opt_desc, first_prefix="   ", cont_prefix="   "
                        )
                    )
            lines.append("")

        # Recommendation (<strength>)
        rec_strength, rec_body = question_render.format_recommendation_parts(q_v2)
        clean_strength = _clean_single_line_for_answers_file(rec_strength) or "none"
        lines.append(f"#### Recommendation ({clean_strength})")
        lines.append("")
        lines.extend(_quote_worker_lines_for_answers_file(rec_body))
        lines.append("")

        # Optional Uncertainty (only when non-empty after stripping)
        raw_unc = q_v2.get("uncertainty")
        unc_clean = (
            _clean_worker_text_for_answers_file(str(raw_unc)).strip()
            if raw_unc is not None
            else ""
        )
        if unc_clean:
            lines.append("#### Uncertainty")
            lines.append("")
            lines.extend(_quote_worker_lines_for_answers_file(str(raw_unc)))
            lines.append("")

        hint = question_render.render_answer_hint(
            allow_free_text=bool(q_v2.get("allow_free_text", True)),
            timeout=None,
            has_options=has_options,
        )
        lines.append(hint)
        lines.append("")
        lines.append("Answer: ")
        lines.append("")

    stale_qs = [
        q
        for q in read_questions(run_dir)
        if isinstance(q, Mapping) and q.get("status") == QUESTION_STATUS_STALE
    ]
    if stale_qs:
        lines.append("## Stale questions (artifact modified since question parked)")
        lines.append("")
        lines.append(
            "These questions were marked stale because the target artifact changed after "
            "the question was raised; their answers were not applied automatically."
        )
        lines.append("")
        for sq in stale_qs:
            sq_id = (
                _clean_single_line_for_answers_file(
                    sq.get("question_id") or sq.get("qid")
                )
                or "unknown"
            )
            sq_art = (
                _clean_single_line_for_answers_file(
                    sq.get("artifact_id6") or sq.get("artifact_id")
                )
                or "unknown"
            )
            sq_reason = (
                _clean_single_line_for_answers_file(sq.get("status_reason"))
                or "artifact hash mismatch"
            )
            lines.append(f"- `{sq_id}` (artifact `{sq_art}`): {sq_reason}")
        lines.append("")

    target_file = run_dir / "answers.md"
    content = "\n".join(lines) + "\n"

    tmp_file = run_dir / f".tmp_answers_{os.getpid()}_{time.time_ns()}.md"
    try:
        with tmp_file.open("w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(str(tmp_file), str(target_file))
    finally:
        if tmp_file.exists():
            tmp_file.unlink()

    return target_file


def ingest_answers_file(
    run_dir: Path | str,
    state: Mapping[str, Any] | None = None,
) -> int:
    """Ingest answers filled into <run_dir>/answers.md (spec 21bis-mex58 R5.1, R5.2, E-03).

    Reads only the unquoted Answer: line directly following each group's quoted block
    under an <!-- aw:group <group_id> --> marker. Ignores empty answer lines.
    Writes non-empty answers through write_group_answer with channel="answers-file",
    actor="human", sender=getpass.getuser().
    Returns the count of answers recorded.
    """
    import getpass

    run_dir = Path(run_dir).resolve()
    answers_md = run_dir / "answers.md"
    if not answers_md.is_file():
        return 0

    try:
        content = answers_md.read_text(encoding="utf-8")
    except Exception:
        return 0

    groups_by_id = {g.group_id: g for g in group_open_questions(run_dir, state)}

    recorded_count = 0
    pattern = re.compile(r"<!--\s*aw:group\s+([A-Za-z0-9._-]+)\s*-->", re.MULTILINE)
    matches = list(pattern.finditer(content))
    for i, match in enumerate(matches):
        group_id = match.group(1).strip()
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(content)
        section = content[start:end]

        lines = section.splitlines()
        found_quoted = False
        answer_text = None
        for line in lines:
            stripped = line.strip()
            if stripped.startswith(">"):
                found_quoted = True
            elif found_quoted and stripped.startswith("Answer:"):
                ans_val = stripped[len("Answer:") :].strip()
                if ans_val:
                    answer_text = ans_val
                break

        if answer_text:
            group = groups_by_id.get(group_id)
            selected_choice: int | None = None
            selected_answer: str | None = None
            if (
                group is not None
                and group.options
                and re.fullmatch(r"[+-]?[0-9]+", answer_text)
            ):
                val_int = int(answer_text)
                if 1 <= val_int <= len(group.options):
                    selected_choice = val_int - 1
                    selected_answer = group.options[selected_choice]

            if selected_choice is None:
                cleaned = question_schema.strip_disallowed_control_chars(answer_text)[
                    :MAX_ANSWER_LENGTH
                ].strip()
                if not cleaned:
                    continue
                selected_answer = cleaned

            res = write_group_answer(
                run_dir,
                state,
                group_id,
                answer=selected_answer,
                choice=selected_choice,
                channel="answers-file",
                actor="human",
                sender=getpass.getuser(),
            )
            if res.recorded:
                recorded_count += 1

    return recorded_count
