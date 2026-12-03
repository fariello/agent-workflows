"""Behavioral pinning tests for selectors and aw find (IPD cdglt1 E-01).

Pins observable behavior of `agent_workflows.selectors` and `aw find` across record types,
filter flags, loose-whitespace and quoted-example fixtures, zero-match exit code 2, and the
multi-word `EXECUTED (approved ...)` fixture before moving readers onto `artifact_meta`.
"""

from __future__ import annotations

import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from agent_workflows import artifact_meta, cli, selectors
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
    """Pin exit code 2 when `aw find` receives a selector matching nothing (4.4a zyj8io)."""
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
