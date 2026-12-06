"""Opt-in preview-token migration of legacy Markdown open questions to ``aw.question/v2``.

Implements specification ``95cah-bic45`` R-07 ("Standardized structured open questions and
runner prompt format") and plan ``84qum-vin29``:

- Discovers records exclusively through ``agent_workflows.artifact_meta.query`` and reads
  existing ``v2`` open questions via ``agent_workflows.artifact_meta.open_question_rows``.
- Computes a deterministic SHA-256 ``--preview-token`` over planned items, artifact ``.md``
  bytes, and canonical sorted JSON of ``agent_workflows.artifact_meta.history`` (never opening
  ``.aw/records/meta/<id>.jsonl`` directly per spec ``45xew-rij49`` 4.3).
- Pre-validates every planned ``oq_open``, ``oq_resolve``, and ``oq_defer`` payload in memory
  before writing any event, failing closed with zero partial writes on any violation.
- Writes exclusively through ``agent_workflows.open_questions`` (``add_question``,
  ``resolve_question``, ``defer_question``) with ``migration_import=True``, leaving legacy
  Markdown bodies untouched and skipping terminal artifacts unless ``--include-terminal`` is
  supplied.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import hmac
import json
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple, Union

from agent_workflows import (
    agent_schema,
    artifact_core,
    artifact_meta,
    ipd_schema,
    meta_cli,
    open_questions,
    question_schema,
    term as term_mod,
)

__all__ = [
    "RECORD_TYPES",
    "TRUNCATION_SUFFIX",
    "LEGACY_EVIDENCE_NONE_REASON",
    "LEGACY_RECOMMENDATION_ABSENCE_REASON",
    "LEGACY_NO_RESOLUTION_TEXT",
    "LEGACY_NO_DEFER_TRIGGER_TEXT",
    "TERMINAL_MIGRATION_OVERRIDE",
    "MIGRATION_ACTOR",
    "PlannedQuestionMigration",
    "ScanResult",
    "QuestionMigrationReport",
    "legacy_to_v2",
    "scan",
    "compute_preview_token",
    "preview",
    "apply",
    "run",
]

RECORD_TYPES: Tuple[str, ...] = ("ipd", "spec", "backlog", "research")
TRUNCATION_SUFFIX = " ... [truncated; full text in Markdown body]"
LEGACY_EVIDENCE_NONE_REASON = (
    "Migrated from legacy Markdown Open questions section; "
    "no structured evidence list was recorded."
)
LEGACY_RECOMMENDATION_ABSENCE_REASON = (
    "Migrated from legacy Markdown Open questions section; "
    "no structured recommendation was recorded."
)
LEGACY_NO_RESOLUTION_TEXT = (
    "Migrated from legacy Markdown Open questions section; "
    "no resolution text was recorded."
)
LEGACY_NO_DEFER_TRIGGER_TEXT = (
    "Migrated from legacy Markdown Open questions section; "
    "no deferral trigger was recorded."
)
TERMINAL_MIGRATION_OVERRIDE = "allow-terminal-oq-migration"
MIGRATION_ACTOR: Dict[str, str] = {"tool": "aw migrate questions"}
ZERO_BODY_EDIT_NOTICE = "Legacy Markdown bodies are not edited or deleted."


@dataclass(frozen=True)
class PlannedQuestionMigration:
    """One legacy Markdown open question scheduled for migration into ``meta/<id>.jsonl``."""

    artifact_id: str
    artifact_type: str
    artifact_status: str
    set_id: str
    is_terminal: bool
    md_rel_path: str
    meta_log_rel_path: str
    meta_log_abs_path: Path
    md_sha256: str
    qid: str
    legacy_status: str
    question_v2: Dict[str, Any]
    answer: Optional[str] = None
    reason: Optional[str] = None
    defer_trigger: Optional[str] = None
    kept_open: bool = False
    warnings: Tuple[str, ...] = ()


@dataclass(frozen=True)
class ScanResult:
    """Deterministic scan of legacy Markdown open questions across tracked records."""

    include_terminal: bool
    planned: Tuple[PlannedQuestionMigration, ...]
    counts_by_type: Dict[str, int]
    discovered_by_type: Dict[str, int]
    counts_by_scope: Dict[str, int]
    counts_by_status: Dict[str, int]
    discovered_by_status: Dict[str, int]
    terminal_skipped_count: int
    already_v2_count: int
    kept_open_count: int
    skipped: Tuple[str, ...]
    warnings: Tuple[str, ...]


@dataclass(frozen=True)
class QuestionMigrationReport:
    """Structured result of ``aw migrate questions`` (preview or apply)."""

    action: str
    ok: bool
    exit_code: int
    status: str
    applied: bool
    changed: bool
    idempotent_noop: bool
    include_terminal: bool
    preview_token: Optional[str]
    stale_token: bool
    planned_count: int
    planned_artifacts: int
    counts_by_type: Dict[str, int]
    discovered_by_type: Dict[str, int]
    counts_by_scope: Dict[str, int]
    counts_by_status: Dict[str, int]
    discovered_by_status: Dict[str, int]
    terminal_skipped_count: int
    already_v2_count: int
    kept_open_count: int
    ops_counts: Dict[str, int]
    changed_meta_logs: Tuple[str, ...]
    changed_meta_log_paths: Tuple[Path, ...]
    skipped: Tuple[str, ...]
    warnings: Tuple[str, ...]
    errors: Tuple[str, ...]
    summary: str
    next_command: str

    def to_data_dict(self) -> Dict[str, Any]:
        """Return a JSON-serializable dictionary with repo-relative paths only."""
        return {
            "action": self.action,
            "ok": self.ok,
            "applied": self.applied,
            "changed": self.changed,
            "idempotent_noop": self.idempotent_noop,
            "include_terminal": self.include_terminal,
            "preview_token": self.preview_token,
            "stale_token": self.stale_token,
            "planned_count": self.planned_count,
            "planned_artifacts": self.planned_artifacts,
            "counts_by_type": dict(self.counts_by_type),
            "discovered_by_type": dict(self.discovered_by_type),
            "counts_by_scope": dict(self.counts_by_scope),
            "counts_by_status": dict(self.counts_by_status),
            "discovered_by_status": dict(self.discovered_by_status),
            "terminal_skipped_count": self.terminal_skipped_count,
            "already_v2_count": self.already_v2_count,
            "kept_open_count": self.kept_open_count,
            "ops_counts": dict(self.ops_counts),
            "changed_meta_logs": list(self.changed_meta_logs),
            "skipped": list(self.skipped),
            "warnings": list(self.warnings),
            "errors": list(self.errors),
            "zero_body_edit_notice": ZERO_BODY_EDIT_NOTICE,
        }


def _resolve_context(repo: Union[str, Path], project_context: Any) -> Any:
    if project_context is not None:
        return project_context
    return meta_cli.meta_context(Path(repo))


def _sanitize_text(text: str) -> str:
    """Strip ANSI escape sequences and disallowed control characters from text."""
    return question_schema.strip_disallowed_control_chars(
        term_mod.strip_ansi(str(text))
    ).strip()


def _sanitize_warning(text: str, repo_path: Path) -> str:
    """Strip ANSI/control chars and redact absolute repo/home paths in warning text."""
    cleaned = _sanitize_text(text)
    root_res = str(repo_path.resolve())
    root_posix = root_res.replace("\\", "/")
    for prefix in (root_res, root_posix):
        if prefix and prefix in cleaned:
            cleaned = cleaned.replace(prefix + "/", "").replace(prefix + "\\", "")
            cleaned = cleaned.replace(prefix, ".")
    return str(agent_schema.redact_home_paths(cleaned))


def _bound_text(
    text: str,
    *,
    field: str,
    max_length: int,
    warnings: Optional[List[str]] = None,
    context_label: str = "",
) -> str:
    """Sanitize and deterministically truncate ``text`` to fit within ``max_length``."""
    cleaned = _sanitize_text(text)
    if len(cleaned) <= max_length:
        return cleaned
    keep = max_length - len(TRUNCATION_SUFFIX)
    if keep <= 0:
        truncated = cleaned[:max_length].rstrip()
    else:
        head = cleaned[:keep].rstrip()
        truncated = f"{head}{TRUNCATION_SUFFIX}"
    if warnings is not None:
        prefix = f"{context_label}: " if context_label else ""
        warnings.append(
            f"{prefix}{field} exceeded {max_length} characters ({len(cleaned)}) and was "
            "truncated; full text remains in Markdown body."
        )
    return truncated


def _coerce_blocking(raw_blocking: Any) -> bool:
    """Coerce legacy blocking flag fail-closed (missing or unparseable maps to True)."""
    if isinstance(raw_blocking, bool):
        return raw_blocking
    if isinstance(raw_blocking, str):
        return raw_blocking.strip().lower() != "no"
    return True


def legacy_to_v2(
    entry: Mapping[str, Any],
    *,
    artifact_id: str,
    set_id: str = "",
    warnings: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Map one parsed legacy open-question entry to a valid ``aw.question/v2`` payload.

    Follows specification ``95cah-bic45`` R-07 deterministically without fabricating evidence,
    options, or recommendations. Strips ANSI escapes and disallowed control characters,
    truncates over-limit text fields with ``TRUNCATION_SUFFIX`` (recording a warning when
    ``warnings`` is supplied), and preserves optional governance fields when present.
    """
    qid = _sanitize_text(str(entry.get("qid") or ""))
    ctx_label = f"{artifact_id} {qid}".strip()

    heading = _sanitize_text(str(entry.get("heading") or ""))
    body_prose = _sanitize_text(str(entry.get("body_prose") or ""))
    if heading and body_prose:
        raw_subject = f"{heading}\n\n{body_prose}"
    elif heading:
        raw_subject = heading
    elif body_prose:
        raw_subject = body_prose
    else:
        raw_subject = f"{qid or 'OQ'}: (no legacy heading or body prose recorded)"

    subject_and_purpose = _bound_text(
        raw_subject,
        field="subject_and_purpose",
        max_length=question_schema.MAX_SUBJECT_AND_PURPOSE_LENGTH,
        warnings=warnings,
        context_label=ctx_label,
    )

    clean_set_id = _sanitize_text(set_id or "")
    blocking = _coerce_blocking(entry.get("blocking"))

    payload: Dict[str, Any] = {
        "schema": question_schema.QUESTION_SCHEMA_V2,
        "qid": qid,
        "artifact_id": str(artifact_id),
        "set_id": clean_set_id,
        "question_kind": "free_text",
        "subject_and_purpose": subject_and_purpose,
        "evidence": [],
        "evidence_none_reason": LEGACY_EVIDENCE_NONE_REASON,
        "options": [],
        "recommendation": None,
        "recommendation_strength": question_schema.RECOMMENDATION_STRENGTH_NONE,
        "recommendation_absence_reason": LEGACY_RECOMMENDATION_ABSENCE_REASON,
        "uncertainty": None,
        "blocking": blocking,
        "allow_free_text": True,
    }

    raw_owner = entry.get("owner")
    if isinstance(raw_owner, str) and raw_owner.strip():
        clean_owner = _bound_text(
            raw_owner,
            field="owner",
            max_length=question_schema.MAX_OWNER_LENGTH,
            warnings=warnings,
            context_label=ctx_label,
        )
        if clean_owner:
            payload["owner"] = clean_owner

    raw_fids = entry.get("finding_ids")
    if isinstance(raw_fids, Sequence) and not isinstance(raw_fids, (str, bytes)):
        clean_fids: List[str] = []
        seen_fids: set[str] = set()
        for item in raw_fids:
            cleaned_fid = _sanitize_text(str(item))
            if cleaned_fid and cleaned_fid not in seen_fids:
                seen_fids.add(cleaned_fid)
                clean_fids.append(cleaned_fid)
        if clean_fids:
            payload["finding_ids"] = clean_fids

    raw_carrier = entry.get("carrier")
    valid_carriers: List[str] = []
    bad_carriers: List[str] = []
    if isinstance(raw_carrier, str):
        good_c, bad_c = ipd_schema.parse_carrier_ids(raw_carrier)
        valid_carriers.extend(good_c)
        bad_carriers.extend(bad_c)
    elif isinstance(raw_carrier, Sequence) and not isinstance(
        raw_carrier, (str, bytes)
    ):
        for raw_cid in raw_carrier:
            tok = _sanitize_text(str(raw_cid))
            if not tok:
                continue
            if artifact_core.is_valid_artifact_id(tok):
                if tok not in valid_carriers:
                    valid_carriers.append(tok)
            else:
                bad_carriers.append(tok)
    if bad_carriers and warnings is not None:
        warnings.append(
            f"{ctx_label}: ignored malformed Carrier token(s): {', '.join(bad_carriers)}"
        )
    if valid_carriers:
        payload["carrier"] = valid_carriers

    raw_carrier_ev = entry.get("carrier_evidence")
    if isinstance(raw_carrier_ev, str) and raw_carrier_ev.strip():
        unquoted_ev = raw_carrier_ev.strip().strip("`").strip()
        if unquoted_ev:
            ev_violations: List[str] = []
            cleaned_ev = question_schema._validate_carrier_evidence(
                unquoted_ev, ev_violations
            )
            if cleaned_ev is not None and not ev_violations:
                payload["carrier_evidence"] = cleaned_ev
            elif warnings is not None:
                warnings.append(
                    f"{ctx_label}: omitted invalid Carrier-Evidence "
                    f"({'; '.join(ev_violations) or 'invalid path'})"
                )

    raw_carrier_decl = entry.get("carrier_declined")
    if isinstance(raw_carrier_decl, str) and raw_carrier_decl.strip():
        clean_decl = _bound_text(
            raw_carrier_decl,
            field="carrier_declined",
            max_length=question_schema.MAX_CARRIER_DECLINED_LENGTH,
            warnings=warnings,
            context_label=ctx_label,
        )
        if clean_decl:
            payload["carrier_declined"] = clean_decl

    return payload


def _prepare_resolution_fields(
    legacy_status: str,
    blocking: bool,
    raw_rationale: str,
    *,
    context_label: str,
    warnings: List[str],
) -> Tuple[Optional[str], Optional[str], Optional[str], bool]:
    """Return ``(answer, reason, defer_trigger, kept_open)`` for a planned item."""
    if legacy_status == "resolved":
        cleaned = _sanitize_text(raw_rationale)
        if not cleaned or cleaned == question_schema.NO_REASON_GIVEN:
            text = LEGACY_NO_RESOLUTION_TEXT
        else:
            text = _bound_text(
                cleaned,
                field="resolution",
                max_length=question_schema.MAX_ANSWER_LENGTH,
                warnings=warnings,
                context_label=context_label,
            )
            if not text or text == question_schema.NO_REASON_GIVEN:
                text = LEGACY_NO_RESOLUTION_TEXT
        return text, text, None, False

    if legacy_status == "deferred":
        if blocking:
            warnings.append(
                f"{context_label}: blocking deferred question cannot be deferred under "
                "aw.question/v2; will migrate as open (oq_open only)."
            )
            return None, None, None, True
        cleaned = _sanitize_text(raw_rationale)
        if not cleaned:
            trigger = LEGACY_NO_DEFER_TRIGGER_TEXT
        else:
            trigger = _bound_text(
                cleaned,
                field="defer_trigger",
                max_length=question_schema.MAX_DEFER_TRIGGER_LENGTH,
                warnings=warnings,
                context_label=context_label,
            )
            if not trigger:
                trigger = LEGACY_NO_DEFER_TRIGGER_TEXT
        return None, None, trigger, False

    return None, None, None, False


def scan(
    repo: Union[str, Path],
    *,
    include_terminal: bool = False,
    project_context: Any = None,
) -> ScanResult:
    """Scan tracked records for legacy Markdown open questions not yet migrated to ``v2``."""
    repo_path = Path(repo)
    ctx = _resolve_context(repo_path, project_context)
    records_root = Path(ctx.logical_roots["records"])

    qres = artifact_meta.query(types=RECORD_TYPES, project_context=ctx)
    v2_rows = artifact_meta.open_question_rows(fmt="v2", project_context=ctx)
    existing_v2 = {(str(r["artifact_id"]), str(r["qid"])) for r in v2_rows}

    counts_by_type: Dict[str, int] = {t: 0 for t in RECORD_TYPES}
    discovered_by_type: Dict[str, int] = {t: 0 for t in RECORD_TYPES}
    counts_by_scope: Dict[str, int] = {"active": 0, "terminal": 0}
    counts_by_status: Dict[str, int] = {"open": 0, "resolved": 0, "deferred": 0}
    discovered_by_status: Dict[str, int] = {"open": 0, "resolved": 0, "deferred": 0}
    terminal_skipped_count = 0
    already_v2_count = 0
    kept_open_count = 0
    skipped: List[str] = []
    warnings: List[str] = []
    planned: List[PlannedQuestionMigration] = []

    for inc in sorted(qres.incomplete):
        clean_inc = _sanitize_warning(str(inc), repo_path)
        skipped.append(f"invalid record: {clean_inc}")
        warnings.append(f"skipped invalid record: {clean_inc}")

    ordered_states = sorted(qres, key=lambda s: (str(s.id6), str(s.path or "")))

    for state in ordered_states:
        art_id = str(state.id6)
        art_type = str(state.type)
        art_status = str(state.status or "")
        set_id = str(state.set_id or "")

        if not state.path:
            msg = f"{art_id}: missing artifact Markdown path in metadata state"
            skipped.append(msg)
            warnings.append(f"skipped {msg}")
            continue

        md_abs = records_root / state.path
        if not md_abs.is_file():
            rel_missing = agent_schema.normalize_repo_path(md_abs, repo_path)
            msg = f"{art_id}: missing Markdown body at {rel_missing}"
            skipped.append(msg)
            warnings.append(f"skipped {msg}")
            continue

        try:
            md_bytes = md_abs.read_bytes()
        except OSError as exc:
            rel_unreadable = agent_schema.normalize_repo_path(md_abs, repo_path)
            msg = f"{art_id}: unable to read {rel_unreadable} ({type(exc).__name__})"
            skipped.append(msg)
            warnings.append(f"skipped {msg}")
            continue

        md_text = md_bytes.decode("utf-8", errors="replace")
        legacy_entries = open_questions.parse_legacy_open_questions_full(md_text)
        if not legacy_entries:
            continue

        md_sha256 = hashlib.sha256(md_bytes).hexdigest()
        md_rel = agent_schema.normalize_repo_path(md_abs, repo_path)
        meta_log_abs = records_root / "meta" / f"{art_id}.jsonl"
        meta_log_rel = agent_schema.normalize_repo_path(meta_log_abs, repo_path)
        is_terminal = art_status in artifact_meta.terminal_statuses_for(art_type)
        scope_bucket = "terminal" if is_terminal else "active"

        for entry in legacy_entries:
            qid = str(entry["qid"])
            if (art_id, qid) in existing_v2:
                already_v2_count += 1
                continue

            legacy_status = str(entry.get("status") or "open")
            if legacy_status not in discovered_by_status:
                legacy_status = "open"

            if art_type in discovered_by_type:
                discovered_by_type[art_type] += 1
            counts_by_scope[scope_bucket] += 1
            discovered_by_status[legacy_status] += 1

            if is_terminal and not include_terminal:
                terminal_skipped_count += 1
                continue

            ctx_label = f"{art_id} {qid}"
            item_warnings: List[str] = [
                _sanitize_warning(f"{ctx_label}: {w}", repo_path)
                for w in (entry.get("warnings") or ())
            ]
            v2_payload = legacy_to_v2(
                entry,
                artifact_id=art_id,
                set_id=set_id,
                warnings=item_warnings,
            )
            answer, reason, defer_trigger, kept_open = _prepare_resolution_fields(
                legacy_status,
                bool(v2_payload["blocking"]),
                str(entry.get("rationale") or ""),
                context_label=ctx_label,
                warnings=item_warnings,
            )
            sanitized_item_warnings = tuple(
                _sanitize_warning(w, repo_path) for w in item_warnings
            )
            warnings.extend(sanitized_item_warnings)

            if art_type in counts_by_type:
                counts_by_type[art_type] += 1
            counts_by_status[legacy_status] += 1
            if kept_open:
                kept_open_count += 1

            planned.append(
                PlannedQuestionMigration(
                    artifact_id=art_id,
                    artifact_type=art_type,
                    artifact_status=art_status,
                    set_id=set_id,
                    is_terminal=is_terminal,
                    md_rel_path=md_rel,
                    meta_log_rel_path=meta_log_rel,
                    meta_log_abs_path=meta_log_abs,
                    md_sha256=md_sha256,
                    qid=qid,
                    legacy_status=legacy_status,
                    question_v2=v2_payload,
                    answer=answer,
                    reason=reason,
                    defer_trigger=defer_trigger,
                    kept_open=kept_open,
                    warnings=sanitized_item_warnings,
                )
            )

    return ScanResult(
        include_terminal=bool(include_terminal),
        planned=tuple(planned),
        counts_by_type=counts_by_type,
        discovered_by_type=discovered_by_type,
        counts_by_scope=counts_by_scope,
        counts_by_status=counts_by_status,
        discovered_by_status=discovered_by_status,
        terminal_skipped_count=terminal_skipped_count,
        already_v2_count=already_v2_count,
        kept_open_count=kept_open_count,
        skipped=tuple(skipped),
        warnings=tuple(warnings),
    )


def _history_sha256(artifact_id: str, project_context: Any) -> str:
    """Hash canonical sorted JSON of ``artifact_meta.history`` without opening log files."""
    events = artifact_meta.history(artifact_id, project_context=project_context)
    encoded = json.dumps(
        events,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def compute_preview_token(
    planned_or_scan: Union[ScanResult, Sequence[PlannedQuestionMigration]],
    *,
    include_terminal: Optional[bool] = None,
    history_hashes: Optional[Mapping[str, str]] = None,
    project_context: Any = None,
) -> str:
    """Compute a deterministic SHA-256 preview token bound to Markdown bytes and log history."""
    if isinstance(planned_or_scan, ScanResult):
        planned_items: Sequence[PlannedQuestionMigration] = planned_or_scan.planned
        eff_include_terminal = (
            planned_or_scan.include_terminal
            if include_terminal is None
            else bool(include_terminal)
        )
    else:
        planned_items = planned_or_scan
        eff_include_terminal = bool(include_terminal)

    hist_map: Dict[str, str] = (
        dict(history_hashes) if history_hashes is not None else {}
    )
    for item in planned_items:
        if item.artifact_id not in hist_map:
            hist_map[item.artifact_id] = _history_sha256(
                item.artifact_id, project_context
            )

    items_payload = [
        {
            "artifact_id": item.artifact_id,
            "qid": item.qid,
            "artifact_status": item.artifact_status,
            "md_sha256": item.md_sha256,
            "history_sha256": hist_map[item.artifact_id],
        }
        for item in sorted(planned_items, key=lambda x: (x.artifact_id, x.qid))
    ]
    token_payload = {
        "v": 1,
        "include_terminal": eff_include_terminal,
        "items": items_payload,
    }
    encoded = json.dumps(
        token_payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _format_apply_command(token: str, *, include_terminal: bool) -> str:
    flag = " --include-terminal" if include_terminal else ""
    return f"aw migrate questions --apply{flag} --preview-token {token}"


def _format_counts_summary(scan_res: ScanResult) -> str:
    type_parts = ", ".join(f"{t}={scan_res.counts_by_type[t]}" for t in RECORD_TYPES)
    status_parts = ", ".join(
        f"{st}={scan_res.counts_by_status[st]}"
        for st in ("open", "resolved", "deferred")
    )
    scope_parts = (
        f"active={scan_res.counts_by_scope['active']}, "
        f"terminal={scan_res.counts_by_scope['terminal']}"
    )
    return f"discovered ({scope_parts}); planned ({type_parts}; {status_parts})"


def preview(
    repo: Union[str, Path],
    *,
    include_terminal: bool = False,
    project_context: Any = None,
) -> QuestionMigrationReport:
    """Run a strictly read-only scan and return counts, warnings, and a preview token."""
    repo_path = Path(repo)
    ctx = _resolve_context(repo_path, project_context)
    scan_res = scan(repo_path, include_terminal=include_terminal, project_context=ctx)
    token = compute_preview_token(
        scan_res, include_terminal=include_terminal, project_context=ctx
    )

    planned_count = len(scan_res.planned)
    planned_artifacts = len({item.artifact_id for item in scan_res.planned})
    idempotent_noop = planned_count == 0
    counts_text = _format_counts_summary(scan_res)

    if idempotent_noop:
        status = "ok"
        if not include_terminal and scan_res.terminal_skipped_count > 0:
            summary = (
                f"No active legacy open questions to migrate "
                f"({scan_res.terminal_skipped_count} terminal entry/entries skipped without "
                f"--include-terminal; {scan_res.already_v2_count} already in v2). "
                f"{ZERO_BODY_EDIT_NOTICE}"
            )
            next_cmd = "aw migrate questions --include-terminal"
        else:
            summary = (
                f"No legacy open questions to migrate "
                f"({scan_res.already_v2_count} already in v2). {ZERO_BODY_EDIT_NOTICE}"
            )
            next_cmd = "aw oq check"
    else:
        status = "preview"
        summary = (
            f"Preview: {planned_count} legacy open question(s) across "
            f"{planned_artifacts} artifact(s) ready to migrate; {counts_text}. "
            f"{ZERO_BODY_EDIT_NOTICE}"
        )
        next_cmd = _format_apply_command(token, include_terminal=include_terminal)

    return QuestionMigrationReport(
        action="preview",
        ok=True,
        exit_code=0,
        status=status,
        applied=False,
        changed=False,
        idempotent_noop=idempotent_noop,
        include_terminal=bool(include_terminal),
        preview_token=token,
        stale_token=False,
        planned_count=planned_count,
        planned_artifacts=planned_artifacts,
        counts_by_type=dict(scan_res.counts_by_type),
        discovered_by_type=dict(scan_res.discovered_by_type),
        counts_by_scope=dict(scan_res.counts_by_scope),
        counts_by_status=dict(scan_res.counts_by_status),
        discovered_by_status=dict(scan_res.discovered_by_status),
        terminal_skipped_count=scan_res.terminal_skipped_count,
        already_v2_count=scan_res.already_v2_count,
        kept_open_count=scan_res.kept_open_count,
        ops_counts={"oq_open": 0, "oq_resolve": 0, "oq_defer": 0, "kept_open": 0},
        changed_meta_logs=(),
        changed_meta_log_paths=(),
        skipped=scan_res.skipped,
        warnings=scan_res.warnings,
        errors=(),
        summary=summary,
        next_command=next_cmd,
    )


def _prevalidate_planned_items(
    planned_items: Sequence[PlannedQuestionMigration],
) -> List[str]:
    """Validate every planned ``oq_open``, ``oq_resolve``, and ``oq_defer`` payload in memory."""
    errors: List[str] = []
    probe_ts = datetime.now(timezone.utc).isoformat()
    for item in planned_items:
        label = f"{item.artifact_id} {item.qid}"
        q_verdict = question_schema.validate_question_v2(
            item.question_v2, scope="artifact"
        )
        if not q_verdict.ok or q_verdict.clean is None:
            errors.append(f"{label} (oq_open): {'; '.join(q_verdict.violations)}")
        if item.legacy_status == "resolved":
            res_payload = {
                "status": "resolved",
                "answer": item.answer,
                "reason": item.reason,
                "resolved_by": "evidence",
                "resolution_source": "migration",
                "resolved_at": probe_ts,
            }
            r_verdict = question_schema.validate_resolution_v2(res_payload)
            if not r_verdict.ok or r_verdict.clean is None:
                errors.append(
                    f"{label} (oq_resolve): {'; '.join(r_verdict.violations)}"
                )
        elif item.legacy_status == "deferred" and not item.kept_open:
            defer_payload = {
                "status": "deferred",
                "defer_trigger": item.defer_trigger,
                "resolution_source": "migration",
            }
            d_verdict = question_schema.validate_resolution_v2(defer_payload)
            if not d_verdict.ok or d_verdict.clean is None:
                errors.append(f"{label} (oq_defer): {'; '.join(d_verdict.violations)}")
    return errors


def apply(
    repo: Union[str, Path],
    *,
    preview_token: Optional[str],
    include_terminal: bool = False,
    project_context: Any = None,
) -> QuestionMigrationReport:
    """Apply legacy open-question migration when ``preview_token`` matches current state."""
    repo_path = Path(repo)
    ctx = _resolve_context(repo_path, project_context)
    scan_res = scan(repo_path, include_terminal=include_terminal, project_context=ctx)
    current_token = compute_preview_token(
        scan_res, include_terminal=include_terminal, project_context=ctx
    )
    planned_count = len(scan_res.planned)
    planned_artifacts = len({item.artifact_id for item in scan_res.planned})
    fresh_next_cmd = _format_apply_command(
        current_token, include_terminal=include_terminal
    )

    cleaned_token = (preview_token or "").strip()
    if not cleaned_token or not hmac.compare_digest(cleaned_token, current_token):
        is_stale = bool(cleaned_token)
        reason_text = (
            "The supplied --preview-token does not match the current repository state."
            if is_stale
            else "--apply requires --preview-token <token> from a current preview run."
        )
        return QuestionMigrationReport(
            action="apply",
            ok=False,
            exit_code=2,
            status="cannot-run",
            applied=False,
            changed=False,
            idempotent_noop=False,
            include_terminal=bool(include_terminal),
            preview_token=current_token,
            stale_token=is_stale,
            planned_count=planned_count,
            planned_artifacts=planned_artifacts,
            counts_by_type=dict(scan_res.counts_by_type),
            discovered_by_type=dict(scan_res.discovered_by_type),
            counts_by_scope=dict(scan_res.counts_by_scope),
            counts_by_status=dict(scan_res.counts_by_status),
            discovered_by_status=dict(scan_res.discovered_by_status),
            terminal_skipped_count=scan_res.terminal_skipped_count,
            already_v2_count=scan_res.already_v2_count,
            kept_open_count=scan_res.kept_open_count,
            ops_counts={"oq_open": 0, "oq_resolve": 0, "oq_defer": 0, "kept_open": 0},
            changed_meta_logs=(),
            changed_meta_log_paths=(),
            skipped=scan_res.skipped,
            warnings=scan_res.warnings,
            errors=(reason_text,),
            summary=f"{reason_text} Fresh preview token: {current_token}.",
            next_command=fresh_next_cmd,
        )

    if planned_count == 0:
        return QuestionMigrationReport(
            action="apply",
            ok=True,
            exit_code=0,
            status="ok",
            applied=False,
            changed=False,
            idempotent_noop=True,
            include_terminal=bool(include_terminal),
            preview_token=current_token,
            stale_token=False,
            planned_count=0,
            planned_artifacts=0,
            counts_by_type=dict(scan_res.counts_by_type),
            discovered_by_type=dict(scan_res.discovered_by_type),
            counts_by_scope=dict(scan_res.counts_by_scope),
            counts_by_status=dict(scan_res.counts_by_status),
            discovered_by_status=dict(scan_res.discovered_by_status),
            terminal_skipped_count=scan_res.terminal_skipped_count,
            already_v2_count=scan_res.already_v2_count,
            kept_open_count=0,
            ops_counts={"oq_open": 0, "oq_resolve": 0, "oq_defer": 0, "kept_open": 0},
            changed_meta_logs=(),
            changed_meta_log_paths=(),
            skipped=scan_res.skipped,
            warnings=scan_res.warnings,
            errors=(),
            summary=(
                f"No legacy open questions to migrate "
                f"({scan_res.already_v2_count} already in v2); wrote nothing."
            ),
            next_command="aw oq check",
        )

    validation_errors = _prevalidate_planned_items(scan_res.planned)
    if validation_errors:
        sanitized_errors = tuple(
            _sanitize_warning(err, repo_path) for err in validation_errors
        )
        return QuestionMigrationReport(
            action="apply",
            ok=False,
            exit_code=1,
            status="fail",
            applied=False,
            changed=False,
            idempotent_noop=False,
            include_terminal=bool(include_terminal),
            preview_token=current_token,
            stale_token=False,
            planned_count=planned_count,
            planned_artifacts=planned_artifacts,
            counts_by_type=dict(scan_res.counts_by_type),
            discovered_by_type=dict(scan_res.discovered_by_type),
            counts_by_scope=dict(scan_res.counts_by_scope),
            counts_by_status=dict(scan_res.counts_by_status),
            discovered_by_status=dict(scan_res.discovered_by_status),
            terminal_skipped_count=scan_res.terminal_skipped_count,
            already_v2_count=scan_res.already_v2_count,
            kept_open_count=scan_res.kept_open_count,
            ops_counts={"oq_open": 0, "oq_resolve": 0, "oq_defer": 0, "kept_open": 0},
            changed_meta_logs=(),
            changed_meta_log_paths=(),
            skipped=scan_res.skipped,
            warnings=scan_res.warnings,
            errors=sanitized_errors,
            summary=(
                f"Pre-validation failed for {len(sanitized_errors)} planned payload(s); "
                "refused with zero writes."
            ),
            next_command="aw migrate questions",
        )

    ops_counts: Dict[str, int] = {
        "oq_open": 0,
        "oq_resolve": 0,
        "oq_defer": 0,
        "kept_open": 0,
    }
    changed_rel_map: Dict[str, Path] = {}

    for item in scan_res.planned:
        overrides: Optional[List[str]] = (
            [TERMINAL_MIGRATION_OVERRIDE]
            if (item.is_terminal and include_terminal)
            else None
        )
        open_questions.add_question(
            repo_path,
            item.artifact_id,
            item.question_v2,
            actor=MIGRATION_ACTOR,
            overrides=overrides,
            migration_import=True,
            project_context=ctx,
        )
        ops_counts["oq_open"] += 1
        changed_rel_map[item.meta_log_rel_path] = item.meta_log_abs_path

        if item.legacy_status == "resolved":
            open_questions.resolve_question(
                repo_path,
                item.artifact_id,
                item.qid,
                answer=item.answer or LEGACY_NO_RESOLUTION_TEXT,
                reason=item.reason or LEGACY_NO_RESOLUTION_TEXT,
                resolved_by="evidence",
                resolution_source="migration",
                actor=MIGRATION_ACTOR,
                overrides=overrides,
                migration_import=True,
                project_context=ctx,
            )
            ops_counts["oq_resolve"] += 1
        elif item.legacy_status == "deferred":
            if item.kept_open:
                ops_counts["kept_open"] += 1
            else:
                carrier_val = item.question_v2.get("carrier") or None
                carrier_ev_val = item.question_v2.get("carrier_evidence") or None
                carrier_decl_val = item.question_v2.get("carrier_declined") or None
                open_questions.defer_question(
                    repo_path,
                    item.artifact_id,
                    item.qid,
                    trigger=item.defer_trigger or LEGACY_NO_DEFER_TRIGGER_TEXT,
                    carrier=carrier_val,
                    carrier_evidence=carrier_ev_val,
                    carrier_declined=carrier_decl_val,
                    resolution_source="migration",
                    actor=MIGRATION_ACTOR,
                    overrides=overrides,
                    migration_import=True,
                    project_context=ctx,
                )
                ops_counts["oq_defer"] += 1

    changed_rels = tuple(sorted(changed_rel_map.keys()))
    changed_abs = tuple(changed_rel_map[rel] for rel in changed_rels)
    summary = (
        f"Migrated {planned_count} legacy open question(s) across {len(changed_rels)} "
        f"metadata log(s) (oq_open={ops_counts['oq_open']}, "
        f"oq_resolve={ops_counts['oq_resolve']}, oq_defer={ops_counts['oq_defer']}, "
        f"kept_open={ops_counts['kept_open']}). {ZERO_BODY_EDIT_NOTICE}"
    )

    return QuestionMigrationReport(
        action="apply",
        ok=True,
        exit_code=0,
        status="ok",
        applied=True,
        changed=True,
        idempotent_noop=False,
        include_terminal=bool(include_terminal),
        preview_token=current_token,
        stale_token=False,
        planned_count=planned_count,
        planned_artifacts=planned_artifacts,
        counts_by_type=dict(scan_res.counts_by_type),
        discovered_by_type=dict(scan_res.discovered_by_type),
        counts_by_scope=dict(scan_res.counts_by_scope),
        counts_by_status=dict(scan_res.counts_by_status),
        discovered_by_status=dict(scan_res.discovered_by_status),
        terminal_skipped_count=scan_res.terminal_skipped_count,
        already_v2_count=scan_res.already_v2_count,
        kept_open_count=scan_res.kept_open_count,
        ops_counts=ops_counts,
        changed_meta_logs=changed_rels,
        changed_meta_log_paths=changed_abs,
        skipped=scan_res.skipped,
        warnings=scan_res.warnings,
        errors=(),
        summary=summary,
        next_command="aw oq check",
    )


def run(
    repo: Union[str, Path],
    *,
    apply_mode: bool = False,
    preview_token: Optional[str] = None,
    include_terminal: bool = False,
    project_context: Any = None,
) -> QuestionMigrationReport:
    """Dispatch preview (default) or explicit token-gated apply for ``aw migrate questions``."""
    if apply_mode:
        return apply(
            repo,
            preview_token=preview_token,
            include_terminal=include_terminal,
            project_context=project_context,
        )
    return preview(
        repo,
        include_terminal=include_terminal,
        project_context=project_context,
    )
