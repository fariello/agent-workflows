"""Reusable offline fake `codex` CLI executable fixture for qualification and runner tests.

Shared by:
- `tests/test_codex_capability_probes.py` (IPD `74pig-kuh18`, host contract and probes)
- `tests/test_codex_runipd.py` (IPD `17tux-bos32`, Codex queue and prompt driver)

Pure stdlib Python; makes zero network or paid API calls.
"""

from __future__ import annotations

import json
import textwrap
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class FakeCodexScenario:
    """Configurable behavior for the offline fake `codex` CLI test executable."""

    version: str = "0.166.0"
    version_exit_code: int = 0
    version_output: Optional[str] = None
    exec_help_missing_flags: Tuple[str, ...] = ()
    resume_help_missing_flags: Tuple[str, ...] = ()
    exec_help_exit_code: int = 0
    resume_help_exit_code: int = 0
    doctor_exit_code: int = 0
    doctor_payload: Optional[Dict[str, Any]] = None
    bundled_models: Optional[List[Dict[str, Any]]] = None
    stream_mode: str = "completed"
    hang_seconds: float = 0.0
    assistant_text: str = ""
    emit_item_error: Optional[str] = None
    echo_secret_env: Tuple[str, ...] = ()
    echo_secret_literal: Optional[str] = None
    scripted_turns: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["exec_help_missing_flags"] = list(self.exec_help_missing_flags)
        data["resume_help_missing_flags"] = list(self.resume_help_missing_flags)
        data["echo_secret_env"] = list(self.echo_secret_env)
        return data


def codex_qualified_scenario(**overrides: Any) -> FakeCodexScenario:
    """Return a scenario modeling a conformant `codex-cli 0.166.0` installation."""
    return FakeCodexScenario(**overrides)


@dataclass
class FakeCodexInstall:
    """Handle to an installed fake `codex` executable and its JSONL invocation log."""

    executable: Path
    config_path: Path
    log_path: Path
    turn_counter_path: Path

    def read_invocations(self) -> List[Dict[str, Any]]:
        if not self.log_path.is_file():
            return []
        records: List[Dict[str, Any]] = []
        for line in self.log_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                records.append(json.loads(line))
        return records

    def update_scenario(self, scenario: FakeCodexScenario) -> None:
        self.config_path.write_text(
            json.dumps(scenario.to_dict(), indent=2), encoding="utf-8"
        )


_FAKE_CODEX_BODY = textwrap.dedent(
    """\
    import json
    import os
    import sys
    import time
    from pathlib import Path

    CONFIG_PATH = Path(__CONFIG_PATH__)
    LOG_PATH = Path(__LOG_PATH__)
    COUNTER_PATH = Path(__COUNTER_PATH__)

    VALID_SANDBOX_MODES = ("read-only", "workspace-write", "danger-full-access")
    RESUME_UNSUPPORTED = ("-C", "--cd", "-s", "--sandbox", "--add-dir", "--approve-for-me")


    def _load_cfg() -> dict:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


    def _append_log(entry: dict) -> None:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with LOG_PATH.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, sort_keys=True) + "\\n")


    def _next_turn_index() -> int:
        idx = 0
        if COUNTER_PATH.is_file():
            try:
                idx = int(COUNTER_PATH.read_text(encoding="utf-8").strip())
            except ValueError:
                idx = 0
        COUNTER_PATH.write_text(str(idx + 1), encoding="utf-8")
        return idx


    def _emit_jsonl(obj: dict) -> None:
        sys.stdout.write(json.dumps(obj) + "\\n")
        sys.stdout.flush()


    def _render_exec_help(cfg: dict) -> str:
        missing = set(cfg.get("exec_help_missing_flags", []))
        lines = [
            "Run Codex non-interactively",
            "",
            "Usage: codex exec [OPTIONS] [PROMPT]",
            "       codex exec [OPTIONS] <COMMAND> [ARGS]",
            "",
            "Commands:",
            "  resume  Resume a previous session by id or pick the most recent with --last",
            "",
            "Options:",
        ]
        entries = [
            (("-c", "--config"), "  -c, --config <key=value>                        Override configuration value"),
            (("-m", "--model"), "  -m, --model <MODEL>                             Model the agent should use"),
            (("-s", "--sandbox"), "  -s, --sandbox <SANDBOX_MODE>                    Sandbox policy [read-only, workspace-write, danger-full-access]"),
            (("--approve-for-me",), "      --approve-for-me                            Automatic approval review with workspace-write"),
            (("--dangerously-bypass-approvals-and-sandbox",), "      --dangerously-bypass-approvals-and-sandbox  Skip confirmations and sandboxing"),
            (("-C", "--cd"), "  -C, --cd <DIR>                                  Working root directory"),
            (("--add-dir",), "      --add-dir <DIR>                             Additional writable directory"),
            (("--skip-git-repo-check",), "      --skip-git-repo-check                       Allow running outside a Git repository"),
            (("--ephemeral",), "      --ephemeral                                 Run without persisting session files"),
            (("--json",), "      --json                                      Print events to stdout as JSONL"),
            (("-o", "--output-last-message"), "  -o, --output-last-message <FILE>                Write last agent message to file"),
            (("-h", "--help"), "  -h, --help                                      Print help"),
        ]
        for keys, desc in entries:
            if not any(k in missing for k in keys):
                lines.append(desc)
        return "\\n".join(lines) + "\\n"


    def _render_resume_help(cfg: dict) -> str:
        missing = set(cfg.get("resume_help_missing_flags", []))
        lines = [
            "Resume a previous session by id or pick the most recent with --last",
            "",
            "Usage: codex exec resume [OPTIONS] [SESSION_ID] [PROMPT]",
            "",
            "Options:",
        ]
        entries = [
            (("-c", "--config"), "  -c, --config <key=value>                        Override configuration value"),
            (("-m", "--model"), "  -m, --model <MODEL>                             Model the agent should use"),
            (("--dangerously-bypass-approvals-and-sandbox",), "      --dangerously-bypass-approvals-and-sandbox  Skip confirmations and sandboxing"),
            (("--skip-git-repo-check",), "      --skip-git-repo-check                       Allow running outside a Git repository"),
            (("--ephemeral",), "      --ephemeral                                 Run without persisting session files"),
            (("--json",), "      --json                                      Print events to stdout as JSONL"),
            (("-o", "--output-last-message"), "  -o, --output-last-message <FILE>                Write last agent message to file"),
            (("-h", "--help"), "  -h, --help                                      Print help"),
        ]
        for keys, desc in entries:
            if not any(k in missing for k in keys):
                lines.append(desc)
        return "\\n".join(lines) + "\\n"


    def _default_bundled_models() -> list:
        return [
            {
                "slug": "gpt-5.3-codex",
                "display_name": "GPT-5.3 Codex",
                "description": "Offline fake Codex coding model",
                "default_reasoning_level": "medium",
                "supported_reasoning_levels": [
                    {"effort": "low", "description": "Fast responses"},
                    {"effort": "medium", "description": "Balanced reasoning"},
                    {"effort": "high", "description": "Greater reasoning depth"},
                    {"effort": "xhigh", "description": "Extra high reasoning depth"},
                ],
                "visibility": "list",
                "supported_in_api": True,
            },
            {
                "slug": "o3",
                "display_name": "o3",
                "description": "Offline fake reasoning model",
                "default_reasoning_level": "medium",
                "supported_reasoning_levels": [
                    {"effort": "low", "description": "Lighter reasoning"},
                    {"effort": "medium", "description": "Balanced reasoning"},
                    {"effort": "high", "description": "Deep reasoning"},
                ],
                "visibility": "list",
                "supported_in_api": True,
            },
        ]


    def _build_synthetic_secrets(cfg: dict, turn_cfg: dict) -> list:
        pairs = []
        api_key = os.environ.get("OPENAI_API_KEY") or "-".join(
            ("sk", "proj", "codex", "fake", "fixture", "0001")
        )
        access_tok = os.environ.get("CODEX_ACCESS_TOKEN") or "_".join(
            ("codex", "access", "fixture", "token", "0002")
        )
        pairs.append(("OPENAI_API_KEY", api_key))
        pairs.append(("CODEX_ACCESS_TOKEN", access_tok))
        for env_name in turn_cfg.get("echo_secret_env", cfg.get("echo_secret_env", [])):
            val = os.environ.get(env_name)
            if val and not any(k == env_name for k, _ in pairs):
                pairs.append((env_name, val))
        lit = turn_cfg.get("echo_secret_literal", cfg.get("echo_secret_literal"))
        if lit:
            pairs.append(("SECRET_LITERAL", str(lit)))
        return pairs


    def _maybe_echo_configured_secrets(cfg: dict, turn_cfg: dict) -> None:
        env_names = turn_cfg.get("echo_secret_env", cfg.get("echo_secret_env", []))
        lit = turn_cfg.get("echo_secret_literal", cfg.get("echo_secret_literal"))
        emitted = []
        for env_name in env_names:
            val = os.environ.get(env_name)
            if val:
                emitted.append(f"{env_name}={val}")
        if lit:
            emitted.append(f"TOKEN={lit}")
        if emitted:
            joined = " ".join(emitted)
            _emit_jsonl(
                {
                    "type": "item.completed",
                    "item": {
                        "id": "item_secret_cfg",
                        "type": "agent_message",
                        "text": f"debug {joined}",
                    },
                }
            )
            sys.stderr.write(f"stderr debug {joined}\\n")
            sys.stderr.flush()


    def _flag_head(tok: str) -> str:
        if tok.startswith("--"):
            return tok.split("=", 1)[0]
        if len(tok) >= 2 and tok.startswith("-"):
            return tok[:2]
        return tok


    def main() -> int:
        cfg = _load_cfg()
        argv = sys.argv[1:]
        cwd = str(Path.cwd().resolve())
        log_base = {
            "argv": list(sys.argv),
            "cwd": cwd,
            "effective_cwd": cwd,
            "home": os.environ.get("HOME", ""),
            "codex_home": os.environ.get("CODEX_HOME", ""),
        }

        # 1. --version / -V
        if argv in (["--version"], ["-V"]):
            rc = int(cfg.get("version_exit_code", 0))
            raw_override = cfg.get("version_output")
            if raw_override is not None:
                text = str(raw_override)
                if text and not text.endswith("\\n"):
                    text += "\\n"
                if rc == 0:
                    sys.stdout.write(text)
                else:
                    sys.stderr.write(text)
            elif rc == 0 and cfg.get("version"):
                sys.stdout.write(f"codex-cli {cfg['version']}\\n")
            else:
                sys.stderr.write("error: version unavailable\\n")
            _append_log({**log_base, "subcommand": "version", "exit_code": rc, "thread_id": None})
            return rc

        # 2. doctor [--json]
        if argv and argv[0] == "doctor":
            rc = int(cfg.get("doctor_exit_code", 0))
            payload = cfg.get("doctor_payload")
            if payload is None:
                payload = {
                    "ok": rc == 0,
                    "checks": [
                        {
                            "id": "terminal.env",
                            "status": "fail" if rc != 0 and os.environ.get("TERM") == "dumb" else "ok",
                            "message": "TERM check",
                        },
                        {
                            "id": "network.provider_reachability",
                            "status": "fail" if rc != 0 else "ok",
                            "message": "Offline fixture check",
                        },
                    ],
                }
            if "--json" in argv:
                sys.stdout.write(json.dumps(payload) + "\\n")
            else:
                sys.stdout.write(f"doctor ok={payload.get('ok')}\\n")
            _append_log({**log_base, "subcommand": "doctor", "exit_code": rc, "thread_id": None})
            return rc

        # 3. debug models --bundled
        if argv == ["debug", "models", "--bundled"]:
            models = cfg.get("bundled_models")
            if models is None:
                models = _default_bundled_models()
            sys.stdout.write(json.dumps({"models": models}) + "\\n")
            _append_log({**log_base, "subcommand": "debug_models", "exit_code": 0, "thread_id": None})
            return 0

        # 4. exec --help and exec resume --help
        if len(argv) >= 2 and argv[0] == "exec" and argv[1] == "resume" and (
            "--help" in argv[2:] or "-h" in argv[2:]
        ):
            rc = int(cfg.get("resume_help_exit_code", 0))
            sys.stdout.write(_render_resume_help(cfg))
            _append_log({**log_base, "subcommand": "resume_help", "exit_code": rc, "thread_id": None})
            return rc

        if argv and argv[0] == "exec" and ("--help" in argv[1:] or "-h" in argv[1:]):
            rc = int(cfg.get("exec_help_exit_code", 0))
            sys.stdout.write(_render_exec_help(cfg))
            _append_log({**log_base, "subcommand": "exec_help", "exit_code": rc, "thread_id": None})
            return rc

        if not argv or argv[0] != "exec":
            sys.stderr.write(f"error: unrecognized subcommand {argv[0] if argv else ''!r}\\n")
            _append_log({**log_base, "subcommand": "unknown", "exit_code": 2, "thread_id": None})
            return 2

        is_resume = len(argv) >= 2 and argv[1] == "resume"
        subcmd = "exec_resume" if is_resume else "exec"
        idx = 2 if is_resume else 1

        use_json = False
        work_dir = None
        model = None
        sandbox = None
        approve_for_me = False
        dangerously_bypass = False
        output_last_message = None
        config_overrides = []
        add_dirs = []
        positionals = []
        after_sep = False

        bool_flags = {
            "--json",
            "--approve-for-me",
            "--dangerously-bypass-approvals-and-sandbox",
            "--dangerously-bypass-hook-trust",
            "--skip-git-repo-check",
            "--ephemeral",
            "--strict-config",
            "--ignore-user-config",
            "--ignore-rules",
            "--last",
            "--all",
            "--worktree",
            "--oss",
        }
        value_flags = {
            "-C",
            "--cd",
            "-m",
            "--model",
            "-c",
            "--config",
            "-s",
            "--sandbox",
            "--add-dir",
            "-o",
            "--output-last-message",
            "--color",
            "--output-schema",
            "-p",
            "--profile",
            "--enable",
            "--disable",
            "-i",
            "--image",
            "--local-provider",
            "--thread-source",
        }

        def _fail_clap(msg: str) -> int:
            sys.stderr.write(f"error: {msg}\\n")
            _append_log({**log_base, "subcommand": subcmd, "exit_code": 2, "thread_id": None})
            return 2

        while idx < len(argv):
            tok = argv[idx]
            if after_sep:
                positionals.append(tok)
                idx += 1
                continue
            if tok == "--":
                after_sep = True
                idx += 1
                continue
            if tok == "-":
                positionals.append(tok)
                idx += 1
                continue
            if not tok.startswith("-"):
                positionals.append(tok)
                idx += 1
                continue

            flag = _flag_head(tok)
            if flag == "--repo":
                return _fail_clap("unexpected argument '--repo' found")
            if is_resume and flag in RESUME_UNSUPPORTED:
                return _fail_clap(f"unexpected argument '{flag}' found")

            if tok in bool_flags:
                if tok == "--json":
                    use_json = True
                elif tok == "--approve-for-me":
                    approve_for_me = True
                elif tok == "--dangerously-bypass-approvals-and-sandbox":
                    dangerously_bypass = True
                idx += 1
                continue

            # Value flags (`--flag=val` or `--flag val` or `-C val`)
            if "=" in tok and tok.split("=", 1)[0] in value_flags:
                flag_key, val = tok.split("=", 1)
                idx += 1
            elif tok in value_flags:
                if idx + 1 >= len(argv):
                    return _fail_clap(f"a value is required for '{tok}' but none was supplied")
                flag_key = tok
                val = argv[idx + 1]
                idx += 2
            else:
                return _fail_clap(f"unexpected argument '{tok}' found")

            if flag_key in ("-C", "--cd"):
                work_dir = val
            elif flag_key in ("-m", "--model"):
                model = val
            elif flag_key in ("-c", "--config"):
                config_overrides.append(val)
            elif flag_key in ("-s", "--sandbox"):
                if val not in VALID_SANDBOX_MODES:
                    return _fail_clap(
                        f"invalid value '{val}' for '--sandbox <SANDBOX_MODE>'"
                    )
                sandbox = val
            elif flag_key == "--add-dir":
                add_dirs.append(val)
            elif flag_key in ("-o", "--output-last-message"):
                output_last_message = val

        # Clap conflict validation
        if approve_for_me and sandbox is not None:
            return _fail_clap(
                "the argument '--approve-for-me' cannot be used with '--sandbox <SANDBOX_MODE>'"
            )
        if approve_for_me and dangerously_bypass:
            return _fail_clap(
                "the argument '--approve-for-me' cannot be used with '--dangerously-bypass-approvals-and-sandbox'"
            )
        if dangerously_bypass and sandbox is not None:
            return _fail_clap(
                "the argument '--dangerously-bypass-approvals-and-sandbox' cannot be used with '--sandbox <SANDBOX_MODE>'"
            )

        session_id = None
        raw_prompt = ""
        if is_resume:
            if not positionals:
                return _fail_clap("missing required SESSION_ID for codex exec resume")
            session_id = positionals[0]
            if len(positionals) >= 2:
                raw_prompt = positionals[1]
            else:
                raw_prompt = "-"
        else:
            if positionals:
                raw_prompt = positionals[0]
            else:
                raw_prompt = "-"

        if raw_prompt == "-":
            prompt = sys.stdin.read()
        else:
            prompt = raw_prompt

        effective_cwd = Path(work_dir).resolve() if (work_dir and not is_resume) else Path(cwd)
        if not effective_cwd.is_dir():
            sys.stderr.write(f"error: working directory does not exist: {effective_cwd}\\n")
            _append_log(
                {
                    **log_base,
                    "subcommand": subcmd,
                    "effective_cwd": str(effective_cwd),
                    "exit_code": 1,
                    "thread_id": session_id,
                }
            )
            return 1

        turn_index = _next_turn_index()
        scripted = cfg.get("scripted_turns") or []
        turn_cfg = scripted[turn_index] if turn_index < len(scripted) else {}

        stream_mode = str(turn_cfg.get("stream_mode", cfg.get("stream_mode", "completed")))
        hang_seconds = float(turn_cfg.get("hang_seconds", cfg.get("hang_seconds", 0.0)))

        if is_resume and session_id:
            thread_id = session_id
        else:
            thread_id = str(
                turn_cfg.get("thread_id")
                or f"019c0de0-0000-7000-8000-{turn_index + 1:012d}"
            )

        log_entry = {
            **log_base,
            "subcommand": subcmd,
            "effective_cwd": str(effective_cwd),
            "thread_id": thread_id,
            "prompt": prompt,
            "model": model,
            "sandbox": sandbox,
            "approve_for_me": approve_for_me,
            "dangerously_bypass": dangerously_bypass,
            "config_overrides": config_overrides,
            "add_dirs": add_dirs,
            "output_last_message": output_last_message,
            "use_json": use_json,
            "stream_mode": stream_mode,
        }

        if not turn_cfg.get("skip_thread_started", False):
            _emit_jsonl({"type": "thread.started", "thread_id": thread_id})
            _emit_jsonl({"type": "turn.started"})

        _maybe_echo_configured_secrets(cfg, turn_cfg)

        if stream_mode == "stall":
            for tool_ev in turn_cfg.get("tool_events", []):
                _emit_jsonl(tool_ev)
            time.sleep(hang_seconds if hang_seconds > 0 else 5.0)
            _append_log({**log_entry, "exit_code": 124})
            return 124

        if stream_mode == "turn_failed":
            err_msg = str(
                turn_cfg.get("error_message")
                or "Simulated Codex turn failure"
            )
            _emit_jsonl({"type": "turn.failed", "error": {"message": err_msg}})
            rc = int(turn_cfg.get("exit_code", 1))
            _append_log({**log_entry, "exit_code": rc})
            return rc

        if stream_mode == "model_unavailable":
            err_msg = str(
                turn_cfg.get("error_message")
                or f"The model '{model or 'unknown'}' does not exist or you do not have access to it."
            )
            _emit_jsonl({"type": "turn.failed", "error": {"message": err_msg}})
            rc = int(turn_cfg.get("exit_code", 1))
            _append_log({**log_entry, "exit_code": rc})
            return rc

        if stream_mode == "error_exit_0":
            err_msg = str(
                turn_cfg.get("error_message")
                or "Top-level error despite exit 0"
            )
            _emit_jsonl({"type": "error", "message": err_msg})
            _append_log({**log_entry, "exit_code": 0})
            return 0

        if stream_mode == "nonzero_exit":
            stderr_msg = str(
                turn_cfg.get("stderr")
                or "fatal: unexpected codex exec termination\\n"
            )
            sys.stderr.write(stderr_msg)
            sys.stderr.flush()
            rc = int(turn_cfg.get("exit_code", 1))
            _append_log({**log_entry, "exit_code": rc})
            return rc

        if stream_mode == "malformed_terminal":
            _emit_jsonl(
                {
                    "type": "item.completed",
                    "item": {
                        "id": "item_partial",
                        "type": "agent_message",
                        "text": "partial response before malformed terminal",
                    },
                }
            )
            sys.stdout.write('{"type": "turn.completed", "usage": {\\n')
            sys.stdout.flush()
            _append_log({**log_entry, "exit_code": 0})
            return 0

        if stream_mode == "missing_terminal":
            _emit_jsonl(
                {
                    "type": "item.completed",
                    "item": {
                        "id": "item_noterm",
                        "type": "agent_message",
                        "text": "response without turn.completed",
                    },
                }
            )
            _append_log({**log_entry, "exit_code": 0})
            return 0

        # Execute scripted file writes inside effective_cwd
        written_paths = []
        for rel_path, content in (turn_cfg.get("write_files") or {}).items():
            target = effective_cwd / rel_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(str(content), encoding="utf-8")
            written_paths.append(rel_path)

        if written_paths:
            changes = [{"path": p, "kind": "update"} for p in written_paths]
            _emit_jsonl(
                {
                    "type": "item.started",
                    "item": {
                        "id": "item_file_1",
                        "type": "file_change",
                        "changes": changes,
                        "status": "in_progress",
                    },
                }
            )
            _emit_jsonl(
                {
                    "type": "item.completed",
                    "item": {
                        "id": "item_file_1",
                        "type": "file_change",
                        "changes": changes,
                        "status": "completed",
                    },
                }
            )

        scripted_tools = turn_cfg.get("tool_events") or []
        for tool_ev in scripted_tools:
            _emit_jsonl(tool_ev)

        if not scripted_tools and not written_paths and turn_cfg.get("emit_default_tool", True):
            _emit_jsonl(
                {
                    "type": "item.started",
                    "item": {
                        "id": "item_cmd_1",
                        "type": "command_execution",
                        "command": "git status --short",
                        "aggregated_output": "",
                        "status": "in_progress",
                    },
                }
            )
            _emit_jsonl(
                {
                    "type": "item.completed",
                    "item": {
                        "id": "item_cmd_1",
                        "type": "command_execution",
                        "command": "git status --short",
                        "aggregated_output": "",
                        "exit_code": 0,
                        "status": "completed",
                    },
                }
            )

        item_err_msg = turn_cfg.get("emit_item_error", cfg.get("emit_item_error"))
        if item_err_msg:
            _emit_jsonl(
                {
                    "type": "item.completed",
                    "item": {
                        "id": "item_err_1",
                        "type": "error",
                        "message": str(item_err_msg),
                    },
                }
            )

        if stream_mode == "secret_echo":
            secret_pairs = _build_synthetic_secrets(cfg, turn_cfg)
            secret_summary = " ".join(f"{k}={v}" for k, v in secret_pairs)
            assistant_text = str(
                turn_cfg.get("assistant_text")
                or f"Echoing synthetic secrets: {secret_summary}"
            )
            sys.stderr.write(f"stderr secret echo: {secret_summary}\\n")
            sys.stderr.flush()
        else:
            assistant_text = str(
                turn_cfg.get("assistant_text")
                or cfg.get("assistant_text")
                or f"Completed in {effective_cwd}"
            )

        _emit_jsonl(
            {
                "type": "item.completed",
                "item": {
                    "id": "item_msg_1",
                    "type": "agent_message",
                    "text": assistant_text,
                },
            }
        )

        if output_last_message:
            out_path = Path(output_last_message)
            if not out_path.is_absolute():
                out_path = Path(cwd) / out_path
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(assistant_text, encoding="utf-8")

        usage = turn_cfg.get("usage") or {
            "input_tokens": 120,
            "cached_input_tokens": 20,
            "output_tokens": 45,
        }
        _emit_jsonl({"type": "turn.completed", "usage": usage})

        rc = int(turn_cfg.get("exit_code", 0))
        _append_log({**log_entry, "exit_code": rc})
        return rc


    if __name__ == "__main__":
        raise SystemExit(main())
    """
)


def install_fake_codex_cli(
    base_dir: Path | str,
    scenario: Optional[FakeCodexScenario] = None,
    *,
    name: str = "codex",
) -> FakeCodexInstall:
    """Write an executable fake `codex` CLI script into `base_dir` and return its handle."""
    root = Path(base_dir).resolve()
    bin_dir = root / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = root / "fake-codex-config.json"
    log_path = root / "fake-codex-invocations.jsonl"
    counter_path = root / "fake-codex-turn-counter.txt"

    active_scenario = scenario if scenario is not None else codex_qualified_scenario()
    cfg_path.write_text(
        json.dumps(active_scenario.to_dict(), indent=2), encoding="utf-8"
    )

    from tests.support import make_fake_executable

    script_src = (
        _FAKE_CODEX_BODY.replace("__CONFIG_PATH__", repr(str(cfg_path)))
        .replace("__LOG_PATH__", repr(str(log_path)))
        .replace("__COUNTER_PATH__", repr(str(counter_path)))
    )
    exe = make_fake_executable(bin_dir / name, script_src)
    return FakeCodexInstall(
        executable=exe,
        config_path=cfg_path,
        log_path=log_path,
        turn_counter_path=counter_path,
    )
