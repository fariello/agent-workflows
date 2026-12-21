#!/usr/bin/env python3
"""Clean old Antigravity (agy) sessions created by aw runners and workflows.

Safely identifies aw-generated Antigravity conversations using exact run/worktree
provenance and prompt/title signatures, enforces a minimum age threshold (default
4h), protects active, locked, current, and live-run sessions, and delegates
conversation removal to ``agy conversations clean --yes`` in bounded chunks.
Optionally prunes orphaned ``brain/<id>/`` directories left behind after
conversation cleanup.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

from agent_workflows import agent_schema, agy_sessions


DEFAULT_OLDER_THAN = "4h"
DEFAULT_CHUNK_SIZE = 100

# Default regex patterns matching conversations created by aw runners and workflows.
DEFAULT_AW_PATTERNS: tuple[str, ...] = (
    r" # ",
    r"\(untitled\)",
    r"You are auditing ONE Implementation",
    r"Execute Plan",
    r"Execute IPD\b",
    r"Review IPD\b",
    r"Graduate backlog\b",
    r"/aw-plan-review \.aw",
    r"/plan-review \.aw/",
    r"/aw-spec-review \.aw",
    r"/spec-review \.aw/",
    r"/aw-verify-execution \.aw",
    r"/verify-execution \.aw",
)

# Opt-in patterns (--include-probes) matching automated sandbox/test probe sessions.
PROBE_PATTERNS: tuple[str, ...] = (
    r"Authorized sandbox probe",
    r"Authorized sandbox sensitivity",
    r"You are running inside a temporary",
    r"Reply with the single word OK\.",
    r"Use ONLY your built-in file",
)

_DURATION_RE = re.compile(r"^\s*(\d+)\s*([smhdw]?)\s*$", re.IGNORECASE)
_UUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
_CONV_LINE_RE = re.compile(
    r"^(?P<cid>[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})"
    r"\s+(?P<size>[0-9.]+\s*[KMGTP]?B)"
    r"\s+(?P<modified>\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2})"
    r"\s+(?P<status>\S+)"
    r"\s+(?P<title>.*)$"
)
_SIZE_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*([KMGTP]?B)\s*$", re.IGNORECASE)
_SIZE_UNITS: dict[str, int] = {
    "B": 1,
    "KB": 1024,
    "MB": 1024**2,
    "GB": 1024**3,
    "TB": 1024**4,
    "PB": 1024**5,
}
_ACTIVE_RUN_STATUSES = frozenset({"running", "queued", "in_progress", "in-progress"})


@dataclass
class ConversationRow:
    conversation_id: str
    size_bytes: int
    modified_dt: datetime.datetime
    status: str
    title: str


@dataclass
class CleanCandidate:
    conversation_id: str
    size_bytes: int
    last_modified: datetime.datetime
    status: str
    title: str
    match_reasons: tuple[str, ...]


@dataclass
class OrphanBrainCandidate:
    conversation_id: str
    path: Path
    size_bytes: int
    last_modified: datetime.datetime


def parse_duration(spec: str) -> datetime.timedelta:
    """Parse a duration string such as '4h', '30m', '2d', '1w', or '0'."""
    m = _DURATION_RE.match(spec or "")
    if not m:
        raise ValueError(
            f"invalid duration {spec!r}; expected e.g. '30m', '4h', '2d', '1w', or '0'"
        )
    amount = int(m.group(1))
    unit = (m.group(2) or "s").lower()
    if unit == "s":
        return datetime.timedelta(seconds=amount)
    if unit == "m":
        return datetime.timedelta(minutes=amount)
    if unit == "h":
        return datetime.timedelta(hours=amount)
    if unit == "d":
        return datetime.timedelta(days=amount)
    if unit == "w":
        return datetime.timedelta(weeks=amount)
    raise ValueError(f"unsupported duration unit {unit!r} in {spec!r}")


def parse_size_bytes(text: str) -> int:
    """Parse a human-readable size string like '74.8 MB' into bytes."""
    m = _SIZE_RE.match(text or "")
    if not m:
        return 0
    val = float(m.group(1))
    unit = m.group(2).upper()
    return int(val * _SIZE_UNITS.get(unit, 1))


def format_bytes(num_bytes: int) -> str:
    """Format a byte count into a compact human-readable string."""
    value = float(max(0, num_bytes))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024.0 or unit == "TB":
            if unit == "B":
                return f"{int(value)} B"
            return f"{value:.1f} {unit}"
        value /= 1024.0
    return f"{num_bytes} B"


def _local_tz() -> datetime.tzinfo:
    return datetime.datetime.now().astimezone().tzinfo or datetime.timezone.utc


def parse_agy_conversations_list(output: str) -> list[ConversationRow]:
    """Parse the tabular output of ``agy conversations list --limit 0``."""
    tz = _local_tz()
    rows: list[ConversationRow] = []
    for raw_line in output.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        m = _CONV_LINE_RE.match(line)
        if not m:
            continue
        try:
            mod_naive = datetime.datetime.strptime(
                m.group("modified"), "%Y-%m-%d %H:%M"
            )
            mod_dt = mod_naive.replace(tzinfo=tz)
        except ValueError:
            continue
        rows.append(
            ConversationRow(
                conversation_id=m.group("cid"),
                size_bytes=parse_size_bytes(m.group("size")),
                modified_dt=mod_dt,
                status=m.group("status"),
                title=m.group("title").strip(),
            )
        )
    return rows


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def _extract_session_ids_from_state(state: dict) -> set[str]:
    """Extract Antigravity conversation UUIDs recorded in a run state dict."""
    found: set[str] = set()

    def _add(val: object) -> None:
        if isinstance(val, str) and _UUID_RE.match(val.strip()):
            found.add(val.strip())

    _add(state.get("session_id"))
    _add(state.get("review_sweep_session"))
    set_sessions = state.get("set_sessions")
    if isinstance(set_sessions, dict):
        for v in set_sessions.values():
            _add(v)
    items = state.get("items")
    if isinstance(items, list):
        for item in items:
            if isinstance(item, dict):
                _add(item.get("session_id"))
                _add(item.get("conversation_id"))
    return found


def collect_aw_run_sessions(repo_root: Path | None) -> tuple[set[str], set[str]]:
    """Return ``(finished_run_cids, active_run_cids)`` from ``.aw/records/runs/``.

    If ``repo_root`` is None or contains no ``.aw/records/runs`` directory, both
    sets are empty.
    """
    finished: set[str] = set()
    active: set[str] = set()
    if repo_root is None:
        return finished, active
    runs_dir = repo_root / ".aw" / "records" / "runs"
    if not runs_dir.is_dir():
        return finished, active

    for run_dir in runs_dir.iterdir():
        if not run_dir.is_dir():
            continue
        state_file = run_dir / "state.json"
        if not state_file.is_file():
            continue
        try:
            state = json.loads(state_file.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            continue
        if not isinstance(state, dict):
            continue
        cids = _extract_session_ids_from_state(state)
        if not cids:
            continue
        status = str(state.get("status") or "").strip().lower()
        pid_raw = state.get("pid")
        is_live = status in _ACTIVE_RUN_STATUSES or (
            isinstance(pid_raw, int)
            and _pid_alive(pid_raw)
            and status
            not in ("completed", "done", "failed", "stopped", "cancelled", "canceled")
        )
        if is_live:
            active.update(cids)
        else:
            finished.update(cids)

    # Never mark a session finished if any live run still references it.
    finished -= active
    return finished, active


@dataclass
class _HistoryMeta:
    workspace: str
    first_prompt: str
    last_ts: int


def _load_history_index(app_data_dir: Path) -> dict[str, _HistoryMeta]:
    """Index ``history.jsonl`` by conversationId -> workspace, first_prompt, last_ts."""
    history_file = app_data_dir / "history.jsonl"
    index: dict[str, _HistoryMeta] = {}
    if not history_file.is_file():
        return index
    try:
        with history_file.open(encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                if not isinstance(obj, dict):
                    continue
                cid = obj.get("conversationId")
                if not isinstance(cid, str) or not cid:
                    continue
                ws = str(obj.get("workspace") or "")
                ts_raw = obj.get("timestamp")
                ts_ms = int(ts_raw) if isinstance(ts_raw, (int, float)) else 0
                disp = str(obj.get("display") or "").replace("\n", " ").strip()
                entry = index.get(cid)
                if entry is None:
                    index[cid] = _HistoryMeta(
                        workspace=ws,
                        first_prompt=disp,
                        last_ts=ts_ms,
                    )
                else:
                    if not entry.workspace and ws:
                        entry.workspace = ws
                    if not entry.first_prompt and disp:
                        entry.first_prompt = disp
                    if ts_ms > entry.last_ts:
                        entry.last_ts = ts_ms
    except OSError:
        pass
    return index


def _latest_mtime(paths: Sequence[Path]) -> datetime.datetime | None:
    """Return the latest filesystem mtime among existing paths, or None."""
    latest_ts: float | None = None
    for p in paths:
        try:
            st = p.stat()
            if latest_ts is None or st.st_mtime > latest_ts:
                latest_ts = st.st_mtime
        except OSError:
            continue
    if latest_ts is None:
        return None
    return datetime.datetime.fromtimestamp(latest_ts).astimezone()


def _dir_size_and_mtime(root: Path) -> tuple[int, datetime.datetime]:
    """Compute total disk bytes and latest mtime inside a directory tree."""
    total = 0
    latest_ts = 0.0
    try:
        st = root.stat()
        latest_ts = st.st_mtime
    except OSError:
        pass
    for dirpath, _dirnames, filenames in os.walk(root):
        try:
            dst = os.stat(dirpath)
            if dst.st_mtime > latest_ts:
                latest_ts = dst.st_mtime
        except OSError:
            pass
        for fname in filenames:
            fpath = os.path.join(dirpath, fname)
            try:
                fst = os.lstat(fpath)
                total += fst.st_size
                if fst.st_mtime > latest_ts:
                    latest_ts = fst.st_mtime
            except OSError:
                pass
    dt = (
        datetime.datetime.fromtimestamp(latest_ts).astimezone()
        if latest_ts > 0
        else datetime.datetime.now().astimezone()
    )
    return total, dt


def _workspace_is_aw_worktree(workspace: str) -> bool:
    if not workspace:
        return False
    norm = workspace.replace("\\", "/")
    return "/.aw/worktrees/" in norm or norm.endswith("/.aw/worktrees")


def _effective_modified_dt(
    row: ConversationRow,
    app_data_dir: Path,
    hist_entry: _HistoryMeta | None,
) -> datetime.datetime:
    """Return the most recent modification timestamp across all local signals."""
    candidates: list[datetime.datetime] = [row.modified_dt]
    if hist_entry and hist_entry.last_ts > 0:
        candidates.append(
            datetime.datetime.fromtimestamp(hist_entry.last_ts / 1000.0).astimezone()
        )
    fs_dt = _latest_mtime(
        [
            app_data_dir / "conversations" / f"{row.conversation_id}.db",
            app_data_dir / "brain" / row.conversation_id,
            app_data_dir
            / "brain"
            / row.conversation_id
            / ".system_generated"
            / "logs"
            / "transcript.jsonl",
        ]
    )
    if fs_dt is not None:
        candidates.append(fs_dt)
    return max(candidates)


def _match_conversation(
    row: ConversationRow,
    hist_entry: _HistoryMeta | None,
    finished_run_cids: set[str],
    aw_regexes: Sequence[re.Pattern[str]],
    probe_regexes: Sequence[re.Pattern[str]],
    custom_regexes: Sequence[re.Pattern[str]],
) -> tuple[str, ...]:
    """Return non-empty tuple of match reasons if this conversation is an aw session."""
    reasons: list[str] = []
    if row.conversation_id in finished_run_cids:
        reasons.append("aw-run-record")

    workspace = hist_entry.workspace if hist_entry else ""
    if _workspace_is_aw_worktree(workspace):
        reasons.append("aw-worktree")

    first_prompt = hist_entry.first_prompt if hist_entry else ""
    haystacks = [h for h in (row.title, first_prompt) if h]

    if any(rx.search(h) for rx in aw_regexes for h in haystacks):
        reasons.append("aw-pattern")
    if any(rx.search(h) for rx in probe_regexes for h in haystacks):
        reasons.append("probe-pattern")
    if any(rx.search(h) for rx in custom_regexes for h in haystacks):
        reasons.append("custom-pattern")

    return tuple(reasons)


def find_repo_root(start: Path) -> Path | None:
    """Locate nearest enclosing directory containing ``.aw/records/runs``."""
    cur = start.resolve()
    for candidate in (cur, *cur.parents):
        if (candidate / ".aw" / "records" / "runs").is_dir():
            return candidate
    return None


def find_orphaned_brain_dirs(
    app_data_dir: Path,
    live_conversation_ids: set[str],
    *,
    now: datetime.datetime,
    older_than: datetime.timedelta,
    current_session_id: str | None,
    active_run_cids: set[str],
    extra_orphan_ids: set[str] | None = None,
) -> tuple[list[OrphanBrainCandidate], dict[str, int]]:
    """Find unlocked ``brain/<uuid>/`` directories with no matching conversation DB."""
    brain_dir = app_data_dir / "brain"
    conv_dir = app_data_dir / "conversations"
    skipped: dict[str, int] = {}
    orphans: list[OrphanBrainCandidate] = []
    if not brain_dir.is_dir():
        return orphans, skipped

    db_ids: set[str] = set(live_conversation_ids)
    if conv_dir.is_dir():
        for entry in conv_dir.iterdir():
            if entry.is_file():
                stem = entry.name.split(".", 1)[0]
                if _UUID_RE.match(stem):
                    db_ids.add(stem)
    if extra_orphan_ids:
        db_ids -= extra_orphan_ids

    for child in sorted(brain_dir.iterdir(), key=lambda p: p.name):
        if not child.is_dir() or child.name.startswith("."):
            continue
        cid = child.name
        if not _UUID_RE.match(cid):
            continue
        if cid in db_ids:
            continue
        if current_session_id and cid == current_session_id:
            skipped["current-session"] = skipped.get("current-session", 0) + 1
            continue
        if cid in active_run_cids:
            skipped["active-aw-run"] = skipped.get("active-aw-run", 0) + 1
            continue
        if agy_sessions._is_session_active(app_data_dir, cid):
            skipped["presence-locked"] = skipped.get("presence-locked", 0) + 1
            continue
        size_bytes, mtime = _dir_size_and_mtime(child)
        if now - mtime < older_than:
            skipped["too-recent"] = skipped.get("too-recent", 0) + 1
            continue
        orphans.append(
            OrphanBrainCandidate(
                conversation_id=cid,
                path=child,
                size_bytes=size_bytes,
                last_modified=mtime,
            )
        )
    return orphans, skipped


def _count_orphaned_brain_dirs_quick(
    app_data_dir: Path, live_conversation_ids: set[str]
) -> int:
    """Fast count of brain/<uuid> directories with no matching conversation DB."""
    brain_dir = app_data_dir / "brain"
    conv_dir = app_data_dir / "conversations"
    if not brain_dir.is_dir():
        return 0
    db_ids: set[str] = set(live_conversation_ids)
    if conv_dir.is_dir():
        for entry in conv_dir.iterdir():
            if entry.is_file():
                stem = entry.name.split(".", 1)[0]
                if _UUID_RE.match(stem):
                    db_ids.add(stem)
    count = 0
    for child in brain_dir.iterdir():
        if child.is_dir() and _UUID_RE.match(child.name) and child.name not in db_ids:
            count += 1
    return count


def _list_agy_conversations(agy_bin: str) -> tuple[list[ConversationRow], str | None]:
    """Run ``agy conversations list --limit 0 --sort age`` and parse rows."""
    try:
        proc = subprocess.run(
            [agy_bin, "conversations", "list", "--limit", "0", "--sort", "age"],
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return [], f"agy executable not found: {agy_bin}"
    except OSError as exc:
        return [], f"failed to invoke {agy_bin}: {exc}"
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()
        return [], f"{agy_bin} conversations list exited {proc.returncode}: {err}"
    return parse_agy_conversations_list(proc.stdout), None


def _run_agy_clean_chunks(
    agy_bin: str,
    ids: Sequence[str],
    chunk_size: int,
) -> tuple[int, list[str]]:
    """Invoke ``agy conversations clean --yes <ids...>`` in bounded chunks."""
    deleted = 0
    errors: list[str] = []
    step = max(1, chunk_size)
    for start in range(0, len(ids), step):
        batch = list(ids[start : start + step])
        try:
            proc = subprocess.run(
                [agy_bin, "conversations", "clean", "--yes", *batch],
                capture_output=True,
                text=True,
                check=False,
            )
        except OSError as exc:
            errors.append(f"failed to invoke {agy_bin} clean: {exc}")
            continue
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or "").strip()
            errors.append(
                f"{agy_bin} conversations clean exited {proc.returncode} on batch "
                f"{start // step + 1}: {err}"
            )
            continue
        deleted += len(batch)
    return deleted, errors


def _prune_brain_dirs(
    app_data_dir: Path,
    orphans: Sequence[OrphanBrainCandidate],
) -> tuple[int, int, list[str]]:
    """Remove orphaned brain/<id>/ dirs and matching stale presence/annotation files."""
    removed = 0
    reclaimed = 0
    errors: list[str] = []
    for item in orphans:
        cid = item.conversation_id
        # Re-check lock right before deletion.
        if agy_sessions._is_session_active(app_data_dir, cid):
            continue
        try:
            if item.path.is_dir():
                shutil.rmtree(item.path)
            removed += 1
            reclaimed += item.size_bytes
        except OSError as exc:
            errors.append(f"failed to remove brain dir {cid}: {exc}")
            continue
        # Remove stale unlocked presence lockfile if present.
        lock_file = app_data_dir / "presence" / f"{cid}.lock"
        if lock_file.is_file():
            try:
                lock_file.unlink()
            except OSError:
                pass
        # Remove orphaned annotation file(s) for the same UUID if present.
        ann_dir = app_data_dir / "annotations"
        if ann_dir.is_dir():
            for ann in ann_dir.glob(f"{cid}*"):
                if ann.is_file():
                    try:
                        ann.unlink()
                    except OSError:
                        pass
    return removed, reclaimed, errors


def add_arguments(
    parser: argparse.ArgumentParser,
    *,
    include_common: bool = True,
) -> argparse.ArgumentParser:
    parser.add_argument(
        "--older-than",
        default=DEFAULT_OLDER_THAN,
        help=(
            "Only clean sessions last modified at least this long ago "
            "(e.g. 30m, 4h, 2d, 1w, or 0 to disable; default: 4h)."
        ),
    )
    parser.add_argument(
        "--apply",
        "-y",
        "--yes",
        dest="apply",
        action="store_true",
        help="Delete matched sessions (default without --apply/--yes is preview-only dry run).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview matched sessions without deleting anything (default; overrides --apply).",
    )
    parser.add_argument(
        "--include-probes",
        action="store_true",
        help="Also match automated sandbox probe and /tmp test-fixture sessions.",
    )
    parser.add_argument(
        "--pattern",
        action="append",
        default=[],
        metavar="REGEX",
        help="Additional regex pattern to match against conversation title or first prompt (repeatable).",
    )
    parser.add_argument(
        "--no-default-patterns",
        action="store_true",
        help="Disable default aw title/prompt patterns (match only via run/worktree provenance or --pattern).",
    )
    parser.add_argument(
        "--prune-orphaned-brain",
        action="store_true",
        help=(
            "Also remove orphaned brain/<id>/ directories (older than --older-than and unlocked) "
            "whose conversation .db is already gone or cleaned in this run."
        ),
    )
    parser.add_argument(
        "--repo",
        default=None,
        help="Repository root to inspect for .aw/records/runs provenance (default: auto-detect from cwd).",
    )
    parser.add_argument(
        "--app-data-dir",
        default=None,
        help="Override Antigravity app data directory (default: ~/.gemini/antigravity-cli).",
    )
    parser.add_argument(
        "--agy-bin",
        default=None,
        help="Override the agy CLI executable path (default: agy on PATH).",
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=DEFAULT_CHUNK_SIZE,
        help=f"Maximum conversation IDs passed per agy clean invocation (default: {DEFAULT_CHUNK_SIZE}).",
    )
    if include_common:
        parser.add_argument(
            "--json",
            action="store_true",
            help="Emit machine-readable JSON output.",
        )
        parser.add_argument(
            "--agent",
            action="store_true",
            help="Emit a schema-valid aw.agent/v1 JSONL record.",
        )
        parser.add_argument(
            "--fields",
            default=None,
            help="Comma-separated field projection for --agent output.",
        )
        parser.add_argument(
            "--verbose",
            action="store_true",
            help="Include matched conversation details in --agent output.",
        )
    return parser


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="aw agy clean-sessions",
        description=(
            "Delete old Antigravity (agy) conversation sessions created by aw runners "
            "and workflows. Previews matched sessions by default; pass --apply or --yes "
            "to delete them."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""EXAMPLES:
  # Preview aw-generated sessions older than 4 hours (default):
  aw agy clean-sessions

  # Delete aw-generated sessions older than 4 hours:
  aw agy clean-sessions --apply

  # Delete aw-generated sessions AND automated probe/test sessions older than 2 hours:
  aw agy clean-sessions --older-than 2h --include-probes --apply

  # Also prune orphaned ~/.gemini/antigravity-cli/brain/<id>/ directories:
  aw agy clean-sessions --older-than 4h --prune-orphaned-brain --apply

  # Preview with a custom regex pattern and JSON output:
  aw agy clean-sessions --pattern "my-temp-batch" --json
""",
    )
    return add_arguments(parser, include_common=True)


def parse_args(argv: Iterable[str] | None = None) -> argparse.Namespace:
    return build_parser().parse_args(list(argv) if argv is not None else None)


def _parse_fields_arg(raw_fields: str | None) -> list[str] | None:
    if not raw_fields:
        return None
    parts = [p.strip() for p in str(raw_fields).split(",") if p.strip()]
    return parts or None


def _emit_json_error(msg: str, exit_code: int) -> int:
    sys.stdout.write(
        json.dumps(
            {
                "error": agent_schema.redact_home_paths(msg),
                "exit": exit_code,
            },
            indent=2,
        )
        + "\n"
    )
    return exit_code


def _emit_agent_error(msg: str, exit_code: int, fields_arg: str | None) -> int:
    rec: dict[str, object] = {
        "schema": agent_schema.SCHEMA_VERSION,
        "kind": "error",
        "cmd": "agy clean-sessions",
        "outcome": "error",
        "exit": exit_code,
        "verified": False,
        "complete": False,
        "error": agent_schema.redact_home_paths(msg),
        "next": None,
    }
    projected = agent_schema.filter_record_fields(rec, _parse_fields_arg(fields_arg))
    sys.stdout.write(agent_schema.render_guarded_jsonl_record(projected))
    return exit_code


def run_from_args(args: argparse.Namespace) -> int:
    agent_mode = bool(getattr(args, "agent", False))
    json_mode = bool(getattr(args, "json", False))
    fields_arg = getattr(args, "fields", None)
    verbose_mode = bool(getattr(args, "verbose", False))

    try:
        older_than = parse_duration(args.older_than)
    except ValueError as exc:
        if agent_mode:
            return _emit_agent_error(str(exc), 2, fields_arg)
        if json_mode:
            return _emit_json_error(str(exc), 2)
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.chunk_size <= 0:
        msg = "--chunk-size must be a positive integer"
        if agent_mode:
            return _emit_agent_error(msg, 2, fields_arg)
        if json_mode:
            return _emit_json_error(msg, 2)
        print(f"error: {msg}", file=sys.stderr)
        return 2

    try:
        custom_regexes = [re.compile(p) for p in (args.pattern or [])]
    except re.error as exc:
        msg = f"invalid --pattern regex: {exc}"
        if agent_mode:
            return _emit_agent_error(msg, 2, fields_arg)
        if json_mode:
            return _emit_json_error(msg, 2)
        print(f"error: {msg}", file=sys.stderr)
        return 2

    aw_regexes = (
        [] if args.no_default_patterns else [re.compile(p) for p in DEFAULT_AW_PATTERNS]
    )
    probe_regexes = (
        [re.compile(p) for p in PROBE_PATTERNS] if args.include_probes else []
    )

    dry_run = bool(args.dry_run) or not bool(args.apply)
    app_data_dir = (
        Path(args.app_data_dir).expanduser().resolve()
        if args.app_data_dir
        else Path.home() / ".gemini" / "antigravity-cli"
    )
    agy_bin = args.agy_bin or shutil.which("agy") or "agy"
    repo_root = (
        Path(args.repo).expanduser().resolve()
        if args.repo
        else find_repo_root(Path.cwd())
    )
    current_session_id = (
        os.environ.get("ANTIGRAVITY_CONVERSATION_ID") or ""
    ).strip() or None
    now = datetime.datetime.now().astimezone()

    rows, list_err = _list_agy_conversations(agy_bin)
    if list_err is not None:
        if agent_mode:
            return _emit_agent_error(list_err, 2, fields_arg)
        if json_mode:
            return _emit_json_error(list_err, 2)
        print(f"error: {list_err}", file=sys.stderr)
        return 2

    finished_run_cids, active_run_cids = collect_aw_run_sessions(repo_root)
    history_index = _load_history_index(app_data_dir)

    matched: list[CleanCandidate] = []
    skipped_by_reason: dict[str, int] = {}

    def _skip(reason: str) -> None:
        skipped_by_reason[reason] = skipped_by_reason.get(reason, 0) + 1

    live_cids = {r.conversation_id for r in rows}

    for row in rows:
        hist_entry = history_index.get(row.conversation_id)
        reasons = _match_conversation(
            row=row,
            hist_entry=hist_entry,
            finished_run_cids=finished_run_cids,
            aw_regexes=aw_regexes,
            probe_regexes=probe_regexes,
            custom_regexes=custom_regexes,
        )
        if not reasons:
            _skip("unmatched")
            continue

        if current_session_id and row.conversation_id == current_session_id:
            _skip("current-session")
            continue
        if row.status.lower() != "idle":
            _skip("active-status")
            continue
        if row.conversation_id in active_run_cids:
            _skip("active-aw-run")
            continue
        if agy_sessions._is_session_active(app_data_dir, row.conversation_id):
            _skip("presence-locked")
            continue

        eff_dt = _effective_modified_dt(row, app_data_dir, hist_entry)
        if now - eff_dt < older_than:
            _skip("too-recent")
            continue

        matched.append(
            CleanCandidate(
                conversation_id=row.conversation_id,
                size_bytes=row.size_bytes,
                last_modified=eff_dt,
                status=row.status,
                title=row.title,
                match_reasons=reasons,
            )
        )

    matched_ids = [c.conversation_id for c in matched]
    matched_bytes = sum(c.size_bytes for c in matched)

    orphan_candidates: list[OrphanBrainCandidate] = []
    orphan_skipped: dict[str, int] = {}
    quick_orphan_count = 0
    if args.prune_orphaned_brain:
        orphan_candidates, orphan_skipped = find_orphaned_brain_dirs(
            app_data_dir,
            live_cids,
            now=now,
            older_than=older_than,
            current_session_id=current_session_id,
            active_run_cids=active_run_cids,
            extra_orphan_ids=set(matched_ids),
        )
    else:
        quick_orphan_count = _count_orphaned_brain_dirs_quick(app_data_dir, live_cids)

    deleted_conversations = 0
    deleted_orphans = 0
    reclaimed_orphan_bytes = 0
    errors: list[str] = []

    if not dry_run:
        if matched_ids:
            deleted_conversations, clean_errs = _run_agy_clean_chunks(
                agy_bin, matched_ids, args.chunk_size
            )
            errors.extend(clean_errs)
        if args.prune_orphaned_brain and orphan_candidates:
            deleted_orphans, reclaimed_orphan_bytes, prune_errs = _prune_brain_dirs(
                app_data_dir, orphan_candidates
            )
            errors.extend(prune_errs)

    payload = {
        "dry_run": dry_run,
        "older_than": args.older_than,
        "total_conversations": len(rows),
        "matched_conversations": [
            {
                "conversation_id": c.conversation_id,
                "size_bytes": c.size_bytes,
                "last_modified": c.last_modified.isoformat(),
                "status": c.status,
                "title": c.title,
                "reasons": list(c.match_reasons),
            }
            for c in matched
        ],
        "matched_count": len(matched),
        "matched_bytes": matched_bytes,
        "skipped_by_reason": skipped_by_reason,
        "deleted_conversations": deleted_conversations,
        "prune_orphaned_brain": bool(args.prune_orphaned_brain),
        "orphaned_brain_matched_count": len(orphan_candidates),
        "orphaned_brain_matched_bytes": sum(o.size_bytes for o in orphan_candidates),
        "orphaned_brain_skipped": orphan_skipped,
        "deleted_orphaned_brain": deleted_orphans,
        "reclaimed_orphan_bytes": reclaimed_orphan_bytes,
        "orphaned_brain_unpruned_count": quick_orphan_count,
        "errors": errors,
    }

    if agent_mode:
        exit_code = 1 if errors else 0
        has_work = bool(matched or orphan_candidates)
        outcome = (
            "error"
            if errors
            else (
                "preview"
                if (dry_run and has_work)
                else ("ok" if (deleted_conversations or deleted_orphans) else "clean")
            )
        )
        next_cmd = "aw agy clean-sessions --apply" if (dry_run and has_work) else None
        rec: dict[str, object] = {
            "schema": agent_schema.SCHEMA_VERSION,
            "kind": "result",
            "cmd": "agy clean-sessions",
            "outcome": outcome,
            "exit": exit_code,
            "verified": True,
            "complete": True,
            "preview": dry_run,
            "applied": not dry_run,
            "evidence": ["agy-conversations-list"],
            "next": next_cmd,
            "dry_run": dry_run,
            "older_than": args.older_than,
            "total_conversations": len(rows),
            "matched_count": len(matched),
            "matched_bytes": matched_bytes,
            "deleted_conversations": deleted_conversations,
            "orphaned_brain_matched_count": len(orphan_candidates),
            "deleted_orphaned_brain": deleted_orphans,
            "orphaned_brain_unpruned_count": quick_orphan_count,
        }
        if verbose_mode:
            rec["matched_conversations"] = agent_schema.redact_home_paths(
                payload["matched_conversations"]
            )
            rec["skipped_by_reason"] = skipped_by_reason
        if errors:
            rec["errors"] = [agent_schema.redact_home_paths(e) for e in errors]
        projected = agent_schema.filter_record_fields(
            rec, _parse_fields_arg(fields_arg)
        )
        sys.stdout.write(agent_schema.render_guarded_jsonl_record(projected))
        return exit_code

    if args.json:
        print(json.dumps(payload, indent=2))
        return 1 if errors else 0

    mode_label = (
        "DRY RUN (preview only; pass --apply to delete)" if dry_run else "APPLIED"
    )
    print(f"aw agy clean-sessions [{mode_label}]")
    print(
        f"Scanned {len(rows)} conversation(s); cutoff --older-than {args.older_than}."
    )
    if matched:
        print(
            f"Matched {len(matched)} conversation(s) ({format_bytes(matched_bytes)}):"
        )
        for c in matched[:40]:
            ts_str = c.last_modified.strftime("%Y-%m-%d %H:%M")
            reasons_str = ",".join(c.match_reasons)
            title_snip = c.title if len(c.title) <= 64 else f"{c.title[:61]}..."
            print(
                f"  {c.conversation_id}  {format_bytes(c.size_bytes):>8}  "
                f"{ts_str}  [{reasons_str}]  {title_snip}"
            )
        if len(matched) > 40:
            print(f"  ... and {len(matched) - 40} more conversation(s).")
    else:
        print("Matched 0 conversation(s).")

    protected_parts = [
        f"{k}={v}"
        for k, v in sorted(skipped_by_reason.items())
        if k != "unmatched" and v > 0
    ]
    if protected_parts:
        print(f"Protected / skipped matched candidates: {', '.join(protected_parts)}.")

    if args.prune_orphaned_brain:
        orphan_bytes = sum(o.size_bytes for o in orphan_candidates)
        if dry_run:
            print(
                f"Orphaned brain/ dirs to prune: {len(orphan_candidates)} "
                f"({format_bytes(orphan_bytes)})."
            )
        else:
            print(
                f"Deleted {deleted_conversations} conversation(s) and pruned "
                f"{deleted_orphans} orphaned brain/ dir(s) "
                f"({format_bytes(reclaimed_orphan_bytes)})."
            )
    else:
        if not dry_run:
            print(
                f"Deleted {deleted_conversations} conversation(s) "
                f"({format_bytes(matched_bytes)})."
            )
        if quick_orphan_count > 0:
            print(
                f"Note: {quick_orphan_count} orphaned brain/ dir(s) exist without a "
                "conversation .db; pass --prune-orphaned-brain to clean them too."
            )

    if dry_run and (matched or orphan_candidates):
        print("Run again with --apply to perform deletion.")

    for err in errors:
        print(f"error: {err}", file=sys.stderr)

    return 1 if errors else 0


def main(argv: Iterable[str] | None = None) -> int:
    args = parse_args(argv)
    return run_from_args(args)


if __name__ == "__main__":
    raise SystemExit(main())
