"""Behavioral tests for all nine SQLite run-index tables and turn_steps parity (spec 54kat-nex28, IPD 34mub-ses61)."""

from __future__ import annotations

from decimal import Decimal
import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import artifact_meta as meta
from agent_workflows import question_inbox
from agent_workflows import run_analytics_telemetry as telemetry_mod
from agent_workflows import run_index
from agent_workflows import runner_shared

pytestmark = pytest.mark.core


def _init_repo_and_cache(
    tmp_path: Path,
) -> tuple[Path, Path, Path, sqlite3.Connection]:
    repo = tmp_path / "repo"
    records_root = repo / ".aw" / "records"
    state_root = repo / ".aw" / "state"
    runs_root = records_root / "runs"
    records_root.mkdir(parents=True)
    state_root.mkdir(parents=True)
    conn = meta.open_cache(records_root, state_root)
    return repo, runs_root, state_root, conn


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(json.dumps(rec) + "\n" for rec in records)
    path.write_text(body, encoding="utf-8")


def _base_state(
    run_id: str,
    repo: Path,
    *,
    queue: list[dict[str, Any]],
    driver: dict[str, Any] | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    state: dict[str, Any] = {
        "schema_version": 1,
        "run_id": run_id,
        "repo": str(repo),
        "created_at": "2026-12-19T10:00:00Z",
        "updated_at": "2026-12-19T10:20:00Z",
        "driver": driver
        if driver is not None
        else {
            "id": "oc_runipd",
            "path": "/external/driver/oc_runipd.py",
            "sha256": "aa" * 32,
        },
        "selectors": ["runindex"],
        "options": {"dry_run": False, "max_attempts": 2},
        "run_order": "dependency-depth",
        "driver_restarts": 0,
        "git": {"commit": "abc1234", "aw_version": "2.0.0", "dirty": False},
        "manifest": str(repo / ".aw" / "records" / "runs" / run_id / "manifest.json"),
        "manifest_sha256": "11" * 32,
        "runbook": str(repo / ".aw" / "records" / "runs" / run_id / "runbook.md"),
        "runbook_sha256": "22" * 32,
        "host_capabilities": {"isolate_worktree": True},
        "queue": queue,
    }
    if extra:
        state.update(extra)
    return state


def test_run_outcomes_flat_fallback_attempt_scoped_precedence_and_summary_digest(
    tmp_path: Path,
) -> None:
    repo, runs_root, _state_root, conn = _init_repo_and_cache(tmp_path)
    try:
        run_id = "run-20261219T100000Z-101"
        run_dir = runs_root / run_id
        sub_exec_path = (
            run_dir / "submissions" / "02-57faf-dun31" / "attempt-1" / "outcome.json"
        )
        sub_verify_path = (
            run_dir
            / "submissions"
            / "02-57faf-dun31"
            / "attempt-1"
            / "outcome-verification.json"
        )

        state = _base_state(
            run_id,
            repo,
            queue=[
                {
                    "position": 1,
                    "id6": "34mub-ses61",
                    "action": "execute",
                    "status": "executed",
                    "attempts": [
                        {"number": 1, "disposition": "partial"},
                        {"number": 2, "disposition": "executed"},
                    ],
                },
                {
                    "position": 2,
                    "id6": "57faf-dun31",
                    "action": "execute",
                    "status": "executed",
                    "attempts": [
                        {
                            "number": 1,
                            "disposition": "partial",
                            "outcome_path": "submissions/02-57faf-dun31/attempt-1/outcome.json",
                            "verify_outcome_path": "submissions/02-57faf-dun31/attempt-1/outcome-verification.json",
                        },
                        {"number": 2, "disposition": "executed"},
                    ],
                },
                {
                    "position": 3,
                    "id6": "79yus-tak74",
                    "action": "execute",
                    "status": "executed",
                    "attempts": [],
                },
            ],
        )
        _write_json(run_dir / "state.json", state)

        # Item 1: attempt-1 explicit + flat legacy files falling back to attempt 2.
        exec_summary_a1 = "Attempt 1 summary text that must be digested, never copied."
        exec_summary_a2 = "Attempt 2 legacy flat execute summary prose."
        verify_summary_a2 = "Verify outcome prose with details."
        _write_json(
            run_dir / "outcomes" / "01-34mub-ses61-attempt-1.json",
            {
                "disposition": "partial",
                "summary": exec_summary_a1,
                "files_changed": [
                    str(repo / "agent_workflows" / "run_index.py"),
                    "/external/secret/outside.py",
                ],
                "tests": ["pytest tests/test_run_index_core.py"],
                "commits": ["111aaa"],
                "starting_head": "000000",
                "ending_head": "111aaa",
                "pushed": False,
                "corrections_made": 1,
                "custom_outcome_field": "attempt1-extra",
            },
        )
        _write_json(
            run_dir / "outcomes" / "01-34mub-ses61.json",
            {
                "disposition": "executed",
                "summary": exec_summary_a2,
                "files_changed": ["agent_workflows/run_index.py"],
                "tests": ["pytest tests/test_run_index_tables.py"],
                "commits": ["222bbb"],
                "starting_head": "111aaa",
                "ending_head": "222bbb",
                "pushed": True,
                "corrections_made": ["fix-a", "fix-b"],
                "schema_version": 1,
            },
        )
        _write_json(
            run_dir / "outcomes" / "01-34mub-ses61-verification.json",
            {
                "disposition": "verified",
                "summary": verify_summary_a2,
                "verdict": "VERIFIED",
                "corrections_made": 0,
                "pushed": False,
            },
        )

        # Item 2: attempt-1 via submission paths + attempt-2 explicit taking precedence over flat.
        _write_json(
            sub_exec_path,
            {
                "disposition": "partial",
                "summary": "",
                "files_changed": ["agent_workflows/run_index.py"],
                "pushed": False,
            },
        )
        _write_json(
            sub_verify_path,
            {
                "verdict": "CORRECTION_REQUIRED",
                "corrections_made": 2,
                "pushed": False,
            },
        )
        _write_json(
            run_dir / "outcomes" / "02-57faf-dun31.json",
            {
                "disposition": "partial",
                "summary": "Flat file should lose to attempt-scoped file.",
                "ending_head": "flat-head",
            },
        )
        _write_json(
            run_dir / "outcomes" / "02-57faf-dun31-attempt-2.json",
            {
                "disposition": "executed",
                "ending_head": "scoped-head",
                "pushed": False,
            },
        )
        _write_json(
            run_dir / "outcomes" / "02-57faf-dun31-attempt-2-verification.json",
            {
                "verdict": "BLOCKED",
                "pushed": False,
            },
        )

        # Item 3: no recorded attempts -> legacy flat file falls back to attempt_no = 1.
        _write_json(
            run_dir / "outcomes" / "03-79yus-tak74.json",
            {
                "disposition": "executed",
                "pushed": False,
            },
        )

        # Sibling run with malformed outcome JSON -> isolated in incomplete_runs.
        bad_run_id = "run-20261219T100100Z-badout"
        _write_json(
            runs_root / bad_run_id / "state.json",
            _base_state(
                bad_run_id,
                repo,
                queue=[
                    {
                        "position": 1,
                        "id6": "87nuf-yiz96",
                        "action": "execute",
                        "status": "executed",
                        "attempts": [{"number": 1, "disposition": "executed"}],
                    }
                ],
            ),
        )
        bad_out = runs_root / bad_run_id / "outcomes" / "01-87nuf-yiz96.json"
        bad_out.parent.mkdir(parents=True, exist_ok=True)
        bad_out.write_text("{corrupt outcome json", encoding="utf-8")

        res = run_index.refresh_run_index(conn, repo)
        assert res.runs_indexed == 1
        assert [inc.run_id for inc in res.incomplete_runs] == [bad_run_id]

        rows = {
            (r[0], r[1], r[2]): r[3:]
            for r in conn.execute(
                "SELECT item_position, attempt_no, outcome_role, disposition, "
                "summary_digest, files_changed_json, tests_json, commits_json, "
                "starting_head, ending_head, pushed, verdict, corrections_made, extra_json "
                "FROM run_outcomes WHERE run_id = ?",
                (run_id,),
            ).fetchall()
        }

        # Item 1 attempt 1 (attempt-scoped execute)
        r11 = rows[(1, 1, "execute")]
        assert r11[0] == "partial"
        assert r11[1] == hashlib.sha256(exec_summary_a1.encode("utf-8")).hexdigest()
        assert json.loads(r11[2]) == ["agent_workflows/run_index.py"]
        assert json.loads(r11[3]) == ["pytest tests/test_run_index_core.py"]
        assert json.loads(r11[4]) == ["111aaa"]
        assert r11[5] == "000000"
        assert r11[6] == "111aaa"
        assert r11[7] == 0
        assert r11[8] is None
        assert r11[9] == 1
        assert json.loads(r11[10])["custom_outcome_field"] == "attempt1-extra"
        assert exec_summary_a1 not in r11[10]

        # Item 1 attempt 2 (flat legacy fallback to last attempt = 2)
        r12 = rows[(1, 2, "execute")]
        assert r12[0] == "executed"
        assert r12[1] == hashlib.sha256(exec_summary_a2.encode("utf-8")).hexdigest()
        assert r12[7] == 1
        assert r12[9] == 2
        assert exec_summary_a2 not in r12[10]

        r12v = rows[(1, 2, "verify")]
        assert r12v[1] == hashlib.sha256(verify_summary_a2.encode("utf-8")).hexdigest()
        assert r12v[8] == "VERIFIED"
        assert r12v[9] == 0
        assert verify_summary_a2 not in r12v[10]

        # Item 2 attempt 1 (submission paths) & attempt 2 (attempt-scoped precedence over flat)
        assert rows[(2, 1, "execute")][0] == "partial"
        assert rows[(2, 1, "execute")][1] is None  # empty summary -> NULL
        assert rows[(2, 1, "verify")][8] == "CORRECTION_REQUIRED"
        assert rows[(2, 1, "verify")][9] == 2
        assert rows[(2, 2, "execute")][0] == "executed"
        assert rows[(2, 2, "execute")][6] == "scoped-head"
        assert rows[(2, 2, "verify")][8] == "BLOCKED"

        # Item 3 (no recorded attempts -> fallback attempt_no = 1)
        assert rows[(3, 1, "execute")][0] == "executed"
        assert rows[(3, 1, "execute")][1] is None
    finally:
        conn.close()


def test_run_questions_v1_and_v2_statuses_gates_verdict_and_isolation(
    tmp_path: Path,
) -> None:
    repo, runs_root, _state_root, conn = _init_repo_and_cache(tmp_path)
    try:
        run_id = "run-20261219T101000Z-102"
        run_dir = runs_root / run_id
        _write_json(
            run_dir / "state.json",
            _base_state(
                run_id,
                repo,
                queue=[
                    {
                        "position": 1,
                        "id6": "34mub-ses61",
                        "action": "execute",
                        "status": "executed",
                        "attempts": [{"number": 1, "disposition": "executed"}],
                    }
                ],
            ),
        )

        # 1. aw.question/v1 open, gates_verdict=False, no answer.
        _write_json(
            run_dir / "questions" / "01-34mub-ses61-a1-q1.json",
            {
                "schema": "aw.question/v1",
                "question_id": "01-34mub-ses61-a1-q1",
                "artifact_id6": "34mub-ses61",
                "oq_id": "OQ-01",
                "action": "execute",
                "created_at": "2026-12-19T10:11:00Z",
                "status": "open",
                "gates_verdict": False,
                "fingerprint": "fp-v1-open",
                "artifact_hash": "hash-1",
                "artifact_path": str(
                    repo / ".aw" / "records" / "plans" / "pending" / "p1.ipd.md"
                ),
                "text": "V1_QUESTION_PROSE_NEVER_COPY",
                "options": ["V1_OPT_A", "V1_OPT_B"],
                "option_details": ["V1_DETAIL_A", "V1_DETAIL_B"],
                "recommendation": "V1_REC_TEXT",
                "uncertainty": "V1_UNCERTAINTY",
                "evidence": ["V1_EVIDENCE_1"],
            },
        )

        # 2. aw.question/v1 marked open on question file, with matching answer -> derived answered.
        _write_json(
            run_dir / "questions" / "01-34mub-ses61-a1-q2.json",
            {
                "schema": "aw.question/v1",
                "question_id": "01-34mub-ses61-a1-q2",
                "position": 1,
                "artifact_id6": "34mub-ses61",
                "oq_id": "OQ-02",
                "action": "execute",
                "created_at": "2026-12-19T10:12:00Z",
                "status": "open",
                "gates_verdict": True,
                "fingerprint": "fp-v1-ans",
                "artifact_hash": "hash-2",
                "artifact_path": "/external/path/outside/plan.ipd.md",
                "text": "V1_ANSWERED_QUESTION_PROSE",
            },
        )
        _write_json(
            run_dir / "answers" / "01-34mub-ses61-a1-q2.json",
            {
                "schema": "aw.answer/v1",
                "question_id": "01-34mub-ses61-a1-q2",
                "answer": "V1_HUMAN_ANSWER_PROSE",
                "previous_answer": "V1_PREV_ANSWER_PROSE",
                "sender": "SECRET_HUMAN_HANDLE",
                "choice": 0,
                "actor": "human",
                "channel": "cli",
                "artifact_hash": "hash-2",
                "answered_at": "2026-12-19T10:13:00Z",
            },
        )

        # 3. aw.question/v2 stale, blocking=False, no answer.
        _write_json(
            run_dir / "questions" / "01-34mub-ses61-a1-q3.json",
            {
                "schema": "aw.question/v2",
                "question_id": "01-34mub-ses61-a1-q3",
                "qid": "01-34mub-ses61-a1-q3",
                "position": 1,
                "artifact_id6": "34mub-ses61",
                "artifact_id": "34mub-ses61",
                "set_id": "runindex",
                "question_kind": "choice",
                "oq_id": "OQ-03",
                "action": "review",
                "created_at": "2026-12-19T10:14:00Z",
                "status": "stale",
                "blocking": False,
                "fingerprint": "fp-v2-stale",
                "artifact_hash": "hash-3",
                "subject_and_purpose": "V2_SUBJECT_PROSE",
                "options": [
                    {"label": "V2_LABEL_1", "description": "V2_DESC_1"},
                    {"label": "V2_LABEL_2", "description": "V2_DESC_2"},
                ],
                "recommendation": None,
                "recommendation_strength": "none",
                "recommendation_absence_reason": "V2_NO_REC_REASON",
                "evidence": [],
                "evidence_none_reason": "V2_NO_EVIDENCE_REASON",
                "uncertainty": "V2_UNCERTAINTY_TEXT",
                "artifact_summary": "V2_ARTIFACT_SUMMARY_TEXT",
            },
        )

        # 4. aw.question/v2 answered, blocking=True, matching answer.
        _write_json(
            run_dir / "questions" / "01-34mub-ses61-a1-q4.json",
            {
                "schema": "aw.question/v2",
                "question_id": "01-34mub-ses61-a1-q4",
                "qid": "01-34mub-ses61-a1-q4",
                "position": 1,
                "artifact_id6": "34mub-ses61",
                "oq_id": "OQ-04",
                "action": "execute",
                "created_at": "2026-12-19T10:15:00Z",
                "status": "answered",
                "blocking": True,
                "fingerprint": "fp-v2-ans",
                "artifact_hash": "hash-4",
                "subject_and_purpose": "V2_BLOCKING_SUBJECT",
                "options": [
                    {"label": "V2_BLK_L1", "description": "V2_BLK_D1"},
                    {"label": "V2_BLK_L2", "description": "V2_BLK_D2"},
                ],
                "recommendation": {
                    "option": 1,
                    "reason": "V2_REC_REASON_PROSE",
                    "strength": "strong",
                },
                "evidence": ["V2_EVIDENCE_PROSE"],
            },
        )
        _write_json(
            run_dir / "answers" / "01-34mub-ses61-a1-q4.json",
            {
                "schema": "aw.answer/v1",
                "question_id": "01-34mub-ses61-a1-q4",
                "answer": "V2_ANSWER_PROSE",
                "sender": "SECRET_V2_SENDER",
                "choice": 1,
                "actor": "human",
                "channel": "cli",
                "answered_at": "2026-12-19T10:16:00Z",
            },
        )

        # Corrupt question and invalid status sibling runs -> isolated.
        bad_q_run = "run-20261219T101100Z-badq"
        _write_json(
            runs_root / bad_q_run / "state.json",
            _base_state(bad_q_run, repo, queue=[]),
        )
        bad_q_path = runs_root / bad_q_run / "questions" / "01-34mub-ses61-a1-q1.json"
        bad_q_path.parent.mkdir(parents=True, exist_ok=True)
        bad_q_path.write_text("{truncated question", encoding="utf-8")

        bad_status_run = "run-20261219T101200Z-badstatus"
        _write_json(
            runs_root / bad_status_run / "state.json",
            _base_state(bad_status_run, repo, queue=[]),
        )
        _write_json(
            runs_root / bad_status_run / "questions" / "01-34mub-ses61-a1-q1.json",
            {
                "question_id": "01-34mub-ses61-a1-q1",
                "status": "not-a-valid-status",
            },
        )

        res = run_index.refresh_run_index(conn, repo)
        assert res.runs_indexed == 1
        assert {inc.run_id for inc in res.incomplete_runs} == {
            bad_q_run,
            bad_status_run,
        }

        q_rows = {
            r[0]: r[1:]
            for r in conn.execute(
                "SELECT question_id, item_position, id6, oq_id, action, created_at, "
                "answered_at, status, gates_verdict, fingerprint, artifact_hash, extra_json "
                "FROM run_questions WHERE run_id = ?",
                (run_id,),
            ).fetchall()
        }
        assert len(q_rows) == 4
        for qid, row in q_rows.items():
            assert row[6] in question_inbox.VALID_QUESTION_STATUSES
            assert row[7] in (0, 1)

        # q1: v1 open, gates_verdict=0, answered_at=None, relative artifact_path preserved.
        q1 = q_rows["01-34mub-ses61-a1-q1"]
        assert q1[0] == 1
        assert q1[1] == "34mub-ses61"
        assert q1[2] == "OQ-01"
        assert q1[5] is None
        assert q1[6] == "open"
        assert q1[7] == 0
        q1_extra = json.loads(q1[10])
        assert q1_extra["artifact_path"] == ".aw/records/plans/pending/p1.ipd.md"

        # q2: v1 open -> answered via answer file, gates_verdict=1, external artifact_path dropped.
        q2 = q_rows["01-34mub-ses61-a1-q2"]
        assert q2[5] == "2026-12-19T10:13:00Z"
        assert q2[6] == "answered"
        assert q2[7] == 1
        q2_extra = json.loads(q2[10])
        assert "artifact_path" not in q2_extra
        assert q2_extra["answer_meta"]["channel"] == "cli"
        assert q2_extra["answer_meta"]["choice"] == 0

        # q3: v2 stale, blocking=False -> gates_verdict=0, answered_at=None.
        q3 = q_rows["01-34mub-ses61-a1-q3"]
        assert q3[5] is None
        assert q3[6] == "stale"
        assert q3[7] == 0

        # q4: v2 answered, blocking=True -> gates_verdict=1, answered_at set.
        q4 = q_rows["01-34mub-ses61-a1-q4"]
        assert q4[5] == "2026-12-19T10:16:00Z"
        assert q4[6] == "answered"
        assert q4[7] == 1

        # Confirm zero prose or identity strings leaked into any run_questions cell.
        dumped = "\n".join(str(row) for row in q_rows.values())
        for forbidden in (
            "V1_QUESTION_PROSE_NEVER_COPY",
            "V1_OPT_A",
            "V1_DETAIL_A",
            "V1_REC_TEXT",
            "V1_UNCERTAINTY",
            "V1_EVIDENCE_1",
            "V1_ANSWERED_QUESTION_PROSE",
            "V1_HUMAN_ANSWER_PROSE",
            "V1_PREV_ANSWER_PROSE",
            "SECRET_HUMAN_HANDLE",
            "V2_SUBJECT_PROSE",
            "V2_LABEL_1",
            "V2_DESC_1",
            "V2_NO_REC_REASON",
            "V2_NO_EVIDENCE_REASON",
            "V2_UNCERTAINTY_TEXT",
            "V2_ARTIFACT_SUMMARY_TEXT",
            "V2_BLOCKING_SUBJECT",
            "V2_BLK_L1",
            "V2_BLK_D1",
            "V2_REC_REASON_PROSE",
            "V2_EVIDENCE_PROSE",
            "V2_ANSWER_PROSE",
            "SECRET_V2_SENDER",
        ):
            assert forbidden not in dumped
    finally:
        conn.close()


def test_run_telemetry_allowlists_phases_sample_skip_and_isolation(
    tmp_path: Path,
) -> None:
    repo, runs_root, _state_root, conn = _init_repo_and_cache(tmp_path)
    try:
        run_id = "run-20261219T102000Z-103"
        run_dir = runs_root / run_id
        _write_json(
            run_dir / "state.json",
            _base_state(run_id, repo, queue=[]),
        )

        # Write execute phase events under telemetry/exec.jsonl (with multiple sample records)
        # and validate phase events under top-level telemetry.jsonl.
        _write_jsonl(
            run_dir / "telemetry" / "exec.jsonl",
            [
                {
                    "schema_version": 1,
                    "event_kind": "start",
                    "sequence": 1,
                    "execution_id": "exec-01",
                    "run_id": run_id,
                    "phase": "execute",
                    "position": 1,
                    "attempt": 1,
                    "host": "opencode",
                    "model": "provider/model-a",
                    "node_id": "node:0123456789abcdef",
                    "wall_timestamp": "2026-12-19T10:20:00Z",
                    "monotonic_offset_seconds": 0.0,
                    "probe_error_count": 0,
                    "unallowlisted_top_key": "DROP_TOP_SECRET",
                    "resources": {
                        "cpu_logical_count": 8,
                        "process_cpu_seconds": 0.5,
                        "process_rss_bytes": 104857600,
                        "load_average_1m": 1.25,
                        "memory_available_bytes": 8589934592,
                        "raw_hostname": "DROP_RES_HOSTNAME",
                        "mount_point": "/mnt/secret",
                    },
                    "accelerators": [
                        {
                            "vendor": "nvidia",
                            "name": "RTX 4090",
                            "driver_version": "550.54",
                            "memory_total_mib": 24576,
                            "serial_number": "DROP_GPU_SERIAL",
                            "uuid": "DROP_GPU_UUID",
                        }
                    ],
                },
                {
                    "schema_version": 1,
                    "event_kind": "sample",
                    "sequence": 2,
                    "execution_id": "exec-01",
                    "phase": "execute",
                    "position": 1,
                    "attempt": 1,
                    "wall_timestamp": "2026-12-19T10:20:05Z",
                    "monotonic_offset_seconds": 5.0,
                },
                {
                    "schema_version": 1,
                    "event_kind": "sample",
                    "sequence": 3,
                    "execution_id": "exec-01",
                    "phase": "execute",
                    "position": 1,
                    "attempt": 1,
                    "wall_timestamp": "2026-12-19T10:20:10Z",
                    "monotonic_offset_seconds": 10.0,
                },
                {
                    "schema_version": 1,
                    "event_kind": "end",
                    "sequence": 4,
                    "execution_id": "exec-01",
                    "run_id": run_id,
                    "phase": "execute",
                    "position": 1,
                    "attempt": 1,
                    "wall_timestamp": "2026-12-19T10:20:15Z",
                    "monotonic_offset_seconds": 15.0,
                    "duration_seconds": 15.0,
                    "probe_error_count": 1,
                    "resources": {
                        "process_cpu_seconds": 4.2,
                        "process_rss_bytes": 209715200,
                        "load_average_1m": 2.0,
                        "memory_available_bytes": 8000000000,
                    },
                },
            ],
        )
        _write_jsonl(
            run_dir / "telemetry.jsonl",
            [
                {
                    "schema_version": 1,
                    "event_kind": "start",
                    "execution_id": "val-01",
                    "phase": "validate",
                    "position": 1,
                    "attempt": 1,
                    "wall_timestamp": "2026-12-19T10:21:00Z",
                    "monotonic_offset_seconds": 0.0,
                },
                {
                    "schema_version": 1,
                    "event_kind": "end",
                    "execution_id": "val-01",
                    "phase": "validate",
                    "position": 1,
                    "attempt": 1,
                    "wall_timestamp": "2026-12-19T10:21:12Z",
                    "monotonic_offset_seconds": 12.0,
                    "duration_seconds": 12.0,
                    "probe_error_count": 0,
                },
            ],
        )

        # Sibling run with malformed telemetry JSONL -> isolated.
        bad_tel_run = "run-20261219T102200Z-badtel"
        _write_json(
            runs_root / bad_tel_run / "state.json",
            _base_state(bad_tel_run, repo, queue=[]),
        )
        (runs_root / bad_tel_run / "telemetry.jsonl").write_text(
            "{corrupt telemetry line\n", encoding="utf-8"
        )

        res = run_index.refresh_run_index(conn, repo)
        assert res.runs_indexed == 1
        assert [inc.run_id for inc in res.incomplete_runs] == [bad_tel_run]

        rows = {
            (r[0], r[1]): r[2:]
            for r in conn.execute(
                "SELECT execution_id, event_kind, phase, item_position, attempt_no, at, "
                "duration_seconds, cpu_seconds, rss_bytes, load_1m, memory_available_bytes, "
                "probe_error_count, extra_json FROM run_telemetry WHERE run_id = ?",
                (run_id,),
            ).fetchall()
        }
        assert set(rows.keys()) == {
            ("exec-01", "start"),
            ("exec-01", "end"),
            ("val-01", "start"),
            ("val-01", "end"),
        }

        exec_start = rows[("exec-01", "start")]
        assert exec_start[0] == "execute"
        assert exec_start[1] == 1
        assert exec_start[2] == 1
        assert exec_start[3] == "2026-12-19T10:20:00Z"
        assert exec_start[5] == pytest.approx(0.5)
        assert exec_start[6] == 104857600
        assert exec_start[7] == pytest.approx(1.25)
        assert exec_start[8] == 8589934592
        assert exec_start[9] == 0

        extra_start = json.loads(exec_start[10])
        assert set(extra_start.keys()).issubset(telemetry_mod.ALLOWED_FIELDS)
        assert set(extra_start["resources"].keys()).issubset(
            telemetry_mod.ALLOWED_RESOURCE_FIELDS
        )
        assert set(extra_start["accelerators"][0].keys()).issubset(
            telemetry_mod.ALLOWED_ACCELERATOR_FIELDS
        )
        assert extra_start["resources"]["cpu_logical_count"] == 8
        assert extra_start["accelerators"][0]["vendor"] == "nvidia"
        assert "unallowlisted_top_key" not in extra_start
        assert "raw_hostname" not in extra_start["resources"]
        assert "mount_point" not in extra_start["resources"]
        assert "serial_number" not in extra_start["accelerators"][0]
        assert "uuid" not in extra_start["accelerators"][0]

        exec_end = rows[("exec-01", "end")]
        assert exec_end[4] == pytest.approx(15.0)
        assert exec_end[9] == 1

        val_end = rows[("val-01", "end")]
        assert val_end[0] == "validate"
        assert val_end[4] == pytest.approx(12.0)
    finally:
        conn.close()


def test_turn_steps_parity_across_hosts_dedup_roles_aw_item_tokens_and_cost(
    tmp_path: Path,
) -> None:
    # Verify canonical decimal formatting directly.
    assert run_index.format_canonical_decimal(5e-05) == "0.00005"
    assert run_index.format_canonical_decimal(1.50) == "1.5"
    assert run_index.format_canonical_decimal("1.5000") == "1.5"
    assert run_index.format_canonical_decimal(0.0) == "0"
    assert run_index.format_canonical_decimal(100.0) == "100"
    assert run_index.format_canonical_decimal(Decimal("1E-7")) == "0.0000001"
    assert run_index.format_canonical_decimal(None) is None

    repo, runs_root, _state_root, conn = _init_repo_and_cache(tmp_path)
    try:
        run_id = "run-20261219T103000Z-104"
        run_dir = runs_root / run_id
        state = _base_state(
            run_id,
            repo,
            queue=[
                {
                    "position": 1,
                    "id6": "34mub-ses61",
                    "action": "execute",
                    "status": "executed",
                    "attempts": [{"number": 1, "disposition": "executed"}],
                },
                {
                    "position": 2,
                    "id6": "57faf-dun31",
                    "action": "review",
                    "status": "executed",
                    "attempts": [{"number": 1, "disposition": "executed"}],
                },
                {
                    "position": 3,
                    "id6": "79yus-tak74",
                    "action": "execute",
                    "status": "executed",
                    "attempts": [{"number": 1, "disposition": "executed"}],
                },
                {
                    "position": 4,
                    "id6": "28sut-fag42",
                    "action": "produce",
                    "status": "executed",
                    "attempts": [{"number": 1, "disposition": "executed"}],
                },
            ],
        )
        _write_json(run_dir / "state.json", state)

        # 1. OpenCode session: pre-marker unattributed, AW-ITEM E-01, fenced E-99 ignored,
        # AW-REVIEW ignored, V-01, invalid item resetting to unattributed, NULL unreported tokens,
        # canonical decimal cost 5e-05 -> "0.00005" USD and 1.50 -> "1.5" USD.
        _write_jsonl(
            run_dir / "sessions" / "01-34mub-ses61-attempt-1.jsonl",
            [
                {
                    "type": "tool_use",
                    "timestamp": 1797676200000,
                    "part": {
                        "tool": "read",
                        "state": {
                            "status": "completed",
                            "input": {"filePath": "/secret/path"},
                            "output": "SECRET_TOOL_OUTPUT_OC",
                            "time": {"start": 1797676200000, "end": 1797676201500},
                        },
                    },
                },
                {
                    "type": "text",
                    "timestamp": 1797676202000,
                    "part": {
                        "text": (
                            "AW-ITEM: E-01\n"
                            "Implementing E-01.\n"
                            "```markdown\n"
                            "AW-ITEM: E-99\n"
                            "```\n"
                            "AW-REVIEW: DONE\n"
                        )
                    },
                },
                {
                    "type": "step_start",
                    "timestamp": 1797676202000,
                    "part": {},
                },
                {
                    "type": "step_finish",
                    "timestamp": 1797676205000,
                    "part": {
                        "tokens": {
                            "input": 200,
                            "output": 50,
                            "cache": {"read": 120, "write": 30},
                        },
                        "cost": 5e-05,
                    },
                },
                {
                    "type": "text",
                    "timestamp": 1797676206000,
                    "part": {
                        "text": "AW-ITEM: V-01\nRunning verification.\nAW-TIER: L2"
                    },
                },
                {
                    "type": "step_finish",
                    "timestamp": 1797676209000,
                    "part": {
                        "tokens": {"input": 100, "output": 40},
                        "cost": 1.50,
                    },
                },
                {
                    "type": "text",
                    "timestamp": 1797676210000,
                    "part": {"text": "AW-ITEM: BOGUS-ID\nAfter invalid marker."},
                },
                {
                    "type": "tool_use",
                    "timestamp": 1797676211000,
                    "part": {
                        "tool": "bash",
                        "state": {
                            "status": "completed",
                            "input": {"command": "echo hi"},
                            "output": "hi",
                        },
                    },
                },
            ],
        )

        # Both verify log filename forms -> turn_role == "verify", turn_index 1 and 2.
        _write_jsonl(
            run_dir / "sessions" / "01-34mub-ses61-verify-attempt-1.jsonl",
            [
                {
                    "type": "step_finish",
                    "timestamp": "2026-12-19T10:31:00Z",
                    "part": {"tokens": {"input": 10, "output": 5}},
                }
            ],
        )
        _write_jsonl(
            run_dir / "sessions" / "01-34mub-ses61-attempt-1-verify.jsonl",
            [
                {
                    "type": "step_finish",
                    "timestamp": "2026-12-19T10:32:00Z",
                    "part": {"tokens": {"input": 20, "output": 8}},
                }
            ],
        )

        # Multiple correction suffixes -> turn_role == "correction", turn_index 1, 2, 3.
        for idx, suffix in enumerate(
            (
                "conformance-correction-1",
                "review-orchestrator-correction-1",
                "set-correction-1",
            ),
            start=1,
        ):
            _write_jsonl(
                run_dir / "sessions" / f"01-34mub-ses61-attempt-1-{suffix}.jsonl",
                [
                    {
                        "type": "step_finish",
                        "timestamp": f"2026-12-19T10:3{2 + idx}:00Z",
                        "part": {"tokens": {"input": 10 * idx, "output": 5}},
                    }
                ],
            )

        # Questions-reask suffix -> turn_role == "questions-reask".
        _write_jsonl(
            run_dir / "sessions" / "01-34mub-ses61-attempt-1-questions-reask.jsonl",
            [
                {
                    "type": "step_finish",
                    "timestamp": "2026-12-19T10:36:00Z",
                    "part": {"tokens": {"input": 15, "output": 5}},
                }
            ],
        )

        # 2. Item 2: 34var-nim29 Prompt 1 pair (attempt-1.jsonl + attempt-1-review-step-01-plan.jsonl)
        # indexed ONCE as review-step turn_index=1, plus -reask (turn_index=2) and step-02 (turn_index=3).
        p1_events = [
            {
                "event": "step_update",
                "step_update": {
                    "state": "RUNNING",
                    "step_type": "agent_response",
                    "duration_seconds": 0.1,
                },
            },
            {
                "event": "step_update",
                "step_update": {
                    "state": "DONE",
                    "step_type": "agent_response",
                    "timestamp": "2026-12-19T10:40:00Z",
                    "duration_seconds": 2.5,
                    "text": "AW-ITEM: E-02\nAntigravity response text.",
                    "usage": {
                        "input_tokens": 1000,
                        "output_tokens": 300,
                        "thinking_tokens": 120,
                        "cache_read_tokens": 50,
                    },
                },
            },
            {
                "event": "step_update",
                "step_update": {
                    "state": "DONE",
                    "step_type": "tool",
                    "timestamp": "2026-12-19T10:40:03Z",
                    "duration_seconds": 1.2,
                    "tool_info": {
                        "name": "run_command",
                        "parameters": {"CommandLine": "SECRET_AGY_CMD"},
                        "output": "SECRET_AGY_OUT",
                    },
                },
            },
        ]
        _write_jsonl(run_dir / "sessions" / "02-57faf-dun31-attempt-1.jsonl", p1_events)
        _write_jsonl(
            run_dir / "sessions" / "02-57faf-dun31-attempt-1-review-step-01-plan.jsonl",
            p1_events,
        )
        _write_jsonl(
            run_dir
            / "sessions"
            / "02-57faf-dun31-attempt-1-review-step-01-plan-reask.jsonl",
            [
                {
                    "event": "step_update",
                    "step_update": {
                        "state": "DONE",
                        "step_type": "agent_response",
                        "timestamp": "2026-12-19T10:41:00Z",
                        "duration_seconds": 1.0,
                        "usage": {"input_tokens": 500, "output_tokens": 100},
                    },
                }
            ],
        )
        _write_jsonl(
            run_dir / "sessions" / "02-57faf-dun31-attempt-1-review-step-02-r1.jsonl",
            [
                {
                    "event": "step_update",
                    "step_update": {
                        "state": "DONE",
                        "step_type": "agent_response",
                        "timestamp": "2026-12-19T10:42:00Z",
                        "duration_seconds": 1.0,
                        "usage": {"input_tokens": 600, "output_tokens": 150},
                    },
                }
            ],
        )

        # 3. Item 3: Codex session log (cached_input_tokens subtracted from input_tokens).
        _write_jsonl(
            run_dir / "sessions" / "03-79yus-tak74-attempt-1.jsonl",
            [
                {"type": "thread.started", "thread_id": "thread-secret-1"},
                {
                    "type": "item.completed",
                    "timestamp": "2026-12-19T10:50:00Z",
                    "item": {
                        "type": "agent_message",
                        "text": "AW-ITEM: E-03\nCodex assistant message.",
                    },
                },
                {
                    "type": "item.completed",
                    "timestamp": "2026-12-19T10:50:02Z",
                    "item": {
                        "type": "command_execution",
                        "command": "SECRET_CODEX_CMD",
                        "aggregated_output": "SECRET_CODEX_OUT",
                        "exit_code": 0,
                    },
                },
                {
                    "type": "turn.completed",
                    "timestamp": "2026-12-19T10:50:05Z",
                    "usage": {
                        "input_tokens": 500,
                        "cached_input_tokens": 200,
                        "output_tokens": 80,
                    },
                },
            ],
        )

        # 4. Item 4: Kiro / generic fallback session log (session_event_host returns "").
        _write_jsonl(
            run_dir / "sessions" / "04-28sut-fag42-attempt-1.jsonl",
            [
                {
                    "jsonrpc": "2.0",
                    "method": "session/update",
                    "params": {
                        "update": {
                            "sessionUpdate": "agent_message_chunk",
                            "content": {"text": "AW-ITEM: E-04\nKiro prose text."},
                        }
                    },
                },
                {
                    "step_type": "tool",
                    "tool_name": "fs_read",
                    "tool_input": {"path": "/secret/kiro.txt"},
                    "tool_output": "SECRET_KIRO_TOOL_OUT",
                    "duration_seconds": 0.4,
                    "timestamp": "2026-12-19T10:55:01Z",
                },
                {
                    "step_type": "turn_complete",
                    "duration_seconds": 3.1,
                    "timestamp": "2026-12-19T10:55:04Z",
                    "usage": {
                        "inputTokens": 400,
                        "outputTokens": 90,
                        "cacheTokens": 40,
                    },
                    "cost": {"amount": "0.00250", "currency": "EUR"},
                },
            ],
        )

        res = run_index.refresh_run_index(conn, repo)
        assert res.runs_indexed == 1
        assert res.incomplete_runs == ()

        all_steps = conn.execute(
            "SELECT item_position, attempt_no, turn_role, turn_index, step_index, "
            "step_type, tool_name, duration_seconds, tokens_input, tokens_output, "
            "tokens_cache_read, tokens_cache_write, tokens_reasoning, tokens_total, "
            "cost_amount, cost_currency, item_id, extra_json "
            "FROM turn_steps WHERE run_id = ? "
            "ORDER BY item_position, attempt_no, turn_role, turn_index, step_index",
            (run_id,),
        ).fetchall()

        # Every turn_role is in closed TURN_ROLES.
        assert all(row[2] in run_index.TURN_ROLES for row in all_steps)

        by_key = {(r[0], r[1], r[2], r[3], r[4]): r for r in all_steps}

        # Item 1 OpenCode execute steps (4 steps: tool, step_finish, step_finish, tool)
        oc1 = by_key[(1, 1, "execute", 1, 1)]
        assert oc1[5] == "tool"
        assert oc1[6] == "read"
        assert oc1[7] == pytest.approx(1.5)
        assert oc1[8] is None  # unreported tokens -> NULL
        assert oc1[14] is None
        assert oc1[15] is None
        assert oc1[16] == "unattributed"

        oc2 = by_key[(1, 1, "execute", 1, 2)]
        assert oc2[5] == "step_finish"
        assert oc2[7] == pytest.approx(3.0)
        assert (oc2[8], oc2[9], oc2[10], oc2[11], oc2[12], oc2[13]) == (
            200,
            50,
            120,
            30,
            None,
            400,
        )
        assert oc2[14] == "0.00005"
        assert oc2[15] == "USD"
        assert oc2[16] == "E-01"

        oc3 = by_key[(1, 1, "execute", 1, 3)]
        assert (oc3[8], oc3[9], oc3[10], oc3[11], oc3[12], oc3[13]) == (
            100,
            40,
            None,
            None,
            None,
            140,
        )
        assert oc3[14] == "1.5"
        assert oc3[15] == "USD"
        assert oc3[16] == "V-01"

        oc4 = by_key[(1, 1, "execute", 1, 4)]
        assert oc4[6] == "bash"
        assert oc4[16] == "unattributed"

        # Both verify log forms indexed as turn_role='verify', turn_index 1 and 2.
        verify_turns = sorted(
            {r[3] for r in all_steps if r[0] == 1 and r[2] == "verify"}
        )
        assert verify_turns == [1, 2]

        # Three correction logs -> turn_role='correction', turn_index 1, 2, 3.
        corr_turns = sorted(
            {r[3] for r in all_steps if r[0] == 1 and r[2] == "correction"}
        )
        assert corr_turns == [1, 2, 3]
        assert (1, 1, "questions-reask", 1, 1) in by_key

        # Item 2: Prompt 1 deduplication -> NO 'review' rows; 3 'review-step' turns (1, 2, 3).
        item2_roles = {r[2] for r in all_steps if r[0] == 2}
        assert item2_roles == {"review-step"}
        item2_turn_indices = sorted({r[3] for r in all_steps if r[0] == 2})
        assert item2_turn_indices == [1, 2, 3]

        # Antigravity token semantics on item 2 turn 1 step 1:
        # output_tokens unchanged (300), thinking_tokens -> reasoning (120),
        # tokens_total = input + output = 1300 (NOT 1420), cost NULL.
        agy1 = by_key[(2, 1, "review-step", 1, 1)]
        assert agy1[5] == "agent_response"
        assert (agy1[8], agy1[9], agy1[10], agy1[11], agy1[12], agy1[13]) == (
            1000,
            300,
            50,
            None,
            120,
            1300,
        )
        assert agy1[14] is None
        assert agy1[15] is None
        assert agy1[16] == "E-02"

        agy2 = by_key[(2, 1, "review-step", 1, 2)]
        assert agy2[5] == "tool"
        assert agy2[6] == "run_command"
        assert agy2[16] == "E-02"

        # Item 3: Codex (cached_input_tokens subtracted from input_tokens).
        cdx_tool = by_key[(3, 1, "execute", 1, 1)]
        assert cdx_tool[6] == "command_execution"
        assert cdx_tool[16] == "E-03"
        cdx_turn = by_key[(3, 1, "execute", 1, 2)]
        assert (
            cdx_turn[8],
            cdx_turn[9],
            cdx_turn[10],
            cdx_turn[11],
            cdx_turn[12],
            cdx_turn[13],
        ) == (
            300,
            80,
            200,
            None,
            None,
            580,
        )

        # Item 4: Kiro / generic fallback with EUR currency and produce role.
        kiro_tool = by_key[(4, 1, "produce", 1, 1)]
        assert kiro_tool[6] == "fs_read"
        assert kiro_tool[16] == "E-04"
        kiro_fin = by_key[(4, 1, "produce", 1, 2)]
        assert (
            kiro_fin[8],
            kiro_fin[9],
            kiro_fin[10],
            kiro_fin[11],
            kiro_fin[12],
            kiro_fin[13],
        ) == (
            400,
            90,
            40,
            None,
            None,
            530,
        )
        assert kiro_fin[14] == "0.0025"
        assert kiro_fin[15] == "EUR"
        assert kiro_fin[16] == "E-04"
    finally:
        conn.close()


def test_all_nine_tables_populated_load_state_coverage_events_and_run_files(
    tmp_path: Path,
) -> None:
    repo, runs_root, _state_root, conn = _init_repo_and_cache(tmp_path)
    try:
        run_id = "run-20261219T110000Z-105"
        run_dir = runs_root / run_id
        lane_dir = repo / ".aw" / "worktrees" / "34mub-ses61"

        state = _base_state(
            run_id,
            repo,
            queue=[
                {
                    "position": 1,
                    "id6": "34mub-ses61",
                    "artifact_type": "ipd",
                    "action": "execute",
                    "initial_status": "approved",
                    "status": "executed",
                    "kind": "child",
                    "setid": "runindex",
                    "order": 2,
                    "from_backlog": "82xeg-xaz38",
                    "needs_input": False,
                    "run_state_status": "terminal",
                    "dependencies": [],
                    "item_extra_key": "item-extra-val",
                    "attempts": [
                        {
                            "number": 1,
                            "action": "execute",
                            "worktree_lane_id": "lane-34mub-ses61",
                            "worktree_branch": "aw/lane/34mub-ses61",
                            "worktree_base": "000111",
                            "worktree_disposition": "created",
                            "starting_head": "000111",
                            "ending_head": "222333",
                            "starting_status": "approved",
                            "ending_status": "executed",
                            "model": "test-model",
                            "model_source": "config",
                            "host_posture": "workspace-sandbox",
                            "prompt_sha256": "88" * 32,
                            "started_at": "2026-12-19T11:00:01Z",
                            "ended_at": "2026-12-19T11:05:00Z",
                            "exit_code": 0,
                            "disposition": "executed",
                            "finalized": "executed",
                            "integrated": "fast-forward",
                            "integration_signal": "verifier",
                            "integration_detail": "merged cleanly",
                            "corrections_made": 0,
                            "corroboration_verdict": "confirmed",
                            "verify_model": "verify-model",
                            "verify_exit_code": 0,
                            "verify_has_evidence": True,
                            "verify_verdict_state": "verified",
                            "verify_verdict_recognized": True,
                            "verification_status": "verified",
                            "questions_verdict": "absent",
                            "tests_run": ["python3 -m pytest"],
                            "attempt_extra_key": "attempt-extra-val",
                        }
                    ],
                }
            ],
            extra={"run_extra_key": "run-extra-val"},
        )
        _write_json(run_dir / "state.json", state)
        _write_json(run_dir / "manifest.json", {"run_id": run_id})
        _write_json(
            run_dir / "collections" / "01-34mub-ses61-attempt-1.json",
            {
                "status": "complete",
                "lane_root": str(lane_dir),
                "collected_files": 4,
            },
        )
        _write_jsonl(
            run_dir / "events.jsonl",
            [
                {"at": "2026-12-19T11:00:00Z", "event": "run-started"},
                {
                    "at": "2026-12-19T11:00:01Z",
                    "event": "attempt-started",
                    "id6": "34mub-ses61",
                    "position": 1,
                },
                {
                    "at": "2026-12-19T11:05:00Z",
                    "event": "attempt-finished",
                    "id6": "34mub-ses61",
                    "position": 1,
                },
            ],
        )
        _write_json(
            run_dir / "outcomes" / "01-34mub-ses61.json",
            {
                "disposition": "executed",
                "summary": "All items executed.",
                "files_changed": ["agent_workflows/run_index.py"],
                "pushed": False,
            },
        )
        _write_json(
            run_dir / "questions" / "01-34mub-ses61-a1-q1.json",
            {
                "schema": "aw.question/v2",
                "question_id": "01-34mub-ses61-a1-q1",
                "artifact_id6": "34mub-ses61",
                "status": "open",
                "blocking": True,
                "subject_and_purpose": "Question body.",
            },
        )
        _write_jsonl(
            run_dir / "telemetry" / "01.jsonl",
            [
                {
                    "schema_version": 1,
                    "event_kind": "start",
                    "execution_id": "e1",
                    "phase": "execute",
                    "position": 1,
                    "attempt": 1,
                    "wall_timestamp": "2026-12-19T11:00:01Z",
                    "monotonic_offset_seconds": 0.0,
                }
            ],
        )
        _write_jsonl(
            run_dir / "sessions" / "01-34mub-ses61-attempt-1.jsonl",
            [
                {
                    "type": "step_finish",
                    "timestamp": "2026-12-19T11:01:00Z",
                    "part": {"tokens": {"input": 50, "output": 10}, "cost": 0.001},
                }
            ],
        )

        # Uncopied text files that must appear in run_files.
        prompt_text = "Prompt body text.\n"
        exec_report_text = "# Execution Report\n"
        decisions_text = "# Decisions\n"
        lane_report_text = "# Lane Report\n"
        prompt_path = run_dir / "prompts" / "01-34mub-ses61.md"
        prompt_path.parent.mkdir(parents=True, exist_ok=True)
        prompt_path.write_text(prompt_text, encoding="utf-8")
        (run_dir / "execution-report.md").write_text(exec_report_text, encoding="utf-8")
        (run_dir / "decisions-and-questions.md").write_text(
            decisions_text, encoding="utf-8"
        )
        lane_rep = run_dir / "lane-reports" / "01-34mub-ses61-attempt-1-report.md"
        lane_rep.parent.mkdir(parents=True, exist_ok=True)
        lane_rep.write_text(lane_report_text, encoding="utf-8")

        # Excluded artifacts: driver.lock and analytics/.
        (run_dir / "driver.lock").write_text("", encoding="utf-8")
        _write_json(
            runs_root / "analytics" / "snapshots" / "run-fake" / "state.json",
            _base_state("run-fake", repo, queue=[]),
        )

        res = run_index.refresh_run_index(conn, repo)
        assert res.runs_indexed == 1
        assert res.incomplete_runs == ()

        # All nine run tables have >= 1 row.
        for tbl in meta.RUN_INDEX_TABLES:
            count = conn.execute(
                f"SELECT COUNT(*) FROM {tbl} WHERE run_id = ?", (run_id,)
            ).fetchone()[0]
            assert count >= 1, f"Expected >= 1 row in {tbl}"

        # Every valid events.jsonl line produces one run_events row.
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM run_events WHERE run_id = ?", (run_id,)
            ).fetchone()[0]
            == 3
        )

        # Verify every non-excluded structured field from load_state & collections is present.
        loaded = runner_shared.load_state(run_dir)
        run_extra = json.loads(
            conn.execute(
                "SELECT extra_json FROM runs WHERE run_id = ?", (run_id,)
            ).fetchone()[0]
        )
        assert run_extra["run_extra_key"] == loaded["run_extra_key"]
        assert "manifest" in run_extra
        assert "runbook" in run_extra

        item_extra = json.loads(
            conn.execute(
                "SELECT extra_json FROM run_items WHERE run_id = ? AND position = 1",
                (run_id,),
            ).fetchone()[0]
        )
        assert item_extra["item_extra_key"] == loaded["queue"][0]["item_extra_key"]

        att_extra = json.loads(
            conn.execute(
                "SELECT extra_json FROM attempts WHERE run_id = ? AND item_position = 1 AND attempt_no = 1",
                (run_id,),
            ).fetchone()[0]
        )
        assert (
            att_extra["attempt_extra_key"]
            == loaded["queue"][0]["attempts"][0]["attempt_extra_key"]
        )
        assert att_extra["collection"]["status"] == "complete"
        assert att_extra["collection"]["collected_files"] == 4
        assert att_extra["collection"]["lane_root"] == ".aw/worktrees/34mub-ses61"

        # Verify run_files covers all uncopied text files and excludes driver.lock, analytics, and structured inputs.
        file_rows = {
            r[0]: (r[1], r[2], r[3])
            for r in conn.execute(
                "SELECT rel_path, file_role, size, content_digest FROM run_files WHERE run_id = ?",
                (run_id,),
            ).fetchall()
        }
        assert file_rows["prompts/01-34mub-ses61.md"] == (
            "prompt",
            len(prompt_text.encode("utf-8")),
            hashlib.sha256(prompt_text.encode("utf-8")).hexdigest(),
        )
        assert file_rows["execution-report.md"] == (
            "report",
            len(exec_report_text.encode("utf-8")),
            hashlib.sha256(exec_report_text.encode("utf-8")).hexdigest(),
        )
        assert file_rows["decisions-and-questions.md"] == (
            "report",
            len(decisions_text.encode("utf-8")),
            hashlib.sha256(decisions_text.encode("utf-8")).hexdigest(),
        )
        assert file_rows["lane-reports/01-34mub-ses61-attempt-1-report.md"] == (
            "lane-report",
            len(lane_report_text.encode("utf-8")),
            hashlib.sha256(lane_report_text.encode("utf-8")).hexdigest(),
        )
        assert "sessions/01-34mub-ses61-attempt-1.jsonl" in file_rows
        assert file_rows["sessions/01-34mub-ses61-attempt-1.jsonl"][0] == "session"

        for excluded in (
            "driver.lock",
            "state.json",
            "events.jsonl",
            "manifest.json",
            "collections/01-34mub-ses61-attempt-1.json",
            "outcomes/01-34mub-ses61.json",
            "questions/01-34mub-ses61-a1-q1.json",
            "telemetry/01.jsonl",
        ):
            assert excluded not in file_rows
    finally:
        conn.close()
