"""Behavioral pinning tests for selectors and aw find (IPD 83buh-hej55 E-01).

Pins observable behavior of `agent_workflows.selectors` and `aw find` across record types,
filter flags, loose-whitespace and quoted-example fixtures, zero-match exit code 2, and the
multi-word `EXECUTED (approved ...)` fixture before moving readers onto `artifact_meta`.
"""

from __future__ import annotations

import argparse
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from agent_workflows import agent_schema, artifact_meta, cli, selectors
from agent_workflows.term import Term
from tests.record_builder import RecordBuilder

pytestmark = pytest.mark.core


def _run_find(repo: Path, *args: str) -> tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = cli.main(["find", *args, "--dir", str(repo)])
    return rc, out.getvalue(), err.getvalue()


def _build_fixture_repo(tmp_path: Path) -> dict[str, Path]:
    repo = tmp_path / "repo"
    recs = repo / ".aw" / "records"
    for sub in (
        "plans/pending",
        "plans/executed",
        "specs/to-review",
        "specs/approved",
        "backlog/open",
        "backlog/done",
        "research",
        "prompts/pending",
        "prompts/executed",
        "releases",
        "walkthroughs",
        "reviews",
    ):
        (recs / sub).mkdir(parents=True, exist_ok=True)

    b = RecordBuilder(repo)

    p1 = Path(
        b.plan(
            title="First Plan",
            id6="pln001",
            status="approved",
            when="2026-11-01",
            set="alpha",
            order=1,
            slug="first-plan",
            blocks_release="next",
            history=["- 2026-11-01 created"],
        )
    )

    p2 = Path(
        b.plan(
            title="Second Plan",
            id6="pln002",
            status="draft",
            when="2026-11-01",
            set="alpha",
            order=2,
            slug="second-plan",
            history=["- 2026-11-01 created"],
        )
    )

    s1 = Path(
        b.spec(
            title="Core Spec",
            id6="spc001",
            status="to-review",
            when="2026-11-01",
            set="spc001",
            order=1,
            slug="core-spec",
        )
    )

    b1 = Path(
        b.backlog(
            id6="bkl001",
            status="open",
            when="2026-11-01",
            set="bklset",
            order=1,
            slug="open-bug",
            work_kind="bug",
            priority="high",
            body="## Summary\nOpen bug item",
        )
    )

    r1 = Path(
        b.research(
            id6="res001",
            when="2026-11-01",
            set="resset",
            order=1,
            slug="topic-study",
            topic=["cache"],
            model="opus",
            research_kind="research-report",
            status="reference",
            outcome="informational",
            summary="Study of cache reads",
            consumed_by=[],
            body="# Topic Study\n\nBody text.\n",
        )
    )

    pr1 = Path(
        b.prompt(
            prompt_kind="research",
            id6="pr0001",
            set="prset1",
            order=1,
            slug="comment-prompt",
            status="pending",
            when="2026-11-01",
            body="# Comment Prompt\n\nPrompt text.",
        )
    )

    pr2 = Path(
        b.prompt(
            prompt_kind="research",
            id6="pr0002",
            set="prset2",
            order=1,
            slug="slot-prompt",
            status="executed",
            disposition="executed",
            when="2026-11-01",
            body="# Slot Prompt\n\nPrompt without comment.",
        )
    )

    rel1 = Path(
        b.release(
            id6="rel001",
            status="planned",
            when="2026-11-01",
            set="relset",
            order=1,
            slug="v2",
        )
    )

    w1 = Path(
        b.walkthrough(
            id6="wlk001",
            when="2026-11-01",
            set="wlkset",
            order=1,
            slug="walkthrough",
            body="# Walkthrough: wlkset\n\n## Notes\nDone.",
        )
    )

    rev1 = Path(
        b.review(
            subject="pln001",
            subject_type="ipd",
            verdict="APPROVE",
            when="2026-11-01",
            set="alpha",
            order=1,
            slug="first-plan",
        )
    )

    return {
        "repo": repo,
        "p1": p1,
        "p2": p2,
        "s1": s1,
        "b1": b1,
        "r1": r1,
        "pr1": pr1,
        "pr2": pr2,
        "rel1": rel1,
        "w1": w1,
        "rev1": rev1,
    }


def test_selector_matching_per_type(tmp_path: Path) -> None:
    """Pin id6, Set, status, stem, and substring selector matching across record types."""
    fx = _build_fixture_repo(tmp_path)
    repo = fx["repo"]

    # Plans: id6, setid, status, stem, substring
    assert selectors.resolve(repo, "plans", "pln001").kind == selectors.MATCH_ID6
    assert selectors.resolve(repo, "plans", "pln001").paths == [fx["p1"].resolve()]

    res_set = selectors.resolve(repo, "plans", "alpha")
    assert res_set.kind == selectors.MATCH_SETID
    assert res_set.paths == sorted([fx["p1"].resolve(), fx["p2"].resolve()])

    res_status = selectors.resolve(repo, "plans", "approved")
    assert res_status.kind == selectors.MATCH_STATUS
    assert res_status.paths == [fx["p1"].resolve()]

    stem = fx["p2"].stem
    res_stem = selectors.resolve(repo, "plans", stem)
    assert res_stem.kind == selectors.MATCH_STEM
    assert res_stem.paths == [fx["p2"].resolve()]

    res_sub = selectors.resolve(repo, "plans", "second-plan")
    assert res_sub.kind == selectors.MATCH_SUBSTRING
    assert res_sub.paths == [fx["p2"].resolve()]

    # Specs, backlog, research, releases, walkthroughs, reviews
    assert selectors.resolve(repo, "specs", "to-review").kind == selectors.MATCH_STATUS
    assert selectors.resolve(repo, "specs", "spc001").kind == selectors.MATCH_ID6
    assert selectors.resolve(repo, "backlog", "open").kind == selectors.MATCH_STATUS
    assert selectors.resolve(repo, "backlog", "bklset").kind == selectors.MATCH_SETID
    assert selectors.resolve(repo, "research", "res001").kind == selectors.MATCH_ID6
    assert (
        selectors.resolve(repo, "research", "reference").kind == selectors.MATCH_STATUS
    )
    assert selectors.resolve(repo, "research", "resset").kind == selectors.MATCH_SETID
    assert selectors.resolve(repo, "releases", "planned").kind == selectors.MATCH_STATUS
    assert selectors.resolve(repo, "walkthroughs", "wlk001").kind == selectors.MATCH_ID6
    assert selectors.resolve(repo, "reviews", "pln001").paths == [fx["rev1"].resolve()]


def test_find_plans_id6_and_filter_flags(tmp_path: Path) -> None:
    """Pin `aw find plans <id6>` and --status/--status-not/--set/--id filters."""
    fx = _build_fixture_repo(tmp_path)
    repo = fx["repo"]

    rc, out, _ = _run_find(repo, "plans", "pln001", "--paths")
    assert rc == 0
    assert out.strip().splitlines() == [
        ".aw/records/plans/pending/20261101-alpha-01-pln001-first-plan.ipd.md"
    ]

    rc, out, _ = _run_find(repo, "plans", "--status", "draft", "--paths")
    assert rc == 0
    assert out.strip().splitlines() == [
        ".aw/records/plans/pending/20261101-alpha-02-pln002-second-plan.ipd.md"
    ]

    rc, out, _ = _run_find(
        repo, "plans", "--set", "alpha", "--status-not", "draft", "--paths"
    )
    assert rc == 0
    assert out.strip().splitlines() == [
        ".aw/records/plans/pending/20261101-alpha-01-pln001-first-plan.ipd.md"
    ]

    rc, out, _ = _run_find(repo, "plans", "--id", "pln002", "--paths")
    assert rc == 0
    assert out.strip().splitlines() == [
        ".aw/records/plans/pending/20261101-alpha-02-pln002-second-plan.ipd.md"
    ]


def test_find_research_and_prompts_rows(tmp_path: Path) -> None:
    """Pin `aw find research` and `aw find prompts` comment-first then slot rows."""
    fx = _build_fixture_repo(tmp_path)
    repo = fx["repo"]

    rc, out, _ = _run_find(repo, "research", "--agent")
    assert rc == 0
    items = [json.loads(ln) for ln in out.splitlines() if ln.strip()]
    research_items = [x for x in items if x.get("kind") == "item"]
    assert len(research_items) == 1
    assert research_items[0]["id6"] == "res001"
    assert research_items[0]["status"] == "reference"
    assert research_items[0]["set"] == "resset"

    rc, out, _ = _run_find(repo, "prompts", "--agent")
    assert rc == 0
    items = [json.loads(ln) for ln in out.splitlines() if ln.strip()]
    prompt_items = {x["path"]: x for x in items if x.get("kind") == "item"}
    assert len(prompt_items) == 2

    p1_rel = (
        ".aw/records/prompts/pending/20261101-prset1-01-pr0001-comment-prompt.prompt.md"
    )
    p2_rel = (
        ".aw/records/prompts/executed/20261101-prset2-01-pr0002-slot-prompt.prompt.md"
    )
    assert prompt_items[p1_rel]["id6"] == "pr0001"
    assert prompt_items[p1_rel]["set"] == "prset1"
    assert prompt_items[p1_rel]["status"] == "pending"
    assert prompt_items[p2_rel]["id6"] == "pr0002"
    assert prompt_items[p2_rel]["set"] == "prset2"
    assert prompt_items[p2_rel]["status"] == "executed"


def test_loose_whitespace_and_quoted_example_fixtures(tmp_path: Path) -> None:
    """Pin declared_id6, id6_ownership, and quoted-example bounding on log-format mirrors."""
    quoted = RecordBuilder().plan(
        title="Real",
        id6="real01",
        status="draft",
        body="## Example\n- Id: quot01\n- Status: approved\n- Blocks-Release: next",
        text_only=True,
    )
    st = artifact_meta.read_text(quoted, record_type="ipd")
    assert st.id6 == "real01"
    assert st.status == "draft"
    assert st.loose_blocks_release is None

    p_real = tmp_path / "20261101-demo-01-real01-real.ipd.md"
    p_real.write_text(quoted, encoding="utf-8")
    assert selectors.declared_id6(p_real) == "real01"
    assert selectors.declares_id6(p_real, "real01") is True
    assert selectors.declares_id6(p_real, "quot01") is False
    assert selectors.id6_ownership(p_real, "real01") == selectors.OWNERSHIP_DECLARED
    assert selectors.id6_ownership(p_real, "quot01") == selectors.OWNERSHIP_FOREIGN_ID


def test_find_zero_match_exits_2(tmp_path: Path) -> None:
    """Pin exit code 2 when `aw find` receives a selector matching nothing (4.4a 35xon-haf92)."""
    fx = _build_fixture_repo(tmp_path)
    repo = fx["repo"]

    rc, out, err = _run_find(repo, "plans", "zzzzzz", "--paths")
    assert rc == 2
    assert out == ""
    assert "zzzzzz" in err

    rc_agent, out_agent, _ = _run_find(repo, "plans", "zzzzzz", "--agent")
    assert rc_agent == 2
    rec = json.loads(out_agent.strip())
    assert rec["exit"] == 2
    assert rec["outcome"] == "cannot-run"


def _stamp_v2(repo: Path) -> None:
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "project.json").write_text(
        json.dumps({"metadata_schema": 2}) + "\n",
        encoding="utf-8",
    )


def test_find_non_utf8_files_surface_unreadable_without_crash(tmp_path: Path) -> None:
    """Pin non-UTF-8 fallback decode handling across plans, non-plan types, and filtered reviews (94hop-mip62)."""
    fx = _build_fixture_repo(tmp_path)
    repo = fx["repo"]
    _stamp_v2(repo)
    recs = repo / ".aw" / "records"

    bad_plan = recs / "plans" / "pending" / "20261101-alpha-03-pln003-bad-bytes.ipd.md"
    bad_plan.write_bytes(b"\xff\xfe\x00\x00invalid-plan-bytes")

    bad_spec = (
        recs / "specs" / "to-review" / "20261101-spc002-01-spc002-bad-spec.spec.md"
    )
    bad_spec.write_bytes(b"\xff\xfe\x00\x00invalid-spec-bytes")

    bad_res = recs / "research" / "20261101-resset-02-res002-bad-res.findings.md"
    bad_res.write_bytes(b"\xff\xfe\x00\x00invalid-research-bytes")

    bad_rev = recs / "reviews" / "20261101-alpha-01-pln001-bad-review.review.md"
    bad_rev.write_bytes(b"\xff\xfe\x00\x00invalid-review-bytes")

    # Plans: healthy plans returned, bad_plan withheld with one find.unreadable-record diagnostic.
    rc, out, err = _run_find(repo, "plans", "--agent")
    assert rc == 0 and err == ""
    lines = [json.loads(ln) for ln in out.splitlines() if ln.strip()]
    items = [r for r in lines if r.get("kind") == "item"]
    summary = lines[-1]
    assert {it["id6"] for it in items} == {"pln001", "pln002"}
    assert summary["kind"] == "summary"
    assert summary["outcome"] == "partial"
    assert summary["complete"] is False
    assert summary["exit"] == 0
    assert summary["next"] == "aw check meta --agent"
    assert agent_schema.validate_agent_record(summary) == []
    diags = summary.get("diagnostics", [])
    assert len(diags) == 1
    assert diags[0]["rule"] == "find.unreadable-record"
    assert diags[0]["severity"] == "warning"
    assert diags[0]["location"].endswith("20261101-alpha-03-pln003-bad-bytes.ipd.md")

    # --id and --disposition scoping must not warn about out-of-scope unreadable files.
    rc_id, out_id, err_id = _run_find(repo, "plans", "--id", "pln001", "--agent")
    assert rc_id == 0 and err_id == ""
    sum_id = [json.loads(ln) for ln in out_id.splitlines() if ln.strip()][-1]
    assert sum_id["outcome"] == "clean"
    assert sum_id["complete"] is True
    assert sum_id.get("diagnostics", []) == []

    disp_res = cli._find_type_records(
        repo,
        "plans",
        [],
        argparse.Namespace(
            dir=str(repo),
            id=None,
            set=None,
            status=None,
            status_not=None,
            topic=None,
            disposition="executed",
        ),
        Term(color=False),
    )
    assert disp_res.lines == []
    assert disp_res.invalid_records == []

    rc_bad_id, out_bad_id, err_bad_id = _run_find(
        repo, "plans", "--id", "pln003", "--agent"
    )
    assert rc_bad_id == 0 and err_bad_id == ""
    sum_bad_id = [json.loads(ln) for ln in out_bad_id.splitlines() if ln.strip()][-1]
    assert sum_bad_id["outcome"] == "partial"
    assert sum_bad_id["complete"] is False
    assert any(
        d["rule"] == "find.unreadable-record" and "pln003" in d["location"]
        for d in sum_bad_id.get("diagnostics", [])
    )

    # Specs (all-other-types branch)
    rc_s, out_s, err_s = _run_find(repo, "specs", "--agent")
    assert rc_s == 0 and err_s == ""
    s_lines = [json.loads(ln) for ln in out_s.splitlines() if ln.strip()]
    assert [r["id6"] for r in s_lines if r.get("kind") == "item"] == ["spc001"]
    s_sum = s_lines[-1]
    assert s_sum["outcome"] == "partial" and s_sum["complete"] is False
    assert agent_schema.validate_agent_record(s_sum) == []
    assert [d["rule"] for d in s_sum.get("diagnostics", [])] == [
        "find.unreadable-record"
    ]

    # Research branch
    rc_r, out_r, err_r = _run_find(repo, "research", "--agent")
    assert rc_r == 0 and err_r == ""
    r_lines = [json.loads(ln) for ln in out_r.splitlines() if ln.strip()]
    assert [r["id6"] for r in r_lines if r.get("kind") == "item"] == ["res001"]
    r_sum = r_lines[-1]
    assert r_sum["outcome"] == "partial" and r_sum["complete"] is False
    assert agent_schema.validate_agent_record(r_sum) == []
    assert [d["rule"] for d in r_sum.get("diagnostics", [])] == [
        "find.unreadable-record"
    ]

    # Filtered reviews (forces file read instead of _resolve_review_files_db_first)
    rc_rev, out_rev, err_rev = _run_find(
        repo, "reviews", "--status", "pending", "--agent"
    )
    assert rc_rev == 0 and err_rev == ""
    rev_sum = [json.loads(ln) for ln in out_rev.splitlines() if ln.strip()][-1]
    assert rev_sum["outcome"] == "partial" and rev_sum["complete"] is False
    assert agent_schema.validate_agent_record(rev_sum) == []
    assert any(
        d["rule"] == "find.unreadable-record"
        and "bad-review.review.md" in d["location"]
        for d in rev_sum.get("diagnostics", [])
    )


def test_find_corrupt_meta_log_withholds_fallback_and_excludes_reviews(
    tmp_path: Path,
) -> None:
    """Pin corrupt meta/<id6>.jsonl withholding across plans, research, and reviews (94hop-mip62)."""
    fx = _build_fixture_repo(tmp_path)
    repo = fx["repo"]
    _stamp_v2(repo)
    meta_dir = repo / ".aw" / "records" / "meta"

    (meta_dir / "pln001.jsonl").write_text("{corrupt json\n", encoding="utf-8")
    (meta_dir / "res001.jsonl").write_text("{corrupt json\n", encoding="utf-8")

    # Plans: pln001 withheld with find.incomplete-record; pln002 still emitted.
    rc, out, err = _run_find(repo, "plans", "--agent")
    assert rc == 0 and err == ""
    lines = [json.loads(ln) for ln in out.splitlines() if ln.strip()]
    items = [r for r in lines if r.get("kind") == "item"]
    summary = lines[-1]
    assert [it["id6"] for it in items] == ["pln002"]
    assert summary["outcome"] == "partial"
    assert summary["complete"] is False
    assert summary["exit"] == 0
    assert summary["next"] == "aw check meta --agent"
    assert agent_schema.validate_agent_record(summary) == []
    diags = summary.get("diagnostics", [])
    assert len(diags) == 1
    assert diags[0]["rule"] == "find.incomplete-record"
    assert "pln001" in diags[0]["location"]

    # --limit truncation preserves continuation next even when a record was withheld.
    rc_lim, out_lim, err_lim = _run_find(repo, "all", "--limit", "1", "--agent")
    assert rc_lim == 0 and err_lim == ""
    lim_lines = [json.loads(ln) for ln in out_lim.splitlines() if ln.strip()]
    lim_sum = lim_lines[-1]
    assert lim_sum["outcome"] == "partial"
    assert lim_sum["complete"] is False
    assert lim_sum["emitted"] == 1
    assert lim_sum["omitted"] > 0
    assert lim_sum["next"].startswith("aw find all ")
    assert "--limit " in lim_sum["next"]
    assert agent_schema.validate_agent_record(lim_sum) == []

    # Research: res001 withheld with find.incomplete-record.
    rc_r, out_r, err_r = _run_find(repo, "research", "--agent")
    assert rc_r == 0 and err_r == ""
    r_lines = [json.loads(ln) for ln in out_r.splitlines() if ln.strip()]
    assert [r for r in r_lines if r.get("kind") == "item"] == []
    r_sum = r_lines[-1]
    assert r_sum["outcome"] == "partial" and r_sum["complete"] is False
    assert any(
        d["rule"] == "find.incomplete-record" and "res001" in d["location"]
        for d in r_sum.get("diagnostics", [])
    )

    # Reviews carrying subject id6 pln001 in filename must NOT match incomplete_set.
    rc_rev, out_rev, err_rev = _run_find(
        repo, "reviews", "--status", "pending", "--agent"
    )
    assert rc_rev == 0 and err_rev == ""
    rev_sum = [json.loads(ln) for ln in out_rev.splitlines() if ln.strip()][-1]
    assert rev_sum["outcome"] == "clean"
    assert rev_sum["complete"] is True
    assert rev_sum.get("diagnostics", []) == []


def test_find_log_only_corrupt_meta_db_first_all_four_modes(tmp_path: Path) -> None:
    """Pin log-only corrupt meta/<id6>.jsonl surfacing in db_first_v2 mode across all 4 outputs (94hop-mip62)."""
    fx = _build_fixture_repo(tmp_path)
    repo = fx["repo"]
    _stamp_v2(repo)
    meta_dir = repo / ".aw" / "records" / "meta"
    (meta_dir / "bad001.jsonl").write_text("{corrupt log-only json\n", encoding="utf-8")

    # Type-scoped query without selector must stay clean for unknown-type log-only bad001.
    rc_p, out_p, err_p = _run_find(repo, "plans", "--agent")
    assert rc_p == 0 and err_p == ""
    p_sum = [json.loads(ln) for ln in out_p.splitlines() if ln.strip()][-1]
    assert p_sum["outcome"] == "clean"
    assert p_sum["complete"] is True
    assert p_sum.get("diagnostics", []) == []

    # 1. `aw find all` without narrowing filters across all 4 modes.
    rc_a, out_a, err_a = _run_find(repo, "all", "--agent")
    assert rc_a == 0 and err_a == ""
    a_lines = [json.loads(ln) for ln in out_a.splitlines() if ln.strip()]
    a_sum = a_lines[-1]
    assert a_sum["outcome"] == "partial"
    assert a_sum["complete"] is False
    assert a_sum["exit"] == 0
    assert a_sum["next"] == "aw check meta --agent"
    assert agent_schema.validate_agent_record(a_sum) == []
    assert any(
        d["rule"] == "find.incomplete-record"
        and d["location"] == ".aw/records/meta/bad001.jsonl"
        for d in a_sum.get("diagnostics", [])
    )

    rc_j, out_j, err_j = _run_find(repo, "all", "--json")
    assert rc_j == 0 and err_j == ""
    j_data = json.loads(out_j)
    assert j_data["status"] == "partial"
    assert j_data["complete"] is False
    assert j_data["exit_code"] == 0
    assert any(
        d["rule"] == "find.incomplete-record"
        and d["location"] == ".aw/records/meta/bad001.jsonl"
        for d in j_data.get("diagnostics", [])
    )

    rc_paths, out_paths, err_paths = _run_find(repo, "all", "--paths")
    assert rc_paths == 0
    path_lines = [ln for ln in out_paths.splitlines() if ln.strip()]
    assert path_lines and all(ln.endswith(".md") for ln in path_lines)
    assert "bad001" not in out_paths
    assert "find.incomplete-record" in err_paths and "bad001" in err_paths

    rc_h, out_h, err_h = _run_find(repo, "all", "--no-color")
    assert rc_h == 0 and err_h == ""
    assert "pln001" in out_h
    assert "find.incomplete-record" in out_h and "bad001" in out_h

    # 2. Explicit selector naming log-only bad001 (exempt from exit 2, zero healthy rows) across all 4 modes.
    rc_sa, out_sa, err_sa = _run_find(repo, "plans", "bad001", "--agent")
    assert rc_sa == 0 and err_sa == ""
    sa_lines = [json.loads(ln) for ln in out_sa.splitlines() if ln.strip()]
    assert len(sa_lines) == 1
    sa_sum = sa_lines[0]
    assert sa_sum["kind"] == "summary"
    assert sa_sum["outcome"] == "partial"
    assert sa_sum["complete"] is False
    assert sa_sum["total"] == 0
    assert sa_sum["emitted"] == 0
    assert sa_sum["omitted"] == 0
    assert agent_schema.validate_agent_record(sa_sum) == []
    assert any(
        d["rule"] == "find.incomplete-record"
        and d["location"] == ".aw/records/meta/bad001.jsonl"
        for d in sa_sum.get("diagnostics", [])
    )

    rc_sj, out_sj, err_sj = _run_find(repo, "plans", "bad001", "--json")
    assert rc_sj == 0 and err_sj == ""
    sj_data = json.loads(out_sj)
    assert sj_data["status"] == "partial"
    assert sj_data["complete"] is False
    assert sj_data["data"]["count"] == 0
    assert any(
        d["rule"] == "find.incomplete-record"
        and d["location"] == ".aw/records/meta/bad001.jsonl"
        for d in sj_data.get("diagnostics", [])
    )

    rc_sp, out_sp, err_sp = _run_find(repo, "plans", "bad001", "--paths")
    assert rc_sp == 0
    assert out_sp == ""
    assert "find.incomplete-record" in err_sp and "bad001" in err_sp

    rc_sh, out_sh, err_sh = _run_find(repo, "plans", "bad001", "--no-color")
    assert rc_sh == 0 and err_sh == ""
    assert "find.incomplete-record" in out_sh and "bad001" in out_sh
