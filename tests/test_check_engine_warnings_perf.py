"""Behavioral and performance regression tests for IPD 52cib-xid36 (backlog 59qiv-geg99).

Verifies:
1. Zero N+1 ``artifact_meta.read`` calls inside ``check_engine._meta_records_with_fields``,
   ``_from_backlog_carrier_index``, ``release_gate_warnings``, and
   ``graduated_closable_warnings`` (including ``.spec.md`` carriers).
2. Zero ``SELECT * FROM "<type>" LIMIT 0`` statements and cached per-connection table column
   metadata inside ``artifact_meta.scan_once()``, plus single ``_scan_root_key`` resolution per
   standalone read call, PK-chunked ``include_fields=True`` loading, and indexed/chunked
   ``id6s``, ``has_release_gate``, and ``from_backlog_ids`` query filters with ``NULLS FIRST``
   merge order.
3. Constant ``O(1)`` ``Path.resolve()`` call counts across 5-record vs 50-record fixtures for
   ``_meta_records_with_fields``, ``_is_record_excluded_dir``, ``release_gate_warnings``,
   ``graduated_closable_warnings``, and ``artifact_meta.read`` inside ``scan_once()``,
   including companion staged overlays and external ``records_root`` storage.
4. Scoped vs unscoped warning parity and empty ``item_ids`` short-circuiting across pending,
   executed, multi-carrier, ``.spec.md`` implemented vs approved, malformed/multi-valued and
   sentinel ``from_backlog``, excluded dirs, symlinked ``repo_root``, and external records.
5. ``attention._run_with_scan_once`` candidate ``item_ids`` scoping, empty-candidate skipping,
   warning text parity, and zero per-item ``Path.resolve()`` in warning post-filters.
6. Legacy pre-cutover fallback when ``meta/`` is absent.
7. Warm-cache live-repository timing measurement under the mandatory ``< 50 ms`` budget.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import sqlite3
import time
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any, List, Sequence
from unittest.mock import patch

import pytest

from agent_workflows import artifact_meta, attention, check_engine, project_context
from agent_workflows import attention_contract as A
from tests.record_builder import RecordBuilder


def _make_id6(prefix: str, idx: int) -> str:
    """Build a deterministic 6-char lowercase alphanumeric id6."""
    suffix = f"{idx:04d}"
    return (prefix + suffix)[:6]


def _init_minimal_repo(
    root: Path, *, with_release: bool = True, write_project_json: bool = True
) -> Path:
    for sub in (
        "releases",
        "backlog/open",
        "backlog/graduated",
        "backlog/done",
        "plans/pending",
        "plans/executed",
        "specs/approved",
        "specs/implemented",
    ):
        (root / ".aw" / "records" / sub).mkdir(parents=True, exist_ok=True)
    if write_project_json:
        cfg_dir = root / ".aw" / "config"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        (cfg_dir / "project.json").write_text(
            json.dumps(
                {
                    "schema_version": 2,
                    "preset": "private-target",
                    "role": "target",
                    "metadata_schema": 2,
                    "placements": {
                        "system": "target-tracked",
                        "config_project": "target-tracked",
                        "config_local": "target-ignored",
                        "state_durable": "target-tracked",
                        "state_runtime": "target-ignored",
                        "records": "target-tracked",
                    },
                    "records_backend": "repository",
                }
            )
            + "\n",
            encoding="utf-8",
        )
    if with_release:
        RecordBuilder(root).release(
            version="1.0.0",
            id6="rel001",
            set="rel001",
            order=1,
            when="2026-10-01",
            slug="v1",
            status="planned",
            summary="Planned release 1",
        )
    return root


def _populate_n_records(root: Path, count: int) -> List[str]:
    """Populate ``count`` records (open blockers, graduated items, plans, specs); return backlog ids."""
    _init_minimal_repo(root)
    rb = RecordBuilder(root)
    ids: List[str] = []
    # Split count across open blockers + graduated items so 5-record vs 50-record fixtures scale 10x
    # while staying well under the 2s slow-test threshold.
    n_pairs = max(1, count // 2)
    for i in range(n_pairs):
        open_id = _make_id6("op", i)
        grad_id = _make_id6("gr", i)
        plan_open_id = _make_id6("po", i)
        plan_grad_id = _make_id6("pg", i)
        ids.extend([open_id, grad_id])

        rb.backlog(
            id6=open_id,
            status="open",
            set="perfset",
            order=i + 1,
            when="2026-10-12",
            slug=f"open-item-{i}",
            priority="medium",
            work_kind="bug",
            blocks_release="rel001",
            summary=f"Open blocker {i}",
            history=["- 2026-10-12 open (test): created."],
        )
        rb.plan(
            title=f"Plan for open {i}",
            id6=plan_open_id,
            status="approved",
            disposition="pending",
            set="perfset",
            order=i + 1,
            when="2026-10-12",
            slug=f"plan-open-{i}",
            from_backlog=open_id,
            blocks_release="rel001",
            approval="2026-10-12, human: approved",
            readiness="go-pending-approval",
            history=["- 2026-10-12 approved (test): approved."],
        )
        rb.backlog(
            id6=grad_id,
            status="graduated",
            set="perfset",
            order=i + 1,
            when="2026-10-12",
            slug=f"grad-item-{i}",
            priority="medium",
            work_kind="followup",
            summary=f"Graduated item {i}",
            history=["- 2026-10-12 graduated (test): graduated."],
        )
        rb.plan(
            title=f"Plan for grad {i}",
            id6=plan_grad_id,
            status="executed",
            disposition="executed",
            set="perfset",
            order=i + 1,
            when="2026-10-12",
            slug=f"plan-grad-{i}",
            from_backlog=grad_id,
            approval="2026-10-12, human: approved",
            readiness="go-pending-approval",
            history=["- 2026-10-12 executed (test): executed."],
        )
        if i == 0:
            rb.spec(
                title=f"Spec for grad {i}",
                id6=_make_id6("sg", i),
                status="implemented",
                set="perfset",
                order=i + 1,
                when="2026-10-12",
                slug=f"spec-grad-{i}",
                from_backlog=grad_id,
                history=["- 2026-10-12 implemented (test): implemented."],
            )
    # Warm the on-disk SQLite index once so measurements reflect warm-cache behavior.
    ctx = project_context.resolve_project_context(target_repo=str(root))
    artifact_meta.query(project_context=ctx)
    return ids


def _attn_args(root: Path, **over: Any) -> argparse.Namespace:
    ns: dict[str, Any] = dict(
        dir=str(root),
        format=None,
        check=False,
        selectors=[],
        types=[],
        status=[],
        priority=[],
        blocking=[],
        readiness=[],
        open_questions=False,
        run_status=[],
        runs=False,
        order_by=A.ORDER_CLASS,
        agent=False,
        json=False,
        no_color=True,
        color=False,
        all=False,
        long=False,
        details=False,
        id6_only=False,
        paths=False,
        filenames=False,
        active=False,
        not_active=False,
    )
    ns.update(over)
    return argparse.Namespace(**ns)


def _count_path_resolves(fn) -> tuple[Any, int]:
    real_resolve = Path.resolve
    count = 0

    def _counting_resolve(self: Path, strict: bool = False) -> Path:
        nonlocal count
        count += 1
        return real_resolve(self, strict=strict)

    with patch.object(Path, "resolve", _counting_resolve):
        result = fn()
    return result, count


class TestArtifactMetaCachingAndIndexedQueries:
    """Tests for E-01: root/column caches, zero LIMIT 0, PK-chunked fields, and indexed filters."""

    def test_read_zero_limit_zero_and_caches_table_columns_in_scan_once(
        self, tmp_path: Path
    ) -> None:
        repo = _init_minimal_repo(tmp_path / "repo")
        rb = RecordBuilder(repo)
        ids = []
        for i in range(6):
            pid = _make_id6("pl", i)
            ids.append(pid)
            rb.plan(
                title=f"Plan {i}",
                id6=pid,
                status="draft",
                disposition="pending",
                set="set01",
                order=i + 1,
                when="2026-10-12",
                slug=f"plan-{i}",
                priority="high",
                history=["- 2026-10-12 draft (test): created."],
            )
        ctx = project_context.resolve_project_context(target_repo=str(repo))
        artifact_meta.query(project_context=ctx)

        traced_sql: List[str] = []
        real_open_cache = artifact_meta.open_cache

        def _tracing_open_cache(*args: Any, **kwargs: Any) -> sqlite3.Connection:
            conn = real_open_cache(*args, **kwargs)
            conn.set_trace_callback(traced_sql.append)
            return conn

        with patch.object(artifact_meta, "open_cache", _tracing_open_cache):
            with artifact_meta.scan_once():
                for pid in ids:
                    st = artifact_meta.read(pid, project_context=ctx)
                    assert st.id6 == pid
                    assert st.fields.get("priority") == "high"
                cols_cache = artifact_meta._SCAN_ONCE_TABLE_COLS.get()
                assert cols_cache is not None
                assert any(tbl == "ipd" for _, tbl in cols_cache.keys())
                artifact_meta.drop_scan_freshness()
                assert cols_cache == {}

        limit_zero = [s for s in traced_sql if "LIMIT 0" in s.upper()]
        assert limit_zero == [], f"Unexpected LIMIT 0 queries: {limit_zero}"

    def test_standalone_read_computes_scan_root_key_once(self, tmp_path: Path) -> None:
        repo = _init_minimal_repo(tmp_path / "repo")
        RecordBuilder(repo).backlog(
            id6="bk0001",
            status="open",
            set="bk0001",
            order=1,
            when="2026-10-12",
            slug="standalone",
            priority="low",
            work_kind="chore",
            summary="Standalone read test",
        )
        ctx = project_context.resolve_project_context(target_repo=str(repo))
        artifact_meta.query(project_context=ctx)

        calls = 0
        real_key = artifact_meta._scan_root_key

        def _spy_key(records_root: Path, state_root: Path):
            nonlocal calls
            calls += 1
            return real_key(records_root, state_root)

        with patch.object(artifact_meta, "_scan_root_key", _spy_key):
            st = artifact_meta.read("bk0001", project_context=ctx)
            assert st.id6 == "bk0001"
        assert calls == 1

    def test_query_pk_scoped_fields_and_indexed_plans_and_empty_short_circuit(
        self, tmp_path: Path
    ) -> None:
        repo = _init_minimal_repo(tmp_path / "repo")
        rb = RecordBuilder(repo)
        rb.backlog(
            id6="bk0001",
            status="open",
            set="s1",
            order=1,
            when="2026-10-12",
            slug="gated",
            priority="high",
            work_kind="bug",
            blocks_release="rel001",
            summary="Gated open item",
        )
        rb.backlog(
            id6="bk0002",
            status="open",
            set="s1",
            order=2,
            when="2026-10-12",
            slug="ungated",
            priority="low",
            work_kind="chore",
            summary="Ungated open item",
        )
        rb.plan(
            title="Linked plan",
            id6="pl0001",
            status="approved",
            disposition="pending",
            set="s1",
            order=1,
            when="2026-10-12",
            slug="linked-plan",
            from_backlog="bk0001",
            blocks_release="rel001",
            approval="2026-10-12, human: approved",
            readiness="go-pending-approval",
        )
        ctx = project_context.resolve_project_context(target_repo=str(repo))
        artifact_meta.query(project_context=ctx)

        traced_sql: List[str] = []
        real_open_cache = artifact_meta.open_cache

        def _tracing_open_cache(*args: Any, **kwargs: Any) -> sqlite3.Connection:
            conn = real_open_cache(*args, **kwargs)
            conn.set_trace_callback(traced_sql.append)
            return conn

        with patch.object(artifact_meta, "open_cache", _tracing_open_cache):
            with artifact_meta.scan_once():
                # Empty collections short-circuit without scanning artifacts
                empty_id6s = artifact_meta.query(
                    type="backlog", id6s=[], project_context=ctx, include_fields=True
                )
                assert list(empty_id6s) == []
                empty_fb = artifact_meta.query(
                    type="ipd",
                    from_backlog_ids=[],
                    project_context=ctx,
                    include_fields=True,
                )
                assert list(empty_fb) == []

                gated = artifact_meta.query(
                    type="backlog",
                    has_release_gate=True,
                    project_context=ctx,
                    include_fields=True,
                )
                assert [s.id6 for s in gated] == ["bk0001"]
                assert gated[0].fields.get("blocks_release") == "rel001"

                by_id = artifact_meta.query(
                    type="backlog",
                    id6s=["bk0002", "bk0002"],
                    project_context=ctx,
                    include_fields=True,
                )
                assert [s.id6 for s in by_id] == ["bk0002"]

                carriers = artifact_meta.query(
                    type="ipd",
                    from_backlog_ids=["bk0001"],
                    project_context=ctx,
                    include_fields=True,
                )
                assert [s.id6 for s in carriers] == ["pl0001"]
                assert carriers[0].fields.get("from_backlog") == "bk0001"

        # Small result sets must fetch type-table fields via WHERE id6 IN (...)
        full_table_scans = [
            s
            for s in traced_sql
            if s.strip() in ('SELECT * FROM "backlog"', 'SELECT * FROM "ipd"')
        ]
        assert (
            full_table_scans == []
        ), f"Unexpected full table scans: {full_table_scans}"
        pk_field_queries = [
            s
            for s in traced_sql
            if 'FROM "backlog" WHERE id6 IN (' in s or 'FROM "ipd" WHERE id6 IN (' in s
        ]
        assert len(pk_field_queries) >= 3

        # Verify SQLite EXPLAIN QUERY PLAN uses existing indexes
        conn = sqlite3.connect(str(Path(ctx.logical_roots["state"]) / "index.db"))
        try:
            plan_fb = " ".join(
                str(r[3])
                for r in conn.execute(
                    """EXPLAIN QUERY PLAN
                       SELECT DISTINCT a.id6
                       FROM artifacts a JOIN lineage l ON l.child_id6 = a.id6
                       WHERE a.valid = 1 AND a.type = 'ipd'
                         AND l.relation = 'from_backlog' AND l.parent_id6 IN ('bk0001')"""
                ).fetchall()
            )
            assert "idx_lineage_parent_id6" in plan_fb
            plan_rg = " ".join(
                str(r[3])
                for r in conn.execute(
                    """EXPLAIN QUERY PLAN
                       SELECT a.id6 FROM artifacts a
                       WHERE a.valid = 1 AND a.type = 'backlog'
                         AND EXISTS (SELECT 1 FROM release_gates rg WHERE rg.id6 = a.id6)"""
                ).fetchall()
            )
            assert "sqlite_autoindex_release_gates_1" in plan_rg
        finally:
            conn.close()

    def test_query_chunking_over_500_with_nulls_first_ordering(
        self, tmp_path: Path
    ) -> None:
        """Verify >500 id6s and >500 from_backlog_ids chunk, deduplicate, and preserve NULLS FIRST order."""
        repo = _init_minimal_repo(tmp_path / "repo")
        ctx = project_context.resolve_project_context(target_repo=str(repo))
        # Initialize cache via a query, then insert 525 synthetic rows directly into SQLite cache
        # inside scan_once() to test chunking and NULLS FIRST merge without creating 525 files.
        artifact_meta.query(project_context=ctx)
        db_path = Path(ctx.logical_roots["state"]) / "index.db"
        conn = sqlite3.connect(str(db_path))
        try:
            all_ids: List[str] = []
            for i in range(525):
                aid = _make_id6("ch", i)
                all_ids.append(aid)
                set_id = None if i % 10 == 0 else f"set{i % 5:02d}"
                order_nn = None if i % 7 == 0 else (i % 13)
                conn.execute(
                    """INSERT OR REPLACE INTO artifacts
                       (id6, type, path, disposition, status, title, short_description,
                        set_id, order_nn, valid, defect, id_derived)
                       VALUES (?, 'ipd', ?, 'pending', 'draft', ?, '', ?, ?, 1, NULL, 0)""",
                    (aid, f"plans/pending/{aid}.ipd.md", f"Plan {i}", set_id, order_nn),
                )
                conn.execute(
                    'INSERT OR REPLACE INTO "ipd" (id6, from_backlog) VALUES (?, ?)',
                    (aid, f"bk{i:04d}"),
                )
                conn.execute(
                    "INSERT OR REPLACE INTO lineage (child_id6, relation, parent_raw, parent_id6) VALUES (?, 'from_backlog', ?, ?)",
                    (aid, f"bk{i:04d}", f"bk{i:04d}"),
                )
            conn.commit()
        finally:
            conn.close()

        parent_ids = [f"bk{i:04d}" for i in range(525)]
        with patch.object(artifact_meta, "check_freshness", lambda *a, **kw: None):
            with artifact_meta.scan_once():
                unfiltered_order = [
                    st.id6
                    for st in artifact_meta.query(type="ipd", project_context=ctx)
                ]
                res_id6s = artifact_meta.query(
                    type="ipd",
                    id6s=all_ids + all_ids[:20],
                    project_context=ctx,
                    include_fields=True,
                )
                res_fb = artifact_meta.query(
                    type="ipd",
                    from_backlog_ids=parent_ids + parent_ids[:15],
                    project_context=ctx,
                    include_fields=True,
                )
        assert len(res_id6s) == 525
        assert [s.id6 for s in res_id6s] == unfiltered_order
        assert len(res_fb) == 525
        assert [s.id6 for s in res_fb] == unfiltered_order
        # Verify NULL set_id sorts before non-NULL set_id
        assert res_id6s[0].set_id is None
        assert res_id6s[-1].set_id is not None
        assert all(s.fields.get("from_backlog") for s in res_fb)


class TestZeroNPlusOneAndConstantResolves:
    """Tests for E-02/E-03/E-05: 0 artifact_meta.read calls and O(1) Path.resolve scaling."""

    def test_zero_artifact_meta_read_calls_across_check_engine_paths(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        ids = _populate_n_records(repo, 10)

        with patch.object(
            artifact_meta,
            "read",
            side_effect=AssertionError("N+1 artifact_meta.read must not be called"),
        ):
            recs = check_engine._meta_records_with_fields(repo, "backlog", suffix=".md")
            assert len(recs) == 10
            idx = check_engine._from_backlog_carrier_index(repo)
            assert len(idx) == 10
            gw = check_engine.release_gate_warnings(repo)
            assert len(gw) == 5
            cw = check_engine.graduated_closable_warnings(repo)
            assert len(cw) == 5
            scoped_gw = check_engine.release_gate_warnings(repo, item_ids=ids[:2])
            assert len(scoped_gw) == 1
            scoped_cw = check_engine.graduated_closable_warnings(repo, item_ids=ids[:2])
            assert len(scoped_cw) == 1

    def test_path_resolve_counts_stay_constant_from_5_to_50_records(
        self, tmp_path: Path
    ) -> None:
        # Warm one-time lazy module imports on a separate throwaway repo so first-on-worker
        # import-time Path.resolve() calls never inflate repo_small relative to repo_large.
        repo_warmup = tmp_path / "warmup"
        _populate_n_records(repo_warmup, 2)
        check_engine._meta_records_with_fields(repo_warmup, "ipd", suffix=".ipd.md")
        check_engine.release_gate_warnings(repo_warmup)
        check_engine.graduated_closable_warnings(repo_warmup)

        repo_small = tmp_path / "small"
        repo_large = tmp_path / "large"
        ids_small = _populate_n_records(repo_small, 6)
        ids_large = _populate_n_records(repo_large, 50)
        # Clear the bounded 128-entry context cache after setup so an xdist worker cannot hit the
        # eviction cliff between populating repo_small and repo_large (causing one cold and one warm).
        project_context._RESOLVE_CTX_CACHE.clear()

        # 1. _meta_records_with_fields
        _, res_s = _count_path_resolves(
            lambda: check_engine._meta_records_with_fields(
                repo_small, "ipd", suffix=".ipd.md"
            )
        )
        _, res_l = _count_path_resolves(
            lambda: check_engine._meta_records_with_fields(
                repo_large, "ipd", suffix=".ipd.md"
            )
        )
        assert (
            res_l == res_s
        ), f"_meta_records_with_fields resolves scaled: {res_s} -> {res_l}"

        # 2. _is_record_excluded_dir (zero resolves on normalized paths under base)
        base = repo_large / ".aw" / "records"
        sample_paths = [
            base / "plans" / "pending" / f"plan-{i}.ipd.md" for i in range(50)
        ]
        _, excl_resolves = _count_path_resolves(
            lambda: [
                check_engine._is_record_excluded_dir(p, base) for p in sample_paths
            ]
        )
        assert excl_resolves == 0
        assert check_engine._is_record_excluded_dir(
            base / "meta" / "abc123.jsonl", base
        )

        # 3. release_gate_warnings (unscoped)
        gw_s, gw_res_s = _count_path_resolves(
            lambda: check_engine.release_gate_warnings(repo_small)
        )
        gw_l, gw_res_l = _count_path_resolves(
            lambda: check_engine.release_gate_warnings(repo_large)
        )
        assert len(gw_s) == 3 and len(gw_l) == 25
        assert (
            gw_res_l == gw_res_s
        ), f"release_gate_warnings resolves scaled: {gw_res_s} -> {gw_res_l}"

        # 4. graduated_closable_warnings (unscoped)
        cw_s, cw_res_s = _count_path_resolves(
            lambda: check_engine.graduated_closable_warnings(repo_small)
        )
        cw_l, cw_res_l = _count_path_resolves(
            lambda: check_engine.graduated_closable_warnings(repo_large)
        )
        assert len(cw_s) == 3 and len(cw_l) == 25
        assert (
            cw_res_l == cw_res_s
        ), f"graduated_closable_warnings resolves scaled: {cw_res_s} -> {cw_res_l}"

        # 5. artifact_meta.read inside scan_once() across 5 vs 50 records
        ctx_s = project_context.resolve_project_context(target_repo=str(repo_small))
        ctx_l = project_context.resolve_project_context(target_repo=str(repo_large))

        def _read_many(ctx_obj: Any, id_list: Sequence[str]) -> int:
            with artifact_meta.scan_once():
                for aid in id_list:
                    artifact_meta.read(aid, project_context=ctx_obj)
            return len(id_list)

        _, read_res_s = _count_path_resolves(lambda: _read_many(ctx_s, ids_small))
        _, read_res_l = _count_path_resolves(lambda: _read_many(ctx_l, ids_large))
        assert (
            read_res_l == read_res_s
        ), f"artifact_meta.read in scan_once resolves scaled: {read_res_s} -> {read_res_l}"


class TestScopedWarningParityAndEdgeCases:
    """Tests for E-02/E-03: parity, short-circuit, malformed/sentinel links, symlinks, overlays."""

    def test_scoped_vs_unscoped_parity_and_empty_short_circuit(
        self, tmp_path: Path
    ) -> None:
        repo = _init_minimal_repo(tmp_path / "repo")
        rb = RecordBuilder(repo)

        # 1. Open blocker with pending gated plan -> advises --status graduated
        f_open_pend = rb.backlog(
            id6="bk0001",
            status="open",
            set="set01",
            order=1,
            when="2026-10-12",
            slug="open-pend",
            priority="high",
            work_kind="bug",
            blocks_release="rel001",
            summary="Open pending",
        )
        rb.plan(
            title="Pending gated plan",
            id6="pl0001",
            status="approved",
            disposition="pending",
            set="set01",
            order=1,
            when="2026-10-12",
            slug="pend-plan",
            from_backlog="bk0001",
            blocks_release="rel001",
            approval="2026-10-12, human: approved",
            readiness="go-pending-approval",
        )

        # 2. Open blocker with ALL plans executed -> advises --status done
        f_open_exec = rb.backlog(
            id6="bk0002",
            status="open",
            set="set01",
            order=2,
            when="2026-10-12",
            slug="open-exec",
            priority="high",
            work_kind="bug",
            blocks_release="rel001",
            summary="Open executed",
        )
        rb.plan(
            title="Executed gated plan",
            id6="pl0002",
            status="executed",
            disposition="executed",
            set="set01",
            order=1,
            when="2026-10-12",
            slug="exec-plan",
            from_backlog="bk0002",
            blocks_release="rel001",
            approval="2026-10-12, human: approved",
            readiness="go-pending-approval",
        )

        # 3. Open blocker with one executed gated plan + one pending ungated plan -> advises graduated
        f_open_mixed = rb.backlog(
            id6="bk0003",
            status="open",
            set="set01",
            order=3,
            when="2026-10-12",
            slug="open-mixed",
            priority="high",
            work_kind="bug",
            blocks_release="rel001",
            summary="Open mixed",
        )
        rb.plan(
            title="Exec gated part 1",
            id6="pl0003",
            status="executed",
            disposition="executed",
            set="set01",
            order=1,
            when="2026-10-12",
            slug="mixed-1",
            from_backlog="bk0003",
            blocks_release="rel001",
            approval="2026-10-12, human: approved",
            readiness="go-pending-approval",
        )
        rb.plan(
            title="Pending ungated part 2",
            id6="pl0004",
            status="approved",
            disposition="pending",
            set="set01",
            order=2,
            when="2026-10-12",
            slug="mixed-2",
            from_backlog="bk0003",
            approval="2026-10-12, human: approved",
            readiness="go-pending-approval",
        )

        # 4. Open blocker referenced ONLY by malformed multi-valued and sentinel from_backlog -> NO warning
        rb.backlog(
            id6="bk0004",
            status="open",
            set="set01",
            order=4,
            when="2026-10-12",
            slug="open-bad-link",
            priority="high",
            work_kind="bug",
            blocks_release="rel001",
            summary="Malformed carrier link",
        )
        rb.plan(
            title="Multi-valued from_backlog plan",
            id6="pl0005",
            status="executed",
            disposition="executed",
            set="set01",
            order=1,
            when="2026-10-12",
            slug="bad-multi",
            from_backlog="bk0004, bk0005",
            blocks_release="rel001",
            approval="2026-10-12, human: approved",
            readiness="go-pending-approval",
        )
        for idx, sent in enumerate(("-", "none", "unresolved"), start=6):
            rb.plan(
                title=f"Sentinel {sent}",
                id6=f"pl000{idx}",
                status="executed",
                disposition="executed",
                set="set01",
                order=idx,
                when="2026-10-12",
                slug=f"sent-{idx}",
                from_backlog=sent,
                blocks_release="rel001",
                approval="2026-10-12, human: approved",
                readiness="go-pending-approval",
            )

        # 5. Graduated item with executed plan + implemented spec -> closable warning
        f_grad_ok = rb.backlog(
            id6="bk0005",
            status="graduated",
            set="set02",
            order=1,
            when="2026-10-12",
            slug="grad-ok",
            priority="medium",
            work_kind="followup",
            summary="Graduated closable",
        )
        rb.plan(
            title="Graduated executed plan",
            id6="pl0010",
            status="executed",
            disposition="executed",
            set="set02",
            order=1,
            when="2026-10-12",
            slug="grad-exec-plan",
            from_backlog="bk0005",
            approval="2026-10-12, human: approved",
            readiness="go-pending-approval",
        )
        rb.spec(
            title="Graduated implemented spec",
            id6="sp0010",
            status="implemented",
            set="set02",
            order=1,
            when="2026-10-12",
            slug="grad-impl-spec",
            from_backlog="bk0005",
        )

        # 6. Graduated item with executed plan + approved (non-implemented) spec -> NO warning
        rb.backlog(
            id6="bk0006",
            status="graduated",
            set="set02",
            order=2,
            when="2026-10-12",
            slug="grad-spec-not-impl",
            priority="medium",
            work_kind="followup",
            summary="Graduated spec still approved",
        )
        rb.plan(
            title="Graduated executed plan 2",
            id6="pl0011",
            status="executed",
            disposition="executed",
            set="set02",
            order=2,
            when="2026-10-12",
            slug="grad-exec-plan-2",
            from_backlog="bk0006",
            approval="2026-10-12, human: approved",
            readiness="go-pending-approval",
        )
        rb.spec(
            title="Graduated approved spec",
            id6="sp0011",
            status="approved",
            set="set02",
            order=2,
            when="2026-10-12",
            slug="grad-appr-spec",
            from_backlog="bk0006",
        )

        unscoped_gw = check_engine.release_gate_warnings(repo)
        unscoped_cw = check_engine.graduated_closable_warnings(repo)

        gw_by_loc = {w.location: w for w in unscoped_gw}
        assert set(gw_by_loc.keys()) == {
            str(f_open_pend),
            str(f_open_exec),
            str(f_open_mixed),
        }
        assert "--status graduated" in gw_by_loc[str(f_open_pend)].detail
        assert "--status done" in gw_by_loc[str(f_open_exec)].detail
        assert "--status graduated" in gw_by_loc[str(f_open_mixed)].detail

        assert [w.location for w in unscoped_cw] == [str(f_grad_ok)]

        # Scoped parity checks
        for subset, expected_locs in (
            (["bk0001"], [str(f_open_pend)]),
            (["bk0002", "bk0004"], [str(f_open_exec)]),
            (["bk0003", "bk0001"], sorted([str(f_open_pend), str(f_open_mixed)])),
            (["bk0004"], []),
        ):
            scoped = check_engine.release_gate_warnings(repo, item_ids=subset)
            assert [(w.location, w.rule, w.detail) for w in scoped] == [
                (w.location, w.rule, w.detail)
                for w in unscoped_gw
                if w.location in expected_locs
            ]

        assert [
            (w.location, w.rule, w.detail)
            for w in check_engine.graduated_closable_warnings(
                repo, item_ids=["bk0005", "bk0006"]
            )
        ] == [(w.location, w.rule, w.detail) for w in unscoped_cw]
        assert check_engine.graduated_closable_warnings(repo, item_ids=["bk0006"]) == []

        # find_from_backlog_plans and find_from_backlog_specs indexed lookups
        assert len(check_engine.find_from_backlog_plans(repo, "bk0003")) == 2
        assert len(check_engine.find_from_backlog_plans(repo, "bk0004")) == 0
        assert len(check_engine.find_from_backlog_specs(repo, "bk0005")) == 1

        # Empty item_ids short-circuits with zero query calls and zero _iter_items calls
        from agent_workflows import backlog as _backlog

        with (
            patch.object(
                artifact_meta,
                "query",
                side_effect=AssertionError("query must not run on empty item_ids"),
            ),
            patch.object(
                _backlog,
                "_iter_items",
                side_effect=AssertionError(
                    "_iter_items must not run on empty item_ids"
                ),
            ),
        ):
            assert check_engine.release_gate_warnings(repo, item_ids=()) == []
            assert check_engine.graduated_closable_warnings(repo, item_ids=()) == []

    def test_symlinked_repo_root_preserves_unresolved_location_parity(
        self, tmp_path: Path
    ) -> None:
        real_repo = _init_minimal_repo(tmp_path / "real_repo")
        link_repo = tmp_path / "link_repo"
        try:
            os.symlink(real_repo, link_repo, target_is_directory=True)
        except (OSError, NotImplementedError):
            pytest.skip("symlinks unavailable in this environment")

        rb = RecordBuilder(real_repo)
        rb.backlog(
            id6="bk0001",
            status="graduated",
            set="set01",
            order=1,
            when="2026-10-12",
            slug="sym-item",
            priority="medium",
            work_kind="followup",
            summary="Symlink test item",
        )
        rb.plan(
            title="Symlink executed plan",
            id6="pl0001",
            status="executed",
            disposition="executed",
            set="set01",
            order=1,
            when="2026-10-12",
            slug="sym-plan",
            from_backlog="bk0001",
            approval="2026-10-12, human: approved",
            readiness="go-pending-approval",
        )
        # Verify unresolved records_root is preserved in returned abs_p (macOS /var vs /private/var)
        real_ctx = check_engine._meta_context_for_repo(real_repo)
        unresolved_ctx = type(
            "_UnresolvedCtx",
            (),
            {
                "logical_roots": {
                    **real_ctx.logical_roots,
                    "records": str(link_repo / ".aw" / "records"),
                    "state": str(link_repo / ".aw" / "state"),
                },
                "physical_classes": getattr(real_ctx, "physical_classes", {}),
                "repo_root": str(link_repo),
                "target_repo": str(link_repo),
            },
        )()
        expected_loc = (
            link_repo
            / ".aw"
            / "records"
            / "backlog"
            / "graduated"
            / "20261012-set01-01-bk0001-sym-item.backlog.md"
        )
        with patch.object(
            check_engine, "_meta_context_for_repo", return_value=unresolved_ctx
        ):
            warnings = check_engine.graduated_closable_warnings(link_repo)
        assert len(warnings) == 1
        assert warnings[0].location == str(expected_loc)
        assert ".aw/records/plans/executed/" in warnings[0].detail

    def test_external_companion_records_root_and_staged_overlay_filtering(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "target_repo"
        repo.mkdir()
        ext_records = Path(f"{repo.resolve()}.aw") / "records"
        for sub in (
            "releases",
            "backlog/open",
            "backlog/graduated",
            "backlog/done",
            "plans/pending",
            "plans/executed",
            "specs/implemented",
        ):
            (ext_records / sub).mkdir(parents=True, exist_ok=True)
        (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
        (repo / ".aw" / "config" / "project.json").write_text(
            json.dumps(
                {
                    "schema_version": 2,
                    "preset": "public-target-private-companion",
                    "metadata_schema": 2,
                    "records_backend": "companion",
                }
            )
            + "\n",
            encoding="utf-8",
        )
        rb = RecordBuilder(repo)
        rb.release(
            version="1.0.0",
            id6="rel001",
            set="rel001",
            order=1,
            when="2026-10-01",
            slug="v1",
            status="planned",
            summary="Release 1",
        )
        rb.backlog(
            id6="bk0001",
            status="graduated",
            set="extset",
            order=1,
            when="2026-10-12",
            slug="ext-grad-1",
            priority="medium",
            work_kind="followup",
            summary="External graduated 1",
        )
        rb.plan(
            title="External exec plan 1",
            id6="pl0001",
            status="executed",
            disposition="executed",
            set="extset",
            order=1,
            when="2026-10-12",
            slug="ext-plan-1",
            from_backlog="bk0001",
            approval="2026-10-12, human: approved",
            readiness="go-pending-approval",
        )
        rb.backlog(
            id6="bk0002",
            status="open",
            set="extset",
            order=2,
            when="2026-10-12",
            slug="ext-open-2",
            priority="high",
            work_kind="bug",
            blocks_release="rel001",
            summary="External open blocker 2",
        )
        rb.plan(
            title="External pending plan 2",
            id6="pl0002",
            status="approved",
            disposition="pending",
            set="extset",
            order=2,
            when="2026-10-12",
            slug="ext-plan-2",
            from_backlog="bk0002",
            blocks_release="rel001",
            approval="2026-10-12, human: approved",
            readiness="go-pending-approval",
        )

        # Verify external records_root produces the warning with zero artifact_meta.read
        with patch.object(
            artifact_meta,
            "read",
            side_effect=AssertionError("read must not be called"),
        ):
            warnings = check_engine.graduated_closable_warnings(
                repo, item_ids=["bk0001"]
            )
            gate_warnings_base = check_engine.release_gate_warnings(
                repo, item_ids=["bk0002"]
            )
        assert len(warnings) == 1
        assert warnings[0].rule == "check.graduated-item-closable"
        assert len(gate_warnings_base) == 1
        assert gate_warnings_base[0].rule == "check.orphaned-live-blocker"

        # Verify companion staged overlay overrides base record and honors pushdown filters
        staged_root = tmp_path / "staged_records"
        (staged_root / "backlog" / "done").mkdir(parents=True, exist_ok=True)
        staged_done = (
            staged_root
            / "backlog"
            / "done"
            / "20261012-extset-01-bk0001-ext-grad-1.backlog.md"
        )
        staged_done.write_text(
            "---\nid: bk0001\nstatus: done\n---\n# Done in staged overlay\n",
            encoding="utf-8",
        )
        staged_done_open = (
            staged_root
            / "backlog"
            / "done"
            / "20261012-extset-02-bk0002-ext-open-2.backlog.md"
        )
        staged_done_open.write_text(
            "---\nid: bk0002\nstatus: done\n---\n# Closed open blocker in staged overlay\n",
            encoding="utf-8",
        )
        from agent_workflows import lane_containment as _lc

        with (
            patch.object(
                _lc, "companion_staged_records_root", return_value=staged_root
            ),
            patch.object(_lc, "read_companion_staged_baseline", return_value=set()),
        ):
            # Base bk0001 (graduated) must be suppressed because staged overlay moved it to done
            grad_recs = check_engine._meta_records_with_fields(
                repo, "backlog", suffix=".md", status="graduated", id6s=["bk0001"]
            )
            assert grad_recs == []
            done_recs = check_engine._meta_records_with_fields(
                repo, "backlog", suffix=".md", status="done", id6s=["bk0001"]
            )
            assert len(done_recs) == 1
            assert done_recs[0][0] == staged_done
            # Base bk0002 (open) must be suppressed even with parent_dirs={"open"} when staged in done/
            assert check_engine.release_gate_warnings(repo, item_ids=["bk0002"]) == []

    def test_legacy_pre_cutover_fallback_without_meta_dir(self, tmp_path: Path) -> None:
        """When meta/ under records_root is absent, graduated_closable_warnings falls back to _iter_items."""
        repo = _init_minimal_repo(tmp_path / "legacy_repo", with_release=False)
        item_file = (
            repo
            / ".aw"
            / "records"
            / "backlog"
            / "graduated"
            / "20261012-legset-01-bk0001-legacy-grad.backlog.md"
        )
        item_file.write_text(
            "# Legacy graduated item\n\n"
            "- Id: bk0001\n"
            "- Status: graduated\n"
            "- Priority: medium\n"
            "- Work-Kind: followup\n"
            "- Set: legset\n",
            encoding="utf-8",
        )
        fake_plan = (
            repo
            / ".aw"
            / "records"
            / "plans"
            / "executed"
            / "20261012-legset-01-pl0001-legacy-plan.ipd.md"
        )
        fake_plan.write_text("# Executed plan\n", encoding="utf-8")
        assert not (repo / ".aw" / "records" / "meta").exists()

        fake_plan_state = artifact_meta.State(
            id6="pl0001",
            type="ipd",
            status="executed",
            path="plans/executed/20261012-legset-01-pl0001-legacy-plan.ipd.md",
            fields={"from_backlog": "bk0001"},
        )
        with patch.object(
            check_engine,
            "_from_backlog_carrier_records",
            return_value={"bk0001": [(fake_plan, fake_plan_state)]},
        ):
            warnings = check_engine.graduated_closable_warnings(repo)
            assert len(warnings) == 1
            assert warnings[0].location == str(item_file)
            assert (
                "aw backlog set bk0001 --status done --evidence " in warnings[0].detail
            )

            # Scoped non-matching item_ids returns []
            assert (
                check_engine.graduated_closable_warnings(repo, item_ids=["zz9999"])
                == []
            )


class TestAttentionWarningScoping:
    """Tests for E-04: attention._run_with_scan_once candidate scoping and zero post-filter resolves."""

    def test_attention_skips_warning_functions_when_no_candidate_backlog_matches(
        self, tmp_path: Path
    ) -> None:
        repo = _init_minimal_repo(tmp_path / "repo")
        rb = RecordBuilder(repo)
        rb.plan(
            title="Solo plan",
            id6="pl0001",
            status="approved",
            disposition="pending",
            set="planset",
            order=1,
            when="2026-10-12",
            slug="solo-plan",
            approval="2026-10-12, human: approved",
            readiness="go-pending-approval",
        )
        rb.backlog(
            id6="bk0001",
            status="graduated",
            set="otherset",
            order=1,
            when="2026-10-12",
            slug="other-grad",
            priority="medium",
            work_kind="followup",
            summary="Other set graduated",
        )

        with (
            patch.object(
                check_engine,
                "release_gate_warnings",
                side_effect=AssertionError("release_gate_warnings should be skipped"),
            ),
            patch.object(
                check_engine,
                "graduated_closable_warnings",
                side_effect=AssertionError(
                    "graduated_closable_warnings should be skipped"
                ),
            ),
        ):
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = attention.run(_attn_args(repo, selectors=["planset"]))
            assert rc == 0
            assert "pl0001" in buf.getvalue()

    def test_attention_passes_only_matched_candidate_ids_and_preserves_output(
        self, tmp_path: Path
    ) -> None:
        repo = _init_minimal_repo(tmp_path / "repo")
        rb = RecordBuilder(repo)
        # Set A: one open blocker with pending plan, one graduated closable item
        rb.backlog(
            id6="bka001",
            status="open",
            set="seta",
            order=1,
            when="2026-10-12",
            slug="open-a",
            priority="high",
            work_kind="bug",
            blocks_release="rel001",
            summary="Open blocker A",
        )
        rb.plan(
            title="Plan A open",
            id6="pla001",
            status="approved",
            disposition="pending",
            set="seta",
            order=1,
            when="2026-10-12",
            slug="plan-a-open",
            from_backlog="bka001",
            blocks_release="rel001",
            approval="2026-10-12, human: approved",
            readiness="go-pending-approval",
        )
        rb.backlog(
            id6="bka002",
            status="graduated",
            set="seta",
            order=2,
            when="2026-10-12",
            slug="grad-a",
            priority="medium",
            work_kind="followup",
            summary="Graduated A",
        )
        rb.plan(
            title="Plan A grad",
            id6="pla002",
            status="executed",
            disposition="executed",
            set="seta",
            order=2,
            when="2026-10-12",
            slug="plan-a-grad",
            from_backlog="bka002",
            approval="2026-10-12, human: approved",
            readiness="go-pending-approval",
        )
        # Set B: unrelated items that must not appear in candidate item_ids for seta
        rb.backlog(
            id6="bkb001",
            status="open",
            set="setb",
            order=1,
            when="2026-10-12",
            slug="open-b",
            priority="high",
            work_kind="bug",
            blocks_release="rel001",
            summary="Open blocker B",
        )
        rb.backlog(
            id6="bkb002",
            status="graduated",
            set="setb",
            order=2,
            when="2026-10-12",
            slug="grad-b",
            priority="medium",
            work_kind="followup",
            summary="Graduated B",
        )

        captured_gw: List[Any] = []
        captured_cw: List[Any] = []
        real_gw = check_engine.release_gate_warnings
        real_cw = check_engine.graduated_closable_warnings

        def _spy_gw(r: Path, *, item_ids=None):
            captured_gw.append(item_ids)
            return real_gw(r, item_ids=item_ids)

        def _spy_cw(r: Path, *, item_ids=None):
            captured_cw.append(item_ids)
            return real_cw(r, item_ids=item_ids)

        with (
            patch.object(check_engine, "release_gate_warnings", _spy_gw),
            patch.object(check_engine, "graduated_closable_warnings", _spy_cw),
        ):
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = attention.run(_attn_args(repo, selectors=["seta"]))
            assert rc == 0
            out = buf.getvalue()

        assert captured_gw == [frozenset({"bka001"})]
        assert captured_cw == [frozenset({"bka002"})]
        assert "release-gate-warnings (1)" in out
        assert "bka001" in out
        assert "graduated-closable (1)" in out
        assert "bka002" in out
        assert "bkb001" not in out
        assert "bkb002" not in out

    def test_normalize_warning_rel_path_zero_resolves(self, tmp_path: Path) -> None:
        repo = tmp_path / "repo"
        ext_rec = tmp_path / "ext_records"
        repo.mkdir()
        ext_rec.mkdir()
        repo_res = repo.resolve()
        ext_res = ext_rec.resolve()

        def _run_norms() -> List[str]:
            return [
                attention._normalize_warning_rel_path(
                    ".aw/records/backlog/open/a.backlog.md", repo, repo_res, ext_res
                ),
                attention._normalize_warning_rel_path(
                    str(repo / ".aw" / "records" / "backlog" / "open" / "a.backlog.md"),
                    repo,
                    repo_res,
                    ext_res,
                ),
                attention._normalize_warning_rel_path(
                    str(ext_res / "backlog" / "graduated" / "b.backlog.md"),
                    repo,
                    repo_res,
                    ext_res,
                ),
            ]

        results, resolves = _count_path_resolves(_run_norms)
        assert resolves == 0
        assert results == [
            ".aw/records/backlog/open/a.backlog.md",
            ".aw/records/backlog/open/a.backlog.md",
            ".aw/records/backlog/graduated/b.backlog.md",
        ]


class TestLiveCorpusPerformanceBudget:
    """Tests for E-05 / V-05: warm-cache scoped warning timing under mandatory < 50 ms budget."""

    def test_scoped_warnings_under_50ms_budget(self, tmp_path: Path) -> None:
        repo_root = Path(__file__).resolve().parent.parent
        live_db = repo_root / ".aw" / "state" / "index.db"
        if live_db.is_file():
            target_repo = repo_root
            ctx = project_context.resolve_project_context(target_repo=str(target_repo))
            with artifact_meta.scan_once():
                ms_backlog = artifact_meta.query(
                    type="backlog",
                    set_id="metastore",
                    project_context=ctx,
                    include_fields=True,
                )
            open_ids = frozenset(
                st.id6
                for st in ms_backlog
                if st.status == "open" and (st.fields or {}).get("blocks_release")
            )
            grad_ids = frozenset(
                st.id6 for st in ms_backlog if st.status == "graduated"
            )
            if not open_ids and not grad_ids:
                # Fallback to any open gated + graduated items in the live corpus
                with artifact_meta.scan_once():
                    all_open = artifact_meta.query(
                        type="backlog",
                        status="open",
                        has_release_gate=True,
                        project_context=ctx,
                    )
                    all_grad = artifact_meta.query(
                        type="backlog", status="graduated", project_context=ctx
                    )
                open_ids = frozenset(st.id6 for st in all_open[:2])
                grad_ids = frozenset(st.id6 for st in all_grad[:4])
        else:
            target_repo = tmp_path / "bench_repo"
            ids = _populate_n_records(target_repo, 40)
            open_ids = frozenset(ids[0:4:2])
            grad_ids = frozenset(ids[1:9:2])

        # Warm call and timed call inside one scan_once() scope, matching attention._run_with_scan_once
        with artifact_meta.scan_once():
            check_engine.release_gate_warnings(target_repo, item_ids=open_ids)
            check_engine.graduated_closable_warnings(target_repo, item_ids=grad_ids)

            with patch.object(
                artifact_meta,
                "read",
                side_effect=AssertionError("read must not be called"),
            ):
                t0 = time.perf_counter()
                check_engine.release_gate_warnings(target_repo, item_ids=open_ids)
                check_engine.graduated_closable_warnings(target_repo, item_ids=grad_ids)
                elapsed_ms = (time.perf_counter() - t0) * 1000.0

        assert (
            elapsed_ms < 50.0
        ), f"Scoped advisory warnings exceeded < 50 ms budget: {elapsed_ms:.2f} ms"
