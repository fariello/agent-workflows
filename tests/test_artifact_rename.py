"""Tests for universal artifact rename CLI support (IPD renametypes-01, 97rez-qem49).

Restored for backlog 22xem-raq70 (findings 73zom-mat56) from 19313eed^. All tests restored.
"""

from __future__ import annotations

import io
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from agent_workflows import cli
from tests.record_builder import RecordBuilder, assert_field


class TestArtifactRename(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="aw_test_rename_"))
        self.addCleanup(lambda: shutil.rmtree(self.tmp_dir, ignore_errors=True))

        # Git-backed throwaway repo
        subprocess.run(["git", "init", "-q"], cwd=self.tmp_dir, check=True)
        subprocess.run(
            ["git", "config", "user.email", "test@example.com"],
            cwd=self.tmp_dir,
            check=True,
        )
        subprocess.run(
            ["git", "config", "user.name", "Tester"], cwd=self.tmp_dir, check=True
        )

        # Standard .aw layout
        self.records_dir = self.tmp_dir / ".aw" / "records"
        self.backlog_dir = self.records_dir / "backlog" / "open"
        self.specs_dir = self.records_dir / "specs"
        self.prompts_dir = self.records_dir / "prompts" / "pending"
        self.walkthroughs_dir = self.records_dir / "walkthroughs"
        self.roadmaps_dir = self.records_dir / "roadmaps"
        self.releases_dir = self.records_dir / "releases"
        self.plans_dir = self.records_dir / "plans" / "pending"

        for d in (
            self.backlog_dir,
            self.specs_dir,
            self.prompts_dir,
            self.walkthroughs_dir,
            self.roadmaps_dir,
            self.releases_dir,
            self.plans_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)

    def _run(self, argv: list[str]) -> tuple[int, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                rc = cli.main(argv + ["--dir", str(self.tmp_dir)])
            except SystemExit as e:
                rc = int(e.code or 0)
        return rc, out.getvalue() + err.getvalue()

    def test_rename_backlog_preview_and_apply(self):
        bkl = RecordBuilder(self.tmp_dir).backlog(
            id6="bk1234",
            when="2026-08-23",
            set="bklset",
            order=1,
            slug="old-task",
            status="open",
            summary="Old Task",
        )
        assert isinstance(bkl, Path)

        # Referencing doc in plans
        ref_doc = RecordBuilder(self.tmp_dir).plan(
            id6="pl1234",
            when="2026-08-23",
            set="planset",
            order=1,
            slug="ref",
            status="draft",
            body="Citing 20260823-bklset-01-bk1234-old-task.backlog.md here.\n",
        )
        assert isinstance(ref_doc, Path)

        subprocess.run(["git", "add", "-A"], cwd=self.tmp_dir, check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=self.tmp_dir, check=True)

        # 1. Preview
        rc, out = self._run(["rename", "backlog", "bk1234", "--slug", "new-shiny-task"])
        self.assertEqual(rc, 0)
        self.assertTrue(bkl.exists())
        self.assertIn("would rename", out)
        self.assertIn("would rewrite", out)

        # 2. Apply
        rc, out = self._run(
            ["rename", "backlog", "bk1234", "--slug", "new-shiny-task", "--apply"]
        )
        self.assertEqual(rc, 0)
        self.assertFalse(bkl.exists())
        new_bkl = (
            self.backlog_dir / "20260823-bklset-01-bk1234-new-shiny-task.backlog.md"
        )
        self.assertTrue(new_bkl.exists())
        assert_field(new_bkl, "id", "bk1234")

        # Inbound reference rewritten
        self.assertIn(
            "20260823-bklset-01-bk1234-new-shiny-task.backlog.md",
            ref_doc.read_text(encoding="utf-8"),
        )

    def test_rename_specs_legacy_timestamp(self):
        spec = self.specs_dir / "20260823-1430-01-old-spec.spec.md"
        spec.write_text(
            RecordBuilder().spec(
                title="Old Spec", when="2026-08-23", status="draft", text_only=True
            ),
            encoding="utf-8",
        )
        subprocess.run(["git", "add", "-A"], cwd=self.tmp_dir, check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=self.tmp_dir, check=True)

        rc, out = self._run(
            [
                "rename",
                "specs",
                "20260823-1430-01-old-spec",
                "--slug",
                "new-spec-slug",
                "--apply",
            ]
        )
        self.assertEqual(rc, 0)
        self.assertFalse(spec.exists())
        new_spec = self.specs_dir / "20260823-1430-01-new-spec-slug.spec.md"
        self.assertTrue(new_spec.exists())

    def test_rename_walkthroughs(self):
        wt = self.walkthroughs_dir / "20260823-old-migration-walkthrough.md"
        wt.write_text("# Walkthrough\n", encoding="utf-8")
        subprocess.run(["git", "add", "-A"], cwd=self.tmp_dir, check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=self.tmp_dir, check=True)

        rc, out = self._run(
            [
                "rename",
                "walkthroughs",
                "20260823-old-migration",
                "--slug",
                "new-migration",
                "--apply",
            ]
        )
        self.assertEqual(rc, 0)
        self.assertFalse(wt.exists())
        new_wt = self.walkthroughs_dir / "20260823-new-migration-walkthrough.md"
        self.assertTrue(new_wt.exists())

    def test_rename_prompts(self):
        pr = self.prompts_dir / "20260823-prmset-01-pr1234-old-prompt.prompt.md"
        pr.write_text(
            RecordBuilder().prompt(id6="pr1234", set="prmset", text_only=True),
            encoding="utf-8",
        )
        subprocess.run(["git", "add", "-A"], cwd=self.tmp_dir, check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=self.tmp_dir, check=True)

        rc, out = self._run(
            ["rename", "prompts", "pr1234", "--slug", "new-prompt", "--apply"]
        )
        self.assertEqual(rc, 0)
        self.assertFalse(pr.exists())
        new_pr = self.prompts_dir / "20260823-prmset-01-pr1234-new-prompt.prompt.md"
        self.assertTrue(new_pr.exists())

    @pytest.mark.core
    def test_rename_roadmaps(self):
        rm = self.roadmaps_dir / "20260823-old-roadmap.roadmap.md"
        rm.write_text("# Roadmap\n", encoding="utf-8")
        subprocess.run(["git", "add", "-A"], cwd=self.tmp_dir, check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=self.tmp_dir, check=True)

        rc, out = self._run(
            [
                "rename",
                "roadmaps",
                "20260823-old-roadmap",
                "--slug",
                "new-roadmap",
                "--apply",
            ]
        )
        self.assertEqual(rc, 0)
        self.assertFalse(rm.exists())
        new_rm = self.roadmaps_dir / "20260823-new-roadmap.roadmap.md"
        self.assertTrue(new_rm.exists())

    def test_rename_releases(self):
        rel = self.releases_dir / "20260823-rel123-01-rel123-v1-0-0.release.md"
        rel.write_text(
            RecordBuilder().release(
                id6="rel123", version="1.0.0", status="planned", text_only=True
            ),
            encoding="utf-8",
        )
        subprocess.run(["git", "add", "-A"], cwd=self.tmp_dir, check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=self.tmp_dir, check=True)

        rc, out = self._run(
            ["rename", "releases", "rel123", "--slug", "v1-1-0", "--apply"]
        )
        self.assertEqual(rc, 0)
        self.assertFalse(rel.exists())
        new_rel = self.releases_dir / "20260823-rel123-01-rel123-v1-1-0.release.md"
        self.assertTrue(new_rel.exists())

    @pytest.mark.core
    def test_rename_comms_is_unsupported(self):
        rc, out = self._run(["rename", "comms", "c12345", "--slug", "foo"])
        self.assertEqual(rc, 2)
        self.assertIn("not supported for comms", out)


@pytest.mark.core
class TestRenameNormalizedSelectors(unittest.TestCase):
    """Covers 13nor-yaz62 E-08 / V-08 for aw rename: --new-date and -d/--sid/-s narrowing."""

    def test_rename_research_with_new_date_and_date_filter(self) -> None:
        tmp = Path(tempfile.mkdtemp(prefix="aw_rename_sel_"))
        self.addCleanup(lambda: shutil.rmtree(tmp, ignore_errors=True))
        subprocess.run(["git", "init", "-q"], cwd=tmp, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=tmp, check=True)
        subprocess.run(["git", "config", "user.email", "t@e.com"], cwd=tmp, check=True)
        rb = RecordBuilder(tmp)
        r_2026 = rb.research(
            id6="rn0001",
            when="2026-06-15",
            set="rnset",
            order=1,
            slug="alpha-doc",
            status="active",
            research_kind="research-report",
            summary="doc 2026",
        )
        r_2025 = rb.research(
            id6="rn0002",
            when="2025-05-10",
            set="rnset",
            order=2,
            slug="beta-doc",
            status="active",
            research_kind="research-report",
            summary="doc 2025",
        )
        assert isinstance(r_2026, Path) and isinstance(r_2025, Path)
        subprocess.run(["git", "add", "-A"], cwd=tmp, check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=tmp, check=True)

        # Narrowing rnset by -d 2026 resolves uniquely to rn0001 and writes --new-date 20261201
        buf = io.StringIO()
        with redirect_stdout(buf), redirect_stderr(buf):
            rc = cli.main(
                [
                    "rename",
                    "research",
                    "rnset",
                    "-d",
                    "2026",
                    "--new-date",
                    "20261201",
                    "--slug",
                    "updated-doc",
                    "--apply",
                    "--no-commit",
                    "--dir",
                    str(tmp),
                ]
            )
        self.assertEqual(rc, 0, buf.getvalue())
        self.assertFalse(r_2026.exists())
        self.assertTrue(r_2025.exists())
        res_dir = tmp / ".aw" / "records" / "research"
        moved = list(res_dir.glob("20261201-rnset-*-rn0001-updated-doc*.md"))
        self.assertEqual(len(moved), 1, list(res_dir.glob("*.md")))


if __name__ == "__main__":
    unittest.main()
