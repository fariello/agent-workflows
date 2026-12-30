"""Behavioral tests verifying rmtree retry callbacks preserve +x on directories."""

from __future__ import annotations

import os
import shutil
import stat
import sys
from pathlib import Path

import pytest

from agent_workflows import runner_shared, upgrade_rehearsal, worktree_lease


def _make_readonly_tree(root: Path) -> tuple[Path, Path]:
    """Create ``root/sub/file.txt`` with read-only permissions on file and subdir."""
    sub = root / "sub"
    sub.mkdir(parents=True)
    leaf = sub / "file.txt"
    leaf.write_text("data", encoding="utf-8")
    os.chmod(leaf, stat.S_IREAD)
    os.chmod(sub, stat.S_IREAD | stat.S_IEXEC)
    return sub, leaf


def _restore_and_cleanup(root: Path) -> None:
    if not root.exists():
        return
    for dirpath, _dirnames, filenames in os.walk(root):
        os.chmod(dirpath, stat.S_IRWXU)
        for name in filenames:
            p = Path(dirpath) / name
            if not p.is_symlink():
                os.chmod(p, stat.S_IREAD | stat.S_IWRITE)


def _patch_rmtree_trigger_retry(
    monkeypatch: pytest.MonkeyPatch, target_dir: Path
) -> None:
    """Force the onexc/onerror callback to run on ``target_dir`` while keeping it on disk."""

    def fake_rmtree(_path, *args, **kwargs):
        callback = kwargs.get("onexc") or kwargs.get("onerror")
        assert callback is not None, "rmtree must pass an error callback"
        err = PermissionError(13, "Permission denied", str(target_dir))

        def _still_denied(_p):
            raise err

        callback(_still_denied, str(target_dir), err)
        raise err

    monkeypatch.setattr(shutil, "rmtree", fake_rmtree)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX execute bit semantics")
def test_worktree_lease_rmtree_preserves_dir_exec_bit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "tree"
    sub, _ = _make_readonly_tree(root)
    try:
        _patch_rmtree_trigger_retry(monkeypatch, sub)
        with pytest.raises(PermissionError):
            worktree_lease.rmtree_with_nfs_retry(root, max_attempts=1)
        mode = stat.S_IMODE(os.stat(sub).st_mode)
        assert mode & stat.S_IEXEC, f"directory lost owner +x: {oct(mode)}"
        assert mode & stat.S_IWRITE, f"directory missing owner +w: {oct(mode)}"
    finally:
        monkeypatch.undo()
        _restore_and_cleanup(root)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX execute bit semantics")
def test_runner_shared_remove_baseline_preserves_dir_exec_bit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "baseline"
    sub, _ = _make_readonly_tree(root)
    try:
        _patch_rmtree_trigger_retry(monkeypatch, sub)
        runner_shared.remove_suite_baseline_checkout(
            tmp_path, root, run_git=lambda _args: None
        )
        mode = stat.S_IMODE(os.stat(sub).st_mode)
        assert mode & stat.S_IEXEC, f"directory lost owner +x: {oct(mode)}"
        assert mode & stat.S_IWRITE, f"directory missing owner +w: {oct(mode)}"
    finally:
        monkeypatch.undo()
        _restore_and_cleanup(root)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX execute bit semantics")
def test_upgrade_rehearsal_rmtree_preserves_dir_exec_bit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "sandbox"
    sub, _ = _make_readonly_tree(root)
    try:
        _patch_rmtree_trigger_retry(monkeypatch, sub)
        with pytest.raises(PermissionError):
            upgrade_rehearsal._rmtree_sandbox(root)
        mode = stat.S_IMODE(os.stat(sub).st_mode)
        assert mode & stat.S_IEXEC, f"directory lost owner +x: {oct(mode)}"
        assert mode & stat.S_IWRITE, f"directory missing owner +w: {oct(mode)}"
    finally:
        monkeypatch.undo()
        _restore_and_cleanup(root)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX execute bit semantics")
def test_rmtree_helpers_remove_readonly_trees(tmp_path: Path) -> None:
    t1 = tmp_path / "lease"
    _make_readonly_tree(t1)
    worktree_lease.rmtree_with_nfs_retry(t1, max_attempts=2)
    assert not t1.exists()

    t2 = tmp_path / "baseline"
    _make_readonly_tree(t2)
    runner_shared.remove_suite_baseline_checkout(
        tmp_path, t2, run_git=lambda _args: None
    )
    assert not t2.exists()

    t3 = tmp_path / "sandbox"
    t3_sub = t3 / "sub"
    t3_sub.mkdir(parents=True)
    t3_file = t3_sub / "obj"
    t3_file.write_text("data", encoding="utf-8")
    os.chmod(t3_file, stat.S_IREAD)
    upgrade_rehearsal._rmtree_sandbox(t3)
    assert not t3.exists()
