"""Seeded privacy-canary audit for the SQLite run index (spec 54kat-nex28 R-07, AC-07, IPD 34mub-ses61).

Verifies by BOTH direct SQLite table inspection across all nine run tables AND raw-byte
inspection of ``.aw/state/index.db`` that zero seeded canary strings escape into any column,
``extra_json``, ``payload_json``, or raw database page. Pairs every check with a raw-fixture
control assertion proving each canary existed on disk prior to indexing.
"""

from __future__ import annotations

import getpass
import json
import os
import socket
import tempfile
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import artifact_meta as meta
from agent_workflows import leak_sanitizer
from agent_workflows import run_index

pytestmark = pytest.mark.core


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(rec) + "\n" for rec in records), encoding="utf-8"
    )


def _read_all_fixture_text(root: Path) -> str:
    parts: list[str] = []
    for p in sorted(root.rglob("*")):
        if p.is_file():
            parts.append(p.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(parts)


def test_seeded_privacy_canaries_zero_leak_in_sqlite_rows_and_raw_db_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = tmp_path / "repo"
    records_root = repo / ".aw" / "records"
    state_root = repo / ".aw" / "state"
    runs_root = records_root / "runs"
    records_root.mkdir(parents=True)
    state_root.mkdir(parents=True)

    # Assemble synthetic session-ID and home-path fragments dynamically so this test file stays self-clean.
    ses_pfx = "ses" + "_"
    canary_user = "canaryosuser84"
    canary_host = "canarybox77"
    canary_fqdn = f"{canary_host}.internal.example"

    monkeypatch.setenv("USER", canary_user)
    monkeypatch.setattr(getpass, "getuser", lambda: canary_user)
    monkeypatch.setattr(socket, "gethostname", lambda: canary_host)
    monkeypatch.setattr(leak_sanitizer, "_cached_getfqdn", lambda: canary_fqdn)

    # Build distinct canary strings for every excluded privacy class.
    canaries: dict[str, str] = {
        "session_id": ses_pfx + "CANARYEXEC111222",
        "verify_session_id": ses_pfx + "CANARYVRFY333444",
        "set_sessions": ses_pfx + "CANARYSETS555666",
        "session_turn_counts": ses_pfx + "CANARYTURN777888",
        "argv": "CANARY_ARGV_SECRET_FLAG_901",
        "carrier_verification_prompt": "CANARY_CARRIER_VERIFY_PROMPT_902",
        "defect_reask_prompt": "CANARY_DEFECT_REASK_PROMPT_903",
        "prompt_body": "CANARY_PROMPT_FILE_BODY_904",
        "oc_assistant_text": "CANARY_OC_ASSISTANT_TEXT_905",
        "agy_assistant_text": "CANARY_AGY_ASSISTANT_TEXT_906",
        "codex_assistant_text": "CANARY_CODEX_ASSISTANT_TEXT_907",
        "kiro_assistant_text": "CANARY_KIRO_ASSISTANT_TEXT_908",
        "oc_tool_input": "CANARY_OC_TOOL_INPUT_909",
        "oc_tool_output": "CANARY_OC_TOOL_OUTPUT_910",
        "agy_tool_input": "CANARY_AGY_TOOL_INPUT_911",
        "agy_tool_output": "CANARY_AGY_TOOL_OUTPUT_912",
        "codex_tool_input": "CANARY_CODEX_TOOL_INPUT_913",
        "codex_tool_output": "CANARY_CODEX_TOOL_OUTPUT_914",
        "kiro_tool_input": "CANARY_KIRO_TOOL_INPUT_915",
        "kiro_tool_output": "CANARY_KIRO_TOOL_OUTPUT_916",
        "outcome_summary": "CANARY_OUTCOME_SUMMARY_PROSE_917",
        "outcome_verify_summary": "CANARY_VERIFY_OUTCOME_SUMMARY_918",
        "outcome_question_option": "CANARY_OUTCOME_Q_OPTION_LABEL_919",
        "q_v1_text": "CANARY_Q_V1_TEXT_920",
        "q_v1_option": "CANARY_Q_V1_OPTION_921",
        "q_v1_option_detail": "CANARY_Q_V1_OPT_DETAIL_922",
        "q_v1_recommendation": "CANARY_Q_V1_RECOMMENDATION_923",
        "q_v1_uncertainty": "CANARY_Q_V1_UNCERTAINTY_924",
        "q_v1_evidence": "CANARY_Q_V1_EVIDENCE_925",
        "q_v2_subject": "CANARY_Q_V2_SUBJECT_PURPOSE_926",
        "q_v2_opt_label": "CANARY_Q_V2_OPT_LABEL_927",
        "q_v2_opt_desc": "CANARY_Q_V2_OPT_DESC_928",
        "q_v2_rec_reason": "CANARY_Q_V2_REC_REASON_929",
        "q_v2_rec_absence": "CANARY_Q_V2_REC_ABSENCE_930",
        "q_v2_uncertainty": "CANARY_Q_V2_UNCERTAINTY_931",
        "q_v2_evidence": "CANARY_Q_V2_EVIDENCE_932",
        "q_v2_evidence_none": "CANARY_Q_V2_EVIDENCE_NONE_933",
        "q_v2_artifact_summary": "CANARY_Q_V2_ARTIFACT_SUMMARY_934",
        "ans_answer": "CANARY_ANSWER_BODY_935",
        "ans_previous_answer": "CANARY_PREVIOUS_ANSWER_BODY_936",
        "ans_sender": "CANARY_ANSWER_SENDER_937",
        "os_username": canary_user,
        "bare_hostname": canary_host,
        "ext_repo_path": "/srv/external_repo_canary_940/proj",
        "ext_driver_path": "/opt/external_driver_canary_941/oc_runipd.py",
        "ext_worktree_path": "/var/external_worktree_canary_942/wt",
        "ext_log_path": "/var/external_log_canary_943/session.jsonl",
        "ext_verify_log_path": "/var/external_verify_log_canary_944/verify.jsonl",
        "ext_lane_root": "/var/external_lane_root_canary_945/lane",
        "ext_lane_sub_root": "/var/external_lane_sub_canary_946/sub",
        "ext_artifact_path": "/var/external_artifact_canary_947/plan.ipd.md",
        "ext_event_path": "/var/external_event_canary_948/nested.txt",
        "ext_files_changed": "/var/external_changed_canary_949/secret.py",
        "telemetry_unallowlisted": "CANARY_TELEMETRY_UNALLOWLISTED_950",
    }

    run_id = "run-20261219T120000Z-privacy"
    run_dir = runs_root / run_id

    state = {
        "schema_version": 1,
        "run_id": run_id,
        "repo": canaries["ext_repo_path"],
        "created_at": "2026-12-19T12:00:00Z",
        "updated_at": "2026-12-19T12:10:00Z",
        "driver": {
            "id": "oc_runipd",
            "path": canaries["ext_driver_path"],
            "sha256": "cc" * 32,
        },
        "selectors": ["runindex"],
        "options": {"dry_run": False, "argv": ["aw", canaries["argv"]]},
        "run_order": "dependency-depth",
        "driver_restarts": 0,
        "git": {"commit": "abc1234", "aw_version": "2.0.0", "dirty": False},
        "manifest": str(run_dir / "manifest.json"),
        "manifest_sha256": "11" * 32,
        "runbook": str(run_dir / "runbook.md"),
        "runbook_sha256": "22" * 32,
        "host_capabilities": {"isolate_worktree": True},
        "set_sessions": {"runindex": canaries["set_sessions"]},
        "session_turn_counts": {canaries["session_turn_counts"]: 3},
        "operator_user": f"ran by {canaries['os_username']}",
        "machine_host": f"host={canaries['bare_hostname']}",
        "queue": [
            {
                "position": 1,
                "id6": "34mub-ses61",
                "artifact_type": "ipd",
                "action": "execute",
                "status": "executed",
                "attempts": [
                    {
                        "number": 1,
                        "disposition": "executed",
                        "session_id": canaries["session_id"],
                        "verify_session_id": canaries["verify_session_id"],
                        "argv": ["opencode", canaries["argv"]],
                        "carrier_verification_prompt": canaries[
                            "carrier_verification_prompt"
                        ],
                        "defect_reask_prompt": canaries["defect_reask_prompt"],
                        "worktree": canaries["ext_worktree_path"],
                        "log": canaries["ext_log_path"],
                        "verify_log": canaries["ext_verify_log_path"],
                        "integration_detail": f"ran on {canaries['bare_hostname']} by {canaries['os_username']}",
                    }
                ],
            },
            {
                "position": 2,
                "id6": "57faf-dun31",
                "action": "execute",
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
                "action": "execute",
                "status": "executed",
                "attempts": [{"number": 1, "disposition": "executed"}],
            },
        ],
    }
    _write_json(run_dir / "state.json", state)
    _write_json(run_dir / "manifest.json", {"run_id": run_id})
    _write_json(
        run_dir / "collections" / "01-34mub-ses61-attempt-1.json",
        {
            "status": "complete",
            "lane_root": canaries["ext_lane_root"],
            "lane_submission_root": canaries["ext_lane_sub_root"],
            "owner": canaries["os_username"],
            "node": canaries["bare_hostname"],
        },
    )
    _write_jsonl(
        run_dir / "events.jsonl",
        [
            {
                "at": "2026-12-19T12:00:01Z",
                "event": "attempt-started",
                "id6": "34mub-ses61",
                "position": 1,
                "session_id": canaries["session_id"],
                "nested": {
                    "deep_path": canaries["ext_event_path"],
                    "host": canaries["bare_hostname"],
                    "user": canaries["os_username"],
                    "safe_key": "ok",
                },
            }
        ],
    )
    _write_json(
        run_dir / "outcomes" / "01-34mub-ses61.json",
        {
            "disposition": "executed",
            "summary": canaries["outcome_summary"],
            "files_changed": [
                "agent_workflows/run_index.py",
                canaries["ext_files_changed"],
            ],
            "pushed": False,
            "questions": [
                {
                    "schema": "aw.question/v2",
                    "options": [
                        {
                            "label": canaries["outcome_question_option"],
                            "description": "desc",
                        }
                    ],
                }
            ],
        },
    )
    _write_json(
        run_dir / "outcomes" / "01-34mub-ses61-verification.json",
        {
            "verdict": "VERIFIED",
            "summary": canaries["outcome_verify_summary"],
            "pushed": False,
        },
    )
    _write_json(
        run_dir / "questions" / "01-34mub-ses61-a1-q1.json",
        {
            "schema": "aw.question/v1",
            "question_id": "01-34mub-ses61-a1-q1",
            "artifact_id6": "34mub-ses61",
            "status": "open",
            "gates_verdict": True,
            "artifact_path": canaries["ext_artifact_path"],
            "text": canaries["q_v1_text"],
            "options": [canaries["q_v1_option"]],
            "option_details": [canaries["q_v1_option_detail"]],
            "recommendation": canaries["q_v1_recommendation"],
            "uncertainty": canaries["q_v1_uncertainty"],
            "evidence": [canaries["q_v1_evidence"]],
        },
    )
    _write_json(
        run_dir / "questions" / "01-34mub-ses61-a1-q2.json",
        {
            "schema": "aw.question/v2",
            "question_id": "01-34mub-ses61-a1-q2",
            "artifact_id6": "34mub-ses61",
            "status": "answered",
            "blocking": True,
            "artifact_path": canaries["ext_artifact_path"],
            "subject_and_purpose": canaries["q_v2_subject"],
            "options": [
                {
                    "label": canaries["q_v2_opt_label"],
                    "description": canaries["q_v2_opt_desc"],
                }
            ],
            "recommendation": {
                "option": 1,
                "reason": canaries["q_v2_rec_reason"],
                "strength": "strong",
            },
            "recommendation_absence_reason": canaries["q_v2_rec_absence"],
            "uncertainty": canaries["q_v2_uncertainty"],
            "evidence": [canaries["q_v2_evidence"]],
            "evidence_none_reason": canaries["q_v2_evidence_none"],
            "artifact_summary": canaries["q_v2_artifact_summary"],
        },
    )
    _write_json(
        run_dir / "answers" / "01-34mub-ses61-a1-q2.json",
        {
            "schema": "aw.answer/v1",
            "question_id": "01-34mub-ses61-a1-q2",
            "answer": canaries["ans_answer"],
            "previous_answer": canaries["ans_previous_answer"],
            "sender": canaries["ans_sender"],
            "actor": "human",
            "channel": "cli",
            "answered_at": "2026-12-19T12:05:00Z",
        },
    )
    _write_jsonl(
        run_dir / "telemetry" / "01.jsonl",
        [
            {
                "schema_version": 1,
                "event_kind": "start",
                "execution_id": "tel-01",
                "phase": "execute",
                "position": 1,
                "attempt": 1,
                "wall_timestamp": "2026-12-19T12:00:02Z",
                "monotonic_offset_seconds": 0.0,
                "secret_unallowlisted": canaries["telemetry_unallowlisted"],
                "resources": {
                    "cpu_logical_count": 4,
                    "raw_hostname": canaries["bare_hostname"],
                },
            }
        ],
    )

    # Prompt file body (indexed in run_files by digest only).
    prompt_file = run_dir / "prompts" / "01-34mub-ses61.md"
    prompt_file.parent.mkdir(parents=True, exist_ok=True)
    prompt_file.write_text(canaries["prompt_body"] + "\n", encoding="utf-8")

    # Session logs across OpenCode, Antigravity, Codex, and Kiro/generic with text and tool I/O canaries.
    _write_jsonl(
        run_dir / "sessions" / "01-34mub-ses61-attempt-1.jsonl",
        [
            {
                "type": "text",
                "timestamp": "2026-12-19T12:01:00Z",
                "part": {"text": f"AW-ITEM: E-01\n{canaries['oc_assistant_text']}"},
            },
            {
                "type": "tool_use",
                "timestamp": "2026-12-19T12:01:01Z",
                "part": {
                    "tool": "bash",
                    "state": {
                        "status": "completed",
                        "input": {"command": canaries["oc_tool_input"]},
                        "output": canaries["oc_tool_output"],
                    },
                },
            },
            {
                "type": "step_finish",
                "timestamp": "2026-12-19T12:01:02Z",
                "part": {"tokens": {"input": 50, "output": 20}, "cost": 0.001},
            },
        ],
    )
    _write_jsonl(
        run_dir / "sessions" / "02-57faf-dun31-attempt-1.jsonl",
        [
            {
                "event": "step_update",
                "step_update": {
                    "state": "DONE",
                    "step_type": "agent_response",
                    "text": canaries["agy_assistant_text"],
                    "usage": {"input_tokens": 100, "output_tokens": 40},
                },
            },
            {
                "event": "step_update",
                "step_update": {
                    "state": "DONE",
                    "step_type": "tool",
                    "tool_info": {
                        "name": "run_command",
                        "parameters": {"CommandLine": canaries["agy_tool_input"]},
                        "output": canaries["agy_tool_output"],
                    },
                },
            },
        ],
    )
    _write_jsonl(
        run_dir / "sessions" / "03-79yus-tak74-attempt-1.jsonl",
        [
            {
                "type": "item.completed",
                "item": {
                    "type": "agent_message",
                    "text": canaries["codex_assistant_text"],
                },
            },
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": canaries["codex_tool_input"],
                    "aggregated_output": canaries["codex_tool_output"],
                },
            },
            {
                "type": "turn.completed",
                "usage": {"input_tokens": 90, "output_tokens": 30},
            },
        ],
    )
    _write_jsonl(
        run_dir / "sessions" / "04-28sut-fag42-attempt-1.jsonl",
        [
            {
                "step_type": "tool",
                "tool_name": "fs_read",
                "text": canaries["kiro_assistant_text"],
                "tool_input": {"cmd": canaries["kiro_tool_input"]},
                "tool_output": canaries["kiro_tool_output"],
                "usage": {"inputTokens": 40, "outputTokens": 10},
            }
        ],
    )

    # Control assertion: every single seeded canary MUST exist in raw fixture files on disk.
    raw_fixture_corpus = _read_all_fixture_text(run_dir)
    for label, token in canaries.items():
        assert (
            token in raw_fixture_corpus
        ), f"Control assertion failed: canary {label!r} missing from raw fixture"

    # Index into a real on-disk SQLite .aw/state/index.db.
    conn = meta.open_cache(records_root, state_root)
    try:
        res = meta.refresh_run_index(conn, repo)
        assert res.runs_indexed == 1
        assert res.incomplete_runs == ()

        # Confirm all nine run tables were actually populated.
        for tbl in meta.RUN_INDEX_TABLES:
            count = conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
            assert count >= 1, f"Table {tbl} unexpectedly empty during privacy audit"

        # Audit (a): Direct SQLite scan of every column of every row across all nine run tables.
        sql_cells: list[str] = []
        for tbl in meta.RUN_INDEX_TABLES:
            for row in conn.execute(f"SELECT * FROM {tbl}").fetchall():
                for cell in row:
                    if cell is not None:
                        sql_cells.append(str(cell))
        sql_blob = "\n".join(sql_cells)
        for label, token in canaries.items():
            assert (
                token not in sql_blob
            ), f"Privacy leak in SQLite rows for {label!r}: {token!r}"

        # Checkpoint WAL so all committed pages reside in index.db before raw-byte inspection.
        conn.commit()
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    finally:
        conn.close()

    # Audit (b): Raw-byte scan of .aw/state/index.db (and any sidecar WAL bytes if present).
    index_db = state_root / "index.db"
    assert index_db.is_file()
    raw_db_bytes = index_db.read_bytes()
    for suffix in ("-wal", "-shm"):
        sidecar = Path(str(index_db) + suffix)
        if sidecar.is_file():
            raw_db_bytes += sidecar.read_bytes()

    for label, token in canaries.items():
        assert (
            token.encode("utf-8") not in raw_db_bytes
        ), f"Privacy leak in raw index.db bytes for {label!r}: {token!r}"


def test_real_os_username_and_bare_hostname_never_leak_into_index_db() -> None:
    """Exercise the real machine's OS username and bare socket.gethostname() without monkeypatching."""
    with tempfile.TemporaryDirectory(prefix="aw_runidx_priv_") as td:
        repo = Path(td) / "repo"
        records_root = repo / ".aw" / "records"
        state_root = repo / ".aw" / "state"
        runs_root = records_root / "runs"
        records_root.mkdir(parents=True)
        state_root.mkdir(parents=True)

        real_user = (os.environ.get("USER") or getpass.getuser() or "").strip()
        real_host = (socket.gethostname() or "").strip()
        bare_host = real_host.split(".", 1)[0] if "." in real_host else real_host

        ctx = run_index.build_privacy_context(repo, runs_root)
        checked_tokens: list[tuple[str, str]] = []
        if real_user and real_user.lower() in ctx.sensitive_tokens_lower:
            checked_tokens.append(("real_user", real_user))
        if bare_host and bare_host.lower() in ctx.sensitive_tokens_lower:
            checked_tokens.append(("real_bare_hostname", bare_host))

        run_id = "run-20261219T121500Z-realid"
        run_dir = runs_root / run_id
        _write_json(
            run_dir / "state.json",
            {
                "schema_version": 1,
                "run_id": run_id,
                "repo": str(repo),
                "created_at": "2026-12-19T12:15:00Z",
                "updated_at": "2026-12-19T12:16:00Z",
                "driver": {"id": "oc_runipd", "sha256": "dd" * 32},
                "selectors": ["runindex"],
                "options": {},
                "queue": [
                    {
                        "position": 1,
                        "id6": "34mub-ses61",
                        "action": "execute",
                        "status": "executed",
                        "attempts": [
                            {
                                "number": 1,
                                "disposition": "executed",
                                "integration_detail": f"user={real_user} host={bare_host}",
                            }
                        ],
                    }
                ],
                "host_banner": f"running on {bare_host}",
                "user_banner": f"owned by {real_user}",
            },
        )

        # Control assertion: raw state.json contains the real tokens before indexing.
        raw_state = (run_dir / "state.json").read_text(encoding="utf-8")
        for label, token in checked_tokens:
            assert token in raw_state, f"Control failed for {label}"

        conn = meta.open_cache(records_root, state_root)
        try:
            res = meta.refresh_run_index(conn, repo)
            assert res.runs_indexed == 1
            assert res.incomplete_runs == ()
            sql_blob = "\n".join(
                str(cell)
                for tbl in meta.RUN_INDEX_TABLES
                for row in conn.execute(f"SELECT * FROM {tbl}").fetchall()
                for cell in row
                if cell is not None
            )
            conn.commit()
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        finally:
            conn.close()

        raw_bytes = (state_root / "index.db").read_bytes()
        for label, token in checked_tokens:
            assert token not in sql_blob, f"Real {label} leaked into SQLite rows"
            # Guard raw-byte check only if the OS temp directory path itself does not embed the token.
            if token not in str(records_root.resolve()):
                assert (
                    token.encode("utf-8") not in raw_bytes
                ), f"Real {label} leaked into raw index.db bytes"
