"""Behavioral tests for unified open-question gate integration (v2 metadata logs + legacy Markdown).

Covers IPD `20zur-yer96` (E-01..E-05, V-01..V-05) and spec `95cah-bic45` R-06 / AC-05.
Builds temporary repositories, writes and resolves `v2` questions with `open_questions`
(`add_question`, `resolve_question`, `defer_question`), and drives every gate through the CLI
and public functions without inspecting production source text (`GUIDING_PRINCIPLES.md` P16).
"""

from __future__ import annotations

import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest

from agent_workflows import artifact_meta as meta
from agent_workflows import check_engine as ce
from agent_workflows import cli
from agent_workflows import ipd_lint
from agent_workflows import open_questions as oq
from agent_workflows import plan_readiness as pr
from agent_workflows import question_schema as qschema
from agent_workflows import review_findings as rf
from tests.record_builder import RecordBuilder


def _run_cli(argv: List[str]) -> Tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = cli.main(argv)
    return rc, out.getvalue(), err.getvalue()


def _init_repo(tmp_path: Path) -> Path:
    repo = (tmp_path / "repo").resolve()
    cfg = repo / ".aw" / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "project.json").write_text(
        json.dumps(
            {
                "metadata_schema": 2,
                "cutovers": {
                    "carrier_obligations": "20260901",
                    "item_dependencies": "20260901",
                },
            }
        ),
        encoding="utf-8",
    )
    for sub in ("pending", "executed", "superseded", "not-executed", "reusable"):
        (repo / ".aw" / "records" / "plans" / sub).mkdir(parents=True, exist_ok=True)
    for sub in (
        "draft",
        "to-review",
        "reviewed",
        "approved",
        "implementing",
        "implemented",
        "deferred",
        "parked",
        "superseded",
    ):
        (repo / ".aw" / "records" / "specs" / sub).mkdir(parents=True, exist_ok=True)
    for sub in ("open", "graduated", "done"):
        (repo / ".aw" / "records" / "backlog" / sub).mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "reviews").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    return repo


def _conforming_plan_body(
    *,
    open_questions_body: str = "Tracked in metadata log via aw oq.",
    e_state: str = "pending",
    v_result: str = "pending",
    v_evidence: str = "",
) -> str:
    ev_line = (
        f"  - Observed evidence: {v_evidence}"
        if v_evidence
        else "  - Observed evidence:"
    )
    e_box = "x" if e_state == "performed" else " "
    v_box = "x" if v_result == "pass" else " "
    return (
        "## Goal\n\n"
        "Exercise unified open-question gates.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "Execution-state rule: mark after performing.\n\n"
        "### Task group 1: Work\n\n"
        f"- [{e_box}] E-01 Update the target module.\n"
        "  - Depends on: none\n"
        "  - Expected outcome: Target module updated.\n"
        f"  - Execution state: {e_state}\n\n"
        "## Project conventions discovered (Step 0)\n\n"
        "- Follow module contracts.\n\n"
        "## Findings\n\n"
        "- None.\n\n"
        "## Proposed changes (ordered, validatable)\n\n"
        "1. Apply E-01.\n\n"
        "## Deferred / out of scope (with reason)\n\n"
        "- None.\n\n"
        "## Scope check\n\n"
        "- Over-scope: none.\n"
        "- Under-scope: none.\n\n"
        "## Required tests / validation\n\n"
        "- `python3 -m pytest`\n\n"
        "## Spec / documentation sync\n\n"
        "- N/A.\n\n"
        "## Open questions\n\n"
        f"{open_questions_body}\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "Validation-state rule: inspect evidence in a separate pass.\n\n"
        f"- [{v_box}] V-01 validates E-01\n"
        "  - Required evidence: Paste pytest output.\n"
        f"{ev_line}\n"
        f"  - Result: {v_result}\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: single focused change.\n\n"
        "Execute after approval.\n"
    )


def _create_plan(
    repo: Path,
    *,
    id6: str = "pl0001",
    set_id: str = "demo",
    status: str = "reviewed",
    disposition: str = "pending",
    readiness: Optional[str] = "go-pending-approval",
    approval: Optional[str] = None,
    open_questions_body: str = "Tracked in metadata log via aw oq.",
    history: Optional[List[str]] = None,
    e_state: str = "pending",
    v_result: str = "pending",
    v_evidence: str = "",
) -> Path:
    default_history = history or [
        "- 2026-12-06 /plan-review (agent/test): APPROVE; readiness go-pending-approval."
    ]
    path = RecordBuilder(repo).plan(
        title=f"Plan {id6}",
        slug=f"plan-{id6}",
        when="2026-12-06",
        plan_role="child",
        status=status,
        disposition=disposition,
        work_kind="feature",
        priority="medium",
        set=set_id,
        order=1,
        id6=id6,
        readiness=readiness,
        approval=approval,
        scope_paths="agent_workflows/open_questions.py",
        item_dependencies="none",
        history=default_history,
        body=_conforming_plan_body(
            open_questions_body=open_questions_body,
            e_state=e_state,
            v_result=v_result,
            v_evidence=v_evidence,
        ),
    )
    assert isinstance(path, Path)
    return path


def _create_spec(
    repo: Path,
    *,
    id6: str = "sp0001",
    set_id: str = "demo",
    status: str = "reviewed",
    body: str = "## Scope\n\nSpec scope.\n",
    history: Optional[List[str]] = None,
) -> Path:
    default_history = history or [
        "- 2026-12-06 /spec-review (agent/test): APPROVE; spec ready for approval."
    ]
    path = RecordBuilder(repo).spec(
        title=f"Spec {id6}",
        slug=f"spec-{id6}",
        when="2026-12-06",
        status=status,
        set=set_id,
        id6=id6,
        history=default_history,
        body=body,
    )
    assert isinstance(path, Path)
    return path


def _create_backlog(
    repo: Path,
    *,
    id6: str = "bk0001",
    status: str = "open",
    body: str = "## Notes\n\nBacklog body.\n",
) -> Path:
    path = RecordBuilder(repo).backlog(
        title=f"Backlog {id6}",
        slug=f"backlog-{id6}",
        when="2026-12-06",
        status=status,
        priority="medium",
        work_kind="feature",
        id6=id6,
        summary=f"Summary for {id6}",
        body=body,
    )
    assert isinstance(path, Path)
    return path


def _write_review_for_plan(
    repo: Path,
    *,
    subject_id6: str,
    set_id: str = "demo",
    finding_id: str = "F-3",
    severity: str = "high",
    decision: str = "open",
) -> Path:
    rev_name = rf.build_review_name(
        date="20261206",
        set_id=set_id,
        order=1,
        subject_id6=subject_id6,
        slug=f"plan-{subject_id6}",
    )
    rev_path = repo / ".aw" / "records" / "reviews" / rev_name
    rf.write_review(
        rev_path,
        subject_id=subject_id6,
        subject_type="ipd",
        reviewed_at="2026-12-06",
        reviewer="agent/test",
        verdict="REVIEWED - OPEN QUESTIONS",
        rounds=[
            rf.Round(
                number=1,
                findings=(
                    rf.Finding(
                        id=finding_id,
                        severity=severity,
                        scope="plan",
                        area="gates",
                        evidence="plan.md",
                        finding="Unresolved gating review finding.",
                        remediation_risk="low",
                        decision=decision,
                        resolution="Escalated to human.",
                    ),
                ),
                decisions=(),
            )
        ],
    )
    return rev_path


def _v2_payload(
    artifact_id: str,
    *,
    qid: str = "OQ-01",
    set_id: str = "demo",
    blocking: bool = True,
    subject_and_purpose: str = "Choose the retention window for audit entries.\nAdditional detail line.",
    owner: Optional[str] = "plan author",
    finding_ids: Optional[List[str]] = None,
    carrier: Optional[List[str]] = None,
    carrier_evidence: Optional[str] = None,
    carrier_declined: Optional[str] = None,
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "schema": qschema.QUESTION_SCHEMA_V2,
        "qid": qid,
        "artifact_id": artifact_id,
        "set_id": set_id,
        "question_kind": "choice",
        "subject_and_purpose": subject_and_purpose,
        "evidence": [
            "Measured current retention behavior across tracked repositories."
        ],
        "options": [
            {
                "label": "Keep 30 days",
                "description": "Bounds disk usage and matches current defaults.",
            },
            {
                "label": "Extend to 90 days",
                "description": "Keeps longer history with slightly more storage cost.",
            },
        ],
        "recommendation": {
            "option": 1,
            "reason": "Current default covers normal release cycles.",
            "strength": "medium",
        },
        "uncertainty": None,
        "blocking": blocking,
        "allow_free_text": True,
    }
    if owner is not None:
        payload["owner"] = owner
    if finding_ids is not None:
        payload["finding_ids"] = list(finding_ids)
    if carrier is not None:
        payload["carrier"] = list(carrier)
    if carrier_evidence is not None:
        payload["carrier_evidence"] = carrier_evidence
    if carrier_declined is not None:
        payload["carrier_declined"] = carrier_declined
    return payload


# --------------------------------------------------------------------------------------
# E-01 / V-01: Unified adapter across plan, spec (numbered legacy fallback), and backlog
# --------------------------------------------------------------------------------------


def test_unified_adapter_plan_both_formats_and_v2_supersedes_legacy(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    legacy_oq_md = (
        "### OQ-01: Legacy blocking question superseded by v2\n\n"
        "- Blocking: yes\n"
        "- Status: open\n"
        "- Owner: legacy author\n"
        "- Resolution or deferral rationale:\n\n"
        "### OQ-02: Legacy open question preserved\n\n"
        "- Blocking: no\n"
        "- Status: open\n"
        "- Owner: plan author\n"
        "- Resolution or deferral rationale:\n"
        "- Carrier: bk0001\n"
    )
    plan_path = _create_plan(repo, id6="pl0101", open_questions_body=legacy_oq_md)
    _create_backlog(repo, id6="bk0001")

    # Add v2 OQ-01 (supersedes legacy OQ-01) and resolve it.
    oq.add_question(
        repo,
        "pl0101",
        _v2_payload("pl0101", qid="OQ-01", blocking=True, owner="plan author"),
        actor="test",
    )
    oq.resolve_question(
        repo,
        "pl0101",
        "OQ-01",
        answer="Keep 30 days",
        reason="Matches compliance retention window.",
        resolved_by="user",
        actor="test",
    )

    # Add v2 OQ-03 and defer it with carrier fields.
    oq.add_question(
        repo,
        "pl0101",
        _v2_payload("pl0101", qid="OQ-03", blocking=False, owner="plan author"),
        actor="test",
    )
    oq.defer_question(
        repo,
        "pl0101",
        "OQ-03",
        trigger="Revisit after release 1.0.",
        carrier=["bk0001"],
        actor="test",
    )

    # Add v2 OQ-04 open blocking with mixed-case finding_ids.
    oq.add_question(
        repo,
        "pl0101",
        _v2_payload(
            "pl0101",
            qid="OQ-04",
            blocking=True,
            owner="plan author",
            finding_ids=["F-3", "Pr-MixedCase"],
        ),
        actor="test",
    )

    text = plan_path.read_text(encoding="utf-8")
    unified = oq.unified_open_questions(repo, plan_path, text)
    by_id = {entry["id"]: entry for entry in unified}

    assert set(by_id.keys()) == {"OQ-01", "OQ-02", "OQ-03", "OQ-04"}

    # OQ-01 was replaced by v2 resolved entry.
    q1 = by_id["OQ-01"]
    assert q1["format"] == "v2"
    assert q1["Status"] == "resolved"
    assert q1["Blocking"] == "yes"
    assert q1["line"] == "0"
    assert q1["source_path"] == ".aw/records/meta/pl0101.jsonl"
    assert q1["heading"] == "Choose the retention window for audit entries."
    assert "Keep 30 days" in q1["Resolution or deferral rationale"]
    assert (
        "Matches compliance retention window." in q1["Resolution or deferral rationale"]
    )

    # OQ-02 stayed legacy with original line number and heading line.
    q2 = by_id["OQ-02"]
    assert q2["format"] == "legacy"
    assert int(q2["line"]) > 0
    assert q2["heading"] == "### OQ-02: Legacy open question preserved"
    assert q2["Carrier"] == "bk0001"

    # OQ-03 deferred v2 entry populated defer_trigger and Carrier.
    q3 = by_id["OQ-03"]
    assert q3["format"] == "v2"
    assert q3["Status"] == "deferred"
    assert q3["Blocking"] == "no"
    assert q3["Resolution or deferral rationale"] == "Revisit after release 1.0."
    assert q3["Carrier"] == "bk0001"

    # OQ-04 open v2 entry preserved exact case of Finding.
    q4 = by_id["OQ-04"]
    assert q4["format"] == "v2"
    assert q4["Status"] == "open"
    assert q4["Blocking"] == "yes"
    assert q4["Finding"] == "F-3, Pr-MixedCase"
    assert q4["Resolution or deferral rationale"] == ""


@pytest.mark.core
def test_unified_adapter_spec_numbered_legacy_fallback_and_v2(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    spec_body = (
        "## 1. Scope\n\n"
        "Spec with numbered legacy open questions.\n\n"
        "## 10. Open questions\n\n"
        "### OQ-01: Should legacy headings fall back cleanly?\n\n"
        "- Blocking: yes\n"
        "- Status: open\n\n"
        "### RQ-02: Already settled question\n\n"
        "- Blocking: no\n"
        "- Status: resolved\n"
    )
    spec_path = _create_spec(repo, id6="sp0101", body=spec_body)
    oq.add_question(
        repo,
        "sp0101",
        _v2_payload("sp0101", qid="OQ-03", blocking=False, owner="spec author"),
        actor="test",
    )

    text = spec_path.read_text(encoding="utf-8")
    unified = oq.unified_open_questions(repo, spec_path, text)
    by_id = {entry["id"]: entry for entry in unified}

    assert set(by_id.keys()) == {"OQ-01", "RQ-02", "OQ-03"}
    assert by_id["OQ-01"]["format"] == "legacy"
    assert by_id["OQ-01"]["Blocking"] == "yes"
    assert by_id["OQ-01"]["Status"] == "open"
    assert by_id["RQ-02"]["format"] == "legacy"
    assert by_id["RQ-02"]["Status"] == "resolved"
    assert by_id["OQ-03"]["format"] == "v2"
    assert by_id["OQ-03"]["source_path"] == ".aw/records/meta/sp0101.jsonl"


@pytest.mark.core
def test_unified_adapter_backlog_both_formats_and_no_log_fallback(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    bk_body = (
        "## Open questions\n\n"
        "### OQ-01: Legacy backlog question\n\n"
        "- Blocking: no\n"
        "- Status: open\n"
        "- Owner: maintainer\n"
    )
    bk_path = _create_backlog(repo, id6="bk0101", body=bk_body)
    oq.add_question(
        repo,
        "bk0101",
        _v2_payload("bk0101", qid="OQ-02", blocking=True, owner="maintainer"),
        actor="test",
    )

    text = bk_path.read_text(encoding="utf-8")
    unified = oq.unified_open_questions(repo, bk_path, text)
    by_id = {entry["id"]: entry for entry in unified}
    assert set(by_id.keys()) == {"OQ-01", "OQ-02"}
    assert by_id["OQ-01"]["format"] == "legacy"
    assert by_id["OQ-02"]["format"] == "v2"

    # When repo_root is None or artifact has no metadata log, returns legacy only and never raises.
    legacy_only = oq.unified_open_questions(None, bk_path, text)
    assert [e["id"] for e in legacy_only] == ["OQ-01"]
    assert legacy_only[0]["format"] == "legacy"

    unlogged_path = tmp_path / "unlogged.ipd.md"
    unlogged_path.write_text(
        _conforming_plan_body(
            open_questions_body=(
                "### OQ-01: Unlogged fixture question\n\n"
                "- Blocking: no\n"
                "- Status: open\n"
                "- Owner: author\n"
            )
        ),
        encoding="utf-8",
    )
    fixture_res = oq.unified_open_questions(
        repo, unlogged_path, unlogged_path.read_text(encoding="utf-8")
    )
    assert [e["id"] for e in fixture_res] == ["OQ-01"]
    assert fixture_res[0]["format"] == "legacy"


@pytest.mark.core
def test_unified_adapter_falls_back_to_history_when_cache_unavailable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path)
    plan_path = _create_plan(repo, id6="pl0102")
    oq.add_question(
        repo,
        "pl0102",
        _v2_payload("pl0102", qid="OQ-01", blocking=True, owner="plan author"),
        actor="test",
    )

    def _boom(**_kwargs: Any) -> Any:
        raise RuntimeError("cache unavailable")

    monkeypatch.setattr(meta, "open_question_rows", _boom)
    unified = oq.unified_open_questions(
        repo, plan_path, plan_path.read_text(encoding="utf-8")
    )
    assert len(unified) == 1
    assert unified[0]["id"] == "OQ-01"
    assert unified[0]["format"] == "v2"
    assert unified[0]["source_path"] == ".aw/records/meta/pl0102.jsonl"


# --------------------------------------------------------------------------------------
# E-02 / V-02: ipd_lint and aw specs check
# --------------------------------------------------------------------------------------


def test_ipd_lint_ownerless_v2_matches_markdown_code_and_names_log(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    md_plan = _create_plan(
        repo,
        id6="pl0201",
        status="to-review",
        readiness=None,
        open_questions_body=(
            "### OQ-01: Deferred without owner\n\n"
            "- Blocking: no\n"
            "- Status: deferred\n"
            "- Owner: none\n"
            "- Resolution or deferral rationale: Revisit next sprint.\n"
        ),
    )
    v2_plan = _create_plan(
        repo,
        id6="pl0202",
        status="to-review",
        readiness=None,
    )
    oq.add_question(
        repo,
        "pl0202",
        _v2_payload("pl0202", qid="OQ-01", blocking=False, owner=None),
        actor="test",
    )
    oq.defer_question(
        repo,
        "pl0202",
        "OQ-01",
        trigger="Revisit next sprint.",
        actor="test",
    )

    rc_md, out_md, _ = _run_cli(["ipd", "lint", str(md_plan)])
    rc_v2, out_v2, _ = _run_cli(["ipd", "lint", str(v2_plan)])
    assert rc_md == 1
    assert rc_v2 == 1

    res_md = ipd_lint.lint_file(md_plan, checkpoint="author")
    res_v2 = ipd_lint.lint_file(v2_plan, checkpoint="author")
    md_oq_diags = [d for d in res_md.diagnostics if d.code == ipd_lint.C_OQ]
    v2_oq_diags = [d for d in res_v2.diagnostics if d.code == ipd_lint.C_OQ]
    assert len(md_oq_diags) == 1
    assert len(v2_oq_diags) == 1
    assert md_oq_diags[0].code == v2_oq_diags[0].code == "IPD-Q501"
    assert (
        "a deferred question requires Blocking: no, an owner or trigger, and a rationale"
        in md_oq_diags[0].message
    )
    assert (
        "a deferred question requires Blocking: no, an owner or trigger, and a rationale"
        in v2_oq_diags[0].message
    )
    assert "OQ-01" in v2_oq_diags[0].message
    assert ".aw/records/meta/pl0202.jsonl" in v2_oq_diags[0].message
    assert "IPD-Q501" in out_md
    assert "IPD-Q501" in out_v2
    assert ".aw/records/meta/pl0202.jsonl" in out_v2


def test_ipd_lint_pre_execution_fails_on_unresolved_blocking_v2(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    plan_path = _create_plan(
        repo,
        id6="pl0203",
        status="approved",
        approval="2026-12-06, human: approved",
        readiness="go-pending-approval",
    )
    oq.add_question(
        repo,
        "pl0203",
        _v2_payload("pl0203", qid="OQ-01", blocking=True, owner="plan author"),
        actor="test",
    )

    rc, out, _ = _run_cli(["ipd", "lint", "--phase", "pre-execution", str(plan_path)])
    assert rc == 1
    res = ipd_lint.lint_file(plan_path, checkpoint="pre-execution")
    codes = {d.code for d in res.diagnostics}
    assert ipd_lint.C_OQ in codes
    assert ipd_lint.C_CHECKPOINT in codes
    for d in res.diagnostics:
        if d.code in (ipd_lint.C_OQ, ipd_lint.C_CHECKPOINT):
            assert "OQ-01" in d.message
            assert ".aw/records/meta/pl0203.jsonl" in d.message
    assert ".aw/records/meta/pl0203.jsonl" in out

    # Resolving the v2 question clears pre-execution.
    oq.resolve_question(
        repo,
        "pl0203",
        "OQ-01",
        answer="Keep 30 days",
        reason="Maintainer confirmed.",
        resolved_by="user",
        actor="test",
    )
    rc_after, _, _ = _run_cli(
        ["ipd", "lint", "--phase", "pre-execution", str(plan_path)]
    )
    assert rc_after == 0


def test_ipd_lint_review_finalize_and_pre_transition_see_v2_escalation_and_carrier(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    _create_backlog(repo, id6="bk0201", status="open")
    plan_path = _create_plan(
        repo,
        id6="pl0204",
        status="reviewed",
        readiness="no-go",
    )
    _write_review_for_plan(repo, subject_id6="pl0204", finding_id="F-3")

    # Without v2 escalation, review-finalize reports check.review-finding-unescalated.
    res_before = ipd_lint.lint_file(plan_path, checkpoint="review-finalize")
    assert any(
        d.code == "check.review-finding-unescalated" for d in res_before.diagnostics
    )

    # Adding a blocking v2 question naming F-3 clears check.review-finding-unescalated.
    oq.add_question(
        repo,
        "pl0204",
        _v2_payload(
            "pl0204",
            qid="OQ-01",
            blocking=True,
            owner="plan author",
            finding_ids=["F-3"],
        ),
        actor="test",
    )
    res_esc = ipd_lint.lint_file(plan_path, checkpoint="review-finalize")
    assert not any(
        d.code == "check.review-finding-unescalated" for d in res_esc.diagnostics
    )

    # Adding an uncarried deferred v2 question triggers check.ipd-uncarried-obligation
    # at review-finalize and pre-transition.
    oq.add_question(
        repo,
        "pl0204",
        _v2_payload("pl0204", qid="OQ-02", blocking=False, owner="plan author"),
        actor="test",
    )
    oq.defer_question(
        repo,
        "pl0204",
        "OQ-02",
        trigger="Revisit later.",
        actor="test",
    )
    res_rf = ipd_lint.lint_file(plan_path, checkpoint="review-finalize")
    assert any(d.code == "check.ipd-uncarried-obligation" for d in res_rf.diagnostics)

    # Also test pre-transition on an approved, performed, passed plan with uncarried deferred v2.
    plan_pt = _create_plan(
        repo,
        id6="pl0205",
        status="approved",
        approval="2026-12-06, human: approved",
        readiness="go-pending-approval",
        e_state="performed",
        v_result="pass",
        v_evidence="1 passed in 0.1s",
    )
    oq.add_question(
        repo,
        "pl0205",
        _v2_payload("pl0205", qid="OQ-01", blocking=False, owner="plan author"),
        actor="test",
    )
    oq.defer_question(
        repo,
        "pl0205",
        "OQ-01",
        trigger="Revisit later.",
        actor="test",
    )
    rc_pt, out_pt, _ = _run_cli(
        ["ipd", "lint", "--phase", "pre-transition", str(plan_pt)]
    )
    assert rc_pt == 1
    assert "check.ipd-uncarried-obligation" in out_pt


def test_specs_check_reports_malformed_v2_log_and_ownerless_blocking_v2_and_ignores_legacy(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)

    # Spec 1: Legacy Markdown open questions without Owner -> clean.
    spec_legacy = _create_spec(
        repo,
        id6="sp0201",
        status="draft",
        body=(
            "## 1. Scope\n\nLegacy spec.\n\n"
            "## 10. Open questions\n\n"
            "### OQ-01: Legacy spec question with no owner bullet\n\n"
            "- Blocking: yes\n"
            "- Status: open\n"
        ),
    )
    rc_leg, out_leg, _ = _run_cli(
        ["specs", "check", "--dir", str(repo), str(spec_legacy)]
    )
    assert rc_leg == 0, out_leg

    # Spec 2: Hand-appended malformed v2 log -> detected via include_invalid=True, exit 1.
    spec_corrupt = _create_spec(repo, id6="sp0202", status="draft")
    log_corrupt = repo / ".aw" / "records" / "meta" / "sp0202.jsonl"
    with log_corrupt.open("a", encoding="utf-8") as fh:
        fh.write(
            json.dumps(
                {
                    "v": 1,
                    "seq": 99,
                    "append": 99,
                    "at": "2026-12-06T12:05:00Z",
                    "actor": {"tool": "hand-edit"},
                    "op": "oq_open",
                    "qid": "OQ-01",
                    "question": {"schema": "aw.question/v2", "qid": "OQ-01"},
                }
            )
            + "\n"
        )
    rc_bad, out_bad, _ = _run_cli(
        ["specs", "check", "--dir", str(repo), str(spec_corrupt)]
    )
    assert rc_bad == 1, out_bad
    assert ".aw/records/specs/" in out_bad
    assert str(repo) not in out_bad  # repo-relative location only

    # Spec 3: Ownerless blocking v2 question -> exit 1 with IPD-Q501 naming qid and log path.
    spec_blocking = _create_spec(repo, id6="sp0203", status="draft")
    oq.add_question(
        repo,
        "sp0203",
        _v2_payload("sp0203", qid="OQ-01", blocking=True, owner=None),
        actor="test",
    )
    rc_blk, out_blk, _ = _run_cli(
        ["specs", "check", "--dir", str(repo), str(spec_blocking)]
    )
    assert rc_blk == 1, out_blk
    assert "IPD-Q501" in out_blk
    assert "OQ-01" in out_blk
    assert ".aw/records/meta/sp0203.jsonl" in out_blk

    # Resolving the blocking v2 question makes the spec pass aw specs check.
    oq.resolve_question(
        repo,
        "sp0203",
        "OQ-01",
        answer="Keep 30 days",
        reason="Confirmed.",
        resolved_by="user",
        actor="test",
    )
    rc_ok, out_ok, _ = _run_cli(
        ["specs", "check", "--dir", str(repo), str(spec_blocking)]
    )
    assert rc_ok == 0, out_ok

    # Spec 4: Ownerless deferred v2 question -> exit 1 with IPD-Q501 naming qid and log path.
    spec_deferred = _create_spec(repo, id6="sp0204", status="draft")
    oq.add_question(
        repo,
        "sp0204",
        _v2_payload("sp0204", qid="OQ-01", blocking=False, owner=None),
        actor="test",
    )
    oq.defer_question(
        repo,
        "sp0204",
        "OQ-01",
        trigger="Revisit after v1.",
        actor="test",
    )
    rc_def, out_def, _ = _run_cli(
        ["specs", "check", "--dir", str(repo), str(spec_deferred)]
    )
    assert rc_def == 1, out_def
    assert "IPD-Q501" in out_def
    assert "OQ-01" in out_def
    assert ".aw/records/meta/sp0204.jsonl" in out_def


# --------------------------------------------------------------------------------------
# E-03 / V-03: approval_refusals, is_plan_review_approved, and recheck_conditions
# --------------------------------------------------------------------------------------


def test_ipd_set_approved_and_specs_set_approved_gate_on_v2_questions(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)

    # Plan approval: refuses with qid and heading, allows --allow-open-questions, passes after resolve.
    plan_a = _create_plan(repo, id6="pl0301", status="reviewed")
    oq.add_question(
        repo,
        "pl0301",
        _v2_payload(
            "pl0301",
            qid="OQ-01",
            blocking=True,
            subject_and_purpose="Decide cache eviction threshold.\nExtra paragraph.",
        ),
        actor="test",
    )
    rc_ref, out_ref, err_ref = _run_cli(
        ["ipd", "set", "approved", "pl0301", "--by-human", "--dir", str(repo)]
    )
    combined_ref = out_ref + err_ref
    assert rc_ref == 1, combined_ref
    assert "OQ-01" in combined_ref
    assert "Decide cache eviction threshold." in combined_ref

    rc_ov, out_ov, err_ov = _run_cli(
        [
            "ipd",
            "set",
            "approved",
            "pl0301",
            "--by-human",
            "--allow-open-questions",
            "--dir",
            str(repo),
        ]
    )
    assert rc_ov == 0, out_ov + err_ov

    plan_b = _create_plan(repo, id6="pl0302", status="reviewed")
    oq.add_question(
        repo,
        "pl0302",
        _v2_payload("pl0302", qid="OQ-01", blocking=True),
        actor="test",
    )
    oq.resolve_question(
        repo,
        "pl0302",
        "OQ-01",
        answer="Keep 30 days",
        reason="Decided.",
        resolved_by="user",
        actor="test",
    )
    rc_res, out_res, err_res = _run_cli(
        ["ipd", "set", "approved", "pl0302", "--by-human", "--dir", str(repo)]
    )
    assert rc_res == 0, out_res + err_res
    assert plan_a.exists() and plan_b.exists()

    # Spec approval: same behavior for aw specs set approved.
    spec_a = _create_spec(repo, id6="sp0301", status="reviewed")
    oq.add_question(
        repo,
        "sp0301",
        _v2_payload(
            "sp0301",
            qid="OQ-01",
            blocking=True,
            subject_and_purpose="Confirm public CLI flag name.\nMore context.",
        ),
        actor="test",
    )
    rc_sref, out_sref, err_sref = _run_cli(
        ["specs", "set", "approved", "sp0301", "--by-human", "--dir", str(repo)]
    )
    combined_sref = out_sref + err_sref
    assert rc_sref == 1, combined_sref
    assert "OQ-01" in combined_sref
    assert "Confirm public CLI flag name." in combined_sref

    rc_sov, out_sov, err_sov = _run_cli(
        [
            "specs",
            "set",
            "approved",
            "sp0301",
            "--by-human",
            "--allow-open-questions",
            "--dir",
            str(repo),
        ]
    )
    assert rc_sov == 0, out_sov + err_sov

    spec_b = _create_spec(repo, id6="sp0302", status="reviewed")
    oq.add_question(
        repo,
        "sp0302",
        _v2_payload("sp0302", qid="OQ-01", blocking=True),
        actor="test",
    )
    oq.resolve_question(
        repo,
        "sp0302",
        "OQ-01",
        answer="Keep 30 days",
        reason="Maintainer decided.",
        resolved_by="user",
        actor="test",
    )
    rc_sres, out_sres, err_sres = _run_cli(
        ["specs", "set", "approved", "sp0302", "--by-human", "--dir", str(repo)]
    )
    assert rc_sres == 0, out_sres + err_sres
    assert not spec_a.exists()  # moved from reviewed/ to approved/
    assert not spec_b.exists()


def test_resolved_v2_supersedes_legacy_blocking_block(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    plan_path = _create_plan(
        repo,
        id6="pl0303",
        status="reviewed",
        open_questions_body=(
            "### OQ-01: Legacy unresolved blocking question\n\n"
            "- Blocking: yes\n"
            "- Status: open\n"
            "- Owner: plan author\n"
            "- Resolution or deferral rationale:\n"
        ),
    )

    # Before v2 resolution, legacy block prevents approval.
    assert pr.unresolved_blocking_questions(
        repo, plan_path, plan_path.read_text(encoding="utf-8")
    ) == [("OQ-01", "Legacy unresolved blocking question")]

    # Add and resolve v2 OQ-01 on the same qid -> supersedes legacy block.
    oq.add_question(
        repo,
        "pl0303",
        _v2_payload("pl0303", qid="OQ-01", blocking=True),
        actor="test",
    )
    oq.resolve_question(
        repo,
        "pl0303",
        "OQ-01",
        answer="Keep 30 days",
        reason="Superseded via v2 resolution.",
        resolved_by="user",
        actor="test",
    )
    assert (
        pr.unresolved_blocking_questions(
            repo, plan_path, plan_path.read_text(encoding="utf-8")
        )
        == []
    )
    rc, out, err = _run_cli(
        ["ipd", "set", "approved", "pl0303", "--by-human", "--dir", str(repo)]
    )
    assert rc == 0, out + err


def test_is_plan_review_approved_and_recheck_conditions_see_blocking_v2(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    plan_path = _create_plan(
        repo,
        id6="pl0304",
        status="reviewed",
        readiness="go-pending-approval",
    )
    # Initially attested go-pending-approval with no blocking questions -> True.
    assert pr.is_plan_review_approved(plan_path) is True

    # Adding a blocking v2 question after review flips is_plan_review_approved to False.
    oq.add_question(
        repo,
        "pl0304",
        _v2_payload(
            "pl0304",
            qid="OQ-01",
            blocking=True,
            subject_and_purpose="Approve post-review schema tweak.",
        ),
        actor="test",
    )
    assert pr.is_plan_review_approved(plan_path) is False

    # recheck_conditions Condition 1 lists the blocking v2 question.
    recheck = pr.recheck_conditions(repo, plan_path)
    c1 = recheck.conditions[0]
    assert c1.name == pr.C_BLOCKING_QUESTION
    assert c1.holds is True
    assert "OQ-01" in c1.reason
    assert "Approve post-review schema tweak." in c1.reason

    # Resolving the v2 question clears both is_plan_review_approved and Condition 1.
    oq.resolve_question(
        repo,
        "pl0304",
        "OQ-01",
        answer="Keep 30 days",
        reason="Approved.",
        resolved_by="user",
        actor="test",
    )
    assert pr.is_plan_review_approved(plan_path) is True
    recheck_after = pr.recheck_conditions(repo, plan_path)
    assert recheck_after.conditions[0].holds is False


# --------------------------------------------------------------------------------------
# E-04 / V-04: Escalation, carrier, reverse lookup, and --stale-findings
# --------------------------------------------------------------------------------------


def test_check_review_finding_unescalated_satisfied_by_v2_blocking_question(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    plan_path = _create_plan(repo, id6="pl0401", status="reviewed", readiness="no-go")
    _write_review_for_plan(repo, subject_id6="pl0401", finding_id="F-3")

    # Without escalation -> aw check reports check.review-finding-unescalated.
    drifts_before = ce.evaluate_review_finding_escalation(
        repo, plan_path=plan_path, plan_text=plan_path.read_text(encoding="utf-8")
    )
    assert any(d.rule == "check.review-finding-unescalated" for d in drifts_before)

    # A non-blocking v2 question naming F-3 does NOT satisfy escalation.
    oq.add_question(
        repo,
        "pl0401",
        _v2_payload(
            "pl0401",
            qid="OQ-01",
            blocking=False,
            finding_ids=["F-3"],
        ),
        actor="test",
    )
    drifts_nonblocking = ce.evaluate_review_finding_escalation(
        repo, plan_path=plan_path, plan_text=plan_path.read_text(encoding="utf-8")
    )
    assert any(d.rule == "check.review-finding-unescalated" for d in drifts_nonblocking)

    # A blocking v2 question naming F-3 satisfies check.review-finding-unescalated.
    oq.add_question(
        repo,
        "pl0401",
        _v2_payload(
            "pl0401",
            qid="OQ-02",
            blocking=True,
            finding_ids=["F-3"],
        ),
        actor="test",
    )
    drifts_after = ce.evaluate_review_finding_escalation(
        repo, plan_path=plan_path, plan_text=plan_path.read_text(encoding="utf-8")
    )
    assert drifts_after == []

    # Also verify through `aw check plans --agent`.
    rc, out, _ = _run_cli(["check", "plans", "--agent", "--dir", str(repo)])
    assert "check.review-finding-unescalated" not in out
    assert rc in (0, 1)


def test_check_ipd_uncarried_obligation_and_finished_carrier_on_v2(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    _create_backlog(repo, id6="bk0401", status="open")
    _create_plan(
        repo,
        id6="pl0499",
        status="executed",
        disposition="executed",
        approval="2026-12-06, human: approved",
        e_state="performed",
        v_result="pass",
        v_evidence="ok",
    )

    # Deferred v2 question with NO carrier fields -> raises check.ipd-uncarried-obligation.
    plan_uncarried = _create_plan(repo, id6="pl0402", status="reviewed")
    oq.add_question(
        repo,
        "pl0402",
        _v2_payload("pl0402", qid="OQ-01", blocking=False, owner="plan author"),
        actor="test",
    )
    oq.defer_question(
        repo,
        "pl0402",
        "OQ-01",
        trigger="Revisit next quarter.",
        actor="test",
    )
    drifts = ce.evaluate_durable_carrier(
        repo,
        plan_path=plan_uncarried,
        plan_text=plan_uncarried.read_text(encoding="utf-8"),
    )
    assert any(d.rule == "check.ipd-uncarried-obligation" for d in drifts)

    # Deferred v2 question with live carrier -> clean.
    plan_carried = _create_plan(repo, id6="pl0403", status="reviewed")
    oq.add_question(
        repo,
        "pl0403",
        _v2_payload("pl0403", qid="OQ-01", blocking=False, owner="plan author"),
        actor="test",
    )
    oq.defer_question(
        repo,
        "pl0403",
        "OQ-01",
        trigger="Handled in bk0401.",
        carrier=["bk0401"],
        actor="test",
    )
    assert (
        ce.evaluate_durable_carrier(
            repo,
            plan_path=plan_carried,
            plan_text=plan_carried.read_text(encoding="utf-8"),
        )
        == []
    )

    # Deferred v2 question naming an executed plan as carrier -> check.ipd-carrier-finished-unverified.
    plan_finished = _create_plan(repo, id6="pl0404", status="reviewed")
    oq.add_question(
        repo,
        "pl0404",
        _v2_payload("pl0404", qid="OQ-01", blocking=False, owner="plan author"),
        actor="test",
    )
    oq.defer_question(
        repo,
        "pl0404",
        "OQ-01",
        trigger="Carried by pl0499.",
        carrier=["pl0499"],
        actor="test",
    )
    drifts_fin = ce.evaluate_durable_carrier(
        repo,
        plan_path=plan_finished,
        plan_text=plan_finished.read_text(encoding="utf-8"),
    )
    assert any(d.rule == "check.ipd-carrier-finished-unverified" for d in drifts_fin)

    # Verify via `aw check plans --agent` that uncarried obligation fires on pl0402.
    rc, out, _ = _run_cli(["check", "plans", "--agent", "--dir", str(repo)])
    assert rc == 1
    assert "check.ipd-uncarried-obligation" in out


@pytest.mark.core
def test_find_obligations_carried_by_finds_v2_carrier_absent_from_md_body(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    _create_backlog(repo, id6="bk0455", status="open")
    plan_path = _create_plan(repo, id6="pl0405", status="approved")

    # Confirm bk0455 does not appear anywhere in the plan's Markdown body.
    assert "bk0455" not in plan_path.read_text(encoding="utf-8")

    oq.add_question(
        repo,
        "pl0405",
        _v2_payload(
            "pl0405",
            qid="OQ-01",
            blocking=False,
            subject_and_purpose="Defer metrics export tuning to follow-up backlog.",
            owner="plan author",
        ),
        actor="test",
    )
    oq.defer_question(
        repo,
        "pl0405",
        "OQ-01",
        trigger="Tracked by bk0455.",
        carrier=["bk0455"],
        actor="test",
    )

    found = ce.find_obligations_carried_by(repo, "bk0455")
    assert len(found) == 1
    assert found[0].plan_id6 == "pl0405"
    assert found[0].locator == "OQ-01"
    assert found[0].row_text == "Defer metrics export tuning to follow-up backlog."


def test_recheck_readiness_stale_findings_on_v2_escalation(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    plan_path = _create_plan(repo, id6="pl0406", status="reviewed", readiness="no-go")
    rev_path = _write_review_for_plan(repo, subject_id6="pl0406", finding_id="F-3")

    oq.add_question(
        repo,
        "pl0406",
        _v2_payload(
            "pl0406",
            qid="OQ-01",
            blocking=True,
            owner="plan author",
            finding_ids=["F-3"],
        ),
        actor="test",
    )

    # While OQ-01 is still open, F-3 is NOT stale.
    assert (
        rf.stale_escalated_findings(
            repo, "pl0406", plan_path.read_text(encoding="utf-8"), plan_path=plan_path
        )
        == ()
    )
    rc_open, out_open, _ = _run_cli(
        [
            "ipd",
            "recheck-readiness",
            "pl0406",
            "--stale-findings",
            "--dir",
            str(repo),
        ]
    )
    assert rc_open == 0
    assert "stale-escalation:" not in out_open

    # Resolve OQ-01 -> F-3 is now reported stale by both the function and CLI.
    oq.resolve_question(
        repo,
        "pl0406",
        "OQ-01",
        answer="Keep 30 days",
        reason="Maintainer answered F-3.",
        resolved_by="user",
        actor="test",
    )
    stale = rf.stale_escalated_findings(
        repo, "pl0406", plan_path.read_text(encoding="utf-8"), plan_path=plan_path
    )
    assert len(stale) == 1
    assert stale[0].finding_id == "F-3"
    assert stale[0].question_id == "OQ-01"
    assert stale[0].question_status == "resolved"

    rc_dry, out_dry, _ = _run_cli(
        [
            "ipd",
            "recheck-readiness",
            "pl0406",
            "--stale-findings",
            "--dir",
            str(repo),
        ]
    )
    assert rc_dry == 0
    assert "stale-escalation:" in out_dry
    assert "F-3" in out_dry
    assert "OQ-01" in out_dry

    # With --apply, appends Round 2 closing F-3 as fixed.
    rc_apply, out_apply, _ = _run_cli(
        [
            "ipd",
            "recheck-readiness",
            "pl0406",
            "--stale-findings",
            "--apply",
            "--dir",
            str(repo),
        ]
    )
    assert rc_apply == 0, out_apply
    doc = rf.parse_review_file(rev_path)
    assert len(doc.rounds) == 2
    assert doc.unresolved_findings() == ()
