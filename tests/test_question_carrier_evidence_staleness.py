"""Behavioral tests for Carrier-Evidence hash drift tolerance and stale-answer visibility."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess

import pytest

from agent_workflows import question_inbox, runner_shared
from tests import support

pytestmark = pytest.mark.core


def _init_repo_with_plan(tmp_path: Path) -> tuple[Path, Path]:
    repo = tmp_path / "repo"
    support.clone_template_git_repo(repo)
    plan = (
        repo
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / "20261206-demo-01-37vah-sat71-sample.ipd.md"
    )
    plan.parent.mkdir(parents=True, exist_ok=True)
    plan.write_text(
        "---\nid: 37vah-sat71\nstatus: approved\n---\n"
        "# IPD: Sample\n\n"
        "## Deferred / out of scope (with reason)\n\n"
        "- Follow-up helper work.\n"
        "  - Carrier: 49sem-geh94\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "add", str(plan)], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "add plan"], cwd=repo, check=True)
    return repo, plan


def _park_and_answer(
    repo: Path, plan: Path, run_dir: Path, qid: str
) -> tuple[dict, str]:
    run_dir.mkdir(parents=True, exist_ok=True)
    orig_hash = runner_shared.sha256_file(plan)
    rel_plan = plan.relative_to(repo).as_posix()
    item = {
        "id6": "37vah-sat71",
        "setid": "demo",
        "position": 1,
        "action": "execute",
        "status": runner_shared.AWAITING_HUMAN_STATUS,
        "configured_file": str(plan),
        "question_ids": [qid],
        "attempts": [],
    }
    state = {
        "repo": str(repo),
        "run_id": run_dir.name,
        "queue": [item],
    }
    runner_shared.save_state(run_dir, state)

    q_file = run_dir / "questions" / f"{qid}.json"
    q_file.parent.mkdir(parents=True, exist_ok=True)
    q_file.write_text(
        json.dumps(
            {
                "schema": "aw.question/v1",
                "question_id": qid,
                "run_id": run_dir.name,
                "artifact_id6": "37vah-sat71",
                "artifact_path": rel_plan,
                "artifact_hash": orig_hash,
                "gates_verdict": True,
                "text": "Approve narrowed validation?",
                "options": ["Yes", "No"],
                "status": "open",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    ans = question_inbox.write_answer(
        run_dir,
        qid,
        answer="Yes",
        choice=0,
        channel="terminal",
        sender="tester",
        actor="human",
    )
    assert ans.recorded is True
    return state, orig_hash


def test_carrier_evidence_only_append_does_not_mark_parked_answer_stale(
    tmp_path: Path,
) -> None:
    repo, plan = _init_repo_with_plan(tmp_path)
    run_dir = repo / ".aw" / "records" / "runs" / "run-carrier-ok"
    qid = "01-37vah-sat71-a1-q1"
    state, orig_hash = _park_and_answer(repo, plan, run_dir, qid)

    # Simulate sibling child completing and recording Carrier-Evidence on the parked plan.
    plan.write_text(
        plan.read_text(encoding="utf-8")
        + "  - Carrier-Evidence: .aw/records/plans/executed/20261206-demo-02-49sem-geh94-sibling.ipd.md\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "add", str(plan)], cwd=repo, check=True)
    subprocess.run(
        ["git", "commit", "-qm", "record Carrier-Evidence on 37vah-sat71"],
        cwd=repo,
        check=True,
    )
    new_hash = runner_shared.sha256_file(plan)
    assert new_hash != orig_hash

    requeued = runner_shared.consume_answers(run_dir, state)
    assert requeued == ["37vah-sat71"]
    assert state["queue"][0]["status"] == "queued"

    q_after = question_inbox.read_question(run_dir, qid)
    assert q_after is not None
    assert q_after["status"] != question_inbox.QUESTION_STATUS_STALE
    assert q_after["artifact_hash"] == new_hash

    events = [
        json.loads(line)
        for line in (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert any(
        e.get("event") == "answer-hash-refreshed"
        and e.get("reason") == "carrier-evidence-only-drift"
        for e in events
    )
    assert not any(e.get("event") == "answer-stale" for e in events)


def test_substantive_edit_still_marks_stale_and_surfaces_in_answers_and_summary(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, plan = _init_repo_with_plan(tmp_path)
    run_dir = repo / ".aw" / "records" / "runs" / "run-substantive-stale"
    qid = "01-37vah-sat71-a1-q1"
    state, _orig_hash = _park_and_answer(repo, plan, run_dir, qid)

    # Substantive edit on main must STILL trigger answer-stale.
    plan.write_text(
        plan.read_text(encoding="utf-8") + "\n## Goal\nChanged goal.\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "add", str(plan)], cwd=repo, check=True)
    subprocess.run(
        ["git", "commit", "-qm", "substantive plan edit"], cwd=repo, check=True
    )

    requeued = runner_shared.consume_answers(run_dir, state)
    assert requeued == []
    assert state["queue"][0]["status"] == runner_shared.AWAITING_HUMAN_STATUS

    q_after = question_inbox.read_question(run_dir, qid)
    assert q_after is not None
    assert q_after["status"] == question_inbox.QUESTION_STATUS_STALE

    ans_md = question_inbox.write_answers_file(
        run_dir, state, resume_command="aw agy run resume run-substantive-stale"
    )
    md_text = ans_md.read_text(encoding="utf-8")
    assert "## Stale questions" in md_text
    assert qid in md_text

    runner_shared.report_parked_drain_summary(run_dir, state)
    out = capsys.readouterr().out
    assert "STALE answers" in out
    assert "37vah-sat71" in out
