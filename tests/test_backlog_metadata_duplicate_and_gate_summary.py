"""Tests for IPD 58puw-diq85: Flag duplicated metadata bullet and non-blocked/unsafe Gate-Summary.

Outcome tests covering:
- backlog.metadata-bullet-repeated over six duplicate shapes, legacy Kind canonicalization,
  and indented sub-bullet boundary preservation.
- backlog.gate-summary-unexpected and backlog.gate-descriptive-unsafe across placement
  and length/control-character bounds (including exact 300 vs 301 char boundary).
- doctor.build_remediation routing ensuring the unsafe-value rule routes to a Gate-Summary
  remediation and does not get captured by the - Summary: arm.
- check_engine.RULE_REGISTRY membership for all three rules.
- Live tree regression floor via cli.main(['backlog', 'check', ...]).
- End-to-end producer case catching duplicated Blocks-Release lines.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pytest

from agent_workflows import artifact_core as core
from agent_workflows import artifact_meta
from agent_workflows import backlog
from agent_workflows import check_engine
from agent_workflows import cli
from agent_workflows import doctor
from tests.record_builder import RecordBuilder, assert_field


def _legacy_bullets(
    lines: list[str], history: str = "- 2026-10-01 created: note"
) -> str:
    """Build literal legacy bullet-format text for duplicate-bullet unit tests (rule 3)."""
    return "\n".join(lines + ["", "## Workflow history", "", history, ""])


class BacklogMetadataDuplicateAndGateSummaryTests(unittest.TestCase):
    def test_duplicate_bullets_six_shapes(self) -> None:
        p_open = Path(".aw/records/backlog/open/abc123.md")

        # 1. Doubled - Status:
        text_status = _legacy_bullets(
            [
                "- Id: abc123",
                "- Status: open",
                "- Status: done",
                "- Set: 53paq-cez71",
                "- Priority: low",
                "- Work-Kind: chore",
                "- Summary: Valid summary",
            ]
        )
        drifts = backlog.validate_item(p_open, text_status)
        repeated = [d for d in drifts if d.rule == "backlog.metadata-bullet-repeated"]
        self.assertEqual(len(repeated), 1)
        self.assertIn("Status", repeated[0].detail)
        self.assertIn("2", repeated[0].detail)

        # 2. Doubled - Work-Kind:
        text_kind = _legacy_bullets(
            [
                "- Id: abc123",
                "- Status: open",
                "- Set: 53paq-cez71",
                "- Priority: low",
                "- Work-Kind: chore",
                "- Work-Kind: bug",
                "- Summary: Valid summary",
            ]
        )
        drifts = backlog.validate_item(p_open, text_kind)
        repeated = [d for d in drifts if d.rule == "backlog.metadata-bullet-repeated"]
        self.assertEqual(len(repeated), 1)
        self.assertIn("Work-Kind", repeated[0].detail)
        self.assertIn("2", repeated[0].detail)

        # 3. One - Kind: plus one - Work-Kind:
        text_canon = _legacy_bullets(
            [
                "- Id: abc123",
                "- Status: open",
                "- Set: 53paq-cez71",
                "- Priority: low",
                "- Kind: chore",
                "- Work-Kind: bug",
                "- Summary: Valid summary",
            ]
        )
        drifts = backlog.validate_item(p_open, text_canon)
        repeated = [d for d in drifts if d.rule == "backlog.metadata-bullet-repeated"]
        self.assertEqual(len(repeated), 1)
        self.assertIn("Work-Kind", repeated[0].detail)
        self.assertIn("2", repeated[0].detail)

        # 4. Doubled - Blocks-Release: agreeing and disagreeing
        text_br_agree = _legacy_bullets(
            [
                "- Id: abc123",
                "- Status: open",
                "- Set: 53paq-cez71",
                "- Priority: low",
                "- Work-Kind: chore",
                "- Summary: A valid summary line",
                "- Blocks-Release: next",
                "- Blocks-Release: next",
            ]
        )
        drifts = backlog.validate_item(p_open, text_br_agree)
        repeated = [d for d in drifts if d.rule == "backlog.metadata-bullet-repeated"]
        self.assertEqual(len(repeated), 1)
        self.assertIn("Blocks-Release", repeated[0].detail)
        self.assertIn("2", repeated[0].detail)

        text_br_disagree = _legacy_bullets(
            [
                "- Id: abc123",
                "- Status: open",
                "- Set: 53paq-cez71",
                "- Priority: low",
                "- Work-Kind: chore",
                "- Summary: A valid summary line",
                "- Blocks-Release: next",
                "- Blocks-Release: 1.0.0",
            ]
        )
        drifts = backlog.validate_item(p_open, text_br_disagree)
        repeated = [d for d in drifts if d.rule == "backlog.metadata-bullet-repeated"]
        self.assertEqual(len(repeated), 1)
        self.assertIn("Blocks-Release", repeated[0].detail)
        self.assertIn("2", repeated[0].detail)

        # 5. Doubled - Id:
        text_id = _legacy_bullets(
            [
                "- Id: abc123",
                "- Id: def456",
                "- Status: open",
                "- Set: 53paq-cez71",
                "- Priority: low",
                "- Work-Kind: chore",
                "- Summary: Valid summary",
            ]
        )
        drifts = backlog.validate_item(p_open, text_id)
        repeated = [d for d in drifts if d.rule == "backlog.metadata-bullet-repeated"]
        self.assertEqual(len(repeated), 1)
        self.assertIn("Id", repeated[0].detail)
        self.assertIn("2", repeated[0].detail)

        # 6. Conformant item
        text_ok = _legacy_bullets(
            [
                "- Id: abc123",
                "- Status: open",
                "- Set: 53paq-cez71",
                "- Priority: low",
                "- Work-Kind: chore",
                "- Summary: A valid summary line",
            ]
        )
        drifts = backlog.validate_item(p_open, text_ok)
        repeated = [d for d in drifts if d.rule == "backlog.metadata-bullet-repeated"]
        self.assertEqual(repeated, [])

    def test_legacy_kind_canonicalization_both_orders(self) -> None:
        p_open = Path(".aw/records/backlog/open/abc123.md")

        text_order1 = _legacy_bullets(
            [
                "- Id: abc123",
                "- Status: open",
                "- Set: 53paq-cez71",
                "- Priority: low",
                "- Kind: chore",
                "- Work-Kind: bug",
                "- Summary: Valid summary",
            ]
        )
        drifts1 = backlog.validate_item(p_open, text_order1)
        rep1 = [d for d in drifts1 if d.rule == "backlog.metadata-bullet-repeated"]
        self.assertEqual(len(rep1), 1)
        self.assertIn("Work-Kind", rep1[0].detail)
        self.assertIn("2", rep1[0].detail)

        text_order2 = _legacy_bullets(
            [
                "- Id: abc123",
                "- Status: open",
                "- Set: 53paq-cez71",
                "- Priority: low",
                "- Work-Kind: bug",
                "- Kind: chore",
                "- Summary: Valid summary",
            ]
        )
        drifts2 = backlog.validate_item(p_open, text_order2)
        rep2 = [d for d in drifts2 if d.rule == "backlog.metadata-bullet-repeated"]
        self.assertEqual(len(rep2), 1)
        self.assertIn("Work-Kind", rep2[0].detail)
        self.assertIn("2", rep2[0].detail)

    def test_sub_bullet_boundary_deliberate_non_finding(self) -> None:
        p_open = Path(".aw/records/backlog/open/abc123.md")
        text = _legacy_bullets(
            [
                "- Id: abc123",
                "- Status: open",
                "- Set: 53paq-cez71",
                "- Priority: low",
                "- Work-Kind: chore",
                "- Summary: A summary line",
                "  - indented sub bullet",
                "- Work-Kind: bug",
            ]
        )
        drifts = backlog.validate_item(p_open, text)
        repeated = [d for d in drifts if d.rule == "backlog.metadata-bullet-repeated"]
        self.assertEqual(repeated, [])

    def test_gate_summary_rules(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
            (repo / ".aw" / "config" / "project.json").write_text(
                '{"metadata_schema": 2}\n', encoding="utf-8"
            )
            rb = RecordBuilder(repo)

            # 1. done item with safe Gate-Summary
            p_done = rb.backlog(
                id6="gs0001",
                status="done",
                set="53paq-cez71",
                priority="low",
                work_kind="chore",
                summary="A valid summary line",
                gate_summary="waiting on a ruling",
                history=["- 2026-10-01 created (aw backlog): A valid summary line"],
            )
            assert isinstance(p_done, Path)
            drifts = backlog.validate_item(
                p_done, p_done.read_text(encoding="utf-8"), repo_root=repo
            )
            rules = [d.rule for d in drifts]
            self.assertIn("backlog.gate-summary-unexpected", rules)
            self.assertNotIn("backlog.gate-descriptive-unsafe", rules)
            self.assertNotIn("backlog.gate-unexpected", rules)

            # 2. open item with safe Gate-Summary
            p_open = rb.backlog(
                id6="gs0002",
                status="open",
                set="53paq-cez71",
                priority="low",
                work_kind="chore",
                summary="A valid summary line",
                gate_summary="waiting on a ruling",
                history=["- 2026-10-01 created (aw backlog): A valid summary line"],
            )
            assert isinstance(p_open, Path)
            drifts = backlog.validate_item(
                p_open, p_open.read_text(encoding="utf-8"), repo_root=repo
            )
            rules = [d.rule for d in drifts]
            self.assertIn("backlog.gate-summary-unexpected", rules)
            self.assertNotIn("backlog.gate-descriptive-unsafe", rules)
            self.assertNotIn("backlog.gate-unexpected", rules)

            # 3. blocked item with safe Gate-Summary
            p_blocked = rb.backlog(
                id6="gs0003",
                status="blocked",
                set="53paq-cez71",
                priority="low",
                work_kind="chore",
                summary="A valid summary line",
                gate_kind="date",
                gate_ref="2026-10-15",
                gate_summary="waiting on a ruling",
                history=["- 2026-10-01 created (aw backlog): A valid summary line"],
            )
            assert isinstance(p_blocked, Path)
            drifts = backlog.validate_item(
                p_blocked, p_blocked.read_text(encoding="utf-8"), repo_root=repo
            )
            rules = [d.rule for d in drifts]
            self.assertNotIn("backlog.gate-summary-unexpected", rules)
            self.assertNotIn("backlog.gate-descriptive-unsafe", rules)
            self.assertNotIn("backlog.gate-unexpected", rules)
            self.assertEqual(drifts, [])

            # 4. blocked item with ANSI escape in Gate-Summary
            p_ansi = rb.backlog(
                id6="gs0004",
                status="blocked",
                set="53paq-cez71",
                priority="low",
                work_kind="chore",
                summary="A valid summary line",
                gate_kind="date",
                gate_ref="2026-10-15",
                history=["- 2026-10-01 created (aw backlog): A valid summary line"],
                raw_fields={"Gate-Summary": "bad\x1b[31mred"},
            )
            assert isinstance(p_ansi, Path)
            drifts = backlog.validate_item(
                p_ansi, p_ansi.read_text(encoding="utf-8"), repo_root=repo
            )
            rules = [d.rule for d in drifts]
            self.assertIn("backlog.gate-descriptive-unsafe", rules)
            self.assertNotIn("backlog.gate-summary-unexpected", rules)

            # 5. blocked item at exactly 300 characters
            safe_300 = "x" * 300
            p_300 = rb.backlog(
                id6="gs0005",
                status="blocked",
                set="53paq-cez71",
                priority="low",
                work_kind="chore",
                summary="A valid summary line",
                gate_kind="date",
                gate_ref="2026-10-15",
                gate_summary=safe_300,
                history=["- 2026-10-01 created (aw backlog): A valid summary line"],
            )
            assert isinstance(p_300, Path)
            drifts = backlog.validate_item(
                p_300, p_300.read_text(encoding="utf-8"), repo_root=repo
            )
            rules = [d.rule for d in drifts]
            self.assertNotIn("backlog.gate-descriptive-unsafe", rules)

            # 6. blocked item at 301 characters
            unsafe_301 = "x" * 301
            p_301 = rb.backlog(
                id6="gs0006",
                status="blocked",
                set="53paq-cez71",
                priority="low",
                work_kind="chore",
                summary="A valid summary line",
                gate_kind="date",
                gate_ref="2026-10-15",
                history=["- 2026-10-01 created (aw backlog): A valid summary line"],
                raw_fields={"Gate-Summary": unsafe_301},
            )
            assert isinstance(p_301, Path)
            drifts = backlog.validate_item(
                p_301, p_301.read_text(encoding="utf-8"), repo_root=repo
            )
            rules = [d.rule for d in drifts]
            self.assertIn("backlog.gate-descriptive-unsafe", rules)

            # 7. blocked item with control character
            p_ctrl = rb.backlog(
                id6="gs0007",
                status="blocked",
                set="53paq-cez71",
                priority="low",
                work_kind="chore",
                summary="A valid summary line",
                gate_kind="date",
                gate_ref="2026-10-15",
                history=["- 2026-10-01 created (aw backlog): A valid summary line"],
                raw_fields={"Gate-Summary": "line\x00zero"},
            )
            assert isinstance(p_ctrl, Path)
            drifts = backlog.validate_item(
                p_ctrl, p_ctrl.read_text(encoding="utf-8"), repo_root=repo
            )
            rules = [d.rule for d in drifts]
            self.assertIn("backlog.gate-descriptive-unsafe", rules)

            # 8. done item with unsafe Gate-Summary (both findings reported)
            p_done_unsafe = rb.backlog(
                id6="gs0008",
                status="done",
                set="53paq-cez71",
                priority="low",
                work_kind="chore",
                summary="A valid summary line",
                history=["- 2026-10-01 created (aw backlog): A valid summary line"],
                raw_fields={"Gate-Summary": "bad\x1b[31mred"},
            )
            assert isinstance(p_done_unsafe, Path)
            drifts = backlog.validate_item(
                p_done_unsafe,
                p_done_unsafe.read_text(encoding="utf-8"),
                repo_root=repo,
            )
            rules = [d.rule for d in drifts]
            self.assertIn("backlog.gate-summary-unexpected", rules)
            self.assertIn("backlog.gate-descriptive-unsafe", rules)

    def test_remediation_routing(self) -> None:
        # Chosen rule id: backlog.gate-descriptive-unsafe
        d_chosen = core.Drift(
            ".aw/records/backlog/blocked/abc123.md",
            "backlog.gate-descriptive-unsafe",
            "Gate-Summary not a single bounded control-char-free line",
        )
        rem_chosen = doctor.build_remediation(d_chosen, Path("."))
        self.assertIn("Gate-Summary", rem_chosen.title)
        self.assertNotIn("- Summary:", rem_chosen.summary_fix)

        # Rejected rule id: backlog.gate-summary-unsafe
        d_rejected = core.Drift(
            ".aw/records/backlog/blocked/abc123.md",
            "backlog.gate-summary-unsafe",
            "Gate-Summary not a single bounded control-char-free line",
        )
        rem_rejected = doctor.build_remediation(d_rejected, Path("."))
        self.assertEqual(
            rem_rejected.title, "Summary is not a single bounded control-char-free line"
        )
        self.assertIn("- Summary:", rem_rejected.summary_fix)

    def test_rule_registry_membership(self) -> None:
        self.assertIn("backlog.metadata-bullet-repeated", check_engine.RULE_REGISTRY)
        self.assertIn("backlog.gate-summary-unexpected", check_engine.RULE_REGISTRY)
        self.assertIn("backlog.gate-descriptive-unsafe", check_engine.RULE_REGISTRY)
        self.assertNotIn("backlog.gate-unexpected", check_engine.RULE_REGISTRY)

        for rule_id in (
            "backlog.metadata-bullet-repeated",
            "backlog.gate-summary-unexpected",
            "backlog.gate-descriptive-unsafe",
        ):
            spec = check_engine.rule_spec(rule_id)
            self.assertEqual(spec.severity, "error")
            self.assertEqual(spec.assurance, check_engine.ASSURANCE_REPOSITORY)
            self.assertEqual(spec.determinism, check_engine.DET_DETERMINISTIC)
            self.assertEqual(spec.invariant, "")

    def test_live_tree_regression_floor(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
            (repo / ".aw" / "config" / "project.json").write_text(
                '{"metadata_schema": 2}\n', encoding="utf-8"
            )
            p = RecordBuilder(repo).backlog(
                id6="abc123",
                status="open",
                set="53paq-cez71",
                priority="low",
                work_kind="chore",
                summary="A valid summary line",
                history=["- 2026-10-01 created (aw backlog): A valid summary line"],
            )
            assert isinstance(p, Path)
            self.assertEqual(
                backlog.validate_item(p, p.read_text(encoding="utf-8"), repo_root=repo),
                [],
            )

        rc = cli.main(["backlog", "check", "--agent"])
        self.assertEqual(rc, 0)

    def test_e2e_producer_blocks_release_duplicate(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".aw" / "config").mkdir(parents=True, exist_ok=True)
            (root / ".aw" / "config" / "project.json").write_text(
                '{"metadata_schema": 2}\n', encoding="utf-8"
            )
            item_dir = root / ".aw" / "records" / "backlog" / "open"
            item_dir.mkdir(parents=True)
            item_path = item_dir / "20261001-53paq-cez71-01-prod01-test-item.backlog.md"

            # 1. Direct two-line check (legacy bullet-format duplicate detection)
            seed_two = _legacy_bullets(
                [
                    "- Id: prod01",
                    "- Status: open",
                    "- Set: 53paq-cez71",
                    "- Priority: low",
                    "- Work-Kind: chore",
                    "- Summary: Test summary",
                    "- Blocks-Release: next",
                    "- Blocks-Release:",
                ]
            )
            drifts = backlog.validate_item(item_path, seed_two)
            rules = [d.rule for d in drifts]
            self.assertIn("backlog.metadata-bullet-repeated", rules)
            repeated_drift = [
                d for d in drifts if d.rule == "backlog.metadata-bullet-repeated"
            ][0]
            self.assertIn("Blocks-Release", repeated_drift.detail)
            self.assertIn("2", repeated_drift.detail)

            # 2. Regression check matching F-04:
            # Setting --blocks-release on an item carrying a bare/empty Blocks-Release
            # must replace it cleanly in the metadata log without leaving duplicate lines.
            log_item_path = RecordBuilder(root).backlog(
                id6="prod01",
                status="open",
                set="53paq-cez71",
                priority="low",
                work_kind="chore",
                summary="Test summary",
                when="2026-10-01",
                slug="test-item",
                blocks_release="",
                history=["- 2026-10-01 created: note"],
            )
            assert isinstance(log_item_path, Path)
            rc = cli.main(
                [
                    "backlog",
                    "set",
                    "open",
                    "prod01",
                    "--blocks-release",
                    "next",
                    "--no-commit",
                    "--dir",
                    str(root),
                ]
            )
            self.assertEqual(rc, 0)

            assert_field(log_item_path, "blocks_release", "next")
            written_content = log_item_path.read_text(encoding="utf-8")
            drifts_written = backlog.validate_item(
                log_item_path, written_content, repo_root=root
            )
            rules_written = [d.rule for d in drifts_written]
            self.assertNotIn("backlog.metadata-bullet-repeated", rules_written)

    @pytest.mark.core
    def test_list_metadata_bullets_preserves_spelling_duplicates_and_crlf(
        self,
    ) -> None:
        text = (
            "- Id: abc123\r\n"
            "- Kind: chore\r\n"
            "- Work-Kind: bug\r\n"
            "- Blocks-Release: next\r\n"
            "- Blocks-Release: 1.0.0\r\n"
            "- Empty:\r\n"
            "- Note: line\u2028- Fake: bullet\r\n"
            "## Workflow history\r\n"
            "- Status: ignored-after-heading\r\n"
        )
        bullets = artifact_meta.list_metadata_bullets(text, leading_block_only=True)
        self.assertEqual(
            bullets,
            [
                ("Id", "abc123"),
                ("Kind", "chore"),
                ("Work-Kind", "bug"),
                ("Blocks-Release", "next"),
                ("Blocks-Release", "1.0.0"),
                ("Empty", ""),
                ("Note", "line\u2028- Fake: bullet"),
            ],
        )

    @pytest.mark.core
    def test_list_metadata_bullets_boundary_modes(self) -> None:
        spec_like = (
            "# Spec: Example\n"
            "\n"
            "Intro prose before bullets.\n"
            "- Id: abc123\n"
            "- Constrained-by: spec1\n"
            "  - indented sub-bullet\n"
            "- Constrained-by: spec2\n"
            "## Section 1\n"
            "- Id: post-heading\n"
        )
        self.assertEqual(
            artifact_meta.list_metadata_bullets(spec_like, leading_block_only=False),
            [
                ("Id", "abc123"),
                ("Constrained-by", "spec1"),
                ("Constrained-by", "spec2"),
            ],
        )

        backlog_like = (
            "- Id: abc123\n"
            "\n"
            "- Summary: First line\n"
            "  - indented sub-bullet\n"
            "- Work-Kind: bug\n"
            "## Workflow history\n"
            "- Status: ignored\n"
        )
        self.assertEqual(
            artifact_meta.list_metadata_bullets(backlog_like, leading_block_only=True),
            [
                ("Id", "abc123"),
                ("Summary", "First line"),
            ],
        )
        self.assertEqual(
            artifact_meta.list_metadata_bullets(backlog_like, leading_block_only=False),
            [
                ("Id", "abc123"),
                ("Summary", "First line"),
                ("Work-Kind", "bug"),
            ],
        )
