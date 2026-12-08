"""Behavioral tests for the shared history-record reader across attention, check_engine, and plan_readiness.

Fences the canonical workflow history bounding rule against indented-quotation and prose-separation
hazards (findings F-03, F-04, F-05 of IPD 62hiz-kis25).
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from agent_workflows import attention, check_engine, plan_readiness
from tests.record_builder import RecordBuilder


class TestHistoryConsumersSharedReader(unittest.TestCase):
    def test_gate_case_indented_quoted_review_does_not_attest_readiness(self):
        """Case (a) / F-04: indented quoted review record cannot attest readiness or verdict.

        A plan whose only real record is to-review, carrying Readiness: go-pending-approval,
        followed by blank line, column-zero prose, blank line, and indented quoted review record,
        must have history_has_review_record False, newest_verdict (None, ''), and
        is_plan_review_approved False.
        """
        with tempfile.TemporaryDirectory() as td:
            plan_path = Path(td) / "20261012-testset-01-tst001-test-plan.ipd.md"
            plan_text = RecordBuilder().plan(
                title="Test Plan",
                when="2026-10-12",
                status="reviewed",
                id6="tst001",
                raw_fields={"Readiness": "go-pending-approval"},
                history=[
                    "- 2026-10-12 to-review (aw set): authored\n\n"
                    "Here is a column-zero prose note explaining background.\n\n"
                    "    - 2026-10-12 reviewed (aw set): /plan-review (x): APPROVE; none"
                ],
                body="## Goal\n\nDescribe goal here.\n",
                text_only=True,
            )
            plan_path.write_text(plan_text, encoding="utf-8")

            self.assertFalse(plan_readiness.history_has_review_record(plan_text))
            self.assertEqual(plan_readiness.newest_verdict(plan_text), (None, ""))
            self.assertFalse(plan_readiness.is_plan_review_approved(plan_path))

    def test_gate_case_indented_quoted_review_under_real_reject(self):
        """Case (a2): indented quoted review record separated by prose under real REJECT.

        The quoted APPROVE is excluded by the column-zero prose boundary; newest_verdict
        returns the NEGATIVE polarity read from the real record.
        """
        with tempfile.TemporaryDirectory() as td:
            plan_path = Path(td) / "20261012-testset-01-tst002-test-plan-reject.ipd.md"
            reject_line = "- 2026-10-12 reviewed (aw set): /plan-review (x): REJECT - NEEDS REPLAN; major findings"
            plan_text = (
                "# IPD: Test Plan\n\n"
                "- Date: 2026-10-12\n"
                "- Status: reviewed\n"
                "- Id: tst002\n"
                "- Readiness: go-pending-approval\n\n"
                "## Workflow history\n\n"
                f"{reject_line}\n\n"
                "Here is a column-zero prose note explaining background.\n\n"
                "    - 2026-10-12 reviewed (aw set): /plan-review (x): APPROVE; none\n\n"
                "## Goal\n\nDescribe goal here.\n"
            )
            plan_path.write_text(plan_text, encoding="utf-8")

            polarity, entry = plan_readiness.newest_verdict(plan_text)
            self.assertEqual(polarity, plan_readiness.NEGATIVE)
            self.assertEqual(entry, reject_line)

    def test_backlog_indented_history_ignored_by_attention_scan(self):
        """Case (b): backlog item whose only history-shaped line is indented.

        attention.scan on a repo holding that item reports last_history_at as None.
        """
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            bdir = root / ".aw" / "records" / "backlog" / "open"
            bdir.mkdir(parents=True)
            item_path = bdir / "20261012-testset-01-tst003-indented.backlog.md"
            item_path.write_text(
                RecordBuilder().backlog(
                    id6="tst003",
                    status="open",
                    set="testset",
                    priority="low",
                    work_kind="bug",
                    summary="Test backlog item with indented history",
                    history=[],
                    body="    - 2026-10-12 created: indented line",
                    text_only=True,
                ),
                encoding="utf-8",
            )
            items, _ = attention.scan(root)
            matched = [it for it in items if it.id == "tst003"]
            self.assertEqual(len(matched), 1)
            self.assertIsNone(matched[0].last_history_at)

    def test_prose_bounded_history_in_check_engine_date_readers(self):
        """Case (b2) / F-05: column-zero records following column-zero prose lines are excluded.

        A backlog item whose block is 'Some prose' followed by done/graduated lines yields
        None for _item_close_date and _item_graduated_date. A spec of the same shape with an
        implementing line yields None for _spec_implementing_date.
        """
        b_text = RecordBuilder().backlog(
            id6="tst004",
            status="done",
            set="testset",
            priority="low",
            work_kind="bug",
            summary="Test item",
            history=[],
            body=(
                "Some prose\n"
                "- 2026-10-12 done (aw set): finished\n"
                "- 2026-10-11 graduated (aw set): graduated to plan"
            ),
            text_only=True,
        )
        s_text = (
            RecordBuilder().spec(
                title="Test Spec",
                id6="tst005",
                status="implementing",
                set="testset",
                body="",
                history=[],
                text_only=True,
            )
            + "Some prose\n"
            + "- 2026-10-12 implementing (aw set): start implementation\n"
        )

        self.assertIsNone(check_engine._item_close_date(b_text))
        self.assertIsNone(check_engine._item_graduated_date(b_text))
        self.assertIsNone(check_engine._spec_implementing_date(s_text))

    def test_multiline_wrapped_plan_record_preserves_subsequent_records(self):
        """Case (c): wrapped multi-line plan record keeps every following record visible.

        A column-zero record directly followed by an indented continuation, then two more
        column-zero records: extract_newest_history_entry returns the first record, and
        history_has_review_record sees the review record placed third.
        """
        first_record = "- 2026-10-12 to-review (aw set): first line of record"
        plan_text = (
            "# IPD: Test Multi-line Plan\n\n"
            "- Date: 2026-10-12\n"
            "- Status: reviewed\n"
            "- Id: tst006\n\n"
            "## Workflow history\n\n"
            f"{first_record}\n"
            "    indented continuation line\n"
            "- 2026-10-11 draft (aw set): created draft\n"
            "- 2026-10-10 reviewed (aw set): /plan-review (x): APPROVE; initial review\n\n"
            "## Goal\n\nGoal text\n"
        )

        self.assertEqual(
            plan_readiness.extract_newest_history_entry(plan_text), first_record
        )
        self.assertTrue(plan_readiness.history_has_review_record(plan_text))

    def test_check_engine_in_memory_date_readers_positive_bullet_and_yaml_fixtures(
        self,
    ):
        """In-memory check_engine date readers parse multi-record wrapped bullet and YAML-mirror histories via read_text."""
        bullet_backlog = (
            "# Backlog Item\n\n"
            "- Id: pos001\n"
            "- Status: done\n"
            "- Set: alignhistory\n"
            "- Priority: medium\n"
            "- Work-Kind: bug\n\n"
            "## Workflow history\n\n"
            "- 2026-11-24 done (aw set): closed after verification\n"
            "  wrapped continuation describing evidence\n"
            "- 2026-11-20 graduated (aw set): handed off to plan 23weq-zum77\n"
            "  wrapped continuation describing handoff\n"
            "- 2026-11-18 open (aw backlog new): filed\n\n"
            "## Summary\n\nPositive bullet backlog fixture.\n"
        )
        yaml_backlog = (
            "---\n"
            "id: pos002\n"
            "status: done\n"
            "---\n"
            "<!-- aw-managed: metadata lives in .aw/records/meta/pos002.jsonl -->\n\n"
            "## Summary\n\nPositive YAML mirror backlog fixture.\n\n"
            "## Workflow history\n\n"
            "- 2026-11-25 done (aw set): closed\n"
            "  wrapped line on done record\n"
            "- 2026-11-21 set (aw backlog set): graduated to alignhistory\n"
            "  wrapped line on graduated record\n"
            "- 2026-11-19 open (aw backlog new): filed\n"
        )
        bullet_spec = (
            "# Spec: History Alignment\n\n"
            "- Id: pos003\n"
            "- Status: implementing\n"
            "- Set: alignhistory\n\n"
            "## Workflow history\n\n"
            "- 2026-11-23 note (aw specs note): mid-flight check\n"
            "  wrapped note continuation\n"
            "- 2026-11-22 implementing (aw specs set): implementation began\n"
            "  wrapped implementing continuation\n"
            "- 2026-11-18 approved (aw specs set): maintainer approved\n\n"
            "## Requirements\n\nPositive bullet spec fixture.\n"
        )
        yaml_spec = (
            "---\n"
            "id: pos004\n"
            "status: implementing\n"
            "---\n"
            "<!-- aw-managed: metadata lives in .aw/records/meta/pos004.jsonl -->\n\n"
            "# Spec: History Alignment YAML Mirror\n\n"
            "## Workflow history\n\n"
            "- 2026-11-26 note (aw specs note): status update\n"
            "  wrapped note detail\n"
            "- 2026-11-24 set (aw specs set): implementing via alignhistory\n"
            "  wrapped implementing detail\n"
            "- 2026-11-20 approved (aw specs set): approved\n"
        )

        self.assertEqual(check_engine._item_close_date(bullet_backlog), "20261124")
        self.assertEqual(check_engine._item_graduated_date(bullet_backlog), "20261120")
        self.assertEqual(check_engine._item_close_date(yaml_backlog), "20261125")
        self.assertEqual(check_engine._item_graduated_date(yaml_backlog), "20261121")
        self.assertEqual(check_engine._spec_implementing_date(bullet_spec), "20261122")
        self.assertEqual(check_engine._spec_implementing_date(yaml_spec), "20261124")

    def test_check_engine_in_memory_date_readers_ignore_indented_and_quoted_records(
        self,
    ):
        """Indented-only and blank-separated indented-quotation records are ignored by all three in-memory readers."""
        indented_only_backlog = (
            "---\n"
            "id: neg001\n"
            "status: done\n"
            "---\n\n"
            "## Workflow history\n\n"
            "    - 2026-11-25 done (aw set): indented quoted done\n"
            "    - 2026-11-24 graduated (aw set): indented quoted graduated\n"
        )
        indented_only_spec = (
            "# Spec: Indented Only\n\n"
            "- Id: neg002\n"
            "- Status: implementing\n\n"
            "## Workflow history\n\n"
            "    - 2026-11-25 implementing (aw specs set): indented quoted implementing\n"
        )
        self.assertIsNone(check_engine._item_close_date(indented_only_backlog))
        self.assertIsNone(check_engine._item_graduated_date(indented_only_backlog))
        self.assertIsNone(check_engine._spec_implementing_date(indented_only_spec))

        blank_quoted_backlog = (
            "# Backlog With Blank-Separated Quoted Records\n\n"
            "- Id: neg003\n"
            "- Status: done\n\n"
            "## Workflow history\n\n"
            "- 2026-11-18 open (aw backlog new): real unquoted record\n\n"
            "    - 2026-11-25 done (aw set): quoted done after blank line\n"
            "    - 2026-11-24 graduated (aw set): quoted graduated after blank line\n"
            "- 2026-11-26 graduated (aw set): trailing after ended block\n"
        )
        blank_quoted_yaml_backlog = (
            "---\n"
            "id: neg004\n"
            "status: graduated\n"
            "---\n\n"
            "## Workflow history\n\n"
            "- 2026-11-19 graduated (aw set): real graduated record\n\n"
            "    - 2026-11-28 done (aw set): quoted done after blank line\n"
            "- 2026-11-27 graduated (aw set): trailing after ended block\n"
        )
        blank_quoted_spec = (
            "---\n"
            "id: neg005\n"
            "status: approved\n"
            "---\n\n"
            "## Workflow history\n\n"
            "- 2026-11-18 approved (aw specs set): real approved record\n\n"
            "    - 2026-11-25 implementing (aw specs set): quoted implementing after blank line\n"
            "- 2026-11-26 implementing (aw specs set): trailing after ended block\n"
        )
        blank_quoted_spec_with_real = (
            "# Spec With Real Implementing And Quoted Newer Implementing\n\n"
            "- Id: neg006\n"
            "- Status: implementing\n\n"
            "## Workflow history\n\n"
            "- 2026-11-20 implementing (aw specs set): real implementing record\n\n"
            "    - 2026-11-28 implementing (aw specs set): quoted implementing after blank line\n"
        )

        self.assertEqual(
            check_engine._item_close_date(blank_quoted_backlog), "20261118"
        )
        self.assertIsNone(check_engine._item_graduated_date(blank_quoted_backlog))
        self.assertEqual(
            check_engine._item_close_date(blank_quoted_yaml_backlog), "20261119"
        )
        self.assertEqual(
            check_engine._item_graduated_date(blank_quoted_yaml_backlog), "20261119"
        )
        self.assertIsNone(check_engine._spec_implementing_date(blank_quoted_spec))
        self.assertEqual(
            check_engine._spec_implementing_date(blank_quoted_spec_with_real),
            "20261120",
        )


if __name__ == "__main__":
    unittest.main()
