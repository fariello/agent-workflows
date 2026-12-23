"""Behavioral tests for pre-migration baselines in runner no-go clearing.

IPD 70gun-juh43 (backlog 35reg-roq41). Exercises real git repositories migrated with
``tools.migrations.m0001_metadata_v2.run(repo, apply=True, commit=True)`` and asserts on
returned ``ReviewBaseline`` snapshots, ``ClearingDecision`` results, and recorded
``run_nogo_answer_clearing`` attempt fields.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Sequence, Tuple
from unittest import mock

import pytest

from agent_workflows import (
    artifact_meta,
    plan_readiness,
    render_stream,
    review_rereview,
    runner_shared,
)
from tests.test_m0001_roundtrip import _commit_all, _git, _init_git_repo
from tools.migrations import m0001_metadata_v2

REPO_ROOT = Path(__file__).resolve().parent.parent
PLAN_ID6 = "lg0001"
PLAN_FILENAME = f"20261101-demo-01-{PLAN_ID6}-legacy-nogo-clearing.ipd.md"
REPLY_NO = "The answer only clarifies wording.\nAW-MATERIAL: no"


def _legacy_plan_text(
    *,
    status: str,
    e01_text: str,
    history_lines: Sequence[str],
    id6: str = PLAN_ID6,
    scope_paths: str = "README.md",
) -> str:
    history_block = "\n".join(history_lines)
    return (
        f"# IPD: Legacy no-go clearing fixture ({id6})\n\n"
        f"- Id: {id6}\n"
        f"- Status: {status}\n"
        "- Set: demo\n"
        "- Order: 1\n"
        "- Kind: child\n"
        "- Priority: medium\n"
        "- Work-Kind: chore\n"
        "- Item-Dependencies: none\n"
        f"- Scope-Paths: {scope_paths}\n"
        "- Short-Description: Legacy plan migrated to metadata v2\n\n"
        "## Goal\n\n"
        "Verify pre-migration review baselines survive metadata migration in no-go clearing.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "### Task group 1: work\n\n"
        f"- [ ] E-01 {e01_text}\n"
        "  - Depends on: none\n"
        "  - Expected outcome: done\n"
        "  - Execution state: pending\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: check.\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n\n"
        "## Workflow history\n\n"
        f"{history_block}\n"
    )


def _setup_migrated_reviewed_fixture(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    name: str,
    include_approval: bool = False,
) -> Tuple[Path, Path]:
    repo = _init_git_repo(tmp_path, monkeypatch, name=name)
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    plan_dir = repo / ".aw" / "records" / "plans" / "pending"
    plan_dir.mkdir(parents=True, exist_ok=True)
    plan_path = plan_dir / PLAN_FILENAME

    plan_path.write_text(
        _legacy_plan_text(
            status="reviewed",
            e01_text="Original item",
            history_lines=["- 2026-11-01 /plan-review (reviewer): APPROVE"],
        ),
        encoding="utf-8",
    )
    _commit_all(repo, f"plan-review: review {PLAN_ID6}")

    if include_approval:
        plan_path.write_text(
            _legacy_plan_text(
                status="approved",
                e01_text="Original item",
                history_lines=[
                    "- 2026-11-02 approved (aw set, --by-human): human approval",
                    "- 2026-11-01 /plan-review (reviewer): APPROVE",
                ],
            ),
            encoding="utf-8",
        )
        _commit_all(repo, f"chore(records): approve {PLAN_ID6}")

    applied = m0001_metadata_v2.run(repo, apply=True, commit=True)
    assert applied["applied"] is True
    return repo, plan_path


def _read_current_state(repo: Path) -> Any:
    ctx = artifact_meta.legacy_context(repo)
    with artifact_meta.ephemeral_if_uninitialized():
        return artifact_meta.read(PLAN_ID6, project_context=ctx)


def _edit_e01_and_commit(repo: Path, plan_path: Path, old: str, new: str) -> None:
    text = plan_path.read_text(encoding="utf-8")
    assert old in text
    plan_path.write_text(text.replace(old, new, 1), encoding="utf-8")
    _commit_all(repo, f"chore(plans): edit E-01 in {PLAN_ID6}")


@pytest.mark.core
def test_migrated_reviewed_only_clears(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-04 test 1: unchanged migrated reviewed-only plan clears with inline baseline Scope-Paths."""
    repo, plan_path = _setup_migrated_reviewed_fixture(
        tmp_path, monkeypatch, name="reviewed_only"
    )

    baseline = plan_readiness.last_plan_review_baseline_detail(repo, plan_path)
    assert baseline is not None
    assert baseline.scope_paths == ["README.md"]
    assert baseline.state is None

    cur_state = _read_current_state(repo)
    cur_scope_paths = (cur_state.fields or {}).get("scope_paths")
    decision = review_rereview.evaluate_nogo_clearing(
        baseline.text,
        plan_path.read_text(encoding="utf-8"),
        REPLY_NO,
        reviewed_commit=baseline.commit,
        reviewed_scope_paths=baseline.scope_paths,
        current_scope_paths=cur_scope_paths,
        reviewed_state=baseline.state,
        current_state=cur_state,
    )
    assert decision.action == "clear"
    assert decision.contract_changed is False


def test_migrated_approval_only_clears(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-04 test 2: pre-migration approval after plan-review still clears after migration."""
    repo, plan_path = _setup_migrated_reviewed_fixture(
        tmp_path, monkeypatch, name="approval_only", include_approval=True
    )

    baseline = plan_readiness.last_plan_review_baseline_detail(repo, plan_path)
    assert baseline is not None
    assert baseline.scope_paths == ["README.md"]
    assert baseline.state is None

    cur_state = _read_current_state(repo)
    cur_scope_paths = (cur_state.fields or {}).get("scope_paths")
    decision = review_rereview.evaluate_nogo_clearing(
        baseline.text,
        plan_path.read_text(encoding="utf-8"),
        REPLY_NO,
        reviewed_commit=baseline.commit,
        reviewed_scope_paths=baseline.scope_paths,
        current_scope_paths=cur_scope_paths,
        reviewed_state=baseline.state,
        current_state=cur_state,
    )
    assert decision.action == "clear"
    assert decision.contract_changed is False


def test_migrated_later_substantive_edit_triggers_targeted_rereview(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-04 test 3: post-migration E-01 edit triggers targeted-rereview with contract_changed=True."""
    repo, plan_path = _setup_migrated_reviewed_fixture(
        tmp_path, monkeypatch, name="later_substantive_edit"
    )
    _edit_e01_and_commit(repo, plan_path, "Original item", "Edited after migration")

    baseline = plan_readiness.last_plan_review_baseline_detail(repo, plan_path)
    assert baseline is not None

    cur_state = _read_current_state(repo)
    cur_scope_paths = (cur_state.fields or {}).get("scope_paths")
    decision = review_rereview.evaluate_nogo_clearing(
        baseline.text,
        plan_path.read_text(encoding="utf-8"),
        REPLY_NO,
        reviewed_commit=baseline.commit,
        reviewed_scope_paths=baseline.scope_paths,
        current_scope_paths=cur_scope_paths,
        reviewed_state=baseline.state,
        current_state=cur_state,
    )
    assert decision.action == "targeted-rereview"
    assert decision.contract_changed is True


def test_migrated_later_scope_change_triggers_targeted_rereview(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-04 test 4: adding a scope path post-migration triggers targeted-rereview and accurate diff."""
    repo, plan_path = _setup_migrated_reviewed_fixture(
        tmp_path, monkeypatch, name="later_scope_change"
    )

    env = dict(os.environ)
    prev_py = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        f"{REPO_ROOT}{os.pathsep}{prev_py}" if prev_py else str(REPO_ROOT)
    )
    env["AW_NO_REEXEC"] = "1"
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "agent_workflows",
            "ipd",
            "scope",
            "add",
            PLAN_ID6,
            "docs/x.md",
            "--yes",
            "--dir",
            str(repo),
        ],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"

    if _git(repo, "status", "--porcelain").stdout.strip():
        _commit_all(repo, f"chore(records): add docs/x.md scope to {PLAN_ID6}")

    baseline = plan_readiness.last_plan_review_baseline_detail(repo, plan_path)
    assert baseline is not None
    assert baseline.scope_paths == ["README.md"]

    cur_state = _read_current_state(repo)
    cur_scope_paths = (cur_state.fields or {}).get("scope_paths")
    current_text = plan_path.read_text(encoding="utf-8")
    decision = review_rereview.evaluate_nogo_clearing(
        baseline.text,
        current_text,
        REPLY_NO,
        reviewed_commit=baseline.commit,
        reviewed_scope_paths=baseline.scope_paths,
        current_scope_paths=cur_scope_paths,
        reviewed_state=baseline.state,
        current_state=cur_state,
    )
    assert decision.action == "targeted-rereview"
    assert decision.contract_changed is True

    cdiff = plan_readiness.review_contract_diff(
        baseline.text,
        current_text,
        reviewed_scope_paths=baseline.scope_paths,
        current_scope_paths=cur_scope_paths,
    )
    assert cdiff["scope_paths_added"] == ["docs/x.md"]


@pytest.mark.core
def test_post_migration_baseline_clears_with_replayed_state(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-04 test 5: post-migration plan-review commit returns a replayed state and clears."""
    repo, plan_path = _setup_migrated_reviewed_fixture(
        tmp_path, monkeypatch, name="post_migration_baseline"
    )
    ctx = artifact_meta.legacy_context(repo)
    with artifact_meta.ephemeral_if_uninitialized():
        artifact_meta.append(
            PLAN_ID6,
            [{"op": "note", "message": "post-migration review pass"}],
            project_context=ctx,
        )
    _commit_all(repo, f"plan-review: re-review {PLAN_ID6}")

    baseline = plan_readiness.last_plan_review_baseline_detail(repo, plan_path)
    assert baseline is not None
    assert baseline.state is not None
    assert baseline.scope_paths == ["README.md"]

    cur_state = _read_current_state(repo)
    cur_scope_paths = (cur_state.fields or {}).get("scope_paths")
    decision = review_rereview.evaluate_nogo_clearing(
        baseline.text,
        plan_path.read_text(encoding="utf-8"),
        REPLY_NO,
        reviewed_commit=baseline.commit,
        reviewed_scope_paths=baseline.scope_paths,
        current_scope_paths=cur_scope_paths,
        reviewed_state=baseline.state,
        current_state=cur_state,
    )
    assert decision.action == "clear"
    assert decision.contract_changed is False


def test_runner_nogo_answer_clearing_unchanged_and_edited_migrated_plan(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-04 test 6: real runner_shared.run_nogo_answer_clearing clears unchanged plan and re-reviews after edit."""
    repo, plan_path = _setup_migrated_reviewed_fixture(
        tmp_path, monkeypatch, name="runner_path"
    )

    def _run_clearing(
        run_name: str,
        sid: str,
        *,
        mock_review_seq: bool = False,
    ) -> Tuple[int, dict[str, Any]]:
        run_dir = tmp_path / run_name
        run_dir.mkdir()
        sessions_dir = run_dir / "sessions"
        sessions_dir.mkdir(parents=True, exist_ok=True)

        attempt: dict[str, Any] = {"attempt": 1}
        item: dict[str, Any] = {
            "position": 1,
            "id6": PLAN_ID6,
            "setid": "demo",
            "action": "review",
            "configured_file": plan_path.relative_to(repo).as_posix(),
            "status": "running",
            "attempts": [attempt],
        }
        state: dict[str, Any] = {
            "schema_version": runner_shared.SCHEMA_VERSION,
            "run_id": run_dir.name,
            "repo": str(repo),
            "options": {},
            "queue": [item],
        }
        prompt_path = runner_shared.write_prompt(run_dir, item, "nogo prompt", 1)
        pal = render_stream.Palette(False)

        def _spawn_executor(
            *_args: Any,
        ) -> Tuple[int, str | None, Path, list[str]]:
            log_file = sessions_dir / f"01-{PLAN_ID6}-attempt-1-nogo-answer.jsonl"
            log_file.write_text(
                json.dumps(
                    {
                        "type": "text",
                        "sessionID": sid,
                        "part": {"text": REPLY_NO},
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            return 0, sid, log_file, ["fake"]

        recheck_patch = mock.patch(
            "agent_workflows.readiness_recheck.apply_recheck_with_stale_findings",
            return_value=(mock.Mock(may_write=True, refusals=[]), []),
        )
        if mock_review_seq:
            review_log = sessions_dir / f"01-{PLAN_ID6}-attempt-1-review.jsonl"
            review_log.write_text("", encoding="utf-8")
            with (
                recheck_patch,
                mock.patch(
                    "agent_workflows.runner_shared.run_review_sequence",
                    return_value=(0, sid, review_log, ["fake"]),
                ),
            ):
                rc, _out_sid, _lp, _argv = runner_shared.run_nogo_answer_clearing(
                    prompt_path,
                    None,
                    render_stream.StreamTracker(),
                    plan_path,
                    1,
                    None,
                    False,
                    answers=[{"question": "Q1", "answer": "Use option A"}],
                    state=state,
                    item=item,
                    run_dir=run_dir,
                    repo=repo,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    spawn_executor=_spawn_executor,
                    save_state=lambda rd, st: runner_shared.save_state(rd, st),
                    append_jsonl=runner_shared.append_jsonl,
                    pal=pal,
                    attempt=attempt,
                )
        else:
            with recheck_patch:
                rc, _out_sid, _lp, _argv = runner_shared.run_nogo_answer_clearing(
                    prompt_path,
                    None,
                    render_stream.StreamTracker(),
                    plan_path,
                    1,
                    None,
                    False,
                    answers=[{"question": "Q1", "answer": "Use option A"}],
                    state=state,
                    item=item,
                    run_dir=run_dir,
                    repo=repo,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    spawn_executor=_spawn_executor,
                    save_state=lambda rd, st: runner_shared.save_state(rd, st),
                    append_jsonl=runner_shared.append_jsonl,
                    pal=pal,
                    attempt=attempt,
                )
        return rc, attempt

    rc1, attempt1 = _run_clearing("run-nogo-unchanged", "ses" + "_" + "migrated01")
    assert rc1 == 0
    assert attempt1["nogo_clearing_decision"] == "clear"
    assert attempt1["nogo_contract_changed"] is False

    _edit_e01_and_commit(repo, plan_path, "Original item", "Edited after migration")
    rc2, attempt2 = _run_clearing(
        "run-nogo-edited", "ses" + "_" + "migrated02", mock_review_seq=True
    )
    assert rc2 == 0
    assert attempt2["nogo_clearing_decision"] == "targeted-rereview"
    assert attempt2["nogo_contract_changed"] is True
