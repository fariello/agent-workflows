"""Tests for migrating ``aw runs analyze`` onto the SQLite run index via ``artifact_meta``.

Spec 54kat-nex28 (G5, R-02, R-10, R-11, AC-09), IPD 79yus-tak74.
"""

from __future__ import annotations

import contextlib
import io
import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import (
    artifact_meta,
    cli,
    run_analytics,
    run_analytics_cache,
    run_analytics_sources,
)

pytestmark = pytest.mark.core

# Assembled at runtime so no sensitive literal is committed to the test file.
_FAKE_USER = "mig" + "tester"
_FAKE_ABS_HOME = "/ho" + "me/" + _FAKE_USER + "/private-checkout"
_FAKE_SESSION_ID = "ses_" + "aBcDeFgH12345678"
_FAKE_PROMPT_SECRET = "SECRET_PROMPT_CANARY_" + "79yus_tak74"


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(r) + "\n" for r in rows),
        encoding="utf-8",
    )


def _run_cli(repo: Path, argv: list[str]) -> tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = cli.main([*argv, "--dir", str(repo)])
    return rc, out.getvalue(), err.getvalue()


def _init_repo(tmp_path: Path, name: str = "repo") -> Path:
    repo = (tmp_path / name).resolve()
    (repo / ".git").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "runs").mkdir(parents=True, exist_ok=True)
    return repo


def _create_fixture_run(
    runs_root: Path,
    run_id: str,
    *,
    driver_id: str = "oc_runipd",
    driver_file: str = "oc_runipd.py",
    model: str = "provider/test-model",
    created_at: str = "2026-12-19T10:00:00Z",
    updated_at: str = "2026-12-19T10:10:00Z",
    with_stored_usage: bool = True,
    with_session_logs: bool = False,
    with_telemetry: bool = True,
    with_outcomes: bool = True,
    with_questions: bool = True,
    with_startup_timings_in_state: bool = False,
    with_startup_timings_event: bool = False,
    with_conservation_violation: bool = False,
    with_reports: bool = True,
    id6: str = "11bab-bob22",
    set_id: str = "migset",
) -> Path:
    run_dir = runs_root / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    attempt: dict[str, Any] = {
        "number": 1,
        "action": "execute",
        "model": model,
        "model_source": "config",
        "verify_model": "provider/verify-model",
        "started_at": "2026-12-19T10:01:00Z",
        "ended_at": "2026-12-19T10:05:00Z",
        "exit_code": 0,
        "disposition": "executed",
        "finalized": "finalized",
        "integrated": "fast-forward integrated",
        "verification_status": "verified",
        "verify_verdict_state": "verified",
        "session_id": _FAKE_SESSION_ID,
    }
    if with_stored_usage:
        attempt["cost"] = 1.25
        if with_conservation_violation:
            attempt["tokens"] = {
                "input": 100,
                "output": 40,
                "cache": 10,
                "total": 999,
            }
        else:
            attempt["tokens"] = {
                "input": 1000,
                "output": 200,
                "cache": 50,
                "reasoning": 25,
                "total": 1275,
            }
        attempt["verify_cost"] = 0.25
        attempt["verify_tokens"] = {
            "input": 100,
            "output": 20,
            "total": 120,
        }
    if with_session_logs:
        exec_rel = f"sessions/01-{id6}-attempt-1.jsonl"
        ver_rel = f"sessions/01-{id6}-attempt-1-verify.jsonl"
        attempt["log"] = exec_rel
        attempt["verify_log"] = ver_rel
        _write_jsonl(
            run_dir / exec_rel,
            [
                {
                    "type": "step_finish",
                    "timestamp": 1797674500000,
                    "part": {
                        "cost": 0.40,
                        "tokens": {
                            "input": 200,
                            "output": 80,
                            "cache": {"read": 15, "write": 5},
                            "reasoning": 10,
                            "total": 310,
                        },
                    },
                }
            ],
        )
        _write_jsonl(
            run_dir / ver_rel,
            [
                {
                    "type": "step_finish",
                    "timestamp": 1797674600000,
                    "part": {
                        "cost": 0.10,
                        "tokens": {
                            "input": 50,
                            "output": 20,
                            "total": 70,
                        },
                    },
                }
            ],
        )

    state: dict[str, Any] = {
        "schema_version": 1,
        "run_id": run_id,
        "created_at": created_at,
        "updated_at": updated_at,
        "driver": {
            "id": driver_id,
            "path": f"{_FAKE_ABS_HOME}/agent_workflows/{driver_file}",
            "sha256": "a" * 64,
        },
        "manifest": f"{_FAKE_ABS_HOME}/manifest.json",
        "manifest_sha256": "b" * 64,
        "runbook": f"{_FAKE_ABS_HOME}/runbook.md",
        "runbook_sha256": "c" * 64,
        "repo": _FAKE_ABS_HOME,
        "selectors": [set_id],
        "set_sessions": {set_id: _FAKE_SESSION_ID},
        "options": {"model": model, "verify_model": "provider/verify-model"},
        "queue": [
            {
                "position": 1,
                "id6": id6,
                "artifact_type": "ipd",
                "action": "execute",
                "initial_status": "approved",
                "status": "executed",
                "kind": "child",
                "setid": set_id,
                "order": 1,
                "attempts": [attempt],
            }
        ],
    }
    if with_startup_timings_in_state:
        state["startup_timings"] = {
            "invocation_kind": "start",
            "startup_to_first_output_seconds": 1.25,
            "startup_to_first_question_seconds": 2.50,
            "startup_to_first_execution_seconds": 6.00,
        }
    _write_json(run_dir / "state.json", state)

    events: list[dict[str, Any]] = [
        {"at": created_at, "event": "run-created", "id6": id6, "position": 1},
        {
            "at": "2026-12-19T10:01:00Z",
            "event": "attempt-started",
            "id6": id6,
            "position": 1,
        },
    ]
    if with_startup_timings_event:
        events.append(
            {
                "at": "2026-12-19T10:00:05Z",
                "event": "run-startup-timings",
                "invocation_kind": "start",
                "startup_to_first_output_seconds": 0.75,
                "startup_to_first_execution_seconds": 4.25,
            }
        )
    events.append(
        {"at": updated_at, "event": "run-completed", "id6": id6, "position": 1}
    )
    _write_jsonl(run_dir / "events.jsonl", events)

    if with_outcomes:
        _write_json(
            run_dir / "outcomes" / f"01-{id6}.json",
            {
                "run_id": run_id,
                "position": 1,
                "attempt": 1,
                "disposition": "executed",
                "summary": f"Completed cleanly with {_FAKE_PROMPT_SECRET}",
                "files_changed": ["agent_workflows/run_analytics.py"],
                "tests": ["pytest"],
                "commits": ["1111111"],
                "starting_head": "0000000",
                "ending_head": "1111111",
                "pushed": False,
            },
        )

    if with_questions:
        _write_json(
            run_dir / "questions" / "q-mig-1.json",
            {
                "schema": "aw.question/v2",
                "question_id": "q-mig-1",
                "run_id": run_id,
                "item_position": 1,
                "artifact_id6": id6,
                "oq_id": "OQ-01",
                "action": "execute",
                "created_at": "2026-12-19T10:02:00Z",
                "status": "answered",
                "blocking": True,
                "gates_verdict": True,
                "fingerprint": "fp-mig-1",
                "artifact_hash": "ah-mig-1",
                "subject_and_purpose": f"Private question {_FAKE_PROMPT_SECRET}",
            },
        )
        _write_json(
            run_dir / "answers" / "q-mig-1.json",
            {
                "question_id": "q-mig-1",
                "answered_at": "2026-12-19T10:02:30Z",
                "answer": f"Private answer {_FAKE_PROMPT_SECRET}",
            },
        )

    if with_telemetry:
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
                    "wall_timestamp": "2026-12-19T10:05:00Z",
                    "duration_seconds": 240.0,
                    "probe_error_count": 0,
                    "resources": {
                        "process_cpu_seconds": 12.5,
                        "process_rss_bytes": 65536,
                        "load_average_1m": 0.4,
                        "memory_available_bytes": 1048576,
                    },
                }
            ],
        )

    if with_reports:
        (run_dir / "prompts").mkdir(exist_ok=True)
        (run_dir / "prompts" / f"01-{id6}-attempt-1.md").write_text(
            f"{_FAKE_PROMPT_SECRET}\n{_FAKE_ABS_HOME}\n",
            encoding="utf-8",
        )
        (run_dir / "execution-report.md").write_text("# report\n", encoding="utf-8")
        (run_dir / "decisions-and-questions.md").write_text(
            "# decisions\n", encoding="utf-8"
        )
        (run_dir / "lane-reports").mkdir(exist_ok=True)
        (run_dir / "lane-reports" / "01.md").write_text("# lane\n", encoding="utf-8")

    return run_dir


def _open_and_refresh(repo: Path) -> Any:
    meta_ctx = artifact_meta.legacy_context(repo)
    conn = artifact_meta.open_cache(
        Path(meta_ctx.logical_roots["records"]),
        Path(meta_ctx.logical_roots["state"]),
    )
    artifact_meta.refresh_run_index(conn, repo)
    return conn


# --------------------------------------------------------------------------------------
# V-01: SQLite run-record reader helpers on run_index and artifact_meta
# --------------------------------------------------------------------------------------


def test_load_indexed_run_bundle_and_list_runs_from_sqlite(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    runs_root = repo / ".aw" / "records" / "runs"

    _create_fixture_run(
        runs_root,
        "run-20261219T100000Z-1001",
        driver_id="oc_runipd",
        driver_file="oc_runipd.py",
        with_stored_usage=False,
        with_session_logs=True,
        with_startup_timings_in_state=True,
    )
    _create_fixture_run(
        runs_root,
        "run-20261219T110000Z-1002",
        driver_id="agy_runipd",
        driver_file="agy_runipd.py",
        created_at="2026-12-19T11:00:00Z",
        updated_at="2026-12-19T11:10:00Z",
        with_stored_usage=True,
        with_telemetry=False,
        with_reports=False,
    )

    conn = _open_and_refresh(repo)
    try:
        run_ids = artifact_meta.list_indexed_run_ids(conn)
        assert run_ids == [
            "run-20261219T100000Z-1001",
            "run-20261219T110000Z-1002",
        ]

        assert artifact_meta.load_indexed_run_bundle(conn, "run-missing") is None
        assert artifact_meta.load_indexed_runs(conn, run_ids=[]) == []

        bundle = artifact_meta.load_indexed_run_bundle(
            conn, "run-20261219T100000Z-1001"
        )
        assert bundle is not None
        assert bundle.run_id == "run-20261219T100000Z-1001"
        assert bundle.run["driver"] == "oc_runipd"
        assert bundle.run["host"] == "oc"
        assert bundle.run["options"]["model"] == "provider/test-model"
        assert (
            bundle.run["extra"]["startup_timings"]["startup_to_first_output_seconds"]
            == 1.25
        )

        assert len(bundle.items) == 1
        item = bundle.items[0]
        assert item["position"] == 1
        assert item["id6"] == "11bab-bob22"
        assert item["set_id"] == "migset"
        assert len(item["attempts"]) == 1
        assert item["attempts"][0]["attempt_no"] == 1
        assert isinstance(item["attempts"][0]["extra"], dict)

        assert [e["ordinal"] for e in bundle.events] == [1, 2, 3]
        assert bundle.events[0]["event"] == "run-created"
        assert isinstance(bundle.events[0]["payload"], dict)

        assert len(bundle.outcomes) == 1
        assert bundle.outcomes[0]["files_changed"] == [
            "agent_workflows/run_analytics.py"
        ]
        assert len(bundle.questions) == 1
        assert bundle.questions[0]["question_id"] == "q-mig-1"
        assert bundle.questions[0]["gates_verdict"] is True
        assert len(bundle.telemetry) == 1
        assert bundle.telemetry[0]["execution_id"] == "exec-1"
        assert len(bundle.turn_steps) == 2
        assert {s["turn_role"] for s in bundle.turn_steps} == {"execute", "verify"}

        assert bundle.file_roles["prompts"] is True
        assert bundle.file_roles["sessions"] is True
        assert bundle.file_roles["report"] is True
        assert bundle.file_roles["decisions"] is True
        assert bundle.file_roles["lane-report"] is True

        all_bundles = artifact_meta.load_indexed_runs(conn)
        assert [b.run_id for b in all_bundles] == run_ids

        subset = artifact_meta.load_indexed_runs(
            conn, run_ids=["run-20261219T110000Z-1002"]
        )
        assert [b.run_id for b in subset] == ["run-20261219T110000Z-1002"]
        assert subset[0].file_roles["prompts"] is False
        assert subset[0].file_roles["report"] is False
    finally:
        conn.close()


# --------------------------------------------------------------------------------------
# V-02: Output parity between direct build_run_facts and SQLite build_run_facts_from_index
# --------------------------------------------------------------------------------------


def test_build_run_facts_from_index_matches_direct_across_hosts_and_fallback(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    runs_root = repo / ".aw" / "records" / "runs"

    fixtures: list[tuple[str, str, dict[str, Any]]] = [
        (
            "run-20261219T100000Z-2001",
            "opencode",
            dict(
                driver_id="oc_runipd",
                driver_file="oc_runipd.py",
                with_stored_usage=True,
                with_telemetry=True,
                with_startup_timings_in_state=True,
            ),
        ),
        (
            "run-20261219T101000Z-2002",
            "agy",
            dict(
                driver_id="agy_runipd",
                driver_file="agy_runipd.py",
                with_stored_usage=False,
                with_session_logs=True,
                with_telemetry=False,
                with_startup_timings_event=True,
            ),
        ),
        (
            "run-20261219T102000Z-2003",
            "kiro",
            dict(
                driver_id="kiro_runipd",
                driver_file="kiro_runipd.py",
                with_stored_usage=True,
                with_telemetry=True,
                with_conservation_violation=True,
            ),
        ),
    ]

    run_dirs: dict[str, Path] = {}
    for run_id, _expected_host, kwargs in fixtures:
        run_dirs[run_id] = _create_fixture_run(runs_root, run_id, **kwargs)

    # Control assertion: raw fixture genuinely holds private canaries before projection.
    raw_state_text = (run_dirs["run-20261219T100000Z-2001"] / "state.json").read_text(
        encoding="utf-8"
    )
    assert _FAKE_ABS_HOME in raw_state_text
    assert _FAKE_SESSION_ID in raw_state_text

    conn = _open_and_refresh(repo)
    try:
        for run_id, expected_host, kwargs in fixtures:
            direct_rf = run_analytics.build_run_facts(run_dirs[run_id])
            indexed_rf = run_analytics.build_run_facts_from_index(
                conn, run_id, run_dir=run_dirs[run_id]
            )

            assert indexed_rf.inventory.host == expected_host
            assert direct_rf.inventory.host == expected_host
            assert indexed_rf.quality.is_complete == direct_rf.quality.is_complete
            assert indexed_rf.conservation_holds == direct_rf.conservation_holds
            assert [c.to_dict() for c in indexed_rf.conservation] == [
                c.to_dict() for c in direct_rf.conservation
            ]

            assert run_analytics.project_run_facts(
                indexed_rf
            ) == run_analytics.project_run_facts(direct_rf)

            direct_m, direct_e, direct_flags, _direct_warns = (
                run_analytics.build_cache_facts(run_dirs[run_id])
            )
            idx_m, idx_e, idx_flags, _idx_warns = (
                run_analytics.build_cache_facts_from_index(
                    conn, run_id, run_dir=run_dirs[run_id]
                )
            )

            assert idx_m == direct_m
            assert idx_e == direct_e
            assert idx_flags == direct_flags
            assert idx_m["host_kind"] == expected_host
            assert set(idx_m.keys()).issubset(set(run_analytics.PRODUCER_METRIC_KEYS))
            for ev in idx_e:
                assert set(ev.keys()).issubset(set(run_analytics.PRODUCER_EVENT_KEYS))

            # Verify no sensitive canary survived into projected facts.
            dumped = json.dumps({"m": idx_m, "e": idx_e, "f": idx_flags})
            assert _FAKE_ABS_HOME not in dumped
            assert _FAKE_SESSION_ID not in dumped
            assert _FAKE_PROMPT_SECRET not in dumped

            # Verify turn_steps fallback populated tokens and cost when state.json omitted them.
            if not kwargs["with_stored_usage"]:
                assert idx_m["cost"] == pytest.approx(0.50)
                assert idx_m["token_total"] == 380
                assert idx_m["tokens"]["input"] == 250
                assert idx_m["tokens"]["output"] == 100
                assert idx_m["tokens"]["cache"] == 20
                assert idx_m["tokens"]["reasoning"] == 10
                assert "no-telemetry" in idx_m.get("quality_flags", [])

            if kwargs.get("with_conservation_violation"):
                assert indexed_rf.conservation_holds is False
                assert "conservation-violation" in idx_flags
                assert "conservation-violation" in idx_m.get("quality_flags", [])

        # Missing run_id degrades safely without raising.
        missing_rf = run_analytics.build_run_facts_from_index(
            conn, "run-does-not-exist"
        )
        assert missing_rf.inventory.readable is False
        assert missing_rf.quality.is_complete is False
        assert "state-unreadable" in missing_rf.quality.warnings
    finally:
        conn.close()


def test_build_run_facts_from_index_matches_direct_multi_attempt_rounding_and_zero_tokens(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    runs_root = repo / ".aw" / "records" / "runs"
    run_id = "run-20261219T103000Z-2004"
    run_dir = _create_fixture_run(runs_root, run_id, with_stored_usage=True)

    # Replace queue with a 2-attempt item carrying 5-decimal costs and explicit zero token fields.
    state_path = run_dir / "state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["queue"][0]["attempts"] = [
        {
            "number": 1,
            "action": "execute",
            "model": "provider/test-model",
            "started_at": "2026-12-19T10:01:00Z",
            "ended_at": "2026-12-19T10:03:00Z",
            "disposition": "correction-required",
            "cost": 0.12344,
            "tokens": {
                "input": 100,
                "output": 20,
                "cache": 0,
                "reasoning": 0,
                "total": 120,
            },
        },
        {
            "number": 2,
            "action": "execute",
            "model": "provider/test-model",
            "started_at": "2026-12-19T10:04:00Z",
            "ended_at": "2026-12-19T10:06:00Z",
            "disposition": "executed",
            "cost": 0.12344,
            "tokens": {
                "input": 50,
                "output": 10,
                "cache": 0,
                "reasoning": 0,
                "total": 60,
            },
        },
    ]
    _write_json(state_path, state)

    conn = _open_and_refresh(repo)
    try:
        direct_rf = run_analytics.build_run_facts(run_dir)
        indexed_rf = run_analytics.build_run_facts_from_index(
            conn, run_id, run_dir=run_dir
        )
        assert run_analytics.project_run_facts(
            indexed_rf
        ) == run_analytics.project_run_facts(direct_rf)

        dm, de, df, _dw = run_analytics.build_cache_facts(run_dir)
        im, ie, if_, _iw = run_analytics.build_cache_facts_from_index(
            conn, run_id, run_dir=run_dir
        )
        assert im == dm
        assert ie == de
        assert if_ == df
        assert im["cost"] == 0.2469
        assert im["tokens"] == {"input": 150, "output": 30, "total": 180}
    finally:
        conn.close()


# --------------------------------------------------------------------------------------
# V-03: aw runs analyze SQLite migration, non-vacuous single-parser guard, coverage & flags
# --------------------------------------------------------------------------------------


def test_run_analyze_reads_canonical_runs_from_sqlite_without_reparsing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path)
    runs_root = repo / ".aw" / "records" / "runs"
    _create_fixture_run(
        runs_root,
        "run-20261219T100000Z-3001",
        driver_id="oc_runipd",
        driver_file="oc_runipd.py",
        with_startup_timings_in_state=True,
    )
    _create_fixture_run(
        runs_root,
        "run-20261219T101500Z-3002",
        driver_id="agy_runipd",
        driver_file="agy_runipd.py",
        with_stored_usage=False,
        with_session_logs=True,
    )

    # 1. Populate .aw/state/index.db ahead of time, with empty run_analytics_cache so
    #    update_cache cannot short-circuit with cache hits.
    conn = _open_and_refresh(repo)
    try:
        assert len(artifact_meta.list_indexed_run_ids(conn)) == 2
    finally:
        conn.close()

    cache_dir = run_analytics_cache.cache_root(repo)
    if cache_dir.is_dir():
        shutil.rmtree(cache_dir)

    # 2. Non-vacuous single-source guard: fail loudly if direct disk parsers are called.
    def _forbid_read_state(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError(
            "run_analytics_sources.read_state must not be called for indexed canonical runs"
        )

    def _forbid_iter_event_lines(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError(
            "run_analytics_sources.iter_event_lines must not be called for indexed canonical runs"
        )

    monkeypatch.setattr(run_analytics_sources, "read_state", _forbid_read_state)
    monkeypatch.setattr(
        run_analytics_sources, "iter_event_lines", _forbid_iter_event_lines
    )

    # Direct build_cache_facts_from_index succeeds under the guard.
    meta_ctx = artifact_meta.legacy_context(repo)
    conn2 = artifact_meta.open_cache(
        Path(meta_ctx.logical_roots["records"]),
        Path(meta_ctx.logical_roots["state"]),
    )
    try:
        m_facts, e_facts, q_flags, _warns = run_analytics.build_cache_facts_from_index(
            conn2, "run-20261219T100000Z-3001"
        )
        assert m_facts["host_kind"] == "opencode"
        assert len(e_facts) == 3
        assert "incomplete" not in q_flags
    finally:
        conn2.close()

    # End-to-end `aw runs analyze --json` succeeds under the guard and actually rebuilds.
    rc, out, err = _run_cli(repo, ["runs", "analyze", "--json"])
    assert rc == 0, out + err
    payload = json.loads(out)
    data = payload["data"]
    assert data["totals"]["total"] == 2
    assert data["totals"]["rebuild"] == 2
    assert data["totals"]["skip"] == 0
    assert data["runs_indexed"] == 2
    assert data["runs_root"] == ".aw/records/runs"
    assert data["coverage_status"] == "complete"
    assert "incomplete_runs" not in data

    # Verify analysis.json also carries coverage metadata.
    analysis_path = repo / data["report"]["analysis_json"]
    analysis_json = json.loads(analysis_path.read_text(encoding="utf-8"))
    assert analysis_json["runs_indexed"] == 2
    assert analysis_json["runs_root"] == ".aw/records/runs"
    assert analysis_json["coverage_status"] == "complete"


def test_run_analyze_empty_runs_root_discloses_unknown_coverage(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    rc, out, err = _run_cli(repo, ["runs", "analyze", "--json"])
    assert rc == 0, out + err
    payload = json.loads(out)
    data = payload["data"]
    assert data["runs_indexed"] == 0
    assert data["runs_root"] == ".aw/records/runs"
    assert data["coverage_status"] == "unknown"
    assert "never ran" not in out.lower()

    analysis_path = repo / data["report"]["analysis_json"]
    analysis_json = json.loads(analysis_path.read_text(encoding="utf-8"))
    assert analysis_json["runs_indexed"] == 0
    assert analysis_json["coverage_status"] == "unknown"
    assert analysis_json["runs_root"] == ".aw/records/runs"


def test_run_analyze_preserves_rebuild_date_window_extra_dirs_and_incomplete_isolation(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    runs_root = repo / ".aw" / "records" / "runs"

    _create_fixture_run(
        runs_root,
        "run-20261210T100000Z-4001",
        created_at="2026-12-10T10:00:00Z",
        updated_at="2026-12-10T10:05:00Z",
    )
    _create_fixture_run(
        runs_root,
        "run-20261219T100000Z-4002",
        created_at="2026-12-19T10:00:00Z",
        updated_at="2026-12-19T10:05:00Z",
    )

    # External --runs-dir run outside canonical runs_root.
    ext_runs = (tmp_path / "external-runs").resolve()
    _create_fixture_run(
        ext_runs,
        "run-20261219T120000Z-4003",
        driver_id="kiro_runipd",
        driver_file="kiro_runipd.py",
        created_at="2026-12-19T12:00:00Z",
        updated_at="2026-12-19T12:05:00Z",
    )

    # Date window selects only 2026-12-19 canonical run.
    rc_win, out_win, err_win = _run_cli(
        repo,
        [
            "runs",
            "analyze",
            "--since",
            "2026-12-18",
            "--until",
            "2026-12-20",
            "--json",
        ],
    )
    assert rc_win == 0, out_win + err_win
    win_data = json.loads(out_win)["data"]
    assert win_data["totals"]["total"] == 1
    assert win_data["runs_indexed"] == 2
    assert win_data["coverage_status"] == "complete"

    # --rebuild forces re-indexing and cache rebuild, and --runs-dir includes external run.
    rc_reb, out_reb, err_reb = _run_cli(
        repo,
        [
            "runs",
            "analyze",
            "--rebuild",
            "--runs-dir",
            str(ext_runs),
            "--keep-snapshot",
            "snap-mig",
            "--json",
        ],
    )
    assert rc_reb == 0, out_reb + err_reb
    reb_data = json.loads(out_reb)["data"]
    assert reb_data["totals"]["total"] == 3
    assert reb_data["totals"]["rebuild"] == 3
    assert reb_data["extra_runs_dirs"] == 1
    assert reb_data["runs_indexed"] == 2
    assert reb_data["coverage_status"] == "complete"

    snap_analysis = Path(reb_data["snapshot"]["directory"]) / "analysis.json"
    snap_json = json.loads(snap_analysis.read_text(encoding="utf-8"))
    assert snap_json["runs_indexed"] == 2
    assert snap_json["coverage_status"] == "complete"

    # Damaged canonical run is isolated into incomplete_runs while healthy runs remain indexed.
    bad_run = runs_root / "run-20261220T100000Z-bad1"
    bad_run.mkdir(parents=True)
    (bad_run / "state.json").write_text("{corrupt json", encoding="utf-8")

    rc_bad, out_bad, err_bad = _run_cli(repo, ["runs", "analyze", "--json"])
    assert rc_bad == 1, out_bad + err_bad
    bad_data = json.loads(out_bad)["data"]
    assert bad_data["totals"]["skip"] == 1
    assert bad_data["runs_indexed"] == 2
    assert bad_data["coverage_status"] == "incomplete"
    inc_ids = [r["run_id"] for r in bad_data.get("incomplete_runs", [])]
    assert "run-20261220T100000Z-bad1" in inc_ids


# --------------------------------------------------------------------------------------
# V-04: End-to-end aw runs analyze + aw runs query across all views
# --------------------------------------------------------------------------------------


def test_run_analyze_and_all_query_views_end_to_end(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    runs_root = repo / ".aw" / "records" / "runs"

    _create_fixture_run(
        runs_root,
        "run-20261219T100000Z-5001",
        driver_id="oc_runipd",
        driver_file="oc_runipd.py",
        with_startup_timings_in_state=True,
    )
    _create_fixture_run(
        runs_root,
        "run-20261219T110000Z-5002",
        driver_id="agy_runipd",
        driver_file="agy_runipd.py",
        created_at="2026-12-19T11:00:00Z",
        updated_at="2026-12-19T11:10:00Z",
        with_stored_usage=False,
        with_session_logs=True,
    )
    _create_fixture_run(
        runs_root,
        "run-20261219T120000Z-5003",
        driver_id="kiro_runipd",
        driver_file="kiro_runipd.py",
        created_at="2026-12-19T12:00:00Z",
        updated_at="2026-12-19T12:10:00Z",
    )

    rc_a, out_a, err_a = _run_cli(repo, ["runs", "analyze", "--json"])
    assert rc_a == 0, out_a + err_a
    a_data = json.loads(out_a)["data"]
    assert a_data["totals"]["total"] == 3
    assert a_data["runs_indexed"] == 3

    for view in (
        "overview",
        "metrics",
        "distributions",
        "slices",
        "findings",
        "data-quality",
        "cache-status",
    ):
        query_argv = ["runs", "query", view, "--json"]
        if view == "slices":
            query_argv = [
                "runs",
                "query",
                "slices",
                "--group-by",
                "host_kind",
                "--json",
            ]
        rc_q, out_q, err_q = _run_cli(repo, query_argv)
        assert rc_q == 0, f"{view}: {out_q}{err_q}"
        q_payload = json.loads(out_q)
        assert q_payload["exit_code"] == 0, view
        assert _FAKE_ABS_HOME not in out_q, view
        assert _FAKE_SESSION_ID not in out_q, view
        assert _FAKE_PROMPT_SECRET not in out_q, view

        if view == "overview":
            assert q_payload["data"]["payload"]["cached_runs"] == 3
        elif view == "cache-status":
            assert q_payload["data"]["payload"]["cached_runs"] == 3
            assert q_payload["data"]["payload"]["unreadable_entries"] == 0
        elif view == "slices":
            groups = {r.get("host_kind") for r in q_payload["data"]["rows"]}
            assert groups == {"opencode", "agy", "kiro"}
