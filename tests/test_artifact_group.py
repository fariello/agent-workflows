"""Tests for universal artifact group CLI support (IPD grouptypes-01, 10wuh-beg11).

Restored for backlog 22xem-raq70 (findings 73zom-mat56) from 19313eed^. All tests restored; retained in explicit-path tier.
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

from agent_workflows import artifact_meta, cli
from agent_workflows.migrations import chain as _chain
from tests.record_builder import RecordBuilder, assert_field


class TestArtifactGroup(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="aw_test_group_"))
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
        _chain.write_metadata_schema(self.tmp_dir, 2)

    def _run(self, argv: list[str]) -> tuple[int, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                rc = cli.main(argv + ["--dir", str(self.tmp_dir)])
            except SystemExit as e:
                rc = int(e.code or 0)
        return rc, out.getvalue() + err.getvalue()

    def test_group_backlog_preview_and_apply(self):
        bkl = RecordBuilder(self.tmp_dir).backlog(
            id6="bk1234",
            when="2026-08-23",
            set="oldset",
            order=1,
            slug="task",
            status="open",
            summary="Task",
        )
        assert isinstance(bkl, Path)

        ref_doc = RecordBuilder(self.tmp_dir).plan(
            id6="pl1234",
            when="2026-08-23",
            set="planset",
            order=1,
            slug="ref",
            status="draft",
            body="Citing 20260823-oldset-01-bk1234-task.backlog.md here.\n",
        )
        assert isinstance(ref_doc, Path)

        subprocess.run(["git", "add", "-A"], cwd=self.tmp_dir, check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=self.tmp_dir, check=True)

        # 1. Preview with --rename
        rc, out = self._run(
            ["group", "backlog", "bk1234", "--set", "newgrp", "--rename"]
        )
        self.assertEqual(rc, 0)
        self.assertTrue(bkl.exists())
        self.assertIn("would rename", out)
        self.assertIn("would set metadata Set: newgrp", out)

        # 2. Apply with --rename
        rc, out = self._run(
            ["group", "backlog", "bk1234", "--set", "newgrp", "--rename", "--apply"]
        )
        self.assertEqual(rc, 0)
        self.assertFalse(bkl.exists())
        new_bkl = self.backlog_dir / "20260823-newgrp-01-bk1234-task.backlog.md"
        self.assertTrue(new_bkl.exists())
        assert_field(new_bkl, "set", "newgrp")
        assert_field(new_bkl, "id", "bk1234")

        # Reference rewritten
        self.assertIn(
            "20260823-newgrp-01-bk1234-task.backlog.md",
            ref_doc.read_text(encoding="utf-8"),
        )

    def test_group_backlog_metadata_only(self):
        bkl = RecordBuilder(self.tmp_dir).backlog(
            id6="bk1234",
            when="2026-08-23",
            set="oldset",
            order=1,
            slug="task",
            status="open",
            summary="Task",
        )
        assert isinstance(bkl, Path)
        subprocess.run(["git", "add", "-A"], cwd=self.tmp_dir, check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=self.tmp_dir, check=True)

        rc, out = self._run(
            ["group", "backlog", "bk1234", "--set", "newgrp", "--apply"]
        )
        self.assertEqual(rc, 0)
        self.assertTrue(bkl.exists())  # file not renamed
        assert_field(bkl, "set", "newgrp")
        self.assertIn("set Set: newgrp in ", out)

    def test_group_specs_injects_set(self):
        ctx = artifact_meta.legacy_context(self.tmp_dir)
        artifact_meta.create(
            "sp1234",
            "spec",
            {"title": "Feature", "status": "draft", "set": "sp1234", "order": 1},
            "# Feature\n\nSpec body.\n",
            destination="specs/20260823-1430-01-spec.spec.md",
            project_context=ctx,
            dry_run=False,
        )
        spec = self.specs_dir / "20260823-1430-01-spec.spec.md"
        subprocess.run(["git", "add", "-A"], cwd=self.tmp_dir, check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=self.tmp_dir, check=True)

        rc, out = self._run(
            ["group", "specs", "20260823-1430-01-spec", "--set", "specgrp", "--apply"]
        )
        self.assertEqual(rc, 0, out)
        assert_field(spec, "set", "specgrp")

    def test_group_walkthroughs_injects_set(self):
        ctx = artifact_meta.legacy_context(self.tmp_dir)
        artifact_meta.create(
            "wt1234",
            "walkthrough",
            {"set": "demo", "order": 1, "target_id": "abc123"},
            "# Walkthrough\n\nBody.\n",
            destination="walkthroughs/20260823-migration-walkthrough.md",
            project_context=ctx,
            dry_run=False,
        )
        wt = self.walkthroughs_dir / "20260823-migration-walkthrough.md"
        subprocess.run(["git", "add", "-A"], cwd=self.tmp_dir, check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=self.tmp_dir, check=True)

        rc, out = self._run(
            ["group", "walkthroughs", "20260823-migration", "--set", "wtgrp", "--apply"]
        )
        self.assertEqual(rc, 0, out)
        assert_field(wt, "set", "wtgrp")

    def test_group_prompts_with_order(self):
        pr = RecordBuilder(self.tmp_dir).prompt(
            id6="pr1234",
            when="2026-08-23",
            set="oldset",
            order=1,
            slug="prompt",
        )
        assert isinstance(pr, Path)
        subprocess.run(["git", "add", "-A"], cwd=self.tmp_dir, check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=self.tmp_dir, check=True)

        rc, out = self._run(
            [
                "group",
                "prompts",
                "pr1234",
                "--set",
                "newpr",
                "--order",
                "5",
                "--rename",
                "--apply",
            ]
        )
        self.assertEqual(rc, 0, out)
        self.assertFalse(pr.exists())
        new_pr = self.prompts_dir / "20260823-newpr-05-pr1234-prompt.prompt.md"
        self.assertTrue(new_pr.exists())
        state = artifact_meta.read(
            "pr1234", project_context=artifact_meta.legacy_context(self.tmp_dir)
        )
        self.assertEqual(state.fields["set"], "newpr")
        self.assertEqual(state.fields["order"], 5)

    def test_group_roadmaps_injects_set(self):
        ctx = artifact_meta.legacy_context(self.tmp_dir)
        artifact_meta.create(
            "rm1234",
            "roadmap",
            {"set": "demo", "order": 1, "target_id": "abc123"},
            "# Roadmap\n\nBody.\n",
            destination="roadmaps/20260823-roadmap.roadmap.md",
            project_context=ctx,
            dry_run=False,
        )
        subprocess.run(["git", "add", "-A"], cwd=self.tmp_dir, check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=self.tmp_dir, check=True)

        rc, out = self._run(
            ["group", "roadmaps", "20260823-roadmap", "--set", "rdgrp", "--apply"]
        )
        self.assertEqual(rc, 0, out)
        state = artifact_meta.read("rm1234", project_context=ctx)
        self.assertEqual(state.fields["set"], "rdgrp")

    def test_group_releases(self):
        rel = RecordBuilder(self.tmp_dir).release(
            version="2.0.0",
            id6="re1234",
            when="2026-08-23",
            status="planned",
            set="oldrel",
            order=1,
            slug="rel-2-0",
        )
        assert isinstance(rel, Path)
        ref_doc = RecordBuilder(self.tmp_dir).plan(
            id6="pl1234",
            when="2026-08-23",
            set="planset",
            order=1,
            slug="ref",
            status="draft",
            body="Citing 20260823-oldrel-01-re1234-rel-2-0.release.md here.\n",
        )
        assert isinstance(ref_doc, Path)
        subprocess.run(["git", "add", "-A"], cwd=self.tmp_dir, check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=self.tmp_dir, check=True)

        # 1. Preview with --rename
        rc, out = self._run(
            ["group", "releases", "re1234", "--set", "newrel", "--rename"]
        )
        self.assertEqual(rc, 0, out)
        self.assertTrue(rel.exists())
        self.assertIn("would rename", out)
        self.assertIn("would set metadata Set: newrel", out)

        # 2. Apply with --rename
        rc, out = self._run(
            ["group", "releases", "re1234", "--set", "newrel", "--rename", "--apply"]
        )
        self.assertEqual(rc, 0, out)
        self.assertFalse(rel.exists())
        new_rel = self.releases_dir / "20260823-newrel-01-re1234-rel-2-0.release.md"
        self.assertTrue(new_rel.exists())
        assert_field(new_rel, "set", "newrel")
        assert_field(new_rel, "id", "re1234")
        self.assertIn("renamed ", out)
        self.assertIn("set Set: newrel in ", out)
        self.assertIn(
            "20260823-newrel-01-re1234-rel-2-0.release.md",
            ref_doc.read_text(encoding="utf-8"),
        )

        # 3. Apply metadata-only update (no --rename)
        rc, out = self._run(
            ["group", "releases", "re1234", "--set", "relnext", "--apply"]
        )
        self.assertEqual(rc, 0, out)
        self.assertTrue(new_rel.exists())
        assert_field(new_rel, "set", "relnext")
        self.assertIn("set Set: relnext in ", out)

        # 4. Inject - Set: into a release without existing Set
        ctx = artifact_meta.legacy_context(self.tmp_dir)
        artifact_meta.create(
            "re5678",
            "release",
            {"version": "2.1.0", "status": "planned"},
            "# Release 2.1.0\n",
            destination="releases/20260823-re5678-release-2-1.release.md",
            project_context=ctx,
            dry_run=False,
        )
        rel_no_set = self.releases_dir / "20260823-re5678-release-2-1.release.md"
        subprocess.run(["git", "add", "-A"], cwd=self.tmp_dir, check=True)
        subprocess.run(
            ["git", "commit", "-qm", "add release no set"], cwd=self.tmp_dir, check=True
        )

        rc, out = self._run(
            ["group", "releases", "re5678", "--set", "relinj", "--apply"]
        )
        self.assertEqual(rc, 0, out)
        assert_field(rel_no_set, "set", "relinj")
        self.assertIn("set Set: relinj in ", out)

    def test_group_comms_is_unsupported(self):
        rc, out = self._run(["group", "comms", "c12345", "--set", "foo"])
        self.assertEqual(rc, 2)
        self.assertIn("not supported for comms", out)


@pytest.mark.core
class TestGroupNormalizedSelectors(unittest.TestCase):
    """Covers 13nor-yaz62 E-08 / V-08 for aw group: -s/--sid/-d narrowing, --new-date, and --help."""

    def test_group_help_lists_new_date_and_selector_date_distinctly(self) -> None:
        import argparse

        parser = cli._build_parser()
        sub_actions = [
            a for a in parser._actions if isinstance(a, argparse._SubParsersAction)
        ]
        group_parser = sub_actions[0].choices["group"]
        help_txt = group_parser.format_help()
        self.assertIn("--new-date", help_txt)
        self.assertTrue(
            any("-d" in ln and "--date" in ln for ln in help_txt.splitlines()),
            help_txt,
        )

    def test_group_narrows_with_date_and_writes_new_date(self) -> None:
        import json
        from unittest.mock import patch

        tmp = Path(tempfile.mkdtemp(prefix="aw_group_sel_"))
        self.addCleanup(lambda: shutil.rmtree(tmp, ignore_errors=True))
        subprocess.run(["git", "init", "-q"], cwd=tmp, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=tmp, check=True)
        subprocess.run(["git", "config", "user.email", "t@e.com"], cwd=tmp, check=True)
        rb = RecordBuilder(tmp)
        r_2026 = rb.research(
            id6="rs0001",
            when="2026-06-15",
            set="origset",
            order=1,
            slug="new-doc",
            status="active",
            research_kind="research-report",
            summary="doc 2026",
        )
        r_2025 = rb.research(
            id6="rs0002",
            when="2025-05-10",
            set="origset",
            order=2,
            slug="old-doc",
            status="active",
            research_kind="research-report",
            summary="doc 2025",
        )
        assert isinstance(r_2026, Path) and isinstance(r_2025, Path)
        subprocess.run(["git", "add", "-A"], cwd=tmp, check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=tmp, check=True)

        # Preview with -d 2026 --new-date 20261201 in --json mode keeps -d 2026 in reconstructed --apply command
        out_buf = io.StringIO()
        argv_sim = [
            "aw",
            "group",
            "research",
            "origset",
            "--set",
            "newset",
            "-d",
            "2026",
            "--new-date",
            "20261201",
            "--json",
            "--dir",
            str(tmp),
        ]
        with patch("sys.argv", argv_sim), redirect_stdout(out_buf), redirect_stderr(
            io.StringIO()
        ):
            rc_prev = cli.main(argv_sim[1:])
        self.assertEqual(rc_prev, 0, out_buf.getvalue())
        payload = json.loads(out_buf.getvalue())
        next_cmds = [a.get("command", "") for a in payload.get("next_actions", [])]
        self.assertTrue(
            any(
                "-d 2026" in cmd and "--new-date 20261201" in cmd and "--apply" in cmd
                for cmd in next_cmds
            ),
            next_cmds,
        )

        # Apply with -d 2026 --new-date 20261201: moves ONLY rs0001 to 20261201-newset-..., leaves rs0002 untouched
        apply_buf = io.StringIO()
        with redirect_stdout(apply_buf), redirect_stderr(apply_buf):
            rc_app = cli.main(
                [
                    "group",
                    "research",
                    "origset",
                    "--set",
                    "newset",
                    "-d",
                    "2026",
                    "--new-date",
                    "20261201",
                    "--apply",
                    "--no-commit",
                    "--dir",
                    str(tmp),
                ]
            )
        self.assertEqual(rc_app, 0, apply_buf.getvalue())
        self.assertFalse(r_2026.exists())
        self.assertTrue(
            r_2025.exists(), "2025 doc must not be moved when filtered by -d 2026"
        )
        res_dir = tmp / ".aw" / "records" / "research"
        moved = list(res_dir.glob("20261201-newset-*-rs0001-*.md"))
        self.assertEqual(len(moved), 1, list(res_dir.glob("*.md")))


if __name__ == "__main__":
    unittest.main()
