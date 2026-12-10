"""Live viewer for an active or completed driver run (`aw runs watch`).

Attaches to a run directory under `.aw/records/runs/<run-id>/`, tails the active
session JSONL file(s) through the host's native event renderer (`render_agy_event`,
`render_event`, `render_kiro_event`, or `render_codex_event`), switches automatically across execute,
verify, and subsequent queue-item sessions, and renders the live `Statusline`
footer on interactive terminals.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import time
from typing import Any, Mapping, TextIO

from agent_workflows import (
    agent_schema,
    project_context,
    render_stream as rs,
    run_viewer,
    term as term_mod,
)


_SUCCESS_STATUSES = frozenset(
    (
        "executed",
        "reviewed",
        "verified",
        "retired",
        "verified-split",
        "auto-approved",
        "done",
    )
)
_FAIL_STATUSES = frozenset(
    (
        "failed",
        "fail-gate",
        "fail-merge",
        "fail-verify",
        "fail-depend",
        "fail-lane",
        "fail-test",
        "error",
        "stalled",
        "aborted",
        "refused",
    )
)


def _runs_root(repo_root: Path) -> Path:
    for rel in ((".aw", "records", "runs"), (".aw", "runs"), (".agents", "runs")):
        cand = repo_root.joinpath(*rel)
        if cand.is_dir():
            return cand
    return repo_root / ".aw" / "records" / "runs"


def _pid_is_alive(pid: int) -> bool:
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


def _read_driver_lock_pid(run_dir: Path) -> int | None:
    lock_path = run_dir / "driver.lock"
    if not lock_path.is_file():
        return None
    try:
        raw = lock_path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return None
    if not raw:
        return None
    try:
        obj = json.loads(raw)
        if isinstance(obj, dict) and isinstance(obj.get("pid"), int):
            return obj["pid"]
    except Exception:
        pass
    for tok in raw.split():
        if tok.isdigit():
            return int(tok)
        if tok.startswith("pid=") and tok[4:].isdigit():
            return int(tok[4:])
    return None


def is_run_live(run_dir: Path) -> bool:
    holder = run_viewer.driver_holder_state(run_dir)
    if holder == run_viewer.HOLDER_LIVE:
        return True
    if holder == run_viewer.HOLDER_NONE:
        return False
    pid = _read_driver_lock_pid(run_dir)
    if pid is None:
        return False
    return _pid_is_alive(pid)


def _load_state(run_dir: Path) -> dict[str, Any]:
    state_path = run_dir / "state.json"
    if not state_path.is_file():
        return {}
    try:
        data = json.loads(state_path.read_text(encoding="utf-8", errors="replace"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def list_live_run_dirs(repo_root: Path) -> list[Path]:
    root = _runs_root(repo_root)
    if not root.is_dir():
        return []
    live: list[Path] = []
    try:
        candidates = sorted(root.iterdir(), key=lambda p: p.name, reverse=True)
    except OSError:
        return []
    for child in candidates:
        if child.is_dir() and is_run_live(child):
            live.append(child)
    return live


def resolve_run_dir(
    repo_root: Path,
    target: str | None,
    *,
    latest: bool = False,
) -> tuple[Path | None, str | None]:
    """Resolve a target run directory or return ``(None, error_message)``."""
    root = _runs_root(repo_root)
    if target:
        direct = Path(target).expanduser()
        if direct.is_dir() and (
            (direct / "state.json").is_file() or (direct / "sessions").is_dir()
        ):
            return direct.resolve(), None
        if root.is_dir():
            exact = root / target
            if exact.is_dir():
                return exact.resolve(), None
            matches = sorted(
                (p for p in root.iterdir() if p.is_dir() and target in p.name),
                key=lambda p: p.name,
                reverse=True,
            )
            if len(matches) == 1:
                return matches[0].resolve(), None
            if len(matches) > 1:
                names = ", ".join(m.name for m in matches[:5])
                return None, f"ambiguous run selector {target!r}; matches: {names}"
        return None, f"run not found: {target!r} (checked {root})"

    live = list_live_run_dirs(repo_root)
    if len(live) == 1:
        return live[0].resolve(), None
    if len(live) > 1 and not latest:
        names = ", ".join(p.name for p in live[:6])
        return (
            None,
            f"multiple active runs ({len(live)}): {names}; pass a <run-id> or --latest",
        )
    if live and latest:
        return live[0].resolve(), None

    if latest and root.is_dir():
        runs = sorted(
            (
                p
                for p in root.iterdir()
                if p.is_dir()
                and ((p / "state.json").is_file() or (p / "sessions").is_dir())
            ),
            key=lambda p: p.name,
            reverse=True,
        )
        if runs:
            return runs[0].resolve(), None
    return (
        None,
        "no active runs found; pass a <run-id> or --latest to replay the most recent run",
    )


_CODEX_THREAD_EVENT_TYPES = frozenset(
    ("thread.started", "turn.started", "turn.completed", "turn.failed")
)
_CODEX_ITEM_EVENT_TYPES = frozenset(("item.started", "item.updated", "item.completed"))
_CODEX_ITEM_TYPES = frozenset(
    (
        "command_execution",
        "file_change",
        "mcp_tool_call",
        "web_search",
        "collab_tool_call",
        "agent_message",
        "reasoning",
        "error",
    )
)


def _is_agy_step_update_line(raw_line: str) -> bool:
    """Return True when ``raw_line`` is an AGY JSONL record carrying a top-level ``step_update``."""
    if not raw_line or '"step_update"' not in raw_line:
        return False
    try:
        ev = json.loads(raw_line)
    except Exception:
        return False
    return isinstance(ev, dict) and "step_update" in ev


def _is_codex_jsonl_line(raw_line: str) -> bool:
    """Return True when ``raw_line`` is a Codex ``exec --json`` ThreadEvent JSONL record."""
    if not raw_line:
        return False
    if not any(
        tok in raw_line
        for tok in (
            '"thread.started"',
            '"turn.started"',
            '"turn.completed"',
            '"turn.failed"',
            '"item.started"',
            '"item.updated"',
            '"item.completed"',
        )
    ):
        return False
    try:
        ev = json.loads(raw_line)
    except Exception:
        return False
    if not isinstance(ev, dict) or "step_update" in ev:
        return False
    ev_type = ev.get("type")
    if ev_type in _CODEX_THREAD_EVENT_TYPES:
        return True
    if ev_type in _CODEX_ITEM_EVENT_TYPES:
        item = ev.get("item")
        return isinstance(item, dict) and item.get("type") in _CODEX_ITEM_TYPES
    return False


def _detect_host(state: Mapping[str, Any], raw_line: str = "") -> str:
    raw_host = (
        str(state.get("host") or state.get("runner") or state.get("driver") or "")
        .strip()
        .lower()
    )
    if "agy" in raw_host or "antigravity" in raw_host:
        return "agy"
    if "kiro" in raw_host:
        return "kiro"
    if "codex" in raw_host or "openai-codex" in raw_host:
        return "codex"
    if "oc" == raw_host or "opencode" in raw_host:
        return "oc"
    opts = state.get("options")
    if isinstance(opts, Mapping):
        if opts.get("agy") or opts.get("antigravity"):
            return "agy"
        if opts.get("kiro"):
            return "kiro"
        if opts.get("codex") or opts.get("codex_executable"):
            return "codex"
        if opts.get("opencode"):
            return "oc"
    if raw_line:
        if _is_agy_step_update_line(raw_line):
            return "agy"
        if _is_codex_jsonl_line(raw_line):
            return "codex"
        if '"kiro"' in raw_line or '"tool_use"' in raw_line:
            try:
                ev = json.loads(raw_line)
                if isinstance(ev, dict) and "step_update" in ev:
                    return "agy"
            except Exception:
                pass
    return "oc"


def _render_session_line(
    raw_line: str,
    host: str,
    pal: rs.Palette,
    tracker: rs.StreamTracker,
    *,
    verbosity: int = 0,
    use_unicode: bool = True,
    repo_root: Path | None = None,
    work_dir: Path | None = None,
) -> str | None:
    stripped = raw_line.strip()
    if not stripped:
        return None
    eff_host = host
    if _is_agy_step_update_line(stripped):
        eff_host = "agy"
    elif eff_host != "agy" and _is_codex_jsonl_line(stripped):
        eff_host = "codex"
    if eff_host == "agy":
        from agent_workflows.runners import agy

        return agy.render_agy_event(
            stripped,
            pal,
            verbosity=verbosity,
            use_unicode=use_unicode,
            repo_root=repo_root,
            work_dir=work_dir,
            tracker=tracker,
        )
    if eff_host == "kiro":
        from agent_workflows.runners import kiro

        return kiro.render_kiro_event(
            stripped,
            pal,
            verbosity=verbosity,
            repo_root=repo_root,
            work_dir=work_dir,
            tracker=tracker,
        )
    if eff_host == "codex":
        from agent_workflows.runners import codex

        return codex.render_codex_event(
            stripped,
            pal,
            verbosity=verbosity,
            repo_root=repo_root,
            work_dir=work_dir,
            tracker=tracker,
        )
    return rs.render_event(
        stripped,
        pal,
        tracker=tracker,
        verbosity=verbosity,
        use_unicode=use_unicode,
        repo_root=repo_root,
        work_dir=work_dir,
    )


def _newest_session_file(run_dir: Path) -> Path | None:
    sessions_dir = run_dir / "sessions"
    if not sessions_dir.is_dir():
        return None
    files = [p for p in sessions_dir.iterdir() if p.is_file() and p.suffix == ".jsonl"]
    if not files:
        return None
    return max(files, key=lambda p: (p.stat().st_mtime_ns, p.name))


def _parse_iso_to_mono(iso_str: str | None) -> float | None:
    if not iso_str:
        return None
    try:
        s = str(iso_str).strip()
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        elapsed = max(0.0, (datetime.now(timezone.utc) - dt).total_seconds())
        return time.monotonic() - elapsed
    except Exception:
        return None


def _extract_status_fields(state: Mapping[str, Any], run_dir: Path) -> dict[str, Any]:
    queue = state.get("queue") or []
    items = [it for it in queue if isinstance(it, Mapping)]
    total = len(items)
    passed = sum(1 for it in items if str(it.get("status") or "") in _SUCCESS_STATUSES)
    failed = sum(1 for it in items if str(it.get("status") or "") in _FAIL_STATUSES)

    active_idx = 0
    active_item: Mapping[str, Any] | None = None
    for idx, it in enumerate(items, 1):
        if str(it.get("status") or "") == "running":
            active_idx = idx
            active_item = it
            break
    if active_item is None:
        for idx, it in enumerate(items, 1):
            st = str(it.get("status") or "")
            if st not in ("queued", ""):
                active_idx = idx
                active_item = it
    if active_item is None and items:
        active_idx = 1
        active_item = items[0]

    opts = state.get("options") if isinstance(state.get("options"), Mapping) else {}
    model = None
    variant = None
    if active_item:
        attempts = active_item.get("attempts")
        if isinstance(attempts, list) and attempts:
            last_att = attempts[-1]
            if isinstance(last_att, Mapping):
                model = last_att.get("model") or last_att.get("resolved_model")
                variant = last_att.get("variant") or last_att.get("effort")
    if not model and isinstance(opts, Mapping):
        model = opts.get("model") or opts.get("profile")
        variant = variant or opts.get("variant") or opts.get("effort")

    run_start_mono = _parse_iso_to_mono(
        state.get("started_at") or state.get("created_at")
    )
    item_start_iso = None
    if active_item:
        item_start_iso = active_item.get("started_at")
        attempts = active_item.get("attempts")
        if not item_start_iso and isinstance(attempts, list) and attempts:
            last_att = attempts[-1]
            if isinstance(last_att, Mapping):
                item_start_iso = last_att.get("started_at")
    item_start_mono = _parse_iso_to_mono(item_start_iso)
    return {
        "runner": _detect_host(state),
        "run_id": str(state.get("run_id") or run_dir.name),
        "total_items": total,
        "current_idx": active_idx,
        "items_passed": passed,
        "items_failed": failed,
        "item": active_item,
        "setid": str((active_item or {}).get("setid") or state.get("setid") or ""),
        "id6": str((active_item or {}).get("id6") or ""),
        "action": str(
            (active_item or {}).get("action") or state.get("action") or "execute"
        ),
        "artifact_title": str(
            (active_item or {}).get("title") or (active_item or {}).get("summary") or ""
        )
        or None,
        "model": str(model) if model else None,
        "variant": str(variant) if variant else None,
        "run_start_mono": run_start_mono,
        "item_start_mono": item_start_mono,
        "repo": Path(str(state["repo"])).resolve() if state.get("repo") else None,
    }


def _session_banner(session_path: Path, pal: rs.Palette) -> str:
    dash = "\u2500\u2500" if pal.use_unicode else "--"
    label = f"{dash} session: {session_path.name} {dash}"
    return pal(label, "dim")


def _parse_fields_arg(raw_fields: Any) -> list[str] | None:
    if not raw_fields:
        return None
    if isinstance(raw_fields, str):
        parts = [f.strip() for f in raw_fields.split(",") if f.strip()]
        return parts or None
    if isinstance(raw_fields, (list, tuple)):
        parts = []
        for item in raw_fields:
            for sub in str(item).split(","):
                s = sub.strip()
                if s:
                    parts.append(s)
        return parts or None
    return None


def _sanitize_agent_value(val: Any) -> Any:
    cleaned = agent_schema.redact_home_paths(val)
    if isinstance(cleaned, str):
        return rs.ANSI_RE.sub("", cleaned) if hasattr(rs, "ANSI_RE") else cleaned
    if isinstance(cleaned, list):
        return [_sanitize_agent_value(v) for v in cleaned]
    if isinstance(cleaned, dict):
        return {k: _sanitize_agent_value(v) for k, v in cleaned.items()}
    return cleaned


def run_watch_cli(
    args: argparse.Namespace,
    *,
    stream: TextIO | None = None,
) -> int:
    """Entry point for `aw runs watch [target]`."""
    out_stream = stream if stream is not None else sys.stdout
    repo_root = project_context.resolve_verb_repo_root(getattr(args, "dir", None))
    target = getattr(args, "target", None)
    latest = bool(getattr(args, "latest", False))
    once = bool(getattr(args, "once", False))
    from_start = bool(getattr(args, "from_start", False))
    tail_n = max(0, int(getattr(args, "tail", 25)))
    interval = max(0.05, float(getattr(args, "interval", 0.25)))
    verbosity = 1 if bool(getattr(args, "verbose", False)) else 0
    no_statusbar = bool(getattr(args, "no_statusbar", False))
    force_follow = bool(getattr(args, "follow", False))
    agent_mode = bool(getattr(args, "agent", False))
    json_mode = bool(getattr(args, "json", False))
    field_list = _parse_fields_arg(getattr(args, "fields", None))

    run_dir, err = resolve_run_dir(repo_root, target, latest=latest)
    if run_dir is None:
        exit_code = 2 if (target or "multiple" in (err or "")) else 1
        if agent_mode or json_mode:
            err_text = _sanitize_agent_value(err or "no run selected")
            if exit_code == 2:
                rec: dict[str, Any] = {
                    "schema": agent_schema.SCHEMA_VERSION,
                    "kind": "error",
                    "cmd": "runs watch",
                    "outcome": "cannot-run",
                    "exit": 2,
                    "verified": False,
                    "complete": False,
                    "error": err_text,
                    "next": "aw runs --active",
                }
            else:
                rec = {
                    "schema": agent_schema.SCHEMA_VERSION,
                    "kind": "result",
                    "cmd": "runs watch",
                    "outcome": "fail",
                    "exit": 1,
                    "verified": True,
                    "complete": True,
                    "findings": 0,
                    "message": err_text,
                    "evidence": ["runs-dir"],
                    "next": "aw runs --active",
                }
            filtered = agent_schema.filter_record_fields(rec, field_list)
            out_stream.write(agent_schema.render_guarded_jsonl_record(filtered))
            return exit_code
        sys.stderr.write(f"aw runs watch: {err}\n")
        return exit_code

    state = _load_state(run_dir)
    info = _extract_status_fields(state, run_dir)
    host = info["runner"]
    live_at_start = is_run_live(run_dir)
    t_obj = (
        term_mod.Term.from_args(args, stream=out_stream)
        if hasattr(term_mod.Term, "from_args")
        else term_mod.Term(color=not bool(getattr(args, "no_color", False)))
    )
    use_color = bool(getattr(t_obj, "color", False)) and not (agent_mode or json_mode)
    pal = rs.Palette(use_color)
    tracker = rs.StreamTracker()

    current_session = _newest_session_file(run_dir)

    # Machine-readable snapshot mode (--agent / --json): emit structured summary + tail lines and exit.
    if agent_mode or json_mode:
        rendered_tail: list[str] = []
        if current_session is not None:
            try:
                raw_lines = current_session.read_text(
                    encoding="utf-8", errors="replace"
                ).splitlines()
            except OSError:
                raw_lines = []
            for raw in raw_lines:
                r = _render_session_line(
                    raw,
                    host,
                    rs.Palette(False),
                    tracker,
                    verbosity=verbosity,
                    use_unicode=False,
                    repo_root=repo_root,
                )
                if r:
                    rendered_tail.append(r)
        if not from_start and tail_n > 0:
            rendered_tail = rendered_tail[-tail_n:]
        elif not from_start and tail_n == 0:
            rendered_tail = []
        rec = {
            "schema": agent_schema.SCHEMA_VERSION,
            "kind": "result",
            "cmd": "runs watch",
            "outcome": "clean",
            "exit": 0,
            "verified": True,
            "complete": True,
            "findings": 0,
            "run_id": info["run_id"],
            "live": live_at_start,
            "host": host,
            "session_file": (
                agent_schema.normalize_repo_path(current_session, repo_root)
                if current_session is not None
                else None
            ),
            "progress": {
                "current": info["current_idx"],
                "total": info["total_items"],
                "passed": info["items_passed"],
                "failed": info["items_failed"],
            },
            "active_item": info["id6"] or None,
            "events": _sanitize_agent_value(rendered_tail),
            "evidence": ["session-tail"],
            "next": None,
        }
        filtered = agent_schema.filter_record_fields(rec, field_list)
        out_stream.write(agent_schema.render_guarded_jsonl_record(filtered))
        return 0

    is_tty = bool(getattr(out_stream, "isatty", lambda: False)())
    use_statusbar = is_tty and not no_statusbar and not once

    statusline: rs.Statusline | None = None
    if use_statusbar:
        statusline = rs.Statusline(
            pal,
            out_stream,
            tracker=tracker,
            interval=1.0,
            current_idx=info["current_idx"],
            total_items=info["total_items"],
            setid=info["setid"],
            id6=info["id6"],
            run_start_mono=info["run_start_mono"],
            action=info["action"],
            runner=host,
            model=info["model"],
            variant=info["variant"],
            run_dir=run_dir,
            state=state,
            items_passed=info["items_passed"],
            items_failed=info["items_failed"],
            cwd=info["repo"] or repo_root,
            run_id=info["run_id"],
            item=info["item"],
            artifact_title=info["artifact_title"],
        )
        if info["item_start_mono"] is not None:
            statusline._item_start_mono = info["item_start_mono"]

    last_item_key = (
        info["current_idx"],
        info["total_items"],
        info["id6"],
        info["action"],
    )

    def _emit(text: str) -> None:
        if statusline is not None:
            statusline.write_event(text)
        else:
            out_stream.write(text + "\n")
            out_stream.flush()

    def _sync_statusline(st: Mapping[str, Any]) -> None:
        nonlocal last_item_key
        if statusline is None:
            return
        cur = _extract_status_fields(st, run_dir)
        statusline.state = st
        statusline._item = cur["item"]
        statusline.update_tally(cur["items_passed"], cur["items_failed"])
        if cur["model"]:
            statusline.update_model(cur["model"], variant=cur["variant"])
        item_key = (
            cur["current_idx"],
            cur["total_items"],
            cur["id6"],
            cur["action"],
        )
        if cur["id6"] and item_key != last_item_key:
            last_item_key = item_key
            statusline.update_item(
                cur["current_idx"],
                cur["total_items"],
                setid=cur["setid"],
                id6=cur["id6"],
                action=cur["action"],
                model=cur["model"],
                variant=cur["variant"],
                artifact_title=cur["artifact_title"],
            )
            if cur["item_start_mono"] is not None:
                statusline._item_start_mono = cur["item_start_mono"]

    def _read_from_offset(
        path: Path, offset: int, *, replay_tail: int | None = None
    ) -> int:
        try:
            with path.open("rb") as fh:
                if offset > 0:
                    fh.seek(offset)
                chunk = fh.read()
                new_offset = fh.tell()
        except OSError:
            return offset
        if not chunk:
            return new_offset
        text = chunk.decode("utf-8", errors="replace")
        # Keep any partial trailing line for the next poll if not ending with newline
        if not text.endswith("\n"):
            last_nl = text.rfind("\n")
            if last_nl == -1:
                return offset
            consumed_bytes = len(text[: last_nl + 1].encode("utf-8"))
            new_offset = offset + consumed_bytes
            text = text[: last_nl + 1]

        rendered: list[str] = []
        for raw in text.splitlines():
            line_out = _render_session_line(
                raw,
                host,
                pal,
                tracker,
                verbosity=verbosity,
                use_unicode=pal.use_unicode,
                repo_root=repo_root,
            )
            if line_out:
                rendered.append(line_out)

        if replay_tail is not None:
            if replay_tail == 0:
                rendered = []
            elif len(rendered) > replay_tail:
                rendered = rendered[-replay_tail:]
        for line_out in rendered:
            _emit(line_out)
        if rendered and statusline is not None:
            statusline.touch(source="watch")
        return new_offset

    active_file: Path | None = None
    file_offset = 0

    try:
        if statusline is not None:
            statusline.__enter__()

        live_tag = "live" if live_at_start else "finished"
        _emit(
            f"Watching {info['run_id']} ({host}, {live_tag}, "
            f"{info['items_passed']}/{info['total_items']} done) "
            f"[Ctrl-C to detach]"
        )

        if current_session is not None:
            active_file = current_session
            _emit(_session_banner(active_file, pal))
            replay_limit = None if from_start else tail_n
            file_offset = _read_from_offset(active_file, 0, replay_tail=replay_limit)
        else:
            _emit("Waiting for session stream...")

        if once or (not live_at_start and not force_follow):
            if statusline is None and is_tty and not no_statusbar:
                snap = rs.Statusline(
                    pal,
                    out_stream,
                    tracker=tracker,
                    current_idx=info["current_idx"],
                    total_items=info["total_items"],
                    setid=info["setid"],
                    id6=info["id6"],
                    run_start_mono=info["run_start_mono"],
                    action=info["action"],
                    runner=host,
                    model=info["model"],
                    variant=info["variant"],
                    run_dir=run_dir,
                    state=state,
                    items_passed=info["items_passed"],
                    items_failed=info["items_failed"],
                    cwd=info["repo"] or repo_root,
                    run_id=info["run_id"],
                    item=info["item"],
                    artifact_title=info["artifact_title"],
                )
                if info["item_start_mono"] is not None:
                    snap._item_start_mono = info["item_start_mono"]
                out_stream.write(snap.render_line() + "\n")
                out_stream.flush()
            return 0

        last_state_poll = 0.0
        state_poll_interval = min(1.0, max(interval * 4.0, 0.2))
        while True:
            newest = _newest_session_file(run_dir)
            if newest is not None and newest != active_file:
                if active_file is not None:
                    file_offset = _read_from_offset(active_file, file_offset)
                active_file = newest
                file_offset = 0
                _emit(_session_banner(active_file, pal))

            if active_file is not None:
                file_offset = _read_from_offset(active_file, file_offset)

            now = time.monotonic()
            if now - last_state_poll >= state_poll_interval:
                last_state_poll = now
                state = _load_state(run_dir)
                _sync_statusline(state)
                if not force_follow and not is_run_live(run_dir):
                    # Drain any last bytes written as the run exited.
                    if active_file is not None:
                        file_offset = _read_from_offset(active_file, file_offset)
                    final_info = _extract_status_fields(state, run_dir)
                    _emit(
                        f"Run {final_info['run_id']} ended "
                        f"({final_info['items_passed']} ok, {final_info['items_failed']} fail, "
                        f"{final_info['total_items']} total)."
                    )
                    break

            time.sleep(interval)
    except KeyboardInterrupt:
        _emit("Detached.")
        return 0
    finally:
        if statusline is not None:
            statusline.__exit__(None, None, None)

    return 0
