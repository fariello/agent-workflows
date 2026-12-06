"""Subprocess equivalence and rewritten-suite tests for ``tools/fixture_codemod.py`` (IPD ``96joc-von20`` E-09).

Moved out of ``tests/test_fixture_codemod.py`` per E-09's 10-second serial wall-time
bound because combined execution of cases (a)-(c), (e)-(f), (g), and (h) under
``-n 0`` exceeded 10 s (measured 10.68 s).
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pytest

from tests import support
from tests.test_fixture_codemod import _run_codemod, _stage_fixture_in_temp_repo

pytestmark = pytest.mark.slow


class FixtureCodemodEquivalenceTests(unittest.TestCase):
    """E-09: cases (g) not-equivalent isolation and (h) rewritten module tests pass."""

    def test_case_g_not_equivalent_site_is_isolated_and_reverted_while_others_stay(
        self,
    ) -> None:
        """Case (g): bisection reverts the not-equivalent site and keeps other rewrites."""
        with tempfile.TemporaryDirectory() as td:
            repo, target = _stage_fixture_in_temp_repo(
                Path(td), "not_equivalent.py.txt", "test_not_equivalent_fixture.py"
            )
            rel_target = target.relative_to(repo).as_posix()

            proc, report = _run_codemod(repo, "--apply", "--format", "json", rel_target)

            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stderr, "")
            self.assertIsNotNone(report)
            assert report is not None
            self.assertEqual(report["totals"]["sites"], 3)
            self.assertEqual(report["totals"]["rewrites"], 2)
            self.assertEqual(report["totals"]["refusals"], 1)
            self.assertEqual(report["totals"]["by_reason"]["not-equivalent"], 1)
            self.assertEqual(report["totals"]["by_disposition"]["hand"], 1)
            self.assertEqual(report["totals"]["by_disposition"]["legacy-kept"], 0)

            mod = report["modules"][0]
            self.assertTrue(mod["changed"])
            self.assertTrue(mod["proof"]["equivalent"])
            self.assertIsNotNone(mod["proof"]["before_hash"])
            self.assertEqual(mod["proof"]["before_hash"], mod["proof"]["after_hash"])
            self.assertGreaterEqual(mod["proof"]["pytest_runs"], 3)

            actions = [
                (s["action"], s["reason"], s["record_type"]) for s in mod["sites"]
            ]
            self.assertEqual(
                actions,
                [
                    ("rewrite", None, "ipd"),
                    ("refuse", "not-equivalent", "spec"),
                    ("rewrite", None, "release"),
                ],
            )
            self.assertEqual(mod["sites"][1]["disposition"], "hand")

            rewritten = target.read_text(encoding="utf-8")
            self.assertIn("from tests.record_builder import RecordBuilder\n", rewritten)
            self.assertIn("RecordBuilder().plan(", rewritten)
            self.assertIn("RecordBuilder().release(", rewritten)
            self.assertIn('"# Spec: Layout Sensitive\\n"', rewritten)
            self.assertIn('"- Id: sp7002\\n"', rewritten)
            self.assertIn('"- Status: draft\\n"', rewritten)
            self.assertNotIn("RecordBuilder().spec(", rewritten)

    def test_case_h_rewritten_fixture_module_tests_pass(self) -> None:
        """Case (h): the rewritten fixture module's own pytest suite passes."""
        with tempfile.TemporaryDirectory() as td:
            repo, target = _stage_fixture_in_temp_repo(
                Path(td),
                "rewritten_module_passes.py.txt",
                "test_rewritten_passes_fixture.py",
            )
            rel_target = target.relative_to(repo).as_posix()

            proc, report = _run_codemod(repo, "--apply", "--format", "json", rel_target)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stderr, "")
            assert report is not None
            self.assertEqual(report["totals"]["sites"], 3)
            self.assertEqual(report["totals"]["rewrites"], 3)
            self.assertEqual(report["totals"]["standard_rewrites"], 2)
            self.assertEqual(report["totals"]["invalid_input_rewrites"], 1)
            self.assertEqual(report["totals"]["refusals"], 0)
            self.assertTrue(report["modules"][0]["changed"])
            self.assertTrue(report["modules"][0]["proof"]["equivalent"])

            rewritten = target.read_text(encoding="utf-8")
            self.assertIn("RecordBuilder().plan(", rewritten)
            self.assertIn("RecordBuilder().spec(", rewritten)
            self.assertIn("raw_fields={'Status': 'EXECUTED'}", rewritten)

            pytest_proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pytest",
                    "-o",
                    "addopts=",
                    "-m",
                    "",
                    "-p",
                    "no:randomly",
                    "-n",
                    "0",
                    "-v",
                    str(target.resolve()),
                ],
                cwd=str(support.REPO_ROOT),
                env=support.pinned_env(),
                capture_output=True,
                text=True,
                stdin=subprocess.DEVNULL,
                check=False,
            )
            self.assertEqual(
                pytest_proc.returncode,
                0,
                f"stdout:\n{pytest_proc.stdout}\nstderr:\n{pytest_proc.stderr}",
            )
            self.assertIn("test_rewritten_plain_plan PASSED", pytest_proc.stdout)
            self.assertIn("test_rewritten_fstring_spec PASSED", pytest_proc.stdout)
            self.assertIn(
                "test_rewritten_invalid_input_spec PASSED", pytest_proc.stdout
            )
            self.assertIn("3 passed", pytest_proc.stdout)

    def test_ipd_concern_and_scope_apply_equivalence_and_rewritten_tests_pass(
        self,
    ) -> None:
        """72qoh-duz54 E-03: --apply preserves IPD Concern/Scope with zero not-equivalent refusals."""
        with tempfile.TemporaryDirectory() as td:
            repo, target = _stage_fixture_in_temp_repo(
                Path(td),
                "ipd_concern_scope.py.txt",
                "test_ipd_concern_scope_fixture.py",
            )
            rel_target = target.relative_to(repo).as_posix()

            proc, report = _run_codemod(repo, "--apply", "--format", "json", rel_target)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stderr, "")
            self.assertIsNotNone(report)
            assert report is not None
            totals = report["totals"]
            self.assertEqual(totals["sites"], 4)
            self.assertEqual(totals["rewrites"], 3)
            self.assertEqual(totals["standard_rewrites"], 2)
            self.assertEqual(totals["invalid_input_rewrites"], 1)
            self.assertEqual(totals["refusals"], 1)
            self.assertEqual(totals["by_reason"]["not-equivalent"], 0)
            self.assertEqual(totals["by_reason"]["unsupported-shape"], 1)

            mod = report["modules"][0]
            self.assertTrue(mod["changed"])
            self.assertTrue(mod["proof"]["equivalent"])
            self.assertIsNotNone(mod["proof"]["before_hash"])
            self.assertEqual(mod["proof"]["before_hash"], mod["proof"]["after_hash"])

            rewritten = target.read_text(encoding="utf-8")
            self.assertIn("from tests.record_builder import RecordBuilder\n", rewritten)
            self.assertIn("RecordBuilder().plan(", rewritten)
            self.assertIn("'Concern':", rewritten)
            self.assertIn("'Scope':", rewritten)
            self.assertIn('"# Spec: Non-IPD Concern Spec\\n\\n"', rewritten)
            self.assertIn(
                '"- Concern: Specs do not accept Concern bullets.\\n"', rewritten
            )

            pytest_proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pytest",
                    "-o",
                    "addopts=",
                    "-m",
                    "",
                    "-p",
                    "no:randomly",
                    "-n",
                    "0",
                    "-v",
                    str(target.resolve()),
                ],
                cwd=str(support.REPO_ROOT),
                env=support.pinned_env(),
                capture_output=True,
                text=True,
                stdin=subprocess.DEVNULL,
                check=False,
            )
            self.assertEqual(
                pytest_proc.returncode,
                0,
                f"stdout:\n{pytest_proc.stdout}\nstderr:\n{pytest_proc.stderr}",
            )
            self.assertIn(
                "test_static_ipd_concern_and_scope PASSED", pytest_proc.stdout
            )
            self.assertIn(
                "test_lowercase_and_fstring_ipd_concern_and_scope PASSED",
                pytest_proc.stdout,
            )
            self.assertIn(
                "test_invalid_sibling_preserves_ipd_concern PASSED",
                pytest_proc.stdout,
            )
            self.assertIn(
                "test_non_ipd_spec_with_concern_is_refused PASSED",
                pytest_proc.stdout,
            )
            self.assertIn("4 passed", pytest_proc.stdout)

    def test_backlog_and_prompt_h1_title_apply_equivalence_and_rewritten_tests_pass(
        self,
    ) -> None:
        """37yov-xey14 E-03: --apply maps backlog/prompt H1 titles with zero not-equivalent refusals."""
        with tempfile.TemporaryDirectory() as td:
            repo, target = _stage_fixture_in_temp_repo(
                Path(td),
                "backlog_prompt_h1_title.py.txt",
                "test_backlog_prompt_h1_title_fixture.py",
            )
            rel_target = target.relative_to(repo).as_posix()

            proc, report = _run_codemod(repo, "--apply", "--format", "json", rel_target)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stderr, "")
            self.assertIsNotNone(report)
            assert report is not None
            totals = report["totals"]
            self.assertEqual(totals["sites"], 3)
            self.assertEqual(totals["rewrites"], 3)
            self.assertEqual(totals["standard_rewrites"], 2)
            self.assertEqual(totals["invalid_input_rewrites"], 1)
            self.assertEqual(totals["refusals"], 0)
            self.assertEqual(totals["by_reason"]["not-equivalent"], 0)

            mod = report["modules"][0]
            self.assertTrue(mod["changed"])
            self.assertTrue(mod["proof"]["equivalent"])
            self.assertIsNotNone(mod["proof"]["before_hash"])
            self.assertEqual(mod["proof"]["before_hash"], mod["proof"]["after_hash"])

            rewritten = target.read_text(encoding="utf-8")
            self.assertIn("from tests.record_builder import RecordBuilder\n", rewritten)
            self.assertIn("RecordBuilder().backlog(", rewritten)
            self.assertIn("summary='Sample Backlog Title ALPHA_SECRET'", rewritten)
            self.assertIn("summary=str(bkl_tag)", rewritten)
            self.assertIn("RecordBuilder().prompt(", rewritten)
            self.assertIn("short_description='Sample Prompt ALPHA_SECRET'", rewritten)
            self.assertIn("# Prompt: Sample Prompt ALPHA_SECRET", rewritten)
            self.assertIn("raw_fields={'Status': 'reviewed'}", rewritten)

            pytest_proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pytest",
                    "-o",
                    "addopts=",
                    "-m",
                    "",
                    "-p",
                    "no:randomly",
                    "-n",
                    "0",
                    "-v",
                    str(target.resolve()),
                ],
                cwd=str(support.REPO_ROOT),
                env=support.pinned_env(),
                capture_output=True,
                text=True,
                stdin=subprocess.DEVNULL,
                check=False,
            )
            self.assertEqual(
                pytest_proc.returncode,
                0,
                f"stdout:\n{pytest_proc.stdout}\nstderr:\n{pytest_proc.stderr}",
            )
            self.assertIn("test_static_backlog_h1_title PASSED", pytest_proc.stdout)
            self.assertIn("test_fstring_backlog_h1_title PASSED", pytest_proc.stdout)
            self.assertIn(
                "test_prompt_h1_title_and_custom_body PASSED", pytest_proc.stdout
            )
            self.assertIn("3 passed", pytest_proc.stdout)

    def test_body_kwarg_full_record_apply_equivalence_and_rewritten_tests_pass(
        self,
    ) -> None:
        """39vuq-duf77 E-03: --apply rewrites full record body= literals and keeps body prose."""
        with tempfile.TemporaryDirectory() as td:
            repo, target = _stage_fixture_in_temp_repo(
                Path(td),
                "body_kwarg_full_record.py.txt",
                "test_body_kwarg_full_record_fixture.py",
            )
            rel_target = target.relative_to(repo).as_posix()

            proc, report = _run_codemod(repo, "--apply", "--format", "json", rel_target)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stderr, "")
            self.assertIsNotNone(report)
            assert report is not None

            totals = report["totals"]
            self.assertEqual(totals["sites"], 3)
            self.assertEqual(totals["rewrites"], 2)
            self.assertEqual(totals["standard_rewrites"], 1)
            self.assertEqual(totals["invalid_input_rewrites"], 1)
            self.assertEqual(totals["refusals"], 1)
            self.assertEqual(totals["by_reason"]["body prose"], 1)
            self.assertEqual(totals["by_disposition"]["legacy-kept"], 1)

            mod = report["modules"][0]
            proof = mod["proof"]
            self.assertTrue(mod["changed"])
            self.assertIs(proof["equivalent"], True)
            self.assertIsNotNone(proof["before_hash"])
            self.assertEqual(proof["before_hash"], proof["after_hash"])

            rewritten = target.read_text(encoding="utf-8")
            self.assertIn("from tests.record_builder import RecordBuilder\n", rewritten)
            self.assertIn("RecordBuilder().plan(title='Valid Body Plan'", rewritten)
            self.assertIn(
                "RecordBuilder().plan(title='Invalid Status Body Plan'", rewritten
            )
            self.assertIn("raw_fields={'Status': 'frobnicated'}", rewritten)
            self.assertIn('body="## Notes\\n\\n- Id: ext123\\n"', rewritten)

            pytest_proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pytest",
                    "-o",
                    "addopts=",
                    "-m",
                    "",
                    "-p",
                    "no:randomly",
                    "-n",
                    "0",
                    "-v",
                    str(target.resolve()),
                ],
                cwd=str(support.REPO_ROOT),
                env=support.pinned_env(),
                capture_output=True,
                text=True,
                stdin=subprocess.DEVNULL,
                check=False,
            )
            self.assertEqual(
                pytest_proc.returncode,
                0,
                f"stdout:\n{pytest_proc.stdout}\nstderr:\n{pytest_proc.stderr}",
            )
            self.assertIn(
                "test_body_kwarg_valid_ipd_rewrites PASSED", pytest_proc.stdout
            )
            self.assertIn(
                "test_body_kwarg_invalid_status_ipd_rewrites_via_raw_fields PASSED",
                pytest_proc.stdout,
            )
            self.assertIn(
                "test_body_kwarg_prose_fragment_stays_legacy_kept PASSED",
                pytest_proc.stdout,
            )
            self.assertIn("3 passed", pytest_proc.stdout)


if __name__ == "__main__":
    unittest.main()
