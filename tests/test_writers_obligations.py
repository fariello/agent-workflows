"""Behavioral writer-obligation tests for spec `45xew-rij49` Sections 4.1a and 4.4 (IPD 81qat-qiv71).

Covers `45xew-rij49` AC-15 (1)-(3), AC-14a (1)-(2), 4.1a K2 readiness and coverage writer
obligations, AC-21 Section 4.4a obligations, AC-24 (2) actor refusals, and AC-6 post-cutover
mirror + log git diff checks on `tmp_path` fixtures without reading production source.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import artifact_audit as audit
from agent_workflows import artifact_core as core
from agent_workflows import artifact_meta as meta
from agent_workflows import check_engine
from agent_workflows import cli
from agent_workflows import coverage_record as cov_rec
from agent_workflows import ipd_lifecycle as lifecycle
from agent_workflows import plan_readiness as pr
from agent_workflows import review_findings as rf
from tests import support
from tests.record_builder import RecordBuilder


DAY = "2030-01-02"


def _init_repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(
        ["git", "config", "user.email", "t@example.invalid"], cwd=root, check=True
    )
    subprocess.run(["git", "config", "user.name", "T"], cwd=root, check=True)
    (root / ".aw" / "records" / "plans" / "pending").mkdir(parents=True)
    (root / ".aw" / "records" / "reviews").mkdir(parents=True)
    (root / ".aw" / "state").mkdir(parents=True)
    return root


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _log_path(repo: Path, id6: str) -> Path:
    return repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"


def _write_plan(
    repo: Path,
    *,
    id6: str = "pl0001",
    readiness: str | None = "no-go",
    status: str = "reviewed",
    review_event: dict[str, Any] | None = None,
    include_default_review: bool = True,
) -> Path:
    fields: dict[str, Any] = {
        "status": status,
        "plan_role": "child",
        "title": f"Sample {id6}",
        "author": "tester",
        "set": "demo",
        "order": 1,
        "scope_paths": "agent_workflows/a.py",
        "item_dependencies": "none",
        "priority": "medium",
        "work_kind": "feature",
        "highest_e_allocated": "01",
    }
    events: list[dict[str, Any]] = []
    if review_event is not None:
        events.append(dict(review_event))
    elif include_default_review:
        ev: dict[str, Any] = {
            "op": "review",
            "round": 1,
            "review_kind": "gate",
            "verdict": "REVIEWED - OPEN QUESTIONS",
            "observed_day": "2026-09-09",
            "reviewer": "tester",
            "message": "/plan-review complete: REVIEWED - OPEN QUESTIONS; PR-001",
        }
        if readiness is not None:
            ev["readiness"] = readiness
        events.append(ev)
    elif readiness is not None:
        fields["readiness"] = readiness

    body = (
        f"# IPD: Sample {id6}\n\n"
        "## Goal\n\n"
        "Sample goal.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "- [ ] E-01 Sample step\n"
        "  - Depends on: none\n"
        "  - Expected outcome: done\n"
        "  - Execution state: pending\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: paste output\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n"
    )
    return RecordBuilder(repo).materialize(
        "ipd",
        id6=id6,
        fields=fields,
        body=body,
        destination=f"plans/pending/20261109-demo-01-{id6}-sample.ipd.md",
        events=events or None,
        overwrite=True,
    )


# --------------------------------------------------------------------------------------
# Readiness and review_kind obligations (45xew-rij49 AC-15 (1)-(2), AC-14a (1)-(2), 4.1a K2)
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_ac15_1_set_readiness_refused_alone_and_paired_with_review(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    plan = _write_plan(repo, readiness="no-go")
    log = _log_path(repo, "pl0001")
    ctx = meta.legacy_context(repo)
    before_digest = _sha256(plan)
    before_log = _sha256(log)

    with pytest.raises(ValueError, match="review-owned"):
        meta.append(
            "pl0001",
            [{"op": "set", "fields": {"readiness": "go"}}],
            actor={"tool": "aw set"},
            project_context=ctx,
        )
    assert _sha256(plan) == before_digest
    assert _sha256(log) == before_log

    with pytest.raises(ValueError, match="review-owned"):
        meta.append(
            "pl0001",
            [
                {
                    "op": "review",
                    "review_kind": "gate",
                    "round": 2,
                    "verdict": "APPROVE",
                },
                {"op": "set", "fields": {"readiness": "go"}},
            ],
            actor={"tool": "aw set"},
            project_context=ctx,
        )
    assert _sha256(plan) == before_digest
    assert _sha256(log) == before_log


@pytest.mark.core
def test_ac14a_1_and_2_review_kind_payload_refusals(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    plan = _write_plan(repo, readiness="no-go")
    log = _log_path(repo, "pl0001")
    ctx = meta.legacy_context(repo)
    before_digest = _sha256(plan)
    before_log = _sha256(log)

    # AC-14a (1): gate review carrying a refinement verdict is refused.
    with pytest.raises(ValueError, match="invalid gate verdict"):
        meta.append(
            "pl0001",
            [
                {
                    "op": "review",
                    "review_kind": "gate",
                    "round": 2,
                    "verdict": "REVIEWED - MATERIAL CHANGES APPLIED",
                }
            ],
            actor={"tool": "aw ipd review"},
            project_context=ctx,
        )
    assert _sha256(plan) == before_digest
    assert _sha256(log) == before_log

    # AC-14a (2): refinement review carrying readiness is refused.
    with pytest.raises(
        ValueError, match="refinement review must not carry 'readiness'"
    ):
        meta.append(
            "pl0001",
            [
                {
                    "op": "review",
                    "review_kind": "refinement",
                    "round": 2,
                    "verdict": "REVIEWED - MATERIAL CHANGES APPLIED",
                    "readiness": "go",
                }
            ],
            actor={"tool": "aw ipd review"},
            project_context=ctx,
        )
    assert _sha256(plan) == before_digest
    assert _sha256(log) == before_log


def test_recheck_readiness_refuses_missing_verdict_token_per_k2(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)

    # Case 1: review record present in log history, but verdict is not in plan_readiness.VERDICTS.
    plan_off_vocab = _write_plan(
        repo,
        id6="pl0001",
        readiness="no-go",
        review_event={
            "op": "review",
            "round": 1,
            "review_kind": "gate",
            "legacy_verdict": "REVIEWED",
            "readiness": "no-go",
            "observed_day": "2026-09-09",
            "reviewer": "tester",
            "message": "/plan-review complete: REVIEWED; PR-001",
        },
    )
    digest_off_vocab = _sha256(plan_off_vocab)
    log_off_vocab = _sha256(_log_path(repo, "pl0001"))
    res_off, text_off = pr.recheck_readiness(
        repo, plan_off_vocab, apply=True, date=DAY, actor="tester"
    )
    assert res_off.may_write is False
    assert text_off is None
    assert any(c.name == pr.C_NEGATIVE_VERDICT and c.holds for c in res_off.conditions)
    assert _sha256(plan_off_vocab) == digest_off_vocab
    assert _sha256(_log_path(repo, "pl0001")) == log_off_vocab

    # Case 2: no review record in log history at all.
    plan_no_rev = _write_plan(
        repo,
        id6="pl0002",
        readiness="no-go",
        include_default_review=False,
    )
    digest_no_rev = _sha256(plan_no_rev)
    log_no_rev = _sha256(_log_path(repo, "pl0002"))
    res_no_rev, text_no_rev = pr.recheck_readiness(
        repo, plan_no_rev, apply=True, date=DAY, actor="tester"
    )
    assert res_no_rev.may_write is False
    assert text_no_rev is None
    assert any(
        c.name == pr.C_NEGATIVE_VERDICT and c.holds for c in res_no_rev.conditions
    )
    assert _sha256(plan_no_rev) == digest_no_rev
    assert _sha256(_log_path(repo, "pl0002")) == log_no_rev


def test_recheck_readiness_qualifying_plan_writes_go_pending_approval_and_dry_run_is_clean(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    plan = _write_plan(
        repo, id6="pl0003", readiness="no-go", include_default_review=False
    )
    RecordBuilder(repo).review(
        "pl0003",
        subject_type="ipd",
        when="2026-11-09",
        reviewer="tester",
        verdict="REVIEWED - OPEN QUESTIONS",
        readiness="no-go",
        set="demo",
        order=1,
        slug="sample",
        rounds=[
            rf.Round(
                1,
                (
                    rf.Finding(
                        "PR-001",
                        "high",
                        "IN-SCOPE",
                        "B. Security",
                        "a.py:1",
                        "resolved finding",
                        "Overall:Low",
                        "fixed",
                        "fixed in r2",
                    ),
                ),
                (),
            )
        ],
    )
    log = _log_path(repo, "pl0003")
    before_digest = _sha256(plan)
    before_log = _sha256(log)

    dry_res, _dry_text = pr.recheck_readiness(
        repo, plan, apply=False, date=DAY, actor="tester", head="abc1234"
    )
    assert dry_res.may_write is True, dry_res.refusals
    assert _sha256(plan) == before_digest
    assert _sha256(log) == before_log

    res, _new_text = pr.recheck_readiness(
        repo, plan, apply=True, date=DAY, actor="tester", head="abc1234"
    )
    assert res.may_write is True, res.refusals
    ctx = meta.legacy_context(repo)
    st = meta.read("pl0003", project_context=ctx)
    assert st.fields["readiness"] == "go-pending-approval"
    events = meta.history("pl0003", project_context=ctx)
    newest = events[-1]
    assert newest["op"] == "review"
    assert newest["readiness"] == "go-pending-approval"
    assert newest["verdict"] == "REVIEWED - OPEN QUESTIONS"
    assert (newest.get("actor") or {}).get("tool") == "aw ipd recheck-readiness"


# --------------------------------------------------------------------------------------
# Coverage writer obligations (45xew-rij49 AC-15 (3), rollback)
# --------------------------------------------------------------------------------------


def test_ac15_3_set_coverage_refused_and_coverage_record_write_round_trips(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    plan = _write_plan(repo, id6="orc001", readiness="go", status="approved")
    log = _log_path(repo, "orc001")
    ctx = meta.legacy_context(repo)
    before_digest = _sha256(plan)
    before_log = _sha256(log)

    with pytest.raises(ValueError, match="coverage-owned"):
        meta.append(
            "orc001",
            [{"op": "set", "fields": {"coverage": "pass"}}],
            actor={"tool": "aw set"},
            project_context=ctx,
        )
    assert _sha256(plan) == before_digest
    assert _sha256(log) == before_log

    fail_res = cov_rec.write(
        plan,
        "fail",
        quotes=["uncovered child obligation"],
        model="claude-sonnet-4-6",
        tool="aw oc run",
        commit=False,
        repo=repo,
    )
    assert fail_res.written is True, fail_res.detail
    assert fail_res.committed is False

    fail_text = plan.read_text(encoding="utf-8")
    fail_state = meta.read("orc001", project_context=ctx)
    fail_hist = meta.history("orc001", project_context=ctx)
    rec_fail = cov_rec.read(fail_text, state=fail_state, history=fail_hist)
    assert rec_fail.verdict == "fail"
    assert rec_fail.model == "claude-sonnet-4-6"
    assert rec_fail.quotes == ("uncovered child obligation",)
    assert cov_rec.is_current(fail_text, state=fail_state, history=fail_hist) is True
    assert fail_hist[-1]["op"] == "coverage"
    assert fail_hist[-1]["coverage"] == "fail"
    assert (fail_hist[-1].get("actor") or {}).get("model") == "claude-sonnet-4-6"

    pass_res = cov_rec.write(
        plan,
        "pass",
        quotes=[],
        model="",
        tool="aw agy run",
        commit=False,
        repo=repo,
    )
    assert pass_res.written is True, pass_res.detail
    pass_text = plan.read_text(encoding="utf-8")
    pass_state = meta.read("orc001", project_context=ctx)
    pass_hist = meta.history("orc001", project_context=ctx)
    rec_pass = cov_rec.read(pass_text, state=pass_state, history=pass_hist)
    assert rec_pass.verdict == "pass"
    assert rec_pass.model == "by host-default"
    assert rec_pass.quotes == ()
    assert "## Coverage findings" not in pass_text
    assert pass_hist[-1]["op"] == "coverage"
    assert pass_hist[-1]["coverage"] == "pass"
    assert (pass_hist[-1].get("actor") or {}).get("tool") == "aw agy run"


@pytest.mark.core
def test_coverage_record_write_restores_bytes_on_refusal_and_isolates_standalone_locks(
    tmp_path: Path,
) -> None:
    standalone_dir = tmp_path / "standalone"
    standalone_dir.mkdir()
    plan = RecordBuilder(standalone_dir).materialize(
        "ipd",
        id6="st0001",
        fields={
            "status": "approved",
            "plan_role": "orchestrator",
            "title": "Standalone",
            "author": "author",
            "set": "demo",
            "order": 0,
            "scope_paths": "none",
            "item_dependencies": "none",
            "priority": "medium",
            "work_kind": "chore",
            "highest_e_allocated": "01",
            "readiness": "go",
        },
        body=(
            "# IPD: Standalone\n\n## Validation and cross-check\n\n- [ ] V-01 check\n"
        ),
        destination="plans/pending/20261109-demo-00-st0001-standalone.ipd.md",
        overwrite=True,
    )
    log = _log_path(standalone_dir, "st0001")
    before_digest = _sha256(plan)
    before_log = _sha256(log)

    # Absolute path in tool triggers validate_new_events refusal after body_text mutation;
    # pre-call bytes must be restored identically with written=False.
    bad_res = cov_rec.write(
        plan,
        "fail",
        quotes=["some quote"],
        model="claude-sonnet-4-6",
        tool="/opt/secret/file",
        commit=False,
    )
    assert bad_res.written is False
    assert bad_res.committed is False
    assert bad_res.detail
    assert _sha256(plan) == before_digest
    assert _sha256(log) == before_log
    assert "## Coverage findings" not in plan.read_text(encoding="utf-8")

    # Successful standalone write uses standalone_dir/.aw/state/locks rather than cwd.
    ok_res = cov_rec.write(
        plan,
        "pass",
        model="claude-sonnet-4-6",
        tool="aw oc run",
        commit=False,
    )
    assert ok_res.written is True, ok_res.detail
    lock_files = list((standalone_dir / ".aw" / "state" / "locks").glob("*.lock"))
    assert len(lock_files) >= 1


# --------------------------------------------------------------------------------------
# Retirement, unset approval, log-backed note, AC-24 (2) actor refusals, banner (57yip-viq16)
# --------------------------------------------------------------------------------------


def _init_plans_git_repo(tmp_path: Path, name: str = "repo") -> Path:
    root = tmp_path / name
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(
        ["git", "config", "user.email", "t@example.invalid"], cwd=root, check=True
    )
    subprocess.run(["git", "config", "user.name", "T"], cwd=root, check=True)
    (root / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")
    for sub in ("pending", "executed", "superseded", "not-executed"):
        (root / ".aw" / "records" / "plans" / sub).mkdir(parents=True)
    (root / ".aw" / "records" / "reviews").mkdir(parents=True)
    (root / ".aw" / "state").mkdir(parents=True)
    return root


def _write_set_fixtures(
    repo: Path,
    *,
    setid: str,
    orch_id6: str,
    child_id6: str,
    orch_status: str = "approved",
    child_status: str = "executed",
    child_bucket: str = "executed",
    approval_line: str | None = "2026-11-12, recorded via aw ipd set: approved",
    top_body_banner: str | None = None,
) -> tuple[Path, Path]:
    child_name = f"20261109-{setid}-01-{child_id6}-child.ipd.md"
    banner_block = f"{top_body_banner}\n\n" if top_body_banner else ""
    child_body = (
        f"# IPD: Child {child_id6}\n\n"
        f"{banner_block}"
        "## Goal\n\n"
        "Child goal.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "- [x] E-01 Done\n"
        "  - Depends on: none\n"
        "  - Expected outcome: done\n"
        "  - Execution state: performed\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [x] V-01 validates E-01\n"
        "  - Required evidence: paste output\n"
        "  - Observed evidence: ok\n"
        "  - Result: pass\n"
    )
    child_path = RecordBuilder(repo).materialize(
        "ipd",
        id6=child_id6,
        fields={
            "status": child_status,
            "plan_role": "child",
            "title": f"Child {child_id6}",
            "author": "tester",
            "set": setid,
            "order": 1,
            "scope_paths": "agent_workflows/a.py",
            "item_dependencies": "none",
            "priority": "medium",
            "work_kind": "feature",
            "highest_e_allocated": "01",
            "readiness": "go",
        },
        body=child_body,
        destination=f"plans/{child_bucket}/{child_name}",
        overwrite=True,
    )

    orch_name = f"20261109-{setid}-00-{orch_id6}-orch.ipd.md"
    orch_fields: dict[str, Any] = {
        "status": orch_status,
        "plan_role": "orchestrator",
        "title": f"Orchestrator {orch_id6}",
        "author": "tester",
        "set": setid,
        "order": 0,
        "scope_paths": "grandfathered",
        "item_dependencies": "none",
        "priority": "medium",
        "work_kind": "feature",
        "highest_e_allocated": "01",
    }
    if approval_line is not None:
        orch_fields["approval"] = approval_line
    orch_body = (
        f"# IPD: Orchestrator {orch_id6}\n\n"
        "## Concern\n\nCoordinate set completion.\n\n"
        "## Scope\n\nCoordinate child plans in the set.\n\n"
        "## Goal\n\nOrchestrator goal.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        f"- [ ] E-01 CONFIRM {child_id6} REACHED executed\n"
        "  - Depends on: none\n"
        f"  - Expected outcome: {child_id6} reached executed\n"
        "  - Execution state: pending\n\n"
        "## Child IPDs, sequence, and dependencies\n\n"
        "| Order | Id | Child | Depends on |\n"
        "|---|---|---|---|\n"
        f"| 01 | {child_id6} | child 01 | none |\n\n"
        "## Completion criteria (the whole Set is done only when)\n\n"
        f"- `{child_id6}` is executed.\n\n"
        "## Cross-IPD validation\n\nRun child validation.\n\n"
        "## Deferred / out of scope (with reason)\n\nNone.\n\n"
        "## Scope check\n\n- Over-scope: none.\n- Under-scope: none.\n\n"
        "## Required tests / validation\n\nCore tests pass.\n\n"
        "## Open questions\n\nNone.\n\n"
        "## Validation and cross-check (verify before reporting the Set complete)\n\n"
        "- [ ] V-01 validates E-01\n"
        f"  - Required evidence: {child_id6} reached executed\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n\n"
        "## Approval and execution gate\n\nApproved for execution.\n"
    )
    orch_path = RecordBuilder(repo).materialize(
        "ipd",
        id6=orch_id6,
        fields=orch_fields,
        body=orch_body,
        destination=f"plans/pending/{orch_name}",
        events=[
            {
                "op": "review",
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE",
                "readiness": "go",
                "observed_day": "2026-11-09",
                "reviewer": "tester",
                "message": "APPROVE",
            }
        ],
        overwrite=True,
    )
    return orch_path, child_path


def test_rollup_retirement_strips_approval_records_finalize_actor_and_replays_log(
    tmp_path: Path,
) -> None:
    lifecycle.clear_checkout_control_root_cache()
    try:
        repo = _init_plans_git_repo(tmp_path, "rollup_repo")
        orch_path, _child_path = _write_set_fixtures(
            repo,
            setid="retset",
            orch_id6="orc010",
            child_id6="chd010",
            orch_status="approved",
            child_status="executed",
            child_bucket="executed",
        )
        subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-qm", "init set"], cwd=repo, check=True)

        actor_str = "aw oc run model=claude-opus-4-6 variant=high profile=fast"
        run_id = "run-20261113T000000Z-1"
        res = lifecycle.retire_orchestrator(
            repo,
            orch_path,
            actor=actor_str,
            setid="retset",
            run_id=run_id,
            apply=True,
            env={},
        )
        assert res.exit_code == lifecycle.EXIT_OK, res.message

        dest_path = repo / ".aw" / "records" / "plans" / "executed" / orch_path.name
        assert dest_path.is_file()
        assert not orch_path.exists()

        dest_text = dest_path.read_text(encoding="utf-8")
        assert "- Approval:" not in dest_text
        assert "- Scope-Exceeded:" not in dest_text
        assert lifecycle.ROLLUP_SUPERSEDED_STATEMENT in dest_text
        checklist_tail = dest_text.split("## Detailed Implementation Checklist", 1)[1]
        assert lifecycle.ROLLUP_SUPERSEDED_STATEMENT in checklist_tail
        expected_msg = lifecycle.rollup_history_message(
            setid="retset", run_id=run_id, children=["chd010"]
        )

        expected_actor = {
            "tool": "aw oc run",
            "host": "oc",
            "model": "claude-opus-4-6",
            "variant": "high",
            "run_id": run_id,
        }
        assert res.evidence["finalize_actor"] == expected_actor

        ctx = meta.legacy_context(repo)
        orch_state = meta.read("orc010", project_context=ctx)
        assert orch_state.status == "executed"
        assert orch_state.fields.get("approval") is None
        orch_events = meta.history("orc010", project_context=ctx)
        assert any(expected_msg in str(ev.get("message") or "") for ev in orch_events)
        assert orch_events[-1]["actor"] == expected_actor
        assert orch_events[-1]["op"] == "unset"
        assert orch_events[-2]["actor"] == expected_actor
        assert orch_events[-2]["op"] == "transition"

        # Log-backed orchestrator: unset approval + transition replays cleanly with same actor.
        log_records = tmp_path / "log_records"
        log_state = tmp_path / "log_state"
        log_records.mkdir()
        log_state.mkdir()
        log_ctx = type(
            "Ctx",
            (),
            {"logical_roots": {"records": str(log_records), "state": str(log_state)}},
        )()
        meta.create(
            "orc011",
            "ipd",
            {
                "status": "approved",
                "set": "retset",
                "order": "0",
                "plan_role": "orchestrator",
                "readiness": "go",
                "approval": "2026-11-12, recorded via aw ipd set: approved",
            },
            "# IPD: Log Orch\n",
            destination="plans/pending/20261109-retset-00-orc011-orch.ipd.md",
            project_context=log_ctx,
            actor={"tool": "aw ipd scaffold"},
        )
        append_res = meta.append(
            "orc011",
            [
                {
                    "op": "transition",
                    "from": "approved",
                    "to": "executed",
                    "path": "plans/executed/20261109-retset-00-orc011-orch.ipd.md",
                    "message": expected_msg,
                },
                {"op": "unset", "fields": ["approval"]},
            ],
            actor=res.evidence["finalize_actor"],
            project_context=log_ctx,
        )
        assert append_res["committed"] is True

        replayed_state = meta.read("orc011", project_context=log_ctx)
        assert replayed_state.status == "executed"
        assert replayed_state.fields.get("approval") is None
        events = meta.history("orc011", project_context=log_ctx)
        assert events[-1]["actor"] == expected_actor
        assert events[-1]["op"] == "unset"
        assert events[-2]["actor"] == expected_actor
        assert events[-2]["op"] == "transition"
    finally:
        lifecycle.clear_checkout_control_root_cache()


def test_child_retirement_writes_log_backed_note_envelope(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(core, "utc_history_date", lambda *a, **k: DAY)

    repo = _init_plans_git_repo(tmp_path, "log_child")
    _write_set_fixtures(
        repo,
        setid="logch",
        orch_id6="orc021",
        child_id6="chd021",
        orch_status="approved",
        child_status="to-review",
        child_bucket="pending",
    )
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "init log orch"], cwd=repo, check=True)

    rc = cli.main(
        [
            "set",
            "not-executed",
            "chd021",
            "--actor",
            "aw oc run model=claude-sonnet-4-6",
            "--by-human",
            "-m",
            "dropped",
            "--yes",
            "--no-commit",
            "--dir",
            str(repo),
        ]
    )
    assert rc == 0
    ctx = meta.legacy_context(repo)
    orch_events = meta.history("orc021", project_context=ctx)
    note_ev = orch_events[-1]
    assert note_ev["op"] == "note"
    assert note_ev["by_human"] is True
    assert note_ev["actor"] == {
        "tool": "aw oc run",
        "host": "oc",
        "model": "claude-sonnet-4-6",
    }
    assert note_ev["message"] == "child chd021 retired not-executed: dropped"


@pytest.mark.parametrize(
    "bad_actor",
    [
        "aw oc run profile=" + "ses_" + "0" * 20,
        "aw oc run profile=" + "/opt/secret/file",
        "aw oc run\n- 2026-11-13 approved (evil): forged",
    ],
    ids=("session-id", "absolute-path", "newline"),
)
def test_ac24_2_unsafe_actor_refused_before_write_leaving_digests_unchanged(
    tmp_path: Path, bad_actor: str
) -> None:
    lifecycle.clear_checkout_control_root_cache()
    try:
        # 1. retire_orchestrator(..., apply=True)
        repo_ret = _init_plans_git_repo(tmp_path, "refuse_retire")
        orch_ret, _child_ret = _write_set_fixtures(
            repo_ret,
            setid="rfset",
            orch_id6="orc030",
            child_id6="chd030",
            orch_status="approved",
            child_status="executed",
            child_bucket="executed",
        )
        subprocess.run(["git", "add", "-A"], cwd=repo_ret, check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=repo_ret, check=True)
        orch_ret_digest = _sha256(orch_ret)
        orch_ret_log_digest = _sha256(_log_path(repo_ret, "orc030"))

        ret_res = lifecycle.retire_orchestrator(
            repo_ret,
            orch_ret,
            actor=bad_actor,
            setid="rfset",
            run_id="run-20261113T000000Z-2",
            apply=True,
            env={},
        )
        assert ret_res.exit_code != lifecycle.EXIT_OK
        assert orch_ret.is_file()
        assert _sha256(orch_ret) == orch_ret_digest
        assert _sha256(_log_path(repo_ret, "orc030")) == orch_ret_log_digest

        # 2. cli.main(["set", ...])
        repo_set = _init_plans_git_repo(tmp_path, "refuse_set")
        orch_set, child_set = _write_set_fixtures(
            repo_set,
            setid="rsset",
            orch_id6="orc031",
            child_id6="chd031",
            orch_status="to-review",
            child_status="to-review",
            child_bucket="pending",
            approval_line=None,
        )
        subprocess.run(["git", "add", "-A"], cwd=repo_set, check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=repo_set, check=True)
        orch_set_digest = _sha256(orch_set)
        child_set_digest = _sha256(child_set)
        orch_set_log_digest = _sha256(_log_path(repo_set, "orc031"))
        child_set_log_digest = _sha256(_log_path(repo_set, "chd031"))

        rc_set = cli.main(
            [
                "set",
                "not-executed",
                "chd031",
                "--actor",
                bad_actor,
                "-m",
                "dropped",
                "--yes",
                "--no-commit",
                "--dir",
                str(repo_set),
            ]
        )
        assert rc_set != 0
        assert child_set.is_file()
        assert _sha256(child_set) == child_set_digest
        assert _sha256(orch_set) == orch_set_digest
        assert _sha256(_log_path(repo_set, "chd031")) == child_set_log_digest
        assert _sha256(_log_path(repo_set, "orc031")) == orch_set_log_digest

        # 3. artifact_meta.append with unsafe actor tool / model fields
        ctx_set = meta.legacy_context(repo_set)
        with pytest.raises(ValueError):
            meta.append(
                "chd031",
                [{"op": "note", "message": "should refuse"}],
                actor={"tool": bad_actor},
                project_context=ctx_set,
            )
        with pytest.raises(ValueError):
            meta.append(
                "chd031",
                [
                    {
                        "op": "coverage",
                        "coverage": "pass",
                        "coverage_fingerprint": "abc123",
                    }
                ],
                actor={"tool": "aw oc run", "model": bad_actor},
                project_context=ctx_set,
            )
        assert _sha256(child_set) == child_set_digest
        assert _sha256(_log_path(repo_set, "chd031")) == child_set_log_digest
    finally:
        lifecycle.clear_checkout_control_root_cache()


def test_hand_retired_child_preserves_retired_banner_for_audit(tmp_path: Path) -> None:
    repo = _init_plans_git_repo(tmp_path, "banner_repo")
    _orch_path, child_path = _write_set_fixtures(
        repo,
        setid="bnset",
        orch_id6="orc040",
        child_id6="chd040",
        orch_status="to-review",
        child_status="to-review",
        child_bucket="pending",
        approval_line=None,
        top_body_banner="RETIRED 2026-11-13: superseded by sibling",
    )
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=repo, check=True)

    rc = cli.main(
        [
            "set",
            "superseded",
            "chd040",
            "-m",
            "superseded by sibling",
            "--yes",
            "--no-commit",
            "--dir",
            str(repo),
        ]
    )
    assert rc == 0

    dest_path = repo / ".aw" / "records" / "plans" / "superseded" / child_path.name
    assert dest_path.is_file()
    assert not child_path.exists()
    dest_text = dest_path.read_text(encoding="utf-8")
    assert "RETIRED 2026-11-13: superseded by sibling" in dest_text
    assert audit._has_retired_banner(dest_path) is True
    orch_events = meta.history("orc040", project_context=meta.legacy_context(repo))
    assert any(
        "child chd040 retired superseded" in str(ev.get("message") or "")
        for ev in orch_events
    )


# --------------------------------------------------------------------------------------
# 45xew-rij49 AC-21 (Section 4.4a obligations) and AC-6 git diff checks (22mik-mep48 E-13)
# --------------------------------------------------------------------------------------


def _invoke_cli_captured(
    monkeypatch: pytest.MonkeyPatch,
    argv: list[str],
    *,
    capsys: pytest.CaptureFixture[str],
) -> tuple[int, str, str]:
    """Run cli.main(argv) and return (exit_code, stdout, stderr)."""
    capsys.readouterr()
    rc = cli.main(argv)
    captured = capsys.readouterr()
    return rc, captured.out, captured.err


def test_ac21_obligations_find_filters_and_zero_match_exit_2(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """AC-21 (65neb-hiq83, 35xon-haf92): aw find filtering and zero-match selector exit-2 behavior."""
    repo = _init_plans_git_repo(tmp_path, "ac21_find")
    (repo / ".aw" / "records" / "specs" / "to-review").mkdir(parents=True)
    (repo / ".aw" / "records" / "backlog" / "open").mkdir(parents=True)

    # Create records via the moved artifact_meta writers so the read path exercises them.
    rc_spec, _, err_spec = _invoke_cli_captured(
        monkeypatch,
        [
            "specs",
            "new",
            "--title",
            "Sample Spec",
            "--slug",
            "sample-spec",
            "--apply",
            "--dir",
            str(repo),
        ],
        capsys=capsys,
    )
    assert rc_spec == 0, err_spec

    rc_bkl, _, err_bkl = _invoke_cli_captured(
        monkeypatch,
        [
            "backlog",
            "new",
            "--summary",
            "Sample open item",
            "--priority",
            "medium",
            "--work-kind",
            "chore",
            "--apply",
            "--dir",
            str(repo),
        ],
        capsys=capsys,
    )
    assert rc_bkl == 0, err_bkl

    # 65neb-hiq83: filtered find queries return matching records and exit 0.
    rc_f_spec, out_f_spec, _ = _invoke_cli_captured(
        monkeypatch,
        ["find", "specs", "--status", "draft", "--dir", str(repo)],
        capsys=capsys,
    )
    assert rc_f_spec == 0
    assert "sample-spec" in out_f_spec

    rc_f_bkl, out_f_bkl, _ = _invoke_cli_captured(
        monkeypatch,
        ["find", "backlog", "--status", "open", "--dir", str(repo)],
        capsys=capsys,
    )
    assert rc_f_bkl == 0
    assert "Sample open item" in out_f_bkl or "sample-open-item" in out_f_bkl

    # 35xon-haf92: nonexistent selector exits 2, while an empty tree with no selector exits 0.
    rc_empty, _, _ = _invoke_cli_captured(
        monkeypatch, ["find", "plans", "--dir", str(repo)], capsys=capsys
    )
    assert rc_empty == 0

    rc_miss, _, err_miss = _invoke_cli_captured(
        monkeypatch, ["find", "plans", "zzzzzz", "--dir", str(repo)], capsys=capsys
    )
    assert rc_miss == 2
    assert "zzzzzz" in err_miss


def test_ac21_obligations_graduation_forward_and_origin_links(tmp_path: Path) -> None:
    """AC-21 (14meq-mok87): aw graduation keeps Graduated-To declarations and From-Backlog links distinct."""
    repo = _init_plans_git_repo(tmp_path, "ac21_grad")
    rb = RecordBuilder(repo)

    # 1. Declarations alone: graduated_to: ["setfwd"], plans carry no from_backlog.
    rb.backlog(
        id6="bklf01",
        status="graduated",
        set="fwdonly",
        slug="fwd",
        summary="Forward only",
        graduated_to=["setfwd"],
    )
    rb.plan(
        id6="plnf01",
        status="draft",
        set="setfwd",
        order=1,
        slug="first",
        title="Fwd plan",
    )

    # 2. Origin links alone: no graduated_to, plan carries from_backlog: bklr01.
    rb.backlog(
        id6="bklr01",
        status="graduated",
        set="revonly",
        slug="rev",
        summary="Reverse only",
    )
    rb.plan(
        id6="plnr01",
        status="draft",
        set="setrev",
        order=1,
        slug="first",
        title="Rev plan",
        from_backlog="bklr01",
    )

    # 3. Both sources: graduated_to and from_backlog agree on setboth.
    rb.backlog(
        id6="bklb01",
        status="graduated",
        set="both",
        slug="both",
        summary="Both",
        graduated_to=["setboth"],
    )
    rb.plan(
        id6="plnb01",
        status="draft",
        set="setboth",
        order=1,
        slug="first",
        title="Both plan",
        from_backlog="bklb01",
    )

    c_fwd = check_engine.graduation_cluster(repo, "bklf01")
    assert c_fwd.forward_setids == ("setfwd",)
    assert [a.id6 for a in c_fwd.forward_artifacts] == ["plnf01"]
    assert c_fwd.artifact_count == 0

    c_rev = check_engine.graduation_cluster(repo, "bklr01")
    assert c_rev.forward_setids == ()
    assert c_rev.forward_count == 0
    assert [a.id6 for a in c_rev.artifacts] == ["plnr01"]

    c_both = check_engine.graduation_cluster(repo, "bklb01")
    assert c_both.forward_setids == ("setboth",)
    assert [a.id6 for a in c_both.forward_artifacts] == ["plnb01"]
    assert [a.id6 for a in c_both.artifacts] == ["plnb01"]


def test_ac21_obligations_readiness_absence_and_setters_use_artifact_meta(
    tmp_path: Path,
) -> None:
    """AC-21 (78fir-rat34, 75zux-dap64, 84toq-seh68): readiness absence refused and unified setters use artifact_meta."""
    repo = _init_plans_git_repo(tmp_path, "ac21_setters")
    rb = RecordBuilder(repo)

    # 78fir-rat34: backfilled readiness with no review verdict still fails auto-approve check.
    absent_plan = _write_plan(
        repo,
        id6="plnabs",
        status="reviewed",
        readiness="go-pending-approval",
        include_default_review=False,
    )
    assert pr.is_plan_review_approved(absent_plan) is False

    # 84toq-seh68 + 75zux-dap64: both backlog setter spellings (aw backlog set / aw set) write via artifact_meta,
    # and aw specs set refuses ->reviewed without an attested review verdict.
    b1 = rb.backlog(
        id6="bkl001",
        status="open",
        set="bkl001",
        slug="one",
        summary="One",
        priority="medium",
        work_kind="chore",
    )
    b2 = rb.backlog(
        id6="bkl002",
        status="open",
        set="bkl002",
        slug="two",
        summary="Two",
        priority="medium",
        work_kind="chore",
    )
    s1 = rb.spec(
        id6="spc001",
        status="to-review",
        set="spc001",
        slug="spec",
        title="Sample",
        author="tester",
    )
    assert isinstance(b1, Path) and isinstance(b2, Path) and isinstance(s1, Path)
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=repo, check=True)

    rc_b1 = cli.main(
        [
            "backlog",
            "set",
            "done",
            "bkl001",
            "--message",
            "closed",
            "--no-commit",
            "--dir",
            str(repo),
        ]
    )
    rc_b2 = cli.main(
        [
            "set",
            "done",
            "bkl002",
            "--message",
            "closed",
            "--no-commit",
            "--dir",
            str(repo),
        ]
    )
    assert rc_b1 == 0
    assert rc_b2 == 0
    assert (repo / ".aw" / "records" / "backlog" / "done" / b1.name).is_file()
    assert (repo / ".aw" / "records" / "backlog" / "done" / b2.name).is_file()
    st_b1 = meta.read("bkl001", project_context=meta.legacy_context(repo))
    st_b2 = meta.read("bkl002", project_context=meta.legacy_context(repo))
    assert st_b1.status == "done"
    assert st_b2.status == "done"

    # Unattested spec -> reviewed is refused on aw specs set too.
    rc_s1 = cli.main(
        [
            "specs",
            "set",
            "reviewed",
            "spc001",
            "--message",
            "unattested",
            "--no-commit",
            "--dir",
            str(repo),
        ]
    )
    assert rc_s1 != 0
    assert s1.is_file()


def _hunk_change_lines(diff_text: str) -> tuple[list[str], list[str]]:
    """Return (removed_lines, added_lines) excluding git diff file/hunk headers."""
    removed: list[str] = []
    added: list[str] = []
    for line in diff_text.splitlines():
        if line.startswith(
            ("--- ", "+++ ", "@@ ", "diff --git ", "rename ", "similarity ", "index ")
        ):
            continue
        if line.startswith("-"):
            removed.append(line[1:])
        elif line.startswith("+"):
            added.append(line[1:])
    return removed, added


def test_ac6_log_format_backlog_done_git_diff(tmp_path: Path) -> None:
    """AC-6 post-cutover: open non-blocking backlog -> done diff updates mirror status + appends 1 log event."""
    repo = support.init_repo(tmp_path / "bkl_ac6")
    (repo / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")
    bkl_path = RecordBuilder(repo).backlog(
        id6="ac6bkl",
        status="open",
        set="ac6bkl",
        slug="item",
        summary="AC-6 non-blocking item",
        priority="medium",
        work_kind="chore",
        body="## Summary\n\nSimple non-blocking chore.\n",
    )
    assert isinstance(bkl_path, Path)
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "init backlog"], cwd=repo, check=True)

    rc = cli.main(
        [
            "backlog",
            "set",
            "done",
            "ac6bkl",
            "--message",
            "closed",
            "--commit",
            "--dir",
            str(repo),
        ]
    )
    assert rc == 0

    diff_md = subprocess.run(
        ["git", "diff", "-M", "-U0", "HEAD~1", "HEAD", "--", ".aw/records/backlog"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    md_removed, md_added = _hunk_change_lines(diff_md.stdout)
    assert md_removed == ["status: open"]
    assert md_added == ["status: done"]

    diff_log = subprocess.run(
        [
            "git",
            "diff",
            "-U0",
            "HEAD~1",
            "HEAD",
            "--",
            ".aw/records/meta/ac6bkl.jsonl",
        ],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    log_removed, log_added = _hunk_change_lines(diff_log.stdout)
    assert log_removed == []
    assert len(log_added) == 1
    ev = json.loads(log_added[0])
    assert ev["op"] == "transition"
    assert ev["from"] == "open"
    assert ev["to"] == "done"
    assert ev["message"] == "closed"
    assert not any(
        "Scope-" in ln or "Close-Evidence" in ln for ln in md_added + md_removed
    )


def test_ac6_log_format_ipd_finalize_within_and_out_of_scope_git_diff(
    tmp_path: Path,
) -> None:
    """AC-6 post-cutover: within-scope and out-of-scope finalize diffs update mirror status + log events only."""
    lifecycle.clear_checkout_control_root_cache()
    try:
        for case_name, out_of_scope in (
            ("within_scope", False),
            ("out_of_scope", True),
        ):
            repo = support.init_repo(tmp_path / case_name)
            (repo / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")
            (repo / "agent_workflows").mkdir(parents=True)
            (repo / "agent_workflows" / "demo.py").write_text("v1\n", encoding="utf-8")

            plan_id = "ac6in1" if not out_of_scope else "ac6ex1"
            plan_name = f"20261109-demo-01-{plan_id}-sample.ipd.md"
            plan_path = RecordBuilder(repo).materialize(
                "ipd",
                id6=plan_id,
                fields={
                    "status": "approved",
                    "plan_role": "child",
                    "title": f"Sample {plan_id}",
                    "author": "tester",
                    "set": "demo",
                    "order": 1,
                    "scope_paths": "agent_workflows/demo.py",
                    "item_dependencies": "none",
                    "priority": "medium",
                    "work_kind": "chore",
                    "highest_e_allocated": "01",
                    "approval": "2026-11-12, recorded via aw ipd set: approved",
                },
                body=(
                    f"# IPD: Sample {plan_id}\n\n"
                    "## Concern\n\nDemo concern.\n\n"
                    "## Scope\n\nDemo scope.\n\n"
                    "## Goal\n\nDemo goal.\n\n"
                    "## Detailed Implementation Checklist (TODO)\n\n"
                    "- [x] E-01 Work item\n"
                    "  - Depends on: none\n"
                    "  - Expected outcome: done\n"
                    "  - Execution state: performed\n\n"
                    "## Project conventions discovered (Step 0)\n\nNone.\n\n"
                    "## Findings\n\nNone.\n\n"
                    "## Proposed changes (ordered, validatable)\n\n1. E-01.\n\n"
                    "## Deferred / out of scope (with reason)\n\n- None.\n\n"
                    "## Scope check\n\n- None.\n\n"
                    "## Required tests / validation\n\n- None.\n\n"
                    "## Spec / documentation sync\n\n- None.\n\n"
                    "## Open questions\n\n- None.\n\n"
                    "## Validation and cross-check (verify before reporting done)\n\n"
                    "- [x] V-01 validates E-01\n"
                    "  - Required evidence: check\n"
                    "  - Observed evidence: done, verified.\n"
                    "  - Result: pass\n\n"
                    "## Approval and execution gate\n\n"
                    "- Size assessment: standard\n"
                    "- Cohesion rationale: not required\n"
                ),
                destination=f"plans/pending/{plan_name}",
                events=[
                    {
                        "op": "review",
                        "round": 1,
                        "review_kind": "gate",
                        "verdict": "APPROVE",
                        "readiness": "go-pending-approval",
                        "observed_day": "2026-11-12",
                        "reviewer": "tester",
                        "message": "APPROVE",
                    }
                ],
                overwrite=True,
            )
            subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-qm", "init plan"], cwd=repo, check=True)

            with support.coordinator_role():
                b_res = lifecycle.begin(
                    repo, plan_path, "tester", timestamp="2026-11-12T00:00:00Z"
                )
                assert b_res.exit_code == lifecycle.EXIT_OK, b_res.message

                (repo / "agent_workflows" / "demo.py").write_text(
                    "v2\n", encoding="utf-8"
                )
                if out_of_scope:
                    (repo / "extra.py").write_text("extra = 1\n", encoding="utf-8")
                subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                subprocess.run(["git", "commit", "-qm", "work"], cwd=repo, check=True)

                argv = [
                    "ipd",
                    "finalize",
                    plan_id,
                    "--actor",
                    "tester",
                    "-m",
                    "done",
                    "--apply",
                    "--dir",
                    str(repo),
                ]
                if out_of_scope:
                    argv.extend(["--scope-reason", "extra.py=needed helper"])
                rc = cli.main(argv)
                assert rc == 0

            diff_md = subprocess.run(
                [
                    "git",
                    "diff",
                    "-M",
                    "-U0",
                    "HEAD~1",
                    "HEAD",
                    "--",
                    ".aw/records/plans",
                ],
                cwd=repo,
                capture_output=True,
                text=True,
                check=True,
            )
            assert (
                f"rename from .aw/records/plans/pending/{plan_name}" in diff_md.stdout
            )
            assert f"rename to .aw/records/plans/executed/{plan_name}" in diff_md.stdout
            md_removed, md_added = _hunk_change_lines(diff_md.stdout)
            assert md_removed == ["status: approved"]
            assert md_added == ["status: executed"]
            assert not any("Scope-Exceeded" in ln for ln in md_added + md_removed)

            diff_log = subprocess.run(
                [
                    "git",
                    "diff",
                    "-U0",
                    "HEAD~1",
                    "HEAD",
                    "--",
                    f".aw/records/meta/{plan_id}.jsonl",
                ],
                cwd=repo,
                capture_output=True,
                text=True,
                check=True,
            )
            log_removed, log_added = _hunk_change_lines(diff_log.stdout)
            assert log_removed == []
            events = [json.loads(line) for line in log_added]
            assert events[0]["op"] == "transition"
            assert events[0]["from"] == "approved"
            assert events[0]["to"] == "executed"
            assert any(
                ev["op"] == "unset" and "approval" in ev.get("fields", [])
                for ev in events
            )
            finalize_evs = [ev for ev in events if ev["op"] == "finalize"]
            assert len(finalize_evs) == 1
            assert finalize_evs[0]["append"] == events[0]["append"]
            assert not any(
                ev["op"] == "set" and "scope_result" in (ev.get("fields") or {})
                for ev in events
            )
            if not out_of_scope:
                assert finalize_evs[0]["scope_result"] == "within"
                assert finalize_evs[0]["out_of_scope_paths"] == []
                assert finalize_evs[0]["widened_paths"] == []
            else:
                assert finalize_evs[0]["scope_result"] == "exceeded"
                assert finalize_evs[0]["out_of_scope_paths"] == [
                    {"path": "extra.py", "reason": "needed helper"}
                ]
                assert finalize_evs[0]["widened_paths"] == []
    finally:
        lifecycle.clear_checkout_control_root_cache()
