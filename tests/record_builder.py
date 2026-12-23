"""Shared log-format test record builder routed through ``artifact_meta``.

All tracked test fixtures for the 8 governed record types are built through
``RecordBuilder`` rather than inline header strings. Every write goes through
``artifact_meta.create`` / ``artifact_meta.append`` (and ``artifact_meta.render_review_mirror``
plus subject-log ``op: "review"`` events for ``review`` per spec ``45xew-rij49`` Section 4.1a),
validates fields, status values, IDs, and placement rules before writing, uses deterministic
dates (``DEFAULT_WHEN = "2026-08-24"``), and enforces ``RECORD_FORMAT == "log"``.

Contract for ``text_only`` and ``raw_fields`` (IPD ``85zam-nus69`` F-02):
- ``text_only=True`` returns the rendered in-file text from
  ``artifact_meta.create(..., dry_run=True)["text"]`` (in-file mirror, managed banner,
  and Markdown body) without touching the repository; intended for in-memory readers
  (``artifact_meta.read_text``, ``ipd_lint.lint_text`` with companion ``State``).
- Any caller that writes a record to disk must call ``RecordBuilder(repo).<method>(...)``
  without ``text_only`` (or ``RecordBuilder(repo).materialize(...)``) so the companion
  ``meta/<id6>.jsonl`` log is created alongside the file.
- ``raw_fields`` injects negative-input or unvalidated metadata overrides without calling
  removed legacy bullet writers: in disk mode (``text_only=False``) it mutates mirror keys
  on disk, handles ``Concern``/``Scope`` body sections on IPDs, and patches event 1 in
  ``meta/<id6>.jsonl``; in ``text_only=True`` mode it mutates the in-file mirror/body text.

Golden baseline provenance (``87jur-xix51`` E-13 / V-16, regenerated for log format in ``85zam-nus69``):
``tests/fixtures/record_builder/ready_plan_text_golden.json`` stores 64 distinct
``tests.support.ready_plan_text`` parameter sets checked byte-for-byte.
"""

from __future__ import annotations

import datetime as _dt
import re as _re
import tempfile as _tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from agent_workflows import (
    artifact_core as _core,
)
from agent_workflows import (
    artifact_meta as _meta,
)
from agent_workflows import (
    artifact_naming as _naming,
)
from agent_workflows import (
    attention_contract as _attention,
)
from agent_workflows import (
    backlog as _backlog,
)
from agent_workflows import (
    ipd_authoring as _authoring,
)
from agent_workflows import (
    lifecycle_dirs as _lifecycle_dirs,
)
from agent_workflows import (
    plans as _plans,
)
from agent_workflows import (
    prompts as _prompts,
)
from agent_workflows import (
    releases as _releases,
)
from agent_workflows import (
    research_contract as _research_contract,
)
from agent_workflows import (
    review_findings as _review_findings,
)
from tools.migrations import m0001_convert as _m0001_convert

RECORD_FORMAT = "log"
DEFAULT_WHEN = "2026-08-24"
DEFAULT_PRIORITY = "medium"
DEFAULT_WORK_KIND = "chore"

_ACTOR: dict[str, Any] = {"tool": "record_builder"}

_PLURAL_FOR_TYPE: dict[str, str] = {
    "ipd": "plans",
    "spec": "specs",
    "backlog": "backlog",
    "research": "research",
    "release": "releases",
    "prompt": "prompts",
    "walkthrough": "walkthroughs",
    "review": "reviews",
}

_TYPE_FOR_PLURAL: dict[str, str] = {v: k for k, v in _PLURAL_FOR_TYPE.items()}

_FACET_FOR_TYPE: dict[str, str] = {
    "ipd": "ipd",
    "spec": "spec",
    "backlog": "backlog",
    "release": "release",
    "prompt": "prompt",
    "walkthrough": "walkthrough",
}

_VALID_STATUSES: dict[str, frozenset[str]] = {
    "ipd": frozenset(_plans.RECOGNIZED),
    "spec": frozenset(_attention.SPEC_STATUSES),
    "backlog": frozenset(_backlog.STATUSES),
    "research": frozenset(_research_contract.STATUSES),
    "release": frozenset(_releases.RELEASE_STATUSES),
    "prompt": frozenset(_attention._PROMPTS_MAP.keys()),
}

_REVIEW_FIELDS: frozenset[str] = frozenset(
    (
        "subject",
        "subject_id",
        "subject_type",
        "ref",
        "review_ref",
        "reviewed_at",
        "observed_day",
        "reviewer",
        "verdict",
        "legacy_verdict",
        "review_kind",
        "readiness",
        "review_depth",
        "findings_summary",
        "round",
    )
)

_SUFFIX_TO_RECORD_TYPE: tuple[tuple[str, str], ...] = (
    (".ipd.md", "ipd"),
    (".spec.md", "spec"),
    (".backlog.md", "backlog"),
    (".release.md", "release"),
    (".prompt.md", "prompt"),
    (".walkthrough.md", "walkthrough"),
    (".review.md", "review"),
    (".research-report.md", "research"),
    (".research-prompt.md", "research"),
    (".findings.md", "research"),
    (".survey.md", "research"),
    (".comparison.md", "research"),
)

_DRY_RUN_ROOT: Path | None = None


def _reset_dry_run_root() -> None:
    global _DRY_RUN_ROOT
    _DRY_RUN_ROOT = None


def _get_dry_run_context() -> Any:
    """Return a process-private ephemeral project context for ``text_only=True`` dry runs."""
    global _DRY_RUN_ROOT
    if _DRY_RUN_ROOT is None or not _DRY_RUN_ROOT.is_dir():
        try:
            from tests.support import register_process_tempdir
        except ModuleNotFoundError:
            from support import register_process_tempdir  # type: ignore[import-not-found]
        _DRY_RUN_ROOT = Path(_tempfile.mkdtemp(prefix="aw-rb-dryrun-"))
        register_process_tempdir(_DRY_RUN_ROOT, reset=_reset_dry_run_root)
        (_DRY_RUN_ROOT / ".aw" / "records").mkdir(parents=True, exist_ok=True)
        (_DRY_RUN_ROOT / ".aw" / "state").mkdir(parents=True, exist_ok=True)
    return _meta.legacy_context(_DRY_RUN_ROOT)


def _require_legacy_format() -> None:
    """Verify ``RECORD_FORMAT`` is the active log format; refuse unknown values."""
    if RECORD_FORMAT != "log":
        raise ValueError(f"unsupported RECORD_FORMAT {RECORD_FORMAT!r}; expected 'log'")


def _validate_day(when: str) -> str:
    if not isinstance(when, str) or not _re.fullmatch(r"\d{4}-\d{2}-\d{2}", when):
        raise ValueError(f"invalid date {when!r}; expected YYYY-MM-DD")
    _dt.date.fromisoformat(when)
    return when.replace("-", "")


def _validate_id(id6: str) -> str:
    _meta.validate_id6(id6)
    return id6


def _resolve_alias(
    primary: str | None,
    alias: str | None,
    *,
    primary_name: str,
    alias_name: str,
    default: str | None = None,
) -> str | None:
    if primary is not None and alias is not None and primary != alias:
        raise ValueError(
            f"conflicting {primary_name}={primary!r} and {alias_name}={alias!r}"
        )
    if primary is not None:
        return primary
    if alias is not None:
        return alias
    return default


def _validate_fields(record_type: str, fields: dict[str, Any]) -> None:
    allowed = frozenset(_meta.registry_fields(record_type)) - {"type"}
    for key in fields:
        if key not in allowed:
            raise ValueError(f"unknown field {key!r} for record type {record_type!r}")


def _validate_status(
    record_type: str,
    status: str | None,
    *,
    allow_none: bool = False,
) -> None:
    if status is None:
        if allow_none:
            return
        raise ValueError(f"status must not be None for record type {record_type!r}")
    valid = _VALID_STATUSES.get(record_type)
    if valid is not None and status not in valid:
        raise ValueError(
            f"illegal status {status!r} for record type {record_type!r}; "
            f"expected one of {sorted(valid)}"
        )


def _resolve_disposition(
    plural: str,
    default_disposition: str | None,
    disposition: str | None,
) -> str | None:
    subdirs = _lifecycle_dirs.LIFECYCLE_SUBDIRS.get(plural)
    if subdirs is None:
        if disposition is not None:
            raise ValueError(
                f"record type {plural!r} has no lifecycle subdirectories; "
                f"got disposition={disposition!r}"
            )
        return None
    chosen = default_disposition if disposition is None else disposition
    if chosen not in subdirs:
        raise ValueError(
            f"illegal disposition {chosen!r} for {plural!r}; expected one of {subdirs}"
        )
    return chosen


def _replace_section(text: str, heading_pattern: str, new_body_lines: list[str]) -> str:
    lines = text.splitlines()
    heading_re = _re.compile(heading_pattern)
    start_idx: int | None = None
    for idx, line in enumerate(lines):
        if heading_re.match(line):
            start_idx = idx
            break
    if start_idx is None:
        return text
    end_idx = len(lines)
    for idx in range(start_idx + 1, len(lines)):
        if lines[idx].startswith("## "):
            end_idx = idx
            break
    replacement: list[str] = [lines[start_idx]]
    if new_body_lines:
        replacement.append("")
        replacement.extend(new_body_lines)
        if end_idx < len(lines):
            replacement.append("")
    elif end_idx < len(lines):
        replacement.append("")
    updated = lines[:start_idx] + replacement + lines[end_idx:]
    return "\n".join(updated).rstrip("\n") + "\n"


def _apply_plan_body(skeleton: str, body: str | None) -> str:
    """Replace the post-header body of a log-format plan skeleton with ``body``."""
    if body is None:
        return skeleton
    cleaned = body.strip("\n")
    if cleaned.startswith("# "):
        return cleaned + "\n"
    lines = skeleton.splitlines()
    goal_idx: int | None = None
    for idx, line in enumerate(lines):
        if line.strip().startswith("## "):
            goal_idx = idx
            break
    if goal_idx is None:
        head = skeleton.rstrip("\n")
    else:
        head = "\n".join(lines[:goal_idx]).rstrip("\n")
    if not cleaned:
        return head + "\n"
    return head + "\n\n" + cleaned + "\n"


def _apply_open_questions(
    text: str,
    open_questions: str | Sequence[str] | None,
) -> str:
    if open_questions is None:
        return text
    if isinstance(open_questions, str):
        oq_lines = (
            open_questions.strip("\n").splitlines() if open_questions.strip() else []
        )
    else:
        oq_lines = []
        for item in open_questions:
            oq_lines.extend(str(item).rstrip("\n").splitlines())
    if _re.search(r"(?m)^## Open [Qq]uestions\s*$", text):
        return _replace_section(text, r"^## Open [Qq]uestions\s*$", oq_lines)
    if not oq_lines:
        return text
    return text.rstrip("\n") + "\n\n## Open questions\n\n" + "\n".join(oq_lines) + "\n"


def _upsert_body_section_before_goal(text: str, heading: str, value: str | None) -> str:
    """Insert, replace, or remove a ``## <heading>`` section ahead of ``## Goal``."""
    pat = rf"^##\s+{_re.escape(heading)}\s*$"
    if value is None:
        lines = text.splitlines()
        heading_re = _re.compile(pat)
        start_idx: int | None = None
        for idx, line in enumerate(lines):
            if heading_re.match(line):
                start_idx = idx
                break
        if start_idx is None:
            return text
        end_idx = len(lines)
        for idx in range(start_idx + 1, len(lines)):
            if lines[idx].startswith("## "):
                end_idx = idx
                break
        updated = lines[:start_idx] + lines[end_idx:]
        return "\n".join(updated).rstrip("\n") + "\n"

    val_lines = str(value).strip("\n").splitlines() or [""]
    if _re.search(rf"(?m){pat}", text):
        return _replace_section(text, pat, val_lines)
    section_block = f"## {heading}\n\n" + "\n".join(val_lines) + "\n\n"
    m_goal = _re.search(r"(?m)^## Goal\s*$", text)
    if m_goal:
        return text[: m_goal.start()] + section_block + text[m_goal.start() :]
    return text.rstrip("\n") + "\n\n" + section_block.rstrip("\n") + "\n"


def _normalize_raw_key(record_type: str, raw_key: str) -> tuple[str, str]:
    """Map a ``raw_fields`` key to ``(dest_kind, canonical_field)`` via ``m0001_convert.FIELD_DESTINATIONS``."""
    dest_map = _m0001_convert.FIELD_DESTINATIONS.get(record_type, {})
    if raw_key in dest_map:
        d = dest_map[raw_key]
        return d.kind, d.target
    low = raw_key.strip().lower()
    norm = low.replace("-", "_").replace(" ", "_")
    for k, d in dest_map.items():
        if k.lower() == low or k.lower().replace("-", "_").replace(" ", "_") == norm:
            return d.kind, d.target
    if norm in ("id", "id6"):
        return "identity", "id"
    if norm == "status":
        return "status", "status"
    return "log_field", norm


def _apply_raw_yaml_mirror(text: str, raw_updates: dict[str, Any]) -> str:
    """Mutate keys inside a leading ``--- ... ---`` YAML mirror block."""
    if not raw_updates:
        return text
    match = _re.match(r"^---\n(.*?)\n---\n(.*)$", text, _re.DOTALL)
    if not match:
        return text
    fm_lines = match.group(1).splitlines()
    body = match.group(2)
    for ykey, raw_val in raw_updates.items():
        pat = _re.compile(r"^" + _re.escape(ykey) + r":.*$")
        if raw_val is None:
            fm_lines = [line for line in fm_lines if not pat.match(line)]
            continue
        rendered_val = "" if raw_val == "" else str(raw_val)
        new_line = f"{ykey}: {rendered_val}" if rendered_val else f"{ykey}: "
        replaced = False
        updated_lines: list[str] = []
        for line in fm_lines:
            if pat.match(line):
                if not replaced:
                    updated_lines.append(new_line)
                    replaced = True
            else:
                updated_lines.append(line)
        if not replaced:
            updated_lines.append(new_line)
        fm_lines = updated_lines
    return "---\n" + "\n".join(fm_lines) + "\n---\n" + body


def _apply_raw_prompt_mirror(text: str, raw_updates: dict[str, Any]) -> str:
    """Mutate keys inside a leading ``<!-- aw-managed-prompt: ... -->`` comment mirror."""
    if not raw_updates:
        return text
    lines = text.splitlines()
    if not lines:
        return text
    first = lines[0]
    match = _re.match(
        r"^<!--\s*(aw-managed-prompt|aw-prompt):\s*(.*?)(?:\s*\.\s*(.*?))?\s*-->$",
        first,
    )
    if not match:
        return text
    tag = match.group(1)
    meta_part = match.group(2).strip()
    trailer = match.group(3)
    segs = [seg.strip() for seg in meta_part.split("|") if seg.strip()]
    for pkey, raw_val in raw_updates.items():
        prefix_re = _re.compile(r"^" + _re.escape(pkey) + r"\s*:", _re.IGNORECASE)
        if raw_val is None:
            segs = [s for s in segs if not prefix_re.match(s)]
            continue
        new_seg = f"{pkey}: {raw_val}"
        replaced = False
        new_segs: list[str] = []
        for seg in segs:
            if prefix_re.match(seg):
                if not replaced:
                    new_segs.append(new_seg)
                    replaced = True
            else:
                new_segs.append(seg)
        if not replaced:
            new_segs.append(new_seg)
        segs = new_segs
    joined = " | ".join(segs)
    if trailer:
        lines[0] = f"<!-- {tag}: {joined} . {trailer} -->"
    else:
        lines[0] = f"<!-- {tag}: {joined} -->"
    return "\n".join(lines) + ("\n" if text.endswith("\n") else "")


def _apply_raw_fields_to_text(
    text: str,
    raw_fields: dict[str, Any] | None,
    *,
    record_type: str,
    mirror_keys_only: bool,
) -> str:
    """Apply ``raw_fields`` overrides to the rendered text (mirror and optional IPD body sections)."""
    if not raw_fields:
        return text
    out = text
    mirror_updates: dict[str, Any] = {}
    for raw_key, raw_val in raw_fields.items():
        dest_kind, target = _normalize_raw_key(record_type, raw_key)
        if (
            record_type == "ipd"
            and dest_kind == "body_section"
            and target
            in (
                "Concern",
                "Scope",
            )
        ):
            out = _upsert_body_section_before_goal(
                out, target, None if raw_val is None else str(raw_val)
            )
            continue
        if dest_kind in ("identity", "status") or target in ("id", "status"):
            mirror_updates[target] = raw_val
        elif not mirror_keys_only:
            # In text_only=True mode, store non-mirror raw_fields in the mirror block so
            # artifact_meta.read_text sees negative-input overrides without a companion log.
            yaml_or_comment_key = (
                raw_key.strip().lower().replace(" ", "-")
                if record_type != "prompt"
                else raw_key.strip()
            )
            mirror_updates[yaml_or_comment_key] = raw_val
    if mirror_updates:
        if record_type == "prompt":
            out = _apply_raw_prompt_mirror(out, mirror_updates)
        else:
            out = _apply_raw_yaml_mirror(out, mirror_updates)
    return out


def _patch_log_with_raw_fields(
    log_path: Path,
    raw_fields: dict[str, Any],
    *,
    record_type: str,
) -> None:
    """Patch event 1 in ``meta/<id6>.jsonl`` with ``raw_fields`` overrides for disk fixtures."""
    if not log_path.is_file():
        return
    raw_lines = log_path.read_text(encoding="utf-8").splitlines(keepends=True)
    if not raw_lines:
        return
    ev0 = _meta.decode_line(raw_lines[0])
    fields = dict(ev0.get("fields") or {})
    changed = False
    for raw_key, raw_val in raw_fields.items():
        dest_kind, target = _normalize_raw_key(record_type, raw_key)
        if (
            record_type == "ipd"
            and dest_kind == "body_section"
            and target
            in (
                "Concern",
                "Scope",
            )
        ):
            continue
        if raw_val is None:
            if target in fields:
                fields.pop(target, None)
                changed = True
        else:
            fields[target] = raw_val
            changed = True
    if not changed:
        return
    ev0["fields"] = fields
    raw_lines[0] = _meta.encode_event(ev0)
    _core.atomic_write(log_path, "".join(raw_lines))


def _history_entries_to_events(
    history: Sequence[str | dict[str, Any]] | None,
    *,
    default_day: str,
    default_actor: str,
    default_readiness: str | None = None,
) -> list[dict[str, Any]]:
    """Convert ``history`` entries into valid ``artifact_meta`` log events."""
    if not history:
        return []
    events: list[dict[str, Any]] = []
    round_num = 1
    for entry in history:
        if isinstance(entry, dict):
            if "op" in entry:
                events.append(dict(entry))
                if entry.get("op") == "review":
                    round_num = max(round_num, int(entry.get("round", round_num)) + 1)
                continue
            day = str(entry.get("day", default_day))
            tag = str(entry.get("tag") or entry.get("status") or "note")
            actor = str(entry.get("actor", default_actor))
            msg = str(
                entry.get("message") if "message" in entry else entry.get("note", "")
            )
            if "review" in tag.lower():
                rev_ev: dict[str, Any] = {
                    "op": "review",
                    "round": round_num,
                    "review_kind": "gate",
                    "observed_day": day,
                    "reviewer": actor,
                }
                if msg in _meta.GATE_VERDICTS:
                    rev_ev["verdict"] = msg
                elif msg:
                    rev_ev["legacy_verdict"] = msg
                else:
                    rev_ev["verdict"] = "APPROVE"
                if default_readiness is not None:
                    rev_ev["readiness"] = default_readiness
                events.append(rev_ev)
                round_num += 1
            else:
                events.append(
                    {
                        "op": "note",
                        "message": f"{day} {tag} ({actor}): {msg}".strip(),
                    }
                )
        elif isinstance(entry, str):
            stripped = entry.strip()
            if not stripped:
                continue
            cleaned = stripped[2:].strip() if stripped.startswith("- ") else stripped
            m_rev = _re.match(
                r"^(?P<day>\d{4}-\d{2}-\d{2})\s+(?P<tag>/plan-review|/spec-review|review)\s+"
                r"\((?P<actor>[^)]+)\):\s*(?P<rest>.*)$",
                cleaned,
            )
            if m_rev:
                rest = m_rev.group("rest").strip()
                verdict_token = rest.split(";", 1)[0].strip()
                rev_ev = {
                    "op": "review",
                    "round": round_num,
                    "review_kind": "gate",
                    "observed_day": m_rev.group("day"),
                    "reviewer": m_rev.group("actor").strip(),
                }
                if verdict_token in _meta.GATE_VERDICTS:
                    rev_ev["verdict"] = verdict_token
                else:
                    rev_ev["legacy_verdict"] = verdict_token or "APPROVE"
                if rest:
                    rev_ev["message"] = rest
                if default_readiness is not None:
                    rev_ev["readiness"] = default_readiness
                events.append(rev_ev)
                round_num += 1
            else:
                events.append({"op": "note", "message": cleaned})
        else:
            raise TypeError(
                f"history entry must be str or dict, got {type(entry).__name__}"
            )
    return events


def _coerce_finding(
    item: _review_findings.Finding | dict[str, Any],
) -> _review_findings.Finding:
    if isinstance(item, _review_findings.Finding):
        finding = item
    elif isinstance(item, dict):
        finding = _review_findings.Finding(
            id=str(item["id"]),
            severity=str(item["severity"]),
            scope=str(item.get("scope", "general")),
            area=str(item.get("area", "general")),
            evidence=str(item.get("evidence", "observed")),
            finding=str(item.get("finding", "")),
            remediation_risk=str(item.get("remediation_risk", "low")),
            decision=str(item["decision"]),
            resolution=str(item.get("resolution", "")),
        )
    else:
        raise TypeError(f"finding must be Finding or dict, got {type(item).__name__}")
    if finding.severity not in _review_findings.SEVERITIES:
        raise ValueError(
            f"illegal finding severity {finding.severity!r}; "
            f"expected one of {_review_findings.SEVERITIES}"
        )
    if finding.decision not in _review_findings.DECISIONS:
        raise ValueError(
            f"illegal finding decision {finding.decision!r}; "
            f"expected one of {_review_findings.DECISIONS}"
        )
    return finding


def _coerce_decision(
    item: _review_findings.Decision | dict[str, Any],
) -> _review_findings.Decision:
    if isinstance(item, _review_findings.Decision):
        return item
    if isinstance(item, dict):
        return _review_findings.Decision(
            id=str(item["id"]),
            question=str(item.get("question", "")),
            chosen=str(item.get("chosen", "")),
            alternatives=str(item.get("alternatives", "none")),
            basis=str(item.get("basis", "evidence")),
            reversible=str(item.get("reversible", "yes")),
        )
    raise TypeError(f"decision must be Decision or dict, got {type(item).__name__}")


def _coerce_rounds(
    rounds: Sequence[_review_findings.Round | dict[str, Any]] | None,
) -> tuple[_review_findings.Round, ...]:
    if rounds is None:
        return (_review_findings.Round(number=1, findings=(), decisions=()),)
    coerced: list[_review_findings.Round] = []
    for idx, item in enumerate(rounds, start=1):
        if isinstance(item, _review_findings.Round):
            findings = tuple(_coerce_finding(f) for f in item.findings)
            decisions = tuple(_coerce_decision(d) for d in item.decisions)
            coerced.append(
                _review_findings.Round(
                    number=item.number,
                    findings=findings,
                    decisions=decisions,
                    line=item.line,
                )
            )
        elif isinstance(item, dict):
            num = int(item.get("number", idx))
            findings = tuple(_coerce_finding(f) for f in item.get("findings", ()))
            decisions = tuple(_coerce_decision(d) for d in item.get("decisions", ()))
            coerced.append(
                _review_findings.Round(
                    number=num,
                    findings=findings,
                    decisions=decisions,
                )
            )
        else:
            raise TypeError(f"round must be Round or dict, got {type(item).__name__}")
    return tuple(coerced)


def _render_review_body_log_format(
    *,
    subject_id: str,
    subject_type: str,
    rounds: Sequence[_review_findings.Round],
    review_ref: str | None = None,
) -> str:
    """Render a spec ``45xew-rij49`` Section 4.1a review file (YAML mirror + banner + rounds)."""
    mirror = _meta.render_review_mirror(subject_id, subject_type, review_ref=review_ref)
    lines: list[str] = [
        f"# Review findings: {subject_type} {subject_id}",
        "",
    ]
    for rnd in rounds:
        lines.append(f"## Round {rnd.number}")
        lines.append("")
        lines.append(f"### {_review_findings.H_FINDINGS}")
        lines.append("")
        lines.extend(
            _review_findings._table(
                _review_findings.FINDING_COLUMNS,
                [
                    (
                        f.id,
                        f.severity,
                        f.scope,
                        f.area,
                        f.evidence,
                        f.finding,
                        f.remediation_risk,
                        f.decision,
                        f.resolution,
                    )
                    for f in rnd.findings
                ],
            )
        )
        lines.append("")
        if rnd.decisions:
            lines.append(f"### {_review_findings.H_DECISIONS}")
            lines.append("")
            lines.extend(
                _review_findings._table(
                    _review_findings.DECISION_COLUMNS,
                    [
                        (
                            d.id,
                            d.question,
                            d.chosen,
                            d.alternatives,
                            d.basis,
                            d.reversible,
                        )
                        for d in rnd.decisions
                    ],
                )
            )
            lines.append("")
    return mirror + "\n".join(lines).rstrip("\n") + "\n"


class RecordBuilder:
    """Shared deterministic test fixture builder backed by ``artifact_meta``."""

    def __init__(self, repo_root: str | Path | None = None) -> None:
        self.repo_root: Path | None = Path(repo_root) if repo_root is not None else None

    def _require_repo_root(self) -> Path:
        if self.repo_root is None:
            raise ValueError(
                "repo_root is required when writing files (text_only=False)"
            )
        return self.repo_root

    def _dest_path(
        self,
        plural: str,
        disposition: str | None,
        filename: str,
        *,
        ctx: Any = None,
    ) -> tuple[Path, str]:
        if ctx is not None:
            records_dir = Path(ctx.logical_roots["records"])
            if self.repo_root is not None:
                try:
                    rel_records = records_dir.relative_to(self.repo_root.resolve())
                except ValueError:
                    pass
                else:
                    records_dir = self.repo_root / rel_records
        else:
            records_dir = Path(".aw") / "records"
        if disposition:
            rel_path = f"{plural}/{disposition}/{filename}"
            dest = records_dir / plural / disposition / filename
        else:
            rel_path = f"{plural}/{filename}"
            dest = records_dir / plural / filename
        return dest, rel_path

    def materialize(
        self,
        record_type: str,
        *,
        id6: str,
        fields: dict[str, Any],
        body: str,
        destination: str | Path,
        message: str | None = None,
        events: Sequence[dict[str, Any]] | None = None,
        raw_fields: dict[str, Any] | None = None,
        overwrite: bool = False,
    ) -> Path:
        """Write a log-format artifact and its ``meta/<id6>.jsonl`` log at ``destination``."""
        _require_legacy_format()
        eff_id = _validate_id(id6)
        _validate_fields(record_type, fields)
        repo_root = self._require_repo_root()
        ctx = _meta.legacy_context(repo_root)
        records_root = Path(ctx.logical_roots["records"])
        dest_p = Path(destination)
        if dest_p.is_absolute():
            rel_dest = dest_p.resolve().relative_to(records_root.resolve()).as_posix()
            abs_dest = dest_p
        else:
            candidate = (repo_root / dest_p).resolve()
            try:
                rel_dest = candidate.relative_to(records_root.resolve()).as_posix()
            except ValueError:
                rel_dest = str(destination).replace("\\", "/")
            display_records_root = records_root
            try:
                rel_records = records_root.resolve().relative_to(repo_root.resolve())
            except ValueError:
                pass
            else:
                display_records_root = repo_root / rel_records
            abs_dest = display_records_root / rel_dest
        abs_dest.parent.mkdir(parents=True, exist_ok=True)
        create_kwargs: dict[str, Any] = {
            "destination": rel_dest,
            "dry_run": False,
            "project_context": ctx,
            "actor": _ACTOR,
            "overwrite": overwrite,
        }
        if message is not None:
            create_kwargs["message"] = message
        res = _meta.create(
            eff_id,
            record_type,
            fields,
            body,
            **create_kwargs,
        )
        if not res.get("committed"):
            raise RuntimeError(f"artifact_meta.create did not commit: {res!r}")
        if events:
            app_res = _meta.append(
                eff_id,
                list(events),
                dry_run=False,
                project_context=ctx,
                actor=_ACTOR,
            )
            if not app_res.get("committed"):
                raise RuntimeError(f"artifact_meta.append did not commit: {app_res!r}")
        if raw_fields:
            current_text = abs_dest.read_text(encoding="utf-8")
            mutated = _apply_raw_fields_to_text(
                current_text,
                raw_fields,
                record_type=record_type,
                mirror_keys_only=True,
            )
            if mutated != current_text:
                _core.atomic_write(abs_dest, mutated)
            log_path = records_root / "meta" / f"{eff_id}.jsonl"
            _patch_log_with_raw_fields(log_path, raw_fields, record_type=record_type)
        return abs_dest

    def _emit_record(
        self,
        *,
        id6: str,
        record_type: str,
        filename: str,
        disposition: str | None,
        fields: dict[str, Any],
        body: str,
        message: str | None = None,
        followup_events: Sequence[dict[str, Any]] | None = None,
        raw_fields: dict[str, Any] | None = None,
        text_only: bool = False,
    ) -> Path | str:
        plural = _PLURAL_FOR_TYPE[record_type]
        if text_only:
            dry_ctx = _get_dry_run_context()
            _, rel_path = self._dest_path(plural, disposition, filename)
            create_kwargs: dict[str, Any] = {
                "destination": rel_path,
                "dry_run": True,
                "project_context": dry_ctx,
                "actor": _ACTOR,
            }
            if message is not None:
                create_kwargs["message"] = message
            res = _meta.create(
                id6,
                record_type,
                fields,
                body,
                **create_kwargs,
            )
            rendered = str(res["text"])
            if raw_fields:
                rendered = _apply_raw_fields_to_text(
                    rendered,
                    raw_fields,
                    record_type=record_type,
                    mirror_keys_only=False,
                )
            return rendered

        repo_root = self._require_repo_root()
        ctx = _meta.legacy_context(repo_root)
        dest, rel_path = self._dest_path(plural, disposition, filename, ctx=ctx)
        dest.parent.mkdir(parents=True, exist_ok=True)
        create_kwargs = {
            "destination": rel_path,
            "dry_run": False,
            "project_context": ctx,
            "actor": _ACTOR,
        }
        if message is not None:
            create_kwargs["message"] = message
        res = _meta.create(
            id6,
            record_type,
            fields,
            body,
            **create_kwargs,
        )
        if not res.get("committed"):
            raise RuntimeError(f"artifact_meta.create did not commit: {res!r}")
        if followup_events:
            app_res = _meta.append(
                id6,
                list(followup_events),
                dry_run=False,
                project_context=ctx,
                actor=_ACTOR,
            )
            if not app_res.get("committed"):
                raise RuntimeError(f"artifact_meta.append did not commit: {app_res!r}")
        if raw_fields:
            current_text = dest.read_text(encoding="utf-8")
            mutated = _apply_raw_fields_to_text(
                current_text,
                raw_fields,
                record_type=record_type,
                mirror_keys_only=True,
            )
            if mutated != current_text:
                _core.atomic_write(dest, mutated)
            records_root = Path(ctx.logical_roots["records"])
            log_path = records_root / "meta" / f"{id6}.jsonl"
            _patch_log_with_raw_fields(log_path, raw_fields, record_type=record_type)
        return dest

    def plan(
        self,
        *,
        id6: str | None = None,
        plan_id: str | None = None,
        kind: str | None = None,
        plan_role: str | None = None,
        title: str = "demo",
        author: str = "tester",
        when: str = DEFAULT_WHEN,
        set_name: str | None = None,
        set: str | None = None,
        order: int = 1,
        status: str = "draft",
        scope_paths: str = "agent_workflows/demo.py, tests/test_demo.py",
        item_dependencies: str = "none",
        priority: str | None = DEFAULT_PRIORITY,
        work_kind: str | None = DEFAULT_WORK_KIND,
        approval: str | None = None,
        readiness: str | None = None,
        disposition: str | None = None,
        slug: str | None = None,
        body: str | None = None,
        history: Sequence[str | dict[str, Any]] | None = None,
        open_questions: str | Sequence[str] | None = None,
        raw_fields: dict[str, Any] | None = None,
        text_only: bool = False,
        **extra_fields: Any,
    ) -> Path | str:
        """Build a log-format IPD fixture via ``ipd_authoring.build_skeleton`` + ``artifact_meta``."""
        _require_legacy_format()
        eff_id = _validate_id(
            _resolve_alias(
                id6, plan_id, primary_name="id6", alias_name="plan_id", default="abc123"
            )
            or "abc123"
        )
        ymd = _validate_day(when)
        eff_role = _resolve_alias(
            plan_role,
            kind,
            primary_name="plan_role",
            alias_name="kind",
            default="child",
        )
        eff_set = _resolve_alias(
            set, set_name, primary_name="set", alias_name="set_name", default="demo"
        )
        assert eff_role is not None and eff_set is not None
        _validate_status("ipd", status)
        eff_disp = _resolve_disposition("plans", "pending", disposition)

        create_fields: dict[str, Any] = {
            "status": status,
            "plan_role": eff_role,
            "title": title,
            "author": author,
            "set": eff_set,
            "order": int(order),
            "scope_paths": scope_paths,
            "item_dependencies": item_dependencies,
            "priority": priority or DEFAULT_PRIORITY,
            "work_kind": work_kind or DEFAULT_WORK_KIND,
            "highest_e_allocated": "01",
        }
        if approval is not None:
            create_fields["approval"] = approval
        for fk, fv in extra_fields.items():
            if fv is not None:
                create_fields[fk] = fv
        check_fields = dict(create_fields)
        if readiness is not None:
            check_fields["readiness"] = readiness
        _validate_fields("ipd", check_fields)

        skeleton = _authoring.build_skeleton(
            kind=eff_role,
            title=title,
            author=author,
            when=when,
            set_name=eff_set,
            order=order,
            plan_id=eff_id,
        )
        plan_body = _apply_plan_body(skeleton, body)
        plan_body = _apply_open_questions(plan_body, open_questions)

        followup_events: list[dict[str, Any]] = []
        if history is not None:
            followup_events = _history_entries_to_events(
                history,
                default_day=when,
                default_actor=author,
                default_readiness=readiness,
            )
            if readiness is not None and not any(
                ev.get("op") == "review" and ev.get("readiness")
                for ev in followup_events
            ):
                create_fields["readiness"] = readiness
        elif readiness is not None:
            followup_events = [
                {
                    "op": "review",
                    "round": 1,
                    "review_kind": "gate",
                    "verdict": "APPROVE",
                    "readiness": readiness,
                    "observed_day": when,
                    "reviewer": author,
                    "message": "APPROVE",
                }
            ]

        eff_slug = _core.kebab(slug or title or eff_set) or "plan"
        filename = _naming.build_clustered_name(
            date=ymd,
            set_id=eff_set,
            order=order,
            id6=eff_id,
            slug=eff_slug,
            artifact_type="ipd",
        )
        return self._emit_record(
            id6=eff_id,
            record_type="ipd",
            filename=filename,
            disposition=eff_disp,
            fields=create_fields,
            body=plan_body,
            message="created.",
            followup_events=followup_events or None,
            raw_fields=raw_fields,
            text_only=text_only,
        )

    def spec(
        self,
        *,
        id6: str = "sp1001",
        title: str = "demo",
        author: str = "aw specs new",
        when: str = DEFAULT_WHEN,
        set_name: str | None = None,
        set: str | None = None,
        order: int = 1,
        status: str = "draft",
        summary: str = "",
        disposition: str | None = None,
        slug: str | None = None,
        body: str | None = None,
        history: Sequence[str | dict[str, Any]] | None = None,
        raw_fields: dict[str, Any] | None = None,
        text_only: bool = False,
        **extra_fields: Any,
    ) -> Path | str:
        """Build a log-format spec fixture via ``artifact_meta``."""
        _require_legacy_format()
        eff_id = _validate_id(id6)
        ymd = _validate_day(when)
        eff_set = _resolve_alias(
            set, set_name, primary_name="set", alias_name="set_name", default=eff_id
        )
        assert eff_set is not None
        _validate_status("spec", status)
        eff_disp = _resolve_disposition("specs", status, disposition)

        create_fields: dict[str, Any] = {
            "status": status,
            "author": author,
            "title": title,
            "set": eff_set,
            "order": int(order),
        }
        for fk, fv in extra_fields.items():
            if fv is not None:
                create_fields[fk] = fv
        _validate_fields("spec", create_fields)

        body_prose = (
            body.strip("\n")
            if body is not None
            else (f"## Scope\n\n{summary}" if summary else "## Scope\n\nSpec scope.")
        )
        spec_body = (
            f"# Spec: {title}\n\n{body_prose}\n" if body_prose else f"# Spec: {title}\n"
        )
        eff_slug = _core.kebab(slug or title or eff_set) or "spec"
        filename = _naming.build_clustered_name(
            date=ymd,
            set_id=eff_set,
            order=order,
            id6=eff_id,
            slug=eff_slug,
            artifact_type="spec",
        )
        followup_events = _history_entries_to_events(
            history, default_day=when, default_actor=author
        )
        return self._emit_record(
            id6=eff_id,
            record_type="spec",
            filename=filename,
            disposition=eff_disp,
            fields=create_fields,
            body=spec_body,
            message="created.",
            followup_events=followup_events or None,
            raw_fields=raw_fields,
            text_only=text_only,
        )

    def backlog(
        self,
        *,
        id6: str = "bl1001",
        summary: str = "Demo backlog item",
        priority: str = DEFAULT_PRIORITY,
        work_kind: str = DEFAULT_WORK_KIND,
        status: str = "open",
        when: str = DEFAULT_WHEN,
        set_name: str | None = None,
        set: str | None = None,
        order: int = 1,
        author: str = "aw backlog",
        disposition: str | None = None,
        slug: str | None = None,
        body: str | None = None,
        history: Sequence[str | dict[str, Any]] | None = None,
        raw_fields: dict[str, Any] | None = None,
        text_only: bool = False,
        **extra_fields: Any,
    ) -> Path | str:
        """Build a log-format backlog fixture via ``artifact_meta``."""
        _require_legacy_format()
        eff_id = _validate_id(id6)
        ymd = _validate_day(when)
        eff_set = _resolve_alias(
            set, set_name, primary_name="set", alias_name="set_name", default=eff_id
        )
        assert eff_set is not None
        _validate_status("backlog", status)
        eff_disp = _resolve_disposition("backlog", status, disposition)

        create_fields: dict[str, Any] = {
            "status": status,
            "set": eff_set,
            "priority": priority,
            "work_kind": work_kind,
            "summary": summary,
        }
        for fk, fv in extra_fields.items():
            if fv is not None:
                create_fields[fk] = fv
        _validate_fields("backlog", create_fields)

        eff_slug = _core.kebab(slug or summary or eff_set) or "backlog"
        filename = _naming.build_clustered_name(
            date=ymd,
            set_id=eff_set,
            order=order,
            id6=eff_id,
            slug=eff_slug,
            artifact_type="backlog",
        )
        backlog_body = (
            body.strip("\n") + "\n" if (body is not None and body.strip()) else ""
        )
        followup_events = _history_entries_to_events(
            history, default_day=when, default_actor=author
        )
        return self._emit_record(
            id6=eff_id,
            record_type="backlog",
            filename=filename,
            disposition=eff_disp,
            fields=create_fields,
            body=backlog_body,
            message=summary or "created.",
            followup_events=followup_events or None,
            raw_fields=raw_fields,
            text_only=text_only,
        )

    def research(
        self,
        *,
        id6: str = "rs1001",
        topic: str | Sequence[str] = "Demo research topic",
        research_kind: str | None = None,
        kind: str | None = None,
        status: str | None = "reference",
        outcome: str = "informational",
        when: str = DEFAULT_WHEN,
        set_name: str | None = None,
        set: str | None = None,
        order: int = 1,
        model: str = "",
        summary: str = "",
        consumed_by: Sequence[str] | None = None,
        disposition: str | None = None,
        slug: str | None = None,
        body: str | None = None,
        raw_fields: dict[str, Any] | None = None,
        text_only: bool = False,
        **extra_fields: Any,
    ) -> Path | str:
        """Build a log-format research fixture via ``artifact_meta``."""
        _require_legacy_format()
        eff_id = _validate_id(id6)
        ymd = _validate_day(when)
        eff_kind = _resolve_alias(
            research_kind,
            kind,
            primary_name="research_kind",
            alias_name="kind",
            default="research-report",
        )
        eff_set = _resolve_alias(
            set, set_name, primary_name="set", alias_name="set_name", default="demo"
        )
        assert eff_kind is not None and eff_set is not None
        if eff_kind not in _research_contract.KINDS:
            raise ValueError(
                f"illegal research_kind {eff_kind!r}; "
                f"expected one of {sorted(_research_contract.KINDS)}"
            )
        _validate_status(
            "research",
            status,
            allow_none=(eff_kind == "research-prompt"),
        )
        if outcome not in _research_contract.OUTCOMES:
            raise ValueError(
                f"illegal outcome {outcome!r}; "
                f"expected one of {sorted(_research_contract.OUTCOMES)}"
            )
        eff_disp = _resolve_disposition("research", None, disposition)

        if isinstance(topic, str):
            topic_list = [topic.strip()] if topic.strip() else []
            topic_label = topic
        else:
            topic_list = [str(t).strip() for t in topic if str(t).strip()]
            topic_label = ", ".join(topic_list)

        create_fields: dict[str, Any] = {
            "created": ymd,
            "set": eff_set,
            "order": int(order),
            "topic": topic_list,
            "model": model or None,
            "research_kind": eff_kind,
            "outcome": outcome,
            "summary": summary,
            "consumed_by": list(consumed_by) if consumed_by is not None else [],
        }
        if status is not None:
            create_fields["status"] = status
        for fk, fv in extra_fields.items():
            if fv is not None:
                create_fields[fk] = fv
        _validate_fields("research", create_fields)

        eff_slug = _core.kebab(slug or topic_label or eff_set) or "research"
        filename = _research_contract.format_name(
            _research_contract.ResearchName(
                date=ymd,
                set_id=eff_set,
                order=f"{int(order):02d}",
                id6=eff_id,
                slug=eff_slug,
                model=model,
                kind=eff_kind,
            )
        )
        research_body = (
            body
            if body is not None
            else f"# {topic_label or eff_set}\n\n## Findings\n\nResearch notes.\n"
        )
        return self._emit_record(
            id6=eff_id,
            record_type="research",
            filename=filename,
            disposition=eff_disp,
            fields=create_fields,
            body=research_body,
            raw_fields=raw_fields,
            text_only=text_only,
        )

    def release(
        self,
        *,
        id6: str = "rl1001",
        version: str = "1.0.0",
        status: str = "planned",
        summary: str = "Demo release summary",
        when: str = DEFAULT_WHEN,
        set_name: str | None = None,
        set: str | None = None,
        order: int = 1,
        author: str = "aw releases",
        disposition: str | None = None,
        slug: str | None = None,
        body: str | None = None,
        history: Sequence[str | dict[str, Any]] | None = None,
        raw_fields: dict[str, Any] | None = None,
        text_only: bool = False,
        **extra_fields: Any,
    ) -> Path | str:
        """Build a log-format release fixture via ``artifact_meta``."""
        _require_legacy_format()
        eff_id = _validate_id(id6)
        ymd = _validate_day(when)
        eff_set = _resolve_alias(
            set, set_name, primary_name="set", alias_name="set_name", default=eff_id
        )
        assert eff_set is not None
        _validate_status("release", status)
        eff_disp = _resolve_disposition("releases", None, disposition)

        create_fields: dict[str, Any] = {
            "status": status,
            "version": version,
            "set": eff_set,
            "order": int(order),
            "title": f"Release: {version}",
        }
        if summary and summary.strip():
            create_fields["short_description"] = summary
        for fk, fv in extra_fields.items():
            if fv is not None:
                create_fields[fk] = fv
        _validate_fields("release", create_fields)

        eff_slug = _core.kebab(slug or version or eff_set) or "release"
        filename = _naming.build_clustered_name(
            date=ymd,
            set_id=eff_set,
            order=order,
            id6=eff_id,
            slug=eff_slug,
            artifact_type="release",
        )
        release_body = (
            body
            if body is not None
            else f"# Release: {version}\n\n## Summary\n\n{summary}\n"
        )
        followup_events = _history_entries_to_events(
            history, default_day=when, default_actor=author
        )
        return self._emit_record(
            id6=eff_id,
            record_type="release",
            filename=filename,
            disposition=eff_disp,
            fields=create_fields,
            body=release_body,
            message=summary or "created.",
            followup_events=followup_events or None,
            raw_fields=raw_fields,
            text_only=text_only,
        )

    def prompt(
        self,
        *,
        id6: str = "pr1001",
        prompt_kind: str | None = None,
        kind: str | None = None,
        status: str = _prompts.DEFAULT_STATUS,
        short_description: str = "Demo staged prompt",
        when: str = DEFAULT_WHEN,
        set_name: str | None = None,
        set: str | None = None,
        order: int = 1,
        author: str | None = None,
        disposition: str | None = None,
        slug: str | None = None,
        body: str | None = None,
        raw_fields: dict[str, Any] | None = None,
        text_only: bool = False,
        **extra_fields: Any,
    ) -> Path | str:
        """Build a log-format staged prompt fixture via ``artifact_meta``."""
        _require_legacy_format()
        eff_id = _validate_id(id6)
        ymd = _validate_day(when)
        eff_kind = _resolve_alias(
            prompt_kind,
            kind,
            primary_name="prompt_kind",
            alias_name="kind",
            default="run-once",
        )
        eff_set = _resolve_alias(
            set, set_name, primary_name="set", alias_name="set_name", default=eff_id
        )
        assert eff_kind is not None and eff_set is not None
        if eff_kind not in _prompts.PROMPT_KINDS:
            raise ValueError(
                f"illegal prompt_kind {eff_kind!r}; "
                f"expected one of {_prompts.PROMPT_KINDS}"
            )
        _validate_status("prompt", status)
        eff_disp = _resolve_disposition("prompts", _prompts.PENDING_BUCKET, disposition)

        create_fields: dict[str, Any] = {
            "prompt_kind": eff_kind,
            "set": eff_set,
            "order": int(order),
            "status": status,
            "created_day": when,
            "short_description": short_description,
        }
        if author is not None:
            create_fields["author"] = author
        for fk, fv in extra_fields.items():
            if fv is not None:
                create_fields[fk] = fv
        _validate_fields("prompt", create_fields)

        eff_slug = _core.kebab(slug or short_description or eff_set) or "prompt"
        filename = _naming.build_clustered_name(
            date=ymd,
            set_id=eff_set,
            order=order,
            id6=eff_id,
            slug=eff_slug,
            artifact_type="prompt",
        )
        prompt_body = (
            body
            if body is not None
            else f"# Prompt: {short_description}\n\nPrompt body.\n"
        )
        return self._emit_record(
            id6=eff_id,
            record_type="prompt",
            filename=filename,
            disposition=eff_disp,
            fields=create_fields,
            body=prompt_body,
            raw_fields=raw_fields,
            text_only=text_only,
        )

    def walkthrough(
        self,
        *,
        id6: str = "wt1001",
        target_id: str = "abc123",
        when: str = DEFAULT_WHEN,
        set_name: str | None = None,
        set: str | None = None,
        order: int = 1,
        disposition: str | None = None,
        slug: str | None = None,
        body: str | None = None,
        raw_fields: dict[str, Any] | None = None,
        text_only: bool = False,
        **extra_fields: Any,
    ) -> Path | str:
        """Build a log-format walkthrough fixture via ``artifact_meta``."""
        _require_legacy_format()
        eff_id = _validate_id(id6)
        _validate_id(target_id)
        ymd = _validate_day(when)
        eff_set = _resolve_alias(
            set, set_name, primary_name="set", alias_name="set_name", default="demo"
        )
        assert eff_set is not None
        eff_disp = _resolve_disposition("walkthroughs", None, disposition)

        create_fields: dict[str, Any] = {
            "set": eff_set,
            "order": int(order),
            "target_id": target_id,
        }
        for fk, fv in extra_fields.items():
            if fv is not None:
                create_fields[fk] = fv
        _validate_fields("walkthrough", create_fields)

        eff_slug = _core.kebab(slug or eff_set) or "walkthrough"
        filename = _naming.build_clustered_name(
            date=ymd,
            set_id=eff_set,
            order=order,
            id6=eff_id,
            slug=eff_slug,
            artifact_type="walkthrough",
        )
        wt_body = (
            body
            if body is not None
            else f"# Walkthrough: {eff_set}\n\n## Summary\n\nWalkthrough notes.\n"
        )
        return self._emit_record(
            id6=eff_id,
            record_type="walkthrough",
            filename=filename,
            disposition=eff_disp,
            fields=create_fields,
            body=wt_body,
            raw_fields=raw_fields,
            text_only=text_only,
        )

    def review(
        self,
        subject: str,
        *,
        rounds: Sequence[_review_findings.Round | dict[str, Any]] | None = None,
        subject_type: str = "ipd",
        when: str = DEFAULT_WHEN,
        reviewed_at: str | None = None,
        reviewer: str = "opencode/test-model",
        verdict: str = "APPROVE",
        set_name: str | None = None,
        set: str | None = None,
        order: int = 1,
        disposition: str | None = None,
        slug: str = "review",
        review_ref: str | None = None,
        review_kind: str = "gate",
        readiness: str | None = None,
        review_depth: str | None = None,
        text_only: bool = False,
    ) -> Path | str:
        """Build a spec ``45xew-rij49`` Section 4.1a review findings fixture.

        Reviews have no ``meta/<id6>.jsonl`` log of their own. This writes the
        ``.review.md`` file with ``artifact_meta.render_review_mirror`` plus round
        tables, and when ``text_only=False`` and ``meta/<subject>.jsonl`` exists,
        appends one ``op: "review"`` event per round to the subject's log.
        """
        _require_legacy_format()
        eff_subject = _validate_id(subject)
        eff_day = reviewed_at if reviewed_at is not None else when
        ymd = _validate_day(eff_day)
        if subject_type not in _review_findings.SUBJECT_TYPES:
            raise ValueError(
                f"illegal subject_type {subject_type!r}; "
                f"expected one of {_review_findings.SUBJECT_TYPES}"
            )
        if not isinstance(reviewer, str) or not reviewer.strip():
            raise ValueError("reviewer must be a non-empty string")
        if not isinstance(verdict, str) or not verdict.strip():
            raise ValueError("verdict must be a non-empty string")
        if review_kind not in ("gate", "refinement"):
            raise ValueError(
                f"illegal review_kind {review_kind!r}; expected 'gate' or 'refinement'"
            )
        eff_disp = _resolve_disposition("reviews", None, disposition)
        eff_set = _resolve_alias(
            set,
            set_name,
            primary_name="set",
            alias_name="set_name",
            default=eff_subject,
        )
        assert eff_set is not None
        coerced_rounds = _coerce_rounds(rounds)

        rendered = _render_review_body_log_format(
            subject_id=eff_subject,
            subject_type=subject_type,
            rounds=coerced_rounds,
            review_ref=review_ref,
        )
        if text_only:
            return rendered

        repo_root = self._require_repo_root()
        ctx = _meta.legacy_context(repo_root)
        eff_slug = _core.kebab(slug or eff_subject) or "review"
        filename = _review_findings.build_review_name(
            date=ymd,
            set_id=eff_set,
            order=order,
            subject_id6=eff_subject,
            slug=eff_slug,
        )
        dest, _ = self._dest_path("reviews", eff_disp, filename, ctx=ctx)
        dest.parent.mkdir(parents=True, exist_ok=True)
        _core.atomic_write(dest, rendered)

        records_root = Path(ctx.logical_roots["records"])
        subject_log = records_root / "meta" / f"{eff_subject}.jsonl"
        if subject_log.is_file():
            review_events: list[dict[str, Any]] = []
            for rnd in coerced_rounds:
                ev: dict[str, Any] = {
                    "op": "review",
                    "round": rnd.number,
                    "review_kind": review_kind,
                    "observed_day": eff_day,
                    "reviewer": reviewer,
                }
                if review_ref is not None and str(review_ref).strip():
                    ev["review_ref"] = str(review_ref).strip()
                if review_kind == "gate" and verdict in _meta.GATE_VERDICTS:
                    ev["verdict"] = verdict
                elif (
                    review_kind == "refinement" and verdict in _meta.REFINEMENT_VERDICTS
                ):
                    ev["verdict"] = verdict
                else:
                    ev["legacy_verdict"] = verdict
                if readiness is not None and review_kind == "gate":
                    ev["readiness"] = readiness
                if review_depth is not None:
                    ev["review_depth"] = review_depth
                if rnd.findings:
                    ev["findings_summary"] = f"{len(rnd.findings)} finding(s)"
                review_events.append(ev)
            app_res = _meta.append(
                eff_subject,
                review_events,
                dry_run=False,
                project_context=ctx,
                actor=_ACTOR,
            )
            if not app_res.get("committed"):
                raise RuntimeError(
                    f"artifact_meta.append review events did not commit: {app_res!r}"
                )
        return dest


def _infer_record_type(
    record_path: Path,
    text: str,
    record_type: str | None,
) -> str:
    if record_type is not None:
        low = record_type.strip().lower()
        if low in ("review", "reviews"):
            return "review"
        if low in _PLURAL_FOR_TYPE:
            return low
        if low in _TYPE_FOR_PLURAL:
            return _TYPE_FOR_PLURAL[low]
        raise ValueError(f"unknown record type {record_type!r}")

    name = record_path.name
    for suffix, rtype in _SUFFIX_TO_RECORD_TYPE:
        if name.endswith(suffix):
            return rtype

    for part in reversed(record_path.parts[:-1]):
        if part == "reviews":
            return "review"
        mapped = _TYPE_FOR_PLURAL.get(part)
        if mapped is not None:
            return mapped

    stripped = text.lstrip("\ufeff")
    if stripped.startswith("<!--"):
        first_line = stripped.splitlines()[0] if stripped.splitlines() else ""
        if _re.match(r"\A<!--\s*(?:aw-managed-prompt|aw-prompt):", first_line):
            return "prompt"
    if stripped.startswith("---"):
        try:
            _meta.parse_review_mirror(stripped)
            return "review"
        except ValueError:
            pass
    return "ipd"


def _resolve_context_for_path(record_path: Path) -> tuple[Path, Any]:
    """Derive ``(records_root, project_context)`` from a record file's on-disk path."""
    resolved = record_path.resolve()
    records_root: Path | None = None
    repo_root: Path | None = None
    for parent in resolved.parents:
        if (parent / "meta").is_dir():
            records_root = parent
            if parent.name == "records" and parent.parent.name == ".aw":
                repo_root = parent.parent.parent
            elif parent.name == ".agents":
                repo_root = parent.parent
            else:
                repo_root = parent.parent
            break
        if parent.name == "records" and parent.parent.name == ".aw":
            records_root = parent
            repo_root = parent.parent.parent
            break
        if parent.name == ".agents":
            records_root = parent
            repo_root = parent.parent
            break
    if records_root is None:
        records_root = resolved.parent
        repo_root = resolved.parent
    assert repo_root is not None
    state_root = repo_root / ".aw" / "state"
    ctx = type(
        "RecordBuilderContext",
        (),
        {
            "logical_roots": {
                "records": str(records_root),
                "state": str(state_root),
            },
            "repo_root": repo_root,
        },
    )()
    return records_root, ctx


def _read_state_field(state: _meta.State, field: str) -> Any:
    if field == "id":
        return state.id6 or None
    if field == "status":
        return state.status
    if field == "set":
        return state.set_id if state.set_id is not None else state.fields.get("set")
    if field == "order":
        if state.order_nn is not None:
            return state.order_nn
        return state.fields.get("order")
    if field == "title":
        return state.title if state.title is not None else state.fields.get("title")
    if field == "short_description":
        return (
            state.short_description
            if state.short_description is not None
            else state.fields.get("short_description")
        )
    if field == "created_day":
        return (
            state.created_day
            if state.created_day is not None
            else state.fields.get("created_day")
        )
    if field in state.fields:
        return state.fields[field]
    return None


def _values_match(observed: Any, expected: Any) -> bool:
    if observed is None:
        return False
    if observed == expected:
        return True
    if isinstance(observed, int) and isinstance(expected, str):
        return str(observed) == expected
    if isinstance(observed, str) and isinstance(expected, int):
        return observed == str(expected)
    if isinstance(observed, list) and isinstance(expected, str):
        return ", ".join(str(x) for x in observed) == expected
    return False


def _validate_and_parse_mirror(
    record_path: Path, text: str, record_type: str
) -> dict[str, Any]:
    """Strictly parse the on-disk post-cutover mirror for ``record_type``."""
    stripped = text.lstrip("\ufeff")
    try:
        if record_type == "prompt":
            return _meta.parse_staged_prompt_mirror(stripped)
        if record_type in ("walkthrough", "roadmap"):
            return _meta.parse_walkthrough_mirror(stripped)
        if record_type == "research":
            return _meta.parse_artifact_mirror(stripped, allow_statusless=True)
        return _meta.parse_artifact_mirror(stripped, allow_statusless=False)
    except ValueError as exc:
        raise AssertionError(
            f"{record_path}: invalid {record_type} in-file mirror: {exc}"
        ) from exc


def _read_review_observed(
    record_path: Path,
    text: str,
    field: str,
) -> Any:
    if field not in _REVIEW_FIELDS:
        raise ValueError(f"unknown field {field!r} for record type 'review'")
    try:
        mirror = _meta.parse_review_mirror(text.lstrip("\ufeff"))
    except ValueError as exc:
        raise AssertionError(
            f"{record_path}: invalid review in-file mirror: {exc}"
        ) from exc
    if field in ("subject", "subject_id"):
        return mirror.get("subject")
    if field == "subject_type":
        return mirror.get("subject_type")
    if field in ("ref", "review_ref"):
        return mirror.get("ref")

    subject_id = mirror["subject"]
    records_root, ctx = _resolve_context_for_path(record_path)
    subject_log = records_root / "meta" / f"{subject_id}.jsonl"
    if not subject_log.is_file():
        return None
    events = [
        ev
        for ev in _meta.history(subject_id, project_context=ctx)
        if ev.get("op") == "review"
    ]
    mirror_ref = mirror.get("ref")
    if mirror_ref is not None:
        events = [ev for ev in events if ev.get("review_ref") == mirror_ref]
    if not events:
        return None
    latest = events[-1]
    if field == "verdict":
        return latest.get("verdict") or latest.get("legacy_verdict")
    if field in ("reviewed_at", "observed_day"):
        return latest.get("observed_day")
    return latest.get(field)


def _load_verified_log_state(
    record_path: Path,
    text: str,
    resolved_type: str,
    field: str,
) -> _meta.State:
    allowed = frozenset(_meta.registry_fields(resolved_type)) | {"id", "status"}
    if field not in allowed:
        raise ValueError(f"unknown field {field!r} for record type {resolved_type!r}")
    mirror = _validate_and_parse_mirror(record_path, text, resolved_type)
    id6 = str(mirror["id"])
    records_root, ctx = _resolve_context_for_path(record_path)
    log_path = records_root / "meta" / f"{id6}.jsonl"
    if not log_path.is_file():
        raise AssertionError(
            f"{record_path}: missing companion metadata log {log_path.name} "
            f"while checking field {field!r}"
        )
    try:
        state = _meta.read(id6, project_context=ctx)
    except ValueError as exc:
        raise AssertionError(
            f"{record_path}: failed reading metadata log for {id6!r} "
            f"(field {field!r}): {exc}"
        ) from exc
    if mirror["id"] != state.id6:
        raise AssertionError(
            f"{record_path}: mirror/log id mismatch for field {field!r}: "
            f"mirror={mirror['id']!r}, log={state.id6!r}"
        )
    if resolved_type not in ("walkthrough", "roadmap") and (
        state.status is not None or mirror.get("status") is not None
    ):
        if mirror.get("status") != state.status:
            raise AssertionError(
                f"{record_path}: mirror/log status mismatch for field {field!r}: "
                f"mirror={mirror.get('status')!r}, log={state.status!r}"
            )
    return state


def assert_field(
    path: Path | str,
    field: str,
    value: Any,
    *,
    record_type: str | None = None,
) -> None:
    """Assert that the record at ``path`` has ``field`` equal to ``value`` in log format.

    For the 7 log-backed artifact types, reads ``artifact_meta.read(id6, project_context=...)``
    and strictly verifies the on-disk in-file mirror (YAML front matter or managed prompt
    comment) against the log. For ``review``, reads the Section 4.1a review mirror and
    (when present) the subject log's ``op: "review"`` events.
    """
    _require_legacy_format()
    record_path = Path(path)
    text = record_path.read_text(encoding="utf-8")
    resolved_type = _infer_record_type(record_path, text, record_type)

    if resolved_type == "review":
        observed = _read_review_observed(record_path, text, field)
        if not _values_match(observed, value):
            raise AssertionError(
                f"{record_path}: field {field!r} mismatch: "
                f"expected {value!r}, observed {observed!r}"
            )
        return

    state = _load_verified_log_state(record_path, text, resolved_type, field)
    observed = _read_state_field(state, field)
    if not _values_match(observed, value):
        raise AssertionError(
            f"{record_path}: field {field!r} mismatch: "
            f"expected {value!r}, observed {observed!r}"
        )


def assert_no_field(
    path: Path | str,
    field: str,
    *,
    record_type: str | None = None,
) -> None:
    """Assert that ``field`` is absent or unset on the record at ``path`` in log format."""
    _require_legacy_format()
    record_path = Path(path)
    text = record_path.read_text(encoding="utf-8")
    resolved_type = _infer_record_type(record_path, text, record_type)

    if resolved_type == "review":
        observed = _read_review_observed(record_path, text, field)
        if observed is not None and observed != "" and observed != []:
            raise AssertionError(
                f"{record_path}: field {field!r} expected absent, observed {observed!r}"
            )
        return

    state = _load_verified_log_state(record_path, text, resolved_type, field)
    observed = _read_state_field(state, field)
    if observed is not None and observed != "" and observed != []:
        raise AssertionError(
            f"{record_path}: field {field!r} expected absent, observed {observed!r}"
        )
