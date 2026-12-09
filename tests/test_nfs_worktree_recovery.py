"""Behavioral regression tests for Bug 2 (NFS worktree teardown retry and dangling review-sweep lane guard)."""

from __future__ import annotations

import errno
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import runner_shared
from agent_workflows import worktree_lease


def _init_git_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(
        ["git", "config", "user.email", "tester@example.com"], cwd=repo, check=True
    )
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=repo, check=True)
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)
    return repo


def _delete_git_worktree_admin_entry(repo: Path, wt_path: Path) -> None:
    """Simulate the half-deleted NFS state: `.git/worktrees/<name>` is gone while `wt_path` stays."""
    git_file = wt_path / ".git"
    assert git_file.is_file()
    line = git_file.read_text(encoding="utf-8").strip()
    assert line.startswith("gitdir:")
    gitdir = Path(line[len("gitdir:") :].strip())
    if not gitdir.is_absolute():
        gitdir = (wt_path / gitdir).resolve()
    shutil.rmtree(gitdir)


def test_is_registered_git_worktree_detects_broken_nfs_leftover(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    handle = worktree_lease.allocate_worktree(repo, "lane-check-01", base_commit="HEAD")

    assert worktree_lease.is_registered_git_worktree(repo, handle.path) is True

    # Simulate NFS ENOTEMPTY teardown having unlinked `.git/worktrees/<lane>` while leaving dir.
    _delete_git_worktree_admin_entry(repo, handle.path)
    assert handle.path.is_dir()
    assert worktree_lease.is_registered_git_worktree(repo, handle.path) is False

    # Plain non-git directory is also False.
    plain = tmp_path / "plain"
    plain.mkdir()
    assert worktree_lease.is_registered_git_worktree(repo, plain) is False


def test_rmtree_with_nfs_retry_recovers_after_transient_enotempty(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    victim = tmp_path / "nfs-dir"
    (victim / "nested").mkdir(parents=True)
    (victim / "nested" / "file.txt").write_text("data", encoding="utf-8")

    real_rmtree = shutil.rmtree
    calls = {"n": 0}
    sleeps: list[float] = []

    def flaky_rmtree(path: Any, *args: Any, **kwargs: Any) -> None:
        calls["n"] += 1
        if calls["n"] < 3:
            raise OSError(errno.ENOTEMPTY, "Directory not empty", str(path))
        real_rmtree(path, *args, **kwargs)

    monkeypatch.setattr(worktree_lease.shutil, "rmtree", flaky_rmtree)

    worktree_lease.rmtree_with_nfs_retry(
        victim, max_attempts=5, base_delay=0.1, sleep_fn=sleeps.append
    )
    assert not victim.exists()
    assert calls["n"] == 3
    assert len(sleeps) == 2


def test_teardown_worktree_recovers_from_nfs_enotempty_and_clears_owner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_git_repo(tmp_path)
    handle = worktree_lease.allocate_worktree(
        repo, "review-sweep-run-nfs1", base_commit="HEAD"
    )
    assert worktree_lease.read_lane_owner(repo, handle.lane_id) is not None

    real_git = worktree_lease._git
    real_rmtree = shutil.rmtree
    rmtree_attempts = {"n": 0}
    sleeps: list[float] = []

    def simulated_nfs_git(root: Path, args: list[str]) -> tuple[int, str, str]:
        if len(args) >= 2 and args[0] == "worktree" and args[1] == "remove":
            # Git deletes `.git/worktrees/<lane>` first, then fails deleting the directory.
            _delete_git_worktree_admin_entry(repo, handle.path)
            return (
                1,
                "",
                f"error: failed to delete '{handle.path}': Directory not empty\n",
            )
        return real_git(root, args)

    def flaky_rmtree(path: Any, *args: Any, **kwargs: Any) -> None:
        if Path(path).resolve() == handle.path.resolve():
            rmtree_attempts["n"] += 1
            if rmtree_attempts["n"] == 1:
                raise OSError(errno.ENOTEMPTY, "Directory not empty", str(path))
        real_rmtree(path, *args, **kwargs)

    monkeypatch.setattr(worktree_lease, "_git", simulated_nfs_git)
    monkeypatch.setattr(worktree_lease.shutil, "rmtree", flaky_rmtree)

    worktree_lease.teardown_worktree(repo, handle, force=True, sleep_fn=sleeps.append)

    assert not handle.path.exists()
    assert worktree_lease.read_lane_owner(repo, handle.lane_id) is None
    rc_br, _out, _err = real_git(repo, ["rev-parse", "--verify", handle.branch])
    assert rc_br != 0, "lane branch should be deleted after NFS fallback cleanup"
    assert rmtree_attempts["n"] == 2
    assert len(sleeps) == 1


def test_acquire_review_sweep_lane_reclaims_dangling_non_git_directory(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path)
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    state: dict[str, Any] = {"run_id": "run-nfs-sweep-01"}
    saved: list[dict[str, Any]] = []

    def _save_state(_rd: Path, st: dict[str, Any]) -> None:
        saved.append(json.loads(json.dumps(st)))

    # 1. Initial allocation creates a valid registered review-sweep worktree.
    handle1, refresh1 = runner_shared.acquire_review_sweep_lane(
        repo, run_dir, state, save_state=_save_state
    )
    assert refresh1 is None
    assert worktree_lease.is_registered_git_worktree(repo, handle1.path) is True

    # 2. Simulate an interrupted NFS teardown leaving the directory on disk while deleting
    #    `.git/worktrees/<lane>` so `git rev-parse --is-inside-work-tree` fails.
    _delete_git_worktree_admin_entry(repo, handle1.path)
    assert handle1.path.is_dir()
    assert worktree_lease.is_registered_git_worktree(repo, handle1.path) is False

    # 3. Next item in the sweep calls acquire_review_sweep_lane: must detect the broken dir,
    #    clean it up, emit `review-sweep-lane-dangling-reclaimed`, and return a fresh valid worktree.
    handle2, refresh2 = runner_shared.acquire_review_sweep_lane(
        repo, run_dir, state, save_state=_save_state
    )
    assert refresh2 is None
    assert worktree_lease.is_registered_git_worktree(repo, handle2.path) is True

    # Verify `git -C <handle2.path> status` works cleanly (never `fatal: not a git repository`).
    proc = subprocess.run(
        ["git", "-C", str(handle2.path), "rev-parse", "--is-inside-work-tree"],
        text=True,
        capture_output=True,
        check=True,
    )
    assert proc.stdout.strip() == "true"

    events = [
        json.loads(line)
        for line in (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    event_names = [e.get("event") for e in events]
    assert "review-sweep-lane-dangling-reclaimed" in event_names
    assert event_names.count("review-sweep-lane-allocated") == 2
    assert "review-sweep-lane-refreshed" not in event_names


def test_rmtree_with_nfs_retry_removes_readonly_files(tmp_path: Path) -> None:
    target = tmp_path / "sealed-lane"
    nested = target / ".aw" / "state" / "lane-inputs" / "rev-1"
    nested.mkdir(parents=True)
    manifest = nested / "manifest.json"
    manifest.write_text('{"rev": 1}\n', encoding="utf-8")
    manifest.chmod(0o444)

    worktree_lease.rmtree_with_nfs_retry(target)
    assert not target.exists()


def test_concurrent_allocate_and_teardown_worktree_serialized(tmp_path: Path) -> None:
    from concurrent.futures import ThreadPoolExecutor

    repo = _init_git_repo(tmp_path)

    def _cycle(idx: int) -> None:
        handle = worktree_lease.allocate_worktree(
            repo, lane_id=f"conc-{idx}", base_commit="HEAD"
        )
        assert handle.path.is_dir()
        worktree_lease.teardown_worktree(repo, handle, force=True)
        assert not handle.path.exists()

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(_cycle, range(6)))
