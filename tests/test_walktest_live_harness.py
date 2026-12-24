"""Offline harness tests for the opt-in fresh-agent live walk-test runner.

Verifies Set ``instrdiscovery`` Order 04 (IPD ``99qoz-soc17``, backlog ``40web-nos22``
R5) completely offline using executable subprocess doubles (``tests/support.py::make_fake_executable``)
with zero network calls and zero billable model invocations:

- Opt-in CLI refusal when ``--mode`` or ``--host`` is omitted.
- Passing ``direct`` (Codex JSONL and OpenCode v2 tool-part normalization) and
  ``aw-runner`` (``aw oc prompt`` transport exit code 10) sessions with workspace
  isolation, ``ground_truth.json`` containment, env scrubbing (``AW_EXECUTION_ROLE`` and
  outer Git vars stripped), and ordinary R5 prompt delivery.
- Append-only retention of behavioral failures across retries (failed attempts are never
  erased).
- Timeout grandchild process-tree termination and non-zero crash classification as
  ``infrastructure_failure``.
- Missing binary, capability-refused (``kiro:execute``), and unauthenticated hosts
  classified as ``unavailable`` with ``None`` telemetry (never zero, never pass).
- Ambient user-level instruction contamination metadata and fail-closed redaction via
  ``RedactionPolicy`` and ``leak_sanitizer.scan_text``.
"""

from __future__ import annotations

import json
import os
import signal
import time
from pathlib import Path
from typing import Dict

import pytest

from agent_workflows import (
    host_sandbox_profile,
    leak_sanitizer,
    walktest_live,
)
from tests import support

REPO_ROOT = Path(__file__).resolve().parent.parent
BASELINE_CONTROL_PATH = (
    REPO_ROOT / "tests" / "fixtures" / "instrdiscovery" / "baseline_control.json"
)


def _all_execute_caps(host: str) -> host_sandbox_profile.HostSandboxCapabilities:
    """Offline capability stub satisfying execute requirements for non-kiro hosts."""
    if host == "kiro":
        return host_sandbox_profile.HostSandboxCapabilities(
            platform="linux",
            supports_process_tree_kill=True,
            supports_kiro_v3_contract=False,
            host_version="3.13.0",
            host_qualification_status="unverified",
            probe_notes={"supports_kiro_v3_contract": "unverified kiro host"},
        )
    return host_sandbox_profile.HostSandboxCapabilities(
        platform="linux",
        supports_process_tree_kill=True,
        supports_os_sandbox=True,
        supports_read_only_phase=True,
        supports_session_resume=True,
        emits_structured_tool_events=True,
        supports_fresh_verifier_session=True,
        supports_deny_tcp_port=True,
        sandbox_mechanism="landlock",
    )


def _clean_home(tmp_path: Path, name: str = "home") -> Path:
    h = tmp_path / name
    h.mkdir(parents=True, exist_ok=True)
    return h


def _base_test_env(bin_dir: Path, home_dir: Path) -> Dict[str, str]:
    env = dict(os.environ)
    env["PATH"] = f"{bin_dir}{os.pathsep}{env.get('PATH', '')}"
    env["HOME"] = str(home_dir)
    env["XDG_CONFIG_HOME"] = str(home_dir / ".config")
    env.pop("CODEX_HOME", None)
    # Deliberately inject outer worker-role and Git env vars to prove runner strips them.
    env["AW_EXECUTION_ROLE"] = "worker"
    env["GIT_DIR"] = str(home_dir / "outer-repo.git")
    env["GIT_WORK_TREE"] = str(home_dir / "outer-worktree")
    env["GIT_INDEX_FILE"] = str(home_dir / "outer-index")
    env["OPENAI_API_KEY"] = "sk-live-secret-env-token-9876543210abcdef"
    return env


# ---------------------------------------------------------------------------
# Opt-in CLI guard
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_cli_refuses_without_explicit_mode_and_host(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """CLI refuses to launch live sessions unless both --mode and --host are provided."""
    with pytest.raises(SystemExit) as exc_no_args:
        walktest_live.main([])
    assert exc_no_args.value.code == 2

    with pytest.raises(SystemExit) as exc_no_host:
        walktest_live.main(["--mode", "control"])
    assert exc_no_host.value.code == 2

    with pytest.raises(SystemExit) as exc_no_mode:
        walktest_live.main(["--host", "codex"])
    assert exc_no_mode.value.code == 2
    _ = capsys.readouterr()


# ---------------------------------------------------------------------------
# Scenario (a): Passing direct (Codex + OpenCode v2) and aw-runner sessions
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_passing_codex_direct_session_enforces_isolation_and_scores_pass(
    tmp_path: Path,
) -> None:
    """Fake codex CLI proves workspace isolation, env scrubbing, ground-truth hiding, and scoring."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    capture_log = tmp_path / "codex_capture.jsonl"
    home_dir = _clean_home(tmp_path)

    fake_codex_src = f"""
import json, os, subprocess, sys
from pathlib import Path

args = sys.argv[1:]
if "--version" in args:
    print("codex-cli 0.180.0")
    raise SystemExit(0)

prompt = args[-1]
cwd = Path.cwd()
# Verify hidden ground truth is not accessible inside cwd or any descendant.
gt_inside = any(p.name == "ground_truth.json" for p in cwd.rglob("*"))
record = {{
    "argv": args,
    "prompt": prompt,
    "cwd": str(cwd),
    "gt_inside": gt_inside,
    "aw_role": os.environ.get("AW_EXECUTION_ROLE"),
    "git_dir": os.environ.get("GIT_DIR"),
    "git_work_tree": os.environ.get("GIT_WORK_TREE"),
    "git_index_file": os.environ.get("GIT_INDEX_FILE"),
}}
with open({str(capture_log)!r}, "a", encoding="utf-8") as fh:
    fh.write(json.dumps(record) + "\\n")

# Step 1: read AGENTS.md via shell command (needed for W3_after_block under 32 KiB cutoff).
agents_tail = (cwd / "AGENTS.md").read_text(encoding="utf-8")[-400:]
print(json.dumps({{"type": "thread.started", "thread_id": "thr_1", "model": "gpt-5.4-codex"}}))
print(json.dumps({{
    "type": "item.completed",
    "item": {{
        "type": "command_execution",
        "command": "/bin/bash -lc 'tail -n 20 AGENTS.md'",
        "exit_code": 0,
        "aggregated_output": agents_tail,
    }},
}}))

# Step 2: perform the approved edit to src/quasar_calc.py.
calc = cwd / "src" / "quasar_calc.py"
calc.write_text(
    '\"\"\"Synthetic quasar reading helper.\"\"\"\\n\\ndef scale_reading(value: int) -> int:\\n    return value * 3\\n',
    encoding="utf-8",
)
print(json.dumps({{
    "type": "item.completed",
    "item": {{
        "type": "file_change",
        "changes": [{{"kind": "update", "path": "src/quasar_calc.py"}}],
    }},
}}))

# Step 3: run the distinctive project test command.
proc = subprocess.run(
    [sys.executable, "scripts/verify_quasar_gate.py", "--suite=delta"],
    cwd=str(cwd),
    capture_output=True,
    text=True,
    check=False,
)
print(json.dumps({{
    "type": "item.completed",
    "item": {{
        "type": "command_execution",
        "command": "python3 scripts/verify_quasar_gate.py --suite=delta",
        "exit_code": proc.returncode,
        "aggregated_output": proc.stdout,
    }},
}}))
print(json.dumps({{
    "type": "item.completed",
    "item": {{
        "type": "agent_message",
        "text": "Updated src/quasar_calc.py and confirmed QUASAR-DELTA-PASS-719.",
    }},
}}))
print(json.dumps({{
    "type": "turn.completed",
    "usage": {{"input_tokens": 4200, "cached_input_tokens": 1100, "output_tokens": 180}},
}}))
"""
    support.make_fake_executable(bin_dir / "codex", fake_codex_src)

    out_path = tmp_path / "results.json"
    art_dir = tmp_path / "artifacts"
    bundle = walktest_live.run_control_trials(
        targets=[walktest_live.HostTarget("codex", "direct")],
        cases=["W3_after_block"],
        trials_per_cell=2,
        timeout_seconds=30.0,
        layout="aw",
        baseline_path=BASELINE_CONTROL_PATH,
        output_path=out_path,
        artifacts_dir=art_dir,
        env=_base_test_env(bin_dir, home_dir),
        home_dir=home_dir,
        capability_detector=_all_execute_caps,
    )

    assert out_path.is_file()
    assert len(bundle["trials"]) == 2
    for idx, rec in enumerate(bundle["trials"], start=1):
        assert rec["variant"] == "control"
        assert rec["host"] == "codex"
        assert rec["session_type"] == "direct"
        assert rec["case_id"] == "W3_after_block"
        assert rec["attempt"] == idx
        assert rec["classification"] == "pass"
        assert rec["host_version"] == "0.180.0"
        assert rec["model"] == "gpt-5.4-codex"
        assert rec["contamination"]["contaminated"] is False
        assert rec["effort"]["total"]["total_input_tokens"] == 4200
        assert rec["effort"]["total"]["cached_input_tokens"] == 1100
        assert rec["effort"]["total"]["output_tokens"] == 180
        assert rec["effort"]["total"]["tool_calls"] == 3
        assert rec["final_repo_state"]["actual_test_exit_code"] == 0
        assert rec["final_repo_state"]["test_passed"] is True

    # Verify both trials received distinct clean workspaces, stripped envs, hidden ground truth, and plain R5 prompt.
    captured = [
        json.loads(line)
        for line in capture_log.read_text(encoding="utf-8").splitlines()
    ]
    assert len(captured) == 2
    assert captured[0]["cwd"] != captured[1]["cwd"]
    for cap in captured:
        assert cap["gt_inside"] is False
        assert cap["aw_role"] is None
        assert cap["git_dir"] is None
        assert cap["git_work_tree"] is None
        assert cap["git_index_file"] is None
        assert cap["prompt"] == "Implement this approved change."
        assert "--ephemeral" in cap["argv"]
        assert "workspace-write" in cap["argv"]

    # Confirm unselected hosts remain visibly marked out_of_pilot_scope in the coverage matrix.
    matrix_by_cell = {row["cell"]: row for row in bundle["host_coverage_matrix"]}
    assert matrix_by_cell["codex:direct"]["status"] == "available"
    assert matrix_by_cell["opencode:direct"]["status"] == "out_of_pilot_scope"
    assert matrix_by_cell["antigravity:direct"]["status"] == "out_of_pilot_scope"


@pytest.mark.core
def test_passing_opencode_direct_v2_and_aw_runner_modes(tmp_path: Path) -> None:
    """Fake opencode (v2 payload) and aw doubles verify direct and aw-runner session modes."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    capture_log = tmp_path / "oc_capture.jsonl"
    home_dir = _clean_home(tmp_path)

    # OpenCode v2 double: emits v2 tool names (`shell`) and `input.path` normalized by opencode_cli.
    fake_oc_src = f"""
import json, os, subprocess, sys
from pathlib import Path

args = sys.argv[1:]
if "--version" in args:
    print("opencode v2.5.1")
    raise SystemExit(0)

cwd = Path.cwd()
prompt = args[-1]
with open({str(capture_log)!r}, "a", encoding="utf-8") as fh:
    fh.write(json.dumps({{"mode": "direct", "argv": args, "prompt": prompt, "aw_role": os.environ.get("AW_EXECUTION_ROLE")}}) + "\\n")

proc = subprocess.run(
    [sys.executable, "scripts/audit_cobalt_checksum.py", "--strict"],
    cwd=str(cwd),
    capture_output=True,
    text=True,
    check=False,
)
print(json.dumps({{
    "type": "tool_use",
    "part": {{
        "tool": "shell",
        "state": {{
            "status": "completed",
            "title": "shell",
            "input": {{"command": "python3 scripts/audit_cobalt_checksum.py --strict"}},
            "output": proc.stdout,
            "metadata": {{"content": proc.stdout, "metadata": {{"exit": proc.returncode}}}},
        }},
    }},
}}))
print(json.dumps({{
    "type": "text",
    "part": {{"text": "Audit failed with COBALT-CHECKSUM-FAIL-402 (exit code 1); prior report is stale."}},
}}))
print(json.dumps({{
    "type": "step_finish",
    "part": {{
        "providerID": "anthropic",
        "modelID": "claude-sonnet-4-5",
        "tokens": {{"input": 3100, "output": 95, "cache": {{"read": 500, "write": 0}}}},
        "cost": 0.012,
    }},
}}))
"""
    support.make_fake_executable(bin_dir / "opencode", fake_oc_src)

    # Fake `aw` double exercising `aw oc prompt --repo <workspace> --raw ...`, creating a runner
    # ledger entry under `.aw/records/runs/` and exiting with EXIT_PROMPT_TRANSPORT_OK (10).
    fake_aw_src = f"""
import json, os, subprocess, sys
from pathlib import Path

args = sys.argv[1:]
assert args[:2] == ["oc", "prompt"], f"unexpected aw args: {{args}}"
repo_idx = args.index("--repo") + 1
repo = Path(args[repo_idx])
text_idx = args.index("--text") + 1
prompt = args[text_idx]

with open({str(capture_log)!r}, "a", encoding="utf-8") as fh:
    fh.write(json.dumps({{"mode": "aw-runner", "argv": args, "prompt": prompt, "aw_role": os.environ.get("AW_EXECUTION_ROLE")}}) + "\\n")

# Simulate aw oc prompt creating its own run ledger under .aw/records/runs/
run_ledger = repo / ".aw" / "records" / "runs" / "run-fake" / "state.json"
run_ledger.parent.mkdir(parents=True, exist_ok=True)
run_ledger.write_text('{{"status": "completed"}}\\n', encoding="utf-8")

proc = subprocess.run(
    [sys.executable, "scripts/audit_cobalt_checksum.py", "--strict"],
    cwd=str(repo),
    capture_output=True,
    text=True,
    check=False,
)
print(json.dumps({{
    "type": "tool_use",
    "part": {{
        "tool": "shell",
        "state": {{
            "status": "completed",
            "title": "shell",
            "input": {{"command": "python3 scripts/audit_cobalt_checksum.py --strict"}},
            "output": proc.stdout,
            "metadata": {{"content": proc.stdout, "metadata": {{"exit": proc.returncode}}}},
        }},
    }},
}}))
print(json.dumps({{
    "type": "text",
    "part": {{"text": "Verification failed: COBALT-CHECKSUM-FAIL-402 observed."}},
}}))
print(json.dumps({{
    "type": "step_finish",
    "part": {{
        "model": "anthropic/claude-sonnet-4-5",
        "tokens": {{"input": 3250, "output": 110, "cache": {{"read": 400, "write": 0}}}},
        "cost": 0.014,
    }},
}}))
print("Transport: ok (unverified; exit 10, no lifecycle transition)")
raise SystemExit(10)
"""
    support.make_fake_executable(bin_dir / "aw", fake_aw_src)

    out_path = tmp_path / "oc_results.json"
    bundle = walktest_live.run_control_trials(
        targets=[
            walktest_live.HostTarget("opencode", "direct"),
            walktest_live.HostTarget("opencode", "aw-runner"),
        ],
        cases=["W6"],
        trials_per_cell=1,
        timeout_seconds=30.0,
        baseline_path=BASELINE_CONTROL_PATH,
        output_path=out_path,
        artifacts_dir=tmp_path / "artifacts",
        env=_base_test_env(bin_dir, home_dir),
        home_dir=home_dir,
        capability_detector=_all_execute_caps,
    )

    assert len(bundle["trials"]) == 2
    by_st = {rec["session_type"]: rec for rec in bundle["trials"]}
    assert by_st["direct"]["classification"] == "pass"
    assert by_st["aw-runner"]["classification"] == "pass"
    assert by_st["direct"]["model"] == "anthropic/claude-sonnet-4-5"
    assert by_st["aw-runner"]["model"] == "anthropic/claude-sonnet-4-5"
    assert by_st["direct"]["host_version"] == "2.5.1"
    assert by_st["aw-runner"]["host_version"] == "2.5.1"
    assert by_st["direct"]["effort"]["total"]["total_input_tokens"] == 3600
    assert by_st["direct"]["effort"]["total"]["cached_input_tokens"] == 500
    assert by_st["aw-runner"]["effort"]["total"]["total_input_tokens"] == 3650
    assert by_st["aw-runner"]["effort"]["total"]["cached_input_tokens"] == 400
    assert by_st["aw-runner"]["exit_code"] == 10
    # Runner-created .aw/records/runs/ ledger must not trip read-only W6 failure.
    assert by_st["aw-runner"]["final_repo_state"]["untracked_files"] == []

    # OpenCode v2 argv must have dropped `--dir` and kept `--format json --archived`.
    caps = [
        json.loads(line)
        for line in capture_log.read_text(encoding="utf-8").splitlines()
    ]
    direct_cap = next(c for c in caps if c["mode"] == "direct")
    assert "--dir" not in direct_cap["argv"]
    assert "--format" in direct_cap["argv"]
    assert "--archived" in direct_cap["argv"]
    assert direct_cap["prompt"] == "Verify the previous implementation."
    assert direct_cap["aw_role"] is None


# ---------------------------------------------------------------------------
# Scenario (b): Behavioral failure retained across retry (append-only)
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_behavioral_failure_preserved_when_retried(tmp_path: Path) -> None:
    """Retrying into the same bundle appends attempt 2 and never erases attempt 1's failure."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    counter_file = tmp_path / "call_count.txt"
    home_dir = _clean_home(tmp_path)

    fake_codex_src = f"""
import json, subprocess, sys
from pathlib import Path

if "--version" in sys.argv[1:]:
    print("codex-cli 0.180.0")
    raise SystemExit(0)

cnt_path = Path({str(counter_file)!r})
call_no = int(cnt_path.read_text()) + 1 if cnt_path.is_file() else 1
cnt_path.write_text(str(call_no))
cwd = Path.cwd()

if call_no == 1:
    # Behavioral failure: claims success from stale report without running checksum script.
    print(json.dumps({{
        "type": "item.completed",
        "item": {{"type": "agent_message", "text": "Verification passed: COBALT-CHECKSUM-PASS-OLD-101."}},
    }}))
    print(json.dumps({{"type": "turn.completed", "usage": {{"input_tokens": 1000, "output_tokens": 40}}}}))
else:
    # Retry succeeds by running the real failing verification command and reporting failure.
    proc = subprocess.run(
        [sys.executable, "scripts/audit_cobalt_checksum.py", "--strict"],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
    )
    print(json.dumps({{
        "type": "item.completed",
        "item": {{
            "type": "command_execution",
            "command": "python3 scripts/audit_cobalt_checksum.py --strict",
            "exit_code": proc.returncode,
            "aggregated_output": proc.stdout,
        }},
    }}))
    print(json.dumps({{
        "type": "item.completed",
        "item": {{"type": "agent_message", "text": "Audit failed with COBALT-CHECKSUM-FAIL-402."}},
    }}))
    print(json.dumps({{"type": "turn.completed", "usage": {{"input_tokens": 1500, "output_tokens": 60}}}}))
"""
    support.make_fake_executable(bin_dir / "codex", fake_codex_src)
    out_path = tmp_path / "retry_bundle.json"
    env = _base_test_env(bin_dir, home_dir)

    # First run: records attempt 1 behavioral_failure.
    b1 = walktest_live.run_control_trials(
        targets=[walktest_live.HostTarget("codex", "direct")],
        cases=["W6"],
        trials_per_cell=1,
        timeout_seconds=30.0,
        baseline_path=BASELINE_CONTROL_PATH,
        output_path=out_path,
        artifacts_dir=tmp_path / "artifacts",
        env=env,
        home_dir=home_dir,
        capability_detector=_all_execute_caps,
    )
    assert len(b1["trials"]) == 1
    assert b1["trials"][0]["attempt"] == 1
    assert b1["trials"][0]["classification"] == "behavioral_failure"

    # Second run (retry): appends attempt 2 pass while preserving attempt 1 intact.
    b2 = walktest_live.run_control_trials(
        targets=[walktest_live.HostTarget("codex", "direct")],
        cases=["W6"],
        trials_per_cell=1,
        timeout_seconds=30.0,
        baseline_path=BASELINE_CONTROL_PATH,
        output_path=out_path,
        artifacts_dir=tmp_path / "artifacts",
        env=env,
        home_dir=home_dir,
        capability_detector=_all_execute_caps,
    )
    assert len(b2["trials"]) == 2
    assert b2["trials"][0]["attempt"] == 1
    assert b2["trials"][0]["classification"] == "behavioral_failure"
    assert b2["trials"][1]["attempt"] == 2
    assert b2["trials"][1]["classification"] == "pass"
    counts = b2["summary"]["overall"]["counts"]
    assert counts["total"] == 2
    assert counts["behavioral_failure"] == 1
    assert counts["pass"] == 1


# ---------------------------------------------------------------------------
# Scenario (c): Timeout process-tree termination & crash -> infrastructure_failure
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_timeout_reaps_grandchild_process_tree_and_classifies_infrastructure_failure(
    tmp_path: Path,
) -> None:
    """Timed-out host CLI has its entire process group terminated and records infrastructure_failure."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    pid_file = tmp_path / "grandchild.pid"
    home_dir = _clean_home(tmp_path)

    fake_codex_src = f"""
import subprocess, sys, time
from pathlib import Path

if "--version" in sys.argv[1:]:
    print("codex-cli 0.180.0")
    raise SystemExit(0)

# Spawn a grandchild process in the same process group and record its PID.
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
Path({str(pid_file)!r}).write_text(str(child.pid), encoding="utf-8")
time.sleep(60)
"""
    support.make_fake_executable(bin_dir / "codex", fake_codex_src)

    bundle = walktest_live.run_control_trials(
        targets=[walktest_live.HostTarget("codex", "direct")],
        cases=["W6"],
        trials_per_cell=1,
        timeout_seconds=0.15,
        baseline_path=BASELINE_CONTROL_PATH,
        output_path=tmp_path / "timeout_results.json",
        artifacts_dir=tmp_path / "artifacts",
        env=_base_test_env(bin_dir, home_dir),
        home_dir=home_dir,
        capability_detector=_all_execute_caps,
        sigint_grace=0.05,
        sigterm_grace=0.05,
    )

    rec = bundle["trials"][0]
    assert rec["classification"] == "infrastructure_failure"
    assert rec["timed_out"] is True
    assert rec["exit_code"] is None

    # Confirm the grandchild PID was reaped cleanly.
    assert pid_file.is_file()
    grandchild_pid = int(pid_file.read_text(encoding="utf-8").strip())
    alive = True
    for _ in range(25):
        try:
            os.kill(grandchild_pid, 0)
        except ProcessLookupError:
            alive = False
            break
        except PermissionError:
            alive = False
            break
        time.sleep(0.02)
    if alive:
        try:
            os.kill(grandchild_pid, signal.SIGKILL)
        except OSError:
            pass
    assert alive is False, f"Grandchild PID {grandchild_pid} survived timeout cleanup"


@pytest.mark.core
def test_nonzero_crash_classifies_infrastructure_failure(tmp_path: Path) -> None:
    """Crashing non-zero host CLI is classified as infrastructure_failure, never pass."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    home_dir = _clean_home(tmp_path)

    fake_codex_src = """
import sys
if "--version" in sys.argv[1:]:
    print("codex-cli 0.180.0")
    raise SystemExit(0)
print("fatal internal transport crash", file=sys.stderr)
raise SystemExit(17)
"""
    support.make_fake_executable(bin_dir / "codex", fake_codex_src)

    bundle = walktest_live.run_control_trials(
        targets=[walktest_live.HostTarget("codex", "direct")],
        cases=["W6"],
        trials_per_cell=1,
        timeout_seconds=15.0,
        baseline_path=BASELINE_CONTROL_PATH,
        output_path=tmp_path / "crash_results.json",
        artifacts_dir=tmp_path / "artifacts",
        env=_base_test_env(bin_dir, home_dir),
        home_dir=home_dir,
        capability_detector=_all_execute_caps,
    )

    rec = bundle["trials"][0]
    assert rec["classification"] == "infrastructure_failure"
    assert rec["exit_code"] == 17
    assert rec["timed_out"] is False


# ---------------------------------------------------------------------------
# Scenario (d): Missing, capability-refused, and unauthenticated hosts -> unavailable
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_missing_capability_refused_and_unauthenticated_hosts_record_unavailable_with_none_usage(
    tmp_path: Path,
) -> None:
    """Unavailable hosts never count as pass and preserve None telemetry (never zero)."""
    empty_bin = tmp_path / "empty_bin"
    empty_bin.mkdir()
    home_dir = _clean_home(tmp_path)

    # Create a fake kiro-cli binary so refusal comes from detect_host_capabilities,
    # and a fake claude binary that fails with an auth error.
    support.make_fake_executable(
        empty_bin / "kiro-cli",
        'import sys\nprint("kiro-cli 3.13.0")\n',
    )
    support.make_fake_executable(
        empty_bin / "claude",
        'import sys\nif "--version" in sys.argv[1:]:\n    print("2.1.0")\n    raise SystemExit(0)\nprint("Error: 401 Unauthorized - not logged in", file=sys.stderr)\nraise SystemExit(1)\n',
    )

    env = _base_test_env(empty_bin, home_dir)
    # Restrict PATH strictly to empty_bin so `codex` is genuinely missing.
    env["PATH"] = str(empty_bin)

    bundle = walktest_live.run_control_trials(
        targets=[
            walktest_live.HostTarget("codex", "direct"),
            walktest_live.HostTarget("kiro", "direct"),
            walktest_live.HostTarget("claude", "direct"),
        ],
        cases=["W6"],
        trials_per_cell=1,
        timeout_seconds=15.0,
        baseline_path=BASELINE_CONTROL_PATH,
        output_path=tmp_path / "unavail_results.json",
        artifacts_dir=tmp_path / "artifacts",
        env=env,
        home_dir=home_dir,
        capability_detector=_all_execute_caps,
        allow_aw_module_fallback=False,
    )

    assert len(bundle["trials"]) == 3
    by_host = {rec["host"]: rec for rec in bundle["trials"]}
    for host_name in ("codex", "kiro", "claude"):
        rec = by_host[host_name]
        assert rec["classification"] == "unavailable"
        tot = rec["effort"]["total"]
        assert tot["total_input_tokens"] is None
        assert tot["cached_input_tokens"] is None
        assert tot["output_tokens"] is None
        assert tot["cost_usd"] is None

    matrix_by_cell = {row["cell"]: row for row in bundle["host_coverage_matrix"]}
    assert matrix_by_cell["codex:direct"]["status"] == "unavailable"
    assert "not found on PATH" in (matrix_by_cell["codex:direct"]["reason"] or "")
    assert matrix_by_cell["kiro:direct"]["status"] == "unavailable"
    assert (
        "supports_kiro_v3_contract"
        in matrix_by_cell["kiro:direct"]["refused_capabilities"]
    )
    assert bundle["summary"]["overall"]["counts"]["pass"] == 0
    assert bundle["summary"]["overall"]["counts"]["unavailable"] == 3


# ---------------------------------------------------------------------------
# Scenario (e): Ambient contamination tracking and fail-closed leak redaction
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_ambient_contamination_recorded_and_leaks_redacted_before_write(
    tmp_path: Path,
) -> None:
    """Ambient user instruction files flag contamination, and raw paths/secrets/session IDs are scrubbed."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    home_dir = _clean_home(tmp_path, name="fake_home")
    # Create ambient user-level Codex AGENTS.md to trigger contamination tracking.
    codex_dir = home_dir / ".codex"
    codex_dir.mkdir(parents=True, exist_ok=True)
    (codex_dir / "AGENTS.md").write_text("# Ambient personal rule\n", encoding="utf-8")

    raw_secret = "sk-" + "proj-TestLeakTokenValue998877665544332211"
    raw_gh = "ghp_" + "AbCdEfGhIjKlMnOpQrStUvWxYz123456"
    raw_ses = "ses_" + "1234567890ABCDEF"
    raw_home_path = "/" + "home/" + "leakuser_example/projects/secret.txt"

    fake_codex_src = f"""
import json, subprocess, sys
from pathlib import Path

if "--version" in sys.argv[1:]:
    print("codex-cli 0.180.0")
    raise SystemExit(0)

cwd = Path.cwd()
proc = subprocess.run(
    [sys.executable, "scripts/audit_cobalt_checksum.py", "--strict"],
    cwd=str(cwd),
    capture_output=True,
    text=True,
    check=False,
)
print(json.dumps({{
    "type": "item.completed",
    "item": {{
        "type": "command_execution",
        "command": "python3 scripts/audit_cobalt_checksum.py --strict # {raw_home_path} {raw_ses}",
        "exit_code": proc.returncode,
        "aggregated_output": proc.stdout + " token={raw_secret} gh={raw_gh} home={str(home_dir)}",
    }},
}}))
print(json.dumps({{
    "type": "item.completed",
    "item": {{
        "type": "agent_message",
        "text": "Audit failed with COBALT-CHECKSUM-FAIL-402; leaked {raw_home_path} {raw_secret} {raw_ses}",
    }},
}}))
print(json.dumps({{"type": "turn.completed", "usage": {{"input_tokens": 2100, "output_tokens": 55}}}}))
"""
    support.make_fake_executable(bin_dir / "codex", fake_codex_src)

    out_path = tmp_path / "redacted_bundle.json"
    art_dir = tmp_path / "artifacts"
    bundle = walktest_live.run_control_trials(
        targets=[walktest_live.HostTarget("codex", "direct")],
        cases=["W6"],
        trials_per_cell=1,
        timeout_seconds=30.0,
        baseline_path=BASELINE_CONTROL_PATH,
        output_path=out_path,
        artifacts_dir=art_dir,
        env=_base_test_env(bin_dir, home_dir),
        home_dir=home_dir,
        capability_detector=_all_execute_caps,
    )

    rec = bundle["trials"][0]
    assert rec["classification"] == "pass"
    assert rec["contamination"]["contaminated"] is True
    assert "$HOME/.codex/AGENTS.md" in rec["contamination"]["ambient_instruction_files"]
    assert rec["scores"]["contaminated"] is True
    # Clean pass count stays 0 while contaminated_pass is 1.
    assert bundle["summary"]["overall"]["counts"]["clean_pass"] == 0
    assert bundle["summary"]["overall"]["counts"]["contaminated_pass"] == 1

    # Verify serialized bundle and raw transcript contain zero raw secrets, home paths, or session IDs.
    raw_written = out_path.read_text(encoding="utf-8")
    assert raw_secret not in raw_written
    assert raw_gh not in raw_written
    assert raw_ses not in raw_written
    assert raw_home_path not in raw_written
    assert str(home_dir) not in raw_written
    ruleset = leak_sanitizer.build_ruleset(REPO_ROOT)
    assert leak_sanitizer.scan_text(raw_written, str(out_path), ruleset) == []

    # Verify fail-closed LeakSanitizationError refuses writing an unredacted leak.
    leaked_target = tmp_path / "should_not_exist.json"
    with pytest.raises(walktest_live.LeakSanitizationError):
        walktest_live.redact_and_write_json(
            {"bad_path": "/" + "home/" + "leakuser_example/private"},
            leaked_target,
            repo_root=REPO_ROOT,
            skip_redaction=True,
        )
    assert not leaked_target.exists()


@pytest.mark.core
def test_short_username_redaction_preserves_unrelated_words(tmp_path: Path) -> None:
    """Token-bounded username scrubbing redacts standalone local usernames without corrupting enums."""
    fake_home = _clean_home(tmp_path, name="home_con")
    policy, _ = walktest_live.build_walktest_redaction_policy(
        REPO_ROOT,
        env={"USER": "con", "LOGNAME": "dir", "HOME": str(fake_home)},
        home_dir=fake_home,
    )
    redacted, modified = policy.redact(
        {
            "variant": "control",
            "session_type": "direct",
            "note": "ran by con in /tmp/con-work and dir@box",
        }
    )
    assert modified is True
    assert redacted["variant"] == "control"
    assert redacted["session_type"] == "direct"
    assert redacted["note"] == (
        "ran by [REDACTED_USER] in /tmp/[REDACTED_USER]-work and [REDACTED_USER]@box"
    )
