"""Core behavioral tests for log-aware coverage_record, readiness, runner helpers, and review-sequence evaluators (55jif-tuz28)."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import (
    artifact_meta as meta,
    coverage_record,
    orchestrator_readiness,
    plan_readiness,
    review_rereview,
    review_sequence,
    review_tier,
    runner_shared,
)

pytestmark = pytest.mark.core


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_log_repo(
    tmp_path: Path, *, name: str = "repo", with_git: bool = False
) -> Path:
    repo = tmp_path / name
    for sub in (
        ".aw/config",
        ".aw/state",
        ".aw/records/meta",
        ".aw/records/plans/pending",
        ".aw/records/plans/executed",
        ".aw/records/specs/to-review",
        ".aw/records/specs/approved",
        ".aw/records/backlog/open",
        ".aw/records/reviews",
    ):
        (repo / sub).mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps(
            {
                "metadata_schema": 2,
                "records_backend": "repository",
                "placements": {"records": "target-tracked"},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    if with_git:
        _git(repo, "init", "-b", "main")
        _git(repo, "config", "user.name", "Test User")
        _git(repo, "config", "user.email", "test@example.com")
    return repo


def _write_log(repo: Path, id6: str, events: list[dict[str, Any]]) -> Path:
    log_path = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    norm = []
    for ev in events:
        row = {"v": 1, **ev}
        if row.get("by_human") is False:
            row.pop("by_human", None)
        norm.append(row)
    log_path.write_text(
        "\n".join(json.dumps(ev, separators=(",", ":")) for ev in norm) + "\n",
        encoding="utf-8",
    )
    return log_path


def _conforming_child_body(
    slug: str = "child-plan", oq_section: str = "None open.\n"
) -> str:
    return (
        f"# IPD: {slug}\n\n"
        "## Goal\n\nImplement one bounded change.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "### Task group 1: work\n\n"
        "- [ ] E-01 Update target module.\n"
        "  - Depends on: none\n"
        "  - Expected outcome: target module updated.\n"
        "  - Execution state: pending\n\n"
        "## Project conventions discovered (Step 0)\n\n- None.\n\n"
        "## Findings\n\n- None.\n\n"
        "## Proposed changes (ordered, validatable)\n\n1. Update module.\n\n"
        "## Deferred / out of scope (with reason)\n\n- None.\n\n"
        "## Scope check\n\n- Over-scope: none.\n- Under-scope: none.\n\n"
        "## Required tests / validation\n\n- `python3 -m pytest`\n\n"
        "## Spec / documentation sync\n\n- None.\n\n"
        "## Open questions\n\n"
        f"{oq_section}\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: paste pytest output.\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n"
    )


def _orchestrator_body(
    child_id6: str,
    *,
    e01_text: str | None = None,
    extra_goal: str = "",
) -> str:
    action_line = (
        e01_text if e01_text is not None else f"CONFIRM {child_id6} REACHED executed"
    )
    return (
        "# IPD: Demo set orchestrator\n\n"
        f"## Goal\n\nCoordinate child `{child_id6}`.{extra_goal}\n\n"
        "## Child IPDs, sequence, and dependencies\n\n"
        "| Order | Id | Child | Depends on |\n"
        "|---|---|---|---|\n"
        f"| 01 | `{child_id6}` | Child work | none |\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "### Task group 1: coordinate\n\n"
        f"- [ ] E-01 {action_line}\n"
        "  - Depends on: none\n"
        f"  - Expected outcome: child `{child_id6}` executed.\n"
        "  - Execution state: pending\n\n"
        "## Project conventions discovered (Step 0)\n\n- None.\n\n"
        "## Findings\n\n- None.\n\n"
        "## Proposed changes (ordered, validatable)\n\n1. Run child.\n\n"
        "## Deferred / out of scope (with reason)\n\n- None.\n\n"
        "## Scope check\n\n- Over-scope: none.\n- Under-scope: none.\n\n"
        "## Required tests / validation\n\n- `python3 -m pytest`\n\n"
        "## Spec / documentation sync\n\n- None.\n\n"
        "## Open questions\n\nNone open.\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [ ] V-01 validates E-01\n"
        f"  - Required evidence: child `{child_id6}` executed.\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n"
    )


def _create_log_plan(
    repo: Path,
    id6: str,
    *,
    status: str = "to-review",
    bucket: str = "pending",
    slug: str = "sample-plan",
    set_id: str = "demo",
    order: int = 1,
    plan_role: str = "child",
    scope_paths: list[str] | None = None,
    item_dependencies: list[dict[str, Any]] | None = None,
    extra_fields: dict[str, Any] | None = None,
    body: str | None = None,
    extra_events: list[dict[str, Any]] | None = None,
) -> Path:
    rel = f"plans/{bucket}/20261126-{set_id}-{order:02d}-{id6}-{slug}.ipd.md"
    plan_path = repo / ".aw" / "records" / rel
    plan_path.parent.mkdir(parents=True, exist_ok=True)
    mirror = meta.render_in_file_mirror(id6, "ipd", status)
    plan_path.write_text(
        mirror + (body if body is not None else _conforming_child_body(slug)),
        encoding="utf-8",
    )
    fields: dict[str, Any] = {
        "type": "ipd",
        "status": status,
        "plan_role": plan_role,
        "set": set_id,
        "order": order,
        "priority": "medium",
        "work_kind": "bug",
        "highest_e_allocated": "01",
        "author": "test-agent",
        "scope_paths": (
            scope_paths if scope_paths is not None else [f".aw/records/{rel}"]
        ),
    }
    if item_dependencies is not None:
        fields["item_dependencies"] = item_dependencies
    else:
        fields["dependency_declaration"] = "none"
    if extra_fields:
        fields.update(extra_fields)
    events: list[dict[str, Any]] = [
        {
            "seq": 0,
            "append": 0,
            "op": "checkpoint",
            "at": "2026-11-26T10:00:00Z",
            "actor": {"tool": "test"},
            "path": rel,
            "fields": fields,
            "message": "created",
        }
    ]
    if extra_events:
        events.extend(extra_events)
    _write_log(repo, id6, events)
    return plan_path


def test_coverage_record_write_read_is_current_and_dirty_log_refusal(
    tmp_path: Path,
) -> None:
    """coverage_record commits companion log on pass/fail, derives date/model from op='coverage', and refuses dirty logs."""
    repo = _init_log_repo(tmp_path, with_git=True)
    _create_log_plan(repo, "ch1001", status="to-review", order=1, slug="child-one")
    orch_path = _create_log_plan(
        repo,
        "or1001",
        status="to-review",
        order=0,
        plan_role="orchestrator",
        slug="orch-one",
        body=_orchestrator_body("ch1001"),
    )
    _git(repo, "add", ".aw")
    _git(repo, "commit", "-m", "initial log orchestrator")

    # Pass write with commit=True commits .aw/records/meta/or1001.jsonl even though .ipd.md is unchanged
    res_pass = coverage_record.write(
        orch_path,
        coverage_record.COVERAGE_PASS,
        model="gpt-5-mini",
        tool="aw oc run",
        commit=True,
        host="oc",
        repo=repo,
    )
    assert res_pass.written is True
    assert res_pass.committed is True
    committed_files = _git(
        repo, "show", "--name-only", "--format=", "HEAD"
    ).splitlines()
    assert ".aw/records/meta/or1001.jsonl" in committed_files

    orch_text = orch_path.read_text(encoding="utf-8")
    rec = coverage_record.read(orch_text, plan_path=orch_path, repo=repo)
    assert rec.verdict == coverage_record.COVERAGE_PASS
    assert rec.fingerprint == runner_shared.probe_cache_digest(orch_text)
    assert len(rec.date) == 10 and rec.date[4] == "-"
    assert rec.model == "gpt-5-mini"
    assert coverage_record.is_current(orch_text, plan_path=orch_path, repo=repo) is True

    # Fail write with commit=True commits BOTH the plan file (with ## Coverage findings) and companion log
    res_fail = coverage_record.write(
        orch_path,
        coverage_record.COVERAGE_FAIL,
        quotes=("Run full deployment script directly.",),
        model="",
        tool="aw agy run",
        commit=True,
        host="agy",
        repo=repo,
    )
    assert res_fail.written is True
    assert res_fail.committed is True
    fail_files = _git(repo, "show", "--name-only", "--format=", "HEAD").splitlines()
    assert ".aw/records/meta/or1001.jsonl" in fail_files
    assert any(f.endswith("or1001-orch-one.ipd.md") for f in fail_files)

    fail_text = orch_path.read_text(encoding="utf-8")
    rec_fail = coverage_record.read(fail_text, plan_path=orch_path, repo=repo)
    assert rec_fail.verdict == coverage_record.COVERAGE_FAIL
    assert rec_fail.model == "by host-default"
    assert rec_fail.quotes == ("Run full deployment script directly.",)
    assert coverage_record.is_current(fail_text, plan_path=orch_path, repo=repo) is True

    # Body edit invalidates fingerprint
    edited_text = fail_text.replace(
        "Coordinate child `ch1001`.", "Coordinate child `ch1001` and run extra release."
    )
    assert (
        coverage_record.is_current(edited_text, plan_path=orch_path, repo=repo) is False
    )

    # commit=False writes without creating a commit
    head_before = _git(repo, "rev-parse", "HEAD")
    res_nocommit = coverage_record.write(
        orch_path,
        coverage_record.COVERAGE_PASS,
        model="claude-opus",
        tool="aw oc run",
        commit=False,
        repo=repo,
    )
    assert res_nocommit.written is True
    assert res_nocommit.committed is False
    assert _git(repo, "rev-parse", "HEAD") == head_before

    # Now companion log is dirty -> commit=True refuses to commit but still writes
    res_dirty = coverage_record.write(
        orch_path,
        coverage_record.COVERAGE_PASS,
        model="claude-opus",
        tool="aw oc run",
        commit=True,
        repo=repo,
    )
    assert res_dirty.written is True
    assert res_dirty.committed is False
    assert "uncommitted" in res_dirty.detail.lower()
    assert _git(repo, "rev-parse", "HEAD") == head_before

    # Migrated orchestrator carrying stale migration-only coverage_checked:
    # before re-probe read() uses coverage_checked; after a new op='coverage' write,
    # read() must prefer the newest op='coverage' event's date and model.
    mig_orch = _create_log_plan(
        repo,
        "or1002",
        status="to-review",
        order=0,
        set_id="migset",
        plan_role="orchestrator",
        slug="orch-migrated",
        body=_orchestrator_body("ch1001"),
        extra_fields={
            "coverage": "pass",
            "coverage_fingerprint": "0" * 64,
            "coverage_checked": "2026-10-01 by legacy-migrated-model",
        },
    )
    mig_text = mig_orch.read_text(encoding="utf-8")
    rec_mig_before = coverage_record.read(mig_text, plan_path=mig_orch, repo=repo)
    assert rec_mig_before.date == "2026-10-01"
    assert rec_mig_before.model == "legacy-migrated-model"
    res_mig_reprobe = coverage_record.write(
        mig_orch,
        coverage_record.COVERAGE_PASS,
        model="fresh-reprobe-model",
        tool="aw oc run",
        commit=False,
        repo=repo,
    )
    assert res_mig_reprobe.written is True
    rec_mig_after = coverage_record.read(mig_text, plan_path=mig_orch, repo=repo)
    assert rec_mig_after.model == "fresh-reprobe-model"
    assert rec_mig_after.date != "2026-10-01"
    assert len(rec_mig_after.date) == 10 and rec_mig_after.date[4] == "-"

    # Legacy inline text parity (no plan_path/repo, no log state)
    legacy_text = (
        "# IPD: Legacy orch\n\n"
        "- Id: lg1001\n"
        "- Coverage: pass\n"
        f"- Coverage-Fingerprint: {runner_shared.probe_cache_digest(_orchestrator_body('ch1001'))}\n"
        "- Coverage-Checked: 2026-10-01 by legacy-model\n\n"
        + _orchestrator_body("ch1001")
    )
    rec_leg = coverage_record.read(legacy_text)
    assert rec_leg.verdict == coverage_record.COVERAGE_PASS
    assert rec_leg.date == "2026-10-01"
    assert rec_leg.model == "legacy-model"


def test_orchestrator_readiness_and_probe_orchestrator_on_log_format(
    tmp_path: Path,
) -> None:
    """review_readiness recognizes cached log coverage, fires Condition 3 on nonconforming rows, and probe_orchestrator caches/re-probes."""
    repo = _init_log_repo(tmp_path, with_git=True)
    _create_log_plan(repo, "ch2001", status="to-review", order=1, slug="child-two")
    orch_path = _create_log_plan(
        repo,
        "or2001",
        status="to-review",
        order=0,
        plan_role="orchestrator",
        slug="orch-two",
        body=_orchestrator_body("ch2001"),
    )
    _git(repo, "add", ".aw")
    _git(repo, "commit", "-m", "init orch two")

    # Probe once via probe_orchestrator -> calls asker, writes & commits log
    calls_seen: list[str] = []

    def _asker(state: Any, excerpt: str, *, host: str, repo: Path, runner: Any = None):
        calls_seen.append(host)
        return (runner_shared.PROBE_ANSWER_NO_EXECUTIONS, "all work delegated", ())

    target = runner_shared.ProbeTarget(
        id6="or2001",
        position=0,
        setid="demo",
        path=orch_path,
        text=orch_path.read_text(encoding="utf-8"),
    )
    out1 = runner_shared.probe_orchestrator(
        {"options": {"model": "probe-m1"}},
        target,
        repo=repo,
        host="oc",
        retry_budget=0,
        asker=_asker,
        commit=True,
    )
    assert out1.cached is False
    assert out1.calls == 1
    assert out1.written is True
    assert out1.committed is True
    assert len(calls_seen) == 1

    # Second probe hits cache with 0 model calls
    target2 = runner_shared.ProbeTarget(
        id6="or2001",
        position=0,
        setid="demo",
        path=orch_path,
        text=orch_path.read_text(encoding="utf-8"),
    )
    out2 = runner_shared.probe_orchestrator(
        {"options": {"model": "probe-m1"}},
        target2,
        repo=repo,
        host="oc",
        retry_budget=0,
        asker=_asker,
        commit=True,
    )
    assert out2.cached is True
    assert out2.calls == 0
    assert "probe-m1" in out2.detail
    assert len(calls_seen) == 1

    # review_readiness recognizes cached log coverage and reports ready=True
    rr = orchestrator_readiness.review_readiness(repo, orch_path, ask=False)
    assert rr.applies is True
    assert rr.cached is True
    assert rr.calls == 0
    assert rr.ready is True
    assert rr.findings == ()

    # Nonconforming orchestrator row (work not referencing any child in ## Child IPDs) fires Condition 3 CODE_ROW_NONCONFORMING
    bad_orch = _create_log_plan(
        repo,
        "or2002",
        status="to-review",
        order=0,
        plan_role="orchestrator",
        set_id="badset",
        slug="orch-bad-row",
        body=_orchestrator_body(
            "ch2002",
            e01_text="Run standalone deployment migration directly without any child.",
        ),
    )
    _create_log_plan(
        repo, "ch2002", status="to-review", order=1, set_id="badset", slug="child-bad"
    )
    rr_bad = orchestrator_readiness.review_readiness(repo, bad_orch, ask=False)
    assert rr_bad.applies is True
    codes = {f.code for f in rr_bad.findings}
    assert orchestrator_readiness.CODE_ROW_NONCONFORMING in codes


def test_is_plan_review_approved_log_provenance_three_way_and_fallback(
    tmp_path: Path,
) -> None:
    """is_plan_review_approved enforces gate review provenance, fails closed on bad readiness, and checks events[-1] on fallback."""
    repo = _init_log_repo(tmp_path)

    # 1. Valid readiness + gate op="review" -> True
    p_ok = _create_log_plan(
        repo,
        "ap1001",
        status="reviewed",
        extra_events=[
            {
                "seq": 1,
                "append": 1,
                "op": "review",
                "at": "2026-11-26T11:00:00Z",
                "actor": {"tool": "plan-review", "model": "m1"},
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE WITH REVISIONS APPLIED",
                "readiness": "go-pending-approval",
                "message": "APPROVE WITH REVISIONS APPLIED",
            }
        ],
    )
    assert plan_readiness.is_plan_review_approved(p_ok) is True

    # 2. Readiness set only by recheck-readiness (no real gate review) -> False
    p_recheck = _create_log_plan(
        repo,
        "ap1002",
        status="reviewed",
        extra_events=[
            {
                "seq": 1,
                "append": 1,
                "op": "review",
                "at": "2026-11-26T11:00:00Z",
                "actor": {"tool": "aw ipd recheck-readiness"},
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE",
                "readiness": "go-pending-approval",
                "message": "recheck only",
            }
        ],
    )
    assert plan_readiness.is_plan_review_approved(p_recheck) is False

    # 3. Refinement review only -> False
    p_ref = _create_log_plan(
        repo,
        "ap1003",
        status="reviewed",
        extra_events=[
            {
                "seq": 1,
                "append": 1,
                "op": "review",
                "at": "2026-11-26T11:00:00Z",
                "actor": {"tool": "plan-review"},
                "round": 1,
                "review_kind": "refinement",
                "verdict": "REVIEWED - NO MATERIAL IMPROVEMENTS FOUND IN THIS ITERATION",
            }
        ],
    )
    assert plan_readiness.is_plan_review_approved(p_ref) is False

    # 4. Readiness no-go with gate review -> False
    p_nogo = _create_log_plan(
        repo,
        "ap1004",
        status="reviewed",
        extra_events=[
            {
                "seq": 1,
                "append": 1,
                "op": "review",
                "at": "2026-11-26T11:00:00Z",
                "actor": {"tool": "plan-review"},
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE",
                "readiness": "no-go",
            }
        ],
    )
    assert plan_readiness.is_plan_review_approved(p_nogo) is False

    # 5. Out-of-vocab readiness -> fails closed outright without fallback
    p_bogus = _create_log_plan(
        repo,
        "ap1005",
        status="reviewed",
        extra_fields={"readiness": "bogus-value"},
        extra_events=[
            {
                "seq": 1,
                "append": 1,
                "op": "review",
                "at": "2026-11-26T11:00:00Z",
                "actor": {"tool": "plan-review"},
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE",
            }
        ],
    )
    assert plan_readiness.is_plan_review_approved(p_bogus) is False

    # 6. Absent readiness fallback: events[-1] (ORDER BY seq ASC) is gate review APPROVE -> True
    p_fb_ok = _create_log_plan(
        repo,
        "ap1006",
        status="reviewed",
        extra_events=[
            {
                "seq": 1,
                "append": 1,
                "op": "note",
                "at": "2026-11-26T10:30:00Z",
                "actor": {"tool": "author"},
                "message": "author note",
            },
            {
                "seq": 2,
                "append": 2,
                "op": "review",
                "at": "2026-11-26T11:00:00Z",
                "actor": {"tool": "plan-review"},
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE",
            },
        ],
    )
    assert plan_readiness.is_plan_review_approved(p_fb_ok) is True

    # 7. Absent readiness fallback: newer non-review note after APPROVE -> False (events[-1] has no review provenance)
    p_fb_stale_last = _create_log_plan(
        repo,
        "ap1007",
        status="reviewed",
        extra_events=[
            {
                "seq": 1,
                "append": 1,
                "op": "review",
                "at": "2026-11-26T11:00:00Z",
                "actor": {"tool": "plan-review"},
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE",
            },
            {
                "seq": 2,
                "append": 2,
                "op": "note",
                "at": "2026-11-26T12:00:00Z",
                "actor": {"tool": "author"},
                "message": "later note",
            },
        ],
    )
    assert plan_readiness.is_plan_review_approved(p_fb_stale_last) is False

    # 8. Absent readiness fallback with unresolved blocking OQ -> False
    oq_open = "### OQ-01: Need decision\n- Blocking: yes\n- Status: open\n"
    p_fb_oq = _create_log_plan(
        repo,
        "ap1008",
        status="reviewed",
        body=_conforming_child_body("oq-plan", oq_section=oq_open),
        extra_events=[
            {
                "seq": 1,
                "append": 1,
                "op": "review",
                "at": "2026-11-26T11:00:00Z",
                "actor": {"tool": "plan-review"},
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE",
            }
        ],
    )
    assert plan_readiness.is_plan_review_approved(p_fb_oq) is False

    # 9. Legacy unlogged inline parity
    leg_path = (
        repo
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / "20261126-demo-09-lg2001-legacy.ipd.md"
    )
    leg_path.write_text(
        "# IPD: Legacy\n\n"
        "- Status: reviewed\n"
        "- Readiness: go-pending-approval\n"
        "- Id: lg2001\n\n"
        "## Workflow history\n\n"
        "- 2026-11-26 /plan-review (tester): APPROVE\n",
        encoding="utf-8",
    )
    assert plan_readiness.is_plan_review_approved(leg_path) is True


def test_review_staleness_log_only_scope_paths_and_cache_invalidation(
    tmp_path: Path,
) -> None:
    """review_staleness_index finds log-only plan-review commits, flags log-only Scope-Paths mutations, and invalidates cache on log mtime."""
    repo = _init_log_repo(tmp_path, with_git=True)
    plan_readiness.clear_review_staleness_cache(repo_root=repo)
    plan_path = _create_log_plan(
        repo,
        "st1001",
        status="to-review",
        scope_paths=["agent_workflows/a.py"],
    )
    _git(repo, "add", ".aw")
    _git(repo, "commit", "-m", "add plan st1001")

    # Simulate a log-only plan-review commit (modifies ONLY meta/st1001.jsonl, leaving .ipd.md untouched)
    log_path = repo / ".aw" / "records" / "meta" / "st1001.jsonl"
    existing_lines = log_path.read_text(encoding="utf-8").splitlines()
    existing_lines.append(
        json.dumps(
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "op": "review",
                "at": "2026-11-26T11:00:00Z",
                "actor": {"tool": "plan-review"},
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE",
                "readiness": "go-pending-approval",
            }
        )
    )
    existing_lines.append(
        json.dumps(
            {
                "v": 1,
                "seq": 2,
                "append": 1,
                "op": "transition",
                "at": "2026-11-26T11:00:00Z",
                "actor": {"tool": "plan-review"},
                "from": "to-review",
                "to": "reviewed",
            }
        )
    )
    log_path.write_text("\n".join(existing_lines) + "\n", encoding="utf-8")
    _git(repo, "add", ".aw/records/meta/st1001.jsonl")
    _git(repo, "commit", "-m", "plan-review: st1001 APPROVE")
    rev_sha = _git(repo, "rev-parse", "HEAD")

    rel_plan = plan_path.relative_to(repo).as_posix()

    # Clean right after review (primes _STALENESS_CACHE)
    idx_clean = plan_readiness.review_staleness_index(repo, [plan_path])
    assert rel_plan not in idx_clean

    # Now mutate ONLY Scope-Paths in meta/st1001.jsonl WITHOUT touching .ipd.md and WITHOUT clearing cache
    existing_lines.append(
        json.dumps(
            {
                "v": 1,
                "seq": 3,
                "append": 3,
                "op": "set",
                "at": "2026-11-26T12:00:00Z",
                "actor": {"tool": "aw set"},
                "fields": {
                    "scope_paths": ["agent_workflows/a.py", "agent_workflows/b.py"]
                },
            }
        )
    )
    log_path.write_text("\n".join(existing_lines) + "\n", encoding="utf-8")
    # Bump log mtime to guarantee distinct mtime_ns even on coarse filesystems
    st_now = log_path.stat()
    os.utime(log_path, ns=(st_now.st_atime_ns, st_now.st_mtime_ns + 1_000_000))

    idx_stale = plan_readiness.review_staleness_index(repo, [plan_path])
    assert rel_plan in idx_stale
    assert idx_stale[rel_plan].reviewed_commit == rev_sha
    assert "substantive-edit" in idx_stale[rel_plan].reasons

    # Pure review_staleness_from_texts check (3-arg unchanged, keyword args catch scope delta on identical text)
    same_text = plan_path.read_text(encoding="utf-8")
    assert (
        plan_readiness.review_staleness_from_texts(same_text, same_text, rev_sha)
        is None
    )
    st_delta = plan_readiness.review_staleness_from_texts(
        same_text,
        same_text,
        rev_sha,
        reviewed_scope_paths=["agent_workflows/a.py"],
        current_scope_paths=["agent_workflows/a.py", "agent_workflows/b.py"],
    )
    assert st_delta is not None
    assert st_delta.reasons == ("substantive-edit",)
    assert (
        plan_readiness.review_staleness_from_texts(
            same_text,
            same_text,
            rev_sha,
            reviewed_scope_paths=["grandfathered"],
            current_scope_paths=["agent_workflows/a.py"],
        )
        is None
    )


def test_hold_attended_plan_and_plan_kind_from_file_on_log_and_legacy(
    tmp_path: Path,
) -> None:
    """hold_attended_plan holds headless / marks interactive on log attended='required' plans; plan_kind_from_file reads log plan_role."""
    repo = _init_log_repo(tmp_path)
    p_att = _create_log_plan(
        repo,
        "at1001",
        status="approved",
        plan_role="child",
        extra_fields={"attended": "required"},
    )
    p_orch = _create_log_plan(
        repo,
        "or3001",
        status="approved",
        order=0,
        plan_role="orchestrator",
        body=_orchestrator_body("at1001"),
    )

    # Headless hold
    q_headless: dict[str, Any] = {
        "id6": "at1001",
        "action": "execute",
        "status": "queued",
    }
    held = runner_shared.hold_attended_plan(q_headless, p_att, interactive=False)
    assert held is True
    assert q_headless["status"] == "not-run"
    assert q_headless[runner_shared.NEEDS_INPUT_KEY] is True
    assert q_headless["refusal"]["code"] == runner_shared.ATTENDED_REQUIRED_CODE

    # Interactive mark
    q_interactive: dict[str, Any] = {
        "id6": "at1001",
        "action": "execute",
        "status": "queued",
    }
    held_int = runner_shared.hold_attended_plan(q_interactive, p_att, interactive=True)
    assert held_int is False
    assert q_interactive[runner_shared.ATTENDED_KEY] is True
    assert q_interactive["status"] == "queued"

    # Non-attended log plan is untouched
    q_normal: dict[str, Any] = {
        "id6": "or3001",
        "action": "execute",
        "status": "queued",
    }
    assert (
        runner_shared.hold_attended_plan(q_normal, p_orch, interactive=False) is False
    )
    assert q_normal["status"] == "queued"

    # plan_kind_from_file reads log plan_role without inline - Kind:
    assert runner_shared.plan_kind_from_file(p_orch) == "orchestrator"
    assert runner_shared.plan_kind_from_file(p_att) == "child"

    # Legacy inline parity
    p_leg = (
        repo
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / "20261126-demo-05-lg3001-leg.ipd.md"
    )
    p_leg.write_text(
        "# IPD: Legacy attended\n\n- Kind: orchestrator\n- Attended: required\n- Id: lg3001\n",
        encoding="utf-8",
    )
    assert runner_shared.plan_kind_from_file(p_leg) == "orchestrator"
    q_leg: dict[str, Any] = {"id6": "lg3001", "action": "execute", "status": "queued"}
    assert runner_shared.hold_attended_plan(q_leg, p_leg, interactive=False) is True


def test_review_tier_sequence_and_rereview_log_aware_and_legacy_parity(
    tmp_path: Path,
) -> None:
    """tier_facts, structural_diff, check_S5, verdict_outputs, check_S7, rereview_triggers, run_rereview_loop, and check_limit_s7 work on log-format plans."""
    repo = _init_log_repo(tmp_path)
    p_path = _create_log_plan(
        repo,
        "rv1001",
        status="to-review",
        plan_role="child",
        scope_paths=[
            "agent_workflows/x.py",
            ".aw/records/specs/approved/20261126-sp1001-01-sp1001-demo.spec.md",
        ],
        item_dependencies=[
            {
                "condition": "executed",
                "target_type": "ipd",
                "target_id6": "dep001",
                "required_status": None,
                "raw": "executed:dep001",
            }
        ],
    )
    ctx = meta.legacy_context(repo)
    with meta.ephemeral_if_uninitialized():
        st_before = meta.read("rv1001", project_context=ctx)
        hist_before = meta.history("rv1001", project_context=ctx)
    plan_text_before = p_path.read_text(encoding="utf-8")

    # 1. review_tier.tier_facts with list[str] scope_paths & TODO exclusion
    facts = review_tier.tier_facts(plan_text_before, state=st_before)
    assert facts["kind"] == "child"
    assert facts["names_spec"] is True
    assert facts["in_set"] is True
    assert facts["e_items"] == 1
    assert facts["task_groups"] == 1
    assert facts["scope_paths"] == [
        "agent_workflows/x.py",
        ".aw/records/specs/approved/20261126-sp1001-01-sp1001-demo.spec.md",
    ]
    st_todo = meta.State(
        id6="rv1001",
        type="ipd",
        status="to-review",
        fields={"plan_role": "child", "scope_paths": ["TODO: fill later"]},
    )
    assert (
        review_tier.tier_facts(plan_text_before, state=st_todo)["scope_paths"] is None
    )

    # 2. structural_diff detects log metadata change even when plan body text is identical
    st_mut = meta.State(
        id6="rv1001",
        type="ipd",
        status="to-review",
        set_id="demo",
        order_nn=1,
        fields={
            **st_before.fields,
            "scope_paths": ["agent_workflows/x.py", "agent_workflows/y.py"],
        },
    )
    refused, confirm = review_sequence.structural_diff(
        plan_text_before,
        plan_text_before,
        state_before=st_before,
        state_after=st_mut,
    )
    assert any("Scope-Paths" in r for r in refused)
    assert confirm == []

    # 3. check_S5 resolves YAML mirror id without plan_path and preserves spec-4.1a YAML review mirror
    yaml_review_unescalated = (
        "---\n"
        "subject: rv1001\n"
        "subject_type: ipd\n"
        "---\n"
        "# Review: rv1001\n\n"
        "## Round 1\n\n"
        "### Findings\n\n"
        "| Id | Severity | Scope | Area | Evidence | Finding | Remediation risk | Decision | Resolution |\n"
        "|---|---|---|---|---|---|---|---|---|\n"
        "| F-01 | high | in-scope | rubric | x.py:1 | Missing check | low | open | pending |\n"
    )
    err_s5 = review_sequence.check_S5(
        plan_text_before,
        plan_text_before,
        yaml_review_unescalated,
        "",
        repo_root=repo,
    )
    assert err_s5 is not None and "review-finding-unescalated" in err_s5

    plan_with_oq = meta.render_in_file_mirror(
        "rv1001", "ipd", "to-review"
    ) + _conforming_child_body(
        "sample-plan",
        oq_section=(
            "### OQ-01: Escalated finding\n"
            "- Blocking: yes\n"
            "- Status: open\n"
            "- Finding: F-01\n"
        ),
    )
    assert (
        review_sequence.check_S5(
            plan_text_before,
            plan_with_oq,
            yaml_review_unescalated,
            "",
            repo_root=repo,
        )
        is None
    )

    # Malformed YAML review header must fail closed (not be masked by injected legacy bullets)
    malformed_yaml_review = (
        "---\n"
        "subject: invalid!\n"
        "---\n"
        "# Review: malformed\n\n"
        "## Round 1\n\n"
        "### Findings\n\n"
        "None.\n"
    )
    err_s5_malformed = review_sequence.check_S5(
        plan_text_before,
        plan_text_before,
        malformed_yaml_review,
        "",
        repo_root=repo,
    )
    assert (
        err_s5_malformed is not None
        and "review-finding-unescalated" in err_s5_malformed
    )

    # 4. verdict_outputs, count_verdict_bearing_entries, and check_S7 with real log append + read + history (no false IPD-M107)
    assert review_sequence.verdict_outputs(
        plan_text_before, state=st_before, history=hist_before
    ) == (None, "to-review", "")
    assert (
        review_sequence.count_verdict_bearing_entries(
            plan_text_before, history=hist_before
        )
        == 0
    )

    # Append a recheck-readiness event (must NOT count as verdict-bearing) + one real gate review + transition to reviewed
    meta.append(
        "rv1001",
        [
            {
                "op": "review",
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE",
                "readiness": "go-pending-approval",
                "message": "recheck-only",
            }
        ],
        actor={"tool": "aw ipd recheck-readiness"},
        project_context=ctx,
    )
    meta.append(
        "rv1001",
        [
            {
                "op": "review",
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE WITH REVISIONS APPLIED",
                "readiness": "go-pending-approval",
                "message": "APPROVE WITH REVISIONS APPLIED",
            },
            {
                "op": "transition",
                "from": "to-review",
                "to": "reviewed",
            },
        ],
        actor={"tool": "plan-review", "model": "m1"},
        project_context=ctx,
    )
    with meta.ephemeral_if_uninitialized():
        st_after = meta.read("rv1001", project_context=ctx)
        hist_after = meta.history("rv1001", project_context=ctx)
    plan_text_after = p_path.read_text(encoding="utf-8")

    vo_after = review_sequence.verdict_outputs(
        plan_text_after, state=st_after, history=hist_after
    )
    assert vo_after[0] == "go-pending-approval"
    assert vo_after[1] == "reviewed"
    assert "APPROVE WITH REVISIONS APPLIED" in vo_after[2]
    assert (
        review_sequence.count_verdict_bearing_entries(
            plan_text_after, history=hist_after
        )
        == 1
    )

    err_s7 = review_sequence.check_S7(
        plan_text_before,
        plan_text_after,
        yaml_review_unescalated,
        "",
        state_before=st_before,
        state_after=st_after,
        history_before=hist_before,
        history_after=hist_after,
    )
    assert err_s7 is None

    # 5. rereview_triggers & run_rereview_loop detect log-only Scope-Paths edit via read_state
    trig = review_rereview.rereview_triggers(
        plan_text_before,
        plan_text_before,
        after_r_text=None,
        state_start=st_before,
        state_now=st_mut,
    )
    assert any("Scope-Paths" in r for r in trig)

    current_state_box = [
        st_mut
    ]  # log Scope-Paths changed during pass 1 while .ipd.md is unchanged
    prompts_sent: list[str] = []

    def _send(prompt: str, grp: Any = None, pno: Any = None) -> str:
        prompts_sent.append(prompt)
        return "Checked changes.\nAW-REVIEW: DONE"

    r_ctx = review_sequence.ReviewSequenceContext(
        send_prompt=_send,
        tier="standard",
        variant="single-12",
        checks_run={"P", "T", "R1", "R2", "R3", "R4", "S5", "S6"},
        plan_path=p_path,
        review_path=repo / ".aw" / "records" / "reviews",
        pass_start_text=plan_text_before,
        pass_no=1,
        baseline={},
        review_steps=[],
    )
    rr_res = review_rereview.run_rereview_loop(
        r_ctx,
        "AW-REVIEW: DONE",
        after_r_text=None,
        pass_start_state=st_before,
        read_state=lambda _p: current_state_box[0],
    )
    assert rr_res.outcome == "done"
    assert rr_res.passes == 2
    assert len(prompts_sent) >= 1
    assert any("Scope-Paths" in p for p in prompts_sent)

    # 6. check_limit_s7 reads readiness='no-go' from state_after
    st_nogo = meta.State(
        id6="rv1001",
        type="ipd",
        status="reviewed",
        fields={**st_before.fields, "readiness": "no-go"},
    )
    assert (
        review_rereview.check_limit_s7(
            plan_text_before, plan_with_oq, state_after=st_nogo
        )
        is None
    )
    assert (
        review_rereview.check_limit_s7(
            plan_text_before, plan_with_oq, state_after=st_after
        )
        is not None
    )

    # 7. Legacy inline parity when state/history omitted
    legacy_plan = (
        "# IPD: Legacy plan\n\n"
        "- Kind: child\n"
        "- Scope-Paths: a.py, specs/foo.spec.md\n"
        "- Set: legset\n"
        "- Status: reviewed\n"
        "- Readiness: no-go\n\n"
        "## Open questions\n\n"
        "### OQ-01: Blocker\n"
        "- Blocking: yes\n"
        "- Status: open\n\n"
        "## Workflow history\n\n"
        "- 2026-11-26 /plan-review (tester): APPROVE\n"
    )
    leg_facts = review_tier.tier_facts(legacy_plan)
    assert leg_facts["kind"] == "child"
    assert leg_facts["names_spec"] is True
    assert review_sequence.verdict_outputs(legacy_plan)[:2] == ("no-go", "reviewed")
    assert (
        review_rereview.check_limit_s7(
            "# IPD: Before\n\n## Open questions\n\nNone.\n", legacy_plan
        )
        is None
    )


def test_run_review_sequence_threads_log_state_end_to_end(tmp_path: Path) -> None:
    """runner_shared.run_review_sequence threads companion log state/history through tier_facts, structural_diff, S5, MD-15 guard, and S7."""
    repo = _init_log_repo(tmp_path, with_git=True)
    p_path = _create_log_plan(
        repo,
        "sq1001",
        status="to-review",
        plan_role="child",
        scope_paths=[
            "agent_workflows/demo.py",
            ".aw/records/specs/approved/20261126-sp1001-01-sp1001-demo.spec.md",
        ],
    )
    _git(repo, "add", ".aw")
    _git(repo, "commit", "-m", "add log plan sq1001")

    rev_path = (
        repo
        / ".aw"
        / "records"
        / "reviews"
        / "20261126-demo-01-sq1001-sample-plan.review.md"
    )
    run_dir = repo / ".aw" / "state" / "runs" / "test-run"
    (run_dir / "sessions").mkdir(parents=True, exist_ok=True)
    (run_dir / "prompts").mkdir(parents=True, exist_ok=True)

    rel_plan = p_path.relative_to(repo).as_posix()
    item: dict[str, Any] = {
        "position": 1,
        "id6": "sq1001",
        "setid": "demo",
        "action": "review",
        "configured_file": rel_plan,
        "status": "running",
        "attempts": [],
    }
    attempt: dict[str, Any] = {"attempt": 1}
    item["attempts"].append(attempt)
    state: dict[str, Any] = {
        "options": {"review_variant": "single-12", "quick_ok": True}
    }
    ctx = meta.legacy_context(repo)

    def _write_oc_log(log_file: Path, reply_text: str) -> None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        log_file.write_text(
            json.dumps({"type": "text", "part": {"text": reply_text}}) + "\n",
            encoding="utf-8",
        )

    def _spawn(prompt_p, work_dir, tracker, plan_p, att_no, sess_id, use_cont):
        # Prompt 1: P + T -> write spec-4.1a YAML review mirror with Proofreading + Step T
        prompt_text = Path(prompt_p).read_text(encoding="utf-8")
        assert "- Kind: child" in prompt_text
        assert "- Names spec: yes" in prompt_text
        rev_path.write_text(
            "---\n"
            "subject: sq1001\n"
            "subject_type: ipd\n"
            "---\n"
            "# Review: sq1001\n\n"
            "## Round 1\n\n"
            "### Proofreading\n\nChecked.\n\n"
            "### Step T\n\n"
            "1. Simple change.\n"
            "2. Low risk.\n"
            "3. Small scope.\n"
            "4. Clear tests.\n"
            "5. Tier is simple.\n\n"
            "### Step Q\n\n"
            "- Checked: quick risk pass.\n",
            encoding="utf-8",
        )
        lp = run_dir / "sessions" / "01-sq1001-p1.jsonl"
        _write_oc_log(lp, "Proofread and tiered.\nAW-TIER: simple")
        return 0, "sess-1", lp, ["oc"]

    def _launcher(st, rdir, itm, plan_p, prompt_p, att_no, **kwargs):
        suffix = kwargs.get("log_suffix", "step")
        prompt_text = Path(prompt_p).read_text(encoding="utf-8")
        lp = run_dir / "sessions" / f"01-sq1001-{suffix}.jsonl"
        if "s7-finalize.md" in prompt_text:
            # S7 appends gate review + transition to reviewed in the companion log
            meta.append(
                "sq1001",
                [
                    {
                        "op": "review",
                        "round": 1,
                        "review_kind": "gate",
                        "verdict": "APPROVE",
                        "readiness": "go-pending-approval",
                        "message": "APPROVE",
                    },
                    {
                        "op": "transition",
                        "from": "to-review",
                        "to": "reviewed",
                    },
                ],
                actor={"tool": "plan-review", "model": "m1"},
                project_context=ctx,
            )
            _write_oc_log(lp, "Finalized review.")
        elif "s6-rereview.md" in prompt_text or "s5-questions.md" in prompt_text:
            _write_oc_log(lp, "Questions checked.\nAW-REVIEW: DONE")
        else:
            rev_path.write_text(
                rev_path.read_text(encoding="utf-8")
                + "\n### Step Q\n\n- Checked: quick risk.\n",
                encoding="utf-8",
            )
            _write_oc_log(lp, "Step complete.")
        return 0, "sess-1", lp, ["oc"]

    rc, sid, _lp, _argv = runner_shared.run_review_sequence(
        run_dir / "prompts" / "init.md",
        str(repo),
        None,
        p_path,
        1,
        None,
        False,
        state=state,
        item=item,
        run_dir=run_dir,
        repo=repo,
        host_labels=runner_shared.OC_HOST_LABELS,
        spawn_executor=_spawn,
        raw_launcher=_launcher,
        save_state=lambda _rd, _st: None,
        append_jsonl=lambda *a, **kw: None,
        pal=runner_shared.Palette(False),
        attempt=attempt,
    )
    assert rc == 0
    assert sid == "sess-1"
    assert attempt["review_tier"] == "simple"
    assert attempt["review_tier_facts"]["names_spec"] is True
    assert item["status"] != "fail-gate"
