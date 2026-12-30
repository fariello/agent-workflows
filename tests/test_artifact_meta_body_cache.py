"""Behavioral and invalidation tests for SQLite body metrics, batch history, research citations,
additive query filters, and persistent review-staleness cache helpers in ``artifact_meta``.

IPD 68guy-yox20 (Set attdbperf Order 01).
"""

from __future__ import annotations

import json
import os
import sqlite3
import stat
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from unittest.mock import patch

import pytest

from agent_workflows import artifact_meta as meta


pytestmark = pytest.mark.core


def _init_v2_repo(tmp_path: Path, name: str = "repo") -> tuple[Path, Any]:
    """Create a minimal metadata-v2 repository and return ``(repo_root, project_context)``."""
    repo = (tmp_path / name).resolve()
    recs = repo / ".aw" / "records"
    for sub in (
        "meta",
        "plans/pending",
        "plans/executed",
        "specs",
        "backlog",
        "backlog/done",
        "research",
        "walkthroughs",
    ):
        (recs / sub).mkdir(parents=True, exist_ok=True)
    cfg = repo / ".aw" / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "project.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "metadata_schema": 2,
                "preset": "private-target",
                "role": "target",
                "placements": {
                    "system": "target-tracked",
                    "config_project": "target-tracked",
                    "config_local": "target-ignored",
                    "state_durable": "target-tracked",
                    "state_runtime": "target-ignored",
                    "records": "target-tracked",
                },
                "records_backend": "repository",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return repo, meta.legacy_context(repo)


def _write_log(
    records_root: Path,
    id6: str,
    events: List[Dict[str, Any]],
) -> Path:
    log_path = records_root / "meta" / f"{id6}.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(
        "".join(json.dumps(ev, sort_keys=True) + "\n" for ev in events),
        encoding="utf-8",
    )
    return log_path


def _write_md(
    path: Path,
    id6: str,
    status: Optional[str],
    body: str,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fm_lines = ["---", f"id: {id6}"]
    if status is not None:
        fm_lines.append(f"status: {status}")
    fm_lines.append("---")
    text = "\n".join(fm_lines) + "\n" + body
    path.write_text(text, encoding="utf-8")
    return path


def _age_tree(root: Path, seconds: int = 10) -> None:
    """Push mtimes past ``_RACY_MTIME_WINDOW_NS`` so warm fast paths engage deterministically."""
    old_ns = time.time_ns() - (seconds * 1_000_000_000)
    for p in root.rglob("*"):
        if p.is_file():
            os.utime(p, ns=(old_ns, old_ns))


# --------------------------------------------------------------------------------------
# E-01: Schema, indexes, LOADER_VERSION, auto-rebuild, and removed-file cleanup
# --------------------------------------------------------------------------------------


def test_schema_tables_indexes_and_loader_version(tmp_path: Path) -> None:
    records_root = tmp_path / "records"
    records_root.mkdir()
    assert meta.LOADER_VERSION.startswith("log_v")
    assert int(meta.LOADER_VERSION.removeprefix("log_v")) >= 2
    assert len(meta.CACHE_TABLES_4_5A) == 44
    for tbl in (
        "body_metrics",
        "changed_paths",
        "open_questions",
        "plan_items",
        "research_citations",
        "review_staleness_cache",
        "turn_items",
        "turns",
    ):
        assert tbl in meta.CACHE_TABLES_4_5A

    conn = sqlite3.connect(":memory:")
    try:
        meta.init_cache(conn, records_root)
        tables = sorted(
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        )
        assert tables == sorted(meta.CACHE_TABLES_4_5A)

        indexes = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='index'"
            ).fetchall()
        }
        assert "idx_artifacts_path" in indexes
        assert "idx_body_metrics_id6" in indexes
        assert "idx_research_citations_target" in indexes

        bm_cols = [
            r[1] for r in conn.execute("PRAGMA table_info(body_metrics)").fetchall()
        ]
        assert bm_cols == [
            "path",
            "id6",
            "mtime_ns",
            "size",
            "oqs",
            "rqs",
            "exec_checked",
            "exec_total",
            "valid_checked",
            "valid_total",
            "has_research_body",
            "detail_kind",
            "detail_text",
        ]
        rc_cols = [
            r[1]
            for r in conn.execute("PRAGMA table_info(research_citations)").fetchall()
        ]
        assert rc_cols == ["citer_path", "citer_id6", "target_id6"]
        rs_cols = [
            r[1]
            for r in conn.execute(
                "PRAGMA table_info(review_staleness_cache)"
            ).fetchall()
        ]
        assert rs_cols == [
            "rel_posix",
            "head_sha",
            "plan_mtime_ns",
            "plan_size",
            "log_mtime_ns",
            "log_size",
            "reviewed_commit",
            "reasons_json",
            "question_ids_json",
        ]
    finally:
        conn.close()


def test_auto_rebuild_from_older_schema_hash_on_disk(tmp_path: Path) -> None:
    repo, ctx = _init_v2_repo(tmp_path, "rebuild_repo")
    records_root = Path(ctx.logical_roots["records"])
    state_root = Path(ctx.logical_roots["state"])

    plan_rel = "plans/executed/20261203-s1-01-pln001-demo.ipd.md"
    _write_md(
        records_root / plan_rel,
        "pln001",
        "executed",
        "# IPD: Rebuild demo\n\nCites RSCH-rsc001.\n\n- [x] E-01 Done\n- [x] V-01 Pass\n",
    )
    _write_log(
        records_root,
        "pln001",
        [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-12-03T10:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": plan_rel,
                "fields": {
                    "type": "ipd",
                    "status": "executed",
                    "set": "s1",
                    "order": 1,
                },
            }
        ],
    )

    # Seed an older pre-log_v2 index.db on disk by overwriting meta.schema_hash and
    # dropping the new tables.
    db_path = state_root / "index.db"
    conn_seed = meta.open_cache(records_root, state_root)
    with conn_seed:
        conn_seed.execute("DROP TABLE body_metrics")
        conn_seed.execute("DROP TABLE research_citations")
        conn_seed.execute("DROP TABLE review_staleness_cache")
        conn_seed.execute(
            "UPDATE meta SET value = ? WHERE key = 'schema_hash'",
            ("stale_log_v1_schema_hash",),
        )
    conn_seed.close()

    # Re-opening via public read APIs detects the hash mismatch, rebuilds all 30 tables,
    # and populates body_metrics + research_citations automatically.
    metrics = meta.body_metrics_batch(paths=[plan_rel], project_context=ctx)
    assert plan_rel in metrics
    assert metrics[plan_rel].exec_progress == (1, 1)
    assert metrics[plan_rel].valid_progress == (1, 1)
    assert meta.query_research_citations(project_context=ctx) == {"rsc001"}

    conn_verify = sqlite3.connect(str(db_path))
    try:
        tables = sorted(
            r[0]
            for r in conn_verify.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        )
        assert tables == sorted(meta.CACHE_TABLES_4_5A)
        shash = conn_verify.execute(
            "SELECT value FROM meta WHERE key = 'schema_hash'"
        ).fetchone()[0]
        assert shash == meta.compute_schema_hash()
    finally:
        conn_verify.close()


def test_removed_markdown_deletes_files_body_metrics_and_citations(
    tmp_path: Path,
) -> None:
    repo, ctx = _init_v2_repo(tmp_path, "remove_repo")
    records_root = Path(ctx.logical_roots["records"])
    state_root = Path(ctx.logical_roots["state"])

    plan_rel = "plans/executed/20261203-s1-01-pln002-removable.ipd.md"
    plan_file = _write_md(
        records_root / plan_rel,
        "pln002",
        "executed",
        "# IPD: Removable\n\nReferences RSCH-rsc002.\n\n- [x] E-01 Step\n",
    )
    _write_log(
        records_root,
        "pln002",
        [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-12-03T10:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": plan_rel,
                "fields": {"type": "ipd", "status": "executed", "set": "s1"},
            }
        ],
    )

    assert plan_rel in meta.body_metrics_batch(paths=[plan_rel], project_context=ctx)
    assert meta.query_research_citations(project_context=ctx) == {"rsc002"}

    plan_file.unlink()

    assert meta.body_metrics_batch(paths=[plan_rel], project_context=ctx) == {}
    assert meta.query_research_citations(project_context=ctx) == set()

    conn = sqlite3.connect(str(state_root / "index.db"))
    try:
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM files WHERE path = ?", (plan_rel,)
            ).fetchone()[0]
            == 0
        )
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM body_metrics WHERE path = ?", (plan_rel,)
            ).fetchone()[0]
            == 0
        )
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM research_citations WHERE citer_path = ?",
                (plan_rel,),
            ).fetchone()[0]
            == 0
        )
    finally:
        conn.close()


# --------------------------------------------------------------------------------------
# E-02: body_metrics projection, (mtime_ns, size) invalidation, lazy content_digest
# --------------------------------------------------------------------------------------


def test_body_metrics_extraction_invalidation_and_zero_reread_on_untouched(
    tmp_path: Path,
) -> None:
    repo, ctx = _init_v2_repo(tmp_path, "metrics_repo")
    records_root = Path(ctx.logical_roots["records"])

    plan_rel = "plans/pending/20261203-s1-01-pln010-work.ipd.md"
    plan_file = _write_md(
        records_root / plan_rel,
        "pln010",
        "approved",
        (
            "# IPD: Plan fallback title\n\n"
            "- [x] E-01 First\n"
            "- [ ] E-02 Second\n"
            "- [x] V-01 First check\n"
            "- [ ] V-02 Second check\n"
            "- [ ] V-03 Third check\n\n"
            "## Open questions\n\n"
            "### OQ-01: Unresolved question\n"
            "- Status: open\n\n"
            "### OQ-02: Resolved question\n"
            "- Status: resolved\n\n"
            "### RQ-01: Already answered\n"
        ),
    )
    _write_log(
        records_root,
        "pln010",
        [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-12-03T10:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": plan_rel,
                "fields": {"type": "ipd", "status": "approved", "set": "s1"},
            }
        ],
    )

    res_body_rel = "research/20261203-r1-01-rsc010-with-body.findings.md"
    _write_md(
        records_root / res_body_rel,
        "rsc010",
        "active",
        "<!-- aw-managed: test -->\n\n# Research findings\n\nReal body paragraph.\n",
    )
    _write_log(
        records_root,
        "rsc010",
        [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-12-03T10:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": res_body_rel,
                "fields": {"type": "research", "status": "active", "set": "r1"},
            }
        ],
    )

    res_empty_rel = "research/20261203-r1-02-rsc011-empty-prompt.research-prompt.md"
    _write_md(
        records_root / res_empty_rel,
        "rsc011",
        "todo",
        "<!-- aw-managed: banner only -->\n\n   \n",
    )
    _write_log(
        records_root,
        "rsc011",
        [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-12-03T10:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": res_empty_rel,
                "fields": {"type": "research", "status": "todo", "set": "r1"},
            }
        ],
    )

    spec_rel = "specs/20261203-sp1-01-spc010-spec.spec.md"
    _write_md(
        records_root / spec_rel,
        "spc010",
        "approved",
        "- Summary: Explicit summary detail\n\n# Spec Title\n",
    )
    _write_log(
        records_root,
        "spc010",
        [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-12-03T10:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": spec_rel,
                "fields": {"type": "spec", "status": "approved", "set": "sp1"},
            }
        ],
    )

    # Initial load
    by_path = meta.body_metrics_batch(
        paths=[plan_rel, res_body_rel, res_empty_rel, spec_rel],
        project_context=ctx,
    )
    assert isinstance(by_path[plan_rel], meta.BodyMetrics)
    assert by_path[plan_rel].id6 == "pln010"
    assert by_path[plan_rel].oqs == 1
    assert by_path[plan_rel].rqs == 2
    assert by_path[plan_rel].exec_progress == (1, 2)
    assert by_path[plan_rel].valid_progress == (1, 3)
    assert by_path[plan_rel].has_research_body is False
    assert by_path[plan_rel].detail_kind == "title"
    assert by_path[plan_rel].detail_text == "Plan fallback title"

    assert by_path[res_body_rel].has_research_body is True
    assert by_path[res_body_rel].exec_progress is None
    assert by_path[res_empty_rel].has_research_body is False

    assert by_path[spec_rel].detail_kind == "summary"
    assert by_path[spec_rel].detail_text == "Explicit summary detail"
    assert by_path[spec_rel].exec_progress is None

    # Lookup by id6s returns identical BodyMetrics keyed by id6
    by_id = meta.body_metrics_batch(
        id6s=["pln010", "rsc010", "rsc011", "spc010"],
        project_context=ctx,
    )
    assert by_id["pln010"] == by_path[plan_rel]
    assert by_id["rsc010"] == by_path[res_body_rel]
    assert by_id["rsc011"] == by_path[res_empty_rel]
    assert by_id["spc010"] == by_path[spec_rel]

    # Empty / omitted inputs short-circuit without opening SQLite
    assert meta.body_metrics_batch(project_context=ctx) == {}
    assert meta.body_metrics_batch(paths=[], project_context=ctx) == {}
    assert meta.body_metrics_batch(id6s=[], project_context=ctx) == {}
    with pytest.raises(ValueError):
        meta.body_metrics_batch(paths=[plan_rel], id6s=["pln010"], project_context=ctx)

    # Age all files past the racy-mtime window and re-sync mtimes in cache once
    _age_tree(records_root, seconds=15)
    meta.body_metrics_batch(paths=[plan_rel], project_context=ctx)

    # Warm check with untouched files must read zero bytes from disk
    read_paths: List[Path] = []
    orig_read_bytes = Path.read_bytes

    def _spy_read_bytes(self: Path) -> bytes:
        read_paths.append(self)
        return orig_read_bytes(self)

    with patch.object(Path, "read_bytes", _spy_read_bytes):
        warm = meta.body_metrics_batch(
            paths=[plan_rel, res_body_rel, spec_rel],
            project_context=ctx,
        )
    assert read_paths == []
    assert warm[plan_rel].exec_progress == (1, 2)

    # Modify ONLY plan_file; verify ONLY plan_file is re-read and metrics update
    _write_md(
        plan_file,
        "pln010",
        "approved",
        "# IPD: Updated title\n\n- [x] E-01 First\n- [x] E-02 Second\n- [x] V-01 Done\n",
    )
    read_paths.clear()
    with patch.object(Path, "read_bytes", _spy_read_bytes):
        updated = meta.body_metrics_batch(paths=[plan_rel], project_context=ctx)
    assert [p.resolve() for p in read_paths] == [plan_file.resolve()]
    assert updated[plan_rel].oqs == 0
    assert updated[plan_rel].rqs == 0
    assert updated[plan_rel].exec_progress == (2, 2)
    assert updated[plan_rel].valid_progress == (1, 1)
    assert updated[plan_rel].detail_text == "Updated title"


def test_check_freshness_lazy_digest_racy_mtime_and_extra_root_dirs(
    tmp_path: Path,
) -> None:
    repo, ctx = _init_v2_repo(tmp_path, "extra_roots_repo")
    records_root = Path(ctx.logical_roots["records"])

    # 1. File in records_root edited within _RACY_MTIME_WINDOW_NS with identical (size, mtime_ns)
    rec_rel = "plans/executed/20261203-s1-01-pln020-racy.ipd.md"
    rec_file = _write_md(
        records_root / rec_rel,
        "pln020",
        "executed",
        "# IPD: Racy check\n\nCites RSCH-aaa111.\n",
    )
    _write_log(
        records_root,
        "pln020",
        [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-12-03T10:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": rec_rel,
                "fields": {"type": "ipd", "status": "executed", "set": "s1"},
            }
        ],
    )

    # 2. File in extra_root_dirs (.agents/plans/executed/...) stored with @repo/ prefix
    extra_rel = "@repo/.agents/plans/executed/20261203-s1-02-pln021-legacy.ipd.md"
    extra_file = _write_md(
        repo / ".agents/plans/executed/20261203-s1-02-pln021-legacy.ipd.md",
        "pln021",
        "executed",
        "# IPD: Extra root\n\nCites RSCH-bbb111.\n",
    )
    _write_log(
        records_root,
        "pln021",
        [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-12-03T10:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": extra_rel,
                "fields": {"type": "ipd", "status": "executed", "set": "s1"},
            }
        ],
    )

    # Keep both files deterministically inside the racy window even on slow CI runners.
    with patch.object(meta, "_RACY_MTIME_WINDOW_NS", 60_000_000_000):
        assert meta.query_research_citations(project_context=ctx) == {
            "aaa111",
            "bbb111",
        }

        # Same-size, same-mtime edit inside racy window on BOTH records_root and extra_root_dirs
        rec_st = rec_file.stat()
        _write_md(
            rec_file,
            "pln020",
            "executed",
            "# IPD: Racy check\n\nCites RSCH-aaa222.\n",
        )
        assert rec_file.stat().st_size == rec_st.st_size
        os.utime(rec_file, ns=(rec_st.st_atime_ns, rec_st.st_mtime_ns))

        extra_st = extra_file.stat()
        _write_md(
            extra_file,
            "pln021",
            "executed",
            "# IPD: Extra root\n\nCites RSCH-bbb222.\n",
        )
        assert extra_file.stat().st_size == extra_st.st_size
        os.utime(extra_file, ns=(extra_st.st_atime_ns, extra_st.st_mtime_ns))

        assert meta.query_research_citations(project_context=ctx) == {
            "aaa222",
            "bbb222",
        }

    # Size-changing edit on extra_root_dirs also detected after aging past racy window
    _age_tree(records_root, seconds=15)
    _age_tree(repo / ".agents", seconds=15)
    meta.query_research_citations(project_context=ctx)

    _write_md(
        extra_file,
        "pln021",
        "executed",
        "# IPD: Extra root updated\n\nCites RSCH-bbb333 and extra text.\n",
    )
    assert meta.query_research_citations(project_context=ctx) == {"aaa222", "bbb333"}


# --------------------------------------------------------------------------------------
# E-03: query_research_citations, last_history_batch, and additive query filters
# --------------------------------------------------------------------------------------


def test_query_research_citations_transitions_and_filtering(tmp_path: Path) -> None:
    repo, ctx = _init_v2_repo(tmp_path, "citations_repo")
    records_root = Path(ctx.logical_roots["records"])
    state_root = Path(ctx.logical_roots["state"])

    # Executed plan citing RSCH- and valid research filename
    exec_plan_rel = "plans/executed/20261203-s1-01-pln100-exec.ipd.md"
    _write_md(
        records_root / exec_plan_rel,
        "pln100",
        "executed",
        (
            "# IPD: Executed plan\n\n"
            "Uses RSCH-rsc101 and 20261203-rset-01-rsc102-topic.findings.md.\n"
        ),
    )
    _write_log(
        records_root,
        "pln100",
        [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-12-03T10:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": exec_plan_rel,
                "fields": {"type": "ipd", "status": "executed", "set": "s1"},
            }
        ],
    )

    # Pending plan citation must NOT count
    pend_plan_rel = "plans/pending/20261203-s1-02-pln101-pend.ipd.md"
    _write_md(
        records_root / pend_plan_rel,
        "pln101",
        "approved",
        "# IPD: Pending plan\n\nMentions RSCH-rsc103.\n",
    )
    _write_log(
        records_root,
        "pln101",
        [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-12-03T10:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": pend_plan_rel,
                "fields": {"type": "ipd", "status": "approved", "set": "s1"},
            }
        ],
    )

    # Research doc citing another research doc must NEVER count
    res_rel = "research/20261203-rset-02-rsc104-other.findings.md"
    _write_md(
        records_root / res_rel,
        "rsc104",
        "reference",
        "# Findings\n\nSee RSCH-rsc105.\n",
    )
    _write_log(
        records_root,
        "rsc104",
        [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-12-03T10:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": res_rel,
                "fields": {"type": "research", "status": "reference", "set": "rset"},
            }
        ],
    )

    # Spec starts approved (not implemented), citing RSCH-rsc106
    spec_rel = "specs/20261203-sp1-01-spc100-feature.spec.md"
    spec_file = _write_md(
        records_root / spec_rel,
        "spc100",
        "approved",
        "# Spec: Feature\n\nGrounded in RSCH-rsc106.\n",
    )
    spec_events = [
        {
            "v": 1,
            "seq": 1,
            "append": 1,
            "at": "2026-12-03T10:00:00Z",
            "actor": {"tool": "test"},
            "op": "create",
            "path": spec_rel,
            "fields": {"type": "spec", "status": "approved", "set": "sp1"},
        }
    ]
    _write_log(records_root, "spc100", spec_events)

    # Backlog starts open (not done), citing RSCH-rsc107
    bkl_rel = "backlog/20261203-bk1-01-bkl100-item.backlog.md"
    bkl_file = _write_md(
        records_root / bkl_rel,
        "bkl100",
        "open",
        "# Backlog: Item\n\nFollows RSCH-rsc107.\n",
    )
    bkl_events = [
        {
            "v": 1,
            "seq": 1,
            "append": 1,
            "at": "2026-12-03T10:00:00Z",
            "actor": {"tool": "test"},
            "op": "create",
            "path": bkl_rel,
            "fields": {"type": "backlog", "status": "open", "set": "bk1"},
        }
    ]
    _write_log(records_root, "bkl100", bkl_events)

    # Before transitions: only executed plan's citations are visible
    assert meta.query_research_citations(project_context=ctx) == {"rsc101", "rsc102"}
    assert meta.query_research_citations([], project_context=ctx) == set()
    assert meta.query_research_citations(
        ["rsc101", "rsc103", "rsc999"], project_context=ctx
    ) == {"rsc101"}

    # Age markdown files so they are not re-read when only meta logs change
    _age_tree(records_root, seconds=15)
    meta.query_research_citations(project_context=ctx)

    # Transition spec -> implementing -> implemented and backlog -> done in meta logs ONLY (untouched .md)
    spec_mtime_before = spec_file.stat().st_mtime_ns
    bkl_mtime_before = bkl_file.stat().st_mtime_ns
    _write_log(
        records_root,
        "spc100",
        spec_events
        + [
            {
                "v": 1,
                "seq": 2,
                "append": 2,
                "at": "2026-12-03T10:30:00Z",
                "actor": {"tool": "test"},
                "op": "transition",
                "from": "approved",
                "to": "implementing",
            },
            {
                "v": 1,
                "seq": 3,
                "append": 3,
                "at": "2026-12-03T11:00:00Z",
                "actor": {"tool": "test"},
                "op": "transition",
                "from": "implementing",
                "to": "implemented",
            },
        ],
    )
    _write_log(
        records_root,
        "bkl100",
        bkl_events
        + [
            {
                "v": 1,
                "seq": 2,
                "append": 2,
                "at": "2026-12-03T11:05:00Z",
                "actor": {"tool": "test"},
                "op": "transition",
                "from": "open",
                "to": "done",
            }
        ],
    )

    assert spec_file.stat().st_mtime_ns == spec_mtime_before
    assert bkl_file.stat().st_mtime_ns == bkl_mtime_before
    assert meta.query_research_citations(project_context=ctx) == {
        "rsc101",
        "rsc102",
        "rsc106",
        "rsc107",
    }

    # Chunked >500 candidate_ids
    many_candidates = [f"zz{i:04d}" for i in range(525)] + ["rsc106", "rsc102"]
    assert meta.query_research_citations(many_candidates, project_context=ctx) == {
        "rsc102",
        "rsc106",
    }

    # Confirm SQLite query plan uses the new indexes
    conn = sqlite3.connect(str(state_root / "index.db"))
    try:
        plan_lines = [
            r[3]
            for r in conn.execute(
                """EXPLAIN QUERY PLAN
                   SELECT DISTINCT rc.target_id6
                   FROM research_citations rc
                   JOIN artifacts a ON a.path = rc.citer_path
                   WHERE a.valid = 1 AND rc.target_id6 IN ('rsc101', 'rsc102')"""
            ).fetchall()
        ]
        joined_plan = " | ".join(plan_lines)
        assert "idx_research_citations_target" in joined_plan
        assert "idx_artifacts_path" in joined_plan
    finally:
        conn.close()


def test_last_history_batch_parity_chunking_and_monkeypatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, ctx = _init_v2_repo(tmp_path, "history_repo")
    records_root = Path(ctx.logical_roots["records"])

    # 1. Record with post-cutover events (append >= 1)
    _write_log(
        records_root,
        "his001",
        [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-12-01T08:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": "plans/pending/his001.ipd.md",
                "fields": {"type": "ipd", "status": "draft", "set": "h"},
            },
            {
                "v": 1,
                "seq": 2,
                "append": 2,
                "at": "2026-12-03T14:30:00Z",
                "actor": {"tool": "test"},
                "op": "transition",
                "from": "draft",
                "to": "approved",
            },
        ],
    )
    # 2. Checkpoint-only migrated record (append == 0, last_history_day set)
    _write_log(
        records_root,
        "his002",
        [
            {
                "v": 1,
                "seq": 0,
                "append": 0,
                "at": "2026-11-01T00:00:00Z",
                "actor": {"tool": "migrate"},
                "op": "checkpoint",
                "path": "plans/executed/his002.ipd.md",
                "fields": {
                    "type": "ipd",
                    "status": "executed",
                    "set": "h",
                    "last_history_day": "2026-10-15",
                },
            }
        ],
    )
    # 3. Checkpoint-only record with no last_history_day -> (None, None)
    _write_log(
        records_root,
        "his003",
        [
            {
                "v": 1,
                "seq": 0,
                "append": 0,
                "at": "2026-11-01T00:00:00Z",
                "actor": {"tool": "migrate"},
                "op": "checkpoint",
                "path": "plans/pending/his003.ipd.md",
                "fields": {"type": "ipd", "status": "draft", "set": "h"},
            }
        ],
    )

    assert meta.last_history_batch([], project_context=ctx) == {}

    known_ids = ["his001", "his002", "his003"]
    expected = {i: meta.last_history(i, project_context=ctx) for i in known_ids}
    assert expected == {
        "his001": ("2026-12-03T14:30:00Z", "time"),
        "his002": ("2026-10-15", "day"),
        "his003": (None, None),
    }

    # Parity without states= and with unknown ID (does not raise)
    batch_no_states = meta.last_history_batch(
        known_ids + ["zzz999"], project_context=ctx
    )
    assert batch_no_states == {**expected, "zzz999": (None, None)}

    # Parity with states= supplied
    states_map = {
        st.id6: st for st in meta.query(id6s=known_ids, project_context=ctx).rows
    }
    batch_with_states = meta.last_history_batch(
        known_ids + ["zzz999"], project_context=ctx, states=states_map
    )
    assert batch_with_states == {**expected, "zzz999": (None, None)}

    # Chunking >500 IDs
    chunked_ids = [f"xx{i:04d}" for i in range(520)] + known_ids
    batch_chunked = meta.last_history_batch(chunked_ids, project_context=ctx)
    assert batch_chunked["his001"] == ("2026-12-03T14:30:00Z", "time")
    assert batch_chunked["his002"] == ("2026-10-15", "day")
    assert batch_chunked["xx0000"] == (None, None)

    # Monkeypatching artifact_meta.history triggers fallback to last_history
    monkeypatch.setattr(
        meta,
        "history",
        lambda id6, project_context=None: [
            {"seq": 9, "append": 9, "op": "note", "at": "2026-12-04T01:02:03Z"}
        ],
    )
    patched_hist = meta.last_history_batch(["his002"], project_context=ctx)
    assert patched_hist == {"his002": ("2026-12-04T01:02:03Z", "time")}
    monkeypatch.undo()

    # Monkeypatching artifact_meta.read triggers fallback to last_history
    sentinel_state = meta.State(id6="his003", type="ipd", last_history_day="2026-07-07")
    monkeypatch.setattr(
        meta,
        "read",
        lambda id6, project_context=None: sentinel_state,
    )
    patched_read = meta.last_history_batch(["his003"], project_context=ctx)
    assert patched_read == {"his003": ("2026-07-07", "day")}


def test_query_additive_filters_and_large_set_ids_chunking(tmp_path: Path) -> None:
    repo, ctx = _init_v2_repo(tmp_path, "query_filters_repo")
    records_root = Path(ctx.logical_roots["records"])
    state_root = Path(ctx.logical_roots["state"])

    # Create records across multiple sets, statuses (including NULL status), and dispositions
    records = [
        ("qf0001", "ipd", "plans/pending/qf0001.ipd.md", "approved", "alpha", 1),
        ("qf0002", "ipd", "plans/executed/qf0002.ipd.md", "executed", "alpha", 2),
        ("qf0003", "spec", "specs/qf0003.spec.md", "draft", "beta", None),
        ("qf0004", "backlog", "backlog/qf0004.backlog.md", "open", "gamma", None),
        (
            "qf0005",
            "walkthrough",
            "walkthroughs/qf0005.walkthrough.md",
            None,
            "beta",
            1,
        ),
    ]
    for id6, rtype, rel_p, status, set_id, order_nn in records:
        fields: Dict[str, Any] = {"type": rtype, "set": set_id}
        if status is not None:
            fields["status"] = status
        if order_nn is not None:
            fields["order"] = order_nn
        _write_log(
            records_root,
            id6,
            [
                {
                    "v": 1,
                    "seq": 1,
                    "append": 1,
                    "at": "2026-12-03T10:00:00Z",
                    "actor": {"tool": "test"},
                    "op": "create",
                    "path": rel_p,
                    "fields": fields,
                }
            ],
        )

    # Populate artifacts cache and stamp explicit dispositions on two rows to test
    # disposition / dispositions pushdown directly against SQLite artifacts.disposition
    meta.query(project_context=ctx)
    conn = sqlite3.connect(str(state_root / "index.db"))
    with conn:
        conn.execute(
            "UPDATE artifacts SET disposition = 'pending' WHERE id6 = 'qf0001'"
        )
        conn.execute(
            "UPDATE artifacts SET disposition = 'executed' WHERE id6 = 'qf0002'"
        )
    conn.close()

    # set_ids filter + empty short-circuit
    assert [
        s.id6 for s in meta.query(set_ids=["alpha", "gamma"], project_context=ctx).rows
    ] == ["qf0001", "qf0002", "qf0004"]
    assert meta.query(set_ids=[], project_context=ctx).rows == []

    # >500 set_ids chunked merge preserves NULLS FIRST ordering on order_nn (qf0003 None before qf0005 order 1)
    large_sets = [f"s{i:04d}" for i in range(525)] + ["beta", "alpha"]
    chunked_rows = meta.query(set_ids=large_sets, project_context=ctx).rows
    assert [s.id6 for s in chunked_rows] == ["qf0001", "qf0002", "qf0003", "qf0005"]

    # disposition and dispositions filters
    assert [
        s.id6 for s in meta.query(disposition="pending", project_context=ctx).rows
    ] == ["qf0001"]
    assert [
        s.id6
        for s in meta.query(
            dispositions=["pending", "executed"], project_context=ctx
        ).rows
    ] == ["qf0001", "qf0002"]
    assert meta.query(dispositions=[], project_context=ctx).rows == []

    # status_not excludes named statuses, retains NULL-status rows, and omits predicate when empty
    all_ids = [s.id6 for s in meta.query(project_context=ctx).rows]
    assert [
        s.id6 for s in meta.query(status_not=[], project_context=ctx).rows
    ] == all_ids
    not_exec = [
        s.id6
        for s in meta.query(status_not=["executed", "draft"], project_context=ctx).rows
    ]
    assert set(not_exec) == {"qf0001", "qf0004", "qf0005"}


# --------------------------------------------------------------------------------------
# E-04: review_staleness_cache helpers (persistence, chunking, scan_once, read-only)
# --------------------------------------------------------------------------------------


def test_review_staleness_cache_persistence_chunking_and_scan_once(
    tmp_path: Path,
) -> None:
    repo, ctx = _init_v2_repo(tmp_path, "staleness_repo")
    records_root = Path(ctx.logical_roots["records"])
    state_root = Path(ctx.logical_roots["state"])

    # Initialize index.db on disk
    conn = meta.open_cache(records_root, state_root)
    conn.close()
    assert (state_root / "index.db").is_file()

    # Empty inputs short-circuit without opening SQLite
    with patch.object(
        sqlite3, "connect", side_effect=AssertionError("must not connect")
    ):
        assert meta.read_review_staleness_cache([], project_context=ctx) == {}
        meta.write_review_staleness_cache([], project_context=ctx)

    # Persist >500 entries and verify chunked reads across fresh connections
    entries = [
        {
            "rel_posix": f".aw/records/plans/pending/plan-{i:04d}.ipd.md",
            "head_sha": "a" * 40,
            "plan_mtime_ns": 1_700_000_000_000 + i,
            "plan_size": 1000 + i,
            "log_mtime_ns": 1_700_000_100_000 + i,
            "log_size": 200 + i,
            "reviewed_commit": "b" * 40 if i % 2 == 0 else None,
            "reasons_json": json.dumps(["substantive-edit"] if i % 2 == 0 else []),
            "question_ids_json": json.dumps(["OQ-01"] if i % 2 == 0 else []),
        }
        for i in range(525)
    ]
    meta.write_review_staleness_cache(entries, project_context=ctx)

    all_paths = [e["rel_posix"] for e in entries]
    loaded = meta.read_review_staleness_cache(all_paths, project_context=ctx)
    assert len(loaded) == 525
    assert loaded[entries[0]["rel_posix"]] == entries[0]
    assert loaded[entries[1]["rel_posix"]] == entries[1]
    assert loaded[entries[524]["rel_posix"]] == entries[524]

    # Inside scan_once(), once index.db is open, staleness reads reuse that connection
    with meta.scan_once():
        meta.query(project_context=ctx)
        with patch.object(
            sqlite3,
            "connect",
            side_effect=AssertionError("should reuse scan_once conn"),
        ):
            reused = meta.read_review_staleness_cache(
                [entries[0]["rel_posix"], entries[524]["rel_posix"]],
                project_context=ctx,
            )
            assert len(reused) == 2

    # Clear removes all rows
    meta.clear_review_staleness_cache_rows(project_context=ctx)
    assert meta.read_review_staleness_cache(all_paths[:5], project_context=ctx) == {}


def test_review_staleness_cache_uninitialized_and_readonly_safety(
    tmp_path: Path,
) -> None:
    repo, ctx = _init_v2_repo(tmp_path, "uninit_staleness_repo")
    records_root = Path(ctx.logical_roots["records"])
    state_root = Path(ctx.logical_roots["state"])
    assert not state_root.exists()

    sample_entry = {
        "rel_posix": ".aw/records/plans/pending/sample.ipd.md",
        "head_sha": "c" * 40,
        "plan_mtime_ns": 100,
        "plan_size": 50,
        "log_mtime_ns": 200,
        "log_size": 60,
        "reviewed_commit": None,
        "reasons_json": "[]",
        "question_ids_json": "[]",
    }

    # Uninitialized repo: never creates .aw/state/ or index.db
    assert (
        meta.read_review_staleness_cache(
            [sample_entry["rel_posix"]], project_context=ctx
        )
        == {}
    )
    meta.write_review_staleness_cache([sample_entry], project_context=ctx)
    meta.clear_review_staleness_cache_rows(project_context=ctx)
    assert not state_root.exists()

    # Create index.db, then verify force_in_memory_cache() bypasses disk
    conn = meta.open_cache(records_root, state_root)
    conn.close()
    with meta.force_in_memory_cache():
        meta.write_review_staleness_cache([sample_entry], project_context=ctx)
        assert (
            meta.read_review_staleness_cache(
                [sample_entry["rel_posix"]], project_context=ctx
            )
            == {}
        )
    assert (
        meta.read_review_staleness_cache(
            [sample_entry["rel_posix"]], project_context=ctx
        )
        == {}
    )

    # OperationalError (e.g., locked or missing table) fails open cleanly
    with patch.object(
        sqlite3,
        "connect",
        side_effect=sqlite3.OperationalError("attempt to write a readonly database"),
    ):
        assert (
            meta.read_review_staleness_cache(
                [sample_entry["rel_posix"]], project_context=ctx
            )
            == {}
        )
        meta.write_review_staleness_cache([sample_entry], project_context=ctx)
        meta.clear_review_staleness_cache_rows(project_context=ctx)

    # Actual read-only file permissions fail open on writes/clears (skip chmod check if root)
    db_path = state_root / "index.db"
    if hasattr(os, "geteuid") and os.geteuid() != 0:
        orig_mode = stat.S_IMODE(db_path.stat().st_mode)
        try:
            os.chmod(db_path, 0o444)
            meta.write_review_staleness_cache([sample_entry], project_context=ctx)
            meta.clear_review_staleness_cache_rows(project_context=ctx)
            res = meta.read_review_staleness_cache(
                [sample_entry["rel_posix"]], project_context=ctx
            )
            assert res == {}
        finally:
            os.chmod(db_path, orig_mode)


# --------------------------------------------------------------------------------------
# E-05: Live-repository behavioral check
# --------------------------------------------------------------------------------------


@pytest.mark.livecorpus
def test_live_repo_warm_batch_queries() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    db_path = repo_root / ".aw" / "state" / "index.db"
    if not db_path.is_file():
        pytest.skip(".aw/state/index.db not built in this worktree")

    ctx = meta.legacy_context(repo_root)
    with meta.scan_once():
        qres = meta.query(set_id="metastore", project_context=ctx)
        assert len(qres.rows) > 0
        id6s = [st.id6 for st in qres.rows if st.id6]
        paths = [st.path for st in qres.rows if st.path]

        bm = meta.body_metrics_batch(paths=paths, project_context=ctx)
        assert len(bm) > 0

        lh = meta.last_history_batch(
            id6s,
            project_context=ctx,
            states={st.id6: st for st in qres.rows if st.id6},
        )
        assert len(lh) == len(id6s)
        # Spot-check parity against single-item last_history on first 5 records
        for sample_st in qres.rows[:5]:
            assert lh[sample_st.id6] == meta.last_history(
                sample_st.id6, project_context=ctx, state=sample_st
            )

        cited = meta.query_research_citations(project_context=ctx)
        assert isinstance(cited, set)
