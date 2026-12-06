"""Core behavioral tests for post-cutover graduation gates and chain exclusions (44paw-num98)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from agent_workflows import cli, production_checks, runner_shared
from agent_workflows.migrations import chain as migrations_chain
from tests.record_builder import RecordBuilder

pytestmark = pytest.mark.core


def _init_git_repo(root: Path) -> Path:
    repo = root / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.invalid"], cwd=repo, check=True
    )
    subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
    for rel in (
        ".aw/records/backlog/open",
        ".aw/records/backlog/graduated",
        ".aw/records/plans/pending",
    ):
        (repo / rel).mkdir(parents=True, exist_ok=True)
    (repo / "README.md").write_text("seed\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=repo, check=True)
    return repo


def test_backlog_graduate_legitimacy_accepts_same_append_graduated_to_set(
    tmp_path: Path,
) -> None:
    """backlog_graduate_legitimacy passes when --graduated-to appends op=='set' in the same transaction."""
    repo = _init_git_repo(tmp_path)
    rb = RecordBuilder(repo)
    rb.backlog(
        id6="bg1111",
        summary="Test graduation item",
        status="open",
        priority="high",
        work_kind="feature",
    )
    rb.plan(
        id6="pl1111",
        title="Graduated Plan",
        set="bg1111",
        order=1,
        status="to-review",
        priority="high",
        work_kind="feature",
        from_backlog="bg1111",
        scope_paths="README.md",
        item_dependencies="none",
        body=(
            "## Goal\nShip it.\n\n"
            "## Detailed Implementation Checklist (TODO)\n"
            "### Task group 1: work\n"
            "- [ ] E-01 Do work\n"
            "  - Depends on: none\n"
            "  - Expected outcome: done\n"
            "  - Execution state: pending\n\n"
            "## Project conventions discovered (Step 0)\nNone.\n\n"
            "## Findings\nNone.\n\n"
            "## Proposed changes (ordered, validatable)\nNone.\n\n"
            "## Deferred / out of scope (with reason)\nNone.\n\n"
            "## Scope check\n- Over-scope: none.\n- Under-scope: none.\n\n"
            "## Required tests / validation\nNone.\n\n"
            "## Spec / documentation sync\nN/A.\n\n"
            "## Open questions\nNone.\n\n"
            "## Validation and cross-check (verify before reporting done)\n"
            "- [ ] V-01 validates E-01\n"
            "  - Required evidence: diff\n"
            "  - Observed evidence:\n"
            "  - Result: pending\n\n"
            "## Approval and execution gate\nReady.\n"
        ),
    )
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "handoff plan"], cwd=repo, check=True)
    handoff_sha = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip()

    rc = cli.main(
        [
            "backlog",
            "set",
            "graduated",
            "bg1111",
            "--graduated-to",
            "pl1111",
            "--message",
            "graduated to pl1111",
            "--yes",
            "--dir",
            str(repo),
        ]
    )
    assert rc == 0

    violations = production_checks.backlog_graduate_legitimacy(
        repo,
        "bg1111",
        handoff_commit=handoff_sha,
        status_before="open",
        host="agy",
    )
    assert violations == []


def test_check_review_lane_artifacts_loads_log_state_for_plans(
    tmp_path: Path,
) -> None:
    """check_review_lane_artifacts passes author lint on log-format pending plans in a worktree and on a branch."""
    repo = _init_git_repo(tmp_path)
    rb = RecordBuilder(repo)
    plan_path = rb.plan(
        id6="pl2222",
        title="Log-format review lane plan",
        set="lane22",
        order=1,
        status="to-review",
        priority="high",
        work_kind="feature",
        scope_paths="README.md",
        item_dependencies="none",
        body=(
            "## Goal\nValidate log-format plan.\n\n"
            "## Detailed Implementation Checklist (TODO)\n"
            "### Task group 1: work\n"
            "- [ ] E-01 Do work\n"
            "  - Depends on: none\n"
            "  - Expected outcome: done\n"
            "  - Execution state: pending\n\n"
            "## Project conventions discovered (Step 0)\nNone.\n\n"
            "## Findings\nNone.\n\n"
            "## Proposed changes (ordered, validatable)\nNone.\n\n"
            "## Deferred / out of scope (with reason)\nNone.\n\n"
            "## Scope check\n- Over-scope: none.\n- Under-scope: none.\n\n"
            "## Required tests / validation\nNone.\n\n"
            "## Spec / documentation sync\nN/A.\n\n"
            "## Open questions\nNone.\n\n"
            "## Validation and cross-check (verify before reporting done)\n"
            "- [ ] V-01 validates E-01\n"
            "  - Required evidence: diff\n"
            "  - Observed evidence:\n"
            "  - Result: pending\n\n"
            "## Approval and execution gate\nReady.\n"
        ),
    )
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "add log plan"], cwd=repo, check=True)
    rel_plan = plan_path.relative_to(repo).as_posix()

    # Worktree path check
    ok_wt, reason_wt = runner_shared.check_review_lane_artifacts(
        repo, SimpleNamespace(path=repo, branch="HEAD"), [rel_plan]
    )
    assert ok_wt, f"Expected worktree plan check to pass, got: {reason_wt}"

    # Branch-only path check (no worktree directory)
    ok_br, reason_br = runner_shared.check_review_lane_artifacts(
        repo, SimpleNamespace(path=None, branch="HEAD"), [rel_plan]
    )
    assert ok_br, f"Expected branch plan check to pass, got: {reason_br}"


def test_migrations_chain_excludes_runs_directory(tmp_path: Path) -> None:
    """migrations.chain.require_current_schema ignores markdown under .aw/records/runs/."""
    repo = _init_git_repo(tmp_path)
    runs_dir = repo / ".aw" / "records" / "runs" / "run-20261128T000000Z-1"
    runs_dir.mkdir(parents=True, exist_ok=True)
    (runs_dir / "execution-report.md").write_text(
        "# Report\n\n- Id: fake01\n- Status: draft\n", encoding="utf-8"
    )
    assert "runs" in migrations_chain._EXCLUDED_DIRNAMES
    migrations_chain.require_current_schema(repo)
