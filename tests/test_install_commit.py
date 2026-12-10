"""Behavioral tests for aw install git commit pre-flight, identity recovery, --only isolation, and failure classification."""

from __future__ import annotations

import builtins
import contextlib
import io
import os
import stat
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple
from unittest import mock

import pytest

from agent_workflows import engine
from agent_workflows import install_commit as ic
from tests.support import REPO_ROOT

_SCRUB_ENV_KEYS: Tuple[str, ...] = (
    "GIT_AUTHOR_NAME",
    "GIT_AUTHOR_EMAIL",
    "GIT_COMMITTER_NAME",
    "GIT_COMMITTER_EMAIL",
    "GIT_CONFIG_COUNT",
    "GIT_CONFIG_GLOBAL",
    "GIT_CONFIG_SYSTEM",
    "GIT_CONFIG_NOSYSTEM",
    "CI",
    "AW_NONINTERACTIVE",
    "AW_AGENT_MODEL",
    "AW_RUNNER",
    "AW_RUN_ID",
    "AW_ITEM_ID6",
    "AW_EXECUTION_ROLE",
)


def _isolated_git_env(
    tmp_path: Path,
    *,
    global_config: Optional[Path] = None,
    extra: Optional[Dict[str, str]] = None,
) -> Dict[str, str]:
    """Build an isolated environment with clean HOME, empty system config, and controlled global config."""
    home_dir = tmp_path / "iso_home"
    xdg_config = home_dir / ".config"
    aw_home = home_dir / ".aw"
    home_dir.mkdir(parents=True, exist_ok=True)
    xdg_config.mkdir(parents=True, exist_ok=True)
    aw_home.mkdir(parents=True, exist_ok=True)

    env = dict(os.environ)
    for key in list(env):
        if (
            key in _SCRUB_ENV_KEYS
            or key.startswith("GIT_CONFIG_KEY_")
            or key.startswith("GIT_CONFIG_VALUE_")
        ):
            env.pop(key, None)

    env["HOME"] = str(home_dir)
    env["USERPROFILE"] = str(home_dir)
    env["XDG_CONFIG_HOME"] = str(xdg_config)
    env["AW_HOME"] = str(aw_home)
    env["GIT_CONFIG_GLOBAL"] = (
        str(global_config) if global_config is not None else os.devnull
    )
    env["GIT_CONFIG_SYSTEM"] = os.devnull
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["AW_NO_REEXEC"] = "1"
    env["PYTHONPATH"] = str(REPO_ROOT)
    if extra:
        env.update(extra)
    return env


def _apply_env(monkeypatch: pytest.MonkeyPatch, env: Dict[str, str]) -> None:
    """Apply an isolated environment dict to ``os.environ`` via monkeypatch."""
    for key in list(os.environ):
        if key not in env:
            monkeypatch.delenv(key, raising=False)
    for key, val in env.items():
        monkeypatch.setenv(key, val)


def _git(
    repo: Path,
    args: Sequence[str],
    *,
    env: Optional[Dict[str, str]] = None,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=check,
    )


def _init_repo(
    repo: Path,
    *,
    env: Dict[str, str],
    name: Optional[str] = "Jane Dev",
    email: Optional[str] = "jane@example.com",
    initial_commit: bool = True,
) -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, ["init", "-b", "main"], env=env)
    _git(repo, ["config", "--local", "commit.gpgsign", "false"], env=env)
    if name is not None:
        _git(repo, ["config", "--local", "user.name", name], env=env)
    if email is not None:
        _git(repo, ["config", "--local", "user.email", email], env=env)
    if initial_commit:
        (repo / "README.md").write_text("# Seed\n", encoding="utf-8")
        _git(repo, ["add", "README.md"], env=env)
        commit_env = dict(env)
        if name is None:
            commit_env["GIT_AUTHOR_NAME"] = "Seed Author"
            commit_env["GIT_COMMITTER_NAME"] = "Seed Author"
        if email is None:
            commit_env["GIT_AUTHOR_EMAIL"] = "seed@example.com"
            commit_env["GIT_COMMITTER_EMAIL"] = "seed@example.com"
        _git(repo, ["commit", "-m", "Initial commit"], env=commit_env)
    return repo


def _make_plan(repo: Path, *, yes: bool = False) -> engine.InstallPlan:
    return engine.InstallPlan(
        source_root=REPO_ROOT,
        repo_root=repo,
        dry_run=False,
        backup=False,
        prune=False,
        yes=yes,
        no_color=True,
    )


def _run_prompt_commit(
    plan: engine.InstallPlan,
    installed: List[str],
    *,
    pruned: Optional[List[str]] = None,
    use_git: bool = True,
    interactive: bool = False,
) -> Tuple[str, str]:
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    with (
        contextlib.redirect_stdout(out_buf),
        contextlib.redirect_stderr(err_buf),
        mock.patch("agent_workflows.term.is_interactive", return_value=interactive),
    ):
        engine.prompt_and_run_commit(
            plan=plan,
            installed=installed,
            pruned=pruned or [],
            agents_status={},
            backups_ignore_status="",
            use_git=use_git,
        )
    return out_buf.getvalue(), err_buf.getvalue()


def _commit_files(repo: Path, env: Dict[str, str], rev: str = "HEAD") -> List[str]:
    res = _git(
        repo,
        ["diff-tree", "--root", "--no-commit-id", "--name-only", "-r", rev],
        env=env,
    )
    return [line.strip() for line in res.stdout.splitlines() if line.strip()]


def _staged_files(repo: Path, env: Dict[str, str]) -> List[str]:
    res = _git(repo, ["diff", "--cached", "--name-only"], env=env)
    return [line.strip() for line in res.stdout.splitlines() if line.strip()]


def _fail_input(*args: object, **kwargs: object) -> str:
    raise AssertionError(f"input() must not be called; got args={args!r}")


# --------------------------------------------------------------------------------------
# Unit-level behavioral tests for agent_workflows/install_commit.py (V-01)
# --------------------------------------------------------------------------------------


def test_preflight_worktree_unborn_rename_and_identity_probes(tmp_path: Path) -> None:
    """Verify check_commit_preflight across non-git, unborn HEAD, renames, POSIX paths, worktree markers, and identity."""
    env = _isolated_git_env(tmp_path)

    # 1. Non-git directory
    plain_dir = tmp_path / "plain_dir"
    plain_dir.mkdir()
    pf_non_git = ic.check_commit_preflight(plain_dir, ["a.txt"], env=env)
    assert pf_non_git.is_git_worktree is False
    assert pf_non_git.in_progress_op is None

    # 2. Unborn HEAD with missing identity and unrelated staged path
    unborn = _init_repo(
        tmp_path / "unborn", env=env, name=None, email=None, initial_commit=False
    )
    (unborn / ".aw").mkdir(parents=True)
    (unborn / ".aw" / "inst.txt").write_text("installed\n", encoding="utf-8")
    (unborn / "unrelated.txt").write_text("user work\n", encoding="utf-8")
    _git(unborn, ["add", ".aw/inst.txt", "unrelated.txt"], env=env)

    pf_unborn = ic.check_commit_preflight(unborn, ["./.aw\\inst.txt"], env=env)
    assert pf_unborn.is_git_worktree is True
    assert pf_unborn.unborn_head is True
    assert pf_unborn.in_progress_op is None
    assert pf_unborn.unrelated_staged == ("unrelated.txt",)
    assert pf_unborn.identity_ok is False
    assert pf_unborn.missing_identity_keys == ("user.name", "user.email")

    # 3. Born HEAD with rename awareness and POSIX normalization (preserving .aw/)
    born = _init_repo(tmp_path / "born", env=env)
    (born / "old_name.txt").write_text("rename me\n", encoding="utf-8")
    _git(born, ["add", "old_name.txt"], env=env)
    _git(born, ["commit", "-m", "add old_name"], env=env)
    _git(born, ["mv", "old_name.txt", "new_name.txt"], env=env)
    (born / ".aw").mkdir(parents=True)
    (born / ".aw" / "manifest.json").write_text("{}\n", encoding="utf-8")
    _git(born, ["add", ".aw/manifest.json"], env=env)

    pf_born = ic.check_commit_preflight(born, ["./.aw/manifest.json"], env=env)
    assert pf_born.is_git_worktree is True
    assert pf_born.unborn_head is False
    assert pf_born.identity_ok is True
    assert pf_born.missing_identity_keys == ()
    assert pf_born.author_name == "Jane Dev"
    assert pf_born.author_email == "jane@example.com"
    assert set(pf_born.unrelated_staged) == {"old_name.txt", "new_name.txt"}
    assert ".aw/manifest.json" not in pf_born.unrelated_staged

    # 4. Linked worktree in-progress operation detection via --git-path
    wt_dir = tmp_path / "linked_wt"
    _git(born, ["worktree", "add", "-b", "wt-branch", str(wt_dir)], env=env)
    assert (wt_dir / ".git").is_file()
    for marker_name, expected_op, is_dir in (
        ("MERGE_HEAD", "merge", False),
        ("REBASE_HEAD", "rebase", False),
        ("rebase-merge", "rebase", True),
        ("rebase-apply", "rebase", True),
        ("CHERRY_PICK_HEAD", "cherry-pick", False),
    ):
        raw_marker = _git(
            wt_dir, ["rev-parse", "--git-path", marker_name], env=env
        ).stdout.strip()
        marker_path = (
            Path(raw_marker)
            if Path(raw_marker).is_absolute()
            else (wt_dir / raw_marker)
        )
        if is_dir:
            marker_path.mkdir(parents=True, exist_ok=True)
        else:
            marker_path.write_text("deadbeef\n", encoding="utf-8")
        try:
            pf_op = ic.check_commit_preflight(wt_dir, [], env=env)
            assert pf_op.in_progress_op == expected_op
            assert pf_op.in_progress_marker == marker_name
        finally:
            if is_dir:
                marker_path.rmdir()
            else:
                marker_path.unlink()

    # 5. Author env set without committer env still marks missing keys when config is absent
    no_cfg = _init_repo(
        tmp_path / "no_cfg", env=env, name=None, email=None, initial_commit=False
    )
    author_only_env = dict(env)
    author_only_env["GIT_AUTHOR_NAME"] = "Env Author"
    author_only_env["GIT_AUTHOR_EMAIL"] = "env@example.com"
    pf_partial = ic.check_commit_preflight(no_cfg, [], env=author_only_env)
    assert pf_partial.identity_ok is False
    assert pf_partial.missing_identity_keys == ("user.name", "user.email")

    # 6. Only user.email missing
    only_name = _init_repo(
        tmp_path / "only_name",
        env=env,
        name="Solo Name",
        email=None,
        initial_commit=False,
    )
    pf_only_name = ic.check_commit_preflight(only_name, [], env=env)
    assert pf_only_name.identity_ok is False
    assert pf_only_name.missing_identity_keys == ("user.email",)
    assert pf_only_name.author_name == "Solo Name"
    assert pf_only_name.author_email is None


def test_identity_helper_validation_config_and_formatting(tmp_path: Path) -> None:
    """Verify validate_identity_value, configure_git_identity, build_one_shot_identity_args, and formatters."""
    global_cfg = tmp_path / "custom_gitconfig"
    env = _isolated_git_env(tmp_path, global_config=global_cfg)
    repo = _init_repo(
        tmp_path / "repo", env=env, name=None, email=None, initial_commit=False
    )

    assert ic.validate_identity_value("  Ada Lovelace  ") == "Ada Lovelace"
    assert ic.validate_identity_value("") is None
    assert ic.validate_identity_value("   ") is None
    assert ic.validate_identity_value("Ada <ada@example.com>") is None
    assert ic.validate_identity_value("Ada\nInjected") is None
    assert ic.validate_identity_value("Ada\rInjected") is None
    assert ic.validate_identity_value("Ada\x00Null") is None

    # Leading-hyphen value must succeed via `--` separator in git config
    ok_local, err_local = ic.configure_git_identity(
        repo, scope="local", name="-LeadingDash", email="dash@example.com", env=env
    )
    assert ok_local is True, err_local
    assert (
        _git(repo, ["config", "--local", "--get", "user.name"], env=env).stdout.strip()
        == "-LeadingDash"
    )
    assert (
        _git(repo, ["config", "--local", "--get", "user.email"], env=env).stdout.strip()
        == "dash@example.com"
    )

    ok_global, err_global = ic.configure_git_identity(
        repo, scope="global", name="Global Dev", email="global@example.com", env=env
    )
    assert ok_global is True, err_global
    assert global_cfg.is_file()
    assert "Global Dev" in global_cfg.read_text(encoding="utf-8")

    with pytest.raises(ValueError):
        ic.configure_git_identity(
            repo, scope="system", name="X", email="x@y.com", env=env
        )

    # Failure when GIT_CONFIG_GLOBAL points to a directory
    bad_global_dir = tmp_path / "not_a_file_dir"
    bad_global_dir.mkdir()
    bad_env = _isolated_git_env(tmp_path, global_config=bad_global_dir)
    ok_bad, err_bad = ic.configure_git_identity(
        repo, scope="global", name="X", email="x@y.com", env=bad_env
    )
    assert ok_bad is False
    assert err_bad

    assert ic.build_one_shot_identity_args("Ada", "ada@example.com") == [
        "-c",
        "user.name=Ada",
        "-c",
        "user.email=ada@example.com",
    ]
    assert ic.build_one_shot_identity_args("Ada", None) == ["-c", "user.name=Ada"]
    assert ic.build_one_shot_identity_args(None, "") == []

    assert ic.quote_paths(["sample.txt", "dir with spaces/file's.txt"]) == (
        "sample.txt 'dir with spaces/file'\"'\"'s.txt'"
    )
    assert (
        ic.format_manual_commit_command(
            ["sample.txt"], message="sync agent-workflows", only=False
        )
        == 'git commit -m "sync agent-workflows" -- sample.txt'
    )
    assert (
        ic.format_manual_commit_command(["sample.txt"], only=True)
        == 'git commit --only -m "agent-workflows: sync via installer" -- sample.txt'
    )
    assert (
        ic.format_unstage_command(["a.txt", "b c.txt"])
        == "git reset -- a.txt 'b c.txt'"
    )
    assert ic.format_identity_config_commands(["user.email"]) == [
        'git config --local user.email "you@example.com"'
    ]
    assert ic.format_identity_config_commands(
        ["user.name", "user.email"], scope="--global"
    ) == [
        'git config --global user.name "Your Name"',
        'git config --global user.email "you@example.com"',
    ]


def test_classify_commit_failure_all_six_classes(tmp_path: Path) -> None:
    """Verify classify_commit_failure across all six failure classes including implicit hook detection."""
    env = _isolated_git_env(tmp_path)
    repo = _init_repo(tmp_path / "repo", env=env)
    wt = tmp_path / "wt"
    _git(repo, ["worktree", "add", "-b", "wt-cls", str(wt)], env=env)

    # 1. nothing_to_commit
    c_ntc = ic.classify_commit_failure(
        1, "On branch main\nnothing to commit, working tree clean\n", "", repo, env=env
    )
    assert c_ntc.kind == ic.FAIL_NOTHING_TO_COMMIT

    # 2. lockfile (in linked worktree, resolves actual git-path index.lock)
    c_lock = ic.classify_commit_failure(
        128, "", "fatal: Unable to create '.../index.lock': File exists.", wt, env=env
    )
    assert c_lock.kind == ic.FAIL_LOCKFILE
    assert any("index.lock" in step for step in c_lock.recovery_steps)
    assert any("no other git process" in step.lower() for step in c_lock.recovery_steps)

    # 3. identity
    c_ident = ic.classify_commit_failure(
        128,
        "",
        "Author identity unknown\n*** Please tell me who you are.",
        repo,
        env=env,
    )
    assert c_ident.kind == ic.FAIL_IDENTITY
    assert any("git config" in step for step in c_ident.recovery_steps)

    # 4. gpg
    c_gpg = ic.classify_commit_failure(
        128,
        "",
        "error: gpg failed to sign the data:\nfatal: failed to write commit object",
        repo,
        env=env,
    )
    assert c_gpg.kind == ic.FAIL_GPG
    assert any("commit.gpgsign=false" in step for step in c_gpg.recovery_steps)

    # 5a. hook via explicit marker
    c_hook_explicit = ic.classify_commit_failure(
        1,
        "",
        "ruff-format....Failed\n- hook id: ruff-format\n- files were modified by this hook",
        repo,
        env=env,
    )
    assert c_hook_explicit.kind == ic.FAIL_HOOK

    # 5b. hook via implicit rc==1 + executable hook in custom core.hooksPath (no fatal: line)
    custom_hooks = repo / "custom_hooks"
    custom_hooks.mkdir()
    hook_file = custom_hooks / "commit-msg"
    hook_file.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    if os.name != "nt":
        hook_file.chmod(hook_file.stat().st_mode | stat.S_IEXEC)
    _git(repo, ["config", "--local", "core.hooksPath", "custom_hooks"], env=env)
    c_hook_implicit = ic.classify_commit_failure(
        1, "", "Custom linter rejected style", repo, env=env
    )
    assert c_hook_implicit.kind == ic.FAIL_HOOK

    # 6. other (fallback preserves raw_output verbatim)
    c_other = ic.classify_commit_failure(
        128, "", "fatal: unexpected repository corruption xyz123", repo, env=env
    )
    assert c_other.kind == ic.FAIL_OTHER
    assert "unexpected repository corruption xyz123" in c_other.raw_output


def test_unstage_paths_born_unborn_and_chunked(tmp_path: Path) -> None:
    """Verify unstage_paths works on born/unborn HEAD, handles >500 paths in chunks, and preserves unrelated staged files."""
    env = _isolated_git_env(tmp_path)

    # Born HEAD with 505 installer paths + 1 unrelated staged path
    born = _init_repo(tmp_path / "born", env=env)
    (born / "unrelated.txt").write_text("keep staged\n", encoding="utf-8")
    _git(born, ["add", "unrelated.txt"], env=env)
    batch_dir = born / "inst_files"
    batch_dir.mkdir()
    inst_paths: List[str] = []
    for idx in range(505):
        rel = f"inst_files/f_{idx:03d}.txt"
        (born / rel).write_text(f"v{idx}\n", encoding="utf-8")
        inst_paths.append(rel)
    _git(born, ["add", "inst_files"], env=env)
    assert len(_staged_files(born, env)) == 506

    # Empty list is a safe no-op (must NOT invoke bare git reset)
    ok_empty, err_empty = ic.unstage_paths(born, [], env=env)
    assert ok_empty is True and err_empty == ""
    assert len(_staged_files(born, env)) == 506

    ok_born, err_born = ic.unstage_paths(born, inst_paths, env=env)
    assert ok_born is True, err_born
    assert _staged_files(born, env) == ["unrelated.txt"]

    # Unborn HEAD
    unborn = _init_repo(tmp_path / "unborn", env=env, initial_commit=False)
    (unborn / "unrelated.txt").write_text("keep\n", encoding="utf-8")
    (unborn / "inst.txt").write_text("drop\n", encoding="utf-8")
    _git(unborn, ["add", "unrelated.txt", "inst.txt"], env=env)
    ok_unborn, err_unborn = ic.unstage_paths(unborn, ["inst.txt"], env=env)
    assert ok_unborn is True, err_unborn
    assert _staged_files(unborn, env) == ["unrelated.txt"]


# --------------------------------------------------------------------------------------
# Scenario (a): Missing user.name and/or user.email
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("missing_mode", ["both", "email_only"])
@pytest.mark.parametrize("yes_flag", [True, False])
def test_scenario_a_missing_identity_noninteractive_prompt_and_run_commit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    missing_mode: str,
    yes_flag: bool,
) -> None:
    """Scenario (a) non-interactive: warns with exact missing key(s), prints commands, skips cleanly without prompting."""
    env = _isolated_git_env(tmp_path)
    _apply_env(monkeypatch, env)
    name = None if missing_mode == "both" else "Preset Name"
    repo = _init_repo(tmp_path / "repo", env=env, name=name, email=None)

    (repo / "aw_file.txt").write_text("installed\n", encoding="utf-8")
    _git(repo, ["add", "aw_file.txt"], env=env)
    head_before = _git(repo, ["rev-parse", "HEAD"], env=env).stdout.strip()

    monkeypatch.setattr(builtins, "input", _fail_input)
    plan = _make_plan(repo, yes=yes_flag)
    stdout, stderr = _run_prompt_commit(
        plan, ["aw_file.txt [install]"], interactive=False
    )

    assert _git(repo, ["rev-parse", "HEAD"], env=env).stdout.strip() == head_before
    assert "user.email" in stderr
    if missing_mode == "both":
        assert "user.name" in stderr
        assert 'git config --local user.name "Your Name"' in stdout
    else:
        assert "user.name" not in stderr
        assert "git config --local user.name" not in stdout
    assert 'git config --local user.email "you@example.com"' in stdout
    assert "git commit --only" in stdout
    assert "Author identity unknown" not in stdout + stderr
    assert "Error: git commit failed." not in stdout + stderr


@pytest.mark.parametrize("missing_mode", ["both", "email_only"])
def test_scenario_a_missing_identity_end_to_end_aw_install(
    tmp_path: Path, missing_mode: str
) -> None:
    """Scenario (a) end-to-end: `aw install . --preset private-target -y --no-interactive` exits 0 with clear warning."""
    env = _isolated_git_env(tmp_path)
    name = None if missing_mode == "both" else "Preset Name"
    repo = _init_repo(tmp_path / "repo", env=env, name=name, email=None)
    head_before = _git(repo, ["rev-parse", "HEAD"], env=env).stdout.strip()

    res = subprocess.run(
        [
            sys.executable,
            "-m",
            "agent_workflows",
            "install",
            ".",
            "--preset",
            "private-target",
            "-y",
            "--no-interactive",
        ],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert res.returncode == 0, f"stderr:\n{res.stderr}\nstdout:\n{res.stdout}"
    assert _git(repo, ["rev-parse", "HEAD"], env=env).stdout.strip() == head_before
    assert "user.email" in res.stderr
    if missing_mode == "both":
        assert "user.name" in res.stderr
    assert "git config --local" in res.stdout
    assert "git commit --only" in res.stdout
    assert "Author identity unknown" not in res.stdout + res.stderr
    assert "Error: git commit failed." not in res.stdout + res.stderr


def test_scenario_a_interactive_local_global_oneshot_and_skip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Scenario (a) interactive TTY menu: [1] --local, [2] --global, [3] one-shot -c, [4] skip/EOF/invalid."""
    # [1] --local (both missing)
    env1 = _isolated_git_env(tmp_path / "c1")
    _apply_env(monkeypatch, env1)
    repo1 = _init_repo(tmp_path / "c1" / "repo", env=env1, name=None, email=None)
    (repo1 / "a.txt").write_text("a\n", encoding="utf-8")
    _git(repo1, ["add", "a.txt"], env=env1)
    answers1 = iter(["1", "Local Dev", "local@example.com"])
    monkeypatch.setattr(builtins, "input", lambda _p="": next(answers1))
    out1, err1 = _run_prompt_commit(
        _make_plan(repo1, yes=False), ["a.txt [install]"], interactive=True
    )
    assert "Changes committed:" in out1, err1
    assert (
        _git(repo1, ["log", "-1", "--format=%an <%ae>"], env=env1).stdout.strip()
        == "Local Dev <local@example.com>"
    )
    assert (
        _git(
            repo1, ["config", "--local", "--get", "user.name"], env=env1
        ).stdout.strip()
        == "Local Dev"
    )
    assert (
        _git(
            repo1, ["config", "--local", "--get", "user.email"], env=env1
        ).stdout.strip()
        == "local@example.com"
    )

    # [1b] --local when only user.email is missing must not copy global user.name into --local
    gcfg1b = tmp_path / "c1b" / "gitconfig"
    env1b = _isolated_git_env(tmp_path / "c1b", global_config=gcfg1b)
    _apply_env(monkeypatch, env1b)
    subprocess.run(
        ["git", "config", "--global", "user.name", "Global Name Only"],
        env=env1b,
        check=True,
    )
    repo1b = _init_repo(tmp_path / "c1b" / "repo", env=env1b, name=None, email=None)
    (repo1b / "b.txt").write_text("b\n", encoding="utf-8")
    _git(repo1b, ["add", "b.txt"], env=env1b)
    answers1b = iter(["1", "onlyemail@example.com"])
    monkeypatch.setattr(builtins, "input", lambda _p="": next(answers1b))
    out1b, err1b = _run_prompt_commit(
        _make_plan(repo1b, yes=False), ["b.txt [install]"], interactive=True
    )
    assert "Changes committed:" in out1b, err1b
    assert (
        _git(
            repo1b, ["config", "--local", "--get", "user.name"], env=env1b, check=False
        ).returncode
        != 0
    )
    assert (
        _git(
            repo1b, ["config", "--local", "--get", "user.email"], env=env1b
        ).stdout.strip()
        == "onlyemail@example.com"
    )

    # [2] --global (writes only to isolated temp global config)
    gcfg2 = tmp_path / "c2" / "gitconfig"
    env2 = _isolated_git_env(tmp_path / "c2", global_config=gcfg2)
    _apply_env(monkeypatch, env2)
    repo2 = _init_repo(tmp_path / "c2" / "repo", env=env2, name=None, email=None)
    (repo2 / "g.txt").write_text("g\n", encoding="utf-8")
    _git(repo2, ["add", "g.txt"], env=env2)
    answers2 = iter(["2", "Global Dev", "global@example.com"])
    monkeypatch.setattr(builtins, "input", lambda _p="": next(answers2))
    out2, err2 = _run_prompt_commit(
        _make_plan(repo2, yes=False), ["g.txt [install]"], interactive=True
    )
    assert "Changes committed:" in out2, err2
    assert gcfg2.is_file()
    gcfg_text = gcfg2.read_text(encoding="utf-8")
    assert "Global Dev" in gcfg_text and "global@example.com" in gcfg_text
    assert (
        _git(repo2, ["log", "-1", "--format=%an <%ae>"], env=env2).stdout.strip()
        == "Global Dev <global@example.com>"
    )

    # [3] one-shot -c (neither local nor global config is written)
    gcfg3 = tmp_path / "c3" / "gitconfig"
    env3 = _isolated_git_env(tmp_path / "c3", global_config=gcfg3)
    _apply_env(monkeypatch, env3)
    repo3 = _init_repo(tmp_path / "c3" / "repo", env=env3, name=None, email=None)
    (repo3 / "o.txt").write_text("o\n", encoding="utf-8")
    _git(repo3, ["add", "o.txt"], env=env3)
    answers3 = iter(["3", "One Shot", "oneshot@example.com"])
    monkeypatch.setattr(builtins, "input", lambda _p="": next(answers3))
    out3, err3 = _run_prompt_commit(
        _make_plan(repo3, yes=False), ["o.txt [install]"], interactive=True
    )
    assert "Changes committed:" in out3, err3
    assert (
        _git(repo3, ["log", "-1", "--format=%an <%ae>"], env=env3).stdout.strip()
        == "One Shot <oneshot@example.com>"
    )
    assert (
        _git(
            repo3, ["config", "--local", "--get", "user.name"], env=env3, check=False
        ).returncode
        != 0
    )
    assert not gcfg3.exists()

    # [4] Skip, EOFError, and invalid non-blank value (contains `<`)
    env4 = _isolated_git_env(tmp_path / "c4")
    _apply_env(monkeypatch, env4)
    repo4 = _init_repo(tmp_path / "c4" / "repo", env=env4, name=None, email=None)
    (repo4 / "s.txt").write_text("s\n", encoding="utf-8")
    _git(repo4, ["add", "s.txt"], env=env4)
    head4 = _git(repo4, ["rev-parse", "HEAD"], env=env4).stdout.strip()

    # Explicit [4]
    monkeypatch.setattr(builtins, "input", lambda _p="": "4")
    out4, err4 = _run_prompt_commit(
        _make_plan(repo4, yes=False), ["s.txt [install]"], interactive=True
    )
    assert _git(repo4, ["rev-parse", "HEAD"], env=env4).stdout.strip() == head4
    assert "git config --local" in out4
    assert "git commit --only" in out4
    assert "git reset -- s.txt" in out4
    assert "Error: git commit failed." not in out4 + err4

    # EOFError at menu
    def _raise_eof(_p: str = "") -> str:
        raise EOFError

    monkeypatch.setattr(builtins, "input", _raise_eof)
    out4_eof, err4_eof = _run_prompt_commit(
        _make_plan(repo4, yes=False), ["s.txt [install]"], interactive=True
    )
    assert _git(repo4, ["rev-parse", "HEAD"], env=env4).stdout.strip() == head4
    assert "git commit --only" in out4_eof
    assert "Error: git commit failed." not in out4_eof + err4_eof

    # Invalid non-blank name containing `<`
    answers4_bad = iter(["1", "Bad <Name>"])
    monkeypatch.setattr(builtins, "input", lambda _p="": next(answers4_bad))
    out4_bad, err4_bad = _run_prompt_commit(
        _make_plan(repo4, yes=False), ["s.txt [install]"], interactive=True
    )
    assert _git(repo4, ["rev-parse", "HEAD"], env=env4).stdout.strip() == head4
    assert "Invalid git user.name" in err4_bad
    assert "git commit --only" in out4_bad
    assert "Error: git commit failed." not in out4_bad + err4_bad


# --------------------------------------------------------------------------------------
# Scenario (b): Pre-existing unrelated staged files (born & unborn HEAD)
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "initial_commit", [True, False], ids=["born_head", "unborn_head"]
)
def test_scenario_b_unrelated_staged_isolated_via_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, initial_commit: bool
) -> None:
    """Scenario (b): pre-existing unrelated staged files stay staged and are excluded from installer commit."""
    env = _isolated_git_env(tmp_path)
    _apply_env(monkeypatch, env)
    repo = _init_repo(tmp_path / "repo", env=env, initial_commit=initial_commit)

    # Pre-existing unrelated staged files (6 to verify sample truncation `(+1 more)`)
    unrelated_names = [f"unrelated_feature_{i}.txt" for i in range(6)]
    for fname in unrelated_names:
        (repo / fname).write_text(f"feature {fname}\n", encoding="utf-8")
    _git(repo, ["add", *unrelated_names], env=env)

    # Installer-managed file
    (repo / ".aw").mkdir(parents=True)
    (repo / ".aw" / "installed.txt").write_text("from aw\n", encoding="utf-8")
    _git(repo, ["add", ".aw/installed.txt"], env=env)

    out, err = _run_prompt_commit(
        _make_plan(repo, yes=True), [".aw/installed.txt [install]"], interactive=False
    )
    assert "Changes committed:" in out, err
    assert "6 unrelated staged file(s)" in out
    assert "(+1 more)" in out
    assert "git commit --only" in out

    committed = _commit_files(repo, env)
    assert committed == [".aw/installed.txt"]
    for fname in unrelated_names:
        assert fname not in committed

    remaining_staged = _staged_files(repo, env)
    assert sorted(remaining_staged) == sorted(unrelated_names)


def test_scenario_b_decline_with_unrelated_staged_emits_only_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When declining commit with unrelated staged files present, manual command includes --only."""
    env = _isolated_git_env(tmp_path)
    _apply_env(monkeypatch, env)
    repo = _init_repo(tmp_path / "repo", env=env, initial_commit=False)

    (repo / "unrelated_feature.txt").write_text("wip\n", encoding="utf-8")
    (repo / "inst.txt").write_text("aw\n", encoding="utf-8")
    _git(repo, ["add", "unrelated_feature.txt", "inst.txt"], env=env)

    out, _err = _run_prompt_commit(
        _make_plan(repo, yes=False), ["inst.txt [install]"], interactive=False
    )
    assert "Changes are STAGED but NOT committed." in out
    assert 'git commit --only -m "sync agent-workflows" -- inst.txt' in out


# --------------------------------------------------------------------------------------
# Scenario (c): Failing pre-commit and commit-msg hooks + safe path-scoped unstage
# --------------------------------------------------------------------------------------


@pytest.mark.skipif(os.name == "nt", reason="POSIX shell hook script test")
@pytest.mark.parametrize("hook_name", ["pre-commit", "commit-msg"])
def test_scenario_c_failing_hook_classification_and_safe_unstage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, hook_name: str
) -> None:
    """Scenario (c): failing hook prints classified output and supports interactive safe unstage / decline / non-interactive."""
    env = _isolated_git_env(tmp_path)
    _apply_env(monkeypatch, env)
    repo = _init_repo(tmp_path / "repo", env=env)

    hook_path = repo / ".git" / "hooks" / hook_name
    hook_path.write_text(
        f"#!/bin/sh\necho 'CUSTOM_HOOK_BLOCKER ({hook_name}): lint failed' >&2\nexit 1\n",
        encoding="utf-8",
    )
    hook_path.chmod(hook_path.stat().st_mode | stat.S_IEXEC)

    (repo / "unrelated.txt").write_text("keep me staged\n", encoding="utf-8")
    (repo / "aw_inst.txt").write_text("installed\n", encoding="utf-8")
    _git(repo, ["add", "unrelated.txt", "aw_inst.txt"], env=env)

    # 1. Non-interactive (`yes=True`): never prompts, prints classified hook error, retry + reset commands
    monkeypatch.setattr(builtins, "input", _fail_input)
    out_ni, err_ni = _run_prompt_commit(
        _make_plan(repo, yes=True), ["aw_inst.txt [install]"], interactive=False
    )
    assert f"CUSTOM_HOOK_BLOCKER ({hook_name})" in err_ni
    assert "hook" in err_ni.lower()
    assert "Error: git commit failed." not in out_ni + err_ni
    assert "git commit --only" in out_ni
    assert "git reset -- aw_inst.txt" in out_ni
    assert sorted(_staged_files(repo, env)) == ["aw_inst.txt", "unrelated.txt"]

    # 2. Interactive decline unstage (`y` to commit, `n` to unstage): installer files remain staged
    answers_keep = iter(["y", "n"])
    monkeypatch.setattr(builtins, "input", lambda _p="": next(answers_keep))
    out_keep, err_keep = _run_prompt_commit(
        _make_plan(repo, yes=False), ["aw_inst.txt [install]"], interactive=True
    )
    assert f"CUSTOM_HOOK_BLOCKER ({hook_name})" in err_keep
    assert "remain staged" in out_keep.lower()
    assert sorted(_staged_files(repo, env)) == ["aw_inst.txt", "unrelated.txt"]

    # 3. Interactive safe unstage (`y` to commit, `y` to unstage): unstages ONLY aw_inst.txt, preserves unrelated.txt
    answers_unstage = iter(["y", "y"])
    monkeypatch.setattr(builtins, "input", lambda _p="": next(answers_unstage))
    out_unstage, err_unstage = _run_prompt_commit(
        _make_plan(repo, yes=False), ["aw_inst.txt [install]"], interactive=True
    )
    assert f"CUSTOM_HOOK_BLOCKER ({hook_name})" in err_unstage
    assert "Unstaged 1 installer file(s)." in out_unstage
    assert "Preserved 1 unrelated staged file(s)." in out_unstage
    assert "git add -- aw_inst.txt && git commit --only" in out_unstage
    assert _staged_files(repo, env) == ["unrelated.txt"]


# --------------------------------------------------------------------------------------
# Scenario (d): Happy-path end-to-end aw install commit
# --------------------------------------------------------------------------------------


def test_scenario_d_happy_path_end_to_end_aw_install_commit(tmp_path: Path) -> None:
    """Scenario (d): end-to-end aw install commits ONLY aw-managed paths and leaves unrelated modified/untracked files untouched."""
    env = _isolated_git_env(tmp_path)
    repo = _init_repo(tmp_path / "repo", env=env)

    # Add a tracked file, commit it, then modify it without staging
    (repo / "app.py").write_text("print('v1')\n", encoding="utf-8")
    _git(repo, ["add", "app.py"], env=env)
    _git(repo, ["commit", "-m", "add app.py"], env=env)
    (repo / "app.py").write_text("print('v2 local edit')\n", encoding="utf-8")

    # Add an unrelated untracked file
    (repo / "scratch.txt").write_text("local notes\n", encoding="utf-8")

    res = subprocess.run(
        [
            sys.executable,
            "-m",
            "agent_workflows",
            "install",
            ".",
            "--preset",
            "private-target",
            "-y",
            "--no-interactive",
        ],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert res.returncode == 0, f"stderr:\n{res.stderr}\nstdout:\n{res.stdout}"

    head_sha = _git(repo, ["rev-parse", "--short", "HEAD"], env=env).stdout.strip()
    assert f"Changes committed: {head_sha}" in res.stdout

    committed = _commit_files(repo, env)
    assert committed, "expected aw-managed paths in HEAD commit"
    assert "app.py" not in committed
    assert "scratch.txt" not in committed
    assert all(
        p.startswith(
            (
                ".aw/",
                ".agents/",
                ".claude/",
                ".opencode/",
                ".github/workflows/secret-scan.yml",
                ".gitleaksignore",
                "AGENTS.md",
                ".gitignore",
            )
        )
        for p in committed
    ), f"unexpected paths in installer commit: {committed}"

    assert (repo / "app.py").read_text(encoding="utf-8") == "print('v2 local edit')\n"
    assert (repo / "scratch.txt").read_text(encoding="utf-8") == "local notes\n"
    porcelain = _git(repo, ["status", "--porcelain"], env=env).stdout.splitlines()
    assert " M app.py" in porcelain
    assert "?? scratch.txt" in porcelain


# --------------------------------------------------------------------------------------
# Pre-flight blockers & remaining failure classes through prompt_and_run_commit
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("marker_name", "expected_op", "is_dir", "use_worktree"),
    [
        ("MERGE_HEAD", "merge", False, False),
        ("REBASE_HEAD", "rebase", False, False),
        ("rebase-merge", "rebase", True, False),
        ("rebase-apply", "rebase", True, False),
        ("CHERRY_PICK_HEAD", "cherry-pick", False, False),
        ("MERGE_HEAD", "merge", False, True),
    ],
)
def test_preflight_in_progress_ops_skip_commit_and_offer_unstage(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    marker_name: str,
    expected_op: str,
    is_dir: bool,
    use_worktree: bool,
) -> None:
    """Mid-merge/rebase/cherry-pick (including linked worktree) skip git commit and offer safe unstage."""
    env = _isolated_git_env(tmp_path)
    _apply_env(monkeypatch, env)
    base_repo = _init_repo(tmp_path / "repo", env=env)
    target = base_repo
    if use_worktree:
        target = tmp_path / "linked_wt"
        _git(base_repo, ["worktree", "add", "-b", "wt-op", str(target)], env=env)

    (target / "unrelated.txt").write_text("wip\n", encoding="utf-8")
    (target / "inst.txt").write_text("aw\n", encoding="utf-8")
    _git(target, ["add", "unrelated.txt", "inst.txt"], env=env)
    head_before = _git(target, ["rev-parse", "HEAD"], env=env).stdout.strip()

    raw_marker = _git(
        target, ["rev-parse", "--git-path", marker_name], env=env
    ).stdout.strip()
    marker_path = (
        Path(raw_marker) if Path(raw_marker).is_absolute() else (target / raw_marker)
    )
    if is_dir:
        marker_path.mkdir(parents=True, exist_ok=True)
    else:
        marker_path.write_text(f"{head_before}\n", encoding="utf-8")

    try:
        monkeypatch.setattr(builtins, "input", lambda _p="": "y")
        out, err = _run_prompt_commit(
            _make_plan(target, yes=False), ["inst.txt [install]"], interactive=True
        )
    finally:
        if is_dir:
            marker_path.rmdir()
        else:
            marker_path.unlink()

    assert _git(target, ["rev-parse", "HEAD"], env=env).stdout.strip() == head_before
    assert expected_op in err
    assert marker_name in err
    assert "git reset -- inst.txt" in out
    assert "git commit --only" in out
    assert _staged_files(target, env) == ["unrelated.txt"]


def test_non_git_target_skips_cleanly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Passing a non-git directory with use_git=True skips cleanly without crashing."""
    env = _isolated_git_env(tmp_path)
    _apply_env(monkeypatch, env)
    non_git = tmp_path / "not_a_repo"
    non_git.mkdir()
    (non_git / "inst.txt").write_text("aw\n", encoding="utf-8")

    out, err = _run_prompt_commit(
        _make_plan(non_git, yes=True), ["inst.txt [install]"], interactive=False
    )
    assert "not a valid git working tree" in out.lower()
    assert err == ""


def test_unborn_head_happy_path_commit_and_decline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Unborn HEAD without unrelated staged files supports both clean decline and happy-path commit."""
    env = _isolated_git_env(tmp_path)
    _apply_env(monkeypatch, env)
    repo = _init_repo(tmp_path / "unborn_clean", env=env, initial_commit=False)

    (repo / "sample.txt").write_text("hello unborn\n", encoding="utf-8")
    _git(repo, ["add", "sample.txt"], env=env)

    # Decline path without unrelated staged files preserves exact backward-compatible manual command
    out_dec, err_dec = _run_prompt_commit(
        _make_plan(repo, yes=False), ["sample.txt [install]"], interactive=False
    )
    assert err_dec == ""
    assert "Changes are STAGED but NOT committed." in out_dec
    assert 'git commit -m "sync agent-workflows" -- sample.txt' in out_dec
    assert (
        _git(
            repo, ["rev-parse", "--verify", "--quiet", "HEAD"], env=env, check=False
        ).returncode
        != 0
    )

    # Happy-path commit on unborn HEAD creates the root commit cleanly
    out_ok, err_ok = _run_prompt_commit(
        _make_plan(repo, yes=True), ["sample.txt [install]"], interactive=False
    )
    assert err_ok == ""
    head_sha = _git(repo, ["rev-parse", "--short", "HEAD"], env=env).stdout.strip()
    assert f"Changes committed: {head_sha}" in out_ok
    assert _commit_files(repo, env) == ["sample.txt"]


def test_gpg_failure_lockfile_conflict_and_nothing_to_commit_in_engine(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify GPG signing failure, index.lock conflict (with unstage failure handling), and nothing-to-commit."""
    # 1. GPG signing failure
    env_gpg = _isolated_git_env(tmp_path / "gpg")
    _apply_env(monkeypatch, env_gpg)
    repo_gpg = _init_repo(tmp_path / "gpg" / "repo", env=env_gpg)
    failing_gpg = (
        tmp_path / "gpg" / ("fail_gpg.cmd" if os.name == "nt" else "fail_gpg.sh")
    )
    if os.name == "nt":
        failing_gpg.write_text(
            "@echo off\necho gpg: signing failed: No pinentry 1>&2\nexit /b 2\n",
            encoding="utf-8",
        )
    else:
        failing_gpg.write_text(
            "#!/bin/sh\necho 'gpg: signing failed: No pinentry' >&2\nexit 2\n",
            encoding="utf-8",
        )
        failing_gpg.chmod(failing_gpg.stat().st_mode | stat.S_IEXEC)
    _git(repo_gpg, ["config", "--local", "commit.gpgsign", "true"], env=env_gpg)
    _git(repo_gpg, ["config", "--local", "gpg.program", str(failing_gpg)], env=env_gpg)
    (repo_gpg / "signed.txt").write_text("sign me\n", encoding="utf-8")
    _git(repo_gpg, ["add", "signed.txt"], env=env_gpg)

    out_gpg, err_gpg = _run_prompt_commit(
        _make_plan(repo_gpg, yes=True), ["signed.txt [install]"], interactive=False
    )
    assert "gpg" in err_gpg.lower()
    assert "commit.gpgsign=false" in out_gpg
    assert "Error: git commit failed." not in out_gpg + err_gpg

    # 2. Index lockfile conflict + interactive unstage failure handling
    env_lock = _isolated_git_env(tmp_path / "lock")
    _apply_env(monkeypatch, env_lock)
    repo_lock = _init_repo(tmp_path / "lock" / "repo", env=env_lock)
    (repo_lock / "locked.txt").write_text("locked\n", encoding="utf-8")
    _git(repo_lock, ["add", "locked.txt"], env=env_lock)
    lock_file = repo_lock / ".git" / "index.lock"
    lock_file.write_text("", encoding="utf-8")
    try:
        answers_lock = iter(["y", "y"])
        monkeypatch.setattr(builtins, "input", lambda _p="": next(answers_lock))
        out_lock, err_lock = _run_prompt_commit(
            _make_plan(repo_lock, yes=False), ["locked.txt [install]"], interactive=True
        )
    finally:
        lock_file.unlink(missing_ok=True)
    assert "locked" in err_lock.lower()
    assert "index.lock" in out_lock
    assert "could not unstage installer files" in err_lock.lower()
    assert "Unstaged 1 installer file(s)." not in out_lock
    assert "git reset -- locked.txt" in out_lock

    # 3. Nothing-to-commit handling during commit subprocess
    env_ntc = _isolated_git_env(tmp_path / "ntc")
    _apply_env(monkeypatch, env_ntc)
    repo_ntc = _init_repo(tmp_path / "ntc" / "repo", env=env_ntc)
    (repo_ntc / "same.txt").write_text("v1\n", encoding="utf-8")
    _git(repo_ntc, ["add", "same.txt"], env=env_ntc)

    real_run = subprocess.run

    def _fake_nothing_to_commit(cmd, *args, **kwargs):
        if isinstance(cmd, list) and "commit" in cmd:
            return subprocess.CompletedProcess(
                cmd,
                1,
                stdout="On branch main\nnothing to commit, working tree clean\n",
                stderr="",
            )
        return real_run(cmd, *args, **kwargs)

    with mock.patch(
        "agent_workflows.engine.subprocess.run", side_effect=_fake_nothing_to_commit
    ):
        out_ntc, err_ntc = _run_prompt_commit(
            _make_plan(repo_ntc, yes=True), ["same.txt [install]"], interactive=False
        )
    assert "Nothing to commit" in out_ntc
    assert err_ntc == ""


def test_prompt_and_run_commit_stages_untracked_gitignore_and_preserves_rename_endpoints(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """prompt_and_run_commit stages untracked .aw/.gitignore and retains both git mv rename endpoints cleanly."""
    env = _isolated_git_env(tmp_path)
    _apply_env(monkeypatch, env)
    repo = _init_repo(tmp_path / "repo_rename", env=env)

    # Seed a tracked legacy plan and commit it cleanly.
    old_rel = ".agents/plans/pending/sample.ipd.md"
    new_rel = ".aw/records/plans/pending/sample.ipd.md"
    old_path = repo / old_rel
    old_path.parent.mkdir(parents=True, exist_ok=True)
    old_path.write_text(
        "# IPD: Sample Plan\n\nLine 1\nLine 2\nLine 3\nLine 4\nLine 5\n",
        encoding="utf-8",
    )
    _git(repo, ["add", old_rel], env=env)
    _git(repo, ["commit", "-m", "Seed legacy plan"], env=env)

    # Perform a staged git mv rename (like layout migration) and create an UNTRACKED .aw/.gitignore.
    (repo / new_rel).parent.mkdir(parents=True, exist_ok=True)
    _git(repo, ["mv", old_rel, new_rel], env=env)
    aw_gitignore = repo / ".aw" / ".gitignore"
    aw_gitignore.parent.mkdir(parents=True, exist_ok=True)
    aw_gitignore.write_text("state/\nworkflow-artifacts/\n", encoding="utf-8")

    # Also stage a normal installed file.
    (repo / "inst.txt").write_text("installed\n", encoding="utf-8")
    _git(repo, ["add", "inst.txt"], env=env)

    # Confirm .aw/.gitignore starts untracked (`??`) before prompt_and_run_commit runs.
    pre_status = _git(repo, ["status", "--porcelain"], env=env).stdout
    assert "?? .aw/.gitignore" in pre_status

    out_buf = io.StringIO()
    err_buf = io.StringIO()
    with (
        contextlib.redirect_stdout(out_buf),
        contextlib.redirect_stderr(err_buf),
        mock.patch("agent_workflows.term.is_interactive", return_value=False),
    ):
        engine.prompt_and_run_commit(
            plan=_make_plan(repo, yes=True),
            installed=["inst.txt [install]"],
            pruned=[],
            agents_status={},
            backups_ignore_status="",
            use_git=True,
            extra_commit_paths=[old_rel, new_rel],
        )

    out, err = out_buf.getvalue(), err_buf.getvalue()
    assert err == "", err
    assert "unrelated staged" not in out.lower(), out
    assert "Changes committed:" in out, out

    # Working tree and index must be completely clean.
    post_status = _git(repo, ["status", "--porcelain"], env=env).stdout
    assert post_status == "", post_status

    tracked = set(_git(repo, ["ls-files"], env=env).stdout.splitlines())
    assert ".aw/.gitignore" in tracked
    assert new_rel in tracked
    assert "inst.txt" in tracked
    assert old_rel not in tracked


def test_prompt_and_run_commit_skips_gitignored_untracked_path_without_failing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Gitignored untracked paths in files_to_commit are dropped cleanly without failing git commit --only or staging unrelated untracked files."""
    env = _isolated_git_env(tmp_path)
    _apply_env(monkeypatch, env)
    repo = _init_repo(tmp_path / "repo_ignored", env=env)

    (repo / ".gitignore").write_text("ignored_dir/\n", encoding="utf-8")
    _git(repo, ["add", ".gitignore"], env=env)
    _git(repo, ["commit", "-m", "Add gitignore"], env=env)

    # 1. Truly gitignored untracked file + normal installed file + unrelated untracked file.
    (repo / "ignored_dir").mkdir()
    (repo / "ignored_dir" / "secret.txt").write_text("ignore me\n", encoding="utf-8")
    (repo / "unrelated_untracked.txt").write_text("keep untracked\n", encoding="utf-8")
    (repo / "inst.txt").write_text("installed\n", encoding="utf-8")
    _git(repo, ["add", "inst.txt"], env=env)

    out_buf = io.StringIO()
    err_buf = io.StringIO()
    with (
        contextlib.redirect_stdout(out_buf),
        contextlib.redirect_stderr(err_buf),
        mock.patch("agent_workflows.term.is_interactive", return_value=False),
    ):
        engine.prompt_and_run_commit(
            plan=_make_plan(repo, yes=True),
            installed=["inst.txt [install]", "ignored_dir/secret.txt [install]"],
            pruned=[],
            agents_status={},
            backups_ignore_status="",
            use_git=True,
            extra_commit_paths=["ignored_dir/secret.txt"],
        )

    out, err = out_buf.getvalue(), err_buf.getvalue()
    assert err == "", err
    assert "Changes committed:" in out, out
    assert "did not match any file(s) known to git" not in (out + err)
    # Unrelated untracked file stays untouched and untracked.
    status_lines = _git(repo, ["status", "--porcelain"], env=env).stdout.splitlines()
    assert status_lines == ["?? unrelated_untracked.txt"], status_lines

    # 2. Untracked file reported as `??` whose git_add_optional returns False (gitignored at stage time).
    (repo / "stage_ignored.txt").write_text("ignored at stage\n", encoding="utf-8")
    (repo / "inst2.txt").write_text("installed 2\n", encoding="utf-8")
    _git(repo, ["add", "inst2.txt"], env=env)

    real_git_add_optional = engine.git_add_optional

    def _fake_git_add_optional(repo_root: Path, rel: str) -> bool:
        if rel == "stage_ignored.txt":
            return False
        return real_git_add_optional(repo_root, rel)

    out_buf2 = io.StringIO()
    err_buf2 = io.StringIO()
    with (
        contextlib.redirect_stdout(out_buf2),
        contextlib.redirect_stderr(err_buf2),
        mock.patch("agent_workflows.term.is_interactive", return_value=False),
        mock.patch.object(
            engine, "git_add_optional", side_effect=_fake_git_add_optional
        ),
    ):
        engine.prompt_and_run_commit(
            plan=_make_plan(repo, yes=True),
            installed=["inst2.txt [install]"],
            pruned=[],
            agents_status={},
            backups_ignore_status="",
            use_git=True,
            extra_commit_paths=["stage_ignored.txt"],
        )

    out2, err2 = out_buf2.getvalue(), err_buf2.getvalue()
    assert err2 == "", err2
    assert "Changes committed:" in out2, out2
    assert "did not match any file(s) known to git" not in (out2 + err2)
    tracked2 = set(_git(repo, ["ls-files"], env=env).stdout.splitlines())
    assert "inst2.txt" in tracked2
    assert "stage_ignored.txt" not in tracked2
