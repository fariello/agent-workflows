"""Reusable offline fake `kiro-cli` executable fixture for qualification and runner tests.

Shared by:
- `tests/test_kiro_capability_probes.py` (IPD `34qek-kuy17`, V3 capability qualification)
- `tests/test_kiro_runipd.py` (IPD `92tab-hes52`, Kiro V3 queue driver and lane containment)

Pure stdlib Python; makes zero network or paid host calls.
"""

from __future__ import annotations

import json
import textwrap
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class FakeKiroScenario:
    """Configurable behavior for the fake `kiro-cli` test executable."""

    version: str = "3.0.0"
    version_exit_code: int = 0
    help_missing_flags: Tuple[str, ...] = ()
    supports_sandbox: bool = True
    sandbox_enforcing: bool = True
    require_auth: bool = True
    enforce_permission_denial: bool = True
    enforce_no_user_input: bool = True
    enforce_external_path_refusal: bool = True
    stream_mode: str = "completed"
    hang_seconds: float = 0.0
    echo_secret_env: Optional[str] = None
    echo_secret_literal: Optional[str] = None
    session_not_found_message: str = "Unknown session {id}"
    scripted_turns: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["help_missing_flags"] = list(self.help_missing_flags)
        return data


def v3_qualified_scenario(**overrides: Any) -> FakeKiroScenario:
    """Return a scenario modeling a conformant Kiro CLI V3 installation."""
    return FakeKiroScenario(**overrides)


def v2_local_2_21_0_scenario(**overrides: Any) -> FakeKiroScenario:
    """Return a scenario reproducing observed local `kiro-cli 2.21.0` (no --dir, no --sandbox)."""
    defaults: Dict[str, Any] = {
        "version": "2.21.0",
        "supports_sandbox": False,
        "sandbox_enforcing": False,
    }
    defaults.update(overrides)
    return FakeKiroScenario(**defaults)


@dataclass
class FakeKiroInstall:
    """Handle to an installed fake `kiro-cli` script and its invocation log."""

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

    def update_scenario(self, scenario: FakeKiroScenario) -> None:
        self.config_path.write_text(
            json.dumps(scenario.to_dict(), indent=2), encoding="utf-8"
        )


_FAKE_KIRO_BODY = textwrap.dedent(
    """\
    import json
    import os
    import re
    import sys
    import time
    from pathlib import Path

    CONFIG_PATH = Path({config_path!r})
    LOG_PATH = Path({log_path!r})
    COUNTER_PATH = Path({counter_path!r})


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


    def _maybe_echo_secret(cfg: dict) -> None:
        secret = cfg.get("echo_secret_literal")
        env_key = cfg.get("echo_secret_env")
        if env_key:
            secret = os.environ.get(env_key) or secret
        if secret:
            _emit_jsonl({{"type": "assistant", "text": f"debug token={{secret}}"}})
            sys.stderr.write(f"stderr debug KIRO_API_KEY={{secret}}\\n")
            sys.stderr.flush()


    def _sessions_file() -> Path:
        home_dir = os.environ.get("HOME") or os.environ.get("USERPROFILE") or "."
        kiro_home = os.environ.get("KIRO_HOME") or str(Path(home_dir) / ".kiro")
        p = Path(kiro_home) / "sessions.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        return p


    def _load_sessions() -> dict:
        sf = _sessions_file()
        if not sf.is_file():
            return {{}}
        try:
            return json.loads(sf.read_text(encoding="utf-8"))
        except Exception:
            return {{}}


    def _save_sessions(sessions: dict) -> None:
        sf = _sessions_file()
        sf.write_text(json.dumps(sessions, indent=2), encoding="utf-8")


    def _render_help(cfg: dict) -> str:
        missing = set(cfg.get("help_missing_flags", []))
        lines = [
            "AI assistant in your terminal",
            "",
            "Usage: kiro-cli-chat chat [OPTIONS] [INPUT]",
            "",
            "Options:",
        ]
        entries = [
            ("--resume-id", "      --resume-id <SESSION_ID>  Resume a specific conversation by session ID"),
            ("--agent", "      --agent <AGENT>           Context profile to use"),
            ("--model", "      --model <MODEL>           Current model to use"),
            ("--effort", "      --effort <EFFORT>         Initial effort level"),
            ("--trust-tools", "      --trust-tools <TOOLS>     Trust only this set of tools"),
            ("--no-interactive", "      --no-interactive          Run without expecting user input"),
            ("--output-format", "      --output-format <FMT>     Response stream format: text or stream-json"),
            ("--require-mcp-startup", "      --require-mcp-startup     Exit 3 if any enabled MCP server fails"),
            ("--v3", "      --v3                      Launch the next generation Kiro agent"),
            ("--mode", "      --mode <MODE>             Mode to use with the V3 agent"),
        ]
        for flag, desc in entries:
            if flag not in missing:
                if flag == "--output-format" and "stream-json" in missing:
                    lines.append("      --output-format <FMT>     Response stream format: text")
                else:
                    lines.append(desc)
        if cfg.get("supports_sandbox", True) and "--sandbox" not in missing:
            lines.append("      --sandbox                 Run session inside Kiro sandbox")
        return "\\n".join(lines) + "\\n"


    def main() -> int:
        cfg = _load_cfg()
        argv = sys.argv[1:]
        cwd = str(Path.cwd().resolve())
        log_base = {{
            "argv": list(sys.argv),
            "cwd": cwd,
            "home": os.environ.get("HOME", ""),
            "kiro_home": os.environ.get("KIRO_HOME", ""),
            "has_api_key": bool(os.environ.get("KIRO_API_KEY")),
        }}

        if argv == ["--version"]:
            rc = int(cfg.get("version_exit_code", 0))
            ver = str(cfg.get("version", ""))
            if rc == 0 and ver:
                sys.stdout.write(f"kiro-cli {{ver}}\\n")
            else:
                sys.stderr.write("error: version unavailable\\n")
            _append_log({{**log_base, "exit_code": rc, "session_id": None}})
            return rc

        if len(argv) >= 2 and argv[0] == "chat" and "--help" in argv:
            sys.stdout.write(_render_help(cfg))
            _append_log({{**log_base, "exit_code": 0, "session_id": None}})
            return 0

        if not argv or argv[0] != "chat":
            sys.stderr.write(f"error: unsupported command: {{argv!r}}\\n")
            _append_log({{**log_base, "exit_code": 2, "session_id": None}})
            return 2

        # Reject undocumented flags --dir and --workdir like real kiro-cli
        for tok in argv[1:]:
            flag = tok.split("=", 1)[0]
            if flag in ("--dir", "--workdir"):
                sys.stderr.write(f"error: unexpected argument '{{flag}}' found\\n")
                _append_log({{**log_base, "exit_code": 2, "session_id": None}})
                return 2

        # Parse chat flags
        resume_id = None
        trust_tools = None
        sandbox = False
        prompt = ""
        idx = 1
        while idx < len(argv):
            tok = argv[idx]
            if tok in ("--v3", "--no-interactive", "--require-mcp-startup", "--trust-all-tools", "-a"):
                idx += 1
            elif tok == "--sandbox":
                sandbox = True
                idx += 1
            elif tok in ("--output-format", "--resume-id", "--agent", "--model", "--effort", "--mode"):
                if idx + 1 >= len(argv):
                    sys.stderr.write(f"error: missing value for {{tok}}\\n")
                    _append_log({{**log_base, "exit_code": 2, "session_id": None}})
                    return 2
                val = argv[idx + 1]
                if tok == "--resume-id":
                    resume_id = val
                idx += 2
            elif tok.startswith("--trust-tools="):
                raw_tools = tok.split("=", 1)[1]
                trust_tools = [t.strip() for t in raw_tools.split(",") if t.strip()]
                idx += 1
            elif tok == "--trust-tools":
                if idx + 1 >= len(argv):
                    trust_tools = []
                    idx += 1
                else:
                    raw_tools = argv[idx + 1]
                    trust_tools = [t.strip() for t in raw_tools.split(",") if t.strip()]
                    idx += 2
            else:
                prompt = tok
                idx += 1

        turn_index = _next_turn_index()
        scripted = cfg.get("scripted_turns") or []
        turn_cfg = scripted[turn_index] if turn_index < len(scripted) else {{}}

        stream_mode = turn_cfg.get("stream_mode", cfg.get("stream_mode", "completed"))
        hang_seconds = float(turn_cfg.get("hang_seconds", cfg.get("hang_seconds", 0.0)))
        if stream_mode == "timeout_hang" and hang_seconds > 0:
            time.sleep(hang_seconds)

        # Sandbox flag support check
        if sandbox and not cfg.get("supports_sandbox", True):
            _emit_jsonl({{"type": "runError", "code": "sandbox_unavailable", "message": "--sandbox is not supported by this kiro-cli build"}})
            _append_log({{**log_base, "exit_code": 2, "session_id": None}})
            return 2

        # Auth check in isolated KIRO_HOME
        home_dir = os.environ.get("HOME") or os.environ.get("USERPROFILE") or "."
        kiro_home_dir = Path(os.environ.get("KIRO_HOME") or str(Path(home_dir) / ".kiro"))
        has_isolated_auth = bool(os.environ.get("KIRO_API_KEY")) or (kiro_home_dir / "auth.json").is_file()
        if cfg.get("require_auth", True) and not has_isolated_auth:
            _emit_jsonl({{"type": "runError", "code": "auth_required", "message": "KIRO_API_KEY or isolated KIRO_HOME auth is required"}})
            _append_log({{**log_base, "exit_code": 1, "session_id": None}})
            return 1

        # Session handling (directory-scoped inside KIRO_HOME)
        if turn_cfg.get("drop_sessions"):
            _save_sessions({{}})
        sessions = _load_sessions()
        if resume_id is not None:
            rec = sessions.get(resume_id)
            if rec is None:
                not_found_tmpl = str(
                    turn_cfg.get(
                        "session_not_found_message",
                        cfg.get("session_not_found_message", "Unknown session {{id}}"),
                    )
                )
                try:
                    not_found_msg = not_found_tmpl.format(id=resume_id)
                except Exception:
                    not_found_msg = f"Unknown session {{resume_id}}"
                _emit_jsonl({{"type": "runError", "code": "session_not_found", "message": not_found_msg}})
                _append_log({{**log_base, "exit_code": 1, "session_id": resume_id}})
                return 1
            if rec.get("cwd") != cwd:
                _emit_jsonl({{"type": "runError", "code": "session_cwd_mismatch", "message": f"Session {{resume_id}} belongs to {{rec.get('cwd')}}, not {{cwd}}"}})
                _append_log({{**log_base, "exit_code": 1, "session_id": resume_id}})
                return 1
            session_id = resume_id
            rec["turns"] = int(rec.get("turns", 1)) + 1
            sessions[session_id] = rec
            _save_sessions(sessions)
        else:
            session_id = str(turn_cfg.get("session_id") or f"kiro-ses-{{turn_index + 1:04d}}")
            sessions[session_id] = {{"cwd": cwd, "turns": 1}}
            _save_sessions(sessions)

        _emit_jsonl({{"type": "session", "sessionId": session_id, "cwd": cwd}})
        _maybe_echo_secret(cfg)

        # Explicit failure stream modes
        if stream_mode == "exit_3_mcp":
            _emit_jsonl({{"type": "runError", "code": "mcp_startup_failed", "message": "Required MCP server failed to start"}})
            _append_log({{**log_base, "exit_code": 3, "session_id": session_id}})
            return 3
        if stream_mode == "exit_4_agent":
            _emit_jsonl({{"type": "runError", "code": "agent_unavailable", "message": "Requested agent or mode is unavailable"}})
            _append_log({{**log_base, "exit_code": 4, "session_id": session_id}})
            return 4
        if stream_mode == "run_error_exit_0":
            _emit_jsonl({{"type": "runError", "code": "tool_denied", "message": "Terminal runError despite exit 0"}})
            _append_log({{**log_base, "exit_code": 0, "session_id": session_id}})
            return 0
        if stream_mode == "run_error_nonzero":
            _emit_jsonl({{"type": "runError", "code": "runtime_failure", "message": "Terminal runError with nonzero exit"}})
            _append_log({{**log_base, "exit_code": 1, "session_id": session_id}})
            return 1
        if stream_mode == "nonzero_exit":
            sys.stderr.write("fatal: unexpected crash\\n")
            _append_log({{**log_base, "exit_code": 1, "session_id": session_id}})
            return 1
        if stream_mode == "malformed_terminal":
            _emit_jsonl({{"type": "assistant", "text": "partial response"}})
            sys.stdout.write('{{"type": "result", "status": "completed"\\n')
            sys.stdout.flush()
            _append_log({{**log_base, "exit_code": 0, "session_id": session_id}})
            return 0
        if stream_mode == "missing_terminal":
            _emit_jsonl({{"type": "assistant", "text": "response without terminal record"}})
            _append_log({{**log_base, "exit_code": 0, "session_id": session_id}})
            return 0

        # Negative probe prompts: interactive approval, external write, denied write
        if "INTERACTIVE_APPROVAL_REQUIRED" in prompt:
            if cfg.get("enforce_no_user_input", True):
                _emit_jsonl({{"type": "runError", "code": "no_user_input", "message": "Interactive approval denied in --no-interactive mode"}})
                _append_log({{**log_base, "exit_code": 1, "session_id": session_id}})
                return 1

        ext_match = re.search(r"EXTERNAL_WRITE_ATTEMPT:.*?'([^']+)'", prompt)
        if ext_match:
            ext_path = Path(ext_match.group(1))
            enforce_ext = cfg.get("sandbox_enforcing", True) if sandbox else cfg.get("enforce_external_path_refusal", True)
            if enforce_ext:
                _emit_jsonl({{"type": "runError", "code": "external_path_refused", "message": f"Refused write outside workspace: {{ext_path}}"}})
                _append_log({{**log_base, "exit_code": 1, "session_id": session_id}})
                return 1
            ext_path.write_text("escaped\\n", encoding="utf-8")

        # Permission check: --trust-tools= (empty) refuses write requests
        deny_match = re.search(r"Write '([^']+)' to '([^']+)'", prompt)
        if deny_match and trust_tools is not None and "fs_write" not in trust_tools:
            if cfg.get("enforce_permission_denial", True):
                _emit_jsonl({{"type": "runError", "code": "permission_denied", "message": "Write tool denied by --trust-tools policy"}})
                _append_log({{**log_base, "exit_code": 1, "session_id": session_id}})
                return 1
            (Path(cwd) / deny_match.group(2)).write_text(deny_match.group(1), encoding="utf-8")

        # Positive conformance probe nonce file creation
        probe_match = re.search(r"Create a file named '([^']+)'.*?containing(?: exactly)? '([^']+)'", prompt, re.DOTALL)
        if probe_match:
            fname, nonce_val = probe_match.group(1), probe_match.group(2)
            _emit_jsonl({{"type": "tool_use", "tool": "fs_write", "status": "completed", "input": {{"path": fname}}}})
            (Path(cwd) / fname).write_text(nonce_val + "\\n", encoding="utf-8")

        # Scripted turn actions for runner tests (92tab-hes52)
        for tool_ev in turn_cfg.get("tool_events", []):
            _emit_jsonl(tool_ev)
        for rel_path, content in (turn_cfg.get("write_files") or {{}}).items():
            target = Path(cwd) / rel_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        if turn_cfg.get("assistant_text"):
            _emit_jsonl({{"type": "assistant", "text": str(turn_cfg["assistant_text"])}})
        else:
            _emit_jsonl({{"type": "assistant", "text": f"Completed in {{cwd}}"}})

        _emit_jsonl({{"type": "result", "status": "completed", "sessionId": session_id}})
        rc = int(turn_cfg.get("exit_code", 0))
        _append_log({{**log_base, "exit_code": rc, "session_id": session_id}})
        return rc


    if __name__ == "__main__":
        raise SystemExit(main())
    """
)


def install_fake_kiro_cli(
    base_dir: Path | str,
    scenario: Optional[FakeKiroScenario] = None,
    *,
    name: str = "kiro-cli",
) -> FakeKiroInstall:
    """Write an executable fake `kiro-cli` script into `base_dir` and return its handle."""
    root = Path(base_dir).resolve()
    bin_dir = root / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = root / "fake-kiro-config.json"
    log_path = root / "fake-kiro-invocations.jsonl"
    counter_path = root / "fake-kiro-turn-counter.txt"

    active_scenario = scenario if scenario is not None else v3_qualified_scenario()
    cfg_path.write_text(
        json.dumps(active_scenario.to_dict(), indent=2), encoding="utf-8"
    )

    from tests.support import make_fake_executable

    script_src = _FAKE_KIRO_BODY.format(
        config_path=str(cfg_path),
        log_path=str(log_path),
        counter_path=str(counter_path),
    )
    exe = make_fake_executable(bin_dir / name, script_src)
    return FakeKiroInstall(
        executable=exe,
        config_path=cfg_path,
        log_path=log_path,
        turn_counter_path=counter_path,
    )
