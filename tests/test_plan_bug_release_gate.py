"""Behavioral tests for plan-side bug release-gate checks and Part 1 quick-pipeline retention.

Covers plan `29mem-vag24` (Set `qpipe`, Order 03) and spec `96kuv-bif43` (`R-04`, `R-05`, `R-10`,
`R-11`, `AC-04`, `AC-08`):
1. `check.live-plan-bug-ungated` registration in `check_engine.RULE_REGISTRY` (`error` severity,
   `ASSURANCE_REPOSITORY`, `DET_DETERMINISTIC`, `"I-07"`) and `RELEASE_GATE_RULES`.
2. `check_live_plan_bug_gate`, `check_release_gates`, and `aw check release-gates` across pending
   ungated bug plans (quick and standard), gated pending bug plans, validly exempted vs malformed
   exempt pending bug plans, executed/retired/reusable bug plans, non-bug pending plans, custom
   `release_gate_work_kinds`, and `MetadataSchemaError` propagation.
3. Part 1 end-to-end standard-path preservation on a plan created with `aw ipd quick`: a gate
   review with `review_depth: standard` leaves the plan at `reviewed` awaiting normal approval,
   preserves `review_depth`, workflow history events, review record, and `E-*`/`V-*` checklists
   untouched, and surfaces the plan directly in `aw attention` with no backlog item.
"""

from __future__ import annotations

import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, List, Optional, Sequence
from unittest import mock

import pytest

from agent_workflows import artifact_core as _core
from agent_workflows import artifact_meta as _meta
from agent_workflows import check_engine, cli, quick_pipeline
from agent_workflows.migrations import chain as _chain
from agent_workflows.migrations.chain import MetadataSchemaError
from tests.record_builder import RecordBuilder


# --------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------


def _repo(
    tmp_path: Path,
    *,
    with_planned_release: bool = True,
    release_gate_work_kinds: Optional[Sequence[str]] = None,
) -> Path:
    """Create a schema-2 fixture repository with no backlog items."""
    root = (tmp_path / "repo").resolve()
    root.mkdir(parents=True)
    _chain.write_metadata_schema(root, 2)
    for rel in (
        ".aw/records/releases",
        ".aw/records/plans/pending",
        ".aw/records/plans/executed",
        ".aw/records/plans/superseded",
        ".aw/records/plans/not-executed",
        ".aw/records/plans/reusable",
    ):
        (root / rel).mkdir(parents=True, exist_ok=True)
    if release_gate_work_kinds is not None:
        cfg_path = root / ".aw" / "config" / "project.json"
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        data["release_gate_work_kinds"] = {"kinds": list(release_gate_work_kinds)}
        cfg_path.write_text(json.dumps(data), encoding="utf-8")
    if with_planned_release:
        RecordBuilder(root).release(id6="rl1001", version="1.0.0", status="planned")
    return root


def _run(argv: List[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            rc = cli.main(argv)
        except SystemExit as exc:
            rc = exc.code if isinstance(exc.code, int) else 2
    return rc, out.getvalue(), err.getvalue()


def _create_plan(
    root: Path,
    *,
    id6: str,
    status: str = "to-review",
    disposition: str = "pending",
    work_kind: str = "bug",
    blocks_release: Optional[str] = None,
    pipeline: Optional[str] = None,
    order: int = 1,
    set_name: str = "bgtest",
) -> Path:
    extra: dict[str, Any] = {}
    if pipeline is not None:
        extra["pipeline"] = pipeline
    return Path(
        RecordBuilder(root).plan(
            id6=id6,
            status=status,
            disposition=disposition,
            set=set_name,
            order=order,
            priority="medium",
            work_kind=work_kind,
            blocks_release=blocks_release,
            scope_paths=["agent_workflows/cli.py"],
            **extra,
        )
    )


# --------------------------------------------------------------------------------------
# Rule registration and MetadataSchemaError propagation (V-01)
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_bug_gate_rule_registered_in_registry_and_release_gate_family() -> None:
    """check.live-plan-bug-ungated is registered as a deterministic I-07 error rule."""
    rule_id = "check.live-plan-bug-ungated"
    spec = check_engine.rule_spec(rule_id)
    assert spec is not check_engine._DEFAULT_RULESPEC
    assert spec.severity == "error"
    assert spec.assurance == check_engine.ASSURANCE_REPOSITORY
    assert spec.determinism == check_engine.DET_DETERMINISTIC
    assert spec.invariant == "I-07"
    assert rule_id in check_engine.RULE_REGISTRY
    assert rule_id in check_engine.RELEASE_GATE_RULES


@pytest.mark.core
def test_bug_gate_metadata_schema_error_propagates_through_check_release_gates(
    tmp_path: Path,
) -> None:
    """MetadataSchemaError from check_live_plan_bug_gate propagates out of check_release_gates."""
    sentinel = "unmigrated schema-1 refusal from check_live_plan_bug_gate; run `aw migrate metadata`"
    with mock.patch.object(
        check_engine,
        "check_live_plan_bug_gate",
        side_effect=MetadataSchemaError(sentinel),
    ):
        with pytest.raises(
            MetadataSchemaError, match="run `aw migrate metadata`"
        ) as exc:
            check_engine.check_release_gates(tmp_path)
    assert str(exc.value) == sentinel


def test_bug_gate_non_schema_error_is_swallowed_by_check_release_gates(
    tmp_path: Path,
) -> None:
    """Ordinary RuntimeError from check_live_plan_bug_gate is swallowed while other checks run."""
    other_finding = _core.Drift(
        "fake/bug.backlog.md",
        "check.live-bug-ungated",
        "finding from sibling subcheck",
    )
    with (
        mock.patch.object(
            check_engine,
            "check_live_plan_bug_gate",
            side_effect=RuntimeError("transient error"),
        ),
        mock.patch.object(
            check_engine,
            "check_live_bug_gate",
            return_value=[other_finding],
        ),
    ):
        findings = check_engine.check_release_gates(tmp_path)
    assert other_finding in findings


# --------------------------------------------------------------------------------------
# Plan-side bug release-gate checks (V-01, V-02, AC-08)
# --------------------------------------------------------------------------------------


@pytest.mark.core
@pytest.mark.parametrize("pipeline", ["quick", "standard", None])
def test_bug_gate_flags_pending_ungated_bug_plan_for_quick_and_standard(
    tmp_path: Path,
    pipeline: Optional[str],
) -> None:
    """Pending ungated bug plans are flagged under check.live-plan-bug-ungated regardless of pipeline."""
    root = _repo(tmp_path)
    plan_path = _create_plan(
        root,
        id6="pg0001",
        status="to-review",
        work_kind="bug",
        blocks_release=None,
        pipeline=pipeline,
    )

    direct = check_engine.check_live_plan_bug_gate(root)
    assert len(direct) == 1
    finding = direct[0]
    assert finding.rule == "check.live-plan-bug-ungated"
    assert finding.severity == "error"
    assert Path(finding.location).resolve() == plan_path.resolve()
    assert finding.observed and "Work-Kind: bug" in finding.observed
    assert finding.required and "Blocks-Release" in finding.required
    assert finding.recovery == "aw ipd set to-review pg0001 --blocks-release next"

    gate_findings = check_engine.check_release_gates(root)
    assert any(d.rule == "check.live-plan-bug-ungated" for d in gate_findings)
    assert _core.drift_exit_code(gate_findings) == 1

    rc, out, err = _run(["check", "release-gates", "--dir", str(root), "--agent"])
    assert rc == 1, out + err
    assert "check.live-plan-bug-ungated" in out


def test_bug_gate_passes_pending_bug_plan_with_blocks_release(tmp_path: Path) -> None:
    """A pending bug plan carrying blocks_release: next passes clean."""
    root = _repo(tmp_path)
    _create_plan(
        root,
        id6="pg0002",
        status="approved",
        work_kind="bug",
        blocks_release="next",
        pipeline="quick",
    )

    assert check_engine.check_live_plan_bug_gate(root) == []
    assert check_engine.check_release_gates(root) == []

    rc, out, err = _run(["check", "release-gates", "--dir", str(root)])
    assert rc == 0, out + err


def test_bug_gate_honors_valid_typed_release_exemption_and_rejects_malformed(
    tmp_path: Path,
) -> None:
    """Valid release_exempt_kind + release_exempt_ref exempts a pending bug plan; malformed does not."""
    root = _repo(tmp_path)
    fake_path = (
        root
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / "20261221-ex01-01-ex0001-exempt.ipd.md"
    )
    valid_state = _meta.State(
        id6="ex0001",
        type="ipd",
        path="plans/pending/20261221-ex01-01-ex0001-exempt.ipd.md",
        status="to-review",
        fields={
            "id": "ex0001",
            "work_kind": "bug",
            "release_exempt_kind": "decision",
            "release_exempt_ref": "D42",
        },
        last_seq=1,
    )
    malformed_state = _meta.State(
        id6="ex0002",
        type="ipd",
        path="plans/pending/20261221-ex01-02-ex0002-bad-exempt.ipd.md",
        status="to-review",
        fields={
            "id": "ex0002",
            "work_kind": "bug",
            "release_exempt_kind": "decision",
            "release_exempt_ref": "not-a-valid-decision-ref",
        },
        last_seq=1,
    )

    with mock.patch.object(
        check_engine,
        "_meta_records_with_fields",
        return_value=[(fake_path, valid_state)],
    ):
        assert check_engine.check_live_plan_bug_gate(root) == []

    with mock.patch.object(
        check_engine,
        "_meta_records_with_fields",
        return_value=[(fake_path, malformed_state)],
    ):
        findings = check_engine.check_live_plan_bug_gate(root)
    assert [d.rule for d in findings] == ["check.live-plan-bug-ungated"]
    assert findings[0].recovery == "aw ipd set to-review ex0002 --blocks-release next"


@pytest.mark.parametrize(
    ("disposition", "status"),
    [
        ("executed", "executed"),
        ("superseded", "superseded"),
        ("not-executed", "not-executed"),
        ("reusable", "reusable"),
    ],
)
def test_bug_gate_ignores_executed_retired_and_reusable_bug_plans(
    tmp_path: Path,
    disposition: str,
    status: str,
) -> None:
    """Bug plans outside pending/ (executed, superseded, not-executed, reusable) are never flagged."""
    root = _repo(tmp_path)
    _create_plan(
        root,
        id6="pg0003",
        status=status,
        disposition=disposition,
        work_kind="bug",
        blocks_release=None,
    )

    assert check_engine.check_live_plan_bug_gate(root) == []
    assert [
        d
        for d in check_engine.check_release_gates(root)
        if d.rule == "check.live-plan-bug-ungated"
    ] == []


def test_bug_gate_ignores_non_bug_pending_plan_without_blocks_release(
    tmp_path: Path,
) -> None:
    """A pending non-bug plan without blocks_release passes clean under the default config."""
    root = _repo(tmp_path)
    _create_plan(
        root,
        id6="pg0004",
        status="draft",
        work_kind="chore",
        blocks_release=None,
        pipeline="quick",
    )

    assert check_engine.check_live_plan_bug_gate(root) == []
    assert check_engine.check_release_gates(root) == []


def test_bug_gate_honors_custom_release_gate_work_kinds(tmp_path: Path) -> None:
    """Custom release_gate_work_kinds (e.g. ['bug', 'security']) in project.json is honored."""
    root = _repo(tmp_path, release_gate_work_kinds=["bug", "security"])
    _create_plan(
        root,
        id6="pg0005",
        status="to-review",
        work_kind="security",
        blocks_release=None,
    )
    _create_plan(
        root,
        id6="pg0006",
        status="to-review",
        work_kind="chore",
        blocks_release=None,
        order=2,
    )

    findings = check_engine.check_live_plan_bug_gate(root)
    assert len(findings) == 1
    assert findings[0].rule == "check.live-plan-bug-ungated"
    assert findings[0].observed and "Work-Kind: security" in findings[0].observed
    assert findings[0].recovery == "aw ipd set to-review pg0005 --blocks-release next"

    rc, out, err = _run(["check", "release-gates", "--dir", str(root), "--agent"])
    assert rc == 1, out + err
    assert "check.live-plan-bug-ungated" in out


def test_bug_gate_honors_empty_release_gate_work_kinds_opt_out(tmp_path: Path) -> None:
    """An explicit empty release_gate_work_kinds list opts out of plan-side bug gating."""
    root = _repo(tmp_path, release_gate_work_kinds=[])
    _create_plan(
        root,
        id6="pg0007",
        status="to-review",
        work_kind="bug",
        blocks_release=None,
    )

    assert check_engine.check_live_plan_bug_gate(root) == []
    assert check_engine.check_release_gates(root) == []


def test_bug_gate_quick_bug_created_without_planned_release_flagged_once_release_added(
    tmp_path: Path,
) -> None:
    """An ungated bug plan created by aw ipd quick when no release exists is caught by aw check."""
    root = _repo(tmp_path, with_planned_release=False)
    rc, out, err = _run(
        [
            "ipd",
            "quick",
            "--dir",
            str(root),
            "--title",
            "Fix help text bug",
            "--set",
            "clihelp",
            "--work-kind",
            "bug",
            "--priority",
            "low",
            "--author",
            "test",
            "--scope",
            "agent_workflows/cli.py",
            "--apply",
        ]
    )
    assert rc == 0, out + err

    # Even before a release exists, the pending ungated bug plan is flagged by check.live-plan-bug-ungated.
    findings = check_engine.check_live_plan_bug_gate(root)
    assert [d.rule for d in findings] == ["check.live-plan-bug-ungated"]

    # Once a planned release exists and the operator sets --blocks-release next, the check is clean.
    RecordBuilder(root).release(id6="rl2001", version="2.0.0", status="planned")
    plan_file = next((root / ".aw" / "records" / "plans" / "pending").glob("*.ipd.md"))
    plan_id6 = plan_file.name.split("-")[3]
    src, sout, serr = _run(
        [
            "ipd",
            "set",
            "draft",
            plan_id6,
            "--dir",
            str(root),
            "--blocks-release",
            "next",
            "--no-commit",
        ]
    )
    assert src == 0, sout + serr
    assert check_engine.check_live_plan_bug_gate(root) == []
    assert check_engine.check_release_gates(root) == []


# --------------------------------------------------------------------------------------
# Part 1 end-to-end standard-path preservation and record retention (V-02, AC-04)
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_part1_quick_plan_standard_review_preserves_records_and_surfaces_in_attention(
    tmp_path: Path,
) -> None:
    """A quick plan reviewed at tier `standard` stays at `reviewed`, keeps all records, and shows in aw attention."""
    root = _repo(tmp_path)
    assert not (root / ".aw" / "records" / "backlog").exists()

    # 1. Author a quick plan via `aw ipd quick` with zero backlog items.
    rc, out, err = _run(
        [
            "ipd",
            "quick",
            "--dir",
            str(root),
            "--title",
            "Adjust CLI help wording",
            "--set",
            "clihelp",
            "--work-kind",
            "chore",
            "--priority",
            "low",
            "--author",
            "test",
            "--scope",
            "agent_workflows/cli.py",
            "--apply",
        ]
    )
    assert rc == 0, out + err
    plans = sorted((root / ".aw" / "records" / "plans" / "pending").glob("*.ipd.md"))
    assert len(plans) == 1
    plan_path = plans[0]
    plan_id6 = plan_path.name.split("-")[3]
    ctx = _meta.legacy_context(root)

    # 2. Move the plan to `to-review`, write a review record, log a gate review with
    # `review_depth: standard`, and transition to `reviewed`.
    rc, out, err = _run(
        [
            "ipd",
            "set",
            "to-review",
            plan_id6,
            "--dir",
            str(root),
            "--dependencies",
            "none",
            "-m",
            "Ready for review",
            "--no-commit",
        ]
    )
    assert rc == 0, out + err

    reviews_dir = root / ".aw" / "records" / "reviews"
    reviews_dir.mkdir(parents=True, exist_ok=True)
    review_path = reviews_dir / f"20261221-clihelp-01-{plan_id6}-plan-review.review.md"
    review_body = (
        "---\n"
        f"subject: {plan_id6}\n"
        "subject_type: plan\n"
        "---\n"
        f"# Plan Review: {plan_id6}\n\n"
        "## Round 1\n\n"
        "- Verdict: APPROVE\n"
        "- Readiness: go-pending-approval\n"
        "- Review-Depth: standard\n"
    )
    review_path.write_text(review_body, encoding="utf-8")

    rc, out, err = _run(
        [
            "meta",
            "log-review",
            plan_id6,
            "--dir",
            str(root),
            "--round",
            "1",
            "--kind",
            "gate",
            "--verdict",
            "APPROVE",
            "--readiness",
            "go-pending-approval",
            "--review-depth",
            "standard",
            "--reviewer",
            "test/reviewer",
        ]
    )
    assert rc == 0, out + err

    rc, out, err = _run(
        [
            "ipd",
            "set",
            "reviewed",
            plan_id6,
            "--dir",
            str(root),
            "--dependencies",
            "none",
            "-m",
            "Gate review complete (standard tier)",
            "--no-commit",
        ]
    )
    assert rc == 0, out + err

    # Snapshot state, history, plan body, and review file before running quick-pipeline code and lint.
    before_text = plan_path.read_text(encoding="utf-8")
    before_review = review_path.read_text(encoding="utf-8")
    before_state = _meta.read(plan_id6, project_context=ctx)
    before_history = _meta.history(plan_id6, project_context=ctx)

    # 3. Run quick-pipeline admission evaluation and `aw ipd lint`.
    admission = quick_pipeline.evaluate_plan_admission(
        before_text,
        state=before_state,
        excluded_paths=(),
    )
    assert admission.admitted is True

    lrc, lout, lerr = _run(["ipd", "lint", "--phase", "author", str(plan_path)])
    assert lrc == 0, lout + lerr

    # 4. Verify standard-path retention: status remains `reviewed` (awaiting normal approval),
    # never auto-set to `approved` or `auto-approved`, and every record is untouched.
    after_state = _meta.read(plan_id6, project_context=ctx)
    after_history = _meta.history(plan_id6, project_context=ctx)
    after_text = plan_path.read_text(encoding="utf-8")
    after_review = review_path.read_text(encoding="utf-8")

    assert after_state.status == "reviewed"
    assert after_state.fields.get("pipeline") == "quick"
    assert after_state.fields.get("review_depth") == "standard"
    assert after_state.fields.get("readiness") == "go-pending-approval"
    assert after_state.fields.get("approval") is None
    assert after_history == before_history
    assert any(
        ev.get("op") == "review" and ev.get("review_depth") == "standard"
        for ev in after_history
    )
    assert after_text == before_text
    assert "- [ ] E-01" in after_text
    assert "- [ ] V-01" in after_text
    assert after_review == before_review

    # 5. Verify `aw attention` surfaces the plan directly with zero backlog items.
    arc, aout, aerr = _run(["attention", "--dir", str(root), "--format", "json"])
    assert arc == 0, aout + aerr
    payload = json.loads(aout)
    assert payload.get("valid") is True
    all_items = payload.get("items") or []
    matching = [item for item in all_items if item.get("id") == plan_id6]
    assert len(matching) == 1
    assert matching[0]["tree"] == "plans"
    assert matching[0]["native_status"] == "reviewed"
    assert matching[0]["attention_class"] == "ready"
    assert not any(item.get("tree") == "backlog" for item in all_items)
