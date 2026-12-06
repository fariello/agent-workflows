#!/usr/bin/env python3
"""Standalone find-and-replace converter from legacy id6 to MNCuVCu-CuVCuMN (id10).

Not integrated into the ``aw`` CLI or installed package. Runs in dry-run preview
mode by default; pass ``--apply`` to rewrite files and rename paths in place.

Usage:
    python3 tools/migrations/convert_id6_to_id10.py [REPO] [--apply]
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import secrets
import subprocess
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Callable

# Spec 76yeh-wib20 R1: MNCuVCu-CuVCuMN (M in 1-9, N in 0-9, Cu = consonant excluding l, V = aeiou).
ID10_LEADING_DIGITS = "123456789"
ID10_DIGITS = "0123456789"
ID10_CONSONANTS = "bcdfghjkmnpqrstvwxyz"
ID10_VOWELS = "aeiou"

ID6_RE = re.compile(r"\A[0-9a-z]{6}\Z", re.ASCII)
ID10_PATTERN = (
    r"[1-9][0-9][b-df-hj-kmnp-tv-z][aeiou][b-df-hj-kmnp-tv-z]"
    r"-[b-df-hj-kmnp-tv-z][aeiou][b-df-hj-kmnp-tv-z][1-9][0-9]"
)
ID10_RE = re.compile(rf"\A{ID10_PATTERN}\Z", re.ASCII)
ID10_SEARCH_RE = re.compile(
    rf"(?<![0-9A-Za-z_])({ID10_PATTERN})(?![0-9A-Za-z_])", re.ASCII
)

# Strict ASCII word boundaries including underscore so Python identifiers such as
# `audit_yeh7gc` or `test_c_tk1gqo` are never corrupted into invalid `audit_43bim-tox82`.
TOKEN_RE = re.compile(r"(?<![0-9A-Za-z_])([0-9a-z]{6})(?![0-9A-Za-z_])", re.ASCII)

# Clustered artifact filename matcher: YYYYMMDD-<set>-<NN>-<id10|id6>-... or ...-<id>.<ext>
# Putting ID10_PATTERN in the same first-match alternation prevents backtracking past an
# already-converted id10 into a later `-NN-<6-letter-word>-` segment in the slug.
CLUSTERED_ID_RE = re.compile(
    rf"\A\d{{8}}-[a-z0-9][a-z0-9-]*?-\d{{2,3}}-({ID10_PATTERN}|[0-9a-z]{{6}})(?:-|\.)",
    re.ASCII,
)

SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
}


def generate_id10(chooser: Callable[[str], str]) -> str:
    """Return one MNCuVCu-CuVCuMN identifier."""
    return (
        chooser(ID10_LEADING_DIGITS)
        + chooser(ID10_DIGITS)
        + chooser(ID10_CONSONANTS)
        + chooser(ID10_VOWELS)
        + chooser(ID10_CONSONANTS)
        + "-"
        + chooser(ID10_CONSONANTS)
        + chooser(ID10_VOWELS)
        + chooser(ID10_CONSONANTS)
        + chooser(ID10_LEADING_DIGITS)
        + chooser(ID10_DIGITS)
    )


def find_records_roots(repo: Path) -> list[Path]:
    """Locate .aw/records, companion records/, or legacy .agents record directories."""
    candidates = [
        repo / ".aw" / "records",
        repo / ".agents" / "records",
        repo / ".agents",
    ]
    companion_records = repo / "records"
    if (companion_records / "meta").is_dir() or (companion_records / "plans").is_dir():
        candidates.append(companion_records)
    roots: list[Path] = []
    for candidate in candidates:
        if candidate.is_dir():
            # Avoid adding .agents if .agents/records already matched.
            if any(candidate in r.parents for r in roots):
                continue
            roots.append(candidate)
    return roots


def discover_ids(records_roots: Sequence[Path]) -> tuple[list[str], set[str]]:
    """Discover all legacy id6 values and any existing id10 values under records roots."""
    id6s: set[str] = set()
    existing_id10s: set[str] = set()

    for root in records_roots:
        meta_dir = root / "meta"
        if meta_dir.is_dir():
            for entry in meta_dir.iterdir():
                if not entry.is_file() or entry.suffix != ".jsonl":
                    continue
                stem = entry.stem
                if ID6_RE.match(stem):
                    id6s.add(stem)
                elif ID10_RE.match(stem):
                    existing_id10s.add(stem)

        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [
                d for d in dirnames if d not in {"meta", "untracked", "comms", ".git"}
            ]
            for fname in filenames:
                m = CLUSTERED_ID_RE.match(fname)
                if m:
                    tok = m.group(1)
                    if ID10_RE.match(tok):
                        existing_id10s.add(tok)
                    else:
                        id6s.add(tok)
                for m10 in ID10_SEARCH_RE.finditer(fname):
                    existing_id10s.add(m10.group(1))

    return sorted(id6s), existing_id10s


def load_mapping(path: Path) -> dict[str, str]:
    """Load and validate an existing id6 -> id10 JSON mapping."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise TypeError(f"{path}: expected a JSON object mapping id6 -> id10")
    mapping: dict[str, str] = {}
    seen_targets: set[str] = set()
    for k, v in raw.items():
        if not isinstance(k, str) or not ID6_RE.match(k):
            raise ValueError(f"{path}: invalid id6 key {k!r}")
        if not isinstance(v, str) or not ID10_RE.match(v):
            raise ValueError(f"{path}: invalid id10 value {v!r} for {k!r}")
        if v in seen_targets:
            raise ValueError(f"{path}: duplicate id10 target {v!r}")
        mapping[k] = v
        seen_targets.add(v)
    return mapping


def build_mapping(
    id6s: Sequence[str],
    existing_id10s: set[str],
    preset: dict[str, str] | None = None,
    seed: int | None = None,
) -> dict[str, str]:
    """Build a collision-free id6 -> id10 map for all discovered id6 values."""
    chooser: Callable[[str], str] = (
        random.Random(seed).choice if seed is not None else secrets.choice
    )
    mapping: dict[str, str] = {}
    used: set[str] = set(existing_id10s)

    if preset:
        for k, target in preset.items():
            if target in used:
                raise ValueError(
                    f"preset target {target!r} for {k!r} collides with an existing id10"
                )
            mapping[k] = target
            used.add(target)

    for old_id in id6s:
        if old_id in mapping:
            continue
        for _ in range(1024):
            candidate = generate_id10(chooser)
            if candidate not in used:
                mapping[old_id] = candidate
                used.add(candidate)
                break
        else:
            raise RuntimeError(f"failed to allocate unique id10 for {old_id!r}")

    return mapping


def is_git_repo(repo: Path) -> bool:
    proc = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--is-inside-work-tree"],
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode == 0 and proc.stdout.strip() == "true"


def git_is_dirty(repo: Path) -> bool:
    proc = subprocess.run(
        ["git", "-C", str(repo), "status", "--porcelain"],
        capture_output=True,
        text=True,
        check=True,
    )
    return bool(proc.stdout.strip())


def iter_target_files(
    repo: Path,
    records_roots: Sequence[Path],
    records_only: bool,
    use_git: bool,
) -> list[Path]:
    """Return candidate files in repo, excluding gitignored/worktree/state directories."""
    files: list[Path] = []
    rel_roots = [r.relative_to(repo) for r in records_roots]

    if use_git:
        proc = subprocess.run(
            ["git", "-C", str(repo), "ls-files", "-z"],
            capture_output=True,
            check=True,
        )
        for raw_rel in proc.stdout.split(b"\x00"):
            if not raw_rel:
                continue
            rel = Path(os.fsdecode(raw_rel))
            if records_only and not any(
                rel == r or r in rel.parents for r in rel_roots
            ):
                continue
            full = repo / rel
            if full.is_file() and not full.is_symlink():
                files.append(full)
        return sorted(files)

    scan_roots = list(records_roots) if records_only else [repo]
    for scan_root in scan_roots:
        for dirpath, dirnames, filenames in os.walk(scan_root):
            rel_dir = Path(dirpath).relative_to(repo)
            dirnames[:] = [
                d
                for d in dirnames
                if d not in SKIP_DIRS
                and not (
                    rel_dir == Path(".aw") and d in {"worktrees", "state", "inbox"}
                )
            ]
            for fname in filenames:
                full = Path(dirpath) / fname
                if full.is_file() and not full.is_symlink():
                    files.append(full)
    return sorted(files)


def is_probably_binary(path: Path) -> bool:
    try:
        with path.open("rb") as fh:
            return b"\x00" in fh.read(8192)
    except OSError:
        return True


def replace_tokens(text: str, mapping: dict[str, str]) -> tuple[str, int, list[str]]:
    """Replace mapped id6 tokens in text; return (new_text, count, matched_ids)."""
    matched: list[str] = []

    def _sub(match: re.Match[str]) -> str:
        tok = match.group(1)
        replacement = mapping.get(tok)
        if replacement is None:
            return tok
        matched.append(tok)
        return replacement

    new_text = TOKEN_RE.sub(_sub, text)
    return new_text, len(matched), matched


def is_under_any(path: Path, roots: Iterable[Path]) -> bool:
    return any(path == r or r in path.parents for r in roots)


def iter_companion_data_dirs(records_roots: Sequence[Path]) -> list[Path]:
    """Return companion `.data` directories under ``records_roots`` (deepest-first)."""
    found: list[Path] = []
    seen: set[Path] = set()
    for root in records_roots:
        if not root.is_dir():
            continue
        for dirpath, dirnames, _ in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for dname in dirnames:
                if dname.endswith(".data"):
                    full = Path(dirpath) / dname
                    if full not in seen and full.is_dir() and not full.is_symlink():
                        seen.add(full)
                        found.append(full)
    found.sort(key=lambda p: (-len(p.parts), str(p)))
    return found


def plan_config_update(
    repo: Path, update_config: bool
) -> tuple[Path | None, str | None]:
    """Plan setting artifact_ids.issuance_mode = 'id10' in .aw/config/project.json."""
    if not update_config:
        return None, None
    cfg_path = repo / ".aw" / "config" / "project.json"
    if not cfg_path.is_file():
        return None, None
    data = json.loads(cfg_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return None, None
    section = data.get("artifact_ids")
    if isinstance(section, dict) and section.get("issuance_mode") == "id10":
        return None, None
    if not isinstance(section, dict):
        section = {}
        data["artifact_ids"] = section
    section["issuance_mode"] = "id10"
    rendered = json.dumps(data, indent=2) + "\n"
    return cfg_path, rendered


def _refresh_ipd_coverage_fingerprints(
    content_edits: list[tuple[Path, str, int]],
    ipd_text_pairs: dict[Path, tuple[str, str]],
    records_roots: Sequence[Path],
) -> None:
    """Keep current orchestrator coverage fingerprints valid across mechanical id6->id10 edits."""
    if not ipd_text_pairs:
        return
    try:
        from agent_workflows.runner_shared import probe_cache_digest
    except Exception:
        return

    fp_replacements: dict[Path, tuple[str, str]] = {}
    for ipd_path, (orig_text, upd_text) in ipd_text_pairs.items():
        m = CLUSTERED_ID_RE.match(ipd_path.name)
        if not m:
            continue
        old_id = m.group(1)
        old_fp = probe_cache_digest(orig_text)
        new_fp = probe_cache_digest(upd_text)
        if old_fp == new_fp:
            continue
        for root in records_roots:
            meta_p = root / "meta" / f"{old_id}.jsonl"
            if meta_p.is_file():
                fp_replacements[meta_p] = (old_fp, new_fp)
                break

    if not fp_replacements:
        return

    edits_by_path = {p: idx for idx, (p, _, _) in enumerate(content_edits)}
    for meta_p, (old_fp, new_fp) in fp_replacements.items():
        if meta_p in edits_by_path:
            idx = edits_by_path[meta_p]
            _, meta_text, cnt = content_edits[idx]
        else:
            try:
                meta_text = meta_p.read_text(encoding="utf-8")
            except OSError:
                continue
            idx = -1
            cnt = 0

        old_prefix = old_fp[:12]
        new_prefix = new_fp[:12]
        if old_fp not in meta_text:
            continue

        new_lines: list[str] = []
        changed = False
        for line in meta_text.splitlines(keepends=True):
            raw = line.strip()
            if not raw:
                new_lines.append(line)
                continue
            try:
                ev = json.loads(raw)
            except ValueError:
                new_lines.append(line)
                continue
            ev_changed = False
            if isinstance(ev, dict):
                if ev.get("op") == "checkpoint" and isinstance(ev.get("fields"), dict):
                    if ev["fields"].get("coverage_fingerprint") == old_fp:
                        ev["fields"]["coverage_fingerprint"] = new_fp
                        ev_changed = True
                elif ev.get("op") == "coverage":
                    if ev.get("coverage_fingerprint") == old_fp:
                        ev["coverage_fingerprint"] = new_fp
                        ev_changed = True
                elif (
                    ev.get("op") == "legacy"
                    and isinstance(ev.get("line"), str)
                    and "coverage" in ev["line"]
                    and old_prefix in ev["line"]
                ):
                    ev["line"] = (
                        ev["line"]
                        .replace(old_fp, new_fp)
                        .replace(old_prefix, new_prefix)
                    )
                    ev_changed = True
            if ev_changed:
                changed = True
                nl = "\n" if line.endswith("\n") else ""
                new_lines.append(
                    json.dumps(ev, sort_keys=True, separators=(",", ":")) + nl
                )
            else:
                new_lines.append(line)

        if changed:
            updated_meta = "".join(new_lines)
            if idx >= 0:
                content_edits[idx] = (meta_p, updated_meta, cnt + 1)
            else:
                content_edits.append((meta_p, updated_meta, 1))


def run_conversion(
    repo: Path,
    *,
    apply: bool = False,
    records_only: bool = False,
    map_in: Path | None = None,
    map_out: Path | None = None,
    seed: int | None = None,
    update_config: bool = True,
    allow_dirty: bool = False,
) -> int:
    repo = repo.resolve()
    if not repo.is_dir():
        print(f"error: repository path does not exist: {repo}", file=sys.stderr)
        return 2

    use_git = is_git_repo(repo)
    if apply and use_git and not allow_dirty and git_is_dirty(repo):
        print(
            "error: git working tree is dirty; commit/stash changes or pass --allow-dirty",
            file=sys.stderr,
        )
        return 2

    records_roots = find_records_roots(repo)
    if not records_roots and map_in is None:
        print(
            f"error: no .aw/records, companion records/, or .agents directory found under {repo}",
            file=sys.stderr,
        )
        return 2

    id6s, existing_id10s = discover_ids(records_roots) if records_roots else ([], set())
    preset = load_mapping(map_in) if map_in else None
    mapping = build_mapping(id6s, existing_id10s, preset=preset, seed=seed)

    if map_out is not None:
        map_out.parent.mkdir(parents=True, exist_ok=True)
        map_out.write_text(
            json.dumps(mapping, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

    cfg_path, cfg_rendered = plan_config_update(repo, update_config)

    if not mapping:
        mode = "APPLIED" if apply else "DRY-RUN"
        if apply and cfg_path is not None and cfg_rendered is not None:
            cfg_path.write_text(cfg_rendered, encoding="utf-8")
        print(f"[{mode}] {repo}: 0 legacy id6 values found; nothing to convert.")
        if cfg_path is not None:
            action = "updated" if apply else "would update"
            print(
                f"  config: {action} {cfg_path.relative_to(repo)} (issuance_mode=id10)"
            )
        return 0

    candidates = iter_target_files(
        repo, records_roots, records_only=records_only, use_git=use_git
    )

    content_edits: list[tuple[Path, str, int]] = []
    ipd_text_pairs: dict[Path, tuple[str, str]] = {}
    renames: list[tuple[Path, Path]] = []
    alpha_outside_hits: dict[str, tuple[int, Path]] = {}
    total_replacements = 0

    for path in candidates:
        new_name, name_hits, _ = replace_tokens(path.name, mapping)
        if name_hits > 0:
            renames.append((path, path.with_name(new_name)))

        if is_probably_binary(path):
            continue
        try:
            with path.open("r", encoding="utf-8", newline="") as fh:
                original = fh.read()
        except (UnicodeDecodeError, OSError):
            continue

        updated, count, matched = replace_tokens(original, mapping)
        if count > 0:
            content_edits.append((path, updated, count))
            if path.name.endswith(".ipd.md") and is_under_any(path, records_roots):
                ipd_text_pairs[path] = (original, updated)
            total_replacements += count
            if not is_under_any(path, records_roots):
                for tok in matched:
                    if tok.isalpha():
                        prev_count, prev_path = alpha_outside_hits.get(tok, (0, path))
                        alpha_outside_hits[tok] = (prev_count + 1, prev_path)

    _refresh_ipd_coverage_fingerprints(content_edits, ipd_text_pairs, records_roots)

    dir_renames: list[tuple[Path, Path]] = []
    for dpath in iter_companion_data_dirs(records_roots):
        new_dname, d_hits, _ = replace_tokens(dpath.name, mapping)
        if d_hits > 0:
            dir_renames.append((dpath, dpath.with_name(new_dname)))

    # Check rename destinations for collisions before touching disk.
    rename_sources = {src for src, _ in renames} | {src for src, _ in dir_renames}
    seen_dests: dict[Path, Path] = {}
    for src, dst in [*renames, *dir_renames]:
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

    if apply:
        for path, updated, _ in content_edits:
            with path.open("w", encoding="utf-8", newline="") as fh:
                fh.write(updated)
        for src, dst in renames:
            src.rename(dst)
        for src, dst in dir_renames:
            src.rename(dst)
        if cfg_path is not None and cfg_rendered is not None:
            cfg_path.write_text(cfg_rendered, encoding="utf-8")

    mode = "APPLIED" if apply else "DRY-RUN"
    print(f"[{mode}] {repo}")
    print(
        f"  id6 discovered:     {len(mapping)} (existing id10: {len(existing_id10s)})"
    )
    print(
        f"  files edited:       {len(content_edits)} ({total_replacements} token replacements)"
    )
    print(f"  files renamed:      {len(renames)}")
    if dir_renames:
        print(f"  dirs renamed:       {len(dir_renames)}")
    if cfg_path is not None:
        verb = "updated" if apply else "would update"
        print(
            f"  config:             {verb} {cfg_path.relative_to(repo)} (issuance_mode=id10)"
        )
    if map_out is not None:
        print(f"  mapping written:    {map_out}")

    if alpha_outside_hits:
        ranked = sorted(alpha_outside_hits.items(), key=lambda kv: (-kv[1][0], kv[0]))
        print(
            "  WARNING: all-letter id6 matches outside records (top by count; verify none are words):"
        )
        for tok, (hits, sample) in ranked[:20]:
            print(
                f"    {tok} -> {mapping[tok]}  ({hits} hits outside records, e.g. {sample.relative_to(repo)})"
            )
        if len(ranked) > 20:
            print(
                f"    ... and {len(ranked) - 20} more all-letter id6s with fewer hits."
            )

    if not apply:
        print(
            "  next: re-run with --apply to write changes (pass --map-out to save the id6->id10 map)."
        )
    else:
        print(
            "  next: run 'aw index rebuild', then 'aw check', then review and commit."
        )
    return 0


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Standalone find-and-replace converter from legacy id6 to MNCuVCu-CuVCuMN (id10). "
            "Previews changes by default; pass --apply to modify the repository."
        )
    )
    parser.add_argument(
        "repo",
        nargs="?",
        default=".",
        help="Path to the target repository root (default: current directory).",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply content replacements and file renames in place (default: dry-run).",
    )
    parser.add_argument(
        "--records-only",
        action="store_true",
        help="Only modify files under .aw/records (or legacy .agents); leave code/docs untouched.",
    )
    parser.add_argument(
        "--map-in",
        type=Path,
        default=None,
        help="Optional JSON file with pre-assigned id6 -> id10 mappings to reuse.",
    )
    parser.add_argument(
        "--map-out",
        type=Path,
        default=None,
        help="Optional path to write the generated id6 -> id10 JSON mapping.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Optional integer RNG seed for reproducible id10 generation.",
    )
    parser.add_argument(
        "--no-update-config",
        action="store_true",
        help="Do not set artifact_ids.issuance_mode='id10' in .aw/config/project.json.",
    )
    parser.add_argument(
        "--allow-dirty",
        action="store_true",
        help="Allow --apply even when the git working tree has uncommitted changes.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    return run_conversion(
        Path(args.repo),
        apply=args.apply,
        records_only=args.records_only,
        map_in=args.map_in,
        map_out=args.map_out,
        seed=args.seed,
        update_config=not args.no_update_config,
        allow_dirty=args.allow_dirty,
    )


if __name__ == "__main__":
    raise SystemExit(main())
