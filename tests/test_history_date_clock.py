"""Tests verifying that every artifact history record is stamped with the UTC clock.

Spec 45xew-rij49 Section 4.2b ("One clock for each stored value") requires:
"Every writer, tool and human-facing helper alike, records UTC; local time is a
RENDER-TIME concern only."

DECISIONS.md D55 ("Human-facing timestamps use LOCAL time, not UTC") requires:
Filename date prefixes (e.g. YYYYMMDD-) remain on the local machine clock.

This suite tests that history records carry the UTC date across writers and CLI spellings
under timezones east (Pacific/Kiritimati, UTC+14) and west (Pacific/Honolulu, UTC-10) of UTC,
while filename prefixes remain local.
"""

from __future__ import annotations

import datetime as dt
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from agent_workflows import artifact_meta as _meta
from tests.record_builder import RecordBuilder

TIMEZONES = ["Pacific/Kiritimati", "Pacific/Honolulu"]


class HistoryDateClockTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self._tmp.name)
        # Create records dirs so aw commands don't fall back to ~/.aw/projects/
        (self.root / ".aw" / "config").mkdir(parents=True, exist_ok=True)
        (self.root / ".aw" / "config" / "project.json").write_text(
            '{"metadata_schema": 2}\n', encoding="utf-8"
        )
        (self.root / ".aw" / "records" / "backlog" / "open").mkdir(parents=True)
        (self.root / ".aw" / "records" / "specs" / "draft").mkdir(parents=True)
        (self.root / ".aw" / "records" / "releases").mkdir(parents=True)
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(
            ["git", "config", "user.email", "test@example.com"],
            cwd=self.root,
            check=True,
        )
        subprocess.run(
            ["git", "config", "user.name", "Tester"], cwd=self.root, check=True
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _events_for(self, id6: str) -> list[dict]:
        return _meta.history(id6, project_context=_meta.legacy_context(self.root))

    def _expected_utc_dates(self) -> set[str]:
        # Tolerate execution crossing midnight UTC
        now_utc = dt.datetime.now(dt.timezone.utc)
        return {
            (now_utc - dt.timedelta(seconds=1)).strftime("%Y-%m-%d"),
            now_utc.strftime("%Y-%m-%d"),
            (now_utc + dt.timedelta(seconds=1)).strftime("%Y-%m-%d"),
        }

    def _expected_local_compact_dates(self, zone: str) -> set[str]:
        # Determine local date in zone (handling midnight crossing)
        env = {**os.environ, "TZ": zone}
        res = subprocess.run(
            [
                sys.executable,
                "-c",
                "import datetime; print(datetime.date.today().strftime('%Y%m%d'))",
            ],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        return {res.stdout.strip()}

    def test_backlog_set_both_spellings_record_utc_date(self) -> None:
        """Both aw backlog set <path> --status and aw backlog set <status> <path> record UTC date."""
        for idx, zone in enumerate(TIMEZONES, start=1):
            with self.subTest(zone=zone):
                env = {**os.environ, "TZ": zone, "AW_NO_REEXEC": "1"}
                utc_dates = self._expected_utc_dates()
                zslug = zone.replace("/", "-").lower()

                # Flag spelling: aw backlog set <path> --status open
                id1 = f"bk{idx}001"
                f1 = pathlib.Path(
                    RecordBuilder(self.root).backlog(
                        id6=id1,
                        status="open",
                        set=f"bk{idx}a",
                        priority="high",
                        work_kind="bug",
                        summary="bug 1",
                        slug=zslug,
                        when="2026-10-01",
                        history=["- 2026-09-01 created (test): init"],
                    )
                )
                res1 = subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "agent_workflows",
                        "backlog",
                        "set",
                        str(f1),
                        "--status",
                        "open",
                        "--message",
                        "via-flag",
                        "--no-commit",
                        "--dir",
                        str(self.root),
                    ],
                    env=env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(res1.returncode, 0, f"res1 stderr: {res1.stderr}")
                ev1 = [
                    ev
                    for ev in self._events_for(id1)
                    if ev.get("message") == "via-flag"
                ]
                self.assertTrue(ev1, f"No via-flag event in {self._events_for(id1)}")
                date_written1 = ev1[-1]["at"][:10]
                self.assertIn(
                    date_written1,
                    utc_dates,
                    f"Under {zone}, aw backlog set --status wrote {date_written1}, expected UTC in {utc_dates}. Event: {ev1[-1]}",
                )

                # Positional spelling: aw backlog set open <path>
                id2 = f"bk{idx}002"
                f2 = pathlib.Path(
                    RecordBuilder(self.root).backlog(
                        id6=id2,
                        status="open",
                        set=f"bk{idx}b",
                        priority="high",
                        work_kind="bug",
                        summary="bug 2",
                        slug=zslug,
                        when="2026-10-01",
                        history=["- 2026-09-01 created (test): init"],
                    )
                )
                res2 = subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "agent_workflows",
                        "backlog",
                        "set",
                        "open",
                        str(f2),
                        "--message",
                        "via-pos",
                        "--no-commit",
                        "--dir",
                        str(self.root),
                    ],
                    env=env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(res2.returncode, 0, f"res2 stderr: {res2.stderr}")
                ev2 = [
                    ev for ev in self._events_for(id2) if ev.get("message") == "via-pos"
                ]
                self.assertTrue(ev2, f"No via-pos event in {self._events_for(id2)}")
                date_written2 = ev2[-1]["at"][:10]
                self.assertIn(
                    date_written2,
                    utc_dates,
                    f"Under {zone}, aw backlog set <pos> wrote {date_written2}, expected UTC in {utc_dates}. Event: {ev2[-1]}",
                )

    def test_backlog_new_records_utc_date_and_local_filename(self) -> None:
        """aw backlog new stamps UTC history date and local filename date prefix."""
        for zone in TIMEZONES:
            with self.subTest(zone=zone):
                env = {**os.environ, "TZ": zone, "AW_NO_REEXEC": "1"}
                utc_dates = self._expected_utc_dates()
                local_compact = self._expected_local_compact_dates(zone)

                slug = f"item-{zone.replace('/', '-').lower()}"
                res = subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "agent_workflows",
                        "backlog",
                        "new",
                        "--summary",
                        f"summary-{zone}",
                        "--slug",
                        slug,
                        "--priority",
                        "medium",
                        "--work-kind",
                        "chore",
                        "--apply",
                        "--dir",
                        str(self.root),
                    ],
                    env=env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(res.returncode, 0, f"stderr: {res.stderr}")
                matches = list(
                    (self.root / ".aw" / "records" / "backlog" / "open").glob(
                        f"*-{slug}.backlog.md"
                    )
                )
                self.assertEqual(len(matches), 1, f"Found matches: {matches}")
                item_file = matches[0]

                # Check filename date prefix is local per D55
                file_prefix = item_file.name.split("-")[0]
                self.assertIn(
                    file_prefix,
                    local_compact,
                    f"Under {zone}, backlog filename prefix {file_prefix} was not local in {local_compact}",
                )

                # Check created history record date is UTC per 45xew-rij49 4.2b
                text = item_file.read_text(encoding="utf-8")
                id6 = _meta.read_mirror_id6(text)
                self.assertIsNotNone(id6, f"Missing mirror id in:\n{text}")
                events = self._events_for(id6)
                created_evs = [ev for ev in events if ev.get("op") == "create"]
                self.assertTrue(created_evs, f"No create event found in:\n{events}")
                hist_date = created_evs[0]["at"][:10]
                self.assertIn(
                    hist_date,
                    utc_dates,
                    f"Under {zone}, backlog created event wrote {hist_date}, expected UTC in {utc_dates}. Event: {created_evs[0]}",
                )

    def test_specs_set_records_utc_date(self) -> None:
        """aw specs set records UTC date in history record."""
        (self.root / ".aw" / "records" / "specs" / "to-review").mkdir(
            parents=True, exist_ok=True
        )
        for idx, zone in enumerate(TIMEZONES, start=1):
            with self.subTest(zone=zone):
                env = {**os.environ, "TZ": zone, "AW_NO_REEXEC": "1"}
                utc_dates = self._expected_utc_dates()
                zslug = zone.replace("/", "-").lower()

                sp_id = f"sp{idx}001"
                spec_path = pathlib.Path(
                    RecordBuilder(self.root).spec(
                        title="Test Spec",
                        when="2026-10-01",
                        status="draft",
                        disposition="draft",
                        id6=sp_id,
                        slug=zslug,
                        author="test",
                        summary="test",
                        history=["- 2026-10-01 created (test): init"],
                    )
                )
                res = subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "agent_workflows",
                        "specs",
                        "set",
                        str(spec_path),
                        "--status",
                        "to-review",
                        "--message",
                        "moving to review",
                        "--no-commit",
                        "--dir",
                        str(self.root),
                    ],
                    env=env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(res.returncode, 0, f"stderr: {res.stderr}")
                dest = (
                    self.root
                    / ".aw"
                    / "records"
                    / "specs"
                    / "to-review"
                    / spec_path.name
                )
                self.assertTrue(dest.is_file(), f"Expected moved spec at {dest}")
                events = self._events_for(sp_id)
                hist_evs = [
                    ev for ev in events if ev.get("message") == "moving to review"
                ]
                self.assertTrue(hist_evs, f"No transition event found in:\n{events}")
                hist_date = hist_evs[-1]["at"][:10]
                self.assertIn(
                    hist_date,
                    utc_dates,
                    f"Under {zone}, specs set wrote {hist_date}, expected UTC in {utc_dates}. Event: {hist_evs[-1]}",
                )

    def test_specs_new_records_utc_date_and_local_filename(self) -> None:
        """aw specs new stamps UTC history date and local filename date prefix."""
        for zone in TIMEZONES:
            with self.subTest(zone=zone):
                env = {**os.environ, "TZ": zone, "AW_NO_REEXEC": "1"}
                utc_dates = self._expected_utc_dates()
                local_compact = self._expected_local_compact_dates(zone)

                slug = f"spec-{zone.replace('/', '-').lower()}"
                res = subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "agent_workflows",
                        "specs",
                        "new",
                        "--title",
                        f"Spec {zone}",
                        "--slug",
                        slug,
                        "--summary",
                        "summary",
                        "--apply",
                        "--dir",
                        str(self.root),
                    ],
                    env=env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(res.returncode, 0, f"stderr: {res.stderr}")
                matches = list(
                    (self.root / ".aw" / "records" / "specs" / "draft").glob(
                        f"*-{slug}.spec.md"
                    )
                )
                self.assertEqual(len(matches), 1, f"Found matches: {matches}")
                spec_file = matches[0]

                # Check filename date prefix is local per D55
                file_prefix = spec_file.name.split("-")[0]
                self.assertIn(
                    file_prefix,
                    local_compact,
                    f"Under {zone}, specs filename prefix {file_prefix} was not local in {local_compact}",
                )

                # Check created history record date is UTC per 45xew-rij49 4.2b
                text = spec_file.read_text(encoding="utf-8")
                id6 = _meta.read_mirror_id6(text)
                self.assertIsNotNone(id6, f"Missing mirror id in:\n{text}")
                events = self._events_for(id6)
                created_evs = [ev for ev in events if ev.get("op") == "create"]
                self.assertTrue(created_evs, f"No create event found in:\n{events}")
                hist_date = created_evs[0]["at"][:10]
                self.assertIn(
                    hist_date,
                    utc_dates,
                    f"Under {zone}, specs created event wrote {hist_date}, expected UTC in {utc_dates}. Event: {created_evs[0]}",
                )

    def test_releases_new_records_utc_date_and_local_filename(self) -> None:
        """aw releases new stamps UTC history date and local filename date prefix."""
        for idx, zone in enumerate(TIMEZONES, start=1):
            with self.subTest(zone=zone):
                env = {**os.environ, "TZ": zone, "AW_NO_REEXEC": "1"}
                utc_dates = self._expected_utc_dates()
                local_compact = self._expected_local_compact_dates(zone)

                version = f"9.9.{idx}"
                res = subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "agent_workflows",
                        "releases",
                        "new",
                        "--version",
                        version,
                        "--summary",
                        f"Release {version}",
                        "--apply",
                        "--dir",
                        str(self.root),
                    ],
                    env=env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(res.returncode, 0, f"stderr: {res.stderr}")
                matches = list(
                    (self.root / ".aw" / "records" / "releases").glob(
                        f"*-{version.replace('.', '-')}.release.md"
                    )
                )
                self.assertEqual(len(matches), 1, f"Found matches: {matches}")
                rel_file = matches[0]

                # Check filename date prefix is local per D55
                file_prefix = rel_file.name.split("-")[0]
                self.assertIn(
                    file_prefix,
                    local_compact,
                    f"Under {zone}, release filename prefix {file_prefix} was not local in {local_compact}",
                )

                # Check created history record date is UTC per 45xew-rij49 4.2b
                text = rel_file.read_text(encoding="utf-8")
                id6 = _meta.read_mirror_id6(text)
                self.assertIsNotNone(id6, f"Missing mirror id in:\n{text}")
                events = self._events_for(id6)
                created_evs = [ev for ev in events if ev.get("op") == "create"]
                self.assertTrue(created_evs, f"No create event found in:\n{events}")
                hist_date = created_evs[0]["at"][:10]
                self.assertIn(
                    hist_date,
                    utc_dates,
                    f"Under {zone}, release created event wrote {hist_date}, expected UTC in {utc_dates}. Event: {created_evs[0]}",
                )


if __name__ == "__main__":
    unittest.main()
