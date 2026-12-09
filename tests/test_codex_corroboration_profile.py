"""Behavioral tests for Codex stream normalization, verifier corroboration, and aw_profile.

Covers IPD `83rev-fig13` (E-01..E-04):
1. `agent_workflows/render_stream.py`: `format_runner_name`, `host_error_of_event`, and
   `scan_last_host_error` for Codex `turn.failed` and top-level `error` events.
2. `agent_workflows/verifier_corroboration.py`: pure-stdlib import purity, `session_event_host`
   precedence, terminal-only `item.completed` extraction across `command_execution`,
   `file_change`, `mcp_tool_call`, `collab_tool_call`, and end-to-end `extract_session_commands`
   / `corroborate_verifier_turn` verdicts including `delegation-present`.
3. `agent_workflows/aw_profile.py`: Codex host/driver attribution (with negative path controls),
   de-identified deep JSONL trace extraction (steps, pseudonymized tool calls, error counts,
   non-double-counted `turn.completed.usage`), strict `validate_trace` compliance, and
   multi-host corpus/progress counters across `agy`, `oc`, `codex`, and `other`.
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import aw_profile, render_stream
from agent_workflows import verifier_corroboration as vc


def _write_jsonl(path: Path, events: list[dict[str, Any]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(json.dumps(ev) for ev in events) + "\n",
        encoding="utf-8",
    )
    return path


def _write_codex_run(
    runs_parent: Path,
    run_id: str,
    *,
    repo_label: str = "/secret/private-org/codex-secret-repo",
    created_at: str = "2026-12-08T10:00:00Z",
    status: str = "executed",
    driver: dict[str, Any] | None = None,
    session_events: list[dict[str, Any]] | None = None,
) -> Path:
    rd = runs_parent / run_id
    (rd / "sessions").mkdir(parents=True, exist_ok=True)
    session_file = rd / "sessions" / "01-ef9012-attempt-1.jsonl"
    events = session_events or [
        {"type": "thread.started", "thread_id": "019c0de0-0000-7000-8000-000000000001"},
        {"type": "turn.started"},
        {
            "type": "item.started",
            "item": {
                "id": "cmd_1",
                "type": "command_execution",
                "command": "python3 -m pytest tests/test_secret.py -k SECRET_TOKEN_111",
                "aggregated_output": "",
                "status": "in_progress",
            },
        },
        {
            "type": "item.completed",
            "item": {
                "id": "cmd_1",
                "type": "command_execution",
                "command": "python3 -m pytest tests/test_secret.py -k SECRET_TOKEN_111",
                "aggregated_output": "FAILED SECRET_STDOUT_PAYLOAD",
                "exit_code": 1,
                "status": "failed",
            },
        },
        {
            "type": "item.started",
            "item": {
                "id": "fc_1",
                "type": "file_change",
                "changes": [
                    {
                        "path": f"{repo_label}/agent_workflows/secret_mod.py",
                        "kind": "update",
                    },
                    {"path": f"{repo_label}/tests/test_secret.py", "kind": "update"},
                ],
                "status": "in_progress",
            },
        },
        {
            "type": "item.completed",
            "item": {
                "id": "fc_1",
                "type": "file_change",
                "changes": [
                    {
                        "path": f"{repo_label}/agent_workflows/secret_mod.py",
                        "kind": "update",
                    },
                    {"path": f"{repo_label}/tests/test_secret.py", "kind": "update"},
                ],
                "status": "completed",
            },
        },
        {
            "type": "item.completed",
            "item": {
                "id": "mcp_1",
                "type": "mcp_tool_call",
                "server": "docs",
                "tool": "lookup",
                "arguments": {"query": "SECRET_MCP_QUERY_XYZ"},
                "result": {"text": "SECRET_MCP_RESULT_XYZ"},
                "status": "completed",
            },
        },
        {
            "type": "item.completed",
            "item": {
                "id": "cmd_2",
                "type": "command_execution",
                "command": "python3 -m pytest tests/test_secret.py",
                "aggregated_output": "2 passed in 0.42s",
                "exit_code": 0,
                "status": "completed",
            },
        },
        {
            "type": "item.completed",
            "item": {
                "id": "msg_1",
                "type": "agent_message",
                "text": "Finished implementing SECRET_PROMPT_TEXT_DO_NOT_LEAK",
            },
        },
        {
            "type": "turn.completed",
            "usage": {
                "input_tokens": 1200,
                "cached_input_tokens": 300,
                "output_tokens": 250,
            },
        },
    ]
    _write_jsonl(session_file, events)

    state = {
        "schema_version": 1,
        "run_id": run_id,
        "created_at": created_at,
        "updated_at": "2026-12-08T10:04:00Z",
        "repo": repo_label,
        "driver": driver
        if driver is not None
        else {
            "id": "codex_runipd",
            "path": f"{repo_label}/agent_workflows/runners/codex.py",
        },
        "options": {
            "model": "gpt-5.3-codex",
            "isolate_execute": True,
            "retry_budget": 1,
            "stall_timeout": 1800,
        },
        "queue": [
            {
                "id6": "ef9012",
                "setid": "codexset",
                "order": 1,
                "action": "execute",
                "status": status,
                "attempts": [
                    {
                        "number": 1,
                        "started_at": created_at,
                        "ended_at": "2026-12-08T10:03:45Z",
                        "exit_code": 0 if status == "executed" else 1,
                        "log": str(session_file),
                    }
                ],
            }
        ],
    }
    (rd / "state.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
    return rd


# ---------------------------------------------------------------------------
# E-01: render_stream Codex runner-label normalization and stream error extraction
# ---------------------------------------------------------------------------


class TestRenderStreamCodex:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("codex", "codex"),
            ("CODEX", "codex"),
            ("  codex  ", "codex"),
            ("openai-codex", "codex"),
            ("OpenAI-Codex", "codex"),
            ("oc", "opencode"),
            ("opencode", "opencode"),
            ("agy", "agy"),
            ("antigravity", "agy"),
            ("custom-host", "custom-host"),
        ],
    )
    def test_format_runner_name_normalizes_codex_and_preserves_existing_hosts(
        self, raw: str, expected: str
    ) -> None:
        assert render_stream.format_runner_name(raw) == expected

    def test_host_error_of_event_codex_turn_failed_and_top_level_error(self) -> None:
        # Codex turn.failed with nested error.message
        res_dict = render_stream.host_error_of_event(
            {"type": "turn.failed", "error": {"message": "Rate limit exceeded\nretry"}}
        )
        assert res_dict == ("turn.failed", "Rate limit exceeded retry")

        # Codex turn.failed with string error payload
        res_str = render_stream.host_error_of_event(
            {"type": "turn.failed", "error": "transport closed"}
        )
        assert res_str == ("turn.failed", "transport closed")

        # Codex turn.failed with dict lacking `message` falls back to str(event["error"])
        res_fallback = render_stream.host_error_of_event(
            {"type": "turn.failed", "error": {"code": "server_error"}}
        )
        assert res_fallback is not None
        assert res_fallback[0] == "turn.failed"
        assert "server_error" in res_fallback[1]

        # Codex top-level error event with event["message"]
        res_top = render_stream.host_error_of_event(
            {"type": "error", "message": "Reconnecting...\nattempt 2/5"}
        )
        assert res_top == ("error", "Reconnecting... attempt 2/5")

        # Bounds check: single-line <= 80 / <= 300 chars
        res_long = render_stream.host_error_of_event(
            {"type": "turn.failed", "error": {"message": "X" * 600}}
        )
        assert res_long is not None
        assert len(res_long[0]) <= 80
        assert len(res_long[1]) <= 300
        assert "\n" not in res_long[1]

        res_top_long = render_stream.host_error_of_event(
            {"type": "error", "message": "Y" * 600}
        )
        assert res_top_long is not None
        assert len(res_top_long[0]) <= 80
        assert len(res_top_long[1]) <= 300

    def test_host_error_of_event_preserves_opencode_and_antigravity(self) -> None:
        oc_ev = {
            "type": "error",
            "error": {
                "name": "ContentFilterError",
                "data": {"message": "Blocked by provider filter"},
            },
        }
        assert render_stream.host_error_of_event(oc_ev) == (
            "ContentFilterError",
            "Blocked by provider filter",
        )

        agy_ev = {
            "event": "result",
            "result": {"status": "ERROR", "error": "Antigravity failed"},
        }
        assert render_stream.host_error_of_event(agy_ev) == (
            "ERROR",
            "Antigravity failed",
        )
        assert (
            render_stream.host_error_of_event(
                {"event": "result", "result": {"status": "SUCCESS"}}
            )
            is None
        )
        assert (
            render_stream.host_error_of_event(
                {"type": "turn.completed", "usage": {"input_tokens": 10}}
            )
            is None
        )

    def test_scan_last_host_error_reads_codex_jsonl_logs(self, tmp_path: Path) -> None:
        err_log = _write_jsonl(
            tmp_path / "codex_err.jsonl",
            [
                {"type": "thread.started", "thread_id": "t1"},
                {"type": "error", "message": "Transient disconnect"},
                {"type": "turn.failed", "error": {"message": "Fatal quota failure"}},
            ],
        )
        assert render_stream.scan_last_host_error(err_log) == (
            "turn.failed",
            "Fatal quota failure",
        )

        top_err_log = _write_jsonl(
            tmp_path / "codex_top_err.jsonl",
            [
                {"type": "thread.started", "thread_id": "t2"},
                {"type": "error", "message": "Top-level stream error"},
            ],
        )
        assert render_stream.scan_last_host_error(top_err_log) == (
            "error",
            "Top-level stream error",
        )

        clean_log = _write_jsonl(
            tmp_path / "codex_clean.jsonl",
            [
                {"type": "thread.started", "thread_id": "t3"},
                {"type": "turn.started"},
                {"type": "turn.completed", "usage": {"input_tokens": 50}},
            ],
        )
        assert render_stream.scan_last_host_error(clean_log) is None


# ---------------------------------------------------------------------------
# E-02: verifier_corroboration Codex parsing and delegation detection
# ---------------------------------------------------------------------------


class TestVerifierCorroborationCodex:
    def test_import_purity_zero_first_party_imports(self) -> None:
        code = (
            "import sys\n"
            "import agent_workflows.verifier_corroboration as vc\n"
            "first_party = [m for m in sys.modules if m.startswith('agent_workflows.') "
            "and m != 'agent_workflows.verifier_corroboration']\n"
            "assert first_party == [], f'Unexpected first-party imports: {first_party}'\n"
            "assert 'collab_tool_call' in vc.SUBAGENT_TOOLS\n"
        )
        proc = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stdout + proc.stderr

    def test_session_event_host_precedence_and_codex_thread_events(self) -> None:
        # Precedence: agy > oc > codex
        assert (
            vc.session_event_host({"event": "step_update", "type": "turn.started"})
            == "agy"
        )
        assert (
            vc.session_event_host({"type": "item.completed", "part": {"tool": "bash"}})
            == "oc"
        )

        # All seven Codex ThreadEvent types resolve to "codex"
        for etype in (
            "thread.started",
            "turn.started",
            "turn.completed",
            "turn.failed",
            "item.started",
            "item.updated",
            "item.completed",
        ):
            assert vc.session_event_host({"type": etype}) == "codex"

        # OpenCode top-level error (no `part`) must NOT be misidentified as "codex"
        assert (
            vc.session_event_host({"type": "error", "error": {"name": "ProviderError"}})
            == ""
        )
        assert vc.session_event_host({}) == ""

    def test_tool_call_from_event_terminal_only_and_item_types(self) -> None:
        # Non-terminal events are ignored (never double-counted)
        for non_term in ("item.started", "item.updated"):
            assert (
                vc.tool_call_from_event(
                    {
                        "type": non_term,
                        "item": {
                            "id": "c1",
                            "type": "command_execution",
                            "command": "pytest",
                            "status": "in_progress",
                        },
                    }
                )
                is None
            )

        # Non-tool items are ignored
        for non_tool in ("agent_message", "reasoning", "error"):
            assert (
                vc.tool_call_from_event(
                    {
                        "type": "item.completed",
                        "item": {"id": "m1", "type": non_tool, "text": "hello"},
                    }
                )
                is None
            )

        # command_execution: success
        tc_ok = vc.tool_call_from_event(
            {
                "type": "item.completed",
                "item": {
                    "id": "c1",
                    "type": "command_execution",
                    "command": "python3 -m pytest tests/",
                    "exit_code": 0,
                    "status": "completed",
                },
            }
        )
        assert tc_ok == vc.ToolCall(
            tool="command_execution",
            host="codex",
            command="python3 -m pytest tests/",
            path=None,
            seconds=0.0,
            error=False,
            delegation=False,
            command_missing=False,
        )

        # command_execution: nonzero exit_code -> error=True
        tc_nz = vc.tool_call_from_event(
            {
                "type": "item.completed",
                "item": {
                    "id": "c2",
                    "type": "command_execution",
                    "command": "pytest",
                    "exit_code": 1,
                    "status": "completed",
                },
            }
        )
        assert tc_nz is not None and tc_nz.error is True

        # command_execution: failed/error status -> error=True
        for bad_status in ("failed", "error"):
            tc_st = vc.tool_call_from_event(
                {
                    "type": "item.completed",
                    "item": {
                        "id": "c3",
                        "type": "command_execution",
                        "command": "pytest",
                        "status": bad_status,
                    },
                }
            )
            assert tc_st is not None and tc_st.error is True

        # command_execution: absent or whitespace-only command -> command_missing=True
        for missing_item in (
            {"id": "c4", "type": "command_execution", "status": "completed"},
            {
                "id": "c5",
                "type": "command_execution",
                "command": "   \t\n ",
                "status": "completed",
            },
        ):
            tc_miss = vc.tool_call_from_event(
                {"type": "item.completed", "item": missing_item}
            )
            assert tc_miss is not None
            assert tc_miss.command is None
            assert tc_miss.command_missing is True

        # file_change: first affected path extracted
        tc_fc = vc.tool_call_from_event(
            {
                "type": "item.completed",
                "item": {
                    "id": "f1",
                    "type": "file_change",
                    "changes": [
                        {"path": "agent_workflows/render_stream.py", "kind": "update"},
                        {
                            "path": "tests/test_codex_corroboration_profile.py",
                            "kind": "add",
                        },
                    ],
                    "status": "completed",
                },
            }
        )
        assert tc_fc is not None
        assert tc_fc.tool == "file_change"
        assert tc_fc.host == "codex"
        assert tc_fc.path == "agent_workflows/render_stream.py"
        assert tc_fc.command is None
        assert tc_fc.command_missing is False
        assert tc_fc.delegation is False
        assert tc_fc.error is False

        # mcp_tool_call
        tc_mcp = vc.tool_call_from_event(
            {
                "type": "item.completed",
                "item": {
                    "id": "mcp1",
                    "type": "mcp_tool_call",
                    "server": "docs",
                    "tool": "lookup",
                    "status": "completed",
                },
            }
        )
        assert tc_mcp is not None
        assert tc_mcp.tool == "mcp_tool_call"
        assert tc_mcp.host == "codex"
        assert tc_mcp.delegation is False
        assert tc_mcp.error is False

        # collab_tool_call -> delegation=True
        tc_col = vc.tool_call_from_event(
            {
                "type": "item.completed",
                "item": {
                    "id": "col1",
                    "type": "collab_tool_call",
                    "tool": "spawn_agent",
                    "status": "completed",
                },
            }
        )
        assert tc_col is not None
        assert tc_col.tool == "collab_tool_call"
        assert tc_col.host == "codex"
        assert tc_col.delegation is True

    def test_extract_and_corroborate_codex_verdicts(self, tmp_path: Path) -> None:
        # 1. Corroborated (and item.started + item.updated are not double-counted)
        log_ok = _write_jsonl(
            tmp_path / "codex_corroborated.jsonl",
            [
                {"type": "thread.started", "thread_id": "t1"},
                {"type": "turn.started"},
                {
                    "type": "item.started",
                    "item": {
                        "id": "cmd1",
                        "type": "command_execution",
                        "command": "python3 -m pytest tests/",
                        "status": "in_progress",
                    },
                },
                {
                    "type": "item.updated",
                    "item": {
                        "id": "cmd1",
                        "type": "command_execution",
                        "command": "python3 -m pytest tests/",
                        "status": "in_progress",
                    },
                },
                {
                    "type": "item.completed",
                    "item": {
                        "id": "cmd1",
                        "type": "command_execution",
                        "command": "python3 -m pytest tests/",
                        "exit_code": 0,
                        "status": "completed",
                    },
                },
                {"type": "turn.completed", "usage": {"input_tokens": 100}},
            ],
        )
        extracted = vc.extract_session_commands(log_ok)
        assert extracted.format == "codex"
        assert len(extracted.commands) == 1
        assert extracted.commands[0].host == "codex"
        assert extracted.commands[0].tool == "command_execution"

        verdict_ok = vc.corroborate_verifier_turn(log_ok, ["python3 -m pytest tests/"])
        assert verdict_ok.verdict == vc.CORROBORATED
        assert verdict_ok.reason_code == vc.CORROBORATED
        assert verdict_ok.observed_count == 1
        assert verdict_ok.matched_count == 1

        # 2. Uncorroborated when non-delegated turn ran unrelated command
        log_uncorr = _write_jsonl(
            tmp_path / "codex_uncorroborated.jsonl",
            [
                {"type": "thread.started", "thread_id": "t2"},
                {
                    "type": "item.completed",
                    "item": {
                        "id": "cmd1",
                        "type": "command_execution",
                        "command": "git status --short",
                        "exit_code": 0,
                        "status": "completed",
                    },
                },
                {"type": "turn.completed"},
            ],
        )
        verdict_uncorr = vc.corroborate_verifier_turn(
            log_uncorr, ["python3 -m pytest tests/"]
        )
        assert verdict_uncorr.verdict == vc.UNCORROBORATED
        assert verdict_uncorr.reason_code == vc.UNCORROBORATED

        # 3. Indeterminate / delegation-present on collab_tool_call (fail-open parity)
        log_deleg = _write_jsonl(
            tmp_path / "codex_delegation.jsonl",
            [
                {"type": "thread.started", "thread_id": "t3"},
                {
                    "type": "item.completed",
                    "item": {
                        "id": "cmd1",
                        "type": "command_execution",
                        "command": "git status --short",
                        "exit_code": 0,
                        "status": "completed",
                    },
                },
                {
                    "type": "item.completed",
                    "item": {
                        "id": "col1",
                        "type": "collab_tool_call",
                        "tool": "spawn_agent",
                        "status": "completed",
                    },
                },
                {"type": "turn.completed"},
            ],
        )
        res_deleg = vc.extract_session_commands(log_deleg)
        assert res_deleg.format == "codex"
        assert res_deleg.delegation_count == 1
        verdict_deleg = vc.corroborate_verifier_turn(
            log_deleg, ["python3 -m pytest tests/"]
        )
        assert verdict_deleg.verdict == vc.INDETERMINATE
        assert verdict_deleg.reason_code == vc.INDETERMINATE_DELEGATION
        assert verdict_deleg.delegation_count == 1

        # 4. Indeterminate / missing-command-text when command text is blank
        log_missing = _write_jsonl(
            tmp_path / "codex_missing_cmd.jsonl",
            [
                {"type": "thread.started", "thread_id": "t4"},
                {
                    "type": "item.completed",
                    "item": {
                        "id": "cmd1",
                        "type": "command_execution",
                        "command": "   ",
                        "exit_code": 0,
                        "status": "completed",
                    },
                },
                {"type": "turn.completed"},
            ],
        )
        verdict_missing = vc.corroborate_verifier_turn(
            log_missing, ["python3 -m pytest tests/"]
        )
        assert verdict_missing.verdict == vc.INDETERMINATE
        assert verdict_missing.reason_code == vc.INDETERMINATE_MISSING_COMMAND_TEXT
        assert verdict_missing.missing_command_count == 1


# ---------------------------------------------------------------------------
# E-03: aw_profile Codex attribution, deep trace extraction, and host counters
# ---------------------------------------------------------------------------


class TestAwProfileCodex:
    def test_infer_host_and_driver_name_codex_and_negative_controls(self) -> None:
        # Recognized Codex driver ids, paths, and session formats
        for state, formats in (
            ({"driver": {"id": "codex"}}, []),
            ({"driver": {"id": "codex_runipd"}}, []),
            ({"driver": {"path": "/repo/agent_workflows/runners/codex.py"}}, []),
            ({"driver": {"path": "/repo/agent_workflows/codex_runipd.py"}}, []),
            ({}, ["codex"]),
        ):
            host = aw_profile._infer_host(state, formats)
            assert host == "codex", f"expected codex for {state!r}, {formats!r}"
            assert aw_profile._infer_driver_name(state, host) == "codex_runipd"

        # Negative control: unrelated path `/tmp/other/codex.py` stays "unknown"
        unrelated = {"driver": {"path": "/tmp/other/codex.py"}}
        assert aw_profile._infer_host(unrelated, []) == "unknown"
        assert aw_profile._infer_driver_name(unrelated, "unknown") == "unknown"

    def test_extract_run_trace_codex_deep_deidentified_and_token_accounting(
        self, tmp_path: Path
    ) -> None:
        runs_dir = tmp_path / "runs"
        salt = "a" * 64
        extra_events = [
            {
                "type": "thread.started",
                "thread_id": "019c0de0-0000-7000-8000-000000000002",
            },
            {"type": "turn.started"},
            {
                "type": "item.started",
                "item": {
                    "id": "cmd_1",
                    "type": "command_execution",
                    "command": "python3 -m pytest tests/test_secret.py -k SECRET_TOKEN_111",
                    "status": "in_progress",
                },
            },
            {
                "type": "item.completed",
                "item": {
                    "id": "cmd_1",
                    "type": "command_execution",
                    "command": "python3 -m pytest tests/test_secret.py -k SECRET_TOKEN_111",
                    "aggregated_output": "FAILED SECRET_STDOUT_PAYLOAD",
                    "exit_code": 1,
                    "status": "failed",
                },
            },
            {
                "type": "item.completed",
                "item": {
                    "id": "fc_1",
                    "type": "file_change",
                    "changes": [
                        {
                            "path": "/secret/private-org/codex-secret-repo/agent_workflows/secret_mod.py",
                            "kind": "update",
                        },
                        {
                            "path": "/secret/private-org/codex-secret-repo/tests/test_secret.py",
                            "kind": "update",
                        },
                    ],
                    "status": "completed",
                },
            },
            {
                "type": "item.completed",
                "item": {
                    "id": "mcp_1",
                    "type": "mcp_tool_call",
                    "server": "docs",
                    "tool": "lookup",
                    "arguments": {"query": "SECRET_MCP_QUERY_XYZ"},
                    "result": {"text": "SECRET_MCP_RESULT_XYZ"},
                    "status": "completed",
                },
            },
            {
                "type": "item.completed",
                "item": {
                    "id": "col_1",
                    "type": "collab_tool_call",
                    "tool": "spawn_agent",
                    "prompt": "SECRET_SUBAGENT_PROMPT_ABC",
                    "status": "completed",
                },
            },
            {
                "type": "turn.completed",
                "usage": {
                    "input_tokens": 1200,
                    "cached_input_tokens": 300,
                    "output_tokens": 250,
                },
            },
            {"type": "error", "message": "Top-level transient stream warning"},
            {"type": "turn.started"},
            {
                "type": "turn.failed",
                "error": {"message": "Simulated turn failure with SECRET_ERR_BODY"},
            },
        ]
        run_dir = _write_codex_run(
            runs_dir,
            "run-20261208T100000Z-8101",
            session_events=extra_events,
        )

        trace = aw_profile.extract_run_trace(run_dir, salt=salt)
        assert aw_profile.validate_trace(trace) == []

        assert trace["run"]["host"] == "codex"
        assert trace["run"]["driver"] == "codex_runipd"
        assert len(trace["attempts"]) == 1
        att = trace["attempts"][0]
        assert att["host_format"] == "codex"
        assert att["step_count"] == 2
        assert att["tool_call_count"] == 4
        assert att["tool_error_count"] == 1
        assert att["error_message_count"] == 2  # top-level error + turn.failed
        # Token accounting: input_tokens (1200) includes cached_input_tokens (300),
        # so uncached input is 900, cache_read is 300, output is 250, total is 1450.
        assert att["tokens_input"] == 900
        assert att["tokens_cache_read"] == 300
        assert att["tokens_output"] == 250
        assert att["tokens_total"] == 1450
        assert att["context_first"] == 1200
        assert att["context_max"] == 1200
        assert att["unique_files_edited"] == 2

        by_tool = {tc["tool_name"]: tc for tc in trace["tool_calls"]}
        assert set(by_tool) == {
            "command_execution",
            "file_change",
            "mcp_tool_call",
            "collab_tool_call",
        }
        assert by_tool["command_execution"]["tool_category"] == "shell"
        assert by_tool["command_execution"]["cmd_kind"] == "test"
        assert by_tool["command_execution"]["is_error"] is True
        assert by_tool["command_execution"]["error_class"] == "nonzero-exit"
        assert by_tool["file_change"]["tool_category"] == "edit"
        assert by_tool["file_change"]["target_file_id"].startswith("file:")
        assert by_tool["file_change"]["file_ext"] == ".py"
        assert by_tool["collab_tool_call"]["tool_category"] == "subagent"

        # Strict de-identification: no raw paths, prompts, or secret strings leak anywhere
        serialized = json.dumps(trace)
        for forbidden in (
            "private-org",
            "codex-secret-repo",
            "secret_mod.py",
            "test_secret.py",
            "SECRET_TOKEN_111",
            "SECRET_STDOUT_PAYLOAD",
            "SECRET_MCP_QUERY_XYZ",
            "SECRET_MCP_RESULT_XYZ",
            "SECRET_SUBAGENT_PROMPT_ABC",
            "SECRET_ERR_BODY",
        ):
            assert forbidden not in serialized

    def test_collect_pack_ingest_and_reporters_track_codex_host_counter(
        self, tmp_path: Path
    ) -> None:
        runs_dir = tmp_path / "runs-multi"
        _write_codex_run(runs_dir, "run-20261208T100000Z-8201", status="executed")
        _write_codex_run(runs_dir, "run-20261208T110000Z-8202", status="failed")

        # Also add a minimal non-codex ("other") run to check all host buckets
        other_dir = runs_dir / "run-20261208T120000Z-8203"
        other_dir.mkdir(parents=True, exist_ok=True)
        (other_dir / "state.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "run_id": "run-20261208T120000Z-8203",
                    "created_at": "2026-12-08T12:00:00Z",
                    "updated_at": "2026-12-08T12:01:00Z",
                    "repo": "/tmp/other-repo",
                    "driver": {"path": "/tmp/other/codex.py"},
                    "queue": [
                        {
                            "id6": "zz1111",
                            "setid": "otherset",
                            "order": 1,
                            "action": "execute",
                            "status": "executed",
                            "attempts": [],
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )

        cache_dir = tmp_path / "cache-multi"
        ansi_re = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")

        # 1. Human mode with --no-color shows `codex 2` in summary and non-TTY progress
        out_h, err_h = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out_h), contextlib.redirect_stderr(err_h):
            rc_h = aw_profile.main(
                [
                    "collect",
                    "--scan",
                    str(runs_dir),
                    "--cache-dir",
                    str(cache_dir),
                    "--no-color",
                ]
            )
        assert rc_h == 0, out_h.getvalue() + err_h.getvalue()
        assert "codex 2" in out_h.getvalue()
        assert "other 1" in out_h.getvalue()
        assert "codex=2" in err_h.getvalue()

        # 2. JSON mode exposes exact four-bucket hosts dict
        out_j, err_j = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out_j), contextlib.redirect_stderr(err_j):
            rc_j = aw_profile.main(
                [
                    "collect",
                    "--scan",
                    str(runs_dir),
                    "--cache-dir",
                    str(cache_dir),
                    "--json",
                ]
            )
        assert rc_j == 0, out_j.getvalue() + err_j.getvalue()
        assert err_j.getvalue() == ""
        payload = json.loads(out_j.getvalue())
        assert payload["hosts"] == {"agy": 0, "oc": 0, "codex": 2, "other": 1}
        assert payload["metrics"]["hosts"] == {
            "agy": 0,
            "oc": 0,
            "codex": 2,
            "other": 1,
        }

        # 3. TTY progress reporter renders `/codex 2`
        class _FakeTTY(io.StringIO):
            def isatty(self) -> bool:
                return True

        tty_out, tty_err = _FakeTTY(), _FakeTTY()
        with contextlib.redirect_stdout(tty_out), contextlib.redirect_stderr(tty_err):
            rc_t = aw_profile.main(
                [
                    "collect",
                    "--scan",
                    str(runs_dir),
                    "--cache-dir",
                    str(cache_dir),
                    "--rebuild",
                    "--color",
                ]
            )
        assert rc_t == 0
        assert "/codex 2" in ansi_re.sub("", tty_err.getvalue())

        # 4. Pack and ingest into a fresh cache preserves codex host counter
        bundle = tmp_path / "codex-bundle.tar.zst"
        aw_profile.pack_traces(cache_dir=cache_dir, out_path=bundle)
        ingest_cache = tmp_path / "cache-ingest"
        ingest_stats = aw_profile.ingest_bundles(
            [bundle], cache_dir=ingest_cache, batch="codex-test"
        )
        assert ingest_stats["added"] == 3
        assert ingest_stats["hosts"] == {"agy": 0, "oc": 0, "codex": 2, "other": 1}
