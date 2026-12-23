"""Behavioral regression tests for Kiro review-sweep session continuity and recovery (IPD 68jot-noy13).

Covers backlog `39dam-gud72` and spec `72zaw-gop28` R-03/R-05 strictly via observable
behavior and outcomes (`GUIDING_PRINCIPLES.md` P16; zero source-code pinning, zero live
or paid host calls), reusing `tests/fake_kiro_cli.py` and `tests/test_kiro_runipd.py`.

Tier split (IPD `31pup-tad57`): two fast behavioral invariants (unsafe fresh-retry refusal
checks and non-isolated session scratch reuse) carry per-test `@pytest.mark.core`. The
multi-turn fake-Kiro queue-and-worktree sweep tests and cross-worktree isolation suite stay
in the thorough tier (`make test-all`, `aw suite --thorough`, or an explicit-path run of
this file). Zero tests were deleted.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from agent_workflows import (
    artifact_meta,
    host_capability_registry as hcr,
    runner_shared,
)
from agent_workflows.engine import shim_command_name
from agent_workflows.runners import kiro as kiro_runner
from tests.fake_kiro_cli import (
    FakeKiroScenario,
    install_fake_kiro_cli,
    v3_qualified_scenario,
)
from tests.record_builder import RecordBuilder
from tests.support import coordinator_role
from tests.test_kiro_runipd import (
    _clean_kiro_env,
    _init_git_repo,
    _lane_outcome_relpath,
    qualified_v3_registry_path,  # noqa: F401
)


@pytest.fixture(scope="module")
def v3_registry_path(
    qualified_v3_registry_path: Path,  # noqa: F811
) -> Path:
    return qualified_v3_registry_path


def _add_to_review_plan(
    repo_root: Path,
    *,
    id6: str,
    order: int,
    slug: str,
    setid: str = "kirosweep",
    scope_paths: str = "src/demo.txt",
    commit: bool = True,
) -> Path:
    plan_path = Path(
        RecordBuilder(repo_root).plan(
            id6=id6,
            title=f"Kiro review plan {id6}",
            slug=slug,
            when="2026-12-12",
            plan_role="child",
            set=setid,
            order=order,
            status="to-review",
            approval=None,
            readiness=None,
            scope_paths=scope_paths,
            item_dependencies="none",
            priority="medium",
            work_kind="feature",
            author="test",
            highest_e_allocated="01",
            body=(
                "## Goal\nCreate a demo deliverable in an isolated Kiro lane.\n\n"
                "## Detailed Implementation Checklist (TODO)\n"
                "- [ ] E-01 Create the demo file.\n"
                "  - Depends on: none\n"
                "  - Expected outcome: demo file exists.\n"
                "  - Execution state: pending\n\n"
                "## Project conventions discovered (Step 0)\n- demo convention.\n\n"
                "## Findings\ndemo findings.\n\n"
                f"## Proposed changes (ordered, validatable)\n1. {scope_paths}: create.\n\n"
                "## Deferred / out of scope (with reason)\nnone.\n\n"
                "## Scope check\n- Over-scope: none.\n- Under-scope: none.\n\n"
                "## Required tests / validation\nOffline verification.\n\n"
                "## Spec / documentation sync\nN/A.\n\n"
                "## Open questions\nNone.\n\n"
                "## Validation and cross-check (verify before reporting done)\n"
                "- [ ] V-01 validates E-01\n"
                "  - Required evidence: file exists.\n"
                "  - Observed evidence:\n"
                "  - Result: pending\n\n"
                "## Approval and execution gate\n- Size assessment: standard\n"
            ),
        )
    )
    if commit:
        subprocess.run(["git", "add", ".aw/records"], cwd=repo_root, check=True)
        subprocess.run(
            ["git", "commit", "-qm", f"add review plan {id6}"],
            cwd=repo_root,
            check=True,
        )
    return plan_path


def _review_turn_write_files(
    repo: Path,
    *,
    run_id: str,
    position: int,
    id6: str,
    setid: str,
    order: int,
    plan_path: Path,
) -> dict[str, str]:
    """Build deterministic files a fake Kiro review turn writes to mark a plan reviewed."""
    rel_plan = plan_path.relative_to(repo).as_posix()
    plan_text = plan_path.read_text(encoding="utf-8")
    updated_plan = plan_text.replace("status: to-review", "status: reviewed", 1)

    meta_rel = f".aw/records/meta/{id6}.jsonl"
    meta_path = repo / meta_rel
    existing_meta = meta_path.read_text(encoding="utf-8").splitlines()
    last_seq = len(existing_meta)
    review_rel = (
        f".aw/records/reviews/20261212-{setid}-{order:02d}-{id6}-plan.review.md"
    )

    review_ev = json.dumps(
        {
            "actor": {"tool": "aw meta log-review"},
            "append": last_seq + 1,
            "at": "2026-12-12T12:00:00+00:00",
            "findings_summary": "No defects found.",
            "op": "review",
            "readiness": "go-pending-approval",
            "review_depth": "standard",
            "review_kind": "gate",
            "review_ref": review_rel,
            "reviewer": "kiro/test",
            "round": 1,
            "seq": last_seq + 1,
            "v": 1,
            "verdict": "APPROVE WITH REVISIONS APPLIED",
        },
        sort_keys=True,
    )
    transition_ev = json.dumps(
        {
            "actor": {"tool": "aw set"},
            "append": last_seq + 2,
            "at": "2026-12-12T12:00:01+00:00",
            "from": "to-review",
            "message": "APPROVE WITH REVISIONS APPLIED",
            "op": "transition",
            "seq": last_seq + 2,
            "to": "reviewed",
            "v": 1,
        },
        sort_keys=True,
    )
    updated_meta = "\n".join([*existing_meta, review_ev, transition_ev]) + "\n"

    review_mirror = artifact_meta.render_review_mirror(id6, "ipd")
    review_doc = (
        review_mirror + f"# Review findings: ipd {id6}\n\n"
        "## Round 1\n\n"
        "### Findings\n\n"
        "| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
    )

    outcome_rel = _lane_outcome_relpath(run_id, position, id6)
    outcome_doc = json.dumps(
        {
            "disposition": "reviewed",
            "verdict": "APPROVE WITH REVISIONS APPLIED",
            "defect_report": {"state": "none-found", "findings": []},
            "pushed": False,
        }
    )
    return {
        rel_plan: updated_plan,
        meta_rel: updated_meta,
        review_rel: review_doc,
        outcome_rel: outcome_doc,
    }


def _review_start_args(
    repo: Path,
    selectors: list[str],
    *,
    kiro_executable: Path,
    run_id: str,
    retry_budget: int = 0,
) -> Any:
    parser = kiro_runner.build_parser()
    argv = [
        "start",
        *selectors,
        "--action",
        "review",
        "--repo",
        str(repo),
        "--kiro",
        str(kiro_executable),
        "--run-id",
        run_id,
        "--retry-budget",
        str(retry_budget),
        "--quiet",
    ]
    return parser.parse_args(argv)


def _chat_invocations(install: Any) -> list[dict[str, Any]]:
    return [
        rec
        for rec in install.read_invocations()
        if len(rec.get("argv", [])) >= 2 and rec["argv"][1] == "chat"
    ]


def _read_events(run_dir: Path) -> list[dict[str, Any]]:
    events_path = run_dir / "events.jsonl"
    if not events_path.is_file():
        return []
    return [
        json.loads(line)
        for line in events_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_review_sweep_continuation_reuses_creator_kiro_home(
    tmp_path: Path, v3_registry_path: Path
) -> None:
    """Two reviews in one sweep worktree share the creator's KIRO_HOME and session id."""
    repo = tmp_path / "repo"
    _init_git_repo(repo)
    p1 = _add_to_review_plan(
        repo, id6="krv001", order=1, slug="first-rev", commit=False
    )
    p2 = _add_to_review_plan(
        repo, id6="krv002", order=2, slug="second-rev", commit=True
    )

    run_id = "run-kiro-rev-continue"
    install = install_fake_kiro_cli(
        tmp_path / "fake-v3",
        v3_qualified_scenario(
            scripted_turns=[
                {
                    "session_id": "kiro-sweep-0001",
                    "write_files": _review_turn_write_files(
                        repo,
                        run_id=run_id,
                        position=1,
                        id6="krv001",
                        setid="kirosweep",
                        order=1,
                        plan_path=p1,
                    ),
                },
                {
                    "write_files": _review_turn_write_files(
                        repo,
                        run_id=run_id,
                        position=2,
                        id6="krv002",
                        setid="kirosweep",
                        order=2,
                        plan_path=p2,
                    ),
                },
            ]
        ),
    )

    args = _review_start_args(
        repo, ["kirosweep"], kiro_executable=install.executable, run_id=run_id
    )
    with (
        mock.patch.dict(
            os.environ,
            _clean_kiro_env(registry_path=v3_registry_path),
            clear=True,
        ),
        coordinator_role(),
    ):
        run_dir = kiro_runner.initialize_run(args)
        rc = kiro_runner.run_queue(run_dir)

    assert rc == 0
    state = runner_shared.load_state(run_dir)
    assert [it["status"] for it in state["queue"]] == ["reviewed", "reviewed"]
    assert state[runner_shared.REVIEW_SWEEP_SESSION_KEY] == "kiro-sweep-0001"
    assert "kiro-sweep-0001" in state.get("kiro_session_scratch", {})

    chats = _chat_invocations(install)
    assert len(chats) == 2
    assert chats[0]["exit_code"] == 0
    assert chats[1]["exit_code"] == 0
    assert "--resume-id" not in chats[0]["argv"]
    resume_idx = chats[1]["argv"].index("--resume-id")
    assert chats[1]["argv"][resume_idx + 1] == "kiro-sweep-0001"
    assert chats[1]["kiro_home"] == chats[0]["kiro_home"]
    assert chats[1]["cwd"] == chats[0]["cwd"]


def test_unavailable_review_session_recovers_in_fresh_session_and_continues(
    tmp_path: Path, v3_registry_path: Path
) -> None:
    """When a resumed review session disappears, clear stale refs, retry once fresh, and continue."""
    repo = tmp_path / "repo"
    _init_git_repo(repo)
    p1 = _add_to_review_plan(repo, id6="krv101", order=1, slug="rev-one", commit=False)
    p2 = _add_to_review_plan(repo, id6="krv102", order=2, slug="rev-two", commit=False)
    p3 = _add_to_review_plan(repo, id6="krv103", order=3, slug="rev-three", commit=True)

    run_id = "run-kiro-rev-recover"
    install = install_fake_kiro_cli(
        tmp_path / "fake-v3",
        FakeKiroScenario(
            session_not_found_message="No session found with id {id}",
            scripted_turns=[
                # Turn 0: review 1 succeeds, creating kiro-sweep-1001
                {
                    "session_id": "kiro-sweep-1001",
                    "write_files": _review_turn_write_files(
                        repo,
                        run_id=run_id,
                        position=1,
                        id6="krv101",
                        setid="kirosweep",
                        order=1,
                        plan_path=p1,
                    ),
                },
                # Turn 1: review 2 resume hits drop_sessions -> session_not_found
                {
                    "drop_sessions": True,
                },
                # Turn 2: review 2 fresh-session retry succeeds with new session
                {
                    "session_id": "kiro-sweep-1002",
                    "write_files": _review_turn_write_files(
                        repo,
                        run_id=run_id,
                        position=2,
                        id6="krv102",
                        setid="kirosweep",
                        order=2,
                        plan_path=p2,
                    ),
                },
                # Turn 3: review 3 resumes kiro-sweep-1002 and succeeds
                {
                    "write_files": _review_turn_write_files(
                        repo,
                        run_id=run_id,
                        position=3,
                        id6="krv103",
                        setid="kirosweep",
                        order=3,
                        plan_path=p3,
                    ),
                },
            ],
        ),
    )

    args = _review_start_args(
        repo, ["kirosweep"], kiro_executable=install.executable, run_id=run_id
    )
    with (
        mock.patch.dict(
            os.environ,
            _clean_kiro_env(registry_path=v3_registry_path),
            clear=True,
        ),
        coordinator_role(),
    ):
        run_dir = kiro_runner.initialize_run(args)
        rc = kiro_runner.run_queue(run_dir)

    assert rc == 0
    state = runner_shared.load_state(run_dir)
    assert [it["status"] for it in state["queue"]] == [
        "reviewed",
        "reviewed",
        "reviewed",
    ]
    assert state[runner_shared.REVIEW_SWEEP_SESSION_KEY] == "kiro-sweep-1002"
    assert "kiro-sweep-1001" not in state.get("kiro_session_worktrees", {})
    assert "kiro-sweep-1001" not in state.get("kiro_session_scratch", {})
    assert "kiro-sweep-1002" in state.get("kiro_session_scratch", {})

    chats = _chat_invocations(install)
    assert len(chats) == 4
    # Turn 1 failed resume
    assert chats[1]["exit_code"] == 1
    assert "--resume-id" in chats[1]["argv"]
    assert (
        chats[1]["argv"][chats[1]["argv"].index("--resume-id") + 1] == "kiro-sweep-1001"
    )
    # Turn 2 fresh retry without --resume-id carrying full review command
    assert chats[2]["exit_code"] == 0
    assert "--resume-id" not in chats[2]["argv"]
    expected_cmd = (
        f"/{shim_command_name('plan-review')} {p2.relative_to(repo).as_posix()}"
    )
    assert expected_cmd in chats[2]["argv"][-1]
    # Turn 3 resumed new session in its creator's KIRO_HOME
    assert chats[3]["exit_code"] == 0
    assert (
        chats[3]["argv"][chats[3]["argv"].index("--resume-id") + 1] == "kiro-sweep-1002"
    )
    assert chats[3]["kiro_home"] == chats[2]["kiro_home"]

    events = _read_events(run_dir)
    unavail_events = [
        ev for ev in events if ev.get("event") == "kiro-resume-session-unavailable"
    ]
    assert len(unavail_events) == 1
    assert unavail_events[0]["id6"] == "krv102"
    assert unavail_events[0]["session_id"] == "kiro-sweep-1001"
    assert unavail_events[0]["recovery"] == "fresh-session-retry"
    assert (
        "No session found with id kiro-sweep-1001" in unavail_events[0]["error_message"]
    )

    # Both the failed resume log and the fresh-session retry log stay on disk.
    failed_log = runner_shared.attempt_log_path(
        run_dir, state["queue"][1], 1, suffix=""
    )
    fresh_log = runner_shared.attempt_log_path(
        run_dir, state["queue"][1], 1, suffix="fresh-session"
    )
    assert failed_log.is_file()
    assert fresh_log.is_file()


def test_unavailable_review_session_retry_failure_stops_loop_and_runs_next_review(
    tmp_path: Path, v3_registry_path: Path
) -> None:
    """When the single fresh retry also fails, item 2 ends failed-safely and item 3 still succeeds."""
    repo = tmp_path / "repo"
    _init_git_repo(repo)
    p1 = _add_to_review_plan(repo, id6="krv201", order=1, slug="rev-one", commit=False)
    _add_to_review_plan(repo, id6="krv202", order=2, slug="rev-two", commit=False)
    p3 = _add_to_review_plan(repo, id6="krv203", order=3, slug="rev-three", commit=True)

    run_id = "run-kiro-rev-retry-fails"
    install = install_fake_kiro_cli(
        tmp_path / "fake-v3",
        v3_qualified_scenario(
            scripted_turns=[
                # Turn 0: review 1 succeeds
                {
                    "session_id": "kiro-sweep-2001",
                    "write_files": _review_turn_write_files(
                        repo,
                        run_id=run_id,
                        position=1,
                        id6="krv201",
                        setid="kirosweep",
                        order=1,
                        plan_path=p1,
                    ),
                },
                # Turn 1: review 2 resume hits drop_sessions -> session_not_found
                {"drop_sessions": True},
                # Turn 2: review 2 fresh retry ALSO fails
                {"stream_mode": "run_error_nonzero"},
                # Turn 3: review 3 runs fresh (stale sweep session was cleared) and succeeds
                {
                    "session_id": "kiro-sweep-2003",
                    "write_files": _review_turn_write_files(
                        repo,
                        run_id=run_id,
                        position=3,
                        id6="krv203",
                        setid="kirosweep",
                        order=3,
                        plan_path=p3,
                    ),
                },
            ]
        ),
    )

    args = _review_start_args(
        repo, ["kirosweep"], kiro_executable=install.executable, run_id=run_id
    )
    with (
        mock.patch.dict(
            os.environ,
            _clean_kiro_env(registry_path=v3_registry_path),
            clear=True,
        ),
        coordinator_role(),
    ):
        run_dir = kiro_runner.initialize_run(args)
        rc = kiro_runner.run_queue(run_dir)

    assert rc != 0
    state = runner_shared.load_state(run_dir)
    assert [it["status"] for it in state["queue"]] == [
        "reviewed",
        "failed-safely",
        "reviewed",
    ]
    assert state[runner_shared.REVIEW_SWEEP_SESSION_KEY] == "kiro-sweep-2003"

    chats = _chat_invocations(install)
    # Exactly 4 invocations: rev1, rev2-resume-fail, rev2-fresh-fail, rev3-fresh-ok (no retry loop).
    assert len(chats) == 4
    assert "--resume-id" in chats[1]["argv"]
    assert chats[1]["exit_code"] == 1
    assert "--resume-id" not in chats[2]["argv"]
    assert chats[2]["exit_code"] == 1
    assert "--resume-id" not in chats[3]["argv"]
    assert chats[3]["exit_code"] == 0

    events = _read_events(run_dir)
    unavail_events = [
        ev for ev in events if ev.get("event") == "kiro-resume-session-unavailable"
    ]
    assert len(unavail_events) == 1
    assert unavail_events[0]["recovery"] == "fresh-session-retry"


@pytest.mark.core
def test_no_unsafe_fresh_retry_on_execute_non_primary_or_already_retried(
    tmp_path: Path, v3_registry_path: Path
) -> None:
    """Execute turns, non-primary review prompts, and already-retried attempts never retry fresh."""
    repo = tmp_path / "repo"
    _init_git_repo(repo)
    install = install_fake_kiro_cli(
        tmp_path / "fake-v3",
        FakeKiroScenario(
            session_not_found_message="No session found with id {id}",
            scripted_turns=[
                {"drop_sessions": True},
                {"drop_sessions": True},
                {"drop_sessions": True},
            ],
        ),
    )

    run_dir = tmp_path / "run-unsafe"
    run_dir.mkdir(parents=True, exist_ok=True)
    primary_prompt = run_dir / "primary.prompt.md"
    primary_prompt.write_text("/aw-plan-review plan.ipd.md\n", encoding="utf-8")
    step_prompt = run_dir / "step2.prompt.md"
    step_prompt.write_text("Continue step 2 from prior context.\n", encoding="utf-8")

    binding = kiro_runner._build_host_queue_binding()

    def _base_state() -> dict[str, Any]:
        return {
            "repo": str(repo),
            "run_id": "run-unsafe",
            "queue": [],
            "options": {
                "kiro_executable": str(install.executable),
                "output_mode": "quiet",
                "self_finalize": False,
            },
            "kiro_session_worktrees": {},
            "kiro_session_scratch": {},
        }

    with mock.patch.dict(
        os.environ,
        _clean_kiro_env(registry_path=v3_registry_path),
        clear=True,
    ):
        # Case A: non-review (execute) turn -> recovery=none, reason=not-a-review
        st_exec = _base_state()
        exec_item: dict[str, Any] = {
            "id6": "kex001",
            "position": 1,
            "action": "execute",
            "attempts": [{"prompt": str(primary_prompt)}],
        }
        st_exec["queue"] = [exec_item]
        with pytest.raises(
            runner_shared.HostSpawnError,
            match="resumed Kiro session kiro-exec-dead is unavailable",
        ):
            binding.spawn_executor(
                st_exec,
                run_dir,
                exec_item,
                primary_prompt,
                repo,
                None,
                repo / "plan.md",
                1,
                "kiro-exec-dead",
                False,
            )

        # Case B: review turn with non-primary (steps continuation) prompt -> not-the-primary-prompt
        st_step = _base_state()
        step_item: dict[str, Any] = {
            "id6": "kst002",
            "position": 2,
            "action": "review",
            "attempts": [{"prompt": str(primary_prompt)}],
        }
        st_step["queue"] = [step_item]
        with pytest.raises(
            runner_shared.HostSpawnError,
            match="resumed Kiro session kiro-step-dead is unavailable",
        ):
            binding.spawn_executor(
                st_step,
                run_dir,
                step_item,
                step_prompt,
                repo,
                None,
                repo / "plan.md",
                1,
                "kiro-step-dead",
                False,
            )

        # Case C: review turn whose attempt already carries kiro_fresh_session_retry -> already-retried
        st_again = _base_state()
        again_item: dict[str, Any] = {
            "id6": "kag003",
            "position": 3,
            "action": "review",
            "attempts": [
                {
                    "prompt": str(primary_prompt),
                    "kiro_fresh_session_retry": {
                        "unavailable_session_id": "kiro-earlier",
                        "at": "2026-12-12T00:00:00Z",
                    },
                }
            ],
        }
        st_again["queue"] = [again_item]
        with pytest.raises(
            runner_shared.HostSpawnError,
            match="resumed Kiro session kiro-again-dead is unavailable",
        ):
            binding.spawn_executor(
                st_again,
                run_dir,
                again_item,
                primary_prompt,
                repo,
                None,
                repo / "plan.md",
                1,
                "kiro-again-dead",
                False,
            )

    # Exactly 3 chat invocations total: none of the three unsafe cases retried.
    chats = _chat_invocations(install)
    assert len(chats) == 3

    unavail_events = [
        ev
        for ev in _read_events(run_dir)
        if ev.get("event") == "kiro-resume-session-unavailable"
    ]
    assert [(ev["id6"], ev["recovery"], ev["reason"]) for ev in unavail_events] == [
        ("kex001", "none", "not-a-review"),
        ("kst002", "none", "not-the-primary-prompt"),
        ("kag003", "none", "already-retried"),
    ]

    # Helper checks: code match, message-only match, and non-matching classifications.
    assert kiro_runner._is_kiro_session_unavailable(
        {
            "classification": hcr.KIRO_OUTCOME_RUN_ERROR,
            "error_code": "session_not_found",
        }
    )
    assert kiro_runner._is_kiro_session_unavailable(
        {
            "classification": hcr.KIRO_OUTCOME_RUN_ERROR,
            "error_message": "No session found with id abc-123",
        }
    )
    assert kiro_runner._is_kiro_session_unavailable(
        {"classification": hcr.KIRO_OUTCOME_RUN_ERROR, "error_message": "failed"},
        terminal_event={"code": "session_not_found"},
    )
    assert not kiro_runner._is_kiro_session_unavailable(
        {"classification": hcr.KIRO_OUTCOME_RUN_ERROR, "error_message": "tool denied"}
    )
    assert not kiro_runner._is_kiro_session_unavailable(
        {
            "classification": hcr.KIRO_OUTCOME_NONZERO_EXIT,
            "error_message": "Unknown session abc",
        }
    )


def test_isolation_intact_execute_lanes_verifiers_containment_and_cross_worktree(
    tmp_path: Path, v3_registry_path: Path
) -> None:
    """Distinct lanes, fresh verifiers, boundary containment, non-poisoning, and cross-worktree refusal."""
    repo = tmp_path / "repo"
    _init_git_repo(repo)
    lane_a = tmp_path / "lane-a"
    lane_b = tmp_path / "lane-b"
    lane_a.mkdir()
    lane_b.mkdir()
    outside_dir = tmp_path / "outside-escape"
    outside_dir.mkdir()

    run_dir = tmp_path / "run-iso"
    run_dir.mkdir()
    prompt_file = run_dir / "p.md"
    prompt_file.write_text("Execute task.\n", encoding="utf-8")

    install = install_fake_kiro_cli(
        tmp_path / "fake-v3",
        v3_qualified_scenario(
            scripted_turns=[
                {"session_id": "kiro-lane-a-ses"},
                {"session_id": "kiro-lane-b-ses"},
                {"session_id": "kiro-verify-a-ses"},
                {"stream_mode": "run_error_nonzero"},
            ]
        ),
    )

    state: dict[str, Any] = {
        "repo": str(repo),
        "run_id": "run-iso",
        "queue": [],
        "options": {
            "kiro_executable": str(install.executable),
            "output_mode": "quiet",
            "self_finalize": False,
        },
        "kiro_session_worktrees": {},
        "kiro_session_scratch": {},
    }
    item_a: dict[str, Any] = {"id6": "kis001", "position": 1, "action": "execute"}
    item_b: dict[str, Any] = {"id6": "kis002", "position": 2, "action": "execute"}

    with mock.patch.dict(
        os.environ,
        _clean_kiro_env(registry_path=v3_registry_path),
        clear=True,
    ):
        rc_a, sid_a, _, _ = kiro_runner.run_kiro_turn(
            state, run_dir, item_a, prompt_file, 1, work_dir=str(lane_a)
        )
        rc_b, sid_b, _, _ = kiro_runner.run_kiro_turn(
            state, run_dir, item_b, prompt_file, 1, work_dir=str(lane_b)
        )
        rc_v, _, _, _ = kiro_runner.run_kiro_turn(
            state,
            run_dir,
            item_a,
            prompt_file,
            1,
            fresh_session=True,
            is_verifier=True,
            log_suffix="verify",
            work_dir=str(lane_a),
        )

        assert rc_a == 0 and sid_a == "kiro-lane-a-ses"
        assert rc_b == 0 and sid_b == "kiro-lane-b-ses"
        assert rc_v == 0

        # Failed turn must NOT overwrite an existing kiro_session_scratch binding.
        orig_scratch_a = state["kiro_session_scratch"]["kiro-lane-a-ses"]
        # Create a symlink inside lane_a's scratch boundary pointing outside -> must be ignored.
        boundary_a = lane_a.resolve() / kiro_runner.LANE_SCRATCH_SUBDIR / "run-iso"
        escape_link = boundary_a / "escape-link"
        escape_link.symlink_to(outside_dir)
        state["kiro_session_scratch"]["kiro-escape-ses"] = str(escape_link)
        state["kiro_session_scratch"]["kiro-outside-ses"] = str(outside_dir)
        state["kiro_session_scratch"]["kiro-missing-ses"] = str(boundary_a / "gone-id6")

        sr_escape, kh_escape, _ = kiro_runner._lane_kiro_paths(
            state,
            run_dir,
            item_a,
            str(lane_a),
            is_verifier=False,
            attempt_no=2,
            resume_session_id="kiro-escape-ses",
        )
        assert sr_escape == boundary_a / "kis001"
        assert kh_escape == boundary_a / "kis001" / "kiro_home"

        sr_out, _, _ = kiro_runner._lane_kiro_paths(
            state,
            run_dir,
            item_a,
            str(lane_a),
            is_verifier=False,
            attempt_no=2,
            resume_session_id="kiro-outside-ses",
        )
        assert sr_out == boundary_a / "kis001"

        sr_miss, _, _ = kiro_runner._lane_kiro_paths(
            state,
            run_dir,
            item_a,
            str(lane_a),
            is_verifier=False,
            attempt_no=2,
            resume_session_id="kiro-missing-ses",
        )
        assert sr_miss == boundary_a / "kis001"

        # Non-isolated boundary containment check as well.
        state["kiro_session_scratch"]["kiro-no-wt-outside"] = str(outside_dir)
        sr_nowt, _, _ = kiro_runner._lane_kiro_paths(
            state,
            run_dir,
            item_a,
            None,
            is_verifier=False,
            attempt_no=1,
            resume_session_id="kiro-no-wt-outside",
        )
        assert sr_nowt == (run_dir / "sessions").resolve() / "kiro-lane-kis001"

        # Failed turn on item_b with kiro-lane-a-ses in lane_a must not poison orig_scratch_a.
        rc_fail, _, _, _ = kiro_runner.run_kiro_turn(
            state,
            run_dir,
            item_b,
            prompt_file,
            2,
            session_id="kiro-lane-a-ses",
            work_dir=str(lane_a),
        )
        assert rc_fail != 0
        assert state["kiro_session_scratch"]["kiro-lane-a-ses"] == orig_scratch_a

        # Cross-worktree resume is refused BEFORE launching kiro-cli.
        chats_before = len(_chat_invocations(install))
        with pytest.raises(kiro_runner.DriverError, match="cross-worktree"):
            kiro_runner.run_kiro_turn(
                state,
                run_dir,
                item_b,
                prompt_file,
                2,
                session_id="kiro-lane-a-ses",
                work_dir=str(lane_b),
            )
        assert len(_chat_invocations(install)) == chats_before

    chats = _chat_invocations(install)
    assert chats[0]["kiro_home"] != chats[1]["kiro_home"]
    assert "kiro_home_verify/attempt-1" in chats[2]["kiro_home"].replace("\\", "/")
    assert "--resume-id" not in chats[2]["argv"]

    ignored = [
        ev
        for ev in _read_events(run_dir)
        if ev.get("event") == "kiro-session-scratch-binding-ignored"
    ]
    assert [(ev["session_id"], ev["reason"]) for ev in ignored] == [
        ("kiro-escape-ses", "outside-boundary"),
        ("kiro-outside-ses", "outside-boundary"),
        ("kiro-missing-ses", "missing-directory"),
        ("kiro-no-wt-outside", "outside-boundary"),
    ]


@pytest.mark.core
def test_non_isolated_set_session_reuses_run_sessions_scratch(
    tmp_path: Path, v3_registry_path: Path
) -> None:
    """Without a worktree (F-06), resuming a Set session reuses the creator's run-sessions KIRO_HOME."""
    repo = tmp_path / "repo"
    _init_git_repo(repo)
    run_dir = tmp_path / "run-nowt"
    run_dir.mkdir()
    prompt_file = run_dir / "p.md"
    prompt_file.write_text("No-worktree turn.\n", encoding="utf-8")

    install = install_fake_kiro_cli(
        tmp_path / "fake-v3",
        v3_qualified_scenario(scripted_turns=[{"session_id": "kiro-nowt-0001"}, {}]),
    )
    state: dict[str, Any] = {
        "repo": str(repo),
        "run_id": "run-nowt",
        "queue": [],
        "options": {
            "kiro_executable": str(install.executable),
            "output_mode": "quiet",
            "self_finalize": False,
        },
        "kiro_session_worktrees": {},
        "kiro_session_scratch": {},
    }
    item1: dict[str, Any] = {"id6": "knw001", "position": 1, "action": "execute"}
    item2: dict[str, Any] = {"id6": "knw002", "position": 2, "action": "execute"}

    with mock.patch.dict(
        os.environ,
        _clean_kiro_env(registry_path=v3_registry_path),
        clear=True,
    ):
        rc1, sid1, _, _ = kiro_runner.run_kiro_turn(
            state, run_dir, item1, prompt_file, 1, work_dir=None
        )
        rc2, sid2, _, _ = kiro_runner.run_kiro_turn(
            state, run_dir, item2, prompt_file, 1, session_id=sid1, work_dir=None
        )

    assert rc1 == 0 and sid1 == "kiro-nowt-0001"
    assert rc2 == 0 and sid2 == "kiro-nowt-0001"
    chats = _chat_invocations(install)
    assert len(chats) == 2
    assert chats[1]["kiro_home"] == chats[0]["kiro_home"]
    assert str((run_dir / "sessions").resolve()) in chats[1]["kiro_home"]
