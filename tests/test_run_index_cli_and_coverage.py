"""Behavioral tests for run-index query API, unknown-coverage disclosure, and CLI wiring.

Spec 54kat-nex28 (G5, R-06, R-10, AC-02, AC-04), IPD 57faf-dun31.
"""

from __future__ import annotations

import io
import json
import sqlite3
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from agent_workflows import agent_schema, artifact_meta, cli, run_index
from tests.record_builder import RecordBuilder


def _run_cli(repo: Path, argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with patch("sys.stdout", out), patch("sys.stderr", err):
        rc = cli.main(argv + ["--dir", str(repo)])
    return rc, out.getvalue(), err.getvalue()


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(r) + "\n" for r in rows),
        encoding="utf-8",
    )


def _init_git_repo(tmp_path: Path, *, name: str = "repo") -> Path:
    repo = (tmp_path / name).resolve()
    repo.mkdir(parents=True)
    (repo / ".git").mkdir()
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/records/runs/\n", encoding="utf-8"
    )
    RecordBuilder(repo).plan(
        title="Alpha plan",
        id6="11bab-bob22",
        status="approved",
        disposition="pending",
        when="2026-12-19",
        set="covset",
        order=1,
        slug="alpha-plan",
        history=["- 2026-12-19 approved (aw set): ok"],
        body="## Goal\n\nAlpha goal.\n",
    )
    RecordBuilder(repo).plan(
        title="Beta plan",
        id6="22cac-dod33",
        status="to-review",
        disposition="pending",
        when="2026-12-19",
        set="covset",
        order=2,
        slug="beta-plan",
        history=["- 2026-12-19 to-review (aw set): ok"],
        body="## Goal\n\nBeta goal.\n",
    )
    return repo


def _create_full_run(
    repo: Path,
    run_id: str,
    *,
    id6: str = "11bab-bob22",
    duplicate_positions: bool = False,
    attempts_count: int = 1,
) -> Path:
    runs_root = repo / ".aw" / "records" / "runs"
    run_dir = runs_root / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    attempts = [
        {
            "number": att_no,
            "action": "execute",
            "worktree_lane_id": f"lane-{id6}-{att_no}",
            "worktree_branch": f"aw/{id6}-{att_no}",
            "worktree_base": "1111111",
            "worktree_disposition": "created",
            "starting_head": "1111111",
            "ending_head": "2222222",
            "starting_status": "approved",
            "ending_status": "executed",
            "model": "test-model",
            "model_source": "config",
            "prompt_sha256": "aa" * 32,
            "started_at": f"2026-12-19T10:0{att_no}:00Z",
            "ended_at": f"2026-12-19T10:0{att_no}:30Z",
            "exit_code": 0,
            "disposition": "executed",
            "finalized": "finalized",
            "integrated": "fast-forward integrated",
            "verification_status": "verified",
            "verify_verdict_state": "verified",
        }
        for att_no in range(1, attempts_count + 1)
    ]

    queue: list[dict[str, Any]] = [
        {
            "position": 1,
            "id6": id6,
            "artifact_type": "ipd",
            "action": "execute",
            "initial_status": "approved",
            "status": "executed",
            "kind": "child",
            "setid": "covset",
            "order": 1,
            "needs_input": False,
            "run_state_status": "terminal",
            "attempts": attempts,
        }
    ]
    if duplicate_positions:
        queue.append(
            {
                "position": 2,
                "id6": id6,
                "artifact_type": "ipd",
                "action": "verify",
                "initial_status": "approved",
                "status": "executed",
                "kind": "child",
                "setid": "covset",
                "order": 1,
                "needs_input": False,
                "run_state_status": "terminal",
                "attempts": [
                    {
                        "number": 1,
                        "action": "verify",
                        "model": "verify-model",
                        "started_at": "2026-12-19T10:05:00Z",
                        "ended_at": "2026-12-19T10:06:00Z",
                        "exit_code": 0,
                        "disposition": "executed",
                        "verification_status": "verified",
                    }
                ],
            }
        )

    state = {
        "schema_version": 1,
        "run_id": run_id,
        "repo": str(repo),
        "created_at": "2026-12-19T10:00:00Z",
        "updated_at": "2026-12-19T10:10:00Z",
        "driver": {
            "id": "oc_runipd",
            "sha256": "bb" * 32,
        },
        "selectors": ["covset"],
        "options": {"dry_run": False},
        "run_order": "dependency-depth",
        "driver_restarts": 0,
        "git": {"commit": "1111111", "aw_version": "2.0.0", "dirty": False},
        "queue": queue,
    }
    _write_json(run_dir / "state.json", state)
    _write_jsonl(
        run_dir / "events.jsonl",
        [
            {
                "at": "2026-12-19T10:00:01Z",
                "event": "run-started",
                "id6": id6,
                "position": 1,
            }
        ],
    )
    _write_json(
        run_dir / "outcomes" / f"01-{id6}.json",
        {
            "run_id": run_id,
            "position": 1,
            "attempt": attempts_count,
            "disposition": "executed",
            "summary": "All items completed.",
            "files_changed": ["agent_workflows/run_index.py"],
            "tests": ["pytest"],
            "commits": ["2222222"],
            "starting_head": "1111111",
            "ending_head": "2222222",
            "pushed": False,
        },
    )
    _write_json(
        run_dir / "questions" / "q-cov-1.json",
        {
            "schema": "aw.question/v2",
            "question_id": "q-cov-1",
            "run_id": run_id,
            "item_position": 1,
            "artifact_id6": id6,
            "oq_id": "OQ-01",
            "action": "execute",
            "created_at": "2026-12-19T10:01:10Z",
            "status": "answered",
            "blocking": True,
            "gates_verdict": True,
            "fingerprint": "fp-cov-1",
            "artifact_hash": "hash-cov-1",
            "subject_and_purpose": "Should never appear in SQLite.",
        },
    )
    _write_json(
        run_dir / "answers" / "q-cov-1.json",
        {
            "question_id": "q-cov-1",
            "answered_at": "2026-12-19T10:01:20Z",
            "answer": "Private answer text.",
        },
    )
    _write_jsonl(
        run_dir / "telemetry" / "telemetry.jsonl",
        [
            {
                "run_id": run_id,
                "execution_id": "exec-1",
                "event_kind": "end",
                "phase": "execute",
                "position": 1,
                "attempt": 1,
                "wall_timestamp": "2026-12-19T10:01:30Z",
                "duration_seconds": 12.5,
                "probe_error_count": 0,
                "resources": {
                    "process_cpu_seconds": 1.5,
                    "process_rss_bytes": 1024,
                    "load_average_1m": 0.5,
                    "memory_available_bytes": 4096,
                },
            }
        ],
    )
    _write_jsonl(
        run_dir / "sessions" / f"01-{id6}-attempt-1.jsonl",
        [
            {
                "type": "step_finish",
                "timestamp": "2026-12-19T10:01:15Z",
                "part": {
                    "type": "step-finish",
                    "cost": 0.0125,
                    "tokens": {
                        "input": 100,
                        "output": 40,
                        "reasoning": 10,
                        "cache": {"read": 20, "write": 5},
                    },
                },
            }
        ],
    )
    (run_dir / "prompts").mkdir(parents=True, exist_ok=True)
    (run_dir / "prompts" / f"01-{id6}-attempt-1.md").write_text(
        "# Prompt body\n", encoding="utf-8"
    )
    return run_dir


# --------------------------------------------------------------------------------------
# E-01 / V-01: Query API, coverage disclosure, ambiguous joins, tracked tables
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_query_api_empty_runs_root_reports_unknown_coverage(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    records_root = repo / ".aw" / "records"
    state_root = repo / ".aw" / "state"
    conn = artifact_meta.open_cache(records_root, state_root)
    try:
        artifact_meta.check_freshness(conn, records_root, force=True, repo_root=repo)

        cov = artifact_meta.read_run_coverage(conn, repo)
        assert isinstance(cov, run_index.RunCoverage)
        assert cov.runs_indexed == 0
        assert cov.coverage_status == "unknown"
        assert cov.runs_root == ".aw/records/runs"
        assert cov.incomplete_runs == ()

        res = artifact_meta.query_artifact_runs(conn, "11bab-bob22", repo)
        assert isinstance(res, run_index.ArtifactRunsResult)
        assert res.id6 == "11bab-bob22"
        assert res.coverage.runs_indexed == 0
        assert res.coverage.coverage_status == "unknown"
        assert res.coverage.runs_root == ".aw/records/runs"
        assert res.local_runs == ()
        assert res.ambiguous_joins == ()
        assert res.tracked_execution == {}
        res_dict = res.to_dict()
        assert res_dict["runs_indexed"] == 0
        assert res_dict["coverage_status"] == "unknown"
        assert res_dict["runs_root"] == ".aw/records/runs"
        assert "incomplete_runs" not in res_dict
        assert "never ran" not in json.dumps(res_dict).lower()

        empty_summary = artifact_meta.query_artifacts_run_summary(conn, [], repo)
        assert empty_summary.coverage.runs_indexed == 0
        assert empty_summary.coverage.coverage_status == "unknown"
        assert empty_summary.coverage.runs_root == ".aw/records/runs"
        assert empty_summary.by_id6 == {}

        summary = artifact_meta.query_artifacts_run_summary(
            conn, ["11bab-bob22", "22cac-dod33"], repo
        )
        assert summary.coverage.coverage_status == "unknown"
        assert summary.by_id6["11bab-bob22"] == {
            "local_run_count": 0,
            "local_attempt_count": 0,
            "source": "local-run-index",
        }

        ext_root = (tmp_path / "external_runs").resolve()
        ext_cov = artifact_meta.read_run_coverage(conn, repo, runs_root=ext_root)
        assert ext_cov.runs_indexed == 0
        assert ext_cov.coverage_status == "unknown"
        assert ext_cov.runs_root == str(ext_root)

        # 0 indexed runs with incomplete_runs still reports coverage_status == "unknown" and keeps incomplete_runs.
        inc_cov = artifact_meta.read_run_coverage(
            conn,
            repo,
            incomplete_runs=[
                run_index.IncompleteRun(run_id="run-bad", reason="corrupt")
            ],
        )
        assert inc_cov.runs_indexed == 0
        assert inc_cov.coverage_status == "unknown"
        assert [r.run_id for r in inc_cov.incomplete_runs] == ["run-bad"]
        assert inc_cov.to_dict()["incomplete_runs"] == [
            {"run_id": "run-bad", "reason": "corrupt"}
        ]
    finally:
        conn.close()


def test_query_api_populated_runs_joins_all_tables_with_local_source_tag(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path)
    _create_full_run(
        repo,
        "run-20261219T100000Z-101",
        id6="11bab-bob22",
        attempts_count=2,
    )
    records_root = repo / ".aw" / "records"
    state_root = repo / ".aw" / "state"
    conn = artifact_meta.open_cache(records_root, state_root)
    try:
        artifact_meta.check_freshness(conn, records_root, force=True, repo_root=repo)

        res = artifact_meta.query_artifact_runs(conn, "11bab-bob22", repo)
        assert res.coverage.runs_indexed == 1
        assert res.coverage.coverage_status == "complete"
        assert res.coverage.runs_root == ".aw/records/runs"
        assert len(res.local_runs) == 1

        lr = res.local_runs[0]
        assert lr["source"] == "local-run-index"
        assert lr["run_id"] == "run-20261219T100000Z-101"
        assert lr["host"] == "oc"
        assert lr["item_position"] == 1
        assert len(lr["attempts"]) == 2
        assert all(a["source"] == "local-run-index" for a in lr["attempts"])
        assert len(lr["attempts"][0]["turn_steps"]) == 1
        assert lr["attempts"][0]["turn_steps"][0]["source"] == "local-run-index"
        assert len(lr["attempts"][1]["outcomes"]) == 1
        assert lr["attempts"][1]["outcomes"][0]["source"] == "local-run-index"
        assert len(lr["questions"]) == 1
        assert lr["questions"][0]["source"] == "local-run-index"
        assert lr["questions"][0]["question_id"] == "q-cov-1"

        summary = artifact_meta.query_artifacts_run_summary(
            conn, ["11bab-bob22", "22cac-dod33"], repo, refresh=False
        )
        assert summary.coverage.runs_indexed == 1
        assert summary.coverage.coverage_status == "complete"
        assert summary.by_id6["11bab-bob22"] == {
            "local_run_count": 1,
            "local_attempt_count": 2,
            "source": "local-run-index",
        }
        assert summary.by_id6["22cac-dod33"] == {
            "local_run_count": 0,
            "local_attempt_count": 0,
            "source": "local-run-index",
        }
    finally:
        conn.close()


# --------------------------------------------------------------------------------------
# E-02 / V-02: aw index rebuild refreshes nine run tables and discloses coverage
# --------------------------------------------------------------------------------------


def test_index_rebuild_empty_populated_and_malformed_runs(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)

    # 1. Empty runs_root: exit 0, runs_indexed=0, run_coverage_status="unknown", never "never ran".
    rc_e, out_e, _ = _run_cli(repo, ["index", "rebuild", "--json"])
    assert rc_e == 0
    payload_e = json.loads(out_e)
    assert payload_e["status"] == "ok"
    assert payload_e["data"]["runs_indexed"] == 0
    assert payload_e["data"]["run_coverage_status"] == "unknown"
    assert payload_e["data"]["runs_root"] == ".aw/records/runs"
    assert "incomplete_runs" not in payload_e["data"]
    assert "never ran" not in out_e.lower()

    rc_ea, out_ea, _ = _run_cli(repo, ["index", "rebuild", "--agent"])
    assert rc_ea == 0
    rec_ea = json.loads(out_ea.strip().splitlines()[-1])
    agent_schema.assert_valid_agent_record(rec_ea)
    assert {
        "runs_indexed:0",
        "runs_root:.aw/records/runs",
        "run_coverage_status:unknown",
    } <= set(rec_ea["evidence"])

    rc_eh, out_eh, _ = _run_cli(repo, ["index", "rebuild"])
    assert rc_eh == 0
    assert "unknown" in out_eh
    assert ".aw/records/runs" in out_eh
    assert "never ran" not in out_eh.lower()

    # 2. Populated runs_root: all nine run tables populate cleanly.
    _create_full_run(repo, "run-20261219T100000Z-201", id6="11bab-bob22")
    rc_p, out_p, _ = _run_cli(repo, ["index", "rebuild", "--json"])
    assert rc_p == 0
    payload_p = json.loads(out_p)
    assert payload_p["status"] == "ok"
    assert payload_p["data"]["runs_indexed"] == 1
    assert payload_p["data"]["run_coverage_status"] == "complete"
    assert payload_p["data"]["runs_root"] == ".aw/records/runs"

    db_path = repo / ".aw" / "state" / "index.db"
    conn = sqlite3.connect(str(db_path))
    try:
        for table in run_index.RUN_INDEX_TABLES:
            cnt = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            assert cnt >= 1, f"expected rows in {table} after aw index rebuild"
    finally:
        conn.close()

    # 3. Malformed run alongside healthy run: exit 0 with warning-level incomplete_runs diagnostic.
    bad_dir = repo / ".aw" / "records" / "runs" / "run-20261219T100000Z-bad"
    bad_dir.mkdir(parents=True, exist_ok=True)
    (bad_dir / "state.json").write_text("{corrupt-json", encoding="utf-8")

    rc_m, out_m, _ = _run_cli(repo, ["index", "rebuild", "--json"])
    assert rc_m == 0
    payload_m = json.loads(out_m)
    assert payload_m["status"] == "ok"
    assert payload_m["data"]["runs_indexed"] == 1
    assert payload_m["data"]["run_coverage_status"] == "incomplete"
    assert [r["run_id"] for r in payload_m["data"]["incomplete_runs"]] == [
        "run-20261219T100000Z-bad"
    ]
    assert any(
        d["severity"] == "warning"
        and d["rule"] == "run-index.incomplete-run"
        and "run-20261219T100000Z-bad" in d["detail"]
        for d in payload_m["diagnostics"]
    )

    rc_ma, out_ma, _ = _run_cli(repo, ["index", "rebuild", "--agent"])
    assert rc_ma == 0
    rec_ma = json.loads(out_ma.strip().splitlines()[-1])
    agent_schema.assert_valid_agent_record(rec_ma)
    assert rec_ma["outcome"] == "ok"

    # 4. Malformed run only (0 healthy runs): exit 0, coverage_status="unknown", incomplete_runs retained.
    import shutil

    shutil.rmtree(repo / ".aw" / "records" / "runs" / "run-20261219T100000Z-201")
    rc_m0, out_m0, _ = _run_cli(repo, ["index", "rebuild", "--json"])
    assert rc_m0 == 0
    payload_m0 = json.loads(out_m0)
    assert payload_m0["status"] == "ok"
    assert payload_m0["data"]["runs_indexed"] == 0
    assert payload_m0["data"]["run_coverage_status"] == "unknown"
    assert [r["run_id"] for r in payload_m0["data"]["incomplete_runs"]] == [
        "run-20261219T100000Z-bad"
    ]


# --------------------------------------------------------------------------------------
# E-03 / V-03: aw show --with-runs and aw find --with-runs
# --------------------------------------------------------------------------------------


def test_show_with_runs_empty_clone_all_spellings_and_formats(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)

    # All three parser spellings in --format json mode.
    for argv in (
        ["show", "11bab-bob22", "--with-runs", "--format", "json"],
        ["show", "--with-runs", "11bab-bob22", "--format", "json"],
        ["show", "artifact", "11bab-bob22", "--with-runs", "--format", "json"],
        ["show", "--with-runs", "artifact", "11bab-bob22", "--format", "json"],
    ):
        rc, out, err = _run_cli(repo, argv)
        assert rc == 0, f"{argv}: err={err}"
        payload = json.loads(out)
        runs = payload["data"]["records"][0]["runs"]
        assert runs["runs_indexed"] == 0
        assert runs["coverage_status"] == "unknown"
        assert runs["runs_root"] == ".aw/records/runs"
        assert runs["local_runs"] == []
        assert "never ran" not in out.lower()

    # Bare --json mode on both show <id6> and show artifact <id6>.
    for argv in (
        ["show", "11bab-bob22", "--with-runs", "--json"],
        ["show", "--with-runs", "11bab-bob22", "--json"],
        ["show", "artifact", "11bab-bob22", "--with-runs", "--json"],
    ):
        rc, out, err = _run_cli(repo, argv)
        assert rc == 0, f"{argv}: err={err}"
        payload = json.loads(out)
        runs = payload["data"]["runs"]
        assert runs["runs_indexed"] == 0
        assert runs["coverage_status"] == "unknown"
        assert runs["runs_root"] == ".aw/records/runs"
        assert "never ran" not in out.lower()

    # --agent mode on bare show, show artifact, and show --history.
    for argv in (
        ["show", "11bab-bob22", "--with-runs", "--agent"],
        ["show", "artifact", "11bab-bob22", "--with-runs", "--agent"],
        ["show", "11bab-bob22", "--history", "--with-runs", "--agent"],
    ):
        rc, out, err = _run_cli(repo, argv)
        assert rc == 0, f"{argv}: err={err}"
        rec = json.loads(out.strip().splitlines()[-1])
        agent_schema.assert_valid_agent_record(rec)
        assert {
            "runs_indexed:0",
            "runs_root:.aw/records/runs",
            "run_coverage_status:unknown",
        } <= set(rec["evidence"])

    # Human text mode must print exact unknown-coverage line and never "never ran".
    expected_line = "Run history: unknown (0 local runs indexed under .aw/records/runs)"
    for argv in (
        ["show", "11bab-bob22", "--with-runs"],
        ["show", "--with-runs", "11bab-bob22"],
        ["show", "artifact", "11bab-bob22", "--with-runs"],
        ["show", "11bab-bob22", "--history", "--with-runs"],
    ):
        rc, out, err = _run_cli(repo, argv)
        assert rc == 0, f"{argv}: err={err}"
        assert expected_line in out, f"{argv} missing expected line; got:\n{out}"
        assert "never ran" not in out.lower()


@pytest.mark.core
def test_show_with_runs_refuses_non_artifact_views(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)

    for argv in (
        ["show", "stale-reviews", "--with-runs"],
        ["show", "--with-runs", "stale-reviews"],
        ["show", "review-decisions", "--with-runs"],
        ["show", "graduation", "11bab-bob22", "--with-runs"],
        ["show", "board", "--with-runs"],
        ["show", "history", "11bab-bob22", "--with-runs"],
        ["show", "runs", "--with-runs"],
    ):
        rc, _out, err = _run_cli(repo, argv)
        assert rc == 2, f"expected exit 2 for {argv}, got rc={rc} err={err}"
        assert "--with-runs" in err

    rc_j, out_j, _ = _run_cli(repo, ["show", "stale-reviews", "--with-runs", "--json"])
    assert rc_j == 2
    assert json.loads(out_j)["status"] == "cannot-run"

    rc_a, out_a, _ = _run_cli(repo, ["show", "stale-reviews", "--with-runs", "--agent"])
    assert rc_a == 2
    rec_a = json.loads(out_a.strip().splitlines()[-1])
    agent_schema.assert_valid_agent_record(rec_a)
    assert rec_a["exit"] == 2


def test_show_and_find_with_runs_populated_and_empty_find(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)

    # Empty runs_root on aw find plans --with-runs (--json, --agent, text).
    rc_fj0, out_fj0, _ = _run_cli(repo, ["find", "plans", "--with-runs", "--json"])
    assert rc_fj0 == 0
    fj0 = json.loads(out_fj0)
    assert fj0["data"]["run_coverage"] == {
        "runs_indexed": 0,
        "runs_root": ".aw/records/runs",
        "coverage_status": "unknown",
    }
    assert "never ran" not in out_fj0.lower()

    rc_fa0, out_fa0, _ = _run_cli(repo, ["find", "plans", "--with-runs", "--agent"])
    assert rc_fa0 == 0
    fa0_recs = [json.loads(line) for line in out_fa0.strip().splitlines()]
    for r in fa0_recs:
        agent_schema.assert_valid_agent_record(r)
    assert fa0_recs[-1]["kind"] == "summary"
    assert fa0_recs[-1]["run_coverage"] == {
        "runs_indexed": 0,
        "runs_root": ".aw/records/runs",
        "coverage_status": "unknown",
    }

    rc_ft0, out_ft0, _ = _run_cli(repo, ["find", "plans", "--with-runs"])
    assert rc_ft0 == 0
    assert (
        "Run history: unknown (0 local runs indexed under .aw/records/runs)" in out_ft0
    )
    assert "never ran" not in out_ft0.lower()

    # Empty match list (no specs in repo) still returns populated run_coverage.
    rc_es, out_es, _ = _run_cli(repo, ["find", "specs", "--with-runs", "--json"])
    assert rc_es == 0
    assert json.loads(out_es)["data"]["run_coverage"]["coverage_status"] == "unknown"

    # Populate two runs: 11bab-bob22 has 2 runs / 3 attempts total; 22cac-dod33 has 0.
    _create_full_run(
        repo, "run-20261219T100000Z-301", id6="11bab-bob22", attempts_count=2
    )
    _create_full_run(
        repo, "run-20261219T110000Z-302", id6="11bab-bob22", attempts_count=1
    )

    # aw show <id6> --with-runs --format json
    rc_s, out_s, _ = _run_cli(
        repo, ["show", "11bab-bob22", "--with-runs", "--format", "json"]
    )
    assert rc_s == 0
    show_runs = json.loads(out_s)["data"]["records"][0]["runs"]
    assert show_runs["runs_indexed"] == 2
    assert show_runs["coverage_status"] == "complete"
    assert show_runs["runs_root"] == ".aw/records/runs"
    assert len(show_runs["local_runs"]) == 2
    assert all(r["source"] == "local-run-index" for r in show_runs["local_runs"])

    # aw show <id6> --with-runs (human text)
    rc_st, out_st, _ = _run_cli(repo, ["show", "11bab-bob22", "--with-runs"])
    assert rc_st == 0
    assert (
        "Run history: complete (2 local runs indexed under .aw/records/runs)" in out_st
    )
    assert "[source: local-run-index]" in out_st
    assert "never ran" not in out_st.lower()

    # aw find plans --with-runs --json
    rc_fj, out_fj, _ = _run_cli(repo, ["find", "plans", "--with-runs", "--json"])
    assert rc_fj == 0
    fj = json.loads(out_fj)
    assert fj["data"]["run_coverage"] == {
        "runs_indexed": 2,
        "runs_root": ".aw/records/runs",
        "coverage_status": "complete",
    }
    items_by_id = {it["id6"]: it for it in fj["data"]["items"]}
    assert items_by_id["11bab-bob22"]["local_run_count"] == 2
    assert items_by_id["11bab-bob22"]["local_attempt_count"] == 3
    assert items_by_id["22cac-dod33"]["local_run_count"] == 0
    assert items_by_id["22cac-dod33"]["local_attempt_count"] == 0

    # aw find plans --with-runs --agent
    rc_fa, out_fa, _ = _run_cli(repo, ["find", "plans", "--with-runs", "--agent"])
    assert rc_fa == 0
    fa_recs = [json.loads(line) for line in out_fa.strip().splitlines()]
    for r in fa_recs:
        agent_schema.assert_valid_agent_record(r)
    agent_items = {r["id6"]: r for r in fa_recs if r["kind"] == "item"}
    assert agent_items["11bab-bob22"]["local_run_count"] == 2
    assert agent_items["11bab-bob22"]["local_attempt_count"] == 3
    assert agent_items["22cac-dod33"]["local_run_count"] == 0
    assert agent_items["22cac-dod33"]["local_attempt_count"] == 0
    assert fa_recs[-1]["kind"] == "summary"
    assert fa_recs[-1]["run_coverage"] == {
        "runs_indexed": 2,
        "runs_root": ".aw/records/runs",
        "coverage_status": "complete",
    }

    # aw find plans --with-runs --agent --limit 1 preserves --with-runs in continuation command
    rc_fal, out_fal, _ = _run_cli(
        repo, ["find", "plans", "--with-runs", "--agent", "--limit", "1"]
    )
    assert rc_fal == 0
    fal_recs = [json.loads(line) for line in out_fal.strip().splitlines()]
    for r in fal_recs:
        agent_schema.assert_valid_agent_record(r)
    assert fal_recs[-1]["kind"] == "summary"
    assert fal_recs[-1]["complete"] is False
    assert "--with-runs" in fal_recs[-1]["next"]
    assert fal_recs[-1]["run_coverage"]["runs_indexed"] == 2

    # aw find plans --with-runs (human text)
    rc_ft, out_ft, _ = _run_cli(repo, ["find", "plans", "--with-runs"])
    assert rc_ft == 0
    assert "[runs=2, attempts=3]" in out_ft
    assert (
        "Run history: complete (2 local runs indexed under .aw/records/runs)" in out_ft
    )


def test_ambiguous_event_join_surfaces_in_query_and_show_with_runs(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path)
    run_id = "run-20261219T120000Z-ambig"
    _create_full_run(repo, run_id, id6="11bab-bob22", duplicate_positions=True)

    # Append a tracked metadata event carrying (actor.run_id, actor.attempt) without item_position.
    meta_log = repo / ".aw" / "records" / "meta" / "11bab-bob22.jsonl"
    existing_lines = [
        json.loads(line)
        for line in meta_log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    next_seq = max(int(ev["seq"]) for ev in existing_lines) + 1
    ambig_event = {
        "v": 1,
        "seq": next_seq,
        "append": next_seq,
        "at": "2026-12-19T12:01:00Z",
        "actor": {"tool": "oc_runipd", "run_id": run_id, "attempt": 1},
        "op": "note",
        "message": "ambiguous attempt note",
    }
    with meta_log.open("a", encoding="utf-8") as fh:
        fh.write(artifact_meta.encode_event(ambig_event))

    rc_rb, _, _ = _run_cli(repo, ["index", "rebuild", "--json"])
    assert rc_rb == 0

    # Direct query API check.
    conn = artifact_meta.open_cache(repo / ".aw" / "records", repo / ".aw" / "state")
    try:
        res = artifact_meta.query_artifact_runs(
            conn, "11bab-bob22", repo, refresh=False
        )
        assert len(res.ambiguous_joins) == 1
        aj = res.ambiguous_joins[0]
        assert aj.ambiguous is True
        assert aj.run_id == run_id
        assert aj.attempt == 1
        assert [r["item_position"] for r in aj.rows] == [1, 2]
        assert aj.ambiguity_reason and "item_position=1" in aj.ambiguity_reason
        assert "item_position=2" in aj.ambiguity_reason
    finally:
        conn.close()

    # CLI aw show <id6> --with-runs --format json and human text.
    rc_s, out_s, _ = _run_cli(
        repo, ["show", "11bab-bob22", "--with-runs", "--format", "json"]
    )
    assert rc_s == 0
    runs = json.loads(out_s)["data"]["records"][0]["runs"]
    assert len(runs["ambiguous_joins"]) == 1
    cli_aj = runs["ambiguous_joins"][0]
    assert cli_aj["ambiguous"] is True
    assert [r["item_position"] for r in cli_aj["rows"]] == [1, 2]
    assert "item_position=1" in cli_aj["ambiguity_reason"]
    assert "item_position=2" in cli_aj["ambiguity_reason"]

    rc_t, out_t, _ = _run_cli(repo, ["show", "11bab-bob22", "--with-runs"])
    assert rc_t == 0
    assert "Ambiguous join:" in out_t


def test_multi_item_set_run_with_distinct_id6s_does_not_flag_false_ambiguity(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path)
    run_id = "run-20261219T123000Z-set"
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    _write_json(
        run_dir / "state.json",
        {
            "schema_version": 1,
            "run_id": run_id,
            "repo": str(repo),
            "created_at": "2026-12-19T12:30:00Z",
            "updated_at": "2026-12-19T12:40:00Z",
            "driver": {"id": "oc_runipd", "sha256": "bb" * 32},
            "queue": [
                {
                    "position": 1,
                    "id6": "11bab-bob22",
                    "artifact_type": "ipd",
                    "action": "execute",
                    "status": "executed",
                    "attempts": [
                        {"number": 1, "action": "execute", "disposition": "executed"}
                    ],
                },
                {
                    "position": 2,
                    "id6": "22cac-dod33",
                    "artifact_type": "ipd",
                    "action": "execute",
                    "status": "executed",
                    "attempts": [
                        {"number": 1, "action": "execute", "disposition": "executed"}
                    ],
                },
            ],
        },
    )

    meta_log = repo / ".aw" / "records" / "meta" / "11bab-bob22.jsonl"
    existing_lines = [
        json.loads(line)
        for line in meta_log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    next_seq = max(int(ev["seq"]) for ev in existing_lines) + 1
    ev = {
        "v": 1,
        "seq": next_seq,
        "append": next_seq,
        "at": "2026-12-19T12:35:00Z",
        "actor": {"tool": "oc_runipd", "run_id": run_id, "attempt": 1},
        "op": "note",
        "message": "single-position artifact in multi-item set run",
    }
    with meta_log.open("a", encoding="utf-8") as fh:
        fh.write(artifact_meta.encode_event(ev))

    rc_rb, _, _ = _run_cli(repo, ["index", "rebuild", "--json"])
    assert rc_rb == 0

    conn = artifact_meta.open_cache(repo / ".aw" / "records", repo / ".aw" / "state")
    try:
        # Artifact-scoped query resolves uniquely to position 1 (no false ambiguity).
        res = artifact_meta.query_artifact_runs(
            conn, "11bab-bob22", repo, refresh=False
        )
        assert res.ambiguous_joins == ()

        # Explicit id6-scoped join is unambiguous; unscoped join without id6 still sees both rows.
        scoped = artifact_meta.join_event_attempt(conn, run_id, 1, id6="11bab-bob22")
        assert scoped.ambiguous is False
        assert [r["item_position"] for r in scoped.rows] == [1]

        unscoped = artifact_meta.join_event_attempt(conn, run_id, 1)
        assert unscoped.ambiguous is True
        assert [r["item_position"] for r in unscoped.rows] == [1, 2]
    finally:
        conn.close()

    rc_s, out_s, _ = _run_cli(
        repo, ["show", "11bab-bob22", "--with-runs", "--format", "json"]
    )
    assert rc_s == 0
    runs = json.loads(out_s)["data"]["records"][0]["runs"]
    assert "ambiguous_joins" not in runs


def test_tracked_34yef_mak44_tables_labeled_tracked_alongside_local_runs(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path)
    run_id = "run-20261219T130000Z-trk"
    _create_full_run(repo, run_id, id6="11bab-bob22")

    rc_rb, _, _ = _run_cli(repo, ["index", "rebuild", "--json"])
    assert rc_rb == 0

    # Create synthetic sibling spec 34yef-mak44 tables in .aw/state/index.db.
    db_path = repo / ".aw" / "state" / "index.db"
    conn = sqlite3.connect(str(db_path))
    try:
        # Spec 11dih-koc76 (`turns`, `turn_items`) and spec 34yef-mak44 (`changed_paths`,
        # `plan_items`) tables already exist in log_v12 index.db; keep IF NOT EXISTS for safety.
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS turns (
                id6 TEXT NOT NULL,
                seq INTEGER NOT NULL,
                run_id TEXT,
                item_position INTEGER,
                attempt INTEGER,
                turn_role TEXT,
                turn_index INTEGER,
                outcome TEXT,
                PRIMARY KEY (id6, seq)
            );
            CREATE TABLE IF NOT EXISTS turn_items (
                id6 TEXT NOT NULL,
                turn_seq INTEGER NOT NULL,
                item_id TEXT NOT NULL,
                step_count INTEGER,
                PRIMARY KEY (id6, turn_seq, item_id)
            );
            CREATE TABLE IF NOT EXISTS changed_paths (
                id6 TEXT NOT NULL,
                finalize_seq INTEGER NOT NULL,
                path TEXT NOT NULL,
                change TEXT,
                in_scope INTEGER,
                PRIMARY KEY (id6, finalize_seq, path)
            );
            CREATE TABLE IF NOT EXISTS plan_items (
                id6 TEXT NOT NULL,
                item_id TEXT NOT NULL,
                item_kind TEXT,
                ordinal INTEGER NOT NULL DEFAULT 0,
                result TEXT,
                source TEXT,
                PRIMARY KEY (id6, item_id)
            );
            """
        )
        conn.execute(
            "INSERT INTO turns (id6, seq, run_id, item_position, attempt, turn_role, turn_index, outcome) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ("11bab-bob22", 10, run_id, 1, 1, "execute", 1, "succeeded"),
        )
        conn.execute(
            "INSERT INTO turn_items (id6, turn_seq, item_id, step_count) VALUES (?, ?, ?, ?)",
            ("11bab-bob22", 10, "E-01", 3),
        )
        conn.execute(
            "INSERT INTO changed_paths (id6, finalize_seq, path, change, in_scope) VALUES (?, ?, ?, ?, ?)",
            ("11bab-bob22", 11, "agent_workflows/run_index.py", "modified", 1),
        )
        conn.execute(
            "INSERT INTO plan_items (id6, item_id, item_kind, ordinal, result, source) VALUES (?, ?, ?, ?, ?, ?)",
            ("11bab-bob22", "V-01", "validation", 0, "pass", "finalize"),
        )
        conn.commit()
    finally:
        conn.close()

    # Direct query API check.
    conn2 = artifact_meta.open_cache(repo / ".aw" / "records", repo / ".aw" / "state")
    try:
        res = artifact_meta.query_artifact_runs(
            conn2, "11bab-bob22", repo, refresh=False, include_tracked=True
        )
        assert set(res.tracked_execution.keys()) == {
            "turns",
            "turn_items",
            "changed_paths",
            "plan_items",
        }
        for tbl, rows in res.tracked_execution.items():
            assert len(rows) == 1, f"expected 1 row in {tbl}"
            assert rows[0]["source"] == "tracked"
        assert res.tracked_execution["plan_items"][0]["record_source"] == "finalize"
        assert len(res.local_runs) == 1
        assert res.local_runs[0]["source"] == "local-run-index"
    finally:
        conn2.close()

    # CLI aw show <id6> --with-runs --format json and human text.
    rc_s, out_s, _ = _run_cli(
        repo, ["show", "11bab-bob22", "--with-runs", "--format", "json"]
    )
    assert rc_s == 0
    runs = json.loads(out_s)["data"]["records"][0]["runs"]
    assert set(runs["tracked_execution"].keys()) == {
        "turns",
        "turn_items",
        "changed_paths",
        "plan_items",
    }
    for tbl, rows in runs["tracked_execution"].items():
        assert all(
            r["source"] == "tracked" for r in rows
        ), f"{tbl} missing tracked label"
    assert all(r["source"] == "local-run-index" for r in runs["local_runs"])

    rc_t, out_t, _ = _run_cli(repo, ["show", "11bab-bob22", "--with-runs"])
    assert rc_t == 0
    assert "Tracked execution [source: tracked]:" in out_t
    assert "[source: local-run-index]" in out_t
