"""Behavioral unit, containment, driver-integration, and CLI tests for proposal-stopped lane teardown.

Covers IPD 22beh-pev51 (backlog 55juh-fex54) across:
- agent_workflows.runner_shared (ProposalFilingResult.promoted_lane_paths,
  perform_coordinator_proposal_file, lane_commits_covered_by_promoted_paths,
  execute_item_core),
- agent_workflows.lane_containment (LaneInventory.promoted_verified, inventory_lane,
  teardown_lane_if_classified),
- agent_workflows.runners.oc and agent_workflows.runners.agy with isolate_worktree=True, and
- agent_workflows.cli.main (`aw attention --check`, `aw attention --format json`,
  `aw lanes list --json`).
"""

from __future__ import annotations

import contextlib
import json
import os
import subprocess
import types
from pathlib import Path
from typing import Any, Callable
from unittest import mock

import pytest

from agent_workflows import (
    git_commit_helper,
    ipd_lifecycle,
    lane_containment,
    runner_shared,
    worktree_lease,
)
from agent_workflows.cli import main as cli_main
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests import support
from tests.record_builder import RecordBuilder
from tests.support import coordinator_role


def _git(cwd: Path, *args: str) -> tuple[int, str, str]:
    proc = subprocess.run(
        ["git", *args],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def _git_ok(cwd: Path, *args: str) -> str:
    rc, out, err = _git(cwd, *args)
    assert rc == 0, f"git {' '.join(args)} failed (rc={rc}): {err or out}"
    return out


def _branch_exists(repo: Path, branch: str) -> bool:
    rc, _out, _err = _git(
        repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"
    )
    return rc == 0


def _create_repo(root: Path, name: str = "repo") -> Path:
    repo = root / name
    repo.mkdir(parents=True, exist_ok=True)
    _git_ok(repo, "init", "-b", "main", "-q")
    _git_ok(repo, "config", "user.name", "Test User")
    _git_ok(repo, "config", "user.email", "test@example.invalid")
    _git_ok(repo, "config", "commit.gpgsign", "false")

    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n.aw/records/history.jsonl\n__pycache__/\n",
        encoding="utf-8",
    )
    (repo / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "backlog" / "open").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "releases").mkdir(parents=True, exist_ok=True)
    RecordBuilder(repo).release(
        version="1.0.0",
        id6="rel001",
        status="planned",
        set="rel001",
        order=1,
        when="2026-12-01",
        slug="v1",
    )
    (repo / ".aw" / "records" / "plans" / "pending" / ".gitkeep").write_text(
        "", encoding="utf-8"
    )
    (repo / ".aw" / "records" / "backlog" / "open" / ".gitkeep").write_text(
        "", encoding="utf-8"
    )

    _git_ok(repo, "add", ".")
    _git_ok(repo, "commit", "-qm", "Initial test repo commit")
    return repo


def _create_plan(
    repo: Path,
    id6: str,
    *,
    setid: str = "proptest",
    order: int = 1,
    status: str = "approved",
    priority: str = "medium",
    work_kind: str = "bug",
) -> Path:
    plan_path = Path(
        RecordBuilder(repo).plan(
            id6=id6,
            title=f"Test Plan {id6}",
            plan_role="child",
            status=status,
            set=setid,
            order=order,
            when="2026-12-09",
            slug="plan",
            priority=priority,
            work_kind=work_kind,
            scope_paths="README.md",
            item_dependencies="none",
            body=(
                "## Detailed Implementation Checklist (TODO)\n"
                "- [ ] E-01 Perform scoped change\n"
                "- [ ] V-01 Verify scoped change\n"
            ),
        )
    )
    to_add = [str(plan_path), str(repo / ".aw" / "records" / "meta" / f"{id6}.jsonl")]
    proj_json = repo / ".aw" / "config" / "project.json"
    if proj_json.is_file():
        to_add.append(str(proj_json))
    _git_ok(repo, "add", *to_add)
    _git_ok(repo, "commit", "-qm", f"Add plan {id6}")
    return plan_path


def _write_log_backed_backlog(
    root: Path,
    id6: str,
    *,
    rel: str | None = None,
    summary: str = "Discovered defect during lane work",
    work_kind: str = "bug",
    priority: str = "high",
    blocks_release: str | None = "next",
) -> tuple[str, str]:
    backlog_rel = (
        rel or f".aw/records/backlog/open/20261209-{id6}-01-{id6}-defect.backlog.md"
    )
    meta_rel = f".aw/records/meta/{id6}.jsonl"
    dest = root / backlog_rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    fields: dict[str, Any] = {
        "status": "open",
        "set": id6,
        "work_kind": work_kind,
        "priority": priority,
        "summary": summary,
    }
    if blocks_release is not None:
        fields["blocks_release"] = blocks_release
    RecordBuilder(root).materialize(
        "backlog",
        id6=id6,
        fields=fields,
        body="## Problem\n\nObserved defect during isolated execution.\n",
        destination=dest,
    )
    return backlog_rel, meta_rel


def _write_legacy_backlog_text(
    id6: str,
    *,
    summary: str = "Legacy text-only defect",
    work_kind: str = "bug",
    priority: str = "high",
    blocks_release: str = "next",
) -> str:
    return (
        f"# Backlog: {summary}\n\n"
        f"- Id: {id6}\n"
        "- Status: open\n"
        f"- Set: {id6}\n"
        f"- Summary: {summary}\n"
        f"- Priority: {priority}\n"
        f"- Work-Kind: {work_kind}\n"
        f"- Blocks-Release: {blocks_release}\n\n"
        "## Problem\n\nObserved legacy defect.\n\n"
        "## Workflow history\n\n"
        f"- 2026-12-09 created (aw backlog): {summary}\n"
    )


def _commit_on_branch(
    repo: Path,
    tmp_path: Path,
    branch: str,
    mutator: Callable[[Path], None],
    *,
    base_ref: str = "main",
    msg: str = "lane commit",
) -> tuple[str, str]:
    base_sha = _git_ok(repo, "rev-parse", base_ref)
    wt = tmp_path / f"wt-{branch.replace('/', '_')}-{base_sha[:6]}"
    _git_ok(repo, "worktree", "add", "-b", branch, str(wt), base_sha)
    try:
        mutator(wt)
        _git_ok(wt, "add", "-A")
        _git_ok(wt, "commit", "-qm", msg)
        head_sha = _git_ok(wt, "rev-parse", "HEAD")
    finally:
        _git_ok(repo, "worktree", "remove", "--force", str(wt))
    return base_sha, head_sha


def _write_complete_receipt(
    run_dir: Path,
    item: dict[str, Any],
    attempt: int,
    *,
    collected_sources: list[Path] | None = None,
) -> Path:
    receipt_path = lane_containment.collection_receipt_path(run_dir, item, attempt)
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    subs = [
        {
            "name": f"sub-{idx}",
            "source": str(src),
            "destination": str(run_dir / f"collected-{attempt}-{idx}"),
            "result": "collected",
        }
        for idx, src in enumerate(collected_sources or [], start=1)
    ]
    receipt_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "status": lane_containment.RECEIPT_COMPLETE,
                "attempt": attempt,
                "submissions": subs,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return receipt_path


def _read_events(run_dir: Path) -> list[dict[str, Any]]:
    path = run_dir / "events.jsonl"
    if not path.is_file():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _make_proposal_agent(tmp_path: Path, name: str) -> Path:
    return support.make_fake_executable(
        tmp_path / name,
        """#!/usr/bin/env python3
import json, os, re, subprocess, sys
from pathlib import Path

all_text = ""
for arg in sys.argv[1:]:
    if "Required JSON outcome:" in arg:
        all_text = arg
        break
    if Path(arg).is_file():
        try:
            txt = Path(arg).read_text(encoding="utf-8")
            if "Required JSON outcome:" in txt:
                all_text = txt
                break
        except Exception:
            pass

if not all_text:
    if "--version" in sys.argv[1:]:
        print("fake-agent 1.0.0", flush=True)
    elif "debug" in sys.argv[1:]:
        print("{}", flush=True)
    sys.exit(0)

print(json.dumps({"event": "init", "conversation_id": "ses-prop", "init": {"model": "test-model"}}), flush=True)
print(json.dumps({"type": "text", "sessionID": "ses-prop", "part": {"text": "executing proposal scenario"}}), flush=True)

mode = os.environ["FAKE_AGENT_MODE"]
cwd = Path.cwd()

def _write_and_commit_backlog() -> None:
    defect_rel = os.environ["FAKE_DEFECT_REL"]
    defect_text = os.environ["FAKE_DEFECT_TEXT"]
    defect_meta_rel = os.environ["FAKE_DEFECT_META_REL"]
    defect_meta_text = os.environ["FAKE_DEFECT_META_TEXT"]

    p_bl = cwd / defect_rel
    p_bl.parent.mkdir(parents=True, exist_ok=True)
    p_bl.write_text(defect_text, encoding="utf-8")

    p_meta = cwd / defect_meta_rel
    p_meta.parent.mkdir(parents=True, exist_ok=True)
    p_meta.write_text(defect_meta_text, encoding="utf-8")

    subprocess.run(["git", "add", defect_rel, defect_meta_rel], cwd=cwd, check=True)
    subprocess.run(["git", "commit", "-qm", "file defect backlog in lane"], cwd=cwd, check=True)

if mode == "promoted_only":
    _write_and_commit_backlog()
elif mode == "zero_commit":
    pass
elif mode == "non_promoted_commit":
    _write_and_commit_backlog()
    extra = cwd / "src" / "lane_wip.py"
    extra.parent.mkdir(parents=True, exist_ok=True)
    extra.write_text("WIP_VALUE = 42\\n", encoding="utf-8")
    subprocess.run(["git", "add", "src/lane_wip.py"], cwd=cwd, check=True)
    subprocess.run(["git", "commit", "-qm", "partial source edit"], cwd=cwd, check=True)
elif mode == "dirty_tracked":
    _write_and_commit_backlog()
    readme = cwd / "README.md"
    readme.write_text(readme.read_text(encoding="utf-8") + "dirty tracked edit\\n", encoding="utf-8")
elif mode == "unknown_untracked":
    _write_and_commit_backlog()
    (cwd / "untracked_notes.txt").write_text("untracked scratch notes\\n", encoding="utf-8")
elif mode == "skipped_backlog":
    bad_rel = os.environ["FAKE_BAD_BACKLOG_REL"]
    bad_text = os.environ["FAKE_BAD_BACKLOG_TEXT"]
    p_bad = cwd / bad_rel
    p_bad.parent.mkdir(parents=True, exist_ok=True)
    p_bad.write_text(bad_text, encoding="utf-8")
    subprocess.run(["git", "add", bad_rel], cwd=cwd, check=True)
    subprocess.run(["git", "commit", "-qm", "commit invalid backlog without meta log"], cwd=cwd, check=True)
else:
    raise RuntimeError(f"unknown FAKE_AGENT_MODE: {mode}")

payload = os.environ["FAKE_PAYLOAD_JSON"]
m = re.search(r"Required JSON outcome: (\\S+)", all_text)
if m:
    out_p = Path(m.group(1))
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(payload, encoding="utf-8")
sys.exit(0)
""",
    )


# ======================================================================================
# E-01 / V-01: ProposalFilingResult.promoted_lane_paths & perform_coordinator_proposal_file
# ======================================================================================


def test_proposal_file_populates_promoted_lane_paths_log_backed_and_legacy(
    tmp_path: Path,
) -> None:
    repo = _create_repo(tmp_path)
    plan = _create_plan(repo, "pr1001")
    run_dir = repo / ".aw" / "records" / "runs" / "run-pr1"
    run_dir.mkdir(parents=True, exist_ok=True)

    # 1. Log-backed backlog + companion meta/<id6>.jsonl -> both returned in promoted_lane_paths,
    #    while recovered_backlog_paths stays limited to .backlog.md.
    bl1_rel = ".aw/records/backlog/open/20261209-bk1001-01-bk1001-defect.backlog.md"
    meta1_rel = ".aw/records/meta/bk1001.jsonl"
    base1, _ = _commit_on_branch(
        repo,
        tmp_path,
        "aw/lane/pr1001",
        lambda wt: _write_log_backed_backlog(wt, "bk1001", rel=bl1_rel),
    )

    proposal = {
        "kind": "tool-defect",
        "blocked_by": "parser error",
        "why": "out of plan scope",
        "proposed_change": "fix parser defect",
        "paths": ["agent_workflows/runner_shared.py"],
        "size": "material",
    }
    item = {"id6": "pr1001", "configured_file": str(plan.relative_to(repo))}
    state = {"repo": str(repo), "run_id": "run-pr1"}

    with coordinator_role():
        res1 = runner_shared.perform_coordinator_proposal_file(
            run_dir=run_dir,
            state=state,
            item=item,
            proposal=proposal,
            lane_branch="aw/lane/pr1001",
            lane_base_commit=base1,
        )

    assert res1.filed is True
    assert res1.landing_status == ipd_lifecycle.RECONCILED_OK
    assert res1.commit
    assert res1.recovered_backlog_paths == (bl1_rel,)
    assert set(res1.promoted_lane_paths) == {bl1_rel, meta1_rel}

    # 2. Legacy text-only backlog (no companion log) -> promoted_lane_paths has only .backlog.md
    bl2_rel = ".aw/records/backlog/open/20261209-bk1002-01-bk1002-legacy.backlog.md"
    legacy_txt = _write_legacy_backlog_text("bk1002")

    def _add_legacy(wt: Path) -> None:
        dest = wt / bl2_rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(legacy_txt, encoding="utf-8")

    base2, _ = _commit_on_branch(repo, tmp_path, "aw/lane/pr1001_legacy", _add_legacy)
    with coordinator_role():
        res2 = runner_shared.perform_coordinator_proposal_file(
            run_dir=run_dir,
            state=state,
            item=item,
            proposal=proposal,
            lane_branch="aw/lane/pr1001_legacy",
            lane_base_commit=base2,
        )

    assert res2.filed is True
    assert res2.landing_status == ipd_lifecycle.RECONCILED_OK
    assert res2.recovered_backlog_paths == (bl2_rel,)
    assert res2.promoted_lane_paths == (bl2_rel,)


def test_proposal_file_clears_promoted_lane_paths_on_rollback_and_fallback(
    tmp_path: Path,
) -> None:
    repo = _create_repo(tmp_path)
    plan = _create_plan(repo, "pr1002")
    run_dir = repo / ".aw" / "records" / "runs" / "run-pr2"
    run_dir.mkdir(parents=True, exist_ok=True)

    bl_rel = ".aw/records/backlog/open/20261209-bk2001-01-bk2001-rollback.backlog.md"
    base_sha, _ = _commit_on_branch(
        repo,
        tmp_path,
        "aw/lane/pr1002",
        lambda wt: _write_log_backed_backlog(wt, "bk2001", rel=bl_rel),
    )

    proposal = {
        "kind": "tool-defect",
        "blocked_by": "hook failure",
        "why": "testing rollback clears promoted_lane_paths",
        "proposed_change": "fix hook handling",
        "paths": ["agent_workflows/runner_shared.py"],
        "size": "material",
    }
    item = {"id6": "pr1002", "configured_file": str(plan.relative_to(repo))}
    state = {"repo": str(repo), "run_id": "run-pr2"}

    # 1. Commit-hook rollback: first offer_commit (including recovered backlog) fails,
    #    second offer_commit (proposal only) succeeds -> promoted_lane_paths must be empty.
    real_offer = git_commit_helper.offer_commit
    call_count = 0

    def _reject_first_commit(*args: Any, **kwargs: Any) -> Any:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return types.SimpleNamespace(commit=None)
        return real_offer(*args, **kwargs)

    with (
        mock.patch.object(
            git_commit_helper, "offer_commit", side_effect=_reject_first_commit
        ),
        coordinator_role(),
    ):
        res_rb = runner_shared.perform_coordinator_proposal_file(
            run_dir=run_dir,
            state=state,
            item=item,
            proposal=proposal,
            lane_branch="aw/lane/pr1002",
            lane_base_commit=base_sha,
        )

    assert call_count == 2
    assert res_rb.filed is True
    assert res_rb.recovered_backlog_paths == ()
    assert res_rb.promoted_lane_paths == ()
    assert any(
        p == bl_rel and r == "commit-hook-rejected"
        for p, r in res_rb.skipped_backlog_reasons
    )

    # 2. Fallback (held integration lock) -> filed=False, promoted_lane_paths=()
    @contextlib.contextmanager
    def _locked(*_a: Any, **_k: Any) -> Any:
        yield runner_shared.IntegrationLockOutcome(
            acquired=False,
            handle=None,
            waited_seconds=1.0,
            holder="peer-driver",
            detail="lock held",
        )

    with (
        mock.patch.object(runner_shared, "integration_lock", side_effect=_locked),
        coordinator_role(),
    ):
        res_fb = runner_shared.perform_coordinator_proposal_file(
            run_dir=run_dir,
            state=state,
            item=item,
            proposal=proposal,
            lane_branch="aw/lane/pr1002",
            lane_base_commit=base_sha,
        )

    assert res_fb.filed is False
    assert res_fb.promoted_lane_paths == ()


# ======================================================================================
# E-01 / V-01: lane_commits_covered_by_promoted_paths
# ======================================================================================


def test_lane_commits_covered_by_promoted_paths_accepts_promoted_and_whitespace_norm(
    tmp_path: Path,
) -> None:
    repo = _create_repo(tmp_path)

    # 1. Log-backed backlog + companion meta log
    bl_rel = ".aw/records/backlog/open/20261209-cv1001-01-cv1001-logbacked.backlog.md"
    meta_rel = ".aw/records/meta/cv1001.jsonl"
    base1, _ = _commit_on_branch(
        repo,
        tmp_path,
        "aw/lane/cv1001",
        lambda wt: _write_log_backed_backlog(wt, "cv1001", rel=bl_rel),
    )
    bl_bytes = subprocess.run(
        ["git", "show", f"aw/lane/cv1001:{bl_rel}"],
        cwd=repo,
        stdout=subprocess.PIPE,
        check=True,
    ).stdout
    meta_bytes = subprocess.run(
        ["git", "show", f"aw/lane/cv1001:{meta_rel}"],
        cwd=repo,
        stdout=subprocess.PIPE,
        check=True,
    ).stdout
    (repo / bl_rel).parent.mkdir(parents=True, exist_ok=True)
    (repo / bl_rel).write_bytes(bl_bytes)
    (repo / meta_rel).parent.mkdir(parents=True, exist_ok=True)
    (repo / meta_rel).write_bytes(meta_bytes)
    _git_ok(repo, "add", bl_rel, meta_rel)
    _git_ok(repo, "commit", "-qm", "Promote cv1001 to main")
    promoted1 = _git_ok(repo, "rev-parse", "HEAD")

    assert (
        runner_shared.lane_commits_covered_by_promoted_paths(
            repo,
            "aw/lane/cv1001",
            base_commit=base1,
            promoted_paths=(bl_rel, meta_rel),
            promoted_commit=promoted1,
            target="main",
        )
        is True
    )

    # 2. Legacy text-only backlog with CRLF, trailing spaces/tabs, and EOF newline differences
    bl2_rel = ".aw/records/backlog/open/20261209-cv1002-01-cv1002-ws.backlog.md"
    raw_legacy = _write_legacy_backlog_text("cv1002")
    lane_ws_variant = (
        "\r\n".join(line + "  \t" for line in raw_legacy.splitlines()) + "\r\n\r\n"
    )

    def _add_ws_legacy(wt: Path) -> None:
        dest = wt / bl2_rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(lane_ws_variant.encode("utf-8"))

    base2, _ = _commit_on_branch(repo, tmp_path, "aw/lane/cv1002", _add_ws_legacy)
    (repo / bl2_rel).write_text(raw_legacy.rstrip("\n") + "\n", encoding="utf-8")
    _git_ok(repo, "add", bl2_rel)
    _git_ok(repo, "commit", "-qm", "Promote normalized cv1002 to main")
    promoted2 = _git_ok(repo, "rev-parse", "HEAD")

    assert (
        runner_shared.lane_commits_covered_by_promoted_paths(
            repo,
            "aw/lane/cv1002",
            base_commit=base2,
            promoted_paths=(bl2_rel,),
            promoted_commit=promoted2,
            target="main",
        )
        is True
    )


def test_lane_commits_covered_by_promoted_paths_rejects_extra_mod_del_diverged_and_bad_refs(
    tmp_path: Path,
) -> None:
    repo = _create_repo(tmp_path)

    # Seed one promoted file on main
    bl_rel = ".aw/records/backlog/open/20261209-rj1001-01-rj1001-base.backlog.md"
    bl_text = _write_legacy_backlog_text("rj1001")

    # Case 1: Extra non-promoted file committed alongside promoted backlog -> False
    def _add_extra(wt: Path) -> None:
        (wt / bl_rel).write_text(bl_text, encoding="utf-8")
        (wt / "src_extra.py").write_text("x = 1\n", encoding="utf-8")

    base_extra, _ = _commit_on_branch(repo, tmp_path, "aw/lane/rj_extra", _add_extra)
    (repo / bl_rel).write_text(bl_text, encoding="utf-8")
    _git_ok(repo, "add", bl_rel)
    _git_ok(repo, "commit", "-qm", "Promote rj1001")
    promoted_ok = _git_ok(repo, "rev-parse", "HEAD")

    assert (
        runner_shared.lane_commits_covered_by_promoted_paths(
            repo,
            "aw/lane/rj_extra",
            base_commit=base_extra,
            promoted_paths=(bl_rel,),
            promoted_commit=promoted_ok,
            target="main",
        )
        is False
    )

    # Case 2: Modified existing tracked file (status M), even if named in promoted_paths -> False
    base_mod, _ = _commit_on_branch(
        repo,
        tmp_path,
        "aw/lane/rj_mod",
        lambda wt: (wt / "README.md").write_text("# Changed\n", encoding="utf-8"),
    )
    (repo / "README.md").write_text("# Changed\n", encoding="utf-8")
    _git_ok(repo, "add", "README.md")
    _git_ok(repo, "commit", "-qm", "Same change on main")
    promoted_mod = _git_ok(repo, "rev-parse", "HEAD")

    assert (
        runner_shared.lane_commits_covered_by_promoted_paths(
            repo,
            "aw/lane/rj_mod",
            base_commit=base_mod,
            promoted_paths=("README.md",),
            promoted_commit=promoted_mod,
            target="main",
        )
        is False
    )

    # Case 3: Deleted existing tracked file (status D) -> False
    base_del, _ = _commit_on_branch(
        repo,
        tmp_path,
        "aw/lane/rj_del",
        lambda wt: (wt / "README.md").unlink(),
    )
    assert (
        runner_shared.lane_commits_covered_by_promoted_paths(
            repo,
            "aw/lane/rj_del",
            base_commit=base_del,
            promoted_paths=("README.md",),
            promoted_commit=promoted_mod,
            target="main",
        )
        is False
    )

    # Case 4: Semantic content divergence -> False
    bl_div_rel = ".aw/records/backlog/open/20261209-rj1002-01-rj1002-div.backlog.md"
    div_text_lane = _write_legacy_backlog_text("rj1002", summary="Lane wording A")
    div_text_main = _write_legacy_backlog_text("rj1002", summary="Main wording B")
    base_div, _ = _commit_on_branch(
        repo,
        tmp_path,
        "aw/lane/rj_div",
        lambda wt: (wt / bl_div_rel).write_text(div_text_lane, encoding="utf-8"),
    )
    (repo / bl_div_rel).write_text(div_text_main, encoding="utf-8")
    _git_ok(repo, "add", bl_div_rel)
    _git_ok(repo, "commit", "-qm", "Diverged content on main")
    promoted_div = _git_ok(repo, "rev-parse", "HEAD")

    assert (
        runner_shared.lane_commits_covered_by_promoted_paths(
            repo,
            "aw/lane/rj_div",
            base_commit=base_div,
            promoted_paths=(bl_div_rel,),
            promoted_commit=promoted_div,
            target="main",
        )
        is False
    )

    # Case 5: Valid content but promoted_commit NOT an ancestor of target -> False
    bl_unlanded = ".aw/records/backlog/open/20261209-rj1003-01-rj1003-unland.backlog.md"
    unland_text = _write_legacy_backlog_text("rj1003")
    base_unland, _ = _commit_on_branch(
        repo,
        tmp_path,
        "aw/lane/rj_unland",
        lambda wt: (wt / bl_unlanded).write_text(unland_text, encoding="utf-8"),
    )
    _, unlanded_promo_sha = _commit_on_branch(
        repo,
        tmp_path,
        "side/not-on-main",
        lambda wt: (wt / bl_unlanded).write_text(unland_text, encoding="utf-8"),
    )
    assert (
        runner_shared.lane_commits_covered_by_promoted_paths(
            repo,
            "aw/lane/rj_unland",
            base_commit=base_unland,
            promoted_paths=(bl_unlanded,),
            promoted_commit=unlanded_promo_sha,
            target="main",
        )
        is False
    )

    # Case 6: Bad ancestry (base_commit not ancestor of branch or target), empty promoted_paths,
    # unsafe paths, unsafe refs, missing refs, and empty diff -> all False
    (repo / bl_unlanded).write_text(unland_text, encoding="utf-8")
    _git_ok(repo, "add", bl_unlanded)
    _git_ok(repo, "commit", "-qm", "Now land rj1003 on main")
    landed_sha = _git_ok(repo, "rev-parse", "HEAD")

    # base_commit not ancestor of branch (landed_sha is ahead of aw/lane/rj_unland)
    assert (
        runner_shared.lane_commits_covered_by_promoted_paths(
            repo,
            "aw/lane/rj_unland",
            base_commit=landed_sha,
            promoted_paths=(bl_unlanded,),
            promoted_commit=landed_sha,
            target="main",
        )
        is False
    )
    # base_commit not ancestor of target (unlanded_promo_sha is on side branch)
    assert (
        runner_shared.lane_commits_covered_by_promoted_paths(
            repo,
            "side/not-on-main",
            base_commit=unlanded_promo_sha,
            promoted_paths=(bl_unlanded,),
            promoted_commit=landed_sha,
            target="main",
        )
        is False
    )
    # Empty promoted_paths
    assert (
        runner_shared.lane_commits_covered_by_promoted_paths(
            repo,
            "aw/lane/rj_unland",
            base_commit=base_unland,
            promoted_paths=(),
            promoted_commit=landed_sha,
            target="main",
        )
        is False
    )
    # Unsafe promoted_paths
    for bad_path in ("/etc/passwd", "../escape.md", "a\\b.md", ""):
        assert (
            runner_shared.lane_commits_covered_by_promoted_paths(
                repo,
                "aw/lane/rj_unland",
                base_commit=base_unland,
                promoted_paths=(bad_path,),
                promoted_commit=landed_sha,
                target="main",
            )
            is False
        )
    # Unsafe refs and missing refs
    assert (
        runner_shared.lane_commits_covered_by_promoted_paths(
            repo,
            "--evil-branch",
            base_commit=base_unland,
            promoted_paths=(bl_unlanded,),
            promoted_commit=landed_sha,
            target="main",
        )
        is False
    )
    assert (
        runner_shared.lane_commits_covered_by_promoted_paths(
            repo,
            "aw/lane/rj_unland",
            base_commit=base_unland,
            promoted_paths=(bl_unlanded,),
            promoted_commit="deadbeef" * 5,
            target="main",
        )
        is False
    )
    assert (
        runner_shared.lane_commits_covered_by_promoted_paths(
            repo,
            "aw/lane/rj_unland",
            base_commit=base_unland,
            promoted_paths=(bl_unlanded,),
            promoted_commit=landed_sha,
            target="main\n--flag",
        )
        is False
    )


# ======================================================================================
# E-02 / V-02: lane_containment.inventory_lane & teardown_lane_if_classified
# ======================================================================================


def test_containment_default_preserves_and_opt_in_promoted_tears_down_with_discardable(
    tmp_path: Path,
) -> None:
    repo = _create_repo(tmp_path)
    run_dir = repo / ".aw" / "records" / "runs" / "run-cnt1"
    run_dir.mkdir(parents=True, exist_ok=True)
    item: dict[str, Any] = {"id6": "cnt101", "position": 1, "attempts": []}

    handle = worktree_lease.allocate_worktree(repo, "cnt101")
    bl_rel, meta_rel = _write_log_backed_backlog(handle.path, "cb1001")
    _git_ok(handle.path, "add", bl_rel, meta_rel)
    _git_ok(handle.path, "commit", "-qm", "Lane backlog commit")

    # Promote identical files onto main
    (repo / bl_rel).parent.mkdir(parents=True, exist_ok=True)
    (repo / bl_rel).write_bytes((handle.path / bl_rel).read_bytes())
    (repo / meta_rel).parent.mkdir(parents=True, exist_ok=True)
    (repo / meta_rel).write_bytes((handle.path / meta_rel).read_bytes())
    _git_ok(repo, "add", bl_rel, meta_rel)
    _git_ok(repo, "commit", "-qm", "Promote cb1001 onto main")
    promoted_sha = _git_ok(repo, "rev-parse", "HEAD")

    _write_complete_receipt(run_dir, item, 1)

    # Plant gitignored / discardable artifacts inside the worktree
    (handle.path / "__pycache__").mkdir(parents=True, exist_ok=True)
    (handle.path / "__pycache__" / "x.pyc").write_bytes(b"\x00\x01")
    (handle.path / ".aw" / "records" / "history.jsonl").write_text(
        '{"event":"x"}\n', encoding="utf-8"
    )
    locks_dir = handle.path / ".aw" / "state" / "locks"
    locks_dir.mkdir(parents=True, exist_ok=True)
    (locks_dir / "meta-cb1001.lock").write_text("", encoding="utf-8")

    # 1. Default (promoted_paths=None) MUST preserve with unlanded-lane-commits
    inv_default = lane_containment.inventory_lane(
        lane_root=handle.path,
        run_dir=run_dir,
        item=item,
        attempt=1,
        branch=handle.branch,
        repo=repo,
    )
    assert inv_default.classified is False
    assert inv_default.unlanded_commits is True
    assert inv_default.promoted_verified is False
    assert inv_default.as_dict()["promoted_verified"] is False
    assert lane_containment.RETENTION_UNLANDED_LANE_COMMITS in inv_default.reason_codes

    dec_default = lane_containment.teardown_lane_if_classified(
        repo=repo,
        handle=handle,
        run_dir=run_dir,
        item=item,
        attempt=1,
    )
    assert dec_default.torn_down is False
    assert handle.path.exists()
    assert _branch_exists(repo, handle.branch)

    # 2. Opt-in promoted_paths tears down worktree and deletes branch cleanly
    dec_promoted = lane_containment.teardown_lane_if_classified(
        repo=repo,
        handle=handle,
        run_dir=run_dir,
        item=item,
        attempt=1,
        promoted_paths=(bl_rel, meta_rel),
        promoted_base_commit=handle.base_commit,
        promoted_commit=promoted_sha,
    )
    assert dec_promoted.torn_down is True
    assert dec_promoted.inventory.promoted_verified is True
    assert dec_promoted.inventory.as_dict()["promoted_verified"] is True
    assert not handle.path.exists()
    assert not _branch_exists(repo, handle.branch)


@pytest.mark.parametrize(
    "refusal_case,expected_code",
    [
        ("dirty_tracked", lane_containment.RETENTION_DIRTY_TRACKED),
        ("unknown_untracked", lane_containment.RETENTION_UNKNOWN_UNTRACKED),
        ("uncollected_submission", lane_containment.RETENTION_UNCOLLECTED_SUBMISSION),
        ("extra_commit", lane_containment.RETENTION_UNLANDED_LANE_COMMITS),
    ],
)
def test_containment_opt_in_promoted_refuses_r55_hazards(
    tmp_path: Path, refusal_case: str, expected_code: str
) -> None:
    repo = _create_repo(tmp_path)
    run_dir = repo / ".aw" / "records" / "runs" / f"run-{refusal_case}"
    run_dir.mkdir(parents=True, exist_ok=True)
    item: dict[str, Any] = {"id6": "haz101", "position": 1, "attempts": []}

    handle = worktree_lease.allocate_worktree(repo, "haz101")
    bl_rel, meta_rel = _write_log_backed_backlog(handle.path, "hz1001")
    _git_ok(handle.path, "add", bl_rel, meta_rel)
    _git_ok(handle.path, "commit", "-qm", "Lane backlog commit")

    # Promote backlog files onto main
    (repo / bl_rel).parent.mkdir(parents=True, exist_ok=True)
    (repo / bl_rel).write_bytes((handle.path / bl_rel).read_bytes())
    (repo / meta_rel).parent.mkdir(parents=True, exist_ok=True)
    (repo / meta_rel).write_bytes((handle.path / meta_rel).read_bytes())
    _git_ok(repo, "add", bl_rel, meta_rel)
    _git_ok(repo, "commit", "-qm", "Promote hz1001 onto main")
    promoted_sha = _git_ok(repo, "rev-parse", "HEAD")

    if refusal_case != "uncollected_submission":
        _write_complete_receipt(run_dir, item, 1)
    else:
        sub_dir = lane_containment.lane_submission_root(
            handle.path, run_dir.name, item, 1
        )
        sub_dir.mkdir(parents=True, exist_ok=True)
        (sub_dir / "execution-report.md").write_text(
            "# Uncollected\n", encoding="utf-8"
        )

    if refusal_case == "dirty_tracked":
        (handle.path / "README.md").write_text("# Dirty\n", encoding="utf-8")
    elif refusal_case == "unknown_untracked":
        (handle.path / "stray.txt").write_text("untracked\n", encoding="utf-8")
    elif refusal_case == "extra_commit":
        (handle.path / "extra.py").write_text("x = 2\n", encoding="utf-8")
        _git_ok(handle.path, "add", "extra.py")
        _git_ok(handle.path, "commit", "-qm", "Extra non-promoted commit")

    decision = lane_containment.teardown_lane_if_classified(
        repo=repo,
        handle=handle,
        run_dir=run_dir,
        item=item,
        attempt=1,
        promoted_paths=(bl_rel, meta_rel),
        promoted_base_commit=handle.base_commit,
        promoted_commit=promoted_sha,
    )
    assert decision.torn_down is False
    assert expected_code in decision.reason_codes
    assert handle.path.exists()
    assert _branch_exists(repo, handle.branch)


# ======================================================================================
# E-03 / V-03 / V-04: End-to-end oc & agy driver proposal-stop integration & CLI checks
# ======================================================================================


def _run_driver_proposal_scenario(
    tmp_path: Path,
    *,
    runner_name: str,
    plan_id6: str,
    agent_mode: str,
    defect_id6: str = "df1001",
    refuse_filing: bool = False,
) -> tuple[Path, Path, dict[str, Any], dict[str, Any], str, str]:
    repo = _create_repo(tmp_path, name=f"repo-{runner_name}-{agent_mode}")
    plan_file = _create_plan(repo, plan_id6, priority="high", work_kind="bug")

    seed_root = tmp_path / f"seed-{runner_name}-{agent_mode}"
    seed_root.mkdir(parents=True, exist_ok=True)
    defect_rel, defect_meta_rel = _write_log_backed_backlog(
        seed_root, defect_id6, summary="Lane discovered defect"
    )
    defect_text = (seed_root / defect_rel).read_text(encoding="utf-8")
    defect_meta_text = (seed_root / defect_meta_rel).read_text(encoding="utf-8")

    fake_agent = _make_proposal_agent(
        tmp_path, f"fake-agent-{runner_name}-{agent_mode}"
    )
    run_id = f"run-prop-{runner_name}-{agent_mode}"
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
    (run_dir / "prompts").mkdir(parents=True, exist_ok=True)

    outcome_payload = {
        "disposition": "blocked",
        "defect_report": {
            "state": "found" if agent_mode != "zero_commit" else "none-found",
            "findings": (
                [
                    {
                        "what": f"Lane discovered defect ({defect_id6})",
                        "where": "agent_workflows/runner_shared.py",
                    }
                ]
                if agent_mode != "zero_commit"
                else []
            ),
        },
        "proposal": {
            "kind": "tool-defect",
            "blocked_by": "blocked by out-of-scope parser defect",
            "why": "change requires dedicated plan outside scope",
            "proposed_change": "fix out-of-scope parser defect",
            "paths": ["agent_workflows/runner_shared.py"],
            "size": "material",
        },
        "pushed": False,
    }

    item: dict[str, Any] = {
        "id6": plan_id6,
        "setid": "proptest",
        "position": 1,
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan_file.relative_to(repo)),
        "attempts": [],
    }
    state: dict[str, Any] = {
        "repo": str(repo),
        "run_id": run_id,
        "queue": [item],
        "options": {
            "no_verify": True,
            "validate": False,
            "no_audit": True,
            "self_finalize": True,
            "isolate_worktree": True,
            "allow_dirty_base": True,
            "output_mode": "quiet",
        },
    }
    if runner_name == "oc":
        state["options"]["opencode"] = str(fake_agent)
        driver_module: Any = oc_runipd
    else:
        state["options"]["agy"] = str(fake_agent)
        driver_module = agy_runipd

    runner_shared.save_state(run_dir, state)

    env_patch: dict[str, str] = {
        "FAKE_AGENT_MODE": agent_mode,
        "FAKE_PAYLOAD_JSON": json.dumps(outcome_payload),
        "FAKE_DEFECT_REL": defect_rel,
        "FAKE_DEFECT_TEXT": defect_text,
        "FAKE_DEFECT_META_REL": defect_meta_rel,
        "FAKE_DEFECT_META_TEXT": defect_meta_text,
    }
    if agent_mode == "skipped_backlog":
        bad_id6 = "bd1001"
        env_patch["FAKE_BAD_BACKLOG_REL"] = (
            f".aw/records/backlog/open/20261209-{bad_id6}-01-{bad_id6}-broken.backlog.md"
        )
        env_patch["FAKE_BAD_BACKLOG_TEXT"] = (
            f"---\nid: {bad_id6}\nstatus: open\n---\n# Missing companion log\n"
        )

    @contextlib.contextmanager
    def _locked(*_a: Any, **_k: Any) -> Any:
        yield runner_shared.IntegrationLockOutcome(
            acquired=False,
            handle=None,
            waited_seconds=1.0,
            holder="peer-driver",
            detail="lock held",
        )

    lock_cm: Any = (
        mock.patch.object(runner_shared, "integration_lock", side_effect=_locked)
        if refuse_filing
        else contextlib.nullcontext()
    )

    with (
        mock.patch.dict(os.environ, env_patch),
        mock.patch.object(driver_module, "driver_begin", return_value=(0, "ok")),
        lock_cm,
        coordinator_role(),
    ):
        driver_module.execute_item(run_dir, state, item, recovery=False)

    return repo, run_dir, state, item, defect_rel, defect_meta_rel


@pytest.mark.parametrize("runner_name", ["oc", "agy"])
def test_end_to_end_proposal_stop_promoted_only_tears_down_lane_and_clears_attention(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    runner_name: str,
) -> None:
    plan_id6 = f"po100{'1' if runner_name == 'oc' else '2'}"
    repo, run_dir, _state, item, defect_rel, defect_meta_rel = (
        _run_driver_proposal_scenario(
            tmp_path,
            runner_name=runner_name,
            plan_id6=plan_id6,
            agent_mode="promoted_only",
        )
    )

    assert item["status"] == "fail-gate"
    assert item["proposal_record"]["filed"] is True
    assert item["proposal_record"]["recovered_backlog_paths"] == [defect_rel]
    assert (repo / defect_rel).is_file()
    assert (repo / defect_meta_rel).is_file()
    assert (repo / item["proposal_record"]["record_path"]).is_file()

    # Lane worktree and branch must be removed cleanly
    lane_worktree = Path(item["attempts"][-1]["worktree"])
    lane_branch = item["attempts"][-1]["worktree_branch"]
    assert not lane_worktree.exists()
    assert not _branch_exists(repo, lane_branch)
    assert "preserved_worktree" not in item
    assert "preserved_branch" not in item

    # Events record proposal-lane-torn-down with promoted_verified=True and zero worktree-preserved
    events = _read_events(run_dir)
    td_events = [e for e in events if e.get("event") == "proposal-lane-torn-down"]
    pres_events = [
        e for e in events if e.get("event") == lane_containment.LANE_PRESERVED_EVENT
    ]
    assert len(td_events) == 1
    assert len(pres_events) == 0
    assert td_events[0]["promoted_verified"] is True
    assert set(td_events[0]["promoted_paths"]) == {defect_rel, defect_meta_rel}
    assert td_events[0]["proposal_commit"] == item["proposal_record"]["commit"]
    assert td_events[0]["proposal_record_id6"] == item["proposal_record"]["record_id6"]

    # CLI checks: aw attention --check exits 0 with zero lane-stranded findings,
    # and aw lanes list --json reports zero rows for that lane.
    monkeypatch.chdir(repo)
    capsys.readouterr()
    assert cli_main(["attention", "--check"]) == 0
    capsys.readouterr()
    assert cli_main(["attention", "--format", "json"]) == 0
    att_payload = json.loads(capsys.readouterr().out)
    stranded = [
        v
        for v in att_payload.get("violations", [])
        if v.get("rule") == "attention.lane-stranded"
    ]
    assert stranded == []

    assert cli_main(["lanes", "list", "--json"]) == 0
    lanes_payload = json.loads(capsys.readouterr().out)
    assert [
        row
        for row in lanes_payload.get("lanes", [])
        if row.get("branch") == lane_branch or row.get("lane") == plan_id6
    ] == []


@pytest.mark.parametrize("runner_name", ["oc", "agy"])
def test_end_to_end_proposal_stop_zero_commit_clean_tears_down_lane(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    runner_name: str,
) -> None:
    plan_id6 = f"zc100{'1' if runner_name == 'oc' else '2'}"
    repo, run_dir, _state, item, _defect_rel, _defect_meta_rel = (
        _run_driver_proposal_scenario(
            tmp_path,
            runner_name=runner_name,
            plan_id6=plan_id6,
            agent_mode="zero_commit",
        )
    )

    assert item["status"] == "fail-gate"
    assert item["proposal_record"]["filed"] is True
    assert (repo / item["proposal_record"]["record_path"]).is_file()

    lane_worktree = Path(item["attempts"][-1]["worktree"])
    lane_branch = item["attempts"][-1]["worktree_branch"]
    assert not lane_worktree.exists()
    assert not _branch_exists(repo, lane_branch)
    assert "preserved_worktree" not in item
    assert "preserved_branch" not in item

    events = _read_events(run_dir)
    td_events = [e for e in events if e.get("event") == "proposal-lane-torn-down"]
    pres_events = [
        e for e in events if e.get("event") == lane_containment.LANE_PRESERVED_EVENT
    ]
    assert len(td_events) == 1
    assert len(pres_events) == 0
    assert td_events[0]["promoted_verified"] is False
    assert td_events[0]["promoted_paths"] == []

    monkeypatch.chdir(repo)
    capsys.readouterr()
    assert cli_main(["attention", "--check"]) == 0


@pytest.mark.parametrize("runner_name", ["oc", "agy"])
def test_end_to_end_proposal_stop_non_promoted_commit_preserves_lane(
    tmp_path: Path, runner_name: str
) -> None:
    plan_id6 = f"np100{'1' if runner_name == 'oc' else '2'}"
    repo, run_dir, _state, item, defect_rel, _defect_meta_rel = (
        _run_driver_proposal_scenario(
            tmp_path,
            runner_name=runner_name,
            plan_id6=plan_id6,
            agent_mode="non_promoted_commit",
        )
    )

    assert item["status"] == "fail-gate"
    assert item["proposal_record"]["filed"] is True
    assert (repo / defect_rel).is_file()
    assert (repo / item["proposal_record"]["record_path"]).is_file()
    assert not (repo / "src" / "lane_wip.py").exists()

    lane_worktree = Path(item["preserved_worktree"])
    lane_branch = item["preserved_branch"]
    assert lane_worktree.is_dir()
    assert _branch_exists(repo, lane_branch)
    assert "WIP_VALUE = 42" in _git_ok(repo, "show", f"{lane_branch}:src/lane_wip.py")
    assert item["preserved_retention_reasons"] == ["agent-proposal-needs-human"]

    events = _read_events(run_dir)
    assert [e for e in events if e.get("event") == "proposal-lane-torn-down"] == []
    pres_events = [
        e for e in events if e.get("event") == lane_containment.LANE_PRESERVED_EVENT
    ]
    assert len(pres_events) == 1
    assert pres_events[0]["retention_reasons"] == ["agent-proposal-needs-human"]
    assert (
        lane_containment.RETENTION_UNLANDED_LANE_COMMITS
        in pres_events[0]["inventory_retention_reasons"]
    )


@pytest.mark.parametrize("runner_name", ["oc", "agy"])
@pytest.mark.parametrize(
    "agent_mode,detail_field,expected_inv_code",
    [
        ("dirty_tracked", "dirty_tracked", lane_containment.RETENTION_DIRTY_TRACKED),
        (
            "unknown_untracked",
            "unknown_untracked",
            lane_containment.RETENTION_UNKNOWN_UNTRACKED,
        ),
    ],
)
def test_end_to_end_proposal_stop_uncommitted_edits_preserve_lane(
    tmp_path: Path,
    runner_name: str,
    agent_mode: str,
    detail_field: str,
    expected_inv_code: str,
) -> None:
    suffix = "1" if runner_name == "oc" else "2"
    prefix = "dt" if agent_mode == "dirty_tracked" else "uu"
    plan_id6 = f"{prefix}100{suffix}"
    repo, run_dir, _state, item, defect_rel, _defect_meta_rel = (
        _run_driver_proposal_scenario(
            tmp_path,
            runner_name=runner_name,
            plan_id6=plan_id6,
            agent_mode=agent_mode,
        )
    )

    assert item["status"] == "fail-gate"
    assert item["proposal_record"]["filed"] is True
    assert (repo / defect_rel).is_file()
    assert Path(item["preserved_worktree"]).is_dir()
    assert _branch_exists(repo, item["preserved_branch"])
    assert item["preserved_retention_reasons"] == ["agent-proposal-needs-human"]

    events = _read_events(run_dir)
    assert [e for e in events if e.get("event") == "proposal-lane-torn-down"] == []
    pres_events = [
        e for e in events if e.get("event") == lane_containment.LANE_PRESERVED_EVENT
    ]
    assert len(pres_events) == 1
    assert pres_events[0]["retention_reasons"] == ["agent-proposal-needs-human"]
    assert pres_events[0][detail_field]
    assert expected_inv_code in pres_events[0]["inventory_retention_reasons"]


@pytest.mark.parametrize("runner_name", ["oc", "agy"])
def test_end_to_end_proposal_stop_skipped_backlog_and_refused_filing_preserve_lane(
    tmp_path: Path, runner_name: str
) -> None:
    # 1. Skipped invalid backlog -> lane preserved with agent-proposal-needs-human
    plan_skip = f"sk100{'1' if runner_name == 'oc' else '2'}"
    repo1, run_dir1, _state1, item1, _d1, _m1 = _run_driver_proposal_scenario(
        tmp_path / "skipped",
        runner_name=runner_name,
        plan_id6=plan_skip,
        agent_mode="skipped_backlog",
    )
    assert item1["status"] == "fail-gate"
    assert item1["proposal_record"]["filed"] is True
    assert item1["proposal_record"]["skipped_backlog_reasons"]
    assert Path(item1["preserved_worktree"]).is_dir()
    assert _branch_exists(repo1, item1["preserved_branch"])
    assert item1["preserved_retention_reasons"] == ["agent-proposal-needs-human"]
    events1 = _read_events(run_dir1)
    assert [e for e in events1 if e.get("event") == "proposal-lane-torn-down"] == []
    pres1 = [
        e for e in events1 if e.get("event") == lane_containment.LANE_PRESERVED_EVENT
    ]
    assert len(pres1) == 1
    assert pres1[0]["retention_reasons"] == ["agent-proposal-needs-human"]
    assert (
        lane_containment.RETENTION_UNLANDED_LANE_COMMITS
        in pres1[0]["inventory_retention_reasons"]
    )

    # 2. Refused coordinator filing (held integration lock) -> fallback written, lane preserved
    plan_ref = f"rf100{'1' if runner_name == 'oc' else '2'}"
    repo2, run_dir2, _state2, item2, _d2, _m2 = _run_driver_proposal_scenario(
        tmp_path / "refused",
        runner_name=runner_name,
        plan_id6=plan_ref,
        agent_mode="promoted_only",
        refuse_filing=True,
    )
    assert item2["status"] == "fail-gate"
    assert item2["proposal_record"]["filed"] is False
    assert Path(item2["preserved_worktree"]).is_dir()
    assert _branch_exists(repo2, item2["preserved_branch"])
    assert item2["preserved_retention_reasons"] == ["agent-proposal-needs-human"]
    events2 = _read_events(run_dir2)
    assert [e for e in events2 if e.get("event") == "proposal-lane-torn-down"] == []
    pres2 = [
        e for e in events2 if e.get("event") == lane_containment.LANE_PRESERVED_EVENT
    ]
    assert len(pres2) == 1
    assert pres2[0]["retention_reasons"] == ["agent-proposal-needs-human"]


@pytest.mark.core
def test_proposal_setid_stays_within_14_char_limit_for_id10_and_id6():
    """perform_coordinator_proposal_file setids stay <= 14 chars for both id6 and id10."""
    from agent_workflows import artifact_naming, runner_shared

    id6_set = runner_shared._proposal_setid("abc123")
    assert id6_set == "prop-abc123"
    assert len(id6_set) <= 14
    assert artifact_naming.validate_mnemonic_set_id(id6_set) == (None, None)

    id10_set = runner_shared._proposal_setid("56bik-muh48")
    assert id10_set == "p-56bik-muh48"
    assert len(id10_set) <= 14
    assert artifact_naming.validate_mnemonic_set_id(id10_set) == (None, None)
