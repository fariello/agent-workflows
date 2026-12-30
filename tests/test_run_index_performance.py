"""Cache upgrade and cold/warm refresh latency tests for the SQLite run index.

Spec 54kat-nex28 (G4, R-03, R-04, AC-08), IPD 28sut-fag42.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import artifact_meta as meta
from agent_workflows import run_index
from agent_workflows import runner_shared
from tests.record_builder import RecordBuilder

pytestmark = pytest.mark.core


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(rec) + "\n" for rec in records),
        encoding="utf-8",
    )


def _historical_schema_hash(loader_version: str) -> str:
    """Compute the exact ``meta.schema_hash`` for a historical ``LOADER_VERSION``."""
    items = []
    for art_type in sorted(meta.REGISTRY.keys()):
        field_items = []
        for field_name in sorted(meta.REGISTRY[art_type].keys()):
            fdef = meta.REGISTRY[art_type][field_name]
            vals = sorted(list(fdef.allowed_values)) if fdef.allowed_values else []
            field_items.append((field_name, fdef.value_type, fdef.ownership, vals))
        items.append((art_type, field_items))
    canon = json.dumps(
        {
            "version": meta.LAYOUT_VERSION,
            "loader": loader_version,
            "registry": items,
        },
        sort_keys=True,
    ).encode("utf-8")
    return hashlib.sha256(canon).hexdigest()


def _seed_terminal_run(
    repo: Path,
    runs_root: Path,
    *,
    index: int,
    driver_id: str,
    question_schema: str,
) -> str:
    """Create one lightweight, complete terminal run spanning all nine run tables."""
    run_id = f"run-20261219T10{index:02d}00Z-{1000 + index}"
    run_dir = runs_root / run_id
    id6 = f"{10 + index:02d}bab-bob{20 + index:02d}"
    host_label = {
        "oc_runipd": "opencode",
        "agy_runipd": "agy",
        "kiro_runipd": "kiro",
    }.get(driver_id, "opencode")

    state = {
        "schema_version": 1,
        "run_id": run_id,
        "repo": str(repo),
        "created_at": f"2026-12-19T10:{index:02d}:00Z",
        "updated_at": f"2026-12-19T10:{index:02d}:45Z",
        "driver": {
            "id": driver_id,
            "path": f"/opt/drivers/{driver_id}.py",
            "sha256": f"{index:064x}",
        },
        "selectors": ["runindex"],
        "options": {"dry_run": False, "max_attempts": 1},
        "run_order": "dependency-depth",
        "driver_restarts": 0,
        "git": {"commit": "abc1234", "aw_version": "2.0.0", "dirty": False},
        "manifest": str(run_dir / "manifest.json"),
        "manifest_sha256": f"{index + 100:064x}",
        "runbook_sha256": f"{index + 200:064x}",
        "host_capabilities": {"isolate_worktree": True},
        "queue": [
            {
                "position": 1,
                "id6": id6,
                "artifact_type": "ipd",
                "action": "execute",
                "initial_status": "approved",
                "status": "executed",
                "kind": "child",
                "setid": "perfset",
                "order": index + 1,
                "needs_input": False,
                "run_state_status": "terminal",
                "attempts": [
                    {
                        "number": 1,
                        "action": "execute",
                        "worktree_lane_id": f"lane-{index:02d}",
                        "worktree_branch": f"aw/{id6}-1",
                        "worktree_base": "1111111",
                        "worktree_disposition": "created",
                        "starting_head": "1111111",
                        "ending_head": "2222222",
                        "starting_status": "approved",
                        "ending_status": "executed",
                        "model": f"{host_label}/test-model",
                        "model_source": "config",
                        "prompt_sha256": f"{index + 300:064x}",
                        "started_at": f"2026-12-19T10:{index:02d}:05Z",
                        "ended_at": f"2026-12-19T10:{index:02d}:35Z",
                        "exit_code": 0,
                        "disposition": "executed",
                        "finalized": "finalized",
                        "integrated": "fast-forward integrated",
                        "verification_status": "verified",
                        "verify_verdict_state": "verified",
                    }
                ],
            }
        ],
    }
    _write_json(run_dir / "state.json", state)
    if index < 3:
        _write_json(run_dir / "manifest.json", {"run_id": run_id, "count": 1})
    _write_jsonl(
        run_dir / "events.jsonl",
        [
            {
                "at": f"2026-12-19T10:{index:02d}:01Z",
                "event": "run-started",
                "run_id": run_id,
            },
            {
                "at": f"2026-12-19T10:{index:02d}:40Z",
                "event": "ipd-finalized",
                "id6": id6,
                "position": 1,
            },
        ],
    )
    _write_json(
        run_dir / "outcomes" / f"01-{id6}.json",
        {
            "disposition": "executed",
            "summary": f"Completed fixture run {index}.",
            "files_changed": ["docs/run-analytics.md"],
            "tests": ["pytest"],
            "commits": ["2222222"],
            "starting_head": "1111111",
            "ending_head": "2222222",
            "pushed": False,
        },
    )
    if index < 3:
        _write_json(
            run_dir / "outcomes" / f"01-{id6}-verification.json",
            {
                "verdict": "VERIFIED",
                "summary": f"Verified fixture run {index}.",
                "corrections_made": 0,
            },
        )

    qid = f"01-{id6}-a1-q1"
    if question_schema == "aw.question/v2":
        question_payload: dict[str, Any] = {
            "schema": "aw.question/v2",
            "question_id": qid,
            "artifact_id": id6,
            "oq_id": "OQ-01",
            "action": "execute",
            "created_at": f"2026-12-19T10:{index:02d}:10Z",
            "status": "answered" if index < 3 else "open",
            "gates_verdict": True,
            "fingerprint": f"fp-v2-{index}",
            "artifact_hash": f"ah-{index}",
            "subject_and_purpose": "Private question prose excluded from SQLite.",
            "options": [{"label": "A", "description": "Choice A"}],
        }
    else:
        question_payload = {
            "schema": "aw.question/v1",
            "question_id": qid,
            "artifact_id6": id6,
            "oq_id": "OQ-01",
            "action": "execute",
            "created_at": f"2026-12-19T10:{index:02d}:10Z",
            "status": "answered" if index < 3 else "open",
            "gates_verdict": False,
            "fingerprint": f"fp-v1-{index}",
            "artifact_hash": f"ah-{index}",
            "text": "Private v1 question prose excluded from SQLite.",
            "options": ["A", "B"],
        }
    _write_json(run_dir / "questions" / f"{qid}.json", question_payload)
    if index < 3:
        _write_json(
            run_dir / "answers" / f"{qid}.json",
            {
                "question_id": qid,
                "answered_at": f"2026-12-19T10:{index:02d}:15Z",
                "answer": "Private answer prose excluded from SQLite.",
            },
        )

    _write_jsonl(
        run_dir / "telemetry" / "exec.jsonl",
        [
            {
                "schema_version": 1,
                "event_kind": "start",
                "sequence": 1,
                "execution_id": f"exec-{index:02d}",
                "run_id": run_id,
                "phase": "execute",
                "position": 1,
                "attempt": 1,
                "host": host_label,
                "model": f"{host_label}/test-model",
                "wall_timestamp": f"2026-12-19T10:{index:02d}:05Z",
                "probe_error_count": 0,
                "resources": {
                    "process_cpu_seconds": 0.25,
                    "process_rss_bytes": 67108864,
                    "load_average_1m": 0.5,
                    "memory_available_bytes": 4294967296,
                },
            },
            {
                "schema_version": 1,
                "event_kind": "end",
                "sequence": 2,
                "execution_id": f"exec-{index:02d}",
                "run_id": run_id,
                "phase": "execute",
                "position": 1,
                "attempt": 1,
                "host": host_label,
                "model": f"{host_label}/test-model",
                "wall_timestamp": f"2026-12-19T10:{index:02d}:35Z",
                "duration_seconds": 30.0,
                "probe_error_count": 0,
                "resources": {
                    "process_cpu_seconds": 1.25,
                    "process_rss_bytes": 75497472,
                    "load_average_1m": 0.6,
                    "memory_available_bytes": 4294967296,
                },
            },
        ],
    )
    _write_json(
        run_dir / "collections" / f"01-{id6}-attempt-1.json",
        {
            "item_position": 1,
            "attempt": 1,
            "files_collected": 2,
            "lane_root": str(repo / ".aw" / "worktrees" / id6),
        },
    )
    prompt_path = run_dir / "prompts" / f"01-{id6}-attempt-1.md"
    prompt_path.parent.mkdir(parents=True, exist_ok=True)
    prompt_path.write_text(
        f"# Prompt for run {index}\n\nExecute item {id6}.\n",
        encoding="utf-8",
    )
    _write_jsonl(
        run_dir / "sessions" / f"01-{id6}-attempt-1.jsonl",
        [
            {
                "type": "text",
                "timestamp": 1797676200000 + index * 1000,
                "part": {"text": "AW-ITEM: E-01\nWorking on item.\n"},
            },
            {
                "type": "step_start",
                "timestamp": 1797676200100 + index * 1000,
                "part": {},
            },
            {
                "type": "step_finish",
                "timestamp": 1797676201100 + index * 1000,
                "part": {
                    "tokens": {
                        "input": 150,
                        "output": 40,
                        "cache": {"read": 80, "write": 20},
                    },
                    "cost": 0.00125,
                },
            },
        ],
    )
    return run_id


def test_loader_version_monotonic_and_historical_caches_rebuild_cleanly(
    tmp_path: Path,
) -> None:
    """Simulated log_v3, log_v7, and prior-version caches rebuild cleanly on open_cache."""
    assert meta.LOADER_VERSION.startswith("log_v")
    loader_num = int(meta.LOADER_VERSION.removeprefix("log_v"))
    assert loader_num >= 8
    assert len(meta.CACHE_TABLES_4_5A) == 44

    historical_versions = ["log_v3", "log_v7"]
    if loader_num > 8:
        prev_version = f"log_v{loader_num - 1}"
        if prev_version not in historical_versions:
            historical_versions.append(prev_version)

    for version in historical_versions:
        repo = (tmp_path / f"repo_{version}").resolve()
        (repo / ".git").mkdir(parents=True)
        (repo / ".aw" / "state").mkdir(parents=True)
        RecordBuilder(repo).plan(
            title=f"Upgrade check for {version}",
            id6="31cab-dib41",
            status="approved",
            disposition="pending",
            when="2026-12-19",
            set="upgset",
            order=1,
            slug="upgrade-check",
            history=["- 2026-12-19 approved (aw set): ok"],
            body="## Goal\n\nVerify cache rebuild preserves tracked records.\n",
        )
        records_root = (repo / ".aw" / "records").resolve()
        state_root = (repo / ".aw" / "state").resolve()
        runs_root = records_root / "runs"
        _seed_terminal_run(
            repo,
            runs_root,
            index=0,
            driver_id="oc_runipd",
            question_schema="aw.question/v2",
        )

        # Build a valid cache first so meta.records_root matches records_root exactly,
        # then downgrade schema_hash and drop the run tables (and open_questions for log_v3)
        # so rebuild is proven to trigger strictly from LOADER_VERSION mismatch.
        conn = meta.open_cache(records_root, state_root)
        meta.check_freshness(conn, records_root, repo_root=repo)
        seeded_root = conn.execute(
            "SELECT value FROM meta WHERE key = 'records_root'"
        ).fetchone()
        assert seeded_root is not None
        assert seeded_root[0] == str(records_root)
        with conn:
            for tbl in meta.RUN_INDEX_TABLES:
                conn.execute(f"DROP TABLE IF EXISTS {tbl}")
            if version == "log_v3":
                conn.execute("DROP TABLE IF EXISTS open_questions")
            conn.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES ('schema_hash', ?)",
                (_historical_schema_hash(version),),
            )
        conn.close()

        # Re-open cache and verify automatic rebuild.
        rebuilt = meta.open_cache(records_root, state_root)
        try:
            row_hash = rebuilt.execute(
                "SELECT value FROM meta WHERE key = 'schema_hash'"
            ).fetchone()
            assert row_hash is not None
            assert row_hash[0] == meta.compute_schema_hash()

            tables = {
                r[0]
                for r in rebuilt.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                ).fetchall()
            }
            assert set(meta.CACHE_TABLES_4_5A).issubset(tables)
            assert set(meta.RUN_INDEX_TABLES).issubset(tables)

            # Tracked records re-index cleanly after schema rebuild.
            meta.check_freshness(rebuilt, records_root, repo_root=repo)
            tracked = rebuilt.execute(
                "SELECT id6, status FROM artifacts WHERE id6 = '31cab-dib41'"
            ).fetchone()
            assert tracked == ("31cab-dib41", "approved")

            # Rebuilt run tables are immediately usable by refresh_run_index.
            refresh_res = meta.refresh_run_index(rebuilt, repo)
            assert refresh_res.runs_indexed == 1
            assert len(refresh_res.refreshed_runs) == 1
            assert refresh_res.incomplete_runs == ()
            for tbl in meta.RUN_INDEX_TABLES:
                cnt = rebuilt.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
                assert cnt > 0, f"{version}: expected rows in {tbl} after rebuild"
        finally:
            rebuilt.close()


def test_cold_build_vs_warm_noop_refresh_latency_and_zero_load_state(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """25-run multi-host fixture proves warm no-op skips every run without load_state."""
    repo = (tmp_path / "perf_repo").resolve()
    (repo / ".git").mkdir(parents=True)
    records_root = (repo / ".aw" / "records").resolve()
    state_root = (repo / ".aw" / "state").resolve()
    runs_root = records_root / "runs"
    records_root.mkdir(parents=True)
    state_root.mkdir(parents=True)

    drivers = ("oc_runipd", "agy_runipd", "kiro_runipd")
    run_count = 25
    for idx in range(run_count):
        _seed_terminal_run(
            repo,
            runs_root,
            index=idx,
            driver_id=drivers[idx % len(drivers)],
            question_schema="aw.question/v2" if idx % 2 == 0 else "aw.question/v1",
        )

    conn = meta.open_cache(records_root, state_root)
    try:
        t0 = time.perf_counter()
        cold = run_index.refresh_run_index(conn, repo)
        cold_seconds = time.perf_counter() - t0

        assert cold.runs_indexed == run_count
        assert len(cold.refreshed_runs) == run_count
        assert len(cold.skipped_runs) == 0
        assert len(cold.deleted_runs) == 0
        assert cold.incomplete_runs == ()

        for tbl in meta.RUN_INDEX_TABLES:
            count = conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
            assert count > 0, f"expected rows in {tbl} after cold build"

        # Spy on runner_shared.load_state to verify warm no-op does not re-parse state.json.
        orig_load_state = runner_shared.load_state
        load_state_calls = 0

        def _spy_load_state(*args: Any, **kwargs: Any) -> Any:
            nonlocal load_state_calls
            load_state_calls += 1
            return orig_load_state(*args, **kwargs)

        monkeypatch.setattr(runner_shared, "load_state", _spy_load_state)

        warm_times: list[float] = []
        for _ in range(3):
            tw0 = time.perf_counter()
            warm = run_index.refresh_run_index(conn, repo)
            warm_times.append(time.perf_counter() - tw0)

            assert warm.runs_indexed == run_count
            assert len(warm.refreshed_runs) == 0
            assert len(warm.skipped_runs) == run_count
            assert len(warm.deleted_runs) == 0
            assert warm.incomplete_runs == ()

        assert load_state_calls == 0
        assert (
            min(warm_times) < cold_seconds
        ), f"expected warm no-op ({min(warm_times):.6f}s) < cold build ({cold_seconds:.6f}s)"
    finally:
        conn.close()
