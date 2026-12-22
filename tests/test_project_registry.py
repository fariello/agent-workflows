"""Unit tests for AW_HOME precedence, project identity, matching engine, and atomic registry (IPD 20260809-awlayout-02)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import support

from agent_workflows import config
from agent_workflows.project_registry import (
    RegistrySecurityError,
    _check_registry_path_security,
    find_project,
    generate_project_id,
    get_git_common_dir,
    list_registered_projects,
    load_registry,
    normalize_origin_hint,
    prune_registry,
    register_or_update_project,
    save_registry,
)


class TestProjectRegistry(unittest.TestCase):
    """Test registry schema, AW_HOME precedence, identity matching, security boundaries, and CLI."""

    @staticmethod
    def _git_init(path: str, origin: str | None = None) -> None:
        """Create a REAL git repository (an empty .git dir is not a valid repo, so the
        git-common-dir and origin probes would return None and mask the behavior under test)."""
        os.makedirs(path, exist_ok=True)
        subprocess.run(["git", "init", "-q", path], check=True, capture_output=True)
        if origin:
            subprocess.run(
                ["git", "-C", path, "remote", "add", "origin", origin],
                check=True,
                capture_output=True,
            )

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.target_repo = os.path.join(self.tmp_dir, "myrepo")
        self._git_init(self.target_repo)
        self.aw_home = os.path.join(self.tmp_dir, "aw_home")
        os.makedirs(self.aw_home, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_aw_home_precedence(self):
        """Test AW_HOME resolution precedence (explicit > env > config > platform default)."""
        # Fully control the environment for this precedence test: the tests
        # package sets a sandbox AW_HOME/XDG_CONFIG_HOME (tests/__init__.py) to
        # keep test writes out of the real ~/.aw, but this test must exercise
        # the platform-default branch, so start from a clean, sandboxed env and
        # remove AW_HOME entirely. patch.dict restores the prior env on exit.
        user_cfg_dir = os.path.join(self.tmp_dir, "user_cfg")
        os.makedirs(user_cfg_dir, exist_ok=True)
        with mock.patch.dict(
            os.environ, {"XDG_CONFIG_HOME": user_cfg_dir}, clear=False
        ):
            os.environ.pop("AW_HOME", None)

            # 1. Platform default (no AW_HOME env, no config value yet)
            p_def, src_def = config.get_aw_home()
            self.assertIn("platform default", src_def)

            # 2. Config value
            cfg = config.default_config()
            cfg["aw_home"] = self.aw_home
            config.save(cfg)

            p_cfg, src_cfg = config.get_aw_home()
            self.assertEqual(p_cfg, Path(self.aw_home).resolve())

            # 3. Environment variable overrides config
            env_home = os.path.join(self.tmp_dir, "env_aw_home")
            os.environ["AW_HOME"] = env_home
            p_env, src_env = config.get_aw_home()
            self.assertEqual(p_env, Path(env_home).resolve())
            self.assertIn("environment variable", src_env)

            # 4. Explicit flag overrides environment variable
            flag_home = os.path.join(self.tmp_dir, "flag_aw_home")
            p_flag, src_flag = config.get_aw_home(explicit_flag=flag_home)
            self.assertEqual(p_flag, Path(flag_home).resolve())
            self.assertIn("--aw-home flag", src_flag)

    def test_origin_hint_normalization_and_redaction(self):
        """Test origin URL normalization and credential/token redaction."""
        # Strips credentials & tokens
        self.assertEqual(
            normalize_origin_hint(
                "https://user:secret-token123@github.com/org/repo.git"
            ),
            "github.com/org/repo",
        )

        # Strips SSH format
        self.assertEqual(
            normalize_origin_hint("git@github.com:org/repo.git"),
            "github.com/org/repo",
        )

        # Strips query params and fragment
        self.assertEqual(
            normalize_origin_hint("https://github.com/org/repo.git?token=abc#L10"),
            "github.com/org/repo",
        )

    def test_git_common_dir_probe(self):
        """Test git rev-parse --git-common-dir probe on git repo."""
        common_dir = get_git_common_dir(self.target_repo)
        self.assertIsNotNone(common_dir)
        self.assertTrue(os.path.isabs(common_dir))

    def test_stable_project_id_generation(self):
        """Project ID must be deterministic, opaque, and prefixed with clean slug."""
        pid1, slug1 = generate_project_id(self.target_repo)
        pid2, slug2 = generate_project_id(self.target_repo)
        self.assertEqual(pid1, pid2)
        self.assertEqual(slug1, "myrepo")
        self.assertTrue(pid1.startswith("myrepo-"))

    def test_atomic_registry_save_and_load(self):
        """Test atomic registry save with locking and fsync."""
        reg_file = os.path.join(self.aw_home, "config", "registry.json")
        register_or_update_project(
            self.target_repo, self.aw_home, project_id="myrepo-123456"
        )

        reg_data = load_registry(reg_file)
        self.assertIn("myrepo-123456", reg_data["projects"])
        self.assertEqual(
            reg_data["projects"]["myrepo-123456"]["target_paths"][0],
            Path(self.target_repo).resolve().as_posix(),
        )

    def test_negative_two_projects_shared_origin_no_auto_attach(self):
        """NEGATIVE TEST: Two projects with the same origin URL MUST NOT auto-attach!"""
        # Register Repo A (a real repo sharing the origin)
        repo_a = os.path.join(self.tmp_dir, "repo_a")
        self._git_init(repo_a, origin="https://github.com/org/shared-repo.git")
        register_or_update_project(repo_a, self.aw_home, project_id="repo-a-111111")

        # Manually set origin hint on entry_a
        reg_file = os.path.join(self.aw_home, "config", "registry.json")
        reg_data = load_registry(reg_file)
        reg_data["projects"]["repo-a-111111"]["origin_hint"] = (
            "github.com/org/shared-repo"
        )
        save_registry(reg_data, reg_file)

        # Create Repo B: a SEPARATE real clone with the SAME origin URL
        repo_b = os.path.join(self.tmp_dir, "repo_b")
        self._git_init(repo_b, origin="https://github.com/org/shared-repo.git")

        # Search for project from Repo B
        match_res = find_project(repo_b, aw_home=self.aw_home)

        # MUST NOT auto-attach Repo B to repo-a-111111!
        self.assertIsNone(
            match_res.entry, "Repo B was falsely auto-attached based on origin URL!"
        )
        self.assertTrue(
            match_res.ambiguous, "Match result should be flagged ambiguous!"
        )
        self.assertIsNotNone(
            match_res.candidate_hint, "Candidate hint should be provided for display!"
        )
        self.assertEqual(match_res.candidate_hint.project_id, "repo-a-111111")

    def test_path_security_boundaries(self):
        """Test registry security refusal for traversal and unsafe containment."""
        with self.assertRaises(RegistrySecurityError):
            _check_registry_path_security(self.aw_home, "../../etc/passwd")

        with self.assertRaises(RegistrySecurityError):
            _check_registry_path_security(self.aw_home, self.aw_home)

    def test_cli_project_status_json(self):
        """Test `aw project status --json` via CLI invocation."""
        res = support.run_cli(
            "project",
            "status",
            "--repo",
            self.target_repo,
            "--json",
            cwd=Path(__file__).parent.parent,
        )
        self.assertEqual(res.returncode, 0, f"CLI error: {res.stderr}")
        data = json.loads(res.stdout)
        data_dict = data.get("data", data)
        self.assertIn("target_repo", data_dict)
        self.assertIn("effective_aw_home", data_dict)

    def test_cli_project_attach_and_move(self):
        """Test `aw project attach` and `aw project move` CLI commands."""
        pid = "testproj-999999"
        # Attach with --yes
        res1 = support.run_cli(
            "project",
            "attach",
            pid,
            "--repo",
            self.target_repo,
            "--yes",
            cwd=Path(__file__).parent.parent,
        )
        self.assertEqual(res1.returncode, 0, f"Attach CLI error: {res1.stderr}")

        # Verify status matches attached pid
        res2 = support.run_cli(
            "project",
            "status",
            "--repo",
            self.target_repo,
            "--json",
            cwd=Path(__file__).parent.parent,
        )
        data = json.loads(res2.stdout)
        data_dict = data.get("data", data)
        self.assertTrue(data_dict["matched"])
        self.assertEqual(data_dict["project_entry"]["project_id"], pid)

        # Move to new path
        new_repo = os.path.join(self.tmp_dir, "newrepo")
        self._git_init(new_repo)
        res3 = support.run_cli(
            "project",
            "move",
            pid,
            new_repo,
            "--yes",
            cwd=Path(__file__).parent.parent,
        )
        self.assertEqual(res3.returncode, 0, f"Move CLI error: {res3.stderr}")

    def test_registry_federation_name_list_and_prune(self):
        """Test federation_name persistence/clearing, legacy loading, list, and prune."""
        entry = register_or_update_project(
            self.target_repo,
            self.aw_home,
            project_id="myrepo-fed001",
            federation_name="my-repo",
        )
        self.assertEqual(entry.federation_name, "my-repo")

        # Preserve federation_name when None is passed
        entry2 = register_or_update_project(
            self.target_repo,
            self.aw_home,
            project_id="myrepo-fed001",
            federation_name=None,
        )
        self.assertEqual(entry2.federation_name, "my-repo")

        # Clear federation_name when "" is passed
        entry3 = register_or_update_project(
            self.target_repo,
            self.aw_home,
            project_id="myrepo-fed001",
            federation_name="",
        )
        self.assertIsNone(entry3.federation_name)

        # Reject invalid federation_name
        with self.assertRaises(ValueError):
            register_or_update_project(
                self.target_repo,
                self.aw_home,
                project_id="myrepo-fed001",
                federation_name="Invalid_Name",
            )

        # Add a dead-only entry and a mixed live+dead entry, then prune
        dead_repo = os.path.join(self.tmp_dir, "dead_repo")
        self._git_init(dead_repo)
        register_or_update_project(
            dead_repo, self.aw_home, project_id="dead-000001", federation_name="dead"
        )
        mixed_dead = os.path.join(self.tmp_dir, "mixed_dead")
        self._git_init(mixed_dead)
        register_or_update_project(
            mixed_dead, self.aw_home, project_id="myrepo-fed001", federation_name="live"
        )
        shutil.rmtree(dead_repo)
        shutil.rmtree(mixed_dead)

        listed = {
            info.entry.project_id: info
            for info in list_registered_projects(aw_home=self.aw_home)
        }
        self.assertFalse(listed["dead-000001"].any_exists)
        self.assertTrue(listed["myrepo-fed001"].any_exists)

        pruned = prune_registry(aw_home=self.aw_home)
        self.assertEqual([e.project_id for e in pruned], ["dead-000001"])
        remaining_ids = {
            info.entry.project_id
            for info in list_registered_projects(aw_home=self.aw_home)
        }
        self.assertEqual(remaining_ids, {"myrepo-fed001"})


if __name__ == "__main__":
    unittest.main()
