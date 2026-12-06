"""Universal artifact rename engine for all canonical repository artifact types.

Implements the noun-verb `aw rename <type> <selector> [--slug <new-slug>] [--set <set-id>] [--order <NN>] [--apply]`
for backlog, specs, prompts, walkthroughs, roadmaps, and releases (plus plans/research via unified dispatch).
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Iterable, List, Optional, Tuple

from agent_workflows import artifact_core as _core
from agent_workflows import artifact_meta as _meta
from agent_workflows.plans_refs import (
    MutationDiagnostic,
    MutationRefEdit,
    MutationResult,
    MutationTarget,
)  # shared self-commit result type (48puy-fir16)
from agent_workflows import artifact_naming as _naming
from agent_workflows import artifact_refs as _refs
from agent_workflows import project_context as _proj_ctx
from agent_workflows import selectors
from agent_workflows.project_context import resolve_verb_repo_root

# Filename-grammar regexes are defined ONCE in the naming authority (IPD 48foh-kop83); re-exported here.
# The rename builder uses the PERMISSIVE uniform form (open facet) so a pre-existing name with an
# arbitrary facet still renames (byte-for-byte behavior preservation, pinned by the golden suite).
_UNIFORM_RE = _naming._UNIFORM_RE
_LEGACY_TIMESTAMP_RE = _naming._LEGACY_TIMESTAMP_RE
_WALKTHROUGH_DATED_RE = _naming._WALKTHROUGH_DATED_RE
_WALKTHROUGH_BARE_RE = _naming._WALKTHROUGH_BARE_RE
_DATED_SLUG_FACET_RE = _naming._DATED_SLUG_FACET_RE

_ORDER_VALUE_RE = re.compile(r"-?\d+")


def _metadata_bullets(text: str) -> dict:
    """The strict `- Key: value` bullets of ``text``'s metadata region, read through `artifact_meta`.

    Strict bullets only, so a `---` YAML front-matter record reads as having none, as the deleted
    per-field `- Set:`/`- Order:`/`- Id:`/`- Status:`/`- Date:` patterns did (metastore `25xad-vij97`).
    Bounded to `metadata_region`, so a quoted bullet in the body is not read.
    """
    fields, _errors = _meta.parse_metadata_block(
        _meta.metadata_region(text).splitlines()
    )
    return fields


def _has_set_bullet(text: str) -> bool:
    return bool(_metadata_bullets(text).get("Set"))


def _has_order_bullet(text: str) -> bool:
    return bool(_ORDER_VALUE_RE.fullmatch(_metadata_bullets(text).get("Order") or ""))


def _bullet_id6(text: str) -> Optional[str]:
    """The `- Id:` artifact id the metadata region declares, or None when absent or invalid."""
    declared = _metadata_bullets(text).get("Id") or ""
    return declared if _core.is_valid_artifact_id(declared) else None


# RefEdit is defined ONCE in the unified reference library (IPD 68fuf-sop72); re-export it so this
# module's API (`RefEdit(file, kind, old, new, hits)`) is unchanged.
RefEdit = _refs.RefEdit


def _resolve_repo_root(args: argparse.Namespace) -> Path:
    return resolve_verb_repo_root(getattr(args, "dir", None))


def _rel_to_repo(path: Path, repo_root: Path) -> str:
    """Repo-relative POSIX string for ``path`` (delegates to :func:`artifact_core.repo_relative_posix`)."""
    return _core.repo_relative_posix(path, repo_root)


def git_mv_args(repo_root: Path, src: Path, dst: Path) -> Tuple[str, str]:
    """Build ``artifact_core.git_mv`` arguments for in-repo or external records.

    Returns repo-relative POSIX paths when both endpoints lie inside ``repo_root.resolve()``,
    and full resolved paths when outside so ``artifact_core.git_mv`` routes companion and
    ``AW_HOME`` moves to the enclosing ``record_git_root`` (or filesystem move when unversioned).
    """
    root_res = repo_root.resolve()
    src_res = src.resolve()
    dst_res = dst.resolve()
    try:
        return (
            src_res.relative_to(root_res).as_posix(),
            dst_res.relative_to(root_res).as_posix(),
        )
    except ValueError:
        return str(src_res), str(dst_res)


def _dedup(items: List[str]) -> Tuple[str, ...]:
    """Order-stable de-duplication of the touched-path list."""
    seen: dict = {}
    for it in items:
        seen.setdefault(it, None)
    return tuple(seen.keys())


def find_target_record(
    repo_root: Path, artifact_type: str, selector: str
) -> Optional[Path]:
    """Resolve a selector (path, id6, setid, or substring) to an existing artifact path."""
    if not selector:
        return None
    # 1. Direct path check
    candidate = Path(selector)
    if candidate.is_file():
        return candidate.resolve()
    candidate_rel = repo_root / selector
    if candidate_rel.is_file():
        return candidate_rel.resolve()

    # 2. Unified resolver (IPD 88voj-juv93 E-03): the full vocabulary (path/id6/setid/status/stem/
    # substring). find_target_record returns a SINGLE path (first, deterministic), preserving its
    # historical single-target contract; the kind-aware ambiguity policy for the MUTATING verbs is
    # applied by their run_* engines via resolve() directly (E-07).
    res = selectors.resolve(repo_root, artifact_type, selector)
    if res.paths:
        return res.paths[0].resolve()
    return None


def _to_id6_set_id(
    slug: str,
    *,
    new_set: Optional[str],
    mint_id6: str,
    forbidden_set_ids: Optional[Iterable[str]] = None,
) -> str:
    """Resolve the target ``<setid>`` for a ``--to-id6`` conversion (spec ``76yeh-wib20`` R2.4)."""
    if new_set:
        return _core.kebab(new_set)
    forbidden: set = {mint_id6}
    if forbidden_set_ids is not None:
        for item in forbidden_set_ids:
            if isinstance(item, str) and item:
                forbidden.add(item)
    return _naming.derive_mnemonic_set_id(slug, default="item", forbidden_ids=forbidden)


def compute_target_name(
    src_name: str,
    artifact_type: str,
    new_slug: Optional[str] = None,
    new_set: Optional[str] = None,
    new_order: Optional[int] = None,
    to_id6: bool = False,
    mint_id6: Optional[str] = None,
    forbidden_set_ids: Optional[Iterable[str]] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """Compute the new filename given the existing name and mutation arguments.

    Returns (new_name, error_message).

    ``to_id6`` (IPD 88div-fin86 E-04, updated by spec ``76yeh-wib20`` R2.4): the artifact-ID conversion mode.
    When set and ``src_name`` is a legacy ``YYYYMMDD-HHMM-NN-<slug>[.<facet>].md`` timestamp name
    or a dated non-clustered name, honors explicit ``new_set`` / ``new_order`` first and otherwise
    derives a deterministic letter-first mnemonic ``<setid>`` via
    ``artifact_naming.derive_mnemonic_set_id(slug, default="item", forbidden_ids=...)``.
    ``mint_id6`` MUST be supplied by the caller (``run_rename_generic`` allocates it or reuses an
    existing ID); this pure function does not read the filesystem. An already-clustered name in
    ``--to-id6`` mode flows through the uniform branch unchanged unless ``--set``/``--slug``/``--order``
    is also supplied.
    """
    if not to_id6 and not new_slug and new_set is None and new_order is None:
        return None, "at least one of --slug, --set, or --order is required to rename"

    # IPD 88div-fin86 E-04: in id6-minting mode a legacy timestamp name (YYYYMMDD-HHMM-NN-...) is the
    # WHOLE POINT of the conversion, and its HHMM (4 digits) unambiguously distinguishes it from the
    # uniform form (whose set segment can otherwise capture a 4-digit token). So try the legacy
    # timestamp shape FIRST when --to-id6 is set, then fall through to the uniform (already-clustered)
    # branch below for an idempotent no-op on an id6-bearing name.
    if to_id6:
        m_ts_first = _LEGACY_TIMESTAMP_RE.match(src_name)
        if m_ts_first:
            if not mint_id6:
                return None, "internal: --to-id6 conversion requires a minted id6"
            date_str = m_ts_first.group("date")
            slug = _core.kebab(new_slug) if new_slug else m_ts_first.group("slug")
            resolved_set = _to_id6_set_id(
                slug,
                new_set=new_set,
                mint_id6=mint_id6,
                forbidden_set_ids=forbidden_set_ids,
            )
            order_num = new_order if new_order is not None else 1
            artifact_type_facet = _naming.TYPE_FACET.get(artifact_type)
            try:
                return (
                    _naming.build_clustered_name(
                        date=date_str,
                        set_id=resolved_set,
                        order=order_num,
                        id6=mint_id6,
                        slug=slug,
                        artifact_type=artifact_type_facet,
                    ),
                    None,
                )
            except ValueError as exc:
                return None, str(exc)

    m_uni = _UNIFORM_RE.match(src_name)
    if m_uni:
        date_str = m_uni.group("date")
        set_id = _core.kebab(new_set) if new_set else m_uni.group("set")
        order_num = new_order if new_order is not None else int(m_uni.group("nn"))
        id6 = m_uni.group("id6")
        slug = _core.kebab(new_slug) if new_slug else m_uni.group("slug")
        facet = m_uni.group("facet")
        ext = f".{facet}.md" if facet else ".md"
        return f"{date_str}-{set_id}-{order_num:02d}-{id6}-{slug}{ext}", None

    m_ts = _LEGACY_TIMESTAMP_RE.match(src_name)
    if m_ts:
        date_str = m_ts.group("date")
        hhmm = m_ts.group("hhmm")
        order_num = new_order if new_order is not None else int(m_ts.group("nn"))
        slug = _core.kebab(new_slug) if new_slug else m_ts.group("slug")
        facet = m_ts.group("facet")
        ext = f".{facet}.md" if facet else ".md"
        # NOTE: a legacy timestamp name in --to-id6 mode is handled by the earlier to_id6 block
        # (its HHMM disambiguates it from the uniform form); here to_id6 is necessarily False.
        return f"{date_str}-{hhmm}-{order_num:02d}-{slug}{ext}", None

    # 73vim-jey31 D1/D2: the two DATED non-clustered shapes below cannot hold a set, an order or an id6, so a
    # caller asking for any of those previously got the input name back with err None, i.e. a
    # SUCCESS that changed nothing. With `--to-id6` the target IS constructible (the same clustered
    # form the legacy-timestamp branch builds, using explicit --set or a derived letter-first
    # mnemonic); with only `--set`/`--order` and no id6 it is NOT, so that now REFUSES and says why.
    # A slug-only rename of these shapes is unchanged.
    m_dated_any = _WALKTHROUGH_DATED_RE.match(src_name) or _DATED_SLUG_FACET_RE.match(
        src_name
    )
    if m_dated_any and not _UNIFORM_RE.match(src_name):
        if to_id6:
            if not mint_id6:
                return None, "internal: --to-id6 conversion requires a minted id6"
            slug = _core.kebab(new_slug) if new_slug else m_dated_any.group("slug")
            resolved_set = _to_id6_set_id(
                slug,
                new_set=new_set,
                mint_id6=mint_id6,
                forbidden_set_ids=forbidden_set_ids,
            )
            try:
                return (
                    _naming.build_clustered_name(
                        date=m_dated_any.group("date"),
                        set_id=resolved_set,
                        order=new_order if new_order is not None else 1,
                        id6=mint_id6,
                        slug=slug,
                        artifact_type=_naming.TYPE_FACET.get(artifact_type),
                    ),
                    None,
                )
            except ValueError as exc:
                return None, str(exc)
        if new_set is not None or new_order is not None:
            return None, (
                f"{src_name} has no id6, so it cannot take a Set or Order in its name; "
                "pass --to-id6 to convert it to the clustered form"
            )

    m_wt_d = _WALKTHROUGH_DATED_RE.match(src_name)
    if m_wt_d:
        date_str = m_wt_d.group("date")
        slug = _core.kebab(new_slug) if new_slug else m_wt_d.group("slug")
        return f"{date_str}-{slug}-walkthrough.md", None

    m_wt_b = _WALKTHROUGH_BARE_RE.match(src_name)
    if m_wt_b:
        slug = _core.kebab(new_slug) if new_slug else m_wt_b.group("slug")
        return f"{slug}-walkthrough.md", None

    m_dated = _DATED_SLUG_FACET_RE.match(src_name)
    if m_dated:
        date_str = m_dated.group("date")
        slug = _core.kebab(new_slug) if new_slug else m_dated.group("slug")
        facet = m_dated.group("facet")
        ext = f".{facet}.md" if facet else ".md"
        return f"{date_str}-{slug}{ext}", None

    # Free-form filename fallback
    if new_slug:
        clean_slug = _core.kebab(new_slug)
        if src_name.endswith(".md"):
            return f"{clean_slug}.md", None
        return f"{clean_slug}", None

    return None, f"unable to parse and compute new name for {src_name}"


def plan_reference_rewrites(
    repo_root: Path, old_name: str, new_name: str
) -> List[RefEdit]:
    """Find all inbound references to rewrite (IPD 68fuf-sop72 E-04: delegates to the ONE unified matcher).

    Full name + whole stem (covers range shorthand) + legacy prefix, map-driven and hyphen-
    boundaried; a bare id6/setid is never touched. Signature kept (single old->new) by wrapping it
    into a one-entry name_map.
    """

    return _refs.plan_reference_rewrites(repo_root, {old_name: new_name})


def plan_reference_rewrites_with_warnings(
    repo_root: Path, old_name: str, new_name: str
) -> Tuple[List[RefEdit], List[str]]:
    """Find inbound references and collect shared legacy prefix warnings (delegates to unified matcher)."""
    return _refs.plan_reference_rewrites_with_warnings(repo_root, {old_name: new_name})


def apply_reference_rewrites(edits: List[RefEdit]) -> None:
    """Apply reference rewrites (unified applier: full-name first, then hyphen-boundaried stem)."""

    _refs.apply_reference_rewrites(edits, prefix=".aw-ref-")


def _meta_target_for_file(
    file_path: Path,
    artifact_type: Optional[str],
    *,
    repo_root: Optional[Path] = None,
    fallback_id6: Optional[str] = None,
) -> Tuple[Path, object, str, Optional[str], str]:
    """Resolve repo root, project context, plural record type, target id6, and records-rel path."""
    if repo_root is not None:
        rroot: Path = repo_root
    else:
        cand_root = _core.repo_root_of(file_path)
        if cand_root.is_dir():
            rroot = cand_root
        else:
            rroot = _proj_ctx.record_git_root(file_path) or file_path.resolve().parent
    ctx = _meta.legacy_context(rroot)
    records_root = Path(ctx.logical_roots["records"])
    _, plural = _meta._normalize_legacy_types(artifact_type, file_path, records_root)
    target_id6 = _read_existing_id6(file_path, plural)
    if not target_id6:
        m_id = _UNIFORM_RE.match(file_path.name)
        if m_id:
            target_id6 = m_id.group("id6")
    if not target_id6:
        target_id6 = fallback_id6
    try:
        rel_path = file_path.resolve().relative_to(records_root.resolve()).as_posix()
    except ValueError:
        rel_path = file_path.name
    return (
        rroot,
        ctx,
        plural,
        target_id6,
        rel_path,
    )


def _rename_metadata_events(
    text: str,
    rec_type: str,
    rel_path: str,
    *,
    existing_id6: Optional[str],
    set_id: Optional[str] = None,
    order: Optional[int] = None,
    id6: Optional[str] = None,
) -> List[dict]:
    """The `artifact_meta.append` events for a rename's Set/Order update and id6 injection.

    Pure: builds events and writes nothing. Emits `op: "set"` only for fields already present in
    ``text`` (a `- Set:` / `- Order:` metadata bullet, or `Set:` in the `aw-prompt` comment), and
    `op: "checkpoint"` for ``id6`` when the file declares no id6 yet (IPD 88div-fin86 E-04).
    """
    events: List[dict] = []
    set_fields: dict = {}
    if rec_type == "prompts":
        if _meta.has_prompt_metadata_comment(text):
            first_line = text.split("\n", 1)[0]
            if set_id is not None and _meta.read_text(
                first_line, record_type="prompt"
            ).fields.get("set"):
                set_fields["set"] = str(set_id)
        else:
            if set_id is not None and _has_set_bullet(text):
                set_fields["set"] = str(set_id)
            if order is not None and _has_order_bullet(text):
                set_fields["order"] = int(order)
    else:
        if set_id is not None and _has_set_bullet(text):
            set_fields["set"] = str(set_id)
        if order is not None and _has_order_bullet(text):
            set_fields["order"] = int(order)

    if set_fields:
        events.append({"op": "set", "fields": set_fields})

    if id6 is not None and existing_id6 is None:
        cp_fields: dict = {"id": id6}
        if rec_type == "prompts" and set_id is not None:
            first_line = text.split("\n", 1)[0]
            if not _meta.read_text(first_line, record_type="prompt").fields.get("set"):
                cp_fields["set"] = str(set_id)
        events.append({"op": "checkpoint", "path": rel_path, "fields": cp_fields})
    return events


def _id6_write_message(
    artifact_type: Optional[str],
    id6: str,
    target_name: str,
    *,
    preview: bool,
    src: Optional[Path] = None,
) -> str:
    """The preview/apply line describing WHERE the id6 is recorded in-file (IPD `76pux-ber13` E-04).

    Exists so the message cannot describe a destination the writer does not use: a prompt's id6 goes
    into the single `<!-- aw-prompt: ... -->` comment, every other type gets a `- Id:` bullet. The
    NON-PROMPT wording is byte-identical to what shipped before (`would inject '- Id: x' into y` /
    `injected '- Id: x' into y`), deliberately: the spec conversion's own tests assert that literal
    text, and this plan must not change specs' behavior at all.

    A PROMPT WITH NO METADATA COMMENT IS REPORTED HONESTLY rather than claimed as a write. 6 of the 17
    measured prompts have no leading comment, and `artifact_meta.inject_prompt_metadata_id6`
    deliberately refuses to mint one (adding a line above the body is the very purity violation this
    repair removes), so such a file keeps its id6 in the FILENAME only and the message says exactly
    that.
    """
    if artifact_type == "prompts":
        has_comment = True
        if src is not None:
            try:
                has_comment = _meta.has_prompt_metadata_comment(
                    src.read_text(encoding="utf-8")
                )
            except OSError:
                has_comment = False
        if not has_comment:
            verb = "would record" if preview else "recorded"
            return (
                f"{verb} id6 {id6} in the FILENAME ONLY of {target_name} "
                f"(no aw-prompt metadata comment to write it into; one is NOT added, because a new "
                f"line above the prompt body would violate the prompt-purity contract)"
            )
        verb = "would write" if preview else "wrote"
        return (
            f"{verb} 'Id: {id6}' into the aw-prompt metadata comment of {target_name}"
        )
    if src is not None:
        try:
            _src_text = src.read_text(encoding="utf-8")
        except OSError:
            _src_text = ""
        if _meta.read_mirror_id6(_src_text):
            verb = "would write" if preview else "wrote"
            return (
                f"{verb} YAML mirror 'id: {id6}' and metadata log meta/{id6}.jsonl "
                f"for {target_name}"
            )
        _src_bullets = _metadata_bullets(_src_text)
        if not (_src_bullets.get("Status") or _src_bullets.get("Date")):
            # 74kef-yox53: mirrors `run_rename_generic`'s metadata write, which writes no bullet into a
            # file that has no bullet block. The message must not claim a write that will not happen.
            verb = "would record" if preview else "recorded"
            return (
                f"{verb} id6 {id6} in the FILENAME ONLY of {target_name} (no '- Status:'/'- Date:' "
                "metadata bullets to add '- Id:' beside; one is NOT added under the heading, because "
                "that would put metadata into the document body)"
            )
    verb = "would inject" if preview else "injected"
    return f"{verb} '- Id: {id6}' into {target_name}"


def _read_existing_id6(
    file_path: Path, artifact_type: Optional[str] = None
) -> Optional[str]:
    """Return the id6 a file already declares, or None (IPD 88div-fin86 E-04 idempotence read).

    Checks post-cutover in-file mirrors (YAML and ``<!-- aw-managed-prompt: ... -->`` via
    ``artifact_meta.read_mirror_id6``) first, then falls back to legacy ``<!-- aw-prompt: ... -->``
    comments for prompts and ``- Id:`` bullets for other record types.
    """
    try:
        text = file_path.read_text(encoding="utf-8")
    except OSError:
        return None
    mirror_id = _meta.read_mirror_id6(text)
    if mirror_id:
        return mirror_id
    if artifact_type == "prompts":
        if not _meta.has_prompt_metadata_comment(text):
            return None
        # Only line 1 holds the comment; a body `- Id:` bullet is not a declaration.
        declared = _meta.read_text(text.split("\n", 1)[0], record_type="prompt").id6
        return declared if _core.is_valid_artifact_id(declared or "") else None
    return _bullet_id6(text)


def log_format_id6(
    file_path: Path, repo_root: Path, artifact_type: Optional[str] = None
) -> Optional[str]:
    """The id6 of the record at ``file_path`` when it has a `meta/<id6>.jsonl` log, else None.

    Dormancy gate of `50hof-pes59` (spec `45xew-rij49` C10a): before the cutover no record has a log, so this
    returns None and every caller keeps its legacy behavior. The id6 is read from the post-cutover
    in-file mirror (`id:` front matter or the staged-prompt comment), a legacy `- Id:` bullet, or a
    uniform filename, and counts only if `artifact_meta._storage_format` reports `log` for it.
    """
    records_root = Path(_proj_ctx.project_records_dir(Path(repo_root).resolve()))
    if not (records_root / "meta").is_dir():
        return None
    candidates: List[str] = []
    try:
        head = file_path.read_text(encoding="utf-8")[:4096]
    except OSError:
        head = ""
    mirror_id = _meta.read_mirror_id6(head)
    if mirror_id:
        candidates.append(mirror_id)
    existing = _read_existing_id6(file_path, artifact_type)
    if existing:
        candidates.append(existing)
    m_name = _UNIFORM_RE.match(file_path.name)
    if m_name:
        candidates.append(m_name.group("id6"))
    for cand in candidates:
        if _meta._storage_format(records_root, cand) == "log":
            return cand
    return None


def append_log_rename(
    repo_root: Path,
    id6: str,
    *,
    verb: str,
    new_path: Optional[Path],
    set_fields: Optional[dict] = None,
    tool: Optional[str] = None,
    dry_run: bool = False,
) -> Tuple[str, Optional[str]]:
    """Append ONE append to a log-format record: a `rename` event, then a `set` of changed Set/Order.

    Spec `45xew-rij49` 4.2 PATH HISTORY: the `rename` event carries ``verb`` (`rename`, `group` or
    `archive`) and the NEW records-root-relative ``path`` only; the previous path is the prior
    path-bearing event in `seq` order. ``new_path=None`` writes no `rename` event (the file did not
    move), only the `set`. Raises ``ValueError``/``RuntimeError`` when the log refuses the append, so a
    caller can pre-validate with ``dry_run=True`` before it moves any file. Returns the log's
    repo-relative path and an optional warning (the change was recorded but a later step failed).
    """
    ctx = _meta.legacy_context(repo_root)
    records_root = Path(ctx.logical_roots["records"])
    events: List[dict] = []
    if new_path is not None:
        try:
            rel = new_path.resolve().relative_to(records_root.resolve()).as_posix()
        except ValueError as exc:
            raise ValueError(
                f"cannot record a rename event for {id6}: {new_path.name} is outside the records root"
            ) from exc
        events.append({"op": "rename", "verb": verb, "path": rel})
    log_rel = _rel_to_repo(records_root / "meta" / f"{id6}.jsonl", repo_root)
    if set_fields:
        # Only a CHANGED field the record's type registers is set (spec 4.2: "the `set` of any
        # changed `set` or `order` field"); a backlog item, for example, has no `order`.
        st = _meta.read(id6, project_context=ctx)
        known = set(_meta.REGISTRY.get(st.type, {}))
        current = {"set": st.set_id, "order": st.order_nn}
        changed = {
            k: v for k, v in set_fields.items() if k in known and current.get(k) != v
        }
        if changed:
            events.append({"op": "set", "fields": changed})
    if not events:
        return log_rel, None
    res = _meta.append(
        id6,
        events,
        dry_run=dry_run,
        project_context=ctx,
        actor={"tool": tool or f"aw {verb}"},
    )
    if isinstance(res, dict) and res.get("committed") is False and not dry_run:
        raise RuntimeError(str(res.get("error") or f"log append for {id6} failed"))
    warning = res.get("warning") if isinstance(res, dict) else None
    return log_rel, warning


_PINNED_PERMALINK_RE = re.compile(r"/(?:blob|tree|raw)/[0-9a-f]{7,40}/")


def find_unrewritable_path_citations(
    repo_root: Path, old_name: str, src_dir: Path
) -> List[Tuple[str, str]]:
    """Find full-PATH citations of ``old_name`` whose directory differs from the file's real dir.

    IPD 88div-fin86 E-05: a ``--to-id6`` rename keeps the file in ``src_dir`` and only changes the
    FILENAME, so the standard full-name substitution correctly rewrites a full-path citation whose
    directory equals ``src_dir``. But a citation that names a DIFFERENT directory (e.g. a stale or
    hand-typed path) cannot be safely auto-rewritten by a filename-only substitution: replacing the
    filename would leave a still-wrong directory. These are surfaced fail-loud so an operator fixes
    them by hand. Returns a list of (repo-relative-file, cited-path) pairs.
    """
    src_dir_rel = _core.repo_relative_posix(src_dir, repo_root)
    # A path-citation is a run of path chars ending in `/<old_name>`.
    path_re = re.compile(r"[A-Za-z0-9._/\-]*/" + re.escape(old_name))
    out: List[Tuple[str, str]] = []
    for f in _core.iter_scan_files(
        repo_root, _core.REFERENCE_SCAN_ROOTS, _core._REFERENCE_TEXT_SUFFIXES
    ):
        try:
            text = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        text, _ = _refs._mask_fenced_code(text)
        for m in path_re.finditer(text):
            cited = m.group(0)
            # A permalink pinned to a commit (`.../blob/<sha>/...`) names the file AS IT WAS at that
            # commit and stays correct forever, so it is neither stale nor something to rewrite.
            if _PINNED_PERMALINK_RE.search(cited):
                continue
            cited_dir = cited[: -(len(old_name) + 1)]  # strip `/<old_name>`
            # Normalize a leading `./` and compare the directory tail against the real dir.
            norm = cited_dir.lstrip("./")
            if (
                norm
                and not src_dir_rel.endswith(norm)
                and not norm.endswith(src_dir_rel)
            ):
                rel_f = _rel_to_repo(f, repo_root)
                out.append((rel_f, cited))
    return out


def _existing_type_id6s(repo_root: Path, artifact_type: str) -> set:
    """Every id6 already used by any artifact of ``artifact_type`` (mint collision set, E-04).

    Scans that type's on-disk names for a clustered id6 AND each file's declared identity
    (post-cutover YAML/staged-prompt mirrors via ``artifact_meta.read_mirror_id6``, legacy
    ``aw-prompt`` comments for prompts, and legacy ``- Id:`` metadata bullets), so a freshly
    minted id6 never collides with an existing artifact.
    """
    ids: set = set()
    try:
        for p, text in selectors._iter_files(repo_root, artifact_type):
            m_name = _UNIFORM_RE.match(p.name)
            if m_name:
                ids.add(m_name.group("id6"))
            mirror_id = _meta.read_mirror_id6(text)
            if mirror_id:
                ids.add(mirror_id)
                continue
            if artifact_type == "prompts":
                if _meta.has_prompt_metadata_comment(text):
                    declared = _meta.read_text(
                        text.split("\n", 1)[0], record_type="prompt"
                    ).id6
                    if declared and _core.is_valid_artifact_id(declared):
                        ids.add(declared)
            else:
                declared = _bullet_id6(text)
                if declared:
                    ids.add(declared)
    except Exception:
        pass
    return ids


def _has_to_id6_metadata(text: str, artifact_type: str, plural: str) -> bool:
    """True when an unlogged file carries metadata bullets or a prompt metadata comment."""
    if artifact_type == "prompts" or plural == "prompts":
        return _meta.has_prompt_metadata_comment(text)
    bullets = _metadata_bullets(text)
    return bool(bullets.get("Status") or bullets.get("Date"))


def _fields_for_to_id6_create(
    text: str,
    registry_type: str,
    *,
    inject_id6: str,
    new_set: Optional[str],
    new_order: Optional[int],
    resolved_set: Optional[str] = None,
) -> dict:
    """Map parsed legacy metadata into registry-valid ``artifact_meta.create`` fields."""
    reg = _meta.REGISTRY.get(registry_type, {})
    parsed = _meta.read_text(text, record_type=registry_type)
    fields: dict = {}

    if parsed.title and "title" in reg:
        fields["title"] = parsed.title

    if "status" in reg:
        status_val = parsed.status
        if not status_val and parsed.legacy_raw_status:
            toks = parsed.legacy_raw_status.strip().split()
            if toks:
                status_val = toks[0].lower()
        if status_val:
            fields["status"] = status_val
        else:
            fields["status"] = "pending" if registry_type == "prompt" else "draft"

    kind_target = {
        "prompt": "prompt_kind",
        "ipd": "plan_role",
        "backlog": "work_kind",
        "research": "research_kind",
    }.get(registry_type)

    for raw_k, raw_v in (parsed.fields or {}).items():
        if raw_v is None:
            continue
        fk = raw_k
        if fk in ("date", "created") and "created_day" in reg:
            fk = "created_day"
        elif fk == "kind" and kind_target and kind_target in reg:
            fk = kind_target
        if fk in ("id", "type", "status", "path") or fk in fields:
            continue
        fdef = reg.get(fk)
        if fdef is None or fdef.ownership == "path-event":
            continue
        if fdef.value_type == "integer":
            try:
                fields[fk] = int(str(raw_v).strip())
            except (ValueError, TypeError):
                continue
        elif fdef.value_type == "string list":
            if isinstance(raw_v, list):
                vals = [str(x).strip() for x in raw_v if str(x).strip()]
            else:
                vals = [t.strip() for t in str(raw_v).split(",") if t.strip()]
            if vals:
                fields[fk] = vals
        elif fdef.value_type == "closed enum":
            cand = str(raw_v).strip().lower()
            if cand and (fdef.allowed_values is None or cand in fdef.allowed_values):
                fields[fk] = cand
        elif fdef.value_type == "structured dependency list":
            if isinstance(raw_v, list):
                fields[fk] = raw_v
            else:
                sval = str(raw_v).strip()
                if sval:
                    fields[fk] = sval
        else:
            sval = str(raw_v).strip()
            if sval:
                fields[fk] = sval

    if "set" in reg:
        if new_set:
            fields["set"] = _core.kebab(new_set)
        elif resolved_set:
            fields["set"] = resolved_set
        elif parsed.set_id:
            fields["set"] = parsed.set_id
        else:
            fields["set"] = _naming.derive_mnemonic_set_id(
                parsed.title or "item", default="item", forbidden_ids={inject_id6}
            )

    if "order" in reg:
        if new_order is not None:
            fields["order"] = int(new_order)
        elif parsed.order_nn is not None:
            fields["order"] = int(parsed.order_nn)
        elif "order" not in fields:
            fields["order"] = 1

    return fields


def _group_set_fields(set_id: str, order: Optional[int]) -> dict:
    """The `op: "set"` fields a regroup writes: the Set, plus the Order when one was resolved."""
    fields: dict = {"set": str(set_id)}
    if order is not None:
        fields["order"] = int(order)
    return fields


def _mutation_ref_edits(repo_root: Path, edits: List[RefEdit]) -> Tuple:
    return tuple(
        MutationRefEdit(
            file=_rel_to_repo(e.file, repo_root)
            if isinstance(e.file, Path)
            else str(e.file),
            kind=e.kind,
            old=e.old,
            new=e.new,
            hits=e.hits,
        )
        for e in edits
    )


def _log_refusal(location: str, exc: Exception, emit_human: bool) -> "MutationResult":
    msg = f"error: the record's event log refused the change: {exc}"
    if emit_human:
        print(msg)
    return MutationResult(
        2,
        diagnostics=(
            MutationDiagnostic(
                location=location,
                rule="meta-validation-error",
                detail=msg,
                severity="error",
            ),
        ),
    )


def move_with_log_event(
    repo_root: Path,
    id6: str,
    src: Path,
    dst: Path,
    *,
    verb: str,
    set_fields: Optional[dict] = None,
) -> Tuple[List[str], Optional[str]]:
    """Move one log-format record and append its `rename` event (plus any changed Set/Order).

    The append is validated with a dry run before the move, the file is moved, then the event is
    appended; if that append still fails the move is undone, so the file and its log never disagree.
    Returns the repo-relative touched paths (old, new, log) and an optional post-commit warning.
    """
    moved = src.resolve() != dst.resolve()
    new_path = dst if moved else None
    append_log_rename(
        repo_root,
        id6,
        verb=verb,
        new_path=new_path,
        set_fields=set_fields,
        dry_run=True,
    )
    touched: List[str] = []
    mv_src = ""
    mv_dst = ""
    if moved:
        src_rel = _rel_to_repo(src, repo_root)
        dst_rel = _rel_to_repo(dst, repo_root)
        mv_src, mv_dst = git_mv_args(repo_root, src, dst)
        _core.git_mv(repo_root, mv_src, mv_dst)
        touched.extend([src_rel, dst_rel])
    try:
        log_rel, warning = append_log_rename(
            repo_root, id6, verb=verb, new_path=new_path, set_fields=set_fields
        )
    except Exception:
        if moved:
            _core.git_mv(repo_root, mv_dst, mv_src)
        raise
    if not moved:
        touched.append(_rel_to_repo(dst, repo_root))
    touched.append(log_rel)
    return touched, warning


def _apply_log_rename(
    repo_root: Path,
    id6: str,
    src: Path,
    dst: Path,
    *,
    new_set: Optional[str],
    new_order: Optional[int],
    ref_edits: List[RefEdit],
    warnings: List[str],
    emit_human: bool,
    yes: bool,
) -> "MutationResult":
    """`aw rename` on a log-format record (IPD `50hof-pes59` E-02, spec `45xew-rij49` 4.2, AC-31).

    One append: a `rename` event (verb `rename`, the new records-root-relative path) and, when Set or
    Order changed, a `set` of them. No rename-ledger line is written: the event replaces it.
    """
    set_fields: dict = {}
    if new_set is not None:
        set_fields["set"] = new_set
    if new_order is not None:
        set_fields["order"] = int(new_order)
    try:
        touched, warning = move_with_log_event(
            repo_root, id6, src, dst, verb="rename", set_fields=set_fields
        )
    except (ValueError, RuntimeError) as exc:
        return _log_refusal(src.name, exc, emit_human)
    if emit_human and src.resolve() != dst.resolve():
        print(f"renamed {touched[0]} -> {touched[1]}")
    notes: List[str] = []
    if warning:
        msg = f"warning: {warning}"
        if emit_human:
            print(msg)
        notes.append(msg)
    for w in warnings:
        if emit_human:
            print(w)
        notes.append(w)
    if ref_edits:
        ref_edits = _refs.filter_test_edits_interactive(
            repo_root, ref_edits, yes=yes or not emit_human
        )
    if ref_edits:
        apply_reference_rewrites(ref_edits)
        for e in ref_edits:
            rel_f = _rel_to_repo(e.file, repo_root)
            if emit_human:
                print(f"rewrote {e.hits}x '{e.old}' -> '{e.new}' in {rel_f}")
            touched.append(rel_f)
    moved = src.resolve() != dst.resolve()
    target = MutationTarget(
        old_path=_rel_to_repo(src, repo_root),
        new_path=_rel_to_repo(dst, repo_root),
        id6=id6,
        kind="rename" if moved else "update",
        detail=f"-> {dst.name}" if moved else (f"Set: {new_set}" if new_set else ""),
    )
    return MutationResult(
        0,
        _dedup(touched),
        targets=(target,),
        applied=True,
        ref_edits=_mutation_ref_edits(repo_root, ref_edits),
        diagnostics=(),
        notes=tuple(notes),
    )


def run_rename_generic(
    args: argparse.Namespace, artifact_type: str, *, emit_human: Optional[bool] = None
) -> "MutationResult":
    """Universal rename execution engine for an artifact type.

    selfcommit 48puy-fir16 E-03: RETURNS a ``MutationResult`` (rc + touched/index paths); performs NO
    commit itself. The caller (``_run_noun_verb`` dispatch) places the self-commit offer ONCE."""
    if emit_human is None:
        emit_human = getattr(args, "emit_human", True)
    repo_root = _resolve_repo_root(args)
    selector = getattr(args, "id", None) or getattr(args, "selector", None)
    if isinstance(selector, list):
        selector = selector[0] if selector else None

    if not selector:
        msg = "error: at least one <id6>, <setid>, or <path> is required"
        if emit_human:
            print(msg)
        return MutationResult(
            2,
            diagnostics=(
                MutationDiagnostic(
                    location="selector",
                    rule="missing-target",
                    detail=msg,
                    severity="error",
                ),
            ),
        )

    # IPD 88voj-juv93 E-07: apply the kind-aware ambiguity policy through the unified resolver. `rename`
    # mutates ONE file, so a UNIQUE-id collision or an unforced substring multi-match REFUSES with
    # the candidate list; a setid selecting several is unusual for rename and, absent --force, also
    # refuses rather than silently renaming an arbitrary member.
    paths, amb_err = selectors.resolve_for_mutation(
        repo_root, artifact_type, selector, force=bool(getattr(args, "force", False))
    )
    if amb_err:
        msg = f"error: {amb_err}"
        if emit_human:
            print(msg)
        return MutationResult(
            2,
            diagnostics=(
                MutationDiagnostic(
                    location=str(selector),
                    rule="ambiguous-selector",
                    detail=msg,
                    severity="error",
                ),
            ),
        )
    if len(paths) > 1 and not bool(getattr(args, "force", False)):
        cand = "\n  ".join(_rel_to_repo(p, repo_root) for p in paths)
        msg = (
            f"error: selector '{selector}' matched multiple files; rename targets one "
            f"(pass --force to rename the first, or use a unique id6):\n  {cand}"
        )
        if emit_human:
            print(msg)
        return MutationResult(
            2,
            diagnostics=(
                MutationDiagnostic(
                    location=str(selector),
                    rule="multiple-targets",
                    detail=msg,
                    severity="error",
                ),
            ),
        )
    src = paths[0].resolve()
    if not src.exists():
        msg = f"error: no {artifact_type} artifact matched '{selector}'"
        if emit_human:
            print(msg)
        return MutationResult(
            2,
            diagnostics=(
                MutationDiagnostic(
                    location=str(selector),
                    rule="not-found",
                    detail=msg,
                    severity="error",
                ),
            ),
        )

    new_slug = getattr(args, "slug", None)
    new_set = getattr(args, "set", None)
    new_order = getattr(args, "order", None)
    to_id6 = bool(getattr(args, "to_id6", False))
    apply = bool(getattr(args, "apply", False))
    update_refs = not bool(getattr(args, "no_refs", False))
    # IPD 50hof-pes59 E-02: a record with a `meta/<id6>.jsonl` log records the rename as a `rename` event
    # (dormant: None for every record before the cutover, which keeps the legacy path below).
    log_id6 = log_format_id6(src, repo_root, artifact_type)

    # Validate explicit --set via config.validate_setid_for_authoring BEFORE locking or mutating
    # (spec 76yeh-wib20 R2.1-R2.6). Non-`--set` renames preserve grandfathered pre-cutover set IDs.
    setid_notes: List[str] = []
    if new_set is not None:
        from agent_workflows import config as _config

        if new_set == "":
            msg = f"error: aw rename {artifact_type}: --set must not be empty"
            if emit_human:
                print(msg)
            return MutationResult(
                2,
                diagnostics=(
                    MutationDiagnostic(
                        location="set",
                        rule="setid-mnemonic-error",
                        detail=msg,
                        severity="error",
                    ),
                ),
            )
        own_id_for_set = log_id6 or _read_existing_id6(src, artifact_type)
        if not own_id_for_set:
            m_src_uni = _UNIFORM_RE.match(src.name)
            if m_src_uni:
                own_id_for_set = m_src_uni.group("id6")
        set_err, set_warn = _config.validate_setid_for_authoring(
            repo_root,
            new_set,
            verb=f"aw rename {artifact_type}",
            own_id=own_id_for_set,
        )
        if set_err:
            msg = f"error: {set_err}"
            if emit_human:
                print(msg)
            rule_name = (
                "setid-length-error"
                if "character maximum" in set_err
                else "setid-mnemonic-error"
            )
            return MutationResult(
                2,
                diagnostics=(
                    MutationDiagnostic(
                        location="set",
                        rule=rule_name,
                        detail=msg,
                        severity="error",
                    ),
                ),
            )
        if set_warn:
            warn_msg = f"note: {set_warn}"
            if emit_human:
                print(warn_msg)
            setid_notes.append(warn_msg)

    # IPD 88div-fin86 E-04 / spec 76yeh-wib20 R3.3: reuse an existing ID (idempotent, never re-mint);
    # otherwise allocate in the repo's configured issuance_mode (lock-free on preview; holding
    # artifact_allocation_lock across occupancy scan, mint, git_mv, and _meta.create on --apply).
    existing_for_to_id6 = (
        (log_id6 or _read_existing_id6(src, artifact_type)) if to_id6 else None
    )
    needs_to_id6_mint = to_id6 and not existing_for_to_id6

    def _plan_rename_step(
        *,
        minted_id6: Optional[str],
        inject_id6: Optional[str],
        forbidden_set_ids: Optional[Iterable[str]] = None,
    ) -> Tuple[
        Optional[str],
        Optional[Path],
        List[RefEdit],
        List[str],
        List[Tuple[str, str]],
        Optional[MutationResult],
    ]:
        target_name, err = compute_target_name(
            src.name,
            artifact_type,
            new_slug=new_slug,
            new_set=new_set,
            new_order=new_order,
            to_id6=to_id6,
            mint_id6=minted_id6,
            forbidden_set_ids=forbidden_set_ids,
        )
        if err:
            msg = f"error: {err}"
            if emit_human:
                print(msg)
            return (
                None,
                None,
                [],
                [],
                [],
                MutationResult(
                    2,
                    diagnostics=(
                        MutationDiagnostic(
                            location=src.name,
                            rule="target-name-error",
                            detail=msg,
                            severity="error",
                        ),
                    ),
                ),
            )
        assert target_name is not None
        target_dst = src.parent / target_name
        if target_dst.resolve() != src.resolve() and target_dst.exists():
            msg = f"error: destination file already exists: {target_dst.name}"
            if emit_human:
                print(msg)
            return (
                None,
                None,
                [],
                [],
                [],
                MutationResult(
                    2,
                    diagnostics=(
                        MutationDiagnostic(
                            location=target_dst.name,
                            rule="destination-exists",
                            detail=msg,
                            severity="error",
                        ),
                    ),
                ),
            )
        edits, warns = (
            plan_reference_rewrites_with_warnings(repo_root, src.name, target_name)
            if update_refs
            else ([], [])
        )
        edits, in_flight_notes = _refs.filter_in_flight_plan_edits(repo_root, edits)
        all_warns = list(warns) + in_flight_notes
        unrewr: List[Tuple[str, str]] = []
        if to_id6 and update_refs and src.name != target_name:
            unrewr = find_unrewritable_path_citations(repo_root, src.name, src.parent)
        return target_name, target_dst, edits, all_warns, unrewr, None

    def _finish_unrewritable_refusal(
        unrewr: List[Tuple[str, str]],
    ) -> MutationResult:
        diags: List[MutationDiagnostic] = []
        for rel_f, cited in unrewr:
            msg = (
                f"error: full-path citation '{cited}' in {rel_f} names a different directory "
                f"than the file; cannot auto-rewrite. Fix it by hand, then retry."
            )
            if emit_human:
                print(msg)
            diags.append(
                MutationDiagnostic(
                    location=rel_f,
                    rule="unrewritable-citation",
                    detail=msg,
                    severity="error",
                )
            )
        return MutationResult(2, diagnostics=tuple(diags))

    if not apply:
        minted_id6: Optional[str] = existing_for_to_id6 if to_id6 else None
        inject_id6: Optional[str] = None
        forbidden_sets: Optional[set] = None
        if needs_to_id6_mint:
            alloc_existing = _existing_type_id6s(repo_root, artifact_type)
            if new_set:
                alloc_existing.add(new_set)
            try:
                minted_id6 = _core.allocate_artifact_id(
                    repo_root, existing=alloc_existing, hold_lock=False
                )
            except _core.ArtifactIdAllocationError as exc:
                msg = f"error: {exc}"
                if emit_human:
                    print(msg)
                return MutationResult(
                    2,
                    diagnostics=(
                        MutationDiagnostic(
                            location=src.name,
                            rule="id-allocation-error",
                            detail=msg,
                            severity="error",
                        ),
                    ),
                )
            inject_id6 = minted_id6
            forbidden_sets = (
                _core.global_artifact_ids(repo_root) | alloc_existing | {minted_id6}
            )
        elif to_id6 and minted_id6:
            forbidden_sets = _core.global_artifact_ids(repo_root) | {minted_id6}

        new_name, dst, ref_edits, warnings, unrewritable, plan_err = _plan_rename_step(
            minted_id6=minted_id6,
            inject_id6=inject_id6,
            forbidden_set_ids=forbidden_sets,
        )
        if plan_err is not None:
            return plan_err
        assert new_name is not None and dst is not None

        if emit_human:
            print(f"--- would rename {_rel_to_repo(src, repo_root)} -> {new_name} ---")
        preview_notes: List[str] = list(setid_notes)
        if to_id6 and inject_id6:
            msg = (
                "--- "
                + _id6_write_message(
                    artifact_type, inject_id6, new_name, preview=True, src=src
                )
                + " ---"
            )
            if emit_human:
                print(msg)
            preview_notes.append(msg)
        elif to_id6 and minted_id6:
            existing_label = (
                f"'Id: {minted_id6}' in the aw-prompt metadata comment"
                if artifact_type == "prompts"
                else f"'- Id: {minted_id6}'"
            )
            msg = f"--- reuses existing {existing_label} (no re-mint) ---"
            if emit_human:
                print(msg)
            preview_notes.append(msg)
        for w in warnings:
            if emit_human:
                print(w)
            preview_notes.append(w)
        if update_refs:
            for e in ref_edits:
                rel_f = _rel_to_repo(e.file, repo_root)
                if emit_human:
                    print(
                        f"--- would rewrite {e.hits}x '{e.old}' -> '{e.new}' in {rel_f} ---"
                    )
        for rel_f, cited in unrewritable:
            msg = (
                f"--- WARNING: full-path citation '{cited}' in {rel_f} names a different "
                f"directory and cannot be auto-rewritten; fix it by hand ---"
            )
            if emit_human:
                print(msg)
            preview_notes.append(msg)
        preview_target_id6 = minted_id6 or _read_existing_id6(src, artifact_type) or ""
        if not preview_target_id6:
            m_id = _UNIFORM_RE.match(src.name)
            if m_id:
                preview_target_id6 = m_id.group("id6")
        if src.resolve() != dst.resolve():
            target = MutationTarget(
                old_path=_rel_to_repo(src, repo_root),
                new_path=_rel_to_repo(dst, repo_root),
                id6=preview_target_id6,
                kind="rename",
                detail=f"-> {new_name}",
            )
        else:
            target = MutationTarget(
                old_path=_rel_to_repo(src, repo_root),
                new_path=_rel_to_repo(dst, repo_root),
                id6=preview_target_id6,
                kind="update",
                detail=f"Set: {new_set}" if new_set else "",
            )
        preview_ref_edits = _mutation_ref_edits(repo_root, ref_edits)
        return MutationResult(
            0,
            touched_paths=(),
            targets=(target,),
            applied=False,
            ref_edits=preview_ref_edits,
            diagnostics=(),
            notes=tuple(preview_notes),
        )

    def _apply_unlogged_move_and_create(
        *,
        minted_id6: Optional[str],
        inject_id6: Optional[str],
        dst: Path,
        new_name: str,
    ) -> Tuple[List[str], List[str], Optional[MutationResult]]:
        touched_local: List[str] = []
        moved = src.resolve() != dst.resolve()
        src_rel = _rel_to_repo(src, repo_root)
        dst_rel = _rel_to_repo(dst, repo_root)
        mv_src = ""
        mv_dst = ""
        if moved:
            mv_src, mv_dst = git_mv_args(repo_root, src, dst)
            _core.git_mv(repo_root, mv_src, mv_dst)
            touched_local.append(src_rel)
            touched_local.append(dst_rel)
        else:
            touched_local.append(dst_rel)

        notes_local: List[str] = list(setid_notes)
        if new_set is not None or new_order is not None or inject_id6 is not None:
            try:
                dst_text: Optional[str] = dst.read_text(encoding="utf-8")
            except OSError:
                dst_text = None
            if dst_text is not None:
                m_rroot, m_ctx, m_type, m_target, m_rel = _meta_target_for_file(
                    dst, artifact_type, repo_root=repo_root, fallback_id6=inject_id6
                )
                if inject_id6 is not None:
                    records_root = Path(m_ctx.logical_roots["records"])
                    registry_type, plural = _meta._normalize_legacy_types(
                        artifact_type, dst, records_root
                    )
                    if registry_type == "roadmaps":
                        registry_type = "roadmap"
                    if _has_to_id6_metadata(dst_text, artifact_type, plural):
                        if not registry_type or registry_type not in _meta.REGISTRY:
                            if moved:
                                _core.git_mv(repo_root, mv_dst, mv_src)
                            return (
                                [],
                                [],
                                _log_refusal(
                                    src.name,
                                    ValueError(
                                        f"unknown artifact registry type {registry_type!r} for {artifact_type!r}"
                                    ),
                                    emit_human,
                                ),
                            )
                        m_dst_uni = _UNIFORM_RE.match(new_name)
                        resolved_target_set = (
                            m_dst_uni.group("set") if m_dst_uni else None
                        )
                        create_fields = _fields_for_to_id6_create(
                            dst_text,
                            registry_type,
                            inject_id6=inject_id6,
                            new_set=new_set,
                            new_order=new_order,
                            resolved_set=resolved_target_set,
                        )
                        clean_body = _meta.strip_legacy_metadata_for_create(
                            dst_text, registry_type
                        )
                        try:
                            create_res = _meta.create(
                                inject_id6,
                                registry_type,
                                create_fields,
                                clean_body,
                                destination=m_rel,
                                dry_run=False,
                                overwrite=True,
                                project_context=m_ctx,
                                actor={"tool": "aw rename"},
                            )
                        except Exception as exc:
                            if moved:
                                _core.git_mv(repo_root, mv_dst, mv_src)
                            return [], [], _log_refusal(src.name, exc, emit_human)
                        if not (
                            isinstance(create_res, dict) and create_res.get("committed")
                        ):
                            if moved:
                                _core.git_mv(repo_root, mv_dst, mv_src)
                            err_msg = (
                                create_res.get("error")
                                if isinstance(create_res, dict)
                                else None
                            ) or f"log creation for {inject_id6} did not commit"
                            return (
                                [],
                                [],
                                _log_refusal(
                                    src.name, RuntimeError(str(err_msg)), emit_human
                                ),
                            )
                        touched_local.append(
                            _rel_to_repo(
                                records_root / "meta" / f"{inject_id6}.jsonl", repo_root
                            )
                        )
                else:
                    m_events = _rename_metadata_events(
                        dst_text,
                        m_type,
                        m_rel,
                        existing_id6=_read_existing_id6(dst, m_type),
                        set_id=_core.kebab(new_set) if new_set else None,
                        order=new_order,
                        id6=inject_id6,
                    )
                    if m_events:
                        _meta.append(
                            _meta.file_id6(dst, m_target),
                            m_events,
                            project_context=m_ctx,
                            actor={"tool": "aw rename"},
                        )
            if moved and emit_human:
                print(f"renamed {src_rel} -> {dst_rel}")
            if inject_id6 is not None:
                msg = _id6_write_message(
                    artifact_type, inject_id6, dst.name, preview=False, src=dst
                )
                if emit_human:
                    print(msg)
                notes_local.append(msg)
            touched_local.append(_rel_to_repo(dst, repo_root))
        elif moved and emit_human:
            print(f"renamed {src_rel} -> {dst_rel}")
        return touched_local, notes_local, None

    if needs_to_id6_mint:
        try:
            with _core.artifact_allocation_lock(repo_root):
                alloc_existing = _existing_type_id6s(repo_root, artifact_type)
                if new_set:
                    alloc_existing.add(new_set)
                minted_id6 = _core.allocate_artifact_id(
                    repo_root, existing=alloc_existing, hold_lock=False
                )
                inject_id6 = minted_id6
                forbidden_sets = (
                    _core.global_artifact_ids(repo_root) | alloc_existing | {minted_id6}
                )
                new_name, dst, ref_edits, warnings, unrewritable, plan_err = (
                    _plan_rename_step(
                        minted_id6=minted_id6,
                        inject_id6=inject_id6,
                        forbidden_set_ids=forbidden_sets,
                    )
                )
                if plan_err is not None:
                    return plan_err
                assert new_name is not None and dst is not None
                if unrewritable:
                    return _finish_unrewritable_refusal(unrewritable)
                touched, applied_notes, apply_err = _apply_unlogged_move_and_create(
                    minted_id6=minted_id6,
                    inject_id6=inject_id6,
                    dst=dst,
                    new_name=new_name,
                )
                if apply_err is not None:
                    return apply_err
        except _core.ArtifactIdAllocationError as exc:
            msg = f"error: {exc}"
            if emit_human:
                print(msg)
            return MutationResult(
                2,
                diagnostics=(
                    MutationDiagnostic(
                        location=src.name,
                        rule="id-allocation-error",
                        detail=msg,
                        severity="error",
                    ),
                ),
            )
    else:
        minted_id6 = existing_for_to_id6 if to_id6 else None
        inject_id6 = None
        forbidden_sets = (
            (_core.global_artifact_ids(repo_root) | {minted_id6})
            if (to_id6 and minted_id6)
            else None
        )
        new_name, dst, ref_edits, warnings, unrewritable, plan_err = _plan_rename_step(
            minted_id6=minted_id6,
            inject_id6=inject_id6,
            forbidden_set_ids=forbidden_sets,
        )
        if plan_err is not None:
            return plan_err
        assert new_name is not None and dst is not None
        if unrewritable:
            return _finish_unrewritable_refusal(unrewritable)
        if log_id6 is not None:
            return _apply_log_rename(
                repo_root,
                log_id6,
                src,
                dst,
                new_set=_core.kebab(new_set) if new_set else None,
                new_order=new_order,
                ref_edits=ref_edits if update_refs else [],
                warnings=setid_notes + warnings,
                emit_human=emit_human,
                yes=bool(getattr(args, "yes", False)),
            )
        touched, applied_notes, apply_err = _apply_unlogged_move_and_create(
            minted_id6=minted_id6,
            inject_id6=inject_id6,
            dst=dst,
            new_name=new_name,
        )
        if apply_err is not None:
            return apply_err

    src_rel = _rel_to_repo(src, repo_root)
    dst_rel = _rel_to_repo(dst, repo_root)

    for w in warnings:
        if emit_human:
            print(w)
        applied_notes.append(w)
    if update_refs and ref_edits:
        ref_edits = _refs.filter_test_edits_interactive(
            repo_root,
            ref_edits,
            yes=bool(getattr(args, "yes", False)) or not emit_human,
        )
    if update_refs and ref_edits:
        apply_reference_rewrites(ref_edits)
        for e in ref_edits:
            rel_f = _rel_to_repo(e.file, repo_root)
            if emit_human:
                print(f"rewrote {e.hits}x '{e.old}' -> '{e.new}' in {rel_f}")
            touched.append(rel_f)

    applied_target_id6 = minted_id6 or _read_existing_id6(dst, artifact_type) or ""
    if not applied_target_id6:
        m_id = _UNIFORM_RE.match(dst.name)
        if m_id:
            applied_target_id6 = m_id.group("id6")
    if src.resolve() != dst.resolve():
        target = MutationTarget(
            old_path=src_rel,
            new_path=dst_rel,
            id6=applied_target_id6,
            kind="rename",
            detail=f"-> {dst.name}",
        )
    else:
        target = MutationTarget(
            old_path=_rel_to_repo(src, repo_root),
            new_path=_rel_to_repo(dst, repo_root),
            id6=applied_target_id6,
            kind="update",
            detail=f"Set: {new_set}" if new_set else "",
        )
    mutation_applied_ref_edits = _mutation_ref_edits(
        repo_root, ref_edits if update_refs else []
    )
    return MutationResult(
        0,
        _dedup(touched),
        targets=(target,),
        applied=True,
        ref_edits=mutation_applied_ref_edits,
        diagnostics=(),
        notes=tuple(applied_notes),
    )


def run_group_generic(
    args: argparse.Namespace,
    artifact_type: str,
    emit_human: Optional[bool] = None,
) -> "MutationResult":
    """Universal set assignment / group execution engine for an artifact type."""
    if emit_human is None:
        emit_human = not (getattr(args, "agent", False) or getattr(args, "json", False))
    repo_root = _resolve_repo_root(args)
    raw_selectors = (
        getattr(args, "ids", None)
        or getattr(args, "selector", None)
        or [getattr(args, "id", None)]
    )
    if isinstance(raw_selectors, str):
        raw_selectors = [raw_selectors]
    selectors_list = [s.strip() for s in (raw_selectors or []) if s and s.strip()]

    if not selectors_list:
        msg = "error: at least one <id6>, <setid>, or <path> is required"
        if emit_human:
            print(msg)
        return MutationResult(
            2,
            diagnostics=(
                MutationDiagnostic(
                    location="selectors",
                    rule="missing-target",
                    detail=msg,
                    severity="error",
                ),
            ),
        )

    new_set = getattr(args, "set", None)
    if not new_set or not new_set.strip():
        msg = "error: --set <set-id> is required"
        if emit_human:
            print(msg)
        return MutationResult(
            2,
            diagnostics=(
                MutationDiagnostic(
                    location="set",
                    rule="missing-set",
                    detail=msg,
                    severity="error",
                ),
            ),
        )

    from agent_workflows import config as _config

    _setid_err, _setid_warn = _config.validate_setid_for_authoring(
        repo_root, new_set, verb=f"aw group {artifact_type}"
    )
    if _setid_err:
        msg = f"error: {_setid_err}"
        if emit_human:
            print(msg)
        rule_name = (
            "setid-length-error"
            if "character maximum" in _setid_err
            else "setid-mnemonic-error"
        )
        return MutationResult(
            2,
            diagnostics=(
                MutationDiagnostic(
                    location="set",
                    rule=rule_name,
                    detail=msg,
                    severity="error",
                ),
            ),
        )
    set_k = new_set
    group_notes: List[str] = []
    if _setid_warn:
        msg = f"note: {_setid_warn}"
        if emit_human:
            print(msg)
        group_notes.append(msg)
    start_order = getattr(args, "order", None)
    apply = bool(getattr(args, "apply", False))
    update_refs = not bool(getattr(args, "no_refs", False))
    rename_files = bool(getattr(args, "rename", False))

    targets: List[Tuple[Path, Path, Optional[int]]] = []
    all_edits: List[RefEdit] = []
    all_warnings: List[str] = []

    for i, sel in enumerate(selectors_list):
        src = find_target_record(repo_root, artifact_type, sel)
        if src is None or not src.exists():
            msg = f"error: no {artifact_type} artifact matched '{sel}'"
            if emit_human:
                print(msg)
            return MutationResult(
                2,
                diagnostics=(
                    MutationDiagnostic(
                        location=str(sel),
                        rule="not-found",
                        detail=msg,
                        severity="error",
                    ),
                ),
            )
        order_val = (start_order + i) if start_order is not None else None
        if rename_files:
            new_name, err = compute_target_name(
                src.name,
                artifact_type,
                new_set=set_k,
                new_order=order_val,
            )
            if err:
                # 73vim-jey31 D2: a name the verb cannot re-cluster is REFUSED, not silently kept. The old
                # `new_name = src.name` reported a successful group whose `--rename` half did nothing.
                msg = f"error: cannot --rename {src.name}: {err}"
                if emit_human:
                    print(msg)
                return MutationResult(
                    2,
                    diagnostics=(
                        MutationDiagnostic(
                            location=src.name,
                            rule="target-name-error",
                            detail=msg,
                            severity="error",
                        ),
                    ),
                )
            assert new_name is not None
            dst = src.parent / new_name
        else:
            dst = src

        if dst.resolve() != src.resolve() and dst.exists():
            msg = f"error: destination file already exists: {dst.name}"
            if emit_human:
                print(msg)
            return MutationResult(
                2,
                diagnostics=(
                    MutationDiagnostic(
                        location=dst.name,
                        rule="destination-exists",
                        detail=msg,
                        severity="error",
                    ),
                ),
            )

        targets.append((src, dst, order_val))
        if update_refs and src.name != dst.name:
            edits, warns = plan_reference_rewrites_with_warnings(
                repo_root, src.name, dst.name
            )
            all_edits.extend(edits)
            for w in warns:
                if w not in all_warnings:
                    all_warnings.append(w)
    # IPD 18nit-muh29 E-03: never rewrite citations inside an in-flight plan (live begin receipt).
    all_edits, _in_flight_notes = _refs.filter_in_flight_plan_edits(
        repo_root, all_edits
    )
    for w in _in_flight_notes:
        if w not in all_warnings:
            all_warnings.append(w)

    if not apply:
        preview_targets: List[MutationTarget] = []
        for src, dst, _order_val in targets:
            src_rel = _rel_to_repo(src, repo_root)
            dst_rel = _rel_to_repo(dst, repo_root)
            t_id6 = _read_existing_id6(src, artifact_type) or ""
            if not t_id6:
                m_id = _UNIFORM_RE.match(src.name)
                if m_id:
                    t_id6 = m_id.group("id6")
            if src.resolve() != dst.resolve():
                if emit_human:
                    print(f"--- would rename {src_rel} -> {dst.name} ---")
                preview_targets.append(
                    MutationTarget(
                        old_path=src_rel,
                        new_path=dst_rel,
                        id6=t_id6,
                        kind="rename",
                        detail=f"-> {dst.name}",
                    )
                )
            if emit_human:
                print(f"--- would set metadata Set: {set_k} in {src_rel} ---")
            preview_targets.append(
                MutationTarget(
                    old_path=src_rel,
                    new_path=dst_rel if src.resolve() != dst.resolve() else src_rel,
                    id6=t_id6,
                    kind="update",
                    detail=f"Set: {set_k}",
                )
            )
        for w in all_warnings:
            if emit_human:
                print(w)
            group_notes.append(w)
        if update_refs:
            for e in all_edits:
                rel_f = _rel_to_repo(e.file, repo_root)
                if emit_human:
                    print(
                        f"--- would rewrite {e.hits}x '{e.old}' -> '{e.new}' in {rel_f} ---"
                    )
        mutation_edits = _mutation_ref_edits(repo_root, all_edits)
        return MutationResult(
            0,
            touched_paths=(),
            targets=tuple(preview_targets),
            applied=False,
            ref_edits=mutation_edits,
            diagnostics=(),
            notes=tuple(group_notes),
        )

    # Pre-flight validate every target on disk before any git_mv or file write.
    for src, _dst, order_val in targets:
        try:
            g_rroot, g_ctx, g_type, g_target, _g_rel = _meta_target_for_file(
                src, artifact_type, repo_root=repo_root
            )
            _meta.append(
                _meta.file_id6(src, g_target),
                [{"op": "set", "fields": _group_set_fields(set_k, order_val)}],
                project_context=g_ctx,
                actor={"tool": "aw group"},
                dry_run=True,
            )
        except ValueError as exc:
            msg = f"error: {exc}"
            if emit_human:
                print(msg)
            return MutationResult(
                2,
                diagnostics=(
                    MutationDiagnostic(
                        location=_rel_to_repo(src, repo_root),
                        rule="meta-validation-error",
                        detail=msg,
                        severity="error",
                    ),
                ),
            )

    # Apply changes
    touched: List[str] = []
    applied_targets: List[MutationTarget] = []
    for src, dst, order_val in targets:
        t_id6 = _read_existing_id6(src, artifact_type) or ""
        if not t_id6:
            m_id = _UNIFORM_RE.match(src.name)
            if m_id:
                t_id6 = m_id.group("id6")
        # IPD 50hof-pes59 E-03: a record with a `meta/<id6>.jsonl` log records the regroup in its log, one
        # append of a `rename` event (verb `group`, the new path) and a `set` of the changed Set/Order
        # (spec 45xew-rij49 4.2). Dormant before the cutover: no record has a log.
        log_id6 = log_format_id6(src, repo_root, artifact_type)
        if log_id6 is not None:
            moved = src.resolve() != dst.resolve()
            log_set: dict = {"set": set_k}
            if order_val is not None:
                log_set["order"] = int(order_val)
            try:
                log_touched, log_warning = move_with_log_event(
                    repo_root, log_id6, src, dst, verb="group", set_fields=log_set
                )
            except (ValueError, RuntimeError) as exc:
                return _log_refusal(src.name, exc, emit_human)
            if emit_human:
                if moved:
                    print(f"renamed {log_touched[0]} -> {log_touched[1]}")
                print(f"set Set: {set_k} in {log_touched[-1]}")
            if log_warning:
                group_notes.append(f"warning: {log_warning}")
            touched.extend(log_touched)
            src_rel = _rel_to_repo(src, repo_root)
            dst_rel = _rel_to_repo(dst, repo_root)
            applied_targets.append(
                MutationTarget(
                    old_path=src_rel,
                    new_path=dst_rel,
                    id6=log_id6,
                    kind="rename" if moved else "update",
                    detail=f"-> {dst.name}" if moved else f"Set: {set_k}",
                )
            )
            continue
        if src.resolve() != dst.resolve():
            src_rel = _rel_to_repo(src, repo_root)
            dst_rel = _rel_to_repo(dst, repo_root)
            mv_src, mv_dst = git_mv_args(repo_root, src, dst)
            _core.git_mv(repo_root, mv_src, mv_dst)
            if emit_human:
                print(f"renamed {src_rel} -> {dst_rel}")
            touched.append(src_rel)
            touched.append(dst_rel)
            applied_targets.append(
                MutationTarget(
                    old_path=src_rel,
                    new_path=dst_rel,
                    id6=t_id6,
                    kind="rename",
                    detail=f"-> {dst.name}",
                )
            )
        g_rroot, g_ctx, g_type, g_target, _g_rel = _meta_target_for_file(
            dst, artifact_type, repo_root=repo_root
        )
        _meta.append(
            _meta.file_id6(dst, g_target),
            [{"op": "set", "fields": _group_set_fields(set_k, order_val)}],
            project_context=g_ctx,
            actor={"tool": "aw group"},
        )
        dst_rel = _rel_to_repo(dst, repo_root)
        if emit_human:
            print(f"set metadata Set: {set_k} in {dst_rel}")
        touched.append(dst_rel)
        applied_targets.append(
            MutationTarget(
                old_path=dst_rel,
                new_path=dst_rel,
                id6=t_id6,
                kind="update",
                detail=f"Set: {set_k}",
            )
        )

    for w in all_warnings:
        if emit_human:
            print(w)
        group_notes.append(w)
    if update_refs and all_edits:
        all_edits = _refs.filter_test_edits_interactive(
            repo_root,
            all_edits,
            yes=bool(getattr(args, "yes", False)) or not emit_human,
        )
    if update_refs and all_edits:
        apply_reference_rewrites(all_edits)
        for e in all_edits:
            rel_f = _rel_to_repo(e.file, repo_root)
            if emit_human:
                print(f"rewrote {e.hits}x '{e.old}' -> '{e.new}' in {rel_f}")
            touched.append(rel_f)

    applied_mutation_edits = _mutation_ref_edits(
        repo_root, all_edits if update_refs else []
    )
    return MutationResult(
        0,
        _dedup(touched),
        targets=tuple(applied_targets),
        applied=True,
        ref_edits=applied_mutation_edits,
        diagnostics=(),
        notes=tuple(group_notes),
    )


def run_rename_backlog(
    args: argparse.Namespace, emit_human: Optional[bool] = None
) -> "MutationResult":
    return run_rename_generic(args, "backlog", emit_human=emit_human)


def run_rename_specs(
    args: argparse.Namespace, emit_human: Optional[bool] = None
) -> "MutationResult":
    return run_rename_generic(args, "specs", emit_human=emit_human)


def run_rename_prompts(
    args: argparse.Namespace, emit_human: Optional[bool] = None
) -> "MutationResult":
    return run_rename_generic(args, "prompts", emit_human=emit_human)


def run_rename_walkthroughs(
    args: argparse.Namespace, emit_human: Optional[bool] = None
) -> "MutationResult":
    return run_rename_generic(args, "walkthroughs", emit_human=emit_human)


def run_rename_roadmaps(
    args: argparse.Namespace, emit_human: Optional[bool] = None
) -> "MutationResult":
    return run_rename_generic(args, "roadmaps", emit_human=emit_human)


def run_rename_releases(
    args: argparse.Namespace, emit_human: Optional[bool] = None
) -> "MutationResult":
    return run_rename_generic(args, "releases", emit_human=emit_human)


def run_rename_other(
    args: argparse.Namespace, emit_human: Optional[bool] = None
) -> "MutationResult":
    return run_rename_generic(args, "other", emit_human=emit_human)


def run_group_backlog(
    args: argparse.Namespace, emit_human: Optional[bool] = None
) -> "MutationResult":
    return run_group_generic(args, "backlog", emit_human=emit_human)


def run_group_specs(
    args: argparse.Namespace, emit_human: Optional[bool] = None
) -> "MutationResult":
    return run_group_generic(args, "specs", emit_human=emit_human)


def run_group_prompts(
    args: argparse.Namespace, emit_human: Optional[bool] = None
) -> "MutationResult":
    return run_group_generic(args, "prompts", emit_human=emit_human)


def run_group_walkthroughs(
    args: argparse.Namespace, emit_human: Optional[bool] = None
) -> "MutationResult":
    return run_group_generic(args, "walkthroughs", emit_human=emit_human)


def run_group_roadmaps(
    args: argparse.Namespace, emit_human: Optional[bool] = None
) -> "MutationResult":
    return run_group_generic(args, "roadmaps", emit_human=emit_human)


def run_group_releases(
    args: argparse.Namespace, emit_human: Optional[bool] = None
) -> "MutationResult":
    return run_group_generic(args, "releases", emit_human=emit_human)


def run_group_other(
    args: argparse.Namespace, emit_human: Optional[bool] = None
) -> "MutationResult":
    return run_group_generic(args, "other", emit_human=emit_human)
