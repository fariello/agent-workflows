"""Unit and functional tests for `aw search` command options:
-s/--status multi-filtering, -S short format, -t/--type multi-filtering,
and -F/--full entire artifact body search.
"""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from agent_workflows import cli

import pytest
from tests.record_builder import RecordBuilder

pytestmark = pytest.mark.core


class SearchOptionsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)

        # Create record directories
        self.plans_dir = self.repo / ".aw" / "records" / "plans" / "pending"
        self.plans_exec_dir = self.repo / ".aw" / "records" / "plans" / "executed"
        self.specs_dir = self.repo / ".aw" / "records" / "specs"
        self.backlog_dir = self.repo / ".aw" / "records" / "backlog"
        self.research_dir = self.repo / ".aw" / "records" / "research"
        self.prompts_dir = self.repo / ".aw" / "records" / "prompts"

        for d in (
            self.plans_dir,
            self.plans_exec_dir,
            self.specs_dir,
            self.backlog_dir,
            self.research_dir,
            self.prompts_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)

        # 1. Plan approved with unique metadata keyword ALPHA_SECRET and body keyword BETA_BODY
        RecordBuilder(self.repo).plan(
            title="Sample Plan Title ALPHA_SECRET",
            id6="pln001",
            status="approved",
            disposition="pending",
            when="2026-09-01",
            set="testplan",
            order=1,
            slug="sample-plan",
            body="## Context\n\nThis is body text containing BETA_BODY.",
        )

        # 2. Plan executed
        RecordBuilder(self.repo).plan(
            title="Executed Plan Title ALPHA_SECRET",
            id6="pln002",
            status="executed",
            disposition="executed",
            when="2026-09-01",
            set="testplan",
            order=2,
            slug="executed-plan",
            body="## Context\n\nExecuted plan body text with BETA_BODY.",
        )

        # 3. Spec to-review
        RecordBuilder(self.repo).spec(
            title="Sample Spec Title ALPHA_SECRET",
            id6="spc001",
            status="to-review",
            disposition="to-review",
            when="2026-09-01",
            set="spc001",
            order=1,
            slug="sample-spec",
            body="## Requirements\n\nRequirements body containing BETA_BODY.",
        )

        # 4. Spec draft
        RecordBuilder(self.repo).spec(
            title="Draft Spec Title ALPHA_SECRET",
            id6="spc002",
            status="draft",
            disposition="draft",
            when="2026-09-01",
            set="spc002",
            order=1,
            slug="draft-spec",
            body="## Requirements\n\nDraft requirements body containing BETA_BODY.",
        )

        # 5. Backlog open
        RecordBuilder(self.repo).backlog(
            id6="bkl001",
            status="open",
            disposition="open",
            when="2026-09-01",
            set="bkl001",
            order=1,
            slug="sample-backlog",
            summary="Sample Backlog Title ALPHA_SECRET",
            body="## Details\n\nBacklog body text containing BETA_BODY.",
        )

        # 6. Backlog done
        RecordBuilder(self.repo).backlog(
            id6="bkl002",
            status="done",
            disposition="done",
            when="2026-09-01",
            set="bkl002",
            order=1,
            slug="done-backlog",
            summary="Done Backlog Title ALPHA_SECRET",
            body="## Details\n\nDone body text containing BETA_BODY.",
        )

        # 7. Research reference
        RecordBuilder(self.repo).research(
            id6="res001",
            status="reference",
            when="2026-09-01",
            set="res001",
            order=0,
            slug="sample-survey",
            research_kind="survey",
            summary="Research summary with ALPHA_SECRET",
            body="# Research Survey\n\n## Findings\n\nResearch body text containing BETA_BODY.\n",
        )

        # 8. Prompt
        RecordBuilder(self.repo).prompt(
            id6="prm001",
            status="pending",
            disposition="pending",
            when="2026-09-01",
            set="prm001",
            order=1,
            slug="sample-prompt",
            short_description="Sample Prompt ALPHA_SECRET",
            body="# Prompt: Sample Prompt ALPHA_SECRET\n\n## Prompt\n\nPrompt body containing BETA_BODY.\n",
        )

    def tearDown(self):
        self.tmp.cleanup()

    def _run(self, *argv: str) -> tuple[int, str]:
        buf = io.StringIO()
        with redirect_stdout(buf), redirect_stderr(buf):
            rc = cli.main(list(argv) + ["--dir", str(self.repo)])
        return rc, buf.getvalue()

    def test_status_filter_comma_separated(self):
        """1. --status / -s with comma-separated list returns ONLY matching statuses."""
        rc, out = self._run(
            "search", "-s", "open,to-review,pending,approved", "--paths", "ALPHA_SECRET"
        )
        self.assertEqual(rc, 0)
        lines = [line.strip() for line in out.strip().split("\n") if line.strip()]
        self.assertEqual(len(lines), 4)
        # Should include pln001 (approved), spc001 (to-review), bkl001 (open), prm001 (pending)
        self.assertTrue(any("pln001" in entry for entry in lines))
        self.assertTrue(any("spc001" in entry for entry in lines))
        self.assertTrue(any("bkl001" in entry for entry in lines))
        self.assertTrue(any("prm001" in entry for entry in lines))
        # Must NOT include pln002 (executed), spc002 (draft), bkl002 (done), res001 (reference)
        self.assertFalse(any("pln002" in entry for entry in lines))
        self.assertFalse(any("spc002" in entry for entry in lines))
        self.assertFalse(any("bkl002" in entry for entry in lines))
        self.assertFalse(any("res001" in entry for entry in lines))

    def test_status_filter_repeated_flags(self):
        """1. --status / -s with multiple flags."""
        rc, out = self._run(
            "search", "-s", "open", "-s", "approved", "--paths", "ALPHA_SECRET"
        )
        self.assertEqual(rc, 0)
        lines = [line.strip() for line in out.strip().split("\n") if line.strip()]
        self.assertEqual(len(lines), 2)
        self.assertTrue(any("pln001" in entry for entry in lines))
        self.assertTrue(any("bkl001" in entry for entry in lines))

    def test_status_normalization_hyphens_and_underscores(self):
        """Status filters handle to-review and to_review identically."""
        rc1, out1 = self._run("search", "-s", "to-review", "--paths", "ALPHA_SECRET")
        rc2, out2 = self._run("search", "-s", "to_review", "--paths", "ALPHA_SECRET")
        self.assertEqual(rc1, 0)
        self.assertEqual(rc2, 0)
        self.assertEqual(out1, out2)
        self.assertIn("spc001", out1)

    def test_short_flag_uppercase_S(self):
        """2. --short should have -S as the one-letter arg."""
        rc, out = self._run("search", "-s", "approved", "--short", "ALPHA_SECRET")
        self.assertEqual(rc, 0)
        self.assertIn("approved", out)
        self.assertIn("pln001", out)
        # Verify attention-format row
        self.assertTrue(out.strip().startswith("-"))

    def test_type_filter_comma_separated(self):
        """3. --type / -t accepts comma-separated types."""
        rc, out = self._run("search", "-t", "plan,prompt", "--paths", "ALPHA_SECRET")
        self.assertEqual(rc, 0)
        lines = [line.strip() for line in out.strip().split("\n") if line.strip()]
        # pln001, pln002, and prm001
        self.assertEqual(len(lines), 3)
        self.assertTrue(any("pln001" in entry for entry in lines))
        self.assertTrue(any("pln002" in entry for entry in lines))
        self.assertTrue(any("prm001" in entry for entry in lines))
        self.assertFalse(any("spc001" in entry for entry in lines))
        self.assertFalse(any("bkl001" in entry for entry in lines))
        self.assertFalse(any("res001" in entry for entry in lines))

    def test_type_filter_repeated_flags(self):
        """3. --type / -t accepts repeated flags."""
        rc, out = self._run(
            "search", "-t", "spec", "-t", "backlog", "--paths", "ALPHA_SECRET"
        )
        self.assertEqual(rc, 0)
        lines = [line.strip() for line in out.strip().split("\n") if line.strip()]
        self.assertEqual(len(lines), 4)
        self.assertTrue(any("spc001" in entry for entry in lines))
        self.assertTrue(any("spc002" in entry for entry in lines))
        self.assertTrue(any("bkl001" in entry for entry in lines))
        self.assertTrue(any("bkl002" in entry for entry in lines))
        self.assertFalse(any("pln001" in entry for entry in lines))

    def test_type_filter_with_aliases(self):
        """3. --type / -t supports aliases like ipd and bk."""
        rc, out = self._run("search", "-t", "ipd,bk", "--paths", "ALPHA_SECRET")
        self.assertEqual(rc, 0)
        lines = [line.strip() for line in out.strip().split("\n") if line.strip()]
        self.assertEqual(len(lines), 4)
        self.assertTrue(any("pln001" in entry for entry in lines))
        self.assertTrue(any("bkl001" in entry for entry in lines))

    def test_type_flag_with_positional_pattern(self):
        """3. When -t is specified, positional arguments are the search pattern."""
        rc, out = self._run("search", "-t", "plans", "ALPHA_SECRET", "--paths")
        self.assertEqual(rc, 0)
        lines = [line.strip() for line in out.strip().split("\n") if line.strip()]
        self.assertEqual(len(lines), 2)
        self.assertTrue(any("pln001" in entry for entry in lines))
        self.assertTrue(any("pln002" in entry for entry in lines))

    def test_default_search_only_filename_and_metadata(self):
        """4. Without --full / -F, search matches filename and metadata, not body."""
        # ALPHA_SECRET is in metadata/title -> matches without -F
        rc, out = self._run("search", "--paths", "ALPHA_SECRET")
        self.assertEqual(rc, 0)
        self.assertIn("pln001", out)

        # BETA_BODY is only in the body sections (under ##) -> should NOT match without -F
        rc_body, out_body = self._run("search", "BETA_BODY")
        self.assertEqual(rc_body, 1)
        self.assertIn("no matching lines for 'BETA_BODY'", out_body)

    def test_full_search_with_F_flag(self):
        """4. With --full / -F, search searches entire artifact body."""
        rc, out = self._run("search", "-F", "--paths", "BETA_BODY")
        self.assertEqual(rc, 0)
        lines = [line.strip() for line in out.strip().split("\n") if line.strip()]
        # All 8 documents contain BETA_BODY in their body
        self.assertEqual(len(lines), 8)

    def test_full_flag_long_form(self):
        """4. --full works identically to -F."""
        rc, out = self._run("search", "--full", "--paths", "BETA_BODY")
        self.assertEqual(rc, 0)
        lines = [line.strip() for line in out.strip().split("\n") if line.strip()]
        self.assertEqual(len(lines), 8)

    def test_filename_match_without_F(self):
        """4. Filename matches are found even if token is not in file content."""
        # 'sample-plan' is in the filename of pln001
        rc, out = self._run("search", "-t", "plan", "--paths", "sample-plan")
        self.assertEqual(rc, 0)
        self.assertIn("pln001", out)

    def test_combined_type_status_and_full(self):
        """Combined test with -t, -s, and -F."""
        rc, out = self._run(
            "search",
            "-t",
            "plan",
            "-s",
            "approved",
            "-F",
            "--paths",
            "BETA_BODY",
        )
        self.assertEqual(rc, 0)
        lines = [line.strip() for line in out.strip().split("\n") if line.strip()]
        self.assertEqual(len(lines), 1)
        self.assertIn("pln001", lines[0])

    def test_json_output_filters_metadata(self):
        """JSON output contains status and full in filters data when supplied."""
        rc, out = self._run(
            "search",
            "-t",
            "plan",
            "-s",
            "approved,to-review",
            "-F",
            "--json",
            "BETA_BODY",
        )
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertEqual(data["command"], "search")
        self.assertEqual(data["status"], "clean")
        self.assertIn("status", data["data"]["filters"])
        self.assertEqual(data["data"]["filters"]["full"], True)
        self.assertEqual(data["data"]["filters"]["type"], "plans")
        self.assertEqual(data["data"]["filters"]["pattern"], "BETA_BODY")

    def test_status_not_filter(self):
        """Negative status filter --status-not excludes matching artifacts."""
        # Without status-not, ALPHA_SECRET matches both pln001 and pln002
        rc, out = self._run("search", "-t", "plan", "--paths", "ALPHA_SECRET")
        self.assertEqual(rc, 0)
        lines = [line.strip() for line in out.strip().split("\n") if line.strip()]
        self.assertEqual(len(lines), 2)

        # With --status-not executed, only pln001 matches
        rc_not, out_not = self._run(
            "search",
            "-t",
            "plan",
            "--paths",
            "--status-not",
            "executed",
            "ALPHA_SECRET",
        )
        self.assertEqual(rc_not, 0)
        lines_not = [
            line.strip() for line in out_not.strip().split("\n") if line.strip()
        ]
        self.assertEqual(len(lines_not), 1)
        self.assertIn("pln001", lines_not[0])

        # Comma-separated --status-not approved,executed excludes both
        rc_both, out_both = self._run(
            "search",
            "-t",
            "plan",
            "--paths",
            "--status-not",
            "approved,executed",
            "ALPHA_SECRET",
        )
        self.assertEqual(rc_both, 1)
        self.assertIn("no matching lines for 'ALPHA_SECRET'", out_both)

    def test_status_not_json_metadata(self):
        """JSON output contains status_not in filters data when supplied."""
        rc, out = self._run(
            "search",
            "-t",
            "plan",
            "--status-not",
            "executed",
            "--json",
            "ALPHA_SECRET",
        )
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertEqual(data["command"], "search")
        self.assertEqual(data["status"], "clean")
        self.assertIn("status_not", data["data"]["filters"])
        self.assertEqual(data["data"]["filters"]["status_not"], ["executed"])

    def test_normalized_selector_flags_on_search(self):
        """Covers 13nor-yaz62 E-07 / V-07: -p high, -S done, -T backlog, --sid, --short, --paths."""
        # Give pln001 high priority and pln002 low priority via a fresh repo so we test -p high cleanly.
        tmp2 = tempfile.TemporaryDirectory()
        try:
            repo2 = Path(tmp2.name)
            rb = RecordBuilder(repo2)
            rb.plan(
                title="Target ALPHA_SEL High",
                id6="hi1111",
                status="approved",
                priority="high",
                when="2026-11-20",
                set="salpha",
                order=1,
                slug="high-plan",
            )
            rb.plan(
                title="Target ALPHA_SEL Low",
                id6="lo2222",
                status="executed",
                disposition="executed",
                priority="low",
                when="2026-11-20",
                set="sbeta",
                order=1,
                slug="low-plan",
            )
            rb.backlog(
                id6="bk3333",
                status="open",
                priority="high",
                when="2026-11-20",
                set="salpha",
                order=1,
                slug="bk-item",
                summary="Target ALPHA_SEL Backlog",
            )

            def _run2(*argv: str) -> tuple[int, str]:
                buf = io.StringIO()
                with redirect_stdout(buf), redirect_stderr(buf):
                    rc = cli.main(list(argv) + ["--dir", str(repo2)])
                return rc, buf.getvalue()

            # -p high selects hi1111 and bk3333, excludes lo2222
            rc, out = _run2("search", "-p", "high", "--paths", "ALPHA_SEL")
            self.assertEqual(rc, 0)
            self.assertIn("hi1111", out)
            self.assertIn("bk3333", out)
            self.assertNotIn("lo2222", out)

            # -S done excludes executed plan lo2222
            rc, out = _run2("search", "-S", "done", "--paths", "ALPHA_SEL")
            self.assertEqual(rc, 0)
            self.assertIn("hi1111", out)
            self.assertIn("bk3333", out)
            self.assertNotIn("lo2222", out)

            # -T backlog excludes bk3333
            rc, out = _run2("search", "-T", "backlog", "--paths", "ALPHA_SEL")
            self.assertEqual(rc, 0)
            self.assertIn("hi1111", out)
            self.assertIn("lo2222", out)
            self.assertNotIn("bk3333", out)

            # --sid salpha selects hi1111 and bk3333, excludes sbeta lo2222
            rc, out = _run2("search", "--sid", "salpha", "--paths", "ALPHA_SEL")
            self.assertEqual(rc, 0)
            self.assertIn("hi1111", out)
            self.assertIn("bk3333", out)
            self.assertNotIn("lo2222", out)

            # --short preserves attention format
            rc, out = _run2(
                "search", "--sid", "salpha", "-T", "backlog", "--short", "ALPHA_SEL"
            )
            self.assertEqual(rc, 0)
            self.assertIn("approved", out)
            self.assertIn("hi1111", out)
        finally:
            tmp2.cleanup()
