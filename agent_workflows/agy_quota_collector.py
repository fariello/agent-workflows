"""Antigravity quota collector, SQLite longitudinal store, and analyzer.

Collects live quota buckets from `agy usage --output-format json` (and AI credits
from `agy -p /credits --output-format json`) on a fixed schedule (e.g. a 15-minute
systemd user timer), records active local agent load and contemporaneous
4-hour burnout forecasts, and stores every sample in a durable SQLite database
for longitudinal usage, burnout calibration, and forecast-error analysis.
"""

from __future__ import annotations

import argparse
import csv
import datetime
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from filelock import FileLock, Timeout

SCHEMA_VERSION = 2

RECENT_BURN_WINDOW_SECS = 4 * 3600.0
FIVE_HOUR_SECS = 5 * 3600
WEEKLY_SECS = 7 * 86_400
IDLE_POLL_INTERVAL_SECS = 2 * 3600.0
CREDITS_LOW_BUCKET_PCT = 5.0
CREDITS_PERIODIC_INTERVAL_SECS = 12 * 3600.0

_SAFE_MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@-]{1,79}$")


def default_data_dir() -> Path:
    """Return the default longitudinal quota data directory under the current home."""
    return Path.home() / ".local" / "share" / "agy-quota"


def default_db_path() -> Path:
    """Return the default collector SQLite database path under the current home."""
    return default_data_dir() / "quota_history.db"


def resolve_db_path(custom_db: str | Path | None = None) -> Path:
    """Resolve the SQLite DB path from explicit arg, AGY_QUOTA_DB env var, or default."""
    if custom_db:
        return Path(custom_db).expanduser()
    env_db = os.environ.get("AGY_QUOTA_DB", "").strip()
    if env_db:
        return Path(env_db).expanduser()
    return default_db_path()


def _agy_dir() -> Path:
    return Path.home() / ".gemini" / "antigravity-cli"


def _agy_last_quota_path() -> Path:
    return _agy_dir() / "last_quota.json"


def _agy_rolling_history_path() -> Path:
    return _agy_dir() / "quota_history.json"


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS polls (
    poll_id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_epoch REAL NOT NULL,
    ts_utc TEXT NOT NULL,
    ts_local TEXT NOT NULL,
    local_date TEXT NOT NULL,
    local_dow INTEGER NOT NULL,
    local_hour INTEGER NOT NULL,
    ok INTEGER NOT NULL,
    source TEXT NOT NULL,
    latency_ms INTEGER,
    error_text TEXT,
    plan_tier TEXT,
    load_1m REAL,
    active_agy_headless INTEGER NOT NULL DEFAULT 0,
    active_agy_interactive INTEGER NOT NULL DEFAULT 0,
    active_opencode INTEGER NOT NULL DEFAULT 0,
    active_codex INTEGER NOT NULL DEFAULT 0,
    active_kiro INTEGER NOT NULL DEFAULT 0,
    active_aw_runner INTEGER NOT NULL DEFAULT 0,
    active_models_json TEXT NOT NULL DEFAULT '[]',
    raw_groups_json TEXT,
    remaining_credits REAL,
    credits_source TEXT,
    credits_latency_ms INTEGER,
    credits_error TEXT,
    credits_dt_seconds REAL,
    credits_delta REAL,
    credits_is_topup INTEGER NOT NULL DEFAULT 0,
    credits_burn_per_hr REAL
);

CREATE INDEX IF NOT EXISTS idx_polls_ts_epoch ON polls(ts_epoch);
CREATE INDEX IF NOT EXISTS idx_polls_local_date ON polls(local_date);
CREATE INDEX IF NOT EXISTS idx_polls_dow_hour ON polls(local_dow, local_hour);

CREATE TABLE IF NOT EXISTS bucket_samples (
    poll_id INTEGER NOT NULL REFERENCES polls(poll_id) ON DELETE CASCADE,
    bucket_id TEXT NOT NULL,
    remaining_fraction REAL NOT NULL,
    remaining_pct REAL NOT NULL,
    reset_time_utc TEXT,
    reset_epoch REAL,
    reset_in_seconds INTEGER,
    window_seconds INTEGER,
    window_start_epoch REAL,
    dt_seconds REAL,
    delta_pct REAL,
    is_reset INTEGER NOT NULL DEFAULT 0,
    burn_pct_per_hr REAL,
    window_avg_pct_per_hr REAL,
    agy_quota_forecast_rate_pct_per_hr REAL,
    agy_quota_proj_pct_at_reset REAL,
    agy_quota_eta_zero_epoch REAL,
    PRIMARY KEY (poll_id, bucket_id)
);

CREATE INDEX IF NOT EXISTS idx_bucket_samples_bucket_poll
    ON bucket_samples(bucket_id, poll_id);
CREATE INDEX IF NOT EXISTS idx_bucket_samples_bucket_window
    ON bucket_samples(bucket_id, window_start_epoch);

CREATE VIEW IF NOT EXISTS v_intervals AS
SELECT
    p.poll_id,
    p.ts_epoch,
    p.ts_utc,
    p.ts_local,
    p.local_date,
    p.local_dow,
    p.local_hour,
    p.source,
    p.latency_ms,
    p.plan_tier,
    p.load_1m,
    p.active_agy_headless,
    p.active_agy_interactive,
    p.active_opencode,
    p.active_codex,
    p.active_kiro,
    p.active_aw_runner,
    (p.active_agy_headless + p.active_opencode + p.active_codex + p.active_kiro) AS active_headless_total,
    p.active_models_json,
    b.bucket_id,
    b.remaining_fraction,
    b.remaining_pct,
    b.reset_time_utc,
    b.reset_epoch,
    b.reset_in_seconds,
    b.window_seconds,
    b.window_start_epoch,
    b.dt_seconds,
    b.delta_pct,
    b.is_reset,
    b.burn_pct_per_hr,
    b.window_avg_pct_per_hr,
    b.agy_quota_forecast_rate_pct_per_hr,
    b.agy_quota_proj_pct_at_reset,
    b.agy_quota_eta_zero_epoch
FROM polls p
JOIN bucket_samples b ON b.poll_id = p.poll_id
WHERE p.ok = 1;

CREATE VIEW IF NOT EXISTS v_hourly_profile AS
SELECT
    bucket_id,
    local_dow,
    local_hour,
    COUNT(*) AS sample_count,
    SUM(CASE WHEN burn_pct_per_hr > 0.05 THEN 1 ELSE 0 END) AS active_samples,
    ROUND(100.0 * SUM(CASE WHEN burn_pct_per_hr > 0.05 THEN 1 ELSE 0 END) / COUNT(*), 2) AS active_pct,
    ROUND(AVG(burn_pct_per_hr), 4) AS mean_burn_pct_per_hr,
    ROUND(MAX(burn_pct_per_hr), 4) AS peak_burn_pct_per_hr,
    ROUND(AVG(active_agy_headless + active_opencode + active_codex + active_kiro), 2) AS mean_headless_agents
FROM v_intervals
WHERE is_reset = 0 AND burn_pct_per_hr IS NOT NULL
GROUP BY bucket_id, local_dow, local_hour;

CREATE VIEW IF NOT EXISTS v_windows AS
SELECT
    bucket_id,
    ROUND(window_start_epoch / 300.0) * 300 AS window_cluster_epoch,
    MIN(ts_utc) AS first_seen_utc,
    MAX(ts_utc) AS last_seen_utc,
    MAX(reset_time_utc) AS reset_time_utc,
    COUNT(*) AS samples,
    ROUND(MAX(remaining_pct), 4) AS max_remaining_pct,
    ROUND(MIN(remaining_pct), 4) AS min_remaining_pct,
    ROUND(SUM(CASE WHEN is_reset = 0 AND delta_pct > 0 THEN delta_pct ELSE 0.0 END), 4) AS observed_burned_pct,
    ROUND(MAX(CASE WHEN is_reset = 0 THEN burn_pct_per_hr ELSE NULL END), 3) AS peak_burn_pct_per_hr,
    SUM(CASE WHEN is_reset = 0 AND burn_pct_per_hr > 0.05 THEN 1 ELSE 0 END) AS active_samples,
    MAX(CASE WHEN remaining_pct <= 0.05 THEN 1 ELSE 0 END) AS hit_zero
FROM v_intervals
WHERE window_start_epoch IS NOT NULL
GROUP BY bucket_id, ROUND(window_start_epoch / 300.0) * 300;

CREATE VIEW IF NOT EXISTS v_forecast_backtest AS
SELECT
    i.poll_id,
    i.ts_utc,
    i.bucket_id,
    i.remaining_pct,
    i.reset_in_seconds,
    i.agy_quota_forecast_rate_pct_per_hr,
    i.agy_quota_proj_pct_at_reset,
    w.min_remaining_pct AS actual_min_remaining_pct,
    ROUND(i.agy_quota_proj_pct_at_reset - w.min_remaining_pct, 3) AS proj_error_pct,
    w.hit_zero AS actual_hit_zero
FROM v_intervals i
JOIN v_windows w
  ON w.bucket_id = i.bucket_id
 AND w.window_cluster_epoch = ROUND(i.window_start_epoch / 300.0) * 300
WHERE i.agy_quota_proj_pct_at_reset IS NOT NULL
  AND i.reset_epoch IS NOT NULL
  AND i.reset_epoch < CAST(strftime('%s', 'now') AS REAL);
"""

CREDITS_MIGRATION_COLUMNS: tuple[tuple[str, str], ...] = (
    ("remaining_credits", "REAL"),
    ("credits_source", "TEXT"),
    ("credits_latency_ms", "INTEGER"),
    ("credits_error", "TEXT"),
    ("credits_dt_seconds", "REAL"),
    ("credits_delta", "REAL"),
    ("credits_is_topup", "INTEGER NOT NULL DEFAULT 0"),
    ("credits_burn_per_hr", "REAL"),
)

CREDITS_VIEW_SQL = """
CREATE VIEW IF NOT EXISTS v_credits AS
SELECT
    poll_id,
    ts_epoch,
    ts_utc,
    ts_local,
    local_date,
    local_dow,
    local_hour,
    source,
    credits_source,
    credits_latency_ms,
    plan_tier,
    load_1m,
    active_agy_headless,
    active_agy_interactive,
    active_opencode,
    active_codex,
    active_kiro,
    active_aw_runner,
    (active_agy_headless + active_opencode + active_codex + active_kiro) AS active_headless_total,
    active_models_json,
    remaining_credits,
    credits_dt_seconds,
    credits_delta,
    credits_is_topup,
    credits_burn_per_hr
FROM polls
WHERE remaining_credits IS NOT NULL;
"""


def parse_iso_epoch(ts_str: str | None) -> float | None:
    if not isinstance(ts_str, str) or not ts_str.strip():
        return None
    try:
        return datetime.datetime.fromisoformat(
            ts_str.strip().replace("Z", "+00:00")
        ).timestamp()
    except Exception:
        return None


def bucket_window_seconds(bucket_id: str) -> int | None:
    low = bucket_id.lower()
    if "weekly" in low or "7d" in low:
        return WEEKLY_SECS
    if "5h" in low:
        return FIVE_HOUR_SECS
    return None


def format_timestamps(ts_epoch: float) -> tuple[str, str, str, int, int]:
    utc_dt = datetime.datetime.fromtimestamp(ts_epoch, tz=datetime.timezone.utc)
    local_dt = utc_dt.astimezone()
    ts_utc = utc_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    ts_local = local_dt.isoformat(timespec="seconds")
    local_date = local_dt.strftime("%Y-%m-%d")
    return ts_utc, ts_local, local_date, local_dt.weekday(), local_dt.hour


def _find_agy_binary() -> str | None:
    agy_bin = shutil.which("agy")
    if not agy_bin:
        cand = Path.home() / ".local" / "bin" / "agy"
        if cand.is_file() and os.access(cand, os.X_OK):
            agy_bin = str(cand)
    return agy_bin


def _parse_agy_json_output(raw_out: str) -> dict[str, Any] | None:
    raw_out = (raw_out or "").strip()
    if not raw_out:
        return None
    try:
        obj = json.loads(raw_out)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    for line in reversed(raw_out.splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                obj = json.loads(line)
                if isinstance(obj, dict):
                    return obj
            except Exception:
                continue
    return None


def fetch_quota_via_agy_cli() -> (
    tuple[
        dict[str, dict[str, Any]] | None,
        list[Any] | None,
        str | None,
        int | None,
        str | None,
    ]
):
    """Query using `agy usage --output-format json`."""
    agy_bin = _find_agy_binary()
    if not agy_bin:
        return None, None, None, None, "agy binary not found"

    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            [agy_bin, "usage", "--output-format", "json"],
            capture_output=True,
            text=True,
            timeout=25.0,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return None, None, None, None, "agy usage timed out"
    except Exception as exc:
        return None, None, None, None, str(exc)

    latency_ms = int(round((time.monotonic() - t0) * 1000.0))
    raw_out = (proc.stdout or "").strip()
    parsed = _parse_agy_json_output(raw_out)

    if proc.returncode != 0 or not parsed or parsed.get("status") != "SUCCESS":
        err_lines = (
            (proc.stderr or raw_out or f"exit {proc.returncode}").strip().splitlines()
        )
        return (
            None,
            None,
            None,
            latency_ms,
            (err_lines[-1] if err_lines else f"exit {proc.returncode}"),
        )

    groups = ((parsed.get("command") or {}).get("data") or {}).get("groups") or []
    buckets: dict[str, dict[str, Any]] = {}
    for group in groups:
        if not isinstance(group, dict):
            continue
        for bucket in group.get("buckets") or []:
            if not isinstance(bucket, dict):
                continue
            bid = bucket.get("id") or bucket.get("bucketId")
            if not isinstance(bid, str) or not bid:
                continue
            buckets[bid] = {
                "remaining_fraction": float(
                    bucket.get(
                        "remaining_fraction", bucket.get("remainingFraction", 0.0)
                    )
                ),
                "reset_time": str(
                    bucket.get("reset_time") or bucket.get("resetTime") or ""
                ),
            }
    if not buckets:
        return None, None, None, latency_ms, "agy usage returned no quota buckets"
    return buckets, groups, "agy-cli", latency_ms, None


def fetch_live_credits() -> tuple[float | None, str, int | None, str | None]:
    """Query remaining AI credits via `agy -p /credits --output-format json`."""
    agy_bin = _find_agy_binary()
    if not agy_bin:
        return None, "error", None, "agy binary not found"

    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            [
                agy_bin,
                "-p",
                "/credits",
                "--output-format",
                "json",
                "--print-timeout",
                "15s",
            ],
            capture_output=True,
            text=True,
            timeout=25.0,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return None, "error", None, "agy -p /credits timed out"
    except Exception as exc:
        return None, "error", None, str(exc)

    latency_ms = int(round((time.monotonic() - t0) * 1000.0))
    raw_out = (proc.stdout or "").strip()
    parsed = _parse_agy_json_output(raw_out)
    if not parsed or parsed.get("status") != "SUCCESS":
        err_lines = (
            (proc.stderr or raw_out or f"exit {proc.returncode}").strip().splitlines()
        )
        return (
            None,
            "error",
            latency_ms,
            (err_lines[-1] if err_lines else f"exit {proc.returncode}"),
        )

    data = (parsed.get("command") or {}).get("data") or {}
    rem = data.get("remaining_credits")
    if rem is None:
        return (
            None,
            "error",
            latency_ms,
            "agy -p /credits returned no remaining_credits",
        )
    try:
        val = float(rem)
    except (TypeError, ValueError):
        return None, "error", latency_ms, f"invalid remaining_credits value: {rem!r}"
    return val, "agy-cli", latency_ms, None


def fetch_live_quota() -> (
    tuple[
        dict[str, dict[str, Any]] | None,
        list[Any] | None,
        str,
        int | None,
        str | None,
    ]
):
    buckets, groups, source, latency_ms, err = fetch_quota_via_agy_cli()
    return buckets, groups, source or "error", latency_ms, err


def read_plan_tier_readonly() -> str | None:
    """Read plan_tier from last_quota.json without mutating it."""
    path = _agy_last_quota_path()
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        tier = data.get("plan_tier")
        if isinstance(tier, str) and tier.strip():
            return tier.strip()
    except Exception:
        pass
    return None


def sample_host_agent_context(proc_root: Path = Path("/proc")) -> dict[str, Any]:
    """Count active local agent/runner processes and safe model flags via /proc.

    Never reads or persists prompt payloads, file paths, or secrets.
    """
    load_1m: float | None = None
    if hasattr(os, "getloadavg"):
        try:
            load_1m = round(float(os.getloadavg()[0]), 3)
        except OSError:
            load_1m = None

    counts: dict[str, Any] = {
        "load_1m": load_1m,
        "active_agy_headless": 0,
        "active_agy_interactive": 0,
        "active_opencode": 0,
        "active_codex": 0,
        "active_kiro": 0,
        "active_aw_runner": 0,
    }
    models: set[str] = set()
    my_pid = str(os.getpid())

    if not proc_root.is_dir():
        counts["active_models"] = []
        return counts

    try:
        entries = os.listdir(proc_root)
    except OSError:
        counts["active_models"] = []
        return counts

    for entry in entries:
        if not entry.isdigit() or entry == my_pid:
            continue
        try:
            raw = (proc_root / entry / "cmdline").read_bytes()
        except OSError:
            continue
        if not raw:
            continue
        argv = [a.decode("utf-8", errors="replace") for a in raw.split(b"\x00") if a]
        if not argv:
            continue

        base = Path(argv[0]).name.lower()
        sub_tokens = [t.lower() for t in argv[1:6]]

        def _collect_models(
            args: Sequence[str], *, allow_short_m: bool = True, start_idx: int = 1
        ) -> None:
            i = start_idx
            while i < len(args):
                tok = args[i]
                if tok in ("-p", "--prompt"):
                    i += 2
                    continue
                if (tok == "--model" or (allow_short_m and tok == "-m")) and (
                    i + 1 < len(args)
                ):
                    cand = args[i + 1].strip()
                    if _SAFE_MODEL_RE.match(cand):
                        models.add(cand)
                    i += 2
                    continue
                if tok.startswith("--model="):
                    cand = tok.split("=", 1)[1].strip()
                    if _SAFE_MODEL_RE.match(cand):
                        models.add(cand)
                i += 1

        if base == "agy":
            if any(t in ("serve", "daemon", "remote-control") for t in sub_tokens):
                continue
            if "-p" in argv[1:4] or "--prompt" in argv[1:4]:
                counts["active_agy_headless"] += 1
            else:
                counts["active_agy_interactive"] += 1
            _collect_models(argv)
        elif base == "opencode":
            if any(t in ("serve", "--service") for t in sub_tokens):
                continue
            counts["active_opencode"] += 1
            _collect_models(argv)
        elif base == "codex":
            counts["active_codex"] += 1
            _collect_models(argv)
        elif base in ("kiro-cli", "kiro"):
            counts["active_kiro"] += 1
            _collect_models(argv)
        elif base == "aw" or (
            base.startswith("python")
            and len(argv) >= 3
            and argv[1] == "-m"
            and argv[2] == "agent_workflows"
        ):
            joined = " ".join(sub_tokens)
            if any(
                kw in joined
                for kw in (
                    " run",
                    " exec",
                    " drain",
                    " research run",
                    "agy run",
                    "oc run",
                    "kiro run",
                    "codex run",
                )
            ):
                counts["active_aw_runner"] += 1
                _collect_models(
                    argv,
                    allow_short_m=False,
                    start_idx=3 if base.startswith("python") else 1,
                )

    counts["active_models"] = sorted(models)
    return counts


def open_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        try:
            os.chmod(db_path.parent, 0o700)
        except OSError:
            pass
    conn = sqlite3.connect(str(db_path), timeout=15.0)
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    conn.execute("PRAGMA busy_timeout = 15000;")
    conn.executescript(SCHEMA_SQL)
    existing_cols = {
        str(row[1]) for row in conn.execute("PRAGMA table_info(polls)").fetchall()
    }
    for col_name, col_def in CREDITS_MIGRATION_COLUMNS:
        if col_name not in existing_cols:
            conn.execute(f"ALTER TABLE polls ADD COLUMN {col_name} {col_def}")
    conn.executescript(CREDITS_VIEW_SQL)
    conn.execute(
        "INSERT OR REPLACE INTO meta(key, value) VALUES ('schema_version', ?)",
        (str(SCHEMA_VERSION),),
    )
    conn.commit()
    if os.name != "nt":
        try:
            os.chmod(db_path, 0o600)
        except OSError:
            pass
    return conn


def _ols_burn_rate_pct_per_hr(points: Sequence[tuple[float, float]]) -> float | None:
    if len(points) < 2:
        return None
    span = points[-1][0] - points[0][0]
    if span < 60.0:
        return None
    n = float(len(points))
    mean_t = sum(p[0] for p in points) / n
    mean_y = sum(p[1] for p in points) / n
    denom = sum((p[0] - mean_t) ** 2 for p in points)
    if denom <= 1e-9:
        return None
    slope = sum((p[0] - mean_t) * (p[1] - mean_y) for p in points) / denom
    return max(0.0, -slope * 3600.0)


def _pooled_ols_burn_rate_pct_per_hr(
    segments: Sequence[Sequence[tuple[float, float]]],
) -> tuple[float | None, float]:
    num = 0.0
    denom = 0.0
    total_span = 0.0
    for seg in segments:
        if len(seg) < 2:
            continue
        span = seg[-1][0] - seg[0][0]
        if span < 60.0:
            continue
        n = float(len(seg))
        mean_t = sum(p[0] for p in seg) / n
        mean_y = sum(p[1] for p in seg) / n
        num += sum((p[0] - mean_t) * (p[1] - mean_y) for p in seg)
        denom += sum((p[0] - mean_t) ** 2 for p in seg)
        total_span += span
    if denom <= 1e-9:
        return None, 0.0
    return max(0.0, -(num / denom) * 3600.0), total_span


def _compute_agy_quota_baseline_forecast(
    *,
    bucket_id: str,
    now_ts: float,
    rem_pct: float,
    reset_in_secs: int | None,
    window_secs: int | None,
    window_avg_rate: float | None,
    recent_window_pts: Sequence[tuple[float, float]],
    recent_segments: Sequence[Sequence[tuple[float, float]]] | None = None,
) -> tuple[float | None, float | None, float | None]:
    """Mirror current agy-quota's 4-hour forecast formula so its error can be backtested later.

    Returns (forecast_rate_pct_per_hr, projected_pct_at_reset, eta_zero_epoch).
    """
    win_avg = window_avg_rate if window_avg_rate is not None else 0.0

    cutoff = now_ts - RECENT_BURN_WINDOW_SECS
    if recent_segments is not None:
        clipped_segs = [[p for p in seg if p[0] >= cutoff] for seg in recent_segments]
        raw_ols, span = _pooled_ols_burn_rate_pct_per_hr(clipped_segs)
    else:
        pts = list(recent_window_pts)
        pts.append((now_ts, rem_pct))
        recent_4h = [p for p in pts if p[0] >= cutoff]
        if len(recent_4h) < 2 and len(pts) >= 2:
            recent_4h = pts[-min(6, len(pts)) :]
        span = (recent_4h[-1][0] - recent_4h[0][0]) if len(recent_4h) >= 2 else 0.0
        raw_ols = _ols_burn_rate_pct_per_hr(recent_4h) if span >= 60.0 else None

    if raw_ols is not None:
        if span < 300.0 and win_avg > 0.0:
            blend_w = (span - 60.0) / 240.0
            burn_rate = blend_w * raw_ols + (1.0 - blend_w) * win_avg
        else:
            burn_rate = raw_ols
    else:
        burn_rate = win_avg

    forecast_rate = burn_rate

    if rem_pct <= 0.05:
        return round(forecast_rate, 4), 0.0, now_ts
    if forecast_rate < 0.02:
        return round(forecast_rate, 4), round(rem_pct, 3), None

    secs_to_zero = (rem_pct / forecast_rate) * 3600.0
    eta_zero = now_ts + secs_to_zero
    if reset_in_secs is not None and reset_in_secs > 0:
        proj_at_reset = max(0.0, rem_pct - forecast_rate * (reset_in_secs / 3600.0))
    else:
        proj_at_reset = 0.0
    return round(forecast_rate, 4), round(proj_at_reset, 3), eta_zero


def record_poll(
    conn: sqlite3.Connection,
    *,
    ts_epoch: float,
    ok: bool,
    source: str,
    buckets: dict[str, dict[str, Any]] | None = None,
    raw_groups: list[Any] | None = None,
    latency_ms: int | None = None,
    error_text: str | None = None,
    plan_tier: str | None = None,
    host_ctx: dict[str, Any] | None = None,
    remaining_credits: float | None = None,
    credits_source: str | None = None,
    credits_latency_ms: int | None = None,
    credits_error: str | None = None,
) -> int:
    """Persist one poll, its AI credits sample, and all bucket samples inside a single transaction."""
    ts_utc, ts_local, local_date, local_dow, local_hour = format_timestamps(ts_epoch)
    ctx = host_ctx or {}

    credits_dt_seconds: float | None = None
    credits_delta: float | None = None
    credits_is_topup = 0
    credits_burn_per_hr: float | None = None

    with conn:
        if remaining_credits is not None:
            prev_cr = conn.execute(
                """
                SELECT ts_epoch, remaining_credits
                FROM polls
                WHERE remaining_credits IS NOT NULL AND ts_epoch < ?
                ORDER BY ts_epoch DESC, poll_id DESC
                LIMIT 1
                """,
                (float(ts_epoch),),
            ).fetchone()
            if prev_cr is not None:
                prev_ts, prev_val = float(prev_cr[0]), float(prev_cr[1])
                credits_dt_seconds = round(float(ts_epoch) - prev_ts, 3)
                credits_delta = round(prev_val - float(remaining_credits), 4)
                if float(remaining_credits) > prev_val:
                    credits_is_topup = 1
                elif credits_dt_seconds >= 30.0:
                    credits_burn_per_hr = round(
                        max(0.0, (credits_delta / credits_dt_seconds) * 3600.0), 4
                    )

        cur = conn.execute(
            """
            INSERT INTO polls (
                ts_epoch, ts_utc, ts_local, local_date, local_dow, local_hour,
                ok, source, latency_ms, error_text, plan_tier,
                load_1m, active_agy_headless, active_agy_interactive,
                active_opencode, active_codex, active_kiro, active_aw_runner,
                active_models_json, raw_groups_json,
                remaining_credits, credits_source, credits_latency_ms, credits_error,
                credits_dt_seconds, credits_delta, credits_is_topup, credits_burn_per_hr
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                float(ts_epoch),
                ts_utc,
                ts_local,
                local_date,
                int(local_dow),
                int(local_hour),
                1 if ok else 0,
                source,
                latency_ms,
                error_text,
                plan_tier,
                ctx.get("load_1m"),
                int(ctx.get("active_agy_headless", 0)),
                int(ctx.get("active_agy_interactive", 0)),
                int(ctx.get("active_opencode", 0)),
                int(ctx.get("active_codex", 0)),
                int(ctx.get("active_kiro", 0)),
                int(ctx.get("active_aw_runner", 0)),
                json.dumps(ctx.get("active_models") or []),
                json.dumps(raw_groups) if raw_groups is not None else None,
                remaining_credits,
                credits_source,
                credits_latency_ms,
                credits_error,
                credits_dt_seconds,
                credits_delta,
                credits_is_topup,
                credits_burn_per_hr,
            ),
        )
        assert cur.lastrowid is not None
        poll_id = int(cur.lastrowid)

        if ok and buckets:
            for bucket_id, b in sorted(buckets.items()):
                rem_frac = max(0.0, min(1.0, float(b.get("remaining_fraction", 0.0))))
                rem_pct = rem_frac * 100.0
                reset_str = str(b.get("reset_time") or "")
                reset_epoch = parse_iso_epoch(reset_str)
                reset_in = (
                    max(0, int(round(reset_epoch - ts_epoch)))
                    if reset_epoch is not None
                    else None
                )
                win_secs = bucket_window_seconds(bucket_id)
                win_start = (
                    (reset_epoch - win_secs)
                    if (reset_epoch is not None and win_secs is not None)
                    else None
                )

                prev = conn.execute(
                    """
                    SELECT p.ts_epoch, b.remaining_pct, b.reset_epoch
                    FROM bucket_samples b
                    JOIN polls p ON p.poll_id = b.poll_id
                    WHERE b.bucket_id = ? AND p.ok = 1 AND p.poll_id != ? AND p.ts_epoch < ?
                    ORDER BY p.ts_epoch DESC
                    LIMIT 1
                    """,
                    (bucket_id, poll_id, ts_epoch),
                ).fetchone()

                dt_seconds: float | None = None
                delta_pct: float | None = None
                is_reset = 0
                burn_pct_per_hr: float | None = None

                if prev is not None:
                    prev_ts, prev_pct, prev_reset_epoch = (
                        float(prev[0]),
                        float(prev[1]),
                        prev[2],
                    )
                    dt_seconds = ts_epoch - prev_ts
                    delta_pct = prev_pct - rem_pct
                    reset_shifted = (
                        prev_reset_epoch is not None
                        and reset_epoch is not None
                        and abs(float(reset_epoch) - float(prev_reset_epoch)) > 120.0
                    )
                    jumped_up = (rem_pct - prev_pct) > 5.0
                    if reset_shifted or jumped_up:
                        is_reset = 1
                    elif dt_seconds >= 30.0:
                        burn_pct_per_hr = round(
                            max(0.0, (delta_pct / dt_seconds) * 3600.0), 4
                        )

                window_avg_rate: float | None = None
                if (
                    win_secs is not None
                    and reset_in is not None
                    and 0 < reset_in <= win_secs
                ):
                    elapsed = win_secs - reset_in
                    if rem_pct < 99.95 and elapsed >= 60:
                        window_avg_rate = round(
                            ((100.0 - rem_pct) / float(elapsed)) * 3600.0, 4
                        )
                    else:
                        window_avg_rate = 0.0

                recent_rows = conn.execute(
                    """
                    SELECT p.ts_epoch, b.remaining_pct, b.reset_epoch
                    FROM bucket_samples b
                    JOIN polls p ON p.poll_id = b.poll_id
                    WHERE b.bucket_id = ? AND p.ok = 1 AND p.ts_epoch >= ? AND p.ts_epoch < ?
                    ORDER BY p.ts_epoch ASC
                    """,
                    (bucket_id, ts_epoch - RECENT_BURN_WINDOW_SECS, ts_epoch),
                ).fetchall()
                recent_pts_full: list[tuple[float, float, float | None]] = [
                    (
                        float(r_ts),
                        float(r_pct),
                        float(r_reset) if r_reset is not None else None,
                    )
                    for r_ts, r_pct, r_reset in recent_rows
                ]
                recent_pts_full.append((ts_epoch, rem_pct, reset_epoch))
                recent_segs: list[list[tuple[float, float]]] = []
                prev_meta: tuple[float, float | None] | None = None
                for r_ts, r_pct, r_reset in recent_pts_full:
                    if prev_meta is None:
                        recent_segs.append([(r_ts, r_pct)])
                    else:
                        p_pct, p_reset = prev_meta
                        r_shifted = (
                            p_reset is not None
                            and r_reset is not None
                            and abs(r_reset - p_reset) > 120.0
                        )
                        if r_shifted or (r_pct - p_pct) > 5.0:
                            recent_segs.append([(r_ts, r_pct)])
                        else:
                            recent_segs[-1].append((r_ts, r_pct))
                    prev_meta = (r_pct, r_reset)

                fc_rate, fc_proj, fc_eta = _compute_agy_quota_baseline_forecast(
                    bucket_id=bucket_id,
                    now_ts=ts_epoch,
                    rem_pct=rem_pct,
                    reset_in_secs=reset_in,
                    window_secs=win_secs,
                    window_avg_rate=window_avg_rate,
                    recent_window_pts=recent_segs[-1][:-1] if recent_segs else [],
                    recent_segments=recent_segs,
                )

                conn.execute(
                    """
                    INSERT INTO bucket_samples (
                        poll_id, bucket_id, remaining_fraction, remaining_pct,
                        reset_time_utc, reset_epoch, reset_in_seconds,
                        window_seconds, window_start_epoch,
                        dt_seconds, delta_pct, is_reset,
                        burn_pct_per_hr, window_avg_pct_per_hr,
                        agy_quota_forecast_rate_pct_per_hr,
                        agy_quota_proj_pct_at_reset,
                        agy_quota_eta_zero_epoch
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        poll_id,
                        bucket_id,
                        rem_frac,
                        round(rem_pct, 6),
                        reset_str,
                        reset_epoch,
                        reset_in,
                        win_secs,
                        win_start,
                        round(dt_seconds, 3) if dt_seconds is not None else None,
                        round(delta_pct, 6) if delta_pct is not None else None,
                        is_reset,
                        burn_pct_per_hr,
                        window_avg_rate,
                        fc_rate,
                        fc_proj,
                        fc_eta,
                    ),
                )
    return poll_id


def _write_heartbeat(conn: sqlite3.Connection, ts_epoch: float, reason: str) -> None:
    with conn:
        conn.execute(
            "INSERT OR REPLACE INTO meta(key, value) VALUES ('last_heartbeat_epoch', ?)",
            (f"{ts_epoch:.3f}",),
        )
        conn.execute(
            "INSERT OR REPLACE INTO meta(key, value) VALUES ('last_heartbeat_reason', ?)",
            (reason,),
        )


def _inspect_poll_state(conn: sqlite3.Connection, ts_epoch: float) -> dict[str, Any]:
    last_ok = conn.execute(
        """
        SELECT poll_id, ts_epoch,
               (active_agy_headless + active_agy_interactive + active_aw_runner) AS prev_active
        FROM polls
        WHERE ok = 1
        ORDER BY ts_epoch DESC, poll_id DESC
        LIMIT 1
        """
    ).fetchone()
    last_cr = conn.execute(
        """
        SELECT ts_epoch
        FROM polls
        WHERE remaining_credits IS NOT NULL
        ORDER BY ts_epoch DESC, poll_id DESC
        LIMIT 1
        """
    ).fetchone()
    reset_crossed = False
    if last_ok is not None:
        rows = conn.execute(
            """
            SELECT remaining_pct, reset_epoch
            FROM bucket_samples
            WHERE poll_id = ?
            """,
            (int(last_ok[0]),),
        ).fetchall()
        for rem_pct, reset_epoch in rows:
            if (
                reset_epoch is not None
                and float(rem_pct) < 99.95
                and ts_epoch >= float(reset_epoch)
            ):
                reset_crossed = True
                break
    return {
        "last_ok_epoch": float(last_ok[1]) if last_ok is not None else None,
        "prev_active": int(last_ok[2] or 0) if last_ok is not None else 0,
        "reset_crossed": reset_crossed,
        "last_credits_epoch": float(last_cr[0]) if last_cr is not None else None,
    }


def cmd_collect(args: argparse.Namespace) -> int:
    db_path = resolve_db_path(args.db)
    lock_path = db_path.parent / "collector.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)

    lock = FileLock(str(lock_path))
    try:
        lock.acquire(timeout=0)
    except Timeout:
        if not args.quiet:
            print(
                "agy-quota-collector: another collection run is already active; skipping.",
                file=sys.stderr,
            )
        return 0

    try:
        ts_epoch = time.time()
        host_ctx = sample_host_agent_context()
        active_now = (
            int(host_ctx.get("active_agy_headless", 0))
            + int(host_ctx.get("active_agy_interactive", 0))
            + int(host_ctx.get("active_aw_runner", 0))
        )
        force_poll = bool(getattr(args, "force", False))
        force_credits = bool(getattr(args, "with_credits", False))

        conn = open_db(db_path)
        try:
            state = _inspect_poll_state(conn, ts_epoch)
            last_ok_epoch = state["last_ok_epoch"]
            since_last_ok = (
                (ts_epoch - last_ok_epoch) if last_ok_epoch is not None else None
            )

            should_poll_quota = (
                force_poll
                or force_credits
                or last_ok_epoch is None
                or active_now > 0
                or state["prev_active"] > 0
                or state["reset_crossed"]
                or (
                    since_last_ok is not None
                    and since_last_ok >= IDLE_POLL_INTERVAL_SECS
                )
            )
            if not should_poll_quota:
                _write_heartbeat(conn, ts_epoch, "idle-skip")
                if not args.quiet:
                    age_m = int((since_last_ok or 0.0) // 60)
                    print(
                        f"idle-skip (no active agy/aw processes; last ok poll {age_m}m ago; "
                        "heartbeat updated; 0 agy calls)"
                    )
                return 0

            plan_tier = read_plan_tier_readonly()
            buckets, raw_groups, source, latency_ms, err = fetch_live_quota()

            rem_credits: float | None = None
            cr_source: str | None = None
            cr_latency_ms: int | None = None
            cr_err: str | None = None

            low_bucket = bool(
                buckets
                and any(
                    float(b.get("remaining_fraction", 1.0)) * 100.0
                    <= CREDITS_LOW_BUCKET_PCT
                    for b in buckets.values()
                )
            )
            last_cr_epoch = state["last_credits_epoch"]
            credits_due = (
                last_cr_epoch is None
                or (ts_epoch - last_cr_epoch) >= CREDITS_PERIODIC_INTERVAL_SECS
            )
            should_poll_credits = force_credits or (
                buckets is not None and (low_bucket or credits_due)
            )
            if should_poll_credits:
                rem_credits, cr_source, cr_latency_ms, cr_err = fetch_live_credits()

            ok = buckets is not None
            poll_id = record_poll(
                conn,
                ts_epoch=ts_epoch,
                ok=ok,
                source=source,
                buckets=buckets,
                raw_groups=raw_groups,
                latency_ms=latency_ms,
                error_text=err,
                plan_tier=plan_tier,
                host_ctx=host_ctx,
                remaining_credits=rem_credits,
                credits_source=cr_source,
                credits_latency_ms=cr_latency_ms,
                credits_error=cr_err,
            )
            if ok:
                _write_heartbeat(conn, ts_epoch, "poll")
        finally:
            conn.close()

        if not ok:
            print(
                f"agy-quota-collector: poll #{poll_id} failed: {err}", file=sys.stderr
            )
            return 1

        if not args.quiet and buckets:
            summary = ", ".join(
                f"{k}={v['remaining_fraction'] * 100.0:.2f}%"
                for k, v in sorted(buckets.items())
            )
            if should_poll_credits:
                cr_part = (
                    f", credits={rem_credits:g}"
                    if rem_credits is not None
                    else (f", credits=err({cr_err})" if cr_err else "")
                )
            else:
                cr_part = ", credits=skipped"
            print(
                f"poll #{poll_id} ok ({source}, {latency_ms}ms, "
                f"agents: agy={host_ctx['active_agy_headless']}h/{host_ctx['active_agy_interactive']}i "
                f"oc={host_ctx['active_opencode']} aw={host_ctx['active_aw_runner']}): {summary}{cr_part}"
            )
        return 0
    finally:
        lock.release()


def cmd_backfill(args: argparse.Namespace) -> int:
    """Import existing samples from ~/.gemini/antigravity-cli/quota_history.json idempotently."""
    hist_path = (
        Path(args.source).expanduser() if args.source else _agy_rolling_history_path()
    )
    if not hist_path.is_file():
        print(f"No rolling history file found at {hist_path}; nothing to backfill.")
        return 0

    raw = json.loads(hist_path.read_text(encoding="utf-8"))
    samples = raw.get("samples") if isinstance(raw, dict) else None
    if not isinstance(samples, list) or not samples:
        print("Rolling history file contains 0 samples.")
        return 0

    samples_sorted = sorted(
        (
            s
            for s in samples
            if isinstance(s, dict) and isinstance(s.get("quota"), dict)
        ),
        key=lambda s: float(s.get("ts", 0.0)),
    )
    db_path = resolve_db_path(args.db)
    plan_tier = read_plan_tier_readonly()
    conn = open_db(db_path)
    imported = 0
    skipped = 0
    try:
        for s in samples_sorted:
            ts = float(s.get("ts", 0.0))
            if ts <= 0:
                continue
            exists = conn.execute(
                "SELECT 1 FROM polls WHERE ABS(ts_epoch - ?) < 2.0 LIMIT 1",
                (ts,),
            ).fetchone()
            if exists:
                skipped += 1
                continue
            record_poll(
                conn,
                ts_epoch=ts,
                ok=True,
                source="backfill:quota_history.json",
                buckets=s["quota"],
                plan_tier=plan_tier,
                host_ctx={},
            )
            imported += 1
    finally:
        conn.close()

    print(
        f"Backfill complete: imported {imported} sample(s), skipped {skipped} already present."
    )
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    db_path = resolve_db_path(args.db)
    if not db_path.is_file():
        print(
            f"Database not initialized yet ({db_path}). Run `agy-quota-collector collect`."
        )
        return 1

    conn = open_db(db_path)
    try:
        stats = conn.execute(
            """
            SELECT
                COUNT(*),
                SUM(CASE WHEN ok = 1 THEN 1 ELSE 0 END),
                MIN(ts_local),
                MAX(ts_local)
            FROM polls
            """
        ).fetchone()
        total, ok_cnt, first_ts, last_ts = stats
        size_kb = db_path.stat().st_size / 1024.0
        print(f"Database: {db_path} ({size_kb:.1f} KiB)")
        print(
            f"Polls:    {total} total ({ok_cnt or 0} ok, {(total or 0) - (ok_cnt or 0)} failed)"
        )
        print(f"Span:     {first_ts or 'none'} -> {last_ts or 'none'}")

        latest = conn.execute(
            """
            SELECT b.bucket_id, b.remaining_pct, b.reset_time_utc, b.burn_pct_per_hr,
                   b.window_avg_pct_per_hr, b.agy_quota_proj_pct_at_reset
            FROM bucket_samples b
            WHERE b.poll_id = (
                SELECT poll_id FROM polls WHERE ok = 1 ORDER BY ts_epoch DESC, poll_id DESC LIMIT 1
            )
            ORDER BY b.bucket_id
            """
        ).fetchall()
        if latest:
            print("\nLatest sample:")
            print(
                f"  {'Bucket':<16} {'Remain':>8} {'Step %/h':>10} {'WinAvg':>9} {'Proj':>9}  Reset (UTC)"
            )
            for bid, rem, rst, burn, wavg, proj in latest:
                b_s = f"{burn:.2f}" if burn is not None else "-"
                w_s = f"{wavg:.2f}" if wavg is not None else "-"
                p_s = f"{proj:.1f}%" if proj is not None else "-"
                print(
                    f"  {bid:<16} {rem:7.3f}% {b_s:>10} {w_s:>9} {p_s:>9}  {rst or '-'}"
                )

        latest_cr = conn.execute(
            """
            SELECT ts_local, remaining_credits, credits_delta, credits_burn_per_hr, credits_is_topup
            FROM polls
            WHERE remaining_credits IS NOT NULL
            ORDER BY ts_epoch DESC, poll_id DESC
            LIMIT 1
            """
        ).fetchone()
        if latest_cr:
            cr_ts, cr_rem, cr_delta, cr_burn, cr_topup = latest_cr
            burn_str = f"{cr_burn:.2f} cr/hr" if cr_burn is not None else "-"
            if cr_topup:
                delta_str = f"top-up (+{abs(float(cr_delta or 0.0)):g})"
            elif cr_delta is not None:
                delta_str = f"delta={-float(cr_delta):+g}"
            else:
                delta_str = "first sample"
            print(
                f"\nAI Credits: {float(cr_rem):,.0f} remaining "
                f"(step: {burn_str}, {delta_str}, at {cr_ts})"
            )
    finally:
        conn.close()
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    db_path = resolve_db_path(args.db)
    if not db_path.is_file():
        print(f"Database not initialized yet ({db_path}).")
        return 1

    cutoff = time.time() - float(args.days) * 86_400.0
    conn = open_db(db_path)
    try:
        rows = conn.execute(
            """
            SELECT
                bucket_id,
                COUNT(*) AS samples,
                ROUND(SUM(CASE WHEN is_reset = 0 AND delta_pct > 0 THEN delta_pct ELSE 0.0 END), 2) AS total_burned,
                ROUND(SUM(CASE WHEN is_reset = 0 AND dt_seconds IS NOT NULL THEN dt_seconds ELSE 0.0 END) / 3600.0, 2) AS covered_hrs,
                ROUND(SUM(CASE WHEN is_reset = 0 AND burn_pct_per_hr > 0.05 AND dt_seconds IS NOT NULL THEN dt_seconds ELSE 0.0 END) / 3600.0, 2) AS active_hrs,
                ROUND(AVG(CASE WHEN is_reset = 0 AND burn_pct_per_hr > 0.05 THEN burn_pct_per_hr END), 2) AS active_burn_hr,
                ROUND(MAX(CASE WHEN is_reset = 0 THEN burn_pct_per_hr END), 2) AS peak_burn_hr,
                SUM(CASE WHEN is_reset = 1 THEN 1 ELSE 0 END) AS resets
            FROM v_intervals
            WHERE ts_epoch >= ?
            GROUP BY bucket_id
            ORDER BY bucket_id
            """,
            (cutoff,),
        ).fetchall()

        print(f"Longitudinal Quota Summary (last {args.days:g} days)")
        if not rows:
            print("  No samples in window.")
            return 0

        print(
            f"  {'Bucket':<15} {'Samples':>7} {'Burned%':>9} {'Covered':>8} {'Active':>8} "
            f"{'Duty%':>6} {'Act%/h':>8} {'Peak%/h':>8} {'Resets':>6}"
        )
        for bid, n, burned, cov_h, act_h, act_rate, peak_rate, resets in rows:
            duty = (100.0 * act_h / cov_h) if cov_h and cov_h > 0 else 0.0
            ar_s = f"{act_rate:.2f}" if act_rate is not None else "-"
            pr_s = f"{peak_rate:.2f}" if peak_rate is not None else "-"
            print(
                f"  {bid:<15} {n:>7} {burned:>8.2f}% {cov_h:>7.1f}h {act_h:>7.1f}h "
                f"{duty:>5.1f}% {ar_s:>8} {pr_s:>8} {resets:>6}"
            )

        bt = conn.execute(
            """
            SELECT
                bucket_id,
                COUNT(*) AS n,
                ROUND(AVG(ABS(proj_error_pct)), 2) AS mae,
                ROUND(AVG(proj_error_pct), 2) AS bias
            FROM v_forecast_backtest
            GROUP BY bucket_id
            ORDER BY bucket_id
            """
        ).fetchall()
        if bt:
            print(
                "\nForecast Backtest (recorded proj_at_reset vs actual min remaining):"
            )
            print(
                f"  {'Bucket':<15} {'Points':>7} {'MAE%':>8} {'Bias% (+ = too optimistic)':>28}"
            )
            for bid, n, mae, bias in bt:
                print(f"  {bid:<15} {n:>7} {mae:>7.2f}% {bias:>+27.2f}%")

        cr_row = conn.execute(
            """
            SELECT
                COUNT(*) AS samples,
                ROUND(SUM(CASE WHEN credits_is_topup = 0 AND credits_delta > 0 THEN credits_delta ELSE 0.0 END), 2) AS burned,
                ROUND(SUM(CASE WHEN credits_is_topup = 0 AND credits_dt_seconds IS NOT NULL THEN credits_dt_seconds ELSE 0.0 END) / 3600.0, 2) AS covered_hrs,
                ROUND(SUM(CASE WHEN credits_is_topup = 0 AND credits_burn_per_hr > 0.05 AND credits_dt_seconds IS NOT NULL THEN credits_dt_seconds ELSE 0.0 END) / 3600.0, 2) AS active_hrs,
                ROUND(AVG(CASE WHEN credits_is_topup = 0 AND credits_burn_per_hr > 0.05 THEN credits_burn_per_hr END), 2) AS active_burn_hr,
                ROUND(MAX(CASE WHEN credits_is_topup = 0 THEN credits_burn_per_hr END), 2) AS peak_burn_hr,
                SUM(CASE WHEN credits_is_topup = 1 THEN 1 ELSE 0 END) AS topups
            FROM v_credits
            WHERE ts_epoch >= ?
            """,
            (cutoff,),
        ).fetchone()
        latest_cr = conn.execute(
            "SELECT remaining_credits FROM v_credits ORDER BY ts_epoch DESC, poll_id DESC LIMIT 1"
        ).fetchone()
        if cr_row and int(cr_row[0] or 0) > 0 and latest_cr is not None:
            n_cr, cr_burned, cr_cov, cr_act, cr_act_rate, cr_peak, cr_topups = cr_row
            rem_now = float(latest_cr[0])
            duty_cr = (100.0 * cr_act / cr_cov) if cr_cov and cr_cov > 0 else 0.0
            overall_rate = (cr_burned / cr_cov) if cr_cov and cr_cov > 0 else 0.0
            eta_str = (
                f"{rem_now / overall_rate:.1f}h ({rem_now / (overall_rate * 24.0):.1f}d)"
                if overall_rate > 0.05
                else "idle (inf)"
            )
            ar_s = f"{cr_act_rate:.2f}" if cr_act_rate is not None else "-"
            pr_s = f"{cr_peak:.2f}" if cr_peak is not None else "-"
            print("\nAI Credits Summary:")
            print(
                f"  Remain={rem_now:,.0f}  Samples={n_cr}  Burned={cr_burned:,.1f}  "
                f"Covered={cr_cov:.1f}h  Active={cr_act:.1f}h ({duty_cr:.1f}%)"
            )
            print(
                f"  Overall={overall_rate:.2f} cr/h ({overall_rate * 24.0:.1f} cr/day)  "
                f"Active={ar_s} cr/h  Peak={pr_s} cr/h  TopUps={cr_topups}  "
                f"Est. Runway={eta_str}"
            )
    finally:
        conn.close()
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    db_path = resolve_db_path(args.db)
    if not db_path.is_file():
        print(f"Database not initialized yet ({db_path}).", file=sys.stderr)
        return 1

    cutoff = 0.0 if args.days is None else (time.time() - float(args.days) * 86_400.0)
    view_name = (
        "v_credits"
        if getattr(args, "table", "intervals") == "credits"
        else "v_intervals"
    )
    order_clause = (
        "ts_epoch ASC" if view_name == "v_credits" else "ts_epoch ASC, bucket_id ASC"
    )
    conn = open_db(db_path)
    try:
        cur = conn.execute(
            f"SELECT * FROM {view_name} WHERE ts_epoch >= ? ORDER BY {order_clause}",
            (cutoff,),
        )
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
    finally:
        conn.close()

    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="") as out_fh:
            if args.format == "csv":
                writer = csv.writer(out_fh)
                writer.writerow(cols)
                writer.writerows(rows)
            else:
                for row in rows:
                    out_fh.write(json.dumps(dict(zip(cols, row))) + "\n")
    else:
        if args.format == "csv":
            writer = csv.writer(sys.stdout)
            writer.writerow(cols)
            writer.writerows(rows)
        else:
            for row in rows:
                sys.stdout.write(json.dumps(dict(zip(cols, row))) + "\n")
    return 0


def cmd_spa(args: argparse.Namespace) -> int:
    """Build a self-contained HTML/JS SPA exploring quota usage and predictions over all samples."""
    from agent_workflows import quota_spa

    db_path = resolve_db_path(args.db)
    if not db_path.is_file():
        print(f"Database not initialized yet ({db_path}).", file=sys.stderr)
        return 1

    out_path = Path(args.out).expanduser()
    summary = quota_spa.write_spa_from_db(
        db_path,
        out_path,
        days=args.days,
        title=args.title,
    )
    kb = float(summary["bytes"]) / 1024.0
    print(
        f"Wrote quota explorer SPA to {summary['out_path']} "
        f"({kb:.1f} KiB; {summary['ok_polls']} polls, "
        f"{len(summary['buckets'])} buckets, {summary['windows']} windows)"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="agy-quota-collector",
        description="Collect and analyze longitudinal Antigravity quota and agent-load data.",
    )
    p.add_argument(
        "--db",
        default=None,
        help="SQLite database path (default: ~/.local/share/agy-quota/quota_history.db, or AGY_QUOTA_DB).",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    p_col = sub.add_parser(
        "collect", help="Fetch live quota once and append to SQLite."
    )
    p_col.add_argument(
        "-q", "--quiet", action="store_true", help="Suppress stdout on success."
    )
    p_col.add_argument(
        "--force",
        action="store_true",
        help="Poll agy usage immediately even if no agy/aw process is active.",
    )
    p_col.add_argument(
        "--with-credits",
        action="store_true",
        help=(
            "Also query agy -p /credits on this poll "
            "(normally only when a bucket <= 5%% or >= 12h old)."
        ),
    )
    p_col.set_defaults(func=cmd_collect)

    p_bf = sub.add_parser(
        "backfill", help="Import existing samples from agy-quota's 6h history."
    )
    p_bf.add_argument(
        "--source",
        default=None,
        help="Path to quota_history.json (default: ~/.gemini/antigravity-cli/quota_history.json).",
    )
    p_bf.set_defaults(func=cmd_backfill)

    p_st = sub.add_parser(
        "status", help="Show database stats and latest recorded quota sample."
    )
    p_st.set_defaults(func=cmd_status)

    p_rep = sub.add_parser(
        "report",
        help="Print longitudinal burn, duty-cycle, and forecast backtest summary.",
    )
    p_rep.add_argument(
        "--days",
        type=float,
        default=7.0,
        help="Lookback window in days (default: 7).",
    )
    p_rep.set_defaults(func=cmd_report)

    p_exp = sub.add_parser(
        "export",
        help="Export v_intervals or v_credits to CSV or JSONL for external analysis.",
    )
    p_exp.add_argument("--table", choices=("intervals", "credits"), default="intervals")
    p_exp.add_argument("--format", choices=("csv", "jsonl"), default="csv")
    p_exp.add_argument(
        "--days", type=float, default=None, help="Optional lookback window in days."
    )
    p_exp.add_argument(
        "-o", "--out", default=None, help="Output file path (defaults to stdout)."
    )
    p_exp.set_defaults(func=cmd_export)

    p_spa = sub.add_parser(
        "spa",
        help="Generate a self-contained HTML/JS SPA exploring quota usage and predictions over all samples.",
    )
    p_spa.add_argument(
        "-o",
        "--out",
        default="agy-quota-explorer.html",
        help="Output HTML file path (default: agy-quota-explorer.html).",
    )
    p_spa.add_argument(
        "--days",
        type=float,
        default=None,
        help="Optional lookback window in days (default: all recorded samples).",
    )
    p_spa.add_argument(
        "--title",
        default="Antigravity Quota & Predictions Explorer",
        help="Document title for the generated SPA.",
    )
    p_spa.set_defaults(func=cmd_spa)

    return p


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
