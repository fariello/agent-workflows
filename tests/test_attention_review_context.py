"""Behavioral tests for opt-in review context in ``aw attention`` (IPD 99rup-tof18).

Exercises real temporary records across human table, Markdown board (including
``## release-blockers``), ``--format json --details``, ``--json --details``,
compact and verbose ``--agent --details``, legacy and metadata-log review
sources, companion/external records layouts, safety bounds, and read-only
invariants.
"""

from __future__ import annotations

import io
import json
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, Dict, List, Tuple
from unittest import mock

import pytest

from agent_workflows import agent_schema
from agent_workflows import attention as att
from agent_workflows import cli
from agent_workflows import plan_readiness as pr
from agent_workflows import review_findings as rf
from tests.record_builder import RecordBuilder


def _run_cli(argv: List[str]) -> Tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = cli.main(argv)
    return rc, out.getvalue(), err.getvalue()


def _init_project(repo: Path) -> None:
    cfg = repo / ".aw" / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "project.json").write_text(
        json.dumps({"schema_version": 2, "metadata_schema": 2}, indent=2) + "\n",
        encoding="utf-8",
    )
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)


def _snapshot_tree(root: Path) -> Dict[str, bytes]:
    """Snapshot tracked record/config files (excluding ephemeral SQLite cache)."""
    snap: Dict[str, bytes] = {}
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if (
            rel.startswith(".aw/cache/")
            or "/.git/" in f"/{rel}"
            or rel.startswith(".git/")
        ):
            continue
        snap[rel] = p.read_bytes()
    return snap


def _finding(
    fid: str = "PR-001",
    severity: str = "high",
    decision: str = "open",
    finding: str = "Missing boundary check",
    resolution: str = "Needs revision",
) -> rf.Finding:
    return rf.Finding(
        id=fid,
        severity=severity,
        scope="plan",
        area="correctness",
        evidence="agent_workflows/demo.py:10",
        finding=finding,
        remediation_risk="low",
        decision=decision,
        resolution=resolution,
    )


def _oq_block(
    qid: str = "OQ-01",
    heading: str = "Should retries be bounded?",
    blocking: str = "yes",
    status: str = "open",
) -> str:
    return "\n".join(
        [
            f"### {qid}: {heading}",
            "",
            "- Question: Clarify behavior.",
            f"- Blocking: {blocking}",
            f"- Status: {status}",
        ]
    )


def _by_id(payload: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    return {it["id"]: it for it in payload["items"]}


@pytest.mark.core
def test_negative_verdict_gating_finding_and_blocking_oq_all_surfaces_and_readonly(
    tmp_path: Path,
) -> None:
    """Reviewed negative verdict with gating finding and blocking OQ across all surfaces."""
    repo = tmp_path / "repo"
    _init_project(repo)
    rb = RecordBuilder(repo)

    rb.plan(
        id6="neg001",
        set="revset",
        order=1,
        slug="negative-case",
        title="Negative review plan",
        status="reviewed",
        readiness="no-go",
        open_questions=_oq_block(
            "OQ-01", "Choose fallback behavior", blocking="yes", status="open"
        ),
    )
    rb.review(
        "neg001",
        set="revset",
        order=1,
        slug="negative-case",
        verdict="REJECT - NEEDS REPLAN",
        readiness="no-go",
        rounds=[
            rf.Round(
                number=1, findings=(_finding("PR-001", "high", "open"),), decisions=()
            )
        ],
    )
    # Non-applicable sibling plan (go-pending-approval) and non-plan spec
    rb.plan(
        id6="okp002",
        set="revset",
        order=2,
        slug="ready-plan",
        title="Go pending approval plan",
        status="reviewed",
        readiness="go-pending-approval",
    )
    rb.spec(
        id6="spc003",
        set="revset",
        order=1,
        slug="related-spec",
        title="Related spec",
        status="approved",
    )

    # Warm index once before snapshotting read-only files
    rc_warm, _, err_warm = _run_cli(
        ["attention", "--dir", str(repo), "--format", "json"]
    )
    assert rc_warm == 0, err_warm
    before = _snapshot_tree(repo)

    # 1. Default JSON without --details: schema_version 9, mapping_version 1, omits review_context,
    #    and never calls plan_readiness.recheck_conditions or _read_readiness_and_review.
    with (
        mock.patch.object(
            pr,
            "recheck_conditions",
            side_effect=AssertionError("must not read without --details"),
        ),
        mock.patch.object(
            pr,
            "_read_readiness_and_review",
            side_effect=AssertionError("must not read without --details"),
        ),
    ):
        rc_def, out_def, err_def = _run_cli(
            ["attention", "--dir", str(repo), "--format", "json"]
        )
        assert rc_def == 0, err_def
        def_payload = json.loads(out_def)
        assert def_payload["schema_version"] == 9
        assert att.SCHEMA_VERSION == 9
        assert def_payload["mapping_version"] == 1
        assert def_payload["valid"] is True
        for item in def_payload["items"]:
            assert "review_context" not in item

        # Default human and agent views also make zero review-context reads
        rc_h0, out_h0, _ = _run_cli(["attention", "--dir", str(repo), "--no-color"])
        assert rc_h0 == 0
        assert "review-verdict:" not in out_h0
        rc_a0, out_a0, _ = _run_cli(["attention", "--dir", str(repo), "--agent"])
        assert rc_a0 == 0
        rec_a0 = json.loads(out_a0.strip())
        assert not any("review-context" in str(ev) for ev in rec_a0.get("evidence", []))

    # 2. --format json --details AND --json --details
    for flag_set in (["--format", "json", "--details"], ["--json", "--details"]):
        rc, out, err = _run_cli(["attention", "--dir", str(repo), *flag_set])
        assert rc == 0, err
        payload = json.loads(out)
        assert payload["schema_version"] == 9
        assert payload["mapping_version"] == 1
        assert payload["valid"] is True

        items_map = _by_id(payload)
        neg = items_map["neg001"]
        assert neg["attention_class"] == "ready"
        assert neg["native_status"] == "reviewed"
        assert neg["readiness"] == "no-go"

        rc_obj = neg["review_context"]
        assert rc_obj is not None
        assert rc_obj["version"] == 1
        assert rc_obj["verdict"] == "REJECT - NEEDS REPLAN"
        conds = rc_obj["conditions"]
        assert [c["code"] for c in conds] == [
            pr.C_BLOCKING_QUESTION,
            pr.C_GATING_FINDING,
            pr.C_NEGATIVE_VERDICT,
        ]
        assert [c["state"] for c in conds] == ["holding", "holding", "holding"]
        assert "OQ-01" in conds[0]["reason"]
        assert "PR-001" in conds[1]["reason"]
        assert "revise or replace" in conds[2]["reason"].lower()
        assert "new review" in conds[2]["reason"].lower()
        assert "--apply" not in conds[2]["reason"]
        assert rc_obj["refusals"]
        assert rc_obj["stale_reasons"] == []
        assert rc_obj["inspection_command"] == "aw ipd recheck-readiness neg001"

        # Non-applicable items carry null review_context
        assert items_map["okp002"]["review_context"] is None
        assert items_map["spc003"]["review_context"] is None

    # 3. Table view (--color --details and --cols --details)
    rc_t, out_t, err_t = _run_cli(
        [
            "attention",
            "--dir",
            str(repo),
            "--cols",
            "type,id,status,readiness",
            "--details",
        ]
    )
    assert rc_t == 0, err_t
    assert "review-verdict: REJECT - NEEDS REPLAN" in out_t
    assert "review-condition: unresolved-blocking-question (holding):" in out_t
    assert "review-condition: unresolved-gating-finding (holding):" in out_t
    assert "review-condition: negative-review-verdict (holding):" in out_t
    assert "review-refusal:" in out_t
    assert "review-inspect: aw ipd recheck-readiness neg001" in out_t

    # 4. Markdown board view (--no-color --details, --format markdown --details, --desc, -desc)
    rc_md, out_md, err_md = _run_cli(
        ["attention", "--dir", str(repo), "--format", "markdown", "--details"]
    )
    assert rc_md == 0, err_md
    assert "review-verdict: REJECT - NEEDS REPLAN" in out_md
    assert "review-condition: unresolved-gating-finding (holding):" in out_md
    assert "review-inspect: aw ipd recheck-readiness neg001" in out_md

    for alias in ("--desc", "-desc"):
        rc_al, out_al, err_al = _run_cli(
            ["attention", "--dir", str(repo), "--format", "markdown", alias]
        )
        assert rc_al == 0, err_al
        assert out_al == out_md

    # 5. Compact --agent --details
    rc_ac, out_ac, err_ac = _run_cli(
        ["attention", "--dir", str(repo), "--agent", "--details"]
    )
    assert rc_ac == 0, err_ac
    rec_ac = json.loads(out_ac.strip())
    assert agent_schema.validate_agent_record(rec_ac) == []
    assert rec_ac["outcome"] == "clean"
    assert rec_ac["findings"] == 0
    assert "review-context-plans:1" in rec_ac["evidence"]
    # No redundant stripped structured tokens in compact mode
    assert "review-context" not in rec_ac["evidence"]
    assert rec_ac["next"] == "aw attention --agent --verbose --details"

    # 6. Verbose --agent --verbose --details
    rc_av, out_av, err_av = _run_cli(
        ["attention", "--dir", str(repo), "--agent", "--verbose", "--details"]
    )
    assert rc_av == 0, err_av
    rec_av = json.loads(out_av.strip())
    assert agent_schema.validate_agent_record(rec_av) == []
    rc_ev = [e for e in rec_av["evidence"] if e.get("key") == "review-context"]
    assert len(rc_ev) == 1
    assert rc_ev[0]["value"]["id"] == "neg001"
    assert rc_ev[0]["value"]["review_context"]["verdict"] == "REJECT - NEEDS REPLAN"
    assert rc_ev[0]["value"]["review_context"]["version"] == 1

    # 7. Read-only invariant: zero tracked files mutated or created
    after = _snapshot_tree(repo)
    assert after == before


@pytest.mark.core
def test_neutral_verdict_resolved_question_and_clean_typed_review(
    tmp_path: Path,
) -> None:
    """Neutral verdict with resolved OQ and fixed findings reports all three conditions clear."""
    repo = tmp_path / "repo"
    _init_project(repo)
    rb = RecordBuilder(repo)

    rb.plan(
        id6="neu001",
        set="neuset",
        order=1,
        slug="neutral-resolved",
        title="Neutral verdict plan",
        status="reviewed",
        readiness="no-go",
        open_questions=_oq_block(
            "OQ-01", "Already answered question", blocking="yes", status="resolved"
        ),
    )
    rb.review(
        "neu001",
        set="neuset",
        order=1,
        slug="neutral-resolved",
        verdict="REVIEWED - OPEN QUESTIONS",
        readiness="no-go",
        rounds=[
            rf.Round(
                number=1,
                findings=(
                    _finding("PR-001", "high", "fixed", resolution="Fixed in round 1"),
                ),
                decisions=(),
            )
        ],
    )

    rc, out, err = _run_cli(
        ["attention", "--dir", str(repo), "--format", "json", "--details"]
    )
    assert rc == 0, err
    payload = json.loads(out)
    item = _by_id(payload)["neu001"]
    rc_obj = item["review_context"]
    assert rc_obj["verdict"] == "REVIEWED - OPEN QUESTIONS"
    assert [(c["code"], c["state"]) for c in rc_obj["conditions"]] == [
        (pr.C_BLOCKING_QUESTION, "clear"),
        (pr.C_GATING_FINDING, "clear"),
        (pr.C_NEGATIVE_VERDICT, "clear"),
    ]
    assert rc_obj["refusals"] == []
    assert rc_obj["inspection_command"] == "aw ipd recheck-readiness neu001"


@pytest.mark.core
def test_missing_malformed_disabled_failed_lookup_and_unreadable_sources(
    tmp_path: Path,
) -> None:
    """Missing review, malformed review, disabled gate, lookup failure, and unreadable plan."""
    repo = tmp_path / "repo"
    _init_project(repo)
    rb = RecordBuilder(repo)

    # Plan A: no review history and no typed review file at all (history=[] avoids RecordBuilder's default APPROVE review)
    rb.plan(
        id6="mis001",
        set="edge",
        order=1,
        slug="missing-review",
        title="Missing review data",
        status="reviewed",
        readiness="no-go",
        history=[],
    )

    # Plan B: neutral review verdict in metadata log, but NO typed .review.md file
    rb.plan(
        id6="not002",
        set="edge",
        order=2,
        slug="no-typed-review",
        title="No typed review file",
        status="reviewed",
        readiness="no-go",
        history=[
            {
                "op": "review",
                "round": 1,
                "review_kind": "gate",
                "verdict": "REVIEWED - OPEN QUESTIONS",
                "readiness": "no-go",
                "observed_day": "2026-12-11",
                "reviewer": "tester",
                "message": "REVIEWED - OPEN QUESTIONS",
            }
        ],
    )

    # Plan C: malformed typed review file (bad severity + wrong column count)
    rb.plan(
        id6="mal003",
        set="edge",
        order=3,
        slug="malformed-review",
        title="Malformed review file",
        status="reviewed",
        readiness="no-go",
    )
    mal_rev = rb.review(
        "mal003",
        set="edge",
        order=3,
        slug="malformed-review",
        verdict="REVIEWED - OPEN QUESTIONS",
        readiness="no-go",
        rounds=[
            rf.Round(
                number=1, findings=(_finding("PR-001", "high", "fixed"),), decisions=()
            )
        ],
    )
    assert isinstance(mal_rev, Path)
    mal_rev.write_text(
        mal_rev.read_text(encoding="utf-8") + "| PR-999 | BOGUS_SEV | broken-row |\n",
        encoding="utf-8",
    )

    # Plan D: review record with unrecognized verdict token (legacy history line)
    rb.plan(
        id6="unk004",
        set="edge",
        order=4,
        slug="unknown-verdict",
        title="Unrecognized verdict",
        status="reviewed",
        readiness="no-go",
        history=[
            {
                "op": "legacy",
                "line": "- 2026-12-11 /plan-review (tester): MAYBE LATER",
            }
        ],
    )

    rc, out, err = _run_cli(
        ["attention", "--dir", str(repo), "--format", "json", "--details"]
    )
    assert rc == 0, err
    items = _by_id(json.loads(out))

    # Plan A: missing review -> verdict null, findings unknown, verdict unknown
    rc_a = items["mis001"]["review_context"]
    assert rc_a["verdict"] is None
    assert rc_a["conditions"][1]["state"] == "unknown"
    assert rc_a["conditions"][2]["state"] == "unknown"

    # Plan B: missing typed review file -> findings MUST be unknown (never clear)
    rc_b = items["not002"]["review_context"]
    assert rc_b["verdict"] == "REVIEWED - OPEN QUESTIONS"
    assert rc_b["conditions"][1]["state"] == "unknown"
    assert rc_b["conditions"][2]["state"] == "clear"

    # Plan C: malformed typed review -> findings unknown with parse problem, no absolute path
    rc_c = items["mal003"]["review_context"]
    assert rc_c["conditions"][1]["state"] == "unknown"
    assert "REV-P001" in rc_c["conditions"][1]["reason"]
    assert str(repo) not in rc_c["conditions"][1]["reason"]

    # Plan D: unrecognized verdict -> verdict null, negative-review-verdict unknown
    rc_d = items["unk004"]["review_context"]
    assert rc_d["verdict"] is None
    assert rc_d["conditions"][2]["state"] == "unknown"

    # Disabled findings gate ("off") -> findings condition MUST be disabled, never clear
    cfg_path = repo / ".aw" / "config" / "project.json"
    cfg_data = json.loads(cfg_path.read_text(encoding="utf-8"))
    cfg_data["review_findings_gate"] = {"block_at": "off"}
    cfg_path.write_text(json.dumps(cfg_data, indent=2) + "\n", encoding="utf-8")

    rc_dis, out_dis, err_dis = _run_cli(
        ["attention", "--dir", str(repo), "mal003", "--format", "json", "--details"]
    )
    assert rc_dis == 0, err_dis
    rc_c_dis = _by_id(json.loads(out_dis))["mal003"]["review_context"]
    assert rc_c_dis["conditions"][1]["state"] == "disabled"
    assert "off" in rc_c_dis["conditions"][1]["reason"]

    # Re-enable gate and simulate lookup failure via subject_review_records and subject_gating_blocks
    del cfg_data["review_findings_gate"]
    cfg_path.write_text(json.dumps(cfg_data, indent=2) + "\n", encoding="utf-8")

    with mock.patch.object(
        rf, "subject_review_records", side_effect=RuntimeError("review index offline")
    ):
        rc_f1, out_f1, err_f1 = _run_cli(
            ["attention", "--dir", str(repo), "not002", "--format", "json", "--details"]
        )
        assert rc_f1 == 0, err_f1
        rc_b_f1 = _by_id(json.loads(out_f1))["not002"]["review_context"]
        assert rc_b_f1["conditions"][1]["state"] == "unknown"
        assert "review index offline" in rc_b_f1["conditions"][1]["reason"]

    with mock.patch.object(
        rf, "subject_gating_blocks", side_effect=RuntimeError("gating lookup exploded")
    ):
        rc_f2, out_f2, err_f2 = _run_cli(
            ["attention", "--dir", str(repo), "not002", "--format", "json", "--details"]
        )
        assert rc_f2 == 0, err_f2
        rc_b_f2 = _by_id(json.loads(out_f2))["not002"]["review_context"]
        assert rc_b_f2["conditions"][1]["state"] == "unknown"
        assert "gating lookup exploded" in rc_b_f2["conditions"][1]["reason"]

    # Unreadable plan file -> all three conditions unknown with explanation and no absolute path
    unreadable_item = att.Item(
        id="van005",
        path=".aw/records/plans/pending/20261211-edge-05-van005-missing.ipd.md",
        tree="plans",
        native_status="reviewed",
        attention_class="ready",
        gate=None,
        last_history_at=None,
        readiness="no-go",
    )
    unreadable_json = json.loads(
        att.render_json([unreadable_item], [], repo_root=repo, details=True)
    )
    rc_u = unreadable_json["items"][0]["review_context"]
    assert rc_u["verdict"] is None
    assert [c["state"] for c in rc_u["conditions"]] == ["unknown", "unknown", "unknown"]
    assert str(repo) not in json.dumps(rc_u)


def test_terminal_nogo_plan_visibility_and_null_inspection_command(
    tmp_path: Path,
) -> None:
    """Terminal no-go plan has inspection_command=null; hidden terminal plan is not read."""
    repo = tmp_path / "repo"
    _init_project(repo)
    rb = RecordBuilder(repo)

    rb.plan(
        id6="trm001",
        set="termset",
        order=1,
        slug="superseded-nogo",
        title="Superseded no-go plan",
        status="superseded",
        disposition="superseded",
        readiness="no-go",
        history=["- 2026-12-11 /aw-plan-review (tester): REJECT - NEEDS REPLAN"],
    )
    rb.plan(
        id6="liv002",
        set="termset",
        order=2,
        slug="live-ok",
        title="Live plan",
        status="approved",
        readiness="go",
    )

    # Without --all and without direct selector, trm001 is hidden on human view -> never read
    with mock.patch.object(
        pr,
        "recheck_conditions",
        side_effect=AssertionError("hidden terminal plan must not be read"),
    ):
        rc_h, out_h, err_h = _run_cli(
            ["attention", "--dir", str(repo), "--no-color", "--details"]
        )
        assert rc_h == 0, err_h
        assert "trm001" not in out_h

    # Directly selecting trm001 makes it visible -> review_context with inspection_command=null
    rc_j, out_j, err_j = _run_cli(
        ["attention", "--dir", str(repo), "trm001", "--format", "json", "--details"]
    )
    assert rc_j == 0, err_j
    rc_obj = _by_id(json.loads(out_j))["trm001"]["review_context"]
    assert rc_obj is not None
    assert rc_obj["inspection_command"] is None
    assert any("terminal disposition" in r.lower() for r in rc_obj["refusals"])

    rc_md, out_md, err_md = _run_cli(
        ["attention", "--dir", str(repo), "trm001", "--format", "markdown", "--details"]
    )
    assert rc_md == 0, err_md
    assert "review-refusal:" in out_md
    assert "aw ipd recheck-readiness" not in out_md


def test_release_blocking_nogo_plan_in_markdown_board_and_stale_review(
    tmp_path: Path,
) -> None:
    """Release-blocking no-go plan renders review context under ## release-blockers with stale reasons."""
    repo = tmp_path / "repo"
    _init_project(repo)
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"], cwd=repo, check=True
    )
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo, check=True)

    rb = RecordBuilder(repo)
    rb.release(
        id6="rel001",
        set="rel",
        order=1,
        slug="v1",
        title="Release 1.0.0",
        status="planned",
        version="1.0.0",
    )
    plan_path = rb.plan(
        id6="blk001",
        set="relblk",
        order=1,
        slug="blocker-nogo",
        title="Release-blocking no-go plan",
        status="reviewed",
        readiness="no-go",
        blocks_release="next",
        open_questions=_oq_block(
            "OQ-01", "Blocking release decision", blocking="yes", status="open"
        ),
    )
    assert isinstance(plan_path, Path)
    rb.review(
        "blk001",
        set="relblk",
        order=1,
        slug="blocker-nogo",
        verdict="REVIEWED - OPEN QUESTIONS",
        readiness="no-go",
        rounds=[
            rf.Round(
                number=1, findings=(_finding("PR-001", "high", "fixed"),), decisions=()
            )
        ],
    )
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(
        ["git", "commit", "-q", "-m", "plan-review: blk001 REVIEWED - OPEN QUESTIONS"],
        cwd=repo,
        check=True,
    )

    # Answer OQ-01 after review commit so review_stale reports answered-blocking-question
    plan_path.write_text(
        plan_path.read_text(encoding="utf-8").replace(
            "- Status: open", "- Status: resolved"
        ),
        encoding="utf-8",
    )
    pr.clear_review_staleness_cache(repo_root=repo)

    rc_md, out_md, err_md = _run_cli(
        ["attention", "--dir", str(repo), "--format", "markdown", "--details"]
    )
    assert rc_md == 0, err_md
    assert "## release-blockers for 1.0.0 (rel001) (1)" in out_md
    assert "blk001" in out_md
    assert "review-verdict: REVIEWED - OPEN QUESTIONS" in out_md
    assert "review-stale: answered-blocking-question" in out_md
    assert "review-inspect: aw ipd recheck-readiness blk001" in out_md

    rc_j, out_j, err_j = _run_cli(
        ["attention", "--dir", str(repo), "--format", "json", "--details"]
    )
    assert rc_j == 0, err_j
    rc_obj = _by_id(json.loads(out_j))["blk001"]["review_context"]
    assert rc_obj["stale_reasons"] == ["answered-blocking-question"]


def test_unsafe_characters_length_bounds_list_bounds_and_check_clean(
    tmp_path: Path,
) -> None:
    """Control chars, Markdown metacharacters, 300-char line bound, and 20-entry list bound."""
    repo = tmp_path / "repo"
    _init_project(repo)
    rb = RecordBuilder(repo)

    hostile_tail = "X" * 420
    hostile_heading = (
        f"bad \x1b[31mANSI\x1b[0m \x07 \u202e | [link](http://x) ![img](http://y) "
        f"<script> a\\b {hostile_tail}"
    )
    rb.plan(
        id6="saf001",
        when="2026-12-11",
        set="safeset",
        order=1,
        slug="unsafe-text",
        title="Safe plan title",
        status="reviewed",
        readiness="no-go",
        open_questions=_oq_block(
            "OQ-01", hostile_heading, blocking="yes", status="open"
        ),
    )
    rb.review(
        "saf001",
        set="safeset",
        order=1,
        slug="unsafe-text",
        verdict="REJECT - NEEDS REPLAN",
        readiness="no-go",
        rounds=[
            rf.Round(
                number=1, findings=(_finding("PR-001", "high", "open"),), decisions=()
            )
        ],
    )

    # aw attention --check MUST still pass (bounded display truncation is not a check failure)
    rc_chk, _, err_chk = _run_cli(["attention", "--dir", str(repo), "--check"])
    assert rc_chk == 0, err_chk

    # JSON structured output: neutralized control chars, <= 300 chars, explicit truncation marker
    rc_j, out_j, err_j = _run_cli(
        ["attention", "--dir", str(repo), "--format", "json", "--details"]
    )
    assert rc_j == 0, err_j
    rc_obj = _by_id(json.loads(out_j))["saf001"]["review_context"]
    c0_reason = rc_obj["conditions"][0]["reason"]
    assert len(c0_reason) <= 300
    assert c0_reason.endswith(" ... [truncated]")
    assert "\x1b" not in c0_reason
    assert "\x07" not in c0_reason
    assert "\u202e" not in c0_reason
    assert "\n" not in c0_reason
    assert "\ufffd" in c0_reason
    for r in rc_obj["refusals"]:
        assert len(r) <= 300
        assert "\x1b" not in r
        assert "\u202e" not in r

    # Human Markdown board: escapes \, |, [, ], < and emits zero raw control chars
    rc_md, out_md, err_md = _run_cli(
        ["attention", "--dir", str(repo), "--format", "markdown", "--details"]
    )
    assert rc_md == 0, err_md
    assert "\x1b" not in out_md
    assert "\x07" not in out_md
    assert "\u202e" not in out_md
    assert r"\|" in out_md
    assert r"\[link\](http://x)" in out_md
    assert r"!\[img\](http://y)" in out_md
    assert r"\<script>" in out_md
    assert r"a\\b" in out_md
    assert r"... \[truncated\]" in out_md

    # 20-entry list bound with explicit omitted-count marker on refusals and stale_reasons
    many_refusals = tuple(f"refusal-{i:02d}" for i in range(1, 26))
    fake_recheck = pr.RecheckResult(
        id6="saf001",
        readiness="no-go",
        readiness_present=True,
        conditions=(
            pr.ConditionResult(pr.C_BLOCKING_QUESTION, True, "OQ-01"),
            pr.ConditionResult(pr.C_GATING_FINDING, False, "clear"),
            pr.ConditionResult(pr.C_NEGATIVE_VERDICT, False, "clear"),
        ),
        refusals=many_refusals,
    )
    many_stale = tuple(f"stale-reason-{i:02d}" for i in range(1, 25))
    synthetic_item = att.Item(
        id="saf001",
        path=".aw/records/plans/pending/20261211-safeset-01-saf001-unsafe-text.ipd.md",
        tree="plans",
        native_status="reviewed",
        attention_class="ready",
        gate=None,
        last_history_at=None,
        readiness="no-go",
        review_stale=many_stale,
    )
    with mock.patch.object(pr, "recheck_conditions", return_value=fake_recheck):
        rendered = json.loads(
            att.render_json([synthetic_item], [], repo_root=repo, details=True)
        )
    rc_many = rendered["items"][0]["review_context"]
    assert len(rc_many["refusals"]) == 20
    assert rc_many["refusals"][-1] == "... (6 more omitted)"
    assert len(rc_many["stale_reasons"]) == 20
    assert rc_many["stale_reasons"][-1] == "... (5 more omitted)"


def test_selectors_list_modes_and_agent_compact_edge_cases(tmp_path: Path) -> None:
    """Selectors narrow review context; list modes stay pure; compact agent preserves error next."""
    repo = tmp_path / "repo"
    _init_project(repo)
    rb = RecordBuilder(repo)

    rb.plan(
        id6="sel001",
        when="2026-12-11",
        set="selset",
        order=1,
        slug="first-nogo",
        title="First no-go",
        status="reviewed",
        readiness="no-go",
        history=[
            {
                "op": "review",
                "round": 1,
                "review_kind": "gate",
                "verdict": "REJECT - NEEDS REPLAN",
                "readiness": "no-go",
                "observed_day": "2026-12-11",
                "reviewer": "tester",
                "message": "REJECT - NEEDS REPLAN",
            }
        ],
    )
    rb.plan(
        id6="sel002",
        set="selset",
        order=2,
        slug="second-go",
        title="Second go",
        status="reviewed",
        readiness="go-pending-approval",
    )

    # Selector narrowing
    rc_sel, out_sel, err_sel = _run_cli(
        [
            "attention",
            "--dir",
            str(repo),
            "-t",
            "plan",
            "-r",
            "no-go",
            "--format",
            "json",
            "--details",
        ]
    )
    assert rc_sel == 0, err_sel
    sel_items = json.loads(out_sel)["items"]
    assert [it["id"] for it in sel_items] == ["sel001"]
    assert sel_items[0]["review_context"]["verdict"] == "REJECT - NEEDS REPLAN"

    # List modes (-id, --paths, --filenames) with --details stay pure and do zero review reads
    with mock.patch.object(
        pr,
        "recheck_conditions",
        side_effect=AssertionError("list modes must not read review context"),
    ):
        for flag, expected in (
            ("-id", "sel001"),
            (
                "--paths",
                ".aw/records/plans/pending/20261211-selset-01-sel001-first-nogo.ipd.md",
            ),
            ("--filenames", "20261211-selset-01-sel001-first-nogo.ipd.md"),
        ):
            rc_l, out_l, err_l = _run_cli(
                ["attention", "--dir", str(repo), "sel001", flag, "--details"]
            )
            assert rc_l == 0, err_l
            assert out_l.strip().splitlines() == [expected]

    # Compact --agent --details with 0 applicable selected plans
    rc_zero, out_zero, err_zero = _run_cli(
        ["attention", "--dir", str(repo), "sel002", "--agent", "--details"]
    )
    assert rc_zero == 0, err_zero
    rec_zero = json.loads(out_zero.strip())
    assert agent_schema.validate_agent_record(rec_zero) == []
    assert "review-context-plans:0" in rec_zero["evidence"]
    assert rec_zero["next"] is None

    # Compact --agent --details on unresolved selector error keeps error next (exit 2)
    rc_err, out_err, _ = _run_cli(
        ["attention", "--dir", str(repo), "zzzzzz", "--agent", "--details"]
    )
    assert rc_err == 2
    rec_err = json.loads(out_err.strip())
    assert rec_err["kind"] == "error"
    assert rec_err["next"] != "aw attention --agent --verbose --details"


def test_legacy_bullet_format_and_legacy_history_review_sources(
    tmp_path: Path,
) -> None:
    """Legacy bullet-format plan (no meta log) and migrated legacy-history plan both report review context."""
    # 1. Migrated metadata-v2 plan whose review verdict lives in an op='legacy' history line
    repo = tmp_path / "migrated_legacy_repo"
    _init_project(repo)
    rb = RecordBuilder(repo)
    rb.plan(
        id6="leg001",
        when="2026-12-11",
        set="legset",
        order=1,
        slug="legacy-history",
        title="Migrated legacy-history no-go plan",
        status="reviewed",
        readiness="no-go",
        open_questions=_oq_block(
            "OQ-01", "Legacy blocker", blocking="yes", status="open"
        ),
        history=[
            {
                "op": "legacy",
                "line": "- 2026-12-11 /plan-review (legacy-reviewer): REJECT - NEEDS REPLAN; fix OQ-01.",
            }
        ],
    )
    rev_file = (
        repo
        / ".aw"
        / "records"
        / "reviews"
        / "20261211-legset-01-leg001-legacy-history.review.md"
    )
    rf.write_review(
        rev_file,
        subject_id="leg001",
        subject_type="ipd",
        reviewed_at="2026-12-11",
        reviewer="legacy-reviewer",
        verdict="REJECT - NEEDS REPLAN",
        rounds=[
            rf.Round(
                number=1,
                findings=(_finding("PR-001", "blocker", "open"),),
                decisions=(),
            )
        ],
    )

    rc, out, err = _run_cli(
        ["attention", "--dir", str(repo), "--format", "json", "--details"]
    )
    assert rc == 0, err
    item = _by_id(json.loads(out))["leg001"]
    rc_obj = item["review_context"]
    assert rc_obj is not None
    assert rc_obj["verdict"] == "REJECT - NEEDS REPLAN"
    assert [c["state"] for c in rc_obj["conditions"]] == [
        "holding",
        "holding",
        "holding",
    ]
    assert rc_obj["inspection_command"] == "aw ipd recheck-readiness leg001"

    # 2. Unlogged legacy bullet-format Markdown file (no meta/<id6>.jsonl on disk)
    inline_repo = tmp_path / "inline_legacy_repo"
    _init_project(inline_repo)
    plans_dir = inline_repo / ".agents" / "plans" / "pending"
    reviews_dir = inline_repo / ".aw" / "records" / "reviews"
    plans_dir.mkdir(parents=True, exist_ok=True)
    reviews_dir.mkdir(parents=True, exist_ok=True)
    assert not (inline_repo / ".aw" / "records" / "meta" / "leg002.jsonl").exists()

    plan_file = plans_dir / "20261211-legset-02-leg002-inline-nogo.ipd.md"
    plan_file.write_text(
        "\n".join(
            [
                "# IPD: Inline legacy no-go plan",
                "",
                "- Id: leg002",
                "- Status: reviewed",
                "- Readiness: no-go",
                "- Summary: Unlogged legacy bullet-format plan",
                "",
                "## Open questions",
                "",
                "### OQ-01: Inline legacy blocker",
                "- Blocking: yes",
                "- Status: open",
                "",
                "## Workflow history",
                "- 2026-12-11 /plan-review (legacy-reviewer): REJECT - NEEDS REPLAN; fix OQ-01.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    rf.write_review(
        reviews_dir / "20261211-legset-02-leg002-inline-nogo.review.md",
        subject_id="leg002",
        subject_type="ipd",
        reviewed_at="2026-12-11",
        reviewer="legacy-reviewer",
        verdict="REJECT - NEEDS REPLAN",
        rounds=[
            rf.Round(
                number=1,
                findings=(_finding("PR-002", "high", "open"),),
                decisions=(),
            )
        ],
    )
    inline_item = att.Item(
        id="leg002",
        path=".agents/plans/pending/20261211-legset-02-leg002-inline-nogo.ipd.md",
        tree="plans",
        native_status="reviewed",
        attention_class="ready",
        gate=None,
        last_history_at="2026-12-11",
        readiness="no-go",
    )
    inline_payload = json.loads(
        att.render_json([inline_item], [], repo_root=inline_repo, details=True)
    )
    rc_inline = inline_payload["items"][0]["review_context"]
    assert rc_inline is not None
    assert rc_inline["verdict"] == "REJECT - NEEDS REPLAN"
    assert [c["state"] for c in rc_inline["conditions"]] == [
        "holding",
        "holding",
        "holding",
    ]
    assert rc_inline["inspection_command"] == "aw ipd recheck-readiness leg002"


def test_companion_external_records_layout_resolution_and_no_path_leak(
    tmp_path: Path,
) -> None:
    """Companion external records layout resolves plan and review without leaking external paths."""
    from tests.test_companion_doctor_and_carriers import (
        _provision_lightweight_companion_repo,
    )

    target, companion, _env = _provision_lightweight_companion_repo(tmp_path)
    ext_records = companion / "records"

    rb = RecordBuilder(target)
    plan_p = rb.plan(
        id6="cmp001",
        when="2026-12-11",
        set="cmpset",
        order=1,
        slug="companion-nogo",
        title="Companion no-go plan",
        status="reviewed",
        readiness="no-go",
        open_questions=_oq_block(
            "OQ-01", "Companion question", blocking="yes", status="open"
        ),
    )
    assert isinstance(plan_p, Path)
    assert plan_p.resolve().is_relative_to(ext_records.resolve())
    rb.review(
        "cmp001",
        when="2026-12-11",
        set="cmpset",
        order=1,
        slug="companion-nogo",
        verdict="REJECT - NEEDS REPLAN",
        readiness="no-go",
        rounds=[
            rf.Round(
                number=1, findings=(_finding("PR-001", "high", "open"),), decisions=()
            )
        ],
    )

    rc_j, out_j, err_j = _run_cli(
        ["attention", "--dir", str(target), "--format", "json", "--details"]
    )
    assert rc_j == 0, err_j
    assert str(ext_records) not in out_j
    assert "companion_repo" not in out_j
    rc_obj = _by_id(json.loads(out_j))["cmp001"]["review_context"]
    assert rc_obj["verdict"] == "REJECT - NEEDS REPLAN"
    assert [c["state"] for c in rc_obj["conditions"]] == [
        "holding",
        "holding",
        "holding",
    ]
    assert rc_obj["inspection_command"] == "aw ipd recheck-readiness cmp001"

    rc_md, out_md, err_md = _run_cli(
        ["attention", "--dir", str(target), "--format", "markdown", "--details"]
    )
    assert rc_md == 0, err_md
    assert "companion_repo" not in out_md
    assert "review-verdict: REJECT - NEEDS REPLAN" in out_md


def test_cli_details_help_text_and_zero_em_en_dashes() -> None:
    """aw attention --help documents review context for --details with zero em or en dashes."""
    out = io.StringIO()
    err = io.StringIO()
    with pytest.raises(SystemExit) as exc_info:
        with redirect_stdout(out), redirect_stderr(err):
            cli.main(["attention", "--help"])
    assert exc_info.value.code == 0
    help_text = out.getvalue()
    assert "--details" in help_text
    assert "review context" in help_text.lower()
    assert "no-go" in help_text
    # Check the --details option block specifically carries zero em or en dashes
    idx = help_text.index("--details")
    block = help_text[idx : idx + 350]
    assert "\u2014" not in block
    assert "\u2013" not in block
