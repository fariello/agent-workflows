"""Behavioral tests for root-blocker grouping and runnable-frontier UX (plan 31xew-duy87)."""

from __future__ import annotations

import contextlib
import io
import json
import subprocess
from pathlib import Path
from unittest import mock

import pytest

from agent_workflows import artifact_meta, coverage_record, runner_shared
from agent_workflows.runners import (
    agy as agy_runipd,
    codex as codex_runipd,
    kiro as kiro_runipd,
    oc as oc_runipd,
)
from tests import support
from tests.record_builder import RecordBuilder


BOTH_HOSTS = (
    ("oc", oc_runipd, "run_opencode"),
    ("agy", agy_runipd, "run_agy_turn"),
)

ALL_RUNNER_MODULES = (
    ("oc", oc_runipd),
    ("agy", agy_runipd),
    ("codex", codex_runipd),
    ("kiro", kiro_runipd),
)


def _init_repo(root: Path) -> Path:
    repo = root / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.invalid"], cwd=repo, check=True
    )
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=repo, check=True)
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n", encoding="utf-8"
    )
    for rel in (
        ".aw/records/plans/pending",
        ".aw/records/plans/executed",
        ".aw/records/plans/superseded",
    ):
        (repo / rel).mkdir(parents=True, exist_ok=True)
    (repo / "README.md").write_text("demo\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=repo, check=True)
    return repo


def _commit_all(repo: Path, msg: str = "add plans") -> None:
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", msg], cwd=repo, check=True)


def _write_plan(
    repo: Path,
    id6: str,
    *,
    order: int,
    status: str = "approved",
    setid: str = "demo",
    dependencies: list[str] | None = None,
    scope_paths: str = "README.md, src/demo.txt",
    readiness: str | None = None,
    approval: str | None = None,
) -> Path:
    gated = status in ("reviewed", "approved", "auto-approved", "executed")
    eff_readiness = (
        "go-pending-approval" if (readiness is None and gated) else readiness
    )
    eff_approval = (
        "2026-12-10, tester"
        if (approval is None and status in ("approved", "executed"))
        else approval
    )
    history = [
        f"- 2026-12-10 {status} (tester): {status if status != 'reviewed' else 'APPROVE'}"
    ]
    if gated:
        history.append("- 2026-12-10 /plan-review (tester): APPROVE")
    history.append("- 2026-12-10 draft (tester): created.")

    return Path(
        RecordBuilder(repo).plan(
            id6=id6,
            title=f"Plan {id6}",
            when="2026-12-10",
            set=setid,
            order=order,
            slug=f"plan-{id6}",
            status=status,
            scope_paths=scope_paths,
            item_dependencies=", ".join(dependencies) if dependencies else "none",
            priority="medium",
            work_kind="feature",
            readiness=eff_readiness,
            approval=eff_approval,
            author="tester",
            history=history,
            body=(
                f"## Goal\n\nDeliver {id6}.\n\n"
                "## Detailed Implementation Checklist (TODO)\n\n"
                "### Task group 1: work\n\n"
                "- [ ] E-01 Update src/demo.txt.\n"
                "  - Depends on: none\n"
                "  - Expected outcome: src/demo.txt updated.\n"
                "  - Execution state: pending\n\n"
                "## Project conventions discovered (Step 0)\n\n"
                "- Standard conventions.\n\n"
                "## Findings\n\nNone.\n\n"
                "## Proposed changes (ordered, validatable)\n\n"
                "1. Update src/demo.txt.\n\n"
                "## Deferred / out of scope (with reason)\n\nNone.\n\n"
                "## Scope check\n\n- Over-scope: none.\n- Under-scope: none.\n\n"
                "## Required tests / validation\n\nVerify src/demo.txt.\n\n"
                "## Spec / documentation sync\n\nN/A.\n\n"
                "## Open questions\n\nNone.\n\n"
                "## Validation and cross-check (verify before reporting done)\n\n"
                "- [ ] V-01 validates E-01\n"
                "  - Required evidence: diff of src/demo.txt.\n"
                "  - Observed evidence:\n"
                "  - Result: pending\n\n"
                "## Approval and execution gate\n\n"
                "- Size assessment: standard\n"
                "- Cohesion rationale: not required\n"
            ),
        )
    )


def _write_orchestrator(
    repo: Path,
    id6: str,
    setid: str,
    child_rows: list[tuple[int, str, str, str, str]],
    *,
    dependencies: list[str] | None = None,
) -> Path:
    table_lines = [
        "| Order | Id | Status | Plan | Depends on |",
        "|---|---|---|---|---|",
    ]
    for order_num, cid, cstatus, cname, cdeps in child_rows:
        table_lines.append(
            f"| {order_num:02d} | `{cid}` | {cstatus} | `{cname}` | {cdeps} |"
        )
    orch_path = Path(
        RecordBuilder(repo).plan(
            id6=id6,
            title=f"Orchestrator {id6}",
            when="2026-12-10",
            set=setid,
            order=0,
            slug="orch",
            status="approved",
            plan_role="orchestrator",
            scope_paths="none",
            item_dependencies=", ".join(dependencies) if dependencies else "none",
            priority="medium",
            work_kind="feature",
            readiness="go-pending-approval",
            approval="2026-12-10, tester",
            author="tester",
            history=[
                "- 2026-12-10 approved (tester): approved",
                "- 2026-12-10 /plan-review (tester): APPROVE",
                "- 2026-12-10 draft (tester): created.",
            ],
            body=(
                f"## Goal\n\nCoordinate {setid}.\n\n"
                "## Child IPDs, sequence, and dependencies\n\n"
                + "\n".join(table_lines)
                + "\n"
            ),
        )
    )
    coverage_record.write(orch_path, "pass", model="fixture", tool="test")
    return orch_path


def _assert_no_durable_state(repo: Path) -> None:
    state_dir = runner_shared.state_root(repo)
    if state_dir.exists():
        run_dirs = [
            d for d in state_dir.iterdir() if d.is_dir() and d.name.startswith("run-")
        ]
        assert run_dirs == [], f"Expected zero run directories, found: {run_dirs}"
    proc = subprocess.run(
        ["git", "worktree", "list", "--porcelain"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    wt_lines = [
        line for line in proc.stdout.splitlines() if line.startswith("worktree ")
    ]
    assert len(wt_lines) == 1, f"Expected only main worktree, found: {wt_lines}"


def _transition_plan_to_executed(repo: Path, plan_path: Path, id6: str) -> Path:
    dest = repo / ".aw" / "records" / "plans" / "executed" / plan_path.name
    dest.parent.mkdir(parents=True, exist_ok=True)
    plan_path.rename(dest)
    dest_rel = dest.relative_to(repo / ".aw" / "records").as_posix()
    ctx = artifact_meta.legacy_context(repo)
    with artifact_meta.ephemeral_if_uninitialized():
        artifact_meta.append(
            id6,
            [
                {
                    "op": "transition",
                    "from": "approved",
                    "to": "executed",
                    "path": dest_rel,
                },
                {
                    "op": "finalize",
                    "changed_paths": [],
                    "scope_result": "within",
                    "out_of_scope_paths": [],
                    "widened_paths": [],
                    "items": [],
                    "turns": [],
                },
                {"op": "unset", "fields": ["approval"]},
            ],
            project_context=ctx,
            actor={"tool": "test"},
        )
    return dest


# ---------------------------------------------------------------------------
# 1. Parser registration, resume refusal, and --poll-for-deps conflict
# ---------------------------------------------------------------------------


@pytest.mark.core
@pytest.mark.parametrize("host,module", ALL_RUNNER_MODULES)
def test_skip_unsatisfiable_and_runnable_registered_and_refused_on_resume(
    host: str, module
) -> None:
    assert "--skip-unsatisfiable" in runner_shared.RUN_POLICY_FLAGS_BY_FLAG
    row = runner_shared.RUN_POLICY_FLAGS_BY_FLAG["--skip-unsatisfiable"]
    assert row.dest == "skip_unsatisfiable"
    assert row.resume_rule == runner_shared.RESUME_REFUSE

    parser = module.build_parser()
    assert parser.parse_args(["start", "all"]).skip_unsatisfiable is False
    assert (
        parser.parse_args(["start", "--skip-unsatisfiable", "all"]).skip_unsatisfiable
        is True
    )
    assert (
        parser.parse_args(
            ["start", "--no-skip-unsatisfiable", "all"]
        ).skip_unsatisfiable
        is False
    )
    assert parser.parse_args(["start", "--runnable", "all"]).skip_unsatisfiable is True
    assert (
        parser.parse_args(["start", "--no-runnable", "all"]).skip_unsatisfiable is False
    )

    assert parser.parse_args(["resume", "run-123"]).skip_unsatisfiable is None
    for flag in (
        "--skip-unsatisfiable",
        "--no-skip-unsatisfiable",
        "--runnable",
        "--no-runnable",
    ):
        res_ns = parser.parse_args(["resume", "run-123", flag])
        assert res_ns.skip_unsatisfiable is not None, (host, flag)
        with pytest.raises(runner_shared.RunFlagRefusal, match="--skip-unsatisfiable"):
            runner_shared.refuse_frozen_flags_on_resume(res_ns)


@pytest.mark.core
@pytest.mark.parametrize("host,module,_launcher", BOTH_HOSTS)
@pytest.mark.parametrize("flag", ("--skip-unsatisfiable", "--runnable"))
def test_skip_unsatisfiable_conflicts_with_poll_for_deps_before_durable_state(
    tmp_path: Path, host: str, module, _launcher: str, flag: str
) -> None:
    repo = _init_repo(tmp_path)
    _write_plan(repo, "ind001", order=1, status="approved")
    _commit_all(repo)

    parser = module.build_parser()
    args = parser.parse_args(
        [
            "start",
            "ind001",
            flag,
            "--poll-for-deps",
            "5m",
            "--prepare-only",
            "--repo",
            str(repo),
        ]
    )
    with pytest.raises(runner_shared.RunFlagRefusal, match="--poll-for-deps"):
        module.initialize_run(args)
    _assert_no_durable_state(repo)


# ---------------------------------------------------------------------------
# 2. Default fail-closed refusal: grouped root blockers + runnable frontier
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("host,module,_launcher", BOTH_HOSTS)
def test_default_fail_closed_groups_reviewed_chain_and_reports_runnable_frontier(
    tmp_path: Path, host: str, module, _launcher: str
) -> None:
    repo = _init_repo(tmp_path)
    _write_plan(repo, "rev001", order=1, status="reviewed")
    _write_plan(
        repo, "blk001", order=2, status="approved", dependencies=["executed:rev001"]
    )
    _write_plan(
        repo, "blk002", order=3, status="approved", dependencies=["executed:blk001"]
    )
    _write_plan(
        repo, "blk003", order=4, status="approved", dependencies=["executed:blk002"]
    )
    ind1 = _write_plan(repo, "ind001", order=5, status="approved")
    _write_plan(
        repo, "ind002", order=6, status="approved", dependencies=["executed:ind001"]
    )
    _commit_all(repo)

    parser = module.build_parser()
    args_plain = parser.parse_args(
        [
            "start",
            "demo",
            "--prepare-only",
            "--repo",
            str(repo),
        ]
    )
    args_plain.color = False
    args_plain.no_color = True
    with pytest.raises(runner_shared.DriverError) as exc_plain:
        module.initialize_run(args_plain)

    msg = str(exc_plain.value)
    assert msg.count("[RUN-DEPENDENCY-UNSATISFIABLE]") == 1
    assert "Root blocker rev001" in msg
    assert "blocks 3 item(s) via executed:rev001" in msg
    assert "Direct:     blk001" in msg
    assert "Transitive: blk002, blk003" in msg
    assert "Approve rev001 (aw ipd set approved rev001)" in msg
    assert "Runnable frontier (2 of 6 item(s) ready now): ind001, ind002" in msg
    assert f"aw {host} run --skip-unsatisfiable demo" in msg
    assert f"aw {host} run ind001 ind002" in msg
    assert msg.endswith("No work started, and nothing durable was created.")
    assert "\033[" not in msg

    _assert_no_durable_state(repo)
    assert "Execution state: pending" in ind1.read_text(encoding="utf-8")

    # Color=True styles root blocker in bold cyan and dependents/frontier in bold yellow.
    args_color = parser.parse_args(
        [
            "start",
            "demo",
            "--prepare-only",
            "--repo",
            str(repo),
        ]
    )
    args_color.color = True
    args_color.no_color = False
    with pytest.raises(runner_shared.DriverError) as exc_color:
        module.initialize_run(args_color)
    msg_color = str(exc_color.value)
    assert "\033[1;36mrev001\033[0m" in msg_color
    assert "\033[1;33mblk001\033[0m" in msg_color
    assert "\033[1;33mblk002\033[0m" in msg_color
    assert "\033[1;33mind001\033[0m" in msg_color
    assert "\033[1;33mind002\033[0m" in msg_color


@pytest.mark.parametrize("host,module,_launcher", BOTH_HOSTS)
def test_default_fail_closed_groups_to_review_chain_and_keeps_review_item_in_frontier(
    tmp_path: Path, host: str, module, _launcher: str
) -> None:
    repo = _init_repo(tmp_path)
    _write_plan(repo, "tor001", order=1, status="to-review")
    _write_plan(
        repo, "blk001", order=2, status="approved", dependencies=["executed:tor001"]
    )
    _write_plan(
        repo, "blk002", order=3, status="approved", dependencies=["executed:blk001"]
    )
    _write_plan(repo, "ind001", order=4, status="approved")
    _write_plan(
        repo, "ind002", order=5, status="approved", dependencies=["executed:ind001"]
    )
    _commit_all(repo)

    parser = module.build_parser()
    args = parser.parse_args(
        [
            "start",
            "demo",
            "--prepare-only",
            "--repo",
            str(repo),
        ]
    )
    args.color = False
    args.no_color = True
    with pytest.raises(runner_shared.DriverError) as exc:
        module.initialize_run(args)

    msg = str(exc.value)
    assert msg.count("[RUN-DEPENDENCY-UNSATISFIABLE]") == 1
    assert "Root blocker tor001" in msg
    assert "is queued for review only and this run is not --full-auto" in msg
    assert "Direct:     blk001" in msg
    assert "Transitive: blk002" in msg
    # tor001 is dispatchable for review, so tor001, ind001, and ind002 are all in the frontier.
    assert "Runnable frontier (3 of 5 item(s) ready now): tor001, ind001, ind002" in msg
    assert f"aw {host} run --skip-unsatisfiable demo" in msg
    assert "\033[" not in msg
    _assert_no_durable_state(repo)


# ---------------------------------------------------------------------------
# 3. Diamond multi-root attribution
# ---------------------------------------------------------------------------


def test_diamond_dependency_attributes_shared_downstream_to_both_root_blockers(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    _write_plan(repo, "rt1001", order=1, status="reviewed")
    _write_plan(repo, "rt2002", order=2, status="reviewed")
    _write_plan(
        repo, "mid00a", order=3, status="approved", dependencies=["executed:rt1001"]
    )
    _write_plan(
        repo, "mid00b", order=4, status="approved", dependencies=["executed:rt2002"]
    )
    _write_plan(
        repo,
        "dia00d",
        order=5,
        status="approved",
        dependencies=["executed:mid00a", "executed:mid00b"],
    )
    _write_plan(repo, "ind001", order=6, status="approved")
    _commit_all(repo)

    parser = oc_runipd.build_parser()
    args = parser.parse_args(["start", "demo", "--prepare-only", "--repo", str(repo)])
    args.color = False
    args.no_color = True
    with pytest.raises(runner_shared.DriverError) as exc:
        oc_runipd.initialize_run(args)

    msg = str(exc.value)
    assert msg.count("[RUN-DEPENDENCY-UNSATISFIABLE]") == 2
    assert "Root blocker rt1001" in msg
    assert "Root blocker rt2002" in msg
    assert "Direct:     mid00a" in msg
    assert "Direct:     mid00b" in msg
    assert msg.count("Transitive: dia00d") == 2
    assert "Runnable frontier (1 of 6 item(s) ready now): ind001" in msg
    _assert_no_durable_state(repo)

    # Also verify structured attribution in narrow_queue_to_runnable_frontier.
    queue = [
        {
            "position": 1,
            "id6": "rt1001",
            "setid": "demo",
            "artifact_type": "ipd",
            "initial_status": "reviewed",
            "status": "reviewed",
            "action": "execute",
            runner_shared.NEEDS_INPUT_KEY: True,
            "dependencies": [],
        },
        {
            "position": 2,
            "id6": "rt2002",
            "setid": "demo",
            "artifact_type": "ipd",
            "initial_status": "reviewed",
            "status": "reviewed",
            "action": "execute",
            runner_shared.NEEDS_INPUT_KEY: True,
            "dependencies": [],
        },
        {
            "position": 3,
            "id6": "mid00a",
            "setid": "demo",
            "artifact_type": "ipd",
            "initial_status": "approved",
            "status": "queued",
            "action": "execute",
            runner_shared.NEEDS_INPUT_KEY: False,
            "dependencies": ["executed:rt1001"],
        },
        {
            "position": 4,
            "id6": "mid00b",
            "setid": "demo",
            "artifact_type": "ipd",
            "initial_status": "approved",
            "status": "queued",
            "action": "execute",
            runner_shared.NEEDS_INPUT_KEY: False,
            "dependencies": ["executed:rt2002"],
        },
        {
            "position": 5,
            "id6": "dia00d",
            "setid": "demo",
            "artifact_type": "ipd",
            "initial_status": "approved",
            "status": "queued",
            "action": "execute",
            runner_shared.NEEDS_INPUT_KEY: False,
            "dependencies": ["executed:mid00a", "executed:mid00b"],
        },
        {
            "position": 6,
            "id6": "ind001",
            "setid": "demo",
            "artifact_type": "ipd",
            "initial_status": "approved",
            "status": "queued",
            "action": "execute",
            runner_shared.NEEDS_INPUT_KEY: False,
            "dependencies": [],
        },
    ]
    narrowed, record = runner_shared.narrow_queue_to_runnable_frontier(
        queue, repo=repo, host="oc", color=False
    )
    assert [e["id6"] for e in narrowed] == ["ind001"]
    assert record is not None
    skipped_by_id = {row["id6"]: row for row in record["skipped"]}
    assert skipped_by_id["dia00d"]["root_blockers"] == ["rt1001", "rt2002"]


# ---------------------------------------------------------------------------
# 4. Opt-in narrowed execution via --skip-unsatisfiable and --runnable
# ---------------------------------------------------------------------------


def _make_fake_execute_item(repo: Path, module, dispatched: list[str]):
    def _fake_execute_item(rd: Path, st: dict, it: dict, **kwargs):
        id6 = str(it["id6"])
        dispatched.append(id6)
        plan_matches = list(
            (repo / ".aw" / "records" / "plans" / "pending").glob(f"*{id6}*.ipd.md")
        )
        if plan_matches and str(it.get("action") or "") == "execute":
            _transition_plan_to_executed(repo, plan_matches[0], id6)
            it["status"] = "executed"
        elif str(it.get("action") or "") == "review":
            it["status"] = "reviewed"
        else:
            it["status"] = "executed"
        module.save_state(rd, st)

    return _fake_execute_item


@pytest.mark.parametrize("host,module,launcher_attr", BOTH_HOSTS)
@pytest.mark.parametrize("flag", ("--skip-unsatisfiable", "--runnable"))
def test_opt_in_narrowed_execution_dispatches_only_frontier_and_records_outputs(
    tmp_path: Path, host: str, module, launcher_attr: str, flag: str
) -> None:
    repo = _init_repo(tmp_path)
    _write_plan(repo, "rev001", order=1, status="reviewed")
    _write_plan(
        repo, "blk001", order=2, status="approved", dependencies=["executed:rev001"]
    )
    _write_plan(
        repo, "blk002", order=3, status="approved", dependencies=["executed:blk001"]
    )
    _write_plan(repo, "ind001", order=4, status="approved")
    _write_plan(
        repo, "ind002", order=5, status="approved", dependencies=["executed:ind001"]
    )
    _commit_all(repo)

    dispatched: list[str] = []
    err_buf = io.StringIO()
    with (
        support.coordinator_role(),
        contextlib.redirect_stderr(err_buf),
        mock.patch.object(module, "install_stop_triggers"),
        mock.patch.object(
            module,
            "execute_item",
            side_effect=_make_fake_execute_item(repo, module, dispatched),
        ),
    ):
        rc = module.main(
            [
                "start",
                "demo",
                flag,
                "--repo",
                str(repo),
                "--unattended",
                "--no-verify",
            ]
        )

    assert rc == 0
    assert dispatched == ["ind001", "ind002"]

    stderr_text = err_buf.getvalue()
    assert "--skip-unsatisfiable narrowed queue to 2 runnable item(s)" in stderr_text
    assert "Root blocker rev001" in stderr_text
    assert "Direct:     blk001" in stderr_text
    assert "Transitive: blk002" in stderr_text

    runs = list(runner_shared.state_root(repo).glob("run-*"))
    assert len(runs) == 1
    run_dir = runs[0]

    state = runner_shared.load_state(run_dir)
    assert state["options"]["skip_unsatisfiable"] is True
    assert [(it["position"], it["id6"]) for it in state["queue"]] == [
        (1, "ind001"),
        (2, "ind002"),
    ]
    assert [it["status"] for it in state["queue"]] == ["executed", "executed"]
    skip_rec = state.get("skipped_unsatisfiable")
    assert isinstance(skip_rec, dict)
    assert skip_rec["runnable_ids"] == ["ind001", "ind002"]
    skipped_by_id = {row["id6"]: row for row in skip_rec["skipped"]}
    assert set(skipped_by_id) == {"rev001", "blk001", "blk002"}
    assert skipped_by_id["rev001"]["reason"] == "non-dispatchable-blocker"
    assert skipped_by_id["blk001"]["reason"] == "unsatisfiable-dependency"
    assert skipped_by_id["blk001"]["root_blockers"] == ["rev001"]
    assert skipped_by_id["blk002"]["root_blockers"] == ["rev001"]

    events = [
        json.loads(line)
        for line in (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    narrow_events = [
        ev for ev in events if ev.get("event") == "runnable-frontier-narrowed"
    ]
    assert len(narrow_events) == 1
    assert narrow_events[0]["runnable_ids"] == ["ind001", "ind002"]
    assert narrow_events[0]["root_blockers"][0]["id6"] == "rev001"

    report_text = (run_dir / "execution-report.md").read_text(encoding="utf-8")
    assert (
        "| # | id6 | Set | Action | Status | Verify | Attempts | Last session |"
        in report_text
    )
    assert "## Skipped Unsatisfiable Items (--skip-unsatisfiable)" in report_text
    assert "Root blocker `rev001`" in report_text
    assert "Direct skipped: `blk001`" in report_text
    assert "Transitive skipped: `blk002`" in report_text


@pytest.mark.parametrize("host,module,_launcher", BOTH_HOSTS)
def test_opt_in_narrowing_keeps_dispatchable_to_review_root_blocker_in_frontier(
    tmp_path: Path, host: str, module, _launcher: str
) -> None:
    repo = _init_repo(tmp_path)
    _write_plan(repo, "tor001", order=1, status="to-review")
    _write_plan(
        repo, "blk001", order=2, status="approved", dependencies=["executed:tor001"]
    )
    _write_plan(
        repo, "blk002", order=3, status="approved", dependencies=["executed:blk001"]
    )
    _write_plan(repo, "ind001", order=4, status="approved")
    _commit_all(repo)

    dispatched: list[str] = []
    err_buf = io.StringIO()
    with (
        support.coordinator_role(),
        contextlib.redirect_stderr(err_buf),
        mock.patch.object(module, "install_stop_triggers"),
        mock.patch.object(
            module,
            "execute_item",
            side_effect=_make_fake_execute_item(repo, module, dispatched),
        ),
    ):
        rc = module.main(
            [
                "start",
                "demo",
                "--runnable",
                "--repo",
                str(repo),
                "--unattended",
                "--no-verify",
            ]
        )

    assert rc == 0
    assert dispatched == ["tor001", "ind001"]
    runs = list(runner_shared.state_root(repo).glob("run-*"))
    assert len(runs) == 1
    state = runner_shared.load_state(runs[0])
    assert [(it["position"], it["id6"], it["action"]) for it in state["queue"]] == [
        (1, "tor001", "review"),
        (2, "ind001", "execute"),
    ]
    skipped_ids = {row["id6"] for row in state["skipped_unsatisfiable"]["skipped"]}
    assert skipped_ids == {"blk001", "blk002"}


# ---------------------------------------------------------------------------
# 5. Empty runnable frontier (including orchestrator-only Set with blocked children)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("host,module,_launcher", BOTH_HOSTS)
def test_empty_runnable_frontier_refuses_cleanly_with_zero_durable_state(
    tmp_path: Path, host: str, module, _launcher: str
) -> None:
    repo = _init_repo(tmp_path)
    _write_plan(repo, "rev001", order=1, status="reviewed")
    _write_plan(
        repo, "blk001", order=2, status="approved", dependencies=["executed:rev001"]
    )
    _write_plan(
        repo, "blk002", order=3, status="approved", dependencies=["executed:blk001"]
    )
    _commit_all(repo)

    parser = module.build_parser()
    args = parser.parse_args(
        [
            "start",
            "demo",
            "--skip-unsatisfiable",
            "--prepare-only",
            "--repo",
            str(repo),
        ]
    )
    args.color = False
    args.no_color = True
    with pytest.raises(runner_shared.DriverError) as exc:
        module.initialize_run(args)
    msg = str(exc.value)
    assert "[RUN-DEPENDENCY-UNSATISFIABLE]" in msg
    assert "Root blocker rev001" in msg
    assert "--skip-unsatisfiable left an empty runnable frontier (0 of 3" in msg
    assert msg.endswith("No work started, and nothing durable was created.")
    _assert_no_durable_state(repo)


@pytest.mark.parametrize("host,module,_launcher", BOTH_HOSTS)
def test_orchestrator_with_blocked_children_is_excluded_from_runnable_frontier(
    tmp_path: Path, host: str, module, _launcher: str
) -> None:
    repo = _init_repo(tmp_path)
    chd1 = _write_plan(repo, "chd001", order=1, status="reviewed", setid="orchset")
    chd2 = _write_plan(
        repo,
        "chd002",
        order=2,
        status="approved",
        setid="orchset",
        dependencies=["executed:chd001"],
    )
    _write_orchestrator(
        repo,
        "orc001",
        "orchset",
        [
            (1, "chd001", "reviewed", chd1.name, "none"),
            (2, "chd002", "approved", chd2.name, "executed:chd001"),
        ],
    )
    _commit_all(repo)

    parser = module.build_parser()

    # Default mode: orc001 must NOT be advertised in the runnable frontier.
    args_default = parser.parse_args(
        ["start", "orchset", "--prepare-only", "--repo", str(repo)]
    )
    args_default.color = False
    args_default.no_color = True
    with pytest.raises(runner_shared.DriverError) as exc_default:
        module.initialize_run(args_default)
    assert "Runnable frontier: none (0 of 3 item(s) ready now)." in str(
        exc_default.value
    )
    _assert_no_durable_state(repo)

    # --skip-unsatisfiable: empty frontier refusal with zero durable state.
    args_skip = parser.parse_args(
        [
            "start",
            "orchset",
            "--skip-unsatisfiable",
            "--prepare-only",
            "--repo",
            str(repo),
        ]
    )
    args_skip.color = False
    args_skip.no_color = True
    with pytest.raises(runner_shared.DriverError) as exc_skip:
        module.initialize_run(args_skip)
    msg_skip = str(exc_skip.value)
    assert "--skip-unsatisfiable left an empty runnable frontier (0 of 3" in msg_skip
    _assert_no_durable_state(repo)

    # Adding an unrelated runnable plan allows narrowing to run only the unrelated plan
    # while skipping orc001 with reason "orchestrator-with-blocked-children".
    _write_plan(repo, "ind001", order=1, status="approved", setid="otherset")
    _commit_all(repo, "add independent set")
    args_mixed = parser.parse_args(
        [
            "start",
            "orchset",
            "otherset",
            "--skip-unsatisfiable",
            "--prepare-only",
            "--repo",
            str(repo),
        ]
    )
    args_mixed.color = False
    args_mixed.no_color = True
    err_buf = io.StringIO()
    with contextlib.redirect_stderr(err_buf):
        run_dir = module.initialize_run(args_mixed)
    state = runner_shared.load_state(run_dir)
    assert [it["id6"] for it in state["queue"]] == ["ind001"]
    skipped_by_id = {
        row["id6"]: row for row in state["skipped_unsatisfiable"]["skipped"]
    }
    assert skipped_by_id["orc001"]["reason"] == "orchestrator-with-blocked-children"
    assert skipped_by_id["orc001"]["root_blockers"] == ["chd001"]


def test_dependents_of_unretirable_orchestrator_group_without_cycle_false_positive(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    chd1 = _write_plan(repo, "chd001", order=1, status="reviewed", setid="orchset")
    _write_orchestrator(
        repo,
        "orc001",
        "orchset",
        [(1, "chd001", "reviewed", chd1.name, "none")],
    )
    _write_plan(
        repo,
        "pst001",
        order=1,
        status="approved",
        setid="afterset",
        dependencies=["executed:orc001"],
    )
    _write_plan(
        repo,
        "pst002",
        order=2,
        status="approved",
        setid="afterset",
        dependencies=["executed:pst001"],
    )
    _write_plan(repo, "ind001", order=1, status="approved", setid="otherset")
    _commit_all(repo)

    parser = oc_runipd.build_parser()
    args_default = parser.parse_args(
        [
            "start",
            "orchset",
            "afterset",
            "otherset",
            "--prepare-only",
            "--repo",
            str(repo),
        ]
    )
    args_default.color = False
    args_default.no_color = True
    with pytest.raises(runner_shared.DriverError) as exc_default:
        oc_runipd.initialize_run(args_default)
    msg = str(exc_default.value)
    assert msg.count("[RUN-DEPENDENCY-UNSATISFIABLE]") == 1
    assert "dependency cycle" not in msg
    assert "Root blocker orc001" in msg
    assert "non-runnable member(s) (chd001)" in msg
    assert "Direct:     pst001" in msg
    assert "Transitive: pst002" in msg
    assert "Runnable frontier (1 of 5 item(s) ready now): ind001" in msg
    _assert_no_durable_state(repo)

    args_skip = parser.parse_args(
        [
            "start",
            "orchset",
            "afterset",
            "otherset",
            "--skip-unsatisfiable",
            "--prepare-only",
            "--repo",
            str(repo),
        ]
    )
    args_skip.color = False
    args_skip.no_color = True
    err_buf = io.StringIO()
    with contextlib.redirect_stderr(err_buf):
        run_dir = oc_runipd.initialize_run(args_skip)
    state = runner_shared.load_state(run_dir)
    assert [it["id6"] for it in state["queue"]] == ["ind001"]
    skipped_by_id = {
        row["id6"]: row for row in state["skipped_unsatisfiable"]["skipped"]
    }
    assert skipped_by_id["orc001"]["reason"] == "orchestrator-with-blocked-children"
    assert skipped_by_id["orc001"]["root_blockers"] == ["chd001"]
    assert skipped_by_id["pst001"]["root_blockers"] == ["orc001"]
    assert skipped_by_id["pst002"]["root_blockers"] == ["orc001"]


# ---------------------------------------------------------------------------
# 6. Structural lint refusal under --skip-unsatisfiable & --poll-for-deps chain
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("host,module,_launcher", BOTH_HOSTS)
def test_structural_lint_refusal_on_frontier_item_fails_closed_without_stderr_notice(
    tmp_path: Path, host: str, module, _launcher: str
) -> None:
    repo = _init_repo(tmp_path)
    _write_plan(repo, "rev001", order=1, status="reviewed")
    _write_plan(
        repo, "blk001", order=2, status="approved", dependencies=["executed:rev001"]
    )
    _write_plan(
        repo, "blk002", order=3, status="approved", dependencies=["executed:blk001"]
    )
    _write_plan(repo, "bad001", order=4, status="approved", scope_paths="TODO")
    _write_plan(
        repo, "dep002", order=5, status="approved", dependencies=["executed:bad001"]
    )
    _write_plan(repo, "ok0001", order=6, status="approved")
    _commit_all(repo)

    parser = module.build_parser()

    # Default mode: bad001 and its dependent dep002 are excluded from advertised frontier;
    # only ok0001 is advertised as ready.
    args_default = parser.parse_args(
        ["start", "demo", "--prepare-only", "--repo", str(repo)]
    )
    args_default.color = False
    args_default.no_color = True
    with pytest.raises(runner_shared.DriverError) as exc_default:
        module.initialize_run(args_default)
    msg_default = str(exc_default.value)
    assert "[RUN-STRUCTURE-PREFLIGHT]" in msg_default
    assert "[RUN-DEPENDENCY-UNSATISFIABLE]" in msg_default
    assert "Runnable frontier (1 of 6 item(s) ready now): ok0001" in msg_default
    _assert_no_durable_state(repo)

    # Under --skip-unsatisfiable: structural gate still refuses bad001 with zero durable
    # state and zero misleading narrowed-run notice on stderr.
    args_skip = parser.parse_args(
        [
            "start",
            "demo",
            "--skip-unsatisfiable",
            "--prepare-only",
            "--repo",
            str(repo),
        ]
    )
    args_skip.color = False
    args_skip.no_color = True
    err_buf = io.StringIO()
    with contextlib.redirect_stderr(err_buf):
        with pytest.raises(runner_shared.DriverError) as exc_skip:
            module.initialize_run(args_skip)
    assert "[RUN-STRUCTURE-PREFLIGHT]" in str(exc_skip.value)
    assert "bad001" in str(exc_skip.value)
    assert "--skip-unsatisfiable narrowed queue" not in err_buf.getvalue()
    _assert_no_durable_state(repo)


def test_poll_for_deps_waits_for_chained_dependents_of_external_approved_plan(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    ext_path = _write_plan(repo, "ext001", order=1, status="approved")
    _write_plan(
        repo, "cns001", order=2, status="approved", dependencies=["executed:ext001"]
    )
    _write_plan(
        repo, "cns002", order=3, status="approved", dependencies=["executed:cns001"]
    )
    _commit_all(repo)

    parser = agy_runipd.build_parser()
    args = parser.parse_args(
        [
            "start",
            "cns001",
            "cns002",
            "--poll-for-deps",
            "5m",
            "--repo",
            str(repo),
        ]
    )
    args.color = False
    args.no_color = True

    sleeps: list[float] = []

    def _fake_sleep(secs: float) -> None:
        sleeps.append(secs)
        if len(sleeps) == 1:
            _transition_plan_to_executed(repo, ext_path, "ext001")

    err_buf = io.StringIO()
    with contextlib.redirect_stderr(err_buf):
        run_dir = runner_shared.initialize_run_core(
            args,
            host="agy",
            driver_path=Path(agy_runipd.__file__),
            host_options={},
            labels=runner_shared.AGY_HOST_LABELS,
            expand_selectors_fn=agy_runipd.expand_selectors,
            enforce_dependency_preflight_fn=agy_runipd.enforce_dependency_preflight,
            edge_satisfied_fn=agy_runipd.edge_satisfied,
            set_plan_approved_fn=agy_runipd.set_plan_approved,
            announce_run_order_fn=agy_runipd.announce_run_order,
            is_plan_review_approved_fn=agy_runipd.is_plan_review_approved,
            run_order_rationale_fn=agy_runipd.run_order_rationale,
            write_report_fn=agy_runipd.write_report,
            git_common_dir_fn=agy_runipd.git_common_dir,
            parse_dependency_token_fn=agy_runipd.parse_dependency_token,
            default_runbook_text="Runbook",
            poll_sleep_fn=_fake_sleep,
        )

    assert sleeps == [300.0]
    assert "waiting for external dependencies: ext001 (approved)" in err_buf.getvalue()
    state = runner_shared.load_state(run_dir)
    assert [it["id6"] for it in state["queue"]] == ["cns001", "cns002"]
