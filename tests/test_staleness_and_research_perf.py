"""Behavioral, invalidation, fallback, and performance regression tests for
HEAD-keyed persistent review-staleness caching in ``plan_readiness`` and
SQLite-backed ``scoped_pipeline_state`` / ``cited_by_executed_ids`` in ``research_index``.

IPD 79gec-naq67 (Set attdbperf Order 02).
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import sqlite3
import stat
import subprocess
from pathlib import Path
from typing import Any, Iterator, List, Optional, Union
from unittest.mock import patch

import pytest

from agent_workflows import artifact_core as _core
from agent_workflows import artifact_meta as _meta
from agent_workflows import plan_readiness as _pr
from agent_workflows import research_contract as _rc
from agent_workflows import research_index as _ri
from tests.record_builder import RecordBuilder


# --------------------------------------------------------------------------------------
# Shared fixture helpers
# --------------------------------------------------------------------------------------


_BASE_PLAN_BODY = """## Goal
Goal for {id6}.

## Detailed Implementation Checklist (TODO)
### Task group 1: work
- [ ] E-01 Work item for {id6}
{e01_extra}  - Depends on: none
  - Expected outcome: done
  - Execution state: pending

## Project conventions discovered (Step 0)
None.

## Findings
None.

## Proposed changes (ordered, validatable)
None.

## Deferred / out of scope (with reason)
None.

## Scope check
None.

## Required tests / validation
None.

## Spec / documentation sync
None.

## Open questions
{open_questions}

## Validation and cross-check (verify before reporting done)
- [ ] V-01 validates E-01
  - Required evidence: check.
  - Observed evidence:
  - Result: pending

## Approval and execution gate
- Size assessment: standard
- Cohesion rationale: not required
"""


_OQ_OPEN = (
    "### OQ-01: Blocking question\n"
    "- Blocking: yes\n"
    "- Status: open\n"
    "- Owner: author\n"
    "- Resolution or deferral rationale: pending.\n"
)

_OQ_RESOLVED = (
    "### OQ-01: Blocking question\n"
    "- Blocking: yes\n"
    "- Status: resolved\n"
    "- Owner: author\n"
    "- Resolution or deferral rationale: resolved.\n"
)


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=repo,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_git_v2_repo(
    tmp_path: Path, name: str = "repo", *, init_db: bool = True
) -> Path:
    """Create a metadata-v2 git repository with optional warm ``.aw/state/index.db``."""
    repo = (tmp_path / name).resolve()
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test Author")
    _git(repo, "config", "user.email", "test@example.com")

    cfg = repo / ".aw" / "config" / "project.json"
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text('{"metadata_schema": 2}\n', encoding="utf-8")

    recs = repo / ".aw" / "records"
    for sub in (
        "meta",
        "plans/pending",
        "plans/executed",
        "specs",
        "backlog",
        "backlog/done",
        "research",
    ):
        (recs / sub).mkdir(parents=True, exist_ok=True)

    (repo / "README.md").write_text("# test repo\n", encoding="utf-8")
    _git(repo, "add", ".aw/config/project.json", "README.md")
    _git(repo, "commit", "-m", "chore: initial repo")

    if init_db:
        _build_index_db(repo)
    return repo


def _build_index_db(repo: Path, *, ctx: Any = None) -> Path:
    resolved_ctx = ctx if ctx is not None else _meta.legacy_context(repo)
    records_root = Path(resolved_ctx.logical_roots["records"])
    state_root = Path(resolved_ctx.logical_roots["state"])
    conn = _meta.open_cache(records_root, state_root, in_memory=False)
    try:
        _meta.check_freshness(
            conn, records_root, project_context=resolved_ctx, repo_root=repo
        )
    finally:
        conn.close()
    return state_root / "index.db"


def _write_v2_plan(
    repo: Path,
    *,
    id6: str,
    order: int = 1,
    slug: str = "plan",
    status: str = "reviewed",
    disposition: str = "pending",
    scope_paths: str = "README.md",
    open_questions: str = "None.\n",
    e01_extra: str = "",
) -> Path:
    readiness: Optional[str] = (
        "go-pending-approval"
        if status in ("reviewed", "approved", "auto-approved")
        else None
    )
    history = (
        ["- 2026-10-15 /plan-review (reviewer): APPROVE"]
        if status in ("reviewed", "approved", "auto-approved")
        else [f"- 2026-10-15 {status} (author): created."]
    )
    body = _BASE_PLAN_BODY.format(
        id6=id6, e01_extra=e01_extra, open_questions=open_questions
    )
    return Path(
        RecordBuilder(repo).plan(
            id6=id6,
            title=f"Plan {id6}",
            when="2026-10-15",
            status=status,
            disposition=disposition,
            work_kind="chore",
            priority="medium",
            set="perf",
            order=order,
            slug=slug,
            scope_paths=scope_paths,
            item_dependencies="none",
            author="test",
            highest_e_allocated="01",
            readiness=readiness,
            history=history,
            body=body,
            open_questions=open_questions,
            raw_fields={
                "Concern": f"Concern for {id6}.",
                "Scope": f"Scope for {id6}.",
            },
        )
    )


def _bump_mtime(path: Path, delta_ns: int = 2_000_000) -> None:
    st = path.stat()
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + delta_ns))


def _append_log_event(repo: Path, id6: str, event: dict[str, Any]) -> Path:
    log_path = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    lines = [
        ln for ln in log_path.read_text(encoding="utf-8").splitlines() if ln.strip()
    ]
    last_seq = json.loads(lines[-1])["seq"] if lines else 0
    rec = dict(event)
    rec.setdefault("v", 1)
    rec["seq"] = last_seq + 1
    rec["append"] = last_seq + 1
    lines.append(json.dumps(rec))
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    _bump_mtime(log_path)
    return log_path


def _write_v2_research(
    repo: Path,
    *,
    set_id: str,
    order: int,
    id6: str,
    slug: str,
    kind: str,
    status: Optional[str],
    created: str = "20260801",
    model: Optional[str] = None,
    outcome: str = "none-yet",
    body: str = "",
    tier: str = "root",
    shard_month: str = "202608",
    topic: Optional[List[str]] = None,
    consumed_by: Optional[List[str]] = None,
) -> Path:
    name = _rc.format_name(
        _rc.ResearchName(
            date=created,
            set_id=set_id,
            order=f"{order:02d}",
            id6=id6,
            slug=slug,
            model=model,
            kind=kind,
        )
    )
    rel_dest = (
        f"research/{name}"
        if tier == "root"
        else f"research/{tier}/{shard_month}/{name}"
    )
    fields: dict[str, object] = {
        "created": created,
        "set": set_id,
        "order": int(order),
        "topic": topic if topic is not None else ["perf"],
        "model": model or None,
        "research_kind": kind,
        "outcome": outcome,
        "summary": f"Summary for {id6}",
        "consumed_by": list(consumed_by) if consumed_by is not None else [],
    }
    if status is not None and status != "":
        fields["status"] = status
    body_text = f"\n{body}\n" if body else "\n"
    return Path(
        RecordBuilder(repo).materialize(
            "research",
            id6=id6,
            destination=rel_dest,
            fields=fields,
            body=body_text,
            overwrite=True,
        )
    )


# --------------------------------------------------------------------------------------
# Task Group 1 & 2 (E-01, E-02): Persistent HEAD-keyed review_staleness_index
# --------------------------------------------------------------------------------------


def test_persistent_staleness_cache_hit_across_process_zero_git_and_zero_reads(
    tmp_path: Path,
) -> None:
    """Clearing _STALENESS_CACHE alone serves verdicts from SQLite with 0 git calls and 0 Markdown reads."""
    repo = _init_git_v2_repo(tmp_path, init_db=True)
    _pr.clear_review_staleness_cache(repo_root=repo)

    p_stale = _write_v2_plan(
        repo,
        id6="st0001",
        order=1,
        slug="stale",
        status="reviewed",
        open_questions=_OQ_OPEN,
    )
    p_clean = _write_v2_plan(
        repo, id6="cl0001", order=2, slug="clean", status="reviewed"
    )
    p_draft = _write_v2_plan(repo, id6="dr0001", order=3, slug="draft", status="draft")
    _git(repo, "add", ".aw/records")
    _git(repo, "commit", "-m", "plan-review: st0001 and cl0001")

    # Resolve OQ-01 in p_stale so it becomes stale.
    p_stale.write_text(
        p_stale.read_text(encoding="utf-8").replace(_OQ_OPEN, _OQ_RESOLVED),
        encoding="utf-8",
    )
    _bump_mtime(p_stale)
    _build_index_db(repo)

    plans = [p_stale, p_clean, p_draft]
    rel_stale = p_stale.relative_to(repo).as_posix()
    rel_clean = p_clean.relative_to(repo).as_posix()
    rel_draft = p_draft.relative_to(repo).as_posix()

    # Cold call populates SQLite review_staleness_cache.
    res1 = _pr.review_staleness_index(repo, plans)
    assert rel_stale in res1
    assert res1[rel_stale].reasons == ("answered-blocking-question",)
    assert res1[rel_stale].question_ids == ("OQ-01",)
    assert rel_clean not in res1
    assert rel_draft not in res1

    # Simulate a fresh Python process by clearing only in-memory _STALENESS_CACHE.
    _pr._STALENESS_CACHE.clear()

    real_run = subprocess.run
    real_popen = subprocess.Popen
    real_read_text = Path.read_text
    git_calls: List[Any] = []
    md_reads: List[Path] = []

    def spy_run(*args: Any, **kwargs: Any) -> Any:
        git_calls.append(("run", args[0] if args else kwargs.get("args")))
        return real_run(*args, **kwargs)

    def spy_popen(*args: Any, **kwargs: Any) -> Any:
        git_calls.append(("popen", args[0] if args else kwargs.get("args")))
        return real_popen(*args, **kwargs)

    def spy_read_text(self: Path, *args: Any, **kwargs: Any) -> str:
        if self.suffix == ".md":
            md_reads.append(self)
        return real_read_text(self, *args, **kwargs)

    with (
        patch.object(subprocess, "run", side_effect=spy_run),
        patch.object(subprocess, "Popen", side_effect=spy_popen),
        patch.object(Path, "read_text", autospec=True, side_effect=spy_read_text),
    ):
        res2 = _pr.review_staleness_index(repo, plans)

    assert res2 == res1
    assert (
        git_calls == []
    ), f"expected 0 git subprocesses on persistent hit, got {git_calls}"
    assert (
        md_reads == []
    ), f"expected 0 Markdown reads on persistent hit, got {md_reads}"


def test_zero_arg_clear_review_staleness_cache_cross_process_invalidation(
    tmp_path: Path,
) -> None:
    """Zero-arg clear_review_staleness_cache() invalidates pre-existing SQLite rows even when _SEEN_STALENESS_REPOS is empty."""
    # Isolate global staleness-clear bookkeeping so zero-arg clear_review_staleness_cache()
    # never deletes rows from the shared live repository index.db under parallel xdist workers.
    saved_seen = set(_pr._SEEN_STALENESS_REPOS)
    saved_cleared = dict(_pr._CLEARED_REPOS_AT_GEN)
    saved_gen = _pr._STALENESS_CLEAR_GEN
    try:
        _pr._SEEN_STALENESS_REPOS.clear()
        _pr._CLEARED_REPOS_AT_GEN.clear()
        _pr._STALENESS_CACHE.clear()
        repo = _init_git_v2_repo(tmp_path, init_db=True)
        plan = _write_v2_plan(repo, id6="clr001", status="reviewed")
        _git(repo, "add", ".aw/records")
        _git(repo, "commit", "-m", "plan-review: clr001")
        _build_index_db(repo)

        # Prime SQLite cache.
        assert _pr.review_staleness_index(repo, [plan]) == {}
        ctx = _meta.legacy_context(repo)
        rel = plan.relative_to(repo).as_posix()
        assert rel in _meta.read_review_staleness_cache([rel], project_context=ctx)

        # Simulate a fresh process that has never seen `repo`, then call zero-arg clear.
        _pr._STALENESS_CACHE.clear()
        _pr._SEEN_STALENESS_REPOS.clear()
        _pr.clear_review_staleness_cache()

        real_run = subprocess.run
        git_log_calls: List[Any] = []

        def spy_run(*args: Any, **kwargs: Any) -> Any:
            cmd = args[0] if args else kwargs.get("args")
            if (
                isinstance(cmd, list)
                and len(cmd) >= 2
                and cmd[0] == "git"
                and cmd[1] == "log"
            ):
                git_log_calls.append(cmd)
            return real_run(*args, **kwargs)

        # First call after zero-arg clear must clear SQLite rows and re-run git log.
        with patch.object(subprocess, "run", side_effect=spy_run):
            assert _pr.review_staleness_index(repo, [plan]) == {}
        assert len(git_log_calls) == 1

        # Subsequent fresh-process hit (clearing _STALENESS_CACHE only) must hit SQLite with 0 git log calls.
        _pr._STALENESS_CACHE.clear()
        git_log_calls.clear()
        with patch.object(subprocess, "run", side_effect=spy_run):
            assert _pr.review_staleness_index(repo, [plan]) == {}
        assert git_log_calls == []

        # Explicit repo_root clear removes persistent rows immediately.
        _pr.clear_review_staleness_cache(repo_root=repo)
        assert _meta.read_review_staleness_cache([rel], project_context=ctx) == {}
    finally:
        _pr._SEEN_STALENESS_REPOS.clear()
        _pr._SEEN_STALENESS_REPOS.update(saved_seen)
        _pr._CLEARED_REPOS_AT_GEN.clear()
        _pr._CLEARED_REPOS_AT_GEN.update(saved_cleared)
        _pr._STALENESS_CLEAR_GEN = saved_gen


def test_invalidation_on_plan_edit_log_edit_head_advance_and_non_ancestor_reset(
    tmp_path: Path,
) -> None:
    """Verify invalidation across plan edit, log edit, ancestor HEAD advance, plan-review commit, log-only plan-review commit, and non-ancestor reset."""
    repo = _init_git_v2_repo(tmp_path, init_db=True)
    _pr.clear_review_staleness_cache(repo_root=repo)
    plan = _write_v2_plan(
        repo,
        id6="inv001",
        status="reviewed",
        scope_paths="README.md",
        open_questions=_OQ_OPEN,
    )
    _git(repo, "add", ".aw/records")
    _git(repo, "commit", "-m", "plan-review: initial inv001")
    rev1_sha = _git(repo, "rev-parse", "HEAD")
    _build_index_db(repo)
    rel = plan.relative_to(repo).as_posix()

    # 1. Clean right after review -> cached.
    assert _pr.review_staleness_index(repo, [plan]) == {}

    # 2. Plan edit invalidates persistent cache.
    plan.write_text(
        plan.read_text(encoding="utf-8").replace(_OQ_OPEN, _OQ_RESOLVED),
        encoding="utf-8",
    )
    _bump_mtime(plan)
    _pr._STALENESS_CACHE.clear()
    res_plan_edit = _pr.review_staleness_index(repo, [plan])
    assert rel in res_plan_edit
    assert res_plan_edit[rel].reasons == ("answered-blocking-question",)
    assert res_plan_edit[rel].reviewed_commit == rev1_sha

    # 3. Unrelated commit advances HEAD on a verified ancestor -> incremental check reuses cached stale verdict with 0 cat-file and 0 Markdown opens!
    (repo / "README.md").write_text("# unrelated change\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-m", "docs: unrelated readme edit")
    head_after_unrelated = _git(repo, "rev-parse", "HEAD")
    _pr._STALENESS_CACHE.clear()

    real_run = subprocess.run
    real_popen = subprocess.Popen
    real_read_text = Path.read_text
    seen_cmds: List[List[str]] = []
    popen_cmds: List[List[str]] = []
    md_reads: List[Path] = []

    def spy_run(*args: Any, **kwargs: Any) -> Any:
        cmd = args[0] if args else kwargs.get("args")
        if isinstance(cmd, list):
            seen_cmds.append(cmd)
        return real_run(*args, **kwargs)

    def spy_popen(*args: Any, **kwargs: Any) -> Any:
        cmd = args[0] if args else kwargs.get("args")
        if isinstance(cmd, list):
            popen_cmds.append(cmd)
        return real_popen(*args, **kwargs)

    def spy_read_text(self: Path, *args: Any, **kwargs: Any) -> str:
        if self.suffix == ".md":
            md_reads.append(self)
        return real_read_text(self, *args, **kwargs)

    with (
        patch.object(subprocess, "run", side_effect=spy_run),
        patch.object(subprocess, "Popen", side_effect=spy_popen),
        patch.object(Path, "read_text", autospec=True, side_effect=spy_read_text),
    ):
        res_inc = _pr.review_staleness_index(repo, [plan])

    assert res_inc == res_plan_edit
    assert any(c[:3] == ["git", "merge-base", "--is-ancestor"] for c in seen_cmds)
    assert any(
        c[:2] == ["git", "log"] and f"{rev1_sha}..{head_after_unrelated}" in c
        for c in seen_cmds
    )
    assert not any(
        "cat-file" in c for c in popen_cmds
    ), f"incremental reuse must not spawn git cat-file, got {popen_cmds}"
    assert md_reads == [], "incremental reuse must not open Markdown files"

    # Cached head_sha should have advanced to head_after_unrelated -> next fresh-process call spawns 0 git log/cat-file/merge-base subprocesses.
    _pr._STALENESS_CACHE.clear()
    seen_cmds.clear()
    with patch.object(subprocess, "run", side_effect=spy_run):
        assert _pr.review_staleness_index(repo, [plan]) == res_plan_edit
    assert not any(
        len(c) >= 2 and c[0] == "git" and c[1] in ("log", "cat-file", "merge-base")
        for c in seen_cmds
    ), f"expected 0 git log/cat-file/merge-base calls on exact hit, got {seen_cmds}"

    # 4. New plan-review: commit touching plan body clears staleness even if file stat is identical.
    st_before = plan.stat()
    _git(repo, "add", rel)
    _git(repo, "commit", "-m", "plan-review: re-approve inv001 after OQ resolution")
    os.utime(plan, ns=(st_before.st_atime_ns, st_before.st_mtime_ns))
    _pr._STALENESS_CACHE.clear()
    assert _pr.review_staleness_index(repo, [plan]) == {}

    # 5. Log-only Scope-Paths edit invalidates persistent cache and flags substantive-edit.
    log_path = _append_log_event(
        repo,
        "inv001",
        {
            "op": "set",
            "at": "2026-10-16T00:00:00Z",
            "actor": {"tool": "aw set"},
            "fields": {
                "scope_paths": ["README.md", "agent_workflows/plan_readiness.py"]
            },
        },
    )
    _pr._STALENESS_CACHE.clear()
    res_log_edit = _pr.review_staleness_index(repo, [plan])
    assert rel in res_log_edit
    assert "substantive-edit" in res_log_edit[rel].reasons

    # 6. Log-only plan-review: commit clears staleness even if log mtime/size stay identical to cached row!
    log_st_before = log_path.stat()
    _git(repo, "add", log_path.relative_to(repo).as_posix())
    _git(repo, "commit", "-m", "plan-review: log-only re-review for inv001")
    os.utime(log_path, ns=(log_st_before.st_atime_ns, log_st_before.st_mtime_ns))
    _pr._STALENESS_CACHE.clear()
    assert _pr.review_staleness_index(repo, [plan]) == {}

    # 7. Non-ancestor HEAD reset/amend invalidates cache even when file & log stats are unchanged.
    # Reset back one commit (dropping the log-only plan-review commit), keeping working tree file/log untouched.
    plan_st = plan.stat()
    log_st = log_path.stat()
    _git(repo, "reset", "--soft", "HEAD~1")
    os.utime(plan, ns=(plan_st.st_atime_ns, plan_st.st_mtime_ns))
    os.utime(log_path, ns=(log_st.st_atime_ns, log_st.st_mtime_ns))
    _pr._STALENESS_CACHE.clear()
    res_after_reset = _pr.review_staleness_index(repo, [plan])
    assert rel in res_after_reset
    assert "substantive-edit" in res_after_reset[rel].reasons


@pytest.mark.core
def test_resolve_head_sha_worktree_packed_refs_detached_and_cycles(
    tmp_path: Path,
) -> None:
    """Verify _resolve_head_sha handles linked worktrees (relative gitdir/commondir), packed-refs, detached HEAD, unborn HEAD, non-git dirs, and symref cycles."""
    repo = _init_git_v2_repo(tmp_path, name="mainrepo", init_db=False)
    expected_sha = _git(repo, "rev-parse", "HEAD")

    # Standard repo: 0 subprocess calls.
    with patch.object(
        subprocess, "run", side_effect=AssertionError("unexpected git subprocess")
    ):
        assert _pr._resolve_head_sha(repo) == expected_sha

    # Linked worktree with relative gitdir: and relative commondir: 0 subprocess calls.
    wt_dir = tmp_path / "wt_lane"
    _git(repo, "worktree", "add", "-b", "lane-branch", str(wt_dir), "HEAD")
    # Convert .git file to relative gitdir: to test relative resolution explicitly.
    # Unlink first because Git on Windows marks worktree .git files hidden, which
    # causes direct open(..., "w") truncation to fail with PermissionError.
    wt_dot_git = wt_dir / ".git"
    abs_gitdir = wt_dot_git.read_text(encoding="utf-8").split("gitdir:", 1)[1].strip()
    rel_gitdir = os.path.relpath(abs_gitdir, wt_dir).replace("\\", "/")
    wt_dot_git.unlink()
    wt_dot_git.write_text(f"gitdir: {rel_gitdir}\n", encoding="utf-8")
    with patch.object(
        subprocess, "run", side_effect=AssertionError("unexpected git subprocess")
    ):
        assert _pr._resolve_head_sha(wt_dir) == expected_sha

    # Packed-refs (no loose ref file): 0 subprocess calls.
    _git(repo, "pack-refs", "--all")
    loose_ref = repo / ".git" / "refs" / "heads" / "lane-branch"
    assert not loose_ref.exists()
    with patch.object(
        subprocess, "run", side_effect=AssertionError("unexpected git subprocess")
    ):
        assert _pr._resolve_head_sha(wt_dir) == expected_sha

    # Detached HEAD: 0 subprocess calls.
    _git(wt_dir, "checkout", "--detach", "HEAD")
    with patch.object(
        subprocess, "run", side_effect=AssertionError("unexpected git subprocess")
    ):
        assert _pr._resolve_head_sha(wt_dir) == expected_sha

    # Unborn HEAD returns None.
    unborn = tmp_path / "unborn"
    unborn.mkdir()
    _git(unborn, "init", "-b", "main")
    assert _pr._resolve_head_sha(unborn) is None
    assert _pr.review_staleness_index(unborn, [unborn / "plan.ipd.md"]) == {}

    # Non-git directory returns None and creates no .aw/state/.
    non_git = tmp_path / "nongit"
    non_git.mkdir()
    assert _pr._resolve_head_sha(non_git) is None
    assert _pr.review_staleness_index(non_git, [non_git / "plan.ipd.md"]) == {}
    assert not (non_git / ".aw" / "state").exists()

    # Symbolic ref cycle terminates safely without hanging.
    cyc_dir = tmp_path / "symcycle"
    (cyc_dir / ".git" / "refs" / "heads").mkdir(parents=True)
    (cyc_dir / ".git" / "HEAD").write_text("ref: refs/heads/a\n", encoding="utf-8")
    (cyc_dir / ".git" / "refs" / "heads" / "a").write_text(
        "ref: refs/heads/b\n", encoding="utf-8"
    )
    (cyc_dir / ".git" / "refs" / "heads" / "b").write_text(
        "ref: refs/heads/a\n", encoding="utf-8"
    )
    assert _pr._resolve_head_sha(cyc_dir) is None


def test_cold_miss_prefilters_non_candidates_without_opening_markdown_and_scopes_strictly(
    tmp_path: Path,
) -> None:
    """On cold misses in a v2 repo, non-candidate statuses are skipped without reading their Markdown files, and unpassed siblings are never touched."""
    repo = _init_git_v2_repo(tmp_path, init_db=True)
    _pr.clear_review_staleness_cache(repo_root=repo)

    p_draft = _write_v2_plan(repo, id6="nd0001", order=1, slug="draft", status="draft")
    p_torev = _write_v2_plan(
        repo, id6="nt0001", order=2, slug="torev", status="to-review"
    )
    p_exec = _write_v2_plan(
        repo,
        id6="ne0001",
        order=3,
        slug="exec",
        status="executed",
        disposition="executed",
    )
    p_rev = _write_v2_plan(repo, id6="nr0001", order=4, slug="rev", status="reviewed")
    p_unpassed = _write_v2_plan(
        repo,
        id6="nu0001",
        order=5,
        slug="unpassed",
        status="reviewed",
        open_questions=_OQ_OPEN,
    )
    _git(repo, "add", ".aw/records")
    _git(repo, "commit", "-m", "plan-review: nr0001 and nu0001")
    p_unpassed.write_text(
        p_unpassed.read_text(encoding="utf-8").replace(_OQ_OPEN, _OQ_RESOLVED),
        encoding="utf-8",
    )
    _build_index_db(repo)

    real_read_text = Path.read_text
    opened_md: List[Path] = []

    def spy_read_text(self: Path, *args: Any, **kwargs: Any) -> str:
        if self.suffix == ".md":
            opened_md.append(self.resolve())
        return real_read_text(self, *args, **kwargs)

    with patch.object(Path, "read_text", autospec=True, side_effect=spy_read_text):
        res = _pr.review_staleness_index(repo, [p_draft, p_torev, p_exec, p_rev])

    assert res == {}
    # Non-candidate plans and unpassed sibling plans must NOT be opened.
    assert p_draft.resolve() not in opened_md
    assert p_torev.resolve() not in opened_md
    assert p_exec.resolve() not in opened_md
    assert p_unpassed.resolve() not in opened_md
    # Only the true candidate reviewed plan was opened on cold miss.
    assert p_rev.resolve() in opened_md


def test_uninitialized_readonly_corrupt_cache_and_transient_git_failure_safety(
    tmp_path: Path,
) -> None:
    """Uninitialized repos, read-only DBs, corrupt cache JSON, and transient git failures all behave safely."""
    _pr._STALENESS_CACHE.clear()

    # 1. Uninitialized repo (no .aw/state/): never creates .aw/state/.
    uninit = _init_git_v2_repo(tmp_path, name="uninit", init_db=False)
    p_uninit = _write_v2_plan(
        uninit, id6="un0001", status="reviewed", open_questions=_OQ_OPEN
    )
    _git(uninit, "add", ".aw/records")
    _git(uninit, "commit", "-m", "plan-review: un0001")
    p_uninit.write_text(
        p_uninit.read_text(encoding="utf-8").replace(_OQ_OPEN, _OQ_RESOLVED),
        encoding="utf-8",
    )
    # Remove any .aw/state/ created by RecordBuilder fixture authoring so the repo is truly uninitialized.
    shutil.rmtree(uninit / ".aw" / "state", ignore_errors=True)
    assert not (uninit / ".aw" / "state").exists()
    res_uninit = _pr.review_staleness_index(uninit, [p_uninit])
    assert p_uninit.relative_to(uninit).as_posix() in res_uninit
    assert not (uninit / ".aw" / "state").exists()

    # 2. Read-only index.db: fails open without raising.
    ro_repo = _init_git_v2_repo(tmp_path, name="rorepo", init_db=True)
    p_ro = _write_v2_plan(
        ro_repo, id6="ro0001", status="reviewed", open_questions=_OQ_OPEN
    )
    _git(ro_repo, "add", ".aw/records")
    _git(ro_repo, "commit", "-m", "plan-review: ro0001")
    p_ro.write_text(
        p_ro.read_text(encoding="utf-8").replace(_OQ_OPEN, _OQ_RESOLVED),
        encoding="utf-8",
    )
    db_path = _build_index_db(ro_repo)
    orig_mode = db_path.stat().st_mode
    try:
        os.chmod(db_path, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
        _pr._STALENESS_CACHE.clear()
        res_ro = _pr.review_staleness_index(ro_repo, [p_ro])
        assert p_ro.relative_to(ro_repo).as_posix() in res_ro
    finally:
        for db_file in (
            db_path,
            db_path.with_name(db_path.name + "-wal"),
            db_path.with_name(db_path.name + "-shm"),
        ):
            if db_file.exists():
                os.chmod(db_file, orig_mode)

    # 3. Transient git failure must NOT persist None into review_staleness_cache.
    _pr.clear_review_staleness_cache(repo_root=ro_repo)
    rel_ro = p_ro.relative_to(ro_repo).as_posix()
    real_run = subprocess.run

    def fail_git_log(*args: Any, **kwargs: Any) -> Any:
        cmd = args[0] if args else kwargs.get("args")
        if (
            isinstance(cmd, list)
            and len(cmd) >= 2
            and cmd[0] == "git"
            and cmd[1] == "log"
        ):
            return subprocess.CompletedProcess(cmd, 128, "", "transient git error")
        return real_run(*args, **kwargs)

    with patch.object(subprocess, "run", side_effect=fail_git_log):
        assert _pr.review_staleness_index(ro_repo, [p_ro]) == {}

    ctx_ro = _meta.legacy_context(ro_repo)
    assert _meta.read_review_staleness_cache([rel_ro], project_context=ctx_ro) == {}
    # Next healthy call evaluates and detects staleness properly.
    assert rel_ro in _pr.review_staleness_index(ro_repo, [p_ro])

    # 4. Corrupt JSON in review_staleness_cache is treated as a miss and healed.
    conn = sqlite3.connect(str(db_path))
    try:
        with conn:
            conn.execute(
                "UPDATE review_staleness_cache SET reasons_json = '{not-json' WHERE rel_posix = ?",
                (rel_ro,),
            )
    finally:
        conn.close()
    _pr._STALENESS_CACHE.clear()
    res_healed = _pr.review_staleness_index(ro_repo, [p_ro])
    assert rel_ro in res_healed
    assert res_healed[rel_ro].reasons == ("answered-blocking-question",)


@pytest.mark.core
def test_unlogged_non_conforming_plan_fallback_and_secondary_cache_hit(
    tmp_path: Path,
) -> None:
    """Non-conforming filenames without id6 in the name still resolve via read_text/mirror extraction."""
    repo = _init_git_v2_repo(tmp_path, init_db=True)
    _pr.clear_review_staleness_cache(repo_root=repo)
    # Create an unlogged plan with non-conforming filename (no id6 in name).
    plan_path = (
        repo / ".aw" / "records" / "plans" / "pending" / "legacy-nonconforming.md"
    )
    legacy_text_open = str(
        RecordBuilder().plan(
            id6="leg001",
            title="Legacy Plan",
            when="2026-10-15",
            status="reviewed",
            work_kind="chore",
            priority="medium",
            set="leg",
            order=1,
            scope_paths="README.md",
            item_dependencies="none",
            author="test",
            highest_e_allocated="01",
            readiness="go-pending-approval",
            history=["- 2026-10-15 /plan-review (reviewer): APPROVE"],
            body=_BASE_PLAN_BODY.format(
                id6="leg001", e01_extra="", open_questions=_OQ_OPEN
            ),
            open_questions=_OQ_OPEN,
            text_only=True,
        )
    )
    plan_path.write_text(legacy_text_open, encoding="utf-8")
    _git(repo, "add", ".aw/records")
    _git(repo, "commit", "-m", "plan-review: legacy leg001")

    plan_path.write_text(
        legacy_text_open.replace(_OQ_OPEN, _OQ_RESOLVED), encoding="utf-8"
    )
    _bump_mtime(plan_path)

    rel = plan_path.relative_to(repo).as_posix()
    res1 = _pr.review_staleness_index(repo, [plan_path])
    assert rel in res1
    assert res1[rel].reasons == ("answered-blocking-question",)

    # Persistent cache hit across fresh process.
    _pr._STALENESS_CACHE.clear()
    res2 = _pr.review_staleness_index(repo, [plan_path])
    assert res2 == res1


# --------------------------------------------------------------------------------------
# Task Group 2 (E-03, E-04): DB-backed scoped_pipeline_state & cited_by_executed_ids
# --------------------------------------------------------------------------------------


def _populate_research_fixture(repo: Path) -> Path:
    rroot = repo / ".aw" / "records" / "research"
    # Set 1: unrun (statusless prompt, outcome=none-yet, no landed answers)
    _write_v2_research(
        repo,
        set_id="setunr",
        order=0,
        id6="unr001",
        slug="prompt",
        kind="research-prompt",
        status=None,
        outcome="none-yet",
        body="Prompt body.",
    )
    # Set 2: partial (statusless prompt + landed answer report with body)
    _write_v2_research(
        repo,
        set_id="setprt",
        order=0,
        id6="prt001",
        slug="prompt",
        kind="research-prompt",
        status=None,
        outcome="none-yet",
        body="",
    )
    _write_v2_research(
        repo,
        set_id="setprt",
        order=1,
        id6="prt002",
        slug="answer",
        kind="research-report",
        status="todo",
        model="gpt56",
        outcome="none-yet",
        body="Substantive findings body.",
    )
    # Set 3: synthesized (statusless prompt + landed findings report)
    _write_v2_research(
        repo,
        set_id="setsyn",
        order=0,
        id6="syn001",
        slug="prompt",
        kind="research-prompt",
        status=None,
        outcome="none-yet",
        body="Prompt.",
    )
    _write_v2_research(
        repo,
        set_id="setsyn",
        order=1,
        id6="syn002",
        slug="findings",
        kind="findings",
        status="reference",
        tier="reference",
        model="reconciliation",
        outcome="none-yet",
        body="Reconciled synthesis body.",
    )
    # Set 4: cold-shelf prompt (reference/archive outrank pipeline position -> no position)
    _write_v2_research(
        repo,
        set_id="setref",
        order=0,
        id6="ref001",
        slug="prompt",
        kind="research-prompt",
        status="reference",
        outcome="none-yet",
        tier="reference",
        body="Shelved reference prompt.",
    )
    _write_v2_research(
        repo,
        set_id="setarc",
        order=0,
        id6="arc001",
        slug="prompt",
        kind="research-prompt",
        status="archive",
        outcome="none-yet",
        tier="archive",
        body="Shelved archive prompt.",
    )
    # Set 5: standalone todo research doc citing another research doc (research->research must NOT count as executed citation)
    _write_v2_research(
        repo,
        set_id="setcit",
        order=0,
        id6="cit001",
        slug="notes",
        kind="notes",
        status="todo",
        outcome="none-yet",
        body="Mentions RSCH-unr001 inside research tree.",
    )

    # Non-conforming / ignored / companion files that must be skipped identically to _scan_docs.
    (rroot / "README.md").write_text("# Research README\n", encoding="utf-8")
    (rroot / "stray-notes.md").write_text("Unstructured notes.\n", encoding="utf-8")
    comp_dir = rroot / "20260801-setprt-01-prt002-answer.gpt56.research-report.data"
    comp_dir.mkdir(parents=True, exist_ok=True)
    (comp_dir / "raw.md").write_text("# companion data\n", encoding="utf-8")

    # Executed/implemented/done citers vs non-executed citers
    _write_v2_plan(
        repo,
        id6="explan",
        order=10,
        slug="exec-citer",
        status="executed",
        disposition="executed",
        e01_extra="  Cites RSCH-prt002 in executed plan.\n",
    )
    _write_v2_plan(
        repo,
        id6="pdplan",
        order=11,
        slug="pend-citer",
        status="reviewed",
        disposition="pending",
        e01_extra="  Cites RSCH-unr001 in pending plan.\n",
    )
    RecordBuilder(repo).spec(
        id6="imspec",
        title="Implemented Spec",
        when="2026-08-01",
        set="perf",
        order=1,
        slug="impl-spec",
        status="implemented",
        disposition="implemented",
        body="## Scope\n\nCites RSCH-ref001.\n",
    )
    RecordBuilder(repo).spec(
        id6="drspec",
        title="Draft Spec",
        when="2026-08-01",
        set="perf",
        order=2,
        slug="draft-spec",
        status="draft",
        disposition="draft",
        body="## Scope\n\nCites RSCH-arc001.\n",
    )
    RecordBuilder(repo).backlog(
        id6="dnbklg",
        title="Done Backlog",
        when="2026-08-01",
        status="done",
        disposition="done",
        body="Cites RSCH-cit001.\n",
    )
    RecordBuilder(repo).backlog(
        id6="opbklg",
        title="Open Backlog",
        when="2026-08-01",
        status="open",
        disposition="open",
        body="Cites RSCH-syn001.\n",
    )
    return rroot


def test_scoped_pipeline_state_and_cited_by_executed_zero_walks_zero_reads_and_parity(
    tmp_path: Path,
) -> None:
    """On a warm v2 repo, scoped_pipeline_state and cited_by_executed_ids run with 0 rglob, 0 iter_scan_files, and 0 Markdown reads, with exact parity."""
    repo = _init_git_v2_repo(tmp_path, init_db=False)
    rroot = _populate_research_fixture(repo)
    # Remove any .aw/state/ created during fixture authoring so we test a truly uninitialized repo.
    shutil.rmtree(repo / ".aw" / "state", ignore_errors=True)

    # First verify uninitialized repo creates ZERO .aw/state/ directory or files.
    assert not (repo / ".aw" / "state").exists()
    by_id_uninit, pos_uninit, run_uninit = _ri.scoped_pipeline_state(
        repo, rroot, set_ids=["setprt", "setsyn"]
    )
    cited_uninit = _ri.cited_by_executed_ids(repo, rroot)
    assert not (repo / ".aw" / "state").exists()
    assert pos_uninit == {"setprt": "partial", "setsyn": "synthesized"}
    assert run_uninit == {"setprt", "setsyn"}
    assert cited_uninit == {"prt002", "ref001", "cit001"}

    # Build warm .aw/state/index.db.
    _build_index_db(repo)

    # Compare full-corpus parity against _scan_docs + derive_pipeline_positions + run_prompt_set_ids.
    scan_entries, _ = _ri._scan_docs(rroot, repo_root=repo)
    scan_by_id = {e.id6: e for e in scan_entries}
    scan_pos = _ri.derive_pipeline_positions(scan_entries)
    scan_run = _ri.run_prompt_set_ids(scan_entries)

    real_rglob = Path.rglob
    real_iter_scan = _core.iter_scan_files
    real_read_text = Path.read_text
    rglob_calls: List[Any] = []
    iter_scan_calls: List[Any] = []
    md_reads: List[Path] = []

    def spy_rglob(self: Path, pattern: str) -> Any:
        rglob_calls.append((self, pattern))
        return real_rglob(self, pattern)

    def spy_iter_scan(*args: Any, **kwargs: Any) -> Any:
        iter_scan_calls.append((args, kwargs))
        return real_iter_scan(*args, **kwargs)

    def spy_read_text(self: Path, *args: Any, **kwargs: Any) -> str:
        if self.suffix == ".md":
            md_reads.append(self)
        return real_read_text(self, *args, **kwargs)

    with (
        patch.object(Path, "rglob", autospec=True, side_effect=spy_rglob),
        patch.object(_core, "iter_scan_files", side_effect=spy_iter_scan),
        patch.object(Path, "read_text", autospec=True, side_effect=spy_read_text),
    ):
        db_by_id, db_pos, db_run = _ri.scoped_pipeline_state(repo, rroot)
        scoped_by_id, scoped_pos, scoped_run = _ri.scoped_pipeline_state(
            repo, rroot, set_ids=["setunr", "setref", "setarc"]
        )
        empty_res = _ri.scoped_pipeline_state(repo, rroot, set_ids=[])
        missing_res = _ri.scoped_pipeline_state(repo, tmp_path / "does_not_exist")
        cited_all = _ri.cited_by_executed_ids(repo, rroot)
        cited_sub = _ri.cited_by_executed_ids(
            repo, rroot, candidate_ids={"prt002", "unr001", "arc001"}
        )

    assert rglob_calls == [], f"expected 0 rglob walks, got {rglob_calls}"
    assert (
        iter_scan_calls == []
    ), f"expected 0 iter_scan_files walks, got {iter_scan_calls}"
    assert md_reads == [], f"expected 0 Markdown opens on warm cache, got {md_reads}"

    assert db_by_id == scan_by_id
    assert db_pos == scan_pos
    assert db_run == scan_run
    # Statusless prompt must map to "" (never "None").
    assert db_by_id["unr001"].status == ""
    assert db_by_id["prt001"].status == ""
    assert db_by_id["syn001"].status == ""
    assert db_pos == {"setunr": "unrun", "setprt": "partial", "setsyn": "synthesized"}
    assert "setref" not in db_pos
    assert "setarc" not in db_pos
    assert db_run == {"setprt", "setsyn"}

    assert set(scoped_by_id) == {"unr001", "ref001", "arc001"}
    assert scoped_pos == {"setunr": "unrun"}
    assert scoped_run == set()
    assert empty_res == ({}, {}, set())
    assert missing_res == ({}, {}, set())

    assert cited_all == {"prt002", "ref001", "cit001"}
    assert cited_sub == {"prt002"}
    assert (
        "unr001" not in cited_all
    )  # pending plan + research-to-research must NOT count
    assert "arc001" not in cited_all  # draft spec must NOT count
    assert "syn001" not in cited_all  # open backlog must NOT count


def test_scoped_pipeline_state_body_metrics_single_doc_miss_fallback(
    tmp_path: Path,
) -> None:
    """When body_metrics misses an individual doc, scoped_pipeline_state reads ONLY that doc."""
    repo = _init_git_v2_repo(tmp_path, init_db=False)
    rroot = _populate_research_fixture(repo)
    db_path = _build_index_db(repo)

    # Delete body_metrics row for prt002 only.
    conn = sqlite3.connect(str(db_path))
    try:
        with conn:
            conn.execute("DELETE FROM body_metrics WHERE id6 = ?", ("prt002",))
    finally:
        conn.close()

    real_read_text = Path.read_text
    md_reads: List[str] = []

    def spy_read_text(self: Path, *args: Any, **kwargs: Any) -> str:
        if self.suffix == ".md":
            md_reads.append(self.name)
        return real_read_text(self, *args, **kwargs)

    with patch.object(Path, "read_text", autospec=True, side_effect=spy_read_text):
        by_id, pos, run = _ri.scoped_pipeline_state(repo, rroot, set_ids=["setprt"])

    assert pos == {"setprt": "partial"}
    assert run == {"setprt"}
    assert by_id["prt002"].has_body is True
    assert len(md_reads) == 1 and "prt002" in md_reads[0]


@pytest.mark.core
def test_legacy_pre_cutover_fallback_without_meta_dir(tmp_path: Path) -> None:
    """When .aw/records/meta/ is absent, scoped_pipeline_state delegates to _scan_docs and cited_by_executed_ids uses iter_scan_files."""
    repo = (tmp_path / "legacy_repo").resolve()
    cfg = repo / ".aw" / "config" / "project.json"
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text('{"metadata_schema": 2}\n', encoding="utf-8")
    rroot = repo / ".agents" / "docs" / "research"
    rroot.mkdir(parents=True)
    exec_plans = repo / ".agents" / "plans" / "executed"
    exec_plans.mkdir(parents=True)

    (rroot / "20260801-legset-00-lgp001-prompt.research-prompt.md").write_text(
        "---\n"
        "id: lgp001\n"
        "created: 20260801\n"
        "set: legset\n"
        "order: '00'\n"
        "topic: [perf]\n"
        "model: ''\n"
        "kind: research-prompt\n"
        "status: ''\n"
        "outcome: none-yet\n"
        "summary: Legacy prompt\n"
        "consumed-by: []\n"
        "---\n",
        encoding="utf-8",
    )
    (rroot / "20260801-legset-01-lga001-answer.gpt56.research-report.md").write_text(
        "---\n"
        "id: lga001\n"
        "created: 20260801\n"
        "set: legset\n"
        "order: '01'\n"
        "topic: [perf]\n"
        "model: gpt56\n"
        "kind: research-report\n"
        "status: todo\n"
        "outcome: none-yet\n"
        "summary: Legacy answer\n"
        "consumed-by: []\n"
        "---\n\nLegacy answer body.\n",
        encoding="utf-8",
    )
    (exec_plans / "20260801-legset-01-lex001-exec.ipd.md").write_text(
        "# Executed legacy plan\n- Id: lex001\n- Status: executed\n\nCites RSCH-lga001.\n",
        encoding="utf-8",
    )

    by_id, pos, run = _ri.scoped_pipeline_state(repo, rroot, set_ids=["legset"])
    assert set(by_id) == {"lgp001", "lga001"}
    assert by_id["lgp001"].status == ""
    assert by_id["lga001"].has_body is True
    assert pos == {"legset": "partial"}
    assert run == {"legset"}

    cited = _ri.cited_by_executed_ids(repo, rroot, candidate_ids={"lga001", "lgp001"})
    assert cited == {"lga001"}


def _snapshot_index_db_to_private_state(repo_root: Path, private_state: Path) -> Path:
    """Create a worker-private SQLite snapshot of ``repo_root``'s ``index.db``."""
    base_ctx = _meta.legacy_context(repo_root)
    records_root = Path(base_ctx.logical_roots["records"])
    private_ctx = type(
        "LegacyContext",
        (),
        {
            "logical_roots": {
                "records": base_ctx.logical_roots["records"],
                "state": str(private_state),
            },
            "repo_root": base_ctx.repo_root,
            "_resolved_records_dir": getattr(base_ctx, "_resolved_records_dir", None),
        },
    )()
    private_state.mkdir(parents=True, exist_ok=True)
    src_db = Path(base_ctx.logical_roots["state"]) / "index.db"
    dst_db = private_state / "index.db"

    copied = False
    try:
        with _meta._cache_refresh_lock(src_db):
            src_conn: Optional[sqlite3.Connection] = None
            dst_conn: Optional[sqlite3.Connection] = None
            try:
                src_conn = sqlite3.connect(
                    f"{src_db.resolve().as_uri()}?mode=ro",
                    uri=True,
                    timeout=30.0,
                )
                src_conn.execute("PRAGMA busy_timeout=30000;")
                dst_conn = sqlite3.connect(str(dst_db), timeout=30.0)
                src_conn.backup(dst_conn)
                copied = True
            finally:
                if dst_conn is not None:
                    with contextlib.suppress(sqlite3.Error):
                        dst_conn.close()
                if src_conn is not None:
                    with contextlib.suppress(sqlite3.Error):
                        src_conn.close()
    except (sqlite3.Error, OSError):
        copied = False

    if not copied:
        for candidate in (
            dst_db,
            dst_db.with_name(dst_db.name + "-wal"),
            dst_db.with_name(dst_db.name + "-shm"),
        ):
            with contextlib.suppress(OSError):
                candidate.unlink()
        conn = _meta.open_cache(records_root, private_state, in_memory=False)
        try:
            _meta.check_freshness(
                conn,
                records_root,
                project_context=private_ctx,
                repo_root=repo_root,
            )
        finally:
            conn.close()

    return dst_db


@contextlib.contextmanager
def _isolated_state_context(repo_root: Path, private_state: Path) -> Iterator[Any]:
    """Redirect ``artifact_meta.legacy_context(repo_root)`` to ``private_state`` and isolate staleness globals."""
    target_root = repo_root.resolve()
    real_legacy_context = _meta.legacy_context
    base_ctx = real_legacy_context(repo_root)
    private_ctx = type(
        "LegacyContext",
        (),
        {
            "logical_roots": {
                "records": base_ctx.logical_roots["records"],
                "state": str(private_state),
            },
            "repo_root": base_ctx.repo_root,
            "_resolved_records_dir": getattr(base_ctx, "_resolved_records_dir", None),
        },
    )()

    def _patched_legacy_context(path: Union[str, Path]) -> Any:
        if Path(path).resolve() == target_root:
            return private_ctx
        return real_legacy_context(path)

    saved_cache = dict(_pr._STALENESS_CACHE)
    saved_seen = set(_pr._SEEN_STALENESS_REPOS)
    saved_cleared = dict(_pr._CLEARED_REPOS_AT_GEN)
    saved_gen = _pr._STALENESS_CLEAR_GEN
    _pr._STALENESS_CACHE.clear()
    _pr._SEEN_STALENESS_REPOS.clear()
    _pr._CLEARED_REPOS_AT_GEN.clear()
    _pr._STALENESS_CLEAR_GEN = 0
    try:
        with patch.object(_meta, "legacy_context", side_effect=_patched_legacy_context):
            yield private_ctx
    finally:
        _pr._STALENESS_CACHE.clear()
        _pr._STALENESS_CACHE.update(saved_cache)
        _pr._SEEN_STALENESS_REPOS.clear()
        _pr._SEEN_STALENESS_REPOS.update(saved_seen)
        _pr._CLEARED_REPOS_AT_GEN.clear()
        _pr._CLEARED_REPOS_AT_GEN.update(saved_cleared)
        _pr._STALENESS_CLEAR_GEN = saved_gen


def test_private_index_snapshot_isolates_warm_staleness_from_source_clear_and_rebuild(
    tmp_path: Path,
) -> None:
    """Warm staleness reads against a worker-private snapshot stay at 0 git/read calls even when the source index.db is cleared and rebuilt."""
    repo = _init_git_v2_repo(tmp_path, name="src_repo", init_db=True)
    plan = _write_v2_plan(repo, id6="iso001", status="reviewed")
    _git(repo, "add", ".aw/records")
    _git(repo, "commit", "-m", "plan-review: iso001")
    source_db = _build_index_db(repo)
    rel = plan.relative_to(repo).as_posix()

    source_ctx = _meta.legacy_context(repo)
    private_state = tmp_path / "private_state"
    _snapshot_index_db_to_private_state(repo, private_state)

    with _isolated_state_context(repo, private_state), _meta.scan_once():
        # Open the private DB connection inside scan_once() to mirror the live-corpus test.
        _meta.query(type="ipd", project_context=_meta.legacy_context(repo))
        expected_res = _pr.review_staleness_index(repo, [plan])
        _pr._STALENESS_CACHE.clear()

        # Clear and rebuild the source repository's index.db directly.
        _meta.clear_review_staleness_cache_rows(project_context=source_ctx)
        for candidate in (
            source_db,
            source_db.with_name(source_db.name + "-wal"),
            source_db.with_name(source_db.name + "-shm"),
        ):
            with contextlib.suppress(OSError):
                candidate.unlink()
        _build_index_db(repo, ctx=source_ctx)
        assert source_db.is_file()
        assert (
            _meta.read_review_staleness_cache([rel], project_context=source_ctx) == {}
        )

        real_run = subprocess.run
        real_popen = subprocess.Popen
        real_read_text = Path.read_text
        subproc_calls: List[Any] = []
        md_reads: List[Path] = []

        def spy_run(*args: Any, **kwargs: Any) -> Any:
            subproc_calls.append(args[0] if args else kwargs.get("args"))
            return real_run(*args, **kwargs)

        def spy_popen(*args: Any, **kwargs: Any) -> Any:
            subproc_calls.append(args[0] if args else kwargs.get("args"))
            return real_popen(*args, **kwargs)

        def spy_read_text(self: Path, *args: Any, **kwargs: Any) -> str:
            if self.suffix == ".md":
                md_reads.append(self)
            return real_read_text(self, *args, **kwargs)

        with (
            patch.object(subprocess, "run", side_effect=spy_run),
            patch.object(subprocess, "Popen", side_effect=spy_popen),
            patch.object(Path, "read_text", autospec=True, side_effect=spy_read_text),
        ):
            warm_res = _pr.review_staleness_index(repo, [plan])

    assert warm_res == expected_res
    assert (
        subproc_calls == []
    ), f"expected 0 subprocess calls on isolated snapshot hit, got {subproc_calls}"
    assert (
        md_reads == []
    ), f"expected 0 Markdown reads on isolated snapshot hit, got {md_reads}"


def test_scoped_clear_review_staleness_cache_does_not_clear_other_repo_sqlite_rows(
    tmp_path: Path,
) -> None:
    """Clearing staleness cache scoped to repo_b leaves repo_a's SQLite review_staleness_cache warm."""
    repo_a = _init_git_v2_repo(tmp_path, name="repo_a", init_db=True)
    plan_a = _write_v2_plan(repo_a, id6="sca001", status="reviewed")
    _git(repo_a, "add", ".aw/records")
    _git(repo_a, "commit", "-m", "plan-review: sca001")
    _build_index_db(repo_a)

    repo_b = _init_git_v2_repo(tmp_path, name="repo_b", init_db=True)
    plan_b = _write_v2_plan(repo_b, id6="scb001", status="reviewed")
    _git(repo_b, "add", ".aw/records")
    _git(repo_b, "commit", "-m", "plan-review: scb001")
    _build_index_db(repo_b)

    expected_a = _pr.review_staleness_index(repo_a, [plan_a])
    assert _pr.review_staleness_index(repo_b, [plan_b]) == {}
    _pr._STALENESS_CACHE.clear()
    _pr.clear_review_staleness_cache(repo_root=repo_b)
    rel_b = plan_b.relative_to(repo_b).as_posix()
    assert (
        _meta.read_review_staleness_cache(
            [rel_b], project_context=_meta.legacy_context(repo_b)
        )
        == {}
    )

    real_run = subprocess.run
    real_popen = subprocess.Popen
    real_read_text = Path.read_text
    subproc_calls: List[Any] = []
    md_reads: List[Path] = []

    def spy_run(*args: Any, **kwargs: Any) -> Any:
        subproc_calls.append(args[0] if args else kwargs.get("args"))
        return real_run(*args, **kwargs)

    def spy_popen(*args: Any, **kwargs: Any) -> Any:
        subproc_calls.append(args[0] if args else kwargs.get("args"))
        return real_popen(*args, **kwargs)

    def spy_read_text(self: Path, *args: Any, **kwargs: Any) -> str:
        if self.suffix == ".md":
            md_reads.append(self)
        return real_read_text(self, *args, **kwargs)

    with (
        patch.object(subprocess, "run", side_effect=spy_run),
        patch.object(subprocess, "Popen", side_effect=spy_popen),
        patch.object(Path, "read_text", autospec=True, side_effect=spy_read_text),
    ):
        warm_a = _pr.review_staleness_index(repo_a, [plan_a])

    assert warm_a == expected_a
    assert (
        subproc_calls == []
    ), f"expected 0 subprocess calls for repo_a after clearing repo_b, got {subproc_calls}"
    assert (
        md_reads == []
    ), f"expected 0 Markdown reads for repo_a after clearing repo_b, got {md_reads}"


# --------------------------------------------------------------------------------------
# Live-repository deterministic behavioral check
# --------------------------------------------------------------------------------------


@pytest.mark.livecorpus
def test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads(
    tmp_path: Path,
) -> None:
    """On the live repository when .aw/state/index.db exists, verify 0 git/walk/read calls on warm queries."""
    repo_root = Path(__file__).resolve().parents[1]
    db_path = repo_root / ".aw" / "state" / "index.db"
    if not db_path.is_file():
        pytest.skip(".aw/state/index.db not built in this worktree")

    private_state = tmp_path / "state"
    _snapshot_index_db_to_private_state(repo_root, private_state)

    with _isolated_state_context(repo_root, private_state):
        ctx = _meta.legacy_context(repo_root)
        with _meta.scan_once():
            plan_rows = _meta.query(
                type="ipd",
                statuses=("reviewed", "approved", "auto-approved"),
                project_context=ctx,
            ).rows
            res_rows = _meta.query(type="research", project_context=ctx).rows

            records_root = Path(ctx.logical_roots["records"])
            scan_repo = _meta._scan_repo_root(ctx, records_root)
            sample_plans: List[Path] = []
            for st in plan_rows:
                if not st.path:
                    continue
                p = _meta.source_path(st.path, records_root, scan_repo)
                if p.is_file():
                    sample_plans.append(p)
                if len(sample_plans) >= 3:
                    break

            research_root = records_root / "research"
            sample_set = next((st.set_id for st in res_rows if st.set_id), None)

            if sample_plans:
                # Prime review_staleness_cache once, then clear only in-memory _STALENESS_CACHE.
                expected_stale = _pr.review_staleness_index(repo_root, sample_plans)
                _pr._STALENESS_CACHE.clear()

                real_run = subprocess.run
                real_popen = subprocess.Popen
                real_read_text = Path.read_text
                subproc_calls: List[Any] = []
                md_reads: List[Path] = []

                def spy_run(*args: Any, **kwargs: Any) -> Any:
                    subproc_calls.append(args[0] if args else kwargs.get("args"))
                    return real_run(*args, **kwargs)

                def spy_popen(*args: Any, **kwargs: Any) -> Any:
                    subproc_calls.append(args[0] if args else kwargs.get("args"))
                    return real_popen(*args, **kwargs)

                def spy_read_text(self: Path, *args: Any, **kwargs: Any) -> str:
                    if self.suffix == ".md":
                        md_reads.append(self)
                    return real_read_text(self, *args, **kwargs)

                with (
                    patch.object(subprocess, "run", side_effect=spy_run),
                    patch.object(subprocess, "Popen", side_effect=spy_popen),
                    patch.object(
                        Path, "read_text", autospec=True, side_effect=spy_read_text
                    ),
                ):
                    warm_stale = _pr.review_staleness_index(repo_root, sample_plans)

                assert warm_stale == expected_stale
                assert subproc_calls == []
                assert md_reads == []

            if sample_set and research_root.is_dir():
                real_rglob = Path.rglob
                real_iter_scan = _core.iter_scan_files
                real_read_text = Path.read_text
                rglob_calls: List[Any] = []
                iter_scan_calls: List[Any] = []
                md_reads = []

                def spy_rglob(self: Path, pattern: str) -> Any:
                    rglob_calls.append((self, pattern))
                    return real_rglob(self, pattern)

                def spy_iter_scan(*args: Any, **kwargs: Any) -> Any:
                    iter_scan_calls.append((args, kwargs))
                    return real_iter_scan(*args, **kwargs)

                def spy_read_text2(self: Path, *args: Any, **kwargs: Any) -> str:
                    if self.suffix == ".md":
                        md_reads.append(self)
                    return real_read_text(self, *args, **kwargs)

                with (
                    patch.object(Path, "rglob", autospec=True, side_effect=spy_rglob),
                    patch.object(_core, "iter_scan_files", side_effect=spy_iter_scan),
                    patch.object(
                        Path, "read_text", autospec=True, side_effect=spy_read_text2
                    ),
                ):
                    by_id, _positions, _run_sets = _ri.scoped_pipeline_state(
                        repo_root, research_root, set_ids=[sample_set]
                    )
                    cited = _ri.cited_by_executed_ids(repo_root, research_root)

                assert len(by_id) > 0
                assert isinstance(cited, set)
                assert rglob_calls == []
                assert iter_scan_calls == []
                assert md_reads == []
