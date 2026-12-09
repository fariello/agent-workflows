"""Behavioral regression tests for staged companion review-kind classification (IPD 91qom-pef14)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import lane_containment, review_findings, runner_shared
from tests.record_builder import RecordBuilder
from tests.test_companion_runner_integration import (
    _add_lane_worktree,
    _patched_env,
    _provision_companion_repos,
    _transition_staged_record,
    _write_sample_plan,
)

pytestmark = pytest.mark.core


def _write_staged_review(
    wt: Path,
    *,
    subject_id: str,
    subject_type: str,
    file_id6: str,
    set_id: str,
    slug: str,
    verdict: str,
) -> Path:
    """Write a conforming `.review.md` file directly into the lane worktree's staged reviews directory."""
    filename = review_findings.build_review_name(
        date="20261209",
        set_id=set_id,
        order=1,
        subject_id6=file_id6,
        slug=slug,
    )
    rev_path = wt / ".aw" / "records" / "reviews" / filename
    rev_path.parent.mkdir(parents=True, exist_ok=True)
    rev_path.write_text(
        review_findings.render_review(
            subject_id=subject_id,
            subject_type=subject_type,
            reviewed_at="2026-12-09",
            reviewer="test-reviewer",
            verdict=verdict,
            rounds=[
                review_findings.Round(
                    number=1,
                    findings=(),
                    decisions=(),
                )
            ],
        ),
        encoding="utf-8",
    )
    parsed = review_findings.parse_review_file(rev_path)
    assert not parsed.diagnostics, parsed.diagnostics
    return rev_path


def _seed_spec_review_lane(
    tmp_path: Path, *, spec_id: str
) -> tuple[Path, Path, dict[str, str], dict[str, Any]]:
    """Provision a companion spec, stage it in a lane worktree, and transition it to `reviewed`."""
    target, companion, env = _provision_companion_repos(tmp_path)
    records_root = companion / "records"
    with _patched_env(env):
        spec_src = Path(
            RecordBuilder(target).spec(
                title=f"Companion spec {spec_id}",
                id6=spec_id,
                set=spec_id,
                slug="sample-spec",
                when="2026-12-09",
                status="to-review",
            )
        )
        wt, _handle = _add_lane_worktree(target, spec_id, env)
        staged_spec = lane_containment.stage_companion_lane_artifact(
            wt, spec_src, records_root
        )
        _transition_staged_record(wt, staged_spec, spec_id, readiness=None)
        spec_rel_logical = (
            ".aw/records/"
            + spec_src.resolve().relative_to(records_root.resolve()).as_posix()
        )
        item: dict[str, Any] = {
            "position": 1,
            "id6": spec_id,
            "action": "review",
            "artifact_type": "spec",
            "configured_file": spec_rel_logical,
        }
    return target, wt, env, item


def _seed_ipd_review_lane(
    tmp_path: Path, *, plan_id: str
) -> tuple[Path, Path, Path, dict[str, str], dict[str, Any]]:
    """Provision a companion IPD, stage it in a lane worktree, and record positive review evidence."""
    target, companion, env = _provision_companion_repos(tmp_path)
    records_root = companion / "records"
    run_dir = tmp_path / f"run-{plan_id}"
    (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
    with _patched_env(env):
        plan_src = _write_sample_plan(target, id6=plan_id, slug="companion-plan")
        wt, _handle = _add_lane_worktree(target, plan_id, env)
        staged_plan = lane_containment.stage_companion_lane_artifact(
            wt, plan_src, records_root
        )
        _transition_staged_record(
            wt,
            staged_plan,
            plan_id,
            readiness="go-pending-approval",
        )
        staged_plan.write_text(
            staged_plan.read_text(encoding="utf-8") + "\n<!-- review edit -->\n",
            encoding="utf-8",
        )
        (run_dir / "outcomes" / f"01-{plan_id}.json").write_text(
            json.dumps({"questions": []}), encoding="utf-8"
        )
        plan_rel_logical = (
            ".aw/records/"
            + plan_src.resolve().relative_to(records_root.resolve()).as_posix()
        )
        item: dict[str, Any] = {
            "position": 1,
            "id6": plan_id,
            "action": "review",
            "artifact_type": "ipd",
            "configured_file": plan_rel_logical,
            "attempts": [],
        }
    return target, wt, run_dir, env, item


def test_spec_staged_refinement_review_with_baseline_fails_attestation(
    tmp_path: Path,
) -> None:
    """Scenario (a): a staged refinement review for a spec with a companion baseline fails attestation."""
    spec_id = "spc901"
    target, wt, env, item = _seed_spec_review_lane(tmp_path, spec_id=spec_id)
    run_dir = tmp_path / "run-spec-a"
    run_dir.mkdir(parents=True, exist_ok=True)

    with _patched_env(env):
        _write_staged_review(
            wt,
            subject_id=spec_id,
            subject_type="spec",
            file_id6="rf0901",
            set_id="specflow",
            slug="spec-refinement",
            verdict="REVIEWED - MATERIAL CHANGES APPLIED",
        )
        missing = runner_shared._review_attestation_missing_in_tree(
            target, wt, spec_id, "spec"
        )
        assert missing is not None
        assert "REFINEMENT" in missing

        disp, _ = runner_shared.reconcile_disposition(
            target, item, run_dir, exit_code=0, plan_repo=wt
        )
        assert disp == "fail-gate"
        refusal = item.get("refusal") or {}
        assert refusal.get("code") == runner_shared.SPEC_REVIEW_REFUSAL_CODE
        assert "REFINEMENT" in str(refusal.get("reason"))


def test_spec_staged_refinement_review_without_baseline_fails_attestation(
    tmp_path: Path,
) -> None:
    """Scenario (b): without a companion staged baseline, the fallback loop rejects a staged refinement review."""
    spec_id = "spc902"
    target, _companion, env = _provision_companion_repos(tmp_path)

    with _patched_env(env):
        wt, _handle = _add_lane_worktree(target, spec_id, env)
        assert not (wt / ".aw" / "state" / "companion-staged-baseline.json").exists()
        _write_staged_review(
            wt,
            subject_id=spec_id,
            subject_type="spec",
            file_id6="rf0902",
            set_id="specflow",
            slug="refinement",
            verdict="REVIEWED - MATERIAL CHANGES APPLIED",
        )
        base_missing = review_findings.review_attestation_missing(wt, spec_id, "spec")
        assert base_missing is not None
        assert "no review record names" in base_missing

        missing = runner_shared._review_attestation_missing_in_tree(
            target, wt, spec_id, "spec"
        )
        assert missing is not None
        assert missing == base_missing


def test_ipd_staged_refinement_review_fails_attestation(tmp_path: Path) -> None:
    """Scenario (c): a staged refinement review for an IPD fails attestation with the IPD refusal code."""
    plan_id = "pln903"
    target, wt, run_dir, env, item = _seed_ipd_review_lane(tmp_path, plan_id=plan_id)

    with _patched_env(env):
        _write_staged_review(
            wt,
            subject_id=plan_id,
            subject_type="ipd",
            file_id6="rf0903",
            set_id="specflow",
            slug="spec-refinement",
            verdict="REVIEWED - MATERIAL CHANGES APPLIED",
        )
        missing = runner_shared._review_attestation_missing_in_tree(
            target, wt, plan_id, "ipd"
        )
        assert missing is not None
        assert "REFINEMENT" in missing

        disp, _ = runner_shared.reconcile_disposition(
            target, item, run_dir, exit_code=0, plan_repo=wt
        )
        assert disp == "fail-gate"
        refusal = item.get("refusal") or {}
        assert refusal.get("code") == runner_shared.IPD_REVIEW_ATTESTATION_REFUSAL_CODE
        assert "REFINEMENT" in str(refusal.get("reason"))


def test_spec_staged_gate_review_alongside_refinement_passes_attestation(
    tmp_path: Path,
) -> None:
    """Scenario (d, spec): adding a staged gate review alongside a refinement review passes attestation."""
    spec_id = "spc904"
    target, wt, env, item = _seed_spec_review_lane(tmp_path, spec_id=spec_id)
    run_dir = tmp_path / "run-spec-d"
    run_dir.mkdir(parents=True, exist_ok=True)

    with _patched_env(env):
        _write_staged_review(
            wt,
            subject_id=spec_id,
            subject_type="spec",
            file_id6="rf0904",
            set_id="specflow",
            slug="spec-refinement",
            verdict="REVIEWED - MATERIAL CHANGES APPLIED",
        )
        assert (
            runner_shared._review_attestation_missing_in_tree(
                target, wt, spec_id, "spec"
            )
            is not None
        )

        _write_staged_review(
            wt,
            subject_id=spec_id,
            subject_type="spec",
            file_id6=spec_id,
            set_id=spec_id,
            slug="gate-review",
            verdict="APPROVE",
        )
        assert (
            runner_shared._review_attestation_missing_in_tree(
                target, wt, spec_id, "spec"
            )
            is None
        )
        item.pop("refusal", None)
        disp, _ = runner_shared.reconcile_disposition(
            target, item, run_dir, exit_code=0, plan_repo=wt
        )
        assert disp == "reviewed"
        assert item.get("refusal") is None


def test_ipd_staged_gate_review_alongside_refinement_passes_attestation(
    tmp_path: Path,
) -> None:
    """Scenario (d, IPD): adding a staged gate review alongside a refinement review passes attestation."""
    plan_id = "pln904"
    target, wt, run_dir, env, item = _seed_ipd_review_lane(tmp_path, plan_id=plan_id)

    with _patched_env(env):
        _write_staged_review(
            wt,
            subject_id=plan_id,
            subject_type="ipd",
            file_id6="rf904p",
            set_id="specflow",
            slug="spec-refinement",
            verdict="REVIEWED - MATERIAL CHANGES APPLIED",
        )
        assert (
            runner_shared._review_attestation_missing_in_tree(
                target, wt, plan_id, "ipd"
            )
            is not None
        )

        _write_staged_review(
            wt,
            subject_id=plan_id,
            subject_type="ipd",
            file_id6=plan_id,
            set_id="cmpset",
            slug="gate-review",
            verdict="APPROVE",
        )
        assert (
            runner_shared._review_attestation_missing_in_tree(
                target, wt, plan_id, "ipd"
            )
            is None
        )
        item.pop("refusal", None)
        disp, _ = runner_shared.reconcile_disposition(
            target, item, run_dir, exit_code=0, plan_repo=wt
        )
        assert disp == "reviewed"
        assert item.get("refusal") is None


def test_gate_review_under_refinement_ancestor_path_passes_attestation(
    tmp_path: Path,
) -> None:
    """Scenario (e): a staged gate review under an ancestor path containing `refinement` passes attestation."""
    spec_id = "spc905"
    parent = tmp_path / "refinement-parent-dir"
    parent.mkdir(parents=True, exist_ok=True)
    target, _companion, env = _provision_companion_repos(parent)

    with _patched_env(env):
        wt, _handle = _add_lane_worktree(target, spec_id, env)
        assert not (wt / ".aw" / "state" / "companion-staged-baseline.json").exists()
        assert "refinement" in str(wt)
        _write_staged_review(
            wt,
            subject_id=spec_id,
            subject_type="spec",
            file_id6=spec_id,
            set_id=spec_id,
            slug="gate-check",
            verdict="APPROVE",
        )
        base_missing = review_findings.review_attestation_missing(wt, spec_id, "spec")
        assert base_missing is not None
        assert "no review record names" in base_missing

        missing = runner_shared._review_attestation_missing_in_tree(
            target, wt, spec_id, "spec"
        )
        assert missing is None
