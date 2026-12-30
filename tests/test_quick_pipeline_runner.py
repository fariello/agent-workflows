"""Behavioral tests for Part 2 quick-pipeline runner auto-approval (plan `21wid-qam78`, spec `96kuv-bif43`).

Covers `config.quickpipe_auto_approve_without_full_auto`,
`quick_pipeline.qualifies_for_quick_auto_approval`, and `runner_shared`
(`set_plan_approved`, `_initialize_run_core_once` via `initialize_run_core`, and
`execute_item_core`) under resolved 2026-12-12 `OQ-05` Option (a) and `lifecycle_policy`
(`96neb-muh63`). Test names match the `-k` selectors required by `21wid-qam78` `V-01` and `V-02`:
`qualifies`, `auto_approve_without_full_auto`, `auto_approve`, `fallback`, `policy`, and `full_auto`.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from unittest import mock

import pytest

from agent_workflows import artifact_meta
from agent_workflows import attention_contract as ac
from agent_workflows import config as cfg
from agent_workflows import open_questions as oq
from agent_workflows import question_schema as qschema
from agent_workflows import quick_pipeline as qp
from agent_workflows import runner_shared
from agent_workflows.runners import agy as agy_runner
from agent_workflows.runners import oc as oc_runner
from tests.record_builder import RecordBuilder


def _clean_env() -> dict[str, str]:
    return {
        k: v
        for k, v in os.environ.items()
        if k not in ("AW_EXECUTION_ROLE", "AW_RUN_ID", "AW_ITEM_ID6")
    }


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    return proc.stdout.strip()


def _plain_repo(root: Path, project_cfg: Optional[Dict[str, Any]] = None) -> Path:
    """Lightweight non-git repo layout for pure filesystem qualification tests."""
    repo = (root / "repo").resolve()
    repo.mkdir(parents=True, exist_ok=True)
    (repo / "README.md").write_text("# Test repo\n", encoding="utf-8")
    (repo / "file.txt").write_text("seed\n", encoding="utf-8")
    (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    if project_cfg is not None:
        (repo / ".aw" / "config" / "project.json").write_text(
            json.dumps(project_cfg, indent=2) + "\n", encoding="utf-8"
        )
    for sub in ("pending", "executed", "superseded", "not-executed", "reusable"):
        (repo / ".aw" / "records" / "plans" / sub).mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "reviews").mkdir(parents=True, exist_ok=True)
    return repo


def _init_git_repo(root: Path, project_cfg: Optional[Dict[str, Any]] = None) -> Path:
    repo = _plain_repo(root, project_cfg=project_cfg)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "add", "README.md", "file.txt")
    if project_cfg is not None:
        _git(repo, "add", ".aw/config/project.json")
    _git(repo, "commit", "-m", "initial commit")
    return repo


def _plan_body(*, e_items: int = 1, task_groups: int = 1) -> str:
    exec_lines: List[str] = []
    for g in range(1, task_groups + 1):
        exec_lines.append(f"### Task group {g}: work\n")
        ids = [i for i in range(1, e_items + 1) if (i - 1) % task_groups == g - 1]
        for i in ids:
            exec_lines.append(
                f"- [ ] E-{i:02d} Do step {i}.\n"
                "  - Depends on: none\n"
                f"  - Expected outcome: step {i} is done.\n"
                "  - Execution state: pending\n"
            )
    valid_lines = [
        f"- [ ] V-{i:02d} validates E-{i:02d}\n"
        f"  - Required evidence: paste the output showing step {i}.\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n"
        for i in range(1, e_items + 1)
    ]
    return (
        "## Goal\n\nExercise quick-pipeline Part 2.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "Execution-state rule: mark after performing.\n\n"
        + "\n".join(exec_lines)
        + "\n## Project conventions discovered (Step 0)\n\n- x\n\n"
        "## Findings\n\n- x\n\n"
        "## Proposed changes (ordered, validatable)\n\n- x\n\n"
        "## Deferred / out of scope (with reason)\n\nNone.\n\n"
        "## Scope check\n\n- x\n\n"
        "## Required tests / validation\n\n- x\n\n"
        "## Spec / documentation sync\n\n- x\n\n"
        "## Open questions\n\nNo open questions.\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "Validation-state rule: inspect evidence separately.\n\n"
        + "\n".join(valid_lines)
        + "\n## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n\n"
        "Gate prose.\n"
    )


def _write_quick_plan(
    repo: Path,
    id6: str,
    *,
    status: str = "reviewed",
    pipeline: Optional[str] = "quick",
    review_depth: Optional[str] = "simple",
    readiness: Optional[str] = "go-pending-approval",
    scope_paths: str = "file.txt",
    e_items: int = 1,
    task_groups: int = 1,
    create_review_record: bool = True,
) -> Tuple[Path, Optional[Path]]:
    meta_log = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    if meta_log.exists():
        meta_log.unlink()
    extra: Dict[str, Any] = {"highest_e_allocated": f"{e_items:02d}"}
    if pipeline is not None:
        extra["pipeline"] = pipeline
    plan_path = Path(
        RecordBuilder(repo).plan(
            title=f"Quick plan {id6}",
            when="2026-12-12",
            id6=id6,
            set="qp",
            order=1,
            slug=f"quick-{id6}",
            status=status,
            scope_paths=scope_paths,
            body=_plan_body(e_items=e_items, task_groups=task_groups),
            **extra,
        )
    )
    review_path: Optional[Path] = None
    if create_review_record and status == "reviewed":
        verdict = (
            "REJECT - NEEDS REPLAN"
            if readiness == "no-go"
            else "APPROVE WITH REVISIONS APPLIED"
        )
        review_path = Path(
            RecordBuilder(repo).review(
                subject=id6,
                subject_type="ipd",
                when="2026-12-12",
                set="qp",
                order=1,
                slug=f"quick-{id6}",
                verdict=verdict,
                reviewer="reviewer",
                readiness=readiness,
                review_depth=review_depth,
            )
        )
    return plan_path, review_path


def _add_v2_blocking_oq(repo: Path, id6: str, qid: str = "OQ-01") -> None:
    payload = {
        "schema": qschema.QUESTION_SCHEMA_V2,
        "qid": qid,
        "artifact_id": id6,
        "set_id": "qp",
        "question_kind": "choice",
        "subject_and_purpose": "Choose the output format for this quick plan before execution.",
        "evidence": ["Measured existing CLI flag output in file.txt."],
        "options": [
            {"label": "Plain text", "description": "Emit plain lines for terminals."},
            {"label": "JSON", "description": "Emit JSON lines for scripts."},
        ],
        "recommendation": {
            "option": 1,
            "reason": "Plain text matches existing sibling commands.",
            "strength": "medium",
        },
        "uncertainty": None,
        "blocking": True,
        "allow_free_text": True,
        "clarifies_question_id": None,
    }
    oq.add_question(repo, id6, payload, actor="reviewer")


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.is_file():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _record_status(repo: Path, id6: str) -> str:
    ctx = artifact_meta.legacy_context(repo)
    with artifact_meta.ephemeral_if_uninitialized():
        st = artifact_meta.read(id6, project_context=ctx)
    return str(st.status or "")


def _latest_transition_event(repo: Path, id6: str) -> Dict[str, Any]:
    events = _read_jsonl(repo / ".aw" / "records" / "meta" / f"{id6}.jsonl")
    transitions = [e for e in events if e.get("op") == "transition"]
    assert transitions, f"No transition events for {id6}: {events}"
    return transitions[-1]


def _event_actor_text(ev: Dict[str, Any]) -> str:
    actor = ev.get("actor")
    if isinstance(actor, dict):
        return str(actor.get("tool") or actor.get("raw") or "")
    return str(actor or "")


def _drive_post_review(
    repo: Path,
    plan_path: Path,
    id6: str,
    *,
    driver_module: Any,
    host_labels: runner_shared.HostLabels,
    full_auto: bool = False,
    run_action: Optional[str] = None,
    rereview: bool = False,
    after_review_pipeline: Optional[str] = "quick",
    after_review_depth: Optional[str] = "simple",
    after_review_readiness: Optional[str] = "go-pending-approval",
    after_review_e_items: int = 1,
    after_review_v2_blocking_oq: bool = False,
) -> Tuple[Dict[str, Any], Dict[str, Any], Path, Optional[Path]]:
    run_dir = repo / ".aw" / "runs" / f"run-qp-{id6}"
    for sub in ("prompts", "logs", "outcomes"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)

    item: Dict[str, Any] = {
        "id6": id6,
        "setid": "qp",
        "position": 1,
        "action": "review",
        "status": "queued",
        "configured_file": str(plan_path.relative_to(repo)),
    }
    if rereview:
        item["rereview"] = True

    opts: Dict[str, Any] = {
        "isolate_worktree": False,
        "isolate_review": False,
        "self_finalize": False,
        "full_auto": full_auto,
        "validate": False,
        "no_verify": True,
    }
    if run_action is not None:
        opts["action"] = run_action

    state: Dict[str, Any] = {
        "repo": str(repo),
        "run_id": f"run-qp-{id6}",
        "queue": [item],
        "options": opts,
        "driver": {"id": host_labels.id},
    }
    log_path = run_dir / "logs" / "review.log"
    outcome_path = run_dir / "outcomes" / f"01-{id6}.json"
    written_review: List[Optional[Path]] = [None]

    def review_executor(*args: Any, **kwargs: Any) -> Tuple[int, str, Path, List[str]]:
        del args, kwargs
        log_path.write_text("review log", encoding="utf-8")
        outcome_path.write_text(
            json.dumps(
                {
                    "disposition": "reviewed",
                    "verdict": (
                        "REJECT - NEEDS REPLAN"
                        if after_review_readiness == "no-go"
                        else "APPROVE WITH REVISIONS APPLIED"
                    ),
                    "pushed": False,
                }
            ),
            encoding="utf-8",
        )
        if plan_path.exists():
            plan_path.unlink()
        _, rev_p = _write_quick_plan(
            repo,
            id6,
            status="reviewed",
            pipeline=after_review_pipeline,
            review_depth=after_review_depth,
            readiness=after_review_readiness,
            e_items=after_review_e_items,
            create_review_record=True,
        )
        written_review[0] = rev_p
        if after_review_v2_blocking_oq:
            _add_v2_blocking_oq(repo, id6)
        _git(repo, "add", ".aw/records")
        _git(repo, "commit", "-m", f"review {id6}")
        return 0, "sess-review-1", log_path, ["mock-review"]

    def default_verifier(
        *args: Any, **kwargs: Any
    ) -> Tuple[int, None, None, List[str]]:
        del args, kwargs
        return 0, None, None, []

    with mock.patch.dict(os.environ, _clean_env(), clear=True):
        runner_shared.execute_item_core(
            run_dir,
            state,
            item,
            recovery=False,
            host_labels=host_labels,
            spawn_executor=review_executor,
            spawn_verifier=default_verifier,
            raw_launcher=lambda *a, **k: (0, None, log_path, []),
            run_suite_check=lambda *a, **k: None,
            process_backlog_close=lambda *a, **k: None,
            driver_module=driver_module,
        )
    return state, item, run_dir, written_review[0]


# --------------------------------------------------------------------------------------
# E-01 / V-01: config.quickpipe_auto_approve_without_full_auto
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_auto_approve_without_full_auto_defaults_false_when_absent(
    tmp_path: Path,
) -> None:
    warnings: List[str] = []
    repo = tmp_path / "repo"
    repo.mkdir()
    assert (
        cfg.quickpipe_auto_approve_without_full_auto(repo, warn=warnings.append)
        is False
    )
    assert warnings == []

    (repo / ".aw" / "config").mkdir(parents=True)
    pj = repo / ".aw" / "config" / "project.json"
    for payload in (
        {"schema_version": 2},
        {"schema_version": 2, "quickpipe": {}},
        {"schema_version": 2, "quickpipe": None},
        {"schema_version": 2, "quickpipe": {"excluded_paths": ["a.py"]}},
    ):
        pj.write_text(json.dumps(payload), encoding="utf-8")
        assert (
            cfg.quickpipe_auto_approve_without_full_auto(repo, warn=warnings.append)
            is False
        )
    assert warnings == []


@pytest.mark.core
def test_auto_approve_without_full_auto_reads_strict_bool(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    (repo / ".aw" / "config").mkdir(parents=True)
    pj = repo / ".aw" / "config" / "project.json"
    warnings: List[str] = []

    pj.write_text(
        json.dumps({"quickpipe": {"auto_approve_without_full_auto": False}}),
        encoding="utf-8",
    )
    assert (
        cfg.quickpipe_auto_approve_without_full_auto(repo, warn=warnings.append)
        is False
    )
    assert warnings == []

    pj.write_text(
        json.dumps({"quickpipe": {"auto_approve_without_full_auto": True}}),
        encoding="utf-8",
    )
    assert (
        cfg.quickpipe_auto_approve_without_full_auto(repo, warn=warnings.append) is True
    )
    assert warnings == []


@pytest.mark.core
@pytest.mark.parametrize(
    "raw_content",
    [
        "{not valid json",
        json.dumps([1, 2, 3]),
        json.dumps({"quickpipe": "yes"}),
        json.dumps({"quickpipe": {"auto_approve_without_full_auto": "true"}}),
        json.dumps({"quickpipe": {"auto_approve_without_full_auto": 1}}),
        json.dumps({"quickpipe": {"auto_approve_without_full_auto": 0}}),
        json.dumps({"quickpipe": {"auto_approve_without_full_auto": None}}),
        json.dumps({"quickpipe": {"auto_approve_without_full_auto": ["true"]}}),
    ],
)
def test_auto_approve_without_full_auto_warns_and_fails_closed_on_malformed(
    tmp_path: Path, raw_content: str
) -> None:
    repo = tmp_path / "repo"
    (repo / ".aw" / "config").mkdir(parents=True)
    (repo / ".aw" / "config" / "project.json").write_text(raw_content, encoding="utf-8")
    warnings: List[str] = []
    result = cfg.quickpipe_auto_approve_without_full_auto(repo, warn=warnings.append)
    assert result is False
    assert len(warnings) == 1
    assert "quickpipe" in warnings[0]


# --------------------------------------------------------------------------------------
# E-01 / V-01: quick_pipeline.qualifies_for_quick_auto_approval
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_qualifies_for_quick_auto_approval_accepts_valid_simple_quick_plan(
    tmp_path: Path,
) -> None:
    repo = _plain_repo(tmp_path)
    plan_path, rev_path = _write_quick_plan(
        repo,
        "qp0001",
        status="reviewed",
        pipeline="quick",
        review_depth="simple",
        readiness="go-pending-approval",
    )
    meta_path = repo / ".aw" / "records" / "meta" / "qp0001.jsonl"
    before_plan = plan_path.read_text(encoding="utf-8")
    before_meta = meta_path.read_text(encoding="utf-8")
    before_rev = rev_path.read_text(encoding="utf-8") if rev_path else ""

    verdict = qp.qualifies_for_quick_auto_approval(repo, plan_path)
    assert verdict.qualified is True
    assert verdict.reasons == ()
    # Read-only guarantee: nothing mutated on disk.
    assert plan_path.read_text(encoding="utf-8") == before_plan
    assert meta_path.read_text(encoding="utf-8") == before_meta
    if rev_path:
        assert rev_path.read_text(encoding="utf-8") == before_rev


@pytest.mark.core
def test_qualifies_for_quick_auto_approval_rejects_missing_or_wrong_fields_without_mutation(
    tmp_path: Path,
) -> None:
    repo = _plain_repo(
        tmp_path,
        project_cfg={
            "quickpipe": {"excluded_paths": ["agent_workflows/commit_lock.py"]}
        },
    )

    # 1. Non-quick pipeline
    p_std, _ = _write_quick_plan(
        repo, "qp0002", pipeline="standard", review_depth="simple"
    )
    res = qp.qualifies_for_quick_auto_approval(repo, p_std)
    assert res.qualified is False
    assert any("pipeline" in r for r in res.reasons)

    # 2. Absent pipeline
    p_none, _ = _write_quick_plan(repo, "qp0003", pipeline=None, review_depth="simple")
    res = qp.qualifies_for_quick_auto_approval(repo, p_none)
    assert res.qualified is False
    assert any("pipeline" in r for r in res.reasons)

    # 3. Non-simple review_depth (standard) - verify zero mutation
    p_depth, rev_depth = _write_quick_plan(
        repo, "qp0004", pipeline="quick", review_depth="standard"
    )
    meta_depth = repo / ".aw" / "records" / "meta" / "qp0004.jsonl"
    before_meta = meta_depth.read_text(encoding="utf-8")
    before_rev = rev_depth.read_text(encoding="utf-8") if rev_depth else ""
    res = qp.qualifies_for_quick_auto_approval(repo, p_depth)
    assert res.qualified is False
    assert any("review_depth" in r for r in res.reasons)
    assert meta_depth.read_text(encoding="utf-8") == before_meta
    if rev_depth:
        assert rev_depth.read_text(encoding="utf-8") == before_rev

    # 4. Readiness no-go
    p_nogo, _ = _write_quick_plan(
        repo, "qp0005", pipeline="quick", review_depth="simple", readiness="no-go"
    )
    res = qp.qualifies_for_quick_auto_approval(repo, p_nogo)
    assert res.qualified is False
    assert any("readiness" in r for r in res.reasons)

    # 5. Section 3.2 violation (3 E-* items edited after creation)
    p_e3, _ = _write_quick_plan(
        repo, "qp0006", pipeline="quick", review_depth="simple", e_items=3
    )
    res = qp.qualifies_for_quick_auto_approval(repo, p_e3)
    assert res.qualified is False
    assert any("rule 7" in r for r in res.reasons)

    # 6. Excluded path from quickpipe.excluded_paths
    p_ex, _ = _write_quick_plan(
        repo,
        "qp0007",
        pipeline="quick",
        review_depth="simple",
        scope_paths="agent_workflows/commit_lock.py",
    )
    res = qp.qualifies_for_quick_auto_approval(repo, p_ex)
    assert res.qualified is False
    assert any("rule 5" in r for r in res.reasons)

    # 7. Missing / unreadable file fails closed
    res_missing = qp.qualifies_for_quick_auto_approval(
        repo, repo / "does-not-exist.ipd.md"
    )
    assert res_missing.qualified is False
    assert res_missing.reasons


@pytest.mark.core
def test_qualifies_for_quick_auto_approval_checks_v2_metadata_log_blocking_questions(
    tmp_path: Path,
) -> None:
    repo = _plain_repo(tmp_path)
    plan_path, _ = _write_quick_plan(
        repo, "qp0008", pipeline="quick", review_depth="simple"
    )
    assert qp.qualifies_for_quick_auto_approval(repo, plan_path).qualified is True

    _add_v2_blocking_oq(repo, "qp0008", "OQ-01")
    blocked = qp.qualifies_for_quick_auto_approval(repo, plan_path)
    assert blocked.qualified is False
    assert any("OQ-01" in r for r in blocked.reasons)

    oq.resolve_question(
        repo,
        "qp0008",
        "OQ-01",
        answer="Plain text",
        reason="Plain text selected.",
        actor="maintainer",
    )
    cleared = qp.qualifies_for_quick_auto_approval(repo, plan_path)
    assert cleared.qualified is True
    assert cleared.reasons == ()


# --------------------------------------------------------------------------------------
# E-02 / V-02 / V-04: runner_shared integration (queue-build and post-review)
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "host_mod,host_labels,expected_actor",
    [
        (oc_runner, runner_shared.OC_HOST_LABELS, "aw oc run quick-pipeline"),
        (agy_runner, runner_shared.AGY_HOST_LABELS, "aw agy run quick-pipeline"),
    ],
)
def test_quick_auto_approve_clears_qualifying_plan_at_queue_build_and_post_review(
    tmp_path: Path,
    host_mod: Any,
    host_labels: runner_shared.HostLabels,
    expected_actor: str,
) -> None:
    assert ac.actor_refusal(expected_actor) is None

    # 1. Queue-build site (initialize_run_core without --full-auto, opt-in enabled)
    repo_qb = _init_git_repo(
        tmp_path / "qb",
        project_cfg={"quickpipe": {"auto_approve_without_full_auto": True}},
    )
    plan_qb, _ = _write_quick_plan(
        repo_qb, "qb1001", status="reviewed", pipeline="quick", review_depth="simple"
    )
    _git(repo_qb, "add", ".aw/records")
    _git(repo_qb, "commit", "-m", "add qualifying reviewed quick plan")

    args = host_mod.build_parser().parse_args(
        ["start", "qb1001", "--prepare-only", "--repo", str(repo_qb)]
    )
    with mock.patch.dict(os.environ, _clean_env(), clear=True):
        run_dir_qb = host_mod.initialize_run(args)

    state_qb = runner_shared.load_state(run_dir_qb)
    q_item = state_qb["queue"][0]
    assert q_item["initial_status"] == "auto-approved"
    assert q_item["action"] == "execute"
    assert q_item["status"] == "queued"
    assert q_item.get("auto_approved") is True
    assert not q_item.get(runner_shared.NEEDS_INPUT_KEY)
    assert _record_status(repo_qb, "qb1001") == "auto-approved"
    assert "Approval:" not in plan_qb.read_text(encoding="utf-8")

    ev_qb = _latest_transition_event(repo_qb, "qb1001")
    assert ev_qb["to"] == "auto-approved"
    assert _event_actor_text(ev_qb) == expected_actor
    assert "--full-auto" not in _event_actor_text(ev_qb)
    assert ev_qb.get("message") == runner_shared.QUICK_PIPELINE_AUTO_APPROVAL_MESSAGE

    qb_events = _read_jsonl(run_dir_qb / "events.jsonl")
    assert any(
        e.get("event") == "ipd-auto-approved" and e.get("id6") == "qb1001"
        for e in qb_events
    )

    # 2. Post-review site (execute_item_core without --full-auto, opt-in enabled)
    repo_pr = _init_git_repo(
        tmp_path / "pr",
        project_cfg={"quickpipe": {"auto_approve_without_full_auto": True}},
    )
    plan_pr, _ = _write_quick_plan(
        repo_pr,
        "pr1001",
        status="to-review",
        pipeline="quick",
        create_review_record=False,
    )
    _git(repo_pr, "add", ".aw/records")
    _git(repo_pr, "commit", "-m", "add to-review quick plan")

    _, item_pr, run_dir_pr, _ = _drive_post_review(
        repo_pr,
        plan_pr,
        "pr1001",
        driver_module=host_mod,
        host_labels=host_labels,
        full_auto=False,
    )
    assert item_pr["action"] == "execute"
    assert item_pr["status"] == "queued"
    assert item_pr.get("auto_approved") is True
    assert not item_pr.get(runner_shared.NEEDS_INPUT_KEY)
    assert _record_status(repo_pr, "pr1001") == "auto-approved"
    assert "Approval:" not in plan_pr.read_text(encoding="utf-8")

    ev_pr = _latest_transition_event(repo_pr, "pr1001")
    assert ev_pr["to"] == "auto-approved"
    assert _event_actor_text(ev_pr) == expected_actor
    assert "--full-auto" not in _event_actor_text(ev_pr)
    assert ev_pr.get("message") == runner_shared.QUICK_PIPELINE_AUTO_APPROVAL_MESSAGE

    pr_events = _read_jsonl(run_dir_pr / "events.jsonl")
    assert any(
        e.get("event") == "ipd-auto-approved" and e.get("id6") == "pr1001"
        for e in pr_events
    )


def test_default_repo_without_opt_in_stops_at_reviewed_while_full_auto_unchanged(
    tmp_path: Path,
) -> None:
    # Default repo without quickpipe.auto_approve_without_full_auto
    repo_off = _init_git_repo(tmp_path / "off")
    plan_off, _ = _write_quick_plan(
        repo_off, "off001", status="reviewed", pipeline="quick", review_depth="simple"
    )
    _git(repo_off, "add", ".aw/records")
    _git(repo_off, "commit", "-m", "add qualifying quick plan without opt-in")

    # Queue-build without --full-auto stays reviewed
    args_off = oc_runner.build_parser().parse_args(
        ["start", "off001", "--prepare-only", "--repo", str(repo_off)]
    )
    with mock.patch.dict(os.environ, _clean_env(), clear=True):
        run_dir_off = oc_runner.initialize_run(args_off)
    q_off = runner_shared.load_state(run_dir_off)["queue"][0]
    assert q_off["initial_status"] == "reviewed"
    assert q_off["status"] == "reviewed"
    assert _record_status(repo_off, "off001") == "reviewed"

    # Post-review without --full-auto stays reviewed and does NOT set needs_input
    repo_pr_off = _init_git_repo(tmp_path / "pr_off")
    plan_pr_off, _ = _write_quick_plan(
        repo_pr_off,
        "off002",
        status="to-review",
        pipeline="quick",
        create_review_record=False,
    )
    _git(repo_pr_off, "add", ".aw/records")
    _git(repo_pr_off, "commit", "-m", "add to-review quick plan")
    _, item_pr_off, run_dir_pr_off, _ = _drive_post_review(
        repo_pr_off,
        plan_pr_off,
        "off002",
        driver_module=oc_runner,
        host_labels=runner_shared.OC_HOST_LABELS,
        full_auto=False,
    )
    assert item_pr_off["status"] == "reviewed"
    assert item_pr_off["action"] == "review"
    assert not item_pr_off.get("auto_approved", False)
    assert not item_pr_off.get(runner_shared.NEEDS_INPUT_KEY, False)
    assert _record_status(repo_pr_off, "off002") == "reviewed"
    assert not any(
        e.get("event") in ("ipd-auto-approved", "ipd-auto-approve-refused")
        for e in _read_jsonl(run_dir_pr_off / "events.jsonl")
    )

    # Existing --full-auto keeps working unchanged even when opt-in is off (and on non-quick plans)
    repo_fa = _init_git_repo(
        tmp_path / "fa",
        project_cfg={"quickpipe": {"auto_approve_without_full_auto": False}},
    )
    _write_quick_plan(
        repo_fa,
        "fa0001",
        status="reviewed",
        pipeline="standard",
        review_depth="standard",
    )
    _git(repo_fa, "add", ".aw/records")
    _git(repo_fa, "commit", "-m", "add standard plan")
    args_fa = oc_runner.build_parser().parse_args(
        ["start", "fa0001", "--full-auto", "--prepare-only", "--repo", str(repo_fa)]
    )
    with mock.patch.dict(os.environ, _clean_env(), clear=True):
        run_dir_fa = oc_runner.initialize_run(args_fa)
    q_fa = runner_shared.load_state(run_dir_fa)["queue"][0]
    assert q_fa["initial_status"] == "auto-approved"
    assert q_fa["action"] == "execute"
    assert q_fa["status"] == "queued"
    ev_fa = _latest_transition_event(repo_fa, "fa0001")
    assert _event_actor_text(ev_fa) == runner_shared.OC_HOST_LABELS.full_auto_actor
    assert ev_fa.get("message") == runner_shared.FULL_AUTO_APPROVAL_MESSAGE


def test_quick_fallback_preserves_standard_review_depth_history_and_review_record(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(
        tmp_path,
        project_cfg={"quickpipe": {"auto_approve_without_full_auto": True}},
    )
    plan_path, rev_path = _write_quick_plan(
        repo,
        "fb0001",
        status="reviewed",
        pipeline="quick",
        review_depth="standard",
        readiness="go-pending-approval",
    )
    _git(repo, "add", ".aw/records")
    _git(repo, "commit", "-m", "add standard-depth quick plan")

    meta_path = repo / ".aw" / "records" / "meta" / "fb0001.jsonl"
    meta_before = meta_path.read_text(encoding="utf-8")
    rev_before = rev_path.read_text(encoding="utf-8") if rev_path else ""

    args = oc_runner.build_parser().parse_args(
        ["start", "fb0001", "--prepare-only", "--repo", str(repo)]
    )
    with mock.patch.dict(os.environ, _clean_env(), clear=True):
        run_dir = oc_runner.initialize_run(args)

    q_item = runner_shared.load_state(run_dir)["queue"][0]
    assert q_item["initial_status"] == "reviewed"
    assert q_item["status"] == "reviewed"
    assert _record_status(repo, "fb0001") == "reviewed"
    assert meta_path.read_text(encoding="utf-8") == meta_before
    if rev_path:
        assert rev_path.read_text(encoding="utf-8") == rev_before

    # Post-review fallback when reviewer assigns review_depth=standard
    repo_pr = _init_git_repo(
        tmp_path / "pr_std",
        project_cfg={"quickpipe": {"auto_approve_without_full_auto": True}},
    )
    plan_pr, _ = _write_quick_plan(
        repo_pr,
        "fb0002",
        status="to-review",
        pipeline="quick",
        create_review_record=False,
    )
    _git(repo_pr, "add", ".aw/records")
    _git(repo_pr, "commit", "-m", "add to-review quick plan")
    _, item_pr, run_dir_pr, rev_pr = _drive_post_review(
        repo_pr,
        plan_pr,
        "fb0002",
        driver_module=oc_runner,
        host_labels=runner_shared.OC_HOST_LABELS,
        full_auto=False,
        after_review_depth="standard",
    )
    assert item_pr["status"] == "reviewed"
    assert item_pr["action"] == "review"
    assert not item_pr.get("auto_approved", False)
    assert not item_pr.get(runner_shared.NEEDS_INPUT_KEY, False)
    assert _record_status(repo_pr, "fb0002") == "reviewed"
    ctx = artifact_meta.legacy_context(repo_pr)
    with artifact_meta.ephemeral_if_uninitialized():
        st = artifact_meta.read("fb0002", project_context=ctx)
    assert st.fields.get("review_depth") == "standard"
    assert rev_pr is not None and rev_pr.is_file()
    assert not any(
        e.get("event") in ("ipd-auto-approved", "ipd-auto-approve-refused")
        for e in _read_jsonl(run_dir_pr / "events.jsonl")
    )


@pytest.mark.parametrize(
    "case_name,plan_kwargs,add_v2_oq",
    [
        (
            "nogo_readiness",
            {"pipeline": "quick", "review_depth": "simple", "readiness": "no-go"},
            False,
        ),
        (
            "missing_pipeline",
            {
                "pipeline": None,
                "review_depth": "simple",
                "readiness": "go-pending-approval",
            },
            False,
        ),
        (
            "section_3_2_e_items",
            {
                "pipeline": "quick",
                "review_depth": "simple",
                "readiness": "go-pending-approval",
                "e_items": 3,
            },
            False,
        ),
        (
            "v2_blocking_oq",
            {
                "pipeline": "quick",
                "review_depth": "simple",
                "readiness": "go-pending-approval",
            },
            True,
        ),
    ],
)
def test_quick_fallback_stops_at_reviewed_on_disqualifying_conditions(
    tmp_path: Path,
    case_name: str,
    plan_kwargs: Dict[str, Any],
    add_v2_oq: bool,
) -> None:
    repo = _init_git_repo(
        tmp_path / case_name,
        project_cfg={"quickpipe": {"auto_approve_without_full_auto": True}},
    )
    id6 = f"dq{abs(hash(case_name)) % 9000 + 1000}"
    _write_quick_plan(repo, id6, status="reviewed", **plan_kwargs)
    if add_v2_oq:
        _add_v2_blocking_oq(repo, id6)
    _git(repo, "add", ".aw/records")
    _git(repo, "commit", "-m", f"add disqualifying plan {case_name}")

    args = oc_runner.build_parser().parse_args(
        ["start", id6, "--prepare-only", "--repo", str(repo)]
    )
    if add_v2_oq:
        with (
            mock.patch.dict(os.environ, _clean_env(), clear=True),
            mock.patch.object(
                oc_runner, "set_plan_approved", wraps=oc_runner.set_plan_approved
            ) as spy_approve,
        ):
            with pytest.raises(runner_shared.DriverError, match="IPD-Q501"):
                oc_runner.initialize_run(args)
        spy_approve.assert_not_called()
        assert _record_status(repo, id6) == "reviewed"
    else:
        with mock.patch.dict(os.environ, _clean_env(), clear=True):
            run_dir = oc_runner.initialize_run(args)
        q_item = runner_shared.load_state(run_dir)["queue"][0]
        assert q_item["initial_status"] == "reviewed"
        assert q_item["status"] == "reviewed"
        assert _record_status(repo, id6) == "reviewed"
        assert not any(
            e.get("event") in ("ipd-auto-approved", "ipd-auto-approve-refused")
            for e in _read_jsonl(run_dir / "events.jsonl")
        )

    # Also verify post-review fallback for the same disqualifying condition
    repo_pr = _init_git_repo(
        tmp_path / f"{case_name}_pr",
        project_cfg={"quickpipe": {"auto_approve_without_full_auto": True}},
    )
    id6_pr = f"pr{abs(hash(case_name)) % 9000 + 1000}"
    plan_pr, _ = _write_quick_plan(
        repo_pr,
        id6_pr,
        status="to-review",
        pipeline=plan_kwargs.get("pipeline"),
        create_review_record=False,
    )
    _git(repo_pr, "add", ".aw/records")
    _git(repo_pr, "commit", "-m", f"add to-review plan {case_name}")
    _, item_pr, run_dir_pr, _ = _drive_post_review(
        repo_pr,
        plan_pr,
        id6_pr,
        driver_module=oc_runner,
        host_labels=runner_shared.OC_HOST_LABELS,
        full_auto=False,
        after_review_pipeline=plan_kwargs.get("pipeline"),
        after_review_depth=plan_kwargs.get("review_depth"),
        after_review_readiness=plan_kwargs.get("readiness"),
        after_review_e_items=plan_kwargs.get("e_items", 1),
        after_review_v2_blocking_oq=add_v2_oq,
    )
    assert item_pr["status"] == "reviewed"
    assert item_pr["action"] == "review"
    assert not item_pr.get("auto_approved", False)
    assert not item_pr.get(runner_shared.NEEDS_INPUT_KEY, False)
    assert _record_status(repo_pr, id6_pr) == "reviewed"


def test_quick_policy_denial_stops_at_reviewed_and_emits_refusal(
    tmp_path: Path,
) -> None:
    policy_cfg = {
        "quickpipe": {"auto_approve_without_full_auto": True},
        cfg.LIFECYCLE_AUTOMATION_POLICY_KEY: {
            "transitions": {"ipd:reviewed->auto-approved": "deny"},
            "conditions": {},
        },
    }

    # 1. Queue-build denial
    repo_qb = _init_git_repo(tmp_path / "qb_deny", project_cfg=policy_cfg)
    _write_quick_plan(
        repo_qb, "pd0001", status="reviewed", pipeline="quick", review_depth="simple"
    )
    _git(repo_qb, "add", ".aw/records")
    _git(repo_qb, "commit", "-m", "add qualifying quick plan under denied policy")
    head_before = _git(repo_qb, "rev-parse", "HEAD")

    args = oc_runner.build_parser().parse_args(
        ["start", "pd0001", "--prepare-only", "--repo", str(repo_qb)]
    )
    with (
        mock.patch.dict(os.environ, _clean_env(), clear=True),
        mock.patch.object(runner_shared, "integration_lock") as mock_lock,
    ):
        run_dir_qb = oc_runner.initialize_run(args)

    mock_lock.assert_not_called()
    assert _git(repo_qb, "rev-parse", "HEAD") == head_before
    assert _record_status(repo_qb, "pd0001") == "reviewed"
    q_item = runner_shared.load_state(run_dir_qb)["queue"][0]
    assert q_item["initial_status"] == "reviewed"
    assert q_item["status"] == "reviewed"
    assert q_item.get(runner_shared.NEEDS_INPUT_KEY) is True
    assert q_item["auto_approve_refused"]["closure_kind"] == "policy-closed"
    qb_events = _read_jsonl(run_dir_qb / "events.jsonl")
    assert any(
        e.get("event") == "ipd-auto-approve-refused"
        and e.get("id6") == "pd0001"
        and e.get("closure_kind") == "policy-closed"
        for e in qb_events
    )
    assert not any(e.get("event") == "ipd-auto-approved" for e in qb_events)

    # 2. Post-review denial
    repo_pr = _init_git_repo(tmp_path / "pr_deny", project_cfg=policy_cfg)
    plan_pr, _ = _write_quick_plan(
        repo_pr,
        "pd0002",
        status="to-review",
        pipeline="quick",
        create_review_record=False,
    )
    _git(repo_pr, "add", ".aw/records")
    _git(repo_pr, "commit", "-m", "add to-review quick plan under denied policy")

    with mock.patch.object(runner_shared, "integration_lock") as mock_lock_pr:
        _, item_pr, run_dir_pr, _ = _drive_post_review(
            repo_pr,
            plan_pr,
            "pd0002",
            driver_module=oc_runner,
            host_labels=runner_shared.OC_HOST_LABELS,
            full_auto=False,
        )

    non_turn_lock_calls = [
        c
        for c in mock_lock_pr.call_args_list
        if not str(c.kwargs.get("holder_label") or "").startswith("turn-recording:")
    ]
    assert non_turn_lock_calls == []
    assert _record_status(repo_pr, "pd0002") == "reviewed"
    assert item_pr["action"] == "review"
    assert item_pr["status"] == "reviewed"
    assert not item_pr.get("auto_approved", False)
    assert item_pr.get(runner_shared.NEEDS_INPUT_KEY) is True
    pr_events = _read_jsonl(run_dir_pr / "events.jsonl")
    assert any(
        e.get("event") == "ipd-auto-approve-refused"
        and e.get("id6") == "pd0002"
        and e.get("closure_kind") == "policy-closed"
        for e in pr_events
    )
    assert not any(e.get("event") == "ipd-auto-approved" for e in pr_events)


def test_quick_auto_approve_never_writes_approved(tmp_path: Path) -> None:
    # AC-05: direct set_plan_approved with quick actor writes auto-approved, never approved
    repo = _init_git_repo(
        tmp_path / "ac05",
        project_cfg={"quickpipe": {"auto_approve_without_full_auto": True}},
    )
    plan_path, _ = _write_quick_plan(
        repo, "ac0501", status="reviewed", pipeline="quick", review_depth="simple"
    )
    _git(repo, "add", ".aw/records")
    _git(repo, "commit", "-m", "add plan for ac05")

    with mock.patch.dict(os.environ, _clean_env(), clear=True):
        outcome = runner_shared.set_plan_approved(
            repo,
            "ac0501",
            runner_shared.QUICK_PIPELINE_AUTO_APPROVAL_MESSAGE,
            labels=runner_shared.OC_HOST_LABELS,
            argv_builder=runner_shared.pinned_module_argv,
            run_checked=oc_runner.run_checked,
            actor="aw oc run quick-pipeline",
        )
    assert outcome.permitted is True
    assert outcome.effective_target_status == "auto-approved"
    assert _record_status(repo, "ac0501") == "auto-approved"
    events = _read_jsonl(repo / ".aw" / "records" / "meta" / "ac0501.jsonl")
    assert all(e.get("to") != "approved" for e in events)
    assert "Approval:" not in plan_path.read_text(encoding="utf-8")


def test_quick_auto_approve_preserves_legacy_two_arg_double(tmp_path: Path) -> None:
    # Legacy 2-arg set_plan_approved_fn(repo, id6) compatibility at queue-build
    repo_leg = _init_git_repo(
        tmp_path / "leg",
        project_cfg={"quickpipe": {"auto_approve_without_full_auto": True}},
    )
    _write_quick_plan(
        repo_leg, "lg0501", status="reviewed", pipeline="quick", review_depth="simple"
    )
    _git(repo_leg, "add", ".aw/records")
    _git(repo_leg, "commit", "-m", "add plan for legacy double")

    seen: List[Tuple[Path, str]] = []
    orig = oc_runner.set_plan_approved

    def legacy_two_arg(r: Path, i: str) -> None:
        seen.append((r, i))
        orig(r, i)
        return None

    args = oc_runner.build_parser().parse_args(
        ["start", "lg0501", "--prepare-only", "--repo", str(repo_leg)]
    )
    with (
        mock.patch.dict(os.environ, _clean_env(), clear=True),
        mock.patch.object(oc_runner, "set_plan_approved", side_effect=legacy_two_arg),
    ):
        run_dir_leg = oc_runner.initialize_run(args)
    assert seen == [(repo_leg, "lg0501")]
    q_leg = runner_shared.load_state(run_dir_leg)["queue"][0]
    assert q_leg["initial_status"] == "auto-approved"
    assert q_leg["action"] == "execute"
    assert _event_actor_text(_latest_transition_event(repo_leg, "lg0501")) == (
        "aw oc run quick-pipeline"
    )


def test_quick_auto_approve_respects_rereview_and_review_only_action(
    tmp_path: Path,
) -> None:
    # Post-review with rereview=True must NOT auto-approve even when opt-in is enabled
    repo_rr = _init_git_repo(
        tmp_path / "rr",
        project_cfg={"quickpipe": {"auto_approve_without_full_auto": True}},
    )
    plan_rr, _ = _write_quick_plan(
        repo_rr,
        "rr0501",
        status="to-review",
        pipeline="quick",
        create_review_record=False,
    )
    _git(repo_rr, "add", ".aw/records")
    _git(repo_rr, "commit", "-m", "add plan for rereview")
    _, item_rr, _, _ = _drive_post_review(
        repo_rr,
        plan_rr,
        "rr0501",
        driver_module=oc_runner,
        host_labels=runner_shared.OC_HOST_LABELS,
        full_auto=False,
        rereview=True,
    )
    assert item_rr["status"] == "reviewed"
    assert item_rr["action"] == "review"
    assert _record_status(repo_rr, "rr0501") == "reviewed"

    # Post-review with run_action="review" clears to auto-approved without re-queueing execute
    repo_revonly = _init_git_repo(
        tmp_path / "revonly",
        project_cfg={"quickpipe": {"auto_approve_without_full_auto": True}},
    )
    plan_revonly, _ = _write_quick_plan(
        repo_revonly,
        "ro0501",
        status="to-review",
        pipeline="quick",
        create_review_record=False,
    )
    _git(repo_revonly, "add", ".aw/records")
    _git(repo_revonly, "commit", "-m", "add plan for review-only action")
    _, item_ro, _, _ = _drive_post_review(
        repo_revonly,
        plan_revonly,
        "ro0501",
        driver_module=oc_runner,
        host_labels=runner_shared.OC_HOST_LABELS,
        full_auto=False,
        run_action="review",
    )
    assert item_ro["auto_approved"] is True
    assert item_ro["action"] == "review"
    assert item_ro["status"] == "reviewed"
    assert _record_status(repo_revonly, "ro0501") == "auto-approved"
