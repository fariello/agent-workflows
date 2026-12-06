"""Tests for aw check severity tally in rules evidence row (IPD 76sax-xum72).

Verifies that aw check tallies findings by their enriched/registered severity
(errors, warnings, info) rather than rule-name prefixes, resolving the
contradiction where an advisory is reported as an error.
"""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from agent_workflows.migrations import chain
from tests.conformance_matrix import run_cli_inproc
from tests.support import init_repo
from tests.record_builder import RecordBuilder


def run_cli(*args: str, cwd: Path | None = None):
    return run_cli_inproc(list(args), cwd=cwd)


class CheckSeverityTallyTests(unittest.TestCase):
    """Behavior tests pinning the aw check severity-based tally."""

    def _setup_mixed_severity_repo(self, root: Path) -> Path:
        """Create a schema-2 log-format fixture repo with error, warning, and info findings."""
        repo = init_repo(root)
        chain.write_metadata_schema(repo, 2)
        rb = RecordBuilder(repo)

        # 1. Warning finding: setid length > 14 with --strict-setid-length
        rb.spec(
            title="Test",
            slug="test",
            when="2026-10-01",
            status="draft",
            set="abcdefghijklmno",
            id6="a1b2c3",
        )

        # 2. Info finding: draft plan in pending
        rb.plan(
            title="Test Plan",
            slug="test",
            when="2026-10-01",
            status="draft",
            set="testset",
            id6="p1p2p3",
            body="",
        )

        # 3. Error findings: non-conforming file in backlog
        backlog_dir = repo / ".aw" / "records" / "backlog" / "open"
        backlog_dir.mkdir(parents=True, exist_ok=True)
        (backlog_dir / "bad-name.md").write_text("bad", encoding="utf-8")

        return repo

    def test_three_way_severity_split(self):
        """Property 1: The rules evidence row reports errors, warnings, and info distinctly."""
        with tempfile.TemporaryDirectory() as td:
            repo = self._setup_mixed_severity_repo(Path(td))
            res = run_cli("check", "all", "--strict-setid-length", "--json", cwd=repo)
            self.assertEqual(res.returncode, 1)
            data = json.loads(res.stdout)

            findings = data["data"]["policy_findings"]
            exp_errors = sum(1 for f in findings if f["severity"] == "error")
            exp_warnings = sum(1 for f in findings if f["severity"] == "warning")
            exp_info = sum(1 for f in findings if f["severity"] == "info")

            self.assertGreater(exp_errors, 0, "fixture must contain errors")
            self.assertGreater(exp_warnings, 0, "fixture must contain warnings")
            self.assertGreater(exp_info, 0, "fixture must contain info findings")

            rules_evidence = next(
                (e for e in data["evidence"] if e["key"] == "rules"), None
            )
            self.assertIsNotNone(rules_evidence, "rules evidence row must exist")
            val = rules_evidence["value"]

            self.assertEqual(val.get("errors"), exp_errors)
            self.assertEqual(val.get("warnings"), exp_warnings)
            self.assertEqual(val.get("info"), exp_info)

    def test_clean_run_contradiction_resolved(self):
        """Property 2: An info-only run exits 0 and does not report nonzero errors beside CONFORMS."""
        with tempfile.TemporaryDirectory() as td:
            repo = init_repo(Path(td))
            (repo / ".aw" / "records" / "specs").mkdir(parents=True, exist_ok=True)

            # Human-readable check: CONFORMS must be paired with errors 0, not errors 1
            human_res = run_cli("check", "specs", "--no-color", cwd=repo)
            self.assertEqual(human_res.returncode, 0)
            self.assertIn("CONFORMS", human_res.stdout)
            self.assertIn("errors  0", human_res.stdout)
            self.assertNotIn("errors  1", human_res.stdout)

            # Structured check
            json_res = run_cli("check", "specs", "--json", cwd=repo)
            self.assertEqual(json_res.returncode, 0)
            data = json.loads(json_res.stdout)
            self.assertEqual(data["status"], "conforms")
            self.assertEqual(data["exit_code"], 0)

            rules_evidence = next(
                (e for e in data["evidence"] if e["key"] == "rules"), None
            )
            self.assertIsNotNone(rules_evidence)
            val = rules_evidence["value"]
            self.assertEqual(val.get("errors"), 0)
            self.assertEqual(val.get("warnings"), 0)
            self.assertEqual(val.get("info"), 1)

    def test_count_conservation_invariant(self):
        """Property 3: Sum of errors, warnings, and info equals total findings."""
        with tempfile.TemporaryDirectory() as td:
            repo = self._setup_mixed_severity_repo(Path(td))
            res = run_cli("check", "all", "--strict-setid-length", "--json", cwd=repo)
            data = json.loads(res.stdout)

            findings = data["data"]["policy_findings"]
            total_findings = len(findings)

            rules_evidence = next(
                (e for e in data["evidence"] if e["key"] == "rules"), None
            )
            self.assertIsNotNone(rules_evidence)
            val = rules_evidence["value"]

            self.assertIn("errors", val)
            self.assertIn("warnings", val)
            self.assertIn("info", val)
            tally_sum = val["errors"] + val["warnings"] + val["info"]
            self.assertEqual(tally_sum, total_findings)

    def test_exit_code_independence(self):
        """Property 4: Severity tally changes do not affect drift_exit_code semantics."""
        with tempfile.TemporaryDirectory() as td:
            # Info-only run exits 0
            repo_info = init_repo(Path(td) / "info_repo")
            (repo_info / ".aw" / "records" / "specs").mkdir(parents=True, exist_ok=True)
            res_info = run_cli("check", "specs", "--json", cwd=repo_info)
            self.assertEqual(res_info.returncode, 0)
            data_info = json.loads(res_info.stdout)
            self.assertEqual(data_info["exit_code"], 0)
            self.assertEqual(data_info["status"], "conforms")

            # Mixed-severity run with errors/warnings exits 1
            repo_mixed = self._setup_mixed_severity_repo(Path(td) / "mixed_repo")
            res_mixed = run_cli(
                "check", "all", "--strict-setid-length", "--json", cwd=repo_mixed
            )
            self.assertEqual(res_mixed.returncode, 1)
            data_mixed = json.loads(res_mixed.stdout)
            self.assertEqual(data_mixed["exit_code"], 1)
            self.assertEqual(data_mixed["status"], "findings")

    def test_unmigrated_schema1_repo_check_json_refuses_cleanly(self):
        """Regression (98vub-ris91): schema-1 repo check --json exits 2 with valid JSON and no PosixPath TypeError."""
        with tempfile.TemporaryDirectory() as td:
            repo = init_repo(Path(td))
            chain.write_metadata_schema(repo, 1)
            specs_dir = repo / ".aw" / "records" / "specs"
            specs_dir.mkdir(parents=True, exist_ok=True)
            (specs_dir / "20261001-demo-01-a1b2c3-legacy.spec.md").write_text(
                "# Spec: Legacy\n\n- Id: a1b2c3\n- Status: draft\n",
                encoding="utf-8",
            )

            res_all = run_cli("check", "all", "--json", cwd=repo)
            self.assertEqual(res_all.returncode, 2)
            payload_all = json.loads(res_all.stdout)
            self.assertEqual(payload_all["status"], "cannot-run")
            self.assertEqual(payload_all["exit_code"], 2)
            self.assertEqual(payload_all["data"]["target"], "all")
            self.assertIsInstance(payload_all["data"]["repo_root"], str)
            self.assertIn("aw migrate metadata", payload_all["summary"])
            self.assertTrue(
                any(
                    a.get("command") == "aw migrate metadata"
                    for a in payload_all.get("next_actions", [])
                ),
                f"Expected aw migrate metadata next_action, got: {payload_all.get('next_actions')}",
            )

            res_rg = run_cli("check", "release-gates", "--json", cwd=repo)
            self.assertEqual(res_rg.returncode, 2)
            payload_rg = json.loads(res_rg.stdout)
            self.assertEqual(payload_rg["status"], "cannot-run")
            self.assertEqual(payload_rg["exit_code"], 2)
            self.assertEqual(payload_rg["data"]["target"], "release-gates")
            self.assertIsInstance(payload_rg["data"]["repo_root"], str)
            self.assertTrue(
                any(
                    a.get("command") == "aw migrate metadata"
                    for a in payload_rg.get("next_actions", [])
                )
            )

            res_human = run_cli("check", "all", "--no-color", cwd=repo)
            self.assertEqual(res_human.returncode, 2)
            self.assertIn("aw migrate metadata", res_human.stderr)

            res_unknown = run_cli("check", "not-a-real-type", "--json", cwd=repo)
            self.assertEqual(res_unknown.returncode, 2)
            payload_unknown = json.loads(res_unknown.stdout)
            self.assertIsInstance(payload_unknown["data"]["repo_root"], str)


if __name__ == "__main__":
    unittest.main()
