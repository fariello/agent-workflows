"""Behavioral core tests for agent_workflows.gemini_quota."""

from __future__ import annotations

import datetime
import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import gemini_quota

pytestmark = pytest.mark.core


def _iso_from_ts(ts: float) -> str:
    return datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def _sample_payload(
    now_ts: float,
    *,
    gem_5h_frac: float = 0.924,
    gem_5h_reset_secs: int = 4 * 3600 + 13 * 60,
    gem_wk_frac: float = 0.846,
    gem_wk_reset_secs: int = 5 * 86_400 + 19 * 3600,
    tp_5h_frac: float = 1.0,
    tp_5h_reset_time: str = "1970-01-01T00:00:00Z",
    tp_wk_frac: float = 1.0,
    tp_wk_reset_time: str = "1970-01-01T00:00:00Z",
    include_context: bool = False,
    plan_tier: str = "Google AI Ultra",
    email: str = "tester@example.com",
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "plan_tier": plan_tier,
        "email": email,
        "model": {"display_name": "Gemini 3 Pro", "effort": "high"},
        "cycle_mode": "accept-edits",
        "quota_updated_at": now_ts,
        "quota": {
            "gemini-5h": {
                "remaining_fraction": gem_5h_frac,
                "reset_time": _iso_from_ts(now_ts + gem_5h_reset_secs),
                "reset_in_seconds": gem_5h_reset_secs,
            },
            "gemini-weekly": {
                "remaining_fraction": gem_wk_frac,
                "reset_time": _iso_from_ts(now_ts + gem_wk_reset_secs),
                "reset_in_seconds": gem_wk_reset_secs,
            },
            "3p-5h": {
                "remaining_fraction": tp_5h_frac,
                "reset_time": tp_5h_reset_time,
                "reset_in_seconds": 0,
            },
            "3p-weekly": {
                "remaining_fraction": tp_wk_frac,
                "reset_time": tp_wk_reset_time,
                "reset_in_seconds": 0,
            },
        },
    }
    if include_context:
        payload["context_window"] = {
            "total_input_tokens": 120_000,
            "total_output_tokens": 15_000,
            "context_window_size": 1_000_000,
            "used_percentage": 13.5,
            "remaining_percentage": 86.5,
            "current_usage": {"cache_read_input_tokens": 80_000},
        }
    return payload


def _isolate_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    home = tmp_path / "home"
    home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.delenv("AGY_QUOTA_FILE", raising=False)
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.delenv("FORCE_COLOR", raising=False)
    monkeypatch.delenv("TERM", raising=False)
    monkeypatch.delenv("AW_GEMINI_QUOTA_CLIENT_ID", raising=False)
    monkeypatch.delenv("AW_GEMINI_QUOTA_CLIENT_SECRET", raising=False)
    return home


def test_bar_output_and_bucket_filtering(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _isolate_home(monkeypatch, tmp_path)
    now_ts = 1_764_250_000.0
    monkeypatch.setattr(gemini_quota.time, "time", lambda: now_ts)
    quota_file = tmp_path / "quota.json"
    quota_file.write_text(json.dumps(_sample_payload(now_ts)), encoding="utf-8")

    rc = gemini_quota.main(
        ["--file", str(quota_file), "--bar", "--no-color", "--max-staleness", "-1"]
    )
    assert rc == 0
    out = capsys.readouterr().out.strip()
    assert "\n" not in out
    assert "\033[" not in out
    assert "Gemini3Pro(High)" in out
    assert "Edit:Allowed" in out
    assert "Gem:" in out
    assert "Cld/GPT:" in out

    rc_gem = gemini_quota.main(
        [
            "--file",
            str(quota_file),
            "--bar",
            "--gemini",
            "--no-color",
            "--max-staleness",
            "-1",
        ]
    )
    assert rc_gem == 0
    out_gem = capsys.readouterr().out.strip()
    assert "Gem:" in out_gem
    assert "Cld/GPT:" not in out_gem

    rc_3p = gemini_quota.main(
        [
            "--file",
            str(quota_file),
            "--bar",
            "--3p",
            "--no-color",
            "--max-staleness",
            "-1",
        ]
    )
    assert rc_3p == 0
    out_3p = capsys.readouterr().out.strip()
    assert "Cld/GPT:" in out_3p
    assert "Gem:" not in out_3p


def test_json_output_includes_burn_forecast_and_respects_filters(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _isolate_home(monkeypatch, tmp_path)
    now_ts = 1_764_250_000.0
    monkeypatch.setattr(gemini_quota.time, "time", lambda: now_ts)
    quota_file = tmp_path / "quota.json"
    quota_file.write_text(json.dumps(_sample_payload(now_ts)), encoding="utf-8")

    rc = gemini_quota.main(
        ["--file", str(quota_file), "--json", "--max-staleness", "-1"]
    )
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert "burn_forecast" in data
    assert set(data["burn_forecast"].keys()) == {
        "gemini-5h",
        "gemini-weekly",
        "3p-5h",
        "3p-weekly",
    }
    assert data["burn_forecast"]["3p-5h"]["status"] == "idle"
    assert (
        data["burn_forecast"]["3p-5h"]["remain_clock_seconds"]
        == gemini_quota.FIVE_HOUR_SECS
    )
    assert (
        data["burn_forecast"]["3p-weekly"]["remain_clock_seconds"]
        == gemini_quota.WEEKLY_SECS
    )

    rc_g = gemini_quota.main(
        ["--file", str(quota_file), "--json", "--gemini", "--max-staleness", "-1"]
    )
    assert rc_g == 0
    data_g = json.loads(capsys.readouterr().out)
    assert set(data_g["quota"].keys()) == {"gemini-5h", "gemini-weekly"}
    assert set(data_g["burn_forecast"].keys()) == {"gemini-5h", "gemini-weekly"}

    rc_3p = gemini_quota.main(
        ["--file", str(quota_file), "--json", "--3p", "--max-staleness", "-1"]
    )
    assert rc_3p == 0
    data_3p = json.loads(capsys.readouterr().out)
    assert set(data_3p["quota"].keys()) == {"3p-5h", "3p-weekly"}
    assert set(data_3p["burn_forecast"].keys()) == {"3p-5h", "3p-weekly"}


def test_dashboard_lower_table_layout_connected_borders_and_idle_clock(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _isolate_home(monkeypatch, tmp_path)
    now_ts = 1_764_250_000.0
    monkeypatch.setattr(gemini_quota.time, "time", lambda: now_ts)

    # Provide two history samples 20 minutes apart so Gemini 5h has an exact 7.2%/hr live slope:
    # 94.8% -> 92.4% over 20 minutes = 2.4% / (1/3 hr) = 7.2%/hr -> secs_to_zero = 92.4/7.2 = 12.833h (12h50m)
    # reset_in = 4h13m -> remain_clock_seconds = 12h50m - 4h13m = +08h37m, proj_pct_at_reset ~= 62%
    payload = _sample_payload(
        now_ts, gem_5h_frac=0.924, gem_5h_reset_secs=4 * 3600 + 13 * 60
    )
    samples = [
        {
            "ts": now_ts - 1200.0,
            "quota": {
                "gemini-5h": {
                    "remaining_fraction": 0.948,
                    "reset_time": payload["quota"]["gemini-5h"]["reset_time"],
                }
            },
        },
        {
            "ts": now_ts,
            "quota": {
                "gemini-5h": {
                    "remaining_fraction": 0.924,
                    "reset_time": payload["quota"]["gemini-5h"]["reset_time"],
                }
            },
        },
    ]

    rendered = gemini_quota.render_dashboard(
        payload,
        Path("last_quota.json"),
        now_ts,
        color_enabled=False,
        watch_samples=samples,
    )
    box_lines = [line for line in rendered.splitlines() if line and line[0] in "╭├│╰"]
    assert (
        len(box_lines) == 13
    )  # top, u_hdr, 2 upper, div1, sub, div2, l_hdr, 4 lower, bot

    # Every box line must be exactly 92 visible characters wide
    for line in box_lines:
        width = gemini_quota.visible_width(line)
        assert width == 92, f"Bad width ({width}): {line!r}"

    div2 = box_lines[6]
    l_hdr = box_lines[7]
    bot = box_lines[-1]

    # Connected vertical separators align at exact columns 40 and 68
    t_down_positions = [i for i, ch in enumerate(div2) if ch == "┬"]
    t_up_positions = [i for i, ch in enumerate(bot) if ch == "┴"]
    assert t_down_positions == [40, 68]
    assert t_up_positions == [40, 68]
    for row in [l_hdr] + box_lines[8:-1]:
        assert row[40] == "│"
        assert row[68] == "│"

    assert "Burnout?" not in l_hdr
    assert "Estimated Time to Burnout" in l_hdr
    assert "Remain at reset" in l_hdr

    gem_5h_row = box_lines[8]
    tp_5h_row = box_lines[10]
    tp_wk_row = box_lines[11]

    assert "12h50m" in gem_5h_row
    assert "~62%" in gem_5h_row
    assert "08h37m" in gem_5h_row

    assert "∞" in tp_5h_row
    assert "100%" in tp_5h_row
    assert "05h00m" in tp_5h_row

    assert "∞" in tp_wk_row
    assert "100%" in tp_wk_row
    assert "7d 00h00m" in tp_wk_row


def test_abbreviate_timezone_caps_verbose_windows_names(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    assert gemini_quota._abbreviate_timezone("UTC") == "UTC"
    assert gemini_quota._abbreviate_timezone("EST") == "EST"
    assert gemini_quota._abbreviate_timezone("Coordinated Universal Time") == "UTC"
    assert gemini_quota._abbreviate_timezone("Greenwich Mean Time") == "GMT"
    assert gemini_quota._abbreviate_timezone("Eastern Standard Time") == "EST"
    assert gemini_quota._abbreviate_timezone("Pacific Daylight Time") == "PDT"
    assert len(gemini_quota._abbreviate_timezone("Central European Summer Time")) <= 5

    # Verify full render_dashboard (both upper and lower tables) stays at exact width 92
    # when the platform timezone name is verbose like Windows' "Coordinated Universal Time".
    _isolate_home(monkeypatch, tmp_path)
    now_ts = 1_764_250_000.0
    monkeypatch.setattr(gemini_quota.time, "time", lambda: now_ts)
    win_utc = datetime.timezone(
        datetime.timedelta(0), name="Coordinated Universal Time"
    )

    class _WinDatetime(datetime.datetime):
        def astimezone(self, tz: datetime.tzinfo | None = None) -> datetime.datetime:
            return super().astimezone(win_utc if tz is None else tz)

    monkeypatch.setattr(gemini_quota.datetime, "datetime", _WinDatetime)
    payload = _sample_payload(now_ts)
    rendered = gemini_quota.render_dashboard(
        payload, None, now_ts, color_enabled=False, watch_samples=[]
    )
    box_lines = [line for line in rendered.splitlines() if line and line[0] in "╭├│╰"]
    assert len(box_lines) == 13
    for line in box_lines:
        assert gemini_quota.visible_width(line) == 92, f"Bad width: {line!r}"
    assert "Coordinated Universal Time" not in rendered
    assert "UTC" in rendered


def test_dashboard_negative_clock_on_burnout_and_exhausted(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _isolate_home(monkeypatch, tmp_path)
    now_ts = 1_764_250_000.0
    monkeypatch.setattr(gemini_quota.time, "time", lambda: now_ts)

    # Case 1: Will burn out before reset: 30% remaining, burning at 20%/hr -> secs_to_zero = 1h30m, reset in 4h00m
    # delta = 1h30m - 4h00m = -02h30m
    payload = _sample_payload(now_ts, gem_5h_frac=0.30, gem_5h_reset_secs=4 * 3600)
    samples = [
        {
            "ts": now_ts - 1800.0,
            "quota": {
                "gemini-5h": {
                    "remaining_fraction": 0.40,
                    "reset_time": payload["quota"]["gemini-5h"]["reset_time"],
                }
            },
        },
        {
            "ts": now_ts,
            "quota": {
                "gemini-5h": {
                    "remaining_fraction": 0.30,
                    "reset_time": payload["quota"]["gemini-5h"]["reset_time"],
                }
            },
        },
    ]

    plain = gemini_quota.render_dashboard(
        payload, None, None, color_enabled=False, watch_samples=samples
    )
    colored = gemini_quota.render_dashboard(
        payload, None, None, color_enabled=True, watch_samples=samples
    )
    gem_line_plain = next(
        line for line in plain.splitlines() if line.startswith("│Gemini 5h")
    )
    gem_line_colored = next(
        line
        for line in colored.splitlines()
        if "Gemini" in line and "5h" in line and "0%" in line
    )
    assert "0%" in gem_line_plain
    assert "-02h30m" in gem_line_plain
    assert "\033[1;38;5;196m-02h30m\033[0m" in gem_line_colored

    # Case 2: Already exhausted (0% now, reset in 2h15m -> -02h15m)
    exhausted_payload = _sample_payload(
        now_ts, gem_5h_frac=0.0, gem_5h_reset_secs=2 * 3600 + 15 * 60
    )
    plain_ex = gemini_quota.render_dashboard(
        exhausted_payload, None, None, color_enabled=False, watch_samples=[]
    )
    ex_line = next(
        line for line in plain_ex.splitlines() if line.startswith("│Gemini 5h")
    )
    assert "EXHAUSTED (0% now)" in ex_line
    assert "0%" in ex_line
    assert "-02h15m" in ex_line


def test_remain_at_reset_color_thresholds() -> None:
    # Green up until 25% remaining
    assert gemini_quota.remain_at_reset_color_256(100) == "\033[1;38;5;46m"
    assert gemini_quota.remain_at_reset_color_256(50) == "\033[38;5;40m"
    assert gemini_quota.remain_at_reset_color_256(25) == "\033[38;5;76m"
    # Transition below 25% toward midpoint yellow at 15%
    assert gemini_quota.remain_at_reset_color_256(24) == "\033[38;5;112m"
    assert gemini_quota.remain_at_reset_color_256(15) == "\033[38;5;226m"
    # Transition below 15% to full red at 5% or less
    assert gemini_quota.remain_at_reset_color_256(6) == "\033[38;5;202m"
    assert gemini_quota.remain_at_reset_color_256(5) == "\033[38;5;196m"
    assert gemini_quota.remain_at_reset_color_256(1) == "\033[38;5;196m"
    assert gemini_quota.remain_at_reset_color_256(0) == "\033[1;38;5;196m"


def test_color_env_and_flags(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.delenv("FORCE_COLOR", raising=False)
    monkeypatch.delenv("TERM", raising=False)

    monkeypatch.setenv("NO_COLOR", "1")
    assert gemini_quota.supports_color() is False
    assert gemini_quota.supports_color(force_color_flag=True) is True

    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setenv("FORCE_COLOR", "1")
    assert gemini_quota.supports_color() is True
    assert gemini_quota.supports_color(no_color_flag=True) is False

    monkeypatch.delenv("FORCE_COLOR", raising=False)
    monkeypatch.setenv("TERM", "dumb")
    assert gemini_quota.supports_color() is False


def test_dashboard_filters_plot_and_context(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    home = _isolate_home(monkeypatch, tmp_path)
    now_ts = 1_764_250_000.0
    monkeypatch.setattr(gemini_quota.time, "time", lambda: now_ts)

    # Seed history so --plot renders Braille charts
    hist_path = home / ".gemini" / "antigravity-cli" / "quota_history.json"
    hist_path.parent.mkdir(parents=True, exist_ok=True)
    payload = _sample_payload(now_ts, include_context=True)
    hist_path.write_text(
        json.dumps(
            {
                "samples": [
                    {
                        "ts": now_ts - 900.0,
                        "quota": {
                            "gemini-5h": {
                                "remaining_fraction": 0.96,
                                "reset_time": payload["quota"]["gemini-5h"][
                                    "reset_time"
                                ],
                            }
                        },
                    },
                    {
                        "ts": now_ts,
                        "quota": {
                            "gemini-5h": {
                                "remaining_fraction": 0.924,
                                "reset_time": payload["quota"]["gemini-5h"][
                                    "reset_time"
                                ],
                            }
                        },
                    },
                ]
            }
        ),
        encoding="utf-8",
    )

    f_with_ctx = tmp_path / "with_ctx.json"
    f_with_ctx.write_text(json.dumps(payload), encoding="utf-8")

    rc = gemini_quota.main(
        [
            "--file",
            str(f_with_ctx),
            "--plot",
            "--context",
            "--no-color",
            "--max-staleness",
            "-1",
        ]
    )
    assert rc == 0
    out = capsys.readouterr().out
    assert "Context Window Usage:" in out
    assert "13.5% used (120,000 input + 15,000 output of 1,000,000 tokens)" in out
    assert "Cache Read: 80,000 tokens" in out
    assert "5h Quota Trajectory & Forecast" in out
    assert "Live Burn Rate" in out

    # Without context_window in payload, --context omits the section silently
    f_no_ctx = tmp_path / "no_ctx.json"
    f_no_ctx.write_text(
        json.dumps(_sample_payload(now_ts, include_context=False)), encoding="utf-8"
    )
    rc2 = gemini_quota.main(
        ["--file", str(f_no_ctx), "--context", "--no-color", "--max-staleness", "-1"]
    )
    assert rc2 == 0
    out2 = capsys.readouterr().out
    assert "Context Window Usage:" not in out2

    # Dashboard --gemini and --3p filtering
    rc_g = gemini_quota.main(
        ["--file", str(f_no_ctx), "--gemini", "--no-color", "--max-staleness", "-1"]
    )
    assert rc_g == 0
    out_g = capsys.readouterr().out
    assert "Gemini 5h" in out_g
    assert "Claude/GPT" not in out_g

    rc_3p = gemini_quota.main(
        ["--file", str(f_no_ctx), "--3p", "--no-color", "--max-staleness", "-1"]
    )
    assert rc_3p == 0
    out_3p = capsys.readouterr().out
    assert "Claude/GPT 5h" in out_3p
    assert "Gemini 5h" not in out_3p


def test_watch_loop_bounded_termination_and_no_history_write_with_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    home = _isolate_home(monkeypatch, tmp_path)
    now_ts = 1_764_250_000.0
    monkeypatch.setattr(gemini_quota.time, "time", lambda: now_ts)

    quota_file = tmp_path / "watch_quota.json"
    quota_file.write_text(json.dumps(_sample_payload(now_ts)), encoding="utf-8")

    sleeps: list[float] = []

    def _fake_sleep(secs: float) -> None:
        sleeps.append(secs)
        if len(sleeps) >= 2:
            raise KeyboardInterrupt

    monkeypatch.setattr(gemini_quota.time, "sleep", _fake_sleep)

    rc = gemini_quota.main(
        [
            "--file",
            str(quota_file),
            "--watch",
            "1.5",
            "--no-color",
            "--max-staleness",
            "-1",
        ]
    )
    assert rc == 0
    assert sleeps == [1.5, 1.5]
    out = capsys.readouterr().out
    assert out.count("\033[2J\033[H") == 2
    # Live HISTORY_PATH must NOT be written when --file is supplied
    assert not (home / ".gemini" / "antigravity-cli" / "quota_history.json").exists()


def test_missing_or_corrupt_file_fails_closed_without_fallback_or_history_write(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    home = _isolate_home(monkeypatch, tmp_path)
    now_ts = 1_764_250_000.0

    # Place a valid cache in DEFAULT_CACHE_PATHS to prove --file never falls back to it
    default_cache = home / ".gemini" / "antigravity-cli" / "last_quota.json"
    default_cache.parent.mkdir(parents=True, exist_ok=True)
    default_cache.write_text(json.dumps(_sample_payload(now_ts)), encoding="utf-8")

    refresh_called = False

    def _fail_if_called(*args: Any, **kwargs: Any) -> Any:
        nonlocal refresh_called
        refresh_called = True
        raise AssertionError("refresh_quota must not be called when --file is supplied")

    monkeypatch.setattr(gemini_quota, "refresh_quota", _fail_if_called)

    rc_missing = gemini_quota.main(
        ["--file", str(tmp_path / "does-not-exist.json"), "--max-staleness", "0"]
    )
    assert rc_missing == 1
    assert not refresh_called
    assert "Error:" in capsys.readouterr().err
    assert not (home / ".gemini" / "antigravity-cli" / "quota_history.json").exists()

    corrupt = tmp_path / "corrupt.json"
    corrupt.write_text("{not-json", encoding="utf-8")
    rc_corrupt = gemini_quota.main(["--file", str(corrupt), "--max-staleness", "0"])
    assert rc_corrupt == 1
    assert not refresh_called
    assert "Error:" in capsys.readouterr().err


def test_agy_quota_file_env_override(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _isolate_home(monkeypatch, tmp_path)
    now_ts = 1_764_250_000.0
    monkeypatch.setattr(gemini_quota.time, "time", lambda: now_ts)

    override_file = tmp_path / "override_quota.json"
    override_file.write_text(
        json.dumps(_sample_payload(now_ts, plan_tier="Override Tier")), encoding="utf-8"
    )
    monkeypatch.setenv("AGY_QUOTA_FILE", str(override_file))

    rc = gemini_quota.main(["--no-color", "--max-staleness", "-1"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Override Tier" in out
    assert "override_quota.json" in out


def test_live_refresh_uses_agy_and_records_quota(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    home = _isolate_home(monkeypatch, tmp_path)
    now_ts = 1_764_250_000.0
    monkeypatch.setattr(gemini_quota.time, "time", lambda: now_ts)
    token = home / ".gemini" / "antigravity-cli" / "antigravity-oauth-token"
    token.parent.mkdir(parents=True)
    token.write_text('{"token":{"access_token":"secret"}}', encoding="utf-8")

    def fake_run(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        assert args == ["agy", "usage", "--output-format", "json"]
        assert kwargs["timeout"] > 0
        return subprocess.CompletedProcess(
            args,
            0,
            json.dumps(
                {
                    "status": "SUCCESS",
                    "command": {
                        "data": {
                            "groups": [
                                {
                                    "buckets": [
                                        {
                                            "id": "gemini-5h",
                                            "remaining_fraction": 0.75,
                                            "reset_time": _iso_from_ts(now_ts + 10800),
                                        },
                                        {"id": "3p-5h", "remaining_fraction": 1.0},
                                    ]
                                }
                            ]
                        }
                    },
                }
            ),
            "",
        )

    monkeypatch.setattr(gemini_quota.subprocess, "run", fake_run)
    assert gemini_quota.main(["--json", "--max-staleness", "0"]) == 0
    out = capsys.readouterr()
    data = json.loads(out.out)
    assert data["quota"]["gemini-5h"]["remaining_fraction"] == 0.75
    assert data["quota"]["gemini-5h"]["reset_in_seconds"] == 10800
    assert data["quota"]["3p-5h"]["reset_time"] == ""
    assert json.loads(token.read_text())["token"]["access_token"] == "secret"
    cache = home / ".gemini" / "antigravity-cli" / "last_quota.json"
    history = home / ".gemini" / "antigravity-cli" / "quota_history.json"
    assert "secret" not in out.out + out.err + cache.read_text() + history.read_text()


@pytest.mark.parametrize("failure", ["missing", "timeout", "exit", "invalid", "empty"])
def test_agy_failure_uses_stale_cache_or_exits(
    failure: str,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    home = _isolate_home(monkeypatch, tmp_path)
    now_ts = 1_764_250_000.0
    monkeypatch.setattr(gemini_quota.time, "time", lambda: now_ts)

    def fake_run(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        if failure == "missing":
            raise FileNotFoundError(2, "not found")
        if failure == "timeout":
            raise subprocess.TimeoutExpired(args, 25)
        if failure == "exit":
            return subprocess.CompletedProcess(args, 1, "", "failure")
        if failure == "invalid":
            return subprocess.CompletedProcess(args, 0, "{invalid", "")
        return subprocess.CompletedProcess(
            args, 0, '{"status":"SUCCESS","command":{"data":{"groups":[]}}}', ""
        )

    monkeypatch.setattr(gemini_quota.subprocess, "run", fake_run)
    assert gemini_quota.main(["--max-staleness", "0"]) == 1
    assert "agy usage" in capsys.readouterr().err
    cache_file = home / ".gemini" / "antigravity-cli" / "last_quota.json"
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(json.dumps(_sample_payload(now_ts - 600)), encoding="utf-8")
    assert gemini_quota.main(["--no-color", "--max-staleness", "60"]) == 0
    captured = capsys.readouterr()
    assert "agy usage" in captured.err
    assert "Antigravity Quota & Credit Status" in captured.out


def test_history_pruning_6h_window_and_720_sample_cap(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    home = _isolate_home(monkeypatch, tmp_path)
    now_ts = 1_764_250_000.0
    hist_path = home / ".gemini" / "antigravity-cli" / "quota_history.json"
    hist_path.parent.mkdir(parents=True, exist_ok=True)

    # Seed 1 stale entry (>6h old) plus 725 valid recent entries spaced 10s apart
    samples: list[dict[str, Any]] = [
        {
            "ts": now_ts - gemini_quota.MAX_HISTORY_AGE_SECS - 300.0,
            "quota": {"gemini-5h": {"remaining_fraction": 1.0, "reset_time": ""}},
        }
    ]
    for i in range(725):
        ts_i = now_ts - (725 - i) * 10.0
        samples.append(
            {
                "ts": ts_i,
                "quota": {
                    "gemini-5h": {
                        "remaining_fraction": max(0.1, 1.0 - i * 0.0005),
                        "reset_time": "",
                    }
                },
            }
        )
    hist_path.write_text(json.dumps({"samples": samples}), encoding="utf-8")

    updated = gemini_quota.record_history_sample(
        now_ts,
        {
            "gemini-5h": {
                "remaining_fraction": 0.5,
                "reset_time": _iso_from_ts(now_ts + 3600),
            }
        },
        persist=True,
    )
    assert len(updated) == gemini_quota.MAX_HISTORY_SAMPLES
    assert all(
        float(s["ts"]) >= now_ts - gemini_quota.MAX_HISTORY_AGE_SECS for s in updated
    )
    assert updated[-1]["ts"] == now_ts

    reloaded = gemini_quota.load_history_samples(now_ts)
    assert len(reloaded) == gemini_quota.MAX_HISTORY_SAMPLES


def test_untrusted_payload_strings_are_sanitized(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _isolate_home(monkeypatch, tmp_path)
    now_ts = 1_764_250_000.0
    monkeypatch.setattr(gemini_quota.time, "time", lambda: now_ts)

    payload = _sample_payload(
        now_ts,
        plan_tier="Ultra\033[31mEvil\nTier",
        email="u\x07@example.com",
    )
    payload["model"] = {"display_name": "Gem\033[2JPro\r\n", "effort": "hi\x1b[32mgh"}

    bar = gemini_quota.format_single_status_bar(payload, color_enabled=False)
    assert "\033[" not in bar
    assert "\n" not in bar
    assert "\r" not in bar

    dash = gemini_quota.render_dashboard(
        payload, None, None, color_enabled=False, watch_samples=[]
    )
    assert "\033[" not in dash
    assert "\x07" not in dash
    for line in dash.splitlines():
        if line and line[0] in "╭├│╰":
            assert gemini_quota.visible_width(line) == 92


def test_four_hour_burn_window_for_weekly_and_mid_window_reset() -> None:
    now_ts = 1_764_260_000.0

    # Weekly bucket: burned fast (5%/hr) from -6h to -4h, then steady 1%/hr over the most recent 4h.
    wk_reset = _iso_from_ts(now_ts + 3 * 86_400)
    wk_samples = [
        {
            "ts": now_ts - 6 * 3600,
            "quota": {
                "gemini-weekly": {"remaining_fraction": 0.90, "reset_time": wk_reset}
            },
        },
        {
            "ts": now_ts - 5 * 3600,
            "quota": {
                "gemini-weekly": {"remaining_fraction": 0.85, "reset_time": wk_reset}
            },
        },
        {
            "ts": now_ts - 4 * 3600,
            "quota": {
                "gemini-weekly": {"remaining_fraction": 0.80, "reset_time": wk_reset}
            },
        },
        {
            "ts": now_ts - 3 * 3600,
            "quota": {
                "gemini-weekly": {"remaining_fraction": 0.79, "reset_time": wk_reset}
            },
        },
        {
            "ts": now_ts - 2 * 3600,
            "quota": {
                "gemini-weekly": {"remaining_fraction": 0.78, "reset_time": wk_reset}
            },
        },
        {
            "ts": now_ts - 1 * 3600,
            "quota": {
                "gemini-weekly": {"remaining_fraction": 0.77, "reset_time": wk_reset}
            },
        },
    ]
    wk_current = {"remaining_fraction": 0.76, "reset_time": wk_reset}
    wk_info = gemini_quota.analyze_bucket(
        "gemini-weekly",
        "Gemini Wk",
        wk_current,
        wk_samples,
        now_ts,
        payload_updated_ts=now_ts,
    )
    assert wk_info["rate_source"] == "live"
    assert abs(wk_info["burn_rate_pct_per_hr"] - 1.0) < 0.05
    # 76% remaining at 1%/hr -> 76h = 273600s (uses the 4h burn rate directly, not a weekly heuristic).
    assert wk_info["seconds_to_zero"] is not None
    assert abs(wk_info["seconds_to_zero"] - 76 * 3600) <= 60
    assert wk_info["will_exhaust_before_reset"] is False
    assert abs(wk_info["projected_pct_at_reset"] - 4.0) < 0.5

    # 5h bucket: reset happened 2h ago inside the 4h window, with 4%/hr burn both before and after reset.
    old_reset = _iso_from_ts(now_ts - 2 * 3600)
    new_reset = _iso_from_ts(now_ts + 3 * 3600)
    h5_samples = [
        {
            "ts": now_ts - 4 * 3600,
            "quota": {
                "gemini-5h": {"remaining_fraction": 0.88, "reset_time": old_reset}
            },
        },
        {
            "ts": now_ts - 3 * 3600,
            "quota": {
                "gemini-5h": {"remaining_fraction": 0.84, "reset_time": old_reset}
            },
        },
        {
            "ts": now_ts - 2 * 3600,
            "quota": {
                "gemini-5h": {"remaining_fraction": 0.80, "reset_time": old_reset}
            },
        },
        {
            "ts": now_ts - 1 * 3600,
            "quota": {
                "gemini-5h": {"remaining_fraction": 0.96, "reset_time": new_reset}
            },
        },
    ]
    h5_current = {"remaining_fraction": 0.92, "reset_time": new_reset}
    h5_info = gemini_quota.analyze_bucket(
        "gemini-5h",
        "Gemini 5h",
        h5_current,
        h5_samples,
        now_ts,
        payload_updated_ts=now_ts,
    )
    assert h5_info["rate_source"] == "live"
    assert abs(h5_info["burn_rate_pct_per_hr"] - 4.0) < 0.1
    assert h5_info["sample_span_seconds"] >= 3 * 3600 - 120
    assert h5_info["seconds_to_zero"] is not None
    assert abs(h5_info["seconds_to_zero"] - 23 * 3600) <= 120


def test_collector_db_integration_credits_and_stale_banner(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from agent_workflows import agy_quota_collector

    _isolate_home(monkeypatch, tmp_path)
    monkeypatch.delenv("AGY_QUOTA_DB", raising=False)
    now_ts = 1_764_260_000.0
    monkeypatch.setattr(gemini_quota.time, "time", lambda: now_ts)

    db_path = tmp_path / "quota_history.db"
    conn = agy_quota_collector.open_db(db_path)
    try:
        wk_reset = _iso_from_ts(now_ts + 4 * 86_400)
        h5_reset = _iso_from_ts(now_ts + 3 * 3600)
        # Seed 5 hourly polls spanning 4h: credits drop 10c/hr, weekly drops 1%/hr, 5h drops 4%/hr
        for i in range(5):
            ts_i = now_ts - (4 - i) * 3600.0
            agy_quota_collector.record_poll(
                conn,
                ts_epoch=ts_i,
                ok=True,
                source="agy-cli",
                plan_tier="Google AI Ultra",
                buckets={
                    "gemini-5h": {
                        "remaining_fraction": 0.96 - 0.04 * i,
                        "reset_time": h5_reset,
                    },
                    "gemini-weekly": {
                        "remaining_fraction": 0.80 - 0.01 * i,
                        "reset_time": wk_reset,
                    },
                    "3p-5h": {"remaining_fraction": 1.0, "reset_time": ""},
                    "3p-weekly": {"remaining_fraction": 1.0, "reset_time": ""},
                },
                remaining_credits=140.0 - 10.0 * i,
                credits_source="agy-cli",
            )
    finally:
        conn.close()

    # Default run reads DB only (zero agy subprocess calls) and renders AI Credits cleanly
    def _forbid_agy(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError(
            "agy must not be called when reading collector DB by default"
        )

    monkeypatch.setattr(gemini_quota.subprocess, "run", _forbid_agy)

    rc = gemini_quota.main(["--db", str(db_path), "--no-color"])
    assert rc == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert "AI Credits" in captured.out
    assert "100 remaining" in captured.out
    assert "10.0c" in captured.out
    assert "DB: quota_history.db (5 polls" in captured.out
    for line in captured.out.splitlines():
        if line and line[0] in "╭├│╰":
            assert gemini_quota.visible_width(line) == 92

    # --bar includes Cr:100
    rc_bar = gemini_quota.main(["--db", str(db_path), "--bar", "--no-color"])
    assert rc_bar == 0
    assert "Cr:100" in capsys.readouterr().out

    # --json includes collector_health and ai-credits 4h burnout ETA (100c / 10c/hr = 10h)
    rc_json = gemini_quota.main(["--db", str(db_path), "--json"])
    assert rc_json == 0
    jdata = json.loads(capsys.readouterr().out)
    assert jdata["collector_health"]["stale"] is False
    assert abs(jdata["burn_forecast"]["ai-credits"]["burn_rate_per_hr"] - 10.0) < 0.1
    assert (
        abs(jdata["burn_forecast"]["ai-credits"]["seconds_to_zero"] - 10 * 3600) <= 60
    )

    # Advancing time 25 minutes past last poll flags DB as stale on stderr and dashboard banner
    monkeypatch.setattr(gemini_quota.time, "time", lambda: now_ts + 25 * 60.0)
    rc_stale = gemini_quota.main(["--db", str(db_path), "--no-color"])
    assert rc_stale == 0
    stale_cap = capsys.readouterr()
    assert "QUOTA COLLECTOR DB STALE" in stale_cap.err
    assert "WARNING: QUOTA DB HAS NOT UPDATED" in stale_cap.out


def test_live_flag_refreshes_quota_and_credits(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _isolate_home(monkeypatch, tmp_path)
    monkeypatch.delenv("AGY_QUOTA_DB", raising=False)
    now_ts = 1_764_260_000.0
    monkeypatch.setattr(gemini_quota.time, "time", lambda: now_ts)

    calls: list[list[str]] = []

    def fake_run(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(list(args))
        if args[:2] == ["agy", "usage"]:
            return subprocess.CompletedProcess(
                args,
                0,
                json.dumps(
                    {
                        "status": "SUCCESS",
                        "command": {
                            "data": {
                                "groups": [
                                    {
                                        "buckets": [
                                            {
                                                "id": "gemini-5h",
                                                "remaining_fraction": 0.9,
                                                "reset_time": _iso_from_ts(
                                                    now_ts + 7200
                                                ),
                                            }
                                        ]
                                    }
                                ]
                            }
                        },
                    }
                ),
                "",
            )
        if args[:3] == ["agy", "-p", "/credits"]:
            return subprocess.CompletedProcess(
                args,
                0,
                json.dumps(
                    {
                        "status": "SUCCESS",
                        "command": {"data": {"remaining_credits": 504}},
                    }
                ),
                "",
            )
        raise AssertionError(f"unexpected subprocess args: {args}")

    monkeypatch.setattr(gemini_quota.subprocess, "run", fake_run)
    rc = gemini_quota.main(["--live", "--json"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["credits"]["remaining"] == 504.0
    assert data["burn_forecast"]["ai-credits"]["remaining"] == 504.0
    assert len(calls) == 2
