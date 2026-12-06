"""Tests for check.test-citation-dangling rule in check_engine (IPD 96ves-yur18).

Verifies:
1. A spec whose normative body cites a nonexistent `tests/test_*.py` FIRES
   with rule 'check.test-citation-dangling' at severity 'error'.
2. A spec whose normative body cites an existing `tests/test_*.py` is SILENT.
3. A spec whose `## Workflow history` cites a nonexistent `tests/test_*.py` is SILENT
   (verifying the dated history note exemption).
4. End-to-end integration via check_types(repo, ['specs']).
5. Live repository verification: zero findings across all specs.

Conforms to GUIDING_PRINCIPLES P16:
Exercises code by calling functions over synthesized fixture trees and asserting on
observable finding objects; never reads or inspects check_engine.py source.
"""

from __future__ import annotations

import pathlib
import tempfile
import unittest

from agent_workflows import check_engine
from tests.record_builder import RecordBuilder


class TestCheckEngineTestCitation(unittest.TestCase):
    """Tests for check.test-citation-dangling rule."""

    def _create_fixture_repo(self, tmp_path: pathlib.Path) -> pathlib.Path:
        """Create minimal directory structure for check_engine specs test."""
        (tmp_path / ".aw" / "records" / "specs" / "approved").mkdir(
            parents=True, exist_ok=True
        )
        (tmp_path / "tests").mkdir(parents=True, exist_ok=True)
        return tmp_path

    def test_body_citation_to_nonexistent_path_fires(self) -> None:
        """Case 1: A body citation to a nonexistent tests/test_*.py FIRES."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._create_fixture_repo(pathlib.Path(tmp))
            RecordBuilder(repo).spec(
                id6="tst001",
                title="missing-guard",
                status="approved",
                when="2026-10-01",
                slug="missing-guard",
                body="This behavior is guarded by `tests/test_missing_file.py`.",
            )

            drifts = check_engine.check_spec_test_citations(repo)
            self.assertEqual(len(drifts), 1)
            finding = drifts[0]
            self.assertEqual(finding.rule, "check.test-citation-dangling")
            self.assertEqual(finding.severity, "error")
            self.assertIn("tests/test_missing_file.py", finding.detail)

    def test_body_citation_to_real_path_is_silent(self) -> None:
        """Case 2: A body citation to an existing tests/test_*.py is SILENT."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._create_fixture_repo(pathlib.Path(tmp))
            real_test = repo / "tests" / "test_real_file.py"
            real_test.write_text("# test\n", encoding="utf-8")

            RecordBuilder(repo).spec(
                id6="tst001",
                title="real-guard",
                status="approved",
                when="2026-10-01",
                slug="real-guard",
                body="This behavior is guarded by `tests/test_real_file.py`.",
            )

            drifts = check_engine.check_spec_test_citations(repo)
            self.assertEqual(len(drifts), 0)

    def test_history_citation_to_nonexistent_path_is_silent(self) -> None:
        """Case 3: A ## Workflow history citation to a nonexistent tests/test_*.py is SILENT."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._create_fixture_repo(pathlib.Path(tmp))
            RecordBuilder(repo).spec(
                id6="tst001",
                title="history-citation",
                status="approved",
                when="2026-10-01",
                slug="history-citation",
                body="Normative body mentions no test file.",
                history=[
                    "- 2026-09-21 note: Verified tests/test_deleted_suite.py passes."
                ],
            )

            drifts = check_engine.check_spec_test_citations(repo)
            self.assertEqual(
                len(drifts),
                0,
                "Citations inside ## Workflow history must be exempt from dangling check",
            )

    def test_top_of_file_history_exempt_while_body_after_history_is_scanned(
        self,
    ) -> None:
        """Case 3b: Top-of-file ## Workflow history is exempt, while ## Requirements after it is scanned."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._create_fixture_repo(pathlib.Path(tmp))
            spec_path = (
                repo
                / ".aw"
                / "records"
                / "specs"
                / "approved"
                / "20261202-tst002-01-tst002-top-history.spec.md"
            )
            spec_text = (
                "# Spec: Top-of-file history regression\n\n"
                "- Date: 2026-12-02\n"
                "- Status: approved\n"
                "- Id: tst002\n\n"
                "## Workflow history\n\n"
                "- 2026-12-02 note: Retired tests/test_only_in_history.py previously passed.\n\n"
                "## Requirements\n\n"
                "R-01: Guarded by `tests/test_missing_after_history.py`.\n"
            )

            drifts = check_engine.check_spec_test_citations_for_text(
                repo, spec_path, spec_text
            )
            self.assertEqual(len(drifts), 1)
            finding = drifts[0]
            self.assertEqual(finding.rule, "check.test-citation-dangling")
            self.assertEqual(finding.severity, "error")
            self.assertIn("tests/test_missing_after_history.py", finding.detail)
            self.assertNotIn("tests/test_only_in_history.py", finding.detail)

    def test_check_types_specs_end_to_end_integration(self) -> None:
        """Case 4: check_types(repo, ['specs']) end-to-end integration surfaces the rule."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._create_fixture_repo(pathlib.Path(tmp))
            RecordBuilder(repo).spec(
                id6="tst001",
                title="e2e-missing",
                status="approved",
                when="2026-10-01",
                slug="e2e-missing",
                body="Guarded by `tests/test_e2e_nonexistent.py`.",
            )

            drifts = check_engine.check_types(repo, ["specs"])
            matching = [d for d in drifts if d.rule == "check.test-citation-dangling"]
            self.assertEqual(len(matching), 1)
            self.assertEqual(matching[0].severity, "error")
            self.assertIn("tests/test_e2e_nonexistent.py", matching[0].detail)

    def test_spec_candidates_directory_is_skipped_while_approved_still_fires(
        self,
    ) -> None:
        """specs/candidates/ is exempt from check.test-citation-dangling while active specs still fire."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._create_fixture_repo(pathlib.Path(tmp))
            cand_dir = repo / ".aw" / "records" / "specs" / "candidates" / "deck-mvp"
            cand_dir.mkdir(parents=True, exist_ok=True)
            (cand_dir / "20261018-deckmvp-01-12bim-tox34-candidate.spec.md").write_text(
                "---\nid: 12bim-tox34\nstatus: draft\n---\n"
                "# Candidate Spec\n\nIllustrative fixture `tests/test_ops.py`.\n",
                encoding="utf-8",
            )
            RecordBuilder(repo).spec(
                id6="tst009",
                title="control-approved",
                status="approved",
                when="2026-10-01",
                slug="control-approved",
                body="Guarded by `tests/test_control_missing.py`.",
            )

            drifts = check_engine.check_spec_test_citations(repo)
            self.assertEqual(len(drifts), 1)
            self.assertIn("tests/test_control_missing.py", drifts[0].detail)
            self.assertNotIn("tests/test_ops.py", drifts[0].detail)

            e2e = [
                d
                for d in check_engine.check_types(repo, ["specs"])
                if d.rule == "check.test-citation-dangling"
            ]
            self.assertEqual(len(e2e), 1)
            self.assertIn("tests/test_control_missing.py", e2e[0].detail)
            self.assertNotIn("tests/test_ops.py", e2e[0].detail)

    def test_live_repository_is_clean(self) -> None:
        """Case 5: Over the live repository, the rule reports ZERO findings across all specs."""
        repo_root = pathlib.Path(__file__).resolve().parent.parent
        drifts = check_engine.check_spec_test_citations(repo_root)
        self.assertEqual(
            drifts,
            [],
            f"Expected zero dangling test citations in live specs tree, found: {drifts}",
        )
