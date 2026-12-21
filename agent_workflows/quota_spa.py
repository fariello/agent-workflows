"""Self-contained HTML/JavaScript SPA builder for exploring Antigravity quota usage and predictions.

Generates a single offline-capable HTML file (zero CDN/network dependencies) with
interactive time-series zoom/pan, pooled fixed-effects OLS burn-rate lookback controls
(default 4 hours), time-travel forecast replay, multi-window backtest scoring,
day-of-week/hour heatmaps, agent/model load attribution, AI credits runway, and
searchable sample export.
"""

from __future__ import annotations

import datetime
import html as html_lib
import json
import sqlite3
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from agent_workflows import gemini_quota

DEFAULT_SPA_FILENAME = "agy-quota-explorer.html"
DEFAULT_LOOKBACK_HOURS = 4.0


def _open_db_readonly(db_path: Path) -> sqlite3.Connection:
    uri = f"{db_path.resolve().as_uri()}?mode=ro"
    return sqlite3.connect(uri, uri=True, timeout=5.0)


def _safe_json_for_script(obj: Any) -> str:
    """Serialize JSON safely for inline <script> embedding (prevents </script> and line-sep breaks)."""
    raw = json.dumps(obj, separators=(",", ":"), ensure_ascii=True)
    return (
        raw.replace("</", "<\\/")
        .replace("<!--", "<\\!--")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _compute_bucket_windows(
    bucket_id: str, series: dict[str, list[Any]], now_ts: float
) -> list[dict[str, Any]]:
    """Group a bucket's samples into contiguous quota windows for the explorer and backtester."""
    ts_arr: list[float] = series["ts"]
    rem_arr: list[float] = series["rem"]
    rst_arr: list[float | None] = series["reset_ts"]
    is_rst_arr: list[int] = series["is_reset"]
    burn_arr: list[float | None] = series["burn"]
    n = len(ts_arr)
    if n == 0:
        return []

    segments: list[list[int]] = [[0]]
    for i in range(1, n):
        prev_rst = rst_arr[i - 1]
        cur_rst = rst_arr[i]
        rst_shift = (
            prev_rst is not None
            and cur_rst is not None
            and abs(cur_rst - prev_rst) > 120.0
        )
        jumped = (rem_arr[i] - rem_arr[i - 1]) > 5.0
        if is_rst_arr[i] == 1 or rst_shift or jumped:
            segments.append([i])
        else:
            segments[-1].append(i)

    windows: list[dict[str, Any]] = []
    for seg_idx, indices in enumerate(segments):
        start_i = indices[0]
        end_i = indices[-1]
        rems = [rem_arr[i] for i in indices]
        min_rem = min(rems)
        max_rem = max(rems)
        burned = 0.0
        peak_burn = 0.0
        for pos in range(1, len(indices)):
            i0 = indices[pos - 1]
            i1 = indices[pos]
            d = rem_arr[i0] - rem_arr[i1]
            if d > 0:
                burned += d
            b_val = burn_arr[i1]
            if b_val is not None and b_val > peak_burn:
                peak_burn = float(b_val)
        reset_candidates = [rst_arr[i] for i in indices if rst_arr[i] is not None]
        reset_ts = reset_candidates[-1] if reset_candidates else None
        completed = (seg_idx < len(segments) - 1) or (
            reset_ts is not None and reset_ts < now_ts
        )
        windows.append(
            {
                "bucket": bucket_id,
                "start_idx": start_i,
                "end_idx": end_i,
                "start_ts": ts_arr[start_i],
                "end_ts": ts_arr[end_i],
                "reset_ts": reset_ts,
                "samples": len(indices),
                "max_rem": round(max_rem, 2),
                "min_rem": round(min_rem, 2),
                "burned": round(burned, 2),
                "peak_burn": round(peak_burn, 2),
                "hit_zero": 1 if min_rem <= 0.05 else 0,
                "completed": 1 if completed else 0,
            }
        )
    return windows


def extract_spa_dataset_from_db(
    db_path: Path,
    *,
    days: float | None = None,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Extract a compact, sanitized full-history dataset from quota_history.db."""
    ref = time.time() if now_ts is None else float(now_ts)
    cutoff = 0.0 if days is None else (ref - float(days) * 86_400.0)
    if not db_path.is_file():
        raise FileNotFoundError(f"Quota collector database not found: {db_path}")

    conn = _open_db_readonly(db_path)
    try:
        poll_cols = {
            str(r[1]) for r in conn.execute("PRAGMA table_info(polls)").fetchall()
        }
        has_credits = "remaining_credits" in poll_cols

        totals = conn.execute(
            """
            SELECT COUNT(*),
                   COALESCE(SUM(CASE WHEN ok = 1 THEN 1 ELSE 0 END), 0),
                   MIN(ts_epoch),
                   MAX(ts_epoch)
            FROM polls
            WHERE ts_epoch >= ?
            """,
            (cutoff,),
        ).fetchone()
        total_polls = int(totals[0] or 0) if totals else 0
        ok_polls = int(totals[1] or 0) if totals else 0
        first_ts = float(totals[2]) if totals and totals[2] is not None else None
        last_ts = float(totals[3]) if totals and totals[3] is not None else None

        tier_row = conn.execute(
            """
            SELECT plan_tier FROM polls
            WHERE ok = 1 AND plan_tier IS NOT NULL AND plan_tier != ''
            ORDER BY ts_epoch DESC, poll_id DESC
            LIMIT 1
            """
        ).fetchone()
        plan_tier = (
            gemini_quota.sanitize_text(tier_row[0]) if tier_row else "Google AI Ultra"
        )

        poll_rows = conn.execute(
            """
            SELECT poll_id, ts_epoch, local_dow, local_hour, load_1m,
                   active_agy_headless, active_agy_interactive,
                   active_opencode, active_codex, active_kiro, active_aw_runner,
                   active_models_json
            FROM polls
            WHERE ok = 1 AND ts_epoch >= ?
            ORDER BY ts_epoch ASC, poll_id ASC
            """,
            (cutoff,),
        ).fetchall()

        polls_col: dict[str, list[Any]] = {
            "ts": [],
            "dow": [],
            "hour": [],
            "load": [],
            "agy_h": [],
            "agy_i": [],
            "oc": [],
            "codex": [],
            "kiro": [],
            "aw": [],
            "models": [],
        }
        for row in poll_rows:
            polls_col["ts"].append(round(float(row[1]), 1))
            polls_col["dow"].append(int(row[2] or 0))
            polls_col["hour"].append(int(row[3] or 0))
            polls_col["load"].append(
                round(float(row[4]), 2) if row[4] is not None else None
            )
            polls_col["agy_h"].append(int(row[5] or 0))
            polls_col["agy_i"].append(int(row[6] or 0))
            polls_col["oc"].append(int(row[7] or 0))
            polls_col["codex"].append(int(row[8] or 0))
            polls_col["kiro"].append(int(row[9] or 0))
            polls_col["aw"].append(int(row[10] or 0))
            parsed_models: list[str] = []
            try:
                raw_m = json.loads(row[11] or "[]")
                if isinstance(raw_m, list):
                    parsed_models = [
                        gemini_quota.sanitize_text(m)
                        for m in raw_m
                        if isinstance(m, str) and m.strip()
                    ]
            except ValueError:
                parsed_models = []
            polls_col["models"].append(parsed_models)

        sample_rows = conn.execute(
            """
            SELECT b.bucket_id, p.ts_epoch, b.remaining_pct, b.reset_epoch,
                   b.reset_in_seconds, b.is_reset, b.burn_pct_per_hr,
                   b.window_avg_pct_per_hr, b.agy_quota_forecast_rate_pct_per_hr,
                   b.agy_quota_proj_pct_at_reset, b.agy_quota_eta_zero_epoch
            FROM bucket_samples b
            JOIN polls p ON p.poll_id = b.poll_id
            WHERE p.ok = 1 AND p.ts_epoch >= ?
            ORDER BY b.bucket_id ASC, p.ts_epoch ASC, p.poll_id ASC
            """,
            (cutoff,),
        ).fetchall()

        buckets: dict[str, dict[str, list[Any]]] = {}
        for row in sample_rows:
            bid = gemini_quota.sanitize_text(row[0])
            if not bid:
                continue
            if bid not in buckets:
                buckets[bid] = {
                    "ts": [],
                    "rem": [],
                    "reset_ts": [],
                    "reset_in": [],
                    "is_reset": [],
                    "burn": [],
                    "win_avg": [],
                    "rec_rate": [],
                    "rec_proj": [],
                    "rec_eta": [],
                }
            b = buckets[bid]
            b["ts"].append(round(float(row[1]), 1))
            b["rem"].append(round(float(row[2]), 3))
            b["reset_ts"].append(
                round(float(row[3]), 1) if row[3] is not None else None
            )
            b["reset_in"].append(int(row[4]) if row[4] is not None else None)
            b["is_reset"].append(int(row[5] or 0))
            b["burn"].append(round(float(row[6]), 3) if row[6] is not None else None)
            b["win_avg"].append(round(float(row[7]), 3) if row[7] is not None else None)
            b["rec_rate"].append(
                round(float(row[8]), 3) if row[8] is not None else None
            )
            b["rec_proj"].append(
                round(float(row[9]), 2) if row[9] is not None else None
            )
            b["rec_eta"].append(
                round(float(row[10]), 1) if row[10] is not None else None
            )

        credits_col: dict[str, list[Any]] = {
            "ts": [],
            "rem": [],
            "is_topup": [],
            "delta": [],
            "burn": [],
        }
        if has_credits:
            cr_rows = conn.execute(
                """
                SELECT ts_epoch, remaining_credits, COALESCE(credits_is_topup, 0),
                       credits_delta, credits_burn_per_hr
                FROM polls
                WHERE remaining_credits IS NOT NULL AND ts_epoch >= ?
                ORDER BY ts_epoch ASC, poll_id ASC
                """,
                (cutoff,),
            ).fetchall()
            for r in cr_rows:
                credits_col["ts"].append(round(float(r[0]), 1))
                credits_col["rem"].append(round(float(r[1]), 2))
                credits_col["is_topup"].append(int(r[2] or 0))
                credits_col["delta"].append(
                    round(float(r[3]), 3) if r[3] is not None else None
                )
                credits_col["burn"].append(
                    round(float(r[4]), 3) if r[4] is not None else None
                )

        failed_rows = conn.execute(
            """
            SELECT ts_epoch, source, error_text
            FROM polls
            WHERE ok = 0 AND ts_epoch >= ?
            ORDER BY ts_epoch DESC, poll_id DESC
            LIMIT 50
            """,
            (cutoff,),
        ).fetchall()
        failed_recent = [
            {
                "ts": round(float(r[0]), 1),
                "source": gemini_quota.sanitize_text(r[1] or ""),
                "error": gemini_quota.sanitize_text(r[2] or ""),
            }
            for r in failed_rows
        ]
    finally:
        conn.close()

    windows: list[dict[str, Any]] = []
    for bid in sorted(buckets.keys()):
        windows.extend(_compute_bucket_windows(bid, buckets[bid], ref))
    windows.sort(key=lambda w: float(w["start_ts"]), reverse=True)

    return {
        "meta": {
            "generated_at": datetime.datetime.fromtimestamp(
                ref, tz=datetime.timezone.utc
            ).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "now_ts": round(ref, 1),
            "source_name": gemini_quota.sanitize_text(db_path.name),
            "plan_tier": plan_tier,
            "total_polls": total_polls,
            "ok_polls": ok_polls,
            "failed_polls": max(0, total_polls - ok_polls),
            "first_ts": round(first_ts, 1) if first_ts is not None else None,
            "last_ts": round(last_ts, 1) if last_ts is not None else None,
            "days_filter": days,
            "default_lookback_hours": DEFAULT_LOOKBACK_HOURS,
        },
        "polls": polls_col,
        "buckets": buckets,
        "credits": credits_col,
        "windows": windows,
        "failed_polls": failed_recent,
    }


def extract_spa_dataset_from_samples(
    payload: dict[str, Any],
    samples: Sequence[dict[str, Any]],
    *,
    credit_samples: Sequence[dict[str, Any]] = (),
    source_name: str = "cache",
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Build a compatible SPA dataset from rolling JSON samples when no collector DB is present."""
    ref = time.time() if now_ts is None else float(now_ts)
    all_samples = list(samples)
    cur_quota = payload.get("quota")
    cur_ts = float(payload.get("quota_updated_at") or ref)
    if isinstance(cur_quota, dict) and cur_quota:
        if (
            not all_samples
            or abs(cur_ts - float(all_samples[-1].get("ts", 0.0))) >= 2.0
        ):
            all_samples.append({"ts": cur_ts, "quota": cur_quota})
    all_samples.sort(key=lambda s: float(s.get("ts", 0.0)))

    polls_col: dict[str, list[Any]] = {
        "ts": [],
        "dow": [],
        "hour": [],
        "load": [],
        "agy_h": [],
        "agy_i": [],
        "oc": [],
        "codex": [],
        "kiro": [],
        "aw": [],
        "models": [],
    }
    buckets: dict[str, dict[str, list[Any]]] = {}

    for s in all_samples:
        ts = float(s.get("ts", 0.0))
        if ts <= 0:
            continue
        local_dt = datetime.datetime.fromtimestamp(
            ts, tz=datetime.timezone.utc
        ).astimezone()
        polls_col["ts"].append(round(ts, 1))
        polls_col["dow"].append(local_dt.weekday())
        polls_col["hour"].append(local_dt.hour)
        polls_col["load"].append(None)
        polls_col["agy_h"].append(0)
        polls_col["agy_i"].append(0)
        polls_col["oc"].append(0)
        polls_col["codex"].append(0)
        polls_col["kiro"].append(0)
        polls_col["aw"].append(0)
        polls_col["models"].append([])

        q = s.get("quota") or {}
        if not isinstance(q, dict):
            continue
        for raw_bid, b_obj in sorted(q.items()):
            if not isinstance(b_obj, dict) or "remaining_fraction" not in b_obj:
                continue
            bid = gemini_quota.sanitize_text(raw_bid)
            if not bid:
                continue
            if bid not in buckets:
                buckets[bid] = {
                    "ts": [],
                    "rem": [],
                    "reset_ts": [],
                    "reset_in": [],
                    "is_reset": [],
                    "burn": [],
                    "win_avg": [],
                    "rec_rate": [],
                    "rec_proj": [],
                    "rec_eta": [],
                }
            b = buckets[bid]
            rem = max(0.0, min(100.0, float(b_obj["remaining_fraction"]) * 100.0))
            rst_ts = gemini_quota.parse_reset_timestamp(b_obj)
            rst_in = max(0, round(rst_ts - ts)) if rst_ts is not None else None
            is_rst = 0
            step_burn: float | None = None
            if b["ts"]:
                prev_t = float(b["ts"][-1])
                prev_r = float(b["rem"][-1])
                prev_rst = b["reset_ts"][-1]
                rst_shift = (
                    prev_rst is not None
                    and rst_ts is not None
                    and abs(rst_ts - float(prev_rst)) > 120.0
                )
                if rst_shift or (rem - prev_r) > 5.0:
                    is_rst = 1
                elif (ts - prev_t) >= 30.0:
                    step_burn = round(
                        max(0.0, ((prev_r - rem) / (ts - prev_t)) * 3600.0), 3
                    )
            win_secs = (
                gemini_quota.WEEKLY_SECS
                if "weekly" in bid
                else gemini_quota.FIVE_HOUR_SECS
            )
            win_avg: float | None = None
            if rst_in is not None and 0 < rst_in <= win_secs:
                elapsed = win_secs - rst_in
                if rem < 99.95 and elapsed >= 60:
                    win_avg = round(((100.0 - rem) / float(elapsed)) * 3600.0, 3)
                else:
                    win_avg = 0.0
            b["ts"].append(round(ts, 1))
            b["rem"].append(round(rem, 3))
            b["reset_ts"].append(round(rst_ts, 1) if rst_ts is not None else None)
            b["reset_in"].append(rst_in)
            b["is_reset"].append(is_rst)
            b["burn"].append(step_burn)
            b["win_avg"].append(win_avg)
            b["rec_rate"].append(None)
            b["rec_proj"].append(None)
            b["rec_eta"].append(None)

    credits_col: dict[str, list[Any]] = {
        "ts": [],
        "rem": [],
        "is_topup": [],
        "delta": [],
        "burn": [],
    }
    for s in sorted(credit_samples, key=lambda x: float(x.get("ts", 0.0))):
        if s.get("remaining") is None:
            continue
        credits_col["ts"].append(round(float(s["ts"]), 1))
        credits_col["rem"].append(round(float(s["remaining"]), 2))
        credits_col["is_topup"].append(int(s.get("is_topup") or 0))
        credits_col["delta"].append(s.get("delta"))
        credits_col["burn"].append(s.get("burn_per_hr"))
    cur_cr = payload.get("credits")
    if isinstance(cur_cr, dict) and cur_cr.get("remaining") is not None:
        cr_ts = round(float(cur_cr.get("updated_at") or ref), 1)
        if not credits_col["ts"] or abs(cr_ts - float(credits_col["ts"][-1])) >= 2.0:
            credits_col["ts"].append(cr_ts)
            credits_col["rem"].append(round(float(cur_cr["remaining"]), 2))
            credits_col["is_topup"].append(0)
            credits_col["delta"].append(None)
            credits_col["burn"].append(None)

    windows: list[dict[str, Any]] = []
    for bid in sorted(buckets.keys()):
        windows.extend(_compute_bucket_windows(bid, buckets[bid], ref))
    windows.sort(key=lambda w: float(w["start_ts"]), reverse=True)

    first_ts = polls_col["ts"][0] if polls_col["ts"] else None
    last_ts = polls_col["ts"][-1] if polls_col["ts"] else None
    return {
        "meta": {
            "generated_at": datetime.datetime.fromtimestamp(
                ref, tz=datetime.timezone.utc
            ).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "now_ts": round(ref, 1),
            "source_name": gemini_quota.sanitize_text(source_name),
            "plan_tier": gemini_quota.sanitize_text(
                payload.get("plan_tier") or "Google AI Ultra"
            )
            or "Google AI Ultra",
            "total_polls": len(polls_col["ts"]),
            "ok_polls": len(polls_col["ts"]),
            "failed_polls": 0,
            "first_ts": first_ts,
            "last_ts": last_ts,
            "days_filter": None,
            "default_lookback_hours": DEFAULT_LOOKBACK_HOURS,
        },
        "polls": polls_col,
        "buckets": buckets,
        "credits": credits_col,
        "windows": windows,
        "failed_polls": [],
    }


def render_spa_html(
    dataset: dict[str, Any],
    *,
    title: str = "Antigravity Quota & Predictions Explorer",
) -> str:
    """Render a complete, single-file, zero-CDN interactive HTML/JS SPA."""
    safe_title = html_lib.escape(
        gemini_quota.sanitize_text(title) or "Antigravity Quota Explorer"
    )
    embedded_json = _safe_json_for_script(dataset)
    return _SPA_HTML_TEMPLATE.replace("__SPA_TITLE__", safe_title).replace(
        "__SPA_DATA_JSON__", embedded_json
    )


def write_spa_from_db(
    db_path: Path,
    out_path: Path,
    *,
    days: float | None = None,
    title: str = "Antigravity Quota & Predictions Explorer",
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Extract dataset from SQLite DB and atomically write the interactive SPA HTML file."""
    dataset = extract_spa_dataset_from_db(db_path, days=days, now_ts=now_ts)
    html_text = render_spa_html(dataset, title=title)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_name(f".{out_path.name}.tmp")
    tmp_path.write_text(html_text, encoding="utf-8")
    tmp_path.replace(out_path)
    return {
        "out_path": str(out_path),
        "bytes": len(html_text.encode("utf-8")),
        "ok_polls": dataset["meta"]["ok_polls"],
        "total_polls": dataset["meta"]["total_polls"],
        "buckets": sorted(dataset["buckets"].keys()),
        "credits_samples": len(dataset["credits"]["ts"]),
        "windows": len(dataset["windows"]),
    }


def write_spa_from_samples(
    payload: dict[str, Any],
    samples: Sequence[dict[str, Any]],
    out_path: Path,
    *,
    credit_samples: Sequence[dict[str, Any]] = (),
    source_name: str = "cache",
    title: str = "Antigravity Quota & Predictions Explorer",
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Build and write the SPA HTML file from in-memory payload and rolling samples."""
    dataset = extract_spa_dataset_from_samples(
        payload,
        samples,
        credit_samples=credit_samples,
        source_name=source_name,
        now_ts=now_ts,
    )
    html_text = render_spa_html(dataset, title=title)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_name(f".{out_path.name}.tmp")
    tmp_path.write_text(html_text, encoding="utf-8")
    tmp_path.replace(out_path)
    return {
        "out_path": str(out_path),
        "bytes": len(html_text.encode("utf-8")),
        "ok_polls": dataset["meta"]["ok_polls"],
        "total_polls": dataset["meta"]["total_polls"],
        "buckets": sorted(dataset["buckets"].keys()),
        "credits_samples": len(dataset["credits"]["ts"]),
        "windows": len(dataset["windows"]),
    }


_SPA_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__SPA_TITLE__</title>
<style>
:root {
  --bg: #0b101b;
  --surface: #121929;
  --surface2: #182236;
  --border: #26344f;
  --text: #e6edf7;
  --muted: #8ea0bd;
  --accent: #38bdf8;
  --gem5: #22d3ee;
  --gemw: #60a5fa;
  --tp5: #f472b6;
  --tpw: #c084fc;
  --cred: #fbbf24;
  --ok: #34d399;
  --warn: #f59e0b;
  --danger: #f87171;
  --grid: rgba(148, 163, 184, 0.14);
  --shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
  --font-mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  --font-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
}
[data-theme="light"] {
  --bg: #f4f7fb;
  --surface: #ffffff;
  --surface2: #eef3fa;
  --border: #d5dfee;
  --text: #0f172a;
  --muted: #52627a;
  --accent: #0284c7;
  --gem5: #0891b2;
  --gemw: #2563eb;
  --tp5: #db2777;
  --tpw: #7c3aed;
  --cred: #d97706;
  --ok: #059669;
  --warn: #d97706;
  --danger: #dc2626;
  --grid: rgba(15, 23, 42, 0.10);
  --shadow: 0 6px 20px rgba(15, 23, 42, 0.08);
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: var(--font-sans);
  background: var(--bg);
  color: var(--text);
  line-height: 1.45;
  -webkit-font-smoothing: antialiased;
}
header {
  position: sticky;
  top: 0;
  z-index: 30;
  background: var(--surface);
  border-bottom: 1px solid var(--border);
  padding: 12px 20px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.brand {
  display: flex;
  align-items: center;
  gap: 12px;
}
.brand h1 {
  margin: 0;
  font-size: 1.08rem;
  font-weight: 700;
  letter-spacing: -0.01em;
}
.meta-pill {
  font-size: 0.78rem;
  color: var(--muted);
  background: var(--surface2);
  border: 1px solid var(--border);
  border-radius: 999px;
  padding: 3px 10px;
  font-family: var(--font-mono);
}
nav.tabs {
  display: flex;
  gap: 4px;
  flex-wrap: wrap;
}
.tab-btn {
  background: transparent;
  color: var(--muted);
  border: 1px solid transparent;
  border-radius: 8px;
  padding: 6px 12px;
  font-size: 0.86rem;
  font-weight: 600;
  cursor: pointer;
}
.tab-btn:hover { color: var(--text); background: var(--surface2); }
.tab-btn.active {
  color: var(--text);
  background: var(--surface2);
  border-color: var(--accent);
}
.toolbar {
  background: var(--surface);
  border-bottom: 1px solid var(--border);
  padding: 10px 20px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.ctrl-group {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.ctrl-label {
  font-size: 0.76rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--muted);
  margin-right: 4px;
  font-weight: 700;
}
.btn {
  background: var(--surface2);
  color: var(--text);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 4px 10px;
  font-size: 0.8rem;
  cursor: pointer;
  font-family: var(--font-mono);
}
.btn:hover { border-color: var(--accent); }
.btn.active {
  background: var(--accent);
  color: #06131f;
  border-color: var(--accent);
  font-weight: 700;
}
.pill-toggle {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  background: var(--surface2);
  border: 1px solid var(--border);
  border-radius: 999px;
  padding: 3px 10px;
  font-size: 0.79rem;
  cursor: pointer;
  user-select: none;
  opacity: 0.45;
}
.pill-toggle.on { opacity: 1; border-color: var(--accent); }
.swatch {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  display: inline-block;
}
.slider-wrap {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  background: var(--surface2);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 3px 10px;
  font-size: 0.8rem;
}
.slider-wrap input[type="range"] {
  width: 110px;
  accent-color: var(--accent);
}
.mono { font-family: var(--font-mono); }
main {
  max-width: 1460px;
  margin: 0 auto;
  padding: 18px 20px 44px;
}
.view { display: none; }
.view.active { display: block; }
.cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(245px, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 14px 16px;
  box-shadow: var(--shadow);
}
.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}
.card-title {
  font-size: 0.86rem;
  font-weight: 700;
  display: flex;
  align-items: center;
  gap: 7px;
}
.badge {
  font-size: 0.72rem;
  font-family: var(--font-mono);
  padding: 2px 7px;
  border-radius: 999px;
  font-weight: 700;
}
.badge.ok { background: rgba(52, 211, 153, 0.16); color: var(--ok); }
.badge.warn { background: rgba(245, 158, 11, 0.18); color: var(--warn); }
.badge.danger { background: rgba(248, 113, 113, 0.2); color: var(--danger); }
.badge.muted { background: var(--surface2); color: var(--muted); }
.kpi-val {
  font-size: 1.65rem;
  font-weight: 800;
  font-family: var(--font-mono);
  letter-spacing: -0.02em;
}
.bar-track {
  height: 7px;
  background: var(--surface2);
  border-radius: 999px;
  overflow: hidden;
  margin: 8px 0 10px;
}
.bar-fill { height: 100%; border-radius: 999px; }
.kpi-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 4px 10px;
  font-size: 0.78rem;
}
.kpi-grid span.lbl { color: var(--muted); }
.kpi-grid span.val { text-align: right; font-family: var(--font-mono); font-weight: 600; }
.panel {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 14px 16px;
  margin-bottom: 16px;
  box-shadow: var(--shadow);
}
.panel-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
}
.panel-head h2 {
  margin: 0;
  font-size: 0.96rem;
  font-weight: 700;
}
.panel-sub {
  font-size: 0.79rem;
  color: var(--muted);
}
.chart-box {
  position: relative;
  width: 100%;
  height: 310px;
}
.chart-box.tall { height: 360px; }
.chart-box.short { height: 240px; }
.chart-box canvas {
  display: block;
  width: 100%;
  height: 100%;
  cursor: crosshair;
}
.split-2 {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(420px, 1fr));
  gap: 16px;
}
.tooltip {
  position: fixed;
  z-index: 60;
  pointer-events: none;
  background: rgba(11, 16, 27, 0.96);
  color: #e6edf7;
  border: 1px solid #33486e;
  border-radius: 8px;
  padding: 8px 10px;
  font-size: 0.76rem;
  font-family: var(--font-mono);
  box-shadow: 0 10px 26px rgba(0,0,0,0.45);
  max-width: 340px;
  display: none;
}
[data-theme="light"] .tooltip {
  background: rgba(15, 23, 42, 0.95);
  color: #f8fafc;
}
.tt-time { font-weight: 700; margin-bottom: 4px; color: #93c5fd; }
.tt-row { display: flex; justify-content: space-between; gap: 14px; }
table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.81rem;
}
th, td {
  padding: 7px 10px;
  border-bottom: 1px solid var(--border);
  text-align: left;
  white-space: nowrap;
}
th {
  color: var(--muted);
  font-size: 0.74rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  background: var(--surface2);
  position: sticky;
  top: 0;
}
td.num, th.num { text-align: right; font-family: var(--font-mono); }
tr.clickable:hover { background: var(--surface2); cursor: pointer; }
tr.best-row { background: rgba(52, 211, 153, 0.10); }
.table-wrap {
  max-height: 400px;
  overflow: auto;
  border: 1px solid var(--border);
  border-radius: 8px;
}
.heatmap-grid {
  display: grid;
  grid-template-columns: 52px repeat(24, minmax(22px, 1fr));
  gap: 3px;
  align-items: center;
  font-family: var(--font-mono);
  font-size: 0.72rem;
}
.hm-hdr { text-align: center; color: var(--muted); padding: 3px 0; }
.hm-day { color: var(--muted); font-weight: 700; }
.hm-cell {
  height: 28px;
  border-radius: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 0.68rem;
  cursor: default;
  border: 1px solid rgba(255,255,255,0.04);
}
select, input[type="text"], input[type="number"] {
  background: var(--surface2);
  color: var(--text);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 4px 8px;
  font-size: 0.8rem;
  font-family: var(--font-mono);
}
.empty-note {
  padding: 28px;
  text-align: center;
  color: var(--muted);
  font-size: 0.9rem;
}
.sim-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
  padding: 10px 12px;
  background: var(--surface2);
  border: 1px solid var(--border);
  border-radius: 8px;
}
.sim-bar input[type="range"] { flex: 1 1 260px; accent-color: var(--accent); }
.pager {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 10px;
  font-size: 0.8rem;
  color: var(--muted);
}
</style>
</head>
<body>
<header>
  <div class="brand">
    <h1>__SPA_TITLE__</h1>
    <span class="meta-pill" id="metaSummary">Loading...</span>
  </div>
  <nav class="tabs" role="tablist">
    <button class="tab-btn active" data-tab="overview">Overview</button>
    <button class="tab-btn" data-tab="predictions">Predictions &amp; Backtest</button>
    <button class="tab-btn" data-tab="heatmap">Usage Patterns</button>
    <button class="tab-btn" data-tab="agents">Agents &amp; Models</button>
    <button class="tab-btn" data-tab="credits">Credits &amp; Samples</button>
  </nav>
  <div class="ctrl-group">
    <button class="btn" id="themeToggle" title="Toggle dark/light theme">Light</button>
  </div>
</header>

<div class="toolbar">
  <div class="ctrl-group" id="rangePresets">
    <span class="ctrl-label">Range</span>
    <button class="btn" data-hours="4">4h</button>
    <button class="btn" data-hours="12">12h</button>
    <button class="btn" data-hours="24">24h</button>
    <button class="btn" data-hours="72">3d</button>
    <button class="btn" data-hours="168">7d</button>
    <button class="btn" data-hours="336">14d</button>
    <button class="btn active" data-hours="0">All</button>
    <button class="btn" id="resetZoomBtn" style="display:none">Reset Zoom</button>
  </div>
  <div class="ctrl-group" id="bucketPills"></div>
  <div class="ctrl-group">
    <div class="slider-wrap" title="Lookback window used by pooled fixed-effects OLS for burn rate and burnout predictions">
      <span class="ctrl-label" style="margin:0">Forecast Window</span>
      <input type="range" id="lookbackSlider" min="0" max="6" step="1" value="3">
      <strong class="mono" id="lookbackLabel">4h</strong>
    </div>
  </div>
</div>

<main>
  <!-- TAB 1: OVERVIEW -->
  <section class="view active" id="view-overview">
    <div class="cards" id="kpiCards"></div>
    <div class="panel">
      <div class="panel-head">
        <div>
          <h2>Remaining Quota &amp; Live Forecast Trajectory</h2>
          <div class="panel-sub">Solid = measured history, dashed = projected burnout/reset using selected lookback window. Drag horizontally to zoom; double-click to reset.</div>
        </div>
        <div class="ctrl-group">
          <label class="ctrl-label" style="text-transform:none;font-weight:500">
            <input type="checkbox" id="toggleForecast" checked> Show live forecast
          </label>
          <label class="ctrl-label" style="text-transform:none;font-weight:500">
            <input type="checkbox" id="toggleResets" checked> Reset markers
          </label>
          <label class="ctrl-label" style="text-transform:none;font-weight:500">
            <input type="checkbox" id="toggleAgentBg" checked> Active-agent shading
          </label>
        </div>
      </div>
      <div class="chart-box tall"><canvas id="chartQuota"></canvas></div>
    </div>
    <div class="panel">
      <div class="panel-head">
        <div>
          <h2>Burn Rate History (%/hr)</h2>
          <div class="panel-sub">Rolling pooled-OLS burn rate (solid) vs per-interval step burn (dots) across the selected range.</div>
        </div>
      </div>
      <div class="chart-box"><canvas id="chartBurn"></canvas></div>
    </div>
  </section>

  <!-- TAB 2: PREDICTIONS & BACKTEST -->
  <section class="view" id="view-predictions">
    <div class="panel">
      <div class="panel-head">
        <div>
          <h2>Time-Travel Forecast Replay</h2>
          <div class="panel-sub">Scrub or click any historical sample to cast dashed forecasts forward from that timestamp and compare against what actually happened.</div>
        </div>
        <div class="ctrl-group">
          <span class="ctrl-label">Bucket</span>
          <select id="simBucket"></select>
          <label class="ctrl-label" style="text-transform:none;font-weight:500">
            <input type="checkbox" id="simCompareAll" checked> Compare 1h / 2h / 4h / 8h
          </label>
        </div>
      </div>
      <div class="sim-bar">
        <span class="ctrl-label" style="margin:0">Origin</span>
        <input type="range" id="simOriginSlider" min="0" max="0" value="0">
        <span class="mono" id="simOriginLabel">--</span>
      </div>
      <div class="chart-box tall"><canvas id="chartSim"></canvas></div>
      <div id="simReadout" class="cards" style="margin-top:12px;margin-bottom:0"></div>
    </div>

    <div class="split-2">
      <div class="panel">
        <div class="panel-head">
          <div>
            <h2>Lookback Window Backtest Scorecard</h2>
            <div class="panel-sub">Evaluated across all completed windows for the selected bucket (predicted remain-at-reset vs actual minimum remaining %).</div>
          </div>
        </div>
        <div class="table-wrap">
          <table id="backtestTable">
            <thead>
              <tr>
                <th>Model / Window</th>
                <th class="num">Points</th>
                <th class="num">MAE %</th>
                <th class="num">Bias %</th>
                <th class="num">RMSE %</th>
                <th class="num">0%-Hit Recall</th>
              </tr>
            </thead>
            <tbody></tbody>
          </table>
        </div>
      </div>
      <div class="panel">
        <div class="panel-head">
          <div>
            <h2>Predicted vs Actual Remain-at-Reset</h2>
            <div class="panel-sub">Using selected forecast window (<span id="scatterWinLbl">4h</span>). Points above diagonal = too optimistic; below = too conservative.</div>
          </div>
        </div>
        <div class="chart-box"><canvas id="chartScatter"></canvas></div>
      </div>
    </div>
  </section>

  <!-- TAB 3: USAGE PATTERNS & HEATMAP -->
  <section class="view" id="view-heatmap">
    <div class="panel">
      <div class="panel-head">
        <div>
          <h2>Day-of-Week x Hour-of-Day Usage Heatmap (Local Time)</h2>
          <div class="panel-sub">Aggregated across the currently selected time range.</div>
        </div>
        <div class="ctrl-group">
          <select id="hmBucket"></select>
          <select id="hmMetric">
            <option value="mean_burn">Mean Burn (%/hr)</option>
            <option value="peak_burn">Peak Burn (%/hr)</option>
            <option value="duty">Active Duty (%)</option>
            <option value="agents">Avg Active Agents</option>
          </select>
        </div>
      </div>
      <div id="heatmapContainer"></div>
    </div>

    <div class="panel">
      <div class="panel-head">
        <div>
          <h2>Quota Windows Explorer</h2>
          <div class="panel-sub">Every 5-hour and weekly window over the life of the dataset. Click any row to zoom the Overview chart to that window.</div>
        </div>
        <div class="ctrl-group">
          <select id="winBucketFilter"><option value="all">All buckets</option></select>
          <label class="ctrl-label" style="text-transform:none;font-weight:500">
            <input type="checkbox" id="winZeroOnly"> Hit 0% only
          </label>
        </div>
      </div>
      <div class="table-wrap">
        <table id="windowsTable">
          <thead>
            <tr>
              <th>Bucket</th>
              <th>Start (Local)</th>
              <th>Reset (Local)</th>
              <th class="num">Samples</th>
              <th class="num">Max %</th>
              <th class="num">Min %</th>
              <th class="num">Burned %</th>
              <th class="num">Peak %/h</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody></tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- TAB 4: AGENTS & MODELS -->
  <section class="view" id="view-agents">
    <div class="panel">
      <div class="panel-head">
        <div>
          <h2>Active Local Agents &amp; Host Load Timeline</h2>
          <div class="panel-sub">Concurrent local processes observed at each poll (stacked bars) alongside 1-minute host load average (line).</div>
        </div>
      </div>
      <div class="chart-box tall"><canvas id="chartAgents"></canvas></div>
    </div>
    <div class="panel">
      <div class="panel-head">
        <div>
          <h2>Observed Model Attribution</h2>
          <div class="panel-sub">Quota burn rates recorded during polls where each model was observed active on the host.</div>
        </div>
      </div>
      <div class="table-wrap">
        <table id="modelsTable">
          <thead>
            <tr>
              <th>Model</th>
              <th class="num">Polls</th>
              <th class="num">Gemini 5h Mean %/h</th>
              <th class="num">Gemini 5h Peak %/h</th>
              <th class="num">Gemini Wk Mean %/h</th>
            </tr>
          </thead>
          <tbody></tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- TAB 5: CREDITS & RAW SAMPLES -->
  <section class="view" id="view-credits">
    <div class="panel">
      <div class="panel-head">
        <div>
          <h2>AI Credits Balance &amp; Runway</h2>
          <div class="panel-sub">Tracked AI credits balance over time, top-up events, and projected exhaustion at current lookback pace.</div>
        </div>
      </div>
      <div class="chart-box" id="creditsChartWrap"><canvas id="chartCredits"></canvas></div>
    </div>

    <div class="panel">
      <div class="panel-head">
        <div>
          <h2>Sample Inspector &amp; Export</h2>
          <div class="panel-sub">Inspect raw samples across the selected time range or download filtered CSV/JSON.</div>
        </div>
        <div class="ctrl-group">
          <select id="rawBucket"></select>
          <label class="ctrl-label" style="text-transform:none;font-weight:500">
            <input type="checkbox" id="rawResetsOnly"> Resets only
          </label>
          <input type="number" id="rawMinBurn" placeholder="Min %/h" step="0.1" style="width:92px">
          <button class="btn" id="btnExportCsv">Download CSV</button>
          <button class="btn" id="btnExportJson">Download JSON</button>
        </div>
      </div>
      <div class="table-wrap">
        <table id="rawTable">
          <thead>
            <tr>
              <th>Timestamp (Local)</th>
              <th>Bucket</th>
              <th class="num">Remain %</th>
              <th class="num">Step %/h</th>
              <th class="num">WinAvg %/h</th>
              <th class="num">Rec Proj %</th>
              <th>Reset</th>
            </tr>
          </thead>
          <tbody></tbody>
        </table>
      </div>
      <div class="pager">
        <span id="rawPageInfo">--</span>
        <div class="ctrl-group">
          <button class="btn" id="rawPrev">Prev</button>
          <button class="btn" id="rawNext">Next</button>
        </div>
      </div>
    </div>
  </section>
</main>

<div class="tooltip" id="tooltip"></div>

<script id="quota-data" type="application/json">__SPA_DATA_JSON__</script>
<script>
(function () {
  "use strict";

  const DATA = JSON.parse(document.getElementById("quota-data").textContent || "{}");
  const META = DATA.meta || {};
  const POLLS = DATA.polls || { ts: [] };
  const BUCKETS = DATA.buckets || {};
  const CREDITS = DATA.credits || { ts: [] };
  const WINDOWS = DATA.windows || [];

  const LOOKBACK_STEPS = [0.5, 1, 2, 4, 6, 12, 24];
  const BUCKET_META = {
    "gemini-5h":     { label: "Gemini 5h",      colorVar: "--gem5", windowSecs: 5 * 3600 },
    "gemini-weekly": { label: "Gemini Wk",      colorVar: "--gemw", windowSecs: 7 * 86400 },
    "3p-5h":         { label: "Claude/GPT 5h",  colorVar: "--tp5",  windowSecs: 5 * 3600 },
    "3p-weekly":     { label: "Claude/GPT Wk",  colorVar: "--tpw",  windowSecs: 7 * 86400 },
  };
  const BUCKET_ORDER = Object.keys(BUCKETS).sort((a, b) => {
    const pref = ["gemini-5h", "gemini-weekly", "3p-5h", "3p-weekly"];
    const ia = pref.indexOf(a);
    const ib = pref.indexOf(b);
    if (ia >= 0 && ib >= 0) return ia - ib;
    if (ia >= 0) return -1;
    if (ib >= 0) return 1;
    return a.localeCompare(b);
  });

  const STATE = {
    tab: "overview",
    rangeHours: 0,
    zoomMin: null,
    zoomMax: null,
    lookbackHours: Number(META.default_lookback_hours || 4),
    visibleBuckets: new Set(BUCKET_ORDER),
    simBucket: BUCKET_ORDER[0] || "gemini-5h",
    simOriginIdx: null,
    hmBucket: BUCKET_ORDER[0] || "gemini-5h",
    hmMetric: "mean_burn",
    winBucket: "all",
    winZeroOnly: false,
    rawBucket: BUCKET_ORDER[0] || "gemini-5h",
    rawResetsOnly: false,
    rawMinBurn: null,
    rawPage: 0,
    theme: "dark",
  };

  function cssVar(name) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#38bdf8";
  }
  function bucketColor(bid) {
    const m = BUCKET_META[bid];
    return m ? cssVar(m.colorVar) : cssVar("--accent");
  }
  function bucketLabel(bid) {
    return (BUCKET_META[bid] && BUCKET_META[bid].label) || bid;
  }
  function bucketWindowSecs(bid) {
    if (BUCKET_META[bid]) return BUCKET_META[bid].windowSecs;
    return bid.includes("weekly") ? 7 * 86400 : 5 * 3600;
  }

  function fmtDur(secs) {
    if (secs === null || secs === undefined || !isFinite(secs)) return "--";
    const neg = secs < 0;
    let s = Math.round(Math.abs(secs));
    const d = Math.floor(s / 86400); s %= 86400;
    const h = Math.floor(s / 3600); s %= 3600;
    const m = Math.floor(s / 60);
    const prefix = neg ? "-" : "";
    if (d > 0) return prefix + d + "d" + String(h).padStart(2, "0") + "h";
    if (h > 0) return prefix + h + "h" + String(m).padStart(2, "0") + "m";
    return prefix + m + "m";
  }

  function fmtDateTime(ts, shortMode) {
    if (ts === null || ts === undefined || !isFinite(ts)) return "--";
    const d = new Date(ts * 1000);
    const mo = d.toLocaleString(undefined, { month: "short" });
    const day = String(d.getDate()).padStart(2, "0");
    const hh = String(d.getHours()).padStart(2, "0");
    const mm = String(d.getMinutes()).padStart(2, "0");
    if (shortMode === "time") return hh + ":" + mm;
    if (shortMode === "date") return mo + " " + day;
    return mo + " " + day + " " + hh + ":" + mm;
  }

  function allTimeBounds() {
    let lo = Infinity, hi = -Infinity;
    if (POLLS.ts && POLLS.ts.length) {
      lo = Math.min(lo, POLLS.ts[0]);
      hi = Math.max(hi, POLLS.ts[POLLS.ts.length - 1]);
    }
    for (const bid of BUCKET_ORDER) {
      const ts = BUCKETS[bid].ts;
      if (ts && ts.length) {
        lo = Math.min(lo, ts[0]);
        hi = Math.max(hi, ts[ts.length - 1]);
      }
    }
    if (!isFinite(lo) || !isFinite(hi)) {
      const now = META.now_ts || Date.now() / 1000;
      return [now - 3600, now];
    }
    if (hi <= lo) hi = lo + 3600;
    return [lo, hi];
  }

  function activeTimeWindow() {
    const [allLo, allHi] = allTimeBounds();
    if (STATE.zoomMin !== null && STATE.zoomMax !== null && STATE.zoomMax > STATE.zoomMin) {
      return [STATE.zoomMin, STATE.zoomMax];
    }
    if (STATE.rangeHours > 0) {
      const lo = Math.max(allLo, allHi - STATE.rangeHours * 3600);
      return [lo, allHi];
    }
    return [allLo, allHi];
  }

  // ---- Core Pooled Fixed-Effects OLS Forecast Engine (matches agy-quota) ----
  function segmentIndicesUpTo(series, endIdx) {
    const segs = [];
    if (!series || !series.ts || endIdx < 0) return segs;
    let cur = [0];
    for (let i = 1; i <= endIdx; i++) {
      const prevRst = series.reset_ts[i - 1];
      const curRst = series.reset_ts[i];
      const rstShift = prevRst !== null && curRst !== null && Math.abs(curRst - prevRst) > 120;
      const jumped = (series.rem[i] - series.rem[i - 1]) > 5.0;
      if (series.is_reset[i] === 1 || rstShift || jumped) {
        segs.push(cur);
        cur = [i];
      } else {
        cur.push(i);
      }
    }
    segs.push(cur);
    return segs;
  }

  function pooledOlsFromSegments(series, segs, cutoffTs) {
    let num = 0, den = 0, span = 0, ptsUsed = 0;
    for (const seg of segs) {
      const pts = [];
      for (const idx of seg) {
        if (series.ts[idx] >= cutoffTs) pts.push(idx);
      }
      if (pts.length < 2) continue;
      const s = series.ts[pts[pts.length - 1]] - series.ts[pts[0]];
      if (s < 60) continue;
      const n = pts.length;
      let mt = 0, my = 0;
      for (const idx of pts) { mt += series.ts[idx]; my += series.rem[idx]; }
      mt /= n; my /= n;
      for (const idx of pts) {
        const dt = series.ts[idx] - mt;
        num += dt * (series.rem[idx] - my);
        den += dt * dt;
      }
      span += s;
      ptsUsed += n;
    }
    if (den <= 1e-9) return { rate: null, span: 0, points: 0 };
    return { rate: Math.max(0, -(num / den) * 3600), span, points: ptsUsed };
  }

  function computeForecastAt(bid, originIdx, lookbackHours) {
    const series = BUCKETS[bid];
    if (!series || !series.ts.length || originIdx < 0 || originIdx >= series.ts.length) {
      return null;
    }
    const nowTs = series.ts[originIdx];
    const rem = series.rem[originIdx];
    const rstTs = series.reset_ts[originIdx];
    const rstIn = rstTs !== null ? Math.max(0, rstTs - nowTs) : (series.reset_in[originIdx] || 0);
    const winSecs = bucketWindowSecs(bid);
    const elapsed = (rstIn > 0 && rstIn <= winSecs) ? Math.max(0, winSecs - rstIn) : 0;
    const winAvg = (rem < 99.95 && elapsed >= 60) ? ((100 - rem) / elapsed) * 3600 : 0;

    const segs = segmentIndicesUpTo(series, originIdx);
    const curSeg = segs[segs.length - 1] || [];
    const cutoff = nowTs - lookbackHours * 3600;
    let res = pooledOlsFromSegments(series, segs, cutoff);
    if (res.rate === null && curSeg.length >= 2) {
      const tail = curSeg.slice(-Math.min(6, curSeg.length));
      res = pooledOlsFromSegments(series, [tail], -Infinity);
    }

    let rate = winAvg;
    let source = "window-avg";
    if (res.rate !== null) {
      if (res.span < 300 && winAvg > 0) {
        const w = (res.span - 60) / 240;
        rate = w * res.rate + (1 - w) * winAvg;
      } else {
        rate = res.rate;
      }
      source = "pooled-ols";
    }

    let status = "idle", secsToZero = null, zeroTs = null, willExhaust = false, projAtReset = rem, remainClock = rstIn > 0 ? rstIn : winSecs;
    if (rem <= 0.05) {
      status = "exhausted"; secsToZero = 0; zeroTs = nowTs; willExhaust = true; projAtReset = 0; remainClock = rstIn > 0 ? -rstIn : 0;
    } else if (rate >= 0.02) {
      secsToZero = Math.round((rem / rate) * 3600);
      zeroTs = nowTs + secsToZero;
      if (rstIn > 0) {
        projAtReset = Math.max(0, rem - rate * (rstIn / 3600));
        willExhaust = secsToZero < rstIn;
        status = willExhaust ? "exhaust_before_reset" : "resets_first";
        remainClock = secsToZero - rstIn;
      } else {
        projAtReset = 0; willExhaust = true; status = "burning_no_reset"; remainClock = secsToZero - winSecs;
      }
    }

    return {
      bid, originIdx, ts: nowTs, rem, rstTs, rstIn, winAvg,
      rate, ratePerMin: rate / 60, span: res.span, points: res.points, source,
      status, secsToZero, zeroTs, willExhaust, projAtReset, remainClock,
    };
  }

  function computeCreditsForecast(lookbackHours) {
    const n = CREDITS.ts ? CREDITS.ts.length : 0;
    if (!n) return null;
    const nowTs = CREDITS.ts[n - 1];
    const curRem = CREDITS.rem[n - 1];
    const segs = [];
    let cur = [0];
    for (let i = 1; i < n; i++) {
      if (CREDITS.is_topup[i] === 1) { segs.push(cur); cur = [i]; }
      else cur.push(i);
    }
    segs.push(cur);
    const lastSeg = segs[segs.length - 1];
    let baseline = curRem;
    for (const idx of lastSeg) baseline = Math.max(baseline, CREDITS.rem[idx]);
    const burnedCycle = Math.max(0, baseline - curRem);
    const cycleSpan = lastSeg.length >= 2 ? (CREDITS.ts[lastSeg[lastSeg.length - 1]] - CREDITS.ts[lastSeg[0]]) : 0;
    const avgHr = cycleSpan >= 60 ? (burnedCycle / cycleSpan) * 3600 : 0;

    const cutoff = nowTs - lookbackHours * 3600;
    let num = 0, den = 0;
    for (const seg of segs) {
      const pts = seg.filter(i => CREDITS.ts[i] >= cutoff);
      if (pts.length < 2) continue;
      if (CREDITS.ts[pts[pts.length - 1]] - CREDITS.ts[pts[0]] < 60) continue;
      let mt = 0, my = 0;
      for (const i of pts) { mt += CREDITS.ts[i]; my += CREDITS.rem[i]; }
      mt /= pts.length; my /= pts.length;
      for (const i of pts) {
        const dt = CREDITS.ts[i] - mt;
        num += dt * (CREDITS.rem[i] - my);
        den += dt * dt;
      }
    }
    const rate = den > 1e-9 ? Math.max(0, -(num / den) * 3600) : avgHr;
    const secsToZero = curRem <= 0 ? 0 : (rate >= 0.05 ? Math.round((curRem / rate) * 3600) : null);
    return {
      rem: curRem, baseline, burnedCycle, rate, avgHr,
      secsToZero, zeroTs: secsToZero !== null ? nowTs + secsToZero : null, ts: nowTs,
    };
  }

  // ---- Generic HiDPI Canvas Chart Helper ----
  function setupCanvas(canvas) {
    const rect = canvas.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    const w = Math.max(200, Math.floor(rect.width));
    const h = Math.max(120, Math.floor(rect.height));
    if (canvas.width !== Math.floor(w * dpr) || canvas.height !== Math.floor(h * dpr)) {
      canvas.width = Math.floor(w * dpr);
      canvas.height = Math.floor(h * dpr);
    }
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    return { ctx, w, h };
  }

  function drawAxes(ctx, pad, w, h, xMin, xMax, yMin, yMax, yFmt, xIsTime) {
    const plotW = w - pad.l - pad.r;
    const plotH = h - pad.t - pad.b;
    const gridCol = cssVar("--grid");
    const mutedCol = cssVar("--muted");
    ctx.font = "11px " + cssVar("--font-mono");
    ctx.strokeStyle = gridCol;
    ctx.fillStyle = mutedCol;
    ctx.lineWidth = 1;

    const yTicks = 5;
    for (let i = 0; i <= yTicks; i++) {
      const frac = i / yTicks;
      const val = yMin + (yMax - yMin) * (1 - frac);
      const y = pad.t + frac * plotH;
      ctx.beginPath();
      ctx.moveTo(pad.l, y);
      ctx.lineTo(pad.l + plotW, y);
      ctx.stroke();
      ctx.textAlign = "right";
      ctx.textBaseline = "middle";
      ctx.fillText(yFmt(val), pad.l - 7, y);
    }

    const xTicks = Math.max(3, Math.min(8, Math.floor(plotW / 115)));
    const span = xMax - xMin;
    const mode = span < 86400 ? "time" : (span > 8 * 86400 ? "date" : "full");
    for (let i = 0; i <= xTicks; i++) {
      const frac = i / xTicks;
      const xv = xMin + frac * span;
      const x = pad.l + frac * plotW;
      ctx.beginPath();
      ctx.moveTo(x, pad.t);
      ctx.lineTo(x, pad.t + plotH);
      ctx.stroke();
      ctx.textAlign = i === 0 ? "left" : (i === xTicks ? "right" : "center");
      ctx.textBaseline = "top";
      ctx.fillText(xIsTime ? fmtDateTime(xv, mode) : yFmt(xv), x, pad.t + plotH + 7);
    }
    return { plotW, plotH };
  }

  const TOOLTIP = document.getElementById("tooltip");
  function showTooltip(clientX, clientY, title, rows) {
    TOOLTIP.textContent = "";
    const hd = document.createElement("div");
    hd.className = "tt-time";
    hd.textContent = title;
    TOOLTIP.appendChild(hd);
    for (const [k, v, col] of rows) {
      const r = document.createElement("div");
      r.className = "tt-row";
      const sp1 = document.createElement("span");
      sp1.textContent = k;
      if (col) sp1.style.color = col;
      const sp2 = document.createElement("span");
      sp2.textContent = v;
      r.appendChild(sp1);
      r.appendChild(sp2);
      TOOLTIP.appendChild(r);
    }
    TOOLTIP.style.display = "block";
    const tw = TOOLTIP.offsetWidth || 240;
    const th = TOOLTIP.offsetHeight || 100;
    let left = clientX + 14;
    let top = clientY + 14;
    if (left + tw > window.innerWidth - 10) left = clientX - tw - 14;
    if (top + th > window.innerHeight - 10) top = clientY - th - 14;
    TOOLTIP.style.left = Math.max(8, left) + "px";
    TOOLTIP.style.top = Math.max(8, top) + "px";
  }
  function hideTooltip() { TOOLTIP.style.display = "none"; }

  function nearestIdx(tsArr, target) {
    let lo = 0, hi = tsArr.length - 1;
    if (hi < 0) return -1;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (tsArr[mid] < target) lo = mid + 1; else hi = mid;
    }
    if (lo > 0 && Math.abs(tsArr[lo - 1] - target) < Math.abs(tsArr[lo] - target)) return lo - 1;
    return lo;
  }

  // ---- Interactive brush/hover attachment ----
  const CHART_STATE = new WeakMap();
  function attachTimeInteraction(canvas, opts) {
    if (CHART_STATE.has(canvas)) {
      CHART_STATE.get(canvas).opts = opts;
      return;
    }
    const st = { opts, dragging: false, startX: 0, curX: 0 };
    CHART_STATE.set(canvas, st);

    canvas.addEventListener("mousedown", (e) => {
      const rect = canvas.getBoundingClientRect();
      st.dragging = true;
      st.startX = e.clientX - rect.left;
      st.curX = st.startX;
    });
    window.addEventListener("mousemove", (e) => {
      if (!st.dragging) return;
      const rect = canvas.getBoundingClientRect();
      st.curX = Math.max(0, Math.min(rect.width, e.clientX - rect.left));
      if (st.opts.onRender) st.opts.onRender(st);
    });
    window.addEventListener("mouseup", (e) => {
      if (!st.dragging) return;
      st.dragging = false;
      const rect = canvas.getBoundingClientRect();
      const x1 = Math.min(st.startX, st.curX);
      const x2 = Math.max(st.startX, st.curX);
      const { pad, xMin, xMax } = st.opts;
      const plotW = rect.width - pad.l - pad.r;
      if (x2 - x1 > 12 && st.opts.allowZoom !== false) {
        const t1 = xMin + ((x1 - pad.l) / plotW) * (xMax - xMin);
        const t2 = xMin + ((x2 - pad.l) / plotW) * (xMax - xMin);
        if (t2 - t1 >= 300) {
          STATE.zoomMin = Math.max(xMin, t1);
          STATE.zoomMax = Math.min(xMax, t2);
          syncZoomUI();
          renderActiveTab();
          return;
        }
      } else if (x2 - x1 <= 6 && st.opts.onClickTime) {
        const clickX = e.clientX - rect.left;
        if (clickX >= pad.l && clickX <= rect.width - pad.r) {
          const tClick = xMin + ((clickX - pad.l) / plotW) * (xMax - xMin);
          st.opts.onClickTime(tClick);
          return;
        }
      }
      if (st.opts.onRender) st.opts.onRender(null);
    });
    canvas.addEventListener("dblclick", () => {
      if (st.opts.allowZoom !== false) {
        STATE.zoomMin = null;
        STATE.zoomMax = null;
        syncZoomUI();
        renderActiveTab();
      }
    });
    canvas.addEventListener("mousemove", (e) => {
      if (st.dragging) return;
      const rect = canvas.getBoundingClientRect();
      const mx = e.clientX - rect.left;
      const my = e.clientY - rect.top;
      const { pad, xMin, xMax, onHover } = st.opts;
      const plotW = rect.width - pad.l - pad.r;
      if (mx < pad.l || mx > rect.width - pad.r || my < pad.t || my > rect.height - pad.b) {
        hideTooltip();
        return;
      }
      const tVal = xMin + ((mx - pad.l) / plotW) * (xMax - xMin);
      if (onHover) onHover(e.clientX, e.clientY, tVal, mx, my);
    });
    canvas.addEventListener("mouseleave", hideTooltip);
  }

  function drawBrushOverlay(ctx, st, pad, h) {
    if (!st || !st.dragging) return;
    const x1 = Math.max(pad.l, Math.min(st.startX, st.curX));
    const x2 = Math.max(pad.l, Math.max(st.startX, st.curX));
    if (x2 - x1 < 4) return;
    ctx.fillStyle = "rgba(56, 189, 248, 0.16)";
    ctx.fillRect(x1, pad.t, x2 - x1, h - pad.t - pad.b);
    ctx.strokeStyle = cssVar("--accent");
    ctx.lineWidth = 1;
    ctx.strokeRect(x1, pad.t, x2 - x1, h - pad.t - pad.b);
  }

  // ---- TAB 1: OVERVIEW ----
  function renderKpiCards() {
    const wrap = document.getElementById("kpiCards");
    wrap.textContent = "";
    for (const bid of BUCKET_ORDER) {
      const s = BUCKETS[bid];
      if (!s || !s.ts.length) continue;
      const fc = computeForecastAt(bid, s.ts.length - 1, STATE.lookbackHours);
      if (!fc) continue;
      const col = bucketColor(bid);
      const card = document.createElement("div");
      card.className = "card";

      const badgeClass = fc.status === "exhausted" || fc.willExhaust
        ? "danger"
        : (fc.projAtReset < 15 ? "warn" : (fc.status === "idle" ? "muted" : "ok"));
      const badgeText = fc.status === "exhausted"
        ? "EXHAUSTED"
        : (fc.willExhaust ? "BURNOUT RISK" : (fc.status === "idle" ? "IDLE" : "SAFE"));

      const head = document.createElement("div");
      head.className = "card-head";
      const title = document.createElement("div");
      title.className = "card-title";
      const sw = document.createElement("span");
      sw.className = "swatch";
      sw.style.background = col;
      title.appendChild(sw);
      title.appendChild(document.createTextNode(bucketLabel(bid)));
      const bdg = document.createElement("span");
      bdg.className = "badge " + badgeClass;
      bdg.textContent = badgeText;
      head.appendChild(title);
      head.appendChild(bdg);
      card.appendChild(head);

      const kv = document.createElement("div");
      kv.className = "kpi-val";
      kv.textContent = fc.rem.toFixed(1) + "%";
      card.appendChild(kv);

      const track = document.createElement("div");
      track.className = "bar-track";
      const fill = document.createElement("div");
      fill.className = "bar-fill";
      fill.style.width = Math.max(0, Math.min(100, fc.rem)) + "%";
      fill.style.background = col;
      track.appendChild(fill);
      card.appendChild(track);

      const grid = document.createElement("div");
      grid.className = "kpi-grid";
      const rows = [
        ["Burn (" + STATE.lookbackHours + "h)", fc.rate.toFixed(2) + "%/hr"],
        ["Window avg", fc.winAvg.toFixed(2) + "%/hr"],
        ["Burnout ETA", fc.zeroTs ? fmtDur(fc.secsToZero) + " (" + fmtDateTime(fc.zeroTs) + ")" : "∞"],
        ["Resets in", fc.rstIn > 0 ? fmtDur(fc.rstIn) : "N/A"],
        ["Remain at reset", fc.willExhaust ? "0% (" + fmtDur(fc.remainClock) + ")" : "~" + Math.round(fc.projAtReset) + "% (+" + fmtDur(fc.remainClock) + ")"],
      ];
      for (const [lbl, val] of rows) {
        const l = document.createElement("span"); l.className = "lbl"; l.textContent = lbl;
        const v = document.createElement("span"); v.className = "val"; v.textContent = val;
        grid.appendChild(l); grid.appendChild(v);
      }
      card.appendChild(grid);
      wrap.appendChild(card);
    }

    const cr = computeCreditsForecast(STATE.lookbackHours);
    if (cr) {
      const card = document.createElement("div");
      card.className = "card";
      const head = document.createElement("div");
      head.className = "card-head";
      const title = document.createElement("div");
      title.className = "card-title";
      const sw = document.createElement("span");
      sw.className = "swatch";
      sw.style.background = cssVar("--cred");
      title.appendChild(sw);
      title.appendChild(document.createTextNode("AI Credits"));
      const bdg = document.createElement("span");
      bdg.className = "badge " + (cr.rem < 250 ? "danger" : (cr.rate > 0.05 ? "warn" : "ok"));
      bdg.textContent = cr.rate > 0.05 ? "BURNING" : "IDLE";
      head.appendChild(title); head.appendChild(bdg);
      card.appendChild(head);

      const kv = document.createElement("div");
      kv.className = "kpi-val";
      kv.textContent = Math.round(cr.rem).toLocaleString() + " cr";
      card.appendChild(kv);

      const track = document.createElement("div");
      track.className = "bar-track";
      const fill = document.createElement("div");
      fill.className = "bar-fill";
      const pct = cr.baseline > 0 ? Math.min(100, (cr.rem / cr.baseline) * 100) : 100;
      fill.style.width = pct + "%";
      fill.style.background = cssVar("--cred");
      track.appendChild(fill);
      card.appendChild(track);

      const grid = document.createElement("div");
      grid.className = "kpi-grid";
      const rows = [
        ["Burn (" + STATE.lookbackHours + "h)", cr.rate.toFixed(1) + " cr/hr"],
        ["Cycle avg", cr.avgHr.toFixed(1) + " cr/hr"],
        ["Burned cycle", Math.round(cr.burnedCycle).toLocaleString() + " cr"],
        ["Runway", cr.zeroTs ? fmtDur(cr.secsToZero) + " (" + fmtDateTime(cr.zeroTs) + ")" : "∞"],
      ];
      for (const [lbl, val] of rows) {
        const l = document.createElement("span"); l.className = "lbl"; l.textContent = lbl;
        const v = document.createElement("span"); v.className = "val"; v.textContent = val;
        grid.appendChild(l); grid.appendChild(v);
      }
      card.appendChild(grid);
      wrap.appendChild(card);
    }
  }

  function renderQuotaChart(brushSt) {
    const canvas = document.getElementById("chartQuota");
    const { ctx, w, h } = setupCanvas(canvas);
    const pad = { l: 50, r: 18, t: 14, b: 28 };
    let [xMin, xMax] = activeTimeWindow();
    const showFc = document.getElementById("toggleForecast").checked;
    const showRst = document.getElementById("toggleResets").checked;
    const showBg = document.getElementById("toggleAgentBg").checked;

    let forecastExtend = 0;
    const latestForecasts = [];
    if (showFc && STATE.zoomMax === null) {
      for (const bid of BUCKET_ORDER) {
        if (!STATE.visibleBuckets.has(bid)) continue;
        const s = BUCKETS[bid];
        if (!s || !s.ts.length) continue;
        const fc = computeForecastAt(bid, s.ts.length - 1, STATE.lookbackHours);
        if (fc) {
          latestForecasts.push(fc);
          const horizon = fc.rstIn > 0 ? Math.min(fc.rstIn, 24 * 3600) : 5 * 3600;
          forecastExtend = Math.max(forecastExtend, horizon);
        }
      }
      const histSpan = Math.max(3600, xMax - xMin);
      forecastExtend = Math.min(forecastExtend, Math.max(5 * 3600, histSpan * 0.28));
    }
    const plotXMax = xMax + forecastExtend;
    const { plotW, plotH } = drawAxes(ctx, pad, w, h, xMin, plotXMax, 0, 100, v => Math.round(v) + "%", true);

    const tx = t => pad.l + ((t - xMin) / Math.max(1, plotXMax - xMin)) * plotW;
    const ty = y => pad.t + (1 - Math.max(0, Math.min(100, y)) / 100) * plotH;

    // Optional active-agent shading
    if (showBg && POLLS.ts.length > 1) {
      ctx.fillStyle = "rgba(56, 189, 248, 0.07)";
      for (let i = 0; i < POLLS.ts.length; i++) {
        const t = POLLS.ts[i];
        if (t < xMin || t > xMax) continue;
        const act = (POLLS.agy_h[i] || 0) + (POLLS.agy_i[i] || 0) + (POLLS.aw[i] || 0) + (POLLS.oc[i] || 0);
        if (act > 0) {
          const x0 = tx(t);
          const nextT = i + 1 < POLLS.ts.length ? Math.min(POLLS.ts[i + 1], t + 1200) : t + 900;
          const x1 = tx(Math.min(xMax, nextT));
          ctx.fillRect(x0, pad.t, Math.max(1.5, x1 - x0), plotH);
        }
      }
    }

    // Vertical NOW line if forecasting into future
    if (forecastExtend > 0) {
      ctx.save();
      ctx.strokeStyle = cssVar("--muted");
      ctx.setLineDash([3, 3]);
      ctx.beginPath();
      ctx.moveTo(tx(xMax), pad.t);
      ctx.lineTo(tx(xMax), pad.t + plotH);
      ctx.stroke();
      ctx.restore();
    }

    // Draw each visible bucket
    for (const bid of BUCKET_ORDER) {
      if (!STATE.visibleBuckets.has(bid)) continue;
      const s = BUCKETS[bid];
      if (!s || !s.ts.length) continue;
      const col = bucketColor(bid);
      ctx.strokeStyle = col;
      ctx.lineWidth = bid.includes("5h") ? 2.1 : 2.3;
      ctx.beginPath();
      let started = false;
      for (let i = 0; i < s.ts.length; i++) {
        const t = s.ts[i];
        if (t < xMin || t > xMax) continue;
        const resetBreak = i > 0 && (
          s.is_reset[i] === 1 ||
          (s.rem[i] - s.rem[i - 1]) > 5.0 ||
          (s.ts[i] - s.ts[i - 1]) > 7200
        );
        if (resetBreak) {
          if (showRst && (s.is_reset[i] === 1 || (s.rem[i] - s.rem[i - 1]) > 5.0)) {
            ctx.stroke();
            ctx.save();
            ctx.strokeStyle = col;
            ctx.globalAlpha = 0.28;
            ctx.setLineDash([2, 3]);
            ctx.beginPath();
            ctx.moveTo(tx(t), pad.t);
            ctx.lineTo(tx(t), pad.t + plotH);
            ctx.stroke();
            ctx.restore();
            ctx.strokeStyle = col;
            ctx.beginPath();
          }
          started = false;
        }
        const px = tx(t), py = ty(s.rem[i]);
        if (!started) { ctx.moveTo(px, py); started = true; }
        else ctx.lineTo(px, py);
      }
      ctx.stroke();
    }

    // Dashed forecast trajectories
    if (showFc && forecastExtend > 0) {
      for (const fc of latestForecasts) {
        const col = fc.willExhaust ? cssVar("--danger") : bucketColor(fc.bid);
        ctx.save();
        ctx.strokeStyle = col;
        ctx.lineWidth = 2;
        ctx.setLineDash([6, 4]);
        ctx.beginPath();
        const t0 = fc.ts;
        const endHorizon = fc.rstTs ? Math.min(plotXMax, fc.rstTs) : plotXMax;
        ctx.moveTo(tx(t0), ty(fc.rem));
        if (fc.zeroTs && fc.zeroTs <= endHorizon) {
          ctx.lineTo(tx(fc.zeroTs), ty(0));
          ctx.lineTo(tx(endHorizon), ty(0));
        } else {
          const dtH = (endHorizon - t0) / 3600;
          const endY = Math.max(0, fc.rem - fc.rate * dtH);
          ctx.lineTo(tx(endHorizon), ty(endY));
        }
        ctx.stroke();
        ctx.restore();
      }
    }

    drawBrushOverlay(ctx, brushSt, pad, h);

    attachTimeInteraction(canvas, {
      pad, xMin, xMax: plotXMax,
      onRender: renderQuotaChart,
      onHover: (cx, cy, tVal) => {
        const rows = [];
        for (const bid of BUCKET_ORDER) {
          if (!STATE.visibleBuckets.has(bid)) continue;
          const s = BUCKETS[bid];
          if (!s || !s.ts.length) continue;
          const idx = nearestIdx(s.ts, tVal);
          if (idx >= 0 && Math.abs(s.ts[idx] - tVal) <= Math.max(3600, (plotXMax - xMin) * 0.05)) {
            const bVal = s.burn[idx] !== null ? " (" + s.burn[idx].toFixed(1) + "%/h)" : "";
            rows.push([bucketLabel(bid), s.rem[idx].toFixed(2) + "%" + bVal, bucketColor(bid)]);
          }
        }
        if (POLLS.ts.length) {
          const pi = nearestIdx(POLLS.ts, tVal);
          if (pi >= 0 && Math.abs(POLLS.ts[pi] - tVal) <= 3600) {
            const act = (POLLS.agy_h[pi] || 0) + (POLLS.agy_i[pi] || 0) + (POLLS.aw[pi] || 0);
            rows.push(["Agents (agy/aw)", String(act), cssVar("--muted")]);
          }
        }
        if (rows.length) showTooltip(cx, cy, fmtDateTime(tVal), rows);
        else hideTooltip();
      },
    });
  }

  function renderBurnChart(brushSt) {
    const canvas = document.getElementById("chartBurn");
    const { ctx, w, h } = setupCanvas(canvas);
    const pad = { l: 54, r: 18, t: 14, b: 28 };
    const [xMin, xMax] = activeTimeWindow();

    // Compute rolling pooled-OLS burn curves for visible buckets
    const curves = {};
    let yPeak = 5;
    for (const bid of BUCKET_ORDER) {
      if (!STATE.visibleBuckets.has(bid)) continue;
      const s = BUCKETS[bid];
      if (!s || !s.ts.length) continue;
      const pts = [];
      const lbSecs = STATE.lookbackHours * 3600;
      const stride = Math.max(1, Math.floor(s.ts.length / 400));
      for (let i = 0; i < s.ts.length; i += stride) {
        const t = s.ts[i];
        if (t < xMin || t > xMax) continue;
        // Fast local pooled OLS in [t - lbSecs, t]
        let start = i;
        while (start > 0 && t - s.ts[start - 1] <= lbSecs) start--;
        let num = 0, den = 0;
        let seg = [start];
        for (let j = start + 1; j <= i; j++) {
          const rst = s.is_reset[j] === 1 || (s.rem[j] - s.rem[j - 1]) > 5.0;
          if (rst) {
            if (seg.length >= 2 && s.ts[seg[seg.length - 1]] - s.ts[seg[0]] >= 60) {
              let mt = 0, my = 0;
              for (const k of seg) { mt += s.ts[k]; my += s.rem[k]; }
              mt /= seg.length; my /= seg.length;
              for (const k of seg) { const dt = s.ts[k] - mt; num += dt * (s.rem[k] - my); den += dt * dt; }
            }
            seg = [j];
          } else {
            seg.push(j);
          }
        }
        if (seg.length >= 2 && s.ts[seg[seg.length - 1]] - s.ts[seg[0]] >= 60) {
          let mt = 0, my = 0;
          for (const k of seg) { mt += s.ts[k]; my += s.rem[k]; }
          mt /= seg.length; my /= seg.length;
          for (const k of seg) { const dt = s.ts[k] - mt; num += dt * (s.rem[k] - my); den += dt * dt; }
        }
        const rate = den > 1e-9 ? Math.max(0, -(num / den) * 3600) : (s.burn[i] || 0);
        pts.push([t, rate]);
        if (rate > yPeak) yPeak = rate;
        if (s.burn[i] !== null && s.burn[i] > yPeak && s.burn[i] < 150) yPeak = Math.max(yPeak, s.burn[i] * 0.8);
      }
      curves[bid] = pts;
    }

    const yMax = Math.ceil((yPeak * 1.15) / 5) * 5;
    const { plotW, plotH } = drawAxes(ctx, pad, w, h, xMin, xMax, 0, yMax, v => v.toFixed(0) + "%/h", true);
    const tx = t => pad.l + ((t - xMin) / Math.max(1, xMax - xMin)) * plotW;
    const ty = y => pad.t + (1 - Math.max(0, Math.min(yMax, y)) / yMax) * plotH;

    for (const bid of Object.keys(curves)) {
      const col = bucketColor(bid);
      const s = BUCKETS[bid];
      // Subtle step-burn dots
      ctx.fillStyle = col;
      ctx.globalAlpha = 0.25;
      for (let i = 0; i < s.ts.length; i++) {
        const t = s.ts[i];
        const bv = s.burn[i];
        if (t < xMin || t > xMax || bv === null || bv <= 0 || bv > yMax) continue;
        ctx.fillRect(tx(t) - 1.5, ty(bv) - 1.5, 3, 3);
      }
      ctx.globalAlpha = 1;
      // Smooth rolling curve
      const pts = curves[bid];
      ctx.strokeStyle = col;
      ctx.lineWidth = 2;
      ctx.beginPath();
      for (let i = 0; i < pts.length; i++) {
        const px = tx(pts[i][0]), py = ty(pts[i][1]);
        if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
      }
      ctx.stroke();
    }

    drawBrushOverlay(ctx, brushSt, pad, h);
    attachTimeInteraction(canvas, {
      pad, xMin, xMax,
      onRender: renderBurnChart,
      onHover: (cx, cy, tVal) => {
        const rows = [];
        for (const bid of Object.keys(curves)) {
          const pts = curves[bid];
          if (!pts.length) continue;
          const idx = nearestIdx(pts.map(p => p[0]), tVal);
          if (idx >= 0) {
            rows.push([bucketLabel(bid) + " (" + STATE.lookbackHours + "h)", pts[idx][1].toFixed(2) + "%/hr", bucketColor(bid)]);
          }
        }
        if (rows.length) showTooltip(cx, cy, fmtDateTime(tVal), rows);
        else hideTooltip();
      },
    });
  }

  // ---- TAB 2: TIME-TRAVEL PREDICTIONS & BACKTEST ----
  function renderSimChart() {
    const bid = STATE.simBucket;
    const s = BUCKETS[bid];
    const canvas = document.getElementById("chartSim");
    const { ctx, w, h } = setupCanvas(canvas);
    const pad = { l: 50, r: 18, t: 14, b: 28 };
    if (!s || !s.ts.length) {
      ctx.fillStyle = cssVar("--muted");
      ctx.fillText("No samples for " + bid, 20, 30);
      return;
    }

    const slider = document.getElementById("simOriginSlider");
    slider.max = String(s.ts.length - 1);
    if (STATE.simOriginIdx === null || STATE.simOriginIdx >= s.ts.length) {
      STATE.simOriginIdx = Math.max(0, Math.floor(s.ts.length * 0.7));
    }
    slider.value = String(STATE.simOriginIdx);
    const originIdx = STATE.simOriginIdx;
    const originTs = s.ts[originIdx];
    document.getElementById("simOriginLabel").textContent = fmtDateTime(originTs) + " (#" + (originIdx + 1) + "/" + s.ts.length + ")";

    const winSecs = bucketWindowSecs(bid);
    const spanBack = Math.min(Math.max(STATE.lookbackHours * 3600 * 1.5, 4 * 3600), bid.includes("weekly") ? 48 * 3600 : 8 * 3600);
    const spanFwd = bid.includes("weekly") ? 72 * 3600 : 6 * 3600;
    const xMin = Math.max(s.ts[0], originTs - spanBack);
    const xMax = Math.max(originTs + spanFwd, Math.min(s.ts[s.ts.length - 1], originTs + spanFwd));

    const { plotW, plotH } = drawAxes(ctx, pad, w, h, xMin, xMax, 0, 100, v => Math.round(v) + "%", true);
    const tx = t => pad.l + ((t - xMin) / Math.max(1, xMax - xMin)) * plotW;
    const ty = y => pad.t + (1 - Math.max(0, Math.min(100, y)) / 100) * plotH;

    // Lookback shaded band
    const lbStart = Math.max(xMin, originTs - STATE.lookbackHours * 3600);
    ctx.fillStyle = "rgba(56, 189, 248, 0.09)";
    ctx.fillRect(tx(lbStart), pad.t, tx(originTs) - tx(lbStart), plotH);

    // Actual curve (past = solid bright, future = solid semi-bold)
    const col = bucketColor(bid);
    ctx.strokeStyle = col;
    ctx.lineWidth = 2.4;
    ctx.beginPath();
    let started = false;
    for (let i = 0; i < s.ts.length; i++) {
      const t = s.ts[i];
      if (t < xMin || t > xMax) continue;
      if (i > 0 && (s.is_reset[i] === 1 || (s.rem[i] - s.rem[i - 1]) > 5.0)) started = false;
      const px = tx(t), py = ty(s.rem[i]);
      if (!started) { ctx.moveTo(px, py); started = true; } else ctx.lineTo(px, py);
    }
    ctx.stroke();

    // Origin marker
    ctx.save();
    ctx.strokeStyle = cssVar("--text");
    ctx.lineWidth = 1.5;
    ctx.setLineDash([4, 3]);
    ctx.beginPath();
    ctx.moveTo(tx(originTs), pad.t);
    ctx.lineTo(tx(originTs), pad.t + plotH);
    ctx.stroke();
    ctx.restore();

    const compareAll = document.getElementById("simCompareAll").checked;
    const candidateHours = compareAll
      ? Array.from(new Set([1, 2, 4, 8, STATE.lookbackHours])).sort((a, b) => a - b)
      : [STATE.lookbackHours];
    const palette = ["#fb7185", "#f59e0b", "#34d399", "#a78bfa", "#38bdf8"];

    const readout = document.getElementById("simReadout");
    readout.textContent = "";

    // Find actual minimum remaining before reset after originIdx
    let actualMin = s.rem[originIdx];
    const origRst = s.reset_ts[originIdx];
    for (let j = originIdx + 1; j < s.ts.length; j++) {
      const shifted = origRst !== null && s.reset_ts[j] !== null && Math.abs(s.reset_ts[j] - origRst) > 120;
      if (s.is_reset[j] === 1 || shifted || (s.rem[j] - s.rem[j - 1]) > 5.0) break;
      if (s.rem[j] < actualMin) actualMin = s.rem[j];
    }

    candidateHours.forEach((hrs, idx) => {
      const fc = computeForecastAt(bid, originIdx, hrs);
      if (!fc) return;
      const lineCol = hrs === STATE.lookbackHours ? cssVar("--ok") : palette[idx % palette.length];
      ctx.save();
      ctx.strokeStyle = lineCol;
      ctx.lineWidth = hrs === STATE.lookbackHours ? 2.6 : 1.6;
      ctx.setLineDash([7, 4]);
      ctx.beginPath();
      ctx.moveTo(tx(originTs), ty(fc.rem));
      const endT = fc.rstTs ? Math.min(xMax, fc.rstTs) : xMax;
      if (fc.zeroTs && fc.zeroTs <= endT) {
        ctx.lineTo(tx(fc.zeroTs), ty(0));
        ctx.lineTo(tx(endT), ty(0));
      } else {
        const endY = Math.max(0, fc.rem - fc.rate * ((endT - originTs) / 3600));
        ctx.lineTo(tx(endT), ty(endY));
      }
      ctx.stroke();
      ctx.restore();

      const card = document.createElement("div");
      card.className = "card";
      card.style.borderColor = hrs === STATE.lookbackHours ? cssVar("--accent") : cssVar("--border");
      const err = fc.projAtReset - actualMin;
      const hd = document.createElement("div");
      hd.className = "card-head";
      const t = document.createElement("div");
      t.className = "card-title";
      const sw = document.createElement("span");
      sw.className = "swatch";
      sw.style.background = lineCol;
      t.appendChild(sw);
      t.appendChild(document.createTextNode(hrs + "h Lookback" + (hrs === STATE.lookbackHours ? " (selected)" : "")));
      hd.appendChild(t);
      card.appendChild(hd);
      const g = document.createElement("div");
      g.className = "kpi-grid";
      const rows = [
        ["Est. Burn", fc.rate.toFixed(2) + "%/hr"],
        ["Est. 0% ETA", fc.zeroTs ? fmtDur(fc.secsToZero) : "∞"],
        ["Pred Remain@Reset", fc.projAtReset.toFixed(1) + "%"],
        ["Actual Min After", actualMin.toFixed(1) + "%"],
        ["Error (+ opt)", (err >= 0 ? "+" : "") + err.toFixed(1) + "%"],
      ];
      for (const [k, v] of rows) {
        const l = document.createElement("span"); l.className = "lbl"; l.textContent = k;
        const val = document.createElement("span"); val.className = "val"; val.textContent = v;
        g.appendChild(l); g.appendChild(val);
      }
      card.appendChild(g);
      readout.appendChild(card);
    });

    attachTimeInteraction(canvas, {
      pad, xMin, xMax, allowZoom: false,
      onClickTime: (tClick) => {
        const idx = nearestIdx(s.ts, tClick);
        if (idx >= 0) {
          STATE.simOriginIdx = idx;
          renderSimChart();
        }
      },
      onHover: (cx, cy, tVal) => {
        const idx = nearestIdx(s.ts, tVal);
        if (idx >= 0) {
          showTooltip(cx, cy, fmtDateTime(s.ts[idx]) + " (click to set origin)", [
            [bucketLabel(bid), s.rem[idx].toFixed(2) + "%", col],
            ["Step burn", s.burn[idx] !== null ? s.burn[idx].toFixed(2) + "%/hr" : "--", cssVar("--muted")],
          ]);
        }
      },
    });
  }

  function renderBacktestAndScatter() {
    const bid = STATE.simBucket;
    const s = BUCKETS[bid];
    const tbody = document.querySelector("#backtestTable tbody");
    tbody.textContent = "";
    document.getElementById("scatterWinLbl").textContent = STATE.lookbackHours + "h";

    const completedWins = WINDOWS.filter(w => w.bucket === bid && w.completed === 1 && w.samples >= 3);
    if (!s || !completedWins.length) {
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 6;
      td.className = "empty-note";
      td.textContent = "No completed windows available yet for " + bucketLabel(bid) + ".";
      tr.appendChild(td);
      tbody.appendChild(tr);
      const canvas = document.getElementById("chartScatter");
      setupCanvas(canvas);
      return;
    }

    const candidates = [1, 2, 4, 6, 12];
    if (!candidates.includes(STATE.lookbackHours)) candidates.push(STATE.lookbackHours);
    candidates.sort((a, b) => a - b);

    const stats = [];
    const scatterPts = [];

    for (const hrs of candidates) {
      let n = 0, sumAbs = 0, sumBias = 0, sumSq = 0, actZero = 0, hitZero = 0;
      for (const win of completedWins) {
        // Sample evenly up to 12 origins per window to keep backtest instant
        const step = Math.max(1, Math.floor((win.end_idx - win.start_idx) / 12));
        for (let i = win.start_idx + 1; i < win.end_idx; i += step) {
          const fc = computeForecastAt(bid, i, hrs);
          if (!fc) continue;
          const err = fc.projAtReset - win.min_rem;
          n++;
          sumAbs += Math.abs(err);
          sumBias += err;
          sumSq += err * err;
          if (win.hit_zero) {
            actZero++;
            if (fc.willExhaust) hitZero++;
          }
          if (hrs === STATE.lookbackHours) {
            scatterPts.push({ pred: fc.projAtReset, actual: win.min_rem, ts: s.ts[i], rstIn: fc.rstIn });
          }
        }
      }
      stats.push({
        label: hrs + "h Pooled OLS" + (hrs === STATE.lookbackHours ? " *" : ""),
        n,
        mae: n ? sumAbs / n : null,
        bias: n ? sumBias / n : null,
        rmse: n ? Math.sqrt(sumSq / n) : null,
        recall: actZero ? (100 * hitZero / actZero) : null,
      });
    }

    // Recorded collector forecast column comparison
    let rn = 0, rAbs = 0, rBias = 0, rSq = 0, rActZero = 0, rHitZero = 0;
    for (const win of completedWins) {
      for (let i = win.start_idx + 1; i < win.end_idx; i++) {
        const rp = s.rec_proj[i];
        if (rp === null || rp === undefined) continue;
        const err = rp - win.min_rem;
        rn++;
        rAbs += Math.abs(err);
        rBias += err;
        rSq += err * err;
        if (win.hit_zero) { rActZero++; if (rp <= 0.05) rHitZero++; }
      }
    }
    if (rn > 0) {
      stats.push({
        label: "Recorded Collector Forecast",
        n: rn,
        mae: rAbs / rn,
        bias: rBias / rn,
        rmse: Math.sqrt(rSq / rn),
        recall: rActZero ? (100 * rHitZero / rActZero) : null,
      });
    }

    let bestMae = Infinity;
    for (const st of stats) if (st.mae !== null && st.mae < bestMae) bestMae = st.mae;

    for (const st of stats) {
      const tr = document.createElement("tr");
      if (st.mae !== null && Math.abs(st.mae - bestMae) < 1e-6) tr.className = "best-row";
      const cells = [
        [st.label, ""],
        [String(st.n), "num"],
        [st.mae !== null ? st.mae.toFixed(2) + "%" : "--", "num"],
        [st.bias !== null ? (st.bias >= 0 ? "+" : "") + st.bias.toFixed(2) + "%" : "--", "num"],
        [st.rmse !== null ? st.rmse.toFixed(2) + "%" : "--", "num"],
        [st.recall !== null ? st.recall.toFixed(0) + "%" : "N/A", "num"],
      ];
      for (const [txt, cls] of cells) {
        const td = document.createElement("td");
        if (cls) td.className = cls;
        td.textContent = txt;
        tr.appendChild(td);
      }
      tbody.appendChild(tr);
    }

    // Scatter plot: Predicted (X) vs Actual Min Remaining (Y)
    const canvas = document.getElementById("chartScatter");
    const { ctx, w, h } = setupCanvas(canvas);
    const pad = { l: 48, r: 18, t: 14, b: 30 };
    const { plotW, plotH } = drawAxes(ctx, pad, w, h, 0, 100, 0, 100, v => Math.round(v) + "%", false);
    const px = v => pad.l + (Math.max(0, Math.min(100, v)) / 100) * plotW;
    const py = v => pad.t + (1 - Math.max(0, Math.min(100, v)) / 100) * plotH;

    // Ideal y = x diagonal
    ctx.save();
    ctx.strokeStyle = cssVar("--muted");
    ctx.setLineDash([4, 4]);
    ctx.beginPath();
    ctx.moveTo(px(0), py(0));
    ctx.lineTo(px(100), py(100));
    ctx.stroke();
    ctx.restore();

    ctx.fillStyle = bucketColor(bid);
    ctx.globalAlpha = 0.65;
    for (const pt of scatterPts) {
      ctx.beginPath();
      ctx.arc(px(pt.pred), py(pt.actual), 3.3, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.globalAlpha = 1;
  }

  // ---- TAB 3: HEATMAP & WINDOWS ----
  function renderHeatmap() {
    const bid = STATE.hmBucket;
    const metric = STATE.hmMetric;
    const s = BUCKETS[bid];
    const container = document.getElementById("heatmapContainer");
    container.textContent = "";
    if (!s || !s.ts.length) {
      const emp = document.createElement("div");
      emp.className = "empty-note";
      emp.textContent = "No samples for " + bucketLabel(bid);
      container.appendChild(emp);
      return;
    }
    const [xMin, xMax] = activeTimeWindow();
    const cells = Array.from({ length: 7 }, () =>
      Array.from({ length: 24 }, () => ({ n: 0, sumBurn: 0, peakBurn: 0, active: 0, sumAgents: 0 }))
    );

    for (let i = 0; i < s.ts.length; i++) {
      const t = s.ts[i];
      if (t < xMin || t > xMax) continue;
      const d = new Date(t * 1000);
      const dow = (d.getDay() + 6) % 7; // Mon=0..Sun=6
      const hr = d.getHours();
      const c = cells[dow][hr];
      c.n++;
      const b = s.burn[i];
      if (s.is_reset[i] === 0 && b !== null) {
        c.sumBurn += b;
        if (b > c.peakBurn) c.peakBurn = b;
        if (b > 0.05) c.active++;
      }
      if (POLLS.ts.length) {
        const pi = nearestIdx(POLLS.ts, t);
        if (pi >= 0 && Math.abs(POLLS.ts[pi] - t) < 600) {
          c.sumAgents += (POLLS.agy_h[pi] || 0) + (POLLS.agy_i[pi] || 0) + (POLLS.aw[pi] || 0) + (POLLS.oc[pi] || 0);
        }
      }
    }

    let maxVal = 0.01;
    const valOf = c => {
      if (!c.n) return 0;
      if (metric === "mean_burn") return c.sumBurn / c.n;
      if (metric === "peak_burn") return c.peakBurn;
      if (metric === "duty") return (100 * c.active) / c.n;
      return c.sumAgents / c.n;
    };
    for (let d = 0; d < 7; d++) for (let h = 0; h < 24; h++) maxVal = Math.max(maxVal, valOf(cells[d][h]));

    const grid = document.createElement("div");
    grid.className = "heatmap-grid";
    const corner = document.createElement("div");
    corner.className = "hm-hdr";
    corner.textContent = "Day";
    grid.appendChild(corner);
    for (let h = 0; h < 24; h++) {
      const hh = document.createElement("div");
      hh.className = "hm-hdr";
      hh.textContent = String(h).padStart(2, "0");
      grid.appendChild(hh);
    }

    const days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
    for (let d = 0; d < 7; d++) {
      const dl = document.createElement("div");
      dl.className = "hm-day";
      dl.textContent = days[d];
      grid.appendChild(dl);
      for (let h = 0; h < 24; h++) {
        const c = cells[d][h];
        const v = valOf(c);
        const intensity = c.n ? Math.min(1, v / maxVal) : 0;
        const cell = document.createElement("div");
        cell.className = "hm-cell";
        if (c.n === 0) {
          cell.style.background = "var(--surface2)";
          cell.style.color = "var(--muted)";
          cell.textContent = "·";
        } else {
          const alpha = 0.14 + 0.78 * intensity;
          cell.style.background = "rgba(34, 211, 238, " + alpha.toFixed(2) + ")";
          cell.style.color = intensity > 0.55 ? "#04131c" : "var(--text)";
          cell.textContent = v >= 10 ? Math.round(v) : (v >= 0.1 ? v.toFixed(1) : "0");
        }
        cell.addEventListener("mousemove", (e) => {
          showTooltip(e.clientX, e.clientY, days[d] + " " + String(h).padStart(2, "0") + ":00-" + String(h).padStart(2, "0") + ":59", [
            ["Samples", String(c.n)],
            ["Mean burn", c.n ? (c.sumBurn / c.n).toFixed(2) + "%/hr" : "--"],
            ["Peak burn", c.n ? c.peakBurn.toFixed(2) + "%/hr" : "--"],
            ["Active duty", c.n ? ((100 * c.active) / c.n).toFixed(0) + "%" : "--"],
            ["Avg agents", c.n ? (c.sumAgents / c.n).toFixed(2) : "--"],
          ]);
        });
        cell.addEventListener("mouseleave", hideTooltip);
        grid.appendChild(cell);
      }
    }
    container.appendChild(grid);
  }

  function renderWindowsTable() {
    const tbody = document.querySelector("#windowsTable tbody");
    tbody.textContent = "";
    const filtered = WINDOWS.filter(w => {
      if (STATE.winBucket !== "all" && w.bucket !== STATE.winBucket) return false;
      if (STATE.winZeroOnly && !w.hit_zero) return false;
      return true;
    });
    if (!filtered.length) {
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 9;
      td.className = "empty-note";
      td.textContent = "No matching quota windows.";
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }
    for (const w of filtered.slice(0, 250)) {
      const tr = document.createElement("tr");
      tr.className = "clickable";
      tr.addEventListener("click", () => {
        STATE.zoomMin = Math.max(allTimeBounds()[0], w.start_ts - 1800);
        STATE.zoomMax = Math.min(allTimeBounds()[1], w.end_ts + 1800);
        syncZoomUI();
        switchTab("overview");
      });
      const vals = [
        [bucketLabel(w.bucket), ""],
        [fmtDateTime(w.start_ts), "mono"],
        [w.reset_ts ? fmtDateTime(w.reset_ts) : "--", "mono"],
        [String(w.samples), "num"],
        [w.max_rem.toFixed(1) + "%", "num"],
        [w.min_rem.toFixed(1) + "%", "num"],
        [w.burned.toFixed(1) + "%", "num"],
        [w.peak_burn.toFixed(1) + "%/h", "num"],
        [w.hit_zero ? "HIT 0%" : (w.completed ? "Completed" : "Active"), ""],
      ];
      vals.forEach(([txt, cls], idx) => {
        const td = document.createElement("td");
        if (cls) td.className = cls;
        if (idx === 8) {
          const b = document.createElement("span");
          b.className = "badge " + (w.hit_zero ? "danger" : (w.completed ? "muted" : "ok"));
          b.textContent = txt;
          td.appendChild(b);
        } else {
          td.textContent = txt;
        }
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    }
  }

  // ---- TAB 4: AGENTS & MODELS ----
  function renderAgentsChart(brushSt) {
    const canvas = document.getElementById("chartAgents");
    const { ctx, w, h } = setupCanvas(canvas);
    const pad = { l: 48, r: 48, t: 14, b: 28 };
    const [xMin, xMax] = activeTimeWindow();
    if (!POLLS.ts.length) return;

    let maxAgents = 2, maxLoad = 2;
    const indices = [];
    for (let i = 0; i < POLLS.ts.length; i++) {
      const t = POLLS.ts[i];
      if (t < xMin || t > xMax) continue;
      indices.push(i);
      const tot = (POLLS.agy_h[i] || 0) + (POLLS.agy_i[i] || 0) + (POLLS.oc[i] || 0) + (POLLS.codex[i] || 0) + (POLLS.kiro[i] || 0) + (POLLS.aw[i] || 0);
      if (tot > maxAgents) maxAgents = tot;
      if (POLLS.load[i] !== null && POLLS.load[i] > maxLoad) maxLoad = POLLS.load[i];
    }
    const yMax = Math.ceil(maxAgents * 1.2);
    const { plotW, plotH } = drawAxes(ctx, pad, w, h, xMin, xMax, 0, yMax, v => String(Math.round(v)), true);
    const tx = t => pad.l + ((t - xMin) / Math.max(1, xMax - xMin)) * plotW;
    const ty = y => pad.t + (1 - Math.max(0, Math.min(yMax, y)) / yMax) * plotH;
    const tyLoad = y => pad.t + (1 - Math.max(0, Math.min(maxLoad * 1.1, y)) / (maxLoad * 1.1)) * plotH;

    const layers = [
      ["agy_h", "#22d3ee"],
      ["agy_i", "#60a5fa"],
      ["aw",    "#34d399"],
      ["oc",    "#f472b6"],
      ["codex", "#c084fc"],
      ["kiro",  "#fbbf24"],
    ];
    const barW = Math.max(2, Math.min(10, plotW / Math.max(20, indices.length)));
    for (const i of indices) {
      const x = tx(POLLS.ts[i]) - barW / 2;
      let acc = 0;
      for (const [k, col] of layers) {
        const v = POLLS[k][i] || 0;
        if (v <= 0) continue;
        const y0 = ty(acc);
        const y1 = ty(acc + v);
        ctx.fillStyle = col;
        ctx.fillRect(x, y1, barW, Math.max(1, y0 - y1));
        acc += v;
      }
    }

    // Host 1m load line (right scale)
    ctx.strokeStyle = cssVar("--warn");
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    let started = false;
    for (const i of indices) {
      if (POLLS.load[i] === null) continue;
      const px = tx(POLLS.ts[i]), py = tyLoad(POLLS.load[i]);
      if (!started) { ctx.moveTo(px, py); started = true; } else ctx.lineTo(px, py);
    }
    ctx.stroke();

    drawBrushOverlay(ctx, brushSt, pad, h);
    attachTimeInteraction(canvas, {
      pad, xMin, xMax,
      onRender: renderAgentsChart,
      onHover: (cx, cy, tVal) => {
        const i = nearestIdx(POLLS.ts, tVal);
        if (i < 0) return;
        const rows = [
          ["agy headless / interactive", (POLLS.agy_h[i] || 0) + " / " + (POLLS.agy_i[i] || 0), "#22d3ee"],
          ["aw runner", String(POLLS.aw[i] || 0), "#34d399"],
          ["opencode / codex / kiro", (POLLS.oc[i] || 0) + " / " + (POLLS.codex[i] || 0) + " / " + (POLLS.kiro[i] || 0), "#f472b6"],
          ["Host 1m load", POLLS.load[i] !== null ? POLLS.load[i].toFixed(2) : "--", cssVar("--warn")],
          ["Models", (POLLS.models[i] && POLLS.models[i].length) ? POLLS.models[i].join(", ") : "(none)", cssVar("--muted")],
        ];
        showTooltip(cx, cy, fmtDateTime(POLLS.ts[i]), rows);
      },
    });
  }

  function renderModelsTable() {
    const tbody = document.querySelector("#modelsTable tbody");
    tbody.textContent = "";
    const [xMin, xMax] = activeTimeWindow();
    const agg = new Map();
    const g5 = BUCKETS["gemini-5h"];
    const gw = BUCKETS["gemini-weekly"];

    for (let i = 0; i < POLLS.ts.length; i++) {
      const t = POLLS.ts[i];
      if (t < xMin || t > xMax) continue;
      const mods = POLLS.models[i] || [];
      if (!mods.length) continue;
      let b5 = null, bw = null;
      if (g5 && g5.ts.length) {
        const k5 = nearestIdx(g5.ts, t);
        if (k5 >= 0 && Math.abs(g5.ts[k5] - t) < 300 && g5.is_reset[k5] === 0) b5 = g5.burn[k5];
      }
      if (gw && gw.ts.length) {
        const kw = nearestIdx(gw.ts, t);
        if (kw >= 0 && Math.abs(gw.ts[kw] - t) < 300 && gw.is_reset[kw] === 0) bw = gw.burn[kw];
      }
      for (const m of mods) {
        if (!agg.has(m)) agg.set(m, { n: 0, s5: 0, n5: 0, p5: 0, sw: 0, nw: 0 });
        const a = agg.get(m);
        a.n++;
        if (b5 !== null) { a.s5 += b5; a.n5++; if (b5 > a.p5) a.p5 = b5; }
        if (bw !== null) { a.sw += bw; a.nw++; }
      }
    }

    const sorted = Array.from(agg.entries()).sort((a, b) => b[1].n - a[1].n);
    if (!sorted.length) {
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 5;
      td.className = "empty-note";
      td.textContent = "No active model flags recorded in the selected time range.";
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }
    for (const [m, a] of sorted) {
      const tr = document.createElement("tr");
      const vals = [
        [m, "mono"],
        [String(a.n), "num"],
        [a.n5 ? (a.s5 / a.n5).toFixed(2) + "%/h" : "--", "num"],
        [a.n5 ? a.p5.toFixed(2) + "%/h" : "--", "num"],
        [a.nw ? (a.sw / a.nw).toFixed(2) + "%/h" : "--", "num"],
      ];
      for (const [txt, cls] of vals) {
        const td = document.createElement("td");
        if (cls) td.className = cls;
        td.textContent = txt;
        tr.appendChild(td);
      }
      tbody.appendChild(tr);
    }
  }

  // ---- TAB 5: CREDITS & RAW SAMPLES ----
  function renderCreditsChart() {
    const canvas = document.getElementById("chartCredits");
    const { ctx, w, h } = setupCanvas(canvas);
    const pad = { l: 58, r: 18, t: 14, b: 28 };
    if (!CREDITS.ts || !CREDITS.ts.length) {
      ctx.fillStyle = cssVar("--muted");
      ctx.font = "13px " + cssVar("--font-sans");
      ctx.fillText("No AI credits samples recorded yet.", 24, 40);
      return;
    }
    const [xMin, xMax] = activeTimeWindow();
    let yMax = 10;
    const vis = [];
    for (let i = 0; i < CREDITS.ts.length; i++) {
      if (CREDITS.ts[i] < xMin || CREDITS.ts[i] > xMax) continue;
      vis.push(i);
      if (CREDITS.rem[i] > yMax) yMax = CREDITS.rem[i];
    }
    yMax = Math.ceil((yMax * 1.15) / 50) * 50;
    const { plotW, plotH } = drawAxes(ctx, pad, w, h, xMin, xMax, 0, yMax, v => Math.round(v) + "c", true);
    const tx = t => pad.l + ((t - xMin) / Math.max(1, xMax - xMin)) * plotW;
    const ty = y => pad.t + (1 - Math.max(0, Math.min(yMax, y)) / yMax) * plotH;

    ctx.strokeStyle = cssVar("--cred");
    ctx.lineWidth = 2.4;
    ctx.beginPath();
    vis.forEach((i, k) => {
      const px = tx(CREDITS.ts[i]), py = ty(CREDITS.rem[i]);
      if (k === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    });
    ctx.stroke();

    for (const i of vis) {
      ctx.fillStyle = CREDITS.is_topup[i] ? cssVar("--ok") : cssVar("--cred");
      ctx.beginPath();
      ctx.arc(tx(CREDITS.ts[i]), ty(CREDITS.rem[i]), CREDITS.is_topup[i] ? 5 : 3, 0, Math.PI * 2);
      ctx.fill();
    }

    attachTimeInteraction(canvas, {
      pad, xMin, xMax,
      onRender: renderCreditsChart,
      onHover: (cx, cy, tVal) => {
        const idx = nearestIdx(CREDITS.ts, tVal);
        if (idx >= 0) {
          showTooltip(cx, cy, fmtDateTime(CREDITS.ts[idx]), [
            ["Remaining", CREDITS.rem[idx].toLocaleString() + " cr", cssVar("--cred")],
            ["Step burn", CREDITS.burn[idx] !== null ? CREDITS.burn[idx].toFixed(2) + " cr/hr" : "--"],
            ["Top-up", CREDITS.is_topup[idx] ? "Yes" : "No"],
          ]);
        }
      },
    });
  }

  function filteredRawRows() {
    const bid = STATE.rawBucket;
    const s = BUCKETS[bid];
    if (!s || !s.ts.length) return [];
    const [xMin, xMax] = activeTimeWindow();
    const out = [];
    for (let i = s.ts.length - 1; i >= 0; i--) {
      const t = s.ts[i];
      if (t < xMin || t > xMax) continue;
      if (STATE.rawResetsOnly && s.is_reset[i] !== 1) continue;
      if (STATE.rawMinBurn !== null && (s.burn[i] === null || s.burn[i] < STATE.rawMinBurn)) continue;
      out.push({
        ts: t,
        iso: new Date(t * 1000).toISOString(),
        bucket: bid,
        rem: s.rem[i],
        burn: s.burn[i],
        win_avg: s.win_avg[i],
        rec_proj: s.rec_proj[i],
        is_reset: s.is_reset[i],
      });
    }
    return out;
  }

  function renderRawTable() {
    const rows = filteredRawRows();
    const pageSize = 50;
    const totalPages = Math.max(1, Math.ceil(rows.length / pageSize));
    STATE.rawPage = Math.max(0, Math.min(STATE.rawPage, totalPages - 1));
    const slice = rows.slice(STATE.rawPage * pageSize, (STATE.rawPage + 1) * pageSize);

    const tbody = document.querySelector("#rawTable tbody");
    tbody.textContent = "";
    for (const r of slice) {
      const tr = document.createElement("tr");
      const cells = [
        [fmtDateTime(r.ts), "mono"],
        [bucketLabel(r.bucket), ""],
        [r.rem.toFixed(2) + "%", "num"],
        [r.burn !== null ? r.burn.toFixed(2) : "--", "num"],
        [r.win_avg !== null ? r.win_avg.toFixed(2) : "--", "num"],
        [r.rec_proj !== null ? r.rec_proj.toFixed(1) + "%" : "--", "num"],
        [r.is_reset ? "RESET" : "", ""],
      ];
      for (const [txt, cls] of cells) {
        const td = document.createElement("td");
        if (cls) td.className = cls;
        td.textContent = txt;
        tr.appendChild(td);
      }
      tbody.appendChild(tr);
    }
    document.getElementById("rawPageInfo").textContent =
      "Showing " + slice.length + " of " + rows.length + " samples (page " + (STATE.rawPage + 1) + "/" + totalPages + ")";
  }

  function downloadBlob(content, filename, mime) {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  // ---- Routing & Controls Wiring ----
  function syncZoomUI() {
    document.getElementById("resetZoomBtn").style.display =
      (STATE.zoomMin !== null && STATE.zoomMax !== null) ? "" : "none";
  }

  function switchTab(tab) {
    STATE.tab = tab;
    document.querySelectorAll(".tab-btn").forEach(b => b.classList.toggle("active", b.dataset.tab === tab));
    document.querySelectorAll(".view").forEach(v => v.classList.toggle("active", v.id === "view-" + tab));
    if (location.hash !== "#" + tab) history.replaceState(null, "", "#" + tab);
    renderActiveTab();
  }

  function renderActiveTab() {
    if (STATE.tab === "overview") {
      renderKpiCards();
      renderQuotaChart(null);
      renderBurnChart(null);
    } else if (STATE.tab === "predictions") {
      renderSimChart();
      renderBacktestAndScatter();
    } else if (STATE.tab === "heatmap") {
      renderHeatmap();
      renderWindowsTable();
    } else if (STATE.tab === "agents") {
      renderAgentsChart(null);
      renderModelsTable();
    } else if (STATE.tab === "credits") {
      renderCreditsChart();
      renderRawTable();
    }
  }

  function initUI() {
    const spanTxt = (META.first_ts && META.last_ts)
      ? fmtDateTime(META.first_ts, "date") + " -> " + fmtDateTime(META.last_ts)
      : "No samples";
    document.getElementById("metaSummary").textContent =
      (META.plan_tier || "AGY") + " · " + (META.ok_polls || 0) + " polls · " + spanTxt;

    // Bucket pills & dropdowns
    const pillsWrap = document.getElementById("bucketPills");
    const simSel = document.getElementById("simBucket");
    const hmSel = document.getElementById("hmBucket");
    const winSel = document.getElementById("winBucketFilter");
    const rawSel = document.getElementById("rawBucket");

    for (const bid of BUCKET_ORDER) {
      const pill = document.createElement("span");
      pill.className = "pill-toggle on";
      const sw = document.createElement("span");
      sw.className = "swatch";
      sw.style.background = bucketColor(bid);
      pill.appendChild(sw);
      pill.appendChild(document.createTextNode(bucketLabel(bid)));
      pill.addEventListener("click", () => {
        if (STATE.visibleBuckets.has(bid)) {
          if (STATE.visibleBuckets.size > 1) STATE.visibleBuckets.delete(bid);
        } else {
          STATE.visibleBuckets.add(bid);
        }
        pill.classList.toggle("on", STATE.visibleBuckets.has(bid));
        renderActiveTab();
      });
      pillsWrap.appendChild(pill);

      for (const sel of [simSel, hmSel, winSel, rawSel]) {
        const opt = document.createElement("option");
        opt.value = bid;
        opt.textContent = bucketLabel(bid);
        sel.appendChild(opt);
      }
    }

    // Tabs
    document.querySelectorAll(".tab-btn").forEach(btn => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    // Time range presets
    document.querySelectorAll("#rangePresets .btn[data-hours]").forEach(btn => {
      btn.addEventListener("click", () => {
        STATE.rangeHours = Number(btn.dataset.hours || 0);
        STATE.zoomMin = null;
        STATE.zoomMax = null;
        syncZoomUI();
        document.querySelectorAll("#rangePresets .btn[data-hours]").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        renderActiveTab();
      });
    });
    document.getElementById("resetZoomBtn").addEventListener("click", () => {
      STATE.zoomMin = null;
      STATE.zoomMax = null;
      syncZoomUI();
      renderActiveTab();
    });

    // Lookback slider
    const lbSlider = document.getElementById("lookbackSlider");
    const defaultIdx = Math.max(0, LOOKBACK_STEPS.indexOf(STATE.lookbackHours));
    lbSlider.value = String(defaultIdx >= 0 ? defaultIdx : 3);
    document.getElementById("lookbackLabel").textContent = STATE.lookbackHours + "h";
    lbSlider.addEventListener("input", () => {
      STATE.lookbackHours = LOOKBACK_STEPS[Number(lbSlider.value)] || 4;
      document.getElementById("lookbackLabel").textContent = STATE.lookbackHours + "h";
      renderActiveTab();
    });

    // Overview checkboxes
    for (const id of ["toggleForecast", "toggleResets", "toggleAgentBg"]) {
      document.getElementById(id).addEventListener("change", () => renderQuotaChart(null));
    }

    // Predictions controls
    simSel.addEventListener("change", () => {
      STATE.simBucket = simSel.value;
      STATE.simOriginIdx = null;
      renderSimChart();
      renderBacktestAndScatter();
    });
    document.getElementById("simCompareAll").addEventListener("change", renderSimChart);
    document.getElementById("simOriginSlider").addEventListener("input", (e) => {
      STATE.simOriginIdx = Number(e.target.value);
      renderSimChart();
    });

    // Heatmap & windows controls
    hmSel.addEventListener("change", () => { STATE.hmBucket = hmSel.value; renderHeatmap(); });
    document.getElementById("hmMetric").addEventListener("change", (e) => { STATE.hmMetric = e.target.value; renderHeatmap(); });
    winSel.addEventListener("change", () => { STATE.winBucket = winSel.value; renderWindowsTable(); });
    document.getElementById("winZeroOnly").addEventListener("change", (e) => { STATE.winZeroOnly = e.target.checked; renderWindowsTable(); });

    // Raw samples & export
    rawSel.addEventListener("change", () => { STATE.rawBucket = rawSel.value; STATE.rawPage = 0; renderRawTable(); });
    document.getElementById("rawResetsOnly").addEventListener("change", (e) => { STATE.rawResetsOnly = e.target.checked; STATE.rawPage = 0; renderRawTable(); });
    document.getElementById("rawMinBurn").addEventListener("input", (e) => {
      const v = parseFloat(e.target.value);
      STATE.rawMinBurn = isFinite(v) ? v : null;
      STATE.rawPage = 0;
      renderRawTable();
    });
    document.getElementById("rawPrev").addEventListener("click", () => { STATE.rawPage = Math.max(0, STATE.rawPage - 1); renderRawTable(); });
    document.getElementById("rawNext").addEventListener("click", () => { STATE.rawPage += 1; renderRawTable(); });
    document.getElementById("btnExportCsv").addEventListener("click", () => {
      const rows = filteredRawRows();
      const hdr = "ts_iso,bucket,remaining_pct,step_burn_pct_per_hr,window_avg_pct_per_hr,rec_proj_pct,is_reset";
      const lines = [hdr].concat(rows.map(r => [r.iso, r.bucket, r.rem, r.burn ?? "", r.win_avg ?? "", r.rec_proj ?? "", r.is_reset].join(",")));
      downloadBlob(lines.join("\n") + "\n", "agy-quota-" + STATE.rawBucket + ".csv", "text/csv;charset=utf-8");
    });
    document.getElementById("btnExportJson").addEventListener("click", () => {
      downloadBlob(JSON.stringify(filteredRawRows(), null, 2), "agy-quota-" + STATE.rawBucket + ".json", "application/json;charset=utf-8");
    });

    // Theme toggle
    const themeBtn = document.getElementById("themeToggle");
    themeBtn.addEventListener("click", () => {
      STATE.theme = STATE.theme === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", STATE.theme);
      themeBtn.textContent = STATE.theme === "dark" ? "Light" : "Dark";
      renderActiveTab();
    });

    // Resize handling
    let resizeTimer = null;
    window.addEventListener("resize", () => {
      clearTimeout(resizeTimer);
      resizeTimer = setTimeout(renderActiveTab, 80);
    });

    // Initial hash route
    const initHash = (location.hash || "").replace("#", "");
    const validTabs = ["overview", "predictions", "heatmap", "agents", "credits"];
    switchTab(validTabs.includes(initHash) ? initHash : "overview");
  }

  initUI();
})();
</script>
</body>
</html>
"""
