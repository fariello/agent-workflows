"""Outcome tests for releases metadata field writes and CLI --from-backlog (IPD 82ren-buh20).

Verifies that ``blocks_release`` and ``from_backlog`` field writes through ``artifact_meta``:
1. Replace a normally-valued existing field.
2. Are idempotent on repeated calls with the same value.
3. Unset the field cleanly when cleared.

Verifies CLI refusals for unresolvable --from-backlog (E-05):
4. `aw ipd set` refuses an unresolvable backlog ID with nonzero exit, names it, and leaves file byte-identical.
5. `aw ipd set` with resolvable backlog ID writes From-Backlog and inherits Blocks-Release with notice.
6. `aw ipd set --from-backlog -` clears the field.
7. `aw specs set --status` refuses an unresolvable backlog ID with nonzero exit, names it, and leaves file byte-identical.
8. `aw specs set --status` with resolvable backlog ID writes From-Backlog and inherits Blocks-Release with notice.
9. `aw specs set --status --from-backlog -` clears the field.
10. Empty backlog corpus fail-safe: in a repo with no backlog tree, writing succeeds rather than refusing.

Tests outcomes and behavior only; does not inspect source code structure.
"""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Optional

from agent_workflows import artifact_meta
from tests.record_builder import RecordBuilder, assert_field, assert_no_field
from tests.support import run_cli


def _set_meta(
    repo_root: Path, id6: str, field: str, value: Optional[str]
) -> dict[str, object]:
    """Apply one field set (or, for '-'/None, one unset) through ``artifact_meta.append``."""
    event: dict[str, object] = (
        {"op": "unset", "fields": [field]}
        if value in (None, "-")
        else {"op": "set", "fields": {field: value}}
    )
    return artifact_meta.append(
        id6,
        [event],
        dry_run=False,
        project_context=artifact_meta.legacy_context(repo_root),
        actor={"tool": "aw set"},
    )


class TestSetBlocksReleaseLine(unittest.TestCase):
    """E-02 / V-01 / V-02: tests for the blocks_release value write through artifact_meta."""

    def test_blocks_release_normally_valued_replaced(self) -> None:
        """A normally-valued blocks_release field is replaced with the new value."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = Path(tmp)
            plan_path = Path(
                RecordBuilder(repo_root).plan(
                    title="Plan",
                    when="2026-09-30",
                    id6="aaaaaa",
                    status="draft",
                    blocks_release="old123",
                )
            )
            assert_field(plan_path, "blocks_release", "old123")
            res = _set_meta(repo_root, "aaaaaa", "blocks_release", "next")
            self.assertTrue(res.get("committed"))
            assert_field(plan_path, "blocks_release", "next")

    def test_blocks_release_idempotent(self) -> None:
        """Writing blocks_release twice with the same value preserves state and file bytes."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = Path(tmp)
            plan_path = Path(
                RecordBuilder(repo_root).plan(
                    title="Plan",
                    when="2026-09-30",
                    id6="aaaaaa",
                    status="draft",
                )
            )
            _set_meta(repo_root, "aaaaaa", "blocks_release", "next")
            first_bytes = plan_path.read_bytes()
            assert_field(plan_path, "blocks_release", "next")
            _set_meta(repo_root, "aaaaaa", "blocks_release", "next")
            self.assertEqual(plan_path.read_bytes(), first_bytes)
            assert_field(plan_path, "blocks_release", "next")

    def test_blocks_release_clear_dash_and_none(self) -> None:
        """'-' and None unset blocks_release and leave no residue."""
        for clear_val in ("-", None):
            with self.subTest(clear_val=clear_val):
                with tempfile.TemporaryDirectory() as tmp:
                    repo_root = Path(tmp)
                    plan_path = Path(
                        RecordBuilder(repo_root).plan(
                            title="Plan",
                            when="2026-09-30",
                            id6="aaaaaa",
                            status="draft",
                            blocks_release="next",
                        )
                    )
                    assert_field(plan_path, "blocks_release", "next")
                    res = _set_meta(repo_root, "aaaaaa", "blocks_release", clear_val)
                    self.assertTrue(res.get("committed"))
                    assert_no_field(plan_path, "blocks_release")
                    assert_field(plan_path, "status", "draft")


class TestSetFromBacklogLine(unittest.TestCase):
    """E-02 / V-01 / V-02: tests for the from_backlog value write through artifact_meta."""

    def test_from_backlog_normally_valued_replaced(self) -> None:
        """A normally-valued from_backlog field is replaced with the new value."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = Path(tmp)
            plan_path = Path(
                RecordBuilder(repo_root).plan(
                    title="Plan",
                    when="2026-09-30",
                    id6="abc123",
                    status="to-review",
                    from_backlog="old123",
                )
            )
            assert_field(plan_path, "from_backlog", "old123")
            res = _set_meta(repo_root, "abc123", "from_backlog", "zzz999")
            self.assertTrue(res.get("committed"))
            assert_field(plan_path, "from_backlog", "zzz999")

    def test_from_backlog_idempotent(self) -> None:
        """Writing from_backlog twice with the same value preserves state and file bytes."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = Path(tmp)
            plan_path = Path(
                RecordBuilder(repo_root).plan(
                    title="Plan",
                    when="2026-09-30",
                    id6="abc123",
                    status="to-review",
                )
            )
            _set_meta(repo_root, "abc123", "from_backlog", "zzz999")
            first_bytes = plan_path.read_bytes()
            assert_field(plan_path, "from_backlog", "zzz999")
            _set_meta(repo_root, "abc123", "from_backlog", "zzz999")
            self.assertEqual(plan_path.read_bytes(), first_bytes)
            assert_field(plan_path, "from_backlog", "zzz999")

    def test_from_backlog_clear_dash_and_none(self) -> None:
        """'-' and None unset from_backlog and leave no residue."""
        for clear_val in ("-", None):
            with self.subTest(clear_val=clear_val):
                with tempfile.TemporaryDirectory() as tmp:
                    repo_root = Path(tmp)
                    plan_path = Path(
                        RecordBuilder(repo_root).plan(
                            title="Plan",
                            when="2026-09-30",
                            id6="abc123",
                            status="to-review",
                            from_backlog="zzz999",
                        )
                    )
                    assert_field(plan_path, "from_backlog", "zzz999")
                    res = _set_meta(repo_root, "abc123", "from_backlog", clear_val)
                    self.assertTrue(res.get("committed"))
                    assert_no_field(plan_path, "from_backlog")
                    assert_field(plan_path, "status", "to-review")


def _setup_test_repo(root: Path, *, with_backlog: bool = True) -> dict[str, Path]:
    """Helper to initialize a temporary git repo with valid planned release, plan, and optional backlog/spec."""
    subprocess.run(["git", "init"], cwd=root, check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.name", "Tester"],
        cwd=root,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.email", "tester@example.com"],
        cwd=root,
        check=True,
        capture_output=True,
    )

    b = RecordBuilder(root)
    paths: dict[str, Path] = {}
    if with_backlog:
        bk_path = Path(
            b.backlog(
                id6="bkl001",
                when="2026-09-30",
                set="bkl001",
                order=1,
                slug="test-bug",
                status="open",
                priority="medium",
                work_kind="bug",
                blocks_release="relaaa",
                summary="Test bug",
                history=["- 2026-09-30 open (tester): created"],
            )
        )
        paths["backlog"] = bk_path

    rel_path = Path(
        b.release(
            version="1.0.0",
            id6="relaaa",
            when="2026-09-30",
            set="relaaa",
            order=1,
            slug="test-rel",
            status="planned",
            summary="Test Release",
            history=["- 2026-09-30 planned (tester): created"],
        )
    )
    paths["release"] = rel_path

    plan_path = Path(
        b.plan(
            when="2026-09-30",
            plan_role="child",
            scope_paths="test.py",
            item_dependencies="none",
            status="to-review",
            work_kind="bug",
            priority="medium",
            set="testset",
            order=1,
            slug="test-plan",
            id6="pln001",
            history=["- 2026-09-30 to-review (tester): created"],
        )
    )
    paths["plan"] = plan_path

    spec_path = Path(
        b.spec(
            title="Test Spec",
            when="2026-09-30",
            set="spc001",
            order=1,
            slug="test-spec",
            status="draft",
            id6="spc001",
            history=["- 2026-09-30 draft (tester): created"],
        )
    )
    paths["spec"] = spec_path

    subprocess.run(["git", "add", "-A"], cwd=root, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-m", "init repo"], cwd=root, check=True, capture_output=True
    )
    return paths


class TestCliIpdSetFromBacklog(unittest.TestCase):
    """E-05 / V-03 / V-05: aw ipd set --from-backlog CLI tests."""

    def test_cli_ipd_set_refuse_unresolvable_backlog_id(self) -> None:
        """An unresolvable backlog ID exits nonzero, names the value, and leaves the plan byte-identical."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = Path(tmp)
            paths = _setup_test_repo(repo_root)
            plan_path = paths["plan"]
            bytes_before = plan_path.read_bytes()

            proc = run_cli(
                "ipd",
                "set",
                "--dir",
                str(repo_root),
                "to-review",
                "pln001",
                "--from-backlog",
                "nosuch",
                "--yes",
                "--no-commit",
                cwd=repo_root,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("nosuch", proc.stdout + proc.stderr)
            bytes_after = plan_path.read_bytes()
            self.assertEqual(bytes_before, bytes_after)

    def test_cli_ipd_set_resolvable_backlog_id_writes_and_inherits_gate(self) -> None:
        """A resolvable backlog ID writes From-Backlog and inherits Blocks-Release with stdout notice."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = Path(tmp)
            paths = _setup_test_repo(repo_root)
            plan_path = paths["plan"]

            proc = run_cli(
                "ipd",
                "set",
                "--dir",
                str(repo_root),
                "to-review",
                "pln001",
                "--from-backlog",
                "bkl001",
                "--yes",
                "--no-commit",
                cwd=repo_root,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            self.assertIn("aw set: inherited - Blocks-Release: relaaa", proc.stdout)
            assert_field(plan_path, "from_backlog", "bkl001")
            assert_field(plan_path, "blocks_release", "relaaa")

    def test_cli_ipd_set_clear_from_backlog_with_dash(self) -> None:
        """`--from-backlog -` clears the From-Backlog field."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = Path(tmp)
            paths = _setup_test_repo(repo_root)
            plan_path = paths["plan"]

            res1 = run_cli(
                "ipd",
                "set",
                "--dir",
                str(repo_root),
                "to-review",
                "pln001",
                "--from-backlog",
                "bkl001",
                "--yes",
                "--no-commit",
                cwd=repo_root,
            )
            self.assertEqual(res1.returncode, 0, res1.stderr + res1.stdout)
            assert_field(plan_path, "from_backlog", "bkl001")

            proc = run_cli(
                "ipd",
                "set",
                "--dir",
                str(repo_root),
                "to-review",
                "pln001",
                "--from-backlog",
                "-",
                "--yes",
                "--no-commit",
                cwd=repo_root,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            assert_no_field(plan_path, "from_backlog")


class TestCliSpecsSetFromBacklog(unittest.TestCase):
    """E-05 / V-04 / V-05: aw specs set --status --from-backlog CLI tests (forked surface)."""

    def test_cli_specs_set_refuse_unresolvable_backlog_id(self) -> None:
        """An unresolvable backlog ID exits nonzero, names the value, and leaves the spec byte-identical."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = Path(tmp)
            paths = _setup_test_repo(repo_root)
            spec_path = paths["spec"]
            bytes_before = spec_path.read_bytes()

            proc = run_cli(
                "specs",
                "set",
                str(spec_path),
                "--status",
                "draft",
                "--from-backlog",
                "nosuch",
                "--message",
                "test unresolvable refusal",
                "--yes",
                "--no-commit",
                cwd=repo_root,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("nosuch", proc.stdout + proc.stderr)
            bytes_after = spec_path.read_bytes()
            self.assertEqual(bytes_before, bytes_after)

    def test_cli_specs_set_resolvable_backlog_id_writes_and_inherits_gate(self) -> None:
        """A resolvable backlog ID writes From-Backlog and inherits Blocks-Release with stdout notice."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = Path(tmp)
            paths = _setup_test_repo(repo_root)
            spec_path = paths["spec"]

            proc = run_cli(
                "specs",
                "set",
                str(spec_path),
                "--status",
                "draft",
                "--from-backlog",
                "bkl001",
                "--message",
                "test resolvable link",
                "--yes",
                "--no-commit",
                cwd=repo_root,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            self.assertIn(
                "aw specs set: inherited - Blocks-Release: relaaa", proc.stdout
            )
            assert_field(spec_path, "from_backlog", "bkl001")
            assert_field(spec_path, "blocks_release", "relaaa")

    def test_cli_specs_set_clear_from_backlog_with_dash(self) -> None:
        """`--from-backlog -` clears the From-Backlog field on specs set --status."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = Path(tmp)
            paths = _setup_test_repo(repo_root)
            spec_path = paths["spec"]

            res1 = run_cli(
                "specs",
                "set",
                str(spec_path),
                "--status",
                "draft",
                "--from-backlog",
                "bkl001",
                "--message",
                "test link before clear",
                "--yes",
                "--no-commit",
                cwd=repo_root,
            )
            self.assertEqual(res1.returncode, 0, res1.stderr + res1.stdout)
            assert_field(spec_path, "from_backlog", "bkl001")

            proc = run_cli(
                "specs",
                "set",
                str(spec_path),
                "--status",
                "draft",
                "--from-backlog",
                "-",
                "--message",
                "clear link",
                "--yes",
                "--no-commit",
                cwd=repo_root,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            assert_no_field(spec_path, "from_backlog")


class TestCliEmptyBacklogFailSafe(unittest.TestCase):
    """E-05 / V-05: Empty-set fail-safe tests."""

    def test_cli_empty_backlog_corpus_failsafe_allows_write(self) -> None:
        """In a repository with no backlog tree at all, a --from-backlog write succeeds rather
        than refusing (fail-safe for invisible corpus).

        NOTE ON DELIBERATE DIVERGENCE (F-12): on this same tree, releases.check_from_backlog
        reports the value as dangling at error, because that function has no empty-set guard
        and its own docstring records the asymmetry ('the less safe twin') and forbids
        harmonizing it away.
        """
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = Path(tmp)
            paths = _setup_test_repo(repo_root, with_backlog=False)
            plan_path = paths["plan"]

            proc = run_cli(
                "ipd",
                "set",
                "--dir",
                str(repo_root),
                "to-review",
                "pln001",
                "--from-backlog",
                "anyval",
                "--yes",
                "--no-commit",
                cwd=repo_root,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            assert_field(plan_path, "from_backlog", "anyval")


if __name__ == "__main__":
    unittest.main()
