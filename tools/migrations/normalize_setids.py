#!/usr/bin/env python3
"""Standalone SetID normalizer for metadata-v2 repositories.

Renames legacy id6-shaped SetIDs (``set == id`` or SetIDs matching/embedding a
known artifact id6) - and optionally SetIDs longer than 14 characters - into
unique, <= 14-character mnemonic SetIDs across filenames, companion ``.data``
directories, metadata logs (``.aw/records/meta/*.jsonl``), and exact filename
citations.

Intended to run BEFORE ``convert_id6_to_id10.py`` on repositories that already
completed ``m0001`` (``metadata_schema: 2``) before mnemonic SetID naming was
introduced, so ``convert_id6_to_id10.py`` never rewrites a SetID into an id10.

Runs in dry-run preview mode by default; pass ``--apply`` to write changes.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import sys
import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Set, Tuple

from tools.migrations import convert_id6_to_id10 as _conv
from tools.migrations import m0001_renames as _renames

# Uniform clustered artifact/review filename prefix:
#   YYYYMMDD-<setid>-<NN>-<id10|id6><rest>
_CLUSTERED_PARTS_RE = re.compile(
    rf"\A(\d{{8}})-([a-z0-9][a-z0-9-]*?)-(\d{{2,3}})-({_conv.ID10_PATTERN}|[0-9a-z]{{6}})([-.].*)\Z",
    re.ASCII,
)

# Matches review / companion files that embed only a SetID without a trailing id token
# (none expected in v2, but guarded via clustered prefix above).


def _collect_meta_records(
    records_roots: Sequence[Path],
) -> Tuple[
    Dict[str, Dict[str, Any]],
    Set[str],
    Set[str],
]:
    """Read all meta/*.jsonl logs and return (records_by_id, all_artifact_ids, all_sets)."""
    records: Dict[str, Dict[str, Any]] = {}
    all_ids: Set[str] = set()
    all_sets: Set[str] = set()

    id6s, id10s = _conv.discover_ids(records_roots)
    all_ids.update(id6s)
    all_ids.update(id10s)

    for root in records_roots:
        meta_dir = root / "meta"
        if not meta_dir.is_dir():
            continue
        for mp in sorted(meta_dir.glob("*.jsonl")):
            aid = mp.stem
            all_ids.add(aid)
            cur_set: Optional[str] = None
            cur_path: Optional[str] = None
            cur_title: str = ""
            cur_desc: str = ""
            cur_type: str = ""
            for raw_line in mp.read_text(encoding="utf-8").splitlines():
                raw = raw_line.strip()
                if not raw:
                    continue
                try:
                    ev = json.loads(raw)
                except ValueError:
                    continue
                if not isinstance(ev, dict):
                    continue
                if isinstance(ev.get("path"), str) and ev["path"]:
                    cur_path = ev["path"]
                if isinstance(ev.get("to_path"), str) and ev["to_path"]:
                    cur_path = ev["to_path"]
                if isinstance(ev.get("set"), str) and ev["set"]:
                    cur_set = ev["set"]
                fields = ev.get("fields")
                if isinstance(fields, dict):
                    if isinstance(fields.get("set"), str) and fields["set"]:
                        cur_set = fields["set"]
                    if isinstance(fields.get("title"), str) and fields["title"]:
                        cur_title = fields["title"]
                    if (
                        isinstance(fields.get("short_description"), str)
                        and fields["short_description"]
                    ):
                        cur_desc = fields["short_description"]
                    if isinstance(fields.get("type"), str) and fields["type"]:
                        cur_type = fields["type"]
            if cur_set:
                all_sets.add(cur_set)
            records[aid] = {
                "id": aid,
                "set": cur_set,
                "path": cur_path,
                "title": cur_title,
                "short_description": cur_desc,
                "type": cur_type,
                "records_root": root,
                "meta_path": mp,
            }

    return records, all_ids, all_sets


def _set_needs_normalization(
    set_id: str,
    member_ids: Set[str],
    all_artifact_ids: Set[str],
    *,
    include_over14: bool,
) -> bool:
    if not set_id:
        return False
    if set_id in member_ids or set_id in all_artifact_ids:
        return True
    if _renames._embedded_artifact_id(set_id, all_artifact_ids) is not None:
        return True
    if (
        _conv.ID6_RE.match(set_id)
        and any(c.isdigit() for c in set_id)
        and any(c.isalpha() for c in set_id)
    ):
        return True
    if include_over14 and len(set_id) > _renames._SETID_MAX_CHARS:
        return True
    return False


def _slug_from_path(rel_path: Optional[str], fallback: str) -> str:
    if not rel_path:
        return fallback
    name = Path(rel_path).name
    m = _CLUSTERED_PARTS_RE.match(name)
    if m:
        rest = m.group(5).lstrip("-")
        # Strip type facet (.ipd.md, .spec.md, .backlog.md, etc.)
        slug = rest.split(".", 1)[0]
        if slug:
            return slug
    return Path(rel_path).stem or fallback


def _build_set_context(
    old_set: str,
    members: Sequence[Dict[str, Any]],
) -> Tuple[str, str, str]:
    """Return (lead_rel_path, lead_slug, prompt_text) for naming ``old_set``."""
    lead = members[0]
    lead_rel = str(lead.get("path") or old_set)
    lead_slug = _slug_from_path(lead.get("path"), old_set)

    lines: List[str] = [f"Set members ({len(members)}):"]
    for m in members[:8]:
        title = m.get("title") or m.get("short_description") or ""
        lines.append(
            f"- [{m.get('type') or 'artifact'}] {m.get('path') or m['id']}: {title}"
        )

    # Include an excerpt of the lead file when available for richer context.
    lead_path = lead.get("path")
    root = lead.get("records_root")
    if isinstance(lead_path, str) and isinstance(root, Path):
        full = root / lead_path
        if full.is_file():
            try:
                body = full.read_text(encoding="utf-8", errors="replace")[:1800]
                lines.append("\nLead artifact excerpt:\n" + body)
            except OSError:
                pass
    return lead_rel, lead_slug, "\n".join(lines)


def _load_set_map(path: Path) -> Dict[str, str]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise TypeError(f"{path}: expected JSON object mapping old_set -> new_set")
    out: Dict[str, str] = {}
    for k, v in raw.items():
        if not isinstance(k, str) or not isinstance(v, str):
            raise ValueError(f"{path}: non-string entry {k!r}: {v!r}")
        out[k] = v
    return out


def _plan_set_mapping(
    records: Mapping[str, Dict[str, Any]],
    all_artifact_ids: Set[str],
    all_sets: Set[str],
    *,
    include_over14: bool,
    use_llm: bool,
    workers: int,
    preset: Optional[Dict[str, str]] = None,
    chat_fn: Optional[Callable[[Sequence[Mapping[str, str]], float], str]] = None,
) -> Dict[str, str]:
    by_set: Dict[str, List[Dict[str, Any]]] = {}
    for rec in records.values():
        sid = rec.get("set")
        if sid:
            by_set.setdefault(sid, []).append(rec)

    targets: List[Tuple[str, List[Dict[str, Any]]]] = []
    for old_set in sorted(by_set):
        members = sorted(by_set[old_set], key=lambda r: (r.get("path") or "", r["id"]))
        member_ids = {m["id"] for m in members}
        if _set_needs_normalization(
            old_set, member_ids, all_artifact_ids, include_over14=include_over14
        ):
            targets.append((old_set, members))

    if not targets:
        return {}

    # Claim all retained (already-conforming) SetIDs so newly generated SetIDs never collide.
    target_set_names = {s for s, _ in targets}
    claimed: Set[str] = set(all_sets) - target_set_names
    lock = threading.Lock()
    mapping: Dict[str, str] = {}

    if preset:
        for old_set, _ in targets:
            cand = preset.get(old_set)
            if cand:
                err = _renames._validate_generated_setid(
                    cand, own_id=old_set, existing_artifact_ids=all_artifact_ids
                )
                if err is not None:
                    raise ValueError(
                        f"preset SetID {cand!r} for {old_set!r} invalid: {err}"
                    )
                if cand in claimed:
                    raise ValueError(f"preset SetID {cand!r} for {old_set!r} collides")
                claimed.add(cand)
                mapping[old_set] = cand

    remaining = [(s, ms) for s, ms in targets if s not in mapping]
    if not remaining:
        return mapping

    resolved_chat = chat_fn
    if resolved_chat is None and use_llm:
        cfg = _renames._resolve_setid_llm_config()
        if cfg is not None:

            def _call(msgs: Sequence[Mapping[str, str]], temp: float) -> str:
                return _renames._call_setid_llm(cfg, msgs, temperature=temp)

            resolved_chat = _call

    def _name_one(item: Tuple[str, List[Dict[str, Any]]]) -> Tuple[str, str]:
        old_set, members = item
        lead_rel, lead_slug, ctx_text = _build_set_context(old_set, members)
        if resolved_chat is not None:
            new_set = _renames._generate_one_setid(
                rel_path=lead_rel,
                slug=lead_slug,
                text=ctx_text,
                own_id=old_set,
                existing_artifact_ids=all_artifact_ids,
                claimed_set_ids=claimed,
                lock=lock,
                chat_fn=resolved_chat,
            )
        else:
            new_set = _renames._deterministic_unique_setid(
                lead_slug,
                own_id=old_set,
                existing_artifact_ids=all_artifact_ids,
                claimed_set_ids=claimed,
                lock=lock,
            )
        return old_set, new_set

    if resolved_chat is not None and workers > 1 and len(remaining) > 1:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            for old_set, new_set in pool.map(_name_one, remaining):
                mapping[old_set] = new_set
    else:
        for item in remaining:
            old_set, new_set = _name_one(item)
            mapping[old_set] = new_set

    return mapping


def _rewrite_clustered_name(name: str, set_map: Mapping[str, str]) -> Optional[str]:
    m = _CLUSTERED_PARTS_RE.match(name)
    if not m:
        return None
    date_part, old_set, nn_part, aid_part, rest = m.groups()
    new_set = set_map.get(old_set)
    if new_set is None:
        return None
    return f"{date_part}-{new_set}-{nn_part}-{aid_part}{rest}"


def _rewrite_string_paths(
    val: str,
    basename_re: Optional[re.Pattern[str]],
    basename_map: Mapping[str, str],
) -> str:
    if basename_re is None:
        return val
    return basename_re.sub(lambda m: basename_map[m.group(0)], val)


def _rewrite_meta_event(
    ev: Dict[str, Any],
    set_map: Mapping[str, str],
    rel_path_map: Mapping[str, str],
    basename_re: Optional[re.Pattern[str]],
    basename_map: Mapping[str, str],
) -> bool:
    changed = False

    if isinstance(ev.get("set"), str) and ev["set"] in set_map:
        ev["set"] = set_map[ev["set"]]
        changed = True

    for pkey in ("path", "from_path", "to_path"):
        pval = ev.get(pkey)
        if isinstance(pval, str):
            if pval in rel_path_map:
                ev[pkey] = rel_path_map[pval]
                changed = True
            elif basename_re is not None:
                upd = _rewrite_string_paths(pval, basename_re, basename_map)
                if upd != pval:
                    ev[pkey] = upd
                    changed = True

    fields = ev.get("fields")
    if isinstance(fields, dict):
        fset = fields.get("set")
        if isinstance(fset, str) and fset in set_map:
            fields["set"] = set_map[fset]
            changed = True

        grad = fields.get("graduated_to")
        if isinstance(grad, str) and grad in set_map:
            fields["graduated_to"] = set_map[grad]
            changed = True
        elif isinstance(grad, list):
            new_grad = [set_map.get(x, x) if isinstance(x, str) else x for x in grad]
            if new_grad != grad:
                fields["graduated_to"] = new_grad
                changed = True

        if basename_re is not None:
            for lkey in ("scope_paths", "evidence", "carrier_evidence"):
                lval = fields.get(lkey)
                if isinstance(lval, str):
                    upd = _rewrite_string_paths(lval, basename_re, basename_map)
                    if upd != lval:
                        fields[lkey] = upd
                        changed = True
                elif isinstance(lval, list):
                    new_list = [
                        _rewrite_string_paths(x, basename_re, basename_map)
                        if isinstance(x, str)
                        else x
                        for x in lval
                    ]
                    if new_list != lval:
                        fields[lkey] = new_list
                        changed = True

            oos = fields.get("out_of_scope_paths")
            if isinstance(oos, list):
                for entry in oos:
                    if isinstance(entry, dict) and isinstance(entry.get("path"), str):
                        upd = _rewrite_string_paths(
                            entry["path"], basename_re, basename_map
                        )
                        if upd != entry["path"]:
                            entry["path"] = upd
                            changed = True

    return changed


def run_normalization(
    repo: Path,
    *,
    apply: bool = False,
    include_over14: bool = False,
    records_only: bool = False,
    use_llm: bool = True,
    workers: int = 12,
    map_in: Optional[Path] = None,
    map_out: Optional[Path] = None,
    allow_dirty: bool = False,
    chat_fn: Optional[Callable[[Sequence[Mapping[str, str]], float], str]] = None,
) -> int:
    repo = repo.resolve()
    if not repo.is_dir():
        print(f"error: repository path does not exist: {repo}", file=sys.stderr)
        return 2

    use_git = _conv.is_git_repo(repo)
    if apply and use_git and not allow_dirty and _conv.git_is_dirty(repo):
        print(
            "error: git working tree is dirty; commit/stash changes or pass --allow-dirty",
            file=sys.stderr,
        )
        return 2

    records_roots = _conv.find_records_roots(repo)
    if not records_roots:
        print(
            f"error: no .aw/records or companion records/ found under {repo}",
            file=sys.stderr,
        )
        return 2

    records, all_artifact_ids, all_sets = _collect_meta_records(records_roots)
    preset = _load_set_map(map_in) if map_in else None
    set_map = _plan_set_mapping(
        records,
        all_artifact_ids,
        all_sets,
        include_over14=include_over14,
        use_llm=use_llm,
        workers=workers,
        preset=preset,
        chat_fn=chat_fn,
    )

    if map_out is not None:
        map_out.parent.mkdir(parents=True, exist_ok=True)
        map_out.write_text(
            json.dumps(set_map, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

    if not set_map:
        mode = "APPLIED" if apply else "DRY-RUN"
        print(f"[{mode}] {repo}: 0 SetIDs require normalization.")
        return 0

    # 1. Plan file and companion .data directory renames under records_roots.
    file_renames: List[Tuple[Path, Path]] = []
    rel_path_map: Dict[str, str] = {}
    basename_map: Dict[str, str] = {}

    for root in records_roots:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [
                d for d in dirnames if d not in {"meta", "untracked", "comms", ".git"}
            ]
            for fname in sorted(filenames):
                new_fname = _rewrite_clustered_name(fname, set_map)
                if new_fname is None or new_fname == fname:
                    continue
                src = Path(dirpath) / fname
                dst = src.with_name(new_fname)
                file_renames.append((src, dst))
                rel_src = src.relative_to(root).as_posix()
                rel_dst = dst.relative_to(root).as_posix()
                rel_path_map[rel_src] = rel_dst
                basename_map[fname] = new_fname

    dir_renames: List[Tuple[Path, Path]] = []
    for dpath in _conv.iter_companion_data_dirs(records_roots):
        new_dname = _rewrite_clustered_name(dpath.name, set_map)
        if new_dname is not None and new_dname != dpath.name:
            dst = dpath.with_name(new_dname)
            dir_renames.append((dpath, dst))
            basename_map[dpath.name] = new_dname

    # Collision check before touching disk.
    rename_sources = {src for src, _ in file_renames} | {src for src, _ in dir_renames}
    seen_dests: Dict[Path, Path] = {}
    for src, dst in [*file_renames, *dir_renames]:
        if dst in seen_dests:
            print(
                f"error: rename collision: {seen_dests[dst].relative_to(repo)} and "
                f"{src.relative_to(repo)} both map to {dst.relative_to(repo)}",
                file=sys.stderr,
            )
            return 2
        if dst.exists() and dst not in rename_sources:
            print(
                f"error: destination already exists: {dst.relative_to(repo)} "
                f"(from {src.relative_to(repo)})",
                file=sys.stderr,
            )
            return 2
        seen_dests[dst] = src

    basename_re: Optional[re.Pattern[str]] = None
    if basename_map:
        ordered = sorted(basename_map.keys(), key=len, reverse=True)
        basename_re = re.compile("|".join(re.escape(k) for k in ordered))

    # 2. Plan metadata log rewrites.
    content_edits: List[Tuple[Path, str, int]] = []
    meta_paths_set: Set[Path] = set()
    meta_edited = 0
    for root in records_roots:
        meta_dir = root / "meta"
        if not meta_dir.is_dir():
            continue
        for mp in sorted(meta_dir.glob("*.jsonl")):
            meta_paths_set.add(mp)
            raw_text = mp.read_text(encoding="utf-8")
            out_lines: List[str] = []
            file_changed = False
            for line in raw_text.splitlines(keepends=True):
                stripped = line.strip()
                if not stripped:
                    out_lines.append(line)
                    continue
                try:
                    ev = json.loads(stripped)
                except ValueError:
                    out_lines.append(line)
                    continue
                if isinstance(ev, dict) and _rewrite_meta_event(
                    ev, set_map, rel_path_map, basename_re, basename_map
                ):
                    file_changed = True
                    nl = "\n" if line.endswith("\n") else ""
                    out_lines.append(
                        json.dumps(ev, sort_keys=True, separators=(",", ":")) + nl
                    )
                else:
                    out_lines.append(line)
            if file_changed:
                content_edits.append((mp, "".join(out_lines), 1))
                meta_edited += 1

    # 3. Plan exact filename reference rewrites across tracked text files.
    ipd_text_pairs: Dict[Path, Tuple[str, str]] = {}
    ref_files_edited = 0
    total_ref_hits = 0
    if basename_re is not None:
        candidates = _conv.iter_target_files(
            repo, records_roots, records_only=records_only, use_git=use_git
        )
        for path in candidates:
            if path in meta_paths_set or _conv.is_probably_binary(path):
                continue
            try:
                with path.open("r", encoding="utf-8", newline="") as fh:
                    original = fh.read()
            except (UnicodeDecodeError, OSError):
                continue
            updated, count = basename_re.subn(
                lambda m: basename_map[m.group(0)], original
            )
            if count > 0:
                content_edits.append((path, updated, count))
                ref_files_edited += 1
                total_ref_hits += count
                if path.name.endswith(".ipd.md") and _conv.is_under_any(
                    path, records_roots
                ):
                    ipd_text_pairs[path] = (original, updated)

    # Keep orchestrator coverage fingerprints valid when an IPD body's filename refs change.
    _conv._refresh_ipd_coverage_fingerprints(
        content_edits, ipd_text_pairs, records_roots
    )

    if apply:
        for path, updated, _ in content_edits:
            with path.open("w", encoding="utf-8", newline="") as fh:
                fh.write(updated)
        for src, dst in file_renames:
            src.rename(dst)
        for src, dst in dir_renames:
            src.rename(dst)

    mode = "APPLIED" if apply else "DRY-RUN"
    print(f"[{mode}] {repo}")
    print(f"  SetIDs mapped:      {len(set_map)}")
    print(f"  meta logs edited:   {meta_edited}")
    print(f"  files renamed:      {len(file_renames)}")
    if dir_renames:
        print(f"  dirs renamed:       {len(dir_renames)}")
    print(f"  ref files edited:   {ref_files_edited} ({total_ref_hits} filename refs)")
    if map_out is not None:
        print(f"  mapping written:    {map_out}")
    return 0


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Normalize legacy id6-shaped (and optionally >14-char) SetIDs on a "
            "metadata-v2 repository before id6->id10 conversion."
        )
    )
    parser.add_argument("repo", nargs="?", default=".", help="Target repository root.")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write changes and rename files in place (default: dry-run).",
    )
    parser.add_argument(
        "--include-over14",
        action="store_true",
        help="Also rename SetIDs longer than 14 characters.",
    )
    parser.add_argument(
        "--records-only",
        action="store_true",
        help="Rewrite filename references only under .aw/records (or companion records/).",
    )
    parser.add_argument(
        "--no-llm",
        action="store_true",
        help="Disable LLM SetID naming and use deterministic slug-derived SetIDs.",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=12,
        help="Concurrent workers for LLM SetID naming (default: 12).",
    )
    parser.add_argument(
        "--map-in",
        type=Path,
        default=None,
        help="Optional JSON file with pre-assigned old_set -> new_set mappings.",
    )
    parser.add_argument(
        "--map-out",
        type=Path,
        default=None,
        help="Optional path to write the generated old_set -> new_set JSON mapping.",
    )
    parser.add_argument(
        "--allow-dirty",
        action="store_true",
        help="Allow --apply even when the git working tree has uncommitted changes.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    return run_normalization(
        Path(args.repo),
        apply=args.apply,
        include_over14=args.include_over14,
        records_only=args.records_only,
        use_llm=not args.no_llm,
        workers=args.workers,
        map_in=args.map_in,
        map_out=args.map_out,
        allow_dirty=args.allow_dirty,
    )


if __name__ == "__main__":
    raise SystemExit(main())
