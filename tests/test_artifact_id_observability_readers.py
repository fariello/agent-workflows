"""Behavioral core tests for dual-format artifact ID support in run observability readers.

Covers spec 76yeh-wib20 (R1, R2.1, R4.3, R5.1-R5.3, AC-1, AC-2) for:
- agent_workflows.run_dashboard (collect_rows session filename parsing and _attach_redo_counts)
- agent_workflows.run_viewer (extract_identity_parts short-stem parsing)
- agent_workflows.run_analytics_telemetry (validate_event for ipd_id6 and set_id)
- agent_workflows.aw_profile (_infer_role_from_filename attempt log matching)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import aw_profile, run_viewer, runner_shared
from agent_workflows import run_analytics_telemetry as tel
from agent_workflows import run_dashboard as dash

pytestmark = pytest.mark.core


def _write_minimal_oc_session(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    events = [
        {"type": "step_start", "timestamp": 1_787_949_977_000, "part": {}},
        {
            "type": "step_finish",
            "timestamp": 1_787_949_978_000,
            "part": {
                "tokens": {
                    "total": 110,
                    "input": 100,
                    "output": 10,
                    "reasoning": 0,
                    "cache": {"write": 0, "read": 0},
                },
                "cost": 0.05,
            },
        },
    ]
    path.write_text(
        "\n".join(json.dumps(ev) for ev in events) + "\n",
        encoding="utf-8",
    )


def _write_unclaimed_session_run(
    tmp_path: Path, run_id: str, session_filenames: list[str]
) -> Path:
    run_dir = tmp_path / "runs" / run_id
    sess_dir = run_dir / "sessions"
    sess_dir.mkdir(parents=True, exist_ok=True)
    for name in session_filenames:
        _write_minimal_oc_session(sess_dir / name)
    state = {
        "run_id": run_id,
        "started_at": "2026-12-04T19:00:00+00:00",
        "driver": {"id": "oc_runipd"},
        "options": {"opencode": "opencode", "model": "uri/some-model"},
        "queue": [],
    }
    (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")
    return run_dir


def _minimal_telemetry_event(**overrides: Any) -> dict[str, Any]:
    event: dict[str, Any] = {
        "schema_version": tel.TELEMETRY_SCHEMA_VERSION,
        "event_kind": "start",
        "execution_id": "exec-01",
        "wall_timestamp": "2026-12-04T19:00:00Z",
        "monotonic_offset_seconds": 0.0,
    }
    event.update(overrides)
    return event


class TestRunDashboardDualFormat:
    def test_collect_rows_parses_id10_and_legacy_id6_session_filenames(
        self, tmp_path: Path
    ) -> None:
        run_dir = _write_unclaimed_session_run(
            tmp_path,
            "run-20261204T190000Z-101",
            [
                "01-43bim-tox82-attempt-1.jsonl",
                "01-43bim-tox82-verify-attempt-1.jsonl",
                "01-43bim-tox82-attempt-2-gate-answer.jsonl",
                "02-99mu2h-attempt-1.jsonl",
            ],
        )

        rows, info = dash.collect_rows([run_dir], cache_path=None)

        assert info["sessions"] == 4
        observed = sorted((r["id6"], r["attempt"], r["role"]) for r in rows)
        assert observed == [
            ("43bim-tox82", 1, "main"),
            ("43bim-tox82", 1, "verify"),
            ("43bim-tox82", 2, "gate-answer"),
            ("99mu2h", 1, "main"),
        ]

    @pytest.mark.parametrize(
        "bad_filename",
        [
            "01-43bimtox82-attempt-1.jsonl",
            "01-43BIM-TOX82-attempt-1.jsonl",
            "01-03bim-tox82-attempt-1.jsonl",
            "01-43lim-tox82-attempt-1.jsonl",
        ],
    )
    def test_collect_rows_rejects_malformed_session_filenames(
        self, tmp_path: Path, bad_filename: str
    ) -> None:
        run_dir = _write_unclaimed_session_run(
            tmp_path,
            "run-20261204T190000Z-102",
            [bad_filename],
        )

        rows, _ = dash.collect_rows([run_dir], cache_path=None)

        assert len(rows) == 1
        assert rows[0]["id6"] == ""

    def test_session_name_regex_rejects_trailing_newline(self) -> None:
        assert dash._SESSION_NAME_RE.match("01-43bim-tox82-attempt-1.jsonl\n") is None
        assert dash._SESSION_NAME_RE.match("01-99mu2h-attempt-1.jsonl\n") is None

    @pytest.mark.parametrize("artifact_id", ["43bim-tox82", "99mu2h"])
    def test_attach_redo_counts_routes_attempt_retry_key_for_both_id_formats(
        self, artifact_id: str
    ) -> None:
        rows: list[dict[str, Any]] = [
            {"id6": artifact_id, "role": "main", "attempt": 1, "start": 100},
            {"id6": artifact_id, "role": "main", "attempt": 2, "start": 200},
            {"id6": artifact_id, "role": "main", "attempt": 3, "start": 300},
        ]
        events = [
            {
                "event": "ipd-turn-retry",
                "id6": artifact_id,
                "idempotency_key": f"{artifact_id}:attempt-2",
            }
        ]

        dash._attach_redo_counts(rows, events)

        assert [r["turn_retries"] for r in rows] == [0, 1, 0]
        assert [r["redo_total"] for r in rows] == [0, 1, 0]

    @pytest.mark.parametrize(
        "artifact_id,unmatched_key",
        [
            ("43bim-tox82", "43bim-tox82:verify-attempt-2"),
            ("99mu2h", "99mu2h:verify-attempt-2"),
            ("43bim-tox82", "43bim-tox82:attempt-2\n"),
            ("43bim-tox82", "43bimtox82:attempt-2"),
        ],
    )
    def test_attach_redo_counts_leaves_verify_and_malformed_retry_keys_unmatched(
        self, artifact_id: str, unmatched_key: str
    ) -> None:
        assert dash._RETRY_KEY_RE.match(unmatched_key) is None

        rows: list[dict[str, Any]] = [
            {"id6": artifact_id, "role": "main", "attempt": 1, "start": 100},
            {"id6": artifact_id, "role": "main", "attempt": 2, "start": 200},
            {"id6": artifact_id, "role": "main", "attempt": 3, "start": 300},
        ]
        events = [
            {
                "event": "ipd-turn-retry",
                "id6": artifact_id,
                "idempotency_key": unmatched_key,
            }
        ]

        dash._attach_redo_counts(rows, events)

        # Because the key stays unmatched, attempt 2 is never targeted directly;
        # _attach_redo_counts falls back to cands[-1] (attempt 3), matching legacy behavior.
        assert rows[1]["turn_retries"] == 0
        assert rows[2]["turn_retries"] == 1


class TestRunViewerShortStems:
    @pytest.mark.parametrize(
        "stem,expected_set,expected_id",
        [
            ("artifact-ids-43bim-tox82", "artifact-ids", "43bim-tox82"),
            ("artifact-ids-99mu2h", "artifact-ids", "99mu2h"),
            ("metastore-10pev-diw99", "metastore", "10pev-diw99"),
            ("a-43bim-tox82", "a", "43bim-tox82"),
        ],
    )
    def test_extract_identity_parts_parses_dual_format_short_stems(
        self, stem: str, expected_set: str, expected_id: str
    ) -> None:
        assert run_viewer.extract_identity_parts(raw_str=stem) == (
            "-",
            expected_set,
            "-",
            expected_id,
        )
        assert run_viewer.extract_identity_parts(
            raw_str=stem, path="unrelated-path"
        ) == ("-", expected_set, "-", expected_id)

    @pytest.mark.parametrize(
        "bad_stem",
        [
            "artifact-ids-43bimtox82",
            "artifact-ids-43BIM-TOX82",
            "artifact-ids-03bim-tox82",
            "artifact-ids-43lim-tox82",
            "artifact-ids-43bim-tox82\n",
            "artifact-ids-99mu2h\n",
            "43bim-tox82",
        ],
    )
    def test_extract_identity_parts_does_not_parse_malformed_short_stems_as_ids(
        self, bad_stem: str
    ) -> None:
        date, set_id, num, id6_val = run_viewer.extract_identity_parts(raw_str=bad_stem)
        assert date == "-"
        assert num == "-"
        assert id6_val == "-"
        assert set_id == bad_stem


class TestRunAnalyticsTelemetryValidation:
    @pytest.mark.parametrize("valid_id", ["43bim-tox82", "10pev-diw99", "99mu2h"])
    def test_validate_event_accepts_dual_format_ipd_id6(self, valid_id: str) -> None:
        validated = tel.validate_event(_minimal_telemetry_event(ipd_id6=valid_id))
        assert validated["ipd_id6"] == valid_id

    @pytest.mark.parametrize(
        "invalid_id",
        [
            "43BIM-TOX82",
            "03bim-tox82",
            "43lim-tox82",
            "43bimtox82",
            "99mu2h\n",
            "43bim-tox82\n",
            "../43bim-tox82",
            "43bim-tox\uff18\uff12",
        ],
    )
    def test_validate_event_refuses_invalid_ipd_id6(self, invalid_id: str) -> None:
        with pytest.raises(tel.SchemaRefusal) as caught:
            tel.validate_event(_minimal_telemetry_event(ipd_id6=invalid_id))
        assert caught.value.key == "ipd_id6"

    @pytest.mark.parametrize(
        "valid_set_id",
        [
            "artifact-ids",
            "runanalytics",
            "a-b",
            "ab",
            "multi-part-set-id-01",
            "a" + "b" * 31,
        ],
    )
    def test_validate_event_accepts_alphanumeric_and_hyphenated_set_id(
        self, valid_set_id: str
    ) -> None:
        validated = tel.validate_event(_minimal_telemetry_event(set_id=valid_set_id))
        assert validated["set_id"] == valid_set_id

    @pytest.mark.parametrize(
        "invalid_set_id",
        [
            "a--b",
            "-ab",
            "ab-",
            "10.0.0.5",
            "ses_9f3a",
            "a/b",
            "a:b",
            "Artifact",
            "artifact-ids\n",
            "a",
            "a" * 33,
            "host name",
        ],
    )
    def test_validate_event_refuses_unsafe_or_malformed_set_id(
        self, invalid_set_id: str
    ) -> None:
        with pytest.raises(tel.SchemaRefusal) as caught:
            tel.validate_event(_minimal_telemetry_event(set_id=invalid_set_id))
        assert caught.value.key == "set_id"

    def test_telemetry_safe_context_preserves_id10_and_hyphenated_set_id(self) -> None:
        safe = runner_shared.telemetry_safe_context(
            {
                "ipd_id6": "43bim-tox82",
                "set_id": "artifact-ids",
                "phase": "execute",
            }
        )
        assert safe["ipd_id6"] == "43bim-tox82"
        assert safe["set_id"] == "artifact-ids"
        assert safe["phase"] == "execute"


class TestAwProfileAttemptFilenameMatching:
    @pytest.mark.parametrize(
        "filename,expected",
        [
            ("01-43bim-tox82-attempt-1.jsonl", ("43bim-tox82", 1, "main")),
            ("01-99mu2h-attempt-1.jsonl", ("99mu2h", 1, "main")),
            ("01-43BIM-TOX82-attempt-2-verify.jsonl", ("43bim-tox82", 2, "verify")),
            ("43bim-tox82-attempt-3-reask.jsonl", ("43bim-tox82", 3, "reask")),
            ("02-99MU2H-attempt-1-recovery.jsonl", ("99mu2h", 1, "recovery")),
        ],
    )
    def test_infer_role_from_filename_accepts_dual_format_ids(
        self, filename: str, expected: tuple[str, int, str]
    ) -> None:
        assert aw_profile._infer_role_from_filename(filename) == expected

    @pytest.mark.parametrize(
        "bad_filename",
        [
            "01-43bim-tox82-attempt-1.jsonl\n",
            "01-99mu2h-attempt-1.jsonl\n",
            "01-43bim-to\u212a82-attempt-1.jsonl",
            "01-99mu2\u212a-attempt-1.jsonl",
            "01-43bimtox82-attempt-1.jsonl",
            "01-03bim-tox82-attempt-1.jsonl",
            "01-43lim-tox82-attempt-1.jsonl",
        ],
    )
    def test_infer_role_from_filename_rejects_newline_kelvin_and_invalid_ids(
        self, bad_filename: str
    ) -> None:
        assert aw_profile._infer_role_from_filename(bad_filename) == (
            None,
            None,
            "other",
        )
