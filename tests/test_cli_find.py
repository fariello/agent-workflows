"""Tests for aw find CLI commands and research status filtering (IPD 62pin-xan53 E-10)."""

from __future__ import annotations

import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pytest

from agent_workflows import cli
from tests.record_builder import RecordBuilder


class CliFindResearchStatusTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="aw_test_cli_find_")
        self.repo_root = Path(self.temp_dir)
        rb = RecordBuilder(self.repo_root)

        # 1. Statusless research-prompt
        rb.research(
            id6="prm001",
            when="2026-09-24",
            set="testset",
            order=0,
            topic=["t"],
            model="",
            research_kind="research-prompt",
            status=None,
            outcome="none-yet",
            summary="prompt summary",
            slug="test-prompt",
        )

        # 2. Todo research-report
        rb.research(
            id6="rpt001",
            when="2026-09-24",
            set="testset",
            order=1,
            topic=["t"],
            model="",
            research_kind="research-report",
            status="todo",
            outcome="none-yet",
            summary="report summary",
            slug="test-report",
        )

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_find_research_todo_returns_no_research_prompts(self):
        """E-10: aw find research todo returns only answer docs carrying status: todo, never prompts."""
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                ["find", "research", "todo", "--paths", "--dir", str(self.repo_root)]
            )
        self.assertEqual(rc, 0)
        output = buf.getvalue()
        self.assertIn("rpt001", output)
        self.assertNotIn("prm001", output)
        self.assertNotIn(".research-prompt.md", output)

    def test_find_research_through_a_symlinked_repo_root(self):
        """The repo reached through a symlink (macOS `/var` -> `/private/var`) must find the same docs."""
        link = Path(self.temp_dir + "-link")
        try:
            os.symlink(self.temp_dir, link, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"cannot create a symlink here: {exc}")
        self.addCleanup(lambda: os.path.lexists(link) and os.unlink(link))
        rel = Path(self.repo_root).relative_to(self.temp_dir)
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                ["find", "research", "todo", "--paths", "--dir", str(link / rel)]
            )
        self.assertEqual(rc, 0)
        self.assertIn("rpt001", buf.getvalue())

    def test_record_dirs_non_research_does_not_leak_legacy_research_nesting(self):
        """E-03/E-10: selectors.record_dirs for non-research types does not include .agents/docs/research."""
        from agent_workflows import selectors

        legacy_research = self.repo_root / ".agents" / "docs" / "research"
        legacy_research.mkdir(parents=True, exist_ok=True)
        # Clear cache to ensure fresh resolution
        selectors._record_dirs_cached.cache_clear()
        for rtype in ["plans", "specs", "prompts", "backlog"]:
            dirs = selectors.record_dirs(self.repo_root, rtype)
            self.assertNotIn(legacy_research.resolve(), [d.resolve() for d in dirs])


class CliFindExitMatrixTests(unittest.TestCase):
    """Unified exit matrix tests for aw find across all surfaces and token classes (35xon-haf92 E-01..E-06)."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="aw_test_find_matrix_")
        self.repo_root = Path(self.temp_dir)
        RecordBuilder(self.repo_root).plan(
            title="Sample",
            when="2026-09-29",
            slug="sample",
            id6="pln001",
            status="approved",
            set="testplan",
        )
        self.empty_repo = self.repo_root / "empty_repo"
        self.empty_repo.mkdir(parents=True, exist_ok=True)
        (self.empty_repo / ".aw" / "records" / "plans").mkdir(
            parents=True, exist_ok=True
        )

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _invoke(self, args: list[str], repo: Path) -> tuple[int, str, str]:
        buf = io.StringIO()
        err = io.StringIO()
        with patch("sys.stdout", buf), patch("sys.stderr", err):
            rc = cli.main(["find", *args, "--dir", str(repo)])
        return rc, buf.getvalue(), err.getvalue()

    def test_post_change_exit_matrix(self):
        """Unified matrix: (a) nonexistent exits 2 on all 4 surfaces; (b) empty vocab exits 0 on all 4;
        (c) matching exits 0 on all 4; (d) empty tree with no selector exits 0 on all 4.
        """
        # (a) nonexistent token exits 2 across all four surfaces
        rc_human, out_human, err_human = self._invoke(
            ["plans", "zzzzzz"], self.repo_root
        )
        self.assertEqual(rc_human, 2)
        self.assertEqual(out_human, "")
        self.assertIn("zzzzzz", err_human)

        rc_agent, out_agent, _ = self._invoke(
            ["plans", "zzzzzz", "--agent"], self.repo_root
        )
        self.assertEqual(rc_agent, 2)
        self.assertIn("zzzzzz", out_agent)

        rc_json, out_json, _ = self._invoke(
            ["plans", "zzzzzz", "--json"], self.repo_root
        )
        self.assertEqual(rc_json, 2)
        self.assertIn("zzzzzz", out_json)

        rc_paths, out_paths, err_paths = self._invoke(
            ["plans", "zzzzzz", "--paths"], self.repo_root
        )
        self.assertEqual(rc_paths, 2)
        self.assertEqual(out_paths, "")
        self.assertIn("zzzzzz", err_paths)

        # (b) vocabulary token matching nothing in fixture exits 0 across all four surfaces
        rc_b_human, out_b_human, err_b_human = self._invoke(
            ["plans", "reusable"], self.repo_root
        )
        self.assertEqual(rc_b_human, 0)
        self.assertIn("no matching plans", out_b_human)
        self.assertEqual(err_b_human, "")

        rc_b_agent, out_b_agent, _ = self._invoke(
            ["plans", "reusable", "--agent"], self.repo_root
        )
        self.assertEqual(rc_b_agent, 0)

        rc_b_json, out_b_json, _ = self._invoke(
            ["plans", "reusable", "--json"], self.repo_root
        )
        self.assertEqual(rc_b_json, 0)

        rc_b_paths, out_b_paths, err_b_paths = self._invoke(
            ["plans", "reusable", "--paths"], self.repo_root
        )
        self.assertEqual(rc_b_paths, 0)
        self.assertEqual(out_b_paths, "")
        self.assertEqual(err_b_paths, "")

        # (c) matching token exits 0 across all four surfaces
        self.assertEqual(self._invoke(["plans", "pln001"], self.repo_root)[0], 0)
        self.assertEqual(
            self._invoke(["plans", "pln001", "--agent"], self.repo_root)[0], 0
        )
        self.assertEqual(
            self._invoke(["plans", "pln001", "--json"], self.repo_root)[0], 0
        )
        rc_c_p, out_c_p, _ = self._invoke(
            ["plans", "pln001", "--paths"], self.repo_root
        )
        self.assertEqual(rc_c_p, 0)
        self.assertIn("pln001", out_c_p)

        # (d) empty tree with no selector exits 0 across all four surfaces
        self.assertEqual(self._invoke(["plans"], self.empty_repo)[0], 0)
        self.assertEqual(self._invoke(["plans", "--agent"], self.empty_repo)[0], 0)
        self.assertEqual(self._invoke(["plans", "--json"], self.empty_repo)[0], 0)
        self.assertEqual(self._invoke(["plans", "--paths"], self.empty_repo)[0], 0)


class CliFindVocabularyAndMatchFactsTests(unittest.TestCase):
    """Tests for find_selector_vocabulary and find_selector_match_facts (35xon-haf92 E-02, E-03)."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="aw_test_find_vocab_")
        self.repo_root = Path(self.temp_dir)
        rb = RecordBuilder(self.repo_root)
        rb.plan(
            title="Sample",
            when="2026-09-29",
            slug="sample",
            id6="pln001",
            status="approved",
            set="testplan",
        )
        rb.backlog(
            id6="bkl001",
            when="2026-09-29",
            slug="item",
            status="open",
            set="setbkl",
        )

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_vocabulary_membership_and_gap(self):
        """E-02: find_selector_vocabulary includes gap tokens reviews, other, intake, and excludes nonsense."""
        vocab = cli.find_selector_vocabulary()
        self.assertIn("reviews", vocab)
        self.assertIn("other", vocab)
        self.assertIn("intake", vocab)
        self.assertNotIn("zzzzzz", vocab)

    def test_match_facts_substring_query(self):
        """E-03 / V-03 (i): substring-only query counts as MATCHED and does not refuse."""
        facts = cli.find_selector_match_facts(self.repo_root, ["plans"], ["sample"])
        self.assertEqual(facts.matched, ("sample",))
        self.assertEqual(facts.unmatched, ())
        self.assertEqual(facts.refusable, ())

    def test_match_facts_narrowing_filter(self):
        """E-03 / V-03 (ii): token whose match is removed by narrowing filter is NOT reported unmatched."""
        buf = io.StringIO()
        err = io.StringIO()
        with patch("sys.stdout", buf), patch("sys.stderr", err):
            rc = cli.main(
                [
                    "find",
                    "plans",
                    "pln001",
                    "--status",
                    "draft",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc, 0)
        self.assertIn("no matching plans", buf.getvalue())
        self.assertEqual(err.getvalue(), "")

    def test_match_facts_multi_type(self):
        """E-03 / V-03 (iii): in no---type multi-type search a token matching under any type counts as matched."""
        facts = cli.find_selector_match_facts(
            self.repo_root, ["plans", "specs", "backlog"], ["bkl001"]
        )
        self.assertEqual(facts.matched, ("bkl001",))
        self.assertEqual(facts.unmatched, ())
        self.assertEqual(facts.refusable, ())

        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(["find", "bkl001", "--paths", "--dir", str(self.repo_root)])
        self.assertEqual(rc, 0)
        self.assertIn("bkl001", buf.getvalue())


class CliFindRefusalSurfacesTests(unittest.TestCase):
    """Tests for machine, human, and --paths refusal surfaces (35xon-haf92 E-04, E-05, E-06)."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="aw_test_find_surfaces_")
        self.repo_root = Path(self.temp_dir)
        RecordBuilder(self.repo_root).plan(
            title="Sample",
            when="2026-09-29",
            slug="sample",
            id6="pln001",
            status="approved",
            set="testplan",
        )

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_agent_surface_refusal_and_matching(self):
        """E-04: --agent emits cannot-run error record with tokens, passes schema validation."""
        from agent_workflows import agent_schema

        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                ["find", "plans", "zzzzzz", "--agent", "--dir", str(self.repo_root)]
            )
        self.assertEqual(rc, 2)
        rec = json.loads(buf.getvalue())
        agent_schema.assert_valid_agent_record(rec)
        self.assertEqual(rec["outcome"], "cannot-run")
        self.assertEqual(rec["exit"], 2)
        self.assertFalse(rec["verified"])
        self.assertFalse(rec["complete"])
        self.assertIn("zzzzzz", rec["unresolved_targets"])
        self.assertIn("zzzzzz", rec["unresolved_selectors"])

        # Matching query emits stream records that pass schema
        buf_match = io.StringIO()
        with patch("sys.stdout", buf_match):
            rc_match = cli.main(
                ["find", "plans", "pln001", "--agent", "--dir", str(self.repo_root)]
            )
        self.assertEqual(rc_match, 0)
        lines = [
            line.strip() for line in buf_match.getvalue().splitlines() if line.strip()
        ]
        for line in lines:
            r = json.loads(line)
            agent_schema.assert_valid_agent_record(r)

    def test_json_surface_refusal(self):
        """E-04: --json emits CommandResult with cannot-run and data carrying unresolved tokens."""
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                ["find", "plans", "zzzzzz", "--json", "--dir", str(self.repo_root)]
            )
        self.assertEqual(rc, 2)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["status"], "cannot-run")
        self.assertEqual(data["exit_code"], 2)
        self.assertFalse(data["verified"])
        self.assertFalse(data["complete"])
        self.assertIn("zzzzzz", data["data"]["unresolved_targets"])

    def test_human_surface_refusal(self):
        """E-05: human surface writes refusal to stderr, names each token individually, stdout empty."""
        # (i) Single typo token
        buf1 = io.StringIO()
        err1 = io.StringIO()
        with patch("sys.stdout", buf1), patch("sys.stderr", err1):
            rc1 = cli.main(["find", "plans", "zzzzzz", "--dir", str(self.repo_root)])
        self.assertEqual(rc1, 2)
        self.assertEqual(buf1.getvalue(), "")
        self.assertIn("zzzzzz", err1.getvalue())
        self.assertIn("Active filters:", err1.getvalue())

        # (ii) Two tokens: one valid, one typo
        buf2 = io.StringIO()
        err2 = io.StringIO()
        with patch("sys.stdout", buf2), patch("sys.stderr", err2):
            rc2 = cli.main(
                ["find", "plans", "pln001", "zzzzzz", "--dir", str(self.repo_root)]
            )
        self.assertEqual(rc2, 2)
        self.assertEqual(buf2.getvalue(), "")
        self.assertIn("zzzzzz", err2.getvalue())
        self.assertIn("pln001", err2.getvalue())

    def test_paths_surface_exit_codes_and_stdout(self):
        """E-06: --paths exits 2 on typo with stdout empty, exits 0 on vocab empty with stdout empty."""
        # Typo -> 2, stdout empty, stderr has diagnostic
        buf_typo = io.StringIO()
        err_typo = io.StringIO()
        with patch("sys.stdout", buf_typo), patch("sys.stderr", err_typo):
            rc_typo = cli.main(
                ["find", "plans", "zzzzzz", "--paths", "--dir", str(self.repo_root)]
            )
        self.assertEqual(rc_typo, 2)
        self.assertEqual(buf_typo.getvalue(), "")
        self.assertIn("zzzzzz", err_typo.getvalue())

        # Empty vocab -> 0, stdout empty, stderr empty
        buf_vocab = io.StringIO()
        err_vocab = io.StringIO()
        with patch("sys.stdout", buf_vocab), patch("sys.stderr", err_vocab):
            rc_vocab = cli.main(
                ["find", "plans", "reusable", "--paths", "--dir", str(self.repo_root)]
            )
        self.assertEqual(rc_vocab, 0)
        self.assertEqual(buf_vocab.getvalue(), "")
        self.assertEqual(err_vocab.getvalue(), "")

        # Matching -> 0, stdout has path
        buf_match = io.StringIO()
        with patch("sys.stdout", buf_match):
            rc_match = cli.main(
                ["find", "plans", "pln001", "--paths", "--dir", str(self.repo_root)]
            )
        self.assertEqual(rc_match, 0)
        self.assertIn("pln001", buf_match.getvalue())


@pytest.mark.core
class FindNormalizedSelectorsTests(unittest.TestCase):
    """Covers 13nor-yaz62 E-06 / V-06: normalized selector flags on aw find, --paths, and -p priority."""

    def setUp(self) -> None:
        self.temp_dir = tempfile.mkdtemp(prefix="aw_test_find_sel_")
        self.repo_root = Path(self.temp_dir)
        rb = RecordBuilder(self.repo_root)
        rb.plan(
            id6="aaa111",
            set_name="alpha",
            order=1,
            slug="high-go",
            status="approved",
            priority="high",
            readiness="go",
            when="2026-11-20",
        )
        rb.plan(
            id6="bbb222",
            set_name="beta",
            order=1,
            slug="low-draft",
            status="draft",
            priority="low",
            readiness="no-go",
            when="2025-10-05",
        )
        rb.plan(
            id6="ccc333",
            set_name="alpha",
            order=2,
            slug="done-plan",
            status="executed",
            disposition="executed",
            priority="medium",
            readiness="go",
            when="2026-11-22",
        )

    def tearDown(self) -> None:
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _find_paths(self, *argv: str) -> tuple[int, list[str], str]:
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with patch("sys.stdout", out_buf), patch("sys.stderr", err_buf):
            rc = cli.main(["find", *argv, "--paths", "--dir", str(self.repo_root)])
        lines = [ln.strip() for ln in out_buf.getvalue().splitlines() if ln.strip()]
        return rc, lines, err_buf.getvalue()

    def test_find_selector_flags_and_paths_mode(self) -> None:
        # -p high selects only aaa111
        rc, paths, _ = self._find_paths("plans", "-p", "high")
        self.assertEqual(rc, 0)
        self.assertEqual(len(paths), 1)
        self.assertIn("aaa111", paths[0])

        # -P low excludes bbb222
        rc, paths, _ = self._find_paths("plans", "-P", "low")
        self.assertEqual(rc, 0)
        self.assertTrue(any("aaa111" in p for p in paths))
        self.assertTrue(any("ccc333" in p for p in paths))
        self.assertFalse(any("bbb222" in p for p in paths))

        # -r go selects aaa111 and ccc333
        rc, paths, _ = self._find_paths("plans", "-r", "go")
        self.assertEqual(rc, 0)
        self.assertEqual(len(paths), 2)
        self.assertFalse(any("bbb222" in p for p in paths))

        # --sid and --set (compatibility alias) both select set alpha
        for flag in ("--sid", "--set"):
            rc, paths, _ = self._find_paths("plans", flag, "alpha")
            self.assertEqual(rc, 0, flag)
            self.assertEqual(len(paths), 2, flag)
            self.assertFalse(any("bbb222" in p for p in paths), flag)

        # Repeated -s a -s b selects both statuses
        rc, paths, _ = self._find_paths("plans", "-s", "approved", "-s", "draft")
        self.assertEqual(rc, 0)
        self.assertEqual(len(paths), 2)
        self.assertFalse(any("ccc333" in p for p in paths))

        # -S done excludes executed plan ccc333 (attention class 'done')
        rc, paths, _ = self._find_paths("plans", "-S", "done")
        self.assertEqual(rc, 0)
        self.assertEqual(len(paths), 2)
        self.assertFalse(any("ccc333" in p for p in paths))

        # -d 2026 selects 2026 plans only
        rc, paths, _ = self._find_paths("plans", "-d", "2026")
        self.assertEqual(rc, 0)
        self.assertEqual(len(paths), 2)
        self.assertFalse(any("bbb222" in p for p in paths))

        # Disjoint positional type + -t returns empty result (exit 0)
        rc, paths, _ = self._find_paths("plans", "-t", "specs")
        self.assertEqual(rc, 0)
        self.assertEqual(paths, [])

    def test_bare_dash_p_is_usage_error_not_paths_mode(self) -> None:
        parser = cli._build_parser()
        with patch("sys.stderr", io.StringIO()):
            with self.assertRaises(SystemExit) as ctx_err:
                parser.parse_args(["find", "plans", "-p"])
        self.assertEqual(ctx_err.exception.code, 2)

        # Invalid date expression exits 2 naming the offending token
        rc, paths, err = self._find_paths("plans", "-d", "2026-99-99")
        self.assertEqual(rc, 2)
        self.assertEqual(paths, [])
        self.assertIn("2026-99-99", err)


if __name__ == "__main__":
    unittest.main()
