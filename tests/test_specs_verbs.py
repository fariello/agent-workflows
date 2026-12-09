"""Tests for the `aw specs` owner verbs (Set attnview, Order 02).

Stdlib unittest, zero deps. Verifies validation (`check`), the status/gate/history writer (`set`) incl.
the transition/authority table + the anti-self-approval floor, the history-append verb (`note`), and
that writes never touch git.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest import mock

from agent_workflows import artifact_meta, cli, selectors, specs
from agent_workflows.agent_schema import validate_agent_record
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


@contextlib.contextmanager
def _chdir(target: Path):
    prev = Path.cwd()
    os.chdir(target)
    try:
        yield
    finally:
        os.chdir(prev)


class CheckSelectorResolutionTests(unittest.TestCase):
    """Behavioral tests for `aw specs check` / `aw spec check` id6 selector resolution."""

    def _run_cli(self, argv: list[str]) -> tuple[int, str, str]:
        out = io.StringIO()
        err = io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = cli.main(argv)
        return rc, out.getvalue(), err.getvalue()

    def _run_check(self, **kw) -> tuple[int, str, str]:
        defaults = {
            "dir": None,
            "path": None,
            "agent": False,
            "json": False,
            "no_color": True,
        }
        defaults.update(kw)
        out = io.StringIO()
        err = io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = specs.run_check(_args(**defaults))
        return rc, out.getvalue(), err.getvalue()

    def _seed_spec(
        self,
        repo: Path,
        *,
        id6: str,
        slug: str,
        status: str = "draft",
        raw_fields: dict[str, str] | None = None,
    ) -> Path:
        p = RecordBuilder(repo).spec(
            id6=id6,
            title=f"Spec {slug}",
            slug=slug,
            when="2026-08-08",
            status=status,
            raw_fields=raw_fields,
            body="## Body\n\ntext",
            history=["- 2026-08-08 draft (fixture): created."],
        )
        assert isinstance(p, Path)
        return p

    def test_valid_spec_resolved_by_id10_compact_and_legacy_id6(self):
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d)
            self._seed_spec(
                repo, id6="62zek-fof27", slug="canonical", status="approved"
            )
            self._seed_spec(repo, id6="sp1020", slug="legacy-id", status="draft")
            subdir = repo / "src" / "nested"
            subdir.mkdir(parents=True)

            for selector in ("62zek-fof27", "62ZEKFOF27", "sp1020"):
                rc, out, err = self._run_check(dir=str(repo), path=selector)
                self.assertEqual(rc, 0, f"{selector} human failed: {out!r} {err!r}")
                self.assertIn("all specs conform. 1 specs checked.", out)
                self.assertEqual(err, "")

                rc_a, out_a, err_a = self._run_check(
                    dir=str(repo), path=selector, agent=True
                )
                self.assertEqual(rc_a, 0, f"{selector} --agent failed: {out_a!r}")
                rec = json.loads(out_a.strip())
                self.assertEqual(validate_agent_record(rec), [])
                self.assertEqual(rec["outcome"], "clean")
                self.assertEqual(rec["checked"], 1)
                self.assertEqual(rec["findings"], 0)
                self.assertEqual(err_a, "")

                rc_j, out_j, err_j = self._run_check(
                    dir=str(repo), path=selector, json=True
                )
                self.assertEqual(rc_j, 0, f"{selector} --json failed: {out_j!r}")
                payload = json.loads(out_j)
                self.assertEqual(payload["status"], "clean")
                self.assertEqual(payload["data"]["checked"], 1)
                self.assertEqual(payload["data"]["violations"], 0)
                self.assertEqual(err_j, "")

            # Alias `aw spec check <id6>` and invocation from a nested subdirectory
            with _chdir(subdir):
                rc_alias, out_alias, err_alias = self._run_cli(
                    ["spec", "check", "62zek-fof27", "--no-color"]
                )
                self.assertEqual(
                    rc_alias, 0, f"alias failed: {out_alias!r} {err_alias!r}"
                )
                self.assertIn("all specs conform. 1 specs checked.", out_alias)

                rc_sub, out_sub, err_sub = self._run_cli(
                    ["specs", "check", "62ZEKFOF27", "--agent"]
                )
                self.assertEqual(rc_sub, 0, f"subdir failed: {out_sub!r} {err_sub!r}")
                sub_rec = json.loads(out_sub.strip())
                self.assertEqual(validate_agent_record(sub_rec), [])
                self.assertEqual(sub_rec["outcome"], "clean")
                self.assertEqual(sub_rec["checked"], 1)
                self.assertEqual(sub_rec["findings"], 0)

    def test_nonconforming_spec_resolved_by_id6_reports_contract_finding(self):
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d)
            self._seed_spec(
                repo,
                id6="50wuq-buw14",
                slug="broken-status",
                status="draft",
                raw_fields={"Status": "frobnicated"},
            )
            rc, out, err = self._run_check(dir=str(repo), path="50wuq-buw14")
            self.assertEqual(rc, 1)
            self.assertIn("attention.unknown-status", out)
            self.assertIn(".aw/records/specs/", out)
            self.assertNotIn("attention.unreadable", out)
            self.assertNotIn(str(repo), out)
            self.assertEqual(err, "")

            rc_a, out_a, _ = self._run_check(
                dir=str(repo), path="50wuq-buw14", agent=True
            )
            self.assertEqual(rc_a, 1)
            rec = json.loads(out_a.strip())
            self.assertEqual(validate_agent_record(rec), [])
            self.assertEqual(rec["outcome"], "findings")
            self.assertEqual(rec["checked"], 1)
            rules = [diag["rule"] for diag in rec["diagnostics"]]
            self.assertIn("attention.unknown-status", rules)
            self.assertNotIn("attention.unreadable", rules)
            for diag in rec["diagnostics"]:
                self.assertTrue(diag["location"].startswith(".aw/records/specs/"))
                self.assertNotIn(str(repo), diag["location"])

    def test_unmatched_and_foreign_type_ids_refuse_at_exit_2(self):
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d)
            self._seed_spec(repo, id6="62zek-fof27", slug="present", status="draft")
            RecordBuilder(repo).backlog(
                id6="46jag-zon90",
                slug="foreign-backlog",
                status="open",
                set="specaudit",
                priority="low",
                work_kind="bug",
                summary="backlog item is not a spec",
                when="2026-10-25",
                history=["- 2026-10-25 created (fixture): seeded."],
            )

            for raw_id, norm_id in (
                ("99baz-qix99", "99baz-qix99"),
                ("46jag-zon90", "46jag-zon90"),
                ("46JAGZON90", "46jag-zon90"),
            ):
                rc, out, err = self._run_check(dir=str(repo), path=raw_id)
                self.assertEqual(rc, 2, f"{raw_id} expected exit 2, got {rc}")
                self.assertEqual(out, "")
                self.assertIn(f"no spec matched id6 '{norm_id}'", err)
                self.assertNotIn("attention.unreadable", err)

                rc_a, out_a, err_a = self._run_check(
                    dir=str(repo), path=raw_id, agent=True
                )
                self.assertEqual(rc_a, 2)
                self.assertEqual(err_a, "")
                rec = json.loads(out_a.strip())
                self.assertEqual(validate_agent_record(rec), [])
                self.assertEqual(rec["kind"], "error")
                self.assertEqual(rec["outcome"], "cannot-run")
                self.assertIs(rec["verified"], False)
                self.assertIs(rec["complete"], False)
                self.assertEqual(
                    rec["diagnostics"],
                    [{"location": norm_id, "rule": "specs.id-not-found"}],
                )
                self.assertNotIn("attention.unreadable", out_a)

                rc_j, out_j, err_j = self._run_check(
                    dir=str(repo), path=raw_id, json=True
                )
                self.assertEqual(rc_j, 2)
                self.assertEqual(err_j, "")
                payload = json.loads(out_j)
                self.assertEqual(payload["status"], "cannot-run")
                self.assertIs(payload["verified"], False)
                self.assertIs(payload["complete"], False)
                self.assertIn(f"no spec matched id6 '{norm_id}'", payload["summary"])
                self.assertNotIn("attention.unreadable", out_j)

    def test_colliding_spec_id_refuses_at_exit_2_without_leaking_root(self):
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d).resolve()
            self._seed_spec(repo, id6="52zoy-zeg35", slug="first", status="draft")
            dup = (
                repo
                / ".aw"
                / "records"
                / "specs"
                / "approved"
                / "20260808-dup-01-52zoy-zeg35-second.spec.md"
            )
            dup.parent.mkdir(parents=True, exist_ok=True)
            dup.write_text(
                "---\nid: 52zoy-zeg35\nstatus: approved\n---\n# Spec: Duplicate\n",
                encoding="utf-8",
            )
            root_str = str(repo)

            rc, out, err = self._run_check(dir=str(repo), path="52zoy-zeg35")
            self.assertEqual(rc, 2)
            self.assertEqual(out, "")
            self.assertIn("collision", err)
            self.assertIn(".aw/records/specs/", err)
            self.assertNotIn(root_str, err)

            rc_a, out_a, err_a = self._run_check(
                dir=str(repo), path="52zoy-zeg35", agent=True
            )
            self.assertEqual(rc_a, 2)
            self.assertEqual(err_a, "")
            rec = json.loads(out_a.strip())
            self.assertEqual(validate_agent_record(rec), [])
            self.assertEqual(rec["kind"], "error")
            self.assertEqual(rec["outcome"], "cannot-run")
            self.assertIs(rec["verified"], False)
            self.assertIs(rec["complete"], False)
            self.assertEqual(len(rec["diagnostics"]), 2)
            for diag in rec["diagnostics"]:
                self.assertEqual(diag["rule"], "specs.id-collision")
                self.assertTrue(diag["location"].startswith(".aw/records/specs/"))
                self.assertNotIn(root_str, diag["location"])
            self.assertNotIn(root_str, out_a)

            rc_j, out_j, err_j = self._run_check(
                dir=str(repo), path="52zoy-zeg35", json=True
            )
            self.assertEqual(rc_j, 2)
            self.assertEqual(err_j, "")
            payload = json.loads(out_j)
            self.assertEqual(payload["status"], "cannot-run")
            self.assertIs(payload["verified"], False)
            self.assertIs(payload["complete"], False)
            self.assertIn("collision", payload["summary"])
            self.assertIn(".aw/records/specs/", payload["summary"])
            self.assertNotIn(root_str, payload["summary"])
            self.assertNotIn(root_str, out_j)

    def test_nonsurveyable_root_refuses_id_lookup_but_keeps_single_file_carve_out(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d).resolve()
            repo = base / "proj"
            repo.mkdir()
            spec_path = self._seed_spec(
                repo, id6="76hik-sih74", slug="carveout", status="approved"
            )
            subdir = repo / "sub"
            subdir.mkdir()
            no_proj = base / "outside"
            no_proj.mkdir()

            # Explicit --dir <subdir> on an ID refuses at exit 2 across human, --agent, --json
            for mode_kw in ({}, {"agent": True}, {"json": True}):
                rc, out, err = self._run_check(
                    dir=str(subdir), path="76hik-sih74", **mode_kw
                )
                self.assertEqual(rc, 2, f"subdir {mode_kw}: {out!r} {err!r}")
                if mode_kw.get("agent"):
                    rec = json.loads(out.strip())
                    self.assertEqual(validate_agent_record(rec), [])
                    self.assertEqual(rec["outcome"], "cannot-run")
                    self.assertIs(rec["verified"], False)
                    self.assertIs(rec["complete"], False)
                elif mode_kw.get("json"):
                    payload = json.loads(out)
                    self.assertEqual(payload["status"], "cannot-run")
                    self.assertIs(payload["verified"], False)
                    self.assertIs(payload["complete"], False)

            # Directory with no project markers refuses ID lookup at exit 2
            with _chdir(no_proj):
                rc_np, out_np, _ = self._run_check(path="76hik-sih74", json=True)
                self.assertEqual(rc_np, 2)
                payload_np = json.loads(out_np)
                self.assertEqual(payload_np["status"], "cannot-run")
                self.assertIs(payload_np["verified"], False)
                self.assertIs(payload_np["complete"], False)

            # Single-file carve-out: explicit existing spec path with --dir <subdir> still exits 0
            rc_file, out_file, err_file = self._run_check(
                dir=str(subdir), path=str(spec_path)
            )
            self.assertEqual(rc_file, 0, f"carve-out failed: {out_file!r} {err_file!r}")
            self.assertIn("all specs conform. 1 specs checked.", out_file)

    def test_legacy_agents_docs_specs_parity_and_empty_repo_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            legacy_repo = base / "legacy_repo"
            spec_dir = legacy_repo / ".agents" / "docs" / "specs"
            spec_dir.mkdir(parents=True)
            (spec_dir / "20260808-legacy-01-ab12cd-sample.spec.md").write_text(
                "# Spec: Legacy\n\n"
                "- Id: ab12cd\n"
                "- Status: draft\n\n"
                "## Workflow history\n\n"
                "- 2026-08-08 draft (tester): created.\n",
                encoding="utf-8",
            )
            empty_repo = base / "empty_repo"
            empty_repo.mkdir()

            self.assertEqual(selectors.record_dirs(empty_repo, "specs"), [])
            self.assertEqual(
                [
                    p.relative_to(legacy_repo).as_posix()
                    for p in selectors.record_dirs(legacy_repo, "specs")
                ],
                [".agents/docs/specs"],
            )

            rc, out, err = self._run_check(dir=str(legacy_repo), path="ab12cd")
            self.assertEqual(rc, 0, f"legacy check failed: {out!r} {err!r}")
            self.assertIn("all specs conform. 1 specs checked.", out)
            self.assertEqual(err, "")

    def test_direct_path_precedence_and_unreadable_or_missing_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            repo = base / "repo"
            repo.mkdir()
            self._seed_spec(repo, id6="sp1020", slug="valid", status="approved")

            # Existing file with invalid UTF-8 bytes -> exit 1 attention.unreadable
            bad_utf8 = base / "bad-utf8.spec.md"
            bad_utf8.write_bytes(b"\xff\xfe\xfd")
            rc_u, out_u, _ = self._run_check(dir=str(repo), path=str(bad_utf8))
            self.assertEqual(rc_u, 1)
            self.assertIn("attention.unreadable", out_u)

            # Non-existent non-ID explicit path -> exit 1 attention.unreadable
            rc_m, out_m, _ = self._run_check(dir=str(repo), path="missing.spec.md")
            self.assertEqual(rc_m, 1)
            self.assertIn("attention.unreadable", out_m)

            # Existing CWD file whose name matches a 6-character ID takes precedence over id6 lookup
            cwd_dir = base / "cwd_shadow"
            cwd_dir.mkdir()
            shadow = cwd_dir / "sp1020"
            shadow.write_text(
                "# Not a valid spec\n\n- Status: frobnicated\n", encoding="utf-8"
            )
            with _chdir(cwd_dir):
                rc_s, out_s, err_s = self._run_check(dir=str(repo), path="sp1020")
                self.assertEqual(
                    rc_s, 1, f"expected shadow file check, got {out_s!r} {err_s!r}"
                )
                self.assertIn("attention.unknown-status", out_s)


class NoteSelectorTests(unittest.TestCase):
    """Behavioral tests for `aw specs note` and `aw spec note` selector resolution."""

    def _run_cli(self, argv: list[str]) -> tuple[int, str, str]:
        out = io.StringIO()
        err = io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = cli.main(argv)
        return rc, out.getvalue(), err.getvalue()

    def _run_note(self, **kw) -> tuple[int, str, str]:
        defaults = {
            "path": None,
            "selector": None,
            "message": None,
            "dir": None,
            "date": None,
        }
        defaults.update(kw)
        out = io.StringIO()
        err = io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = specs.run_note(_args(**defaults))
        return rc, out.getvalue(), err.getvalue()

    def _seed_spec(
        self,
        repo: Path,
        *,
        id6: str,
        slug: str,
        set_name: str | None = None,
        status: str = "draft",
        order: int = 1,
    ) -> Path:
        p = RecordBuilder(repo).spec(
            id6=id6,
            title=f"Spec {slug}",
            slug=slug,
            set=set_name,
            order=order,
            when="2026-08-08",
            status=status,
            body="## Body\n\ntext",
        )
        assert isinstance(p, Path)
        return p

    def _note_messages(self, repo: Path, id6: str) -> list[str]:
        events = artifact_meta.history(
            id6, project_context=artifact_meta.legacy_context(repo)
        )
        return [str(ev.get("message")) for ev in events if ev.get("op") == "note"]

    def test_note_resolves_id10_variants_and_legacy_id6_with_dir_and_cwd(self):
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d)
            spec_id10 = self._seed_spec(
                repo, id6="12com-duv52", slug="canonical-id10", status="draft"
            )
            spec_id6 = self._seed_spec(
                repo, id6="sp3001", slug="legacy-id6", status="approved"
            )
            nested = repo / "nested" / "sub"
            nested.mkdir(parents=True)

            # Canonical, uppercase, and compact hyphen-less id10 via --dir
            for verb, token, msg in (
                ("specs", "12com-duv52", "by id10"),
                ("specs", "12COM-DUV52", "by uppercase id10"),
                ("spec", "12COMDUV52", "by compact id10"),
            ):
                rc, out, err = self._run_cli(
                    [verb, "note", token, "--message", msg, "--dir", str(repo)]
                )
                self.assertEqual(rc, 0, f"{verb} {token}: out={out!r} err={err!r}")
                self.assertIn("appended a note event", out)
                self.assertEqual(err, "")

            # Legacy 6-char id6 via singular alias with --dir
            rc, out, err = self._run_cli(
                [
                    "spec",
                    "note",
                    "sp3001",
                    "--message",
                    "via singular alias",
                    "--dir",
                    str(repo),
                ]
            )
            self.assertEqual(rc, 0, f"sp3001: out={out!r} err={err!r}")
            self.assertEqual(err, "")

            # Working directory resolution without --dir from repo root and a subdirectory
            with _chdir(repo):
                rc_root, out_root, err_root = self._run_cli(
                    ["specs", "note", "12com-duv52", "--message", "from repo root"]
                )
                self.assertEqual(rc_root, 0, f"root: out={out_root!r} err={err_root!r}")
                self.assertEqual(err_root, "")

            with _chdir(nested):
                rc_sub, out_sub, err_sub = self._run_cli(
                    ["spec", "note", "sp3001", "--message", "from nested subdir"]
                )
                self.assertEqual(rc_sub, 0, f"nested: out={out_sub!r} err={err_sub!r}")
                self.assertEqual(err_sub, "")

            assert_field(spec_id10, "status", "draft")
            assert_field(spec_id6, "status", "approved")
            self.assertEqual(
                self._note_messages(repo, "12com-duv52"),
                [
                    "by id10",
                    "by uppercase id10",
                    "by compact id10",
                    "from repo root",
                ],
            )
            self.assertEqual(
                self._note_messages(repo, "sp3001"),
                ["via singular alias", "from nested subdir"],
            )

    def test_note_resolves_non_id_selectors_and_direct_path_forms(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            repo = base / "repo"
            repo.mkdir()
            outside = base / "outside"
            outside.mkdir()
            spec_path = self._seed_spec(
                repo,
                id6="34fep-gux88",
                slug="unique-marker-slug",
                set_name="uniqueset",
                status="draft",
            )
            rel_from_repo = spec_path.relative_to(repo).as_posix()
            rel_from_records = spec_path.relative_to(
                repo / ".aw" / "records"
            ).as_posix()

            cases = (
                ("uniqueset", "by setid"),
                (spec_path.name, "by filename"),
                (spec_path.stem, "by bare stem"),
                ("unique-marker", "by unique substring"),
                (rel_from_repo, "by repo-relative path"),
                (rel_from_records, "by records-relative path"),
            )
            for selector, msg in cases:
                rc, out, err = self._run_cli(
                    ["specs", "note", selector, "--message", msg, "--dir", str(repo)]
                )
                self.assertEqual(rc, 0, f"{selector}: out={out!r} err={err!r}")
                self.assertIn("appended a note event", out)
                self.assertEqual(err, "")

            # Direct absolute path without --dir from an unrelated working directory
            with _chdir(outside):
                rc_abs, out_abs, err_abs = self._run_cli(
                    [
                        "specs",
                        "note",
                        str(spec_path),
                        "--message",
                        "by absolute path",
                    ]
                )
                self.assertEqual(
                    rc_abs, 0, f"abs path: out={out_abs!r} err={err_abs!r}"
                )
                self.assertEqual(err_abs, "")

            assert_field(spec_path, "status", "draft")
            self.assertEqual(
                self._note_messages(repo, "34fep-gux88"),
                [msg for _, msg in cases] + ["by absolute path"],
            )

    def test_note_resolves_legacy_agents_docs_spec_by_id6(self):
        with tempfile.TemporaryDirectory() as d:
            legacy_repo = Path(d)
            cfg = legacy_repo / ".aw" / "config"
            cfg.mkdir(parents=True, exist_ok=True)
            (cfg / "project.json").write_text(
                '{"metadata_schema": 2}\n', encoding="utf-8"
            )
            seeded = self._seed_spec(
                legacy_repo,
                id6="ab12cd",
                slug="legacy-sample",
                set_name="legacy",
                status="draft",
            )
            legacy_dir = legacy_repo / ".agents" / "docs" / "specs"
            legacy_dir.mkdir(parents=True, exist_ok=True)
            legacy_path = legacy_dir / seeded.name
            legacy_path.write_text(
                "# Spec: Legacy\n\n"
                "- Id: ab12cd\n"
                "- Status: draft\n\n"
                "## Workflow history\n\n"
                "- 2026-08-08 draft (tester): created.\n",
                encoding="utf-8",
            )
            seeded.unlink()

            rc, out, err = self._run_cli(
                [
                    "specs",
                    "note",
                    "ab12cd",
                    "--message",
                    "legacy note",
                    "--dir",
                    str(legacy_repo),
                ]
            )
            self.assertEqual(rc, 0, f"legacy note failed: out={out!r} err={err!r}")
            self.assertIn("appended a note event", out)
            self.assertEqual(err, "")
            self.assertEqual(
                self._note_messages(legacy_repo, "ab12cd"), ["legacy note"]
            )

    def test_note_refuses_unmatched_selector_at_exit_2(self):
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d)
            self._seed_spec(repo, id6="12com-duv52", slug="existing", status="draft")
            before_count = len(
                artifact_meta.history(
                    "12com-duv52", project_context=artifact_meta.legacy_context(repo)
                )
            )

            for selector in ("99zzz-zzz99", "missing.spec.md"):
                rc, out, err = self._run_cli(
                    [
                        "specs",
                        "note",
                        selector,
                        "--message",
                        "should not write",
                        "--dir",
                        str(repo),
                    ]
                )
                self.assertEqual(rc, 2, f"{selector}: expected exit 2, got {rc}")
                self.assertEqual(out, "")
                self.assertIn("no such spec", err)

            after_count = len(
                artifact_meta.history(
                    "12com-duv52", project_context=artifact_meta.legacy_context(repo)
                )
            )
            self.assertEqual(after_count, before_count)

    def test_note_refuses_ambiguous_selector_at_exit_2(self):
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d)
            spec_a = self._seed_spec(
                repo,
                id6="41bab-coc11",
                slug="shared-slug-alpha",
                set_name="sharedset",
                status="draft",
                order=1,
            )
            spec_b = self._seed_spec(
                repo,
                id6="42bab-coc22",
                slug="shared-slug-beta",
                set_name="sharedset",
                status="draft",
                order=2,
            )
            ctx = artifact_meta.legacy_context(repo)
            before_a = len(artifact_meta.history("41bab-coc11", project_context=ctx))
            before_b = len(artifact_meta.history("42bab-coc22", project_context=ctx))

            for selector in ("sharedset", "draft", "shared-slug"):
                rc, out, err = self._run_cli(
                    [
                        "specs",
                        "note",
                        selector,
                        "--message",
                        "ambiguous note",
                        "--dir",
                        str(repo),
                    ]
                )
                self.assertEqual(rc, 2, f"{selector}: expected exit 2, got {rc}")
                self.assertEqual(out, "")
                self.assertIn("is ambiguous", err)
                self.assertIn(spec_a.name, err)
                self.assertIn(spec_b.name, err)

            self.assertEqual(
                len(artifact_meta.history("41bab-coc11", project_context=ctx)),
                before_a,
            )
            self.assertEqual(
                len(artifact_meta.history("42bab-coc22", project_context=ctx)),
                before_b,
            )

    def test_note_refuses_empty_newline_selector_idless_path_and_invalid_message(self):
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d)
            spec_path = self._seed_spec(
                repo, id6="12com-duv52", slug="guarded", status="draft"
            )
            spec_before = spec_path.read_bytes()
            ctx = artifact_meta.legacy_context(repo)
            events_before = len(
                artifact_meta.history("12com-duv52", project_context=ctx)
            )

            # Empty and whitespace-only selectors
            for bad_sel in ("", "   ", "\t"):
                rc, out, err = self._run_note(
                    path=bad_sel, message="valid note", dir=str(repo)
                )
                self.assertEqual(rc, 2)
                self.assertEqual(out, "")
                self.assertIn("a selector", err)

            # Newline-bearing selector fails closed rather than being stripped
            rc_nl, out_nl, err_nl = self._run_note(
                path="12com-duv52\n", message="valid note", dir=str(repo)
            )
            self.assertEqual(rc_nl, 2)
            self.assertEqual(out_nl, "")
            self.assertIn("no such spec", err_nl)

            # ID-less direct path exits 2 cleanly without mutating files or meta logs
            idless = repo / "no-artifact-id.spec.md"
            idless.write_text("# Spec: No ID\n\n## Scope\n\nText.\n", encoding="utf-8")
            idless_before = idless.read_bytes()
            meta_files_before = sorted((repo / ".aw" / "records" / "meta").iterdir())
            rc_idless, out_idless, err_idless = self._run_note(
                path=str(idless), message="valid note", dir=str(repo)
            )
            self.assertEqual(rc_idless, 2)
            self.assertEqual(out_idless, "")
            self.assertIn("aw specs note:", err_idless)
            self.assertEqual(idless.read_bytes(), idless_before)
            self.assertEqual(
                sorted((repo / ".aw" / "records" / "meta").iterdir()),
                meta_files_before,
            )

            # Empty and whitespace-only --message
            for bad_msg in ("", "   "):
                rc_m, out_m, err_m = self._run_note(
                    path="12com-duv52", message=bad_msg, dir=str(repo)
                )
                self.assertEqual(rc_m, 2)
                self.assertEqual(out_m, "")
                self.assertIn("--message is required", err_m)

            # Unsafe --message (newline and control character) refused with descriptive-safety message
            rc_unl, out_unl, err_unl = self._run_note(
                path="12com-duv52",
                message="ok\n- Status: approved",
                dir=str(repo),
            )
            self.assertEqual(rc_unl, 2)
            self.assertEqual(out_unl, "")
            self.assertIn("newline", err_unl.lower())

            rc_uctrl, out_uctrl, err_uctrl = self._run_note(
                path="12com-duv52",
                message="ok\x07bad",
                dir=str(repo),
            )
            self.assertEqual(rc_uctrl, 2)
            self.assertEqual(out_uctrl, "")
            self.assertIn("control", err_uctrl.lower())

            self.assertEqual(spec_path.read_bytes(), spec_before)
            self.assertEqual(
                len(artifact_meta.history("12com-duv52", project_context=ctx)),
                events_before,
            )

    def test_cli_help_documents_dir_selector_and_message_flag(self):
        for argv in (["specs", "note", "--help"], ["spec", "note", "--help"]):
            out = io.StringIO()
            err = io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                with self.assertRaises(SystemExit) as cm:
                    cli.main(argv)
            self.assertEqual(cm.exception.code, 0)
            help_text = out.getvalue()
            self.assertIn("--dir", help_text)
            self.assertIn("Spec selector:", help_text)

        out_specs = io.StringIO()
        err_specs = io.StringIO()
        with redirect_stdout(out_specs), redirect_stderr(err_specs):
            with self.assertRaises(SystemExit) as cm:
                cli.main(["specs", "--help"])
        self.assertEqual(cm.exception.code, 0)
        self.assertIn("aw specs note <id6> --message", out_specs.getvalue())


if __name__ == "__main__":
    unittest.main()
