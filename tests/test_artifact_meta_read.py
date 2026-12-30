"""Tests for artifact_meta read operations, query planner, and git read_at.

IPD 96jav-hug94 / E-13, E-14.
Validates V-13 (-k "read or query or incomplete") and V-14 (-k read_at).
"""

from __future__ import annotations

from pathlib import Path
import sqlite3
import subprocess
import pytest

from agent_workflows import artifact_meta as meta


pytestmark = pytest.mark.core


# --------------------------------------------------------------------------------------
# Helper to initialize records
# --------------------------------------------------------------------------------------


def _create_plan_log(
    records_root: Path,
    id6: str,
    status: str = "draft",
    set_id: str = "test",
    order_nn: int = 1,
    depends_on: str | None = None,
    path: str | None = None,
) -> Path:
    meta_dir = records_root / "meta"
    meta_dir.mkdir(parents=True, exist_ok=True)
    log_p = meta_dir / f"{id6}.jsonl"
    p = path or f"plans/pending/{id6}.ipd.md"
    fields = {
        "id": id6,
        "type": "ipd",
        "status": "draft",
        "set": set_id,
        "order": order_nn,
    }
    if depends_on:
        fields["item_dependencies"] = f"executed:{depends_on}"

    events = [
        {
            "v": 1,
            "seq": 1,
            "append": 1,
            "at": "2026-11-06T12:00:00Z",
            "actor": {"tool": "test"},
            "op": "create",
            "path": p,
            "fields": fields,
        }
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

    log_p.write_bytes("".join(meta.encode_event(e) for e in events).encode("utf-8"))
    return log_p


# --------------------------------------------------------------------------------------
# E-13 & V-13: Read functions, Query, and Incomplete Reporting (-k "read or query or incomplete")
# --------------------------------------------------------------------------------------


def test_read_valid_record(tmp_path: Path):
    """read(id6) returns current State."""
    records_root = tmp_path / "records"
    state_root = tmp_path / "state"
    records_root.mkdir()
    state_root.mkdir()
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    _create_plan_log(records_root, "rd0001", "approved", "metastore", 1)
    st = meta.read("rd0001", project_context=ctx)
    assert st.id6 == "rd0001"
    assert st.status == "approved"
    assert st.set_id == "metastore"
    assert st.order_nn == 1
    assert st.valid == 1


def test_read_absent_record_fails_closed(tmp_path: Path):
    """read(id6) fails closed on absent record."""
    records_root = tmp_path / "records"
    state_root = tmp_path / "state"
    records_root.mkdir()
    state_root.mkdir()
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    with pytest.raises(ValueError, match="artifact not found"):
        meta.read("abs001", project_context=ctx)


def test_read_invalid_record_fails_closed(tmp_path: Path):
    """read(id6) fails closed on invalid record."""
    records_root = tmp_path / "records"
    state_root = tmp_path / "state"
    records_root.mkdir()
    state_root.mkdir()
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    # Corrupt log
    meta_dir = records_root / "meta"
    meta_dir.mkdir(parents=True)
    (meta_dir / "bad001.jsonl").write_text("not-json-line\n", encoding="utf-8")

    with pytest.raises(ValueError, match="invalid record"):
        meta.read("bad001", project_context=ctx)


def test_history_event_log(tmp_path: Path):
    """history(id6) returns ordered events."""
    records_root = tmp_path / "records"
    state_root = tmp_path / "state"
    records_root.mkdir()
    state_root.mkdir()
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    _create_plan_log(records_root, "hst001", "approved")
    hist = meta.history("hst001", project_context=ctx)
    assert len(hist) == 4
    assert [e["seq"] for e in hist] == [1, 2, 3, 4]
    assert hist[0]["op"] == "create"
    assert hist[-1]["op"] == "transition"
    assert hist[-1]["to"] == "approved"


def test_resolve_path_and_id6(tmp_path: Path):
    """resolve(path_or_id6) resolves canonical path."""
    records_root = tmp_path / "records"
    state_root = tmp_path / "state"
    records_root.mkdir()
    state_root.mkdir()
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    _create_plan_log(
        records_root,
        "res001",
        "draft",
        path="plans/pending/20261102-test-01-res001-slug.ipd.md",
    )
    p1 = meta.resolve("res001", project_context=ctx)
    assert p1 == "plans/pending/20261102-test-01-res001-slug.ipd.md"

    p2 = meta.resolve(
        "plans/pending/20261102-test-01-res001-slug.ipd.md", project_context=ctx
    )
    assert p2 == "plans/pending/20261102-test-01-res001-slug.ipd.md"


def test_query_filters(tmp_path: Path):
    """query(...) applies typed filters for status, set_id, depends_on, latest_gate_review_of, path."""
    records_root = tmp_path / "records"
    state_root = tmp_path / "state"
    records_root.mkdir()
    state_root.mkdir()
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    # Plan 1: metastore, approved
    _create_plan_log(
        records_root,
        "qpln01",
        "approved",
        "metastore",
        1,
        path="plans/executed/qpln01.ipd.md",
    )
    # Plan 2: metastore, draft, depends on qpln01
    _create_plan_log(
        records_root,
        "qpln02",
        "draft",
        "metastore",
        2,
        depends_on="qpln01",
        path="plans/pending/qpln02.ipd.md",
    )
    # Plan 3: other, draft
    _create_plan_log(
        records_root, "qpln03", "draft", "other", 1, path="plans/pending/qpln03.ipd.md"
    )

    # Record gate review for qpln01 in its subject log and write a Section 4.1a review mirror
    meta.append(
        "qpln01",
        [
            {
                "op": "review",
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE",
                "readiness": "go",
            }
        ],
        project_context=ctx,
    )
    rev_dir = records_root / "reviews"
    rev_dir.mkdir(parents=True)
    rev_f = rev_dir / "20261102-metastore-01-qpln01-review.review.md"
    rev_f.write_text(
        meta.render_review_mirror("qpln01", "ipd") + "\n# Review\n\n## Round 1\n",
        encoding="utf-8",
    )

    # 1. status and set_id filter
    r1 = meta.query(project_context=ctx, status="approved", set_id="metastore")
    assert len(r1) == 1
    assert r1[0].id6 == "qpln01"

    # 2. depends_on filter
    r2 = meta.query(project_context=ctx, depends_on="qpln01")
    assert len(r2) == 1
    assert r2[0].id6 == "qpln02"

    # 3. path filter
    r3 = meta.query(project_context=ctx, path="plans/executed/qpln01.ipd.md")
    assert len(r3) == 1
    assert r3[0].id6 == "qpln01"

    # 4. latest_gate_review_of filter
    r4 = meta.query(project_context=ctx, latest_gate_review_of="qpln01")
    assert len(r4) == 1
    assert r4[0].id6 == "qpln01"


def test_query_incomplete_reporting(tmp_path: Path):
    """One invalid record in a 3-record fixture yields 2 rows and incomplete == [<id6>]."""
    records_root = tmp_path / "records"
    state_root = tmp_path / "state"
    records_root.mkdir()
    state_root.mkdir()
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    _create_plan_log(records_root, "ok0001", "draft")
    _create_plan_log(records_root, "ok0002", "draft")

    # Corrupt log for third record
    meta_dir = records_root / "meta"
    (meta_dir / "cor001.jsonl").write_text("invalid json line\n", encoding="utf-8")

    q = meta.query(project_context=ctx)
    assert len(q) == 2
    assert sorted([r.id6 for r in q]) == ["ok0001", "ok0002"]
    assert q.incomplete == ["cor001"]


def test_query_explain_query_plan_indexes(tmp_path: Path):
    """EXPLAIN QUERY PLAN for the four indexed queries name indexes (AC-23 (3))."""
    records_root = tmp_path / "records"
    records_root.mkdir()
    conn = sqlite3.connect(":memory:")
    meta.init_cache(conn, records_root)

    # Populate rows and run ANALYZE so query optimizer chooses indexes
    for i in range(100):
        id_str = f"id{i:04d}"
        conn.execute(
            "INSERT INTO artifacts (id6, status, set_id, order_nn, valid) VALUES (?, ?, ?, ?, 1)",
            (id_str, "approved" if i % 2 == 0 else "draft", f"set{i % 5}", i),
        )
        conn.execute(
            "INSERT INTO dependencies (dependent_id6, ordinal, target_id6) VALUES (?, 1, ?)",
            (id_str, f"id{(i + 1):04d}"),
        )
        conn.execute(
            "INSERT INTO reviews (subject_id6, seq, review_kind) VALUES (?, 1, ?)",
            (id_str, "gate" if i % 2 == 0 else "refinement"),
        )
        conn.execute(
            "INSERT INTO artifact_paths (id6, seq, path) VALUES (?, ?, ?)",
            (id_str, 1, f"path/{i}.md"),
        )
    conn.execute("ANALYZE")

    # 1. query(status=..., set_id=...)
    qp1 = conn.execute(
        """EXPLAIN QUERY PLAN
           SELECT a.id6 FROM artifacts a
           WHERE a.valid = 1 AND a.status = ? AND a.set_id = ?
           ORDER BY a.set_id, a.order_nn, a.id6""",
        ("approved", "set1"),
    ).fetchall()
    qp1_text = " ".join(r[3] for r in qp1)
    assert "USING INDEX idx_artifacts_set_order" in qp1_text

    # 2. query(depends_on=X)
    qp2 = conn.execute(
        """EXPLAIN QUERY PLAN
           SELECT a.id6 FROM artifacts a
           WHERE a.valid = 1 AND EXISTS (
               SELECT 1 FROM dependencies d WHERE d.dependent_id6 = a.id6 AND d.target_id6 = ?
           )""",
        ("id0005",),
    ).fetchall()
    qp2_text = " ".join(r[3] for r in qp2)
    assert "USING INDEX idx_dependencies_target_id6" in qp2_text

    # 3. query(latest_gate_review_of=X)
    qp3 = conn.execute(
        """EXPLAIN QUERY PLAN
           SELECT a.id6 FROM artifacts a
           WHERE a.valid = 1 AND EXISTS (
               SELECT 1 FROM reviews r WHERE r.subject_id6 = a.id6 AND r.subject_id6 = ? AND r.review_kind = 'gate'
           )""",
        ("id0005",),
    ).fetchall()
    qp3_text = " ".join(r[3] for r in qp3)
    assert (
        "USING COVERING INDEX idx_reviews_subject_kind_seq" in qp3_text
        or "USING INDEX idx_reviews_subject_kind_seq" in qp3_text
    )

    # 4. query(path=P)
    qp4 = conn.execute(
        """EXPLAIN QUERY PLAN
           SELECT a.id6 FROM artifacts a
           WHERE a.valid = 1 AND EXISTS (
               SELECT 1 FROM artifact_paths ap WHERE ap.id6 = a.id6 AND ap.path = ?
           )""",
        ("path/5.md",),
    ).fetchall()
    qp4_text = " ".join(r[3] for r in qp4)
    assert "USING INDEX idx_artifact_paths_path" in qp4_text

    conn.close()


# --------------------------------------------------------------------------------------
# E-14 & V-14: Git read_at (-k read_at)
# --------------------------------------------------------------------------------------


def _init_git_repo(repo_dir: Path) -> None:
    subprocess.run(
        ["git", "init", "-b", "main"], cwd=repo_dir, check=True, capture_output=True
    )
    subprocess.run(
        ["git", "config", "user.name", "Test User"], cwd=repo_dir, check=True
    )
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"], cwd=repo_dir, check=True
    )


def test_read_at_rename_case(tmp_path: Path):
    """read_at(id6, 'HEAD~1') returns old metadata from old path after rename commit."""
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()
    _init_git_repo(repo_dir)

    records_root = repo_dir / ".aw" / "records"
    state_root = repo_dir / ".aw" / "state"
    records_root.mkdir(parents=True)
    state_root.mkdir(parents=True)

    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    # Commit 1: Plan at old path in approved status (seq 1..4)
    log_p = _create_plan_log(
        records_root, "rn0001", "approved", path="plans/pending/rn0001.ipd.md"
    )
    old_md = records_root / "plans" / "pending" / "rn0001.ipd.md"
    old_md.parent.mkdir(parents=True, exist_ok=True)
    old_md.write_text(
        meta.render_in_file_mirror("rn0001", "ipd", "approved") + "# IPD: rn0001\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-m", "initial commit"], cwd=repo_dir, check=True)

    # Commit 2: Transition from approved to executed at new path (seq 5..6)
    ev2 = {
        "v": 1,
        "seq": 5,
        "append": 5,
        "at": "2026-11-06T12:05:00Z",
        "actor": {"tool": "test"},
        "op": "transition",
        "from": "approved",
        "to": "executed",
        "path": "plans/executed/rn0001.ipd.md",
    }
    ev2_finalize = {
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
    with open(log_p, "a", encoding="utf-8", newline="\n") as f:
        f.write(meta.encode_event(ev2))
        f.write(meta.encode_event(ev2_finalize))
    new_md = records_root / "plans" / "executed" / "rn0001.ipd.md"
    new_md.parent.mkdir(parents=True, exist_ok=True)
    old_md.unlink()
    new_md.write_text(
        meta.render_in_file_mirror("rn0001", "ipd", "executed") + "# IPD: rn0001\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-m", "rename commit"], cwd=repo_dir, check=True)

    # read_at HEAD~1
    res1 = meta.read_at("rn0001", "HEAD~1", project_context=ctx)
    assert res1.kind == "ok"
    assert res1.state is not None
    assert res1.state.status == "approved"
    assert res1.state.mirror_status == "approved"
    assert res1.state.path == "plans/pending/rn0001.ipd.md"

    # read_at HEAD
    res2 = meta.read_at("rn0001", "HEAD", project_context=ctx)
    assert res2.kind == "ok"
    assert res2.state is not None
    assert res2.state.status == "executed"
    assert res2.state.mirror_status == "executed"
    assert res2.state.path == "plans/executed/rn0001.ipd.md"


def test_read_at_invalid_revision_vs_absent_record(tmp_path: Path):
    """read_at returns distinct kinds for invalid-revision vs absent record."""
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()
    _init_git_repo(repo_dir)

    records_root = repo_dir / ".aw" / "records"
    state_root = repo_dir / ".aw" / "state"
    records_root.mkdir(parents=True)
    state_root.mkdir(parents=True)
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    _create_plan_log(records_root, "ex0001", "draft")
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-m", "commit 1"], cwd=repo_dir, check=True)

    # 1. Invalid revision
    r_inv = meta.read_at("ex0001", "nosuchrev", project_context=ctx)
    assert r_inv.kind == "invalid-revision"

    # 2. Absent record
    r_abs = meta.read_at("abs999", "HEAD", project_context=ctx)
    assert r_abs.kind == "absent"


def test_read_at_companion_backend(tmp_path: Path):
    """Companion fixture reads blobs from companion records repository."""
    companion_repo = tmp_path / "companion"
    companion_repo.mkdir()
    _init_git_repo(companion_repo)

    state_root = tmp_path / "state"
    state_root.mkdir()
    records_root = companion_repo  # root of companion repo is records root

    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    _create_plan_log(records_root, "cmp001", "approved")
    cmp_md = records_root / "plans" / "pending" / "cmp001.ipd.md"
    cmp_md.parent.mkdir(parents=True, exist_ok=True)
    cmp_md.write_text(
        meta.render_in_file_mirror("cmp001", "ipd", "approved") + "# IPD: cmp001\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "."], cwd=companion_repo, check=True)
    subprocess.run(
        ["git", "commit", "-m", "companion commit"], cwd=companion_repo, check=True
    )

    r = meta.read_at("cmp001", "HEAD", project_context=ctx)
    assert r.kind == "ok"
    assert r.state is not None
    assert r.state.id6 == "cmp001"
    assert r.state.status == "approved"
    assert r.state.mirror_status == "approved"


def test_read_at_unversioned(tmp_path: Path):
    """read_at returns unversioned kind when records_root is not in a git repo."""
    records_root = tmp_path / "not_a_git_repo" / "records"
    state_root = tmp_path / "state"
    records_root.mkdir(parents=True)
    state_root.mkdir()

    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()
    _create_plan_log(records_root, "unv001", "draft")

    r = meta.read_at("unv001", "HEAD", project_context=ctx)
    assert r.kind == "unversioned"


def test_read_at_corrupt_blob(tmp_path: Path):
    """Corrupt blob fails closed, returns corrupt kind, and leaves no rev_log_states row (AC-33)."""
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()
    _init_git_repo(repo_dir)

    records_root = repo_dir / ".aw" / "records"
    state_root = repo_dir / ".aw" / "state"
    records_root.mkdir(parents=True)
    state_root.mkdir(parents=True)
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    meta_dir = records_root / "meta"
    meta_dir.mkdir(parents=True)
    log_p = meta_dir / "crp001.jsonl"
    log_p.write_text('{"v": 1, "seq": 999, "corrupt": true}\n', encoding="utf-8")

    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-m", "corrupt commit"], cwd=repo_dir, check=True)

    r = meta.read_at("crp001", "HEAD", project_context=ctx)
    assert r.kind == "corrupt"

    # Verify no row in rev_log_states
    conn = meta.open_cache(records_root, state_root)
    cached_rows = conn.execute("SELECT * FROM rev_log_states").fetchall()
    conn.close()
    assert len(cached_rows) == 0


def test_read_at_unlogged_v2_mirror_returns_absent(tmp_path: Path):
    """Post-cutover read_at reads only meta/<id6>.jsonl and does not fall back to .md files."""
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()
    _init_git_repo(repo_dir)
    records_root = repo_dir / ".aw" / "records"
    state_root = repo_dir / ".aw" / "state"
    (records_root / "plans" / "pending").mkdir(parents=True)
    state_root.mkdir(parents=True)
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    plan = (
        records_root
        / "plans"
        / "pending"
        / "20261101-test-01-lg0001-unlogged-plan.ipd.md"
    )
    plan.write_text(
        meta.render_in_file_mirror("lg0001", "ipd", "approved") + "\n# IPD: Unlogged\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(
        ["git", "commit", "-qm", "unlogged mirror"], cwd=repo_dir, check=True
    )

    res = meta.read_at("lg0001", "HEAD", project_context=ctx)
    assert res.kind == "absent"


def test_read_and_query_accept_crlf_jsonl_log(tmp_path: Path):
    """A meta/<id6>.jsonl log with CRLF line endings loads cleanly into the cache."""
    records_root = tmp_path / "records"
    state_root = tmp_path / "state"
    records_root.mkdir()
    state_root.mkdir()
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    log_p = _create_plan_log(records_root, "cr0002", "approved")
    crlf_bytes = log_p.read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8")
    log_p.write_bytes(crlf_bytes)

    state = meta.read("cr0002", project_context=ctx)
    assert state.id6 == "cr0002"
    assert state.status == "approved"
    rows = meta.query(project_context=ctx, status="approved")
    assert [r.id6 for r in rows] == ["cr0002"]


def test_read_at_accepts_crlf_jsonl_log(tmp_path: Path):
    """artifact_meta.read_at normalizes CRLF git blobs on Windows core.autocrlf checkouts."""
    repo_dir = tmp_path / "repo_crlf"
    repo_dir.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo_dir, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"], cwd=repo_dir, check=True
    )
    subprocess.run(["git", "config", "user.name", "Test"], cwd=repo_dir, check=True)
    records_root = repo_dir / ".aw" / "records"
    state_root = repo_dir / ".aw" / "state"
    records_root.mkdir(parents=True)
    state_root.mkdir(parents=True)
    cfg = repo_dir / ".aw" / "config"
    cfg.mkdir(parents=True)
    (cfg / "project.json").write_text('{"metadata_schema": 2}\n', encoding="utf-8")
    ctx = meta.legacy_context(repo_dir)

    log_p = _create_plan_log(records_root, "cr0003", "approved")
    crlf_bytes = log_p.read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8")
    log_p.write_bytes(crlf_bytes)
    cr_md = records_root / "plans" / "pending" / "cr0003.ipd.md"
    cr_md.parent.mkdir(parents=True, exist_ok=True)
    cr_md.write_bytes(
        (meta.render_in_file_mirror("cr0003", "ipd", "approved") + "# IPD: cr0003\n")
        .replace("\n", "\r\n")
        .encode("utf-8")
    )
    subprocess.run(
        [
            "git",
            "add",
            ".aw/records/meta/cr0003.jsonl",
            ".aw/records/plans/pending/cr0003.ipd.md",
            ".aw/config/project.json",
        ],
        cwd=repo_dir,
        check=True,
    )
    subprocess.run(["git", "commit", "-qm", "crlf log"], cwd=repo_dir, check=True)

    # First read (cache miss) and second read (rev_log_states cache hit) both succeed.
    res1 = meta.read_at("cr0003", "HEAD", project_context=ctx)
    assert res1.kind == "ok", res1.error
    assert res1.state is not None and res1.state.status == "approved"
    assert res1.state.mirror_status == "approved"
    assert len(res1.history) == 4

    res2 = meta.read_at("cr0003", ":0:", project_context=ctx)
    assert res2.kind == "ok", res2.error
    assert res2.state is not None and res2.state.status == "approved"
    assert res2.state.mirror_status == "approved"
    assert len(res2.history) == 4


# --------------------------------------------------------------------------------------
# IPD 96wev-not32 / E-01: v2 rev_mirrors join, type-specific validation, and cache isolation
# --------------------------------------------------------------------------------------


def _init_v2_git_repo(
    tmp_path: Path, name: str = "repo_v2"
) -> tuple[Path, Path, Path, object]:
    repo_dir = tmp_path / name
    repo_dir.mkdir(parents=True, exist_ok=True)
    _init_git_repo(repo_dir)
    records_root = repo_dir / ".aw" / "records"
    state_root = repo_dir / ".aw" / "state"
    records_root.mkdir(parents=True, exist_ok=True)
    state_root.mkdir(parents=True, exist_ok=True)
    cfg = repo_dir / ".aw" / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "project.json").write_text('{"metadata_schema": 2}\n', encoding="utf-8")
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()
    return repo_dir, records_root, state_root, ctx


def _write_typed_log(
    records_root: Path,
    id6: str,
    art_type: str,
    stored_path: str,
    status: str | None = None,
) -> Path:
    meta_dir = records_root / "meta"
    meta_dir.mkdir(parents=True, exist_ok=True)
    log_p = meta_dir / f"{id6}.jsonl"
    fields: dict[str, object] = {"id": id6, "type": art_type}
    if status is not None:
        fields["status"] = status
    ev = {
        "v": 1,
        "seq": 1,
        "append": 1,
        "at": "2026-11-21T12:00:00Z",
        "actor": {"tool": "test"},
        "op": "create",
        "path": stored_path,
        "fields": fields,
    }
    log_p.write_bytes(meta.encode_event(ev).encode("utf-8"))
    return log_p


def _write_md_file(
    repo_dir: Path, records_root: Path, stored_path: str, content: str
) -> Path:
    if stored_path.startswith("@repo/"):
        target = repo_dir / stored_path[len("@repo/") :]
    else:
        target = records_root / stored_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return target


def test_read_at_v2_populates_rev_mirrors_and_joins_mirror_status(tmp_path: Path):
    """Cold and warm read_at hits populate rev_log_states and rev_mirrors and set mirror_status."""
    import json

    repo_dir, records_root, state_root, ctx = _init_v2_git_repo(tmp_path)
    stored_path = "plans/pending/20261121-test-01-jn0001-join.ipd.md"
    _create_plan_log(records_root, "jn0001", "approved", path=stored_path)
    _write_md_file(
        repo_dir,
        records_root,
        stored_path,
        meta.render_in_file_mirror("jn0001", "ipd", "approved") + "# IPD: Join\n",
    )
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-qm", "seed jn0001"], cwd=repo_dir, check=True)

    # Cold miss populates both rev_log_states and rev_mirrors.
    res_cold = meta.read_at("jn0001", "HEAD", project_context=ctx)
    assert res_cold.kind == "ok", res_cold.error
    assert res_cold.state is not None
    assert res_cold.state.status == "approved"
    assert res_cold.state.mirror_status == "approved"

    conn = meta.open_cache(records_root, state_root)
    try:
        log_rows = conn.execute(
            "SELECT id6, status, state_json FROM rev_log_states"
        ).fetchall()
        mirror_rows = conn.execute("SELECT id6, status FROM rev_mirrors").fetchall()
    finally:
        conn.close()
    assert len(log_rows) == 1
    assert log_rows[0][0] == "jn0001"
    assert json.loads(log_rows[0][2]).get("mirror_status") is None
    assert mirror_rows == [("jn0001", "approved")]

    # Warm hit on both rev_log_states and rev_mirrors preserves mirror_status.
    res_warm = meta.read_at("jn0001", "HEAD", project_context=ctx)
    assert res_warm.kind == "ok", res_warm.error
    assert res_warm.state is not None
    assert res_warm.state.status == "approved"
    assert res_warm.state.mirror_status == "approved"


def test_read_at_v2_shared_log_blob_divergent_mirror_status(tmp_path: Path):
    """Two revisions sharing one log_blob_sha return identical status and distinct mirror_status."""
    repo_dir, records_root, state_root, ctx = _init_v2_git_repo(tmp_path)
    stored_path = "plans/pending/20261121-test-01-dv0001-drift.ipd.md"
    _create_plan_log(records_root, "dv0001", "approved", path=stored_path)
    _write_md_file(
        repo_dir,
        records_root,
        stored_path,
        meta.render_in_file_mirror("dv0001", "ipd", "approved") + "# IPD: Drift\n",
    )
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-qm", "rev1 matching"], cwd=repo_dir, check=True)

    # Second commit edits ONLY the .md mirror (same log_blob_sha, new md_blob_sha).
    _write_md_file(
        repo_dir,
        records_root,
        stored_path,
        meta.render_in_file_mirror("dv0001", "ipd", "reviewed") + "# IPD: Drift\n",
    )
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-qm", "rev2 drifted"], cwd=repo_dir, check=True)

    r1 = meta.read_at("dv0001", "HEAD~1", project_context=ctx)
    assert r1.kind == "ok", r1.error
    assert r1.state is not None
    assert r1.state.status == "approved"
    assert r1.state.mirror_status == "approved"

    # Warm rev_log_states hit + cold rev_mirrors miss on HEAD.
    r2 = meta.read_at("dv0001", "HEAD", project_context=ctx)
    assert r2.kind == "ok", r2.error
    assert r2.state is not None
    assert r2.state.status == "approved"
    assert r2.state.mirror_status == "reviewed"

    # Re-reading HEAD~1 (both warm) still returns HEAD~1's mirror_status.
    r1_again = meta.read_at("dv0001", "HEAD~1", project_context=ctx)
    assert r1_again.kind == "ok", r1_again.error
    assert r1_again.state is not None
    assert r1_again.state.status == "approved"
    assert r1_again.state.mirror_status == "approved"

    conn = meta.open_cache(records_root, state_root)
    try:
        log_count = conn.execute("SELECT COUNT(*) FROM rev_log_states").fetchone()[0]
        mirror_statuses = sorted(
            r[0] for r in conn.execute("SELECT status FROM rev_mirrors").fetchall()
        )
    finally:
        conn.close()
    assert log_count == 1
    assert mirror_statuses == ["approved", "reviewed"]


def test_read_at_v2_type_specific_mirrors_all_supported_types(tmp_path: Path):
    """read_at validates and joins type-specific v2 mirrors across all eight SUPPORTED_TYPES."""
    repo_dir, records_root, state_root, ctx = _init_v2_git_repo(tmp_path)

    cases = [
        (
            "tp0001",
            "ipd",
            "plans/pending/20261121-demo-01-tp0001-p.ipd.md",
            "approved",
            meta.render_in_file_mirror("tp0001", "ipd", "approved") + "# IPD\n",
            "approved",
        ),
        (
            "tp0002",
            "spec",
            "specs/draft/20261121-demo-01-tp0002-s.spec.md",
            "draft",
            meta.render_in_file_mirror("tp0002", "spec", "draft") + "# Spec\n",
            "draft",
        ),
        (
            "tp0003",
            "backlog",
            "backlog/open/20261121-demo-01-tp0003-b.backlog.md",
            "open",
            meta.render_in_file_mirror("tp0003", "backlog", "open") + "# Backlog\n",
            "open",
        ),
        (
            "tp0004",
            "release",
            "releases/20261121-demo-01-tp0004-r.release.md",
            "planned",
            meta.render_in_file_mirror("tp0004", "release", "planned") + "# Release\n",
            "planned",
        ),
        (
            "tp0005",
            "research",
            "research/20261121-demo-01-tp0005-findings.md",
            None,
            meta.render_in_file_mirror("tp0005", "research", None) + "# Research\n",
            None,
        ),
        (
            "tp0006",
            "research",
            "research/20261121-demo-02-tp0006-draft.md",
            "draft",
            meta.render_in_file_mirror("tp0006", "research", "draft") + "# Research\n",
            "draft",
        ),
        (
            "tp0007",
            "prompt",
            "prompts/pending/20261121-demo-01-tp0007-ask.prompt.md",
            "pending",
            meta.render_in_file_mirror("tp0007", "prompt", "pending") + "# Prompt\n",
            "pending",
        ),
        (
            "tp0008",
            "walkthrough",
            "walkthroughs/20261121-demo-01-tp0008-walk.walkthrough.md",
            None,
            meta.render_in_file_mirror("tp0008", "walkthrough", None)
            + "# Walkthrough\n",
            None,
        ),
        (
            "tp0009",
            "roadmap",
            "@repo/ROADMAP.md",
            None,
            meta.render_in_file_mirror("tp0009", "roadmap", None) + "# Roadmap\n",
            None,
        ),
    ]
    for id6, art_type, stored_path, log_status, md_text, _expected in cases:
        _write_typed_log(records_root, id6, art_type, stored_path, status=log_status)
        _write_md_file(repo_dir, records_root, stored_path, md_text)

    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(
        ["git", "commit", "-qm", "seed all 8 types"], cwd=repo_dir, check=True
    )

    # Staged prompt comment must also resolve cleanly via resolve_mirror_at.
    p_id, p_status, p_exists = meta.resolve_mirror_at(
        ".aw/records/prompts/pending/20261121-demo-01-tp0007-ask.prompt.md",
        "HEAD",
        project_context=ctx,
    )
    assert (p_id, p_status, p_exists) == ("tp0007", "pending", True)

    for id6, art_type, _stored_path, log_status, _md_text, expected_mirror in cases:
        res = meta.read_at(id6, "HEAD", project_context=ctx)
        assert res.kind == "ok", f"{art_type} ({id6}) failed: {res.error}"
        assert res.state is not None
        assert res.state.type == art_type
        assert res.state.status == log_status
        assert res.state.mirror_status == expected_mirror

    conn = meta.open_cache(records_root, state_root)
    try:
        cached_logs = {
            r[0] for r in conn.execute("SELECT id6 FROM rev_log_states").fetchall()
        }
        cached_mirrors = {
            r[0] for r in conn.execute("SELECT id6 FROM rev_mirrors").fetchall()
        }
    finally:
        conn.close()
    expected_ids = {c[0] for c in cases}
    assert expected_ids.issubset(cached_logs)
    assert expected_ids.issubset(cached_mirrors)


def test_read_at_v2_staged_and_path_hint_after_hand_mv(tmp_path: Path):
    """read_at reads staged :0: mirrors and falls back to path_hint after a hand git mv."""
    repo_dir, records_root, _state_root, ctx = _init_v2_git_repo(tmp_path)
    old_stored = "plans/pending/20261121-demo-01-mv0001-old.ipd.md"
    new_stored = "plans/pending/20261121-demo-01-mv0001-new.ipd.md"
    _create_plan_log(records_root, "mv0001", "approved", path=old_stored)
    _write_md_file(
        repo_dir,
        records_root,
        old_stored,
        meta.render_in_file_mirror("mv0001", "ipd", "approved") + "# IPD\n",
    )
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-qm", "seed mv0001"], cwd=repo_dir, check=True)

    # Stage a mirror edit at :0: without touching the log.
    _write_md_file(
        repo_dir,
        records_root,
        old_stored,
        meta.render_in_file_mirror("mv0001", "ipd", "reviewed") + "# IPD\n",
    )
    subprocess.run(
        ["git", "add", f".aw/records/{old_stored}"], cwd=repo_dir, check=True
    )

    r_staged = meta.read_at("mv0001", ":0:", project_context=ctx)
    assert r_staged.kind == "ok", r_staged.error
    assert r_staged.state is not None
    assert r_staged.state.status == "approved"
    assert r_staged.state.mirror_status == "reviewed"

    r_head = meta.read_at("mv0001", "HEAD", project_context=ctx)
    assert r_head.kind == "ok", r_head.error
    assert r_head.state is not None
    assert r_head.state.mirror_status == "approved"

    # Hand git mv without updating meta/mv0001.jsonl: state.path is absent at HEAD,
    # so read_at without path_hint fails closed and read_at with path_hint resolves it.
    subprocess.run(
        ["git", "mv", f".aw/records/{old_stored}", f".aw/records/{new_stored}"],
        cwd=repo_dir,
        check=True,
    )
    subprocess.run(["git", "commit", "-qm", "hand mv"], cwd=repo_dir, check=True)

    r_missing = meta.read_at("mv0001", "HEAD", project_context=ctx)
    assert r_missing.kind == "corrupt"
    assert (r_missing.error or "").startswith("mirror-missing:")

    r_hint = meta.read_at(
        "mv0001", "HEAD", project_context=ctx, path_hint=f".aw/records/{new_stored}"
    )
    assert r_hint.kind == "ok", r_hint.error
    assert r_hint.state is not None
    assert r_hint.state.status == "approved"
    assert r_hint.state.mirror_status == "reviewed"


def test_read_at_v2_fail_closed_invalid_and_missing_mirrors_cache_nothing(
    tmp_path: Path,
):
    """Missing, malformed, wrong-arity, or mismatched-id mirrors fail closed with zero cache writes."""
    repo_dir, records_root, state_root, ctx = _init_v2_git_repo(tmp_path)

    # 1. Missing .md mirror
    _create_plan_log(
        records_root, "fc0001", "approved", path="plans/pending/fc0001.ipd.md"
    )
    # 2. Malformed front matter
    _create_plan_log(
        records_root, "fc0002", "approved", path="plans/pending/fc0002.ipd.md"
    )
    _write_md_file(
        repo_dir, records_root, "plans/pending/fc0002.ipd.md", "# Not front matter\n"
    )
    # 3. 1-key ipd mirror (missing status)
    _create_plan_log(
        records_root, "fc0003", "approved", path="plans/pending/fc0003.ipd.md"
    )
    _write_md_file(
        repo_dir,
        records_root,
        "plans/pending/fc0003.ipd.md",
        "---\nid: fc0003\n---\n# 1-key ipd\n",
    )
    # 4. 2-key walkthrough mirror (forbidden status key)
    _write_typed_log(
        records_root,
        "fc0004",
        "walkthrough",
        "walkthroughs/fc0004.walkthrough.md",
        status=None,
    )
    _write_md_file(
        repo_dir,
        records_root,
        "walkthroughs/fc0004.walkthrough.md",
        "---\nid: fc0004\nstatus: draft\n---\n# 2-key walkthrough\n",
    )
    # 5. Mismatched id6 mirror
    _create_plan_log(
        records_root, "fc0005", "approved", path="plans/pending/fc0005.ipd.md"
    )
    _write_md_file(
        repo_dir,
        records_root,
        "plans/pending/fc0005.ipd.md",
        meta.render_in_file_mirror("zz9999", "ipd", "approved") + "# Wrong id\n",
    )

    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(
        ["git", "commit", "-qm", "seed bad mirrors"], cwd=repo_dir, check=True
    )

    expected = [
        ("fc0001", "mirror-missing:"),
        ("fc0002", "mirror-invalid:"),
        ("fc0003", "mirror-invalid:"),
        ("fc0004", "mirror-invalid:"),
        ("fc0005", "mirror-id-mismatch:"),
    ]
    for id6, prefix in expected:
        res = meta.read_at(id6, "HEAD", project_context=ctx)
        assert res.kind == "corrupt", f"{id6} expected corrupt, got {res}"
        assert (res.error or "").startswith(
            prefix
        ), f"{id6} expected prefix {prefix!r}, got {res.error!r}"

    conn = meta.open_cache(records_root, state_root)
    try:
        assert conn.execute("SELECT COUNT(*) FROM rev_log_states").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM rev_mirrors").fetchone()[0] == 0
    finally:
        conn.close()

    # Warm rev_log_states hit followed by a broken mirror sharing the same log_blob_sha
    # must also fail closed and add zero rows to rev_mirrors for the broken blob.
    _create_plan_log(
        records_root, "fc0006", "approved", path="plans/pending/fc0006.ipd.md"
    )
    _write_md_file(
        repo_dir,
        records_root,
        "plans/pending/fc0006.ipd.md",
        meta.render_in_file_mirror("fc0006", "ipd", "approved") + "# Valid rev1\n",
    )
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-qm", "fc0006 valid"], cwd=repo_dir, check=True)
    r_ok = meta.read_at("fc0006", "HEAD", project_context=ctx)
    assert r_ok.kind == "ok", r_ok.error

    # Corrupt ONLY the mirror in a new commit (same log_blob_sha -> warm rev_log_states hit).
    _write_md_file(
        repo_dir,
        records_root,
        "plans/pending/fc0006.ipd.md",
        "---\nid: fc0006\n---\n# Broken rev2\n",
    )
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-qm", "fc0006 broken"], cwd=repo_dir, check=True)

    r_bad_warm = meta.read_at("fc0006", "HEAD", project_context=ctx)
    assert r_bad_warm.kind == "corrupt"
    assert (r_bad_warm.error or "").startswith("mirror-invalid:")

    conn = meta.open_cache(records_root, state_root)
    try:
        assert conn.execute("SELECT COUNT(*) FROM rev_mirrors").fetchone()[0] == 1
    finally:
        conn.close()


def test_resolve_mirror_at_and_read_path_at_do_not_poison_rev_mirrors(tmp_path: Path):
    """resolve_mirror_at and read_path_at do not cache invalid v2 mirrors into rev_mirrors."""
    repo_dir, records_root, state_root, ctx = _init_v2_git_repo(tmp_path)

    p1 = "plans/pending/20261121-demo-01-po0001-onekey.ipd.md"
    _create_plan_log(records_root, "po0001", "approved", path=p1)
    _write_md_file(repo_dir, records_root, p1, "---\nid: po0001\n---\n# 1-key\n")

    p2 = "plans/pending/20261121-demo-02-po0002-threekey.ipd.md"
    _create_plan_log(records_root, "po0002", "approved", path=p2)
    _write_md_file(
        repo_dir,
        records_root,
        p2,
        "---\nid: po0002\nstatus: reviewed\nextra: bad\n---\n# 3-key\n",
    )

    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(
        ["git", "commit", "-qm", "seed invalid v2 mirrors"], cwd=repo_dir, check=True
    )

    # resolve_mirror_at returns best-effort (id, status, True) without caching into rev_mirrors.
    assert meta.resolve_mirror_at(f".aw/records/{p1}", "HEAD", project_context=ctx) == (
        "po0001",
        None,
        True,
    )
    assert meta.resolve_mirror_at(f".aw/records/{p2}", "HEAD", project_context=ctx) == (
        "po0002",
        "reviewed",
        True,
    )

    # read_path_at (_mirror_id6_at_blob -> read_at) fails closed and caches nothing.
    r_path = meta.read_path_at(f".aw/records/{p1}", "HEAD", project_context=ctx)
    assert r_path.kind == "corrupt"
    assert (r_path.error or "").startswith("mirror-invalid:")

    r_read = meta.read_at("po0002", "HEAD", project_context=ctx)
    assert r_read.kind == "corrupt"
    assert (r_read.error or "").startswith("mirror-invalid:")

    conn = meta.open_cache(records_root, state_root)
    try:
        assert conn.execute("SELECT COUNT(*) FROM rev_log_states").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM rev_mirrors").fetchone()[0] == 0
    finally:
        conn.close()


def test_loader_version_bump_rebuilds_preexisting_rev_mirrors_cache(tmp_path: Path):
    """An index.db built under loader version log_v2 is rebuilt on open, purging stale rev_mirrors."""
    import hashlib
    import json

    records_root = tmp_path / "records"
    state_root = tmp_path / "state"
    records_root.mkdir()
    state_root.mkdir()

    # Build a cache and stamp it with the pre-bump loader="log_v2" schema_hash
    # plus a poisoned rev_mirrors row.
    items = []
    for t in sorted(meta.REGISTRY.keys()):
        field_items = []
        for f in sorted(meta.REGISTRY[t].keys()):
            fdef = meta.REGISTRY[t][f]
            vals = sorted(list(fdef.allowed_values)) if fdef.allowed_values else []
            field_items.append((f, fdef.value_type, fdef.ownership, vals))
        items.append((t, field_items))
    log_v2_hash = hashlib.sha256(
        json.dumps(
            {"version": meta.LAYOUT_VERSION, "loader": "log_v2", "registry": items},
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    conn = meta.open_cache(records_root, state_root)
    with conn:
        conn.execute(
            "INSERT OR REPLACE INTO meta (key, value) VALUES ('schema_hash', ?)",
            (log_v2_hash,),
        )
        conn.execute(
            "INSERT OR REPLACE INTO rev_mirrors VALUES (?, ?, ?)",
            ("deadbeef" * 5, "stale1", "poisoned"),
        )
    conn.close()

    # Re-opening with the bumped LOADER_VERSION must rebuild index.db and drop the old row.
    assert meta.LOADER_VERSION.startswith("log_v")
    assert int(meta.LOADER_VERSION.removeprefix("log_v")) >= 3
    conn2 = meta.open_cache(records_root, state_root)
    try:
        rows = conn2.execute("SELECT * FROM rev_mirrors").fetchall()
    finally:
        conn2.close()
    assert rows == []


def test_log_v4_cache_rebuilds_cleanly_to_log_v5(tmp_path: Path):
    """A log_v4-stamped cache with the old 2-column reviews PK rebuilds cleanly to log_v5."""
    import hashlib
    import json

    assert meta.LOADER_VERSION.startswith("log_v")
    assert int(meta.LOADER_VERSION.removeprefix("log_v")) >= 5
    assert len(meta.CACHE_TABLES_4_5A) == 42

    records_root = tmp_path / "records"
    state_root = tmp_path / "state"
    records_root.mkdir()
    state_root.mkdir()

    # Build a cache, stamp it as log_v4, and replace reviews with the legacy 2-column PK table.
    items = []
    for t in sorted(meta.REGISTRY.keys()):
        field_items = []
        for f in sorted(meta.REGISTRY[t].keys()):
            fdef = meta.REGISTRY[t][f]
            vals = sorted(list(fdef.allowed_values)) if fdef.allowed_values else []
            field_items.append((f, fdef.value_type, fdef.ownership, vals))
        items.append((t, field_items))
    log_v4_hash = hashlib.sha256(
        json.dumps(
            {"version": meta.LAYOUT_VERSION, "loader": "log_v4", "registry": items},
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    conn = meta.open_cache(records_root, state_root)
    with conn:
        conn.execute("DROP TABLE reviews")
        conn.execute(
            """CREATE TABLE reviews (
                subject_id6 TEXT,
                seq INTEGER,
                review_ref TEXT,
                round INTEGER,
                review_kind TEXT,
                verdict TEXT,
                legacy_verdict TEXT,
                observed_day TEXT,
                readiness TEXT,
                review_depth TEXT,
                findings_summary TEXT,
                reviewer TEXT,
                PRIMARY KEY (subject_id6, seq)
            )"""
        )
        conn.execute(
            "INSERT INTO reviews (subject_id6, seq, review_kind) VALUES ('old001', 1, 'gate')"
        )
        conn.execute(
            "INSERT OR REPLACE INTO meta (key, value) VALUES ('schema_hash', ?)",
            (log_v4_hash,),
        )
    conn.close()

    # Re-opening must automatically rebuild index.db to log_v5 with the 3-column PK and index.
    conn2 = meta.open_cache(records_root, state_root)
    try:
        stored_hash = conn2.execute(
            "SELECT value FROM meta WHERE key = 'schema_hash'"
        ).fetchone()[0]
        assert stored_hash == meta.compute_schema_hash()

        col_rows = conn2.execute("PRAGMA table_info(reviews)").fetchall()
        pk_cols = [r[1] for r in sorted(col_rows, key=lambda r: r[5]) if r[5] > 0]
        assert pk_cols == ["subject_id6", "source_path", "seq"]

        by_name = {r[1]: r for r in col_rows}
        src_col = by_name["source_path"]
        assert src_col[3] == 1  # notnull
        assert src_col[4] == "''"  # dflt_value

        idx_rows = conn2.execute("PRAGMA index_list(reviews)").fetchall()
        idx_map = {}
        for idx_row in idx_rows:
            idx_name = str(idx_row[1])
            info = conn2.execute(f'PRAGMA index_info("{idx_name}")').fetchall()
            idx_map[idx_name] = [str(c[2]) for c in sorted(info, key=lambda c: c[0])]

        assert idx_map.get("idx_reviews_source_path") == ["source_path"]
        assert idx_map.get("idx_reviews_subject_kind_seq") == [
            "subject_id6",
            "review_kind",
            "seq",
        ]
        # Legacy pre-rebuild row was dropped by rebuild.
        assert conn2.execute("SELECT COUNT(*) FROM reviews").fetchone()[0] == 0
    finally:
        conn2.close()


# --------------------------------------------------------------------------------------
# IPD 85rab-tem35 / E-02: artifact_meta.file_id6 behavioral regression tests
# --------------------------------------------------------------------------------------


def test_file_id6_invalid_utf8_raises_value_error_with_path(tmp_path: Path):
    """Non-UTF-8 bytes raise exact ValueError naming the path and decode failure detail."""
    bad_file = tmp_path / "non_utf8.md"
    bad_file.write_bytes(b"\xff\xfe\xfd invalid utf-8")

    with pytest.raises(ValueError) as exc_info:
        meta.file_id6(bad_file)

    exc = exc_info.value
    assert type(exc) is ValueError
    assert not isinstance(exc, UnicodeDecodeError)
    assert isinstance(exc.__cause__, UnicodeDecodeError)
    msg = str(exc)
    assert msg.startswith(f"cannot read record {bad_file}:")
    assert str(bad_file) in msg
    assert "utf-8" in msg.lower() or "codec" in msg.lower()
    assert str(exc.__cause__) in msg


def test_file_id6_missing_file_raises_value_error_with_path(tmp_path: Path):
    """A missing file raises exact ValueError naming the path and chained from OSError."""
    missing = tmp_path / "missing.md"

    with pytest.raises(ValueError) as exc_info:
        meta.file_id6(missing)

    exc = exc_info.value
    assert type(exc) is ValueError
    assert isinstance(exc.__cause__, OSError)
    msg = str(exc)
    assert msg.startswith(f"cannot read record {missing}:")
    assert str(missing) in msg


def test_file_id6_valid_declared_id_bypasses_non_utf8_file_read(tmp_path: Path):
    """A valid declared artifact ID returns immediately without reading a non-UTF-8 file."""
    bad_file = tmp_path / "non_utf8_declared.md"
    bad_file.write_bytes(b"\xff\xfe\xfd invalid utf-8")

    assert meta.file_id6(bad_file, declared="43bim-tox82") == "43bim-tox82"


def test_file_id6_utf8_without_mirror_id_raises_value_error(tmp_path: Path):
    """A valid UTF-8 file lacking an in-file mirror ID raises exact ValueError naming the path."""
    no_mirror = tmp_path / "no_mirror.md"
    no_mirror.write_text("# Plain markdown without front matter\n", encoding="utf-8")

    with pytest.raises(ValueError) as exc_info:
        meta.file_id6(no_mirror)

    exc = exc_info.value
    assert type(exc) is ValueError
    msg = str(exc)
    assert str(no_mirror) in msg
    assert "declares no id" in msg
