"""Unified status transition engine for plans, specs, prompts, backlog, and more.

Supports natural command surface:
  aw set <status> <id6|setid|fname>...
  aw set <type> <status> <id6|setid|fname>...
  aw ipd set <status> <id6|setid|fname>...
  aw spec set <status> <id6|setid|fname>...
  aw specs set <status> <id6|setid|fname>...
  aw backlog set <status> <id6|setid|fname>...

Enforces:
- Atomic pre-flight check: all selectors must resolve, or no changes are made.
- Strict type scoping: when a type is specified, any target resolving to another type is an error.
- Valid status transition per artifact type.
- Clean front-matter + workflow history + directory disposition updates.
"""

from __future__ import annotations

import argparse
from collections.abc import Mapping, Sequence
import contextlib
import dataclasses
import json
import re
import shlex
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from agent_workflows import agent_schema as _agent_schema
from agent_workflows import artifact_core as _core
from agent_workflows import artifact_naming as _naming
from agent_workflows import backlog as _backlog_mod
from agent_workflows import ipd_schema as _ipd_schema
from agent_workflows import lifecycle_dirs as _LD
from agent_workflows import lifecycle_style as _LS
from agent_workflows import plans as _plans_mod
from agent_workflows import research_contract as _research_contract
from agent_workflows import selectors as _sel
from agent_workflows.term import Term

# Recognized status sets per artifact type
TYPE_STATUSES: dict[str, set[str]] = {
    "plans": {
        "draft",
        "to-review",
        "reviewed",
        "approved",
        "auto-approved",
        "executed",
        "superseded",
        "not-executed",
        "reusable",
        "done",  # alias for executed
        "pending",  # alias for to-review
    },
    # prompts Order 01 (99qoq-nah38) E-01: DERIVED from `lifecycle_dirs.LIFECYCLE_SUBDIRS["prompts"]`, never
    # re-listed, plus the retained `done` alias (normalize_target_status). A stale copy previously
    # accepted six non-bucket statuses that write no valid bucket (bug 41teb-mib79).
    "prompts": set(_LD.LIFECYCLE_SUBDIRS["prompts"]) | {"done"},
    # Set placelib (74jeb-zah88) E-05: DERIVED from `lifecycle_dirs.LIFECYCLE_SUBDIRS["specs"]`, never re-listed.
    "specs": set(_LD.LIFECYCLE_SUBDIRS["specs"]),
    # bklgrad Order 01 (34fux-siv85) E-01: DERIVED from `backlog.STATUSES`, never re-listed. This copy is
    # what refused `aw backlog set graduated` after the vocabulary grew, so it is now identical by
    # construction (GUIDING_PRINCIPLES P8) and a future status cannot desync the setter.
    "backlog": set(_backlog_mod.STATUSES),
    "releases": {
        "planned",
        "blocked",
        "shipped",
    },
    # resstatus Order 01 (62pin-xan53) E-09: DERIVED from `research_contract.HOT_STATUSES`, never re-listed.
    "research": set(_research_contract.HOT_STATUSES),
    "other": {
        "draft",
        "to-review",
        "reviewed",
        "approved",
        "auto-approved",
        "open",
        "active",
        "done",
        "parked",
        "superseded",
        "not-executed",
        "executed",
        "pending",
    },
}

# Type aliases / singular mappings to canonical plural
TYPE_ALIASES: dict[str, str] = {
    "ipd": "plans",
    "ipds": "plans",
    "plan": "plans",
    "plans": "plans",
    "spec": "specs",
    "specs": "specs",
    "prompt": "prompts",
    "prompts": "prompts",
    "backlog": "backlog",
    "release": "releases",
    "releases": "releases",
    "research": "research",
    "walkthrough": "walkthroughs",
    "walkthroughs": "walkthroughs",
    "roadmap": "roadmaps",
    "roadmaps": "roadmaps",
    "other": "other",
    "others": "other",
    "misc": "other",
}

# The ONE status per record type in which a typed `Gate-Kind`/`Gate-Ref` pair is valid. A gate is
# valid IFF the record sits in that status, so ANY transition to a different status must clear it,
# for every gate-carrying tree and not just specs (bug `41hek-xeh77`). Plans and prompts carry no gate
# fields, so they are absent here and no clearing applies to them.
_GATE_FIELDS: tuple[str, ...] = ("gate_kind", "gate_ref", "gate_summary")

_GATE_STATUS_BY_TYPE: dict[str, str] = {
    "specs": "deferred",
    "backlog": "blocked",
}


@dataclass
class ArtifactRecord:
    path: Path
    record_type: str
    id6: str | None
    set_id: str | None
    status: str | None
    raw_text: str


def canonical_type(type_token: str | None) -> str | None:
    """Normalize type token to canonical plural form, or None if not an artifact type."""
    if not type_token:
        return None
    token = type_token.strip().lower()
    return TYPE_ALIASES.get(token, None)


def detect_artifact_type(path: Path, repo_root: Path) -> str | None:
    """Detect the record type of an artifact file based on path facets and location.

    The facet->type mapping is derived from the single naming authority's ``TYPE_FACET`` (IPD
    48foh-kop83), so there is one facet-enum definition; only the ``comms`` facet is intentionally not
    resolved to a status-settable type here (no comms status flow)."""
    name = path.name
    for _type, _facet in _naming.TYPE_FACET.items():
        if _type == "comms":
            continue
        if name.endswith(f".{_facet}.md"):
            return _type

    # Location-based detection
    rel_parts = path.resolve().parts
    for i, part in enumerate(rel_parts):
        if part in ("records", ".agents", ".aw") and i + 1 < len(rel_parts):
            next_part = rel_parts[i + 1]
            if next_part in TYPE_ALIASES:
                return TYPE_ALIASES[next_part]
            if next_part == "docs" and i + 2 < len(rel_parts):
                doc_part = rel_parts[i + 2]
                if doc_part in TYPE_ALIASES:
                    return TYPE_ALIASES[doc_part]

    # Fallback to content check
    try:
        text = path.read_text(encoding="utf-8")
        if text.startswith("# IPD:"):
            return "plans"
        if "- Kind: child" in text or "- Kind: orchestrator" in text:
            return "plans"
        if text.startswith("# Spec:") or "\n# Spec:" in text:
            return "specs"
    except OSError:
        pass

    # Fallback for any other record in records or .agents
    with contextlib.suppress(OSError):
        resolved = path.resolve()
        from agent_workflows.project_context import project_records_dir

        for base in (
            project_records_dir(repo_root).resolve(),
            (repo_root / ".agents").resolve(),
        ):
            if base.is_dir() and (base == resolved or base in resolved.parents):
                try:
                    rel_parts = set(resolved.relative_to(base).parts)
                    if any(ex in _sel.EXCLUDED_RECORD_DIRS for ex in rel_parts):
                        return None
                except ValueError:
                    pass
                return "other"

    return None


def _non_lifecycle_record_type(path: Path, repo_root: Path) -> str | None:
    """Return owning type name when path resolves inside any non-primary record dir, else None."""
    try:
        resolved = path.resolve()
    except OSError:
        return None
    for t in _sel.NON_PRIMARY_RECORD_DIRS:
        for d in _sel.record_dirs(repo_root, t):
            try:
                if resolved.is_relative_to(d.resolve()):
                    return t
            except (ValueError, OSError):
                continue
    return None


_RECORD_TYPE_TO_META_TYPE: dict[str, str] = {
    "plans": "ipd",
    "specs": "spec",
    "prompts": "prompt",
    "backlog": "backlog",
    "releases": "release",
    "research": "research",
    "walkthroughs": "walkthrough",
    "roadmaps": "roadmap",
}
_META_TYPE_TO_RECORD_TYPE: dict[str, str] = {
    v: k for k, v in _RECORD_TYPE_TO_META_TYPE.items()
}


def _meta_context_for_repo(repo_root: Path) -> Any:
    """Resolve the canonical records-aligned `artifact_meta` context for `repo_root`."""
    from agent_workflows import artifact_meta as _meta

    return _meta.legacy_context(Path(repo_root))


def _meta_context_for_record_path(repo_root: Path, record_path: Path) -> Any:
    """Return an ``artifact_meta`` context whose records root encloses ``record_path``.

    Supports companion-staged lane records (``<lane>/.aw/records/...``) and companion-git
    coordinator worktrees (``<coord>/records/...``) where ``legacy_context(repo_root)``
    would otherwise point at a different records tree.
    """
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import lane_containment as _lc

    base_ctx = _meta.legacy_context(repo_root)
    try:
        rec_res = record_path.resolve()
        base_records_res = Path(base_ctx.logical_roots["records"]).resolve()
    except OSError:
        return base_ctx
    if rec_res.is_relative_to(base_records_res):
        return base_ctx

    alt_candidates: list[Path] = []
    staged = _lc.companion_staged_records_root(repo_root)
    if staged is not None:
        alt_candidates.append(staged)
    alt_candidates.append(Path(repo_root) / "records")
    alt_candidates.append(Path(repo_root) / ".aw" / "records")

    for cand in alt_candidates:
        try:
            cand_res = cand.resolve()
        except OSError:
            continue
        if cand_res.is_dir() and rec_res.is_relative_to(cand_res):
            return type(
                "_RecordPathMetaCtx",
                (),
                {
                    "logical_roots": {
                        **base_ctx.logical_roots,
                        "records": str(cand_res),
                    },
                    "physical_classes": getattr(base_ctx, "physical_classes", {}),
                    "repo_root": getattr(
                        base_ctx, "repo_root", Path(repo_root).resolve()
                    ),
                    "target_repo": getattr(base_ctx, "target_repo", None),
                },
            )()

    try:
        path_repo = _core.repo_root_of(rec_res)
        path_repo_res = path_repo.resolve()
        repo_root_res = Path(repo_root).resolve()
    except OSError:
        return base_ctx

    if path_repo.is_dir() and path_repo_res != repo_root_res:
        from agent_workflows import project_context as _pc

        repo_main = _pc.checkout_main_root(repo_root)
        path_main = _pc.checkout_main_root(path_repo)
        same_git_repo = (
            repo_main is not None and path_main is not None and repo_main == path_main
        )
        path_base_ctx = _meta.legacy_context(path_repo)
        try:
            path_records_res = Path(path_base_ctx.logical_roots["records"]).resolve()
        except OSError:
            return base_ctx
        same_canonical_records = path_records_res == base_records_res

        path_staged = _lc.companion_staged_records_root(path_repo)
        if path_staged is not None:
            try:
                path_staged_res = path_staged.resolve()
            except OSError:
                path_staged_res = None
            if (
                path_staged_res is not None
                and path_staged_res.is_dir()
                and rec_res.is_relative_to(path_staged_res)
                and (same_git_repo or same_canonical_records)
            ):
                return type(
                    "_RecordPathMetaCtx",
                    (),
                    {
                        "logical_roots": {
                            **path_base_ctx.logical_roots,
                            "records": str(path_staged_res),
                        },
                        "physical_classes": getattr(
                            path_base_ctx, "physical_classes", {}
                        ),
                        "repo_root": getattr(path_base_ctx, "repo_root", path_repo_res),
                        "target_repo": getattr(path_base_ctx, "target_repo", None),
                    },
                )()
        elif (
            same_git_repo
            and path_records_res.is_dir()
            and rec_res.is_relative_to(path_records_res)
        ):
            return path_base_ctx

    return base_ctx


def _cached_states_by_path(repo_root: Path) -> dict[Path, Any]:
    """Query `artifact_meta` for cached states keyed by resolved Path."""
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import selectors as _selectors

    scan_cache = _selectors.current_scan_cache()
    cache_key = None
    if scan_cache is not None:
        try:
            cache_key = (
                "status_set._cached_states_by_path",
                str(Path(repo_root).resolve()),
            )
            if cache_key in scan_cache:
                return scan_cache[cache_key]
        except OSError:
            cache_key = None

    ctx = _meta_context_for_repo(repo_root)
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
        res = _meta.query(project_context=ctx)
    records_root_res = records_root.resolve()
    scan_repo_res = scan_repo.resolve() if scan_repo is not None else None
    by_path: dict[Path, Any] = {}
    for st in res.rows:
        if not st.path:
            continue
        try:
            if (
                st.path.startswith("@repo/")
                and scan_repo_res is not None
                and "/../" not in st.path
                and not st.path.endswith("/..")
            ):
                cand = scan_repo_res / st.path[6:]
                abs_p = cand.resolve() if cand.is_symlink() else cand
            elif (
                not st.path.startswith("@repo/")
                and not st.path.startswith("..")
                and not st.path.startswith("/")
                and "/../" not in st.path
            ):
                cand = records_root_res / st.path
                abs_p = cand.resolve() if cand.is_symlink() else cand
            else:
                abs_p = _meta.source_path(st.path, records_root, scan_repo).resolve()
        except Exception:
            continue
        by_path[abs_p] = st
    if scan_cache is not None and cache_key is not None:
        scan_cache[cache_key] = by_path
    return by_path


def _cached_state_for_path(
    path: Path, repo_root: Path, *, load_fields: bool = False
) -> Any | None:
    """Resolve `path` through `artifact_meta` (`resolve`/`query`/`read`), or None if uncached."""
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import selectors as _selectors

    try:
        target_res = path.resolve()
    except OSError:
        return None
    scan_cache = _selectors.current_scan_cache()
    if scan_cache is not None:
        by_path = _cached_states_by_path(repo_root)
        st = by_path.get(target_res)
        if st is None:
            return None
        if load_fields and st.id6:
            ctx = _meta_context_for_repo(repo_root)
            with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
                with contextlib.suppress(Exception):
                    return _meta.read(st.id6, project_context=ctx)
        return st

    ctx = _meta_context_for_repo(repo_root)
    records_root = Path(ctx.logical_roots["records"])
    is_rerouted = False
    try:
        if not target_res.is_relative_to(records_root.resolve()):
            alt_ctx = _meta_context_for_record_path(repo_root, target_res)
            if (
                Path(alt_ctx.logical_roots["records"]).resolve()
                != records_root.resolve()
            ):
                ctx = alt_ctx
                records_root = Path(ctx.logical_roots["records"])
                is_rerouted = True
    except OSError:
        pass
    scan_repo = _meta._scan_repo_root(ctx, records_root)
    has_tree = records_root.is_dir() or (
        scan_repo is not None
        and (
            (scan_repo / ".aw" / "records").is_dir() or (scan_repo / ".agents").is_dir()
        )
    )
    if not has_tree:
        return None
    cache_cm: Any = (
        _meta.force_in_memory_cache() if is_rerouted else contextlib.nullcontext()
    )
    with _meta.scan_once(), _meta.ephemeral_if_uninitialized(), cache_cm:
        try:
            rel_target = _meta.stored_path(target_res, records_root, scan_repo)
        except ValueError:
            rel_target = None
        if rel_target is not None:
            resolved_rel = _meta.resolve(rel_target, project_context=ctx)
            if resolved_rel is not None:
                try:
                    resolved_abs = _meta.source_path(
                        resolved_rel, records_root, scan_repo
                    ).resolve()
                except Exception:
                    resolved_abs = None
                if resolved_abs == target_res:
                    rows = _meta.query(path=resolved_rel, project_context=ctx).rows
                    if rows:
                        st = rows[0]
                        if load_fields and st.id6:
                            with contextlib.suppress(Exception):
                                return _meta.read(st.id6, project_context=ctx)
                        return st
        records_root_res = records_root.resolve()
        scan_repo_res = scan_repo.resolve() if scan_repo is not None else None
        for st in _meta.query(project_context=ctx).rows:
            if not st.path:
                continue
            try:
                if (
                    st.path.startswith("@repo/")
                    and scan_repo_res is not None
                    and "/../" not in st.path
                    and not st.path.endswith("/..")
                ):
                    cand = scan_repo_res / st.path[6:]
                    abs_res = cand.resolve() if cand.is_symlink() else cand
                elif (
                    not st.path.startswith("@repo/")
                    and not st.path.startswith("..")
                    and not st.path.startswith("/")
                    and "/../" not in st.path
                ):
                    cand = records_root_res / st.path
                    abs_res = cand.resolve() if cand.is_symlink() else cand
                else:
                    abs_res = _meta.source_path(
                        st.path, records_root, scan_repo
                    ).resolve()
            except Exception:
                continue
            if abs_res == target_res:
                if load_fields and st.id6:
                    with contextlib.suppress(Exception):
                        return _meta.read(st.id6, project_context=ctx)
                return st
    return None


_UNSET_STATE: Any = object()


def _record_from_state(path: Path, rtype: str, st: Any, text: str) -> ArtifactRecord:
    """Build an `ArtifactRecord` from an `artifact_meta.State` and raw file body."""
    id6 = (
        None if getattr(st, "id_derived", False) else (getattr(st, "id6", None) or None)
    )
    raw_st = getattr(st, "legacy_raw_status", None)
    if raw_st:
        toks = str(raw_st).strip().split()
        status = toks[0] if len(toks) == 1 else None
    else:
        status = getattr(st, "status", None)
    raw_set = getattr(st, "legacy_raw_set", None)
    set_id = raw_set if raw_set is not None else getattr(st, "set_id", None)
    return ArtifactRecord(
        path=path,
        record_type=rtype,
        id6=id6,
        set_id=set_id,
        status=status,
        raw_text=text,
    )


def _read_artifact_record_with_state(
    path: Path,
    repo_root: Path,
    default_type: str | None = None,
    *,
    st: Any = _UNSET_STATE,
) -> ArtifactRecord | None:
    if not path.is_file():
        return None
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None

    rtype = detect_artifact_type(path, repo_root)
    if not rtype and default_type:
        rtype = default_type

    if st is _UNSET_STATE:
        st = _cached_state_for_path(path, repo_root, load_fields=False)
    if st is None:
        from agent_workflows import artifact_meta as _meta

        st = _meta.read_text(
            _meta.metadata_region(text),
            record_type=_RECORD_TYPE_TO_META_TYPE.get(rtype or ""),
        )

    if not rtype:
        rtype = _META_TYPE_TO_RECORD_TYPE.get(getattr(st, "type", "") or "")
    if not rtype:
        return None

    return _record_from_state(path, rtype, st, text)


def read_artifact_record(
    path: Path, repo_root: Path, default_type: str | None = None
) -> ArtifactRecord | None:
    """Read an artifact record via `artifact_meta`, keeping body `raw_text` for prose consumers."""
    return _read_artifact_record_with_state(path, repo_root, default_type=default_type)


def inventory_all_artifacts(
    repo_root: Path, scoped_type: str | None = None
) -> list[ArtifactRecord]:
    """Scan and index all non-index *.md artifacts in the repository across all types."""
    from agent_workflows import artifact_meta as _meta

    records: list[ArtifactRecord] = []
    seen: set[str] = set()

    types = (
        (scoped_type,)
        if scoped_type
        else (
            "plans",
            "specs",
            "prompts",
            "backlog",
            "releases",
            "research",
            "walkthroughs",
            "roadmaps",
            "other",
        )
    )

    with _sel.scan_once(), _meta.ephemeral_if_uninitialized():
        from agent_workflows import lane_containment as _lc
        from agent_workflows.project_context import project_records_dir

        by_path = _cached_states_by_path(repo_root)
        staged_root = _lc.companion_staged_records_root(repo_root)
        staged_root_res = staged_root.resolve() if staged_root is not None else None
        records_root_res = project_records_dir(repo_root).resolve()
        baseline = (
            _lc.read_companion_staged_baseline(repo_root)
            if staged_root is not None
            else {}
        )
        staged_rels: set[str] = set()
        staged_ids: set[str] = set()

        for rtype in types:
            if staged_root is not None and staged_root_res is not None:
                staged_dir = staged_root / rtype
                if staged_dir.is_dir():
                    for p in sorted(staged_dir.rglob("*.md")):
                        if p.name in _sel._SKIP_NAMES:
                            continue
                        if rtype == "research":
                            from agent_workflows import research_contract as _rc

                            if _rc.companion_owner_stem(p, staged_dir) is not None:
                                continue
                        rp = p.as_posix()
                        if rp in seen:
                            continue
                        seen.add(rp)
                        rec = _read_artifact_record_with_state(p, repo_root)
                        if rec:
                            try:
                                staged_rels.add(
                                    p.resolve().relative_to(staged_root_res).as_posix()
                                )
                            except (OSError, ValueError):
                                pass
                            if rec.id6:
                                staged_ids.add(rec.id6.lower())
                            records.append(rec)

            for d in _sel.record_dirs(repo_root, rtype):
                if not d.is_dir():
                    continue
                for p in d.rglob("*.md"):
                    if p.name in _sel._SKIP_NAMES:
                        continue
                    if rtype == "research":
                        from agent_workflows import research_contract as _rc

                        if _rc.companion_owner_stem(p, d) is not None:
                            continue
                    if staged_root is not None:
                        try:
                            rel_rec = (
                                p.resolve().relative_to(records_root_res).as_posix()
                            )
                        except (OSError, ValueError):
                            rel_rec = None
                        if rel_rec and (
                            rel_rec in staged_rels
                            or (
                                rel_rec in baseline
                                and not (staged_root / rel_rec).exists()
                            )
                        ):
                            continue
                    rp = p.as_posix()
                    if rp in seen:
                        continue
                    seen.add(rp)
                    try:
                        st = by_path.get(p.resolve())
                    except OSError:
                        st = None
                    rec = _read_artifact_record_with_state(p, repo_root, st=st)
                    if rec:
                        if (
                            staged_root is not None
                            and rec.id6
                            and rec.id6.lower() in staged_ids
                        ):
                            continue
                        records.append(rec)
    return records


def _normalize_id_flag(
    value: str | None, *, sentinels: Sequence[str] = ("-",)
) -> str | None:
    """Normalize an explicit non-sentinel ID flag to canonical lowercase form when valid."""
    if value is None or value in sentinels:
        return value
    return _core.normalize_artifact_id_lookup(value) or value


def _normalize_from_backlog_flag(
    value: str | None,
) -> tuple[str | None, str | None]:
    """Validate and canonicalize a single- or multi-ID ``--from-backlog`` flag.

    Returns ``(canonical_or_sentinel, error_or_None)``:
      - ``(None, None)`` when ``value`` is ``None``;
      - ``("-", None)`` when ``value`` is the clear sentinel ``-``;
      - ``(", ".join(ids), None)`` when every comma-separated token normalizes to a unique
        valid canonical artifact ID (preserving compact ``id10`` and uppercase inputs);
      - ``(None, error)`` on empty input, empty comma segments, malformed tokens, or
        duplicate IDs.
    """
    if value is None:
        return None, None
    raw = str(value)
    if raw.strip(" \t") == "-":
        return "-", None
    if not raw.strip(" \t"):
        return (
            None,
            "--from-backlog requires one or more valid backlog IDs (or '-' to clear); got empty value",
        )
    norm_tokens: list[str] = []
    for seg in raw.split(","):
        cleaned = seg.strip(" \t")
        if not cleaned:
            return None, f"--from-backlog contains an empty segment: {raw!r}"
        norm = _core.normalize_artifact_id_lookup(cleaned)
        if norm is None:
            return (
                None,
                f"--from-backlog contains malformed backlog ID {cleaned!r} (use '-' to clear)",
            )
        norm_tokens.append(norm)
    cls = _ipd_schema.classify_from_backlog(", ".join(norm_tokens))
    if cls.verdict != _ipd_schema.SOURCE_LINK_USABLE:
        detail_parts: list[str] = []
        if cls.duplicate_tokens:
            detail_parts.append(f"duplicate ID(s): {', '.join(cls.duplicate_tokens)}")
        if cls.malformed_tokens:
            detail_parts.append(
                f"malformed token(s): {', '.join(repr(t) for t in cls.malformed_tokens)}"
            )
        detail = "; ".join(detail_parts) or f"got {raw!r}"
        return (
            None,
            f"--from-backlog must be one or more unique valid backlog IDs ({detail})",
        )
    return ", ".join(cls.ids), None


def match_selector(
    selector: str,
    all_records: list[ArtifactRecord],
    repo_root: Path,
    scoped_type: str | None = None,
) -> list[ArtifactRecord]:
    """Match a single selector token against the inventory (IPD 88voj-juv93 E-03: thin shim over the ONE
    unified resolver ``selectors.resolve``).

    Resolution covers the full vocabulary with one documented precedence: direct path -> exact id6
    -> exact setid -> exact status -> exact stem -> filename substring. This ADDS the previously
    missing status and bare-stem kinds to `aw set` while preserving every prior successful
    resolution (path/id6/setid/substring). The resolved paths are mapped back to `ArtifactRecord`s
    (from ``all_records`` when known, else read on demand) so the caller's record-based flow is
    unchanged.

    TYPE SAFETY IS DELIVERED BY TWO INDEPENDENT, NON-REDUNDANT NARROWING SITES (IPD `81kin-puf33`).
    Neither site is redundant and removing either is a cross-type defect. They cover disjoint
    selector kinds:

      1. The FAST-PATH candidate filter (``cands = [r for r in all_records if not target_type or r.record_type == target_type]``)
         is the ONLY type guard for the ``id6`` and ``setid`` kinds, which return early and never
         reach the resolver. Removing it permits foreign-type records through (e.g. a plans-scoped
         backlog id6 returns a backlog record, degrading refusal messages from "No plans artifact
         matched" to caller-level wrong-type errors).

      2. The RESOLVER narrowing (``if scoped_type: record_types = (canonical,)``) is the ONLY type
         guard for the ``status``, ``stem``, and ``substring`` kinds, which the fast path cannot
         see. Removing it allows cross-type resolution for status tokens, foreign stems, and
         shared substrings.

    DIRECT PATH EXEMPTION: Neither site guards a direct PATH. ``selectors.resolve``'s first
    precedence rule matches an existing file regardless of the type requested, and the record's
    type is then read off the real path, so ``match_selector(<a plan path>, scoped_type="specs")``
    legitimately returns a ``plans`` record. Callers that must not act across types therefore need
    their own post-resolution type check; ``run_set_command``'s ``Type mismatch`` refusal is that
    check, and it is the only guard on this case.
    """
    tok = selector.strip(" \t")
    if not tok or "\n" in tok or "\r" in tok:
        return []

    from agent_workflows import selectors as _sel

    # Fast path: exact id6 or setid from all_records before falling back to filesystem walk
    cand_is_path = _sel.resolve_path_selector(repo_root, tok) is not None
    if not cand_is_path:
        target_type = (
            canonical_type(scoped_type) or scoped_type if scoped_type else None
        )
        # FAST-PATH TYPE GUARD (IPD `81kin-puf33` E-05): guards the `id6` and `setid` kinds.
        # These return early and never reach the resolver below, making this filter their ONLY
        # type guard. Removing it leaks foreign types: a plans-scoped backlog id6 returns a
        # backlog record (measured: degrading refusal diagnostics from "No plans artifact matched"
        # to a wrong-type error), and a plans-scoped setid returns foreign-type records.
        # An id6 test alone fails under both mutations and cannot isolate this site; companion
        # setid is what isolates it.
        # NOTE: This guard is INVISIBLE when callers pass a pre-narrowed record list
        # (`inventory_all_artifacts(..., scoped_type=...)`), but production callers such as
        # `run_dependencies_set_command` pass an unnarrowed inventory, making this guard
        # reachable and load-bearing in production. Tests must pass an unnarrowed list to exercise it.
        # Correctness is the reason to keep this filter; DO NOT DELETE IT AS DEAD CODE OR REDUNDANT.
        cands = [
            r for r in all_records if not target_type or r.record_type == target_type
        ]
        norm_id = _core.normalize_artifact_id_lookup(selector)
        if norm_id is not None:
            id6_matches = [r for r in cands if r.id6 == norm_id]
            if id6_matches:
                return id6_matches
        set_matches = [r for r in cands if r.set_id == tok]
        if set_matches:
            return set_matches

    # RESOLVER TYPE GUARD (IPD `81kin-puf33` E-05): guards the `status`, `stem`, and `substring` kinds.
    # The fast path above only inspects `id6` and `set_id`, so it cannot guard these three kinds;
    # restricting `record_types` to `(canonical,)` here is their ONLY type guard. Removing it
    # leaks foreign types when resolving status tokens, filename stems, or substring matches.
    # DO NOT DELETE OR DISABLE THIS BRANCH.
    if scoped_type:
        canonical = canonical_type(scoped_type) or scoped_type
        record_types = (canonical,)
    else:
        record_types = (
            "plans",
            "specs",
            "prompts",
            "backlog",
            "releases",
            "research",
            "walkthroughs",
            "roadmaps",
            "other",
        )
    matched_paths: dict[str, Path] = {}
    for rt in record_types:
        res = _sel.resolve(repo_root, rt, tok)
        for p in res.paths:
            matched_paths[p.as_posix()] = p

    if not matched_paths:
        return []

    by_path = {r.path.as_posix(): r for r in all_records}
    out: list[ArtifactRecord] = []
    seen: set[str] = set()
    for key in sorted(matched_paths):
        if key in seen:
            continue
        seen.add(key)
        rec = by_path.get(key)
        if rec is None:
            rec = read_artifact_record(
                matched_paths[key],
                repo_root,
                default_type=canonical_type(scoped_type) or scoped_type,
            )
        if rec:
            out.append(rec)
    return out


#: The `lifecycle_style` FAMILY for each record type this setter writes (spec `40guz-bip54` Sections 6.1
#: to 6.6, R10.3). Named as an explicit map rather than passed through, because the two vocabularies
#: are NOT everywhere identical and a bare pass-through would raise `UnknownFamily` from a read-only
#: echo line: `other` is this module's catch-all bucket and is not a lifecycle family at all, and
#: `comms`/`walkthroughs`/`roadmaps` reach `detect_artifact_type` without owning a plan-style
#: lifecycle. A type ABSENT here renders no lifecycle marker, which is Section 6.7's answer, and is
#: deliberately NOT the same thing as `unknown`.
_LIFECYCLE_FAMILY_BY_TYPE: dict[str, str] = {
    "plans": _LS.FAMILY_PLANS,
    "specs": _LS.FAMILY_SPECS,
    "prompts": _LS.FAMILY_PROMPTS,
    "backlog": _LS.FAMILY_BACKLOG,
    "research": _LS.FAMILY_RESEARCH,
    "releases": _LS.FAMILY_RELEASES,
    "walkthroughs": _LS.FAMILY_WALKTHROUGHS,
    "roadmaps": _LS.FAMILY_ROADMAPS,
}


def _resolve_record_lifecycle(record_type: str, native_status: str) -> _LS.Resolved:
    """Resolve one record's lifecycle presentation through the SHARED resolver (spec R10.3).

    THE ONE LIFECYCLE RESOLUTION PATH IN THIS MODULE, mirroring `attention._resolve_item_lifecycle`
    deliberately: the same status must render identically in `aw set`, `aw find` and `aw attention`,
    and the cheapest guarantee of that is one resolver reached the same way from each.

    A RECORD TYPE WITH NO LIFECYCLE FAMILY RESOLVES `unknown` RATHER THAN RAISING.
    `term.resolve_lifecycle` raises `UnknownFamily` for a family it has no policy for, and this is an
    echo line printed AFTER a successful write, so a raise here would turn a completed transition
    into a traceback. R10.4 makes the `unknown`-versus-`none` distinction load-bearing, so this
    returns `unknown` plus a diagnostic (a status this view could not classify) and never a silent
    parked gray.
    """

    family = _LIFECYCLE_FAMILY_BY_TYPE.get(record_type)
    if family is None:
        return _LS.Resolved(
            stage=_LS.UNKNOWN,
            style=_LS.style_for(_LS.UNKNOWN),
            family=record_type,
            native_status=native_status or None,
            diagnostic=f"record type {record_type!r} is not a lifecycle family",
        )
    from agent_workflows import term as _T

    return _T.resolve_lifecycle(family, native_status)


def _spec_date_refusal(repo_root: Path) -> None:
    """Refuse `--history-date` once `metadata_schema` is 2 (spec `45xew-rij49` 4.2 `overrides`)."""
    from agent_workflows.migrations import chain as _chain

    if (_chain.read_metadata_schema(repo_root) or 0) >= 2:
        raise ValueError(
            "--history-date is refused once metadata_schema is 2: an event's `at` is always its "
            "write time. Put the original day in --message instead."
        )


def _log_path_for_record(rec: ArtifactRecord, repo_root: Path) -> Path | None:
    """The `meta/<id6>.jsonl` log of a log-format record, else None."""
    if not _is_log_format_record(rec, repo_root):
        return None
    from agent_workflows import artifact_meta as _meta

    records = Path(_meta.legacy_context(repo_root).logical_roots["records"])
    return records / "meta" / f"{rec.id6}.jsonl"


def _is_log_format_record(
    rec: ArtifactRecord, repo_root: Path, *, project_context: Any = None
) -> bool:
    """True when `rec` has a `meta/<id6>.jsonl` log (post-cutover). Its file carries only the
    in-file mirror, so the bullet-format spec backstop does not apply to it."""
    from agent_workflows import artifact_meta as _meta

    if not rec.id6:
        return False
    try:
        ctx = (
            project_context
            if project_context is not None
            else _meta.legacy_context(repo_root)
        )
        return (
            _meta._storage_format(Path(ctx.logical_roots["records"]), rec.id6) == "log"
        )
    except Exception:
        return False


def _state_for_record(
    rec: ArtifactRecord,
    repo_root: Path | None = None,
    *,
    project_context: Any = None,
) -> Any:
    """Return `artifact_meta.State` (with per-type `fields`) for `rec`."""
    from agent_workflows import artifact_meta as _meta

    eff_root = repo_root if repo_root is not None else _repo_root_of(rec.path)
    try:
        target_res = rec.path.resolve()
    except OSError:
        target_res = None

    if rec.id6:
        try:
            ctx = (
                project_context
                if project_context is not None
                else _meta_context_for_record_path(eff_root, rec.path)
            )
            records_root = Path(ctx.logical_roots["records"])
            is_rerouted = False
            if project_context is None:
                with contextlib.suppress(OSError):
                    base_records_root = Path(
                        _meta_context_for_repo(eff_root).logical_roots["records"]
                    ).resolve()
                    is_rerouted = records_root.resolve() != base_records_root
            scan_repo = _meta._scan_repo_root(ctx, records_root)
            has_tree = records_root.is_dir() or (
                scan_repo is not None
                and (
                    (scan_repo / ".aw" / "records").is_dir()
                    or (scan_repo / ".agents").is_dir()
                )
            )
            if has_tree:
                if (
                    project_context is None
                    and is_rerouted
                    and target_res is not None
                    and not (records_root / "meta" / f"{rec.id6}.jsonl").is_file()
                ):
                    try:
                        from agent_workflows import lane_containment as _lc

                        records_root_res = records_root.resolve()
                        owner_repo = Path(getattr(ctx, "repo_root", eff_root))
                        owner_staged = _lc.companion_staged_records_root(owner_repo)
                        if (
                            owner_staged is not None
                            and owner_staged.resolve() == records_root_res
                        ):
                            canon_ctx = _meta_context_for_repo(owner_repo)
                            canon_records_res = Path(
                                canon_ctx.logical_roots["records"]
                            ).resolve()
                            if (
                                canon_records_res != records_root_res
                                and (
                                    canon_records_res / "meta" / f"{rec.id6}.jsonl"
                                ).is_file()
                            ):
                                with (
                                    _meta.ephemeral_if_uninitialized(),
                                    _meta.force_in_memory_cache(),
                                ):
                                    canon_st = _meta.read(
                                        rec.id6, project_context=canon_ctx
                                    )
                                expected_meta_type = _RECORD_TYPE_TO_META_TYPE.get(
                                    rec.record_type
                                )
                                if (
                                    canon_st.id6 == rec.id6
                                    and (
                                        expected_meta_type is None
                                        or canon_st.type == expected_meta_type
                                    )
                                    and bool(canon_st.path)
                                ):
                                    path_matches = False
                                    try:
                                        path_matches = (
                                            target_res.relative_to(
                                                records_root_res
                                            ).as_posix()
                                            == canon_st.path
                                        )
                                    except (ValueError, OSError):
                                        path_matches = False
                                    if not path_matches:
                                        path_matches = (
                                            target_res.name == Path(canon_st.path).name
                                        )
                                    if path_matches:
                                        return canon_st
                    except Exception:
                        pass
                cache_cm: Any = (
                    _meta.force_in_memory_cache()
                    if is_rerouted
                    else contextlib.nullcontext()
                )
                with _meta.ephemeral_if_uninitialized(), cache_cm:
                    st = _meta.read(rec.id6, project_context=ctx)
                if st.path and target_res is not None:
                    st_res = _meta.source_path(
                        st.path, records_root, scan_repo
                    ).resolve()
                    if st_res == target_res:
                        return st
        except Exception:
            pass

    st = _cached_state_for_path(rec.path, eff_root, load_fields=True)
    if st is not None:
        return st

    return _meta.read_text(
        rec.raw_text or "",
        record_type=_RECORD_TYPE_TO_META_TYPE.get(rec.record_type),
    )


def _first_field_token(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    parts = value.strip().split()
    return parts[0] if parts else None


def _single_field_token(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    parts = value.strip().split()
    return parts[0] if len(parts) == 1 else None


def _format_status_transition_line(
    rec: ArtifactRecord,
    dest_path: Path,
    norm_stat: str,
    term: Term,
    args: argparse.Namespace | None = None,
    dry_run: bool = False,
    changed: bool = True,
) -> str:
    from agent_workflows import attention as _att

    old_status = (rec.status or "draft").strip().lower()
    norm_stat_clean = norm_stat.strip().lower()
    arrow = term.glyph("arrow")

    if not changed:
        # `unchanged` IS NOT A LIFECYCLE STATUS AND MUST NOT BE ROUTED THROUGH THE RESOLVER
        # (plan `98doy-rax27` E-02, spec `40guz-bip54` R10.3). It is a no-op OUTCOME word: it appears in no
        # Section 6 or 7 table, it greps to zero in the spec, and it is not a value any artifact's
        # `- Status:` can hold. Sent through `resolve_lifecycle` it would land on criterion A20's
        # unknown path and print `?` for a SUCCESSFUL no-op. Convert by VALUE, not by call site: the
        # two calls below render `rec.status` and `norm_stat`, which ARE lifecycle, and this one does
        # not. Its current gray (245 via `term.ROLE_COLOR_256`) is deliberately kept.
        status_part = (
            term.status_256("unchanged")
            if getattr(term, "color", False)
            else "unchanged"
        )
    elif old_status == norm_stat_clean:
        # Status stayed the same, but metadata (such as gate_kind/gate_ref, attended,
        # blocks_release, priority, or scope_paths) was updated.
        status_part = (
            term.color256("updated", 39, bold=False)
            if getattr(term, "color", False)
            else "updated"
        )
    else:
        # THE SHARED RESOLVER, for both ends of the transition (R10.3). The glyph precedes the
        # transition pair so its referent is the NEW state, which is what the line reports; Section
        # 9.1 requires the glyph to immediately precede either the id6 or the status word.
        old_resolved = _resolve_record_lifecycle(rec.record_type, rec.status or "draft")
        new_resolved = _resolve_record_lifecycle(rec.record_type, norm_stat)
        old_styled = term.style_lifecycle_text(rec.status or "draft", old_resolved)
        new_styled = term.style_lifecycle_text(norm_stat, new_resolved)
        new_marker = term.format_lifecycle_marker(new_resolved, width=2)
        status_part = f"{old_styled} {arrow} {new_marker} {new_styled}"

    st = _state_for_record(rec)
    fields = getattr(st, "fields", None) or {}
    prio_tok = _first_field_token(fields.get("priority"))
    priority = prio_tok.lower() if prio_tok else None

    br_arg = getattr(args, "blocks_release", None) if args else None
    if br_arg:
        blocks_release = None if br_arg == "-" else br_arg
    else:
        blocks_release = _single_field_token(fields.get("blocks_release"))

    gate_status = _GATE_STATUS_BY_TYPE.get(rec.record_type)
    if gate_status is not None and norm_stat_clean != gate_status:
        gk = None
        gr = None
    else:
        arg_gk = _first_field_token(getattr(args, "gate_kind", None)) if args else None
        arg_gr = _first_field_token(getattr(args, "gate_ref", None)) if args else None
        if arg_gk and arg_gr:
            gk, gr = arg_gk, arg_gr
        else:
            gk = _first_field_token(fields.get("gate_kind"))
            gr = _first_field_token(fields.get("gate_ref"))
    gate = f"{gk}:{gr}" if (gk and gr) else None

    prio_txt = ""
    if priority:
        pcode = {"high": 196, "medium": 214, "low": 244}.get(priority, 244)
        prio_txt = "  " + (
            term.color256(f"[{priority}]", pcode, bold=True)
            if getattr(term, "color", False)
            else f"[{priority}]"
        )

    blocking_txt = ""
    if blocks_release:
        blocking_txt = "  " + (
            term.color256("[blocking]", 196, bold=True)
            if getattr(term, "color", False)
            else "[blocking]"
        )

    gate_txt = ""
    if gate:
        gate_txt = "  " + (
            term.color256(f"[{gate}]", 203, bold=True)
            if getattr(term, "color", False)
            else f"[{gate}]"
        )

    lead = ">  " if blocks_release else "   "
    # THE ARTIFACT TYPE CARRIES NO COLOR (criterion A10; Section 9.1: "The artifact type and title do
    # not inherit lifecycle color"; Section 11 item 5 limits color to glyph, id6 and status). It was
    # painted `attention._TREE_COLOR_256` bold, the SAME violation plan `16viz-qob77` removed from
    # `attention.py`'s rows, replicated here. Section 11 item 5's "existing independent convention"
    # exemption does NOT stretch to cover it: that convention is for the tree SEGMENT OF A PATH
    # (`attention._colorize_tree_segment`), where one colored directory component identifies the tree
    # inside a longer string; a bare type word in a row is not a path, and coloring it made A10
    # untestable on this view.
    type_word = _att._SINGULAR_TYPE.get(rec.record_type, rec.record_type)
    type_prefix = type_word + (" " * max(0, 10 - len(type_word))) + "  "
    stem = _att._identity_stem(str(dest_path))
    dry_suffix = "  (dry-run)" if dry_run else ""

    return f"- {lead}{type_prefix}{stem}{prio_txt}{blocking_txt}{gate_txt}  {status_part}{dry_suffix}"


def normalize_target_status(raw_status: str, record_type: str) -> str:
    """Normalize status aliases according to record type."""
    norm = raw_status.strip().lower()
    if record_type in ("plans", "prompts"):
        if norm == "done":
            return "executed"
    if record_type == "plans":
        if norm == "pending":
            return "to-review"
    if record_type == "research":
        res = _research_contract.normalize_status(norm)
        if res.value:
            return res.value
    return norm


def _repo_root_of(artifact_path: Path) -> Path:
    """Walk up from an artifact to its repo root, falling back to cwd.

    The FALLBACK ONLY, for a direct caller of `validate_transition_allowed` that does not pass the
    already-resolved root. Same marker set and same shape as `specs._repo_root_of`, kept local rather
    than imported so this module gains no dependency on the specs verb for one path walk.
    Routes through project_context.record_owner_root first to map records under AW_HOME to their owning repository (backlog 84xug-zov18).
    """
    p = (Path.cwd() / artifact_path).resolve()
    from agent_workflows import project_context

    owner = project_context.record_owner_root(p)
    if owner is not None:
        return owner

    for anc in [p] + list(p.parents):
        if (
            (anc / ".aw").is_dir()
            or (anc / ".agents").is_dir()
            or (anc / ".git").exists()
        ):
            return anc
    return Path.cwd()


def plan_priority_work_kind_problems(
    state: Any, *, priority: str | None = None, work_kind: str | None = None
) -> list[str]:
    """Why a plan's Priority / Work-Kind do not clear the ready-to-execute tier. Empty means clear.

    planprio 17mox-xoc89 E-11. ``priority``/``work_kind`` are values about to be written in the same call;
    they take precedence over the cached state's. Judged by the SAME
    ``ipd_schema.parse_plan_priority`` / ``parse_plan_work_kind`` the lint gate uses, so the setter
    and the gate cannot disagree about what is decided. ``grandfathered`` passes here exactly as it
    passes (advisory-satisfied) at the gate.
    """
    fields = getattr(state, "fields", None)
    field_map = fields if isinstance(fields, Mapping) else {}
    problems: list[str] = []
    for name, field_key, override, parser in (
        (
            _ipd_schema.META_PRIORITY,
            "priority",
            priority,
            _ipd_schema.parse_plan_priority,
        ),
        (
            _ipd_schema.META_WORK_KIND,
            "work_kind",
            work_kind,
            _ipd_schema.parse_plan_work_kind,
        ),
    ):
        value = override if override is not None else field_map.get(field_key)
        if value is None:
            problems.append(f"{name} is missing")
            continue
        _v, _grand, err = parser(value)
        if err:
            problems.append(err)
    return problems


def plan_scope_paths_problems(
    state: Any,
    *,
    scope_paths: str | Sequence[str] | None = None,
    require_present: bool = False,
) -> list[str]:
    """Why a plan's ``Scope-Paths`` does not clear a forward lifecycle gate. Empty means clear.

    ``scope_paths`` is an override about to be written in the same call; it takes precedence over
    the cached state's value. Uses the same ``ipd_schema.parse_scope_paths`` predicate the lint
    gate enforces so the setter and linter agree. ``grandfathered`` passes here as advisory-
    satisfied, matching ``plan_priority_work_kind_problems``.
    """
    fields = getattr(state, "fields", None)
    field_map = fields if isinstance(fields, Mapping) else {}
    effective: Any = (
        scope_paths if scope_paths is not None else field_map.get("scope_paths")
    )
    if effective is None:
        return ["Scope-Paths is missing"] if require_present else []
    if isinstance(effective, str):
        formatted = effective
    elif isinstance(effective, Sequence):
        formatted = ", ".join(str(x) for x in effective)
    else:
        formatted = str(effective)
    _paths, _grand, errors = _ipd_schema.parse_scope_paths(formatted)
    return list(errors)


#: lifepol `73gon-zom99` E-02: actor shapes the shipped automation records (spec `96neb-muh63` 8.3).
#: A prefix match on `aw <host> run`, plus the split, prompt-run and full-auto markers.
_AUTOMATED_ACTOR_PREFIX_RE = re.compile(r"^aw [a-z][a-z0-9-]* run\b")
_AUTOMATED_ACTOR_MARKERS: tuple[str, ...] = (
    "--full-auto",
    "review-split",
    "aw prompt run",
)


def policy_caller_is_automated(
    actor: str | None,
    *,
    by_human: bool,
    target_status: str,
    env: Mapping[str, str] | None = None,
) -> bool:
    """Whether a status-setter caller counts as AUTOMATED for the lifecycle policy (spec `96neb-muh63` 2).

    lifepol `73gon-zom99` decision D1. A managed worker lane (`AW_EXECUTION_ROLE=worker`) is automated
    regardless of flags, because the role is a runtime fact and not self-asserted text, so a worker
    passing `--by-human` meets the Section 5.4 invariant instead of being believed. Otherwise an explicit
    `--by-human` is a human caller, and a caller without it is automated only when it targets the
    automated sibling status `auto-approved` or records an automated driver actor shape. A bare
    `aw set` caller without `--by-human` stays a human caller, which is the shipped default the suite
    and the documented human workflow depend on.
    """
    import os as _os

    from agent_workflows import ipd_lifecycle as _life

    if _life.worker_role_active(_os.environ if env is None else env):
        return True
    if by_human:
        return False
    if (target_status or "").strip().lower() == "auto-approved":
        return True
    text = (actor or "").strip()
    if not text:
        return False
    if text == "full-auto" or _AUTOMATED_ACTOR_PREFIX_RE.match(text):
        return True
    return any(marker in text for marker in _AUTOMATED_ACTOR_MARKERS)


def _policy_override_from_args(args: argparse.Namespace | None) -> Any:
    from agent_workflows import lifecycle_policy as _lp

    allow = tuple(
        str(t) for t in (getattr(args, "policy_allow", None) or ()) if str(t).strip()
    )
    deny = tuple(
        str(t) for t in (getattr(args, "policy_deny", None) or ()) if str(t).strip()
    )
    return _lp.PolicyOverride(allow=allow, deny=deny)


def _policy_blocking_questions(
    rec: ArtifactRecord, repo_root: Path, norm_status: str, args: argparse.Namespace
) -> tuple[str, ...]:
    """C-1 input (decision D3): blocking open-question ids, only where the shipped gate evaluates them.

    `plan_readiness.approval_refusals` already refuses a gated approval over a blocking question
    unless `--allow-open-questions` waives it, so this list feeds the predicate only when that waiver
    was passed AND `--policy-deny C-1` asks to tighten it again. Everywhere else it is empty, which
    keeps every shipped transition unchanged under the default policy (spec `96neb-muh63` Criterion 2).
    """
    if not _policy_gated_target(rec, norm_status):
        return ()
    deny = {str(t).strip().upper() for t in (getattr(args, "policy_deny", None) or ())}
    if not getattr(args, "allow_open_questions", False) or "C-1" not in deny:
        return ()
    from agent_workflows import plan_readiness as _readiness

    items = _readiness.unresolved_blocking_questions(
        repo_root, rec.path, rec.raw_text or ""
    )
    return tuple(qid for qid, _title in items)


def _policy_gated_target(rec: ArtifactRecord, norm_status: str) -> bool:
    """The approval targets where the shipped readiness gate evaluates C-1/C-2/C-3 (decision D3)."""
    return (
        rec.record_type == "plans" and norm_status in _ipd_schema.READY_TO_EXECUTE
    ) or (rec.record_type == "specs" and norm_status == "approved")


def _policy_nonblocking_questions(
    rec: ArtifactRecord, repo_root: Path, norm_status: str
) -> tuple[str, ...]:
    """C-2 input: unresolved NON-blocking open-question ids, on the gated approval targets only."""
    if not _policy_gated_target(rec, norm_status):
        return ()
    from agent_workflows import open_questions as _oq

    out: list[str] = []
    for oq in _oq.unified_open_questions(repo_root, rec.path, rec.raw_text or ""):
        blocking = str(oq.get("Blocking") or "").strip().lower()
        status = str(oq.get("Status") or "").strip().lower()
        if blocking == "no" and status != "resolved":
            out.append(str(oq.get("id") or "OQ").strip() or "OQ")
    return tuple(out)


def _policy_review_findings(
    rec: ArtifactRecord, repo_root: Path, norm_status: str
) -> tuple[bool, int]:
    """C-3 inputs ``(floor_hit, below_count)`` for the gated approval targets, else ``(False, 0)``.

    The floor is `review_findings.subject_gating_blocks`, the predicate `approval_refusals` already
    refuses on, so the setter and the policy agree about which findings gate. The policy half counts
    the current round's unfixed findings whose severity is BELOW `config.findings_gate_threshold`.
    """
    if not _policy_gated_target(rec, norm_status) or not rec.id6:
        return False, 0
    from agent_workflows import config as _cfg
    from agent_workflows import review_findings as _rf

    # An unreadable review tree is a DISABLED input, never a refusal of its own, matching
    # `plan_readiness.approval_refusals` ("a crashing gate is a disabled gate").
    try:
        floor = bool(_rf.subject_gating_blocks(repo_root, rec.id6))
    except Exception:  # noqa: BLE001
        floor = False
    below = 0
    try:
        threshold = _cfg.findings_gate_threshold(repo_root)
        for path in _rf.subject_review_records(repo_root, rec.id6):
            doc = _rf.parse_review_file(path)
            for finding in doc.unresolved_findings():
                if finding.severity_known and not _rf.is_gating(
                    finding.severity, threshold
                ):
                    below += 1
    except Exception:  # noqa: BLE001
        below = 0
    return floor, below


def evaluate_status_policy(
    rec: ArtifactRecord,
    target_status: str,
    args: argparse.Namespace,
    repo_root: Path | None = None,
    *,
    env: Mapping[str, str] | None = None,
) -> Any:
    """The lifecycle-policy verdict for one setter transition, or None when the policy does not apply.

    lifepol `73gon-zom99` E-02 (spec `96neb-muh63` 7.1, 7.3). The single call every setter spelling
    (`aw set`, `aw approve`, `aw ipd set`, `aw specs set`, `aw backlog set`, `aw prompts set`) reaches
    through `validate_transition_allowed` and `_prepare_status_change`. Returns None for a same-status
    note, a record type the policy vocabulary does not cover (research, releases, other), and a plan
    `->executed`, which `aw ipd finalize` evaluates itself so the verdict is computed once.
    """
    from agent_workflows import attention_contract as _ac
    from agent_workflows import config as _cfg
    from agent_workflows import lifecycle_policy as _lp

    kind = _ac.canonical_artifact_type(rec.record_type)
    if kind not in ("ipd", "spec", "backlog", "prompt"):
        return None
    norm_status = normalize_target_status(target_status, rec.record_type)
    old_status = (
        normalize_target_status((rec.status or "draft"), rec.record_type)
        .strip()
        .lower()
    )
    if old_status == norm_status.strip().lower():
        return None
    if rec.record_type == "plans" and norm_status == "executed":
        return None
    eff_root = repo_root if repo_root is not None else _repo_root_of(rec.path)
    actor = getattr(args, "actor", None) or "aw set"
    by_human = bool(getattr(args, "by_human", False))
    automated = policy_caller_is_automated(
        actor, by_human=by_human, target_status=norm_status, env=env
    )
    review_cache: list[tuple[bool, int]] = []

    def _review_inputs() -> tuple[bool, int]:
        if not review_cache:
            review_cache.append(_policy_review_findings(rec, eff_root, norm_status))
        return review_cache[0]

    state = _lp.ConditionState(
        is_automated=automated,
        by_human=by_human,
        has_approval_field=(
            rec.record_type == "plans" and norm_status == "approved" and by_human
        ),
        blocking_open_questions=lambda: _policy_blocking_questions(
            rec, eff_root, norm_status, args
        ),
        nonblocking_open_questions=lambda: _policy_nonblocking_questions(
            rec, eff_root, norm_status
        ),
        review_findings_at_or_above_threshold=lambda: _review_inputs()[0],
        review_findings_below_threshold=lambda: _review_inputs()[1],
    )
    return _lp.evaluate_transition(
        kind,
        old_status,
        norm_status,
        state,
        lambda: _cfg.read_lifecycle_automation_policy(eff_root),
        _policy_override_from_args(args),
        actor=actor,
    )


def format_policy_refusal(verdict: Any) -> str:
    """Operator-facing text for a REFUSE verdict: the closure kind first, then the remedy if any."""
    kind = getattr(verdict, "closure_kind", None) or "refused"
    text = f"lifecycle policy refused ({kind}): {getattr(verdict, 'reason', '')}"
    remedy = getattr(verdict, "remedy_flag", None)
    if remedy:
        text += f". To open it for this call, pass {remedy} (recorded in history)."
    return text


def _spec_implemented_worker_refusal(
    rec: ArtifactRecord,
    norm_status: str,
    *,
    env: Mapping[str, str] | None = None,
) -> str | None:
    """Return a fail-closed refusal when a managed worker lane attempts ``spec:*->implemented``.

    Invariant C-8 (spec ``96neb-muh63`` Sections 4.1 and 6.4; backlog ``24nub-wum69``): a managed
    worker lane (``AW_EXECUTION_ROLE=worker``) must not self-declare a specification implemented,
    regardless of ``--evidence`` or ``--policy-allow``.
    """
    if rec.record_type != "specs" or norm_status.strip().lower() != "implemented":
        return None
    import os as _os

    from agent_workflows import ipd_lifecycle as _life

    if not _life.worker_role_active(_os.environ if env is None else env):
        return None
    return (
        "refusing spec -> implemented under worker-role invariant C-8 "
        "(AW_EXECUTION_ROLE=worker): a managed worker lane may not mark a specification "
        "implemented regardless of --evidence or --policy-allow; deterministic tool-owned "
        "closeout or a non-worker caller owns this transition"
    )


def validate_transition_allowed(
    rec: ArtifactRecord,
    target_status: str,
    args: argparse.Namespace,
    repo_root: Path | None = None,
    *,
    env: Mapping[str, str] | None = None,
) -> tuple[bool, str | None]:
    """Validate that the target status is valid and permitted for the record.

    ``repo_root`` is OPTIONAL and defaults to walking up from ``rec.path``, so every existing caller
    keeps working unchanged. It exists for the apprvguard 90cig-mux28 approval gate below, which must
    locate the typed review artifacts under ``.aw/records/reviews/``; the caller in
    ``run_set_command`` already holds the resolved root and passes it, and the walk-up is only the
    fallback for a direct caller that does not.
    """
    norm_status = normalize_target_status(target_status, rec.record_type)
    valid_statuses = TYPE_STATUSES.get(rec.record_type, set())

    # relexempt 76war-xos50 E-05: validate release exemption flags
    _rel_exempt_kind = getattr(args, "release_exempt_kind", None)
    _rel_exempt_ref = getattr(args, "release_exempt_ref", None)
    if _rel_exempt_kind is not None or _rel_exempt_ref is not None:
        from agent_workflows import backlog as _backlog

        _exempt_err = _backlog.validate_release_exempt_flags(
            "aw set", _rel_exempt_kind, _rel_exempt_ref
        )
        if _exempt_err:
            return False, _exempt_err
    # resstatus Order 01 (62pin-xan53) E-09: research-specific validation
    if rec.record_type == "research":
        if (
            norm_status in _research_contract.SHARDED_STATUSES
            or target_status.strip().lower() in _research_contract.SHARDED_STATUSES
        ):
            target_id = rec.id6 or rec.path.name
            return (
                False,
                f"Setting research status to '{target_status}' is not supported via aw set; use 'aw research promote {target_id} --to {target_status}' instead.",
            )
        # resvocab Order 01 (99yew-tuj98) E-02: refuse hot status when record sits in cold shard
        if norm_status in _research_contract.HOT_STATUSES:
            eff_root = repo_root if repo_root is not None else _repo_root_of(rec.path)
            rec_path = rec.path if rec.path.is_absolute() else (eff_root / rec.path)
            res_root = _research_contract.resolve_research_root(eff_root)
            try:
                rel = rec_path.resolve().relative_to(res_root.resolve())
                first_seg = rel.parts[0] if rel.parts else ""
            except ValueError:
                first_seg = ""
            if first_seg in (
                _research_contract.REFERENCE_DIR,
                _research_contract.ARCHIVE_DIR,
            ):
                target_id = rec.id6 or rec.path.name
                return (
                    False,
                    f"Setting research status to '{target_status}' is not supported via aw set; use 'aw research promote {target_id} --to {target_status}' instead.",
                )
        eff_root = repo_root if repo_root is not None else _repo_root_of(rec.path)
        log_research_kind = None
        try:
            st_res = _state_for_record(rec, eff_root)
            if st_res is not None:
                log_research_kind = (getattr(st_res, "fields", None) or {}).get(
                    "research_kind"
                )
        except Exception:
            log_research_kind = None
        is_prompt = (
            log_research_kind == "research-prompt"
            or rec.path.name.endswith(".research-prompt.md")
            or "- Kind: research-prompt" in rec.raw_text
            or "kind: research-prompt" in rec.raw_text
        )
        if is_prompt and norm_status in _research_contract.HOT_STATUSES:
            return (
                False,
                "a research-prompt carries no hot status; its pipeline position is derived",
            )

    if norm_status not in valid_statuses:
        return (
            False,
            f"Status '{target_status}' is not valid for {rec.record_type} (valid: {sorted(valid_statuses)})",
        )

    # Type-specific validation
    _sentinel_override = getattr(args, "allow_unresolvable_release_sentinel", None)
    if _sentinel_override is not None and not _sentinel_override.strip():
        return (
            False,
            "--allow-unresolvable-release-sentinel requires a non-empty justification",
        )

    if rec.record_type == "releases":
        eff_root = repo_root if repo_root is not None else _repo_root_of(rec.path)
        old_status = (
            normalize_target_status((rec.status or "planned"), "releases")
            .strip()
            .lower()
        )
        if old_status == "planned" and norm_status != "planned":
            from agent_workflows import releases as _releases

            sentinel_res = _releases.resolve_release_outcome(eff_root, "next")
            planned_paths = [p.resolve() for p in sentinel_res.paths]
            rec_resolved = rec.path.resolve()
            if rec_resolved in planned_paths and len(planned_paths) == 1:
                count = _releases.count_blocks_release_sentinel(eff_root)
                if count > 0 and _sentinel_override is None:
                    return (
                        False,
                        f"transitioning {rec.path.name} to '{norm_status}' would leave zero planned releases, "
                        f"causing {count} record(s) with '- Blocks-Release: next' to dangle. "
                        f"Create the successor first with 'aw releases new --version <X.Y.Z> --summary ... --apply' "
                        f"or pass --allow-unresolvable-release-sentinel '<justification>'",
                    )

    if rec.record_type == "specs":
        from agent_workflows import attention_contract as ac

        old_status = rec.status
        if old_status is None:
            return (
                False,
                "spec has no `- Status:` bullet to transition; add one via migration first",
            )
        if old_status and old_status != norm_status:
            if not ac.transition_allowed(old_status, norm_status):
                return False, f"Illegal spec transition {old_status} -> {norm_status}"
            worker_refusal = _spec_implemented_worker_refusal(rec, norm_status, env=env)
            if worker_refusal is not None:
                return False, worker_refusal
            auth = ac.TRANSITION_AUTHORITY.get(f"->{norm_status}", {})
            if (auth.get("by_human") or auth.get("human_token")) and not getattr(
                args, "by_human", False
            ):
                from agent_workflows import term as _term

                is_interactive = (
                    _term.stdin_is_interactive()
                    and not getattr(args, "agent", False)
                    and not getattr(args, "as_agent", False)
                    and not getattr(args, "json", False)
                )
                if is_interactive:
                    args.by_human = True
                if not getattr(args, "by_human", False):
                    return (
                        False,
                        f"{old_status} -> {norm_status} is a human-only transition; pass --by-human to attest (and record) that a human approved it. Use --message to say who/how.",
                    )
            # revsweep 27xuw-yag50 E-04: the `->reviewed` ATTESTATION, on THIS surface too. The positional
            # `aw specs set reviewed <selector>` spelling routes HERE while the `--status` spelling
            # routes to the forked `specs.run_set`, exactly as the approval gate below documents, so a
            # gate installed in only one of them is bypassed by choosing the other. Both call the SAME
            # `specs._review_attestation_refusal`, which in turn delegates the judgement to the one
            # shared `review_findings.review_attestation_missing` predicate: one rule, one message,
            # three consumers (both setters and `aw check`).
            if ac.TRANSITION_AUTHORITY.get(f"->{norm_status}", {}).get("review_record"):
                from agent_workflows import specs as _specs

                reason = _specs._review_attestation_refusal(
                    rec.path, rec.raw_text, repo_root=repo_root
                )
                if reason is not None:
                    return False, reason
            # gateparity 75nej-yat30 E-01: the `->implemented` EVIDENCE GATE, on THIS surface too. The
            # positional `aw specs set implemented <selector>` spelling and the untyped `aw set`
            # surfaces route HERE while the `--status` spelling routes to `specs.run_set`. Both call
            # the SAME `specs._evidence_resolvable` predicate: one rule, one gate, consumed across
            # both surfaces. Guarded by `old_status != norm_status` above so a NO-OP re-set is not
            # retroactively refused.
            if auth.get("evidence"):
                from agent_workflows import specs as _specs

                ev = getattr(args, "evidence", None)
                if not ev or not _specs._evidence_resolvable(
                    rec.path, ev, repo_root=repo_root
                ):
                    return (
                        False,
                        f"{old_status} -> {norm_status} requires a resolvable --evidence citation "
                        "(an existing .aw/records/plans/executed/ IPD path)",
                    )
            if norm_status == "implemented":
                from agent_workflows import specs as _specs

                deferred_reason = _specs._deferred_ids_refusal(rec.path, rec.raw_text)
                if deferred_reason is not None:
                    return False, deferred_reason

    if rec.record_type == "plans":
        from agent_workflows import ipd_lifecycle as _life

        # ipdsetback 23sus-kod91 E-03/E-04: THE PLAN TRANSITION GATE.
        # THE SITE IS LOAD-BEARING: this function is reached by BOTH real spellings (`aw set` and
        # `aw ipd set` both dispatch into `status_set.run_set_command`, which calls it in its pre-flight
        # loop), so one delegation here cannot be dodged by choosing another spelling. It lands inside
        # the established "Refusing before making changes" all-or-nothing batch contract (default
        # behavior; partial batch application is available via --skip-refused or interactive confirmation
        # per IPD 19taq-qev72), before the dry-run branch and before any write.
        #
        # FIVE REFUSALS-TO-REFUSE ARE MANDATORY:
        # (1) Treat `unknown target status` as NOT-A-REFUSAL and fall through: `superseded`,
        #     `not-executed`, and `reusable` are absent from `_PLAN_STATUS_RANKS`, and refusing them
        #     would break legitimate retirement / off-sequence moves (E-02's OFF-SEQUENCE class).
        # (2) Do NOT pass `actor=`: that argument makes every `-> executed` target fail as
        #     `unauthorized terminal transition` for the setter's default actor.
        # (3) Do NOT re-list the legal backward edges here: consult `_LEGAL_BACKWARD_EDGES` through
        #     the predicate, never a second copy, avoiding desync.
        # (4) SKIP A NORMALIZED `-> executed` TARGET ENTIRELY (F-06b): the finalize delegation sits
        #     DOWNSTREAM of this site in `run_set_command`. Without this skip, this gate would preempt
        #     it and convert its exit 2 actor refusal into an exit 1 transition refusal on
        #     `draft`/`to-review -> executed`.
        # (5) CASE-FOLD THE SOURCE through `normalize_target_status(rec.status, "plans")` (F-06c):
        #     `read_artifact_record` captures the on-disk token verbatim and `_status_rank` is a bare
        #     dict lookup, so an uppercase `- Status: APPROVED` measures `ok=True` without folding,
        #     and 25 live plans carry one.
        #
        # TERMINAL-SOURCE CARVE-OUT (E-04, PR-802): Stand aside for the WHOLE terminal-source class
        # unconditionally, so the shipped terminal-reopen guard downstream keeps sole ownership of it.
        # Keying the carve-out on the flag would preempt the bare terminal case with exit 1 instead of 2.
        # The terminal set is derived from `_plans_mod.TERMINAL`, never a re-listed literal.
        raw_source = rec.status or ""
        source_status = normalize_target_status(raw_source, "plans").strip().lower()

        if source_status and source_status != norm_status:
            terminal_statuses = {s.strip().lower() for s in _plans_mod.TERMINAL}
            is_terminal_source = source_status in terminal_statuses
            is_target_executed = norm_status == "executed"

            if not is_terminal_source and not is_target_executed:
                ok, reason = _life.validate_transition(source_status, norm_status)
                if not ok:
                    if not (reason and reason.startswith("unknown target status")):
                        return False, f"Illegal plan transition: {reason}"

    # apprvguard Order 01 (90cig-mux28): THE APPROVAL GATE. Until this existed, reaching `approved` - the
    # state that LICENSES EXECUTION - required only that the status token be spelled correctly. On
    # 2026-08-30 a blanket "I APPROVE all the reviewed IPDs" therefore swept FIVE plans whose own
    # newest review said `REJECT - NEEDS REPLAN` into `approved`, and only an unrelated pre-execution
    # gate firing for an unrelated reason stopped them from rebuilding shipped subsystems.
    #
    # Keyed on `ipd_schema.READY_TO_EXECUTE`, DERIVED and never re-listed: both `approved` and
    # `auto-approved` license execution, so a gate keyed on the literal `approved` would leave the
    # automated tier ungated AT THE SETTER (90cig-mux28 D3). `--full-auto` does check a predicate before
    # calling `aw set auto-approved`, but that guard lives in the CALLER, and a caller-side check is
    # exactly what a DIFFERENT caller skips - which is this gate's whole thesis.
    #
    # The pre-flight loop in `run_set_command` calls this for EVERY matched record before any write,
    # so a batch containing one rejected plan approves NONE of them, rather than partially applying.
    #
    # SPECS ARE GATED HERE TOO, and leaving them out was a real bypass caught in validation: the
    # POSITIONAL `aw specs set approved <selector>` spelling routes to THIS function while the
    # `--status` spelling routes to the forked `specs.run_set` (E-07), so gating only plans here left
    # the positional spec spelling approving a spec over a blocking open question that the other
    # spelling refused. `READY_TO_EXECUTE` is a PLAN vocabulary (`auto-approved` is not a spec
    # status), so the two types are tested separately rather than by one union that would imply a
    # spec can be `auto-approved`.
    _gated_approval = (
        rec.record_type == "plans" and norm_status in _ipd_schema.READY_TO_EXECUTE
    ) or (rec.record_type == "specs" and norm_status == "approved")
    if _gated_approval:
        from agent_workflows import plan_readiness as _readiness

        refusals = _readiness.approval_refusals(
            repo_root if repo_root is not None else _repo_root_of(rec.path),
            rec.path,
            rec.raw_text,
            allow_open_questions=bool(getattr(args, "allow_open_questions", False)),
        )
        if refusals:
            lines = [
                f"refusing to set {norm_status} for {'plan' if rec.record_type == 'plans' else 'spec'} {rec.id6 or rec.path.name}:"
            ]
            for r in refusals:
                lines.append(f"  - {r}")
            return False, "\n".join(lines)

    # planprio 17mox-xoc89 E-11: THE PRIORITY / WORK-KIND BACKSTOP. Both are decided where the work is first
    # recorded (the backlog item, or `aw ipd scaffold`, which refuses without them) and the lint gate
    # blocks an undecided value from `review-finalize` on, so on a healthy path this NEVER FIRES
    # (maintainer ruling 2026-09-24). It exists because approval is the state that licenses
    # execution: without it a hand-written plan still carrying `unresolved` would be approved into a
    # plan the pre-execution gate then refuses, silently, in an unattended run. A value passed in the
    # SAME call (`--priority`/`--work-kind`) counts, since `apply_status_change` writes it.
    if rec.record_type == "plans" and norm_status in _ipd_schema.READY_TO_EXECUTE:
        _undecided = plan_priority_work_kind_problems(
            _state_for_record(rec, repo_root),
            priority=getattr(args, "priority", None),
            work_kind=getattr(args, "work_kind", None),
        )
        if _undecided:
            target_id = rec.id6 or rec.path.name
            lines = [f"refusing to set {norm_status} for plan {target_id}:"]
            for prob in _undecided:
                lines.append(f"  - {prob}")
            lines.append(
                f"These are decided when the work is first recorded (the backlog item, or `aw ipd scaffold`); "
                f"set them with `aw ipd set {norm_status} {target_id} --priority ... --work-kind ...`."
            )
            return False, "\n".join(lines)

    if rec.record_type == "plans" and norm_status in (
        "to-review",
        "reviewed",
        "approved",
        "auto-approved",
    ):
        _cur_plan_status = (
            normalize_target_status(rec.status or "draft", "plans").strip().lower()
        )
        if _cur_plan_status != norm_status:
            _plan_state_for_gate = _state_for_record(rec, repo_root)
            _scope_problems = plan_scope_paths_problems(
                _plan_state_for_gate,
                scope_paths=getattr(args, "scope_paths", None),
                require_present=(norm_status in _ipd_schema.READY_TO_EXECUTE),
            )
            if _scope_problems:
                target_id = rec.id6 or rec.path.name
                lines = [f"refusing to set {norm_status} for plan {target_id}:"]
                for prob in _scope_problems:
                    lines.append(f"  - {prob}")
                lines.append(
                    f"Declare repo-relative paths with `aw ipd scope set {target_id} <paths...>` "
                    f"or `aw ipd set {norm_status} {target_id} --scope-paths <paths>`."
                )
                return False, "\n".join(lines)

            _override_deps = getattr(args, "item_dependencies", None)
            _eff_deps = (
                str(_override_deps).strip()
                if _override_deps is not None
                else read_item_dependencies_value(_plan_state_for_gate)
            )
            if _eff_deps is not None:
                _eff_deps_s = _eff_deps.strip()
                target_id = rec.id6 or rec.path.name
                if _eff_deps_s == _ipd_schema.ITEM_DEPENDENCIES_UNRESOLVED:
                    return False, (
                        f"refusing to set {norm_status} for plan {target_id}:\n"
                        f"  - {_ipd_schema.RULE_IPD_DEP_UNRESOLVED}: Item-Dependencies is still "
                        "the `unresolved` scaffold sentinel\n"
                        f"Resolve it with `aw ipd dependencies set {target_id} none|<edge...>` "
                        f"or `aw ipd set {norm_status} {target_id} --dependencies none|<edge...>`."
                    )
                if _override_deps is not None:
                    if _eff_deps_s not in ("", "-", _ipd_schema.ITEM_DEPENDENCIES_NONE):
                        _parsed_ov, _rdy_ov, _err_ov = (
                            _ipd_schema.parse_item_dependencies(_eff_deps_s)
                        )
                        if _err_ov is not None:
                            return False, (
                                f"refusing to set {norm_status} for plan {target_id}:\n"
                                f"  - {_err_ov}"
                            )
                        from agent_workflows import check_engine as _ce

                        _fed_idx = _ce.build_federated_dependency_index(repo_root)
                        _norm_ov = [
                            _ipd_schema.normalize_self_qualified(
                                _e, _fed_idx.local_project
                            )
                            for _e in _parsed_ov
                        ]
                        _res_ov = resolve_dependency_edge_targets(
                            repo_root, _norm_ov, fed_index=_fed_idx
                        )
                        _ov_problems = [
                            detail
                            for _bucket in (
                                _res_ov.undeclared_peer,
                                _res_ov.ambiguous_peer,
                                _res_ov.ambiguous,
                                _res_ov.unavailable,
                                _res_ov.dangling,
                            )
                            for _canon, detail in _bucket
                        ]
                        if _ov_problems:
                            lines = [
                                f"refusing to set {norm_status} for plan {target_id}:"
                            ]
                            for _prob in _ov_problems:
                                lines.append(f"  - {_prob}")
                            lines.append(
                                f"Resolve with `aw ipd dependencies set {target_id} none|<edge...>` "
                                f"or `aw ipd set {norm_status} {target_id} --dependencies none|<edge...>`."
                            )
                            return False, "\n".join(lines)
                else:
                    from agent_workflows import check_engine as _ce

                    _plan_text = rec.raw_text
                    if not _plan_text and rec.path.is_file():
                        _plan_text = rec.path.read_text(
                            encoding="utf-8", errors="replace"
                        )
                    _dep_findings = _ce.evaluate_ipd_dependencies(
                        repo_root,
                        phase="review-readiness",
                        plans=[(rec.path, _plan_text)],
                    )
                    _my_findings = [f for f in _dep_findings if f.severity == "error"]
                    if _my_findings:
                        lines = [f"refusing to set {norm_status} for plan {target_id}:"]
                        for f in _my_findings:
                            lines.append(f"  - {f.rule}: {f.message}")
                        lines.append(
                            f"Resolve with `aw ipd dependencies set {target_id} none|<edge...>` "
                            f"or `aw ipd set {norm_status} {target_id} --dependencies none|<edge...>`."
                        )
                        return False, "\n".join(lines)

            # oqv2scaffold `54suy-gox90` E-04: refuse post-cutover plans carrying legacy Markdown
            # `### OQ-*` blocks or non-human (`executor`/`agent`) owners before advancing to
            # `to-review`, `reviewed`, `approved`, or `auto-approved` (IPD-Q503).
            from agent_workflows import ipd_lint as _ipd_lint
            from agent_workflows import open_questions as _oq

            _eff_root = repo_root if repo_root is not None else _repo_root_of(rec.path)
            _rec_path = rec.path if rec.path.is_absolute() else (_eff_root / rec.path)
            _plan_date = _ipd_lint._resolve_state_date(
                _plan_state_for_gate, path=_rec_path
            )
            if _oq.plan_requires_v2_open_questions(_eff_root, _plan_date):
                _oq_plan_text = rec.raw_text
                if not _oq_plan_text and _rec_path.is_file():
                    _oq_plan_text = _rec_path.read_text(
                        encoding="utf-8", errors="replace"
                    )
                _oq_target_id = rec.id6 or rec.path.name
                _oq_ctx = _meta_context_for_record_path(_eff_root, _rec_path)
                _unified_oqs = _oq.unified_open_questions(
                    _eff_root,
                    _rec_path,
                    _oq_plan_text or "",
                    artifact_id=rec.id6,
                    project_context=_oq_ctx,
                )
                _oq_v2_diags = [
                    d
                    for d in _ipd_lint.check_open_questions_list(
                        _unified_oqs,
                        enforce_v2=True,
                        plan_id=_oq_target_id,
                    )
                    if d.code == _ipd_lint.C_OQ_V2_REQUIRED
                ]
                if _oq_v2_diags:
                    lines = [f"refusing to set {norm_status} for plan {_oq_target_id}:"]
                    for d in _oq_v2_diags:
                        lines.append(f"  - {d.code}: {d.message}")
                    lines.append(
                        f"Record structured human open questions with "
                        f"`aw oq add {_oq_target_id} --from-json <FILE|->` and remove "
                        "legacy Markdown `### OQ-*` blocks or non-human owner entries."
                    )
                    return False, "\n".join(lines)

    if rec.record_type == "backlog":
        from agent_workflows import attention_contract as _ac

        # ORDERING CONSEQUENCE: this pre-flight loop runs BEFORE the evaluate_blocking_close
        # loop in run_set_command. A request that is BOTH an illegal transition and an
        # illegitimate release-gate close will now report the TRANSITION refusal and not
        # the gate refusal. Both exit 1, so no exit code changes; only the message does.
        #
        # THREE COMPOSITION CONSTRAINTS:
        # (1) SKIP THE SELF-EDGE: X -> X returns ok=True for every backlog status (measured).
        #     aw backlog note exists so annotation does not need a transition call;
        #     a same-status set is documented misuse, not an invalid transition error.
        # (2) CASE-FOLD THE SOURCE: read_artifact_record captures - Status: token verbatim;
        #     an uppercase - Status: DONE would bypass an unfolded check (matching plans).
        #     Live corpus measured zero non-canonical tokens, so this is prophylactic.
        raw_source = rec.status or ""
        old_status = normalize_target_status(raw_source, "backlog").strip().lower()

        if old_status and old_status != norm_status:
            if not _ac.backlog_transition_allowed(old_status, norm_status):
                return (
                    False,
                    f"illegal transition {old_status} -> {norm_status}. Illegal backlog transition {old_status} -> {norm_status}",
                )

    # setdispgate 26xic-yoy47 E-02: validate typed gate pair for gate-carrying record types
    # (specs -> deferred, backlog -> blocked). Replaces the former presence-only backlog arm.
    gate_status = _GATE_STATUS_BY_TYPE.get(rec.record_type)
    if gate_status is not None and norm_status == gate_status:
        current_status = (
            normalize_target_status(rec.status or "", rec.record_type).strip().lower()
        )
        gk = getattr(args, "gate_kind", None)
        gr = getattr(args, "gate_ref", None)
        gs = getattr(args, "gate_summary", None)
        has_gate_flags = (gk is not None) or (gr is not None) or (gs is not None)
        is_transition_in = current_status != gate_status
        if is_transition_in or has_gate_flags:
            from agent_workflows import attention_contract as _ac

            gate_err = _ac.validate_gate_flags("aw set", gk, gr, gs)
            if gate_err:
                return False, gate_err

    # THE ACTOR SHAPE GATE (plan 58vog-kom81 E-07). Refused HERE, in the shared pre-flight, so the CLI
    # reports a one-line refusal BEFORE any record in the batch is written; `apply_status_change`
    # raises on the same condition as the fail-closed backstop for a direct caller that skips this
    # pre-flight. Both delegate to the ONE validator (`attention_contract.actor_refusal`).
    #
    # WHY THIS IS THE HIGH-VALUE GUARD, and not merely tidiness. A parenthesized actor makes the
    # history record unparseable to `plan_readiness._HISTORY_RECORD_PARTS_RE`, so
    # `is_review_history_entry` returns False, so `newest_verdict` returns None, so the approval gate
    # directly above emits ZERO refusals. Reproduced end to end before this landed: writing
    # `reviewed` with a parenthesized actor and the message `/plan-review: REJECT - NEEDS REPLAN`,
    # then `aw set approved --by-human`, EXITED 0 and wrote `- Status: approved`, while the identical
    # sequence with a slash-form actor EXITED 1 with "This refusal has NO override." A formatting
    # accident therefore silently converted the one un-overridable approval refusal into a no-op -
    # precisely the failure this gate was built after. Plan 58vog-kom81 E-08 also widened that reader, so
    # the hole is closed from both ends: old lines now parse, and new ones cannot take this shape.
    #
    # An actor is only refused when one was PASSED. An absent `--actor` falls back to the default
    # `aw set` further down in `apply_status_change`, which is parenthesis-free by construction, so
    # this never fires on the common no-flag path.
    _passed_actor = getattr(args, "actor", None)
    if _passed_actor is not None and str(_passed_actor).strip():
        from agent_workflows import attention_contract as _ac

        _actor_problem = _ac.actor_refusal(str(_passed_actor))
        if _actor_problem is not None:
            return False, _actor_problem

    # lifepol `73gon-zom99` E-02: THE LIFECYCLE AUTOMATION POLICY (spec `96neb-muh63` 6.1-6.4, 7.1, 7.3).
    # Consulted LAST, after every shipped gate above has had its say, so an existing refusal keeps its
    # own wording and the policy only adds closures. Refused here, in the shared pre-flight, so a batch
    # containing one refused record writes none of them.
    _verdict = evaluate_status_policy(rec, target_status, args, repo_root, env=env)
    if _verdict is not None and not _verdict.permitted:
        return False, format_policy_refusal(_verdict)

    return True, None


def same_status_message_is_duplicate(
    text: str,
    *,
    status: str,
    date: str,
    message: str,
    history_events: list[dict] | None = None,
) -> bool:
    """Whether writing ``message`` as a ``status``/``date`` record would merely REPEAT the newest one.

    True when the artifact's NEWEST existing history record already carries the same status token
    (or ``same-status`` tag), the same date, and a byte-identical message. Pure; ``text`` is whole artifact text.

    THE NEWEST RECORD READS THROUGH :func:`artifact_meta.history_records` (plan ``84wan-gut72``, Set
    ``histdedup``), or through ``history_events`` from ``meta/<id6>.jsonl`` when supplied on a
    post-cutover log-format record. The predicate must judge against exactly the records the writer
    will preserve; reading through the shared reader prevents judging an indented-only line as a
    duplicate when the writer cannot preserve it.

    WHY THIS PREDICATE EXISTS (plan ``36hub-bih34`` E-01, finding F-10; plan ``37pes-bow14`` E-03, finding F-9).
    Making a same-status write record its history - the ``35pum-duq59`` fix - cannot key on message
    PRESENCE alone or bypass defaulted messages, because that grows duplicate history on idempotent
    re-assertions or repeated metadata writes. Both explicit ``--message`` and defaulted same-status
    records are deduplicated here against the newest existing entry.

    DELIBERATELY COMPARED AGAINST THE NEWEST RECORD ONLY, not against every record in the file. The
    rule must distinguish "I am re-asserting the state I just asserted" (silent) from "I am adding a
    new note" (recorded), and a genuinely new note that happens to reuse an older wording is the
    SECOND case. Scanning the whole file would refuse it, which is the ``35pum-duq59`` defect wearing a
    different hat. The ACTOR is deliberately NOT compared either: the same note re-asserted under a
    different actor string is still the same note.
    """

    if history_events:
        last = history_events[-1]
        ev_day = str(last.get("observed_day") or last.get("at") or "")[:10]
        op = str(last.get("op") or "")
        if op == "transition":
            mid = str(last.get("to") or "").strip()
        elif op == "note":
            mid = "same-status"
        elif op == "create":
            mid = str((last.get("fields") or {}).get("status") or "").strip()
        else:
            mid = op
        status_match = (
            (mid == status) or (mid == "same-status") or (status == "same-status")
        )
        return (
            ev_day == date
            and status_match
            and str(last.get("message") or "").strip() == (message or "").strip()
        )

    from agent_workflows import artifact_meta as _meta
    from agent_workflows import plan_readiness as _readiness

    newest = _meta._newest_history_record(_meta.history_records(text).records)
    if newest is None:
        return False
    # The SHARED record parser, not a second copy of the grammar: `plan_readiness` already owns it and
    # `attention_contract.actor_refusal` exists because that shape is a contract rather than a habit.
    m = _readiness._HISTORY_RECORD_PARTS_RE.match(newest)
    if m is None:
        return False
    mid = m.group("mid").strip()
    status_match = (
        (mid == status) or (mid == "same-status") or (status == "same-status")
    )
    return (
        m.group("date") == date
        and status_match
        and m.group("msg").strip() == (message or "").strip()
    )


class StatusChangeResult(tuple):
    """Result of apply_status_change: a 2-tuple (dest_path, norm_status) with rewritten_paths and optional warning attributes."""

    def __new__(
        cls,
        dest_path: Path,
        norm_status: str,
        rewritten_paths: list[str] | None = None,
        warning: str | None = None,
        unreviewed_overridden: bool = False,
    ):
        return super().__new__(cls, (dest_path, norm_status))

    def __init__(
        self,
        dest_path: Path,
        norm_status: str,
        rewritten_paths: list[str] | None = None,
        warning: str | None = None,
        unreviewed_overridden: bool = False,
    ) -> None:
        self.dest_path = dest_path
        self.norm_status = norm_status
        self.rewritten_paths = list(rewritten_paths or [])
        self.warning = warning
        self.unreviewed_overridden = bool(unreviewed_overridden)


def inherited_backlog_release_gate(
    carrier_blocks_release: str | None,
    repo_root: Path,
    from_backlog: str | None,
    blocks_release: str | None,
    verb_label: str = "aw set",
    quiet: bool = False,
) -> str | None:
    """The release gate a graduation INHERITS from its backlog item(s), or None (plan 24nef-poc55 E-07;
    extended to multi-ID From-Backlog by plan 54may-zog54 E-02).

    An explicit ``blocks_release`` wins, and an existing gate on the carrier is kept. When multiple
    backlog items are linked, all gated items must resolve to the same release (via
    ``check_engine._same_release``); conflicting release gates raise ``ValueError`` naming the
    conflicting items and gates.
    """
    if not from_backlog or from_backlog == "-":
        return None
    if blocks_release is not None or carrier_blocks_release is not None:
        return None
    fb_ids = _ipd_schema.parse_from_backlog_ids(from_backlog)
    if not fb_ids:
        return None
    from agent_workflows import backlog as _backlog
    from agent_workflows import check_engine as _ce

    repo_p = Path(repo_root)
    gated_items: list[tuple[str, str]] = []
    for bid in fb_ids:
        item_gate = _backlog.blocks_release_of_item(repo_p, bid)
        if item_gate:
            gated_items.append((bid, item_gate))
    if not gated_items:
        return None
    first_bid, first_gate = gated_items[0]
    for other_bid, other_gate in gated_items[1:]:
        if not _ce._same_release(repo_p, first_gate, other_gate):
            conflict_desc = ", ".join(f"{b}={g}" for b, g in gated_items)
            raise ValueError(
                f"conflicting Blocks-Release gates across --from-backlog items "
                f"({conflict_desc}); pass --blocks-release explicitly or resolve the conflict"
            )
    prefix = verb_label if verb_label.endswith(":") else f"{verb_label}:"
    if not quiet:
        if len(gated_items) == 1:
            sys.stdout.write(
                f"{prefix} inherited - Blocks-Release: {first_gate} from backlog item "
                f"{first_bid} (graduation handoff: the gate travels with the work)\n"
            )
        else:
            src_ids = ", ".join(b for b, _g in gated_items)
            sys.stdout.write(
                f"{prefix} inherited - Blocks-Release: {first_gate} from backlog items "
                f"{src_ids} (graduation handoff: the gate travels with the work)\n"
            )
    return first_gate


def inherited_superseded_release_gate(
    carrier_blocks_release: str | None,
    repo_root: Path,
    supersedes_id: str | None,
    explicit_blocks_release: str | None,
    verb_label: str = "aw set",
    quiet: bool = False,
    *,
    project_context: Any = None,
) -> str | None:
    """The release gate a replacement plan inherits from the plan it supersedes, or None.

    An explicit ``explicit_blocks_release`` (including ``"-"``) always wins, and an existing
    ``carrier_blocks_release`` on the replacement is kept. Returns None safely if the
    superseded plan cannot be read or carries no release gate.
    """
    if not supersedes_id or supersedes_id == "-":
        return None
    if explicit_blocks_release is not None or carrier_blocks_release is not None:
        return None
    from agent_workflows import artifact_meta as _am

    ctx = (
        project_context
        if project_context is not None
        else _meta_context_for_repo(Path(repo_root))
    )
    try:
        with _am.ephemeral_if_uninitialized():
            sup_state = _am.read(supersedes_id, project_context=ctx)
    except Exception:
        return None
    raw_gate = _single_field_token(
        (getattr(sup_state, "fields", None) or {}).get("blocks_release")
    )
    if not raw_gate or raw_gate == "-":
        return None
    prefix = verb_label if verb_label.endswith(":") else f"{verb_label}:"
    if not quiet:
        sys.stdout.write(
            f"{prefix} inherited - Blocks-Release: {raw_gate} from superseded plan "
            f"{supersedes_id} (supersession handoff: the gate travels with the work)\n"
        )
    return raw_gate


def _record_state(
    rec: ArtifactRecord, repo_root: Path, *, project_context: Any = None
) -> dict[str, Any]:
    """The current values of the fields the setter's events depend on, read from `artifact_meta`."""
    st = _state_for_record(rec, repo_root, project_context=project_context)
    fields = getattr(st, "fields", None)
    field_map = fields if isinstance(fields, Mapping) else {}
    state: dict[str, Any] = {}
    gk = _single_field_token(field_map.get("gate_kind"))
    state["gate_kind"] = gk
    for field in ("gate_ref", "gate_summary"):
        raw = field_map.get(field)
        state[field] = raw if isinstance(raw, str) and raw.strip() else None
    for field in ("approval", "readiness"):
        raw = field_map.get(field)
        state[field] = raw if raw is not None else None
    state["blocks_release"] = _single_field_token(field_map.get("blocks_release"))
    if rec.record_type in ("plans", "specs"):
        state["supersedes"] = _single_field_token(field_map.get("supersedes"))
    if rec.record_type == "plans":
        for field in ("attended", "main_checkout"):
            raw = field_map.get(field)
            state[field] = raw if isinstance(raw, str) and raw.strip() else None
    if rec.record_type == "backlog":
        for field in (
            "work_kind",
            "release_exempt_kind",
            "release_exempt_ref",
            "close_evidence",
            "priority",
        ):
            raw = field_map.get(field)
            state[field] = raw if isinstance(raw, str) and raw.strip() else None
    return state


def _plan_missing_review_attestation(
    rec: ArtifactRecord, repo_root: Path
) -> tuple[bool, str]:
    """Return ``(True, reason)`` when a plan has not completed ``/aw-plan-review`` or lacks ``- Readiness:``."""
    cur_status = normalize_target_status(rec.status or "draft", "plans").strip().lower()
    readiness = str(_record_state(rec, repo_root).get("readiness") or "").strip()
    if cur_status in ("draft", "to-review"):
        if not readiness:
            return (
                True,
                f"still '{cur_status}' (not yet reviewed; '- Readiness:' is missing)",
            )
        return (
            True,
            f"still '{cur_status}' (not yet reviewed)",
        )
    if not readiness:
        return (True, "missing '- Readiness:' review attestation")
    return (False, "")


_EVENT_ACTOR_STR_KEYS = frozenset(("ace", "host", "model", "variant", "run_id"))


def _build_event_actor(
    raw_actor: str | None,
    *,
    default_tool: str = "aw set",
    run_id: str | None = None,
) -> dict[str, Any]:
    """Parse a CLI or runner actor string into a ``45xew-rij49`` Section 4.2 ``actor`` mapping."""
    tokens = str(raw_actor or "").split()
    tool_tokens: list[str] = []
    kv_started = False
    actor_obj: dict[str, Any] = {}

    for tok in tokens:
        if "=" in tok:
            kv_started = True
            key, val = tok.split("=", 1)
            if not val:
                continue
            if key in _EVENT_ACTOR_STR_KEYS:
                actor_obj[key] = val
            elif key == "attempt":
                try:
                    actor_obj["attempt"] = int(val)
                except ValueError as exc:
                    raise ValueError(
                        f"actor.attempt must be an integer, got {val!r}"
                    ) from exc
            # Display-only tokens (profile=..., step=...) are not recorded on the event actor.
        elif not kv_started:
            tool_tokens.append(tok)

    tool = " ".join(tool_tokens).strip() or default_tool
    if "host" not in actor_obj:
        if tool == "aw oc" or tool.startswith("aw oc "):
            actor_obj["host"] = "oc"
        elif tool == "aw agy" or tool.startswith("aw agy "):
            actor_obj["host"] = "agy"
        elif tool == "aw codex" or tool.startswith("aw codex "):
            actor_obj["host"] = "codex"

    if run_id is not None:
        clean_run_id = str(run_id).strip()
        if clean_run_id and "run_id" not in actor_obj:
            actor_obj["run_id"] = clean_run_id

    result: dict[str, Any] = {"tool": tool}
    for k in ("ace", "host", "model", "variant", "run_id", "attempt"):
        if k in actor_obj:
            result[k] = actor_obj[k]
    return result


@dataclass
class _PreparedStatusChange:
    rec: ArtifactRecord
    dest_path: Path
    norm_status: str
    updated_text: str
    today: str
    actor: str
    message: str
    content_changed: bool
    path_changed: bool
    write_history_anyway: bool
    should_write_history: bool
    demotion_warning: str | None = None
    events: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    render: Any = None
    source_digest: str | None = None
    event_actor: dict[str, Any] = dataclasses.field(
        default_factory=lambda: {"tool": "aw set"}
    )
    event_overrides: list[str] = dataclasses.field(default_factory=list)
    unreviewed_overridden: bool = False
    preview_state: Any = None


def _staleness_root_for_record(rec_path: Path, repo_root: Path | None) -> Path:
    """Resolve the git root for review-staleness lookup, honoring companion records backends."""
    from agent_workflows import project_context

    owner = project_context.record_owner_root(rec_path) or repo_root
    is_companion = False
    if owner is not None:
        try:
            ctx = project_context.resolve_project_context(target_repo=str(owner))
            is_companion = (
                ctx.records_backend == project_context.RecordsBackend.COMPANION.value
            )
        except Exception:
            pass

    effective_root = repo_root if repo_root is not None else _repo_root_of(rec_path)
    if is_companion:
        git_root = project_context.record_git_root(rec_path)
        return git_root if git_root is not None else effective_root
    return effective_root


def _precompute_plan_staleness(
    records: Sequence[ArtifactRecord],
    repo_root: Path,
) -> dict[Path, Any]:
    """Batch-resolve review staleness once per git root for a set of plan records.

    Caches companion/git-root resolution per parent directory and calls
    ``plan_readiness.review_staleness_index`` once per root, populating both the returned
    per-path map and ``plan_readiness._STALENESS_CACHE`` for downstream ``ipd_lint`` checks.
    """
    plan_recs = [r for r in records if r.record_type == "plans"]
    if not plan_recs:
        return {}
    try:
        from agent_workflows.plan_readiness import review_staleness_index

        parent_root_cache: dict[Path, Path] = {}
        by_root: dict[Path, list[tuple[Path, Path]]] = {}
        for rec in plan_recs:
            try:
                rp = rec.path.resolve()
            except OSError:
                continue
            par = rp.parent
            staleness_root = parent_root_cache.get(par)
            if staleness_root is None:
                staleness_root = _staleness_root_for_record(rec.path, repo_root)
                parent_root_cache[par] = staleness_root
            by_root.setdefault(staleness_root, []).append((rec.path, rp))

        out: dict[Path, Any] = {}
        for staleness_root, items in by_root.items():
            stale_map = review_staleness_index(
                staleness_root, [raw_p for raw_p, _ in items]
            )
            root_resolved = staleness_root.resolve()
            for raw_p, rp in items:
                try:
                    rel_posix = rp.relative_to(root_resolved).as_posix()
                except ValueError:
                    rel_posix = raw_p.as_posix()
                out[rp] = stale_map.get(rel_posix)
        return out
    except Exception:
        return {}


def _prepare_status_change(
    rec: ArtifactRecord,
    target_status: str,
    repo_root: Path,
    args: argparse.Namespace,
    quiet: bool = False,
    close_verdict: Any = None,
    gate_root: Path | None = None,
    lane_carrier_ref: str | None = None,
    lane_carrier_path: str | None = None,
    *,
    extra_events: Sequence[Mapping[str, Any]] | None = None,
    precomputed_staleness: Mapping[Path, Any] | None = None,
    project_context: Any = None,
) -> _PreparedStatusChange:
    """Compute candidate status change in memory without modifying disk."""
    effective_gate_root = gate_root
    if effective_gate_root is None:
        _gd = getattr(args, "gate_dir", None)
        if _gd is not None:
            from agent_workflows.project_context import resolve_verb_repo_root

            effective_gate_root = resolve_verb_repo_root(_gd)
        else:
            effective_gate_root = getattr(args, "gate_root", None)
    if effective_gate_root is None:
        effective_gate_root = repo_root

    effective_lane_carrier_ref = (
        lane_carrier_ref
        if lane_carrier_ref is not None
        else getattr(args, "lane_carrier_ref", None)
    )
    effective_lane_carrier_path = (
        lane_carrier_path
        if lane_carrier_path is not None
        else getattr(args, "lane_carrier_path", None)
    )

    norm_status = normalize_target_status(target_status, rec.record_type)
    curr_rec_status = rec.status
    if curr_rec_status is None and rec.record_type == "prompts":
        from agent_workflows import artifact_meta as _meta

        if _meta.has_prompt_metadata_comment(rec.raw_text):
            curr_rec_status = _meta.read_text(
                rec.raw_text.split("\n", 1)[0], record_type="prompt"
            ).legacy_raw_status
    old_status = (
        normalize_target_status((curr_rec_status or "draft"), rec.record_type)
        .strip()
        .lower()
    )
    is_same_status = old_status == norm_status.strip().lower()
    # E-02 / 13nor-yaz62 E-09: Carry --history-date override into shared engine, type-scoped to specs, preserving UTC default
    if rec.record_type == "specs" and getattr(args, "history_date", None):
        _spec_date_refusal(repo_root)
        today = str(args.history_date)
    else:
        today = _core.utc_history_date()

    untooled_transition = False
    if is_same_status:
        if rec.record_type == "specs":
            status_tag = norm_status
            default_message = f"status set to {norm_status}"
        elif rec.record_type == "backlog":
            status_tag = "same-status"
            default_message = f"status -> {norm_status}"
        else:
            status_tag = "same-status"
            default_message = f"status unchanged ({norm_status})"
        if rec.record_type == "plans":
            try:
                from agent_workflows import artifact_meta as _meta
                from agent_workflows import check_engine as _ce
                from agent_workflows import project_context as _proj_ctx

                git_root = _proj_ctx.record_git_root(rec.path)
                if git_root is not None:
                    git_root_res = git_root.resolve()
                    # In unversioned home backend, ignore any accidental ancestor .git outside AW_HOME.
                    try:
                        _pctx = _proj_ctx.resolve_project_context(
                            target_repo=str(repo_root)
                        )
                        _eff_home = getattr(_pctx, "effective_aw_home", None)
                        _rec_dir = _pctx.logical_roots.get("records")
                        if (
                            getattr(_pctx, "records_backend", None)
                            == _proj_ctx.RecordsBackend.HOME.value
                            and _eff_home
                            and _rec_dir
                            and rec.path.resolve().is_relative_to(
                                Path(_rec_dir).resolve()
                            )
                            and not git_root_res.is_relative_to(
                                Path(_eff_home).resolve()
                            )
                            and not (git_root_res / ".git").is_file()
                        ):
                            git_root = None
                    except Exception:
                        pass
                if git_root is not None:
                    git_root_res = git_root.resolve()
                    rel = rec.path.resolve().relative_to(git_root_res).as_posix()
                    ctx = _ce._git_read_at_context(git_root_res, rel_path=rel)
                    head_state = None
                    with _meta.ephemeral_if_uninitialized():
                        if rec.id6 and _core.is_valid_artifact_id(rec.id6):
                            res = _meta.read_at(
                                rec.id6, "HEAD", project_context=ctx, path_hint=rel
                            )
                            if res.kind == "ok" and res.state is not None:
                                head_state = res.state
                        if head_state is None:
                            fallback = _meta.read_path_at(
                                rel, "HEAD", project_context=ctx
                            )
                            if fallback.kind == "ok" and fallback.state is not None:
                                head_state = fallback.state
                    head_status = _ce._plan_status_from_state(head_state)
                    if head_status is not None:
                        norm_head = (
                            normalize_target_status(head_status, "plans")
                            .strip()
                            .lower()
                        )
                        if norm_head != norm_status.strip().lower():
                            status_tag = norm_status
                            default_message = f"status set to {norm_status}"
                            untooled_transition = True
            except Exception:
                pass
    else:
        status_tag = norm_status
        default_message = f"status set to {norm_status}"

    _is_backward_plan = False
    _demotion_warning: str | None = None
    _plan_stale: Any = None
    if rec.record_type == "plans":
        from agent_workflows.ipd_lifecycle import _LEGAL_BACKWARD_EDGES

        if (old_status, norm_status) in _LEGAL_BACKWARD_EDGES:
            _is_backward_plan = True
            reason = (getattr(args, "message", None) or "").strip()
            plan_id = rec.id6 or rec.path.name
            if old_status in ("approved", "auto-approved"):
                _demotion_warning = f"DEMOTED {plan_id}: {old_status} -> {norm_status}: APPROVAL WITHDRAWN: {reason}"
                message = f"demoted {old_status} -> {norm_status}: APPROVAL WITHDRAWN: {reason}"
            else:
                _demotion_warning = (
                    f"DEMOTED {plan_id}: {old_status} -> {norm_status}: {reason}"
                )
                message = f"demoted {old_status} -> {norm_status}: {reason}"
        else:
            message = getattr(args, "message", None) or default_message
        if norm_status == "approved":
            try:
                from agent_workflows import review_basis as _rb

                stale = None
                _used_precomputed = False
                if precomputed_staleness is not None:
                    try:
                        _rp = rec.path.resolve()
                    except OSError:
                        _rp = rec.path
                    if _rp in precomputed_staleness:
                        stale = precomputed_staleness[_rp]
                        _used_precomputed = True
                if not _used_precomputed:
                    from agent_workflows.plan_readiness import review_staleness_index

                    staleness_root = _staleness_root_for_record(rec.path, repo_root)
                    stale_map = review_staleness_index(staleness_root, [rec.path])
                    try:
                        rel_posix = (
                            rec.path.resolve()
                            .relative_to(staleness_root.resolve())
                            .as_posix()
                        )
                    except ValueError:
                        rel_posix = rec.path.as_posix()
                    stale = stale_map.get(rel_posix)
                _plan_stale = stale
                if stale:
                    plan_id = rec.id6 or rec.path.name
                    reasons_text = ", ".join(stale.reasons)
                    oq_text = (
                        f" ({', '.join(stale.question_ids)})"
                        if stale.question_ids
                        else ""
                    )
                    short_hash = stale.reviewed_commit[:8]
                    hint_host = _rb.rereview_host()
                    stale_warn = (
                        f"review may be stale for {plan_id}: {reasons_text}{oq_text} since {short_hash}; "
                        f"to re-review: aw {hint_host} review {plan_id} --yes"
                    )
                    if _demotion_warning:
                        _demotion_warning = f"{_demotion_warning}\n{stale_warn}"
                    else:
                        _demotion_warning = stale_warn
            except Exception:
                pass
            try:
                from agent_workflows import (
                    artifact_meta as _sum_am,
                    plan_readiness as _sum_pr,
                )

                _sum_id = rec.id6 or _sum_am.read_mirror_id6(rec.raw_text or "")
                if _sum_id:
                    _sum_ctx = _meta_context_for_repo(
                        repo_root or _staleness_root_for_record(rec.path, repo_root)
                    )
                    with _sum_am.ephemeral_if_uninitialized():
                        _sum_hist = _sum_am.history(_sum_id, project_context=_sum_ctx)
                    _sum_info = _sum_pr.latest_gate_findings_summary(_sum_hist)
                    _sum_line = _sum_pr.format_gate_findings_summary(
                        _sum_info, stale=bool(_plan_stale)
                    )
                    if _sum_line:
                        if _demotion_warning:
                            _demotion_warning = f"{_demotion_warning}\n{_sum_line}"
                        else:
                            _demotion_warning = _sum_line
            except Exception:
                pass
    else:
        message = getattr(args, "message", None) or default_message
    actor = getattr(args, "actor", None) or "aw set"
    from agent_workflows import attention_contract as _ac

    _actor_problem = _ac.actor_refusal(actor)
    if _actor_problem is not None:
        raise ValueError(_actor_problem)
    raw_actor = actor
    event_actor = _build_event_actor(
        raw_actor,
        default_tool="aw set",
        run_id=getattr(args, "run_id", None),
    )
    event_overrides: list[str] = []
    if getattr(args, "by_human", False):
        actor = f"{actor}, --by-human"
    if (
        getattr(args, "accept_stale", False)
        and rec.record_type == "plans"
        and norm_status == "approved"
    ):
        actor = f"{actor}, --accept-stale"
        event_overrides.append("accept-stale")
    if getattr(args, "allow_open_questions", False) and (
        (rec.record_type == "plans" and norm_status in _ipd_schema.READY_TO_EXECUTE)
        or (rec.record_type == "specs" and norm_status == "approved")
    ):
        actor = f"{actor}, --allow-open-questions"
        event_overrides.append("allow-open-questions")
    if getattr(args, "allow_terminal_reopen", False) and rec.record_type == "plans":
        _terminal_statuses = {s.strip().lower() for s in _plans_mod.TERMINAL}
        _was_terminal = (
            normalize_target_status((rec.status or ""), "plans").strip().lower()
            in _terminal_statuses
        )
        if _was_terminal and norm_status.strip().lower() not in _terminal_statuses:
            actor = f"{actor}, --allow-terminal-reopen"
            event_overrides.append("allow-terminal-reopen")
    _unreviewed_overridden = False
    if (
        getattr(args, "allow_unreviewed", False)
        and rec.record_type == "plans"
        and not is_same_status
        and norm_status in _ipd_schema.READY_TO_EXECUTE
    ):
        _missing_rev, _ = _plan_missing_review_attestation(rec, repo_root)
        if _missing_rev:
            actor = f"{actor}, --allow-unreviewed"
            event_overrides.append("allow-unreviewed")
            _unreviewed_overridden = True

    _sentinel_override = getattr(args, "allow_unresolvable_release_sentinel", None)
    if _sentinel_override is not None:
        _sentinel_override = _sentinel_override.strip()
        if not _sentinel_override:
            raise ValueError(
                "--allow-unresolvable-release-sentinel requires a non-empty justification"
            )

    if rec.record_type == "releases" and norm_status != "planned":
        curr_status = (
            normalize_target_status((rec.status or "planned"), "releases")
            .strip()
            .lower()
        )
        if curr_status == "planned":
            from agent_workflows import releases as _releases

            sentinel_res = _releases.resolve_release_outcome(repo_root, "next")
            planned_paths = [p.resolve() for p in sentinel_res.paths]
            rec_resolved = rec.path.resolve()
            if rec_resolved in planned_paths and len(planned_paths) == 1:
                count = _releases.count_blocks_release_sentinel(repo_root)
                if count > 0 and not _sentinel_override:
                    raise ValueError(
                        f"transitioning {rec.path.name} to '{norm_status}' would leave zero planned releases, "
                        f"causing {count} record(s) with '- Blocks-Release: next' to dangle. "
                        f"Create the successor first with 'aw releases new --version <X.Y.Z> --summary ... --apply' "
                        f"or pass --allow-unresolvable-release-sentinel '<justification>'"
                    )

    if rec.record_type == "releases" and _sentinel_override:
        actor = f"{actor}, --allow-unresolvable-release-sentinel"
        event_overrides.append("allow-unresolvable-release-sentinel")
        if getattr(args, "message", None):
            message = f"{message} (override: {_sentinel_override})"
        else:
            message = f"{default_message} (override: {_sentinel_override})"

    if not is_same_status:
        _worker_spec_refusal = _spec_implemented_worker_refusal(rec, norm_status)
        if _worker_spec_refusal is not None:
            raise ValueError(_worker_spec_refusal)

    # lifepol `73gon-zom99` E-02 step 3: the policy verdict, re-evaluated here as the fail-closed
    # backstop for a direct caller that skips `validate_transition_allowed`, and the source of the
    # attestation. Only an EFFECTIVE loosening override is recorded (spec `96neb-muh63` 5.3, 6.2): it is
    # folded into the actor string, as `--allow-open-questions` is, into the event's structured
    # `overrides` list as the `policy-allow` token, and into the transition message, which names the
    # opened key or condition. A tightening override is never recorded.
    _policy_verdict = evaluate_status_policy(rec, target_status, args, repo_root)
    _policy_tokens: tuple[str, ...] = ()
    if _policy_verdict is not None:
        if not _policy_verdict.permitted:
            raise ValueError(format_policy_refusal(_policy_verdict))
        _policy_tokens = tuple(
            getattr(_policy_verdict, "effective_overrides", ()) or ()
        )
        for _tok in _policy_tokens:
            _suffix = f", --policy-allow {_tok}"
            if _suffix not in actor:
                actor = f"{actor}{_suffix}"
            _note = f"[lifecycle policy override: --policy-allow {_tok}]"
            if _note not in message:
                message = f"{message} {_note}"
    else:
        # `aw ipd finalize` and the orchestrator rollup evaluate the policy themselves and already
        # put the note in the message; they pass the effective tokens here only for `overrides`.
        _policy_tokens = tuple(
            str(t)
            for t in (getattr(args, "lifecycle_policy_effective_overrides", None) or ())
            if str(t).strip()
        )
    if _policy_tokens and "policy-allow" not in event_overrides:
        event_overrides.append("policy-allow")

    text = (
        rec.path.read_text(encoding="utf-8")
        if rec.path.is_file()
        else (rec.raw_text or "")
    )
    from agent_workflows import artifact_meta as _am

    # plan 24nef-poc55 E-07: the change is now a LIST OF EVENTS for ONE `artifact_meta.append`, not a list
    # of line edits. The append's legacy branch renders them into today's bullet bytes; a dry-run
    # append gives the rendered text that every in-memory judge below reads.
    before_fields = {
        k: v
        for k, v in (
            getattr(
                _state_for_record(rec, repo_root, project_context=project_context),
                "fields",
                None,
            )
            or {}
        ).items()
        if v is not None
    }
    current_state = _record_state(rec, repo_root, project_context=project_context)
    events: list[dict[str, Any]] = []
    if not is_same_status:
        events.append({"op": "transition", "from": old_status, "to": norm_status})

    def _set(field: str, value: Any) -> None:
        if value is None or value == "-":
            events.append({"op": "unset", "fields": [field]})
        else:
            events.append({"op": "set", "fields": {field: value}})

    gate_status = _GATE_STATUS_BY_TYPE.get(rec.record_type)
    if gate_status is not None:
        if norm_status != gate_status:
            present = [g for g in _GATE_FIELDS if current_state.get(g) is not None]
            if present:
                events.append({"op": "unset", "fields": present})
        else:
            gk = getattr(args, "gate_kind", None)
            gr = getattr(args, "gate_ref", None)
            gs = getattr(args, "gate_summary", None)
            if gk and gr:
                gate_fields: dict[str, Any] = {}
                if current_state.get("gate_kind") != gk:
                    gate_fields["gate_kind"] = gk
                if current_state.get("gate_ref") != gr:
                    gate_fields["gate_ref"] = gr
                if gs:
                    if current_state.get("gate_summary") != gs:
                        gate_fields["gate_summary"] = gs
                elif current_state.get("gate_summary") is not None:
                    events.append({"op": "unset", "fields": ["gate_summary"]})
                if gate_fields:
                    events.append({"op": "set", "fields": gate_fields})

    br = _normalize_id_flag(
        getattr(args, "blocks_release", None), sentinels=("-", "next")
    )
    if br is not None:
        _set("blocks_release", br)

    rel_exempt_kind = getattr(args, "release_exempt_kind", None)
    rel_exempt_ref = getattr(args, "release_exempt_ref", None)
    if rel_exempt_kind == "-":
        _set("release_exempt_kind", "-")
        _set("release_exempt_ref", "-")
    else:
        if rel_exempt_ref is not None:
            _set("release_exempt_ref", rel_exempt_ref)
        if rel_exempt_kind is not None:
            _set("release_exempt_kind", rel_exempt_kind)

    fb, fb_err = _normalize_from_backlog_flag(getattr(args, "from_backlog", None))
    if fb_err is not None:
        raise ValueError(fb_err)
    if fb is not None:
        if fb != "-":
            from agent_workflows import backlog as _backlog

            known_backlog = _backlog.existing_backlog_ids(repo_root)
            if known_backlog:
                missing_fb = [
                    bid
                    for bid in _ipd_schema.parse_from_backlog_ids(fb)
                    if bid not in known_backlog
                ]
                if missing_fb:
                    if len(missing_fb) == 1:
                        raise ValueError(
                            f"unresolvable backlog id '{missing_fb[0]}' (does not resolve to an existing backlog item)"
                        )
                    raise ValueError(
                        f"unresolvable backlog ids {', '.join(repr(m) for m in missing_fb)} "
                        "(do not resolve to existing backlog items)"
                    )
        _set("from_backlog", fb)
        inherited = inherited_backlog_release_gate(
            current_state.get("blocks_release"),
            repo_root,
            fb,
            br,
            verb_label=getattr(args, "_verb_label", None) or "aw set",
            quiet=quiet,
        )
        if inherited is not None:
            _set("blocks_release", inherited)

    fs = _normalize_id_flag(getattr(args, "from_spec", None))
    if fs is not None:
        if fs != "-":
            from agent_workflows import check_engine as _ce

            known = _ce.known_spec_ids(repo_root)
            if known and fs not in known:
                raise ValueError(
                    f"unresolvable spec id '{fs}' (does not resolve to an existing spec)"
                )
        _set("from_spec", fs)

    raw_sup = getattr(args, "supersedes", None)
    sup: str | None = None
    if raw_sup is not None:
        if not isinstance(raw_sup, str):
            raise ValueError(
                f"invalid supersedes value {raw_sup!r} (expected a valid artifact ID or '-')"
            )
        sup = _normalize_id_flag(raw_sup.strip())
        if sup != "-" and not _core.is_valid_artifact_id(sup or ""):
            raise ValueError(
                f"invalid supersedes value {raw_sup!r} (expected a valid artifact ID or '-')"
            )
        meta_type = _RECORD_TYPE_TO_META_TYPE.get(rec.record_type)
        if not meta_type or "supersedes" not in _am.REGISTRY.get(meta_type, {}):
            raise ValueError(
                f"--supersedes is not supported for '{rec.record_type}' artifacts"
            )
        if sup != "-":
            rec_id_norm = (
                _core.normalize_artifact_id_lookup(rec.id6) if rec.id6 else None
            ) or rec.id6
            if rec_id_norm and sup == rec_id_norm:
                raise ValueError(f"artifact '{rec_id_norm}' cannot supersede itself")
            from agent_workflows import check_engine as _ce

            if rec.record_type == "plans":
                known_targets = _ce.known_plan_ids(repo_root)
                if known_targets and sup not in known_targets:
                    raise ValueError(
                        f"unresolvable plan id '{sup}' (does not resolve to an existing plan)"
                    )
            elif rec.record_type == "specs":
                known_targets = _ce.known_spec_ids(repo_root)
                if known_targets and sup not in known_targets:
                    raise ValueError(
                        f"unresolvable spec id '{sup}' (does not resolve to an existing spec)"
                    )
        _set("supersedes", sup)

    idep = getattr(args, "item_dependencies", None)
    if idep is not None:
        raw_idep = str(idep).strip()
        if raw_idep in ("", "-", _ipd_schema.ITEM_DEPENDENCIES_NONE):
            canon_idep = _ipd_schema.ITEM_DEPENDENCIES_NONE
        elif raw_idep == _ipd_schema.ITEM_DEPENDENCIES_UNRESOLVED:
            canon_idep = _ipd_schema.ITEM_DEPENDENCIES_UNRESOLVED
        else:
            parsed_idep, _rdy_idep, err_idep = _ipd_schema.parse_item_dependencies(
                raw_idep
            )
            if err_idep is not None:
                raise ValueError(f"invalid item_dependencies value: {err_idep}")
            from agent_workflows import check_engine as _ce

            _local_proj, _declared_peers = _ce._read_local_federation_policy(repo_root)
            seen_idep: set[str] = set()
            norm_idep: list[_ipd_schema.ItemDependency] = []
            for _e in parsed_idep:
                _ne = _ipd_schema.normalize_self_qualified(_e, _local_proj)
                _tok = _ne.canonical()
                if _tok not in seen_idep:
                    seen_idep.add(_tok)
                    norm_idep.append(_ne)
            norm_idep.sort(key=lambda e: e._sort_key())
            canon_idep = (
                ", ".join(e.canonical() for e in norm_idep)
                if norm_idep
                else _ipd_schema.ITEM_DEPENDENCIES_NONE
            )
        _set("item_dependencies", canon_idep)

    raw_sp = getattr(args, "scope_paths", None)
    if raw_sp is not None:
        canonical_sp, sp_err = _ipd_schema.canonical_scope_paths(raw_sp)
        if sp_err is not None or canonical_sp is None:
            raise ValueError(f"invalid scope_paths value: {sp_err}")
        _set("scope_paths", canonical_sp)

    raw_attended = getattr(args, "attended", None)
    if raw_attended is not None:
        norm_att = str(raw_attended).strip().lower()
        if norm_att == "-":
            _set("attended", "-")
        elif norm_att == _ipd_schema.ATTENDED_REQUIRED:
            _set("attended", _ipd_schema.ATTENDED_REQUIRED)
        else:
            raise ValueError(
                f"invalid attended value {raw_attended!r} "
                f"(expected '{_ipd_schema.ATTENDED_REQUIRED}' or '-')"
            )

    raw_main_checkout = getattr(args, "main_checkout", None)
    if raw_main_checkout is not None:
        norm_mc = str(raw_main_checkout).strip().lower()
        if norm_mc == "-":
            _set("main_checkout", "-")
        elif norm_mc == _ipd_schema.MAIN_CHECKOUT_REQUIRED:
            _set("main_checkout", _ipd_schema.MAIN_CHECKOUT_REQUIRED)
        else:
            raise ValueError(
                f"invalid main_checkout value {raw_main_checkout!r} "
                f"(expected '{_ipd_schema.MAIN_CHECKOUT_REQUIRED}' or '-')"
            )

    raw_local_inputs = getattr(args, "local_inputs", None)
    if raw_local_inputs is not None:
        if isinstance(raw_local_inputs, str) and raw_local_inputs.strip() == "-":
            _set("local_inputs", "-")
        else:
            parsed_li, li_err = _ipd_schema.parse_local_inputs(raw_local_inputs)
            if li_err is not None:
                raise ValueError(f"invalid local_inputs value: {li_err}")
            _set("local_inputs", parsed_li)

    prio = getattr(args, "priority", None)
    if prio is not None:
        _set("priority", prio)

    work_kind = getattr(args, "work_kind", None)
    if work_kind is not None:
        _set("work_kind", work_kind)

    graduated_to = getattr(args, "graduated_to", None)
    if graduated_to is not None:
        _set("graduated_to", graduated_to)

    def _effective(field: str) -> Any:
        """The value ``field`` will have after the events so far (later events win)."""
        value = current_state.get(field)
        for ev in events:
            if ev["op"] == "set" and field in ev["fields"]:
                value = ev["fields"][field]
            elif ev["op"] == "unset" and field in ev["fields"]:
                value = None
        return value

    if rec.record_type == "plans":
        _eff_mc = _effective("main_checkout")
        _eff_att = _effective("attended")
        if (
            str(_eff_mc or "").strip().lower() == _ipd_schema.MAIN_CHECKOUT_REQUIRED
            and str(_eff_att or "").strip().lower() != _ipd_schema.ATTENDED_REQUIRED
        ):
            raise ValueError(
                "main_checkout: required requires attended: required "
                "(pass --attended required or clear with --main-checkout -)"
            )
        if (
            sup is not None
            and sup != "-"
            and br is None
            and _effective("blocks_release") is None
        ):
            sup_ctx = (
                project_context
                if project_context is not None
                else _meta_context_for_record_path(repo_root, rec.path)
            )
            inherited_sup = inherited_superseded_release_gate(
                _effective("blocks_release"),
                repo_root,
                sup,
                br,
                verb_label=getattr(args, "_verb_label", None) or "aw set",
                quiet=quiet,
                project_context=sup_ctx,
            )
            if inherited_sup is not None:
                _set("blocks_release", inherited_sup)

    if rec.record_type == "backlog" and getattr(args, "blocks_release", None) is None:
        from agent_workflows import backlog as _backlog

        _ek, _er = _effective("release_exempt_kind"), _effective("release_exempt_ref")
        _is_exempt = bool(_ek and _er and _ek != "-" and _er != "-")
        _gate_default, _gate_notice = _backlog.decide_gate_default(
            repo_root,
            kind=work_kind or _effective("work_kind"),
            status=norm_status,
            explicit_blocks_release=None,
            existing_blocks_release=_effective("blocks_release"),
            is_exempt=_is_exempt,
        )
        if _gate_default is not None:
            _set("blocks_release", _gate_default)
        if _gate_notice and not quiet:
            sys.stdout.write(f"aw backlog set: {_gate_notice}\n")

    if rec.record_type == "plans" and norm_status == "approved":
        if not is_same_status and current_state.get("approval") is None:
            attn = (
                'human ("approved")'
                if getattr(args, "by_human", False)
                else "recorded via aw ipd set"
            )
            events.append(
                {"op": "set", "fields": {"approval": f"{today}, {attn}: {message}"}}
            )
    elif rec.record_type == "plans" and (
        current_state.get("approval") is not None or old_status == "approved"
    ):
        # Leaving `approved` always carries the `unset approval` the owned-field rule requires.
        events.append({"op": "unset", "fields": ["approval"]})
    if (
        rec.record_type == "plans"
        and _is_backward_plan
        and norm_status in ("draft", "to-review")
    ):
        events.append({"op": "unset", "fields": ["readiness"]})

    meta_ctx = (
        project_context
        if project_context is not None
        else _meta_context_for_record_path(repo_root, rec.path)
    )
    target_id6 = _am.file_id6(rec.path, rec.id6)
    _log_history: list[dict] | None = None
    if is_same_status:
        try:
            _log_history = _am.history(target_id6, project_context=meta_ctx)
        except Exception:
            _log_history = None

    # The history line and its duplicate judgement: judged on log history when present, else text.
    _explicit_message = (getattr(args, "message", None) or "").strip()
    _is_stale_reaffirmation = False
    if (
        is_same_status
        and rec.record_type == "plans"
        and norm_status == "approved"
        and bool(getattr(args, "by_human", False))
    ):
        _plan_basis_stale = False
        try:
            from agent_workflows import review_basis as _rb

            _plan_basis_stale = any(
                s.consumer == target_id6
                for s in _rb.stale_bases(repo_root, prune=False)
            )
        except Exception:
            _plan_basis_stale = False
        if _plan_stale is not None or _plan_basis_stale:
            _is_stale_reaffirmation = True
            _sha8 = (
                _plan_stale.reviewed_commit[:8] if _plan_stale is not None else "basis"
            )
            _clear_suffix = f"; clears review staleness since {_sha8}"
            if _explicit_message:
                if _clear_suffix not in message:
                    message = f"{message}{_clear_suffix}"
            else:
                message = f"re-affirmed by human{_clear_suffix}"

    is_dup = (
        same_status_message_is_duplicate(
            text,
            status=status_tag,
            date=today,
            message=message,
            history_events=_log_history,
        )
        if is_same_status
        else False
    )
    _write_history_anyway = (
        bool(_explicit_message)
        or untooled_transition
        or _is_stale_reaffirmation
        or (rec.record_type == "backlog" and not is_dup)
    ) and not is_dup
    should_write_history = not (is_same_status and is_dup)
    if is_same_status:
        if should_write_history:
            events.append({"op": "note", "message": message})
    else:
        next(e for e in events if e["op"] == "transition")["message"] = message

    if extra_events:
        events.extend(dict(ev) for ev in extra_events)

    from agent_workflows import record_placement as _placement

    dest_path = _placement.resolve_transition_path(
        rec.record_type, rec.path, norm_status, repo_root=repo_root
    )
    # Post-cutover (spec 4.2, 4.3): the record is its `meta/<id6>.jsonl` log. A disposition move is
    # the `path` of the `transition` event; `artifact_meta.append` moves the file after the log and
    # the in-file mirror are written.
    if dest_path.resolve() != rec.path.resolve():
        _tr = next((e for e in events if e["op"] == "transition"), None)
        if _tr is not None:
            _tr["path"] = _am.stored_path(
                dest_path, Path(meta_ctx.logical_roots["records"]), repo_root
            )
    render = None
    notes: list[str] = []

    def _preview(evs: list[dict[str, Any]], *, history: bool) -> Any:
        res = _am.append(
            target_id6,
            evs,
            project_context=meta_ctx,
            dry_run=True,
            actor=event_actor,
            by_human=bool(getattr(args, "by_human", False)),
            overrides=event_overrides or None,
        )
        # The dry run returns the prepared events and the file's mirror-applied text: the file
        # carries only the in-file mirror, which is what the judges below read.
        rendered = res.get("text")
        if rendered is None:
            rendered = text
        return _am.WritePreview(
            text=rendered,
            destination=dest_path,
            source=rec.path,
            changed=rendered != text,
            events=list(res.get("events") or []),
            state=res.get("state"),
        )

    # The SATISFIED close records its evidence; the close verdict judges the rendered item text.
    if rec.record_type == "backlog":
        verdict = close_verdict
        if verdict is None and getattr(args, "evidence", None):
            from agent_workflows import check_engine as _ce

            verdict = _ce.evaluate_blocking_close(
                effective_gate_root,
                rec.path,
                norm_status,
                evidence=getattr(args, "evidence", None),
                item_state=_preview(events, history=False).state,
                prior_priority=current_state.get("priority"),
                lane_carrier_ref=effective_lane_carrier_ref,
                lane_carrier_path=effective_lane_carrier_path,
                policy_override=_policy_override_from_args(args),
                actor=raw_actor,
            )
        if verdict and verdict.legitimate and verdict.path == "SATISFIED":
            accepted_evidence = getattr(args, "evidence", None) or _effective(
                "close_evidence"
            )
            if accepted_evidence:
                val_str = str(accepted_evidence).strip()
                if Path(val_str).is_absolute() or val_str.startswith(("/", "\\")):
                    try:
                        accepted_evidence = (
                            Path(val_str)
                            .resolve()
                            .relative_to(effective_gate_root.resolve())
                            .as_posix()
                        )
                    except ValueError:
                        accepted_evidence = val_str.replace("\\", "/")
                else:
                    accepted_evidence = val_str.replace("\\", "/")
                _set("close_evidence", accepted_evidence)
                if is_same_status:
                    events.append(
                        events.pop(-2)
                    )  # the note carrying the message stays last

    # For a genuine non-spec status transition, `content_changed` is already True and the real
    # `_am.append()` in `apply_status_change` performs the same validation and mirror rendering
    # before writing, so skip redundant dry-run lock + full JSONL replays.
    _needs_preview = is_same_status or rec.record_type == "specs"
    if _needs_preview:
        preview = _preview(events, history=should_write_history)
        preview_text = preview.text
        preview_state = preview.state
        fields_changed = (
            preview_state is not None
            and {
                k: v
                for k, v in (getattr(preview_state, "fields", None) or {}).items()
                if v is not None
            }
            != before_fields
        ) or bool(extra_events)
        content_changed = (
            (not is_same_status)
            or fields_changed
            or (
                _preview(events, history=False).text.rstrip() != text.rstrip()
                if should_write_history
                else preview_text.rstrip() != text.rstrip()
            )
        )
    else:
        preview_text = text
        preview_state = None
        content_changed = True
    for note in notes:
        if not quiet:
            sys.stdout.write(note)
    path_changed = dest_path.resolve() != rec.path.resolve()

    return _PreparedStatusChange(
        rec=rec,
        dest_path=dest_path,
        norm_status=norm_status,
        updated_text=preview_text,
        today=today,
        actor=actor,
        message=message,
        content_changed=content_changed,
        path_changed=path_changed,
        write_history_anyway=_write_history_anyway,
        should_write_history=should_write_history,
        demotion_warning=_demotion_warning,
        events=events,
        render=render,
        source_digest=None,
        event_actor=event_actor,
        event_overrides=event_overrides,
        unreviewed_overridden=_unreviewed_overridden,
        preview_state=preview_state,
    )


def _insert_retired_banner(text: str, *, today: str, reason: str | None) -> str:
    """Insert `> RETIRED YYYY-MM-DD: <reason>` immediately below the `# IPD:` H1 heading.

    Skips insertion idempotently when `artifact_audit._RETIRED_BANNER_RE` already matches
    the first 4096 bytes of `text`. Preserves YAML front-matter and `<!-- aw-managed: ... -->`.
    """
    from agent_workflows import artifact_audit as _audit

    if _audit._RETIRED_BANNER_RE.search(text[:4096]):
        return text

    clean_reason = " ".join((reason or "").split()) or "superseded"
    banner = f"> RETIRED {today}: {clean_reason}"

    lines = text.splitlines(keepends=True)
    idx = 0
    if lines and lines[0].strip() == "---":
        idx = 1
        while idx < len(lines) and lines[idx].strip() != "---":
            idx += 1
        if idx < len(lines):
            idx += 1

    h1_idx: int | None = None
    fallback_h1_idx: int | None = None
    for i in range(idx, len(lines)):
        stripped = lines[i].lstrip()
        if stripped.startswith("# IPD:"):
            h1_idx = i
            break
        if fallback_h1_idx is None and stripped.startswith("# "):
            fallback_h1_idx = i

    insert_after = h1_idx if h1_idx is not None else fallback_h1_idx
    if insert_after is None:
        insert_pos = idx
        while insert_pos < len(lines) and (
            not lines[insert_pos].strip()
            or lines[insert_pos].lstrip().startswith("<!--")
        ):
            insert_pos += 1
        prefix = "".join(lines[:insert_pos])
        suffix = "".join(lines[insert_pos:])
        sep_before = "" if (not prefix or prefix.endswith("\n")) else "\n"
        sep_after = "\n\n" if (suffix and not suffix.startswith("\n")) else "\n"
        return f"{prefix}{sep_before}{banner}{sep_after}{suffix}"

    before = "".join(lines[: insert_after + 1])
    after = "".join(lines[insert_after + 1 :])
    if before and not before.endswith("\n"):
        before += "\n"
    after_stripped = after.lstrip("\r\n")
    if after_stripped:
        return f"{before}\n{banner}\n\n{after_stripped}"
    return f"{before}\n{banner}\n"


def apply_status_change(
    rec: ArtifactRecord,
    target_status: str,
    repo_root: Path,
    args: argparse.Namespace,
    close_verdict: Any = None,
    gate_root: Path | None = None,
    lane_carrier_ref: str | None = None,
    lane_carrier_path: str | None = None,
    *,
    extra_events: Sequence[Mapping[str, Any]] | None = None,
    precomputed_staleness: Mapping[Path, Any] | None = None,
    project_context: Any = None,
) -> tuple[Path, str]:
    """Apply the status change on disk, recording workflow history (NEWEST-FIRST: the record is
    PREPENDED under the `## Workflow history` heading, not appended) and moving the file if needed.

    For a genuine status transition (old != target), the status token is the target status and the
    default message is `status set to <status>`. For an untooled status change on a plan (old ==
    target on disk, but HEAD status differs), the change is treated as a genuine transition from
    HEAD: the status token is the target status and the default message is `status set to <status>`,
    while preserving duplicate suppression. For a true same-status write (old == target and HEAD
    matches), the history record is tagged with `same-status` so verdict readers do not mistake it
    for a review record, and its default message is `status unchanged (<status>)`. Pure no-ops (no
    field or message changes) write nothing. Same-status writes (both defaulted and explicit messages)
    are deduplicated against the newest record via `same_status_message_is_duplicate`."""
    prep = _prepare_status_change(
        rec,
        target_status,
        repo_root,
        args,
        quiet=False,
        close_verdict=close_verdict,
        gate_root=gate_root,
        lane_carrier_ref=lane_carrier_ref,
        lane_carrier_path=lane_carrier_path,
        extra_events=extra_events,
        precomputed_staleness=precomputed_staleness,
        project_context=project_context,
    )

    if (
        not prep.content_changed
        and not prep.path_changed
        and not prep.write_history_anyway
    ):
        if (
            rec.record_type == "plans"
            and prep.norm_status == "superseded"
            and not getattr(args, "dry_run", False)
            and rec.path.is_file()
        ):
            cur_text = rec.path.read_text(encoding="utf-8")
            bannered = _insert_retired_banner(
                cur_text,
                today=prep.today,
                reason=getattr(args, "message", None),
            )
            if bannered != cur_text:
                _core.atomic_write(rec.path, bannered)
        return StatusChangeResult(
            rec.path,
            prep.norm_status,
            [],
            warning=prep.demotion_warning,
            unreviewed_overridden=prep.unreviewed_overridden,
        )

    # Fail-closed backstop for specs conformance (E-01), judged on the rendered preview text.
    if rec.record_type == "specs":
        from agent_workflows import specs as _specs_mod

        residual = (
            _specs_mod.validate_spec(
                prep.dest_path,
                prep.updated_text,
                state=prep.preview_state,
                has_history=True,
            )
            if _is_log_format_record(rec, repo_root, project_context=project_context)
            and prep.preview_state is not None
            else _specs_mod.validate_spec(prep.dest_path, prep.updated_text)
        )
        if residual:
            raise ValueError(
                f"the resulting spec would not conform; refused (file unchanged): "
                f"{residual[0].rule}: {residual[0].detail}"
            )

    dest_path = prep.dest_path
    moving = dest_path.resolve() != rec.path.resolve()

    # ONE `artifact_meta.append` writes the log, then the in-file mirror, then the disposition move
    # carried by the `transition` event's `path` (spec 4.3).
    from agent_workflows import artifact_meta as _am

    meta_ctx = (
        project_context
        if project_context is not None
        else _meta_context_for_record_path(repo_root, rec.path)
    )
    res = _am.append(
        _am.file_id6(rec.path, rec.id6),
        prep.events,
        project_context=meta_ctx,
        actor=prep.event_actor,
        by_human=bool(getattr(args, "by_human", False)),
        overrides=prep.event_overrides or None,
    )
    if not res.get("committed"):
        raise ValueError(
            str(res.get("error") or f"{rec.path}: the metadata write failed")
        )

    if (
        rec.record_type == "plans"
        and prep.norm_status == "superseded"
        and not getattr(args, "dry_run", False)
        and dest_path.is_file()
    ):
        cur_dest_text = dest_path.read_text(encoding="utf-8")
        bannered_text = _insert_retired_banner(
            cur_dest_text,
            today=prep.today,
            reason=getattr(args, "message", None),
        )
        if bannered_text != cur_dest_text:
            _core.atomic_write(dest_path, bannered_text)

    if (
        rec.record_type == "plans"
        and prep.norm_status == "approved"
        and bool(getattr(args, "by_human", False))
        and not getattr(args, "dry_run", False)
    ):
        from agent_workflows import review_basis as _rb

        _rb.clear_basis(repo_root, _am.file_id6(rec.path, rec.id6))

    rewritten_citations: list[str] = []
    if (
        moving
        and getattr(args, "rewrite_citations", False)
        and not getattr(args, "dry_run", False)
    ):
        from agent_workflows import project_context as _proj_ctx

        repo_root_res = repo_root.resolve()
        records_dir_res: Path | None = None
        try:
            records_dir_res = _proj_ctx.project_records_dir(repo_root).resolve()
        except Exception:
            records_dir_res = None

        def _logical_citation_rel(path_obj: Path) -> str:
            p_res = path_obj.resolve()
            try:
                return p_res.relative_to(repo_root_res).as_posix()
            except ValueError:
                pass
            if records_dir_res is not None:
                try:
                    return (
                        f".aw/records/{p_res.relative_to(records_dir_res).as_posix()}"
                    )
                except ValueError:
                    pass
            return path_obj.as_posix()

        old_rel = _logical_citation_rel(rec.path)
        new_rel = _logical_citation_rel(dest_path)

        citation_changes = getattr(args, "_citation_changes", None)
        if citation_changes is None and (
            getattr(args, "agent", False) or getattr(args, "json", False)
        ):
            citation_changes = []
            setattr(args, "_citation_changes", citation_changes)

        from agent_workflows import artifact_refs as _refs

        rewritten_citations = _refs.post_relocation_citation_rewrite(
            repo_root,
            old_rel,
            new_rel,
            is_agent_or_json=bool(
                getattr(args, "agent", False) or getattr(args, "json", False)
            ),
            changes=citation_changes,
        )

    return StatusChangeResult(
        dest_path,
        prep.norm_status,
        rewritten_citations,
        warning=prep.demotion_warning,
        unreviewed_overridden=prep.unreviewed_overridden,
    )


# Flags declared on any `set` family spelling that are safe to echo.
# This is an explicit ALLOW-LIST of non-path flags (IPD 45vam-gum67 E-02, F-19).
# Path-valued flags (--dir, --evidence, --gate-dir, --scope-reason, --scope-ack)
# are deliberately EXCLUDED because:
# (1) CommandResult.to_agent_record calls assert_valid_agent_record, whose
#     _HOME_PATH_RE raises ValueError on an operator-local home path in any field;
# (2) normalizing to repo-relative paths produces invalid arguments from caller's cwd;
# (3) a hint without --dir already preserves today's cwd-dependent behavior (F-14).
# Mode flags (--agent, --json, --color, --no-color, --interactive, --no-interactive,
# --dry-run) and --yes are excluded because they are rendering/safety options, not part
# of the requested mutation.
# Target --status (args.status, used by flag-spelling `aw specs set` and `aw backlog set`)
# is excluded because `specs.run_set` and `backlog.run_set` already prepend the target
# status into `raw_args`. Selector filter `--status`/`-s` on `aw set` (`args.sel_status`)
# continues to be emitted separately by `selectors.selector_cli_args(args, dest_prefix="sel_")`.
_RETRY_FLAG_ALLOWLIST: tuple[tuple[str, str, bool], ...] = (
    # (dest, flag_name, is_value_flag)
    (
        "message",
        "--message",
        True,
    ),  # Always long form; -m is not on specs/backlog set (F-17)
    ("actor", "--actor", True),
    ("by_human", "--by-human", False),
    ("priority", "--priority", True),
    ("work_kind", "--work-kind", True),
    ("attended", "--attended", True),
    ("main_checkout", "--main-checkout", True),
    ("local_inputs", "--local-inputs", True),
    ("from_backlog", "--from-backlog", True),
    ("from_spec", "--from-spec", True),
    ("supersedes", "--supersedes", True),
    ("graduated_to", "--graduated-to", True),
    ("blocks_release", "--blocks-release", True),
    ("gate_kind", "--gate-kind", True),
    ("gate_ref", "--gate-ref", True),
    ("gate_summary", "--gate-summary", True),
    ("force", "--force", False),
    ("accept_stale", "--accept-stale", False),
    ("allow_open_questions", "--allow-open-questions", False),
    # lifepol `73gon-zom99` E-02 step 4: repeatable, so `_retry_command` emits one flag per value. A
    # retry that dropped a tightening `--policy-deny` would silently loosen the suggested command.
    ("policy_allow", "--policy-allow", True),
    ("policy_deny", "--policy-deny", True),
    ("allow_unreviewed", "--allow-unreviewed", False),
    ("no_commit", "--no-commit", False),
    ("commit", "--commit", False),
    ("history_date", "--history-date", True),
    ("skip_refused", "--skip-refused", False),
)


def _retry_command(
    args: argparse.Namespace | None,
    raw_args: list[str],
    scoped_type: str | None = None,
    extra: list[str] | str | None = None,
) -> str:
    """Reconstruct an echo-safe retry command reproducing the caller's request.

    Adheres to three governing rules (IPD 45vam-gum67 E-01):
    RULE 1: RECONSTRUCT THE VERB FROM THE ROUTING DEST, NOT FROM A GUESS.
      `cli._dispatch` sets `args.command` to the family name and a per-family dest to `set`.
      When a family dest equals 'set', emit `aw {args.command} set`. When `args.command == 'set'`,
      emit `aw set`. Preserves alias spellings (e.g. `aw spec set` vs `aw specs set`).
    RULE 2: FALL BACK WHEN NAMESPACE CARRIES NO ROUTING INFORMATION.
      Hand-built namespaces (e.g. from `work_cmd.run_finish` or `run_dependencies_set_command`)
      lack a `command` attribute. In that case, fall back to `aw set` with `raw_args`.
    RULE 3: PRESERVE LEADING-TYPE-TOKEN SPELLING.
      On the untyped verb, `run_set_command` adopts a leading type token out of `raw_args`,
      so echoing `raw_args` verbatim reproduces `aw set plans reviewed <sel>`. Do NOT
      additionally synthesize a type token from `scoped_type` for a typed verb.

    Echo-safe flag allow-list (IPD 45vam-gum67 E-02):
      Appends caller's declared flags from `args` using an explicit ALLOW-LIST of non-path
      flags. All path-valued flags (--dir, --evidence, --gate-dir, --scope-reason, --scope-ack)
      are deliberately excluded because echoing operator-local home paths causes
      `CommandResult.to_agent_record` to fail schema validation with ValueError. Consequently,
      a command pasted from a different working directory than the original invocation may not
      resolve, which preserves the status quo behavior.
      Renderer/mode flags (--agent, --json, --color, --no-color, --interactive, --no-interactive,
      --dry-run) and --yes are not echoed; extra tokens are supplied by the caller.
      The flag --message is always echoed in long form because the -m alias is not declared
      on `aw specs set` or `aw backlog set`.
      Target --status (`args.status`) is omitted because `specs.run_set` and `backlog.run_set`
      already prepend the target status into `raw_args`, so retry commands always emit one
      runnable positional `<status> <selector>` spelling.
    """
    cmd = getattr(args, "command", None) if args is not None else None
    family_dest = (
        (
            (getattr(args, f"{cmd}_command", None) if cmd else None)
            or getattr(args, "specs_command", None)
            or getattr(args, "ipd_command", None)
            or getattr(args, "backlog_command", None)
            or getattr(args, "prompts_command", None)
        )
        if args is not None
        else None
    )

    if cmd and family_dest == "set":
        verb = f"aw {cmd} set"
    elif cmd == "set":
        verb = "aw set"
    else:
        # Rule 2 fallback
        verb = "aw set"

    tokens: list[str] = [verb]
    if raw_args:
        tokens.extend(raw_args)

    # Only `aw set` and `aw ipd set` declare `--actor`; typed adapters (`aw specs set`,
    # `aw spec set`, `aw backlog set`, `aw prompts set`) do not accept `--actor` on the CLI
    # and populate `args.actor` internally as their default history actor.
    _verb_accepts_actor = verb in ("aw set", "aw ipd set")

    if args is not None:
        for dest, flag, is_value in _RETRY_FLAG_ALLOWLIST:
            if dest == "actor" and not _verb_accepts_actor:
                continue
            val = getattr(args, dest, None)
            if is_value and isinstance(val, (list, tuple)):
                for item in val:
                    if item is not None and str(item).strip():
                        tokens.append(flag)
                        tokens.append(shlex.quote(str(item)))
            elif is_value:
                if val is not None and str(val).strip():
                    tokens.append(flag)
                    tokens.append(shlex.quote(str(val)))
            else:
                if val:
                    tokens.append(flag)
        sel_cli = _sel.selector_cli_args(args, dest_prefix="sel_")
        for i in range(0, len(sel_cli), 2):
            tokens.append(sel_cli[i])
            tokens.append(shlex.quote(sel_cli[i + 1]))

    if extra:
        if isinstance(extra, str):
            tokens.append(extra)
        else:
            tokens.extend(extra)

    return " ".join(tokens)


def _delegate_plan_executed_to_finalize(
    plan_recs: list[ArtifactRecord],
    all_recs: list[ArtifactRecord],
    repo_root: Path,
    args: argparse.Namespace,
    term,
    scoped_type: str | None = "plans",
) -> int:
    """Route a plan -> `executed` `aw set`/`ipd set` request into the gated `aw ipd finalize` (Order 63mic-roq75).

    The raw ungated plan-terminal move is removed: `executed` is unreachable without the begin
    receipt, scope reconciliation, three lint gates, attributed history, and lifecycle commit. This
    delegates transparently (OQ-03) rather than refusing-and-redirecting. A required gate input that
    is genuinely absent (a non-generic `--actor`) fails closed (exit 2) with the exact command to
    supply it - honest, never a fabricated actor, never a bare dead-end.
    """
    from agent_workflows import ipd_lifecycle as _life
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Diagnostic,
        NextAction,
        select_output,
    )

    ctx = select_output(args)

    # Refuse a mixed batch (plan-executed + others) to keep the transaction one-IPD and unambiguous.
    others = [r for r in all_recs if r not in plan_recs]
    if others:
        msg = (
            "moving a plan to 'executed' delegates into `aw ipd finalize` and must be run per-plan; "
            "do not mix it with other targets in one `aw set`."
        )
        if ctx.is_agent or ctx.is_json:
            return get_renderer(ctx).emit(
                CommandResult(
                    command="set", status="cannot-run", exit_code=2, summary=msg
                ),
                ctx,
            )
        term.status("fail", msg)
        return 2

    actor = (getattr(args, "actor", None) or "").strip()
    message = (getattr(args, "message", None) or "").strip()
    apply = not getattr(args, "dry_run", False)
    scope_reasons = _life._parse_scope_reason_flags(getattr(args, "scope_reason", None))
    scope_acks = _life._parse_scope_ack_flags(getattr(args, "scope_ack", None))

    overall = 0
    nudge_emitted = False
    for rec in plan_recs:
        selector = rec.id6 or rec.path.name
        if not (ctx.is_agent or ctx.is_json) and not nudge_emitted:
            # lifegate 60ton-hiy38 E-03 / PR-201: emit D1 advisory nudge from human-mode delegation.
            # Advisory ONLY; never alters exit code or blocks transition. Emit at most once.
            if _life.maybe_emit_lane_nudge(repo_root, rec.id6):
                nudge_emitted = True
        if not actor:
            extra_tokens = (
                ["--actor <agent/model>", "--message <summary>"]
                if not message
                else ["--actor <agent/model>"]
            )
            hint = _retry_command(
                args,
                ["executed", selector],
                scoped_type=scoped_type,
                extra=extra_tokens,
            )
            summary = (
                "moving a plan to 'executed' now delegates into the gated `aw ipd finalize`, which "
                "REQUIRES an attributed --actor <agent/model> (the machine-default is rejected). "
                f"Re-run: {hint}"
            )
            if ctx.is_agent or ctx.is_json:
                overall = 2
                get_renderer(ctx).emit(
                    CommandResult(
                        command="set",
                        status="cannot-run",
                        exit_code=2,
                        summary=summary,
                        next_actions=[
                            NextAction(command=hint, description="supply the actor")
                        ],
                    ),
                    ctx,
                )
                continue
            term.status("fail", summary)
            overall = 2
            continue

        result = _life.finalize(
            repo_root,
            rec.path,
            actor,
            message or f"finalize {selector} -> executed",
            apply=apply,
            auto_close=not bool(getattr(args, "no_auto_close", False)),
            scope_reasons=scope_reasons,
            scope_acks=scope_acks,
            plan_selector=selector,
            run_id=getattr(args, "run_id", None),
            take_over=getattr(args, "take_over", None),
            without_receipt=getattr(args, "without_receipt", None),
            base=getattr(args, "base", None),
            policy_allow=getattr(args, "policy_allow", None),
            policy_deny=getattr(args, "policy_deny", None),
        )
        _notice = _life.receiptless_notice(result.evidence or {})
        _ac_summary = (result.evidence or {}).get("autoclose")
        if ctx.is_agent or ctx.is_json:
            status = {0: "clean", 1: "findings", 2: "cannot-run"}.get(
                result.exit_code, "cannot-run"
            )
            diags = [
                Diagnostic(
                    location=str(rec.path),
                    rule="IPD-FINALIZE",
                    detail=f,
                    severity="error",
                )
                for f in result.findings
            ]
            if _notice:
                diags.append(
                    Diagnostic(
                        location=str(rec.path),
                        rule="IPD-FINALIZE-NO-RECEIPT",
                        detail=_notice,
                        severity="warning",
                    )
                )
            cmd_data: dict[str, Any] = {"commit": result.commit}
            if _ac_summary is not None:
                cmd_data["autoclose"] = _ac_summary
            get_renderer(ctx).emit(
                CommandResult(
                    command="set",
                    status=status,
                    exit_code=result.exit_code,
                    summary=result.message,
                    diagnostics=diags,
                    data=cmd_data,
                ),
                ctx,
            )
        else:
            prefix = {0: "", 1: "refused: ", 2: "error: "}.get(
                result.exit_code, "error: "
            )
            term.line(f"aw set -> ipd finalize: {prefix}{result.message}")
            for f in result.findings:
                term.line(f"  {f}")
            if _notice:
                term.line(_notice)
            if result.exit_code == 0:
                for ac_line in _life.format_autoclose_lines(_ac_summary):
                    term.line(ac_line)
        if result.exit_code != 0:
            overall = result.exit_code if overall == 0 else overall
    return overall


def _offer_self_commit(
    args: argparse.Namespace | None,
    repo_root: Path,
    touched_paths: list[str],
    target_status: str,
    scoped_type_canonical: str | None,
) -> None:
    """selfcommit 48puy-fir16 E-05: offer to path-scoped-commit exactly the artifact file(s) this `set`
    rewrote. ONE integration in the shared engine covers every `set` variant
    (`aw set`/`ipd set`/`spec set`/`prompts set`/`backlog set`). Interactive-gated via child-01
    ``offer_commit``: TTY prompts, non-interactive-without-``--commit`` is a NO-OP; path-scoped, no
    push, no ``add -A``, unrelated dirty files never folded in.

    No static index manifest is in this path-set: a `set` no longer regenerates index files, since
    the SQLite cache replaces them (spec `45xew-rij49` 4.5, metastore `59qot-zuh18` E-02)."""
    if not touched_paths:
        return
    from agent_workflows import git_commit_helper as _gch
    from agent_workflows import project_context

    label = scoped_type_canonical or "records"
    repo_root_res = repo_root.resolve()

    proj_ctx: Any = None
    ctx_records_dir: Path | None = None
    ctx_records_git_root: Path | None = None
    ctx_aw_home_res: Path | None = None
    try:
        proj_ctx = project_context.resolve_project_context(target_repo=str(repo_root))
        raw_rec_dir = proj_ctx.logical_roots.get("records")
        if raw_rec_dir:
            ctx_records_dir = Path(raw_rec_dir).resolve()
            ctx_records_git_root = project_context.record_git_root(ctx_records_dir)
        eff_home = getattr(proj_ctx, "effective_aw_home", None)
        if eff_home:
            ctx_aw_home_res = Path(eff_home).resolve()
    except Exception:
        proj_ctx = None

    is_home_backend = bool(
        proj_ctx is not None
        and getattr(proj_ctx, "records_backend", None)
        == project_context.RecordsBackend.HOME.value
    )

    def _enclosing_git_root(abs_path: Path) -> Path | None:
        if abs_path.is_relative_to(repo_root_res):
            return repo_root_res
        gr = project_context.record_git_root(abs_path)
        if (
            gr is None
            and ctx_records_dir is not None
            and abs_path.is_relative_to(ctx_records_dir)
        ):
            gr = ctx_records_git_root
        if gr is None:
            return None
        gr_res = gr.resolve()
        # In home backend, ignore any accidental ancestor .git outside AW_HOME
        # (for example a developer's $HOME/.git) when evaluating home records.
        if (
            is_home_backend
            and ctx_records_dir is not None
            and abs_path.is_relative_to(ctx_records_dir)
            and ctx_aw_home_res is not None
            and not gr_res.is_relative_to(ctx_aw_home_res)
            and not (gr_res / ".git").is_file()
        ):
            return None
        return gr_res

    buckets: dict[Path, list[str]] = {}
    for raw_p in touched_paths:
        s = str(raw_p).strip()
        if not s:
            continue
        pp = Path(s)
        try:
            abs_p = pp.resolve() if pp.is_absolute() else (repo_root_res / pp).resolve()
        except OSError:
            continue
        gr_res = _enclosing_git_root(abs_p)
        if gr_res is None:
            continue
        try:
            rel_p = abs_p.relative_to(gr_res).as_posix()
        except ValueError:
            continue
        bucket = buckets.setdefault(gr_res, [])
        if rel_p not in bucket:
            bucket.append(rel_p)

    if not buckets:
        return

    assume_yes = (
        bool(
            getattr(args, "commit", False)
            or (
                getattr(args, "yes", False)
                and not (
                    getattr(args, "agent", False)
                    or getattr(args, "json", False)
                    or getattr(args, "as_agent", False)
                )
            )
        )
        if args
        else False
    )
    no_commit = bool(getattr(args, "no_commit", False)) if args else False
    is_agent_or_json = (
        bool(
            getattr(args, "agent", False)
            or getattr(args, "json", False)
            or getattr(args, "as_agent", False)
        )
        if args
        else False
    )

    # The touched paths are passed to git_commit_helper.offer_commit already staged by
    # artifact_meta.append's staged move; offer_commit drops a staged rename's source from its git add set
    # via _in_index and stages the rest itself, so no pre-reset is needed, and a pre-reset would
    # unstage the rename whenever the commit is skipped (backlog 85piv-xow98).
    for bucket_root, bucket_paths in buckets.items():
        outcome = _gch.offer_commit(
            bucket_root,
            bucket_paths,
            message=f"chore({label}): set status {target_status}",
            assume_yes=assume_yes,
            no_commit=no_commit,
            on_unrelated_staged="scope",
        )
        if is_agent_or_json:
            if outcome.status == _gch.STATUS_ERROR:
                sys.stderr.write(f"warning: self-commit skipped: {outcome.message}\n")
            continue
        if outcome.status == _gch.STATUS_COMMITTED:
            print(f"Committed {len(outcome.staged)} path(s): {outcome.commit}:")
            for p in outcome.staged:
                print(p)
        elif outcome.status == _gch.STATUS_ERROR:
            print(f"warning: self-commit skipped: {outcome.message}")


def _refuse_unsafe_descriptive(
    verb: str,
    flag: str,
    value: str | None,
    *,
    bound_length: bool = True,
) -> str | None:
    """Judge one descriptive value against Section 8.8 output-safety.

    Delegates to attention_contract.refuse_unsafe_descriptive (IPD 16san-yuc91).
    Preserves module-private name for existing call sites and shipped tests.
    """
    from agent_workflows import attention_contract as _ac

    return _ac.refuse_unsafe_descriptive(verb, flag, value, bound_length=bound_length)


@dataclass
class _Refusal:
    record: ArtifactRecord
    rule: str
    exit_code: int
    reason: str
    remedy: Any = None
    readiness: Any = None


def _is_interactive(term: Term | None = None) -> bool:
    if (
        term is not None
        and hasattr(term, "is_interactive")
        and callable(term.is_interactive)
    ):
        return bool(term.is_interactive())
    from agent_workflows import term as _term

    return bool(_term.is_interactive())


def _get_yes_no_suffix(term: Term | None = None) -> str:
    if (
        term is not None
        and hasattr(term, "yes_no_suffix")
        and callable(term.yes_no_suffix)
    ):
        return term.yes_no_suffix(False)
    from agent_workflows import term as _term

    if hasattr(_term, "yes_no_suffix"):
        return _term.yes_no_suffix(False, term=term)
    return "[y/N]"


def _render_refuse_batch(
    refusals: list[_Refusal],
    passing_records: list[ArtifactRecord],
    matched_records: list[ArtifactRecord],
    repo_root: Path,
    args: argparse.Namespace | None,
    raw_args: list[str],
    term: Term,
    ctx: Any,
    scoped_type: str | None,
    scoped_type_canonical: str | None,
    target_status: str,
) -> int:
    from agent_workflows import orchestrator_readiness as _orch_readiness
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Diagnostic,
        NextAction,
    )

    has_passing = len(passing_records) > 0
    max_exit = max(r.exit_code for r in refusals)
    norm_plans_target = normalize_target_status(target_status, "plans").strip().lower()

    def _repo_path_free_raw_args() -> list[str]:
        by_path: dict[str, str] = {}
        for m in matched_records:
            tok_id = m.id6 or m.path.name
            by_path[str(m.path)] = tok_id
            by_path[str(m.path.resolve())] = tok_id
            by_path[m.path.name] = tok_id
        safe: list[str] = []
        for tok in raw_args:
            if "/" in tok or "\\" in tok:
                p = Path(tok)
                resolved_key = str(p.resolve()) if p.exists() else tok
                safe.append(
                    by_path.get(tok)
                    or by_path.get(resolved_key)
                    or by_path.get(p.name)
                    or p.name
                )
            else:
                safe.append(tok)
        return safe

    if ctx.is_agent or ctx.is_json:
        if all(r.rule == "status.orchestrator_not_ready" for r in refusals):
            _unready_results = [
                r.readiness for r in refusals if r.readiness is not None
            ]
            findings_payload = [
                {
                    "code": f.code,
                    "subject": f.subject,
                    "detail": f.detail,
                    "remedy": f.remedy,
                    "questions": [list(q) for q in getattr(f, "questions", ())],
                }
                for r in _unready_results
                for f in r.findings
            ]
            cmd_str = "ipd set" if scoped_type_canonical == "plans" else "set"
            rec_payload = {
                "schema": "aw.agent/v1",
                "kind": "result",
                "cmd": cmd_str,
                "exit": 1,
                "outcome": "findings",
                "verified": True,
                "complete": True,
                "summary": (
                    f"orchestrator {_unready_results[0].id6} is not ready for review ({len(_unready_results[0].findings)} finding(s))"
                    if len(_unready_results) == 1
                    else f"{len(_unready_results)} orchestrator(s) are not ready for review ({len(findings_payload)} finding(s))"
                ),
                "data": {
                    "id6": _unready_results[0].id6
                    if len(_unready_results) == 1
                    else ",".join(r.id6 for r in _unready_results),
                    "setid": _unready_results[0].setid
                    if len(_unready_results) == 1
                    else ",".join(r.setid for r in _unready_results),
                    "ready": False,
                    "target_status": norm_plans_target,
                    "finding_codes": [f["code"] for f in findings_payload],
                    "findings": findings_payload,
                },
            }
            if ctx.is_json:
                print(json.dumps(rec_payload, indent=2))
            else:
                from agent_workflows import agent_schema as _as

                print(_as.render_jsonl_record(rec_payload), end="")
            return 1

        if all(r.rule == "status.terminal_reopen_refused" for r in refusals):
            _reopened = [r.record for r in refusals]
            _summary = (
                f"refusing to move {len(_reopened)} plan(s) BACKWARDS out of a terminal disposition "
                f"to '{norm_plans_target}'. A terminal plan is a historical record: re-opening it in place "
                "would assert that completed, validated work is pending again. AGENTS.md directs a "
                "CORRECTIVE IPD for a post-execution gap, not an in-place edit of the executed plan. "
                "If this plan reached a terminal state in error, pass --allow-terminal-reopen (recorded "
                "in the artifact's history)."
            )
            res = CommandResult(
                command="set",
                status="cannot-run",
                exit_code=2,
                summary=_summary,
                diagnostics=[
                    Diagnostic(
                        location=str(rec.path),
                        rule="status.terminal_reopen_refused",
                        detail=(
                            f"current status '{rec.status or '-'}' is terminal; target "
                            f"'{norm_plans_target}' is not"
                        ),
                        severity="error",
                    )
                    for rec in _reopened
                ],
                next_actions=[
                    NextAction(
                        command="aw ipd scaffold --title <corrective plan title>",
                        description="Write a corrective IPD instead (the AGENTS.md route)",
                    ),
                    NextAction(
                        command=_retry_command(
                            args,
                            raw_args,
                            scoped_type=scoped_type,
                            extra=["--allow-terminal-reopen", "--yes"],
                        ),
                        description="Override: reopen anyway, recorded in the artifact history",
                    ),
                ],
                verified=False,
                complete=False,
            )
            return get_renderer(ctx).emit(res, ctx)

        if all(r.rule == "status.backward_plan_message_required" for r in refusals):
            _err_summary = (
                "aw set: backward plan transition requires an explicit --message"
            )
            res = CommandResult(
                command="set",
                status="cannot-run",
                exit_code=2,
                summary=_err_summary,
                diagnostics=[
                    Diagnostic(
                        location=str(r.record.path),
                        rule="status.backward_plan_message_required",
                        detail=r.reason,
                        severity="error",
                    )
                    for r in refusals
                ],
                next_actions=[
                    NextAction(
                        command=_retry_command(
                            args,
                            raw_args,
                            scoped_type=scoped_type,
                            extra=['--message "<reason>"'],
                        ),
                        description="Specify --message with the demotion reason",
                    )
                ],
                verified=False,
                complete=False,
            )
            return get_renderer(ctx).emit(res, ctx)

        if all(r.rule == "status.unreviewed_approval_refused" for r in refusals):
            id_tokens = list(
                dict.fromkeys(r.record.id6 or r.record.path.name for r in refusals)
            )
            sel_str = " ".join(id_tokens)
            _summary = (
                f"refusing to set {len(refusals)} unreviewed plan(s) to '{norm_plans_target}' "
                "without /aw-plan-review ('- Readiness:' review attestation). Runners refuse to "
                "execute plans without '- Readiness:' (IPD-M113). Run /aw-plan-review first, or "
                "pass --allow-unreviewed to record an explicit override."
            )
            res = CommandResult(
                command="set",
                status="cannot-run",
                exit_code=2,
                summary=_summary,
                diagnostics=[
                    Diagnostic(
                        location=_agent_schema.normalize_repo_path(
                            str(r.record.path), repo_root
                        ),
                        rule="status.unreviewed_approval_refused",
                        detail=r.reason,
                        severity="error",
                    )
                    for r in refusals
                ],
                next_actions=[
                    NextAction(
                        command=f"aw agy review {sel_str}",
                        description="Review plans with Antigravity so /aw-plan-review writes '- Readiness:'",
                    ),
                    NextAction(
                        command=f"aw oc review {sel_str}",
                        description="Review plans with OpenCode so /aw-plan-review writes '- Readiness:'",
                    ),
                    NextAction(
                        command=f"aw codex review {sel_str}",
                        description="Review plans with Codex so /aw-plan-review writes '- Readiness:'",
                    ),
                    NextAction(
                        command=_retry_command(
                            args,
                            _repo_path_free_raw_args(),
                            scoped_type=scoped_type,
                            extra=["--allow-unreviewed", "--yes"],
                        ),
                        description="Override: approve without review (recorded in history; does not write '- Readiness:')",
                    ),
                ],
                verified=False,
                complete=False,
            )
            return get_renderer(ctx).emit(res, ctx)

        if all(r.rule == "status.invalid_transition" for r in refusals):
            res = CommandResult(
                command="set",
                status="findings" if max_exit == 1 else "cannot-run",
                exit_code=max_exit,
                summary=f"Validation error on {refusals[0].record.path.name}: {refusals[0].reason}",
                diagnostics=[
                    Diagnostic(
                        location=str(r.record.path),
                        rule="status.invalid_transition",
                        detail=r.reason,
                        severity="error",
                    )
                    for r in refusals
                ],
            )
            return get_renderer(ctx).emit(res, ctx)

        if (
            len(refusals) == 1
            and refusals[0].rule == "check.graduation-incomplete"
            and refusals[0].readiness
            and hasattr(refusals[0].readiness, "findings")
        ):
            r = refusals[0]
            handoff_res = r.readiness
            res = CommandResult(
                command="set",
                status="findings",
                exit_code=1,
                summary=f"refused: handoff for {r.record.record_type} {r.record.id6} is not ready",
                diagnostics=[
                    Diagnostic(
                        location=str(r.record.path),
                        rule="check.graduation-incomplete",
                        detail=f"[{f.code}] {f.detail}",
                        severity="error",
                    )
                    for f in handoff_res.findings
                ],
                data={
                    "id6": r.record.id6,
                    "source_type": r.record.record_type,
                    "ready": False,
                    "findings": [
                        {
                            "code": f.code,
                            "plan_id6": f.plan_id6,
                            "detail": f.detail,
                            "remedy": f.remedy,
                        }
                        for f in handoff_res.findings
                    ],
                },
            )
            return get_renderer(ctx).emit(res, ctx)

        if len(refusals) == 1 and refusals[0].rule == "spec.conformance":
            r = refusals[0]
            diags = [
                Diagnostic(
                    location=str(r.record.path),
                    rule=r.rule,
                    detail=fix,
                    severity="error",
                )
                for fix in (r.remedy if isinstance(r.remedy, list) else [r.reason])
            ]
            res = CommandResult(
                command="set",
                status="findings",
                exit_code=1,
                summary=f"refused: {r.reason}",
                diagnostics=diags,
            )
            return get_renderer(ctx).emit(res, ctx)

        if len(refusals) == 1:
            r = refusals[0]
            res = CommandResult(
                command="set",
                status="findings",
                exit_code=1,
                summary=f"refused: {r.reason}",
                diagnostics=[
                    Diagnostic(
                        location=str(r.record.path),
                        rule=r.rule,
                        detail=r.reason,
                        severity="error",
                    )
                ],
            )
            return get_renderer(ctx).emit(res, ctx)

        status = "cannot-run" if max_exit == 2 else "findings"
        diags = [
            Diagnostic(
                location=_agent_schema.normalize_repo_path(
                    str(r.record.path), repo_root
                ),
                rule=r.rule,
                detail=r.reason,
                severity="error",
            )
            for r in refusals
        ]
        res = CommandResult(
            command="set",
            status=status,
            exit_code=max_exit,
            summary=f"{len(refusals)} record(s) refused by pre-flight gates",
            diagnostics=diags,
            verified=False,
            complete=False,
        )
        return get_renderer(ctx).emit(res, ctx)

    # Human mode rendering
    prefix = getattr(args, "_verb_label", None) or (
        "aw backlog set"
        if (scoped_type_canonical == "backlog" or scoped_type == "backlog")
        else (
            "aw specs set"
            if (scoped_type_canonical == "specs" or scoped_type == "specs")
            else "aw set"
        )
    )

    for r in refusals:
        if r.rule == "status.invalid_transition":
            if (
                scoped_type_canonical == "specs"
                or scoped_type == "specs"
                or (r.record and r.record.record_type == "specs")
            ):
                msg = r.reason or ""
                if msg.startswith(f"{prefix}:") or msg.startswith("aw specs set:"):
                    sys.stderr.write(f"{msg.rstrip()}\n")
                else:
                    sys.stderr.write(f"{prefix}: {msg.rstrip()}\n")
            else:
                sep = " " if r.reason and r.reason.rstrip().endswith(".") else ". "
                term.status(
                    "fail",
                    f"Validation error on {r.record.path.name}: {r.reason}{sep}Refusing before making changes.",
                )
        elif r.rule == "status.orchestrator_not_ready":
            if r.readiness is not None:
                term.line(
                    _orch_readiness.render_human(
                        r.readiness, target_status=norm_plans_target, term=term
                    )
                )
        elif r.rule == "check.graduation-incomplete":
            sys.stderr.write(f"{prefix}: refused: {r.reason}.\n")
            if r.readiness and hasattr(r.readiness, "findings"):
                for f in r.readiness.findings:
                    subj = f" [{f.plan_id6}]" if f.plan_id6 else ""
                    sys.stderr.write(f"  - [{f.code}]{subj} {f.detail}\n")
                    if f.remedy:
                        sys.stderr.write(f"    Remedy: {f.remedy}\n")
        elif r.rule == "spec.conformance":
            sys.stderr.write(f"{prefix}: {r.reason}:\n")
            if r.remedy:
                if isinstance(r.remedy, list):
                    for fix in r.remedy:
                        sys.stderr.write(f"  {fix}\n")
                else:
                    sys.stderr.write(f"  {r.remedy}\n")
        elif r.rule in (
            "status.terminal_reopen_refused",
            "status.backward_plan_message_required",
            "status.unreviewed_approval_refused",
        ):
            pass
        else:
            sys.stderr.write(f"{prefix}: refused: {r.reason}.\n")
            if r.remedy:
                if isinstance(r.remedy, list):
                    for fix in r.remedy:
                        sys.stderr.write(f"  - {fix}\n")
                else:
                    sys.stderr.write(f"  - {r.remedy}\n")

    reopened = [r for r in refusals if r.rule == "status.terminal_reopen_refused"]
    if reopened:
        _human_reopened_lines = [
            f"  - {r.record.id6 or r.record.path.name}: {r.record.status or '-'} -> {norm_plans_target}"
            for r in reopened
        ]
        _retry_reopen_cmd = _retry_command(
            args,
            raw_args,
            scoped_type=scoped_type,
            extra=["--allow-terminal-reopen", "--yes"],
        )
        _human_summary = (
            f"Refusing to move {len(reopened)} plan(s) out of a terminal disposition to '{norm_plans_target}'.\n"
            + "\n".join(_human_reopened_lines)
            + "\nA terminal plan is a historical record; AGENTS.md directs a corrective IPD for a post-execution gap, not an in-place edit.\n"
            "Remedies:\n"
            "  - Write a corrective IPD instead: aw ipd scaffold --title <corrective plan title>\n"
            f"  - Override to reopen anyway (recorded in history): {_retry_reopen_cmd}"
        )
        term.status("fail", _human_summary)

    backwards = [
        r for r in refusals if r.rule == "status.backward_plan_message_required"
    ]
    if backwards:
        _err_summary = "aw set: backward plan transition requires an explicit --message"
        _retry_cmd = _retry_command(
            args,
            raw_args,
            scoped_type=scoped_type,
            extra=['--message "<reason>"'],
        )
        _demoted_lines = [
            f"  - {r.record.id6 or r.record.path.name}: {normalize_target_status(r.record.status or 'draft', 'plans').strip().lower()} -> {norm_plans_target}"
            for r in backwards
        ]
        term.status(
            "fail",
            f"{_err_summary} explaining why the plan was demoted; refusing before making changes:\n"
            + "\n".join(_demoted_lines)
            + f"\nRetry with:\n  {_retry_cmd}",
        )

    unreviewed = [r for r in refusals if r.rule == "status.unreviewed_approval_refused"]
    if unreviewed:
        id_tokens = list(
            dict.fromkeys(r.record.id6 or r.record.path.name for r in unreviewed)
        )
        sel_str = " ".join(id_tokens)
        _unrev_lines = [
            f"  - {r.record.id6 or r.record.path.name}: "
            f"{normalize_target_status(r.record.status or 'draft', 'plans').strip().lower()} "
            f"-> {norm_plans_target} ({r.reason})"
            for r in unreviewed
        ]
        _retry_unrev_cmd = _retry_command(
            args,
            _repo_path_free_raw_args(),
            scoped_type=scoped_type,
            extra=["--allow-unreviewed"],
        )
        term.status(
            "fail",
            f"Refusing to set {len(unreviewed)} unreviewed plan(s) to '{norm_plans_target}' "
            "before making changes:\n"
            + "\n".join(_unrev_lines)
            + "\nApproving unreviewed plans skips /aw-plan-review and leaves '- Readiness:' unset, "
            "so runners will refuse to execute them with IPD-M113.\n"
            "Next:\n"
            f"  - Review first: aw agy review {sel_str} (or aw oc review {sel_str} / aw codex review {sel_str})\n"
            f"  - Review and execute end-to-end: aw agy run --full-auto {sel_str} (or aw oc run --full-auto {sel_str} / aw codex run --full-auto {sel_str})\n"
            f"  - Override anyway (records --allow-unreviewed in history; does not write '- Readiness:'): {_retry_unrev_cmd}",
        )

    if has_passing:
        term.line(
            "aw set: hint: pass --skip-refused to apply passing records and skip refused ones."
        )

    return max_exit


def run_set_command(
    raw_args: list[str],
    scoped_type: str | None = None,
    repo_root: Path | None = None,
    args: argparse.Namespace | None = None,
    term: Term | None = None,
    gate_root: Path | None = None,
    lane_carrier_ref: str | None = None,
    lane_carrier_path: str | None = None,
) -> int:
    """Core execution engine for `aw set`, `aw ipd set`, `aw spec set`, etc."""
    if term is None:
        term = Term()
    if repo_root is None:
        from agent_workflows.project_context import resolve_verb_repo_root

        repo_root = resolve_verb_repo_root(getattr(args, "dir", None) if args else None)

    if args is None:
        args = argparse.Namespace()

    if not raw_args:
        term.status("fail", "aw set: missing status and target selector(s).")
        return 2

    def _emit_exit2(msg: str, *, stderr_human: bool = False) -> int:
        from agent_workflows.renderers import get_renderer as _get_renderer
        from agent_workflows.result_types import (
            CommandResult as _CommandResult,
            select_output as _select_output,
        )

        _ctx = _select_output(args)
        if _ctx.is_agent or _ctx.is_json:
            _res = _CommandResult(
                command="set",
                status="cannot-run",
                exit_code=2,
                summary=msg,
                applied=False,
                complete=False,
            )
            return _get_renderer(_ctx).emit(_res, _ctx)
        if stderr_human:
            sys.stderr.write(f"{msg}\n")
        else:
            term.status("fail", msg)
        return 2

    def _validate_plan_exec_flags() -> int | None:
        _att = getattr(args, "attended", None)
        if _att is not None:
            _err = _refuse_unsafe_descriptive(
                "aw set", "--attended", _att, bound_length=True
            )
            if _err:
                return _emit_exit2(_err, stderr_human=True)
            _att_norm = str(_att).strip().lower()
            if _att_norm not in (_ipd_schema.ATTENDED_REQUIRED, "-"):
                return _emit_exit2(
                    f"aw set: --attended must be '{_ipd_schema.ATTENDED_REQUIRED}' or '-' "
                    f"(got {_att!r})"
                )
            args.attended = _att_norm

        _mc = getattr(args, "main_checkout", None)
        if _mc is not None:
            _err = _refuse_unsafe_descriptive(
                "aw set", "--main-checkout", _mc, bound_length=True
            )
            if _err:
                return _emit_exit2(_err, stderr_human=True)
            _mc_norm = str(_mc).strip().lower()
            if _mc_norm not in (_ipd_schema.MAIN_CHECKOUT_REQUIRED, "-"):
                return _emit_exit2(
                    f"aw set: --main-checkout must be '{_ipd_schema.MAIN_CHECKOUT_REQUIRED}' or '-' "
                    f"(got {_mc!r})"
                )
            args.main_checkout = _mc_norm

        _li = getattr(args, "local_inputs", None)
        if _li is not None:
            if isinstance(_li, str):
                _err = _refuse_unsafe_descriptive(
                    "aw set", "--local-inputs", _li, bound_length=False
                )
                if _err:
                    return _emit_exit2(_err, stderr_human=True)
                if _li.strip() == "-":
                    args.local_inputs = "-"
                else:
                    _parsed_li, _li_err = _ipd_schema.parse_local_inputs(_li)
                    if _li_err is not None:
                        return _emit_exit2(
                            f"aw set: invalid --local-inputs value: {_li_err}"
                        )
                    args.local_inputs = ",".join(_parsed_li)
            elif isinstance(_li, list):
                for _elem in _li:
                    if isinstance(_elem, str):
                        _err = _refuse_unsafe_descriptive(
                            "aw set", "--local-inputs", _elem, bound_length=False
                        )
                        if _err:
                            return _emit_exit2(_err, stderr_human=True)
                _parsed_li, _li_err = _ipd_schema.parse_local_inputs(_li)
                if _li_err is not None:
                    return _emit_exit2(
                        f"aw set: invalid --local-inputs value: {_li_err}"
                    )
                args.local_inputs = ",".join(_parsed_li)
            else:
                return _emit_exit2(
                    "aw set: invalid --local-inputs value: must be a comma-separated string or '-'"
                )
        return None

    def _check_main_checkout_pairing(records: Sequence[ArtifactRecord]) -> int | None:
        _mc_arg = getattr(args, "main_checkout", None)
        _att_arg = getattr(args, "attended", None)
        if _mc_arg is None and _att_arg is None:
            return None
        _violations: list[str] = []
        for _rec in records:
            if _rec.record_type != "plans":
                continue
            _cur = _record_state(_rec, repo_root)
            if _att_arg == "-":
                _eff_att: str | None = None
            elif _att_arg is not None:
                _eff_att = str(_att_arg).strip().lower()
            else:
                _raw_cur_att = _cur.get("attended")
                _eff_att = (
                    str(_raw_cur_att).strip().lower()
                    if _raw_cur_att is not None
                    else None
                )
            if _mc_arg == "-":
                _eff_mc: str | None = None
            elif _mc_arg is not None:
                _eff_mc = str(_mc_arg).strip().lower()
            else:
                _raw_cur_mc = _cur.get("main_checkout")
                _eff_mc = (
                    str(_raw_cur_mc).strip().lower()
                    if _raw_cur_mc is not None
                    else None
                )
            if (
                _eff_mc == _ipd_schema.MAIN_CHECKOUT_REQUIRED
                and _eff_att != _ipd_schema.ATTENDED_REQUIRED
            ):
                _violations.append(_rec.id6 or _rec.path.name)
        if _violations:
            _detail = ", ".join(_violations)
            return _emit_exit2(
                f"aw set: main_checkout: required requires attended: required "
                f"(refusing {_detail}; pass --attended required or clear with --main-checkout -)."
            )
        return None

    # Allow status-omitted metadata updates for `--attended`, `--main-checkout`, or
    # `--local-inputs` when a single selector is passed (e.g. `aw ipd set --main-checkout required <id6>`):
    # resolve the plan's current status and delegate to the standard same-status (no-op) transition path.
    _early_plan_flags = [
        flag
        for attr, flag in (
            ("attended", "--attended"),
            ("main_checkout", "--main-checkout"),
            ("local_inputs", "--local-inputs"),
        )
        if getattr(args, attr, None) is not None
    ]
    if _early_plan_flags and len(raw_args) == 1:
        _first_norm = normalize_target_status(raw_args[0], "plans").strip().lower()
        if (
            _first_norm not in _plans_mod.RECOGNIZED
            and canonical_type(raw_args[0]) is None
        ):
            _rc_val = _validate_plan_exec_flags()
            if _rc_val is not None:
                return _rc_val
            _scope_canon = canonical_type(scoped_type)
            _all_recs = inventory_all_artifacts(repo_root, scoped_type=_scope_canon)
            _matches = match_selector(
                raw_args[0], _all_recs, repo_root, scoped_type=_scope_canon
            )
            if not _matches:
                if _scope_canon:
                    return _emit_exit2(
                        f"No {_scope_canon} artifact matched '{raw_args[0]}'."
                    )
                return _emit_exit2(f"No artifact matched '{raw_args[0]}'.")
            _non_plans = [m for m in _matches if m.record_type != "plans"]
            if _non_plans:
                _detail = ", ".join(
                    f"{m.id6 or m.path.name} ({m.record_type})" for m in _non_plans
                )
                _flags_str = ", ".join(_early_plan_flags)
                return _emit_exit2(
                    f"aw set: {_flags_str} is only valid for plan/IPD artifacts; "
                    f"refusing non-plan target(s): {_detail}."
                )
            _rc_pair = _check_main_checkout_pairing(_matches)
            if _rc_pair is not None:
                return _rc_pair
            by_status: dict[str, list[str]] = {}
            for _m in _matches:
                _cur_st = (
                    normalize_target_status(_m.status or "draft", "plans")
                    .strip()
                    .lower()
                )
                if _cur_st not in _plans_mod.RECOGNIZED:
                    _cur_st = "draft"
                by_status.setdefault(_cur_st, []).append(_m.id6 or str(_m.path))
            _rc_max = 0
            for _cur_st, _sels in by_status.items():
                _rc = run_set_command(
                    [_cur_st, *_sels],
                    scoped_type="plans",
                    repo_root=repo_root,
                    args=args,
                    term=term,
                    gate_root=gate_root,
                    lane_carrier_ref=lane_carrier_ref,
                    lane_carrier_path=lane_carrier_path,
                )
                if _rc > _rc_max:
                    _rc_max = _rc
            return _rc_max

    first_tok = raw_args[0]
    target_status: str
    selector_tokens: list[str]

    if (
        scoped_type is None
        and canonical_type(first_tok) is not None
        and len(raw_args) >= 3
    ):
        scoped_type = canonical_type(first_tok)
        target_status = raw_args[1]
        selector_tokens = raw_args[2:]
    else:
        target_status = raw_args[0]
        selector_tokens = raw_args[1:]

    if scoped_type == "specs" and getattr(args, "history_date", None):
        try:
            _spec_date_refusal(repo_root)
        except ValueError as exc:
            label = getattr(args, "_verb_label", None) or "aw specs set"
            term.status("fail", f"{label}: {exc}")
            return 1

    if not selector_tokens:
        term.status(
            "fail",
            "aw set: at least one target selector (id6, setid, or filename) is required.",
        )
        return 2

    try:
        selector_spec = _sel.parse_selector_namespace(args, dest_prefix="sel_")
    except ValueError as exc:
        err_msg = str(exc)
        from agent_workflows.renderers import get_renderer as _get_set_renderer
        from agent_workflows.result_types import CommandResult as _SetCmdResult
        from agent_workflows.result_types import select_output as _select_set_output

        _sel_ctx = _select_set_output(args)
        if _sel_ctx.is_agent or _sel_ctx.is_json:
            res = _SetCmdResult(
                command="set",
                status="cannot-run",
                exit_code=2,
                summary=err_msg,
            )
            return _get_set_renderer(_sel_ctx).emit(res, _sel_ctx)
        term.status("fail", f"aw set: {err_msg}")
        return 2

    scoped_type_canonical = canonical_type(scoped_type)

    # setidhard 39rez-moq17 E-04: validate + canonicalize `--graduated-to` ONCE, here, BEFORE any artifact
    # is resolved or written, so a malformed setid refuses with exit 2 instead of being persisted and
    # then reported by `aw check`. Canonicalizing at the entry (rather than per record inside
    # `apply_status_change`) means every target of a multi-selector call gets the same bytes, and the
    # write site stays a pure write like its four neighbours. The shape authority is the shared
    # `plans.is_set_id_valid`, reached through `releases.canonicalize_graduated_to`; `-` clears.
    if getattr(args, "graduated_to", None) is not None:
        from agent_workflows import releases as _releases_gt

        _gt_canonical, _gt_err = _releases_gt.canonicalize_graduated_to(
            getattr(args, "graduated_to", None)
        )
        if _gt_err:
            term.status("fail", f"aw set: {_gt_err}")
            return 2
        args.graduated_to = _gt_canonical

    # IPD 82ren-buh20 E-03 / IPD 54may-zog54 E-02: validate `--from-backlog` BEFORE any artifact is
    # resolved or written, running descriptive-safety first (bound_length=False so multi-ID lists are
    # not capped at 300 chars while newlines/control characters fail with the exact --from-backlog/newline
    # refusal), then parsing and normalizing comma-separated tokens and checking every ID against
    # `backlog.existing_backlog_ids` (preserving the non-empty corpus guard).
    raw_fb = getattr(args, "from_backlog", None)
    if isinstance(raw_fb, str):
        _fb_safe_err = _refuse_unsafe_descriptive(
            "aw set", "--from-backlog", raw_fb, bound_length=False
        )
        if _fb_safe_err:
            return _emit_exit2(_fb_safe_err, stderr_human=True)
    fb_val, fb_err = _normalize_from_backlog_flag(raw_fb)
    if fb_err is not None:
        return _emit_exit2(f"aw set: {fb_err}")
    if fb_val is not None:
        args.from_backlog = fb_val
    if fb_val is not None and fb_val != "-":
        from agent_workflows import backlog as _backlog

        known_backlog = _backlog.existing_backlog_ids(repo_root)
        if known_backlog:
            missing_fb = [
                bid
                for bid in _ipd_schema.parse_from_backlog_ids(fb_val)
                if bid not in known_backlog
            ]
            if missing_fb:
                if len(missing_fb) == 1:
                    return _emit_exit2(
                        f"aw set: unresolvable backlog id '{missing_fb[0]}' "
                        "(does not resolve to an existing backlog item)"
                    )
                return _emit_exit2(
                    f"aw set: unresolvable backlog ids {', '.join(repr(m) for m in missing_fb)} "
                    "(do not resolve to existing backlog items)"
                )

    # IPD 40qad-ked18 E-02 (review finding PR-504): validate `--from-spec` value BEFORE any artifact
    # is resolved or written, so an unresolvable spec id6 refuses with a nonzero exit instead of
    # creating a dangling link.
    # THE ASYMMETRY WITH `--from-backlog` IS DELIBERATE AND MUST BE STATED IN THE CODE:
    # `--from-backlog` performs no value validation at all, so an unresolvable backlog ID is
    # caught only afterwards by `check.from-backlog-dangling`. Adding a refusal here is
    # deliberately STRICTER than its twin, because adding a refusal costs nothing while the
    # alternative writes a known-bad link that errors on `check.from-spec-dangling`.
    # The id is resolved against the SAME `_iter_spec_records` plus `specs._existing_spec_ids`
    # union E-04 uses, reached through the shared `check_engine.known_spec_ids` helper rather
    # than a second construction (P8). An EMPTY union skips the refusal so an invisible spec
    # corpus cannot make every write fail.
    fs_val = _normalize_id_flag(getattr(args, "from_spec", None))
    if fs_val is not None:
        args.from_spec = fs_val
    if fs_val is not None and fs_val != "-":
        from agent_workflows import check_engine as _ce

        known = _ce.known_spec_ids(repo_root)
        if known and fs_val not in known:
            return _emit_exit2(
                f"aw set: unresolvable spec id '{fs_val}' (does not resolve to an existing spec)"
            )

    br_val = _normalize_id_flag(
        getattr(args, "blocks_release", None), sentinels=("-", "next")
    )
    if br_val is not None:
        args.blocks_release = br_val

    raw_sup = getattr(args, "supersedes", None)
    sup_val: str | None = None
    if raw_sup is not None:
        if isinstance(raw_sup, str):
            _sup_safe_err = _refuse_unsafe_descriptive(
                "aw set", "--supersedes", raw_sup, bound_length=True
            )
            if _sup_safe_err:
                return _emit_exit2(_sup_safe_err, stderr_human=True)
            sup_val = _normalize_id_flag(raw_sup.strip())
        else:
            return _emit_exit2(
                f"aw set: invalid --supersedes value {raw_sup!r} "
                "(expected a valid artifact ID or '-' to clear)"
            )
        if sup_val != "-" and not _core.is_valid_artifact_id(sup_val or ""):
            return _emit_exit2(
                f"aw set: invalid --supersedes value {raw_sup!r} "
                "(expected a valid artifact ID or '-' to clear)"
            )
        args.supersedes = sup_val

    # relexempt 76war-xos50 E-05: validate release exemption flags BEFORE resolving or writing anything
    _rel_exempt_kind = getattr(args, "release_exempt_kind", None)
    _rel_exempt_ref = getattr(args, "release_exempt_ref", None)
    if _rel_exempt_kind is not None or _rel_exempt_ref is not None:
        from agent_workflows import backlog as _backlog

        _exempt_err = _backlog.validate_release_exempt_flags(
            "aw set", _rel_exempt_kind, _rel_exempt_ref
        )
        if _exempt_err:
            term.status("fail", _exempt_err)
            return 2

    # IPD 69tay-pod97 E-02, E-03: validate descriptive and identity fields BEFORE resolving or writing
    # anything, so an unsafe value carrying newlines, control characters, or exceeding length bounds
    # refuses with exit 2 without mutating artifacts or forging workflow history / front matter
    # across any tree. Mode is line-integrity only for --message (no length bound); bounded for
    # --actor, --gate-ref, --gate-summary, --blocks-release, and --gate-kind.
    for _val, _flag, _bound in [
        (getattr(args, "message", None), "--message", False),
        (getattr(args, "actor", None), "--actor", True),
        (getattr(args, "gate_ref", None), "--gate-ref", True),
        (getattr(args, "gate_summary", None), "--gate-summary", True),
        (getattr(args, "blocks_release", None), "--blocks-release", True),
        (getattr(args, "gate_kind", None), "--gate-kind", True),
        (getattr(args, "from_backlog", None), "--from-backlog", False),
        (getattr(args, "attended", None), "--attended", True),
        (getattr(args, "main_checkout", None), "--main-checkout", True),
        (getattr(args, "local_inputs", None), "--local-inputs", False),
    ]:
        if _val is not None:
            if isinstance(_val, list):
                for _elem in _val:
                    if isinstance(_elem, str):
                        _err = _refuse_unsafe_descriptive(
                            "aw set", _flag, _elem, bound_length=_bound
                        )
                        if _err:
                            return _emit_exit2(_err, stderr_human=True)
            elif isinstance(_val, str):
                _err = _refuse_unsafe_descriptive(
                    "aw set", _flag, _val, bound_length=_bound
                )
                if _err:
                    if _flag in ("--attended", "--main-checkout", "--local-inputs"):
                        return _emit_exit2(_err, stderr_human=True)
                    sys.stderr.write(f"{_err}\n")
                    return 2

    _passed_actor_cli = getattr(args, "actor", None)
    if _passed_actor_cli is not None:
        from agent_workflows import artifact_meta as _am_cli

        try:
            _am_cli.validate_actor_string(
                "--actor", str(_passed_actor_cli), repo_root=repo_root
            )
        except ValueError as exc:
            sys.stderr.write(f"aw set: {exc}\n")
            return 2

    # IPD 92viv-cov53 E-02: validate --work-kind and --priority enum values before resolving or writing anything
    from agent_workflows import backlog as _backlog_mod

    _wk_val = getattr(args, "work_kind", None)
    if _wk_val is not None:
        if _wk_val not in _backlog_mod.KINDS:
            term.status(
                "fail",
                f"aw set: --work-kind must be one of {sorted(_backlog_mod.KINDS)}",
            )
            return 2

    _prio_val = getattr(args, "priority", None)
    if _prio_val is not None:
        if _prio_val not in _backlog_mod.PRIORITIES:
            term.status(
                "fail",
                f"aw set: --priority must be one of {sorted(_backlog_mod.PRIORITIES)}",
            )
            return 2

    _sp_val = getattr(args, "scope_paths", None)
    if _sp_val is not None:
        _sp_canon, _sp_err = _ipd_schema.canonical_scope_paths(_sp_val)
        if _sp_err is not None or _sp_canon is None:
            term.status(
                "fail",
                f"aw set: invalid --scope-paths value: {_sp_err}",
            )
            return 2

    _rc_plan_flags = _validate_plan_exec_flags()
    if _rc_plan_flags is not None:
        return _rc_plan_flags

    prefix = getattr(args, "_verb_label", None) or (
        "aw backlog set"
        if (scoped_type_canonical == "backlog" or scoped_type == "backlog")
        else "aw set"
    )

    # IPD 92viv-cov53 E-03: validate --gate-dir and paired lane-carrier flags before resolving or writing anything
    gate_dir_arg = getattr(args, "gate_dir", None) if args is not None else None
    if gate_root is None and args is not None:
        if gate_dir_arg is not None:
            from agent_workflows.project_context import resolve_verb_repo_root

            gate_root = resolve_verb_repo_root(gate_dir_arg)
        elif getattr(args, "gate_root", None) is not None:
            gate_root = getattr(args, "gate_root", None)

    from agent_workflows.result_types import select_output

    ctx_early = select_output(args)
    is_dry_run_early = getattr(args, "dry_run", False) if args else False
    yes_early = (
        bool(getattr(args, "yes", False) or getattr(args, "assume_yes", False))
        if args
        else False
    )
    requires_confirmation = (
        (ctx_early.is_agent or ctx_early.is_json)
        and not is_dry_run_early
        and not yes_early
    )

    if gate_root is not None and not requires_confirmation:
        from agent_workflows.project_context import is_project_dir

        if not is_project_dir(gate_root):
            sys.stderr.write(
                f"{prefix}: --gate-dir '{gate_dir_arg or gate_root}' is not an agent-workflows project root\n"
            )
            return 2

    if gate_root is None:
        gate_root = repo_root

    if lane_carrier_ref is None and args is not None:
        lane_carrier_ref = getattr(args, "lane_carrier_ref", None)
    if lane_carrier_path is None and args is not None:
        lane_carrier_path = getattr(args, "lane_carrier_path", None)

    if (lane_carrier_ref is not None and lane_carrier_path is None) or (
        lane_carrier_path is not None and lane_carrier_ref is None
    ):
        if lane_carrier_ref is not None:
            sys.stderr.write(
                f"{prefix}: --lane-carrier-ref requires --lane-carrier-path\n"
            )
        else:
            sys.stderr.write(
                f"{prefix}: --lane-carrier-path requires --lane-carrier-ref\n"
            )
        return 2

    # Coalesce repeated freshness scans and SQLite state queries across pre-flight,
    # apply (paired with batch_writes), and post-apply orchestrator loops.
    # `_meta_scan` keeps one SQLite WAL connection open until just before self-commit;
    # `_preflight_scan` drops selector in-memory caches before mutations start.
    from agent_workflows import artifact_meta as _am

    _meta_scan = contextlib.ExitStack()
    _meta_scan.enter_context(_am.scan_once())
    _preflight_scan = contextlib.ExitStack()
    _preflight_scan.enter_context(_sel.scan_once())
    _preflight_completed = False
    precomputed_staleness: dict[Path, Any] | None = None
    _orchestrator_paths: set[Path] = set()
    try:
        all_records = inventory_all_artifacts(
            repo_root, scoped_type=scoped_type_canonical
        )

        resolved_by_token: dict[str, list[ArtifactRecord]] = {}
        matched_records: list[ArtifactRecord] = []
        seen_paths: set[str] = set()

        force = bool(getattr(args, "force", False))
        for tok in selector_tokens:
            matches = match_selector(
                tok, all_records, repo_root, scoped_type=scoped_type_canonical
            )
            if not matches:
                if scoped_type_canonical:
                    term.status(
                        "fail", f"No {scoped_type_canonical} artifact matched '{tok}'."
                    )
                else:
                    term.status("fail", f"No artifact matched '{tok}'.")
                return 2

            for m in matches:
                t = _non_lifecycle_record_type(m.path, repo_root)
                if t:
                    term.status(
                        "fail",
                        f"Selector '{tok}' resolved to a {t} record ({m.path}); "
                        f"{t} records have no status lifecycle, so aw set cannot change them. "
                        "Refusing before making changes.",
                    )
                    return 2

            # IPD 88voj-juv93 E-07: kind-aware ambiguity for the MUTATING `set` verb. A setid legitimately
            # transitions a whole Set (act on all, no --force); a UNIQUE-id collision (id6/path/stem)
            # ALWAYS refuses; a filename SUBSTRING multi-match refuses unless --force. Determine the
            # winning kind via the unified resolver (scoped to the matched type when known).
            if len(matches) > 1:
                _kind = None
                _probe_type = scoped_type_canonical or (
                    matches[0].record_type if matches else None
                )
                if _probe_type:
                    _kind = _sel.resolve(repo_root, _probe_type, tok).kind
                if _kind == _sel.MATCH_SETID:
                    pass  # intentional multi-target
                elif _kind in _sel.UNIQUE_KINDS:
                    cand = "\n  ".join(str(m.path) for m in matches)
                    term.status(
                        "fail",
                        f"Selector '{tok}' is a {_kind} collision matching multiple files "
                        f"(a data bug to fix, not overridable by --force):\n  {cand}",
                    )
                    return 2
                elif not force:
                    cand = "\n  ".join(str(m.path) for m in matches)
                    term.status(
                        "fail",
                        f"Selector '{tok}' is ambiguous ({_kind or 'substring'}) matching multiple "
                        f"files; pass --force to act on all:\n  {cand}",
                    )
                    return 2

            # setidfix `60kix-cag14` E-02: THIS REFUSAL IS LIVE AND LOAD-BEARING. DO NOT DELETE IT AS DEAD
            # CODE. `match_selector` does narrow `record_types` to `scoped_type` (its `if scoped_type:`
            # branch setting `record_types = (canonical,)`), so it is
            # tempting to conclude a scoped call can never surface a foreign type and that this branch is
            # unreachable. That conclusion is FALSE FOR ONE SELECTOR KIND: the pre-filter only narrows
            # which types the RESOLVER is QUERIED for, while `selectors.resolve`'s FIRST precedence rule
            # (direct PATH) matches an existing FILE regardless of the type it was asked about, after
            # which `detect_artifact_type` reads the record's real type off the real path. MEASURED:
            # `match_selector(<a plan path>, scoped_type="specs")` returns one match of type `plans`.
            # So a type-scoped verb handed a foreign-type PATH reaches here, and this is the ONLY guard
            # between it and a cross-type write. Deleting it was measured to let
            # `aw specs set approved <a plan path> --yes --by-human` rewrite the PLAN to `approved` and
            # append a forged `--by-human` human-approval attestation to that plan's own history. Pinned
            # by `test_scoped_verb_refuses_a_foreign_type_path_and_writes_nothing`; if that test ever
            # looks removable, re-read this comment first.
            if scoped_type_canonical:
                mismatches = [
                    m for m in matches if m.record_type != scoped_type_canonical
                ]
                if mismatches:
                    mismatch_types = sorted({m.record_type for m in mismatches})
                    term.status(
                        "fail",
                        f"Type mismatch: selector '{tok}' resolved to artifact(s) of type {mismatch_types}, "
                        f"but command is scoped to '{scoped_type_canonical}'. Refusing before making changes.",
                    )
                    return 2

            # setidfix `60kix-cag14` E-03 + E-04, implementing spec `53kus-woy60` N1/N4: a setid is a SHARED
            # cross-type TOPIC label, so ONE token routinely names artifacts of several types. On the
            # UNTYPED verb (`aw set`, the only surface reached with `scoped_type=None`) that makes the
            # operator's intent genuinely unknown, and BOTH previous behaviors were wrong:
            #   * when the requested status was invalid for one matched type, the per-record
            #     `validate_transition_allowed` loop below died on whichever foreign artifact it reached
            #     first, reporting an unrelated type's vocabulary (measured: `aw set approved
            #     agentadhere` naming a BACKLOG item's valid-status list when the operator plainly meant
            #     the 7-plan Set);
            #   * when the status was valid for SEVERAL matched types - the COMMON case, since 15
            #     statuses in `TYPE_STATUSES` are valid for two or more types - it silently wrote ALL of
            #     them (measured: `aw set to-review <setid shared by a plan and a spec> --yes` rewrote
            #     both at exit 0). N4 forbids exactly that: report the CANDIDATES BY TYPE, never guess.
            # SO WE REFUSE AND ASK FOR THE TYPE, with ONE code path covering both cases, and print the
            # candidates grouped by type with a RUNNABLE disambiguating command for each.
            # THE DISAMBIGUATING SPELLING ALREADY SHIPS: `run_set_command` accepts a LEADING TYPE TOKEN
            # on the untyped verb (see the `canonical_type(first_tok)` adoption at the top of this
            # function), so `aw set <type> <status> <selector>` resolves within one type today. DO NOT
            # ADD A `--type` FLAG; it would be a second spelling for a shipped one.
            # NOT OVERRIDABLE BY `--force`, on the id6-collision precedent above: `--force` means "yes,
            # act on all the files this ONE type matched", and cross-type fan-out is a different
            # question (which tree did you mean?) whose answer is a type scope. A confirmation flag was
            # the considered alternative and was REJECTED here because plan `59maw-rop82` (Set `setterguard`,
            # carrying backlog `11juh-pew18`) OWNS the confirmation-before-write question for every setter;
            # implementing confirmation here too would be a second implementation of that fix.
            # WITHIN-TYPE setid fan-out is untouched and stays deliberate (IPD `88voj-juv93` E-07): this
            # refusal fires only when the matched records span MORE THAN ONE type.
            if scoped_type_canonical is None and (
                selector_spec.types or selector_spec.not_types
            ):
                matches = [
                    m
                    for m in matches
                    if (
                        not selector_spec.types
                        or _sel.TYPE_ALIASES.get(
                            m.record_type.lower(), m.record_type.lower()
                        )
                        in selector_spec.types
                    )
                    and (
                        not selector_spec.not_types
                        or _sel.TYPE_ALIASES.get(
                            m.record_type.lower(), m.record_type.lower()
                        )
                        not in selector_spec.not_types
                    )
                ]
                if not matches:
                    continue

            if scoped_type_canonical is None:
                matched_types = sorted({m.record_type for m in matches})
                if len(matched_types) > 1:
                    by_type: dict[str, list[ArtifactRecord]] = {}
                    for m in matches:
                        by_type.setdefault(m.record_type, []).append(m)
                    width = max(len(t) for t in matched_types)
                    lines = [
                        f"Selector '{tok}' names artifacts of {len(matched_types)} types "
                        f"({', '.join(matched_types)}), so 'aw set' cannot tell which you meant. "
                        "A setid is a shared cross-type topic label, not an identity; name the type "
                        "you meant. Candidates by type:"
                    ]
                    for rtype in matched_types:
                        n = len(by_type[rtype])
                        lines.append(
                            f"  {rtype.ljust(width)}  {n} artifact(s): "
                            f"aw set {rtype} {target_status} {tok}"
                        )
                    lines.append("Refusing before making changes; nothing was written.")
                    term.status("fail", "\n".join(lines))
                    return 2

            resolved_by_token[tok] = matches
            for m in matches:
                rp_key = str(m.path.resolve())
                if rp_key not in seen_paths:
                    seen_paths.add(rp_key)
                    matched_records.append(m)

        from agent_workflows.renderers import get_renderer
        from agent_workflows.result_types import (
            Change,
            CommandResult,
            Diagnostic,
            NextAction,
            select_output,
        )

        ctx = select_output(args)

        if not selector_spec.is_empty and matched_records:
            sel_recs = _sel.selector_records(
                repo_root, [r.path for r in matched_records]
            )
            kept_recs = _sel.filter_records(
                sel_recs, selector_spec, repo_root=repo_root
            )
            kept_obj_ids = {id(r) for r in kept_recs}
            matched_records = [
                matched_records[i]
                for i, r in enumerate(sel_recs)
                if id(r) in kept_obj_ids
            ]

        if not selector_spec.is_empty and not matched_records:
            msg = "no matching artifacts after selector filters; nothing was written."
            if ctx.is_agent or ctx.is_json:
                res = CommandResult(
                    command="set",
                    status="clean",
                    exit_code=0,
                    summary=msg,
                    applied=False,
                    complete=True,
                )
                return get_renderer(ctx).emit(res, ctx)
            term.status("info", f"aw set: {msg}")
            return 0

        _plan_only_flags = [
            flag
            for attr, flag in (
                ("attended", "--attended"),
                ("main_checkout", "--main-checkout"),
                ("local_inputs", "--local-inputs"),
            )
            if getattr(args, attr, None) is not None
        ]
        if _plan_only_flags:
            non_plans = [r for r in matched_records if r.record_type != "plans"]
            if non_plans:
                detail = ", ".join(
                    f"{r.id6 or r.path.name} ({r.record_type})" for r in non_plans
                )
                flags_str = ", ".join(_plan_only_flags)
                msg = (
                    f"aw set: {flags_str} is only valid for plan/IPD artifacts; "
                    f"refusing non-plan target(s): {detail}."
                )
                if ctx.is_agent or ctx.is_json:
                    res = CommandResult(
                        command="set",
                        status="cannot-run",
                        exit_code=2,
                        summary=msg,
                        applied=False,
                        complete=False,
                    )
                    return get_renderer(ctx).emit(res, ctx)
                term.status("fail", msg)
                return 2

        _rc_pair_main = _check_main_checkout_pairing(matched_records)
        if _rc_pair_main is not None:
            return _rc_pair_main

        if sup_val is not None:
            from agent_workflows import check_engine as _ce_sup

            known_plans_cache: set[str] | None = None
            known_specs_cache: set[str] | None = None
            for rec in matched_records:
                meta_type = _RECORD_TYPE_TO_META_TYPE.get(rec.record_type)
                if not meta_type or "supersedes" not in _am.REGISTRY.get(meta_type, {}):
                    return _emit_exit2(
                        f"aw set: --supersedes is not supported for '{rec.record_type}' "
                        f"artifact {rec.id6 or rec.path.name}."
                    )
                if sup_val != "-":
                    rec_id_norm = (
                        _core.normalize_artifact_id_lookup(rec.id6) if rec.id6 else None
                    ) or rec.id6
                    if rec_id_norm and sup_val == rec_id_norm:
                        return _emit_exit2(
                            f"aw set: artifact '{rec_id_norm}' cannot supersede itself."
                        )
                    if rec.record_type == "plans":
                        if known_plans_cache is None:
                            known_plans_cache = _ce_sup.known_plan_ids(repo_root)
                        if known_plans_cache and sup_val not in known_plans_cache:
                            return _emit_exit2(
                                f"aw set: unresolvable plan id '{sup_val}' "
                                "(does not resolve to an existing plan)"
                            )
                    elif rec.record_type == "specs":
                        if known_specs_cache is None:
                            known_specs_cache = _ce_sup.known_spec_ids(repo_root)
                        if known_specs_cache and sup_val not in known_specs_cache:
                            return _emit_exit2(
                                f"aw set: unresolvable spec id '{sup_val}' "
                                "(does not resolve to an existing spec)"
                            )

        # IPD 54may-zog54 E-02: pre-flight release-gate inheritance conflict check across all
        # resolved targets before any spec preview or write loop so conflicting gates across
        # multi-ID `--from-backlog` items exit 2 atomically with zero partial mutations.
        if (
            fb_val is not None
            and fb_val != "-"
            and getattr(args, "blocks_release", None) is None
        ):
            for rec in matched_records:
                cur_rec_st = _record_state(rec, repo_root)
                if cur_rec_st.get("blocks_release") is None:
                    try:
                        inherited_backlog_release_gate(
                            None,
                            repo_root,
                            fb_val,
                            None,
                            verb_label=prefix,
                            quiet=True,
                        )
                    except ValueError as exc:
                        return _emit_exit2(f"{prefix}: {exc}")
                    break

        if getattr(args, "history_date", None) and any(
            r.record_type == "specs" for r in matched_records
        ):
            try:
                _spec_date_refusal(repo_root)
            except ValueError as exc:
                label = getattr(args, "_verb_label", None) or "aw set"
                if ctx.is_agent or ctx.is_json:
                    res = CommandResult(
                        command="set",
                        status="cannot-run",
                        exit_code=1,
                        summary=f"{label}: {exc}",
                        applied=False,
                        complete=False,
                    )
                    return get_renderer(ctx).emit(res, ctx)
                term.status("fail", f"{label}: {exc}")
                return 1
        refusals: list[_Refusal] = []
        refused_paths: set[Path] = set()

        # (a) validate_transition_allowed gate
        for rec in matched_records:
            if rec.path in refused_paths:
                continue
            ok, err_msg = validate_transition_allowed(
                rec, target_status, args, repo_root
            )
            if not ok:
                reason = err_msg or "transition not allowed"
                refusal_code = (
                    2
                    if rec.record_type == "backlog"
                    and normalize_target_status(target_status, "backlog") == "blocked"
                    and "gate" in reason.lower()
                    else 1
                )
                refusals.append(
                    _Refusal(
                        record=rec,
                        rule="status.invalid_transition",
                        exit_code=refusal_code,
                        reason=reason,
                        remedy=None,
                    )
                )
                refused_paths.add(rec.path)

        # (b) gatebypass 17qar-gop87 E-01/E-02/E-03: release-gate close-legitimacy check for backlog records.
        # Calls the single shared predicate `check_engine.evaluate_blocking_close` on the positional
        # dispatch path so both spellings of `aw backlog set` enforce the close-legitimacy rule.
        # Placed in the pre-flight loop region:
        #   (a) BEFORE `is_dry_run`, so a dry run on an illegitimate close refuses rather than previewing;
        #   (b) BEFORE `apply_status_change`, so a refusal writes nothing and moves nothing;
        #   (c) preserving the all-or-nothing batch contract (default behavior; partial batch
        #       application is available via --skip-refused or interactive confirmation per IPD 19taq-qev72).
        # The predicate is evaluated against `repo_root`: the positional path has no `--gate-dir` concept
        # (honored only by `backlog.run_set` for runner split-tree lane closes).
        from agent_workflows import artifact_meta as _am
        from agent_workflows import check_engine as _ce

        def _render_gate_fields(state: Any, fields: dict[str, Any]) -> Any:
            """The record state with gate-relevant ``fields`` applied, without writing (pure)."""
            merged = dict(getattr(state, "fields", None) or {})
            for k, v in fields.items():
                if v is None or (isinstance(v, str) and v.strip() in ("", "-")):
                    merged.pop(k, None)
                else:
                    merged[k] = v
            return dataclasses.replace(state, fields=merged)

        backlog_close_verdicts: dict[Path, _ce.CloseVerdict] = {}
        for rec in matched_records:
            if rec.path in refused_paths:
                continue
            if rec.record_type != "backlog":
                continue

            norm_target = normalize_target_status(target_status, rec.record_type)

            # Compute gate-relevant post-mutation item text for the predicate (E-02).
            # Ensures same-call de-gating (`--blocks-release -`) and same-call gate defaulting
            # are judged against the state the item will actually carry.
            item_text = _state_for_record(rec, repo_root)
            if getattr(args, "priority", None) is not None:
                item_text = _render_gate_fields(
                    item_text, {"priority": getattr(args, "priority", None)}
                )
            if getattr(args, "work_kind", None) is not None:
                item_text = _render_gate_fields(
                    item_text, {"work_kind": getattr(args, "work_kind", None)}
                )

            _cached = _record_state(rec, repo_root)
            br_arg = getattr(args, "blocks_release", None)
            if br_arg is not None:
                item_text = _render_gate_fields(item_text, {"blocks_release": br_arg})
            else:
                _current_text = item_text
                _effective_kind = getattr(args, "work_kind", None) or _cached.get(
                    "work_kind"
                )
                _existing_br = _cached.get("blocks_release")
                _ek = (
                    getattr(args, "release_exempt_kind", None)
                    if getattr(args, "release_exempt_kind", None) is not None
                    else _cached.get("release_exempt_kind")
                )
                _er = (
                    getattr(args, "release_exempt_ref", None)
                    if getattr(args, "release_exempt_ref", None) is not None
                    else _cached.get("release_exempt_ref")
                )
                _is_exempt = bool(_ek and _er and _ek != "-" and _er != "-")
                _gate_default, _ = _backlog_mod.decide_gate_default(
                    repo_root,
                    kind=_effective_kind,
                    status=norm_target,
                    explicit_blocks_release=None,
                    existing_blocks_release=_existing_br,
                    is_exempt=_is_exempt,
                )
                if _gate_default is not None:
                    item_text = _render_gate_fields(
                        _current_text, {"blocks_release": _gate_default}
                    )

            ev_arg = getattr(args, "evidence", None)
            prior_prio = _cached.get("priority")

            verdict = _ce.evaluate_blocking_close(
                gate_root,
                rec.path,
                norm_target,
                evidence=ev_arg,
                item_state=item_text,
                prior_priority=prior_prio,
                lane_carrier_ref=lane_carrier_ref,
                lane_carrier_path=lane_carrier_path,
                policy_override=_policy_override_from_args(args),
                actor=getattr(args, "actor", None),
            )

            prefix = (
                "aw backlog set"
                if (scoped_type_canonical == "backlog" or scoped_type == "backlog")
                else "aw set"
            )
            if not verdict.legitimate and verdict.severity == "error":
                rule_id = verdict.rule or "check.blocking-item-closed-without-gate"
                refusals.append(
                    _Refusal(
                        record=rec,
                        rule=rule_id,
                        exit_code=1,
                        reason=verdict.reason,
                        remedy=list(verdict.fixes),
                    )
                )
                refused_paths.add(rec.path)
                continue

            if verdict.severity == "warn":
                sys.stderr.write(f"{prefix}: warning: {verdict.reason}.\n")

            backlog_close_verdicts[rec.path] = verdict

        # (c) gradcover 61faj-cof29 E-02 / E-03: refuse aw backlog set graduated and aw specs set implementing
        # when handoff is not ready. Evaluated in the pre-flight loop before any file write or move.
        for rec in matched_records:
            if rec.path in refused_paths:
                continue
            norm_target = normalize_target_status(target_status, rec.record_type)
            if (
                rec.record_type == "backlog"
                and norm_target == "graduated"
                and rec.status != "graduated"
            ):
                handoff_res = _ce.evaluate_handoff_ready(repo_root, "backlog", rec.id6)
                if not handoff_res.ready:
                    remedies = [
                        f"[{f.code}]{' [' + f.plan_id6 + ']' if f.plan_id6 else ''} {f.detail}"
                        + (f" (Remedy: {f.remedy})" if f.remedy else "")
                        for f in handoff_res.findings
                    ]
                    refusals.append(
                        _Refusal(
                            record=rec,
                            rule="check.graduation-incomplete",
                            exit_code=1,
                            reason=f"handoff for backlog {rec.id6} is not ready",
                            remedy=remedies,
                            readiness=handoff_res,
                        )
                    )
                    refused_paths.add(rec.path)
                    continue

            if (
                rec.record_type == "specs"
                and norm_target == "implementing"
                and rec.status == "approved"
            ):
                handoff_res = _ce.evaluate_handoff_ready(repo_root, "spec", rec.id6)
                if not handoff_res.ready:
                    remedies = [
                        f"[{f.code}]{' [' + f.plan_id6 + ']' if f.plan_id6 else ''} {f.detail}"
                        + (f" (Remedy: {f.remedy})" if f.remedy else "")
                        for f in handoff_res.findings
                    ]
                    refusals.append(
                        _Refusal(
                            record=rec,
                            rule="check.graduation-incomplete",
                            exit_code=1,
                            reason=f"handoff for spec {rec.id6} is not ready",
                            remedy=remedies,
                            readiness=handoff_res,
                        )
                    )
                    refused_paths.add(rec.path)
                    continue

        # ipdgates Order 63mic-roq75: a request to move a PLAN to `executed` (or its `done` alias) MUST NOT
        # use the raw ungated move - it transparently DELEGATES into the gated `aw ipd finalize`
        # transaction (begin receipt + scope reconciliation + three gates + attributed history +
        # rollback). Keyed on record_type == "plans" AND normalized target `executed` (NOT the status
        # token alone, because PROMPTS share the `executed`/`done` tokens). All other transitions -
        # nonterminal plan (draft/to-review/reviewed/approved), plan RETIREMENT (superseded/not-executed),
        # and every non-plan artifact terminal transition - are UNCHANGED below.
        _plan_executed = [
            rec
            for rec in matched_records
            if rec.record_type == "plans"
            and normalize_target_status(target_status, rec.record_type) == "executed"
        ]
        if _plan_executed:
            _preflight_scan.close()
            _meta_scan.close()
            return _delegate_plan_executed_to_finalize(
                _plan_executed,
                matched_records,
                repo_root,
                args,
                term,
                scoped_type=scoped_type,
            )

        # (d) setterguard `59maw-rop82` E-02: REFUSE WALKING A PLAN BACKWARDS OUT OF A TERMINAL DISPOSITION.
        _norm_for_plans = normalize_target_status(target_status, "plans")
        _terminal = {s.strip().lower() for s in _plans_mod.TERMINAL}
        if _norm_for_plans not in _terminal and not getattr(
            args, "allow_terminal_reopen", False
        ):
            for rec in matched_records:
                if rec.path in refused_paths:
                    continue
                if rec.record_type == "plans":
                    cur_norm = (
                        normalize_target_status((rec.status or ""), "plans")
                        .strip()
                        .lower()
                    )
                    if cur_norm in _terminal:
                        refusals.append(
                            _Refusal(
                                record=rec,
                                rule="status.terminal_reopen_refused",
                                exit_code=2,
                                reason=(
                                    f"current status '{rec.status or '-'}' is terminal; target "
                                    f"'{_norm_for_plans}' is not"
                                ),
                                remedy="aw ipd scaffold --title <corrective plan title> (or retry with --allow-terminal-reopen --yes)",
                            )
                        )
                        refused_paths.add(rec.path)

        # (e) E-05: Require an explicit --message for every backward plan transition.
        from agent_workflows.ipd_lifecycle import _LEGAL_BACKWARD_EDGES, _status_rank

        _explicit_message = (getattr(args, "message", None) or "").strip()
        if not _explicit_message:
            for rec in matched_records:
                if rec.path in refused_paths:
                    continue
                if rec.record_type == "plans":
                    _cur = (
                        normalize_target_status(rec.status or "draft", "plans")
                        .strip()
                        .lower()
                    )
                    _tgt = (
                        normalize_target_status(target_status, "plans").strip().lower()
                    )
                    if (_cur, _tgt) in _LEGAL_BACKWARD_EDGES:
                        refusals.append(
                            _Refusal(
                                record=rec,
                                rule="status.backward_plan_message_required",
                                exit_code=2,
                                reason=f"demoting plan from '{_cur}' to '{_tgt}' requires an explicit --message",
                                remedy="Specify --message with the demotion reason",
                            )
                        )
                        refused_paths.add(rec.path)

        # (e2) reviewgateux 45tiw-wus51 E-01: Refuse approving unreviewed plans (draft/to-review or missing
        # '- Readiness:') unless --allow-unreviewed (alias --ignore-review-error) is explicitly passed.
        # Runs after step (a) so negative review verdicts and unresolved blocking open questions remain
        # un-overridable by --allow-unreviewed, and before step (f) so an unreviewed Set fails in one
        # grouped refusal instead of a secondary orchestrator readiness error. Same-status metadata
        # edits (cur_status == norm_plans_target) are skipped so dependency/priority updates keep working.
        norm_plans_target = (
            normalize_target_status(target_status, "plans").strip().lower()
        )
        if norm_plans_target in _ipd_schema.READY_TO_EXECUTE and not getattr(
            args, "allow_unreviewed", False
        ):
            for rec in matched_records:
                if rec.path in refused_paths:
                    continue
                if rec.record_type != "plans":
                    continue
                _cur_status = (
                    normalize_target_status(rec.status or "draft", "plans")
                    .strip()
                    .lower()
                )
                if _cur_status == norm_plans_target:
                    continue
                _missing_rev, _missing_reason = _plan_missing_review_attestation(
                    rec, repo_root
                )
                if _missing_rev:
                    refusals.append(
                        _Refusal(
                            record=rec,
                            rule="status.unreviewed_approval_refused",
                            exit_code=2,
                            reason=_missing_reason,
                            remedy="Run /aw-plan-review (aw agy review / aw oc review / aw codex review) first, or pass --allow-unreviewed",
                        )
                    )
                    refused_paths.add(rec.path)

        # (f) E-01 / E-02 / E-03: Orchestrator review readiness gate.
        from agent_workflows import orchestrator_readiness as _orch_readiness
        from agent_workflows import ipd_lint as _ipd_lint

        _ready_forward_targets = frozenset(
            {"to-review", "reviewed", "approved", "auto-approved"}
        )
        if norm_plans_target in _ready_forward_targets:
            # Pre-compute review staleness ONCE for all candidate plans in this batch so both
            # orchestrator readiness (`ipd_lint.lint_file`) and per-record approval warnings hit
            # the batch result instead of running N per-plan git/SQLite lookups.
            _staleness_candidates = [
                r
                for r in matched_records
                if r.record_type == "plans" and r.path not in refused_paths
            ]
            if _staleness_candidates and (
                norm_plans_target == "approved"
                or any(
                    (st := _state_for_record(r, repo_root)) is not None
                    and str((st.fields or {}).get("plan_role") or "").strip().lower()
                    == "orchestrator"
                    for r in _staleness_candidates
                )
            ):
                precomputed_staleness = _precompute_plan_staleness(
                    _staleness_candidates, repo_root
                )
            for orch_rec in matched_records:
                if orch_rec.path in refused_paths:
                    continue
                if orch_rec.record_type != "plans":
                    continue
                orch_doc = _ipd_lint.parse(
                    orch_rec.raw_text, state=_state_for_record(orch_rec, repo_root)
                )
                orch_kind = (orch_doc.meta_fields.get("Kind") or "").strip().lower()
                if orch_kind != "orchestrator":
                    continue
                orch_cur = (
                    normalize_target_status(orch_rec.status or "draft", "plans")
                    .strip()
                    .lower()
                )
                if _status_rank(norm_plans_target) <= _status_rank(orch_cur):
                    continue

                raw_set = (orch_doc.meta_fields.get("Set") or "").strip()
                orch_setid = (
                    raw_set.split("(")[0].strip().split()[0].strip() if raw_set else ""
                )

                status_overrides: dict[str, str] = {}
                for other_rec in matched_records:
                    if other_rec.path in refused_paths:
                        continue
                    if other_rec.record_type == "plans":
                        other_doc = _ipd_lint.parse(
                            other_rec.raw_text,
                            state=_state_for_record(other_rec, repo_root),
                        )
                        other_set_raw = (other_doc.meta_fields.get("Set") or "").strip()
                        other_setid = (
                            other_set_raw.split("(")[0].strip().split()[0].strip()
                            if other_set_raw
                            else ""
                        )
                        if other_setid == orch_setid:
                            other_id6 = (other_doc.meta_fields.get("Id") or "").strip()
                            if other_id6:
                                status_overrides[other_id6] = norm_plans_target

                r_res = _orch_readiness.review_readiness(
                    repo_root,
                    orch_rec.path,
                    ask=False,
                    status_overrides=status_overrides,
                )
                if not r_res.ready:
                    remedy_texts = [f.remedy for f in r_res.findings if f.remedy]
                    refusals.append(
                        _Refusal(
                            record=orch_rec,
                            rule="status.orchestrator_not_ready",
                            exit_code=1,
                            reason=f"orchestrator {r_res.id6} is not ready for review ({len(r_res.findings)} finding(s))",
                            remedy=remedy_texts,
                            readiness=r_res,
                        )
                    )
                    refused_paths.add(orch_rec.path)

        # (g) E-01: validate_spec conformance refusal for specs records (type-scoped).
        # Validate the complete rendered result in memory before touching any file.
        for rec in matched_records:
            if rec.path in refused_paths:
                continue
            if rec.record_type != "specs":
                continue
            from agent_workflows import specs as _specs_mod

            prep = _prepare_status_change(
                rec, target_status, repo_root, args, quiet=True
            )
            residual = (
                _specs_mod.validate_spec(
                    prep.dest_path,
                    prep.updated_text,
                    state=prep.preview_state,
                    has_history=True,
                )
                if _is_log_format_record(rec, repo_root)
                and prep.preview_state is not None
                else _specs_mod.validate_spec(prep.dest_path, prep.updated_text)
            )
            if residual:
                findings = [f"{d.rule}: {d.detail}" for d in residual]
                refusals.append(
                    _Refusal(
                        record=rec,
                        rule="spec.conformance",
                        exit_code=1,
                        reason="the resulting spec would not conform; refused (file unchanged)",
                        remedy=findings,
                    )
                )
                refused_paths.add(rec.path)

        is_dry_run = getattr(args, "dry_run", False)
        yes = getattr(args, "yes", False) or getattr(args, "assume_yes", False)
        skipped_refusals: list[_Refusal] = []

        if refusals:
            passing_records = [
                r for r in matched_records if r.path not in refused_paths
            ]
            has_passing = len(passing_records) > 0
            skip_refused = getattr(args, "skip_refused", False)
            is_interactive_mode = (
                not (ctx.is_agent or ctx.is_json)
                and not is_dry_run
                and _is_interactive(term)
            )

            branch = "REFUSE"
            if skip_refused and has_passing:
                branch = "SKIP"
            elif not skip_refused and has_passing and is_interactive_mode:
                term.line(
                    f"Some records in this batch cannot be updated ({len(refusals)} refused):"
                )
                for r in refusals:
                    ident = r.record.id6 or r.record.path.name
                    term.line(f"  - {ident} ({r.rule}): {r.reason}")
                    if r.remedy:
                        if isinstance(r.remedy, list):
                            for fix in r.remedy:
                                term.line(f"    Remedy: {fix}")
                        else:
                            term.line(f"    Remedy: {r.remedy}")
                suffix = _get_yes_no_suffix(term)
                prompt_msg = f"Apply the remaining {len(passing_records)} and skip these {len(refusals)}? {suffix} "
                try:
                    sys.stdout.flush()
                    sys.stderr.flush()
                    ans = input(prompt_msg).strip().lower()
                except (EOFError, KeyboardInterrupt):
                    ans = "n"
                if ans in ("y", "yes"):
                    branch = "SKIP"
                else:
                    branch = "REFUSE"

            if branch == "SKIP":
                skipped_refusals = list(refusals)
                matched_records = passing_records
            else:
                return _render_refuse_batch(
                    refusals,
                    passing_records,
                    matched_records,
                    repo_root,
                    args,
                    raw_args,
                    term,
                    ctx,
                    scoped_type,
                    scoped_type_canonical,
                    target_status,
                )

        # E-02: Sort writes so children are applied first, orchestrators last.
        # Record candidate orchestrator paths once so post-apply checks skip leaf plans.
        def _plan_is_orchestrator(r: ArtifactRecord) -> int:
            if r.record_type != "plans":
                return 0
            from agent_workflows import ipd_lint as _ipd_lint_sort

            doc = _ipd_lint_sort.parse(
                r.raw_text, state=_state_for_record(r, repo_root)
            )
            kind = (doc.meta_fields.get("Kind") or "").strip().lower()
            order_raw = (doc.meta_fields.get("Order") or "").strip()
            is_order_zero = bool(order_raw) and order_raw.lstrip("0") == ""
            if kind == "orchestrator" or is_order_zero or "-00-" in r.path.name:
                _orchestrator_paths.add(r.path)
            return 1 if kind == "orchestrator" else 0

        matched_records.sort(key=_plan_is_orchestrator)

        is_dry_run = getattr(args, "dry_run", False)
        yes = getattr(args, "yes", False) or getattr(args, "assume_yes", False)

        # rereviewux 34pis-dup46 E-06: Bulk-approval staleness guard. Runs after pre-flight refusals
        # (so matched_records holds only records that would actually be approved) and before the
        # --yes confirmation gate and dry-run preview (skipped under --dry-run). Single-plan
        # approval is never guarded because the human named that plan explicitly; --yes does NOT
        # satisfy this guard because agent/json callers already require --yes for every mutation.
        if (
            not is_dry_run
            and norm_plans_target == "approved"
            and bool(getattr(args, "by_human", False))
            and len(matched_records) > 1
            and not bool(getattr(args, "accept_stale", False))
        ):
            plan_recs = [r for r in matched_records if r.record_type == "plans"]
            if plan_recs:
                from agent_workflows import review_basis as _rb

                if precomputed_staleness is not None:
                    self_stale_by_path: dict[Path, Any] = {}
                    for pr in plan_recs:
                        try:
                            pr_res = pr.path.resolve()
                        except OSError:
                            pr_res = pr.path
                        st_val = precomputed_staleness.get(pr_res)
                        if st_val is not None:
                            self_stale_by_path[pr.path] = st_val
                else:
                    batch_stale = _precompute_plan_staleness(plan_recs, repo_root)
                    self_stale_by_path = {}
                    for pr in plan_recs:
                        try:
                            pr_res = pr.path.resolve()
                        except OSError:
                            pr_res = pr.path
                        st_val = batch_stale.get(pr_res)
                        if st_val is not None:
                            self_stale_by_path[pr.path] = st_val

                basis_by_id: dict[str, list[Any]] = {}
                try:
                    for sb in _rb.stale_bases(repo_root, prune=False):
                        basis_by_id.setdefault(sb.consumer, []).append(sb)
                except Exception:
                    basis_by_id = {}

                stale_entries: list[tuple[ArtifactRecord, Any, list[Any]]] = []
                for pr in plan_recs:
                    s_self = self_stale_by_path.get(pr.path)
                    s_basis = basis_by_id.get(pr.id6 or "", [])
                    if s_self is not None or s_basis:
                        stale_entries.append((pr, s_self, s_basis))

                if stale_entries:

                    def _stale_detail(s_self: Any, s_basis: list[Any]) -> str:
                        parts: list[str] = []
                        if s_self is not None:
                            rtxt = ", ".join(s_self.reasons)
                            oqtxt = (
                                f" ({', '.join(s_self.question_ids)})"
                                if s_self.question_ids
                                else ""
                            )
                            parts.append(
                                f"self-edited: {rtxt}{oqtxt} since {s_self.reviewed_commit[:8]}"
                            )
                        for sb in s_basis:
                            parts.append(f"dep-changed: {sb.reason}")
                        return "; ".join(parts)

                    confirmed_bulk_stale = False
                    if not (ctx.is_agent or ctx.is_json) and _is_interactive(term):
                        term.line(
                            f"This batch contains {len(stale_entries)} plan(s) whose review may be stale:"
                        )
                        for pr, s_self, s_basis in stale_entries:
                            ident = pr.id6 or pr.path.name
                            term.line(f"  - {ident}: {_stale_detail(s_self, s_basis)}")
                        prompt_msg = (
                            f"Approve and clear staleness for these "
                            f"{len(stale_entries)} plans? [y/N] "
                        )
                        try:
                            sys.stdout.flush()
                            sys.stderr.flush()
                            ans = input(prompt_msg).strip().lower()
                        except (EOFError, KeyboardInterrupt):
                            ans = "n"
                        if ans in ("y", "yes"):
                            confirmed_bulk_stale = True

                    if not confirmed_bulk_stale:
                        extra_retry = (
                            ["--accept-stale", "--yes"]
                            if (ctx.is_agent or ctx.is_json)
                            else ["--accept-stale"]
                        )
                        retry_cmd = _retry_command(
                            args,
                            raw_args,
                            scoped_type=scoped_type,
                            extra=extra_retry,
                        )
                        stale_ids = [
                            pr.id6 or pr.path.name for pr, _, _ in stale_entries
                        ]
                        summary_msg = (
                            f"refusing bulk approval: {len(stale_entries)} plan(s) in this batch "
                            f"have stale reviews ({', '.join(stale_ids)}); pass --accept-stale to confirm"
                        )
                        if ctx.is_agent or ctx.is_json:
                            res = CommandResult(
                                command="set",
                                status="findings",
                                exit_code=1,
                                summary=summary_msg,
                                diagnostics=[
                                    Diagnostic(
                                        location=_agent_schema.normalize_repo_path(
                                            str(pr.path), repo_root
                                        ),
                                        rule="status.bulk_stale_approval_unconfirmed",
                                        detail=_stale_detail(s_self, s_basis),
                                        severity="error",
                                    )
                                    for pr, s_self, s_basis in stale_entries
                                ],
                                next_actions=[
                                    NextAction(
                                        command=retry_cmd,
                                        description="Approve and clear staleness for all plans in this batch",
                                    )
                                ],
                                data={
                                    "rule": "status.bulk_stale_approval_unconfirmed",
                                    "stale_plans": [
                                        {
                                            "id6": pr.id6,
                                            "path": _agent_schema.normalize_repo_path(
                                                str(pr.path), repo_root
                                            ),
                                            "detail": _stale_detail(s_self, s_basis),
                                        }
                                        for pr, s_self, s_basis in stale_entries
                                    ],
                                },
                                verified=False,
                                complete=False,
                                repo_root=repo_root,
                            )
                            return get_renderer(ctx).emit(res, ctx)

                        sys.stderr.write(
                            f"aw set: {summary_msg} (status.bulk_stale_approval_unconfirmed)\n"
                        )
                        for pr, s_self, s_basis in stale_entries:
                            ident = pr.id6 or pr.path.name
                            sys.stderr.write(
                                f"  - {ident}: {_stale_detail(s_self, s_basis)}\n"
                            )
                        sys.stderr.write(f"  Retry with: {retry_cmd}\n")
                        return 1

        # setterguard `59maw-rop82` E-01: THE CONFIRMATION REFUSAL APPLIES TO EVERY CALLER, not only one
        # renderer's. This predicate used to read `(ctx.is_agent or ctx.is_json) and not is_dry_run and
        # not yes`, so the speed bump before a destructive bulk write existed ONLY for a caller that
        # passed `--agent` or `--json`.
        #
        # WHAT THAT CONDITION ACTUALLY TESTED, stated precisely because the obvious reading is wrong: it
        # tested THE `--agent`/`--json` FLAGS AND NOTHING ELSE. `select_output` consults no `isatty` for
        # mode selection at all (`result_types.select_output`, whose docstring now says so explicitly
        # after ttyflags `61qak-miw18` retracted the never-implemented non-TTY rule), so the unguarded set was
        # "every caller that passed NEITHER flag", TTY or pipe, human or script -- NOT "the human path".
        # Do not re-describe this as protecting a machine rather than a human; that framing is the
        # misreading this plan's review corrected (F-7), and it would have mislabelled the fix.
        #
        # WHY THE OLD SPLIT WAS BACKWARDS: the flags mark the AUDIENCE, not the RISK. A `--agent` caller
        # is the one best able to parse a structured refusal and retry with `--yes`, while a flagless
        # caller got an immediate multi-file write with no preview and no undo. MEASURED 2026-09-10 on
        # the real repository: a bare `aw ipd set approved <setid>` moved SEVEN plans out of
        # `.aw/records/plans/executed/` into `pending/` and rewrote each status, printing six
        # `executed -> approved` lines at exit 0.
        #
        # For agent or json callers, require confirmation (--yes) to execute mutation.
        # Interactive human callers execute the status change directly and are prompted by
        # _offer_self_commit unless --yes / -y / --commit is provided for automatic commit.
        if (ctx.is_agent or ctx.is_json) and not is_dry_run and not yes:
            changes = [
                Change(
                    path=str(r.path),
                    kind="update",
                    applied=False,
                    detail=f"status: {r.status or '-'} -> {normalize_target_status(target_status, r.record_type)}",
                )
                for r in matched_records
            ]
            cmd_str = _retry_command(
                args, raw_args, scoped_type=scoped_type, extra=["--yes"]
            )
            diagnostics = [
                Diagnostic(
                    location=_agent_schema.normalize_repo_path(
                        str(r.record.path), repo_root
                    ),
                    rule=r.rule,
                    detail=r.reason,
                    severity="error",
                )
                for r in skipped_refusals
            ]
            res = CommandResult(
                command="set",
                status="cannot-run",
                exit_code=2,
                summary="confirmation required (--yes needed to execute mutation)",
                changes=changes,
                diagnostics=diagnostics,
                next_actions=[
                    NextAction(command=cmd_str, description="Apply status changes")
                ],
                verified=False,
                complete=False,
            )
            return get_renderer(ctx).emit(res, ctx)

        if is_dry_run:

            def _dry_run_disposition(r: ArtifactRecord) -> tuple[str, bool]:
                nstat = normalize_target_status(target_status, r.record_type)
                curr = (r.status or "").strip().lower()
                return nstat, curr != nstat.strip().lower()

            dry_results = [(r, *_dry_run_disposition(r)) for r in matched_records]

            if skipped_refusals:
                if ctx.is_agent or ctx.is_json:
                    cmd_str = "ipd set" if scoped_type_canonical == "plans" else "set"
                    rec_payload = {
                        "schema": "aw.agent/v1",
                        "kind": "result",
                        "cmd": cmd_str,
                        "exit": 1,
                        "outcome": "findings",
                        "verified": True,
                        "complete": True,
                        "applied": False,
                        "summary": f"would update status on {len([r for r, _, changed in dry_results if changed])} artifact(s), skipped {len(skipped_refusals)} refused",
                        "changes": [
                            {
                                "path": _agent_schema.normalize_repo_path(
                                    str(r.path), repo_root
                                ),
                                "kind": "update" if changed else "noop",
                            }
                            for r, _, changed in dry_results
                        ],
                        "diagnostics": [
                            {
                                "location": _agent_schema.normalize_repo_path(
                                    str(r.record.path), repo_root
                                ),
                                "rule": r.rule,
                                "detail": r.reason,
                                "severity": "error",
                            }
                            for r in skipped_refusals
                        ],
                        "data": {
                            "items": [
                                {
                                    "path": _agent_schema.normalize_repo_path(
                                        str(r.path), repo_root
                                    ),
                                    "type": r.record_type,
                                    "old_status": r.status,
                                    "new_status": nstat,
                                    "changed": changed,
                                    "dry_run": True,
                                }
                                for r, nstat, changed in dry_results
                            ],
                            "skipped": [
                                {
                                    "path": _agent_schema.normalize_repo_path(
                                        str(r.record.path), repo_root
                                    ),
                                    "id6": r.record.id6 or r.record.path.stem,
                                    "rule": r.rule,
                                    "reason": r.reason,
                                }
                                for r in skipped_refusals
                            ],
                        },
                    }
                    if ctx.is_json:
                        print(json.dumps(rec_payload, indent=2))
                    else:
                        print(_agent_schema.render_jsonl_record(rec_payload), end="")
                    return 1

                for r, nstat, changed in dry_results:
                    term.line(
                        _format_status_transition_line(
                            r, r.path, nstat, term, args, dry_run=True, changed=changed
                        )
                    )
                term.line(
                    f"Applied {len(dry_results)}, skipped {len(skipped_refusals)} (refused):"
                )
                for r in skipped_refusals:
                    ident = r.record.id6 or r.record.path.name
                    term.line(f"  - {ident} ({r.rule}): {r.reason}")
                    if r.remedy:
                        if isinstance(r.remedy, list):
                            for fix in r.remedy:
                                term.line(f"    Remedy: {fix}")
                        else:
                            term.line(f"    Remedy: {r.remedy}")
                return 1

            if ctx.is_agent or ctx.is_json:
                changes = [
                    Change(
                        path=str(r.path),
                        kind="update" if changed else "noop",
                        applied=False,
                        detail=(
                            f"status: {r.status or '-'} -> {nstat}"
                            if changed
                            else f"status: {nstat} (unchanged)"
                        ),
                    )
                    for r, nstat, changed in dry_results
                ]
                res = CommandResult(
                    command="set",
                    status="clean",
                    exit_code=0,
                    summary=f"would update status on {len([r for r, _, changed in dry_results if changed])} artifact(s)",
                    changes=changes,
                    data={
                        "items": [
                            {
                                "path": str(r.path),
                                "type": r.record_type,
                                "old_status": r.status,
                                "new_status": nstat,
                                "changed": changed,
                                "dry_run": True,
                            }
                            for r, nstat, changed in dry_results
                        ]
                    },
                    verified=True,
                    complete=True,
                )
                return get_renderer(ctx).emit(res, ctx)

            for r, nstat, changed in dry_results:
                term.line(
                    _format_status_transition_line(
                        r, r.path, nstat, term, args, dry_run=True, changed=changed
                    )
                )
            return 0

        _preflight_completed = True
    finally:
        _preflight_scan.close()
        if not _preflight_completed:
            _meta_scan.close()

    results: list[tuple[Path, str, ArtifactRecord, bool]] = []
    touched_paths: list[str] = []
    demotion_warnings: list[tuple[Path, str]] = []
    unreviewed_overrides: list[tuple[Path, str]] = []
    orchestrator_updates: list[tuple[Path, str, str, str]] = []
    orchestrator_hints: list[str] = []
    orchestrator_next_actions: list[NextAction] = []
    command_modified_orch_paths: set[Path] = set()
    rendered_transition_lines: list[str] = []
    _has_retired_plans = False

    try:
        with _am.batch_writes():
            for rec in matched_records:
                old_text = rec.raw_text
                log_p = _log_path_for_record(rec, repo_root)
                old_log = (
                    log_p.read_bytes()
                    if (log_p is not None and log_p.is_file())
                    else None
                )
                res = apply_status_change(
                    rec,
                    target_status,
                    repo_root,
                    args,
                    close_verdict=backlog_close_verdicts.get(rec.path),
                    gate_root=gate_root,
                    lane_carrier_ref=lane_carrier_ref,
                    lane_carrier_path=lane_carrier_path,
                    precomputed_staleness=precomputed_staleness,
                )
                if rec.record_type == "releases":
                    # Subsequent release records in the same batch may query planned releases.
                    _am.flush_batch_writes()
                dest_path, norm_stat = res
                if getattr(res, "warning", None):
                    demotion_warnings.append((dest_path, res.warning))
                if getattr(res, "unreviewed_overridden", False):
                    unreviewed_overrides.append((dest_path, rec.id6 or dest_path.name))
                new_text = (
                    dest_path.read_text(encoding="utf-8") if dest_path.exists() else ""
                )
                text_or_path_changed = (old_text != new_text) or (
                    dest_path.resolve() != rec.path.resolve()
                )
                log_changed = (
                    log_p is not None
                    and log_p.is_file()
                    and log_p.read_bytes() != old_log
                )
                changed = text_or_path_changed or log_changed
                results.append((dest_path, norm_stat, rec, changed))
                if text_or_path_changed:
                    try:
                        dest_rel = (
                            dest_path.resolve()
                            .relative_to(repo_root.resolve())
                            .as_posix()
                        )
                    except ValueError:
                        dest_rel = dest_path.as_posix()
                    try:
                        src_rel = (
                            rec.path.resolve()
                            .relative_to(repo_root.resolve())
                            .as_posix()
                        )
                    except ValueError:
                        src_rel = rec.path.as_posix()
                    if src_rel != dest_rel and src_rel not in touched_paths:
                        touched_paths.append(src_rel)
                    if dest_rel not in touched_paths:
                        touched_paths.append(dest_rel)
                if log_changed:
                    # A log-format record's change lives in its event log; commit it with the file.
                    try:
                        log_rel = (
                            log_p.resolve().relative_to(repo_root.resolve()).as_posix()
                        )
                    except ValueError:
                        log_rel = log_p.as_posix()
                    if log_rel not in touched_paths:
                        touched_paths.append(log_rel)
                if hasattr(res, "rewritten_paths") and res.rewritten_paths:
                    _am.drop_scan_freshness()
                    for rp in res.rewritten_paths:
                        if rp not in touched_paths:
                            touched_paths.append(rp)

        # E-03: When a child plan is retired (superseded or not-executed),
        # update its Set's orchestrator workflow history if applicable.
        from agent_workflows import orchestrator_readiness as _orch_readiness
        from agent_workflows import run_selection_policy as _rsp
        from agent_workflows import runner_shared as _rs

        # Advisory warning when an orchestrator is approved while children in its Set remain unapproved.
        _approved_ids_in_batch = {
            rec.id6
            for _dest, _ns, rec, _ch in results
            if rec.record_type == "plans" and _ns == "approved" and rec.id6
        }
        _child_ok_statuses = frozenset(
            {"approved", "executed", "superseded", "not-executed", "archived", "done"}
        )
        _has_approved_orchestrators = any(
            rec.record_type == "plans"
            and norm_stat == "approved"
            and rec.set_id
            and rec.path in _orchestrator_paths
            for _dest, norm_stat, rec, _changed in results
        )
        _has_retired_plans = any(
            rec.record_type == "plans"
            and norm_stat in ("superseded", "not-executed")
            and changed
            for _dest, norm_stat, rec, changed in results
        )
        if _has_approved_orchestrators or _has_retired_plans:
            with _sel.scan_once():
                _membership_cache: dict[str, Any] = {}
                for dest_path, norm_stat, rec, _changed in results:
                    if (
                        rec.record_type != "plans"
                        or norm_stat != "approved"
                        or not rec.set_id
                        or rec.path not in _orchestrator_paths
                    ):
                        continue
                    try:
                        if rec.set_id not in _membership_cache:
                            _membership_cache[rec.set_id] = _rs.read_set_membership(
                                repo_root, rec.set_id
                            )
                        membership = _membership_cache[rec.set_id]
                    except Exception:
                        continue
                    orch_member = membership.orchestrator
                    if orch_member is None or (
                        orch_member.id6 != rec.id6
                        and orch_member.path.resolve() != dest_path.resolve()
                    ):
                        continue
                    unapproved_children: list[tuple[str, str]] = []
                    reviewed_child_ids: list[str] = []
                    for child in membership.children:
                        cid = child.id6
                        if not cid or cid in _approved_ids_in_batch:
                            continue
                        cst = (child.status or "").strip().lower()
                        if cst in _child_ok_statuses:
                            continue
                        unapproved_children.append((cid, cst or "unknown"))
                        if cst == "reviewed":
                            reviewed_child_ids.append(cid)
                    if unapproved_children:
                        orch_id = rec.id6 or dest_path.name
                        summary_list = ", ".join(
                            f"{cid} ({cst})" for cid, cst in unapproved_children
                        )
                        if reviewed_child_ids:
                            approve_cmd = (
                                f"aw ipd set approved {' '.join(reviewed_child_ids)}"
                            )
                            warn_msg = (
                                f"warning: orchestrator {orch_id} (Set '{rec.set_id}') is approved, but "
                                f"{len(unapproved_children)} child plan(s) are not yet approved: "
                                f"{summary_list}; approve the reviewed child plan(s) with: {approve_cmd}"
                            )
                            orchestrator_next_actions.append(
                                NextAction(
                                    command=approve_cmd,
                                    description=f"Approve reviewed child plans of Set '{rec.set_id}'",
                                )
                            )
                        else:
                            warn_msg = (
                                f"warning: orchestrator {orch_id} (Set '{rec.set_id}') is approved, but "
                                f"{len(unapproved_children)} child plan(s) are not yet approved: "
                                f"{summary_list}; review and approve them before running the Set."
                            )
                        demotion_warnings.append((dest_path, warn_msg))

                for dest_path, norm_stat, rec, changed in results:
                    if (
                        rec.record_type != "plans"
                        or norm_stat not in ("superseded", "not-executed")
                        or not changed
                    ):
                        continue
                    if not rec.set_id:
                        hint = f"skipping orchestrator update: plan {rec.id6 or rec.path.name} has no Set"
                        orchestrator_hints.append(hint)
                        orchestrator_next_actions.append(
                            NextAction(command="", description=hint)
                        )
                        continue

                    active_membership = _rs.read_set_membership(repo_root, rec.set_id)
                    orch = active_membership.orchestrator
                    if orch is None:
                        hint = f"skipping orchestrator update: Set '{rec.set_id}' has no orchestrator"
                        orchestrator_hints.append(hint)
                        orchestrator_next_actions.append(
                            NextAction(command="", description=hint)
                        )
                        continue

                    # If the retired plan is itself the orchestrator, no child retirement history is prepended.
                    if (
                        orch.id6 == rec.id6
                        or orch.path.resolve() == dest_path.resolve()
                    ):
                        continue

                    # Check skip condition: orchestrator is itself terminal
                    _terminal_statuses = {
                        s.strip().lower() for s in _plans_mod.TERMINAL
                    }
                    orch_status = (
                        normalize_target_status((orch.status or ""), "plans")
                        .strip()
                        .lower()
                    )
                    if (
                        orch_status in _terminal_statuses
                        or _rsp.is_in_terminal_directory(orch.path)
                    ):
                        skip_reason = (
                            f"orchestrator {orch.id6} is terminal ({orch.status})"
                        )
                        hint = f"skipping orchestrator update: {skip_reason}"
                        orchestrator_hints.append(hint)
                        orchestrator_next_actions.append(
                            NextAction(command="", description=hint)
                        )
                        continue

                    # Check skip condition: orchestrator is in this command's matched_records
                    if any(
                        m.path.resolve() == orch.path.resolve() for m in matched_records
                    ):
                        skip_reason = f"orchestrator {orch.id6} is also being retired in this command"
                        hint = f"skipping orchestrator update: {skip_reason}"
                        orchestrator_hints.append(hint)
                        orchestrator_next_actions.append(
                            NextAction(command="", description=hint)
                        )
                        continue

                    from agent_workflows import project_context as _proj_ctx

                    orch_meta_ctx = _meta_context_for_record_path(repo_root, orch.path)
                    orch_records_root = Path(orch_meta_ctx.logical_roots["records"])
                    orch_id6_for_log = _am.file_id6(orch.path, orch.id6)
                    orch_log: Path | None = (
                        orch_records_root / "meta" / f"{orch_id6_for_log}.jsonl"
                        if orch_id6_for_log
                        else None
                    )
                    orch_git_root = _proj_ctx.record_git_root(orch.path)
                    if orch_git_root is not None:
                        _og_res = orch_git_root.resolve()
                        try:
                            _opctx = _proj_ctx.resolve_project_context(
                                target_repo=str(repo_root)
                            )
                            _oe_home = getattr(_opctx, "effective_aw_home", None)
                            _or_dir = _opctx.logical_roots.get("records")
                            if (
                                getattr(_opctx, "records_backend", None)
                                == _proj_ctx.RecordsBackend.HOME.value
                                and _oe_home
                                and _or_dir
                                and orch.path.resolve().is_relative_to(
                                    Path(_or_dir).resolve()
                                )
                                and not _og_res.is_relative_to(Path(_oe_home).resolve())
                                and not (_og_res / ".git").is_file()
                            ):
                                orch_git_root = None
                        except Exception:
                            pass

                    orch_rel_git: str | None = None
                    orch_log_rel_git: str | None = None
                    if orch_git_root is not None:
                        orch_git_res = orch_git_root.resolve()
                        try:
                            orch_rel_git = (
                                orch.path.resolve().relative_to(orch_git_res).as_posix()
                            )
                        except ValueError:
                            orch_rel_git = None
                        if orch_log is not None:
                            try:
                                orch_log_rel_git = (
                                    orch_log.resolve()
                                    .relative_to(orch_git_res)
                                    .as_posix()
                                )
                            except ValueError:
                                orch_log_rel_git = None

                    # Check skip condition: orchestrator file or companion log has uncommitted changes in worktree or index
                    if (
                        orch_git_root is not None
                        and orch.path.resolve() not in command_modified_orch_paths
                    ):
                        status_targets: list[str] = []
                        if orch_rel_git is not None:
                            status_targets.append(orch_rel_git)
                        if (
                            orch_log is not None
                            and orch_log.exists()
                            and orch_log_rel_git is not None
                        ):
                            status_targets.append(orch_log_rel_git)
                        if status_targets:
                            proc = subprocess.run(
                                [
                                    "git",
                                    "--no-optional-locks",
                                    "status",
                                    "--porcelain",
                                    "--",
                                    *status_targets,
                                ],
                                cwd=orch_git_root.resolve(),
                                capture_output=True,
                                text=True,
                                check=False,
                            )
                            if proc.stdout.strip():
                                skip_reason = (
                                    f"orchestrator {orch.id6} has uncommitted changes"
                                )
                                hint = f"skipping orchestrator update: {skip_reason}"
                                orchestrator_hints.append(hint)
                                rel = orch_rel_git or orch.path.name
                                orchestrator_next_actions.append(
                                    NextAction(
                                        command=f"git status -- {rel}", description=hint
                                    )
                                )
                                continue

                    # Update the orchestrator
                    actor = getattr(args, "actor", None) or "aw set"
                    from agent_workflows import attention_contract as _ac

                    _actor_problem = _ac.actor_refusal(actor)
                    if _actor_problem is not None:
                        raise ValueError(_actor_problem)
                    msg = getattr(args, "message", None) or f"status set to {norm_stat}"
                    orch_before_bytes = (
                        orch.path.read_bytes() if orch.path.exists() else None
                    )
                    # plan 24nef-poc55 E-09: one `note` event on the orchestrator's log.
                    orch_res = _am.append(
                        orch_id6_for_log,
                        [
                            {
                                "op": "note",
                                "message": f"child {rec.id6 or rec.path.name} retired {norm_stat}: {msg}",
                            }
                        ],
                        actor=_build_event_actor(
                            actor,
                            default_tool="aw set",
                            run_id=getattr(args, "run_id", None),
                        ),
                        by_human=bool(getattr(args, "by_human", False)),
                        project_context=orch_meta_ctx,
                    )
                    if not orch_res.get("committed"):
                        raise ValueError(
                            str(
                                orch_res.get("error")
                                or f"failed to record retirement note on orchestrator {orch.id6}"
                            )
                        )
                    command_modified_orch_paths.add(orch.path.resolve())

                    orch_after_bytes = (
                        orch.path.read_bytes() if orch.path.exists() else None
                    )
                    if orch_after_bytes != orch_before_bytes:
                        try:
                            orch_touched = (
                                orch.path.resolve()
                                .relative_to(repo_root.resolve())
                                .as_posix()
                            )
                        except ValueError:
                            orch_touched = orch.path.resolve().as_posix()
                        if orch_touched not in touched_paths:
                            touched_paths.append(orch_touched)
                    if orch_log is not None and orch_log.exists():
                        try:
                            orch_log_touched = (
                                orch_log.resolve()
                                .relative_to(repo_root.resolve())
                                .as_posix()
                            )
                        except ValueError:
                            orch_log_touched = orch_log.resolve().as_posix()
                        if orch_log_touched not in touched_paths:
                            touched_paths.append(orch_log_touched)

                    orchestrator_updates.append(
                        (orch.path, orch.id6, rec.id6 or rec.path.name, norm_stat)
                    )
                    hint = f"orchestrator {orch.id6} child table may need an edit: {_orch_readiness.REMEDY_CHILD_TERMINAL}"
                    orchestrator_hints.append(hint)
                    orchestrator_next_actions.append(
                        NextAction(
                            command=f"aw ipd coverage {orch.id6}", description=hint
                        )
                    )
        if not (ctx.is_agent or ctx.is_json):
            rendered_transition_lines = [
                _format_status_transition_line(
                    rec, dest, norm_stat, term, args, dry_run=False, changed=changed
                )
                for dest, norm_stat, rec, changed in results
            ]
    finally:
        _meta_scan.close()

    autoclose_passes: list[dict[str, Any]] = []
    autoclose_backlog_results: list[dict[str, Any]] = []
    autoclose_spec_results: list[dict[str, Any]] = []
    autoclose_touched_paths: list[str] = []
    autoclose_diagnostics: list[tuple[Path, str]] = []
    autoclose_human_lines: list[str] = []

    if (
        not is_dry_run
        and not bool(getattr(args, "no_auto_close", False))
        and _has_retired_plans
    ):
        from agent_workflows import autoclose as _autoclose
        from agent_workflows import ipd_lifecycle as _life

        _am.drop_scan_freshness()
        _sel.drop_scan()
        for dest_path, norm_stat, rec, changed in results:
            if (
                rec.record_type != "plans"
                or norm_stat not in ("superseded", "not-executed")
                or not changed
            ):
                continue
            plan_id6 = rec.id6 or _am.file_id6(dest_path) or dest_path.stem
            try:
                ac_res = _autoclose.run_autoclose_for_plan(
                    repo_root,
                    plan_id6,
                    plan_path=dest_path,
                    actor=_autoclose.DEFAULT_AUTOCLOSE_ACTOR,
                    run_id=getattr(args, "run_id", None),
                    commit_mode="defer",
                    policy_allow=getattr(args, "policy_allow", None),
                    policy_deny=getattr(args, "policy_deny", None),
                )
                ac_summary = _life._serialize_autoclose_pass(ac_res)
            except Exception as exc:  # noqa: BLE001 - never fail an already-applied retirement
                err_msg = (
                    f"auto-closeout failed after plan {plan_id6} retired "
                    f"({norm_stat}): {exc}"
                )
                ac_summary = {
                    "plan_id6": plan_id6,
                    "backlog_results": [],
                    "spec_results": [],
                    "touched_paths": [],
                    "diagnostics": [err_msg],
                    "error": str(exc),
                }
            autoclose_passes.append(ac_summary)
            autoclose_backlog_results.extend(ac_summary["backlog_results"])
            autoclose_spec_results.extend(ac_summary["spec_results"])
            for tp in ac_summary["touched_paths"]:
                if tp and tp not in touched_paths:
                    touched_paths.append(tp)
                if tp and tp not in autoclose_touched_paths:
                    autoclose_touched_paths.append(tp)
            for diag in ac_summary["diagnostics"]:
                if diag:
                    autoclose_diagnostics.append((dest_path, diag))
            autoclose_human_lines.extend(_life.format_autoclose_lines(ac_summary))

    autoclose_payload: dict[str, Any] | None = (
        {
            "passes": autoclose_passes,
            "backlog_results": autoclose_backlog_results,
            "spec_results": autoclose_spec_results,
            "touched_paths": autoclose_touched_paths,
            "diagnostics": [d for _, d in autoclose_diagnostics],
        }
        if autoclose_passes
        else None
    )

    if ctx.is_agent or ctx.is_json:
        changes = [
            Change(
                path=str(dest),
                kind="update" if changed else "noop",
                applied=changed,
                detail=(
                    f"status: {rec.status or '-'} -> {norm_stat}"
                    if changed
                    else f"status: {norm_stat} (unchanged)"
                ),
            )
            for dest, norm_stat, rec, changed in results
        ]
        for orch_path, _orch_id6, child_id6, child_norm_stat in orchestrator_updates:
            changes.append(
                Change(
                    path=str(orch_path),
                    kind="update",
                    applied=True,
                    detail=f"workflow history: child {child_id6} retired {child_norm_stat}",
                )
            )
        for tp in autoclose_touched_paths:
            changes.append(
                Change(
                    path=str(tp),
                    kind="update",
                    applied=True,
                    detail="auto-closeout",
                )
            )
        if hasattr(args, "_citation_changes") and args._citation_changes:
            changes.extend(args._citation_changes)
        _offer_self_commit(
            args,
            repo_root,
            touched_paths,
            target_status,
            scoped_type_canonical,
        )
        unreviewed_warn_items = [
            (
                dest_path,
                (
                    f"approved unreviewed plan {plan_id} with --allow-unreviewed; "
                    "'- Readiness:' was not written, so `aw check plans` and `aw agy|oc|codex run` "
                    "will refuse execution with IPD-M113 until /aw-plan-review runs."
                ),
            )
            for dest_path, plan_id in unreviewed_overrides
        ]
        if skipped_refusals:
            cmd_str = "ipd set" if scoped_type_canonical == "plans" else "set"
            skip_diags = (
                [
                    {
                        "location": _agent_schema.normalize_repo_path(
                            str(r.record.path), repo_root
                        ),
                        "rule": r.rule,
                        "detail": r.reason,
                        "severity": "error",
                    }
                    for r in skipped_refusals
                ]
                + [
                    {
                        "location": _agent_schema.normalize_repo_path(
                            str(dest_path), repo_root
                        ),
                        "rule": "status.unreviewed_approval_overridden",
                        "detail": w,
                        "severity": "warning",
                    }
                    for dest_path, w in unreviewed_warn_items
                ]
                + [
                    {
                        "location": _agent_schema.normalize_repo_path(
                            str(path), repo_root
                        ),
                        "rule": "status.autoclose_refused",
                        "detail": diag_msg,
                        "severity": "warning",
                    }
                    for path, diag_msg in autoclose_diagnostics
                ]
            )
            skip_data: dict[str, Any] = {
                "items": [
                    {
                        "path": _agent_schema.normalize_repo_path(str(dest), repo_root),
                        "type": rec.record_type,
                        "old_status": rec.status,
                        "new_status": norm_stat,
                        "changed": changed,
                    }
                    for dest, norm_stat, rec, changed in results
                ],
                "skipped": [
                    {
                        "path": _agent_schema.normalize_repo_path(
                            str(r.record.path), repo_root
                        ),
                        "id6": r.record.id6 or r.record.path.stem,
                        "rule": r.rule,
                        "reason": r.reason,
                    }
                    for r in skipped_refusals
                ],
            }
            if unreviewed_warn_items:
                skip_data["warnings"] = [w for _, w in unreviewed_warn_items]
            if autoclose_payload is not None:
                skip_data["autoclose"] = autoclose_payload
            rec_payload = {
                "schema": "aw.agent/v1",
                "kind": "result",
                "cmd": cmd_str,
                "exit": 1,
                "outcome": "findings",
                "verified": True,
                "complete": True,
                "applied": True,
                "summary": f"updated status on {len([r for r in results if r[3]])} artifact(s), skipped {len(skipped_refusals)} refused",
                "changes": [
                    {
                        "path": _agent_schema.normalize_repo_path(str(dest), repo_root),
                        "kind": "update" if changed else "noop",
                    }
                    for dest, norm_stat, rec, changed in results
                ]
                + [
                    {
                        "path": _agent_schema.normalize_repo_path(tp, repo_root),
                        "kind": "update",
                    }
                    for tp in autoclose_touched_paths
                ],
                "diagnostics": skip_diags,
                "data": skip_data,
            }
            if ctx.is_json:
                print(json.dumps(rec_payload, indent=2))
            else:
                print(_agent_schema.render_jsonl_record(rec_payload), end="")
            return 1

        demotion_diags = (
            [
                Diagnostic(
                    location=str(path),
                    rule="status.plan_demoted",
                    detail=w,
                    severity="warning",
                )
                for path, w in demotion_warnings
            ]
            + [
                Diagnostic(
                    location=_agent_schema.normalize_repo_path(str(path), repo_root),
                    rule="status.unreviewed_approval_overridden",
                    detail=w,
                    severity="warning",
                )
                for path, w in unreviewed_warn_items
            ]
            + [
                Diagnostic(
                    location=_agent_schema.normalize_repo_path(str(path), repo_root),
                    rule="status.autoclose_refused",
                    detail=diag_msg,
                    severity="warning",
                )
                for path, diag_msg in autoclose_diagnostics
            ]
        )
        res_data: dict[str, Any] = {
            "items": [
                {
                    "path": str(dest),
                    "type": rec.record_type,
                    "old_status": rec.status,
                    "new_status": norm_stat,
                    "changed": changed,
                }
                for dest, norm_stat, rec, changed in results
            ]
        }
        all_warnings = [w for _, w in demotion_warnings] + [
            w for _, w in unreviewed_warn_items
        ]
        if all_warnings:
            res_data["warnings"] = all_warnings
        if autoclose_payload is not None:
            res_data["autoclose"] = autoclose_payload
        res = CommandResult(
            command="set",
            status="clean",
            exit_code=0,
            summary=f"updated status on {len([r for r in results if r[3]])} artifact(s)",
            changes=changes,
            diagnostics=demotion_diags,
            data=res_data,
            next_actions=orchestrator_next_actions,
            verified=True,
            complete=True,
        )
        return get_renderer(ctx).emit(res, ctx)

    for _, w in demotion_warnings:
        sys.stderr.write(f"{w}\n")

    if unreviewed_overrides:
        overridden_ids = list(dict.fromkeys(pid for _, pid in unreviewed_overrides))
        id_list = ", ".join(overridden_ids)
        term.status(
            "warn",
            f"Approved {len(overridden_ids)} unreviewed plan(s) with --allow-unreviewed ({id_list}). "
            "'- Readiness:' was not written, so `aw check plans` and `aw agy|oc|codex run` will refuse "
            "execution with IPD-M113 until /aw-plan-review runs.",
        )

    for line in rendered_transition_lines:
        term.line(line)

    if skipped_refusals:
        term.line(f"Applied {len(results)}, skipped {len(skipped_refusals)} (refused):")
        for r in skipped_refusals:
            ident = r.record.id6 or r.record.path.name
            term.line(f"  - {ident} ({r.rule}): {r.reason}")
            if r.remedy:
                if isinstance(r.remedy, list):
                    for fix in r.remedy:
                        term.line(f"    Remedy: {fix}")
                else:
                    term.line(f"    Remedy: {r.remedy}")

    for h in orchestrator_hints:
        term.line(f"aw set: note: {h}")

    for ac_line in autoclose_human_lines:
        term.line(f"aw set: {ac_line}")

    _offer_self_commit(
        args,
        repo_root,
        touched_paths,
        target_status,
        scoped_type_canonical,
    )
    return 1 if skipped_refusals else 0


@dataclass(frozen=True)
class DependencyTargetResolution:
    """Categorized federated target-resolution verdicts from ``check_engine``."""

    dangling: list[tuple[str, str]]
    ambiguous: list[tuple[str, str]]
    undeclared_peer: list[tuple[str, str]]
    ambiguous_peer: list[tuple[str, str]]
    unavailable: list[tuple[str, str]]


def resolve_dependency_edge_targets(
    repo_root: Path,
    edges: list,
    *,
    fed_index: Any = None,
) -> DependencyTargetResolution:
    """Resolve each parsed dependency edge's TARGET against the shared federated resolver.

    Returns a ``DependencyTargetResolution`` grouping non-``ok`` edges by verdict
    (``dangling``, ``ambiguous``, ``undeclared_peer``, ``ambiguous_peer``, ``unavailable``),
    each a list of ``(canonical_edge, detail)`` pairs in input order. An ``ok`` edge appears
    in none of the lists.

    ONE EDGE RESOLVER, DELIBERATELY THE CHECKER'S (depverb 89duq-jac70 E-01; Set awfed Order 03
    88nir-mam44). Delegates ENTIRELY to ``check_engine.build_federated_dependency_index`` +
    ``check_engine._resolve_federated_edge``, the SAME pair ``check_engine.evaluate_ipd_dependencies``
    calls, so the setter, linter, pre-commit gate, and ``aw check`` cannot disagree (spec
    76hik-sih74 section 2.10). Pure with respect to the repository: reads only, writes nothing.
    """
    from agent_workflows import check_engine as _ce

    idx = (
        fed_index
        if fed_index is not None
        else _ce.build_federated_dependency_index(Path(repo_root))
    )
    dangling: list[tuple[str, str]] = []
    ambiguous: list[tuple[str, str]] = []
    undeclared_peer: list[tuple[str, str]] = []
    ambiguous_peer: list[tuple[str, str]] = []
    unavailable: list[tuple[str, str]] = []
    for edge in edges:
        verdict, detail = _ce._resolve_federated_edge(edge, idx)
        if verdict == "dangling":
            dangling.append((edge.canonical(), detail or ""))
        elif verdict == "ambiguous":
            ambiguous.append((edge.canonical(), detail or ""))
        elif verdict == "undeclared-peer":
            undeclared_peer.append((edge.canonical(), detail or ""))
        elif verdict == "ambiguous-peer":
            ambiguous_peer.append((edge.canonical(), detail or ""))
        elif verdict == "unavailable":
            unavailable.append((edge.canonical(), detail or ""))
    return DependencyTargetResolution(
        dangling=dangling,
        ambiguous=ambiguous,
        undeclared_peer=undeclared_peer,
        ambiguous_peer=ambiguous_peer,
        unavailable=unavailable,
    )


def run_dependencies_set_command(
    args: argparse.Namespace,
    repo_root: Path | None = None,
    term: Term | None = None,
) -> int:
    """`aw ipd dependencies set <selector> <edge...>` (ipddeps Order 90sut-kay64 E-03; awfed Order 03).

    Sets a plan's machine-readable, id6-grounded cross-IPD ``Item-Dependencies`` field. Reuses the
    SAME hoisted, status-branch-independent write as ``aw ipd set --from-backlog`` by driving a
    same-status (no-op) transition through ``run_set_command`` while carrying the canonicalized
    value in ``args.item_dependencies``. Validates grammar and resolves every target through the
    shared federated evaluator in ``check_engine`` BEFORE any write:
    - Self-qualified edges are normalized to unqualified form with an info notice, deduplicated,
      and re-sorted canonically (D9).
    - ``undeclared-peer``, ``ambiguous-peer``, and ``ambiguous`` targets are refused unconditionally
      (exit 2) even when ``--allow-dangling`` is passed (R4.5, D1, D5).
    - ``unavailable`` peers and ``dangling`` targets are refused by default (exit 2) and admitted
      only with ``--allow-dangling`` plus a loud warning (R4.5).
    """
    from agent_workflows import check_engine as _ce
    from agent_workflows import ipd_schema as _schema
    from agent_workflows.project_context import resolve_verb_repo_root

    if term is None:
        term = Term()
    if repo_root is None:
        repo_root = resolve_verb_repo_root(getattr(args, "dir", None))

    selector = getattr(args, "selector", None)
    if not selector:
        term.status("fail", "aw ipd dependencies set: a plan selector is required.")
        return 2

    raw_pos_edges = list(getattr(args, "edges", None) or [])
    edges_flag = getattr(args, "edges_override", None)
    if edges_flag is not None:
        selectors = [
            tok.strip()
            for part in (selector, *raw_pos_edges)
            for tok in str(part).split(",")
            if tok.strip()
        ]
        raw_edges = [str(edges_flag)]
    else:
        selectors = [tok.strip() for tok in str(selector).split(",") if tok.strip()]
        raw_edges = raw_pos_edges
    if not selectors:
        term.status("fail", "aw ipd dependencies set: a plan selector is required.")
        return 2

    # Assemble the raw value from the edges: allow space- AND comma-separated tokens.
    joined = ",".join(tok for tok in raw_edges if tok is not None)
    raw_value = joined.strip()

    # `-` / empty / `none` clears to the explicit `none`; `unresolved` is preserved as the sentinel.
    if raw_value in ("", "-", _schema.ITEM_DEPENDENCIES_NONE):
        canonical_value: str = _schema.ITEM_DEPENDENCIES_NONE
    elif raw_value == _schema.ITEM_DEPENDENCIES_UNRESOLVED:
        canonical_value = _schema.ITEM_DEPENDENCIES_UNRESOLVED
    else:
        parsed_edges, _ready, err = _schema.parse_item_dependencies(raw_value)
        if err is not None:
            term.status(
                "fail",
                f"aw ipd dependencies set: invalid Item-Dependencies value: {err}. "
                "Refusing before making changes.",
            )
            return 2

        fed_index = _ce.build_federated_dependency_index(repo_root)
        # D9: normalize self-qualified edges before resolving and writing, deduplicating any
        # duplicate introduced by normalization and re-sorting canonically.
        normalized_edges: list[_schema.ItemDependency] = []
        seen_canon: set[str] = set()
        for edge in parsed_edges:
            norm = _schema.normalize_self_qualified(edge, fed_index.local_project)
            if norm != edge:
                term.status(
                    "info",
                    f"aw ipd dependencies set: normalized self-qualified edge "
                    f"{edge.canonical()} to {norm.canonical()} "
                    f"(local project {fed_index.local_project!r}).",
                )
            ctok = norm.canonical()
            if ctok not in seen_canon:
                seen_canon.add(ctok)
                normalized_edges.append(norm)
        normalized_edges.sort(key=lambda e: e._sort_key())
        canonical_value = (
            ", ".join(e.canonical() for e in normalized_edges)
            if normalized_edges
            else _schema.ITEM_DEPENDENCIES_NONE
        )

        # EXISTENCE & FEDERATION VERDICTS via the shared check_engine evaluator.
        resolution = resolve_dependency_edge_targets(
            repo_root, normalized_edges, fed_index=fed_index
        )
        # UNCONDITIONAL REFUSALS: undeclared-peer, ambiguous-peer, and ambiguous targets cannot be
        # admitted with --allow-dangling (R4.5, D1, D5).
        unconditional_fail = False
        if resolution.undeclared_peer:
            unconditional_fail = True
            for _canon, detail in resolution.undeclared_peer:
                term.status(
                    "fail",
                    f"aw ipd dependencies set: undeclared peer in Item-Dependencies: {detail}. "
                    "Refusing before making changes.",
                )
            term.status(
                "info",
                "An undeclared peer cannot be admitted with --allow-dangling; declare it in "
                "tracked federation.peers via `aw config set federation.peers ...` first.",
            )
        if resolution.ambiguous_peer:
            unconditional_fail = True
            for _canon, detail in resolution.ambiguous_peer:
                term.status(
                    "fail",
                    f"aw ipd dependencies set: ambiguous peer in Item-Dependencies: {detail}. "
                    "Refusing before making changes.",
                )
            term.status(
                "info",
                "An ambiguous peer cannot be admitted with --allow-dangling; pin one checkout "
                "in .aw/config/local.json under federation.paths.<name>.",
            )
        if resolution.ambiguous:
            unconditional_fail = True
            for _canon, detail in resolution.ambiguous:
                term.status(
                    "fail",
                    f"aw ipd dependencies set: ambiguous Item-Dependencies target: {detail}. "
                    "Refusing before making changes.",
                )
            term.status(
                "info",
                "An ambiguous target cannot be admitted with --allow-dangling; repair the "
                "duplicate stable identity instead.",
            )
        if unconditional_fail:
            return 2

        allow_dangling = bool(getattr(args, "allow_dangling", False))
        conditional_fail = False
        if resolution.unavailable:
            if allow_dangling:
                for canon, detail in resolution.unavailable:
                    term.status(
                        "warn",
                        f"aw ipd dependencies set: accepting UNAVAILABLE peer target {canon} "
                        f"(--allow-dangling, {_schema.RULE_IPD_DEP_PEER_UNAVAILABLE}): {detail}",
                    )
                term.status(
                    "info",
                    f"`aw check` reports an unavailable peer as a warning "
                    f"({_schema.RULE_IPD_DEP_PEER_UNAVAILABLE}, or error under --require-peers).",
                )
            else:
                conditional_fail = True
                for _canon, detail in resolution.unavailable:
                    term.status(
                        "fail",
                        f"aw ipd dependencies set: unavailable peer in Item-Dependencies: {detail}. "
                        "Refusing before making changes.",
                    )
                term.status(
                    "info",
                    "Pass --allow-dangling to record an edge to a declared peer that is not "
                    "currently available on this machine.",
                )
        if resolution.dangling:
            if allow_dangling:
                for canon, detail in resolution.dangling:
                    term.status(
                        "warn",
                        f"aw ipd dependencies set: accepting DANGLING target {canon} "
                        f"(--allow-dangling): {detail}",
                    )
                term.status(
                    "info",
                    "`aw check` still reports a dangling edge as an error "
                    f"({_schema.RULE_IPD_DEP_DANGLING}); resolve it before the plan advances.",
                )
            else:
                conditional_fail = True
                for _canon, detail in resolution.dangling:
                    term.status(
                        "fail",
                        f"aw ipd dependencies set: dangling Item-Dependencies target: {detail}. "
                        "Refusing before making changes.",
                    )
                term.status(
                    "info",
                    "Pass --allow-dangling to record a deliberate forward reference to a target "
                    "that does not exist yet.",
                )
        if conditional_fail:
            return 2

    # Resolve the plan(s) to read each one's CURRENT status (the setter performs a no-op transition).
    all_records = inventory_all_artifacts(repo_root)
    plan_matches: list[ArtifactRecord] = []
    seen_paths: set[Path] = set()
    for sel in selectors:
        matches = match_selector(sel, all_records, repo_root, scoped_type="plans")
        if not matches:
            term.status("fail", f"No plans artifact matched '{sel}'.")
            return 2
        sel_plans = [m for m in matches if m.record_type == "plans"]
        if not sel_plans:
            term.status(
                "fail",
                f"Selector '{sel}' did not resolve to a plan; "
                "`aw ipd dependencies set` only applies to IPDs.",
            )
            return 2
        for m in sel_plans:
            if m.path not in seen_paths:
                seen_paths.add(m.path)
                plan_matches.append(m)

    # Batch all writes with no_commit=True and perform ONE single path-scoped commit at the end
    # (unless --dry-run or --no-commit was requested).
    rc_final = 0
    touched_paths: list[str] = []
    dry_run = bool(getattr(args, "dry_run", False))
    for rec in plan_matches:
        rc = _write_item_dependencies(
            args,
            repo_root,
            term,
            rec,
            canonical_value,
            default_message=f"set Item-Dependencies to {canonical_value}",
            no_commit=True,
        )
        if rc != 0:
            rc_final = rc
        elif not dry_run:
            p_str = str(rec.path)
            if p_str not in touched_paths:
                touched_paths.append(p_str)
            log_p = _log_path_for_record(rec, repo_root)
            if log_p is not None and log_p.is_file():
                lp_str = str(log_p)
                if lp_str not in touched_paths:
                    touched_paths.append(lp_str)
    if touched_paths and not dry_run and not bool(getattr(args, "no_commit", False)):
        commit_args = argparse.Namespace(**vars(args))
        commit_args.yes = True
        _offer_self_commit(
            commit_args,
            repo_root,
            touched_paths,
            "dependencies",
            "plans",
        )
    return rc_final


def _write_item_dependencies(
    args: argparse.Namespace,
    repo_root: Path,
    term: Term,
    rec: ArtifactRecord,
    canonical_value: str,
    *,
    default_message: str,
    no_commit: bool = False,
) -> int:
    """Persist one plan's canonical ``Item-Dependencies`` value through ``run_set_command``.

    This helper is the single writer for the ``Item-Dependencies`` CLI surface (depverb
    89duq-jac70 E-03). Both ``run_dependencies_set_command`` and ``run_dependencies_remove_command``
    call it, so removal inherits same-status persistence instead of introducing a second writer. It
    drives a same-status transition through ``run_set_command`` with ``args.item_dependencies`` set,
    matching ``aw ipd set --from-backlog``. ``_prepare_status_change`` builds the ``item_dependencies``
    event, and ``apply_status_change`` writes the event log and front-matter mirror through
    ``artifact_meta.append``.
    """
    current = (rec.status or "draft").strip()
    deps_args = argparse.Namespace(
        args=[current, str(rec.path)],
        dir=str(repo_root),
        message=getattr(args, "message", None) or default_message,
        item_dependencies=canonical_value,
        dry_run=getattr(args, "dry_run", False),
        yes=True,
        actor=getattr(args, "actor", None),
        no_commit=True if no_commit else bool(getattr(args, "no_commit", False)),
        commit=False if no_commit else bool(getattr(args, "commit", False)),
    )
    return run_set_command(
        [current, str(rec.path)],
        scoped_type="plans",
        repo_root=repo_root,
        args=deps_args,
        term=term,
    )


def read_item_dependencies_value(state: Any) -> str | None:
    """The plan's raw ``Item-Dependencies`` value from ``artifact_meta.State``, or None when absent."""
    fields = getattr(state, "fields", None)
    if not isinstance(fields, Mapping):
        return None
    val = fields.get("item_dependencies")
    if val is None:
        return None
    if isinstance(val, str):
        return val
    if isinstance(val, list):
        parts = [
            entry.get("raw", "") if isinstance(entry, Mapping) else str(entry)
            for entry in val
        ]
        joined = ", ".join(p for p in parts if p)
        return joined or None
    return str(val)


def run_dependencies_remove_command(
    args: argparse.Namespace,
    repo_root: Path | None = None,
    term: Term | None = None,
) -> int:
    """`aw ipd dependencies remove <selector> <edge...>` (depverb 89duq-jac70 E-03/E-04).

    Drops the named edges from a plan's ``Item-Dependencies`` statement and rewrites the REMAINDER,
    so dropping one edge from a many-edge statement is a verb rather than a hand-rewrite of the whole
    list (which silently races a concurrent edit). Four behaviors are deliberate:

    * EDGES ARE MATCHED IN CANONICAL FORM. The operator's tokens are parsed by
      ``ipd_schema.parse_item_dependencies`` and compared by ``ItemDependency.canonical()``, so a
      spelling the grammar treats as identical (whitespace, ordering) matches. The grammar REFUSES
      ``state:ipd:executed:<id6>`` rather than redirecting it, so that token is a grammar error here
      exactly as it is in ``set``; the canonical comparison is what makes every ACCEPTED spelling
      match.
    * EXISTENCE IS NOT VALIDATED. Removing an edge whose target has since been deleted is the NORMAL
      repair case, so E-01's dangling/ambiguous refusal deliberately does NOT apply to removal; a
      broken edge must stay removable.
    * AN ABSENT EDGE IS AN ERROR BY DEFAULT, named explicitly, because a silent no-op on a typo'd
      edge would leave the operator believing they removed something they did not.
      ``--if-present`` downgrades it to a notice and a clean no-op (idempotent).
    * AN EMPTIED STATEMENT BECOMES THE EXPLICIT ``none``, the grammar's zero. NOT ``unresolved``:
      the parser treats that as the not-ready sentinel, so writing it would flip the plan not-ready
      as a side effect of dropping one edge.
    """
    from agent_workflows import check_engine as _ce
    from agent_workflows import ipd_schema as _schema
    from agent_workflows.project_context import resolve_verb_repo_root

    if term is None:
        term = Term()
    if repo_root is None:
        repo_root = resolve_verb_repo_root(getattr(args, "dir", None))

    selector = getattr(args, "selector", None)
    if not selector:
        term.status("fail", "aw ipd dependencies remove: a plan selector is required.")
        return 2

    raw_edges = list(getattr(args, "edges", None) or [])
    raw_value = ",".join(tok for tok in raw_edges if tok is not None).strip()
    if not raw_value:
        term.status(
            "fail",
            "aw ipd dependencies remove: at least one edge to remove is required "
            "(use `aw ipd dependencies set <selector> none` to clear the whole statement).",
        )
        return 2

    # Parse the OPERATOR's tokens through the one grammar authority, so a malformed request is
    # refused pre-write with the established contract and so the comparison below is canonical.
    requested, _ready, err = _schema.parse_item_dependencies(raw_value)
    if err is not None:
        term.status(
            "fail",
            f"aw ipd dependencies remove: invalid Item-Dependencies value: {err}. "
            "Refusing before making changes.",
        )
        return 2
    if not requested:
        term.status(
            "fail",
            "aw ipd dependencies remove: a sentinel (`none`/`unresolved`) is not an edge; "
            "use `aw ipd dependencies set` to write a sentinel. "
            "Refusing before making changes.",
        )
        return 2
    local_project, _declared_peers = _ce._read_local_federation_policy(repo_root)
    wanted: list[str] = []
    seen_wanted: set[str] = set()
    for e in requested:
        norm_tok = _schema.normalize_self_qualified(e, local_project).canonical()
        if norm_tok not in seen_wanted:
            seen_wanted.add(norm_tok)
            wanted.append(norm_tok)

    all_records = inventory_all_artifacts(repo_root)
    matches = match_selector(selector, all_records, repo_root, scoped_type="plans")
    if not matches:
        term.status("fail", f"No plans artifact matched '{selector}'.")
        return 2
    plan_matches = [m for m in matches if m.record_type == "plans"]
    if not plan_matches:
        term.status(
            "fail",
            f"Selector '{selector}' did not resolve to a plan; "
            "`aw ipd dependencies remove` only applies to IPDs.",
        )
        return 2

    if_present = bool(getattr(args, "if_present", False))
    # MULTI-MATCH SEMANTICS, stated rather than inherited by accident: a Set selector legitimately
    # matches several plans, and this loop mirrors `set`'s - it accumulates a non-zero exit rather
    # than aborting, so one plan lacking the edge does NOT prevent the others from being repaired.
    # That is the right default for a repair verb: aborting would make a partial fleet unfixable in
    # one call, while the non-zero exit still tells the operator something did not apply.
    rc_final = 0
    touched_rm_paths: list[str] = []
    for rec in plan_matches:
        present_raw = read_item_dependencies_value(_state_for_record(rec, repo_root))
        current_edges, _cready, cerr = _schema.parse_item_dependencies(
            present_raw or ""
        )
        if cerr is not None:
            term.status(
                "fail",
                f"{rec.path.name}: existing Item-Dependencies is malformed ({cerr}); "
                "repair it with `aw ipd dependencies set` before removing an edge.",
            )
            rc_final = 2
            continue
        present_pairs = [
            (
                e.canonical(),
                _schema.normalize_self_qualified(e, local_project).canonical(),
            )
            for e in current_edges
        ]
        present_norm_set = {norm for _orig, norm in present_pairs}
        absent = [c for c in wanted if c not in present_norm_set]
        if absent:
            names = ", ".join(absent)
            if if_present:
                term.status(
                    "info",
                    f"{rec.path.name}: edge(s) not present, nothing to remove "
                    f"(--if-present): {names}",
                )
            else:
                term.status(
                    "fail",
                    f"{rec.path.name}: Item-Dependencies does not declare {names}; "
                    "nothing removed. Pass --if-present to treat an absent edge as a no-op.",
                )
                rc_final = 2
                continue
        remaining = [orig for orig, norm in present_pairs if norm not in wanted]
        if len(remaining) == len(present_pairs):
            # Nothing to write for this plan (every requested edge was absent under --if-present):
            # a clean no-op, which is what makes repeated removal idempotent rather than a
            # partial write.
            continue
        canonical_value_opt, verr = _schema.canonical_item_dependencies(
            ", ".join(remaining) if remaining else _schema.ITEM_DEPENDENCIES_NONE
        )
        if verr is not None or canonical_value_opt is None:
            term.status(
                "fail",
                f"{rec.path.name}: removal would leave an invalid statement ({verr}). "
                "Refusing before making changes.",
            )
            rc_final = 2
            continue
        rc = _write_item_dependencies(
            args,
            repo_root,
            term,
            rec,
            canonical_value_opt,
            default_message=(
                f"removed Item-Dependencies edge(s) {', '.join(wanted)}; "
                f"remaining {canonical_value_opt}"
            ),
            no_commit=True,
        )
        if rc != 0:
            rc_final = rc
        elif not bool(getattr(args, "dry_run", False)):
            p_str = str(rec.path)
            if p_str not in touched_rm_paths:
                touched_rm_paths.append(p_str)
            log_p = _log_path_for_record(rec, repo_root)
            if log_p is not None and log_p.is_file():
                lp_str = str(log_p)
                if lp_str not in touched_rm_paths:
                    touched_rm_paths.append(lp_str)
    if (
        touched_rm_paths
        and not bool(getattr(args, "dry_run", False))
        and not bool(getattr(args, "no_commit", False))
    ):
        commit_args = argparse.Namespace(**vars(args))
        commit_args.yes = True
        _offer_self_commit(
            commit_args,
            repo_root,
            touched_rm_paths,
            "dependencies",
            "plans",
        )
    return rc_final


def read_scope_paths_value(state: Any) -> str | None:
    """The plan's raw ``Scope-Paths`` value from ``artifact_meta.State``, or None when absent."""
    fields = getattr(state, "fields", None)
    if not isinstance(fields, Mapping):
        return None
    val = fields.get("scope_paths")
    if val is None:
        return None
    if isinstance(val, str):
        return val
    if isinstance(val, Sequence):
        parts = [str(entry).strip() for entry in val if str(entry).strip()]
        return ", ".join(parts) if parts else None
    return str(val)


def _write_scope_paths(
    args: argparse.Namespace,
    repo_root: Path,
    term: Term,
    rec: ArtifactRecord,
    canonical_paths: list[str],
    *,
    default_message: str,
) -> int:
    """Persist one plan's canonical ``Scope-Paths`` list through ``run_set_command``.

    Mirrors ``_write_item_dependencies``: drives a same-status (no-op) transition carrying
    ``scope_paths=canonical_paths`` so persistence-on-no-op, metadata-log writing, and history
    receipt recording are inherited from the single status_set writer.
    """
    current = (rec.status or "draft").strip()
    scope_args = argparse.Namespace(
        args=[current, str(rec.path)],
        dir=str(repo_root),
        message=getattr(args, "message", None) or default_message,
        scope_paths=canonical_paths,
        dry_run=getattr(args, "dry_run", False),
        yes=True,
        actor=getattr(args, "actor", None),
        agent=getattr(args, "agent", False),
        json=getattr(args, "json", False),
        format=getattr(args, "format", None),
    )
    return run_set_command(
        [current, str(rec.path)],
        scoped_type="plans",
        repo_root=repo_root,
        args=scope_args,
        term=term,
    )


def run_scope_set_command(
    args: argparse.Namespace,
    repo_root: Path | None = None,
    term: Term | None = None,
) -> int:
    """`aw ipd scope set <selector> <path...>` — replace a plan's ``scope_paths`` list."""
    from agent_workflows.project_context import resolve_verb_repo_root

    if term is None:
        term = Term()
    if repo_root is None:
        repo_root = resolve_verb_repo_root(getattr(args, "dir", None))

    selector = getattr(args, "selector", None)
    if not selector:
        term.status("fail", "aw ipd scope set: a plan selector is required.")
        return 2

    raw_paths = list(getattr(args, "paths", None) or [])
    canonical_paths, err = _ipd_schema.canonical_scope_paths(raw_paths)
    if err is not None or canonical_paths is None:
        term.status(
            "fail",
            f"aw ipd scope set: invalid Scope-Paths value: {err}. "
            "Refusing before making changes.",
        )
        return 2

    all_records = inventory_all_artifacts(repo_root)
    matches = match_selector(selector, all_records, repo_root, scoped_type="plans")
    if not matches:
        term.status("fail", f"No plans artifact matched '{selector}'.")
        return 2
    plan_matches = [m for m in matches if m.record_type == "plans"]
    if not plan_matches:
        term.status(
            "fail",
            f"Selector '{selector}' did not resolve to a plan; "
            "`aw ipd scope set` only applies to IPDs.",
        )
        return 2

    joined_display = ", ".join(canonical_paths)
    rc_final = 0
    for rec in plan_matches:
        rc = _write_scope_paths(
            args,
            repo_root,
            term,
            rec,
            canonical_paths,
            default_message=f"set Scope-Paths to {joined_display}",
        )
        if rc != 0:
            rc_final = rc
    return rc_final


def run_scope_add_command(
    args: argparse.Namespace,
    repo_root: Path | None = None,
    term: Term | None = None,
) -> int:
    """`aw ipd scope add <selector> <path...>` — append paths to a plan's ``scope_paths`` list."""
    from agent_workflows.project_context import resolve_verb_repo_root

    if term is None:
        term = Term()
    if repo_root is None:
        repo_root = resolve_verb_repo_root(getattr(args, "dir", None))

    selector = getattr(args, "selector", None)
    if not selector:
        term.status("fail", "aw ipd scope add: a plan selector is required.")
        return 2

    raw_paths = list(getattr(args, "paths", None) or [])
    to_add, err = _ipd_schema.canonical_scope_paths(raw_paths)
    if err is not None or to_add is None:
        term.status(
            "fail",
            f"aw ipd scope add: invalid Scope-Paths value: {err}. "
            "Refusing before making changes.",
        )
        return 2
    if to_add == [_ipd_schema.SCOPE_PATHS_GRANDFATHERED]:
        term.status(
            "fail",
            "aw ipd scope add: 'grandfathered' is a sentinel, not a path to add; "
            "use `aw ipd scope set <selector> grandfathered` instead. "
            "Refusing before making changes.",
        )
        return 2

    all_records = inventory_all_artifacts(repo_root)
    matches = match_selector(selector, all_records, repo_root, scoped_type="plans")
    if not matches:
        term.status("fail", f"No plans artifact matched '{selector}'.")
        return 2
    plan_matches = [m for m in matches if m.record_type == "plans"]
    if not plan_matches:
        term.status(
            "fail",
            f"Selector '{selector}' did not resolve to a plan; "
            "`aw ipd scope add` only applies to IPDs.",
        )
        return 2

    rc_final = 0
    for rec in plan_matches:
        present_raw = read_scope_paths_value(_state_for_record(rec, repo_root))
        if not present_raw or _ipd_schema.is_todo_scope_placeholder(present_raw):
            existing: list[str] = []
        else:
            existing_parsed, is_gf, cerr = _ipd_schema.parse_scope_paths(present_raw)
            if is_gf:
                term.status(
                    "fail",
                    f"{rec.path.name}: existing Scope-Paths is 'grandfathered' and cannot be "
                    "mixed with real paths; replace it with `aw ipd scope set`.",
                )
                rc_final = 2
                continue
            if cerr:
                term.status(
                    "fail",
                    f"{rec.path.name}: existing Scope-Paths is malformed ({'; '.join(cerr)}); "
                    "repair it with `aw ipd scope set` before adding paths.",
                )
                rc_final = 2
                continue
            existing = list(dict.fromkeys(existing_parsed))

        added = [p for p in to_add if p not in existing]
        merged = existing + added
        if not added and not (
            not present_raw or _ipd_schema.is_todo_scope_placeholder(present_raw)
        ):
            term.status(
                "info",
                f"{rec.path.name}: Scope-Paths already declares {', '.join(to_add)}; no changes.",
            )
            continue

        rc = _write_scope_paths(
            args,
            repo_root,
            term,
            rec,
            merged,
            default_message=f"added Scope-Paths {', '.join(added or to_add)}",
        )
        if rc != 0:
            rc_final = rc
    return rc_final


def run_scope_remove_command(
    args: argparse.Namespace,
    repo_root: Path | None = None,
    term: Term | None = None,
) -> int:
    """`aw ipd scope remove <selector> <path...>` — drop paths from a plan's ``scope_paths`` list."""
    from agent_workflows.project_context import resolve_verb_repo_root

    if term is None:
        term = Term()
    if repo_root is None:
        repo_root = resolve_verb_repo_root(getattr(args, "dir", None))

    selector = getattr(args, "selector", None)
    if not selector:
        term.status("fail", "aw ipd scope remove: a plan selector is required.")
        return 2

    raw_paths = list(getattr(args, "paths", None) or [])
    wanted, err = _ipd_schema.canonical_scope_paths(raw_paths)
    if err is not None or wanted is None:
        term.status(
            "fail",
            f"aw ipd scope remove: invalid Scope-Paths value: {err}. "
            "Refusing before making changes.",
        )
        return 2
    if wanted == [_ipd_schema.SCOPE_PATHS_GRANDFATHERED]:
        term.status(
            "fail",
            "aw ipd scope remove: 'grandfathered' is a sentinel, not a removable path; "
            "use `aw ipd scope set <selector> <paths...>` to replace it. "
            "Refusing before making changes.",
        )
        return 2

    all_records = inventory_all_artifacts(repo_root)
    matches = match_selector(selector, all_records, repo_root, scoped_type="plans")
    if not matches:
        term.status("fail", f"No plans artifact matched '{selector}'.")
        return 2
    plan_matches = [m for m in matches if m.record_type == "plans"]
    if not plan_matches:
        term.status(
            "fail",
            f"Selector '{selector}' did not resolve to a plan; "
            "`aw ipd scope remove` only applies to IPDs.",
        )
        return 2

    if_present = bool(getattr(args, "if_present", False))
    rc_final = 0
    for rec in plan_matches:
        present_raw = read_scope_paths_value(_state_for_record(rec, repo_root))
        if not present_raw or _ipd_schema.is_todo_scope_placeholder(present_raw):
            term.status(
                "fail",
                f"{rec.path.name}: Scope-Paths has no declared paths to remove "
                "(set paths with `aw ipd scope set`).",
            )
            rc_final = 2
            continue
        existing_parsed, is_gf, cerr = _ipd_schema.parse_scope_paths(present_raw)
        if is_gf:
            term.status(
                "fail",
                f"{rec.path.name}: Scope-Paths is 'grandfathered'; replace it with "
                "`aw ipd scope set` instead of removing individual paths.",
            )
            rc_final = 2
            continue
        if cerr:
            term.status(
                "fail",
                f"{rec.path.name}: existing Scope-Paths is malformed ({'; '.join(cerr)}); "
                "repair it with `aw ipd scope set` before removing paths.",
            )
            rc_final = 2
            continue

        present = list(dict.fromkeys(existing_parsed))
        absent = [p for p in wanted if p not in present]
        if absent:
            names = ", ".join(absent)
            if if_present:
                term.status(
                    "info",
                    f"{rec.path.name}: path(s) not present, nothing to remove "
                    f"(--if-present): {names}",
                )
            else:
                term.status(
                    "fail",
                    f"{rec.path.name}: Scope-Paths does not declare {names}; "
                    "nothing removed. Pass --if-present to treat an absent path as a no-op.",
                )
                rc_final = 2
                continue

        remaining = [p for p in present if p not in wanted]
        if remaining == present:
            continue
        if not remaining:
            term.status(
                "fail",
                f"{rec.path.name}: removing {', '.join(wanted)} would leave Scope-Paths empty; "
                "declare at least one repo-relative path or replace via `aw ipd scope set`.",
            )
            rc_final = 2
            continue

        rc = _write_scope_paths(
            args,
            repo_root,
            term,
            rec,
            remaining,
            default_message=(
                f"removed Scope-Paths {', '.join(wanted)}; "
                f"remaining {', '.join(remaining)}"
            ),
        )
        if rc != 0:
            rc_final = rc
    return rc_final


def run_approve_command(
    args: argparse.Namespace,
    *,
    repo_root: Path | None = None,
    term: Term | None = None,
) -> int:
    """Top-level ``aw approve`` implementation (`cliverbs` Order 03 `28fod-toq58` E-02; spec `12com-duv52` R-16).

    Enforces TTY-vs-agent attestation BEFORE any write:
      - On an interactive TTY (not ``--agent``/``--json``), automatically sets ``args.by_human = True``
        while preserving every downstream guard (`plan_readiness.approval_refusals`, ``34pis-dup46``
        bulk-stale confirmation guard, and ``45tiw-wus51`` unreviewed-plan refusal).
      - On a non-interactive caller or ``--agent``/``--json``, requires BOTH ``--by-human`` AND a
        non-empty ``--message``, refusing with exit 2 and zero writes otherwise.

    Supports both positional targets (``aw approve <id6|setid> ...``) and selector-only calls
    (``aw approve -s reviewed --sid <set>``) across plans and specs, refusing bare calls and
    non-plan/non-spec records with exit 2.
    """
    if term is None:
        term = Term()

    from agent_workflows import artifact_meta as _am
    from agent_workflows import term as _term_mod
    from agent_workflows.project_context import resolve_verb_repo_root
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import CommandResult, select_output

    ctx = select_output(args)

    def _fail_cannot_run(msg: str) -> int:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="approve",
                status="cannot-run",
                exit_code=2,
                summary=msg,
                applied=False,
                complete=False,
            )
            return get_renderer(ctx).emit(res, ctx)
        print(msg, file=sys.stderr)
        return 2

    is_interactive = (
        _term_mod.stdin_is_interactive() and not ctx.is_agent and not ctx.is_json
    )
    if is_interactive:
        args.by_human = True
    else:
        has_by_human = bool(getattr(args, "by_human", False))
        has_message = bool((getattr(args, "message", None) or "").strip())
        if not (has_by_human and has_message):
            missing: list[str] = []
            if not has_by_human:
                missing.append("--by-human")
            if not has_message:
                missing.append('--message "<human instruction>"')
            return _fail_cannot_run(
                "aw approve: non-interactive or machine-mode approval requires "
                f"{' and '.join(missing)}. Pass --by-human --message \"<human instruction>\" "
                "to attest human approval."
            )

    try:
        selector_spec = _sel.parse_selector_namespace(args, dest_prefix="sel_")
    except ValueError as exc:
        return _fail_cannot_run(f"aw approve: {exc}")

    raw_targets = [
        str(t) for t in (getattr(args, "targets", None) or []) if str(t).strip()
    ]
    if not raw_targets and selector_spec.is_empty:
        return _fail_cannot_run(
            "aw approve: pass at least one target (`aw approve <id6|setid> ...`) "
            "or a selector flag (e.g. `aw approve -s reviewed --sid <set>`)."
        )

    allowed_types = frozenset(("plans", "specs"))
    disallowed_requested_types = sorted(selector_spec.types - allowed_types)
    if disallowed_requested_types:
        return _fail_cannot_run(
            "aw approve: only plans and specs can be approved; unsupported type filter: "
            f"{', '.join(disallowed_requested_types)}."
        )

    if repo_root is None:
        repo_root = resolve_verb_repo_root(getattr(args, "dir", None))

    if not raw_targets:
        with contextlib.ExitStack() as _scan_stack:
            _scan_stack.enter_context(_am.scan_once())
            _scan_stack.enter_context(_sel.scan_once())
            candidates = inventory_all_artifacts(
                repo_root, scoped_type="plans"
            ) + inventory_all_artifacts(repo_root, scoped_type="specs")
            sel_recs = _sel.selector_records(repo_root, [r.path for r in candidates])
            kept_recs = _sel.filter_records(
                sel_recs, selector_spec, repo_root=repo_root
            )
            kept_obj_ids = {id(r) for r in kept_recs}
            resolved_targets = [
                str(candidates[i].path)
                for i, r in enumerate(sel_recs)
                if id(r) in kept_obj_ids
            ]

        if not resolved_targets:
            msg = "no matching plans or specs after selector filters; nothing was written."
            if ctx.is_agent or ctx.is_json:
                res = CommandResult(
                    command="approve",
                    status="clean",
                    exit_code=0,
                    summary=msg,
                    applied=False,
                    complete=True,
                )
                return get_renderer(ctx).emit(res, ctx)
            term.status("info", f"aw approve: {msg}")
            return 0

        return run_set_command(
            ["approved", *resolved_targets],
            scoped_type=None,
            repo_root=repo_root,
            args=args,
            term=term,
        )

    # Positional targets: refuse any target that resolves to a non-plan/non-spec artifact
    # (such as a backlog item, prompt, research note, or release) with exit 2 before delegating.
    with contextlib.ExitStack() as _scan_stack:
        _scan_stack.enter_context(_am.scan_once())
        _scan_stack.enter_context(_sel.scan_once())
        all_records = inventory_all_artifacts(repo_root, scoped_type=None)
        matched_pos: list[ArtifactRecord] = []
        seen_paths: set[str] = set()
        for tok in raw_targets:
            for m in match_selector(tok, all_records, repo_root, scoped_type=None):
                rp_key = str(m.path.resolve())
                if rp_key not in seen_paths:
                    seen_paths.add(rp_key)
                    matched_pos.append(m)
        if not selector_spec.is_empty and matched_pos:
            sel_recs = _sel.selector_records(repo_root, [r.path for r in matched_pos])
            kept_recs = _sel.filter_records(
                sel_recs, selector_spec, repo_root=repo_root
            )
            kept_obj_ids = {id(r) for r in kept_recs}
            matched_pos = [
                matched_pos[i] for i, r in enumerate(sel_recs) if id(r) in kept_obj_ids
            ]
        non_approvable = [m for m in matched_pos if m.record_type not in allowed_types]
        if non_approvable:
            sample = ", ".join(
                f"{m.id6 or m.path.name} ({m.record_type})" for m in non_approvable
            )
            return _fail_cannot_run(
                f"aw approve: only plans and specs can be approved; cannot approve {sample}."
            )

    return run_set_command(
        ["approved", *raw_targets],
        scoped_type=None,
        repo_root=repo_root,
        args=args,
        term=term,
    )
