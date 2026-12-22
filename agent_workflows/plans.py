"""Scan plan/prompt lifecycle files and read their readiness ``Status:`` (DECISIONS D52/Dnn).

This is the single source of truth for the plan readiness vocabulary and the legacy mapping. It is
shared by the ``aw plans`` board (``cli.py``) and the repository drift-guard test
(``tests/test_plan_status.py``, with live-corpus tests marked ``livecorpus``), so the two can
never diverge.

Directories carry DISPOSITION (pending/executed/superseded/not-executed/reusable; ``done`` is an
accepted alias for ``executed``). The front-matter ``- Status:`` line carries READINESS. See D52 and
``.agents/workflows/assess/templates/ipd.md``.

Everything here is stdlib-only (zero runtime deps, D46). It READS front-matter only; it never
renames, moves, or writes plan files.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Collection, Dict, List, NamedTuple, Optional, Tuple

from agent_workflows import lifecycle_dirs as _LD

# Readiness vocabulary (D52; `auto-approved` added by D65). Lowercase-kebab; front-matter is the
# single source of truth. `auto-approved` is a sibling of `approved` at the ready-to-execute tier:
# it means an automated checker (e.g. /verify-execution) cleared a low-complexity mechanical
# corrective to run WITHOUT human review; it is NOT human approval.
PRE_TERMINAL = ("draft", "to-review", "reviewed", "approved", "auto-approved")
TERMINAL = ("executed", "superseded", "not-executed")
STANDING = ("reusable",)
RECOGNIZED = frozenset(PRE_TERMINAL + TERMINAL + STANDING)

# Disposition directories under .agents/plans (and the `done` alias for executed).
DISPOSITION_DIRS: Tuple[str, ...] = _LD.LIFECYCLE_SUBDIRS["plans"] + (
    _LD.PLANS_DONE_ALIAS,
)
DIR_TERMINAL = {
    "executed": "executed",
    "superseded": "superseded",
    "not-executed": "not-executed",
}

# Legacy free-text status -> canonical readiness (D52 backward-compat). Case-normalized first.
LEGACY_MAP = {
    "pending": "to-review",
    "done": "executed",  # `done` is the accepted alias for `executed`
}

# Group/sort order for the board: lifecycle order, then legacy/unknown last.
_READINESS_ORDER = {
    name: i for i, name in enumerate(PRE_TERMINAL + TERMINAL + STANDING)
}
LEGACY_GROUP = "legacy/unknown"

_SET_ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MAX_SET_ID_LEN = 40


def is_set_id_valid(value: Optional[str]) -> bool:
    """Return True if ``value`` is a valid ``Set:`` id (lowercase-kebab, 1..MAX_SET_ID_LEN chars)."""
    if not value or not isinstance(value, str):
        return False
    if len(value) > MAX_SET_ID_LEN:
        return False
    return bool(_SET_ID_RE.match(value))


def parse_order(value: Optional[str]) -> Optional[int]:
    """Parse an ``Order:`` value into a positive int (1-based), or None if absent/invalid."""
    if value is None:
        return None
    raw = str(value).strip()
    if not raw.isdigit():
        return None
    n = int(raw)
    return n if n >= 1 else None


class PlanRecord(NamedTuple):
    path: Path
    area: str  # "plans" or "prompts"
    disposition: str  # the directory name (pending/executed/... or "" if top-level)
    status: Optional[str]  # canonical readiness, LEGACY_GROUP, or None (no status)
    set_id: Optional[str] = (
        None  # advisory ordered-set id (D82), or None if not in a set
    )
    order: Optional[int] = None  # 1-based position within the set, or None
    attended: Optional[str] = (
        None  # "required" when plan requires human presence, else None
    )


BOARD_UNREADABLE_RECORD_RULE = "board.unreadable-record"
BOARD_INCOMPLETE_RECORD_RULE = "board.incomplete-record"


class PlanScanIssue(NamedTuple):
    rule: str
    path: Path
    area: str
    detail: str
    fix: str


class PlanScanResult(list):
    """List of ``PlanRecord`` objects that also carries withheld-record scan diagnostics."""

    invalid_records: List[PlanScanIssue]

    def __init__(
        self,
        records: Collection[PlanRecord] = (),
        *,
        invalid_records: Optional[List[PlanScanIssue]] = None,
    ) -> None:
        super().__init__(records)
        self.invalid_records = list(invalid_records) if invalid_records else []


def _unreadable_issue(path: Path, area: str, exc: Exception) -> PlanScanIssue:
    if isinstance(exc, UnicodeDecodeError):
        detail = f"cannot decode {area} record as UTF-8 ({exc})"
        fix = (
            "replace or re-encode the file as valid UTF-8 markdown, "
            "then run aw check meta --agent"
        )
    else:
        detail = f"cannot read {area} record ({getattr(exc, 'strerror', None) or exc})"
        fix = "check file permissions and encoding, " "then run aw check meta --agent"
    return PlanScanIssue(
        rule=BOARD_UNREADABLE_RECORD_RULE,
        path=path,
        area=area,
        detail=detail,
        fix=fix,
    )


def normalize_status(raw: Optional[str]) -> Optional[str]:
    """Case-normalize and legacy-map a raw Status token to the canonical vocabulary.

    Returns a recognized readiness value, ``LEGACY_GROUP`` for an unrecognized token, or ``None``
    when there is no status at all.
    """

    if raw is None:
        return None
    val = raw.strip().rstrip(".").lower()
    if not val:
        return None
    val = LEGACY_MAP.get(val, val)
    return val if val in RECOGNIZED else LEGACY_GROUP


def _status_from_state(st: object) -> Optional[str]:
    """Compute canonical readiness from a cached or in-memory `artifact_meta.State`."""
    raw = getattr(st, "status", None)
    if not raw or not str(raw).strip():
        raw = getattr(st, "legacy_raw_status", None)
    if not raw or not str(raw).strip():
        return None
    tok = str(raw).strip().split()[0]
    return normalize_status(tok)


def _attended_from_state(st: object) -> Optional[str]:
    """Extract normalized ``attended`` field (e.g. ``'required'``) from an ``artifact_meta.State``."""
    fields = getattr(st, "fields", None)
    if not isinstance(fields, dict):
        return None
    raw = fields.get("attended")
    if raw is None:
        return None
    val = str(raw).strip().lower()
    return val or None


def _set_order_from_state(st: object) -> "tuple[Optional[str], Optional[int]]":
    """Extract advisory ``(set_id, order)`` from an ``artifact_meta.State``."""
    raw_set = getattr(st, "set_id", None) or getattr(st, "legacy_raw_set", None)
    fields = getattr(st, "fields", None)
    if raw_set is None and isinstance(fields, dict):
        raw_set = fields.get("set")
    if isinstance(raw_set, str):
        tok_prefix = raw_set.split("(", 1)[0].strip()
        raw_set = tok_prefix.split()[0] if tok_prefix else None
    set_id = raw_set if is_set_id_valid(raw_set) else None
    raw_order = getattr(st, "order_nn", None)
    if raw_order is None and isinstance(fields, dict):
        raw_order = fields.get("order")
    order = (
        parse_order(raw_order.strip().split()[0])
        if isinstance(raw_order, str) and raw_order.strip()
        else parse_order(raw_order)
    )
    return (set_id, order)


def _resolve_companion_state(md: Path, text: str) -> Optional[object]:
    """Load companion ``artifact_meta.State`` for ``md`` when ``meta/<id6>.jsonl`` exists."""
    from agent_workflows import artifact_core as _core
    from agent_workflows import artifact_meta as _meta

    id6 = _meta.read_mirror_id6(text)
    if not id6 or not _core.is_valid_artifact_id(id6):
        return None
    try:
        resolved = md.resolve()
    except OSError:
        resolved = md
    records_root: Optional[Path] = None
    for parent in resolved.parents:
        if parent.name in ("plans", "prompts"):
            records_root = parent.parent
            break
    if records_root is None:
        return None
    log_path = records_root / "meta" / f"{id6}.jsonl"
    if not log_path.is_file():
        return None
    if records_root.name == "records" and records_root.parent.name == ".aw":
        owner = records_root.parent.parent
    elif records_root.name == ".agents":
        owner = records_root.parent
    else:
        owner = records_root
    base_ctx = _meta.legacy_context(owner)
    ctx = type(
        "LegacyContext",
        (),
        {
            "logical_roots": {
                "records": str(records_root.resolve()),
                "state": base_ctx.logical_roots["state"],
            },
            "repo_root": owner.resolve(),
        },
    )()
    try:
        with _meta.ephemeral_if_uninitialized():
            return _meta.read(id6, project_context=ctx)
    except ValueError:
        return None


def _cached_states_by_path(root: Path) -> Dict[Path, object]:
    """Return cached `artifact_meta.State` rows keyed by resolved Path for ``root``."""
    from agent_workflows import artifact_meta as _meta

    ctx = _meta.legacy_context(root)
    records_root = Path(ctx.logical_roots["records"])
    scan_repo = _meta._scan_repo_root(ctx, records_root)
    has_tree = records_root.is_dir() or (
        scan_repo is not None
        and (
            (scan_repo / ".aw" / "records").is_dir() or (scan_repo / ".agents").is_dir()
        )
    )
    if not has_tree:
        return {}
    with _meta.ephemeral_if_uninitialized():
        res = _meta.query(project_context=ctx, include_fields=True)
    by_path: Dict[Path, object] = {}
    for st in res.rows:
        if not st.path:
            continue
        try:
            abs_p = _meta.source_path(st.path, records_root, scan_repo).resolve()
        except Exception:
            continue
        by_path[abs_p] = st
    return by_path


def read_set(md: Path) -> "tuple[Optional[str], Optional[int]]":
    """Return the advisory ``(set_id, order)`` from companion log or `artifact_meta.read_text` (D82).

    ``set_id`` is None when absent or malformed (not a valid lowercase-kebab id); ``order`` is None
    when absent or not a positive integer.
    """
    from agent_workflows import artifact_meta as _meta

    try:
        text = md.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return (None, None)
    st = _resolve_companion_state(md, text)
    if st is not None:
        return _set_order_from_state(st)
    st = _meta.read_text(text, record_type="ipd")
    return _set_order_from_state(st)


def _resolve_area_dir(root: Path, area: str) -> Path:
    """Resolve the physical dir for a records ``area`` (plans|prompts), layout-aware.

    Prefers ``project_records_dir(root) / area``; falls back to the legacy
    ``<root>/.agents/<area>`` only when the resolved dir is absent AND the legacy dir exists
    (the retention-window read-fallback, mirroring ``plans_index._dirs``). IPD awretrofit Order 01.
    """
    from agent_workflows.project_context import project_records_dir

    base = project_records_dir(root) / area
    if not base.is_dir() and (root / ".agents" / area).is_dir():
        base = root / ".agents" / area
    return base


def _scan_db_first(
    root: Path,
    area_base: Dict[str, Path],
    *,
    disposition: Optional[str],
    status_norm: Optional[str],
    status_not_set: set[str],
) -> Optional[PlanScanResult]:
    """Query plan/prompt records directly from `.aw/state/index.db` on metadata-v2 repos.

    Returns ``None`` when the repository has no ``meta/`` log tree or an active area lives
    outside ``records_root``, allowing ``scan()`` to fall back to directory walking.
    """
    from agent_workflows import artifact_meta as _meta

    ctx = _meta.legacy_context(root)
    records_root = Path(ctx.logical_roots["records"])
    if not (records_root / "meta").is_dir():
        return None

    records_root_res = records_root.resolve()
    area_base_res = {area: base.resolve() for area, base in area_base.items()}
    if not all(
        base_res.is_relative_to(records_root_res) for base_res in area_base_res.values()
    ):
        return None

    scan_repo = _meta._scan_repo_root(ctx, records_root)
    scan_repo_res = scan_repo.resolve() if scan_repo is not None else None

    area_to_meta = {"plans": "ipd", "prompts": "prompt"}
    meta_to_area = {"ipd": "plans", "prompt": "prompts"}
    allowed_meta = {area_to_meta[a] for a in area_base}

    base_kwargs: Dict[str, Any] = {
        "project_context": ctx,
        "include_fields": True,
    }
    if status_norm is not None and status_norm in RECOGNIZED:
        statuses = [status_norm] + [
            k for k, v in LEGACY_MAP.items() if v == status_norm and k != status_norm
        ]
        base_kwargs["statuses"] = statuses
    if status_not_set:
        expanded_not = set(status_not_set)
        for k, v in LEGACY_MAP.items():
            if v in status_not_set:
                expanded_not.add(k)
        base_kwargs["status_not"] = sorted(expanded_not)

    rows: List[Any] = []
    incomplete_ids: set[str] = set()
    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        if disposition is not None:
            for area in area_base:
                qkw = dict(base_kwargs)
                qkw["type"] = area_to_meta[area]
                qkw["path_contains"] = f"{area}/{disposition}/"
                qr = _meta.query(**qkw)
                rows.extend(qr.rows)
                incomplete_ids.update(getattr(qr, "incomplete", ()) or ())
        else:
            qkw = dict(base_kwargs)
            active_metas = [area_to_meta[a] for a in area_base]
            if len(active_metas) == 1:
                qkw["type"] = active_metas[0]
            else:
                qkw["types"] = tuple(active_metas)
            qr = _meta.query(**qkw)
            rows = list(qr.rows)
            incomplete_ids.update(getattr(qr, "incomplete", ()) or ())
        unindexed_paths = _meta.query_unindexed_record_files(project_context=ctx)

    disp_order_map = {d: i for i, d in enumerate(DISPOSITION_DIRS)}
    area_order_map = {"plans": 0, "prompts": 1}
    seen_keys: set[tuple[str, str, str]] = set()
    records: List[PlanRecord] = []
    for st in rows:
        st_type = getattr(st, "type", None)
        if st_type not in allowed_meta or not getattr(st, "path", None):
            continue
        expected_area = meta_to_area[st_type]
        if expected_area not in area_base:
            continue
        try:
            abs_p = Path(
                os.path.normpath(
                    _meta.source_path(st.path, records_root_res, scan_repo_res)
                )
            )
            rel_parts = abs_p.relative_to(records_root_res).parts
        except Exception:
            continue
        if len(rel_parts) != 3:
            continue
        row_area, row_disp, fname = rel_parts
        if (
            row_area != expected_area
            or row_disp not in disp_order_map
            or fname == "README.md"
            or not fname.endswith(".md")
        ):
            continue
        if disposition is not None and row_disp != disposition:
            continue
        if not os.path.isfile(abs_p):
            continue
        dedup_key = (row_area, row_disp, fname)
        if dedup_key in seen_keys:
            continue
        seen_keys.add(dedup_key)

        rec_status = _status_from_state(st)
        if status_norm is not None and rec_status != status_norm:
            continue
        if status_not_set and (
            rec_status in status_not_set or row_disp in status_not_set
        ):
            continue
        set_id, order = _set_order_from_state(st)
        attended = _attended_from_state(st) if row_area == "plans" else None
        rec_path = area_base[row_area] / row_disp / fname
        records.append(
            PlanRecord(
                rec_path, row_area, row_disp, rec_status, set_id, order, attended
            )
        )

    invalid_records: List[PlanScanIssue] = []
    if unindexed_paths:
        from agent_workflows import artifact_core as _core
        from agent_workflows import selectors as _sel

        for raw_path in unindexed_paths:
            try:
                abs_p = Path(
                    os.path.normpath(
                        _meta.source_path(raw_path, records_root_res, scan_repo_res)
                    )
                )
                rel_parts = abs_p.relative_to(records_root_res).parts
            except Exception:
                continue
            if len(rel_parts) != 3:
                continue
            row_area, row_disp, fname = rel_parts
            if (
                row_area not in area_base
                or row_disp not in disp_order_map
                or fname == "README.md"
                or not fname.endswith(".md")
            ):
                continue
            if disposition is not None and row_disp != disposition:
                continue
            if not os.path.isfile(abs_p):
                continue
            dedup_key = (row_area, row_disp, fname)
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)

            rec_path = area_base[row_area] / row_disp / fname
            try:
                text = abs_p.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                invalid_records.append(_unreadable_issue(rec_path, row_area, exc))
                continue

            st_fb = _meta.read_text(text, record_type=area_to_meta[row_area])
            if incomplete_ids:
                st_id = (
                    None
                    if getattr(st_fb, "id_derived", False)
                    else (getattr(st_fb, "id6", None) or None)
                )
                if (
                    row_area == "prompts"
                    and st_id
                    and not _core.is_valid_artifact_id(st_id)
                ):
                    st_id = None
                fname_id6 = _sel.filename_slot_id6(rec_path)
                cand_id: Optional[str] = None
                if st_id and st_id in incomplete_ids:
                    cand_id = st_id
                elif fname_id6 and fname_id6 in incomplete_ids:
                    cand_id = fname_id6
                if cand_id is not None and os.path.isfile(
                    records_root_res / "meta" / f"{cand_id}.jsonl"
                ):
                    invalid_records.append(
                        PlanScanIssue(
                            rule=BOARD_INCOMPLETE_RECORD_RULE,
                            path=rec_path,
                            area=row_area,
                            detail=(
                                f"{row_area} record {cand_id} has an invalid or unreadable "
                                f"metadata log (meta/{cand_id}.jsonl); markdown fallback withheld"
                            ),
                            fix="run aw check meta --agent to inspect and repair the metadata log",
                        )
                    )
                    continue

            rec_status = _status_from_state(st_fb)
            if status_norm is not None and rec_status != status_norm:
                continue
            if status_not_set and (
                rec_status in status_not_set or row_disp in status_not_set
            ):
                continue
            set_id, order = _set_order_from_state(st_fb)
            attended = _attended_from_state(st_fb) if row_area == "plans" else None
            records.append(
                PlanRecord(
                    rec_path, row_area, row_disp, rec_status, set_id, order, attended
                )
            )

    records.sort(
        key=lambda r: (
            area_order_map.get(r.area, 99),
            disp_order_map.get(r.disposition, 99),
            r.path.name,
        )
    )
    invalid_records.sort(key=lambda issue: (issue.path.as_posix(), issue.rule))
    return PlanScanResult(records, invalid_records=invalid_records)


def scan(
    root: Path,
    include_prompts: bool = True,
    *,
    disposition: Optional[str] = None,
    status: Optional[str] = None,
    status_not: Optional[Collection[str]] = None,
) -> PlanScanResult:
    """Scan the records ``plans`` (and ``prompts``) area for plan/prompt records via `artifact_meta`.

    Layout-aware (IPD awretrofit Order 01): resolves ``.aw/records/{plans,prompts}`` with a legacy
    ``.agents/{plans,prompts}`` read-fallback. ``README.md`` files are skipped.

    On metadata-v2 repositories (``.aw/records/meta/`` present), queries `.aw/state/index.db`
    directly via ``artifact_meta.query(..., include_fields=False)`` with optional ``disposition``,
    ``status``, and ``status_not`` pushdown filters and zero directory walks or Markdown reads.
    """
    from agent_workflows import artifact_meta as _meta

    disp_filter = (
        disposition.strip()
        if isinstance(disposition, str) and disposition.strip()
        else None
    )
    if disp_filter is not None and disp_filter not in DISPOSITION_DIRS:
        return PlanScanResult()

    status_norm = normalize_status(status) if status is not None else None

    status_not_set: set[str] = set()
    if status_not:
        if isinstance(status_not, str):
            raw_not = [p.strip() for p in status_not.split(",") if p.strip()]
        else:
            raw_not = [str(p).strip() for p in status_not if str(p).strip()]
        for tok in raw_not:
            norm = normalize_status(tok)
            if norm is not None:
                status_not_set.add(norm)

    areas = ["plans"] + (["prompts"] if include_prompts else [])
    area_base: Dict[str, Path] = {}
    for area in areas:
        base = _resolve_area_dir(root, area)
        if base.is_dir():
            area_base[area] = base
    if not area_base:
        return PlanScanResult()

    db_records = _scan_db_first(
        root,
        area_base,
        disposition=disp_filter,
        status_norm=status_norm,
        status_not_set=status_not_set,
    )
    if db_records is not None:
        return db_records

    records: List[PlanRecord] = []
    invalid_records: List[PlanScanIssue] = []
    area_to_meta = {"plans": "ipd", "prompts": "prompt"}
    by_path: Optional[Dict[Path, object]] = None
    target_disps = (disp_filter,) if disp_filter is not None else DISPOSITION_DIRS
    with _meta.scan_once():
        for area, base in area_base.items():
            if by_path is None:
                try:
                    by_path = _cached_states_by_path(root)
                except Exception:
                    by_path = {}
            for disp in target_disps:
                d = base / disp
                if not d.is_dir():
                    continue
                for f in sorted(d.glob("*.md")):
                    if f.name == "README.md":
                        continue
                    st = by_path.get(f.resolve())
                    from_cache = st is not None
                    if st is None:
                        try:
                            text = f.read_text(encoding="utf-8")
                        except (OSError, UnicodeDecodeError) as exc:
                            invalid_records.append(_unreadable_issue(f, area, exc))
                            continue
                        st = _resolve_companion_state(f, text)
                        if st is None:
                            st = _meta.read_text(
                                text, record_type=area_to_meta.get(area, "ipd")
                            )
                    rec_status = _status_from_state(st) if st is not None else None
                    if status_norm is not None and rec_status != status_norm:
                        continue
                    if status_not_set and (
                        rec_status in status_not_set or disp in status_not_set
                    ):
                        continue
                    if st is not None:
                        set_id, order = _set_order_from_state(st)
                        if not from_cache and set_id is None and order is None:
                            set_id, order = read_set(f)
                        attended = _attended_from_state(st) if area == "plans" else None
                    else:
                        set_id, order = read_set(f)
                        attended = None
                    records.append(
                        PlanRecord(f, area, disp, rec_status, set_id, order, attended)
                    )
    invalid_records.sort(key=lambda issue: (issue.path.as_posix(), issue.rule))
    return PlanScanResult(records, invalid_records=invalid_records)


def group(records: List[PlanRecord]) -> "Dict[str, Dict[str, List[PlanRecord]]]":
    """Group records by disposition dir, then by readiness status (lifecycle-ordered)."""

    by_disp: Dict[str, Dict[str, List[PlanRecord]]] = {}
    for rec in records:
        status = rec.status if rec.status is not None else "(no status)"
        by_disp.setdefault(rec.disposition, {}).setdefault(status, []).append(rec)
    return by_disp


def _status_sort_key(status: str):
    return (_READINESS_ORDER.get(status, len(_READINESS_ORDER) + 1), status)


def group_sets(records: List[PlanRecord]) -> "Dict[str, List[PlanRecord]]":
    """Group records that carry a ``Set:`` by set id (D82). Records without a set are excluded."""

    by_set: Dict[str, List[PlanRecord]] = {}
    for rec in records:
        if rec.set_id:
            by_set.setdefault(rec.set_id, []).append(rec)
    return by_set


def _set_member_sort_key(rec: PlanRecord):
    # Ordered members first (by Order), then unordered members by filename. `order is None` sorts last.
    return (rec.order is None, rec.order if rec.order is not None else 0, rec.path.name)


def set_warnings(set_id: str, members: List[PlanRecord]) -> List[str]:
    """Return soft-warning strings for a set: duplicate `Order:` values, or a mix of ordered and
    unordered members. Empty when the set is cleanly ordered (or cleanly unordered)."""

    warnings: List[str] = []
    orders = [m.order for m in members if m.order is not None]
    if len(orders) != len(set(orders)):
        warnings.append(f"set `{set_id}`: duplicate Order values")
    n_ordered = len(orders)
    if 0 < n_ordered < len(members):
        warnings.append(
            f"set `{set_id}`: some members have Order and some do not (partial ordering)"
        )
    return warnings


class PeerChildStatus(NamedTuple):
    """Read-only resolved status of one qualified peer child declared by an orchestrator (R5.2)."""

    order_token: str
    project: str
    id6: str
    peer_status: (
        str  # "resolved" | "unavailable" | "undeclared-peer" | "ambiguous-peer"
    )
    target_status: Optional[str] = None
    target_bucket: Optional[str] = None
    target_rel_path: Optional[str] = None
    ref_name: Optional[str] = None
    commit_hash: Optional[str] = None
    root_source: Optional[str] = None
    reason: Optional[str] = None

    @property
    def qualified_id(self) -> str:
        return f"{self.project}/{self.id6}"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "order": self.order_token,
            "project": self.project,
            "id6": self.id6,
            "qualified_id": self.qualified_id,
            "peer_status": self.peer_status,
            "target_status": self.target_status,
            "target_bucket": self.target_bucket,
            "target_rel_path": self.target_rel_path,
            "ref_name": self.ref_name,
            "commit_hash": self.commit_hash,
            "root_source": self.root_source,
            "reason": self.reason,
        }


def _sanitize_peer_reason(
    peer_name: str,
    peer_res: Any,
    inv_err: Optional[str] = None,
) -> Optional[str]:
    """Return a concise peer-resolution reason with zero raw absolute ``peer_root`` paths."""
    from agent_workflows import federation as _fed

    if inv_err:
        if peer_res is not None and getattr(peer_res, "peer_root", None) is not None:
            return inv_err.replace(str(peer_res.peer_root), "<peer-root>")
        return inv_err
    if peer_res is None:
        return "peer-not-found"
    if peer_res.status == _fed.PEER_STATUS_AMBIGUOUS:
        return (
            f"ambiguous-peer: multiple repositories match {peer_name!r}; "
            f"pin one in .aw/config/local.json under federation.paths.{peer_name}"
        )
    raw = str(getattr(peer_res, "reason", None) or "").strip()
    if not raw:
        return "peer-not-found"
    if raw.startswith("peer-path-not-found"):
        return "peer-path-not-found"
    if raw.startswith("path-security-error"):
        return "path-security-error"
    if raw.startswith("peer-context-error"):
        return "peer-context-error"
    if getattr(peer_res, "peer_root", None) is not None:
        raw = raw.replace(str(peer_res.peer_root), "<peer-root>")
    for cand in getattr(peer_res, "candidates", ()) or ():
        if cand:
            raw = raw.replace(str(cand), "<peer-root>")
    return raw


def resolve_orchestrator_peer_children_from_text(
    repo_root: Path,
    orchestrator_text: str,
    *,
    peer_cache: Optional[Dict[str, Any]] = None,
    declared_peers: Optional[Collection[str]] = None,
    aw_home: Optional[str] = None,
) -> Tuple[PeerChildStatus, ...]:
    """Resolve qualified peer children declared in an orchestrator body, strictly read-only (R5.2).

    Returns ``()`` immediately when the orchestrator declares no qualified ``<name>/<id6>`` child
    rows, avoiding any federation I/O on single-project repositories. Never writes to any peer
    repository and omits raw absolute ``peer_root`` paths from all returned fields.
    """
    from agent_workflows import runner_shared as _rs

    declared_rows, parsed = _rs.parse_declared_child_rows(orchestrator_text)
    if not parsed:
        return ()
    qualified_rows = [
        r for r in declared_rows if r.project is not None and r.id6 is not None
    ]
    if not qualified_rows:
        return ()

    from agent_workflows import check_engine as _ce
    from agent_workflows import federation as _fed
    from agent_workflows import project_schema as _ps

    cache = peer_cache if peer_cache is not None else {}
    if declared_peers is not None:
        declared_set = frozenset(declared_peers)
    else:
        policy_key = "__declared_peers__"
        if policy_key in cache:
            declared_set = cache[policy_key]
        else:
            _local_proj, declared_set = _ce._read_local_federation_policy(
                Path(repo_root), aw_home=aw_home
            )
            cache[policy_key] = declared_set

    results: List[PeerChildStatus] = []
    seen_keys: set[Tuple[str, str, str]] = set()
    for row in qualified_rows:
        assert row.project is not None and row.id6 is not None
        dedup_key = (row.order_token, row.project, row.id6)
        if dedup_key in seen_keys:
            continue
        seen_keys.add(dedup_key)

        if (
            not _ps.validate_federation_name(row.project)
            or row.project not in declared_set
        ):
            results.append(
                PeerChildStatus(
                    order_token=row.order_token,
                    project=row.project,
                    id6=row.id6,
                    peer_status="undeclared-peer",
                    reason=(
                        f"peer {row.project!r} is not declared in tracked "
                        "federation.peers"
                    ),
                )
            )
            continue

        peer_cache_key = f"peer:{row.project}"
        if peer_cache_key not in cache:
            peer_res = _fed.resolve_peer(Path(repo_root), row.project, aw_home=aw_home)
            peer_inv: Any = None
            inv_err: Optional[str] = None
            if (
                peer_res.status == _fed.PEER_STATUS_RESOLVED
                and peer_res.peer_root is not None
                and peer_res.ref_name
                and peer_res.commit_hash
            ):
                try:
                    peer_inv = _fed.inventory_peer_at_ref(
                        peer_res.peer_root,
                        peer_res.ref_name,
                        records_rel=peer_res.records_rel or ".aw/records",
                    )
                except (ValueError, OSError) as exc:
                    inv_err = f"peer-ref-error: {exc}"
            cache[peer_cache_key] = (peer_res, peer_inv, inv_err)

        peer_res, peer_inv, inv_err = cache[peer_cache_key]
        if peer_res.status == _fed.PEER_STATUS_AMBIGUOUS:
            results.append(
                PeerChildStatus(
                    order_token=row.order_token,
                    project=row.project,
                    id6=row.id6,
                    peer_status="ambiguous-peer",
                    root_source=peer_res.root_source,
                    reason=_sanitize_peer_reason(row.project, peer_res),
                )
            )
            continue

        if peer_res.status != _fed.PEER_STATUS_RESOLVED or peer_inv is None:
            results.append(
                PeerChildStatus(
                    order_token=row.order_token,
                    project=row.project,
                    id6=row.id6,
                    peer_status="unavailable",
                    root_source=peer_res.root_source,
                    reason=_sanitize_peer_reason(row.project, peer_res, inv_err),
                )
            )
            continue

        peer_plans = [a for a in peer_inv.get(row.id6) if a.artifact_type == "plans"]
        if not peer_plans:
            results.append(
                PeerChildStatus(
                    order_token=row.order_token,
                    project=row.project,
                    id6=row.id6,
                    peer_status="resolved",
                    target_status="missing",
                    ref_name=peer_res.ref_name,
                    commit_hash=peer_res.commit_hash,
                    root_source=peer_res.root_source,
                    reason=f"plan {row.id6} not found at {peer_res.ref_name}",
                )
            )
            continue

        art = peer_plans[0]
        results.append(
            PeerChildStatus(
                order_token=row.order_token,
                project=row.project,
                id6=row.id6,
                peer_status="resolved",
                target_status=art.status or art.bucket or "unknown",
                target_bucket=art.bucket,
                target_rel_path=art.rel_path,
                ref_name=peer_res.ref_name,
                commit_hash=peer_res.commit_hash,
                root_source=peer_res.root_source,
                reason=None,
            )
        )
    return tuple(results)


def resolve_orchestrator_peer_children(
    repo_root: Path,
    orchestrator_path: Path,
    *,
    peer_cache: Optional[Dict[str, Any]] = None,
    declared_peers: Optional[Collection[str]] = None,
    aw_home: Optional[str] = None,
) -> Tuple[PeerChildStatus, ...]:
    """Read ``orchestrator_path`` and resolve any qualified peer child rows read-only (R5.2)."""
    try:
        text = Path(orchestrator_path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ()
    return resolve_orchestrator_peer_children_from_text(
        Path(repo_root),
        text,
        peer_cache=peer_cache,
        declared_peers=declared_peers,
        aw_home=aw_home,
    )
