#!/usr/bin/env python3
"""Standalone scratch-first migration driver for agent-workflows repositories.

Orchestrates the full upgrade pipeline documented in docs/repo-migration-lifecycle.md:
  Phase 1: Isolate standalone scratch clone (plus untracked AW files & companion copy)
  Stage 1: Layout migration (.agents/ -> .aw/, if legacy entries remain)
  Stage 2: Framework install/refresh (aw install --no-backup)
  Stage 3: Metadata-v2 migration (aw migrate metadata --apply --no-leak-gate --describe-fallback title)
  Stage 4: Pre-conversion verification (aw index rebuild, aw check, aw attention)
  Stage 5: id6 -> id10 conversion (tools/migrations/convert_id6_to_id10.py) + post-checks

Runs in scratch-clone rehearsal mode by default (live repositories are never modified).
Pass --live explicitly to promote verified repositories.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import shutil
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

CONVERTER_SCRIPT = Path(__file__).resolve().parent / "convert_id6_to_id10.py"

UNTRACKED_COPY_RELS: tuple[str, ...] = (
    ".aw/config/project.json",
    ".aw/config/local.json",
    ".aw/records/history.jsonl",
    ".aw/records/prompts/untracked",
    ".aw/records/comms/untracked",
    ".aw/inbox",
    ".agents/comms/local",
    ".agents/prompts/local",
    ".agent-workflows-installer-backups",
)


@dataclass
class RepoResult:
    name: str
    cohort: str
    stage1: str = "-"
    stage2: str = "-"
    stage3: str = "-"
    stage5: str = "-"
    valid: str = "-"
    check_errors: str = "-"
    attention: str = "-"
    status: str = "PASS"
    notes: list[str] = field(default_factory=list)
    log_path: Path | None = None


def _run(
    argv: Sequence[str],
    *,
    cwd: Path,
    log_lines: list[str],
    label: str,
) -> subprocess.CompletedProcess[str]:
    log_lines.append(f"\n=== {label} ===")
    log_lines.append(f"$ {' '.join(argv)}  (cwd={cwd})")
    proc = subprocess.run(
        list(argv),
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.stdout:
        log_lines.append(proc.stdout.rstrip())
    if proc.stderr:
        log_lines.append(f"[stderr]\n{proc.stderr.rstrip()}")
    log_lines.append(f"[exit={proc.returncode}]")
    return proc


def _read_json_dict(path: Path) -> dict[str, object]:
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _detect_companion_path(repo: Path) -> Path | None:
    for rel in (".aw/config/local.json", ".aw/config/project.json"):
        cfg = _read_json_dict(repo / rel)
        for key in ("companion_dir", "companion_repo", "records_root"):
            val = cfg.get(key)
            if isinstance(val, str) and val.strip():
                cand = Path(val).expanduser()
                if not cand.is_absolute():
                    cand = (repo / cand).resolve()
                if (
                    cand.is_dir()
                    and repo.resolve() not in cand.parents
                    and cand != repo.resolve()
                ):
                    return cand
    # Sibling convention `<repo>.aw` when backend is companion.
    proj = _read_json_dict(repo / ".aw/config/project.json")
    if proj.get("records_backend") == "companion":
        sib = repo.parent / f"{repo.name}.aw"
        if sib.is_dir():
            return sib.resolve()
    return None


def _has_legacy_agents(repo: Path) -> bool:
    agents_dir = repo / ".agents"
    if not agents_dir.is_dir():
        return False
    return any(
        entry.name != "skills" and not entry.name.startswith(".")
        for entry in agents_dir.iterdir()
    )


def _detect_cohort(repo: Path) -> tuple[str, str, int]:
    proj = _read_json_dict(repo / ".aw/config/project.json")
    backend = str(proj.get("records_backend") or "repository")
    schema_raw = proj.get("metadata_schema")
    schema = int(schema_raw) if isinstance(schema_raw, int) else 0
    has_aw = (repo / ".aw").is_dir()
    legacy = _has_legacy_agents(repo)
    companion = _detect_companion_path(repo)
    if companion is not None or backend not in ("repository",):
        return "C", backend, schema
    if legacy and not has_aw:
        return "A", "repository", schema
    if legacy and has_aw:
        return "A/B", backend, schema
    if has_aw and schema >= 2:
        return "D", backend, schema
    if has_aw:
        return "B", backend, schema
    return "other", backend, schema


def _git_current_branch(repo: Path) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--abbrev-ref", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _git_is_dirty(repo: Path) -> bool:
    proc = subprocess.run(
        ["git", "-C", str(repo), "status", "--porcelain"],
        capture_output=True,
        text=True,
        check=True,
    )
    return bool(proc.stdout.strip())


def _commit_if_dirty(repo: Path, msg: str, log_lines: list[str]) -> bool:
    if not _git_is_dirty(repo):
        return True
    p_add = _run(
        ["git", "add", "-A"], cwd=repo, log_lines=log_lines, label=f"git add ({msg})"
    )
    if p_add.returncode != 0:
        return False
    p_ci = _run(
        ["git", "commit", "--no-verify", "-m", msg],
        cwd=repo,
        log_lines=log_lines,
        label=f"git commit ({msg})",
    )
    return p_ci.returncode == 0


def _aw_commit_dirty(repo: Path, msg: str, log_lines: list[str]) -> bool:
    """Commit all current working-tree changes via `aw commit --no-plan` using explicit paths."""
    proc = subprocess.run(
        ["git", "-C", str(repo), "status", "--porcelain", "-z", "-uall"],
        capture_output=True,
        check=True,
    )
    tokens = proc.stdout.split(b"\x00")
    paths: list[str] = []
    idx = 0
    while idx < len(tokens):
        entry = tokens[idx]
        idx += 1
        if not entry or len(entry) <= 3:
            continue
        status_xy = entry[:2].decode("ascii", errors="replace")
        p1 = entry[3:].decode("utf-8")
        paths.append(p1)
        # In porcelain -z format, staged rename/copy entries emit the original path as the next NUL token.
        if status_xy[0] in ("R", "C") and idx < len(tokens) and tokens[idx]:
            paths.append(tokens[idx].decode("utf-8"))
            idx += 1
    if not paths:
        return True
    p_ci = _run(
        ["aw", "commit", "--no-plan", "-m", msg, "--", *paths],
        cwd=repo,
        log_lines=log_lines,
        label=f"aw commit ({msg})",
    )
    return p_ci.returncode == 0


def _cleanup_legacy_record_scaffolding(
    work_repo: Path,
    work_comp: Path | None,
    log_lines: list[str],
) -> None:
    """Remove obsolete legacy `.agents/docs/` stub and refresh pre-v2 research README template."""
    records_root = (
        work_comp / "records" if work_comp is not None else work_repo / ".aw/records"
    )
    if not records_root.is_dir():
        return

    # 1. Remove obsolete legacy `records/docs/README.md` stub (only if it is the sole file in `docs/`).
    docs_dir = records_root / "docs"
    if docs_dir.is_dir():
        entries = list(docs_dir.iterdir())
        if (
            len(entries) == 1
            and entries[0].name == "README.md"
            and entries[0].is_file()
        ):
            try:
                first_line = next(
                    (
                        ln.strip()
                        for ln in entries[0].read_text(encoding="utf-8").splitlines()
                        if ln.strip()
                    ),
                    "",
                )
            except OSError:
                first_line = ""
            if first_line == "# .agents/docs/":
                entries[0].unlink()
                docs_dir.rmdir()
                log_lines.append(
                    "cleanup: removed obsolete legacy records/docs/README.md stub"
                )

    # 2. Refresh stale pre-v2 stock record-tree READMEs that still reference `.agents/`,
    # backticked INDEX files, or `MIGRATION-MANIFEST.json`.
    tmpl_dir = work_repo / ".aw/system/workflows/templates"
    readme_templates: dict[str, str] = {
        "plans/README.md": "plans-README.md",
        "plans/executed/README.md": "plans-executed-README.md",
        "plans/not-executed/README.md": "plans-not-executed-README.md",
        "plans/pending/README.md": "plans-pending-README.md",
        "plans/reusable/README.md": "plans-reusable-README.md",
        "plans/superseded/README.md": "plans-superseded-README.md",
        "prompts/README.md": "prompts-README.md",
        "prompts/executed/README.md": "prompts-executed-README.md",
        "prompts/not-executed/README.md": "prompts-not-executed-README.md",
        "prompts/pending/README.md": "prompts-pending-README.md",
        "prompts/reusable/README.md": "prompts-reusable-README.md",
        "prompts/superseded/README.md": "prompts-superseded-README.md",
        "research/README.md": "agents-docs-research-README.md",
        "specs/README.md": "agents-docs-specs-README.md",
        "walkthroughs/README.md": "agents-docs-walkthroughs-README.md",
        "prompt-library/README.md": "agents-docs-prompts-README.md",
    }
    stale_markers = (
        ".agents/",
        "`INDEX.json`",
        "`INDEX.md`",
        "`records/plans/INDEX.json`",
        "MIGRATION-MANIFEST.json",
    )
    for rel_readme, tmpl_name in readme_templates.items():
        dst_readme = records_root / rel_readme
        src_tmpl = tmpl_dir / tmpl_name
        if not (dst_readme.is_file() and src_tmpl.is_file()):
            continue
        try:
            cur_text = dst_readme.read_text(encoding="utf-8")
        except OSError:
            continue
        if any(marker in cur_text for marker in stale_markers):
            shutil.copy2(src_tmpl, dst_readme)
            log_lines.append(
                f"cleanup: refreshed records/{rel_readme} from {tmpl_name}"
            )

    comms_readme = records_root / "comms" / "README.md"
    if comms_readme.is_file():
        try:
            comms_text = comms_readme.read_text(encoding="utf-8")
        except OSError:
            comms_text = ""
        if ".agents/comms/" in comms_text:
            updated = comms_text.replace(
                ".agents/comms/local/", ".aw/records/comms/untracked/"
            ).replace(".agents/comms/", ".aw/records/comms/")
            comms_readme.write_text(updated, encoding="utf-8")
            log_lines.append(
                "cleanup: rewrote legacy .agents/comms/ paths in records/comms/README.md"
            )

    # 3. Relocate misplaced workflow-artifact run directories (`assess-*`, `release-review`)
    # that an older layout migrator copied under `records/` instead of `.aw/workflow-artifacts/`.
    run_dir_re = re.compile(r"^\d{8}-\d{6}$")
    for child in sorted(records_root.iterdir()):
        if not child.is_dir():
            continue
        if not (child.name.startswith("assess-") or child.name == "release-review"):
            continue
        sub_entries = [p for p in child.iterdir() if not p.name.startswith(".")]
        if sub_entries and all(
            p.is_dir() and run_dir_re.match(p.name) for p in sub_entries
        ):
            wa_dst = work_repo / ".aw" / "workflow-artifacts" / child.name
            wa_dst.parent.mkdir(parents=True, exist_ok=True)
            if not wa_dst.exists():
                shutil.move(str(child), str(wa_dst))
                log_lines.append(
                    f"cleanup: relocated misplaced workflow-artifacts dir records/{child.name} -> .aw/workflow-artifacts/{child.name}"
                )


def _normalize_legacy_research_post_m0001(
    work_repo: Path,
    work_comp: Path | None,
    log_lines: list[str],
) -> None:
    """Normalize legacy pre-contract research files (missing .<kind>.md, missing/non-canonical status, root reference docs)."""
    records_root = (
        work_comp / "records" if work_comp is not None else work_repo / ".aw/records"
    )
    research_dir = records_root / "research"
    meta_dir = records_root / "meta"
    if not (research_dir.is_dir() and meta_dir.is_dir()):
        return

    from agent_workflows import artifact_meta, artifact_naming, research_contract

    promote_queue: list[tuple[str, str]] = []
    for p in sorted(research_dir.rglob("*.md")):
        if p.name == "README.md" or any(part.endswith(".data") for part in p.parts):
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        fm = artifact_meta.front_matter_mapping(text) or {}
        rec_id = str(fm.get("id") or "").strip()
        if not rec_id:
            m_pfx = artifact_naming.parse_clustered_prefix(p.name)
            if m_pfx is not None:
                rec_id = m_pfx.group("id6")
        if not rec_id:
            continue
        log_path = meta_dir / f"{rec_id}.jsonl"
        if not log_path.is_file():
            continue

        events = [
            json.loads(ln)
            for ln in log_path.read_text(encoding="utf-8").splitlines()
            if ln.strip()
        ]
        if not events or not isinstance(events[0], dict):
            continue
        ckpt_fields = events[0].get("fields")
        if not isinstance(ckpt_fields, dict):
            continue

        log_changed = False
        file_changed = False
        cur_path = p

        # 1. Ensure canonical `.<kind>.md` suffix on legacy bare `.md` or `.research.md` files.
        parsed_rn, rn_err = research_contract.parse_name(
            cur_path.name, repo_root=work_repo
        )
        if parsed_rn is None:
            err_msg = getattr(rn_err, "message", str(rn_err)) if rn_err else ""
            new_kind: str | None = None
            new_name: str | None = None
            if cur_path.name.endswith(".research.md"):
                new_kind = "research-report"
                new_name = cur_path.name[: -len(".research.md")] + ".research-report.md"
            elif "must include a '.<kind>' suffix" in err_msg:
                new_kind = "findings"
                new_name = cur_path.name[: -len(".md")] + ".findings.md"
            if new_name and new_kind:
                dst = cur_path.with_name(new_name)
                if not dst.exists():
                    cur_path.rename(dst)
                    old_rel = cur_path.relative_to(records_root).as_posix()
                    new_rel = dst.relative_to(records_root).as_posix()
                    cur_path = dst
                    ckpt_fields["research_kind"] = new_kind
                    # Update the latest path-bearing event so meta.path-drift stays clean.
                    for ev in reversed(events):
                        if isinstance(ev, dict) and ev.get("path") == old_rel:
                            ev["path"] = new_rel
                            break
                    else:
                        events[0]["path"] = new_rel
                    log_changed = True
                    log_lines.append(
                        f"normalize: renamed legacy research {old_rel} -> {new_rel}"
                    )

        # 2. Ensure non-prompt research docs have a canonical status in log + YAML mirror.
        eff_kind = str(ckpt_fields.get("research_kind") or "")
        if not eff_kind:
            parsed_now, _ = research_contract.parse_name(
                cur_path.name, repo_root=work_repo
            )
            if parsed_now is not None and parsed_now.kind:
                eff_kind = parsed_now.kind
                ckpt_fields["research_kind"] = eff_kind
                log_changed = True

        if eff_kind != "research-prompt":
            cur_status = ckpt_fields.get("status")
            needs_status_fix = False
            if cur_status in (None, ""):
                needs_status_fix = True
            else:
                norm = research_contract.normalize_status(str(cur_status))
                if not norm.ok:
                    needs_status_fix = True
            if needs_status_fix:
                rel_parts = cur_path.relative_to(records_root).parts
                if len(rel_parts) >= 3 and rel_parts[1] in ("reference", "archive"):
                    new_status = rel_parts[1]
                else:
                    new_status = "active"
                ckpt_fields["status"] = new_status
                log_changed = True
                # Rewrite two-key YAML mirror (`id:` + `status:`).
                fm_match = re.match(r"\A---\n(.*?)\n---\n", text, flags=re.DOTALL)
                if fm_match:
                    body = text[fm_match.end() :]
                    text = f"---\nid: {rec_id}\nstatus: {new_status}\n---\n{body}"
                    file_changed = True
                log_lines.append(
                    f"normalize: set legacy research {rec_id} status -> {new_status}"
                )

        if log_changed:
            log_path.write_text(
                "".join(artifact_meta.encode_event(ev) for ev in events),
                encoding="utf-8",
            )
        if file_changed:
            cur_path.write_text(text, encoding="utf-8")

        final_status = str(ckpt_fields.get("status") or "")
        rel_parts = cur_path.relative_to(records_root).parts
        if final_status in ("reference", "archive") and (
            len(rel_parts) < 3 or rel_parts[1] != final_status
        ):
            promote_queue.append((rec_id, final_status))

    if promote_queue:
        _run(
            ["aw", "index", "rebuild"],
            cwd=work_repo,
            log_lines=log_lines,
            label="Stage 3.5: index rebuild before research promote",
        )
        for rec_id, target_tier in promote_queue:
            _run(
                ["aw", "research", "promote", rec_id, "--to", target_tier, "--apply"],
                cwd=work_repo,
                log_lines=log_lines,
                label=f"Stage 3.5: promote {rec_id} -> {target_tier}",
            )


def _prepare_scratch_clone(
    live_repo: Path,
    scratch_dir: Path,
    log_lines: list[str],
) -> tuple[Path, Path | None]:
    clone = scratch_dir / live_repo.name
    if clone.exists():
        shutil.rmtree(clone)
    scratch_dir.mkdir(parents=True, exist_ok=True)

    branch = _git_current_branch(live_repo)
    p_clone = _run(
        ["git", "clone", "--no-hardlinks", str(live_repo), str(clone)],
        cwd=scratch_dir,
        log_lines=log_lines,
        label="Phase 1: git clone",
    )
    if p_clone.returncode != 0:
        raise RuntimeError(f"git clone failed (exit {p_clone.returncode})")

    if branch and branch != "HEAD":
        _run(
            ["git", "checkout", branch],
            cwd=clone,
            log_lines=log_lines,
            label="Phase 1: checkout active branch",
        )
    _run(
        ["git", "remote", "remove", "origin"],
        cwd=clone,
        log_lines=log_lines,
        label="Phase 1: remove origin remote",
    )

    for rel in UNTRACKED_COPY_RELS:
        src = live_repo / rel
        dst = clone / rel
        if src.exists() and not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            if src.is_dir():
                shutil.copytree(src, dst, symlinks=True)
            else:
                shutil.copy2(src, dst)
            log_lines.append(f"copied untracked: {rel}")

    # If .aw/records is gitignored in the live repo, mirror it so scratch has the real records.
    live_records = live_repo / ".aw/records"
    clone_records = clone / ".aw/records"
    if live_records.is_dir() and not clone_records.exists():
        shutil.copytree(live_records, clone_records, symlinks=True)
        log_lines.append("copied gitignored: .aw/records")

    # Isolate any external companion repository so the live companion is never mutated.
    # Copy the full directory tree so untracked companion records/config are faithfully rehearsed.
    live_comp = _detect_companion_path(live_repo)
    clone_comp: Path | None = None
    if live_comp is not None:
        clone_comp = scratch_dir / f"{live_repo.name}-companion"
        if clone_comp.exists():
            shutil.rmtree(clone_comp)
        shutil.copytree(live_comp, clone_comp, symlinks=True)
        log_lines.append(f"copied external companion dir to {clone_comp}")
        if (clone_comp / ".git").exists():
            _run(
                ["git", "remote", "remove", "origin"],
                cwd=clone_comp,
                log_lines=log_lines,
                label="Phase 1: remove companion origin",
            )
            _commit_if_dirty(
                clone_comp,
                "chore(aw): snapshot uncommitted companion state for scratch rehearsal",
                log_lines,
            )

        # Repoint scratch clone config references from live_comp -> clone_comp.
        old_str = str(live_comp.resolve())
        new_str = str(clone_comp.resolve())
        for cfg_rel in (".aw/config/local.json", ".aw/config/project.json"):
            cfg_path = clone / cfg_rel
            if cfg_path.is_file():
                txt = cfg_path.read_text(encoding="utf-8")
                if old_str in txt:
                    cfg_path.write_text(txt.replace(old_str, new_str), encoding="utf-8")
                    log_lines.append(
                        f"repointed {cfg_rel} companion path to scratch copy"
                    )

    # Commit any untracked config/record files copied into the scratch clone so m0001 sees a clean tree.
    _commit_if_dirty(
        clone,
        "chore(aw): snapshot untracked config/records for scratch rehearsal",
        log_lines,
    )

    return clone, clone_comp


def _parse_index_valid(output: str) -> str:
    m = re.search(r"valid:\s*(\d+),\s*invalid:\s*(\d+)", output)
    if not m:
        return "?"
    return f"{m.group(1)}/{m.group(2)}"


def _parse_check_errors(output: str) -> str:
    m = re.search(r"errors\s+(\d+)\s+warnings\s+(\d+)", output)
    if not m:
        return "?"
    return f"{m.group(1)}e/{m.group(2)}w"


def _parse_attention_status(output: str, returncode: int) -> str:
    if "VIEW INVALID" in output:
        return "INVALID"
    return "VALID" if returncode == 0 else f"exit={returncode}"


def migrate_one_repo(
    live_repo: Path,
    *,
    scratch_dir: Path,
    live: bool,
    run_id10: bool,
    map_dir: Path | None,
    describe_model: str | None,
    allow_dirty: bool,
    keep_scratch: bool,
    commit_id10: bool = False,
) -> RepoResult:
    live_repo = live_repo.resolve()
    cohort, backend, _schema = _detect_cohort(live_repo)
    res = RepoResult(name=live_repo.name, cohort=cohort)
    log_lines: list[str] = [f"Repo: {live_repo.name} (cohort={cohort}, live={live})"]

    scratch_dir.mkdir(parents=True, exist_ok=True)
    log_path = scratch_dir / f"{live_repo.name}.log"
    res.log_path = log_path

    work_repo: Path | None = None
    work_comp: Path | None = None
    live_comp = _detect_companion_path(live_repo)

    try:
        if live:
            if not allow_dirty and _git_is_dirty(live_repo):
                res.status = "FAIL"
                res.notes.append("live working tree is dirty")
                return res
            if (
                not allow_dirty
                and live_comp is not None
                and (live_comp / ".git").exists()
                and _git_is_dirty(live_comp)
            ):
                res.status = "FAIL"
                res.notes.append("live companion working tree is dirty")
                return res
            tag = f"pre-aw-migration-{datetime.datetime.now(tz=datetime.timezone.utc).strftime('%Y%m%d')}"
            _run(
                ["git", "tag", "-f", tag],
                cwd=live_repo,
                log_lines=log_lines,
                label="Phase 4: safety tag",
            )
            if live_comp is not None and (live_comp / ".git").exists():
                _run(
                    ["git", "tag", "-f", tag],
                    cwd=live_comp,
                    log_lines=log_lines,
                    label="Phase 4: companion safety tag",
                )
            work_repo = live_repo
            work_comp = live_comp
        else:
            work_repo, work_comp = _prepare_scratch_clone(
                live_repo, scratch_dir, log_lines
            )

        # Stage 1: layout migration (only when legacy .agents/ non-skills entries exist).
        if _has_legacy_agents(work_repo):
            from tools.migrations import layout_migration as _lm

            target_backend = (
                backend
                if backend in ("repository", "companion", "home")
                else "repository"
            )
            log_lines.append("\n=== Stage 1: tools.migrations.layout_migration ===")
            try:
                mgr = _lm.MigrationManager(target_repo=str(work_repo))
                mgr.execute_migration(
                    target_backend=target_backend,
                    leftover_disposition="remove",
                    rename_to_grammar=True,
                )
            except Exception as exc:
                log_lines.append(f"FAIL layout_migration: {exc}")
                res.stage1 = "FAIL"
                res.status = "FAIL"
                res.notes.append(f"layout error: {exc}")
                return res
            _commit_if_dirty(
                work_repo, "chore(aw): migrate legacy layout to .aw/", log_lines
            )
            res.stage1 = "OK"
        else:
            res.stage1 = "skip"

        # Stage 2: framework install / refresh.
        install_cmd = ["aw", "install", "--no-interactive", "--no-backup", "-y"]
        if work_comp is not None:
            proj_before = _read_json_dict(work_repo / ".aw/config/project.json")
            preset = str(proj_before.get("preset") or "public-target-private-companion")
            install_cmd.extend(
                [
                    "--preset",
                    preset,
                    "--records-backend",
                    "companion",
                    "--companion-dir",
                    str(work_comp),
                ]
            )
        p2 = _run(
            install_cmd,
            cwd=work_repo,
            log_lines=log_lines,
            label="Stage 2: aw install",
        )
        if p2.returncode != 0:
            res.stage2 = "FAIL"
            res.status = "FAIL"
            res.notes.append(f"install exit={p2.returncode}")
            return res
        combined_s2 = (p2.stdout or "") + "\n" + (p2.stderr or "")
        if (
            "never-install exclude list" in combined_s2
            or "excluded; skipped" in combined_s2
        ):
            res.stage2 = "EXCL"
            res.status = "FAIL"
            res.notes.append("repo on aw never-install exclude list")
            return res
        _cleanup_legacy_record_scaffolding(work_repo, work_comp, log_lines)
        _commit_if_dirty(work_repo, "chore(aw): refresh framework install", log_lines)
        if work_comp is not None and (work_comp / ".git").exists():
            _commit_if_dirty(
                work_comp, "chore(aw): refresh companion install", log_lines
            )
        res.stage2 = "OK"

        # Stage 3: metadata-v2 migration (when metadata_schema < 2 or unstamped).
        proj_after = _read_json_dict(work_repo / ".aw/config/project.json")
        cur_schema = proj_after.get("metadata_schema")
        if not (isinstance(cur_schema, int) and cur_schema >= 2):
            from tools.migrations import layout_migration as _lm
            from tools.migrations import m0001_describe as _m0001_describe
            from tools.migrations import m0001_metadata_v2 as _m0001

            log_lines.append("\n=== Stage 3: tools.migrations.m0001_metadata_v2 ===")
            describer = (
                _m0001_describe.Describer(model=describe_model)
                if describe_model
                else _m0001_describe.Describer(fallback="title")
            )
            live_has_sidecar = (live_repo / ".aw/records/history.jsonl").is_file() or (
                live_comp is not None
                and (live_comp / "records/history.jsonl").is_file()
            )
            try:
                m_report = _m0001.run(
                    work_repo,
                    apply=True,
                    no_leak_gate=True,
                    describer=describer,
                )
                log_lines.append(
                    f"m0001 status={m_report.get('status')} "
                    f"converted={(m_report.get('conversion') or {}).get('converted_count')}"
                )
            except (_lm.PreflightGateError, _lm.MigrationError) as exc:
                err_text = str(exc)
                log_lines.append(f"m0001 refused: {err_text}")
                if (
                    "SIDECAR: expected history sidecar missing" in err_text
                    and not live_has_sidecar
                ):
                    log_lines.append(
                        "\n=== Stage 3: tools.migrations.m0001_metadata_v2 (--force for genuinely absent sidecar) ==="
                    )
                    try:
                        m_report = _m0001.run(
                            work_repo,
                            apply=True,
                            force=True,
                            no_leak_gate=True,
                            describer=describer,
                        )
                        log_lines.append(
                            f"m0001 forced status={m_report.get('status')} "
                            f"converted={(m_report.get('conversion') or {}).get('converted_count')}"
                        )
                        res.notes.append("sidecar-forced")
                    except Exception as exc2:
                        log_lines.append(f"m0001 forced failed: {exc2}")
                        res.stage3 = "FAIL"
                        res.status = "FAIL"
                        res.notes.append(f"m0001 error: {exc2}")
                        return res
                else:
                    res.stage3 = "FAIL"
                    res.status = "FAIL"
                    res.notes.append(f"m0001 error: {err_text}")
                    return res
            except Exception as exc:
                log_lines.append(f"m0001 failed: {exc}")
                res.stage3 = "FAIL"
                res.status = "FAIL"
                res.notes.append(f"m0001 error: {exc}")
                return res
            _normalize_legacy_research_post_m0001(work_repo, work_comp, log_lines)
            _commit_if_dirty(
                work_repo,
                "chore(migrate): normalize legacy research facets and statuses",
                log_lines,
            )
            if work_comp is not None and (work_comp / ".git").exists():
                _commit_if_dirty(
                    work_comp,
                    "chore(migrate): apply m0001 metadata-v2 companion migration",
                    log_lines,
                )
            res.stage3 = "OK"
        else:
            from tools.migrations import normalize_setids as _norm_setids

            log_lines.append("\n=== Stage 3b: tools.migrations.normalize_setids ===")
            nrc = _norm_setids.run_normalization(
                work_repo,
                apply=True,
                allow_dirty=True,
            )
            if nrc != 0:
                res.stage3 = "FAIL"
                res.status = "FAIL"
                res.notes.append(f"normalize_setids exit={nrc}")
                return res
            _commit_if_dirty(
                work_repo,
                "chore(migrate): normalize legacy id6 SetIDs to mnemonic SetIDs",
                log_lines,
            )
            res.stage3 = "skip"

        # Stage 4 (and Stage 5 if enabled): convert id6 -> id10, then verify.
        if run_id10:
            out_dir = map_dir if map_dir is not None else scratch_dir
            out_dir.mkdir(parents=True, exist_ok=True)
            map_path = out_dir / f"{live_repo.name}-id-map.json"
            if work_comp is not None:
                comp_cmd = [
                    sys.executable,
                    str(CONVERTER_SCRIPT),
                    str(work_comp),
                    "--apply",
                    "--map-out",
                    str(map_path),
                ]
                if not live:
                    comp_cmd.append("--allow-dirty")
                p5c = _run(
                    comp_cmd,
                    cwd=work_comp,
                    log_lines=log_lines,
                    label="Stage 5: convert companion id6_to_id10",
                )
                if p5c.returncode != 0:
                    res.stage5 = "FAIL"
                    res.status = "FAIL"
                    res.notes.append(f"companion id10 exit={p5c.returncode}")
                    return res

                c_cmd = [
                    sys.executable,
                    str(CONVERTER_SCRIPT),
                    str(work_repo),
                    "--apply",
                    "--map-in",
                    str(map_path),
                ]
                if not live:
                    c_cmd.append("--allow-dirty")
                p5 = _run(
                    c_cmd,
                    cwd=work_repo,
                    log_lines=log_lines,
                    label="Stage 5: convert target refs id6_to_id10",
                )
                if p5.returncode != 0:
                    res.stage5 = "FAIL"
                    res.status = "FAIL"
                    res.notes.append(f"id10 exit={p5.returncode}")
                    return res

                p5_idem = _run(
                    [
                        sys.executable,
                        str(CONVERTER_SCRIPT),
                        str(work_comp),
                        "--allow-dirty",
                    ],
                    cwd=work_comp,
                    log_lines=log_lines,
                    label="Stage 5: companion idempotency check",
                )
                if (
                    p5_idem.returncode != 0
                    or "0 legacy id6 values found" not in p5_idem.stdout
                ):
                    res.stage5 = "FAIL"
                    res.status = "FAIL"
                    res.notes.append("companion id10 idempotency check failed")
                    return res
                if not live and (work_comp / ".git").exists():
                    _commit_if_dirty(
                        work_comp,
                        "chore(aw): convert companion artifact IDs from id6 to id10",
                        log_lines,
                    )
                elif live and commit_id10 and (work_comp / ".git").exists():
                    if not _aw_commit_dirty(
                        work_comp,
                        "chore(migrate): convert companion artifact IDs from id6 to id10",
                        log_lines,
                    ):
                        res.stage5 = "FAIL"
                        res.status = "FAIL"
                        res.notes.append("companion id10 aw commit failed")
                        return res
            else:
                c_cmd = [
                    sys.executable,
                    str(CONVERTER_SCRIPT),
                    str(work_repo),
                    "--apply",
                    "--map-out",
                    str(map_path),
                ]
                if not live:
                    c_cmd.append("--allow-dirty")
                p5 = _run(
                    c_cmd,
                    cwd=work_repo,
                    log_lines=log_lines,
                    label="Stage 5: convert_id6_to_id10",
                )
                if p5.returncode != 0:
                    res.stage5 = "FAIL"
                    res.status = "FAIL"
                    res.notes.append(f"id10 exit={p5.returncode}")
                    return res

                p5_idem = _run(
                    [
                        sys.executable,
                        str(CONVERTER_SCRIPT),
                        str(work_repo),
                        "--allow-dirty",
                    ],
                    cwd=work_repo,
                    log_lines=log_lines,
                    label="Stage 5: idempotency check",
                )
                if (
                    p5_idem.returncode != 0
                    or "0 legacy id6 values found" not in p5_idem.stdout
                ):
                    res.stage5 = "FAIL"
                    res.status = "FAIL"
                    res.notes.append("id10 idempotency check failed")
                    return res
            if not live:
                _commit_if_dirty(
                    work_repo,
                    "chore(aw): convert artifact IDs from id6 to id10",
                    log_lines,
                )
            elif commit_id10:
                if not _aw_commit_dirty(
                    work_repo,
                    "chore(migrate): convert artifact IDs from id6 to id10",
                    log_lines,
                ):
                    res.stage5 = "FAIL"
                    res.status = "FAIL"
                    res.notes.append("id10 aw commit failed")
                    return res
            res.stage5 = "OK"
        else:
            res.stage5 = "skip"

        # Post-migration verification: index rebuild, aw check, aw attention.
        p_idx = _run(
            ["aw", "index", "rebuild"],
            cwd=work_repo,
            log_lines=log_lines,
            label="Verify: aw index rebuild",
        )
        res.valid = _parse_index_valid(p_idx.stdout)
        if p_idx.returncode != 0 or res.valid.endswith("/0") is False:
            res.status = "FAIL"
            res.notes.append(f"index valid/invalid={res.valid}")

        p_chk = _run(
            ["aw", "check"],
            cwd=work_repo,
            log_lines=log_lines,
            label="Verify: aw check",
        )
        res.check_errors = _parse_check_errors(p_chk.stdout)
        if not res.check_errors.startswith("0e/"):
            res.notes.append(f"aw check {res.check_errors}")

        p_att = _run(
            ["aw", "attention", "--all", "--no-color"],
            cwd=work_repo,
            log_lines=log_lines,
            label="Verify: aw attention --all",
        )
        res.attention = _parse_attention_status(p_att.stdout, p_att.returncode)
        if res.attention != "VALID":
            res.notes.append(f"attention={res.attention}")

        return res
    except (OSError, RuntimeError, subprocess.SubprocessError, ValueError) as exc:
        res.status = "FAIL"
        res.notes.append(str(exc))
        log_lines.append(f"[exception] {type(exc).__name__}: {exc}")
        return res
    finally:
        log_path.write_text("\n".join(log_lines) + "\n", encoding="utf-8")
        if not live and not keep_scratch:
            if work_repo is not None and work_repo.exists() and res.status == "PASS":
                shutil.rmtree(work_repo, ignore_errors=True)
            if work_comp is not None and work_comp.exists() and res.status == "PASS":
                shutil.rmtree(work_comp, ignore_errors=True)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Standalone scratch-first fleet migration driver (Stages 1 through 5). "
            "Rehearses in isolated scratch clones by default; pass --live to promote."
        )
    )
    parser.add_argument(
        "repos", nargs="+", type=Path, help="One or more target repository paths."
    )
    parser.add_argument(
        "--scratch-dir",
        type=Path,
        default=Path("/tmp/aw-mig-fleet"),
        help="Scratch directory for isolated clones and per-repo logs.",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Run directly on the live repositories instead of scratch clones.",
    )
    parser.add_argument(
        "--no-id10",
        action="store_true",
        help="Stop after Stage 4 (metadata-v2) without running Stage 5 id6 -> id10 conversion.",
    )
    parser.add_argument(
        "--map-dir",
        type=Path,
        default=None,
        help="Directory to write <repo>-id-map.json files (default: --scratch-dir).",
    )
    parser.add_argument(
        "--describe-model",
        default=None,
        help="Optional provider/model for LLM descriptions (default: offline --describe-fallback title).",
    )
    parser.add_argument(
        "--allow-dirty",
        action="store_true",
        help="Allow --live on repositories with uncommitted changes.",
    )
    parser.add_argument(
        "--keep-scratch",
        action="store_true",
        help="Keep passing scratch clones on disk for inspection (failed clones are always kept).",
    )
    parser.add_argument(
        "--commit-id10",
        action="store_true",
        help="When running with --live, commit Stage 5 id6 -> id10 changes via aw commit --no-plan.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    results: list[RepoResult] = []
    for repo in args.repos:
        r = migrate_one_repo(
            repo,
            scratch_dir=args.scratch_dir,
            live=args.live,
            run_id10=not args.no_id10,
            map_dir=args.map_dir,
            describe_model=args.describe_model,
            allow_dirty=args.allow_dirty,
            keep_scratch=args.keep_scratch,
            commit_id10=args.commit_id10,
        )
        results.append(r)

    print(
        f"{'Repo':<24} {'Coh':<4} {'S1':<5} {'S2':<5} {'S3':<5} {'S5':<5} "
        f"{'Valid/Inv':<10} {'Check':<9} {'Attention':<10} {'Status':<6} Notes"
    )
    print("-" * 115)
    failed = 0
    for r in results:
        if r.status != "PASS":
            failed += 1
        notes_str = "; ".join(r.notes)
        print(
            f"{r.name:<24} {r.cohort:<4} {r.stage1:<5} {r.stage2:<5} {r.stage3:<5} {r.stage5:<5} "
            f"{r.valid:<10} {r.check_errors:<9} {r.attention:<10} {r.status:<6} {notes_str}"
        )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
