#!/usr/bin/env python3
"""Behavioral tests for loose leading whitespace tolerance in plan front matter.

Restores behavioral coverage (13gin-wec89 S-06) originally in
`tests/test_runner_refork_guard.py::FrontMatterReaderBehaviorTests` (deleted in `19313eed`),
validating that `parse_plan_file` across both host drivers and the loose values of
`artifact_meta.read_text` tolerate loose leading whitespace (`- `, `-  `, `-\t`), while strict internal
readers reject loose whitespace, and the single-token status contract is preserved.
"""

import tempfile
import unittest
from pathlib import Path

from agent_workflows import artifact_meta, runner_shared, selectors
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd


class FrontMatterLooseWhitespaceTests(unittest.TestCase):
    """Behavioral tests for front-matter reader whitespace tolerance and contracts."""

    ONE_SPACE = "- Id: abc123\n- Status: approved\n"
    TWO_SPACES = "-  Id: abc123\n-  Status: approved\n"
    TAB = "-\tId: abc123\n-\tStatus: approved\n"

    def test_parse_plan_file_tolerates_loose_leading_whitespace(self):
        """E-01: parse_plan_file on both hosts accepts '- ', '-  ', and '-\\t'."""
        prefixes = (
            ("one space", "- "),
            ("two spaces", "-  "),
            ("tab", "-\t"),
        )
        hosts = (
            ("oc_runipd", oc_runipd),
            ("agy_runipd", agy_runipd),
        )
        for host_name, host in hosts:
            for spelling_name, prefix in prefixes:
                with self.subTest(host=host_name, spelling=spelling_name):
                    with tempfile.TemporaryDirectory() as tmp:
                        tmp_path = Path(tmp)
                        plan_dir = tmp_path / ".aw" / "records" / "plans" / "pending"
                        plan_dir.mkdir(parents=True, exist_ok=True)
                        plan_path = plan_dir / "plan.md"
                        plan_content = (
                            f"{prefix}Id: abc123\n"
                            f"{prefix}Status: approved\n"
                            f"{prefix}Kind: child\n"
                            "\n"
                            "## Goal\n"
                        )
                        plan_path.write_text(plan_content, encoding="utf-8")
                        record = host.parse_plan_file(plan_path, tmp_path)
                        self.assertIsNotNone(record)
                        self.assertEqual(
                            (record.id6, record.status, record.kind),
                            ("abc123", "approved", "child"),
                        )

    def test_public_readers_tolerate_loose_leading_whitespace(self):
        """E-02 (public permissive): read_text's loose id and status accept all 3 spellings."""
        for spelling_name, text in (
            ("one space", self.ONE_SPACE),
            ("two spaces", self.TWO_SPACES),
            ("tab", self.TAB),
        ):
            with self.subTest(spelling=spelling_name):
                st = artifact_meta.read_text(text)
                self.assertEqual(st.loose_id, "abc123")
                self.assertEqual(st.loose_status, "approved")

    def test_internal_readers_stay_strict(self):
        """E-02 (internal strict): _read_id and _read_status accept only one-space spelling."""
        # One space returns values
        self.assertEqual(selectors._read_id(self.ONE_SPACE), "abc123")
        self.assertEqual(selectors._read_status(self.ONE_SPACE), "approved")

        # Two spaces and tab return None
        self.assertIsNone(selectors._read_id(self.TWO_SPACES))
        self.assertIsNone(selectors._read_status(self.TWO_SPACES))
        self.assertIsNone(selectors._read_id(self.TAB))
        self.assertIsNone(selectors._read_status(self.TAB))

    def test_single_token_status_contract_survives(self):
        """E-03: multi-word status yields canonical status in _read_status (D-1) while public reader returns None."""
        multi = "- Status: EXECUTED (approved by maintainer)\n"
        self.assertIsNone(artifact_meta.read_text(multi).loose_status)
        self.assertEqual(selectors._read_status(multi), "executed")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            plan_dir = tmp_path / ".aw" / "records" / "plans" / "pending"
            plan_dir.mkdir(parents=True, exist_ok=True)
            plan_path = plan_dir / "plan.md"
            plan_path.write_text(multi, encoding="utf-8")
            record = runner_shared.parse_plan_file(plan_path, tmp_path)
            self.assertIsNotNone(record)
            self.assertEqual(record.status, "executed")
            self.assertNotEqual(record.status, "EXECUTED")


if __name__ == "__main__":
    unittest.main()
