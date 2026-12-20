"""Behavioral regression tests proving `aw install --no-interactive` never prompts on a TTY or PTY (IPD 71poz-kov41)."""

from __future__ import annotations

import builtins
import io
import os
import select
import subprocess
import sys
import time
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from agent_workflows import cli
from tests.test_install_dry_run_noninteractive import (
    _FakeTTYStdin,
    _fail_input,
    _git_status_porcelain,
    _isolate_env,
    _make_modern_aw_repo,
    _snapshot_tree,
)


@pytest.mark.core
@pytest.mark.parametrize(
    "extra",
    [
        pytest.param(["--no-interactive"], id="no-interactive"),
        pytest.param(["--no-interactive", "--dry-run"], id="no-interactive-dry-run"),
    ],
)
def test_install_no_interactive_never_prompts_on_simulated_tty(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, extra: list[str]
) -> None:
    """`aw install --no-interactive` (with and without `--dry-run`) never prompts on a TTY."""
    _isolate_env(monkeypatch, tmp_path, clear_ci=True)
    repo = _make_modern_aw_repo(tmp_path)
    aw_before = _snapshot_tree(repo / ".aw")

    monkeypatch.setattr(sys, "stdin", _FakeTTYStdin())
    monkeypatch.setattr(builtins, "input", _fail_input)

    buf = io.StringIO()
    with redirect_stdout(buf), redirect_stderr(buf):
        rc = cli.main(["install", str(repo), *extra])
    output = buf.getvalue()

    assert rc == 0, output
    assert "AW Policy Update Checkpoint" not in output
    assert _snapshot_tree(repo / ".aw") == aw_before
    assert _git_status_porcelain(repo) == ""


@pytest.mark.core
def test_install_without_flag_reaches_policy_checkpoint_on_simulated_tty(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Control test: omitting `--no-interactive` on the same simulated TTY reaches the policy checkpoint."""
    _isolate_env(monkeypatch, tmp_path, clear_ci=True)
    repo = _make_modern_aw_repo(tmp_path)

    prompts: list[str] = []

    def _record_and_answer(prompt: str = "") -> str:
        prompts.append(prompt)
        return "y" if len(prompts) == 1 else "n"

    monkeypatch.setattr(sys, "stdin", _FakeTTYStdin())
    monkeypatch.setattr(builtins, "input", _record_and_answer)

    buf = io.StringIO()
    with redirect_stdout(buf), redirect_stderr(buf):
        cli.main(["install", str(repo)])

    assert prompts, f"Expected at least one prompt; output was:\n{buf.getvalue()}"
    assert "Keep current policy and proceed?" in prompts[0]


@pytest.mark.skipif(os.name == "nt", reason="PTY test requires POSIX pty module")
@pytest.mark.parametrize(
    "extra",
    [
        pytest.param(["--no-interactive"], id="no-interactive"),
        pytest.param(["--no-interactive", "--dry-run"], id="no-interactive-dry-run"),
    ],
)
def test_install_no_interactive_finishes_under_real_pty(
    tmp_path: Path, extra: list[str]
) -> None:
    """`aw install --no-interactive` (with and without `--dry-run`) finishes on a real PTY without prompting."""
    import pty

    repo = _make_modern_aw_repo(tmp_path)
    home_dir = tmp_path / "home"
    aw_home = home_dir / ".aw"
    xdg_config = home_dir / ".config"
    xdg_data = home_dir / ".local" / "share"
    for path in (home_dir, aw_home, xdg_config, xdg_data):
        path.mkdir(parents=True, exist_ok=True)

    child_env = dict(os.environ)
    child_env.pop("CI", None)
    child_env.pop("AW_NONINTERACTIVE", None)
    child_env.pop("AW_CONFIG_DIR", None)
    child_env["HOME"] = str(home_dir)
    child_env["AW_HOME"] = str(aw_home)
    child_env["XDG_CONFIG_HOME"] = str(xdg_config)
    child_env["XDG_DATA_HOME"] = str(xdg_data)
    child_env["AW_NO_REEXEC"] = "1"

    checkout_root = Path(__file__).resolve().parents[1]
    master_fd, slave_fd = pty.openpty()
    chunks: list[bytes] = []
    timed_out = False
    try:
        try:
            proc = subprocess.Popen(
                [sys.executable, "-m", "agent_workflows", "install", str(repo), *extra],
                cwd=checkout_root,
                env=child_env,
                stdin=slave_fd,
                stdout=slave_fd,
                stderr=slave_fd,
                close_fds=True,
            )
        finally:
            os.close(slave_fd)

        deadline = time.monotonic() + 30.0
        # Drain master_fd while the child runs: on macOS (BSD PTYs), waiting
        # for exit before reading can lose output once slave_fd closes.
        while time.monotonic() < deadline:
            remaining = max(0.0, deadline - time.monotonic())
            ready, _, _ = select.select([master_fd], [], [], min(0.1, remaining))
            if ready:
                try:
                    data = os.read(master_fd, 4096)
                except OSError:
                    break
                if not data:
                    break
                chunks.append(data)
            elif proc.poll() is not None:
                while True:
                    r2, _, _ = select.select([master_fd], [], [], 0.0)
                    if not r2:
                        break
                    try:
                        data = os.read(master_fd, 4096)
                    except OSError:
                        break
                    if not data:
                        break
                    chunks.append(data)
                break

        remaining = max(0.0, deadline - time.monotonic())
        if proc.poll() is None:
            try:
                proc.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                timed_out = True
                proc.kill()
                proc.wait(timeout=5.0)
    finally:
        os.close(master_fd)

    output = b"".join(chunks).decode("utf-8", errors="replace")
    if timed_out:
        pytest.fail(
            f"aw install {' '.join(extra)} timed out after 30s on a real PTY.\n"
            f"Output:\n{output}"
        )

    assert proc.returncode == 0, output
    assert "Keep current policy and proceed?" not in output
    assert "AW Policy Update Checkpoint" not in output
