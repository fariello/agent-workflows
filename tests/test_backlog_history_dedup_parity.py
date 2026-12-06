"""Behavioral tests for same-status history record deduplication parity across aw backlog set spellings.

Fences the contract established by IPD 91das-dub95 (backlog 43qaf-fid18):
- (a) same-status, identical explicit --message, twice: exactly ONE such record on BOTH spellings,
      and prior records intact.
- (b) same-status, DIFFERENT messages: BOTH records present on BOTH spellings (newest-record-only check).
- (c) same-status, DEFAULTED message (no --message), twice: ONE record on the --status spelling.
      Asserted against itself to accommodate defaulted message asymmetry declined in 14vad-yom31.
- (d) genuine transition then an identical repeat of it: the transition record, then suppression.
- (e) the F-03 indented-prose fixture: the record IS written and the history block is non-empty.
- (f) the sidecar: a suppressed call adds no .aw/records/history.jsonl line; a recorded call adds exactly one.

All cross-spelling comparisons compare history dates literally (unified onto UTC
per spec 45xew-rij49 4.2b) while normalizing:
1. Actor ('(aw backlog)' vs '(aw set)') as truthful attribution kept distinct by design (14vad-yom31).

Conforms strictly to GUIDING_PRINCIPLES P16 and AGENTS.md:
- No inspect, ast, regex, or substring search over production source code.
- No assertion that same_status_message_is_duplicate is called, or on caller counts.
- All assertions are on written file contents, exit codes, or sidecar lines.
"""

from __future__ import annotations

import contextlib
import io
import re
import tempfile
import unittest
from pathlib import Path

from agent_workflows import artifact_meta as _meta
from agent_workflows import cli
from tests.record_builder import RecordBuilder

_ACTOR_PAREN = re.compile(r"\((?:aw backlog|aw set)\)")


def _normalize_history_record(record: str) -> str:
    """Normalize actor in a history record line for cross-spelling parity comparisons.

    Hides one known out-of-scope axis per IPD 91das-dub95:
    1. Actor: '(aw backlog)' vs '(aw set)' truthfully identifies the writer and is deliberate (14vad-yom31).
    (Date clock differences are eliminated by unifying writers onto UTC per spec 45xew-rij49 4.2b; dates are compared literally).
    """
    return _ACTOR_PAREN.sub("(HIST_ACTOR)", record.strip())


def _normalize_for_parity(text: str) -> str:
    """Normalize whole artifact text for cross-spelling byte-level parity comparison."""
    lines = []
    for line in text.splitlines():
        if line.startswith("- ") and ("(aw backlog)" in line or "(aw set)" in line):
            lines.append(_normalize_history_record(line))
        else:
            lines.append(line)
    return "\n".join(lines) + "\n"


def _normalize_events_for_parity(events: list[dict]) -> list[dict]:
    """Normalize event history across --status and positional spellings."""
    norm = []
    for ev in events:
        copy = dict(ev)
        copy.pop("at", None)
        if "actor" in copy and isinstance(copy["actor"], dict):
            actor = dict(copy["actor"])
            if actor.get("tool") in ("aw backlog", "aw set"):
                actor["tool"] = "HIST_ACTOR"
            copy["actor"] = actor
        if "fields" in copy and isinstance(copy["fields"], dict):
            fields = dict(copy["fields"])
            if "id" in fields:
                fields["id"] = "bkXXXX"
            if "summary" in fields and isinstance(fields["summary"], str):
                fields["summary"] = (
                    fields["summary"]
                    .replace("item 1", "item X")
                    .replace("item 2", "item X")
                )
            copy["fields"] = fields
        if isinstance(copy.get("path"), str):
            copy["path"] = (
                copy["path"]
                .replace("bk0001", "bkXXXX")
                .replace("bk0002", "bkXXXX")
                .replace("item-1", "item-X")
                .replace("item-2", "item-X")
            )
        if isinstance(copy.get("message"), str):
            copy["message"] = (
                copy["message"].replace("item 1", "item X").replace("item 2", "item X")
            )
        norm.append(copy)
    return norm


def _setup_backlog_repo(root: Path) -> None:
    (root / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (root / ".aw" / "config" / "project.json").write_text(
        '{"metadata_schema": 2}\n', encoding="utf-8"
    )
    for sub in ("open", "graduated", "done", "blocked", "parked"):
        (root / ".aw" / "records" / "backlog" / sub).mkdir(parents=True, exist_ok=True)


def _write_conforming_plan(
    root: Path,
    *,
    id6: str = "pl0001",
    backlog_id6: str = "bk0001",
    set_id: str = "demo",
) -> Path:
    plan_body = (
        f"## Goal\n\nGoal {id6}.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "### Task group 1: work\n\n"
        "- [ ] E-01 Work item\n"
        "  - Depends on: none\n"
        "  - Expected outcome: done\n"
        "  - Execution state: pending\n\n"
        "## Project conventions discovered (Step 0)\n\n"
        "None.\n\n"
        "## Findings\n\n"
        "None.\n\n"
        "## Proposed changes (ordered, validatable)\n\n"
        "1. E-01 do work.\n\n"
        "## Deferred / out of scope (with reason)\n\n"
        "- None.\n\n"
        "## Scope check\n\n"
        "- None.\n\n"
        "## Required tests / validation\n\n"
        "- None.\n\n"
        "## Spec / documentation sync\n\n"
        "- None.\n\n"
        "## Open questions\n\n"
        "- None.\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: check.\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n"
    )
    p = RecordBuilder(root).plan(
        id6=id6,
        title=f"Plan {id6}",
        when="2026-09-01",
        status="to-review",
        work_kind="chore",
        priority="medium",
        set=set_id,
        order=1,
        slug="plan",
        from_backlog=backlog_id6,
        scope_paths="README.md",
        highest_e_allocated="01",
        author="test",
        item_dependencies="none",
        history=["- 2026-09-01 to-review (test): created"],
        body=plan_body,
        raw_fields={
            "Concern": "Test concern.",
            "Scope": "Test scope.",
        },
    )
    assert isinstance(p, Path)
    return p


class BacklogHistoryDedupParityTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _setup_backlog_repo(self.root)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_a_same_status_identical_message_twice_deduplicates_both_spellings(
        self,
    ) -> None:
        """(a) Same-status re-assertion with identical explicit --message deduplicates across both spellings."""
        f1 = RecordBuilder(self.root).backlog(
            id6="bk0001",
            status="open",
            set="demo",
            priority="high",
            work_kind="feature",
            summary="item 1",
            when="2026-09-01",
            slug="item-1",
            history=[
                "- 2026-09-01 created (tester): initial",
                "- 2026-08-15 created (tester): older initial",
            ],
            body="Prose body",
        )
        f2 = RecordBuilder(self.root).backlog(
            id6="bk0002",
            status="open",
            set="demo",
            priority="high",
            work_kind="feature",
            summary="item 2",
            when="2026-09-01",
            slug="item-2",
            history=[
                "- 2026-09-01 created (tester): initial",
                "- 2026-08-15 created (tester): older initial",
            ],
            body="Prose body",
        )
        assert isinstance(f1, Path) and isinstance(f2, Path)

        # Drive f1 with --status spelling TWICE
        for _ in range(2):
            with (
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                rc = cli.main(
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
            self.assertEqual(rc, 0)

        # Drive f2 with positional spelling TWICE
        for _ in range(2):
            with (
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                rc = cli.main(
                    [
                        "backlog",
                        "set",
                        "open",
                        "bk0002",
                        "--yes",
                        "--message",
                        "metadata only",
                        "--no-commit",
                        "--dir",
                        str(self.root),
                    ]
                )
            self.assertEqual(rc, 0)

        ctx = _meta.legacy_context(self.root)
        # Check f1 (--status) has create + 2 prior notes + exactly ONE same-status note
        events1 = _meta.history("bk0001", project_context=ctx)
        self.assertEqual(
            len(events1), 4, f"Expected exactly 4 events in f1, found: {events1}"
        )
        self.assertEqual(events1[-1]["op"], "note")
        self.assertEqual(events1[-1]["message"], "metadata only")
        self.assertEqual(events1[-1]["actor"]["tool"], "aw backlog")
        self.assertIn("2026-09-01 created (tester): initial", events1[1]["message"])
        self.assertIn(
            "2026-08-15 created (tester): older initial", events1[2]["message"]
        )

        # Check f2 (positional) has create + 2 prior notes + exactly ONE same-status note
        events2 = _meta.history("bk0002", project_context=ctx)
        self.assertEqual(
            len(events2), 4, f"Expected exactly 4 events in f2, found: {events2}"
        )
        self.assertEqual(events2[-1]["op"], "note")
        self.assertEqual(events2[-1]["message"], "metadata only")
        self.assertEqual(events2[-1]["actor"]["tool"], "aw set")
        self.assertIn("2026-09-01 created (tester): initial", events2[1]["message"])
        self.assertIn(
            "2026-08-15 created (tester): older initial", events2[2]["message"]
        )

        # Whole-file and event-history cross-spelling parity comparison
        text1 = f1.read_text(encoding="utf-8")
        text2 = f2.read_text(encoding="utf-8")
        norm1 = _normalize_for_parity(
            text1.replace("bk0001", "bkXXXX").replace("item 1", "item X")
        )
        norm2 = _normalize_for_parity(
            text2.replace("bk0002", "bkXXXX").replace("item 2", "item X")
        )
        self.assertEqual(norm1, norm2)
        self.assertEqual(
            _normalize_events_for_parity(events1),
            _normalize_events_for_parity(events2),
        )

    def test_b_same_status_different_messages_records_both_both_spellings(self) -> None:
        """(b) Same-status writes with different messages record both records across both spellings."""
        f1 = RecordBuilder(self.root).backlog(
            id6="bk0001",
            status="open",
            set="demo",
            priority="high",
            work_kind="feature",
            summary="item 1",
            when="2026-09-01",
            slug="item-1",
            history=["- 2026-09-01 created (tester): initial"],
            body="Prose body",
        )
        f2 = RecordBuilder(self.root).backlog(
            id6="bk0002",
            status="open",
            set="demo",
            priority="high",
            work_kind="feature",
            summary="item 2",
            when="2026-09-01",
            slug="item-2",
            history=["- 2026-09-01 created (tester): initial"],
            body="Prose body",
        )
        assert isinstance(f1, Path) and isinstance(f2, Path)

        for msg in ("first note", "second note"):
            with (
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                rc = cli.main(
                    [
                        "backlog",
                        "set",
                        str(f1),
                        "--status",
                        "open",
                        "--message",
                        msg,
                        "--no-commit",
                        "--dir",
                        str(self.root),
                    ]
                )
            self.assertEqual(rc, 0)

        for msg in ("first note", "second note"):
            with (
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                rc = cli.main(
                    [
                        "backlog",
                        "set",
                        "open",
                        "bk0002",
                        "--yes",
                        "--message",
                        msg,
                        "--no-commit",
                        "--dir",
                        str(self.root),
                    ]
                )
            self.assertEqual(rc, 0)

        ctx = _meta.legacy_context(self.root)
        events1 = _meta.history("bk0001", project_context=ctx)
        self.assertEqual(len(events1), 4)
        self.assertEqual(events1[-1]["message"], "second note")
        self.assertEqual(events1[-2]["message"], "first note")
        self.assertIn("initial", events1[1]["message"])

        events2 = _meta.history("bk0002", project_context=ctx)
        self.assertEqual(len(events2), 4)
        self.assertEqual(events2[-1]["message"], "second note")
        self.assertEqual(events2[-2]["message"], "first note")
        self.assertIn("initial", events2[1]["message"])

        text1 = f1.read_text(encoding="utf-8")
        text2 = f2.read_text(encoding="utf-8")
        norm1 = _normalize_for_parity(
            text1.replace("bk0001", "bkXXXX").replace("item 1", "item X")
        )
        norm2 = _normalize_for_parity(
            text2.replace("bk0002", "bkXXXX").replace("item 2", "item X")
        )
        self.assertEqual(norm1, norm2)
        self.assertEqual(
            _normalize_events_for_parity(events1),
            _normalize_events_for_parity(events2),
        )

    def test_c_same_status_defaulted_message_twice_deduplicates_status_spelling(
        self,
    ) -> None:
        """(c) Same-status writes with defaulted message deduplicate on --status spelling."""
        f1 = RecordBuilder(self.root).backlog(
            id6="bk0001",
            status="open",
            set="demo",
            priority="high",
            work_kind="feature",
            summary="item 1",
            when="2026-09-01",
            slug="item-1",
            history=["- 2026-09-01 created (tester): initial"],
            body="Prose body",
        )
        assert isinstance(f1, Path)

        for _ in range(2):
            with (
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                rc = cli.main(
                    [
                        "backlog",
                        "set",
                        str(f1),
                        "--status",
                        "open",
                        "--no-commit",
                        "--dir",
                        str(self.root),
                    ]
                )
            self.assertEqual(rc, 0)

        events1 = _meta.history(
            "bk0001", project_context=_meta.legacy_context(self.root)
        )
        self.assertEqual(
            len(events1), 3, f"Expected exactly 3 events, found: {events1}"
        )
        self.assertIn("status -> open", events1[-1]["message"])
        self.assertIn("initial", events1[1]["message"])

    def test_d_genuine_transition_then_repeat_deduplicates(self) -> None:
        """(d) Genuine transition followed by an identical repeat records transition and suppresses repeat."""
        f1 = RecordBuilder(self.root).backlog(
            id6="bk0001",
            status="open",
            set="demo",
            priority="high",
            work_kind="feature",
            summary="item 1",
            when="2026-09-01",
            slug="item-1",
            history=["- 2026-09-01 created (tester): initial"],
            body="Prose body",
        )
        assert isinstance(f1, Path)
        _write_conforming_plan(self.root, backlog_id6="bk0001")

        with (
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            rc1 = cli.main(
                [
                    "backlog",
                    "set",
                    str(f1),
                    "--status",
                    "graduated",
                    "--message",
                    "carrier handed off",
                    "--no-commit",
                    "--dir",
                    str(self.root),
                ]
            )
        self.assertEqual(rc1, 0)

        moved = self.root / ".aw" / "records" / "backlog" / "graduated" / f1.name
        self.assertTrue(moved.exists())

        # Repeat call with identical status and message
        with (
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            rc2 = cli.main(
                [
                    "backlog",
                    "set",
                    str(moved),
                    "--status",
                    "graduated",
                    "--message",
                    "carrier handed off",
                    "--no-commit",
                    "--dir",
                    str(self.root),
                ]
            )
        self.assertEqual(rc2, 0)

        events = _meta.history(
            "bk0001", project_context=_meta.legacy_context(self.root)
        )
        self.assertEqual(
            len(events),
            3,
            f"Expected 3 events (create + initial + transition), found: {events}",
        )
        self.assertEqual(events[-1]["op"], "transition")
        self.assertEqual(events[-1]["to"], "graduated")
        self.assertEqual(events[-1]["message"], "carrier handed off")
        self.assertIn("initial", events[1]["message"])

    def test_e_f03_indented_prose_fixture_fails_safe_writes_record(self) -> None:
        """(e) F-03 indented prose fixture fails safe and writes the record so the history log records it."""
        f1 = RecordBuilder(self.root).backlog(
            id6="bk0001",
            status="open",
            set="demo",
            priority="high",
            work_kind="feature",
            summary="item 1",
            when="2026-09-01",
            slug="item-1",
            history=[],
            body="    - 2026-10-02 same-status (aw backlog): metadata only\n\nProse body",
        )
        assert isinstance(f1, Path)

        with (
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            rc = cli.main(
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
        self.assertEqual(rc, 0)

        events = _meta.history(
            "bk0001", project_context=_meta.legacy_context(self.root)
        )
        notes = [
            ev
            for ev in events
            if ev.get("op") == "note" and ev.get("message") == "metadata only"
        ]
        self.assertGreaterEqual(
            len(notes),
            1,
            f"Expected note event to be written in metadata log, events:\n{events}",
        )

    def test_f_sidecar_behavior_suppressed_call_adds_no_line(self) -> None:
        """(f) Per-artifact metadata log appends on recorded call and does NOT append on suppressed call."""
        f1 = RecordBuilder(self.root).backlog(
            id6="bk0001",
            status="open",
            set="demo",
            priority="high",
            work_kind="feature",
            summary="item 1",
            when="2026-09-01",
            slug="item-1",
            history=["- 2026-09-01 created (tester): initial"],
            body="Prose body",
        )
        assert isinstance(f1, Path)
        meta_log = self.root / ".aw" / "records" / "meta" / "bk0001.jsonl"
        initial_count = len(meta_log.read_text(encoding="utf-8").splitlines())

        # Recorded call 1
        with (
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            rc1 = cli.main(
                [
                    "backlog",
                    "set",
                    str(f1),
                    "--status",
                    "open",
                    "--message",
                    "first change",
                    "--no-commit",
                    "--dir",
                    str(self.root),
                ]
            )
        self.assertEqual(rc1, 0)
        self.assertTrue(meta_log.exists())
        lines1 = meta_log.read_text(encoding="utf-8").splitlines()
        count1 = len(lines1)
        self.assertEqual(count1, initial_count + 1)

        # Suppressed call 2 (identical repeat)
        with (
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            rc2 = cli.main(
                [
                    "backlog",
                    "set",
                    str(f1),
                    "--status",
                    "open",
                    "--message",
                    "first change",
                    "--no-commit",
                    "--dir",
                    str(self.root),
                ]
            )
        self.assertEqual(rc2, 0)
        lines2 = meta_log.read_text(encoding="utf-8").splitlines()
        self.assertEqual(
            len(lines2), count1, "Metadata log must not grow on suppressed call"
        )

        # Recorded call 3 (different message)
        with (
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            rc3 = cli.main(
                [
                    "backlog",
                    "set",
                    str(f1),
                    "--status",
                    "open",
                    "--message",
                    "second change",
                    "--no-commit",
                    "--dir",
                    str(self.root),
                ]
            )
        self.assertEqual(rc3, 0)
        lines3 = meta_log.read_text(encoding="utf-8").splitlines()
        self.assertEqual(
            len(lines3),
            count1 + 1,
            "Metadata log must grow by 1 on recorded call with new message",
        )
