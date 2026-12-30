"""Standalone core behavioral tests for log-aware IPD schema, lint, scaffold, and sync.

IPD 29dus-fuz20 (backlog 20tij-xaq19, spec 45xew-rij49 Section 4.1, patched ipd-structure-and-linting spec
Sections 4.3-4.4). Uses stdlib, pytest, and ``agent_workflows.*`` only (no ``tests.record_builder``
or ``tests.support`` imports) so it runs cleanly on the cutover scratch tree ahead of ``85zam-nus69``.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from agent_workflows import artifact_meta as _meta
from agent_workflows import check_engine as _ce
from agent_workflows import ipd_authoring as _auth
from agent_workflows import ipd_lint as _lint
from agent_workflows import ipd_schema as _schema


pytestmark = pytest.mark.core

REPO_ROOT = Path(__file__).resolve().parents[1]
TEMPLATES_DIR = REPO_ROOT / ".aw" / "system" / "workflows" / "assess" / "templates"


def _init_temp_repo(tmp_path: Path) -> Path:
    """Create a minimal in-repo ``.aw/records/`` layout for behavioral tests."""
    (tmp_path / ".aw" / "records" / "plans" / "pending").mkdir(parents=True)
    (tmp_path / ".aw" / "records" / "plans" / "executed").mkdir(parents=True)
    (tmp_path / ".aw" / "records" / "meta").mkdir(parents=True)
    (tmp_path / ".aw" / "state").mkdir(parents=True)
    return tmp_path


def _clean_child_body(
    *,
    title: str = "Sample log plan",
    extra_before_goal: str = "",
    e_checked: bool = False,
    e_state: str = "pending",
    v_checked: bool = False,
    v_result: str = "pending",
    v_obs: str = "",
    goal_text: str = "Implement the target behavior cleanly.",
) -> str:
    e_box = "x" if e_checked else " "
    v_box = "x" if v_checked else " "
    obs_line = f"  - Observed evidence: {v_obs}" if v_obs else "  - Observed evidence:"
    return (
        f"# IPD: {title}\n\n"
        "> Write and proofread this plan per the technical writing standard.\n\n"
        f"{extra_before_goal}"
        "## Goal\n\n"
        f"{goal_text}\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "### Task group 1: core\n\n"
        f"- [{e_box}] E-01 Update target behavior in `agent_workflows/example.py`.\n"
        "  - Depends on: none\n"
        "  - Expected outcome: target behavior passes checks.\n"
        f"  - Execution state: {e_state}\n\n"
        "## Project conventions discovered (Step 0)\n\n"
        "- Follow stdlib-only conventions.\n\n"
        "## Findings\n\n"
        "None.\n\n"
        "## Proposed changes (ordered, validatable)\n\n"
        "1. E-01 updates target behavior.\n\n"
        "## Deferred / out of scope (with reason)\n\n"
        "None.\n\n"
        "## Scope check\n\n"
        "- Over-scope: none.\n"
        "- Under-scope: none.\n\n"
        "## Required tests / validation\n\n"
        "Run unit checks for `agent_workflows/example.py`.\n\n"
        "## Spec / documentation sync\n\n"
        "N/A, internal implementation only.\n\n"
        "## Open questions\n\n"
        "None open.\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        f"- [{v_box}] V-01 validates E-01\n"
        "  - Required evidence: paste test output for `agent_workflows/example.py`.\n"
        f"{obs_line}\n"
        f"  - Result: {v_result}\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n\n"
        "Execute after approval and finalize via `aw ipd finalize`.\n"
    )


def _clean_orchestrator_body(
    *,
    title: str = "Sample orchestrator",
    child_id6: str = "ch1ld1",
    extra_before_goal: str = "",
) -> str:
    return (
        f"# IPD: {title}\n\n"
        "> Write and proofread this plan per the technical writing standard.\n\n"
        f"{extra_before_goal}"
        "## Goal\n\n"
        "Coordinate the sample Set.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "### Task group 1: children\n\n"
        f"- [ ] E-01 CONFIRM {child_id6} REACHED executed\n"
        "  - Depends on: none\n"
        "  - Expected outcome: child reaches executed.\n"
        "  - Execution state: pending\n\n"
        "## Child IPDs, sequence, and dependencies\n\n"
        "| Order | Id | File | What it does | Depends on |\n"
        "|---|---|---|---|---|\n"
        f"| 01 | `{child_id6}` | `20261125-demo-01-{child_id6}-child.ipd.md` | Does the work. | none |\n\n"
        "## Completion criteria (the whole Set is done only when)\n\n"
        f"- Work is validated. Owner: {child_id6}\n\n"
        "## Cross-IPD validation\n\n"
        f"- Child `{child_id6}` runs the full check.\n\n"
        "## Deferred / out of scope (with reason)\n\n"
        "None.\n\n"
        "## Scope check\n\n"
        "- Over-scope: none.\n"
        "- Under-scope: none.\n\n"
        "## Required tests / validation\n\n"
        f"Child `{child_id6}` runs the checks.\n\n"
        "## Open questions\n\n"
        "None open.\n\n"
        "## Validation and cross-check (verify before reporting the Set complete)\n\n"
        "- [ ] V-01 validates E-01\n"
        f"  - Required evidence: paste `aw find plans {child_id6}` output.\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n\n"
        "Finalize via `aw ipd finalize`.\n"
    )


def _legacy_bullet_child(
    *,
    omit_fields: Optional[List[str]] = None,
    extra_bullets: Optional[List[str]] = None,
) -> str:
    omit = set(omit_fields or [])
    bullets = [
        ("Date", "2026-11-25"),
        ("Kind", "child"),
        ("Concern", "Legacy bullet parity check."),
        ("Scope", "Keep legacy bullet parsing intact."),
        ("Scope-Paths", "agent_workflows/example.py"),
        ("Item-Dependencies", "none"),
        ("Status", "draft"),
        ("Work-Kind", "bug"),
        ("Priority", "high"),
        ("Set", "demo"),
        ("Order", "1"),
        ("Highest E allocated", "01"),
        ("Author", "tester/model"),
        ("Id", "leg001"),
    ]
    bullet_lines = [f"- {k}: {v}" for k, v in bullets if k not in omit]
    if extra_bullets:
        bullet_lines.extend(extra_bullets)
    return (
        "# IPD: Legacy bullet plan\n\n" + "\n".join(bullet_lines) + "\n\n"
        "## Workflow history\n\n"
        "- 2026-11-25 draft (tester/model): created.\n\n"
        "## Goal\n\n"
        "Keep legacy bullet format working.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "### Task group 1: core\n\n"
        "- [ ] E-01 Verify legacy bullet parsing.\n"
        "  - Depends on: none\n"
        "  - Expected outcome: legacy plan lints cleanly.\n"
        "  - Execution state: pending\n\n"
        "## Project conventions discovered (Step 0)\n\n"
        "- Legacy format.\n\n"
        "## Findings\n\n"
        "None.\n\n"
        "## Proposed changes (ordered, validatable)\n\n"
        "1. E-01.\n\n"
        "## Deferred / out of scope (with reason)\n\n"
        "None.\n\n"
        "## Scope check\n\n"
        "- Over-scope: none.\n"
        "- Under-scope: none.\n\n"
        "## Required tests / validation\n\n"
        "Run lint check.\n\n"
        "## Spec / documentation sync\n\n"
        "N/A.\n\n"
        "## Open questions\n\n"
        "None open.\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: paste lint output.\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n\n"
        "Finalize via `aw ipd finalize`.\n"
    )


def _create_log_plan(
    repo: Path,
    *,
    id6: str,
    rel_dest: str,
    fields: Dict[str, Any],
    body: str,
) -> Path:
    ctx = _meta.legacy_context(repo)
    _meta.create(
        id6,
        "ipd",
        fields,
        body,
        destination=rel_dest,
        project_context=ctx,
        actor={"tool": "test"},
        message="created.",
    )
    return repo / ".aw" / "records" / rel_dest


# --------------------------------------------------------------------------------------
# 1. ipd_schema: H2 orders vs patched templates + log_format validate_metadata
# --------------------------------------------------------------------------------------


def test_schema_h2_orders_match_patched_templates() -> None:
    child_template = (TEMPLATES_DIR / "ipd.md").read_text(encoding="utf-8")
    orch_template = (TEMPLATES_DIR / "orchestrator-ipd.md").read_text(encoding="utf-8")

    child_titles = tuple(h.title for h in _lint.parse(child_template).h2)
    orch_titles = tuple(h.title for h in _lint.parse(orch_template).h2)

    assert _schema.H_WORKFLOW_HISTORY not in _schema.CHILD_H2_ORDER
    assert _schema.H_WORKFLOW_HISTORY not in _schema.ORCHESTRATOR_H2_ORDER
    assert _schema.CHILD_H2_ORDER[0] == _schema.H_GOAL
    assert _schema.ORCHESTRATOR_H2_ORDER[0] == _schema.H_GOAL
    assert child_titles == _schema.CHILD_H2_ORDER
    assert orch_titles == _schema.ORCHESTRATOR_H2_ORDER


def test_schema_validate_metadata_log_format_vs_legacy() -> None:
    log_fields = {
        "Date": "2026-11-25",
        "Kind": "child",
        "Status": "draft",
        "Author": "tester/model",
        "Id": "abc123",
    }
    assert (
        _schema.validate_metadata(log_fields, directory="pending", log_format=True)
        == []
    )

    # Legacy default keeps Concern and Scope required in META_REQUIRED.
    legacy_errs = _schema.validate_metadata(log_fields, directory="pending")
    missing_fields = {e.field for e in legacy_errs if "missing" in e.message}
    assert missing_fields == {"Concern", "Scope"}
    assert "Concern" in _schema.META_REQUIRED
    assert "Scope" in _schema.META_REQUIRED
    assert _schema.META_REQUIRED_LOG == ("Date", "Kind", "Status", "Author", "Id")

    # Missing a log-format required field is still rejected when log_format=True.
    incomplete = dict(log_fields)
    del incomplete["Author"]
    errs = _schema.validate_metadata(incomplete, directory="pending", log_format=True)
    assert any(e.field == "Author" and "missing" in e.message for e in errs)


# --------------------------------------------------------------------------------------
# 2. ipd_lint: checkpoints, Date resolution, gates, coverage, body sections, legacy parity
# --------------------------------------------------------------------------------------


def test_lint_file_log_format_child_author_and_pre_execution(tmp_path: Path) -> None:
    repo = _init_temp_repo(tmp_path)
    id6 = "logch1"
    rel_dest = f"plans/pending/20261125-demo-01-{id6}-sample-log-plan.ipd.md"
    plan_path = _create_log_plan(
        repo,
        id6=id6,
        rel_dest=rel_dest,
        fields={
            "status": "draft",
            "plan_role": "child",
            "set": "demo",
            "order": 1,
            "work_kind": "bug",
            "priority": "high",
            "scope_paths": "agent_workflows/example.py",
            "item_dependencies": "none",
            "author": "tester/model",
            "highest_e_allocated": "01",
        },
        body=_clean_child_body(),
    )

    # Confirm created_day and filename_date are absent on newly created post-cutover plan.
    ctx = _meta.legacy_context(repo)
    st_before = _meta.read(id6, project_context=ctx)
    assert st_before.created_day is None
    assert st_before.filename_date is None

    res_author = _lint.lint_file(plan_path, checkpoint="author")
    assert (
        res_author.disposition == _schema.DISPOSITION_CONFORMING
    ), res_author.diagnostics
    assert res_author.diagnostics == []

    # Advance to approved with review + approval events and check pre-execution gate.
    _meta.append(
        id6,
        [{"op": "transition", "from": "draft", "to": "to-review"}],
        project_context=ctx,
        actor={"tool": "test"},
    )
    _meta.append(
        id6,
        [
            {
                "op": "review",
                "review_kind": "gate",
                "verdict": "APPROVE",
                "readiness": "go-pending-approval",
                "review_depth": "standard",
                "round": 1,
                "review_ref": f"reviews/20261125-demo-01-{id6}-sample.review.md",
            },
            {"op": "transition", "from": "to-review", "to": "reviewed"},
        ],
        project_context=ctx,
        actor={"tool": "plan-review", "model": "test-model"},
    )
    _meta.append(
        id6,
        [
            {"op": "transition", "from": "reviewed", "to": "approved"},
            {"op": "set", "fields": {"approval": "2026-11-25, approved by maintainer"}},
        ],
        project_context=ctx,
        actor={"tool": "aw set"},
        by_human=True,
    )

    res_pre_exec = _lint.lint_file(plan_path, checkpoint="pre-execution")
    assert (
        res_pre_exec.disposition == _schema.DISPOSITION_CONFORMING
    ), res_pre_exec.diagnostics
    assert res_pre_exec.diagnostics == []


def test_lint_file_log_format_pre_transition_and_post_transition(
    tmp_path: Path,
) -> None:
    repo = _init_temp_repo(tmp_path)
    id6 = "logtr1"
    rel_dest = f"plans/pending/20261125-demo-01-{id6}-transition-plan.ipd.md"
    ctx = _meta.legacy_context(repo)
    plan_path = _create_log_plan(
        repo,
        id6=id6,
        rel_dest=rel_dest,
        fields={
            "status": "draft",
            "plan_role": "child",
            "set": "demo",
            "order": 1,
            "work_kind": "feature",
            "priority": "medium",
            "scope_paths": "agent_workflows/example.py",
            "item_dependencies": "none",
            "author": "tester/model",
            "highest_e_allocated": "01",
        },
        body=_clean_child_body(
            e_checked=True,
            e_state="performed",
            v_checked=True,
            v_result="pass",
            v_obs="1 passed in 0.01s",
        ),
    )
    _meta.append(
        id6,
        [{"op": "transition", "from": "draft", "to": "to-review"}],
        project_context=ctx,
        actor={"tool": "test"},
    )
    _meta.append(
        id6,
        [
            {
                "op": "review",
                "review_kind": "gate",
                "verdict": "APPROVE",
                "readiness": "go-pending-approval",
                "review_depth": "standard",
                "round": 1,
                "review_ref": f"reviews/20261125-demo-01-{id6}-transition.review.md",
            },
            {"op": "transition", "from": "to-review", "to": "reviewed"},
        ],
        project_context=ctx,
        actor={"tool": "plan-review", "model": "test-model"},
    )
    _meta.append(
        id6,
        [
            {"op": "transition", "from": "reviewed", "to": "approved"},
            {"op": "set", "fields": {"approval": "2026-11-25, approved"}},
        ],
        project_context=ctx,
        actor={"tool": "aw set"},
        by_human=True,
    )

    res_pre = _lint.lint_file(plan_path, checkpoint="pre-transition")
    assert res_pre.disposition == _schema.DISPOSITION_CONFORMING, res_pre.diagnostics

    # Transition to executed with non-generic actor + message and move to executed/.
    exec_rel = f"plans/executed/20261125-demo-01-{id6}-transition-plan.ipd.md"
    _meta.append(
        id6,
        [
            {
                "op": "transition",
                "from": "approved",
                "to": "executed",
                "path": exec_rel,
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
        actor={"tool": "aw ipd finalize", "model": "test-model"},
        message="executed and verified.",
    )
    exec_path = repo / ".aw" / "records" / exec_rel
    assert exec_path.is_file()

    res_post = _lint.lint_file(exec_path, checkpoint="post-transition")
    assert res_post.disposition == _schema.DISPOSITION_CONFORMING, res_post.diagnostics


def test_date_resolution_precedence_and_consumers() -> None:
    body = _clean_child_body(
        goal_text="See agent_workflows/example.py:12 for the unanchored citation."
    )
    mirror = "---\nid: dt0001\nstatus: draft\n---\n" + body

    # 1. created_day takes precedence over fields["date"], filename_date, path, created_at
    st_cd = _meta.State(
        id6="dt0001",
        type="ipd",
        status="draft",
        path="plans/pending/20261120-demo-01-dt0001-x.ipd.md",
        created_day="2026-10-01",
        filename_date="20261115",
        created_at="2026-11-25T12:00:00Z",
        set_id="demo",
        order_nn=1,
        fields={
            "date": "2026-10-05",
            "plan_role": "child",
            "author": "tester/model",
            "highest_e_allocated": "01",
        },
    )
    assert _lint.parse(mirror, state=st_cd).meta_fields["Date"] == "2026-10-01"

    # 2. filename YYYYMMDD prefix from state.path when created_day/date/filename_date absent
    st_path = _meta.State(
        id6="dt0001",
        type="ipd",
        status="draft",
        path="plans/pending/20261120-demo-01-dt0001-x.ipd.md",
        created_at="2026-11-25T12:00:00Z",
        set_id="demo",
        order_nn=1,
        fields={
            "plan_role": "child",
            "author": "tester/model",
            "highest_e_allocated": "01",
        },
    )
    assert _lint.parse(mirror, state=st_path).meta_fields["Date"] == "2026-11-20"
    res_cit = _lint.lint_text(mirror, checkpoint="author", state=st_path)
    assert res_cit.disposition == _schema.DISPOSITION_CONFORMING
    assert any(a.code == _lint.C_CITATION_ANCHOR for a in res_cit.advisories)

    # 3. created_at[:10] fallback when filename has no YYYYMMDD prefix
    st_created = _meta.State(
        id6="dt0001",
        type="ipd",
        status="draft",
        path="plans/pending/custom-name.ipd.md",
        created_at="2026-11-25T12:00:00Z",
        set_id="demo",
        order_nn=1,
        fields={
            "plan_role": "child",
            "author": "tester/model",
            "highest_e_allocated": "01",
        },
    )
    assert _lint.parse(mirror, state=st_created).meta_fields["Date"] == "2026-11-25"

    # 4. _m105_terminal_applies honors created_at[:10] on a terminal mismatch
    st_term = _meta.State(
        id6="dt0001",
        type="ipd",
        status="draft",
        path="plans/executed/custom-name.ipd.md",
        created_at="2026-11-25T12:00:00Z",
        fields={"plan_role": "child", "author": "tester/model"},
    )
    res_m105 = _lint.lint_text(
        mirror, checkpoint="author", directory="executed", state=st_term
    )
    assert res_m105.disposition == _schema.DISPOSITION_ERROR
    assert any(d.code == _lint.C_META_PATH for d in res_m105.diagnostics)


def test_ready_to_execute_gates_and_watermark_read_overlaid_state() -> None:
    mirror = "---\nid: gate01\nstatus: approved\n---\n" + _clean_child_body()
    # Missing Scope-Paths, Priority, Work-Kind, unresolved Item-Dependencies (via [] +
    # dependency_declaration="unresolved"), and missing highest_e_allocated.
    bad_state = _meta.State(
        id6="gate01",
        type="ipd",
        status="approved",
        created_at="2026-11-25T00:00:00Z",
        set_id="demo",
        order_nn=1,
        fields={
            "plan_role": "child",
            "author": "tester/model",
            "approval": "2026-11-25, approved",
            "readiness": "go-pending-approval",
            "item_dependencies": [],
            "dependency_declaration": "unresolved",
        },
    )
    res_bad = _lint.lint_text(
        mirror,
        checkpoint="pre-execution",
        directory="pending",
        state=bad_state,
        _history_loader=lambda: [{"op": "review", "verdict": "APPROVE"}],
    )
    codes = {d.code for d in res_bad.diagnostics}
    assert _lint.C_SCOPE_PATHS in codes
    assert _lint.C_PRIORITY in codes
    assert _lint.C_WORK_KIND in codes
    assert _schema.RULE_IPD_DEP_UNRESOLVED in codes
    assert _lint.C_WATERMARK in codes

    # Now supply valid overlaid fields including structured edge dicts & list scope_paths.
    good_state = _meta.State(
        id6="gate01",
        type="ipd",
        status="approved",
        created_at="2026-11-25T00:00:00Z",
        set_id="demo",
        order_nn=1,
        fields={
            "plan_role": "child",
            "author": "tester/model",
            "approval": "2026-11-25, approved",
            "readiness": "go-pending-approval",
            "scope_paths": ["agent_workflows/example.py", "tests/test_example.py"],
            "priority": "high",
            "work_kind": "bug",
            "item_dependencies": [
                {
                    "condition": "executed",
                    "target_type": "ipd",
                    "required_status": None,
                    "target_id6": "97mac-xac31",
                    "raw": "executed:97mac-xac31",
                }
            ],
            "dependency_declaration": "listed",
            "highest_e_allocated": "01",
        },
    )
    res_good = _lint.lint_text(
        mirror,
        checkpoint="pre-execution",
        directory="pending",
        state=good_state,
        _history_loader=lambda: [{"op": "review", "verdict": "APPROVE"}],
    )
    assert res_good.disposition == _schema.DISPOSITION_CONFORMING, res_good.diagnostics

    # Empty item_dependencies [] with dependency_declaration="none" also passes pre-execution.
    none_state = _meta.State(
        id6="gate01",
        type="ipd",
        status="approved",
        created_at="2026-11-25T00:00:00Z",
        set_id="demo",
        order_nn=1,
        fields={
            **good_state.fields,
            "item_dependencies": [],
            "dependency_declaration": "none",
        },
    )
    res_none = _lint.lint_text(
        mirror,
        checkpoint="pre-execution",
        directory="pending",
        state=none_state,
        _history_loader=lambda: [{"op": "review", "verdict": "APPROVE"}],
    )
    assert res_none.disposition == _schema.DISPOSITION_CONFORMING, res_none.diagnostics

    # Incompatible status at pre-execution triggers IPD-S404 from State.
    draft_state = _meta.State(
        id6="gate01",
        type="ipd",
        status="draft",
        created_at="2026-11-25T00:00:00Z",
        set_id="demo",
        order_nn=1,
        fields={
            "plan_role": "child",
            "author": "tester/model",
            "scope_paths": ["agent_workflows/example.py"],
            "priority": "high",
            "work_kind": "bug",
            "item_dependencies": [],
            "dependency_declaration": "none",
            "highest_e_allocated": "01",
        },
    )
    res_s404 = _lint.lint_text(
        "---\nid: gate01\nstatus: draft\n---\n" + _clean_child_body(),
        checkpoint="pre-execution",
        directory="pending",
        state=draft_state,
    )
    assert any(d.code == _lint.C_CHECKPOINT for d in res_s404.diagnostics)


def test_optional_concern_scope_sections_and_post_cutover_coverage(
    tmp_path: Path,
) -> None:
    repo = _init_temp_repo(tmp_path)
    orch_id = "orch01"
    child_id = "ch1ld1"
    # Create the referenced child so orchestrator readiness resolves cleanly.
    _create_log_plan(
        repo,
        id6=child_id,
        rel_dest=f"plans/pending/20261125-demo-01-{child_id}-child.ipd.md",
        fields={
            "status": "draft",
            "plan_role": "child",
            "set": "demo",
            "order": 1,
            "work_kind": "feature",
            "priority": "medium",
            "scope_paths": "agent_workflows/example.py",
            "item_dependencies": "none",
            "author": "tester/model",
            "highest_e_allocated": "01",
        },
        body=_clean_child_body(title="Child"),
    )
    extra_sections = (
        "## Concern\n\n"
        "Migrated concern prose lives in a body section.\n\n"
        "## Scope\n\n"
        "Migrated scope prose lives in a body section.\n\n"
    )
    orch_path = _create_log_plan(
        repo,
        id6=orch_id,
        rel_dest=f"plans/pending/20261125-demo-00-{orch_id}-orchestrator.ipd.md",
        fields={
            "status": "draft",
            "plan_role": "orchestrator",
            "set": "demo",
            "order": 0,
            "work_kind": "feature",
            "priority": "medium",
            "scope_paths": "agent_workflows/example.py",
            "item_dependencies": "none",
            "author": "tester/model",
            "highest_e_allocated": "01",
        },
        body=_clean_orchestrator_body(
            child_id6=child_id, extra_before_goal=extra_sections
        ),
    )

    # Append a post-cutover op: "coverage" event (no migration-only coverage_checked).
    ctx = _meta.legacy_context(repo)
    _meta.append(
        orch_id,
        [
            {
                "op": "coverage",
                "coverage": "pass",
                "coverage_fingerprint": "a1b2c3d4e5f60123",
            }
        ],
        project_context=ctx,
        actor={"tool": "aw ipd coverage", "model": "test-model"},
    )
    st = _meta.read(orch_id, project_context=ctx)
    assert st.fields.get("coverage_checked") is None

    doc = _lint.parse(orch_path.read_text(encoding="utf-8"), state=st, path=orch_path)
    assert (
        doc.meta_fields["Concern"] == "Migrated concern prose lives in a body section."
    )
    assert doc.meta_fields["Scope"] == "Migrated scope prose lives in a body section."
    assert doc.meta_fields["Set"] == "demo"
    assert doc.meta_fields["Order"] == "0"

    res = _lint.lint_file(orch_path, checkpoint="author")
    assert res.disposition == _schema.DISPOSITION_CONFORMING, res.diagnostics
    assert not any(d.code == _lint.C_COVERAGE_RECORD for d in res.diagnostics)

    # Incomplete coverage record (missing coverage_fingerprint) still triggers IPD-M112.
    bad_cov_state = _meta.State(
        id6=orch_id,
        type="ipd",
        status="draft",
        created_at="2026-11-25T00:00:00Z",
        set_id="demo",
        order_nn=0,
        fields={
            "plan_role": "orchestrator",
            "author": "tester/model",
            "highest_e_allocated": "01",
            "coverage": "pass",
        },
    )
    res_bad_cov = _lint.lint_text(
        orch_path.read_text(encoding="utf-8"),
        checkpoint="author",
        state=bad_cov_state,
    )
    assert any(d.code == _lint.C_COVERAGE_RECORD for d in res_bad_cov.diagnostics)


def test_yaml_mirror_in_memory_and_fence_protection() -> None:
    # YAML mirror without external state overlays id and status, not Concern/Scope.
    mirror_only = "---\nid: yml001\nstatus: draft\n---\n" + _clean_child_body()
    res_yml = _lint.lint_text(mirror_only, checkpoint="author", directory="pending")
    missing_fields = {
        d.message.split(":", 1)[0]
        for d in res_yml.diagnostics
        if d.code == _lint.C_META_MISSING
    }
    assert "Id" not in missing_fields
    assert "Status" not in missing_fields
    assert "Concern" not in missing_fields
    assert "Scope" not in missing_fields
    assert not any(d.code == _lint.C_CHECKPOINT for d in res_yml.diagnostics)

    # Fenced bullets in a plan with no bullet block and no YAML mirror must NOT leak.
    fenced = (
        "# IPD: Fenced bullets test\n\n"
        "```markdown\n"
        "- Status: approved\n"
        "- Id: fnc001\n"
        "- Readiness: go\n"
        "```\n\n"
        "## Goal\n\n"
        "Ensure fenced bullets never leak.\n"
    )
    res_fenced = _lint.lint_text(fenced, checkpoint="author")
    fenced_doc = _lint.parse(
        fenced,
        state=_meta.read_text(fenced, record_type="ipd"),
        _state_from_read_text=True,
    )
    assert "Status" not in fenced_doc.meta_fields
    assert "Id" not in fenced_doc.meta_fields
    assert "Readiness" not in fenced_doc.meta_fields
    assert any(
        d.code == _lint.C_META_MISSING and d.message.startswith("Status:")
        for d in res_fenced.diagnostics
    )


def test_legacy_bullet_format_parity() -> None:
    legacy_ok = _legacy_bullet_child()
    res_ok = _lint.lint_text(legacy_ok, checkpoint="author", directory="pending")
    assert res_ok.disposition == _schema.DISPOSITION_CONFORMING, res_ok.diagnostics

    legacy_missing_concern = _legacy_bullet_child(omit_fields=["Concern"])
    res_miss = _lint.lint_text(
        legacy_missing_concern, checkpoint="author", directory="pending"
    )
    assert res_miss.disposition == _schema.DISPOSITION_ERROR
    assert any(
        d.code == _lint.C_META_MISSING and d.message.startswith("Concern:")
        for d in res_miss.diagnostics
    )

    # Legacy bullet plan carrying Coverage + Coverage-Fingerprint without Coverage-Checked
    # still triggers IPD-M112.
    legacy_partial_cov = _legacy_bullet_child(
        extra_bullets=[
            "- Coverage: pass",
            "- Coverage-Fingerprint: a1b2c3d4e5f6",
        ]
    )
    res_cov = _lint.lint_text(
        legacy_partial_cov, checkpoint="author", directory="pending"
    )
    assert any(
        d.code == _lint.C_COVERAGE_RECORD and "Coverage-Checked" in d.message
        for d in res_cov.diagnostics
    )


# --------------------------------------------------------------------------------------
# 3. ipd_authoring: build_skeleton, run_scaffold --apply, run_sync --apply, placeholders
# --------------------------------------------------------------------------------------


def test_build_skeleton_post_cutover_shape_child_and_orchestrator() -> None:
    child_skel = _auth.build_skeleton(
        kind="child",
        title="Child skeleton",
        author="tester/model",
        when="2026-11-25",
        set_name="demo",
        order=1,
        plan_id="skc001",
        priority="high",
        work_kind="bug",
        from_backlog="bklg01",
        blocks_release="next",
        history_date="2026-11-25",
        history_record=True,
    )
    head_before_goal = child_skel.split("## Goal", 1)[0]
    assert "- Date:" not in head_before_goal
    assert "- Kind:" not in head_before_goal
    assert "- Status:" not in head_before_goal
    assert "- Id:" not in head_before_goal
    assert "## Workflow history" not in child_skel
    child_h2 = tuple(h.title for h in _lint.parse(child_skel).h2)
    assert child_h2 == _schema.CHILD_H2_ORDER

    orch_skel = _auth.build_skeleton(
        kind="orchestrator",
        title="Orchestrator skeleton",
        author="tester/model",
        when="2026-11-25",
        set_name="demo",
        order=0,
        plan_id="sko001",
        priority="medium",
        work_kind="feature",
    )
    assert "- Date:" not in orch_skel
    assert "## Workflow history" not in orch_skel
    orch_h2 = tuple(h.title for h in _lint.parse(orch_skel).h2)
    assert orch_h2 == _schema.ORCHESTRATOR_H2_ORDER


def test_run_scaffold_apply_lint_and_sync_apply(tmp_path: Path) -> None:
    repo = _init_temp_repo(tmp_path)
    args = argparse.Namespace(
        dir=str(repo),
        kind="child",
        title="Log format scaffold test",
        set="demo",
        order=1,
        author="tester/model",
        priority="high",
        work_kind="bug",
        from_backlog=None,
        summary="Test scaffold and sync on log format",
        path=None,
        legacy_name=False,
        overwrite=False,
        apply=True,
        agent=False,
        json=False,
    )
    rc = _auth.run_scaffold(args)
    assert rc == 0

    pending_files = list(
        (repo / ".aw" / "records" / "plans" / "pending").glob("*.ipd.md")
    )
    assert len(pending_files) == 1
    plan_path = pending_files[0]
    written_text = plan_path.read_text(encoding="utf-8")

    # Verify post-cutover shape: YAML mirror, aw-managed banner, H1, writing pointer, ## Goal.
    lines = written_text.splitlines()
    assert lines[0] == "---"
    assert lines[1].startswith("id: ")
    plan_id = lines[1].split(": ", 1)[1].strip()
    assert lines[2] == "status: draft"
    assert lines[3] == "---"
    assert lines[4].startswith("<!-- aw-managed: metadata lives in .aw/records/meta/")
    assert lines[5] == "# IPD: Log format scaffold test"
    assert "- Date:" not in written_text
    assert "## Workflow history" not in written_text
    assert "## Goal" in written_text

    log_path = repo / ".aw" / "records" / "meta" / f"{plan_id}.jsonl"
    assert log_path.is_file()

    # Freshly scaffolded plan lints conforming at author checkpoint.
    lint_res = _lint.lint_file(plan_path, checkpoint="author")
    assert lint_res.disposition == _schema.DISPOSITION_CONFORMING, lint_res.diagnostics

    # Add an E-NEW leaf and run sync --apply; verify E-02/V-02 and highest_e_allocated bump.
    with_new_leaf = written_text.replace(
        "  - Execution state: pending\n",
        "  - Execution state: pending\n\n"
        "- [ ] E-NEW Second observable step.\n"
        "  - Depends on: E-01\n"
        "  - Expected outcome: second step succeeds.\n"
        "  - Execution state: pending\n",
        1,
    )
    plan_path.write_text(with_new_leaf, encoding="utf-8")

    sync_args = argparse.Namespace(
        path=[str(plan_path)],
        all=False,
        dir=str(repo),
        apply=True,
        agent=False,
        json=False,
    )
    sync_rc = _auth.run_sync(sync_args)
    assert sync_rc == 0

    synced_text = plan_path.read_text(encoding="utf-8")
    assert "- [ ] E-02 Second observable step." in synced_text
    assert "- [ ] V-02 validates E-02" in synced_text

    ctx = _meta.legacy_context(repo)
    st_after = _meta.read(plan_id, project_context=ctx)
    assert st_after.fields.get("highest_e_allocated") == "02"
    log_events = [
        json.loads(ln)
        for ln in log_path.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    assert any(
        ev.get("op") == "set"
        and (ev.get("fields") or {}).get("highest_e_allocated") == "02"
        for ev in log_events
    )

    # Synced plan still lints conforming at author.
    lint_after_sync = _lint.lint_file(plan_path, checkpoint="author")
    assert (
        lint_after_sync.disposition == _schema.DISPOSITION_CONFORMING
    ), lint_after_sync.diagnostics

    # Transition to approved in the log and verify sync refuses on approved log-format plan.
    _meta.append(
        plan_id,
        [{"op": "transition", "from": "draft", "to": "to-review"}],
        project_context=ctx,
        actor={"tool": "test"},
    )
    _meta.append(
        plan_id,
        [
            {
                "op": "review",
                "review_kind": "gate",
                "verdict": "APPROVE",
                "readiness": "go-pending-approval",
                "review_depth": "standard",
                "round": 1,
                "review_ref": f"reviews/20261125-demo-01-{plan_id}-sample.review.md",
            },
            {"op": "transition", "from": "to-review", "to": "reviewed"},
        ],
        project_context=ctx,
        actor={"tool": "plan-review", "model": "test-model"},
    )
    _meta.append(
        plan_id,
        [
            {"op": "transition", "from": "reviewed", "to": "approved"},
            {"op": "set", "fields": {"approval": "2026-11-25, approved"}},
        ],
        project_context=ctx,
        actor={"tool": "aw set"},
        by_human=True,
    )
    refused_rc = _auth.run_sync(sync_args)
    assert refused_rc == 1


def test_authoring_placeholders_resolved_body_state_and_advisories(
    tmp_path: Path,
) -> None:
    clean_body = _clean_child_body(
        goal_text="Document ordinary prose mentioning TODO. without triggering false positives."
    )
    assert _auth.authoring_placeholders_resolved(clean_body) is True

    # Anchored body placeholder still returns False.
    stub_body = _clean_child_body(
        goal_text="TODO: one or two sentences on what this plan achieves and why."
    )
    assert _auth.authoring_placeholders_resolved(stub_body) is False

    # Log-field placeholders checked when state is passed.
    base_fields = {
        "plan_role": "child",
        "author": "tester/model",
        "highest_e_allocated": "01",
        "scope_paths": "agent_workflows/example.py",
        "item_dependencies": "none",
        "priority": "high",
        "work_kind": "bug",
    }
    resolved_state = _meta.State(
        id6="plh001", type="ipd", status="draft", fields=dict(base_fields)
    )
    assert (
        _auth.authoring_placeholders_resolved(clean_body, state=resolved_state) is True
    )

    for key, bad_val in (
        ("scope_paths", "TODO (comma-separated repo-relative paths or pathspecs)"),
        ("scope_paths", ["TODO: list paths"]),
        ("item_dependencies", "unresolved"),
        ("priority", "unresolved"),
        ("work_kind", "unresolved"),
    ):
        fields = dict(base_fields)
        fields[key] = bad_val
        st = _meta.State(id6="plh001", type="ipd", status="draft", fields=fields)
        assert _auth.authoring_placeholders_resolved(clean_body, state=st) is False

    # Empty list item_dependencies with dependency_declaration="unresolved" is unresolved.
    st_decl_unres = _meta.State(
        id6="plh001",
        type="ipd",
        status="draft",
        fields={
            **base_fields,
            "item_dependencies": [],
            "dependency_declaration": "unresolved",
        },
    )
    assert (
        _auth.authoring_placeholders_resolved(clean_body, state=st_decl_unres) is False
    )

    # End-to-end check: ipd_lint._draft_ready_advisory and check_engine.check_ipd_draft_ready
    # stay silent while scope_paths is a TODO placeholder and nudge once resolved.
    repo = _init_temp_repo(tmp_path)
    id6 = "drf001"
    plan_path = _create_log_plan(
        repo,
        id6=id6,
        rel_dest=f"plans/pending/20261125-demo-01-{id6}-draft-ready.ipd.md",
        fields={
            "status": "draft",
            "plan_role": "child",
            "set": "demo",
            "order": 1,
            "work_kind": "bug",
            "priority": "high",
            "scope_paths": "TODO (comma-separated repo-relative paths or pathspecs)",
            "item_dependencies": "none",
            "author": "tester/model",
            "highest_e_allocated": "01",
        },
        body=clean_body,
    )
    res_stub = _lint.lint_file(plan_path, checkpoint="author")
    assert not any(a.code == _lint.C_DRAFT_READY for a in res_stub.advisories)
    assert _ce.check_ipd_draft_ready(repo, include_untracked=True) == []

    ctx = _meta.legacy_context(repo)
    _meta.append(
        id6,
        [{"op": "set", "fields": {"scope_paths": ["agent_workflows/example.py"]}}],
        project_context=ctx,
        actor={"tool": "aw set"},
    )
    res_ready = _lint.lint_file(plan_path, checkpoint="author")
    assert any(a.code == _lint.C_DRAFT_READY for a in res_ready.advisories)
    drifts = _ce.check_ipd_draft_ready(repo, include_untracked=True)
    assert len(drifts) == 1
    assert drifts[0].rule == "check.ipd-draft-ready-to-review"
