"""Tests for worktree_lease memoization and inspection fast-paths (Set attperf, Order 01).

Stdlib unittest, verifies that memoize_worktrees executes git worktree list and branch queries
at most once per pass, and restores cache state cleanly upon exit.
"""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agent_workflows import check_engine, layout, worktree_lease
from tests.support import init_repo


class WorktreeLeaseMemoizationTests(unittest.TestCase):
    def test_registered_worktrees_memoized(self):
        """Test that within memoize_worktrees, git worktree list is called at most once."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            # Mock _git to record calls
            git_calls: list[list[str]] = []
            orig_git = worktree_lease._git

            def fake_git(r, args, **kwargs):
                git_calls.append(list(args))
                if args == ["worktree", "list", "--porcelain"]:
                    return (
                        0,
                        "worktree "
                        + str(repo)
                        + "\nHEAD abc1234\nbranch refs/heads/main\n\n",
                        "",
                    )
                if args[:2] == ["for-each-ref", "--format=%(refname) %(objectname)"]:
                    return 0, "refs/heads/main abc1234\n", ""
                if args == ["rev-parse", "HEAD"]:
                    return 0, "abc1234\n", ""
                return orig_git(r, args, **kwargs)

            with mock.patch.object(worktree_lease, "_git", side_effect=fake_git):
                # Before context manager, cache is None
                self.assertIsNone(worktree_lease._WORKTREE_CACHE)
                self.assertIsNone(worktree_lease._BRANCH_CACHE)

                with worktree_lease.memoize_worktrees(repo):
                    # During context manager, cache is populated
                    self.assertIsNotNone(worktree_lease._WORKTREE_CACHE)
                    self.assertIsNotNone(worktree_lease._BRANCH_CACHE)

                    wt_calls_before = sum(
                        1 for c in git_calls if c == ["worktree", "list", "--porcelain"]
                    )
                    self.assertEqual(wt_calls_before, 1)

                    # Call _registered_worktrees multiple times
                    reg1 = worktree_lease._registered_worktrees(repo)
                    reg2 = worktree_lease._registered_worktrees(repo)
                    self.assertIn("refs/heads/main", reg1)
                    self.assertEqual(reg1, reg2)

                    # No additional git worktree list calls occurred
                    wt_calls_after = sum(
                        1 for c in git_calls if c == ["worktree", "list", "--porcelain"]
                    )
                    self.assertEqual(wt_calls_after, 1)

                    # Calling inspect_lane for an absent lane uses cache fast-path without subprocesses
                    calls_before_inspect = len(git_calls)
                    state = worktree_lease.inspect_lane(repo, "nonexistent999")
                    self.assertEqual(state.state, worktree_lease.LANE_ABSENT)
                    self.assertFalse(state.branch_exists)
                    self.assertFalse(state.worktree_registered)
                    self.assertEqual(len(git_calls), calls_before_inspect)

                # After context manager exit, cache is cleanly cleared
                self.assertIsNone(worktree_lease._WORKTREE_CACHE)
                self.assertIsNone(worktree_lease._BRANCH_CACHE)
                self.assertIsNone(worktree_lease._HEAD_SHA_CACHE)


class WorktreeLeaseLayoutSeedingTests(unittest.TestCase):
    """Behavioral tests for gitignored layout artifact seeding in allocate_worktree."""

    def _git(self, cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", *args],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            check=True,
        )

    def test_allocate_worktree_seeds_matching_gitignored_layout_artifacts_on_create_and_adopt(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = init_repo(Path(td) / "repo")
            (repo / ".aw" / "system").mkdir(parents=True, exist_ok=True)
            (repo / ".aw" / ".gitignore").write_text(
                "worktrees/\nsystem/layout.json\nsystem/layout.schema.json\n",
                encoding="utf-8",
            )
            (repo / ".aw" / "system" / "VERSION").write_text(
                "2.0.0\n", encoding="utf-8"
            )
            self._git(repo, "add", ".aw/.gitignore", ".aw/system/VERSION")
            self._git(repo, "commit", "-qm", "track version and aw gitignore")

            model = layout.build_default_layout()
            (repo / ".aw" / "system" / "layout.json").write_text(
                model.to_json("2.0.0"), encoding="utf-8"
            )
            (repo / ".aw" / "system" / "layout.schema.json").write_text(
                model.to_schema_json(), encoding="utf-8"
            )

            handle = worktree_lease.allocate_worktree(repo, "lane-seed-create")
            self.assertEqual(handle.disposition, worktree_lease.DISPOSITION_CREATED)
            wt_json = handle.path / ".aw" / "system" / "layout.json"
            wt_schema = handle.path / ".aw" / "system" / "layout.schema.json"
            self.assertTrue(wt_json.is_file())
            self.assertTrue(wt_schema.is_file())
            self.assertEqual(
                self._git(handle.path, "status", "--porcelain").stdout.strip(), ""
            )
            self.assertEqual(check_engine.check_system_layout(handle.path), [])

            wt_json.unlink()
            self.assertFalse(wt_json.exists())

            adopted = worktree_lease.allocate_worktree(
                repo, "lane-seed-create", allow_adopt=True
            )
            self.assertEqual(adopted.disposition, worktree_lease.DISPOSITION_ADOPTED)
            self.assertTrue((adopted.path / ".aw" / "system" / "layout.json").is_file())
            self.assertEqual(
                self._git(adopted.path, "status", "--porcelain").stdout.strip(), ""
            )
            self.assertEqual(check_engine.check_system_layout(adopted.path), [])

    def test_allocate_worktree_skips_seeding_when_primary_layout_version_mismatches_base(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = init_repo(Path(td) / "repo")
            (repo / ".aw" / "system").mkdir(parents=True, exist_ok=True)
            (repo / ".aw" / ".gitignore").write_text(
                "worktrees/\nsystem/layout.json\nsystem/layout.schema.json\n",
                encoding="utf-8",
            )
            (repo / ".aw" / "system" / "VERSION").write_text(
                "1.0.0\n", encoding="utf-8"
            )
            self._git(repo, "add", ".aw/.gitignore", ".aw/system/VERSION")
            self._git(repo, "commit", "-qm", "commit v1")
            v1_sha = self._git(repo, "rev-parse", "HEAD").stdout.strip()

            (repo / ".aw" / "system" / "VERSION").write_text(
                "2.0.0\n", encoding="utf-8"
            )
            self._git(repo, "add", ".aw/system/VERSION")
            self._git(repo, "commit", "-qm", "commit v2")

            model = layout.build_default_layout()
            (repo / ".aw" / "system" / "layout.json").write_text(
                model.to_json("2.0.0"), encoding="utf-8"
            )
            (repo / ".aw" / "system" / "layout.schema.json").write_text(
                model.to_schema_json(), encoding="utf-8"
            )

            handle = worktree_lease.allocate_worktree(
                repo, "lane-old-base", base_commit=v1_sha
            )
            self.assertFalse((handle.path / ".aw" / "system" / "layout.json").exists())
            drift = check_engine.check_system_layout(handle.path)
            self.assertEqual(len(drift), 1, drift)
            self.assertEqual(drift[0].rule, "check.system-layout-missing")
            self.assertEqual(drift[0].severity, "info")

    def test_allocate_worktree_skips_seeding_when_layout_paths_not_gitignored(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = init_repo(Path(td) / "repo")
            (repo / ".aw" / "system").mkdir(parents=True, exist_ok=True)
            (repo / ".aw" / "system" / "VERSION").write_text(
                "2.0.0\n", encoding="utf-8"
            )
            self._git(repo, "add", ".aw/system/VERSION")
            self._git(repo, "commit", "-qm", "commit version without aw gitignore")

            model = layout.build_default_layout()
            (repo / ".aw" / "system" / "layout.json").write_text(
                model.to_json("2.0.0"), encoding="utf-8"
            )
            (repo / ".aw" / "system" / "layout.schema.json").write_text(
                model.to_schema_json(), encoding="utf-8"
            )

            handle = worktree_lease.allocate_worktree(repo, "lane-no-ignore")
            self.assertFalse((handle.path / ".aw" / "system" / "layout.json").exists())
            self.assertEqual(
                self._git(handle.path, "status", "--porcelain").stdout.strip(), ""
            )


if __name__ == "__main__":
    unittest.main()
