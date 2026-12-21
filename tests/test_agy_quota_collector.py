"""Behavioral core tests for agent_workflows.agy_quota_collector."""

from __future__ import annotations

import datetime
import json
from pathlib import Path
from typing import Any

import pytest
from filelock import FileLock

from agent_workflows import agy_quota_collector as collector

pytestmark = pytest.mark.core


def _iso_from_ts(ts: float) -> str:
    return datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def _isolate_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    home = tmp_path / "home"
    home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.delenv("AGY_QUOTA_DB", raising=False)
    return home


def test_collect_idle_skip_status_report_and_export(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _isolate_home(monkeypatch, tmp_path)
    db_path = tmp_path / "quota.db"
    t0 = 1_764_260_000.0
    monkeypatch.setattr(collector.time, "time", lambda: t0)
    monkeypatch.setattr(
        collector,
        "sample_host_agent_context",
        lambda proc_root=Path("/proc"): {
            "load_1m": 0.5,
            "active_agy_headless": 0,
            "active_agy_interactive": 0,
            "active_opencode": 0,
            "active_codex": 0,
            "active_kiro": 0,
            "active_aw_runner": 0,
            "active_models": [],
        },
    )

    quota_calls = 0
    credit_calls = 0

    def fake_quota() -> (
        tuple[dict[str, dict[str, Any]], list[Any], str, int, str | None]
    ):
        nonlocal quota_calls
        quota_calls += 1
        return (
            {
                "gemini-5h": {
                    "remaining_fraction": 0.90,
                    "reset_time": _iso_from_ts(t0 + 4 * 3600),
                },
                "gemini-weekly": {
                    "remaining_fraction": 0.70,
                    "reset_time": _iso_from_ts(t0 + 5 * 86_400),
                },
            },
            [],
            "agy-cli",
            42,
            None,
        )

    def fake_credits() -> tuple[float, str, int, str | None]:
        nonlocal credit_calls
        credit_calls += 1
        return 504.0, "agy-cli", 120, None

    monkeypatch.setattr(collector, "fetch_live_quota", fake_quota)
    monkeypatch.setattr(collector, "fetch_live_credits", fake_credits)

    # First collect runs against empty DB and fetches both quota and credits
    rc1 = collector.main(["--db", str(db_path), "collect"])
    assert rc1 == 0
    out1 = capsys.readouterr().out
    assert "poll #1 ok" in out1
    assert "credits=504" in out1
    assert quota_calls == 1
    assert credit_calls == 1

    # 15 minutes later with 0 active processes -> idle-skip, 0 agy calls, heartbeat updated
    monkeypatch.setattr(collector.time, "time", lambda: t0 + 900.0)
    rc2 = collector.main(["--db", str(db_path), "collect"])
    assert rc2 == 0
    assert "idle-skip" in capsys.readouterr().out
    assert quota_calls == 1
    assert credit_calls == 1

    # --force polls quota immediately even when idle (credits skipped since < 12h old)
    monkeypatch.setattr(collector.time, "time", lambda: t0 + 1800.0)
    rc3 = collector.main(["--db", str(db_path), "collect", "--force"])
    assert rc3 == 0
    out3 = capsys.readouterr().out
    assert "poll #2 ok" in out3
    assert "credits=skipped" in out3
    assert quota_calls == 2
    assert credit_calls == 1

    # status, report, and export (csv + jsonl) work end to end
    assert collector.main(["--db", str(db_path), "status"]) == 0
    st_out = capsys.readouterr().out
    assert "Polls:    2 total (2 ok, 0 failed)" in st_out
    assert "AI Credits: 504 remaining" in st_out

    assert collector.main(["--db", str(db_path), "report", "--days", "7"]) == 0
    rep_out = capsys.readouterr().out
    assert "Longitudinal Quota Summary" in rep_out
    assert "gemini-5h" in rep_out
    assert "AI Credits Summary:" in rep_out

    csv_out = tmp_path / "intervals.csv"
    assert (
        collector.main(
            [
                "--db",
                str(db_path),
                "export",
                "--table",
                "intervals",
                "--format",
                "csv",
                "-o",
                str(csv_out),
            ]
        )
        == 0
    )
    csv_lines = csv_out.read_text(encoding="utf-8").splitlines()
    assert len(csv_lines) >= 3
    assert "bucket_id" in csv_lines[0]

    assert (
        collector.main(
            ["--db", str(db_path), "export", "--table", "credits", "--format", "jsonl"]
        )
        == 0
    )
    cr_lines = [
        json.loads(line)
        for line in capsys.readouterr().out.splitlines()
        if line.strip()
    ]
    assert len(cr_lines) == 1
    assert cr_lines[0]["remaining_credits"] == 504.0


def test_collect_skips_when_lock_held_and_backfill_is_idempotent(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _isolate_home(monkeypatch, tmp_path)
    db_path = tmp_path / "locked.db"
    lock_path = db_path.parent / "collector.lock"

    # Holding collector.lock causes collect to skip cleanly with exit 0
    lock = FileLock(str(lock_path))
    with lock:
        rc = collector.main(["--db", str(db_path), "collect"])
        assert rc == 0
        assert "already active" in capsys.readouterr().err

    # Backfill imports samples once and skips duplicates on rerun
    hist_file = tmp_path / "quota_history.json"
    t0 = 1_764_260_000.0
    hist_file.write_text(
        json.dumps(
            {
                "samples": [
                    {
                        "ts": t0 - 3600.0,
                        "quota": {
                            "gemini-5h": {
                                "remaining_fraction": 0.92,
                                "reset_time": _iso_from_ts(t0 + 3600.0),
                            }
                        },
                    },
                    {
                        "ts": t0,
                        "quota": {
                            "gemini-5h": {
                                "remaining_fraction": 0.88,
                                "reset_time": _iso_from_ts(t0 + 3600.0),
                            }
                        },
                    },
                ]
            }
        ),
        encoding="utf-8",
    )

    assert (
        collector.main(["--db", str(db_path), "backfill", "--source", str(hist_file)])
        == 0
    )
    assert "imported 2 sample(s), skipped 0" in capsys.readouterr().out

    assert (
        collector.main(["--db", str(db_path), "backfill", "--source", str(hist_file)])
        == 0
    )
    assert "imported 0 sample(s), skipped 2" in capsys.readouterr().out


def test_record_poll_computes_4h_pooled_forecast_across_reset(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "forecast.db"
    conn = collector.open_db(db_path)
    try:
        t0 = 1_764_260_000.0
        old_reset = _iso_from_ts(t0 - 2 * 3600.0)
        new_reset = _iso_from_ts(t0 + 3 * 3600.0)
        samples = [
            (t0 - 4 * 3600.0, 0.88, old_reset),
            (t0 - 3 * 3600.0, 0.84, old_reset),
            (t0 - 2 * 3600.0, 0.80, old_reset),
            (t0 - 1 * 3600.0, 0.96, new_reset),
            (t0, 0.92, new_reset),
        ]
        last_pid = 0
        for ts, frac, rst in samples:
            last_pid = collector.record_poll(
                conn,
                ts_epoch=ts,
                ok=True,
                source="agy-cli",
                buckets={"gemini-5h": {"remaining_fraction": frac, "reset_time": rst}},
            )
        row = conn.execute(
            """
            SELECT agy_quota_forecast_rate_pct_per_hr, agy_quota_proj_pct_at_reset
            FROM bucket_samples
            WHERE poll_id = ? AND bucket_id = 'gemini-5h'
            """,
            (last_pid,),
        ).fetchone()
        assert row is not None
        assert abs(float(row[0]) - 4.0) < 0.05
        assert abs(float(row[1]) - 80.0) < 0.2
    finally:
        conn.close()
