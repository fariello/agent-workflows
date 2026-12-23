"""Research regroup/rename + reference integrity (Set research-org, Order 04).

Delivers the after-the-fact grouping (C4) and citation-rot prevention (F5) the timestamp scheme
lacked:

* ``aw research set-assign`` groups N docs into a set (shared ``YYYYMMDD-<set-id>`` + assigned NN).
* ``aw research mv`` renames/re-slugs one doc within the grammar.
* a reference updater that, on any rename, rewrites ONLY the full old-filename token (never the
  bare ``<id6>``) across a PINNED scan root, per-file preview + atomic write.
* a REUSABLE dangling-cite detector primitive that Order 03's ``index --check`` imports so the gate
  fails on citation rot (spec 5.2), and Order 05's miscategorization flag can consume.

The immutable ``<id6>`` is preserved by every operation, so citations survive. Consumes the Order 01
contract; runs BEFORE Order 03 (its logic resolves against the filesystem + the id6 regex, not the
generated INDEX). Writing safety mirrors ``aw ipd scaffold``: preview by default, ``--apply`` to
write, atomic writes, tracked ``git mv`` for moves.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional, Tuple

from agent_workflows import artifact_core as _core
from agent_workflows import artifact_meta
from agent_workflows import artifact_refs as _refs
from agent_workflows import research_cmd as _rcmd
from agent_workflows import research_contract as R
from agent_workflows.plans_refs import (
    MutationDiagnostic,
    MutationRefEdit,
    MutationResult,
    MutationTarget,
)  # shared self-commit result type (48puy-fir16)

# --------------------------------------------------------------------------------------
# The pinned reference scan-root + scan iteration + writing-safety helpers are defined ONCE in
# the shared core (plans-adopter Order 01) and re-exported here so research's API is unchanged.
# --------------------------------------------------------------------------------------

SCAN_ROOTS: Tuple[str, ...] = _core.SCAN_ROOTS
iter_scan_files = _core.iter_scan_files
_atomic_write = _core.atomic_write
_git_mv = _core.git_mv


# --------------------------------------------------------------------------------------
# Reference rewriting (E-04): full old-filename token only, never the bare id6.
# --------------------------------------------------------------------------------------


class RefEdit(NamedTuple):
    """A planned reference rewrite in a single file."""

    file: Path
    old_name: str
    new_name: str
    hits: int


def plan_reference_rewrites(repo_root: Path, renames: Dict[str, str]) -> List[RefEdit]:
    """Plan rewrites of every FILENAME-derived citation form for ``renames`` (old name -> new name).

    IPD 68fuf-sop72 E-04: delegates to the ONE unified reference matcher (``artifact_refs``), so a
    research rename now rewrites the full name AND the bare stem (+ range shorthand) - closing the
    prior full-name-ONLY orphan gap - instead of re-implementing a weaker matcher here. The bare
    ``<id6>``/``<setid>`` are still NEVER touched (stable by design). Results are adapted into
    research's ``RefEdit(file, old_name, new_name, hits)`` shape so callers are unchanged.
    """

    unified = _refs.plan_reference_rewrites(repo_root, renames)
    return [RefEdit(e.file, e.old, e.new, e.hits) for e in unified]


def plan_reference_rewrites_with_warnings(
    repo_root: Path, renames: Dict[str, str]
) -> Tuple[List[RefEdit], List[str]]:
    """Plan rewrites and collect shared legacy prefix warnings for renames."""
    unified, warnings = _refs.plan_reference_rewrites_with_warnings(repo_root, renames)
    return [RefEdit(e.file, e.old, e.new, e.hits) for e in unified], warnings


def apply_reference_rewrites(edits: List[RefEdit]) -> None:
    """Apply planned rewrites via the unified applier (full-name first, then hyphen-boundaried stem)."""

    unified = [
        _refs.RefEdit(
            e.file,
            _refs.FULL_NAME if e.old_name.endswith(".md") else _refs.BARE_STEM,
            e.old_name,
            e.new_name,
            e.hits,
        )
        for e in edits
    ]
    _refs.apply_reference_rewrites(unified, prefix=".aw-tmp-")


# --------------------------------------------------------------------------------------
# Dangling-cite detector (E-05): the REUSABLE primitive (consumed by Order 03 --check + Order 05).
# --------------------------------------------------------------------------------------


# The Dangler record + the scan/detection loop are the shared core's (plans-adopter Order 01);
# re-export the record so research's API is unchanged.
Dangler = _core.Dangler


def _current_id6s(research_root: Path) -> set:
    """Every ``<id6>`` currently present in a research filename (the resolvable set)."""

    ids = set()
    if research_root.is_dir():
        ignored_dirs = _core.get_ignored_dirs(research_root)
        for p in research_root.rglob("*.md"):
            if _core.is_ignored_path(p, research_root, ignored_dirs):
                continue
            if R.companion_owner_stem(p, research_root) is not None:
                continue
            parsed, _err = R.parse_name(p.name)
            if parsed is not None:
                ids.add(parsed.id6)
    return ids


def find_dangling_citations(
    repo_root: Path, research_root: Optional[Path] = None
) -> List[Dangler]:
    """Return every research-id CITATION that does not resolve to a current research file.

    Delegates to the area-agnostic ``artifact_core.find_dangling_citations`` with research's
    current-id resolver (``_current_id6s``) and citation matcher (``R.iter_id6_citations``), and
    excludes the research tree itself. A CITATION is the ``RSCH-<id6>`` handle or a full
    research-filename reference; a bare 6-letter word is NOT a citation. Behavior is identical to
    the pre-refactor detector.
    """

    rroot = research_root or R.resolve_research_root(repo_root)
    # IPD 68fuf-sop72 E-04: research's RSCH-<id6> + full-parseable-research-name recognition is the
    # unified id6-handle policy for research (consistent with the plans PLAN-<id6> handle). The
    # dead-bare-filename flag (OQ-01 option B) is a tested library primitive
    # (artifact_refs.dead_filename_citations) but is NOT wired as an always-on rule here for the
    # same low-false-positive reason as the plans path (run decision 05-68fuf-sop72-D3).
    return _core.find_dangling_citations(
        repo_root,
        current_ids=_current_id6s(rroot),
        cite_matcher=R.iter_id6_citations,
        exclude_root=rroot,
    )


def find_dangling_citations_counted(
    repo_root: Path, research_root: Optional[Path] = None
) -> Tuple[List[Dangler], int]:
    """Return ``(danglers, files_examined)`` for research citations (70poz-fay53/80cuy-qiv10).

    Same resolver, matcher, and exclusion as :func:`find_dangling_citations`; additionally
    reports how many files the scan read, so ``research check-refs`` can state its examined count.
    """

    rroot = research_root or R.resolve_research_root(repo_root)
    return _core.find_dangling_citations_counted(
        repo_root,
        current_ids=_current_id6s(rroot),
        cite_matcher=R.iter_id6_citations,
        exclude_root=rroot,
    )


# --------------------------------------------------------------------------------------
# set-assign / mv planning
# --------------------------------------------------------------------------------------


class RenamePlan(NamedTuple):
    """A planned rename of one research file (old -> new), preserving its id6."""

    old_path: Path
    new_path: Path


def _find_by_id6(
    repo_root_or_research: Path,
    research_root_or_selector: Path | str,
    selector_opt: Optional[str] = None,
    *,
    allow_name_invalid: bool = False,
) -> Tuple[Optional[Path], Optional[str]]:
    from agent_workflows.research_archive import _resolve_one_research

    if selector_opt is not None:
        repo_root = repo_root_or_research
        research_root = Path(research_root_or_selector)
        selector = selector_opt
    else:
        research_root = repo_root_or_research
        selector = str(research_root_or_selector)
        repo_root = _core.repo_root_of(research_root)

    return _resolve_one_research(
        repo_root,
        research_root,
        selector,
        verb="rename/group",
        allow_name_invalid=allow_name_invalid,
    )


def plan_set_assign(
    research_root: Path,
    id6s: List[str],
    set_id: str,
    date_str: str,
    start_order: Optional[int] = None,
    *,
    repo_root: Optional[Path] = None,
) -> Tuple[Optional[List[RenamePlan]], Optional[str]]:
    """Plan renaming the given docs into a set (shared date + set-id, assigned NN), keeping id6."""

    set_k = R.kebab(set_id)
    if not set_k:
        return None, "a --set id is required"
    date_err = _rcmd._refuse_unsafe_date("aw research set-assign", date_str)
    if date_err:
        return None, date_err
    if repo_root is None:
        repo_root = _core.repo_root_of(research_root)
    plans: List[RenamePlan] = []
    for i, id6 in enumerate(id6s):
        src, err = _find_by_id6(repo_root, research_root, id6)
        if err:
            return None, err
        if src is None:
            return None, f"no research file has id6 '{id6}'"
        parsed, parse_err = R.parse_name(src.name)
        if parsed is None:
            return (
                None,
                f"file '{src.name}' is not a conformant research document: {parse_err}",
            )
        # IPD 92koq-jus11: Preserve each record's existing filename Order when start_order is None.
        # Resolves from the filename NN (parsed.order) rather than frontmatter order: because
        # these mutating verbs leave frontmatter order: stale (defect 75kib-xuk96), so reading
        # frontmatter first would preserve a value previously corrupted by this verb.
        new_name = R.format_name(
            R.ResearchName(
                date=date_str,
                set_id=set_k,
                order=f"{start_order + i:02d}"
                if start_order is not None
                else parsed.order,
                id6=parsed.id6,
                slug=parsed.slug,
                model=parsed.model,
                kind=parsed.kind,
                ace=parsed.ace,
            )
        )
        plans.append(RenamePlan(src, src.parent / new_name))
    return plans, None


def _reconstruct_name_from_meta(
    repo_root: Path,
    research_root: Path,
    src: Path,
    *,
    explicit_date: Optional[str] = None,
) -> Tuple[Optional[R.ResearchName], Optional[str]]:
    """Reconstruct a base ``ResearchName`` from log-backed metadata when ``src.name`` fails ``parse_name``."""
    from agent_workflows.research_archive import (
        _log_backed_research_state,
        _parse_valid_order,
    )

    st, st_err = _log_backed_research_state(repo_root, research_root, src)
    if st is None:
        return None, st_err or "record has no valid log-backed research metadata"

    fields = st.fields or {}
    st_id6 = st.id6
    if not isinstance(st_id6, str) or not _core.is_valid_artifact_id(st_id6):
        return None, f"file '{src.name}' has invalid id6 in metadata"

    raw_set = fields.get("set")
    base_set = R.kebab(raw_set) if isinstance(raw_set, str) else ""
    if not base_set:
        return None, f"file '{src.name}' is missing valid 'set' in metadata"

    order_int = _parse_valid_order(fields.get("order"))
    if order_int is None:
        return None, f"file '{src.name}' is missing valid integer 'order' in metadata"
    base_order = f"{order_int:02d}"

    raw_kind = fields.get("research_kind")
    if not isinstance(raw_kind, str) or not raw_kind.strip():
        return None, f"file '{src.name}' is missing valid 'research_kind' in metadata"
    kind_res = R.normalize_kind(raw_kind)
    if not kind_res.ok:
        return (
            None,
            f"file '{src.name}' has invalid 'research_kind' in metadata: {kind_res.message}",
        )
    base_kind = kind_res.value or raw_kind.strip().lower()

    raw_model = fields.get("model")
    base_model = (
        raw_model.strip() if isinstance(raw_model, str) and raw_model.strip() else None
    )
    raw_ace = fields.get("ace")
    base_ace = raw_ace.strip() if isinstance(raw_ace, str) and raw_ace.strip() else None

    m_date = re.match(r"\A(\d{8})-", src.name)
    if m_date:
        derived_date = m_date.group(1)
    else:
        raw_created = (
            st.created_day or fields.get("created_day") or fields.get("created") or ""
        )
        derived_date = str(raw_created).replace("-", "").strip()

    if explicit_date is None:
        if not derived_date:
            return None, f"file '{src.name}' has no valid date in filename or metadata"
        date_err = _rcmd._refuse_unsafe_date("aw rename research", derived_date)
        if date_err:
            return None, date_err

    base_slug = ""
    if derived_date:
        prefix = f"{derived_date}-{base_set}-{base_order}-{st_id6}-"
        if src.name.startswith(prefix):
            tail = src.name[len(prefix) :]
            raw_slug_part = tail.split(".", 1)[0]
            base_slug = R.kebab(raw_slug_part)
    if not base_slug:
        raw_title = fields.get("title") or st.title or ""
        base_slug = R.kebab(raw_title) if isinstance(raw_title, str) else ""

    return (
        R.ResearchName(
            date=derived_date,
            set_id=base_set,
            order=base_order,
            id6=st_id6,
            slug=base_slug,
            model=base_model,
            kind=base_kind,
            ace=base_ace,
        ),
        None,
    )


def plan_mv(
    research_root: Path,
    id6: str,
    slug: Optional[str] = None,
    kind: Optional[str] = None,
    model: Optional[str] = None,
    set_id: Optional[str] = None,
    order: Optional[int] = None,
    date: Optional[str] = None,
    *,
    ace: Optional[str] = None,
    repo_root: Optional[Path] = None,
) -> Tuple[Optional[RenamePlan], Optional[str]]:
    """Plan renaming/re-slugging one doc within the grammar, keeping id6."""

    if repo_root is None:
        repo_root = _core.repo_root_of(research_root)
    src, err = _find_by_id6(repo_root, research_root, id6, allow_name_invalid=True)
    if err:
        return None, err
    if src is None:
        return None, f"no research file has id6 '{id6}'"
    parsed, parse_err = R.parse_name(src.name)
    if parsed is None:
        parsed, recon_err = _reconstruct_name_from_meta(
            repo_root, research_root, src, explicit_date=date
        )
        if parsed is None:
            return (
                None,
                f"file '{src.name}' is not a conformant research document: {recon_err or parse_err}",
            )
    if date is not None:
        date_err = _rcmd._refuse_unsafe_date("aw rename research", date)
        if date_err:
            return None, date_err
    if order is not None and not (0 <= order <= 999):
        return None, f"order must be between 0 and 999 (got {order})"
    new_kind = parsed.kind
    if kind is not None:
        kr = R.normalize_kind(kind)
        if not kr.ok:
            return None, kr.message
        new_kind = kr.value or kind
    new_model = parsed.model
    if model is not None:
        mr = R.normalize_model(model)
        if not mr.ok:
            return None, mr.message
        new_model = mr.value
    new_ace = parsed.ace
    if ace is not None:
        if ace == "-":
            new_ace = None
        elif ace not in R.ACES:
            return (
                None,
                f"ace must be one of {list(R.ACES)} or '-' to clear (got {ace!r})",
            )
        else:
            new_ace = ace
    if new_ace is not None and not new_model:
        return (
            None,
            "aw research mv: --ace requires a model facet on the record "
            "(pass --model or target a doc that already has a model)",
        )
    new_slug = R.kebab(slug) if slug else parsed.slug
    if not new_slug:
        return None, f"file '{src.name}' has an empty slug; pass --slug"
    new_set = R.kebab(set_id) if set_id else parsed.set_id
    new_order = f"{order:02d}" if order is not None else parsed.order
    new_date = date if date else parsed.date
    try:
        new_name = R.format_name(
            R.ResearchName(
                date=new_date,
                set_id=new_set,
                order=new_order,
                id6=parsed.id6,
                slug=new_slug,
                model=new_model,
                kind=new_kind,
                ace=new_ace,
            )
        )
    except ValueError as exc:
        return None, str(exc)
    re_parsed, re_parse_err = R.parse_name(new_name, repo_root=repo_root)
    if re_parsed is None:
        return (
            None,
            f"planned destination '{new_name}' is not a conformant research document: {re_parse_err}",
        )
    return RenamePlan(src, src.parent / new_name), None


# --------------------------------------------------------------------------------------
# CLI handlers
# --------------------------------------------------------------------------------------


def _read_repo_root(args: argparse.Namespace) -> Path:
    """Resolve repo root for read-class research reference verbs (`run_check_refs`).

    Refuses a non-surveyable root to prevent false clean claims over an unsurveyed
    tree (anti-greenwashing invariant).
    """
    from agent_workflows.project_context import resolve_verb_repo_root

    return resolve_verb_repo_root(getattr(args, "dir", None))


def _write_repo_root(args: argparse.Namespace) -> Path:
    """Resolve repo root for write-class research reference verbs (`run_set_assign`, `run_mv`).

    Deliberately does not refuse a non-project `--dir`: honors verbatim so the write
    operation fails loudly and locally at a readable path without touching the real
    records tree (see `resolve_verb_repo_root` docstring and IPD 85vey-miw13 OQ-01).
    """
    from agent_workflows.project_context import resolve_verb_repo_root

    return resolve_verb_repo_root(getattr(args, "dir", None))


def _planned_frontmatter_updates(parsed: R.ResearchName) -> Dict[str, str]:
    """Derive frontmatter updates from a destination filename (E-03 / PR-001).

    Derives set, order, and kind unconditionally from the parsed destination name.
    Writes ace/model ONLY when the destination name carries those optional facets,
    preserving existing provenance when the name omits them.
    """
    updates: Dict[str, str] = {
        "set": parsed.set_id,
        "order": parsed.order,
    }
    if parsed.ace:
        updates["ace"] = parsed.ace
    if parsed.model:
        updates["model"] = parsed.model
    updates["kind"] = parsed.kind
    return updates


def _refuse_uncontained_destination(
    repo_root: Path, plans: List[RenamePlan]
) -> Optional[str]:
    """Refuse any planned rename whose destination escapes the resolved research root (E-03)."""
    research_root = R.resolve_research_root(repo_root)
    resolved_root = research_root.resolve()
    for p in plans:
        try:
            resolved_dest = p.new_path.resolve()
            resolved_dest.relative_to(resolved_root)
            if resolved_dest == resolved_root:
                raise ValueError(
                    "destination matches records root rather than a record inside it"
                )
        except ValueError:
            return f"destination {p.new_path} escapes research tree {research_root}"
    return None


def _refuse_destination_companion_collision(
    repo_root: Path, plans: List[RenamePlan]
) -> Optional[str]:
    """Refuse any planned rename where a companion directory already exists at destination or escapes research root."""
    research_root = R.resolve_research_root(repo_root)
    resolved_root = research_root.resolve()
    for p in plans:
        old_comp = R.companion_dir_for(p.old_path)
        if not old_comp.is_dir():
            continue
        new_comp = R.companion_dir_for(p.new_path)
        try:
            resolved_dest = new_comp.resolve()
            resolved_dest.relative_to(resolved_root)
            if resolved_dest == resolved_root:
                raise ValueError("destination matches records root")
        except ValueError:
            return f"destination companion {new_comp} escapes research tree {research_root}"
        if new_comp.exists() and new_comp.resolve() != old_comp.resolve():
            return f"destination companion directory already exists: {new_comp}"
    return None


def _apply_renames(
    repo_root: Path,
    plans: List[RenamePlan],
    apply: bool,
    verb: str = "group",
    yes: bool = False,
    notes: Tuple[str, ...] = (),
    emit_human: bool = True,
    clear_ace: bool = False,
) -> Optional[MutationResult]:
    """Apply the file renames as tracked git moves plus the reference rewrites.

    Returns a ``MutationResult`` carrying the touched paths, targets, applied flag, ref_edits,
    diagnostics, and notes. Touched paths are empty on preview. Returns None on containment refusal."""

    containment_err = _refuse_uncontained_destination(repo_root, plans)
    if containment_err:
        if emit_human:
            print(f"error: {containment_err}")
        return None

    collision_err = _refuse_destination_companion_collision(repo_root, plans)
    if collision_err:
        if emit_human:
            print(f"error: {collision_err}")
        return None

    renames: Dict[str, str] = {}
    malformed_skip_notes: List[str] = []
    for p in plans:
        if p.old_path == p.new_path:
            continue
        old_parsed, _old_err = R.parse_name(p.old_path.name, repo_root=repo_root)
        if old_parsed is None:
            malformed_skip_notes.append(
                f"note: skipped reference rewrites for malformed source filename "
                f"'{p.old_path.name}' because it is not a valid research citation "
                f"and occurrences in historical records are diagnostic quotes"
            )
            continue
        renames[p.old_path.name] = p.new_path.name
    ref_edits, warnings = (
        plan_reference_rewrites_with_warnings(repo_root, renames)
        if renames
        else ([], [])
    )
    # IPD 18nit-muh29 E-03: never rewrite citations inside an in-flight plan (live begin receipt).
    ref_edits, _in_flight_notes = _refs.filter_in_flight_plan_edits(
        repo_root, ref_edits
    )
    warnings = list(warnings) + _in_flight_notes + malformed_skip_notes
    notes_list: List[str] = list(notes)

    def _rel(path: Path) -> str:
        return _core.repo_relative_posix(path, repo_root)

    def _preview_display(path: Path) -> str:
        try:
            path.resolve().relative_to(repo_root.resolve())
            return str(path)
        except ValueError:
            return _rel(path)

    if not apply:
        for w in warnings:
            if emit_human:
                print(w)
            notes_list.append(w)
        targets: List[MutationTarget] = []
        for p in plans:
            if emit_human:
                print(
                    f"--- would rename {_preview_display(p.old_path)} -> {p.new_path.name} ---"
                )
            parsed, parse_err = R.parse_name(p.new_path.name)
            target_id6 = parsed.id6 if parsed else ""
            src_rel = _rel(p.old_path)
            dst_rel = _rel(p.new_path)
            targets.append(
                MutationTarget(
                    old_path=src_rel,
                    new_path=dst_rel,
                    id6=target_id6,
                    kind="rename",
                    detail=f"-> {p.new_path.name}",
                )
            )
            old_comp = R.companion_dir_for(p.old_path)
            if old_comp.is_dir():
                new_comp = R.companion_dir_for(p.new_path)
                if emit_human:
                    print(
                        f"--- would rename {_preview_display(old_comp)} -> {new_comp.name} ---"
                    )
                src_comp_rel = _rel(old_comp)
                dst_comp_rel = _rel(new_comp)
                targets.append(
                    MutationTarget(
                        old_path=src_comp_rel,
                        new_path=dst_comp_rel,
                        id6=target_id6,
                        kind="rename",
                        detail=f"-> {new_comp.name}",
                    )
                )
            if parsed is None:
                msg = f"warning: destination '{p.new_path.name}' is not a conformant research document: {parse_err}"
                if emit_human:
                    print(msg)
                notes_list.append(msg)
            else:
                updates = _planned_frontmatter_updates(parsed)
                meta_desc = f"set metadata {'/'.join(updates.keys())}"
                if clear_ace and "ace" not in updates:
                    meta_desc += ", unset ace"
                if emit_human:
                    print(
                        f"--- would {meta_desc} in {_preview_display(p.old_path)} ---"
                    )
                targets.append(
                    MutationTarget(
                        old_path=dst_rel,
                        new_path=dst_rel,
                        id6=target_id6,
                        kind="update",
                        detail=meta_desc,
                    )
                )
        for e in ref_edits:
            if emit_human:
                print(
                    f"--- would rewrite {e.hits}x '{e.old_name}' -> '{e.new_name}' in {_rel(e.file)} ---"
                )
        preview_ref_edits = tuple(
            MutationRefEdit(
                file=_rel(e.file) if isinstance(e.file, Path) else str(e.file),
                kind=_refs.FULL_NAME if e.old_name.endswith(".md") else _refs.BARE_STEM,
                old=e.old_name,
                new=e.new_name,
                hits=e.hits,
            )
            for e in ref_edits
        )
        return MutationResult(
            0,
            touched_paths=(),
            targets=tuple(targets),
            applied=False,
            ref_edits=preview_ref_edits,
            diagnostics=(),
            notes=tuple(notes_list),
        )

    touched: List[str] = []
    targets_applied: List[MutationTarget] = []

    from agent_workflows import artifact_rename as _rename

    meta_ctx = artifact_meta.legacy_context(repo_root)
    meta_records = Path(meta_ctx.logical_roots["records"])

    # Pre-validate every plan in a first pass (while old_path still exists on disk) so a
    # multi-id set-assign batch never half-applies (aligned with plans_refs.apply_renames).
    prepared: List[
        Tuple[
            RenamePlan,
            str,
            Optional[R.ResearchName],
            Optional[str],
            List[dict],
            bool,
        ]
    ] = []
    for p in plans:
        parsed, parse_err = R.parse_name(p.new_path.name)
        target_id6 = parsed.id6 if parsed else ""
        meta_id6 = artifact_meta.file_id6(p.old_path, target_id6 or None)
        path_changed = (
            p.old_path != p.new_path and p.old_path.resolve() != p.new_path.resolve()
        )
        events: List[dict] = []
        if path_changed:
            # Spec 4.2/4.3: record path changes with `op: "rename"` and let `append`
            # Step 2/Step 3 update the mirror and execute the tracked git_mv.
            events.append(
                {
                    "op": "rename",
                    "verb": verb,
                    "path": artifact_meta.stored_path(
                        p.new_path, meta_records, repo_root
                    ),
                }
            )
        if parsed is not None:
            updates = _planned_frontmatter_updates(parsed)
            cur = artifact_meta.read(meta_id6, project_context=meta_ctx).fields or {}
            event_fields: Dict[str, object] = {}
            for u_key, f_key in (
                ("set", "set"),
                ("order", "order"),
                ("ace", "ace"),
                ("model", "model"),
                ("kind", "research_kind"),
            ):
                if u_key not in updates:
                    continue
                val: object = (
                    int(updates[u_key]) if u_key == "order" else updates[u_key]
                )
                if cur.get(f_key) != val:
                    event_fields[f_key] = val
            if event_fields:
                events.append({"op": "set", "fields": event_fields})
        if clear_ace and (parsed is None or not parsed.ace):
            events.append({"op": "unset", "fields": ["ace"]})
        if events:
            artifact_meta.append(
                meta_id6,
                events,
                dry_run=True,
                project_context=meta_ctx,
                actor={"tool": f"aw {verb}"},
            )
        prepared.append((p, meta_id6, parsed, parse_err, events, path_changed))

    for p, meta_id6, parsed, parse_err, events, path_changed in prepared:
        src_rel = _rel(p.old_path)
        dst_rel = _rel(p.new_path)
        target_id6 = parsed.id6 if parsed else ""
        old_comp = R.companion_dir_for(p.old_path)
        has_comp = old_comp.is_dir()
        new_comp = R.companion_dir_for(p.new_path) if has_comp else None

        if events:
            res = artifact_meta.append(
                meta_id6,
                events,
                project_context=meta_ctx,
                actor={"tool": f"aw {verb}"},
            )
            if not res.get("committed") or res.get("warning"):
                raise RuntimeError(
                    str(
                        res.get("error")
                        or res.get("warning")
                        or f"log append for {meta_id6} failed"
                    )
                )
            log_rel = _rel(meta_records / "meta" / f"{meta_id6}.jsonl")
            touched.append(log_rel)

        if path_changed:
            if emit_human:
                print(f"renamed {src_rel} -> {dst_rel}")
            targets_applied.append(
                MutationTarget(
                    old_path=src_rel,
                    new_path=dst_rel,
                    id6=target_id6,
                    kind="rename",
                    detail=f"-> {p.new_path.name}",
                )
            )
            touched.append(src_rel)
            touched.append(dst_rel)
            if has_comp and new_comp is not None:
                src_comp_rel = _rel(old_comp)
                dst_comp_rel = _rel(new_comp)
                mv_src_comp, mv_dst_comp = _rename.git_mv_args(
                    repo_root, old_comp, new_comp
                )
                _git_mv(repo_root, mv_src_comp, mv_dst_comp)
                if emit_human:
                    print(f"renamed {src_comp_rel} -> {dst_comp_rel}")
                targets_applied.append(
                    MutationTarget(
                        old_path=src_comp_rel,
                        new_path=dst_comp_rel,
                        id6=target_id6,
                        kind="rename",
                        detail=f"-> {new_comp.name}",
                    )
                )
                for f in new_comp.rglob("*"):
                    if f.is_file():
                        sub = f.relative_to(new_comp).as_posix()
                        touched.append(f"{src_comp_rel}/{sub}")
                        touched.append(f"{dst_comp_rel}/{sub}")

        if parsed is None:
            msg = f"warning: destination '{p.new_path.name}' is not a conformant research document: {parse_err}"
            if emit_human:
                print(msg)
            notes_list.append(msg)
        else:
            updates = _planned_frontmatter_updates(parsed)
            meta_desc = f"set metadata {'/'.join(updates.keys())}"
            if clear_ace and "ace" not in updates:
                meta_desc += ", unset ace"
            if emit_human:
                print(f"{meta_desc} in {dst_rel}")
            targets_applied.append(
                MutationTarget(
                    old_path=dst_rel,
                    new_path=dst_rel,
                    id6=target_id6,
                    kind="update" if events else "noop",
                    detail=meta_desc,
                )
            )
    for w in warnings:
        if emit_human:
            print(w)
        notes_list.append(w)
    if ref_edits:
        unified_edits = [
            _refs.RefEdit(
                e.file,
                _refs.FULL_NAME if e.old_name.endswith(".md") else _refs.BARE_STEM,
                e.old_name,
                e.new_name,
                e.hits,
            )
            for e in ref_edits
        ]
        filtered_unified = _refs.filter_test_edits_interactive(
            repo_root, unified_edits, yes=yes or not emit_human
        )
        kept = {(e.file, e.old, e.new) for e in filtered_unified}
        ref_edits = [e for e in ref_edits if (e.file, e.old_name, e.new_name) in kept]
    if ref_edits:
        apply_reference_rewrites(ref_edits)
        for e in ref_edits:
            rel_f = _rel(e.file)
            if emit_human:
                print(f"rewrote {e.hits}x '{e.old_name}' -> '{e.new_name}' in {rel_f}")
            touched.append(rel_f)

    seen: dict = {}
    for t in touched:
        seen.setdefault(t, None)
    applied_mutation_ref_edits = tuple(
        MutationRefEdit(
            file=_rel(e.file) if isinstance(e.file, Path) else str(e.file),
            kind=_refs.FULL_NAME if e.old_name.endswith(".md") else _refs.BARE_STEM,
            old=e.old_name,
            new=e.new_name,
            hits=e.hits,
        )
        for e in ref_edits
    )
    return MutationResult(
        0,
        touched_paths=tuple(seen.keys()),
        targets=tuple(targets_applied),
        applied=True,
        ref_edits=applied_mutation_ref_edits,
        diagnostics=(),
        notes=tuple(notes_list),
        generated=(),
    )


def run_set_assign(
    args: argparse.Namespace, emit_human: Optional[bool] = None
) -> "MutationResult":
    if emit_human is None:
        emit_human = not (getattr(args, "agent", False) or getattr(args, "json", False))
    repo_root = _write_repo_root(args)
    research_root = R.resolve_research_root(repo_root)
    from datetime import date

    ids = [i.strip() for i in (getattr(args, "ids", None) or []) if i.strip()]
    if not ids:
        msg = "error: at least one <id6> is required"
        if emit_human:
            print(msg)
        return MutationResult(
            2,
            diagnostics=(
                MutationDiagnostic(
                    location="ids",
                    rule="missing-target",
                    detail=msg,
                    severity="error",
                ),
            ),
        )
    # setidlen 90noc-joc23 E-06 (catalog I-17): the ONE shared setid-length guard, on the RESEARCH backend
    # of `aw group` (`artifact_types` routes research here, like plans, not through the generic engine).
    from agent_workflows import config as _config

    _setid_err, _setid_warn = _config.validate_setid_length_for_authoring(
        repo_root,
        R.kebab(getattr(args, "set", "") or ""),
        verb="aw group research",
    )
    if _setid_err:
        msg = f"error: {_setid_err}"
        if emit_human:
            print(msg)
        return MutationResult(
            2,
            diagnostics=(
                MutationDiagnostic(
                    location="set",
                    rule="setid-length-error",
                    detail=msg,
                    severity="error",
                ),
            ),
        )
    notes_from_run: List[str] = []
    if _setid_warn:
        msg = f"note: {_setid_warn}"
        if emit_human:
            print(msg)
        notes_from_run.append(msg)
    raw_date = getattr(args, "date", None)
    date_str = date.today().strftime("%Y%m%d") if raw_date is None else raw_date
    start = getattr(args, "order", None)
    plans, err = plan_set_assign(
        research_root,
        ids,
        getattr(args, "set", "") or "",
        date_str,
        start_order=start,
        repo_root=repo_root,
    )
    if err:
        msg = f"error: {err}"
        if emit_human:
            print(msg)
        return MutationResult(
            2,
            diagnostics=(
                MutationDiagnostic(
                    location="ids",
                    rule="plan-error",
                    detail=msg,
                    severity="error",
                ),
            ),
        )
    try:
        res = _apply_renames(
            repo_root,
            plans or [],
            getattr(args, "apply", False),
            yes=bool(getattr(args, "yes", False)),
            notes=tuple(notes_from_run),
            emit_human=emit_human,
        )
    except (RuntimeError, ValueError) as exc:
        msg = f"error: {exc}"
        if emit_human:
            print(msg)
        return MutationResult(
            2,
            diagnostics=(
                MutationDiagnostic(
                    location="metadata",
                    rule="metadata-write-error",
                    detail=msg,
                    severity="error",
                ),
            ),
        )
    if res is None:
        containment_err = _refuse_uncontained_destination(repo_root, plans or [])
        collision_err = _refuse_destination_companion_collision(repo_root, plans or [])
        err_msg = containment_err or collision_err or "operation refused"
        rule = "containment-refusal" if containment_err else "companion-collision"
        msg = f"error: {err_msg}"
        return MutationResult(
            2,
            diagnostics=(
                MutationDiagnostic(
                    location="destination",
                    rule=rule,
                    detail=msg,
                    severity="error",
                ),
            ),
        )
    return res


def run_mv(
    args: argparse.Namespace, emit_human: Optional[bool] = None
) -> "MutationResult":
    if emit_human is None:
        emit_human = not (getattr(args, "agent", False) or getattr(args, "json", False))
    repo_root = _write_repo_root(args)
    research_root = R.resolve_research_root(repo_root)

    set_arg = getattr(args, "set", None)
    notes_from_run: List[str] = []
    if set_arg:
        from agent_workflows import config as _config

        _setid_err, _setid_warn = _config.validate_setid_length_for_authoring(
            repo_root,
            R.kebab(set_arg),
            verb="aw rename research",
        )
        if _setid_err:
            msg = f"error: {_setid_err}"
            if emit_human:
                print(msg)
            return MutationResult(
                2,
                diagnostics=(
                    MutationDiagnostic(
                        location="set",
                        rule="setid-length-error",
                        detail=msg,
                        severity="error",
                    ),
                ),
            )
        if _setid_warn:
            msg = f"note: {_setid_warn}"
            if emit_human:
                print(msg)
            notes_from_run.append(msg)

    kind_arg = getattr(args, "research_kind", None)
    if kind_arg is None:
        kind_arg = getattr(args, "kind", None)
    ace_arg = getattr(args, "ace", None)
    plan, err = plan_mv(
        research_root,
        getattr(args, "id", "") or "",
        slug=getattr(args, "slug", None),
        kind=kind_arg,
        model=getattr(args, "model", None),
        ace=ace_arg,
        set_id=set_arg,
        order=getattr(args, "order", None),
        date=getattr(args, "date", None),
        repo_root=repo_root,
    )
    if err:
        msg = f"error: {err}"
        if emit_human:
            print(msg)
        return MutationResult(
            2,
            diagnostics=(
                MutationDiagnostic(
                    location=getattr(args, "id", "") or "id",
                    rule="plan-error",
                    detail=msg,
                    severity="error",
                ),
            ),
        )
    try:
        res = _apply_renames(
            repo_root,
            [plan] if plan else [],
            getattr(args, "apply", False),
            verb="rename",
            yes=bool(getattr(args, "yes", False)),
            notes=tuple(notes_from_run),
            emit_human=emit_human,
            clear_ace=(ace_arg == "-"),
        )
    except (RuntimeError, ValueError) as exc:
        msg = f"error: {exc}"
        if emit_human:
            print(msg)
        return MutationResult(
            2,
            diagnostics=(
                MutationDiagnostic(
                    location="metadata",
                    rule="metadata-write-error",
                    detail=msg,
                    severity="error",
                ),
            ),
        )
    if res is None:
        containment_err = _refuse_uncontained_destination(
            repo_root, [plan] if plan else []
        )
        collision_err = _refuse_destination_companion_collision(
            repo_root, [plan] if plan else []
        )
        err_msg = containment_err or collision_err or "operation refused"
        rule = "containment-refusal" if containment_err else "companion-collision"
        msg = f"error: {err_msg}"
        return MutationResult(
            2,
            diagnostics=(
                MutationDiagnostic(
                    location="destination",
                    rule=rule,
                    detail=msg,
                    severity="error",
                ),
            ),
        )
    return res


def run_check_refs(args: argparse.Namespace) -> int:
    """Report dangling citations (the reusable detector as a standalone verb)."""
    from agent_workflows.project_context import nonsurveyable_root_refusal
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Diagnostic,
        Evidence,
        NextAction,
        select_output,
    )

    repo_root = _read_repo_root(args)
    ctx = select_output(args)
    explicit_dir = bool(getattr(args, "dir", None))
    refusal = nonsurveyable_root_refusal(
        "research check-refs", repo_root, explicit_dir=explicit_dir
    )
    if not refusal.may_proceed:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="research check-refs",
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
        import sys

        sys.stderr.write((refusal.human_message or "") + "\n")
        return 2

    danglers, files_examined = find_dangling_citations_counted(repo_root)
    # 70poz-fay53/80cuy-qiv10: ONE count expression read by the human AND machine branches.
    status = "clean" if not danglers else "findings"
    exit_code = 1 if danglers else 0
    summary = (
        f"no dangling citations across {files_examined} files"
        if not danglers
        else f"detected {len(danglers)} dangling citation(s) across {files_examined} files"
    )
    if ctx.is_agent or ctx.is_json:
        diagnostics = [
            Diagnostic(
                location=f"{d.file}:{d.line}",
                rule="dangling-citation",
                detail=f"dangling id6 '{d.id6}': {d.context}",
                severity="error",
            )
            for d in danglers
        ]
        evidence = [
            Evidence(
                key="research-refs",
                value={"dangling_count": len(danglers), "checked": files_examined},
                status=status,
            )
        ]
        result = CommandResult(
            command="research check-refs",
            status=status,
            exit_code=exit_code,
            summary=summary,
            diagnostics=diagnostics,
            evidence=evidence,
            data={
                "checked": files_examined,
                "dangling_citations": [
                    {
                        "file": str(d.file),
                        "line": d.line,
                        "id6": d.id6,
                        "context": d.context,
                    }
                    for d in danglers
                ],
            },
        )
        return get_renderer(ctx).emit(result, ctx)

    if not danglers:
        print(summary)
        return exit_code
    for d in danglers:
        print(f"{d.file}:{d.line}: dangling id6 '{d.id6}': {d.context}")
    print(f"research check-refs: {summary}")
    return exit_code
