"""Attention-visible backlog tier (spec 20260813-85bef-zey38-01; IPD backlogtier-01/91kuv-jos62).

A lightweight, tracked `records`-class sub-tree of backlog items so COMMITTED work surfaces in
`aw attention` (which feeds `/whatnext`) while uncommitted "maybes" stay quiet. Closes the
false-comprehensiveness gap where committed work living only in free-prose `TODO.md` was invisible
to the attention view.

Layout (dual-path like plans: `.agents/backlog/` pre-migration, `.aw/records/backlog/` post):

    <backlog-root>/
      open/      committed, actionable now        (attention: ready)
      blocked/   committed but gated              (attention: blocked; requires a typed gate)
      parked/    uncommitted "maybes"             (attention: parked; hidden from the default board)
      done/      completed/closed                 (attention: done)

One item is one file with `- Field:` BULLET metadata (consistent with specs/plans, and so the
existing attention `Gate-Kind`/`Gate-Ref` grammar is reused verbatim), then a prose body.

The work-nature field is `- Work-Kind:` (wkindname Order 01 / 76ben-hen46). It was formerly spelled
`- Kind:`, which collided with four unrelated uses of that token (an IPD's structural kind, a research
document type, a comms message kind, and this module's own `- Gate-Kind:`). The legacy spelling is
still ACCEPTED on read via a deliberately retained dual-read window; only the canonical spelling is
ever WRITTEN. The field remains REQUIRED here (an absent value is `backlog.kind-invalid`), which is
deliberately asymmetric with plans and specs where it is optional: the Set unified the NAME, not the
requiredness.

    - Id: <id6>
    - Status: open | graduated | blocked | parked | done
    - Set: <terse-id>
    - Priority: high | medium | low
    - Work-Kind: bug | feature | chore | security | followup
    - Summary: <one line>
    - Gate-Kind: <artifact|decision|todo|issue|date|external>   # iff blocked
    - Gate-Ref: <ref>                                            # iff blocked

    ## Workflow history
    - YYYY-MM-DD <event> (<actor>): <one line>

    <free prose body>

Status is encoded BOTH by directory and by the `- Status:` bullet, and the two MUST agree.
`aw backlog new|set|check`: `new` creates a conformant item; `set` transitions status (moving the
file between the disposition dirs) and appends history; `check` validates the tree fail-closed with
the shared `Drift`/`--agent`/exit convention. Stdlib only; reuses `artifact_core` + `attention_contract`.

Both CLASSIFICATION fields (`- Priority:` and `- Work-Kind:`) are settable on an EXISTING item via
`aw backlog set --priority` / `--work-kind` (bklgkind 90var-rek28), on both spellings of that verb, and the
write PERSISTS ON A NO-OP TRANSITION so a pure reclassification needs no status change. NEITHER FLAG
ACCEPTS THE `-` CLEARING SENTINEL, and the omission is deliberate rather than an oversight (OQ-02,
ruled 2026-09-10): both fields are REQUIRED here, so clearing one would leave an item `validate_item`
reports as `backlog.priority-invalid`/`backlog.kind-invalid` and `aw check backlog` exits nonzero on.
A required field may be RETARGETED, never emptied. The sibling `aw ipd set`/`aw specs set` flags do
still accept `-` because the field is optional on those record types today; that spelling is a known
loose end for `planprio` child `17mox-xoc89`, which owns making both fields required on plans too, and is
not a precedent to copy back here.
"""

from __future__ import annotations

import datetime
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from agent_workflows import artifact_core as core
from agent_workflows import attention_contract as A
from agent_workflows import config as _config
from agent_workflows import record_placement as _rp
from agent_workflows._cli_vocab import (
    BACKLOG_KINDS as KINDS,
    BACKLOG_PRIORITIES as PRIORITIES,
    BACKLOG_STATUS_DIRS as STATUS_DIRS,
    BACKLOG_STATUSES as STATUSES,
)

BACKLOG_ROOTS = (".agents/backlog", ".aw/records/backlog")
# bklgrad Order 01 (34fux-siv85) E-01: `graduated` sits between `open` and `done` and means the item's
# DESIGN work was handed off to artifacts (a plan/spec carrying `From-Backlog`) while its code is NOT
# yet written. Without it the lifecycle is effectively binary and an item whose spec + plans exist
# still reads `open` (indistinguishable from untouched work), with `done` the only alternative - a
# false claim of implementation that also drops any release gate. `graduated` is deliberately NOT a
# release-gate satisfier: `aw attention` maps it to `active` (not `done`), so a graduated blocker stays
# in the outstanding release-blocker set, and closing to `done` still requires the HANDOFF / SATISFIED
# / DE-GATED legitimacy fixes in `check_engine.evaluate_blocking_close`.

# gatekinds 43sig-guc84: the work-kinds whose items AUTOMATICALLY carry a release gate are configured
# per repository via `release_gate_work_kinds` in `.aw/config/project.json` (reading
# `config.release_gate_work_kinds`). `GATE_DEFAULT_KINDS` is retained as a deprecated alias of
# `config.RELEASE_GATE_WORK_KINDS_DEFAULT` (`bug` alone) so external callers do not break.
# The default remains `bug` alone: `security` is deliberately excluded by default because the maintainer
# measured agent security classifications in THIS repository to be overstated, so a default that the
# reference repo must immediately override is a bad default.
GATE_DEFAULT_KINDS = _config.RELEASE_GATE_WORK_KINDS_DEFAULT

# The statuses a NEW item may be born with that must NOT receive the defaulted gate. `done` because a
# gated closed item with no handoff/evidence/de-gate is a SHIPPED exit-blocking error
# (`check.blocking-item-closed-without-gate`), so defaulting there would manufacture the very
# violation this Set exists to eliminate; `parked` because a parked maybe is not live work (the
# attention view hides it), so gating a release on one asserts an obligation nobody has taken on.
_GATE_DEFAULT_SKIP_STATUSES = frozenset(("done", "parked"))

_TEMPLATE_OWNED_KEYS = frozenset(
    (
        "Id",
        "Status",
        "Set",
        "Priority",
        "Work-Kind",
        "Kind",
        "Summary",
        "Gate-Kind",
        "Gate-Ref",
    )
)


class CandidateDuplicate:
    """A candidate duplicate backlog item identified by the near-duplicate guard."""

    __slots__ = ("id", "status", "summary", "path", "shared_tokens", "reason")

    def __init__(
        self,
        *,
        id: str,
        status: str,
        summary: str,
        path: Optional[str] = None,
        shared_tokens: Optional[set] = None,
        reason: Optional[str] = None,
    ) -> None:
        self.id = id
        self.status = status
        self.summary = summary
        self.path = path
        self.shared_tokens = shared_tokens or set()
        self.reason = reason or ""


#: Near-duplicate advisory detection limits and coverage (IPD 41gih-mug81 / OQ-01 / E-02).
#: Follows aw graduation's advisory-not-refusal precedent (graduate 99sur-pad41) of stating its own
#: detection limits in output so silence is never misread as proof of uniqueness.
BACKLOG_DUPLICATE_GUARD_LIMITS: Tuple[Tuple[str, str, str], ...] = (
    (
        "exact identifier and token overlap",
        "DETECTABLE",
        "items sharing distinctive identifiers (e.g. test node ids, function names, environment variables) or distinctive summary tokens are reported",
    ),
    (
        "paraphrased defect descriptions",
        "PARTLY DETECTABLE",
        "defects described with entirely different vocabulary and no shared distinctive identifiers cannot be matched mechanically",
    ),
    (
        "distinct issues referencing the same test or symbol",
        "NOT DETECTABLE",
        "items citing the same test or symbol may be distinct concerns (e.g. different assertions or triage lists); human review is required",
    ),
)

BACKLOG_DUPLICATE_GUARD_COVERAGE: str = (
    "Searched: BACKLOG ITEMS across all statuses (open, graduated, blocked, parked, done), "
    "matched by distinctive token overlap and co-occurrence. Items outside the backlog tree or "
    "using disjoint vocabulary are not indexed."
)

_DISTINCTIVE_TOKEN_RE = re.compile(
    r"\b(?:"
    r"test_[a-zA-Z0-9_]+"
    r"|Test[A-Za-z0-9]+"
    r"|[A-Z][A-Z0-9_]{2,}[A-Z0-9]"
    r"|[a-zA-Z0-9_]+\.py"
    r"|[a-z0-9]+(?:_[a-z0-9]+){2,}"
    r")\b"
)

_DISTINCTIVE_TOKEN_EXCLUSIONS = frozenset(
    {
        "OPEN",
        "DONE",
        "TODO",
        "GATE",
        "HTTP",
        "JSON",
        "HTML",
        "YAML",
        "JSONL",
        "HEAD",
        "SPEC",
        "TRUE",
        "FALSE",
        "WORK_KIND",
        "GATE_KIND",
        "GATE_REF",
        "BLOCKS_RELEASE",
        "SET",
        "STATUS",
        "PRIORITY",
        "SUMMARY",
        "ID",
    }
)


def extract_distinctive_tokens(text: str) -> set:
    """Extract distinctive identifiers (test functions, test classes, env vars, python files, multi-part symbols)."""
    found = set()
    for m in _DISTINCTIVE_TOKEN_RE.finditer(text):
        tok = m.group(0)
        if tok.isupper() and "_" not in tok:
            continue
        if tok in _DISTINCTIVE_TOKEN_EXCLUSIONS:
            continue
        found.add(tok)
    return found


def find_duplicate_candidates_in_items(
    items_data: List[Tuple[Path, BacklogItem, str]],
    summary: str,
    body: str = "",
) -> List[CandidateDuplicate]:
    """Scan existing backlog items for potential near-duplicates using distinctive token overlap.

    Advisory-only: never refuses, reports candidates across every status dir (open, graduated,
    blocked, parked, done).
    """
    in_sum_tokens = extract_distinctive_tokens(summary or "")
    in_all_tokens = extract_distinctive_tokens(f"{summary or ''} {body or ''}")
    if not in_all_tokens:
        return []

    candidates: List[CandidateDuplicate] = []
    for f, item, text in items_data:
        if not item.id:
            continue
        item_summary = item.summary or ""
        # 1. Shared distinctive token in summary (strongest signal)
        shared_sum = {tok for tok in in_sum_tokens if tok in item_summary}
        if shared_sum:
            candidates.append(
                CandidateDuplicate(
                    id=item.id,
                    status=item.status or "open",
                    summary=item_summary,
                    path=str(f),
                    shared_tokens=shared_sum,
                    reason="summary token overlap",
                )
            )
            continue
        # 2. Co-occurrence of >= 2 distinctive tokens in full text (summary + body)
        search_text = f"{item_summary}\n{text}"
        shared_all = {tok for tok in in_all_tokens if tok in search_text}
        if len(shared_all) >= 2:
            candidates.append(
                CandidateDuplicate(
                    id=item.id,
                    status=item.status or "open",
                    summary=item_summary,
                    path=str(f),
                    shared_tokens=shared_all,
                    reason="co-occurring tokens",
                )
            )
    return candidates


def find_duplicate_candidates(
    repo_root: Path,
    summary: str,
    body: str = "",
) -> List[CandidateDuplicate]:
    """Scan the repo's backlog items for potential duplicates of a proposed filing."""
    from agent_workflows import artifact_meta as _meta

    root = Path(repo_root)
    items_data: List[Tuple[Path, BacklogItem, str]] = []
    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        for f in _iter_items(root):
            try:
                text = f.read_text(encoding="utf-8")
            except OSError:
                continue
            items_data.append((f, _read_backlog_item(f, text, repo_root=root), text))
    return find_duplicate_candidates_in_items(items_data, summary=summary, body=body)


class BacklogItem:
    """Parsed backlog item fields (from the leading `- Field:` bullet block)."""

    __slots__ = (
        "blocks_release",
        "close_evidence",
        "gate_kind",
        "gate_ref",
        "id",
        "kind",
        "priority",
        "release_exempt_kind",
        "release_exempt_ref",
        "set",
        "status",
        "summary",
    )

    def __init__(self) -> None:
        self.id: Optional[str] = None
        self.status: Optional[str] = None
        self.set: Optional[str] = None
        self.priority: Optional[str] = None
        self.kind: Optional[str] = None
        self.summary: Optional[str] = None
        self.gate_kind: Optional[str] = None
        self.gate_ref: Optional[str] = None
        self.blocks_release: Optional[str] = None
        self.release_exempt_kind: Optional[str] = None
        self.release_exempt_ref: Optional[str] = None
        self.close_evidence: Optional[str] = None


def _single_token(value: object) -> Optional[str]:
    if value is None:
        return None
    s = str(value).strip()
    return s if (s and len(s.split()) == 1) else None


def _nonempty(value: object) -> Optional[str]:
    if value is None:
        return None
    s = str(value).strip()
    return s or None


def item_from_state(state: Any) -> BacklogItem:
    """Build a :class:`BacklogItem` from an ``artifact_meta.State``.

    Reads ``id``, ``status``, and ``set`` from ``state.id6``, ``state.status``, and
    ``state.set_id`` with fallback to ``state.fields``, and reads ``summary`` from
    ``state.fields.get("summary")`` with fallback to ``state.short_description`` and
    ``state.fields.get("short_description")`` so log-format items without legacy
    ``summary`` populate all fields cleanly.
    """
    fields = getattr(state, "fields", None) or {}
    item = BacklogItem()
    item.id = _single_token(getattr(state, "id6", None) or fields.get("id"))
    item.status = _single_token(getattr(state, "status", None) or fields.get("status"))
    item.set = _single_token(getattr(state, "set_id", None) or fields.get("set"))
    item.priority = _single_token(fields.get("priority"))
    item.kind = _single_token(fields.get("work_kind"))
    item.summary = (
        _nonempty(fields.get("summary"))
        or _nonempty(getattr(state, "short_description", None))
        or _nonempty(fields.get("short_description"))
    )
    item.gate_kind = _single_token(fields.get("gate_kind"))
    item.gate_ref = _nonempty(fields.get("gate_ref"))
    item.blocks_release = _single_token(fields.get("blocks_release"))
    item.release_exempt_kind = _single_token(fields.get("release_exempt_kind"))
    item.release_exempt_ref = _nonempty(fields.get("release_exempt_ref"))
    item.close_evidence = _nonempty(fields.get("close_evidence"))
    return item


def _resolve_item_roots(
    path: Path, *, repo_root: Optional[Path] = None
) -> Tuple[Optional[Path], Optional[Path]]:
    """Return ``(records_root, owner_repo_root)`` for a backlog item path.

    Resolves ``records_root`` from ``path`` itself whenever ``path`` sits under
    ``<records_root>/backlog/<status>/<file>`` (covering ``.aw/records/``, ``.agents/``,
    companion, and home backends under spec 45xew-rij49 AC-18), falling back to
    ``_resolve_backlog_root(repo_root).parent`` when ``repo_root`` is supplied and
    resolving the owning repository via ``project_context.record_owner_root`` when
    ``repo_root`` is omitted.
    """
    from agent_workflows import project_context as _proj_ctx

    p = Path(path)
    if not p.is_absolute() and repo_root is not None:
        p = Path(repo_root) / p

    records_root: Optional[Path] = None
    if p.parent.name in STATUSES and p.parent.parent.name == "backlog":
        records_root = p.parent.parent.parent
    elif repo_root is not None:
        records_root = _resolve_backlog_root(Path(repo_root)).parent

    owner: Optional[Path] = Path(repo_root).resolve() if repo_root is not None else None
    if owner is None:
        owner = _proj_ctx.record_owner_root(p)
    if owner is None and records_root is not None:
        rr = records_root.resolve()
        if rr.name == "records" and rr.parent.name == ".aw":
            owner = rr.parent.parent
        elif rr.name == ".agents":
            owner = rr.parent
        else:
            owner = rr
    if records_root is None and owner is not None:
        records_root = _resolve_backlog_root(owner).parent

    return records_root, owner


def _records_context(records_root: Path, owner: Optional[Path]) -> Any:
    """Build a LegacyContext pointing ``records`` at ``records_root``."""
    from agent_workflows import artifact_meta as _meta

    rr = records_root.resolve()
    repo = owner.resolve() if owner is not None else rr
    base_ctx = _meta.legacy_context(repo)
    return type(
        "LegacyContext",
        (),
        {
            "logical_roots": {
                "records": str(rr),
                "state": base_ctx.logical_roots["state"],
            },
            "repo_root": repo,
        },
    )()


def companion_log_path(
    path: Path, text: str, *, repo_root: Optional[Path] = None
) -> Optional[Path]:
    """Return the companion ``<records_root>/meta/<id6>.jsonl`` path for ``path``, or ``None``.

    Extracts ``id6`` via ``artifact_meta.read_mirror_id6(text)`` without raising on legacy or
    in-memory inputs. Does not require the log file to exist on disk so callers (such as the
    freeze-time refusal cache) can distinguish absent vs present companion logs.
    """
    from agent_workflows import artifact_meta as _meta

    id6 = _meta.read_mirror_id6(text)
    if not id6 or not core.is_valid_artifact_id(id6):
        return None
    records_root, _owner = _resolve_item_roots(path, repo_root=repo_root)
    if records_root is None:
        return None
    return records_root / "meta" / f"{id6}.jsonl"


def read_item_state(
    path: Path,
    text: str,
    *,
    repo_root: Optional[Path] = None,
) -> Tuple[Any, Optional[bool], Optional[str]]:
    """Load a backlog item's ``(state, has_history, log_error)`` log-first with legacy fallback.

    When ``text`` declares a valid mirror id6 and ``<records_root>/meta/<id6>.jsonl`` exists,
    reads ``artifact_meta.read`` and ``artifact_meta.history`` inside
    ``artifact_meta.ephemeral_if_uninitialized()``. ``MetadataSchemaError`` propagates
    untouched (spec 45xew-rij49 AC-11). A corrupt or invalid companion log returns
    ``(None, False, <error detail>)`` so validators fail closed cleanly.

    When no companion log exists on disk, falls back to
    ``artifact_meta.read_text(text, record_type="backlog")`` with ``has_history=None`` and
    ``log_error=None``.
    """
    from agent_workflows import artifact_meta as _meta

    id6 = _meta.read_mirror_id6(text)
    if id6 and core.is_valid_artifact_id(id6):
        records_root, owner = _resolve_item_roots(path, repo_root=repo_root)
        if records_root is not None:
            log_path = records_root / "meta" / f"{id6}.jsonl"
            if log_path.is_file():
                ctx = _records_context(records_root, owner)
                try:
                    with _meta.ephemeral_if_uninitialized():
                        st = _meta.read(id6, project_context=ctx)
                        events = _meta.history(id6, project_context=ctx)
                    return st, bool(events), None
                except ValueError as exc:
                    return None, False, str(exc)
    return _meta.read_text(text, record_type="backlog"), None, None


def _read_backlog_item(
    path: Path, text: str, *, repo_root: Optional[Path] = None
) -> BacklogItem:
    """Read a :class:`BacklogItem` from companion log state when available, else from ``text``."""
    st, log_has_history, log_error = read_item_state(path, text, repo_root=repo_root)
    if log_error is None and log_has_history is not None and st is not None:
        return item_from_state(st)
    return item_from_text(text)


def item_from_text(text: str) -> BacklogItem:
    """A :class:`BacklogItem` whose metadata fields are read through ``artifact_meta.read_text``.

    Single-token fields (``Id``, ``Status``, ``Set``, ``Priority``, ``Work-Kind``, ``Gate-Kind``,
    ``Blocks-Release``, ``Release-Exempt-Kind``) are ``None`` unless the value is one token, as the
    retired ``\\S+`` patterns of ``parse_item`` required; the descriptive fields keep their whole value.
    """
    from agent_workflows import artifact_meta as _meta

    fields = _meta.read_text(text, record_type="backlog").fields or {}
    item = BacklogItem()
    item.id = _single_token(fields.get("id"))
    item.status = _single_token(fields.get("status"))
    item.set = _single_token(fields.get("set"))
    item.priority = _single_token(fields.get("priority"))
    item.kind = _single_token(fields.get("work_kind"))
    item.summary = _nonempty(fields.get("summary"))
    item.gate_kind = _single_token(fields.get("gate_kind"))
    item.gate_ref = _nonempty(fields.get("gate_ref"))
    item.blocks_release = _single_token(fields.get("blocks_release"))
    item.release_exempt_kind = _single_token(fields.get("release_exempt_kind"))
    item.release_exempt_ref = _nonempty(fields.get("release_exempt_ref"))
    item.close_evidence = _nonempty(fields.get("close_evidence"))
    return item


def _dir_status(path: Path) -> Optional[str]:
    """The disposition-directory status for an item path (its parent dir name), or None."""

    parent = path.parent.name
    return parent if parent in STATUSES else None


def drift_location(path: Path) -> str:
    """The REPO-RELATIVE POSIX location to put in a Drift record for ``path``.

    Delegates to ``specs.drift_location`` so truncation at records segments
    (both canonical ``.aw/records/`` and legacy ``.agents/``) and fallback
    behavior remain defined in one place.
    """
    from agent_workflows import specs

    return specs.drift_location(path)


def prose_dash_advisories(path: Path, text: str) -> List[core.Drift]:
    """Emit one backlog.prose-dash info advisory per em or en dash in authored prose (spec 26suj-qic41 R-07)."""
    from agent_workflows import prose_dash

    dashes = prose_dash.find_prose_dashes(text)
    loc = drift_location(path)
    out: List[core.Drift] = []
    for line, col, ch in dashes:
        ch_name = "em dash (U+2014)" if ch == "\u2014" else "en dash (U+2013)"
        out.append(
            core.Drift(
                loc,
                "backlog.prose-dash",
                f"line {line}, col {col}: prose contains {ch_name} (spec 26suj-qic41 R-07)",
                severity="info",
            )
        )
    return out


def _validate_backlog_fields(
    rel: str,
    path: Path,
    item: BacklogItem,
    gate_summary: Optional[str],
) -> List[core.Drift]:
    """Validate all backlog field invariants shared by log-backed and legacy items."""
    drift: List[core.Drift] = []

    if not item.id or not core.is_valid_artifact_id(item.id):
        drift.append(
            core.Drift(
                rel, "backlog.id-invalid", f"missing/invalid artifact id: {item.id!r}"
            )
        )
    if item.status not in STATUSES:
        drift.append(
            core.Drift(
                rel,
                "backlog.status-invalid",
                f"status not in {sorted(STATUSES)}: {item.status!r}",
            )
        )
    else:
        d = _dir_status(path)
        if d is not None and d != item.status:
            drift.append(
                core.Drift(
                    rel,
                    "backlog.status-dir-mismatch",
                    f"status {item.status!r} != directory {d!r}",
                )
            )
    if item.priority not in PRIORITIES:
        drift.append(
            core.Drift(
                rel,
                "backlog.priority-invalid",
                f"priority not in {sorted(PRIORITIES)}: {item.priority!r}",
            )
        )
    if item.kind not in KINDS:
        drift.append(
            core.Drift(
                rel,
                "backlog.kind-invalid",
                f"kind not in {sorted(KINDS)}: {item.kind!r}",
            )
        )
    if not item.set:
        drift.append(core.Drift(rel, "backlog.set-missing", "missing - Set: bullet"))
    if not item.summary or not item.summary.strip():
        drift.append(
            core.Drift(rel, "backlog.summary-missing", "missing/empty - Summary:")
        )
    elif not A.is_safe_descriptive(item.summary):
        drift.append(
            core.Drift(
                rel,
                "backlog.summary-unsafe",
                "summary not a single bounded control-char-free line",
            )
        )

    # Gate present-and-valid IFF blocked; absent otherwise.
    has_gate_fields = item.gate_kind is not None or item.gate_ref is not None
    has_gate = has_gate_fields or gate_summary is not None
    if item.status == "blocked":
        if not item.gate_kind or not item.gate_ref:
            drift.append(
                core.Drift(
                    rel,
                    "backlog.gate-missing",
                    "blocked item requires - Gate-Kind: and - Gate-Ref:",
                )
            )
        else:
            if item.gate_kind not in A.GATE_KINDS:
                drift.append(
                    core.Drift(
                        rel,
                        "backlog.gate-kind-invalid",
                        f"Gate-Kind not in {sorted(A.GATE_KINDS)}: {item.gate_kind!r}",
                    )
                )
            elif not A.validate_gate_ref(item.gate_kind, item.gate_ref):
                drift.append(
                    core.Drift(
                        rel,
                        "backlog.gate-ref-invalid",
                        f"Gate-Ref invalid for kind {item.gate_kind!r}: {item.gate_ref!r}",
                    )
                )
    elif has_gate:
        if has_gate_fields:
            drift.append(
                core.Drift(
                    rel,
                    "backlog.gate-unexpected",
                    "gate fields present on a non-blocked item",
                )
            )
        if gate_summary is not None:
            drift.append(
                core.Drift(
                    rel,
                    "backlog.gate-summary-unexpected",
                    "Gate-Summary present on a non-blocked item",
                )
            )

    if gate_summary is not None and not A.is_safe_descriptive(gate_summary):
        drift.append(
            core.Drift(
                rel,
                "backlog.gate-descriptive-unsafe",
                "Gate-Summary not a single bounded control-char-free line",
            )
        )

    # Release exemption validation (IPD 76war-xos50 E-02).
    has_exempt_kind = item.release_exempt_kind is not None
    has_exempt_ref = item.release_exempt_ref is not None
    if has_exempt_kind != has_exempt_ref:
        drift.append(
            core.Drift(
                rel,
                "backlog.release-exempt-incomplete",
                "release exemption requires both - Release-Exempt-Kind: and - Release-Exempt-Ref:",
            )
        )
    elif has_exempt_kind and has_exempt_ref:
        if item.release_exempt_kind not in A.GATE_KINDS:
            drift.append(
                core.Drift(
                    rel,
                    "backlog.release-exempt-kind-invalid",
                    f"Release-Exempt-Kind not in {sorted(A.GATE_KINDS)}: {item.release_exempt_kind!r}",
                )
            )
        elif not A.validate_gate_ref(item.release_exempt_kind, item.release_exempt_ref):
            drift.append(
                core.Drift(
                    rel,
                    "backlog.release-exempt-ref-invalid",
                    f"Release-Exempt-Ref invalid for kind {item.release_exempt_kind!r}: {item.release_exempt_ref!r}",
                )
            )
        elif item.blocks_release and item.blocks_release != "-":
            drift.append(
                core.Drift(
                    rel,
                    "backlog.release-exempt-contradicts-gate",
                    f"item carries both a valid release exemption and - Blocks-Release: {item.blocks_release}",
                )
            )

    # gateatrest 18goy-qaq98 E-02: validate close_evidence shape fail-closed.
    if item.close_evidence is not None and not A.is_safe_descriptive(
        item.close_evidence
    ):
        drift.append(
            core.Drift(
                rel,
                "backlog.close-evidence-unsafe",
                "close evidence not a single bounded control-char-free line",
            )
        )

    return drift


def _duplicate_leading_bullet_drift(rel: str, text: str) -> List[core.Drift]:
    """Emit ``backlog.metadata-bullet-repeated`` when leading metadata bullets repeat a key."""
    from agent_workflows import artifact_meta as _meta

    drift: List[core.Drift] = []
    key_counts: Dict[str, int] = {}
    for k, _ in _meta.list_metadata_bullets(text, leading_block_only=True):
        canon_k = "Work-Kind" if k == "Kind" else k
        key_counts[canon_k] = key_counts.get(canon_k, 0) + 1
    for k, count in key_counts.items():
        if count > 1:
            drift.append(
                core.Drift(
                    rel,
                    "backlog.metadata-bullet-repeated",
                    f"metadata bullet - {k}: appears {count} times",
                )
            )
    return drift


def validate_item_state(
    path: Path,
    state: Any,
    *,
    has_history: bool,
    text: Optional[str] = None,
) -> List[core.Drift]:
    """Validate one log-backed backlog item from ``artifact_meta.State`` and ``has_history``.

    Mirrors ``specs.validate_spec_state``. When ``text`` is provided and starts with a YAML
    mirror (``---``), validates the mirror through ``artifact_meta.parse_artifact_mirror`` and
    verifies agreement with ``state.id6`` and ``state.status``.
    """
    from agent_workflows import artifact_meta as _meta

    rel = drift_location(path)
    drift: List[core.Drift] = []
    item = item_from_state(state)
    fields = getattr(state, "fields", None) or {}
    gate_summary = _nonempty(fields.get("gate_summary"))

    if text is not None:
        drift.extend(_duplicate_leading_bullet_drift(rel, text))
        stripped = text.lstrip("\ufeff")
        if stripped.startswith("---"):
            try:
                mirror = _meta.parse_artifact_mirror(stripped)
            except ValueError as exc:
                drift.append(
                    core.Drift(
                        rel,
                        "backlog.id-invalid",
                        f"malformed YAML mirror: {exc}",
                    )
                )
            else:
                mirror_id = mirror.get("id")
                if item.id and mirror_id != item.id:
                    drift.append(
                        core.Drift(
                            rel,
                            "backlog.id-invalid",
                            f"YAML mirror id {mirror_id!r} != metadata log id {item.id!r}",
                        )
                    )
                mirror_status = mirror.get("status")
                if item.status and mirror_status != item.status:
                    drift.append(
                        core.Drift(
                            rel,
                            "backlog.status-invalid",
                            f"YAML mirror status {mirror_status!r} != metadata log status {item.status!r}",
                        )
                    )

    drift.extend(_validate_backlog_fields(rel, path, item, gate_summary))

    if not has_history:
        drift.append(
            core.Drift(
                rel,
                "backlog.history-empty",
                "no conformant workflow history record in metadata log",
            )
        )

    return drift


def validate_item(
    path: Path,
    text: str,
    *,
    state: Any = None,
    has_history: Optional[bool] = None,
    repo_root: Optional[Path] = None,
) -> List[core.Drift]:
    """Validate one backlog item fail-closed. Returns Drift records (empty == conformant)."""
    from agent_workflows import artifact_meta as _meta

    rel = drift_location(path)

    if state is not None:
        eff_has_history = (
            bool(has_history)
            if has_history is not None
            else bool(
                getattr(state, "last_seq", 0) > 0
                or getattr(state, "last_history_day", None)
            )
        )
        return validate_item_state(path, state, has_history=eff_has_history, text=text)

    resolved_state, log_has_history, log_error = read_item_state(
        path, text, repo_root=repo_root
    )
    if log_error is not None:
        return [
            core.Drift(
                rel,
                "backlog.id-invalid",
                f"corrupt/invalid metadata log: {log_error}",
            )
        ]
    if log_has_history is not None:
        eff_has_history = (
            bool(has_history) if has_history is not None else bool(log_has_history)
        )
        return validate_item_state(
            path, resolved_state, has_history=eff_has_history, text=text
        )

    # Legacy bullet-format validation when no companion meta/<id6>.jsonl exists.
    drift: List[core.Drift] = []
    item = item_from_text(text)
    gate_summary = _nonempty(
        (getattr(resolved_state, "fields", None) or {}).get("gate_summary")
    )
    drift.extend(_duplicate_leading_bullet_drift(rel, text))
    drift.extend(_validate_backlog_fields(rel, path, item, gate_summary))

    _, hist_block, has_heading = _meta.split_history_section(text)
    if not hist_block.records:
        if not has_heading:
            detail = (
                "no ## Workflow history heading; restore the records from git history "
                "(an indented line is not a record)"
            )
        else:
            detail = (
                "heading present but no column-zero '- YYYY-MM-DD ...' record in the block; "
                "restore the records from git history (an indented line is not a record)"
            )
        drift.append(core.Drift(rel, "backlog.history-empty", detail))

    return drift


def _iter_items(repo_root: Path) -> List[Path]:
    """Every backlog item file under either layout's status dirs (README excluded), sorted."""
    from agent_workflows.project_context import project_records_dir

    files: List[Path] = []
    roots = [
        project_records_dir(repo_root) / "backlog",
        repo_root / ".agents" / "backlog",
    ]
    for root in roots:
        for status in STATUS_DIRS:
            d = root / status
            if d.is_dir():
                for f in sorted(d.glob("*.md")):
                    if f.name != "README.md":
                        files.append(f)
    return sorted(set(files))


def existing_backlog_ids(repo_root: Path) -> set:
    """The set of `- Id:` id6 values across all backlog items (any status dir, either layout).

    Used by the `check.from-backlog-dangling` scan (bklggrad Order 70jiq-dep36) to confirm a plan's
    `From-Backlog` value resolves to a real backlog item."""
    from agent_workflows import artifact_meta as _meta

    ids: set = set()
    root = Path(repo_root)
    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        for f in _iter_items(root):
            try:
                text = f.read_text(encoding="utf-8")
            except OSError:
                continue
            item = _read_backlog_item(f, text, repo_root=root)
            if item.id:
                ids.add(item.id)
    return ids


# --------------------------------------------------------------------------------------
# CLI verbs: new | set | check
# --------------------------------------------------------------------------------------


def blocks_release_of_item(repo_root: Path, item_id6: Optional[str]) -> Optional[str]:
    """Return the `- Blocks-Release:` value of the backlog item with id6 `item_id6`, or None when the
    item does not exist or carries no gate.

    nobugship 46qeb-guw92 E-03: the lookup the graduation inheritance needs, so a setter can carry an
    item's gate onto the plan or spec that graduated from it. Kept HERE, beside `existing_backlog_ids`
    and `_iter_items`, because the backlog module already owns reading a backlog item's metadata; a
    setter reaching into the backlog tree with its own regex would be a second reader of the same
    field."""

    if not item_id6 or item_id6 == "-":
        return None
    from agent_workflows import artifact_meta as _meta

    root = Path(repo_root)
    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        for f in _iter_items(root):
            try:
                text = f.read_text(encoding="utf-8")
            except OSError:
                continue
            item = _read_backlog_item(f, text, repo_root=root)
            if item.id == item_id6:
                return item.blocks_release
    return None


def find_item(repo_root: Path, item_id6: Optional[str]) -> Optional[BacklogItem]:
    """Return the parsed backlog item whose `- Id:` is `item_id6`, or None when there is none.

    planprio 17mox-xoc89: `aw ipd scaffold --from-backlog` reads the item's Priority, Work-Kind and
    Blocks-Release through this, so the backlog module stays the one reader of a backlog item's
    metadata (the same reason `blocks_release_of_item` lives here)."""

    if not item_id6:
        return None
    from agent_workflows import artifact_meta as _meta

    root = Path(repo_root)
    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        for f in _iter_items(root):
            try:
                text = f.read_text(encoding="utf-8")
            except OSError:
                continue
            item = _read_backlog_item(f, text, repo_root=root)
            if item.id == item_id6:
                return item
    return None


def decide_gate_default(
    repo_root: Path,
    *,
    kind: Optional[str],
    status: Optional[str],
    explicit_blocks_release: Optional[str],
    existing_blocks_release: Optional[str] = None,
    is_exempt: bool = False,
) -> Tuple[Optional[str], Optional[str]]:
    """Decide whether an item should have `- Blocks-Release:` DEFAULTED, and say why either way.

    nobugship 46qeb-guw92 E-01/E-02 / relexempt 76war-xos50 E-04. Returns `(value_to_apply, notice)`: `value_to_apply` is the gate to
    write (today always `next`) or None to write nothing, and `notice` is the human/agent-facing
    explanation, or None when no defaulting decision arose at all (so a non-bug item stays silent).

    THIS IS THE SINGLE AUTHORITY FOR THE DECISION, deliberately, because it is consumed from THREE
    call sites that must not drift: `run_new` (creation), `run_set` (the `--status` spelling of
    `aw backlog set`), and `status_set.apply_status_change` (the positional spelling). A default wired
    into one spelling of the setter and not the other would fire inconsistently, which is worse than
    not shipping it because it teaches a false expectation.

    FIVE CONDITIONS SHAPE IT AND EACH WAS MEASURED, NOT ASSUMED:

    1. ONLY work kinds configured in `release_gate_work_kinds` (defaulting to `bug` alone via
       `config.RELEASE_GATE_WORK_KINDS_DEFAULT`) are defaulted. The rule is "we don't ship known
       bugs"; `security` is deliberately excluded from the default because the maintainer measured
       agent security classifications in THIS repository to be overstated (parent OQ-01).
    2. FALL BACK TO UNGATED WHEN `next` DOES NOT RESOLVE; DO NOT REFUSE. A fresh `aw install` creates
       NO `.aw/records/releases/` directory, so "no planned release" is the NORMAL state of an adopter
       repo. Refusing made `aw backlog new --work-kind bug` fail outright there and broke 10 existing
       tests whose fixtures create no release record. This follows the maintainer's 2026-09-10 ruling
       on `16yut-dam79` OQ-01: a bad/absent REPOSITORY state falls back and warns (blast radius is every
       caller), while a bad PER-INVOCATION value refuses (blast radius is the one caller who typed
       it). So the resolution check is a PREDICATE here, and the explicit-value refusal in `run_new`
       is untouched.
    3. SKIP `done` AND `parked`. `--status done --work-kind bug` is legal, and defaulting a gate onto
       it manufactures an item the SHIPPED exit-blocking checker rejects immediately
       (`check.blocking-item-closed-without-gate`, ERROR: a done item carrying a gate with no handoff,
       evidence, or de-gate; driven and reproduced). `parked` is skipped for the same reason the
       attention view hides a parked maybe: it is not live work, so gating a release on it asserts an
       obligation nobody has taken on.
    4. AN EXPLICIT VALUE ALWAYS WINS, INCLUDING `-`. A default is not a prohibition; an author may
       legitimately file an ungated bug, and an existing gate is never overwritten.
    5. A VALID RELEASE EXEMPTION SUPPRESSES THE DEFAULT (IPD 76war-xos50 E-04). When an item carries or is
       being given a valid typed release exemption, no gate is defaulted, avoiding contradictory gate
       generation.
    """

    if is_exempt:
        return None, None
    if explicit_blocks_release is not None:
        return None, None
    gating_kinds = _config.release_gate_work_kinds(repo_root)
    if (kind or "") not in gating_kinds:
        return None, None
    if existing_blocks_release:
        return None, None
    kind_label = f"{kind} item" if kind else "item"
    if (status or "") in _GATE_DEFAULT_SKIP_STATUSES:
        return None, (
            f"not defaulting - Blocks-Release: on this {kind_label} because its status is {status!r}: "
            "a gated done item is rejected by check.blocking-item-closed-without-gate, and a "
            "parked maybe is not live work"
        )

    from agent_workflows import releases as _releases

    if _releases.resolve_release(Path(repo_root), "next") is None:
        return None, (
            f"not defaulting - Blocks-Release: on this {kind_label} because 'next' does not resolve to a "
            "single planned release record; file it ungated and set the gate with "
            "`aw backlog set --blocks-release next` once a planned release exists"
        )
    return "next", (
        f"defaulted - Blocks-Release: next on this {kind_label} (no --blocks-release given): every live "
        f"{kind_label} gates the next release; pass '--blocks-release -' to file an ungated {kind_label}"
    )


def _resolve_backlog_root(repo_root: Path) -> Path:
    """Prefer an existing `.aw/records/backlog`, else the pre-migration `.agents/backlog` default."""
    from agent_workflows.project_context import (
        project_records_dir,
        has_stored_records_placement,
    )

    if has_stored_records_placement(repo_root):
        modern = project_records_dir(repo_root) / "backlog"
        legacy = repo_root / ".agents" / "backlog"
        if not modern.exists() and legacy.exists():
            return legacy
        return modern

    new = repo_root / ".aw" / "records" / "backlog"
    if new.exists():
        return new
    return repo_root / ".agents" / "backlog"


def _refuse_unsafe_descriptive(
    verb: str,
    flag: str,
    value: Optional[str],
    *,
    bound_length: bool = True,
) -> Optional[str]:
    """Judge one descriptive value against Section 8.8 output-safety.

    Delegates to attention_contract.refuse_unsafe_descriptive (IPD 16san-yuc91).
    Preserves module-private name for existing call sites and shipped tests.
    All backlog call sites pass nonempty verbs ('aw backlog new', 'aw backlog set',
    'aw backlog note'), so behavior is byte-identical to the prior local helper.
    """
    return A.refuse_unsafe_descriptive(verb, flag, value, bound_length=bound_length)


# --------------------------------------------------------------------------------------
# Release exemption validation (IPD 76war-xos50 E-04)
# --------------------------------------------------------------------------------------


def validate_release_exempt_flags(
    verb: str, kind: Optional[str], ref: Optional[str]
) -> Optional[str]:
    """Validate release exemption flags at the point of typing.

    Enforces that both flags are provided together, kind is in GATE_KINDS, and ref is valid
    for that kind under validate_gate_ref. '-' for kind clears both bullets.
    Returns an error message string if invalid, or None if valid.
    """
    if kind is None and ref is None:
        return None
    if kind == "-":
        if ref is not None and ref != "-":
            return (
                f"{verb}: cannot specify a ref when clearing release exemption with '-'"
            )
        return None
    if kind is None or ref is None or ref == "-":
        return f"{verb}: release exemption requires both --release-exempt-kind and --release-exempt-ref"
    if kind not in A.GATE_KINDS:
        return f"{verb}: --release-exempt-kind must be one of {sorted(A.GATE_KINDS)}"
    if not A.validate_gate_ref(kind, ref):
        return f"{verb}: --release-exempt-ref is invalid for kind {kind!r}: {ref!r}"
    return None


def run_new(args) -> int:
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import artifact_naming as _naming
    from agent_workflows import config as _config
    from agent_workflows.project_context import resolve_verb_repo_root
    from agent_workflows.renderers import emit_usage_refusal, get_renderer
    from agent_workflows.result_types import (
        Change,
        CommandResult,
        Evidence,
        select_output,
    )

    ctx = select_output(args)

    def _refuse(err_msg: str) -> int:
        msg = err_msg.strip()
        sys.stderr.write(f"{msg}\n")
        return emit_usage_refusal(
            "backlog new",
            msg.removeprefix("aw backlog new: "),
            "aw backlog new --help",
            ctx,
        )

    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    status = getattr(args, "status", None) or "open"
    if status not in STATUSES:
        return _refuse(f"aw backlog new: --status must be one of {sorted(STATUSES)}")

    # Validate ALL inputs (including raw unstripped --set) before scanning, locking, or allocating.
    raw_set = getattr(args, "set", None)
    _setid_err, _setid_warn = _config.validate_setid_for_authoring(
        repo_root, raw_set, verb="aw backlog new"
    )
    if _setid_err:
        return _refuse(_setid_err)
    explicit_set: Optional[str] = raw_set if raw_set else None

    item = BacklogItem()
    item.status = status
    # E-02 / OQ-01: `--work-kind` is the preferred CLI spelling and `--kind` is KEPT as an accepted
    # alias, so no existing script, habit, or agent instruction breaks. The preferred spelling wins
    # when both are supplied. Both parse into distinct dests so "was it passed?" stays answerable.
    #
    # planprio 17mox-xoc89 (maintainer ruling 2026-09-24): Priority and Work-Kind are DECIDED WHERE THE
    # WORK IS FIRST RECORDED, which for backlog-originated work is here. There is deliberately NO
    # default any more: the old silent `medium`/`chore` fallback wrote a value nobody chose, and a
    # plan graduating from the item then inherited that unchosen value as if it were a decision.
    item.priority = getattr(args, "priority", None)
    item.kind = getattr(args, "work_kind", None) or getattr(args, "kind", None)
    _missing = [
        flag
        for flag, value in (("--priority", item.priority), ("--work-kind", item.kind))
        if not value
    ]
    if _missing:
        return _refuse(
            f"aw backlog new: {' and '.join(_missing)} required: decide the item's priority "
            f"({' | '.join(sorted(PRIORITIES))}) and work kind ({' | '.join(sorted(KINDS))}) "
            "when you file it; a plan graduated from this item inherits both"
        )
    item.summary = (getattr(args, "summary", None) or "").strip()
    item.gate_kind = getattr(args, "gate_kind", None)
    item.gate_ref = getattr(args, "gate_ref", None)
    if item.priority not in PRIORITIES:
        return _refuse(
            f"aw backlog new: --priority must be one of {sorted(PRIORITIES)}"
        )
    if item.kind not in KINDS:
        return _refuse(f"aw backlog new: --work-kind must be one of {sorted(KINDS)}")
    if not (item.summary or "").strip():
        return _refuse("aw backlog new: --summary is required")

    raw_summary = getattr(args, "summary", None)
    _summary_val = (
        raw_summary
        if (raw_summary and ("\n" in raw_summary or "\r" in raw_summary))
        else item.summary
    )
    _summary_err = _refuse_unsafe_descriptive(
        "aw backlog new", "--summary", _summary_val
    )
    if _summary_err:
        return _refuse(_summary_err)

    raw_gate_ref = getattr(args, "gate_ref", None)
    if raw_gate_ref is not None:
        _gr_err = _refuse_unsafe_descriptive(
            "aw backlog new", "--gate-ref", raw_gate_ref, bound_length=True
        )
        if _gr_err:
            return _refuse(_gr_err)

    if status == "blocked" and (not item.gate_kind or not item.gate_ref):
        return _refuse(
            "aw backlog new: a blocked item requires --gate-kind and --gate-ref"
        )

    if status == "blocked":
        _gate_err = A.validate_gate_flags(
            "aw backlog new", item.gate_kind, item.gate_ref
        )
        if _gate_err:
            return _refuse(_gate_err)

    rel_exempt_kind = getattr(args, "release_exempt_kind", None)
    rel_exempt_ref = getattr(args, "release_exempt_ref", None)
    _exempt_err = validate_release_exempt_flags(
        "aw backlog new", rel_exempt_kind, rel_exempt_ref
    )
    if _exempt_err:
        return _refuse(_exempt_err)

    is_exempt = bool(rel_exempt_kind and rel_exempt_kind != "-")
    if rel_exempt_kind and rel_exempt_kind != "-":
        item.release_exempt_kind = rel_exempt_kind
    if rel_exempt_ref and rel_exempt_ref != "-":
        item.release_exempt_ref = rel_exempt_ref

    br = getattr(args, "blocks_release", None)
    if br is not None and br != "-":
        from agent_workflows import releases as _releases

        if _releases.resolve_release(repo_root, br) is None:
            return _refuse(
                f"aw backlog new: --blocks-release {br!r} does not resolve to a release record"
            )
        item.blocks_release = br

    # nobugship 46qeb-guw92 E-01: DEFAULT THE RELEASE GATE ON A BUG, through the ONE shared predicate so
    # creation and reclassification (E-02) cannot diverge. See `decide_gate_default` for the three
    # measured conditions (fall back rather than refuse, skip `done`/`parked`, keep the `-` escape).
    gate_default, gate_default_notice = decide_gate_default(
        repo_root,
        kind=item.kind,
        status=status,
        explicit_blocks_release=br,
        is_exempt=is_exempt,
    )
    if gate_default is not None:
        br = gate_default
        item.blocks_release = gate_default

    message = getattr(args, "message", None)
    if message is not None:
        _msg_err = _refuse_unsafe_descriptive(
            "aw backlog new", "--message", message, bound_length=False
        )
        if _msg_err:
            return _refuse(_msg_err)

    if _setid_warn:
        sys.stderr.write(f"note: {_setid_warn}\n")

    existing_ids: set = set()
    existing_items_data: List[Tuple[Path, BacklogItem, str]] = []
    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        for f in _iter_items(repo_root):
            try:
                text = f.read_text(encoding="utf-8")
            except OSError:
                continue
            parsed = _read_backlog_item(f, text, repo_root=repo_root)
            if parsed.id:
                existing_ids.add(parsed.id)
            existing_items_data.append((f, parsed, text))

    existing_ids_plus_explicit_set = set(existing_ids)
    if explicit_set:
        existing_ids_plus_explicit_set.add(explicit_set)

    today = datetime.date.today().strftime("%Y%m%d")
    slug = core.kebab_slug(
        getattr(args, "slug", None) or item.summary or "item", 50, "item"
    )
    backlog_root = _resolve_backlog_root(repo_root)
    records_root = backlog_root.parent
    subdir = _rp.target_subdir("backlog", status) or status
    body = getattr(args, "body", None) or ""
    pointer = core.writing_standard_pointer("backlog item")
    if pointer in body:
        create_body = body if body.startswith("\n") else f"\n{body}"
    elif body.strip():
        create_body = f"\n{pointer}\n\n{body.lstrip(chr(10))}"
    else:
        create_body = f"\n{pointer}\n"

    hist_message = ((message or "").strip() or item.summary).strip()
    apply = bool(getattr(args, "apply", False))
    create_ctx = _records_context(records_root, repo_root)

    def _create(allocated_id: str) -> Tuple[str, Path, str]:
        if explicit_set:
            set_id = explicit_set
        else:
            set_id = _naming.derive_mnemonic_set_id(
                slug or item.summary or "item",
                default="item",
                forbidden_ids=core.global_artifact_ids(repo_root)
                | existing_ids
                | {allocated_id},
            )
        filename = _naming.build_clustered_name(
            date=today,
            set_id=set_id,
            order=1,
            id6=allocated_id,
            slug=slug,
            artifact_type="backlog",
        )
        cand_dest = backlog_root / subdir / filename
        cand_rel_dest = f"{backlog_root.name}/{subdir}/{filename}"
        create_fields: Dict[str, object] = {
            "status": item.status,
            "set": set_id,
            "priority": item.priority,
            "work_kind": item.kind,
            "summary": item.summary,
            "short_description": item.summary,
        }
        if item.status == "blocked":
            create_fields["gate_kind"] = item.gate_kind
            create_fields["gate_ref"] = item.gate_ref
        if br is not None and br != "-":
            create_fields["blocks_release"] = br
        if (
            rel_exempt_kind
            and rel_exempt_kind != "-"
            and rel_exempt_ref
            and rel_exempt_ref != "-"
        ):
            create_fields["release_exempt_kind"] = rel_exempt_kind
            create_fields["release_exempt_ref"] = rel_exempt_ref
        preview = _meta.create(
            allocated_id,
            "backlog",
            create_fields,
            create_body,
            destination=cand_rel_dest,
            dry_run=not apply,
            project_context=create_ctx,
            actor={"tool": "aw backlog"},
            message=hist_message,
        )
        return set_id, cand_dest, str(preview["text"])

    try:
        allocated_id, created = core.allocate_and_create(
            repo_root,
            _create,
            existing=existing_ids_plus_explicit_set,
            dry_run=not apply,
        )
        if not apply:
            created = _create(allocated_id)
    except core.ArtifactIdAllocationError as exc:
        sys.stderr.write(f"aw backlog new: {exc}\n")
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="backlog new",
                status="cannot-run",
                exit_code=2,
                summary=str(exc),
            )
            return get_renderer(ctx).emit(res, ctx)
        return 2

    item.id = allocated_id
    item.set, dest, rendered = created

    # IPD 41gih-mug81 E-02 / OQ-01: near-duplicate advisory guard. Reuses the existing_items_data walk
    # performed above rather than doing a second corpus pass (which would be 91vav-nak67 double-read in
    # miniature). Advisory-only: never refuses.
    candidates = find_duplicate_candidates_in_items(
        existing_items_data,
        summary=item.summary,
        body=body,
    )

    # nobugship 46qeb-guw92 E-01 / OQ-01: ANNOUNCE THE DEFAULT ON BOTH OUTPUT SURFACES. A field the tool
    # wrote but the author did not type is exactly the hidden behavior that makes a later reader
    # distrust the record, and the maintainer's 2026-09-10 ruling on `16yut-dam79` OQ-01 requires a VISIBLE
    # notice naming the field, the value applied, and why. The human `sys.stdout.write` alone does not
    # satisfy that here: the `--agent`/`--json` branches below RETURN before it, and a runner is the
    # most likely caller of this verb.
    #
    # THE CARRIER IS `data` PLUS AN `Evidence` RECEIPT, NOT AN `info` DIAGNOSTIC, and the choice is
    # deliberate. `CommandResult.to_agent_record` derives `findings` from `len(self.diagnostics)` and
    # `has_findings` returns True for any diagnostic regardless of severity, so an `info` diagnostic
    # would emit `findings: 1` on a successful create and teach every consumer that a normal filing
    # had something wrong with it. `data` carries the machine-readable fact into the full `--json`
    # representation, and `Evidence` is what survives into the COMPACT `--agent` JSONL record (where
    # `data` is not emitted), so between them the fact reaches both structured surfaces without
    # inflating a findings count.
    def _gate_notice_fields() -> tuple:
        if gate_default_notice is None:
            return {}, []
        gate_data = {
            "blocks_release": item.blocks_release,
            "blocks_release_defaulted": item.blocks_release is not None,
            "blocks_release_default_notice": gate_default_notice,
        }
        return gate_data, [
            Evidence(
                key="blocks-release-default",
                value=item.blocks_release or "none",
                status="verified",
                detail=gate_default_notice,
            )
        ]

    gate_data, gate_evidence = _gate_notice_fields()

    def _duplicate_notice_fields() -> tuple:
        cand_list = [
            {
                "id": c.id,
                "status": c.status,
                "summary": c.summary,
                "path": c.path,
                "shared_tokens": sorted(c.shared_tokens),
                "reason": c.reason,
            }
            for c in candidates
        ]
        limits_data = [
            {"case": case, "verdict": verdict, "why": why}
            for case, verdict, why in BACKLOG_DUPLICATE_GUARD_LIMITS
        ]
        dup_data = {
            "duplicate_candidates": cand_list,
            "duplicate_candidate_count": len(candidates),
            "duplicate_guard_advisory": True,
            "duplicate_guard_limits": limits_data,
            "duplicate_guard_coverage": BACKLOG_DUPLICATE_GUARD_COVERAGE,
        }
        dup_evidence = [
            Evidence(
                key="duplicate-candidates",
                value=len(candidates),
                status="verified",
                detail=f"{len(candidates)} candidate duplicate(s) detected",
            ),
            Evidence(
                key="duplicate-guard-coverage",
                value=BACKLOG_DUPLICATE_GUARD_COVERAGE,
                status="verified",
            ),
        ] + [
            Evidence(
                key=f"limit:{case}",
                value=verdict,
                status="verified",
                detail=why,
            )
            for case, verdict, why in BACKLOG_DUPLICATE_GUARD_LIMITS
        ]
        return dup_data, dup_evidence

    dup_data, dup_evidence = _duplicate_notice_fields()

    def _render_duplicate_advisory() -> str:
        lines = []
        if candidates:
            lines.append(
                "aw backlog new: candidate duplicate(s) detected (advisory only; creation proceeds):"
            )
            for c in candidates:
                lines.append(f"  - {c.id} [{c.status}]: {c.summary}")
            lines.append(
                "  ADVISORY ONLY: this guard shows candidates; it does not decide, and it refuses nothing."
            )
            lines.append("  What it can and cannot tell you:")
            for case, verdict, why in BACKLOG_DUPLICATE_GUARD_LIMITS:
                lines.append(f"    - {case}: {verdict} - {why}")
            lines.append(f"  {BACKLOG_DUPLICATE_GUARD_COVERAGE}")
        else:
            lines.append("aw backlog new: no duplicate candidates detected.")
            lines.append(
                "  ADVISORY ONLY: this silence means nothing matched the signal, not that the defect is definitely new."
            )
            lines.append("  What it can and cannot tell you:")
            for case, verdict, why in BACKLOG_DUPLICATE_GUARD_LIMITS:
                lines.append(f"    - {case}: {verdict} - {why}")
            lines.append(f"  {BACKLOG_DUPLICATE_GUARD_COVERAGE}")
        return "\n".join(lines) + "\n"

    if not apply:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="backlog new",
                status="clean",
                exit_code=0,
                summary=f"would write {dest}",
                changes=[Change(path=str(dest), kind="create", applied=False)],
                data={"path": str(dest), "id": item.id, **gate_data, **dup_data},
                evidence=gate_evidence + dup_evidence,
                verified=True,
                complete=True,
            )
            return get_renderer(ctx).emit(res, ctx)
        if gate_default_notice:
            sys.stdout.write(f"aw backlog new: {gate_default_notice}\n")
        sys.stdout.write(_render_duplicate_advisory())
        sys.stdout.write(f"--- would write {dest} ---\n{rendered}")
        return 0

    # Spec `45xew-rij49` C6: history is durably written by `artifact_meta.create`; the advisory sidecar
    # append that used to follow it is retired (5.2 step 2, plan `37fac-dib97`).
    if ctx.is_agent or ctx.is_json:
        res = CommandResult(
            command="backlog new",
            status="clean",
            exit_code=0,
            summary=f"wrote {dest}",
            changes=[Change(path=str(dest), kind="create", applied=True)],
            data={"path": str(dest), "id": item.id, **gate_data, **dup_data},
            evidence=gate_evidence + dup_evidence,
            verified=True,
            complete=True,
        )
        return get_renderer(ctx).emit(res, ctx)

    if gate_default_notice:
        sys.stdout.write(f"aw backlog new: {gate_default_notice}\n")
    sys.stdout.write(_render_duplicate_advisory())
    sys.stdout.write(f"aw backlog new: wrote {dest}\n")
    return 0


def run_set(args, term=None) -> int:
    """Transition a backlog item's status (+ typed gates) and append history.

    Thin adapter delegating to status_set.run_set_command with scoped_type="backlog"
    (Set setdisp Order 05, IPD 92viv-cov53; governed by spec 24mob-sas93 Section 4.1).
    """
    from agent_workflows import status_set as _status_set

    # 1. Normalize target status and selector tokens
    status = getattr(args, "status", None)
    raw_args = getattr(args, "args", None)
    path = getattr(args, "path", None)

    if raw_args:
        selectors = [str(x) for x in raw_args]
    elif path:
        selectors = [str(path)]
    else:
        selectors = []

    if status is not None:
        cmd_args = [status] + selectors
    else:
        cmd_args = list(selectors)

    # 2. Derive repo_root if not provided (match specs.run_set for explicit path targets so
    # post-cutover artifact_meta resolves meta/<id6>.jsonl inside the target's own repo).
    from agent_workflows import artifact_core as _ac
    from agent_workflows.project_context import resolve_verb_repo_root

    repo_dir = getattr(args, "dir", None)
    if repo_dir:
        repo_root = resolve_verb_repo_root(repo_dir)
    else:
        sel = (
            selectors[0]
            if status is not None and selectors
            else (raw_args[1] if raw_args and len(raw_args) > 1 else None)
        )
        if sel and Path(sel).exists():
            repo_root = _ac.repo_root_of(Path(sel))
        else:
            repo_root = resolve_verb_repo_root(None)

    # 3. Set default actor and verb label if not specified
    if status is not None:
        if getattr(args, "actor", None) is None:
            setattr(args, "actor", "aw backlog")
        if getattr(args, "_verb_label", None) is None:
            setattr(args, "_verb_label", "aw backlog set")

    # 4. Extract gate-dir and lane-carrier parameters if provided
    gate_dir_arg = getattr(args, "gate_dir", None)
    gate_root = None
    if gate_dir_arg is not None:
        gate_root = resolve_verb_repo_root(gate_dir_arg)
    elif getattr(args, "gate_root", None) is not None:
        gate_root = getattr(args, "gate_root", None)

    lane_carrier_ref = getattr(args, "lane_carrier_ref", None)
    lane_carrier_path = getattr(args, "lane_carrier_path", None)

    return _status_set.run_set_command(
        cmd_args,
        scoped_type="backlog",
        repo_root=repo_root,
        args=args,
        term=term,
        gate_root=gate_root,
        lane_carrier_ref=lane_carrier_ref,
        lane_carrier_path=lane_carrier_path,
    )


def run_note(args) -> int:
    """`aw backlog note <selector> --message ...`: append a history record, changing NO status.

    plan `36hub-bih34` E-05. The backlog verb set was `new`, `set`, `check` only, so ANNOTATING an item
    required a status-setting call - which is how BOTH defects this plan fixes were hit in the first
    place (a same-status `aw backlog set` used to discard the message outright, and it slimmed the
    item's history while doing it). `aw specs note` already existed and is the precedent copied here:
    same flag shape, same history-record behavior, no status change, no file move.

    DELIBERATELY NOT ROUTED THROUGH `run_set`. A note is not a transition: it must not consult the
    status vocabulary, must not touch the gate fields, must not re-render the metadata block, and must
    not invoke the release-gate close predicate. Writing the history record directly is both smaller
    and impossible to confuse with a transition, and it is exactly what `specs.run_note` does.
    """

    from agent_workflows.project_context import resolve_verb_repo_root

    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    target = getattr(args, "path", None) or getattr(args, "selector", None)
    raw_message = getattr(args, "message", None)
    message = (raw_message or "").strip()
    if not target:
        sys.stderr.write(
            "aw backlog note: a selector (id6, filename, or path) is required\n"
        )
        return 2
    if not message:
        sys.stderr.write(
            "aw backlog note: --message is required (the note to record)\n"
        )
        return 2

    _msg_val = (
        raw_message
        if (raw_message and ("\n" in raw_message or "\r" in raw_message))
        else message
    )
    _msg_err = _refuse_unsafe_descriptive(
        "aw backlog note", "--message", _msg_val, bound_length=False
    )
    if _msg_err:
        sys.stderr.write(f"{_msg_err}\n")
        return 2

    # The ONE unified resolver, exactly as `run_set` uses: an id6, a filename, a stem, or a path.
    from agent_workflows import selectors as _sel

    res = _sel.resolve(repo_root, "backlog", target)
    if res.rejected_kind is not None:
        sys.stderr.write(
            f"aw backlog note: this verb does not accept a {res.rejected_kind} selector: {target}\n"
        )
        return 2
    if not res.paths:
        sys.stderr.write(f"aw backlog note: no such item: {target}\n")
        return 2
    if len(res.paths) > 1:
        cand = "\n  ".join(str(p) for p in res.paths)
        sys.stderr.write(
            f"aw backlog note: selector '{target}' is ambiguous ({res.kind}); candidates:\n  {cand}\n"
        )
        return 2

    src = res.paths[0]
    text = src.read_text(encoding="utf-8")
    records_root, owner = _resolve_item_roots(src, repo_root=repo_root)
    if records_root is None:
        records_root = _resolve_backlog_root(repo_root).parent
    item = _read_backlog_item(src, text, repo_root=repo_root)

    from agent_workflows import artifact_meta as _meta

    note_ctx = _records_context(records_root, owner or repo_root)
    target_id6 = item.id or _meta.read_mirror_id6(text) or _meta.file_id6(src, item.id)
    note_res = _meta.append(
        target_id6,
        [{"op": "note", "message": message}],
        project_context=note_ctx,
        actor={"tool": "aw backlog"},
    )
    if not note_res.get("committed"):
        sys.stderr.write(
            f"aw backlog note: {note_res.get('error') or 'the write failed'}\n"
        )
        return 1
    sys.stdout.write(f"aw backlog note: appended a note event to {src}\n")
    return 0


def _strip_metadata_and_history(text: str) -> str:
    """Return only the free prose body (after the `## Workflow history` section).

    Twin of :func:`_prior_history_records`; delegates to :func:`artifact_meta.history_records`.
    """
    from agent_workflows import artifact_meta as _meta

    return _meta.history_records(text).body


def _prior_history_records(text: str) -> List[str]:
    """The item's EXISTING inline history records and continuation lines, in file order (newest-first), or `[]`.

    Delegates to :func:`artifact_meta.history_records` and returns its ``record_lines``
    (F-06: the restorable source :func:`_reattach_history` re-emits, carrying wrapped continuation lines;
    its ``[0]`` is the newest record line read by production checks). The canonical bounding rule
    now lives in :func:`artifact_meta.history_records`.

    THE BUG THIS SHAPE PREVENTS, measured on a real legacy item (`44xuc-tos33`) while implementing
    `36hub-bih34` E-08. An earlier version scanned the whole post-heading region for the history record grammar
    against `line.strip()`, so five INDENTED, PROSE-QUOTED example lines deep inside that item's body
    (it is a bug report whose text quotes history lines verbatim) matched as records and were
    re-emitted into the history block: 11 records became 17, and quoted examples were promoted into
    the item's own provenance. Hence two rules here: the block is BOUNDED as above, and a record must
    start at column zero (`ln.startswith("- ")`) so an indented quotation is never mistaken for one.
    """
    from agent_workflows import artifact_meta as _meta

    return _meta.history_records(text).record_lines


def run_check(args) -> int:
    from agent_workflows.artifact_types import EXIT_CANNOT_RUN
    from agent_workflows.project_context import (
        nonsurveyable_root_refusal,
        resolve_verb_repo_root,
    )
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Diagnostic,
        Evidence,
        NextAction,
        select_output,
    )

    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    refusal = nonsurveyable_root_refusal(
        "backlog check", repo_root, explicit_dir=bool(getattr(args, "dir", None))
    )
    if not refusal.may_proceed:
        ctx = select_output(args)
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="backlog check",
                status="cannot-run",
                exit_code=2,
                summary=refusal.summary,
                next_actions=(
                    [
                        NextAction(
                            command=refusal.next_action_command,
                            description=refusal.next_action_description,
                        )
                    ]
                    if refusal.next_action is not None
                    else []
                ),
            )
            return get_renderer(ctx).emit(res, ctx)
        sys.stderr.write((refusal.human_message or "") + "\n")
        return EXIT_CANNOT_RUN

    from agent_workflows import artifact_meta as _meta

    drift: List[core.Drift] = []
    seen_ids: Dict[str, str] = {}
    items_count = 0
    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        for f in _iter_items(repo_root):
            items_count += 1
            text = f.read_text(encoding="utf-8")
            st, log_has_history, log_error = read_item_state(
                f, text, repo_root=repo_root
            )
            if log_error is not None:
                item_drift = [
                    core.Drift(
                        drift_location(f),
                        "backlog.id-invalid",
                        f"corrupt/invalid metadata log: {log_error}",
                    )
                ]
                pid = _meta.read_mirror_id6(text) or item_from_text(text).id
            elif log_has_history is not None:
                item_drift = validate_item(
                    f, text, state=st, has_history=log_has_history, repo_root=repo_root
                )
                pid = _single_token(
                    getattr(st, "id6", None)
                    or (getattr(st, "fields", None) or {}).get("id")
                )
            else:
                item_drift = validate_item(f, text, repo_root=repo_root)
                pid = item_from_text(text).id
            drift.extend(item_drift)
            drift.extend(prose_dash_advisories(f, text))
            if pid and core.is_valid_artifact_id(pid):
                loc = drift_location(f)
                if pid in seen_ids:
                    drift.append(
                        core.Drift(
                            loc,
                            "backlog.id-duplicate",
                            f"id {pid} also in {seen_ids[pid]}",
                        )
                    )
                else:
                    seen_ids[pid] = loc

    ctx = select_output(args)
    # 70poz-fay53/80cuy-qiv10: ONE count expression read by the human AND machine branches.
    exit_code = core.drift_exit_code(drift)
    status = "clean" if exit_code == 0 else "findings"
    summary = (
        f"{items_count} backlog items checked"
        if exit_code == 0
        else f"{len(drift)} finding(s) detected across {items_count} backlog items"
    )
    if ctx.is_agent or ctx.is_json:
        diagnostics = [
            Diagnostic(
                location=d.location,
                rule=d.rule,
                detail=d.detail,
                severity=d.severity or "error",
            )
            for d in drift
        ]
        evidence = [
            Evidence(
                key="backlog",
                value={"checked": items_count, "violations": len(drift)},
                status=status,
            )
        ]
        res = CommandResult(
            command="backlog check",
            status=status,
            exit_code=exit_code,
            summary=summary,
            diagnostics=diagnostics,
            evidence=evidence,
            data={"checked": items_count, "violations": len(drift)},
        )
        return get_renderer(ctx).emit(res, ctx)

    # awcolor Order 01: color the HUMAN branch only (agent branch byte-for-byte unchanged).
    from agent_workflows import term as _term

    t = _term.Term(
        stream=sys.stdout, color=False if getattr(args, "no_color", False) else None
    )
    colored = getattr(t, "color", False)
    if drift:
        for d in drift:
            rule = t.color256(d.rule, 196, bold=True) if colored else d.rule
            sys.stdout.write(f"{d.location}: {rule}: {d.detail}\n")
        sys.stdout.write(f"aw backlog check: {summary}.\n")
    else:
        msg = f"aw backlog check: all backlog items conform. {summary}."
        sys.stdout.write((t.color256(msg, 46, bold=True) if colored else msg) + "\n")
    return exit_code
