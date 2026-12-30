"""Behavioral tests for `agent_workflows/turn_recording.py`.

Covers IPD `49puh-cin85` (E-01..E-05 / V-01..V-03) and specification `11dih-koc76`
requirements R-01, R-02, R-03, R-04, and R-08 using real git repositories, worktrees,
and host session fixtures.
"""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
from typing import Any, Dict, List

import pytest

from agent_workflows import (
    artifact_meta as meta,
    platform_lock,
    run_analytics_pricing as pricing,
    runner_shared,
    turn_recording as rec,
)


# Mark representative fast tests for the 30s core tier; all 12 run on explicit path and make test-all.


# --------------------------------------------------------------------------------------
# Real git repo and artifact log fixture helpers
# --------------------------------------------------------------------------------------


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
    (repo / ".aw" / "records" / "plans" / "executed").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "specs" / "pending").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "backlog" / "open").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "prompts" / "pending").mkdir(
        parents=True, exist_ok=True
    )
    (repo / ".aw" / "records" / "research" / "active").mkdir(
        parents=True, exist_ok=True
    )
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n", encoding="utf-8"
    )
    _git(repo, "add", ".gitignore", ".aw/config/project.json")
    _git(repo, "commit", "-q", "-m", "initial commit")
    return repo


def _sample_plan_text(id6: str) -> str:
    return (
        f"---\nid: {id6}\nstatus: approved\n---\n"
        "# IPD: Sample Plan\n\n"
        "## Goal\n\nDeliver sample feature.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "- [ ] E-01 Implement core helper.\n"
        "  - Depends on: none\n"
        "  - Expected outcome: Core helper works.\n"
        "  - Execution state: pending\n\n"
        "- [ ] E-02 Add tests.\n"
        "  - Depends on: E-01\n"
        "  - Expected outcome: Tests pass.\n"
        "  - Execution state: pending\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: pytest output\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n"
    )


def _seed_artifact(
    repo: Path,
    id6: str,
    *,
    artifact_type: str = "ipd",
    status: str = "approved",
    body_text: str | None = None,
    extra_events: List[Dict[str, Any]] | None = None,
) -> Path:
    rel_map = {
        "ipd": (
            f"plans/executed/20261229-demo-01-{id6}-sample.ipd.md"
            if status == "executed"
            else f"plans/pending/20261229-demo-01-{id6}-sample.ipd.md"
        ),
        "spec": f"specs/pending/20261229-demo-01-{id6}-sample.spec.md",
        "backlog": f"backlog/open/20261229-{id6}-sample.backlog.md",
        "prompt": f"prompts/pending/20261229-{id6}-sample.prompt.md",
        "research": f"research/active/20261229-{id6}-sample.research.md",
    }
    rel_path = rel_map[artifact_type]
    doc_path = repo / ".aw" / "records" / rel_path
    doc_path.parent.mkdir(parents=True, exist_ok=True)
    if body_text is None:
        if artifact_type == "ipd":
            body_text = _sample_plan_text(id6).replace(
                "status: approved", f"status: {status}", 1
            )
        else:
            body_text = (
                f"---\nid: {id6}\nstatus: {status}\n---\n# Sample {artifact_type}\n"
            )
    doc_path.write_text(body_text, encoding="utf-8")

    fields: Dict[str, Any] = {
        "id": id6,
        "type": artifact_type,
        "status": status if not extra_events else "draft",
        "title": f"Sample {artifact_type} {id6}",
    }
    if artifact_type == "ipd":
        fields["set"] = "demo"
        fields["order"] = 1

    events: List[Dict[str, Any]] = [
        {
            "v": 1,
            "seq": 1,
            "append": 1,
            "at": "2026-12-29T09:00:00Z",
            "actor": {"tool": "aw"},
            "op": "create",
            "path": rel_path
            if not extra_events
            else f"plans/pending/20261229-demo-01-{id6}-sample.ipd.md",
            "fields": fields,
        }
    ]
    if extra_events:
        events.extend(extra_events)

    log_path = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    log_path.write_bytes("".join(meta.encode_event(e) for e in events).encode("utf-8"))
    _git(repo, "add", f".aw/records/{rel_path}", f".aw/records/meta/{id6}.jsonl")
    _git(repo, "commit", "-q", "-m", f"seed {artifact_type} {id6}")
    return log_path


def _write_jsonl(path: Path, records: List[Dict[str, Any]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(r) + "\n" for r in records),
        encoding="utf-8",
    )
    return path


def _turn_events_from_log(
    repo_or_wt: Path, id6: str, *, git_ref: str | None = None
) -> List[Dict[str, Any]]:
    ctx = meta.legacy_context(repo_or_wt)
    with meta.ephemeral_if_uninitialized():
        if git_ref is None:
            hist = meta.history(id6, project_context=ctx)
        else:
            res = meta.read_at(id6, git_ref, project_context=ctx)
            if res.kind != "ok":
                res = meta._read_log_state_at(id6, git_ref, project_context=ctx)
            assert res.kind == "ok", res.error
            hist = res.history
    return [ev for ev in hist if ev.get("op") == "turn"]


# --------------------------------------------------------------------------------------
# V-01: Per-host extraction, AW-ITEM splits, money/pricing, cut-off timestamps, R-08
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_build_turn_event_opencode_aw_item_and_host_recorded_money(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path / "repo")
    id6 = "11bab-bob11"
    _seed_artifact(repo, id6, artifact_type="ipd", status="approved")

    run_dir = repo / ".aw" / "records" / "runs" / "run-20261229T100000Z-101"
    session = _write_jsonl(
        run_dir / "sessions" / f"01-{id6}-attempt-1.jsonl",
        [
            {"type": "step_start", "timestamp": "2026-12-29T10:00:00Z"},
            {
                "type": "text",
                "timestamp": "2026-12-29T10:00:02Z",
                "part": {
                    "text": "Pre-marker exploration.\n```md\nAW-ITEM: E-01\n```\nStill unattributed."
                },
            },
            {
                "type": "step_finish",
                "timestamp": "2026-12-29T10:00:10Z",
                "part": {
                    "tokens": {
                        "input": 100,
                        "output": 20,
                        "cache": {"read": 500, "write": 10},
                    },
                    "cost": 5e-05,
                    "duration_seconds": 10.0,
                },
            },
            {"type": "step_start", "timestamp": "2026-12-29T10:00:10Z"},
            {
                "type": "text",
                "timestamp": "2026-12-29T10:00:12Z",
                "part": {"text": "AW-ITEM: E-01\nWorking on E-01."},
            },
            {
                "type": "step_finish",
                "timestamp": "2026-12-29T10:00:30Z",
                "part": {
                    "tokens": {
                        "input": 200,
                        "output": 40,
                        "cache": {"read": 1000, "write": 20},
                    },
                    "cost": 0.00150,
                    "duration_seconds": 20.0,
                },
            },
            {
                "type": "text",
                "timestamp": "2026-12-29T10:00:31Z",
                "part": {"text": "AW-ITEM: E-99\nUnknown item."},
            },
            {
                "type": "step_finish",
                "timestamp": "2026-12-29T10:00:40Z",
                "part": {
                    "tokens": {
                        "input": 50,
                        "output": 10,
                        "cache": {"read": 100, "write": 0},
                    },
                    "cost": 0.0,
                    "duration_seconds": 10.0,
                },
            },
            {
                "type": "text",
                "timestamp": "2026-12-29T10:00:41Z",
                "part": {"text": "AW-ITEM: V-99\nAW-REVIEW: DONE"},
            },
        ],
    )

    state = {
        "run_id": "run-20261229T100000Z-101",
        "driver": {"id": "oc_runipd", "path": "/home/" + "alice/private/oc_runipd.py"},
        "options": {"model": "anthropic/claude-sonnet-4", "variant": "high"},
    }
    item = {"position": 1, "id6": id6, "artifact_type": "ipd", "action": "execute"}
    attempt = {
        "number": 1,
        "started_at": "2026-12-29T10:00:00Z",
        "ended_at": "2026-12-29T10:00:45Z",
        "session_id": "ses_" + "secret12345678",
        "verify_session_id": "ses_" + "verify12345678",
        "argv": ["opencode", "run", "/home/" + "alice/secret"],
    }

    built = rec.build_turn_event(
        repo_root=repo,
        run_id=state["run_id"],
        item=item,
        attempt=attempt,
        session_path=session,
        state=state,
        runs_root=run_dir.parent,
    )
    assert built is not None
    ev, actor = built

    assert actor == {"tool": "oc_runipd"}
    assert "model" not in actor
    assert ev["op"] == "turn"
    assert ev["host"] == "oc"
    assert ev["turn_role"] == "execute"
    assert ev["step_count"] == 3
    assert ev["attribution"] == "self-reported"
    # Two unknown markers (E-99 with step + V-99 with 0 steps after it).
    assert ev["attribution_errors"] == 2
    assert ev["tokens"] == {
        "input": 350,
        "output": 70,
        "cache_read": 1600,
        "cache_write": 30,
        "total": 2050,
    }
    assert "reasoning" not in ev["tokens"]
    # 0.00005 + 0.0015 + 0 = 0.00155 exact decimal string, host-recorded USD, no price_rate_set.
    assert ev["cost"] == {"amount": "0.00155", "currency": "USD"}
    assert ev["cost_source"] == "host-recorded"
    assert "price_rate_set" not in ev
    assert ev["model"] == "anthropic/claude-sonnet-4"
    assert ev["variant"] == "high"
    # R-08: no forbidden keys leaked.
    for forbidden in (
        "session_id",
        "verify_session_id",
        "argv",
        "prompt_body",
        "tool_io",
    ):
        assert forbidden not in ev

    by_id = {row["item_id"]: row for row in ev["items"]}
    assert set(by_id) == {"E-01", "unattributed"}
    assert by_id["E-01"]["step_count"] == 1
    assert by_id["E-01"]["cost"] == {"amount": "0.0015", "currency": "USD"}
    assert by_id["unattributed"]["step_count"] == 2
    assert by_id["unattributed"]["cost"] == {"amount": "0.00005", "currency": "USD"}
    # Residual 5s (45s turn wall - 40s step durations) absorbed into unattributed.
    assert by_id["E-01"]["wall_seconds"] == 20.0
    assert by_id["unattributed"]["wall_seconds"] == 25.0


def test_build_turn_event_antigravity_codex_and_kiro_token_mapping(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path / "repo")
    id6 = "12cac-coc12"
    _seed_artifact(repo, id6, artifact_type="ipd", status="approved")
    run_dir = repo / ".aw" / "records" / "runs" / "run-20261229T110000Z-102"
    item = {"position": 1, "id6": id6, "artifact_type": "ipd", "action": "execute"}

    # 1. Antigravity: output_tokens unchanged, thinking_tokens -> reasoning,
    # fallback total = input + output WITHOUT double-counting thinking_tokens.
    agy_sess = _write_jsonl(
        run_dir / "sessions" / f"01-{id6}-attempt-1.jsonl",
        [
            {
                "event": "step_update",
                "step_update": {
                    "state": "DONE",
                    "step_type": "agent_response",
                    "timestamp": "2026-12-29T11:00:05Z",
                    "duration_seconds": 5.0,
                    "text": "AW-ITEM: E-01\nDone.",
                    "usage": {
                        "input_tokens": 1000,
                        "output_tokens": 400,
                        "thinking_tokens": 150,
                        "cache_read_tokens": 200,
                    },
                },
            }
        ],
    )
    agy_built = rec.build_turn_event(
        repo_root=repo,
        run_id="run-20261229T110000Z-102",
        item=item,
        attempt={
            "number": 1,
            "started_at": "2026-12-29T11:00:00Z",
            "ended_at": "2026-12-29T11:00:05Z",
        },
        session_path=agy_sess,
        host="agy",
        driver_tool="agy_runipd",
        runs_root=run_dir.parent,
    )
    assert agy_built is not None
    agy_ev, agy_actor = agy_built
    assert agy_actor == {"tool": "agy_runipd"}
    assert agy_ev["tokens"] == {
        "input": 1000,
        "output": 400,
        "cache_read": 200,
        "reasoning": 150,
        "total": 1400,
    }
    assert "cache_write" not in agy_ev["tokens"]
    assert "cost" not in agy_ev
    assert "cost_source" not in agy_ev
    assert "price_rate_set" not in agy_ev
    assert "model" not in agy_ev
    assert "requested_model" not in agy_ev
    assert "variant" not in agy_ev

    # 2. Codex: cached_input_tokens -> cache_read, uncached input = max(0, input_tokens - cached_input_tokens),
    # reasoning_tokens -> reasoning.
    codex_sess = _write_jsonl(
        run_dir / "sessions" / f"01-{id6}-attempt-2.jsonl",
        [
            {
                "type": "item.completed",
                "timestamp": "2026-12-29T11:01:02Z",
                "item": {
                    "type": "agent_message",
                    "text": "AW-ITEM: E-02\nWriting tests.",
                },
            },
            {
                "type": "turn.completed",
                "timestamp": "2026-12-29T11:01:10Z",
                "duration_seconds": 10.0,
                "usage": {
                    "input_tokens": 1200,
                    "cached_input_tokens": 900,
                    "output_tokens": 250,
                    "reasoning_tokens": 80,
                },
            },
        ],
    )
    codex_built = rec.build_turn_event(
        repo_root=repo,
        run_id="run-20261229T110000Z-102",
        item=item,
        attempt={
            "number": 2,
            "started_at": "2026-12-29T11:01:00Z",
            "ended_at": "2026-12-29T11:01:10Z",
        },
        session_path=codex_sess,
        host="codex",
        driver_tool="codex_runipd",
        runs_root=run_dir.parent,
    )
    assert codex_built is not None
    codex_ev, codex_actor = codex_built
    assert codex_actor == {"tool": "codex_runipd"}
    assert codex_ev["tokens"] == {
        "input": 300,
        "output": 250,
        "cache_read": 900,
        "reasoning": 80,
        "total": 1530,
    }
    assert "cache_write" not in codex_ev["tokens"]

    # 3. Kiro / generic usage keys.
    kiro_sess = _write_jsonl(
        run_dir / "sessions" / f"01-{id6}-attempt-3.jsonl",
        [
            {
                "at": "2026-12-29T11:02:05Z",
                "type": "turn_complete",
                "duration_ms": 4000,
                "usage": {
                    "inputTokens": 500,
                    "outputTokens": 120,
                    "cacheReadTokens": 300,
                },
            }
        ],
    )
    kiro_built = rec.build_turn_event(
        repo_root=repo,
        run_id="run-20261229T110000Z-102",
        item=item,
        attempt={
            "number": 3,
            "started_at": "2026-12-29T11:02:00Z",
            "ended_at": "2026-12-29T11:02:05Z",
        },
        session_path=kiro_sess,
        host="kiro",
        driver_tool="kiro_runipd",
        runs_root=run_dir.parent,
    )
    assert kiro_built is not None
    kiro_ev, kiro_actor = kiro_built
    assert kiro_actor == {"tool": "kiro_runipd"}
    assert kiro_ev["tokens"] == {
        "input": 500,
        "output": 120,
        "cache_read": 300,
        "total": 920,
    }
    assert "cache_write" not in kiro_ev["tokens"]
    assert "reasoning" not in kiro_ev["tokens"]


def test_build_turn_event_non_ipd_uses_none_known_ids_and_zero_errors(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path / "repo")
    spec_id = "13dad-dod13"
    _seed_artifact(repo, spec_id, artifact_type="spec", status="approved")

    run_dir = repo / ".aw" / "records" / "runs" / "run-20261229T120000Z-103"
    session = _write_jsonl(
        run_dir / "sessions" / f"01-{spec_id}-attempt-1.jsonl",
        [
            {
                "type": "text",
                "timestamp": "2026-12-29T12:00:01Z",
                "part": {"text": "AW-ITEM: E-99\nDrafting plan from spec."},
            },
            {
                "type": "step_finish",
                "timestamp": "2026-12-29T12:00:10Z",
                "part": {"tokens": {"input": 400, "output": 100}},
            },
        ],
    )
    built = rec.build_turn_event(
        repo_root=repo,
        run_id="run-20261229T120000Z-103",
        item={
            "position": 1,
            "id6": spec_id,
            "artifact_type": "spec",
            "action": "graduate",
        },
        attempt={
            "number": 1,
            "started_at": "2026-12-29T12:00:00Z",
            "ended_at": "2026-12-29T12:00:10Z",
        },
        session_path=session,
        host="oc",
        driver_tool="oc_runipd",
        runs_root=run_dir.parent,
    )
    assert built is not None
    ev, _actor = built
    assert ev["turn_role"] == "produce"
    assert ev["attribution_errors"] == 0
    assert ev["items"] == [
        {
            "item_id": "unattributed",
            "step_count": 1,
            "tokens": {"input": 400, "output": 100, "total": 500},
            "wall_seconds": 10.0,
        }
    ]


def test_build_turn_event_priced_cost_and_pricing_refusal_omission(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path / "repo")
    id6 = "14faf-fof14"
    _seed_artifact(repo, id6, artifact_type="ipd", status="approved")
    run_dir = repo / ".aw" / "records" / "runs" / "run-20261229T121000Z-104"
    item = {"position": 1, "id6": id6, "artifact_type": "ipd", "action": "execute"}

    # Priceable Antigravity session (no thinking_tokens, Era B rates: $5.50/M in, $27.50/M out, $0.55/M cache).
    priceable_sess = _write_jsonl(
        run_dir / "sessions" / f"01-{id6}-attempt-1.jsonl",
        [
            {
                "event": "step_update",
                "step_update": {
                    "state": "DONE",
                    "step_type": "agent_response",
                    "timestamp": "2026-12-29T12:10:05Z",
                    "duration_seconds": 5.0,
                    "text": "AW-ITEM: E-01\nStep 1",
                    "usage": {
                        "input_tokens": 1_000_000,
                        "output_tokens": 0,
                        "cache_read_tokens": 0,
                    },
                },
            },
            {
                "event": "step_update",
                "step_update": {
                    "state": "DONE",
                    "step_type": "agent_response",
                    "timestamp": "2026-12-29T12:10:10Z",
                    "duration_seconds": 5.0,
                    "text": "AW-ITEM: V-01\nStep 2",
                    "usage": {
                        "input_tokens": 0,
                        "output_tokens": 1_000_000,
                        "cache_read_tokens": 0,
                    },
                },
            },
        ],
    )
    priced_built = rec.build_turn_event(
        repo_root=repo,
        run_id="run-20261229T121000Z-104",
        item=item,
        attempt={
            "number": 1,
            "started_at": "2026-12-29T12:10:00Z",
            "ended_at": "2026-12-29T12:10:10Z",
        },
        session_path=priceable_sess,
        host="agy",
        driver_tool="agy_runipd",
        runs_root=run_dir.parent,
        price_schedule=pricing.MEASURED_SCHEDULE,
    )
    assert priced_built is not None
    priced_ev, _ = priced_built
    assert priced_ev["cost"] == {"amount": "33", "currency": "USD"}
    assert priced_ev["cost_source"] == "priced"
    assert priced_ev["price_rate_set"] == "era-b"
    by_id = {r["item_id"]: r for r in priced_ev["items"]}
    assert by_id["E-01"]["cost"] == {"amount": "5.5", "currency": "USD"}
    assert by_id["V-01"]["cost"] == {"amount": "27.5", "currency": "USD"}

    # Unpriced model (google/gemini-3.8-flash) -> refused cleanly, omitting cost fields.
    refused_built = rec.build_turn_event(
        repo_root=repo,
        run_id="run-20261229T121000Z-104",
        item=item,
        attempt={
            "number": 2,
            "started_at": "2026-12-29T12:10:00Z",
            "ended_at": "2026-12-29T12:10:10Z",
        },
        session_path=priceable_sess,
        host="agy",
        driver_tool="agy_runipd",
        model="google/gemini-3.8-flash",
        runs_root=run_dir.parent,
        price_schedule=pricing.MEASURED_SCHEDULE,
    )
    assert refused_built is not None
    refused_ev, _ = refused_built
    assert "cost" not in refused_ev
    assert "cost_source" not in refused_ev
    assert "price_rate_set" not in refused_ev

    # Schedule raising PricingRefusal exception -> caught cleanly, omitting cost fields.
    class _RaisingSchedule:
        schedule_version = "raising-v1"

        def era_for(self, **_kwargs: Any) -> Any:
            raise pricing.PricingRefusal("synthetic refusal")

    exc_built = rec.build_turn_event(
        repo_root=repo,
        run_id="run-20261229T121000Z-104",
        item=item,
        attempt={
            "number": 3,
            "started_at": "2026-12-29T12:10:00Z",
            "ended_at": "2026-12-29T12:10:10Z",
        },
        session_path=priceable_sess,
        host="agy",
        driver_tool="agy_runipd",
        runs_root=run_dir.parent,
        price_schedule=_RaisingSchedule(),
    )
    assert exc_built is not None
    exc_ev, _ = exc_built
    assert "cost" not in exc_ev
    assert "cost_source" not in exc_ev
    assert "price_rate_set" not in exc_ev


def test_build_turn_event_interrupted_timestamps_prompt1_dedup_and_adhoc_skip(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path / "repo")
    id6 = "15gag-gog15"
    _seed_artifact(repo, id6, artifact_type="ipd", status="approved")
    run_dir = repo / ".aw" / "records" / "runs" / "run-20261229T130000Z-105"
    item = {"position": 1, "id6": id6, "artifact_type": "ipd", "action": "execute"}

    # 1. Crash after a non-step raw session event (step_start / text) -> derives ended_at from raw JSONL.
    non_step_sess = _write_jsonl(
        run_dir / "sessions" / f"01-{id6}-attempt-1.jsonl",
        [
            {"type": "step_start", "timestamp": "2026-12-29T13:00:05Z"},
            {
                "type": "text",
                "timestamp": "2026-12-29T13:00:18Z",
                "part": {"text": "partial output before crash"},
            },
        ],
    )
    built_raw = rec.build_turn_event(
        repo_root=repo,
        run_id="run-20261229T130000Z-105",
        item=item,
        attempt={"number": 1, "started_at": "2026-12-29T13:00:00Z"},
        session_path=non_step_sess,
        host="oc",
        driver_tool="oc_runipd",
        outcome="interrupted",
        runs_root=run_dir.parent,
    )
    assert built_raw is not None
    ev_raw, _ = built_raw
    assert ev_raw["outcome"] == "interrupted"
    assert ev_raw["step_count"] == 0
    assert ev_raw["ended_at"] == "2026-12-29T13:00:18Z"
    assert ev_raw["wall_seconds"] == 18.0

    # 1b. Crash after a parsed step -> derives ended_at from parsed step timestamp.
    step_crash_sess = _write_jsonl(
        run_dir / "sessions" / f"01-{id6}-attempt-4.jsonl",
        [
            {
                "type": "step_finish",
                "timestamp": "2026-12-29T13:00:22Z",
                "part": {"tokens": {"input": 50, "output": 10}},
            }
        ],
    )
    built_step = rec.build_turn_event(
        repo_root=repo,
        run_id="run-20261229T130000Z-105",
        item=item,
        attempt={"number": 4, "started_at": "2026-12-29T13:00:00Z"},
        session_path=step_crash_sess,
        host="oc",
        driver_tool="oc_runipd",
        outcome="interrupted",
        runs_root=run_dir.parent,
    )
    assert built_step is not None
    assert built_step[0]["ended_at"] == "2026-12-29T13:00:22Z"
    assert built_step[0]["wall_seconds"] == 22.0

    # 2. Matching events.jsonl record later than raw session -> takes max UTC timestamp.
    built_evts = rec.build_turn_event(
        repo_root=repo,
        run_id="run-20261229T130000Z-105",
        item=item,
        attempt={"number": 1, "started_at": "2026-12-29T13:00:00Z"},
        session_path=non_step_sess,
        events=[
            {
                "event": "turn-dispatched",
                "at": "2026-12-29T13:00:00Z",
                "item_position": 1,
                "attempt": 1,
                "turn_role": "execute",
            },
            {
                "event": "turn-heartbeat",
                "at": "2026-12-29T13:00:35Z",
                "item_position": 1,
                "attempt": 1,
                "turn_role": "execute",
            },
        ],
        host="oc",
        driver_tool="oc_runipd",
        outcome="interrupted",
        runs_root=run_dir.parent,
    )
    assert built_evts is not None
    assert built_evts[0]["ended_at"] == "2026-12-29T13:00:35Z"
    assert built_evts[0]["wall_seconds"] == 35.0

    # 3. No observed timestamp >= started_at -> omits BOTH ended_at and wall_seconds.
    stale_sess = _write_jsonl(
        run_dir / "sessions" / f"01-{id6}-attempt-2.jsonl",
        [{"type": "step_start", "timestamp": "2026-12-29T12:59:50Z"}],
    )
    built_none = rec.build_turn_event(
        repo_root=repo,
        run_id="run-20261229T130000Z-105",
        item=item,
        attempt={"number": 2, "started_at": "2026-12-29T13:00:00Z"},
        session_path=stale_sess,
        events=[
            {
                "event": "turn-dispatched",
                "at": "2026-12-29T13:00:00Z",
                "item_position": 1,
                "attempt": 2,
                "turn_role": "execute",
            }
        ],
        host="oc",
        driver_tool="oc_runipd",
        outcome="interrupted",
        runs_root=run_dir.parent,
    )
    assert built_none is not None
    assert "ended_at" not in built_none[0]
    assert "wall_seconds" not in built_none[0]
    assert "wall_seconds" not in built_none[0]["items"][0]

    # 4. Prompt 1 pair deduplication (attempt-3.jsonl + attempt-3-review-step-01-structure.jsonl).
    p1_dup = _write_jsonl(
        run_dir / "sessions" / f"01-{id6}-attempt-3.jsonl",
        [
            {
                "type": "step_finish",
                "timestamp": "2026-12-29T13:05:05Z",
                "part": {"tokens": {"input": 10, "output": 5}},
            }
        ],
    )
    p1_step = _write_jsonl(
        run_dir / "sessions" / f"01-{id6}-attempt-3-review-step-01-structure.jsonl",
        [
            {
                "type": "step_finish",
                "timestamp": "2026-12-29T13:05:05Z",
                "part": {"tokens": {"input": 10, "output": 5}},
            }
        ],
    )
    assert rec.deduplicate_prompt1_sessions([p1_dup, p1_step]) == [p1_step]
    assert (
        rec.build_turn_event(
            repo_root=repo,
            run_id="run-20261229T130000Z-105",
            item={
                "position": 1,
                "id6": id6,
                "artifact_type": "ipd",
                "action": "review",
            },
            attempt={"number": 3, "started_at": "2026-12-29T13:05:00Z"},
            session_path=p1_dup,
            host="oc",
            driver_tool="oc_runipd",
            runs_root=run_dir.parent,
        )
        is None
    )
    p1_built = rec.build_turn_event(
        repo_root=repo,
        run_id="run-20261229T130000Z-105",
        item={"position": 1, "id6": id6, "artifact_type": "ipd", "action": "review"},
        attempt={
            "number": 3,
            "started_at": "2026-12-29T13:05:00Z",
            "ended_at": "2026-12-29T13:05:05Z",
        },
        session_path=p1_step,
        log_suffix="review-step-01-structure",
        host="oc",
        driver_tool="oc_runipd",
        runs_root=run_dir.parent,
    )
    assert p1_built is not None
    assert p1_built[0]["turn_role"] == "review-step"

    # 5. adhoc-prompt skipping (both artifact_type and id6 == "adhoc0").
    assert (
        rec.build_turn_event(
            repo_root=repo,
            run_id="run-adhoc-1",
            item={
                "position": 1,
                "id6": "adhoc0",
                "artifact_type": "adhoc-prompt",
                "action": "execute",
            },
            host="oc",
            driver_tool="oc_runipd",
        )
        is None
    )


# --------------------------------------------------------------------------------------
# V-02: Single-copy routing (lane, adoptable, parked, unmerged/displaced/audit on main)
# --------------------------------------------------------------------------------------


def _sample_turn_event(
    *,
    run_id: str = "run-20261229T140000Z-201",
    item_position: int = 1,
    attempt: int = 1,
    turn_role: str = "execute",
    turn_index: int = 1,
    host: str = "oc",
    outcome: str = "succeeded",
) -> Dict[str, Any]:
    return {
        "op": "turn",
        "run_id": run_id,
        "item_position": item_position,
        "attempt": attempt,
        "turn_role": turn_role,
        "turn_index": turn_index,
        "host": host,
        "started_at": "2026-12-29T14:00:00Z",
        "ended_at": "2026-12-29T14:00:10Z",
        "wall_seconds": 10.0,
        "step_count": 1,
        "outcome": outcome,
        "tokens": {"input": 100, "output": 25, "total": 125},
        "cost": {"amount": "0.002", "currency": "USD"},
        "cost_source": "host-recorded",
        "items": [
            {
                "item_id": "unattributed",
                "step_count": 1,
                "tokens": {"input": 100, "output": 25, "total": 125},
                "cost": {"amount": "0.002", "currency": "USD"},
                "wall_seconds": 10.0,
            }
        ],
        "attribution": "self-reported",
        "attribution_errors": 0,
    }


def test_lane_turn_and_adoptable_lane_reach_main_once_via_integration(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path / "repo")
    id6 = "16hah-hoh16"
    _seed_artifact(repo, id6, artifact_type="ipd", status="approved")

    lane_wt = tmp_path / "wt-lane"
    _git(repo, "worktree", "add", "-b", f"aw/lane/{id6}", str(lane_wt), "main")

    # Attempt 1 writes turn 1 on lane; lane remains adoptable.
    ev1 = _sample_turn_event(attempt=1, turn_role="execute", turn_index=1)
    actor = {"tool": "oc_runipd"}
    out1 = rec.record_turn_on_lane(lane_wt, id6, ev1, actor)
    assert out1.recorded is True
    assert out1.commit is not None
    # Duplicate on lane is skipped cleanly.
    dup1 = rec.record_turn_on_lane(lane_wt, id6, ev1, actor)
    assert dup1.recorded is False and dup1.skipped_reason == "duplicate"
    # main does not have it yet (single-copy on lane).
    assert not rec.log_has_turn_identity(repo, id6, rec.turn_identity_key(ev1))  # type: ignore[arg-type]

    # Attempt 2 adopts the same lane and writes attempt 2 turn on the lane.
    ev2 = _sample_turn_event(attempt=2, turn_role="correction", turn_index=1)
    out2 = rec.record_turn_on_lane(lane_wt, id6, ev2, actor)
    assert out2.recorded is True

    # Fast-forward integrate the lane onto main -> both turns land on main once.
    _git(repo, "merge", "--ff-only", f"aw/lane/{id6}")
    main_turns = _turn_events_from_log(repo, id6)
    assert [rec.turn_identity_key(e) for e in main_turns] == [
        rec.turn_identity_key(ev1),
        rec.turn_identity_key(ev2),
    ]
    # Re-recording on lane now sees the identity on main and skips.
    dup_after_merge = rec.record_turn_on_lane(lane_wt, id6, ev1, actor)
    assert (
        dup_after_merge.recorded is False
        and dup_after_merge.skipped_reason == "duplicate"
    )


def test_parked_review_turns_survive_sweep_lane_reset(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path / "repo")
    id6 = "17jaj-joj17"
    _seed_artifact(repo, id6, artifact_type="ipd", status="to-review")
    run_id = "run-20261229T141000Z-202"

    sweep_wt = tmp_path / "wt-sweep"
    _git(repo, "worktree", "add", "-b", "aw/lane/review-sweep", str(sweep_wt), "main")
    base_tip = _git(sweep_wt, "rev-parse", "HEAD").stdout.strip()

    ev = _sample_turn_event(
        run_id=run_id, attempt=1, turn_role="review-step", turn_index=1
    )
    out = rec.record_turn_on_lane(sweep_wt, id6, ev, {"tool": "oc_runipd"})
    assert out.recorded is True

    # Park onto aw/parked/<run_id>/<id6> and reset shared sweep lane back to base_tip.
    parked_branch = f"aw/parked/{run_id}/{id6}"
    _git(sweep_wt, "branch", "-f", parked_branch, "HEAD")
    _git(sweep_wt, "reset", "--hard", base_tip)

    ident = rec.turn_identity_key(ev)
    assert ident is not None
    # Sweep lane and main do NOT have it, while the parked branch retains it.
    assert not rec.log_has_turn_identity(sweep_wt, id6, ident)
    assert not rec.log_has_turn_identity(repo, id6, ident)
    assert rec.log_has_turn_identity(repo, id6, ident, git_ref=parked_branch)


def test_flush_displaced_terminal_unmerged_audit_and_production_target(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path / "repo")
    id6 = "18kak-kok18"
    spec_id = "19pap-pop19"
    _seed_artifact(repo, id6, artifact_type="ipd", status="approved")
    _seed_artifact(repo, spec_id, artifact_type="spec", status="approved")
    run_id = "run-20261229T142000Z-203"

    # 1. Displaced lane: turn committed on lane1, then flushed to main BEFORE cutting fresh lane2.
    lane1 = tmp_path / "wt-lane-1"
    _git(repo, "worktree", "add", "-b", f"aw/lane/{id6}-a1", str(lane1), "main")
    ev_a1 = _sample_turn_event(
        run_id=run_id, attempt=1, turn_role="execute", turn_index=1
    )
    assert (
        rec.record_turn_on_lane(lane1, id6, ev_a1, {"tool": "oc_runipd"}).recorded
        is True
    )

    item: Dict[str, Any] = {
        "position": 1,
        "id6": id6,
        "artifact_type": "ipd",
        "attempts": [
            {
                "number": 1,
                "worktree": str(lane1),
                "worktree_branch": f"aw/lane/{id6}-a1",
            }
        ],
    }
    state = {"run_id": run_id}
    flushed = rec.flush_unmerged_lane_turns_to_main(
        repo, lane1, item, state, actor_tool="oc_runipd"
    )
    assert len(flushed) == 1 and flushed[0].recorded is True
    assert item["lane_adoptable"] is False
    assert item["attempts"][0]["lane_adoptable"] is False
    # Discarded lane keeps its committed turn untouched (never deleted/rewritten).
    assert len(_turn_events_from_log(lane1, id6)) == 1
    assert len(_turn_events_from_log(repo, id6)) == 1

    # Repeat flush produces zero duplicates.
    flushed_again = rec.flush_unmerged_lane_turns_to_main(
        repo, lane1, item, state, actor_tool="oc_runipd"
    )
    assert len(flushed_again) == 1 and flushed_again[0].skipped_reason == "duplicate"
    assert len(_turn_events_from_log(repo, id6)) == 1

    # Cut fresh lane2 from main AFTER flush -> inherits attempt 1 turn cleanly without seq collision.
    lane2 = tmp_path / "wt-lane-2"
    _git(repo, "worktree", "add", "-b", f"aw/lane/{id6}-a2", str(lane2), "main")
    ev_a2 = _sample_turn_event(
        run_id=run_id, attempt=2, turn_role="execute", turn_index=1
    )
    assert (
        rec.record_turn_on_lane(lane2, id6, ev_a2, {"tool": "oc_runipd"}).recorded
        is True
    )
    _git(repo, "merge", "--ff-only", f"aw/lane/{id6}-a2")
    assert len(_turn_events_from_log(repo, id6)) == 2

    # 2. Production turns target the producing spec or backlog id6 (never a produced plan id6).
    backlog_id = "26tat-tot26"
    _seed_artifact(repo, backlog_id, artifact_type="backlog", status="open")
    ev_prod = _sample_turn_event(
        run_id=run_id, item_position=2, attempt=1, turn_role="produce", turn_index=1
    )
    prod_out = rec.record_turn_on_main(repo, spec_id, ev_prod, {"tool": "oc_runipd"})
    assert prod_out.recorded is True
    assert len(_turn_events_from_log(repo, spec_id)) == 1
    ev_bklg = _sample_turn_event(
        run_id=run_id, item_position=4, attempt=1, turn_role="produce", turn_index=1
    )
    bklg_out = rec.record_turn_on_main(repo, backlog_id, ev_bklg, {"tool": "oc_runipd"})
    assert bklg_out.recorded is True
    assert len(_turn_events_from_log(repo, backlog_id)) == 1

    # Missing target metadata log skips cleanly without creating an orphan log.
    missing_id = "27vav-vov27"
    missing_out = rec.record_turn_on_main(
        repo, missing_id, ev_bklg, {"tool": "oc_runipd"}
    )
    assert missing_out.recorded is False and missing_out.skipped_reason == "missing-log"
    assert not (repo / ".aw" / "records" / "meta" / f"{missing_id}.jsonl").exists()

    # 3. Post-finalize audit turn appends cleanly after op: finalize on an executed plan.
    exec_id = "21mam-mom21"
    _seed_artifact(
        repo,
        exec_id,
        artifact_type="ipd",
        status="executed",
        extra_events=[
            {
                "v": 1,
                "seq": 2,
                "append": 2,
                "at": "2026-12-29T09:01:00Z",
                "actor": {"tool": "aw set"},
                "op": "transition",
                "from": "draft",
                "to": "to-review",
            },
            {
                "v": 1,
                "seq": 3,
                "append": 3,
                "at": "2026-12-29T09:02:00Z",
                "actor": {"tool": "aw set"},
                "op": "transition",
                "from": "to-review",
                "to": "reviewed",
            },
            {
                "v": 1,
                "seq": 4,
                "append": 4,
                "at": "2026-12-29T09:03:00Z",
                "actor": {"tool": "aw set"},
                "op": "transition",
                "from": "reviewed",
                "to": "approved",
            },
            {
                "v": 1,
                "seq": 5,
                "append": 5,
                "at": "2026-12-29T09:04:00Z",
                "actor": {"tool": "aw ipd finalize", "model": "test-model"},
                "op": "transition",
                "from": "approved",
                "to": "executed",
                "path": f"plans/executed/20261229-demo-01-{exec_id}-sample.ipd.md",
            },
            {
                "v": 1,
                "seq": 6,
                "append": 5,
                "at": "2026-12-29T09:04:00Z",
                "actor": {"tool": "aw ipd finalize", "model": "test-model"},
                "op": "finalize",
                "changed_paths": [],
                "scope_result": "within",
                "out_of_scope_paths": [],
                "widened_paths": [],
                "items": [],
                "turns": [],
            },
        ],
    )
    ev_audit = _sample_turn_event(
        run_id=run_id, item_position=3, attempt=1, turn_role="audit", turn_index=1
    )
    audit_out = rec.record_turn_on_main(repo, exec_id, ev_audit, {"tool": "oc_runipd"})
    assert audit_out.recorded is True
    ev_mc = _sample_turn_event(
        run_id=run_id,
        item_position=3,
        attempt=1,
        turn_role="merge-conflict",
        turn_index=1,
    )
    mc_out = rec.record_turn_on_main(repo, exec_id, ev_mc, {"tool": "oc_runipd"})
    assert mc_out.recorded is True
    assert len(_turn_events_from_log(repo, exec_id)) == 2

    # 4. Integration lock busy -> fails closed with IntegrationLockUnavailableError.
    lock_file = runner_shared.integration_lock_path(repo)
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    with platform_lock.held(lock_file):
        ev_locked = _sample_turn_event(
            run_id=run_id, item_position=3, attempt=2, turn_role="audit", turn_index=1
        )
        with pytest.raises(rec.IntegrationLockUnavailableError):
            rec.record_turn_on_main(
                repo, exec_id, ev_locked, {"tool": "oc_runipd"}, lock_timeout=0.0
            )


# --------------------------------------------------------------------------------------
# V-03: Idempotent crash importer import_turns_for_run
# --------------------------------------------------------------------------------------


def test_import_turns_for_run_crash_idempotency_dry_run_and_main_routing(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path / "repo")
    id6 = "22nan-non22"
    _seed_artifact(repo, id6, artifact_type="ipd", status="approved")

    run_id = "run-20261229T150000Z-301"
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    # Attempt 1 ended; Attempt 2 crashed mid-turn after a non-step text event;
    # Attempt 3 crashed immediately with no timestamps >= started_at.
    _write_jsonl(
        run_dir / "sessions" / f"01-{id6}-attempt-1.jsonl",
        [
            {
                "type": "text",
                "timestamp": "2026-12-29T15:00:02Z",
                "part": {"text": "AW-ITEM: E-01\nDone."},
            },
            {
                "type": "step_finish",
                "timestamp": "2026-12-29T15:00:10Z",
                "part": {"tokens": {"input": 100, "output": 20}, "cost": 0.001},
            },
        ],
    )
    _write_jsonl(
        run_dir / "sessions" / f"01-{id6}-attempt-2.jsonl",
        [
            {"type": "step_start", "timestamp": "2026-12-29T15:01:02Z"},
            {
                "type": "text",
                "timestamp": "2026-12-29T15:01:15Z",
                "part": {"text": "halfway through before crash"},
            },
        ],
    )
    _write_jsonl(run_dir / "sessions" / f"01-{id6}-attempt-3.jsonl", [])

    state = {
        "run_id": run_id,
        "driver": {"id": "oc_runipd"},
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
                        "started_at": "2026-12-29T15:00:00Z",
                        "ended_at": "2026-12-29T15:00:10Z",
                        "exit_code": 0,
                        "disposition": "failed-safely",
                    },
                    {"number": 2, "started_at": "2026-12-29T15:01:00Z"},
                    {"number": 3, "started_at": "2026-12-29T15:02:00Z"},
                ],
            }
        ],
    }
    (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")

    # Dry run performs zero writes and returns the planned report.
    head_before = _git(repo, "rev-parse", "HEAD").stdout.strip()
    dry_report = rec.import_turns_for_run(repo, run_dir, dry_run=True)
    assert dry_report.dry_run is True
    assert dry_report.imported == 3
    assert dry_report.skipped_existing == 0
    assert dry_report.skipped_adhoc == 0
    assert len(dry_report.targets) == 3
    assert _git(repo, "rev-parse", "HEAD").stdout.strip() == head_before
    assert _turn_events_from_log(repo, id6) == []

    # Real import writes all three turns once onto main.
    report1 = rec.import_turns_for_run(repo, run_dir)
    assert report1.dry_run is False
    assert report1.imported == 3
    assert report1.skipped_existing == 0
    turns = _turn_events_from_log(repo, id6)
    assert len(turns) == 3
    by_att = {t["attempt"]: t for t in turns}
    assert by_att[1]["outcome"] == "failed"
    assert by_att[1]["actor"] == {"tool": "aw_runs_import_turns"}
    assert "model" not in by_att[1]["actor"]
    assert by_att[2]["outcome"] == "interrupted"
    assert by_att[2]["ended_at"] == "2026-12-29T15:01:15Z"
    assert by_att[2]["wall_seconds"] == 15.0
    assert by_att[3]["outcome"] == "interrupted"
    assert "ended_at" not in by_att[3]
    assert "wall_seconds" not in by_att[3]

    # Repeat import is strictly idempotent (zero new turns or commits).
    head_after_1 = _git(repo, "rev-parse", "HEAD").stdout.strip()
    report2 = rec.import_turns_for_run(repo, run_dir)
    assert report2.imported == 0
    assert report2.skipped_existing == 3
    assert _git(repo, "rev-parse", "HEAD").stdout.strip() == head_after_1


def test_import_turns_for_run_preserves_dispatch_order_across_zero_step_turns(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path / "repo")
    id6 = "28waw-wow28"
    _seed_artifact(repo, id6, artifact_type="ipd", status="approved")

    run_id = "run-20261229T162000Z-305"
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    # Dispatch 1: 0-step set-correction-1; Dispatch 2: 1-step set-correction-2.
    _write_jsonl(
        run_dir / "sessions" / f"01-{id6}-attempt-1-set-correction-1.jsonl", []
    )
    _write_jsonl(
        run_dir / "sessions" / f"01-{id6}-attempt-1-set-correction-2.jsonl",
        [
            {
                "type": "step_finish",
                "timestamp": "2026-12-29T16:21:10Z",
                "part": {"tokens": {"input": 80, "output": 20}},
            }
        ],
    )
    state = {
        "run_id": run_id,
        "driver": {"id": "oc_runipd"},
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
                        "started_at": "2026-12-29T16:20:00Z",
                        "turn_dispatches": [
                            {
                                "dispatch_ordinal": 1,
                                "item_position": 1,
                                "attempt": 1,
                                "turn_role": "correction",
                                "turn_index": 1,
                                "log_suffix": "set-correction-1",
                                "log_path": f"sessions/01-{id6}-attempt-1-set-correction-1.jsonl",
                                "started_at": "2026-12-29T16:20:00Z",
                            },
                            {
                                "dispatch_ordinal": 2,
                                "item_position": 1,
                                "attempt": 1,
                                "turn_role": "correction",
                                "turn_index": 2,
                                "log_suffix": "set-correction-2",
                                "log_path": f"sessions/01-{id6}-attempt-1-set-correction-2.jsonl",
                                "started_at": "2026-12-29T16:21:00Z",
                            },
                        ],
                    }
                ],
            }
        ],
    }
    (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")
    report = rec.import_turns_for_run(repo, run_dir)
    assert report.imported == 2
    turns = _turn_events_from_log(repo, id6)
    assert [(t["turn_role"], t["turn_index"], t["step_count"]) for t in turns] == [
        ("correction", 1, 0),
        ("correction", 2, 1),
    ]


def test_import_turns_for_run_active_lane_and_parked_branch_temp_worktree(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path / "repo")
    lane_id6 = "23pap-pop23"
    park_id6 = "24rar-ror24"
    _seed_artifact(repo, lane_id6, artifact_type="ipd", status="approved")
    _seed_artifact(repo, park_id6, artifact_type="ipd", status="to-review")
    run_id = "run-20261229T153000Z-302"

    # 1. Active adoptable lane with attempt 1 already committed and attempt 2 cut off.
    active_lane = tmp_path / "wt-active"
    _git(repo, "worktree", "add", "-b", f"aw/lane/{lane_id6}", str(active_lane), "main")
    ev_existing = _sample_turn_event(
        run_id=run_id, item_position=1, attempt=1, turn_role="execute", turn_index=1
    )
    assert (
        rec.record_turn_on_lane(
            active_lane, lane_id6, ev_existing, {"tool": "oc_runipd"}
        ).recorded
        is True
    )

    # 2. Shared review-sweep lane with parked branch aw/parked/<run_id>/<park_id6>.
    sweep_wt = tmp_path / "wt-sweep"
    _git(repo, "worktree", "add", "-b", "aw/lane/review-sweep", str(sweep_wt), "main")
    base_tip = _git(sweep_wt, "rev-parse", "HEAD").stdout.strip()
    parked_branch = f"aw/parked/{run_id}/{park_id6}"
    ev_p1 = _sample_turn_event(
        run_id=run_id, item_position=2, attempt=1, turn_role="review-step", turn_index=1
    )
    assert (
        rec.record_turn_on_lane(
            sweep_wt, park_id6, ev_p1, {"tool": "oc_runipd"}
        ).recorded
        is True
    )
    _git(sweep_wt, "branch", "-f", parked_branch, "HEAD")
    _git(sweep_wt, "reset", "--hard", base_tip)
    # Put an unrelated untracked sentinel in sweep_wt to confirm import NEVER touches sweep_wt.
    (sweep_wt / "sweep_sentinel.txt").write_text("untouched\n", encoding="utf-8")

    run_dir = repo / ".aw" / "records" / "runs" / run_id
    _write_jsonl(
        run_dir / "sessions" / f"01-{lane_id6}-attempt-1.jsonl",
        [
            {
                "type": "step_finish",
                "timestamp": "2026-12-29T15:30:05Z",
                "part": {"tokens": {"input": 10, "output": 5}},
            }
        ],
    )
    _write_jsonl(
        run_dir / "sessions" / f"01-{lane_id6}-attempt-2.jsonl",
        [
            {
                "type": "step_finish",
                "timestamp": "2026-12-29T15:31:05Z",
                "part": {"tokens": {"input": 20, "output": 10}},
            }
        ],
    )
    _write_jsonl(
        run_dir
        / "sessions"
        / f"02-{park_id6}-attempt-1-review-step-01-structure.jsonl",
        [
            {
                "type": "step_finish",
                "timestamp": "2026-12-29T15:32:05Z",
                "part": {"tokens": {"input": 30, "output": 15}},
            }
        ],
    )
    _write_jsonl(
        run_dir / "sessions" / f"02-{park_id6}-attempt-1-review-step-02-gaps.jsonl",
        [
            {
                "type": "step_finish",
                "timestamp": "2026-12-29T15:33:05Z",
                "part": {"tokens": {"input": 40, "output": 20}},
            }
        ],
    )

    state = {
        "run_id": run_id,
        "driver": {"id": "oc_runipd"},
        "repo": str(repo),
        "queue": [
            {
                "position": 1,
                "id6": lane_id6,
                "artifact_type": "ipd",
                "action": "execute",
                "status": "running",
                "attempts": [
                    {
                        "number": 1,
                        "started_at": "2026-12-29T15:30:00Z",
                        "ended_at": "2026-12-29T15:30:10Z",
                        "exit_code": 1,
                        "worktree": str(active_lane),
                        "worktree_branch": f"aw/lane/{lane_id6}",
                    },
                    {
                        "number": 2,
                        "started_at": "2026-12-29T15:31:00Z",
                        "worktree": str(active_lane),
                        "worktree_branch": f"aw/lane/{lane_id6}",
                    },
                ],
            },
            {
                "position": 2,
                "id6": park_id6,
                "artifact_type": "ipd",
                "action": "review",
                "status": "running",
                "review_parked_off_sweep_lane": parked_branch,
                "preserved_branch": parked_branch,
                "preserved_worktree": str(sweep_wt),
                "attempts": [
                    {"number": 1, "started_at": "2026-12-29T15:32:00Z"},
                ],
            },
        ],
    }
    (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")

    wt_paths_before = [
        ln
        for ln in _git(repo, "worktree", "list", "--porcelain").stdout.splitlines()
        if ln.startswith("worktree ")
    ]
    report = rec.import_turns_for_run(repo, run_dir)
    assert report.imported == 2
    assert report.skipped_existing == 2
    targets_by_id = {t["id6"]: t for t in report.targets}
    assert targets_by_id[lane_id6]["target"] == "lane"
    assert targets_by_id[park_id6]["target"] == "parked"
    assert targets_by_id[park_id6]["branch"] == parked_branch

    # Lane has both turns, main still has zero (single copy!).
    assert len(_turn_events_from_log(active_lane, lane_id6)) == 2
    assert len(_turn_events_from_log(repo, lane_id6)) == 0

    # Parked branch has both review-step turns; sweep_wt and main untouched; temp worktree removed!
    assert len(_turn_events_from_log(repo, park_id6, git_ref=parked_branch)) == 2
    assert len(_turn_events_from_log(repo, park_id6)) == 0
    assert _git(sweep_wt, "rev-parse", "HEAD").stdout.strip() == base_tip
    assert (sweep_wt / "sweep_sentinel.txt").read_text(
        encoding="utf-8"
    ) == "untouched\n"
    wt_paths_after = [
        ln
        for ln in _git(repo, "worktree", "list", "--porcelain").stdout.splitlines()
        if ln.startswith("worktree ")
    ]
    assert wt_paths_after == wt_paths_before

    # Repeat run is idempotent across both active lane and parked branch.
    report_repeat = rec.import_turns_for_run(repo, run_dir)
    assert report_repeat.imported == 0
    assert report_repeat.skipped_existing == 4


def test_import_turns_for_run_live_lock_unprobeable_and_adhoc_skip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path / "repo")
    id6 = "25sas-sos25"
    _seed_artifact(repo, id6, artifact_type="ipd", status="approved")

    run_id = "run-20261229T160000Z-303"
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    _write_jsonl(
        run_dir / "sessions" / f"01-{id6}-attempt-1.jsonl",
        [
            {
                "type": "step_finish",
                "timestamp": "2026-12-29T16:00:05Z",
                "part": {"tokens": {"input": 50, "output": 10}},
            }
        ],
    )
    (run_dir / "state.json").write_text(
        json.dumps(
            {
                "run_id": run_id,
                "driver": {"id": "oc_runipd"},
                "queue": [
                    {
                        "position": 1,
                        "id6": id6,
                        "artifact_type": "ipd",
                        "action": "execute",
                        "attempts": [
                            {"number": 1, "started_at": "2026-12-29T16:00:00Z"}
                        ],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    # 1. Held driver.lock (probe_free -> False) refuses fail-closed.
    lock_path = run_dir / "driver.lock"
    with platform_lock.held(lock_path):
        with pytest.raises(rec.LiveRunImportRefusedError) as exc_held:
            rec.import_turns_for_run(repo, run_dir)
        assert exc_held.value.probe_result is False
        assert _turn_events_from_log(repo, id6) == []

        # skip_live_check=True (used by aw <host> run resume holding its own lock) succeeds.
        resumed = rec.import_turns_for_run(repo, run_dir, skip_live_check=True)
        assert resumed.imported == 1

    # 2. Unprobeable driver.lock (probe_free -> None) refuses fail-closed.
    monkeypatch.setattr(platform_lock, "probe_free", lambda _p: None)
    with pytest.raises(rec.LiveRunImportRefusedError) as exc_none:
        rec.import_turns_for_run(repo, run_dir)
    assert exc_none.value.probe_result is None
    monkeypatch.undo()

    # 3. adhoc-prompt run skips cleanly with zero writes and skipped_reason == "adhoc-prompt".
    adhoc_dir = repo / ".aw" / "records" / "runs" / "run-20261229T161000Z-304"
    adhoc_dir.mkdir(parents=True, exist_ok=True)
    (adhoc_dir / "state.json").write_text(
        json.dumps(
            {
                "run_id": "run-20261229T161000Z-304",
                "run_kind": "adhoc-prompt",
                "driver": {"id": "oc_runipd"},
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
    adhoc_report = rec.import_turns_for_run(repo, adhoc_dir)
    assert adhoc_report.imported == 0
    assert adhoc_report.skipped_adhoc >= 1
    assert adhoc_report.skipped_reason == "adhoc-prompt"
    assert adhoc_report.targets == []
