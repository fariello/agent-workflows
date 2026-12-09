"""Behavioral tests for the responsive Option 2 runner statusbar and agy quota widget."""

from __future__ import annotations

import io
import json
import time
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import agy_quota as _aq
from agent_workflows import render_stream as rs
from agent_workflows import statusline_layout as _sl
from agent_workflows import term as _T

pytestmark = pytest.mark.core


class _FakeTTY(io.StringIO):
    def isatty(self) -> bool:
        return True


def _sample_quota(
    *, gem_burn: bool = False, tp_burn: bool = True
) -> _aq.AgyQuotaSnapshot:
    return _aq.AgyQuotaSnapshot(
        gemini_5h=_aq.QuotaBucket(
            remaining_pct=58,
            reset_in_s=7080,
            will_burn_out=gem_burn,
            zero_in_s=2700 if gem_burn else None,
        ),
        gemini_weekly=_aq.QuotaBucket(
            remaining_pct=74,
            reset_in_s=536400,
            will_burn_out=False,
            zero_in_s=None,
        ),
        tp_5h=_aq.QuotaBucket(
            remaining_pct=22,
            reset_in_s=7080,
            will_burn_out=tp_burn,
            zero_in_s=2400 if tp_burn else None,
        ),
        tp_weekly=_aq.QuotaBucket(
            remaining_pct=65,
            reset_in_s=536400,
            will_burn_out=False,
            zero_in_s=None,
        ),
    )


def test_responsive_widths_rectangular_and_run_id_never_truncated() -> None:
    """Across widths 64..200, box stays rectangular, styled matches plain, and full run_id stays intact."""
    run_id = "run-20261121T194011Z-882104"
    tracker = rs.StreamTracker()
    tracker.update(inp=1400000, out=197000, cache=27700000, cost=8.42)
    quota = _sample_quota(gem_burn=True)

    for width in (64, 76, 92, 108, 124, 140, 172, 200):
        for use_unicode in (True, False):
            common: dict[str, Any] = dict(
                now_ts=1700000000.0,
                run_start_ts=1700000000.0 - 2520.0,
                item_start_ts=1700000000.0 - 300.0,
                last_act_ts=1700000000.0 - 12.0,
                current_idx=4,
                total_items=7,
                setid="statv2",
                id6="91fig-cok22",
                tracker=tracker,
                stall_remaining=1400.0,
                stall_timeout=1800.0,
                progress_source="stdout",
                action="review",
                artifact_kind="ipd",
                use_unicode=use_unicode,
                runner="agy",
                model="gemini-3-pro",
                variant="high",
                items_passed=3,
                items_failed=1,
                cwd="~/repos/example-repo/.aw/worktrees/statusbar-v2",
                run_id=run_id,
                parked_questions=1,
                width=width,
                artifact_title="Ship responsive Option 2 runner statusbar with agy quota and burnout alerts",
                eta_seconds=2160.0,
                avg_item_seconds=720.0,
                avg_step_seconds=265.0,
                validation_errors=2,
                retries=3,
                fix_its=1,
                attempt_no=2,
                retry_budget=2,
                step_tokens=2100000,
                agy_quota=quota,
            )
            plain_lines = rs.format_statusline_lines(
                **common, pal=rs.Palette(False, use_unicode=use_unicode)
            )
            styled_lines = rs.format_statusline_lines(
                **common, pal=rs.Palette(True, use_unicode=use_unicode)
            )

            assert len(plain_lines) == 7
            assert len(styled_lines) == 7
            assert [_T.visible_width(line) for line in plain_lines] == [width] * 7
            assert [_T.visible_width(line) for line in styled_lines] == [width] * 7
            assert tuple(rs._strip_ansi(line) for line in styled_lines) == plain_lines

            # Full run_id is NEVER truncated at any supported width
            assert f" {run_id} " in plain_lines[0]

            if not use_unicode:
                for line in styled_lines:
                    assert not [c for c in line if ord(c) >= 128]


def test_option2_title_row_and_divider_and_resolution(tmp_path: Path) -> None:
    """Option 2 renders 7 lines with truncated title + divider when title is present, 5 lines when omitted."""
    plan = tmp_path / "20261121-statv2-01-91fig-cok22-statusbar.ipd.md"
    plan.write_text(
        "# IPD: Implement responsive Option 2 statusbar\n\nBody text.\n",
        encoding="utf-8",
    )

    assert (
        _sl.resolve_artifact_title({"file": str(plan)})
        == "Implement responsive Option 2 statusbar"
    )
    assert (
        _sl.resolve_artifact_title({"title": "Explicit Title", "file": str(plan)})
        == "Explicit Title"
    )
    assert _sl.resolve_artifact_title({"slug": "fix-tab-glyphs"}) == "Fix tab glyphs"

    lines_with = rs.format_statusline_lines(
        now_ts=1700000000.0,
        run_start_ts=1699999000.0,
        item_start_ts=1699999900.0,
        last_act_ts=1699999990.0,
        current_idx=1,
        total_items=3,
        setid="statv2",
        id6="91fig-cok22",
        pal=rs.Palette(False, use_unicode=True),
        width=90,
        artifact_title="A" * 120,
    )
    assert len(lines_with) == 7
    assert lines_with[1].startswith("│ A")
    assert "…" in lines_with[1]
    assert lines_with[2].startswith("├") and lines_with[2].endswith("┤")
    assert "┬" in lines_with[2]
    assert "┬" not in lines_with[0]

    lines_without = rs.format_statusline_lines(
        now_ts=1700000000.0,
        run_start_ts=1699999000.0,
        item_start_ts=1699999900.0,
        last_act_ts=1699999990.0,
        current_idx=1,
        total_items=3,
        setid="statv2",
        id6="91fig-cok22",
        pal=rs.Palette(False, use_unicode=True),
        width=90,
        artifact_title=None,
    )
    assert len(lines_without) == 5
    assert "┬" in lines_without[0]


def test_setid_and_id6_have_identical_styling_and_review_glyph() -> None:
    """set: <setid> and id6: <id6> share identical label and value SGR styling, and review uses 🆁."""
    lines = rs.format_statusline_lines(
        now_ts=1700000000.0,
        run_start_ts=1699999000.0,
        item_start_ts=1699999900.0,
        last_act_ts=1699999990.0,
        current_idx=2,
        total_items=5,
        setid="iosmvn",
        id6="91fig-cok22",
        action="review",
        artifact_kind="ipd",
        pal=rs.Palette(True, use_unicode=True),
        width=140,
    )
    row1 = lines[1]
    assert "\033[38;5;110mset: \033[1;38;5;229miosmvn\033[0m" in row1
    assert "\033[38;5;110mid6: \033[1;38;5;229m91fig-cok22\033[0m" in row1
    assert "🆁Review" in rs._strip_ansi(row1)


def test_questions_pill_matches_cwd_pill_style_without_run_id() -> None:
    """Bottom-right questions pill uses slate bg 67 like CWD pill and omits run_id."""
    run_id = "run-20261121T194011Z-882104"
    lines = rs.format_statusline_lines(
        now_ts=1700000000.0,
        run_start_ts=1699999000.0,
        item_start_ts=1699999900.0,
        last_act_ts=1699999990.0,
        current_idx=1,
        total_items=2,
        setid="iosmvn",
        id6="91fig-cok22",
        cwd="~/repos/example-repo",
        run_id=run_id,
        parked_questions=1,
        stop_level=1,
        pal=rs.Palette(True, use_unicode=True),
        width=140,
    )
    top_c, bot_c = lines[0], lines[-1]
    assert "\033[48;5;67m" in top_c
    assert "\033[48;5;67m" in bot_c
    bot_p = rs._strip_ansi(bot_c)
    assert " ? 1 question · aw runs answer " in bot_p
    assert run_id not in bot_p
    assert run_id in rs._strip_ansi(top_c)
    assert " ⏹ STOP: finish current " in bot_p


def test_agy_quota_model_filtering_burnout_and_narrow_stacking() -> None:
    """agy quota displays only the active model's pool, flags burnout with bold-red !!, and stacks when narrow."""
    quota = _sample_quota(gem_burn=False, tp_burn=True)

    # 1. Gemini model -> Gemini pool (58% / 74%), no burnout
    gem_lines = rs.format_statusline_lines(
        now_ts=1700000000.0,
        run_start_ts=1699999000.0,
        item_start_ts=1699999900.0,
        last_act_ts=1699999990.0,
        current_idx=2,
        total_items=5,
        setid="iosmvn",
        id6="91fig-cok22",
        runner="agy",
        model="gemini-3-pro",
        pal=rs.Palette(True, use_unicode=True),
        width=144,
        agy_quota=quota,
    )
    gem_plain = "\n".join(rs._strip_ansi(line) for line in gem_lines)
    assert "Gem:" in gem_plain
    assert "58%" in gem_plain and "74%" in gem_plain
    assert "22%" not in gem_plain
    assert "Gemini quota OK" in gem_plain
    assert "!!" not in gem_plain

    # 2. Claude Opus model -> 3P pool (22%!! / 65%) with bold-red !! burnout alert
    opus_lines = rs.format_statusline_lines(
        now_ts=1700000000.0,
        run_start_ts=1699999000.0,
        item_start_ts=1699999900.0,
        last_act_ts=1699999990.0,
        current_idx=2,
        total_items=5,
        setid="iosmvn",
        id6="91fig-cok22",
        runner="agy",
        model="claude-opus-4-6",
        pal=rs.Palette(True, use_unicode=True),
        width=144,
        agy_quota=quota,
    )
    opus_plain = "\n".join(rs._strip_ansi(line) for line in opus_lines)
    assert "Opus:" in opus_plain
    assert "22%!!" in opus_plain and "65%" in opus_plain
    assert "58%" not in opus_plain
    assert "!! 5h out ~40m00s" in opus_plain
    assert "(1h18m short)" in opus_plain
    assert "\033[1;31m!!" in opus_lines[2]

    # 3. GPT model -> 3P pool labeled GPT:
    gpt_lines = rs.format_statusline_lines(
        now_ts=1700000000.0,
        run_start_ts=1699999000.0,
        item_start_ts=1699999900.0,
        last_act_ts=1699999990.0,
        current_idx=2,
        total_items=5,
        setid="iosmvn",
        id6="91fig-cok22",
        runner="agy",
        model="gpt-5.3-codex",
        pal=rs.Palette(False, use_unicode=True),
        width=144,
        agy_quota=quota,
    )
    assert "GPT:" in "\n".join(gpt_lines)

    # 4. Narrow width stacks 5h on Row 2 and wk on Row 3
    narrow_lines = rs.format_statusline_lines(
        now_ts=1700000000.0,
        run_start_ts=1699999000.0,
        item_start_ts=1699999900.0,
        last_act_ts=1699999990.0,
        current_idx=2,
        total_items=5,
        setid="iosmvn",
        id6="91fig-cok22",
        runner="agy",
        model="claude-opus-4-6",
        pal=rs.Palette(False, use_unicode=True),
        width=76,
        agy_quota=quota,
    )
    assert "5h " in narrow_lines[2]
    assert "wk " in narrow_lines[3]
    assert [_T.visible_width(line) for line in narrow_lines] == [76] * 5


def test_weekly_burnout_formats_days_and_time_left_on_table() -> None:
    """Multi-day burnout ETAs render with days+hours and show how far short of reset quota runs out."""
    # Weekly reset in 5d14h (482400s); burns out in 79h39m (286740s = 3d7h39m) -> 2d6h short (195660s).
    quota = _aq.AgyQuotaSnapshot(
        gemini_5h=_aq.QuotaBucket(
            reset_in_s=6900,
            remaining_pct=90,
            will_burn_out=False,
            zero_in_s=None,
        ),
        gemini_weekly=_aq.QuotaBucket(
            reset_in_s=5 * 86400 + 14 * 3600,
            remaining_pct=63,
            will_burn_out=True,
            zero_in_s=79 * 3600 + 39 * 60,
        ),
        tp_5h=None,
        tp_weekly=None,
    )
    lines = rs.format_statusline_lines(
        now_ts=1700000000.0,
        run_start_ts=1699999000.0,
        item_start_ts=1699999900.0,
        last_act_ts=1699999990.0,
        current_idx=1,
        total_items=10,
        setid="bugs-audit",
        id6="2nm0pq",
        runner="agy",
        model="gemini-4-neon",
        pal=rs.Palette(False, use_unicode=True),
        width=150,
        agy_quota=quota,
    )
    plain = "\n".join(lines)
    assert "!! wk out ~3d7h (2d6h short)" in plain
    assert "79h" not in plain
    assert [_T.visible_width(line) for line in lines] == [150] * 5

    # When both 5h and weekly burn out simultaneously, compact fallback keeps both inside the column width.
    both_burn = _aq.AgyQuotaSnapshot(
        gemini_5h=_aq.QuotaBucket(
            reset_in_s=6900,
            remaining_pct=20,
            will_burn_out=True,
            zero_in_s=2400,
        ),
        gemini_weekly=_aq.QuotaBucket(
            reset_in_s=5 * 86400 + 14 * 3600,
            remaining_pct=40,
            will_burn_out=True,
            zero_in_s=3 * 86400 + 7 * 3600,
        ),
        tp_5h=None,
        tp_weekly=None,
    )
    both_lines = rs.format_statusline_lines(
        now_ts=1700000000.0,
        run_start_ts=1699999000.0,
        item_start_ts=1699999900.0,
        last_act_ts=1699999990.0,
        current_idx=1,
        total_items=10,
        setid="bugs-audit",
        id6="2nm0pq",
        runner="agy",
        model="gemini-4-neon",
        pal=rs.Palette(False, use_unicode=True),
        width=150,
        agy_quota=both_burn,
    )
    both_plain = "\n".join(both_lines)
    assert "!! 5h out ~40m00s" in both_plain
    assert "!! wk out ~3d7h" in both_plain
    assert [_T.visible_width(line) for line in both_lines] == [150] * 5


def test_agy_quota_file_loader_and_burnout_forecast(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """load_agy_quota_snapshot reads real agy-quota local cache + history and computes burnout accurately."""
    import datetime as dt

    now = time.time()
    cache_file = tmp_path / "antigravity_quota.json"
    hist_file = tmp_path / "quota_history.json"

    def _iso(ts: float) -> str:
        return (
            dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc)
            .isoformat()
            .replace("+00:00", "Z")
        )

    cache_payload = {
        "quota_updated_at": now - 5,
        "quota": {
            "gemini-5h": {
                "remaining_fraction": 0.80,
                "reset_time": _iso(now + 7200),
            },
            "gemini-weekly": {
                "remaining_fraction": 0.90,
                "reset_time": _iso(now + 400000),
            },
            "3p-5h": {
                "remaining_fraction": 0.25,
                "reset_time": _iso(now + 10800),
            },
            "3p-weekly": {
                "remaining_fraction": 0.70,
                "reset_time": _iso(now + 400000),
            },
        },
    }
    # Steep burn on 3p-5h: 75% -> 50% -> 25% over 40 minutes -> zeros in ~20 min (< 3h reset)
    # Mild burn on gemini-5h: 82% -> 81% -> 80% over 40 minutes -> will NOT burn out before 2h reset
    hist_payload = {
        "samples": [
            {
                "ts": now - 2400,
                "buckets": {
                    "gemini-5h": {"remaining_fraction": 0.82},
                    "3p-5h": {"remaining_fraction": 0.75},
                },
            },
            {
                "ts": now - 1200,
                "buckets": {
                    "gemini-5h": {"remaining_fraction": 0.81},
                    "3p-5h": {"remaining_fraction": 0.50},
                },
            },
            {
                "ts": now - 10,
                "buckets": {
                    "gemini-5h": {"remaining_fraction": 0.80},
                    "3p-5h": {"remaining_fraction": 0.25},
                },
            },
        ]
    }
    cache_file.write_text(json.dumps(cache_payload), encoding="utf-8")
    hist_file.write_text(json.dumps(hist_payload), encoding="utf-8")

    monkeypatch.setenv("AGY_QUOTA_FILE", str(cache_file))
    _aq.clear_quota_cache()
    snap = _aq.load_agy_quota_snapshot(
        now_ts=now, history_path=hist_file, ttl_seconds=0
    )
    assert snap is not None
    assert snap.gemini_5h is not None
    assert snap.gemini_5h.remaining_pct == 80
    assert snap.gemini_5h.will_burn_out is False
    assert snap.tp_5h is not None
    assert snap.tp_5h.remaining_pct == 25
    assert snap.tp_5h.will_burn_out is True
    assert snap.tp_5h.zero_in_s is not None and snap.tp_5h.zero_in_s < 10800

    # Fail-open on corrupt file
    cache_file.write_text("{not valid json", encoding="utf-8")
    _aq.clear_quota_cache()
    assert (
        _aq.load_agy_quota_snapshot(
            cache_paths=(cache_file,), history_path=hist_file, ttl_seconds=0
        )
        is None
    )


def test_compute_queue_telemetry_from_state() -> None:
    """compute_queue_telemetry derives ETA, avg/it, avg/st, val-err, retries, fix-its, and attempt_no."""
    cur_item = {
        "id6": "item03",
        "action": "execute",
        "status": "running",
        "attempts": [
            {
                "started_at": "2026-11-21T19:00:00Z",
                "ended_at": "2026-11-21T19:05:00Z",
                "disposition": "fail-verify",
                "suite_check": {"passing": False},
                "correction_turns": 1,
            },
            {
                "started_at": "2026-11-21T19:06:00Z",
            },
        ],
    }
    state = {
        "options": {"retry_budget": 3},
        "queue": [
            {
                "id6": "item01",
                "action": "execute",
                "status": "executed",
                "attempts": [
                    {
                        "started_at": "2026-11-21T18:30:00Z",
                        "ended_at": "2026-11-21T18:40:00Z",
                    }
                ],
            },
            {
                "id6": "item02",
                "action": "execute",
                "status": "executed",
                "attempts": [
                    {
                        "started_at": "2026-11-21T18:40:00Z",
                        "ended_at": "2026-11-21T18:50:00Z",
                    },
                    {
                        "started_at": "2026-11-21T18:50:00Z",
                        "ended_at": "2026-11-21T18:55:00Z",
                        "hook_refusal_sendback": ["pre-commit"],
                    },
                ],
            },
            cur_item,
            {"id6": "item04", "action": "execute", "status": "queued", "attempts": []},
        ],
    }
    tel = _sl.compute_queue_telemetry(state, current_item=cur_item)
    # Completed items: item01=600s, item02=900s -> avg_item=750s; remaining=2 -> ETA=1500s
    assert tel["avg_item_seconds"] == pytest.approx(750.0)
    assert tel["eta_seconds"] == pytest.approx(1500.0)
    # Completed attempts: 600, 600, 300, 300 -> avg_step=450s
    assert tel["avg_step_seconds"] == pytest.approx(450.0)
    assert tel["validation_errors"] == 2  # suite_check False + fail-verify
    assert tel["fix_its"] == 2  # 1 correction_turn + 1 hook_refusal_sendback
    assert tel["retries"] == 4  # 2 extra attempts + 2 fix-its
    assert tel["attempt_no"] == 2
    assert tel["retry_budget"] == 3


def test_compute_queue_telemetry_excludes_awaiting_human_parks_from_retries() -> None:
    """Question-park resumes (`awaiting-human`) do not inflate retries or try X/Y."""
    resumed_review = {
        "id6": "rnh8y4",
        "action": "review",
        "status": "running",
        "attempts": [
            {
                "started_at": "2026-11-28T16:17:00Z",
                "ended_at": "2026-11-28T16:23:00Z",
                "disposition": "awaiting-human",
            },
            {
                "started_at": "2026-11-28T16:50:00Z",
                "ended_at": "2026-11-28T16:55:00Z",
                "disposition": "awaiting-human",
            },
            {
                "started_at": "2026-11-28T17:01:00Z",
            },
        ],
    }
    completed_review = {
        "id6": "oef89t",
        "action": "review",
        "status": "reviewed",
        "attempts": [
            {
                "started_at": "2026-11-28T16:01:00Z",
                "ended_at": "2026-11-28T16:16:00Z",
                "disposition": "awaiting-human",
            },
            {
                "started_at": "2026-11-28T16:40:00Z",
                "ended_at": "2026-11-28T16:45:00Z",
                "disposition": "awaiting-human",
            },
            {
                "started_at": "2026-11-28T16:58:00Z",
                "ended_at": "2026-11-28T17:01:00Z",
                "disposition": "reviewed",
            },
        ],
    }
    requeued_from_q = {
        "id6": "y06otn",
        "action": "review",
        "status": "queued",
        "requeue_from_status": "awaiting-human",
        "attempts": [],
    }
    state = {
        "options": {"retry_budget": 2},
        "queue": [completed_review, resumed_review, requeued_from_q],
    }
    tel = _sl.compute_queue_telemetry(state, current_item=resumed_review)
    assert tel["retries"] == 0
    assert tel["attempt_no"] == 1
    assert tel["retry_budget"] == 2

    # A real failure attempt alongside a question park still counts the real retry.
    mixed_item = {
        "id6": "mix123",
        "action": "execute",
        "status": "running",
        "attempts": [
            {
                "started_at": "2026-11-28T16:00:00Z",
                "ended_at": "2026-11-28T16:05:00Z",
                "disposition": "fail-verify",
            },
            {
                "started_at": "2026-11-28T16:06:00Z",
                "ended_at": "2026-11-28T16:09:00Z",
                "disposition": "awaiting-human",
            },
            {
                "started_at": "2026-11-28T16:15:00Z",
            },
        ],
    }
    mixed_tel = _sl.compute_queue_telemetry(
        {"options": {"retry_budget": 2}, "queue": [mixed_item]},
        current_item=mixed_item,
    )
    assert mixed_tel["retries"] == 1
    assert mixed_tel["attempt_no"] == 2


def test_statusline_dynamic_height_tty_redraw_clear_and_write_event() -> None:
    """Statusline tracks dynamic box height (7 lines with title, 5 without) in cursor-up escapes."""
    tty = _FakeTTY()
    sl = rs.Statusline(
        rs.Palette(False, use_unicode=True),
        tty,
        setid="statv2",
        id6="91fig-cok22",
        artifact_title="Ship responsive Option 2 statusbar",
        width=120,
    )
    # First draw: 7 lines
    sl.redraw()
    assert sl._drawn_lines == 7
    assert "\033[6A" not in tty.getvalue()

    # Second draw: moves up 6 lines
    pos = len(tty.getvalue())
    sl.redraw()
    assert "\033[6A" in tty.getvalue()[pos:]

    # write_event wipes 7 lines (6A), writes event, redraws 7 lines
    pos = len(tty.getvalue())
    sl.write_event("event-above-7line-box")
    delta = tty.getvalue()[pos:]
    assert "\033[6A" in delta
    assert "event-above-7line-box\n" in delta
    assert sl._drawn_lines == 7

    # Shrink to 5 lines (clearing title): moves up 6, writes 5, clears 2 extra lines, backs up 2
    sl.artifact_title = None
    pos = len(tty.getvalue())
    sl.redraw()
    delta = tty.getvalue()[pos:]
    assert "\033[6A" in delta
    assert "\033[2A" in delta
    assert sl._drawn_lines == 5

    # Clear now uses 4A (for 5 lines)
    pos = len(tty.getvalue())
    sl.clear()
    assert "\033[4A" in tty.getvalue()[pos:]
    assert sl._drawn_lines == 0
    assert not sl._has_drawn


def test_integrating_activity_shows_double_arrow_across_widths_and_under_integration_lock() -> (
    None
):
    """Both wide and narrow statusbars render '⇄Integrating' during integrating, and integrate_under_repository_lock switches the live Statusline."""
    from agent_workflows import runner_shared

    now = time.time()
    for runner in ("agy", "opencode"):
        for w in (140, 110, 90, 70):
            lines = rs.format_statusline_lines(
                now_ts=now,
                run_start_ts=now - 60,
                item_start_ts=now - 15,
                last_act_ts=now - 1,
                current_idx=1,
                total_items=3,
                setid="statv2",
                id6="91fig-cok22",
                pal=rs.Palette(False, use_unicode=True),
                action="execute",
                artifact_kind="ipd",
                activity="integrating",
                runner=runner,
                model="claude-sonnet-4-6",
                width=w,
            )
            joined = "\n".join(lines)
            assert (
                "⇄Integrating" in joined
            ), f"missing ⇄Integrating for runner={runner} at width={w}:\n{joined}"

    tty = _FakeTTY()
    sl = rs.Statusline(
        rs.Palette(False, use_unicode=True),
        tty,
        interval=0.0,
        setid="statv2",
        id6="91fig-cok22",
        action="execute",
        activity="executing",
        width=120,
    )
    observed_activities: list[str | None] = []
    with sl:
        item_dict: dict[str, Any] = {"id6": "91fig-cok22"}
        ok, _msg, _kind = runner_shared.integrate_under_repository_lock(
            Path("/tmp/demo"),
            item_dict,
            None,
            state={"options": {"allow_concurrent_driver": "test"}},
            holder_label="test",
            integrate=lambda _it, _h: (
                observed_activities.append(sl.activity) is None,
                "ok",
                "",
            ),
        )
        assert ok is True
        observed_activities.append(sl.activity)
    assert observed_activities == ["integrating", "executing"]
    assert "⇄Integrating" in tty.getvalue()


def test_tg3v86_seed_from_state_dep_blocked_tally_full_labels_and_unified_oc_col5() -> (
    None
):
    """66zir-fes16: StreamTracker seeds persisted usage on restart, $/item divides by attempted items, dep-blocked is separated, and OC col 5 uses compact Tok:/Spend:."""
    state: dict[str, Any] = {
        "run_id": "run-20261123T035302Z-2681364",
        "repo": "/tmp/demo",
        "options": {"model": "claude-opus-5.5", "variant": "high"},
        "queue": [
            {
                "id6": "ok0001",
                "setid": "metastore",
                "action": "execute",
                "kind": "child",
                "status": "executed",
                "attempts": [
                    {
                        "cost": 50.0,
                        "tokens": {"input": 1000, "output": 20000, "cache": 10000000},
                    }
                ],
            },
            {
                "id6": "ok0002",
                "setid": "metastore",
                "action": "execute",
                "kind": "child",
                "status": "executed",
                "attempts": [
                    {
                        "cost": 70.0,
                        "tokens": {"input": 2000, "output": 30000, "cache": 20000000},
                    }
                ],
            },
            {
                "id6": "fv0001",
                "setid": "metastore",
                "action": "execute",
                "kind": "child",
                "status": "fail-verify",
                "attempts": [
                    {
                        "cost": 10.0,
                        "tokens": {"input": 500, "output": 5000, "cache": 1000000},
                    }
                ],
            },
            *[
                {
                    "id6": f"dp{i:04d}",
                    "setid": "metastore",
                    "action": "execute",
                    "kind": "child",
                    "status": "fail-depend",
                    "attempts": [],
                }
                for i in range(1, 11)
            ],
            {
                "id6": "cur001",
                "setid": "metastore",
                "action": "execute",
                "kind": "child",
                "status": "running",
                "attempts": [],
            },
        ],
    }

    tracker = rs.StreamTracker()
    tracker.seed_from_state(state)
    assert tracker.cost == pytest.approx(130.0)
    assert tracker.input_tokens == 3500
    assert tracker.output_tokens == 55000
    assert tracker.cache_tokens == 31000000

    tracker.update(inp=100, out=5000, cache=1000000, cost=10.0)
    assert tracker.cost == pytest.approx(140.0)

    passed, failed, dep_blocked, skipped = rs.compute_queue_tally_detailed(
        state["queue"], in_flight_id6="cur001"
    )
    assert (passed, failed, dep_blocked, skipped) == (2, 1, 10, 0)

    tel = _sl.compute_queue_telemetry(state, current_item=state["queue"][-1])
    assert tel["attempted_items"] == 4

    tty = _FakeTTY()
    sl = rs.Statusline(
        rs.Palette(False, use_unicode=True),
        tty,
        tracker=tracker,
        interval=0.0,
        current_idx=13,
        total_items=14,
        setid="metastore",
        id6="cur001",
        action="execute",
        artifact_kind="child",
        activity="executing",
        runner="opencode",
        model="claude-opus-5.5",
        variant="high",
        state=state,
        item=state["queue"][-1],
        width=160,
    )
    rendered = sl.render_line()
    assert "[✓ 2 ok · ✗ 1 fail · ⊘ 10 dep]" in rendered
    assert "▶Executing" in rendered
    assert "IPD" in rendered and "Child" not in rendered
    assert "Tok:32.1m (in:3.6k out:60k c:32m)" in rendered
    assert "Spend:$140.00 ($35.00/item)" in rendered

    _c_asc, p_asc = rs.format_tally_badge(
        2, 1, dep_blocked=10, use_unicode=False, color=False
    )
    assert p_asc == "[2 ok, 1 fail, 10 dep]"


def test_eta_tracks_active_last_item_even_with_provisional_status() -> None:
    """Active last item with provisional status (e.g. fail-gate before integration) keeps ETA live."""
    last_item = {
        "id6": "82joc-sax58",
        "action": "execute",
        "status": "fail-gate",
        "attempts": [
            {
                "started_at": "2026-11-24T19:47:49Z",
                "ended_at": "2026-11-24T19:56:47Z",
            }
        ],
    }
    state = {
        "options": {"retry_budget": 2},
        "queue": [
            {
                "id6": "prev01",
                "action": "execute",
                "status": "executed",
                "attempts": [
                    {
                        "started_at": "2026-11-24T18:00:00Z",
                        "ended_at": "2026-11-24T18:20:00Z",  # 1200s
                    }
                ],
            },
            last_item,
        ],
    }
    # Elapsed 600s out of 1200s average -> 600s remaining (~10m00s), never None / --:--.
    tel = _sl.compute_queue_telemetry(
        state, current_item=last_item, item_elapsed_seconds=600.0
    )
    assert tel["avg_item_seconds"] == pytest.approx(1200.0)
    assert tel["eta_seconds"] == pytest.approx(600.0)

    # Past average duration on final item -> eta_seconds == 0.0 -> renders "<1m", not "--:--".
    tel_over = _sl.compute_queue_telemetry(
        state, current_item=last_item, item_elapsed_seconds=1500.0
    )
    assert tel_over["eta_seconds"] == pytest.approx(0.0)
    lines_over = rs.format_statusline_lines(
        now_ts=1700000000.0,
        run_start_ts=1700000000.0 - 2700.0,
        item_start_ts=1700000000.0 - 1500.0,
        last_act_ts=1700000000.0,
        current_idx=1,
        total_items=2,
        setid="metastore",
        id6="82joc-sax58",
        pal=rs.Palette(False, use_unicode=True),
        eta_seconds=tel_over["eta_seconds"],
        width=160,
    )
    assert "ETA:    <1m" in lines_over[3]
    assert "Timeout:none" in lines_over[1]
    assert " out " not in lines_over[2]

    # Before any item has completed, ETA remains "--:--".
    empty_state = {"queue": [last_item]}
    tel_none = _sl.compute_queue_telemetry(
        empty_state, current_item=last_item, item_elapsed_seconds=30.0
    )
    assert tel_none["eta_seconds"] is None
    lines_none = rs.format_statusline_lines(
        now_ts=1700000000.0,
        run_start_ts=1700000000.0 - 30.0,
        item_start_ts=1700000000.0 - 30.0,
        last_act_ts=1700000000.0,
        current_idx=0,
        total_items=1,
        setid="metastore",
        id6="82joc-sax58",
        pal=rs.Palette(False, use_unicode=True),
        eta_seconds=tel_none["eta_seconds"],
        width=160,
    )
    assert "ETA:    --:--" in lines_none[3]


def test_avg_item_and_eta_include_post_turn_validation_and_integration_wall_clock() -> (
    None
):
    """Avg/it and ETA track full end-to-end item duration (completed_at or session wall-clock), while Avg/st stays turn duration."""
    cur_item = {
        "id6": "lv41re",
        "action": "execute",
        "status": "running",
        "attempts": [],
    }

    # Case 1: completed_at stamped after post-turn validation/integration (e.g. 5m47s turn + 4m25s validation = 10m12s/item)
    state_with_completed = {
        "queue": [
            {
                "id6": f"done0{i}",
                "action": "execute",
                "status": "executed",
                "attempts": [
                    {
                        "started_at": "2026-11-25T04:54:00Z",
                        "ended_at": "2026-11-25T04:59:47Z",  # 347s LLM turn
                        "completed_at": "2026-11-25T05:04:12Z",  # 612s full end-to-end
                    }
                ],
            }
            for i in range(1, 4)
        ]
        + [
            cur_item,
            {"id6": "rem001", "action": "execute", "status": "queued", "attempts": []},
            {"id6": "rem002", "action": "execute", "status": "queued", "attempts": []},
        ]
    }
    tel_explicit = _sl.compute_queue_telemetry(
        state_with_completed,
        current_item=cur_item,
        item_elapsed_seconds=487.0,  # 8m07s into lv41re
    )
    assert tel_explicit["avg_item_seconds"] == pytest.approx(612.0)  # 10m12s/it
    assert tel_explicit["avg_step_seconds"] == pytest.approx(347.0)  # 5m47s/st
    # ETA = 2 * 612 + (612 - 487) = 1349s (~22m29s), not 2 * 347 + 0 = 694s (~11m34s)
    assert tel_explicit["eta_seconds"] == pytest.approx(1349.0)

    # Case 2: legacy state without completed_at falls back to session wall-clock (Elapsed - Current) / completed_count
    state_legacy = {
        "queue": [
            {
                "id6": f"done0{i}",
                "action": "execute",
                "status": "executed",
                "attempts": [
                    {
                        "started_at": "2026-11-25T04:54:00Z",
                        "ended_at": "2026-11-25T04:59:47Z",  # 347s LLM turn only
                    }
                ],
            }
            for i in range(1, 4)
        ]
        + [
            cur_item,
            {"id6": "rem001", "action": "execute", "status": "queued", "attempts": []},
            {"id6": "rem002", "action": "execute", "status": "queued", "attempts": []},
        ]
    }
    tel_fallback = _sl.compute_queue_telemetry(
        state_legacy,
        current_item=cur_item,
        run_start_ts=1000.0,
        now_ts=1000.0 + 2323.0,  # 38m43s elapsed
        item_elapsed_seconds=487.0,  # 8m07s current
    )
    # (2323 - 487) / 3 = 612s/it (10m12s/it)
    assert tel_fallback["avg_item_seconds"] == pytest.approx(612.0)
    assert tel_fallback["avg_step_seconds"] == pytest.approx(347.0)
    assert tel_fallback["eta_seconds"] == pytest.approx(1349.0)


def test_phase_timeout_and_source_tags_during_integration_and_suite_check() -> None:
    """Phase timeouts render real limits during integration/suite checks and ignore background threads."""
    import threading

    class FakeTurnWatchdog:
        timeout = 1800.0

        def remaining(self) -> float:
            return 1750.0

    assert rs.format_progress_source_tag(None) == "    "
    assert rs.format_progress_source_tag("stdout") == "out "
    assert rs.format_progress_source_tag("lock") == "lock"
    assert rs.format_progress_source_tag("test") == "test"
    assert rs.format_progress_source_tag("int") == "int "

    tty = _FakeTTY()
    sl = rs.Statusline(
        rs.Palette(False, use_unicode=True),
        tty,
        interval=0.0,
        current_idx=1,
        total_items=2,
        setid="metastore",
        id6="82joc-sax58",
        action="execute",
        artifact_kind="child",
        runner="opencode",
        model="claude-opus-5.5",
        width=160,
    )
    with sl:
        # Detached state: Timeout:none and no misleading "out" tag.
        detached = sl.render_line()
        assert "Timeout:none" in detached
        assert " out " not in detached

        # Integration lock wait attaches real lock timeout and "lock" progress source.
        with rs.temporary_active_activity(
            "integrating", timeout=1800.0, progress_source="lock"
        ):
            lock_rendered = sl.render_line()
            assert "Integrating" in lock_rendered
            assert "/30:00" in lock_rendered
            assert " lock" in lock_rendered

            # Nested integration body clears lock timeout -> "int", then suite check attaches 20:00 + "test".
            with rs.temporary_active_activity(
                "integrating", timeout=None, progress_source="int"
            ):
                int_rendered = sl.render_line()
                assert "Timeout:none" in int_rendered
                assert " int " in int_rendered

                with rs.temporary_active_timeout(1200.0, progress_source="test"):
                    suite_rendered = sl.render_line()
                    assert "/20:00" in suite_rendered
                    assert " test" in suite_rendered

        # Restored to detached state after exiting integration scopes.
        assert "Timeout:none" in sl.render_line()

        # Background thread (e.g. suite-baseline) must never clobber an active turn watchdog.
        turn_wd = FakeTurnWatchdog()
        sl.attach_turn(watchdog=turn_wd, activity="executing")
        bg_err: list[BaseException] = []

        def _bg_suite() -> None:
            try:
                with rs.temporary_active_timeout(600.0, progress_source="test"):
                    assert sl.watchdog is turn_wd
                    assert sl.progress_source == "stdout"
            except BaseException as exc:
                bg_err.append(exc)

        t = threading.Thread(target=_bg_suite)
        t.start()
        t.join(timeout=5.0)
        assert not bg_err, bg_err
        assert sl.watchdog is turn_wd
        assert sl.progress_source == "stdout"
        sl.detach_turn()


def test_companion_backlog_description_and_artifact_kind_render_in_statusline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Companion-repo logical paths resolve description and backlog kind never renders 'None'."""
    from agent_workflows import project_context

    target_repo = tmp_path / "polyopen"
    target_repo.mkdir()
    comp_records = tmp_path / "polyopen.aw" / "records"
    backlog_file = (
        comp_records
        / "backlog"
        / "open"
        / "20261125-hxile6-01-hxile6-detect-truncated-zst-streams.backlog.md"
    )
    backlog_file.parent.mkdir(parents=True)
    backlog_file.write_text(
        "# Backlog: Detect truncated .zst streams instead of returning silent EOF in PolyReader\n\n"
        "- Id: hxile6\n- Status: open\n",
        encoding="utf-8",
    )

    # Also test a Spec file and a moved plan under plans/executed/.
    spec_file = (
        comp_records / "specs" / "to-review" / "20261125-sp0001-01-sp0001-demo.spec.md"
    )
    spec_file.parent.mkdir(parents=True)
    spec_file.write_text(
        "# Spec: Streaming frame integrity\n\n- Id: sp0001\n", encoding="utf-8"
    )

    moved_plan = (
        comp_records / "plans" / "executed" / "20261125-demo-01-pl0001-done.ipd.md"
    )
    moved_plan.parent.mkdir(parents=True)
    moved_plan.write_text(
        "# IPD: Completed companion plan\n\n- Id: pl0001\n", encoding="utf-8"
    )

    monkeypatch.setattr(
        project_context,
        "project_records_dir",
        lambda repo: comp_records
        if Path(repo) == target_repo
        else Path(repo) / ".aw" / "records",
    )

    backlog_item = {
        "id6": "hxile6",
        "setid": "hxile6",
        "artifact_type": "backlog",
        "kind": None,
        "action": "plan",
        "status": "running",
        "configured_file": ".aw/records/backlog/open/20261125-hxile6-01-hxile6-detect-truncated-zst-streams.backlog.md",
    }
    assert (
        _sl.resolve_artifact_title(backlog_item, repo=target_repo)
        == "Detect truncated .zst streams instead of returning silent EOF in PolyReader"
    )
    assert (
        _sl.resolve_artifact_title(
            {
                "configured_file": ".aw/records/specs/to-review/20261125-sp0001-01-sp0001-demo.spec.md"
            },
            repo=target_repo,
        )
        == "Streaming frame integrity"
    )
    assert (
        _sl.resolve_artifact_title(
            {
                "configured_file": ".aw/records/plans/pending/20261125-demo-01-pl0001-done.ipd.md"
            },
            repo=target_repo,
        )
        == "Completed companion plan"
    )

    assert rs.statusline_artifact_kind_for_item(backlog_item) == "backlog"
    assert (
        rs.statusline_artifact_kind_for_item({"artifact_type": "spec", "kind": None})
        == "spec"
    )
    assert (
        rs.statusline_artifact_kind_for_item(
            {"kind": None, "configured_file": "x.backlog.md"}
        )
        == "backlog"
    )
    assert rs.format_artifact_kind_label("None") == "IPD"
    assert rs.format_artifact_kind_label("backlog") == "Backlog"

    state = {
        "repo": str(target_repo),
        "run_id": "run-20261126T011527Z-2737767",
        "queue": [backlog_item],
        "options": {"output_mode": "clean", "model": "Gemini 4 Neon (High)"},
    }

    class _Tty(io.StringIO):
        def isatty(self) -> bool:
            return True

    monkeypatch.setattr(rs, "_live_terminal_width", lambda _stream: 160)
    tty = _Tty()
    with rs.item_statusline(
        None,
        state,
        backlog_item,
        pal=rs.Palette(False, use_unicode=True),
        runner="agy",
        stream=tty,
    ) as sl:
        rendered = sl.render_line()
        lines = rendered.splitlines()
        assert len(lines) == 7
        assert (
            "Detect truncated .zst streams instead of returning silent EOF in PolyReader"
            in lines[1]
        )
        assert "Backlog" in rendered
        assert "None" not in rendered


def test_statusline_validating_activity_uses_microscope_and_aligns() -> None:
    """Validation turns and suite checks render 🔬Validating with exact 2-column width accounting."""
    from agent_workflows import lifecycle_style as _LS
    from agent_workflows import term as _T

    pal_unicode_plain = rs.Palette(False, use_unicode=True)
    pal_unicode_color = rs.Palette(True, use_unicode=True)
    pal_ascii = rs.Palette(False, use_unicode=False)

    cell_plain, w_plain = rs.format_activity_cell(_LS.VERIFYING, pal_unicode_plain)
    cell_color, w_color = rs.format_activity_cell(_LS.VERIFYING, pal_unicode_color)
    cell_ascii, w_ascii = rs.format_activity_cell(_LS.VERIFYING, pal_ascii)

    assert cell_plain == "\U0001f52cValidating"
    assert w_plain == 12  # 🔬 (2 cols) + Validating (10 cols)
    assert w_color == w_plain
    assert rs._strip_ansi(cell_color) == cell_plain
    assert cell_ascii == "VValidating"
    assert w_ascii == 11

    # Wide-glyph width and truncation invariants in term.py
    assert _T.visible_width("\U0001f52c") == 2
    assert _T.visible_width("\U0001f52cValidating") == 12
    assert _T.truncate_visible("\U0001f52cValidating", 1) == ""
    assert _T.truncate_visible("\U0001f52cValidating", 2) == "\U0001f52c"

    # activity_for_item prioritizes active verifier/validate turn over execute/recovery
    exec_item = {
        "action": "execute",
        "attempts": [{"recovery": True}],
        "verification_status": None,
    }
    assert rs.activity_for_item(exec_item) == _LS.RECOVERING
    assert rs.activity_for_item(exec_item, telemetry_phase="validate") == _LS.VERIFYING
    assert rs.activity_for_item(exec_item, is_verifier=True) == _LS.VERIFYING

    # Live Statusline switches cleanly from Executing to 🔬Validating and preserves rectangular width
    sl = rs.Statusline(
        pal=pal_unicode_plain,
        stream=io.StringIO(),
        interval=0.0,
        current_idx=1,
        total_items=9,
        setid="wave2-diag",
        id6="9e14zx",
        action="execute",
        artifact_kind="ipd",
        activity=_LS.EXECUTING,
        runner="agy",
        model="Gemini 4 Neon (High)",
        width=155,
    )
    with sl:
        exec_lines = sl.render_line().splitlines()
        assert any("▶Executing" in ln for ln in exec_lines)
        assert len({_T.visible_width(ln) for ln in exec_lines}) == 1

        with rs.temporary_active_activity(_LS.VERIFYING, progress_source="test"):
            val_lines = sl.render_line().splitlines()
            assert any("\U0001f52cValidating" in ln for ln in val_lines)
            assert not any("Executing" in ln for ln in val_lines)
            assert len({_T.visible_width(ln) for ln in val_lines}) == 1

        restored = sl.render_line()
        assert "▶Executing" in restored


def test_live_statusline_renders_skipped_count_and_excludes_pre_executed_and_in_flight() -> (
    None
):
    """Live Statusline renders skipped non-executed items while excluding pre-executed and in-flight items."""
    state = {
        "run_id": "run-live-skip",
        "queue": [
            {
                "id6": "pre001",
                "setid": "statuslineskip",
                "action": "skip",
                "initial_status": "executed",
                "status": "executed",
                "attempts": [],
            },
            {
                "id6": "ok0001",
                "setid": "statuslineskip",
                "action": "execute",
                "initial_status": "approved",
                "status": "executed",
                "attempts": [{"n": 1}],
            },
            {
                "id6": "bad001",
                "setid": "statuslineskip",
                "action": "execute",
                "initial_status": "approved",
                "status": "failed",
                "attempts": [{"n": 1}],
            },
            {
                "id6": "dep001",
                "setid": "statuslineskip",
                "action": "execute",
                "initial_status": "approved",
                "status": "fail-depend",
                "attempts": [],
            },
            {
                "id6": "skp001",
                "setid": "statuslineskip",
                "action": "skip",
                "initial_status": "graduated",
                "status": "not-run",
                "attempts": [],
            },
            {
                "id6": "frz001",
                "setid": "statuslineskip",
                "action": "execute",
                "initial_status": "reviewed",
                "status": "reviewed",
                "attempts": [],
            },
            {
                "id6": "cur001",
                "setid": "statuslineskip",
                "action": "execute",
                "initial_status": "approved",
                "status": "running",
                "attempts": [],
            },
        ],
    }

    tty = _FakeTTY()
    sl = rs.Statusline(
        rs.Palette(False, use_unicode=True),
        tty,
        interval=0.0,
        current_idx=4,
        total_items=5,
        setid="statuslineskip",
        id6="cur001",
        action="execute",
        artifact_kind="child",
        activity="executing",
        runner="agy",
        model="Gemini 4",
        state=state,
        item=state["queue"][-1],
        width=160,
    )
    rendered = sl.render_line()
    assert "[✓ 1 ok · ✗ 1 fail · ⊘ 1 dep · ↷ 2 skip]" in rendered, rendered
    assert "3 skip" not in rendered
    assert "2 ok" not in rendered
    assert len({_T.visible_width(ln) for ln in rendered.splitlines()}) == 1

    # Explicit update_tally override with skipped and dep_blocked also renders cleanly.
    sl.update_tally(3, 0, dep_blocked=1, skipped=4)
    updated = sl.render_line()
    assert "[✓ 3 ok · ✗ 0 fail · ⊘ 1 dep · ↷ 4 skip]" in updated, updated
    assert len({_T.visible_width(ln) for ln in updated.splitlines()}) == 1
