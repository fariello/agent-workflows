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
  ``INDEX.{json,md}`` views (spec 4sd62s 4.5).

Consumes Order 01 (contract), Order 03 (doc scan) and Order 04 (reference-updater + detector).
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional, Tuple

from agent_workflows import artifact_meta
from agent_workflows import research_contract as R
from agent_workflows import research_index as RI
from agent_workflows import research_refs as RF


class Move(NamedTuple):
    """A planned status transition + file move for one doc."""

    id6: str
    old_path: Path
    new_path: Path
    new_status: str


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
    for p in sorted(research_root.rglob("*.md")):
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


def _resolve_research_for_mutation(
    repo_root: Path,
    research_root: Path,
    selector: str,
    *,
    force: bool = False,
) -> Tuple[List[Path], Optional[str]]:
    """One confined research resolver denying MATCH_PATH and confining to research_root (IPD me227c E-04)."""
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
    confined: List[Path] = []
    rroot_resolved = research_root.resolve()
    for p in paths:
        try:
            p.resolve().relative_to(rroot_resolved)
        except ValueError:
            continue
        parsed, _ = R.parse_name(p.name)
        if parsed is None:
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
) -> Tuple[Optional[Path], Optional[str]]:
    """Resolve exactly one research document for a mutating verb, or return an error (IPD me227c E-04)."""
    paths, err = _resolve_research_for_mutation(
        repo_root, research_root, selector, force=False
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
    research_root: Path, path: Path, new_status: str
) -> Tuple[Optional[Move], Optional[str]]:
    """Plan a status transition + move for a document at ``path``. No writing."""
    if new_status not in R.STATUSES:
        return None, f"status must be one of {sorted(R.STATUSES)}"
    parsed, _err = R.parse_name(path.name)
    if parsed is None:
        return None, f"file '{path.name}' is not a conformant research document"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, f"cannot read {path.name}: {exc}"
    states = RI._cached_research_states(research_root, include_fields=True)
    fm = RI._state_to_frontmatter(states.get(path.resolve()), text, parsed=parsed)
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
    match = None
    for p, parsed, _fm in _all_docs(research_root):
        if parsed.id6 == id6:
            match = p
            break
    if match is None:
        return None, f"no research file has id6 '{id6}'"
    return plan_transition_for_path(research_root, match, new_status)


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
    self-commit offer (selfcommit jgcm68 E-02). The caller drives the offer."""
    """Apply status transitions: rewrite status, git mv into the shard, update references."""

    # Refuse before the first move if any destination companion directory already exists (E-05).
    for m in moves:
        comp = R.companion_dir_for(m.old_path)
        if comp.is_dir():
            comp_dst = R.companion_dir_for(m.new_path)
            if comp_dst.exists() and comp_dst.resolve() != comp.resolve():
                raise RuntimeError(
                    f"destination companion directory already exists: {comp_dst}"
                )

    renames: Dict[str, str] = {}
    touched: List[str] = []
    meta_ctx = artifact_meta.legacy_context(repo_root)
    meta_records = Path(meta_ctx.logical_roots["records"])
    states = RI._cached_research_states(
        research_root, repo_root=repo_root, include_fields=True
    )
    for m in moves:
        # Read current status from artifact_meta before rewriting status at the old path.
        st = states.get(m.old_path.resolve())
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
        meta_id6 = artifact_meta.file_id6(m.old_path, m.id6 or None)
        event["path"] = artifact_meta.stored_path(m.new_path, meta_records, repo_root)
        res = artifact_meta.append(
            meta_id6,
            [event],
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
        try:
            src_rel = m.old_path.relative_to(repo_root).as_posix()
        except ValueError:
            src_rel = m.old_path.resolve().relative_to(repo_root.resolve()).as_posix()
        try:
            dst_rel = m.new_path.relative_to(repo_root).as_posix()
        except ValueError:
            dst_rel = m.new_path.resolve().relative_to(repo_root.resolve()).as_posix()
        log_path = meta_records / "meta" / f"{meta_id6}.jsonl"
        try:
            log_rel: Optional[str] = (
                log_path.resolve().relative_to(repo_root.resolve()).as_posix()
            )
        except ValueError:
            log_rel = None
        if log_rel is not None:
            touched.append(log_rel)
        # Move companion directory if present and the file actually relocated (E-05).
        path_changed = (
            m.old_path != m.new_path and m.old_path.resolve() != m.new_path.resolve()
        )
        comp = R.companion_dir_for(m.old_path)
        if comp.is_dir() and path_changed:
            comp_dst = R.companion_dir_for(m.new_path)
            try:
                src_comp_rel = comp.relative_to(repo_root).as_posix()
            except ValueError:
                src_comp_rel = (
                    comp.resolve().relative_to(repo_root.resolve()).as_posix()
                )
            try:
                dst_comp_rel = comp_dst.relative_to(repo_root).as_posix()
            except ValueError:
                dst_comp_rel = (
                    comp_dst.resolve().relative_to(repo_root.resolve()).as_posix()
                )
            RF._git_mv(repo_root, src_comp_rel, dst_comp_rel)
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
    # No INDEX file is written after the moves (spec 4sd62s 4.5); the caller commits this list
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
    records tree (see `resolve_verb_repo_root` docstring and IPD lmyeas OQ-01).
    """
    from agent_workflows.project_context import resolve_verb_repo_root

    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    # Layout-aware (IPD awretrofit Order 01): shared research-root resolution.
    return repo_root, R.resolve_research_root(repo_root)


def run_archive(args: argparse.Namespace) -> int:
    """`aw archive [<set-id|doc-id>]`: targeted deep-shelve, or a bare aged sweep."""
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import CommandResult, NextAction, select_output

    ctx = select_output(args)
    is_agent_or_json = ctx.is_agent or ctx.is_json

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
    """selfcommit jgcm68 E-02: offer to path-scoped-commit exactly the archived moves (no INDEX
    file is written or committed; spec 4sd62s 4.5). Interactive-gated via child-01 ``offer_commit`` (TTY prompts;
    non-interactive-without ``--commit`` is a NO-OP); path-scoped, no push, no ``add -A``;
    unrelated dirty files never folded in. A commit failure is non-fatal (the archive already
    happened)."""
    if not touched:
        return
    from agent_workflows import git_commit_helper as _gch

    # jgcm68 D2: unstage the git-mv'd paths first so offer_commit's `git add` cleanly re-stages them.
    _gch._git(repo_root, ["reset", "--quiet", "HEAD", "--", *touched])
    outcome = _gch.offer_commit(
        repo_root,
        touched,
        message="chore(research): archive aged artifacts and regenerate index",
        assume_yes=bool(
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
        else False,
        no_commit=bool(getattr(args, "no_commit", False)) if args else False,
        on_unrelated_staged="scope",
    )
    is_agent_or_json = (
        bool(
            getattr(args, "agent", False)
            or getattr(args, "json", False)
            or getattr(args, "as_agent", False)
        )
        if args
        else False
    )
    if is_agent_or_json:
        if outcome.status == _gch.STATUS_ERROR:
            sys.stderr.write(f"warning: self-commit skipped: {outcome.message}\n")
        return
    if outcome.status == _gch.STATUS_COMMITTED:
        print(f"Committed {len(outcome.staged)} path(s): {outcome.commit}:")
        for p in outcome.staged:
            print(p)
    elif outcome.status == _gch.STATUS_ERROR:
        print(f"warning: self-commit skipped: {outcome.message}")


def suggest_triage(repo_root: Path, research_root: Path) -> List[Move]:
    """Classify every STALE hot doc into a promotion, reproducing the 2026-08-24 manual pass.

    A hot (todo/active) doc is STALE when its SET is a RUN prompt-set (structural, E-01) OR it
    is cited by an EXECUTED artifact (E-02's ``cited_by_executed_ids``). For each stale doc:
    cited-or-run -> ``reference`` (finished research worth keeping hot-adjacent); an uncited
    dead-end -> ``archive``. Returns the planned Moves in deterministic (id6) order; writes nothing.
    """

    entries, _drift = RI._scan_docs(research_root)
    # rstodo p3o9je: normalize the raw status so a legacy `intake` doc is treated as hot `todo`.
    hot = [e for e in entries if R.normalize_status(e.status).value in R.HOT_STATUSES]
    if not hot:
        return []
    run_sets = RI.run_prompt_set_ids(entries)
    cited_exec = RI.cited_by_executed_ids(repo_root, research_root)
    all_cited = _collect_all_citations(repo_root, research_root)

    moves: List[Move] = []
    for e in sorted(hot, key=lambda e: e.id6):
        in_run_set = e.set_id in run_sets
        cited = (e.id6 in cited_exec) or (e.id6 in all_cited)
        if not (in_run_set or cited):
            # Not stale (genuinely untriaged/unrun): leave it alone.
            continue
        # Cited or part of a run set -> reference; a run-set-but-uncited dead-end -> archive.
        new_status = "reference" if cited else "archive"
        mv, err = plan_transition(research_root, e.id6, new_status)
        if err or mv is None:
            continue
        moves.append(mv)
    return moves


def run_promote(args: argparse.Namespace) -> int:
    """`aw research promote [<id6>] --to <status>` | `--suggest`.

    With ``--suggest`` (no id6 needed), CLASSIFIES the stale hot cohort (cited/run -> reference;
    uncited dead-end -> archive) and previews the moves, applying only under ``--apply`` (H2:
    distrust blind writes). Otherwise a single deliberate ``<id6>`` transition as before.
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
                print(
                    f"--- would set {m.id6} status={m.new_status} and move to {m.new_path.relative_to(research_root).as_posix()} ---"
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
            res = CommandResult(
                status="ok",
                summary=f"triaged {len(moves)} doc(s)",
                command="research promote",
                applied=True,
                complete=True,
            )
            return get_renderer(ctx).emit(res, ctx)
        for m in moves:
            print(
                f"{m.new_status}: {m.id6} -> {m.new_path.relative_to(research_root).as_posix()}"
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
    import sys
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
