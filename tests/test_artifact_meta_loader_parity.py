"""Legacy loader parity with today's readers (backlog `suth7l`).

The `artifact_meta` cache's legacy loader disagreed with `status_set`'s reader on 1388 of 3146
records of this repository (measured 2026-11-07) and wrote no per-type field rows at all. These
tests pin the three corrected behaviors on small fixture repositories, through the public read
interface (`artifact_meta.query`) and the cache's per-type tables:

1. a bullet block with NO `# ` title (every backlog item) is read;
2. YAML front matter is read for research records named by their KIND facet (`findings`,
   `roadmap`, ...), and the record is cached under the `research` registry type;
3. registry fields are written to the per-type table, and a cache built by an older loader is
   rebuilt rather than served.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from agent_workflows import artifact_meta as meta
from agent_workflows import status_set
from agent_workflows.migrations import m0001_metadata_v2

pytestmark = pytest.mark.core


def _ctx(tmp_path: Path):
    records = tmp_path / ".aw" / "records"
    state = tmp_path / ".aw" / "state"
    records.mkdir(parents=True)
    state.mkdir(parents=True)
    ctx = type("Ctx", (), {"logical_roots": {"records": records, "state": state}})
    return ctx, records, state


def _write(p: Path, text: str) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


BACKLOG = (
    "- Id: bkl001\n- Status: open\n- Set: bkl001\n- Priority: high\n- Work-Kind: bug\n"
    "- Blocks-Release: next\n- Summary: a backlog item has no title line\n\n"
    "## Workflow history\n- 2026-11-07 created (aw backlog): x\n\n## Problem\n\nBody.\n"
)
FINDINGS = (
    "---\nid: rsh001\ncreated: 20261016\nset: rset\norder: 01\nkind: findings\n"
    "status: active\noutcome: adopted\n---\n# Findings: something\n\nBody.\n"
)


def _seed_log_fixtures(ctx) -> None:
    meta.create(
        "bkl001",
        "backlog",
        {
            "status": "open",
            "set": "bkl001",
            "priority": "high",
            "work_kind": "bug",
            "blocks_release": "next",
            "summary": "a backlog item has no title line",
        },
        "\n## Problem\n\nBody.\n",
        destination="backlog/open/20261107-bkl001-01-bkl001-item.backlog.md",
        project_context=ctx,
    )
    meta.create(
        "rsh001",
        "research",
        {
            "status": "active",
            "set": "rset",
            "order": 1,
            "research_kind": "findings",
            "outcome": "adopted",
        },
        "\n# Findings: something\n\nBody.\n",
        destination="research/20261016-rset-01-rsh001-topic.findings.md",
        project_context=ctx,
    )
    meta.create(
        "pln001",
        "ipd",
        {
            "status": "approved",
            "set": "pset",
            "order": 1,
            "plan_role": "child",
            "priority": "medium",
            "work_kind": "feature",
            "item_dependencies": "executed:abc123",
            "title": "IPD: a plan",
        },
        "\n# IPD: a plan\n\n## Goal\n\nG.\n",
        destination="plans/pending/20261107-pset-01-pln001-a-plan.ipd.md",
        project_context=ctx,
    )


def test_untitled_backlog_bullets_are_read(tmp_path: Path):
    _, records, _ = _ctx(tmp_path)
    p = _write(
        records / "backlog" / "open" / "20261107-bkl001-01-bkl001-item.backlog.md",
        BACKLOG,
    )
    art_row, _ = m0001_metadata_v2.load_legacy_artifact(p, records)
    assert art_row["id6"] == "bkl001"
    assert art_row["type"] == "backlog"
    assert art_row["status"] == "open"
    assert art_row["set_id"] == "bkl001"


def test_research_kind_facet_record_reads_yaml_status_under_research_type(
    tmp_path: Path,
):
    _, records, _ = _ctx(tmp_path)
    p = _write(
        records / "research" / "20261016-rset-01-rsh001-topic.findings.md", FINDINGS
    )
    art_row, _ = m0001_metadata_v2.load_legacy_artifact(p, records)
    assert art_row["id6"] == "rsh001"
    assert art_row["type"] == "research"
    assert art_row["status"] == "active"
    assert art_row["set_id"] == "rset"
    assert art_row["fields"]["research_kind"] == "findings"
    assert art_row["fields"]["outcome"] == "adopted"


def test_registry_fields_reach_the_per_type_tables(tmp_path: Path):
    ctx, _records, state = _ctx(tmp_path)
    _seed_log_fixtures(ctx)
    meta.query(project_context=ctx)
    con = sqlite3.connect(str(state / "index.db"))
    try:
        assert con.execute(
            "select priority, work_kind, blocks_release from backlog where id6='bkl001'"
        ).fetchone() == ("high", "bug", "next")
        assert con.execute(
            "select research_kind, outcome from research where id6='rsh001'"
        ).fetchone() == ("findings", "adopted")
        assert con.execute(
            "select priority, work_kind, item_dependencies, plan_role from ipd where id6='pln001'"
        ).fetchone() == ("medium", "feature", "executed:abc123", "child")
    finally:
        con.close()


def test_cache_agrees_with_status_set_reader_on_every_fixture_record(tmp_path: Path):
    """The parity contract downstream plans rely on: id6, status, and set match across readers."""
    ctx, records, _ = _ctx(tmp_path)
    _seed_log_fixtures(ctx)
    by_path = {
        str((records / s.path).resolve()): s for s in meta.query(project_context=ctx)
    }
    inv = status_set.inventory_all_artifacts(tmp_path)
    assert len(inv) == 3
    for rec in inv:
        st = by_path[str(rec.path.resolve())]
        assert st.id6 == rec.id6
        assert st.status == (rec.status or "").lower()
        assert st.set_id == rec.set_id


def test_a_cache_built_by_an_older_loader_is_rebuilt_not_served(tmp_path: Path):
    ctx, _records, state = _ctx(tmp_path)
    _seed_log_fixtures(ctx)
    meta.query(project_context=ctx)
    con = sqlite3.connect(str(state / "index.db"))
    try:
        # Simulate a cache left by an older loader: stale status, no per-type row, old hash.
        con.execute("update artifacts set status=NULL where id6='bkl001'")
        con.execute("delete from backlog")
        con.execute("update meta set value='stale' where key='schema_hash'")
        con.commit()
    finally:
        con.close()
    [st] = meta.query(project_context=ctx, id6="bkl001")
    assert st.status == "open"
    con = sqlite3.connect(str(state / "index.db"))
    try:
        assert con.execute("select count(*) from backlog").fetchone()[0] == 1
    finally:
        con.close()
