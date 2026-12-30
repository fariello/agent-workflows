"""Tests for artifact_meta cache schema, placement, failure handling, and freshness.

IPD 96jav-hug94 / E-08, E-09, E-10.
"""

from __future__ import annotations

import copy
import os
from pathlib import Path
import sqlite3
from unittest.mock import patch
import pytest

from agent_workflows import artifact_meta as meta


pytestmark = pytest.mark.core


# --------------------------------------------------------------------------------------
# E-08 & V-08: Cache schema (-k schema)
# --------------------------------------------------------------------------------------


def test_cache_schema_tables(tmp_path: Path):
    records_root = tmp_path / "records"
    records_root.mkdir()
    conn = sqlite3.connect(":memory:")
    meta.init_cache(conn, records_root)

    tables = sorted(
        [
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        ]
    )
    conn.close()

    expected = sorted(list(meta.CACHE_TABLES_4_5A))
    assert tables == expected, f"expected tables {expected}, got {tables}"


def test_cache_schema_columns(tmp_path: Path):
    records_root = tmp_path / "records"
    records_root.mkdir()
    conn = sqlite3.connect(":memory:")
    meta.init_cache(conn, records_root)

    # Check columns for each per-type table
    for rtype in meta.SUPPORTED_TYPES:
        cols = [r[1] for r in conn.execute(f"PRAGMA table_info({rtype})").fetchall()]
        assert "id6" in cols
        reg_fields = meta.registry_fields(rtype)
        for rf in reg_fields:
            assert rf in cols, f"expected column {rf!r} in table {rtype!r}"

    # Check meta table keys
    meta_keys = [r[0] for r in conn.execute("SELECT key FROM meta").fetchall()]
    assert "schema_hash" in meta_keys
    assert "records_root" in meta_keys
    assert "runs_root" in meta_keys
    assert "run_reader_version" in meta_keys

    conn.close()


def test_cache_schema_hash_change_rebuilds_new_column(tmp_path: Path):
    records_root = tmp_path / "records"
    state_root = tmp_path / "state"
    records_root.mkdir()
    state_root.mkdir()

    # Step 1: Open initial cache
    conn1 = meta.open_cache(records_root, state_root)
    cols1 = [r[1] for r in conn1.execute("PRAGMA table_info(ipd)").fetchall()]
    assert "custom_new_field_xyz" not in cols1
    conn1.close()

    # Step 2: Copy registry and add a field
    custom_reg = copy.deepcopy(meta.REGISTRY)
    custom_reg["ipd"]["custom_new_field_xyz"] = meta.FieldDef(
        "custom_new_field_xyz", "string", "generic"
    )

    hash1 = meta.compute_schema_hash()
    hash2 = meta.compute_schema_hash(custom_reg)
    assert hash1 != hash2, "schema_hash must change when field is added to registry"

    # Step 3: Open cache with new registry; should rebuild automatically
    conn2 = meta.open_cache(records_root, state_root, registry=custom_reg)
    cols2 = [r[1] for r in conn2.execute("PRAGMA table_info(ipd)").fetchall()]
    conn2.close()

    assert "custom_new_field_xyz" in cols2, "rebuilt cache must have new column"


# --------------------------------------------------------------------------------------
# E-09 & V-09: Placement, corruption, and fallbacks (-k "placement or corrupt or fallback or companion")
# --------------------------------------------------------------------------------------


def _create_sample_record(
    records_root: Path, id6: str = "tst123", status: str = "approved"
) -> None:
    meta_dir = records_root / "meta"
    meta_dir.mkdir(parents=True, exist_ok=True)
    log_p = meta_dir / f"{id6}.jsonl"
    events = [
        {
            "v": 1,
            "seq": 1,
            "append": 1,
            "at": "2026-11-06T12:00:00Z",
            "actor": {"tool": "test"},
            "op": "create",
            "path": f"plans/pending/{id6}.ipd.md",
            "fields": {
                "status": "draft",
                "set": "test",
                "order": 1,
                "id": id6,
                "type": "ipd",
            },
        },
    ]
    cur = "draft"
    seq = 2
    ladder = ["draft", "to-review", "reviewed", "approved", "executed"]
    if status in ladder:
        idx = ladder.index(status)
        for target in ladder[1 : idx + 1]:
            append_id = seq
            at = f"2026-11-06T12:0{append_id}:00Z"
            events.append(
                {
                    "v": 1,
                    "seq": seq,
                    "append": append_id,
                    "at": at,
                    "actor": {"tool": "test"},
                    "op": "transition",
                    "from": cur,
                    "to": target,
                }
            )
            seq += 1
            if target == "executed":
                events.append(
                    {
                        "v": 1,
                        "seq": seq,
                        "append": append_id,
                        "at": at,
                        "actor": {"tool": "test"},
                        "op": "finalize",
                        "changed_paths": [],
                        "scope_result": "within",
                        "out_of_scope_paths": [],
                        "widened_paths": [],
                        "items": [],
                        "turns": [],
                    }
                )
                seq += 1
            cur = target
    elif status != "draft":
        events.append(
            {
                "v": 1,
                "seq": seq,
                "append": seq,
                "at": f"2026-11-06T12:0{seq}:00Z",
                "actor": {"tool": "test"},
                "op": "transition",
                "from": cur,
                "to": status,
            }
        )
    log_p.write_text("".join(meta.encode_event(e) for e in events), encoding="utf-8")


def test_cache_placement_and_parity(tmp_path: Path):
    records_root = tmp_path / "records"
    state_root = tmp_path / "state"
    records_root.mkdir()
    state_root.mkdir()

    _create_sample_record(records_root, "par123", "approved")

    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    # 1. Cold cache
    q_cold = meta.query(project_context=ctx, status="approved")
    assert len(q_cold) == 1
    assert q_cold[0].id6 == "par123"

    # 2. Warm cache
    q_warm = meta.query(project_context=ctx, status="approved")
    assert len(q_warm) == 1
    assert q_warm[0].id6 == "par123"

    # 3. Deleted index.db
    db_file = state_root / "index.db"
    assert db_file.exists()
    db_file.unlink()
    q_deleted = meta.query(project_context=ctx, status="approved")
    assert len(q_deleted) == 1
    assert q_deleted[0].id6 == "par123"

    # 4. Corrupted index.db (overwritten with random bytes)
    db_file.write_bytes(b"corrupted_junk_bytes_here" * 50)
    q_corrupt = meta.query(project_context=ctx, status="approved")
    assert len(q_corrupt) == 1
    assert q_corrupt[0].id6 == "par123"

    # 5. Unopenable cache path: index.db is a DIRECTORY (portable in-memory fallback)
    if db_file.exists():
        db_file.unlink()
    db_file.mkdir()  # makes index.db a directory
    q_fallback = meta.query(project_context=ctx, status="approved")
    assert len(q_fallback) == 1
    assert q_fallback[0].id6 == "par123"

    # Parity check across all 5 conditions
    assert (
        q_cold[0].id6
        == q_warm[0].id6
        == q_deleted[0].id6
        == q_corrupt[0].id6
        == q_fallback[0].id6
    )


def test_cache_companion_backend(tmp_path: Path):
    # Companion backend: records root is outside repository checkout
    product_repo = tmp_path / "product_repo"
    companion_records = tmp_path / "companion_records"
    state_root = product_repo / ".aw" / "state"

    product_repo.mkdir(parents=True)
    companion_records.mkdir(parents=True)
    state_root.mkdir(parents=True)

    _create_sample_record(companion_records, "cmp123", "approved")

    ctx = type(
        "Ctx",
        (),
        {"logical_roots": {"records": companion_records, "state": state_root}},
    )()
    q = meta.query(project_context=ctx, status="approved")
    assert len(q) == 1
    assert q[0].id6 == "cmp123"

    # Assert log path is under companion_records
    log_p = companion_records / "meta" / "cmp123.jsonl"
    assert log_p.exists()


# --------------------------------------------------------------------------------------
# E-10 & V-10: Freshness check (-k fresh)
# --------------------------------------------------------------------------------------


def test_freshness_file_added(tmp_path: Path):
    records_root = tmp_path / "records"
    state_root = tmp_path / "state"
    records_root.mkdir()
    state_root.mkdir()
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    # Start empty
    assert len(meta.query(project_context=ctx)) == 0

    # Add file
    _create_sample_record(records_root, "add123", "approved")
    q = meta.query(project_context=ctx, status="approved")
    assert len(q) == 1
    assert q[0].id6 == "add123"


def test_freshness_file_deleted(tmp_path: Path):
    records_root = tmp_path / "records"
    state_root = tmp_path / "state"
    records_root.mkdir()
    state_root.mkdir()
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    _create_sample_record(records_root, "del123", "approved")
    assert len(meta.query(project_context=ctx)) == 1

    # Delete log file
    (records_root / "meta" / "del123.jsonl").unlink()
    assert len(meta.query(project_context=ctx)) == 0


def test_freshness_disposition_mv(tmp_path: Path):
    records_root = tmp_path / "records"
    state_root = tmp_path / "state"
    records_root.mkdir()
    state_root.mkdir()
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    _create_sample_record(records_root, "mv1234", "approved")
    q1 = meta.query(project_context=ctx, id6="mv1234")
    assert len(q1) == 1
    assert q1[0].status == "approved"

    # Update log with transition to executed and path in executed/
    log_p = records_root / "meta" / "mv1234.jsonl"
    ev = {
        "v": 1,
        "seq": 5,
        "append": 5,
        "at": "2026-11-06T12:05:00Z",
        "actor": {"tool": "test"},
        "op": "transition",
        "from": "approved",
        "to": "executed",
        "path": "plans/executed/mv1234.ipd.md",
    }
    fin_ev = {
        "v": 1,
        "seq": 6,
        "append": 5,
        "at": "2026-11-06T12:05:00Z",
        "actor": {"tool": "test"},
        "op": "finalize",
        "changed_paths": [],
        "scope_result": "within",
        "out_of_scope_paths": [],
        "widened_paths": [],
        "items": [],
        "turns": [],
    }
    with open(log_p, "a", encoding="utf-8") as f:
        f.write(meta.encode_event(ev))
        f.write(meta.encode_event(fin_ev))

    # Next query should see executed status and path without explicit rebuild
    q2 = meta.query(project_context=ctx, status="executed")
    assert len(q2) == 1
    assert q2[0].id6 == "mv1234"
    assert q2[0].path == "plans/executed/mv1234.ipd.md"


def test_freshness_same_size_same_mtime_replacement(tmp_path: Path):
    records_root = tmp_path / "records"
    state_root = tmp_path / "state"
    records_root.mkdir()
    state_root.mkdir()
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    _create_sample_record(records_root, "sz1234", "draft")
    q1 = meta.query(project_context=ctx, status="draft")
    assert len(q1) == 1

    log_p = records_root / "meta" / "sz1234.jsonl"
    orig_stat = log_p.stat()

    # Modify a field while keeping EXACT same file size
    # Replace '"order":1' with '"order":2' (same length)
    old_text = log_p.read_text(encoding="utf-8")
    new_text = old_text.replace('"order":1', '"order":2')
    assert len(new_text) == len(old_text)
    log_p.write_text(new_text, encoding="utf-8")

    # Restore mtime
    os.utime(log_p, ns=(orig_stat.st_atime_ns, orig_stat.st_mtime_ns))
    cur_stat = log_p.stat()
    assert cur_stat.st_size == orig_stat.st_size
    assert cur_stat.st_mtime_ns == orig_stat.st_mtime_ns

    # Keep the file deterministically inside the racy window even on slow CI runners.
    with patch.object(meta, "_RACY_MTIME_WINDOW_NS", 60_000_000_000):
        # Next query detects content change via SHA-256 digest
        q2 = meta.query(project_context=ctx, order=2)
        assert len(q2) == 1
        assert q2[0].id6 == "sz1234"


def test_freshness_dangling_target_appearing(tmp_path: Path):
    records_root = tmp_path / "records"
    state_root = tmp_path / "state"
    records_root.mkdir()
    state_root.mkdir()
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    # Plan A depends on Plan B ('tgt999'), but Plan B does not exist yet
    meta_dir = records_root / "meta"
    meta_dir.mkdir(parents=True, exist_ok=True)
    log_a = meta_dir / "plna01.jsonl"
    ev_a = [
        {
            "v": 1,
            "seq": 1,
            "append": 1,
            "at": "2026-11-06T12:00:00Z",
            "actor": {"tool": "test"},
            "op": "create",
            "path": "plans/pending/plna01.ipd.md",
            "fields": {
                "id": "plna01",
                "type": "ipd",
                "status": "draft",
                "item_dependencies": "executed:tgt999",
            },
        }
    ]
    log_a.write_text("".join(meta.encode_event(e) for e in ev_a), encoding="utf-8")

    # Initially depends_on='tgt999' returns plna01
    q1 = meta.query(project_context=ctx, depends_on="tgt999")
    assert len(q1) == 1

    # Now Plan B appears
    _create_sample_record(records_root, "tgt999", "executed")
    q2 = meta.query(project_context=ctx, depends_on="tgt999")
    assert len(q2) == 1
    assert q2[0].id6 == "plna01"
    assert q2.incomplete == []


def test_freshness_new_nested_directory(tmp_path: Path):
    records_root = tmp_path / "records"
    state_root = tmp_path / "state"
    records_root.mkdir()
    state_root.mkdir()
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    # Populate cache while empty
    assert len(meta.query(project_context=ctx)) == 0

    # Create new nested directory with an unlogged v2 mirror file: freshness detects it as an orphan
    nested_dir = records_root / "plans" / "custom" / "subdir"
    nested_dir.mkdir(parents=True)
    nested_rel = "plans/custom/subdir/20261102-test-01-nst123-slug.ipd.md"
    nested_file = records_root / nested_rel
    nested_file.write_text(
        meta.render_in_file_mirror("nst123", "ipd", "draft") + "\n# Title\n",
        encoding="utf-8",
    )

    q_orphan = meta.query(project_context=ctx, status="draft")
    assert not any(st.id6 == "nst123" for st in q_orphan)
    conn = sqlite3.connect(str(state_root / "index.db"))
    try:
        row = conn.execute(
            "SELECT id6, load_error FROM files WHERE path = ?", (nested_rel,)
        ).fetchone()
    finally:
        conn.close()
    assert row is not None
    assert row[0] == "nst123"
    assert row[1] and "orphan" in row[1]

    # Once the companion log exists, freshness projects the record cleanly
    _create_sample_record(records_root, "nst123", "draft")
    q = meta.query(project_context=ctx, status="draft")
    assert any(st.id6 == "nst123" for st in q)


def test_open_cache_does_not_unlink_db_under_lock_contention(
    tmp_path: Path, monkeypatch
):
    import sqlite3

    records_root = tmp_path / "records"
    state_root = tmp_path / "state"
    records_root.mkdir()
    state_root.mkdir()
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()
    _create_sample_record(records_root, "lck001", "draft")
    assert len(meta.query(project_context=ctx)) == 1

    db_path = state_root / "index.db"
    assert db_path.exists()
    original_inode = db_path.stat().st_ino

    holder = sqlite3.connect(str(db_path), isolation_level=None)
    try:
        holder.execute("BEGIN EXCLUSIVE")
        monkeypatch.setattr(meta, "_SQLITE_CONNECT_TIMEOUT", 0.05)
        monkeypatch.setattr(meta, "_SQLITE_BUSY_TIMEOUT_MS", 50)
        monkeypatch.setattr(meta, "_CACHE_REFRESH_LOCK_TIMEOUT", 0.05)

        conn = meta.open_cache(records_root, state_root=state_root)
        try:
            assert conn is not None
        finally:
            conn.close()
    finally:
        holder.execute("ROLLBACK")
        holder.close()

    assert db_path.exists()
    assert db_path.stat().st_ino == original_inode


def test_check_freshness_concurrent_threads_no_lock_error(tmp_path: Path):
    import concurrent.futures

    records_root = tmp_path / "records"
    state_root = tmp_path / "state"
    records_root.mkdir()
    state_root.mkdir()
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()
    for idx in range(10):
        _create_sample_record(records_root, f"thr{idx:03d}", "draft")

    def _worker(i: int) -> int:
        if i == 0:
            _create_sample_record(records_root, "thr999", "approved")
        return len(meta.query(project_context=ctx))

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        counts = list(pool.map(_worker, range(6)))

    assert all(c >= 10 for c in counts)
    assert any(st.id6 == "thr999" for st in meta.query(project_context=ctx))


def test_check_freshness_purges_existing_excluded_dir_rows_from_files_table(
    tmp_path: Path,
):
    import sqlite3

    records_root = tmp_path / "records"
    state_root = tmp_path / "state"
    records_root.mkdir()
    state_root.mkdir()
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()
    _create_sample_record(records_root, "exc001", "draft")
    excluded_file = records_root / "comms" / "README.md"
    excluded_file.parent.mkdir(parents=True)
    excluded_file.write_text("# Comms\n", encoding="utf-8")

    # Populate cache first, then inject a stale row for an existing file in an excluded dir.
    assert len(meta.query(project_context=ctx)) == 1
    db_path = state_root / "index.db"
    conn = sqlite3.connect(str(db_path))
    try:
        st = excluded_file.stat()
        conn.execute(
            "INSERT OR REPLACE INTO files (path, file_role, id6, size, mtime_ns, content_digest, loaded_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                "comms/README.md",
                "artifact",
                None,
                st.st_size,
                st.st_mtime_ns,
                "deadbeef",
                "2026-01-01T00:00:00Z",
            ),
        )
        conn.commit()
    finally:
        conn.close()

    # Next query must purge the zombie row even though comms/README.md still exists on disk.
    assert len(meta.query(project_context=ctx)) == 1
    conn = sqlite3.connect(str(db_path))
    try:
        remaining = conn.execute(
            "SELECT path FROM files WHERE path = ?", ("comms/README.md",)
        ).fetchall()
    finally:
        conn.close()
    assert remaining == []


def test_check_freshness_skips_readme_in_records_root_and_record_subdirs(
    tmp_path: Path,
):
    records_root = tmp_path / "records"
    state_root = tmp_path / "state"
    records_root.mkdir()
    state_root.mkdir()
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    _create_sample_record(records_root, "rdm001", "approved")
    plan_mirror = records_root / "plans" / "pending" / "rdm001.ipd.md"
    plan_mirror.parent.mkdir(parents=True, exist_ok=True)
    plan_mirror.write_text(
        meta.render_in_file_mirror("rdm001", "ipd", "approved") + "\n# Real Plan\n",
        encoding="utf-8",
    )

    root_readme = records_root / "README.md"
    root_readme.write_text("# Records Root\n", encoding="utf-8")
    plans_readme = records_root / "plans" / "README.md"
    plans_readme.write_text("# Plans Directory\n", encoding="utf-8")

    conn = meta.open_cache(records_root, state_root)
    try:
        meta.check_freshness(conn, records_root, project_context=ctx)
        readme_files = conn.execute(
            "SELECT path FROM files WHERE path IN (?, ?)",
            ("README.md", "plans/README.md"),
        ).fetchall()
        readme_artifacts = conn.execute(
            "SELECT id6, path FROM artifacts WHERE path IN (?, ?)",
            ("README.md", "plans/README.md"),
        ).fetchall()
        real_artifacts = conn.execute("SELECT id6 FROM artifacts").fetchall()
    finally:
        conn.close()

    assert readme_files == []
    assert readme_artifacts == []
    assert real_artifacts == [("rdm001",)]

    q = meta.query(project_context=ctx)
    assert [st.id6 for st in q] == ["rdm001"]
    assert all(not (st.path and Path(st.path).name == "README.md") for st in q)


def test_check_freshness_evicts_preexisting_readme_rows_while_file_stays_on_disk(
    tmp_path: Path,
):
    records_root = tmp_path / "records"
    state_root = tmp_path / "state"
    records_root.mkdir()
    state_root.mkdir()
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    _create_sample_record(records_root, "rdm002", "draft")
    plans_readme = records_root / "plans" / "README.md"
    plans_readme.parent.mkdir(parents=True, exist_ok=True)
    plans_readme.write_text("# Plans Directory\n", encoding="utf-8")
    old_mtime = plans_readme.stat().st_mtime - 60
    os.utime(plans_readme, (old_mtime, old_mtime))

    # Populate cache first, then inject stale pre-fix rows for an on-disk plans/README.md.
    assert [st.id6 for st in meta.query(project_context=ctx)] == ["rdm002"]
    db_path = state_root / "index.db"
    conn = sqlite3.connect(str(db_path))
    try:
        st = plans_readme.stat()
        conn.execute(
            "INSERT OR REPLACE INTO files (path, file_role, id6, size, mtime_ns, content_digest, loaded_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                "plans/README.md",
                "artifact",
                "zmb001",
                st.st_size,
                st.st_mtime_ns,
                "deadbeef",
                "2026-01-01T00:00:00Z",
            ),
        )
        conn.execute(
            "INSERT OR REPLACE INTO artifacts (id6, type, path, status, valid, id_derived) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            ("zmb001", "ipd", "plans/README.md", None, 1, 1),
        )
        conn.execute(
            "INSERT OR REPLACE INTO ipd (id6, status, path) VALUES (?, ?, ?)",
            ("zmb001", None, "plans/README.md"),
        )
        conn.commit()
    finally:
        conn.close()

    # Freshness check must evict both files and artifacts rows while plans/README.md remains on disk.
    cache_conn = meta.open_cache(records_root, state_root)
    try:
        meta.check_freshness(cache_conn, records_root, project_context=ctx)
        remaining_files = cache_conn.execute(
            "SELECT path FROM files WHERE path = ?", ("plans/README.md",)
        ).fetchall()
        remaining_artifacts = cache_conn.execute(
            "SELECT id6, path FROM artifacts WHERE id6 = ? OR path = ?",
            ("zmb001", "plans/README.md"),
        ).fetchall()
        remaining_ipd = cache_conn.execute(
            "SELECT id6 FROM ipd WHERE id6 = ?", ("zmb001",)
        ).fetchall()
    finally:
        cache_conn.close()

    assert plans_readme.exists()
    assert remaining_files == []
    assert remaining_artifacts == []
    assert remaining_ipd == []

    # Subsequent queries must continue returning only real records with zero stale rows.
    for _ in range(2):
        q = meta.query(project_context=ctx)
        assert [st.id6 for st in q] == ["rdm002"]

    verify_conn = sqlite3.connect(str(db_path))
    try:
        assert (
            verify_conn.execute(
                "SELECT path FROM files WHERE path = ?", ("plans/README.md",)
            ).fetchall()
            == []
        )
        assert (
            verify_conn.execute(
                "SELECT id6 FROM artifacts WHERE id6 = ? OR path = ?",
                ("zmb001", "plans/README.md"),
            ).fetchall()
            == []
        )
    finally:
        verify_conn.close()


# --------------------------------------------------------------------------------------
# IPD 41bem-tat88: release_gates.release_id6 resolution across loader paths
# --------------------------------------------------------------------------------------


def _write_release_log(
    records_root: Path,
    id6: str,
    *,
    status: str = "planned",
    version: str = "1.0.0",
) -> Path:
    meta_dir = records_root / "meta"
    meta_dir.mkdir(parents=True, exist_ok=True)
    log_p = meta_dir / f"{id6}.jsonl"
    events = [
        {
            "v": 1,
            "seq": 1,
            "append": 1,
            "at": "2026-12-09T09:00:00Z",
            "actor": {"tool": "test"},
            "op": "create",
            "path": f"releases/20261209-{id6}-01-{id6}-rel.release.md",
            "fields": {
                "id": id6,
                "type": "release",
                "status": "planned",
                "version": version,
                "title": f"Release {version}",
            },
        }
    ]
    if status != "planned":
        events.append(
            {
                "v": 1,
                "seq": 2,
                "append": 2,
                "at": "2026-12-09T09:01:00Z",
                "actor": {"tool": "test"},
                "op": "transition",
                "from": "planned",
                "to": status,
            }
        )
    log_p.write_text("".join(meta.encode_event(e) for e in events), encoding="utf-8")
    return log_p


def _append_release_transition(
    records_root: Path,
    id6: str,
    *,
    seq: int,
    from_status: str,
    to_status: str,
) -> None:
    log_p = records_root / "meta" / f"{id6}.jsonl"
    ev = {
        "v": 1,
        "seq": seq,
        "append": seq,
        "at": f"2026-12-09T09:0{seq}:00Z",
        "actor": {"tool": "test"},
        "op": "transition",
        "from": from_status,
        "to": to_status,
    }
    with open(log_p, "a", encoding="utf-8") as fh:
        fh.write(meta.encode_event(ev))


def _write_gated_ipd_log(
    records_root: Path,
    id6: str,
    *,
    blocks_release: str,
) -> Path:
    meta_dir = records_root / "meta"
    meta_dir.mkdir(parents=True, exist_ok=True)
    log_p = meta_dir / f"{id6}.jsonl"
    ev = {
        "v": 1,
        "seq": 1,
        "append": 1,
        "at": "2026-12-09T09:00:00Z",
        "actor": {"tool": "test"},
        "op": "create",
        "path": f"plans/pending/20261209-test-01-{id6}-plan.ipd.md",
        "fields": {
            "id": id6,
            "type": "ipd",
            "status": "draft",
            "set": "test",
            "order": 1,
            "blocks_release": blocks_release,
            "title": f"Gated plan {id6}",
        },
    }
    log_p.write_text(meta.encode_event(ev), encoding="utf-8")
    return log_p


def _fetch_release_gates(conn: sqlite3.Connection) -> dict[str, tuple[str, str | None]]:
    return {
        row[0]: (row[1], row[2])
        for row in conn.execute(
            "SELECT id6, release_raw, release_id6 FROM release_gates"
        ).fetchall()
    }


def test_release_gates_next_resolves_in_standard_and_custom_roots(tmp_path: Path):
    layouts = [
        (tmp_path / "repo" / ".aw" / "records", tmp_path / "repo" / ".aw" / "state"),
        (tmp_path / "custom_companion" / "records", tmp_path / "custom_state"),
    ]
    for records_root, state_root in layouts:
        records_root.mkdir(parents=True)
        state_root.mkdir(parents=True)
        ctx = type(
            "Ctx",
            (),
            {"logical_roots": {"records": records_root, "state": state_root}},
        )()

        _write_release_log(
            records_root, "11bab-bob11", status="planned", version="1.0.0"
        )
        _write_gated_ipd_log(records_root, "33fub-fab33", blocks_release="next")

        conn = meta.open_cache(records_root, state_root)
        try:
            meta.check_freshness(conn, records_root, project_context=ctx)
            gates = _fetch_release_gates(conn)
        finally:
            conn.close()

        assert gates == {"33fub-fab33": ("next", "11bab-bob11")}


def test_release_gates_next_absent_and_cleared_on_ship_or_delete(tmp_path: Path):
    records_root = tmp_path / "repo" / ".aw" / "records"
    state_root = tmp_path / "repo" / ".aw" / "state"
    records_root.mkdir(parents=True)
    state_root.mkdir(parents=True)
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    _write_release_log(records_root, "11bab-bob11", status="shipped", version="0.9.0")
    gated_log = _write_gated_ipd_log(records_root, "33fub-fab33", blocks_release="next")
    orig_gated_mtime = gated_log.stat().st_mtime_ns

    conn = meta.open_cache(records_root, state_root)
    try:
        # Zero planned releases -> NULL
        meta.check_freshness(conn, records_root, project_context=ctx)
        assert _fetch_release_gates(conn) == {"33fub-fab33": ("next", None)}

        # Add sole planned release -> resolves without changing gated log
        _write_release_log(
            records_root, "22dad-dod22", status="planned", version="1.0.0"
        )
        meta.check_freshness(conn, records_root, project_context=ctx)
        assert _fetch_release_gates(conn) == {"33fub-fab33": ("next", "22dad-dod22")}

        # Transition sole planned release to shipped -> clears back to NULL
        _append_release_transition(
            records_root,
            "22dad-dod22",
            seq=2,
            from_status="planned",
            to_status="shipped",
        )
        meta.check_freshness(conn, records_root, project_context=ctx)
        assert _fetch_release_gates(conn) == {"33fub-fab33": ("next", None)}

        # Add another sole planned release, then delete its log -> clears back to NULL
        rel_c_log = _write_release_log(
            records_root, "44gig-gag44", status="planned", version="1.1.0"
        )
        meta.check_freshness(conn, records_root, project_context=ctx)
        assert _fetch_release_gates(conn) == {"33fub-fab33": ("next", "44gig-gag44")}

        rel_c_log.unlink()
        meta.check_freshness(conn, records_root, project_context=ctx)
        assert _fetch_release_gates(conn) == {"33fub-fab33": ("next", None)}
    finally:
        conn.close()

    assert gated_log.stat().st_mtime_ns == orig_gated_mtime


def test_release_gates_next_ambiguous_clears_and_reresolves(tmp_path: Path):
    records_root = tmp_path / "repo" / ".aw" / "records"
    state_root = tmp_path / "repo" / ".aw" / "state"
    records_root.mkdir(parents=True)
    state_root.mkdir(parents=True)
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    _write_release_log(records_root, "11bab-bob11", status="planned", version="1.0.0")
    _write_release_log(records_root, "22dad-dod22", status="planned", version="2.0.0")
    _write_gated_ipd_log(records_root, "33fub-fab33", blocks_release="next")

    conn = meta.open_cache(records_root, state_root)
    try:
        # Two planned releases -> ambiguous -> NULL
        meta.check_freshness(conn, records_root, project_context=ctx)
        assert _fetch_release_gates(conn) == {"33fub-fab33": ("next", None)}

        # Ship one -> resolves to the remaining planned release
        _append_release_transition(
            records_root,
            "11bab-bob11",
            seq=2,
            from_status="planned",
            to_status="shipped",
        )
        meta.check_freshness(conn, records_root, project_context=ctx)
        assert _fetch_release_gates(conn) == {"33fub-fab33": ("next", "22dad-dod22")}

        # Introduce a second planned release again -> clears resolved value back to NULL
        _write_release_log(
            records_root, "44gig-gag44", status="planned", version="3.0.0"
        )
        meta.check_freshness(conn, records_root, project_context=ctx)
        assert _fetch_release_gates(conn) == {"33fub-fab33": ("next", None)}
    finally:
        conn.close()


def test_release_gates_next_succession_without_modifying_gated_log(tmp_path: Path):
    records_root = tmp_path / "repo" / ".aw" / "records"
    state_root = tmp_path / "repo" / ".aw" / "state"
    records_root.mkdir(parents=True)
    state_root.mkdir(parents=True)
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    _write_release_log(records_root, "11bab-bob11", status="planned", version="1.0.0")
    gated_log = _write_gated_ipd_log(records_root, "33fub-fab33", blocks_release="next")
    orig_stat = gated_log.stat()
    orig_bytes = gated_log.read_bytes()

    conn = meta.open_cache(records_root, state_root)
    try:
        meta.check_freshness(conn, records_root, project_context=ctx)
        assert _fetch_release_gates(conn) == {"33fub-fab33": ("next", "11bab-bob11")}

        # Ship release A and introduce planned release B without modifying the gated IPD log
        _append_release_transition(
            records_root,
            "11bab-bob11",
            seq=2,
            from_status="planned",
            to_status="shipped",
        )
        _write_release_log(
            records_root, "22dad-dod22", status="planned", version="2.0.0"
        )

        meta.check_freshness(conn, records_root, project_context=ctx)
        assert _fetch_release_gates(conn) == {"33fub-fab33": ("next", "22dad-dod22")}
    finally:
        conn.close()

    assert gated_log.stat().st_mtime_ns == orig_stat.st_mtime_ns
    assert gated_log.read_bytes() == orig_bytes


def test_release_gates_explicit_id6_version_unknown_ambiguous_and_orphan(
    tmp_path: Path,
):
    records_root = tmp_path / "repo" / ".aw" / "records"
    state_root = tmp_path / "repo" / ".aw" / "state"
    records_root.mkdir(parents=True)
    state_root.mkdir(parents=True)
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    _write_release_log(records_root, "11bab-bob11", status="planned", version="2.0.0")
    _write_release_log(records_root, "22dad-dod22", status="shipped", version="v3.1.0")
    _write_release_log(records_root, "44gig-gag44", status="shipped", version="4.0.0")
    _write_release_log(records_root, "55huk-hak55", status="shipped", version="v4.0.0")

    # Orphan .release.md with no metadata log -> recorded with valid = 0
    orphan_rel = (
        records_root
        / "releases"
        / "20261209-66jod-jad66-01-66jod-jad66-orphan.release.md"
    )
    orphan_rel.parent.mkdir(parents=True, exist_ok=True)
    orphan_rel.write_text(
        meta.render_in_file_mirror("66jod-jad66", "release", "planned")
        + "\n# Orphan Release\n",
        encoding="utf-8",
    )

    _write_gated_ipd_log(records_root, "ipd001", blocks_release="11bab-bob11")
    _write_gated_ipd_log(records_root, "ipd002", blocks_release="2.0.0")
    _write_gated_ipd_log(records_root, "ipd003", blocks_release="v2.0.0")
    _write_gated_ipd_log(records_root, "ipd004", blocks_release="3.1.0")
    _write_gated_ipd_log(records_root, "ipd005", blocks_release="99zop-zap99")
    _write_gated_ipd_log(records_root, "ipd006", blocks_release="4.0.0")
    _write_gated_ipd_log(records_root, "ipd007", blocks_release="v4.0.0")
    _write_gated_ipd_log(records_root, "ipd008", blocks_release="66jod-jad66")

    conn = meta.open_cache(records_root, state_root)
    try:
        meta.check_freshness(conn, records_root, project_context=ctx)
        orphan_row = conn.execute(
            "SELECT valid FROM artifacts WHERE id6 = ?", ("66jod-jad66",)
        ).fetchone()
        gates = _fetch_release_gates(conn)
    finally:
        conn.close()

    assert orphan_row == (0,)
    assert gates == {
        "ipd001": ("11bab-bob11", "11bab-bob11"),
        "ipd002": ("2.0.0", "11bab-bob11"),
        "ipd003": ("v2.0.0", "11bab-bob11"),
        "ipd004": ("3.1.0", "22dad-dod22"),
        "ipd005": ("99zop-zap99", None),
        "ipd006": ("4.0.0", None),
        "ipd007": ("v4.0.0", None),
        "ipd008": ("66jod-jad66", None),
    }


def test_release_gates_direct_create_and_append_write_paths(tmp_path: Path):
    records_root = tmp_path / "repo" / ".aw" / "records"
    state_root = tmp_path / "repo" / ".aw" / "state"
    records_root.mkdir(parents=True)
    state_root.mkdir(parents=True)
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    def _read_gates_direct() -> dict[str, tuple[str, str | None]]:
        direct_conn = sqlite3.connect(str(state_root / "index.db"))
        try:
            return _fetch_release_gates(direct_conn)
        finally:
            direct_conn.close()

    res_rel1 = meta.create(
        "11bab-bob11",
        "release",
        {"status": "planned", "version": "1.0.0", "title": "Release 1.0"},
        "# Release 1.0\n",
        destination="releases/20261209-11bab-bob11-01-11bab-bob11-r1.release.md",
        project_context=ctx,
        actor={"tool": "test"},
    )
    assert res_rel1.get("committed") is True

    res_ipd = meta.create(
        "33fub-fab33",
        "ipd",
        {
            "status": "draft",
            "set": "test",
            "order": 1,
            "blocks_release": "next",
            "title": "Gated Plan",
        },
        "# Gated Plan\n",
        destination="plans/pending/20261209-test-01-33fub-fab33-plan.ipd.md",
        project_context=ctx,
        actor={"tool": "test"},
    )
    assert res_ipd.get("committed") is True
    assert _read_gates_direct() == {"33fub-fab33": ("next", "11bab-bob11")}

    res_ship = meta.append(
        "11bab-bob11",
        [{"op": "transition", "from": "planned", "to": "shipped"}],
        project_context=ctx,
        actor={"tool": "test"},
    )
    assert res_ship.get("committed") is True
    assert _read_gates_direct() == {"33fub-fab33": ("next", None)}

    res_rel2 = meta.create(
        "22dad-dod22",
        "release",
        {"status": "planned", "version": "2.0.0", "title": "Release 2.0"},
        "# Release 2.0\n",
        destination="releases/20261209-22dad-dod22-01-22dad-dod22-r2.release.md",
        project_context=ctx,
        actor={"tool": "test"},
    )
    assert res_rel2.get("committed") is True
    assert _read_gates_direct() == {"33fub-fab33": ("next", "22dad-dod22")}


def test_log_v5_cache_rebuilds_automatically_to_log_v6_with_release_gates(
    tmp_path: Path,
):
    import hashlib
    import json

    assert meta.LOADER_VERSION.startswith("log_v")
    assert int(meta.LOADER_VERSION.removeprefix("log_v")) >= 6

    records_root = tmp_path / "repo" / ".aw" / "records"
    state_root = tmp_path / "repo" / ".aw" / "state"
    records_root.mkdir(parents=True)
    state_root.mkdir(parents=True)
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    _write_release_log(records_root, "11bab-bob11", status="planned", version="1.0.0")
    _write_gated_ipd_log(records_root, "33fub-fab33", blocks_release="next")
    _write_gated_ipd_log(records_root, "44gig-gag44", blocks_release="11bab-bob11")

    items = []
    for t in sorted(meta.REGISTRY.keys()):
        field_items = []
        for f in sorted(meta.REGISTRY[t].keys()):
            fdef = meta.REGISTRY[t][f]
            vals = sorted(list(fdef.allowed_values)) if fdef.allowed_values else []
            field_items.append((f, fdef.value_type, fdef.ownership, vals))
        items.append((t, field_items))
    log_v5_hash = hashlib.sha256(
        json.dumps(
            {"version": meta.LAYOUT_VERSION, "loader": "log_v5", "registry": items},
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    # Build cache, then simulate a pre-fix log_v5 index.db with NULL release_id6 values.
    conn1 = meta.open_cache(records_root, state_root)
    try:
        meta.check_freshness(conn1, records_root, project_context=ctx)
        with conn1:
            conn1.execute("UPDATE release_gates SET release_id6 = NULL")
            conn1.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES ('schema_hash', ?)",
                (log_v5_hash,),
            )
        assert _fetch_release_gates(conn1) == {
            "33fub-fab33": ("next", None),
            "44gig-gag44": ("11bab-bob11", None),
        }
    finally:
        conn1.close()

    # Re-opening must rebuild automatically to log_v6 and populate release_gates.release_id6.
    conn2 = meta.open_cache(records_root, state_root)
    try:
        stored_hash = conn2.execute(
            "SELECT value FROM meta WHERE key = 'schema_hash'"
        ).fetchone()[0]
        assert stored_hash == meta.compute_schema_hash()
        meta.check_freshness(conn2, records_root, project_context=ctx)
        gates = _fetch_release_gates(conn2)
    finally:
        conn2.close()

    assert gates == {
        "33fub-fab33": ("next", "11bab-bob11"),
        "44gig-gag44": ("11bab-bob11", "11bab-bob11"),
    }


# --------------------------------------------------------------------------------------
# IPD 30nom-zax64: files.declared_id6, LOADER_VERSION log_v7, and query_record_files
# --------------------------------------------------------------------------------------


def test_log_v6_cache_rebuilds_automatically_to_log_v7_with_declared_id6(
    tmp_path: Path,
):
    import hashlib
    import json

    assert meta.LOADER_VERSION.startswith("log_v")
    assert int(meta.LOADER_VERSION.removeprefix("log_v")) >= 7
    assert len(meta.CACHE_TABLES_4_5A) == 44

    records_root = tmp_path / "repo" / ".aw" / "records"
    state_root = tmp_path / "repo" / ".aw" / "state"
    plan_dir = records_root / "plans" / "pending"
    plan_dir.mkdir(parents=True)
    state_root.mkdir(parents=True)
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    _create_sample_record(records_root, "11bab-bob11", "approved")
    plan_file = plan_dir / "20261210-set1-01-11bab-bob11-plan.ipd.md"
    plan_file.write_text(
        meta.render_in_file_mirror("11bab-bob11", "ipd", "approved") + "\n# Plan\n",
        encoding="utf-8",
    )

    items = []
    for t in sorted(meta.REGISTRY.keys()):
        field_items = []
        for f in sorted(meta.REGISTRY[t].keys()):
            fdef = meta.REGISTRY[t][f]
            vals = sorted(list(fdef.allowed_values)) if fdef.allowed_values else []
            field_items.append((f, fdef.value_type, fdef.ownership, vals))
        items.append((t, field_items))
    log_v6_hash = hashlib.sha256(
        json.dumps(
            {"version": meta.LAYOUT_VERSION, "loader": "log_v6", "registry": items},
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    # Build a synthetic log_v6 index.db whose files table lacks declared_id6.
    db_file = state_root / "index.db"
    conn1 = sqlite3.connect(str(db_file))
    try:
        conn1.executescript(
            """
            CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE files (
                path TEXT PRIMARY KEY,
                file_role TEXT,
                id6 TEXT,
                size INTEGER,
                mtime_ns INTEGER,
                content_digest TEXT,
                loaded_at TEXT,
                load_error TEXT
            );
            """
        )
        conn1.execute(
            "INSERT INTO meta (key, value) VALUES ('schema_hash', ?)",
            (log_v6_hash,),
        )
        conn1.commit()
        cols_before = [
            r[1] for r in conn1.execute("PRAGMA table_info(files)").fetchall()
        ]
        assert "declared_id6" not in cols_before
    finally:
        conn1.close()

    # Re-opening must rebuild automatically to log_v7 with declared_id6 populated.
    conn2 = meta.open_cache(records_root, state_root)
    try:
        cols_after = [
            r[1] for r in conn2.execute("PRAGMA table_info(files)").fetchall()
        ]
        assert "declared_id6" in cols_after
        stored_hash = conn2.execute(
            "SELECT value FROM meta WHERE key = 'schema_hash'"
        ).fetchone()[0]
        assert stored_hash == meta.compute_schema_hash()
    finally:
        conn2.close()

    entries = meta.query_record_files(project_context=ctx)
    assert entries == (
        meta.RecordFileEntry(
            path="plans/pending/20261210-set1-01-11bab-bob11-plan.ipd.md",
            file_role="artifact",
            declared_id6="11bab-bob11",
        ),
    )


def test_read_declared_id6_and_files_declared_id6_formats(tmp_path: Path):
    yaml_mirror = "---\nid: 11bab-bob11\nstatus: draft\n---\n# Mirror\n"
    prompt_mirror = (
        "<!-- aw-managed-prompt: id: 22dad-dod22 status: pending -->\n# Prompt\n"
    )
    legacy_bullet = "# Legacy Plan\n\n- Id: 33fub-fab33\n- Status: draft\n\n## Goal\n"
    bom_yaml = "\ufeff---\nid: 44gig-gag44\nstatus: reference\n---\n# Research\n"
    filename_only_body = "# Plan without declared id\n\n## Goal\nBody text.\n"
    loose_bullet = "# Loose\n\n- Id: 55huk-hak55 (extra trailing text)\n\n## Goal\n"

    assert meta.read_declared_id6(yaml_mirror) == "11bab-bob11"
    assert meta.read_declared_id6(prompt_mirror) == "22dad-dod22"
    assert meta.read_declared_id6(legacy_bullet) == "33fub-fab33"
    assert meta.read_declared_id6(bom_yaml) == "44gig-gag44"
    assert meta.read_declared_id6(filename_only_body) is None
    assert meta.read_declared_id6(loose_bullet) is None

    repo = tmp_path / "repo"
    records_root = repo / ".aw" / "records"
    state_root = repo / ".aw" / "state"
    (repo / ".aw" / "config").mkdir(parents=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        '{"metadata_schema": 2}\n', encoding="utf-8"
    )
    (records_root / "meta").mkdir(parents=True)
    (records_root / "plans" / "pending").mkdir(parents=True)
    (records_root / "prompts" / "pending").mkdir(parents=True)
    (records_root / "research").mkdir(parents=True)
    state_root.mkdir(parents=True)

    p_yaml = (
        records_root / "plans" / "pending" / "20261210-set1-01-11bab-bob11-yaml.ipd.md"
    )
    p_yaml.write_text(yaml_mirror, encoding="utf-8")

    p_prompt = (
        records_root
        / "prompts"
        / "pending"
        / "20261210-set1-01-22dad-dod22-prompt.prompt.md"
    )
    p_prompt.write_text(prompt_mirror, encoding="utf-8")

    p_bullet = (
        records_root
        / "plans"
        / "pending"
        / "20261210-set1-02-33fub-fab33-bullet.ipd.md"
    )
    p_bullet.write_text(legacy_bullet, encoding="utf-8")

    p_fn_only = (
        records_root
        / "plans"
        / "pending"
        / "20261210-set1-03-66jod-jad66-fnonly.ipd.md"
    )
    p_fn_only.write_text(filename_only_body, encoding="utf-8")

    ctx = meta.legacy_context(repo)
    entries = meta.query_record_files(project_context=ctx)
    by_path = {e.path: e for e in entries}

    assert (
        by_path["plans/pending/20261210-set1-01-11bab-bob11-yaml.ipd.md"].declared_id6
        == "11bab-bob11"
    )
    assert (
        by_path[
            "prompts/pending/20261210-set1-01-22dad-dod22-prompt.prompt.md"
        ].declared_id6
        == "22dad-dod22"
    )
    assert (
        by_path["plans/pending/20261210-set1-02-33fub-fab33-bullet.ipd.md"].declared_id6
        == "33fub-fab33"
    )
    assert (
        by_path["plans/pending/20261210-set1-03-66jod-jad66-fnonly.ipd.md"].declared_id6
        is None
    )

    # Filename-only fallback in files.id6 is preserved for orphan/body projections.
    conn = sqlite3.connect(str(state_root / "index.db"))
    try:
        row = conn.execute(
            "SELECT id6, declared_id6 FROM files WHERE path = ?",
            ("plans/pending/20261210-set1-03-66jod-jad66-fnonly.ipd.md",),
        ).fetchone()
    finally:
        conn.close()
    assert row == ("66jod-jad66", None)


def test_query_record_files_preserves_collisions_validates_roles_and_forces_freshness(
    tmp_path: Path,
):
    repo = tmp_path / "repo"
    records_root = repo / ".aw" / "records"
    state_root = repo / ".aw" / "state"
    (repo / ".aw" / "config").mkdir(parents=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        '{"metadata_schema": 2}\n', encoding="utf-8"
    )
    (records_root / "meta").mkdir(parents=True)
    pending = records_root / "plans" / "pending"
    pending.mkdir(parents=True)
    state_root.mkdir(parents=True)

    p1 = pending / "20261210-set1-01-xxxxxx-first.ipd.md"
    p2 = pending / "20261210-set1-02-yyyyyy-second.ipd.md"
    p1.write_text(
        "---\nid: 11bab-bob11\nstatus: draft\n---\n# First\n", encoding="utf-8"
    )
    p2.write_text(
        "---\nid: 11bab-bob11\nstatus: draft\n---\n# Second\n", encoding="utf-8"
    )

    ctx = meta.legacy_context(repo)

    # Validation: empty, bare str, or unknown role raises ValueError.
    with pytest.raises(ValueError):
        meta.query_record_files(project_context=ctx, file_roles=())
    with pytest.raises(ValueError):
        meta.query_record_files(project_context=ctx, file_roles="artifact")
    with pytest.raises(ValueError):
        meta.query_record_files(project_context=ctx, file_roles=("artifact", "bogus"))

    # Both colliding paths survive in query_record_files ordered by path.
    entries = meta.query_record_files(project_context=ctx)
    assert entries == (
        meta.RecordFileEntry(
            path="plans/pending/20261210-set1-01-xxxxxx-first.ipd.md",
            file_role="artifact",
            declared_id6="11bab-bob11",
        ),
        meta.RecordFileEntry(
            path="plans/pending/20261210-set1-02-yyyyyy-second.ipd.md",
            file_role="artifact",
            declared_id6="11bab-bob11",
        ),
    )

    # Inside scan_once(), force_freshness=True detects an in-place declared-id rewrite.
    with meta.scan_once():
        first_read = meta.query_record_files(project_context=ctx)
        assert [e.declared_id6 for e in first_read] == ["11bab-bob11", "11bab-bob11"]

        p2.write_text(
            "---\nid: 22dad-dod22\nstatus: draft\n---\n# Second rewritten\n",
            encoding="utf-8",
        )

        # Without force_freshness, scan_once reuses the cached freshness decision.
        cached_read = meta.query_record_files(project_context=ctx)
        assert [e.declared_id6 for e in cached_read] == ["11bab-bob11", "11bab-bob11"]

        # With force_freshness=True, check_freshness runs and observes the new declared_id6.
        forced_read = meta.query_record_files(project_context=ctx, force_freshness=True)
        assert [e.declared_id6 for e in forced_read] == ["11bab-bob11", "22dad-dod22"]


# --------------------------------------------------------------------------------------
# IPD 87nuf-yiz96: Nine run-index SQLite tables, indexes, and log_v7 -> log_v8 rebuild
# --------------------------------------------------------------------------------------


def test_log_v7_cache_rebuilds_automatically_to_log_v8_with_run_index_tables(
    tmp_path: Path,
):
    import hashlib
    import json

    assert meta.LOADER_VERSION.startswith("log_v")
    assert int(meta.LOADER_VERSION.removeprefix("log_v")) >= 8
    assert len(meta.CACHE_TABLES_4_5A) == 44
    assert list(meta.CACHE_TABLES_4_5A) == sorted(meta.CACHE_TABLES_4_5A)
    expected_run_tables = (
        "attempts",
        "run_events",
        "run_files",
        "run_items",
        "run_outcomes",
        "run_questions",
        "run_telemetry",
        "runs",
        "turn_steps",
    )
    assert meta.RUN_INDEX_TABLES == expected_run_tables
    for tbl in expected_run_tables:
        assert tbl in meta.CACHE_TABLES_4_5A

    records_root = tmp_path / "repo" / ".aw" / "records"
    state_root = tmp_path / "repo" / ".aw" / "state"
    records_root.mkdir(parents=True)
    state_root.mkdir(parents=True)

    items = []
    for t in sorted(meta.REGISTRY.keys()):
        field_items = []
        for f in sorted(meta.REGISTRY[t].keys()):
            fdef = meta.REGISTRY[t][f]
            vals = sorted(list(fdef.allowed_values)) if fdef.allowed_values else []
            field_items.append((f, fdef.value_type, fdef.ownership, vals))
        items.append((t, field_items))
    log_v7_hash = hashlib.sha256(
        json.dumps(
            {"version": meta.LAYOUT_VERSION, "loader": "log_v7", "registry": items},
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    # Build a synthetic pre-run-index log_v7 index.db without the nine run tables.
    db_file = state_root / "index.db"
    conn1 = sqlite3.connect(str(db_file))
    try:
        conn1.executescript(
            """
            CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE artifacts (id6 TEXT PRIMARY KEY);
            """
        )
        conn1.execute(
            "INSERT INTO meta (key, value) VALUES ('schema_hash', ?)",
            (log_v7_hash,),
        )
        conn1.commit()
        before_tables = {
            r[0]
            for r in conn1.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        for tbl in expected_run_tables:
            assert tbl not in before_tables
    finally:
        conn1.close()

    # Re-opening must rebuild automatically with all 42 tables, 9 run tables, 2 finalize tables, and indexes.
    conn2 = meta.open_cache(records_root, state_root)
    try:
        after_tables = sorted(
            r[0]
            for r in conn2.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
            if not r[0].startswith("sqlite_")
        )
        assert after_tables == sorted(meta.CACHE_TABLES_4_5A)
        assert len(after_tables) == 44
        assert "changed_paths" in after_tables
        assert "plan_items" in after_tables
        assert "turns" in after_tables
        assert "turn_items" in after_tables

        indexes = {
            r[0]
            for r in conn2.execute(
                "SELECT name FROM sqlite_master WHERE type='index'"
            ).fetchall()
            if r[0] and not r[0].startswith("sqlite_")
        }
        expected_run_indexes = {
            "idx_run_items_id6",
            "idx_attempts_id6",
            "idx_attempts_run_attempt",
            "idx_run_events_id6",
            "idx_run_questions_id6",
            "idx_turn_steps_join",
        }
        assert expected_run_indexes.issubset(indexes)

        # Spot-check key columns and 4.5c renames across all nine run tables.
        expected_cols = {
            "runs": {
                "run_id",
                "host",
                "driver",
                "driver_sha256",
                "terminal",
                "source_fingerprint",
                "options_json",
                "extra_json",
            },
            "run_items": {
                "run_id",
                "position",
                "id6",
                "item_status",
                "plan_role",
                "set_id",
                "order_nn",
                "extra_json",
            },
            "attempts": {
                "run_id",
                "item_position",
                "attempt_no",
                "id6",
                "lane_id",
                "host_posture",
                "prompt_digest",
                "disposition",
                "extra_json",
            },
            "turn_steps": {
                "run_id",
                "item_position",
                "attempt_no",
                "turn_role",
                "turn_index",
                "step_index",
                "cost_amount",
                "cost_currency",
                "item_id",
                "extra_json",
            },
            "run_events": {
                "run_id",
                "ordinal",
                "at",
                "event",
                "id6",
                "position",
                "payload_json",
            },
            "run_outcomes": {
                "run_id",
                "item_position",
                "attempt_no",
                "outcome_role",
                "summary_digest",
                "extra_json",
            },
            "run_questions": {
                "run_id",
                "question_id",
                "item_position",
                "id6",
                "status",
                "gates_verdict",
                "extra_json",
            },
            "run_telemetry": {
                "run_id",
                "execution_id",
                "event_kind",
                "phase",
                "cpu_seconds",
                "rss_bytes",
                "extra_json",
            },
            "run_files": {
                "run_id",
                "rel_path",
                "file_role",
                "size",
                "content_digest",
            },
        }
        for tbl, cols in expected_cols.items():
            actual_cols = {
                r[1] for r in conn2.execute(f"PRAGMA table_info({tbl})").fetchall()
            }
            assert cols.issubset(actual_cols), f"{tbl} missing {cols - actual_cols}"
        # run_files carries fixed columns only (no extra_json).
        run_files_cols = {
            r[1] for r in conn2.execute("PRAGMA table_info(run_files)").fetchall()
        }
        assert run_files_cols == {
            "run_id",
            "rel_path",
            "file_role",
            "size",
            "content_digest",
        }

        meta_rows = dict(conn2.execute("SELECT key, value FROM meta").fetchall())
        assert meta_rows["schema_hash"] == meta.compute_schema_hash()
        assert meta_rows["runs_root"] == ""
        assert meta_rows["run_reader_version"] == meta.RUN_READER_VERSION
    finally:
        conn2.close()
