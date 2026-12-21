"""Behavioral tests for ``aw agy clean-sessions``."""

from __future__ import annotations

import datetime
import json
import os
import tempfile
import unittest
from pathlib import Path

import pytest

from agent_workflows import agy_clean_sessions, cli, platform_lock
from tests.support import make_fake_executable

pytestmark = pytest.mark.core


def _write_fake_agy(bin_dir: Path, list_stdout: str, log_file: Path) -> Path:
    """Create a cross-platform fake ``agy`` executable that prints list_stdout and logs clean calls."""
    list_file = bin_dir / "list_stdout.txt"
    list_file.write_text(list_stdout, encoding="utf-8")
    source = f"""import json, sys
from pathlib import Path

argv = sys.argv[1:]
if argv[:2] == ["conversations", "list"]:
    sys.stdout.write(Path({str(list_file)!r}).read_text(encoding="utf-8"))
    raise SystemExit(0)
if argv[:2] == ["conversations", "clean"]:
    log_path = Path({str(log_file)!r})
    existing = json.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else []
    existing.append(argv)
    log_path.write_text(json.dumps(existing), encoding="utf-8")
    raise SystemExit(0)
sys.stderr.write(f"unexpected argv: {{argv!r}}\\n")
raise SystemExit(2)
"""
    return make_fake_executable(bin_dir / "fake-agy", source)


def _fmt_ts(dt: datetime.datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M")


def _set_mtime(path: Path, dt: datetime.datetime) -> None:
    ts = dt.timestamp()
    os.utime(path, (ts, ts))


class TestAgyCleanSessions(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.app_data = self.root / "agy-data"
        (self.app_data / "conversations").mkdir(parents=True)
        (self.app_data / "brain").mkdir(parents=True)
        (self.app_data / "presence").mkdir(parents=True)
        (self.app_data / "annotations").mkdir(parents=True)
        self.repo = self.root / "repo"
        (self.repo / ".aw" / "records" / "runs").mkdir(parents=True)
        self.bin_dir = self.root / "bin"
        self.bin_dir.mkdir(parents=True)
        self.clean_log = self.bin_dir / "clean_log.json"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _run_json(
        self,
        argv: list[str],
        fake_agy: Path,
        env_extra: dict[str, str] | None = None,
    ) -> tuple[int, dict]:
        import io
        from contextlib import redirect_stdout

        buf = io.StringIO()
        saved_env = os.environ.copy()
        try:
            os.environ.pop("ANTIGRAVITY_CONVERSATION_ID", None)
            if env_extra:
                os.environ.update(env_extra)
            full_argv = [
                "--app-data-dir",
                str(self.app_data),
                "--agy-bin",
                str(fake_agy),
                "--repo",
                str(self.repo),
                "--json",
                *argv,
            ]
            with redirect_stdout(buf):
                rc = agy_clean_sessions.main(full_argv)
        finally:
            os.environ.clear()
            os.environ.update(saved_env)
        return rc, json.loads(buf.getvalue())

    def test_dry_run_default_age_cutoff_and_pattern_matching(self) -> None:
        now = datetime.datetime.now().astimezone()
        old_dt = now - datetime.timedelta(hours=8)
        recent_dt = now - datetime.timedelta(hours=1)

        cid_old_aw = "11111111-1111-1111-1111-111111111111"
        cid_old_untitled = "22222222-2222-2222-2222-222222222222"
        cid_recent_aw = "33333333-3333-3333-3333-333333333333"
        cid_human = "44444444-4444-4444-4444-444444444444"
        cid_probe = "55555555-5555-5555-5555-555555555555"

        list_out = "\n".join(
            [
                "Saved conversations: 5 (total 10.0 MB)",
                "",
                "ID                                    SIZE     MODIFIED          STATUS  TITLE",
                f"{cid_old_aw}  2.5 MB   {_fmt_ts(old_dt)}  idle    /aw-plan-review .aw/records/plans/pending/foo.ipd.md",
                f"{cid_old_untitled}  1.0 MB   {_fmt_ts(old_dt)}  idle    (untitled)",
                f"{cid_recent_aw}  3.0 MB   {_fmt_ts(recent_dt)}  idle    Execute Plan 83xaf-kiw37",
                f"{cid_human}  2.0 MB   {_fmt_ts(old_dt)}  idle    Optimize Git Push And CI",
                f"{cid_probe}  512 KB   {_fmt_ts(old_dt)}  idle    Authorized sandbox probe (Vector 1)",
            ]
        )
        fake_agy = _write_fake_agy(self.bin_dir, list_out, self.clean_log)

        # Default invocation previews without deleting.
        rc, data = self._run_json(["--older-than", "4h"], fake_agy)
        self.assertEqual(rc, 0)
        self.assertTrue(data["dry_run"])
        self.assertEqual(data["deleted_conversations"], 0)
        self.assertFalse(self.clean_log.exists())
        matched_ids = {c["conversation_id"] for c in data["matched_conversations"]}
        self.assertEqual(matched_ids, {cid_old_aw, cid_old_untitled})
        self.assertEqual(data["skipped_by_reason"].get("too-recent"), 1)
        self.assertEqual(data["skipped_by_reason"].get("unmatched"), 2)

        # --dry-run overrides --apply safely.
        rc, data = self._run_json(
            ["--older-than", "4h", "--apply", "--dry-run"], fake_agy
        )
        self.assertEqual(rc, 0)
        self.assertTrue(data["dry_run"])
        self.assertFalse(self.clean_log.exists())

        # --include-probes + --apply deletes all three old matches, leaving recent and human alone.
        rc, data = self._run_json(
            ["--older-than", "4h", "--include-probes", "--apply"], fake_agy
        )
        self.assertEqual(rc, 0)
        self.assertFalse(data["dry_run"])
        self.assertEqual(data["deleted_conversations"], 3)
        calls = json.loads(self.clean_log.read_text(encoding="utf-8"))
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][:3], ["conversations", "clean", "--yes"])
        self.assertEqual(set(calls[0][3:]), {cid_old_aw, cid_old_untitled, cid_probe})

    def test_protects_current_active_locked_and_live_run_sessions(self) -> None:
        now = datetime.datetime.now().astimezone()
        old_dt = now - datetime.timedelta(hours=12)

        cid_current = "aaaaaaaa-1111-1111-1111-111111111111"
        cid_active_status = "bbbbbbbb-1111-1111-1111-111111111111"
        cid_locked = "cccccccc-1111-1111-1111-111111111111"
        cid_live_run = "dddddddd-1111-1111-1111-111111111111"
        cid_recent_fs = "eeeeeeee-1111-1111-1111-111111111111"
        cid_safe = "ffffffff-1111-1111-1111-111111111111"

        # Recent conversation DB mtime on disk protects cid_recent_fs even if list timestamp looks old.
        recent_db = self.app_data / "conversations" / f"{cid_recent_fs}.db"
        recent_db.write_bytes(b"db")
        _set_mtime(recent_db, now - datetime.timedelta(minutes=5))

        # Active aw run protects cid_live_run.
        live_run_dir = self.repo / ".aw" / "records" / "runs" / "run-live"
        live_run_dir.mkdir(parents=True)
        (live_run_dir / "state.json").write_text(
            json.dumps({"status": "running", "session_id": cid_live_run}),
            encoding="utf-8",
        )

        list_out = "\n".join(
            [
                f"{cid_current}  1.0 MB  {_fmt_ts(old_dt)}  idle    Execute Plan current",
                f"{cid_active_status}  1.0 MB  {_fmt_ts(old_dt)}  active  Execute Plan active",
                f"{cid_locked}  1.0 MB  {_fmt_ts(old_dt)}  idle    Execute Plan locked",
                f"{cid_live_run}  1.0 MB  {_fmt_ts(old_dt)}  idle    Execute Plan live-run",
                f"{cid_recent_fs}  1.0 MB  {_fmt_ts(old_dt)}  idle    Execute Plan recent-db",
                f"{cid_safe}  1.0 MB  {_fmt_ts(old_dt)}  idle    Execute Plan safe-to-clean",
            ]
        )
        fake_agy = _write_fake_agy(self.bin_dir, list_out, self.clean_log)

        lock_path = self.app_data / "presence" / f"{cid_locked}.lock"
        with platform_lock.acquire(lock_path, blocking=False):
            rc, data = self._run_json(
                ["--older-than", "4h", "--apply"],
                fake_agy,
                env_extra={"ANTIGRAVITY_CONVERSATION_ID": cid_current},
            )

        self.assertEqual(rc, 0)
        self.assertEqual(data["deleted_conversations"], 1)
        self.assertEqual(
            [c["conversation_id"] for c in data["matched_conversations"]],
            [cid_safe],
        )
        self.assertEqual(data["skipped_by_reason"].get("current-session"), 1)
        self.assertEqual(data["skipped_by_reason"].get("active-status"), 1)
        self.assertEqual(data["skipped_by_reason"].get("presence-locked"), 1)
        self.assertEqual(data["skipped_by_reason"].get("active-aw-run"), 1)
        self.assertEqual(data["skipped_by_reason"].get("too-recent"), 1)

    def test_matches_run_record_worktree_provenance_and_chunks_calls(self) -> None:
        now = datetime.datetime.now().astimezone()
        old_dt = now - datetime.timedelta(hours=10)

        cid_run = "10000000-0000-0000-0000-000000000001"
        cid_wt = "10000000-0000-0000-0000-000000000002"
        cid_custom = "10000000-0000-0000-0000-000000000003"

        done_run_dir = self.repo / ".aw" / "records" / "runs" / "run-done"
        done_run_dir.mkdir(parents=True)
        (done_run_dir / "state.json").write_text(
            json.dumps(
                {
                    "status": "completed",
                    "set_sessions": {"demo": cid_run},
                }
            ),
            encoding="utf-8",
        )
        (self.app_data / "history.jsonl").write_text(
            json.dumps(
                {
                    "conversationId": cid_wt,
                    "workspace": str(self.repo / ".aw" / "worktrees" / "lane-1"),
                    "timestamp": int(old_dt.timestamp() * 1000),
                    "display": "worktree turn",
                }
            )
            + "\n",
            encoding="utf-8",
        )

        list_out = "\n".join(
            [
                f"{cid_run}  1.0 MB  {_fmt_ts(old_dt)}  idle    Normal Looking Title A",
                f"{cid_wt}  1.0 MB  {_fmt_ts(old_dt)}  idle    Normal Looking Title B",
                f"{cid_custom}  1.0 MB  {_fmt_ts(old_dt)}  idle    Custom Batch Marker",
            ]
        )
        fake_agy = _write_fake_agy(self.bin_dir, list_out, self.clean_log)

        rc, data = self._run_json(
            [
                "--older-than",
                "4h",
                "--no-default-patterns",
                "--pattern",
                "Custom Batch",
                "--chunk-size",
                "2",
                "--apply",
            ],
            fake_agy,
        )
        self.assertEqual(rc, 0)
        self.assertEqual(data["deleted_conversations"], 3)
        by_id = {
            c["conversation_id"]: c["reasons"] for c in data["matched_conversations"]
        }
        self.assertIn("aw-run-record", by_id[cid_run])
        self.assertIn("aw-worktree", by_id[cid_wt])
        self.assertIn("custom-pattern", by_id[cid_custom])

        calls = json.loads(self.clean_log.read_text(encoding="utf-8"))
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(calls[0]) - 3, 2)
        self.assertEqual(len(calls[1]) - 3, 1)

    def test_prune_orphaned_brain_respects_age_db_and_locks(self) -> None:
        now = datetime.datetime.now().astimezone()
        old_dt = now - datetime.timedelta(hours=10)
        recent_dt = now - datetime.timedelta(minutes=30)

        cid_old_orphan = "20000000-0000-0000-0000-000000000001"
        cid_recent_orphan = "20000000-0000-0000-0000-000000000002"
        cid_locked_orphan = "20000000-0000-0000-0000-000000000003"
        cid_has_db = "20000000-0000-0000-0000-000000000004"

        for cid, dt in (
            (cid_old_orphan, old_dt),
            (cid_recent_orphan, recent_dt),
            (cid_locked_orphan, old_dt),
            (cid_has_db, old_dt),
        ):
            bdir = self.app_data / "brain" / cid
            bdir.mkdir(parents=True)
            f = bdir / "data.bin"
            f.write_bytes(b"x" * 1024)
            _set_mtime(f, dt)
            _set_mtime(bdir, dt)

        # cid_has_db has a matching conversation .db so it is NOT orphaned.
        (self.app_data / "conversations" / f"{cid_has_db}.db").write_bytes(b"db")
        # Stale unlocked presence and annotation files for cid_old_orphan should also be pruned.
        (self.app_data / "presence" / f"{cid_old_orphan}.lock").write_text(
            "", encoding="utf-8"
        )
        (self.app_data / "annotations" / f"{cid_old_orphan}.json").write_text(
            "{}", encoding="utf-8"
        )

        fake_agy = _write_fake_agy(self.bin_dir, "", self.clean_log)

        lock_path = self.app_data / "presence" / f"{cid_locked_orphan}.lock"
        with platform_lock.acquire(lock_path, blocking=False):
            rc, data = self._run_json(
                ["--older-than", "4h", "--prune-orphaned-brain", "--apply"],
                fake_agy,
            )

        self.assertEqual(rc, 0)
        self.assertEqual(data["deleted_orphaned_brain"], 1)
        self.assertGreaterEqual(data["reclaimed_orphan_bytes"], 1024)
        self.assertFalse((self.app_data / "brain" / cid_old_orphan).exists())
        self.assertFalse(
            (self.app_data / "presence" / f"{cid_old_orphan}.lock").exists()
        )
        self.assertFalse(
            (self.app_data / "annotations" / f"{cid_old_orphan}.json").exists()
        )
        self.assertTrue((self.app_data / "brain" / cid_recent_orphan).exists())
        self.assertTrue((self.app_data / "brain" / cid_locked_orphan).exists())
        self.assertTrue((self.app_data / "brain" / cid_has_db).exists())

    def test_cli_dispatch_and_invalid_duration_exit_2(self) -> None:
        fake_agy = _write_fake_agy(self.bin_dir, "", self.clean_log)
        import io
        from contextlib import redirect_stderr, redirect_stdout

        out_buf = io.StringIO()
        with redirect_stdout(out_buf):
            rc = cli.main(
                [
                    "agy",
                    "clean-sessions",
                    "--app-data-dir",
                    str(self.app_data),
                    "--agy-bin",
                    str(fake_agy),
                    "--repo",
                    str(self.repo),
                    "--json",
                ]
            )
        self.assertEqual(rc, 0)
        parsed = json.loads(out_buf.getvalue())
        self.assertTrue(parsed["dry_run"])

        err_buf = io.StringIO()
        with redirect_stderr(err_buf):
            rc_bad = cli.main(
                ["agy", "clean-sessions", "--older-than", "not-a-duration"]
            )
        self.assertEqual(rc_bad, 2)
        self.assertIn("invalid duration", err_buf.getvalue())

        # Under --json, errors (including missing agy executable) emit parseable JSON to stdout.
        json_err_buf = io.StringIO()
        with redirect_stdout(json_err_buf):
            rc_missing = cli.main(
                [
                    "agy",
                    "clean-sessions",
                    "--agy-bin",
                    str(self.bin_dir / "definitely-missing-agy"),
                    "--json",
                ]
            )
        self.assertEqual(rc_missing, 2)
        missing_payload = json.loads(json_err_buf.getvalue())
        self.assertEqual(missing_payload["exit"], 2)
        self.assertIn("error", missing_payload)


if __name__ == "__main__":
    unittest.main()
