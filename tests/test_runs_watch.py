"""Behavioral tests for `aw runs watch` (`agent_workflows.runs_watch`)."""

from __future__ import annotations

import argparse
import io
import json
from pathlib import Path
import threading
import time
from typing import Any

import pytest

from agent_workflows import agent_schema, cli, platform_lock, runs_watch

pytestmark = pytest.mark.core


class _FakeTTY(io.StringIO):
    def isatty(self) -> bool:
        return True


def _write_run(
    repo: Path,
    run_id: str,
    *,
    host: str = "agy",
    model: str = "gemini-4-neon-high",
    status: str = "running",
    sessions: dict[str, list[dict[str, Any]]] | None = None,
) -> Path:
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    (run_dir / "sessions").mkdir(parents=True, exist_ok=True)
    state = {
        "run_id": run_id,
        "host": host,
        "started_at": "2026-12-06T20:00:00+00:00",
        "repo": str(repo),
        "options": {"model": model},
        "queue": [
            {
                "id6": "11aaa-bbb22",
                "setid": "demo",
                "action": "execute",
                "status": "executed",
                "title": "First item",
            },
            {
                "id6": "33ccc-ddd44",
                "setid": "demo",
                "action": "execute",
                "status": status,
                "title": "Second item",
                "started_at": "2026-12-06T20:30:00+00:00",
                "attempts": [{"model": model}],
            },
        ],
    }
    (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")
    for fname, events in (sessions or {}).items():
        body = "\n".join(json.dumps(ev) for ev in events) + "\n"
        (run_dir / "sessions" / fname).write_text(body, encoding="utf-8")
    return run_dir


def _agy_tool_cmd(cmd: str, step_index: int = 1) -> dict[str, Any]:
    return {
        "event": "step_update",
        "step_update": {
            "step_index": step_index,
            "state": "DONE",
            "step_type": "tool",
            "duration_seconds": 0.42,
            "tool_info": {
                "name": "run_command",
                "parameters": {"CommandLine": cmd},
            },
        },
    }


def _oc_text(text: str) -> dict[str, Any]:
    return {"type": "text", "part": {"text": text}}


def _acquire_run_lock(run_dir: Path) -> platform_lock.LockHandle:
    lock_path = run_dir / "driver.lock"
    lock_path.write_text("pid=999999 host=test\n", encoding="utf-8")
    return platform_lock.acquire(lock_path)


def test_auto_selects_sole_live_run_and_renders_agy_events(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run_dir = _write_run(
        tmp_path,
        "run-20261206T200000Z-1001",
        host="agy",
        sessions={
            "02-33ccc-ddd44-attempt-1.jsonl": [
                _agy_tool_cmd("pytest tests/test_demo.py"),
                {"event": "result", "result": {"status": "SUCCESS"}},
            ]
        },
    )
    lock = _acquire_run_lock(run_dir)
    try:
        rc = cli.main(["runs", "watch", "--once", "--dir", str(tmp_path)])
    finally:
        lock.release()

    out = capsys.readouterr().out
    assert rc == 0
    assert "Watching run-20261206T200000Z-1001" in out
    assert "02-33ccc-ddd44-attempt-1.jsonl" in out
    assert "pytest tests/test_demo.py" in out
    assert "SUCCESS" in out


def test_refuses_ambiguous_multiple_live_runs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    r1 = _write_run(tmp_path, "run-20261206T200000Z-1001")
    r2 = _write_run(tmp_path, "run-20261206T200500Z-1002")
    l1 = _acquire_run_lock(r1)
    l2 = _acquire_run_lock(r2)
    try:
        rc = cli.main(["runs", "watch", "--once", "--dir", str(tmp_path)])
        err_text = capsys.readouterr().err
        assert rc == 2
        assert "multiple active runs" in err_text
        assert "run-20261206T200000Z-1001" in err_text
        assert "run-20261206T200500Z-1002" in err_text

        rc_agent = cli.main(["runs", "watch", "--agent", "--dir", str(tmp_path)])
        rec = json.loads(capsys.readouterr().out.strip())
        assert rc_agent == 2
        assert rec["kind"] == "error"
        assert rec["exit"] == 2
        assert agent_schema.validate_agent_record(rec) == []
    finally:
        l1.release()
        l2.release()


def test_no_active_run_fails_and_latest_replays_finished_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write_run(
        tmp_path,
        "run-20261206T190000Z-0900",
        host="oc",
        status="executed",
        sessions={
            "02-33ccc-ddd44-attempt-1.jsonl": [
                _oc_text("OpenCode finished cleanly"),
            ]
        },
    )
    rc_none = cli.main(["runs", "watch", "--once", "--dir", str(tmp_path)])
    assert rc_none == 1
    assert "no active runs found" in capsys.readouterr().err

    rc_latest = cli.main(
        ["runs", "watch", "--latest", "--once", "--dir", str(tmp_path)]
    )
    out = capsys.readouterr().out
    assert rc_latest == 0
    assert "finished" in out
    assert "OpenCode finished cleanly" in out


def test_tail_and_from_start_control_replay_window(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write_run(
        tmp_path,
        "run-20261206T200000Z-1010",
        host="oc",
        status="executed",
        sessions={
            "01-11aaa-bbb22-attempt-1.jsonl": [
                _oc_text("event-one"),
                _oc_text("event-two"),
                _oc_text("event-three"),
                _oc_text("event-four"),
            ]
        },
    )
    rc_tail = cli.main(
        [
            "runs",
            "watch",
            "run-20261206T200000Z-1010",
            "--once",
            "--tail",
            "2",
            "--dir",
            str(tmp_path),
        ]
    )
    out_tail = capsys.readouterr().out
    assert rc_tail == 0
    assert "event-one" not in out_tail
    assert "event-two" not in out_tail
    assert "event-three" in out_tail
    assert "event-four" in out_tail

    rc_all = cli.main(
        [
            "runs",
            "watch",
            "run-20261206T200000Z-1010",
            "--once",
            "--from-start",
            "--dir",
            str(tmp_path),
        ]
    )
    out_all = capsys.readouterr().out
    assert rc_all == 0
    for marker in ("event-one", "event-two", "event-three", "event-four"):
        assert marker in out_all


def test_agent_snapshot_and_fields_projection(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write_run(
        tmp_path,
        "run-20261206T201000Z-1020",
        host="agy",
        status="running",
        sessions={
            "02-33ccc-ddd44-attempt-1.jsonl": [
                _agy_tool_cmd("echo snapshot-alpha"),
            ]
        },
    )
    rc = cli.main(
        [
            "runs",
            "watch",
            "run-20261206T201000Z-1020",
            "--agent",
            "--dir",
            str(tmp_path),
        ]
    )
    rec = json.loads(capsys.readouterr().out.strip())
    assert rc == 0
    assert agent_schema.validate_agent_record(rec) == []
    assert rec["cmd"] == "runs watch"
    assert rec["run_id"] == "run-20261206T201000Z-1020"
    assert rec["active_item"] == "33ccc-ddd44"
    assert any("echo snapshot-alpha" in e for e in rec["events"])

    rc_proj = cli.main(
        [
            "runs",
            "watch",
            "run-20261206T201000Z-1020",
            "--agent",
            "--fields",
            "run_id,active_item",
            "--dir",
            str(tmp_path),
        ]
    )
    proj = json.loads(capsys.readouterr().out.strip())
    assert rc_proj == 0
    assert agent_schema.validate_agent_record(proj) == []
    assert proj["run_id"] == "run-20261206T201000Z-1020"
    assert proj["active_item"] == "33ccc-ddd44"
    assert "events" not in proj


def test_follow_switches_to_newer_session_and_exits_when_run_ends(
    tmp_path: Path,
) -> None:
    run_dir = _write_run(
        tmp_path,
        "run-20261206T202000Z-1030",
        host="oc",
        status="running",
        sessions={
            "01-11aaa-bbb22-attempt-1.jsonl": [_oc_text("first-session-line")],
        },
    )
    ready = threading.Event()

    def _drive() -> None:
        lock = _acquire_run_lock(run_dir)
        ready.set()
        try:
            time.sleep(0.15)
            second = run_dir / "sessions" / "02-33ccc-ddd44-attempt-1.jsonl"
            second.write_text(
                json.dumps(_oc_text("second-session-line")) + "\n", encoding="utf-8"
            )
            time.sleep(0.2)
        finally:
            lock.release()

    t = threading.Thread(target=_drive, daemon=True)
    t.start()
    assert ready.wait(timeout=5.0)

    buf = io.StringIO()
    args = argparse.Namespace(
        target="run-20261206T202000Z-1030",
        latest=False,
        once=False,
        from_start=False,
        tail=25,
        interval=0.05,
        verbose=False,
        no_statusbar=True,
        follow=False,
        agent=False,
        json=False,
        fields=None,
        no_color=True,
        dir=str(tmp_path),
    )
    rc = runs_watch.run_watch_cli(args, stream=buf)
    t.join(timeout=5.0)
    out = buf.getvalue()

    assert rc == 0
    assert "first-session-line" in out
    assert "02-33ccc-ddd44-attempt-1.jsonl" in out
    assert "second-session-line" in out
    assert "Run run-20261206T202000Z-1030 ended" in out


def test_once_tty_renders_and_suppresses_statusbar_snapshot(tmp_path: Path) -> None:
    _write_run(
        tmp_path,
        "run-20261206T203000Z-1040",
        host="agy",
        model="gemini-4-neon-high",
        status="executed",
        sessions={
            "02-33ccc-ddd44-attempt-1.jsonl": [
                _agy_tool_cmd("echo tty-statusbar-test")
            ],
        },
    )
    tty_buf = _FakeTTY()
    args = argparse.Namespace(
        target="run-20261206T203000Z-1040",
        latest=False,
        once=True,
        from_start=False,
        tail=25,
        interval=0.25,
        verbose=False,
        no_statusbar=False,
        follow=False,
        agent=False,
        json=False,
        fields=None,
        no_color=True,
        dir=str(tmp_path),
    )
    rc = runs_watch.run_watch_cli(args, stream=tty_buf)
    tty_out = tty_buf.getvalue()
    assert rc == 0
    assert "echo tty-statusbar-test" in tty_out
    assert "gemini-4-neon-high" in tty_out
    assert "run-20261206T203000Z-1040" in tty_out

    no_bar_buf = _FakeTTY()
    args_no_bar = argparse.Namespace(
        target="run-20261206T203000Z-1040",
        latest=False,
        once=True,
        from_start=False,
        tail=25,
        interval=0.25,
        verbose=False,
        no_statusbar=True,
        follow=False,
        agent=False,
        json=False,
        fields=None,
        no_color=True,
        dir=str(tmp_path),
    )
    rc2 = runs_watch.run_watch_cli(args_no_bar, stream=no_bar_buf)
    assert rc2 == 0
    assert "gemini-4-neon-high" not in no_bar_buf.getvalue()
