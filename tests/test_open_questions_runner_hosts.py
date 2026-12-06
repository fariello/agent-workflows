# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Per-host behavioral tests for v2 open-question preflight across oc, agy, and kiro (spec 95cah-bic45 R-06, AC-05)."""

from __future__ import annotations

import argparse
import io
import subprocess
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from agent_workflows import host_sandbox_profile, meta_cli, open_questions
from agent_workflows.migrations import chain as _chain
from agent_workflows.runners import agy as agy_runner
from agent_workflows.runners import kiro as kiro_runner
from agent_workflows.runners import oc as oc_runner
from tests.record_builder import RecordBuilder


class _FakeTTYInput:
    """Fake TTY stdin stream supplying scripted lines without an OS file descriptor."""

    def __init__(self, lines: list[bytes]) -> None:
        self._lines = list(lines)

    def isatty(self) -> bool:
        return True

    def read(self, _n: int = 4096) -> bytes:
        if self._lines:
            return self._lines.pop(0)
        return b""


class _FakeTTYOutput(io.StringIO):
    """Fake TTY stderr stream capturing rendered box output."""

    def isatty(self) -> bool:
        return True


def _setup_repo_with_v2_plan(tmp_path: Path, id6: str) -> tuple[Path, Path, Path]:
    """Create a temporary Git repository with one approved plan carrying a v2 open question."""
    repo = tmp_path / f"repo-{id6}"
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"], cwd=repo, check=True
    )
    subprocess.run(["git", "config", "commit.gpgsign", "false"], cwd=repo, check=True)

    _chain.write_metadata_schema(repo, 2)
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/runs/\n.aw/records/runs/\n", encoding="utf-8"
    )
    (repo / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "backlog" / "open").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "releases").mkdir(parents=True, exist_ok=True)

    plan_path = RecordBuilder(repo).plan(
        title=f"Host Parity Plan {id6}",
        when="2026-12-06",
        plan_role="child",
        status="approved",
        set="runneroq",
        order=1,
        id6=id6,
        slug="host-parity",
        priority="medium",
        work_kind="feature",
        scope_paths="README.md",
        body="## Detailed Implementation Checklist (TODO)\n- [ ] E-01 Task\n- [ ] V-01 Verify",
    )
    assert isinstance(plan_path, Path)

    ctx = meta_cli.meta_context(repo)
    open_questions.add_question(
        repo,
        id6,
        {
            "schema": "aw.question/v2",
            "qid": "OQ-01",
            "artifact_id": id6,
            "set_id": "runneroq",
            "question_kind": "choice",
            "subject_and_purpose": "Choose index cache strategy for host preflight parity test.",
            "evidence": ["agent_workflows/artifact_meta.py already manages index.db."],
            "options": [
                {
                    "label": "Reuse index.db",
                    "description": "Adds one table to the existing local cache.",
                },
                {
                    "label": "Add sidecar cache",
                    "description": "Creates a separate cache file per repository.",
                },
            ],
            "recommendation": {
                "option": 1,
                "reason": "Keeps filesystem metadata overhead low.",
                "strength": "strong",
            },
            "uncertainty": None,
            "blocking": True,
            "allow_free_text": True,
            "owner": "test author",
        },
        actor="test-author",
        project_context=ctx,
    )
    log_path = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", f"init {id6}"], cwd=repo, check=True)
    return repo, plan_path, log_path


def _assert_v2_resolved_identically(
    repo: Path,
    id6: str,
    plan_path: Path,
    orig_md_bytes: bytes,
    stderr_text: str,
) -> None:
    """Assert identical box output, oq_resolve event, unchanged .md bytes, and log-only commit."""
    assert "Question 1 of 1" in stderr_text
    assert f"ID: {id6}" in stderr_text
    assert "QID: OQ-01" in stderr_text
    assert "\nAnswer: " in stderr_text

    assert plan_path.read_bytes() == orig_md_bytes
    committed_files = subprocess.check_output(
        ["git", "diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD"],
        cwd=repo,
        text=True,
    ).splitlines()
    assert committed_files == [f".aw/records/meta/{id6}.jsonl"]

    ctx = meta_cli.meta_context(repo)
    rec = open_questions.load_question_record(repo, id6, "OQ-01", project_context=ctx)
    assert rec is not None
    assert rec.state["status"] == "resolved"
    assert rec.resolution is not None
    assert rec.resolution["status"] == "resolved"
    assert rec.resolution["answer"] == "Reuse index.db"
    assert rec.resolution["reason"] == "No reason was given."
    assert rec.resolution["resolved_by"] == "user"
    assert rec.resolution["resolution_source"] == "runner"


def _common_run_args(repo: Path, id6: str, **extra: Any) -> argparse.Namespace:
    base: dict[str, Any] = {
        "repo": str(repo),
        "selectors": [id6],
        "prepare_only": False,
        "blocking_only": False,
        "question_timeout": 60,
        "output_mode": "clean",
        "verbosity": 0,
        "yes": True,
        "unattended": False,
        "full_auto": False,
        "no_verify": True,
        "validate": False,
    }
    base.update(extra)
    return argparse.Namespace(**base)


@pytest.mark.core
def test_oc_initialize_run_resolves_v2_preflight_question(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """V-04: oc_runner.initialize_run collects, renders, and resolves a v2 open question via oq_resolve."""
    id6 = "hst001"
    repo, plan_path, _log_path = _setup_repo_with_v2_plan(tmp_path, id6)
    orig_md_bytes = plan_path.read_bytes()

    fake_err = _FakeTTYOutput()
    monkeypatch.setattr("sys.stdin", _FakeTTYInput([b"1\n"]))
    monkeypatch.setattr("sys.stderr", fake_err)
    monkeypatch.setattr("select.select", lambda r, _w, _x, _t=None: (r, [], []))

    args = _common_run_args(repo, id6)
    with mock.patch(
        "agent_workflows.runner_shared.enforce_freeze_time_refusal", return_value=None
    ):
        run_dir = oc_runner.initialize_run(args)

    assert run_dir.is_dir()
    _assert_v2_resolved_identically(
        repo, id6, plan_path, orig_md_bytes, fake_err.getvalue()
    )


@pytest.mark.core
def test_agy_initialize_run_resolves_v2_preflight_question(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """V-04: agy_runner.initialize_run collects, renders, and resolves a v2 open question via oq_resolve."""
    id6 = "hst002"
    repo, plan_path, _log_path = _setup_repo_with_v2_plan(tmp_path, id6)
    orig_md_bytes = plan_path.read_bytes()

    fake_err = _FakeTTYOutput()
    monkeypatch.setattr("sys.stdin", _FakeTTYInput([b"1\n"]))
    monkeypatch.setattr("sys.stderr", fake_err)
    monkeypatch.setattr("select.select", lambda r, _w, _x, _t=None: (r, [], []))

    args = _common_run_args(repo, id6)
    with mock.patch(
        "agent_workflows.runner_shared.enforce_freeze_time_refusal", return_value=None
    ):
        run_dir = agy_runner.initialize_run(args)

    assert run_dir.is_dir()
    _assert_v2_resolved_identically(
        repo, id6, plan_path, orig_md_bytes, fake_err.getvalue()
    )


@pytest.mark.core
def test_kiro_initialize_run_resolves_v2_preflight_question(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """V-04: kiro_runner.initialize_run collects, renders, and resolves a v2 open question via oq_resolve without starting kiro-cli."""
    id6 = "hst003"
    repo, plan_path, _log_path = _setup_repo_with_v2_plan(tmp_path, id6)
    orig_md_bytes = plan_path.read_bytes()

    fake_err = _FakeTTYOutput()
    monkeypatch.setattr("sys.stdin", _FakeTTYInput([b"1\n"]))
    monkeypatch.setattr("sys.stderr", fake_err)
    monkeypatch.setattr("select.select", lambda r, _w, _x, _t=None: (r, [], []))

    fake_caps = host_sandbox_profile.HostSandboxCapabilities(
        supports_kiro_v3_contract=True,
        host_version="3.0.0",
        host_qualification_status="qualified",
    )

    args = _common_run_args(repo, id6, kiro_executable="/fake/kiro-cli")
    with (
        mock.patch.object(
            kiro_runner,
            "preflight_kiro_qualification",
            return_value=(fake_caps, mock.MagicMock()),
        ),
        mock.patch(
            "agent_workflows.runner_shared.enforce_freeze_time_refusal",
            return_value=None,
        ),
    ):
        run_dir = kiro_runner.initialize_run(args)

    assert run_dir.is_dir()
    _assert_v2_resolved_identically(
        repo, id6, plan_path, orig_md_bytes, fake_err.getvalue()
    )
