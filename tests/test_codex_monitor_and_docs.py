"""Behavioral tests for Codex runs_watch, runners_monitor, commit trailers, and host capabilities.

Covers IPD `24sit-mit41` E-01..E-03:
- `runs_watch._detect_host` and `_render_session_line` for Codex runs and JSONL streams;
- `runners_monitor.classify_activity` for direct and wrapper-launched `codex` worker processes;
- `git_commit_helper` `RUNNER_CODEX_RUN` closed-allowlist validation and `model_from_actor`;
- `host_cmd.DEFAULT_HOSTS` and `aw host capabilities --agent` / `--json` reporting `"codex"`.
"""

from __future__ import annotations

import argparse
import io
import json
import os
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from agent_workflows import (
    agent_schema,
    cli,
    git_commit_helper,
    host_capability_registry as hcr,
    host_cmd,
    platform_lock,
    pwatch,
    render_stream as rs,
    runners_monitor,
    runs_watch,
)

pytestmark = pytest.mark.core


def _codex_cmd_event(cmd: str, exit_code: int = 0) -> dict[str, Any]:
    return {
        "type": "item.completed",
        "item": {
            "id": "item_1",
            "type": "command_execution",
            "command": cmd,
            "aggregated_output": "",
            "exit_code": exit_code,
            "status": "completed",
        },
    }


def _codex_file_change_event(path: str) -> dict[str, Any]:
    return {
        "type": "item.completed",
        "item": {
            "id": "item_2",
            "type": "file_change",
            "changes": [{"path": path, "kind": "update"}],
            "status": "completed",
        },
    }


def _codex_turn_completed_event(
    inp: int = 120, out: int = 45, cache: int = 30
) -> dict[str, Any]:
    return {
        "type": "turn.completed",
        "usage": {
            "input_tokens": inp,
            "output_tokens": out,
            "cached_input_tokens": cache,
        },
    }


def _write_codex_run(
    repo: Path,
    run_id: str,
    *,
    sessions: dict[str, list[dict[str, Any]]],
    status: str = "running",
) -> Path:
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    (run_dir / "sessions").mkdir(parents=True, exist_ok=True)
    state = {
        "run_id": run_id,
        "host": "codex",
        "driver": {"id": "codex_runipd", "command": "aw codex run"},
        "started_at": "2026-12-08T12:00:00+00:00",
        "repo": str(repo),
        "options": {"model": "gpt-5.3-codex", "effort": "high"},
        "queue": [
            {
                "id6": "24sit-mit41",
                "setid": "codexrunner",
                "action": "execute",
                "status": status,
                "title": "Integrate Codex monitor and docs",
                "started_at": "2026-12-08T12:01:00+00:00",
                "attempts": [{"model": "gpt-5.3-codex", "effort": "high"}],
            }
        ],
    }
    (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")
    for fname, events in sessions.items():
        body = "\n".join(json.dumps(ev) for ev in events) + "\n"
        (run_dir / "sessions" / fname).write_text(body, encoding="utf-8")
    return run_dir


# ---------------------------------------------------------------------------
# runs_watch: host detection and live session rendering
# ---------------------------------------------------------------------------


def test_runs_watch_detect_host_identifies_codex_from_state_options_and_jsonl() -> None:
    assert runs_watch._detect_host({"host": "codex"}) == "codex"
    assert runs_watch._detect_host({"host": "openai-codex"}) == "codex"
    assert runs_watch._detect_host({"runner": "codex"}) == "codex"
    assert runs_watch._detect_host({"driver": "codex_runipd"}) == "codex"
    assert runs_watch._detect_host({"driver": {"id": "codex_runipd"}}) == "codex"
    assert runs_watch._detect_host({"options": {"codex": True}}) == "codex"
    assert (
        runs_watch._detect_host(
            {"options": {"codex_executable": "/usr/local/bin/codex"}}
        )
        == "codex"
    )

    assert (
        runs_watch._detect_host(
            {}, json.dumps({"type": "thread.started", "thread_id": "thr-1"})
        )
        == "codex"
    )
    assert (
        runs_watch._detect_host({}, json.dumps(_codex_turn_completed_event()))
        == "codex"
    )
    assert (
        runs_watch._detect_host({}, json.dumps(_codex_cmd_event("pytest -q")))
        == "codex"
    )

    # OpenCode text mentioning Codex keywords must not misclassify as Codex.
    oc_quote = json.dumps({"type": "text", "part": {"text": 'saw "thread.started"'}})
    assert runs_watch._detect_host({}, oc_quote) == "oc"

    # AGY step_update mentioning Codex keywords must stay AGY.
    agy_step = json.dumps(
        {
            "event": "step_update",
            "step_update": {
                "step_index": 1,
                "state": "DONE",
                "step_type": "tool",
                "tool_info": {
                    "name": "run_command",
                    "parameters": {
                        "CommandLine": "echo thread.started command_execution"
                    },
                },
            },
        }
    )
    assert runs_watch._detect_host({}, agy_step) == "agy"


def test_runs_watch_render_session_line_routes_codex_and_preserves_agy() -> None:
    pal = rs.Palette(False)
    tracker = rs.StreamTracker()

    # Control event returns None; turn.completed updates tracker tokens.
    assert (
        runs_watch._render_session_line(
            json.dumps({"type": "thread.started", "thread_id": "thr-1"}),
            "codex",
            pal,
            tracker,
        )
        is None
    )
    rendered_cmd = runs_watch._render_session_line(
        json.dumps(_codex_cmd_event("python3 -m pytest tests/test_runs_watch.py")),
        "codex",
        pal,
        tracker,
    )
    assert rendered_cmd is not None
    assert "command_execution" in rendered_cmd
    assert "tests/test_runs_watch.py" in rendered_cmd

    rendered_fc = runs_watch._render_session_line(
        json.dumps(_codex_file_change_event("agent_workflows/runs_watch.py")),
        "codex",
        pal,
        tracker,
    )
    assert rendered_fc is not None
    assert "file_change" in rendered_fc
    assert "agent_workflows/runs_watch.py" in rendered_fc

    assert (
        runs_watch._render_session_line(
            json.dumps(_codex_turn_completed_event(inp=200, out=50, cache=25)),
            "codex",
            pal,
            tracker,
        )
        is None
    )
    assert tracker.input_tokens == 200
    assert tracker.output_tokens == 50
    assert tracker.cache_tokens == 25

    # Inline Codex JSONL detection when host defaults to "oc".
    inline_rendered = runs_watch._render_session_line(
        json.dumps(_codex_cmd_event("git status")),
        "oc",
        pal,
        rs.StreamTracker(),
    )
    assert inline_rendered is not None
    assert "command_execution" in inline_rendered
    assert "git status" in inline_rendered

    # Codex events mentioning "step_update" inside command/output must stay Codex
    # and must not be hijacked into AGY rendering.
    codex_mentions_step_update = json.dumps(
        _codex_cmd_event("git grep '\"step_update\"' agent_workflows/runs_watch.py")
    )
    assert runs_watch._detect_host({}, codex_mentions_step_update) == "codex"
    rendered_step_mention = runs_watch._render_session_line(
        codex_mentions_step_update,
        "codex",
        pal,
        rs.StreamTracker(),
    )
    assert rendered_step_mention is not None
    assert "command_execution" in rendered_step_mention
    assert "step_update" in rendered_step_mention

    # Inline detection must never override an explicit "agy" host.
    agy_event = json.dumps(
        {
            "event": "step_update",
            "step_update": {
                "step_index": 2,
                "state": "DONE",
                "step_type": "tool",
                "duration_seconds": 0.1,
                "tool_info": {
                    "name": "run_command",
                    "parameters": {"CommandLine": "echo command_execution"},
                },
            },
        }
    )
    agy_rendered = runs_watch._render_session_line(
        agy_event,
        "agy",
        pal,
        rs.StreamTracker(),
    )
    assert agy_rendered is not None
    assert "echo command_execution" in agy_rendered
    assert "> command_execution:" not in agy_rendered


def test_runs_watch_cli_renders_live_codex_run_in_human_and_agent_modes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run_dir = _write_codex_run(
        tmp_path,
        "run-20261208T120000Z-2041",
        sessions={
            "01-24sit-mit41-attempt-1.jsonl": [
                {"type": "thread.started", "thread_id": "thr-live"},
                _codex_cmd_event("pytest tests/test_codex_monitor_and_docs.py"),
                {
                    "type": "item.completed",
                    "item": {
                        "id": "item_3",
                        "type": "agent_message",
                        "text": "Codex turn completed cleanly.",
                    },
                },
                _codex_turn_completed_event(),
            ]
        },
    )
    lock_path = run_dir / "driver.lock"
    lock_path.write_text("pid=999999 host=test\n", encoding="utf-8")
    lock = platform_lock.acquire(lock_path)
    try:
        rc = cli.main(["runs", "watch", "--once", "--dir", str(tmp_path)])
        human_out = capsys.readouterr().out
        assert rc == 0
        assert "(codex, live" in human_out
        assert "command_execution" in human_out
        assert "Codex turn completed cleanly." in human_out

        rc_agent = cli.main(["runs", "watch", "--agent", "--dir", str(tmp_path)])
        rec = json.loads(capsys.readouterr().out.strip())
        assert rc_agent == 0
        assert agent_schema.validate_agent_record(rec) == []
        assert rec["host"] == "codex"
        assert any("command_execution" in e for e in rec["events"])
    finally:
        lock.release()


# ---------------------------------------------------------------------------
# runners_monitor: direct and wrapper-launched codex process classification
# ---------------------------------------------------------------------------


def test_runners_monitor_classify_activity_detects_direct_and_wrapper_codex() -> None:
    root_pid = 500
    root_proc = pwatch.Process(
        pid=root_pid,
        ppid=1,
        name="python3",
        cmdline=("python3", "-m", "agent_workflows.cli", "codex", "run", "all"),
    )

    # 1. Direct codex binary (comm == "codex", exe == "codex").
    direct_procs = {
        root_pid: root_proc,
        501: pwatch.Process(
            pid=501,
            ppid=root_pid,
            name="codex",
            cmdline=("/usr/local/bin/codex", "exec", "--json", "-"),
        ),
    }
    assert (
        runners_monitor.classify_activity(root_pid, {501}, direct_procs, host="codex")
        == "agent turn (codex LLM)"
    )

    # 2. Node wrapper launching codex script (npm global install shape).
    node_wrapper_procs = {
        root_pid: root_proc,
        502: pwatch.Process(
            pid=502,
            ppid=root_pid,
            name="node",
            cmdline=(
                "/usr/bin/node",
                "--no-warnings",
                "/usr/local/bin/codex",
                "exec",
                "--json",
                "-",
            ),
        ),
    }
    assert (
        runners_monitor.classify_activity(
            root_pid, {502}, node_wrapper_procs, host="codex"
        )
        == "agent turn (codex LLM)"
    )

    # 3. Node wrapper launching codex.js.
    node_js_procs = {
        root_pid: root_proc,
        503: pwatch.Process(
            pid=503,
            ppid=root_pid,
            name="node",
            cmdline=(
                "node",
                "/opt/node_modules/@openai/codex/bin/codex.js",
                "exec",
                "--json",
            ),
        ),
    }
    assert (
        runners_monitor.classify_activity(root_pid, {503}, node_js_procs, host="codex")
        == "agent turn (codex LLM)"
    )

    # 4. Python wrapper launching a script named codex (fake_codex_cli / python wrapper).
    py_wrapper_procs = {
        root_pid: root_proc,
        504: pwatch.Process(
            pid=504,
            ppid=root_pid,
            name="python3",
            cmdline=(
                "/usr/bin/python3",
                "-u",
                "/tmp/fake/codex",
                "exec",
                "--json",
                "-",
            ),
        ),
    }
    assert (
        runners_monitor.classify_activity(
            root_pid, {504}, py_wrapper_procs, host="codex"
        )
        == "agent turn (codex LLM)"
    )

    # 5. env + node wrapper launching codex.
    env_wrapper_procs = {
        root_pid: root_proc,
        505: pwatch.Process(
            pid=505,
            ppid=root_pid,
            name="env",
            cmdline=(
                "/usr/bin/env",
                "NODE_ENV=production",
                "node",
                "/usr/bin/codex",
                "exec",
            ),
        ),
    }
    assert (
        runners_monitor.classify_activity(
            root_pid, {505}, env_wrapper_procs, host="codex"
        )
        == "agent turn (codex LLM)"
    )

    # 6. Wrapper-launched codex plus child bash tool classifies as agent tool (bash).
    with_tool_procs = {
        **node_wrapper_procs,
        506: pwatch.Process(
            pid=506,
            ppid=502,
            name="bash",
            cmdline=("bash", "-c", "ls -la"),
        ),
    }
    assert (
        runners_monitor.classify_activity(
            root_pid, {502, 506}, with_tool_procs, host="codex"
        )
        == "agent tool (bash)"
    )

    # 7. Negative controls: aw CLI child or generic tool mentioning codex is not a Codex LLM turn.
    aw_child_procs = {
        root_pid: root_proc,
        507: pwatch.Process(
            pid=507,
            ppid=root_pid,
            name="python3",
            cmdline=("python3", "-m", "agent_workflows.cli", "codex", "run", "all"),
        ),
    }
    assert (
        runners_monitor.classify_activity(root_pid, {507}, aw_child_procs, host="codex")
        == "aw (codex)"
    )

    non_codex_node_procs = {
        root_pid: root_proc,
        508: pwatch.Process(
            pid=508,
            ppid=root_pid,
            name="node",
            cmdline=("node", "/app/server.js", "--codex"),
        ),
    }
    assert (
        runners_monitor.classify_activity(
            root_pid, {508}, non_codex_node_procs, host="codex"
        )
        == "idle / coordinating"
    )


def test_runners_monitor_extract_journey_info_resolves_codex_driver_id(
    tmp_path: Path,
) -> None:
    run_dir = tmp_path / "run-codex-journey"
    run_dir.mkdir()
    (run_dir / "state.json").write_text(
        json.dumps(
            {
                "driver": {"id": "codex_runipd", "command": "aw codex run"},
                "queue": ["24sit-mit41"],
            }
        ),
        encoding="utf-8",
    )
    _step, _setid, _id6, _action, _attempt, host = runners_monitor.extract_journey_info(
        run_dir
    )
    assert host == "codex"


# ---------------------------------------------------------------------------
# git_commit_helper: RUNNER_CODEX_RUN allowlist and model_from_actor
# ---------------------------------------------------------------------------


def test_git_commit_helper_accepts_codex_runner_trailer_and_actor_models(
    tmp_path: Path,
) -> None:
    assert git_commit_helper.RUNNER_CODEX_RUN == "aw codex run"
    assert git_commit_helper.RUNNER_CODEX_RUN in git_commit_helper.KNOWN_RUNNERS

    assert (
        git_commit_helper.resolve_agent_runner(
            explicit=git_commit_helper.RUNNER_CODEX_RUN
        )
        == "aw codex run"
    )
    assert (
        git_commit_helper.resolve_agent_runner(
            env={git_commit_helper.RUNNER_ENV: git_commit_helper.RUNNER_CODEX_RUN}
        )
        == "aw codex run"
    )
    # Closed allowlist remains enforced.
    assert git_commit_helper.resolve_agent_runner(explicit="aw unknown run") is None
    assert (
        git_commit_helper.resolve_agent_runner(
            env={git_commit_helper.RUNNER_ENV: "aw bogus run"}
        )
        is None
    )

    ident = git_commit_helper.agent_commit_identity(
        tmp_path,
        model="gpt-5.3-codex",
        runner=git_commit_helper.RUNNER_CODEX_RUN,
        run_id="run-20261208T120000Z-2041",
        item_id6="24sit-mit41",
        message="feat(codex): integrate monitor and trailers",
        base_env={"GIT_AUTHOR_EMAIL": "dev@example.com", "GIT_AUTHOR_NAME": "Dev"},
    )
    assert ident.runner == "aw codex run"
    assert "AW-Runner: aw codex run" in ident.trailers
    assert "AW-Runner: aw codex run" in ident.message
    assert ident.committer_name == "AW Agent (gpt-5.3-codex)"

    # model_from_actor supports codex/ and openai-codex/ prefixes and keeps human/* None.
    assert git_commit_helper.model_from_actor("codex/gpt-5.3-codex") == "gpt-5.3-codex"
    assert (
        git_commit_helper.model_from_actor("openai-codex/gpt-5.3-codex")
        == "gpt-5.3-codex"
    )
    assert (
        git_commit_helper.model_from_actor("aw codex run model=gpt-5.3-codex")
        == "gpt-5.3-codex"
    )
    assert git_commit_helper.model_from_actor("human/operator") is None
    assert git_commit_helper.model_from_actor("codex/") is None
    assert (
        git_commit_helper.resolve_agent_model(
            git_commit_helper.model_from_actor("codex/gpt-5.3-codex (high)")
        )
        == "gpt-5.3-codex high"
    )


# ---------------------------------------------------------------------------
# host_cmd: DEFAULT_HOSTS and `aw host capabilities` reporting for codex
# ---------------------------------------------------------------------------


def test_host_capabilities_includes_codex_with_probed_capabilities() -> None:
    assert "codex" in host_cmd.DEFAULT_HOSTS
    assert host_cmd.DEFAULT_HOSTS == (
        "opencode",
        "antigravity",
        "kiro",
        "codex",
        "scripted",
    )

    clean_env = {
        k: v for k, v in os.environ.items() if k != hcr.KIRO_QUALIFICATION_REGISTRY_ENV
    }
    with mock.patch.dict(os.environ, clean_env, clear=True):
        buf_agent = io.StringIO()
        ns_agent = argparse.Namespace(
            host=None, agent=True, json=False, no_color=True, dir=None
        )
        with redirect_stdout(buf_agent):
            rc_agent = host_cmd.run_capabilities(ns_agent)
        assert rc_agent == 0
        rec = json.loads(buf_agent.getvalue().strip())
        assert rec["cmd"] == "host capabilities"
        assert rec["exit"] == 0
        assert "codex" in rec["evidence"]
        assert not any(
            str(d.get("location", "")).startswith("codex:")
            for d in rec.get("diagnostics", [])
        )

        buf_json = io.StringIO()
        ns_json = argparse.Namespace(
            host="codex", agent=False, json=True, no_color=True, dir=None
        )
        with redirect_stdout(buf_json):
            rc_json = host_cmd.run_capabilities(ns_json)
        assert rc_json == 0
        payload = json.loads(buf_json.getvalue())
        hosts = payload["data"]["hosts"]
        assert len(hosts) == 1
        codex_report = hosts[0]
        assert codex_report["host"] == "codex"
        cap_map = {
            row["capability"]: row["supported"] for row in codex_report["capabilities"]
        }
        assert cap_map["supports_session_resume"] is True
        assert cap_map["emits_structured_tool_events"] is True
        assert "supports_os_sandbox" in cap_map
        actions = {row["action"]: row["satisfied"] for row in codex_report["actions"]}
        assert actions["read_only"] is True
        assert actions["execute"] is True
