"""Tests restoring outcome coverage for history provenance and sidecar routing.

Fences the durability and provenance behaviors restored after being trimmed in 19313eed:
- Prior inline history preservation through backlog transitions (E-03(d))
- Prior inline history preservation through specs note (E-03(e))
- Spec 20260818-62gab-muh89-02 AC1 pin, amended by spec 45xew-rij49 AC-31: no sidecar write + inline prepend preservation (E-03(g))
"""

from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from agent_workflows import artifact_meta as _meta
from agent_workflows import cli, record_history
from tests.record_builder import RecordBuilder


class HistoryProvenanceRoutingTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.dir = self.root / ".aw" / "records" / "backlog" / "open"
        self.dir.mkdir(parents=True)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_a_legacy_item_keeps_every_prior_record_through_a_transition(self) -> None:
        """(d) aw backlog set --status on a multi-record item preserves every prior log event."""
        item = Path(
            RecordBuilder(self.root).backlog(
                id6="lg0001",
                status="open",
                priority="medium",
                work_kind="chore",
                set="demo",
                summary="x",
                slug="x",
                when="2026-01-01",
                history=[
                    "- 2026-03-03 set (aw backlog): third",
                    "- 2026-02-02 set (aw backlog): second",
                    "- 2026-01-01 created (aw backlog): first",
                ],
            )
        )
        ctx = _meta.legacy_context(self.root)
        before = _meta.history("lg0001", project_context=ctx)
        self.assertGreaterEqual(len(before), 3)

        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
            io.StringIO()
        ):
            rc = cli.main(
                [
                    "backlog",
                    "set",
                    str(item),
                    "--status",
                    "done",
                    "--message",
                    "a real transition",
                    "--no-commit",
                    "--dir",
                    str(self.root),
                ]
            )
        self.assertEqual(rc, 0)
        moved = self.root / ".aw" / "records" / "backlog" / "done" / item.name
        self.assertTrue(moved.is_file())
        after = _meta.history("lg0001", project_context=ctx)
        self.assertEqual(len(after), len(before) + 1)
        self.assertEqual(after[-1].get("message"), "a real transition")
        self.assertEqual(
            after[:-1], before, "every prior event must survive verbatim, in order"
        )

    def test_specs_preserves_inline(self) -> None:
        """(e) aw specs note twice on a multi-record spec preserves every prior event in order."""
        spec = Path(
            RecordBuilder(self.root).spec(
                title="demo",
                slug="demo",
                when="2026-01-01",
                status="draft",
                disposition="draft",
                id6="aaa333",
                history=["- 2026-01-02 to-review (t): b", "- 2026-01-01 draft (t): a"],
            )
        )
        ctx = _meta.legacy_context(self.root)
        before = _meta.history("aaa333", project_context=ctx)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
            io.StringIO()
        ):
            rc1 = cli.main(
                [
                    "specs",
                    "note",
                    str(spec),
                    "--message",
                    "first note",
                    "--date",
                    "2026-01-03",
                ]
            )
            rc2 = cli.main(
                [
                    "specs",
                    "note",
                    str(spec),
                    "--message",
                    "second note",
                    "--date",
                    "2026-01-04",
                ]
            )
        self.assertEqual(rc1, 0)
        self.assertEqual(rc2, 0)

        after = _meta.history("aaa333", project_context=ctx)
        self.assertEqual(len(after), len(before) + 2)
        self.assertEqual(after[:-2], before)
        self.assertEqual(after[-2].get("op"), "note")
        self.assertEqual(after[-2].get("message"), "first note")
        self.assertEqual(after[-1].get("op"), "note")
        self.assertEqual(after[-1].get("message"), "second note")

    def test_backlog_set_writes_no_sidecar_and_preserves_inline(self) -> None:
        """(g) aw backlog set --status writes no sidecar line and appends one log event leaving priors in place."""
        item = Path(
            RecordBuilder(self.root).backlog(
                id6="aaa111",
                status="open",
                priority="medium",
                work_kind="chore",
                set="demo",
                summary="x",
                slug="x",
                when="2026-01-01",
                history=[
                    "- 2026-01-02 set (aw backlog): newer",
                    "- 2026-01-01 created (aw backlog): x",
                ],
            )
        )
        ctx = _meta.legacy_context(self.root)
        before = _meta.history("aaa111", project_context=ctx)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
            io.StringIO()
        ):
            rc = cli.main(
                [
                    "backlog",
                    "set",
                    str(item),
                    "--status",
                    "done",
                    "--message",
                    "finished",
                    "--dir",
                    str(self.root),
                    "--no-commit",
                ]
            )
        self.assertEqual(rc, 0)
        moved = self.root / ".aw" / "records" / "backlog" / "done" / item.name
        self.assertTrue(moved.is_file())
        after = _meta.history("aaa111", project_context=ctx)
        self.assertEqual(len(after), len(before) + 1, after)
        self.assertEqual(after[-1].get("message"), "finished")
        self.assertEqual(after[:-1], before)

        # The sidecar writer is retired (spec 45xew-rij49 5.2 step 2, AC-31): no line, no file.
        self.assertEqual(record_history.read_for(self.root, "aaa111"), [])
        self.assertFalse(record_history.history_path(self.root).exists())
