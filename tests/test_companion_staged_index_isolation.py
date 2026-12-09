"""Behavioral regression tests for companion-staged lane index.db isolation (IPD 29zoy-qax18)."""

from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path

import pytest

from agent_workflows import (
    artifact_meta,
    check_engine,
    cli,
    coverage_record,
    lane_containment,
)
from tests.test_companion_runner_integration import (
    _add_lane_worktree,
    _patched_env,
    _provision_companion_repos,
)
from tests.test_production_correction_turn import (
    _write_child_plan,
    _write_orchestrator_plan,
)

pytestmark = pytest.mark.core

_SETID = "idxiso"


def _seed_companion_set(tmp: Path, companion: Path) -> tuple[Path, Path]:
    """Seed companion orchestrator orc001 and child chc001 into companion records."""
    scratch = tmp / "scratch_companion"
    if scratch.exists():
        shutil.rmtree(scratch)
    child_rows = [
        (
            "01",
            "chc001",
            f".aw/records/plans/pending/20261004-{_SETID}-01-chc001-test-child.ipd.md",
        ),
        (
            "02",
            "chl002",
            f".aw/records/plans/pending/20261004-{_SETID}-02-chl002-test-child.ipd.md",
        ),
    ]
    _write_orchestrator_plan(
        scratch,
        id6="orc001",
        setid=_SETID,
        child_rows=child_rows,
    )
    _write_child_plan(
        scratch,
        id6="chc001",
        setid=_SETID,
        order=1,
        status="to-review",
    )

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

    orc_path = comp_pending / f"20261004-{_SETID}-00-orc001-test-orch.ipd.md"
    chc_path = comp_pending / f"20261004-{_SETID}-01-chc001-test-child.ipd.md"
    return orc_path, chc_path


def _write_lane_only_child(
    tmp: Path,
    lane: Path,
    *,
    id6: str = "chl002",
    order: int = 2,
    status: str = "to-review",
) -> Path:
    """Create a v2 child IPD and metadata log only inside <lane>/.aw/records/."""
    scratch = tmp / f"scratch_lane_{id6}"
    if scratch.exists():
        shutil.rmtree(scratch)
    built = _write_child_plan(
        scratch,
        id6=id6,
        setid=_SETID,
        order=order,
        status=status,
    )
    lane_pending = lane / ".aw" / "records" / "plans" / "pending"
    lane_meta = lane / ".aw" / "records" / "meta"
    lane_pending.mkdir(parents=True, exist_ok=True)
    lane_meta.mkdir(parents=True, exist_ok=True)

    dest_plan = lane_pending / built.name
    shutil.copy2(built, dest_plan)
    shutil.copy2(
        scratch / ".aw" / "records" / "meta" / f"{id6}.jsonl",
        lane_meta / f"{id6}.jsonl",
    )
    return dest_plan


def _assert_lane_index_canonical(
    index_db: Path,
    companion: Path,
    expected_ipd_ids: set[str],
) -> None:
    """Verify <lane>/.aw/state/index.db directly via read-only sqlite3."""
    assert index_db.is_file()
    conn = sqlite3.connect(f"file:{index_db}?mode=ro", uri=True)
    try:
        row = conn.execute(
            "SELECT value FROM meta WHERE key = 'records_root'"
        ).fetchone()
        assert row is not None
        assert row[0] == str((companion / "records").resolve())
        db_ids = {
            r[0]
            for r in conn.execute(
                "SELECT id6 FROM artifacts WHERE type = 'ipd'"
            ).fetchall()
        }
        assert db_ids == expected_ipd_ids
    finally:
        conn.close()


def _setup_staged_lane_with_canonical_index(
    tmp_path: Path,
    target: Path,
    companion: Path,
    env: dict[str, str],
) -> tuple[Path, Path, Path, Path]:
    """Stage orc001, write lane-only chl002 and passing coverage, then rebuild lane index.db."""
    companion_plan, _companion_chc = _seed_companion_set(tmp_path, companion)
    lane, _handle = _add_lane_worktree(target, "orc001", env)
    lane_copy = lane_containment.resolve_companion_lane_path(
        lane, companion_plan, repo=target
    )
    lane_chl002 = _write_lane_only_child(tmp_path, lane)
    cov_res = coverage_record.write(
        lane_copy, coverage_record.COVERAGE_PASS, repo=lane, commit=False
    )
    assert cov_res.written is True

    rc_rebuild = cli.main(["index", "rebuild", "--dir", str(lane)])
    assert rc_rebuild == 0
    index_db = lane / ".aw" / "state" / "index.db"
    _assert_lane_index_canonical(index_db, companion, {"orc001", "chc001"})
    return lane, lane_copy, lane_chl002, index_db


def test_coverage_record_read_and_is_current_preserve_lane_index_db(
    tmp_path: Path,
) -> None:
    """coverage_record.read and is_current read staged coverage without overwriting lane index.db."""
    target, companion, env = _provision_companion_repos(tmp_path)
    with _patched_env(env):
        lane, lane_copy, _lane_chl002, index_db = (
            _setup_staged_lane_with_canonical_index(tmp_path, target, companion, env)
        )
        lane_text = lane_copy.read_text(encoding="utf-8")

        rec_with_repo = coverage_record.read(lane_text, plan_path=lane_copy, repo=lane)
        assert rec_with_repo.verdict == coverage_record.COVERAGE_PASS
        assert (
            coverage_record.is_current(lane_text, plan_path=lane_copy, repo=lane)
            is True
        )
        _assert_lane_index_canonical(index_db, companion, {"orc001", "chc001"})

        rec_without_repo = coverage_record.read(
            lane_text, plan_path=lane_copy, repo=None
        )
        assert rec_without_repo.verdict == coverage_record.COVERAGE_PASS
        assert (
            coverage_record.is_current(lane_text, plan_path=lane_copy, repo=None)
            is True
        )
        _assert_lane_index_canonical(index_db, companion, {"orc001", "chc001"})


def test_check_engine_meta_records_with_fields_preserves_lane_index_db(
    tmp_path: Path,
) -> None:
    """check_engine._meta_records_with_fields overlays staged lane plans without touching index.db."""
    target, companion, env = _provision_companion_repos(tmp_path)
    with _patched_env(env):
        lane, _lane_copy, _lane_chl002, index_db = (
            _setup_staged_lane_with_canonical_index(tmp_path, target, companion, env)
        )

        rows = check_engine._meta_records_with_fields(lane, "ipd")
        by_id = {st.id6: path for path, st in rows}
        assert set(by_id.keys()) == {"orc001", "chc001", "chl002"}
        lane_plans_dir = (lane / ".aw" / "records" / "plans").resolve()
        assert by_id["orc001"].resolve().is_relative_to(lane_plans_dir)
        assert by_id["chl002"].resolve().is_relative_to(lane_plans_dir)

        _assert_lane_index_canonical(index_db, companion, {"orc001", "chc001"})


def test_check_engine_staged_path_and_map_helpers_preserve_lane_index_db(
    tmp_path: Path,
) -> None:
    """_meta_state_for_path and _meta_state_map resolve staged records without touching index.db."""
    target, companion, env = _provision_companion_repos(tmp_path)
    with _patched_env(env):
        lane, _lane_copy, lane_chl002, index_db = (
            _setup_staged_lane_with_canonical_index(tmp_path, target, companion, env)
        )

        st_for_path = check_engine._meta_state_for_path(
            lane, lane_chl002, meta_type="ipd"
        )
        assert st_for_path is not None
        assert st_for_path.id6 == "chl002"
        _assert_lane_index_canonical(index_db, companion, {"orc001", "chc001"})

        state_map = check_engine._meta_state_map(lane, "ipd", load_fields=True)
        resolved_chl = lane_chl002.resolve()
        assert resolved_chl in state_map
        assert state_map[resolved_chl].id6 == "chl002"
        _assert_lane_index_canonical(index_db, companion, {"orc001", "chc001"})


def test_staged_reads_inside_outer_scan_once_preserve_lane_index_db(
    tmp_path: Path,
) -> None:
    """Canonical and staged reads share an outer scan_once() without corrupting lane index.db."""
    target, companion, env = _provision_companion_repos(tmp_path)
    with _patched_env(env):
        lane, lane_copy, _lane_chl002, index_db = (
            _setup_staged_lane_with_canonical_index(tmp_path, target, companion, env)
        )
        lane_text = lane_copy.read_text(encoding="utf-8")

        with artifact_meta.scan_once():
            canonical = artifact_meta.query(
                type="ipd", project_context=artifact_meta.legacy_context(lane)
            )
            cov_rec = coverage_record.read(lane_text, plan_path=lane_copy, repo=lane)
            rows = check_engine._meta_records_with_fields(lane, "ipd")

        assert {st.id6 for st in canonical.rows} == {"orc001", "chc001"}
        assert cov_rec.verdict == coverage_record.COVERAGE_PASS
        assert {st.id6 for _path, st in rows} == {"orc001", "chc001", "chl002"}
        _assert_lane_index_canonical(index_db, companion, {"orc001", "chc001"})


def test_unmarked_lane_ignores_staged_records_and_keeps_index_canonical(
    tmp_path: Path,
) -> None:
    """An unmarked lane ignores lane-only .aw/records files and keeps index.db canonical."""
    target, companion, env = _provision_companion_repos(tmp_path)
    with _patched_env(env):
        _seed_companion_set(tmp_path, companion)
        lane, _handle = _add_lane_worktree(target, "orc001-unmarked", env)
        assert not (lane / lane_containment.COMPANION_STAGED_BASELINE_REL).exists()
        _write_lane_only_child(tmp_path, lane)

        rc_rebuild = cli.main(["index", "rebuild", "--dir", str(lane)])
        assert rc_rebuild == 0
        index_db = lane / ".aw" / "state" / "index.db"
        _assert_lane_index_canonical(index_db, companion, {"orc001", "chc001"})

        rows = check_engine._meta_records_with_fields(lane, "ipd")
        returned_ids = {st.id6 for _path, st in rows}
        assert returned_ids == {"orc001", "chc001"}
        assert "chl002" not in returned_ids
        _assert_lane_index_canonical(index_db, companion, {"orc001", "chc001"})
