"""Behavioral tests for agent_workflows.install_more and `aw install more`."""

from __future__ import annotations

import contextlib
import io
import json
import os
import stat
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from agent_workflows import agent_schema, cli, command_surface, install_more
from agent_workflows import term as term_mod
from agent_workflows.result_types import OutputContext, OutputMode


def _run_cli(argv: list[str]) -> tuple[int, str, str]:
    """Invoke cli.main in-process and return (exit_code, stdout, stderr)."""
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
        rc = cli.main(argv)
    return rc, out_buf.getvalue(), err_buf.getvalue()


def _init_git_repo(repo: Path) -> None:
    """Create a minimal committed git repository for real `aw install` runs."""
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["git", "init", "-q"], cwd=str(repo), check=True, capture_output=True
    )
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"],
        cwd=str(repo),
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Test User"],
        cwd=str(repo),
        check=True,
        capture_output=True,
    )
    (repo / "README.md").write_text("# sample\n", encoding="utf-8")
    subprocess.run(
        ["git", "add", "README.md"], cwd=str(repo), check=True, capture_output=True
    )
    subprocess.run(
        ["git", "commit", "-q", "-m", "init"],
        cwd=str(repo),
        check=True,
        capture_output=True,
    )


def _assert_single_valid_agent_record(stdout: str, expected_exit: int) -> dict:
    """Assert stdout contains exactly one schema-valid aw.agent/v1 JSONL record."""
    lines = [line for line in stdout.splitlines() if line.strip()]
    assert len(lines) == 1, f"Expected 1 JSONL line, got {len(lines)}: {stdout!r}"
    rec = json.loads(lines[0])
    errors = agent_schema.validate_agent_record(rec)
    assert errors == [], f"Schema validation errors: {errors}; record={rec}"
    assert rec["exit"] == expected_exit
    assert "/home/" not in lines[0]
    assert "/Users/" not in lines[0]
    return rec


# ---------------------------------------------------------------------------
# (a) resolve_bin_dir, is_bin_dir_on_path, catalog validation, launcher render
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_resolve_bin_dir_precedence_and_non_directory_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    xdg_dir = tmp_path / "xdg-bin"
    custom_dir = tmp_path / "custom-bin"

    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.delenv("XDG_BIN_HOME", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: fake_home))

    # Default fallback: ~/.local/bin (not created on resolve)
    default_dir = install_more.resolve_bin_dir()
    assert default_dir == (fake_home / ".local" / "bin").resolve()
    assert not default_dir.exists()

    # $XDG_BIN_HOME beats default fallback
    monkeypatch.setenv("XDG_BIN_HOME", str(xdg_dir))
    assert install_more.resolve_bin_dir() == xdg_dir.resolve()
    assert not xdg_dir.exists()

    # Whitespace-only $XDG_BIN_HOME falls back to ~/.local/bin
    monkeypatch.setenv("XDG_BIN_HOME", "   ")
    assert install_more.resolve_bin_dir() == (fake_home / ".local" / "bin").resolve()

    # Explicit custom_dir beats $XDG_BIN_HOME
    monkeypatch.setenv("XDG_BIN_HOME", str(xdg_dir))
    assert install_more.resolve_bin_dir(custom_dir) == custom_dir.resolve()
    assert not custom_dir.exists()

    # Existing regular file is refused with InstallMoreError
    blocker_file = tmp_path / "not-a-dir"
    blocker_file.write_text("file\n", encoding="utf-8")
    with pytest.raises(install_more.InstallMoreError):
        install_more.resolve_bin_dir(blocker_file)


@pytest.mark.core
def test_is_bin_dir_on_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    bin_dir = tmp_path / "my-bin"
    bin_dir.mkdir()
    other_dir = tmp_path / "other"
    other_dir.mkdir()

    monkeypatch.setenv("PATH", str(other_dir))
    assert install_more.is_bin_dir_on_path(bin_dir) is False

    # Matches with trailing slash or relative segment after normalization
    monkeypatch.setenv("PATH", os.pathsep.join([str(other_dir), f"{bin_dir}{os.sep}."]))
    assert install_more.is_bin_dir_on_path(bin_dir) is True


_SAMPLE_EXTRAS: tuple[install_more.ExtraTool, ...] = (
    install_more.ExtraTool(
        name="aw-model-compare-demo",
        module="agent_workflows.model_compare",
        entrypoint="main",
        description="Sample companion tool A (model comparison CLI)",
    ),
    install_more.ExtraTool(
        name="aw-companion-alias",
        module="agent_workflows.model_compare",
        entrypoint="main",
        description="Sample companion tool B (alias)",
    ),
)


@pytest.mark.core
def test_extra_tool_validation_and_launcher_rendering() -> None:
    assert isinstance(install_more.MORE_EXTRAS, tuple)

    with pytest.raises(install_more.InstallMoreError):
        install_more.ExtraTool(
            "../escape", "agent_workflows.model_compare", "main", "x"
        )
    with pytest.raises(install_more.InstallMoreError):
        install_more.ExtraTool("a/b", "agent_workflows.model_compare", "main", "x")
    with pytest.raises(install_more.InstallMoreError):
        install_more.ExtraTool("ok", "agent-workflows.bad", "main", "x")
    with pytest.raises(install_more.InstallMoreError):
        install_more.ExtraTool("ok", "agent_workflows.model_compare", "not-valid", "x")

    custom = install_more.ExtraTool(
        name="custom-tool",
        module="pkg.submod",
        entrypoint="run_cli",
        description="Custom extra",
    )

    # Normal POSIX shebang
    posix_direct = install_more._render_launcher(
        custom, python_executable="/usr/bin/python3", platform="linux"
    )
    assert posix_direct.startswith("#!/usr/bin/python3\n")
    assert install_more.INSTALL_SENTINEL in posix_direct
    assert "from pkg.submod import run_cli" in posix_direct
    assert "raise SystemExit(run_cli())" in posix_direct

    # POSIX fallback for whitespace or >120-char interpreter path
    spaced_py = "/opt/my python dir/bin/python3"
    posix_spaced = install_more._render_launcher(
        custom, python_executable=spaced_py, platform="linux"
    )
    assert posix_spaced.startswith("#!/bin/sh\n")
    assert install_more.INSTALL_SENTINEL in posix_spaced
    assert "exec '/opt/my python dir/bin/python3' -c" in posix_spaced
    assert "from pkg.submod import run_cli" in posix_spaced

    long_py = "/" + "a" * 130 + "/python3"
    posix_long = install_more._render_launcher(
        custom, python_executable=long_py, platform="linux"
    )
    assert posix_long.startswith("#!/bin/sh\n")
    assert long_py in posix_long

    # Windows .cmd wrapper
    win_cmd = install_more._render_launcher(
        custom, python_executable=r"C:\Python311\python.exe", platform="win32"
    )
    assert win_cmd.startswith("@echo off\r\n")
    assert f"rem {install_more.INSTALL_SENTINEL}\r\n" in win_cmd
    assert '"C:\\Python311\\python.exe" -c' in win_cmd
    assert "from pkg.submod import run_cli" in win_cmd
    assert "%*" in win_cmd
    assert (
        install_more._launcher_path(Path("/tmp/bin"), "demo", platform="win32").name
        == "demo.cmd"
    )
    assert (
        install_more._launcher_path(Path("/tmp/bin"), "demo", platform="linux").name
        == "demo"
    )


# ---------------------------------------------------------------------------
# (b) Interactive ask-first confirmation and executable launcher execution
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_empty_catalog_exits_cleanly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bin_dir = tmp_path / "empty-catalog-bin"
    monkeypatch.setenv("XDG_BIN_HOME", str(bin_dir))
    monkeypatch.setattr(install_more, "MORE_EXTRAS", ())

    rc, stdout, _stderr = _run_cli(["install", "more", "--no-interactive"])
    assert rc == 0
    assert "quotamon" in stdout
    assert not bin_dir.exists()

    rc_j, stdout_j, _stderr_j = _run_cli(["install", "more", "--json"])
    assert rc_j == 0
    jdata = json.loads(stdout_j)
    assert jdata["outcome"] == "ok"
    assert jdata["results"] == []


def test_interactive_accept_installs_executable_launchers_and_decline_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(install_more, "MORE_EXTRAS", _SAMPLE_EXTRAS)
    bin_dir_decline = tmp_path / "bin-decline"
    monkeypatch.setenv("XDG_BIN_HOME", str(bin_dir_decline))
    monkeypatch.setattr(term_mod, "is_interactive", lambda *a, **kw: True)

    # Decline all extras -> directory is never created
    answers_no: Iterator[str] = iter(["n", ""])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(answers_no))
    rc, stdout, _stderr = _run_cli(["install", "more"])
    assert rc == 0
    assert not bin_dir_decline.exists()
    assert "Skipped aw-model-compare-demo" in stdout
    assert "Skipped aw-companion-alias" in stdout

    # Accept all extras -> executable sentinel-guarded launchers installed and runnable
    bin_dir_accept = tmp_path / "bin-accept"
    monkeypatch.setenv("XDG_BIN_HOME", str(bin_dir_accept))
    monkeypatch.setenv("PATH", "")  # trigger PATH guidance without editing dotfiles
    answers_yes: Iterator[str] = iter(["y", "yes"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(answers_yes))
    rc, stdout, _stderr = _run_cli(["install", "more"])
    assert rc == 0
    assert install_more.format_path_hint(bin_dir_accept) in stdout

    for tool_name, expected_prog in (
        ("aw-model-compare-demo", "aw-model-compare"),
        ("aw-companion-alias", "aw-model-compare"),
    ):
        launcher = install_more._launcher_path(bin_dir_accept, tool_name)
        assert launcher.is_file()
        content = launcher.read_text(encoding="utf-8")
        assert install_more.INSTALL_SENTINEL in content
        if sys.platform != "win32":
            assert bool(launcher.stat().st_mode & stat.S_IXUSR)

        # Execute the real generated launcher with --help
        run_env = os.environ.copy()
        repo_root = str(Path(__file__).resolve().parents[1])
        existing_pp = run_env.get("PYTHONPATH", "")
        run_env["PYTHONPATH"] = (
            f"{repo_root}{os.pathsep}{existing_pp}" if existing_pp else repo_root
        )
        proc = subprocess.run(
            [str(launcher), "--help"],
            capture_output=True,
            text=True,
            env=run_env,
            timeout=15,
            check=False,
        )
        assert proc.returncode == 0, f"{tool_name} --help failed: {proc.stderr}"
        assert expected_prog in proc.stdout


# ---------------------------------------------------------------------------
# (c) Non-interactive refusal, --yes, --dry-run, and exit-2 usage validation
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_non_interactive_refusal_yes_install_and_dry_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(install_more, "MORE_EXTRAS", _SAMPLE_EXTRAS)
    bin_dir = tmp_path / "bin-dir"
    monkeypatch.setenv("XDG_BIN_HOME", str(bin_dir))

    # --dry-run creates no directory or files and exits 0
    rc, stdout, _stderr = _run_cli(["install", "more", "--dry-run", "--no-interactive"])
    assert rc == 0
    assert not bin_dir.exists()
    assert "aw-model-compare-demo" in stdout
    assert "aw-companion-alias" in stdout
    assert "[DRY RUN]" in stdout

    # Non-interactive without --yes refuses all writes and exits 1 with --yes hint
    rc, stdout, _stderr = _run_cli(["install", "more", "--no-interactive"])
    assert rc == 1
    assert not bin_dir.exists()
    assert "--yes" in stdout

    # Non-interactive with --yes installs launchers cleanly
    rc, stdout, _stderr = _run_cli(["install", "more", "--yes", "--no-interactive"])
    assert rc == 0
    assert bin_dir.is_dir()
    for extra in install_more.MORE_EXTRAS:
        assert install_more.is_extra_installed(extra, bin_dir) is True
    assert install_more.has_uninstalled_extras(bin_dir) is False


@pytest.mark.core
@pytest.mark.parametrize(
    "argv",
    [
        ["install", "more", "all"],
        ["install", "more", "."],
        ["install", "more", "--migrate"],
        ["install", "more", "--source", "/tmp/src"],
        ["install", "more", "--completion", "bash"],
        ["install", "more", "--preset", "local-only"],
        ["install", "more", "--no-backup"],
        ["install", "more", "--no-prune"],
        ["install", "more", "--to-aw"],
        ["install", "more", "--keep-legacy"],
        ["install", "more", "--leftovers", "defer"],
        ["install", "more", "--relocate"],
        ["install", ".", "--bin-dir", "/tmp/some-bin"],
        ["install", "all", "--bin-dir", "/tmp/some-bin"],
    ],
)
def test_invalid_target_and_flag_combinations_exit_2(
    argv: list[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_BIN_HOME", str(tmp_path / "unused-bin"))
    rc, stdout, _stderr = _run_cli(argv)
    assert rc == 2, f"Expected exit 2 for {argv}, got {rc}: {stdout}"
    assert not (tmp_path / "unused-bin").exists()


@pytest.mark.core
def test_bin_dir_regular_file_exits_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    blocker = tmp_path / "regular-file"
    blocker.write_text("occupied\n", encoding="utf-8")
    monkeypatch.setenv("XDG_BIN_HOME", str(tmp_path / "unused"))

    rc, stdout, _stderr = _run_cli(
        ["install", "more", "--bin-dir", str(blocker), "--yes", "--no-interactive"]
    )
    assert rc == 2
    assert "not a directory" in stdout


# ---------------------------------------------------------------------------
# (d) Foreign-file collision safety, backup+replace, symlink safety, uninstall
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_foreign_collision_force_backup_symlink_and_uninstall(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(install_more, "MORE_EXTRAS", _SAMPLE_EXTRAS)
    bin_dir = tmp_path / "bin-collision"
    bin_dir.mkdir()
    monkeypatch.setenv("XDG_BIN_HOME", str(bin_dir))

    foreign_path = install_more._launcher_path(bin_dir, "aw-model-compare-demo")
    foreign_path.write_text("#!/bin/sh\necho foreign\n", encoding="utf-8")

    first_extra = install_more.MORE_EXTRAS[0]
    assert install_more.is_foreign_extra(first_extra, bin_dir) is True
    assert install_more.is_extra_installed(first_extra, bin_dir) is False

    # Direct API: refuses collision when force=False
    res_refused = install_more.install_extra(first_extra, bin_dir, force=False)
    assert res_refused.status == "collision"
    assert foreign_path.read_text(encoding="utf-8") == "#!/bin/sh\necho foreign\n"

    # CLI non-interactive --yes: installs second tool, leaves foreign first tool untouched, exits 1
    rc, stdout, _stderr = _run_cli(["install", "more", "--yes", "--no-interactive"])
    assert rc == 1
    assert foreign_path.read_text(encoding="utf-8") == "#!/bin/sh\necho foreign\n"
    assert install_more.is_extra_installed(install_more.MORE_EXTRAS[1], bin_dir) is True
    assert str(foreign_path) in stdout

    # uninstall_extra leaves foreign file untouched, removes managed launcher
    un_foreign = install_more.uninstall_extra("aw-model-compare-demo", bin_dir)
    assert un_foreign.status == "foreign"
    assert foreign_path.exists()

    un_managed = install_more.uninstall_extra("aw-companion-alias", bin_dir)
    assert un_managed.status == "removed"
    assert not install_more._launcher_path(bin_dir, "aw-companion-alias").exists()

    # Interactive confirm backs up foreign file to .bak and installs managed launcher
    monkeypatch.setattr(term_mod, "is_interactive", lambda *a, **kw: True)
    answers: Iterator[str] = iter(["y", "y", "n"])  # first yes, backup yes, second no
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(answers))
    rc, _stdout, _stderr = _run_cli(["install", "more"])
    assert rc == 0
    backup1 = foreign_path.with_name(f"{foreign_path.name}.bak")
    assert backup1.is_file()
    assert backup1.read_text(encoding="utf-8") == "#!/bin/sh\necho foreign\n"
    assert install_more.is_extra_installed(first_extra, bin_dir) is True

    # Symlink collision with force=True backs up symlink itself without writing through target
    if sys.platform != "win32":
        target_outside = tmp_path / "sensitive.txt"
        target_outside.write_text("do-not-overwrite\n", encoding="utf-8")
        foreign_path.unlink()
        foreign_path.symlink_to(target_outside)
        assert install_more.is_foreign_extra(first_extra, bin_dir) is True
        res_forced = install_more.install_extra(first_extra, bin_dir, force=True)
        assert res_forced.status == "installed"
        assert res_forced.backup_path == foreign_path.with_name(
            f"{foreign_path.name}.bak.1"
        )
        assert res_forced.backup_path.is_symlink()
        assert target_outside.read_text(encoding="utf-8") == "do-not-overwrite\n"
        assert not foreign_path.is_symlink()
        assert install_more.is_extra_installed(first_extra, bin_dir) is True


# ---------------------------------------------------------------------------
# (e) --agent (aw.agent/v1 JSONL) and --json structured output envelopes
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_agent_and_json_output_modes_and_home_redaction(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(install_more, "MORE_EXTRAS", _SAMPLE_EXTRAS)
    bin_dir = tmp_path / "machine-bin"
    monkeypatch.setenv("XDG_BIN_HOME", str(bin_dir))
    monkeypatch.setenv("PATH", "")

    # 1. --agent --dry-run
    rc, stdout, _stderr = _run_cli(["install", "more", "--dry-run", "--agent"])
    assert rc == 0
    rec = _assert_single_valid_agent_record(stdout, expected_exit=0)
    assert rec["kind"] == "result"
    assert rec["outcome"] == "preview"
    assert rec["verified"] is True
    assert rec["complete"] is False
    assert rec["applied"] is False
    assert rec["dry_run"] is True
    assert not bin_dir.exists()

    # 2. --agent without --yes refuses writes with exit 1
    rc, stdout, _stderr = _run_cli(["install", "more", "--agent"])
    assert rc == 1
    rec = _assert_single_valid_agent_record(stdout, expected_exit=1)
    assert rec["kind"] == "result"
    assert rec["outcome"] == "fail"
    assert rec["verified"] is True
    assert rec["complete"] is False
    assert rec["applied"] is False
    assert rec["next"] == "aw install more --yes"
    assert not bin_dir.exists()

    # 3. --agent --yes installs cleanly with exit 0
    rc, stdout, _stderr = _run_cli(["install", "more", "--yes", "--agent"])
    assert rc == 0
    rec = _assert_single_valid_agent_record(stdout, expected_exit=0)
    assert rec["kind"] == "result"
    assert rec["outcome"] == "ok"
    assert rec["verified"] is True
    assert rec["complete"] is True
    assert rec["applied"] is True
    assert rec["on_path"] is False
    assert rec["path_hint"] is not None
    assert len(rec["results"]) == len(install_more.MORE_EXTRAS)

    # 4. --agent --yes with partial collision (1 foreign, 1 managed) -> outcome="partial", exit=1
    bin_partial = tmp_path / "machine-partial"
    bin_partial.mkdir()
    install_more._launcher_path(bin_partial, "aw-model-compare-demo").write_text(
        "foreign\n", encoding="utf-8"
    )
    rc, stdout, _stderr = _run_cli(
        ["install", "more", "--bin-dir", str(bin_partial), "--yes", "--agent"]
    )
    assert rc == 1
    rec = _assert_single_valid_agent_record(stdout, expected_exit=1)
    assert rec["outcome"] == "partial"
    assert rec["complete"] is False
    assert rec["applied"] is True

    # 5. --agent --yes with all colliding -> outcome="fail", exit=1
    bin_all_foreign = tmp_path / "machine-all-foreign"
    bin_all_foreign.mkdir()
    for extra in install_more.MORE_EXTRAS:
        install_more._launcher_path(bin_all_foreign, extra.name).write_text(
            "foreign\n", encoding="utf-8"
        )
    rc, stdout, _stderr = _run_cli(
        ["install", "more", "--bin-dir", str(bin_all_foreign), "--yes", "--agent"]
    )
    assert rc == 1
    rec = _assert_single_valid_agent_record(stdout, expected_exit=1)
    assert rec["outcome"] == "fail"
    assert rec["complete"] is False
    assert rec["applied"] is False

    # 6. --agent exit-2 error records (invalid flag mix and invalid --bin-dir)
    rc, stdout, _stderr = _run_cli(["install", "more", "--migrate", "--agent"])
    assert rc == 2
    rec = _assert_single_valid_agent_record(stdout, expected_exit=2)
    assert rec["kind"] == "error"
    assert rec["outcome"] == "cannot-run"
    assert rec["complete"] is False

    blocker = tmp_path / "blocker-agent"
    blocker.write_text("file\n", encoding="utf-8")
    rc, stdout, _stderr = _run_cli(
        ["install", "more", "--bin-dir", str(blocker), "--yes", "--agent"]
    )
    assert rc == 2
    rec = _assert_single_valid_agent_record(stdout, expected_exit=2)
    assert rec["kind"] == "error"
    assert rec["outcome"] == "cannot-run"

    # 7. Home path redaction check even when target path contains a POSIX home prefix
    fake_home_bin = Path("/", "home", "exampleperson", ".local", "bin")
    monkeypatch.setattr(
        install_more,
        "resolve_bin_dir",
        lambda _custom=None: fake_home_bin,
    )
    rc, stdout, _stderr = _run_cli(["install", "more", "--dry-run", "--agent"])
    assert rc == 0
    rec = _assert_single_valid_agent_record(stdout, expected_exit=0)
    assert rec["bin_dir"].replace("\\", "/") == "~/.local/bin"
    assert "exampleperson" not in rec["bin_dir"]
    assert all("exampleperson" not in r["path"] for r in rec["results"])

    # Restore resolve_bin_dir for --json checks (re-patch MORE_EXTRAS after undo)
    monkeypatch.undo()
    monkeypatch.setattr(install_more, "MORE_EXTRAS", _SAMPLE_EXTRAS)
    monkeypatch.setenv("XDG_BIN_HOME", str(tmp_path / "json-bin"))
    monkeypatch.setenv("PATH", "")

    # 8. --json pure-JSON output on dry-run, refusal, --yes, and exit-2
    rc, stdout, _stderr = _run_cli(["install", "more", "--dry-run", "--json"])
    assert rc == 0
    jdata = json.loads(stdout)
    assert jdata["dry_run"] is True
    assert jdata["on_path"] is False
    assert len(jdata["results"]) == len(install_more.MORE_EXTRAS)

    rc, stdout, _stderr = _run_cli(["install", "more", "--json"])
    assert rc == 1
    jdata = json.loads(stdout)
    assert jdata["applied"] is False
    assert jdata["next"] == "aw install more --yes"

    rc, stdout, _stderr = _run_cli(["install", "more", "--yes", "--json"])
    assert rc == 0
    jdata = json.loads(stdout)
    assert jdata["applied"] is True
    assert all(r["status"] == "installed" for r in jdata["results"])

    rc, stdout, _stderr = _run_cli(["install", "more", "all", "--json"])
    assert rc == 2
    jdata = json.loads(stdout)
    assert jdata["exit"] == 2
    assert jdata["outcome"] == "cannot-run"


# ---------------------------------------------------------------------------
# (f) _install_more_tip after `aw install` and `aw install all`
# ---------------------------------------------------------------------------


def test_install_more_tip_after_real_aw_install_and_suppressions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(install_more, "MORE_EXTRAS", _SAMPLE_EXTRAS)
    bin_dir = tmp_path / "tip-bin"
    monkeypatch.setenv("XDG_BIN_HOME", str(bin_dir))
    # Silence completion tip noise by simulating current completion
    monkeypatch.setattr(cli, "_completion_state", lambda: "current")

    repo1 = tmp_path / "repo1"
    _init_git_repo(repo1)

    # Human non-dry-run `aw install <repo1> --yes` prints tip once
    rc, stdout, _stderr = _run_cli(["install", str(repo1), "--yes", "--no-interactive"])
    assert rc == 0
    assert stdout.count("aw install more") == 1
    assert "aw-model-compare-demo" in stdout

    # `--dry-run` omits the tip
    rc, stdout, _stderr = _run_cli(
        ["install", str(repo1), "--dry-run", "--yes", "--no-interactive"]
    )
    assert rc == 0
    assert "aw install more" not in stdout

    # `--agent` and `--json` omit the tip directly via _install_more_tip
    buf_agent = io.StringIO()
    cli._install_more_tip(
        term_mod.Term(stream=buf_agent, color=False),
        context=OutputContext(mode=OutputMode.AGENT),
    )
    assert buf_agent.getvalue() == ""

    buf_json = io.StringIO()
    cli._install_more_tip(
        term_mod.Term(stream=buf_json, color=False),
        context=OutputContext(mode=OutputMode.JSON),
    )
    assert buf_json.getvalue() == ""

    # Once all extras are installed, the tip is omitted
    rc_more, _out_more, _err_more = _run_cli(
        ["install", "more", "--yes", "--no-interactive"]
    )
    assert rc_more == 0
    buf_installed = io.StringIO()
    cli._install_more_tip(
        term_mod.Term(stream=buf_installed, color=False),
        context=OutputContext(mode=OutputMode.HUMAN),
    )
    assert buf_installed.getvalue() == ""


@pytest.mark.core
def test_install_more_tip_once_for_install_all(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(install_more, "MORE_EXTRAS", _SAMPLE_EXTRAS)
    bin_dir = tmp_path / "tip-all-bin"
    monkeypatch.setenv("XDG_BIN_HOME", str(bin_dir))
    monkeypatch.setattr(cli, "_completion_state", lambda: "current")
    monkeypatch.setattr(cli, "_configure_completion", lambda _a, _t: None)
    monkeypatch.setattr(cli, "_diagnostics_ok", lambda _r, _a: True)
    monkeypatch.setattr(cli, "_handle_legacy_migration", lambda _r, _a, _t: False)
    monkeypatch.setattr(cli, "_install_one", lambda _r, _s, _a, _t: "ok")

    repo1 = tmp_path / "repo-a"
    repo2 = tmp_path / "repo-b"
    repo1.mkdir()
    repo2.mkdir()

    cfg_dir = tmp_path / "cfg"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(cfg_dir))
    cfg_path = cfg_dir / "agent-workflows" / "config.json"
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        json.dumps({"repos": [str(repo1), str(repo2)], "roots": []}),
        encoding="utf-8",
    )

    # `aw install all` prints the tip ONCE across multiple repos
    rc, stdout, _stderr = _run_cli(["install", "all", "--yes", "--no-interactive"])
    assert rc == 0
    assert stdout.count("aw install more") == 1

    # `--dry-run` on `aw install all` omits the tip
    rc, stdout, _stderr = _run_cli(
        ["install", "all", "--dry-run", "--yes", "--no-interactive"]
    )
    assert rc == 0
    assert "aw install more" not in stdout

    # After installing all extras, `aw install all` omits the tip
    rc_more, _, _ = _run_cli(["install", "more", "--yes", "--no-interactive"])
    assert rc_more == 0
    rc, stdout, _stderr = _run_cli(["install", "all", "--yes", "--no-interactive"])
    assert rc == 0
    assert "aw install more" not in stdout


# ---------------------------------------------------------------------------
# (g) command_surface declaration coverage for --bin-dir
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_command_surface_install_declares_bin_dir() -> None:
    decl = command_surface.get_declaration("install")
    assert decl is not None
    assert "--bin-dir" in decl.legacy_flags
    assert set(decl.exit_contract) >= {0, 1, 2}
