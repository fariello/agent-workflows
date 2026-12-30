"""Behavioral tests for runner_shared and host driver op: turn wiring (41ziz-tup75 E-02..E-05 / V-02..V-05).

Covers specification ``11dih-koc76`` (G1, G3, R-01, R-02, R-03, AC-01, AC-02) across all four
registered hosts (``oc``, ``agy``, ``kiro``, ``codex``) strictly via observable behavior:

1. Live runner ``log_suffix`` registry enforcement (every runner suffix maps cleanly; an
   unregistered ``log_suffix`` raises ``ValueError`` through both ``record_turn_dispatch`` and
   ``_dispatch_followup_turn``).
2. Dispatch-order ``turn_index`` preservation across 0-step turns, unsuffixed
   ``turn_correction_packet`` retries, and ``run_review_sequence`` Prompt 1
   ``review-step-01-<p1_lbl>`` pairs matching ``run_index._extract_turn_steps``.
3. Single-copy lane routing across all four hosts with ``actor.tool == host_labels.id``
   (never doubled ``_runipd_runipd``) and ``actor.model`` absent.
4. Adoptable unmerged lanes (``try_adopt_fix_it_lane`` and ``resolve_prior_lane`` answer-resume)
   keep turns on the adoptable lane and deliver them to ``main`` once via integration.
5. All three parked review-sweep sites (``awaiting-human``, ``questions-malformed``, and
   ``park_refused_review_off_sweep_lane``) commit ``op: turn`` before creating
   ``aw/parked/<run_id>/<id6>`` and resetting the sweep lane, plus ``run_nogo_answer_clearing``
   with ``nogo-answer-reask``.
6. Production turns target ``item["id6"]`` (the spec/backlog ``id6``) and ``adhoc-prompt`` runs
   emit zero ``op: turn`` events.
7. Terminal unmerged, displaced (flushed BEFORE ``allocate_isolation_worktree`` cuts a fresh
   lane, without double-acquiring ``integration_lock``), and abandoned attempts route to ``main``.
8. ``_execute_validate_item`` (both ``MATCHES / GO`` and corrective-IPD / failure paths) and
   ``handle_audit_command`` (both verdict and no-verdict paths with pre-launch
   ``turn_dispatches``) commit ``audit`` ``op: turn`` events to ``main`` without mutating the
   validate lane and pass ``meta_log_append_gate``.
9. ``aw <host> run resume`` across ``oc``, ``agy``, ``kiro``, and ``codex`` runs
   ``turn_recording.import_turns_for_run(..., actor_tool=<HOST_LABELS>.id, skip_live_check=True)``
   idempotently inside ``locked_run(run_dir)`` before ``run_queue`` while preserving
   ``HostQueueBinding.driver_label``, and Kiro's internal ``fresh-session`` stale-session retry
   records and emits both turns.
"""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
from typing import Any
from unittest import mock

import pytest

from agent_workflows import (
    artifact_meta as meta,
    run_index,
    runner_shared,
    turn_recording,
    turn_telemetry,
)
from agent_workflows.hooks import meta_log_append_gate
from agent_workflows.runners import (
    agy as agy_runner,
    codex as codex_runner,
    kiro as kiro_runner,
    oc as oc_runner,
)
from tests.record_builder import RecordBuilder

# Apply per-test @pytest.mark.core to fast invariants; keep multi-worktree integration tests in thorough tier.


# --------------------------------------------------------------------------------------
# Shared git repo, artifact log, and session fixture helpers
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
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n", encoding="utf-8"
    )
    _git(repo, "add", ".gitignore", ".aw/config/project.json")
    _git(repo, "commit", "-q", "-m", "initial commit")
    return repo


def _add_plan(
    repo: Path,
    id6: str,
    *,
    setid: str = "demo",
    order: int = 1,
    slug: str = "sample",
    status: str = "approved",
    scope_paths: str = "src/work.txt",
    executed: bool = False,
) -> Path:
    plan_path = Path(
        RecordBuilder(repo).plan(
            id6=id6,
            title=f"Plan {id6}",
            slug=slug,
            when="2026-12-29",
            plan_role="child",
            set=setid,
            order=order,
            status="executed" if executed else status,
            approval=(
                "2026-12-29, recorded via aw ipd set: status set to approved"
                if status == "approved" or executed
                else None
            ),
            readiness="go" if status in ("approved", "reviewed") or executed else None,
            scope_paths=scope_paths,
            item_dependencies="none",
            priority="medium",
            work_kind="feature",
            author="test",
            highest_e_allocated="01",
            body=(
                "## Goal\nDeliver sample feature.\n\n"
                "## Detailed Implementation Checklist (TODO)\n"
                "- [x] E-01 Implement feature.\n"
                "  - Depends on: none\n"
                "  - Expected outcome: feature implemented.\n"
                "  - Execution state: performed\n\n"
                "## Project conventions discovered (Step 0)\n- demo.\n\n"
                "## Findings\ndemo.\n\n"
                "## Proposed changes (ordered, validatable)\n1. src/work.txt.\n\n"
                "## Deferred / out of scope (with reason)\nnone.\n\n"
                "## Scope check\n- Over-scope: none.\n- Under-scope: none.\n\n"
                "## Required tests / validation\npytest.\n\n"
                "## Spec / documentation sync\nN/A.\n\n"
                "## Open questions\nNone.\n\n"
                "## Validation and cross-check (verify before reporting done)\n"
                "- [x] V-01 validates E-01\n"
                "  - Required evidence: pytest output.\n"
                "  - Observed evidence: 1 passed.\n"
                "  - Result: pass\n\n"
                "## Approval and execution gate\n- Size assessment: standard\n"
            ),
        )
    )
    if executed and "/pending/" in str(plan_path).replace("\\", "/"):
        exec_dir = repo / ".aw" / "records" / "plans" / "executed"
        exec_dir.mkdir(parents=True, exist_ok=True)
        dest = exec_dir / plan_path.name
        plan_path.rename(dest)
        plan_path = dest
    _git(repo, "add", ".aw/records")
    _git(repo, "commit", "-q", "-m", f"seed plan {id6}")
    return plan_path


def _add_spec(repo: Path, id6: str, *, setid: str = "specdemo") -> Path:
    spec_path = Path(
        RecordBuilder(repo).spec(
            id6=id6,
            title=f"Spec {id6}",
            slug="sample-spec",
            when="2026-12-29",
            set=setid,
            order=1,
            status="approved",
            author="test",
            body="## Scope\nSample spec.\n\n## Requirements\n- R-01 Do work.\n",
        )
    )
    _git(repo, "add", ".aw/records")
    _git(repo, "commit", "-q", "-m", f"seed spec {id6}")
    return spec_path


def _write_oc_session_log(
    log_path: Path,
    *,
    item_marker: str | None = "E-01",
    tokens_in: int = 120,
    tokens_out: int = 40,
    cost: float = 0.0025,
    start_ms: int = 1767085800000,
    end_ms: int = 1767085805000,
    trailing_lines: list[str] | None = None,
) -> Path:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[dict[str, Any]] = []
    if item_marker:
        text_body = f"AW-ITEM: {item_marker}\nWorking on {item_marker}."
        if trailing_lines:
            text_body += "\n" + "\n".join(trailing_lines)
        lines.append(
            {
                "type": "text",
                "timestamp": start_ms,
                "part": {"type": "text", "text": text_body},
            }
        )
    elif trailing_lines:
        lines.append(
            {
                "type": "text",
                "timestamp": start_ms,
                "part": {"type": "text", "text": "\n".join(trailing_lines)},
            }
        )
    lines.append(
        {
            "type": "step_finish",
            "timestamp": end_ms,
            "part": {
                "type": "step-finish",
                "cost": cost,
                "tokens": {
                    "input": tokens_in,
                    "output": tokens_out,
                    "cache": {"read": 10, "write": 0},
                    "reasoning": 0,
                },
                "time": {"start": start_ms, "end": end_ms},
            },
        }
    )
    log_path.write_text(
        "\n".join(json.dumps(obj) for obj in lines) + "\n", encoding="utf-8"
    )
    return log_path


def _read_turn_events(
    repo_or_wt: Path, id6: str, *, git_ref: str | None = None
) -> list[dict[str, Any]]:
    ctx = meta.legacy_context(repo_or_wt)
    with meta.ephemeral_if_uninitialized():
        if git_ref is None:
            hist = meta.history(id6, project_context=ctx)
        else:
            res = meta.read_at(id6, git_ref, project_context=ctx)
            if res.kind != "ok":
                res = meta._read_log_state_at(id6, git_ref, project_context=ctx)
            hist = list(res.history) if res.kind == "ok" else []
    return [ev for ev in hist if ev.get("op") == "turn"]


def _make_run_dir(repo: Path, run_id: str) -> Path:
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    for sub in ("outcomes", "prompts", "sessions"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)
    return run_dir


def _make_state(
    repo: Path,
    run_id: str,
    item: dict[str, Any],
    *,
    labels: runner_shared.HostLabels,
    options: dict[str, Any] | None = None,
) -> dict[str, Any]:
    opts: dict[str, Any] = {
        "self_finalize": True,
        "isolate_worktree": True,
        "validate": False,
        "retry_budget": 0,
        "review_mode": "single",
    }
    if options:
        opts.update(options)
    return {
        "schema_version": 1,
        "run_id": run_id,
        "repo": str(repo),
        "created_at": "2026-12-29T10:00:00Z",
        "driver": {"id": labels.id, "command": labels.command},
        "queue": [item],
        "options": opts,
    }


def _check_meta_log_append_gate_for_last_commit(repo: Path, id6: str) -> None:
    """Replay the newest commit's meta/<id6>.jsonl append through meta_log_append_gate."""
    log_rel = f".aw/records/meta/{id6}.jsonl"
    parent_bytes = _git(repo, "show", f"HEAD~1:{log_rel}").stdout
    head_bytes = _git(repo, "show", f"HEAD:{log_rel}").stdout
    assert head_bytes.startswith(parent_bytes)
    new_lines = [
        line for line in head_bytes[len(parent_bytes) :].splitlines() if line.strip()
    ]
    assert new_lines, "expected appended op: turn line in HEAD commit"
    new_events = [json.loads(line) for line in new_lines]
    # Verify terminal-log gate accepts the appended op: turn event(s) with no refusal.
    refusal = meta_log_append_gate._terminal_append_refusal(
        log_rel, "executed", new_events, record_type="ipd"
    )
    assert refusal is None, f"meta_log_append_gate refused valid op: turn: {refusal}"


# --------------------------------------------------------------------------------------
# 1. Live runner log_suffix registry enforcement (E-05a / V-05)
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_runner_log_suffix_registry_and_unregistered_rejection(tmp_path: Path) -> None:
    run_dir = tmp_path / "run-suffixes"
    run_dir.mkdir(parents=True, exist_ok=True)
    attempt: dict[str, Any] = {"number": 1}
    item: dict[str, Any] = {
        "position": 1,
        "id6": "41ziz-tup75",
        "action": "execute",
        "attempts": [attempt],
    }
    state: dict[str, Any] = {"run_id": "run-suffixes", "queue": [item]}
    (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")

    expected_cases = [
        ("", None, "execute", "execute"),
        ("verify", "verify", "execute", "verify"),
        ("audit", None, "audit", "audit"),
        ("fresh-session", None, "review", "review"),
        ("inject-1", None, "execute", "execute"),
        ("review-step-01-p-t", None, "review", "review-step"),
        ("review-step-02-r1-r2-reask", None, "review", "review-step"),
        ("review-orchestrator-correction-1", None, "review", "correction"),
        ("set-correction-1", None, "plan", "correction"),
        ("conformance-correction-1", None, "plan", "correction"),
        ("questions-reask", None, "execute", "questions-reask"),
        ("nogo-answer-reask", None, "review", "nogo-answer-reask"),
        ("defect-reask", None, "execute", "defect-reask"),
        ("gate-answer", None, "execute", "gate-answer"),
        ("merge-conflict", None, "execute", "merge-conflict"),
        ("combined-red", None, "execute", "combined-red"),
        ("carrier-verification", None, "execute", "carrier-verification"),
        ("spec-anchor", None, "execute", "spec-anchor"),
        ("hook-refusal", None, "execute", "hook-refusal"),
        ("", None, "validate", "audit"),
        ("", None, "plan", "produce"),
        ("", None, "graduate", "produce"),
    ]
    for suffix, vpre, action, expected_role in expected_cases:
        item["action"] = action
        rec = runner_shared.record_turn_dispatch(
            run_dir=run_dir,
            state=state,
            item=item,
            attempt=attempt,
            attempt_no=1,
            log_suffix=suffix,
            vpre=vpre,
            strict_suffix=True,
        )
        assert rec["turn_role"] == expected_role
        assert rec["turn_role"] in turn_telemetry.TURN_ROLES

    # Unregistered log_suffix fails closed with ValueError in both record_turn_dispatch
    # and _dispatch_followup_turn.
    for bad_suffix in ("unregistered-turn-kind", "inject-0", "review-step-01-"):
        with pytest.raises(ValueError, match="unregistered turn log_suffix"):
            runner_shared.record_turn_dispatch(
                run_dir=run_dir,
                state=state,
                item=item,
                attempt=attempt,
                attempt_no=1,
                log_suffix=bad_suffix,
                strict_suffix=True,
            )

        req = runner_shared.FollowupTurnRequest(
            state=state,
            run_dir=run_dir,
            item=item,
            plan_path=tmp_path / "plan.ipd.md",
            prompt_path=tmp_path / "prompt.md",
            attempt_no=1,
            session_id="sess-1",
            work_dir=None,
            log_suffix=bad_suffix,
            label_suffix=bad_suffix,
        )
        with pytest.raises(ValueError, match="unregistered turn log_suffix"):
            runner_shared._dispatch_followup_turn(
                req,
                spawn_followup=lambda _r: (0, "sess-1", tmp_path / "x.jsonl", []),
                host_labels=runner_shared.OC_HOST_LABELS,
            )


# --------------------------------------------------------------------------------------
# 2. turn_dispatches parity across 0-step, turn_correction_packet, and Prompt 1 (E-05b / V-02)
# --------------------------------------------------------------------------------------


def test_turn_dispatches_preserves_turn_index_across_zero_step_correction_and_prompt1(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path / "repo-idx")
    id6 = "idx001"
    _add_plan(repo, id6, setid="idxset")
    run_id = "run-20261229T100000Z-101"
    run_dir = _make_run_dir(repo, run_id)

    # Attempt 1: 0-step initial execute turn + 1-step inject-1 turn; ends with turn_correction.
    att1: dict[str, Any] = {
        "number": 1,
        "started_at": "2026-12-29T10:00:00Z",
        "turn_correction": {
            "attempt": 1,
            "of": 2,
            "failed_predicates": ["tests_pass"],
        },
    }
    # Attempt 2: unsuffixed turn_correction_packet retry -> maps to turn_role="correction".
    att2: dict[str, Any] = {"number": 2, "started_at": "2026-12-29T10:05:00Z"}
    item: dict[str, Any] = {
        "position": 1,
        "id6": id6,
        "setid": "idxset",
        "action": "execute",
        "attempts": [att1, att2],
    }
    state = _make_state(repo, run_id, item, labels=runner_shared.OC_HOST_LABELS)
    (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")

    # 0-step main turn log
    log_att1_0 = runner_shared.attempt_log_path(run_dir, item, 1, suffix="")
    log_att1_0.write_text("", encoding="utf-8")
    d1 = runner_shared.record_turn_dispatch(
        run_dir=run_dir,
        state=state,
        item=item,
        attempt=att1,
        attempt_no=1,
        log_suffix="",
        log_path=log_att1_0,
    )
    runner_shared.finalize_turn_dispatch(d1, outcome="interrupted")

    # 1-step inject-1 turn log
    log_att1_inj = runner_shared.attempt_log_path(run_dir, item, 1, suffix="inject-1")
    _write_oc_session_log(log_att1_inj, item_marker="E-01")
    d2 = runner_shared.record_turn_dispatch(
        run_dir=run_dir,
        state=state,
        item=item,
        attempt=att1,
        attempt_no=1,
        log_suffix="inject-1",
        log_path=log_att1_inj,
    )
    runner_shared.finalize_turn_dispatch(d2, outcome="succeeded")

    assert d1["turn_role"] == "execute" and d1["turn_index"] == 1
    assert d2["turn_role"] == "execute" and d2["turn_index"] == 2

    # Attempt 2 unsuffixed retry must classify as "correction", turn_index=1.
    log_att2 = runner_shared.attempt_log_path(run_dir, item, 2, suffix="")
    _write_oc_session_log(log_att2, item_marker="V-01")
    d3 = runner_shared.record_turn_dispatch(
        run_dir=run_dir,
        state=state,
        item=item,
        attempt=att2,
        attempt_no=2,
        log_suffix="",
        log_path=log_att2,
    )
    runner_shared.finalize_turn_dispatch(d3, outcome="succeeded")
    assert d3["turn_role"] == "correction" and d3["turn_index"] == 1
    (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")

    # Verify run_index._extract_turn_steps agrees on BOTH the 0-step inject-1 turn_index=2
    # AND Attempt 2's turn_role="correction" turn_index=1.
    privacy_ctx = run_index.build_privacy_context(repo, run_dir.parent)
    step_rows = run_index._extract_turn_steps(
        run_dir, run_id, state, repo, run_dir.parent, privacy_ctx=privacy_ctx
    )
    att1_steps = [r for r in step_rows if r["attempt_no"] == 1]
    att2_steps = [r for r in step_rows if r["attempt_no"] == 2]
    assert att1_steps and all(
        r["turn_role"] == "execute" and r["turn_index"] == 2 for r in att1_steps
    )
    assert att2_steps and all(
        r["turn_role"] == "correction" and r["turn_index"] == 1 for r in att2_steps
    )

    # Prompt 1 review-step-01-<p1_lbl> pair deduplication and parity with run_index.
    rev_id6 = "rev001"
    rev_plan = _add_plan(repo, rev_id6, setid="revset", status="to-review")
    rev_run_id = "run-20261229T101000Z-102"
    rev_run_dir = _make_run_dir(repo, rev_run_id)
    rev_att: dict[str, Any] = {"number": 1, "started_at": "2026-12-29T10:10:00Z"}
    rev_item: dict[str, Any] = {
        "position": 1,
        "id6": rev_id6,
        "setid": "revset",
        "action": "review",
        "configured_file": str(rev_plan.relative_to(repo)),
        "attempts": [rev_att],
    }
    rev_state = _make_state(
        repo,
        rev_run_id,
        rev_item,
        labels=runner_shared.OC_HOST_LABELS,
        options={"review_mode": "steps", "isolate_worktree": False},
    )
    (rev_run_dir / "state.json").write_text(json.dumps(rev_state), encoding="utf-8")

    # Simulate run_review_sequence Prompt 1 + Prompt 2: Prompt 1 copies attempt-1.jsonl to
    # attempt-1-review-step-01-p-t.jsonl and records log_suffix="review-step-01-p-t".
    raw_p1_log = runner_shared.attempt_log_path(rev_run_dir, rev_item, 1, suffix="")
    _write_oc_session_log(
        raw_p1_log, item_marker=None, trailing_lines=["AW-TIER: standard"]
    )
    p1_step_log = runner_shared.attempt_log_path(
        rev_run_dir, rev_item, 1, suffix="review-step-01-p-t"
    )
    p1_step_log.write_bytes(raw_p1_log.read_bytes())

    p1_disp = runner_shared.record_turn_dispatch(
        run_dir=rev_run_dir,
        state=rev_state,
        item=rev_item,
        attempt=rev_att,
        attempt_no=1,
        log_suffix="review-step-01-p-t",
        log_path=p1_step_log,
    )
    runner_shared.finalize_turn_dispatch(p1_disp, outcome="succeeded")

    p2_log = runner_shared.attempt_log_path(
        rev_run_dir, rev_item, 1, suffix="review-step-02-r1-r2"
    )
    _write_oc_session_log(p2_log, item_marker=None, trailing_lines=["AW-REVIEW: DONE"])
    p2_disp = runner_shared.record_turn_dispatch(
        run_dir=rev_run_dir,
        state=rev_state,
        item=rev_item,
        attempt=rev_att,
        attempt_no=1,
        log_suffix="review-step-02-r1-r2",
        log_path=p2_log,
    )
    runner_shared.finalize_turn_dispatch(p2_disp, outcome="succeeded")
    (rev_run_dir / "state.json").write_text(json.dumps(rev_state), encoding="utf-8")

    assert p1_disp["turn_role"] == "review-step" and p1_disp["turn_index"] == 1
    assert p2_disp["turn_role"] == "review-step" and p2_disp["turn_index"] == 2

    runner_shared._emit_attempt_turns(
        repo=repo,
        run_dir=rev_run_dir,
        state=rev_state,
        item=rev_item,
        attempt=rev_att,
        attempt_no=1,
        actor_tool=runner_shared.OC_HOST_LABELS.id,
        target="main",
    )
    rev_turns = _read_turn_events(repo, rev_id6)
    assert len(rev_turns) == 2
    assert [(t["turn_role"], t["turn_index"]) for t in rev_turns] == [
        ("review-step", 1),
        ("review-step", 2),
    ]
    rev_steps = run_index._extract_turn_steps(
        rev_run_dir,
        rev_run_id,
        rev_state,
        repo,
        rev_run_dir.parent,
        privacy_ctx=run_index.build_privacy_context(repo, rev_run_dir.parent),
    )
    assert sorted({(r["turn_role"], r["turn_index"]) for r in rev_steps}) == [
        ("review-step", 1),
        ("review-step", 2),
    ]


# --------------------------------------------------------------------------------------
# 3. Single-copy lane routing across all 4 hosts + actor.tool invariants (E-05c / V-02)
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "host_key,labels,expected_tool",
    [
        ("oc", runner_shared.OC_HOST_LABELS, "oc_runipd"),
        ("agy", runner_shared.AGY_HOST_LABELS, "agy_runipd"),
        ("kiro", runner_shared.KIRO_HOST_LABELS, "kiro_runipd"),
        ("codex", runner_shared.CODEX_HOST_LABELS, "codex_runipd"),
    ],
)
def test_lane_routing_across_all_four_hosts_and_actor_tool_invariants(
    tmp_path: Path,
    host_key: str,
    labels: runner_shared.HostLabels,
    expected_tool: str,
) -> None:
    repo = _init_repo(tmp_path / f"repo-{host_key}")
    id6 = f"{host_key[:2]}0001"
    plan_path = _add_plan(repo, id6, setid="hset", scope_paths="src/work.txt")
    run_id = f"run-20261229T110000Z-{host_key}"
    run_dir = _make_run_dir(repo, run_id)

    item: dict[str, Any] = {
        "position": 1,
        "id6": id6,
        "setid": "hset",
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan_path.relative_to(repo)),
        "attempts": [],
    }
    state = _make_state(repo, run_id, item, labels=labels)
    if host_key == "kiro":
        state["host_capabilities"] = {
            "host": "kiro",
            "descriptor": {
                "supports_kiro_v3_contract": True,
                "supports_fresh_verifier_session": True,
            },
        }
    (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")

    def _spawn_exec(
        _st: dict[str, Any],
        rd: Path,
        it: dict[str, Any],
        _prompt: Path,
        work_dir: Path | str | None,
        _tracker: Any,
        _plan: Path,
        attempt_no: int,
        _sid: str | None,
        _cont: bool,
    ) -> tuple[int, str | None, Path, list[str]]:
        assert work_dir is not None
        wt = Path(work_dir)
        (wt / "src").mkdir(parents=True, exist_ok=True)
        (wt / "src" / "work.txt").write_text(f"done by {host_key}\n", encoding="utf-8")
        _git(wt, "add", "src/work.txt")
        _git(wt, "commit", "-q", "-m", f"implement {id6}")

        # Write outcome into the lane submission dir.
        out_path = (
            wt
            / ".aw"
            / "state"
            / "lane-submissions"
            / run_id
            / f"01-{id6}"
            / f"attempt-{attempt_no}"
            / "outcomes"
            / f"01-{id6}.json"
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "run_id": run_id,
                    "position": 1,
                    "id6": id6,
                    "setid": "hset",
                    "disposition": "executed",
                    "summary": "done",
                    "defect_report": {"state": "none-found", "findings": []},
                    "pushed": False,
                }
            ),
            encoding="utf-8",
        )
        log_p = runner_shared.attempt_log_path(rd, it, attempt_no)
        _write_oc_session_log(log_p, item_marker="E-01")
        return 0, f"sess-{host_key}-1", log_p, [host_key]

    def _spawn_ver(*_a: Any, **_kw: Any) -> tuple[int, str | None, Path, list[str]]:
        raise AssertionError("verifier should not run with validate=False")

    binding = runner_shared.HostQueueBinding(
        host_labels=labels,
        host_key=host_key,
        driver_label=host_key,
        runner_label=host_key,
        spawn_executor=_spawn_exec,
        spawn_verifier=_spawn_ver,
        spawn_followup=lambda _req: (0, None, run_dir / "sessions" / "noop.jsonl", []),
    )

    def _fake_integrate(
        repo_p: Path, handle: Any, _id6: str, _val_runner: Any, **_kw: Any
    ) -> tuple[bool, str, str]:
        _git(repo_p, "merge", "--ff-only", handle.branch)
        return True, "fast-forwarded", "integrated"

    def _fake_finalize(
        wt_repo: Path,
        _plan_p: Path,
        _id6: str,
        _actor: str,
        _msg: str,
        **_kw: Any,
    ) -> tuple[int, str]:
        # Confirm pre-finalize op: turn is already committed on the lane BEFORE finalize.
        lane_turns = _read_turn_events(wt_repo, id6)
        assert len(lane_turns) == 1
        return 0, "finalized"

    suite_ok = runner_shared.SuiteCheckResult(
        passing=True,
        exit_code=0,
        summary="1 passed",
        reason="ok",
        cwd=str(repo),
        timeout_seconds=60,
        elapsed_seconds=0.1,
    )
    with (
        mock.patch.object(runner_shared, "driver_begin", return_value=(0, "ok")),
        mock.patch.object(runner_shared, "driver_finalize", side_effect=_fake_finalize),
        mock.patch.object(
            runner_shared, "integrate_lane_branch", side_effect=_fake_integrate
        ),
        mock.patch.object(runner_shared, "assert_child_tool_identity"),
        mock.patch.object(runner_shared, "sync_receipt_into_worktree"),
    ):
        runner_shared.execute_item_core(
            run_dir,
            state,
            item,
            recovery=False,
            binding=binding,
            run_suite_check=lambda _r, _rid: suite_ok,
            process_backlog_close=lambda *_a, **_kw: None,
        )

    assert item["status"] == "executed"
    main_turns = _read_turn_events(repo, id6)
    assert len(main_turns) == 1
    ev = main_turns[0]
    assert ev["turn_role"] == "execute"
    assert ev["turn_index"] == 1
    assert ev["actor"] == {"tool": expected_tool}
    assert "model" not in ev["actor"]
    assert not ev["actor"]["tool"].endswith("_runipd_runipd")
    assert any(it["item_id"] == "E-01" for it in ev["items"])


# --------------------------------------------------------------------------------------
# 4. Adoptable unmerged lanes: fix-it adoption & answer-resume (E-05c / V-02)
# --------------------------------------------------------------------------------------


def test_adoptable_lanes_fix_it_and_answer_resume_deliver_turns_once(
    tmp_path: Path,
) -> None:
    # (a) try_adopt_fix_it_lane: Attempt 1 stays on adoptable lane (not on main);
    # Attempt 2 adopts the same lane, runs as turn_role="correction", and integrates BOTH once.
    repo = _init_repo(tmp_path / "repo-adopt")
    id6 = "adp001"
    plan_path = _add_plan(repo, id6, setid="adpset", scope_paths="src/work.txt")
    run_id = "run-20261229T120000Z-201"
    run_dir = _make_run_dir(repo, run_id)

    item: dict[str, Any] = {
        "position": 1,
        "id6": id6,
        "setid": "adpset",
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan_path.relative_to(repo)),
        "attempts": [],
    }
    state = _make_state(
        repo,
        run_id,
        item,
        labels=runner_shared.OC_HOST_LABELS,
        options={"retry_budget": 1},
    )
    (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")

    call_no = {"n": 0}

    def _spawn_exec(
        _st: dict[str, Any],
        rd: Path,
        it: dict[str, Any],
        _prompt: Path,
        work_dir: Path | str | None,
        _tracker: Any,
        _plan: Path,
        attempt_no: int,
        _sid: str | None,
        _cont: bool,
    ) -> tuple[int, str | None, Path, list[str]]:
        call_no["n"] += 1
        assert work_dir is not None
        wt = Path(work_dir)
        log_p = runner_shared.attempt_log_path(rd, it, attempt_no)
        if call_no["n"] == 1:
            (wt / "src").mkdir(parents=True, exist_ok=True)
            (wt / "src" / "work.txt").write_text("partial\n", encoding="utf-8")
            _git(wt, "add", "src/work.txt")
            _git(wt, "commit", "-q", "-m", "partial work")
            out_path = (
                wt
                / ".aw"
                / "state"
                / "lane-submissions"
                / run_id
                / f"01-{id6}"
                / f"attempt-{attempt_no}"
                / "outcomes"
                / f"01-{id6}.json"
            )
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "run_id": run_id,
                        "position": 1,
                        "id6": id6,
                        "setid": "adpset",
                        "disposition": "partial",
                        "summary": "partial work; needs retry",
                        "defect_report": {"state": "none-found", "findings": []},
                        "pushed": False,
                    }
                ),
                encoding="utf-8",
            )
            _write_oc_session_log(log_p, item_marker="E-01")
            return 1, "sess-adp-1", log_p, ["oc"]
        (wt / "src" / "work.txt").write_text("fixed\n", encoding="utf-8")
        _git(wt, "add", "src/work.txt")
        _git(wt, "commit", "-q", "-m", "fix work")
        out_path = (
            wt
            / ".aw"
            / "state"
            / "lane-submissions"
            / run_id
            / f"01-{id6}"
            / f"attempt-{attempt_no}"
            / "outcomes"
            / f"01-{id6}.json"
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "run_id": run_id,
                    "position": 1,
                    "id6": id6,
                    "setid": "adpset",
                    "disposition": "executed",
                    "summary": "fixed",
                    "defect_report": {"state": "none-found", "findings": []},
                    "pushed": False,
                }
            ),
            encoding="utf-8",
        )
        _write_oc_session_log(log_p, item_marker="V-01")
        return 0, "sess-adp-2", log_p, ["oc"]

    binding = runner_shared.HostQueueBinding(
        host_labels=runner_shared.OC_HOST_LABELS,
        host_key="oc",
        driver_label="opencode",
        runner_label="oc",
        spawn_executor=_spawn_exec,
        spawn_verifier=lambda *_a, **_kw: (
            0,
            None,
            run_dir / "sessions" / "v.jsonl",
            [],
        ),
        spawn_followup=lambda _req: (0, None, run_dir / "sessions" / "f.jsonl", []),
    )
    suite_ok = runner_shared.SuiteCheckResult(
        passing=True,
        exit_code=0,
        summary="1 passed",
        reason="ok",
        cwd=str(repo),
        timeout_seconds=60,
        elapsed_seconds=0.1,
    )

    def _fake_integrate(
        repo_p: Path, handle: Any, _id6: str, _val_runner: Any, **_kw: Any
    ) -> tuple[bool, str, str]:
        _git(repo_p, "merge", "--ff-only", handle.branch)
        return True, "fast-forwarded", "integrated"

    with (
        mock.patch.object(runner_shared, "driver_begin", return_value=(0, "ok")),
        mock.patch.object(runner_shared, "driver_finalize", return_value=(0, "ok")),
        mock.patch.object(
            runner_shared, "integrate_lane_branch", side_effect=_fake_integrate
        ),
        mock.patch.object(runner_shared, "assert_child_tool_identity"),
        mock.patch.object(runner_shared, "sync_receipt_into_worktree"),
    ):
        # Attempt 1 fails -> scheduled for fix-it retry; lane stays adoptable; main has 0 turns.
        runner_shared.execute_item_core(
            run_dir,
            state,
            item,
            recovery=False,
            binding=binding,
            run_suite_check=lambda _r, _rid: suite_ok,
            process_backlog_close=lambda *_a, **_kw: None,
        )
        assert item["status"] == "queued"
        assert _read_turn_events(repo, id6) == []
        lane_wt = Path(item["attempts"][0]["worktree"])
        assert len(_read_turn_events(lane_wt, id6)) == 1

        # Attempt 2 adopts the same lane and integrates both turns once.
        runner_shared.execute_item_core(
            run_dir,
            state,
            item,
            recovery=True,
            binding=binding,
            run_suite_check=lambda _r, _rid: suite_ok,
            process_backlog_close=lambda *_a, **_kw: None,
        )

    assert item["status"] == "executed"
    assert item["attempts"][1]["worktree"] == str(lane_wt)
    main_turns = _read_turn_events(repo, id6)
    assert [(t["attempt"], t["turn_role"], t["turn_index"]) for t in main_turns] == [
        (1, "execute", 1),
        (2, "correction", 1),
    ]

    # (b) Answer-resume via resolve_prior_lane: Attempt 1 emits blocking question ->
    # awaiting-human, turn stays on adoptable lane (not main); Attempt 2 resumes same lane.
    repo2 = _init_repo(tmp_path / "repo-ans")
    id6_b = "ans001"
    plan_b = _add_plan(repo2, id6_b, setid="ansset", scope_paths="src/work.txt")
    run_id_b = "run-20261229T121000Z-202"
    run_dir_b = _make_run_dir(repo2, run_id_b)
    item_b: dict[str, Any] = {
        "position": 1,
        "id6": id6_b,
        "setid": "ansset",
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan_b.relative_to(repo2)),
        "attempts": [],
    }
    state_b = _make_state(repo2, run_id_b, item_b, labels=runner_shared.AGY_HOST_LABELS)
    (run_dir_b / "state.json").write_text(json.dumps(state_b), encoding="utf-8")

    b_calls = {"n": 0}

    def _spawn_b(
        _st: dict[str, Any],
        rd: Path,
        it: dict[str, Any],
        _prompt: Path,
        work_dir: Path | str | None,
        _tracker: Any,
        _plan: Path,
        attempt_no: int,
        _sid: str | None,
        _cont: bool,
    ) -> tuple[int, str | None, Path, list[str]]:
        b_calls["n"] += 1
        assert work_dir is not None
        wt = Path(work_dir)
        out_path = (
            wt
            / ".aw"
            / "state"
            / "lane-submissions"
            / run_id_b
            / f"01-{id6_b}"
            / f"attempt-{attempt_no}"
            / "outcomes"
            / f"01-{id6_b}.json"
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        log_p = runner_shared.attempt_log_path(rd, it, attempt_no)
        if b_calls["n"] == 1:
            out_path.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "run_id": run_id_b,
                        "position": 1,
                        "id6": id6_b,
                        "setid": "ansset",
                        "disposition": "partial",
                        "summary": "Need maintainer decision",
                        "defect_report": {"state": "none-found", "findings": []},
                        "questions": [
                            {
                                "schema": "aw.question/v2",
                                "qid": "q-choice",
                                "artifact_id": id6_b,
                                "set_id": "ansset",
                                "question_kind": "choice",
                                "subject_and_purpose": "Choose output format for plan ans001.",
                                "evidence": ["Inspected src/work.txt requirements."],
                                "options": [
                                    {
                                        "label": "Plain text",
                                        "description": "Write plain text.",
                                    },
                                    {"label": "JSON", "description": "Write JSON."},
                                ],
                                "recommendation": {
                                    "option": 1,
                                    "reason": "Plain text matches scope.",
                                    "strength": "medium",
                                },
                                "uncertainty": None,
                                "blocking": True,
                                "allow_free_text": True,
                                "clarifies_question_id": None,
                            }
                        ],
                        "pushed": False,
                    }
                ),
                encoding="utf-8",
            )
            _write_oc_session_log(log_p, item_marker="E-01")
            return 0, "sess-ans-1", log_p, ["agy"]
        (wt / "src").mkdir(parents=True, exist_ok=True)
        (wt / "src" / "work.txt").write_text("plain\n", encoding="utf-8")
        _git(wt, "add", "src/work.txt")
        _git(wt, "commit", "-q", "-m", "answer-resumed work")
        out_path.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "run_id": run_id_b,
                    "position": 1,
                    "id6": id6_b,
                    "setid": "ansset",
                    "disposition": "executed",
                    "summary": "done after answer",
                    "defect_report": {"state": "none-found", "findings": []},
                    "pushed": False,
                }
            ),
            encoding="utf-8",
        )
        _write_oc_session_log(log_p, item_marker="V-01")
        return 0, "sess-ans-1", log_p, ["agy"]

    binding_b = runner_shared.HostQueueBinding(
        host_labels=runner_shared.AGY_HOST_LABELS,
        host_key="agy",
        driver_label="antigravity",
        runner_label="agy",
        spawn_executor=_spawn_b,
        spawn_verifier=lambda *_a, **_kw: (
            0,
            None,
            run_dir_b / "sessions" / "v.jsonl",
            [],
        ),
        spawn_followup=lambda _req: (0, None, run_dir_b / "sessions" / "f.jsonl", []),
    )
    suite_ok_b = runner_shared.SuiteCheckResult(
        passing=True,
        exit_code=0,
        summary="1 passed",
        reason="ok",
        cwd=str(repo2),
        timeout_seconds=60,
        elapsed_seconds=0.1,
    )
    with (
        mock.patch.object(runner_shared, "driver_begin", return_value=(0, "ok")),
        mock.patch.object(runner_shared, "driver_finalize", return_value=(0, "ok")),
        mock.patch.object(
            runner_shared, "integrate_lane_branch", side_effect=_fake_integrate
        ),
        mock.patch.object(runner_shared, "assert_child_tool_identity"),
        mock.patch.object(runner_shared, "sync_receipt_into_worktree"),
    ):
        runner_shared.execute_item_core(
            run_dir_b,
            state_b,
            item_b,
            recovery=False,
            binding=binding_b,
            run_suite_check=lambda _r, _rid: suite_ok_b,
            process_backlog_close=lambda *_a, **_kw: None,
        )
        assert item_b["status"] == runner_shared.AWAITING_HUMAN_STATUS
        assert _read_turn_events(repo2, id6_b) == []
        lane_b = Path(item_b["preserved_worktree"])
        assert len(_read_turn_events(lane_b, id6_b)) == 1
        assert (
            runner_shared.resolve_prior_lane(item_b)[0] == item_b["preserved_lane_id"]
        )

        # Mark item ready for answer-resume via resolve_prior_lane.
        item_b["status"] = "queued"
        item_b["resume_with_answers"] = [
            {"question_id": "q-choice", "answer": "Plain text"}
        ]
        runner_shared.execute_item_core(
            run_dir_b,
            state_b,
            item_b,
            recovery=True,
            binding=binding_b,
            run_suite_check=lambda _r, _rid: suite_ok_b,
            process_backlog_close=lambda *_a, **_kw: None,
        )

    assert item_b["status"] == "executed"
    main_turns_b = _read_turn_events(repo2, id6_b)
    assert [
        (t["attempt"], t["turn_role"], t["actor"]["tool"]) for t in main_turns_b
    ] == [
        (1, "execute", "agy_runipd"),
        (2, "execute", "agy_runipd"),
    ]


# --------------------------------------------------------------------------------------
# 5. All 3 parked review-sweep sites + run_nogo_answer_clearing (E-05c / V-02)
# --------------------------------------------------------------------------------------


def test_parked_review_sweep_all_three_sites_and_nogo_answer_clearing(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path / "repo-park")
    id_await = "prk001"
    id_mal = "prk002"
    id_ref = "prk003"
    p_await = _add_plan(repo, id_await, setid="prkset", order=1, status="to-review")
    p_mal = _add_plan(repo, id_mal, setid="prkset", order=2, status="to-review")
    p_ref = _add_plan(repo, id_ref, setid="prkset", order=3, status="to-review")

    run_id = "run-20261229T130000Z-301"
    run_dir = _make_run_dir(repo, run_id)

    def _run_review_case(
        id6: str, plan_p: Path, pos: int, mode: str
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        item: dict[str, Any] = {
            "position": pos,
            "id6": id6,
            "setid": "prkset",
            "action": "review",
            "status": "queued",
            "configured_file": str(plan_p.relative_to(repo)),
            "attempts": [],
        }
        state = _make_state(
            repo,
            run_id,
            item,
            labels=runner_shared.OC_HOST_LABELS,
            options={"review_mode": "single", "isolate_worktree": True},
        )
        (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")

        def _spawn_rev(
            _st: dict[str, Any],
            rd: Path,
            it: dict[str, Any],
            _prompt: Path,
            work_dir: Path | str | None,
            _tracker: Any,
            _plan: Path,
            attempt_no: int,
            _sid: str | None,
            _cont: bool,
        ) -> tuple[int, str | None, Path, list[str]]:
            assert work_dir is not None
            wt = Path(work_dir)
            # Make an in-scope edit on the plan so commit_review_lane_output has work to commit.
            wt_plan = wt / plan_p.relative_to(repo)
            wt_plan.write_text(
                wt_plan.read_text(encoding="utf-8") + f"\n<!-- reviewed {mode} -->\n",
                encoding="utf-8",
            )
            out_path = (
                wt
                / ".aw"
                / "state"
                / "lane-submissions"
                / run_id
                / f"{pos:02d}-{id6}"
                / f"attempt-{attempt_no}"
                / "outcomes"
                / f"{pos:02d}-{id6}.json"
            )
            out_path.parent.mkdir(parents=True, exist_ok=True)
            if mode == "awaiting":
                payload: dict[str, Any] = {
                    "schema_version": 1,
                    "run_id": run_id,
                    "position": pos,
                    "id6": id6,
                    "setid": "prkset",
                    "disposition": "reviewed",
                    "summary": "blocking question",
                    "questions": [
                        {
                            "schema": "aw.question/v2",
                            "qid": "q-rev",
                            "artifact_id": id6,
                            "set_id": "prkset",
                            "question_kind": "choice",
                            "subject_and_purpose": "Clarify requirement scope.",
                            "evidence": ["Plan goal lacks boundary."],
                            "options": [
                                {"label": "Narrow", "description": "Keep narrow."},
                                {"label": "Broad", "description": "Include extras."},
                            ],
                            "recommendation": {
                                "option": 1,
                                "reason": "Smaller change.",
                                "strength": "medium",
                            },
                            "uncertainty": None,
                            "blocking": True,
                            "allow_free_text": True,
                            "clarifies_question_id": None,
                        }
                    ],
                    "pushed": False,
                }
                out_path.write_text(json.dumps(payload), encoding="utf-8")
            elif mode == "malformed":
                # Malformed gating question (missing required aw.question/v2 fields).
                out_path.write_text(
                    json.dumps(
                        {
                            "schema_version": 1,
                            "run_id": run_id,
                            "position": pos,
                            "id6": id6,
                            "setid": "prkset",
                            "disposition": "reviewed",
                            "summary": "malformed q",
                            "questions": [{"blocking": True, "qid": "bad"}],
                            "pushed": False,
                        }
                    ),
                    encoding="utf-8",
                )
            else:
                # Refused review (fail-gate) -> parked via park_refused_review_off_sweep_lane.
                _git(wt, "add", str(plan_p.relative_to(repo)))
                _git(wt, "commit", "-q", "-m", f"refused review {id6}")
            log_p = runner_shared.attempt_log_path(rd, it, attempt_no)
            _write_oc_session_log(log_p, item_marker=None)
            return (1 if mode == "refused" else 0), f"sess-rev-{pos}", log_p, ["oc"]

        binding = runner_shared.HostQueueBinding(
            host_labels=runner_shared.OC_HOST_LABELS,
            host_key="oc",
            driver_label="opencode",
            runner_label="oc",
            spawn_executor=_spawn_rev,
            spawn_verifier=lambda *_a, **_kw: (
                0,
                None,
                run_dir / "sessions" / "v.jsonl",
                [],
            ),
            spawn_followup=lambda req: (
                0,
                req.session_id,
                _write_oc_session_log(
                    runner_shared.attempt_log_path(
                        req.run_dir, req.item, req.attempt_no, suffix=req.log_suffix
                    ),
                    item_marker=None,
                ),
                ["oc"],
            ),
        )
        with mock.patch.object(runner_shared, "assert_child_tool_identity"):
            runner_shared.execute_item_core(
                run_dir,
                state,
                item,
                recovery=False,
                binding=binding,
                run_suite_check=lambda _r, _rid: None,
                process_backlog_close=lambda *_a, **_kw: None,
            )
        return state, item

    # Site 1: awaiting-human review parked on aw/parked/<run_id>/<id_await>
    _st1, it1 = _run_review_case(id_await, p_await, 1, "awaiting")
    parked1 = f"aw/parked/{run_id}/{id_await}"
    assert it1["status"] == runner_shared.AWAITING_HUMAN_STATUS
    assert it1["preserved_branch"] == parked1
    parked1_turns = _read_turn_events(repo, id_await, git_ref=parked1)
    assert len(parked1_turns) == 1
    assert parked1_turns[0]["turn_role"] == "review"
    assert _read_turn_events(repo, id_await) == []

    # Site 2: questions-malformed review parked on aw/parked/<run_id>/<id_mal>
    _st2, it2 = _run_review_case(id_mal, p_mal, 2, "malformed")
    parked2 = f"aw/parked/{run_id}/{id_mal}"
    assert it2["status"] == "fail-gate"
    assert it2["preserved_branch"] == parked2
    parked2_turns = _read_turn_events(repo, id_mal, git_ref=parked2)
    assert any(t["turn_role"] == "review" for t in parked2_turns)
    assert _read_turn_events(repo, id_mal) == []

    # Site 3: park_refused_review_off_sweep_lane parked on aw/parked/<run_id>/<id_ref>
    _st3, it3 = _run_review_case(id_ref, p_ref, 3, "refused")
    parked3 = f"aw/parked/{run_id}/{id_ref}"
    assert it3["status"] == "fail-gate"
    assert it3["preserved_branch"] == parked3
    parked3_turns = _read_turn_events(repo, id_ref, git_ref=parked3)
    assert len(parked3_turns) == 1
    assert parked3_turns[0]["turn_role"] == "review"
    assert _read_turn_events(repo, id_ref) == []

    # Also verify run_nogo_answer_clearing records and emits both initial review turn
    # and nogo-answer-reask turn when AW-MATERIAL marker is missing on turn 1.
    id_nogo = "ngo001"
    p_nogo = _add_plan(repo, id_nogo, setid="ngoset", order=1, status="to-review")
    nogo_run_id = "run-20261229T131500Z-302"
    nogo_run_dir = _make_run_dir(repo, nogo_run_id)
    nogo_att: dict[str, Any] = {"number": 1, "started_at": "2026-12-29T13:15:00Z"}
    nogo_item: dict[str, Any] = {
        "position": 1,
        "id6": id_nogo,
        "setid": "ngoset",
        "action": "review",
        "configured_file": str(p_nogo.relative_to(repo)),
        "attempts": [nogo_att],
    }
    nogo_state = _make_state(
        repo,
        nogo_run_id,
        nogo_item,
        labels=runner_shared.OC_HOST_LABELS,
        options={"isolate_worktree": False},
    )
    (nogo_run_dir / "state.json").write_text(json.dumps(nogo_state), encoding="utf-8")

    def _spawn_nogo_init(
        *_a: Any, **_kw: Any
    ) -> tuple[int, str | None, Path, list[str]]:
        lp = runner_shared.attempt_log_path(nogo_run_dir, nogo_item, 1)
        _write_oc_session_log(
            lp, item_marker=None, trailing_lines=["Updated plan text."]
        )
        return 0, "sess-nogo-1", lp, ["oc"]

    def _spawn_nogo_followup(
        req: runner_shared.FollowupTurnRequest,
    ) -> tuple[int, str | None, Path, list[str]]:
        lp = runner_shared.attempt_log_path(
            req.run_dir, req.item, req.attempt_no, suffix=req.log_suffix
        )
        _write_oc_session_log(
            lp,
            item_marker=None,
            trailing_lines=["Clarified prose only.", "AW-MATERIAL: no"],
        )
        return 0, req.session_id, lp, ["oc"]

    # Commit a plan-review baseline touching p_nogo so evaluate_nogo_clearing can clear cleanly after re-ask.
    p_nogo.write_text(
        p_nogo.read_text(encoding="utf-8") + "\n<!-- reviewed baseline -->\n",
        encoding="utf-8",
    )
    _git(repo, "add", str(p_nogo.relative_to(repo)))
    _git(repo, "commit", "-q", "-m", f"plan-review: baseline for {id_nogo}")

    runner_shared.run_nogo_answer_clearing(
        nogo_run_dir / "prompts" / "init.md",
        None,
        None,
        p_nogo,
        1,
        None,
        False,
        answers=[{"question_id": "q-1", "answer": "clarify"}],
        state=nogo_state,
        item=nogo_item,
        run_dir=nogo_run_dir,
        repo=repo,
        host_labels=runner_shared.OC_HOST_LABELS,
        spawn_executor=_spawn_nogo_init,
        raw_launcher=None,
        save_state=lambda rd, st: runner_shared.atomic_write_json(
            rd / "state.json", st
        ),
        append_jsonl=runner_shared.append_jsonl,
        pal=runner_shared.Palette(False),
        attempt=nogo_att,
        seq=1,
        total=1,
        spawn_followup=_spawn_nogo_followup,
    )
    runner_shared._emit_attempt_turns(
        repo=repo,
        run_dir=nogo_run_dir,
        state=nogo_state,
        item=nogo_item,
        attempt=nogo_att,
        attempt_no=1,
        actor_tool=runner_shared.OC_HOST_LABELS.id,
        target="main",
    )
    nogo_turns = _read_turn_events(repo, id_nogo)
    assert [(t["turn_role"], t["turn_index"]) for t in nogo_turns] == [
        ("review", 1),
        ("nogo-answer-reask", 1),
    ]


# --------------------------------------------------------------------------------------
# 6. Production target id6 + adhoc-prompt zero turns (E-05d / V-02)
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_production_targets_source_id6_and_adhoc_prompt_emits_zero_turns(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path / "repo-prod")
    spec_id6 = "spc001"
    spec_path = _add_spec(repo, spec_id6, setid="prodset")
    run_id = "run-20261229T140000Z-401"
    run_dir = _make_run_dir(repo, run_id)

    att: dict[str, Any] = {"number": 1, "started_at": "2026-12-29T14:00:00Z"}
    item: dict[str, Any] = {
        "position": 1,
        "id6": spec_id6,
        "artifact_type": "spec",
        "setid": "prodset",
        "action": "plan",
        "configured_file": str(spec_path.relative_to(repo)),
        "attempts": [att],
    }
    state = _make_state(repo, run_id, item, labels=runner_shared.CODEX_HOST_LABELS)
    (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")

    log_p = runner_shared.attempt_log_path(run_dir, item, 1)
    _write_oc_session_log(log_p, item_marker="E-01")
    disp = runner_shared.record_turn_dispatch(
        run_dir=run_dir,
        state=state,
        item=item,
        attempt=att,
        attempt_no=1,
        log_suffix="",
        log_path=log_p,
    )
    runner_shared.finalize_turn_dispatch(disp, outcome="succeeded")
    runner_shared._emit_attempt_turns(
        repo=repo,
        run_dir=run_dir,
        state=state,
        item=item,
        attempt=att,
        attempt_no=1,
        actor_tool=runner_shared.CODEX_HOST_LABELS.id,
        target="main",
    )
    spec_turns = _read_turn_events(repo, spec_id6)
    assert len(spec_turns) == 1
    assert spec_turns[0]["turn_role"] == "produce"
    assert spec_turns[0]["actor"] == {"tool": "codex_runipd"}
    assert [it["item_id"] for it in spec_turns[0]["items"]] == ["unattributed"]

    # adhoc-prompt run emits zero op: turn events.
    adhoc_dir, adhoc_state, adhoc_item, _p = runner_shared.initialize_adhoc_prompt_run(
        repo,
        host_labels=runner_shared.OC_HOST_LABELS,
        options={},
        prompt_text="Explain git worktrees.",
    )
    adhoc_att: dict[str, Any] = {"number": 1, "started_at": "2026-12-29T14:05:00Z"}
    adhoc_item["attempts"] = [adhoc_att]
    adhoc_disp = runner_shared.record_turn_dispatch(
        run_dir=adhoc_dir,
        state=adhoc_state,
        item=adhoc_item,
        attempt=adhoc_att,
        attempt_no=1,
        log_suffix="",
    )
    runner_shared.finalize_turn_dispatch(adhoc_disp, outcome="succeeded")
    emitted = runner_shared._emit_attempt_turns(
        repo=repo,
        run_dir=adhoc_dir,
        state=adhoc_state,
        item=adhoc_item,
        attempt=adhoc_att,
        attempt_no=1,
        actor_tool=runner_shared.OC_HOST_LABELS.id,
        target="main",
    )
    assert emitted == []
    assert not (repo / ".aw" / "records" / "meta" / "adhoc0.jsonl").exists()


# --------------------------------------------------------------------------------------
# 7. Terminal unmerged + displaced lane pre-allocate flush (E-05c / V-03)
# --------------------------------------------------------------------------------------


def test_terminal_unmerged_and_displaced_lane_flush_before_allocate_no_deadlock(
    tmp_path: Path,
) -> None:
    # (a) Terminal unmerged attempt (retry_budget=0, nonzero exit) flushes to main.
    repo = _init_repo(tmp_path / "repo-term")
    id6 = "trm001"
    plan_p = _add_plan(repo, id6, setid="trmset")
    run_id = "run-20261229T150000Z-501"
    run_dir = _make_run_dir(repo, run_id)
    item: dict[str, Any] = {
        "position": 1,
        "id6": id6,
        "setid": "trmset",
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan_p.relative_to(repo)),
        "attempts": [],
    }
    state = _make_state(
        repo,
        run_id,
        item,
        labels=runner_shared.OC_HOST_LABELS,
        options={"retry_budget": 0},
    )
    (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")

    def _spawn_fail(
        _st: dict[str, Any],
        rd: Path,
        it: dict[str, Any],
        _prompt: Path,
        work_dir: Path | str | None,
        _tracker: Any,
        _plan: Path,
        attempt_no: int,
        _sid: str | None,
        _cont: bool,
    ) -> tuple[int, str | None, Path, list[str]]:
        assert work_dir is not None
        wt = Path(work_dir)
        (wt / "src").mkdir(parents=True, exist_ok=True)
        (wt / "src" / "work.txt").write_text("failed attempt\n", encoding="utf-8")
        _git(wt, "add", "src/work.txt")
        _git(wt, "commit", "-q", "-m", "partial fail")
        lp = runner_shared.attempt_log_path(rd, it, attempt_no)
        _write_oc_session_log(lp, item_marker="E-01")
        return 1, "sess-trm-1", lp, ["oc"]

    binding = runner_shared.HostQueueBinding(
        host_labels=runner_shared.OC_HOST_LABELS,
        host_key="oc",
        driver_label="opencode",
        runner_label="oc",
        spawn_executor=_spawn_fail,
        spawn_verifier=lambda *_a, **_kw: (
            0,
            None,
            run_dir / "sessions" / "v.jsonl",
            [],
        ),
        spawn_followup=lambda _req: (0, None, run_dir / "sessions" / "f.jsonl", []),
    )
    suite_fail = runner_shared.SuiteCheckResult(
        passing=False,
        exit_code=1,
        summary="1 failed",
        reason="failed",
        cwd=str(repo),
        timeout_seconds=60,
        elapsed_seconds=0.1,
    )
    with (
        mock.patch.object(runner_shared, "driver_begin", return_value=(0, "ok")),
        mock.patch.object(runner_shared, "assert_child_tool_identity"),
    ):
        runner_shared.execute_item_core(
            run_dir,
            state,
            item,
            recovery=False,
            binding=binding,
            run_suite_check=lambda _r, _rid: suite_fail,
            process_backlog_close=lambda *_a, **_kw: None,
        )

    assert item["status"] != "executed"
    assert item.get("lane_adoptable") is False
    main_turns = _read_turn_events(repo, id6)
    assert [t["turn_role"] for t in main_turns] == ["execute", "gate-answer"]
    assert main_turns[0]["outcome"] == "failed"
    assert all(t["actor"] == {"tool": "oc_runipd"} for t in main_turns)

    # (b) Displaced lane: prior lane holds a committed op: turn NOT yet on main.
    # When Attempt 2 cuts a fresh lane via allocate_isolation_worktree, the displaced
    # lane MUST be flushed to main BEFORE allocate_isolation_worktree cuts the new branch
    # (so the fresh lane inherits the turn with no seq conflict and no integration_lock deadlock).
    repo2 = _init_repo(tmp_path / "repo-disp")
    id6_d = "dsp001"
    plan_d = _add_plan(repo2, id6_d, setid="dspset", scope_paths="src/work.txt")
    run_id_d = "run-20261229T151000Z-502"
    run_dir_d = _make_run_dir(repo2, run_id_d)

    old_handle = runner_shared.allocate_isolation_worktree(repo2, id6_d)
    old_wt = Path(old_handle.path)
    old_log = run_dir_d / "sessions" / f"01-{id6_d}-attempt-1.jsonl"
    _write_oc_session_log(old_log, item_marker="E-01")

    item_d: dict[str, Any] = {
        "position": 1,
        "id6": id6_d,
        "setid": "dspset",
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan_d.relative_to(repo2)),
        "preserved_lane_id": old_handle.lane_id,
        "preserved_branch": old_handle.branch,
        "preserved_base": old_handle.base_commit,
        "preserved_worktree": str(old_wt),
        "attempts": [
            {
                "number": 1,
                "worktree": str(old_wt),
                "worktree_branch": old_handle.branch,
                "worktree_lane_id": old_handle.lane_id,
                "worktree_base": old_handle.base_commit,
                "disposition": "failed-safely",
            }
        ],
    }
    state_d = _make_state(repo2, run_id_d, item_d, labels=runner_shared.OC_HOST_LABELS)
    (run_dir_d / "state.json").write_text(json.dumps(state_d), encoding="utf-8")

    # Commit Attempt 1's op: turn onto the old lane (main does NOT have it yet).
    built_old = turn_recording.build_turn_event(
        repo_root=repo2,
        run_id=run_id_d,
        item=item_d,
        attempt=item_d["attempts"][0],
        attempt_no=1,
        turn_role="execute",
        turn_index=1,
        driver_tool="oc_runipd",
        session_path=old_log,
        state=state_d,
        outcome="failed",
        artifact_root=old_wt,
    )
    assert built_old is not None
    turn_recording.record_turn_on_lane(old_wt, id6_d, built_old[0], built_old[1])
    assert _read_turn_events(repo2, id6_d) == []
    assert len(_read_turn_events(old_wt, id6_d)) == 1

    observed_main_turns_before_alloc: list[int] = []
    real_alloc = runner_shared.allocate_isolation_worktree

    def _spy_alloc(repo_p: Path, alloc_id6: str) -> Any:
        # Must already have Attempt 1's turn on main BEFORE cutting the fresh lane!
        observed_main_turns_before_alloc.append(len(_read_turn_events(repo_p, id6_d)))
        return real_alloc(repo_p, alloc_id6)

    def _spawn_d2(
        _st: dict[str, Any],
        rd: Path,
        it: dict[str, Any],
        _prompt: Path,
        work_dir: Path | str | None,
        _tracker: Any,
        _plan: Path,
        attempt_no: int,
        _sid: str | None,
        _cont: bool,
    ) -> tuple[int, str | None, Path, list[str]]:
        assert work_dir is not None
        wt = Path(work_dir)
        # Fresh lane inherited Attempt 1's op: turn from main!
        assert len(_read_turn_events(wt, id6_d)) == 1
        (wt / "src").mkdir(parents=True, exist_ok=True)
        (wt / "src" / "work.txt").write_text("fresh lane done\n", encoding="utf-8")
        _git(wt, "add", "src/work.txt")
        _git(wt, "commit", "-q", "-m", "attempt 2 work")
        out_path = (
            wt
            / ".aw"
            / "state"
            / "lane-submissions"
            / run_id_d
            / f"01-{id6_d}"
            / f"attempt-{attempt_no}"
            / "outcomes"
            / f"01-{id6_d}.json"
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "run_id": run_id_d,
                    "position": 1,
                    "id6": id6_d,
                    "setid": "dspset",
                    "disposition": "executed",
                    "summary": "attempt 2 succeeded",
                    "defect_report": {"state": "none-found", "findings": []},
                    "pushed": False,
                }
            ),
            encoding="utf-8",
        )
        lp = runner_shared.attempt_log_path(rd, it, attempt_no)
        _write_oc_session_log(lp, item_marker="E-01")
        return 0, "sess-dsp-2", lp, ["oc"]

    binding_d = runner_shared.HostQueueBinding(
        host_labels=runner_shared.OC_HOST_LABELS,
        host_key="oc",
        driver_label="opencode",
        runner_label="oc",
        spawn_executor=_spawn_d2,
        spawn_verifier=lambda *_a, **_kw: (
            0,
            None,
            run_dir_d / "sessions" / "v.jsonl",
            [],
        ),
        spawn_followup=lambda _req: (0, None, run_dir_d / "sessions" / "f.jsonl", []),
    )
    suite_ok_d = runner_shared.SuiteCheckResult(
        passing=True,
        exit_code=0,
        summary="1 passed",
        reason="ok",
        cwd=str(repo2),
        timeout_seconds=60,
        elapsed_seconds=0.1,
    )

    def _ff_integrate(
        repo_p: Path, handle: Any, _id6: str, _val_runner: Any, **_kw: Any
    ) -> tuple[bool, str, str]:
        _git(repo_p, "merge", "--ff-only", handle.branch)
        return True, "fast-forwarded", "integrated"

    with (
        mock.patch.object(
            runner_shared, "allocate_isolation_worktree", side_effect=_spy_alloc
        ),
        mock.patch.object(runner_shared, "driver_begin", return_value=(0, "ok")),
        mock.patch.object(runner_shared, "driver_finalize", return_value=(0, "ok")),
        mock.patch.object(
            runner_shared, "integrate_lane_branch", side_effect=_ff_integrate
        ),
        mock.patch.object(runner_shared, "assert_child_tool_identity"),
        mock.patch.object(runner_shared, "sync_receipt_into_worktree"),
    ):
        runner_shared.execute_item_core(
            run_dir_d,
            state_d,
            item_d,
            recovery=True,
            binding=binding_d,
            run_suite_check=lambda _r, _rid: suite_ok_d,
            process_backlog_close=lambda *_a, **_kw: None,
        )

    assert observed_main_turns_before_alloc == [1]
    assert item_d["status"] == "executed"
    assert item_d["attempts"][0].get("lane_adoptable") is False
    # Discarded lane still retains its original committed turn untouched.
    assert len(_read_turn_events(repo2, id6_d, git_ref=old_handle.branch)) == 1
    # Main now has Attempt 1 (flushed before alloc) + Attempt 2 (integrated cleanly without seq conflict).
    final_turns = _read_turn_events(repo2, id6_d)
    assert [(t["attempt"], t["turn_role"]) for t in final_turns] == [
        (1, "execute"),
        (2, "execute"),
    ]


# --------------------------------------------------------------------------------------
# 8. _execute_validate_item & handle_audit_command (E-05c / V-03)
# --------------------------------------------------------------------------------------


def test_execute_validate_item_routes_audit_turn_to_main_without_tripping_lane_gate(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path / "repo-val")
    exec_id6 = "val001"
    exec_plan = _add_plan(repo, exec_id6, setid="valset", executed=True)

    # Case 1: MATCHES / GO -> lane stays clean (no meta/<exec_id6>.jsonl commit on lane),
    # torn down, audit op: turn appended to main and passes meta_log_append_gate.
    run_id_1 = "run-20261229T160000Z-601"
    run_dir_1 = _make_run_dir(repo, run_id_1)
    item_1: dict[str, Any] = {
        "position": 1,
        "id6": exec_id6,
        "setid": "valset",
        "action": "validate",
        "status": "queued",
        "configured_file": str(exec_plan.relative_to(repo)),
        "attempts": [],
    }
    state_1 = _make_state(repo, run_id_1, item_1, labels=runner_shared.OC_HOST_LABELS)
    (run_dir_1 / "state.json").write_text(json.dumps(state_1), encoding="utf-8")

    def _spawn_val_match(
        _prompt: Path,
        work_dir: str | None,
        _tracker: Any,
        _plan: Path,
        attempt_no: int,
        _sid: str | None,
        _cont: bool,
    ) -> tuple[int, str | None, Path, list[str]]:
        assert work_dir is not None
        out_path = (
            Path(work_dir)
            / ".aw"
            / "state"
            / "lane-submissions"
            / run_id_1
            / f"01-{exec_id6}"
            / f"attempt-{attempt_no}"
            / "outcomes"
            / f"01-{exec_id6}.json"
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "id6": exec_id6,
                    "verdict": "MATCHES",
                    "fidelity": "FIDELITY_EXEMPLARY",
                    "readiness": "GO",
                    "summary": "Matches execution.",
                    "tests_run": ["pytest"],
                }
            ),
            encoding="utf-8",
        )
        lp = runner_shared.attempt_log_path(run_dir_1, item_1, attempt_no)
        _write_oc_session_log(lp, item_marker=None)
        return 0, "sess-val-1", lp, ["oc"]

    runner_shared._execute_validate_item(
        run_dir=run_dir_1,
        state=state_1,
        item=item_1,
        repo=repo,
        plan_path=exec_plan,
        attempt_no=1,
        recovery=False,
        pal=runner_shared.Palette(False),
        host_labels=runner_shared.OC_HOST_LABELS,
        spawn_executor=_spawn_val_match,
        tracker=None,
        save_state=lambda rd, st: runner_shared.atomic_write_json(
            rd / "state.json", st
        ),
        run_checked=lambda cmd, cwd=None: _git(
            Path(cwd or repo), *cmd[1:]
        ).stdout.strip(),
        git_head=lambda p: _git(p, "rev-parse", "HEAD").stdout.strip(),
        git_status=lambda p: _git(p, "status", "--porcelain").stdout.strip(),
        allocate_isolation_worktree=runner_shared.allocate_isolation_worktree,
        integrate_review_lane_branch=lambda _r, _h, _i: (True, "ok", "integrated"),
    )
    assert item_1["status"] == "executed"
    assert item_1["attempts"][0]["turn_dispatches"][0]["turn_role"] == "audit"
    val_turns = _read_turn_events(repo, exec_id6)
    assert len(val_turns) == 1
    assert val_turns[0]["turn_role"] == "audit"
    assert val_turns[0]["actor"] == {"tool": "oc_runipd"}
    assert "model" not in val_turns[0]["actor"]
    _check_meta_log_append_gate_for_last_commit(repo, exec_id6)

    # Case 2: DIVERGES / NO-GO with corrective IPD on validate lane -> corrective IPD
    # integrates without tripping _inspect_validate_lane_changes, then audit op: turn
    # appends to main and passes meta_log_append_gate.
    run_id_2 = "run-20261229T161000Z-602"
    run_dir_2 = _make_run_dir(repo, run_id_2)
    item_2: dict[str, Any] = {
        "position": 1,
        "id6": exec_id6,
        "setid": "valset",
        "action": "validate",
        "status": "queued",
        "configured_file": str(exec_plan.relative_to(repo)),
        "attempts": [],
    }
    state_2 = _make_state(repo, run_id_2, item_2, labels=runner_shared.AGY_HOST_LABELS)
    (run_dir_2 / "state.json").write_text(json.dumps(state_2), encoding="utf-8")

    def _spawn_val_diverge(
        _prompt: Path,
        work_dir: str | None,
        _tracker: Any,
        _plan: Path,
        attempt_no: int,
        _sid: str | None,
        _cont: bool,
    ) -> tuple[int, str | None, Path, list[str]]:
        assert work_dir is not None
        wt = Path(work_dir)
        corr_path = _add_plan(
            wt, "cor001", setid="corrset", order=1, status="to-review"
        )
        out_path = (
            wt
            / ".aw"
            / "state"
            / "lane-submissions"
            / run_id_2
            / f"01-{exec_id6}"
            / f"attempt-{attempt_no}"
            / "outcomes"
            / f"01-{exec_id6}.json"
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "id6": exec_id6,
                    "verdict": "DIVERGES",
                    "fidelity": "FIDELITY_DIVERGED",
                    "readiness": "NO-GO",
                    "summary": "Found gap.",
                    "corrective_ipd": str(corr_path.relative_to(wt)),
                    "tests_run": ["pytest"],
                }
            ),
            encoding="utf-8",
        )
        lp = runner_shared.attempt_log_path(run_dir_2, item_2, attempt_no)
        _write_oc_session_log(lp, item_marker=None)
        return 0, "sess-val-2", lp, ["agy"]

    def _merge_corr(repo_p: Path, handle: Any, _id6: str) -> tuple[bool, str, str]:
        _git(repo_p, "merge", "--ff-only", handle.branch)
        return True, "fast-forwarded", "integrated"

    runner_shared._execute_validate_item(
        run_dir=run_dir_2,
        state=state_2,
        item=item_2,
        repo=repo,
        plan_path=exec_plan,
        attempt_no=1,
        recovery=False,
        pal=runner_shared.Palette(False),
        host_labels=runner_shared.AGY_HOST_LABELS,
        spawn_executor=_spawn_val_diverge,
        tracker=None,
        save_state=lambda rd, st: runner_shared.atomic_write_json(
            rd / "state.json", st
        ),
        run_checked=lambda cmd, cwd=None: _git(
            Path(cwd or repo), *cmd[1:]
        ).stdout.strip(),
        git_head=lambda p: _git(p, "rev-parse", "HEAD").stdout.strip(),
        git_status=lambda p: _git(p, "status", "--porcelain").stdout.strip(),
        allocate_isolation_worktree=runner_shared.allocate_isolation_worktree,
        integrate_review_lane_branch=_merge_corr,
    )
    assert item_2["status"] == "fail-verify"
    val_turns_2 = _read_turn_events(repo, exec_id6)
    assert len(val_turns_2) == 2
    assert val_turns_2[1]["run_id"] == run_id_2
    assert val_turns_2[1]["turn_role"] == "audit"
    assert val_turns_2[1]["actor"] == {"tool": "agy_runipd"}
    _check_meta_log_append_gate_for_last_commit(repo, exec_id6)


@pytest.mark.core
def test_handle_audit_command_verdict_and_no_verdict_paths_with_prelaunch_dispatches(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path / "repo-aud")
    exec_id6 = "aud001"
    _add_plan(repo, exec_id6, setid="audset", executed=True)

    # 1. Verdict path (exit 0)
    prelaunch_seen: list[dict[str, Any]] = []

    def _launch_with_verdict(
        st: dict[str, Any],
        rd: Path,
        it: dict[str, Any],
        _plan_p: Path,
        _prompt_p: Path,
        _wd: str | None,
    ) -> tuple[int, str | None, Path, list[str]]:
        # Assert pre-launch turn_dispatches and started_at are ALREADY persisted in state.json
        # and turn-dispatched is ALREADY in events.jsonl BEFORE launch completes!
        persisted = json.loads((rd / "state.json").read_text(encoding="utf-8"))
        att0 = persisted["queue"][0]["attempts"][0]
        prelaunch_seen.append(att0)
        assert att0["started_at"]
        assert att0["turn_dispatches"][0]["log_suffix"] == "audit"
        assert att0["turn_dispatches"][0]["turn_role"] == "audit"
        assert att0["turn_dispatches"][0]["turn_index"] == 1
        evs = [
            json.loads(line)
            for line in (rd / "events.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        assert any(
            e.get("event") == "turn-dispatched" and e.get("turn_role") == "audit"
            for e in evs
        )

        verdict_p = rd / "outcomes" / f"01-{it['id6']}-verification.json"
        verdict_p.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "id6": it["id6"],
                    "verdict": "VERIFIED",
                    "summary": "ok",
                }
            ),
            encoding="utf-8",
        )
        lp = rd / "sessions" / f"01-{it['id6']}-attempt-1-audit.jsonl"
        _write_oc_session_log(lp, item_marker=None)
        return 0, "sess-aud-1", lp, ["agy"]

    args_ok = mock.MagicMock(
        repo=str(repo), id6=exec_id6, base=None, isolate_worktree=False
    )
    rc_ok = runner_shared.handle_audit_command(
        args_ok,
        labels=runner_shared.AGY_HOST_LABELS,
        options={"auto": True},
        launch_audit_turn=_launch_with_verdict,
        mint_run_dir=lambda r: (
            "run-20261229T170000Z-701",
            r / ".aw" / "records" / "runs" / "run-20261229T170000Z-701",
        ),
    )
    assert rc_ok == 0
    assert len(prelaunch_seen) == 1
    st_ok = json.loads(
        (
            repo
            / ".aw"
            / "records"
            / "runs"
            / "run-20261229T170000Z-701"
            / "state.json"
        ).read_text(encoding="utf-8")
    )
    assert st_ok["queue"][0]["attempts"][0]["ended_at"]
    aud_turns = _read_turn_events(repo, exec_id6)
    assert len(aud_turns) == 1
    assert aud_turns[0]["turn_role"] == "audit"
    assert aud_turns[0]["outcome"] == "succeeded"
    assert aud_turns[0]["actor"] == {"tool": "agy_runipd"}
    assert "model" not in aud_turns[0]["actor"]
    _check_meta_log_append_gate_for_last_commit(repo, exec_id6)

    # 2. No-verdict path (exit 1) -> STILL records op: turn BEFORE returning 1!
    def _launch_no_verdict(
        _st: dict[str, Any],
        rd: Path,
        it: dict[str, Any],
        _plan_p: Path,
        _prompt_p: Path,
        _wd: str | None,
    ) -> tuple[int, str | None, Path, list[str]]:
        lp = rd / "sessions" / f"01-{it['id6']}-attempt-1-audit.jsonl"
        _write_oc_session_log(lp, item_marker=None)
        return 1, "sess-aud-2", lp, ["kiro"]

    rc_no = runner_shared.handle_audit_command(
        args_ok,
        labels=runner_shared.KIRO_HOST_LABELS,
        options={"auto": True},
        launch_audit_turn=_launch_no_verdict,
        mint_run_dir=lambda r: (
            "run-20261229T170500Z-702",
            r / ".aw" / "records" / "runs" / "run-20261229T170500Z-702",
        ),
    )
    assert rc_no == 1
    aud_turns_2 = _read_turn_events(repo, exec_id6)
    assert len(aud_turns_2) == 2
    assert aud_turns_2[1]["run_id"] == "run-20261229T170500Z-702"
    assert aud_turns_2[1]["turn_role"] == "audit"
    assert aud_turns_2[1]["outcome"] == "failed"
    assert aud_turns_2[1]["actor"] == {"tool": "kiro_runipd"}
    assert "model" not in aud_turns_2[1]["actor"]
    _check_meta_log_append_gate_for_last_commit(repo, exec_id6)


# --------------------------------------------------------------------------------------
# 9. aw <host> run resume crash import across 4 hosts + Kiro fresh-session (E-05e / V-04)
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "host_mod,host_labels,expected_driver_label",
    [
        (oc_runner, runner_shared.OC_HOST_LABELS, "opencode"),
        (agy_runner, runner_shared.AGY_HOST_LABELS, "antigravity"),
        (kiro_runner, runner_shared.KIRO_HOST_LABELS, "kiro"),
        (codex_runner, runner_shared.CODEX_HOST_LABELS, "codex"),
    ],
)
def test_resume_crash_import_across_all_four_hosts_and_driver_label_preserved(
    tmp_path: Path,
    host_mod: Any,
    host_labels: runner_shared.HostLabels,
    expected_driver_label: str,
) -> None:
    # Confirm HostQueueBinding.driver_label is preserved unchanged.
    binding = host_mod._build_host_queue_binding()
    assert binding.driver_label == expected_driver_label
    assert binding.host_labels.id == host_labels.id

    repo = _init_repo(tmp_path / f"repo-res-{host_labels.id}")
    id6 = "res001"
    plan_p = _add_plan(repo, id6, setid="resset")
    run_id = f"run-20261229T180000Z-{host_labels.id}"
    run_dir = _make_run_dir(repo, run_id)

    # Simulate a crashed run with a cut-off session log and no recorded op: turn yet.
    sess_log = run_dir / "sessions" / f"01-{id6}-attempt-1.jsonl"
    _write_oc_session_log(sess_log, item_marker="E-01")
    item: dict[str, Any] = {
        "position": 1,
        "id6": id6,
        "setid": "resset",
        "action": "execute",
        "status": "running",
        "configured_file": str(plan_p.relative_to(repo)),
        "attempts": [
            {
                "number": 1,
                "started_at": "2026-12-29T18:00:00Z",
                "log": str(sess_log),
                "turn_dispatches": [
                    {
                        "dispatch_ordinal": 1,
                        "log_suffix": "",
                        "turn_role": "execute",
                        "turn_index": 1,
                        "log_path": str(sess_log),
                        "started_at": "2026-12-29T18:00:00Z",
                        "item_position": 1,
                        "attempt": 1,
                    }
                ],
            }
        ],
    }
    state = _make_state(repo, run_id, item, labels=host_labels)
    (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")

    order_log: list[str] = []
    real_import = turn_recording.import_turns_for_run

    def _spy_import(
        repo_arg: Path, run_dir_arg: Path, **kw: Any
    ) -> turn_recording.TurnImportReport:
        assert kw.get("actor_tool") == host_labels.id
        assert kw.get("skip_live_check") is True
        order_log.append("import")
        return real_import(repo_arg, run_dir_arg, **kw)

    def _stub_run_queue(*_a: Any, **_kw: Any) -> int:
        # Must already have imported the cut-off turn BEFORE launching new turns!
        assert len(_read_turn_events(repo, id6)) == 1
        order_log.append("run_queue")
        return 0

    from agent_workflows import host_sandbox_profile as _hsp

    ctx_patches = [
        mock.patch.object(
            turn_recording, "import_turns_for_run", side_effect=_spy_import
        ),
        mock.patch.object(host_mod, "run_queue", side_effect=_stub_run_queue),
        mock.patch.object(host_mod, "install_stop_triggers"),
    ]
    if host_mod is kiro_runner:
        ctx_patches.append(
            mock.patch.object(
                kiro_runner,
                "preflight_kiro_qualification",
                return_value=(_hsp.HostSandboxCapabilities(), None),
            )
        )
    import contextlib as _ctxlib

    with _ctxlib.ExitStack() as stack:
        for p in ctx_patches:
            stack.enter_context(p)
        rc1 = host_mod.main(["resume", run_id, "--repo", str(repo)])
        # Second resume must be strictly idempotent (zero duplicate turns).
        rc2 = host_mod.main(["resume", run_id, "--repo", str(repo)])

    assert rc1 == 0 and rc2 == 0
    assert order_log == ["import", "run_queue", "import", "run_queue"]
    turns = _read_turn_events(repo, id6)
    assert len(turns) == 1
    assert turns[0]["outcome"] == "interrupted"
    assert turns[0]["actor"] == {"tool": host_labels.id}
    assert "model" not in turns[0]["actor"]


def test_kiro_internal_fresh_session_retry_records_and_emits_both_turns(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path / "repo-kiro-fs")
    id6 = "kfs001"
    plan_p = _add_plan(repo, id6, setid="kfsset", status="to-review")
    run_id = "run-20261229T190000Z-801"
    run_dir = _make_run_dir(repo, run_id)

    item: dict[str, Any] = {
        "position": 1,
        "id6": id6,
        "setid": "kfsset",
        "action": "review",
        "status": "queued",
        "configured_file": str(plan_p.relative_to(repo)),
        "attempts": [],
    }
    state = _make_state(
        repo,
        run_id,
        item,
        labels=runner_shared.KIRO_HOST_LABELS,
        options={"review_mode": "single", "isolate_worktree": False},
    )
    state[runner_shared.REVIEW_SWEEP_SESSION_KEY] = "stale-kiro-sid"
    state["review_sweep_session_host"] = "kiro"
    state["set_sessions"] = {"kfsset": "stale-kiro-sid"}
    (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")

    kiro_calls: list[dict[str, Any]] = []

    def _fake_kiro_turn(
        st: dict[str, Any],
        rd: Path,
        it: dict[str, Any],
        prompt_path: Path,
        attempt_no: int,
        *,
        session_id: str | None = None,
        log_suffix: str = "",
        **_kw: Any,
    ) -> tuple[int, str | None, Path, list[str]]:
        kiro_calls.append({"session_id": session_id, "log_suffix": log_suffix})
        lp = runner_shared.attempt_log_path(rd, it, attempt_no, suffix=log_suffix)
        if log_suffix == "":
            # First turn fails with stale resumed session.
            _write_oc_session_log(lp, item_marker=None, tokens_in=50, tokens_out=10)
            it["last_kiro_classification"] = {
                "ok": False,
                "classification": "run_error",
                "error_code": "session_not_found",
                "error_message": "Session not found: stale-kiro-sid",
            }
            return 1, None, lp, ["kiro-cli"]
        # Second turn (fresh-session) succeeds!
        _write_oc_session_log(lp, item_marker=None, tokens_in=200, tokens_out=80)
        it["last_kiro_classification"] = {"ok": True, "classification": "ok"}
        out_p = rd / "outcomes" / f"01-{id6}.json"
        out_p.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "run_id": run_id,
                    "position": 1,
                    "id6": id6,
                    "setid": "kfsset",
                    "disposition": "reviewed",
                    "summary": "reviewed on fresh session",
                    "pushed": False,
                }
            ),
            encoding="utf-8",
        )
        return 0, "fresh-kiro-sid", lp, ["kiro-cli"]

    with (
        mock.patch.object(kiro_runner, "run_kiro_turn", side_effect=_fake_kiro_turn),
        mock.patch.object(runner_shared, "assert_child_tool_identity"),
        mock.patch.object(
            runner_shared, "commit_review_shared_output", return_value=(None, ())
        ),
    ):
        binding = kiro_runner._build_host_queue_binding()
        runner_shared.execute_item_core(
            run_dir,
            state,
            item,
            recovery=False,
            binding=binding,
            run_suite_check=lambda _r, _rid: None,
            process_backlog_close=lambda *_a, **_kw: None,
        )

    assert [c["log_suffix"] for c in kiro_calls] == ["", "fresh-session"]
    dispatches = item["attempts"][0]["turn_dispatches"]
    assert [
        (d["log_suffix"], d["turn_role"], d["turn_index"], d["outcome"])
        for d in dispatches
    ] == [
        ("", "review", 1, "failed"),
        ("fresh-session", "review", 2, "succeeded"),
    ]

    turns = _read_turn_events(repo, id6)
    assert [
        (t["turn_role"], t["turn_index"], t["outcome"], t["actor"]["tool"])
        for t in turns
    ] == [
        ("review", 1, "failed", "kiro_runipd"),
        ("review", 2, "succeeded", "kiro_runipd"),
    ]
    # Confirm run_index._extract_turn_steps aligns turn_index 1 and 2 identically.
    steps = run_index._extract_turn_steps(
        run_dir,
        run_id,
        state,
        repo,
        run_dir.parent,
        privacy_ctx=run_index.build_privacy_context(repo, run_dir.parent),
    )
    assert sorted({(r["turn_role"], r["turn_index"]) for r in steps}) == [
        ("review", 1),
        ("review", 2),
    ]
