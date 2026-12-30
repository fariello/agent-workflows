"""Research state lifecycle + monthly archival shards (Set research-org, Order 05).

Implements the four-state lifecycle (todo/active/reference/archive) and the monthly `YYYYMM`
cold shards for reference and archive, with DELIBERATE, tool-invoked archival verbs (never a
background or index-time side effect, spec 4.10):

* a ``status`` transition helper that sets frontmatter ``status`` AND moves the file to the matching
  location (hot root for todo/active; ``reference/YYYYMM/`` or ``archive/YYYYMM/`` for the
  cold states) as an atomic tracked rename, reusing Order 04's reference-updater on move.
* ``aw archive <set-id|doc-id>``: deep-shelve target(s), preview then ``--apply``.
* bare ``aw archive``: a sweep of candidates that are BOTH older than the age threshold AND uncited, with a
  per-item accept/override (reference vs archive) before applying, recording the resulting status.
* a miscategorization flag: a doc in ``archive/`` that IS cited (via ``consumed-by`` or Order 04's
  detector) is reported ("should be reference?").
* no INDEX file is written after an archival move: the SQLite metadata cache replaced the generated
  ``INDEX.{json,md}`` views (spec 45xew-rij49 4.5).

Consumes Order 01 (contract), Order 03 (doc scan) and Order 04 (reference-updater + detector).
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional, Tuple

from agent_workflows import artifact_core as _core
from agent_workflows import artifact_meta
from agent_workflows import artifact_rename as _rename
from agent_workflows import attention_contract
from agent_workflows import research_contract as R
from agent_workflows import research_index as RI
from agent_workflows import research_refs as RF


class Move(NamedTuple):
    """A planned status transition + file move for one doc."""

    id6: str
    old_path: Path
    new_path: Path
    new_status: str
    new_outcome: Optional[str] = None
    new_consumed_by: Optional[Tuple[str, ...]] = None


def _shard_subpath(status: str, created: str) -> Optional[str]:
    """Return the shard subpath for a cold status, or None for hot states (which live at root)."""

    if status == "reference":
        return f"{R.REFERENCE_DIR}/{R.shard_for_date(created)}"
    if status == "archive":
        return f"{R.ARCHIVE_DIR}/{R.shard_for_date(created)}"
    return None


def _target_path(research_root: Path, filename: str, status: str, created: str) -> Path:
    sub = _shard_subpath(status, created)
    if sub is None:
        return research_root / filename
    return research_root / sub / filename


def _all_docs(
    research_root: Path,
) -> List[Tuple[Path, R.ResearchName, Dict[str, object]]]:
    """Return (path, parsed-name, metadata) for every conformant research doc via ``artifact_meta``."""

    out = []
    if not research_root.is_dir():
        return out
    states = RI._cached_research_states(research_root, include_fields=True)
    md_paths: List[Path] = []
    for dirpath, dirnames, filenames in os.walk(research_root, followlinks=False):
        dir_p = Path(dirpath)
        kept_dirs: List[str] = []
        for d in dirnames:
            if d.endswith(R.COMPANION_SUFFIX):
                stem = d[: -len(R.COMPANION_SUFFIX)]
                parsed_dir, _ = R.parse_name(stem + ".md")
                if parsed_dir is not None and not os.path.islink(dir_p / d):
                    continue
            kept_dirs.append(d)
        dirnames[:] = kept_dirs
        for fname in filenames:
            if fname.endswith(".md"):
                md_paths.append(dir_p / fname)
    md_paths.sort()
    for p in md_paths:
        if p.name == "README.md":
            continue
        if R.companion_owner_stem(p, research_root) is not None:
            continue
        parsed, _err = R.parse_name(p.name)
        if parsed is None:
            continue
        fm = RI._state_to_frontmatter(
            states.get(p.resolve()), p.read_text(encoding="utf-8"), parsed=parsed
        )
        if fm is None:
            continue
        out.append((p, parsed, fm))
    return out


def _parse_valid_order(order_val: object) -> Optional[int]:
    """Return integer order in [0, 999] when valid, else None (rejects booleans and floats)."""
    if order_val is None or isinstance(order_val, bool):
        return None
    if isinstance(order_val, int):
        order_int = order_val
    elif isinstance(order_val, str) and order_val.strip().isdigit():
        order_int = int(order_val.strip())
    else:
        return None
    return order_int if 0 <= order_int <= 999 else None


def _log_backed_research_state(
    repo_root: Path,
    research_root: Path,
    path: Path,
) -> Tuple[Optional[artifact_meta.State], Optional[str]]:
    """Return validated log-backed ``artifact_meta.State`` for ``path`` inside ``research_root``.

    Accepts only regular non-README, non-companion files inside ``research_root`` backed by a
    metadata log under ``<records_root>/meta/<id6>.jsonl`` whose state has ``type == 'research'``,
    valid non-empty ``id6``, ``set``, ``research_kind``, integer ``order`` in ``0..999``, and a
    stored ``path`` resolving via ``artifact_meta.source_path`` to ``path.resolve()``.
    """
    if not path.is_file() or path.name == "README.md":
        return None, "not a research record file"
    if R.companion_owner_stem(path, research_root) is not None:
        return None, "companion file is not a research record"
    rroot_resolved = research_root.resolve()
    p_resolved = path.resolve()
    try:
        p_resolved.relative_to(rroot_resolved)
    except ValueError:
        return None, "path lies outside research root"
    if p_resolved == rroot_resolved:
        return None, "path resolves to research root"

    try:
        meta_id6 = artifact_meta.file_id6(path)
    except (ValueError, OSError) as exc:
        return None, str(exc)

    meta_ctx, records_root, scan_repo = RI._meta_context_for_research_root(
        research_root, repo_root=repo_root
    )
    log_path = records_root / "meta" / f"{meta_id6}.jsonl"
    if not log_path.is_file():
        return None, f"no metadata log for '{meta_id6}'"

    try:
        with artifact_meta.scan_once(), artifact_meta.ephemeral_if_uninitialized():
            st = artifact_meta.read(meta_id6, project_context=meta_ctx)
    except Exception as exc:
        return None, str(exc)

    if st.type != "research":
        return None, f"artifact '{meta_id6}' has type '{st.type}', expected 'research'"
    if not isinstance(st.id6, str) or not _core.is_valid_artifact_id(st.id6):
        return None, f"artifact '{meta_id6}' has invalid id6"
    if not st.path:
        return None, f"artifact '{meta_id6}' has no stored path"
    try:
        stored_resolved = artifact_meta.source_path(
            st.path, records_root, scan_repo or repo_root
        ).resolve()
    except (ValueError, OSError) as exc:
        return None, str(exc)
    if stored_resolved != p_resolved:
        return (
            None,
            f"metadata log for '{meta_id6}' points to '{st.path}', not '{path.name}'",
        )

    fields = st.fields or {}
    set_val = fields.get("set")
    if not isinstance(set_val, str) or not R.kebab(set_val):
        return None, f"artifact '{meta_id6}' is missing valid 'set' metadata"
    kind_val = fields.get("research_kind")
    if not isinstance(kind_val, str) or not kind_val.strip():
        return None, f"artifact '{meta_id6}' is missing valid 'research_kind' metadata"
    if _parse_valid_order(fields.get("order")) is None:
        return None, f"artifact '{meta_id6}' is missing valid integer 'order' metadata"

    return st, None


def _resolve_research_for_mutation(
    repo_root: Path,
    research_root: Path,
    selector: str,
    *,
    force: bool = False,
    allow_name_invalid: bool = False,
) -> Tuple[List[Path], Optional[str]]:
    """One confined research resolver denying MATCH_PATH and confining to research_root (IPD 27ger-tiy64 E-04)."""
    from agent_workflows import selectors

    paths, err = selectors.resolve_for_mutation(
        repo_root,
        "research",
        selector,
        force=force,
        deny=frozenset({selectors.MATCH_PATH}),
    )
    if err is not None:
        return list(paths), err

    # Confinement: DROP any resolved path not under research_root and any whose R.parse_name(p.name) does not parse
    # (unless allow_name_invalid=True and the file has a validated log-backed research state pointing to p).
    confined: List[Path] = []
    rroot_resolved = research_root.resolve()
    for p in paths:
        try:
            p.resolve().relative_to(rroot_resolved)
        except ValueError:
            continue
        parsed, _ = R.parse_name(p.name)
        if parsed is None:
            if not allow_name_invalid:
                continue
            st, _st_err = _log_backed_research_state(repo_root, research_root, p)
            if st is None:
                continue
        confined.append(p)

    if paths and not confined:
        return (
            [],
            f"selector '{selector}' matched no research files within the research root",
        )
    return confined, None


def _resolve_one_research(
    repo_root: Path,
    research_root: Path,
    selector: str,
    *,
    verb: str = "rename/group",
    allow_name_invalid: bool = False,
) -> Tuple[Optional[Path], Optional[str]]:
    """Resolve exactly one research document for a mutating verb, or return an error (IPD 27ger-tiy64 E-04)."""
    if research_root.is_dir() and _core.is_valid_artifact_id(selector):
        _meta_ctx, records_root, scan_repo = RI._meta_context_for_research_root(
            research_root, repo_root=repo_root
        )
        log_path = records_root / "meta" / f"{selector}.jsonl"
        if log_path.is_file():
            try:
                lines = log_path.read_text(encoding="utf-8").splitlines(keepends=True)
                st, _, _, _ = artifact_meta.replay(
                    selector, "research", lines, records_root=records_root
                )
                if st.type == "research" and isinstance(st.path, str) and bool(st.path):
                    cand = artifact_meta.source_path(st.path, records_root, scan_repo)
                    if cand.is_file():
                        cand_res = cand.resolve()
                        rroot_res = research_root.resolve()
                        if cand_res != rroot_res:
                            rel = cand_res.relative_to(rroot_res)
                            cand_path = research_root / rel
                            if (
                                cand_path.name != "README.md"
                                and R.companion_owner_stem(cand_path, research_root)
                                is None
                            ):
                                parsed, _ = R.parse_name(cand_path.name)
                                if parsed is not None and parsed.id6 == selector:
                                    return cand_path, None
            except (OSError, ValueError):
                pass
    paths, err = _resolve_research_for_mutation(
        repo_root,
        research_root,
        selector,
        force=False,
        allow_name_invalid=allow_name_invalid,
    )
    if err is not None:
        return None, err
    if not paths:
        return None, f"no research doc matches '{selector}'"
    if len(paths) > 1:
        return (
            None,
            f"selector '{selector}' matched {len(paths)} research files; {verb} target one document per token",
        )
    return paths[0], None


def plan_transition_for_path(
    research_root: Path,
    path: Path,
    new_status: str,
    *,
    state: Optional[artifact_meta.State] = None,
    fm: Optional[Dict[str, object]] = None,
) -> Tuple[Optional[Move], Optional[str]]:
    """Plan a status transition + move for a document at ``path``. No writing."""
    if new_status not in R.STATUSES:
        return None, f"status must be one of {sorted(R.STATUSES)}"
    parsed, _err = R.parse_name(path.name)
    if parsed is None:
        return None, f"file '{path.name}' is not a conformant research document"
    if fm is None:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            return None, f"cannot read {path.name}: {exc}"
        if state is not None:
            fm = RI._state_to_frontmatter(state, text, parsed=parsed)
        else:
            states = RI._cached_research_states(research_root, include_fields=True)
            fm = RI._state_to_frontmatter(
                states.get(path.resolve()), text, parsed=parsed
            )
    if fm is None:
        return None, f"file '{path.name}' carries no valid YAML front matter"
    if parsed.kind == "research-prompt" and new_status in R.HOT_STATUSES:
        return (
            None,
            "a research-prompt carries no hot status; its pipeline position is derived",
        )
    created = str(fm.get("created") or parsed.date)
    new_path = _target_path(research_root, path.name, new_status, created)
    return Move(parsed.id6, path, new_path, new_status), None


def plan_transition(
    research_root: Path, id6: str, new_status: str
) -> Tuple[Optional[Move], Optional[str]]:
    """Plan a status transition + move for one doc (keeping id6). No writing."""
    if new_status not in R.STATUSES:
        return None, f"status must be one of {sorted(R.STATUSES)}"
    if research_root.is_dir() and _core.is_valid_artifact_id(id6):
        _meta_ctx, records_root, scan_repo = RI._meta_context_for_research_root(
            research_root
        )
        log_path = records_root / "meta" / f"{id6}.jsonl"
        if log_path.is_file():
            try:
                lines = log_path.read_text(encoding="utf-8").splitlines(keepends=True)
                st, _, _, _ = artifact_meta.replay(
                    id6, "research", lines, records_root=records_root
                )
                if st.type == "research" and isinstance(st.path, str) and bool(st.path):
                    cand = artifact_meta.source_path(st.path, records_root, scan_repo)
                    if cand.is_file():
                        cand_res = cand.resolve()
                        rroot_res = research_root.resolve()
                        if cand_res != rroot_res:
                            rel = cand_res.relative_to(rroot_res)
                            cand_path = research_root / rel
                            if (
                                cand_path.name != "README.md"
                                and R.companion_owner_stem(cand_path, research_root)
                                is None
                            ):
                                parsed, _ = R.parse_name(cand_path.name)
                                if parsed is not None and parsed.id6 == id6:
                                    return plan_transition_for_path(
                                        research_root, cand_path, new_status, state=st
                                    )
            except (OSError, ValueError):
                pass
    match: Optional[Path] = None
    match_fm: Optional[Dict[str, object]] = None
    for p, parsed, fm in _all_docs(research_root):
        if parsed.id6 == id6:
            match = p
            match_fm = fm
            break
    if match is None:
        return None, f"no research file has id6 '{id6}'"
    return plan_transition_for_path(research_root, match, new_status, fm=match_fm)


def _collect_all_citations(repo_root: Path, research_root: Path) -> set[str]:
    cited_ids: set[str] = set()
    for f in RF.iter_scan_files(repo_root):
        try:
            f.relative_to(research_root)
            continue
        except ValueError:
            pass
        try:
            text = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for cid in R.iter_id6_citations(text):
            cited_ids.add(cid)
    return cited_ids


def _is_cited(
    repo_root: Path,
    research_root: Path,
    id6: str,
    fm: Dict[str, object],
    all_cited: Optional[set[str]] = None,
) -> bool:
    """True if the doc is cited: a non-empty frontmatter consumed-by, or a resolving citation."""

    consumed = fm.get("consumed-by")
    if isinstance(consumed, list) and consumed:
        return True
    if all_cited is not None:
        return id6 in all_cited
    # A citation elsewhere whose id resolves to this doc.
    for f in RF.iter_scan_files(repo_root):
        try:
            f.relative_to(research_root)
            continue  # skip research files themselves
        except ValueError:
            pass
        try:
            text = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if id6 in R.iter_id6_citations(text):
            return True
    return False


def find_miscategorized(repo_root: Path, research_root: Path) -> List[str]:
    """Return id6s of docs currently in ``archive/`` that ARE cited (should be reference?)."""

    flagged = []
    all_cited = _collect_all_citations(repo_root, research_root)
    for p, parsed, fm in _all_docs(research_root):
        if str(fm.get("status")) == "archive":
            if _is_cited(repo_root, research_root, parsed.id6, fm, all_cited=all_cited):
                flagged.append(parsed.id6)
    return flagged


def _age_days(created: str, today: Optional[date] = None) -> float:
    t = today or date.today()
    try:
        d = datetime.strptime(created, "%Y%m%d").date()
    except ValueError:
        try:
            d = datetime.strptime(created, "%Y-%m-%d").date()
        except ValueError:
            return 0.0
    return float((t - d).days)


def sweep_candidates(
    repo_root: Path,
    research_root: Path,
    older_than_days: float = 14.0,
    today: Optional[date] = None,
) -> List[str]:
    """Return id6s eligible for the sweep: aged (>= older_than_days) AND uncited, keeping sets together."""

    all_docs = _all_docs(research_root)
    if not all_docs:
        return []

    all_cited = _collect_all_citations(repo_root, research_root)

    # Group all docs by set_id (or singleton key)
    sets: Dict[str, List[Tuple[Path, R.ResearchName, Dict[str, object]]]] = {}
    for p, parsed, fm in all_docs:
        set_id = parsed.set_id or str(fm.get("set", "")).strip() or None
        key = f"set:{set_id}" if set_id else f"doc:{parsed.id6}"
        sets.setdefault(key, []).append((p, parsed, fm))

    out: List[str] = []
    for key, members in sets.items():
        # Compute ages for all members of the set
        member_ages: List[float] = []
        for p, parsed, fm in members:
            created = str(fm.get("created", parsed.date))
            try:
                member_ages.append(_age_days(created, today))
            except Exception:
                member_ages.append(0.0)

        # Set is only eligible if its newest member is at least older_than_days
        if not member_ages or min(member_ages) < older_than_days:
            continue

        # Include un-archived and uncited members of this eligible set
        for p, parsed, fm in members:
            status = str(fm.get("status", ""))
            # If already in archive with archive status, it is already archived
            if status == "archive" and R.ARCHIVE_DIR in p.parts:
                continue
            if not _is_cited(
                repo_root, research_root, parsed.id6, fm, all_cited=all_cited
            ):
                out.append(parsed.id6)

    return out


# --------------------------------------------------------------------------------------
# Applying a move (frontmatter status + tracked git mv + reference update)
# --------------------------------------------------------------------------------------


def apply_moves(repo_root: Path, research_root: Path, moves: List[Move]) -> List[str]:
    """Apply archival moves; RETURN the repo-relative touched paths (the moved files) for the
    self-commit offer (selfcommit 48puy-fir16 E-02). The caller drives the offer."""
    """Apply status transitions: rewrite status, git mv into the shard, update references."""

    # Pre-validate every planned move BEFORE the first artifact_meta.append write so a
    # validation failure never leaves mutated status on disk (80cix-juv94 E-01).
    rroot_res = research_root.resolve()

    def _check_contained(p: Path, label: str) -> Path:
        res = p.resolve()
        try:
            res.relative_to(rroot_res)
        except ValueError as exc:
            raise RuntimeError(
                f"{label} {p} escapes research tree {research_root}"
            ) from exc
        if res == rroot_res:
            raise RuntimeError(f"{label} {p} resolves to research root {research_root}")
        return res

    seen_dests: set[Path] = set()
    for m in moves:
        if not m.old_path.is_file():
            raise RuntimeError(f"source research file does not exist: {m.old_path}")
        old_res = _check_contained(m.old_path, "source research path")
        new_res = _check_contained(m.new_path, "destination research path")
        if new_res != old_res and m.new_path.exists():
            raise RuntimeError(
                f"destination research file already exists: {m.new_path}"
            )
        if new_res in seen_dests:
            raise RuntimeError(f"duplicate destination research path: {m.new_path}")
        seen_dests.add(new_res)
        comp = R.companion_dir_for(m.old_path)
        if comp.is_dir():
            old_comp_res = _check_contained(comp, "source companion directory")
            comp_dst = R.companion_dir_for(m.new_path)
            new_comp_res = _check_contained(comp_dst, "destination companion directory")
            if comp_dst.exists() and new_comp_res != old_comp_res:
                raise RuntimeError(
                    f"destination companion directory already exists: {comp_dst}"
                )
        if m.new_outcome is not None and m.new_outcome not in R.OUTCOMES:
            raise RuntimeError(
                f"invalid outcome '{m.new_outcome}' for {m.id6}: "
                f"must be one of {sorted(R.OUTCOMES)}"
            )
        if m.new_consumed_by is not None:
            for c in m.new_consumed_by:
                if not isinstance(c, str) or not c.strip():
                    raise RuntimeError(
                        f"invalid consumed-by entry for {m.id6}: "
                        "entries must be non-blank strings"
                    )
                c_err = attention_contract.refuse_unsafe_descriptive(
                    "aw research promote", f"--consumed-by token '{c}'", c
                )
                if c_err:
                    raise RuntimeError(c_err)
        if (
            m.new_outcome == "adopted"
            and m.new_consumed_by is not None
            and len(m.new_consumed_by) == 0
        ):
            raise RuntimeError(
                f"invalid triage move for {m.id6}: "
                "outcome 'adopted' requires a non-empty consumed-by"
            )

    renames: Dict[str, str] = {}
    touched: List[str] = []
    meta_ctx = artifact_meta.legacy_context(repo_root)
    meta_records = Path(meta_ctx.logical_roots["records"])
    scan_repo = artifact_meta._scan_repo_root(meta_ctx, meta_records)
    for m in moves:
        # Read current status from artifact_meta before rewriting status at the old path.
        meta_id6 = artifact_meta.file_id6(m.old_path, m.id6 or None)
        log_path = meta_records / "meta" / f"{meta_id6}.jsonl"
        st: Optional[artifact_meta.State] = None
        if _core.is_valid_artifact_id(meta_id6) and log_path.is_file():
            try:
                lines = log_path.read_text(encoding="utf-8").splitlines(keepends=True)
                cand_st, _, _, _ = artifact_meta.replay(
                    meta_id6, "research", lines, records_root=meta_records
                )
                if (
                    cand_st.type == "research"
                    and isinstance(cand_st.path, str)
                    and bool(cand_st.path)
                    and artifact_meta.source_path(
                        cand_st.path, meta_records, scan_repo
                    ).resolve()
                    == m.old_path.resolve()
                ):
                    st = cand_st
            except (OSError, ValueError):
                st = None
        if st is not None:
            raw_status = (
                st.legacy_raw_status
                if (st.created_at is None and st.legacy_raw_status is not None)
                else st.status
            )
        else:
            rt = artifact_meta.read_text(
                m.old_path.read_text(encoding="utf-8"), record_type="research"
            )
            raw_status = (
                rt.legacy_raw_status if rt.legacy_raw_status is not None else rt.status
            )
        current_status = str(raw_status).strip() if raw_status is not None else ""
        event: Dict[str, object] = {"op": "transition", "to": m.new_status}
        if current_status:
            event["from"] = current_status
        # Spec 4.3: the move is the `transition` event's `path`; `append` writes the log and the
        # in-file mirror, then moves the file as a tracked rename.
        event["path"] = artifact_meta.stored_path(m.new_path, meta_records, repo_root)
        events: List[Dict[str, object]] = [event]
        set_fields: Dict[str, object] = {}
        if m.new_outcome is not None:
            set_fields["outcome"] = m.new_outcome
        if m.new_consumed_by is not None:
            set_fields["consumed_by"] = list(m.new_consumed_by)
        if set_fields:
            events.append({"op": "set", "fields": set_fields})
        res = artifact_meta.append(
            meta_id6,
            events,
            project_context=meta_ctx,
            actor={"tool": "aw research"},
        )
        if not res.get("committed") or res.get("warning"):
            raise RuntimeError(
                str(
                    res.get("error")
                    or res.get("warning")
                    or f"{m.old_path}: the metadata write failed"
                )
            )
        src_rel = _core.repo_relative_posix(m.old_path, repo_root)
        dst_rel = _core.repo_relative_posix(m.new_path, repo_root)
        log_rel = _core.repo_relative_posix(log_path, repo_root)
        touched.append(log_rel)
        # Move companion directory if present and the file actually relocated (E-05).
        path_changed = (
            m.old_path != m.new_path and m.old_path.resolve() != m.new_path.resolve()
        )
        comp = R.companion_dir_for(m.old_path)
        if comp.is_dir() and path_changed:
            comp_dst = R.companion_dir_for(m.new_path)
            src_comp_rel = _core.repo_relative_posix(comp, repo_root)
            dst_comp_rel = _core.repo_relative_posix(comp_dst, repo_root)
            mv_src_comp, mv_dst_comp = _rename.git_mv_args(repo_root, comp, comp_dst)
            RF._git_mv(repo_root, mv_src_comp, mv_dst_comp)
            for f in comp_dst.rglob("*"):
                if f.is_file():
                    sub = f.relative_to(comp_dst).as_posix()
                    touched.append(f"{src_comp_rel}/{sub}")
                    touched.append(f"{dst_comp_rel}/{sub}")
        # The basename is unchanged by an archival move (only the directory changes), so
        # name-based references do not need rewriting; but if a full-path cite exists it is caught
        # by the dangling detector. Record for completeness.
        renames[m.old_path.name] = m.new_path.name
        touched.append(src_rel)
        touched.append(dst_rel)
    # No INDEX file is written after the moves (spec 45xew-rij49 4.5); the caller commits this list
    # verbatim.
    seen: dict = {}
    for t in touched:
        seen.setdefault(t, None)
    return list(seen.keys())


# --------------------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------------------


def _read_roots(args: argparse.Namespace) -> Tuple[Path, Path]:
    """Resolve repo root and research root for read-class research archive verbs (`run_check_miscategorized`).

    Refuses a non-surveyable root to prevent false clean claims over an unsurveyed
    tree (anti-greenwashing invariant).
    """
    from agent_workflows.project_context import resolve_verb_repo_root

    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    # Layout-aware (IPD awretrofit Order 01): shared research-root resolution.
    return repo_root, R.resolve_research_root(repo_root)


def _write_roots(args: argparse.Namespace) -> Tuple[Path, Path]:
    """Resolve repo root and research root for write-class research archive verbs (`run_archive`, `run_promote`).

    Deliberately does not refuse a non-project `--dir`: honors verbatim so the write
    operation fails loudly and locally at a readable path without touching the real
    records tree (see `resolve_verb_repo_root` docstring and IPD 85vey-miw13 OQ-01).
    """
    from agent_workflows.project_context import resolve_verb_repo_root

    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    # Layout-aware (IPD awretrofit Order 01): shared research-root resolution.
    return repo_root, R.resolve_research_root(repo_root)


def run_archive(args: argparse.Namespace) -> int:
    """`aw archive [<set-id|doc-id>]`: targeted deep-shelve, or a bare aged sweep."""
    from agent_workflows import selectors as _sel
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import CommandResult, NextAction, select_output

    ctx = select_output(args)
    is_agent_or_json = ctx.is_agent or ctx.is_json

    try:
        selector_spec = _sel.parse_selector_namespace(args, dest_prefix="sel_")
    except ValueError as exc:
        err_msg = str(exc)
        if is_agent_or_json:
            res = CommandResult(
                status="cannot-run",
                summary=err_msg,
                command="archive",
                exit_code=2,
                verified=False,
                complete=False,
            )
            return get_renderer(ctx).emit(res, ctx)
        from agent_workflows.term import Term

        Term().status("fail", f"aw archive: {err_msg}")
        return 2

    repo_root, research_root = _write_roots(args)
    target = getattr(args, "target", None)
    apply = getattr(args, "apply", False)
    raw_age = getattr(args, "age", None)

    if target:
        # Targeted: archive documents matching selector (id6, set-id, status with --force, etc.)
        force = bool(getattr(args, "force", False))
        paths, err = _resolve_research_for_mutation(
            repo_root, research_root, target, force=force
        )
        if err:
            if err.startswith("no research artifact matched"):
                if is_agent_or_json:
                    res = CommandResult(
                        status="clean",
                        summary=f"no research doc or set matches '{target}'",
                        command="archive",
                        applied=False,
                        complete=True,
                        next_actions=[
                            NextAction(
                                command="aw research find",
                                description="find research docs",
                            )
                        ],
                    )
                    return get_renderer(ctx).emit(res, ctx)
                from agent_workflows.term import Term
                from agent_workflows.result_types import NextAction

                Term().empty_result(
                    summary=f"no research doc or set matches '{target}'",
                    filters={"target": target},
                    next_action=NextAction(
                        command="aw research find", description="find research docs"
                    ),
                )
                return 0
            if is_agent_or_json:
                res = CommandResult(
                    status="cannot-run",
                    summary=err,
                    command="archive",
                    exit_code=2,
                    verified=False,
                    complete=False,
                )
                return get_renderer(ctx).emit(res, ctx)
            print(f"error: {err}")
            return 2

        if paths and not selector_spec.is_empty:
            recs = _sel.selector_records(repo_root, paths)
            kept = _sel.filter_records(recs, selector_spec, repo_root=repo_root)
            paths = [r.source_path for r in kept if r.source_path is not None]

        if not paths:
            if is_agent_or_json:
                res = CommandResult(
                    status="clean",
                    summary=f"no research doc or set matches '{target}'",
                    command="archive",
                    applied=False,
                    complete=True,
                    next_actions=[
                        NextAction(
                            command="aw research find", description="find research docs"
                        )
                    ],
                )
                return get_renderer(ctx).emit(res, ctx)
            from agent_workflows.term import Term
            from agent_workflows.result_types import NextAction

            Term().empty_result(
                summary=f"no research doc or set matches '{target}'",
                filters={"target": target},
                next_action=NextAction(
                    command="aw research find", description="find research docs"
                ),
            )
            return 0

        moves: List[Move] = []
        already_archived: List[Path] = []
        for p in paths:
            mv, err = plan_transition_for_path(research_root, p, "archive")
            if err:
                if is_agent_or_json:
                    res = CommandResult(
                        status="cannot-run",
                        summary=err,
                        command="archive",
                        exit_code=2,
                        verified=False,
                        complete=False,
                    )
                    return get_renderer(ctx).emit(res, ctx)
                print(f"error: {err}")
                return 2
            if mv.old_path.resolve() == mv.new_path.resolve():
                already_archived.append(p)
                continue
            moves.append(mv)

        if not moves and not already_archived:
            if is_agent_or_json:
                res = CommandResult(
                    status="clean",
                    summary=f"no research doc or set matches '{target}'",
                    command="archive",
                    applied=False,
                    complete=True,
                    next_actions=[
                        NextAction(
                            command="aw research find", description="find research docs"
                        )
                    ],
                )
                return get_renderer(ctx).emit(res, ctx)
            from agent_workflows.term import Term
            from agent_workflows.result_types import NextAction

            Term().empty_result(
                summary=f"no research doc or set matches '{target}'",
                filters={"target": target},
                next_action=NextAction(
                    command="aw research find", description="find research docs"
                ),
            )
            return 0

        if not apply:
            if is_agent_or_json:
                preview_moves = []
                for m in moves:
                    entry = {
                        "id6": m.id6,
                        "source": m.old_path.relative_to(research_root).as_posix(),
                        "destination": m.new_path.relative_to(research_root).as_posix(),
                    }
                    comp = R.companion_dir_for(m.old_path)
                    if comp.is_dir():
                        comp_dst = R.companion_dir_for(m.new_path)
                        entry["companion"] = {
                            "source": comp.relative_to(research_root).as_posix(),
                            "destination": comp_dst.relative_to(
                                research_root
                            ).as_posix(),
                        }
                    preview_moves.append(entry)
                res = CommandResult(
                    status="preview",
                    summary=f"{len(moves)} doc(s) to archive",
                    command="archive",
                    applied=False,
                    complete=False,
                    next_actions=[
                        NextAction(
                            command=f"aw archive {target} --apply",
                            description="apply archive moves",
                        )
                    ],
                    data={"moves": preview_moves},
                )
                return get_renderer(ctx).emit(res, ctx)
            for m in moves:
                print(
                    f"--- would archive {m.old_path.name} -> {m.new_path.parent.name}/ ---"
                )
                comp = R.companion_dir_for(m.old_path)
                if comp.is_dir():
                    comp_dst = R.companion_dir_for(m.new_path)
                    print(
                        f"--- would archive {comp.name} -> {comp_dst.parent.name}/ ---"
                    )
            if already_archived:
                print(
                    f"note: {len(already_archived)} document(s) already in archive shelf"
                )
            return 0
        try:
            touched = apply_moves(repo_root, research_root, moves)
        except RuntimeError as e:
            if is_agent_or_json:
                res = CommandResult(
                    status="cannot-run",
                    summary=str(e),
                    command="archive",
                    exit_code=2,
                    verified=False,
                    complete=False,
                )
                return get_renderer(ctx).emit(res, ctx)
            print(f"error: {e}")
            return 2
        if is_agent_or_json:
            res = CommandResult(
                status="ok",
                summary=f"archived {len(moves)} doc(s)",
                command="archive",
                applied=True,
                complete=True,
            )
            _offer_archive_commit(args, repo_root, touched)
            return get_renderer(ctx).emit(res, ctx)
        for m in moves:
            print(
                f"archived {m.id6} -> {m.new_path.relative_to(research_root).as_posix()}"
            )
        _offer_archive_commit(args, repo_root, touched)
        return 0

    # Bare sweep: parse age duration and find candidates keeping sets together
    from agent_workflows.duration import parse_age_duration

    try:
        older_than_days = parse_age_duration(raw_age, default_days=14.0)
    except ValueError as e:
        if is_agent_or_json:
            res = CommandResult(
                status="cannot-run",
                summary=str(e),
                command="archive",
                exit_code=2,
                verified=False,
                complete=False,
            )
            return get_renderer(ctx).emit(res, ctx)
        print(f"error: {e}")
        return 2

    candidates = sweep_candidates(
        repo_root, research_root, older_than_days=older_than_days
    )
    if candidates and not selector_spec.is_empty:
        id_to_path = {parsed.id6: p for p, parsed, _fm in _all_docs(research_root)}
        cand_pairs = [(cid, id_to_path[cid]) for cid in candidates if cid in id_to_path]
        if cand_pairs:
            recs = _sel.selector_records(repo_root, [p for _, p in cand_pairs])
            kept = _sel.filter_records(recs, selector_spec, repo_root=repo_root)
            kept_obj_ids = {id(r) for r in kept}
            candidates = [
                cand_pairs[i][0] for i, r in enumerate(recs) if id(r) in kept_obj_ids
            ]
        else:
            candidates = []
    if not candidates:
        if is_agent_or_json:
            res = CommandResult(
                status="clean",
                summary="no aged candidates to sweep",
                command="archive",
                applied=False,
                complete=True,
            )
            return get_renderer(ctx).emit(res, ctx)
        print("no aged candidates to sweep")
        return 0
    age_label = str(raw_age) if raw_age else "14d"
    if not apply:
        if is_agent_or_json:
            res = CommandResult(
                status="preview",
                summary=f"Sweep candidates (aged >= {age_label}, keeping sets together; default classification = archive)",
                command="archive",
                applied=False,
                complete=False,
                next_actions=[
                    NextAction(
                        command="aw archive --apply",
                        description="apply archive sweep moves",
                    )
                ],
                data={"candidates": candidates},
            )
            return get_renderer(ctx).emit(res, ctx)
        print(
            f"Sweep candidates (aged >= {age_label}, keeping sets together; default classification = archive):"
        )
        for id6 in candidates:
            print(f"  {id6} -> archive (override to 'reference' with --keep {id6})")
        print(
            "preview only; re-run with --apply to move (and --keep <id6> to send to reference)"
        )
        return 0
    keep = set(getattr(args, "keep", None) or [])
    moves = []
    for id6 in candidates:
        new_status = "reference" if id6 in keep else "archive"
        mv, err = plan_transition(research_root, id6, new_status)
        if err:
            if is_agent_or_json:
                res = CommandResult(
                    status="cannot-run",
                    summary=err,
                    command="archive",
                    exit_code=2,
                    verified=False,
                    complete=False,
                )
                return get_renderer(ctx).emit(res, ctx)
            print(f"error: {err}")
            return 2
        moves.append(mv)
    try:
        touched = apply_moves(repo_root, research_root, moves)
    except RuntimeError as e:
        if is_agent_or_json:
            res = CommandResult(
                status="cannot-run",
                summary=str(e),
                command="archive",
                exit_code=2,
                verified=False,
                complete=False,
            )
            return get_renderer(ctx).emit(res, ctx)
        print(f"error: {e}")
        return 2
    if is_agent_or_json:
        res = CommandResult(
            status="ok",
            summary=f"archived {len(moves)} doc(s)",
            command="archive",
            applied=True,
            complete=True,
        )
        _offer_archive_commit(args, repo_root, touched)
        return get_renderer(ctx).emit(res, ctx)
    for m in moves:
        print(
            f"{m.new_status}: {m.id6} -> {m.new_path.relative_to(research_root).as_posix()}"
        )
    _offer_archive_commit(args, repo_root, touched)
    return 0


def _offer_archive_commit(
    args: argparse.Namespace, repo_root: Path, touched: List[str]
) -> None:
    """selfcommit 48puy-fir16 E-02: offer to path-scoped-commit exactly the archived moves (no INDEX
    file is written or committed; spec 45xew-rij49 4.5). Delegates to ``cli._offer_records_commit``
    so archive and rename/group self-commits share one partitioned git-root implementation."""
    if not touched:
        return
    from agent_workflows import cli as _cli

    _cli._offer_records_commit(
        args,
        repo_root,
        paths=touched,
        message="chore(research): archive aged artifacts",
        on_unrelated_staged="scope",
    )


def _format_consumed_by(values: Optional[Tuple[str, ...]]) -> str:
    """Format a consumed-by tuple as ``[a, b]`` (or ``[]``), matching ``research_cmd._render_list``."""
    items = list(values or ())
    return "[" + ", ".join(items) + "]" if items else "[]"


def suggest_triage(
    repo_root: Path,
    research_root: Path,
    *,
    older_than_days: float = 14.0,
    today: Optional[date] = None,
) -> List[Move]:
    """Classify hot research docs into triage moves with outcome and consumed-by back-fill.

    A hot (todo/active/legacy intake) doc is proposed for ``reference`` when cited by an
    executed artifact (``cited_by_executed_map``) or when its existing ``consumed-by`` names
    an executed consumer (``executed_consumer_ids``), merging executed citers into
    ``consumed-by`` and preserving non-``none-yet`` outcomes (defaulting to ``adopted``).
    An uncited hot doc (no executed citers, no citation anywhere in the repo, and empty
    ``consumed-by``) is proposed for ``archive`` with ``outcome="rejected"`` (preserving
    ``rejected`` or ``informational``) and ``consumed-by=()`` when it belongs to a run
    prompt set, belongs to an aged cohesive set (all members at least ``older_than_days``
    old), or already carries ``outcome="rejected"``. Recent untriaged docs and docs cited
    only by non-executed artifacts are left untouched. Returns planned ``Move`` objects in
    deterministic ``id6`` order; writes nothing.
    """

    entries, _drift = RI._scan_docs(research_root, repo_root=repo_root)
    # rstodo 28fuq-tuh32: normalize the raw status so a legacy `intake` doc is treated as hot `todo`.
    hot = [e for e in entries if R.normalize_status(e.status).value in R.HOT_STATUSES]
    if not hot:
        return []
    run_sets = RI.run_prompt_set_ids(entries)
    cited_exec_map = RI.cited_by_executed_map(
        repo_root, research_root, candidate_ids={e.id6 for e in hot}
    )
    all_cited = _collect_all_citations(repo_root, research_root)
    existing_consumers = {c for e in hot for c in e.consumed_by}
    exec_consumers = (
        RI.executed_consumer_ids(repo_root, candidate_ids=existing_consumers)
        if existing_consumers
        else set()
    )

    # Set-cohesion aging rule matching sweep_candidates: a set is aged only when its newest
    # member is at least older_than_days old.
    sets: Dict[str, List[RI.DocEntry]] = {}
    for entry in entries:
        set_key = f"set:{entry.set_id}" if entry.set_id else f"doc:{entry.id6}"
        sets.setdefault(set_key, []).append(entry)
    aged_set_keys: set[str] = set()
    for set_key, members in sets.items():
        member_ages: List[float] = []
        for member in members:
            try:
                member_ages.append(_age_days(member.created or member.date, today))
            except Exception:
                member_ages.append(0.0)
        if member_ages and min(member_ages) >= older_than_days:
            aged_set_keys.add(set_key)

    moves: List[Move] = []
    for e in sorted(hot, key=lambda e: e.id6):
        exec_citers = cited_exec_map.get(e.id6, [])
        has_exec_consumer = any(c in exec_consumers for c in e.consumed_by)
        if exec_citers or has_exec_consumer:
            new_status = "reference"
            new_consumed_by: Tuple[str, ...] = tuple(
                dict.fromkeys([*e.consumed_by, *exec_citers])
            )
            new_outcome = (
                e.outcome
                if e.outcome in ("adopted", "informational", "rejected")
                else "adopted"
            )
        else:
            set_key = f"set:{e.set_id}" if e.set_id else f"doc:{e.id6}"
            uncited = not exec_citers and e.id6 not in all_cited and not e.consumed_by
            if uncited and (
                e.set_id in run_sets
                or set_key in aged_set_keys
                or e.outcome == "rejected"
            ):
                new_status = "archive"
                new_outcome = (
                    e.outcome
                    if e.outcome in ("rejected", "informational")
                    else "rejected"
                )
                new_consumed_by = ()
            else:
                continue
        mv, err = plan_transition_for_path(
            research_root, research_root / e.path, new_status
        )
        if err or mv is None:
            continue
        moves.append(
            mv._replace(new_outcome=new_outcome, new_consumed_by=new_consumed_by)
        )
    return moves


def run_promote(args: argparse.Namespace) -> int:
    """`aw research promote [<id6>] --to <status>` | `--suggest`.

    With ``--suggest`` (no id6 needed), CLASSIFIES the stale hot cohort (executed-cited or
    executed-consumed -> reference with outcome/consumed-by back-fill; uncited dead-end ->
    archive) and previews the moves, applying only under ``--apply`` (H2: distrust blind
    writes). Otherwise a single deliberate ``<id6>`` transition as before.
    """
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import CommandResult, NextAction, select_output

    ctx = select_output(args)
    is_agent_or_json = ctx.is_agent or ctx.is_json

    repo_root, research_root = _write_roots(args)
    apply = getattr(args, "apply", False)

    if getattr(args, "suggest", False):
        moves = suggest_triage(repo_root, research_root)
        if not moves:
            if is_agent_or_json:
                res = CommandResult(
                    status="clean",
                    summary="no stale research docs to triage",
                    command="research promote",
                    applied=False,
                    complete=True,
                )
                return get_renderer(ctx).emit(res, ctx)
            print("no stale research docs to triage")
            return 0
        if not apply:
            if is_agent_or_json:
                preview_moves = []
                for m in moves:
                    entry = {
                        "id6": m.id6,
                        "status": m.new_status,
                        "outcome": m.new_outcome,
                        "consumed_by": list(m.new_consumed_by or ()),
                        "source": m.old_path.relative_to(research_root).as_posix(),
                        "destination": m.new_path.relative_to(research_root).as_posix(),
                    }
                    comp = R.companion_dir_for(m.old_path)
                    if comp.is_dir():
                        comp_dst = R.companion_dir_for(m.new_path)
                        entry["companion"] = {
                            "source": comp.relative_to(research_root).as_posix(),
                            "destination": comp_dst.relative_to(
                                research_root
                            ).as_posix(),
                        }
                    preview_moves.append(entry)
                res = CommandResult(
                    status="preview",
                    summary=f"{len(moves)} stale research doc(s) to triage",
                    command="research promote",
                    applied=False,
                    complete=False,
                    next_actions=[
                        NextAction(
                            command="aw research promote --suggest --apply",
                            description="apply suggested triage moves",
                        )
                    ],
                    data={"moves": preview_moves},
                )
                return get_renderer(ctx).emit(res, ctx)
            for m in moves:
                consumed_display = _format_consumed_by(m.new_consumed_by)
                print(
                    f"--- would set {m.id6} status={m.new_status} "
                    f"outcome={m.new_outcome} consumed-by={consumed_display} "
                    f"and move to {m.new_path.relative_to(research_root).as_posix()} ---"
                )
                comp = R.companion_dir_for(m.old_path)
                if comp.is_dir():
                    comp_dst = R.companion_dir_for(m.new_path)
                    print(
                        f"--- would move companion {comp.relative_to(research_root).as_posix()} -> {comp_dst.relative_to(research_root).as_posix()} ---"
                    )
            print("preview only; re-run with --suggest --apply to move")
            return 0
        try:
            apply_moves(repo_root, research_root, moves)
        except RuntimeError as e:
            if is_agent_or_json:
                res = CommandResult(
                    status="cannot-run",
                    summary=str(e),
                    command="research promote",
                    exit_code=2,
                    verified=False,
                    complete=False,
                )
                return get_renderer(ctx).emit(res, ctx)
            print(f"error: {e}")
            return 2
        if is_agent_or_json:
            applied_moves = [
                {
                    "id6": m.id6,
                    "status": m.new_status,
                    "outcome": m.new_outcome,
                    "consumed_by": list(m.new_consumed_by or ()),
                    "source": m.old_path.relative_to(research_root).as_posix(),
                    "destination": m.new_path.relative_to(research_root).as_posix(),
                }
                for m in moves
            ]
            res = CommandResult(
                status="ok",
                summary=f"triaged {len(moves)} doc(s)",
                command="research promote",
                applied=True,
                complete=True,
                data={"moves": applied_moves},
            )
            return get_renderer(ctx).emit(res, ctx)
        for m in moves:
            consumed_display = _format_consumed_by(m.new_consumed_by)
            print(
                f"{m.new_status}: {m.id6} outcome={m.new_outcome} "
                f"consumed-by={consumed_display} -> "
                f"{m.new_path.relative_to(research_root).as_posix()}"
            )
        return 0

    if not (getattr(args, "id", None) or "").strip():
        if is_agent_or_json:
            res = CommandResult(
                status="cannot-run",
                summary="an <id6> is required (or use --suggest to triage the stale cohort)",
                command="research promote",
                exit_code=2,
                verified=False,
                complete=False,
            )
            return get_renderer(ctx).emit(res, ctx)
        print(
            "error: an <id6> is required (or use --suggest to triage the stale cohort)"
        )
        return 2
    new_status = getattr(args, "to", None) or "reference"
    mv, err = plan_transition(research_root, getattr(args, "id", "") or "", new_status)
    if err:
        if is_agent_or_json:
            res = CommandResult(
                status="cannot-run",
                summary=err,
                command="research promote",
                exit_code=2,
                verified=False,
                complete=False,
            )
            return get_renderer(ctx).emit(res, ctx)
        print(f"error: {err}")
        return 2
    if not apply:
        comp = R.companion_dir_for(mv.old_path)
        has_comp = comp.is_dir()
        comp_dst = R.companion_dir_for(mv.new_path) if has_comp else None
        if is_agent_or_json:
            target_id = getattr(args, "id", "")
            data_dict = {}
            if has_comp and comp_dst:
                data_dict["companion"] = {
                    "source": comp.relative_to(research_root).as_posix(),
                    "destination": comp_dst.relative_to(research_root).as_posix(),
                }
            res = CommandResult(
                status="preview",
                summary=f"would set {mv.id6} status={mv.new_status}",
                command="research promote",
                applied=False,
                complete=False,
                next_actions=[
                    NextAction(
                        command=f"aw research promote {target_id} --to {new_status} --apply",
                        description="apply promotion",
                    )
                ],
                data=data_dict if data_dict else None,
            )
            return get_renderer(ctx).emit(res, ctx)
        print(
            f"--- would set {mv.id6} status={mv.new_status} and move to {mv.new_path.relative_to(research_root).as_posix()} ---"
        )
        if has_comp and comp_dst:
            print(
                f"--- would move companion {comp.relative_to(research_root).as_posix()} -> {comp_dst.relative_to(research_root).as_posix()} ---"
            )
        return 0
    try:
        apply_moves(repo_root, research_root, [mv])
    except RuntimeError as e:
        if is_agent_or_json:
            res = CommandResult(
                status="cannot-run",
                summary=str(e),
                command="research promote",
                exit_code=2,
                verified=False,
                complete=False,
            )
            return get_renderer(ctx).emit(res, ctx)
        print(f"error: {e}")
        return 2
    if is_agent_or_json:
        res = CommandResult(
            status="ok",
            summary=f"{mv.new_status}: {mv.id6} -> {mv.new_path.relative_to(research_root).as_posix()}",
            command="research promote",
            applied=True,
            complete=True,
        )
        return get_renderer(ctx).emit(res, ctx)
    print(
        f"{mv.new_status}: {mv.id6} -> {mv.new_path.relative_to(research_root).as_posix()}"
    )
    return 0


def run_check_miscategorized(args: argparse.Namespace) -> int:
    """Report archived-but-cited docs (the miscategorization flag)."""
    from agent_workflows.project_context import nonsurveyable_root_refusal

    repo_root, research_root = _read_roots(args)
    explicit_dir = bool(getattr(args, "dir", None))
    refusal = nonsurveyable_root_refusal(
        "research check-miscategorized", repo_root, explicit_dir=explicit_dir
    )
    if not refusal.may_proceed:
        sys.stderr.write((refusal.human_message or "") + "\n")
        return 2

    flagged = find_miscategorized(repo_root, research_root)
    if not flagged:
        print("no miscategorized (archived-but-cited) docs")
        return 0
    for id6 in flagged:
        print(f"{id6}: in archive/ but cited; should it be reference?")
    return 1
