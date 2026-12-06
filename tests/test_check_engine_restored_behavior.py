"""Restored behavioral tests for check_engine keys under backlog 20nec-quw73, findings 30kar-dus97, plan 44diw-nuc34.

Guards check_plan_priority_required, _plan_disposition, and check_ipd_draft_ready in the core test tier.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from agent_workflows import check_engine as ce
from tests.record_builder import RecordBuilder

pytestmark = pytest.mark.core

_VALID_PRIORITIES = frozenset({"high", "medium", "low", "grandfathered", "unresolved"})
_VALID_WORK_KINDS = frozenset(
    {"bug", "feature", "chore", "security", "followup", "grandfathered", "unresolved"}
)

_TEST_PLAN_BODY = (
    "## Goal\n"
    "Test goal.\n\n"
    "## Detailed Implementation Checklist (TODO)\n"
    "- [ ] E-01 Test action.\n"
    "  - Depends on: none\n"
    "  - Expected outcome: done\n"
    "  - Execution state: pending\n\n"
    "## Project conventions discovered (Step 0)\n"
    "- Convention 1.\n\n"
    "## Findings\n"
    "| Id | Severity | Finding |\n"
    "|---|---|---|\n"
    "| F-1 | LOW | Test finding. |\n\n"
    "## Proposed changes (ordered, validatable)\n"
    "1. Test change.\n\n"
    "## Deferred / out of scope (with reason)\n"
    "- None.\n\n"
    "## Scope check\n"
    "- Over-scope: none.\n\n"
    "## Required tests / validation\n"
    "tests/test_foo.py\n\n"
    "## Spec / documentation sync\n"
    "None.\n\n"
    "## Open questions\n\n"
    "## Validation and cross-check (verify before reporting done)\n"
    "- [ ] V-01 validates E-01\n"
    "  - Required evidence: done\n"
    "  - Observed evidence:\n"
    "  - Result: pending\n\n"
    "## Approval and execution gate\n"
    "- Size assessment: standard\n"
    "- Cohesion rationale: not required\n"
)


def _write_test_plan(
    repo: Path,
    *,
    disposition: str = "pending",
    slug: str,
    status: str = "draft",
    priority: str | None = None,
    work_kind: str | None = None,
    plan_id: str = "tst001",
) -> Path:
    raw_fields: dict[str, str | None] = {
        "Concern": "Test concern.",
        "Scope": "Test scope.",
    }
    if priority is None:
        eff_priority = "medium"
        raw_fields["Priority"] = None
    elif priority in _VALID_PRIORITIES:
        eff_priority = priority
    else:
        eff_priority = "medium"
        raw_fields["Priority"] = priority

    if work_kind is None:
        eff_work_kind = "chore"
        raw_fields["Work-Kind"] = None
    elif work_kind in _VALID_WORK_KINDS:
        eff_work_kind = work_kind
    else:
        eff_work_kind = "chore"
        raw_fields["Work-Kind"] = work_kind

    readiness = (
        "go-pending-approval"
        if status in ("reviewed", "approved", "auto-approved")
        else None
    )
    path = RecordBuilder(repo).plan(
        title="Test Plan",
        when="2026-09-24",
        plan_role="child",
        scope_paths="agent_workflows/foo.py",
        item_dependencies="none",
        status=status,
        priority=eff_priority,
        work_kind=eff_work_kind,
        readiness=readiness,
        set="testset",
        order=1,
        slug=slug,
        disposition=disposition,
        highest_e_allocated="01",
        author="tester",
        id6=plan_id,
        history=["- 2026-09-24 draft (tester): created"],
        body=_TEST_PLAN_BODY,
        raw_fields=raw_fields,
    )
    assert isinstance(path, Path)
    return path


def test_check_plan_priority_required_reports_only_approved_plans_missing_fields() -> (
    None
):
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        _write_test_plan(repo, slug="a", status="approved", plan_id="tst001")
        _write_test_plan(
            repo,
            slug="b",
            status="approved",
            priority="high",
            work_kind="chore",
            plan_id="tst002",
        )
        _write_test_plan(repo, slug="c", status="to-review", plan_id="tst003")
        _write_test_plan(
            repo,
            slug="d",
            status="approved",
            priority="grandfathered",
            work_kind="grandfathered",
            plan_id="tst004",
        )

        res = [
            (Path(d.location).name, d.rule, d.recovery)
            for d in ce.check_plan_priority_required(repo)
        ]
        assert res == [
            (
                "20260924-testset-01-tst001-a.ipd.md",
                "check.ipd-priority-required",
                "aw ipd set tst001 --priority <low|medium|high>",
            ),
            (
                "20260924-testset-01-tst001-a.ipd.md",
                "check.ipd-work-kind-required",
                "aw ipd set tst001 --work-kind <bug|feature|chore|security|followup>",
            ),
        ]


def test_plan_disposition_is_the_first_component_under_the_plans_dir() -> None:
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        plans_dir = repo / ".aw" / "records" / "plans"
        cases = (
            ("executed/x.ipd.md", "executed"),
            ("executed/202608/x.ipd.md", "executed"),
            ("superseded/202601/x.ipd.md", "superseded"),
            ("not-executed/202608/x.ipd.md", "not-executed"),
            ("pending/202608/x.ipd.md", "pending"),
            ("z.ipd.md", None),
        )
        for rel, expected in cases:
            path = plans_dir / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("stub", encoding="utf-8")
            assert ce._plan_disposition(repo, path) == expected

        not_a_plan = repo / "not-a-plan-dir" / "other.ipd.md"
        not_a_plan.parent.mkdir(parents=True, exist_ok=True)
        not_a_plan.write_text("stub", encoding="utf-8")
        assert ce._plan_disposition(repo, not_a_plan) is None


def test_check_ipd_draft_ready_nudges_only_a_finished_pending_draft() -> None:
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        _write_test_plan(
            repo,
            slug="a",
            status="draft",
            priority="low",
            work_kind="chore",
            plan_id="tst001",
        )
        _write_test_plan(
            repo,
            slug="b",
            status="draft",
            priority="unresolved",
            work_kind="unresolved",
            plan_id="tst002",
        )
        _write_test_plan(repo, slug="c", status="to-review", plan_id="tst003")
        _write_test_plan(
            repo,
            disposition="executed",
            slug="d",
            status="draft",
            plan_id="tst004",
        )

        res = [
            (Path(d.location).name, d.rule, d.recovery)
            for d in ce.check_ipd_draft_ready(repo)
        ]
        assert res == [
            (
                "20260924-testset-01-tst001-a.ipd.md",
                "check.ipd-draft-ready-to-review",
                "aw ipd set to-review tst001",
            ),
        ]
