"""Regression tests for fail-closed first-time IPD review completion gating.

Guards that a first-time IPD review turn that exits 0 without actually completing `/plan-review`
cannot be scored `reviewed` or auto-merged onto `main`:
1. Partial edit leaving `- Status: to-review` with no `- Readiness:` and no `.review.md` ->
   `reconcile_disposition()` returns `fail-gate` with `IPD_REVIEW_INCOMPLETE_REFUSAL_CODE`.
2. Setting `- Status: reviewed` without `- Readiness:` -> returns `fail-gate` with
   `IPD_REVIEW_INCOMPLETE_REFUSAL_CODE`.
3. Setting `- Status: reviewed` + `- Readiness: go-pending-approval` without a conforming
   `.review.md` record -> returns `fail-gate` with `IPD_REVIEW_ATTESTATION_REFUSAL_CODE`.
4. Setting `- Status: reviewed` + `- Readiness: go-pending-approval` + valid `.review.md` ->
   returns `reviewed`.
5. `_promote_reviewed_plan` path: plan left `to-review` with valid `- Readiness:`, review history
   record, and valid `.review.md` -> promoted to `reviewed` and returns `reviewed`.
6. End-to-end isolated review on both `oc` and `agy`: a partial-edit turn fails closed, parks its
   partial commit off the sweep lane onto `aw/parked/<run_id>/<id6>`, resets the sweep lane, leaves
   `main` untouched, and lets a subsequent valid review integrate cleanly to `main`.
7. End-to-end non-isolated (`isolate_review=False`) partial-edit turn fails closed and does NOT
   auto-commit the partial edit onto `main`.
8. `engine.agents_managed_sections` clarifies that the general "When asked to REVIEW or report,
   do NOT modify or commit anything" rule does not override `/plan-review` and `/spec-review`.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from agent_workflows import engine, runner_shared
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests.record_builder import RecordBuilder
from tests.support import coordinator_role
from tests.test_question_parking import (
    _create_plan_file,
    _create_test_repo,
    _make_fake_agent_script,
)


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=True
    ).stdout.strip()


def _write_gate_review(
    repo: Path,
    id6: str,
    *,
    setid: str = "fg",
    order: int = 1,
    readiness: str | None = "go-pending-approval",
) -> Path:
    return Path(
        RecordBuilder(repo).review(
            id6,
            subject_type="ipd",
            set=setid,
            order=order,
            slug="plan",
            when="2026-11-29",
            reviewer="test-reviewer",
            verdict="APPROVE WITH REVISIONS APPLIED",
            review_kind="gate",
            readiness=readiness,
        )
    )


def _seed_review_case(
    tmp_path: Path,
    *,
    id6: str,
    status: str,
    readiness: str | None = None,
    history: list[str] | None = None,
    with_review_record: bool = False,
) -> tuple[Path, Path, Path, dict[str, Any]]:
    repo = _create_test_repo(tmp_path)
    plan_path = Path(
        RecordBuilder(repo).plan(
            title=f"Review Gate Plan {id6}",
            when="2026-11-29",
            slug="plan",
            plan_role="child",
            scope_paths="README.md",
            status=status,
            readiness=readiness,
            set="fg",
            order=1,
            author="tester",
            priority="medium",
            work_kind="bug",
            id6=id6,
            item_dependencies="none",
            history=history
            if history is not None
            else ["- 2026-11-29 to-review (tester): authored."],
        )
    )
    subprocess.run(["git", "add", ".aw/records"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", f"seed {id6}"], cwd=repo, check=True)

    # Simulate a turn that modified the plan (positive evidence) and wrote an outcome file.
    plan_text = plan_path.read_text(encoding="utf-8")
    plan_path.write_text(
        plan_text + "\n<!-- partial review edit -->\n", encoding="utf-8"
    )
    if with_review_record:
        _write_gate_review(repo, id6, readiness=readiness)

    run_dir = tmp_path / f"run-{id6}"
    (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
    (run_dir / "outcomes" / f"01-{id6}.json").write_text(
        json.dumps({"questions": []}), encoding="utf-8"
    )
    item: dict[str, Any] = {
        "position": 1,
        "id6": id6,
        "action": "review",
        "artifact_type": "ipd",
        "configured_file": str(plan_path.relative_to(repo)),
        "attempts": [],
    }
    return repo, plan_path, run_dir, item


def test_partial_edit_leaving_to_review_fails_closed(tmp_path: Path) -> None:
    """Exiting 0 after editing a plan while leaving to-review + no Readiness -> fail-gate."""
    repo, _plan, run_dir, item = _seed_review_case(
        tmp_path,
        id6="fg0001",
        status="to-review",
        readiness=None,
        history=[
            "- 2026-11-29 plan-review pass, partial (test): noted only.",
            "- 2026-11-29 to-review (tester): authored.",
        ],
        with_review_record=False,
    )
    disp, _ = runner_shared.reconcile_disposition(repo, item, run_dir, exit_code=0)
    assert disp == "fail-gate"
    refusal = item.get("refusal") or {}
    assert refusal.get("code") == runner_shared.IPD_REVIEW_INCOMPLETE_REFUSAL_CODE
    assert "to-review" in str(refusal.get("reason"))


def test_reviewed_without_readiness_fails_closed(tmp_path: Path) -> None:
    """Setting Status: reviewed without - Readiness: -> fail-gate."""
    repo, _plan, run_dir, item = _seed_review_case(
        tmp_path,
        id6="fg0002",
        status="reviewed",
        readiness=None,
        with_review_record=True,
    )
    disp, _ = runner_shared.reconcile_disposition(repo, item, run_dir, exit_code=0)
    assert disp == "fail-gate"
    refusal = item.get("refusal") or {}
    assert refusal.get("code") == runner_shared.IPD_REVIEW_INCOMPLETE_REFUSAL_CODE
    assert "readiness present: False" in str(refusal.get("reason"))


def test_reviewed_with_readiness_but_no_review_record_fails_closed(
    tmp_path: Path,
) -> None:
    """Setting Status: reviewed + Readiness without a .review.md -> fail-gate."""
    repo, _plan, run_dir, item = _seed_review_case(
        tmp_path,
        id6="fg0003",
        status="reviewed",
        readiness="go-pending-approval",
        with_review_record=False,
    )
    disp, _ = runner_shared.reconcile_disposition(repo, item, run_dir, exit_code=0)
    assert disp == "fail-gate"
    refusal = item.get("refusal") or {}
    assert refusal.get("code") == runner_shared.IPD_REVIEW_ATTESTATION_REFUSAL_CODE
    assert "fg0003" in str(refusal.get("reason"))


def test_reviewed_with_readiness_and_review_record_succeeds(tmp_path: Path) -> None:
    """Status: reviewed + Readiness + conforming .review.md -> reviewed."""
    repo, _plan, run_dir, item = _seed_review_case(
        tmp_path,
        id6="fg0004",
        status="reviewed",
        readiness="go-pending-approval",
        with_review_record=True,
    )
    disp, _ = runner_shared.reconcile_disposition(repo, item, run_dir, exit_code=0)
    assert disp == "reviewed"
    assert "refusal" not in item


def test_promote_reviewed_plan_succeeds_when_readiness_history_and_record_present(
    tmp_path: Path,
) -> None:
    """Plan left to-review with Readiness + review history + .review.md promotes cleanly."""
    repo, plan_path, run_dir, item = _seed_review_case(
        tmp_path,
        id6="fg0005",
        status="to-review",
        readiness="go-pending-approval",
        history=[
            "- 2026-11-29 /plan-review (tester): APPROVE WITH REVISIONS APPLIED; PR-001 FIXED.",
            "- 2026-11-29 to-review (tester): authored.",
        ],
        with_review_record=True,
    )
    disp, _ = runner_shared.reconcile_disposition(repo, item, run_dir, exit_code=0)
    assert disp == "reviewed"
    from agent_workflows import artifact_meta

    st = artifact_meta.read(
        "fg0005", project_context=artifact_meta.legacy_context(repo)
    )
    assert st.status == "reviewed"


@pytest.mark.core
def test_agents_template_carves_out_structured_review_workflows(tmp_path: Path) -> None:
    """AGENTS.md template clarifies that /aw-plan-review and /aw-spec-review may edit and write records."""
    layout = engine.resolve_target_layout(tmp_path)
    sections = engine.agents_managed_sections(layout)
    body = "\n".join(s.body for s in sections)
    assert (
        "When asked to REVIEW or report, do NOT modify or commit anything: report and wait"
        in body
    )
    assert "`/aw-plan-review`" in body
    assert "`/aw-spec-review`" in body


def _make_metastore_fake_review_agent(tmp_path: Path) -> Path:
    from tests import support

    return support.make_fake_executable(
        tmp_path / "fake_ms_review_agent",
        """#!/usr/bin/env python3
import json, os, re, subprocess, sys
from pathlib import Path

if any(a in sys.argv for a in ("--version", "-v", "version", "--help", "-h")):
    print("1.0.0")
    sys.exit(0)

print(json.dumps({"event": "init", "conversation_id": "ses-1", "init": {"model": "test-model"}}), flush=True)
print(json.dumps({"type": "text", "sessionID": "ses-1", "part": {"text": "working"}}), flush=True)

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

m_req = re.search(r"Required JSON outcome:\\s+(\\S+)", all_text)
id6 = "unknown"
if m_req:
    m_pair = re.search(r"(\\d+)-([a-zA-Z0-9]{6})", m_req.group(1))
    if m_pair:
        id6 = m_pair.group(2)

payload_map = json.loads(os.environ.get("FAKE_PAYLOAD_MAP_JSON", "{}"))
cfg = payload_map.get(id6, {})
outcome = cfg.get("outcome", {"questions": []})

if cfg.get("dirty_file"):
    dp = Path(cfg["dirty_file"])
    dp.parent.mkdir(parents=True, exist_ok=True)
    dp.write_text(dp.read_text(encoding="utf-8") + "\\n<!-- partial review edit -->\\n", encoding="utf-8")

if cfg.get("complete_review"):
    from agent_workflows import artifact_meta

    ctx = artifact_meta.legacy_context(Path.cwd())
    artifact_meta.append(
        id6,
        [
            {
                "op": "review",
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE WITH REVISIONS APPLIED",
                "readiness": "go-pending-approval",
            },
            {
                "op": "transition",
                "from": "to-review",
                "to": "reviewed",
                "message": "/plan-review (test): APPROVE WITH REVISIONS APPLIED",
            },
        ],
        dry_run=False,
        project_context=ctx,
        actor={"tool": "test-reviewer"},
    )
    subprocess.run(["git", "add", ".aw/records"], check=True)
    subprocess.run(["git", "commit", "-qm", f"review {id6} complete"], check=True)

if m_req:
    out_p = Path(m_req.group(1))
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(outcome), encoding="utf-8")
sys.exit(0)
""",
    )


@pytest.mark.parametrize("runner_name", ["oc", "agy"])
def test_incomplete_first_review_does_not_land_on_main_and_parks_cleanly(
    tmp_path: Path, runner_name: str
) -> None:
    """End-to-end on both hosts: partial-edit first review fails closed, does not touch main,
    parks off the sweep lane, and lets the next valid review integrate to main."""
    from agent_workflows import artifact_meta

    repo = _create_test_repo(tmp_path)
    fake_bin = _make_metastore_fake_review_agent(tmp_path)
    run_id = f"run-incomplete-rev-{runner_name}"
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
    (run_dir / "prompts").mkdir(parents=True, exist_ok=True)

    p1 = Path(
        RecordBuilder(repo).plan(
            title="Test Plan ir0001",
            when="2026-10-17",
            slug="plan",
            plan_role="child",
            scope_paths="README.md",
            status="to-review",
            set="revq",
            order=1,
            author="test",
            priority="medium",
            work_kind="feature",
            id6="ir0001",
            item_dependencies="none",
        )
    )
    p2 = Path(
        RecordBuilder(repo).plan(
            title="Test Plan ir0002",
            when="2026-10-17",
            slug="plan",
            plan_role="child",
            scope_paths="README.md",
            status="to-review",
            set="revq",
            order=2,
            author="test",
            priority="medium",
            work_kind="feature",
            id6="ir0002",
            item_dependencies="none",
        )
    )
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "add review plans"], cwd=repo, check=True)
    main_before = _git(repo, "rev-parse", "main")
    p1_before = p1.read_text(encoding="utf-8")

    items: list[dict[str, Any]] = [
        {
            "id6": id6,
            "setid": "revq",
            "position": n,
            "action": "review",
            "review_handler": "plan-review",
            "status": "queued",
            "configured_file": str(p),
            "attempts": [],
        }
        for n, (id6, p) in enumerate((("ir0001", p1), ("ir0002", p2)), start=1)
    ]
    state: dict[str, Any] = {
        "repo": str(repo),
        "run_id": run_id,
        "queue": items,
        "options": {
            "no_verify": True,
            "validate": False,
            "self_finalize": False,
            "isolate_review": True,
            "output_mode": "quiet",
        },
    }
    driver = oc_runipd if runner_name == "oc" else agy_runipd
    state["options"]["opencode" if runner_name == "oc" else "agy"] = str(fake_bin)
    runner_shared.save_state(run_dir, state)

    payload_map = {
        "ir0001": {
            "dirty_file": f".aw/records/plans/pending/{p1.name}",
            "outcome": {"questions": []},
        },
        "ir0002": {
            "complete_review": True,
            "outcome": {
                "disposition": "reviewed",
                "verdict": "APPROVE WITH REVISIONS APPLIED",
                "defect_report": {"state": "none-found", "findings": []},
                "pushed": False,
            },
        },
    }

    with (
        mock.patch.dict(os.environ, {"FAKE_PAYLOAD_MAP_JSON": json.dumps(payload_map)}),
        coordinator_role(),
    ):
        driver.execute_item(run_dir, state, items[0], recovery=False)

    assert items[0]["status"] == "fail-gate"
    assert (items[0].get("refusal") or {}).get(
        "code"
    ) == runner_shared.IPD_REVIEW_INCOMPLETE_REFUSAL_CODE
    assert _git(repo, "rev-parse", "main") == main_before
    assert p1.read_text(encoding="utf-8") == p1_before
    assert items[0].get("preserved_branch") == f"aw/parked/{run_id}/ir0001"

    sweep = runner_shared.review_sweep_lane_handle(state)
    assert sweep is not None
    assert _git(Path(sweep.path), "rev-parse", "HEAD") == main_before
    assert _git(Path(sweep.path), "status", "--porcelain") == ""

    with (
        mock.patch.dict(os.environ, {"FAKE_PAYLOAD_MAP_JSON": json.dumps(payload_map)}),
        coordinator_role(),
    ):
        driver.execute_item(run_dir, state, items[1], recovery=False)

    assert items[1]["status"] == "reviewed"
    assert _git(repo, "rev-parse", "main") != main_before
    assert p1.read_text(encoding="utf-8") == p1_before
    st2 = artifact_meta.read(
        "ir0002", project_context=artifact_meta.legacy_context(repo)
    )
    assert st2.status == "reviewed"


def test_non_isolated_incomplete_first_review_does_not_auto_commit_to_main(
    tmp_path: Path,
) -> None:
    """In --no-isolate-review mode, a fail-gate review must NOT auto-commit partial edits."""
    repo = _create_test_repo(tmp_path)
    fake_bin = _make_fake_agent_script(tmp_path)
    run_id = "run-noniso-incomplete"
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
    (run_dir / "prompts").mkdir(parents=True, exist_ok=True)

    p1 = _create_plan_file(
        repo,
        "ni0001",
        setid="revq",
        order=1,
        status="to-review",
        action="review",
        commit=True,
    )
    main_before = _git(repo, "rev-parse", "main")

    item: dict[str, Any] = {
        "id6": "ni0001",
        "setid": "revq",
        "position": 1,
        "action": "review",
        "review_handler": "plan-review",
        "status": "queued",
        "configured_file": str(p1),
        "attempts": [],
    }
    state: dict[str, Any] = {
        "repo": str(repo),
        "run_id": run_id,
        "queue": [item],
        "options": {
            "no_verify": True,
            "validate": False,
            "self_finalize": False,
            "isolate_review": False,
            "output_mode": "quiet",
            "opencode": str(fake_bin),
        },
    }
    runner_shared.save_state(run_dir, state)

    payload_map = {
        "ni0001": {
            "dirty_file": f".aw/records/plans/pending/{p1.name}",
            "outcome": {"questions": []},
        }
    }
    with (
        mock.patch.dict(os.environ, {"FAKE_PAYLOAD_MAP_JSON": json.dumps(payload_map)}),
        coordinator_role(),
    ):
        oc_runipd.execute_item(run_dir, state, item, recovery=False)

    assert item["status"] == "fail-gate"
    assert item.get("review_integrated") is False
    # Only a driver op: turn metadata commit (11dih-koc76 R-02(c)) may land on main.
    main_after = _git(repo, "rev-parse", "main")
    if main_after != main_before:
        subjs = _git(
            repo, "log", "--format=%s", f"{main_before}..{main_after}"
        ).splitlines()
        assert subjs and all(
            s.startswith("aw: record ") and " turn #" in s for s in subjs
        ), f"unexpected commit(s) on main: {subjs}"
        changed = _git(
            repo, "diff", "--name-only", f"{main_before}..{main_after}"
        ).splitlines()
        assert changed == [".aw/records/meta/ni0001.jsonl"], changed
