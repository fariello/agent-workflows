"""Behavioral CLI tests for clone-safe ``aw runs turns`` and ``aw show --with-runs``.

Covers IPD ``66cut-mow28`` (E-01, E-02, E-03, E-05 / V-01, V-03, V-05) and specification
``11dih-koc76`` requirements R-03, R-04, and R-07 across human, ``--json``, and ``--agent``
(``aw.agent/v1``) output modes.
"""

from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import socket
import subprocess
from typing import Any

import pytest

from agent_workflows import (
    agent_schema,
    artifact_meta as meta,
    cli,
    meta_cli,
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


def _init_repo(repo: Path, *, project_config: dict[str, Any] | None = None) -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.name", "Test Agent")
    _git(repo, "config", "user.email", "test-agent@example.com")
    _git(repo, "config", "commit.gpgsign", "false")
    cfg = {"metadata_schema": 2}
    if project_config:
        cfg.update(project_config)
    (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps(cfg, indent=2) + "\n", encoding="utf-8"
    )
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n", encoding="utf-8"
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


def _seed_plan_with_turns(
    repo: Path,
    id6: str,
    turn_events: list[dict[str, Any]],
) -> None:
    rel_path = f"plans/pending/20261229-demo-01-{id6}-sample.ipd.md"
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
                "order": 1,
            },
        }
    ]
    for idx, turn_body in enumerate(turn_events, start=2):
        ev = {
            "v": 1,
            "seq": idx,
            "append": idx,
            "at": turn_body.get("ended_at") or turn_body["started_at"],
            "actor": {"tool": "oc_runipd"},
            "op": "turn",
            **turn_body,
        }
        events.append(ev)

    log_path = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    log_path.write_bytes("".join(meta.encode_event(e) for e in events).encode("utf-8"))
    _git(repo, "add", f".aw/records/{rel_path}", f".aw/records/meta/{id6}.jsonl")
    _git(repo, "commit", "-q", "-m", f"seed turns for {id6}")


def _make_turn(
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
    step_count: int | None = None,
    tokens: dict[str, int] | None = None,
    cost_amount: str | None = None,
    cost_currency: str | None = None,
    cost_source: str | None = "host-recorded",
    outcome: str = "succeeded",
    items: list[dict[str, Any]],
) -> dict[str, Any]:
    computed_steps = (
        step_count
        if step_count is not None
        else sum(int(it.get("step_count", 0)) for it in items)
    )
    ev: dict[str, Any] = {
        "run_id": run_id,
        "item_position": item_position,
        "attempt": attempt,
        "turn_role": turn_role,
        "turn_index": turn_index,
        "host": host,
        "started_at": started_at,
        "step_count": computed_steps,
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


@pytest.mark.core
def test_runs_turns_clone_safe_v_item_medians_null_skipping_and_self_reported(
    tmp_path: Path,
) -> None:
    """Clone-safe query answers median tokens and cost per V-item, skips NULLs, and labels self-reported."""
    repo = _init_repo(tmp_path / "repo")
    id6_a = "11bab-bob21"
    id6_b = "22cab-cob32"

    # Plan A: 2 V-items with tokens and USD cost, plus 1 E-item.
    _seed_plan_with_turns(
        repo,
        id6_a,
        [
            _make_turn(
                run_id="run-20261229T100000Z-11111",
                turn_role="execute",
                tokens={"input": 800, "output": 200, "total": 1000},
                cost_amount="0.1",
                cost_currency="USD",
                wall_seconds=30.0,
                items=[
                    {
                        "item_id": "E-01",
                        "step_count": 2,
                        "tokens": {"input": 800, "output": 200, "total": 1000},
                        "cost": {"amount": "0.1", "currency": "USD"},
                        "wall_seconds": 30.0,
                    }
                ],
            ),
            _make_turn(
                run_id="run-20261229T100000Z-11111",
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
                        "step_count": 1,
                        "tokens": {"input": 1500, "output": 500, "total": 2000},
                        "cost": {"amount": "0.2", "currency": "USD"},
                        "wall_seconds": 40.0,
                    },
                ],
            ),
            _make_turn(
                run_id="run-20261229T100200Z-11112",
                turn_role="audit",
                tokens={"input": 100, "output": 50, "total": 150},
                cost_amount="0.02",
                cost_currency="USD",
                wall_seconds=5.0,
                items=[
                    {
                        "item_id": "unattributed",
                        "step_count": 1,
                        "tokens": {"input": 100, "output": 50, "total": 150},
                        "cost": {"amount": "0.02", "currency": "USD"},
                        "wall_seconds": 5.0,
                    }
                ],
            ),
        ],
    )

    # Plan B: 1 V-item with NULL tokens and NULL cost (e.g. host reported neither) + 1 V-item with 4000 tokens / 0.5 USD.
    _seed_plan_with_turns(
        repo,
        id6_b,
        [
            _make_turn(
                run_id="run-20261229T100500Z-22222",
                turn_role="verify",
                host="agy",
                tokens=None,
                cost_amount=None,
                cost_currency=None,
                ended_at=None,
                wall_seconds=None,
                outcome="interrupted",
                items=[
                    {
                        "item_id": "V-01",
                        "step_count": 1,
                    }
                ],
            ),
            _make_turn(
                run_id="run-20261229T101000Z-33333",
                turn_role="verify",
                tokens={"input": 3000, "output": 1000, "total": 4000},
                cost_amount="0.5",
                cost_currency="USD",
                wall_seconds=90.0,
                items=[
                    {
                        "item_id": "V-01",
                        "step_count": 2,
                        "tokens": {"input": 3000, "output": 1000, "total": 4000},
                        "cost": {"amount": "0.5", "currency": "USD"},
                        "wall_seconds": 90.0,
                    }
                ],
            ),
        ],
    )

    # Confirm zero local runs and zero pre-existing index.db (clone-safe precondition).
    assert not (repo / ".aw" / "records" / "runs").exists()
    assert not (repo / ".aw" / "state" / "index.db").exists()

    # Query V-items in --agent mode.
    rc_a, out_a, err_a = _run_cli(
        ["runs", "turns", "--item-kind", "V", "--dir", str(repo), "--agent"]
    )
    assert rc_a == 0, out_a + err_a
    rec = json.loads(out_a.strip())
    assert agent_schema.validate_agent_record(rec) == []
    assert rec["cmd"] == "runs turns"
    assert rec["outcome"] == "ok"

    # Non-NULL V-item token samples are [1000, 2000, 4000] (NULL row skipped, NOT coerced to 0).
    isum = rec["item_summary"]
    assert isum["count"] == 4
    assert isum["attribution"] == "self-reported"
    assert isum["tokens"]["total"] == {"total": 7000, "median": 2000, "samples": 3}
    assert isum["tokens"]["cache_write"] == {
        "total": None,
        "median": None,
        "samples": 0,
    }
    assert isum["wall_seconds"] == {"total": 150.0, "median": 40.0, "samples": 3}
    assert isum["cost"]["samples"] == 3
    assert isum["cost"]["total"] == {
        "amount": "0.8",
        "currency": "USD",
        "converted": False,
    }
    assert isum["cost"]["median"] == {
        "amount": "0.2",
        "currency": "USD",
        "converted": False,
    }
    assert all(row["attribution"] == "self-reported" for row in rec["turn_items"])

    # Confirm human output labels per-item figures self-reported and never prints "converted".
    rc_h, out_h, err_h = _run_cli(
        ["runs", "--repo", str(repo), "turns", "--item-kind", "V"]
    )
    assert rc_h == 0, out_h + err_h
    assert "self-reported" in out_h
    assert "median=2000" in out_h
    assert "median=0.2 USD" in out_h
    assert "converted" not in out_h

    # Filter by --id6 / --ipd and --role in --json mode (also checking position parity).
    rc_j, out_j, err_j = _run_cli(
        [
            "runs",
            "--id6",
            id6_a,
            "turns",
            "--role",
            "execute",
            "--item-kind",
            "E",
            "--dir",
            str(repo),
            "--json",
        ]
    )
    assert rc_j == 0, out_j + err_j
    payload = json.loads(out_j)
    assert payload["turn_summary"]["count"] == 1
    assert payload["item_summary"]["count"] == 1
    assert payload["item_summary"]["attribution"] == "self-reported"
    assert payload["turn_items"][0]["item_id"] == "E-01"

    # Filter by --item-kind unattributed.
    rc_u, out_u, err_u = _run_cli(
        ["runs", "turns", "--item-kind", "unattributed", "--dir", str(repo), "--json"]
    )
    assert rc_u == 0, out_u + err_u
    pay_u = json.loads(out_u)
    assert pay_u["item_summary"]["count"] == 1
    assert pay_u["item_summary"]["attribution"] == "self-reported"
    assert pay_u["turn_items"][0]["item_id"] == "unattributed"
    assert pay_u["item_summary"]["tokens"]["total"]["median"] == 150

    # Zero pre-existing index.db was created (strictly clone-safe ephemeral read).
    assert not (repo / ".aw" / "state" / "index.db").exists()


@pytest.mark.core
def test_runs_turns_offline_currency_conversion_and_same_currency_identity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """--currency EUR converts offline with rate/source/date; --currency USD on USD data is not labelled converted."""
    repo = _init_repo(
        tmp_path / "repo",
        project_config={
            "currency_exchange_rates": {
                "USD->EUR": {
                    "rate": "0.92",
                    "source": "ECB",
                    "date": "2026-12-01",
                }
            }
        },
    )
    id6 = "33dab-dob43"
    _seed_plan_with_turns(
        repo,
        id6,
        [
            _make_turn(
                run_id="run-20261229T110000Z-44444",
                turn_role="verify",
                tokens={"input": 1000, "output": 200, "total": 1200},
                cost_amount="1.5",
                cost_currency="USD",
                wall_seconds=45.0,
                items=[
                    {
                        "item_id": "V-01",
                        "step_count": 1,
                        "tokens": {"input": 500, "output": 100, "total": 600},
                        "cost": {"amount": "0.5", "currency": "USD"},
                        "wall_seconds": 15.0,
                    },
                    {
                        "item_id": "V-02",
                        "step_count": 1,
                        "tokens": {"input": 500, "output": 100, "total": 600},
                        "cost": {"amount": "1", "currency": "USD"},
                        "wall_seconds": 30.0,
                    },
                ],
            )
        ],
    )

    # Guarantee zero network calls by blocking socket.create_connection.
    def _forbid_network(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError(
            "network call attempted during offline currency conversion"
        )

    monkeypatch.setattr(socket, "create_connection", _forbid_network)

    # 1. Cross-currency conversion to EUR: exact Decimal math (median=(0.5+1)/2*0.92 = 0.69, total=1.5*0.92 = 1.38).
    rc_eur, out_eur, err_eur = _run_cli(
        [
            "runs",
            "turns",
            "--item-kind",
            "V",
            "--currency",
            "EUR",
            "--dir",
            str(repo),
            "--agent",
        ]
    )
    assert rc_eur == 0, out_eur + err_eur
    rec_eur = json.loads(out_eur.strip())
    assert agent_schema.validate_agent_record(rec_eur) == []
    assert rec_eur["item_summary"]["cost"]["total"]["amount"] == "1.38"
    assert rec_eur["item_summary"]["cost"]["total"]["currency"] == "EUR"
    assert rec_eur["item_summary"]["cost"]["total"]["converted"] is True
    assert rec_eur["item_summary"]["cost"]["total"]["rate"] == "0.92"
    assert rec_eur["item_summary"]["cost"]["total"]["source"] == "ECB"
    assert rec_eur["item_summary"]["cost"]["total"]["date"] == "2026-12-01"
    assert rec_eur["item_summary"]["cost"]["median"]["amount"] == "0.69"
    assert rec_eur["item_summary"]["cost"]["median"]["converted"] is True

    rc_eur_h, out_eur_h, err_eur_h = _run_cli(
        ["runs", "turns", "--item-kind", "V", "--currency", "EUR", "--dir", str(repo)]
    )
    assert rc_eur_h == 0, out_eur_h + err_eur_h
    assert "0.69 EUR" in out_eur_h
    assert "1.38 EUR" in out_eur_h
    assert "converted" in out_eur_h
    assert "rate=0.92" in out_eur_h
    assert "source=ECB" in out_eur_h
    assert "date=2026-12-01" in out_eur_h
    assert "self-reported" in out_eur_h

    # 2. Same-currency identity (--currency USD on USD data): converted is False and human output omits "converted".
    rc_usd, out_usd, err_usd = _run_cli(
        [
            "runs",
            "turns",
            "--item-kind",
            "V",
            "--currency",
            "USD",
            "--dir",
            str(repo),
            "--json",
        ]
    )
    assert rc_usd == 0, out_usd + err_usd
    pay_usd = json.loads(out_usd)
    assert pay_usd["item_summary"]["cost"]["total"]["converted"] is False
    assert pay_usd["item_summary"]["cost"]["median"]["converted"] is False
    assert "rate" not in pay_usd["item_summary"]["cost"]["total"]

    rc_usd_h, out_usd_h, err_usd_h = _run_cli(
        ["runs", "turns", "--item-kind", "V", "--currency", "USD", "--dir", str(repo)]
    )
    assert rc_usd_h == 0, out_usd_h + err_usd_h
    assert "0.75 USD" in out_usd_h
    assert "converted" not in out_usd_h


@pytest.mark.core
def test_runs_turns_refuses_missing_rate_mixed_currencies_and_bad_args(
    tmp_path: Path,
) -> None:
    """Refuses missing rate (exit 1), mixed-currency totals/medians without --currency (exit 1), bad flags (exit 2)."""
    repo = _init_repo(
        tmp_path / "repo",
        project_config={
            "currency_exchange_rates": {
                "USD->EUR": {
                    "rate": "0.9",
                    "source": "ECB",
                    "date": "2026-12-01",
                }
            }
        },
    )
    id6 = "44fab-fob54"
    _seed_plan_with_turns(
        repo,
        id6,
        [
            _make_turn(
                run_id="run-20261229T120000Z-55555",
                turn_role="verify",
                turn_index=1,
                wall_seconds=10.0,
                cost_amount="1",
                cost_currency="USD",
                items=[
                    {
                        "item_id": "V-01",
                        "step_count": 1,
                        "cost": {"amount": "1", "currency": "USD"},
                        "wall_seconds": 10.0,
                    }
                ],
            ),
            _make_turn(
                run_id="run-20261229T120000Z-55555",
                turn_role="verify",
                turn_index=2,
                wall_seconds=20.0,
                cost_amount="2",
                cost_currency="EUR",
                items=[
                    {
                        "item_id": "V-02",
                        "step_count": 1,
                        "cost": {"amount": "2", "currency": "EUR"},
                        "wall_seconds": 20.0,
                    }
                ],
            ),
        ],
    )

    # 1. Mixed-currency turns and items without --currency -> refused at exit 1 (mentions totals and medians).
    rc_mix, out_mix, err_mix = _run_cli(
        ["runs", "turns", "--item-kind", "V", "--dir", str(repo), "--agent"]
    )
    assert rc_mix == 1, out_mix + err_mix
    rec_mix = json.loads(out_mix.strip())
    assert agent_schema.validate_agent_record(rec_mix) == []
    assert rec_mix["cmd"] == "runs turns"
    assert rec_mix["exit"] == 1
    assert rec_mix["outcome"] == "fail"
    assert "mixed-currency" in rec_mix["error"]
    assert "EUR" in rec_mix["error"] and "USD" in rec_mix["error"]

    # Mixed-currency turns WITH --currency EUR succeeds using offline USD->EUR rate!
    rc_ok, out_ok, err_ok = _run_cli(
        [
            "runs",
            "turns",
            "--item-kind",
            "V",
            "--currency",
            "EUR",
            "--dir",
            str(repo),
            "--json",
        ]
    )
    assert rc_ok == 0, out_ok + err_ok
    pay_ok = json.loads(out_ok)
    # 1 USD * 0.9 = 0.9 EUR; + 2 EUR = 2.9 EUR total; median = (0.9 + 2)/2 = 1.45 EUR.
    assert pay_ok["item_summary"]["cost"]["total"]["amount"] == "2.9"
    assert pay_ok["item_summary"]["cost"]["median"]["amount"] == "1.45"
    assert pay_ok["item_summary"]["cost"]["median"]["converted"] is True

    # 2. Missing exchange rate (GBP) -> refused at exit 1.
    rc_gbp, out_gbp, _err_gbp = _run_cli(
        ["runs", "turns", "--currency", "GBP", "--dir", str(repo), "--agent"]
    )
    assert rc_gbp == 1
    rec_gbp = json.loads(out_gbp.strip())
    assert agent_schema.validate_agent_record(rec_gbp) == []
    assert rec_gbp["exit"] == 1
    assert "missing offline exchange rate" in rec_gbp["error"]

    # 3. Unknown --role -> exit 2 with valid --agent error record.
    rc_role, out_role, _err_role = _run_cli(
        ["runs", "turns", "--role", "bogus-role", "--dir", str(repo), "--agent"]
    )
    assert rc_role == 2
    rec_role = json.loads(out_role.strip())
    assert agent_schema.validate_agent_record(rec_role) == []
    assert rec_role["cmd"] == "runs turns"
    assert rec_role["kind"] == "error"
    assert rec_role["exit"] == 2
    assert rec_role["outcome"] == "cannot-run"

    # 4. Malformed --currency (lowercase / wrong length) -> exit 2 with valid --agent error record.
    for bad_cur in ("eur", "US", "EURO", "123"):
        rc_c, out_c, _err_c = _run_cli(
            ["runs", "turns", "--currency", bad_cur, "--dir", str(repo), "--agent"]
        )
        assert rc_c == 2, f"expected exit 2 for {bad_cur!r}"
        rec_c = json.loads(out_c.strip())
        assert agent_schema.validate_agent_record(rec_c) == []
        assert rec_c["exit"] == 2

    # 5. --help output for both new commands describes flags and exit codes.
    rc_h1, out_h1, _ = _run_cli(["runs", "turns", "--help"])
    assert rc_h1 == 0
    for tok in (
        "--id6",
        "--ipd",
        "--role",
        "--item-kind",
        "--currency",
        "--dir",
        "--repo",
        "Exit codes:",
    ):
        assert tok in out_h1

    rc_h2, out_h2, _ = _run_cli(["runs", "import-turns", "--help"])
    assert rc_h2 == 0
    for tok in ("--dry-run", "--dir", "--repo", "run-id", "Exit codes:"):
        assert tok in out_h2


@pytest.mark.core
def test_show_with_runs_renders_tracked_turns_and_partial_synthetic_rows(
    tmp_path: Path,
) -> None:
    """aw show <id6> --with-runs renders tracked turns and turn_items with [source: tracked] and [self-reported]."""
    repo = _init_repo(tmp_path / "repo")
    id6 = "55gab-gob65"
    _seed_plan_with_turns(
        repo,
        id6,
        [
            _make_turn(
                run_id="run-20261229T130000Z-66666",
                turn_role="execute",
                turn_index=1,
                host="oc",
                model="claude-sonnet-4",
                step_count=3,
                tokens={"input": 1000, "output": 500, "total": 1500},
                cost_amount="0.25",
                cost_currency="USD",
                cost_source="host-recorded",
                wall_seconds=42.5,
                items=[
                    {
                        "item_id": "E-01",
                        "step_count": 3,
                        "tokens": {"input": 1000, "output": 500, "total": 1500},
                        "cost": {"amount": "0.25", "currency": "USD"},
                        "wall_seconds": 42.5,
                    }
                ],
            )
        ],
    )

    # Zero local runs; aw show <id6> --with-runs still renders tracked turns and turn_items.
    rc, out, err = _run_cli(["show", id6, "--with-runs", "--dir", str(repo)])
    assert rc == 0, out + err
    assert "Run history: unknown (0 local runs indexed" in out
    assert "Tracked execution [source: tracked]:" in out
    assert "- turns: 1 row(s) [source: tracked]" in out
    assert "seq=2 role=execute turn_index=1 outcome=succeeded" in out
    assert "host=oc" in out
    assert "model=claude-sonnet-4" in out
    assert "steps=3" in out
    assert "tokens=1500" in out
    assert "cost=0.25 USD (host-recorded)" in out
    assert "wall_seconds=42.5" in out
    assert "- turn_items: 1 row(s) [source: tracked]" in out
    assert (
        "turn_seq=2 item=E-01 steps=3 tokens=1500 cost=0.25 USD wall_seconds=42.5 [self-reported]"
        in out
    )
    assert "None" not in out

    # Partial synthetic rows (missing optional columns or explicit None values) omit absent fields cleanly.
    rendered_partial = meta_cli.render_artifact_runs_human(
        {
            "runs_indexed": 0,
            "runs_root": ".aw/records/runs",
            "coverage_status": "unknown",
            "tracked_execution": {
                "turns": [
                    {
                        "seq": 10,
                        "turn_role": "verify",
                        "turn_index": 1,
                        "outcome": "interrupted",
                        "host": None,
                        "model": None,
                        "cost_amount": None,
                        "wall_seconds": None,
                    }
                ],
                "turn_items": [
                    {
                        "turn_seq": 10,
                        "item_id": "V-01",
                        "step_count": 2,
                        "tokens_total": None,
                        "cost_amount": None,
                    }
                ],
            },
        }
    )
    assert (
        "seq=10 role=verify turn_index=1 outcome=interrupted [source: tracked]"
        in rendered_partial
    )
    assert "turn_seq=10 item=V-01 steps=2 [self-reported]" in rendered_partial
    assert "None" not in rendered_partial


def test_runs_analyze_non_regression_with_tracked_turns(tmp_path: Path) -> None:
    """aw runs analyze on a fixture run succeeds cleanly alongside tracked turns and turn_items."""
    repo = _init_repo(tmp_path / "repo")
    id6 = "66hab-hob76"
    run_id = "run-20261229T140000Z-77777"
    _seed_plan_with_turns(
        repo,
        id6,
        [
            _make_turn(
                run_id=run_id,
                turn_role="execute",
                tokens={"input": 500, "output": 100, "total": 600},
                cost_amount="0.08",
                cost_currency="USD",
                wall_seconds=12.0,
                items=[
                    {
                        "item_id": "E-01",
                        "step_count": 1,
                        "tokens": {"input": 500, "output": 100, "total": 600},
                        "cost": {"amount": "0.08", "currency": "USD"},
                        "wall_seconds": 12.0,
                    }
                ],
            )
        ],
    )

    # Seed a minimal local fixture run under .aw/records/runs/<run_id>.
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    sessions = run_dir / "sessions"
    sessions.mkdir(parents=True, exist_ok=True)
    (sessions / f"01-{id6}-attempt-1.jsonl").write_text(
        json.dumps(
            {
                "type": "step_finish",
                "timestamp": "2026-12-29T14:00:10Z",
                "part": {
                    "type": "step-finish",
                    "model": "claude-sonnet-4",
                    "provider": "anthropic",
                    "cost": 0.08,
                    "tokens": {"input": 500, "output": 100, "total": 600},
                    "time": {"start": 1798552800000, "end": 1798552810000},
                },
            }
        )
        + "\n",
        encoding="utf-8",
    )
    (run_dir / "state.json").write_text(
        json.dumps(
            {
                "run_id": run_id,
                "runner": "oc",
                "repo": str(repo),
                "status": "completed",
                "started_at": "2026-12-29T14:00:00Z",
                "ended_at": "2026-12-29T14:00:12Z",
                "queue": [
                    {
                        "position": 1,
                        "id6": id6,
                        "artifact_type": "ipd",
                        "action": "execute",
                        "status": "executed",
                        "attempts": [
                            {
                                "number": 1,
                                "status": "executed",
                                "disposition": "executed",
                                "exit_code": 0,
                                "started_at": "2026-12-29T14:00:00Z",
                                "ended_at": "2026-12-29T14:00:12Z",
                            }
                        ],
                    }
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    rc_an, out_an, err_an = _run_cli(["runs", "analyze", "--dir", str(repo), "--agent"])
    assert rc_an == 0, out_an + err_an
    rec_an = json.loads(out_an.strip())
    assert agent_schema.validate_agent_record(rec_an) == []
    assert rec_an["cmd"] == "runs analyze"
    assert rec_an["exit"] == 0
