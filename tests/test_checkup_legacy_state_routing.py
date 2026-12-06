"""Behavioral outcome tests for control_state_dir AW_HOME routing (IPD 10guy-tug80).

Verifies that ``agent_workflows.ipd_lifecycle.control_state_dir`` and
``agent_workflows.checkup`` route runtime state under
``<AW_HOME>/projects/<project_id>/state/`` for legacy ``.agents/`` repositories
and explicitly configured ``Backend: home`` repositories lacking ``.aw/state/``
gitignore protection, while preserving in-repo ``.aw/state/`` routing for
tracked, gitignored-home, and unconfigured control repositories.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from agent_workflows import (
    checkup,
    cli,
    config as aw_config,
    doctor,
    ipd_lifecycle,
    project_context,
)
from tests import support


def _run_git(cwd: Path, *args: str, env: dict[str, str] | None = None) -> str:
    res = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        text=True,
        capture_output=True,
        check=True,
        env=env,
    )
    return res.stdout


def _create_gh_stub(bin_dir: Path) -> Path:
    bin_dir.mkdir(parents=True, exist_ok=True)
    stub_code = """#!/usr/bin/env python3
import sys

sys.stdout.write("[]\\n")
sys.exit(0)
"""
    return support.make_fake_executable(bin_dir / "gh", stub_code)


class TestCheckupLegacyStateRouting(unittest.TestCase):
    def setUp(self) -> None:
        ipd_lifecycle.clear_checkout_control_root_cache()
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name).resolve()

        self.fake_home = self.base / "home"
        self.fake_home.mkdir()
        self.fake_aw_home = self.fake_home / ".aw"
        self.fake_aw_home.mkdir()
        self.fake_xdg = self.fake_home / ".config"
        self.fake_xdg.mkdir()
        self.fake_bin = self.base / "bin"
        _create_gh_stub(self.fake_bin)

        self._orig_env = dict(os.environ)
        os.environ["HOME"] = str(self.fake_home)
        os.environ["AW_HOME"] = str(self.fake_aw_home)
        os.environ["XDG_CONFIG_HOME"] = str(self.fake_xdg)
        os.environ["AW_NO_REEXEC"] = "1"
        os.environ.pop("AW_CONFIG_DIR", None)
        old_path = os.environ.get("PATH", "")
        os.environ["PATH"] = f"{self.fake_bin}{os.pathsep}{old_path}"
        os.environ["GIT_AUTHOR_NAME"] = "Test User"
        os.environ["GIT_AUTHOR_EMAIL"] = "test@example.com"
        os.environ["GIT_COMMITTER_NAME"] = "Test User"
        os.environ["GIT_COMMITTER_EMAIL"] = "test@example.com"

        self.env = dict(os.environ)

    def tearDown(self) -> None:
        ipd_lifecycle.clear_checkout_control_root_cache()
        os.environ.clear()
        os.environ.update(self._orig_env)
        self.tmp.cleanup()

    def _init_git_repo(self, path: Path) -> Path:
        path.mkdir(parents=True, exist_ok=True)
        _run_git(path, "init", "-q", "-b", "main", env=self.env)
        _run_git(path, "config", "user.email", "test@example.com", env=self.env)
        _run_git(path, "config", "user.name", "Test User", env=self.env)
        (path / "README.md").write_text("# Test Repo\n", encoding="utf-8")
        wf_path = path / ".github" / "workflows" / "tests.yml"
        wf_path.parent.mkdir(parents=True, exist_ok=True)
        wf_path.write_text("name: Tests\non: [push]\n", encoding="utf-8")
        _run_git(path, "add", "README.md", ".github/workflows/tests.yml", env=self.env)
        _run_git(path, "commit", "-qm", "Initial commit", env=self.env)
        return path

    def _init_legacy_agents_repo(self, name: str) -> Path:
        repo = self._init_git_repo(self.base / name)
        index_md = repo / ".agents" / "workflows" / "index.md"
        index_md.parent.mkdir(parents=True, exist_ok=True)
        index_md.write_text("# Legacy Workflows\n", encoding="utf-8")
        _run_git(repo, "add", ".agents/workflows/index.md", env=self.env)
        _run_git(repo, "commit", "-qm", "Add legacy .agents layout", env=self.env)
        return repo

    def _init_home_backend_repo(
        self,
        name: str,
        *,
        aw_gitignore: str | None = None,
        root_gitignore: str | None = None,
    ) -> Path:
        repo = self._init_git_repo(self.base / name)
        cfg_file = repo / ".aw" / "config" / "project.json"
        cfg_file.parent.mkdir(parents=True, exist_ok=True)
        cfg_file.write_text(
            json.dumps({"schema_version": 2, "records_backend": "home"}, indent=2)
            + "\n",
            encoding="utf-8",
        )
        to_add = [".aw/config/project.json"]
        if aw_gitignore is not None:
            (repo / ".aw" / ".gitignore").write_text(aw_gitignore, encoding="utf-8")
            to_add.append(".aw/.gitignore")
        if root_gitignore is not None:
            (repo / ".gitignore").write_text(root_gitignore, encoding="utf-8")
            to_add.append(".gitignore")
        _run_git(repo, "add", *to_add, env=self.env)
        _run_git(repo, "commit", "-qm", "Configure Backend: home", env=self.env)
        return repo

    def _expected_project_home(self, repo: Path) -> Path:
        ctx = project_context.resolve_project_context(target_repo=str(repo))
        return Path(ctx.effective_aw_home) / "projects" / ctx.project_id

    def _git_status_porcelain(self, repo: Path) -> str:
        return _run_git(repo, "status", "--porcelain", env=self.env)

    # 1. Legacy .agents/ git repository (aw checkup end-to-end)
    def test_legacy_agents_repo_checkup_routes_to_aw_home(self) -> None:
        repo = self._init_legacy_agents_repo("legacy_repo")
        proj_home = self._expected_project_home(repo)
        expected_state = proj_home / "state"
        expected_record = expected_state / "checkup" / "last.json"

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cli.main(["checkup", "--dir", str(repo)])
        stdout = buf.getvalue()

        self.assertEqual(rc, 0)
        self.assertTrue(expected_record.is_file())
        parsed = json.loads(expected_record.read_text(encoding="utf-8"))
        self.assertIsInstance(parsed, dict)
        self.assertFalse((repo / ".aw").exists())
        self.assertEqual(self._git_status_porcelain(repo), "")
        self.assertIn("Saved record: <project home>/state/checkup/last.json", stdout)
        self.assertNotIn(str(self.fake_aw_home), stdout)
        self.assertNotIn(str(repo), stdout)

        read_back = checkup.read_checkup_record(repo)
        self.assertIsNotNone(read_back)
        self.assertEqual(read_back, parsed)

        doc_res = doctor.inspect_repo(repo)
        checkup_ev = [ev for ev in doc_res.evidence if ev.key == "checkup"]
        self.assertEqual(len(checkup_ev), 1)
        self.assertIsNotNone(checkup_ev[0].value.get("record"))

        self.assertEqual(
            ipd_lifecycle.control_state_dir(repo, "work", "wk0001"),
            expected_state / "work" / "wk0001",
        )
        self.assertEqual(
            ipd_lifecycle.control_state_dir(repo, "suite-baselines"),
            expected_state / "suite-baselines",
        )

    # 2. Linked worktree of a legacy .agents/ repository
    def test_legacy_agents_linked_worktree_routes_to_aw_home(self) -> None:
        repo = self._init_legacy_agents_repo("legacy_main")
        proj_home = self._expected_project_home(repo)
        expected_record = proj_home / "state" / "checkup" / "last.json"

        lane = self.base / "legacy_lane"
        _run_git(repo, "worktree", "add", "--detach", str(lane), env=self.env)

        checkup.perform_checkup(lane)

        self.assertEqual(checkup.checkup_dir(lane), checkup.checkup_dir(repo))
        self.assertEqual(checkup.checkup_dir(lane), proj_home / "state" / "checkup")
        self.assertTrue(expected_record.is_file())
        self.assertEqual(self._git_status_porcelain(repo), "")
        self.assertEqual(self._git_status_porcelain(lane), "")

    # 3. Legacy .agents/ repository containing stray .aw/state/
    def test_legacy_agents_with_stray_aw_state_still_routes_to_aw_home(self) -> None:
        repo = self._init_legacy_agents_repo("legacy_stray")
        (repo / ".aw" / "state").mkdir(parents=True, exist_ok=True)
        proj_home = self._expected_project_home(repo)

        self.assertEqual(checkup.checkup_dir(repo), proj_home / "state" / "checkup")
        self.assertNotEqual(
            checkup.checkup_dir(repo), repo / ".aw" / "state" / "checkup"
        )

    # 4. Explicitly configured Backend: home repository lacking .aw/.gitignore
    def test_home_backend_unignored_routes_to_aw_home(self) -> None:
        repo = self._init_home_backend_repo("home_unignored")
        proj_home = self._expected_project_home(repo)
        expected_record = proj_home / "state" / "checkup" / "last.json"

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cli.main(["checkup", "--dir", str(repo)])
        stdout = buf.getvalue()

        self.assertEqual(rc, 0)
        self.assertTrue(expected_record.is_file())
        self.assertFalse((repo / ".aw" / "state").exists())
        self.assertEqual(self._git_status_porcelain(repo), "")
        self.assertIn("Saved record: <project home>/state/checkup/last.json", stdout)
        self.assertNotIn(str(self.fake_aw_home), stdout)
        self.assertNotIn(str(repo), stdout)

    # 5. Explicitly configured Backend: home repository with partial or complete gitignore rules
    def test_home_backend_with_aw_gitignore_state_keeps_in_repo(self) -> None:
        repo = self._init_home_backend_repo("home_aw_ignored", aw_gitignore="/state/\n")
        self.assertEqual(checkup.checkup_dir(repo), repo / ".aw" / "state" / "checkup")
        checkup.perform_checkup(repo)
        self.assertTrue((repo / ".aw" / "state" / "checkup" / "last.json").is_file())
        self.assertEqual(self._git_status_porcelain(repo), "")

    def test_home_backend_with_root_gitignore_state_keeps_in_repo(self) -> None:
        repo = self._init_home_backend_repo(
            "home_root_ignored", root_gitignore=".aw/state/\n"
        )
        self.assertEqual(checkup.checkup_dir(repo), repo / ".aw" / "state" / "checkup")
        checkup.perform_checkup(repo)
        self.assertTrue((repo / ".aw" / "state" / "checkup" / "last.json").is_file())
        self.assertEqual(self._git_status_porcelain(repo), "")

    def test_home_backend_with_partial_aw_gitignore_routes_to_aw_home(self) -> None:
        repo = self._init_home_backend_repo(
            "home_partial_aw_gitignore",
            aw_gitignore="records/*/untracked/\n",
        )
        proj_home = self._expected_project_home(repo)
        self.assertEqual(checkup.checkup_dir(repo), proj_home / "state" / "checkup")
        checkup.perform_checkup(repo)
        self.assertTrue((proj_home / "state" / "checkup" / "last.json").is_file())
        self.assertEqual(self._git_status_porcelain(repo), "")

    def test_home_backend_with_subtree_only_root_gitignore_routes_to_aw_home(
        self,
    ) -> None:
        repo = self._init_home_backend_repo(
            "home_subtree_only",
            root_gitignore="/.aw/state/checkup/\n",
        )
        proj_home = self._expected_project_home(repo)
        self.assertEqual(checkup.checkup_dir(repo), proj_home / "state" / "checkup")
        self.assertEqual(
            ipd_lifecycle.control_state_dir(repo, "work", "wk0001"),
            proj_home / "state" / "work" / "wk0001",
        )

    # 6. Tracked and unconfigured control cases
    def test_tracked_and_unconfigured_controls_keep_in_repo_state(self) -> None:
        # Canonical .aw/ repository with records_backend: "repository" and .aw/.gitignore
        tracked = self._init_git_repo(self.base / "tracked_repo")
        cfg_file = tracked / ".aw" / "config" / "project.json"
        cfg_file.parent.mkdir(parents=True, exist_ok=True)
        cfg_file.write_text(
            json.dumps({"schema_version": 2, "records_backend": "repository"}, indent=2)
            + "\n",
            encoding="utf-8",
        )
        (tracked / ".aw" / ".gitignore").write_text("/state/\n", encoding="utf-8")
        _run_git(
            tracked,
            "add",
            ".aw/config/project.json",
            ".aw/.gitignore",
            env=self.env,
        )
        _run_git(tracked, "commit", "-qm", "Configure tracked repo", env=self.env)

        self.assertIsNone(ipd_lifecycle.home_state_project_root(tracked))
        self.assertEqual(
            checkup.checkup_dir(tracked), tracked / ".aw" / "state" / "checkup"
        )

        # Unconfigured .aw/config/ fixture without project.json (matching tests/test_checkup.py::_init_repo)
        unconfigured = self._init_git_repo(self.base / "unconfigured_repo")
        (unconfigured / ".aw" / "config").mkdir(parents=True, exist_ok=True)

        self.assertIsNone(ipd_lifecycle.home_state_project_root(unconfigured))
        self.assertEqual(
            checkup.checkup_dir(unconfigured),
            unconfigured / ".aw" / "state" / "checkup",
        )

        # Repeat unconfigured .aw/config/ case with user-level global default_records_backend=home
        ipd_lifecycle.clear_checkout_control_root_cache()
        user_cfg_dir = aw_config.config_dir()
        user_cfg_dir.mkdir(parents=True, exist_ok=True)
        (user_cfg_dir / "config.json").write_text(
            json.dumps({"default_records_backend": "home"}, indent=2) + "\n",
            encoding="utf-8",
        )
        ctx = project_context.resolve_project_context(target_repo=str(unconfigured))
        self.assertEqual(ctx.records_backend, "home")
        self.assertEqual(ctx.provenance["records_backend"]["source"], "global_defaults")
        self.assertIsNone(ipd_lifecycle.home_state_project_root(unconfigured))
        self.assertEqual(
            checkup.checkup_dir(unconfigured),
            unconfigured / ".aw" / "state" / "checkup",
        )


if __name__ == "__main__":
    unittest.main()
