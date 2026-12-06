"""Behavioral tests for tools/migrations/normalize_setids.py."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from tools.migrations import convert_id6_to_id10 as conv
from tools.migrations import normalize_setids as norm


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout


def _init_v2_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test User")

    (repo / ".aw" / "config").mkdir(parents=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "preset": "private-target",
                "role": "target",
                "delivery_mode": "tracked",
                "records_backend": "repository",
                "metadata_schema": 2,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    rec = repo / ".aw" / "records"
    for d in (
        rec / "meta",
        rec / "plans" / "executed",
        rec / "reviews",
        rec / "backlog" / "done",
        rec / "research",
    ):
        d.mkdir(parents=True, exist_ok=True)

    # 1. Self-SetID plan (set == id6 == "ab12cd") + bound review + done backlog citing graduated_to: ["ab12cd"]
    plan_rel = "plans/executed/20261101-ab12cd-01-ab12cd-auth-timeout-fix.ipd.md"
    (rec / plan_rel).write_text(
        "---\nid: ab12cd\nstatus: executed\n---\n\n# Auth Timeout Fix\n",
        encoding="utf-8",
    )
    (rec / "meta" / "ab12cd.jsonl").write_text(
        json.dumps(
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-11-01T00:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": plan_rel,
                "fields": {
                    "id": "ab12cd",
                    "type": "ipd",
                    "status": "executed",
                    "set": "ab12cd",
                    "order": 1,
                    "title": "Auth Timeout Fix",
                    "priority": "medium",
                    "work_kind": "bug",
                    "scope_paths": [f".aw/records/{plan_rel}"],
                },
            }
        )
        + "\n",
        encoding="utf-8",
    )
    from tests.record_builder import RecordBuilder

    RecordBuilder(repo).review(
        subject="ab12cd",
        when="2026-11-01",
        set="ab12cd",
        order=1,
        slug="auth-timeout-fix",
        verdict="APPROVE",
        rounds=[{"number": 1}],
    )

    bl_rel = "backlog/done/20261101-ab12cd-01-ef34gh-fix-auth-timeout.backlog.md"
    (rec / bl_rel).write_text(
        f"---\nid: ef34gh\nstatus: done\n---\n\n# Fix auth timeout\n\nSee `{Path(plan_rel).name}`.\n",
        encoding="utf-8",
    )
    (rec / "meta" / "ef34gh.jsonl").write_text(
        json.dumps(
            {
                "v": 1,
                "seq": 0,
                "append": 0,
                "at": "2026-11-01T00:00:00Z",
                "actor": {"tool": "test"},
                "op": "checkpoint",
                "path": bl_rel,
                "fields": {
                    "id": "ef34gh",
                    "type": "backlog",
                    "status": "done",
                    "set": "ab12cd",
                    "title": "Fix auth timeout",
                    "priority": "medium",
                    "work_kind": "bug",
                    "graduated_to": ["ab12cd"],
                    "close_evidence": f".aw/records/{plan_rel}",
                },
            }
        )
        + "\n",
        encoding="utf-8",
    )

    # 2. Oversized (>14-char) SetID on a research doc with companion .data dir
    res_rel = "research/20261102-very-long-oversized-setid-name-01-jk56lm-cache-bench.findings.md"
    (rec / res_rel).write_text(
        "---\nid: jk56lm\nstatus: active\n---\n\n# Cache Bench\n",
        encoding="utf-8",
    )
    data_dir = (
        rec
        / "research"
        / "20261102-very-long-oversized-setid-name-01-jk56lm-cache-bench.data"
    )
    data_dir.mkdir()
    (data_dir / "metrics.csv").write_text("k,v\n1,2\n", encoding="utf-8")
    (rec / "meta" / "jk56lm.jsonl").write_text(
        json.dumps(
            {
                "v": 1,
                "seq": 0,
                "append": 0,
                "at": "2026-11-02T00:00:00Z",
                "actor": {"tool": "test"},
                "op": "checkpoint",
                "path": res_rel,
                "fields": {
                    "id": "jk56lm",
                    "type": "research",
                    "status": "active",
                    "set": "very-long-oversized-setid-name",
                    "order": 1,
                    "title": "Cache Bench",
                    "research_kind": "findings",
                    "created_day": "2026-11-02",
                    "filename_date": "2026-11-02",
                },
            }
        )
        + "\n",
        encoding="utf-8",
    )

    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "initial v2 repo")
    return repo


def test_normalize_setids_then_convert_id10_clean_end_to_end(tmp_path: Path) -> None:
    """Normalizing id6 and >14-char SetIDs before id6->id10 yields 0 drift and 0 self-SetIDs."""
    repo = _init_v2_repo(tmp_path)
    set_map_out = tmp_path / "set-map.json"

    rc = norm.run_normalization(
        repo,
        apply=True,
        include_over14=True,
        use_llm=False,
        map_out=set_map_out,
    )
    assert rc == 0
    set_map = json.loads(set_map_out.read_text(encoding="utf-8"))
    assert "ab12cd" in set_map
    assert "very-long-oversized-setid-name" in set_map
    new_auth_set = set_map["ab12cd"]
    new_bench_set = set_map["very-long-oversized-setid-name"]
    assert new_auth_set != "ab12cd"
    assert len(new_auth_set) <= 14
    assert len(new_bench_set) <= 14

    # Companion .data dir was renamed to match new SetID.
    assert (
        repo
        / ".aw/records/research"
        / f"20261102-{new_bench_set}-01-jk56lm-cache-bench.data"
        / "metrics.csv"
    ).is_file()

    # Commit SetID normalization, then run convert_id6_to_id10.
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "normalize setids")

    id_map_out = tmp_path / "id-map.json"
    rc2 = conv.run_conversion(repo, apply=True, map_out=id_map_out, seed=42)
    assert rc2 == 0
    id_map = json.loads(id_map_out.read_text(encoding="utf-8"))
    assert set(id_map.keys()) == {"ab12cd", "ef34gh", "jk56lm"}

    # Verify every meta log has id10, clean <=14-char mnemonic SetID, and updated graduated_to.
    meta_dir = repo / ".aw" / "records" / "meta"
    for aid_old, aid_new in id_map.items():
        mp = meta_dir / f"{aid_new}.jsonl"
        assert mp.is_file()
        ev0 = json.loads(mp.read_text(encoding="utf-8").splitlines()[0])
        sid = ev0["fields"]["set"]
        assert sid != aid_new
        assert sid != aid_old
        assert len(sid) <= 14
        if aid_old == "ef34gh":
            assert ev0["fields"]["graduated_to"] == [new_auth_set]
            expected_plan_name = (
                f"20261101-{new_auth_set}-01-{id_map['ab12cd']}-auth-timeout-fix.ipd.md"
            )
            assert ev0["fields"]["close_evidence"] == (
                f".aw/records/plans/executed/{expected_plan_name}"
            )

    # Verify aw index rebuild and aw check meta pass with zero drift.
    idx = subprocess.run(
        [sys.executable, "-m", "agent_workflows", "index", "rebuild"],
        cwd=str(repo),
        capture_output=True,
        text=True,
    )
    assert idx.returncode == 0, idx.stdout + idx.stderr

    cm = subprocess.run(
        [sys.executable, "-m", "agent_workflows", "check", "meta"],
        cwd=str(repo),
        capture_output=True,
        text=True,
    )
    assert cm.returncode == 0, cm.stdout + cm.stderr
