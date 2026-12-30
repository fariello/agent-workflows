"""Behavioral CLI tests for ``aw runs import-turns`` (`agent_workflows/turn_cli.py`).

Covers IPD ``66cut-mow28`` (E-01, E-02, E-04 / V-01, V-04) and specification ``11dih-koc76``
requirement R-02 and acceptance criterion AC-02 across human, ``--json``, and ``--agent``
(``aw.agent/v1``) output modes using real git repositories and simulated crashed runs.
"""

from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import subprocess
from typing import Any

import pytest

from agent_workflows import (
    agent_schema,
    artifact_meta as meta,
    cli,
    platform_lock,
)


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
    assert proc.returncode == 0, (
        f"git {' '.join(args)} failed (rc={proc.returncode}):\n"
        f"stdout: {proc.stdout}\nstderr: {proc.stderr}"
    )
    return proc


def _init_repo(repo: Path) -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.name", "Test Agent")
    _git(repo, "config", "user.email", "test-agent@example.com")
    _git(repo, "config", "commit.gpgsign", "false")
    (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps({"metadata_schema": 2}) + "\n", encoding="utf-8"
    )
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n", encoding="utf-8"
    )
    _git(repo, "add", ".gitignore", ".aw/config/project.json")
    _git(repo, "commit", "-q", "-m", "initial commit")
    return repo


def _seed_plan(repo: Path, id6: str) -> Path:
    rel_path = f"plans/pending/20261229-demo-01-{id6}-sample.ipd.md"
    doc_path = repo / ".aw" / "records" / rel_path
    doc_path.parent.mkdir(parents=True, exist_ok=True)
    doc_path.write_text(
        f"---\nid: {id6}\nstatus: approved\n---\n"
        "# IPD: Sample Plan\n\n"
        "## Goal\n\nDeliver sample feature.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "- [ ] E-01 Implement helper.\n"
        "  - Depends on: none\n"
        "  - Expected outcome: Helper works.\n"
        "  - Execution state: pending\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: pytest output\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n",
        encoding="utf-8",
    )
    ev = {
        "v": 1,
        "seq": 1,
        "append": 1,
        "at": "2026-12-29T09:00:00Z",
        "actor": {"tool": "aw"},
        "op": "create",
        "path": rel_path,
        "fields": {
            "id": id6,
            "type": "ipd",
            "status": "approved",
            "title": f"Sample plan {id6}",
            "set": "demo",
            "order": 1,
        },
    }
    log_path = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    log_path.write_bytes(meta.encode_event(ev).encode("utf-8"))
    _git(repo, "add", f".aw/records/{rel_path}", f".aw/records/meta/{id6}.jsonl")
    _git(repo, "commit", "-q", "-m", f"seed plan {id6}")
    return log_path


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(r) + "\n" for r in records),
        encoding="utf-8",
    )
    return path


def _run_cli(argv: list[str]) -> tuple[int, str, str]:
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    with redirect_stdout(out_buf), redirect_stderr(err_buf):
        try:
            rc = cli.main(argv)
        except SystemExit as exc:
            rc = int(exc.code) if isinstance(exc.code, int) else 1
    return rc, out_buf.getvalue(), err_buf.getvalue()


def _turn_events(repo: Path, id6: str) -> list[dict[str, Any]]:
    ctx = meta.legacy_context(repo)
    with meta.ephemeral_if_uninitialized():
        hist = meta.history(id6, project_context=ctx)
    return [ev for ev in hist if ev.get("op") == "turn"]


def _seed_crashed_run(repo: Path, run_id: str, id6: str) -> Path:
    """Create a simulated crashed run with one ended execute turn and one cut-off verify turn."""
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    sessions = run_dir / "sessions"
    sessions.mkdir(parents=True, exist_ok=True)

    # Ended execute turn (OpenCode session format).
    _write_jsonl(
        sessions / f"01-{id6}-attempt-1.jsonl",
        [
            {
                "type": "text",
                "timestamp": "2026-12-29T10:00:01Z",
                "part": {"text": "AW-ITEM: E-01\nWorking on helper."},
            },
            {
                "type": "step_finish",
                "timestamp": "2026-12-29T10:00:10Z",
                "part": {
                    "type": "step-finish",
                    "model": "claude-sonnet-4",
                    "provider": "anthropic",
                    "cost": 0.12,
                    "tokens": {"input": 1000, "output": 200, "total": 1200},
                    "time": {"start": 1798538401000, "end": 1798538410000},
                },
            },
        ],
    )

    # Cut-off verify turn (no ended_at in dispatch -> outcome: "interrupted").
    _write_jsonl(
        sessions / f"01-{id6}-verify-attempt-1.jsonl",
        [
            {
                "type": "text",
                "timestamp": "2026-12-29T10:01:01Z",
                "part": {"text": "AW-ITEM: V-01\nRunning tests."},
            },
            {
                "type": "step_finish",
                "timestamp": "2026-12-29T10:01:15Z",
                "part": {
                    "type": "step-finish",
                    "model": "claude-sonnet-4",
                    "provider": "anthropic",
                    "cost": 0.05,
                    "tokens": {"input": 400, "output": 100, "total": 500},
                    "time": {"start": 1798538461000, "end": 1798538475000},
                },
            },
        ],
    )

    state = {
        "run_id": run_id,
        "driver": "oc_runipd",
        "runner": "oc",
        "repo": str(repo),
        "queue": [
            {
                "position": 1,
                "id6": id6,
                "artifact_type": "ipd",
                "action": "execute",
                "status": "running",
                "attempts": [
                    {
                        "number": 1,
                        "status": "running",
                        "turn_dispatches": [
                            {
                                "item_position": 1,
                                "attempt": 1,
                                "turn_role": "execute",
                                "turn_index": 1,
                                "log_suffix": "",
                                "log_path": f"sessions/01-{id6}-attempt-1.jsonl",
                                "started_at": "2026-12-29T10:00:00Z",
                                "ended_at": "2026-12-29T10:00:12Z",
                                "outcome": "succeeded",
                            },
                            {
                                "item_position": 1,
                                "attempt": 1,
                                "turn_role": "verify",
                                "turn_index": 1,
                                "log_suffix": "verify",
                                "log_path": f"sessions/01-{id6}-verify-attempt-1.jsonl",
                                "started_at": "2026-12-29T10:01:00Z",
                            },
                        ],
                    }
                ],
            }
        ],
    }
    (run_dir / "state.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
    return run_dir


@pytest.mark.core
def test_import_turns_dry_run_import_and_idempotency(tmp_path: Path) -> None:
    """--dry-run previews with zero writes; import appends ended+cut-off turns once; repeat is idempotent."""
    repo = _init_repo(tmp_path / "repo")
    id6 = "11bab-bob21"
    _seed_plan(repo, id6)
    run_id = "run-20261229T100000Z-10001"
    _seed_crashed_run(repo, run_id, id6)

    # 1. --dry-run preview (--agent mode): zero writes, outcome == "preview", applied == False.
    rc_dry, out_dry, err_dry = _run_cli(
        ["runs", "import-turns", run_id, "--dry-run", "--dir", str(repo), "--agent"]
    )
    assert rc_dry == 0, out_dry + err_dry
    rec_dry = json.loads(out_dry.strip())
    assert agent_schema.validate_agent_record(rec_dry) == []
    assert rec_dry["cmd"] == "runs import-turns"
    assert rec_dry["outcome"] == "preview"
    assert rec_dry["applied"] is False
    assert rec_dry["dry_run"] is True
    assert rec_dry["imported"] == 2
    assert _turn_events(repo, id6) == []

    # 2. Real import (--json mode): imports both execute (succeeded) and cut-off verify (interrupted).
    rc_imp, out_imp, err_imp = _run_cli(
        ["runs", "import-turns", run_id, "--repo", str(repo), "--json"]
    )
    assert rc_imp == 0, out_imp + err_imp
    payload_imp = json.loads(out_imp)
    assert payload_imp["cmd"] == "runs import-turns"
    assert payload_imp["ok"] is True
    assert payload_imp["imported"] == 2
    assert payload_imp["skipped_existing"] == 0

    turns = _turn_events(repo, id6)
    assert len(turns) == 2
    by_role = {ev["turn_role"]: ev for ev in turns}
    assert by_role["execute"]["outcome"] == "succeeded"
    assert by_role["verify"]["outcome"] == "interrupted"

    # 3. Repeat run (human mode + --agent mode): strictly idempotent, zero duplicates.
    rc_rep, out_rep, err_rep = _run_cli(
        ["runs", "--dir", str(repo), "import-turns", run_id]
    )
    assert rc_rep == 0, out_rep + err_rep
    assert "imported=0" in out_rep
    assert "skipped_existing=2" in out_rep
    assert len(_turn_events(repo, id6)) == 2

    rc_rep_a, out_rep_a, err_rep_a = _run_cli(
        ["runs", "--repo", str(repo), "import-turns", run_id, "--agent"]
    )
    assert rc_rep_a == 0, out_rep_a + err_rep_a
    rec_rep = json.loads(out_rep_a.strip())
    assert agent_schema.validate_agent_record(rec_rep) == []
    assert rec_rep["cmd"] == "runs import-turns"
    assert rec_rep["imported"] == 0
    assert rec_rep["skipped_existing"] == 2


@pytest.mark.core
def test_import_turns_refuses_live_run_and_skips_adhoc_prompt(tmp_path: Path) -> None:
    """Live driver.lock is refused at exit 1 with zero writes; adhoc-prompt skips cleanly at exit 0."""
    repo = _init_repo(tmp_path / "repo")
    id6 = "22cab-cob32"
    _seed_plan(repo, id6)

    # Live run holding driver.lock -> exit 1 without writing.
    live_id = "run-20261229T101000Z-20002"
    live_dir = _seed_crashed_run(repo, live_id, id6)
    lock_path = live_dir / "driver.lock"
    with platform_lock.held(lock_path):
        rc_live, out_live, err_live = _run_cli(
            ["runs", "import-turns", live_id, "--dir", str(repo), "--agent"]
        )
        assert rc_live == 1, out_live + err_live
        rec_live = json.loads(out_live.strip())
        assert agent_schema.validate_agent_record(rec_live) == []
        assert rec_live["cmd"] == "runs import-turns"
        assert rec_live["exit"] == 1
        assert rec_live["outcome"] == "fail"
        assert rec_live["refused_live"] is True
        assert "driver.lock" in rec_live["error"]

        rc_live_h, out_live_h, err_live_h = _run_cli(
            ["runs", "import-turns", live_id, "--dir", str(repo)]
        )
        assert rc_live_h == 1
        assert "driver.lock" in err_live_h
    assert _turn_events(repo, id6) == []

    # Adhoc-prompt run -> exit 0, outcome == "skipped", zero writes.
    adhoc_id = "run-20261229T102000Z-30003"
    adhoc_dir = repo / ".aw" / "records" / "runs" / adhoc_id
    adhoc_dir.mkdir(parents=True, exist_ok=True)
    (adhoc_dir / "state.json").write_text(
        json.dumps(
            {
                "run_id": adhoc_id,
                "run_kind": "adhoc-prompt",
                "queue": [
                    {
                        "position": 1,
                        "id6": "adhoc0",
                        "artifact_type": "adhoc-prompt",
                        "action": "execute",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    rc_ad, out_ad, err_ad = _run_cli(
        ["runs", "import-turns", adhoc_id, "--dir", str(repo), "--agent"]
    )
    assert rc_ad == 0, out_ad + err_ad
    rec_ad = json.loads(out_ad.strip())
    assert agent_schema.validate_agent_record(rec_ad) == []
    assert rec_ad["cmd"] == "runs import-turns"
    assert rec_ad["outcome"] == "skipped"
    assert rec_ad["skipped_reason"] == "adhoc-prompt"
    assert rec_ad["imported"] == 0

    rc_ad_h, out_ad_h, err_ad_h = _run_cli(
        ["runs", "import-turns", adhoc_id, "--dir", str(repo)]
    )
    assert rc_ad_h == 0, out_ad_h + err_ad_h
    assert "adhoc-prompt" in out_ad_h


@pytest.mark.core
def test_import_turns_omitted_missing_ambiguous_corrupt_and_help(
    tmp_path: Path,
) -> None:
    """Omitted <run-id> exits 2; missing/ambiguous/corrupt run exits 1; --help describes flags/exits."""
    repo = _init_repo(tmp_path / "repo")

    # Omitted <run-id> -> exit 2 across human, --json, and --agent.
    rc_h, _out_h, err_h = _run_cli(["runs", "import-turns", "--dir", str(repo)])
    assert rc_h == 2
    assert "missing required <run-id>" in err_h

    rc_j, out_j, _err_j = _run_cli(
        ["runs", "import-turns", "--dir", str(repo), "--json"]
    )
    assert rc_j == 2
    assert json.loads(out_j)["exit"] == 2

    rc_a, out_a, _err_a = _run_cli(
        ["runs", "import-turns", "--dir", str(repo), "--agent"]
    )
    assert rc_a == 2
    rec_a = json.loads(out_a.strip())
    assert agent_schema.validate_agent_record(rec_a) == []
    assert rec_a["cmd"] == "runs import-turns"
    assert rec_a["kind"] == "error"
    assert rec_a["exit"] == 2
    assert rec_a["outcome"] == "cannot-run"

    # Missing run ID -> exit 1.
    rc_miss, out_miss, _err_miss = _run_cli(
        ["runs", "import-turns", "run-does-not-exist", "--dir", str(repo), "--agent"]
    )
    assert rc_miss == 1
    rec_miss = json.loads(out_miss.strip())
    assert agent_schema.validate_agent_record(rec_miss) == []
    assert rec_miss["cmd"] == "runs import-turns"
    assert rec_miss["exit"] == 1
    assert "not found" in rec_miss["error"]

    # Ambiguous substring matching two runs -> exit 1 without picking an arbitrary run.
    runs_root = repo / ".aw" / "records" / "runs"
    (runs_root / "run-20261229-ambig-aaa").mkdir(parents=True, exist_ok=True)
    (runs_root / "run-20261229-ambig-bbb").mkdir(parents=True, exist_ok=True)
    rc_amb, out_amb, _err_amb = _run_cli(
        ["runs", "import-turns", "ambig", "--dir", str(repo), "--agent"]
    )
    assert rc_amb == 1
    rec_amb = json.loads(out_amb.strip())
    assert agent_schema.validate_agent_record(rec_amb) == []
    assert rec_amb["cmd"] == "runs import-turns"
    assert rec_amb["exit"] == 1
    assert "ambiguous" in rec_amb["error"]

    # Corrupt run directory (missing state.json) -> exit 1 cleanly.
    corrupt_dir = runs_root / "run-20261229-corrupt-001"
    (corrupt_dir / "sessions").mkdir(parents=True, exist_ok=True)
    rc_cor, out_cor, _err_cor = _run_cli(
        [
            "runs",
            "import-turns",
            "run-20261229-corrupt-001",
            "--dir",
            str(repo),
            "--agent",
        ]
    )
    assert rc_cor == 1
    rec_cor = json.loads(out_cor.strip())
    assert agent_schema.validate_agent_record(rec_cor) == []
    assert rec_cor["cmd"] == "runs import-turns"
    assert rec_cor["exit"] == 1

    # --help describes command, flags, examples, and exit codes.
    rc_help, out_help, _err_help = _run_cli(["runs", "import-turns", "--help"])
    assert rc_help == 0
    assert "import-turns" in out_help
    assert "--dry-run" in out_help
    assert "--dir" in out_help
    assert "--repo" in out_help
    assert "Exit codes:" in out_help
    assert "interrupted" in out_help
