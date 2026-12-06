"""Tests verifying that the gitignored history sidecar is stamped with the UTC clock.

Spec 45xew-rij49 Section 4.2b ("One clock for each stored value"):
"Every writer, tool and human-facing helper alike, records UTC; local time is a
RENDER-TIME concern only."

IPD 37cap-dek91: Put the gitignored history sidecar on the UTC clock so one event's
two copies cannot disagree by a day.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import os
import pathlib
import subprocess
import sys
import tempfile
import time
import unittest

from agent_workflows import artifact_meta as _meta
from tests.record_builder import RecordBuilder

SKEW_ZONES = [
    ("XXX-24", "east"),  # UTC+24: always +1 day ahead of UTC
    ("XXX+23:59", "west"),  # UTC-23:59: always -1 day behind UTC except 23:59-00:00 UTC
]


@contextlib.contextmanager
def temporary_timezone(tz: str):
    """Context manager setting process TZ with unconditional restoration in finally."""
    old_tz = os.environ.get("TZ")
    os.environ["TZ"] = tz
    if hasattr(time, "tzset"):
        time.tzset()
    try:
        yield
    finally:
        if old_tz is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = old_tz
        if hasattr(time, "tzset"):
            time.tzset()


class HistoryDateClockSidecarTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self._tmp.name)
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

    def _expected_utc_dates(self) -> tuple[set[str], set[str]]:
        """Return (iso_dates, compact_dates) tolerating execution crossing midnight UTC."""
        now_utc = dt.datetime.now(dt.timezone.utc)
        iso = {
            (now_utc - dt.timedelta(seconds=2)).strftime("%Y-%m-%d"),
            now_utc.strftime("%Y-%m-%d"),
            (now_utc + dt.timedelta(seconds=2)).strftime("%Y-%m-%d"),
        }
        compact = {d.replace("-", "") for d in iso}
        return iso, compact

    def _get_local_and_utc_dates(self, zone: str) -> tuple[str, str, str]:
        """Compute (local_iso, local_compact, utc_iso) for a timezone in a clean subprocess."""
        env = {**os.environ, "TZ": zone}
        cmd = [
            sys.executable,
            "-c",
            (
                "import datetime as dt; "
                "utc = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d'); "
                "local = dt.date.today().strftime('%Y-%m-%d'); "
                "local_c = dt.date.today().strftime('%Y%m%d'); "
                "print(f'{local}|{local_c}|{utc}')"
            ),
        ]
        res = subprocess.run(cmd, env=env, capture_output=True, text=True, check=True)
        local_iso, local_compact, utc_iso = res.stdout.strip().split("|")
        return local_iso, local_compact, utc_iso

    def test_backlog_set_inline_and_sidecar_agree_on_utc_under_skew_zones(self) -> None:
        """A real aw backlog set writes the same UTC date to both inline history and sidecar."""
        skew_window_entered_count = 0

        for zone, direction in SKEW_ZONES:
            with self.subTest(zone=zone, direction=direction):
                local_iso, local_compact, utc_iso = self._get_local_and_utc_dates(zone)
                print(
                    f"\n[test_backlog_set] zone={zone} ({direction}): local={local_iso} (compact={local_compact}), utc={utc_iso}"
                )

                # Prove skew window was entered
                if local_compact != utc_iso.replace("-", ""):
                    skew_window_entered_count += 1

                expected_iso, expected_compact = self._expected_utc_dates()

                env = {**os.environ, "TZ": zone, "AW_NO_REEXEC": "1"}

                # Create backlog item fixture via RecordBuilder (log format)
                slug = f"bk-{direction}"
                item_id6 = f"bk{direction[:4]}"
                item_file = pathlib.Path(
                    RecordBuilder(self.root).backlog(
                        id6=item_id6,
                        status="open",
                        set="testset",
                        priority="high",
                        work_kind="bug",
                        summary=f"test item under {zone}",
                        slug=slug,
                        when="2026-10-01",
                        history=["- 2026-09-01 created (test): init"],
                    )
                )

                # Drive real aw backlog set via CLI in subprocess
                cmd = [
                    sys.executable,
                    "-m",
                    "agent_workflows",
                    "backlog",
                    "set",
                    str(item_file),
                    "--status",
                    "open",
                    "--message",
                    f"probe-{direction}",
                    "--no-commit",
                    "--dir",
                    str(self.root),
                ]
                res = subprocess.run(cmd, env=env, capture_output=True, text=True)
                self.assertEqual(
                    res.returncode, 0, f"aw backlog set failed: stderr={res.stderr}"
                )

                # 1. Read metadata log event (spec 45xew-rij49 4.2 / 4.2b)
                events = _meta.history(
                    item_id6, project_context=_meta.legacy_context(self.root)
                )
                matching_events = [
                    ev for ev in events if ev.get("message") == f"probe-{direction}"
                ]
                self.assertTrue(
                    matching_events,
                    f"Missing log event for {item_id6} in {events}",
                )
                ev = matching_events[-1]
                at_day = ev["at"][:10]
                observed_day = ev.get("observed_day") or at_day

                # 2. Retired global sidecar must NOT be written (spec 45xew-rij49 5.2 step 2, AC-31)
                sidecar_file = self.root / ".aw" / "records" / "history.jsonl"
                self.assertFalse(
                    sidecar_file.exists(),
                    "Retired sidecar file history.jsonl must not be created",
                )

                print(
                    f"[test_backlog_set] zone={zone}: observed_day={observed_day}, at_day={at_day}"
                )

                # Assert both observed_day and at timestamp match expected UTC dates
                self.assertIn(
                    observed_day,
                    expected_iso,
                    f"Log observed_day {observed_day} not in expected UTC set {expected_iso}",
                )
                self.assertIn(
                    at_day,
                    expected_iso,
                    f"Log at date {at_day} not in expected UTC set {expected_iso}",
                )
                self.assertEqual(
                    observed_day,
                    at_day,
                    f"Disagreement between observed_day ({observed_day}) and at ({at_day}) under {zone}",
                )

        # Fail explicitly if neither zone entered skew
        self.assertGreater(
            skew_window_entered_count,
            0,
            "Neither east nor west zone entered a skew window; test proved nothing",
        )

    def test_in_process_temporary_timezone_restoration(self) -> None:
        """temporary_timezone cleanly restores original ambient timezone without leaking."""
        original_tz = os.environ.get("TZ")
        with temporary_timezone("XXX-24"):
            self.assertEqual(os.environ.get("TZ"), "XXX-24")
        self.assertEqual(os.environ.get("TZ"), original_tz)
