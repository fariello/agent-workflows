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

"""Tests for aw runs answer and aw runs questions against runner runs (spec 21bis-mex58 R9.5, R4a.2, A45, A10c).

Validates:
1. Registration & help: aw runs answer registered on runs_sub, positionals optional,
   aw runs --help names answer as fifth exception, --help documents exit codes 0-2.
2. Interactive answering: piped stdin with --interactive records answers, preserves
   answers on EOF, prints already answered on repeat, strips ANSI escape sequences.
3. Non-interactive & machine output: --choice and --answer record answers without prompting,
   --agent emits valid aw.agent/v1 result records passing agent_schema.validate_agent_record,
   --json emits structured JSON, exits 0 on recorded/listed, 1 on already/refusal, 2 on usage/unknown run/malformed qid.
4. Runner run lookup in aw runs questions: reads <run_dir>/open-questions.md, exits 0 when
   questions are open, exits 1 when none are open, preserves Set-run/ledger lookup.
5. Live run integration with barrier: Item 1 parks with gating question, Item 2 blocks on barrier
   while driver holds driver.lock, aw runs questions and aw runs answer succeed against the live run.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from typing import Any
from unittest import mock


from agent_workflows import (
    agent_schema,
    question_inbox,
    run_viewer,
    runner_shared,
    set_records,
)
from agent_workflows.runners import oc as oc_runipd
from tests import support
from tests.support import coordinator_role
from tests.record_builder import RecordBuilder


_GIT_TRANSIENT_IGNORE = shutil.ignore_patterns(
    "maintenance.lock", "gc.pid", "auto-gc.pid"
)
_RUNS_ANSWER_BASE_TEMPLATE: Path | None = None


def _reset_runs_answer_base_template() -> None:
    global _RUNS_ANSWER_BASE_TEMPLATE
    _RUNS_ANSWER_BASE_TEMPLATE = None


def _get_runs_answer_base_template() -> Path:
    """Build one per-worker committed base fixture repo on clone_template_git_repo."""
    global _RUNS_ANSWER_BASE_TEMPLATE
    if (
        _RUNS_ANSWER_BASE_TEMPLATE is not None
        and (_RUNS_ANSWER_BASE_TEMPLATE / ".git").is_dir()
    ):
        return _RUNS_ANSWER_BASE_TEMPLATE

    tmp_root = Path(tempfile.mkdtemp(prefix="aw-runs-answer-tpl-"))
    support.register_process_tempdir(tmp_root, reset=_reset_runs_answer_base_template)
    tpl = support.clone_template_git_repo(tmp_root / "repo", with_commit=False)

    (tpl / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/runs/\n.aw/records/runs/\n", encoding="utf-8"
    )
    (tpl / "README.md").write_text("# Test Repo\n", encoding="utf-8")

    (tpl / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (tpl / ".aw" / "records" / "backlog" / "open").mkdir(parents=True, exist_ok=True)
    (tpl / ".aw" / "records" / "releases").mkdir(parents=True, exist_ok=True)
    (tpl / ".aw" / "records" / "plans" / "pending" / ".gitkeep").write_text(
        "", encoding="utf-8"
    )
    (tpl / ".aw" / "records" / "backlog" / "open" / ".gitkeep").write_text(
        "", encoding="utf-8"
    )

    c_env = support.clean_git_env()
    subprocess.run(
        ["git", "add", "."],
        cwd=tpl,
        env=c_env,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "commit", "-qm", "initial repo commit"],
        cwd=tpl,
        env=c_env,
        check=True,
        capture_output=True,
    )
    _RUNS_ANSWER_BASE_TEMPLATE = tpl
    return tpl


def _create_test_repo(root: Path) -> Path:
    """Clone the per-worker committed base git repo with required .aw structure."""
    tpl = _get_runs_answer_base_template()
    repo = root / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        tpl,
        repo,
        symlinks=True,
        dirs_exist_ok=True,
        ignore=_GIT_TRANSIENT_IGNORE,
    )
    return repo


def _create_plan_file(
    repo: Path,
    id6: str,
    *,
    setid: str = "qans",
    order: int = 1,
    status: str = "approved",
    action: str = "execute",
    priority: str = "medium",
    work_kind: str = "feature",
) -> Path:
    """Create a conforming plan file under .aw/records/plans/pending/."""
    plans_dir = repo / ".aw" / "records" / "plans" / "pending"
    plans_dir.mkdir(parents=True, exist_ok=True)
    plan_path = plans_dir / f"20261017-{setid}-{order:02d}-{id6}-plan.ipd.md"

    content = RecordBuilder().plan(
        title=f"Test Plan {id6}",
        plan_role="child",
        status=status,
        set=setid,
        order=order,
        id6=id6,
        priority=priority,
        work_kind=work_kind,
        body=f"## Goal\n\nTest plan {id6}.",
        text_only=True,
    )
    plan_path.write_text(content, encoding="utf-8")
    subprocess.run(["git", "add", str(plan_path)], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", f"add plan {id6}"], cwd=repo, check=True)
    return plan_path


def _run_cli(
    repo: Path,
    args: list[str],
    input_str: str | None = None,
    extra_env: dict[str, str] | None = None,
) -> support.RunResult:
    """Invoke the CLI in-process in repo root."""
    env = dict(os.environ)
    env.pop("CI", None)
    env.pop("AW_NONINTERACTIVE", None)
    if extra_env:
        env.update(extra_env)
    return support.run_cli_inproc(
        args,
        cwd=repo,
        env=env,
        input=input_str,
    )


def _run_cli_subprocess(
    repo: Path,
    args: list[str],
    input_str: str | None = None,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Invoke the CLI as a real subprocess in repo root."""
    env = support.pinned_env()
    env.pop("CI", None)
    env.pop("AW_NONINTERACTIVE", None)
    if extra_env:
        env.update(extra_env)
    cmd = [sys.executable, "-m", "agent_workflows", *args]
    return subprocess.run(
        cmd,
        cwd=repo,
        env=env,
        input=input_str,
        text=True,
        capture_output=True,
        check=False,
    )


def test_runs_answer_help(tmp_path: Path) -> None:
    """E-01: aw runs answer --help documents usage, flags, and exit codes; aw runs --help names answer."""
    repo = _create_test_repo(tmp_path)

    # aw runs answer --help
    proc = _run_cli(repo, ["runs", "answer", "--help"])
    assert proc.returncode == 0
    assert "Answer open questions for a live or finished run" in proc.stdout
    assert "--answer" in proc.stdout
    assert "--choice" in proc.stdout
    assert "1-based" in proc.stdout
    assert "--choice 1" in proc.stdout
    assert "--replace" in proc.stdout
    assert "Exit codes: 0 recorded or questions listed" in proc.stdout

    # aw runs --help names answer among the exceptions
    proc_family = _run_cli(repo, ["runs", "--help"])
    assert proc_family.returncode == 0
    assert "with FIVE exceptions" in proc_family.stdout
    assert "aw runs answer" in proc_family.stdout
    assert "MUTATES: answer open questions" in proc_family.stdout


def test_runs_answer_unknown_run(tmp_path: Path) -> None:
    """E-01 / V-01: Unknown run id exits 2 with error record under --agent."""
    repo = _create_test_repo(tmp_path)

    proc_human = _run_cli(repo, ["runs", "answer", "run-nonexistent"])
    assert proc_human.returncode == 2
    assert "error: unknown run: run-nonexistent" in proc_human.stdout

    proc_agent = _run_cli(repo, ["runs", "answer", "run-nonexistent", "--agent"])
    assert proc_agent.returncode == 2
    rec = json.loads(proc_agent.stdout.strip())
    assert rec["schema"] == "aw.agent/v1"
    assert rec["kind"] == "result"
    assert rec["exit"] == 2
    assert rec["outcome"] == "error"
    assert agent_schema.validate_agent_record(rec) == []


def test_runs_answer_color_flags_style_question_and_keep_answer_recording(
    tmp_path: Path,
) -> None:
    repo = _create_test_repo(tmp_path)
    plan = _create_plan_file(repo, "ans001")
    run_id = "run-20261017T230000Z-000001"
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    run_dir.mkdir(parents=True)
    runner_shared.save_state(
        run_dir, {"run_id": run_id, "repo": str(repo), "queue": []}
    )
    qid = "01-ans001-a1-color"
    question_inbox.write_question(
        run_dir,
        {
            "position": 1,
            "id6": "ans001",
            "action": "execute",
            "configured_file": str(plan),
            "repo": str(repo),
            "run_id": run_id,
        },
        {
            "question_id": qid,
            "text": "Which storage?",
            "options": ["SQLite", "Memory"],
            "allow_free_text": True,
            "evidence": ["Local storage"],
        },
    )

    plain = _run_cli(repo, ["runs", "answer", run_id, "--no-interactive", "--no-color"])
    assert plain.returncode == 0
    assert "\x1b[" not in plain.stdout
    assert "Evidence" in plain.stdout

    colored = _run_cli(
        repo,
        ["runs", "answer", run_id, "--interactive", "--color"],
        input_str="1\n",
    )
    assert colored.returncode == 0
    assert "\x1b[38;5;67m╭─" in colored.stdout
    assert "\ue0b6" in colored.stdout and "\ue0b4" in colored.stdout
    assert "\x1b[48;5;" in colored.stdout
    assert (
        json.loads((run_dir / "answers" / f"{qid}.json").read_text())["answer"]
        == "SQLite"
    )


def test_runs_answer_interactive_and_ansi_stripped(tmp_path: Path) -> None:
    """E-02 / V-02: Interactive form answers two questions via piped stdin, strips ANSI from question text."""
    repo = _create_test_repo(tmp_path)
    plan = _create_plan_file(repo, "ans001", setid="qans", order=1)

    run_dir = repo / ".aw" / "records" / "runs" / "run-20261017T230000Z-000001"
    run_dir.mkdir(parents=True, exist_ok=True)
    runner_shared.save_state(
        run_dir,
        {
            "run_id": "run-20261017T230000Z-000001",
            "repo": str(repo),
            "queue": [],
        },
    )

    item: dict[str, Any] = {
        "position": 1,
        "id6": "ans001",
        "action": "execute",
        "configured_file": str(plan),
        "repo": str(repo),
        "run_id": "run-20261017T230000Z-000001",
    }

    # Q1: Choice with free text allowed (alphabetically first: q1-db)
    qid1 = "01-ans001-a1-q1-db"
    question_inbox.write_question(
        run_dir,
        item,
        {
            "question_id": qid1,
            "text": "Which DB engine should be used?",
            "options": ["PostgreSQL", "SQLite"],
            "allow_free_text": True,
            "evidence": ["db.py"],
        },
    )

    # Q2: Question with ANSI escape codes in text (alphabetically second: q2-ansi)
    qid2 = "01-ans001-a1-q2-ansi"
    question_inbox.write_question(
        run_dir,
        item,
        {
            "question_id": qid2,
            "text": "\x1b[31mCritical Warning\x1b[0m: select fallback policy",
            "options": ["Retry", "FailFast"],
            "allow_free_text": True,
            "evidence": ["policy.py"],
        },
    )
    question_inbox.write_projection(run_dir)

    # Interactive session providing "1\n" for Q1 (choice 0) and "Use custom policy\n" for Q2
    proc = _run_cli(
        repo,
        ["runs", "answer", "run-20261017T230000Z-000001", "--interactive"],
        input_str="1\nUse custom policy\n",
    )
    assert proc.returncode == 0
    # Both recorded
    assert proc.stdout.count("Answer: recorded") == 2
    assert "Question 1 of 2" in proc.stdout
    assert "Question 2 of 2" in proc.stdout
    assert "QID: 01-ans001-a1-q1-db" in proc.stdout
    assert "QID: 01-ans001-a1-q2-ansi" in proc.stdout
    assert "[g-" not in proc.stdout
    assert "--- Question Group:" not in proc.stdout
    assert (
        "Enter an option number, or type a free-text answer (a decision, a question, or a request for more context)."
        in proc.stdout
    )

    # Verify both answers exist on disk
    ans1_file = run_dir / "answers" / f"{qid1}.json"
    ans2_file = run_dir / "answers" / f"{qid2}.json"
    assert ans1_file.is_file()
    assert ans2_file.is_file()

    ans1_data = json.loads(ans1_file.read_text(encoding="utf-8"))
    assert ans1_data["choice"] == 0
    assert ans1_data["answer"] == "PostgreSQL"

    ans2_data = json.loads(ans2_file.read_text(encoding="utf-8"))
    assert ans2_data["answer"] == "Use custom policy"

    # Verify ANSI was stripped from stdout
    assert "Critical Warning: select fallback policy" in proc.stdout
    assert "\x1b[" not in proc.stdout
    assert "\x1b" not in proc.stdout

    # Now a second attempt to answer should report already answered or no open questions
    proc_repeat = _run_cli(
        repo,
        ["runs", "answer", "run-20261017T230000Z-000001", "--interactive"],
        input_str="1\n",
    )
    assert proc_repeat.returncode == 1
    assert (
        "already answered" in proc_repeat.stdout
        or "no open questions found" in proc_repeat.stdout
    )


def test_runs_answer_interactive_eof_preserves_earlier(tmp_path: Path) -> None:
    """E-02: EOF or interrupt mid-session preserves earlier answers."""
    repo = _create_test_repo(tmp_path)
    plan = _create_plan_file(repo, "ans002", setid="qans", order=2)

    run_dir = repo / ".aw" / "records" / "runs" / "run-20261017T230000Z-000002"
    run_dir.mkdir(parents=True, exist_ok=True)
    runner_shared.save_state(
        run_dir,
        {
            "run_id": "run-20261017T230000Z-000002",
            "repo": str(repo),
            "queue": [],
        },
    )

    item: dict[str, Any] = {
        "position": 1,
        "id6": "ans002",
        "action": "execute",
        "configured_file": str(plan),
        "repo": str(repo),
        "run_id": "run-20261017T230000Z-000002",
    }

    qid1 = "01-ans002-a1-q1"
    question_inbox.write_question(
        run_dir,
        item,
        {
            "question_id": qid1,
            "text": "Question 1?",
            "options": ["A", "B"],
        },
    )
    qid2 = "01-ans002-a1-q2"
    question_inbox.write_question(
        run_dir,
        item,
        {
            "question_id": qid2,
            "text": "Question 2?",
            "options": ["C", "D"],
        },
    )
    question_inbox.write_projection(run_dir)

    # Input answers Q1 with choice 0 ("1\n"), then closes stdin (EOF) before Q2
    proc = _run_cli(
        repo,
        ["runs", "answer", "run-20261017T230000Z-000002", "--interactive"],
        input_str="1\n",
    )
    assert proc.returncode == 0
    assert "recorded" in proc.stdout

    # Q1 is answered, Q2 has no answer file
    assert (run_dir / "answers" / f"{qid1}.json").is_file()
    assert not (run_dir / "answers" / f"{qid2}.json").exists()

    # Re-answering Q1 reports already answered
    proc_rep = _run_cli(
        repo,
        ["runs", "answer", "run-20261017T230000Z-000002", qid1, "--choice", "1"],
    )
    assert proc_rep.returncode == 1
    assert "already answered" in proc_rep.stdout


def test_runs_answer_non_interactive_and_agent(tmp_path: Path) -> None:
    """E-03 / V-03: Non-interactive form, --agent record validation, and refusal exit codes."""
    repo = _create_test_repo(tmp_path)
    plan = _create_plan_file(repo, "ans003", setid="qans", order=3)

    run_dir = repo / ".aw" / "records" / "runs" / "run-20261017T230000Z-000003"
    run_dir.mkdir(parents=True, exist_ok=True)
    runner_shared.save_state(
        run_dir,
        {
            "run_id": "run-20261017T230000Z-000003",
            "repo": str(repo),
            "queue": [],
        },
    )

    item: dict[str, Any] = {
        "position": 1,
        "id6": "ans003",
        "action": "execute",
        "configured_file": str(plan),
        "repo": str(repo),
        "run_id": "run-20261017T230000Z-000003",
    }

    qid_choice = "01-ans003-a1-q-choice"
    question_inbox.write_question(
        run_dir,
        item,
        {
            "question_id": qid_choice,
            "text": "Choose deployment target",
            "options": ["Staging", "Prod"],
            "allow_free_text": False,
        },
    )

    qid_free = "01-ans003-a1-q-free"
    question_inbox.write_question(
        run_dir,
        item,
        {
            "question_id": qid_free,
            "text": "Enter service name",
            "options": None,
            "allow_free_text": True,
        },
    )
    question_inbox.write_projection(run_dir)

    # 1. Non-interactive listing (no answer flags)
    proc_list = _run_cli(repo, ["runs", "answer", "run-20261017T230000Z-000003"])
    assert proc_list.returncode == 0
    assert "Choose deployment target" in proc_list.stdout
    assert "Enter service name" in proc_list.stdout

    # 2. Non-interactive listing under --agent
    proc_list_agent = _run_cli(
        repo, ["runs", "answer", "run-20261017T230000Z-000003", "--agent"]
    )
    assert proc_list_agent.returncode == 0
    rec_list = json.loads(proc_list_agent.stdout.strip())
    assert rec_list["schema"] == "aw.agent/v1"
    assert rec_list["kind"] == "result"
    assert rec_list["exit"] == 0
    assert rec_list["outcome"] == "ok"
    assert len(rec_list["questions"]) == 2
    assert agent_schema.validate_agent_record(rec_list) == []

    # 3. Non-interactive 1-based --choice answering under --agent
    proc_agent = _run_cli(
        repo,
        [
            "runs",
            "answer",
            "run-20261017T230000Z-000003",
            qid_choice,
            "--choice",
            "1",
            "--agent",
        ],
    )
    assert proc_agent.returncode == 0
    rec_ans = json.loads(proc_agent.stdout.strip())
    assert rec_ans["schema"] == "aw.agent/v1"
    assert rec_ans["kind"] == "result"
    assert rec_ans["exit"] == 0
    assert rec_ans["outcome"] == "ok"
    assert rec_ans["answer"]["status"] == "recorded"
    assert rec_ans["answer"]["question_id"] == qid_choice
    assert agent_schema.validate_agent_record(rec_ans) == []
    ans_choice_data = json.loads(
        (run_dir / "answers" / f"{qid_choice}.json").read_text(encoding="utf-8")
    )
    assert ans_choice_data["answer"] == "Staging"
    assert ans_choice_data["choice"] == 0

    # 4. Repeat answer exits 1 ("already")
    proc_repeat = _run_cli(
        repo,
        [
            "runs",
            "answer",
            "run-20261017T230000Z-000003",
            qid_choice,
            "--choice",
            "1",
        ],
    )
    assert proc_repeat.returncode == 1
    assert "already answered" in proc_repeat.stdout

    # Repeat under --agent exits 1
    proc_repeat_agent = _run_cli(
        repo,
        [
            "runs",
            "answer",
            "run-20261017T230000Z-000003",
            qid_choice,
            "--choice",
            "1",
            "--agent",
        ],
    )
    assert proc_repeat_agent.returncode == 1
    rec_rep = json.loads(proc_repeat_agent.stdout.strip())
    assert rec_rep["exit"] == 1
    assert rec_rep["outcome"] == "fail"
    assert rec_rep["answer"]["status"] == "already"
    assert agent_schema.validate_agent_record(rec_rep) == []

    # 5. Non-interactive --answer under --json
    proc_json = _run_cli(
        repo,
        [
            "runs",
            "answer",
            "run-20261017T230000Z-000003",
            qid_free,
            "--answer",
            "auth-svc",
            "--json",
        ],
    )
    assert proc_json.returncode == 0
    data_json = json.loads(proc_json.stdout.strip())
    assert data_json["answer"]["status"] == "recorded"
    assert data_json["answer"]["question_id"] == qid_free

    # 6. Refusal: choice out of range (exits 1, reports 1-based range 1..2, writes no answer)
    qid_choice2 = "01-ans003-a1-q-ch2"
    question_inbox.write_question(
        run_dir,
        item,
        {
            "question_id": qid_choice2,
            "text": "Option pick",
            "options": ["A", "B"],
        },
    )
    ans_ch2_file = run_dir / "answers" / f"{qid_choice2}.json"
    proc_oor = _run_cli(
        repo,
        [
            "runs",
            "answer",
            "run-20261017T230000Z-000003",
            qid_choice2,
            "--choice",
            "99",
        ],
    )
    assert proc_oor.returncode == 1
    assert "--choice 99 is outside options" in proc_oor.stdout
    assert "1..2" in proc_oor.stdout
    assert "98" not in proc_oor.stdout
    assert not ans_ch2_file.exists()

    proc_oor_zero = _run_cli(
        repo,
        [
            "runs",
            "answer",
            "run-20261017T230000Z-000003",
            qid_choice2,
            "--choice",
            "0",
        ],
    )
    assert proc_oor_zero.returncode == 1
    assert "--choice 0 is outside options" in proc_oor_zero.stdout
    assert "valid range: 1..2" in proc_oor_zero.stdout
    assert "-1" not in proc_oor_zero.stdout
    assert not ans_ch2_file.exists()

    proc_oor_neg = _run_cli(
        repo,
        [
            "runs",
            "answer",
            "run-20261017T230000Z-000003",
            qid_choice2,
            "--choice",
            "-1",
            "--agent",
        ],
    )
    assert proc_oor_neg.returncode == 1
    rec_oor_neg = json.loads(proc_oor_neg.stdout.strip())
    assert rec_oor_neg["schema"] == "aw.agent/v1"
    assert rec_oor_neg["exit"] == 1
    assert rec_oor_neg["answer"]["status"] == "rejected"
    assert "--choice -1 is outside options" in rec_oor_neg["answer"]["reason"]
    assert "valid range: 1..2" in rec_oor_neg["answer"]["reason"]
    assert agent_schema.validate_agent_record(rec_oor_neg) == []
    assert not ans_ch2_file.exists()

    proc_oor_high = _run_cli(
        repo,
        [
            "runs",
            "answer",
            "run-20261017T230000Z-000003",
            qid_choice2,
            "--choice",
            "3",
            "--json",
        ],
    )
    assert proc_oor_high.returncode == 1
    data_oor_high = json.loads(proc_oor_high.stdout.strip())
    assert data_oor_high["answer"]["status"] == "rejected"
    assert "--choice 3 is outside options" in data_oor_high["answer"]["reason"]
    assert "valid range: 1..2" in data_oor_high["answer"]["reason"]
    assert not ans_ch2_file.exists()

    # Valid 1-based --choice 2 under --json records Option 2 ("B") with 0-based choice 1
    proc_ch2_ok = _run_cli(
        repo,
        [
            "runs",
            "answer",
            "run-20261017T230000Z-000003",
            qid_choice2,
            "--choice",
            "2",
            "--json",
        ],
    )
    assert proc_ch2_ok.returncode == 0
    data_ch2_ok = json.loads(proc_ch2_ok.stdout.strip())
    assert data_ch2_ok["answer"]["status"] == "recorded"
    assert data_ch2_ok["answer"]["question_id"] == qid_choice2
    ans_ch2_data = json.loads(ans_ch2_file.read_text(encoding="utf-8"))
    assert ans_ch2_data["answer"] == "B"
    assert ans_ch2_data["choice"] == 1

    # 6b. Refusal: --choice on a zero-option question exits 1 with count: 0 message
    qid_noopts = "01-ans003-a1-q-noopts"
    question_inbox.write_question(
        run_dir,
        item,
        {
            "question_id": qid_noopts,
            "text": "Free-text only question",
            "options": None,
            "allow_free_text": True,
        },
    )
    ans_noopts_file = run_dir / "answers" / f"{qid_noopts}.json"
    proc_noopts = _run_cli(
        repo,
        [
            "runs",
            "answer",
            "run-20261017T230000Z-000003",
            qid_noopts,
            "--choice",
            "1",
        ],
    )
    assert proc_noopts.returncode == 1
    assert (
        "--choice 1 is outside options (question has no options; count: 0)"
        in proc_noopts.stdout
    )
    assert not ans_noopts_file.exists()

    # 7. Refusal: free text when allow_free_text is False (exits 1)
    qid_nofree = "01-ans003-a1-q-nofree"
    question_inbox.write_question(
        run_dir,
        item,
        {
            "question_id": qid_nofree,
            "text": "Strict choice",
            "options": ["Yes", "No"],
            "allow_free_text": False,
        },
    )
    proc_nofree = _run_cli(
        repo,
        [
            "runs",
            "answer",
            "run-20261017T230000Z-000003",
            qid_nofree,
            "--answer",
            "custom text",
        ],
    )
    assert proc_nofree.returncode == 1
    assert "not allowed when allow_free_text is false" in proc_nofree.stdout

    # 8. Refusal: malformed qid exits 2
    proc_mal = _run_cli(
        repo,
        [
            "runs",
            "answer",
            "run-20261017T230000Z-000003",
            "bad-qid!",
            "--choice",
            "1",
        ],
    )
    assert proc_mal.returncode == 2
    assert "malformed question_id" in proc_mal.stdout

    # 9. Refusal: unknown qid exits 2
    proc_unk = _run_cli(
        repo,
        [
            "runs",
            "answer",
            "run-20261017T230000Z-000003",
            "01-ans003-a1-q-unknown",
            "--choice",
            "1",
        ],
    )
    assert proc_unk.returncode == 2
    assert "unknown question_id" in proc_unk.stdout

    # 10. Usage error: --answer without question_id exits 2
    proc_missing_qid = _run_cli(
        repo,
        ["runs", "answer", "run-20261017T230000Z-000003", "--answer", "hi"],
    )
    assert proc_missing_qid.returncode == 2
    assert "--answer/--choice requires both" in proc_missing_qid.stdout


def test_live_run_questions_and_answer_with_barrier(tmp_path: Path) -> None:
    """E-04 / E-05 / V-04: Live driver run with barrier holds driver.lock; aw runs questions reads open-questions.md."""
    repo = _create_test_repo(tmp_path)
    plan1 = _create_plan_file(repo, "bar001", setid="qbar", order=1)
    plan2 = _create_plan_file(repo, "bar002", setid="qbar", order=2)

    run_id = "run-live-barrier-001"
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
    (run_dir / "prompts").mkdir(parents=True, exist_ok=True)

    gating_question = {
        "question_id": "q-arch-db",
        "text": "Approve database architecture change?",
        "artifact_id6": "bar001",
        "gates_verdict": True,
        "options": ["Approve", "Reject"],
        "allow_free_text": True,
        "evidence": ["arch.md"],
    }

    item1: dict[str, Any] = {
        "id6": "bar001",
        "setid": "qbar",
        "position": 1,
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan1),
        "attempts": [],
    }

    item2: dict[str, Any] = {
        "id6": "bar002",
        "setid": "qbar",
        "position": 2,
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan2),
        "attempts": [],
    }

    state: dict[str, Any] = {
        "repo": str(repo),
        "run_id": run_id,
        "queue": [item1, item2],
        "options": {
            "no_verify": True,
            "validate": False,
            "self_finalize": False,
            "output_mode": "quiet",
        },
    }

    runner_shared.save_state(run_dir, state)

    barrier_entered = threading.Event()
    barrier_release = threading.Event()

    def fake_turn_executor(
        state_arg: Any,
        rd_arg: Any,
        it_arg: Any,
        *args: Any,
        **kwargs: Any,
    ) -> tuple[int, str | None, Path, list[str]]:
        pos = it_arg["position"]
        cid6 = it_arg["id6"]
        out_file = rd_arg / f"outcomes/{pos:02d}-{cid6}.json"
        log_f = rd_arg / f"logs/{cid6}.log"
        log_f.parent.mkdir(parents=True, exist_ok=True)
        log_f.write_text("turn log\n", encoding="utf-8")

        if cid6 == "bar001":
            # Item 1 records executed with gating question, triggering runner park branch
            outcome_data = {
                "disposition": "executed",
                "defect_report": {"state": "none-found", "findings": []},
                "questions": [gating_question],
                "pushed": False,
            }
            out_file.write_text(json.dumps(outcome_data), encoding="utf-8")
            return (0, "ses-1", log_f, [])
        elif cid6 == "bar002":
            # Item 2 signals it has started, then waits on the barrier
            barrier_entered.set()
            barrier_release.wait(timeout=60.0)

            outcome_data = {
                "disposition": "executed",
                "defect_report": {"state": "none-found", "findings": []},
                "pushed": False,
            }
            out_file.write_text(json.dumps(outcome_data), encoding="utf-8")
            exec_dir = repo / ".aw" / "records" / "plans" / "executed"
            exec_dir.mkdir(parents=True, exist_ok=True)
            if plan2.exists():
                plan2.rename(exec_dir / plan2.name)
            return (0, "ses-1", log_f, [])
        return (1, None, log_f, [])

    # Launch driver in a background thread holding the run lock
    driver_error: list[Exception] = []

    def run_driver() -> None:
        try:
            with (
                runner_shared.locked_run(run_dir),
                mock.patch.object(oc_runipd, "driver_begin", return_value=(0, "ok")),
                mock.patch.object(
                    oc_runipd, "run_opencode", side_effect=fake_turn_executor
                ),
                coordinator_role(),
            ):
                oc_runipd.run_queue(run_dir, state)
        except Exception as exc:
            driver_error.append(exc)

    driver_thread = threading.Thread(target=run_driver, daemon=True)
    driver_thread.start()

    # Wait until Item 2 is executing and blocked on the barrier
    assert barrier_entered.wait(
        timeout=60.0
    ), f"Item 2 did not start execution (driver_error={driver_error})"

    try:
        # 1. Assert driver holds driver.lock
        assert run_viewer.driver_holder_state(run_dir) == run_viewer.HOLDER_LIVE

        # 2. aw runs questions <run-id> reads <run_dir>/open-questions.md (A10c)
        proc_qs = _run_cli_subprocess(repo, ["runs", "questions", run_id])
        assert proc_qs.returncode == 0
        assert "Approve database architecture change?" in proc_qs.stdout
        assert "01-bar001-a1-q-arch-db" in proc_qs.stdout

        # 3. aw runs answer with no run-id discovers live run and lists its open questions
        proc_ans_list = _run_cli_subprocess(repo, ["runs", "answer"])
        assert proc_ans_list.returncode == 0
        assert run_id in proc_ans_list.stdout
        assert "Approve database architecture change?" in proc_ans_list.stdout

        # 4. Answer the question from another terminal / subprocess
        qid = "01-bar001-a1-q-arch-db"
        proc_ans = _run_cli_subprocess(
            repo, ["runs", "answer", run_id, qid, "--choice", "1"]
        )
        assert proc_ans.returncode == 0
        assert "recorded" in proc_ans.stdout

        # Answer file exists on disk
        ans_file = run_dir / "answers" / f"{qid}.json"
        assert ans_file.is_file()
        ans_payload = json.loads(ans_file.read_text(encoding="utf-8"))
        assert ans_payload["choice"] == 0
        assert ans_payload["answer"] == "Approve"

    finally:
        # Release the barrier so Item 2 and the driver finish cleanly
        barrier_release.set()
        driver_thread.join(timeout=30.0)

    assert not driver_thread.is_alive(), "Driver thread failed to terminate"
    assert not driver_error, f"Driver thread raised error: {driver_error}"


def test_runs_questions_runner_no_questions_exits_1(tmp_path: Path) -> None:
    """E-04: A runner run with no open questions reports none open (exit 1)."""
    repo = _create_test_repo(tmp_path)
    run_dir = repo / ".aw" / "records" / "runs" / "run-empty-park"
    run_dir.mkdir(parents=True, exist_ok=True)
    runner_shared.save_state(
        run_dir,
        {
            "run_id": "run-empty-park",
            "repo": str(repo),
            "queue": [],
        },
    )

    proc = _run_cli(repo, ["runs", "questions", "run-empty-park"])
    assert proc.returncode == 1
    assert "_No unresolved questions._" in proc.stdout


def test_runs_questions_set_run_ledger_unchanged(tmp_path: Path) -> None:
    """E-04: Non-runner targets continue using the workflow-artifacts lookup and exit 1 when empty."""
    repo = _create_test_repo(tmp_path)

    # Create empty open-questions.md in workflow-artifacts
    proj_dir = repo / ".aw" / "workflow-artifacts" / "exec-set" / "test-set-001"
    proj_dir.mkdir(parents=True, exist_ok=True)
    (proj_dir / set_records.OPEN_QUESTIONS_FILE).write_text(
        "_No unresolved questions._\n", encoding="utf-8"
    )

    proc = _run_cli(repo, ["runs", "questions", "test-set-001"])
    assert proc.returncode == 1
    assert "_No unresolved questions._" in proc.stdout


def test_runs_answer_cli_replace_single_question(tmp_path: Path) -> None:
    """E-03 / E-04: CLI --replace updates unconsumed single-question answers (--answer, --choice) and preserves default refusal."""
    repo = _create_test_repo(tmp_path)
    plan = _create_plan_file(repo, "rep001", setid="qrep", order=1)

    run_id = "run-20261204T190000Z-rep001"
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    runner_shared.save_state(
        run_dir,
        {
            "run_id": run_id,
            "repo": str(repo),
            "queue": [],
        },
    )

    item: dict[str, Any] = {
        "position": 1,
        "id6": "rep001",
        "action": "execute",
        "configured_file": str(plan),
        "repo": str(repo),
        "run_id": run_id,
    }
    qid1 = "01-rep001-a1-q1"
    question_inbox.write_question(
        run_dir,
        item,
        {
            "question_id": qid1,
            "text": "Select rollout tier",
            "options": ["Canary", "Full"],
            "allow_free_text": True,
        },
    )
    qid2 = "01-rep001-a1-q2"
    question_inbox.write_question(
        run_dir,
        item,
        {
            "question_id": qid2,
            "text": "Optional tag name",
            "options": None,
            "allow_free_text": True,
        },
    )

    # 1. Record initial answer via 1-based --choice
    proc_init = _run_cli(repo, ["runs", "answer", run_id, qid1, "--choice", "1"])
    assert proc_init.returncode == 0
    assert "recorded" in proc_init.stdout
    ans1 = json.loads(
        (run_dir / "answers" / f"{qid1}.json").read_text(encoding="utf-8")
    )
    assert ans1["answer"] == "Canary"
    assert ans1["choice"] == 0
    first_at = ans1["answered_at"]

    # 2. Repeat without --replace keeps first-answer-wins
    proc_dup = _run_cli(
        repo, ["runs", "answer", run_id, qid1, "--answer", "Wrong overwrite"]
    )
    assert proc_dup.returncode == 1
    assert "already answered" in proc_dup.stdout
    ans1_still = json.loads(
        (run_dir / "answers" / f"{qid1}.json").read_text(encoding="utf-8")
    )
    assert ans1_still["answer"] == "Canary"
    assert ans1_still["choice"] == 0

    # 3. Replace with --answer --replace
    proc_rep_text = _run_cli(
        repo,
        ["runs", "answer", run_id, qid1, "--answer", "Gradual 10%", "--replace"],
    )
    assert proc_rep_text.returncode == 0
    assert "recorded" in proc_rep_text.stdout
    ans1_text = json.loads(
        (run_dir / "answers" / f"{qid1}.json").read_text(encoding="utf-8")
    )
    assert ans1_text["answer"] == "Gradual 10%"
    assert ans1_text["choice"] is None

    # 4. Replace again with 1-based --choice --replace
    proc_rep_choice = _run_cli(
        repo,
        ["runs", "answer", run_id, qid1, "--choice", "2", "--replace"],
    )
    assert proc_rep_choice.returncode == 0
    assert "recorded" in proc_rep_choice.stdout
    ans1_choice = json.loads(
        (run_dir / "answers" / f"{qid1}.json").read_text(encoding="utf-8")
    )
    assert ans1_choice["answer"] == "Full"
    assert ans1_choice["choice"] == 1

    # 5. First answer with --replace on qid2 records normally without answer-replaced event
    proc_first_rep = _run_cli(
        repo,
        ["runs", "answer", run_id, qid2, "--answer", "v1-rc", "--replace"],
    )
    assert proc_first_rep.returncode == 0
    assert "recorded" in proc_first_rep.stdout

    events = [
        json.loads(line)
        for line in (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    replaced_q1 = [
        e
        for e in events
        if e.get("event") == "answer-replaced" and e.get("question_id") == qid1
    ]
    assert len(replaced_q1) == 2
    assert replaced_q1[0]["previous_answer"] == "Canary"
    assert replaced_q1[0]["previous_choice"] == 0
    assert replaced_q1[0]["previous_answered_at"] == first_at
    assert replaced_q1[0]["answer"] == "Gradual 10%"
    assert replaced_q1[0]["choice"] is None
    assert "kind" not in replaced_q1[0]
    assert replaced_q1[1]["previous_answer"] == "Gradual 10%"
    assert replaced_q1[1]["answer"] == "Full"
    assert replaced_q1[1]["choice"] == 1
    assert "kind" not in replaced_q1[1]

    replaced_q2 = [
        e
        for e in events
        if e.get("event") == "answer-replaced" and e.get("question_id") == qid2
    ]
    assert replaced_q2 == []


def test_runs_answer_cli_group_and_replace(tmp_path: Path) -> None:
    """E-03 / E-04: CLI --group handles counts/reasons properly in human and --agent modes, with and without --replace."""
    repo = _create_test_repo(tmp_path)
    p1 = _create_plan_file(repo, "grp001", setid="qgrp", order=1)
    p2 = _create_plan_file(repo, "grp002", setid="qgrp", order=2)

    run_id = "run-20261204T190000Z-grp001"
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    runner_shared.save_state(
        run_dir,
        {
            "run_id": run_id,
            "repo": str(repo),
            "queue": [],
        },
    )

    q_payload = {
        "question_id": "q-shared",
        "text": "Shared migration window?",
        "options": ["Weekend", "Weekday"],
        "allow_free_text": True,
    }
    question_inbox.write_question(
        run_dir,
        {
            "position": 1,
            "id6": "grp001",
            "configured_file": str(p1),
            "repo": str(repo),
            "run_id": run_id,
        },
        q_payload,
    )
    question_inbox.write_question(
        run_dir,
        {
            "position": 2,
            "id6": "grp002",
            "configured_file": str(p2),
            "repo": str(repo),
            "run_id": run_id,
        },
        q_payload,
    )
    groups = question_inbox.group_open_questions(run_dir)
    assert len(groups) == 1
    group_id = groups[0].group_id

    member_qids = ("01-grp001-a1-q-shared", "02-grp002-a1-q-shared")

    # 0. Out-of-range --choice on group exits 1, reports 1-based range 1..2 without duplication, writes no answers
    proc_grp_oor_human = _run_cli(
        repo, ["runs", "answer", run_id, "--group", group_id, "--choice", "0"]
    )
    assert proc_grp_oor_human.returncode == 1
    assert "--choice 0 is outside options" in proc_grp_oor_human.stdout
    assert "valid range: 1..2" in proc_grp_oor_human.stdout
    assert proc_grp_oor_human.stdout.count("--choice 0 is outside options") == 1
    assert "; --choice" not in proc_grp_oor_human.stdout
    for qid in member_qids:
        assert not (run_dir / "answers" / f"{qid}.json").exists()

    proc_grp_oor_agent = _run_cli(
        repo,
        ["runs", "answer", run_id, "--group", group_id, "--choice", "3", "--agent"],
    )
    assert proc_grp_oor_agent.returncode == 1
    rec_grp_oor = json.loads(proc_grp_oor_agent.stdout.strip())
    assert agent_schema.validate_agent_record(rec_grp_oor) == []
    assert rec_grp_oor["answer"]["status"] == "rejected"
    assert "--choice 3 is outside options" in rec_grp_oor["answer"]["reason"]
    assert "valid range: 1..2" in rec_grp_oor["answer"]["reason"]
    assert rec_grp_oor["answer"]["recorded_count"] == 0
    assert rec_grp_oor["answer"]["refused_count"] == 2
    for qid in member_qids:
        assert not (run_dir / "answers" / f"{qid}.json").exists()

    # 1. Human-mode group answer with 1-based --choice 1 records Option 1 ("Weekend") with choice 0
    proc_grp = _run_cli(
        repo, ["runs", "answer", run_id, "--group", group_id, "--choice", "1"]
    )
    assert proc_grp.returncode == 0
    assert "recorded (2 answer(s) written)" in proc_grp.stdout
    for qid in member_qids:
        ans_data = json.loads(
            (run_dir / "answers" / f"{qid}.json").read_text(encoding="utf-8")
        )
        assert ans_data["answer"] == "Weekend"
        assert ans_data["choice"] == 0

    # 2. Repeat without --replace under --agent reports already_count=2
    proc_already = _run_cli(
        repo,
        ["runs", "answer", run_id, "--group", group_id, "--choice", "2", "--agent"],
    )
    assert proc_already.returncode == 1
    rec_already = json.loads(proc_already.stdout.strip())
    assert agent_schema.validate_agent_record(rec_already) == []
    assert rec_already["answer"]["status"] == "already"
    assert rec_already["answer"]["recorded_count"] == 0
    assert rec_already["answer"]["already_count"] == 2
    assert rec_already["answer"]["refused_count"] == 0

    # 3. Replace group answer under --agent reports recorded_count=2
    proc_rep = _run_cli(
        repo,
        [
            "runs",
            "answer",
            run_id,
            "--group",
            group_id,
            "--answer",
            "Next Tuesday",
            "--replace",
            "--agent",
        ],
    )
    assert proc_rep.returncode == 0
    rec_rep = json.loads(proc_rep.stdout.strip())
    assert agent_schema.validate_agent_record(rec_rep) == []
    assert rec_rep["answer"]["status"] == "recorded"
    assert rec_rep["answer"]["recorded_count"] == 2
    assert rec_rep["answer"]["already_count"] == 0
    assert rec_rep["answer"]["refused_count"] == 0

    for qid in member_qids:
        ans_data = json.loads(
            (run_dir / "answers" / f"{qid}.json").read_text(encoding="utf-8")
        )
        assert ans_data["answer"] == "Next Tuesday"

    # 3b. Replace group answer with 1-based --choice 2 under --agent records Option 2 ("Weekday") with choice 1
    proc_rep_ch2 = _run_cli(
        repo,
        [
            "runs",
            "answer",
            run_id,
            "--group",
            group_id,
            "--choice",
            "2",
            "--replace",
            "--agent",
        ],
    )
    assert proc_rep_ch2.returncode == 0
    rec_rep_ch2 = json.loads(proc_rep_ch2.stdout.strip())
    assert agent_schema.validate_agent_record(rec_rep_ch2) == []
    assert rec_rep_ch2["answer"]["status"] == "recorded"
    assert rec_rep_ch2["answer"]["recorded_count"] == 2
    assert rec_rep_ch2["answer"]["already_count"] == 0
    assert rec_rep_ch2["answer"]["refused_count"] == 0

    for qid in member_qids:
        ans_data = json.loads(
            (run_dir / "answers" / f"{qid}.json").read_text(encoding="utf-8")
        )
        assert ans_data["answer"] == "Weekday"
        assert ans_data["choice"] == 1

    # 4. Unknown group exits 2 in both human and --agent modes
    proc_unk_human = _run_cli(
        repo, ["runs", "answer", run_id, "--group", "g-doesnotexist", "--answer", "x"]
    )
    assert proc_unk_human.returncode == 2
    assert "unknown group" in proc_unk_human.stdout

    proc_unk_agent = _run_cli(
        repo,
        [
            "runs",
            "answer",
            run_id,
            "--group",
            "g-doesnotexist",
            "--answer",
            "x",
            "--agent",
        ],
    )
    assert proc_unk_agent.returncode == 2
    rec_unk = json.loads(proc_unk_agent.stdout.strip())
    assert agent_schema.validate_agent_record(rec_unk) == []
    assert rec_unk["answer"]["status"] == "rejected"
    assert "unknown group" in rec_unk["answer"]["reason"]


def test_runs_answer_interactive_existing_answer_skip_confirm_and_replace(
    tmp_path: Path,
) -> None:
    """E-03 / E-04: Interactive mode shows sanitized prior answer, skips on Enter/non-r, replaces on r/R or --replace."""
    repo = _create_test_repo(tmp_path)
    plan = _create_plan_file(repo, "int001", setid="qint", order=1)

    run_id = "run-20261204T190000Z-int001"
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    runner_shared.save_state(
        run_dir,
        {
            "run_id": run_id,
            "repo": str(repo),
            "queue": [],
        },
    )

    qid = "01-int001-a1-q1"
    question_inbox.write_question(
        run_dir,
        {
            "position": 1,
            "id6": "int001",
            "configured_file": str(plan),
            "repo": str(repo),
            "run_id": run_id,
        },
        {
            "question_id": qid,
            "text": "Pick cache policy",
            "options": ["LRU", "LFU"],
            "allow_free_text": True,
        },
    )
    res_init = question_inbox.write_answer(
        run_dir,
        qid,
        answer="Initial paste",
        channel="cli",
        sender="tester",
        actor="human",
    )
    assert res_init.recorded

    # Inject ANSI escapes into the stored answer text to verify interactive display sanitizes it
    ans_path = run_dir / "answers" / f"{qid}.json"
    raw_ans = json.loads(ans_path.read_text(encoding="utf-8"))
    raw_ans["answer"] = "\x1b[31mAccidental Paste\x1b[0m"
    ans_path.write_text(json.dumps(raw_ans, indent=2) + "\n", encoding="utf-8")

    # 1. Press Enter at confirmation -> skips without modifying answer, prints sanitized prior answer + "already answered"
    proc_enter = _run_cli(
        repo,
        ["runs", "answer", run_id, "--interactive"],
        input_str="\n",
    )
    assert proc_enter.returncode == 1
    assert "already answered" in proc_enter.stdout
    assert "Accidental Paste" in proc_enter.stdout
    assert "\x1b" not in proc_enter.stdout
    assert (
        json.loads(ans_path.read_text(encoding="utf-8"))["answer"]
        == "\x1b[31mAccidental Paste\x1b[0m"
    )

    # 2. Type non-'r' input -> skips without modifying answer
    proc_other = _run_cli(
        repo,
        ["runs", "answer", run_id, "--interactive"],
        input_str="n\n",
    )
    assert proc_other.returncode == 1
    assert "already answered" in proc_other.stdout
    assert (
        json.loads(ans_path.read_text(encoding="utf-8"))["answer"]
        == "\x1b[31mAccidental Paste\x1b[0m"
    )

    # 3. Type 'r' then new free-text answer -> replaces cleanly
    proc_confirm = _run_cli(
        repo,
        ["runs", "answer", run_id, "--interactive"],
        input_str="r\nConfirmed replacement\n",
    )
    assert proc_confirm.returncode == 0
    assert "already answered" in proc_confirm.stdout
    assert "recorded" in proc_confirm.stdout
    assert (
        json.loads(ans_path.read_text(encoding="utf-8"))["answer"]
        == "Confirmed replacement"
    )

    # 4. Type uppercase 'R' then choice -> replaces cleanly
    proc_upper = _run_cli(
        repo,
        ["runs", "answer", run_id, "--interactive"],
        input_str="R\n1\n",
    )
    assert proc_upper.returncode == 0
    assert "recorded" in proc_upper.stdout
    ans_after_upper = json.loads(ans_path.read_text(encoding="utf-8"))
    assert ans_after_upper["answer"] == "LRU"
    assert ans_after_upper["choice"] == 0

    # 5. Pass --replace interactively -> shows prior answer banner and replaces directly without 'r' confirmation
    proc_flag = _run_cli(
        repo,
        ["runs", "answer", run_id, "--interactive", "--replace"],
        input_str="2\n",
    )
    assert proc_flag.returncode == 0
    assert "already answered" in proc_flag.stdout
    assert "LRU" in proc_flag.stdout
    assert "recorded" in proc_flag.stdout
    ans_after_flag = json.loads(ans_path.read_text(encoding="utf-8"))
    assert ans_after_flag["answer"] == "LFU"
    assert ans_after_flag["choice"] == 1


def test_runs_answer_v2_json_payload_and_choice_recording(tmp_path: Path) -> None:
    """V-04: aw runs answer --json emits both legacy and v2 keys; option 1 records choice=0 and clean option label."""
    repo = _create_test_repo(tmp_path)
    plan = _create_plan_file(repo, "ans020", setid="runneroq", order=1)
    run_id = "run-20261206T200000Z-000020"
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    runner_shared.save_state(
        run_dir,
        {"run_id": run_id, "repo": str(repo), "queue": []},
    )

    item: dict[str, Any] = {
        "position": 1,
        "id6": "ans020",
        "set": "runneroq",
        "action": "execute",
        "configured_file": str(plan),
        "repo": str(repo),
        "run_id": run_id,
    }
    q_path = question_inbox.write_question(
        run_dir,
        item,
        {
            "schema": "aw.question/v2",
            "qid": "q-backend",
            "artifact_id": "ans020",
            "set_id": "runneroq",
            "question_kind": "choice",
            "subject_and_purpose": "Select backend storage for v2 run answer test.",
            "evidence": ["storage.py"],
            "options": [
                {"label": "PostgreSQL", "description": "Managed relational DB."},
                {"label": "SQLite", "description": "Single-file local DB."},
            ],
            "recommendation": {
                "option": 1,
                "reason": "Supports concurrent writers.",
                "strength": "strong",
            },
            "uncertainty": None,
            "blocking": True,
            "allow_free_text": True,
        },
        attempt=1,
        repo=repo,
    )
    qid = q_path.stem

    # 1. --json listing includes both legacy and v2 keys
    proc_json = _run_cli(repo, ["runs", "answer", run_id, "--json"])
    assert proc_json.returncode == 0, proc_json.stdout + proc_json.stderr
    payload = json.loads(proc_json.stdout)
    assert len(payload["questions"]) == 1
    q_entry = payload["questions"][0]
    assert q_entry["question_id"] == qid
    assert q_entry["text"] == "Select backend storage for v2 run answer test."
    assert (
        q_entry["subject_and_purpose"]
        == "Select backend storage for v2 run answer test."
    )
    assert q_entry["options"] == ["PostgreSQL", "SQLite"]
    assert q_entry["allow_free_text"] is True
    assert q_entry["gates_verdict"] is True
    assert q_entry["blocking"] is True
    assert q_entry["schema"] == "aw.question/v2"

    # 1b. Human non-TTY list mode prints Run context and shared question box with no [g-
    proc_list = _run_cli(repo, ["runs", "answer", run_id])
    assert proc_list.returncode == 0, proc_list.stdout + proc_list.stderr
    assert f"Run: {run_id}" in proc_list.stdout
    assert "Question 1 of 1: Set: runneroq ID: ans020 QID:" in proc_list.stdout
    assert f"QID: {qid}" in proc_list.stdout
    assert "[g-" not in proc_list.stdout
    assert "Option 1: PostgreSQL" in proc_list.stdout
    assert (
        "Choose Option 1: PostgreSQL. Supports concurrent writers." in proc_list.stdout
    )

    # 2. Interactive option "1" prints box + hint + Answer: and records choice=0 with clean option label
    proc_int = _run_cli(
        repo,
        ["runs", "answer", run_id, "--interactive"],
        input_str="1\n",
    )
    assert proc_int.returncode == 0, proc_int.stdout + proc_int.stderr
    assert "Question 1 of 1" in proc_int.stdout
    assert f"QID: {qid}" in proc_int.stdout
    assert "[g-" not in proc_int.stdout
    assert "--- Question Group:" not in proc_int.stdout
    assert (
        "Enter an option number, or type a free-text answer (a decision, a question, or a request for more context).\nAnswer: "
        in proc_int.stdout
    )
    ans_data = json.loads((run_dir / "answers" / f"{qid}.json").read_text("utf-8"))
    assert ans_data["choice"] == 0
    assert ans_data["answer"] == "PostgreSQL"
    assert "{" not in ans_data["answer"]


def test_runs_answer_displays_artifact_context_and_reprompts_out_of_range_numeric(
    tmp_path: Path,
    monkeypatch: Any,
) -> None:
    """E-02/E-03/E-04: aw runs answer displays artifact title/type/path/summary, re-prompts on 0 and 99 naming 1..N, and cleans free-text control chars."""
    monkeypatch.setenv("COLUMNS", "120")
    repo = _create_test_repo(tmp_path)
    run_id = "run-20261208T120000Z-000099"
    plan_file = (
        repo
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / "20261208-askmectx-01-ans099-context-and-range.ipd.md"
    )
    plan_file.write_text(
        "---\nid: ans099\nstatus: approved\n---\n"
        "# IPD: Context And Range Plan\n\n"
        "## Goal\n\n"
        "Display naive-user artifact context and re-prompt invalid option numbers.\n",
        encoding="utf-8",
    )
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    qid1 = "01-ans099-a1-q1-range"
    qid2 = "01-ans099-a1-q2-free"
    item: dict[str, Any] = {
        "position": 1,
        "id6": "ans099",
        "set": "askmectx",
        "setid": "askmectx",
        "action": "execute",
        "status": runner_shared.AWAITING_HUMAN_STATUS,
        "configured_file": str(plan_file),
        "repo": str(repo),
        "run_id": run_id,
        "question_ids": [qid1, qid2],
    }
    runner_shared.save_state(
        run_dir,
        {"run_id": run_id, "repo": str(repo), "queue": [item]},
    )
    question_inbox.write_question(
        run_dir,
        item,
        {
            "schema": "aw.question/v2",
            "qid": "q1-range",
            "artifact_id": "ans099",
            "set_id": "askmectx",
            "question_kind": "choice",
            "subject_and_purpose": "Choose database backend.",
            "evidence": ["db.py supports two engines."],
            "options": [
                {"label": "PostgreSQL", "description": "Concurrent writes."},
                {"label": "SQLite", "description": "Zero external service."},
            ],
            "recommendation": {
                "option": 1,
                "reason": "Handles concurrent lanes.",
                "strength": "strong",
            },
            "uncertainty": "Disk footprint varies.",
            "blocking": True,
            "allow_free_text": True,
        },
        attempt=1,
        repo=repo,
    )
    question_inbox.write_question(
        run_dir,
        item,
        {
            "schema": "aw.question/v2",
            "qid": "q2-free",
            "artifact_id": "ans099",
            "set_id": "askmectx",
            "question_kind": "free_text",
            "subject_and_purpose": "State any rollout constraint.",
            "evidence": ["No rollout window is configured yet."],
            "options": [],
            "recommendation": None,
            "recommendation_strength": "none",
            "recommendation_absence_reason": "Operator timing preference.",
            "uncertainty": None,
            "blocking": True,
            "allow_free_text": True,
        },
        attempt=1,
        repo=repo,
    )

    # 1. Non-interactive list mode shows artifact title, plain type, path, summary
    proc_list = _run_cli(repo, ["runs", "answer", run_id])
    assert proc_list.returncode == 0, proc_list.stdout + proc_list.stderr
    assert "Artifact: Context And Range Plan (plan)" in proc_list.stdout
    assert f"Path: .aw/records/plans/pending/{plan_file.name}" in proc_list.stdout
    assert (
        "Summary: Display naive-user artifact context and re-prompt invalid option numbers."
        in proc_list.stdout
    )
    assert "[g-" not in proc_list.stdout

    # 2. Interactive mode: Q1 gets 0 (invalid), 99 (invalid), 2 (valid -> choice=1);
    #    Q2 gets control-char-only (re-prompt), then free text with control char cleaned.
    proc_int = _run_cli(
        repo,
        ["runs", "answer", run_id, "--interactive"],
        input_str="0\n99\n2\n\x07\nWait until Friday\x07\n",
    )
    assert proc_int.returncode == 0, proc_int.stdout + proc_int.stderr
    assert "Artifact: Context And Range Plan (plan)" in proc_int.stdout
    assert "Invalid option number 0. Enter a number in 1..2" in proc_int.stdout
    assert "Invalid option number 99. Enter a number in 1..2" in proc_int.stdout
    assert "empty after removing control characters" in proc_int.stdout

    ans1 = json.loads(
        (run_dir / "answers" / f"{qid1}.json").read_text(encoding="utf-8")
    )
    assert ans1["choice"] == 1
    assert ans1["answer"] == "SQLite"

    ans2 = json.loads(
        (run_dir / "answers" / f"{qid2}.json").read_text(encoding="utf-8")
    )
    assert ans2["choice"] is None
    assert ans2["answer"] == "Wait until Friday"


def test_runs_answer_and_questions_surface_earlier_exchange_and_linkage(
    tmp_path: Path,
) -> None:
    """80zoc-hij59 E-01/E-04 / V-04: aw runs answer (human, interactive, --json, --agent) and aw runs questions surface clarifies_question_id and chronological Earlier exchange."""
    repo = _create_test_repo(tmp_path)
    plan_file = _create_plan_file(repo, "clr099", setid="askmeclarify", order=1)

    run_id = "run-20261208T110000Z-clarify1"
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    item: dict[str, Any] = {
        "position": 1,
        "id6": "clr099",
        "setid": "askmeclarify",
        "action": "execute",
        "status": runner_shared.AWAITING_HUMAN_STATUS,
        "configured_file": str(plan_file),
        "repo": str(repo),
        "run_id": run_id,
        "attempts": [{"number": 1}, {"number": 2}],
        "question_ids": [],
    }

    p1 = question_inbox.write_question(
        run_dir,
        item,
        {
            "schema": "aw.question/v2",
            "qid": "q-policy",
            "artifact_id": "clr099",
            "set_id": "askmeclarify",
            "question_kind": "choice",
            "subject_and_purpose": "Choose retry policy for failed lane merges.",
            "evidence": ["runner_shared.py currently aborts on conflict."],
            "options": [
                {"label": "Retry once", "description": "Rebases once automatically."},
                {"label": "Park immediately", "description": "Leaves lane for review."},
            ],
            "recommendation": {
                "option": 1,
                "reason": "Resolves transient drift automatically.",
                "strength": "medium",
            },
            "uncertainty": None,
            "blocking": True,
            "allow_free_text": True,
        },
        attempt=1,
        repo=repo,
    )
    qid1 = p1.stem
    assert question_inbox.write_answer(
        run_dir,
        qid1,
        answer="what does option 2 leave on disk?",
        channel="terminal",
        sender="tester",
        actor="human",
    ).recorded
    assert question_inbox.set_question_status(
        run_dir, qid1, question_inbox.QUESTION_STATUS_ANSWERED, reason="consumed"
    )

    p2 = question_inbox.write_question(
        run_dir,
        item,
        {
            "schema": "aw.question/v2",
            "qid": "q-policy",
            "artifact_id": "clr099",
            "set_id": "askmeclarify",
            "question_kind": "choice",
            "subject_and_purpose": "Option 2 keeps the parked branch and worktree untouched on disk. Choose retry policy.",
            "evidence": [
                "runner_shared.py preserves parked branches under .aw/worktrees/."
            ],
            "options": [
                {"label": "Retry once", "description": "Rebases once automatically."},
                {"label": "Park immediately", "description": "Leaves lane for review."},
            ],
            "recommendation": {
                "option": 1,
                "reason": "Resolves transient drift automatically.",
                "strength": "medium",
            },
            "uncertainty": None,
            "blocking": True,
            "allow_free_text": True,
            "clarifies_question_id": qid1,
        },
        attempt=2,
        repo=repo,
    )
    qid2 = p2.stem
    item["question_ids"] = [qid2]
    runner_shared.save_state(
        run_dir,
        {
            "run_id": run_id,
            "repo": str(repo),
            "queue": [item],
        },
    )
    question_inbox.write_projection(run_dir)

    # 1. aw runs questions shows - Clarifies: and - Earlier exchange:
    proc_qs = _run_cli(repo, ["runs", "questions", run_id])
    assert proc_qs.returncode == 0, proc_qs.stdout + proc_qs.stderr
    assert f"- Clarifies: {qid1}" in proc_qs.stdout
    assert "- Earlier exchange:" in proc_qs.stdout
    assert "what does option 2 leave on disk?" in proc_qs.stdout

    # 2. Non-interactive human list shows Earlier exchange box section
    proc_list = _run_cli(repo, ["runs", "answer", run_id])
    assert proc_list.returncode == 0, proc_list.stdout + proc_list.stderr
    assert "Earlier exchange" in proc_list.stdout
    assert (
        f"Round 1 ({qid1}): Choose retry policy for failed lane merges."
        in proc_list.stdout
    )
    assert "Your reply: what does option 2 leave on disk?" in proc_list.stdout
    assert (
        proc_list.stdout.index("Subject and purpose:")
        < proc_list.stdout.index("Earlier exchange")
        < proc_list.stdout.index("Evidence")
    )

    # 3. --json includes clarifies_question_id and prior_exchanges while preserving existing keys
    proc_json = _run_cli(repo, ["runs", "answer", run_id, "--json"])
    assert proc_json.returncode == 0, proc_json.stdout + proc_json.stderr
    payload = json.loads(proc_json.stdout)
    assert len(payload["questions"]) == 1
    q_obj = payload["questions"][0]
    assert q_obj["question_id"] == qid2
    assert q_obj["clarifies_question_id"] == qid1
    assert len(q_obj["prior_exchanges"]) == 1
    assert q_obj["prior_exchanges"][0]["question_id"] == qid1
    assert (
        q_obj["prior_exchanges"][0]["subject_and_purpose"]
        == "Choose retry policy for failed lane merges."
    )
    assert q_obj["prior_exchanges"][0]["answer"] == "what does option 2 leave on disk?"
    assert q_obj["prior_exchanges"][0]["channel"] == "terminal"
    assert q_obj["prior_exchanges"][0]["answered_at"]

    # 4. --agent emits valid aw.agent/v1 record with clarifies_question_id and prior_exchanges
    proc_agent = _run_cli(repo, ["runs", "answer", run_id, "--agent"])
    assert proc_agent.returncode == 0, proc_agent.stdout + proc_agent.stderr
    agent_rec = json.loads(proc_agent.stdout.strip())
    assert agent_schema.validate_agent_record(agent_rec) == []
    assert agent_rec["questions"][0]["clarifies_question_id"] == qid1
    assert agent_rec["questions"][0]["prior_exchanges"][0]["question_id"] == qid1

    # 5. Interactive mode renders Earlier exchange and records option 1
    proc_int = _run_cli(
        repo,
        ["runs", "answer", run_id, "--interactive"],
        input_str="1\n",
    )
    assert proc_int.returncode == 0, proc_int.stdout + proc_int.stderr
    assert "Earlier exchange" in proc_int.stdout
    assert "what does option 2 leave on disk?" in proc_int.stdout
    stored_ans = question_inbox.read_answer(run_dir, qid2)
    assert stored_ans is not None
    assert stored_ans["choice"] == 0
    assert stored_ans["answer"] == "Retry once"
