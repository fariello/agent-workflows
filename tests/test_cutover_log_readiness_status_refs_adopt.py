"""Core behavioral tests for log-aware plan_readiness, readiness_recheck, status_set, artifact_refs, and artifact_adopt (27teq-zak29)."""

from __future__ import annotations

import io
import json
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest

from agent_workflows import (
    artifact_adopt as adopt,
    artifact_meta as meta,
    artifact_refs as refs,
    cli,
    coverage_record,
    ipd_lifecycle as lifecycle,
    plan_readiness as pr,
    research_index as ri,
    review_findings as rf,
)
from tests.record_builder import RecordBuilder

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
    tmp_path: Path, *, name: str = "repo", with_git: bool = True
) -> Path:
    repo = tmp_path / name
    for sub in (
        ".aw/config",
        ".aw/state",
        ".aw/inbox",
        ".aw/records/meta",
        ".aw/records/plans/pending",
        ".aw/records/plans/executed",
        ".aw/records/plans/superseded",
        ".aw/records/plans/not-executed",
        ".aw/records/specs/to-review",
        ".aw/records/specs/reviewed",
        ".aw/records/specs/approved",
        ".aw/records/backlog/open",
        ".aw/records/backlog/graduated",
        ".aw/records/backlog/blocked",
        ".aw/records/research",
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
        _git(repo, "init", "-q", "-b", "main")
        _git(repo, "config", "user.name", "Test User")
        _git(repo, "config", "user.email", "test@example.com")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "init")
    return repo


def _git_commit_all(repo: Path, msg: str = "seed") -> None:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", msg)


def _git_last_commit_files(repo: Path) -> List[str]:
    out = _git(repo, "log", "-1", "--name-only", "--pretty=format:")
    return [line.strip() for line in out.splitlines() if line.strip()]


def _run_cli(repo: Path, argv: List[str]) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    full_argv = [*argv, "--dir", str(repo)]
    with redirect_stdout(out), redirect_stderr(err):
        try:
            rc = cli.main(full_argv)
        except SystemExit as exc:
            rc = int(exc.code or 0)
    return rc, out.getvalue(), err.getvalue()


def _write_log(repo: Path, id6: str, events: List[Dict[str, Any]]) -> Path:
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
    slug: str = "sample-plan",
    *,
    oq_section: str = "None open.\n",
) -> str:
    return (
        f"# IPD: {slug}\n\n"
        "## Concern\n\nFix one bounded issue.\n\n"
        "## Scope\n\nUpdate one target file.\n\n"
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


def _orchestrator_body(child_rows: List[Tuple[int, str, str]]) -> str:
    table_lines = [
        "| Order | Id | Child | Depends on |",
        "|---|---|---|---|",
    ]
    e_blocks = []
    v_blocks = []
    for idx, (order_n, cid, desc) in enumerate(child_rows, start=1):
        table_lines.append(f"| {order_n:02d} | `{cid}` | {desc} | none |")
        e_blocks.append(
            f"- [ ] E-{idx:02d} CONFIRM {cid} REACHED executed\n"
            "  - Depends on: none\n"
            f"  - Expected outcome: child `{cid}` executed.\n"
            "  - Execution state: pending\n"
        )
        v_blocks.append(
            f"- [ ] V-{idx:02d} validates E-{idx:02d}\n"
            f"  - Required evidence: child `{cid}` executed.\n"
            "  - Observed evidence:\n"
            "  - Result: pending\n"
        )
    return (
        "# IPD: Demo set orchestrator\n\n"
        "## Concern\n\nCoordinate child plans.\n\n"
        "## Scope\n\nOrchestration only.\n\n"
        "## Goal\n\nCoordinate children.\n\n"
        "## Child IPDs, sequence, and dependencies\n\n"
        + "\n".join(table_lines)
        + "\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "### Task group 1: coordinate\n\n" + "\n".join(e_blocks) + "\n"
        "## Project conventions discovered (Step 0)\n\n- None.\n\n"
        "## Findings\n\n- None.\n\n"
        "## Proposed changes (ordered, validatable)\n\n1. Run children.\n\n"
        "## Deferred / out of scope (with reason)\n\n- None.\n\n"
        "## Scope check\n\n- Over-scope: none.\n- Under-scope: none.\n\n"
        "## Required tests / validation\n\n- `python3 -m pytest`\n\n"
        "## Spec / documentation sync\n\n- None.\n\n"
        "## Open questions\n\nNone open.\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        + "\n".join(v_blocks)
        + "\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n"
    )


def _create_log_plan(
    repo: Path,
    id6: str,
    *,
    status: str = "reviewed",
    bucket: str = "pending",
    slug: str = "sample-plan",
    set_id: str = "demo",
    order: int = 1,
    plan_role: str = "child",
    scope_paths: Optional[List[str]] = None,
    extra_fields: Optional[Dict[str, Any]] = None,
    body: Optional[str] = None,
    extra_events: Optional[List[Dict[str, Any]]] = None,
) -> Path:
    rel = f"plans/{bucket}/20261126-{set_id}-{order:02d}-{id6}-{slug}.ipd.md"
    plan_path = repo / ".aw" / "records" / rel
    plan_path.parent.mkdir(parents=True, exist_ok=True)
    mirror = meta.render_in_file_mirror(id6, "ipd", status)
    plan_path.write_text(
        mirror + (body if body is not None else _conforming_child_body(slug)),
        encoding="utf-8",
    )
    fields: Dict[str, Any] = {
        "type": "ipd",
        "status": status,
        "plan_role": plan_role,
        "set": set_id,
        "order": order,
        "priority": "medium",
        "work_kind": "bug",
        "highest_e_allocated": "01",
        "author": "test-agent",
        "dependency_declaration": "none",
        "scope_paths": (
            scope_paths if scope_paths is not None else [f".aw/records/{rel}"]
        ),
    }
    if extra_fields:
        fields.update(extra_fields)
    events: List[Dict[str, Any]] = [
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


def _create_log_spec(
    repo: Path,
    id6: str,
    *,
    status: str = "reviewed",
    initial_status: Optional[str] = None,
    slug: str = "demo-spec",
    extra_events: Optional[List[Dict[str, Any]]] = None,
    body_extra: str = "",
) -> Path:
    rel = f"specs/{status}/20261126-{id6}-01-{id6}-{slug}.spec.md"
    spec_path = repo / ".aw" / "records" / rel
    spec_path.parent.mkdir(parents=True, exist_ok=True)
    mirror = meta.render_in_file_mirror(id6, "spec", status)
    spec_path.write_text(
        mirror + f"# Spec: {slug}\n\n## Goals\n\nDeliver behavior.\n{body_extra}",
        encoding="utf-8",
    )
    start_status = initial_status or status
    start_rel = f"specs/{start_status}/20261126-{id6}-01-{id6}-{slug}.spec.md"
    events: List[Dict[str, Any]] = [
        {
            "seq": 0,
            "append": 0,
            "op": "checkpoint",
            "at": "2026-11-26T10:00:00Z",
            "actor": {"tool": "test"},
            "path": start_rel,
            "fields": {
                "type": "spec",
                "status": start_status,
                "author": "test-agent",
            },
            "message": "created",
        }
    ]
    if extra_events:
        events.extend(extra_events)
    _write_log(repo, id6, events)
    return spec_path


def _write_review_file(
    repo: Path,
    subject_id6: str,
    *,
    subject_type: str = "ipd",
    slug: str = "sample-plan",
    finding_id: str = "PR-001",
    severity: str = "high",
    status: str = "open",
    verdict: str = "REVIEWED - OPEN QUESTIONS",
    readiness: Optional[str] = None,
) -> Path:
    rb = RecordBuilder(repo)
    res = rb.review(
        subject_id6,
        subject_type=subject_type,
        when="2026-11-26",
        reviewer="test-reviewer",
        verdict=verdict,
        set_name="demo",
        order=1,
        slug=slug,
        review_kind="gate",
        readiness=readiness,
        rounds=[
            {
                "number": 1,
                "date": "2026-11-26",
                "reviewer": "test-reviewer",
                "verdict": verdict,
                "findings": [
                    {
                        "id": finding_id,
                        "severity": severity,
                        "scope": "plan",
                        "area": "correctness",
                        "evidence": "E-01",
                        "finding": "Escalated blocking question",
                        "remediation_risk": "low",
                        "decision": status,
                        "resolution": "Escalated to OQ-01",
                    }
                ],
            }
        ],
    )
    assert isinstance(res, Path)
    return res


def test_plan_readiness_approval_gate_and_recheck_on_log_records(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """approval_refusals, recheck_conditions, recheck_readiness, and --stale-findings work on log-format plans and specs."""
    repo = _init_log_repo(tmp_path, name="readiness-repo", with_git=False)
    ctx = meta.legacy_context(repo)

    # 1. Log-format plan with readiness="no-go" refuses approval even with allow_open_questions=True
    p_nogo = _create_log_plan(
        repo,
        "pl1001",
        slug="nogo-plan",
        extra_events=[
            {
                "seq": 1,
                "append": 1,
                "op": "review",
                "at": "2026-11-26T11:00:00Z",
                "actor": {"tool": "aw plan-review"},
                "review_kind": "gate",
                "round": 1,
                "verdict": "REVIEWED - OPEN QUESTIONS",
                "readiness": "no-go",
                "message": "PR-001 OPEN",
            }
        ],
    )
    refs_nogo = pr.approval_refusals(repo, p_nogo, allow_open_questions=True)
    assert any("no-go" in r for r in refs_nogo), refs_nogo

    # 2. Log-format plan with out-of-vocab readiness refuses as corrupt (no fallback to positive verdict)
    p_corrupt = _create_log_plan(
        repo,
        "pl1002",
        slug="corrupt-readiness",
        extra_events=[
            {
                "seq": 1,
                "append": 1,
                "op": "review",
                "at": "2026-11-26T11:00:00Z",
                "actor": {"tool": "aw plan-review"},
                "review_kind": "gate",
                "round": 1,
                "verdict": "APPROVE",
                "readiness": "bogus-value",
                "message": "APPROVE",
            }
        ],
    )
    refs_corrupt = pr.approval_refusals(repo, p_corrupt, allow_open_questions=True)
    assert any("CORRUPT" in r for r in refs_corrupt), refs_corrupt
    rc_corrupt = pr.recheck_conditions(repo, p_corrupt)
    assert not rc_corrupt.may_write
    assert rc_corrupt.readiness is None
    assert rc_corrupt.readiness_present is True
    assert any("CORRUPT" in r for r in rc_corrupt.refusals)

    # 2b. Corrupt/unparseable companion log fails closed in both approval_refusals and recheck_conditions
    p_badlog = _create_log_plan(repo, "pl1008", slug="corrupt-jsonl")
    (repo / ".aw" / "records" / "meta" / "pl1008.jsonl").write_text(
        "{not-valid-json\n", encoding="utf-8"
    )
    refs_badlog = pr.approval_refusals(repo, p_badlog, allow_open_questions=True)
    assert any("CORRUPT" in r for r in refs_badlog), refs_badlog
    rc_badlog = pr.recheck_conditions(repo, p_badlog)
    assert not rc_badlog.may_write
    assert rc_badlog.readiness is None
    assert rc_badlog.readiness_present is True

    # 3. Log-format plan with absent readiness falls back to newest review verdict; REJECT refuses with no override
    p_reject = _create_log_plan(
        repo,
        "pl1003",
        slug="reject-plan",
        extra_events=[
            {
                "seq": 1,
                "append": 1,
                "op": "review",
                "at": "2026-11-26T11:00:00Z",
                "actor": {"tool": "aw plan-review"},
                "review_kind": "gate",
                "round": 1,
                "verdict": "REJECT - NEEDS REPLAN",
                "message": "REJECT - NEEDS REPLAN; fatal flaw",
            }
        ],
    )
    refs_reject = pr.approval_refusals(repo, p_reject, allow_open_questions=True)
    assert any("rejected" in r.lower() for r in refs_reject), refs_reject

    # 4. Log-format spec carrying YAML mirror resolves id6 for both verdict and typed gating finding
    s_gate = _create_log_spec(
        repo,
        "sp1001",
        status="reviewed",
        initial_status="to-review",
        slug="gated-spec",
        extra_events=[
            {
                "seq": 1,
                "append": 1,
                "op": "transition",
                "at": "2026-11-26T11:00:00Z",
                "actor": {"tool": "aw set"},
                "from": "to-review",
                "to": "reviewed",
                "path": "specs/reviewed/20261126-sp1001-01-sp1001-gated-spec.spec.md",
                "message": "/spec-review: REJECT - NEEDS REPLAN",
            }
        ],
    )
    _write_review_file(
        repo,
        "sp1001",
        subject_type="spec",
        slug="gated-spec",
        finding_id="SR-001",
        severity="high",
        status="open",
        verdict="REJECT - NEEDS REPLAN",
    )
    assert pr._declared_id6(s_gate.read_text(encoding="utf-8")) == "sp1001"
    refs_spec = pr.approval_refusals(repo, s_gate, allow_open_questions=True)
    assert any("rejected" in r.lower() for r in refs_spec), refs_spec
    assert any("SR-001" in r for r in refs_spec), refs_spec

    # 5. Log-format no-go plan with unresolved blocking OQ refuses recheck; negative/absent verdict also refuses
    oq_open = (
        "### OQ-01: Must we block?\n\n"
        "- Blocking: yes\n"
        "- Status: open\n"
        "- Finding: PR-001\n"
    )
    p_oq = _create_log_plan(
        repo,
        "pl1004",
        slug="open-oq",
        body=_conforming_child_body("open-oq", oq_section=oq_open),
        extra_events=[
            {
                "seq": 1,
                "append": 1,
                "op": "review",
                "at": "2026-11-26T11:00:00Z",
                "actor": {"tool": "aw plan-review"},
                "review_kind": "gate",
                "round": 1,
                "verdict": "REVIEWED - OPEN QUESTIONS",
                "readiness": "no-go",
                "message": "PR-001 OPEN",
            }
        ],
    )
    rc_oq = pr.recheck_conditions(repo, p_oq)
    assert not rc_oq.may_write
    assert any(c.name == pr.C_BLOCKING_QUESTION and c.holds for c in rc_oq.conditions)

    p_no_verdict = _create_log_plan(
        repo,
        "pl1005",
        slug="verdictless-nogo",
        extra_events=[
            {
                "seq": 1,
                "append": 1,
                "op": "review",
                "at": "2026-11-26T11:00:00Z",
                "actor": {"tool": "aw plan-review"},
                "review_kind": "gate",
                "round": 1,
                "readiness": "no-go",
                "message": "no verdict token here",
            }
        ],
    )
    rc_no_verdict = pr.recheck_conditions(repo, p_no_verdict)
    assert not rc_no_verdict.may_write
    assert any(
        c.name == pr.C_NEGATIVE_VERDICT and c.holds for c in rc_no_verdict.conditions
    )

    # 6. Log-format no-go plan with resolved OQ-01 linked to stale escalated finding PR-001
    oq_resolved = (
        "### OQ-01: Must we block?\n\n"
        "- Blocking: yes\n"
        "- Status: resolved\n"
        "- Finding: PR-001\n"
        "- Resolution or deferral rationale: Resolved by maintainer.\n"
    )
    p_stale = _create_log_plan(
        repo,
        "pl1006",
        slug="stale-recheck",
        body=_conforming_child_body("stale-recheck", oq_section=oq_resolved),
    )
    rev_stale = _write_review_file(
        repo,
        "pl1006",
        subject_type="ipd",
        slug="stale-recheck",
        finding_id="PR-001",
        severity="high",
        status="open",
        verdict="REVIEWED - OPEN QUESTIONS",
        readiness="no-go",
    )
    # Without --stale-findings, PR-001 still blocks readiness recheck and approval
    assert any("PR-001" in r for r in pr.approval_refusals(repo, p_stale))
    rc_before = pr.recheck_conditions(repo, p_stale)
    assert not rc_before.may_write
    assert any(c.name == pr.C_GATING_FINDING and c.holds for c in rc_before.conditions)

    # Run CLI `aw ipd recheck-readiness pl1006 --stale-findings --apply`
    rc_cli, out_cli, err_cli = _run_cli(
        repo,
        ["ipd", "recheck-readiness", "pl1006", "--stale-findings", "--apply"],
    )
    assert rc_cli == 0, f"recheck-readiness failed: {out_cli}\n{err_cli}"
    assert "updated" in out_cli, out_cli
    assert "PR-001" in out_cli, out_cli

    # Review file now has a closing round and zero gating blocks
    assert rf.subject_gating_blocks(repo, "pl1006") == ()
    assert "Round 2" in rev_stale.read_text(encoding="utf-8")

    # Log now holds readiness="go-pending-approval" and a valid gate verdict (45xew-rij49 4.1a K2)
    with meta.ephemeral_if_uninitialized():
        st_after = meta.read("pl1006", project_context=ctx)
        hist_after = meta.history("pl1006", project_context=ctx)
    assert st_after.fields.get("readiness") == "go-pending-approval"
    recheck_ev = hist_after[-1]
    assert recheck_ev["op"] == "review"
    assert recheck_ev["review_kind"] == "gate"
    assert recheck_ev["readiness"] == "go-pending-approval"
    assert recheck_ev["verdict"] == "REVIEWED - OPEN QUESTIONS"
    assert recheck_ev["actor"]["tool"] == "aw ipd recheck-readiness"
    assert "RE-CHECKED REVIEW: the review of 2026-11-26" in recheck_ev["message"]

    # Plan now passes approval_refusals cleanly and subsequent recheck still resolves original review
    assert pr.approval_refusals(repo, p_stale) == []
    rc_after = pr.recheck_conditions(repo, p_stale)
    assert not rc_after.may_write
    assert rc_after.readiness == "go-pending-approval"
    assert all(not c.holds for c in rc_after.conditions)

    # 7. Uncommitted append on apply=True raises RuntimeError
    p_fail = _create_log_plan(
        repo,
        "pl1007",
        slug="uncommitted-recheck",
        extra_events=[
            {
                "seq": 1,
                "append": 1,
                "op": "review",
                "at": "2026-11-26T11:00:00Z",
                "actor": {"tool": "aw plan-review"},
                "review_kind": "gate",
                "round": 1,
                "verdict": "REVIEWED - OPEN QUESTIONS",
                "readiness": "no-go",
                "message": "PR-001 FIXED",
            }
        ],
    )
    monkeypatch.setattr(
        meta,
        "append",
        lambda *a, **kw: {"committed": False, "error": "simulated write refusal"},
    )
    with pytest.raises(RuntimeError, match="simulated write refusal"):
        pr.recheck_readiness(
            repo,
            p_fail,
            apply=True,
            date="2026-11-27",
            actor="test-agent",
        )


def test_status_set_orchestrator_readiness_ordering_retirement_commit_and_prompt_guard(
    tmp_path: Path,
) -> None:
    """status_set enforces log-format orchestrator readiness + child-first ordering, commits orch log on child retirement, skips dirty orch log, and refuses hot status on log research-prompt."""
    repo = _init_log_repo(tmp_path, name="status-set-repo")
    ctx = meta.legacy_context(repo)

    # Seed a log-format Set with 1 orchestrator and 2 children.
    # Start ch2001 at `draft` so orchestrator readiness gate fires when promoting or2000 alone!
    _create_log_plan(
        repo,
        "ch2001",
        status="draft",
        slug="child-one",
        set_id="setx",
        order=1,
    )
    _create_log_plan(
        repo,
        "ch2002",
        status="to-review",
        slug="child-two",
        set_id="setx",
        order=2,
    )
    orch_path = _create_log_plan(
        repo,
        "or2000",
        status="draft",
        slug="orch-setx",
        set_id="setx",
        order=0,
        plan_role="orchestrator",
        body=_orchestrator_body(
            [(1, "ch2001", "Child one"), (2, "ch2002", "Child two")]
        ),
    )
    cov_res = coverage_record.write(
        orch_path,
        coverage_record.COVERAGE_PASS,
        model="test-model",
        tool="test",
        commit=False,
        repo=repo,
    )
    assert cov_res.written is True
    _git_commit_all(repo, "seed setx")

    # 1. Promoting orchestrator alone to to-review while child ch2001 is still draft is REFUSED
    rc_refuse, out_refuse, err_refuse = _run_cli(
        repo,
        ["ipd", "set", "to-review", "or2000", "--yes", "--json"],
    )
    assert (
        rc_refuse == 1
    ), f"expected refusal, got rc={rc_refuse}: {out_refuse}\n{err_refuse}"
    assert "not ready" in (out_refuse + err_refuse).lower()

    # 2. Promoting orchestrator AND draft child together (orchestrator listed FIRST) succeeds via
    # sibling `status_overrides` AND sorts children before orchestrator in write order!
    rc_ok, out_ok, err_ok = _run_cli(
        repo,
        [
            "ipd",
            "set",
            "to-review",
            "or2000",
            "ch2001",
            "--yes",
            "--json",
        ],
    )
    assert rc_ok == 0, f"batch to-review failed: {out_ok}\n{err_ok}"
    payload = json.loads(out_ok)
    change_paths = [c["path"] for c in payload["changes"] if c.get("applied")]
    orch_idx = next(i for i, p in enumerate(change_paths) if "or2000" in p)
    ch1_idx = next(i for i, p in enumerate(change_paths) if "ch2001" in p)
    assert ch1_idx < orch_idx, change_paths

    # Advance all three to reviewed with positive gate reviews, then batch-approve with orchestrator first
    for pid in ("ch2001", "ch2002", "or2000"):
        res_rev = meta.append(
            pid,
            [
                {
                    "op": "transition",
                    "from": "to-review",
                    "to": "reviewed",
                    "message": "APPROVE",
                },
                {
                    "op": "review",
                    "review_kind": "gate",
                    "round": 1,
                    "verdict": "APPROVE",
                    "readiness": "go-pending-approval",
                    "message": "APPROVE",
                },
            ],
            actor={"tool": "aw plan-review"},
            project_context=ctx,
        )
        assert res_rev.get("committed") is True
    rc_app, out_app, err_app = _run_cli(
        repo,
        [
            "ipd",
            "set",
            "approved",
            "or2000",
            "ch2001",
            "ch2002",
            "--by-human",
            "--yes",
            "--json",
        ],
    )
    assert rc_app == 0, f"batch approve failed: {out_app}\n{err_app}"
    app_paths = [c["path"] for c in json.loads(out_app)["changes"] if c.get("applied")]
    app_orch_idx = next(i for i, p in enumerate(app_paths) if "or2000" in p)
    app_ch1_idx = next(i for i, p in enumerate(app_paths) if "ch2001" in p)
    app_ch2_idx = next(i for i, p in enumerate(app_paths) if "ch2002" in p)
    assert app_ch1_idx < app_orch_idx and app_ch2_idx < app_orch_idx, app_paths
    _git_commit_all(repo, "approve setx")

    # 3. Retiring child ch2001 with --commit appends a note to meta/or2000.jsonl and commits it
    orch_before_bytes = orch_path.read_bytes()
    rc_ret, out_ret, err_ret = _run_cli(
        repo,
        [
            "ipd",
            "set",
            "superseded",
            "ch2001",
            "--yes",
            "--commit",
            "-m",
            "replaced by ch2002",
        ],
    )
    assert rc_ret == 0, f"child retire failed: {out_ret}\n{err_ret}"
    assert orch_path.read_bytes() == orch_before_bytes
    with meta.ephemeral_if_uninitialized():
        orch_hist = meta.history("or2000", project_context=ctx)
    assert any(
        ev.get("op") == "note"
        and "child ch2001 retired superseded" in str(ev.get("message", ""))
        for ev in orch_hist
    ), orch_hist
    committed = _git_last_commit_files(repo)
    assert ".aw/records/meta/or2000.jsonl" in committed, committed
    assert ".aw/records/meta/ch2001.jsonl" in committed, committed

    # 4. Dirty orchestrator companion log (while orch.path .ipd.md is clean) skips orchestrator note
    orch_log = repo / ".aw" / "records" / "meta" / "or2000.jsonl"
    prior_hist_len = len(orch_hist)
    dirty_event = {
        "v": 1,
        "seq": prior_hist_len,
        "append": prior_hist_len,
        "op": "note",
        "at": "2026-11-26T12:00:00Z",
        "actor": {"tool": "manual"},
        "message": "uncommitted manual note",
    }
    orch_log.write_text(
        orch_log.read_text(encoding="utf-8") + json.dumps(dirty_event) + "\n",
        encoding="utf-8",
    )
    rc_ret2, out_ret2, err_ret2 = _run_cli(
        repo,
        ["ipd", "set", "not-executed", "ch2002", "--yes", "-m", "dropped"],
    )
    assert rc_ret2 == 0, f"child 2 retire failed: {out_ret2}\n{err_ret2}"
    assert "uncommitted changes" in (out_ret2 + err_ret2).lower()
    with meta.ephemeral_if_uninitialized():
        orch_hist2 = meta.history("or2000", project_context=ctx)
    assert not any(
        "child ch2002 retired" in str(ev.get("message", "")) for ev in orch_hist2
    ), orch_hist2

    # 5. Hot status on a log-format research-prompt (without .research-prompt.md suffix or inline kind) is refused
    prompt_rel = "research/20261126-rp01-00-rp3001-prompt-doc.md"
    prompt_path = repo / ".aw" / "records" / prompt_rel
    prompt_path.write_text(
        meta.render_in_file_mirror("rp3001", "research", None)
        + "# Prompt Document\n\nBody without inline kind.\n",
        encoding="utf-8",
    )
    _write_log(
        repo,
        "rp3001",
        [
            {
                "seq": 0,
                "append": 0,
                "op": "checkpoint",
                "at": "2026-11-26T10:00:00Z",
                "actor": {"tool": "test"},
                "path": prompt_rel,
                "fields": {
                    "type": "research",
                    "created": "20261126",
                    "set": "rp01",
                    "order": 0,
                    "topic": [],
                    "model": None,
                    "research_kind": "research-prompt",
                    "outcome": "none-yet",
                    "summary": "Prompt doc",
                    "consumed_by": [],
                },
                "message": "created",
            }
        ],
    )
    rc_rp, out_rp, err_rp = _run_cli(
        repo, ["set", "research", "active", "rp3001", "--yes"]
    )
    assert (
        rc_rp != 0
    ), f"expected refusal for research-prompt hot status: {out_rp}\n{err_rp}"
    assert "research-prompt carries no hot status" in (out_rp + err_rp)


def test_artifact_refs_in_flight_guard_log_scope_paths_and_commit(
    tmp_path: Path,
) -> None:
    """artifact_refs guards mirror-format in-flight plans, discovers log-only scope_paths, reports Change on plan, and commits meta/<id6>.jsonl."""
    repo = _init_log_repo(tmp_path, name="refs-repo")
    ctx = meta.legacy_context(repo)

    # Create a log-format backlog item in open/
    bkl_rel = "backlog/open/20261126-bk4001-demo-item.backlog.md"
    bkl_repo_rel = f".aw/records/{bkl_rel}"
    bkl_path = repo / ".aw" / "records" / bkl_rel
    bkl_path.write_text(
        meta.render_in_file_mirror("bk4001", "backlog", "open")
        + "# Backlog: Demo item\n\nNeed log-aware citation rewrite.\n",
        encoding="utf-8",
    )
    _write_log(
        repo,
        "bk4001",
        [
            {
                "seq": 0,
                "append": 0,
                "op": "checkpoint",
                "at": "2026-11-26T10:00:00Z",
                "actor": {"tool": "test"},
                "path": bkl_rel,
                "fields": {
                    "type": "backlog",
                    "status": "open",
                    "priority": "medium",
                    "work_kind": "chore",
                    "short_description": "Demo item",
                },
                "message": "created",
            }
        ],
    )

    # Create TWO log-format pending plans whose .ipd.md bodies have ZERO mention of bkl_repo_rel,
    # storing bkl_repo_rel ONLY in meta/<id6>.jsonl `scope_paths`.
    p_ready = _create_log_plan(
        repo,
        "pl4001",
        status="to-review",
        slug="citing-ready",
        set_id="cite",
        order=1,
        scope_paths=[bkl_repo_rel],
        extra_fields={"from_backlog": "bk4001"},
    )
    p_inflight = _create_log_plan(
        repo,
        "pl4002",
        status="to-review",
        slug="citing-inflight",
        set_id="cite",
        order=2,
        scope_paths=[bkl_repo_rel],
    )
    assert bkl_repo_rel not in p_ready.read_text(encoding="utf-8")
    assert bkl_repo_rel not in p_inflight.read_text(encoding="utf-8")
    _git_commit_all(repo, "seed backlog and citing plans")

    # 1. Direct classify_citing_plans_for_rewrite & filter_in_flight_plan_edits tests on log-format plans
    rewritable_no_rcpt, skips_no_rcpt = refs.classify_citing_plans_for_rewrite(
        repo, [p_ready, p_inflight]
    )
    assert rewritable_no_rcpt == [p_ready, p_inflight]
    assert skips_no_rcpt == []

    # Plant a live begin receipt for pl4002
    rcpt_path = lifecycle.receipt_path_for(repo, "pl4002")
    rcpt_path.parent.mkdir(parents=True, exist_ok=True)
    rcpt_path.write_text(json.dumps({"id6": "pl4002"}) + "\n", encoding="utf-8")

    rewritable_with_rcpt, skips_with_rcpt = refs.classify_citing_plans_for_rewrite(
        repo, [p_ready, p_inflight]
    )
    assert rewritable_with_rcpt == [p_ready]
    assert skips_with_rcpt == [(p_inflight, "live begin receipt present")]

    dummy_edits = [
        refs.RefEdit(p_ready, refs.FULL_NAME, "old.md", "new.md", 1),
        refs.RefEdit(p_inflight, refs.FULL_NAME, "old.md", "new.md", 1),
    ]
    kept, notes = refs.filter_in_flight_plan_edits(repo, dummy_edits)
    assert [e.file for e in kept] == [p_ready]
    assert len(notes) == 1 and "live begin receipt present" in notes[0]

    # 2. End-to-end `aw backlog set graduated bk4001 --rewrite-citations --commit --json`
    p_ready_before = p_ready.read_bytes()
    rc_grad, out_grad, err_grad = _run_cli(
        repo,
        [
            "backlog",
            "set",
            "graduated",
            "bk4001",
            "--rewrite-citations",
            "--commit",
            "--json",
            "--yes",
            "--message",
            "graduated to pl4001",
        ],
    )
    assert rc_grad == 0, f"backlog graduate failed: {out_grad}\n{err_grad}"
    grad_data = json.loads(out_grad)
    expected_new_rel = (
        ".aw/records/backlog/graduated/20261126-bk4001-demo-item.backlog.md"
    )

    # JSON Change reports the citing plan file (applied=True for pl4001, skipped for in-flight pl4002)
    assert any(
        c.get("applied") is True
        and "pl4001" in c.get("path", "")
        and f"{bkl_repo_rel} -> {expected_new_rel}" in c.get("detail", "")
        for c in grad_data["changes"]
    ), grad_data["changes"]
    assert any(
        c.get("applied") is False
        and "pl4002" in c.get("path", "")
        and "live begin receipt present" in c.get("detail", "")
        for c in grad_data["changes"]
    ), grad_data["changes"]

    # Log-stored scope_paths updated for pl4001, untouched for in-flight pl4002, .ipd.md unchanged
    with meta.ephemeral_if_uninitialized():
        sp_ready = meta.read("pl4001", project_context=ctx).fields["scope_paths"]
        sp_inflight = meta.read("pl4002", project_context=ctx).fields["scope_paths"]
    assert sp_ready == [expected_new_rel]
    assert sp_inflight == [bkl_repo_rel]
    assert p_ready.read_bytes() == p_ready_before

    # Git commit includes meta/pl4001.jsonl (and NOT unchanged pl4001.ipd.md or skipped pl4002.jsonl)
    committed = _git_last_commit_files(repo)
    assert ".aw/records/meta/pl4001.jsonl" in committed, committed
    assert not any("pl4001-citing-ready.ipd.md" in f for f in committed), committed
    assert ".aw/records/meta/pl4002.jsonl" not in committed, committed

    # 3. Already-declared destination skip rule fires ONLY when a plan cites BOTH old and new
    #    (a plan declaring only `expected_new_rel`, like `p_ready`, must NOT be spuriously skipped)
    p_fwd = _create_log_plan(
        repo,
        "pl4003",
        status="to-review",
        slug="citing-forward",
        set_id="cite",
        order=3,
        scope_paths=[bkl_repo_rel, expected_new_rel],
    )
    edits_dup, skips_dup = refs.plan_scope_path_reference_rewrites(
        repo, {bkl_repo_rel: expected_new_rel}
    )
    assert any(
        p.resolve() == p_fwd.resolve()
        and reason == "destination already declared in Scope-Paths"
        for p, reason in skips_dup
    ), skips_dup
    assert all(p.resolve() != p_ready.resolve() for p, _ in skips_dup), skips_dup
    assert all(
        e.file.resolve() not in {p_ready.resolve(), p_fwd.resolve()} for e in edits_dup
    )


def test_artifact_adopt_persists_complete_metadata_and_rolls_back_log(
    tmp_path: Path,
) -> None:
    """artifact_adopt carries structured PlannedFile.fields into meta/<id6>.jsonl, passes _scan_docs with zero drift, and rolls back newly created logs cleanly."""
    repo = _init_log_repo(tmp_path, name="adopt-repo", with_git=False)
    ctx = meta.legacy_context(repo)
    rroot = repo / ".aw" / "records" / "research"

    # 1. Adopt a research-report drop via CLI `aw adopt --apply`
    drop1 = repo / ".aw" / "inbox" / "cache-study.gpt56.md"
    drop1.write_text(
        "# Cache Tier Study\n\nObserved latency metrics.\n", encoding="utf-8"
    )

    rc_ad, out_ad, err_ad = _run_cli(
        repo,
        [
            "adopt",
            str(drop1),
            "--set",
            "adopt01",
            "--order",
            "2",
            "--topic",
            "perf,cache",
            "--summary",
            "Adopted cache tier study",
            "--date",
            "20261126",
            "--apply",
            "--json",
        ],
    )
    assert rc_ad == 0, f"aw adopt failed: {out_ad}\n{err_ad}"
    ad_payload = json.loads(out_ad)
    id6 = ad_payload["data"]["id6"]
    assert not drop1.exists()

    with meta.ephemeral_if_uninitialized():
        st = meta.read(id6, project_context=ctx)
    assert st.fields["created"] == "20261126"
    assert st.fields["set"] == "adopt01"
    assert st.fields["order"] == 2
    assert st.fields["topic"] == ["perf", "cache"]
    assert st.fields["model"] == "gpt56"
    assert st.fields["research_kind"] == "research-report"
    assert st.status == "todo"
    assert st.fields["outcome"] == "none-yet"
    assert st.fields["summary"] == "Adopted cache tier study"
    assert st.fields["consumed_by"] == []
    assert st.fields["short_description"] == "Adopted cache tier study"

    entries, scan_drift = ri._scan_docs(rroot)
    assert scan_drift == [], f"unexpected drift: {scan_drift}"
    matched = [e for e in entries if e.id6 == id6]
    assert len(matched) == 1
    assert matched[0].topic == ["perf", "cache"]
    assert matched[0].summary == "Adopted cache tier study"
    assert matched[0].model == "gpt56"

    # 2. Adopt a statusless research-prompt drop (omits status key, keeps 1-key id-only mirror)
    drop_prompt = repo / ".aw" / "inbox" / "cache-prompt.md"
    drop_prompt.write_text("# Cache Study Prompt\n\nAsk the model.\n", encoding="utf-8")
    plan_p, err_p = adopt.plan_adoption(
        repo_root=repo,
        source=drop_prompt,
        kind="research-prompt",
        set_id="adopt01",
        order=0,
        summary="Cache study prompt",
        date_str="20261126",
    )
    assert err_p is None and plan_p is not None
    assert plan_p.fields is not None
    assert "status" not in plan_p.fields
    res_p, apply_err_p = adopt.apply_adoption(plan_p, repo_root=repo)
    assert apply_err_p is None and res_p is not None
    with meta.ephemeral_if_uninitialized():
        st_p = meta.read(res_p.id6, project_context=ctx)
        ev0_p = meta.history(res_p.id6, project_context=ctx)[0]
    assert st_p.status is None
    assert "status" not in ev0_p["fields"]
    parsed_mirror = meta.parse_artifact_mirror(
        res_p.destination.read_text(encoding="utf-8"), allow_statusless=True
    )
    assert parsed_mirror == {"id": res_p.id6, "status": None}

    # 3. Rollback on refresh_index failure removes both destination AND newly created companion log
    drop_rb = repo / ".aw" / "inbox" / "rollback-drop.md"
    drop_rb.write_text(
        "# Rollback Test\n\nShould not leave orphan log.\n", encoding="utf-8"
    )
    plan_rb, err_rb = adopt.plan_adoption(
        repo_root=repo,
        source=drop_rb,
        set_id="rb01",
        summary="Rollback test",
        date_str="20261126",
    )
    assert err_rb is None and plan_rb is not None
    log_rb = repo / ".aw" / "records" / "meta" / f"{plan_rb.id6}.jsonl"
    assert not log_rb.exists()

    def _fail_refresh(_root: Path) -> str:
        raise RuntimeError("simulated index refresh failure")

    res_rb, apply_err_rb = adopt.apply_adoption(
        plan_rb, repo_root=repo, refresh_index=_fail_refresh
    )
    assert res_rb is None
    assert apply_err_rb is not None and "rolled the destination back" in apply_err_rb
    assert not plan_rb.destination.exists()
    assert not log_rb.exists(), "orphan companion log must be unlinked on rollback"
    assert drop_rb.exists(), "inbox original must remain intact on rollback"

    # 4. Pre-existing log on overwrite=True rollback is NOT deleted
    drop_ow = repo / ".aw" / "inbox" / "overwrite-rollback.md"
    drop_ow.write_text("# Overwrite Rollback\n\nBody.\n", encoding="utf-8")
    plan_ow, err_ow = adopt.plan_adoption(
        repo_root=repo,
        source=drop_ow,
        set_id="ow01",
        summary="Overwrite rollback test",
        date_str="20261126",
    )
    assert err_ow is None and plan_ow is not None
    # First apply succeeds, creating destination + log
    res_ow1, apply_err_ow1 = adopt.apply_adoption(plan_ow, repo_root=repo)
    assert apply_err_ow1 is None and res_ow1 is not None
    log_ow = repo / ".aw" / "records" / "meta" / f"{plan_ow.id6}.jsonl"
    assert log_ow.exists()
    # Recreate inbox source and overwrite with failing refresh_index: pre-existing log must survive
    drop_ow.write_text("# Overwrite Rollback\n\nUpdated body.\n", encoding="utf-8")
    res_ow2, apply_err_ow2 = adopt.apply_adoption(
        plan_ow, repo_root=repo, refresh_index=_fail_refresh, overwrite=True
    )
    assert res_ow2 is None and apply_err_ow2 is not None
    assert (
        log_ow.exists()
    ), "pre-existing companion log must NOT be deleted on --overwrite rollback"
