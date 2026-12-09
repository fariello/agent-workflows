"""Tests for specs.run_set adapter delegating to status_set.run_set_command (IPD 23rag-kut30).

Covers:
1. Hand-built Namespace shapes used by existing tests across direct callers.
2. The --date override pass-through on specs.
3. The validate_spec refusal leaving the file byte-identical on disk.
4. The confirmation gate behavior (rc 2 for agent/JSON caller without --yes).
5. Selector widening (id6 / setid resolution).
"""

from __future__ import annotations

import argparse
import hashlib
import io
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from agent_workflows import artifact_core as core
from agent_workflows import artifact_meta
from agent_workflows import cli
from agent_workflows import specs
from tests.record_builder import RecordBuilder, assert_field


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class SpecsSetAdapterTests(unittest.TestCase):
    """Test suite for specs.run_set adapter delegation."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="aw_test_adapter_"))
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        subprocess.run(["git", "init", "-q"], cwd=self.tmp, check=True)
        subprocess.run(
            ["git", "config", "user.email", "test@example.com"],
            cwd=self.tmp,
            check=True,
        )
        subprocess.run(
            ["git", "config", "user.name", "Test Runner"],
            cwd=self.tmp,
            check=True,
        )

    def _create_spec(
        self,
        *,
        id6: str = "sp0001",
        status: str = "draft",
        slug: str = "fixture",
        raw_fields: dict[str, str] | None = None,
    ) -> Path:
        p = RecordBuilder(self.tmp).spec(
            id6=id6,
            title=f"Fixture Spec {id6}",
            slug=slug,
            when="2026-10-09",
            status=status,
            author="tester",
            priority="low",
            work_kind="chore",
            history=[f"- 2026-10-09 {status} (tester): initial"],
            body="## Scope\n\nFixture scope.",
            raw_fields=raw_fields,
        )
        subprocess.run(["git", "add", "-A"], cwd=self.tmp, check=True)
        subprocess.run(["git", "commit", "-m", f"add {id6}"], cwd=self.tmp, check=True)
        return p

    def test_hand_built_namespace_shape_path_attribute(self) -> None:
        """Callers constructing Namespace(path=...) transition successfully."""
        p = self._create_spec(id6="sh0001", status="draft")
        args = argparse.Namespace(
            path=str(p),
            status="to-review",
            message="ready for review",
            yes=True,
            no_commit=True,
        )
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = specs.run_set(args)

        self.assertEqual(rc, 0, f"Expected rc=0, got {rc}: {err.getvalue()}")
        dest = (
            self.tmp
            / ".aw"
            / "records"
            / "specs"
            / "to-review"
            / "20261009-sh0001-01-sh0001-fixture.spec.md"
        )
        self.assertTrue(dest.exists(), f"Destination spec {dest} does not exist")
        assert_field(dest, "status", "to-review")

    def test_hand_built_namespace_shape_args_list(self) -> None:
        """Callers constructing Namespace(args=[...]) transition successfully."""
        p = self._create_spec(id6="sh0002", status="draft")
        args = argparse.Namespace(
            args=[str(p)],
            status="to-review",
            message="ready for review",
            yes=True,
            no_commit=True,
        )
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = specs.run_set(args)

        self.assertEqual(rc, 0, f"Expected rc=0, got {rc}: {err.getvalue()}")
        dest = (
            self.tmp
            / ".aw"
            / "records"
            / "specs"
            / "to-review"
            / "20261009-sh0002-01-sh0002-fixture.spec.md"
        )
        self.assertTrue(dest.exists())
        assert_field(dest, "status", "to-review")

    def test_date_override_passthrough_on_specs(self) -> None:
        """Post-cutover (spec 45xew-rij49 4.2): --date is refused at schema 2; omitted --date records UTC write time."""
        # 1. With schema 2 stamped, explicit --date override is refused per spec 45xew-rij49 4.2
        cfg = self.tmp / ".aw" / "config"
        cfg.mkdir(parents=True, exist_ok=True)
        (cfg / "project.json").write_text('{"metadata_schema": 2}\n', encoding="utf-8")

        p1 = self._create_spec(id6="dt0001", status="draft")
        args1 = argparse.Namespace(
            path=str(p1),
            status="to-review",
            history_date="2020-01-15",
            message="dated transition",
            yes=True,
            no_commit=True,
        )
        out1, err1 = io.StringIO(), io.StringIO()
        with redirect_stdout(out1), redirect_stderr(err1):
            rc1 = specs.run_set(args1)
        self.assertEqual(rc1, 1)
        self.assertIn(
            "--history-date is refused once metadata_schema is 2",
            out1.getvalue() + err1.getvalue(),
        )
        self.assertTrue(p1.exists())

        # 2. Without --date override: succeeds and records UTC write time in metadata log
        utc_today = core.utc_history_date()
        p2 = self._create_spec(id6="dt0002", status="draft")
        args2 = argparse.Namespace(
            path=str(p2),
            status="to-review",
            message="undated transition",
            yes=True,
            no_commit=True,
        )
        rc2 = specs.run_set(args2)
        self.assertEqual(rc2, 0)
        dest2 = (
            self.tmp
            / ".aw"
            / "records"
            / "specs"
            / "to-review"
            / "20261009-dt0002-01-dt0002-fixture.spec.md"
        )
        self.assertTrue(dest2.exists())
        events2 = artifact_meta.history(
            "dt0002", project_context=artifact_meta.legacy_context(self.tmp)
        )
        self.assertTrue(
            any(
                ev.get("op") == "transition"
                and ev.get("to") == "to-review"
                and ev.get("message") == "undated transition"
                and str(ev.get("at", "")).startswith(utc_today)
                for ev in events2
            ),
            f"Expected UTC-dated transition event in log: {events2}",
        )

    def test_validate_spec_refusal_leaves_file_byte_identical(self) -> None:
        """Refusal from validate_spec backstop rejects non-conforming result byte-identically."""
        # A spec that would not conform if transitioned because of an invalid priority field
        p = self._create_spec(
            id6="cf0001", status="draft", raw_fields={"Priority": "bogus"}
        )
        before_hash = _sha256(p)
        args = argparse.Namespace(
            path=str(p),
            status="to-review",
            yes=True,
            no_commit=True,
        )
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = specs.run_set(args)

        self.assertNotEqual(rc, 0)
        self.assertEqual(_sha256(p), before_hash)
        self.assertTrue(p.exists())
        self.assertIn("conform", err.getvalue().lower() + out.getvalue().lower())

    def test_confirmation_gate_for_agent_and_json_callers(self) -> None:
        """Machine-readable (--agent / --json) callers require --yes or refuse with exit 2."""
        p = self._create_spec(id6="cg0001", status="draft")
        before_hash = _sha256(p)

        # 1. --agent without --yes refuses with exit 2
        args_agent = argparse.Namespace(
            path=str(p),
            status="to-review",
            agent=True,
            yes=False,
            no_commit=True,
        )
        rc_agent = specs.run_set(args_agent)
        self.assertEqual(rc_agent, 2)
        self.assertEqual(_sha256(p), before_hash)
        self.assertTrue(p.exists())

        # 2. --json without --yes refuses with exit 2
        args_json = argparse.Namespace(
            path=str(p),
            status="to-review",
            json=True,
            yes=False,
            no_commit=True,
        )
        rc_json = specs.run_set(args_json)
        self.assertEqual(rc_json, 2)
        self.assertEqual(_sha256(p), before_hash)
        self.assertTrue(p.exists())

        # 3. --agent with --yes succeeds with exit 0
        args_yes = argparse.Namespace(
            path=str(p),
            status="to-review",
            agent=True,
            yes=True,
            no_commit=True,
        )
        rc_yes = specs.run_set(args_yes)
        self.assertEqual(rc_yes, 0)
        dest = (
            self.tmp
            / ".aw"
            / "records"
            / "specs"
            / "to-review"
            / "20261009-cg0001-01-cg0001-fixture.spec.md"
        )
        self.assertTrue(dest.exists())
        assert_field(dest, "status", "to-review")

    def test_selector_widening_resolves_id6(self) -> None:
        """specs.run_set now accepts an id6 selector (widening per 24mob-sas93 Section 4.5)."""
        self._create_spec(id6="wd0001", status="draft")
        args = argparse.Namespace(
            path="wd0001",
            status="to-review",
            message="widened selector",
            dir=str(self.tmp),
            yes=True,
            no_commit=True,
        )
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = specs.run_set(args)

        self.assertEqual(rc, 0, f"Expected rc=0, got {rc}: {err.getvalue()}")
        dest = (
            self.tmp
            / ".aw"
            / "records"
            / "specs"
            / "to-review"
            / "20261009-wd0001-01-wd0001-fixture.spec.md"
        )
        self.assertTrue(dest.exists())
        assert_field(dest, "status", "to-review")

    def test_approved_by_human_actor_parity_both_spellings(self) -> None:
        """Backlog 86hiq-cuj23: positional and --status reviewed -> approved --by-human record 'aw specs'."""
        self._create_spec(id6="ap0001", status="reviewed")
        self._create_spec(id6="ap0002", status="reviewed")

        cases = [
            (
                "ap0001",
                [
                    "specs",
                    "set",
                    "approved",
                    "ap0001",
                    "--by-human",
                    "--message",
                    "m",
                    "--yes",
                    "--no-commit",
                    "--dir",
                    str(self.tmp),
                ],
            ),
            (
                "ap0002",
                [
                    "specs",
                    "set",
                    "ap0002",
                    "--status",
                    "approved",
                    "--by-human",
                    "--message",
                    "m",
                    "--yes",
                    "--no-commit",
                    "--dir",
                    str(self.tmp),
                ],
            ),
        ]
        ctx = artifact_meta.legacy_context(self.tmp)

        for spec_id, argv in cases:
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                rc = cli.main(argv)
            self.assertEqual(
                rc, 0, f"{spec_id} expected rc=0, got {rc}: {err.getvalue()}"
            )

            dest = (
                self.tmp
                / ".aw"
                / "records"
                / "specs"
                / "approved"
                / f"20261009-{spec_id}-01-{spec_id}-fixture.spec.md"
            )
            self.assertTrue(dest.exists(), f"Expected relocated spec at {dest}")
            assert_field(dest, "status", "approved")

            events = artifact_meta.history(spec_id, project_context=ctx)
            transitions = [
                ev
                for ev in events
                if ev.get("op") == "transition" and ev.get("to") == "approved"
            ]
            self.assertEqual(
                len(transitions),
                1,
                f"Expected one approval transition for {spec_id}: {events}",
            )
            ev = transitions[0]
            self.assertEqual(ev.get("actor"), {"tool": "aw specs"})
            self.assertIs(ev.get("by_human"), True)
            self.assertEqual(ev.get("message"), "m")

            show_out, show_err = io.StringIO(), io.StringIO()
            with redirect_stdout(show_out), redirect_stderr(show_err):
                show_rc = cli.main(
                    ["show", spec_id, "--history", "--dir", str(self.tmp)]
                )
            self.assertEqual(
                show_rc,
                0,
                f"show --history failed for {spec_id}: {show_err.getvalue()}",
            )
            approval_lines = [
                line
                for line in show_out.getvalue().splitlines()
                if "reviewed -> approved" in line
            ]
            self.assertEqual(
                len(approval_lines),
                1,
                f"Expected one approval history line for {spec_id}: {show_out.getvalue()}",
            )
            self.assertIn("aw specs", approval_lines[0])
            self.assertIn("by-human", approval_lines[0])
            self.assertNotIn("aw set", approval_lines[0])

    def test_same_status_note_and_spec_alias_actor_parity(self) -> None:
        """Same-status notes (both spellings) and singular 'aw spec set' record 'aw specs'."""
        self._create_spec(id6="nt0001", status="draft")
        self._create_spec(id6="nt0002", status="draft")
        self._create_spec(id6="al0001", status="draft")
        ctx = artifact_meta.legacy_context(self.tmp)

        cases = [
            (
                "nt0001",
                "note msg",
                [
                    "specs",
                    "set",
                    "draft",
                    "nt0001",
                    "--message",
                    "note msg",
                    "--yes",
                    "--no-commit",
                    "--dir",
                    str(self.tmp),
                ],
            ),
            (
                "nt0002",
                "note msg",
                [
                    "specs",
                    "set",
                    "nt0002",
                    "--status",
                    "draft",
                    "--message",
                    "note msg",
                    "--yes",
                    "--no-commit",
                    "--dir",
                    str(self.tmp),
                ],
            ),
            (
                "al0001",
                "alias msg",
                [
                    "spec",
                    "set",
                    "to-review",
                    "al0001",
                    "--message",
                    "alias msg",
                    "--yes",
                    "--no-commit",
                    "--dir",
                    str(self.tmp),
                ],
            ),
        ]

        for spec_id, expected_msg, argv in cases:
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                rc = cli.main(argv)
            self.assertEqual(
                rc, 0, f"{spec_id} expected rc=0, got {rc}: {err.getvalue()}"
            )
            events = artifact_meta.history(spec_id, project_context=ctx)
            matching = [ev for ev in events if ev.get("message") == expected_msg]
            self.assertEqual(
                len(matching),
                1,
                f"Expected one event with message {expected_msg!r} for {spec_id}: {events}",
            )
            self.assertEqual(matching[0].get("actor"), {"tool": "aw specs"})

    def test_untyped_set_and_explicit_caller_actor_non_regression(self) -> None:
        """Top-level 'aw set' keeps 'aw set' and explicit caller args.actor is preserved."""
        self._create_spec(id6="nr0001", status="draft")
        self._create_spec(id6="nr0002", status="draft")
        ctx = artifact_meta.legacy_context(self.tmp)

        out1, err1 = io.StringIO(), io.StringIO()
        with redirect_stdout(out1), redirect_stderr(err1):
            rc1 = cli.main(
                [
                    "set",
                    "to-review",
                    "nr0001",
                    "--message",
                    "untyped",
                    "--yes",
                    "--no-commit",
                    "--dir",
                    str(self.tmp),
                ]
            )
        self.assertEqual(rc1, 0, f"Expected rc=0, got {rc1}: {err1.getvalue()}")
        events1 = artifact_meta.history("nr0001", project_context=ctx)
        matching1 = [
            ev
            for ev in events1
            if ev.get("op") == "transition" and ev.get("message") == "untyped"
        ]
        self.assertEqual(len(matching1), 1, f"Expected transition event: {events1}")
        self.assertEqual(matching1[0].get("actor"), {"tool": "aw set"})

        out2, err2 = io.StringIO(), io.StringIO()
        with redirect_stdout(out2), redirect_stderr(err2):
            rc2 = specs.run_set(
                argparse.Namespace(
                    args=["to-review", "nr0002"],
                    actor="custom-tool",
                    message="override",
                    dir=str(self.tmp),
                    yes=True,
                    no_commit=True,
                )
            )
        self.assertEqual(rc2, 0, f"Expected rc=0, got {rc2}: {err2.getvalue()}")
        events2 = artifact_meta.history("nr0002", project_context=ctx)
        matching2 = [
            ev
            for ev in events2
            if ev.get("op") == "transition" and ev.get("message") == "override"
        ]
        self.assertEqual(len(matching2), 1, f"Expected transition event: {events2}")
        self.assertEqual(matching2[0].get("actor"), {"tool": "custom-tool"})


if __name__ == "__main__":
    unittest.main()
