"""Behavioral regression tests for companion spec review lane reconciliation and sweep teardown.

Covers IPD 37gat-hec73 (Set compspecrev, Order 01; backlog 31buw-sig98).
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import (
    artifact_meta,
    lane_containment,
    runner_shared,
    status_set,
)
from tests.record_builder import RecordBuilder
from tests.test_companion_review_attestation_kind import _write_staged_review
from tests.test_companion_runner_integration import (
    _add_lane_worktree,
    _patched_env,
    _provision_companion_repos,
)


def _git_commit_companion(companion: Path, env: dict[str, str], msg: str) -> None:
    """Commit all records created in the test companion fixture so git history is clean."""
    subprocess.run(
        ["git", "-C", str(companion), "add", "--", "records"],
        env=env,
        capture_output=True,
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(companion), "commit", "-qm", msg],
        env=env,
        capture_output=True,
        check=True,
    )


def _make_sweep_item(
    spec_id: str,
    spec_rel_logical: str,
    handle: Any,
    *,
    position: int = 1,
    include_attempt: bool = True,
) -> dict[str, Any]:
    attempts: list[dict[str, Any]] = []
    if include_attempt:
        attempts.append(
            {
                "number": 1,
                "worktree": str(handle.path),
                "worktree_branch": handle.branch,
                "worktree_lane_id": handle.lane_id,
                "worktree_base": handle.base_commit,
                "worktree_disposition": handle.disposition,
            }
        )
    return {
        "position": position,
        "id6": spec_id,
        "action": "review",
        "artifact_type": "spec",
        "configured_file": spec_rel_logical,
        "attempts": attempts,
    }


def _relocate_staged_spec_to_reviewed(
    wt: Path,
    staged_spec: Path,
    spec_id: str,
    *,
    update_meta: bool = True,
) -> Path:
    """Move a staged companion spec from specs/to-review/ to specs/reviewed/ inside `wt`."""
    reviewed_dir = wt / ".aw" / "records" / "specs" / "reviewed"
    reviewed_dir.mkdir(parents=True, exist_ok=True)
    moved_spec = reviewed_dir / staged_spec.name
    text = staged_spec.read_text(encoding="utf-8")
    updated = text.replace("status: to-review", "status: reviewed", 1)
    assert updated != text, "expected front-matter status mirror to update"
    moved_spec.write_text(updated, encoding="utf-8")
    staged_spec.unlink()

    if update_meta:
        lane_ctx = status_set._meta_context_for_record_path(wt, moved_spec)
        rel_under_records = f"specs/reviewed/{moved_spec.name}"
        res = artifact_meta.append(
            spec_id,
            [
                {
                    "op": "transition",
                    "from": "to-review",
                    "to": "reviewed",
                    "path": rel_under_records,
                    "message": "/aw-spec-review (test): reviewed",
                }
            ],
            project_context=lane_ctx,
            actor={"tool": "test"},
        )
        assert res.get("committed"), res
    return moved_spec


@pytest.mark.parametrize("spec_id", ["spc701", "37sap-rev29"])
def test_companion_spec_relocate_reconcile_route_and_clean_sweep_teardown(
    tmp_path: Path, spec_id: str
) -> None:
    """Relocated companion spec reconciles as `reviewed`, refuses teardown before routing,
    routes cleanly into companion records, and tears down cleanly afterward."""
    target, companion, env = _provision_companion_repos(tmp_path)
    records_root = companion / "records"
    assert "/records/" in (target / ".aw" / ".gitignore").read_text(encoding="utf-8")

    with _patched_env(env):
        spec_src = Path(
            RecordBuilder(target).spec(
                title=f"Companion relocated spec {spec_id}",
                id6=spec_id,
                set="compspec",
                slug="relocated-spec",
                when="2026-12-25",
                status="to-review",
            )
        )
        _git_commit_companion(companion, env, f"seed spec {spec_id}")
        spec_before_bytes = spec_src.read_bytes()

        wt, handle = _add_lane_worktree(target, f"sweep-{spec_id}", env)
        staged_spec = lane_containment.stage_companion_lane_artifact(
            wt, spec_src, records_root
        )
        moved_spec = _relocate_staged_spec_to_reviewed(wt, staged_spec, spec_id)
        staged_review = _write_staged_review(
            wt,
            subject_id=spec_id,
            subject_type="spec",
            file_id6=spec_id,
            set_id="compspec",
            slug="spec-review",
            verdict="APPROVE",
        )
        assert moved_spec.is_file()
        assert not staged_spec.exists()
        assert spec_src.is_file()
        assert spec_src.read_bytes() == spec_before_bytes

        run_dir = records_root / "runs" / f"run-{spec_id}"
        run_dir.mkdir(parents=True, exist_ok=True)
        spec_rel_logical = (
            ".aw/records/"
            + spec_src.resolve().relative_to(records_root.resolve()).as_posix()
        )
        item = _make_sweep_item(spec_id, spec_rel_logical, handle)

        # 1. Reconcile finds the relocated lane spec and returns ("reviewed", None)
        #    without mutating the external companion repository.
        disp, payload = runner_shared.reconcile_disposition(
            target, item, run_dir, exit_code=0, plan_repo=wt
        )
        assert disp == "reviewed", item.get("refusal")
        assert payload is None
        assert spec_src.is_file()
        assert spec_src.read_bytes() == spec_before_bytes
        assert not (records_root / "specs" / "reviewed" / moved_spec.name).exists()

        # 2. Before routing, gitignored `.aw/records/` edits and moved-from deletion
        #    block both `inventory_lane` and `teardown_review_sweep_lane`.
        inv_pre = lane_containment.inventory_lane(
            lane_root=wt,
            run_dir=run_dir,
            item=item,
            branch=handle.branch,
            repo=target,
        )
        assert not inv_pre.classified, inv_pre.as_dict()
        assert lane_containment.RETENTION_UNKNOWN_UNTRACKED in inv_pre.reason_codes
        assert (
            f".aw/records/specs/reviewed/{moved_spec.name}" in inv_pre.unknown_untracked
        )
        assert f".aw/records/reviews/{staged_review.name}" in inv_pre.unknown_untracked
        assert (
            f".aw/records/specs/to-review/{spec_src.name}" in inv_pre.unknown_untracked
        )

        td_pre = lane_containment.teardown_review_sweep_lane(
            repo=target,
            handle=handle,
            run_dir=run_dir,
            items=[item],
        )
        assert td_pre.torn_down is False
        assert lane_containment.RETENTION_UNKNOWN_UNTRACKED in td_pre.reason_codes
        assert wt.is_dir()

        # 3. Companion routing lands the relocated spec, review, and meta log and deletes
        #    the pre-move `specs/to-review/` copy from `<companion>/records/`.
        ok_r, reason_r, kind_r, sha_r, routed = (
            runner_shared.route_companion_lane_records(
                target,
                handle,
                spec_id,
                host_label="aw agy review",
                run_id=run_dir.name,
                action_kind=runner_shared.INTEGRATION_ACTION_REVIEW,
                validate_review=True,
            )
        )
        assert ok_r, reason_r
        assert kind_r == "integrated"
        assert sha_r
        assert f"specs/reviewed/{moved_spec.name}" in routed
        assert f"specs/to-review/{spec_src.name}" in routed
        assert f"reviews/{staged_review.name}" in routed
        assert (records_root / "specs" / "reviewed" / moved_spec.name).is_file()
        assert (records_root / "reviews" / staged_review.name).is_file()
        assert not spec_src.exists()

        # 4. After routing updates the baseline, `inventory_lane` classifies the lane as
        #    clean (`classified=True`) and `teardown_review_sweep_lane` removes it.
        inv_post = lane_containment.inventory_lane(
            lane_root=wt,
            run_dir=run_dir,
            item=item,
            branch=handle.branch,
            repo=target,
        )
        assert inv_post.classified, inv_post.as_dict()
        assert inv_post.unknown_untracked == ()

        td_post = lane_containment.teardown_review_sweep_lane(
            repo=target,
            handle=handle,
            run_dir=run_dir,
            items=[item],
        )
        assert td_post.torn_down is True, td_post.reason
        assert td_post.reason_codes == ()
        assert not wt.exists()


def test_companion_spec_reconcile_filesystem_scan_fallback_when_meta_stale(
    tmp_path: Path,
) -> None:
    """When staged `meta/<id6>.jsonl` still points at the pre-move path, the non-symlink
    filesystem scan inside `<lane>/.aw/records/specs/` resolves the unique relocated spec."""
    spec_id = "spc702"
    target, companion, env = _provision_companion_repos(tmp_path)
    records_root = companion / "records"

    with _patched_env(env):
        spec_src = Path(
            RecordBuilder(target).spec(
                title="Companion spec scan fallback",
                id6=spec_id,
                set="compspec",
                slug="scan-fallback",
                when="2026-12-25",
                status="to-review",
            )
        )
        _git_commit_companion(companion, env, "seed scan fallback spec")
        wt, handle = _add_lane_worktree(target, "sweep-scan", env)
        staged_spec = lane_containment.stage_companion_lane_artifact(
            wt, spec_src, records_root
        )
        # Move the file and remove the staged meta log so filesystem scan + front-matter read apply.
        _relocate_staged_spec_to_reviewed(wt, staged_spec, spec_id, update_meta=False)
        staged_meta = wt / ".aw" / "records" / "meta" / f"{spec_id}.jsonl"
        if staged_meta.exists():
            staged_meta.unlink()
        _write_staged_review(
            wt,
            subject_id=spec_id,
            subject_type="spec",
            file_id6=spec_id,
            set_id="compspec",
            slug="spec-review",
            verdict="APPROVE",
        )

        run_dir = records_root / "runs" / "run-scan"
        run_dir.mkdir(parents=True, exist_ok=True)
        spec_rel_logical = (
            ".aw/records/"
            + spec_src.resolve().relative_to(records_root.resolve()).as_posix()
        )
        item = _make_sweep_item(spec_id, spec_rel_logical, handle)

        disp, _ = runner_shared.reconcile_disposition(
            target, item, run_dir, exit_code=0, plan_repo=wt
        )
        assert disp == "reviewed", item.get("refusal")


def test_companion_spec_reconcile_negative_fail_closed_cases(tmp_path: Path) -> None:
    """Stale status, deleted staged spec, and duplicate-id6 staged specs all fail closed
    without falling back to the untouched external companion spec."""
    # Case 1: Staged spec left in `to-review` returns fail-gate with SPEC_REVIEW_REFUSAL_CODE.
    t1_dir = tmp_path / "case_stale"
    t1_dir.mkdir()
    target1, companion1, env1 = _provision_companion_repos(t1_dir)
    records1 = companion1 / "records"
    with _patched_env(env1):
        spec_id = "spc710"
        spec_src = Path(
            RecordBuilder(target1).spec(
                title="Stale status spec",
                id6=spec_id,
                set="compspec",
                slug="stale-status",
                when="2026-12-25",
                status="to-review",
            )
        )
        _git_commit_companion(companion1, env1, "seed stale spec")
        wt1, handle1 = _add_lane_worktree(target1, "sweep-stale", env1)
        lane_containment.stage_companion_lane_artifact(wt1, spec_src, records1)
        _write_staged_review(
            wt1,
            subject_id=spec_id,
            subject_type="spec",
            file_id6=spec_id,
            set_id="compspec",
            slug="spec-review",
            verdict="APPROVE",
        )
        run_dir1 = records1 / "runs" / "run-stale"
        run_dir1.mkdir(parents=True, exist_ok=True)
        item1 = _make_sweep_item(
            spec_id,
            ".aw/records/"
            + spec_src.resolve().relative_to(records1.resolve()).as_posix(),
            handle1,
        )
        disp1, _ = runner_shared.reconcile_disposition(
            target1, item1, run_dir1, exit_code=0, plan_repo=wt1
        )
        assert disp1 == "fail-gate"
        refusal1 = item1.get("refusal") or {}
        assert refusal1.get("code") == runner_shared.SPEC_REVIEW_REFUSAL_CODE
        assert "spec status still 'to-review'" in str(refusal1.get("reason"))

    # Case 2: Deleted staged spec fails closed (status=None) without reading companion file,
    # even if the external companion spec itself claims `reviewed`.
    t2_dir = tmp_path / "case_deleted"
    t2_dir.mkdir()
    target2, companion2, env2 = _provision_companion_repos(t2_dir)
    records2 = companion2 / "records"
    with _patched_env(env2):
        spec_id = "spc711"
        spec_src = Path(
            RecordBuilder(target2).spec(
                title="Deleted staged spec",
                id6=spec_id,
                set="compspec",
                slug="deleted-staged",
                when="2026-12-25",
                status="to-review",
            )
        )
        _git_commit_companion(companion2, env2, "seed deleted spec")
        wt2, handle2 = _add_lane_worktree(target2, "sweep-deleted", env2)
        staged2 = lane_containment.stage_companion_lane_artifact(
            wt2, spec_src, records2
        )
        staged2.unlink()
        _write_staged_review(
            wt2,
            subject_id=spec_id,
            subject_type="spec",
            file_id6=spec_id,
            set_id="compspec",
            slug="spec-review",
            verdict="APPROVE",
        )
        run_dir2 = records2 / "runs" / "run-deleted"
        run_dir2.mkdir(parents=True, exist_ok=True)
        item2 = _make_sweep_item(
            spec_id,
            ".aw/records/"
            + spec_src.resolve().relative_to(records2.resolve()).as_posix(),
            handle2,
        )
        disp2, _ = runner_shared.reconcile_disposition(
            target2, item2, run_dir2, exit_code=0, plan_repo=wt2
        )
        assert disp2 == "fail-gate"
        refusal2 = item2.get("refusal") or {}
        assert refusal2.get("code") == runner_shared.SPEC_REVIEW_REFUSAL_CODE
        assert "spec status still None" in str(refusal2.get("reason"))

    # Case 3: Duplicate staged specs claiming the same id6 (without a valid single meta target)
    # fail closed (status=None) rather than picking arbitrarily or reading the companion file.
    t3_dir = tmp_path / "case_dup"
    t3_dir.mkdir()
    target3, companion3, env3 = _provision_companion_repos(t3_dir)
    records3 = companion3 / "records"
    with _patched_env(env3):
        spec_id = "spc712"
        spec_src = Path(
            RecordBuilder(target3).spec(
                title="Duplicate staged spec",
                id6=spec_id,
                set="compspec",
                slug="dup-staged",
                when="2026-12-25",
                status="to-review",
            )
        )
        _git_commit_companion(companion3, env3, "seed dup spec")
        wt3, handle3 = _add_lane_worktree(target3, "sweep-dup", env3)
        staged3 = lane_containment.stage_companion_lane_artifact(
            wt3, spec_src, records3
        )
        # Remove staged meta so lookup enters the filesystem scan and create two copies claiming spec_id.
        staged_meta3 = wt3 / ".aw" / "records" / "meta" / f"{spec_id}.jsonl"
        if staged_meta3.exists():
            staged_meta3.unlink()
        reviewed_text = staged3.read_text(encoding="utf-8").replace(
            "status: to-review", "status: reviewed", 1
        )
        dup_a = wt3 / ".aw" / "records" / "specs" / "reviewed" / staged3.name
        dup_b = wt3 / ".aw" / "records" / "specs" / "approved" / staged3.name
        dup_a.parent.mkdir(parents=True, exist_ok=True)
        dup_b.parent.mkdir(parents=True, exist_ok=True)
        dup_a.write_text(reviewed_text, encoding="utf-8")
        dup_b.write_text(reviewed_text, encoding="utf-8")
        staged3.unlink()
        _write_staged_review(
            wt3,
            subject_id=spec_id,
            subject_type="spec",
            file_id6=spec_id,
            set_id="compspec",
            slug="spec-review",
            verdict="APPROVE",
        )
        run_dir3 = records3 / "runs" / "run-dup"
        run_dir3.mkdir(parents=True, exist_ok=True)
        item3 = _make_sweep_item(
            spec_id,
            ".aw/records/"
            + spec_src.resolve().relative_to(records3.resolve()).as_posix(),
            handle3,
        )
        disp3, _ = runner_shared.reconcile_disposition(
            target3, item3, run_dir3, exit_code=0, plan_repo=wt3
        )
        assert disp3 == "fail-gate"
        refusal3 = item3.get("refusal") or {}
        assert refusal3.get("code") == runner_shared.SPEC_REVIEW_REFUSAL_CODE
        assert "spec status still None" in str(refusal3.get("reason"))


def test_sweep_teardown_refuses_when_item_preserves_sweep_lane_and_retire_records_event(
    tmp_path: Path,
) -> None:
    """A participating item preserved on the sweep lane itself (`review-turn-failed`) blocks
    `teardown_review_sweep_lane` and causes `retire_review_sweep_lane` to record preservation
    even when the worktree has zero dirty or unintegrated files."""
    target, companion, env = _provision_companion_repos(tmp_path)
    records_root = companion / "records"

    with _patched_env(env):
        wt, handle = _add_lane_worktree(target, "review-sweep-01", env)
        run_dir = records_root / "runs" / "run-sweep-preserve"
        run_dir.mkdir(parents=True, exist_ok=True)
        item = _make_sweep_item(
            "spc720", ".aw/records/specs/to-review/a.spec.md", handle
        )
        item["status"] = "fail-gate"
        lane_containment.record_lane_preserved(
            run_dir=run_dir,
            item=item,
            handle=handle,
            reason="review turn failed; preserving worktree for inspection",
            reason_codes=["review-turn-failed"],
        )

        # Confirm the worktree itself has zero dirty/unknown files.
        inv = lane_containment.inventory_lane(
            lane_root=wt,
            run_dir=run_dir,
            item=item,
            branch=handle.branch,
            repo=target,
        )
        assert inv.classified is True, inv.as_dict()

        # Direct teardown gate must refuse because `item` preserved `handle` itself.
        decision = lane_containment.teardown_review_sweep_lane(
            repo=target,
            handle=handle,
            run_dir=run_dir,
            items=[item],
        )
        assert decision.torn_down is False
        assert "review-turn-failed" in decision.reason_codes
        assert "review-turn-failed" in decision.reason
        assert decision.inventory.item_retention_reasons == ("review-turn-failed",)
        assert "spc720" in (decision.inventory.item_retention_detail or "")
        assert wt.is_dir()

        # Coordinator retirement helper must record `retired=False`, preserve worktree, and emit event.
        state: dict[str, Any] = {
            "run_id": run_dir.name,
            "queue": [item],
            runner_shared.REVIEW_SWEEP_LANE_KEY: {
                "lane_id": handle.lane_id,
                "branch": handle.branch,
                "worktree": str(handle.path),
                "base_commit": handle.base_commit,
                "disposition": handle.disposition,
                "retired": False,
            },
        }
        saved_states: list[dict[str, Any]] = []
        rec = runner_shared.retire_review_sweep_lane(
            target,
            run_dir,
            state,
            save_state=lambda _rd, st: saved_states.append(dict(st)),
        )
        assert rec is not None
        assert rec["retired"] is False
        assert rec["preserved_worktree"] == str(wt)
        assert "review-turn-failed" in rec["retire_reason_codes"]
        assert wt.is_dir()

        events = [
            json.loads(line)
            for line in (run_dir / "events.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        ]
        sweep_events = [
            e for e in events if e.get("event") == "review-sweep-lane-preserved"
        ]
        assert len(sweep_events) == 1
        assert "review-turn-failed" in sweep_events[0]["reason_codes"]


def test_sweep_teardown_clean_parked_off_review_vs_unintegrated_companion_edits(
    tmp_path: Path,
) -> None:
    """An item parked off onto `aw/parked/<run_id>/<id6>` does not block clean sweep teardown,
    but unintegrated companion edits still on disk under `.aw/records/` still refuse teardown."""
    # Part A: Parked off onto aw/parked/... with a clean reset sweep lane -> tears down.
    dir_clean = tmp_path / "parked_clean"
    dir_clean.mkdir()
    target_a, companion_a, env_a = _provision_companion_repos(dir_clean)
    records_a = companion_a / "records"
    with _patched_env(env_a):
        wt_a, handle_a = _add_lane_worktree(target_a, "review-sweep-parked-a", env_a)
        run_dir_a = records_a / "runs" / "run-parked-a"
        run_dir_a.mkdir(parents=True, exist_ok=True)
        item_a = _make_sweep_item(
            "spc730", ".aw/records/specs/to-review/a.spec.md", handle_a
        )
        parked_branch = f"aw/parked/{run_dir_a.name}/spc730"
        item_a["preserved_worktree"] = str(wt_a)
        item_a["preserved_branch"] = parked_branch
        item_a["preserved_lane_id"] = "parked-spc730"
        item_a["preserved_retention_reasons"] = [
            runner_shared.RETENTION_REVIEW_INTEGRATION_REFUSED
        ]
        item_a["review_parked_off_sweep_lane"] = parked_branch

        decision_a = lane_containment.teardown_review_sweep_lane(
            repo=target_a,
            handle=handle_a,
            run_dir=run_dir_a,
            items=[item_a],
        )
        assert decision_a.torn_down is True, decision_a.reason
        assert decision_a.reason_codes == ()
        assert not wt_a.exists()

    # Part B: Parked off onto aw/parked/... BUT unintegrated companion edits remain under `.aw/records/`
    # -> still refuses teardown with RETENTION_UNKNOWN_UNTRACKED.
    dir_dirty = tmp_path / "parked_dirty"
    dir_dirty.mkdir()
    target_b, companion_b, env_b = _provision_companion_repos(dir_dirty)
    records_b = companion_b / "records"
    with _patched_env(env_b):
        spec_src = Path(
            RecordBuilder(target_b).spec(
                title="Parked dirty companion spec",
                id6="spc731",
                set="compspec",
                slug="parked-dirty",
                when="2026-12-25",
                status="to-review",
            )
        )
        _git_commit_companion(companion_b, env_b, "seed parked dirty spec")
        wt_b, handle_b = _add_lane_worktree(target_b, "review-sweep-parked-b", env_b)
        staged_b = lane_containment.stage_companion_lane_artifact(
            wt_b, spec_src, records_b
        )
        staged_b.write_text(
            staged_b.read_text(encoding="utf-8") + "\n<!-- unintegrated edit -->\n",
            encoding="utf-8",
        )
        run_dir_b = records_b / "runs" / "run-parked-b"
        run_dir_b.mkdir(parents=True, exist_ok=True)
        item_b = _make_sweep_item(
            "spc731",
            ".aw/records/"
            + spec_src.resolve().relative_to(records_b.resolve()).as_posix(),
            handle_b,
        )
        parked_branch_b = f"aw/parked/{run_dir_b.name}/spc731"
        item_b["preserved_worktree"] = str(wt_b)
        item_b["preserved_branch"] = parked_branch_b
        item_b["preserved_lane_id"] = "parked-spc731"
        item_b["preserved_retention_reasons"] = [
            runner_shared.RETENTION_REVIEW_INTEGRATION_REFUSED
        ]
        item_b["review_parked_off_sweep_lane"] = parked_branch_b

        decision_b = lane_containment.teardown_review_sweep_lane(
            repo=target_b,
            handle=handle_b,
            run_dir=run_dir_b,
            items=[item_b],
        )
        assert decision_b.torn_down is False
        assert lane_containment.RETENTION_UNKNOWN_UNTRACKED in decision_b.reason_codes
        assert (
            runner_shared.RETENTION_REVIEW_INTEGRATION_REFUSED
            not in decision_b.reason_codes
        )
        assert wt_b.is_dir()


def test_companion_baseline_deletion_symlink_and_corrupt_baseline_fail_closed(
    tmp_path: Path,
) -> None:
    """Deleting a staged companion file, symlinking `.aw/records`, or corrupting the
    baseline manifest all fail closed under gitignored `/records/`."""
    # Case 1: Deleting a staged companion file without writing a replacement -> unknown_untracked.
    d1 = tmp_path / "case_del"
    d1.mkdir()
    target1, companion1, env1 = _provision_companion_repos(d1)
    records1 = companion1 / "records"
    with _patched_env(env1):
        spec_src = Path(
            RecordBuilder(target1).spec(
                title="Deleted baseline spec",
                id6="spc740",
                set="compspec",
                slug="deleted-baseline",
                when="2026-12-25",
                status="to-review",
            )
        )
        _git_commit_companion(companion1, env1, "seed deleted baseline spec")
        wt1, handle1 = _add_lane_worktree(target1, "sweep-del-base", env1)
        staged1 = lane_containment.stage_companion_lane_artifact(
            wt1, spec_src, records1
        )
        staged1.unlink()
        run_dir1 = records1 / "runs" / "run-del-base"
        run_dir1.mkdir(parents=True, exist_ok=True)
        item1 = _make_sweep_item(
            "spc740",
            ".aw/records/"
            + spec_src.resolve().relative_to(records1.resolve()).as_posix(),
            handle1,
        )
        expected_rel = f".aw/records/specs/to-review/{spec_src.name}"

        inv1 = lane_containment.inventory_lane(
            lane_root=wt1,
            run_dir=run_dir1,
            item=item1,
            branch=handle1.branch,
            repo=target1,
        )
        assert not inv1.classified, inv1.as_dict()
        assert lane_containment.RETENTION_UNKNOWN_UNTRACKED in inv1.reason_codes
        assert expected_rel in inv1.unknown_untracked

        td1 = lane_containment.teardown_review_sweep_lane(
            repo=target1,
            handle=handle1,
            run_dir=run_dir1,
            items=[item1],
        )
        assert td1.torn_down is False
        assert lane_containment.RETENTION_UNKNOWN_UNTRACKED in td1.reason_codes
        assert wt1.is_dir()

    # Case 2: Replacing `<lane>/.aw/records` with a symlink in an external-records lane
    # even without a baseline manifest -> fails closed.
    d2 = tmp_path / "case_sym_dir"
    d2.mkdir()
    target2, companion2, env2 = _provision_companion_repos(d2)
    records2 = companion2 / "records"
    with _patched_env(env2):
        wt2, handle2 = _add_lane_worktree(target2, "sweep-sym-dir", env2)
        assert not (wt2 / lane_containment.COMPANION_STAGED_BASELINE_REL).exists()
        (wt2 / ".aw").mkdir(parents=True, exist_ok=True)
        (wt2 / ".aw" / "records").symlink_to(records2)
        run_dir2 = records2 / "runs" / "run-sym-dir"
        run_dir2.mkdir(parents=True, exist_ok=True)
        item2 = _make_sweep_item(
            "spc741", ".aw/records/specs/to-review/a.spec.md", handle2
        )

        inv2 = lane_containment.inventory_lane(
            lane_root=wt2,
            run_dir=run_dir2,
            item=item2,
            branch=handle2.branch,
            repo=target2,
        )
        assert not inv2.classified, inv2.as_dict()
        assert lane_containment.RETENTION_UNKNOWN_UNTRACKED in inv2.reason_codes
        assert ".aw/records" in inv2.unknown_untracked

        td2 = lane_containment.teardown_review_sweep_lane(
            repo=target2,
            handle=handle2,
            run_dir=run_dir2,
            items=[item2],
        )
        assert td2.torn_down is False
        assert wt2.is_dir()

    # Case 3: Corrupting `.aw/state/companion-staged-baseline.json` fails closed in both
    # `inventory_lane` and `teardown_review_sweep_lane`.
    d3 = tmp_path / "case_corrupt"
    d3.mkdir()
    target3, companion3, env3 = _provision_companion_repos(d3)
    records3 = companion3 / "records"
    with _patched_env(env3):
        spec_src = Path(
            RecordBuilder(target3).spec(
                title="Corrupt baseline spec",
                id6="spc742",
                set="compspec",
                slug="corrupt-baseline",
                when="2026-12-25",
                status="to-review",
            )
        )
        _git_commit_companion(companion3, env3, "seed corrupt baseline spec")
        wt3, handle3 = _add_lane_worktree(target3, "sweep-corrupt", env3)
        lane_containment.stage_companion_lane_artifact(wt3, spec_src, records3)
        baseline_file = wt3 / lane_containment.COMPANION_STAGED_BASELINE_REL
        baseline_file.write_text("{not valid json", encoding="utf-8")
        run_dir3 = records3 / "runs" / "run-corrupt"
        run_dir3.mkdir(parents=True, exist_ok=True)
        item3 = _make_sweep_item(
            "spc742",
            ".aw/records/"
            + spec_src.resolve().relative_to(records3.resolve()).as_posix(),
            handle3,
        )

        inv3 = lane_containment.inventory_lane(
            lane_root=wt3,
            run_dir=run_dir3,
            item=item3,
            branch=handle3.branch,
            repo=target3,
        )
        assert not inv3.classified, inv3.as_dict()
        assert lane_containment.RETENTION_UNKNOWN_UNTRACKED in inv3.reason_codes
        assert lane_containment.COMPANION_STAGED_BASELINE_REL in inv3.unknown_untracked

        td3 = lane_containment.teardown_review_sweep_lane(
            repo=target3,
            handle=handle3,
            run_dir=run_dir3,
            items=[item3],
        )
        assert td3.torn_down is False
        assert lane_containment.RETENTION_UNKNOWN_UNTRACKED in td3.reason_codes
        assert wt3.is_dir()

        # Also reject invalid `entries` schema (e.g. traversal key or non-dict entries).
        baseline_file.write_text(
            json.dumps({"schema_version": 1, "entries": {"../escape.md": "abc"}}),
            encoding="utf-8",
        )
        inv3_bad = lane_containment.inventory_lane(
            lane_root=wt3,
            run_dir=run_dir3,
            item=item3,
            branch=handle3.branch,
            repo=target3,
        )
        assert not inv3_bad.classified, inv3_bad.as_dict()
        assert lane_containment.RETENTION_UNKNOWN_UNTRACKED in inv3_bad.reason_codes
