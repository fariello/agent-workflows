"""Behavioral unit and integration tests for verified LANE_SUPERSEDED teardown and pruning.

Covers IPD 38pin-peb52 (backlog 54qih-gus74) across:
- agent_workflows.runner_shared (lane_plan_is_executed_on_target,
  classify_lane_integration with ignore_self_owner, teardown_superseded_sibling_lanes,
  and post-landing integration completion),
- agent_workflows.lane_containment (inventory_lane, teardown_lane_if_classified,
  item_lane_attempt_numbers), and
- agent_workflows.lanes_cli via agent_workflows.cli.main (aw lanes list / prune [--apply]).
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import (
    lane_containment,
    lanes_cli,
    lifecycle_style,
    runner_shared,
    worktree_lease,
)
from agent_workflows.cli import main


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


def _init_repo(repo: Path) -> str:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "commit.gpgsign", "false")
    _git(repo, "branch", "-M", "main")
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n*.ignored\n__pycache__/\n",
        encoding="utf-8",
    )
    (repo / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    _git(repo, "add", ".gitignore", "README.md")
    _git(repo, "commit", "-qm", "Initial commit")
    _rc, out, _ = _git(repo, "rev-parse", "HEAD")
    return out


def _write_plan(
    repo: Path,
    bucket_rel: str,
    id6: str,
    *,
    status: str = "executed",
    setid: str = "demo",
    slug: str = "sample",
    commit: bool = True,
) -> Path:
    rel = f".aw/records/plans/{bucket_rel}/20261208-{setid}-01-{id6}-{slug}.ipd.md"
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"---\nid: {id6}\nstatus: {status}\n---\n# IPD {id6}\n",
        encoding="utf-8",
    )
    if commit:
        _git(repo, "add", rel)
        _git(repo, "commit", "-qm", f"Add plan {id6} in {bucket_rel}")
    return path


def _commit_on_lane(wt_path: Path, filename: str, content: str, msg: str) -> str:
    target = wt_path / filename
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    _git(wt_path, "add", filename)
    _git(wt_path, "commit", "-qm", msg)
    _rc, head, _ = _git(wt_path, "rev-parse", "HEAD")
    return head


def _git_ok(cwd: Path, *args: str) -> str:
    rc, out, err = _git(cwd, *args)
    assert rc == 0, f"git {' '.join(args)} failed (rc={rc}): {err or out}"
    return out


def _branch_exists(repo: Path, branch: str) -> bool:
    rc, _out, _err = _git(
        repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"
    )
    return rc == 0


def _write_complete_receipt(
    run_dir: Path,
    item: dict[str, Any],
    attempt: int,
    *,
    collected_sources: list[Path] | None = None,
) -> Path:
    receipt_path = lane_containment.collection_receipt_path(run_dir, item, attempt)
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    subs: list[dict[str, Any]] = []
    for idx, src in enumerate(collected_sources or [], start=1):
        subs.append(
            {
                "name": f"sub-{idx}",
                "source": str(src),
                "destination": str(run_dir / f"collected-{attempt}-{idx}"),
                "result": "collected",
            }
        )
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


def _write_run_state(
    repo: Path,
    run_id: str,
    queue: list[dict[str, Any]],
) -> Path:
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    state = {
        "run_id": run_id,
        "repo": str(repo),
        "queue": queue,
    }
    (run_dir / "state.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
    return run_dir


def _read_events(run_dir: Path) -> list[dict[str, Any]]:
    path = run_dir / "events.jsonl"
    if not path.is_file():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _set_foreign_live_owner(repo: Path, lane_id: str, run_id: str = "run-live") -> None:
    ppid = os.getppid()
    token = worktree_lease._process_start_token(ppid)
    worktree_lease.write_lane_owner(
        repo,
        lane_id,
        pid=ppid,
        start_token=token,
        run_id=run_id,
        role="worker",
    )


# ======================================================================================
# E-01 / V-01: lane_plan_is_executed_on_target & classify_lane_integration
# ======================================================================================


def test_lane_plan_is_executed_on_target_buckets_shards_and_targets(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    _init_repo(repo)

    # Create a non-default target branch before executing plans.
    _git(repo, "branch", "release-base")

    # 1. Committed under executed/ -> True on main, False on release-base
    _write_plan(repo, "executed", "ex1001", status="executed", commit=True)
    assert (
        runner_shared.lane_plan_is_executed_on_target(repo, {"id6": "ex1001"}) is True
    )
    assert (
        runner_shared.lane_plan_is_executed_on_target(
            repo, {"lane_id": "ex1001_attempt2"}
        )
        is True
    )
    assert (
        runner_shared.lane_plan_is_executed_on_target(
            repo, {"lane_id": "ex1001:attempt3"}
        )
        is True
    )
    assert (
        runner_shared.lane_plan_is_executed_on_target(
            repo, {"id6": "ex1001"}, target="release-base"
        )
        is False
    )

    # 2. Committed under monthly shard executed/202612/ -> True, including on non-default target
    _write_plan(repo, "executed/202612", "ex1002", status="executed", commit=True)
    _git(repo, "branch", "release-next")
    assert (
        runner_shared.lane_plan_is_executed_on_target(repo, {"id6": "ex1002"}) is True
    )
    assert (
        runner_shared.lane_plan_is_executed_on_target(
            repo, {"id6": "ex1002"}, target="release-next"
        )
        is True
    )

    # 3. Non-executed buckets -> False
    _write_plan(repo, "pending", "pe1003", status="approved", commit=True)
    _write_plan(repo, "superseded", "su1004", status="superseded", commit=True)
    _write_plan(repo, "not-executed", "ne1005", status="not-executed", commit=True)
    assert (
        runner_shared.lane_plan_is_executed_on_target(repo, {"id6": "pe1003"}) is False
    )
    assert (
        runner_shared.lane_plan_is_executed_on_target(repo, {"id6": "su1004"}) is False
    )
    assert (
        runner_shared.lane_plan_is_executed_on_target(repo, {"id6": "ne1005"}) is False
    )

    # 4. Plan in executed/ on disk ONLY (uncommitted on target) -> False
    _write_plan(repo, "executed", "uc1006", status="executed", commit=False)
    assert (
        runner_shared.lane_plan_is_executed_on_target(repo, {"id6": "uc1006"}) is False
    )

    # 5. Missing plan -> None
    assert (
        runner_shared.lane_plan_is_executed_on_target(repo, {"id6": "missing9"}) is None
    )
    assert runner_shared.lane_plan_is_executed_on_target(repo, {}) is None

    # 6. Backlog item (even in done/) -> None (never True)
    bl_rel = ".aw/records/backlog/done/20261208-demo-01-bl1007-done-item.backlog.md"
    bl_path = repo / bl_rel
    bl_path.parent.mkdir(parents=True, exist_ok=True)
    bl_path.write_text("---\nid: bl1007\nstatus: done\n---\n# Done\n", encoding="utf-8")
    _git(repo, "add", bl_rel)
    _git(repo, "commit", "-qm", "Add done backlog item")
    assert (
        runner_shared.lane_plan_is_executed_on_target(repo, {"id6": "bl1007"}) is None
    )


def test_classify_lane_integration_ignore_self_owner(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _init_repo(repo)
    _write_plan(repo, "executed", "so2001", status="executed", commit=True)

    # allocate_worktree writes current process PID into owner store
    handle = worktree_lease.allocate_worktree(repo, "so2001")
    _commit_on_lane(handle.path, "attempt1.txt", "work\n", "unlanded attempt 1")

    lane_dict = {
        "branch": handle.branch,
        "lane_id": handle.lane_id,
        "worktree": str(handle.path),
    }

    # Default ignore_self_owner=False classifies self-owned lane as LANE_LIVE
    default_cls = runner_shared.classify_lane_integration(repo, lane_dict)
    assert default_cls["lane_state"] == runner_shared.LANE_LIVE

    # ignore_self_owner=True reclaims self-owned lane -> LANE_SUPERSEDED
    self_ignored_cls = runner_shared.classify_lane_integration(
        repo, lane_dict, ignore_self_owner=True
    )
    assert self_ignored_cls["lane_state"] == runner_shared.LANE_SUPERSEDED

    # Foreign live PID (parent process) MUST remain LANE_LIVE even when ignore_self_owner=True
    _set_foreign_live_owner(repo, handle.lane_id)
    foreign_cls = runner_shared.classify_lane_integration(
        repo, lane_dict, ignore_self_owner=True
    )
    assert foreign_cls["lane_state"] == runner_shared.LANE_LIVE


# ======================================================================================
# E-02 / V-02: lane_containment verified-superseded gate & multi-attempt matching
# ======================================================================================


def test_item_lane_attempt_numbers_matching_and_parsing(tmp_path: Path) -> None:
    wt1 = tmp_path / "wt1"
    wt2 = tmp_path / "wt2"
    wt1.mkdir()
    wt2.mkdir()
    handle = worktree_lease.WorktreeHandle(
        lane_id="abc123",
        path=wt1,
        branch="aw/lane/abc123",
        base_commit="",
    )
    item = {
        "id6": "abc123",
        "attempts": [
            {"number": 1, "worktree": str(wt1), "worktree_branch": "aw/lane/abc123"},
            {
                "attempt": 2,
                "worktree": str(wt2),
                "worktree_branch": "aw/lane/abc123_attempt2",
            },
            {"number": True, "attempt": 3, "worktree_lane_id": "abc123"},
            {"number": "invalid", "worktree_branch": "aw/lane/abc123"},
        ],
    }
    assert lane_containment.item_lane_attempt_numbers(item, handle) == (1, 3, 4)
    assert lane_containment.item_lane_attempt_numbers(None, handle) == ()


def test_inventory_and_teardown_verified_superseded_gates(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _init_repo(repo)
    _git(repo, "branch", "release-target")
    _write_plan(repo, "executed", "vs3001", status="executed", commit=True)
    _git(repo, "branch", "release-with-plan")

    handle = worktree_lease.allocate_worktree(repo, "vs3001")
    worktree_lease.clear_lane_owner(repo, handle.lane_id)
    _commit_on_lane(handle.path, "try1.txt", "try 1\n", "attempt 1 commit")

    # Add gitignored file only (should still be allowed under amended R5.5)
    pycache = handle.path / "__pycache__"
    pycache.mkdir(parents=True, exist_ok=True)
    (pycache / "x.pyc").write_bytes(b"\x00\x01")

    item = {
        "id6": "vs3001",
        "position": 1,
        "attempts": [
            {
                "number": 1,
                "worktree": str(handle.path),
                "worktree_branch": handle.branch,
                "worktree_lane_id": handle.lane_id,
            }
        ],
    }
    run_dir = _write_run_state(repo, "run-vs3001", [item])
    _write_complete_receipt(run_dir, item, 1)

    # 1. Default allow_superseded=False refuses with unlanded-lane-commits
    inv_default = lane_containment.inventory_lane(
        lane_root=handle.path,
        run_dir=run_dir,
        item=item,
        attempt=1,
        branch=handle.branch,
        repo=repo,
    )
    assert inv_default.classified is False
    assert inv_default.superseded_verified is False
    assert inv_default.reason_codes == (
        lane_containment.RETENTION_UNLANDED_LANE_COMMITS,
    )

    # 2. allow_superseded=True against non-default target WITHOUT plan refuses
    inv_wrong_target = lane_containment.inventory_lane(
        lane_root=handle.path,
        run_dir=run_dir,
        item=item,
        attempt=1,
        branch=handle.branch,
        repo=repo,
        allow_superseded=True,
        target="release-target",
    )
    assert inv_wrong_target.classified is False
    assert inv_wrong_target.superseded_verified is False
    assert inv_wrong_target.reason_codes == (
        lane_containment.RETENTION_UNLANDED_LANE_COMMITS,
    )

    # 3. allow_superseded=True against non-default target WITH plan succeeds (including gitignored file)
    inv_ok = lane_containment.inventory_lane(
        lane_root=handle.path,
        run_dir=run_dir,
        item=item,
        attempt=1,
        branch=handle.branch,
        allow_superseded=True,
        target="release-with-plan",
    )
    assert inv_ok.classified is True
    assert inv_ok.superseded_verified is True
    assert inv_ok.as_dict()["superseded_verified"] is True
    assert "__pycache__/x.pyc" in inv_ok.unknown_ignored

    # 4. teardown_lane_if_classified removes worktree and branch when allow_superseded=True
    # Also verify inventory_lane works when repo=None (resolves main repo root from lane)
    inv_no_repo = lane_containment.inventory_lane(
        lane_root=handle.path,
        run_dir=run_dir,
        item=item,
        attempt=1,
        branch=handle.branch,
        repo=None,
        allow_superseded=True,
        target="release-with-plan",
    )
    assert inv_no_repo.classified is True
    assert inv_no_repo.superseded_verified is True

    dec = lane_containment.teardown_lane_if_classified(
        repo=repo,
        handle=handle,
        run_dir=run_dir,
        item=item,
        attempt=1,
        attempts=(1,),
        allow_superseded=True,
        target="release-with-plan",
    )
    assert dec.torn_down is True
    assert dec.inventory.superseded_verified is True
    assert not handle.path.exists()
    assert not _branch_exists(repo, handle.branch)


def test_verified_superseded_preserves_on_every_safety_violation(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    _init_repo(repo)

    # Case A: plan in pending/, not-executed/, or uncommitted in executed/ -> unlanded-lane-commits
    for id6, bucket, status, commit in [
        ("vp4001", "pending", "approved", True),
        ("vp4002", "not-executed", "not-executed", True),
        ("vp4003", "executed", "executed", False),
    ]:
        _write_plan(repo, bucket, id6, status=status, commit=commit)
        h = worktree_lease.allocate_worktree(repo, id6)
        worktree_lease.clear_lane_owner(repo, h.lane_id)
        _commit_on_lane(h.path, f"{id6}.txt", "data\n", f"commit {id6}")
        item = {
            "id6": id6,
            "position": 1,
            "attempts": [
                {"number": 1, "worktree": str(h.path), "worktree_branch": h.branch}
            ],
        }
        run_dir = _write_run_state(repo, f"run-{id6}", [item])
        _write_complete_receipt(run_dir, item, 1)
        dec = lane_containment.teardown_lane_if_classified(
            repo=repo,
            handle=h,
            run_dir=run_dir,
            item=item,
            attempt=1,
            allow_superseded=True,
        )
        assert dec.torn_down is False
        assert dec.reason_codes == (lane_containment.RETENTION_UNLANDED_LANE_COMMITS,)
        assert h.path.exists() and _branch_exists(repo, h.branch)

    # Case B: foreign live PID -> unlanded-lane-commits
    _write_plan(repo, "executed", "vp4004", status="executed", commit=True)
    h_live = worktree_lease.allocate_worktree(repo, "vp4004")
    _commit_on_lane(h_live.path, "live.txt", "live\n", "commit live")
    _set_foreign_live_owner(repo, h_live.lane_id)
    item_live = {
        "id6": "vp4004",
        "position": 1,
        "attempts": [
            {
                "number": 1,
                "worktree": str(h_live.path),
                "worktree_branch": h_live.branch,
            }
        ],
    }
    run_live = _write_run_state(repo, "run-vp4004", [item_live])
    _write_complete_receipt(run_live, item_live, 1)
    dec_live = lane_containment.teardown_lane_if_classified(
        repo=repo,
        handle=h_live,
        run_dir=run_live,
        item=item_live,
        attempt=1,
        allow_superseded=True,
        ignore_self_owner=True,
    )
    assert dec_live.torn_down is False
    assert dec_live.reason_codes == (lane_containment.RETENTION_UNLANDED_LANE_COMMITS,)
    assert h_live.path.exists()

    # Case C: dirty tracked file -> dirty-tracked-file
    _write_plan(repo, "executed", "vp4005", status="executed", commit=True)
    h_dirty = worktree_lease.allocate_worktree(repo, "vp4005")
    worktree_lease.clear_lane_owner(repo, h_dirty.lane_id)
    _commit_on_lane(h_dirty.path, "dirty.txt", "base\n", "commit dirty base")
    (h_dirty.path / "dirty.txt").write_text("modified\n", encoding="utf-8")
    item_dirty = {
        "id6": "vp4005",
        "position": 1,
        "attempts": [
            {
                "number": 1,
                "worktree": str(h_dirty.path),
                "worktree_branch": h_dirty.branch,
            }
        ],
    }
    run_dirty = _write_run_state(repo, "run-vp4005", [item_dirty])
    _write_complete_receipt(run_dirty, item_dirty, 1)
    dec_dirty = lane_containment.teardown_lane_if_classified(
        repo=repo,
        handle=h_dirty,
        run_dir=run_dirty,
        item=item_dirty,
        attempt=1,
        allow_superseded=True,
    )
    assert dec_dirty.torn_down is False
    assert dec_dirty.reason_codes == (lane_containment.RETENTION_DIRTY_TRACKED,)
    assert h_dirty.path.exists()

    # Case D: unknown untracked file -> unknown-untracked-file
    _write_plan(repo, "executed", "vp4006", status="executed", commit=True)
    h_untr = worktree_lease.allocate_worktree(repo, "vp4006")
    worktree_lease.clear_lane_owner(repo, h_untr.lane_id)
    _commit_on_lane(h_untr.path, "committed.txt", "c\n", "commit untr base")
    (h_untr.path / "stray_notes.txt").write_text("do not lose\n", encoding="utf-8")
    item_untr = {
        "id6": "vp4006",
        "position": 1,
        "attempts": [
            {
                "number": 1,
                "worktree": str(h_untr.path),
                "worktree_branch": h_untr.branch,
            }
        ],
    }
    run_untr = _write_run_state(repo, "run-vp4006", [item_untr])
    _write_complete_receipt(run_untr, item_untr, 1)
    dec_untr = lane_containment.teardown_lane_if_classified(
        repo=repo,
        handle=h_untr,
        run_dir=run_untr,
        item=item_untr,
        attempt=1,
        allow_superseded=True,
    )
    assert dec_untr.torn_down is False
    assert dec_untr.reason_codes == (lane_containment.RETENTION_UNKNOWN_UNTRACKED,)
    assert h_untr.path.exists()

    # Case E: attempt 1 uncollected submission while attempt 2 has complete receipt
    _write_plan(repo, "executed", "vp4007", status="executed", commit=True)
    h_sub = worktree_lease.allocate_worktree(repo, "vp4007")
    worktree_lease.clear_lane_owner(repo, h_sub.lane_id)
    _commit_on_lane(h_sub.path, "sub.txt", "s\n", "commit sub base")
    item_sub = {
        "id6": "vp4007",
        "position": 1,
        "attempts": [
            {"number": 1, "worktree": str(h_sub.path), "worktree_branch": h_sub.branch},
            {"number": 2, "worktree": str(h_sub.path), "worktree_branch": h_sub.branch},
        ],
    }
    run_sub = _write_run_state(repo, "run-vp4007", [item_sub])
    # Write submission file under attempt 1 with NO attempt-1 receipt, plus complete receipt for attempt 2
    sub1_root = lane_containment.lane_submission_root(
        h_sub.path, run_sub.name, item_sub, attempt=1
    )
    sub1_root.mkdir(parents=True, exist_ok=True)
    (sub1_root / "execution-report.md").write_text(
        "uncollected report\n", encoding="utf-8"
    )
    _write_complete_receipt(run_sub, item_sub, 2)

    dec_sub = lane_containment.teardown_lane_if_classified(
        repo=repo,
        handle=h_sub,
        run_dir=run_sub,
        item=item_sub,
        attempt=2,
        attempts=(1, 2),
        allow_superseded=True,
    )
    assert dec_sub.torn_down is False
    assert dec_sub.reason_codes == (lane_containment.RETENTION_UNCOLLECTED_SUBMISSION,)
    assert dec_sub.inventory.submission_detail is not None
    assert "attempt 1:" in dec_sub.inventory.submission_detail
    assert "attempt-1.json" in dec_sub.inventory.submission_detail
    assert "attempt 1:" in dec_sub.inventory.reason
    assert h_sub.path.exists()


# ======================================================================================
# E-01 / V-01: teardown_superseded_sibling_lanes & post-landing completion
# ======================================================================================


def test_teardown_superseded_sibling_lanes_removes_prior_attempts_and_clears_preserved(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    _init_repo(repo)
    _write_plan(repo, "pending", "sb5001", status="approved", commit=True)

    # Attempt 1 on aw/lane/sb5001 (left self-owned by this driver process)
    h1 = worktree_lease.allocate_worktree(repo, "sb5001")
    _commit_on_lane(h1.path, "a1.txt", "attempt 1\n", "attempt 1 commit")

    # Attempt 2 on aw/lane/sb5001_attempt2 (also self-owned)
    h2 = worktree_lease.allocate_worktree(repo, "sb5001")
    assert h2.branch == "aw/lane/sb5001_attempt2"
    _commit_on_lane(h2.path, "a2.txt", "attempt 2\n", "attempt 2 commit")

    # Attempt 3 on aw/lane/sb5001_attempt3 lands and moves plan to executed/ on main
    h3 = worktree_lease.allocate_worktree(repo, "sb5001")
    assert h3.branch == "aw/lane/sb5001_attempt3"
    _commit_on_lane(h3.path, "a3.txt", "attempt 3\n", "attempt 3 commit")
    _git_ok(repo, "merge", "--no-ff", "-qm", "merge attempt 3", h3.branch)
    # Move plan to executed/ on main
    (repo / ".aw" / "records" / "plans" / "executed").mkdir(parents=True, exist_ok=True)
    _git_ok(
        repo,
        "mv",
        ".aw/records/plans/pending/20261208-demo-01-sb5001-sample.ipd.md",
        ".aw/records/plans/executed/20261208-demo-01-sb5001-sample.ipd.md",
    )
    _git_ok(repo, "commit", "-qm", "Finalize sb5001")

    item: dict[str, Any] = {
        "id6": "sb5001",
        "position": 1,
        "status": "executed",
        "preserved_worktree": str(h2.path),
        "preserved_branch": h2.branch,
        "preserved_lane_id": h2.lane_id,
        "preserved_reason": "previous attempt failed",
        "preserved_retention_reasons": ["not-integrated"],
        "attempts": [
            {
                "number": 1,
                "worktree": str(h1.path),
                "worktree_branch": h1.branch,
                "worktree_lane_id": h1.lane_id,
            },
            {
                "number": 2,
                "worktree": str(h2.path),
                "worktree_branch": h2.branch,
                "worktree_lane_id": h2.lane_id,
            },
            {
                "number": 3,
                "worktree": str(h3.path),
                "worktree_branch": h3.branch,
                "worktree_lane_id": h3.lane_id,
            },
        ],
    }
    run_dir = _write_run_state(repo, "run-sb5001", [item])
    _write_complete_receipt(run_dir, item, 1)
    _write_complete_receipt(run_dir, item, 2)
    _write_complete_receipt(run_dir, item, 3)

    results = runner_shared.teardown_superseded_sibling_lanes(
        repo, run_dir, item, active_handle=h3
    )

    assert len(results) == 2
    assert all(r["torn_down"] is True for r in results)
    assert not h1.path.exists() and not _branch_exists(repo, h1.branch)
    assert not h2.path.exists() and not _branch_exists(repo, h2.branch)
    # Active handle h3 was NOT touched by sibling teardown
    assert h3.path.exists() and _branch_exists(repo, h3.branch)
    # Stale preserved_* state pointing to h2 was cleared
    assert "preserved_worktree" not in item
    assert "preserved_branch" not in item

    events = _read_events(run_dir)
    torn_events = [e for e in events if e.get("event") == "superseded-lane-torn-down"]
    assert len(torn_events) == 2
    by_branch = {e["branch"]: e for e in torn_events}
    assert by_branch[h1.branch]["attempts"] == [1]
    assert by_branch[h1.branch]["superseded_by_attempt"] == 3
    assert by_branch[h1.branch]["lane_id"] == h1.lane_id
    assert by_branch[h2.branch]["attempts"] == [2]
    assert by_branch[h2.branch]["superseded_by_attempt"] == 3


def test_teardown_superseded_sibling_lanes_preserves_dirty_live_and_skips_absent(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    _init_repo(repo)
    _write_plan(repo, "executed", "sb5002", status="executed", commit=True)

    # Attempt 1: dirty tracked file -> preserved
    h1 = worktree_lease.allocate_worktree(repo, "sb5002")
    _commit_on_lane(h1.path, "f1.txt", "v1\n", "attempt 1 commit")
    (h1.path / "f1.txt").write_text("dirty edit\n", encoding="utf-8")

    # Attempt 2: clean -> torn down
    h2 = worktree_lease.allocate_worktree(repo, "sb5002")
    _commit_on_lane(h2.path, "f2.txt", "v2\n", "attempt 2 commit")

    # Attempt 3: foreign live PID -> preserved
    h3 = worktree_lease.allocate_worktree(repo, "sb5002")
    _commit_on_lane(h3.path, "f3.txt", "v3\n", "attempt 3 commit")
    _set_foreign_live_owner(repo, h3.lane_id)

    # Attempt 4: already-absent lane -> skipped without event
    absent_branch = "aw/lane/sb5002_attempt4"
    absent_wt = repo / ".aw" / "worktrees" / "sb5002_attempt4"

    # Attempt 5: active handle (also shared by attempt 5)
    h5 = worktree_lease.allocate_worktree(repo, "sb5002")
    _commit_on_lane(h5.path, "f5.txt", "v5\n", "attempt 5 commit")

    item: dict[str, Any] = {
        "id6": "sb5002",
        "position": 2,
        "status": "executed",
        "attempts": [
            {
                "number": 1,
                "worktree": str(h1.path),
                "worktree_branch": h1.branch,
                "worktree_lane_id": h1.lane_id,
            },
            {
                "number": 2,
                "worktree": str(h2.path),
                "worktree_branch": h2.branch,
                "worktree_lane_id": h2.lane_id,
            },
            {
                "number": 3,
                "worktree": str(h3.path),
                "worktree_branch": h3.branch,
                "worktree_lane_id": h3.lane_id,
            },
            {
                "number": 4,
                "worktree": str(absent_wt),
                "worktree_branch": absent_branch,
                "worktree_lane_id": "sb5002_attempt4",
            },
            # Prior attempt entry sharing active_handle must not be double-processed
            {
                "number": 5,
                "worktree": str(h5.path),
                "worktree_branch": h5.branch,
                "worktree_lane_id": h5.lane_id,
            },
            {
                "number": 6,
                "worktree": str(h5.path),
                "worktree_branch": h5.branch,
                "worktree_lane_id": h5.lane_id,
            },
        ],
    }
    run_dir = _write_run_state(repo, "run-sb5002", [item])
    for n in range(1, 7):
        _write_complete_receipt(run_dir, item, n)

    results = runner_shared.teardown_superseded_sibling_lanes(
        repo, run_dir, item, active_handle=h5
    )

    assert item["status"] == "executed"
    # h2 torn down; h1, h3, h5 remain
    assert not h2.path.exists() and not _branch_exists(repo, h2.branch)
    assert h1.path.exists() and _branch_exists(repo, h1.branch)
    assert h3.path.exists() and _branch_exists(repo, h3.branch)
    assert h5.path.exists() and _branch_exists(repo, h5.branch)

    # Only 3 sibling lanes processed (h1, h2, h3); absent h4 and active h5 skipped
    assert len(results) == 3

    events = _read_events(run_dir)
    torn = [e for e in events if e.get("event") == "superseded-lane-torn-down"]
    preserved = [
        e for e in events if e.get("event") == lane_containment.LANE_PRESERVED_EVENT
    ]
    assert len(torn) == 1
    assert torn[0]["branch"] == h2.branch

    assert len(preserved) == 2
    pres_by_br = {e["branch"]: e for e in preserved}
    assert pres_by_br[h1.branch]["superseded_sibling"] is True
    assert pres_by_br[h1.branch]["attempts"] == [1]
    assert pres_by_br[h1.branch]["retention_reasons"] == [
        lane_containment.RETENTION_DIRTY_TRACKED
    ]
    assert pres_by_br[h3.branch]["superseded_sibling"] is True
    assert pres_by_br[h3.branch]["attempts"] == [3]
    assert pres_by_br[h3.branch]["retention_reasons"] == [
        lane_containment.RETENTION_UNLANDED_LANE_COMMITS
    ]
    # First preserved sibling (h1) was recorded on item; second (h3) did NOT overwrite h1's preserved state
    assert item["preserved_branch"] == h1.branch
    assert absent_branch not in pres_by_br


def test_retry_deferred_integrations_tears_down_superseded_siblings(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    _init_repo(repo)
    _write_plan(repo, "pending", "df6001", status="approved", commit=True)

    # Attempt 1 lane (superseded)
    h1 = worktree_lease.allocate_worktree(repo, "df6001")
    _commit_on_lane(h1.path, "try1.txt", "try 1\n", "attempt 1 commit")

    # Attempt 2 lane (deferred, then integrated)
    h2 = worktree_lease.allocate_worktree(repo, "df6001")
    _commit_on_lane(h2.path, "try2.txt", "try 2\n", "attempt 2 commit")
    (h2.path / ".aw" / "records" / "plans" / "executed").mkdir(
        parents=True, exist_ok=True
    )
    _git_ok(
        h2.path,
        "mv",
        ".aw/records/plans/pending/20261208-demo-01-df6001-sample.ipd.md",
        ".aw/records/plans/executed/20261208-demo-01-df6001-sample.ipd.md",
    )
    _git_ok(h2.path, "commit", "-qm", "Finalize df6001 on attempt 2")

    item: dict[str, Any] = {
        "id6": "df6001",
        "setid": "demo",
        "position": 1,
        "status": runner_shared.INTEGRATION_DEFERRED_STATUS,
        "preserved_worktree": str(h2.path),
        "preserved_branch": h2.branch,
        "preserved_lane_id": h2.lane_id,
        "preserved_base": h2.base_commit,
        "integration_attempts": 1,
        "attempts": [
            {
                "number": 1,
                "worktree": str(h1.path),
                "worktree_branch": h1.branch,
                "worktree_lane_id": h1.lane_id,
            },
            {
                "number": 2,
                "worktree": str(h2.path),
                "worktree_branch": h2.branch,
                "worktree_lane_id": h2.lane_id,
            },
        ],
    }
    state = {
        "run_id": "run-df6001",
        "repo": str(repo),
        "options": {"unattended": True},
        "queue": [item],
    }
    run_dir = _write_run_state(repo, "run-df6001", [item])
    _write_complete_receipt(run_dir, item, 1)
    _write_complete_receipt(run_dir, item, 2)

    def _fake_integrate(
        r: Path, handle: Any, id6: str, _validator: Any
    ) -> tuple[bool, str, str]:
        rc, _o, err = _git(
            r, "merge", "--no-ff", "-qm", f"integrate {id6}", handle.branch
        )
        return (rc == 0, "merged", err)

    def _fake_save(rd: Path, st: dict[str, Any]) -> None:
        (rd / "state.json").write_text(json.dumps(st, indent=2), encoding="utf-8")

    runner_shared.retry_deferred_integrations(
        run_dir,
        state,
        integrate_lane_branch=_fake_integrate,
        integrate_review_lane_branch=lambda *_a, **_k: (False, "unused", ""),
        make_validation_runner=lambda *_a, **_k: (lambda *_x, **_y: True),
        run_suite_check=lambda *_a, **_k: True,
        process_backlog_close=lambda *_a, **_k: None,
        save_state=_fake_save,
    )

    assert item["status"] == "executed"
    # Both active h2 AND superseded sibling h1 were torn down
    assert not h2.path.exists() and not _branch_exists(repo, h2.branch)
    assert not h1.path.exists() and not _branch_exists(repo, h1.branch)
    events = _read_events(run_dir)
    assert any(
        e.get("event") == "superseded-lane-torn-down" and e.get("branch") == h1.branch
        for e in events
    )


# ======================================================================================
# E-03 / V-03: aw lanes list, aw lanes prune, aw lanes prune --apply
# ======================================================================================


def test_lanes_cli_list_renders_superseded_verdicts_in_table_json_and_agent(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = tmp_path / "repo"
    _init_repo(repo)
    monkeypatch.chdir(repo)

    # Verified LANE_SUPERSEDED (base + attempt2), landed, and stranded
    _write_plan(repo, "executed", "sup701", status="executed", commit=True)
    h_sup1 = worktree_lease.allocate_worktree(repo, "sup701")
    _commit_on_lane(h_sup1.path, "s1.txt", "attempt 1\n", "sup701 attempt 1")
    h_sup2 = worktree_lease.allocate_worktree(repo, "sup701")
    assert h_sup2.branch == "aw/lane/sup701_attempt2"
    _commit_on_lane(h_sup2.path, "s2.txt", "attempt 2\n", "sup701 attempt 2")
    worktree_lease.clear_lane_owner(repo, h_sup1.lane_id)
    worktree_lease.clear_lane_owner(repo, h_sup2.lane_id)

    _write_plan(repo, "executed", "lnd702", status="executed", commit=True)
    h_lnd = worktree_lease.allocate_worktree(repo, "lnd702")
    worktree_lease.clear_lane_owner(repo, h_lnd.lane_id)
    _commit_on_lane(h_lnd.path, "lnd.txt", "landed\n", "lnd702 commit")
    _git_ok(repo, "merge", "--no-ff", "-qm", "merge lnd702", h_lnd.branch)

    _write_plan(repo, "pending", "str703", status="approved", commit=True)
    h_str = worktree_lease.allocate_worktree(repo, "str703")
    worktree_lease.clear_lane_owner(repo, h_str.lane_id)
    _commit_on_lane(h_str.path, "str.txt", "stranded\n", "str703 commit")

    queue = [
        {
            "id6": "sup701",
            "position": 1,
            "status": "executed",
            "attempts": [
                {
                    "number": 1,
                    "worktree": str(h_sup1.path),
                    "worktree_branch": h_sup1.branch,
                    "worktree_lane_id": h_sup1.lane_id,
                },
                {
                    "number": 2,
                    "worktree": str(h_sup2.path),
                    "worktree_branch": h_sup2.branch,
                    "worktree_lane_id": h_sup2.lane_id,
                },
            ],
        },
        {
            "id6": "lnd702",
            "position": 2,
            "status": "executed",
            "attempts": [
                {
                    "number": 1,
                    "worktree": str(h_lnd.path),
                    "worktree_branch": h_lnd.branch,
                    "worktree_lane_id": h_lnd.lane_id,
                },
            ],
        },
        {
            "id6": "str703",
            "position": 3,
            "status": "partial",
            "attempts": [
                {
                    "number": 1,
                    "worktree": str(h_str.path),
                    "worktree_branch": h_str.branch,
                    "worktree_lane_id": h_str.lane_id,
                },
            ],
        },
    ]
    _write_run_state(repo, "run-cli-list", queue)

    # _resolve_lane_verdict maps removable (superseded) to DONE
    assert (
        lanes_cli._resolve_lane_verdict(lanes_cli.VERDICT_REMOVABLE_SUPERSEDED).stage
        == lifecycle_style.DONE
    )

    # Table output
    assert main(["--no-color", "lanes", "list"]) == 0
    tbl_out = capsys.readouterr().out
    assert "removable (superseded)" in tbl_out
    assert "sup701_attempt2" in tbl_out

    # --json output
    assert main(["lanes", "list", "--json"]) == 0
    verdicts = {
        r["lane"]: r["verdict"] for r in json.loads(capsys.readouterr().out)["lanes"]
    }
    assert verdicts["sup701"] == "removable (superseded)"
    assert verdicts["sup701_attempt2"] == "removable (superseded)"
    assert verdicts["lnd702"] == "removable"
    assert verdicts["str703"] == "keep: unmerged work"

    # --agent output
    assert main(["lanes", "list", "--agent"]) == 0
    agent_rec = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    agent_verdicts = {r["lane"]: r["verdict"] for r in agent_rec["lanes"]}
    assert agent_verdicts["sup701"] == "removable (superseded)"
    assert agent_verdicts["sup701_attempt2"] == "removable (superseded)"
    assert agent_verdicts["lnd702"] == "removable"


def test_lanes_cli_prune_removes_superseded_and_preserves_protected_lanes(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = tmp_path / "repo"
    _init_repo(repo)
    monkeypatch.chdir(repo)

    # 1. Verified LANE_SUPERSEDED (base + attempt2)
    _write_plan(repo, "executed", "sup711", status="executed", commit=True)
    h_sup1 = worktree_lease.allocate_worktree(repo, "sup711")
    _commit_on_lane(h_sup1.path, "s1.txt", "attempt 1\n", "sup711 attempt 1")
    h_sup2 = worktree_lease.allocate_worktree(repo, "sup711")
    assert h_sup2.branch == "aw/lane/sup711_attempt2"
    _commit_on_lane(h_sup2.path, "s2.txt", "attempt 2\n", "sup711 attempt 2")
    worktree_lease.clear_lane_owner(repo, h_sup1.lane_id)
    worktree_lease.clear_lane_owner(repo, h_sup2.lane_id)

    # 2. Genuinely stranded lane (plan still pending/) -> keep: unmerged work
    _write_plan(repo, "pending", "str713", status="approved", commit=True)
    h_str = worktree_lease.allocate_worktree(repo, "str713")
    worktree_lease.clear_lane_owner(repo, h_str.lane_id)
    _commit_on_lane(h_str.path, "str.txt", "stranded\n", "str713 commit")

    # 3. Non-executed retired plan (not-executed/) -> keep: unmerged work
    _write_plan(repo, "not-executed", "nex714", status="not-executed", commit=True)
    h_nex = worktree_lease.allocate_worktree(repo, "nex714")
    worktree_lease.clear_lane_owner(repo, h_nex.lane_id)
    _commit_on_lane(h_nex.path, "nex.txt", "not executed\n", "nex714 commit")

    # 4. Live-owned superseded lane -> keep: live owner
    _write_plan(repo, "executed", "liv715", status="executed", commit=True)
    h_liv = worktree_lease.allocate_worktree(repo, "liv715")
    _commit_on_lane(h_liv.path, "liv.txt", "live\n", "liv715 commit")
    _set_foreign_live_owner(repo, h_liv.lane_id)

    # 5. Dirty superseded lane -> keep: uncommitted changes
    _write_plan(repo, "executed", "drt716", status="executed", commit=True)
    h_drt = worktree_lease.allocate_worktree(repo, "drt716")
    worktree_lease.clear_lane_owner(repo, h_drt.lane_id)
    _commit_on_lane(h_drt.path, "drt.txt", "clean\n", "drt716 commit")
    (h_drt.path / "drt.txt").write_text("dirty\n", encoding="utf-8")

    queue = [
        {
            "id6": "sup711",
            "position": 1,
            "status": "executed",
            "attempts": [
                {
                    "number": 1,
                    "worktree": str(h_sup1.path),
                    "worktree_branch": h_sup1.branch,
                    "worktree_lane_id": h_sup1.lane_id,
                },
                {
                    "number": 2,
                    "worktree": str(h_sup2.path),
                    "worktree_branch": h_sup2.branch,
                    "worktree_lane_id": h_sup2.lane_id,
                },
            ],
        },
        {
            "id6": "str713",
            "position": 2,
            "status": "partial",
            "attempts": [
                {
                    "number": 1,
                    "worktree": str(h_str.path),
                    "worktree_branch": h_str.branch,
                    "worktree_lane_id": h_str.lane_id,
                },
            ],
        },
        {
            "id6": "nex714",
            "position": 3,
            "status": "not-executed",
            "attempts": [
                {
                    "number": 1,
                    "worktree": str(h_nex.path),
                    "worktree_branch": h_nex.branch,
                    "worktree_lane_id": h_nex.lane_id,
                },
            ],
        },
        {
            "id6": "liv715",
            "position": 4,
            "status": "executed",
            "attempts": [
                {
                    "number": 1,
                    "worktree": str(h_liv.path),
                    "worktree_branch": h_liv.branch,
                    "worktree_lane_id": h_liv.lane_id,
                },
            ],
        },
        {
            "id6": "drt716",
            "position": 5,
            "status": "executed",
            "attempts": [
                {
                    "number": 1,
                    "worktree": str(h_drt.path),
                    "worktree_branch": h_drt.branch,
                    "worktree_lane_id": h_drt.lane_id,
                },
            ],
        },
    ]
    run_dir = _write_run_state(repo, "run-cli-prune", queue)
    for item in queue:
        for att in item["attempts"]:
            _write_complete_receipt(run_dir, item, att["number"])

    # Dry run previews the 2 verified superseded lanes and classifies protected lanes accurately
    assert main(["lanes", "prune", "--json"]) == 0
    dry_payload = json.loads(capsys.readouterr().out)
    assert dry_payload["applied"] is False
    assert dry_payload["removable_count"] == 2
    verdicts = {r["lane"]: r["verdict"] for r in dry_payload["lanes"]}
    assert verdicts["sup711"] == "removable (superseded)"
    assert verdicts["sup711_attempt2"] == "removable (superseded)"
    assert verdicts["str713"] == "keep: unmerged work"
    assert verdicts["nex714"] == "keep: unmerged work"
    assert verdicts["liv715"] == "keep: live owner"
    assert verdicts["drt716"] == "keep: uncommitted changes"
    assert h_sup1.path.exists() and h_sup2.path.exists()

    # --apply deletes the verified superseded lanes with exit code 0 and preserves protected lanes
    rc_apply = main(["--no-color", "lanes", "prune", "--apply"])
    apply_out = capsys.readouterr().out
    assert rc_apply == 0, apply_out
    assert not h_sup1.path.exists() and not _branch_exists(repo, h_sup1.branch)
    assert not h_sup2.path.exists() and not _branch_exists(repo, h_sup2.branch)

    for kept in (h_str, h_nex, h_liv, h_drt):
        assert kept.path.exists()
        assert _branch_exists(repo, kept.branch)


def test_lanes_prune_apply_refuses_superseded_lane_with_uncollected_submission(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = tmp_path / "repo"
    _init_repo(repo)
    monkeypatch.chdir(repo)
    _write_plan(repo, "executed", "sub801", status="executed", commit=True)

    h1 = worktree_lease.allocate_worktree(repo, "sub801")
    worktree_lease.clear_lane_owner(repo, h1.lane_id)
    _commit_on_lane(h1.path, "work.txt", "attempt 1\n", "sub801 attempt 1")

    item = {
        "id6": "sub801",
        "position": 1,
        "status": "executed",
        "attempts": [
            {
                "number": 1,
                "worktree": str(h1.path),
                "worktree_branch": h1.branch,
                "worktree_lane_id": h1.lane_id,
            },
            {
                "number": 2,
                "worktree": str(repo / ".aw" / "worktrees" / "sub801_attempt2"),
                "worktree_branch": "aw/lane/sub801_attempt2",
                "worktree_lane_id": "sub801_attempt2",
            },
        ],
    }
    run_dir = _write_run_state(repo, "run-sub801", [item])
    # Attempt 2 has a complete receipt, but attempt 1 has an uncollected submission file with no receipt
    _write_complete_receipt(run_dir, item, 2)
    sub1 = lane_containment.lane_submission_root(h1.path, run_dir.name, item, attempt=1)
    sub1.mkdir(parents=True, exist_ok=True)
    (sub1 / "execution-report.md").write_text("uncollected\n", encoding="utf-8")

    # List classifies clean superseded tree as removable (superseded)...
    rc_list = main(["lanes", "list", "--json"])
    assert rc_list == 0
    verdicts = {
        r["lane"]: r["verdict"] for r in json.loads(capsys.readouterr().out)["lanes"]
    }
    assert verdicts["sub801"] == "removable (superseded)"

    # ...but prune --apply enforces the attempt-1 receipt gate and refuses with exit code 1!
    rc_apply = main(["--no-color", "lanes", "prune", "--apply"])
    apply_out = capsys.readouterr().out
    assert rc_apply == 1
    assert "uncollected-submission" in apply_out
    assert h1.path.exists()
    assert _branch_exists(repo, h1.branch)


def test_teardown_superseded_sibling_lanes_missing_worktree_field_does_not_alias_cwd(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = tmp_path / "repo"
    _init_repo(repo)
    _write_plan(repo, "executed", "mw9001", status="executed", commit=True)
    monkeypatch.chdir(repo)

    # Create a branch-only prior lane (no registered worktree dir) and omit "worktree" on the attempt.
    _git_ok(repo, "checkout", "-q", "-b", "aw/lane/mw9001")
    _commit_on_lane(repo, "orphan.txt", "orphan\n", "branch-only commit")
    _git_ok(repo, "checkout", "-q", "main")

    item: dict[str, Any] = {
        "id6": "mw9001",
        "position": 1,
        "status": "executed",
        "attempts": [
            {
                "number": 1,
                "worktree_branch": "aw/lane/mw9001",
                "worktree_lane_id": "mw9001",
            },
            {
                "number": 2,
                "worktree": str(repo / ".aw" / "worktrees" / "mw9001_attempt2"),
                "worktree_branch": "aw/lane/mw9001_attempt2",
                "worktree_lane_id": "mw9001_attempt2",
            },
        ],
    }
    run_dir = _write_run_state(repo, "run-mw9001", [item])
    _write_complete_receipt(run_dir, item, 1)

    results = runner_shared.teardown_superseded_sibling_lanes(
        repo, run_dir, item, active_handle=None
    )

    # Must fail closed on the missing lane directory rather than inspecting/tearing down CWD (repo).
    assert len(results) == 1
    assert results[0]["torn_down"] is False
    assert results[0]["retention_reasons"] == [
        lane_containment.RETENTION_INVENTORY_FAILED
    ]
    assert (
        Path(results[0]["worktree"]) == worktree_lease.worktrees_root(repo) / "mw9001"
    )
    assert repo.exists() and (repo / "README.md").exists()
    assert _branch_exists(repo, "aw/lane/mw9001")
