"""Tests for the `aw specs` owner verbs (Set attnview, Order 02).

Stdlib unittest, zero deps. Verifies validation (`check`), the status/gate/history writer (`set`) incl.
the transition/authority table + the anti-self-approval floor, the history-append verb (`note`), and
that writes never touch git.
"""

from __future__ import annotations

import argparse
import io
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest import mock

from agent_workflows import artifact_meta, specs
from tests.record_builder import RecordBuilder, assert_field, assert_no_field

FIX = Path(__file__).parent / "fixtures" / "attnview"


def _args(**kw):
    ns = argparse.Namespace()
    for k, v in kw.items():
        setattr(ns, k, v)
    return ns


class CheckTests(unittest.TestCase):
    def test_valid_specs_pass(self):
        statuses = (
            "approved",
            "deferred",
            "draft",
            "implemented",
            "implementing",
            "parked",
            "reviewed",
            "superseded",
            "to-review",
        )
        with tempfile.TemporaryDirectory() as tmp:
            builder = RecordBuilder(Path(tmp))
            created = []
            for idx, spec_status in enumerate(statuses, start=1):
                extra: dict[str, str] = (
                    {
                        "gate_kind": "issue",
                        "gate_ref": "https://example.com/issues/1",
                        "gate_summary": "waiting on an upstream decision",
                    }
                    if spec_status == "deferred"
                    else {}
                )
                p = builder.spec(
                    id6=f"sp100{idx}",
                    slug=spec_status,
                    status=spec_status,
                    history=[
                        {
                            "day": "2026-08-08",
                            "tag": "draft",
                            "actor": "fixture",
                            "message": "created.",
                        }
                    ],
                    **extra,
                )
                assert isinstance(p, Path)
                created.append(p)
            for f in created:
                drift = specs.validate_spec(f, f.read_text(encoding="utf-8"))
                self.assertEqual(drift, [], f"{f.name} should be clean, got {drift}")

    def test_each_violation_fixture_flags(self):
        want = {
            "missing-status.md": "attention.missing-status",
            "unknown-status.md": "attention.unknown-status",
            "gate-missing.md": "attention.gate-missing",
            "gate-malformed.md": "attention.gate-malformed",
            "gate-forbidden.md": "attention.gate-forbidden",
            "history-missing.md": "attention.history-missing",
            "unsafe-field.md": "attention.unsafe-field",
        }
        for name, rule in want.items():
            f = FIX / "violations" / name
            rules = {
                d.rule for d in specs.validate_spec(f, f.read_text(encoding="utf-8"))
            }
            self.assertIn(rule, rules, f"{name}: expected {rule}, got {rules}")

    def test_body_gate_example_is_not_a_real_gate(self):
        # A spec that shows `- Gate-*` bullets as an EXAMPLE in its body (after a `## ` heading) must
        # NOT be read as carrying a real gate; only the metadata block (before the first `## `) counts.
        with tempfile.TemporaryDirectory() as d:
            p = RecordBuilder(Path(d)).spec(
                id6="sp1010",
                title="s",
                when="2026-08-08",
                status="implementing",
                author="t",
                history=["- 2026-08-08 draft (t): x."],
                body="## 8.4 gates\n\nExample:\n\n```\n- Status: deferred\n- Gate-Kind: issue\n- Gate-Ref: <ref>\n```",
            )
            assert isinstance(p, Path)
            self.assertEqual(
                specs.validate_spec(p, p.read_text(encoding="utf-8")),
                [],
                "body gate examples must not trip gate-forbidden",
            )

    def test_trailing_prose_status_is_unknown_or_missing(self):
        # bare-enum grammar rejects trailing prose -> parsed as missing status
        f = FIX / "violations" / "status-trailing-prose.md"
        rules = {d.rule for d in specs.validate_spec(f, f.read_text(encoding="utf-8"))}
        self.assertIn("attention.missing-status", rules)

    def test_check_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d)
            RecordBuilder(repo).spec(
                id6="sp1011",
                title="t",
                slug="good",
                when="2026-08-08",
                status="draft",
                body="## Body\n\ntext",
                history=["- 2026-08-08 draft (fixture): created."],
            )
            out = io.StringIO()
            with redirect_stdout(out):
                rc = specs.run_check(_args(dir=str(repo), path=None, agent=False))
            self.assertEqual(rc, 0)
            RecordBuilder(repo).spec(
                id6="sp1012",
                title="t",
                slug="bad",
                when="2026-08-08",
                status="draft",
                raw_fields={"Status": "frobnicated"},
                body="## Body\n\ntext",
                history=["- 2026-08-08 draft (fixture): created."],
            )
            with redirect_stdout(io.StringIO()):
                rc = specs.run_check(_args(dir=str(repo), path=None, agent=False))
            self.assertEqual(rc, 1)


class SetTests(unittest.TestCase):
    def _mk(self, d, status: str, *, id6: str = "sp1001") -> Path:
        p = RecordBuilder(Path(d)).spec(
            id6=id6,
            title="t",
            slug=f"s-{id6}",
            when="2026-08-08",
            status=status,
            body="## Body\n\ntext",
            history=["- 2026-08-08 draft (fixture): created."],
        )
        assert isinstance(p, Path)
        return p

    def _find(self, d, id6: str) -> Path:
        matches = list(
            (Path(d) / ".aw" / "records" / "specs").glob(f"*/*-{id6}-*.spec.md")
        )
        self.assertEqual(len(matches), 1, f"Expected 1 spec for {id6}, got {matches}")
        return matches[0]

    def test_legal_transition_updates_status_and_one_history(self):
        with tempfile.TemporaryDirectory() as d:
            p = self._mk(d, "draft")
            with redirect_stdout(io.StringIO()):
                rc = specs.run_set(
                    _args(
                        path=str(p),
                        status="to-review",
                        message="ready to critique",
                        gate_kind=None,
                        gate_ref=None,
                        gate_summary=None,
                        evidence=None,
                        by_human=False,
                        date=None,
                        no_commit=True,
                    )
                )
            self.assertEqual(rc, 0)
            p_after = self._find(d, "sp1001")
            assert_field(p_after, "status", "to-review")
            events = artifact_meta.history(
                "sp1001", project_context=artifact_meta.legacy_context(Path(d))
            )
            transitions = [
                ev
                for ev in events
                if ev.get("op") == "transition"
                and ev.get("to") == "to-review"
                and ev.get("message") == "ready to critique"
            ]
            self.assertEqual(len(transitions), 1)

    def test_illegal_transition_refused_byte_identical(self):
        with tempfile.TemporaryDirectory() as d:
            p = self._mk(d, "draft")
            before = p.read_text(encoding="utf-8")
            with redirect_stderr(io.StringIO()):
                rc = specs.run_set(
                    _args(
                        path=str(p),
                        status="implemented",
                        message="x",
                        gate_kind=None,
                        gate_ref=None,
                        gate_summary=None,
                        evidence=None,
                        by_human=False,
                        date=None,
                        no_commit=True,
                    )
                )
            self.assertEqual(rc, 1)
            self.assertEqual(p.read_text(encoding="utf-8"), before)

    def test_approved_requires_human_and_is_refused_non_tty(self):
        with tempfile.TemporaryDirectory() as d:
            p = self._mk(d, "reviewed", id6="sp1001")
            before = p.read_text(encoding="utf-8")
            # Without --by-human attestation: refused byte-identical even on non-TTY
            with mock.patch("sys.stdin") as stdin, redirect_stderr(io.StringIO()):
                stdin.isatty.return_value = False
                rc = specs.run_set(
                    _args(
                        path=str(p),
                        status="approved",
                        message="x",
                        gate_kind=None,
                        gate_ref=None,
                        gate_summary=None,
                        evidence=None,
                        by_human=False,
                        date=None,
                        no_commit=True,
                    )
                )
            self.assertEqual(rc, 1, "unattested approval must be refused")
            self.assertEqual(p.read_text(encoding="utf-8"), before)

            # With explicit --by-human attestation: non-TTY agent succeeds and records attributed history
            with mock.patch("sys.stdin") as stdin, redirect_stdout(io.StringIO()):
                stdin.isatty.return_value = False
                rc = specs.run_set(
                    _args(
                        path=str(p),
                        status="approved",
                        message="human maintainer via chat",
                        gate_kind=None,
                        gate_ref=None,
                        gate_summary=None,
                        evidence=None,
                        by_human=True,
                        date=None,
                        no_commit=True,
                    )
                )
            self.assertEqual(rc, 0)
            p1_after = self._find(d, "sp1001")
            assert_field(p1_after, "status", "approved")
            # Interactive TTY approval succeeds directly (no input prompt)
            with (
                mock.patch("sys.stdin") as stdin,
                mock.patch(
                    "agent_workflows.term.stdin_is_interactive", return_value=True
                ),
                redirect_stdout(io.StringIO()),
            ):
                stdin.isatty.return_value = True
                p2 = self._mk(d, "reviewed", id6="sp1002")
                rc = specs.run_set(
                    _args(
                        path=str(p2),
                        status="approved",
                        message="interactive signoff",
                        gate_kind=None,
                        gate_ref=None,
                        gate_summary=None,
                        evidence=None,
                        by_human=False,
                        date=None,
                        no_commit=True,
                    )
                )
            self.assertEqual(rc, 0, "interactive approval succeeds directly")
            p2_after = self._find(d, "sp1002")
            assert_field(p2_after, "status", "approved")
            events2 = artifact_meta.history(
                "sp1002", project_context=artifact_meta.legacy_context(Path(d))
            )
            self.assertTrue(
                any(
                    ev.get("op") == "transition"
                    and ev.get("to") == "approved"
                    and ev.get("message") == "interactive signoff"
                    for ev in events2
                ),
                f"Expected approved transition in log: {events2}",
            )

    def test_implemented_requires_resolvable_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            p = self._mk(d, "implementing")
            before = p.read_text(encoding="utf-8")
            with redirect_stderr(io.StringIO()):
                rc = specs.run_set(
                    _args(
                        path=str(p),
                        status="implemented",
                        message="x",
                        gate_kind=None,
                        gate_ref=None,
                        gate_summary=None,
                        evidence="nope/does-not-exist.md",
                        by_human=False,
                        date=None,
                        no_commit=True,
                    )
                )
            self.assertEqual(rc, 1)
            self.assertEqual(p.read_text(encoding="utf-8"), before)

    def test_deferred_gate_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p = self._mk(d, "draft")
            with redirect_stdout(io.StringIO()):
                rc = specs.run_set(
                    _args(
                        path=str(p),
                        status="deferred",
                        message="blocked",
                        gate_kind="issue",
                        gate_ref="https://example.com/i/1",
                        gate_summary="waiting",
                        evidence=None,
                        by_human=False,
                        date=None,
                        no_commit=True,
                    )
                )
            self.assertEqual(rc, 0)
            p_def = self._find(d, "sp1001")
            assert_field(p_def, "gate_kind", "issue")
            assert_field(p_def, "gate_ref", "https://example.com/i/1")
            # leaving deferred removes the gate fields
            with redirect_stdout(io.StringIO()):
                rc = specs.run_set(
                    _args(
                        path=str(p_def),
                        status="draft",
                        message="unblocked",
                        gate_kind=None,
                        gate_ref=None,
                        gate_summary=None,
                        evidence=None,
                        by_human=False,
                        date=None,
                        no_commit=True,
                    )
                )
            self.assertEqual(rc, 0)
            p_back = self._find(d, "sp1001")
            assert_no_field(p_back, "gate_kind")
            assert_no_field(p_back, "gate_ref")

    def test_deferred_requires_valid_gate(self):
        with tempfile.TemporaryDirectory() as d:
            p = self._mk(d, "draft")
            before = p.read_text(encoding="utf-8")
            with redirect_stderr(io.StringIO()):
                rc = specs.run_set(
                    _args(
                        path=str(p),
                        status="deferred",
                        message="x",
                        gate_kind="issue",
                        gate_ref="javascript:alert(1)",
                        gate_summary=None,
                        evidence=None,
                        by_human=False,
                        date=None,
                        no_commit=True,
                    )
                )
            self.assertEqual(rc, 1)
            self.assertEqual(p.read_text(encoding="utf-8"), before)

    def test_set_same_status_deduplicates_identical_history_record(self):
        """Regression test for 82dif-jos94 / E-04: identical same-status re-assertion appends no duplicate round."""
        with tempfile.TemporaryDirectory() as d:
            p = self._mk(d, "draft")
            args = _args(
                path=str(p),
                status="draft",
                message="re-asserting draft",
                gate_kind=None,
                gate_ref=None,
                gate_summary=None,
                evidence=None,
                by_human=False,
                date=None,
                no_commit=True,
            )
            with redirect_stdout(io.StringIO()):
                rc1 = specs.run_set(args)
            self.assertEqual(rc1, 0)
            events1 = artifact_meta.history(
                "sp1001", project_context=artifact_meta.legacy_context(Path(d))
            )
            self.assertEqual(
                sum(1 for ev in events1 if ev.get("message") == "re-asserting draft"), 1
            )

            # Re-assert identical status + message
            with redirect_stdout(io.StringIO()):
                rc2 = specs.run_set(args)
            self.assertEqual(rc2, 0)
            events2 = artifact_meta.history(
                "sp1001", project_context=artifact_meta.legacy_context(Path(d))
            )
            self.assertEqual(
                sum(1 for ev in events2 if ev.get("message") == "re-asserting draft"),
                1,
                "duplicate same-status record must not be appended",
            )

    def test_set_same_status_records_changed_message(self):
        """A deliberate message change on same status still records."""
        with tempfile.TemporaryDirectory() as d:
            p = self._mk(d, "draft")
            with redirect_stdout(io.StringIO()):
                specs.run_set(
                    _args(
                        path=str(p),
                        status="draft",
                        message="first message",
                        gate_kind=None,
                        gate_ref=None,
                        gate_summary=None,
                        evidence=None,
                        by_human=False,
                        date=None,
                        no_commit=True,
                    )
                )
                specs.run_set(
                    _args(
                        path=str(p),
                        status="draft",
                        message="second message",
                        gate_kind=None,
                        gate_ref=None,
                        gate_summary=None,
                        evidence=None,
                        by_human=False,
                        date=None,
                        no_commit=True,
                    )
                )
            events = artifact_meta.history(
                "sp1001", project_context=artifact_meta.legacy_context(Path(d))
            )
            self.assertEqual(
                sum(1 for ev in events if ev.get("message") == "first message"), 1
            )
            self.assertEqual(
                sum(1 for ev in events if ev.get("message") == "second message"), 1
            )


class MigrateTests(unittest.TestCase):
    def _stamp_schema_2(self, root: Path) -> None:
        cfg = root / ".aw" / "config"
        cfg.mkdir(parents=True, exist_ok=True)
        (cfg / "project.json").write_text('{"metadata_schema": 2}\n', encoding="utf-8")

    def test_migrate_free_form_to_bare_enum(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self._stamp_schema_2(root)
            p = RecordBuilder(root).spec(
                id6="sp2001",
                title="legacy",
                when="2026-08-08",
                author="t",
                body="## Body\n\nx",
                raw_fields={"Status": "canonical reference; produced by IPD X"},
            )
            assert isinstance(p, Path)
            with redirect_stdout(io.StringIO()):
                rc = specs.run_migrate(
                    _args(
                        path=str(p),
                        status="implemented",
                        canonical=True,
                        gate_kind=None,
                        gate_ref=None,
                        gate_summary=None,
                        date="2026-08-09",
                    )
                )
            self.assertEqual(rc, 0)
            t = p.read_text(encoding="utf-8")
            assert_field(p, "status", "implemented")
            assert_field(p, "canonical", "true")
            events = artifact_meta.history(
                "sp2001", project_context=artifact_meta.legacy_context(root)
            )
            self.assertTrue(
                any(
                    "was: canonical reference" in str(ev.get("message", ""))
                    for ev in events
                ),
                f"Expected migration message in log: {events}",
            )
            # result conforms
            self.assertEqual(specs.validate_spec(p, t), [])

    def test_migrate_to_deferred_with_gate(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self._stamp_schema_2(root)
            p = RecordBuilder(root).spec(
                id6="sp2002",
                title="legacy",
                when="2026-08-08",
                author="t",
                body="## Body\n\nx",
                raw_fields={"Status": "draft spec (evidence-gated)"},
            )
            assert isinstance(p, Path)
            with redirect_stdout(io.StringIO()):
                rc = specs.run_migrate(
                    _args(
                        path=str(p),
                        status="deferred",
                        canonical=False,
                        gate_kind="artifact",
                        gate_ref="TODO.md",
                        gate_summary="waiting on the skills re-eval",
                        date="2026-08-09",
                    )
                )
            self.assertEqual(rc, 0)
            t = p.read_text(encoding="utf-8")
            assert_field(p, "status", "deferred")
            assert_field(p, "gate_kind", "artifact")
            assert_field(p, "gate_ref", "TODO.md")
            self.assertEqual(specs.validate_spec(p, t), [])

    def test_migrate_folds_implemented_line(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self._stamp_schema_2(root)
            p = RecordBuilder(root).spec(
                id6="sp2003",
                title="legacy",
                when="2026-08-08",
                author="t",
                body="## Body\n\nx",
                raw_fields={
                    "Status": "approved (2026-07-30, human)",
                    "Implemented": "SHIPPED as D123",
                },
            )
            assert isinstance(p, Path)
            with redirect_stdout(io.StringIO()):
                rc = specs.run_migrate(
                    _args(
                        path=str(p),
                        status="implemented",
                        canonical=False,
                        gate_kind=None,
                        gate_ref=None,
                        gate_summary=None,
                        date="2026-08-09",
                    )
                )
            self.assertEqual(rc, 0)
            t = p.read_text(encoding="utf-8")
            assert_no_field(p, "implemented")
            events = artifact_meta.history(
                "sp2003", project_context=artifact_meta.legacy_context(root)
            )
            self.assertTrue(
                any(
                    "folded Implemented line: SHIPPED as D123"
                    in str(ev.get("message", ""))
                    for ev in events
                ),
                f"Expected folded Implemented message in log: {events}",
            )
            self.assertEqual(specs.validate_spec(p, t), [])


class NoteTests(unittest.TestCase):
    def _mk_note_spec(self, root: Path, id6: str = "sp3001") -> Path:
        p = RecordBuilder(root).spec(
            id6=id6,
            title="t",
            when="2026-08-08",
            status="draft",
            body="## Body\n\ntext",
            history=["- 2026-08-08 draft (fixture): created."],
        )
        assert isinstance(p, Path)
        return p

    def test_note_appends_one_record_only(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            p = self._mk_note_spec(root)
            with redirect_stdout(io.StringIO()):
                rc = specs.run_note(_args(path=str(p), message="a note", date=None))
            self.assertEqual(rc, 0)
            assert_field(p, "status", "draft")  # status unchanged
            events = artifact_meta.history(
                "sp3001", project_context=artifact_meta.legacy_context(root)
            )
            notes = [
                ev
                for ev in events
                if ev.get("op") == "note" and ev.get("message") == "a note"
            ]
            self.assertEqual(len(notes), 1)

    def test_note_deduplicates_identical_call(self):
        """Regression test for 82dif-jos94 / E-04: running identical note twice does not append a duplicate."""
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            p = self._mk_note_spec(root)
            args = _args(path=str(p), message="identical note", date=None)
            with redirect_stdout(io.StringIO()):
                rc1 = specs.run_note(args)
                rc2 = specs.run_note(args)
            self.assertEqual(rc1, 0)
            self.assertEqual(rc2, 0)
            events = artifact_meta.history(
                "sp3001", project_context=artifact_meta.legacy_context(root)
            )
            notes = [
                ev
                for ev in events
                if ev.get("op") == "note" and ev.get("message") == "identical note"
            ]
            self.assertEqual(len(notes), 1)

    def test_note_records_changed_message(self):
        """A deliberate message change records a new note."""
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            p = self._mk_note_spec(root)
            with redirect_stdout(io.StringIO()):
                specs.run_note(_args(path=str(p), message="first note", date=None))
                specs.run_note(_args(path=str(p), message="second note", date=None))
            events = artifact_meta.history(
                "sp3001", project_context=artifact_meta.legacy_context(root)
            )
            self.assertEqual(
                sum(
                    1
                    for ev in events
                    if ev.get("op") == "note" and ev.get("message") == "first note"
                ),
                1,
            )
            self.assertEqual(
                sum(
                    1
                    for ev in events
                    if ev.get("op") == "note" and ev.get("message") == "second note"
                ),
                1,
            )

    def test_note_records_changed_date(self):
        """A note on a different date records a new note even with the same message."""
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            p = self._mk_note_spec(root)
            with redirect_stdout(io.StringIO()):
                specs.run_note(
                    _args(path=str(p), message="daily note", date="2026-08-09")
                )
                specs.run_note(
                    _args(path=str(p), message="daily note", date="2026-08-10")
                )
            events = artifact_meta.history(
                "sp3001", project_context=artifact_meta.legacy_context(root)
            )
            notes = [
                ev
                for ev in events
                if ev.get("op") == "note" and ev.get("message") == "daily note"
            ]
            self.assertEqual(len(notes), 2)


if __name__ == "__main__":
    unittest.main()
