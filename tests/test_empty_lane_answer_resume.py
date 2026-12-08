"""Behavioral tests for preserving awaiting-human EMPTY lanes and reclaimed-EMPTY fresh-lane resume.

Covers IPD 30xof-wij70 (backlog 31bar-ror67) across:
- agent_workflows.runner_shared.lane_is_awaiting_human_resume and reclaim_lanes_on_interrupt / reclaim_run_lanes
- agent_workflows.runner_shared._prior_lane_was_reclaimed_empty and execute_item_core
- agent_workflows.lanes_cli.collect_lane_rows, _resolve_lane_verdict, and run_prune
- End-to-end host parity across both oc and agy drivers.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from agent_workflows import (
    lane_containment,
    lanes_cli,
    lifecycle_style,
    question_inbox,
    runner_shared,
    worktree_lease,
)
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests import support
from tests.record_builder import RecordBuilder
from tests.support import coordinator_role


def _git(cwd: Path, *args: str) -> tuple[int, str, str]:
    proc = subprocess.run(
        ["git", *args],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def _git_ok(cwd: Path, *args: str) -> str:
    rc, out, err = _git(cwd, *args)
    assert rc == 0, f"git {' '.join(args)} failed (rc={rc}): {err or out}"
    return out


def _branch_exists(repo: Path, branch: str) -> bool:
    rc, _out, _err = _git(
        repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"
    )
    return rc == 0


def _create_repo(root: Path) -> Path:
    repo = root / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    _git_ok(repo, "init", "-b", "main", "-q")
    _git_ok(repo, "config", "user.name", "Test User")
    _git_ok(repo, "config", "user.email", "test@example.invalid")
    _git_ok(repo, "config", "commit.gpgsign", "false")
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/runs/\n.aw/records/runs/\n",
        encoding="utf-8",
    )
    (repo / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "plans" / "pending" / ".gitkeep").write_text(
        "", encoding="utf-8"
    )
    _git_ok(repo, "add", ".")
    _git_ok(repo, "commit", "-qm", "initial commit")
    return repo


def _create_plan(
    repo: Path,
    id6: str,
    *,
    bucket: str = "pending",
    status: str = "approved",
    setid: str = "elres",
    order: int = 1,
) -> Path:
    plans_dir = repo / ".aw" / "records" / "plans" / bucket
    plans_dir.mkdir(parents=True, exist_ok=True)
    plan_path = plans_dir / f"20261208-{setid}-{order:02d}-{id6}-plan.ipd.md"
    content = str(
        RecordBuilder().plan(
            title=f"Plan {id6}",
            when="2026-12-08",
            plan_role="child",
            status=status,
            set=setid,
            order=order,
            id6=id6,
            priority="medium",
            work_kind="feature",
            item_dependencies="none",
            scope_paths="README.md",
            body=(
                "## Detailed Implementation Checklist (TODO)\n"
                "- [ ] E-01 Perform task\n"
                "- [ ] V-01 Verify task"
            ),
            text_only=True,
        )
    )
    plan_path.write_text(content, encoding="utf-8")
    _git_ok(repo, "add", str(plan_path))
    _git_ok(repo, "commit", "-qm", f"add plan {id6} in {bucket}")
    return plan_path


def _make_fake_agent(tmp_path: Path) -> Path:
    return support.make_fake_executable(
        tmp_path / "fake_agent",
        r"""#!/usr/bin/env python3
import json, os, re, subprocess, sys
from pathlib import Path

if any(a in sys.argv for a in ("--version", "-v", "version", "--help", "-h")):
    print("1.0.0")
    sys.exit(0)
if any(a in sys.argv for a in ("debug", "config", "export")):
    print("{}")
    sys.exit(0)

all_text = ""
for arg in sys.argv[1:]:
    if "Required JSON outcome:" in arg:
        all_text = arg
        break
    if Path(arg).is_file():
        try:
            content = Path(arg).read_text(encoding="utf-8")
            if "Required JSON outcome:" in content:
                all_text = content
                break
        except Exception:
            pass

repo_root = None
try:
    c_git = Path(subprocess.check_output(["git", "rev-parse", "--git-common-dir"], text=True).strip())
    repo_root = c_git.resolve().parent
except Exception:
    repo_root = Path.cwd()

run_id_val = os.environ.get("AW_RUN_ID")
rd = None
if run_id_val and repo_root:
    cand = repo_root / ".aw" / "records" / "runs" / run_id_val
    if cand.is_dir():
        rd = cand

m_pos = re.search(r"Queue position: (\d+)", all_text)
m_id6 = re.search(r"Assigned IPD: ([a-zA-Z0-9-]+)", all_text)
pos = int(m_pos.group(1)) if m_pos else 1
id6 = m_id6.group(1) if m_id6 else os.environ.get("AW_ITEM_ID6", "unknown")

att_no = 1
if rd and (rd / "state.json").is_file():
    try:
        st_data = json.loads((rd / "state.json").read_text(encoding="utf-8"))
        for it in st_data.get("queue", []):
            if it.get("id6") == id6:
                pos = it.get("position", pos)
                att_no = max(len(it.get("attempts", [])), 1)
                break
    except Exception:
        pass

m_req = re.search(r"Required JSON outcome:\s+(\S+)", all_text)
if m_req:
    outcome_file_path = m_req.group(1)
    m_att = re.search(r"attempt-(\d+)", outcome_file_path)
    if m_att:
        att_no = int(m_att.group(1))
else:
    lane_sub_dir = (
        Path.cwd()
        / ".aw"
        / "state"
        / "lane-submissions"
        / (run_id_val or "run")
        / f"{pos:02d}-{id6}"
        / f"attempt-{att_no}"
    )
    outcome_file_path = str(lane_sub_dir / "outcomes" / f"{pos:02d}-{id6}.json")

argv_log = os.environ.get("FAKE_ARGV_LOG")
if argv_log:
    with Path(argv_log).open("a", encoding="utf-8") as fh:
        fh.write(
            json.dumps(
                {
                    "id6": id6,
                    "attempt": att_no,
                    "cwd": str(Path.cwd()),
                    "argv": sys.argv[1:],
                }
            )
            + "\n"
        )

payload_map = {}
raw_map = os.environ.get("FAKE_PAYLOAD_MAP_JSON")
if raw_map:
    payload_map = json.loads(raw_map)

item_cfg = payload_map.get(f"{id6}:a{att_no}") or payload_map.get(id6) or {}
emit_session = item_cfg.get("emit_session", True)
sess_id = item_cfg.get("session_id", "ses-empty-1")
if emit_session:
    print(
        json.dumps(
            {
                "event": "init",
                "conversation_id": sess_id,
                "init": {"model": "test-model"},
            }
        ),
        flush=True,
    )
    print(
        json.dumps({"type": "text", "sessionID": sess_id, "part": {"text": "working"}}),
        flush=True,
    )
else:
    print(json.dumps({"type": "text", "part": {"text": "working"}}), flush=True)

if item_cfg.get("commit"):
    f = Path(f"work_{id6}_a{att_no}.txt")
    f.write_text(f"work: {item_cfg['commit']}\n", encoding="utf-8")
    subprocess.run(["git", "add", str(f)], check=True)
    subprocess.run(["git", "commit", "-qm", str(item_cfg["commit"])], check=True)

payload_content = json.dumps(
    item_cfg.get(
        "outcome",
        {
            "disposition": "executed",
            "defect_report": {"state": "none-found", "findings": []},
            "pushed": False,
        },
    )
)

p = Path(outcome_file_path)
p.parent.mkdir(parents=True, exist_ok=True)
p.write_text(payload_content, encoding="utf-8")
sys.exit(0)
""",
    )


def _read_events(run_dir: Path) -> list[dict[str, Any]]:
    ev_path = run_dir / "events.jsonl"
    if not ev_path.is_file():
        return []
    return [
        json.loads(line)
        for line in ev_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _mock_finalize(
    target_repo: Path, plan: Path, fin_id6: str, *args: Any, **kwargs: Any
) -> tuple[int, str]:
    exec_dir = target_repo / ".aw" / "records" / "plans" / "executed"
    exec_dir.mkdir(parents=True, exist_ok=True)
    p_path = Path(plan)
    if p_path.is_file():
        dest = exec_dir / p_path.name
        dest.write_text(p_path.read_text(encoding="utf-8"), encoding="utf-8")
        try:
            rel_p = str(p_path.relative_to(target_repo))
            rel_d = str(dest.relative_to(target_repo))
            _git(target_repo, "rm", "-q", rel_p)
            _git(target_repo, "add", rel_d)
            _git(target_repo, "commit", "-qm", f"finalize {fin_id6}")
        except ValueError:
            p_path.unlink()
    return 0, "ok"


def _write_complete_receipt(run_dir: Path, item: dict[str, Any], attempt: int) -> None:
    receipt_path = lane_containment.collection_receipt_path(run_dir, item, attempt)
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "status": lane_containment.RECEIPT_COMPLETE,
                "attempt": attempt,
                "submissions": [],
                "collected": [],
                "failed": [],
            }
        ),
        encoding="utf-8",
    )


def _gating_question(id6: str, qid: str = "q-choice") -> dict[str, Any]:
    return {
        "question_id": qid,
        "text": "Which mode should be used?",
        "artifact_id6": id6,
        "gates_verdict": True,
        "evidence": ["README.md"],
    }


def _driver_and_options(runner_name: str, fake_bin: Path) -> tuple[Any, dict[str, Any]]:
    options: dict[str, Any] = {
        "no_verify": True,
        "validate": False,
        "self_finalize": True,
        "output_mode": "quiet",
    }
    if runner_name == "oc":
        options["opencode"] = str(fake_bin)
        return oc_runipd, options
    options["agy"] = str(fake_bin)
    return agy_runipd, options


# ======================================================================================
# E-04(2): End-to-end EMPTY lane park -> run-end reclaim -> answer -> resume (oc & agy)
# ======================================================================================


@pytest.mark.parametrize("runner_name", ["oc", "agy"])
def test_e2e_empty_lane_park_reclaim_answer_resume_with_session(
    tmp_path: Path, runner_name: str
) -> None:
    """Isolated turn parks awaiting-human with 0 commits + session_id; run-end preserves lane; resume succeeds."""
    repo = _create_repo(tmp_path)
    fake_bin = _make_fake_agent(tmp_path)
    plan_path = _create_plan(repo, "emp101", setid="elres", order=1)

    run_id = f"run-emp-sess-{runner_name}"
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    driver_mod, options = _driver_and_options(runner_name, fake_bin)
    item: dict[str, Any] = {
        "id6": "emp101",
        "setid": "elres",
        "position": 1,
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan_path),
        "attempts": [],
    }
    state: dict[str, Any] = {
        "repo": str(repo),
        "run_id": run_id,
        "queue": [item],
        "options": options,
    }
    runner_shared.save_state(run_dir, state)

    payload_map = {
        "emp101:a1": {
            "emit_session": True,
            "session_id": f"ses-{runner_name}-1",
            "outcome": {
                "disposition": "partial",
                "defect_report": {"state": "none-found", "findings": []},
                "questions": [_gating_question("emp101", "q-mode")],
                "pushed": False,
            },
        },
        "emp101:a2": {
            "emit_session": True,
            "session_id": f"ses-{runner_name}-1",
            "commit": "implement after human answer",
            "outcome": {
                "disposition": "executed",
                "defect_report": {"state": "none-found", "findings": []},
                "pushed": False,
            },
        },
    }

    with (
        mock.patch.object(driver_mod, "driver_begin", return_value=(0, "ok")),
        mock.patch.dict(os.environ, {"FAKE_PAYLOAD_MAP_JSON": json.dumps(payload_map)}),
        coordinator_role(),
    ):
        driver_mod.execute_item(run_dir, state, item, recovery=False)

    assert item["status"] == runner_shared.AWAITING_HUMAN_STATUS
    assert len(item["attempts"]) == 1
    att1 = item["attempts"][0]
    assert att1.get("session_id") == f"ses-{runner_name}-1"
    lane_id = item["preserved_lane_id"]
    lane_branch = item["preserved_branch"]
    lane_wt = Path(item["preserved_worktree"])
    assert lane_wt.is_dir()
    assert _branch_exists(repo, lane_branch)
    # Confirm zero commits ahead (EMPTY lane)
    st_before = worktree_lease.inspect_lane(repo, lane_id)
    assert st_before.state == worktree_lease.LANE_EMPTY
    assert st_before.commits_ahead == 0

    # Run-end cleanup must preserve the EMPTY awaiting-human lane
    reclaimed = driver_mod.reclaim_run_lanes(repo, run_dir, state)
    assert len(reclaimed) == 1
    assert reclaimed[0]["action"] == "preserved"
    assert lane_containment.RETENTION_AWAITING_HUMAN in (
        reclaimed[0].get("retention_reason_codes") or []
    )
    assert lane_wt.is_dir()
    assert _branch_exists(repo, lane_branch)
    assert item["preserved_lane_id"] == lane_id
    assert lane_containment.RETENTION_AWAITING_HUMAN in (
        item.get("preserved_retention_reasons") or []
    )
    assert state.get("lanes_summary") == "lanes: 0 removed, 1 kept (aw lanes list)"

    events_after_reclaim = _read_events(run_dir)
    preserved_evs = [
        e for e in events_after_reclaim if e.get("event") == "lane-preserved-at-run-end"
    ]
    assert len(preserved_evs) == 1
    assert (
        lane_containment.RETENTION_AWAITING_HUMAN
        in preserved_evs[0]["retention_reasons"]
    )
    assert not [
        e for e in events_after_reclaim if e.get("event") == "lane-reclaimed-at-run-end"
    ]

    # Answer question, drain answers, and resume
    qid = item["question_ids"][0]
    ans_res = question_inbox.write_answer(
        run_dir,
        qid,
        answer="use fast mode",
        channel="cli",
        sender="tester",
        actor="human",
    )
    assert ans_res.status == "recorded"
    requeued = runner_shared.consume_answers(run_dir, state)
    assert "emp101" in requeued
    assert item["status"] == "queued"
    assert item["resume_with_answers"] is True

    with (
        mock.patch.object(driver_mod, "driver_begin", return_value=(0, "ok")),
        mock.patch.object(driver_mod, "driver_finalize", side_effect=_mock_finalize),
        mock.patch.object(
            driver_mod,
            "run_suite_check",
            return_value=runner_shared.SuiteCheckResult(
                True, 0, "ok", "ok", "", 1.0, 0.1
            ),
        ),
        mock.patch.dict(os.environ, {"FAKE_PAYLOAD_MAP_JSON": json.dumps(payload_map)}),
        coordinator_role(),
    ):
        driver_mod.execute_item(run_dir, state, item, recovery=False)

    assert item["status"] == "executed"
    assert len(item["attempts"]) == 2
    att2 = item["attempts"][1]
    assert att2["worktree_disposition"] == "adopted"
    assert att2["worktree_branch"] == lane_branch
    assert att2["answer_resume"] == "session"

    all_events = _read_events(run_dir)
    assert not [e for e in all_events if e.get("event") == "answer-resume-refused"]


@pytest.mark.parametrize("runner_name", ["oc", "agy"])
def test_e2e_empty_lane_park_reclaim_answer_resume_without_session(
    tmp_path: Path, runner_name: str
) -> None:
    """Isolated turn parks awaiting-human with 0 commits and no session_id; fresh-turn resume on preserved lane succeeds."""
    repo = _create_repo(tmp_path)
    fake_bin = _make_fake_agent(tmp_path)
    plan_path = _create_plan(repo, "emp102", setid="elres", order=2)

    run_id = f"run-emp-nosess-{runner_name}"
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    driver_mod, options = _driver_and_options(runner_name, fake_bin)
    item: dict[str, Any] = {
        "id6": "emp102",
        "setid": "elres",
        "position": 1,
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan_path),
        "attempts": [],
    }
    state: dict[str, Any] = {
        "repo": str(repo),
        "run_id": run_id,
        "queue": [item],
        "options": options,
    }
    runner_shared.save_state(run_dir, state)

    payload_map = {
        "emp102:a1": {
            "emit_session": False,
            "outcome": {
                "disposition": "partial",
                "defect_report": {"state": "none-found", "findings": []},
                "questions": [_gating_question("emp102", "q-nosess")],
                "pushed": False,
            },
        },
        "emp102:a2": {
            "emit_session": False,
            "commit": "implement without prior session",
            "outcome": {
                "disposition": "executed",
                "defect_report": {"state": "none-found", "findings": []},
                "pushed": False,
            },
        },
    }

    with (
        mock.patch.object(driver_mod, "driver_begin", return_value=(0, "ok")),
        mock.patch.dict(os.environ, {"FAKE_PAYLOAD_MAP_JSON": json.dumps(payload_map)}),
        coordinator_role(),
    ):
        driver_mod.execute_item(run_dir, state, item, recovery=False)

    assert item["status"] == runner_shared.AWAITING_HUMAN_STATUS
    assert item["attempts"][0].get("session_id") is None
    lane_branch = item["preserved_branch"]
    lane_wt = Path(item["preserved_worktree"])

    reclaimed = driver_mod.reclaim_run_lanes(repo, run_dir, state)
    assert reclaimed[0]["action"] == "preserved"
    assert lane_wt.is_dir()
    assert _branch_exists(repo, lane_branch)

    qid = item["question_ids"][0]
    question_inbox.write_answer(
        run_dir,
        qid,
        answer="use standard mode",
        channel="cli",
        sender="tester",
        actor="human",
    )
    assert "emp102" in runner_shared.consume_answers(run_dir, state)

    with (
        mock.patch.object(driver_mod, "driver_begin", return_value=(0, "ok")),
        mock.patch.object(driver_mod, "driver_finalize", side_effect=_mock_finalize),
        mock.patch.object(
            driver_mod,
            "run_suite_check",
            return_value=runner_shared.SuiteCheckResult(
                True, 0, "ok", "ok", "", 1.0, 0.1
            ),
        ),
        mock.patch.dict(os.environ, {"FAKE_PAYLOAD_MAP_JSON": json.dumps(payload_map)}),
        coordinator_role(),
    ):
        driver_mod.execute_item(run_dir, state, item, recovery=False)

    assert item["status"] == "executed"
    att2 = item["attempts"][1]
    assert att2["worktree_disposition"] == "adopted"
    assert att2["worktree_branch"] == lane_branch
    assert att2["answer_resume"] == "fresh: no prior session recorded"
    prompt_text = Path(att2["prompt"]).read_text(encoding="utf-8")
    assert "## Answers from the maintainer" in prompt_text
    assert "use standard mode" in prompt_text
    assert "IPD Driver Turn" in prompt_text
    assert not [
        e for e in _read_events(run_dir) if e.get("event") == "answer-resume-refused"
    ]


# ======================================================================================
# E-04(3): Reclamation guard tests for reclaim_lanes_on_interrupt and predicate boundaries
# ======================================================================================


def test_reclaim_interrupt_mode_preserves_empty_awaiting_human_lane(
    tmp_path: Path,
) -> None:
    """mode='interrupt' preserves an EMPTY awaiting-human lane without prompting, snapshotting, or tearing down."""
    repo = _create_repo(tmp_path)
    handle = worktree_lease.allocate_worktree(repo, "int201")
    worktree_lease.clear_lane_owner(repo, handle.lane_id)
    run_dir = repo / ".aw" / "records" / "runs" / "run-int201"
    run_dir.mkdir(parents=True, exist_ok=True)

    item: dict[str, Any] = {
        "id6": "int201",
        "position": 1,
        "status": runner_shared.AWAITING_HUMAN_STATUS,
        "attempts": [
            {
                "number": 1,
                "worktree": str(handle.path),
                "worktree_branch": handle.branch,
                "worktree_lane_id": handle.lane_id,
                "worktree_base": handle.base_commit,
            }
        ],
    }
    lane_containment.record_preserved_lane_state(
        item=item,
        handle=handle,
        reason="awaiting human answer for int201",
        reason_codes=[lane_containment.RETENTION_AWAITING_HUMAN],
    )
    _write_complete_receipt(run_dir, item, 1)
    state = {"run_id": "run-int201", "repo": str(repo), "queue": [item]}

    prompt_calls: list[dict[str, Any]] = []

    def _fail_if_prompted(lane: dict[str, Any], default_action: str) -> str | None:
        prompt_calls.append(dict(lane))
        return "discard"

    lanes = runner_shared.reclaim_lanes_on_interrupt(
        repo,
        run_dir,
        state,
        interactive=True,
        reason="sigint",
        mode="interrupt",
        lane_prompt=_fail_if_prompted,
    )
    assert len(lanes) == 1
    assert lanes[0]["action"] == "preserved"
    assert prompt_calls == []
    assert handle.path.is_dir()
    assert _branch_exists(repo, handle.branch)
    assert item["preserved_reason"] == "awaiting human answer for int201"
    assert item["preserved_retention_reasons"] == [
        lane_containment.RETENTION_AWAITING_HUMAN
    ]

    events = _read_events(run_dir)
    pres = [e for e in events if e.get("event") == "lane-preserved-on-interrupt"]
    assert len(pres) == 1
    assert pres[0]["state"] == worktree_lease.LANE_EMPTY
    assert pres[0]["retention_reasons"] == [lane_containment.RETENTION_AWAITING_HUMAN]
    assert not [e for e in events if e.get("event") == "lane-reclaimed-on-interrupt"]


def test_reclaim_run_end_preserves_queued_resume_with_answers_and_backfills_state(
    tmp_path: Path,
) -> None:
    """mode='run-end' preserves an EMPTY lane when status=='queued' and resume_with_answers is True."""
    repo = _create_repo(tmp_path)
    handle = worktree_lease.allocate_worktree(repo, "qra202")
    worktree_lease.clear_lane_owner(repo, handle.lane_id)
    run_dir = repo / ".aw" / "records" / "runs" / "run-qra202"
    run_dir.mkdir(parents=True, exist_ok=True)

    # Deliberately omit preserved_* to verify backfill via record_preserved_lane_state
    item: dict[str, Any] = {
        "id6": "qra202",
        "position": 1,
        "status": "queued",
        "resume_with_answers": True,
        "attempts": [
            {
                "number": 1,
                "worktree": str(handle.path),
                "worktree_branch": handle.branch,
                "worktree_lane_id": handle.lane_id,
                "worktree_base": handle.base_commit,
            }
        ],
    }
    _write_complete_receipt(run_dir, item, 1)
    state = {"run_id": "run-qra202", "repo": str(repo), "queue": [item]}

    lanes = runner_shared.reclaim_run_lanes(repo, run_dir, state)
    assert len(lanes) == 1
    assert lanes[0]["action"] == "preserved"
    assert handle.path.is_dir()
    assert _branch_exists(repo, handle.branch)
    assert item["preserved_lane_id"] == handle.lane_id
    assert item["preserved_worktree"] == str(handle.path)
    assert (
        lane_containment.RETENTION_AWAITING_HUMAN in item["preserved_retention_reasons"]
    )
    assert item["preserved_reason"]

    events = _read_events(run_dir)
    pres = [e for e in events if e.get("event") == "lane-preserved-at-run-end"]
    assert len(pres) == 1
    assert lane_containment.RETENTION_AWAITING_HUMAN in pres[0]["retention_reasons"]


def test_reclaim_run_end_preserves_non_empty_awaiting_human_retention_reason(
    tmp_path: Path,
) -> None:
    """mode='run-end' keeps RETENTION_AWAITING_HUMAN on a commit-holding awaiting-human lane without overwriting."""
    repo = _create_repo(tmp_path)
    handle = worktree_lease.allocate_worktree(repo, "com203")
    worktree_lease.clear_lane_owner(repo, handle.lane_id)
    (handle.path / "partial.txt").write_text("partial work\n", encoding="utf-8")
    _git_ok(handle.path, "add", "partial.txt")
    _git_ok(handle.path, "commit", "-qm", "partial commit")

    run_dir = repo / ".aw" / "records" / "runs" / "run-com203"
    run_dir.mkdir(parents=True, exist_ok=True)
    item: dict[str, Any] = {
        "id6": "com203",
        "position": 1,
        "status": runner_shared.AWAITING_HUMAN_STATUS,
        "attempts": [
            {
                "number": 1,
                "worktree": str(handle.path),
                "worktree_branch": handle.branch,
                "worktree_lane_id": handle.lane_id,
                "worktree_base": handle.base_commit,
            }
        ],
    }
    original_reason = "IPD com203 parked with gating question q-1"
    lane_containment.record_preserved_lane_state(
        item=item,
        handle=handle,
        reason=original_reason,
        reason_codes=[lane_containment.RETENTION_AWAITING_HUMAN],
    )
    state = {"run_id": "run-com203", "repo": str(repo), "queue": [item]}

    lanes = runner_shared.reclaim_run_lanes(repo, run_dir, state)
    assert len(lanes) == 1
    assert lanes[0]["action"] == "preserved"
    assert item["preserved_reason"] == original_reason
    assert item["preserved_retention_reasons"] == [
        lane_containment.RETENTION_AWAITING_HUMAN
    ]
    assert "holds-unmerged-work" not in item["preserved_retention_reasons"]

    events = _read_events(run_dir)
    pres = [e for e in events if e.get("event") == "lane-preserved-at-run-end"]
    assert len(pres) == 1
    assert pres[0]["retention_reason"] == original_reason
    assert pres[0]["retention_reasons"] == [lane_containment.RETENTION_AWAITING_HUMAN]


def test_reclaim_run_end_still_reclaims_ordinary_empty_lane(tmp_path: Path) -> None:
    """mode='run-end' continues reclaiming a clean EMPTY lane of a non-awaiting item with complete receipt."""
    repo = _create_repo(tmp_path)
    handle = worktree_lease.allocate_worktree(repo, "ord204")
    worktree_lease.clear_lane_owner(repo, handle.lane_id)
    run_dir = repo / ".aw" / "records" / "runs" / "run-ord204"
    run_dir.mkdir(parents=True, exist_ok=True)

    item: dict[str, Any] = {
        "id6": "ord204",
        "position": 1,
        "status": "executed",
        "attempts": [
            {
                "number": 1,
                "worktree": str(handle.path),
                "worktree_branch": handle.branch,
                "worktree_lane_id": handle.lane_id,
                "worktree_base": handle.base_commit,
            }
        ],
    }
    _write_complete_receipt(run_dir, item, 1)
    state = {"run_id": "run-ord204", "repo": str(repo), "queue": [item]}

    lanes = runner_shared.reclaim_run_lanes(repo, run_dir, state)
    assert len(lanes) == 1
    assert lanes[0]["action"] == "reclaimed"
    assert not handle.path.exists()
    assert not _branch_exists(repo, handle.branch)

    events = _read_events(run_dir)
    rec = [e for e in events if e.get("event") == "lane-reclaimed-at-run-end"]
    assert len(rec) == 1
    assert rec[0]["state"] == worktree_lease.LANE_EMPTY


def test_lane_is_awaiting_human_resume_boundaries(tmp_path: Path) -> None:
    """Older displaced lanes, preflight_parked items without lanes, and review sweep lanes are not protected."""
    repo = _create_repo(tmp_path)
    # Create an older displaced lane (attempt 1) and an active attempt-scoped lane (attempt 2)
    h1 = worktree_lease.allocate_worktree(repo, "dsp205")
    (h1.path / "old.txt").write_text("old attempt\n", encoding="utf-8")
    _git_ok(h1.path, "add", "old.txt")
    _git_ok(h1.path, "commit", "-qm", "old attempt")
    h2 = worktree_lease.allocate_worktree(repo, "dsp205")
    assert h2.lane_id != h1.lane_id
    worktree_lease.clear_lane_owner(repo, h1.lane_id)
    worktree_lease.clear_lane_owner(repo, h2.lane_id)

    item: dict[str, Any] = {
        "id6": "dsp205",
        "position": 1,
        "status": runner_shared.AWAITING_HUMAN_STATUS,
        "attempts": [
            {
                "number": 1,
                "worktree": str(h1.path),
                "worktree_branch": h1.branch,
                "worktree_lane_id": h1.lane_id,
                "worktree_base": h1.base_commit,
            },
            {
                "number": 2,
                "worktree": str(h2.path),
                "worktree_branch": h2.branch,
                "worktree_lane_id": h2.lane_id,
                "worktree_base": h2.base_commit,
            },
        ],
    }
    lane_containment.record_preserved_lane_state(
        item=item,
        handle=h2,
        reason="awaiting human on attempt 2",
        reason_codes=[lane_containment.RETENTION_AWAITING_HUMAN],
    )

    old_lane = {"lane_id": h1.lane_id, "branch": h1.branch, "worktree": str(h1.path)}
    active_lane = {"lane_id": h2.lane_id, "branch": h2.branch, "worktree": str(h2.path)}
    assert runner_shared.lane_is_awaiting_human_resume(item, old_lane) is False
    assert runner_shared.lane_is_awaiting_human_resume(item, active_lane) is True

    # preflight_parked item with no lane
    preflight_item: dict[str, Any] = {
        "id6": "pre206",
        "status": runner_shared.AWAITING_HUMAN_STATUS,
        "preflight_parked": True,
        "attempts": [],
    }
    assert (
        runner_shared.lane_is_awaiting_human_resume(
            preflight_item,
            {"lane_id": "pre206", "branch": "aw/lane/pre206", "worktree": ""},
        )
        is False
    )

    # Review sweep lane is never protected even if an awaiting item is passed
    sweep_lane = {
        "lane_id": "review-sweep-run-1",
        "branch": "aw/lane/review-sweep-run-1",
        "worktree": str(repo / ".aw" / "worktrees" / "review-sweep-run-1"),
        "status": "review-sweep",
    }
    assert runner_shared.lane_is_awaiting_human_resume(item, sweep_lane) is False
    assert runner_shared.lane_is_awaiting_human_resume(None, active_lane) is False


# ======================================================================================
# E-04(4): Defense-in-depth fresh-lane fallback when prior EMPTY/STALE lane was reclaimed
# ======================================================================================


@pytest.mark.parametrize(
    "reclaim_event,reclaim_state,advance_main",
    [
        ("lane-reclaimed-at-run-end", worktree_lease.LANE_EMPTY, False),
        ("lane-reclaimed-on-interrupt", worktree_lease.LANE_EMPTY, False),
        ("lane-reclaimed-at-run-end", worktree_lease.LANE_STALE, True),
    ],
)
def test_answer_resume_fresh_lane_after_reclaimed_empty(
    tmp_path: Path,
    reclaim_event: str,
    reclaim_state: str,
    advance_main: bool,
) -> None:
    """Pre-fix reclaimed EMPTY/STALE lane falls back to a fresh lane + fresh session with answer notice."""
    repo = _create_repo(tmp_path)
    fake_bin = _make_fake_agent(tmp_path)
    argv_log = tmp_path / "argv.jsonl"
    plan_path = _create_plan(repo, "fbk301", setid="elres", order=1)

    run_id = f"run-fbk-{reclaim_event}-{reclaim_state}"
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    item: dict[str, Any] = {
        "id6": "fbk301",
        "setid": "elres",
        "position": 1,
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan_path),
        "attempts": [],
    }
    state: dict[str, Any] = {
        "repo": str(repo),
        "run_id": run_id,
        "queue": [item],
        "options": {
            "no_verify": True,
            "validate": False,
            "self_finalize": True,
            "output_mode": "quiet",
            "opencode": str(fake_bin),
        },
    }
    runner_shared.save_state(run_dir, state)

    payload_map = {
        "fbk301:a1": {
            "emit_session": True,
            "session_id": "ses-prior-tree-1",
            "outcome": {
                "disposition": "partial",
                "defect_report": {"state": "none-found", "findings": []},
                "questions": [_gating_question("fbk301", "q-fbk")],
                "pushed": False,
            },
        },
        "fbk301:a2": {
            "emit_session": True,
            "session_id": "ses-fresh-tree-2",
            "commit": "implement on fresh lane",
            "outcome": {
                "disposition": "executed",
                "defect_report": {"state": "none-found", "findings": []},
                "pushed": False,
            },
        },
    }

    with (
        mock.patch.object(oc_runipd, "driver_begin", return_value=(0, "ok")),
        mock.patch.dict(
            os.environ,
            {
                "FAKE_PAYLOAD_MAP_JSON": json.dumps(payload_map),
                "FAKE_ARGV_LOG": str(argv_log),
            },
        ),
        coordinator_role(),
    ):
        oc_runipd.execute_item(run_dir, state, item, recovery=False)

    assert item["status"] == runner_shared.AWAITING_HUMAN_STATUS
    prior_lane_id = item["preserved_lane_id"]
    prior_branch = item["preserved_branch"]
    prior_wt = Path(item["preserved_worktree"])
    prior_base = item["preserved_base"]

    if advance_main:
        (repo / "other.txt").write_text("main advanced\n", encoding="utf-8")
        _git_ok(repo, "add", "other.txt")
        _git_ok(repo, "commit", "-qm", "advance main")

    # Simulate a pre-fix run having reclaimed the EMPTY/STALE lane and cleared preserved_*
    worktree_lease.teardown_worktree(
        repo,
        worktree_lease.WorktreeHandle(
            lane_id=prior_lane_id,
            path=prior_wt,
            branch=prior_branch,
            base_commit=prior_base,
        ),
        force=True,
    )
    lane_containment.clear_preserved_lane_state(item)
    runner_shared.append_jsonl(
        run_dir / "events.jsonl",
        {
            "at": runner_shared.utc_now(),
            "event": reclaim_event,
            "id6": "fbk301",
            "branch": prior_branch,
            "state": reclaim_state,
            "reason": "simulated pre-fix reclaim",
        },
    )
    assert (
        worktree_lease.inspect_lane(repo, prior_lane_id).state
        == worktree_lease.LANE_ABSENT
    )

    # Answer question and drain
    qid = item["question_ids"][0]
    question_inbox.write_answer(
        run_dir,
        qid,
        answer="use fresh lane mode",
        channel="cli",
        sender="tester",
        actor="human",
    )
    assert "fbk301" in runner_shared.consume_answers(run_dir, state)

    with (
        mock.patch.object(oc_runipd, "driver_begin", return_value=(0, "ok")),
        mock.patch.object(oc_runipd, "driver_finalize", side_effect=_mock_finalize),
        mock.patch.object(
            oc_runipd,
            "run_suite_check",
            return_value=runner_shared.SuiteCheckResult(
                True, 0, "ok", "ok", "", 1.0, 0.1
            ),
        ),
        mock.patch.dict(
            os.environ,
            {
                "FAKE_PAYLOAD_MAP_JSON": json.dumps(payload_map),
                "FAKE_ARGV_LOG": str(argv_log),
            },
        ),
        coordinator_role(),
    ):
        oc_runipd.execute_item(run_dir, state, item, recovery=False)

    assert item["status"] == "executed"
    assert len(item["attempts"]) == 2
    att2 = item["attempts"][1]
    assert att2["answer_resume"] == "fresh: prior empty lane was reclaimed"
    assert att2["worktree_disposition"] == "created"

    # Prompt must deliver the answer notice prepended to the full execution prompt
    prompt_text = Path(att2["prompt"]).read_text(encoding="utf-8")
    assert "## Answers from the maintainer" in prompt_text
    assert "use fresh lane mode" in prompt_text
    assert "IPD Driver Turn" in prompt_text

    # Prior tree's session must NOT be carried into the fresh lane (and no --continue)
    invocations = [
        json.loads(line)
        for line in argv_log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    att2_inv = [inv for inv in invocations if inv["attempt"] == 2][-1]
    assert "ses-prior-tree-1" not in att2_inv["argv"]
    assert "--continue" not in att2_inv["argv"]

    events = _read_events(run_dir)
    fresh_evs = [e for e in events if e.get("event") == "answer-resume-fresh-lane"]
    assert len(fresh_evs) == 1
    assert fresh_evs[0]["id6"] == "fbk301"
    assert fresh_evs[0]["prior_lane_id"] == prior_lane_id
    assert fresh_evs[0]["prior_branch"] == prior_branch
    assert not [e for e in events if e.get("event") == "answer-resume-refused"]


def test_prior_lane_was_reclaimed_empty_edge_cases(tmp_path: Path) -> None:
    """_prior_lane_was_reclaimed_empty fails closed on missing, corrupt, non-empty, merged, or superseded events."""
    run_dir = tmp_path / "run-edge"
    run_dir.mkdir(parents=True, exist_ok=True)

    # Missing file and empty inputs
    assert (
        runner_shared._prior_lane_was_reclaimed_empty(
            run_dir, "edg001", "aw/lane/edg001"
        )
        is False
    )
    assert (
        runner_shared._prior_lane_was_reclaimed_empty(run_dir, "", "aw/lane/edg001")
        is False
    )
    assert runner_shared._prior_lane_was_reclaimed_empty(run_dir, "edg001", "") is False

    # Corrupt lines, non-object JSON, HOLDS-WORK, missing state, merged_into_target=True
    (run_dir / "events.jsonl").write_text(
        "\n".join(
            [
                "",
                "{not valid json",
                json.dumps(["a", "list"]),
                json.dumps(
                    {
                        "event": "lane-reclaimed-at-run-end",
                        "id6": "edg001",
                        "branch": "aw/lane/edg001",
                        "state": worktree_lease.LANE_HOLDS_WORK,
                    }
                ),
                json.dumps(
                    {
                        "event": "lane-reclaimed-at-run-end",
                        "id6": "edg001",
                        "branch": "aw/lane/edg001",
                    }
                ),
                json.dumps(
                    {
                        "event": "lane-reclaimed-at-run-end",
                        "id6": "edg001",
                        "branch": "aw/lane/edg001",
                        "state": worktree_lease.LANE_EMPTY,
                        "merged_into_target": True,
                    }
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    assert (
        runner_shared._prior_lane_was_reclaimed_empty(
            run_dir, "edg001", "aw/lane/edg001"
        )
        is False
    )


# ======================================================================================
# E-04(5): Fail-closed refusal tests for execute_item_core answer-resume
# ======================================================================================


def _setup_parked_empty_item(
    tmp_path: Path, id6: str
) -> tuple[Path, Path, dict[str, Any], dict[str, Any], Path, str, str]:
    repo = _create_repo(tmp_path)
    fake_bin = _make_fake_agent(tmp_path)
    plan_path = _create_plan(repo, id6, setid="elref", order=1)

    run_id = f"run-ref-{id6}"
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    item: dict[str, Any] = {
        "id6": id6,
        "setid": "elref",
        "position": 1,
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan_path),
        "attempts": [],
    }
    state: dict[str, Any] = {
        "repo": str(repo),
        "run_id": run_id,
        "queue": [item],
        "options": {
            "no_verify": True,
            "validate": False,
            "self_finalize": True,
            "output_mode": "quiet",
            "opencode": str(fake_bin),
        },
    }
    runner_shared.save_state(run_dir, state)

    payload_map = {
        f"{id6}:a1": {
            "emit_session": True,
            "session_id": f"ses-{id6}",
            "outcome": {
                "disposition": "partial",
                "defect_report": {"state": "none-found", "findings": []},
                "questions": [_gating_question(id6, f"q-{id6}")],
                "pushed": False,
            },
        }
    }

    with (
        mock.patch.object(oc_runipd, "driver_begin", return_value=(0, "ok")),
        mock.patch.dict(os.environ, {"FAKE_PAYLOAD_MAP_JSON": json.dumps(payload_map)}),
        coordinator_role(),
    ):
        oc_runipd.execute_item(run_dir, state, item, recovery=False)

    assert item["status"] == runner_shared.AWAITING_HUMAN_STATUS
    lane_id = item["preserved_lane_id"]
    branch = item["preserved_branch"]
    wt = Path(item["preserved_worktree"])
    return repo, run_dir, state, item, wt, lane_id, branch


def _answer_and_resume_expecting_refusal(
    repo: Path, run_dir: Path, state: dict[str, Any], item: dict[str, Any]
) -> dict[str, Any]:
    qid = item["question_ids"][0]
    question_inbox.write_answer(
        run_dir,
        qid,
        answer="proceed anyway",
        channel="cli",
        sender="tester",
        actor="human",
    )
    assert item["id6"] in runner_shared.consume_answers(run_dir, state)

    wt_before = _git_ok(repo, "worktree", "list")
    with (
        mock.patch.object(oc_runipd, "driver_begin", return_value=(0, "ok")),
        coordinator_role(),
    ):
        oc_runipd.execute_item(run_dir, state, item, recovery=False)

    assert item["status"] == "fail-lane"
    assert item["attempts"][-1]["disposition"] == "fail-lane"
    assert _git_ok(repo, "worktree", "list") == wt_before

    events = _read_events(run_dir)
    refused = [e for e in events if e.get("event") == "answer-resume-refused"]
    assert len(refused) == 1
    assert not [e for e in events if e.get("event") == "answer-resume-fresh-lane"]
    return refused[0]


def test_answer_resume_refuses_externally_deleted_empty_lane_without_reclaim_event(
    tmp_path: Path,
) -> None:
    """Externally deleted EMPTY lane with no reclaim event refuses with fail-lane and answer-resume-refused."""
    repo, run_dir, state, item, wt, lane_id, branch = _setup_parked_empty_item(
        tmp_path, "ref401"
    )
    _git_ok(repo, "worktree", "remove", "--force", str(wt))
    _git_ok(repo, "branch", "-D", branch)
    assert (
        worktree_lease.inspect_lane(repo, lane_id).state == worktree_lease.LANE_ABSENT
    )

    refused = _answer_and_resume_expecting_refusal(repo, run_dir, state, item)
    assert "not registered in git" in refused["reason"]


def test_answer_resume_refuses_when_reclaim_invalidated_by_newer_allocation(
    tmp_path: Path,
) -> None:
    """Earlier EMPTY reclaim event invalidated by a later worktree-allocated on the same branch still refuses."""
    repo, run_dir, state, item, wt, lane_id, branch = _setup_parked_empty_item(
        tmp_path, "ref402"
    )
    # Record an older EMPTY reclaim, then a newer worktree-allocated on the same branch
    runner_shared.append_jsonl(
        run_dir / "events.jsonl",
        {
            "at": runner_shared.utc_now(),
            "event": "lane-reclaimed-at-run-end",
            "id6": "ref402",
            "branch": branch,
            "state": worktree_lease.LANE_EMPTY,
            "reason": "earlier attempt 1 reclaim",
        },
    )
    runner_shared.append_jsonl(
        run_dir / "events.jsonl",
        {
            "at": runner_shared.utc_now(),
            "event": "worktree-allocated",
            "id6": "ref402",
            "branch": branch,
            "lane_id": lane_id,
            "worktree": str(wt),
        },
    )
    # Externally delete attempt 2's lane
    _git_ok(repo, "worktree", "remove", "--force", str(wt))
    _git_ok(repo, "branch", "-D", branch)
    assert (
        worktree_lease.inspect_lane(repo, lane_id).state == worktree_lease.LANE_ABSENT
    )

    refused = _answer_and_resume_expecting_refusal(repo, run_dir, state, item)
    assert "not registered in git" in refused["reason"]


def test_answer_resume_refuses_when_branch_still_exists_despite_reclaim_event(
    tmp_path: Path,
) -> None:
    """Missing worktree with branch still present in Git refuses even when an EMPTY reclaim event exists."""
    repo, run_dir, state, item, wt, lane_id, branch = _setup_parked_empty_item(
        tmp_path, "ref403"
    )
    # Remove only the worktree, leaving the branch intact
    _git_ok(repo, "worktree", "remove", "--force", str(wt))
    assert _branch_exists(repo, branch)
    runner_shared.append_jsonl(
        run_dir / "events.jsonl",
        {
            "at": runner_shared.utc_now(),
            "event": "lane-reclaimed-at-run-end",
            "id6": "ref403",
            "branch": branch,
            "state": worktree_lease.LANE_EMPTY,
            "reason": "stale reclaim event",
        },
    )
    st = worktree_lease.inspect_lane(repo, lane_id)
    assert st.worktree_registered is False
    assert st.branch_exists is True

    refused = _answer_and_resume_expecting_refusal(repo, run_dir, state, item)
    assert "not registered in git" in refused["reason"]


def test_answer_resume_refuses_when_lane_is_not_safe_to_adopt(
    tmp_path: Path,
) -> None:
    """LANE_ABSENT with EMPTY reclaim event still refuses when lane_is_safe_to_adopt fails (foreign live owner)."""
    repo, run_dir, state, item, wt, lane_id, branch = _setup_parked_empty_item(
        tmp_path, "ref404"
    )
    _git_ok(repo, "worktree", "remove", "--force", str(wt))
    _git_ok(repo, "branch", "-D", branch)
    runner_shared.append_jsonl(
        run_dir / "events.jsonl",
        {
            "at": runner_shared.utc_now(),
            "event": "lane-reclaimed-at-run-end",
            "id6": "ref404",
            "branch": branch,
            "state": worktree_lease.LANE_EMPTY,
            "reason": "reclaimed empty",
        },
    )
    # Write a foreign live owner record (parent process PID + start token)
    ppid = os.getppid()
    token = worktree_lease._process_start_token(ppid)
    worktree_lease.write_lane_owner(
        repo,
        lane_id,
        pid=ppid,
        start_token=token,
        run_id="run-foreign-live",
        role="worker",
    )
    assert (
        worktree_lease.inspect_lane(repo, lane_id).state == worktree_lease.LANE_ABSENT
    )

    refused = _answer_and_resume_expecting_refusal(repo, run_dir, state, item)
    assert "not safe to adopt" in refused["reason"]


# ======================================================================================
# E-04(6): lanes_cli coherence (aw lanes list / aw lanes prune)
# ======================================================================================


def test_lanes_cli_keeps_awaiting_human_and_resume_with_answers_empty_lanes(
    tmp_path: Path,
) -> None:
    """aw lanes list marks awaiting-human / resume_with_answers EMPTY lanes keep: awaiting human; prune keeps them."""
    repo = _create_repo(tmp_path)

    # 1. Pending plan with awaiting-human EMPTY lane -> keep: awaiting human
    p_wait = _create_plan(repo, "awa501", bucket="pending", status="approved", order=1)
    h_wait = worktree_lease.allocate_worktree(repo, "awa501")
    worktree_lease.clear_lane_owner(repo, h_wait.lane_id)

    # 2. Pending plan with queued + resume_with_answers=True EMPTY lane -> keep: awaiting human
    p_res = _create_plan(repo, "res502", bucket="pending", status="approved", order=2)
    h_res = worktree_lease.allocate_worktree(repo, "res502")
    worktree_lease.clear_lane_owner(repo, h_res.lane_id)

    # 3. Executed plan on main with an EMPTY lane -> VERDICT_REMOVABLE_SUPERSEDED
    p_sup_empty = _create_plan(
        repo, "sup503", bucket="executed", status="executed", order=3
    )
    h_sup_empty = worktree_lease.allocate_worktree(repo, "sup503")
    worktree_lease.clear_lane_owner(repo, h_sup_empty.lane_id)

    # 4. Executed plan on main with a commit-holding superseded lane -> VERDICT_REMOVABLE_SUPERSEDED
    p_sup_work = _create_plan(
        repo, "sup504", bucket="executed", status="executed", order=4
    )
    h_sup_work = worktree_lease.allocate_worktree(repo, "sup504")
    (h_sup_work.path / "stale.txt").write_text("superseded\n", encoding="utf-8")
    _git_ok(h_sup_work.path, "add", "stale.txt")
    _git_ok(h_sup_work.path, "commit", "-qm", "superseded work")
    worktree_lease.clear_lane_owner(repo, h_sup_work.lane_id)

    run_dir = repo / ".aw" / "records" / "runs" / "run-lanes-cli-501"
    run_dir.mkdir(parents=True, exist_ok=True)
    queue: list[dict[str, Any]] = [
        {
            "id6": "awa501",
            "position": 1,
            "action": "execute",
            "status": runner_shared.AWAITING_HUMAN_STATUS,
            "configured_file": str(p_wait),
            "preserved_lane_id": h_wait.lane_id,
            "preserved_branch": h_wait.branch,
            "preserved_worktree": str(h_wait.path),
            "attempts": [
                {
                    "number": 1,
                    "worktree": str(h_wait.path),
                    "worktree_branch": h_wait.branch,
                    "worktree_lane_id": h_wait.lane_id,
                }
            ],
        },
        {
            "id6": "res502",
            "position": 2,
            "action": "execute",
            "status": "queued",
            "resume_with_answers": True,
            "configured_file": str(p_res),
            "preserved_lane_id": h_res.lane_id,
            "preserved_branch": h_res.branch,
            "preserved_worktree": str(h_res.path),
            "attempts": [
                {
                    "number": 1,
                    "worktree": str(h_res.path),
                    "worktree_branch": h_res.branch,
                    "worktree_lane_id": h_res.lane_id,
                }
            ],
        },
        {
            "id6": "sup503",
            "position": 3,
            "action": "execute",
            "status": runner_shared.AWAITING_HUMAN_STATUS,
            "configured_file": str(p_sup_empty),
            "preserved_lane_id": h_sup_empty.lane_id,
            "preserved_branch": h_sup_empty.branch,
            "preserved_worktree": str(h_sup_empty.path),
            "attempts": [
                {
                    "number": 1,
                    "worktree": str(h_sup_empty.path),
                    "worktree_branch": h_sup_empty.branch,
                    "worktree_lane_id": h_sup_empty.lane_id,
                }
            ],
        },
        {
            "id6": "sup504",
            "position": 4,
            "action": "execute",
            "status": runner_shared.AWAITING_HUMAN_STATUS,
            "configured_file": str(p_sup_work),
            "preserved_lane_id": h_sup_work.lane_id,
            "preserved_branch": h_sup_work.branch,
            "preserved_worktree": str(h_sup_work.path),
            "attempts": [
                {
                    "number": 1,
                    "worktree": str(h_sup_work.path),
                    "worktree_branch": h_sup_work.branch,
                    "worktree_lane_id": h_sup_work.lane_id,
                }
            ],
        },
    ]
    for item in queue:
        _write_complete_receipt(run_dir, item, 1)

    state = {"run_id": "run-lanes-cli-501", "repo": str(repo), "queue": queue}
    (run_dir / "state.json").write_text(json.dumps(state, indent=2), encoding="utf-8")

    # Verify styling mapping for VERDICT_KEEP_AWAITING_HUMAN
    resolved_style = lanes_cli._resolve_lane_verdict(
        lanes_cli.VERDICT_KEEP_AWAITING_HUMAN
    )
    assert resolved_style.stage == lifecycle_style.WAITING_INPUT

    rows = lanes_cli.collect_lane_rows(repo)
    verdicts = {r.lane: r.verdict for r in rows}
    assert verdicts["awa501"] == lanes_cli.VERDICT_KEEP_AWAITING_HUMAN
    assert verdicts["res502"] == lanes_cli.VERDICT_KEEP_AWAITING_HUMAN
    assert verdicts["sup503"] == lanes_cli.VERDICT_REMOVABLE_SUPERSEDED
    assert verdicts["sup504"] == lanes_cli.VERDICT_REMOVABLE_SUPERSEDED

    rc = lanes_cli.run_prune(
        argparse.Namespace(
            dir=str(repo),
            apply=True,
            agent=False,
            json=False,
            no_color=True,
            include_unrecorded=False,
        )
    )
    assert rc == 0

    # Both active awaiting-human / resume-with-answers EMPTY lanes survive prune --apply
    assert h_wait.path.is_dir()
    assert _branch_exists(repo, h_wait.branch)
    assert h_res.path.is_dir()
    assert _branch_exists(repo, h_res.branch)

    # Both superseded lanes (EMPTY and commit-holding) were pruned
    assert not h_sup_empty.path.exists()
    assert not _branch_exists(repo, h_sup_empty.branch)
    assert not h_sup_work.path.exists()
    assert not _branch_exists(repo, h_sup_work.branch)
