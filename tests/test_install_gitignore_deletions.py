"""Behavioral regression tests for legacy per-lane `.gitignore` removal in `aw install` (75buc-tex18).

Backlog `86xok-kab66`: `aw install` deleted tracked `.aw/records/{prompts,comms}/.gitignore` files
without staging, committing, or reporting the deletion, leaving the target repository dirty. These
tests drive the real installer against temporary git repositories and assert on the working tree,
the git index, the commit the installer makes, and the text the installer prints.
"""

from __future__ import annotations

import builtins
import contextlib
import io
import subprocess
from pathlib import Path
from typing import Sequence
from unittest import mock

import pytest

from agent_workflows import cli, engine
from tests.repo_template import copy_installed_template_repo
from tests.support import init_repo

pytestmark = pytest.mark.core

_LANE_GITIGNORES = (".aw/records/prompts/.gitignore", ".aw/records/comms/.gitignore")

_SCRUB_ENV_KEYS = (
    "AW_NONINTERACTIVE",
    "AW_RUNNER",
    "AW_RUN_ID",
    "AW_ITEM_ID6",
    "AW_EXECUTION_ROLE",
    "AW_AGENT_MODEL",
    "AW_CONFIG_DIR",
    "GIT_AUTHOR_NAME",
    "GIT_AUTHOR_EMAIL",
    "GIT_COMMITTER_NAME",
    "GIT_COMMITTER_EMAIL",
    "CI",
)


@pytest.fixture(autouse=True)
def _isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home"
    (home / ".aw").mkdir(parents=True)
    (home / ".config").mkdir(parents=True)
    for key in _SCRUB_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home / ".config"))
    monkeypatch.setenv("AW_HOME", str(home / ".aw"))
    monkeypatch.setenv("AW_NO_REEXEC", "1")
    monkeypatch.setenv("NO_COLOR", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(home / "gitconfig-empty"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def _configure_identity(repo: Path) -> None:
    _git(repo, "config", "--local", "user.name", "Test User")
    _git(repo, "config", "--local", "user.email", "test@example.com")
    _git(repo, "config", "--local", "commit.gpgsign", "false")


def _seed_lane_gitignores(repo: Path, *, commit: bool = True) -> None:
    for rel in _LANE_GITIGNORES:
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("local/\n", encoding="utf-8")
    if commit:
        _git(repo, "add", "--", *_LANE_GITIGNORES)
        _git(repo, "commit", "-q", "-m", "seed legacy per-lane gitignores")


def _fresh_repo(tmp_path: Path) -> Path:
    """A git repository that carries the tracked per-lane files and no `untracked/` lanes."""
    repo = init_repo(tmp_path / "fresh")
    _configure_identity(repo)
    (repo / "README.md").write_text("hello\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-q", "-m", "init")
    _seed_lane_gitignores(repo)
    assert not (repo / ".aw/records/prompts/untracked").exists()
    return repo


def _installed_repo(tmp_path: Path) -> Path:
    """An already-installed, clean repository (its `untracked/` lanes already exist on disk)."""
    repo = copy_installed_template_repo(tmp_path / "installed")
    _configure_identity(repo)
    assert (repo / ".aw/records/prompts/untracked").is_dir()
    assert _git(repo, "status", "--porcelain") == ""
    return repo


def _install(repo: Path, *extra: str) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = cli.main(
            ["install", str(repo), "--preset", "private-target", "--no-interactive"]
            + list(extra)
        )
    return code, buf.getvalue()


def _install_declining_commit(repo: Path, *extra: str) -> tuple[int, str, list[str]]:
    """Run an attended install that accepts every prompt except the commit offer."""
    prompts: list[str] = []

    def _answer(prompt: str = "") -> str:
        prompts.append(prompt)
        if "commit these changes" in prompt or "Unstage" in prompt:
            return "n"
        if "shell completion" in prompt:
            return "n"
        return ""

    buf = io.StringIO()
    with (
        contextlib.redirect_stdout(buf),
        mock.patch("agent_workflows.term.is_interactive", return_value=True),
        mock.patch.object(cli, "_is_attended_stdin", return_value=True),
        mock.patch.object(builtins, "input", _answer),
    ):
        code = cli.main(
            ["install", str(repo), "--preset", "private-target"] + list(extra)
        )
    return code, buf.getvalue(), prompts


def _section(out: str, header: str) -> list[str]:
    """Lines printed under `header` up to the next blank line."""
    lines = out.splitlines()
    start = lines.index(header) + 1
    body: list[str] = []
    for line in lines[start:]:
        if not line.strip():
            break
        body.append(line.strip())
    return body


def _assert_names_both(lines: Sequence[str]) -> None:
    for rel in _LANE_GITIGNORES:
        assert f"[removed  ] {rel}" in lines, lines


@pytest.mark.parametrize("fixture", ["fresh", "installed"])
def test_commit_enabled_install_commits_lane_gitignore_deletions(
    tmp_path: Path, fixture: str
) -> None:
    if fixture == "fresh":
        repo = _fresh_repo(tmp_path)
    else:
        repo = _installed_repo(tmp_path)
        _seed_lane_gitignores(repo)

    code, out = _install(repo, "-y")

    assert code == 0, out
    for rel in _LANE_GITIGNORES:
        assert not (repo / rel).exists()
    head_changes = _git(repo, "show", "--name-status", "--format=", "HEAD").splitlines()
    for rel in _LANE_GITIGNORES:
        assert f"D\t{rel}" in head_changes
    _assert_names_both(_section(out, "Pruned (stale framework files):"))
    _assert_names_both(_section(out, "Ready to commit framework sync changes:"))
    assert _git(repo, "status", "--porcelain") == ""


@pytest.mark.parametrize("extra", [(), ("--no-prune",)], ids=["prune", "no-prune"])
def test_declined_commit_stages_and_reports_lane_gitignore_deletions(
    tmp_path: Path, extra: tuple[str, ...]
) -> None:
    repo = _installed_repo(tmp_path)
    _seed_lane_gitignores(repo)
    head_before = _git(repo, "rev-parse", "HEAD")

    code, out, prompts = _install_declining_commit(repo, *extra)

    assert code == 0, out
    assert any("commit these changes" in p for p in prompts)
    assert _git(repo, "rev-parse", "HEAD") == head_before
    for rel in _LANE_GITIGNORES:
        assert not (repo / rel).exists()
    header = (
        "Removed (legacy per-lane .gitignore):"
        if extra
        else "Pruned (stale framework files):"
    )
    if extra:
        assert "Pruned: disabled by --no-prune" in out
    _assert_names_both(_section(out, header))
    _assert_names_both(_section(out, "Ready to commit framework sync changes:"))
    assert "Changes are STAGED but NOT committed." in out
    status = _git(repo, "status", "--porcelain").splitlines()
    for rel in _LANE_GITIGNORES:
        assert f"D  {rel}" in status


def test_summary_names_removed_lane_gitignores_without_git(tmp_path: Path) -> None:
    target = tmp_path / "plain"
    _seed_lane_gitignores(target, commit=False)

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = engine.main(["--repo", str(target), "--no-color"])
    out = buf.getvalue()

    assert code == 0, out
    assert "Git: not a git repo; filesystem only" in out
    for rel in _LANE_GITIGNORES:
        assert not (target / rel).exists()
    _assert_names_both(_section(out, "Pruned (stale framework files):"))


def test_rerun_after_migration_makes_no_commit_and_leaves_tree_clean(
    tmp_path: Path,
) -> None:
    repo = _fresh_repo(tmp_path)
    code, out = _install(repo, "-y")
    assert code == 0, out
    head_after_first = _git(repo, "rev-parse", "HEAD")

    code, out = _install(repo, "-y")

    assert code == 0, out
    assert _git(repo, "rev-parse", "HEAD") == head_after_first
    assert _git(repo, "status", "--porcelain") == ""
    for rel in _LANE_GITIGNORES:
        assert f"[removed  ] {rel}" not in out


def test_migrate_dry_run_reports_without_mutating(tmp_path: Path) -> None:
    repo = _fresh_repo(tmp_path)
    (repo / ".aw/records/prompts/local").mkdir()
    (repo / ".aw/records/prompts/local/note.md").write_text("x\n", encoding="utf-8")
    dirs = {"prompts": ".aw/records/prompts", "comms": ".aw/records/comms"}

    removed: list[str] = []
    renamed = engine.migrate_local_lanes_to_untracked(
        repo, dirs, removed=removed, dry_run=True
    )

    assert sorted(removed) == sorted(_LANE_GITIGNORES)
    assert renamed == [".aw/records/prompts/untracked"]
    for rel in _LANE_GITIGNORES:
        assert (repo / rel).is_file()
    assert (repo / ".aw/records/prompts/local/note.md").is_file()
    assert not (repo / ".aw/records/prompts/untracked").exists()
    assert not (repo / ".aw/.gitignore").exists()

    removed_real: list[str] = []
    renamed_real = engine.migrate_local_lanes_to_untracked(
        repo, dirs, removed=removed_real
    )
    assert sorted(removed_real) == sorted(_LANE_GITIGNORES)
    assert renamed_real == [".aw/records/prompts/untracked"]
    for rel in _LANE_GITIGNORES:
        assert not (repo / rel).exists()
    assert (repo / ".aw/records/prompts/untracked/note.md").is_file()

    # Without the out-parameter the two-argument call keeps its original contract.
    assert engine.migrate_local_lanes_to_untracked(repo, dirs) == []


def test_install_dry_run_previews_lane_gitignore_removals(tmp_path: Path) -> None:
    repo = _installed_repo(tmp_path)
    _seed_lane_gitignores(repo)

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = engine.main(["--repo", str(repo), "--no-color", "--dry-run"])
    out = buf.getvalue()

    assert code == 0, out
    lines = _section(out, "Pruned (stale framework files):")
    for rel in _LANE_GITIGNORES:
        assert f"[removed  ] {rel} (dry-run)" in lines, lines
        assert (repo / rel).is_file()
    tracked = _git(repo, "ls-files", "--", *_LANE_GITIGNORES).splitlines()
    assert sorted(tracked) == sorted(_LANE_GITIGNORES)
    assert _git(repo, "status", "--porcelain") == ""

    code, cli_out = _install(repo, "--dry-run")
    assert code == 0, cli_out
    for rel in _LANE_GITIGNORES:
        assert (repo / rel).is_file()
    assert _git(repo, "status", "--porcelain") == ""


def test_untracked_stale_lane_gitignore_is_removed_without_commit_failure(
    tmp_path: Path,
) -> None:
    repo = _installed_repo(tmp_path)
    stale = repo / ".aw/records/prompts/.gitignore"
    stale.write_text("local/\n", encoding="utf-8")
    assert _git(repo, "ls-files", "--", ".aw/records/prompts/.gitignore") == ""

    code, out = _install(repo, "-y")

    assert code == 0, out
    assert not stale.exists()
    assert "[removed  ] .aw/records/prompts/.gitignore" in _section(
        out, "Pruned (stale framework files):"
    )
    assert "no changes added to commit" not in out
    assert _git(repo, "status", "--porcelain") == ""
