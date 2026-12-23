"""Behavioral tests for framework-owned skill pruning during install (backlog 44tub-rit17).

Drives ``engine.install_into_repo`` against ``SOURCE_WORKFLOWS`` in temporary repositories
and verifies that user-authored files under ``.agents/skills/`` survive installs while
stale framework-owned skill files are pruned (and edited recorded skills are preserved
with a warning).
"""

from __future__ import annotations

import io
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import pytest

from agent_workflows import engine, manifest
from agent_workflows.install_wizard import (
    persist_project_policy,
    resolve_policy_noninteractive,
)
from tests.repo_template import copy_template_repo
from tests.support import SOURCE_WORKFLOWS, init_repo

_USER_SKILL_MD = (
    "---\n"
    "name: my-own\n"
    "description: Custom user skill for local repository tasks.\n"
    "---\n\n"
    "# Skill: my-own\n\n"
    "User-authored instructions.\n"
)
_USER_SKILL_NOTES = "# Notes\n\nReference notes written by the user.\n"
_STALE_SKILL_ORIGINAL = (
    "---\n"
    "name: old-demo\n"
    "description: Retired demonstration skill.\n"
    "---\n\n"
    "# Skill: old-demo\n\n"
    "Original framework content.\n"
)
_STALE_SKILL_EDITED = (
    "---\n"
    "name: old-edited\n"
    "description: Retired demonstration skill.\n"
    "---\n\n"
    "# Skill: old-edited\n\n"
    "Manually edited content kept by the user.\n"
)


def _install(
    repo: Path, *, yes: bool = False, dry_run: bool = False
) -> tuple[dict, str]:
    buf = io.StringIO()
    with redirect_stdout(buf):
        result = engine.install_into_repo(
            repo,
            SOURCE_WORKFLOWS,
            yes=yes,
            dry_run=dry_run,
            no_color=True,
        )
    return result, buf.getvalue()


def _write_user_skill(repo: Path) -> tuple[Path, Path]:
    skill_md = repo / ".agents" / "skills" / "my-own" / "SKILL.md"
    notes_md = repo / ".agents" / "skills" / "my-own" / "reference" / "notes.md"
    skill_md.parent.mkdir(parents=True, exist_ok=True)
    notes_md.parent.mkdir(parents=True, exist_ok=True)
    skill_md.write_text(_USER_SKILL_MD, encoding="utf-8")
    notes_md.write_text(_USER_SKILL_NOTES, encoding="utf-8")
    return skill_md, notes_md


class SkillPruneOwnershipTests(unittest.TestCase):
    """Install prune under .agents/skills/ removes only framework-owned skill files."""

    _template_td: tempfile.TemporaryDirectory[str]
    _installed_git_template: Path

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls._template_td = tempfile.TemporaryDirectory()
        repo = init_repo(Path(cls._template_td.name) / "installed_git")
        result, _ = _install(repo, yes=True)
        assert result["use_git"] is True
        cls._installed_git_template = repo

    @classmethod
    def tearDownClass(cls) -> None:
        cls._template_td.cleanup()
        super().tearDownClass()

    def _clone_installed_git_repo(self, dest: Path) -> Path:
        shutil.copytree(self._installed_git_template, dest, symlinks=True)
        return dest

    def _assert_user_skill_survives(
        self, repo: Path, *, expect_git: bool, preinstalled: bool
    ) -> None:
        if not preinstalled:
            first_result, _ = _install(repo, yes=True)
            self.assertEqual(first_result["use_git"], expect_git)

        skill_md, notes_md = _write_user_skill(repo)
        expected_skill_bytes = skill_md.read_bytes()
        expected_notes_bytes = notes_md.read_bytes()

        for yes_flag in (False, True):
            result, _ = _install(repo, yes=yes_flag)
            self.assertEqual(result["use_git"], expect_git)
            self.assertTrue(skill_md.is_file())
            self.assertTrue(notes_md.is_file())
            self.assertEqual(skill_md.read_bytes(), expected_skill_bytes)
            self.assertEqual(notes_md.read_bytes(), expected_notes_bytes)
            self.assertFalse(
                any(
                    entry.startswith(".agents/skills/my-own/")
                    for entry in result["pruned"]
                ),
                result["pruned"],
            )
            mf = manifest.load(manifest.resolve_manifest_path(repo))
            self.assertIsNone(mf.recorded_hash(".agents/skills/my-own/SKILL.md"))
            self.assertIsNone(
                mf.recorded_hash(".agents/skills/my-own/reference/notes.md")
            )

    def test_case1_user_skill_survives_git_repo(self) -> None:
        """Case 1 (git): user skill files survive installs with yes=False and yes=True."""
        with tempfile.TemporaryDirectory() as td:
            repo = self._clone_installed_git_repo(Path(td) / "repo")
            self._assert_user_skill_survives(repo, expect_git=True, preinstalled=True)

    def test_case1_user_skill_survives_non_git_dir(self) -> None:
        """Case 1 (non-git): user skill files survive installs with yes=False and yes=True."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "plain"
            repo.mkdir()
            self._assert_user_skill_survives(repo, expect_git=False, preinstalled=False)

    @pytest.mark.core
    def test_case2_user_skill_survives_dry_run(self) -> None:
        """Case 2: dry-run install reports no pruned entry for a user skill."""
        with tempfile.TemporaryDirectory() as td:
            repo = self._clone_installed_git_repo(Path(td) / "repo")
            skill_md, notes_md = _write_user_skill(repo)

            result, _ = _install(repo, yes=False, dry_run=True)
            self.assertFalse(
                any(
                    entry.startswith(".agents/skills/my-own/")
                    for entry in result["pruned"]
                ),
                result["pruned"],
            )
            self.assertTrue(skill_md.is_file())
            self.assertTrue(notes_md.is_file())

    @pytest.mark.core
    def test_case3_recorded_stale_framework_skill_is_pruned(self) -> None:
        """Case 3: an unmodified stale skill recorded in the manifest is pruned silently."""
        with tempfile.TemporaryDirectory() as td:
            repo = self._clone_installed_git_repo(Path(td) / "repo")

            rel = ".agents/skills/old-demo/SKILL.md"
            stale_path = repo / rel
            stale_path.parent.mkdir(parents=True, exist_ok=True)
            stale_path.write_text(_STALE_SKILL_ORIGINAL, encoding="utf-8")

            mf_path = manifest.resolve_manifest_path(repo)
            mf = manifest.load(mf_path)
            mf.record(rel, _STALE_SKILL_ORIGINAL, kind="file")
            manifest.save(mf, mf_path)

            result, output = _install(repo, yes=False)
            self.assertFalse(stale_path.exists())
            self.assertFalse((repo / ".agents" / "skills" / "old-demo").exists())
            self.assertTrue(
                any(entry.startswith(rel + " [") for entry in result["pruned"]),
                result["pruned"],
            )
            self.assertNotIn("has manual modifications", output)

            mf_after = manifest.load(mf_path)
            self.assertIsNone(mf_after.recorded_hash(rel))

    def test_case4_user_modified_recorded_stale_skill_is_preserved(self) -> None:
        """Case 4: a recorded stale skill edited by the user is kept with a warning."""
        with tempfile.TemporaryDirectory() as td:
            repo = self._clone_installed_git_repo(Path(td) / "repo")

            rel = ".agents/skills/old-edited/SKILL.md"
            stale_path = repo / rel
            stale_path.parent.mkdir(parents=True, exist_ok=True)
            stale_path.write_text(_STALE_SKILL_EDITED, encoding="utf-8")

            mf_path = manifest.resolve_manifest_path(repo)
            mf = manifest.load(mf_path)
            mf.record(rel, _STALE_SKILL_ORIGINAL, kind="file")
            manifest.save(mf, mf_path)

            result, output = _install(repo, yes=False)
            self.assertTrue(stale_path.is_file())
            self.assertEqual(
                stale_path.read_text(encoding="utf-8"), _STALE_SKILL_EDITED
            )
            self.assertFalse(
                any(entry.startswith(rel) for entry in result["pruned"]),
                result["pruned"],
            )
            self.assertIn(f"Warning: {rel} has manual modifications", output)

    def test_case5_unrecorded_leftover_in_generated_package_is_pruned(self) -> None:
        """Case 5: an unrecorded leftover inside a generated skill package is pruned."""
        with tempfile.TemporaryDirectory() as td:
            repo = self._clone_installed_git_repo(Path(td) / "repo")

            rel = ".agents/skills/verify/scripts/verify_digest.py"
            leftover = repo / rel
            leftover.parent.mkdir(parents=True, exist_ok=True)
            leftover.write_text(
                "# legacy script dropped by IPD 64pew-gep81\n", encoding="utf-8"
            )

            result, _ = _install(repo, yes=False)
            self.assertFalse(leftover.exists())
            self.assertTrue(
                any(entry.startswith(rel + " [") for entry in result["pruned"]),
                result["pruned"],
            )
            self.assertTrue(
                (repo / ".agents" / "skills" / "verify" / "SKILL.md").is_file()
            )

    def test_case6_idempotence_after_user_skill_and_stale_prune(self) -> None:
        """Case 6: a follow-up install after pruning a stale skill prunes nothing."""
        with tempfile.TemporaryDirectory() as td:
            repo = self._clone_installed_git_repo(Path(td) / "repo")

            skill_md, notes_md = _write_user_skill(repo)

            stale_rel = ".agents/skills/old-demo/SKILL.md"
            stale_path = repo / stale_rel
            stale_path.parent.mkdir(parents=True, exist_ok=True)
            stale_path.write_text(_STALE_SKILL_ORIGINAL, encoding="utf-8")
            mf_path = manifest.resolve_manifest_path(repo)
            mf = manifest.load(mf_path)
            mf.record(stale_rel, _STALE_SKILL_ORIGINAL, kind="file")
            manifest.save(mf, mf_path)

            first_prune_result, _ = _install(repo, yes=False)
            self.assertTrue(
                any(
                    entry.startswith(stale_rel + " [")
                    for entry in first_prune_result["pruned"]
                ),
                first_prune_result["pruned"],
            )
            self.assertFalse(stale_path.exists())

            followup_result, _ = _install(repo, yes=False)
            self.assertEqual(followup_result["pruned"], [])
            self.assertTrue(skill_md.is_file())
            self.assertTrue(notes_md.is_file())

    def test_case7_user_skill_survives_clean_delta_install(self) -> None:
        """Case 7: user skill files survive a clean-delta install."""
        env_keys = ("AW_HOME", "HOME", "XDG_CONFIG_HOME")
        saved_env = {key: os.environ.get(key) for key in env_keys}
        try:
            with tempfile.TemporaryDirectory() as td:
                base = Path(td).resolve()
                home = base / "home"
                aw_home = home / ".aw"
                xdg = home / ".config"
                home.mkdir()
                aw_home.mkdir()
                xdg.mkdir()

                os.environ["HOME"] = str(home)
                os.environ["AW_HOME"] = str(aw_home)
                os.environ["XDG_CONFIG_HOME"] = str(xdg)

                repo = copy_template_repo(base / "repo_clean")
                policy = resolve_policy_noninteractive(
                    str(repo),
                    explicit_preset="completely-clean-target",
                    explicit_aw_home=str(aw_home),
                )
                persist_project_policy(str(repo), policy)

                first_result, _ = _install(repo, yes=True)
                self.assertTrue(first_result["clean_delta"])

                user_skill = repo / ".agents" / "skills" / "my-own" / "SKILL.md"
                user_skill.parent.mkdir(parents=True, exist_ok=True)
                user_skill.write_text(_USER_SKILL_MD, encoding="utf-8")
                expected_bytes = user_skill.read_bytes()

                second_result, _ = _install(repo, yes=False)
                self.assertTrue(user_skill.is_file())
                self.assertEqual(user_skill.read_bytes(), expected_bytes)
                self.assertFalse(
                    any(
                        entry.startswith(".agents/skills/my-own/")
                        for entry in second_result["pruned"]
                    ),
                    second_result["pruned"],
                )
        finally:
            for key, original in saved_env.items():
                if original is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = original


if __name__ == "__main__":
    unittest.main()
