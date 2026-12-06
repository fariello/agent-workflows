"""Tests for aw find reading records once (IPD 62qup-paq20)."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Dict

import pytest

from agent_workflows import cli
from agent_workflows import plans_index as pi
from agent_workflows.term import Term
from tests.record_builder import RecordBuilder


PLAN_TEMPLATE = RecordBuilder().plan(
    title="{title}",
    when="2026-09-20",
    plan_role="child",
    set="{set_field}",
    history=["- 2026-09-20 created"],
    raw_fields={"Status": "{status}", "Order": "{order}", "Id": "{id6}"},
    text_only=True,
)

RESEARCH_TEMPLATE = RecordBuilder().research(
    when="2026-09-20",
    set="{set_id}",
    topic=[],
    model="",
    research_kind="findings",
    outcome="informational",
    summary="{summary}",
    consumed_by=[],
    body="# {title}\n\nBody text for research doc.\n",
    raw_fields={"id": "{id6}", "order": "{order}", "status": "{status}"},
    text_only=True,
)


@pytest.fixture
def tmp_repo(tmp_path: Path) -> Path:
    import json
    from agent_workflows import artifact_meta

    repo = tmp_path / "repo"
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "project.json").write_text(
        json.dumps({"metadata_schema": 2}) + "\n",
        encoding="utf-8",
    )
    rb = RecordBuilder(repo)
    plans_dir = repo / ".aw" / "records" / "plans"
    research_dir = repo / ".aw" / "records" / "research"

    # 1 & 2: Two sharing a Set (myset)
    rb.plan(
        title="Plan One",
        when="2026-09-20",
        plan_role="child",
        status="draft",
        set="myset",
        order=1,
        id6="pln001",
        slug="plan-one",
        disposition="pending",
    )
    rb.plan(
        title="Plan Two",
        when="2026-09-20",
        plan_role="child",
        status="draft",
        set="myset",
        order=2,
        id6="pln002",
        slug="plan-two",
        disposition="pending",
    )

    # 3: One executed
    rb.plan(
        title="Plan Three",
        when="2026-09-20",
        plan_role="child",
        status="executed",
        set="otherset",
        order=1,
        id6="pln003",
        slug="plan-three",
        disposition="executed",
        approval="2026-09-20, human: approved",
        readiness="go-pending-approval",
    )

    # 4: One in executed/202608/ shard
    p4_orig = rb.plan(
        title="Plan Four",
        when="2026-08-15",
        plan_role="child",
        status="executed",
        set="sharded",
        order=1,
        id6="pln004",
        slug="plan-four",
        disposition="executed",
        approval="2026-08-15, human: approved",
        readiness="go-pending-approval",
    )
    shard_dir = plans_dir / "executed" / "202608"
    shard_dir.mkdir(parents=True, exist_ok=True)
    p4_dst = shard_dir / p4_orig.name
    p4_orig.rename(p4_dst)
    artifact_meta.append(
        "pln004",
        [
            {
                "op": "rename",
                "verb": "archive",
                "path": f"plans/executed/202608/{p4_orig.name}",
                "message": "shard executed plan",
            }
        ],
        actor={"tool": "test"},
        project_context=artifact_meta.legacy_context(repo),
    )

    # 5: Plan five (normalized status 'draft')
    rb.plan(
        title="Plan Five",
        when="2026-09-20",
        plan_role="child",
        status="draft",
        set="statset",
        order=1,
        id6="pln005",
        slug="plan-five",
        disposition="pending",
    )

    # 6: One for unreadable test
    rb.plan(
        title="Plan Six",
        when="2026-09-20",
        plan_role="child",
        status="draft",
        set="unread",
        order=1,
        id6="pln006",
        slug="plan-six",
        disposition="pending",
    )

    # Research docs: 3 well-formed + 1 unparseable
    rb.research(
        id6="res001",
        when="2026-09-20",
        set="topic",
        order=1,
        slug="first-research",
        topic=[],
        model="",
        research_kind="findings",
        status="reference",
        outcome="informational",
        summary="first research",
        consumed_by=[],
        body="# First Research\n\nBody text for research doc.\n",
    )
    rb.research(
        id6="res002",
        when="2026-09-20",
        set="topic",
        order=2,
        slug="second-research",
        topic=[],
        model="",
        research_kind="findings",
        status="reference",
        outcome="informational",
        summary="second research",
        consumed_by=[],
        body="# Second Research\n\nBody text for research doc.\n",
    )
    rb.research(
        id6="res003",
        when="2026-09-20",
        set="othertopic",
        order=1,
        slug="third-research",
        topic=[],
        model="",
        research_kind="findings",
        status="todo",
        outcome="informational",
        summary="third research",
        consumed_by=[],
        body="# Third Research\n\nBody text for research doc.\n",
    )

    # 4: Unparseable filename under research_contract.parse_name
    r4 = research_dir / "conformance-results-template.md"
    r4.write_text(
        "# Conformance Results Template\n\nNo frontmatter block here.\n",
        encoding="utf-8",
    )

    return repo


def _audit_count_opens(target_prefix: str):
    opens: Dict[str, int] = {}

    def hook(event: str, args: tuple) -> None:
        # Count each READ once. The "open" audit event carries the path in args[0] and the mode in
        # args[1]; `io.open` raises it with a str mode ("r"), and before Python 3.10 `pathlib`'s
        # opener then called `os.open`, which raises "open" AGAIN with an int flags value. Counting
        # both reported 4 opens for 2 reads on 3.9 (measured on CI). Only the str-mode event is a read.
        if event == "open" and len(args) > 1 and isinstance(args[1], str):
            p = str(args[0])
            if target_prefix in p and p.endswith(".md"):
                opens[p] = opens.get(p, 0) + 1

    sys.addaudithook(hook)
    return opens


def test_a_find_plans_single_read_non_matched(tmp_repo: Path) -> None:
    plans_dir = tmp_repo / ".aw" / "records" / "plans"
    opens = _audit_count_opens(str(plans_dir))

    args = argparse.Namespace(
        dir=str(tmp_repo),
        id=None,
        set=None,
        status=None,
        topic=None,
        disposition=None,
    )
    term = Term(color=False)
    lines, paths, matches = cli._find_type_records(
        tmp_repo, "plans", ["pln001"], args, term
    )

    assert len(lines) == 1
    assert "pln001" in lines[0]

    all_plan_files = list(plans_dir.rglob("*.md"))
    assert len(all_plan_files) == 6

    matched_path = str(
        (plans_dir / "pending" / "20260920-myset-01-pln001-plan-one.ipd.md").resolve()
    )
    assert opens.get(matched_path, 0) <= 2

    for p in all_plan_files:
        p_str = str(p.resolve())
        if p_str != matched_path:
            count = opens.get(p_str, 0)
            assert (
                count == 1
            ), f"Non-matched plan {p.name} opened {count} times (expected 1)"


def test_b_find_research_single_read_non_matched(tmp_repo: Path) -> None:
    research_dir = tmp_repo / ".aw" / "records" / "research"
    opens = _audit_count_opens(str(research_dir))

    args = argparse.Namespace(
        dir=str(tmp_repo),
        id=None,
        set=None,
        status=None,
        topic=None,
        disposition=None,
    )
    term = Term(color=False)
    lines, paths, matches = cli._find_type_records(
        tmp_repo, "research", ["res001"], args, term
    )

    assert len(lines) == 1
    assert "res001" in lines[0]

    all_research_files = list(research_dir.rglob("*.md"))
    assert len(all_research_files) == 4

    matched_path = str(
        (research_dir / "20260920-topic-01-res001-first-research.findings.md").resolve()
    )
    assert opens.get(matched_path, 0) <= 2

    for p in all_research_files:
        p_str = str(p.resolve())
        if p_str != matched_path:
            count = opens.get(p_str, 0)
            if p.name == "conformance-results-template.md":
                # Unparseable non-record prose has no companion metadata log:
                # opened once by cold-cache orphan check (rb) and once by selector fallback (r).
                assert (
                    count <= 2
                ), f"Unparseable research doc {p.name} opened {count} times (expected <= 2)"
            else:
                assert (
                    count <= 1
                ), f"Non-matched research doc {p.name} opened {count} times (expected <= 1)"


def test_c_find_plans_setid_matches_oracle_and_shard_ordering(
    tmp_repo: Path,
) -> None:
    plans_dir = tmp_repo / ".aw" / "records" / "plans"

    # Evidence that the shard exists in the fixture
    shard_file = (
        plans_dir
        / "executed"
        / "202608"
        / "20260815-sharded-01-pln004-plan-four.ipd.md"
    )
    assert shard_file.is_file(), f"Fixture shard missing: {shard_file}"
    rel_shard = shard_file.relative_to(plans_dir).as_posix()
    assert rel_shard.startswith("executed/202608/")

    args = argparse.Namespace(
        dir=str(tmp_repo),
        id=None,
        set=None,
        status=None,
        topic=None,
        disposition=None,
    )
    term = Term(color=False)

    for selector in ["myset", "sharded"]:
        # Oracle: old algorithm using scan_plans
        entries, _drift = pi.scan_plans(plans_dir)
        matched_paths, _ = cli._resolve_selectors_with_kinds(
            tmp_repo, "plans", [selector]
        )
        matched = set(p.resolve() for p in matched_paths)
        oracle_results = [
            e
            for e in entries
            if (plans_dir / e.path).resolve() in matched
            or (tmp_repo / e.path).resolve() in matched
        ]
        oracle_lines = []
        for e in oracle_results:
            status = e.disposition or e.status or "-"
            status_txt, id6_txt = cli._find_status_and_id6(
                "plans", status, e.plan_id or "??????", term
            )
            set_txt = f"{e.set_id or '-':<14}"
            full_p = (plans_dir / e.path).resolve()
            try:
                rel_p = full_p.relative_to(tmp_repo.resolve()).as_posix()
            except Exception:
                rel_p = str(e.path).replace("\\", "/")
            disp_p = cli._highlight_filename_matches(rel_p, [selector], term)
            oracle_lines.append(f"{status_txt}  {id6_txt}  {set_txt}  {disp_p}")

        lines, paths, matches = cli._find_type_records(
            tmp_repo, "plans", [selector], args, term
        )
        assert lines == oracle_lines


def test_d_status_disagreement_record_matches_and_preserves_plans_index_status(
    tmp_repo: Path,
) -> None:
    plans_dir = tmp_repo / ".aw" / "records" / "plans"
    args = argparse.Namespace(
        dir=str(tmp_repo),
        id=None,
        set=None,
        status=None,
        topic=None,
        disposition=None,
    )
    term = Term(color=False)

    # 1. Matches per selector by id6
    lines, paths, matches = cli._find_type_records(
        tmp_repo, "plans", ["pln005"], args, term
    )
    assert len(lines) == 1
    assert "pln005" in lines[0]

    # 2. D-1 (77rat-mas57 / 33reh-nuq85): plans_index returns the canonical normalized status from artifact_meta.query
    entries, _ = pi.scan_plans(plans_dir)
    target = [e for e in entries if e.plan_id == "pln005"][0]
    assert target.status == "draft"


def test_e_unparseable_research_doc_produces_no_rows(tmp_repo: Path) -> None:
    args = argparse.Namespace(
        dir=str(tmp_repo),
        id=None,
        set=None,
        status=None,
        topic=None,
        disposition=None,
    )
    term = Term(color=False)

    # 'template' matches conformance-results-template.md by substring
    lines, paths, matches = cli._find_type_records(
        tmp_repo, "research", ["template"], args, term
    )
    # The display layer skips unparseable research docs, printing no rows
    assert lines == []
    assert paths == []
    assert len(matches) == 1
    assert matches[0].kind == "substring"


def test_f_unreadable_matched_plan_raises_permission_error(
    tmp_repo: Path,
) -> None:
    plans_dir = tmp_repo / ".aw" / "records" / "plans"
    p6 = plans_dir / "pending" / "20260920-unread-01-pln006-plan-six.ipd.md"

    if os.name == "nt":
        # Windows ignores chmod(0) for reads, so deny read the Windows way: a protected DACL
        # granting nothing (the same mechanism `private_file` uses to restrict secrets).
        import subprocess

        # Replace the whole DACL with one DENY-read for the current user (`*S-1-...` is icacls' SID
        # syntax). A deny ACE wins over any allow the admin token might otherwise match.
        from agent_workflows import private_file

        sid = private_file._current_user_sid()
        subprocess.run(
            ["icacls", str(p6), "/inheritance:r"], check=True, capture_output=True
        )
        subprocess.run(
            ["icacls", str(p6), "/deny", f"*{sid}:(R)"], check=True, capture_output=True
        )
        restore = lambda: subprocess.run(  # noqa: E731
            ["icacls", str(p6), "/reset"], capture_output=True
        )
    else:
        if os.getuid() == 0:
            pytest.skip("Running as root; chmod 0 does not deny read")
        p6.chmod(0o000)
        restore = lambda: p6.chmod(0o644)  # noqa: E731
    try:
        args = argparse.Namespace(
            dir=str(tmp_repo),
            id=None,
            set=None,
            status=None,
            topic=None,
            disposition=None,
        )
        term = Term(color=False)
        with pytest.raises(PermissionError):
            cli._find_type_records(tmp_repo, "plans", ["unread"], args, term)
    finally:
        restore()
