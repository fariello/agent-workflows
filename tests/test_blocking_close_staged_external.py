"""Behavioral regression tests for cross-tree staged external-records lane metadata
resolution in ``check_engine.evaluate_blocking_close`` and ``status_set`` (IPD 26muh-puz29).
"""

from __future__ import annotations

import contextlib
import io
import json
import sqlite3
import subprocess
from pathlib import Path

import pytest

from agent_workflows import (
    artifact_meta,
    check_engine,
    cli,
    lane_containment,
    project_context,
    project_registry,
    status_set,
)
from tests import support
from tests.record_builder import RecordBuilder
from tests.test_companion_runner_integration import (
    _add_lane_worktree,
    _make_env,
    _patched_env,
    _provision_companion_repos,
)

pytestmark = pytest.mark.core


def _assert_index_db_canonical(
    index_db: Path,
    expected_records_root: Path,
    expected_ids: set[str],
) -> None:
    """Verify an on-disk ``index.db`` directly via read-only ``sqlite3``."""
    assert index_db.is_file(), f"expected index.db at {index_db}"
    conn = sqlite3.connect(f"file:{index_db}?mode=ro", uri=True)
    try:
        row = conn.execute(
            "SELECT value FROM meta WHERE key = 'records_root'"
        ).fetchone()
        assert row is not None, "index.db meta.records_root missing"
        assert row[0] == str(expected_records_root.resolve())
        db_ids = {
            r[0]
            for r in conn.execute(
                "SELECT id6 FROM artifacts WHERE id6 IS NOT NULL"
            ).fetchall()
        }
        assert db_ids == expected_ids
    finally:
        conn.close()


def _seed_release_and_gated_backlog(
    repo: Path,
    *,
    backlog_id: str = "bkl201",
    plan_id: str = "pln201",
    release_id: str = "rel201",
    priority: str = "medium",
) -> tuple[Path, Path, Path]:
    """Seed a planned release, a release-gated v2 backlog item, and a pending carrier plan."""
    rb = RecordBuilder(repo)
    rel_path = rb.release(
        id6=release_id,
        version="2.0.0",
        status="planned",
        summary="Next planned release",
        when="2026-12-09",
        set="rel201",
        order=1,
        slug="v2",
    )
    bkl_path = rb.backlog(
        id6=backlog_id,
        status="graduated",
        disposition="graduated",
        set="chkset",
        order=1,
        priority=priority,
        work_kind="bug",
        summary="Release-gated backlog item",
        when="2026-12-09",
        slug="gated-item",
        blocks_release="next",
        body="## Summary\nRelease-gated backlog item.\n",
    )
    pln_path = rb.plan(
        id6=plan_id,
        plan_role="child",
        title="Pending carrier plan",
        when="2026-12-09",
        set="chkset",
        order=1,
        status="approved",
        disposition="pending",
        slug="pending-carrier",
        from_backlog=backlog_id,
        blocks_release="next",
        priority=priority,
        work_kind="bug",
    )
    assert isinstance(rel_path, Path)
    assert isinstance(bkl_path, Path)
    assert isinstance(pln_path, Path)
    return rel_path, bkl_path, pln_path


def _provision_home_repo(td_path: Path) -> tuple[Path, Path, dict[str, str]]:
    """Provision a git repository configured with ``records_backend: home``."""
    target = td_path / "home_target"
    support.init_repo(target)
    (target / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    support.git(target, "add", "app.py")
    support.git(target, "commit", "-m", "initial commit")

    env = _make_env(td_path)
    (target / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (target / ".aw" / "system").mkdir(parents=True, exist_ok=True)
    proj_data = {
        "schema_version": 2,
        "metadata_schema": 2,
        "preset": "private-local-home",
        "delivery_mode": "untracked",
        "records_backend": "home",
        "git_policies": {"records": "none"},
        "cutovers": {
            "durable_carrier": "2026-01-01",
            "carrier_obligations": "2026-01-01",
        },
    }
    (target / ".aw" / "config" / "project.json").write_text(
        json.dumps(proj_data, indent=2) + "\n", encoding="utf-8"
    )
    (target / ".aw" / ".gitignore").write_text(
        "/config/local.json\n/state/\n/records/\n", encoding="utf-8"
    )
    subprocess.run(
        [
            "git",
            "-C",
            str(target),
            "add",
            "-f",
            ".aw/.gitignore",
            ".aw/config/project.json",
        ],
        env=env,
        capture_output=True,
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(target), "commit", "-m", "commit home config"],
        env=env,
        capture_output=True,
        check=True,
    )
    with _patched_env(env):
        ctx = project_context.resolve_project_context(target_repo=str(target))
        assert ctx.records_backend == "home"
        project_registry.register_or_update_project(
            str(target.resolve()),
            env["AW_HOME"],
            project_id=ctx.project_id,
            delivery_mode="untracked",
            records_backend="home",
        )
        home_records = Path(ctx.logical_roots["records"])
        for sub in (
            "releases",
            "backlog/open",
            "backlog/graduated",
            "backlog/done",
            "plans/pending",
            "plans/executed",
            "meta",
        ):
            (home_records / sub).mkdir(parents=True, exist_ok=True)
    return target, home_records, env


def _provision_inrepo_git_repo(
    td_path: Path, name: str = "inrepo_target"
) -> tuple[Path, dict[str, str]]:
    """Provision an in-repo v2 git repository with required record directories."""
    repo = td_path / name
    support.init_repo(repo)
    env = _make_env(td_path)
    (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    proj_data = {
        "schema_version": 2,
        "metadata_schema": 2,
        "preset": "team-tracked",
        "delivery_mode": "tracked",
        "records_backend": "repository",
        "git_policies": {"records": "target-git"},
        "cutovers": {
            "durable_carrier": "2026-01-01",
            "carrier_obligations": "2026-01-01",
        },
    }
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps(proj_data, indent=2) + "\n", encoding="utf-8"
    )
    (repo / ".aw" / ".gitignore").write_text("/state/\n", encoding="utf-8")
    for sub in (
        "releases",
        "backlog/open",
        "backlog/graduated",
        "backlog/done",
        "plans/pending",
        "plans/executed",
        "meta",
    ):
        (repo / ".aw" / "records" / sub).mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "add",
            "-f",
            ".aw/.gitignore",
            ".aw/config/project.json",
        ],
        env=env,
        capture_output=True,
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-m", "init in-repo config"],
        env=env,
        capture_output=True,
        check=True,
    )
    return repo, env


def test_evaluate_blocking_close_companion_staged_lane_enforces_v2_gate_against_gate_dir(
    tmp_path: Path,
) -> None:
    """evaluate_blocking_close enforces v2 blocks_release for a companion staged lane path against --gate-dir."""
    target, companion, env = _provision_companion_repos(tmp_path)
    with _patched_env(env):
        _rel, bkl_path, _pln = _seed_release_and_gated_backlog(
            target, priority="medium"
        )
        wt, _handle = _add_lane_worktree(target, "bkl201", env)
        staged_bkl = lane_containment.stage_companion_lane_artifact(
            wt, bkl_path, companion / "records"
        )

        verdict_done = check_engine.evaluate_blocking_close(target, staged_bkl, "done")
        assert verdict_done.legitimate is False
        assert verdict_done.severity == "error"
        assert "not executed/implemented" in verdict_done.reason

        verdict_parked = check_engine.evaluate_blocking_close(
            target, staged_bkl, "parked"
        )
        assert verdict_parked.legitimate is True
        assert verdict_parked.severity == "warn"
        assert "'next'" in verdict_parked.reason

        verdict_grad = check_engine.evaluate_blocking_close(
            target, staged_bkl, "graduated"
        )
        assert verdict_grad.legitimate is True
        assert verdict_grad.severity == "ok"
        assert "'next'" in verdict_grad.reason

        verdict_demote = check_engine.evaluate_blocking_close(
            target, staged_bkl, "open", prior_priority="high"
        )
        assert verdict_demote.legitimate is True
        assert verdict_demote.severity == "warn"
        assert "demoting the priority" in verdict_demote.reason


def test_evaluate_blocking_close_home_staged_lane_enforces_v2_gate_against_gate_dir(
    tmp_path: Path,
) -> None:
    """evaluate_blocking_close enforces v2 blocks_release for a records_backend=home staged lane."""
    target, home_records, env = _provision_home_repo(tmp_path)
    with _patched_env(env):
        _rel, bkl_path, _pln = _seed_release_and_gated_backlog(target)
        wt, _handle = _add_lane_worktree(target, "home201", env)
        staged_bkl = lane_containment.stage_companion_lane_artifact(
            wt, bkl_path, home_records
        )

        verdict_done = check_engine.evaluate_blocking_close(target, staged_bkl, "done")
        assert verdict_done.legitimate is False
        assert verdict_done.severity == "error"
        assert "not executed/implemented" in verdict_done.reason


def test_evaluate_blocking_close_staged_lane_meta_overrides_canonical(
    tmp_path: Path,
) -> None:
    """Staged lane meta/<id6>.jsonl overrides canonical companion metadata for de-gate and gate addition."""
    target, companion, env = _provision_companion_repos(tmp_path)
    with _patched_env(env):
        _rel, bkl201_path, _pln = _seed_release_and_gated_backlog(target)
        bkl202_path = RecordBuilder(target).backlog(
            id6="bkl202",
            status="graduated",
            disposition="graduated",
            set="chkset",
            order=2,
            priority="medium",
            work_kind="chore",
            summary="Originally ungated backlog item",
            when="2026-12-09",
            slug="ungated-item",
            body="## Summary\nOriginally ungated.\n",
        )
        assert isinstance(bkl202_path, Path)

        wt, _handle = _add_lane_worktree(target, "ovr201", env)
        staged_bkl201 = lane_containment.stage_companion_lane_artifact(
            wt, bkl201_path, companion / "records"
        )
        staged_bkl202 = lane_containment.stage_companion_lane_artifact(
            wt, bkl202_path, companion / "records"
        )

        # (a) De-gate bkl201 in staged lane while companion still holds blocks_release="next".
        lane_ctx_201 = status_set._meta_context_for_record_path(wt, staged_bkl201)
        with artifact_meta.force_in_memory_cache():
            res_degate = artifact_meta.append(
                "bkl201",
                [{"op": "unset", "fields": ["blocks_release"]}],
                project_context=lane_ctx_201,
                actor={"tool": "test"},
            )
        assert res_degate.get("committed"), res_degate

        verdict_degated = check_engine.evaluate_blocking_close(
            target, staged_bkl201, "done"
        )
        assert verdict_degated.legitimate is True
        assert verdict_degated.path == "DE-GATED"

        # (b) Add blocks_release="next" to originally ungated bkl202 in staged lane.
        lane_ctx_202 = status_set._meta_context_for_record_path(wt, staged_bkl202)
        with artifact_meta.force_in_memory_cache():
            res_gate = artifact_meta.append(
                "bkl202",
                [{"op": "set", "fields": {"blocks_release": "next"}}],
                project_context=lane_ctx_202,
                actor={"tool": "test"},
            )
        assert res_gate.get("committed"), res_gate

        verdict_added = check_engine.evaluate_blocking_close(
            target, staged_bkl202, "done"
        )
        assert verdict_added.legitimate is False
        assert verdict_added.severity == "error"


def test_missing_staged_meta_log_falls_back_to_canonical_external_meta(
    tmp_path: Path,
) -> None:
    """When staged meta/<id6>.jsonl is absent, both check_engine and aw backlog set fall back to canonical external metadata."""
    target, companion, env = _provision_companion_repos(tmp_path)
    with _patched_env(env):
        _rel, bkl_path, _pln = _seed_release_and_gated_backlog(target)
        wt, _handle = _add_lane_worktree(target, "miss201", env)
        staged_bkl = lane_containment.stage_companion_lane_artifact(
            wt, bkl_path, companion / "records"
        )
        staged_meta = wt / ".aw" / "records" / "meta" / "bkl201.jsonl"
        assert staged_meta.is_file()
        staged_meta.unlink()
        assert not staged_meta.exists()

        verdict_from_main = check_engine.evaluate_blocking_close(
            target, staged_bkl, "done"
        )
        assert verdict_from_main.legitimate is False
        assert verdict_from_main.severity == "error"

        verdict_from_lane = check_engine.evaluate_blocking_close(wt, staged_bkl, "done")
        assert verdict_from_lane.legitimate is False
        assert verdict_from_lane.severity == "error"

        err_buf = io.StringIO()
        out_buf = io.StringIO()
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
            rc = cli.main(
                [
                    "backlog",
                    "set",
                    str(staged_bkl),
                    "--status",
                    "done",
                    "--dir",
                    str(wt),
                    "--gate-dir",
                    str(target),
                    "--dry-run",
                    "--no-commit",
                ]
            )
        assert (
            rc == 1
        ), f"expected exit 1, got {rc}; out={out_buf.getvalue()!r} err={err_buf.getvalue()!r}"
        assert "pln201" in (err_buf.getvalue() + out_buf.getvalue())
        assert staged_bkl.is_file()


def test_cli_backlog_set_explicit_staged_path_with_main_dir_refuses(
    tmp_path: Path,
) -> None:
    """aw backlog set <staged_bkl> --status done --dir <main> --gate-dir <main> refuses with exit 1."""
    target, companion, env = _provision_companion_repos(tmp_path)
    with _patched_env(env):
        _rel, bkl_path, _pln = _seed_release_and_gated_backlog(target)
        wt, _handle = _add_lane_worktree(target, "cli201", env)
        staged_bkl = lane_containment.stage_companion_lane_artifact(
            wt, bkl_path, companion / "records"
        )
        before_bytes = staged_bkl.read_bytes()

        err_buf = io.StringIO()
        out_buf = io.StringIO()
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
            rc = cli.main(
                [
                    "backlog",
                    "set",
                    str(staged_bkl),
                    "--status",
                    "done",
                    "--dir",
                    str(target),
                    "--gate-dir",
                    str(target),
                    "--dry-run",
                    "--no-commit",
                ]
            )
        combined = err_buf.getvalue() + out_buf.getvalue()
        assert rc == 1, f"expected exit 1, got {rc}; output={combined!r}"
        assert "pln201" in combined
        assert staged_bkl.read_bytes() == before_bytes


def test_evaluate_blocking_close_inrepo_linked_worktree_against_main_gate_dir(
    tmp_path: Path,
) -> None:
    """evaluate_blocking_close enforces v2 blocks_release for an in-repo linked worktree path against main."""
    main_repo, env = _provision_inrepo_git_repo(tmp_path)
    with _patched_env(env):
        _rel, bkl_path, _pln = _seed_release_and_gated_backlog(main_repo)
        subprocess.run(
            ["git", "-C", str(main_repo), "add", "-A"],
            env=env,
            capture_output=True,
            check=True,
        )
        subprocess.run(
            ["git", "-C", str(main_repo), "commit", "-m", "seed v2 records"],
            env=env,
            capture_output=True,
            check=True,
        )
        wt, _handle = _add_lane_worktree(main_repo, "inrepo201", env)
        rel_bkl = bkl_path.resolve().relative_to(main_repo.resolve())
        wt_bkl = wt / rel_bkl
        assert wt_bkl.is_file()

        verdict = check_engine.evaluate_blocking_close(main_repo, wt_bkl, "done")
        assert verdict.legitimate is False
        assert verdict.severity == "error"
        assert "not executed/implemented" in verdict.reason


def test_evaluate_blocking_close_preserves_main_and_lane_index_db(
    tmp_path: Path,
) -> None:
    """evaluate_blocking_close leaves both main and lane index.db canonical on disk."""
    target, companion, env = _provision_companion_repos(tmp_path)
    with _patched_env(env):
        _rel, bkl_path, _pln = _seed_release_and_gated_backlog(target)
        wt, _handle = _add_lane_worktree(target, "idx201", env)
        staged_bkl = lane_containment.stage_companion_lane_artifact(
            wt, bkl_path, companion / "records"
        )
        comp_records = companion / "records"
        expected_ids = {"rel201", "bkl201", "pln201"}

        assert cli.main(["index", "rebuild", "--dir", str(target)]) == 0
        assert cli.main(["index", "rebuild", "--dir", str(wt)]) == 0
        main_index_db = target / ".aw" / "state" / "index.db"
        lane_index_db = wt / ".aw" / "state" / "index.db"
        _assert_index_db_canonical(main_index_db, comp_records, expected_ids)
        _assert_index_db_canonical(lane_index_db, comp_records, expected_ids)

        # Case 1: staged meta/<id6>.jsonl present
        verdict_present = check_engine.evaluate_blocking_close(
            target, staged_bkl, "done"
        )
        assert verdict_present.legitimate is False
        _assert_index_db_canonical(main_index_db, comp_records, expected_ids)
        _assert_index_db_canonical(lane_index_db, comp_records, expected_ids)

        # Case 2: staged meta/<id6>.jsonl absent (canonical fallback)
        staged_meta = wt / ".aw" / "records" / "meta" / "bkl201.jsonl"
        staged_meta.unlink()
        verdict_absent = check_engine.evaluate_blocking_close(
            target, staged_bkl, "done"
        )
        assert verdict_absent.legitimate is False
        _assert_index_db_canonical(main_index_db, comp_records, expected_ids)
        _assert_index_db_canonical(lane_index_db, comp_records, expected_ids)

        # Case 3: CLI aw backlog set --gate-dir with missing staged log preserves both index.db files
        err_buf = io.StringIO()
        out_buf = io.StringIO()
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
            rc = cli.main(
                [
                    "backlog",
                    "set",
                    str(staged_bkl),
                    "--status",
                    "done",
                    "--dir",
                    str(target),
                    "--gate-dir",
                    str(target),
                    "--dry-run",
                    "--no-commit",
                ]
            )
        assert rc == 1
        _assert_index_db_canonical(main_index_db, comp_records, expected_ids)
        _assert_index_db_canonical(lane_index_db, comp_records, expected_ids)


def test_unmarked_lane_and_symlink_escape_are_not_treated_as_staged_lane(
    tmp_path: Path,
) -> None:
    """Unmarked lanes, unrelated repos, and symlink escapes are rejected by cross-tree resolution."""
    target, companion, env = _provision_companion_repos(tmp_path)
    with _patched_env(env):
        _rel, bkl_path, _pln = _seed_release_and_gated_backlog(target)
        comp_records = companion / "records"
        expected_ids = {"rel201", "bkl201", "pln201"}
        assert cli.main(["index", "rebuild", "--dir", str(target)]) == 0
        main_index_db = target / ".aw" / "state" / "index.db"
        _assert_index_db_canonical(main_index_db, comp_records, expected_ids)

        # (a) Unmarked lane worktree (no .aw/state/companion-staged-baseline.json)
        unmarked_wt, _handle1 = _add_lane_worktree(target, "unmarked01", env)
        scratch_repo, _ = _provision_inrepo_git_repo(tmp_path, name="scratch_fake_seed")
        fake_src = RecordBuilder(scratch_repo).backlog(
            id6="fake01",
            status="graduated",
            disposition="graduated",
            set="fakeset",
            order=1,
            priority="high",
            work_kind="bug",
            summary="Synthetic unmarked lane item",
            when="2026-12-09",
            slug="fake-item",
            blocks_release="next",
        )
        assert isinstance(fake_src, Path)
        fake_bkl = (
            unmarked_wt / ".aw" / "records" / "backlog" / "graduated" / fake_src.name
        )
        fake_bkl.parent.mkdir(parents=True, exist_ok=True)
        fake_bkl.write_bytes(fake_src.read_bytes())
        fake_meta_dest = unmarked_wt / ".aw" / "records" / "meta" / "fake01.jsonl"
        fake_meta_dest.parent.mkdir(parents=True, exist_ok=True)
        fake_meta_dest.write_bytes(
            (scratch_repo / ".aw" / "records" / "meta" / "fake01.jsonl").read_bytes()
        )
        assert not (
            unmarked_wt / lane_containment.COMPANION_STAGED_BASELINE_REL
        ).exists()

        assert (
            check_engine._meta_state_for_path(target, fake_bkl, meta_type="backlog")
            is None
        )
        _assert_index_db_canonical(main_index_db, comp_records, expected_ids)

        # (b) Active staged lane with symlink pointing into a separate unrelated git repository
        active_wt, _handle2 = _add_lane_worktree(target, "active01", env)
        lane_containment.stage_companion_lane_artifact(
            active_wt, bkl_path, comp_records
        )
        unrelated_repo, _ = _provision_inrepo_git_repo(tmp_path, name="unrelated_repo")
        unrelated_bkl = RecordBuilder(unrelated_repo).backlog(
            id6="unrl01",
            status="graduated",
            disposition="graduated",
            set="unrlset",
            order=1,
            priority="high",
            work_kind="bug",
            summary="Unrelated repo item",
            when="2026-12-09",
            slug="unrelated-item",
            blocks_release="next",
        )
        assert isinstance(unrelated_bkl, Path)

        symlink_path = (
            active_wt / ".aw" / "records" / "backlog" / "graduated" / unrelated_bkl.name
        )
        symlink_path.symlink_to(unrelated_bkl)

        assert (
            check_engine._meta_state_for_path(target, symlink_path, meta_type="backlog")
            is None
        )
        assert (
            check_engine._meta_state_for_path(
                target, unrelated_bkl, meta_type="backlog"
            )
            is None
        )
        ctx_for_sym = status_set._meta_context_for_record_path(target, symlink_path)
        assert (
            Path(ctx_for_sym.logical_roots["records"]).resolve()
            == comp_records.resolve()
        )
        ctx_for_unrelated = status_set._meta_context_for_record_path(
            target, unrelated_bkl
        )
        assert (
            Path(ctx_for_unrelated.logical_roots["records"]).resolve()
            == comp_records.resolve()
        )
        _assert_index_db_canonical(main_index_db, comp_records, expected_ids)
