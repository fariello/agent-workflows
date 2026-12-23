"""Core behavioral tests for the read-only SQLite run index (spec 54kat-nex28, IPD 87nuf-yiz96)."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import socket
import sqlite3
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import artifact_meta as meta
from agent_workflows import platform_lock
from agent_workflows import project_context
from agent_workflows import run_index
from agent_workflows import runner_shared


def _init_repo_and_cache(tmp_path: Path) -> tuple[Path, Path, Path, sqlite3.Connection]:
    repo = tmp_path / "repo"
    records_root = repo / ".aw" / "records"
    state_root = repo / ".aw" / "state"
    runs_root = records_root / "runs"
    records_root.mkdir(parents=True)
    state_root.mkdir(parents=True)
    conn = meta.open_cache(records_root, state_root)
    return repo, runs_root, state_root, conn


def _make_state(
    run_id: str,
    repo: Path,
    *,
    driver: dict[str, Any] | None = None,
    queue: list[dict[str, Any]] | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    state: dict[str, Any] = {
        "schema_version": 1,
        "run_id": run_id,
        "repo": str(repo),
        "created_at": "2026-12-19T10:00:00Z",
        "updated_at": "2026-12-19T10:05:00Z",
        "driver": driver
        if driver is not None
        else {
            "id": "oc_runipd",
            "path": "/external/driver/path/oc_runipd.py",
            "sha256": "deadbeef" * 8,
        },
        "selectors": ["runindex"],
        "options": {"dry_run": False, "max_attempts": 2},
        "run_order": "dependency-depth",
        "driver_restarts": 1,
        "git": {"commit": "abc1234", "aw_version": "2.0.0", "dirty": False},
        "manifest": str(repo / ".aw" / "records" / "runs" / run_id / "manifest.json"),
        "manifest_sha256": "11" * 32,
        "runbook": str(repo / ".aw" / "records" / "runs" / run_id / "runbook.md"),
        "runbook_sha256": "22" * 32,
        "host_capabilities": {"isolate_worktree": True},
        "queue": queue if queue is not None else [],
    }
    if extra:
        state.update(extra)
    return state


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _snapshot_tree(root: Path) -> dict[str, tuple[bytes, int]]:
    snap: dict[str, tuple[bytes, int]] = {}
    if not root.exists():
        return snap
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        st = p.lstat()
        if p.is_file():
            snap[rel] = (p.read_bytes(), st.st_mtime_ns)
        elif p.is_dir():
            snap[rel + "/"] = (b"<DIR>", st.st_mtime_ns)
    return snap


def _bump_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    prev_mtime = path.stat().st_mtime_ns if path.exists() else 0
    path.write_text(content, encoding="utf-8")
    new_mtime = max(path.stat().st_mtime_ns, prev_mtime + 1_000_000)
    os.utime(path, ns=(new_mtime, new_mtime))


def test_multi_host_core_tables_renames_legacy_tokens_and_collections(
    tmp_path: Path,
) -> None:
    repo, runs_root, _state_root, conn = _init_repo_and_cache(tmp_path)
    try:
        host_cases = [
            (
                "run-20261219T010000Z-1",
                {
                    "id": "oc_runipd",
                    "path": "/secret/bin/oc_runipd.py",
                    "sha256": "aa" * 32,
                },
                "oc",
                "oc_runipd",
                "87nuf-yiz96",
                "dependency-blocked",
                "substantially-complete",
            ),
            (
                "run-20261219T020000Z-2",
                {"path": "/legacy/tools/ipdrunner/runipd.py", "sha256": "bb" * 32},
                "oc",
                "runipd",
                "a1b2c3",
                "failed-safely",
                "failed-safely",
            ),
            (
                "run-20261219T030000Z-3",
                {"path": "/legacy/tools/ipdrunner/ipdrunner.py", "sha256": "cc" * 32},
                "oc",
                "ipdrunner",
                "z9y8x7",
                "executed",
                "executed",
            ),
            (
                "run-20261219T040000Z-4",
                {"id": "agy_runipd", "path": "/opt/agy_runipd.py", "sha256": "dd" * 32},
                "agy",
                "agy_runipd",
                "34mub-ses61",
                "executed",
                "executed",
            ),
            (
                "run-20261219T050000Z-5",
                {
                    "id": "kiro_runipd",
                    "path": "/opt/kiro_runipd.py",
                    "sha256": "ee" * 32,
                },
                "kiro",
                "kiro_runipd",
                "57faf-dun31",
                "executed",
                "executed",
            ),
            (
                "run-20261219T060000Z-6",
                {
                    "id": "codex_runipd",
                    "path": "/opt/codex_runipd.py",
                    "sha256": "ff" * 32,
                },
                "codex",
                "codex_runipd",
                "79yus-tak74",
                "executed",
                "executed",
            ),
            (
                "run-20261219T070000Z-7",
                {"path": "/opt/custom/future_runipd.py", "sha256": "12" * 32},
                "future",
                "future_runipd",
                "28sut-fag42",
                "executed",
                "executed",
            ),
        ]

        for (
            run_id,
            driver,
            _expected_host,
            _expected_driver,
            art_id,
            item_status,
            att_disp,
        ) in host_cases:
            run_dir = runs_root / run_id
            lane_dir = repo / ".aw" / "worktrees" / art_id
            sub_dir = lane_dir / ".aw" / "state" / "lane-submissions" / run_id
            posture: Any = (
                {
                    "host": "agy",
                    "denial_posture": "workspace-sandbox",
                    "lane_root": str(lane_dir),
                    "external_debug": "/etc/secret/posture.conf",
                }
                if run_id.endswith("-4")
                else "default-posture"
            )
            state = _make_state(
                run_id,
                repo,
                driver=driver,
                queue=[
                    {
                        "position": 1,
                        "id6": art_id,
                        "artifact_type": "ipd",
                        "action": "execute",
                        "initial_status": "approved",
                        "status": item_status,
                        "kind": "child",
                        "setid": "runindex",
                        "order": 1,
                        "from_backlog": "82xeg-xaz38",
                        "needs_input": False,
                        "run_state_status": "terminal",
                        "dependencies": [{"kind": "executed", "target": "87nuf-yiz96"}],
                        "custom_item_tag": "keep-me",
                        "attempts": [
                            {
                                "number": 1,
                                "action": "execute",
                                "worktree_lane_id": f"lane-{art_id}",
                                "worktree_branch": f"aw/{art_id}",
                                "worktree_base": "000111",
                                "worktree_disposition": "created",
                                "starting_head": "000111",
                                "ending_head": "222333",
                                "starting_status": "approved",
                                "ending_status": "executed",
                                "model": "test-model",
                                "model_source": "config",
                                "host_posture": posture,
                                "prompt_sha256": "99" * 32,
                                "started_at": "2026-12-19T10:01:00Z",
                                "ended_at": "2026-12-19T10:04:00Z",
                                "exit_code": 0,
                                "disposition": att_disp,
                                "finalized": True,
                                "integrated": "fast-forward integrated to main",
                                "integration_signal": "verifier",
                                "integration_detail": "clean merge",
                                "corrections_made": (
                                    ["fix one", "fix two"]
                                    if run_id.endswith("-4")
                                    else ([] if run_id.endswith("-2") else 0)
                                ),
                                "corroboration_verdict": "confirmed",
                                "verify_model": "verify-model",
                                "verify_exit_code": 0,
                                "verify_has_evidence": True,
                                "verify_verdict_state": "verified",
                                "verify_verdict_recognized": True,
                                "verification_status": "verified",
                                "questions_verdict": {"verdict": "absent"},
                                "tests_run": ["python3 -m pytest tests/test_ok.py"],
                                "custom_attempt_flag": 42,
                            }
                        ],
                    }
                ],
                extra={"custom_run_meta": "run-extra-value"},
            )
            _write_json(run_dir / "state.json", state)
            _write_json(run_dir / "manifest.json", {"run_id": run_id})
            _write_json(
                run_dir / "collections" / f"01-{art_id}-attempt-1.json",
                {
                    "status": "complete",
                    "lane_root": str(lane_dir),
                    "lane_submission_root": str(sub_dir),
                    "external_path": "/var/secret/outside/file.txt",
                    "files_copied": 3,
                },
            )
            (run_dir / "events.jsonl").write_text(
                json.dumps(
                    {
                        "at": "2026-12-19T10:01:00Z",
                        "event": "attempt-started",
                        "id6": art_id,
                        "position": 1,
                        "detail": {"worktree": str(lane_dir)},
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            prompt_file = run_dir / "prompts" / f"01-{art_id}.md"
            prompt_file.parent.mkdir(parents=True, exist_ok=True)
            prompt_file.write_bytes(b"prompt body text\n")
            session_file = run_dir / "sessions" / f"01-{art_id}-attempt-1.jsonl"
            session_file.parent.mkdir(parents=True, exist_ok=True)
            session_file.write_text('{"type":"step"}\n', encoding="utf-8")
            (run_dir / "execution-report.md").write_text("# Report\n", encoding="utf-8")
            lane_report = (
                run_dir / "lane-reports" / f"01-{art_id}-attempt-1-execution-report.md"
            )
            lane_report.parent.mkdir(parents=True, exist_ok=True)
            lane_report.write_text("# Lane Report\n", encoding="utf-8")
            (run_dir / "crash.log").write_text("no crash\n", encoding="utf-8")
            (run_dir / "driver.lock").write_text("", encoding="utf-8")

        result = meta.refresh_run_index(conn, repo)
        assert result.runs_indexed == len(host_cases)
        assert result.coverage_status == "complete"
        assert result.incomplete_runs == ()
        assert result.runs_root == ".aw/records/runs"

        # Verify runs rows across all hosts and generations.
        runs_by_id = {
            r[0]: r
            for r in conn.execute(
                "SELECT run_id, host, driver, driver_sha256, terminal, extra_json FROM runs"
            ).fetchall()
        }
        for (
            run_id,
            driver,
            expected_host,
            expected_driver,
            _art_id,
            _ist,
            _ad,
        ) in host_cases:
            row = runs_by_id[run_id]
            assert row[1] == expected_host
            assert row[2] == expected_driver
            assert row[3] == driver["sha256"]
            assert row[4] == 1
            extra = json.loads(row[5])
            assert extra["custom_run_meta"] == "run-extra-value"
            assert "path" not in extra.get("driver", {})
            assert driver["path"] not in row[5]

        # Verify run_items renames and verbatim historical status tokens.
        items_by_run = {
            r[0]: r
            for r in conn.execute(
                "SELECT run_id, position, id6, plan_role, set_id, order_nn, item_status, extra_json "
                "FROM run_items"
            ).fetchall()
        }
        r1_item = items_by_run["run-20261219T010000Z-1"]
        assert r1_item[2] == "87nuf-yiz96"
        assert r1_item[3] == "child"
        assert r1_item[4] == "runindex"
        assert r1_item[5] == 1
        assert r1_item[6] == "dependency-blocked"
        assert json.loads(r1_item[7])["custom_item_tag"] == "keep-me"

        r2_item = items_by_run["run-20261219T020000Z-2"]
        assert r2_item[2] == "a1b2c3"
        assert r2_item[6] == "failed-safely"

        # Verify attempts renames, dict host_posture, verbatim disposition, corrections count, and collections.
        att_rows = {
            r[0]: r
            for r in conn.execute(
                "SELECT run_id, id6, lane_id, prompt_digest, host_posture, disposition, extra_json, corrections_made "
                "FROM attempts"
            ).fetchall()
        }
        r1_att = att_rows["run-20261219T010000Z-1"]
        assert r1_att[1] == "87nuf-yiz96"
        assert r1_att[2] == "lane-87nuf-yiz96"
        assert r1_att[3] == "99" * 32
        assert r1_att[4] == "default-posture"
        assert r1_att[5] == "substantially-complete"
        assert r1_att[7] == 0
        r1_extra = json.loads(r1_att[6])
        assert r1_extra["custom_attempt_flag"] == 42
        assert r1_extra["collection"]["status"] == "complete"
        assert r1_extra["collection"]["files_copied"] == 3
        assert r1_extra["collection"]["lane_root"] == ".aw/worktrees/87nuf-yiz96"
        assert "external_path" not in r1_extra["collection"]

        r2_att = att_rows["run-20261219T020000Z-2"]
        assert r2_att[7] == 0

        r4_att = att_rows["run-20261219T040000Z-4"]
        assert r4_att[7] == 2
        r4_posture = json.loads(r4_att[4])
        assert r4_posture["host"] == "agy"
        assert r4_posture["denial_posture"] == "workspace-sandbox"
        assert r4_posture["lane_root"] == ".aw/worktrees/34mub-ses61"
        assert "external_debug" not in r4_posture

        # Verify run_events and run_files on run 1.
        ev_rows = conn.execute(
            "SELECT ordinal, event, id6, position, payload_json FROM run_events "
            "WHERE run_id = 'run-20261219T010000Z-1'"
        ).fetchall()
        assert len(ev_rows) == 1
        assert ev_rows[0][0] == 1
        assert ev_rows[0][1] == "attempt-started"
        assert ev_rows[0][2] == "87nuf-yiz96"
        assert ev_rows[0][3] == 1
        assert (
            json.loads(ev_rows[0][4])["detail"]["worktree"]
            == ".aw/worktrees/87nuf-yiz96"
        )

        file_rows = {
            r[0]: (r[1], r[2], r[3])
            for r in conn.execute(
                "SELECT rel_path, file_role, size, content_digest FROM run_files "
                "WHERE run_id = 'run-20261219T010000Z-1'"
            ).fetchall()
        }
        assert file_rows["prompts/01-87nuf-yiz96.md"][0] == "prompt"
        assert (
            file_rows["prompts/01-87nuf-yiz96.md"][2]
            == hashlib.sha256(b"prompt body text\n").hexdigest()
        )
        assert file_rows["sessions/01-87nuf-yiz96-attempt-1.jsonl"][0] == "session"
        assert file_rows["execution-report.md"][0] == "report"
        assert (
            file_rows["lane-reports/01-87nuf-yiz96-attempt-1-execution-report.md"][0]
            == "lane-report"
        )
        assert file_rows["crash.log"][0] == "other"
        # Excluded from run_files: driver.lock and structured inputs indexed in other tables.
        assert "driver.lock" not in file_rows
        assert "state.json" not in file_rows
        assert "events.jsonl" not in file_rows
        assert "manifest.json" not in file_rows
        assert "collections/01-87nuf-yiz96-attempt-1.json" not in file_rows
    finally:
        conn.close()


@pytest.mark.core
def test_recursive_privacy_filtering_and_path_relativization(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, runs_root, _state_root, conn = _init_repo_and_cache(tmp_path)
    try:
        monkeypatch.setattr(
            socket, "gethostname", lambda: "secret-workstation-99.local"
        )
        monkeypatch.setenv("USER", "canaryuser77")

        run_id = "run-20261219T120000Z-99"
        run_dir = runs_root / run_id
        in_repo_worktree = repo / ".aw" / "worktrees" / "87nuf-yiz96"
        in_runs_prompt = run_dir / "prompts" / "01-87nuf-yiz96.md"
        external_path = tmp_path / "outside_repo" / "private.txt"

        # Assemble synthetic sensitive tokens from fragments so this test file stays self-clean.
        ses_pfx = "ses" + "_"
        posix_home_root = "/" + "home/" + "canaryuser77"
        mac_home_root = "/" + "Users/" + "bob"
        win_home_root = "C:\\" + "Users\\" + "bob"

        ses_c1 = ses_pfx + "CANARY000111222"
        ses_c2 = ses_pfx + "CANARY333444555"
        ses_c3 = ses_pfx + "CANARY666777888"
        ses_c4 = ses_pfx + "CANARY999000111"
        ses_nested = ses_pfx + "NESTED123456789"
        ses_top1 = ses_pfx + "TOPLEVEL1234567"
        ses_top2 = ses_pfx + "TOPLEVEL9876543"
        ses_ev1 = ses_pfx + "EVENT123456789"
        ses_ev2 = ses_pfx + "EVENT987654321"

        state = _make_state(
            run_id,
            repo,
            driver={
                "id": "oc_runipd",
                "path": posix_home_root + "/private/oc_runipd.py",
                "sha256": "ab" * 32,
            },
            queue=[
                {
                    "position": 1,
                    "id6": "87nuf-yiz96",
                    "action": "execute",
                    "status": "executed",
                    "attempts": [
                        {
                            "number": 1,
                            "disposition": "executed",
                            "session_id": ses_c1,
                            "verify_session_id": ses_c2,
                            "sessionID": ses_c3,
                            "resume_session": ses_c4,
                            "argv": ["opencode", "--secret-flag", "canary-argv-val"],
                            "command_line": "opencode run secret",
                            "carrier_verification_prompt": "SECRET_CARRIER_PROMPT_TEXT",
                            "defect_reask_prompt": "SECRET_DEFECT_PROMPT_TEXT",
                            "worktree": str(in_repo_worktree),
                            "prompt": str(in_runs_prompt),
                            "verify_log": str(external_path),
                            "integration_detail": "failed on secret-workstation-99",
                            "nested": {
                                "keep_value": "safe-nested-ok",
                                "lock_detail": f"held lock at {repo}/.aw/records/runs/integration.lock",
                                "set_sessions": {"runindex": ses_nested},
                                "session_turn_counts": {ses_nested: 5},
                                "owner_note": "owned by canaryuser77",
                                "host_note": "secret-workstation-99.local",
                                "win_path": win_home_root + r"\secret\file.txt",
                                "mac_path": mac_home_root + "/secret/file.txt",
                                "in_repo_list": [
                                    str(in_repo_worktree),
                                    str(external_path),
                                ],
                            },
                        }
                    ],
                }
            ],
            extra={
                "set_sessions": {"runindex": ses_top1},
                "session_turn_counts": {ses_top1: 2},
                "session_id": ses_top2,
                "options": {
                    "dry_run": False,
                    "argv": ["aw", "oc", "run", "--secret"],
                },
            },
        )
        _write_json(run_dir / "state.json", state)
        (run_dir / "events.jsonl").write_text(
            json.dumps(
                {
                    "at": "2026-12-19T12:00:01Z",
                    "event": "host-checked",
                    "id6": "87nuf-yiz96",
                    "position": 1,
                    "session_id": ses_ev1,
                    "verify_session_id": ses_ev2,
                    "argv": ["secret-cmd"],
                    "carrier_verification_prompt": "SECRET_EVENT_PROMPT",
                    "machine": "secret-workstation-99",
                    "operator": "canaryuser77",
                    "external_ref": str(external_path),
                    "in_tree_ref": str(in_repo_worktree),
                    "safe_code": "ok-event",
                }
            )
            + "\n",
            encoding="utf-8",
        )

        res = run_index.refresh_run_index(conn, repo)
        assert res.runs_indexed == 1
        assert res.incomplete_runs == ()

        # Dump every cell across all 9 run tables and assert zero leaked tokens.
        all_text_parts: list[str] = []
        for tbl in meta.RUN_INDEX_TABLES:
            for row in conn.execute(f"SELECT * FROM {tbl}").fetchall():
                for cell in row:
                    if cell is not None:
                        all_text_parts.append(str(cell))
        joined = "\n".join(all_text_parts)

        forbidden_substrings = [
            ses_pfx + "CANARY",
            ses_pfx + "NESTED",
            ses_pfx + "TOPLEVEL",
            ses_pfx + "EVENT",
            "set_sessions",
            "session_turn_counts",
            "canary-argv-val",
            "SECRET_CARRIER_PROMPT_TEXT",
            "SECRET_DEFECT_PROMPT_TEXT",
            "SECRET_EVENT_PROMPT",
            "secret-workstation-99",
            "canaryuser77",
            "outside_repo",
            win_home_root,
            mac_home_root,
            posix_home_root,
        ]
        for token in forbidden_substrings:
            assert (
                token not in joined
            ), f"Forbidden token leaked into run tables: {token!r}"

        # Confirm safe values and relativized in-tree paths were preserved.
        att_extra = json.loads(
            conn.execute(
                "SELECT extra_json FROM attempts WHERE run_id = ?", (run_id,)
            ).fetchone()[0]
        )
        assert att_extra["worktree"] == ".aw/worktrees/87nuf-yiz96"
        assert att_extra["prompt"] == f"{run_id}/prompts/01-87nuf-yiz96.md"
        assert "verify_log" not in att_extra
        assert att_extra["nested"]["keep_value"] == "safe-nested-ok"
        assert (
            att_extra["nested"]["lock_detail"]
            == "held lock at .aw/records/runs/integration.lock"
        )
        assert str(repo) not in joined
        assert att_extra["nested"]["in_repo_list"] == [".aw/worktrees/87nuf-yiz96"]

        ev_payload = json.loads(
            conn.execute(
                "SELECT payload_json FROM run_events WHERE run_id = ?", (run_id,)
            ).fetchone()[0]
        )
        assert ev_payload["safe_code"] == "ok-event"
        assert ev_payload["in_tree_ref"] == ".aw/worktrees/87nuf-yiz96"
        assert "external_ref" not in ev_payload
        assert "machine" not in ev_payload
        assert "operator" not in ev_payload
    finally:
        conn.close()


@pytest.mark.core
def test_read_only_guarantee_on_existing_and_absent_runs_root(tmp_path: Path) -> None:
    repo, runs_root, _state_root, conn = _init_repo_and_cache(tmp_path)
    try:
        # 1. Absent runs_root: must return unknown and must NOT create runs_root.
        assert not runs_root.exists()
        res_empty = run_index.refresh_run_index(conn, repo)
        assert res_empty.runs_indexed == 0
        assert res_empty.coverage_status == "unknown"
        assert res_empty.incomplete_runs == ()
        assert not runs_root.exists()

        # 2. Populated runs_root: byte-for-byte and mtime_ns snapshot identical before & after.
        run_id = "run-20261219T130000Z-1"
        run_dir = runs_root / run_id
        _write_json(
            run_dir / "state.json",
            _make_state(
                run_id,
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
        (run_dir / "events.jsonl").write_text(
            json.dumps({"at": "2026-12-19T13:00:01Z", "event": "done"}) + "\n",
            encoding="utf-8",
        )
        prompt_p = run_dir / "prompts" / "01-87nuf-yiz96.md"
        prompt_p.parent.mkdir(parents=True, exist_ok=True)
        prompt_p.write_text("immutable prompt\n", encoding="utf-8")

        before = _snapshot_tree(runs_root)
        res1 = run_index.refresh_run_index(conn, repo)
        res2 = run_index.refresh_run_index(conn, repo, force=True)
        after = _snapshot_tree(runs_root)

        assert res1.runs_indexed == 1
        assert res2.runs_indexed == 1
        assert before == after
    finally:
        conn.close()


@pytest.mark.core
def test_reserved_analytics_subtree_skipped_under_canonical_and_custom_roots(
    tmp_path: Path,
) -> None:
    repo, runs_root, _state_root, conn = _init_repo_and_cache(tmp_path)
    try:
        for root_dir in (runs_root, tmp_path / "custom_runs_box"):
            # Seed analytics/cache/run-fake and analytics/snapshots/run-* plus corrupt analytics file.
            _write_json(
                root_dir / "analytics" / "cache" / "run-fake" / "state.json",
                _make_state("run-fake", repo),
            )
            _write_json(
                root_dir
                / "analytics"
                / "snapshots"
                / "run-20261201T000000Z-1"
                / "state.json",
                _make_state("run-20261201T000000Z-1", repo),
            )
            (root_dir / "analytics" / "state.json").write_text(
                "{broken json", encoding="utf-8"
            )

            res = run_index.refresh_run_index(conn, repo, runs_root=root_dir)
            assert res.runs_indexed == 0
            assert res.coverage_status == "unknown"
            assert res.incomplete_runs == ()
            assert conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 0
    finally:
        conn.close()


def test_duplicate_id6_queue_positions_mismatched_attempt_id6_and_ambiguous_join(
    tmp_path: Path,
) -> None:
    repo, runs_root, _state_root, conn = _init_repo_and_cache(tmp_path)
    try:
        run_id = "run-20261219T140000Z-dup"
        run_dir = runs_root / run_id
        _write_json(
            run_dir / "state.json",
            _make_state(
                run_id,
                repo,
                queue=[
                    {
                        "position": 1,
                        "id6": "87nuf-yiz96",
                        "action": "review",
                        "status": "executed",
                        "attempts": [{"number": 1, "disposition": "executed"}],
                    },
                    {
                        "position": 2,
                        "id6": "87nuf-yiz96",
                        "action": "execute",
                        "status": "executed",
                        "attempts": [
                            {
                                "number": 1,
                                "id6": "87nuf-yiz96",
                                "disposition": "executed",
                            }
                        ],
                    },
                ],
            ),
        )

        # Also seed a run whose attempt explicitly declares a conflicting id6.
        bad_run_id = "run-20261219T140100Z-mismatch"
        _write_json(
            runs_root / bad_run_id / "state.json",
            _make_state(
                bad_run_id,
                repo,
                queue=[
                    {
                        "position": 1,
                        "id6": "87nuf-yiz96",
                        "action": "execute",
                        "status": "executed",
                        "attempts": [
                            {
                                "number": 1,
                                "id6": "34mub-ses61",
                                "disposition": "executed",
                            }
                        ],
                    }
                ],
            ),
        )

        res = run_index.refresh_run_index(conn, repo)
        assert res.runs_indexed == 1
        assert res.coverage_status == "incomplete"
        assert [inc.run_id for inc in res.incomplete_runs] == [bad_run_id]
        assert "does not match" in res.incomplete_runs[0].reason

        # Verify distinct item_position rows exist for the duplicate id6 run.
        att_keys = conn.execute(
            "SELECT item_position, attempt_no, id6 FROM attempts WHERE run_id = ? "
            "ORDER BY item_position",
            (run_id,),
        ).fetchall()
        assert att_keys == [(1, 1, "87nuf-yiz96"), (2, 1, "87nuf-yiz96")]

        # Ambiguous join without item_position returns both rows and explains the ambiguity.
        ambig = meta.join_event_attempt(conn, run_id, 1)
        assert ambig.ambiguous is True
        assert ambig.ambiguity_reason is not None
        assert "item_position=1" in ambig.ambiguity_reason
        assert "item_position=2" in ambig.ambiguity_reason
        assert "87nuf-yiz96" in ambig.ambiguity_reason
        assert [r["item_position"] for r in ambig.rows] == [1, 2]
        assert ambig.runs_indexed == 1

        # Exact join with item_position returns only that row with ambiguous=False.
        exact = meta.join_event_attempt(conn, run_id, 1, item_position=2)
        assert exact.ambiguous is False
        assert exact.ambiguity_reason is None
        assert len(exact.rows) == 1
        assert exact.rows[0]["item_position"] == 2
        assert exact.rows[0]["action"] == "execute"
    finally:
        conn.close()


def test_freshness_live_lock_deletion_root_switch_version_bump_and_isolation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, runs_root, _state_root, conn = _init_repo_and_cache(tmp_path)
    try:
        # 1. Terminal run with all input families to test fingerprint invalidation.
        run_id = "run-20261219T150000Z-fresh"
        run_dir = runs_root / run_id
        _write_json(
            run_dir / "state.json",
            _make_state(
                run_id,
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
        _write_json(run_dir / "manifest.json", {"v": 1})
        _write_json(run_dir / "collections" / "01-87nuf-yiz96-attempt-1.json", {"v": 1})
        _write_json(run_dir / "questions" / "q1.json", {"v": 1})
        _write_json(run_dir / "answers" / "q1.json", {"v": 1})
        _bump_file(
            run_dir / "sessions" / "01-87nuf-yiz96-attempt-1.jsonl", '{"step":1}\n'
        )
        _bump_file(run_dir / "prompts" / "01-87nuf-yiz96.md", "prompt v1\n")

        first = run_index.refresh_run_index(conn, repo)
        assert first.refreshed_runs == (run_id,)
        assert first.skipped_runs == ()

        # Unchanged terminal run is skipped.
        noop = run_index.refresh_run_index(conn, repo)
        assert noop.skipped_runs == (run_id,)
        assert noop.refreshed_runs == ()

        # Editing each input family individually invalidates source_fingerprint and refreshes.
        input_edits = [
            (run_dir / "manifest.json", json.dumps({"v": 2})),
            (
                run_dir / "collections" / "01-87nuf-yiz96-attempt-1.json",
                json.dumps({"v": 2}),
            ),
            (run_dir / "questions" / "q1.json", json.dumps({"v": 2})),
            (run_dir / "answers" / "q1.json", json.dumps({"v": 2})),
            (
                run_dir / "sessions" / "01-87nuf-yiz96-attempt-1.jsonl",
                '{"step":1}\n{"step":2}\n',
            ),
            (run_dir / "prompts" / "01-87nuf-yiz96.md", "prompt v2\n"),
        ]
        prev_fp = conn.execute(
            "SELECT source_fingerprint FROM runs WHERE run_id = ?", (run_id,)
        ).fetchone()[0]
        for target_path, new_text in input_edits:
            _bump_file(target_path, new_text)
            step_res = run_index.refresh_run_index(conn, repo)
            assert step_res.refreshed_runs == (
                run_id,
            ), f"Edit to {target_path} did not refresh"
            new_fp = conn.execute(
                "SELECT source_fingerprint FROM runs WHERE run_id = ?", (run_id,)
            ).fetchone()[0]
            assert new_fp != prev_fp
            prev_fp = new_fp

        # 2. Live run with held driver.lock re-indexes without blocking.
        live_id = "run-20261219T150100Z-live"
        live_dir = runs_root / live_id
        _write_json(
            live_dir / "state.json",
            _make_state(
                live_id,
                repo,
                queue=[
                    {
                        "position": 1,
                        "id6": "34mub-ses61",
                        "action": "execute",
                        "status": "running",
                        "attempts": [{"number": 1, "disposition": "running"}],
                    }
                ],
            ),
        )
        held = platform_lock.acquire(live_dir / "driver.lock")
        try:
            res_live1 = run_index.refresh_run_index(conn, repo)
            assert live_id in res_live1.refreshed_runs
            assert run_id in res_live1.skipped_runs
            term_flag = conn.execute(
                "SELECT terminal FROM runs WHERE run_id = ?", (live_id,)
            ).fetchone()[0]
            assert term_flag == 0

            # Second refresh while still locked must re-index live run (never skipped).
            res_live2 = run_index.refresh_run_index(conn, repo)
            assert live_id in res_live2.refreshed_runs
            assert live_id not in res_live2.skipped_runs
        finally:
            held.release()

        # 3. Deleting a run directory removes its rows from all nine tables.
        shutil.rmtree(live_dir)
        res_del = run_index.refresh_run_index(conn, repo)
        assert res_del.deleted_runs == (live_id,)
        for tbl in meta.RUN_INDEX_TABLES:
            count = conn.execute(
                f"SELECT COUNT(*) FROM {tbl} WHERE run_id = ?", (live_id,)
            ).fetchone()[0]
            assert count == 0, f"{tbl} still holds deleted run {live_id}"

        # 4. Malformed state.json and truncated events.jsonl isolate beside healthy siblings
        #    and re-attempt cleanly once repaired.
        bad_state_id = "run-20261219T150200Z-badstate"
        (runs_root / bad_state_id).mkdir(parents=True, exist_ok=True)
        (runs_root / bad_state_id / "state.json").write_text(
            "{corrupt", encoding="utf-8"
        )

        bad_ev_id = "run-20261219T150300Z-badev"
        _write_json(
            runs_root / bad_ev_id / "state.json",
            _make_state(
                bad_ev_id,
                repo,
                queue=[
                    {
                        "position": 1,
                        "id6": "57faf-dun31",
                        "action": "execute",
                        "status": "executed",
                        "attempts": [{"number": 1, "disposition": "executed"}],
                    }
                ],
            ),
        )
        (runs_root / bad_ev_id / "events.jsonl").write_text(
            '{"at":"2026-12-19T15:03:00Z","event":"ok"}\n{"truncated": true',
            encoding="utf-8",
        )

        bad_col_id = "run-20261219T150350Z-badcol"
        _write_json(
            runs_root / bad_col_id / "state.json",
            _make_state(
                bad_col_id,
                repo,
                queue=[
                    {
                        "position": 1,
                        "id6": "79yus-tak74",
                        "action": "execute",
                        "status": "executed",
                        "attempts": [{"number": 1, "disposition": "executed"}],
                    }
                ],
            ),
        )
        col_path = (
            runs_root / bad_col_id / "collections" / "01-79yus-tak74-attempt-1.json"
        )
        col_path.parent.mkdir(parents=True, exist_ok=True)
        col_path.write_text("{bad collection json", encoding="utf-8")

        unreadable_id = "run-20261219T150400Z-unreadable"
        unreadable_dir = runs_root / unreadable_id
        _write_json(unreadable_dir / "state.json", _make_state(unreadable_id, repo))
        check_chmod = hasattr(os, "geteuid") and os.geteuid() != 0
        if check_chmod:
            os.chmod(unreadable_dir, 0o000)

        try:
            iso_res = run_index.refresh_run_index(conn, repo)
            iso_ids = {inc.run_id for inc in iso_res.incomplete_runs}
            assert bad_state_id in iso_ids
            assert bad_ev_id in iso_ids
            assert bad_col_id in iso_ids
            if check_chmod:
                assert unreadable_id in iso_ids
            assert iso_res.coverage_status == "incomplete"
            # Healthy sibling remains indexed; damaged runs have zero rows committed.
            assert (
                conn.execute(
                    "SELECT COUNT(*) FROM runs WHERE run_id = ?", (run_id,)
                ).fetchone()[0]
                == 1
            )
            for broken in (bad_state_id, bad_ev_id, bad_col_id):
                assert (
                    conn.execute(
                        "SELECT COUNT(*) FROM runs WHERE run_id = ?", (broken,)
                    ).fetchone()[0]
                    == 0
                )
            assert (
                conn.execute(
                    "SELECT COUNT(*) FROM run_events WHERE run_id = ?", (bad_ev_id,)
                ).fetchone()[0]
                == 0
            )
        finally:
            if check_chmod:
                os.chmod(unreadable_dir, 0o755)
            shutil.rmtree(unreadable_dir)
            shutil.rmtree(runs_root / bad_col_id)

        # Repair damaged runs and verify subsequent refresh re-attempts and indexes them.
        _write_json(
            runs_root / bad_state_id / "state.json",
            _make_state(
                bad_state_id,
                repo,
                queue=[
                    {
                        "position": 1,
                        "id6": "28sut-fag42",
                        "action": "execute",
                        "status": "executed",
                        "attempts": [{"number": 1, "disposition": "executed"}],
                    }
                ],
            ),
        )
        _bump_file(
            runs_root / bad_ev_id / "events.jsonl",
            '{"at":"2026-12-19T15:03:00Z","event":"ok"}\n',
        )
        repaired_res = run_index.refresh_run_index(conn, repo)
        assert repaired_res.incomplete_runs == ()
        assert repaired_res.coverage_status == "complete"
        assert bad_state_id in repaired_res.refreshed_runs
        assert bad_ev_id in repaired_res.refreshed_runs
        assert repaired_res.runs_indexed == 3

        # 5. Switching runs_root to a second directory with a colliding run_id resets all 9 tables.
        other_root = tmp_path / "other_runs_root"
        _write_json(
            other_root / run_id / "state.json",
            _make_state(
                run_id,
                repo,
                driver={"id": "agy_runipd", "sha256": "77" * 32},
                queue=[
                    {
                        "position": 1,
                        "id6": "79yus-tak74",
                        "action": "execute",
                        "status": "executed",
                        "attempts": [{"number": 1, "disposition": "executed"}],
                    }
                ],
            ),
        )
        switch_res = run_index.refresh_run_index(conn, repo, runs_root=other_root)
        assert switch_res.reset_triggered is True
        assert switch_res.runs_indexed == 1
        assert switch_res.runs_root == str(other_root.resolve())
        switched_run = conn.execute(
            "SELECT host, driver FROM runs WHERE run_id = ?", (run_id,)
        ).fetchone()
        assert switched_run == ("agy", "agy_runipd")
        # Old runs from the previous root must be gone.
        assert conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 1

        # 6. Bumping RUN_READER_VERSION resets and re-indexes with the new version in meta.
        fp_before_bump = conn.execute(
            "SELECT source_fingerprint FROM runs WHERE run_id = ?", (run_id,)
        ).fetchone()[0]
        monkeypatch.setattr(run_index, "RUN_READER_VERSION", "2.0.0")
        bump_res = run_index.refresh_run_index(conn, repo, runs_root=other_root)
        assert bump_res.reset_triggered is True
        assert bump_res.refreshed_runs == (run_id,)
        assert (
            conn.execute(
                "SELECT value FROM meta WHERE key = 'run_reader_version'"
            ).fetchone()[0]
            == "2.0.0"
        )
        fp_after_bump = conn.execute(
            "SELECT source_fingerprint FROM runs WHERE run_id = ?", (run_id,)
        ).fetchone()[0]
        assert fp_after_bump != fp_before_bump
    finally:
        conn.close()


def _seed_structured_run(runs_root: Path, run_id: str, repo: Path) -> Path:
    """Create one terminal run directory with 11 regular files across subdirectories."""
    run_dir = runs_root / run_id
    _write_json(
        run_dir / "state.json",
        _make_state(
            run_id,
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
    _write_json(run_dir / "manifest.json", {"run_id": run_id})
    (run_dir / "events.jsonl").write_text(
        json.dumps(
            {
                "at": "2026-12-19T10:01:00Z",
                "event": "attempt-started",
                "id6": "87nuf-yiz96",
                "position": 1,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    (run_dir / "telemetry.jsonl").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "run_id": run_id,
                "execution_id": "exec-01",
                "event_kind": "start",
                "phase": "execute",
                "position": 1,
                "attempt": 1,
                "wall_timestamp": "2026-12-19T10:01:00Z",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    _write_json(
        run_dir / "outcomes" / "01-87nuf-yiz96-attempt-1.json",
        {
            "run_id": run_id,
            "position": 1,
            "attempt": 1,
            "disposition": "executed",
        },
    )
    _write_json(
        run_dir / "questions" / "q1.json",
        {
            "question_id": "q1",
            "run_id": run_id,
            "position": 1,
            "status": "answered",
        },
    )
    _write_json(
        run_dir / "answers" / "q1.json",
        {
            "question_id": "q1",
            "run_id": run_id,
            "answered_at": "2026-12-19T10:02:00Z",
        },
    )
    _write_json(
        run_dir / "collections" / "01-87nuf-yiz96-attempt-1.json",
        {"status": "complete", "files_copied": 1},
    )
    prompt_p = run_dir / "prompts" / "01-87nuf-yiz96.md"
    prompt_p.parent.mkdir(parents=True, exist_ok=True)
    prompt_p.write_text("prompt body\n", encoding="utf-8")
    session_p = run_dir / "sessions" / "01-87nuf-yiz96-attempt-1.jsonl"
    session_p.parent.mkdir(parents=True, exist_ok=True)
    session_p.write_text('{"type":"step"}\n', encoding="utf-8")
    lane_report_p = (
        run_dir / "lane-reports" / "01-87nuf-yiz96-attempt-1-execution-report.md"
    )
    lane_report_p.parent.mkdir(parents=True, exist_ok=True)
    lane_report_p.write_text("# Lane Report\n", encoding="utf-8")
    return run_dir


def test_constant_resolve_project_context_calls_across_refresh_and_walks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, runs_root, _state_root, conn = _init_repo_and_cache(tmp_path)
    try:
        run_dirs = [
            _seed_structured_run(
                runs_root, f"run-20261219T16{idx:02d}00Z-{idx + 1}", repo
            )
            for idx in range(25)
        ]
        custom_runs_root = tmp_path / "custom_runs_box"
        for idx in range(3):
            _seed_structured_run(
                custom_runs_root, f"run-20261219T17{idx:02d}00Z-{idx + 1}", repo
            )
        empty_runs_root = tmp_path / "empty_runs_box"
        empty_runs_root.mkdir()

        call_count = 0
        orig_resolve = project_context.resolve_project_context

        def _counting_resolve(*args: Any, **kwargs: Any) -> Any:
            nonlocal call_count
            call_count += 1
            return orig_resolve(*args, **kwargs)

        monkeypatch.setattr(
            project_context, "resolve_project_context", _counting_resolve
        )

        # 1. Cold refresh across 25 runs (11 files each): <= 1 project-context lookup.
        call_count = 0
        cold = run_index.refresh_run_index(conn, repo)
        assert len(cold.refreshed_runs) == 25
        assert cold.incomplete_runs == ()
        assert call_count <= 1

        # 2. Warm no-op refresh across 25 runs: <= 1 project-context lookup.
        call_count = 0
        warm = run_index.refresh_run_index(conn, repo)
        assert len(warm.skipped_runs) == 25
        assert warm.refreshed_runs == ()
        assert warm.incomplete_runs == ()
        assert call_count <= 1

        # 3. Cold and warm refresh against a custom runs_root: <= 1 each.
        call_count = 0
        custom_cold = run_index.refresh_run_index(
            conn, repo, runs_root=custom_runs_root
        )
        assert len(custom_cold.refreshed_runs) == 3
        assert custom_cold.incomplete_runs == ()
        assert call_count <= 1

        call_count = 0
        custom_warm = run_index.refresh_run_index(
            conn, repo, runs_root=custom_runs_root
        )
        assert len(custom_warm.skipped_runs) == 3
        assert custom_warm.refreshed_runs == ()
        assert custom_warm.incomplete_runs == ()
        assert call_count <= 1

        # 4. Standalone walk helpers each trigger <= 1 lookup (and empty discovery triggers 0).
        call_count = 0
        discovered = run_index.discover_run_dirs(runs_root, repo_root=repo)
        assert len(discovered) == 25
        assert call_count <= 1

        call_count = 0
        relevant = run_index.run_index_relevant_files(run_dirs[0], repo_root=repo)
        assert len(relevant) == 11
        assert call_count <= 1

        call_count = 0
        fp = run_index.compute_source_fingerprint(run_dirs[0], repo_root=repo)
        assert fp.startswith("sha256:")
        assert call_count <= 1

        call_count = 0
        assert run_index.discover_run_dirs(empty_runs_root, repo_root=repo) == []
        assert call_count == 0
    finally:
        conn.close()


def test_cached_analytics_roots_preserve_exclusion_and_sibling_files(
    tmp_path: Path,
) -> None:
    repo, runs_root, _state_root, conn = _init_repo_and_cache(tmp_path)
    try:
        # 1. Canonical runs_root: nested analytics/, symlinked subdir into snapshots,
        #    and sibling analytics* paths inside a run directory.
        canonical_snap = runner_shared.analytics_snapshots_dir(repo) / "snap-run-1"
        _write_json(
            canonical_snap / "state.json",
            _make_state("snap-run-1", repo),
        )
        (canonical_snap / "leaked.md").write_text("do not index\n", encoding="utf-8")

        run_id = "run-20261219T180000Z-1"
        run_dir = _seed_structured_run(runs_root, run_id, repo)
        nested_analytics = run_dir / "analytics" / "cache" / "secret.md"
        nested_analytics.parent.mkdir(parents=True, exist_ok=True)
        nested_analytics.write_text("nested analytics secret\n", encoding="utf-8")
        (run_dir / "linked_snapshot").symlink_to(canonical_snap)

        sibling_dir_file = run_dir / "analytics_backup" / "note.md"
        sibling_dir_file.parent.mkdir(parents=True, exist_ok=True)
        sibling_dir_file.write_text("keep backup note\n", encoding="utf-8")
        sibling_file = run_dir / "analytics.json"
        sibling_file.write_text('{"keep": true}\n', encoding="utf-8")

        rel_paths = {
            p.relative_to(run_dir).as_posix()
            for p in run_index.run_index_relevant_files(run_dir, repo_root=repo)
        }
        assert "analytics/cache/secret.md" not in rel_paths
        assert "linked_snapshot/state.json" not in rel_paths
        assert "linked_snapshot/leaked.md" not in rel_paths
        assert "analytics_backup/note.md" in rel_paths
        assert "analytics.json" in rel_paths

        res_canon = run_index.refresh_run_index(conn, repo)
        assert res_canon.runs_indexed == 1
        assert res_canon.incomplete_runs == ()
        indexed_files = {
            row[0]
            for row in conn.execute(
                "SELECT rel_path FROM run_files WHERE run_id = ?", (run_id,)
            ).fetchall()
        }
        assert "analytics/cache/secret.md" not in indexed_files
        assert "linked_snapshot/leaked.md" not in indexed_files
        assert "analytics_backup/note.md" in indexed_files
        assert "analytics.json" in indexed_files

        # 2. Custom runs_root (not named 'runs'): symlinked subdir into <custom>/analytics/snapshots
        #    is pruned while sibling analytics* files remain indexed.
        custom_root = tmp_path / "custom_box"
        custom_snap = custom_root / "analytics" / "snapshots" / "snap-custom-1"
        custom_snap.mkdir(parents=True)
        (custom_snap / "leaked_custom.md").write_text(
            "custom analytics secret\n", encoding="utf-8"
        )
        custom_run_id = "run-20261219T180100Z-2"
        custom_run_dir = _seed_structured_run(custom_root, custom_run_id, repo)
        (custom_run_dir / "linked_custom_snap").symlink_to(custom_snap)
        custom_sibling = custom_run_dir / "analytics_backup" / "note.md"
        custom_sibling.parent.mkdir(parents=True, exist_ok=True)
        custom_sibling.write_text("keep custom backup\n", encoding="utf-8")
        (custom_run_dir / "analytics.json").write_text(
            '{"keep": true}\n', encoding="utf-8"
        )

        res_custom = run_index.refresh_run_index(conn, repo, runs_root=custom_root)
        assert res_custom.runs_indexed == 1
        assert res_custom.incomplete_runs == ()
        custom_indexed_files = {
            row[0]
            for row in conn.execute(
                "SELECT rel_path FROM run_files WHERE run_id = ?", (custom_run_id,)
            ).fetchall()
        }
        assert "linked_custom_snap/leaked_custom.md" not in custom_indexed_files
        assert "analytics_backup/note.md" in custom_indexed_files
        assert "analytics.json" in custom_indexed_files

        # 3. Symlinked run_dir passed directly to run_index_relevant_files whose target lies
        #    inside analytics/ returns [].
        symlink_run_dir = tmp_path / "run_dir_symlink_into_analytics"
        symlink_run_dir.symlink_to(canonical_snap)
        assert run_index.run_index_relevant_files(symlink_run_dir, repo_root=repo) == []

        # 4. runs_root pointed directly at canonical analytics_snapshots_dir discovers zero runs.
        snap_root = runner_shared.analytics_snapshots_dir(repo)
        assert run_index.discover_run_dirs(snap_root, repo_root=repo) == []
        res_snaps = run_index.refresh_run_index(conn, repo, runs_root=snap_root)
        assert res_snaps.runs_indexed == 0
        assert res_snaps.coverage_status == "unknown"
        assert res_snaps.incomplete_runs == ()
    finally:
        conn.close()
