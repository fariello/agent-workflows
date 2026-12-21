"""Behavioral core tests for agent_workflows.quota_spa and --html/--spa CLI hooks."""

from __future__ import annotations

import datetime
import json
import re
from pathlib import Path

import pytest

from agent_workflows import agy_quota_collector as collector
from agent_workflows import gemini_quota, quota_spa

pytestmark = pytest.mark.core


def _iso_from_ts(ts: float) -> str:
    return datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def _extract_embedded_dataset(html_text: str) -> dict:
    match = re.search(
        r'<script id="quota-data" type="application/json">(.*?)</script>',
        html_text,
        re.DOTALL,
    )
    assert match is not None, "Expected embedded quota-data JSON script block"
    raw = match.group(1).replace("<\\/", "</").replace("<\\!--", "<!--")
    return json.loads(raw)


def _seed_multi_window_db(db_path: Path, now_ts: float) -> None:
    conn = collector.open_db(db_path)
    try:
        # Window 1 (10 days ago, hit 0% and completed)
        t_old = now_ts - 10 * 86_400
        old_reset = _iso_from_ts(t_old + 5 * 3600)
        wk_old_reset = _iso_from_ts(t_old + 7 * 86_400)
        for i, frac in enumerate((0.90, 0.45, 0.0)):
            collector.record_poll(
                conn,
                ts_epoch=t_old + i * 3600,
                ok=True,
                source="agy-cli",
                plan_tier="Google AI Ultra </script><img src=x>",
                buckets={
                    "gemini-5h": {"remaining_fraction": frac, "reset_time": old_reset},
                    "gemini-weekly": {
                        "remaining_fraction": 0.95 - 0.02 * i,
                        "reset_time": wk_old_reset,
                    },
                },
                host_ctx={
                    "load_1m": 1.25,
                    "active_agy_headless": 2,
                    "active_aw_runner": 1,
                    "active_models": ["gemini-4-neon-high"],
                },
                remaining_credits=600.0 - 15.0 * i,
                credits_source="agy-cli",
            )

        # Failed poll in between
        collector.record_poll(
            conn,
            ts_epoch=now_ts - 6 * 3600,
            ok=False,
            source="error",
            error_text="simulated timeout",
        )

        # Window 2 (recent 4 hours, active)
        cur_reset = _iso_from_ts(now_ts + 2 * 3600)
        wk_cur_reset = _iso_from_ts(now_ts + 4 * 86_400)
        for i in range(5):
            ts_i = now_ts - (4 - i) * 3600
            collector.record_poll(
                conn,
                ts_epoch=ts_i,
                ok=True,
                source="agy-cli",
                plan_tier="Google AI Ultra",
                buckets={
                    "gemini-5h": {
                        "remaining_fraction": 0.96 - 0.04 * i,
                        "reset_time": cur_reset,
                    },
                    "gemini-weekly": {
                        "remaining_fraction": 0.80 - 0.01 * i,
                        "reset_time": wk_cur_reset,
                    },
                },
                host_ctx={
                    "load_1m": 0.75,
                    "active_agy_headless": 1,
                    "active_models": ["gemini-4-neon-high"],
                },
                remaining_credits=700.0 - 5.0 * i if i > 0 else 700.0,
                credits_source="agy-cli",
            )
    finally:
        conn.close()


def test_spa_generation_from_db_via_both_clis_and_days_filter(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    now_ts = 1_764_260_000.0
    monkeypatch.setattr(quota_spa.time, "time", lambda: now_ts)
    monkeypatch.setattr(gemini_quota.time, "time", lambda: now_ts)
    db_path = tmp_path / "quota_history.db"
    _seed_multi_window_db(db_path, now_ts)

    # 1. Generate full-life SPA via `agy-quota-collector spa`
    out_collector = tmp_path / "collector-spa.html"
    rc1 = collector.main(
        [
            "--db",
            str(db_path),
            "spa",
            "-o",
            str(out_collector),
            "--title",
            "My Quota Explorer",
        ]
    )
    assert rc1 == 0
    assert "Wrote quota explorer SPA" in capsys.readouterr().out
    html_text = out_collector.read_text(encoding="utf-8")
    assert html_text.startswith("<!DOCTYPE html>")
    assert "<title>My Quota Explorer</title>" in html_text
    # Zero external CDN scripts or stylesheets
    assert not re.search(r'<script[^>]+src=["\']https?://', html_text, re.I)
    assert not re.search(r'<link[^>]+href=["\']https?://', html_text, re.I)
    # Absolute temp directory path must not leak into HTML metadata
    assert str(tmp_path) not in html_text

    ds = _extract_embedded_dataset(html_text)
    assert ds["meta"]["ok_polls"] == 8
    assert ds["meta"]["failed_polls"] == 1
    assert ds["meta"]["source_name"] == "quota_history.db"
    assert ds["meta"]["default_lookback_hours"] == 4.0
    assert len(ds["buckets"]["gemini-5h"]["ts"]) == 8
    assert len(ds["credits"]["ts"]) == 8
    assert len(ds["failed_polls"]) == 1
    # Completed window that hit 0% is detected across the 10-day span
    g5_windows = [w for w in ds["windows"] if w["bucket"] == "gemini-5h"]
    assert len(g5_windows) == 2
    assert any(w["hit_zero"] == 1 and w["completed"] == 1 for w in g5_windows)

    # 2. Generate via `gemini-quota --html --days 2 --json` (filters out 10-day-old samples)
    out_cli = tmp_path / "recent-spa.html"
    rc2 = gemini_quota.main(
        ["--db", str(db_path), "--html", str(out_cli), "--days", "2", "--json"]
    )
    assert rc2 == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["ok_polls"] == 5
    ds_recent = _extract_embedded_dataset(out_cli.read_text(encoding="utf-8"))
    assert ds_recent["meta"]["ok_polls"] == 5
    assert len(ds_recent["buckets"]["gemini-5h"]["ts"]) == 5


def test_spa_fallback_from_file_without_db_and_script_escaping(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.delenv("AGY_QUOTA_DB", raising=False)
    monkeypatch.delenv("AGY_QUOTA_FILE", raising=False)
    now_ts = 1_764_260_000.0
    monkeypatch.setattr(gemini_quota.time, "time", lambda: now_ts)
    monkeypatch.setattr(quota_spa.time, "time", lambda: now_ts)

    quota_file = tmp_path / "quota.json"
    quota_file.write_text(
        json.dumps(
            {
                "plan_tier": "Ultra </script><script>alert(1)</script>",
                "quota_updated_at": now_ts,
                "quota": {
                    "gemini-5h": {
                        "remaining_fraction": 0.85,
                        "reset_time": _iso_from_ts(now_ts + 7200),
                    }
                },
                "credits": {"remaining": 504, "updated_at": now_ts},
            }
        ),
        encoding="utf-8",
    )

    out_html = tmp_path / "from-file.html"
    rc = gemini_quota.main(["--file", str(quota_file), "--spa", str(out_html)])
    assert rc == 0
    assert "Wrote quota explorer SPA" in capsys.readouterr().out
    html_text = out_html.read_text(encoding="utf-8")
    # Unescaped </script> inside plan_tier must never break out of JSON script block
    assert "alert(1)</script>" not in html_text
    ds = _extract_embedded_dataset(html_text)
    assert ds["meta"]["ok_polls"] == 1
    assert ds["buckets"]["gemini-5h"]["rem"] == [85.0]
    assert ds["credits"]["rem"] == [504.0]
