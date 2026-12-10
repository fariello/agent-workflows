"""Release records (ship-gate anchors, awrelease). A release record is a thin `.release.md` file
under `.aw/records/releases/` naming a planned release + its status; items gate it via `Blocks-Release`
(awrelease Order 02). This module creates + validates release records. Pure (returns paths/Drift).

IPD 31sem-gud71 added the `aw releases` OWNER VERB layer on top of that core: the `ReleaseRecord` reader
(`list_releases`/`get_release`), the blocker query (`get_release_blockers`, which DELEGATES to
`attention.release_blockers` rather than re-walking `- Blocks-Release:` a second time), and the three
command runners (`run_list`/`run_show`/`run_new`). There is deliberately NO `run_check`: `aw check
releases` already validates release records through `check_engine` -> `validate_release`, and a second
validation entry point would duplicate a canonical path.
"""

from __future__ import annotations

import re
import sys
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, NamedTuple, Optional, Tuple

from agent_workflows import artifact_core as _core
from agent_workflows import attention_contract as A
from agent_workflows import ipd_schema as _schema
from agent_workflows import layout
from agent_workflows.project_context import project_records_dir

RELEASE_STATUSES = ("planned", "blocked", "shipped")

SENTINEL_RESOLVED = "resolved"
SENTINEL_ABSENT = "absent"
SENTINEL_AMBIGUOUS = "ambiguous"

RELEASE_SENTINEL_ABSENT_RULE = "check.release-sentinel-absent"
RELEASE_SENTINEL_AMBIGUOUS_RULE = "check.release-sentinel-ambiguous"


class ReleaseResolution(NamedTuple):
    """Result of resolve_release_outcome: outcome enum + candidate paths."""

    outcome: str
    paths: List[Path]


class _ReleaseFields(NamedTuple):
    """A release record's `- Id:`, `- Status:`, `- Version:` and `- Summary:` values, or None each."""

    id6: Optional[str]
    status: Optional[str]
    version: Optional[str]
    summary: Optional[str]


def _single_token(value: Any) -> Optional[str]:
    s = str(value).strip() if value is not None else ""
    return s if (s and len(s.split()) == 1) else None


def _read_release_fields(text: str) -> _ReleaseFields:
    """Read a release record's metadata through `artifact_meta.read_text` (metastore `46fob-kek31`).

    Id must be an id6; Status and Version must be one token, case preserved, so a bad status is
    still reported as written. A release's Summary lives either as a `- Summary:` bullet or as a
    `## Summary` prose section (the shape the hand-authored 2.0.0 record uses); this reads only the
    bullet, and `parse_release` falls back to `_summary_section`.
    """
    from agent_workflows import artifact_meta as _meta

    fields = _meta.read_text(text, record_type="release").fields or {}
    raw_id = fields.get("id")
    id6 = str(raw_id).strip(" \t") if raw_id is not None else ""
    summary = fields.get("summary")
    return _ReleaseFields(
        id6=id6 if _core.is_valid_artifact_id(id6) else None,
        status=_single_token(fields.get("status")),
        version=_single_token(fields.get("version")),
        summary=str(summary).strip() if summary is not None else None,
    )


def _resolve_release_roots(
    path: Path, *, repo_root: Optional[Path] = None
) -> Tuple[Optional[Path], Optional[Path]]:
    """Return ``(records_root, owner_repo_root)`` for a release record path.

    Infers ``records_root`` from ``path.parent.parent`` when ``path.parent.name == "releases"``
    (or walking up to a ``releases`` ancestor), falling back to ``project_records_dir(repo_root)``
    or ``project_context.record_owner_root(path)``.
    """
    from agent_workflows import project_context as _proj_ctx

    p = Path(path)
    if not p.is_absolute() and repo_root is not None:
        p = Path(repo_root) / p

    records_root: Optional[Path] = None
    if p.parent.name == "releases":
        records_root = p.parent.parent
    else:
        for parent in p.parents:
            if parent.name == "releases":
                records_root = parent.parent
                break
    if records_root is None and repo_root is not None:
        records_root = project_records_dir(Path(repo_root).resolve())

    owner: Optional[Path] = Path(repo_root).resolve() if repo_root is not None else None
    if owner is None:
        try:
            owner = _proj_ctx.record_owner_root(p.resolve())
        except OSError:
            owner = _proj_ctx.record_owner_root(p)
    if owner is None and records_root is not None:
        try:
            rr = records_root.resolve()
        except OSError:
            rr = records_root
        if rr.name == "records" and rr.parent.name == ".aw":
            owner = rr.parent.parent
        elif rr.name == ".agents":
            owner = rr.parent
        else:
            owner = rr
    if records_root is None and owner is not None:
        records_root = project_records_dir(owner)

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


def _release_fields_from_state(state: Any) -> _ReleaseFields:
    """Build ``_ReleaseFields`` from an ``artifact_meta.State``."""
    fields = getattr(state, "fields", None) or {}
    raw_id = getattr(state, "id6", None) or fields.get("id")
    id6_raw = str(raw_id).strip(" \t") if raw_id is not None else ""
    raw_summary = fields.get("summary")
    if raw_summary is None or not str(raw_summary).strip():
        raw_summary = getattr(state, "short_description", None) or fields.get(
            "short_description"
        )
    summary_str = (
        str(raw_summary).strip()
        if raw_summary is not None and str(raw_summary).strip()
        else None
    )
    return _ReleaseFields(
        id6=id6_raw if _core.is_valid_artifact_id(id6_raw) else None,
        status=_single_token(getattr(state, "status", None) or fields.get("status")),
        version=_single_token(fields.get("version")),
        summary=summary_str,
    )


def _format_log_history(events: List[Dict[str, Any]]) -> Tuple[str, ...]:
    """Render ordered ``artifact_meta`` log events into human-readable history lines."""
    lines: List[str] = []
    for ev in events:
        if not isinstance(ev, dict):
            continue
        day = str(ev.get("at") or "")[:10]
        op = str(ev.get("op") or "").strip()
        if op == "transition":
            label = str(ev.get("to") or op)
        elif op == "create":
            ev_fields = ev.get("fields") or {}
            label = (
                str(
                    ev_fields.get("status")
                    if isinstance(ev_fields, dict)
                    else "created"
                )
                or "created"
            )
        else:
            label = op or "event"
        actor_obj = ev.get("actor")
        actor = ""
        if isinstance(actor_obj, dict):
            actor = str(actor_obj.get("tool") or actor_obj.get("id") or "").strip()
        if not actor:
            actor = str(ev.get("actor_id") or "").strip()
        msg = str(ev.get("message") or "").strip()
        head = f"{day} {label}".strip() if day else label
        if actor:
            head = f"{head} ({actor})"
        if msg:
            head = f"{head}: {msg}"
        if head:
            lines.append(head)
    return tuple(lines)


def _read_release_state(
    path: Path,
    text: str,
    *,
    repo_root: Optional[Path] = None,
) -> Tuple[Any, Optional[List[Dict[str, Any]]], Optional[str]]:
    """Load a release record's ``(state, events, log_error)`` from its companion log if present.

    Lets ``MetadataSchemaError`` propagate untouched (spec 45xew-rij49 AC-11) and returns
    ``(None, None, <error>)`` on corrupt-log ``ValueError`` so validators fail closed.
    Returns ``(None, None, None)`` when no companion ``meta/<id6>.jsonl`` exists.
    """
    from agent_workflows import artifact_meta as _meta

    id6 = _meta.read_mirror_id6(text)
    if id6 and _core.is_valid_artifact_id(id6):
        records_root, owner = _resolve_release_roots(path, repo_root=repo_root)
        if records_root is not None:
            log_path = records_root / "meta" / f"{id6}.jsonl"
            if log_path.is_file():
                ctx = _records_context(records_root, owner)
                try:
                    with _meta.ephemeral_if_uninitialized():
                        st = _meta.read(id6, project_context=ctx)
                        events = _meta.history(id6, project_context=ctx)
                    return st, events, None
                except ValueError as exc:
                    return None, None, str(exc)
    return None, None, None


def _read_release_fields_for_path(
    path: Path, text: str, *, repo_root: Optional[Path] = None
) -> _ReleaseFields:
    """Read a release record's fields log-first with legacy bullet fallback."""
    st, _events, log_error = _read_release_state(path, text, repo_root=repo_root)
    if log_error is None and st is not None:
        return _release_fields_from_state(st)
    return _read_release_fields(text)


def _artifact_state_map(repo_root: Path) -> Dict[Path, Any]:
    """Query all valid artifact states (with fields) under ``repo_root`` keyed by resolved Path."""
    from agent_workflows import artifact_meta as _meta

    root = Path(repo_root).resolve()
    ctx = _meta.legacy_context(root)
    records_root = Path(ctx.logical_roots["records"])
    scan_repo = _meta._scan_repo_root(ctx, records_root)
    state_map: Dict[Path, Any] = {}
    try:
        rows = _meta.query(project_context=ctx, include_fields=True).rows
    except ValueError:
        rows = []
    for row in rows:
        if not row.path:
            continue
        try:
            abs_p = _meta.source_path(row.path, records_root, scan_repo).resolve()
        except (ValueError, OSError):
            continue
        state_map[abs_p] = row
    return state_map


def _companion_records_root_for_path(path: Path, repo_root: Path) -> Path:
    """Derive the records root (``.aw/records`` or ``.agents``) owning ``path``."""
    try:
        resolved = path.resolve()
    except OSError:
        resolved = path
    for parent in resolved.parents:
        if parent.name == "records" and parent.parent.name == ".aw":
            return parent
        if parent.name == ".agents":
            return parent
    return project_records_dir(Path(repo_root).resolve())


def _read_artifact_state_for_path(
    path: Path,
    text: str,
    repo_root: Path,
    state_map: Dict[Path, Any],
) -> Tuple[Any, bool]:
    """Return ``(state, is_log_backed)`` for an arbitrary record file (backlog/spec/plan)."""
    from agent_workflows import artifact_meta as _meta

    try:
        key = path.resolve()
    except OSError:
        key = path
    cached = state_map.get(key)
    if cached is not None:
        is_log = bool(
            getattr(cached, "created_at", None)
            or getattr(cached, "updated_at", None)
            or getattr(cached, "last_seq", 0) > 0
        )
        if is_log:
            return cached, True

    id6 = _meta.read_mirror_id6(text)
    if id6 and _core.is_valid_artifact_id(id6):
        rr = _companion_records_root_for_path(path, repo_root)
        log_path = rr / "meta" / f"{id6}.jsonl"
        if log_path.is_file():
            ctx = _records_context(rr, Path(repo_root).resolve())
            try:
                st = _meta.read(id6, project_context=ctx)
                return st, True
            except ValueError:
                return None, False
    return None, False


def _releases_dir(repo_root: Path) -> Path:
    return project_records_dir(Path(repo_root).resolve()) / "releases"


def _existing_ids(repo_root: Path) -> set:
    from agent_workflows import artifact_meta as _meta

    repo_root = Path(repo_root)
    ids: set = set()
    d = _releases_dir(repo_root)
    if d.is_dir():
        with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
            for p in d.rglob("*.release.md"):
                try:
                    txt = p.read_text(encoding="utf-8")
                except OSError:
                    continue
                id6 = _read_release_fields_for_path(p, txt, repo_root=repo_root).id6
                if id6:
                    ids.add(id6)
    return ids


def _create_release_preview(
    repo_root: Path,
    version: str,
    summary: str,
    *,
    status: str = "planned",
    set_id: Optional[str] = None,
    dry_run: bool = True,
) -> Dict[str, Any]:
    """Render (and write when ``dry_run=False``) a new release record via ``artifact_meta.create``."""
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import artifact_naming as _naming
    from agent_workflows import config as _config

    repo_root = Path(repo_root)
    if status not in RELEASE_STATUSES:
        raise ValueError(
            f"release status must be one of {RELEASE_STATUSES}, got {status!r}"
        )

    explicit_set: Optional[str] = None
    if set_id is not None and set_id != "":
        set_err, set_warn = _config.validate_setid_for_authoring(
            repo_root, set_id, verb="aw releases new"
        )
        if set_err:
            raise ValueError(set_err)
        if set_warn:
            sys.stderr.write(f"note: {set_warn}\n")
        explicit_set = set_id

    existing_ids = _existing_ids(repo_root)
    forbidden_ids = set(existing_ids) | _core.global_artifact_ids(repo_root)
    alloc_existing = set(existing_ids)
    if explicit_set is not None:
        alloc_existing.add(explicit_set)

    slug = _core.kebab(version) or "release"
    today = date.today().strftime("%Y%m%d")
    body = f"# Release: {version}\n\n## Summary\n\n{summary}\n"
    ctx = _meta.legacy_context(repo_root)

    def _create(allocated_id: str) -> Dict[str, Any]:
        if explicit_set is not None:
            resolved_set = explicit_set
        else:
            resolved_set = _naming.derive_mnemonic_set_id(
                version,
                default="release",
                forbidden_ids=forbidden_ids | {allocated_id},
            )
        name = _naming.build_clustered_name(
            date=today,
            set_id=resolved_set,
            order=1,
            id6=allocated_id,
            slug=slug,
            artifact_type="release",
        )
        release_fields: Dict[str, Any] = {
            "status": status,
            "title": f"Release: {version}",
            "set": resolved_set,
            "order": 1,
            "version": version,
        }
        if summary and summary.strip():
            release_fields["short_description"] = summary
        return _meta.create(
            allocated_id,
            "release",
            release_fields,
            body,
            destination=f"releases/{name}",
            dry_run=dry_run,
            project_context=ctx,
            actor={"tool": "aw releases"},
            message=summary,
        )

    allocated_id, preview = _core.allocate_and_create(
        repo_root,
        _create,
        existing=alloc_existing,
        dry_run=dry_run,
    )
    if dry_run:
        preview = _create(allocated_id)
    assert isinstance(preview, dict)
    return preview


def _create_release_via_meta(
    repo_root: Path,
    version: str,
    summary: str,
    *,
    status: str = "planned",
    set_id: Optional[str] = None,
    dry_run: bool = True,
) -> Tuple[Path, str]:
    """Render (and write when ``dry_run=False``) a new release record via ``artifact_meta.create``."""
    preview = _create_release_preview(
        repo_root, version, summary, status=status, set_id=set_id, dry_run=dry_run
    )
    return Path(preview["destination"]), preview["text"]


def plan_release(
    repo_root: Path,
    version: str,
    summary: str,
    status: str = "planned",
    *,
    set_id: Optional[str] = None,
) -> Tuple[Path, str]:
    """Compute (path, text) for a NEW conformant release record WITHOUT touching the filesystem.

    Factored out of `create_release` (IPD 31sem-gud71 E-02) so `aw releases new` can PREVIEW the exact
    bytes it would write without a second renderer that could drift from the real one. `create_release`
    is this function plus the write, so the previewed text is by construction the written text."""
    return _create_release_via_meta(
        repo_root, version, summary, status=status, set_id=set_id, dry_run=True
    )


def create_release(
    repo_root: Path,
    version: str,
    summary: str,
    status: str = "planned",
    *,
    set_id: Optional[str] = None,
) -> Path:
    """Create a conformant `<YYYYMMDD>-<setid>-01-<id>-<slug>.release.md` with a letter-first
    mnemonic `<setid>` and return its path. Status defaults to 'planned'."""
    dest, _ = _create_release_via_meta(
        repo_root, version, summary, status=status, set_id=set_id, dry_run=False
    )
    return dest


def _validate_release_fields(
    loc: str, rf: _ReleaseFields, text: Optional[str]
) -> List[_core.Drift]:
    """Validate release field invariants shared by log-backed and legacy release records."""
    drift: List[_core.Drift] = []
    if not rf.id6:
        drift.append(_core.Drift(loc, "release.id-missing", "no valid `- Id:` (id6)"))
    if rf.status is None:
        drift.append(_core.Drift(loc, "release.status-missing", "no `- Status:`"))
    elif rf.status not in RELEASE_STATUSES:
        drift.append(
            _core.Drift(
                loc,
                "release.status-invalid",
                f"status {rf.status!r} not in {RELEASE_STATUSES}",
            )
        )
    if rf.version is None:
        drift.append(_core.Drift(loc, "release.version-missing", "no `- Version:`"))

    bullet_summary = rf.summary
    if bullet_summary:
        if not A.is_safe_descriptive(bullet_summary):
            drift.append(
                _core.Drift(
                    loc,
                    "attention.unsafe-field",
                    "Summary bullet is over-length or has control chars/newlines",
                )
            )
    elif text is not None:
        prose_summary = _summary_section(text)
        if prose_summary and A._CONTROL_CHAR_RE.search(prose_summary):
            drift.append(
                _core.Drift(
                    loc,
                    "attention.unsafe-field",
                    "Summary prose contains control characters",
                )
            )

    return drift


def validate_release_state(
    path: Path, state: Any, *, text: Optional[str] = None
) -> List[_core.Drift]:
    """Validate a log-backed release record from ``artifact_meta.State``.

    When ``text`` starts with a YAML mirror (``---``), parses it via
    ``artifact_meta.parse_artifact_mirror`` and emits ``release.id-missing`` or
    ``release.status-invalid`` if the mirror is malformed or contradicts ``state``.
    """
    from agent_workflows import artifact_meta as _meta

    loc = str(path)
    drift: List[_core.Drift] = []
    rf = _release_fields_from_state(state)

    if text is not None:
        stripped = text.lstrip("\ufeff")
        if stripped.startswith("---"):
            try:
                mirror = _meta.parse_artifact_mirror(stripped)
            except ValueError as exc:
                drift.append(
                    _core.Drift(
                        loc,
                        "release.id-missing",
                        f"malformed YAML mirror: {exc}",
                    )
                )
            else:
                mirror_id = mirror.get("id")
                if rf.id6 and mirror_id != rf.id6:
                    drift.append(
                        _core.Drift(
                            loc,
                            "release.id-missing",
                            f"YAML mirror id {mirror_id!r} != metadata log id {rf.id6!r}",
                        )
                    )
                mirror_status = mirror.get("status")
                if rf.status and mirror_status != rf.status:
                    drift.append(
                        _core.Drift(
                            loc,
                            "release.status-invalid",
                            f"YAML mirror status {mirror_status!r} != metadata log status {rf.status!r}",
                        )
                    )

    drift.extend(_validate_release_fields(loc, rf, text))
    return drift


def validate_release(
    path: Path,
    text: str,
    *,
    state: Any = None,
    repo_root: Optional[Path] = None,
) -> List[_core.Drift]:
    """Validate a release record's metadata (log-backed or legacy front-matter). Returns Drift
    for a bad status, missing Version, invalid/missing id6, or corrupt companion log."""
    loc = str(path)
    if state is not None:
        return validate_release_state(path, state, text=text)

    resolved_state, _events, log_error = _read_release_state(
        path, text, repo_root=repo_root
    )
    if log_error is not None:
        return [
            _core.Drift(
                loc,
                "release.id-missing",
                f"corrupt/invalid metadata log: {log_error}",
            )
        ]
    if resolved_state is not None:
        return validate_release_state(path, resolved_state, text=text)

    rf = _read_release_fields(text)
    return _validate_release_fields(loc, rf, text)


def resolve_release_outcome(repo_root: Path, value: str) -> ReleaseResolution:
    """Resolve a Blocks-Release value to an outcome enum and candidate paths.

    Distinguishes three sentinel outcomes:
      * SENTINEL_RESOLVED: exactly one candidate matched
      * SENTINEL_ABSENT: zero candidates matched
      * SENTINEL_AMBIGUOUS: two or more candidates matched
    """
    from agent_workflows import artifact_meta as _meta

    repo_root = Path(repo_root)
    d = _releases_dir(repo_root)
    if not d.is_dir():
        return ReleaseResolution(SENTINEL_ABSENT, [])
    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        if value == "next":
            planned = []
            for p in sorted(d.rglob("*.release.md")):
                try:
                    txt = p.read_text(encoding="utf-8")
                except OSError:
                    continue
                if (
                    _read_release_fields_for_path(p, txt, repo_root=repo_root).status
                    == "planned"
                ):
                    planned.append(p)
            if len(planned) == 1:
                return ReleaseResolution(SENTINEL_RESOLVED, planned)
            if len(planned) == 0:
                return ReleaseResolution(SENTINEL_ABSENT, [])
            return ReleaseResolution(SENTINEL_AMBIGUOUS, planned)
        if _core.is_valid_artifact_id(value):
            matches = []
            for p in sorted(d.rglob("*.release.md")):
                try:
                    txt = p.read_text(encoding="utf-8")
                except OSError:
                    continue
                if (
                    _read_release_fields_for_path(p, txt, repo_root=repo_root).id6
                    == value
                ):
                    matches.append(p)
            if len(matches) == 1:
                return ReleaseResolution(SENTINEL_RESOLVED, matches)
            if len(matches) > 1:
                return ReleaseResolution(SENTINEL_AMBIGUOUS, matches)
        val_clean = value.lstrip("v")
        matching_ver = []
        for p in sorted(d.rglob("*.release.md")):
            try:
                txt = p.read_text(encoding="utf-8")
            except OSError:
                continue
            ver = _read_release_fields_for_path(p, txt, repo_root=repo_root).version
            if ver and (ver == value or ver.lstrip("v") == val_clean):
                matching_ver.append(p)
        if len(matching_ver) == 1:
            return ReleaseResolution(SENTINEL_RESOLVED, matching_ver)
        if len(matching_ver) > 1:
            return ReleaseResolution(SENTINEL_AMBIGUOUS, matching_ver)
        return ReleaseResolution(SENTINEL_ABSENT, [])


def resolve_release(repo_root: Path, value: str) -> Optional[Path]:
    """Resolve a Blocks-Release value to a release record path: a release id6, or the literal `next`
    (the single release whose Status is 'planned'). Returns None if unresolved (incl. zero/many
    planned releases for `next`). Thin wrapper over resolve_release_outcome."""
    res = resolve_release_outcome(repo_root, value)
    if res.outcome == SENTINEL_RESOLVED and len(res.paths) == 1:
        return res.paths[0]
    return None


def describe_planned_release(repo_root: Path) -> Optional[Tuple[str, str]]:
    """Return (id6, version) of THE single planned release, or None if there is not
    exactly one. Used to name the release in surfacing UI (attention/status) so the
    thing that `Blocks-Release: next` gates is visible, not just a blocker count."""
    from agent_workflows import artifact_meta as _meta

    repo_root = Path(repo_root)
    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        p = resolve_release(repo_root, "next")
        if p is None:
            return None
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            return None
        rf = _read_release_fields_for_path(p, text, repo_root=repo_root)
        return (rf.id6 or "?", rf.version or "?")


class ActiveRelease(NamedTuple):
    """The single planned ('active') release, as id6 + version + record path."""

    id6: str
    version: str
    path: Path


def load_active_release(repo_root: Path) -> Optional[ActiveRelease]:
    """Return the single planned release as an ActiveRelease (id6/version/path), or
    None if there is not exactly one. Used by `aw doctor` to name the release line."""
    p = resolve_release(repo_root, "next")
    if p is None:
        return None
    desc = describe_planned_release(repo_root)
    if desc is None:
        return None
    return ActiveRelease(id6=desc[0], version=desc[1], path=p)


# ======================================================================================
# IPD 31sem-gud71 E-01: release query / listing primitives backing the `aw releases` owner verb.
#
# These are READERS over the same `.release.md` files `create_release` writes and `resolve_release`
# resolves. They add NO second source of truth: `get_release` delegates the `next` sentinel to
# `resolve_release`, and `get_release_blockers` delegates the blocker set to
# `attention.release_blockers` (the function `aw attention` and `aw doctor` already consume), so the
# owner verb and the board can never disagree about what gates a release.
# ======================================================================================


class ReleaseRecord(NamedTuple):
    """One release record, read from its `.release.md` file.

    `summary` is the `- Summary:` bullet when present, else the first paragraph of a `## Summary`
    prose section (both shapes exist in the wild). `history` is the `## Workflow history` bullet
    lines, oldest-first as written. Fields are best-effort: a malformed record still yields a
    ReleaseRecord (with `None`/empty fields) so listing never hides a file - `aw check releases` is
    the validator that fails closed on it.
    """

    id6: Optional[str]
    version: Optional[str]
    status: Optional[str]
    summary: Optional[str]
    path: Path
    history: Tuple[str, ...] = ()


def _summary_section(text: str) -> Optional[str]:
    """The first nonempty paragraph under a `## Summary` heading, collapsed to one line."""
    m = re.search(r"(?m)^##[ \t]+Summary[ \t]*$", text)
    if m is None:
        return None
    rest = text[m.end() :]
    out: List[str] = []
    for line in rest.split("\n"):
        if line.startswith("#"):
            break
        if not line.strip():
            if out:
                break
            continue
        out.append(line.strip())
    joined = " ".join(out).strip()
    return joined or None


def parse_release(
    path: Path,
    text: str,
    *,
    state: Any = None,
    repo_root: Optional[Path] = None,
    history_events: Optional[List[Dict[str, Any]]] = None,
) -> ReleaseRecord:
    """Parse one release record into a ReleaseRecord (log-first with legacy fallback; never raises on bad content)."""
    from agent_workflows import artifact_meta as _meta

    if state is not None:
        rf = _release_fields_from_state(state)
        summary = rf.summary or _summary_section(text)
        if history_events is not None:
            history = _format_log_history(history_events)
        else:
            history = tuple(
                line.lstrip()[2:].strip()
                for _lineno, line in _meta.history_section_lines(text)
            )
        return ReleaseRecord(
            id6=rf.id6,
            version=rf.version,
            status=rf.status,
            summary=summary or None,
            path=Path(path),
            history=history,
        )

    resolved_state, log_events, log_error = _read_release_state(
        path, text, repo_root=repo_root
    )
    if log_error is None and resolved_state is not None:
        rf = _release_fields_from_state(resolved_state)
        summary = rf.summary or _summary_section(text)
        history = _format_log_history(log_events or [])
        return ReleaseRecord(
            id6=rf.id6,
            version=rf.version,
            status=rf.status,
            summary=summary or None,
            path=Path(path),
            history=history,
        )

    rf = _read_release_fields(text)
    summary = rf.summary
    if not summary:
        summary = _summary_section(text)
    history = tuple(
        line.lstrip()[2:].strip() for _lineno, line in _meta.history_section_lines(text)
    )
    return ReleaseRecord(
        id6=rf.id6,
        version=rf.version,
        status=rf.status,
        summary=summary or None,
        path=Path(path),
        history=history,
    )


def list_releases(repo_root: Path) -> List[ReleaseRecord]:
    """Every `.release.md` record under `.aw/records/releases/`, as ReleaseRecords sorted by path.

    Uses the SAME discovery glob as `resolve_release`/`_existing_ids` (`rglob("*.release.md")` under
    `_releases_dir`), so the listing and the resolver see exactly one set of files. Unreadable files
    are skipped (a listing must not blow up on an I/O error)."""
    from agent_workflows import artifact_meta as _meta

    repo_root = Path(repo_root)
    d = _releases_dir(repo_root)
    if not d.is_dir():
        return []
    out: List[ReleaseRecord] = []
    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        for p in sorted(d.rglob("*.release.md")):
            try:
                text = p.read_text(encoding="utf-8")
            except OSError:
                continue
            out.append(parse_release(p, text, repo_root=repo_root))
    return out


def get_release(repo_root: Path, selector: str) -> Optional[ReleaseRecord]:
    """Resolve one release by id6, exact version string, filename (or stem), or the `next` sentinel.

    The `next` sentinel and the id6 lookup are DELEGATED to `resolve_release` (the single resolver
    `Blocks-Release` values already go through), so `aw releases show next` and
    `Blocks-Release: next` can never point at different records. Version/filename matching is the
    only additional lookup this verb adds, and it is applied after the canonical resolver misses.
    Returns None when the selector resolves to nothing (incl. an ambiguous `next`)."""
    from agent_workflows import artifact_meta as _meta

    repo_root = Path(repo_root)
    selector = (selector or "").strip()
    if not selector:
        return None
    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        # 1. Canonical resolver first (handles `next` + id6).
        p = resolve_release(repo_root, selector)
        if p is not None:
            try:
                return parse_release(
                    p, p.read_text(encoding="utf-8"), repo_root=repo_root
                )
            except OSError:
                return None
        # 2. Version string / filename / stem (the verb's own convenience selectors).
        records = list_releases(repo_root)
        for rec in records:
            if rec.version and (
                rec.version == selector
                or rec.version.lstrip("v") == selector.lstrip("v")
            ):
                return rec
        for rec in records:
            name = rec.path.name
            if selector in (name, name[: -len(".release.md")]):
                return rec
        return None


def get_release_blockers(repo_root: Path, selector: str) -> List[Dict[str, Any]]:
    """The LIVE items gating the release named by `selector`, as plain dicts.

    REUSES `attention.scan` + `attention.release_blockers` verbatim: this function does NOT
    re-implement a `- Blocks-Release:` walk, because a second scan could drift from the answer
    `aw attention` and `aw doctor` give. It only (a) resolves `selector` to a release, and (b) keeps
    the blockers whose own `Blocks-Release` value points at THAT release (its id6, or `next` when the
    release is the single planned one). Returns [] when the release does not resolve.

    Each dict carries `id`, `path`, `tree`, `native_status`, `attention_class`, `priority`, and
    `blocks_release` (the raw declared value), which is what the human/JSON/agent views render."""
    repo_root = Path(repo_root)
    rec = get_release(repo_root, selector)
    if rec is None:
        return []
    from agent_workflows import attention as _attention

    items, _drift = _attention.scan(repo_root)
    blockers = _attention.release_blockers(items, repo_root)
    # `next` is a legitimate alias for THIS release only when this release is the single planned one.
    planned = resolve_release(repo_root, "next")
    next_is_this = planned is not None and Path(planned) == Path(rec.path)
    accepted = {rec.id6} if rec.id6 else set()
    if rec.version:
        accepted.add(rec.version)
        accepted.add(f"v{rec.version}")
        accepted.add(rec.version.lstrip("v"))
    if next_is_this:
        accepted.add("next")
    out: List[Dict[str, Any]] = []
    for it in blockers:
        declared = it.blocks_release
        if declared is None:
            # The Item reader does not populate `blocks_release` for every tree; fall back to the
            # file the shared scan already validated (same paths `release_blockers` probed).
            declared = _declared_blocks_release(repo_root, it.path)
        if declared is None:
            continue
        if next_is_this:
            pass
        elif declared not in accepted and declared.lstrip("v") not in accepted:
            continue
        out.append(
            {
                "id": it.id,
                "path": it.path,
                "tree": it.tree,
                "native_status": it.native_status,
                "attention_class": it.attention_class,
                "priority": it.priority,
                "blocks_release": declared,
            }
        )
    return out


def _declared_blocks_release(repo_root: Path, rel_path: str) -> Optional[str]:
    """Read an item's own `blocks_release` value from companion log or disk, trying the same two
    bases `attention.release_blockers` probes (repo-relative, then `.aw/records/`-relative)."""
    from agent_workflows import artifact_meta as _meta

    root = Path(repo_root)
    with _meta.ephemeral_if_uninitialized():
        for base in (
            root / rel_path,
            project_records_dir(root) / rel_path,
        ):
            try:
                if not base.is_file():
                    continue
                text = base.read_text(encoding="utf-8")
                id6 = _meta.read_mirror_id6(text)
                if id6 and _core.is_valid_artifact_id(id6):
                    rr = _companion_records_root_for_path(base, root)
                    log_path = rr / "meta" / f"{id6}.jsonl"
                    if log_path.is_file():
                        ctx = _records_context(rr, root.resolve())
                        try:
                            st = _meta.read(id6, project_context=ctx)
                        except ValueError:
                            st = None
                        if st is not None:
                            v = (st.fields or {}).get("blocks_release")
                            return str(v).strip() if v and str(v).strip() else None
                if ".research" in base.name or "/research/" in str(base):
                    if not text.startswith("---"):
                        return None
                    v = _meta.read_text(text, record_type="research").fields.get(
                        "blocks_release"
                    )
                    return str(v).strip() if v else None
                br = _meta.read_loose_blocks_release(text)
                if br is not None:
                    return br
            except OSError:
                continue
    return None


# ======================================================================================
# setidhard Order 39rez-moq17 (spec 77sin-div76 G3/G5, carried forward by spec 53kus-woy60 Section 2): the
# `Graduated-To` FORWARD graduation link and its reader.
#
# THE FIELD IS MULTI-VALUED, AND THAT IS THE ONE STRUCTURAL DIFFERENCE FROM ITS BACK-LINK TWIN.
# `- From-Backlog:` names exactly ONE source id6 per artifact; `- Graduated-To:` names the plan Set
# (or Sets) a source became, and a source may graduate more than once over its life (a spec may spawn
# several plan Sets; a re-graduation adds an entry). Hence `<setid>[, <setid>...]`.
#
# DO NOT READ IT AS A SINGLE TOKEN, AND THE FAILURE IS TOTAL RATHER THAN PARTIAL. A single-token
# reader (`(\S+)\s*$`) on the line `- Graduated-To: first, second` matches NOTHING, because `\S+`
# cannot span the space and the `$` anchor then fails, so it reports a two-entry field as ABSENT and
# the file as CLEAN. On the no-space form `first,second` it captures the single junk token
# `first,second`, which resolves to no Set. `parse_graduated_to` therefore reads the WHOLE value
# through `artifact_meta.read_text` (metastore `46fob-kek31`) and splits it on commas.
#
# THE ASYMMETRY WITH THE BACK-LINK IS DELIBERATE (spec 77sin-div76 G4): the back-link is by id6 because a
# child points at exactly ONE source item; the forward link is by SETID because a source points at the
# whole generated Set (orchestrator plus children). Do NOT "harmonize" the two onto one shape; making
# the forward link an id6 would lose the Set.
# ======================================================================================


def parse_graduated_to(text: str) -> List[str]:
    """Return the `- Graduated-To:` setids as an ORDERED list, or `[]` when the field is absent.

    setidhard Order 39rez-moq17 E-01. Splits the whole value on commas and strips surrounding whitespace,
    so both `a, b` and `a,b` parse to `['a', 'b']`. ORDER IS PRESERVED as written, because the list is
    a history ("what this source became, in the order it became it") and re-sorting it would destroy
    that reading.

    TWO AUTHOR-ERROR CASES ARE DECIDED HERE RATHER THAN LEFT TO FALL OUT, because silently tolerating
    either makes the field untrustworthy:

    * AN EMPTY FIELD IS TREATED AS ABSENT. `- Graduated-To:` with no value (or only whitespace or only
      commas) returns `[]`, exactly as a missing line does. It asserts nothing, so there is nothing to
      resolve and nothing to report; `aw check` says nothing about it. This matches how every sibling
      single-valued link field behaves when its value is missing (the `\\S+`-anchored patterns simply do
      not match), so an author deleting a value gets the same silence on every field.
    * A DUPLICATE ENTRY IS A FINDING, NOT A SILENT DEDUPE. This reader RETURNS duplicates as written
      (so the caller can see them at all); `check_graduated_to` reports them as
      `check.graduated-to-repeated`. Deduping here would hide an author error while leaving the
      record saying something it does not mean, and a repeated setid is a real mistake (usually a
      second graduation appended without reading the existing value).

    This reader does NOT validate the token SHAPE and does NOT resolve anything: `check_graduated_to`
    owns malformed-versus-dangling, via the EXISTING `plans.is_set_id_valid` authority.
    """

    from agent_workflows import artifact_meta as _meta

    value = _meta.read_text(_meta.metadata_region(text)).fields.get("graduated_to")
    if not value:
        return []
    return [part.strip() for part in str(value).split(",") if part.strip()]


def canonicalize_graduated_to(
    value: Optional[str],
) -> Tuple[Optional[str], Optional[str]]:
    """Validate + canonicalize a `--graduated-to` flag value. Returns `(canonical, error)`.

    setidhard Order 39rez-moq17 E-04: the SETTER-side guard, so a typo is refused at the point it is typed
    instead of persisted and then reported twice by `aw check` (one clear refusal beats two confusing
    findings). `'-'` passes through as the clear sentinel every sibling primitive accepts. The token
    shape is judged by the EXISTING `plans.is_set_id_valid` authority (lowercase-kebab bounded by
    `plans.MAX_SET_ID_LEN`); this function introduces NO second setid pattern, which is the drift
    GUIDING_PRINCIPLES P8 forbids.

    Canonicalization is whitespace-only: the entries are re-joined as `a, b` (comma AND space) so the
    on-disk form is uniform regardless of how the flag was typed. ORDER IS PRESERVED and DUPLICATES ARE
    NOT DROPPED, matching `parse_graduated_to`'s decided semantics: deduping here would silently
    rewrite what the author asked for, and `aw check` reports the duplicate instead.
    """

    from agent_workflows import plans as _plans

    if value is None:
        return None, None
    raw = value.strip()
    if raw == "-":
        return "-", None
    entries = [part.strip() for part in raw.split(",") if part.strip()]
    if not entries:
        return (
            None,
            "--graduated-to needs at least one setid (pass '-' to clear the field)",
        )
    bad = [e for e in entries if not _plans.is_set_id_valid(e)]
    if bad:
        return None, (
            "--graduated-to takes lowercase-kebab setids of at most "
            f"{_plans.MAX_SET_ID_LEN} characters; malformed: {', '.join(repr(b) for b in bad)}"
        )
    return ", ".join(entries), None


def count_blocks_release_sentinel(repo_root: Path) -> int:
    """Count how many backlog, specs, and plans records carry `blocks_release == 'next'`."""
    from agent_workflows import artifact_meta as _meta

    repo_root = Path(repo_root)
    ignored_dirs = _core.get_ignored_dirs(repo_root)
    records_root = project_records_dir(repo_root)
    count = 0
    seen: set = set()
    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        state_map = _artifact_state_map(repo_root)
        for sub in ("backlog", "specs", "plans"):
            for base in (records_root / sub, repo_root / ".agents" / sub):
                if not base.is_dir() or _core.is_ignored_path(
                    base, repo_root, ignored_dirs
                ):
                    continue
                for p in base.rglob("*.md"):
                    if p.name in layout.RECORD_SCAN_SKIP_NAMES or _core.is_ignored_path(
                        p, repo_root, ignored_dirs
                    ):
                        continue
                    try:
                        rkey = p.resolve()
                    except OSError:
                        rkey = p
                    if rkey in seen:
                        continue
                    seen.add(rkey)
                    try:
                        text = p.read_text(encoding="utf-8")
                    except OSError:
                        continue
                    st, is_log = _read_artifact_state_for_path(
                        p, text, repo_root, state_map
                    )
                    if is_log and st is not None:
                        raw_br = (st.fields or {}).get("blocks_release")
                        br = str(raw_br).strip() if raw_br is not None else None
                    else:
                        br = _meta.read_loose_blocks_release(text)
                    if br and br.strip() == "next":
                        count += 1
    return count


def check_blocks_release(repo_root: Path) -> List[_core.Drift]:
    """Scan backlog + specs + plans items for a `Blocks-Release` value and flag any that does not
    resolve to an existing release record or 'next' (awrelease Order 02; folds into the awcheck
    engine seam). IPD 98koc-jeh15 (OQ-01 option a) added `plans` so a plan carrying a dangling
    `- Blocks-Release:` is validated the same as backlog/specs; `rglob` recurses through the
    disposition subdirs (pending/executed/...). This runs in the full cross-tree sweep (`aw check
    all`), not a type-scoped `aw check plans`.

    Division of labour with the sentinel rules (IPD 87var-far79): an unresolvable sentinel ('next')
    is attributed to the releases tree exactly once, as check.release-sentinel-absent (when zero
    planned releases exist) or check.release-sentinel-ambiguous (when multiple planned releases exist),
    and per-record check.blocks-release-dangling findings are suppressed for records whose value is
    literally 'next'. Records carrying non-'next' values (concrete id6 or version) that do not
    resolve continue to report per-record as check.blocks-release-dangling.
    """
    from agent_workflows import artifact_meta as _meta

    repo_root = Path(repo_root)
    ignored_dirs = _core.get_ignored_dirs(repo_root)
    drift: List[_core.Drift] = []

    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        sentinel_res = resolve_release_outcome(repo_root, "next")
        rel_dir = _releases_dir(repo_root)
        if not rel_dir.is_dir() and (repo_root / ".agents" / "releases").is_dir():
            rel_dir = repo_root / ".agents" / "releases"
        try:
            loc = str(rel_dir.relative_to(repo_root))
        except ValueError:
            loc = ".aw/records/releases"

        has_next_references = False
        records_root = project_records_dir(repo_root)
        state_map = _artifact_state_map(repo_root)
        seen: set = set()

        for sub in ("backlog", "specs", "plans"):
            for base in (records_root / sub, repo_root / ".agents" / sub):
                if not base.is_dir() or _core.is_ignored_path(
                    base, repo_root, ignored_dirs
                ):
                    continue
                for p in base.rglob("*.md"):
                    if p.name in layout.RECORD_SCAN_SKIP_NAMES or _core.is_ignored_path(
                        p, repo_root, ignored_dirs
                    ):
                        continue
                    try:
                        rkey = p.resolve()
                    except OSError:
                        rkey = p
                    if rkey in seen:
                        continue
                    seen.add(rkey)
                    try:
                        text = p.read_text(encoding="utf-8")
                    except OSError:
                        continue
                    st, is_log = _read_artifact_state_for_path(
                        p, text, repo_root, state_map
                    )
                    if is_log and st is not None:
                        raw_br = (st.fields or {}).get("blocks_release")
                        br = str(raw_br).strip() if raw_br is not None else None
                    else:
                        br = _meta.read_loose_blocks_release(text)
                    if not br:
                        continue
                    val = br.strip()
                    if val == "next":
                        has_next_references = True
                        if sentinel_res.outcome != SENTINEL_RESOLVED:
                            # Narrow suppression: root cause reported on releases tree.
                            pass
                        continue
                    if resolve_release(repo_root, val) is None:
                        try:
                            p_loc = str(p.relative_to(repo_root))
                        except ValueError:
                            p_loc = str(p)
                        drift.append(
                            _core.Drift(
                                p_loc,
                                "check.blocks-release-dangling",
                                f"Blocks-Release {val!r} does not resolve to a release record",
                            )
                        )

        if has_next_references:
            if sentinel_res.outcome == SENTINEL_ABSENT:
                drift.append(
                    _core.Drift(
                        loc,
                        RELEASE_SENTINEL_ABSENT_RULE,
                        "release sentinel 'next' does not resolve: no planned release record in releases tree",
                    )
                )
            elif sentinel_res.outcome == SENTINEL_AMBIGUOUS:
                names = ", ".join(p.name for p in sorted(sentinel_res.paths))
                drift.append(
                    _core.Drift(
                        loc,
                        RELEASE_SENTINEL_AMBIGUOUS_RULE,
                        f"release sentinel 'next' is ambiguous: multiple planned release records ({names})",
                    )
                )

    return drift


FROM_BACKLOG_DANGLING_RULE = "check.from-backlog-dangling"
FROM_BACKLOG_MALFORMED_RULE = "check.from-backlog-malformed"


def check_from_backlog(repo_root: Path) -> List[_core.Drift]:
    """Scan plans (and, symmetrically, specs/backlog) for a `From-Backlog` value and flag any that
    is malformed (`check.from-backlog-malformed`, fbcardinal 88raj-fiy50 / multifrombk 34yew-cit60)
    or does not resolve to an existing backlog item id6 (`check.from-backlog-dangling`, bklggrad
    70jiq-dep36). Folds into the awcheck cross-tree sweep the same way `check_blocks_release` does.
    The graduation link's primary home is the plan; the scan tolerates it anywhere for symmetry.
    `rglob` recurses the disposition subdirs (pending/executed/...).

    SHAPE AND RESOLUTION ARE SEPARATE FINDINGS: a malformed value (such as an empty comma segment,
    an invalid artifact ID token, or a duplicate ID within the declaration) is flagged by
    `check.from-backlog-malformed` on shape alone without consulting the backlog corpus, keeping it
    corpus-independent. Every ID in a usable single-ID or comma-separated multi-ID declaration is
    checked for resolution against `existing_backlog_ids`, emitting one
    `check.from-backlog-dangling` finding per unresolved ID.

    ITS FORWARD MIRROR IS `check_graduated_to` BELOW (setidhard Order 39rez-moq17), which validates the
    OTHER direction of the same graduation: this function asks "does the source this artifact claims to
    come from exist?", and that one asks "do the plan Sets this source claims to have become exist?".
    Read them together; they share this traversal, this skip list, and the once-per-full-sweep seam in
    `check_engine.check_types`.

    THE TWO BACK-LINK TWINS DISAGREE ON FAIL-SAFETY, AND THIS ONE IS THE LESS SAFE. Measured on a
    scratch repo carrying a plan with both links and NEITHER a backlog nor a specs tree: the spec-side
    `check_engine.check_from_spec_dangling` returned 0 findings (it bails out when its known-id set is
    empty, because "we cannot distinguish a dangling link from an invisible spec corpus") while THIS
    function returned 1 FALSE finding, having no such guard. `check_graduated_to` deliberately copies
    the SPEC side's posture. Do NOT "harmonize" that guard away to match this function; the difference
    is a known gap here, not a standard to spread."""
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import (
        backlog as _backlog,
    )  # local import avoids an import cycle

    repo_root = Path(repo_root)
    ignored_dirs = _core.get_ignored_dirs(repo_root)
    drift: List[_core.Drift] = []
    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        known = _backlog.existing_backlog_ids(repo_root)
        records_root = project_records_dir(repo_root)
        state_map = _artifact_state_map(repo_root)
        seen: set = set()
        for sub in ("plans", "specs", "backlog"):
            for base in (records_root / sub, repo_root / ".agents" / sub):
                if not base.is_dir() or _core.is_ignored_path(
                    base, repo_root, ignored_dirs
                ):
                    continue
                for p in base.rglob("*.md"):
                    if p.name in layout.RECORD_SCAN_SKIP_NAMES or _core.is_ignored_path(
                        p, repo_root, ignored_dirs
                    ):
                        continue
                    try:
                        rkey = p.resolve()
                    except OSError:
                        rkey = p
                    if rkey in seen:
                        continue
                    seen.add(rkey)
                    try:
                        text = p.read_text(encoding="utf-8")
                    except OSError:
                        continue
                    st, is_log = _read_artifact_state_for_path(
                        p, text, repo_root, state_map
                    )
                    if is_log and st is not None:
                        raw_link: Any = (st.fields or {}).get("from_backlog")
                    else:
                        raw_link = _meta.read_text(text).fields.get("from_backlog")
                    if raw_link is None:
                        continue
                    cls = _schema.classify_from_backlog(raw_link)
                    if cls.verdict == _schema.SOURCE_LINK_MALFORMED:
                        details: List[str] = []
                        if cls.malformed_tokens:
                            bad_desc = ", ".join(
                                "<empty>" if tok == "" else repr(tok)
                                for tok in cls.malformed_tokens
                            )
                            details.append(f"malformed token(s): {bad_desc}")
                        if cls.duplicate_tokens:
                            dup_desc = ", ".join(
                                repr(tok) for tok in cls.duplicate_tokens
                            )
                            details.append(f"duplicate id(s): {dup_desc}")
                        detail_suffix = f" ({'; '.join(details)})" if details else ""
                        drift.append(
                            _core.Drift(
                                str(p),
                                FROM_BACKLOG_MALFORMED_RULE,
                                f"From-Backlog {raw_link!r} is not a valid backlog item id6 list{detail_suffix}",
                            )
                        )
                    elif cls.verdict == _schema.SOURCE_LINK_USABLE:
                        for bid in cls.ids:
                            if bid not in known:
                                drift.append(
                                    _core.Drift(
                                        str(p),
                                        FROM_BACKLOG_DANGLING_RULE,
                                        f"From-Backlog {bid!r} does not resolve to a backlog item",
                                    )
                                )
    return drift


GRADUATED_TO_DANGLING_RULE = "check.graduated-to-dangling"
GRADUATED_TO_MALFORMED_RULE = "check.graduated-to-malformed"
GRADUATED_TO_REPEATED_RULE = "check.graduated-to-repeated"


def check_graduated_to(
    repo_root: Path,
    *,
    plan_setids: Optional[Dict[str, Any]] = None,
) -> List[_core.Drift]:
    """Flag a `- Graduated-To:` entry that names no real plan Set, is malformed, or repeats.

    setidhard Order 39rez-moq17 E-03: the DIRECT MIRROR of `check_from_backlog` directly above, in the same
    module, with the same traversal (`rglob` over `plans`/`specs`/`backlog` under BOTH the `.aw/records/`
    and legacy `.agents/` roots), the same skip list (`README.md` plus ignored
    paths), and registered at the same once-per-full-sweep seam. Only the RESOLUTION TARGET differs: the
    back-link resolves an id6 against `backlog.existing_backlog_ids`, and this resolves a SETID against
    the set of setids that name a real plan Set.

    WHAT COUNTS AS "A REAL PLAN SET" (plan OQ-01): ANY setid carried by at least one plan file in ANY
    lifecycle directory, INCLUDING the terminal ones (`executed/`, `superseded/`, `not-executed/`). The
    alternative (only live Sets resolve) is wrong for the same reason a retired-path filter was wrong on
    the id6 twin: a graduated source's Set eventually becomes entirely `executed`, so a link that starts
    resolving and later dangles because the work FINISHED would fire on exactly the successful case. This
    matches how `From-Backlog` resolves against all backlog ids regardless of item status. Documented
    edge case, correct rather than solved: a Set whose only member was retired to `not-executed/` still
    resolves, because the source really did graduate into it and the record should say so.

    THE RESOLUTION IS PLANS-ONLY AND MUST STAY THAT WAY (spec `53kus-woy60` N3). A setid is a SHARED,
    cross-type TOPIC label, so a backlog item, a research report and a plan Set legitimately share one
    token; that is the EXPECTED case, not a collision. Reading the setid through
    `check_engine.build_plan_setid_index` is therefore inherently type-scoped.
    Do NOT "improve" it into an all-types search: `Graduated-To` names the plan Set a source became, and
    a search that also matched the SOURCE's own setid would make every link trivially self-resolving.

    NO NEW SETID PARSER AND NO NEW PLANS-PATH LITERAL. The declared setid is read by
    `check_engine.build_plan_setid_index` (which uses the existing `check_engine._parse_setid` over
    the existing `check_engine._iter_plan_ipds` iterator). The token SHAPE is judged by the existing
    `plans.is_set_id_valid`. A second mechanism for any of the three is the drift GUIDING_PRINCIPLES P8
    forbids.

    WHAT `_iter_plan_ipds` MISSES, stated because it decides whether a VALID link can be called dangling:
    it globs `*.ipd.md` ONLY. Measured on this repository, every plan file matches and the non-matching
    `.md` files are exactly the `README.md` files the skip list drops anyway, so
    nothing real is lost today. A bare-`.md` plan (a form the naming grammar still permits) would be
    invisible to this scan and its Set would read as nonexistent.

    THE EMPTY-CORPUS FAIL-SAFE IS COPIED FROM THE SPEC-SIDE TWIN, NOT FROM THE BACKLOG ONE, and the two
    twins genuinely disagree (measured, see `check_from_backlog`'s docstring): `check_from_spec_dangling`
    returns early with no findings when its known set is empty, while `check_from_backlog` has no such
    guard and produced a FALSE finding on a tree with no source corpus. For an `error`-severity rule that
    can block a commit, the spec-side posture is correct, so an empty plan-Set set reports NOTHING.

    THREE RULES, BECAUSE THE THREE DEFECTS NEED DIFFERENT FIXES:

    * `check.graduated-to-dangling` - a well-formed setid naming no plan Set. Fix: correct the value, or
      author the Set.
    * `check.graduated-to-malformed` - a token that is not a valid setid at all (a typo, a stray word).
      Reported SEPARATELY and never as dangling, because "does not resolve to a real Set" sends a reader
      hunting for a missing Set when the real defect is in the token.
    * `check.graduated-to-repeated` - the same setid twice in one field. `parse_graduated_to`
      deliberately does not dedupe, so the record keeps saying what the author wrote and this reports it.
      Named `-repeated` rather than `-duplicate` because the sibling `graduate` Set's read-only view
      ships a structural prohibition on any rule id containing `duplicate` (see the RULE_REGISTRY entry
      in `check_engine` for why that guard is correct and why renaming was the right answer to it).

    REACH: this runs in the FULL cross-tree sweep only (`aw check all`), like every scan at that seam, so
    `aw check backlog` does NOT validate the field. An empty `- Graduated-To:` line is treated as ABSENT
    and reports nothing (see `parse_graduated_to`).
    """
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import (
        check_engine as _ce,
    )  # local import avoids an import cycle
    from agent_workflows import plans as _plans

    repo_root = Path(repo_root)
    ignored_dirs = _core.get_ignored_dirs(repo_root)
    drift: List[_core.Drift] = []

    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        known_setids: set = (
            set(plan_setids)
            if plan_setids is not None
            else set(_ce.build_plan_setid_index(repo_root))
        )
        if not known_setids:
            # No plan Set is discoverable at all (no plans tree, or an unreadable one). We cannot
            # distinguish a dangling link from an invisible plan corpus, so report nothing rather than flag
            # every link in the repo. This is the SPEC-side twin's fail-safe posture, deliberately.
            return drift

        records_root = project_records_dir(repo_root)
        state_map = _artifact_state_map(repo_root)
        seen_paths: set = set()
        for sub in ("backlog", "specs", "plans"):
            for base in (records_root / sub, repo_root / ".agents" / sub):
                if not base.is_dir() or _core.is_ignored_path(
                    base, repo_root, ignored_dirs
                ):
                    continue
                for p in base.rglob("*.md"):
                    if p.name in layout.RECORD_SCAN_SKIP_NAMES or _core.is_ignored_path(
                        p, repo_root, ignored_dirs
                    ):
                        continue
                    try:
                        rkey = p.resolve()
                    except OSError:
                        rkey = p
                    if rkey in seen_paths:
                        continue
                    seen_paths.add(rkey)
                    try:
                        text = p.read_text(encoding="utf-8")
                    except OSError:
                        continue
                    st, is_log = _read_artifact_state_for_path(
                        p, text, repo_root, state_map
                    )
                    if is_log and st is not None:
                        entries = _meta.parse_graduated_to(
                            (st.fields or {}).get("graduated_to")
                        )
                    else:
                        entries = parse_graduated_to(text)
                    if not entries:
                        continue
                    seen: set = set()
                    for entry in entries:
                        if not _plans.is_set_id_valid(entry):
                            drift.append(
                                _core.Drift(
                                    str(p),
                                    GRADUATED_TO_MALFORMED_RULE,
                                    f"Graduated-To entry {entry!r} is not a valid setid "
                                    "(lowercase-kebab, at most "
                                    f"{_plans.MAX_SET_ID_LEN} characters)",
                                )
                            )
                            continue
                        if entry in seen:
                            drift.append(
                                _core.Drift(
                                    str(p),
                                    GRADUATED_TO_REPEATED_RULE,
                                    f"Graduated-To names {entry!r} more than once",
                                )
                            )
                            continue
                        seen.add(entry)
                        if entry not in known_setids:
                            drift.append(
                                _core.Drift(
                                    str(p),
                                    GRADUATED_TO_DANGLING_RULE,
                                    f"Graduated-To entry {entry!r} does not resolve to a plan Set",
                                )
                            )
    return drift


# ======================================================================================
# IPD 31sem-gud71 E-02: the `aw releases` command runners (list / show / new).
#
# Output contract (matching every other owner verb): human-formatted output on a TTY, `--json` for the
# full structured JSON, `--agent` for aw.agent/v1 JSONL, exit 0 clean / 2 usage-or-cannot-run. All
# three go through `result_types.select_output` + `renderers.get_renderer`, so there is no verb-local
# formatter.
#
# There is NO `run_check` here BY DESIGN. `aw check releases` already validates release records
# (check_engine -> `validate_release`); a `releases check` subcommand would be a second entry point to
# the same validator and could drift from it.
# ======================================================================================


def _release_read_repo_root(args) -> Path:
    """Resolve repo root for read-class release verbs (`run_list`, `run_show`).

    Refuses a non-surveyable root to prevent false clean claims over an unsurveyed
    tree (anti-greenwashing invariant).
    """
    from agent_workflows.project_context import resolve_verb_repo_root

    return resolve_verb_repo_root(getattr(args, "dir", None))


def _release_write_repo_root(args) -> Path:
    """Resolve repo root for write-class release verbs (`run_new`).

    Deliberately does not refuse a non-project `--dir`: honors verbatim so the write
    operation fails loudly and locally at a readable path without touching the real
    records tree (see `resolve_verb_repo_root` docstring and IPD 85vey-miw13 OQ-01).
    """
    from agent_workflows.project_context import resolve_verb_repo_root

    return resolve_verb_repo_root(getattr(args, "dir", None))


def _record_dict(repo_root: Path, rec: ReleaseRecord) -> Dict[str, Any]:
    """A ReleaseRecord as a JSON-ready dict with a repo-relative path when possible."""
    try:
        rel = Path(rec.path).resolve().relative_to(Path(repo_root).resolve()).as_posix()
    except (ValueError, OSError):
        rel = str(rec.path)
    return {
        "id": rec.id6,
        "version": rec.version,
        "status": rec.status,
        "summary": rec.summary,
        "path": rel,
        "history": list(rec.history),
    }


def run_list(args) -> int:
    """`aw releases list` (also the bare `aw releases`): every release record as a table.

    Human view is a fixed-width table (Id / Status / Version / Summary) via `term.format_table`;
    `--json`/`--agent` carry the same records plus the resolved `next` release. Exit 0 always (an
    empty tree is a legitimate clean answer, rendered as the shared empty-result guidance)."""
    from agent_workflows.project_context import nonsurveyable_root_refusal
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Evidence,
        NextAction,
        select_output,
    )
    from agent_workflows.term import Term

    repo_root = _release_read_repo_root(args)
    ctx = select_output(args)
    explicit_dir = bool(getattr(args, "dir", None))
    refusal = nonsurveyable_root_refusal(
        "releases list", repo_root, explicit_dir=explicit_dir
    )
    if not refusal.may_proceed:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="releases list",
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
        return 2

    records = list_releases(repo_root)
    planned = describe_planned_release(repo_root)
    data = {
        "repo_root": str(repo_root),
        "releases": [_record_dict(repo_root, r) for r in records],
        "count": len(records),
        "next": {"id": planned[0], "version": planned[1]} if planned else None,
    }
    summary = f"{len(records)} release record(s)"
    if planned:
        summary += f"; next = {planned[1]} ({planned[0]})"

    if ctx.is_agent or ctx.is_json:
        res = CommandResult(
            command="releases list",
            status="clean",
            exit_code=0,
            summary=summary,
            evidence=[
                Evidence(
                    key="releases",
                    value={"count": len(records)},
                    status="clean",
                )
            ],
            data=data,
        )
        return get_renderer(ctx).emit(res, ctx)

    term = Term(color=False if getattr(args, "no_color", False) else None)
    if not records:
        from agent_workflows.result_types import NextAction

        term.empty_result(
            summary="no release records",
            next_action=NextAction(
                command='aw releases new --version <v> --summary "<why>" --apply',
                description="create the ship-gate anchor",
            ),
        )
        return 0
    rows = []
    for rec in records:
        rows.append(
            [
                rec.id6 or "??????",
                rec.status or "-",
                rec.version or "-",
                (rec.summary or "-")[:60],
            ]
        )
    sys.stdout.write(
        term.format_table(["ID", "STATUS", "VERSION", "SUMMARY"], rows) + "\n"
    )
    if planned:
        sys.stdout.write(f"\nnext -> {planned[1]} ({planned[0]})\n")
    return 0


def run_show(args) -> int:
    """`aw releases show [<selector>]`: one release record plus every LIVE item gating it.

    The selector defaults to `next` (OQ-01). The blocker list comes from `get_release_blockers`, i.e.
    from `attention.release_blockers`, so it is the SAME set the board shows. Exit 2 when the selector
    resolves to no release (a usage error, not an empty result)."""
    from agent_workflows.project_context import nonsurveyable_root_refusal
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Evidence,
        NextAction,
        select_output,
    )
    from agent_workflows.term import Term

    repo_root = _release_read_repo_root(args)
    ctx = select_output(args)
    explicit_dir = bool(getattr(args, "dir", None))
    refusal = nonsurveyable_root_refusal(
        "releases show", repo_root, explicit_dir=explicit_dir
    )
    if not refusal.may_proceed:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="releases show",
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
        return 2

    selector = (getattr(args, "selector", None) or "next").strip()
    rec = get_release(repo_root, selector)
    if rec is None:
        msg = (
            f"aw releases show: {selector!r} does not resolve to a release record "
            f"(try an id6, a version, a filename, or 'next')"
        )
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="releases show",
                status="cannot-run",
                exit_code=2,
                summary=msg,
                next_actions=[NextAction(command="aw releases list")],
                data={"repo_root": str(repo_root), "selector": selector},
                verified=False,
                complete=False,
            )
            return get_renderer(ctx).emit(res, ctx)
        sys.stderr.write(msg + "\n")
        return 2

    blockers = get_release_blockers(repo_root, selector)
    record = _record_dict(repo_root, rec)
    data = {
        "repo_root": str(repo_root),
        "selector": selector,
        "release": record,
        "blockers": blockers,
        "blocker_count": len(blockers),
    }
    summary = (
        f"{rec.version or '?'} ({rec.id6 or '??????'}) {rec.status or '?'}; "
        f"{len(blockers)} release blocker(s)"
    )

    if ctx.is_agent or ctx.is_json:
        res = CommandResult(
            command="releases show",
            status="clean",
            exit_code=0,
            summary=summary,
            evidence=[
                Evidence(
                    key="release",
                    value={"id": rec.id6, "blockers": len(blockers)},
                    status="clean",
                )
            ],
            data=data,
        )
        return get_renderer(ctx).emit(res, ctx)

    term = Term(color=False if getattr(args, "no_color", False) else None)
    out: List[str] = []
    out.append(
        term.format_section(f"release {rec.version or '?'} ({rec.id6 or '??????'})")
    )
    out.append(f"  Status:  {rec.status or '-'}")
    out.append(f"  Version: {rec.version or '-'}")
    out.append(f"  Id:      {rec.id6 or '-'}")
    out.append(f"  Path:    {record['path']}")
    if rec.summary:
        out.append(f"  Summary: {rec.summary}")
    out.append("")
    out.append(term.format_section(f"release-blockers ({len(blockers)})"))
    if not blockers:
        out.append("  none outstanding")
    else:
        rows = [
            [
                b["id"] or "??????",
                b["tree"],
                b["native_status"],
                b["priority"] or "-",
                b["path"],
            ]
            for b in blockers
        ]
        out.append(
            term.format_table(["ID", "TREE", "STATUS", "PRIORITY", "PATH"], rows)
        )
    if rec.history:
        out.append("")
        out.append(term.format_section("workflow history"))
        for line in rec.history:
            out.append(f"  - {line}")
    sys.stdout.write("\n".join(out) + "\n")
    return 0


def run_new(args) -> int:
    """`aw releases new --version <v> --summary <s> [--status planned] [--apply]`.

    A thin CLI wrapper around `plan_release`/`create_release` (no second renderer). PREVIEW BY DEFAULT
    like every other `new` verb: without `--apply` it writes NOTHING and prints the exact bytes it
    would write. Exit 2 on a missing/invalid `--version`, `--summary`, or `--status`."""
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        Change,
        CommandResult,
        select_output,
    )

    repo_root = _release_write_repo_root(args)
    ctx = select_output(args)
    version = (getattr(args, "version", None) or "").strip()
    summary = (getattr(args, "summary", None) or "").strip()
    status = (getattr(args, "status", None) or "planned").strip()

    def _usage(msg: str) -> int:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="releases new",
                status="cannot-run",
                exit_code=2,
                summary=msg,
                data={"repo_root": str(repo_root)},
                verified=False,
                complete=False,
            )
            return get_renderer(ctx).emit(res, ctx)
        sys.stderr.write(f"aw releases new: {msg}\n")
        return 2

    if not version:
        return _usage("--version is required")

    # E-04 (IPD 61map-sum98, repointed IPD 16san-yuc91): Refuse unsafe descriptive values for --version and --summary
    raw_version = getattr(args, "version", None)
    _ver_err = A.refuse_unsafe_descriptive("", "--version", raw_version)
    if _ver_err:
        return _usage(_ver_err)

    if not summary:
        return _usage("--summary is required")
    raw_summary = getattr(args, "summary", None)
    _sum_err = A.refuse_unsafe_descriptive("", "--summary", raw_summary)
    if _sum_err:
        return _usage(_sum_err)

    if status not in RELEASE_STATUSES:
        return _usage(
            f"--status must be one of {list(RELEASE_STATUSES)}, got {status!r}"
        )

    applied = bool(getattr(args, "apply", False))
    try:
        preview = _create_release_preview(
            repo_root,
            version,
            summary,
            status=status,
            set_id=getattr(args, "set", None),
            dry_run=not applied,
        )
    except (ValueError, _core.ArtifactIdAllocationError) as exc:
        return _usage(str(exc))
    dest = Path(preview["destination"])
    body = preview["text"]

    if applied:
        rec = parse_release(dest, body, repo_root=repo_root)
    else:
        rec = parse_release(
            dest,
            body,
            state=preview.get("state"),
            repo_root=repo_root,
            history_events=preview.get("events"),
        )
    data = {
        "repo_root": str(repo_root),
        "release": _record_dict(repo_root, rec),
        "applied": applied,
    }
    verb = "wrote" if applied else "would write"
    if ctx.is_agent or ctx.is_json:
        res = CommandResult(
            command="releases new",
            status="clean" if applied else "preview",
            exit_code=0,
            summary=f"{verb} {dest}",
            changes=[
                Change(path=str(dest), kind="create", applied=applied),
            ],
            data=data,
            applied=applied,
        )
        return get_renderer(ctx).emit(res, ctx)

    if applied:
        sys.stdout.write(f"aw releases new: wrote {dest}\n")
    else:
        sys.stdout.write(f"--- would write {dest} ---\n{body}")
    return 0
