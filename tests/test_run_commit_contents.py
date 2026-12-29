"""Behavioral tests for RUN-COMMIT-CONTENTS verification and finalize_precheck wiring (29huc-saj30).

Exercises `ipd_lifecycle.verify_run_commit_contents` and `ipd_lifecycle.finalize_precheck` on real
temporary Git repositories across all six required scenarios:
  1. Matching trailered commit path union passes (single commit, multi-commit union, implicit paths).
  2. Trailered commit containing an extra unrelated path fails with RUN-COMMIT-CONTENTS naming the
     offending commit SHA.
  3. Missing owned path from trailered commits fails with RUN-COMMIT-CONTENTS.
  4. Broken parentage (non-ancestor `base_head`) fails with RUN-COMMIT-CONTENTS.
  5. Foreign-only trailered commits with zero unknown commits and non-empty `owned_paths` fail closed.
  6. Legacy untrailered commits and mixed trailered/untrailered commits do not false-fail.
"""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

from agent_workflows import ipd_lifecycle as LC
from tests import support
from tests.record_builder import RecordBuilder


def _git(root: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_git(root: Path) -> None:
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "t@e.com")
    _git(root, "config", "user.name", "T")
    (root / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")


def _mark_plan_completed(plan_path: Path) -> Path:
    t = plan_path.read_text(encoding="utf-8")
    t = t.replace("- [ ] E-01 ", "- [x] E-01 ", 1).replace(
        "  - Execution state: pending", "  - Execution state: performed", 1
    )
    t = (
        t.replace("- [ ] V-01 validates E-01", "- [x] V-01 validates E-01", 1)
        .replace(
            "  - Observed evidence:\n", "  - Observed evidence: done, verified.\n", 1
        )
        .replace("  - Result: pending", "  - Result: pass", 1)
    )
    plan_path.write_text(t, encoding="utf-8")
    return plan_path


def _commit_files(
    root: Path,
    files: dict[str, str],
    message: str,
    *,
    item_id6: str | None = None,
    run_id: str = "run-20261229T000000Z-1",
) -> str:
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        _git(root, "add", rel)
    full_msg = message
    if item_id6 is not None:
        full_msg = f"{message}\n\nAW-Run: {run_id}\nAW-Item: {item_id6}"
    _git(root, "commit", "-q", "-m", full_msg)
    return _git(root, "rev-parse", "HEAD")


class TestRunCommitContents(unittest.TestCase):
    """Behavioral verification of verify_run_commit_contents and finalize_precheck."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _init_git(self.root)
        (self.root / "agent_workflows").mkdir()
        (self.root / "tests").mkdir()
        self.plan_id = "abc123"
        self.plan = _mark_plan_completed(
            Path(
                RecordBuilder(self.root).plan(
                    plan_id=self.plan_id,
                    set_name="demo",
                    order=1,
                    when="2026-12-29",
                    slug="demo",
                    status="approved",
                    approval="2026-12-29, human: approved",
                    readiness="go-pending-approval",
                    scope_paths="agent_workflows/demo.py, tests/test_demo.py",
                )
            )
        )
        self.plan_rel = str(self.plan.relative_to(self.root)).replace("\\", "/")
        (self.root / "agent_workflows" / "demo.py").write_text("x\n", encoding="utf-8")
        (self.root / "tests" / "test_demo.py").write_text("x\n", encoding="utf-8")
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "-m", "init")
        res = LC.begin(self.root, self.plan, "opencode/test", timestamp="t")
        self.assertEqual(res.exit_code, LC.EXIT_OK, res.message)
        self.base_head = _git(self.root, "rev-parse", "HEAD")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_01_matching_trailered_commit_union_passes(self) -> None:
        """Scenario 1: trailered commits whose non-implicit path union equals owned_paths pass."""
        sha1 = _commit_files(
            self.root,
            {"agent_workflows/demo.py": "v2\n"},
            "update demo",
            item_id6=self.plan_id,
        )
        sha2 = _commit_files(
            self.root,
            {
                "tests/test_demo.py": "v2\n",
                self.plan_rel: self.plan.read_text(encoding="utf-8") + "\n",
            },
            "update test and plan",
            item_id6=self.plan_id,
        )

        # Direct predicate check (including explicit head_ref)
        direct = LC.verify_run_commit_contents(
            self.root,
            base_head=self.base_head,
            plan_id6=self.plan_id,
            owned_paths=("agent_workflows/demo.py", "tests/test_demo.py"),
            head_ref="HEAD",
            plan_rel=self.plan_rel,
        )
        self.assertTrue(direct.ok, direct.detail)
        self.assertEqual(direct.extra_paths, ())
        self.assertEqual(direct.missing_paths, ())
        self.assertEqual(set(direct.commit_shas), {sha1, sha2})

        # Through finalize_precheck
        exit_code, msg, evidence, findings = LC.finalize_precheck(self.root, self.plan)
        self.assertEqual(exit_code, LC.EXIT_OK, msg)
        self.assertEqual(findings, ())
        self.assertTrue(evidence["commit_contents"]["ok"])
        self.assertEqual(set(evidence["commit_contents"]["commit_shas"]), {sha1, sha2})

    def test_02_extra_unrelated_path_fails_with_offending_sha(self) -> None:
        """Scenario 2: trailered commit touching an extra path fails naming the offending SHA."""
        sha_clean = _commit_files(
            self.root,
            {"agent_workflows/demo.py": "v2\n"},
            "in-scope commit",
            item_id6=self.plan_id,
        )
        sha_bad = _commit_files(
            self.root,
            {"tests/test_demo.py": "v2\n", "unrelated.txt": "leak\n"},
            "commit with unrelated path",
            item_id6=self.plan_id,
        )

        # Direct predicate check against the expected action-owned delta
        direct = LC.verify_run_commit_contents(
            self.root,
            base_head=self.base_head,
            plan_id6=self.plan_id,
            owned_paths=("agent_workflows/demo.py", "tests/test_demo.py"),
            plan_rel=self.plan_rel,
        )
        self.assertFalse(direct.ok)
        self.assertEqual(direct.extra_paths, ("unrelated.txt",))
        self.assertEqual(direct.missing_paths, ())
        self.assertIn(sha_bad, direct.commit_shas)
        self.assertNotIn(sha_clean, direct.commit_shas)
        self.assertIn(sha_bad, direct.detail)
        self.assertIn("unrelated.txt", direct.detail)

        # Through finalize_precheck: revert unrelated.txt in a foreign commit so net diff omits it
        # while the owned commit sha_bad still contains unrelated.txt in history.
        (self.root / "unrelated.txt").unlink()
        _git(self.root, "rm", "-q", "unrelated.txt")
        _git(
            self.root,
            "commit",
            "-q",
            "-m",
            "cleanup unrelated\n\nAW-Run: run-20261229T000000Z-2\nAW-Item: zzz999",
        )

        exit_code, msg, evidence, findings = LC.finalize_precheck(self.root, self.plan)
        self.assertEqual(exit_code, LC.EXIT_FINDINGS)
        self.assertFalse(evidence["commit_contents"]["ok"])
        self.assertEqual(evidence["commit_contents"]["extra_paths"], ["unrelated.txt"])
        self.assertIn(sha_bad, evidence["commit_contents"]["commit_shas"])
        self.assertTrue(
            any(
                f.startswith("[RUN-COMMIT-CONTENTS]") and sha_bad in f for f in findings
            ),
            f"expected RUN-COMMIT-CONTENTS finding naming {sha_bad}, got {findings}",
        )
        self.assertIn("[RUN-COMMIT-CONTENTS]", msg)

    def test_03_missing_owned_path_fails_with_run_commit_contents(self) -> None:
        """Scenario 3: owned path absent from plan's trailered commits fails RUN-COMMIT-CONTENTS."""
        sha_owned = _commit_files(
            self.root,
            {"agent_workflows/demo.py": "v2\n"},
            "owned demo change",
            item_id6=self.plan_id,
        )
        # Foreign commit modifies the second declared path
        _commit_files(
            self.root,
            {"tests/test_demo.py": "foreign-edit\n"},
            "foreign test change",
            item_id6="zzz999",
        )

        # Direct predicate check
        direct = LC.verify_run_commit_contents(
            self.root,
            base_head=self.base_head,
            plan_id6=self.plan_id,
            owned_paths=("agent_workflows/demo.py", "tests/test_demo.py"),
            plan_rel=self.plan_rel,
        )
        self.assertFalse(direct.ok)
        self.assertEqual(direct.extra_paths, ())
        self.assertEqual(direct.missing_paths, ("tests/test_demo.py",))
        self.assertEqual(direct.commit_shas, (sha_owned,))
        self.assertIn("tests/test_demo.py", direct.detail)

        # Through finalize_precheck
        exit_code, msg, evidence, findings = LC.finalize_precheck(self.root, self.plan)
        self.assertEqual(exit_code, LC.EXIT_FINDINGS)
        self.assertFalse(evidence["commit_contents"]["ok"])
        self.assertEqual(
            evidence["commit_contents"]["missing_paths"], ["tests/test_demo.py"]
        )
        self.assertTrue(
            any(
                f.startswith("[RUN-COMMIT-CONTENTS]") and "tests/test_demo.py" in f
                for f in findings
            ),
            f"expected RUN-COMMIT-CONTENTS finding naming missing path, got {findings}",
        )
        self.assertIn("[RUN-COMMIT-CONTENTS]", msg)

    def test_04_broken_parentage_non_ancestor_base_head_fails(self) -> None:
        """Scenario 4: base_head not an ancestor of head_ref fails unconditionally."""
        # Create an orphan branch whose HEAD does not descend from self.base_head
        _git(self.root, "checkout", "-q", "--orphan", "unreconciled")
        _git(self.root, "add", "-A")
        _git(
            self.root,
            "commit",
            "-q",
            "-m",
            f"orphan root\n\nAW-Run: run-20261229T000000Z-1\nAW-Item: {self.plan_id}",
        )

        # Direct predicate check
        direct = LC.verify_run_commit_contents(
            self.root,
            base_head=self.base_head,
            plan_id6=self.plan_id,
            owned_paths=("agent_workflows/demo.py",),
            plan_rel=self.plan_rel,
        )
        self.assertFalse(direct.ok)
        self.assertIn("not an ancestor", direct.detail)

        # Through finalize_precheck (receipt still points to old self.base_head)
        exit_code, msg, evidence, findings = LC.finalize_precheck(self.root, self.plan)
        self.assertEqual(exit_code, LC.EXIT_FINDINGS)
        self.assertFalse(evidence["commit_contents"]["ok"])
        self.assertTrue(
            any(
                f.startswith("[RUN-COMMIT-CONTENTS]") and "not an ancestor" in f
                for f in findings
            ),
            f"expected RUN-COMMIT-CONTENTS parentage failure, got {findings}",
        )
        self.assertIn("[RUN-COMMIT-CONTENTS]", msg)

    def test_05_foreign_only_trailered_commits_fail_closed(self) -> None:
        """Scenario 5: zero owned commits + foreign-only trailered commits + non-empty owned_paths fails closed."""
        _commit_files(
            self.root,
            {"agent_workflows/demo.py": "v2\n"},
            "foreign commit on declared path",
            item_id6="zzz999",
        )

        # Direct predicate check
        direct = LC.verify_run_commit_contents(
            self.root,
            base_head=self.base_head,
            plan_id6=self.plan_id,
            owned_paths=("agent_workflows/demo.py",),
            plan_rel=self.plan_rel,
        )
        self.assertFalse(direct.ok)
        self.assertEqual(direct.missing_paths, ("agent_workflows/demo.py",))
        self.assertIn("foreign-trailered", direct.detail)

        # Through finalize_precheck
        exit_code, msg, evidence, findings = LC.finalize_precheck(self.root, self.plan)
        self.assertEqual(exit_code, LC.EXIT_FINDINGS)
        self.assertFalse(evidence["commit_contents"]["ok"])
        self.assertEqual(
            evidence["commit_contents"]["missing_paths"], ["agent_workflows/demo.py"]
        )
        self.assertTrue(
            any(f.startswith("[RUN-COMMIT-CONTENTS]") for f in findings),
            f"expected RUN-COMMIT-CONTENTS refusal, got {findings}",
        )
        self.assertIn("[RUN-COMMIT-CONTENTS]", msg)

    def test_06_legacy_untrailered_and_mixed_commits_do_not_false_fail(self) -> None:
        """Scenario 6: legacy untrailered commits and mixed trailered/untrailered history pass."""
        # Case 6a: purely untrailered commit (legacy compatibility)
        _commit_files(
            self.root,
            {"agent_workflows/demo.py": "v2\n"},
            "legacy untrailered in-scope commit",
            item_id6=None,
        )
        direct_legacy = LC.verify_run_commit_contents(
            self.root,
            base_head=self.base_head,
            plan_id6=self.plan_id,
            owned_paths=("agent_workflows/demo.py",),
            plan_rel=self.plan_rel,
        )
        self.assertTrue(direct_legacy.ok, direct_legacy.detail)

        exit_code, msg, evidence, findings = LC.finalize_precheck(self.root, self.plan)
        self.assertEqual(exit_code, LC.EXIT_OK, msg)
        self.assertEqual(findings, ())
        self.assertTrue(evidence["commit_contents"]["ok"])

        # Case 6b: add a foreign trailered commit alongside the untrailered commit (unknown > 0)
        _commit_files(
            self.root,
            {"foreign_other.py": "other\n"},
            "foreign commit alongside untrailered",
            item_id6="zzz999",
        )
        direct_unknown_plus_foreign = LC.verify_run_commit_contents(
            self.root,
            base_head=self.base_head,
            plan_id6=self.plan_id,
            owned_paths=("agent_workflows/demo.py",),
            plan_rel=self.plan_rel,
        )
        self.assertTrue(
            direct_unknown_plus_foreign.ok, direct_unknown_plus_foreign.detail
        )

        exit_code2, msg2, evidence2, findings2 = LC.finalize_precheck(
            self.root, self.plan
        )
        self.assertEqual(exit_code2, LC.EXIT_OK, msg2)
        self.assertEqual(findings2, ())
        self.assertTrue(evidence2["commit_contents"]["ok"])

        # Case 6c: add an owned trailered commit on top of untrailered history (mixed commits)
        sha_owned = _commit_files(
            self.root,
            {"tests/test_demo.py": "v2\n"},
            "owned trailered commit in mixed history",
            item_id6=self.plan_id,
        )
        exit_code3, msg3, evidence3, findings3 = LC.finalize_precheck(
            self.root, self.plan
        )
        self.assertEqual(exit_code3, LC.EXIT_OK, msg3)
        self.assertEqual(findings3, ())
        self.assertTrue(evidence3["commit_contents"]["ok"])
        self.assertEqual(evidence3["commit_contents"]["commit_shas"], [sha_owned])


if __name__ == "__main__":
    unittest.main()
