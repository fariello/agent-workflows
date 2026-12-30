"""Behavioral tests for interactive Ctrl-C prompt injection on aw oc and aw agy runs."""

from __future__ import annotations

import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from agent_workflows import (
    host_sandbox_profile,
    plan_readiness,
    render_stream,
    runner_shared,
    runner_stop,
)
from agent_workflows.runners import agy as agy_runner
from agent_workflows.runners import oc as oc_runner
from tests.record_builder import RecordBuilder
from tests.support import (
    clean_git_env,
    clone_template_git_repo,
    make_fake_executable,
    register_process_tempdir,
)


_SKIP_WIN32_SIGINT = pytest.mark.skipif(
    sys.platform == "win32",
    reason="POSIX SIGINT signal delivery required (runner_stop signal triggers are POSIX-only)",
)

# Liveness ceiling (not a behavior check) for consecutive-injection waits and timeouts,
# so a slow or loaded host does not trip short harness bounds before the test completes.
_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS = 60.0


_FAKE_HOST_SCRIPT = r"""#!/usr/bin/env python3
import json
import os
import pathlib
import sys
import time

args = sys.argv[1:]
if not any(flag in args for flag in ("--", "-p")):
    sys.stdout.write("{}\n")
    sys.stdout.flush()
    sys.exit(0)
host = os.environ["FAKE_HOST"]
state_dir = pathlib.Path(os.environ["FAKE_STATE_DIR"])
state_dir.mkdir(parents=True, exist_ok=True)

inv_file = state_dir / "invocations.jsonl"
inv_index = 1
if inv_file.exists():
    inv_index = len([ln for ln in inv_file.read_text(encoding="utf-8").splitlines() if ln.strip()]) + 1

_start_delay = float(os.environ.get("FAKE_START_DELAY", "0"))
_max_delay_inv_raw = os.environ.get("FAKE_START_DELAY_MAX_INV", "").strip()
_max_delay_inv = int(_max_delay_inv_raw) if _max_delay_inv_raw else None
if _start_delay > 0 and (_max_delay_inv is None or inv_index <= _max_delay_inv):
    time.sleep(_start_delay)

prompt = ""
if "--" in args:
    prompt = args[args.index("--") + 1]
elif "-p" in args:
    prompt = args[args.index("-p") + 1]

import re as _re
_m_out = _re.search(r"Required JSON outcome:\s*(\S+)", prompt)
if _m_out:
    (state_dir / "OUTCOME_PATH").write_text(_m_out.group(1).strip(), encoding="utf-8")

session_flag_val = None
if "--session" in args:
    session_flag_val = args[args.index("--session") + 1]
elif "--conversation" in args:
    session_flag_val = args[args.index("--conversation") + 1]

rec = {
    "index": inv_index,
    "host": host,
    "argv": args,
    "cwd": os.getcwd(),
    "prompt": prompt,
    "session_flag": session_flag_val,
    "has_continue": "--continue" in args,
}
with inv_file.open("a", encoding="utf-8") as fh:
    fh.write(json.dumps(rec) + "\n")

mode = os.environ.get("FAKE_MODE", "checkpoint")
fixed_sid = os.environ["FAKE_SESSION_ID"]
sid = session_flag_val or fixed_sid


def emit(obj):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()


def emit_init():
    if host == "oc":
        emit({"type": "step_start", "sessionID": sid, "part": {}})
    else:
        emit({"event": "init", "init": {"conversation_id": sid, "model": "fake-agy"}})


def emit_working(msg="working"):
    if host == "oc":
        emit({"type": "text", "sessionID": sid, "part": {"text": msg}})
    else:
        emit(
            {
                "event": "step_update",
                "step_update": {
                    "conversation_id": sid,
                    "state": "ACTIVE",
                    "step_type": "tool",
                    "tool_info": {"name": "run_command"},
                },
            }
        )


def emit_checkpoint(tool_name="bash", inp=100, out=40, cost=0.01):
    if host == "oc":
        emit(
            {
                "type": "step_finish",
                "sessionID": sid,
                "part": {
                    "cost": cost,
                    "tokens": {"input": inp, "output": out, "cache": {"read": 0}},
                },
            }
        )
        emit(
            {
                "type": "tool_use",
                "sessionID": sid,
                "part": {
                    "tool": tool_name,
                    "state": {"status": "completed", "input": {"command": "echo ok"}},
                },
            }
        )
    else:
        emit(
            {
                "event": "step_update",
                "step_update": {
                    "conversation_id": sid,
                    "state": "DONE",
                    "step_type": "tool",
                    "tool_info": {"name": tool_name, "parameters": {"CommandLine": "echo ok"}},
                    "usage": {"input_tokens": inp, "output_tokens": out},
                    "cost": cost,
                },
            }
        )


def emit_result():
    if host == "agy":
        emit({"event": "result", "result": {"conversation_id": sid, "status": "SUCCESS"}})


def wait_for_file(path, timeout=15.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if path.exists():
            return True
        time.sleep(0.01)
    return False


def write_outcome_if_configured():
    out_path = os.environ.get("FAKE_OUTCOME_PATH")
    saved_out = state_dir / "OUTCOME_PATH"
    if saved_out.is_file():
        out_path = saved_out.read_text(encoding="utf-8").strip()
    id6 = os.environ.get("FAKE_ID6", "")
    setid = os.environ.get("FAKE_SETID", "ctrlcinject")
    if out_path:
        p = pathlib.Path(out_path)
        if not p.is_absolute():
            p = pathlib.Path(os.getcwd()) / p
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "id6": id6,
                    "setid": setid,
                    "disposition": "executed",
                    "summary": "completed after injection",
                    "pushed": False,
                    "defect_report": {"state": "none-found", "findings": []},
                }
            ),
            encoding="utf-8",
        )


if mode == "pre_sid":
    if host == "oc":
        emit({"type": "text", "part": {"text": "booting without sid"}})
    else:
        emit({"event": "step_update", "step_update": {"state": "ACTIVE", "step_type": "tool"}})
    (state_dir / "READY_PRE_SID").write_text("1", encoding="utf-8")
    wait_for_file(state_dir / "RESUME_PRE_SID")
    emit_init()
    emit_checkpoint("finish_pre_sid", inp=50, out=20, cost=0.005)
    emit_result()
    sys.exit(0)

if mode == "verifier":
    emit_init()
    emit_working("verifying")
    (state_dir / "READY_VERIFIER").write_text("1", encoding="utf-8")
    wait_for_file(state_dir / "RESUME_VERIFIER")
    emit_checkpoint("verify_done", inp=30, out=10, cost=0.002)
    emit_result()
    sys.exit(0)

if mode == "silent" and inv_index == 1:
    emit_init()
    emit_working("going silent")
    (state_dir / "READY_1").write_text("1", encoding="utf-8")
    time.sleep(30.0)
    sys.exit(0)

if mode == "two_injections" and inv_index in (1, 2):
    emit_init()
    emit_working(f"turn {inv_index}")
    (state_dir / f"READY_{inv_index}").write_text("1", encoding="utf-8")
    wait_for_file(
        state_dir / f"TRIGGER_CHECKPOINT_{inv_index}",
        timeout=float(os.environ.get("FAKE_WAIT_FOR_FILE_TIMEOUT", "15.0")),
    )
    emit_checkpoint(f"tool_{inv_index}", inp=100 * inv_index, out=25 * inv_index, cost=0.01 * inv_index)
    time.sleep(5.0)
    sys.exit(0)

if mode in ("checkpoint", "precedence_l3", "precedence_l4") and inv_index == 1:
    emit_init()
    emit_working("working turn 1")
    (state_dir / "READY_1").write_text("1", encoding="utf-8")
    wait_for_file(state_dir / "TRIGGER_CHECKPOINT_1")
    if mode == "precedence_l4":
        emit_working("after l4")
    else:
        emit_checkpoint("bash", inp=120, out=30, cost=0.02)
    time.sleep(5.0)
    sys.exit(0)

# Continuation / final turn
emit_init()
emit_checkpoint("final_tool", inp=80, out=20, cost=0.015)
emit_result()
write_outcome_if_configured()
sys.exit(0)
"""


def _git(repo: Path, *args: str) -> str:
    res = subprocess.run(
        ["git", *args],
        cwd=repo,
        env=clean_git_env(),
        capture_output=True,
        text=True,
        check=True,
    )
    return res.stdout.strip()


_TEMP_REPO_TEMPLATES: dict[str, tuple[Path, Path]] = {}


def _get_temp_repo_template(id6: str) -> tuple[Path, Path]:
    cached = _TEMP_REPO_TEMPLATES.get(id6)
    if cached is not None and (cached[0] / ".git").is_dir():
        return cached

    tmp_root = Path(tempfile.mkdtemp(prefix=f"aw-ctrlc-repo-{id6}-"))
    register_process_tempdir(
        tmp_root, reset=lambda k=id6: _TEMP_REPO_TEMPLATES.pop(k, None)
    )
    tpl_repo = tmp_root / "repo"
    clone_template_git_repo(tpl_repo, with_commit=False, branch="main")
    plan_path = Path(
        RecordBuilder(tpl_repo).plan(
            title="Test injection target",
            id6=id6,
            when="2026-12-10",
            set="ctrlcinject",
            order=1,
            slug="test-injection-target",
            status="approved",
        )
    )
    rel_plan_path = plan_path.relative_to(tpl_repo)
    _git(tpl_repo, "add", ".")
    _git(tpl_repo, "commit", "-m", "init repo with approved plan")
    entry = (tpl_repo, rel_plan_path)
    _TEMP_REPO_TEMPLATES[id6] = entry
    return entry


_DEFAULT_FIXTURE_ID6 = "42fok-bap11"


def _init_temp_repo(
    tmp_path: Path, id6: str = _DEFAULT_FIXTURE_ID6
) -> tuple[Path, Path]:
    tpl_repo, rel_plan_path = _get_temp_repo_template(id6)
    repo = tmp_path / "repo"
    shutil.copytree(
        tpl_repo,
        repo,
        symlinks=True,
        copy_function=shutil.copy,
        ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"),
    )
    return repo, repo / rel_plan_path


_FAKE_HOST_BIN_DIR: Path | None = None
_FAKE_HOST_BINS: dict[str, Path] = {}


def _reset_fake_host_bins() -> None:
    global _FAKE_HOST_BIN_DIR
    _FAKE_HOST_BIN_DIR = None
    _FAKE_HOST_BINS.clear()


def _write_fake_host(tmp_path: Path, name: str) -> Path:
    del tmp_path
    global _FAKE_HOST_BIN_DIR
    cached = _FAKE_HOST_BINS.get(name)
    if cached is not None and cached.is_file():
        return cached
    if _FAKE_HOST_BIN_DIR is None or not _FAKE_HOST_BIN_DIR.is_dir():
        _FAKE_HOST_BIN_DIR = Path(tempfile.mkdtemp(prefix="aw-ctrlc-fake-host-"))
        register_process_tempdir(_FAKE_HOST_BIN_DIR, reset=_reset_fake_host_bins)
    fake_bin = make_fake_executable(
        _FAKE_HOST_BIN_DIR / f"fake_{name}", _FAKE_HOST_SCRIPT
    )
    _FAKE_HOST_BINS[name] = fake_bin
    return fake_bin


class _ScriptedStdin:
    """Line-by-line stdin stub with optional per-line side-effect hooks."""

    def __init__(self, actions: list[Any]) -> None:
        self._actions = list(actions)
        self._idx = 0

    def isatty(self) -> bool:
        return True

    def readline(self) -> str:
        if self._idx >= len(self._actions):
            return ""
        act = self._actions[self._idx]
        self._idx += 1
        if callable(act):
            return str(act())
        return str(act)


class _TtyStringIO(io.StringIO):
    def isatty(self) -> bool:
        return True


def _wait_until(predicate: Any, timeout: float = 10.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return False


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


@pytest.fixture(autouse=True)
def _reset_stop_globals(monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.delenv("AW_NONINTERACTIVE", raising=False)
    monkeypatch.delenv("CI", raising=False)
    prev_int = signal.getsignal(signal.SIGINT)
    prev_term = signal.getsignal(signal.SIGTERM)
    runner_stop.reset_signal_ladder()
    runner_stop.reset_deferred_request()
    try:
        yield
    finally:
        runner_stop.reset_signal_ladder()
        runner_stop.reset_deferred_request()
        signal.signal(signal.SIGINT, prev_int)
        signal.signal(signal.SIGTERM, prev_term)


# ---------------------------------------------------------------------------
# Unit & interactive menu behavioral tests (E-01 / V-01)
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_agy_safe_checkpoint_and_event_label_support_type_and_event_keys() -> None:
    type_done = json.dumps(
        {
            "type": "step_update",
            "step_update": {
                "state": "DONE",
                "step_type": "tool",
                "tool_info": {"name": "run_command"},
            },
        }
    )
    event_done = json.dumps(
        {
            "event": "step_update",
            "step_update": {
                "state": "DONE",
                "step_type": "tool",
                "tool_info": {"name": "edit_file"},
            },
        }
    )
    event_active = json.dumps(
        {
            "event": "step_update",
            "step_update": {"state": "ACTIVE", "step_type": "tool"},
        }
    )
    event_error = json.dumps(
        {
            "event": "step_update",
            "step_update": {"state": "ERROR", "step_type": "tool"},
        }
    )
    event_failed = json.dumps(
        {
            "event": "step_update",
            "step_update": {"state": "FAILED", "step_type": "tool"},
        }
    )

    assert runner_stop.is_agy_safe_checkpoint(type_done) is True
    assert runner_stop.is_agy_safe_checkpoint(event_done) is True
    assert runner_stop.is_agy_safe_checkpoint(event_active) is False
    assert runner_stop.is_agy_safe_checkpoint(event_error) is False
    assert runner_stop.is_agy_safe_checkpoint(event_failed) is False
    assert runner_stop.is_agy_safe_checkpoint("not-json") is False

    assert runner_stop.event_label(type_done) == "step_update:run_command"
    assert runner_stop.event_label(event_done) == "step_update:edit_file"


@pytest.mark.core
def test_extract_session_id_from_line_and_active_turn_precedence() -> None:
    ses_id = "ses" + "_" + "primary123"
    ses_other = "ses" + "_" + "subagent999"
    conv_id = "conv_live_abc"

    assert runner_shared.extract_session_id_from_line("") is None
    assert runner_shared.extract_session_id_from_line("{bad json") is None
    assert runner_shared.extract_session_id_from_line("[1, 2, 3]") is None
    assert (
        runner_shared.extract_session_id_from_line(
            json.dumps({"event": "init", "init": {"conversation_id": conv_id}})
        )
        == conv_id
    )
    assert (
        runner_shared.extract_session_id_from_line(
            json.dumps({"conversation_id": conv_id, "sessionID": ses_id})
        )
        == ses_id
    )

    assert runner_stop.current_active_turn() is None
    with runner_stop.prompt_injection_scope(enabled=True):
        with runner_stop.active_turn_context(phase="execute") as ctx:
            assert runner_stop.current_active_turn() is ctx
            ok, reason = ctx.can_inject()
            assert ok is False
            assert "session_id" in reason

            runner_stop.update_active_turn_session_id(conv_id)
            assert ctx.session_id == conv_id
            assert ctx.can_inject() == (True, "")

            # `ses_`-prefixed id upgrades a non-`ses_` id, and once `ses_` is set it stays sticky.
            ctx.set_session_id(ses_id)
            assert ctx.session_id == ses_id
            ctx.set_session_id(ses_other)
            assert ctx.session_id == ses_id

            ctx.queue_injection("focus on tests")
            assert ctx.pending_injection == "focus on tests"
            assert ctx.pending_requested_at is not None
            peeked = ctx.peek_pending()
            assert peeked is not None and peeked[0] == "focus on tests"
            assert ctx.consume_injection() == "focus on tests"
            assert ctx.pending_injection is None
            assert ctx.consume_injection() is None
    assert runner_stop.current_active_turn() is None


@pytest.mark.core
def test_ineligible_scope_pre_sid_and_verifier_refusal_in_menu() -> None:
    # 1. No active turn registered
    out = _TtyStringIO()
    with (
        mock.patch.object(runner_stop, "pause_live_children", return_value=[]),
        mock.patch.object(runner_stop, "resume_live_children"),
        mock.patch.object(render_stream, "pause_active_statusline"),
        mock.patch.object(render_stream, "resume_active_statusline"),
    ):
        action = runner_stop.handle_interactive_interrupt(
            stdin=_ScriptedStdin(["5\n", "1\n"]), stream=out
        )
    assert action == runner_stop.INTERRUPT_ACTION_RESUME
    assert "no active turn is registered" in out.getvalue()

    # 2. Outside prompt_injection_scope (e.g., ad-hoc prompt / audit)
    out_scope = _TtyStringIO()
    with runner_stop.active_turn_context(phase="execute", session_id="conv_adhoc"):
        with (
            mock.patch.object(runner_stop, "pause_live_children", return_value=[]),
            mock.patch.object(runner_stop, "resume_live_children"),
            mock.patch.object(render_stream, "pause_active_statusline"),
            mock.patch.object(render_stream, "resume_active_statusline"),
        ):
            action = runner_stop.handle_interactive_interrupt(
                stdin=_ScriptedStdin(["5\n", "1\n"]), stream=out_scope
            )
    assert action == runner_stop.INTERRUPT_ACTION_RESUME
    assert "does not support mid-turn prompt injection" in out_scope.getvalue()

    # 3. Verifier turn refuses even inside scope with session_id already set
    out_ver = _TtyStringIO()
    ver_sid = "ses" + "_" + "verifier1"
    with runner_stop.prompt_injection_scope(enabled=True):
        with runner_stop.active_turn_context(
            phase="verify", session_id=ver_sid, is_verifier=True
        ) as vctx:
            with (
                mock.patch.object(runner_stop, "pause_live_children", return_value=[]),
                mock.patch.object(runner_stop, "resume_live_children"),
                mock.patch.object(render_stream, "pause_active_statusline"),
                mock.patch.object(render_stream, "resume_active_statusline"),
            ):
                action = runner_stop.handle_interactive_interrupt(
                    stdin=_ScriptedStdin(["5\n", "1\n"]), stream=out_ver
                )
            assert vctx.pending_injection is None
    assert action == runner_stop.INTERRUPT_ACTION_RESUME
    assert "independent verifier turn" in out_ver.getvalue()


@pytest.mark.core
def test_cancel_blank_and_eof_resume_and_option5_ordering_and_r9_monotonicity(
    tmp_path: Path,
) -> None:
    sid = "ses" + "_" + "order01"
    run_dir = tmp_path / "run"
    run_dir.mkdir()

    # Blank line cancels and resumes cleanly
    events_seen: list[str] = []
    out_blank = _TtyStringIO()
    with runner_stop.prompt_injection_scope(enabled=True):
        with runner_stop.active_turn_context(phase="execute", session_id=sid) as ctx:
            with (
                mock.patch.object(
                    runner_stop,
                    "pause_live_children",
                    side_effect=lambda: (events_seen.append("pause_children"), ["p"])[
                        1
                    ],
                ),
                mock.patch.object(
                    runner_stop,
                    "resume_live_children",
                    side_effect=lambda _p: events_seen.append("resume_children"),
                ),
                mock.patch.object(
                    render_stream,
                    "pause_active_statusline",
                    side_effect=lambda: events_seen.append("pause_statusline"),
                ),
                mock.patch.object(
                    render_stream,
                    "resume_active_statusline",
                    side_effect=lambda: events_seen.append("resume_statusline"),
                ),
            ):
                act = runner_stop.handle_interactive_interrupt(
                    run_dir=run_dir,
                    stdin=_ScriptedStdin(["5\n", "   \n"]),
                    stream=out_blank,
                    on_action=lambda a: events_seen.append(f"on_action_{a}"),
                )
            assert act == runner_stop.INTERRUPT_ACTION_RESUME
            assert ctx.pending_injection is None
    assert "(Prompt injection cancelled; resuming...)" in out_blank.getvalue()
    assert events_seen[-1] == "resume_statusline"
    assert "on_action_1" in events_seen

    # EOF cancels and resumes cleanly
    out_eof = _TtyStringIO()
    with runner_stop.prompt_injection_scope(enabled=True):
        with runner_stop.active_turn_context(phase="execute", session_id=sid) as ctx:
            with (
                mock.patch.object(runner_stop, "pause_live_children", return_value=[]),
                mock.patch.object(runner_stop, "resume_live_children"),
                mock.patch.object(render_stream, "pause_active_statusline"),
                mock.patch.object(render_stream, "resume_active_statusline"),
            ):
                act = runner_stop.handle_interactive_interrupt(
                    run_dir=run_dir,
                    stdin=_ScriptedStdin(["5\n", ""]),
                    stream=out_eof,
                )
            assert act == runner_stop.INTERRUPT_ACTION_RESUME
            assert ctx.pending_injection is None

    # Option 5 ordering: on_action(5) and resume_live_children BEFORE resume_active_statusline
    call_order: list[str] = []
    out_ok = _TtyStringIO()
    with runner_stop.prompt_injection_scope(enabled=True):
        with runner_stop.active_turn_context(phase="execute", session_id=sid) as ctx:
            with (
                mock.patch.object(
                    runner_stop,
                    "pause_live_children",
                    side_effect=lambda: (call_order.append("pause_children"), ["p"])[1],
                ),
                mock.patch.object(
                    runner_stop,
                    "resume_live_children",
                    side_effect=lambda _p: call_order.append("resume_children"),
                ),
                mock.patch.object(
                    render_stream,
                    "pause_active_statusline",
                    side_effect=lambda: call_order.append("pause_statusline"),
                ),
                mock.patch.object(
                    render_stream,
                    "resume_active_statusline",
                    side_effect=lambda: call_order.append("resume_statusline"),
                ),
            ):
                act = runner_stop.handle_interactive_interrupt(
                    run_dir=run_dir,
                    stdin=_ScriptedStdin(["5\n", "tighten error handling\n"]),
                    stream=out_ok,
                    on_action=lambda a: call_order.append(f"on_action_{a}"),
                )
            assert act == runner_stop.INTERRUPT_ACTION_INJECT_PROMPT
            assert ctx.pending_injection == "tighten error handling"
    assert call_order[:2] == ["pause_children", "pause_statusline"]
    assert call_order.index("on_action_5") < call_order.index("resume_statusline")
    assert call_order.index("resume_children") < call_order.index("resume_statusline")
    assert call_order[-1] == "resume_statusline"
    assert not runner_stop.stop_request_path(run_dir).exists()

    # R9 monotonicity: an existing level-1 stop-request.json is untouched by option 5 through _sigint
    runner_stop.request_stop(run_dir, runner_stop.LEVEL_AFTER_CALL, "existing-op")
    before_bytes = runner_stop.stop_request_path(run_dir).read_bytes()
    out_sig = _TtyStringIO()
    runner_stop.install_stop_signal_handlers(run_dir, stream=out_sig)
    sigint_handler = signal.getsignal(signal.SIGINT)
    assert callable(sigint_handler)
    with (
        mock.patch.dict(os.environ, {"AW_FORCE_INTERACTIVE_INTERRUPT": "1"}),
        mock.patch("sys.stdin", _ScriptedStdin(["5\n", "finish docs\n"])),
        mock.patch.object(runner_stop, "pause_live_children", return_value=[]),
        mock.patch.object(runner_stop, "resume_live_children"),
        mock.patch.object(render_stream, "pause_active_statusline"),
        mock.patch.object(render_stream, "resume_active_statusline"),
        runner_stop.prompt_injection_scope(enabled=True),
        runner_stop.active_turn_context(phase="execute", session_id=sid) as ctx,
    ):
        sigint_handler(signal.SIGINT, None)
        assert ctx.pending_injection == "finish docs"
    assert runner_stop.stop_request_path(run_dir).read_bytes() == before_bytes


@pytest.mark.core
@_SKIP_WIN32_SIGINT
def test_real_reentrant_sigint_during_prompt_entry_returns_to_menu_then_cleans_up(
    tmp_path: Path,
) -> None:
    run_dir = tmp_path / "run_reentrant"
    run_dir.mkdir()
    out = _TtyStringIO()
    runner_stop.install_stop_signal_handlers(run_dir, stream=out)

    def _send_real_sigint() -> str:
        os.kill(os.getpid(), signal.SIGINT)
        return ""

    scripted = _ScriptedStdin(
        [
            "5\n",  # initial menu choice -> enters prompt_injection_text
            _send_real_sigint,  # real SIGINT during prompt entry -> returns to menu
            _send_real_sigint,  # real SIGINT in menu -> INTERRUPT_ACTION_CLEANUP
        ]
    )
    sid = "ses" + "_" + "reent01"
    with (
        mock.patch.dict(os.environ, {"AW_FORCE_INTERACTIVE_INTERRUPT": "1"}),
        mock.patch("sys.stdin", scripted),
        mock.patch.object(runner_stop, "pause_live_children", return_value=[]),
        mock.patch.object(runner_stop, "resume_live_children"),
        mock.patch.object(render_stream, "pause_active_statusline"),
        mock.patch.object(render_stream, "resume_active_statusline"),
        runner_stop.prompt_injection_scope(enabled=True),
        runner_stop.active_turn_context(phase="execute", session_id=sid) as ctx,
    ):
        with pytest.raises(KeyboardInterrupt, match="clean-up-and-terminate"):
            os.kill(os.getpid(), signal.SIGINT)
        assert ctx.pending_injection is None
    rendered = out.getvalue()
    assert "(Prompt entry cancelled; returning to menu)" in rendered
    assert "(Repeated Ctrl-C; cleaning up and terminating)" in rendered
    # Only the initial SIGINT incremented _SIGINT_PRESSES; the two re-entrant signals raised KeyboardInterrupt directly.
    assert runner_stop.signal_presses() == 1


@pytest.mark.core
def test_non_tty_and_ci_preserve_sigint_ladder(tmp_path: Path) -> None:
    for env_override in (
        {"AW_NONINTERACTIVE": "1", "AW_FORCE_INTERACTIVE_INTERRUPT": "1"},
        {"CI": "true", "AW_FORCE_INTERACTIVE_INTERRUPT": "1"},
        {},
    ):
        runner_stop.reset_signal_ladder()
        runner_stop.reset_deferred_request()
        run_dir = tmp_path / f"ladder_{len(env_override)}_{time.time_ns()}"
        run_dir.mkdir()
        non_tty_out = io.StringIO()
        terminal_calls: list[int] = []
        runner_stop.install_stop_signal_handlers(
            run_dir,
            stream=non_tty_out,
            on_terminal=lambda lvl, _req: terminal_calls.append(lvl),
        )
        sigint_handler = signal.getsignal(signal.SIGINT)
        assert callable(sigint_handler)

        clean_env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("AW_NONINTERACTIVE", "CI", "AW_FORCE_INTERACTIVE_INTERRUPT")
        }
        clean_env.update(env_override)
        with (
            mock.patch.dict(os.environ, clean_env, clear=True),
            mock.patch("sys.stdin", io.StringIO("")),
            mock.patch.object(
                runner_stop,
                "prompt_interrupt_action",
                side_effect=AssertionError("interactive menu must not run"),
            ),
        ):
            assert runner_stop.interrupt_menu_is_safe(stream=non_tty_out) is False
            sigint_handler(signal.SIGINT, None)
            req1 = runner_stop.read_stop_request(run_dir)
            assert req1 is not None and req1.level == runner_stop.LEVEL_AFTER_CALL

            sigint_handler(signal.SIGINT, None)
            req2 = runner_stop.read_stop_request(run_dir)
            assert req2 is not None and req2.level == runner_stop.LEVEL_NOW

            sigint_handler(signal.SIGINT, None)
            req3 = runner_stop.read_stop_request(run_dir)
            assert req3 is not None and req3.level == runner_stop.LEVEL_NOW_FORCE
            assert terminal_calls == [runner_stop.LEVEL_NOW_FORCE]


def test_inject_wind_down_watch_fires_once_after_deadline() -> None:
    sid = "ses" + "_" + "watch01"
    fired = threading.Event()
    fire_count = 0

    def _on_timeout() -> None:
        nonlocal fire_count
        fire_count += 1
        fired.set()

    with runner_stop.prompt_injection_scope(enabled=True):
        with runner_stop.active_turn_context(phase="execute", session_id=sid) as ctx:
            with runner_stop.InjectWindDownWatch(
                ctx,
                on_timeout=_on_timeout,
                timeout_seconds=0.06,
                check_interval=0.01,
                is_alive=lambda: True,
            ) as watch:
                assert watch.timed_out is False
                ctx.queue_injection("wind down please")
                assert fired.wait(timeout=2.0) is True
                assert watch.timed_out is True
    assert fire_count == 1


# ---------------------------------------------------------------------------
# End-to-end cross-host tests (E-02, E-03, E-04 / V-02, V-03, V-04)
# ---------------------------------------------------------------------------


def _build_state_and_item(
    *,
    repo: Path,
    run_dir: Path,
    plan_path: Path,
    host: str,
    fake_bin: Path,
    id6: str = _DEFAULT_FIXTURE_ID6,
    inject_wind_down_seconds: float = 5.0,
    stall_timeout: float = 10.0,
) -> tuple[dict[str, Any], dict[str, Any], Path]:
    run_dir.mkdir(parents=True, exist_ok=True)
    plan_rel = plan_path.relative_to(repo).as_posix()
    run_id = run_dir.name
    options: dict[str, Any] = {
        "output_mode": "quiet",
        "isolate_worktree": True,
        "no_verify": True,
        "validate": False,
        "self_finalize": True,
        "stall_timeout": stall_timeout,
        "inject_wind_down_seconds": inject_wind_down_seconds,
        "max_retries": 0,
    }
    if host == "oc":
        options["opencode"] = str(fake_bin)
        options["model"] = None
        options["agent"] = None
    else:
        options["agy_executable"] = str(fake_bin)
        options["model"] = None
        options["timeout"] = "10m"

    item: dict[str, Any] = {
        "position": 1,
        "id6": id6,
        "setid": "ctrlcinject",
        "action": "execute",
        "configured_file": plan_rel,
        "status": "queued",
        "attempts": [],
    }
    state: dict[str, Any] = {
        "schema_version": runner_shared.SCHEMA_VERSION,
        "run_id": run_id,
        "repo": str(repo),
        "options": options,
        "queue": [item],
    }
    outcome_rel = (
        f".aw/state/lane-submissions/{run_id}/01-{id6}/attempt-1/outcomes/01-{id6}.json"
    )
    return state, item, Path(outcome_rel)


def _fake_non_sandbox_capabilities(
    *_args: Any, **_kwargs: Any
) -> host_sandbox_profile.HostSandboxCapabilities:
    return host_sandbox_profile.HostSandboxCapabilities(
        supports_fresh_verifier_session=True
    )


def _run_execute_item_with_real_binding(
    *,
    host: str,
    run_dir: Path,
    state: dict[str, Any],
    item: dict[str, Any],
    tracker: render_stream.StreamTracker,
) -> None:
    binding = (
        oc_runner._build_host_queue_binding()
        if host == "oc"
        else agy_runner._build_host_queue_binding()
    )

    def _fake_suite_check(
        target_repo: Path, _id6: str
    ) -> runner_shared.SuiteCheckResult:
        return runner_shared.SuiteCheckResult(
            passing=True,
            exit_code=0,
            summary="1 passed",
            reason="mock suite pass",
            cwd=str(target_repo),
            timeout_seconds=10.0,
            elapsed_seconds=0.01,
        )

    with (
        mock.patch.object(
            binding.driver_module, "driver_begin", return_value=(0, "ok")
        ),
        mock.patch.object(
            binding.driver_module, "driver_finalize", return_value=(0, "ok")
        ),
        mock.patch.object(
            runner_shared, "start_suite_baseline", return_value=(None, None)
        ),
        mock.patch.object(
            oc_runner,
            "observe_opencode_policy",
            return_value=oc_runner.lane_containment.PolicyObservation(
                result="observed"
            ),
        ),
        mock.patch.object(
            runner_shared,
            "ensure_frozen_host_capabilities",
            side_effect=_fake_non_sandbox_capabilities,
        ),
        mock.patch.object(
            binding.driver_module,
            "run_suite_check",
            side_effect=_fake_suite_check,
        ),
        mock.patch.object(
            binding.driver_module,
            "integration_is_earned",
            return_value=runner_shared.IntegrationVerdict(
                earned=True, signal="suite-passed", detail="mock earned"
            ),
        ),
        mock.patch.object(
            binding.driver_module,
            "integrate_lane_branch",
            return_value=(True, "", "mock integrated"),
        ),
    ):
        runner_shared.execute_item_core(
            run_dir,
            state,
            item,
            recovery=False,
            binding=binding,
            run_suite_check=_fake_suite_check,
            tracker=tracker,
        )


@_SKIP_WIN32_SIGINT
@pytest.mark.parametrize("host", ["oc", "agy"])
def test_end_to_end_sigint_prompt_injection_both_hosts(
    tmp_path: Path, host: str
) -> None:
    id6 = _DEFAULT_FIXTURE_ID6
    repo, plan_path = _init_temp_repo(tmp_path, id6=id6)
    fake_bin = _write_fake_host(tmp_path, host)
    run_dir = tmp_path / f"run-e2e-{host}"
    fake_state = tmp_path / f"fake-state-{host}"
    state, item, outcome_rel = _build_state_and_item(
        repo=repo,
        run_dir=run_dir,
        plan_path=plan_path,
        host=host,
        fake_bin=fake_bin,
        id6=id6,
        stall_timeout=1.5,
    )
    expected_sid = ("ses" + "_" + "oclive01") if host == "oc" else "conv_agylive01"
    operator_prompt = "Focus on edge case handling and keep tests deterministic."

    # Guard: Popen must NEVER be called while inside _sigint / handle_interactive_interrupt
    real_popen = subprocess.Popen
    popen_during_sigint: list[bool] = []

    def _guarded_popen(*pargs: Any, **pkwargs: Any) -> Any:
        popen_during_sigint.append(bool(runner_stop._IN_INTERACTIVE_INTERRUPT))
        return real_popen(*pargs, **pkwargs)

    out_stream = _TtyStringIO()
    runner_stop.install_stop_signal_handlers(run_dir, stream=out_stream)

    def _deliver_prompt_and_release_checkpoint() -> str:
        (fake_state / "TRIGGER_CHECKPOINT_1").write_text("go", encoding="utf-8")
        return operator_prompt + "\n"

    scripted_stdin = _ScriptedStdin(["5\n", _deliver_prompt_and_release_checkpoint])

    def _signal_when_ready() -> None:
        runner_stop.block_stop_signals_in_worker_thread()

        def _ready() -> bool:
            if not (fake_state / "READY_1").exists():
                return False
            turn = runner_stop.current_active_turn()
            return turn is not None and bool(turn.session_id)

        ok = _wait_until(_ready, timeout=10.0)
        if ok:
            os.kill(os.getpid(), signal.SIGINT)

    sig_thread = threading.Thread(target=_signal_when_ready, daemon=True)
    tracker = render_stream.StreamTracker()
    env_patch = {
        "AW_FORCE_INTERACTIVE_INTERRUPT": "1",
        "FAKE_HOST": host,
        "FAKE_MODE": "checkpoint",
        "FAKE_STATE_DIR": str(fake_state),
        "FAKE_SESSION_ID": expected_sid,
        "FAKE_ID6": id6,
        "FAKE_OUTCOME_PATH": str(outcome_rel),
    }

    with (
        mock.patch.dict(os.environ, env_patch),
        mock.patch("sys.stdin", scripted_stdin),
        mock.patch("subprocess.Popen", side_effect=_guarded_popen),
    ):
        sig_thread.start()
        _run_execute_item_with_real_binding(
            host=host, run_dir=run_dir, state=state, item=item, tracker=tracker
        )
        sig_thread.join(timeout=5.0)

    # 1. Never spawned inside _sigint
    assert popen_during_sigint and not any(popen_during_sigint)

    # 2. Two host invocations in the EXACT same isolated worktree and exact same session_id
    invocations = _read_jsonl(fake_state / "invocations.jsonl")
    assert len(invocations) == 2
    first_inv, second_inv = invocations[0], invocations[1]
    assert first_inv["cwd"] == second_inv["cwd"]
    assert Path(first_inv["cwd"]).resolve() != repo.resolve()
    assert second_inv["session_flag"] == expected_sid
    assert second_inv["has_continue"] is False
    if host == "oc":
        assert "--session" in second_inv["argv"]
    else:
        assert "--conversation" in second_inv["argv"]
    assert operator_prompt in second_inv["prompt"]

    # 3. Persisted prompt file and durable audit event
    prompt_file = run_dir / "prompts" / f"01-{id6}-inject-1-attempt-1.md"
    assert prompt_file.is_file()
    assert prompt_file.read_text(encoding="utf-8") == operator_prompt

    events = _read_jsonl(run_dir / "events.jsonl")
    inj_events = [e for e in events if e.get("event") == "operator-prompt-injected"]
    assert len(inj_events) == 1
    ev = inj_events[0]
    assert ev["injection_index"] == 1
    assert ev["session_id"] == expected_sid
    assert ev["stopped_at_checkpoint"] is True
    assert ev["prompt_path"] == str(prompt_file)
    assert ev["work_dir"] == first_inv["cwd"]
    assert ev["checkpoint_label"]

    # 4. Attempt accounting preserved (no retry slot burned) and continuous StreamTracker
    assert len(item["attempts"]) == 1
    attempt = item["attempts"][0]
    assert len(attempt["injected_prompts"]) == 1
    assert attempt["injected_prompts"][0]["session_id"] == expected_sid
    assert attempt["injected_prompts"][0]["log_path"].endswith("-inject-1.jsonl")
    # Turn 1 emitted inp=120, out=30, cost=0.02; Turn 2 emitted inp=80, out=20, cost=0.015
    assert tracker.input_tokens == 200
    assert tracker.output_tokens == 50
    assert tracker.cost == pytest.approx(0.035, abs=1e-6)

    # 5. stop-request.json was never created
    assert not runner_stop.stop_request_path(run_dir).exists()


@_SKIP_WIN32_SIGINT
@pytest.mark.parametrize("host", ["oc", "agy"])
def test_bounded_wind_down_on_silent_child_both_hosts(
    tmp_path: Path, host: str
) -> None:
    id6 = _DEFAULT_FIXTURE_ID6
    repo, plan_path = _init_temp_repo(tmp_path, id6=id6)
    fake_bin = _write_fake_host(tmp_path, host)
    run_dir = tmp_path / f"run-silent-{host}"
    fake_state = tmp_path / f"fake-state-silent-{host}"
    state, item, outcome_rel = _build_state_and_item(
        repo=repo,
        run_dir=run_dir,
        plan_path=plan_path,
        host=host,
        fake_bin=fake_bin,
        id6=id6,
        inject_wind_down_seconds=0.15,
        stall_timeout=10.0,
    )
    expected_sid = ("ses" + "_" + "ocsilent1") if host == "oc" else "conv_agysilent1"
    operator_prompt = "Unblock and finish quickly."

    out_stream = _TtyStringIO()
    runner_stop.install_stop_signal_handlers(run_dir, stream=out_stream)

    def _signal_when_ready() -> None:
        runner_stop.block_stop_signals_in_worker_thread()

        def _ready() -> bool:
            if not (fake_state / "READY_1").exists():
                return False
            turn = runner_stop.current_active_turn()
            return turn is not None and bool(turn.session_id)

        ok = _wait_until(_ready, timeout=10.0)
        if ok:
            os.kill(os.getpid(), signal.SIGINT)

    sig_thread = threading.Thread(target=_signal_when_ready, daemon=True)
    tracker = render_stream.StreamTracker()
    env_patch = {
        "AW_FORCE_INTERACTIVE_INTERRUPT": "1",
        "FAKE_HOST": host,
        "FAKE_MODE": "silent",
        "FAKE_STATE_DIR": str(fake_state),
        "FAKE_SESSION_ID": expected_sid,
        "FAKE_ID6": id6,
        "FAKE_OUTCOME_PATH": str(outcome_rel),
    }

    t0 = time.monotonic()
    with (
        mock.patch.dict(os.environ, env_patch),
        mock.patch("sys.stdin", _ScriptedStdin(["5\n", operator_prompt + "\n"])),
    ):
        sig_thread.start()
        _run_execute_item_with_real_binding(
            host=host, run_dir=run_dir, state=state, item=item, tracker=tracker
        )
        sig_thread.join(timeout=5.0)
    elapsed = time.monotonic() - t0
    assert elapsed < 10.0

    invocations = _read_jsonl(fake_state / "invocations.jsonl")
    assert len(invocations) == 2
    assert invocations[0]["cwd"] == invocations[1]["cwd"]
    assert invocations[1]["session_flag"] == expected_sid
    assert operator_prompt in invocations[1]["prompt"]

    events = _read_jsonl(run_dir / "events.jsonl")
    inj_events = [e for e in events if e.get("event") == "operator-prompt-injected"]
    assert len(inj_events) == 1
    assert inj_events[0]["stopped_at_checkpoint"] is False
    assert len(item["attempts"]) == 1


@_SKIP_WIN32_SIGINT
@pytest.mark.timeout(60, wall=390)
@pytest.mark.parametrize("host", ["oc", "agy"])
def test_consecutive_injections_in_one_attempt_both_hosts(
    tmp_path: Path, host: str
) -> None:
    id6 = _DEFAULT_FIXTURE_ID6
    repo, plan_path = _init_temp_repo(tmp_path, id6=id6)
    fake_bin = _write_fake_host(tmp_path, host)
    run_dir = tmp_path / f"run-two-{host}"
    fake_state = tmp_path / f"fake-state-two-{host}"
    state, item, outcome_rel = _build_state_and_item(
        repo=repo,
        run_dir=run_dir,
        plan_path=plan_path,
        host=host,
        fake_bin=fake_bin,
        id6=id6,
        stall_timeout=_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS,
    )
    expected_sid = ("ses" + "_" + "octwo01") if host == "oc" else "conv_agytwo01"

    out_stream = _TtyStringIO()
    runner_stop.install_stop_signal_handlers(run_dir, stream=out_stream)

    def _release_1() -> str:
        (fake_state / "TRIGGER_CHECKPOINT_1").write_text("go", encoding="utf-8")
        return "First steering note\n"

    def _release_2() -> str:
        (fake_state / "TRIGGER_CHECKPOINT_2").write_text("go", encoding="utf-8")
        return "Second steering note\n"

    scripted_stdin = _ScriptedStdin(["5\n", _release_1, "5\n", _release_2])

    signal_stages: list[tuple[str, bool, float]] = []

    def _signal_twice() -> None:
        runner_stop.block_stop_signals_in_worker_thread()

        def _ready(marker: str) -> bool:
            if not (fake_state / marker).exists():
                return False
            turn = runner_stop.current_active_turn()
            return turn is not None and bool(turn.session_id)

        t0 = time.monotonic()
        ok1 = _wait_until(
            lambda: _ready("READY_1"),
            timeout=_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS,
        )
        signal_stages.append(("wait_ready_1", ok1, round(time.monotonic() - t0, 3)))
        if not ok1:
            return
        os.kill(os.getpid(), signal.SIGINT)

        t1 = time.monotonic()
        ok2 = _wait_until(
            lambda: _ready("READY_2"),
            timeout=_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS,
        )
        signal_stages.append(("wait_ready_2", ok2, round(time.monotonic() - t1, 3)))
        if not ok2:
            return
        os.kill(os.getpid(), signal.SIGINT)

    sig_thread = threading.Thread(target=_signal_twice, daemon=True)
    tracker = render_stream.StreamTracker()
    env_patch = {
        "AW_FORCE_INTERACTIVE_INTERRUPT": "1",
        "FAKE_HOST": host,
        "FAKE_MODE": "two_injections",
        "FAKE_STATE_DIR": str(fake_state),
        "FAKE_SESSION_ID": expected_sid,
        "FAKE_ID6": id6,
        "FAKE_OUTCOME_PATH": str(outcome_rel),
        "FAKE_WAIT_FOR_FILE_TIMEOUT": str(
            _CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS
        ),
    }

    with (
        mock.patch.dict(os.environ, env_patch),
        mock.patch("sys.stdin", scripted_stdin),
    ):
        sig_thread.start()
        _run_execute_item_with_real_binding(
            host=host, run_dir=run_dir, state=state, item=item, tracker=tracker
        )
        sig_thread.join(timeout=_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS)

    events = _read_jsonl(run_dir / "events.jsonl")
    event_names = [str(e.get("event")) for e in events]
    injected_checkpoints = [
        e.get("stopped_at_checkpoint")
        for e in events
        if e.get("event") == "operator-prompt-injected"
    ]
    ready_1_exists = (fake_state / "READY_1").exists()
    ready_2_exists = (fake_state / "READY_2").exists()
    stage_diag = (
        f"host={host} sig_thread_alive={sig_thread.is_alive()} "
        f"signal_stages={signal_stages} "
        f"READY_1={ready_1_exists} READY_2={ready_2_exists} "
        f"events={event_names} "
        f"operator_prompt_injected_stopped_at_checkpoint={injected_checkpoints}"
    )
    assert not sig_thread.is_alive(), f"signal thread still alive: {stage_diag}"
    assert len(signal_stages) == 2 and all(
        ok for _stage, ok, _secs in signal_stages
    ), f"signal stage failed: {stage_diag}"

    invocations = _read_jsonl(fake_state / "invocations.jsonl")
    inv_summary = [(inv.get("index"), inv.get("session_flag")) for inv in invocations]
    menu_tail = out_stream.getvalue()[-2000:]
    assert len(invocations) == 3, (
        f"expected 3 invocations, got {len(invocations)}: "
        f"invocations(index, session_flag)={inv_summary}; "
        f"{stage_diag}; menu_output_tail={menu_tail!r}"
    )
    assert invocations[1]["session_flag"] == expected_sid
    assert invocations[2]["session_flag"] == expected_sid
    assert "First steering note" in invocations[1]["prompt"]
    assert "Second steering note" in invocations[2]["prompt"]

    p1 = run_dir / "prompts" / f"01-{id6}-inject-1-attempt-1.md"
    p2 = run_dir / "prompts" / f"01-{id6}-inject-2-attempt-1.md"
    assert p1.read_text(encoding="utf-8") == "First steering note"
    assert p2.read_text(encoding="utf-8") == "Second steering note"
    assert (run_dir / "sessions" / f"01-{id6}-attempt-1-inject-1.jsonl").is_file()
    assert (run_dir / "sessions" / f"01-{id6}-attempt-1-inject-2.jsonl").is_file()

    events = _read_jsonl(run_dir / "events.jsonl")
    finished = [
        e for e in events if e.get("event") == "operator-prompt-inject-finished"
    ]
    assert any(
        e.get("interrupted") is True and e.get("injected") is True and "error" not in e
        for e in finished
    )
    assert len(item["attempts"]) == 1
    assert len(item["attempts"][0]["injected_prompts"]) == 2


@_SKIP_WIN32_SIGINT
@pytest.mark.slow
@pytest.mark.timeout(60, wall=390)
@pytest.mark.parametrize("host", ["oc", "agy"])
def test_consecutive_injections_survive_slow_host_start_both_hosts(
    tmp_path: Path, host: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Guard the widened consecutive-injection liveness bounds against a slow host start.

    This test guards the possible slow-start mechanism (F-04) with an 11 s start delay
    on turn 1 (rather than all three invocations), longer than the previous 10.0 s
    bounds; it does not reproduce the recorded failure from executed plan 39zuj-qah75,
    whose cause remains unknown.
    """
    monkeypatch.setenv("FAKE_START_DELAY", "11")
    monkeypatch.setenv("FAKE_START_DELAY_MAX_INV", "1")
    test_consecutive_injections_in_one_attempt_both_hosts(tmp_path, host)


@_SKIP_WIN32_SIGINT
@pytest.mark.parametrize("host", ["oc", "agy"])
def test_pre_session_id_refusal_live_turn_both_hosts(tmp_path: Path, host: str) -> None:
    id6 = _DEFAULT_FIXTURE_ID6
    repo, plan_path = _init_temp_repo(tmp_path, id6=id6)
    fake_bin = _write_fake_host(tmp_path, host)
    run_dir = tmp_path / f"run-presid-{host}"
    fake_state = tmp_path / f"fake-state-presid-{host}"
    state, item, _ = _build_state_and_item(
        repo=repo,
        run_dir=run_dir,
        plan_path=plan_path,
        host=host,
        fake_bin=fake_bin,
        id6=id6,
    )
    prompt_path = runner_shared.write_prompt(run_dir, item, "initial task", 1)
    expected_sid = ("ses" + "_" + "ocpresid1") if host == "oc" else "conv_agypresid1"

    out_stream = _TtyStringIO()
    runner_stop.install_stop_signal_handlers(run_dir, stream=out_stream)

    def _choose_resume_and_unblock() -> str:
        (fake_state / "RESUME_PRE_SID").write_text("go", encoding="utf-8")
        return "1\n"

    scripted_stdin = _ScriptedStdin(["5\n", _choose_resume_and_unblock])

    def _signal_before_sid() -> None:
        runner_stop.block_stop_signals_in_worker_thread()
        ok = _wait_until(
            lambda: (fake_state / "READY_PRE_SID").exists()
            and runner_stop.current_active_turn() is not None,
            timeout=10.0,
        )
        if ok:
            os.kill(os.getpid(), signal.SIGINT)

    sig_thread = threading.Thread(target=_signal_before_sid, daemon=True)
    env_patch = {
        "AW_FORCE_INTERACTIVE_INTERRUPT": "1",
        "FAKE_HOST": host,
        "FAKE_MODE": "pre_sid",
        "FAKE_STATE_DIR": str(fake_state),
        "FAKE_SESSION_ID": expected_sid,
    }
    with (
        mock.patch.dict(os.environ, env_patch),
        mock.patch("sys.stdin", scripted_stdin),
        mock.patch.object(
            oc_runner,
            "observe_opencode_policy",
            return_value=oc_runner.lane_containment.PolicyObservation(
                result="observed"
            ),
        ),
        mock.patch.object(
            runner_shared,
            "ensure_frozen_host_capabilities",
            side_effect=_fake_non_sandbox_capabilities,
        ),
        runner_stop.prompt_injection_scope(enabled=True),
    ):
        sig_thread.start()
        if host == "oc":
            rc, sid, _lp, _argv = oc_runner.run_opencode(
                state, run_dir, item, plan_path=plan_path, prompt_path=prompt_path
            )
        else:
            rc, sid, _lp, _argv = agy_runner.run_agy_turn(
                state,
                run_dir,
                item,
                prompt_path=prompt_path,
                attempt_no=1,
                session_id=None,
                use_continue=False,
            )
        sig_thread.join(timeout=5.0)

    assert rc == 0
    assert sid == expected_sid
    assert "session_id has not been emitted by the host yet" in out_stream.getvalue()
    assert len(_read_jsonl(fake_state / "invocations.jsonl")) == 1


@_SKIP_WIN32_SIGINT
@pytest.mark.parametrize("host", ["oc", "agy"])
def test_verifier_turn_refusal_after_session_id_emitted_both_hosts(
    tmp_path: Path, host: str
) -> None:
    id6 = _DEFAULT_FIXTURE_ID6
    repo, plan_path = _init_temp_repo(tmp_path, id6=id6)
    fake_bin = _write_fake_host(tmp_path, host)
    run_dir = tmp_path / f"run-ver-{host}"
    fake_state = tmp_path / f"fake-state-ver-{host}"
    state, item, _ = _build_state_and_item(
        repo=repo,
        run_dir=run_dir,
        plan_path=plan_path,
        host=host,
        fake_bin=fake_bin,
        id6=id6,
    )
    prompt_path = runner_shared.write_prompt(
        run_dir, item, "independent verify task", 1, suffix="verify"
    )
    ver_sid = ("ses" + "_" + "ocverif01") if host == "oc" else "conv_agyverif01"

    out_stream = _TtyStringIO()
    runner_stop.install_stop_signal_handlers(run_dir, stream=out_stream)

    def _choose_resume_and_unblock() -> str:
        (fake_state / "RESUME_VERIFIER").write_text("go", encoding="utf-8")
        return "1\n"

    scripted_stdin = _ScriptedStdin(["5\n", _choose_resume_and_unblock])

    def _signal_after_verifier_sid() -> None:
        runner_stop.block_stop_signals_in_worker_thread()

        def _ready_ver() -> bool:
            if not (fake_state / "READY_VERIFIER").exists():
                return False
            turn = runner_stop.current_active_turn()
            return turn is not None and turn.session_id == ver_sid

        ok = _wait_until(_ready_ver, timeout=10.0)
        if ok:
            os.kill(os.getpid(), signal.SIGINT)

    sig_thread = threading.Thread(target=_signal_after_verifier_sid, daemon=True)
    env_patch = {
        "AW_FORCE_INTERACTIVE_INTERRUPT": "1",
        "FAKE_HOST": host,
        "FAKE_MODE": "verifier",
        "FAKE_STATE_DIR": str(fake_state),
        "FAKE_SESSION_ID": ver_sid,
    }
    # Even inside prompt_injection_scope(enabled=True), verifier turns MUST refuse injection.
    with (
        mock.patch.dict(os.environ, env_patch),
        mock.patch("sys.stdin", scripted_stdin),
        mock.patch.object(
            oc_runner,
            "observe_opencode_policy",
            return_value=oc_runner.lane_containment.PolicyObservation(
                result="observed"
            ),
        ),
        mock.patch.object(
            runner_shared,
            "ensure_frozen_host_capabilities",
            side_effect=_fake_non_sandbox_capabilities,
        ),
        runner_stop.prompt_injection_scope(enabled=True),
    ):
        sig_thread.start()
        if host == "oc":
            rc, sid, _lp, _argv = oc_runner.run_opencode(
                state,
                run_dir,
                item,
                plan_path=plan_path,
                prompt_path=prompt_path,
                fresh_session=True,
                log_suffix="verify",
                use_verifier_launch=True,
                telemetry_phase=runner_shared.TELEMETRY_PHASE_VALIDATE,
            )
        else:
            rc, sid, _lp, _argv = agy_runner.run_agy_turn(
                state,
                run_dir,
                item,
                prompt_path=prompt_path,
                attempt_no=1,
                session_id=None,
                use_continue=False,
                log_suffix="verify",
                telemetry_phase=runner_shared.TELEMETRY_PHASE_VALIDATE,
            )
        sig_thread.join(timeout=5.0)

    assert rc == 0
    assert sid == ver_sid
    assert "independent verifier turn" in out_stream.getvalue()
    assert len(_read_jsonl(fake_state / "invocations.jsonl")) == 1


@pytest.mark.parametrize("host", ["oc", "agy"])
@pytest.mark.parametrize(
    "stop_level", [runner_stop.LEVEL_NOW, runner_stop.LEVEL_NOW_FORCE]
)
def test_level3_and_level4_stop_take_precedence_over_pending_injection(
    tmp_path: Path, host: str, stop_level: int
) -> None:
    id6 = _DEFAULT_FIXTURE_ID6
    repo, plan_path = _init_temp_repo(tmp_path, id6=id6)
    fake_bin = _write_fake_host(tmp_path, host)
    run_dir = tmp_path / f"run-prec-{host}-{stop_level}"
    fake_state = tmp_path / f"fake-state-prec-{host}-{stop_level}"
    state, item, _ = _build_state_and_item(
        repo=repo,
        run_dir=run_dir,
        plan_path=plan_path,
        host=host,
        fake_bin=fake_bin,
        id6=id6,
    )
    prompt_path = runner_shared.write_prompt(run_dir, item, "precedence task", 1)
    expected_sid = ("ses" + "_" + "ocprec01") if host == "oc" else "conv_agyprec01"

    def _queue_both_and_release() -> None:
        def _ready_prec() -> bool:
            if not (fake_state / "READY_1").exists():
                return False
            turn = runner_stop.current_active_turn()
            return turn is not None and bool(turn.session_id)

        ok = _wait_until(_ready_prec, timeout=10.0)
        if ok:
            turn = runner_stop.current_active_turn()
            assert turn is not None
            turn.queue_injection("operator steer")
            runner_stop.request_stop(run_dir, stop_level, "precedence-test")
            (fake_state / "TRIGGER_CHECKPOINT_1").write_text("go", encoding="utf-8")

    bg = threading.Thread(target=_queue_both_and_release, daemon=True)
    mode = "precedence_l3" if stop_level == runner_stop.LEVEL_NOW else "precedence_l4"
    expected_exc = (
        runner_stop.StopAtCheckpoint
        if stop_level == runner_stop.LEVEL_NOW
        else runner_stop.StopNowForce
    )
    env_patch = {
        "FAKE_HOST": host,
        "FAKE_MODE": mode,
        "FAKE_STATE_DIR": str(fake_state),
        "FAKE_SESSION_ID": expected_sid,
    }
    with (
        mock.patch.dict(os.environ, env_patch),
        mock.patch.object(
            oc_runner,
            "observe_opencode_policy",
            return_value=oc_runner.lane_containment.PolicyObservation(
                result="observed"
            ),
        ),
        mock.patch.object(
            runner_shared,
            "ensure_frozen_host_capabilities",
            side_effect=_fake_non_sandbox_capabilities,
        ),
        runner_stop.prompt_injection_scope(enabled=True),
    ):
        bg.start()
        with pytest.raises(expected_exc):
            if host == "oc":
                oc_runner.run_opencode(
                    state, run_dir, item, plan_path=plan_path, prompt_path=prompt_path
                )
            else:
                agy_runner.run_agy_turn(
                    state,
                    run_dir,
                    item,
                    prompt_path=prompt_path,
                    attempt_no=1,
                    session_id=None,
                    use_continue=False,
                )
        bg.join(timeout=5.0)


def test_review_sequence_step1_injection_resumes_and_continues_steps(
    tmp_path: Path,
) -> None:
    id6 = _DEFAULT_FIXTURE_ID6
    repo, plan_path = _init_temp_repo(tmp_path, id6=id6)
    run_dir = tmp_path / "run-review-seq"
    run_dir.mkdir()
    sessions_dir = run_dir / "sessions"
    sessions_dir.mkdir(parents=True, exist_ok=True)

    sid = "ses" + "_" + "revseq01"
    item: dict[str, Any] = {
        "position": 1,
        "id6": id6,
        "setid": "ctrlcinject",
        "action": "review",
        "configured_file": plan_path.relative_to(repo).as_posix(),
        "status": "running",
        "attempts": [{"attempt": 1}],
    }
    state: dict[str, Any] = {
        "schema_version": runner_shared.SCHEMA_VERSION,
        "run_id": run_dir.name,
        "repo": str(repo),
        "options": {"review_mode": "steps", "review_variant": "single-12"},
        "queue": [item],
    }
    prompt_path = runner_shared.write_prompt(run_dir, item, "review prompt", 1)
    pal = render_stream.Palette(False)

    followup_calls: list[runner_shared.FollowupTurnRequest] = []
    step1_calls = 0

    def _spawn_executor(
        _p: Path,
        _wd: Any,
        _trk: Any,
        _pp: Path,
        _att: int,
        _sid: str | None,
        _uc: bool,
    ) -> tuple[int, str | None, Path, list[str]]:
        nonlocal step1_calls
        step1_calls += 1
        raise runner_stop.InjectPromptInterrupt(
            prompt_text="Check scope paths thoroughly in step 1.",
            session_id=sid,
            stopped_at_checkpoint=True,
            checkpoint_label="tool_use:read",
            events_seen=4,
        )

    def _spawn_followup(
        req: runner_shared.FollowupTurnRequest,
    ) -> tuple[int, str | None, Path, list[str]]:
        followup_calls.append(req)
        log_file = sessions_dir / f"01-{id6}-attempt-1-{req.log_suffix}.jsonl"
        log_file.write_text(
            json.dumps(
                {
                    "type": "text",
                    "sessionID": sid,
                    "part": {"text": "AW-TIER: standard\nLooks clear."},
                }
            )
            + "\n",
            encoding="utf-8",
        )
        return 0, sid, log_file, ["fake"]

    sigint_before = signal.getsignal(signal.SIGINT)
    sigterm_before = signal.getsignal(signal.SIGTERM)
    rc, out_sid, _lp, _argv = runner_shared.run_review_sequence(
        prompt_path,
        None,
        render_stream.StreamTracker(),
        plan_path,
        1,
        None,
        False,
        state=state,
        item=item,
        run_dir=run_dir,
        repo=repo,
        host_labels=runner_shared.OC_HOST_LABELS,
        spawn_executor=_spawn_executor,
        save_state=lambda rd, st: runner_shared.save_state(rd, st),
        append_jsonl=runner_shared.append_jsonl,
        pal=pal,
        attempt=item["attempts"][0],
        spawn_followup=_spawn_followup,
    )

    assert signal.getsignal(signal.SIGINT) is sigint_before
    assert signal.getsignal(signal.SIGTERM) is sigterm_before
    assert step1_calls == 1
    assert out_sid == sid
    assert len(followup_calls) >= 2
    assert followup_calls[0].log_suffix == "inject-1"
    assert followup_calls[0].session_id == sid
    assert any(req.log_suffix.startswith("review-step-") for req in followup_calls[1:])
    events = _read_jsonl(run_dir / "events.jsonl")
    assert any(e.get("event") == "operator-prompt-injected" for e in events)
    assert len(item["attempts"]) == 1
    assert isinstance(rc, int)


@pytest.mark.core
def test_nogo_answer_clearing_injection_resumes_and_evaluates(
    tmp_path: Path,
) -> None:
    id6 = _DEFAULT_FIXTURE_ID6
    repo, plan_path = _init_temp_repo(tmp_path, id6=id6)
    run_dir = tmp_path / "run-nogo"
    run_dir.mkdir()
    sessions_dir = run_dir / "sessions"
    sessions_dir.mkdir(parents=True, exist_ok=True)
    sid = "ses" + "_" + "nogo01"

    item: dict[str, Any] = {
        "position": 1,
        "id6": id6,
        "setid": "ctrlcinject",
        "action": "review",
        "configured_file": plan_path.relative_to(repo).as_posix(),
        "status": "running",
        "attempts": [{"attempt": 1}],
    }
    state: dict[str, Any] = {
        "schema_version": runner_shared.SCHEMA_VERSION,
        "run_id": run_dir.name,
        "repo": str(repo),
        "options": {},
        "queue": [item],
    }
    prompt_path = runner_shared.write_prompt(run_dir, item, "nogo prompt", 1)
    pal = render_stream.Palette(False)
    followup_calls: list[runner_shared.FollowupTurnRequest] = []

    def _spawn_executor(
        *_args: Any,
    ) -> tuple[int, str | None, Path, list[str]]:
        raise runner_stop.InjectPromptInterrupt(
            prompt_text="Confirm whether the answer changes scope.",
            session_id=sid,
            stopped_at_checkpoint=True,
            checkpoint_label="tool_use:read",
            events_seen=2,
        )

    def _spawn_followup(
        req: runner_shared.FollowupTurnRequest,
    ) -> tuple[int, str | None, Path, list[str]]:
        followup_calls.append(req)
        log_file = sessions_dir / f"01-{id6}-attempt-1-{req.log_suffix}.jsonl"
        log_file.write_text(
            json.dumps(
                {
                    "type": "text",
                    "sessionID": sid,
                    "part": {
                        "text": "The answer only clarifies wording without changing scope.\nAW-MATERIAL: no"
                    },
                }
            )
            + "\n",
            encoding="utf-8",
        )
        return 0, sid, log_file, ["fake"]

    plan_text = plan_path.read_text(encoding="utf-8")
    from agent_workflows import artifact_meta as _am

    with _am.ephemeral_if_uninitialized():
        st_meta = _am.read(id6, project_context=_am.legacy_context(repo))
    current_sp = (getattr(st_meta, "fields", None) or {}).get("scope_paths")
    with (
        mock.patch(
            "agent_workflows.plan_readiness.last_plan_review_baseline_detail",
            return_value=plan_readiness.ReviewBaseline(
                "abc123", plan_text, current_sp, st_meta
            ),
        ),
        mock.patch(
            "agent_workflows.readiness_recheck.apply_recheck_with_stale_findings",
            return_value=(mock.Mock(may_write=True, reasons=[]), []),
        ),
    ):
        rc, out_sid, _lp, _argv = runner_shared.run_nogo_answer_clearing(
            prompt_path,
            None,
            render_stream.StreamTracker(),
            plan_path,
            1,
            None,
            False,
            answers=[{"question": "Q1", "answer": "Use option A"}],
            state=state,
            item=item,
            run_dir=run_dir,
            repo=repo,
            host_labels=runner_shared.OC_HOST_LABELS,
            spawn_executor=_spawn_executor,
            save_state=lambda rd, st: runner_shared.save_state(rd, st),
            append_jsonl=runner_shared.append_jsonl,
            pal=pal,
            attempt=item["attempts"][0],
            spawn_followup=_spawn_followup,
        )

    assert rc == 0
    assert out_sid == sid
    assert len(followup_calls) == 1
    assert followup_calls[0].log_suffix == "inject-1"
    assert item["attempts"][0]["nogo_clearing_decision"] == "clear"
    assert item["attempts"][0]["nogo_material_marker"] == "no"


@pytest.mark.core
def test_iter_process_stdout_treats_concurrent_close_valueerror_as_eof() -> None:
    """Concurrent stream.close() during wind-down/stop shutdown must end iteration cleanly."""
    from agent_workflows import runner_shutdown

    class _ClosingStream:
        def __init__(self) -> None:
            self.closed = False
            self._calls = 0

        def __iter__(self) -> "_ClosingStream":
            return self

        def __next__(self) -> str:
            self._calls += 1
            if self._calls == 1:
                return "line-1\n"
            self.closed = True
            raise ValueError("I/O operation on closed file.")

    assert list(runner_shutdown.iter_process_stdout(_ClosingStream())) == ["line-1\n"]
    assert list(runner_shutdown.iter_process_stdout(mock.MagicMock())) == []

    class _OpenErrorStream:
        closed = False

        def __iter__(self) -> "_OpenErrorStream":
            return self

        def __next__(self) -> str:
            raise ValueError("unexpected open-stream decode error")

    with pytest.raises(ValueError, match="unexpected open-stream decode error"):
        list(runner_shutdown.iter_process_stdout(_OpenErrorStream()))


@_SKIP_WIN32_SIGINT
@pytest.mark.core
def test_supervision_daemon_threads_block_stop_signals_and_route_sigint_to_main_thread(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Guard POSIX stop-signal masking in runner supervision daemon threads.

    This test guards the demonstrated supervision-thread signal-masking hazard
    (non-main-thread SIGINT delivery delaying main-thread stdout read interruption);
    it does not reproduce the historical failure from executed plan 39zuj-qah75,
    whose cause remains unknown.
    """
    import contextlib

    from agent_workflows import lane_containment, runner_shutdown, stall_progress

    # 1. Main thread keeps SIGINT and SIGTERM unblocked; helper is a no-op on main thread.
    assert runner_stop.block_stop_signals_in_worker_thread() == frozenset()
    main_blocked = signal.pthread_sigmask(signal.SIG_BLOCK, set())
    assert signal.SIGINT not in main_blocked
    assert signal.SIGTERM not in main_blocked

    # 2. Worker thread calling the helper blocks SIGINT and SIGTERM; missing pthread_sigmask is a no-op.
    worker_result: dict[str, Any] = {}

    def _probe_worker() -> None:
        returned = runner_stop.block_stop_signals_in_worker_thread()
        observed = signal.pthread_sigmask(signal.SIG_BLOCK, set())
        worker_result["returned"] = returned
        worker_result["observed"] = observed

    t_probe = threading.Thread(target=_probe_worker, daemon=True)
    t_probe.start()
    t_probe.join(timeout=2.0)
    assert not t_probe.is_alive()
    assert worker_result["returned"] == frozenset({signal.SIGINT, signal.SIGTERM})
    assert signal.SIGINT in worker_result["observed"]
    assert signal.SIGTERM in worker_result["observed"]

    noop_result: list[frozenset[int]] = []
    with monkeypatch.context() as mp:
        mp.delattr(signal, "pthread_sigmask", raising=False)

        def _probe_noop() -> None:
            noop_result.append(runner_stop.block_stop_signals_in_worker_thread())

        t_noop = threading.Thread(target=_probe_noop, daemon=True)
        t_noop.start()
        t_noop.join(timeout=2.0)
        assert not t_noop.is_alive()
    assert noop_result == [frozenset()]

    # 3. All seven live supervision daemon threads mask SIGINT and SIGTERM on Linux,
    #    and SIGINT promptly interrupts main-thread iter_process_stdout while all seven run.
    class _NoopObserver:
        def poll(self) -> bool:
            return False

    run_dir = tmp_path / "run-mask-check"
    run_dir.mkdir()
    proc = subprocess.Popen(
        [
            sys.executable,
            "-u",
            "-c",
            "import sys, time; print('ready', flush=True); time.sleep(10.0)",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    )
    assert proc.stdout is not None

    class _SigintDelivered(BaseException):
        pass

    delivered_at: list[float] = []
    entered_read = threading.Event()
    sent_at: list[float] = []

    def _on_sigint(_signum: int, _frame: Any) -> None:
        delivered_at.append(time.monotonic())
        raise _SigintDelivered()

    def _proc_sigblk(native_id: int) -> int | None:
        status_path = Path(f"/proc/self/task/{native_id}/status")
        try:
            text = status_path.read_text(encoding="utf-8")
        except OSError:
            return None
        for line in text.splitlines():
            if line.startswith("SigBlk:"):
                return int(line.split(":", 1)[1].strip(), 16)
        return None

    required_bits = (1 << (int(signal.SIGINT) - 1)) | (1 << (int(signal.SIGTERM) - 1))

    try:
        assert proc.stdout.readline().strip() == "ready"
        with contextlib.ExitStack() as stack:
            turn_ctx = stack.enter_context(
                runner_stop.active_turn_context(
                    phase="execute", session_id="ses" + "_" + "maskguard01"
                )
            )
            watchers: list[tuple[str, Any]] = [
                (
                    "StallWatchdog",
                    stack.enter_context(
                        runner_shared.StallWatchdog(
                            proc,
                            timeout=30.0,
                            check_interval=0.05,
                            reaper=lambda _p: None,
                        )
                    ),
                ),
                (
                    "ProgressPoller",
                    stack.enter_context(
                        stall_progress.ProgressPoller(
                            _NoopObserver(), touch_callbacks=(), interval=0.05
                        )
                    ),
                ),
                (
                    "ForceStopWatch",
                    stack.enter_context(
                        runner_stop.ForceStopWatch(
                            run_dir,
                            on_force=lambda _lvl, _req: None,
                            check_interval=0.05,
                            is_alive=lambda: True,
                        )
                    ),
                ),
                (
                    "EscalationWatch",
                    stack.enter_context(
                        runner_stop.EscalationWatch(
                            run_dir,
                            on_escalate=lambda *_a: None,
                            check_interval=0.05,
                            is_alive=lambda: True,
                        )
                    ),
                ),
                (
                    "BudgetBreachWatch",
                    stack.enter_context(
                        runner_stop.BudgetBreachWatch(
                            deadline_monotonic=time.monotonic() + 30.0,
                            on_breach=lambda: None,
                            check_interval=0.05,
                            is_alive=lambda: True,
                        )
                    ),
                ),
                (
                    "InjectWindDownWatch",
                    stack.enter_context(
                        runner_stop.InjectWindDownWatch(
                            turn_ctx,
                            on_timeout=lambda: None,
                            timeout_seconds=30.0,
                            check_interval=0.05,
                            is_alive=lambda: True,
                        )
                    ),
                ),
                (
                    "TurnBoundWatch",
                    stack.enter_context(
                        lane_containment.TurnBoundWatch(
                            reap=lambda _k, _t: None,
                            is_alive=lambda: True,
                            max_turn_timeout=30.0,
                            check_interval=0.05,
                        )
                    ),
                ),
            ]

            if sys.platform.startswith("linux"):
                for name, watcher in watchers:
                    thread = watcher._thread
                    assert (
                        thread is not None and thread.is_alive()
                    ), f"{name} supervision thread did not start"
                    tid = thread.native_id
                    assert tid is not None
                    masked = _wait_until(
                        lambda t=tid: (
                            (mask := _proc_sigblk(t)) is not None
                            and (mask & required_bits) == required_bits
                        ),
                        timeout=2.0,
                    )
                    assert masked, (
                        f"{name} (tid={tid}) did not mask SIGINT and SIGTERM "
                        f"(SigBlk={_proc_sigblk(tid)!r})"
                    )

            signal.signal(signal.SIGINT, _on_sigint)

            def _send_sigint() -> None:
                runner_stop.block_stop_signals_in_worker_thread()
                entered_read.wait(timeout=2.0)
                time.sleep(0.05)
                sent_at.append(time.monotonic())
                os.kill(os.getpid(), signal.SIGINT)

            sender = threading.Thread(target=_send_sigint, daemon=True)
            sender.start()
            try:
                entered_read.set()
                with pytest.raises(_SigintDelivered):
                    for _line in runner_shutdown.iter_process_stdout(proc.stdout):
                        pass
            finally:
                sender.join(timeout=2.0)

        assert len(sent_at) == 1
        assert len(delivered_at) == 1
        assert delivered_at[0] - sent_at[0] < 2.0
    finally:
        with contextlib.suppress(Exception):
            proc.kill()
        with contextlib.suppress(Exception):
            proc.wait(timeout=5.0)
        with contextlib.suppress(Exception):
            proc.stdout.close()
