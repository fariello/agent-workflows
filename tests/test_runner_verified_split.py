"""Behavioral tests for verified mid-run IPD split integration and reporting.

Covers graduated backlog item ``83fav-yog26`` across both ``agent_workflows.runners.oc``
and ``agent_workflows.runners.agy`` as well as the five reporting and audit consumers
updated in IPD ``52yaj-taw47`` (``run_viewer``, ``runs_watch``, ``run_dashboard``,
``run_analytics``, and ``artifact_audit``).
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from agent_workflows import (
    artifact_audit,
    artifact_core,
    artifact_meta,
    attention,
    question_inbox,
    run_analytics,
    run_dashboard,
    run_viewer,
    runner_shared,
    runs_watch,
    term as term_mod,
)
from agent_workflows.runners import agy as agy_runipd
from agent_workflows.runners import oc as oc_runipd
from tests import support
from tests.record_builder import RecordBuilder
from tests.repo_template import copy_template_repo

# Core marks are applied per test: fast viewer, watch, dashboard, analytics, and audit
# invariants stay in `core`, while multi-host worktree integration matrices remain in
# the thorough tier.

_HOST_SPECS: dict[str, tuple[Any, str]] = {
    "oc": (oc_runipd, "run_opencode"),
    "agy": (agy_runipd, "run_agy_turn"),
}

_ORIG_ID = "11bab-cac11"
_DEP_ID = "22dad-faf22"
_PREREQ_ID = "33gag-hah33"


@pytest.fixture(autouse=True)
def _coordinator_role_env():
    with support.coordinator_role():
        yield


def _conforming_body(*, pending_only: bool = True) -> str:
    box = " " if pending_only else "x"
    exec_state = "pending" if pending_only else "performed"
    val_result = "pending" if pending_only else "pass"
    obs = "" if pending_only else "src/demo.txt verified on disk."
    return (
        "## Goal\n\n"
        "Implement the scoped feature cleanly without breaking existing contracts.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "Execution-state rule: mark an `E-*` item complete only after performing the action. "
        "That mark is not validation.\n\n"
        "### Task group 1: scoped work\n\n"
        f"- [{box}] E-01 Create `src/demo.txt` with deterministic content.\n"
        "  - Depends on: none\n"
        "  - Expected outcome: `src/demo.txt` exists with expected text.\n"
        f"  - Execution state: {exec_state}\n\n"
        "## Project conventions discovered (Step 0)\n\n"
        "- Demo convention discovered from repository state.\n\n"
        "## Findings\n\n"
        "Demo finding summary.\n\n"
        "## Proposed changes (ordered, validatable)\n\n"
        "1. `src/demo.txt`: add the file.\n\n"
        "## Deferred / out of scope (with reason)\n\n"
        "none.\n\n"
        "## Scope check\n\n"
        "- Over-scope: none.\n"
        "- Under-scope: none.\n\n"
        "## Required tests / validation\n\n"
        "Run `python3 -m pytest` and confirm `src/demo.txt` exists.\n\n"
        "## Spec / documentation sync\n\n"
        "N/A: test fixture only.\n\n"
        "## Open questions\n\n"
        "None.\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "Validation-state rule: inspect evidence in a separate pass.\n\n"
        f"- [{box}] V-01 validates E-01\n"
        "  - Required evidence: paste command output confirming `src/demo.txt` exists.\n"
        f"  - Observed evidence: {obs}\n"
        f"  - Result: {val_result}\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n\n"
        "Execution contract: commit path-scoped; do not push."
    )


def _git_out(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def _branch_exists(repo: Path, branch: str) -> bool:
    rc = subprocess.run(
        ["git", "show-ref", "--verify", "--quiet", f"refs/heads/{branch}"],
        cwd=repo,
        capture_output=True,
    ).returncode
    return rc == 0


def _write_plan(
    repo: Path,
    *,
    id6: str,
    order: int,
    slug: str,
    status: str = "approved",
    item_dependencies: str = "none",
    body: str | None = None,
) -> Path:
    extra: dict[str, Any] = {}
    if status == "approved":
        extra["approval"] = "2026-08-28, human: approved for test"
        extra["readiness"] = "go-pending-approval"
    return Path(
        RecordBuilder(repo).plan(
            title=f"Plan {slug}",
            when="2026-08-28",
            plan_role="child",
            scope_paths="src/",
            item_dependencies=item_dependencies,
            status=status,
            disposition="pending",
            set="demo",
            order=order,
            slug=slug,
            highest_e_allocated="01",
            priority="medium",
            work_kind="feature",
            author="test",
            id6=id6,
            body=body if body is not None else _conforming_body(pending_only=True),
            **extra,
        )
    )


def _init_split_repo(
    tmp_path: Path, *, include_dependent: bool = True
) -> tuple[Path, Path, Path | None]:
    repo = tmp_path / "repo"
    copy_template_repo(repo)
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n",
        encoding="utf-8",
    )
    orig_plan = _write_plan(
        repo,
        id6=_ORIG_ID,
        order=1,
        slug="original-work",
        status="approved",
        item_dependencies="none",
    )
    dep_plan: Path | None = None
    if include_dependent:
        dep_plan = _write_plan(
            repo,
            id6=_DEP_ID,
            order=2,
            slug="downstream-work",
            status="approved",
            item_dependencies=f"executed:{_ORIG_ID}",
        )
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "initial fixture"], cwd=repo, check=True)
    return repo, orig_plan, dep_plan


def _make_run_state(
    repo: Path,
    orig_plan: Path,
    dep_plan: Path | None = None,
    *,
    run_id: str = "run-split-test",
    validate: bool = True,
) -> tuple[Path, dict[str, Any], dict[str, Any], dict[str, Any] | None]:
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
    (run_dir / "prompts").mkdir(parents=True, exist_ok=True)

    orig_item: dict[str, Any] = {
        "position": 1,
        "id6": _ORIG_ID,
        "setid": "demo",
        "status": "queued",
        "configured_file": str(orig_plan.relative_to(repo)),
        "action": "execute",
        "artifact_type": "ipd",
        "initial_status": "approved",
        "dependencies": [],
    }
    queue: list[dict[str, Any]] = [orig_item]
    dep_item: dict[str, Any] | None = None
    if dep_plan is not None:
        dep_item = {
            "position": 2,
            "id6": _DEP_ID,
            "setid": "demo",
            "status": "queued",
            "configured_file": str(dep_plan.relative_to(repo)),
            "action": "execute",
            "artifact_type": "plans",
            "initial_status": "approved",
            "dependencies": [f"executed:{_ORIG_ID}"],
        }
        queue.append(dep_item)

    state: dict[str, Any] = {
        "run_id": run_id,
        "created_at": "2026-08-28T00:00:00+00:00",
        "updated_at": "2026-08-28T00:00:00+00:00",
        "selectors": ["demo"],
        "repo": str(repo),
        "queue": queue,
        "set_sessions": {},
        "session_id": None,
        "options": {
            "opencode": "/bin/true",
            "agy": "/bin/true",
            "model": "opus",
            "self_finalize": True,
            "isolate_worktree": True,
            "validate": validate,
            "no_audit": not validate,
            "no_verify": not validate,
        },
    }
    (run_dir / "state.json").write_text(
        json.dumps(state, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return run_dir, state, orig_item, dep_item


def _record_human_split_answer(run_dir: Path, item: dict[str, Any], repo: Path) -> str:
    q_payload = {
        "schema": "aw.question/v2",
        "qid": "split-prereq",
        "artifact_id": item["id6"],
        "set_id": item["setid"],
        "question_kind": "choice",
        "subject_and_purpose": (
            f"Plan {item['id6']} requires prerequisite work before execution. "
            "Should the executor split prerequisite work into a child plan first?"
        ),
        "evidence": ["Original plan requires prerequisite refactor before landing."],
        "options": [
            {
                "label": "Author prerequisite child plan and wire Item-Dependencies",
                "description": (
                    "Create a review-ready prerequisite plan, add executed:<id6> to the "
                    "original plan, and leave the original plan pending."
                ),
            },
            {
                "label": "Abort without splitting",
                "description": "Stop without authoring prerequisite plans.",
            },
        ],
        "recommendation": {
            "option": 1,
            "reason": "Keeps each plan small and reviewable.",
            "strength": "strong",
        },
        "uncertainty": None,
        "blocking": True,
        "allow_free_text": True,
        "clarifies_question_id": None,
    }
    q_path = question_inbox.write_question(
        run_dir, item, q_payload, attempt=1, repo=repo
    )
    qid = q_path.stem
    res = question_inbox.write_answer(
        run_dir,
        qid,
        choice=0,
        channel="cli",
        sender="maintainer",
        actor="human",
    )
    assert res.status == "recorded", f"unexpected answer write result: {res}"
    return qid


class _FakeSuiteResult:
    def __init__(
        self, passing: bool, reason: str = "suite passed (fake)", exit_code: int = 0
    ) -> None:
        self.passing = passing
        self.reason = reason
        self.summary = reason
        self.exit_code = exit_code
        self.cwd = "."
        self.timeout_seconds = 60.0
        self.elapsed_seconds = 0.05
        self.failures: tuple[str, ...] = (
            () if passing else ("tests/test_fake.py::test_fail",)
        )


def _make_fake_host_turn(
    run_dir: Path,
    *,
    dispatched_ids: list[str] | None = None,
    verdict: str = "VERIFIED_SPLIT",
    executor_disposition: str = "blocked",
    wire_dependency: bool = True,
    move_orig_out_of_pending: bool = False,
    invalid_prereq_lint: bool = False,
    tests_run: list[str] | None = None,
):
    effective_tests_run = (
        ["python3 -m pytest tests/test_demo.py"] if tests_run is None else tests_run
    )

    def _fake_turn(state, rd, item, *_args, **kwargs):
        item_id = str(item.get("id6") or "")
        if item_id not in (_ORIG_ID, _DEP_ID):
            # Pre-flight host probes (e.g. probe1) must not mutate the fixture repo or count as queue dispatch.
            return 0, "probe-ses", str(Path(rd) / "probe.jsonl"), ["probe"]
        is_verify = bool(
            kwargs.get("fresh_session") or kwargs.get("log_suffix") == "verify"
        )
        if is_verify:
            v_path = (
                Path(rd)
                / "outcomes"
                / f"{item['position']:02d}-{item['id6']}-verification.json"
            )
            v_path.write_text(
                json.dumps(
                    {
                        "verdict": verdict,
                        "tests_run": effective_tests_run,
                        "summary": f"Verifier recorded {verdict}",
                    }
                ),
                encoding="utf-8",
            )
            return 0, "vses-1", str(Path(rd) / "verify.jsonl"), ["verify"]

        if dispatched_ids is not None:
            dispatched_ids.append(str(item["id6"]))

        wt = Path(kwargs["work_dir"])
        if invalid_prereq_lint:
            bad_body = (
                "## Goal\n\n"
                "TODO: unfinished prerequisite plan.\n\n"
                "## Detailed Implementation Checklist (TODO)\n\n"
                "- [ ] E-01 TODO placeholder.\n"
            )
            _write_plan(
                wt,
                id6=_PREREQ_ID,
                order=3,
                slug="broken-prereq",
                status="to-review",
                item_dependencies="none",
                body=bad_body,
            )
        else:
            _write_plan(
                wt,
                id6=_PREREQ_ID,
                order=3,
                slug="split-prereq",
                status="to-review",
                item_dependencies="none",
            )

        if wire_dependency:
            artifact_meta.append(
                _ORIG_ID,
                [
                    {
                        "op": "set",
                        "fields": {"item_dependencies": f"executed:{_PREREQ_ID}"},
                    }
                ],
                dry_run=False,
                project_context=artifact_meta.legacy_context(wt),
                actor={"tool": "aw set"},
            )

        if move_orig_out_of_pending:
            orig_pending = next(
                (wt / ".aw" / "records" / "plans" / "pending").glob(f"*{_ORIG_ID}*")
            )
            sup_dir = wt / ".aw" / "records" / "plans" / "superseded"
            sup_dir.mkdir(parents=True, exist_ok=True)
            artifact_meta.append(
                _ORIG_ID,
                [
                    {
                        "op": "transition",
                        "from": "approved",
                        "to": "superseded",
                        "path": f"plans/superseded/{orig_pending.name}",
                        "message": "incorrectly moved original plan out of pending",
                    },
                    {"op": "unset", "fields": ["approval"]},
                ],
                dry_run=False,
                project_context=artifact_meta.legacy_context(wt),
                actor={"tool": "aw set"},
            )
            sup_file = sup_dir / orig_pending.name
            body_text = sup_file.read_text(encoding="utf-8")
            parts = body_text.split("---\n", 2)
            sup_file.write_text(
                f"---\n{parts[1]}---\nRETIRED 2026-08-29: moved out of pending.\n\n{parts[2]}",
                encoding="utf-8",
            )

        subprocess.run(["git", "add", "-A"], cwd=wt, check=True)
        subprocess.run(
            [
                "git",
                "commit",
                "-qm",
                f"{_ORIG_ID}: author split prerequisite {_PREREQ_ID}",
            ],
            cwd=wt,
            check=True,
        )
        out_path = Path(rd) / "outcomes" / f"{item['position']:02d}-{item['id6']}.json"
        out_path.write_text(
            json.dumps(
                {
                    "disposition": executor_disposition,
                    "summary": "Authored prerequisite split plan.",
                    "pushed": False,
                    "defect_report": {"state": "none-found", "findings": []},
                }
            ),
            encoding="utf-8",
        )
        return 0, "eses-1", str(Path(rd) / "exec.jsonl"), ["exec"]

    return _fake_turn


# ---------------------------------------------------------------------------
# E-01 / V-01: aw runs viewer and aw runs watch tests
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_run_viewer_verified_split_badge_and_column(tmp_path: Path) -> None:
    """run_viewer renders [verified-split] badge and non-failure split verification column."""
    repo, orig_plan, _ = _init_split_repo(tmp_path, include_dependent=False)
    step = run_viewer.StepSummary(
        position=1,
        id6=_ORIG_ID,
        setid="demo",
        action="execute",
        status="verified-split",
        configured_file=str(orig_plan.relative_to(repo)),
        stem=f"20260828-demo-01-{_ORIG_ID}-original-work",
        verification_status="verified-split",
        attempts_count=1,
        disposition="verified-split",
        artifact_type="plans",
        initial_status="approved",
    )

    plain_term = term_mod.Term(color=False)
    color_term = term_mod.Term(color=True)

    line_plain = run_viewer.format_step_line(step, plain_term)
    assert "[verified-split]" in line_plain
    assert "[verify-failed]" not in line_plain

    line_color = run_viewer.format_step_line(step, color_term)
    assert "[verified-split]" in term_mod.strip_ansi(line_color)

    audit = run_viewer.audit_step_artifact(step, repo)
    assert audit.difference_class == artifact_audit.CLASS_UNCHANGED
    assert not run_viewer.step_has_issue(audit, step)

    table_plain = run_viewer.render_steps_table([step], plain_term, repo_root=repo)
    assert "split" in table_plain
    assert "YES" not in table_plain

    table_color = run_viewer.render_steps_table([step], color_term, repo_root=repo)
    assert "\x1b[1;38;5;46msplit\x1b[0m" in table_color
    assert "verified-split" not in run_viewer._FAILED_FILTER_STATUSES


@pytest.mark.core
def test_runs_watch_verified_split_counted_as_success(tmp_path: Path) -> None:
    """runs_watch counts verified-split in _SUCCESS_STATUSES and not _FAIL_STATUSES."""
    assert "verified-split" in runs_watch._SUCCESS_STATUSES
    assert "verified-split" not in runs_watch._FAIL_STATUSES

    run_dir = tmp_path / "run-watch"
    run_dir.mkdir(parents=True)
    state = {
        "run_id": "run-watch",
        "queue": [
            {"position": 1, "id6": _ORIG_ID, "status": "verified-split"},
            {"position": 2, "id6": _DEP_ID, "status": "queued"},
        ],
    }
    fields = runs_watch._extract_status_fields(state, run_dir)
    assert fields["total_items"] == 2
    assert fields["items_passed"] == 1
    assert fields["items_failed"] == 0


# ---------------------------------------------------------------------------
# E-02 / V-02: dashboard, analytics, and artifact audit tests
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_run_dashboard_verified_split_end_state_and_outcome() -> None:
    """run_dashboard classifies verified-split as ok end-state and success outcome."""
    assert "verified-split" in run_dashboard._ITEM_OK
    assert run_dashboard.item_end_state("verified-split") == "ok"
    assert run_dashboard._outcome(None, "verify", "verified-split") == "success"
    assert (
        run_dashboard._outcome("verified-split", "execute", "verified-split")
        == "success"
    )
    assert run_dashboard._outcome("verified-split", "execute", None) == "success"


@pytest.mark.core
def test_run_analytics_verified_split_terminal_ok_and_dispatched(
    tmp_path: Path,
) -> None:
    """run_analytics marks verified-split as _TERMINAL_OK while excluding it from no-dispatch."""
    assert "verified-split" in run_analytics._TERMINAL_OK
    assert "verified-split" not in run_analytics._NO_DISPATCH_STATUSES

    run_dir = tmp_path / "run-20260828T000000Z-101"
    (run_dir / "sessions").mkdir(parents=True)
    session_log = run_dir / "sessions" / f"01-{_ORIG_ID}-a1.jsonl"
    session_log.write_text(
        json.dumps(
            {
                "type": "step_finish",
                "part": {
                    "cost": 0.05,
                    "tokens": {"input": 100, "output": 50, "total": 150},
                },
            }
        )
        + "\n",
        encoding="utf-8",
    )
    state = {
        "schema_version": 1,
        "run_id": run_dir.name,
        "created_at": "2026-08-28T00:00:00+00:00",
        "updated_at": "2026-08-28T00:01:00+00:00",
        "driver": {"path": str(tmp_path / "agent_workflows" / "runners" / "oc.py")},
        "manifest": str(tmp_path / "manifest.json"),
        "manifest_sha256": "a" * 64,
        "runbook": str(tmp_path / "runbook.md"),
        "runbook_sha256": "b" * 64,
        "repo": str(tmp_path / "repo"),
        "selectors": ["demo"],
        "set_sessions": {},
        "options": {"model": "provider/model"},
        "queue": [
            {
                "position": 1,
                "id6": _ORIG_ID,
                "setid": "demo",
                "status": "verified-split",
                "action": "execute",
                "attempts": [
                    {
                        "number": 1,
                        "started_at": "2026-08-28T00:00:00+00:00",
                        "ended_at": "2026-08-28T00:01:00+00:00",
                        "disposition": "verified-split",
                        "cost": 0.05,
                        "tokens": {"input": 100, "output": 50, "total": 150},
                        "log": str(session_log),
                    }
                ],
            }
        ],
    }
    (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")
    (run_dir / "events.jsonl").write_text(
        '{"at":"2026-08-28T00:00:00Z","event":"run-created"}\n', encoding="utf-8"
    )
    (run_dir / "execution-report.md").write_text("# report\n", encoding="utf-8")

    run_facts = run_analytics.build_run_facts(run_dir)
    ipd_facts = [
        f
        for f in run_facts.facts
        if f.grain is run_analytics.Grain.IPD and f.ipd_id6 == _ORIG_ID
    ]
    assert len(ipd_facts) == 1
    assert ipd_facts[0].quality_flags == ("ok",)


@pytest.mark.core
def test_artifact_audit_verified_split_pending_resolved_and_retired(
    tmp_path: Path,
) -> None:
    """artifact_audit accepts pending split plans and classifies later progress without regression."""
    assert artifact_audit.expected_dir_for_status("verified-split") == "pending"
    assert "verified-split" not in artifact_audit._RUN_SUCCESS_STATUSES

    pairs = artifact_audit.allowed_lifecycle_pairs("plans", "execute", "verified-split")
    assert ("approved", "pending") in pairs
    assert ("to-review", "pending") in pairs
    assert ("executed", "executed") not in pairs
    assert all(dir_name == "pending" for _, dir_name in pairs)

    # 1. Pending split plan -> CLASS_UNCHANGED
    repo, orig_plan, _ = _init_split_repo(
        tmp_path / "case-pending", include_dependent=False
    )
    ending_head = _git_out(repo, "rev-parse", "HEAD")
    ev_pending = artifact_audit.build_finalize_evidence_index(repo)
    audit_pending = artifact_audit.audit_artifact(
        repo,
        _ORIG_ID,
        orig_plan.stem,
        status="verified-split",
        configured_file=str(orig_plan.relative_to(repo)),
        evidence=ev_pending,
        ending_head=ending_head,
        artifact_type="plans",
        action="execute",
        initial_status="approved",
    )
    assert not audit_pending.has_discrepancy
    assert audit_pending.difference_class == artifact_audit.CLASS_UNCHANGED

    # 2. Later git-evidenced finalize to executed/ -> CLASS_RESOLVED (never CLASS_REGRESSED)
    exec_dir = repo / ".aw" / "records" / "plans" / "executed"
    exec_dir.mkdir(parents=True, exist_ok=True)
    artifact_meta.append(
        _ORIG_ID,
        [
            {
                "op": "transition",
                "from": "approved",
                "to": "executed",
                "path": f"plans/executed/{orig_plan.name}",
                "message": "finalized after prerequisites landed",
            },
            {
                "op": "finalize",
                "changed_paths": [],
                "scope_result": "within",
                "out_of_scope_paths": [],
                "widened_paths": [],
                "items": [],
                "turns": [],
            },
            {"op": "unset", "fields": ["approval"]},
        ],
        dry_run=False,
        project_context=artifact_meta.legacy_context(repo),
        actor={"tool": "aw ipd finalize"},
    )
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(
        [
            "git",
            "commit",
            "-qm",
            f"lifecycle({_ORIG_ID}): finalize {_ORIG_ID} -> executed",
        ],
        cwd=repo,
        check=True,
    )
    ev_resolved = artifact_audit.build_finalize_evidence_index(repo)
    audit_resolved = artifact_audit.audit_artifact(
        repo,
        _ORIG_ID,
        orig_plan.stem,
        status="verified-split",
        configured_file=str(orig_plan.relative_to(repo)),
        evidence=ev_resolved,
        ending_head=ending_head,
        artifact_type="plans",
        action="execute",
        initial_status="approved",
    )
    assert audit_resolved.difference_class == artifact_audit.CLASS_RESOLVED
    assert audit_resolved.difference_class != artifact_audit.CLASS_REGRESSED

    # 3. Later banner-evidenced retirement to superseded/ -> CLASS_RETIRED (never CLASS_REGRESSED)
    repo_ret, ret_plan, _ = _init_split_repo(
        tmp_path / "case-retired", include_dependent=False
    )
    ret_head = _git_out(repo_ret, "rev-parse", "HEAD")
    sup_dir = repo_ret / ".aw" / "records" / "plans" / "superseded"
    sup_dir.mkdir(parents=True, exist_ok=True)
    artifact_meta.append(
        _ORIG_ID,
        [
            {
                "op": "transition",
                "from": "approved",
                "to": "superseded",
                "path": f"plans/superseded/{ret_plan.name}",
                "message": "superseded after split",
            },
            {"op": "unset", "fields": ["approval"]},
        ],
        dry_run=False,
        project_context=artifact_meta.legacy_context(repo_ret),
        actor={"tool": "aw set"},
    )
    sup_file = sup_dir / ret_plan.name
    body_text = sup_file.read_text(encoding="utf-8")
    parts = body_text.split("---\n", 2)
    sup_file.write_text(
        f"---\n{parts[1]}---\nRETIRED 2026-08-29: superseded by split.\n\n{parts[2]}",
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "-A"], cwd=repo_ret, check=True)
    subprocess.run(
        ["git", "commit", "-qm", f"retire {_ORIG_ID}"], cwd=repo_ret, check=True
    )
    ev_retired = artifact_audit.build_finalize_evidence_index(repo_ret)
    audit_retired = artifact_audit.audit_artifact(
        repo_ret,
        _ORIG_ID,
        ret_plan.stem,
        status="verified-split",
        configured_file=str(ret_plan.relative_to(repo_ret)),
        evidence=ev_retired,
        ending_head=ret_head,
        artifact_type="plans",
        action="execute",
        initial_status="approved",
    )
    assert audit_retired.difference_class == artifact_audit.CLASS_RETIRED
    assert audit_retired.difference_class != artifact_audit.CLASS_REGRESSED


# ---------------------------------------------------------------------------
# E-03 / V-03: End-to-end oc and agy behavioral tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("host_label", ["oc", "agy"])
def test_authorized_verified_split_lands_tears_down_and_cascades_dependent(
    tmp_path: Path, host_label: str
) -> None:
    """Authorized split merges prerequisites, keeps original pending, tears down lane, and cascades dependent."""
    mod, spawn_name = _HOST_SPECS[host_label]
    repo, orig_plan, dep_plan = _init_split_repo(tmp_path, include_dependent=True)
    assert dep_plan is not None
    run_dir, _state, orig_item, _dep_item = _make_run_state(
        repo, orig_plan, dep_plan, validate=True
    )
    _record_human_split_answer(run_dir, orig_item, repo)

    dispatched: list[str] = []
    finalize_calls: list[Any] = []
    suite_calls: list[Path] = []
    real_finalize = mod.driver_finalize

    def _spy_finalize(*args: Any, **kwargs: Any) -> Any:
        finalize_calls.append(args)
        return real_finalize(*args, **kwargs)

    def _fake_suite(path: Path, _run_id: str = "") -> _FakeSuiteResult:
        suite_calls.append(Path(path))
        return _FakeSuiteResult(True, "combined split tree passed")

    with (
        mock.patch.object(
            mod,
            spawn_name,
            _make_fake_host_turn(
                run_dir, dispatched_ids=dispatched, verdict="VERIFIED_SPLIT"
            ),
        ),
        mock.patch.object(mod, "driver_finalize", _spy_finalize),
        mock.patch.object(mod, "run_suite_check", _fake_suite),
    ):
        mod.run_queue(run_dir, retry_incomplete=False)

    final_state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
    q_orig = next(it for it in final_state["queue"] if it["id6"] == _ORIG_ID)
    q_dep = next(it for it in final_state["queue"] if it["id6"] == _DEP_ID)

    # 1. Split commits landed on main, prerequisite exists, and original IPD wires executed:<prereq>.
    prereq_files = list(
        (repo / ".aw" / "records" / "plans" / "pending").glob(f"*{_PREREQ_ID}*")
    )
    assert len(prereq_files) == 1, "prerequisite plan must land on main"
    orig_meta_state = artifact_meta.read(
        _ORIG_ID, project_context=artifact_meta.legacy_context(repo)
    )
    assert orig_meta_state.fields.get("item_dependencies") == f"executed:{_PREREQ_ID}"
    assert orig_meta_state.status == "approved"

    # 2. Original IPD stays in pending/ and was never finalized.
    assert orig_plan.is_file()
    assert not (
        repo / ".aw" / "records" / "plans" / "executed" / orig_plan.name
    ).exists()
    assert finalize_calls == []
    assert len(suite_calls) >= 1, "combined-tree integration test gate must execute"

    # 3. Lane worktree and branch were removed; aw attention --check finds zero stranded lanes.
    lane_dir = repo / ".aw" / "worktrees" / _ORIG_ID
    assert not lane_dir.exists()
    assert not _branch_exists(repo, f"aw/lane/{_ORIG_ID}")
    _, base_drift = attention.scan(repo)
    stranded_drift = attention.stranded_lane_drift(repo)
    all_drift = list(base_drift) + list(stranded_drift)
    assert not any(
        getattr(d, "code", "") == "attention.lane-stranded" for d in all_drift
    )
    assert artifact_core.drift_exit_code(all_drift) == 0

    # 4. Dependent item cascaded to fail-depend and was never dispatched.
    assert q_dep["status"] == "fail-depend"
    assert dispatched == [_ORIG_ID]

    # 5. Run state, exit code, viewer, dashboard, and artifact audit all treat split as non-failure.
    assert q_orig["status"] == "verified-split"
    assert q_orig["verification_status"] == "verified-split"
    assert runner_shared.run_exit_code([q_orig], stopped=False) == 0
    assert run_dashboard.item_end_state(q_orig["status"]) == "ok"
    assert (
        run_dashboard._outcome(
            q_orig["status"], "execute", q_orig["verification_status"]
        )
        == "success"
    )
    assert (
        run_dashboard._outcome(None, "verify", q_orig["verification_status"])
        == "success"
    )

    summary = run_viewer.load_run_summary(run_dir, repo)
    assert summary is not None
    orig_step = next(s for s in summary.steps if s.id6 == _ORIG_ID)
    plain_term = term_mod.Term(color=False)
    step_line = run_viewer.format_step_line(orig_step, plain_term)
    assert "[verified-split]" in step_line
    ev_index = artifact_audit.build_finalize_evidence_index(repo)
    orig_audit = run_viewer.audit_step_artifact(orig_step, repo, evidence=ev_index)
    assert orig_audit.difference_class == artifact_audit.CLASS_UNCHANGED
    assert orig_audit.difference_class != artifact_audit.CLASS_REGRESSED
    assert not run_viewer.step_has_issue(orig_audit, orig_step)
    table_text = run_viewer.render_steps_table(
        [orig_step], plain_term, repo_root=repo, evidence=ev_index
    )
    assert "split" in table_text


@pytest.mark.parametrize("host_label", ["oc", "agy"])
def test_unauthorized_verified_split_without_human_answer_refuses(
    tmp_path: Path, host_label: str
) -> None:
    """VERIFIED_SPLIT without a recorded human answer refuses integration and preserves the lane."""
    mod, spawn_name = _HOST_SPECS[host_label]
    repo, orig_plan, _ = _init_split_repo(tmp_path, include_dependent=False)
    head_before = _git_out(repo, "rev-parse", "HEAD")
    run_dir, state, orig_item, _ = _make_run_state(repo, orig_plan, validate=True)

    with (
        mock.patch.object(
            mod, spawn_name, _make_fake_host_turn(run_dir, verdict="VERIFIED_SPLIT")
        ),
        mock.patch.object(
            mod, "run_suite_check", lambda *_a, **_k: _FakeSuiteResult(True)
        ),
    ):
        mod.execute_item(run_dir, state, orig_item, recovery=False)

    assert orig_item["status"] == "fail-verify"
    assert (
        orig_item.get("refusal", {}).get("code")
        == runner_shared.VERIFIED_SPLIT_REFUSAL_NO_HUMAN_ANSWER
    )
    assert _git_out(repo, "rev-parse", "HEAD") == head_before
    assert _branch_exists(repo, f"aw/lane/{_ORIG_ID}")
    assert (repo / ".aw" / "worktrees" / _ORIG_ID).is_dir()


@pytest.mark.parametrize("host_label", ["oc", "agy"])
def test_verified_split_missing_dependency_wiring_refuses(
    tmp_path: Path, host_label: str
) -> None:
    """VERIFIED_SPLIT refuses when prerequisite plan ID is missing from original IPD Item-Dependencies."""
    mod, spawn_name = _HOST_SPECS[host_label]
    repo, orig_plan, _ = _init_split_repo(tmp_path, include_dependent=False)
    head_before = _git_out(repo, "rev-parse", "HEAD")
    run_dir, state, orig_item, _ = _make_run_state(repo, orig_plan, validate=True)
    _record_human_split_answer(run_dir, orig_item, repo)

    with (
        mock.patch.object(
            mod,
            spawn_name,
            _make_fake_host_turn(
                run_dir, verdict="VERIFIED_SPLIT", wire_dependency=False
            ),
        ),
        mock.patch.object(
            mod, "run_suite_check", lambda *_a, **_k: _FakeSuiteResult(True)
        ),
    ):
        mod.execute_item(run_dir, state, orig_item, recovery=False)

    assert orig_item["status"] == "fail-verify"
    assert (
        orig_item.get("refusal", {}).get("code")
        == runner_shared.VERIFIED_SPLIT_REFUSAL_PLAN_STATE
    )
    assert _git_out(repo, "rev-parse", "HEAD") == head_before
    assert _branch_exists(repo, f"aw/lane/{_ORIG_ID}")
    assert (repo / ".aw" / "worktrees" / _ORIG_ID).is_dir()


@pytest.mark.parametrize("host_label", ["oc", "agy"])
def test_verified_split_original_plan_moved_out_of_pending_refuses(
    tmp_path: Path, host_label: str
) -> None:
    """VERIFIED_SPLIT refuses when the original IPD was moved out of pending/."""
    mod, spawn_name = _HOST_SPECS[host_label]
    repo, orig_plan, _ = _init_split_repo(tmp_path, include_dependent=False)
    head_before = _git_out(repo, "rev-parse", "HEAD")
    run_dir, state, orig_item, _ = _make_run_state(repo, orig_plan, validate=True)
    _record_human_split_answer(run_dir, orig_item, repo)

    with (
        mock.patch.object(
            mod,
            spawn_name,
            _make_fake_host_turn(
                run_dir,
                verdict="VERIFIED_SPLIT",
                wire_dependency=True,
                move_orig_out_of_pending=True,
            ),
        ),
        mock.patch.object(
            mod, "run_suite_check", lambda *_a, **_k: _FakeSuiteResult(True)
        ),
    ):
        mod.execute_item(run_dir, state, orig_item, recovery=False)

    assert orig_item["status"] == "fail-verify"
    assert (
        orig_item.get("refusal", {}).get("code")
        == runner_shared.VERIFIED_SPLIT_REFUSAL_PLAN_STATE
    )
    assert _git_out(repo, "rev-parse", "HEAD") == head_before
    assert _branch_exists(repo, f"aw/lane/{_ORIG_ID}")
    assert (repo / ".aw" / "worktrees" / _ORIG_ID).is_dir()


@pytest.mark.parametrize("host_label", ["oc", "agy"])
def test_verified_split_invalid_prereq_plan_failing_lint_refuses(
    tmp_path: Path, host_label: str
) -> None:
    """VERIFIED_SPLIT refuses when the newly authored split plan fails aw ipd lint."""
    mod, spawn_name = _HOST_SPECS[host_label]
    repo, orig_plan, _ = _init_split_repo(tmp_path, include_dependent=False)
    head_before = _git_out(repo, "rev-parse", "HEAD")
    run_dir, state, orig_item, _ = _make_run_state(repo, orig_plan, validate=True)
    _record_human_split_answer(run_dir, orig_item, repo)

    with (
        mock.patch.object(
            mod,
            spawn_name,
            _make_fake_host_turn(
                run_dir,
                verdict="VERIFIED_SPLIT",
                wire_dependency=True,
                invalid_prereq_lint=True,
            ),
        ),
        mock.patch.object(
            mod, "run_suite_check", lambda *_a, **_k: _FakeSuiteResult(True)
        ),
    ):
        mod.execute_item(run_dir, state, orig_item, recovery=False)

    assert orig_item["status"] == "fail-verify"
    assert (
        orig_item.get("refusal", {}).get("code")
        == runner_shared.VERIFIED_SPLIT_REFUSAL_CHECKS_FAILED
    )
    assert _git_out(repo, "rev-parse", "HEAD") == head_before
    assert _branch_exists(repo, f"aw/lane/{_ORIG_ID}")
    assert (repo / ".aw" / "worktrees" / _ORIG_ID).is_dir()


@pytest.mark.parametrize("host_label", ["oc", "agy"])
def test_verified_split_failing_integration_test_gate_refuses(
    tmp_path: Path, host_label: str
) -> None:
    """VERIFIED_SPLIT refuses when the combined-tree integration test gate fails."""
    mod, spawn_name = _HOST_SPECS[host_label]
    repo, orig_plan, _ = _init_split_repo(tmp_path, include_dependent=False)
    head_before = _git_out(repo, "rev-parse", "HEAD")
    run_dir, state, orig_item, _ = _make_run_state(repo, orig_plan, validate=True)
    _record_human_split_answer(run_dir, orig_item, repo)

    with (
        mock.patch.object(
            mod, spawn_name, _make_fake_host_turn(run_dir, verdict="VERIFIED_SPLIT")
        ),
        mock.patch.object(
            mod,
            "run_suite_check",
            lambda *_a, **_k: _FakeSuiteResult(
                False, "combined suite failed (fake)", exit_code=1
            ),
        ),
    ):
        mod.execute_item(run_dir, state, orig_item, recovery=False)

    assert orig_item["status"] == "fail-verify"
    assert _git_out(repo, "rev-parse", "HEAD") == head_before
    assert _branch_exists(repo, f"aw/lane/{_ORIG_ID}")
    assert (repo / ".aw" / "worktrees" / _ORIG_ID).is_dir()


@pytest.mark.parametrize("with_human_answer", [False, True])
@pytest.mark.parametrize("host_label", ["oc", "agy"])
def test_ordinary_blocked_verdict_refuses_with_and_without_human_answer(
    tmp_path: Path, host_label: str, with_human_answer: bool
) -> None:
    """Ordinary BLOCKED verifier verdict refuses integration with or without a human answer."""
    mod, spawn_name = _HOST_SPECS[host_label]
    repo, orig_plan, _ = _init_split_repo(tmp_path, include_dependent=False)
    head_before = _git_out(repo, "rev-parse", "HEAD")
    run_dir, state, orig_item, _ = _make_run_state(repo, orig_plan, validate=True)
    if with_human_answer:
        _record_human_split_answer(run_dir, orig_item, repo)

    with (
        mock.patch.object(
            mod, spawn_name, _make_fake_host_turn(run_dir, verdict="BLOCKED")
        ),
        mock.patch.object(
            mod, "run_suite_check", lambda *_a, **_k: _FakeSuiteResult(True)
        ),
    ):
        mod.execute_item(run_dir, state, orig_item, recovery=False)

    assert orig_item["status"] == "fail-verify"
    assert _git_out(repo, "rev-parse", "HEAD") == head_before
    assert _branch_exists(repo, f"aw/lane/{_ORIG_ID}")
    assert (repo / ".aw" / "worktrees" / _ORIG_ID).is_dir()


@pytest.mark.parametrize("validate", [True, False])
@pytest.mark.parametrize("host_label", ["oc", "agy"])
def test_executor_self_claimed_verified_split_refuses(
    tmp_path: Path, host_label: str, validate: bool
) -> None:
    """Executor self-claiming verified-split without verifier clearance never merges."""
    mod, spawn_name = _HOST_SPECS[host_label]
    repo, orig_plan, _ = _init_split_repo(tmp_path, include_dependent=False)
    head_before = _git_out(repo, "rev-parse", "HEAD")
    run_dir, state, orig_item, _ = _make_run_state(repo, orig_plan, validate=validate)
    _record_human_split_answer(run_dir, orig_item, repo)

    with (
        mock.patch.object(
            mod,
            spawn_name,
            _make_fake_host_turn(
                run_dir,
                verdict="BLOCKED",
                executor_disposition="verified-split",
            ),
        ),
        mock.patch.object(
            mod, "run_suite_check", lambda *_a, **_k: _FakeSuiteResult(True)
        ),
    ):
        mod.execute_item(run_dir, state, orig_item, recovery=False)

    if validate:
        assert orig_item["status"] == "fail-verify"
    else:
        assert (
            runner_shared.outcome_precedence_disposition(
                "pending", {"disposition": "verified-split"}
            )
            == "fail-gate"
        )
        assert orig_item["status"] in ("fail-gate", "queued")
        assert orig_item["status"] != runner_shared.VERIFIED_SPLIT_STATUS
        assert not orig_item.get("integrated")
    assert _git_out(repo, "rev-parse", "HEAD") == head_before
    assert _branch_exists(repo, f"aw/lane/{_ORIG_ID}")
    assert (repo / ".aw" / "worktrees" / _ORIG_ID).is_dir()
