"""Regression tests for orchestrator review readiness under companion records (IPD 95qoz-boy74)."""

from __future__ import annotations

import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from agent_workflows import (
    artifact_meta,
    cli,
    coverage_record,
    lane_containment,
    orchestrator_readiness,
    runner_shared,
    status_set,
)
from tests.test_companion_runner_integration import (
    _add_lane_worktree,
    _patched_env,
    _provision_companion_repos,
)
from tests.test_production_correction_turn import (
    _fake_probe_pass,
    _write_child_plan,
    _write_orchestrator_plan,
)

pytestmark = pytest.mark.core


def _seed_companion_plans(
    tmp: Path, companion: Path, *, include_child: bool = True
) -> None:
    """Create v2 orchestrator (and optional child) plans and copy them into companion records."""
    scratch = tmp / "scratch"
    _write_orchestrator_plan(scratch)
    if include_child:
        _write_child_plan(scratch, id6="chd001")

    comp_pending = companion / "records" / "plans" / "pending"
    comp_meta = companion / "records" / "meta"
    comp_pending.mkdir(parents=True, exist_ok=True)
    comp_meta.mkdir(parents=True, exist_ok=True)

    for plan_file in (scratch / ".aw" / "records" / "plans" / "pending").glob(
        "*.ipd.md"
    ):
        shutil.copy2(plan_file, comp_pending / plan_file.name)
    for meta_file in (scratch / ".aw" / "records" / "meta").glob("*.jsonl"):
        shutil.copy2(meta_file, comp_meta / meta_file.name)


def _mark_reviewed_via_cli(repo_dir: Path) -> None:
    """Record a passing gate review and transition orc001 to reviewed via the CLI."""
    rc_review = cli.main(
        [
            "meta",
            "log-review",
            "orc001",
            "--round",
            "1",
            "--kind",
            "gate",
            "--verdict",
            "APPROVE",
            "--readiness",
            "go-pending-approval",
            "--review-depth",
            "orchestrator",
            "--dir",
            str(repo_dir),
        ]
    )
    assert rc_review == 0
    rc_set = cli.main(
        [
            "ipd",
            "set",
            "reviewed",
            "orc001",
            "--message",
            "APPROVE",
            "--dir",
            str(repo_dir),
        ]
    )
    assert rc_set == 0


def _invoke_gate(
    *,
    tmp: Path,
    target: Path,
    tree: Path,
    companion_plan: Path,
    work_dir: str | None,
    wt_handle: Any,
) -> tuple[runner_shared.ReviewOrchestratorResult, dict[str, Any]]:
    """Invoke handle_review_orchestrator_readiness with retry_budget=0 and mocked probe."""
    item: dict[str, Any] = {
        "id6": "orc001",
        "configured_file": "",
        "artifact_type": "ipd",
        "position": 1,
    }
    attempt: dict[str, Any] = {}
    state: dict[str, Any] = {
        "repo": str(target),
        "run_id": "r1",
        "options": {"retry_budget": 0},
    }

    def _forbidden_launcher(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("raw_launcher must not be called")

    with mock.patch.object(runner_shared, "ask_orchestrator_probe", _fake_probe_pass):
        result = runner_shared.handle_review_orchestrator_readiness(
            tree=tree,
            item=item,
            attempt=attempt,
            state=state,
            run_dir=tmp / "run",
            attempt_no=1,
            raw_launcher=_forbidden_launcher,
            host_labels=runner_shared.OC_HOST_LABELS,
            tracker=None,
            work_dir=work_dir,
            wt_handle=wt_handle,
            plan_path=companion_plan,
            disposition="reviewed",
            exit_code=0,
            save_state=lambda *_a, **_kw: None,
            append_jsonl=lambda *_a, **_kw: None,
        )
    return result, item


def test_companion_lane_reviewed_passes_without_mutating_companion(
    tmp_path: Path,
) -> None:
    """Case (a): lane copy reviewed while companion copy stays to-review passes with 0 retries."""
    target, companion, env = _provision_companion_repos(tmp_path)
    with _patched_env(env):
        _seed_companion_plans(tmp_path, companion, include_child=True)
        lane, handle = _add_lane_worktree(target, "orc001", env)
        companion_plan = runner_shared.resolve_plan_path(target, "", "orc001")
        companion_meta = companion / "records" / "meta" / "orc001.jsonl"
        saved_plan_bytes = companion_plan.read_bytes()
        saved_meta_bytes = companion_meta.read_bytes()

        lane_copy = lane_containment.resolve_companion_lane_path(
            lane, companion_plan, repo=target
        )
        cov_res = coverage_record.write(
            lane_copy, coverage_record.COVERAGE_PASS, repo=lane, commit=False
        )
        assert cov_res.written is True
        _mark_reviewed_via_cli(lane)

        result, item = _invoke_gate(
            tmp=tmp_path,
            target=target,
            tree=lane,
            companion_plan=companion_plan,
            work_dir=str(lane),
            wt_handle=handle,
        )

        assert result.disposition == "reviewed"
        assert result.refused is False
        assert runner_shared.review_orchestrator_retry_attempts(item) == 0
        assert item.get("refusal") is None

        lane_meta = lane / ".aw" / "records" / "meta" / "orc001.jsonl"
        lane_events = [
            json.loads(line)
            for line in lane_meta.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        assert any(ev.get("op") == "coverage" for ev in lane_events)
        assert companion_plan.read_bytes() == saved_plan_bytes
        assert companion_meta.read_bytes() == saved_meta_bytes


def test_companion_no_lane_copy_does_not_stage(tmp_path: Path) -> None:
    """Case (b): when no lane copy is staged, the gate evaluates without creating one."""
    target, companion, env = _provision_companion_repos(tmp_path)
    with _patched_env(env):
        _seed_companion_plans(tmp_path, companion, include_child=True)
        lane, handle = _add_lane_worktree(target, "orc001", env)
        companion_plan = runner_shared.resolve_plan_path(target, "", "orc001")

        result, _item = _invoke_gate(
            tmp=tmp_path,
            target=target,
            tree=lane,
            companion_plan=companion_plan,
            work_dir=str(lane),
            wt_handle=handle,
        )

        assert result.evaluated is True
        assert not (
            lane / ".aw" / "records" / "plans" / "pending" / companion_plan.name
        ).exists()


def test_companion_demotion_targets_lane_copy(tmp_path: Path) -> None:
    """Case (c): missing child row refuses and demotes the staged lane copy, leaving companion untouched."""
    target, companion, env = _provision_companion_repos(tmp_path)
    with _patched_env(env):
        _seed_companion_plans(tmp_path, companion, include_child=True)
        lane, handle = _add_lane_worktree(target, "orc001", env)
        companion_plan = runner_shared.resolve_plan_path(target, "", "orc001")
        companion_meta = companion / "records" / "meta" / "orc001.jsonl"
        saved_plan_bytes = companion_plan.read_bytes()
        saved_meta_bytes = companion_meta.read_bytes()

        lane_copy = lane_containment.resolve_companion_lane_path(
            lane, companion_plan, repo=target
        )
        cov_res = coverage_record.write(
            lane_copy, coverage_record.COVERAGE_PASS, repo=lane, commit=False
        )
        assert cov_res.written is True
        _mark_reviewed_via_cli(lane)

        for root in (companion / "records", lane / ".aw" / "records"):
            for child_plan in (root / "plans" / "pending").glob("*chd001*.ipd.md"):
                child_plan.unlink()
            child_meta = root / "meta" / "chd001.jsonl"
            if child_meta.exists():
                child_meta.unlink()

        result, item = _invoke_gate(
            tmp=tmp_path,
            target=target,
            tree=lane,
            companion_plan=companion_plan,
            work_dir=str(lane),
            wt_handle=handle,
        )

        assert result.refused is True
        assert item["refusal"]["code"] == "IPD-REVIEW-ORCHESTRATOR-READY"
        assert "resolves to no plan on disk" in item["refusal"]["reason"]
        assert (
            runner_shared._read_plan_status(lane, lane_copy, id6="orc001")
            == "to-review"
        )
        lane_text = lane_copy.read_text(encoding="utf-8")
        assert lane_text.startswith("---\n")
        front_matter = lane_text.split("---\n", 2)[1]
        assert "status: to-review" in front_matter
        assert companion_plan.read_bytes() == saved_plan_bytes
        assert companion_meta.read_bytes() == saved_meta_bytes


def test_companion_shared_checkout_unchanged(tmp_path: Path) -> None:
    """Case (d): shared checkout (tree == target) evaluates companion copy and creates no .aw/records."""
    target, companion, env = _provision_companion_repos(tmp_path)
    with _patched_env(env):
        _seed_companion_plans(tmp_path, companion, include_child=True)
        companion_plan = runner_shared.resolve_plan_path(target, "", "orc001")
        cov_res = coverage_record.write(
            companion_plan, coverage_record.COVERAGE_PASS, repo=target, commit=False
        )
        assert cov_res.written is True
        _mark_reviewed_via_cli(target)

        result, _item = _invoke_gate(
            tmp=tmp_path,
            target=target,
            tree=target,
            companion_plan=companion_plan,
            work_dir=None,
            wt_handle=None,
        )

        assert result.disposition == "reviewed"
        assert result.refused is False
        assert not (target / ".aw" / "records").exists()


def _configure_companion_state_root(target: Path, companion: Path) -> Path:
    """Point local.json state_root at <companion>/state so index.db lives there."""
    state_root = (companion / "state").resolve()
    local_json = target / ".aw" / "config" / "local.json"
    data = json.loads(local_json.read_text(encoding="utf-8"))
    data["state_root"] = state_root.as_posix()
    local_json.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return state_root


def _read_index_records_root(db_path: Path) -> str:
    """Read meta.records_root directly from an artifact_meta SQLite index.db."""
    conn = sqlite3.connect(str(db_path))
    try:
        row = conn.execute(
            "SELECT value FROM meta WHERE key = 'records_root'"
        ).fetchone()
    finally:
        conn.close()
    assert row is not None
    return str(row[0])


def _record_gate_review(repo_dir: Path) -> None:
    """Record a passing orchestrator gate review for orc001 via the CLI."""
    rc_review = cli.main(
        [
            "meta",
            "log-review",
            "orc001",
            "--round",
            "1",
            "--kind",
            "gate",
            "--verdict",
            "APPROVE",
            "--readiness",
            "go-pending-approval",
            "--review-depth",
            "orchestrator",
            "--dir",
            str(repo_dir),
        ]
    )
    assert rc_review == 0


def test_companion_lane_set_reviewed_refuses_unready_orchestrator(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """aw ipd set reviewed refuses an unready staged companion-lane orchestrator without touching companion state."""
    target, companion, env = _provision_companion_repos(tmp_path)
    state_root = _configure_companion_state_root(target, companion)
    with _patched_env(env):
        _seed_companion_plans(tmp_path, companion, include_child=False)
        lane, _handle = _add_lane_worktree(target, "orc001", env)
        companion_plan = runner_shared.resolve_plan_path(target, "", "orc001")
        companion_meta = companion / "records" / "meta" / "orc001.jsonl"
        saved_plan_bytes = companion_plan.read_bytes()
        saved_meta_bytes = companion_meta.read_bytes()

        lane_copy = lane_containment.resolve_companion_lane_path(
            lane, companion_plan, repo=target
        )
        cov_res = coverage_record.write(
            lane_copy, coverage_record.COVERAGE_PASS, repo=lane, commit=False
        )
        assert cov_res.written is True
        _record_gate_review(lane)

        expected_records_root = str((companion / "records").resolve())
        artifact_meta.query(project_context=artifact_meta.legacy_context(lane))
        db_path = state_root / "index.db"
        assert db_path.is_file()
        assert _read_index_records_root(db_path) == expected_records_root

        capsys.readouterr()
        rc = cli.main(
            [
                "ipd",
                "set",
                "reviewed",
                "orc001",
                "--message",
                "APPROVE",
                "--dir",
                str(lane),
                "--agent",
                "--yes",
            ]
        )
        out = capsys.readouterr().out

        assert rc == 1
        records = [json.loads(line) for line in out.splitlines() if line.strip()]
        result_recs = [r for r in records if r.get("kind") == "result"]
        assert len(result_recs) == 1
        result_rec = result_recs[0]
        assert result_rec["schema"] == "aw.agent/v1"
        assert result_rec["outcome"] == "findings"
        data = result_rec["data"]
        assert data["ready"] is False
        assert data["id6"] == "orc001"
        assert data["target_status"] == "reviewed"
        assert orchestrator_readiness.CODE_CHILD_UNAUTHORED in data["finding_codes"]

        assert (
            runner_shared._read_plan_status(lane, lane_copy, id6="orc001")
            == "to-review"
        )
        assert companion_plan.read_bytes() == saved_plan_bytes
        assert companion_meta.read_bytes() == saved_meta_bytes
        assert _read_index_records_root(db_path) == expected_records_root


def test_companion_lane_set_reviewed_passes_ready_orchestrator(
    tmp_path: Path,
) -> None:
    """aw ipd set reviewed succeeds on a ready staged companion-lane orchestrator."""
    target, companion, env = _provision_companion_repos(tmp_path)
    with _patched_env(env):
        _seed_companion_plans(tmp_path, companion, include_child=True)
        lane, _handle = _add_lane_worktree(target, "orc001", env)
        companion_plan = runner_shared.resolve_plan_path(target, "", "orc001")
        companion_meta = companion / "records" / "meta" / "orc001.jsonl"
        saved_plan_bytes = companion_plan.read_bytes()
        saved_meta_bytes = companion_meta.read_bytes()

        lane_copy = lane_containment.resolve_companion_lane_path(
            lane, companion_plan, repo=target
        )
        cov_res = coverage_record.write(
            lane_copy, coverage_record.COVERAGE_PASS, repo=lane, commit=False
        )
        assert cov_res.written is True
        _record_gate_review(lane)

        rc = cli.main(
            [
                "ipd",
                "set",
                "reviewed",
                "orc001",
                "--message",
                "APPROVE",
                "--dir",
                str(lane),
            ]
        )

        assert rc == 0
        assert (
            runner_shared._read_plan_status(lane, lane_copy, id6="orc001") == "reviewed"
        )
        assert companion_plan.read_bytes() == saved_plan_bytes
        assert companion_meta.read_bytes() == saved_meta_bytes


def test_state_for_record_reads_companion_staged_lane_log_without_touching_companion_index(
    tmp_path: Path,
) -> None:
    """status_set._state_for_record reads staged lane plan_role without rewriting companion index.db."""
    target, companion, env = _provision_companion_repos(tmp_path)
    state_root = _configure_companion_state_root(target, companion)
    with _patched_env(env):
        _seed_companion_plans(tmp_path, companion, include_child=True)
        lane, _handle = _add_lane_worktree(target, "orc001", env)
        companion_plan = runner_shared.resolve_plan_path(target, "", "orc001")
        lane_copy = lane_containment.resolve_companion_lane_path(
            lane, companion_plan, repo=target
        )

        expected_records_root = str((companion / "records").resolve())
        artifact_meta.query(project_context=artifact_meta.legacy_context(lane))
        db_path = state_root / "index.db"
        assert db_path.is_file()
        assert _read_index_records_root(db_path) == expected_records_root

        rec = status_set.read_artifact_record(lane_copy, lane)
        assert rec is not None
        assert rec.id6 == "orc001"
        state = status_set._state_for_record(rec, lane)

        assert state.fields["plan_role"] == "orchestrator"
        assert _read_index_records_root(db_path) == expected_records_root


def test_staleness_precomputation_triggers_for_v2_orchestrator_plan_role(
    tmp_path: Path,
) -> None:
    """Transitioning a metadata_schema: 2 orchestrator to reviewed triggers _precompute_plan_staleness."""
    target, companion, env = _provision_companion_repos(tmp_path)
    with _patched_env(env):
        _seed_companion_plans(tmp_path, companion, include_child=True)
        lane, _handle = _add_lane_worktree(target, "orc001", env)
        companion_plan = runner_shared.resolve_plan_path(target, "", "orc001")
        lane_copy = lane_containment.resolve_companion_lane_path(
            lane, companion_plan, repo=target
        )
        cov_res = coverage_record.write(
            lane_copy, coverage_record.COVERAGE_PASS, repo=lane, commit=False
        )
        assert cov_res.written is True
        _record_gate_review(lane)

        with mock.patch.object(
            status_set,
            "_precompute_plan_staleness",
            wraps=status_set._precompute_plan_staleness,
        ) as mock_precompute:
            rc = cli.main(
                [
                    "ipd",
                    "set",
                    "reviewed",
                    "orc001",
                    "--message",
                    "APPROVE",
                    "--dir",
                    str(lane),
                ]
            )

        assert rc == 0
        assert mock_precompute.call_count == 1
        passed_records = mock_precompute.call_args.args[0]
        assert any(rec.id6 == "orc001" for rec in passed_records)
