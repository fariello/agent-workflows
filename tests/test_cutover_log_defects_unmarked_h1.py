"""Core behavioral regression tests for the five unmarked-tier cutover defects (IPD 80vax-jod12).

Covers backlog items:
- 63did-nij88: status_set approval set on same-status approved updates and artifact_meta.replay
  readiness unset on to-review -> draft transitions (while non-backward unset stays refused).
- 58dex-gem28: runner_shared.run_review_sequence bounded single restart on both r_err and disp_err
  without re-copying prior-attempt resume state.
- 57nor-yoh78: runner_shared.spec_edit_record, record_item_spec_edits, and spec_edit_summary reading
  log-backed scope_paths with legacy text fallback and missing-file fail-soft.
- 61gof-wow91: check_engine.check_staged_illegal_backlog_transition inspecting staged meta logs,
  deduplicating meta+markdown, and preserving all five Refusals-to-Refuse.
- 49fun-kap86: check_engine._item_graduated_date and _spec_implementing_date reading op == "create"
  status dates with observed_day precedence for pre-cutover grandfathering.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from agent_workflows import (
    artifact_meta as meta,
    check_engine,
    doctor,
    engine,
    placement_switch,
    review_rereview,
    runner_shared,
)
from tests import support
from tests.support import run_cli_inproc
from tests.record_builder import RecordBuilder


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_log_repo(
    tmp_path: Path,
    *,
    name: str = "repo",
    with_git: bool = False,
    cutover_dates: dict[str, str] | None = None,
) -> Path:
    repo = tmp_path / name
    for sub in (
        ".aw/config",
        ".aw/state",
        ".aw/records/meta",
        ".aw/records/plans/pending",
        ".aw/records/plans/executed",
        ".aw/records/specs",
        ".aw/records/backlog/open",
        ".aw/records/backlog/graduated",
        ".aw/records/backlog/blocked",
        ".aw/records/backlog/done",
        ".aw/records/backlog/parked",
        ".aw/records/reviews",
    ):
        (repo / sub).mkdir(parents=True, exist_ok=True)
    cfg: dict[str, Any] = {
        "metadata_schema": 2,
        "records_backend": "repository",
        "placements": {"records": "target-tracked"},
    }
    if cutover_dates:
        cfg["cutovers"] = dict(cutover_dates)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps(cfg) + "\n",
        encoding="utf-8",
    )
    if with_git:
        support.clone_template_git_repo(repo, with_commit=False)
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "init")
    return repo


def _append_raw_log_line(repo: Path, id6: str, event: dict[str, Any]) -> Path:
    log_path = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    existing = [
        ln for ln in log_path.read_text(encoding="utf-8").splitlines() if ln.strip()
    ]
    last = json.loads(existing[-1]) if existing else {}
    ev = dict(event)
    ev.setdefault("v", 1)
    ev.setdefault("seq", int(last.get("seq", 0)) + 1)
    ev.setdefault("append", int(last.get("append", 0)) + 1)
    ev.setdefault("at", "2026-11-28T12:00:00Z")
    ev.setdefault("actor", {"tool": "test"})
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(ev, separators=(",", ":")) + "\n")
    return log_path


def _write_direct_create_log(
    repo: Path,
    *,
    id6: str,
    record_type: str,
    rel_doc_path: str,
    status: str,
    at: str,
    observed_day: str | None = None,
    extra_fields: dict[str, Any] | None = None,
) -> Path:
    doc_path = repo / ".aw" / "records" / rel_doc_path
    doc_path.parent.mkdir(parents=True, exist_ok=True)
    mirror = meta.render_in_file_mirror(id6, record_type, status)
    doc_path.write_text(
        f"{mirror}# Direct {record_type} {id6}\n\nBody.\n", encoding="utf-8"
    )
    fields: dict[str, Any] = {
        "id": id6,
        "type": record_type,
        "status": status,
        "title": f"Direct {id6}",
    }
    if extra_fields:
        fields.update(extra_fields)
    ev: dict[str, Any] = {
        "v": 1,
        "seq": 1,
        "append": 1,
        "at": at,
        "actor": {"tool": "test"},
        "op": "create",
        "path": rel_doc_path,
        "fields": fields,
    }
    if observed_day is not None:
        ev["observed_day"] = observed_day
    log_path = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    log_path.write_text(json.dumps(ev, separators=(",", ":")) + "\n", encoding="utf-8")
    return doc_path


# ---------------------------------------------------------------------------
# Defect 1: 63did-nij88 (status_set approval + artifact_meta.replay readiness)
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_mquirg_same_status_approved_update_succeeds(tmp_path: Path) -> None:
    """Same-status `aw ipd set approved --priority high` does not emit `set approval`."""
    repo = _init_log_repo(tmp_path, name="mquirg_same")
    RecordBuilder(repo).plan(
        id6="mq0001",
        set="demo",
        order=1,
        title="Already approved without approval field",
        status="approved",
        priority="medium",
        work_kind="bug",
        when="2026-11-28",
        approval=None,
    )
    ctx = meta.legacy_context(repo)
    assert meta.read("mq0001", project_context=ctx).fields.get("approval") is None

    res = run_cli_inproc(
        [
            "ipd",
            "set",
            "approved",
            "mq0001",
            "--priority",
            "high",
            "--yes",
            "--no-commit",
        ],
        cwd=repo,
    )
    assert res.returncode == 0, f"stderr={res.stderr}\nstdout={res.stdout}"
    st = meta.read("mq0001", project_context=ctx)
    assert st.status == "approved"
    assert st.fields.get("priority") == "high"
    assert st.fields.get("approval") is None


@pytest.mark.core
def test_mquirg_non_backward_unset_readiness_still_refused(tmp_path: Path) -> None:
    """Non-backward `unset readiness` (standalone, forward, or same-status) remains refused."""
    records_root = tmp_path / "records"
    records_root.mkdir()
    base_create = {
        "v": 1,
        "seq": 1,
        "append": 1,
        "at": "2026-11-28T00:00:00Z",
        "actor": {"tool": "test"},
        "op": "create",
        "path": "plans/pending/20261128-demo-01-mq0003-test.ipd.md",
        "fields": {"id": "mq0003", "type": "ipd", "status": "draft", "title": "Test"},
    }
    # 1. Standalone unset readiness with no transition
    standalone_lines = [
        json.dumps(base_create) + "\n",
        json.dumps(
            {
                "v": 1,
                "seq": 2,
                "append": 2,
                "at": "2026-11-28T00:01:00Z",
                "actor": {"tool": "test"},
                "op": "unset",
                "fields": ["readiness"],
            }
        )
        + "\n",
    ]
    with pytest.raises(
        ValueError, match="refuse unset of 'readiness' outside backward transition"
    ):
        meta.replay("mq0003", "ipd", standalone_lines, records_root=records_root)

    # 2. Forward draft -> to-review with unset readiness
    forward_lines = [
        json.dumps(base_create) + "\n",
        json.dumps(
            {
                "v": 1,
                "seq": 2,
                "append": 2,
                "at": "2026-11-28T00:01:00Z",
                "actor": {"tool": "test"},
                "op": "transition",
                "from": "draft",
                "to": "to-review",
            }
        )
        + "\n",
        json.dumps(
            {
                "v": 1,
                "seq": 3,
                "append": 2,
                "at": "2026-11-28T00:01:00Z",
                "actor": {"tool": "test"},
                "op": "unset",
                "fields": ["readiness"],
            }
        )
        + "\n",
    ]
    with pytest.raises(
        ValueError, match="refuse unset of 'readiness' outside backward transition"
    ):
        meta.replay("mq0003", "ipd", forward_lines, records_root=records_root)

    # 3. Same-status to-review -> to-review with unset readiness
    to_review_create = {
        **base_create,
        "fields": {**base_create["fields"], "status": "to-review"},
    }
    same_status_lines = [
        json.dumps(to_review_create) + "\n",
        json.dumps(
            {
                "v": 1,
                "seq": 2,
                "append": 2,
                "at": "2026-11-28T00:01:00Z",
                "actor": {"tool": "test"},
                "op": "unset",
                "fields": ["readiness"],
            }
        )
        + "\n",
    ]
    with pytest.raises(
        ValueError, match="refuse unset of 'readiness' outside backward transition"
    ):
        meta.replay("mq0003", "ipd", same_status_lines, records_root=records_root)


# ---------------------------------------------------------------------------
# Defect 2: 58dex-gem28 (run_review_sequence bounded single restart on r_err & disp_err)
# ---------------------------------------------------------------------------


def _make_review_plan(repo: Path, id6: str) -> Path:
    body = (
        "## Goal\n\nVerify bounded review restart.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "- [ ] E-01 Perform work\n"
        "  - Depends on: none\n"
        "  - Expected outcome: work done\n"
        "  - Execution state: pending\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: test passes\n"
        "  - Result: pending\n"
    )
    p = RecordBuilder(repo).plan(
        id6=id6,
        set="revset",
        order=1,
        title="Review recovery plan",
        status="to-review",
        plan_role="child",
        scope_paths="README.md",
        item_dependencies="none",
        priority="medium",
        work_kind="bug",
        when="2026-11-28",
        body=body,
    )
    assert isinstance(p, Path)
    return p


def _write_complete_review_record(repo: Path, subject_id6: str) -> Path:
    lines = [
        "### Proofreading",
        "",
        "| Location | Old text | New text | Reason |",
        "|---|---|---|---|",
        "| Goal | old goal | new goal | clarification |",
        "",
        "| Id | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |",
        "|---|---|---|---|---|---|",
        "| P-01 | Goal | none | none | none | medium |",
        "",
        "### Step T",
        "",
        "- Checked: tier questions",
        "1. names spec: no",
        "2. e-items: 1",
        "3. task groups: 0",
        "4. exceeds size: no",
        "5. scope paths: none",
        "",
    ]
    for s in ("R1", "R2", "R3", "R4", "S5", "S6"):
        lines.extend(
            [
                f"### Step {s}",
                "",
                f"- Checked: step {s} requirements",
                "- Result: no findings",
                "",
            ]
        )
    base = str(
        RecordBuilder().review(
            subject=subject_id6,
            reviewed_at="2026-11-28",
            reviewer="test-agent",
            verdict="APPROVE",
            text_only=True,
        )
    )
    rev_path = (
        repo
        / ".aw"
        / "records"
        / "reviews"
        / f"20261128-revset-01-{subject_id6}-review.review.md"
    )
    rev_path.parent.mkdir(parents=True, exist_ok=True)
    rev_path.write_text(
        base.rstrip("\n") + "\n\n" + "\n".join(lines) + "\n", encoding="utf-8"
    )
    return rev_path


def test_vmkwi7_rereview_resume_exception_restarts_once_then_fails_incomplete(
    tmp_path: Path,
) -> None:
    """Resumed pass-2 re-review exception restarts at most once from prompt 1, then fails incomplete."""
    repo = _init_log_repo(tmp_path, name="vmkwi7_rerr", with_git=True)
    plan_path = _make_review_plan(repo, "rp0002")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "seed plan")

    run_dir = repo / ".aw" / "state" / "runs" / "run-58dex-gem28-rerr"
    (run_dir / "sessions").mkdir(parents=True, exist_ok=True)
    snap_dir = run_dir / "snapshots"
    snap_dir.mkdir(parents=True, exist_ok=True)
    plan_text = plan_path.read_text(encoding="utf-8")
    plan_sha = hashlib.sha256(plan_text.encode("utf-8")).hexdigest()
    (snap_dir / f"{plan_sha}.plan.md").write_text(plan_text, encoding="utf-8")

    prior_attempt: dict[str, Any] = {
        "number": 1,
        "session_id": "ses-prior-p2",
        "review_steps": [
            {
                "invocation": "inv-1",
                "pass": 1,
                "prompt": 4,
                "checks": ["S5", "S6"],
                "plan_sha256": plan_sha,
                "session_id": "ses-prior-p2",
                "reasked": False,
                "log": str(run_dir / "sessions" / "p1.jsonl"),
            }
        ],
        "review_tier": "standard",
        "review_tier_answers": {"stale_key": "yes"},
        "review_tier_facts": {"stale_fact": 1},
        "rereview": {
            "pass": 2,
            "pass_start_sha256": plan_sha,
            "reasons": ["E/V changed"],
            "after_r_sha256": None,
        },
    }
    current_attempt: dict[str, Any] = {"number": 2}
    item: dict[str, Any] = {
        "position": 1,
        "id6": "rp0002",
        "setid": "revset",
        "configured_file": str(plan_path.relative_to(repo)),
        "artifact_type": "ipd",
        "action": "review",
        "status": "queued",
        "attempts": [prior_attempt, current_attempt],
    }
    state: dict[str, Any] = {
        "run_id": "run-58dex-gem28-rerr",
        "repo": str(repo),
        "options": {"action": "review", "review_mode": "steps", "quick_ok": True},
        "queue": [item],
    }

    spawn_calls: list[str] = []
    rereview_calls = 0

    def fake_spawn(
        p_path: Path,
        work_dir: str | None,
        tracker: Any,
        plan_p: Path,
        att_no: int,
        sess: str | None,
        use_cont: bool,
    ) -> tuple[int, str | None, Path, list[str]]:
        spawn_calls.append(p_path.name)
        _write_complete_review_record(repo, "rp0002")
        lp = run_dir / "sessions" / f"spawn-{len(spawn_calls)}.jsonl"
        lp.write_text("Proofreading clean.\nAW-TIER: standard\n", encoding="utf-8")
        return 0, f"ses-fresh-{len(spawn_calls)}", lp, ["fake-spawn"]

    def fake_raw_launcher(
        *args: Any, **kwargs: Any
    ) -> tuple[int, str, Path, list[str]]:
        lp = run_dir / "sessions" / f"step-{kwargs.get('log_suffix', 'x')}.jsonl"
        lp.write_text("AW-REVIEW: DONE\n", encoding="utf-8")
        return 0, kwargs.get("resume_session") or "ses-fresh-1", lp, ["fake-step"]

    def failing_rereview(*args: Any, **kwargs: Any) -> Any:
        nonlocal rereview_calls
        rereview_calls += 1
        if rereview_calls > 4:
            raise AssertionError("infinite recursion detected in run_review_sequence")
        raise RuntimeError(f"rereview-crash-{rereview_calls}")

    with (
        mock.patch.object(
            review_rereview, "run_rereview_loop", side_effect=failing_rereview
        ),
        mock.patch.object(
            runner_shared,
            "run_review_sequence",
            wraps=runner_shared.run_review_sequence,
        ) as wrapped_seq,
    ):
        rc, _sid, _log, _argv = runner_shared.run_review_sequence(
            run_dir / "initial-prompt.md",
            str(repo),
            None,
            plan_path,
            2,
            None,
            False,
            state=state,
            item=item,
            run_dir=run_dir,
            repo=repo,
            host_labels=runner_shared.OC_HOST_LABELS,
            spawn_executor=fake_spawn,
            raw_launcher=fake_raw_launcher,
            save_state=lambda rd, st: None,
            append_jsonl=lambda *a, **k: None,
            pal=runner_shared.Palette(enabled=False),
            attempt=current_attempt,
        )

    assert rc == 1
    assert wrapped_seq.call_count == 2
    assert len(spawn_calls) == 1
    assert rereview_calls == 2
    assert current_attempt.get("review_outcome") == "incomplete"
    assert item.get("status") == "fail-gate"
    assert "rereview" not in current_attempt
    assert "stale_key" not in (current_attempt.get("review_tier_answers") or {})
    assert "stale_fact" not in (current_attempt.get("review_tier_facts") or {})
    # Prior attempt history remains intact (not mutated), yet was not re-copied on restart
    assert prior_attempt["rereview"]["pass"] == 2


def test_vmkwi7_dispatch_resume_exception_restarts_once_then_fails_incomplete(
    tmp_path: Path,
) -> None:
    """Resumed step-dispatch exception restarts at most once from prompt 1, then fails incomplete."""
    repo = _init_log_repo(tmp_path, name="vmkwi7_disperr", with_git=True)
    plan_path = _make_review_plan(repo, "rp0003")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "seed plan")

    run_dir = repo / ".aw" / "state" / "runs" / "run-58dex-gem28-disperr"
    (run_dir / "sessions").mkdir(parents=True, exist_ok=True)
    snap_dir = run_dir / "snapshots"
    snap_dir.mkdir(parents=True, exist_ok=True)
    plan_text = plan_path.read_text(encoding="utf-8")
    plan_sha = hashlib.sha256(plan_text.encode("utf-8")).hexdigest()
    (snap_dir / f"{plan_sha}.plan.md").write_text(plan_text, encoding="utf-8")

    prior_attempt: dict[str, Any] = {
        "number": 1,
        "session_id": "ses-old",
        "review_steps": [
            {
                "invocation": "inv-1",
                "pass": 1,
                "prompt": 1,
                "checks": ["P", "T"],
                "plan_sha256": plan_sha,
                "session_id": "ses-old",
                "reasked": False,
                "log": str(run_dir / "sessions" / "s1.jsonl"),
            }
        ],
        "review_tier": "standard",
        "review_tier_answers": {"stale_key": "yes"},
        "review_tier_facts": {"stale_fact": 1},
    }
    current_attempt: dict[str, Any] = {"number": 2}
    item: dict[str, Any] = {
        "position": 1,
        "id6": "rp0003",
        "setid": "revset",
        "configured_file": str(plan_path.relative_to(repo)),
        "artifact_type": "ipd",
        "action": "review",
        "status": "queued",
        "attempts": [prior_attempt, current_attempt],
    }
    state: dict[str, Any] = {
        "run_id": "run-58dex-gem28-disperr",
        "repo": str(repo),
        "options": {"action": "review", "review_mode": "steps"},
        "queue": [item],
    }

    spawn_calls: list[str] = []
    dispatch_calls = 0

    def fake_spawn(
        p_path: Path,
        work_dir: str | None,
        tracker: Any,
        plan_p: Path,
        att_no: int,
        sess: str | None,
        use_cont: bool,
    ) -> tuple[int, str | None, Path, list[str]]:
        spawn_calls.append(p_path.name)
        _write_complete_review_record(repo, "rp0003")
        lp = run_dir / "sessions" / f"spawn-{len(spawn_calls)}.jsonl"
        lp.write_text("Proofreading clean.\nAW-TIER: standard\n", encoding="utf-8")
        return 0, f"ses-fresh-{len(spawn_calls)}", lp, ["fake-spawn"]

    def failing_raw_launcher(*args: Any, **kwargs: Any) -> Any:
        nonlocal dispatch_calls
        dispatch_calls += 1
        if dispatch_calls > 4:
            raise AssertionError("infinite recursion detected on disp_err")
        raise RuntimeError(f"session-gone-{dispatch_calls}")

    with mock.patch.object(
        runner_shared,
        "run_review_sequence",
        wraps=runner_shared.run_review_sequence,
    ) as wrapped_seq:
        rc, _sid, _log, _argv = runner_shared.run_review_sequence(
            run_dir / "initial-prompt.md",
            str(repo),
            None,
            plan_path,
            2,
            None,
            False,
            state=state,
            item=item,
            run_dir=run_dir,
            repo=repo,
            host_labels=runner_shared.OC_HOST_LABELS,
            spawn_executor=fake_spawn,
            raw_launcher=failing_raw_launcher,
            save_state=lambda rd, st: None,
            append_jsonl=lambda *a, **k: None,
            pal=runner_shared.Palette(enabled=False),
            attempt=current_attempt,
        )

    assert rc == 1
    assert wrapped_seq.call_count == 2
    assert len(spawn_calls) == 1
    assert dispatch_calls == 2
    assert current_attempt.get("review_outcome") == "incomplete"
    assert item.get("status") == "fail-gate"
    assert "stale_key" not in (current_attempt.get("review_tier_answers") or {})
    assert "stale_fact" not in (current_attempt.get("review_tier_facts") or {})
    assert "rereview" not in current_attempt


# ---------------------------------------------------------------------------
# Defect 3: 57nor-yoh78 (spec_edit_record, record_item_spec_edits, spec_edit_summary)
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_1aoth6_spec_edit_summary_log_backed_legacy_fallback_and_missing_failsoft(
    tmp_path: Path,
) -> None:
    """spec_edit_summary handles log-backed plans, legacy reconciliation, bullet fallback, and missing files."""
    repo = _init_log_repo(tmp_path, name="aoth6_sum")
    spec_a = ".aw/records/specs/20261128-sp0002-01-sp0002-alpha.spec.md"
    spec_b = ".aw/records/specs/20261128-sp0003-01-sp0003-beta.spec.md"
    spec_legacy = ".aw/records/specs/20261128-sp0004-01-sp0004-legacy.spec.md"

    plan_a = RecordBuilder(repo).plan(
        id6="pl0002",
        set="demo",
        order=1,
        title="Log plan A",
        status="approved",
        scope_paths=spec_a,
        when="2026-11-28",
    )
    plan_b = RecordBuilder(repo).plan(
        id6="pl0003",
        set="demo",
        order=2,
        title="Log plan B legacy reconciliation",
        status="approved",
        scope_paths=spec_b,
        when="2026-11-28",
    )
    assert isinstance(plan_a, Path) and isinstance(plan_b, Path)

    # Legacy bullet-only plan with NO companion metadata log
    legacy_plan = (
        repo
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / "20261128-demo-03-pl0004-legacy-bullet.ipd.md"
    )
    legacy_plan.write_text(
        f"# IPD: Legacy bullet plan\n\n- Id: pl0004\n- Status: approved\n- Scope-Paths: {spec_legacy}\n",
        encoding="utf-8",
    )

    item_a: dict[str, Any] = {
        "id6": "pl0002",
        "setid": "demo",
        "configured_file": str(plan_a.relative_to(repo)),
    }
    runner_shared.record_item_spec_edits(
        repo,
        plan_a,
        item_a,
        reconcile=lambda r, p: ({"agent_workflows/x.py": "ok"}, {}),
    )

    item_b_legacy_reconcil: dict[str, Any] = {
        "id6": "pl0003",
        "setid": "demo",
        "configured_file": str(plan_b.relative_to(repo)),
        "spec_edits_reconciliation": {"refused": False, "reasons": {}, "acks": {}},
    }
    item_c_bullet_only: dict[str, Any] = {
        "id6": "pl0004",
        "setid": "demo",
        "configured_file": str(legacy_plan.relative_to(repo)),
        "spec_edits_reconciliation": {"refused": False, "reasons": {}, "acks": {}},
    }
    item_d_missing: dict[str, Any] = {
        "id6": "pl0005",
        "setid": "demo",
        "configured_file": ".aw/records/plans/pending/20261128-demo-04-pl0005-missing.ipd.md",
    }

    summary = runner_shared.spec_edit_summary(
        repo,
        {
            "queue": [
                item_a,
                item_b_legacy_reconcil,
                item_c_bullet_only,
                item_d_missing,
            ]
        },
    )

    assert summary["declared"]["pl0002"] == [spec_a]
    assert summary["declared"]["pl0003"] == [spec_b]
    assert summary["declared"]["pl0004"] == [spec_legacy]
    assert "pl0005" not in summary["declared"]
    assert summary["not_finalized"] == ["pl0005"]

    reconciled_by_id = {entry["id6"]: entry for entry in summary["reconciled"]}
    assert reconciled_by_id["pl0002"]["declared"] == [spec_a]
    assert reconciled_by_id["pl0003"]["declared"] == [spec_b]
    assert reconciled_by_id["pl0004"]["declared"] == [spec_legacy]

    # Legacy text fallback when spec_edit_record is called without repo/meta_state
    rec_no_repo = runner_shared.spec_edit_record(
        legacy_plan, {}, {}, state=runner_shared.SPEC_RECONCILED
    )
    assert rec_no_repo["declared"] == [spec_legacy]

    # Missing file fail-soft in spec_edit_record with repo
    rec_missing = runner_shared.spec_edit_record(
        repo / ".aw" / "records" / "plans" / "pending" / "does-not-exist.ipd.md",
        {},
        {},
        state=runner_shared.SPEC_NOT_FINALIZED,
        repo=repo,
    )
    assert rec_missing["declared"] == []


# ---------------------------------------------------------------------------
# Defect 4: 61gof-wow91 (check_staged_illegal_backlog_transition log-aware)
# ---------------------------------------------------------------------------


def test_jxfxhu_skips_non_backlog_new_deleted_and_unknown_status(
    tmp_path: Path,
) -> None:
    """Non-backlog logs, newly added items, deleted items, and unknown target statuses are skipped."""
    repo = _init_log_repo(tmp_path, name="jxfxhu_guards", with_git=True)
    # Seed: (a) executed IPD, (b) draft spec, (c) done backlog for unknown-status, (d) open backlog for delete
    RecordBuilder(repo).plan(
        id6="ip1001",
        set="demo",
        order=1,
        title="Executed plan",
        status="executed",
        disposition="executed",
        when="2026-10-01",
    )
    RecordBuilder(repo).spec(
        id6="sp1001",
        set="demo",
        title="Draft spec",
        status="draft",
        when="2026-10-01",
    )
    RecordBuilder(repo).backlog(
        id6="bk1004",
        set="demo",
        status="done",
        summary="Unknown target status test",
        priority="low",
        work_kind="chore",
        when="2026-10-01",
    )
    bk_del = RecordBuilder(repo).backlog(
        id6="bk1003",
        set="demo",
        status="open",
        summary="To be deleted",
        priority="low",
        work_kind="chore",
        when="2026-10-01",
    )
    assert isinstance(bk_del, Path)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "seed fixtures")

    # 1. Stage illegal transitions on non-backlog logs (ipd and spec)
    ip_log = _append_raw_log_line(
        repo, "ip1001", {"op": "transition", "from": "executed", "to": "draft"}
    )
    sp_log = _append_raw_log_line(
        repo, "sp1001", {"op": "transition", "from": "draft", "to": "implemented"}
    )
    _git(repo, "add", str(ip_log.relative_to(repo)), str(sp_log.relative_to(repo)))

    # 2. Stage a newly created backlog item (Refusal-to-Refuse 1)
    bk_new = RecordBuilder(repo).backlog(
        id6="bk1002",
        set="demo",
        status="done",
        summary="Newly created done item",
        priority="low",
        work_kind="chore",
        when="2026-10-02",
    )
    assert isinstance(bk_new, Path)
    _git(repo, "add", str(bk_new.relative_to(repo)), ".aw/records/meta/bk1002.jsonl")

    # 3. Stage deletion of existing backlog item (Refusal-to-Refuse 2)
    _git(
        repo,
        "rm",
        "-q",
        str(bk_del.relative_to(repo)),
        ".aw/records/meta/bk1003.jsonl",
    )

    # 4. Stage illegal transition to unknown status vocabulary on existing backlog item (Refusal-to-Refuse 4)
    unk_log = _append_raw_log_line(
        repo, "bk1004", {"op": "transition", "from": "done", "to": "bogus"}
    )
    _git(repo, "add", str(unk_log.relative_to(repo)))

    findings = check_engine.check_staged_illegal_backlog_transition(repo)
    assert findings == []


# ---------------------------------------------------------------------------
# Consolidated cutover code-patch defects (from test_cutover_log_defects_four)
# ---------------------------------------------------------------------------


def _init_git_repo_with_quickstarts(
    tmp_path: Path,
    *,
    name: str = "qs_repo",
    agent_bytes: bytes | None = None,
    user_bytes: bytes | None = None,
) -> Path:
    repo = support.clone_template_git_repo(tmp_path / name, with_commit=False)
    (repo / ".aw").mkdir(parents=True, exist_ok=True)
    (repo / "README.md").write_text("seed\n", encoding="utf-8")
    (repo / engine.AGENT_QUICKSTART_PATH).write_bytes(
        engine._AGENT_QUICKSTART_TEMPLATE.encode("utf-8")
        if agent_bytes is None
        else agent_bytes
    )
    (repo / engine.QUICKSTART_PATH).write_bytes(
        engine._QUICKSTART_TEMPLATE.encode("utf-8")
        if user_bytes is None
        else user_bytes
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "seed quickstarts")
    return repo


@pytest.mark.core
def test_doctor_maps_aw_prompts_pending_to_legacy_with_zero_dangling_refs(
    tmp_path: Path,
) -> None:
    """55vob-tos68: .aw/records/prompts/pending/ maps to .agents/prompts/pending/ on legacy installs."""
    assert (
        doctor._map_aw_to_legacy(".aw/records/prompts/pending/")
        == ".agents/prompts/pending/"
    )

    repo = tmp_path / "legacy_repo"
    (repo / ".agents" / "prompts" / "pending").mkdir(parents=True)
    doc = repo / ".agents" / "prompts" / "README.md"
    content = "# Prompts\n\nPending prompts live in `.aw/records/prompts/pending/`.\n"
    doc.write_text(content, encoding="utf-8")

    findings = doctor._extract_dangling_references(
        repo,
        doc,
        content,
        layout="legacy",
    )
    dangling = [f for f in findings if f.code == "doctor.dangling-doc-reference"]
    assert dangling == []


@pytest.mark.core
def test_retire_footprint_target_preserves_edited_and_explicitly_preserved_quickstarts(
    tmp_path: Path,
) -> None:
    """39nig-buv76: user-edited quickstarts are preserved with PRESERVED action; preserve_set is honored."""
    edited_bytes = b"# Custom user quickstart\nDo not delete.\n"
    repo_edited = _init_git_repo_with_quickstarts(
        tmp_path,
        name="retire_edited",
        user_bytes=edited_bytes,
    )
    changed_edited: list[str] = []

    actions_edited = placement_switch.retire_footprint(
        repo_edited,
        side="target",
        use_git=True,
        changed_out=changed_edited,
    )

    assert not (repo_edited / engine.AGENT_QUICKSTART_PATH).exists()
    assert (repo_edited / engine.QUICKSTART_PATH).read_bytes() == edited_bytes
    assert _git(repo_edited, "ls-files", ".aw") == engine.QUICKSTART_PATH
    assert engine.AGENT_QUICKSTART_PATH in changed_edited
    assert engine.QUICKSTART_PATH not in changed_edited
    assert f"removed {engine.AGENT_QUICKSTART_PATH}" in actions_edited
    assert (
        f"PRESERVED {engine.QUICKSTART_PATH} (you edited it; left in place)"
        in actions_edited
    )

    repo_preserve = _init_git_repo_with_quickstarts(tmp_path, name="retire_preserve")
    changed_preserve: list[str] = []

    actions_preserve = placement_switch.retire_footprint(
        repo_preserve,
        side="target",
        use_git=True,
        preserve=(engine.AGENT_QUICKSTART_PATH,),
        changed_out=changed_preserve,
    )

    assert (repo_preserve / engine.AGENT_QUICKSTART_PATH).is_file()
    assert not (repo_preserve / engine.QUICKSTART_PATH).exists()
    assert _git(repo_preserve, "ls-files", ".aw") == engine.AGENT_QUICKSTART_PATH
    assert engine.AGENT_QUICKSTART_PATH not in changed_preserve
    assert engine.QUICKSTART_PATH in changed_preserve
    assert f"removed {engine.AGENT_QUICKSTART_PATH}" not in actions_preserve
    assert f"removed {engine.QUICKSTART_PATH}" in actions_preserve
