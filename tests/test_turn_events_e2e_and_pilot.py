"""End-to-end shallow-clone, finalize/audit interop, runs analyze, and pilot tests for Set turnrecord.

Covers IPD ``87xec-raz90`` (E-04 / V-04) and specification ``11dih-koc76`` (G2, R-03, R-04,
R-07, AC-03, AC-04, AC-05, and Section 9 log-growth / write-cost measurement) strictly via
observable behavior with zero live host invocations and zero network calls.
"""

from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import io
import json
import math
from pathlib import Path
import socket
import subprocess
import time
from typing import Any
from unittest import mock

import pytest

from agent_workflows import (
    agent_schema,
    artifact_meta as meta,
    cli,
    runner_shared,
    turn_recording,
)
from tests.record_builder import RecordBuilder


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


def _init_repo(
    repo: Path,
    *,
    project_config: dict[str, Any] | None = None,
) -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.name", "Test Agent")
    _git(repo, "config", "user.email", "test-agent@example.com")
    _git(repo, "config", "commit.gpgsign", "false")
    cfg: dict[str, Any] = {"metadata_schema": 2}
    if project_config:
        cfg.update(project_config)
    (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps(cfg, indent=2) + "\n",
        encoding="utf-8",
    )
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n",
        encoding="utf-8",
    )
    _git(repo, "add", ".gitignore", ".aw/config/project.json")
    _git(repo, "commit", "-q", "-m", "initial commit")
    return repo


def _run_cli(argv: list[str]) -> tuple[int, str, str]:
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    with redirect_stdout(out_buf), redirect_stderr(err_buf):
        try:
            rc = cli.main(argv)
        except SystemExit as exc:
            rc = int(exc.code) if isinstance(exc.code, int) else 1
    return rc, out_buf.getvalue(), err_buf.getvalue()


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(r) + "\n" for r in records),
        encoding="utf-8",
    )
    return path


def _make_turn_payload(
    *,
    run_id: str,
    item_position: int = 1,
    attempt: int = 1,
    turn_role: str = "verify",
    turn_index: int = 1,
    host: str = "oc",
    model: str | None = "claude-sonnet-4",
    started_at: str = "2026-12-29T10:00:00Z",
    ended_at: str | None = "2026-12-29T10:01:00Z",
    wall_seconds: float | None = 60.0,
    tokens: dict[str, int] | None = None,
    cost_amount: str | None = None,
    cost_currency: str | None = None,
    cost_source: str | None = "host-recorded",
    outcome: str = "succeeded",
    items: list[dict[str, Any]],
) -> dict[str, Any]:
    ev: dict[str, Any] = {
        "run_id": run_id,
        "item_position": item_position,
        "attempt": attempt,
        "turn_role": turn_role,
        "turn_index": turn_index,
        "host": host,
        "started_at": started_at,
        "step_count": sum(int(it.get("step_count", 0)) for it in items),
        "outcome": outcome,
        "attribution": "self-reported",
        "attribution_errors": 0,
        "items": items,
    }
    if model is not None:
        ev["model"] = model
    if ended_at is not None:
        ev["ended_at"] = ended_at
    if wall_seconds is not None:
        ev["wall_seconds"] = wall_seconds
    if tokens is not None:
        ev["tokens"] = tokens
    if cost_amount is not None and cost_currency is not None:
        ev["cost"] = {"amount": cost_amount, "currency": cost_currency}
        if cost_source is not None:
            ev["cost_source"] = cost_source
    return ev


def _seed_plan_with_turns(
    repo: Path,
    id6: str,
    turn_payloads: list[dict[str, Any]],
    *,
    order: int = 1,
) -> None:
    rel_path = f"plans/pending/20261229-demo-{order:02d}-{id6}-sample.ipd.md"
    doc_path = repo / ".aw" / "records" / rel_path
    doc_path.parent.mkdir(parents=True, exist_ok=True)
    doc_path.write_text(
        f"---\nid: {id6}\nstatus: approved\n---\n# IPD: Sample {id6}\n",
        encoding="utf-8",
    )
    events: list[dict[str, Any]] = [
        {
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
                "title": f"Sample {id6}",
                "set": "demo",
                "order": order,
            },
        }
    ]
    for seq_no, body in enumerate(turn_payloads, start=2):
        events.append(
            {
                "v": 1,
                "seq": seq_no,
                "append": seq_no,
                "at": body.get("ended_at") or body["started_at"],
                "actor": {"tool": f"{body['host']}_runipd"},
                "op": "turn",
                **body,
            }
        )
    log_path = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    log_path.write_bytes("".join(meta.encode_event(e) for e in events).encode("utf-8"))
    _git(repo, "add", f".aw/records/{rel_path}", f".aw/records/meta/{id6}.jsonl")
    _git(repo, "commit", "-q", "-m", f"seed tracked turns for {id6}")


def _p95(values: list[float]) -> float:
    assert values
    ordered = sorted(values)
    idx = max(0, min(len(ordered) - 1, math.ceil(0.95 * len(ordered)) - 1))
    return ordered[idx]


# --------------------------------------------------------------------------------------
# (a) Real git clone --depth 1 end-to-end queries (11dih-koc76 AC-03, AC-04 part b)
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_shallow_clone_queries_v_item_medians_eur_conversion_and_show_with_runs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Real git clone --depth 1 answers V-item medians, offline EUR conversion, and show --with-runs."""
    origin = _init_repo(
        tmp_path / "origin",
        project_config={
            "currency_exchange_rates": {
                "USD->EUR": {
                    "rate": "0.92",
                    "source": "ECB",
                    "date": "2026-12-28",
                }
            }
        },
    )
    id6_a = "11bab-bob21"
    id6_b = "22cab-cob32"

    _seed_plan_with_turns(
        origin,
        id6_a,
        order=1,
        turn_payloads=[
            _make_turn_payload(
                run_id="run-20261229T100000Z-10101",
                item_position=1,
                turn_role="execute",
                tokens={"input": 900, "output": 300, "total": 1200},
                cost_amount="0.15",
                cost_currency="USD",
                wall_seconds=25.0,
                items=[
                    {
                        "item_id": "E-01",
                        "step_count": 2,
                        "tokens": {"input": 900, "output": 300, "total": 1200},
                        "cost": {"amount": "0.15", "currency": "USD"},
                        "wall_seconds": 25.0,
                    }
                ],
            ),
            _make_turn_payload(
                run_id="run-20261229T100000Z-10101",
                item_position=1,
                turn_role="verify",
                tokens={"input": 2200, "output": 800, "total": 3000},
                cost_amount="0.3",
                cost_currency="USD",
                wall_seconds=60.0,
                items=[
                    {
                        "item_id": "V-01",
                        "step_count": 1,
                        "tokens": {"input": 700, "output": 300, "total": 1000},
                        "cost": {"amount": "0.1", "currency": "USD"},
                        "wall_seconds": 20.0,
                    },
                    {
                        "item_id": "V-02",
                        "step_count": 2,
                        "tokens": {"input": 1500, "output": 500, "total": 2000},
                        "cost": {"amount": "0.2", "currency": "USD"},
                        "wall_seconds": 40.0,
                    },
                ],
            ),
        ],
    )
    _seed_plan_with_turns(
        origin,
        id6_b,
        order=2,
        turn_payloads=[
            _make_turn_payload(
                run_id="run-20261229T100500Z-10102",
                item_position=2,
                turn_role="verify",
                host="oc",
                tokens={"input": 3000, "output": 1000, "total": 4000},
                cost_amount="0.4",
                cost_currency="USD",
                wall_seconds=80.0,
                items=[
                    {
                        "item_id": "V-01",
                        "step_count": 2,
                        "tokens": {"input": 3000, "output": 1000, "total": 4000},
                        "cost": {"amount": "0.4", "currency": "USD"},
                        "wall_seconds": 80.0,
                    }
                ],
            ),
            # Antigravity turn: tokens recorded, cost omitted (NULL in SQLite; skipped by cost median).
            _make_turn_payload(
                run_id="run-20261229T100600Z-10103",
                item_position=2,
                turn_role="verify",
                host="agy",
                model="gemini-2.5-pro",
                tokens={"input": 2100, "output": 900, "reasoning": 400, "total": 3000},
                cost_amount=None,
                cost_currency=None,
                cost_source=None,
                wall_seconds=50.0,
                items=[
                    {
                        "item_id": "V-02",
                        "step_count": 1,
                        "tokens": {
                            "input": 2100,
                            "output": 900,
                            "reasoning": 400,
                            "total": 3000,
                        },
                        "wall_seconds": 50.0,
                    }
                ],
            ),
        ],
    )

    clone = tmp_path / "shallow_clone"
    _git(tmp_path, "clone", "--depth", "1", origin.as_uri(), str(clone))
    assert not (clone / ".aw" / "records" / "runs").exists()
    assert not (clone / ".aw" / "state" / "index.db").exists()

    # 1. V-item median tokens and cost in USD, labelled self-reported (human + --json + --agent).
    rc_h, out_h, err_h = _run_cli(
        ["runs", "turns", "--item-kind", "V", "--dir", str(clone)]
    )
    assert rc_h == 0, out_h + err_h
    assert "[self-reported]" in out_h
    assert "median=2500" in out_h
    assert "0.2 USD" in out_h

    rc_j, out_j, err_j = _run_cli(
        ["runs", "turns", "--item-kind", "V", "--json", "--dir", str(clone)]
    )
    assert rc_j == 0, out_j + err_j
    payload = json.loads(out_j)
    assert payload["ok"] is True
    assert payload["item_summary"]["attribution"] == "self-reported"
    assert payload["item_summary"]["count"] == 4
    # Tokens across 4 V-items: [1000, 2000, 3000, 4000] -> median 2500, total 10000
    assert payload["item_summary"]["tokens"]["total"] == {
        "total": 10000,
        "median": 2500,
        "samples": 4,
    }
    # Costs across 3 non-NULL USD V-items: [0.1, 0.2, 0.4] -> median 0.2, total 0.7
    assert payload["item_summary"]["cost"]["samples"] == 3
    assert payload["item_summary"]["cost"]["median"] == {
        "amount": "0.2",
        "currency": "USD",
        "converted": False,
    }
    assert payload["item_summary"]["cost"]["total"] == {
        "amount": "0.7",
        "currency": "USD",
        "converted": False,
    }
    assert all(r["attribution"] == "self-reported" for r in payload["turn_items"])

    rc_a, out_a, err_a = _run_cli(
        ["runs", "turns", "--item-kind", "V", "--agent", "--dir", str(clone)]
    )
    assert rc_a == 0, out_a + err_a
    agent_rec = json.loads(out_a.strip())
    assert agent_schema.validate_agent_record(agent_rec) == []
    assert agent_rec["item_summary"]["attribution"] == "self-reported"

    # 2. Offline EUR conversion with sockets hard-blocked (zero network calls).
    def _deny_network(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError(
            "network call forbidden during offline currency conversion"
        )

    monkeypatch.setattr(socket, "socket", _deny_network)
    monkeypatch.setattr(socket, "create_connection", _deny_network)

    rc_eh, out_eh, err_eh = _run_cli(
        ["runs", "turns", "--item-kind", "V", "--currency", "EUR", "--dir", str(clone)]
    )
    assert rc_eh == 0, out_eh + err_eh
    assert "[converted: rate=0.92 source=ECB date=2026-12-28]" in out_eh
    assert "0.184 EUR" in out_eh
    assert "[self-reported]" in out_eh

    rc_ej, out_ej, err_ej = _run_cli(
        [
            "runs",
            "turns",
            "--item-kind",
            "V",
            "--currency",
            "EUR",
            "--json",
            "--dir",
            str(clone),
        ]
    )
    assert rc_ej == 0, out_ej + err_ej
    eur_payload = json.loads(out_ej)
    assert eur_payload["item_summary"]["cost"]["median"]["amount"] == "0.184"
    assert eur_payload["item_summary"]["cost"]["median"]["currency"] == "EUR"
    assert eur_payload["item_summary"]["cost"]["median"]["converted"] is True
    assert eur_payload["item_summary"]["cost"]["median"]["rate"] == "0.92"
    assert eur_payload["item_summary"]["cost"]["median"]["source"] == "ECB"
    assert eur_payload["item_summary"]["cost"]["median"]["date"] == "2026-12-28"
    assert eur_payload["item_summary"]["cost"]["total"]["amount"] == "0.644"

    # 3. aw show <id6> --with-runs renders tracked turns and turn_items on the shallow clone.
    rc_sh, out_sh, err_sh = _run_cli(
        ["show", id6_a, "--with-runs", "--dir", str(clone)]
    )
    assert rc_sh == 0, out_sh + err_sh
    assert "Run history: unknown (0 local runs indexed" in out_sh
    assert "never ran" not in out_sh.lower()
    assert "Tracked execution [source: tracked]:" in out_sh
    assert "turns: 2 row(s) [source: tracked]" in out_sh
    assert "turn_items: 3 row(s) [source: tracked]" in out_sh
    assert "[self-reported]" in out_sh

    rc_sj, out_sj, err_sj = _run_cli(
        ["show", id6_a, "--with-runs", "--json", "--dir", str(clone)]
    )
    assert rc_sj == 0, out_sj + err_sj
    show_payload = json.loads(out_sj)
    runs_sec = (
        show_payload.get("runs") or show_payload.get("data", {}).get("runs") or {}
    )
    assert runs_sec["runs_indexed"] == 0
    assert runs_sec["coverage_status"] == "unknown"
    tracked = runs_sec["tracked_execution"]
    assert len(tracked["turns"]) == 2
    assert len(tracked["turn_items"]) == 3


# --------------------------------------------------------------------------------------
# (b) 34yef-mak44 op: finalize interop + post-finalize stubbed handle_audit_command
# --------------------------------------------------------------------------------------


def test_op_finalize_turns_interop_and_post_finalize_stubbed_audit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """op: finalize records prior op: turn seqs; post-finalize stubbed audit appends without altering finalize.turns."""
    monkeypatch.delenv("AW_EXECUTION_ROLE", raising=False)
    repo = _init_repo(tmp_path / "repo-interop")
    id6 = "33dab-dob43"
    rb = RecordBuilder(repo)
    plan_path = Path(
        rb.plan(
            id6=id6,
            title="Interop feature plan",
            slug="interop-feature",
            when="2026-12-29",
            plan_role="child",
            set="interop",
            order=1,
            status="approved",
            approval="2026-12-29, recorded via aw ipd set: status set to approved",
            readiness=None,
            scope_paths="src/interop.py",
            item_dependencies="none",
            priority="medium",
            work_kind="feature",
            author="test",
            highest_e_allocated="01",
            body=(
                "## Goal\nDeliver interop feature.\n\n"
                "## Detailed Implementation Checklist (TODO)\n"
                "- [ ] E-01 Create src/interop.py.\n"
                "  - Depends on: none\n"
                "  - Expected outcome: src/interop.py created.\n"
                "  - Execution state: pending\n\n"
                "## Project conventions discovered (Step 0)\n- demo.\n\n"
                "## Findings\n- demo.\n\n"
                "## Proposed changes (ordered, validatable)\n1. Create src/interop.py.\n\n"
                "## Deferred / out of scope (with reason)\nNone.\n\n"
                "## Scope check\n- Over-scope: none.\n- Under-scope: none.\n\n"
                "## Required tests / validation\nUnit check.\n\n"
                "## Spec / documentation sync\nN/A.\n\n"
                "## Open questions\nNone.\n\n"
                "## Validation and cross-check (verify before reporting done)\n"
                "- [ ] V-01 validates E-01\n"
                "  - Required evidence: python check output.\n"
                "  - Observed evidence:\n"
                "  - Result: pending\n\n"
                "## Approval and execution gate\n- Size assessment: standard\n"
            ),
        )
    )
    rb.review(
        id6,
        when="2026-12-29",
        set="interop",
        order=1,
        verdict="APPROVE",
        readiness="go",
    )
    _git(repo, "add", ".aw/records")
    _git(repo, "commit", "-q", "-m", f"seed approved plan {id6}")

    # Begin IPD (captures base HEAD receipt).
    rc_beg, out_beg, err_beg = _run_cli(
        ["ipd", "begin", id6, "--actor", "test/executor", "--dir", str(repo)]
    )
    assert rc_beg == 0, out_beg + err_beg

    # Perform E-01 work and update checklist + V-01 evidence.
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "interop.py").write_text("VALUE = 42\n", encoding="utf-8")
    plan_text = plan_path.read_text(encoding="utf-8")
    plan_text = plan_text.replace("- [ ] E-01", "- [x] E-01")
    plan_text = plan_text.replace(
        "  - Execution state: pending", "  - Execution state: performed"
    )
    plan_text = plan_text.replace("- [ ] V-01", "- [x] V-01")
    plan_text = plan_text.replace(
        "  - Observed evidence:\n  - Result: pending",
        "  - Observed evidence: VALUE == 42 verified.\n  - Result: pass",
    )
    plan_path.write_text(plan_text, encoding="utf-8")
    _git(repo, "add", "src/interop.py", str(plan_path.relative_to(repo)))
    _git(repo, "commit", "-q", "-m", f"feat({id6}): implement interop feature")

    # Append two pre-finalize op: turn events (execute + verify) via artifact_meta.
    ctx = meta.legacy_context(repo)
    exec_ev = {
        "op": "turn",
        **_make_turn_payload(
            run_id="run-20261229T110000Z-20201",
            turn_role="execute",
            tokens={"input": 1000, "output": 250, "total": 1250},
            cost_amount="0.12",
            cost_currency="USD",
            wall_seconds=30.0,
            items=[
                {
                    "item_id": "E-01",
                    "step_count": 2,
                    "tokens": {"input": 1000, "output": 250, "total": 1250},
                    "cost": {"amount": "0.12", "currency": "USD"},
                    "wall_seconds": 30.0,
                }
            ],
        ),
    }
    verify_ev = {
        "op": "turn",
        **_make_turn_payload(
            run_id="run-20261229T110000Z-20201",
            turn_role="verify",
            tokens={"input": 500, "output": 150, "total": 650},
            cost_amount="0.06",
            cost_currency="USD",
            wall_seconds=15.0,
            items=[
                {
                    "item_id": "V-01",
                    "step_count": 1,
                    "tokens": {"input": 500, "output": 150, "total": 650},
                    "cost": {"amount": "0.06", "currency": "USD"},
                    "wall_seconds": 15.0,
                }
            ],
        ),
    }
    meta.append(
        id6,
        [exec_ev, verify_ev],
        actor={"tool": "oc_runipd"},
        project_context=ctx,
    )
    prior_turn_seqs = [
        ev["seq"]
        for ev in meta.history(id6, project_context=ctx)
        if ev.get("op") == "turn"
    ]
    assert len(prior_turn_seqs) == 2
    _git(repo, "add", f".aw/records/meta/{id6}.jsonl")
    _git(repo, "commit", "-q", "-m", f"aw: record pre-finalize turns for {id6}")

    # Finalize plan (34yef-mak44 op: finalize must capture prior_turn_seqs in turns[]).
    rc_fin, out_fin, err_fin = _run_cli(
        [
            "ipd",
            "finalize",
            id6,
            "--actor",
            "test/executor",
            "--message",
            "complete interop feature",
            "--apply",
            "--dir",
            str(repo),
        ]
    )
    assert rc_fin == 0, out_fin + err_fin

    hist_after_fin = meta.history(id6, project_context=ctx)
    finalize_events = [ev for ev in hist_after_fin if ev.get("op") == "finalize"]
    assert len(finalize_events) == 1
    finalize_seq = finalize_events[0]["seq"]
    assert finalize_events[0]["turns"] == prior_turn_seqs

    # Drive a post-finalize audit turn through runner_shared.handle_audit_command with stubbed callback.
    def _stub_launch_audit_turn(
        _st: dict[str, Any],
        rd: Path,
        it: dict[str, Any],
        _plan_p: Path,
        _prompt_p: Path,
        _wd: str | None,
    ) -> tuple[int, str | None, Path, list[str]]:
        verdict_p = rd / "outcomes" / f"01-{it['id6']}-verification.json"
        verdict_p.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "id6": it["id6"],
                    "verdict": "MATCHES",
                    "summary": "verified post-finalize audit",
                }
            ),
            encoding="utf-8",
        )
        lp = rd / "sessions" / f"01-{it['id6']}-attempt-1-audit.jsonl"
        _write_jsonl(
            lp,
            [
                {
                    "type": "text",
                    "timestamp": "2026-12-29T12:00:01Z",
                    "part": {"text": "AW-ITEM: V-01\nAuditing executed plan."},
                },
                {
                    "type": "step_finish",
                    "timestamp": "2026-12-29T12:00:10Z",
                    "part": {
                        "type": "step-finish",
                        "model": "claude-sonnet-4",
                        "provider": "anthropic",
                        "cost": 0.04,
                        "tokens": {"input": 350, "output": 100, "total": 450},
                        "time": {"start": 1798545601000, "end": 1798545610000},
                    },
                },
            ],
        )
        return 0, "sess-stub-audit-1", lp, ["stub-oc"]

    audit_args = mock.MagicMock(
        repo=str(repo),
        id6=id6,
        base=None,
        isolate_worktree=False,
    )
    rc_audit = runner_shared.handle_audit_command(
        audit_args,
        labels=runner_shared.OC_HOST_LABELS,
        options={"auto": True},
        launch_audit_turn=_stub_launch_audit_turn,
        mint_run_dir=lambda r: (
            "run-20261229T120000Z-20299",
            r / ".aw" / "records" / "runs" / "run-20261229T120000Z-20299",
        ),
    )
    assert rc_audit == 0

    hist_after_audit = meta.history(id6, project_context=ctx)
    finalize_after = [ev for ev in hist_after_audit if ev.get("op") == "finalize"]
    assert len(finalize_after) == 1
    assert finalize_after[0]["turns"] == prior_turn_seqs

    audit_turns = [
        ev
        for ev in hist_after_audit
        if ev.get("op") == "turn" and ev.get("turn_role") == "audit"
    ]
    assert len(audit_turns) == 1
    assert audit_turns[0]["seq"] > finalize_seq
    assert audit_turns[0]["seq"] not in finalize_after[0]["turns"]
    assert audit_turns[0]["actor"] == {"tool": "oc_runipd"}

    # Meta integrity check passes cleanly after post-finalize audit turn.
    rc_cm, out_cm, err_cm = _run_cli(["check", "meta", "--agent", "--dir", str(repo)])
    assert rc_cm == 0, out_cm + err_cm
    cm_lines = [json.loads(line) for line in out_cm.splitlines() if line.strip()]
    assert cm_lines[-1]["outcome"] == "clean"
    assert cm_lines[-1]["exit"] == 0


# --------------------------------------------------------------------------------------
# (c) aw runs analyze non-regression on a fixture run (11dih-koc76 AC-05)
# --------------------------------------------------------------------------------------


def test_runs_analyze_non_regression_with_tracked_turns(tmp_path: Path) -> None:
    """aw runs analyze publishes index.html and analysis.json without regressing alongside tracked turns."""
    repo = _init_repo(tmp_path / "repo-analyze")
    id6 = "44fab-fob54"
    _seed_plan_with_turns(
        repo,
        id6,
        turn_payloads=[
            _make_turn_payload(
                run_id="run-20261229T130000Z-30301",
                turn_role="execute",
                tokens={"input": 1000, "output": 200, "total": 1200},
                cost_amount="0.1",
                cost_currency="USD",
                wall_seconds=20.0,
                items=[
                    {
                        "item_id": "E-01",
                        "step_count": 1,
                        "tokens": {"input": 1000, "output": 200, "total": 1200},
                        "cost": {"amount": "0.1", "currency": "USD"},
                        "wall_seconds": 20.0,
                    }
                ],
            )
        ],
    )

    run_id = "run-20261229T130000Z-30301"
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
    (run_dir / "sessions").mkdir(parents=True, exist_ok=True)

    _write_jsonl(
        run_dir / "sessions" / f"01-{id6}-attempt-1.jsonl",
        [
            {
                "type": "text",
                "timestamp": "2026-12-29T13:00:02Z",
                "part": {"text": "AW-ITEM: E-01\nExecuting task."},
            },
            {
                "type": "step_finish",
                "timestamp": "2026-12-29T13:00:20Z",
                "part": {
                    "type": "step-finish",
                    "model": "claude-sonnet-4",
                    "provider": "anthropic",
                    "cost": 0.1,
                    "tokens": {"input": 1000, "output": 200, "total": 1200},
                    "time": {"start": 1798549202000, "end": 1798549220000},
                },
            },
        ],
    )
    (run_dir / "outcomes" / f"01-{id6}.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "run_id": run_id,
                "position": 1,
                "id6": id6,
                "setid": "demo",
                "disposition": "executed",
                "summary": "done",
                "pushed": False,
            }
        ),
        encoding="utf-8",
    )
    _write_jsonl(
        run_dir / "events.jsonl",
        [
            {
                "event": "run-start",
                "timestamp": "2026-12-29T13:00:00Z",
                "run_id": run_id,
            },
            {
                "event": "run-finish",
                "timestamp": "2026-12-29T13:00:25Z",
                "run_id": run_id,
                "exit_code": 0,
            },
        ],
    )
    (run_dir / "state.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "run_id": run_id,
                "driver": "oc_runipd",
                "runner": "oc",
                "repo": str(repo),
                "created_at": "2026-12-29T13:00:00Z",
                "finished_at": "2026-12-29T13:00:25Z",
                "status": "completed",
                "queue": [
                    {
                        "position": 1,
                        "id6": id6,
                        "setid": "demo",
                        "artifact_type": "ipd",
                        "action": "execute",
                        "status": "executed",
                        "attempts": [
                            {
                                "number": 1,
                                "attempt": 1,
                                "status": "executed",
                                "disposition": "executed",
                                "exit_code": 0,
                                "started_at": "2026-12-29T13:00:00Z",
                                "ended_at": "2026-12-29T13:00:22Z",
                                "log": f"sessions/01-{id6}-attempt-1.jsonl",
                                "tokens": {"input": 1000, "output": 200, "total": 1200},
                                "cost_usd": 0.1,
                            }
                        ],
                    }
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    rc_an, out_an, err_an = _run_cli(["runs", "analyze", "--json", "--dir", str(repo)])
    assert rc_an == 0, out_an + err_an
    analyze_payload = json.loads(out_an)
    analyze_data = analyze_payload.get("data", analyze_payload)
    assert analyze_data["runs_indexed"] == 1
    assert analyze_data["coverage_status"] == "complete"
    report_meta = analyze_data["report"]
    index_html_path = (
        Path(report_meta["index_html"])
        if Path(report_meta["index_html"]).is_absolute()
        else repo / report_meta["index_html"]
    )
    analysis_json_path = (
        Path(report_meta["analysis_json"])
        if Path(report_meta["analysis_json"]).is_absolute()
        else repo / report_meta["analysis_json"]
    )
    assert (
        index_html_path.is_file()
    ), f"Missing published HTML report: {index_html_path}"
    assert analysis_json_path.is_file(), f"Missing analysis JSON: {analysis_json_path}"
    analysis = json.loads(analysis_json_path.read_text(encoding="utf-8"))
    assert analysis["runs_indexed"] == 1
    assert analysis["coverage_status"] == "complete"

    rc_qo, out_qo, err_qo = _run_cli(
        ["runs", "query", "overview", "--json", "--dir", str(repo)]
    )
    assert rc_qo == 0, out_qo + err_qo
    overview = json.loads(out_qo)
    assert isinstance(overview, dict)

    # Tracked turns query remains intact after aw runs analyze refreshes index.db.
    rc_tq, out_tq, err_tq = _run_cli(["runs", "turns", "--json", "--dir", str(repo)])
    assert rc_tq == 0, out_tq + err_tq
    tq = json.loads(out_tq)
    assert tq["turn_summary"]["count"] == 1
    assert tq["item_summary"]["count"] == 1


# --------------------------------------------------------------------------------------
# (d) Deterministic pilot harness: unattributed step share & Set JSONL byte growth
# --------------------------------------------------------------------------------------


def _make_oc_steps_log(
    path: Path,
    *,
    base_ms: int,
    segments: list[tuple[str | None, list[tuple[int, int, int, float]]]],
) -> Path:
    """Write realistic OpenCode JSONL session steps with optional AW-ITEM markers.

    Each segment is ``(marker_text_or_None, [(input, output, cache_read, cost_usd), ...])``.
    """
    records: list[dict[str, Any]] = []
    t_ms = base_ms
    for marker_text, steps in segments:
        if marker_text is not None:
            records.append(
                {
                    "type": "text",
                    "timestamp": t_ms,
                    "part": {"text": marker_text},
                }
            )
            t_ms += 500
        for t_in, t_out, t_cr, cost in steps:
            start_ms = t_ms
            end_ms = t_ms + 3000
            records.append(
                {
                    "type": "step_finish",
                    "timestamp": end_ms,
                    "part": {
                        "type": "step-finish",
                        "model": "claude-sonnet-4",
                        "provider": "anthropic",
                        "cost": cost,
                        "tokens": {
                            "input": t_in,
                            "output": t_out,
                            "cache": {"read": t_cr, "write": 0},
                            "total": t_in + t_out + t_cr,
                        },
                        "time": {"start": start_ms, "end": end_ms},
                    },
                }
            )
            t_ms = end_ms + 500
    return _write_jsonl(path, records)


def _make_agy_steps_log(
    path: Path,
    *,
    base_ms: int,
    segments: list[tuple[str | None, list[tuple[int, int, int]]]],
) -> Path:
    """Write realistic Antigravity JSONL session steps (tokens + duration, no recorded cost)."""
    records: list[dict[str, Any]] = []
    t_ms = base_ms
    for marker_text, steps in segments:
        if marker_text is not None:
            records.append(
                {
                    "type": "text",
                    "timestamp": t_ms,
                    "text": marker_text,
                }
            )
            t_ms += 500
        for t_in, t_out, t_think in steps:
            t_ms += 4000
            records.append(
                {
                    "type": "usage",
                    "timestamp": t_ms,
                    "model": "gemini-2.5-pro",
                    "duration_ms": 4000,
                    "usage": {
                        "input_tokens": t_in,
                        "output_tokens": t_out,
                        "thinking_tokens": t_think,
                    },
                }
            )
    return _write_jsonl(path, records)


def test_deterministic_pilot_unattributed_share_and_set_jsonl_growth(
    tmp_path: Path,
) -> None:
    """Measure deterministic-fixture unattributed step share and Set JSONL byte growth / append latency."""
    repo = _init_repo(
        tmp_path / "pilot_repo",
        project_config={
            "currency_exchange_rates": {
                "USD->EUR": {"rate": "0.92", "source": "ECB", "date": "2026-12-28"}
            }
        },
    )
    run_id = "run-20261229T140000Z-90001"
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    (run_dir / "sessions").mkdir(parents=True, exist_ok=True)

    child_specs = [
        ("51pab-pob11", 1, "oc"),
        ("52pab-pob22", 2, "oc"),
        ("53pab-pob33", 3, "agy"),
        ("54pab-pob44", 4, "oc"),
        ("55pab-pob55", 5, "oc"),
    ]

    ctx = meta.legacy_context(repo)
    base_bytes_by_plan: dict[str, int] = {}
    state_queue: list[dict[str, Any]] = []

    for id6, order, _host in child_specs:
        plan_path = Path(
            RecordBuilder(repo).plan(
                id6=id6,
                title=f"Pilot Child {order:02d}",
                slug=f"pilot-child-{order:02d}",
                when="2026-12-29",
                plan_role="child",
                set="pilotset",
                order=order,
                status="approved",
                approval="2026-12-29, recorded via aw ipd set: status set to approved",
                readiness="go",
                scope_paths=f"src/mod_{order:02d}.py",
                item_dependencies="none",
                priority="medium",
                work_kind="feature",
                author="test",
                highest_e_allocated="02",
                body=(
                    f"## Goal\nDeliver pilot child {order:02d}.\n\n"
                    "## Detailed Implementation Checklist (TODO)\n"
                    "- [x] E-01 Build core module.\n"
                    "  - Depends on: none\n"
                    "  - Expected outcome: module created.\n"
                    "  - Execution state: performed\n\n"
                    "- [x] E-02 Add module tests.\n"
                    "  - Depends on: E-01\n"
                    "  - Expected outcome: tests added.\n"
                    "  - Execution state: performed\n\n"
                    "## Project conventions discovered (Step 0)\n- pilot.\n\n"
                    "## Findings\n- pilot.\n\n"
                    f"## Proposed changes (ordered, validatable)\n1. src/mod_{order:02d}.py.\n\n"
                    "## Deferred / out of scope (with reason)\nNone.\n\n"
                    "## Scope check\n- Over-scope: none.\n- Under-scope: none.\n\n"
                    "## Required tests / validation\npytest.\n\n"
                    "## Spec / documentation sync\nN/A.\n\n"
                    "## Open questions\nNone.\n\n"
                    "## Validation and cross-check (verify before reporting done)\n"
                    "- [x] V-01 validates E-01\n"
                    "  - Required evidence: unit test output.\n"
                    "  - Observed evidence: pass.\n"
                    "  - Result: pass\n\n"
                    "- [x] V-02 validates E-02\n"
                    "  - Required evidence: integration test output.\n"
                    "  - Observed evidence: pass.\n"
                    "  - Result: pass\n\n"
                    "## Approval and execution gate\n- Size assessment: standard\n"
                ),
            )
        )
        log_path = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
        base_bytes_by_plan[id6] = log_path.stat().st_size
        state_queue.append(
            {
                "position": order,
                "id6": id6,
                "setid": "pilotset",
                "file": str(plan_path.relative_to(repo)),
                "artifact_type": "ipd",
                "action": "execute",
                "status": "queued",
                "attempts": [],
            }
        )

    _git(repo, "add", ".aw/records")
    _git(repo, "commit", "-q", "-m", "seed 5-child pilot Set")

    state: dict[str, Any] = {
        "schema_version": 1,
        "run_id": run_id,
        "driver": "oc_runipd",
        "runner": "oc",
        "repo": str(repo),
        "created_at": "2026-12-29T14:00:00Z",
        "queue": state_queue,
    }
    runner_shared.atomic_write_json(run_dir / "state.json", state)

    turn_event_bytes: list[int] = []
    append_latencies_ms: list[float] = []
    total_steps = 0
    unattributed_steps = 0
    total_attribution_errors = 0
    base_ms = 1798552800000  # 2026-12-29T14:00:00Z

    for idx, (id6, order, host) in enumerate(child_specs):
        item = state_queue[idx]
        attempt: dict[str, Any] = {
            "attempt": 1,
            "number": 1,
            "started_at": "2026-12-29T14:00:00Z",
            "turn_dispatches": [],
        }
        item["attempts"].append(attempt)

        # Build realistic execute + verify (+ correction on orders 2 and 4) session fixtures.
        turns_to_run: list[tuple[str, str | None, str, Path]] = []
        exec_log = run_dir / "sessions" / f"{order:02d}-{id6}-attempt-1.jsonl"
        verify_log = run_dir / "sessions" / f"{order:02d}-{id6}-verify-attempt-1.jsonl"

        if host == "oc":
            # Realistic pre-marker orientation (1-2 steps), then AW-ITEM: E-01, E-02
            # (and on child 4, one unknown marker AW-ITEM: E-99 to exercise attribution_errors).
            exec_segments: list[
                tuple[str | None, list[tuple[int, int, int, float]]]
            ] = [
                (None, [(600, 120, 200, 0.015), (450, 90, 300, 0.012)]),
                (
                    "AW-ITEM: E-01\nImplementing core module.",
                    [
                        (1200, 400, 800, 0.045),
                        (900, 350, 950, 0.038),
                        (800, 250, 1000, 0.031),
                    ],
                ),
                (
                    "AW-ITEM: E-02\nWriting tests.",
                    [(1000, 300, 1100, 0.039), (750, 220, 1200, 0.028)],
                ),
            ]
            if order == 4:
                exec_segments.append(
                    ("AW-ITEM: E-99\nUnknown item id step.", [(300, 80, 100, 0.008)])
                )
            _make_oc_steps_log(
                exec_log, base_ms=base_ms + idx * 100000, segments=exec_segments
            )

            verify_segments: list[
                tuple[str | None, list[tuple[int, int, int, float]]]
            ] = [
                (None, [(400, 80, 150, 0.010)]),
                (
                    "AW-ITEM: V-01\nChecking unit tests.",
                    [(700, 200, 500, 0.025), (500, 150, 600, 0.019)],
                ),
                ("AW-ITEM: V-02\nChecking integration.", [(800, 240, 700, 0.029)]),
            ]
            _make_oc_steps_log(
                verify_log,
                base_ms=base_ms + idx * 100000 + 30000,
                segments=verify_segments,
            )
        else:
            # Antigravity fixture (tokens + thinking, no cost).
            _make_agy_steps_log(
                exec_log,
                base_ms=base_ms + idx * 100000,
                segments=[
                    (None, [(550, 150, 60)]),
                    (
                        "AW-ITEM: E-01\nImplementing module.",
                        [(1100, 420, 180), (950, 360, 140)],
                    ),
                    ("AW-ITEM: E-02\nAdding tests.", [(850, 310, 120)]),
                ],
            )
            _make_agy_steps_log(
                verify_log,
                base_ms=base_ms + idx * 100000 + 30000,
                segments=[
                    (None, [(350, 110, 40)]),
                    ("AW-ITEM: V-01\nVerifying E-01.", [(650, 220, 90)]),
                    ("AW-ITEM: V-02\nVerifying E-02.", [(700, 240, 95)]),
                ],
            )

        turns_to_run.append(("", None, "execute", exec_log))
        turns_to_run.append(("verify", "verify", "verify", verify_log))

        if order in (2, 4):
            corr_log = (
                run_dir
                / "sessions"
                / f"{order:02d}-{id6}-attempt-1-conformance-correction-1.jsonl"
            )
            _make_oc_steps_log(
                corr_log,
                base_ms=base_ms + idx * 100000 + 60000,
                segments=[
                    (None, [(350, 70, 200, 0.009)]),
                    ("AW-ITEM: E-02\nFixing edge case.", [(650, 180, 400, 0.022)]),
                ],
            )
            turns_to_run.append(
                ("conformance-correction-1", None, "correction", corr_log)
            )

        for log_suffix, vpre, _expected_role, lp in turns_to_run:
            started_at = "2026-12-29T14:00:00Z"
            ended_at = "2026-12-29T14:00:45Z"
            dispatch = runner_shared.record_turn_dispatch(
                run_dir=run_dir,
                state=state,
                item=item,
                attempt=attempt,
                attempt_no=1,
                log_suffix=log_suffix,
                vpre=vpre,
                started_at=started_at,
                save_state_fn=lambda rd, st: runner_shared.atomic_write_json(
                    rd / "state.json", st
                ),
                append_jsonl_fn=runner_shared.append_jsonl,
                strict_suffix=True,
            )
            runner_shared.finalize_turn_dispatch(
                dispatch,
                log_path=lp,
                exit_code=0,
                outcome="succeeded",
                ended_at=ended_at,
                overwrite=True,
            )
            built = turn_recording.build_turn_event(
                repo_root=repo,
                run_id=run_id,
                item=item,
                attempt=attempt,
                attempt_no=1,
                turn_role=dispatch["turn_role"],
                turn_index=int(dispatch["turn_index"]),
                host=host,
                driver_tool=f"{host}_runipd",
                session_path=lp,
                state=state,
                log_suffix=log_suffix,
                vpre=vpre,
                outcome="succeeded",
                started_at=started_at,
                ended_at=ended_at,
                strict_suffix=True,
            )
            assert built is not None
            payload, actor = built

            log_file = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
            size_before = log_file.stat().st_size
            t0 = time.perf_counter()
            meta.append(id6, [payload], actor=actor, project_context=ctx)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            append_latencies_ms.append(elapsed_ms)

            turn_event_bytes.append(log_file.stat().st_size - size_before)

            # Verify exact conservation of step_count and tokens across turn items.
            items_list = payload["items"]
            assert sum(it["step_count"] for it in items_list) == payload["step_count"]
            total_steps += int(payload["step_count"])
            total_attribution_errors += int(payload["attribution_errors"])
            for it in items_list:
                if it["item_id"] == "unattributed":
                    unattributed_steps += int(it["step_count"])

    _git(repo, "add", ".aw/records/meta")
    _git(repo, "commit", "-q", "-m", "record pilot turns across 5-child Set")

    plan_deltas = {
        id6: (repo / ".aw" / "records" / "meta" / f"{id6}.jsonl").stat().st_size
        - base_bytes_by_plan[id6]
        for id6, _order, _host in child_specs
    }

    assert len(turn_event_bytes) == 12
    assert total_steps > 0
    assert total_attribution_errors == 1
    unattributed_share = unattributed_steps / total_steps
    assert 0.0 < unattributed_share < 1.0

    mean_turn_bytes = sum(turn_event_bytes) / len(turn_event_bytes)
    p95_turn_bytes = _p95([float(b) for b in turn_event_bytes])
    mean_plan_delta = sum(plan_deltas.values()) / len(plan_deltas)
    total_set_delta = sum(plan_deltas.values())
    mean_append_ms = sum(append_latencies_ms) / len(append_latencies_ms)
    p95_append_ms = _p95(append_latencies_ms)

    # Verify shallow clone of the pilot Set answers V-item medians cleanly.
    pilot_clone = tmp_path / "pilot_shallow_clone"
    _git(tmp_path, "clone", "--depth", "1", repo.as_uri(), str(pilot_clone))
    assert not (pilot_clone / ".aw" / "records" / "runs").exists()
    rc_pv, out_pv, err_pv = _run_cli(
        ["runs", "turns", "--item-kind", "V", "--json", "--dir", str(pilot_clone)]
    )
    assert rc_pv == 0, out_pv + err_pv
    pv_data = json.loads(out_pv)
    assert pv_data["item_summary"]["attribution"] == "self-reported"
    assert pv_data["item_summary"]["count"] == 10  # 2 V-items x 5 plans
    assert (
        pv_data["item_summary"]["cost"]["samples"] == 8
    )  # 4 OC plans x 2 V-items (AGY has NULL cost)

    print(
        "\n=== Set turnrecord Deterministic Pilot Measurement Report ===\n"
        "Scope: 5-child executed Set (pilotset), 12 op: turn events across execute/verify/correction\n"
        "Label: DETERMINISTIC-FIXTURE BASELINE (per 11dih-koc76 Section 9, live-agent AW-ITEM\n"
        "       compliance is observable only on real host runs)\n"
        f"Deterministic-fixture unattributed step share: {unattributed_steps}/{total_steps} "
        f"({unattributed_share * 100.0:.2f}%), attribution_errors={total_attribution_errors}\n"
        f"JSONL byte growth per op: turn event: mean={mean_turn_bytes:.1f} B, p95={p95_turn_bytes:.1f} B "
        f"(min={min(turn_event_bytes)} B, max={max(turn_event_bytes)} B)\n"
        f"Per-plan meta/<id>.jsonl delta: mean={mean_plan_delta:.1f} B, total_set={total_set_delta} B, "
        f"by_plan={plan_deltas}\n"
        f"artifact_meta.append write latency: mean={mean_append_ms:.3f} ms, p95={p95_append_ms:.3f} ms\n"
        f"Shallow-clone V-item summary (self-reported): count={pv_data['item_summary']['count']}, "
        f"tokens_median={pv_data['item_summary']['tokens']['total']['median']}, "
        f"cost_median={pv_data['item_summary']['cost']['median']['amount']} "
        f"{pv_data['item_summary']['cost']['median']['currency']} "
        f"(cost_samples={pv_data['item_summary']['cost']['samples']})\n"
        "=============================================================\n"
    )
