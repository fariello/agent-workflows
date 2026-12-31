"""Regression tests for companion-staged lane Set membership in orchestrator readiness (IPD 35gor-cik42)."""

from __future__ import annotations

import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any
from unittest import mock


from agent_workflows import (
    artifact_meta,
    cli,
    coverage_record,
    lane_containment,
    orchestrator_readiness,
    runner_shared,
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


_SETID = "cmpset"


def _seed_companion_set(
    tmp: Path,
    companion: Path,
    *,
    chc001_status: str = "to-review",
) -> tuple[Path, Path]:
    """Seed orc001 (declaring 01 chc001 and 02 chl002) and chc001 into companion records."""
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
        status=chc001_status,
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
    scope_paths: str = "README.md",
) -> Path:
    """Create a v2 child IPD + metadata log only inside <lane>/.aw/records/."""
    scratch = tmp / f"scratch_lane_{id6}_{status}_{scope_paths.replace('/', '_')}"
    if scratch.exists():
        shutil.rmtree(scratch)
    built = _write_child_plan(
        scratch,
        id6=id6,
        setid=_SETID,
        order=order,
        status=status,
        scope_paths=scope_paths,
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


def _snapshot_tree(root: Path) -> dict[str, bytes]:
    """Return {rel_posix: bytes} for all files under root."""
    out: dict[str, bytes] = {}
    if not root.exists():
        return out
    for p in sorted(root.rglob("*")):
        if p.is_file():
            out[p.relative_to(root).as_posix()] = p.read_bytes()
    return out


def _mark_orc_reviewed_via_cli(repo_dir: Path) -> None:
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


def test_case_a_lane_only_child_recognized_by_membership_and_readiness(
    tmp_path: Path,
) -> None:
    """Case (a): lane-only child (and newly scaffolded lane child) is recognized without touching companion."""
    target, companion, env = _provision_companion_repos(tmp_path)
    with _patched_env(env):
        companion_plan, companion_chc = _seed_companion_set(tmp_path, companion)
        companion_snapshot = _snapshot_tree(companion / "records")

        lane, _handle = _add_lane_worktree(target, "orc001", env)
        lane_copy = lane_containment.resolve_companion_lane_path(
            lane, companion_plan, repo=target
        )
        lane_chl002 = _write_lane_only_child(tmp_path, lane)

        cov_res = coverage_record.write(
            lane_copy, coverage_record.COVERAGE_PASS, repo=lane, commit=False
        )
        assert cov_res.written is True

        mem = runner_shared.read_set_membership(lane, _SETID)
        assert mem.orchestrator is not None
        assert mem.orchestrator.id6 == "orc001"
        assert mem.orchestrator.path.resolve() == lane_copy.resolve()

        children_by_id = {c.id6: c for c in mem.children}
        assert set(children_by_id.keys()) == {"chc001", "chl002"}
        assert children_by_id["chc001"].path.resolve() == companion_chc.resolve()
        assert children_by_id["chl002"].path.resolve() == lane_chl002.resolve()

        readiness = orchestrator_readiness.review_readiness(lane, lane_copy, ask=False)
        assert readiness.ready is True
        assert readiness.findings == ()
        assert not any(
            f.code == orchestrator_readiness.CODE_CHILD_UNAUTHORED
            for f in readiness.findings
        )
        assert _snapshot_tree(companion / "records") == companion_snapshot

        rc_scaffold = cli.main(
            [
                "ipd",
                "scaffold",
                "--plan-role",
                "child",
                "--set",
                _SETID,
                "--order",
                "3",
                "--title",
                "Lane scaffolded child",
                "--author",
                "test",
                "--priority",
                "medium",
                "--work-kind",
                "bug",
                "--scope-paths",
                "app.py",
                "--apply",
                "--dir",
                str(lane),
            ]
        )
        assert rc_scaffold == 0

        mem_after = runner_shared.read_set_membership(lane, _SETID)
        order3 = [c for c in mem_after.children if c.order == 3]
        assert len(order3) == 1
        assert (
            order3[0]
            .path.resolve()
            .is_relative_to((lane / ".aw" / "records" / "plans").resolve())
        )
        assert _snapshot_tree(companion / "records") == companion_snapshot


def test_case_b_lane_only_child_status_and_author_lint_enforced(
    tmp_path: Path,
) -> None:
    """Case (b): review_readiness enforces status and author lint on lane-only children."""
    target, companion, env = _provision_companion_repos(tmp_path)
    with _patched_env(env):
        companion_plan, _companion_chc = _seed_companion_set(tmp_path, companion)

        lane_draft, _h1 = _add_lane_worktree(target, "orc001-draft", env)
        lane_copy_draft = lane_containment.resolve_companion_lane_path(
            lane_draft, companion_plan, repo=target
        )
        _write_lane_only_child(tmp_path, lane_draft, status="draft")
        assert (
            coverage_record.write(
                lane_copy_draft,
                coverage_record.COVERAGE_PASS,
                repo=lane_draft,
                commit=False,
            ).written
            is True
        )

        res_draft = orchestrator_readiness.review_readiness(
            lane_draft, lane_copy_draft, ask=False
        )
        assert res_draft.ready is False
        assert any(
            f.code == orchestrator_readiness.CODE_CHILD_STATUS and f.subject == "chl002"
            for f in res_draft.findings
        )
        assert not any(
            f.code == orchestrator_readiness.CODE_CHILD_UNAUTHORED
            for f in res_draft.findings
        )

        lane_lint, _h2 = _add_lane_worktree(target, "orc001-lint", env)
        lane_copy_lint = lane_containment.resolve_companion_lane_path(
            lane_lint, companion_plan, repo=target
        )
        _write_lane_only_child(
            tmp_path, lane_lint, status="to-review", scope_paths="TODO"
        )
        assert (
            coverage_record.write(
                lane_copy_lint,
                coverage_record.COVERAGE_PASS,
                repo=lane_lint,
                commit=False,
            ).written
            is True
        )

        res_lint = orchestrator_readiness.review_readiness(
            lane_lint, lane_copy_lint, ask=False
        )
        assert res_lint.ready is False
        assert any(
            f.code == orchestrator_readiness.CODE_CHILD_LINT and f.subject == "chl002"
            for f in res_lint.findings
        )
        assert not any(
            f.code == orchestrator_readiness.CODE_CHILD_UNAUTHORED
            for f in res_lint.findings
        )


def test_case_c_handle_review_orchestrator_readiness_passes_with_lane_only_child(
    tmp_path: Path,
) -> None:
    """Case (c): end-to-end handle_review_orchestrator_readiness passes with 0 retries for lane-only child."""
    target, companion, env = _provision_companion_repos(tmp_path)
    with _patched_env(env):
        companion_plan, _companion_chc = _seed_companion_set(tmp_path, companion)
        companion_meta = companion / "records" / "meta" / "orc001.jsonl"
        saved_plan_bytes = companion_plan.read_bytes()
        saved_meta_bytes = companion_meta.read_bytes()

        lane, handle = _add_lane_worktree(target, "orc001", env)
        lane_copy = lane_containment.resolve_companion_lane_path(
            lane, companion_plan, repo=target
        )
        _write_lane_only_child(tmp_path, lane)

        cov_res = coverage_record.write(
            lane_copy, coverage_record.COVERAGE_PASS, repo=lane, commit=False
        )
        assert cov_res.written is True
        _mark_orc_reviewed_via_cli(lane)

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

        with mock.patch.object(
            runner_shared, "ask_orchestrator_probe", _fake_probe_pass
        ):
            result = runner_shared.handle_review_orchestrator_readiness(
                tree=lane,
                item=item,
                attempt=attempt,
                state=state,
                run_dir=tmp_path / "run",
                attempt_no=1,
                raw_launcher=_forbidden_launcher,
                host_labels=runner_shared.OC_HOST_LABELS,
                tracker=None,
                work_dir=str(lane),
                wt_handle=handle,
                plan_path=companion_plan,
                disposition="reviewed",
                exit_code=0,
                save_state=lambda *_a, **_kw: None,
                append_jsonl=lambda *_a, **_kw: None,
            )

        assert result.disposition == "reviewed"
        assert result.refused is False
        assert runner_shared.review_orchestrator_retry_attempts(item) == 0
        assert item.get("refusal") is None
        assert companion_plan.read_bytes() == saved_plan_bytes
        assert companion_meta.read_bytes() == saved_meta_bytes


def test_case_d_shadowing_and_moved_retired_precedence(tmp_path: Path) -> None:
    """Case (d): staged lane copy shadows companion status and superseded lane move triggers CODE_CHILD_TERMINAL."""
    target, companion, env = _provision_companion_repos(tmp_path)
    with _patched_env(env):
        companion_plan, companion_chc = _seed_companion_set(
            tmp_path, companion, chc001_status="draft"
        )

        # (i) Staged lane update from draft -> to-review shadows companion draft copy
        lane1, _h1 = _add_lane_worktree(target, "orc001-shadow", env)
        lane_containment.resolve_companion_lane_path(lane1, companion_plan, repo=target)
        lane_chc1 = lane_containment.resolve_companion_lane_path(
            lane1, companion_chc, repo=target
        )
        rc_set = cli.main(["ipd", "set", "to-review", "chc001", "--dir", str(lane1)])
        assert rc_set == 0

        single_mem = runner_shared.read_set_membership(lane1, _SETID)
        all_mem = orchestrator_readiness.resolve_all_set_memberships(lane1)[_SETID]
        for mem in (single_mem, all_mem):
            chc_matches = [c for c in mem.children if c.id6 == "chc001"]
            assert len(chc_matches) == 1
            assert chc_matches[0].status == "to-review"
            assert chc_matches[0].path.resolve() == lane_chc1.resolve()

        # (ii) Staged lane move from pending/ to superseded/ suppresses companion pending/ copy
        lane2, _h2 = _add_lane_worktree(target, "orc001-superseded", env)
        lane_copy2 = lane_containment.resolve_companion_lane_path(
            lane2, companion_plan, repo=target
        )
        lane_chc2 = lane_containment.resolve_companion_lane_path(
            lane2, companion_chc, repo=target
        )
        _write_lane_only_child(tmp_path, lane2)
        assert (
            coverage_record.write(
                lane_copy2,
                coverage_record.COVERAGE_PASS,
                repo=lane2,
                commit=False,
            ).written
            is True
        )

        superseded_dir = lane2 / ".aw" / "records" / "plans" / "superseded"
        superseded_dir.mkdir(parents=True, exist_ok=True)
        superseded_path = superseded_dir / lane_chc2.name
        shutil.move(str(lane_chc2), str(superseded_path))
        raw_text = superseded_path.read_text(encoding="utf-8")
        superseded_path.write_text(
            raw_text.replace("status: draft", "status: superseded", 1),
            encoding="utf-8",
        )
        lane_chc_meta = lane2 / ".aw" / "records" / "meta" / "chc001.jsonl"
        existing_events = [
            json.loads(line)
            for line in lane_chc_meta.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        next_seq = max(int(ev.get("seq", 0)) for ev in existing_events) + 1
        next_append = max(int(ev.get("append", 0)) for ev in existing_events) + 1
        transition_event = {
            "v": 1,
            "seq": next_seq,
            "append": next_append,
            "at": "2026-12-09T00:00:00+00:00",
            "actor": {"tool": "test"},
            "op": "transition",
            "from": "draft",
            "to": "superseded",
            "path": f"plans/superseded/{superseded_path.name}",
            "message": "superseded in lane",
        }
        with lane_chc_meta.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(transition_event, sort_keys=True) + "\n")

        single_mem2 = runner_shared.read_set_membership(lane2, _SETID)
        all_mem2 = orchestrator_readiness.resolve_all_set_memberships(lane2)[_SETID]
        for mem in (single_mem2, all_mem2):
            chc_matches = [c for c in mem.children if c.id6 == "chc001"]
            assert len(chc_matches) == 1
            assert chc_matches[0].status == "superseded"
            assert chc_matches[0].path.resolve() == superseded_path.resolve()

        res_sup = orchestrator_readiness.review_readiness(lane2, lane_copy2, ask=False)
        assert res_sup.ready is False
        assert any(
            f.code == orchestrator_readiness.CODE_CHILD_TERMINAL
            and f.subject == "chc001"
            for f in res_sup.findings
        )


def test_case_e_resolve_all_parity_and_index_db_isolation(tmp_path: Path) -> None:
    """Case (e): resolve_all_set_memberships matches read_set_membership and never clobbers index.db."""
    target, companion, env = _provision_companion_repos(tmp_path)
    with _patched_env(env):
        companion_plan, companion_chc = _seed_companion_set(tmp_path, companion)
        lane, _handle = _add_lane_worktree(target, "orc001", env)
        lane_copy = lane_containment.resolve_companion_lane_path(
            lane, companion_plan, repo=target
        )
        lane_chl002 = _write_lane_only_child(tmp_path, lane)
        assert (
            coverage_record.write(
                lane_copy, coverage_record.COVERAGE_PASS, repo=lane, commit=False
            ).written
            is True
        )

        rc_rebuild = cli.main(["index", "rebuild", "--dir", str(lane)])
        assert rc_rebuild == 0
        index_db = lane / ".aw" / "state" / "index.db"
        assert index_db.is_file()

        all_mem = orchestrator_readiness.resolve_all_set_memberships(lane)
        single_mem = runner_shared.read_set_membership(lane, _SETID)
        res = orchestrator_readiness.review_readiness(
            lane, lane_copy, ask=False, membership=all_mem[_SETID]
        )

        assert all_mem[_SETID] == single_mem
        assert single_mem.orchestrator is not None
        assert single_mem.orchestrator.path.resolve() == lane_copy.resolve()
        children_by_id = {c.id6: c for c in single_mem.children}
        assert set(children_by_id.keys()) == {"chc001", "chl002"}
        assert children_by_id["chc001"].path.resolve() == companion_chc.resolve()
        assert children_by_id["chl002"].path.resolve() == lane_chl002.resolve()
        assert res.ready is True
        assert not any(
            f.code == orchestrator_readiness.CODE_CHILD_UNAUTHORED for f in res.findings
        )

        # Directly inspect <lane>/.aw/state/index.db read-only before any subsequent artifact_meta call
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
            assert db_ids == {"orc001", "chc001"}
            assert "chl002" not in db_ids
        finally:
            conn.close()

        canonical = artifact_meta.query(
            type="ipd", project_context=artifact_meta.legacy_context(lane)
        )
        assert {st.id6 for st in canonical.rows} == {"orc001", "chc001"}


def test_case_f_negative_guard_without_staged_baseline_marker(tmp_path: Path) -> None:
    """Case (f): without companion-staged-baseline.json (and in shared checkout), lane .aw/records is ignored."""
    target, companion, env = _provision_companion_repos(tmp_path)
    with _patched_env(env):
        _seed_companion_set(tmp_path, companion)
        lane, _handle = _add_lane_worktree(target, "orc001-unmarked", env)
        assert not (lane / lane_containment.COMPANION_STAGED_BASELINE_REL).exists()
        _write_lane_only_child(tmp_path, lane)

        single_mem = runner_shared.read_set_membership(lane, _SETID)
        all_mem = orchestrator_readiness.resolve_all_set_memberships(lane)[_SETID]
        for mem in (single_mem, all_mem):
            assert {c.id6 for c in mem.children} == {"chc001"}
            assert "chl002" not in {c.id6 for c in mem.children}

        shared_single = runner_shared.read_set_membership(target, _SETID)
        shared_all = orchestrator_readiness.resolve_all_set_memberships(target)[_SETID]
        assert {c.id6 for c in shared_single.children} == {"chc001"}
        assert {c.id6 for c in shared_all.children} == {"chc001"}
        assert not (target / ".aw" / "records").exists()


def test_companion_child_lint_not_shadowed_by_ancestor_dot_aw(tmp_path: Path) -> None:
    """An ancestor .aw/ directory above a companion repo must not shadow records/ during readiness lint."""
    (tmp_path / ".aw").mkdir()
    sub = tmp_path / "sub"
    sub.mkdir()
    target, companion, env = _provision_companion_repos(sub)
    with _patched_env(env):
        companion_plan, _companion_chc = _seed_companion_set(sub, companion)
        lane, _handle = _add_lane_worktree(target, "orc001", env)
        lane_copy = lane_containment.resolve_companion_lane_path(
            lane, companion_plan, repo=target
        )
        _write_lane_only_child(sub, lane)
        assert (
            coverage_record.write(
                lane_copy, coverage_record.COVERAGE_PASS, repo=lane, commit=False
            ).written
            is True
        )

        readiness = orchestrator_readiness.review_readiness(lane, lane_copy, ask=False)
        assert readiness.ready is True, readiness.findings
        assert readiness.findings == ()
