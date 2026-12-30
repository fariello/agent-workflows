#!/usr/bin/env python3
"""Behavioral tests for run_index._extract_turn_steps parity with turn_telemetry (11dih-koc76 AC-01)."""

from __future__ import annotations

import json
from pathlib import Path
import sqlite3
from typing import Any

import pytest

from agent_workflows import artifact_meta, run_index, turn_telemetry


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(rec) + "\n" for rec in records),
        encoding="utf-8",
    )


def _oc_step_event(
    ts: str, *, tokens_in: int = 100, tokens_out: int = 20
) -> dict[str, Any]:
    return {
        "type": "step_finish",
        "timestamp": ts,
        "part": {
            "duration_seconds": 1.0,
            "tokens": {"input": tokens_in, "output": tokens_out},
            "cost": 0.005,
        },
    }


def _init_repo_and_cache(tmp_path: Path) -> tuple[Path, Path, sqlite3.Connection]:
    repo = tmp_path / "repo"
    records_root = repo / ".aw" / "records"
    (records_root / "meta").mkdir(parents=True)
    runs_root = records_root / "runs"
    runs_root.mkdir(parents=True)
    state_root = repo / ".aw" / "state"
    state_root.mkdir(parents=True)
    conn = artifact_meta.open_cache(records_root, state_root)
    return repo, runs_root, conn


@pytest.mark.core
def test_run_index_reexports_turn_telemetry_single_source() -> None:
    assert run_index.TURN_ROLES == turn_telemetry.TURN_ROLES
    assert len(run_index.TURN_ROLES) == 16
    assert "nogo-answer-reask" in run_index.TURN_ROLES
    assert run_index.format_canonical_decimal is turn_telemetry.format_canonical_decimal
    assert run_index._AwItemTracker is turn_telemetry.AwItemTracker
    assert (
        run_index._map_turn_role(None, "nogo-answer-reask", "review")
        == "nogo-answer-reask"
    )
    assert run_index._map_turn_role(None, "fresh-session", "execute") == "execute"
    assert run_index._map_turn_role(None, "inject-1", "execute") == "execute"
    assert run_index._map_turn_role(None, None, "validate") == "audit"
    assert (
        run_index._map_turn_role(None, None, "execute", is_turn_correction_retry=True)
        == "correction"
    )
    assert (
        run_index._map_turn_role(
            "verify", None, "execute", is_turn_correction_retry=True
        )
        == "verify"
    )


def test_extract_turn_steps_preserves_dispatch_turn_index_across_zero_step_turns(
    tmp_path: Path,
) -> None:
    repo, runs_root, conn = _init_repo_and_cache(tmp_path)
    try:
        run_id = "run-20261229T120000Z-201"
        run_dir = runs_root / run_id
        state = {
            "run_id": run_id,
            "repo": str(repo),
            "driver": {"id": "oc_runipd"},
            "schema_version": 2,
            "created_at": "2026-12-29T12:00:00Z",
            "updated_at": "2026-12-29T12:10:00Z",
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
                            "turn_dispatches": [
                                {
                                    "dispatch_ordinal": 1,
                                    "log_suffix": "",
                                    "turn_role": "execute",
                                    "turn_index": 1,
                                    "log_path": "sessions/01-34mub-ses61-attempt-1.jsonl",
                                    "started_at": "2026-12-29T12:00:00Z",
                                },
                                {
                                    "dispatch_ordinal": 2,
                                    "log_suffix": "inject-1",
                                    "turn_role": "execute",
                                    "turn_index": 2,
                                    "log_path": "sessions/01-34mub-ses61-attempt-1-inject-1.jsonl",
                                    "started_at": "2026-12-29T12:01:00Z",
                                },
                            ],
                        }
                    ],
                },
                {
                    "position": 2,
                    "id6": "57faf-dun31",
                    "action": "review",
                    "status": "reviewed",
                    "attempts": [{"number": 1, "disposition": "reviewed"}],
                },
            ],
        }
        _write_json(run_dir / "state.json", state)

        # Item 1 Turn 1 (state.json turn_dispatches): 0 steps (only a step_start line).
        _write_jsonl(
            run_dir / "sessions" / "01-34mub-ses61-attempt-1.jsonl",
            [{"type": "step_start", "timestamp": "2026-12-29T12:00:01Z", "part": {}}],
        )
        # Item 1 Turn 2 (inject-1): 1 step -> MUST receive turn_index == 2, never 1.
        _write_jsonl(
            run_dir / "sessions" / "01-34mub-ses61-attempt-1-inject-1.jsonl",
            [_oc_step_event("2026-12-29T12:01:05Z")],
        )

        # Item 2 uses events.jsonl turn-dispatched fallback (no state.json turn_dispatches):
        # Prompt 1 pair deduplicated (both empty / 0 steps) + step 2 has 1 step -> turn_index == 2.
        _write_jsonl(
            run_dir / "events.jsonl",
            [
                {
                    "event": "turn-dispatched",
                    "item_position": 2,
                    "attempt": 1,
                    "turn_role": "review-step",
                    "dispatch_ordinal": 1,
                    "turn_index": 1,
                    "log_suffix": "review-step-01-plan",
                    "log_path": "sessions/02-57faf-dun31-attempt-1-review-step-01-plan.jsonl",
                    "started_at": "2026-12-29T12:02:00Z",
                },
                {
                    "event": "turn-dispatched",
                    "item_position": 2,
                    "attempt": 1,
                    "turn_role": "review-step",
                    "dispatch_ordinal": 2,
                    "turn_index": 2,
                    "log_suffix": "review-step-02-r1",
                    "log_path": "sessions/02-57faf-dun31-attempt-1-review-step-02-r1.jsonl",
                    "started_at": "2026-12-29T12:03:00Z",
                },
            ],
        )
        (run_dir / "sessions" / "02-57faf-dun31-attempt-1.jsonl").write_text(
            "", encoding="utf-8"
        )
        (
            run_dir / "sessions" / "02-57faf-dun31-attempt-1-review-step-01-plan.jsonl"
        ).write_text("", encoding="utf-8")
        _write_jsonl(
            run_dir / "sessions" / "02-57faf-dun31-attempt-1-review-step-02-r1.jsonl",
            [_oc_step_event("2026-12-29T12:03:10Z")],
        )

        # Direct call (reading events.jsonl automatically when events=None).
        direct_rows = run_index._extract_turn_steps(
            run_dir, run_id, state, repo, runs_root
        )
        assert [
            (r["item_position"], r["turn_role"], r["turn_index"]) for r in direct_rows
        ] == [
            (1, "execute", 2),
            (2, "review-step", 2),
        ]

        # Full SQLite refresh parity.
        res = run_index.refresh_run_index(conn, repo)
        assert res.runs_indexed == 1
        assert res.incomplete_runs == ()
        db_rows = conn.execute(
            "SELECT item_position, attempt_no, turn_role, turn_index, step_index "
            "FROM turn_steps WHERE run_id = ? ORDER BY item_position, attempt_no, turn_role, turn_index, step_index",
            (run_id,),
        ).fetchall()
        assert db_rows == [
            (1, 1, "execute", 2, 1),
            (2, 1, "review-step", 2, 1),
        ]
    finally:
        conn.close()


def test_extract_turn_steps_maps_turn_correction_retry_and_preserves_verify(
    tmp_path: Path,
) -> None:
    repo, runs_root, conn = _init_repo_and_cache(tmp_path)
    conn.close()
    run_id = "run-20261229T121500Z-202"
    run_dir = runs_root / run_id
    state = {
        "run_id": run_id,
        "driver": "oc_runipd",
        "schema_version": 2,
        "created_at": "2026-12-29T12:15:00Z",
        "updated_at": "2026-12-29T12:25:00Z",
        "queue": [
            {
                "position": 1,
                "id6": "34mub-ses61",
                "action": "execute",
                "status": "executed",
                "attempts": [
                    {
                        "number": 1,
                        "disposition": "failed-safely",
                        "turn_correction": {"attempt": 1, "of": 2},
                    },
                    {"number": 2, "disposition": "executed"},
                ],
            },
            {
                "position": 2,
                "id6": "57faf-dun31",
                "action": "validate",
                "status": "executed",
                "attempts": [{"number": 1, "disposition": "executed"}],
            },
        ],
    }
    _write_json(run_dir / "state.json", state)

    # Attempt 1 primary execute turn -> "execute".
    _write_jsonl(
        run_dir / "sessions" / "01-34mub-ses61-attempt-1.jsonl",
        [_oc_step_event("2026-12-29T12:15:05Z")],
    )
    # Attempt 2 unsuffixed primary turn after turn_correction -> "correction".
    _write_jsonl(
        run_dir / "sessions" / "01-34mub-ses61-attempt-2.jsonl",
        [_oc_step_event("2026-12-29T12:16:05Z")],
    )
    # Attempt 2 verify turn on same retry attempt -> MUST remain "verify".
    _write_jsonl(
        run_dir / "sessions" / "01-34mub-ses61-verify-attempt-2.jsonl",
        [_oc_step_event("2026-12-29T12:17:05Z")],
    )
    # Attempt 2 nogo-answer-reask turn on same retry attempt -> MUST remain "nogo-answer-reask".
    _write_jsonl(
        run_dir / "sessions" / "01-34mub-ses61-attempt-2-nogo-answer-reask.jsonl",
        [_oc_step_event("2026-12-29T12:18:05Z")],
    )
    # Item 2 unsuffixed validate turn -> "audit".
    _write_jsonl(
        run_dir / "sessions" / "02-57faf-dun31-attempt-1.jsonl",
        [_oc_step_event("2026-12-29T12:19:05Z")],
    )

    rows = run_index._extract_turn_steps(
        run_dir, run_id, state, repo, runs_root, events=[]
    )
    summary = [
        (r["item_position"], r["attempt_no"], r["turn_role"], r["turn_index"])
        for r in rows
    ]
    assert summary == [
        (1, 1, "execute", 1),
        (1, 2, "correction", 1),
        (1, 2, "nogo-answer-reask", 1),
        (1, 2, "verify", 1),
        (2, 1, "audit", 1),
    ]


def test_parse_session_steps_with_attribution_and_prompt1_dedup(
    tmp_path: Path,
) -> None:
    repo, runs_root, conn = _init_repo_and_cache(tmp_path)
    conn.close()
    run_id = "run-20261229T123000Z-203"
    run_dir = runs_root / run_id
    session_file = run_dir / "sessions" / "01-34mub-ses61-attempt-1.jsonl"
    _write_jsonl(
        session_file,
        [
            {
                "type": "text",
                "timestamp": "2026-12-29T12:30:00Z",
                "part": {"text": "AW-ITEM: E-01\n"},
            },
            _oc_step_event("2026-12-29T12:30:02Z"),
            # Bad unknown marker followed by TWO steps must count as 1 attribution_error.
            {
                "type": "text",
                "timestamp": "2026-12-29T12:30:03Z",
                "part": {"text": "AW-ITEM: E-99\n"},
            },
            _oc_step_event("2026-12-29T12:30:04Z"),
            _oc_step_event("2026-12-29T12:30:05Z"),
            # Bad invalid marker immediately followed by valid marker (0 steps in between) still counts as +1.
            {
                "type": "text",
                "timestamp": "2026-12-29T12:30:06Z",
                "part": {"text": "AW-ITEM: INVALID\nAW-ITEM: V-01\nAW-REVIEW: DONE\n"},
            },
            _oc_step_event("2026-12-29T12:30:07Z"),
        ],
    )

    ctx = run_index.build_privacy_context(repo, runs_root)
    first_ep, steps, attr_errors = run_index._parse_session_steps_with_attribution(
        session_file, ctx, known_item_ids={"E-01", "V-01"}
    )
    assert first_ep is not None
    assert [s["item_id"] for s in steps] == [
        "E-01",
        "unattributed",
        "unattributed",
        "V-01",
    ]
    assert attr_errors == 2

    # Legacy 2-tuple signature stays unchanged.
    ep2, steps2 = run_index._parse_session_steps(session_file, ctx)
    assert ep2 == first_ep
    assert [s["item_id"] for s in steps2] == ["E-01", "E-99", "E-99", "V-01"]

    # Prompt 1 pair deduplication in _extract_turn_steps (only one review-step turn_index=1).
    dedup_run = runs_root / "run-20261229T124000Z-204"
    dedup_state = {
        "run_id": "run-20261229T124000Z-204",
        "driver": "oc_runipd",
        "queue": [
            {
                "position": 1,
                "id6": "57faf-dun31",
                "action": "review",
                "attempts": [{"number": 1, "disposition": "reviewed"}],
            }
        ],
    }
    p1_ev = [_oc_step_event("2026-12-29T12:40:01Z")]
    _write_jsonl(dedup_run / "sessions" / "01-57faf-dun31-attempt-1.jsonl", p1_ev)
    _write_jsonl(
        dedup_run / "sessions" / "01-57faf-dun31-attempt-1-review-step-01-plan.jsonl",
        p1_ev,
    )
    _write_jsonl(
        dedup_run / "sessions" / "01-57faf-dun31-attempt-1-review-step-02-r1.jsonl",
        [_oc_step_event("2026-12-29T12:41:01Z")],
    )
    dedup_rows = run_index._extract_turn_steps(
        dedup_run, "run-20261229T124000Z-204", dedup_state, repo, runs_root, events=[]
    )
    assert [(r["turn_role"], r["turn_index"]) for r in dedup_rows] == [
        ("review-step", 1),
        ("review-step", 2),
    ]
