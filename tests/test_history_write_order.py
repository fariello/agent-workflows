"""Outcome tests for history sidecar write ordering (IPD 27hun-kez24 E-06).

Ensures that the advisory history sidecar event is recorded only AFTER the durable
write succeeds, so a failed durable write leaves no phantom event in the sidecar log.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import pytest

from agent_workflows import artifact_meta as _meta
from agent_workflows import cli
from tests.record_builder import RecordBuilder


def _skip_if_root() -> None:
    if os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0):
        pytest.skip(
            "Running as root or on Windows; directory chmod does not deny write"
        )


class HistoryWriteOrderTests(unittest.TestCase):
    """Verify write ordering across backlog set, backlog note, specs set, specs note."""

    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp()
        self.repo = Path(self.tmp)
        subprocess.run(
            ["git", "init", "-b", "main"],
            cwd=self.repo,
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["git", "config", "user.name", "Tester"],
            cwd=self.repo,
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["git", "config", "user.email", "tester@example.com"],
            cwd=self.repo,
            check=True,
            capture_output=True,
        )
        self.sidecar = self.repo / ".aw" / "records" / "history.jsonl"
        self._restorations: list[tuple[Path, int]] = []

    def tearDown(self) -> None:
        for path, mode in reversed(self._restorations):
            try:
                if path.exists():
                    path.chmod(mode)
            except OSError:
                pass
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _set_mode_with_cleanup(self, path: Path, mode: int) -> None:
        old_mode = path.stat().st_mode & 0o777
        self._restorations.append((path, old_mode))
        path.chmod(mode)

    def _events_for(self, id6: str) -> list[dict]:
        return _meta.history(id6, project_context=_meta.legacy_context(self.repo))

    def _meta_dir(self) -> Path:
        return self.repo / ".aw" / "records" / "meta"

    # ----------------------------------------------------------------------------------
    # backlog set
    # ----------------------------------------------------------------------------------

    def test_backlog_set_failed_write_leaves_no_sidecar_and_artifact_unchanged(
        self,
    ) -> None:
        _skip_if_root()
        parked_dir = self.repo / ".aw" / "records" / "backlog" / "parked"
        parked_dir.mkdir(parents=True)

        item = Path(
            RecordBuilder(self.repo).backlog(
                id6="bk0001",
                status="open",
                priority="medium",
                work_kind="feature",
                set="demo01",
                slug="open-item",
                when="2026-10-01",
                summary="test open item",
                history=["- 2026-10-01 created (tester): initial"],
            )
        )
        subprocess.run(
            ["git", "add", "-A"], cwd=self.repo, check=True, capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "init", "--no-verify"],
            cwd=self.repo,
            check=True,
            capture_output=True,
        )

        before_bytes = item.read_bytes()
        before_events = self._events_for("bk0001")
        self._set_mode_with_cleanup(self._meta_dir(), 0o500)

        with pytest.raises((OSError, ValueError)):
            cli.main(
                [
                    "backlog",
                    "set",
                    str(item),
                    "--status",
                    "parked",
                    "--dir",
                    str(self.repo),
                    "--no-commit",
                ]
            )
        self.assertFalse(self.sidecar.exists())
        self.assertTrue(item.exists())
        self.assertEqual(item.read_bytes(), before_bytes)
        self.assertEqual(list(parked_dir.iterdir()), [])
        self.assertEqual(self._events_for("bk0001"), before_events)

    def test_backlog_set_successful_write_records_sidecar_event(self) -> None:
        parked_dir = self.repo / ".aw" / "records" / "backlog" / "parked"
        parked_dir.mkdir(parents=True)

        item = Path(
            RecordBuilder(self.repo).backlog(
                id6="bk0001",
                status="open",
                priority="medium",
                work_kind="feature",
                set="demo01",
                slug="open-item",
                when="2026-10-01",
                summary="test open item",
                history=["- 2026-10-01 created (tester): initial"],
            )
        )
        subprocess.run(
            ["git", "add", "-A"], cwd=self.repo, check=True, capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "init", "--no-verify"],
            cwd=self.repo,
            check=True,
            capture_output=True,
        )
        before_count = len(self._events_for("bk0001"))

        rc = cli.main(
            [
                "backlog",
                "set",
                str(item),
                "--status",
                "parked",
                "--dir",
                str(self.repo),
                "--no-commit",
            ]
        )
        self.assertEqual(rc, 0)
        dest_item = parked_dir / item.name
        self.assertTrue(dest_item.exists())
        self.assertFalse(item.exists())

        # Retired global sidecar is not created (spec 45xew-rij49 5.2 step 2, AC-31);
        # the durable event is appended to meta/bk0001.jsonl.
        self.assertFalse(self.sidecar.exists())
        events = self._events_for("bk0001")
        self.assertEqual(len(events), before_count + 1)
        self.assertEqual(events[-1].get("op"), "transition")
        self.assertEqual(events[-1].get("to"), "parked")

    # ----------------------------------------------------------------------------------
    # backlog note
    # ----------------------------------------------------------------------------------

    def test_backlog_note_failed_write_leaves_no_sidecar_and_artifact_unchanged(
        self,
    ) -> None:
        _skip_if_root()
        item = Path(
            RecordBuilder(self.repo).backlog(
                id6="bk0002",
                status="open",
                priority="medium",
                work_kind="feature",
                set="demo01",
                slug="open-item",
                when="2026-10-01",
                summary="test note item",
                history=["- 2026-10-01 created (tester): initial"],
            )
        )
        subprocess.run(
            ["git", "add", "-A"], cwd=self.repo, check=True, capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "init", "--no-verify"],
            cwd=self.repo,
            check=True,
            capture_output=True,
        )

        before_bytes = item.read_bytes()
        before_events = self._events_for("bk0002")
        self._set_mode_with_cleanup(self._meta_dir(), 0o500)

        rc = cli.main(
            [
                "backlog",
                "note",
                str(item),
                "--message",
                "first note",
                "--dir",
                str(self.repo),
            ]
        )
        self.assertNotEqual(rc, 0)
        self.assertFalse(self.sidecar.exists())
        self.assertTrue(item.exists())
        self.assertEqual(item.read_bytes(), before_bytes)
        self.assertEqual(self._events_for("bk0002"), before_events)

    def test_backlog_note_successful_write_records_sidecar_event(self) -> None:
        item = Path(
            RecordBuilder(self.repo).backlog(
                id6="bk0002",
                status="open",
                priority="medium",
                work_kind="feature",
                set="demo01",
                slug="open-item",
                when="2026-10-01",
                summary="test note item",
                history=["- 2026-10-01 created (tester): initial"],
            )
        )
        subprocess.run(
            ["git", "add", "-A"], cwd=self.repo, check=True, capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "init", "--no-verify"],
            cwd=self.repo,
            check=True,
            capture_output=True,
        )
        before_count = len(self._events_for("bk0002"))

        rc = cli.main(
            [
                "backlog",
                "note",
                str(item),
                "--message",
                "first note",
                "--dir",
                str(self.repo),
            ]
        )
        self.assertEqual(rc, 0)

        self.assertFalse(self.sidecar.exists())
        events = self._events_for("bk0002")
        self.assertEqual(len(events), before_count + 1)
        self.assertEqual(events[-1].get("op"), "note")
        self.assertEqual(events[-1].get("message"), "first note")

    # ----------------------------------------------------------------------------------
    # specs set (directory-crossing)
    # ----------------------------------------------------------------------------------

    def test_specs_set_failed_write_leaves_no_sidecar_and_artifact_unchanged(
        self,
    ) -> None:
        _skip_if_root()
        to_review_dir = self.repo / ".aw" / "records" / "specs" / "to-review"
        to_review_dir.mkdir(parents=True)

        spec = Path(
            RecordBuilder(self.repo).spec(
                title="Spec One",
                slug="spec",
                when="2026-10-01",
                status="draft",
                disposition="draft",
                id6="sp0001",
                author="tester",
                history=["- 2026-10-01 draft (tester): initial"],
            )
        )
        subprocess.run(
            ["git", "add", "-A"], cwd=self.repo, check=True, capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "init", "--no-verify"],
            cwd=self.repo,
            check=True,
            capture_output=True,
        )

        before_bytes = spec.read_bytes()
        before_events = self._events_for("sp0001")
        self._set_mode_with_cleanup(self._meta_dir(), 0o500)

        with pytest.raises((OSError, ValueError)):
            cli.main(
                [
                    "specs",
                    "set",
                    str(spec),
                    "--status",
                    "to-review",
                    "--dir",
                    str(self.repo),
                    "--no-commit",
                ]
            )
        self.assertFalse(self.sidecar.exists())
        self.assertTrue(spec.exists())
        self.assertEqual(spec.read_bytes(), before_bytes)
        self.assertEqual(list(to_review_dir.iterdir()), [])
        self.assertEqual(self._events_for("sp0001"), before_events)

    def test_specs_set_successful_write_records_sidecar_event(self) -> None:
        to_review_dir = self.repo / ".aw" / "records" / "specs" / "to-review"
        to_review_dir.mkdir(parents=True)

        spec = Path(
            RecordBuilder(self.repo).spec(
                title="Spec One",
                slug="spec",
                when="2026-10-01",
                status="draft",
                disposition="draft",
                id6="sp0001",
                author="tester",
                history=["- 2026-10-01 draft (tester): initial"],
            )
        )
        subprocess.run(
            ["git", "add", "-A"], cwd=self.repo, check=True, capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "init", "--no-verify"],
            cwd=self.repo,
            check=True,
            capture_output=True,
        )
        before_count = len(self._events_for("sp0001"))

        rc = cli.main(
            [
                "specs",
                "set",
                str(spec),
                "--status",
                "to-review",
                "--message",
                "ready for review",
                "--dir",
                str(self.repo),
                "--no-commit",
            ]
        )
        self.assertEqual(rc, 0)
        dest_spec = to_review_dir / spec.name
        self.assertTrue(dest_spec.exists())
        self.assertFalse(spec.exists())

        self.assertFalse(self.sidecar.exists())
        events = self._events_for("sp0001")
        self.assertEqual(len(events), before_count + 1)
        self.assertEqual(events[-1].get("op"), "transition")
        self.assertEqual(events[-1].get("to"), "to-review")
        self.assertEqual(events[-1].get("message"), "ready for review")

    # ----------------------------------------------------------------------------------
    # specs note (no --dir passed)
    # ----------------------------------------------------------------------------------

    def test_specs_note_failed_write_leaves_no_sidecar_and_artifact_unchanged(
        self,
    ) -> None:
        _skip_if_root()
        spec = Path(
            RecordBuilder(self.repo).spec(
                title="Spec Two",
                slug="spec",
                when="2026-10-01",
                status="draft",
                disposition="draft",
                id6="sp0002",
                author="tester",
                history=["- 2026-10-01 draft (tester): initial"],
            )
        )
        subprocess.run(
            ["git", "add", "-A"], cwd=self.repo, check=True, capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "init", "--no-verify"],
            cwd=self.repo,
            check=True,
            capture_output=True,
        )

        before_bytes = spec.read_bytes()
        before_events = self._events_for("sp0002")
        self._set_mode_with_cleanup(self._meta_dir(), 0o500)

        rc = cli.main(
            [
                "specs",
                "note",
                str(spec),
                "--message",
                "a test spec note",
            ]
        )
        self.assertNotEqual(rc, 0)
        self.assertFalse(self.sidecar.exists())
        self.assertTrue(spec.exists())
        self.assertEqual(spec.read_bytes(), before_bytes)
        self.assertEqual(self._events_for("sp0002"), before_events)

    def test_specs_note_successful_write_records_sidecar_event(self) -> None:
        spec = Path(
            RecordBuilder(self.repo).spec(
                title="Spec Two",
                slug="spec",
                when="2026-10-01",
                status="draft",
                disposition="draft",
                id6="sp0002",
                author="tester",
                history=["- 2026-10-01 draft (tester): initial"],
            )
        )
        subprocess.run(
            ["git", "add", "-A"], cwd=self.repo, check=True, capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "init", "--no-verify"],
            cwd=self.repo,
            check=True,
            capture_output=True,
        )
        before_count = len(self._events_for("sp0002"))

        rc = cli.main(
            [
                "specs",
                "note",
                str(spec),
                "--message",
                "a test spec note",
            ]
        )
        self.assertEqual(rc, 0)

        self.assertFalse(self.sidecar.exists())
        events = self._events_for("sp0002")
        self.assertEqual(len(events), before_count + 1)
        self.assertEqual(events[-1].get("op"), "note")
        self.assertEqual(events[-1].get("message"), "a test spec note")
