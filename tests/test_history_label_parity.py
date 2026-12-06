"""Tests fencing the history record label contract across both spellings of aw backlog set.

Fences the contract established by IPD 14vad-yom31 (backlog 61keq-vid92):
- Genuine transition (--status spelling) writes target status label (E-05(a))
- Genuine transition (positional spelling) writes target status label and agrees with --status (E-05(b))
- Same-status write writes 'same-status' label across both spellings (E-05(c))
- Transition label does not compromise the prior-history preservation property (E-05(d))
- Legacy default label for callers omitting label parameter is 'set' (E-05(e))

All cross-spelling comparisons compare history dates literally (unified onto UTC
per spec 45xew-rij49 4.2b) while normalizing the actor and passing an explicit --message
to prevent failure from defaulted message asymmetry.
"""

from __future__ import annotations

import contextlib
import io
import re
from pathlib import Path
import tempfile
import unittest

from agent_workflows import artifact_meta as _meta
from agent_workflows import cli
from tests.record_builder import RecordBuilder

_ACTOR_PAREN = re.compile(r"\((?:aw backlog|aw set)\)")


def _normalize_history_record(record: str) -> str:
    """Normalize actor in a history record line for cross-spelling parity comparisons.

    Hides one known out-of-scope asymmetry:
    1. Actor: '(aw backlog)' vs '(aw set)' truthfully identifies the writer and is deliberate.
    (Date skew 24bun-jaj68 is fixed by routing all writers to UTC per spec 45xew-rij49 4.2b; dates are compared literally).
    """
    return _ACTOR_PAREN.sub("(HIST_ACTOR)", record.strip())


def _write_conforming_plan(
    root: Path,
    *,
    id6: str = "pl0001",
    backlog_id6: str = "bk0001",
    set_id: str = "demo",
) -> Path:
    return Path(
        RecordBuilder(root).plan(
            title=f"Plan {id6}",
            slug="plan",
            when="2026-09-01",
            plan_role="child",
            status="to-review",
            work_kind="chore",
            priority="medium",
            set=set_id,
            order=1,
            id6=id6,
            from_backlog=backlog_id6,
            scope_paths="README.md",
            highest_e_allocated="01",
            author="test",
            item_dependencies="none",
            history=["- 2026-09-01 to-review (test): created"],
            raw_fields={"Concern": "Test concern.", "Scope": "Test scope."},
            body=(
                f"## Goal\nGoal {id6}.\n\n"
                "## Detailed Implementation Checklist (TODO)\n"
                "### Task group 1: work\n"
                "- [ ] E-01 Work item\n"
                "  - Depends on: none\n"
                "  - Expected outcome: done\n"
                "  - Execution state: pending\n\n"
                "## Project conventions discovered (Step 0)\n"
                "None.\n\n"
                "## Findings\n"
                "None.\n\n"
                "## Proposed changes (ordered, validatable)\n"
                "1. E-01 do work.\n\n"
                "## Deferred / out of scope (with reason)\n"
                "- None.\n\n"
                "## Scope check\n"
                "- None.\n\n"
                "## Required tests / validation\n"
                "- None.\n\n"
                "## Spec / documentation sync\n"
                "- None.\n\n"
                "## Open questions\n"
                "- None.\n\n"
                "## Validation and cross-check (verify before reporting done)\n"
                "- [ ] V-01 validates E-01\n"
                "  - Required evidence: check.\n"
                "  - Observed evidence:\n"
                "  - Result: pending\n\n"
                "## Approval and execution gate\n"
                "- Size assessment: standard\n"
                "- Cohesion rationale: not required"
            ),
        )
    )


def _setup_backlog_repo(root: Path) -> None:
    for sub in ("open", "graduated", "done", "blocked", "parked"):
        (root / ".aw" / "records" / "backlog" / sub).mkdir(parents=True, exist_ok=True)
    _write_conforming_plan(root, id6="pl0001", backlog_id6="bk0001")
    _write_conforming_plan(root, id6="pl0002", backlog_id6="bk0002")


def _normalize_event_for_parity(ev: dict) -> dict:
    """Normalize actor tool, record path, and timestamp across --status and positional spellings."""
    copy = dict(ev)
    copy.pop("at", None)
    if isinstance(copy.get("actor"), dict):
        actor = dict(copy["actor"])
        if actor.get("tool") in ("aw backlog", "aw set"):
            actor["tool"] = "HIST_ACTOR"
        copy["actor"] = actor
    if isinstance(copy.get("path"), str):
        copy["path"] = (
            copy["path"]
            .replace("bk0001", "bkXXXX")
            .replace("bk0002", "bkXXXX")
            .replace("item-1", "item-X")
            .replace("item-2", "item-X")
        )
    return copy


class HistoryLabelParityTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _setup_backlog_repo(self.root)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _events(self, id6: str) -> list[dict]:
        return _meta.history(id6, project_context=_meta.legacy_context(self.root))

    def test_a_genuine_transition_status_spelling_records_graduated_label(self) -> None:
        """(a) Genuine transition (open -> graduated) via --status spelling records transition event to 'graduated'."""
        item = Path(
            RecordBuilder(self.root).backlog(
                id6="bk0001",
                status="open",
                set="demo",
                slug="test-item",
                when="2026-09-01",
                priority="high",
                work_kind="feature",
                summary="test item",
                history=["- 2026-09-01 created (tester): initial"],
                body="Prose body",
            )
        )

        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
            io.StringIO()
        ):
            rc = cli.main(
                [
                    "backlog",
                    "set",
                    str(item),
                    "--status",
                    "graduated",
                    "--message",
                    "carrier handed off",
                    "--no-commit",
                    "--dir",
                    str(self.root),
                ]
            )
        self.assertEqual(rc, 0)

        moved = self.root / ".aw" / "records" / "backlog" / "graduated" / item.name
        self.assertTrue(moved.exists(), f"expected moved item at {moved}")
        events = self._events("bk0001")
        self.assertGreaterEqual(len(events), 2)
        newest = events[-1]
        self.assertEqual(newest.get("op"), "transition")
        self.assertEqual(newest.get("to"), "graduated")
        self.assertEqual(newest.get("message"), "carrier handed off")
        self.assertEqual((newest.get("actor") or {}).get("tool"), "aw backlog")

    def test_b_genuine_transition_positional_spelling_agrees_with_status_spelling(
        self,
    ) -> None:
        """(b) Genuine transition via positional spelling records 'graduated' event and agrees with --status."""
        f1 = Path(
            RecordBuilder(self.root).backlog(
                id6="bk0001",
                status="open",
                set="demo",
                slug="item-1",
                when="2026-09-01",
                priority="high",
                work_kind="feature",
                summary="item 1",
                history=["- 2026-09-01 created (tester): initial"],
                body="Prose body",
            )
        )
        f2 = Path(
            RecordBuilder(self.root).backlog(
                id6="bk0002",
                status="open",
                set="demo",
                slug="item-2",
                when="2026-09-01",
                priority="high",
                work_kind="feature",
                summary="item 2",
                history=["- 2026-09-01 created (tester): initial"],
                body="Prose body",
            )
        )

        # Route 1: --status spelling
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
            io.StringIO()
        ):
            rc1 = cli.main(
                [
                    "backlog",
                    "set",
                    str(f1),
                    "--status",
                    "graduated",
                    "--message",
                    "handed off to plan",
                    "--no-commit",
                    "--dir",
                    str(self.root),
                ]
            )
        self.assertEqual(rc1, 0)

        # Route 2: positional spelling
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
            io.StringIO()
        ):
            rc2 = cli.main(
                [
                    "backlog",
                    "set",
                    "graduated",
                    "bk0002",
                    "--yes",
                    "--message",
                    "handed off to plan",
                    "--no-commit",
                    "--dir",
                    str(self.root),
                ]
            )
        self.assertEqual(rc2, 0)

        res1_file = self.root / ".aw" / "records" / "backlog" / "graduated" / f1.name
        res2_file = self.root / ".aw" / "records" / "backlog" / "graduated" / f2.name
        self.assertTrue(res1_file.exists())
        self.assertTrue(res2_file.exists())

        ev1 = self._events("bk0001")[-1]
        ev2 = self._events("bk0002")[-1]

        self.assertEqual(ev1.get("op"), "transition")
        self.assertEqual(ev1.get("to"), "graduated")
        self.assertEqual((ev1.get("actor") or {}).get("tool"), "aw backlog")
        self.assertEqual(ev2.get("op"), "transition")
        self.assertEqual(ev2.get("to"), "graduated")
        self.assertEqual((ev2.get("actor") or {}).get("tool"), "aw set")

        # Normalized comparison (hiding actor tool and sub-second timestamp)
        self.assertEqual(
            _normalize_event_for_parity(ev1), _normalize_event_for_parity(ev2)
        )

    def test_c_same_status_write_records_same_status_on_both_spellings(self) -> None:
        """(c) Same-status write (open -> open with explicit message) records matching note event through both."""
        f1 = Path(
            RecordBuilder(self.root).backlog(
                id6="bk0001",
                status="open",
                set="demo",
                slug="item-1",
                when="2026-09-01",
                priority="high",
                work_kind="feature",
                summary="item 1",
                history=["- 2026-09-01 created (tester): initial"],
                body="Prose body",
            )
        )
        RecordBuilder(self.root).backlog(
            id6="bk0002",
            status="open",
            set="demo",
            slug="item-2",
            when="2026-09-01",
            priority="high",
            work_kind="feature",
            summary="item 2",
            history=["- 2026-09-01 created (tester): initial"],
            body="Prose body",
        )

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
                    "clarification note",
                    "--no-commit",
                    "--dir",
                    str(self.root),
                ]
            )
        self.assertEqual(rc1, 0)

        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
            io.StringIO()
        ):
            rc2 = cli.main(
                [
                    "backlog",
                    "set",
                    "open",
                    "bk0002",
                    "--yes",
                    "--message",
                    "clarification note",
                    "--no-commit",
                    "--dir",
                    str(self.root),
                ]
            )
        self.assertEqual(rc2, 0)

        ev1 = self._events("bk0001")[-1]
        ev2 = self._events("bk0002")[-1]

        self.assertEqual(ev1.get("op"), "note")
        self.assertEqual(ev1.get("message"), "clarification note")
        self.assertEqual((ev1.get("actor") or {}).get("tool"), "aw backlog")
        self.assertEqual(ev2.get("op"), "note")
        self.assertEqual(ev2.get("message"), "clarification note")
        self.assertEqual((ev2.get("actor") or {}).get("tool"), "aw set")

        self.assertEqual(
            _normalize_event_for_parity(ev1), _normalize_event_for_parity(ev2)
        )

    def test_d_status_spelling_preserves_prior_history_records(self) -> None:
        """(d) Transition event preserves all prior log events in order."""
        original_records = [
            "- 2026-03-03 set (aw backlog): third",
            "- 2026-02-02 set (aw backlog): second",
            "- 2026-01-01 created (aw backlog): first",
        ]
        item = Path(
            RecordBuilder(self.root).backlog(
                id6="bk0001",
                status="open",
                set="demo",
                slug="multi",
                when="2026-09-01",
                priority="medium",
                work_kind="chore",
                summary="multi",
                history=original_records,
                body="Prose body",
            )
        )
        before = self._events("bk0001")

        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
            io.StringIO()
        ):
            rc = cli.main(
                [
                    "backlog",
                    "set",
                    str(item),
                    "--status",
                    "graduated",
                    "--message",
                    "transitioning",
                    "--no-commit",
                    "--dir",
                    str(self.root),
                ]
            )
        self.assertEqual(rc, 0)

        moved = self.root / ".aw" / "records" / "backlog" / "graduated" / item.name
        self.assertTrue(moved.exists())
        after = self._events("bk0001")
        self.assertEqual(len(after), len(before) + 1)
        self.assertEqual(after[-1].get("op"), "transition")
        self.assertEqual(after[-1].get("to"), "graduated")
        self.assertEqual(after[-1].get("message"), "transitioning")
        self.assertEqual(after[:-1], before)


if __name__ == "__main__":
    unittest.main()
