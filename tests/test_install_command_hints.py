"""Behavioral tests for installed slash-command hints in installer output and reminders.

Verifies IPD 16nes-rov31 (backlog 53vav-jun20):
1. `engine.print_summary` names `/aw-setup-repo` in NEXT STEP (both fresh and updated branches).
2. Every workflow listed by `engine.print_summary` resolves to a generated OpenCode and Claude Code
   command shim (and, for parameterized catalog entries, to an existing assess lens or advise
   persona file).
3. `engine.write_setup_marker` names `/aw-setup-repo` and preserves the fallback path.
4. `engine.run` prints the `/aw-setup-repo` setup-artifacts heading and NEXT STEP with no bare
   `/setup-repo` command.
5. `python -m agent_workflows install` prints `/aw-setup-repo` and writes it into
   `.aw/setup-repo-needed.md`.
"""

from __future__ import annotations

import contextlib
import io
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pytest

from agent_workflows import engine
from tests.support import REPO_ROOT, SOURCE_WORKFLOWS, init_repo

_WORKFLOW_LIST_RE = re.compile(r"^  - /([^\n]+?)  ->  ", re.MULTILINE)
_BARE_SETUP_REPO_CMD_RE = re.compile(r"(?<![\w./-])/setup-repo(?![\w-])")


def _capture_print_summary(repo_root: Path, *, installed: list[str]) -> str:
    plan = engine.InstallPlan(
        source_root=SOURCE_WORKFLOWS,
        repo_root=repo_root,
        dry_run=False,
        backup=False,
        prune=False,
        no_color=True,
    )
    workflows = engine.parse_manifest(SOURCE_WORKFLOWS)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        engine.print_summary(
            plan=plan,
            workflows=workflows,
            migrated=[],
            installed=installed,
            skipped=[],
            pruned=[],
            agents_status={},
            gitignore_status="ignored",
            backups_ignore_status="ignored",
            use_git=True,
        )
    return buf.getvalue()


class TestInstallCommandHints(unittest.TestCase):
    """Behavioral checks for slash-command names emitted by the installer."""

    @pytest.mark.core
    def test_print_summary_hints_resolve(self) -> None:
        """Case 1: print_summary NEXT STEP names /aw-setup-repo in fresh and updated runs."""
        with tempfile.TemporaryDirectory() as tmpdir:
            repo_root = Path(tmpdir)
            for installed in ([], ["x [install]"]):
                out = _capture_print_summary(repo_root, installed=installed)
                self.assertIn("run  /aw-setup-repo", out)
                self.assertNotIn("run  /setup-repo", out)

    @pytest.mark.core
    def test_every_listed_command_exists(self) -> None:
        """Case 2: every listed workflow command resolves to generated shims and catalog files."""
        workflows = engine.parse_manifest(SOURCE_WORKFLOWS)
        shims = engine.generate_shim_members(
            workflows, SOURCE_WORKFLOWS, target_layout="aw"
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            out = _capture_print_summary(Path(tmpdir), installed=[])

        entries = _WORKFLOW_LIST_RE.findall(out)
        self.assertEqual(len(entries), len(workflows))
        self.assertIn("aw-assess security", entries)
        self.assertIn("aw-advise skeptic", entries)

        for entry in entries:
            parts = entry.split()
            word = parts[0]
            self.assertIn(f".opencode/commands/{word}.md", shims)
            self.assertIn(f".claude/commands/{word}.md", shims)
            if len(parts) > 1:
                self.assertEqual(len(parts), 2, f"unexpected multi-arg entry: /{entry}")
                arg = parts[1]
                if word == "aw-assess":
                    lens_path = SOURCE_WORKFLOWS / "assess" / "lenses" / f"{arg}.md"
                    self.assertTrue(
                        lens_path.is_file(),
                        f"missing assess lens for /{entry}: {lens_path}",
                    )
                elif word == "aw-advise":
                    persona_path = (
                        SOURCE_WORKFLOWS / "advise" / "personas" / f"{arg}.md"
                    )
                    self.assertTrue(
                        persona_path.is_file(),
                        f"missing advise persona for /{entry}: {persona_path}",
                    )
                else:
                    self.fail(f"unexpected parameterized command in summary: /{entry}")

    @pytest.mark.core
    def test_setup_reminder_text(self) -> None:
        """Case 3: write_setup_marker names /aw-setup-repo and keeps the fallback path."""
        with tempfile.TemporaryDirectory() as tmpdir:
            marker_path = engine.write_setup_marker(Path(tmpdir))
            text = marker_path.read_text(encoding="utf-8")

        self.assertIn("`/aw-setup-repo`", text)
        self.assertIn("setup-repo/setup-repo.md", text)
        self.assertNotIn("`/setup-repo`", text)

    @pytest.mark.slow
    def test_legacy_entry_point_command_hints(self) -> None:
        """Case 4: engine.run prints /aw-setup-repo in setup-artifacts and NEXT STEP."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            repo = init_repo(tmp / "repo")
            home = tmp / "home"
            aw_home = tmp / "aw-home"
            home.mkdir()
            aw_home.mkdir()

            buf = io.StringIO()
            with (
                mock.patch.dict(
                    os.environ, {"HOME": str(home), "AW_HOME": str(aw_home)}
                ),
                contextlib.redirect_stdout(buf),
            ):
                rc = engine.run(
                    engine.parse_args(["--repo", str(repo), "--yes", "--no-color"])
                )

            out = buf.getvalue()
            self.assertEqual(rc, 0, f"engine.run failed:\n{out}")
            self.assertIn(
                "Setup artifacts created (staged; run /aw-setup-repo for stack-tailored setup):",
                out,
            )
            self.assertIn("run  /aw-setup-repo", out)
            self.assertIsNone(
                _BARE_SETUP_REPO_CMD_RE.search(out),
                f"unexpected bare /setup-repo command in output:\n{out}",
            )

    @pytest.mark.slow
    def test_aw_install_command_hints(self) -> None:
        """Case 5: aw install prints /aw-setup-repo and writes it to setup-repo-needed.md."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            repo = init_repo(tmp / "repo")
            home = tmp / "home"
            aw_home = tmp / "aw-home"
            home.mkdir()
            aw_home.mkdir()

            env = os.environ.copy()
            env["HOME"] = str(home)
            env["AW_HOME"] = str(aw_home)
            env["AW_NO_REEXEC"] = "1"
            env["PYTHONPATH"] = str(REPO_ROOT)
            env["GIT_AUTHOR_NAME"] = "Test Author"
            env["GIT_AUTHOR_EMAIL"] = "author@example.com"
            env["GIT_COMMITTER_NAME"] = "Test Committer"
            env["GIT_COMMITTER_EMAIL"] = "committer@example.com"

            proc = subprocess.run(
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
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"aw install failed:\n{proc.stderr}\n{proc.stdout}",
            )
            self.assertIn("run  /aw-setup-repo", proc.stdout)

            marker_path = repo / ".aw" / "setup-repo-needed.md"
            self.assertTrue(
                marker_path.is_file(), f"missing reminder file: {marker_path}"
            )
            marker_text = marker_path.read_text(encoding="utf-8")
            self.assertIn("`/aw-setup-repo`", marker_text)
