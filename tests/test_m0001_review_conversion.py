"""Outcome tests for m0001 review events and research/walkthrough/roadmap/review conversion (IPD 18min-pog89).

Covers E-01..E-03 / V-01..V-03: AC-32 case 1 with review events, AC-29 case 1,
AC-14 migration form (K4 bindings for own-id6 and multi-file subjects), AC-14a
case 5 (four off-vocabulary verdict strings recovered byte for byte), AC-19
research clock separation, OQ-02 roadmap disposition, and byte-identical
preservation of review Round/Findings/Decisions and excluded trees/templates.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest

from agent_workflows import artifact_meta
from agent_workflows.migrations import chain
from tools.migrations import m0001_convert, m0001_metadata_v2, m0001_verify
from tests import support


_DEFAULT_GITIGNORE = (
    "/state/\n"
    "/config/local.json\n"
    "records/history.jsonl\n"
    "records/plans/INDEX.json\n"
    "records/runs/\n"
)


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _init_repo(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    name: str = "repo",
) -> Path:
    """Create a fresh isolated git repo with AW_HOME pointed into tmp_path."""
    aw_home = tmp_path / f"aw_home_{name}"
    aw_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AW_HOME", str(aw_home))

    repo = support.clone_template_git_repo(tmp_path / name, with_commit=False)
    (repo / ".aw" / "records").mkdir(parents=True)
    (repo / ".aw" / ".gitignore").write_text(_DEFAULT_GITIGNORE, encoding="utf-8")
    return repo


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    return [
        artifact_meta.decode_line(line)
        for line in path.read_text(encoding="utf-8").splitlines(keepends=True)
        if line.strip()
    ]


def _run_cli(argv: List[str]) -> Tuple[int, str, str]:
    res = support.run_cli_inproc(argv, no_color=True)
    return res.returncode, res.stdout, res.stderr


def _parse_agent_jsonl(raw: str) -> List[Dict[str, Any]]:
    return [json.loads(line) for line in raw.splitlines() if line.strip()]


def _find_research_statuses(repo: Path) -> Dict[str, str]:
    rc, out, err = _run_cli(["find", "research", "--agent", "--dir", str(repo)])
    assert rc == 0, f"aw find research failed: {err}\n{out}"
    statuses: Dict[str, str] = {}
    for rec in _parse_agent_jsonl(out):
        if rec.get("kind") == "item" and rec.get("id6"):
            statuses[str(rec["id6"])] = str(rec.get("status") or "")
    return statuses


# --------------------------------------------------------------------------------------
# V-01: AC-32 with review events, AC-19 research clock, K4/K5/K6, and field destinations
# --------------------------------------------------------------------------------------


def test_fields_research_yaml_and_nonleading_prompt_preserved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify research YAML field destinations, D177 facets, and OQ-04 body prose."""
    repo = _init_repo(tmp_path, monkeypatch, name="fields_res")
    rec = repo / ".aw" / "records"
    (rec / "research" / "reference" / "202610").mkdir(parents=True)

    r_report = (
        rec
        / "research"
        / "20261017-revsteps-05-rs5001-synthesis.reconciliation.reconciliation-report.md"
    )
    r_report.write_text(
        "---\n"
        "id: rs5001\n"
        "created: 20261017\n"
        "set: revsteps\n"
        "order: 05\n"
        "topic: [plan-review, runner]\n"
        "model: reconciliation\n"
        "kind: reconciliation-report\n"
        "status: active\n"
        "outcome: informational\n"
        "priority: high\n"
        "summary: Synthesis summary moved to body.\n"
        "consumed-by: [sp0001]\n"
        "---\n\n"
        "# Reconciliation Report\n\n"
        "- Prompt: 27muz-kon50\n"
        "- Reports: 12fif-hem33, 70xaj-yiq11\n"
        "- Reconciler: opencode\n"
        "- Repository: agent-workflows\n"
        "- Component: runner\n"
        "- Severity: high\n"
        "- Source: audit\n"
        "- Researched: 2026-10-17\n"
        "- Researcher: opus\n\n"
        "## Findings\n\nDetails.\n\n"
        "## Workflow history\n\n"
        "- 2026-10-17 active (tester): synthesized\n",
        encoding="utf-8",
    )

    # Research-prompt without YAML status + non-leading aw-prompt comment (OQ-04) + D177 facets.
    r_prompt = (
        rec
        / "research"
        / "reference"
        / "202610"
        / "20261018-actorenv-00-rs5002-actor-prompt.agy.opus55.research-prompt.md"
    )
    r_prompt.write_text(
        "---\n"
        "id: rs5002\n"
        "created: 20261018\n"
        "set: actorenv\n"
        "order: 00\n"
        "topic: [actor]\n"
        "model:\n"
        "kind: research-prompt\n"
        "outcome: none-yet\n"
        "summary: Research prompt summary.\n"
        "consumed-by: []\n"
        "---\n\n"
        "<!-- aw-prompt: Kind: research | Status: pending . Pipeline metadata only. -->\n"
        "You are a principal investigator.\n\n"
        "# Prompt Body\n\n"
        "## Deliverables\n\nOne markdown report.\n",
        encoding="utf-8",
    )

    pre_rec = tmp_path / "pre_fields_res_records"
    shutil.copytree(rec, pre_rec)
    expected_find_statuses = {"rs5001": "active", "rs5002": "-"}

    summary = m0001_convert.convert_records(
        repo,
        records_root=rec,
        repo_root=repo,
        record_types=("research",),
        include_reviews=False,
    )
    assert summary["by_type"]["research"] == 2
    chain.write_metadata_schema(repo, 2)

    ev1 = _read_jsonl(rec / "meta" / "rs5001.jsonl")
    st1, _, _, _ = artifact_meta.replay(
        "rs5001", "research", ev1, records_root=rec, migration_import=True
    )
    f1 = st1.fields
    assert st1.status == "active"
    assert f1["created_day"] == "2026-10-17"
    assert f1["research_kind"] == "reconciliation-report"
    assert f1["set"] == "revsteps"
    assert f1["order"] == 5
    assert f1["topic"] == ["plan-review", "runner"]
    assert f1["model"] == "reconciliation"
    assert f1["outcome"] == "informational"
    assert f1["priority"] == "high"
    assert f1["consumed_by"] == ["sp0001"]
    assert "summary" not in f1

    body1 = r_report.read_text(encoding="utf-8")
    assert "## Summary\n\nSynthesis summary moved to body.\n" in body1
    for kept_bullet in (
        "- Prompt: 27muz-kon50",
        "- Reports: 12fif-hem33, 70xaj-yiq11",
        "- Reconciler: opencode",
        "- Repository: agent-workflows",
        "- Component: runner",
        "- Severity: high",
        "- Source: audit",
        "- Researched: 2026-10-17",
        "- Researcher: opus",
    ):
        assert kept_bullet in body1
    assert "## Workflow history" not in body1

    ev2 = _read_jsonl(rec / "meta" / "rs5002.jsonl")
    st2, _, _, _ = artifact_meta.replay(
        "rs5002", "research", ev2, records_root=rec, migration_import=True
    )
    assert st2.status is None
    assert "status" not in st2.fields
    assert st2.fields["ace"] == "agy"
    assert st2.fields["model"] == "opus55"
    assert st2.fields["research_kind"] == "research-prompt"
    assert st2.fields["consumed_by"] == []
    body2 = r_prompt.read_text(encoding="utf-8")
    assert body2.splitlines()[:3] == ["---", "id: rs5002", "---"]
    assert body2.splitlines()[3].startswith("<!-- aw-managed:")
    assert "status:" not in "\n".join(body2.splitlines()[:4])
    assert artifact_meta.parse_artifact_mirror(body2, allow_statusless=True) == {
        "id": "rs5002",
        "status": None,
    }
    assert "<!-- aw-prompt: Kind: research | Status: pending" in body2
    assert "## Summary\n\nResearch prompt summary.\n" in body2

    rt = m0001_verify.verify_round_trip(
        repo,
        pre_conversion_records_root=pre_rec,
        converted_records_root=rec,
    )
    assert rt["passed"] is True, rt["errors"]
    assert rt["errors"] == []

    assert chain.repo_has_legacy_records(repo, records_root=rec) is False

    _rc_meta, out_meta, _err_meta = _run_cli(
        ["check", "meta", "--agent", "--dir", str(repo)]
    )
    meta_items = [r for r in _parse_agent_jsonl(out_meta) if r.get("kind") == "item"]
    mirror_drift_rules = {
        it.get("rule")
        for it in meta_items
        if it.get("rule") in ("meta.status-mirror-drift", "meta.id-mirror-drift")
    }
    assert mirror_drift_rules == set(), meta_items

    rc_att, out_att, err_att = _run_cli(
        ["attention", "--all", "--format", "json", "--dir", str(repo)]
    )
    assert rc_att == 0, f"aw attention failed: {err_att}\n{out_att}"
    att_doc = json.loads(out_att)
    unknown_status_violations = [
        v
        for v in att_doc.get("violations", [])
        if v.get("code") == "attention.unknown-status"
    ]
    assert unknown_status_violations == []
    assert att_doc.get("valid") is True

    post_find_statuses = _find_research_statuses(repo)
    assert post_find_statuses == expected_find_statuses


@pytest.mark.core
def test_fields_walkthrough_and_free_prose_status(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify walkthrough field destinations and free-prose - Status: preserved in body."""
    repo = _init_repo(tmp_path, monkeypatch, name="fields_wt")
    rec = repo / ".aw" / "records"
    (rec / "walkthroughs").mkdir(parents=True)

    wt_path = rec / "walkthroughs" / "20260917-demo-02-wt5001-verify.walkthrough.md"
    wt_path.write_text(
        "# Walkthrough Verification\n\n"
        "- Id: wt5001\n"
        "- Date: 2026-09-17\n"
        "- Set: demo\n"
        "- Order: 2\n"
        "- Target-Id: pl1001\n"
        "- Kind: whole-Set verification record\n"
        "- Status: IN PROGRESS - Stage 1 done;\n"
        "  rehearsal NOT yet performed.\n"
        "- Origin: Split from parent\n"
        "- Plan: pl1001\n"
        "- Purpose: Verify whole set\n"
        "- Spec: sp1001\n"
        "- Reviewer: opencode\n"
        "- Verdict: APPROVED\n"
        "- Scope: All children\n"
        "- Summary: Verification summary.\n\n"
        "## Details\n\nVerified.\n\n"
        "## Workflow history\n\n"
        "- 2026-09-17 note (tester): recorded\n",
        encoding="utf-8",
    )

    m0001_convert.convert_records(
        repo,
        records_root=rec,
        repo_root=repo,
        record_types=("walkthrough",),
        include_reviews=False,
    )
    ev = _read_jsonl(rec / "meta" / "wt5001.jsonl")
    st, _, _, _ = artifact_meta.replay(
        "wt5001", "walkthrough", ev, records_root=rec, migration_import=True
    )
    assert st.status is None
    assert st.fields["created_day"] == "2026-09-17"
    assert st.fields["set"] == "demo"
    assert st.fields["order"] == 2
    assert st.fields["target_id"] == "pl1001"
    assert "plan_role" not in st.fields
    assert "status" not in st.fields

    rewritten = wt_path.read_text(encoding="utf-8")
    assert artifact_meta.parse_walkthrough_mirror(rewritten) == {
        "id": "wt5001",
        "status": None,
    }
    assert (
        "- Status: IN PROGRESS - Stage 1 done;\n  rehearsal NOT yet performed."
        in rewritten
    )
    for sec in (
        "## Kind",
        "## Origin",
        "## Plan",
        "## Purpose",
        "## Spec",
        "## Reviewer",
        "## Verdict",
        "## Scope",
        "## Summary",
    ):
        assert sec in rewritten
    assert "## Workflow history" not in rewritten


@pytest.mark.core
def test_review_event_k4_bindings_own_id6_and_multi_file_subject(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify AC-14 migration form: K4 bindings for own-id6 files and multi-file pairs."""
    repo = _init_repo(tmp_path, monkeypatch, name="k4_bindings")
    rec = repo / ".aw" / "records"
    (rec / "specs" / "draft").mkdir(parents=True)
    (rec / "plans" / "executed").mkdir(parents=True)
    (rec / "reviews").mkdir(parents=True)

    # Subject 1: spec 60tad-deg11 with 2 own-id6 specflow refinement review files.
    (
        rec / "specs" / "draft" / "20261024-specflow-01-60tad-deg11-synthesis.spec.md"
    ).write_text(
        "# Specflow\n\n- Id: 60tad-deg11\n- Status: draft\n- Set: specflow\n",
        encoding="utf-8",
    )
    sf1 = (
        rec
        / "reviews"
        / "20261024-specflow-04-94mud-rif85-spec-refinement.agy.gemini38flashhigh.review.md"
    )
    sf1.write_text(
        "# Refinement 1\n\n"
        "- Subject-Id: 60tad-deg11\n"
        "- Subject-Type: spec\n"
        "- Reviewed-At: 2026-10-24\n"
        "- Reviewer: agy/gemini38flashhigh\n"
        "- Verdict: REVIEWED - MATERIAL CHANGES APPLIED\n\n"
        "## Round 1\n\nRefined.\n",
        encoding="utf-8",
    )
    sf2 = (
        rec
        / "reviews"
        / "20261024-specflow-07-85miq-mek87-spec-refinement.agy.gemini38flashhigh.review.md"
    )
    sf2.write_text(
        "# Refinement 2\n\n"
        "- Subject-Id: 60tad-deg11\n"
        "- Subject-Type: spec\n"
        "- Reviewed-At: 2026-10-24\n"
        "- Reviewer: agy/gemini38flashhigh\n"
        "- Verdict: REVIEWED - NO MATERIAL IMPROVEMENTS FOUND IN THIS ITERATION\n\n"
        "## Round 2\n\nConverged.\n",
        encoding="utf-8",
    )

    # Subject 2: plan 49cod-cab33 with 2 gate review files sharing the subject's id6.
    (
        rec / "plans" / "executed" / "20260930-reqids-02-49cod-cab33-parser.ipd.md"
    ).write_text(
        "# Parser\n\n- Id: 49cod-cab33\n- Status: executed\n- Set: reqids\n",
        encoding="utf-8",
    )
    pair1 = rec / "reviews" / "20260930-reqids-02-49cod-cab33-parser-old.review.md"
    pair1.write_text(
        "# Pair 1\n\n"
        "- Subject-Id: 49cod-cab33\n"
        "- Subject-Type: ipd\n"
        "- Reviewed-At: 2026-10-01\n"
        "- Reviewer: opencode\n"
        "- Verdict: APPROVE WITH REVISIONS APPLIED\n\n"
        "## Round 1\n\nFirst.\n",
        encoding="utf-8",
    )
    pair2 = rec / "reviews" / "20261007-reqids-02-49cod-cab33-parser.review.md"
    pair2.write_text(
        "# Pair 2\n\n"
        "- Subject-Id: 49cod-cab33\n"
        "- Subject-Type: ipd\n"
        "- Reviewed-At: 2026-10-07\n"
        "- Reviewer: opencode\n"
        "- Verdict: APPROVE WITH REVISIONS APPLIED\n\n"
        "## Round 1\n\nRe-review.\n",
        encoding="utf-8",
    )

    m0001_convert.convert_records(
        repo,
        records_root=rec,
        repo_root=repo,
        record_types=m0001_convert.ALL_RECORD_TYPES,
    )

    # No separate logs for review files.
    assert not (rec / "meta" / "94mud-rif85.jsonl").exists()
    assert not (rec / "meta" / "85miq-mek87.jsonl").exists()

    ev_spec = _read_jsonl(rec / "meta" / "60tad-deg11.jsonl")
    _, _, _, proj_spec = artifact_meta.replay(
        "60tad-deg11", "spec", ev_spec, records_root=rec, migration_import=True
    )
    assert [
        (r["round"], r["review_kind"], r["review_ref"]) for r in proj_spec["reviews"]
    ] == [
        (1, "refinement", "94mud-rif85"),
        (2, "refinement", "85miq-mek87"),
    ]
    assert artifact_meta.parse_review_mirror(sf1.read_text(encoding="utf-8")) == {
        "subject": "60tad-deg11",
        "subject_type": "spec",
        "ref": "94mud-rif85",
    }
    assert artifact_meta.parse_review_mirror(sf2.read_text(encoding="utf-8")) == {
        "subject": "60tad-deg11",
        "subject_type": "spec",
        "ref": "85miq-mek87",
    }

    ev_plan = _read_jsonl(rec / "meta" / "49cod-cab33.jsonl")
    _, _, _, proj_plan = artifact_meta.replay(
        "49cod-cab33", "ipd", ev_plan, records_root=rec, migration_import=True
    )
    assert [
        (r["round"], r["review_kind"], r["review_ref"]) for r in proj_plan["reviews"]
    ] == [
        (1, "gate", "20260930-reqids-02"),
        (1, "gate", "20261007-reqids-02"),
    ]
    assert artifact_meta.parse_review_mirror(pair1.read_text(encoding="utf-8")) == {
        "subject": "49cod-cab33",
        "subject_type": "ipd",
        "ref": "20260930-reqids-02",
    }
    assert artifact_meta.parse_review_mirror(pair2.read_text(encoding="utf-8")) == {
        "subject": "49cod-cab33",
        "subject_type": "ipd",
        "ref": "20261007-reqids-02",
    }


# --------------------------------------------------------------------------------------
# V-02: AC-29(1) walkthrough, roadmap disposition, review/research rewrites, exclusions
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_roadmap_disposition_one_key_frontmatter_and_sidecar_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify OQ-02 roadmap disposition: one-key mirror, bold prose kept, no transition, sidecar imported."""
    repo = _init_repo(tmp_path, monkeypatch, name="roadmap_disp")
    rec = repo / ".aw" / "records"
    (rec / "roadmaps").mkdir(parents=True)

    rm_path = (
        rec
        / "roadmaps"
        / "20260712-12fun-yit98-01-12fun-yit98-bounded-iteration.roadmap.md"
    )
    rm_path.write_text(
        "# Roadmap for Consideration\n\n"
        "- **Created:** 2026-07-12 14:26 America/New_York\n"
        "- **Status:** DRAFT FOR CONSIDERATION\n\n"
        "---\n\n"
        "## 1. Executive recommendation\n\n"
        "Recommendation text.\n",
        encoding="utf-8",
    )

    sidecar_records = [
        {
            "op": "legacy",
            "source": "sidecar",
            "observed_day": "2026-07-12",
            "position": 0,
            "ordering_confidence": "unknown",
            "line": {"id6": "12fun-yit98", "date": "2026-07-12", "action": "created"},
        }
    ]
    summary = m0001_convert.convert_records(
        repo,
        records_root=rec,
        repo_root=repo,
        sidecar_events={"12fun-yit98": sidecar_records},
        record_types=m0001_convert.ALL_RECORD_TYPES,
    )
    assert summary["by_type"]["roadmap"] == 1

    events = _read_jsonl(rec / "meta" / "12fun-yit98.jsonl")
    assert [e["op"] for e in events] == ["checkpoint", "legacy"]
    assert all(e["op"] != "transition" for e in events)
    assert events[1]["source"] == "sidecar"

    st, _, _, _ = artifact_meta.replay(
        "12fun-yit98", "roadmap", events, records_root=rec, migration_import=True
    )
    assert st.type == "roadmap"
    assert st.status is None
    assert st.filename_date == "2026-07-12"

    rm_text = rm_path.read_text(encoding="utf-8")
    assert rm_text.splitlines()[:3] == ["---", "id: 12fun-yit98", "---"]
    assert rm_text.splitlines()[3].startswith("<!-- aw-managed:")
    assert artifact_meta.parse_walkthrough_mirror(rm_text) == {
        "id": "12fun-yit98",
        "status": None,
    }
    assert "- **Created:** 2026-07-12 14:26 America/New_York" in rm_text
    assert "- **Status:** DRAFT FOR CONSIDERATION" in rm_text

    ok, reason = artifact_meta.validate_transition_edge("roadmap", None, "active")
    assert not ok
    assert "no status" in reason


@pytest.mark.core
def test_excluded_comms_data_readmes_and_templates_byte_identical(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify full conversion leaves comms, .data/, READMEs, and the six templates untouched."""
    repo = _init_repo(tmp_path, monkeypatch, name="excluded_all")
    rec = repo / ".aw" / "records"
    (rec / "research" / "reference" / "202611").mkdir(parents=True)

    # One real research record under research/reference/ (OQ-02: migrates as research).
    ref_doc = (
        rec
        / "research"
        / "reference"
        / "202611"
        / "20261101-demo-01-rs9901-ref-study.research-report.md"
    )
    ref_doc.write_text(
        "---\n"
        "id: rs9901\n"
        "created: 20261101\n"
        "set: demo\n"
        "order: 01\n"
        "topic: [ref]\n"
        "model: opus\n"
        "kind: research-report\n"
        "status: reference\n"
        "outcome: adopted\n"
        "summary: Reference report.\n"
        "consumed-by: []\n"
        "---\n\n# Reference Report\n\nBody.\n",
        encoding="utf-8",
    )

    protected: Dict[Path, bytes] = {
        rec / "README.md": b"# Records README\n",
        rec / "research" / "README.md": b"# Research README\n",
        rec / "research" / "pkg" / "README.md": b"# Nested Research README\n",
        rec / "walkthroughs" / "README.md": b"# Walkthroughs README\n",
        rec / "roadmaps" / "README.md": b"# Roadmaps README\n",
        rec / "reviews" / "README.md": b"# Reviews README\n",
        rec
        / "comms"
        / "shared"
        / "inbox"
        / "20261106-msg.md": b"# Comms\nUntouched.\n",
        rec / "research" / "pkg.data" / "s1.md": b"# Data 1\nRaw bytes.\n",
        rec / "prompts" / "prompt-library" / "t1.md": b"Template 1\n",
        rec / "prompts" / "prompt-library" / "t2.md": b"Template 2\n",
        rec / "prompts" / "prompt-library" / "t3.md": b"Template 3\n",
        rec / "prompts" / "prompt-library" / "t4.md": b"Template 4\n",
        rec / "prompts" / "conformance-results-template.md": b"# Conformance\n",
        rec
        / "research"
        / "20260712-0156-14-chatgpt-modular-report-template.md": b"# ChatGPT Report Template\n",
    }
    for p, raw in protected.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(raw)

    before = {
        p.relative_to(repo).as_posix(): hashlib.sha256(raw).hexdigest()
        for p, raw in protected.items()
    }

    res = m0001_convert.convert_records(
        repo,
        records_root=rec,
        repo_root=repo,
        record_types=m0001_convert.ALL_RECORD_TYPES,
    )
    assert res["by_type"]["research"] == 1
    assert (rec / "meta" / "rs9901.jsonl").is_file()

    for p, orig_bytes in protected.items():
        rel = p.relative_to(repo).as_posix()
        assert hashlib.sha256(p.read_bytes()).hexdigest() == before[rel], rel
        assert p.read_bytes() == orig_bytes, rel


# --------------------------------------------------------------------------------------
# IPD 47wuc-bex33: status-less research records, id-only mirrors, bidirectional drift & strictness
# --------------------------------------------------------------------------------------


def test_research_status_mirror_drift_bidirectional_and_repair(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify bidirectional meta.status-mirror-drift on research and canonical repair."""
    repo = _init_repo(tmp_path, monkeypatch, name="research_drift_repair")
    rec = repo / ".aw" / "records"
    (rec / "research").mkdir(parents=True)

    r_active = rec / "research" / "20261120-demo-01-rs6001-findings.findings.md"
    r_active.write_text(
        "---\n"
        "id: rs6001\n"
        "created: 20261120\n"
        "set: demo\n"
        "order: 01\n"
        "topic: [drift]\n"
        "kind: findings\n"
        "status: active\n"
        "outcome: informational\n"
        "summary: Active research findings.\n"
        "consumed-by: []\n"
        "---\n\n# Active Findings\n\nBody.\n",
        encoding="utf-8",
    )

    r_prompt = rec / "research" / "20261120-demo-02-rs6002-prompt.research-prompt.md"
    r_prompt.write_text(
        "---\n"
        "id: rs6002\n"
        "created: 20261120\n"
        "set: demo\n"
        "order: 02\n"
        "topic: [drift]\n"
        "kind: research-prompt\n"
        "outcome: none-yet\n"
        "summary: Status-less research prompt.\n"
        "consumed-by: []\n"
        "---\n\n# Research Prompt\n\nBody.\n",
        encoding="utf-8",
    )

    m0001_convert.convert_records(
        repo,
        records_root=rec,
        repo_root=repo,
        record_types=("research",),
        include_reviews=False,
    )

    # Clean baseline after migration.
    rc0, out0, err0 = _run_cli(["check", "meta", "--agent", "--dir", str(repo)])
    assert rc0 == 0, f"Baseline check meta failed: {err0}\n{out0}"

    # Direction 1: status-bearing research record drops its `status:` mirror line.
    active_txt = r_active.read_text(encoding="utf-8")
    assert "status: active\n" in active_txt
    r_active.write_text(active_txt.replace("status: active\n", "", 1), encoding="utf-8")

    rc1, out1, _err1 = _run_cli(["check", "meta", "--agent", "--dir", str(repo)])
    assert rc1 == 1
    items1 = [r for r in _parse_agent_jsonl(out1) if r.get("kind") == "item"]
    assert any(
        it.get("rule") == "meta.status-mirror-drift"
        and "rs6001" in str(it.get("location"))
        for it in items1
    ), items1

    rc_rep1, out_rep1, err_rep1 = _run_cli(
        ["meta", "repair", "rs6001", "--apply", "--dir", str(repo)]
    )
    assert rc_rep1 == 0, f"meta repair rs6001 failed: {err_rep1}\n{out_rep1}"
    repaired_active = r_active.read_text(encoding="utf-8")
    assert repaired_active.splitlines()[:4] == [
        "---",
        "id: rs6001",
        "status: active",
        "---",
    ]

    # Direction 2: status-less research record gains a spurious `status: draft` mirror line.
    prompt_txt = r_prompt.read_text(encoding="utf-8")
    assert prompt_txt.splitlines()[:3] == ["---", "id: rs6002", "---"]
    r_prompt.write_text(
        prompt_txt.replace("id: rs6002\n---", "id: rs6002\nstatus: draft\n---", 1),
        encoding="utf-8",
    )

    rc2, out2, _err2 = _run_cli(["check", "meta", "--agent", "--dir", str(repo)])
    assert rc2 == 1
    items2 = [r for r in _parse_agent_jsonl(out2) if r.get("kind") == "item"]
    assert any(
        it.get("rule") == "meta.status-mirror-drift"
        and "rs6002" in str(it.get("location"))
        for it in items2
    ), items2

    rc_rep2, out_rep2, err_rep2 = _run_cli(
        ["meta", "repair", "rs6002", "--apply", "--dir", str(repo)]
    )
    assert rc_rep2 == 0, f"meta repair rs6002 failed: {err_rep2}\n{out_rep2}"
    repaired_prompt = r_prompt.read_text(encoding="utf-8")
    assert repaired_prompt.splitlines()[:3] == ["---", "id: rs6002", "---"]
    assert repaired_prompt.splitlines()[3].startswith("<!-- aw-managed:")
    assert "status:" not in "\n".join(repaired_prompt.splitlines()[:4])

    rc_final, out_final, err_final = _run_cli(
        ["check", "meta", "--agent", "--dir", str(repo)]
    )
    assert rc_final == 0, f"Post-repair check meta failed: {err_final}\n{out_final}"


@pytest.mark.core
def test_review_subject_path_bullet_preserved_without_unknown_field_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review records carrying `- Subject-Path:` pass m0001 field census with zero refusals."""
    repo = _init_repo(tmp_path, monkeypatch, name="rev_subj_path")
    rec = repo / ".aw" / "records"
    (rec / "plans" / "pending").mkdir(parents=True)
    (rec / "reviews").mkdir(parents=True)

    plan_rel = ".aw/records/plans/pending/20261124-demo-01-pl9101-sample.ipd.md"
    (repo / plan_rel).write_text(
        "# IPD: Sample\n\n"
        "- Id: pl9101\n"
        "- Status: reviewed\n"
        "- Set: demo\n"
        "- Order: 1\n"
        "- Short-Description: Sample plan\n\n"
        "## Workflow history\n\n"
        "- 2026-11-24 reviewed (tester): reviewed\n",
        encoding="utf-8",
    )
    rev_path = rec / "reviews" / "20261124-demo-01-pl9101-sample.review.md"
    rev_path.write_text(
        "# Review: Sample\n\n"
        "- Subject-Id: pl9101\n"
        "- Subject-Type: ipd\n"
        f"- Subject-Path: {plan_rel}\n"
        "- Reviewed-At: 2026-11-24\n"
        "- Reviewer: tester\n"
        "- Verdict: APPROVE\n"
        "- Findings: 0\n\n"
        "## Round 1\n\nClean review.\n",
        encoding="utf-8",
    )

    census = m0001_verify.build_field_census(repo)
    assert census["unknown_field_refusal_count"] == 0, census.get("refusals")
    assert census["unparseable_value_refusal_count"] == 0, census.get("refusals")

    m0001_convert.convert_records(
        repo,
        records_root=rec,
        repo_root=repo,
        sidecar_events={},
        migration_at="2026-11-24T00:00:00Z",
        record_types=m0001_convert.ALL_RECORD_TYPES,
    )
    assert f"## Subject-Path\n\n{plan_rel}" in rev_path.read_text(encoding="utf-8")


def test_m4apfh_review_headers_dates_historical_ipds_and_dry_run_scratch_cleanup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """15yon-qor74: AW review fields, timestamped/annotated dates, historical IPD bullets, and dry-run scratch cleanup."""
    repo = _init_repo(tmp_path, monkeypatch, name="m4apfh_full")
    rec = repo / ".aw" / "records"
    (rec / "plans" / "executed").mkdir(parents=True)
    (rec / "plans" / "superseded").mkdir(parents=True)
    (rec / "reviews").mkdir(parents=True)

    # 1. Executed historical plan with timestamped Date + named & arbitrary legacy bullets
    exec_rel = ".aw/records/plans/executed/20260810-demo-01-pl9201-hist-exec.ipd.md"
    (repo / exec_rel).write_text(
        "# IPD: Historical Executed\n\n"
        "- Id: pl9201\n"
        "- Status: executed\n"
        "- Date: 2026-08-10 21:00\n"
        "- Set: demo\n"
        "- Order: 1\n"
        "- Risk tier: low\n"
        "- Parent: 000aaa\n"
        "- Grandparent: 000bbb\n"
        "- Prior-Status: approved\n"
        "- Relationship: split-from 000aaa\n"
        "- Requested by: maintainer\n"
        "- Custom-Historical-Banner: legacy value preserved\n"
        "- Short-Description: Historical executed plan\n\n"
        "## Workflow history\n\n"
        "- 2026-08-10 executed (tester): done\n",
        encoding="utf-8",
    )

    # 2. Superseded historical plan with parenthetically annotated Date
    sup_rel = ".aw/records/plans/superseded/20260723-demo-02-pl9202-hist-sup.ipd.md"
    (repo / sup_rel).write_text(
        "# IPD: Historical Superseded\n\n"
        "- Id: pl9202\n"
        "- Status: superseded\n"
        "- Date: 2026-07-23 (fleshed from stub 2026-08-07)\n"
        "- Set: demo\n"
        "- Order: 2\n"
        "- Short-Description: Historical superseded plan\n\n"
        "## Workflow history\n\n"
        "- 2026-08-07 superseded (tester): replaced\n",
        encoding="utf-8",
    )

    # 3. Review record carrying all 7 AW-emitted review header fields
    rev_path = rec / "reviews" / "20260810-demo-01-pl9201-hist-exec.review.md"
    rev_path.write_text(
        "# Review: Historical Executed\n\n"
        "- Subject-Id: pl9201\n"
        "- Subject-Type: ipd\n"
        f"- Subject-Path: {exec_rel}\n"
        "- Review-Depth: standard\n"
        "- Date: 2026-08-10 21:30\n"
        "- Id: rv9201\n"
        "- Plan: pl9201\n"
        "- Diff: abc123..def456\n"
        "- Kind: plan-review\n"
        "- Reviewer: tester\n"
        "- Verdict: APPROVE\n"
        "- Findings: 0\n\n"
        "## Round 1\n\nClean review.\n",
        encoding="utf-8",
    )

    subprocess.run(
        ["git", "-C", str(repo), "add", ".aw/records"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-m", "seed 15yon-qor74 fixture"],
        check=True,
        capture_output=True,
    )

    # Dry run passes census + round-trip and removes temporary scratch/ copy
    dry = m0001_metadata_v2.run(repo, apply=False)
    assert dry["status"] == "dry_run"
    assert dry["census"]["unknown_field_refusal_count"] == 0, dry["census"]["refusals"]
    assert dry["census"]["unparseable_value_refusal_count"] == 0, dry["census"][
        "refusals"
    ]
    assert dry["round_trip"]["passed"] is True, dry["round_trip"]["errors"]
    assert not Path(dry["scratch_dir"]).exists()

    # Apply and verify converted logs and preserved body sections
    applied = m0001_metadata_v2.run(repo, apply=True, commit=False)
    assert applied["status"] == "applied"

    log1_lines = (
        (rec / "meta" / "pl9201.jsonl")
        .read_text(encoding="utf-8")
        .splitlines(keepends=True)
    )
    state1, _, _, proj1 = artifact_meta.replay(
        "pl9201", "ipd", log1_lines, records_root=rec
    )
    assert state1.fields["created_day"] == "2026-08-10"
    assert proj1["reviews"][-1]["observed_day"] == "2026-08-10"

    exec_after = (repo / exec_rel).read_text(encoding="utf-8")
    for expected in (
        "## Risk tier\n\nlow",
        "## Parent\n\n000aaa",
        "## Grandparent\n\n000bbb",
        "## Prior-Status\n\napproved",
        "## Relationship\n\nsplit-from 000aaa",
        "## Requested by\n\nmaintainer",
        "## Custom-Historical-Banner\n\nlegacy value preserved",
    ):
        assert expected in exec_after

    log2_lines = (
        (rec / "meta" / "pl9202.jsonl")
        .read_text(encoding="utf-8")
        .splitlines(keepends=True)
    )
    state2, _, _, _ = artifact_meta.replay(
        "pl9202", "ipd", log2_lines, records_root=rec
    )
    assert state2.fields["created_day"] == "2026-07-23"
    sup_after = (repo / sup_rel).read_text(encoding="utf-8")
    assert "## Date-Note\n\nfleshed from stub 2026-08-07" in sup_after

    rev_after = rev_path.read_text(encoding="utf-8")
    for expected in (
        f"## Subject-Path\n\n{exec_rel}",
        "## Review-Depth\n\nstandard",
        "## Id\n\nrv9201",
        "## Plan\n\npl9201",
        "## Diff\n\nabc123..def456",
        "## Kind\n\nplan-review",
    ):
        assert expected in rev_after


@pytest.mark.core
def test_m4apfh_active_unknown_field_invalid_date_still_refused_and_cleans_scratch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Active pending plans still refuse unknown fields and invalid dates, while dry run still cleans scratch/."""
    repo = _init_repo(tmp_path, monkeypatch, name="m4apfh_refusal")
    rec = repo / ".aw" / "records"
    (rec / "plans" / "pending").mkdir(parents=True)
    (rec / "plans" / "pending" / "20261125-demo-01-pl9203-bad.ipd.md").write_text(
        "# IPD: Bad Active\n\n"
        "- Id: pl9203\n"
        "- Status: approved\n"
        "- Date: 2026-13-45\n"
        "- Set: demo\n"
        "- Order: 1\n"
        "- Totally-Bogus-Active-Key: nope\n"
        "- Short-Description: Bad active plan\n",
        encoding="utf-8",
    )
    subprocess.run(
        ["git", "-C", str(repo), "add", ".aw/records"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-m", "seed refusal fixture"],
        check=True,
        capture_output=True,
    )

    dry = m0001_metadata_v2.run(repo, apply=False)
    assert dry["census"]["unknown_field_refusal_count"] == 1
    assert dry["census"]["unparseable_value_refusal_count"] == 1
    assert not Path(dry["scratch_dir"]).exists()
