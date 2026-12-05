"""Behavioral tests for per-action --review-effort, worktree index.db seeding, and agy defaults."""

from __future__ import annotations

import sqlite3
import subprocess
from pathlib import Path
from unittest import mock

from agent_workflows import (
    partition,
    run_dispatch,
    runner_profiles,
    worktree_lease,
)
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd


def _git(repo: Path, *args: str) -> str:
    res = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=True,
    )
    return res.stdout.strip()


def _init_repo(tmp_path: Path, *, ignore_state: bool) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "user.email", "test@example.com")
    if ignore_state:
        (repo / ".gitignore").write_text(
            ".aw/state/\n.aw/worktrees/\n", encoding="utf-8"
        )
    else:
        (repo / ".gitignore").write_text(".aw/worktrees/\n", encoding="utf-8")
    (repo / "README.md").write_text("# demo\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init")
    return repo


class _FakeProc:
    def __init__(self) -> None:
        self.returncode = 0
        self.stdout = iter([])
        self.pid = 99999

    def poll(self) -> int:
        return 0

    def wait(self, timeout=None) -> int:
        return 0


def test_oc_review_effort_overrides_variant_only_on_review_turns(
    tmp_path: Path,
) -> None:
    """--review-effort changes --variant for review turns while keeping execute turns on --variant."""
    parser = oc_runipd.build_parser()
    start_args = parser.parse_args(
        ["start", "all", "--variant", "high", "--review-effort", "medium"]
    )
    assert start_args.variant == "high"
    assert start_args.review_effort == "medium"

    resume_args = parser.parse_args(["resume", "run-123", "--review-effort", "low"])
    assert resume_args.review_effort == "low"

    run_dir = tmp_path / "run"
    (run_dir / "sessions").mkdir(parents=True)
    (run_dir / "telemetry").mkdir(parents=True)
    plan_file = tmp_path / "demo.ipd.md"
    plan_file.write_text("# demo\n", encoding="utf-8")
    prompt_file = tmp_path / "prompt.md"
    prompt_file.write_text("review or execute", encoding="utf-8")

    state = {
        "run_id": "run-test",
        "repo": str(tmp_path),
        "runbook": str(prompt_file),
        "options": {
            "opencode": "opencode",
            "model": "uri/its_direct/pt3-claude-opus-5.5-1m-us",
            "variant": "high",
            "review_effort": "medium",
            "auto": True,
        },
    }

    captured_argvs: list[list[str]] = []

    def _fake_popen(argv, **kwargs):
        captured_argvs.append(list(argv))
        return _FakeProc()

    with (
        mock.patch(
            "agent_workflows.opencode_cli.adapt_run_argv", side_effect=lambda a: list(a)
        ),
        mock.patch("subprocess.Popen", side_effect=_fake_popen),
    ):
        oc_runipd.run_opencode(
            state,
            run_dir,
            {"id6": "abc123", "setid": "demo", "action": "review", "position": 1},
            plan_path=plan_file,
            prompt_path=prompt_file,
            attempt_no=1,
            fresh_session=True,
        )
        oc_runipd.run_opencode(
            state,
            run_dir,
            {"id6": "def456", "setid": "demo", "action": "execute", "position": 2},
            plan_path=plan_file,
            prompt_path=prompt_file,
            attempt_no=1,
            fresh_session=True,
        )

    launch_argvs = [a for a in captured_argvs if len(a) >= 2 and a[1] == "run"]
    assert len(launch_argvs) == 2
    rev_argv, exec_argv = launch_argvs
    assert "--variant" in rev_argv
    assert rev_argv[rev_argv.index("--variant") + 1] == "medium"
    assert "--variant" in exec_argv
    assert exec_argv[exec_argv.index("--variant") + 1] == "high"


def test_agy_review_effort_parser_and_argv_override(tmp_path: Path) -> None:
    """agy_runipd accepts --review-effort on start/resume and uses it only on review turns."""
    parser = agy_runipd.build_parser()
    start_args = parser.parse_args(
        ["start", "all", "--effort", "high", "--review-effort", "medium"]
    )
    assert start_args.effort == "high"
    assert start_args.review_effort == "medium"

    resume_args = parser.parse_args(["resume", "run-123", "--review-effort", "low"])
    assert resume_args.review_effort == "low"

    captured_argvs: list[list[str]] = []

    def _fake_popen(argv, **kwargs):
        captured_argvs.append(list(argv))
        return _FakeProc()

    run_dir = tmp_path / "run"
    (run_dir / "sessions").mkdir(parents=True)
    (run_dir / "telemetry").mkdir(parents=True)
    prompt_file = tmp_path / "prompt.md"
    prompt_file.write_text("review or execute", encoding="utf-8")

    state = {
        "run_id": "run-test",
        "repo": str(tmp_path),
        "options": {
            "agy_executable": "agy",
            "effort": "high",
            "review_effort": "medium",
            "dangerously_skip_permissions": True,
            "timeout": "10m",
        },
    }

    with (
        mock.patch.object(agy_runipd, "resolve_agy", return_value="agy"),
        mock.patch("subprocess.Popen", side_effect=_fake_popen),
    ):
        agy_runipd.run_agy_turn(
            state,
            run_dir,
            {"id6": "abc123", "setid": "demo", "action": "review", "position": 1},
            prompt_file,
            1,
            None,
            use_continue=False,
        )
        agy_runipd.run_agy_turn(
            state,
            run_dir,
            {"id6": "def456", "setid": "demo", "action": "execute", "position": 2},
            prompt_file,
            1,
            None,
            use_continue=False,
        )

    launch_argvs = [a for a in captured_argvs if "-p" in a]
    assert len(launch_argvs) == 2
    rev_argv, exec_argv = launch_argvs
    assert rev_argv[rev_argv.index("--effort") + 1] == "medium"
    assert exec_argv[exec_argv.index("--effort") + 1] == "high"


def test_worktree_allocation_seeds_gitignored_index_db_and_skips_unignored(
    tmp_path: Path,
) -> None:
    """allocate_worktree online-backups .aw/state/index.db when gitignored, never dirties unignored repos."""
    # 1. Gitignored .aw/state/: seeded cleanly and working tree stays clean.
    repo_ig = _init_repo(tmp_path / "ig", ignore_state=True)
    src_db = repo_ig / ".aw" / "state" / "index.db"
    src_db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(src_db))
    conn.execute("CREATE TABLE probe (k TEXT PRIMARY KEY, v TEXT)")
    conn.execute("INSERT INTO probe (k, v) VALUES ('seeded', 'yes')")
    conn.commit()
    conn.close()

    handle = worktree_lease.allocate_worktree(repo_ig, "lane-seed-ok")
    try:
        wt_db = handle.path / ".aw" / "state" / "index.db"
        assert (
            wt_db.is_file()
        ), "expected .aw/state/index.db to be seeded in isolated worktree"
        wt_conn = sqlite3.connect(str(wt_db))
        rows = wt_conn.execute("SELECT k, v FROM probe").fetchall()
        wt_conn.close()
        assert rows == [("seeded", "yes")]
        assert _git(handle.path, "status", "--porcelain") == ""
    finally:
        worktree_lease.teardown_worktree(repo_ig, handle, force=True)

    # 2. Unignored .aw/state/: skipped so worktree stays untracked-clean.
    repo_noig = _init_repo(tmp_path / "noig", ignore_state=False)
    src_db2 = repo_noig / ".aw" / "state" / "index.db"
    src_db2.parent.mkdir(parents=True, exist_ok=True)
    conn2 = sqlite3.connect(str(src_db2))
    conn2.execute("CREATE TABLE probe (k TEXT)")
    conn2.commit()
    conn2.close()

    handle2 = worktree_lease.allocate_worktree(repo_noig, "lane-seed-skip")
    try:
        assert not (handle2.path / ".aw" / "state" / "index.db").exists()
        assert _git(handle2.path, "status", "--porcelain") == ""
    finally:
        worktree_lease.teardown_worktree(repo_noig, handle2, force=True)


def test_partition_format_shard_supports_review_effort() -> None:
    cmd = partition.format_shard(
        "agy", ["pln001"], action="review", review_effort="medium"
    )
    assert cmd == "aw agy run --action review pln001 --review-effort medium"


def test_run_dispatch_defaults_to_agy_and_routes_agy_adapter() -> None:
    """aw run ipd defaults to agy when default_runner is unset and honors configured default_runner."""
    empty_cfg = runner_profiles.ProfileConfig()
    assert run_dispatch.resolve_default_runner(empty_cfg) == "agy"
    assert "agy" in run_dispatch.registered_runners()
    assert "oc" in run_dispatch.registered_runners()

    oc_cfg = runner_profiles.set_default_runner(empty_cfg, "oc")
    assert run_dispatch.resolve_default_runner(oc_cfg) == "oc"

    captured: list[list[str]] = []
    with (
        mock.patch.object(run_dispatch, "_load_config", return_value=empty_cfg),
        mock.patch(
            "agent_workflows.runners.agy.main",
            side_effect=lambda argv: (captured.append(list(argv)), 0)[1],
        ),
    ):
        rc = run_dispatch.dispatch("ipd", ["abc123", "--prepare-only"])

    assert rc == 0
    assert captured == [["abc123", "--prepare-only"]]
