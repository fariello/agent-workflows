"""Behavioral tests for accurate RUN-DEPENDENCY-UNSATISFIABLE recovery hints and orchestrator approval warnings."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from agent_workflows import cli, runner_shared
from agent_workflows.runners import agy as agy_runipd
from tests.test_freeze_time_refusal import _init_repo, _write_plan


def test_unsatisfiable_dep_recovery_hint_matches_target_status_and_queue_membership(
    tmp_path: Path,
) -> None:
    """In-queue reviewed target advises approval (not --with-dependencies); omitted approved target advises --with-dependencies."""
    # Case 1: target is in the queue and frozen in `reviewed`
    repo1 = _init_repo(tmp_path / "r1")
    _write_plan(
        repo1, "abc123", status="reviewed", readiness="go-pending-approval", order=1
    )
    _write_plan(
        repo1,
        "efg456",
        status="approved",
        dependencies=["executed:abc123"],
        order=2,
    )
    subprocess.run(["git", "add", "-A"], cwd=repo1, check=True)
    subprocess.run(["git", "commit", "-qm", "add plans"], cwd=repo1, check=True)

    parser = agy_runipd.build_parser()
    args1 = parser.parse_args(
        ["start", "abc123", "efg456", "--prepare-only", "--repo", str(repo1)]
    )
    with pytest.raises(runner_shared.DriverError) as exc1:
        agy_runipd.initialize_run(args1)
    msg1 = str(exc1.value)
    assert "[RUN-DEPENDENCY-UNSATISFIABLE]" in msg1
    assert "Approve abc123 (aw ipd set approved abc123)" in msg1
    assert "Add it to the selection or run with --with-dependencies" not in msg1

    # Case 2: target is approved and omitted from selection -> advises --with-dependencies
    repo2 = _init_repo(tmp_path / "r2")
    _write_plan(repo2, "abc123", status="approved", order=1)
    _write_plan(
        repo2,
        "efg456",
        status="approved",
        dependencies=["executed:abc123"],
        order=2,
    )
    subprocess.run(["git", "add", "-A"], cwd=repo2, check=True)
    subprocess.run(["git", "commit", "-qm", "add plans"], cwd=repo2, check=True)

    args2 = parser.parse_args(
        ["start", "efg456", "--prepare-only", "--repo", str(repo2)]
    )
    with pytest.raises(runner_shared.DriverError) as exc2:
        agy_runipd.initialize_run(args2)
    msg2 = str(exc2.value)
    assert "[RUN-DEPENDENCY-UNSATISFIABLE]" in msg2
    assert "Add it to the selection or run with --with-dependencies" in msg2

    # Case 3: target is reviewed and omitted from selection -> advises approving AND including
    repo3 = _init_repo(tmp_path / "r3")
    _write_plan(
        repo3, "abc123", status="reviewed", readiness="go-pending-approval", order=1
    )
    _write_plan(
        repo3,
        "efg456",
        status="approved",
        dependencies=["executed:abc123"],
        order=2,
    )
    subprocess.run(["git", "add", "-A"], cwd=repo3, check=True)
    subprocess.run(["git", "commit", "-qm", "add plans"], cwd=repo3, check=True)

    args3 = parser.parse_args(
        ["start", "efg456", "--prepare-only", "--repo", str(repo3)]
    )
    with pytest.raises(runner_shared.DriverError) as exc3:
        agy_runipd.initialize_run(args3)
    msg3 = str(exc3.value)
    assert "[RUN-DEPENDENCY-UNSATISFIABLE]" in msg3
    assert "Approve abc123 (aw ipd set approved abc123)" in msg3
    assert "--with-dependencies" in msg3


def _write_orch(
    repo: Path, id6: str, setid: str, child_id6: str, child_path: Path
) -> Path:
    from agent_workflows import coverage_record
    from tests.test_freeze_time_refusal import RecordBuilder

    orch_path = Path(
        RecordBuilder(repo).plan(
            id6=id6,
            title=f"Orchestrator {id6}",
            when="2026-09-27",
            set=setid,
            order=0,
            slug="orch",
            status="reviewed",
            plan_role="orchestrator",
            scope_paths="none",
            item_dependencies=f"executed:{child_id6}",
            priority="medium",
            work_kind="feature",
            readiness="go-pending-approval",
            history=[
                "- 2026-09-27 reviewed (tester): APPROVE",
                "- 2026-09-27 /plan-review (tester): APPROVE",
            ],
            body=(
                f"## Goal\nCoordinate {setid}.\n\n"
                "## Child IPDs, sequence, and dependencies\n\n"
                "| Order | Id | Status | Plan | Depends on |\n"
                "|---|---|---|---|---|\n"
                f"| 01 | `{child_id6}` | reviewed | `{child_path.name}` | none |\n"
            ),
        )
    )
    coverage_record.write(orch_path, "pass", model="fixture", tool="test")
    return orch_path


def test_approving_orchestrator_warns_when_set_children_still_unapproved(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Approving an orchestrator alone emits an advisory warning naming unapproved children; approving together stays quiet."""
    # Repo 1: approve orchestrator alone while child is still `reviewed`
    repo1 = _init_repo(tmp_path / "orch1")
    chd1 = _write_plan(
        repo1,
        "chd001",
        status="reviewed",
        readiness="go-pending-approval",
        order=1,
        setid="myset",
    )
    _write_orch(repo1, "orc001", "myset", "chd001", chd1)
    subprocess.run(["git", "add", "-A"], cwd=repo1, check=True)
    subprocess.run(["git", "commit", "-qm", "add set"], cwd=repo1, check=True)

    rc = cli.main(
        [
            "ipd",
            "set",
            "approved",
            "orc001",
            "--no-commit",
            "--dir",
            str(repo1),
        ]
    )
    captured = capsys.readouterr()
    assert rc == 0
    assert "orchestrator orc001 (Set 'myset') is approved" in captured.err
    assert "chd001 (reviewed)" in captured.err
    assert "aw ipd set approved chd001" in captured.err

    # Repo 2: approve orchestrator AND child together -> no half-approved warning
    repo2 = _init_repo(tmp_path / "orch2")
    chd2 = _write_plan(
        repo2,
        "chd002",
        status="reviewed",
        readiness="go-pending-approval",
        order=1,
        setid="myset2",
    )
    _write_orch(repo2, "orc002", "myset2", "chd002", chd2)
    subprocess.run(["git", "add", "-A"], cwd=repo2, check=True)
    subprocess.run(["git", "commit", "-qm", "add set"], cwd=repo2, check=True)

    rc2 = cli.main(
        [
            "ipd",
            "set",
            "approved",
            "orc002",
            "chd002",
            "--no-commit",
            "--dir",
            str(repo2),
        ]
    )
    captured2 = capsys.readouterr()
    assert rc2 == 0
    assert "not yet approved" not in captured2.err
