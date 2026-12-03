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

import re
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional, Tuple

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
    if not id6 or not _core.is_valid_id6(id6):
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
    from agent_workflows import project_context as _proj_ctx

    ctx = _proj_ctx.resolve_project_context(target_repo=str(root))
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
    except OSError:
        return (None, None)
    st = _resolve_companion_state(md, text)
    if st is not None:
        return _set_order_from_state(st)
    st = _meta.read_text(text, record_type="ipd")
    return _set_order_from_state(st)


def _resolve_area_dir(root: Path, area: str) -> Path:
    """Resolve the physical dir for a records ``area`` (plans|prompts), layout-aware.

    Prefers the migrated ``.aw/records/<area>`` (via ``resolve_record_path``); falls back to the
    legacy ``<root>/.agents/<area>`` only when the resolved dir is absent AND the legacy dir exists
    (the retention-window read-fallback, mirroring ``plans_index._dirs``). IPD awretrofit Order 01.
    """
    from agent_workflows.record_producers import resolve_record_path
    from agent_workflows.project_context import (
        project_records_dir,
        has_stored_records_placement,
    )

    modern = project_records_dir(root) / area
    if has_stored_records_placement(root):
        base = modern
    else:
        try:
            base = resolve_record_path(area, target_repo=str(root))
        except Exception:
            base = modern
    if not base.is_dir() and (root / ".agents" / area).is_dir():
        base = root / ".agents" / area
    elif not base.is_dir() and modern.is_dir():
        base = modern
    return base


def scan(root: Path, include_prompts: bool = True) -> List[PlanRecord]:
    """Scan the records ``plans`` (and ``prompts``) area for plan/prompt records via `artifact_meta`.

    Layout-aware (IPD awretrofit Order 01): resolves ``.aw/records/{plans,prompts}`` with a legacy
    ``.agents/{plans,prompts}`` read-fallback. ``README.md`` files are skipped.
    """
    from agent_workflows import artifact_meta as _meta

    records: List[PlanRecord] = []
    areas = ["plans"] + (["prompts"] if include_prompts else [])
    by_path: Optional[Dict[Path, object]] = None
    with _meta.scan_once():
        for area in areas:
            base = _resolve_area_dir(root, area)
            if not base.is_dir():
                continue
            if by_path is None:
                try:
                    by_path = _cached_states_by_path(root)
                except Exception:
                    by_path = {}
            for disp in DISPOSITION_DIRS:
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
                            st = _resolve_companion_state(f, text)
                            if st is None:
                                st = _meta.read_text(text, record_type="ipd")
                        except OSError:
                            st = None
                    status = _status_from_state(st) if st is not None else None
                    if st is not None:
                        set_id, order = _set_order_from_state(st)
                        if not from_cache and set_id is None and order is None:
                            set_id, order = read_set(f)
                    else:
                        set_id, order = read_set(f)
                    records.append(PlanRecord(f, area, disp, status, set_id, order))
    return records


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
