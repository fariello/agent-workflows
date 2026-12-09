"""Read and write orchestrator coverage records in plan files (spec 76hik-sih74 Section 2.5e).

The coverage record is stored IN THE PLAN ITSELF (not in a machine-local cache):
- Metadata fields:
  - `- Coverage: pass` or `- Coverage: fail`
  - `- Coverage-Fingerprint: <hex>`
  - `- Coverage-Checked: <YYYY-MM-DD> by <model>`
- On a fail:
  - `## Coverage findings` section listing each quoted passage, one bullet per `QUOTE:` line
- Workflow history line:
  - `- <date> coverage <pass|fail> (<tool>): fingerprint <first 12 hex>, model <model>`

All first-party imports are function-local.
"""

from __future__ import annotations

from pathlib import Path
import contextlib
import os
import re
import subprocess
import tempfile
from typing import Any, Mapping, NamedTuple, Sequence

COVERAGE_PASS = "pass"
COVERAGE_FAIL = "fail"
COVERAGE_ABSENT = "absent"

_VALIDATION_HDR_RE = re.compile(r"^##\s*Validation and cross-check\b.*$", re.MULTILINE)
_FINDINGS_HDR_RE = re.compile(r"^##\s*Coverage findings\s*$", re.MULTILINE)


class CoverageRecord(NamedTuple):
    """The coverage record parsed from an IPD document."""

    verdict: str
    fingerprint: str = ""
    date: str = ""
    model: str = ""
    quotes: tuple[str, ...] = ()


class CoverageWriteResult(NamedTuple):
    """Result of attempting to write (and optionally commit) a coverage record."""

    written: bool
    committed: bool
    detail: str = ""


def _resolve_plan_context(resolved_repo: Path, path: Path | None) -> tuple[Any, bool]:
    """Return `(project_context, is_staged)` for `resolved_repo`, honoring companion-staged lane records."""
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import lane_containment as _lc

    ctx = _meta.legacy_context(resolved_repo)
    if path is not None:
        staged_root = _lc.companion_staged_records_root(resolved_repo)
        if staged_root is not None:
            staged_res = staged_root.resolve()
            if staged_res != Path(
                ctx.logical_roots["records"]
            ).resolve() and path.resolve().is_relative_to(staged_res):
                return (
                    type(
                        "_StagedCoverageRecordCtx",
                        (),
                        {
                            "logical_roots": {
                                **ctx.logical_roots,
                                "records": str(staged_res),
                            },
                            "physical_classes": getattr(ctx, "physical_classes", {}),
                            "repo_root": getattr(
                                ctx, "repo_root", Path(resolved_repo).resolve()
                            ),
                            "target_repo": getattr(ctx, "target_repo", None),
                        },
                    )(),
                    True,
                )
    return ctx, False


def _context_for_plan_path(resolved_repo: Path, path: Path | None) -> Any:
    """Return an artifact_meta context for `resolved_repo`, honoring companion-staged lane records."""
    return _resolve_plan_context(resolved_repo, path)[0]


def _resolve_log_state_and_history(
    plan_text: str,
    *,
    state: Any = None,
    history: Sequence[Mapping[str, Any]] | None = None,
    plan_path: Path | str | None = None,
    repo: Path | str | None = None,
) -> tuple[Any, Sequence[Mapping[str, Any]]]:
    """Resolve log-backed `artifact_meta.State` and event history, falling back to `read_text`."""
    from agent_workflows import artifact_core as _core
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import artifact_naming as _naming
    from agent_workflows import project_context as _proj_ctx

    resolved_state = state
    resolved_history: Sequence[Mapping[str, Any]] | None = history

    path: Path | None = Path(plan_path) if plan_path is not None else None
    resolved_repo: Path | None = Path(repo) if repo is not None else None
    if resolved_repo is None and path is not None:
        owner = _proj_ctx.record_owner_root(path)
        if owner is not None:
            resolved_repo = owner
        else:
            cand = _core.repo_root_of(path)
            resolved_repo = path.parent if cand == path.resolve() else cand

    cand_id6: str | None = None
    if (
        resolved_state is not None
        and getattr(resolved_state, "id6", None)
        and not getattr(resolved_state, "id_derived", False)
    ):
        cand_id6 = str(resolved_state.id6).strip() or None
    if not cand_id6:
        cand_id6 = _meta.read_mirror_id6(plan_text) or _meta.read_loose_id(plan_text)
    if not cand_id6 and path is not None:
        parts = _naming.identity_parts(path.name)
        if parts and parts[3]:
            cand_id6 = parts[3]

    if resolved_repo is not None and cand_id6:
        ctx, is_staged = _resolve_plan_context(resolved_repo, path)
        log_path = Path(ctx.logical_roots["records"]) / "meta" / f"{cand_id6}.jsonl"
        if log_path.is_file():
            cache_cm: Any = (
                _meta.force_in_memory_cache() if is_staged else contextlib.nullcontext()
            )
            with _meta.scan_once(), _meta.ephemeral_if_uninitialized(), cache_cm:
                if resolved_state is None:
                    try:
                        resolved_state = _meta.read(cand_id6, project_context=ctx)
                    except Exception:
                        resolved_state = None
                if resolved_history is None:
                    try:
                        resolved_history = _meta.history(cand_id6, project_context=ctx)
                    except Exception:
                        resolved_history = ()

    if resolved_state is None:
        resolved_state = _meta.read_text(
            _meta.metadata_region(plan_text), record_type="ipd"
        )

    return resolved_state, (resolved_history if resolved_history is not None else ())


def _date_and_model_from_history(
    history: Sequence[Mapping[str, Any]],
) -> tuple[str, str] | None:
    """Derive coverage `(date, model)` from the newest `op == 'coverage'` log event, or None."""
    for ev in reversed(list(history)):
        if ev.get("op") != "coverage":
            continue
        obs = str(ev.get("observed_day") or "").strip()
        at_val = str(ev.get("at") or "").strip()
        date = obs if obs else (at_val[:10] if len(at_val) >= 10 else at_val)
        actor = ev.get("actor")
        raw_model = (
            str(actor.get("model") or "").strip() if isinstance(actor, Mapping) else ""
        )
        if not raw_model or raw_model in ("host-default", "by host-default"):
            model = "by host-default"
        else:
            model = raw_model
        return date, model
    return None


def read(
    plan_text: str,
    *,
    state: Any = None,
    history: Sequence[Mapping[str, Any]] | None = None,
    plan_path: Path | str | None = None,
    repo: Path | str | None = None,
) -> CoverageRecord:
    """Read the coverage record from log state/history or `plan_text`.

    Returns a :class:`CoverageRecord` with verdict `pass`, `fail`, or `absent`.
    On `fail`, parses quotes from the `## Coverage findings` section if present.
    """
    resolved_state, resolved_history = _resolve_log_state_and_history(
        plan_text,
        state=state,
        history=history,
        plan_path=plan_path,
        repo=repo,
    )
    fields = getattr(resolved_state, "fields", None) or {}
    verdict = str(fields.get("coverage") or "").strip()
    if verdict not in (COVERAGE_PASS, COVERAGE_FAIL):
        return CoverageRecord(verdict=COVERAGE_ABSENT)

    raw_fp = str(fields.get("coverage_fingerprint") or "").strip()
    fingerprint = raw_fp if (raw_fp and len(raw_fp.split()) == 1) else ""

    from_history = _date_and_model_from_history(resolved_history)
    if from_history is not None:
        date, model = from_history
    else:
        raw_checked = str(fields.get("coverage_checked") or "").strip()
        if raw_checked:
            if " by " in raw_checked:
                date_part, model_part = raw_checked.split(" by ", 1)
                date = date_part.strip()
                raw_model = model_part.strip()
            elif raw_checked.endswith(" by"):
                date = raw_checked[:-3].strip()
                raw_model = ""
            else:
                date = raw_checked
                raw_model = ""
            if not raw_model or raw_model == "host-default":
                model = "by host-default"
            else:
                model = raw_model
        else:
            date, model = "", "by host-default"

    quotes: list[str] = []
    if verdict == COVERAGE_FAIL:
        f_match = _FINDINGS_HDR_RE.search(plan_text)
        if f_match:
            start_pos = f_match.end()
            # find next H2 or EOF
            rest = plan_text[start_pos:]
            next_h2 = re.search(r"^##\s+", rest, re.MULTILINE)
            section_text = rest[: next_h2.start()] if next_h2 else rest
            for line in section_text.splitlines():
                stripped = line.strip()
                if stripped.startswith("- ") or stripped.startswith("* "):
                    bullet = stripped[2:].strip()
                    if (
                        bullet.startswith('"')
                        and bullet.endswith('"')
                        and len(bullet) >= 2
                    ):
                        bullet = bullet[1:-1]
                    quotes.append(bullet)

    return CoverageRecord(
        verdict=verdict,
        fingerprint=fingerprint,
        date=date,
        model=model,
        quotes=tuple(quotes),
    )


def is_current(
    plan_text: str,
    *,
    state: Any = None,
    history: Sequence[Mapping[str, Any]] | None = None,
    plan_path: Path | str | None = None,
    repo: Path | str | None = None,
) -> bool:
    """Return True iff the plan contains a current coverage record matching its fingerprint."""
    rec = read(
        plan_text,
        state=state,
        history=history,
        plan_path=plan_path,
        repo=repo,
    )
    if rec.verdict not in (COVERAGE_PASS, COVERAGE_FAIL) or not rec.fingerprint:
        return False
    from agent_workflows.runner_shared import probe_cache_digest

    return rec.fingerprint == probe_cache_digest(plan_text)


def _update_coverage_findings_section(
    text: str, verdict: str, quotes: Sequence[str]
) -> str:
    """Update or remove the `## Coverage findings` H2 body section (`45xew-rij49` N3)."""
    updated = text
    f_match = _FINDINGS_HDR_RE.search(updated)
    if f_match:
        start_pos = f_match.start()
        rest = updated[f_match.end() :]
        next_h2 = re.search(r"^##\s+", rest, re.MULTILINE)
        end_pos = (f_match.end() + next_h2.start()) if next_h2 else len(updated)
        updated = (
            updated[:start_pos].rstrip() + "\n\n" + updated[end_pos:].lstrip()
        ).rstrip() + "\n"

    if verdict == COVERAGE_FAIL:
        findings_block = ["## Coverage findings", ""]
        for q in quotes:
            findings_block.append(f'- "{q}"')
        findings_str = "\n".join(findings_block) + "\n\n"

        v_match = _VALIDATION_HDR_RE.search(updated)
        if v_match:
            insert_pos = v_match.start()
            updated = (
                updated[:insert_pos].rstrip()
                + "\n\n"
                + findings_str
                + updated[insert_pos:]
            )
        else:
            updated = updated.rstrip() + "\n\n" + findings_str
        updated = updated.rstrip() + "\n"
    return updated


def _restore_file_bytes(path: Path, raw_bytes: bytes) -> None:
    """Atomically restore `raw_bytes` to `path` so a failed append leaves zero partial write."""
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".aw-restore-")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(raw_bytes)
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def write(
    plan_path: Path | str,
    verdict: str,
    quotes: Sequence[str] = (),
    model: str = "",
    tool: str = "",
    *,
    commit: bool = False,
    host: str | None = None,
    repo: Path | str | None = None,
) -> CoverageWriteResult:
    """Write the coverage record into `plan_path` through `artifact_meta.append`.

    Sets `- Coverage:`, `- Coverage-Fingerprint:`, `- Coverage-Checked:` metadata fields
    and prepends the workflow history line via one `op: "coverage"` event, while updating or
    removing the `## Coverage findings` body section (`45xew-rij49` N3). All first-party imports
    are function-local.

    When `commit=True`, checks if `git status --porcelain -- <plan>` shows uncommitted changes
    BEFORE writing; if so, writes the record without committing and returns `written=True, committed=False`.
    Otherwise makes one path-scoped commit of the plan file. A failed commit restores staged index and never raises.
    If `artifact_meta.append` raises, restores the pre-call bytes and returns `written=False, committed=False`.
    """
    path = Path(plan_path)
    if not path.is_file():
        return CoverageWriteResult(
            written=False, committed=False, detail=f"plan file not found: {path}"
        )

    pre_bytes = path.read_bytes()
    plan_text = pre_bytes.decode("utf-8")

    from agent_workflows import artifact_core as _core
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import project_context as _proj_ctx
    from agent_workflows.runner_shared import probe_cache_digest

    fingerprint = probe_cache_digest(plan_text)

    raw_model = (model or "").strip()
    if not raw_model or raw_model in ("host-default", "by host-default"):
        clean_model = ""
        hist_model = "by host-default"
    else:
        clean_model = raw_model.removeprefix("by ").strip()
        hist_model = clean_model or "by host-default"

    tool_str = (tool or "").strip() or "aw oc run"
    if host is not None:
        resolved_host = host
    elif "codex" in tool_str:
        resolved_host = "codex"
    elif "agy" in tool_str:
        resolved_host = "agy"
    else:
        resolved_host = "oc"

    if repo is not None:
        resolved_repo = Path(repo)
    else:
        owner = _proj_ctx.record_owner_root(path)
        if owner is not None:
            resolved_repo = owner
        else:
            cand = _core.repo_root_of(path)
            resolved_repo = path.parent if cand == path.resolve() else cand

    git_repo = _proj_ctx.record_git_root(path) or resolved_repo
    git_repo_res = Path(git_repo).resolve()
    path_res = path.resolve()
    rel_path = (
        str(path_res.relative_to(git_repo_res))
        if path_res.is_relative_to(git_repo_res)
        else str(path)
    )

    try:
        id6 = _meta.file_id6(
            path, _meta.read_mirror_id6(plan_text) or _meta.read_loose_id(plan_text)
        )
    except Exception as exc:
        return CoverageWriteResult(
            written=False,
            committed=False,
            detail=str(exc),
        )

    ctx = _context_for_plan_path(resolved_repo, path)
    log_path = (Path(ctx.logical_roots["records"]) / "meta" / f"{id6}.jsonl").resolve()
    log_in_git = log_path.is_relative_to(git_repo_res)
    log_rel = str(log_path.relative_to(git_repo_res)) if log_in_git else str(log_path)

    dirty_paths = [rel_path]
    if log_in_git and log_rel != rel_path:
        dirty_paths.append(log_rel)

    # 1. Dirty-plan and dirty-log check before writing if commit=True
    dirty = False
    dirty_reason = ""
    if commit:
        st_proc = subprocess.run(
            ["git", "--no-optional-locks", "status", "--porcelain", "--", *dirty_paths],
            cwd=str(git_repo),
            capture_output=True,
            text=True,
            check=False,
        )
        if st_proc.returncode == 0 and st_proc.stdout.strip():
            dirty = True
            dirty_reason = (
                f"plan or companion log ({', '.join(dirty_paths)}) already has "
                "uncommitted changes; record written without commit"
            )

    # 2. Update/remove ## Coverage findings body section (N3) and append op="coverage".
    body_text = _update_coverage_findings_section(plan_text, verdict, quotes)

    event: dict[str, object] = {
        "op": "coverage",
        "coverage": verdict,
        "coverage_fingerprint": fingerprint,
        "message": f"fingerprint {fingerprint[:12]}, model {hist_model}",
    }
    actor_dict: dict[str, str] = {"tool": tool_str}
    if clean_model:
        actor_dict["model"] = clean_model

    try:
        if body_text != plan_text:
            _core.atomic_write(path, body_text)
        append_res = _meta.append(
            id6,
            [event],
            actor=actor_dict,
            project_context=ctx,
        )
        if not isinstance(append_res, Mapping) or not append_res.get("committed"):
            err_detail = (
                str(append_res.get("error") or "artifact_meta.append did not commit")
                if isinstance(append_res, Mapping)
                else "artifact_meta.append did not commit"
            )
            if path.is_file() and path.read_bytes() != pre_bytes:
                _restore_file_bytes(path, pre_bytes)
            return CoverageWriteResult(
                written=False,
                committed=False,
                detail=err_detail,
            )
    except Exception as exc:
        if path.is_file() and path.read_bytes() != pre_bytes:
            _restore_file_bytes(path, pre_bytes)
        return CoverageWriteResult(
            written=False,
            committed=False,
            detail=str(exc),
        )

    if not commit:
        return CoverageWriteResult(written=True, committed=False, detail="")

    if dirty:
        return CoverageWriteResult(written=True, committed=False, detail=dirty_reason)

    # 3. Git add and commit (plan file + companion log)
    stage_paths = [rel_path]
    if log_in_git and log_rel != rel_path and log_path.exists():
        stage_paths.append(log_rel)

    add_proc = subprocess.run(
        ["git", "add", "--", *stage_paths],
        cwd=str(git_repo),
        capture_output=True,
        text=True,
        check=False,
    )
    if add_proc.returncode != 0:
        return CoverageWriteResult(
            written=True,
            committed=False,
            detail=f"git add failed: {add_proc.stderr.strip()}",
        )

    from agent_workflows import git_commit_helper as _gch

    commit_msg = f"coverage({resolved_host}): record the coverage answer for {id6}"
    ident = _gch.agent_commit_identity(
        git_repo,
        model=None if hist_model == "by host-default" else hist_model,
        item_id6=id6,
        message=commit_msg,
    )
    commit_proc = subprocess.run(
        ["git", "commit", "-m", ident.message, "--", *stage_paths],
        cwd=str(git_repo),
        env=ident.env,
        capture_output=True,
        text=True,
        check=False,
    )
    if commit_proc.returncode != 0:
        subprocess.run(
            ["git", "restore", "--staged", "--", *stage_paths],
            cwd=str(git_repo),
            capture_output=True,
            text=True,
            check=False,
        )
        return CoverageWriteResult(
            written=True,
            committed=False,
            detail=f"git commit failed: {commit_proc.stderr.strip()}",
        )

    return CoverageWriteResult(written=True, committed=True, detail="")
