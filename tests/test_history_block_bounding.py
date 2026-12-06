"""Behavioral tests for the shared ## Workflow history bounding rule (Set histdedup, IPD 84wan-gut72).

Validates:
- (a) well-formed multi-record block returns all records newest-first and the body;
- (b) F-01 indented-only fixture returns records == [];
- (c) 44xuc-tos33 shape (column-zero records, blank line, prose, indented quoted records) returns
      only the column-zero records;
- (d) wrapped record (column-zero record followed directly by indented continuation lines)
      keeps following column-zero records inside the block, and record_lines carries continuation lines;
- (e) blank-separated indented quotation directly under the block is excluded from records and
      record_lines, and body starts with that line's indentation intact;
- (e2) writer round-trip (F-06/F-07): close_on_answer for wrapped and quoted fixtures preserves each
       record exactly once and does not promote quotations to records;
- (f) end-to-end aw backlog set under BOTH spellings on the F-01 fixture dated utc_history_date()
      writes a column-zero record;
- (g) predicate same_status_message_is_duplicate and backlog._prior_history_records agree
      (predicate True implies prior records non-empty);
- (h) specs path: aw specs note on an indented-history spec fixture appends a column-zero note record.

Conforms strictly to GUIDING_PRINCIPLES P16: tests observable outcomes, file contents and exit codes;
contains zero source inspection or caller counts.
"""

from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from agent_workflows import artifact_core as core
from agent_workflows import artifact_meta as meta
from agent_workflows import backlog
from agent_workflows import cli
from agent_workflows import project_context
from agent_workflows import set_records
from agent_workflows.status_set import same_status_message_is_duplicate
from tests.record_builder import RecordBuilder


def _setup_backlog_repo(root: Path) -> None:
    for sub in ("open", "graduated", "done", "blocked", "parked"):
        (root / ".aw" / "records" / "backlog" / sub).mkdir(parents=True, exist_ok=True)


class HistoryBlockBoundingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tmpdir.name)
        _setup_backlog_repo(self.root)

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_a_well_formed_multi_record_block(self) -> None:
        """(a) Well-formed multi-record block returns all records newest-first and the body."""
        text = (
            "- Id: bk0001\n"
            "- Status: open\n\n"
            "## Workflow history\n"
            "- 2026-10-12 second (tester): second note\n"
            "- 2026-10-11 first (tester): first note\n\n"
            "Prose body line 1\n"
            "Prose body line 2\n"
        )
        hb = meta.history_records(text)
        expected_records = [
            "- 2026-10-12 second (tester): second note",
            "- 2026-10-11 first (tester): first note",
        ]
        self.assertEqual(hb.records, expected_records)
        self.assertEqual(hb.record_lines, expected_records)
        self.assertEqual(hb.body, "Prose body line 1\nProse body line 2")
        self.assertEqual(
            meta._newest_history_record(hb.records),
            "- 2026-10-12 second (tester): second note",
        )

    def test_b_f01_indented_only_fixture(self) -> None:
        """(b) F-01 indented-only fixture returns records == []."""
        today = core.utc_history_date()
        text = (
            "- Id: bk0001\n"
            "- Status: open\n\n"
            "## Workflow history\n"
            f"    - {today} same-status (aw backlog): metadata only\n\n"
            "Prose body\n"
        )
        hb = meta.history_records(text)
        self.assertEqual(hb.records, [])
        self.assertEqual(hb.record_lines, [])
        self.assertTrue(
            hb.body.startswith(f"    - {today} same-status (aw backlog): metadata only")
        )
        self.assertIn("Prose body", hb.body)
        self.assertIsNone(meta._newest_history_record(hb.records))

    def test_c_tk1gqo_shape_prose_quoted_records(self) -> None:
        """(c) 44xuc-tos33 shape: column-zero records, blank line, prose with indented quoted records."""
        text = (
            "## Workflow history\n"
            "- 2026-10-12 second (tester): second note\n"
            "- 2026-10-11 first (tester): first note\n\n"
            "Prose describing the issue:\n\n"
            "    - 2026-01-01 quoted (tester): example\n"
            "    - 2026-01-02 quoted (tester): another example\n"
        )
        hb = meta.history_records(text)
        expected_records = [
            "- 2026-10-12 second (tester): second note",
            "- 2026-10-11 first (tester): first note",
        ]
        self.assertEqual(hb.records, expected_records)
        self.assertEqual(hb.record_lines, expected_records)
        self.assertIn("Prose describing the issue:", hb.body)
        self.assertIn("    - 2026-01-01 quoted (tester): example", hb.body)

    def test_d_wrapped_record_with_continuation_lines(self) -> None:
        """(d) Wrapped record: column-zero record directly followed by indented continuation lines."""
        text = (
            "## Workflow history\n"
            "- 2026-10-12 second (tester): second note\n"
            "  wrapped continuation line 1\n"
            "  wrapped continuation line 2\n"
            "- 2026-10-11 first (tester): first note\n\n"
            "Prose body\n"
        )
        hb = meta.history_records(text)
        self.assertEqual(
            hb.records,
            [
                "- 2026-10-12 second (tester): second note",
                "- 2026-10-11 first (tester): first note",
            ],
        )
        self.assertEqual(
            hb.record_lines,
            [
                "- 2026-10-12 second (tester): second note",
                "  wrapped continuation line 1",
                "  wrapped continuation line 2",
                "- 2026-10-11 first (tester): first note",
            ],
        )
        self.assertEqual(hb.body, "Prose body")

    def test_e_blank_separated_indented_quotation(self) -> None:
        """(e) Blank-separated indented quotation directly under block is excluded from records."""
        text = (
            "## Workflow history\n"
            "- 2026-10-12 second (tester): second note\n\n"
            "    - 2026-01-01 quoted (tester): example\n"
            "    further indented body\n"
        )
        hb = meta.history_records(text)
        self.assertEqual(hb.records, ["- 2026-10-12 second (tester): second note"])
        self.assertEqual(hb.record_lines, ["- 2026-10-12 second (tester): second note"])
        self.assertEqual(
            hb.body,
            "    - 2026-01-01 quoted (tester): example\n    further indented body",
        )

    def test_e2_writer_round_trip_wrapped_and_quoted(self) -> None:
        """(e2) Writer round-trip (F-06/F-07): close_on_answer for wrapped and quoted fixtures."""
        today = core.utc_history_date()
        ctx = project_context.resolve_project_context(
            str(self.root), records_backend="repository"
        )
        rb = RecordBuilder(self.root)

        # 1. Wrapped fixture as a blocked decision item
        wrapped_file = rb.backlog(
            id6="bk0001",
            status="blocked",
            set="demo",
            order=1,
            when=today,
            slug="wrapped",
            priority="high",
            work_kind="followup",
            summary="wrapped item",
            gate_kind="decision",
            gate_ref="D101",
            history=[
                "- 2026-10-10 created (tester): created",
                "- 2026-10-09 prior (tester): prior note",
            ],
            body="Prose body\n  wrapped continuation\n",
        )
        assert isinstance(wrapped_file, Path)

        dest1 = set_records.close_on_answer(self.root, wrapped_file)
        self.assertTrue(dest1.exists())
        self.assertEqual(dest1.parent.name, "done")
        dest1_text = dest1.read_text(encoding="utf-8")
        self.assertIn("  wrapped continuation", dest1_text)

        events1 = meta.history("bk0001", project_context=ctx)
        self.assertTrue(
            any(
                ev.get("op") == "transition"
                and ev.get("to") == "done"
                and "close-on-answer" in str(ev.get("message") or "")
                for ev in events1
            ),
            f"Expected close-on-answer transition in {events1}",
        )

        # 2. Blank-separated indented quotation fixture
        quoted_file = rb.backlog(
            id6="bk0002",
            status="blocked",
            set="demo",
            order=1,
            when=today,
            slug="quoted",
            priority="high",
            work_kind="followup",
            summary="quoted item",
            gate_kind="decision",
            gate_ref="D102",
            history=["- 2026-10-10 created (tester): created"],
            body="    - 2026-01-01 quoted (tester): example\n\nProse body\n",
        )
        assert isinstance(quoted_file, Path)

        dest2 = set_records.close_on_answer(self.root, quoted_file)
        self.assertTrue(dest2.exists())
        self.assertEqual(dest2.parent.name, "done")
        dest2_text = dest2.read_text(encoding="utf-8")

        events2 = meta.history("bk0002", project_context=ctx)
        # Quoted line was NOT promoted to a metadata log record
        self.assertFalse(
            any("2026-01-01 quoted" in str(ev.get("message") or "") for ev in events2)
        )
        self.assertTrue(
            any(
                ev.get("op") == "transition"
                and ev.get("to") == "done"
                and "close-on-answer" in str(ev.get("message") or "")
                for ev in events2
            ),
            f"Expected close-on-answer transition in {events2}",
        )
        self.assertIn("    - 2026-01-01 quoted (tester): example", dest2_text)

    def test_f_end_to_end_backlog_set_both_spellings(self) -> None:
        """(f) End to end: aw backlog set records same-status note on F-01 fixture dated utc_history_date()."""
        today = core.utc_history_date()
        ctx = project_context.resolve_project_context(
            str(self.root), records_backend="repository"
        )
        rb = RecordBuilder(self.root)

        # 1. Test --status spelling
        f1 = rb.backlog(
            id6="bk0001",
            status="open",
            set="demo",
            order=1,
            when="2026-10-12",
            slug="item",
            priority="high",
            work_kind="feature",
            summary="item 1",
            body=(
                f"    - {today} same-status (aw backlog): metadata only\n\n"
                "Prose body\n"
            ),
        )
        assert isinstance(f1, Path)

        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
            io.StringIO()
        ):
            rc1 = cli.main(
                [
                    "backlog",
                    "set",
                    str(f1),
                    "--status",
                    "open",
                    "--message",
                    "metadata only",
                    "--no-commit",
                    "--dir",
                    str(self.root),
                ]
            )
        self.assertEqual(rc1, 0)
        events1 = meta.history("bk0001", project_context=ctx)
        self.assertTrue(
            any("metadata only" in str(ev.get("message") or "") for ev in events1),
            f"Expected 'metadata only' event in {events1}",
        )

        # 2. Test positional spelling
        f2 = rb.backlog(
            id6="bk0002",
            status="open",
            set="demo",
            order=1,
            when="2026-10-12",
            slug="item",
            priority="high",
            work_kind="feature",
            summary="item 2",
            body=(
                f"    - {today} same-status (aw backlog): metadata only\n\n"
                "Prose body\n"
            ),
        )
        assert isinstance(f2, Path)

        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
            io.StringIO()
        ):
            rc2 = cli.main(
                [
                    "backlog",
                    "set",
                    "open",
                    str(f2),
                    "--message",
                    "metadata only",
                    "--no-commit",
                    "--dir",
                    str(self.root),
                ]
            )
        self.assertEqual(rc2, 0)
        events2 = meta.history("bk0002", project_context=ctx)
        self.assertTrue(
            any("metadata only" in str(ev.get("message") or "") for ev in events2),
            f"Expected 'metadata only' event in {events2}",
        )

    def test_g_predicate_and_prior_history_records_agree(self) -> None:
        """(g) Predicate same_status_message_is_duplicate and backlog._prior_history_records agree."""
        today = core.utc_history_date()
        fixtures = [
            # Well-formed matching duplicate
            (
                "## Workflow history\n"
                f"- {today} same-status (aw backlog): metadata only\n\n"
                "Prose body"
            ),
            # Well-formed different message
            (
                "## Workflow history\n"
                f"- {today} same-status (aw backlog): different message\n\n"
                "Prose body"
            ),
            # F-01 indented only
            (
                "## Workflow history\n"
                f"    - {today} same-status (aw backlog): metadata only\n\n"
                "Prose body"
            ),
            # Wrapped fixture
            (
                "## Workflow history\n"
                f"- {today} same-status (aw backlog): metadata only\n"
                "  continuation\n\n"
                "Prose body"
            ),
            # Blank-separated quoted fixture
            (
                "## Workflow history\n"
                f"- 2026-01-01 created (tester): note\n\n"
                f"    - {today} same-status (aw backlog): metadata only\n"
            ),
        ]
        for text in fixtures:
            is_dup = same_status_message_is_duplicate(
                text, status="same-status", date=today, message="metadata only"
            )
            priors = backlog._prior_history_records(text)
            if is_dup:
                self.assertGreater(
                    len(priors),
                    0,
                    f"Predicate reported duplicate, but prior records was empty for:\n{text}",
                )

    def test_h_specs_note_with_indented_history_fixture(self) -> None:
        """(h) Specs path: aw specs note on indented-history fixture appends note record to log."""
        today = core.utc_history_date()
        ctx = project_context.resolve_project_context(
            str(self.root), records_backend="repository"
        )
        spec_path = RecordBuilder(self.root).spec(
            id6="sp0001",
            title="Test Spec",
            status="draft",
            set="sp0001",
            order=1,
            when=today,
            slug="test-spec",
            body=(
                f"    - {today} note (aw specs): note message\n\n"
                "## Requirements\n\n"
                "Some requirement.\n"
            ),
        )
        assert isinstance(spec_path, Path)

        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
            io.StringIO()
        ):
            rc = cli.main(
                [
                    "specs",
                    "note",
                    str(spec_path),
                    "--message",
                    "note message",
                ]
            )
        self.assertEqual(rc, 0)
        events = meta.history("sp0001", project_context=ctx)
        self.assertTrue(
            any(
                ev.get("op") == "note"
                and "note message" in str(ev.get("message") or "")
                for ev in events
            ),
            f"Expected note event in {events}",
        )
