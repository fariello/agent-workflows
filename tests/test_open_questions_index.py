"""Behavioral tests for the SQLite ``open_questions`` table, legacy parser, and parity.

Covers IPD ``93gim-xeb44`` (E-01..E-05, V-01..V-05) and spec ``95cah-bic45`` R-04 / AC-03.
Drives ``artifact_meta``, ``open_questions``, and ``attention`` against real temporary
repositories without reading production source files.
"""

from __future__ import annotations

import builtins
import hashlib
import io
import json
import os
import sqlite3
import subprocess
import time
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, Dict, List, Optional
from unittest import mock

import pytest

from agent_workflows import artifact_meta as meta
from agent_workflows import attention as att
from agent_workflows import cli
from agent_workflows import open_questions as oq
from agent_workflows import question_schema as qschema

pytestmark = pytest.mark.core


_EXPECTED_OQ_COLUMNS: List[str] = [
    "artifact_id",
    "qid",
    "set_id",
    "artifact_type",
    "artifact_status",
    "format",
    "status",
    "blocking",
    "recommendation_strength",
    "created_at",
    "resolved_at",
    "resolved_by",
    "summary",
    "source_path",
    "source_seq",
]


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert proc.returncode == 0, f"git {' '.join(args)} failed:\n{proc.stderr}"
    return proc


def _init_v2_repo(tmp_path: Path, name: str = "repo") -> tuple[Path, Any]:
    """Create a minimal git-backed metadata-v2 repository and return ``(repo, ctx)``."""
    repo = (tmp_path / name).resolve()
    recs = repo / ".aw" / "records"
    for sub in (
        "meta",
        "plans/pending",
        "plans/executed",
        "specs/draft",
        "specs/approved",
        "backlog/open",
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
    _git(repo, "init", "-q")
    _git(repo, "config", "user.name", "Test Agent")
    _git(repo, "config", "user.email", "test-agent@example.invalid")
    return repo, meta.legacy_context(repo)


def _seed_artifact(
    repo: Path,
    *,
    id6: str,
    art_type: str,
    status: str,
    rel_path: str,
    body: str,
    set_id: str = "demo",
    title: str = "Sample artifact",
    order: Optional[int] = None,
) -> Path:
    records_root = repo / ".aw" / "records"
    md_path = records_root / rel_path
    md_path.parent.mkdir(parents=True, exist_ok=True)
    mirror = meta.render_in_file_mirror(id6, art_type, status)
    md_path.write_text(f"{mirror}\n{body}", encoding="utf-8")

    fields: Dict[str, Any] = {
        "id": id6,
        "type": art_type,
        "status": status,
        "title": title,
    }
    if set_id:
        fields["set"] = set_id
    if art_type == "ipd":
        fields["order"] = order if order is not None else 1
    ev = {
        "v": 1,
        "seq": 1,
        "append": 1,
        "at": "2026-12-06T12:00:00Z",
        "actor": {"tool": "test-seed"},
        "op": "create",
        "path": rel_path,
        "fields": fields,
    }
    log_path = records_root / "meta" / f"{id6}.jsonl"
    log_path.write_bytes(meta.encode_event(ev).encode("utf-8"))
    return md_path


def _sample_v2_question(
    artifact_id: str,
    *,
    qid: str = "OQ-01",
    set_id: str = "demo",
    blocking: bool = True,
    subject_and_purpose: str = "Choose the retry limit for transient storage errors on this artifact.",
    recommendation_strength: str = "strong",
) -> Dict[str, Any]:
    return {
        "schema": qschema.QUESTION_SCHEMA_V2,
        "qid": qid,
        "artifact_id": artifact_id,
        "set_id": set_id,
        "question_kind": "choice",
        "subject_and_purpose": subject_and_purpose,
        "evidence": ["Existing callers retry 3 times before failing closed."],
        "options": [
            {
                "label": "Keep 3 retries",
                "description": "Matches current callers and keeps worst-case wait short.",
            },
            {
                "label": "Raise to 5 retries",
                "description": "Tolerates longer pauses at higher tail latency.",
            },
        ],
        "recommendation": {
            "option": 1,
            "reason": "Three retries already clear transient locks without stalling runs.",
            "strength": recommendation_strength,
        },
        "uncertainty": None,
        "blocking": blocking,
        "allow_free_text": True,
        "owner": "plan author",
    }


def _age_tree(root: Path, seconds: int = 10) -> None:
    """Push mtimes past ``_RACY_MTIME_WINDOW_NS`` so warm fast paths engage deterministically."""
    old_ns = time.time_ns() - (seconds * 1_000_000_000)
    for p in root.rglob("*"):
        if p.is_file() or p.is_dir():
            os.utime(p, ns=(old_ns, old_ns))


def _attention_json_items(repo: Path) -> Dict[str, Dict[str, Any]]:
    buf = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(buf), redirect_stderr(err):
        rc = cli.main(["attention", "--dir", str(repo), "--format", "json", "--all"])
    assert rc == 0, f"aw attention failed: {err.getvalue()}"
    payload = json.loads(buf.getvalue())
    return {item["id"]: item for item in payload["items"] if item.get("id")}


# --------------------------------------------------------------------------------------
# E-01 / V-01: Schema, indexes, CACHE_TABLES_4_5A, LOADER_VERSION, and log_v3 rebuild
# --------------------------------------------------------------------------------------


def test_open_questions_table_schema_indexes_and_registry(tmp_path: Path) -> None:
    assert meta.LOADER_VERSION.startswith("log_v")
    assert int(meta.LOADER_VERSION.removeprefix("log_v")) >= 4
    assert len(meta.CACHE_TABLES_4_5A) == 44
    assert "open_questions" in meta.CACHE_TABLES_4_5A
    assert "turns" in meta.CACHE_TABLES_4_5A
    assert "turn_items" in meta.CACHE_TABLES_4_5A
    assert list(meta.CACHE_TABLES_4_5A) == sorted(meta.CACHE_TABLES_4_5A)

    records_root = tmp_path / "records"
    records_root.mkdir()
    conn = sqlite3.connect(":memory:")
    try:
        meta.init_cache(conn, records_root)
        col_rows = conn.execute("PRAGMA table_info(open_questions)").fetchall()
        cols = [r[1] for r in col_rows]
        assert cols == _EXPECTED_OQ_COLUMNS
        pk_cols = [r[1] for r in sorted(col_rows, key=lambda r: r[5]) if r[5] > 0]
        assert pk_cols == ["artifact_id", "qid"]

        idx_rows = conn.execute("PRAGMA index_list(open_questions)").fetchall()
        idx_map: Dict[str, List[str]] = {}
        for idx_row in idx_rows:
            idx_name = str(idx_row[1])
            info = conn.execute(f'PRAGMA index_info("{idx_name}")').fetchall()
            idx_map[idx_name] = [str(c[2]) for c in sorted(info, key=lambda c: c[0])]

        assert "idx_open_questions_status_blocking" in idx_map
        assert idx_map["idx_open_questions_status_blocking"] == ["status", "blocking"]
        assert "idx_open_questions_set_status" in idx_map
        assert idx_map["idx_open_questions_set_status"] == ["set_id", "status"]
        assert "idx_open_questions_artifact" in idx_map
        assert idx_map["idx_open_questions_artifact"] == ["artifact_id"]
    finally:
        conn.close()


def test_log_v3_cache_rebuilds_cleanly_to_log_v4(tmp_path: Path) -> None:
    repo, ctx = _init_v2_repo(tmp_path, "rebuild_v3")
    records_root = Path(ctx.logical_roots["records"])
    state_root = Path(ctx.logical_roots["state"])
    _seed_artifact(
        repo,
        id6="pln001",
        art_type="ipd",
        status="draft",
        rel_path="plans/pending/20261206-demo-01-pln001-rebuild.ipd.md",
        body=(
            "# IPD: Rebuild\n\n## Open questions\n\n"
            "### OQ-01: Should cache rebuild automatically?\n\n"
            "- Blocking: yes\n"
            "- Status: open\n"
            "- Owner: maintainer\n"
        ),
    )

    items = []
    for t in sorted(meta.REGISTRY.keys()):
        field_items = []
        for f in sorted(meta.REGISTRY[t].keys()):
            fdef = meta.REGISTRY[t][f]
            vals = sorted(list(fdef.allowed_values)) if fdef.allowed_values else []
            field_items.append((f, fdef.value_type, fdef.ownership, vals))
        items.append((t, field_items))
    log_v3_hash = hashlib.sha256(
        json.dumps(
            {"version": meta.LAYOUT_VERSION, "loader": "log_v3", "registry": items},
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    conn = meta.open_cache(records_root, state_root)
    with conn:
        conn.execute("DROP TABLE open_questions")
        conn.execute(
            "INSERT OR REPLACE INTO meta (key, value) VALUES ('schema_hash', ?)",
            (log_v3_hash,),
        )
    conn.close()

    rows = meta.open_question_rows(project_context=ctx)
    assert len(rows) == 1
    assert rows[0]["artifact_id"] == "pln001"
    assert rows[0]["qid"] == "OQ-01"
    assert rows[0]["format"] == "legacy"

    conn_check = sqlite3.connect(str(state_root / "index.db"))
    try:
        shash = conn_check.execute(
            "SELECT value FROM meta WHERE key = 'schema_hash'"
        ).fetchone()[0]
        assert shash == meta.compute_schema_hash()
    finally:
        conn_check.close()


# --------------------------------------------------------------------------------------
# E-02 / V-02: parse_legacy_open_questions across plan, spec, and backlog bodies
# --------------------------------------------------------------------------------------


def test_parse_legacy_open_questions_plan_spec_backlog_and_dedup() -> None:
    long_title = "A " + ("word " * 50) + "tail"
    plan_body = (
        "# IPD: Sample\n\n## Open questions\n\n"
        "### OQ-01: Choose retry count\n"
        "- Blocking: yes\n"
        "- Status: open\n"
        "- Owner: plan author\n\n"
        "### OQ-02: Defer metrics export?\n"
        "- Blocking: no\n"
        "- Status: deferred\n"
        "- Owner: ops team\n\n"
        f"### OQ-03: {long_title}\n"
        "- Blocking: no\n"
        "- Status: resolved\n"
        "- Owner: reviewer\n\n"
        "## Validation and cross-check\n"
    )
    plan_parsed = oq.parse_legacy_open_questions(plan_body)
    assert [r["qid"] for r in plan_parsed] == ["OQ-01", "OQ-02", "OQ-03"]
    assert plan_parsed[0] == {
        "qid": "OQ-01",
        "blocking": True,
        "status": "open",
        "owner": "plan author",
        "summary": "Choose retry count",
    }
    assert plan_parsed[1] == {
        "qid": "OQ-02",
        "blocking": False,
        "status": "deferred",
        "owner": "ops team",
        "summary": "Defer metrics export?",
    }
    assert plan_parsed[2]["status"] == "resolved"
    assert plan_parsed[2]["blocking"] is False
    assert len(plan_parsed[2]["summary"]) <= 160
    assert "\n" not in plan_parsed[2]["summary"]
    assert (
        sum(1 for r in plan_parsed if r["status"] in ("open", "deferred")),
        sum(1 for r in plan_parsed if r["status"] == "resolved"),
    ) == att.count_question_stats(plan_body)

    spec_body = (
        "# Spec: Sample\n\n## 10. Open questions\n\n"
        "### RQ-01: Historical resolved heading\n"
        "- Blocking: no\n\n"
        "### OQ-02: Heading marked RESOLVED inline\n"
        "- Blocking: no\n\n"
        "### OQ-03: Resolved via Blocking suffix\n"
        "- Blocking: no (resolved)\n\n"
        "### OQ-04: Resolved via Resolution line\n"
        "- Blocking: yes\n"
        "- Resolution or deferral rationale: RESOLVED 2026-12-06.\n\n"
        "### OQ-05: Still open spec question\n"
        "- Blocking: yes\n"
        "- Status: open\n"
    )
    spec_parsed = oq.parse_legacy_open_questions(spec_body)
    by_qid = {r["qid"]: r for r in spec_parsed}
    assert by_qid["RQ-01"]["status"] == "resolved"
    assert by_qid["OQ-02"]["status"] == "resolved"
    assert by_qid["OQ-03"]["status"] == "resolved"
    assert by_qid["OQ-04"]["status"] == "resolved"
    assert by_qid["OQ-05"]["status"] == "open"
    assert by_qid["OQ-05"]["blocking"] is True
    assert (
        sum(1 for r in spec_parsed if r["status"] in ("open", "deferred")),
        sum(1 for r in spec_parsed if r["status"] == "resolved"),
    ) == att.count_question_stats(spec_body)

    backlog_body = (
        "# Backlog: Sample\n\n## Open questions\n\n"
        "### OQ-01: Missing blocking field reads as blocking\n"
        "- Status: open\n\n"
        "### OQ-02: Unparseable blocking field reads as blocking\n"
        "- Blocking: maybe\n"
        "- Status: open\n\n"
        "### OQ-02: Duplicate heading deduplicates deterministically\n"
        "- Blocking: no\n"
        "- Status: resolved\n"
        "- Owner: triage\n"
    )
    backlog_parsed = oq.parse_legacy_open_questions(backlog_body)
    assert [r["qid"] for r in backlog_parsed] == ["OQ-01", "OQ-02"]
    assert backlog_parsed[0]["blocking"] is True
    assert backlog_parsed[0]["owner"] == ""
    assert backlog_parsed[1]["blocking"] is False
    assert backlog_parsed[1]["status"] == "resolved"
    assert backlog_parsed[1]["owner"] == "triage"


# --------------------------------------------------------------------------------------
# E-03 / V-03: Mixed repo sync, v2-over-legacy load order, status refresh, git mv, warm sync
# --------------------------------------------------------------------------------------


def test_mixed_repo_index_v2_and_legacy_rows_and_load_order_independence(
    tmp_path: Path,
) -> None:
    repo, ctx = _init_v2_repo(tmp_path, "mixed_repo")
    records_root = Path(ctx.logical_roots["records"])

    # 1. Plan with legacy open, deferred, resolved
    plan_leg_rel = "plans/pending/20261206-demo-01-pln001-legacy.ipd.md"
    _seed_artifact(
        repo,
        id6="pln001",
        art_type="ipd",
        status="draft",
        set_id="demo",
        rel_path=plan_leg_rel,
        body=(
            "# IPD: Legacy Plan\n\n## Open questions\n\n"
            "### OQ-01: Legacy blocking open\n- Blocking: yes\n- Status: open\n- Owner: a\n\n"
            "### OQ-02: Legacy deferred\n- Blocking: no\n- Status: deferred\n- Owner: b\n\n"
            "### OQ-03: Legacy resolved\n- Blocking: no\n- Status: resolved\n- Owner: c\n"
        ),
    )

    # 2. Spec with legacy open question
    spec_rel = "specs/draft/20261206-demo-01-spc001-spec.spec.md"
    _seed_artifact(
        repo,
        id6="spc001",
        art_type="spec",
        status="draft",
        set_id="demo",
        rel_path=spec_rel,
        body=(
            "# Spec: Sample\n\n## 10. Open questions\n\n"
            "### OQ-01: Spec open question\n- Blocking: yes\n- Status: open\n"
        ),
    )

    # 3. Backlog item with legacy open question (missing Blocking -> True)
    bkl_rel = "backlog/open/20261206-other-01-bkl001-item.backlog.md"
    _seed_artifact(
        repo,
        id6="bkl001",
        art_type="backlog",
        status="open",
        set_id="other",
        rel_path=bkl_rel,
        body=(
            "# Backlog: Sample\n\n## Open questions\n\n"
            "### OQ-01: Backlog question\n- Status: open\n"
        ),
    )

    # 4. Plan with v2 questions AND a legacy question shadowed by v2 OQ-01
    plan_v2_rel = "plans/pending/20261206-demo-02-pln002-v2shadow.ipd.md"
    _seed_artifact(
        repo,
        id6="pln002",
        art_type="ipd",
        status="draft",
        set_id="demo",
        order=2,
        rel_path=plan_v2_rel,
        body=(
            "# IPD: V2 Shadow Plan\n\n## Open questions\n\n"
            "### OQ-01: Old legacy text shadowed by v2\n"
            "- Blocking: yes\n- Status: open\n- Owner: legacy\n\n"
            "### OQ-02: Unshadowed legacy question\n"
            "- Blocking: no\n- Status: open\n- Owner: legacy\n"
        ),
    )
    oq.add_question(
        repo,
        "pln002",
        _sample_v2_question(
            "pln002",
            qid="OQ-01",
            set_id="demo",
            blocking=True,
            subject_and_purpose="Initial v2 wording before revision.",
        ),
        actor="test",
        project_context=ctx,
    )
    oq.revise_question(
        repo,
        "pln002",
        "OQ-01",
        _sample_v2_question(
            "pln002",
            qid="OQ-01",
            set_id="demo",
            blocking=True,
            subject_and_purpose="Revised v2 wording\nwith multiline text collapsed to one line.",
            recommendation_strength="very strong",
        ),
        actor="test",
        project_context=ctx,
    )
    oq.resolve_question(
        repo,
        "pln002",
        "OQ-01",
        answer="Keep 3 retries",
        reason="",
        resolved_by="user",
        resolution_source="cli",
        actor="test",
        project_context=ctx,
    )
    oq.add_question(
        repo,
        "pln002",
        _sample_v2_question(
            "pln002",
            qid="OQ-03",
            set_id="demo",
            blocking=False,
            subject_and_purpose="Defer non-blocking v2 follow-up question.",
            recommendation_strength="weak",
        ),
        actor="test",
        project_context=ctx,
    )
    oq.defer_question(
        repo,
        "pln002",
        "OQ-03",
        trigger="Revisit after release 1.0 ships.",
        actor="test",
        project_context=ctx,
    )

    # Verify State.open_questions remains prose-free while projection_data emits summary
    log_lines = (
        (records_root / "meta" / "pln002.jsonl")
        .read_text(encoding="utf-8")
        .splitlines(keepends=True)
    )
    st_rep, _, _, proj_rep = meta.replay(
        "pln002", "ipd", log_lines, records_root=records_root
    )
    assert "summary" not in st_rep.open_questions["OQ-01"]
    assert "subject_and_purpose" not in st_rep.open_questions["OQ-01"]
    proj_by_qid = {r["qid"]: r for r in proj_rep["open_questions"]}
    assert (
        proj_by_qid["OQ-01"]["summary"]
        == "Revised v2 wording with multiline text collapsed to one line."
    )
    assert proj_by_qid["OQ-01"]["source_seq"] == 3  # seq 3 is oq_revise

    # Verify rows across the mixed repository via open_question_rows
    all_rows = meta.open_question_rows(project_context=ctx)
    by_key = {(r["artifact_id"], r["qid"]): r for r in all_rows}
    assert set(by_key.keys()) == {
        ("pln001", "OQ-01"),
        ("pln001", "OQ-02"),
        ("pln001", "OQ-03"),
        ("spc001", "OQ-01"),
        ("bkl001", "OQ-01"),
        ("pln002", "OQ-01"),
        ("pln002", "OQ-02"),
        ("pln002", "OQ-03"),
    }
    assert set(all_rows[0].keys()) == set(_EXPECTED_OQ_COLUMNS)

    # Check repo-relative POSIX source_path for both formats
    assert by_key[("pln001", "OQ-01")]["source_path"] == f".aw/records/{plan_leg_rel}"
    assert by_key[("pln001", "OQ-01")]["format"] == "legacy"
    assert by_key[("pln001", "OQ-01")]["source_seq"] is None
    assert by_key[("spc001", "OQ-01")]["source_path"] == f".aw/records/{spec_rel}"
    assert by_key[("spc001", "OQ-01")]["artifact_type"] == "spec"
    assert by_key[("bkl001", "OQ-01")]["source_path"] == f".aw/records/{bkl_rel}"
    assert by_key[("bkl001", "OQ-01")]["artifact_type"] == "backlog"
    assert by_key[("bkl001", "OQ-01")]["blocking"] is True

    # Shadowed OQ-01 on pln002 must be v2/resolved; OQ-02 remains legacy/open; OQ-03 is v2/deferred
    r_shadow = by_key[("pln002", "OQ-01")]
    assert r_shadow["format"] == "v2"
    assert r_shadow["status"] == "resolved"
    assert r_shadow["resolved_by"] == "user"
    assert r_shadow["resolved_at"] is not None
    assert r_shadow["recommendation_strength"] == "very strong"
    assert r_shadow["source_path"] == ".aw/records/meta/pln002.jsonl"
    assert r_shadow["source_seq"] == 3
    assert by_key[("pln002", "OQ-02")]["format"] == "legacy"
    assert by_key[("pln002", "OQ-02")]["status"] == "open"
    assert by_key[("pln002", "OQ-03")]["format"] == "v2"
    assert by_key[("pln002", "OQ-03")]["status"] == "deferred"

    # Explicit load-order independence: .md before .jsonl vs .jsonl before .md
    sources_md_first = [
        {"path": plan_v2_rel, "role": "artifact", "id6": "pln002", "type": "ipd"},
        {"path": "meta/pln002.jsonl", "role": "log", "id6": "pln002", "type": "ipd"},
    ]
    sources_log_first = list(reversed(sources_md_first))

    snapshots = []
    for order_list in (sources_md_first, sources_log_first):
        mem_conn = sqlite3.connect(":memory:")
        try:
            meta.init_cache(mem_conn, records_root)
            meta._load_sources(mem_conn, order_list, records_root, repo_root=repo)
            oq_snap = mem_conn.execute(
                """SELECT artifact_id, qid, set_id, artifact_type, artifact_status,
                          format, status, blocking, recommendation_strength,
                          summary, source_path, source_seq
                   FROM open_questions ORDER BY artifact_id, qid"""
            ).fetchall()
            bm_snap = mem_conn.execute(
                "SELECT id6, oqs, rqs FROM body_metrics ORDER BY id6"
            ).fetchall()
            snapshots.append((oq_snap, bm_snap))
        finally:
            mem_conn.close()

    assert snapshots[0] == snapshots[1]
    assert snapshots[0][1] == [
        ("pln002", 2, 1)
    ]  # OQ-02 (open) + OQ-03 (deferred) = 2; OQ-01 (resolved) = 1


def test_status_and_set_refresh_without_rereading_markdown(tmp_path: Path) -> None:
    repo, ctx = _init_v2_repo(tmp_path, "refresh_repo")
    records_root = Path(ctx.logical_roots["records"])
    state_root = Path(ctx.logical_roots["state"])
    plan_rel = "plans/pending/20261206-oldset-01-pln010-refresh.ipd.md"
    plan_abs = _seed_artifact(
        repo,
        id6="pln010",
        art_type="ipd",
        status="draft",
        set_id="oldset",
        rel_path=plan_rel,
        body=(
            "# IPD: Refresh\n\n## Open questions\n\n"
            "### OQ-01: Legacy entry\n- Blocking: no\n- Status: open\n- Owner: a\n"
        ),
    )
    oq.add_question(
        repo,
        "pln010",
        _sample_v2_question("pln010", qid="OQ-02", set_id="oldset", blocking=False),
        actor="test",
        project_context=ctx,
    )

    # Warm the cache and age timestamps
    rows_before = meta.open_question_rows(artifact_id="pln010", project_context=ctx)
    assert len(rows_before) == 2
    assert {r["format"] for r in rows_before} == {"legacy", "v2"}
    assert all(r["artifact_status"] == "draft" for r in rows_before)
    assert all(r["set_id"] == "oldset" for r in rows_before)
    _age_tree(records_root)

    # Append a status transition + set change directly to the log without touching .md
    log_path = records_root / "meta" / "pln010.jsonl"
    existing_lines = log_path.read_text(encoding="utf-8").splitlines()
    next_seq = len(existing_lines) + 1
    ev_trans = {
        "v": 1,
        "seq": next_seq,
        "append": next_seq,
        "at": "2026-12-06T12:10:00Z",
        "actor": {"tool": "test"},
        "op": "transition",
        "from": "draft",
        "to": "to-review",
    }
    ev_set = {
        "v": 1,
        "seq": next_seq + 1,
        "append": next_seq,
        "at": "2026-12-06T12:10:00Z",
        "actor": {"tool": "test"},
        "op": "set",
        "fields": {"set": "newset"},
    }
    with open(log_path, "a", encoding="utf-8") as fh:
        fh.write(meta.encode_event(ev_trans))
        fh.write(meta.encode_event(ev_set))

    # Sync while monitoring builtins.open to prove the untouched .md is NOT opened
    opened_md: List[str] = []
    real_open = builtins.open

    def _spy_open(file: Any, *args: Any, **kwargs: Any) -> Any:
        if str(file).endswith("pln010-refresh.ipd.md"):
            opened_md.append(str(file))
        return real_open(file, *args, **kwargs)

    with mock.patch("builtins.open", side_effect=_spy_open):
        rows_after = meta.open_question_rows(artifact_id="pln010", project_context=ctx)

    assert opened_md == []
    assert len(rows_after) == 2
    assert {r["format"] for r in rows_after} == {"legacy", "v2"}
    assert all(r["artifact_status"] == "to-review" for r in rows_after)
    assert all(r["set_id"] == "newset" for r in rows_after)
    assert plan_abs.exists()
    assert (state_root / "index.db").exists()

    # Also verify aw ipd set refreshes artifact_status on both row formats
    buf = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(buf), redirect_stderr(err):
        rc = cli.main(
            [
                "ipd",
                "set",
                "draft",
                "pln010",
                "--dir",
                str(repo),
                "--no-commit",
                "--yes",
                "--message",
                "return to draft for refresh test",
            ]
        )
    assert rc == 0, f"aw ipd set failed: {err.getvalue()}"
    rows_cli = meta.open_question_rows(artifact_id="pln010", project_context=ctx)
    assert len(rows_cli) == 2
    assert all(r["artifact_status"] == "draft" for r in rows_cli)


def test_git_mv_and_removal_cleanup_preserve_moved_rows(tmp_path: Path) -> None:
    repo, ctx = _init_v2_repo(tmp_path, "move_repo")
    records_root = Path(ctx.logical_roots["records"])
    old_rel = "plans/pending/20261206-demo-01-pln020-old.ipd.md"
    new_rel = "plans/pending/20261206-demo-01-pln020-moved.ipd.md"
    old_abs = _seed_artifact(
        repo,
        id6="pln020",
        art_type="ipd",
        status="draft",
        set_id="demo",
        rel_path=old_rel,
        body=(
            "# IPD: Moveable\n\n## Open questions\n\n"
            "### OQ-01: Legacy stays across move\n- Blocking: yes\n- Status: open\n- Owner: a\n"
        ),
    )
    oq.add_question(
        repo,
        "pln020",
        _sample_v2_question("pln020", qid="OQ-02", set_id="demo", blocking=False),
        actor="test",
        project_context=ctx,
    )
    _git(repo, "add", ".aw/records", ".aw/config")
    _git(repo, "commit", "-q", "-m", "seed moveable plan")

    initial = meta.open_question_rows(artifact_id="pln020", project_context=ctx)
    assert len(initial) == 2

    # Simulate git mv: move file on disk so check_freshness loads new path and removes old path
    new_abs = records_root / new_rel
    _git(repo, "mv", f".aw/records/{old_rel}", f".aw/records/{new_rel}")
    assert not old_abs.exists()
    assert new_abs.exists()

    after_move = meta.open_question_rows(artifact_id="pln020", project_context=ctx)
    by_qid = {r["qid"]: r for r in after_move}
    assert set(by_qid.keys()) == {"OQ-01", "OQ-02"}
    assert by_qid["OQ-01"]["format"] == "legacy"
    assert by_qid["OQ-01"]["source_path"] == f".aw/records/{new_rel}"
    assert by_qid["OQ-02"]["format"] == "v2"

    # Removing the .md deletes only legacy rows; v2 rows remain intact
    new_abs.unlink()
    after_md_del = meta.open_question_rows(artifact_id="pln020", project_context=ctx)
    assert [r["qid"] for r in after_md_del] == ["OQ-02"]
    assert after_md_del[0]["format"] == "v2"

    # Removing the .jsonl log when no .md remains deletes all remaining rows
    (records_root / "meta" / "pln020.jsonl").unlink()
    assert meta.open_question_rows(artifact_id="pln020", project_context=ctx) == []


def test_warm_sync_opens_zero_source_files_and_adds_no_extra_walks(
    tmp_path: Path,
) -> None:
    repo, ctx = _init_v2_repo(tmp_path, "warm_sync_repo")
    records_root = Path(ctx.logical_roots["records"])
    _seed_artifact(
        repo,
        id6="pln030",
        art_type="ipd",
        status="draft",
        set_id="demo",
        rel_path="plans/pending/20261206-demo-01-pln030-warm.ipd.md",
        body=(
            "# IPD: Warm\n\n## Open questions\n\n"
            "### OQ-01: Legacy warm question\n- Blocking: yes\n- Status: open\n- Owner: a\n"
        ),
    )
    oq.add_question(
        repo,
        "pln030",
        _sample_v2_question("pln030", qid="OQ-02", set_id="demo", blocking=False),
        actor="test",
        project_context=ctx,
    )
    _age_tree(records_root)

    # First sync populates index.db
    first_rows = meta.open_question_rows(project_context=ctx)
    assert len(first_rows) == 2

    # Measure expected directory count under records_root (only records_root tree is walked)
    expected_dirs = 1 + sum(1 for p in records_root.rglob("*") if p.is_dir())

    # Second sync on unchanged tree: count builtins.open, os.scandir, os.stat
    opened_sources: List[str] = []
    scandir_paths: List[str] = []
    stat_count = 0

    real_open = builtins.open
    real_scandir = os.scandir
    real_stat = os.stat

    def _counting_open(file: Any, *args: Any, **kwargs: Any) -> Any:
        s = str(file)
        if s.endswith(".jsonl") or s.endswith(".md"):
            opened_sources.append(s)
        return real_open(file, *args, **kwargs)

    def _counting_scandir(path: Any = ".", *args: Any, **kwargs: Any) -> Any:
        scandir_paths.append(str(path))
        return real_scandir(path, *args, **kwargs)

    def _counting_stat(path: Any, *args: Any, **kwargs: Any) -> Any:
        nonlocal stat_count
        stat_count += 1
        return real_stat(path, *args, **kwargs)

    with (
        mock.patch("builtins.open", side_effect=_counting_open),
        mock.patch("os.scandir", side_effect=_counting_scandir),
        mock.patch("os.stat", side_effect=_counting_stat),
    ):
        second_rows = meta.open_question_rows(project_context=ctx)

    assert second_rows == first_rows
    assert (
        opened_sources == []
    ), f"unexpected source opens on warm sync: {opened_sources}"
    # Each tracked directory is scanned at most once (no extra walk for open_questions)
    assert len(scandir_paths) <= expected_dirs
    assert len(scandir_paths) == len(set(scandir_paths))
    assert stat_count >= 0


# --------------------------------------------------------------------------------------
# E-04 / V-04: body_metrics & aw attention parity (warm & cold) + open_question_rows filters
# --------------------------------------------------------------------------------------


def test_body_metrics_attention_parity_and_open_question_rows_filters(
    tmp_path: Path,
) -> None:
    repo, ctx = _init_v2_repo(tmp_path, "parity_repo")
    state_root = Path(ctx.logical_roots["state"])

    plan_rel = "plans/pending/20261206-alpha-01-pln040-parity.ipd.md"
    plan_abs = _seed_artifact(
        repo,
        id6="pln040",
        art_type="ipd",
        status="draft",
        set_id="alpha",
        rel_path=plan_rel,
        body=(
            "# IPD: Parity Plan\n\n## Open questions\n\n"
            "### OQ-01: Shadowed legacy open\n- Blocking: yes\n- Status: open\n- Owner: a\n\n"
            "### OQ-02: Unshadowed legacy deferred\n- Blocking: no\n- Status: deferred\n- Owner: b\n"
        ),
    )
    spec_rel = "specs/draft/20261206-beta-01-spc040-parity.spec.md"
    _seed_artifact(
        repo,
        id6="spc040",
        art_type="spec",
        status="draft",
        set_id="beta",
        rel_path=spec_rel,
        body=(
            "# Spec: Parity Spec\n\n## Open questions\n\n"
            "### OQ-01: Legacy blocking open on spec\n- Blocking: yes\n- Status: open\n"
        ),
    )

    # Add v2 OQ-01 shadowing legacy OQ-01 and resolve it, plus add v2 OQ-03 open non-blocking
    oq.add_question(
        repo,
        "pln040",
        _sample_v2_question("pln040", qid="OQ-01", set_id="alpha", blocking=True),
        actor="test",
        project_context=ctx,
    )
    oq.resolve_question(
        repo,
        "pln040",
        "OQ-01",
        answer="Keep 3 retries",
        resolved_by="user",
        resolution_source="cli",
        actor="test",
        project_context=ctx,
    )
    oq.add_question(
        repo,
        "pln040",
        _sample_v2_question("pln040", qid="OQ-03", set_id="alpha", blocking=False),
        actor="test",
        project_context=ctx,
    )

    # Expect pln040: OQ-01 (v2 resolved), OQ-02 (legacy deferred -> oqs), OQ-03 (v2 open -> oqs)
    # => oqs = 2, rqs = 1 (zero double-counting on OQ-01!)
    bm = meta.body_metrics_batch(id6s=["pln040", "spc040"], project_context=ctx)
    assert (bm["pln040"].oqs, bm["pln040"].rqs) == (2, 1)
    assert (bm["spc040"].oqs, bm["spc040"].rqs) == (1, 0)

    # Test open_question_counts API directly
    assert meta.open_question_counts([], project_context=ctx) == {}
    v2_counts = meta.open_question_counts(["pln040", "spc040"], project_context=ctx)
    assert v2_counts == {"pln040": {"OQ-01": "resolved", "OQ-03": "open"}}

    # Test open_question_rows filters
    assert len(meta.open_question_rows(project_context=ctx)) == 4
    assert (
        len(meta.open_question_rows(status="all", fmt="all", project_context=ctx)) == 4
    )
    assert [
        (r["artifact_id"], r["qid"])
        for r in meta.open_question_rows(status="open", project_context=ctx)
    ] == [("pln040", "OQ-03"), ("spc040", "OQ-01")]
    assert [
        (r["artifact_id"], r["qid"])
        for r in meta.open_question_rows(status="deferred", project_context=ctx)
    ] == [("pln040", "OQ-02")]
    assert [
        (r["artifact_id"], r["qid"])
        for r in meta.open_question_rows(status="resolved", project_context=ctx)
    ] == [("pln040", "OQ-01")]
    assert [
        (r["artifact_id"], r["qid"])
        for r in meta.open_question_rows(blocking=True, project_context=ctx)
    ] == [("pln040", "OQ-01"), ("spc040", "OQ-01")]
    assert [
        (r["artifact_id"], r["qid"])
        for r in meta.open_question_rows(blocking=False, project_context=ctx)
    ] == [("pln040", "OQ-02"), ("pln040", "OQ-03")]
    assert [
        (r["artifact_id"], r["qid"])
        for r in meta.open_question_rows(set_id="beta", project_context=ctx)
    ] == [("spc040", "OQ-01")]
    assert [
        (r["artifact_id"], r["qid"])
        for r in meta.open_question_rows(
            artifact_id="pln040", fmt="v2", project_context=ctx
        )
    ] == [("pln040", "OQ-01"), ("pln040", "OQ-03")]
    assert [
        (r["artifact_id"], r["qid"])
        for r in meta.open_question_rows(
            artifact_id="pln040", fmt="legacy", project_context=ctx
        )
    ] == [("pln040", "OQ-02")]

    # Warm-cache aw attention --format json parity
    warm_items = _attention_json_items(repo)
    assert (warm_items["pln040"]["oqs"], warm_items["pln040"]["rqs"]) == (2, 1)
    assert (warm_items["spc040"]["oqs"], warm_items["spc040"]["rqs"]) == (1, 0)

    # Cold-cache aw attention --format json parity after deleting .aw/state/index.db
    db_path = state_root / "index.db"
    assert db_path.exists()
    db_path.unlink()
    cold_items = _attention_json_items(repo)
    assert (cold_items["pln040"]["oqs"], cold_items["pln040"]["rqs"]) == (2, 1)
    assert (cold_items["spc040"]["oqs"], cold_items["spc040"]["rqs"]) == (1, 0)

    # Edit .md to add a new unshadowed legacy question -> body_metrics reconciles with v2 intact
    plan_abs.write_text(
        plan_abs.read_text(encoding="utf-8")
        + "\n### OQ-04: Newly added legacy open\n- Blocking: yes\n- Status: open\n- Owner: d\n",
        encoding="utf-8",
    )
    bm_after_md = meta.body_metrics_batch(id6s=["pln040"], project_context=ctx)
    assert (bm_after_md["pln040"].oqs, bm_after_md["pln040"].rqs) == (3, 1)
    assert len(meta.open_question_rows(artifact_id="pln040", project_context=ctx)) == 4
