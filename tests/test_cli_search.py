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

from agent_workflows import agent_schema, cli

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


class SearchDecodeErrorTests(unittest.TestCase):
    """Regression tests for non-UTF-8 decode errors in `aw search` (IPD 69gic-gum68)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        cfg_dir = self.repo / ".aw" / "config"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        (cfg_dir / "project.json").write_text(
            json.dumps({"schema_version": 2, "metadata_schema": 2}) + "\n",
            encoding="utf-8",
        )
        rb = RecordBuilder(self.repo)
        rb.plan(
            title="Readable Alpha Match One",
            id6="rd1111",
            status="approved",
            disposition="pending",
            when="2026-11-01",
            set="rset",
            order=1,
            slug="readable-one",
            body="## Goal\n\nBody text.",
        )
        rb.plan(
            title="Readable Alpha Match Two",
            id6="rd2222",
            status="approved",
            disposition="pending",
            when="2026-11-01",
            set="rset",
            order=2,
            slug="readable-two",
            body="## Goal\n\nBody text.",
        )
        self.bad_plan = Path(
            rb.plan(
                title="Readable Alpha Match Bad",
                id6="bd9999",
                status="approved",
                disposition="pending",
                when="2026-11-01",
                set="rset",
                order=3,
                slug="corrupt-alpha",
                body="## Goal\n\nBody text.",
            )
        )
        self.bad_plan.write_bytes(b"\xff\xfe\x00\x00unparseable-record")

    def tearDown(self):
        self.tmp.cleanup()

    def _run_split(self, *argv: str) -> tuple[int, str, str]:
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with redirect_stdout(out_buf), redirect_stderr(err_buf):
            rc = cli.main(list(argv) + ["--dir", str(self.repo)])
        return rc, out_buf.getvalue(), err_buf.getvalue()

    def test_search_non_utf8_agent_and_verbose(self):
        rc, out, err = self._run_split("search", "plans", "Alpha", "--agent")
        self.assertEqual(rc, 0)
        self.assertEqual(err, "")
        rec = json.loads(out.strip())
        self.assertEqual(rec["kind"], "result")
        self.assertEqual(rec["outcome"], "partial")
        self.assertIs(rec["complete"], False)
        self.assertEqual(rec["exit"], 0)
        self.assertEqual(rec["findings"], 2)
        self.assertEqual(len(rec["matches"]), 2)
        self.assertTrue(all("bd9999" not in m["path"] for m in rec["matches"]))
        self.assertEqual(rec["next"], "aw check meta --agent")
        self.assertEqual(
            rec["findings_by_severity"], {"error": 0, "warning": 1, "info": 0}
        )
        self.assertEqual(agent_schema.validate_agent_record(rec), [])
        diags = rec.get("diagnostics", [])
        self.assertEqual(len(diags), 1)
        self.assertEqual(diags[0]["rule"], "search.unreadable-record")
        self.assertIn("bd9999", diags[0]["location"])

        rc_v, out_v, err_v = self._run_split(
            "search", "plans", "Alpha", "--agent", "--verbose"
        )
        self.assertEqual(rc_v, 0)
        self.assertEqual(err_v, "")
        rec_v = json.loads(out_v.strip())
        self.assertEqual(agent_schema.validate_agent_record(rec_v), [])
        vdiags = rec_v.get("diagnostics", [])
        self.assertEqual(len(vdiags), 1)
        self.assertEqual(vdiags[0]["rule"], "search.unreadable-record")
        self.assertEqual(vdiags[0]["severity"], "warning")
        self.assertIn("UTF-8", vdiags[0]["detail"])
        self.assertIn("aw check meta --agent", vdiags[0]["fix"])

    def test_search_non_utf8_json(self):
        rc, out, err = self._run_split("search", "plans", "Alpha", "--json")
        self.assertEqual(rc, 0)
        self.assertEqual(err, "")
        payload = json.loads(out)
        self.assertEqual(payload["status"], "partial")
        self.assertIs(payload["complete"], False)
        self.assertEqual(payload["exit_code"], 0)
        self.assertEqual(payload["data"]["hits"], 2)
        self.assertTrue(all("bd9999" not in p for p in payload["data"]["files"]))
        self.assertEqual(payload["next_actions"][0]["command"], "aw check meta --agent")
        diags = payload["diagnostics"]
        self.assertEqual(len(diags), 1)
        self.assertEqual(diags[0]["rule"], "search.unreadable-record")
        self.assertEqual(diags[0]["severity"], "warning")
        self.assertIn("bd9999", diags[0]["location"])

    def test_search_non_utf8_paths_and_files_only_keep_stdout_pure(self):
        rc_p, out_p, err_p = self._run_split("search", "plans", "Alpha", "--paths")
        self.assertEqual(rc_p, 0)
        path_lines = [ln for ln in out_p.splitlines() if ln.strip()]
        self.assertEqual(len(path_lines), 2)
        self.assertTrue(all("bd9999" not in ln for ln in path_lines))
        self.assertTrue(all("search.unreadable-record" not in ln for ln in path_lines))
        self.assertIn("search.unreadable-record", err_p)
        self.assertIn("bd9999", err_p)

        rc_f, out_f, err_f = self._run_split(
            "search", "plans", "Alpha", "--files-only", "--no-color"
        )
        self.assertEqual(rc_f, 0)
        file_lines = [ln for ln in out_f.splitlines() if ln.strip()]
        self.assertEqual(len(file_lines), 2)
        self.assertTrue(all("bd9999" not in ln for ln in file_lines))
        self.assertTrue(all("search.unreadable-record" not in ln for ln in file_lines))
        self.assertIn("search.unreadable-record", err_f)
        self.assertIn("bd9999", err_f)

    def test_search_non_utf8_short_and_human(self):
        rc_s, out_s, err_s = self._run_split(
            "search", "plans", "Alpha", "--short", "--no-color"
        )
        self.assertEqual(rc_s, 0)
        self.assertEqual(err_s, "")
        self.assertIn("rd1111", out_s)
        self.assertIn("rd2222", out_s)
        self.assertIn("!  search.unreadable-record:", out_s)
        self.assertIn("bd9999", out_s)
        self.assertGreater(
            out_s.index("search.unreadable-record"), out_s.index("rd2222")
        )

        rc_h, out_h, err_h = self._run_split("search", "plans", "Alpha", "--no-color")
        self.assertEqual(rc_h, 0)
        self.assertEqual(err_h, "")
        self.assertIn("rd1111", out_h)
        self.assertIn("rd2222", out_h)
        self.assertIn("!  search.unreadable-record:", out_h)
        self.assertIn("Remedy:", out_h)
        self.assertGreater(
            out_h.index("search.unreadable-record"), out_h.index("rd2222")
        )

    def test_search_non_utf8_zero_hits_and_limit_truncation(self):
        # Zero-hit case: exit 1, outcome partial, complete False.
        rc_z, out_z, err_z = self._run_split(
            "search", "plans", "NO_MATCH_TOKEN_XYZ", "--agent"
        )
        self.assertEqual(rc_z, 1)
        self.assertEqual(err_z, "")
        rec_z = json.loads(out_z.strip())
        self.assertEqual(rec_z["outcome"], "partial")
        self.assertIs(rec_z["complete"], False)
        self.assertEqual(rec_z["exit"], 1)
        self.assertEqual(rec_z["findings"], 0)
        self.assertEqual(rec_z["matches"], [])
        self.assertEqual(rec_z["next"], "aw check meta --agent")
        self.assertEqual(agent_schema.validate_agent_record(rec_z), [])
        self.assertEqual(len(rec_z.get("diagnostics", [])), 1)
        self.assertEqual(rec_z["diagnostics"][0]["rule"], "search.unreadable-record")

        rc_zj, out_zj, err_zj = self._run_split(
            "search", "plans", "NO_MATCH_TOKEN_XYZ", "--json"
        )
        self.assertEqual(rc_zj, 1)
        self.assertEqual(err_zj, "")
        pj = json.loads(out_zj)
        self.assertEqual(pj["status"], "partial")
        self.assertIs(pj["complete"], False)
        self.assertEqual(pj["exit_code"], 1)
        self.assertEqual(pj["data"]["hits"], 0)
        self.assertEqual(len(pj["diagnostics"]), 1)

        rc_zh, out_zh, err_zh = self._run_split(
            "search", "plans", "NO_MATCH_TOKEN_XYZ", "--no-color"
        )
        self.assertEqual(rc_zh, 1)
        self.assertEqual(err_zh, "")
        self.assertIn("no matching lines", out_zh)
        self.assertIn("!  search.unreadable-record:", out_zh)

        rc_zp, out_zp, err_zp = self._run_split(
            "search", "plans", "NO_MATCH_TOKEN_XYZ", "--paths", "--no-color"
        )
        self.assertEqual(rc_zp, 1)
        self.assertNotIn("search.unreadable-record", out_zp)
        self.assertIn("search.unreadable-record", err_zp)

        # --limit truncation with unreadable file preserves diagnostic, partial, complete False.
        rc_l, out_l, err_l = self._run_split(
            "search", "plans", "Alpha", "--agent", "--limit", "1"
        )
        self.assertEqual(rc_l, 0)
        self.assertEqual(err_l, "")
        rec_l = json.loads(out_l.strip())
        self.assertEqual(rec_l["outcome"], "partial")
        self.assertIs(rec_l["complete"], False)
        self.assertEqual(rec_l["exit"], 0)
        self.assertEqual(rec_l["total"], 2)
        self.assertEqual(rec_l["emitted"], 1)
        self.assertEqual(rec_l["omitted"], 1)
        self.assertEqual(len(rec_l["matches"]), 1)
        self.assertEqual(len(rec_l.get("diagnostics", [])), 1)
        self.assertEqual(rec_l["diagnostics"][0]["rule"], "search.unreadable-record")
        self.assertEqual(agent_schema.validate_agent_record(rec_l), [])
