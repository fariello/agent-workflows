"""Behavioral tests for missing local CI workflow pre-check in aw checkup.

Covers cases (a) through (g) specified in IPD 90kur-tir39:
(a) .github/workflows/ holds only secret-scan.yml -> UNKNOWN, actionable reason, 0 gh calls
(b) no .github/ directory at all (default tests.yml, .yaml, uppercase .YML) -> UNKNOWN, 0 gh calls
(c) .github/workflows/tests.yml exists -> gh invoked with --workflow tests.yml
(d) ci_checkup_workflow names an existing ci.yml -> gh invoked with --workflow ci.yml
(e) ci_checkup_workflow names an absent ci.yml while tests.yml exists -> 0 gh calls, reason names ci.yml
(f) non-bare workflow values (numeric ID, display name, path separators) bypass pre-check and invoke gh
(g) checkup.perform_checkup saves the new reason and format_checkup_line renders it without HTTP 404
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest

from agent_workflows import checkup
from tests import support


def _run_git(cwd: Path, *args: str) -> str:
    res = subprocess.run(
        ["git", *args],
        cwd=cwd,
        text=True,
        capture_output=True,
        check=True,
    )
    return res.stdout.strip()


def _init_repo(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    _run_git(path, "init", "-q", "-b", "main")
    _run_git(path, "config", "user.email", "test@example.com")
    _run_git(path, "config", "user.name", "Test User")
    (path / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    (path / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    _run_git(path, "add", "README.md")
    _run_git(path, "commit", "-qm", "Initial commit")
    return path


def _create_gh_stub(tmp_path: Path) -> tuple[Path, Path, Path]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    log_path = tmp_path / "gh_calls.log"
    resp_path = tmp_path / "gh_response.json"

    stub_code = f"""#!/usr/bin/env python3
import json
import os
import sys

log_file = {repr(str(log_path))}
resp_file = {repr(str(resp_path))}

call_entry = {{"argv": sys.argv[1:], "cwd": os.getcwd()}}
with open(log_file, "a", encoding="utf-8") as f:
    f.write(json.dumps(call_entry) + "\\n")

if os.path.exists(resp_file):
    with open(resp_file, "r", encoding="utf-8") as f:
        resp = json.load(f)
    if resp.get("stderr"):
        sys.stderr.write(resp["stderr"])
    if resp.get("stdout") is not None:
        sys.stdout.write(resp["stdout"])
    sys.exit(resp.get("exit_code", 0))

sys.stdout.write("[]\\n")
sys.exit(0)
"""
    stub_path = support.make_fake_executable(bin_dir / "gh", stub_code)
    return stub_path, log_path, resp_path


def _read_gh_calls(log_path: Path) -> list[dict[str, Any]]:
    if not log_path.exists():
        return []
    return [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _write_passing_response(resp_path: Path, head_sha: str) -> None:
    resp_path.write_text(
        json.dumps(
            {
                "stdout": json.dumps(
                    [
                        {
                            "headSha": head_sha,
                            "conclusion": "success",
                            "status": "completed",
                            "createdAt": "2026-11-21T12:00:00Z",
                        }
                    ]
                ),
                "exit_code": 0,
            }
        ),
        encoding="utf-8",
    )


@pytest.fixture
def gh_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    stub_path, log_path, resp_path = _create_gh_stub(tmp_path)
    old_path = os.environ.get("PATH", "")
    monkeypatch.setenv("PATH", f"{stub_path.parent}{os.pathsep}{old_path}")
    return {"stub": stub_path, "log": log_path, "resp": resp_path}


def test_case_a_only_secret_scan_workflow_skips_gh(
    tmp_path: Path, gh_env: dict[str, Path]
) -> None:
    repo = _init_repo(tmp_path / "repo")
    wf_dir = repo / ".github" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    (wf_dir / "secret-scan.yml").write_text("name: secret-scan\n", encoding="utf-8")

    result = checkup.read_ci_status(repo)

    assert result.status == checkup.CiHealth.UNKNOWN
    assert result.reason == (
        "no .github/workflows/tests.yml; add a CI test workflow or set "
        "ci_checkup_workflow in .aw/config/project.json"
    )
    assert "no .github/workflows/tests.yml" in result.reason
    assert "ci_checkup_workflow" in result.reason
    assert _read_gh_calls(gh_env["log"]) == []


@pytest.mark.parametrize(
    "workflow_arg,expected_wf",
    [
        (None, "tests.yml"),
        ("CI.YAML", "CI.YAML"),
        ("TESTS.YML", "TESTS.YML"),
        ("unit.yaml", "unit.yaml"),
    ],
)
def test_case_b_no_github_dir_skips_gh(
    tmp_path: Path,
    gh_env: dict[str, Path],
    workflow_arg: str | None,
    expected_wf: str,
) -> None:
    repo = _init_repo(tmp_path / "repo")
    assert not (repo / ".github").exists()

    result = checkup.read_ci_status(repo, workflow=workflow_arg)

    assert result.status == checkup.CiHealth.UNKNOWN
    assert result.reason == (
        f"no .github/workflows/{expected_wf}; add a CI test workflow or set "
        "ci_checkup_workflow in .aw/config/project.json"
    )
    assert f"no .github/workflows/{expected_wf}" in result.reason
    assert "ci_checkup_workflow" in result.reason
    assert _read_gh_calls(gh_env["log"]) == []


def test_case_c_default_tests_yml_present_invokes_gh(
    tmp_path: Path, gh_env: dict[str, Path]
) -> None:
    repo = _init_repo(tmp_path / "repo")
    wf_dir = repo / ".github" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    (wf_dir / "tests.yml").write_text("name: tests\n", encoding="utf-8")
    head_sha = _run_git(repo, "rev-parse", "HEAD")
    _write_passing_response(gh_env["resp"], head_sha)

    result = checkup.read_ci_status(repo)

    assert result.status == checkup.CiHealth.PASSING
    calls = _read_gh_calls(gh_env["log"])
    assert len(calls) >= 1
    argv = calls[0]["argv"]
    assert "--workflow" in argv
    assert argv[argv.index("--workflow") + 1] == "tests.yml"


def test_case_d_configured_existing_workflow_invokes_gh(
    tmp_path: Path, gh_env: dict[str, Path]
) -> None:
    repo = _init_repo(tmp_path / "repo")
    wf_dir = repo / ".github" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    (wf_dir / "ci.yml").write_text("name: ci\n", encoding="utf-8")
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps({"ci_checkup_workflow": "ci.yml"}),
        encoding="utf-8",
    )
    head_sha = _run_git(repo, "rev-parse", "HEAD")
    _write_passing_response(gh_env["resp"], head_sha)

    result = checkup.read_ci_status(repo)

    assert result.status == checkup.CiHealth.PASSING
    calls = _read_gh_calls(gh_env["log"])
    assert len(calls) >= 1
    argv = calls[0]["argv"]
    assert "--workflow" in argv
    assert argv[argv.index("--workflow") + 1] == "ci.yml"


def test_case_e_configured_absent_workflow_skips_gh_even_when_tests_yml_exists(
    tmp_path: Path, gh_env: dict[str, Path]
) -> None:
    repo = _init_repo(tmp_path / "repo")
    wf_dir = repo / ".github" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    (wf_dir / "tests.yml").write_text("name: tests\n", encoding="utf-8")
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps({"ci_checkup_workflow": "ci.yml"}),
        encoding="utf-8",
    )

    result = checkup.read_ci_status(repo)

    assert result.status == checkup.CiHealth.UNKNOWN
    assert result.reason == (
        "no .github/workflows/ci.yml; add a CI test workflow or set "
        "ci_checkup_workflow in .aw/config/project.json"
    )
    assert "ci.yml" in result.reason
    assert _read_gh_calls(gh_env["log"]) == []


@pytest.mark.parametrize(
    "workflow_value",
    [
        "12345",
        "CI Tests",
        ".github/workflows/tests.yml",
        "../tests.yml",
        "sub\\tests.yml",
    ],
)
def test_case_f_non_bare_workflow_values_bypass_precheck_and_invoke_gh(
    tmp_path: Path, gh_env: dict[str, Path], workflow_value: str
) -> None:
    repo = _init_repo(tmp_path / "repo")
    assert not (repo / ".github").exists()
    head_sha = _run_git(repo, "rev-parse", "HEAD")
    _write_passing_response(gh_env["resp"], head_sha)

    result = checkup.read_ci_status(repo, workflow=workflow_value)

    assert result.status == checkup.CiHealth.PASSING
    calls = _read_gh_calls(gh_env["log"])
    assert len(calls) >= 1
    argv = calls[0]["argv"]
    assert "--workflow" in argv
    assert argv[argv.index("--workflow") + 1] == workflow_value


def test_case_g_perform_checkup_and_format_line_record_new_reason(
    tmp_path: Path, gh_env: dict[str, Path]
) -> None:
    repo = _init_repo(tmp_path / "repo")
    wf_dir = repo / ".github" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    (wf_dir / "secret-scan.yml").write_text("name: secret-scan\n", encoding="utf-8")

    record = checkup.perform_checkup(repo)

    assert _read_gh_calls(gh_env["log"]) == []
    expected_reason = (
        "no .github/workflows/tests.yml; add a CI test workflow or set "
        "ci_checkup_workflow in .aw/config/project.json"
    )
    assert record["ci"]["status"] == checkup.CiHealth.UNKNOWN
    assert record["ci"]["reason"] == expected_reason

    saved = checkup.read_checkup_record(repo)
    assert saved is not None
    assert saved["ci"]["reason"] == expected_reason

    line = checkup.format_checkup_line(saved, repo_root=repo)
    assert f"CI UNKNOWN ({expected_reason})" in line
    assert "HTTP 404" not in line
