"""End-to-end runner integration tests for standing reusable IPD execution (Set reuseipd Order 02).

Covers IPD 43kim-mis86 strictly through observable behavior and outcomes:
- pure-ASCII reusable execute/verifier prompts and scrubbed IPD-REUSE-INSTANCE retry notices
- clean mutating reusable run, product commit integration, begin-receipt consumption, autoclose skip,
  and consecutive multi-run execution under distinct run IDs
- clean read-only zero-commit reusable run and dirty read-only lane refusal
- immediate pre-remand containment on IPD-REUSE-SOURCE-STABLE (with and without --validate) and
  IPD-REUSE-NO-TERMINAL-MOVE (committed move and mirror flip), plus dependent cascade
- bounded retry and exhaustion on incomplete or malformed IPD-REUSE-INSTANCE payloads
- dependency-edge and cascade_dependency_blocked protection for executed:<reusable-id6>
- run inspection rendering in aw runs (run_viewer) and aw runs show (run_cli._run_show)
- static reachability proof via run_evidence.prove_predicate_reachability
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import subprocess
import types
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any, Callable, Sequence
from unittest import mock

import pytest

from agent_workflows import (
    artifact_audit,
    ipd_lifecycle,
    reusable_ipd,
    run_cli,
    run_evidence,
    run_viewer,
    runner_shared,
)
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests.conformance_matrix import LEDGER_FIXTURE_RUN_ID, seed_ledger_fixture
from tests.record_builder import RecordBuilder
from tests.support import clone_template_git_repo


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    return proc.stdout.strip()


def _init_repo_with_reusable_plan(
    repo: Path,
    *,
    plan_id: str = "reu431",
    setid: str = "reuset",
    scope_paths: str = "src/product.txt",
    extra_dependent_id: str | None = None,
) -> tuple[Path, Path | None]:
    clone_template_git_repo(repo, with_commit=False)
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/runs/\n.aw/worktrees/\n", encoding="utf-8"
    )
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "product.txt").write_text("v0\n", encoding="utf-8")

    reusable_plan = Path(
        RecordBuilder(repo).plan(
            plan_id=plan_id,
            set_name=setid,
            order=1,
            when="2026-12-29",
            slug="standing-runbook",
            status="reusable",
            disposition="reusable",
            scope_paths=scope_paths,
            item_dependencies="none",
        )
    )

    dep_plan: Path | None = None
    if extra_dependent_id:
        dep_plan = Path(
            RecordBuilder(repo).plan(
                plan_id=extra_dependent_id,
                set_name=setid,
                order=2,
                when="2026-12-29",
                slug="dependent-child",
                status="approved",
                disposition="pending",
                scope_paths="src/dependent.txt",
                item_dependencies=f"executed:{plan_id}",
            )
        )

    _git(repo, "add", ".gitignore", "src", ".aw/records")
    _git(repo, "commit", "-q", "-m", "init standing reusable plan repo")
    return reusable_plan, dep_plan


def _write_lane_outcome(
    lane_root: Path,
    *,
    run_id: str,
    item: dict[str, Any],
    attempt_no: int,
    payload: dict[str, Any],
) -> Path:
    out_dir = (
        lane_root
        / ".aw"
        / "state"
        / "lane-submissions"
        / run_id
        / f"{item['position']:02d}-{item['id6']}"
        / f"attempt-{attempt_no}"
        / "outcomes"
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{item['position']:02d}-{item['id6']}.json"
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return out_path


def _valid_reusable_instance_payload(
    *, evidence: str = "pytest -q -> 1 passed in 0.04s"
) -> dict[str, Any]:
    return {
        "e_items": {"E-01": {"execution_state": "performed"}},
        "v_items": {
            "V-01": {
                "result": "pass",
                "observed_evidence": evidence,
                "evidence_bindings": [
                    {
                        "kind": "command",
                        "ref": "pytest:tests/test_product.py",
                        "sha256": hashlib.sha256(evidence.encode("utf-8")).hexdigest(),
                    }
                ],
            }
        },
    }


@pytest.fixture(autouse=True)
def _clear_worker_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Allow in-process ipd_lifecycle.begin calls when pytest itself runs inside a worker lane."""
    for key in ("AW_EXECUTION_ROLE", "AW_RUN_ID", "AW_ITEM_ID6"):
        monkeypatch.delenv(key, raising=False)


def _make_driver_module(
    repo: Path,
    *,
    backlog_close_calls: list[str] | None = None,
) -> types.SimpleNamespace:
    """Build a lightweight host driver namespace using real ipd_lifecycle.begin and real git integration."""

    def _driver_begin(
        r: Path,
        id6: str,
        actor: str,
        *,
        isolated: bool = False,
        run_id: str | None = None,
        **_kwargs: Any,
    ) -> tuple[int, str]:
        plan_p = runner_shared.resolve_plan_path(r, "", id6)
        res = ipd_lifecycle.begin(
            r,
            plan_p,
            actor,
            timestamp=runner_shared.utc_now(),
            run_id=run_id,
        )
        return res.exit_code, res.message

    def _run_suite_check(r: Path, _run_id: str = "") -> runner_shared.SuiteCheckResult:
        return runner_shared.SuiteCheckResult(
            passing=True,
            exit_code=0,
            summary="1 passed in 0.01s",
            reason="ok",
            cwd=str(r),
            timeout_seconds=60.0,
            elapsed_seconds=0.01,
        )

    def _run_checked(argv: Sequence[str], cwd: Any = None, env: Any = None) -> str:
        return runner_shared.run_checked(
            argv,
            cwd=cwd,
            env=env,
            env_builder=runner_shared.pinned_child_env,
        )

    def _integrate_lane_branch(
        r: Path,
        handle: Any,
        id6: str,
        validation_runner: Any = None,
        **_kwargs: Any,
    ) -> tuple[bool, str, str]:
        return runner_shared.integrate_lane_branch(
            r,
            handle,
            id6,
            lambda _cwd, _head: (True, "ok"),
            run_checked=_run_checked,
            host_label="aw oc run",
            action_kind="execute",
        )

    def _process_backlog_close(*args: Any, **kwargs: Any) -> dict[str, Any]:
        if backlog_close_calls is not None:
            backlog_close_calls.append("process_backlog_close")
        return {"closed": False}

    def _save_state(run_dir: Path, state: dict[str, Any]) -> None:
        runner_shared.save_state(
            run_dir,
            state,
            write_report=lambda rd, st: runner_shared.write_report(
                rd, st, labels=runner_shared.OC_HOST_LABELS
            ),
        )

    def _write_report(run_dir: Path, state: dict[str, Any]) -> None:
        runner_shared.write_report(run_dir, state, labels=runner_shared.OC_HOST_LABELS)

    return types.SimpleNamespace(
        driver_begin=_driver_begin,
        run_suite_check=_run_suite_check,
        integrate_lane_branch=_integrate_lane_branch,
        process_backlog_close=_process_backlog_close,
        save_state=_save_state,
        write_report=_write_report,
        driver_actor=lambda state: "opencode/test-model",
        run_checked=_run_checked,
    )


def _make_run_state(
    repo: Path,
    run_id: str,
    queue: list[dict[str, Any]],
    *,
    validate: bool = False,
    isolate: bool = True,
    retry_budget: int = 2,
) -> tuple[Path, dict[str, Any]]:
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    for sub in ("prompts", "logs", "outcomes", "sessions"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)
    state: dict[str, Any] = {
        "schema_version": runner_shared.SCHEMA_VERSION,
        "run_id": run_id,
        "repo": str(repo),
        "created_at": "2026-12-30T00:00:00Z",
        "driver": {"id": runner_shared.OC_HOST_LABELS.id, "path": None, "sha256": None},
        "host_capabilities": {
            "host": "opencode",
            "descriptor": {"supports_fresh_verifier_session": True},
        },
        "options": {
            "isolate_worktree": isolate,
            "isolate_execute": isolate,
            "self_finalize": True,
            "validate": validate,
            "no_verify": False,
            "no_audit": False,
            "output_mode": "clean",
            "verbosity": 0,
            "retry_budget": retry_budget,
        },
        "queue": queue,
        "set_sessions": {},
        "session_turn_counts": {},
    }
    runner_shared.save_state(
        run_dir,
        state,
        write_report=lambda rd, st: runner_shared.write_report(
            rd, st, labels=runner_shared.OC_HOST_LABELS
        ),
    )
    return run_dir, state


def _make_binding(
    driver_mod: types.SimpleNamespace,
    spawn_executor: Callable[..., tuple[int, str | None, Path, list[str]]],
    spawn_verifier: Callable[..., tuple[int, str | None, Path, list[str]]]
    | None = None,
) -> runner_shared.HostQueueBinding:
    def _default_verifier(
        st: dict[str, Any],
        rd: Path,
        it: dict[str, Any],
        prompt_path: Path,
        work_dir: Path | str | None,
        tracker: Any,
        plan_path: Path,
        attempt_no: int,
    ) -> tuple[int, str | None, Path, list[str]]:
        out = rd / "outcomes" / f"{it['position']:02d}-{it['id6']}-verification.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "id6": it["id6"],
                    "verdict": "VERIFIED",
                    "summary": "verified",
                    "evidence": ["checked"],
                    "tests_run": ["python3 -m pytest tests/test_product.py"],
                    "corrections_made": [],
                }
            ),
            encoding="utf-8",
        )
        log_p = rd / "logs" / f"{it['id6']}-verify.jsonl"
        log_p.write_text('{"event":"verified"}\n', encoding="utf-8")
        return 0, "ver-ses-1", log_p, ["opencode", "verify"]

    def _default_followup(
        req: runner_shared.FollowupTurnRequest,
    ) -> tuple[int, str | None, Path, list[str]]:
        log_p = req.run_dir / "logs" / f"{req.item['id6']}-followup.jsonl"
        log_p.write_text('{"event":"followup"}\n', encoding="utf-8")
        return 0, req.session_id, log_p, ["opencode", "followup"]

    return runner_shared.HostQueueBinding(
        host_labels=runner_shared.OC_HOST_LABELS,
        host_key="oc",
        driver_label="opencode",
        runner_label="oc",
        spawn_executor=spawn_executor,
        spawn_verifier=spawn_verifier or _default_verifier,
        spawn_followup=_default_followup,
        driver_module=driver_mod,
    )


@pytest.mark.core
class TestReusablePromptsAndRetryNotices:
    """Validate E-01: reusable execute/verifier prompts, retry notices, pure ASCII, and non-reusable parity."""

    def test_reusable_execute_and_verifier_prompts_are_pure_ascii_and_consistent(
        self, tmp_path: Path
    ) -> None:
        run_dir = tmp_path / "run"
        lane_root = tmp_path / "lane"
        lane_root.mkdir()
        reusable_plan = (
            tmp_path
            / ".aw"
            / "records"
            / "plans"
            / "reusable"
            / "20261229-reuset-01-reu431-standing-runbook.ipd.md"
        )
        reusable_plan.parent.mkdir(parents=True, exist_ok=True)
        reusable_plan.write_text(
            "---\nid: reu431\nstatus: reusable\n---\n", encoding="utf-8"
        )

        item: dict[str, Any] = {
            "position": 1,
            "id6": "reu431",
            "setid": "reuset",
            "initial_status": "reusable",
            "configured_file": ".aw/records/plans/reusable/20261229-reuset-01-reu431-standing-runbook.ipd.md",
            "attempts": [],
        }

        for mod in (oc_runipd, agy_runipd):
            for self_finalize in (True, False):
                state = {
                    "run_id": "run-20261230T000000Z-1",
                    "repo": str(tmp_path),
                    "options": {"self_finalize": self_finalize},
                }
                exec_prompt = mod.build_prompt(
                    item, state, run_dir, reusable_plan, False, lane_root=lane_root
                )
                ver_prompt = mod.build_verifier_prompt(
                    item, state, run_dir, reusable_plan
                )

                for surface, prompt in (
                    ("exec", exec_prompt),
                    ("verifier", ver_prompt),
                ):
                    non_ascii = sorted({ch for ch in prompt if ord(ch) > 127})
                    assert (
                        non_ascii == []
                    ), f"non-ASCII {non_ascii} in {mod.__name__} {surface}"
                    one_off_notice = ipd_lifecycle.runner_owns_lifecycle_notice(
                        self_finalize, run_id=state["run_id"]
                    )
                    assert one_off_notice not in prompt
                    assert runner_shared.V_ITEM_REQUIRED_EVIDENCE_RULE not in prompt

                assert "## Reusable IPD execution rules" in exec_prompt
                assert "reusable_instance" in exec_prompt
                assert "e_items" in exec_prompt and "v_items" in exec_prompt
                assert "evidence_bindings" in exec_prompt
                assert "IPD-REUSE-SOURCE-STABLE" in exec_prompt
                assert "IPD-REUSE-NO-TERMINAL-MOVE" in exec_prompt

                assert "Standing Reusable IPD" in ver_prompt
                assert "reusable_instance" in ver_prompt
                assert "edited or moved" in ver_prompt

    def test_reusable_instance_retry_notice_reads_item_payload_and_scrubs_paths(
        self, tmp_path: Path
    ) -> None:
        run_dir = tmp_path / "run"
        lane_root = tmp_path / "worktree-lane"
        lane_root.mkdir()
        outside_path = str(tmp_path / "secret-driver-dir" / "state.json")
        reusable_plan = (
            tmp_path
            / ".aw"
            / "records"
            / "plans"
            / "reusable"
            / "20261229-reuset-01-reu431-standing-runbook.ipd.md"
        )
        item: dict[str, Any] = {
            "position": 1,
            "id6": "reu431",
            "setid": "reuset",
            "initial_status": "reusable",
            "reusable_instance_retry_count": 1,
            "reusable_instance_refusal": {
                "code": "IPD-REUSE-INSTANCE",
                "reason": f"missing V-01 evidence_bindings while reading {outside_path}",
                "findings": [
                    "V-01 lacks structured evidence_bindings",
                    f"out-of-scope edit near {outside_path}",
                ],
                "attempt": 1,
                "budget": 2,
            },
            "attempts": [{"attempt": 1, "disposition": "queued"}],
        }
        state = {
            "run_id": "run-20261230T000000Z-2",
            "repo": str(tmp_path),
            "options": {"self_finalize": True},
        }

        assert runner_shared.build_reusable_instance_retry_notice(item, False) == ""

        notice = runner_shared.build_reusable_instance_retry_notice(
            item, True, lane_root=lane_root
        )
        assert "IPD-REUSE-INSTANCE" in notice
        assert "V-01 lacks structured evidence_bindings" in notice
        assert outside_path not in notice
        assert sorted({ch for ch in notice if ord(ch) > 127}) == []

        recovery_prompt = oc_runipd.build_prompt(
            item, state, run_dir, reusable_plan, True, lane_root=lane_root
        )
        assert "V-01 lacks structured evidence_bindings" in recovery_prompt
        assert outside_path not in recovery_prompt
        assert sorted({ch for ch in recovery_prompt if ord(ch) > 127}) == []

    def test_one_off_approved_and_audit_prompts_unchanged(self, tmp_path: Path) -> None:
        run_dir = tmp_path / "run"
        pending_plan = (
            tmp_path
            / ".aw"
            / "records"
            / "plans"
            / "pending"
            / "20261229-demo-01-abc123-one-off.ipd.md"
        )
        state = {
            "run_id": "run-20261230T000000Z-3",
            "repo": str(tmp_path),
            "options": {"self_finalize": True},
        }
        item_approved = {
            "position": 1,
            "id6": "abc123",
            "setid": "demo",
            "initial_status": "approved",
            "attempts": [],
        }
        item_no_initial = {
            "position": 1,
            "id6": "abc123",
            "setid": "demo",
            "attempts": [],
        }

        p1 = oc_runipd.build_prompt(item_approved, state, run_dir, pending_plan, False)
        p2 = oc_runipd.build_prompt(
            item_no_initial, state, run_dir, pending_plan, False
        )
        assert p1 == p2
        assert "## Reusable IPD execution rules" not in p1
        assert runner_shared.V_ITEM_REQUIRED_EVIDENCE_RULE in p1
        assert (
            ipd_lifecycle.runner_owns_lifecycle_notice(True, run_id=state["run_id"])
            in p1
        )

        v1 = oc_runipd.build_verifier_prompt(
            item_approved, state, run_dir, pending_plan
        )
        v2 = oc_runipd.build_verifier_prompt(
            item_no_initial, state, run_dir, pending_plan
        )
        assert v1 == v2
        assert "# Independent Rigorous Verification of Executed IPD" in v1

        # audit=True always routes to the audit prompt even if the item carries reusable metadata
        item_reusable = {**item_approved, "initial_status": "reusable"}
        a1 = oc_runipd.build_verifier_prompt(
            item_approved, state, run_dir, pending_plan, audit=True
        )
        a2 = oc_runipd.build_verifier_prompt(
            item_reusable, state, run_dir, pending_plan, audit=True
        )
        assert a1 == a2
        assert "# Independent Audit of an Already-Executed IPD" in a1


class TestReusableIpdRunnerExecution:
    """Validate E-02: mutating/read-only execution, multi-run, containment, retry, and edge guards.

    Heavy multi-worktree/multi-run integration tests run in explicit-path and thorough-tier runs;
    the fast dependency-edge/cascade and non-isolated execution invariants carry ``@pytest.mark.core``.
    """

    def test_clean_mutating_run_and_consecutive_second_run(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        reusable_plan, _ = _init_repo_with_reusable_plan(repo)
        orig_bytes = reusable_plan.read_bytes()
        orig_sha = hashlib.sha256(orig_bytes).hexdigest()

        backlog_calls: list[str] = []
        driver_mod = _make_driver_module(repo, backlog_close_calls=backlog_calls)

        def _run_once(run_id: str, new_content: str) -> tuple[Path, dict[str, Any]]:
            item: dict[str, Any] = {
                "position": 1,
                "id6": "reu431",
                "setid": "reuset",
                "order": 1,
                "action": "execute",
                "status": "queued",
                "initial_status": "reusable",
                "configured_file": reusable_plan.relative_to(repo).as_posix(),
                "dependencies": [],
                "attempts": [],
            }
            run_dir, state = _make_run_state(repo, run_id, [item])

            def _spawn_exec(
                st: dict[str, Any],
                rd: Path,
                it: dict[str, Any],
                prompt_path: Path,
                work_dir: Path | str | None,
                tracker: Any,
                plan_path: Path,
                attempt_no: int,
                session_id: str | None,
                use_continue: bool,
            ) -> tuple[int, str | None, Path, list[str]]:
                assert work_dir is not None
                lane = Path(work_dir)
                (lane / "src" / "product.txt").write_text(new_content, encoding="utf-8")
                _git(lane, "add", "src/product.txt")
                _git(
                    lane,
                    "commit",
                    "-q",
                    "-m",
                    f"update product for {run_id}\n\nAW-Run: {run_id}\nAW-Item: reu431",
                )
                head_sha = _git(lane, "rev-parse", "HEAD")
                _write_lane_outcome(
                    lane,
                    run_id=run_id,
                    item=it,
                    attempt_no=attempt_no,
                    payload={
                        "schema_version": 1,
                        "run_id": run_id,
                        "position": 1,
                        "id6": "reu431",
                        "setid": "reuset",
                        "disposition": "executed",
                        "summary": f"updated product for {run_id}",
                        "commits": [head_sha],
                        "defect_report": {"state": "none-found", "findings": []},
                        "reusable_instance": _valid_reusable_instance_payload(
                            evidence=f"pytest -> 1 passed ({run_id})"
                        ),
                        "pushed": False,
                    },
                )
                log_p = rd / "logs" / f"reu431-{attempt_no}.jsonl"
                log_p.write_text('{"event":"done"}\n', encoding="utf-8")
                return 0, f"ses-{run_id}", log_p, ["opencode"]

            binding = _make_binding(driver_mod, _spawn_exec)
            with (
                mock.patch.object(
                    runner_shared,
                    "process_autoclose",
                    side_effect=AssertionError("autoclose must not run"),
                ),
                mock.patch.object(
                    runner_shared,
                    "report_discharged_gate_backlog_items",
                    side_effect=AssertionError("discharged gate check must not run"),
                ),
            ):
                runner_shared.execute_item_core(
                    run_dir, state, item, False, binding=binding
                )
            return run_dir, state

        run_dir_1, state_1 = _run_once("run-20261230T010000Z-101", "v1\n")
        item_1 = state_1["queue"][0]
        assert item_1["status"] == "executed"
        assert item_1["reusable_instance_verified"] is True
        assert item_1["reusable_instance_path"] == "instances/reu431.json"
        assert reusable_plan.read_bytes() == orig_bytes
        assert (repo / "src" / "product.txt").read_text(encoding="utf-8") == "v1\n"
        assert ipd_lifecycle.read_receipt(repo, "reu431") is None
        assert backlog_calls == []

        inst_1 = reusable_ipd.read_reusable_instance_record(run_dir_1, "reu431")
        assert inst_1 is not None
        assert inst_1["run_id"] == "run-20261230T010000Z-101"
        assert inst_1["source_bytes_sha256"] == orig_sha
        assert len(inst_1["commits"]) == 1
        assert inst_1["scope_delta"]["in_scope_paths"] == ["src/product.txt"]
        assert inst_1["scope_delta"]["scope_result"] == "clean"

        events_1 = [
            json.loads(ln)
            for ln in (run_dir_1 / "events.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if ln.strip()
        ]
        assert any(ev.get("event") == "reusable-instance-verified" for ev in events_1)

        # artifact_audit accepts ("reusable", "reusable") for a completed execute queue item.
        audit_res = artifact_audit.audit_artifact(
            repo,
            "reu431",
            "20261229-reuset-01-reu431-standing-runbook",
            status="executed",
            configured_file=reusable_plan.relative_to(repo).as_posix(),
            action="execute",
            initial_status="reusable",
        )
        assert not audit_res.location_mismatch
        assert not audit_res.status_mismatch

        # Second consecutive run under a distinct run_id produces a second frozen instance record.
        run_dir_2, state_2 = _run_once("run-20261230T020000Z-202", "v2\n")
        assert state_2["queue"][0]["status"] == "executed"
        assert reusable_plan.read_bytes() == orig_bytes
        assert (repo / "src" / "product.txt").read_text(encoding="utf-8") == "v2\n"
        assert ipd_lifecycle.read_receipt(repo, "reu431") is None
        inst_2 = reusable_ipd.read_reusable_instance_record(run_dir_2, "reu431")
        assert inst_2 is not None
        assert inst_2["run_id"] == "run-20261230T020000Z-202"
        assert inst_2["commits"] != inst_1["commits"]

    def test_clean_readonly_reusable_run_and_dirty_readonly_refusal(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        reusable_plan, _ = _init_repo_with_reusable_plan(repo)
        orig_bytes = reusable_plan.read_bytes()
        head_before = _git(repo, "rev-parse", "HEAD")
        driver_mod = _make_driver_module(repo)

        # 1) Clean zero-commit read-only run: skips merge, tears down clean lane, consumes receipt.
        item: dict[str, Any] = {
            "position": 1,
            "id6": "reu431",
            "setid": "reuset",
            "order": 1,
            "action": "execute",
            "status": "queued",
            "initial_status": "reusable",
            "configured_file": reusable_plan.relative_to(repo).as_posix(),
            "dependencies": [],
            "attempts": [],
        }
        run_dir, state = _make_run_state(repo, "run-20261230T030000Z-301", [item])
        lane_paths: list[Path] = []

        def _spawn_readonly(
            st: dict[str, Any],
            rd: Path,
            it: dict[str, Any],
            prompt_path: Path,
            work_dir: Path | str | None,
            tracker: Any,
            plan_path: Path,
            attempt_no: int,
            session_id: str | None,
            use_continue: bool,
        ) -> tuple[int, str | None, Path, list[str]]:
            assert work_dir is not None
            lane = Path(work_dir)
            lane_paths.append(lane)
            _write_lane_outcome(
                lane,
                run_id=st["run_id"],
                item=it,
                attempt_no=attempt_no,
                payload={
                    "schema_version": 1,
                    "run_id": st["run_id"],
                    "position": 1,
                    "id6": "reu431",
                    "setid": "reuset",
                    "disposition": "executed",
                    "summary": "read-only audit complete",
                    "commits": [],
                    "defect_report": {"state": "none-found", "findings": []},
                    "reusable_instance": _valid_reusable_instance_payload(
                        evidence="aw check --agent -> conforms"
                    ),
                    "pushed": False,
                },
            )
            log_p = rd / "logs" / "reu431-ro.jsonl"
            log_p.write_text('{"event":"ro"}\n', encoding="utf-8")
            return 0, "ses-ro", log_p, ["opencode"]

        binding = _make_binding(driver_mod, _spawn_readonly)
        runner_shared.execute_item_core(run_dir, state, item, False, binding=binding)
        assert item["status"] == "executed"
        # Only a driver op: turn metadata commit (11dih-koc76 R-02(c)) may land on main.
        head_after = _git(repo, "rev-parse", "HEAD")
        if head_after != head_before:
            subjs = _git(
                repo, "log", "--format=%s", f"{head_before}..{head_after}"
            ).splitlines()
            assert subjs and all(
                s.startswith("aw: record ") and " turn #" in s for s in subjs
            ), f"unexpected commit(s) on main: {subjs}"
            changed = _git(
                repo, "diff", "--name-only", f"{head_before}..{head_after}"
            ).splitlines()
            assert changed == [".aw/records/meta/reu431.jsonl"], changed
        assert reusable_plan.read_bytes() == orig_bytes
        assert ipd_lifecycle.read_receipt(repo, "reu431") is None
        assert not lane_paths[0].exists(), "clean zero-commit lane must be torn down"
        inst = reusable_ipd.read_reusable_instance_record(run_dir, "reu431")
        assert inst is not None and inst["commits"] == []

        # 2) Zero-commit read-only run with an unclassified dirty file: preserves lane and refuses.
        item2: dict[str, Any] = {
            "position": 1,
            "id6": "reu431",
            "setid": "reuset",
            "order": 1,
            "action": "execute",
            "status": "queued",
            "initial_status": "reusable",
            "configured_file": reusable_plan.relative_to(repo).as_posix(),
            "dependencies": [],
            "attempts": [],
        }
        run_dir2, state2 = _make_run_state(repo, "run-20261230T030500Z-302", [item2])
        dirty_lanes: list[Path] = []

        def _spawn_dirty_readonly(
            st: dict[str, Any],
            rd: Path,
            it: dict[str, Any],
            prompt_path: Path,
            work_dir: Path | str | None,
            tracker: Any,
            plan_path: Path,
            attempt_no: int,
            session_id: str | None,
            use_continue: bool,
        ) -> tuple[int, str | None, Path, list[str]]:
            assert work_dir is not None
            lane = Path(work_dir)
            dirty_lanes.append(lane)
            (lane / "stray_unclassified.txt").write_text("dirty\n", encoding="utf-8")
            _write_lane_outcome(
                lane,
                run_id=st["run_id"],
                item=it,
                attempt_no=attempt_no,
                payload={
                    "schema_version": 1,
                    "run_id": st["run_id"],
                    "position": 1,
                    "id6": "reu431",
                    "setid": "reuset",
                    "disposition": "executed",
                    "summary": "left stray file",
                    "commits": [],
                    "defect_report": {"state": "none-found", "findings": []},
                    "reusable_instance": _valid_reusable_instance_payload(),
                    "pushed": False,
                },
            )
            log_p = rd / "logs" / "reu431-dirty.jsonl"
            log_p.write_text('{"event":"dirty"}\n', encoding="utf-8")
            return 0, "ses-dirty", log_p, ["opencode"]

        binding2 = _make_binding(driver_mod, _spawn_dirty_readonly)
        runner_shared.execute_item_core(
            run_dir2, state2, item2, False, binding=binding2
        )
        assert item2["status"] == "fail-gate"
        assert dirty_lanes[0].is_dir(), "dirty zero-commit lane must be preserved"
        assert ipd_lifecycle.read_receipt(repo, "reu431") is not None

    @pytest.mark.parametrize("validate", [False, True])
    def test_source_mutation_triggers_immediate_containment_and_cascades_dependents(
        self, tmp_path: Path, validate: bool
    ) -> None:
        repo = tmp_path / "repo"
        reusable_plan, dep_plan = _init_repo_with_reusable_plan(
            repo, extra_dependent_id="dep432"
        )
        assert dep_plan is not None
        orig_bytes = reusable_plan.read_bytes()
        head_before = _git(repo, "rev-parse", "HEAD")
        driver_mod = _make_driver_module(repo)

        queue = [
            {
                "position": 1,
                "id6": "reu431",
                "setid": "reuset",
                "order": 1,
                "action": "execute",
                "status": "queued",
                "initial_status": "reusable",
                "configured_file": reusable_plan.relative_to(repo).as_posix(),
                "dependencies": [],
                "attempts": [],
            },
            {
                "position": 2,
                "id6": "dep432",
                "setid": "reuset",
                "order": 2,
                "action": "execute",
                "status": "queued",
                "initial_status": "approved",
                "configured_file": dep_plan.relative_to(repo).as_posix(),
                "dependencies": ["executed:reu431"],
                "attempts": [],
            },
        ]
        run_dir, state = _make_run_state(
            repo, f"run-20261230T040000Z-{int(validate)}", queue, validate=validate
        )

        verifier_invoked: list[str] = []

        def _spawn_mutator(
            st: dict[str, Any],
            rd: Path,
            it: dict[str, Any],
            prompt_path: Path,
            work_dir: Path | str | None,
            tracker: Any,
            plan_path: Path,
            attempt_no: int,
            session_id: str | None,
            use_continue: bool,
        ) -> tuple[int, str | None, Path, list[str]]:
            assert work_dir is not None
            lane = Path(work_dir)
            lane_plan = lane / it["configured_file"]
            lane_plan.write_bytes(lane_plan.read_bytes() + b"\n")
            _write_lane_outcome(
                lane,
                run_id=st["run_id"],
                item=it,
                attempt_no=attempt_no,
                payload={
                    "schema_version": 1,
                    "run_id": st["run_id"],
                    "position": 1,
                    "id6": "reu431",
                    "setid": "reuset",
                    "disposition": "executed",
                    "summary": "edited standing source by mistake",
                    "defect_report": {"state": "none-found", "findings": []},
                    "reusable_instance": _valid_reusable_instance_payload(),
                    "pushed": False,
                },
            )
            log_p = rd / "logs" / "mutator.jsonl"
            log_p.write_text('{"event":"mutated"}\n', encoding="utf-8")
            return 0, "ses-mut", log_p, ["opencode"]

        def _fail_if_verifier_called(*args: Any, **kwargs: Any) -> Any:
            verifier_invoked.append("called")
            raise AssertionError("verifier must not run after immediate containment")

        binding = _make_binding(
            driver_mod, _spawn_mutator, spawn_verifier=_fail_if_verifier_called
        )
        runner_shared.run_queue_core(run_dir, binding=binding)

        saved = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
        reuse_item = saved["queue"][0]
        dep_item = saved["queue"][1]
        assert reuse_item["status"] == "fail-gate"
        assert len(reuse_item["attempts"]) == 1, "must NOT retry source mutation"
        assert reuse_item["refusal"]["code"] == reusable_ipd.CODE_REUSE_SOURCE_STABLE
        assert "[IPD-REUSE-SOURCE-STABLE]" in reuse_item["refusal"]["reason"]
        assert verifier_invoked == []
        assert _git(repo, "rev-parse", "HEAD") == head_before
        assert reusable_plan.read_bytes() == orig_bytes
        assert dep_item["status"] == "fail-depend"
        assert "executed:reu431" in dep_item.get("unsatisfied_dependencies", [])

    @pytest.mark.parametrize("mode", ["git-mv", "status-flip"])
    def test_terminal_move_or_status_flip_triggers_immediate_no_terminal_move_containment(
        self, tmp_path: Path, mode: str
    ) -> None:
        repo = tmp_path / "repo"
        reusable_plan, _ = _init_repo_with_reusable_plan(repo)
        orig_bytes = reusable_plan.read_bytes()
        head_before = _git(repo, "rev-parse", "HEAD")
        driver_mod = _make_driver_module(repo)

        item: dict[str, Any] = {
            "position": 1,
            "id6": "reu431",
            "setid": "reuset",
            "order": 1,
            "action": "execute",
            "status": "queued",
            "initial_status": "reusable",
            "configured_file": reusable_plan.relative_to(repo).as_posix(),
            "dependencies": [],
            "attempts": [],
        }
        run_dir, state = _make_run_state(repo, f"run-20261230T050000Z-{mode}", [item])

        def _spawn_terminalizer(
            st: dict[str, Any],
            rd: Path,
            it: dict[str, Any],
            prompt_path: Path,
            work_dir: Path | str | None,
            tracker: Any,
            plan_path: Path,
            attempt_no: int,
            session_id: str | None,
            use_continue: bool,
        ) -> tuple[int, str | None, Path, list[str]]:
            assert work_dir is not None
            lane = Path(work_dir)
            lane_plan = lane / it["configured_file"]
            if mode == "git-mv":
                dest_dir = lane / ".aw" / "records" / "plans" / "executed"
                dest_dir.mkdir(parents=True, exist_ok=True)
                _git(
                    lane,
                    "mv",
                    it["configured_file"],
                    f".aw/records/plans/executed/{lane_plan.name}",
                )
                _git(lane, "commit", "-q", "-m", "illegal move to executed")
            else:
                text = lane_plan.read_text(encoding="utf-8").replace(
                    "status: reusable", "status: executed", 1
                )
                lane_plan.write_text(text, encoding="utf-8")
                _git(lane, "add", it["configured_file"])
                _git(lane, "commit", "-q", "-m", "illegal flip to executed")

            _write_lane_outcome(
                lane,
                run_id=st["run_id"],
                item=it,
                attempt_no=attempt_no,
                payload={
                    "schema_version": 1,
                    "run_id": st["run_id"],
                    "position": 1,
                    "id6": "reu431",
                    "setid": "reuset",
                    "disposition": "executed",
                    "summary": "wrongly terminalized",
                    "defect_report": {"state": "none-found", "findings": []},
                    "reusable_instance": _valid_reusable_instance_payload(),
                    "pushed": False,
                },
            )
            log_p = rd / "logs" / f"term-{mode}.jsonl"
            log_p.write_text('{"event":"term"}\n', encoding="utf-8")
            return 0, "ses-term", log_p, ["opencode"]

        binding = _make_binding(driver_mod, _spawn_terminalizer)
        runner_shared.run_queue_core(run_dir, binding=binding)

        saved = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
        reuse_item = saved["queue"][0]
        assert reuse_item["status"] == "fail-gate"
        assert (
            len(reuse_item["attempts"]) == 1
        ), "must NOT be re-queued by untooled/hook checks"
        assert reuse_item["refusal"]["code"] == reusable_ipd.CODE_REUSE_NO_TERMINAL_MOVE
        assert "[IPD-REUSE-NO-TERMINAL-MOVE]" in reuse_item["refusal"]["reason"]
        assert _git(repo, "rev-parse", "HEAD") == head_before
        assert reusable_plan.is_file() and reusable_plan.read_bytes() == orig_bytes

    def test_incomplete_instance_retries_with_correction_packet_and_recovers(
        self, tmp_path: Path
    ) -> None:
        # Attempt 1 omits evidence_bindings -> retries with correction packet -> Attempt 2 succeeds.
        repo_a = tmp_path / "repo_a"
        plan_a, _ = _init_repo_with_reusable_plan(repo_a)
        driver_a = _make_driver_module(repo_a)
        item_a: dict[str, Any] = {
            "position": 1,
            "id6": "reu431",
            "setid": "reuset",
            "order": 1,
            "action": "execute",
            "status": "queued",
            "initial_status": "reusable",
            "configured_file": plan_a.relative_to(repo_a).as_posix(),
            "dependencies": [],
            "attempts": [],
        }
        run_dir_a, _ = _make_run_state(
            repo_a, "run-20261230T060000Z-601", [item_a], retry_budget=2
        )
        seen_prompts: list[str] = []

        def _spawn_recover(
            st: dict[str, Any],
            rd: Path,
            it: dict[str, Any],
            prompt_path: Path,
            work_dir: Path | str | None,
            tracker: Any,
            plan_path: Path,
            attempt_no: int,
            session_id: str | None,
            use_continue: bool,
        ) -> tuple[int, str | None, Path, list[str]]:
            assert work_dir is not None
            lane = Path(work_dir)
            seen_prompts.append(prompt_path.read_text(encoding="utf-8"))
            if attempt_no == 1:
                bad_inst = {
                    "e_items": {"E-01": {"execution_state": "performed"}},
                    "v_items": {
                        "V-01": {
                            "result": "pass",
                            "observed_evidence": "pytest -> 1 passed",
                            "evidence_bindings": [],
                        }
                    },
                }
            else:
                bad_inst = _valid_reusable_instance_payload()
            _write_lane_outcome(
                lane,
                run_id=st["run_id"],
                item=it,
                attempt_no=attempt_no,
                payload={
                    "schema_version": 1,
                    "run_id": st["run_id"],
                    "position": 1,
                    "id6": "reu431",
                    "setid": "reuset",
                    "disposition": "executed",
                    "summary": f"attempt {attempt_no}",
                    "defect_report": {"state": "none-found", "findings": []},
                    "reusable_instance": bad_inst,
                    "pushed": False,
                },
            )
            log_p = rd / "logs" / f"rec-{attempt_no}.jsonl"
            log_p.write_text('{"event":"rec"}\n', encoding="utf-8")
            return 0, f"ses-rec-{attempt_no}", log_p, ["opencode"]

        binding_a = _make_binding(driver_a, _spawn_recover)
        runner_shared.run_queue_core(run_dir_a, binding=binding_a)

        saved_a = json.loads((run_dir_a / "state.json").read_text(encoding="utf-8"))
        assert saved_a["queue"][0]["status"] == "executed"
        assert "refusal" not in saved_a["queue"][0]
        assert len(seen_prompts) == 2
        assert "IPD-REUSE-INSTANCE" in seen_prompts[1]
        assert "V-01 lacks structured evidence_bindings" in seen_prompts[1]
        assert ipd_lifecycle.read_receipt(repo_a, "reu431") is None

    def test_malformed_instance_exhausts_retry_budget_without_merging(
        self, tmp_path: Path
    ) -> None:
        # Malformed reusable_instance exhausts retry budget cleanly without merging.
        repo_b = tmp_path / "repo_b"
        plan_b, _ = _init_repo_with_reusable_plan(repo_b)
        head_b = _git(repo_b, "rev-parse", "HEAD")
        driver_b = _make_driver_module(repo_b)
        item_b: dict[str, Any] = {
            "position": 1,
            "id6": "reu431",
            "setid": "reuset",
            "order": 1,
            "action": "execute",
            "status": "queued",
            "initial_status": "reusable",
            "configured_file": plan_b.relative_to(repo_b).as_posix(),
            "dependencies": [],
            "attempts": [],
        }
        run_dir_b, _ = _make_run_state(
            repo_b, "run-20261230T060500Z-602", [item_b], retry_budget=1
        )

        def _spawn_malformed(
            st: dict[str, Any],
            rd: Path,
            it: dict[str, Any],
            prompt_path: Path,
            work_dir: Path | str | None,
            tracker: Any,
            plan_path: Path,
            attempt_no: int,
            session_id: str | None,
            use_continue: bool,
        ) -> tuple[int, str | None, Path, list[str]]:
            assert work_dir is not None
            lane = Path(work_dir)
            _write_lane_outcome(
                lane,
                run_id=st["run_id"],
                item=it,
                attempt_no=attempt_no,
                payload={
                    "schema_version": 1,
                    "run_id": st["run_id"],
                    "position": 1,
                    "id6": "reu431",
                    "setid": "reuset",
                    "disposition": "executed",
                    "summary": "malformed reusable_instance",
                    "defect_report": {"state": "none-found", "findings": []},
                    "reusable_instance": "not-an-object",
                    "pushed": False,
                },
            )
            log_p = rd / "logs" / f"mal-{attempt_no}.jsonl"
            log_p.write_text('{"event":"mal"}\n', encoding="utf-8")
            return 0, f"ses-mal-{attempt_no}", log_p, ["opencode"]

        binding_b = _make_binding(driver_b, _spawn_malformed)
        runner_shared.run_queue_core(run_dir_b, binding=binding_b)

        saved_b = json.loads((run_dir_b / "state.json").read_text(encoding="utf-8"))
        res_b = saved_b["queue"][0]
        assert res_b["status"] == runner_shared.FINALIZE_RETRY_EXHAUSTED_STATUS
        assert len(res_b["attempts"]) == 2
        assert res_b["refusal"]["code"] == reusable_ipd.CODE_REUSE_INSTANCE
        assert _git(repo_b, "rev-parse", "HEAD") == head_b
        assert ipd_lifecycle.read_receipt(repo_b, "reu431") is not None

    @pytest.mark.core
    def test_dependency_edge_and_cascade_reject_executed_on_reusable_target(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        reusable_plan, dep_plan = _init_repo_with_reusable_plan(
            repo, extra_dependent_id="dep432"
        )
        assert dep_plan is not None

        reuse_entry = {
            "position": 1,
            "id6": "reu431",
            "setid": "reuset",
            "action": "execute",
            "status": "executed",
            "initial_status": "reusable",
            "configured_file": reusable_plan.relative_to(repo).as_posix(),
            "dependencies": [],
        }
        dep_entry = {
            "position": 2,
            "id6": "dep432",
            "setid": "reuset",
            "action": "execute",
            "status": "queued",
            "initial_status": "approved",
            "configured_file": dep_plan.relative_to(repo).as_posix(),
            "dependencies": ["executed:reu431"],
        }
        state = {"repo": str(repo), "queue": [reuse_entry, dep_entry]}

        edge = runner_shared.parse_dependency_token("executed:reu431")
        assert edge is not None
        ok, reason = runner_shared.edge_satisfied(
            edge, dep_entry, state, {"reu431": reuse_entry, "dep432": dep_entry}
        )
        assert not ok
        assert "reusable" in reason.lower()

        blocked = runner_shared.cascade_dependency_blocked(state)
        assert [b["id6"] for b in blocked] == ["dep432"]
        assert dep_entry["status"] == "fail-depend"
        assert "executed:reu431" in dep_entry["unsatisfied_dependencies"]
        assert (
            "reusable"
            in dep_entry["unsatisfied_dependency_reasons"]["executed:reu431"].lower()
        )

    @pytest.mark.core
    def test_non_isolated_reusable_run_uses_complete_reusable_without_finalize(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        reusable_plan, _ = _init_repo_with_reusable_plan(repo)
        orig_bytes = reusable_plan.read_bytes()
        driver_mod = _make_driver_module(repo)
        driver_mod.driver_finalize = mock.MagicMock(
            side_effect=AssertionError(
                "driver_finalize must never run for reusable IPD"
            )
        )
        item: dict[str, Any] = {
            "position": 1,
            "id6": "reu431",
            "setid": "reuset",
            "order": 1,
            "action": "execute",
            "status": "queued",
            "initial_status": "reusable",
            "configured_file": reusable_plan.relative_to(repo).as_posix(),
            "dependencies": [],
            "attempts": [],
        }
        run_id = "run-20261230T061000Z-610"
        run_dir, state = _make_run_state(repo, run_id, [item], isolate=False)

        def _spawn_non_isolated(
            st: dict[str, Any],
            rd: Path,
            it: dict[str, Any],
            prompt_path: Path,
            work_dir: Path | str | None,
            tracker: Any,
            plan_path: Path,
            attempt_no: int,
            session_id: str | None,
            use_continue: bool,
        ) -> tuple[int, str | None, Path, list[str]]:
            assert work_dir is None
            (repo / "src" / "product.txt").write_text("non-iso\n", encoding="utf-8")
            _git(repo, "add", "src/product.txt")
            _git(
                repo,
                "commit",
                "-q",
                "-m",
                f"non-isolated product update\n\nAW-Run: {run_id}\nAW-Item: reu431",
            )
            out_path = rd / "outcomes" / f"{it['position']:02d}-{it['id6']}.json"
            out_path.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "run_id": run_id,
                        "position": 1,
                        "id6": "reu431",
                        "setid": "reuset",
                        "disposition": "executed",
                        "summary": "non-isolated reusable complete",
                        "defect_report": {"state": "none-found", "findings": []},
                        "reusable_instance": _valid_reusable_instance_payload(),
                        "pushed": False,
                    }
                ),
                encoding="utf-8",
            )
            log_p = rd / "logs" / "noniso.jsonl"
            log_p.write_text('{"event":"ok"}\n', encoding="utf-8")
            return 0, "ses-noniso", log_p, ["opencode"]

        binding = _make_binding(driver_mod, _spawn_non_isolated)
        runner_shared.execute_item_core(run_dir, state, item, False, binding=binding)
        assert item["status"] == "executed"
        assert item["reusable_instance_verified"] is True
        assert reusable_plan.read_bytes() == orig_bytes
        assert ipd_lifecycle.read_receipt(repo, "reu431") is None
        driver_mod.driver_finalize.assert_not_called()

    def test_mutating_reusable_integration_refusal_preserves_lane_and_keeps_receipt(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        reusable_plan, _ = _init_repo_with_reusable_plan(repo)
        driver_mod = _make_driver_module(repo)
        driver_mod.integrate_lane_branch = lambda r, h, id6, vr=None, **kw: (
            False,
            "revalidation failed on combined tree",
            runner_shared.INTEGRATION_REFUSAL_CONFLICT,
        )
        item: dict[str, Any] = {
            "position": 1,
            "id6": "reu431",
            "setid": "reuset",
            "order": 1,
            "action": "execute",
            "status": "queued",
            "initial_status": "reusable",
            "configured_file": reusable_plan.relative_to(repo).as_posix(),
            "dependencies": [],
            "attempts": [],
        }
        run_id = "run-20261230T061500Z-615"
        run_dir, state = _make_run_state(repo, run_id, [item])
        lanes: list[Path] = []

        def _spawn_exec(
            st: dict[str, Any],
            rd: Path,
            it: dict[str, Any],
            prompt_path: Path,
            work_dir: Path | str | None,
            tracker: Any,
            plan_path: Path,
            attempt_no: int,
            session_id: str | None,
            use_continue: bool,
        ) -> tuple[int, str | None, Path, list[str]]:
            assert work_dir is not None
            lane = Path(work_dir)
            lanes.append(lane)
            (lane / "src" / "product.txt").write_text("v-unmerged\n", encoding="utf-8")
            _git(lane, "add", "src/product.txt")
            _git(
                lane,
                "commit",
                "-q",
                "-m",
                f"unmerged product update\n\nAW-Run: {run_id}\nAW-Item: reu431",
            )
            _write_lane_outcome(
                lane,
                run_id=run_id,
                item=it,
                attempt_no=attempt_no,
                payload={
                    "schema_version": 1,
                    "run_id": run_id,
                    "position": 1,
                    "id6": "reu431",
                    "setid": "reuset",
                    "disposition": "executed",
                    "summary": "committed product update",
                    "defect_report": {"state": "none-found", "findings": []},
                    "reusable_instance": _valid_reusable_instance_payload(),
                    "pushed": False,
                },
            )
            log_p = rd / "logs" / "unmerged.jsonl"
            log_p.write_text('{"event":"ok"}\n', encoding="utf-8")
            return 0, "ses-unmerged", log_p, ["opencode"]

        binding = _make_binding(driver_mod, _spawn_exec)
        runner_shared.execute_item_core(run_dir, state, item, False, binding=binding)
        assert item["status"] != "executed"
        assert lanes[0].is_dir(), "failed-integration lane must be preserved"
        assert ipd_lifecycle.read_receipt(repo, "reu431") is not None
        assert (repo / "src" / "product.txt").read_text(encoding="utf-8") == "v0\n"


class TestReusableRunInspectionAndReachability:
    """Validate E-03 (run_viewer and run_cli._run_show) and E-04 static reachability."""

    def test_run_viewer_displays_reusable_instances_and_omits_when_empty(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        reusable_plan, _ = _init_repo_with_reusable_plan(repo)
        driver_mod = _make_driver_module(repo)

        # Run 1: real driver run with one verified reusable instance.
        item: dict[str, Any] = {
            "position": 1,
            "id6": "reu431",
            "setid": "reuset",
            "order": 1,
            "action": "execute",
            "status": "queued",
            "initial_status": "reusable",
            "configured_file": reusable_plan.relative_to(repo).as_posix(),
            "dependencies": [],
            "attempts": [],
        }
        run_id = "run-20261230T070000Z-701"
        run_dir, state = _make_run_state(repo, run_id, [item])

        def _spawn_exec(
            st: dict[str, Any],
            rd: Path,
            it: dict[str, Any],
            prompt_path: Path,
            work_dir: Path | str | None,
            tracker: Any,
            plan_path: Path,
            attempt_no: int,
            session_id: str | None,
            use_continue: bool,
        ) -> tuple[int, str | None, Path, list[str]]:
            assert work_dir is not None
            _write_lane_outcome(
                Path(work_dir),
                run_id=st["run_id"],
                item=it,
                attempt_no=attempt_no,
                payload={
                    "schema_version": 1,
                    "run_id": st["run_id"],
                    "position": 1,
                    "id6": "reu431",
                    "setid": "reuset",
                    "disposition": "executed",
                    "summary": "verified",
                    "defect_report": {"state": "none-found", "findings": []},
                    "reusable_instance": _valid_reusable_instance_payload(),
                    "pushed": False,
                },
            )
            log_p = rd / "logs" / "viewer.jsonl"
            log_p.write_text('{"event":"ok"}\n', encoding="utf-8")
            return 0, "ses-v", log_p, ["opencode"]

        runner_shared.execute_item_core(
            run_dir, state, item, False, binding=_make_binding(driver_mod, _spawn_exec)
        )

        # Run 2: ordinary run directory with zero reusable instances.
        plain_run_id = "run-20261230T070500Z-702"
        _make_run_state(repo, plain_run_id, [])

        def _call_viewer(
            target: str, *, as_json: bool = False, as_agent: bool = False
        ) -> str:
            args = argparse.Namespace(
                target=[target],
                json=as_json,
                agent=as_agent,
                no_color=True,
                dir=str(repo),
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = run_viewer.run_viewer_cli(args)
            assert rc == 0
            return buf.getvalue()

        # Human output with reusable instance
        human_out = _call_viewer(run_id)
        assert "Reusable IPD instances (1):" in human_out
        assert "reu431: V 1/1 pass, scope=clean, commits=0" in human_out
        assert "record=instances/reu431.json" in human_out
        assert str(repo) not in human_out

        # --json output with reusable instance
        json_payload = json.loads(_call_viewer(run_id, as_json=True))
        r_obj = json_payload["runs"][0]
        assert len(r_obj["reusable_instances"]) == 1
        inst_entry = r_obj["reusable_instances"][0]
        assert inst_entry["plan_id"] == "reu431"
        assert inst_entry["run_id"] == run_id
        assert inst_entry["source_path"] == reusable_plan.relative_to(repo).as_posix()
        assert inst_entry["instance_path"] == "instances/reu431.json"
        assert inst_entry["v_passed"] == 1 and inst_entry["v_total"] == 1
        assert inst_entry["scope_result"] == "clean"
        assert inst_entry["commits"] == []

        # --agent output with reusable instance
        agent_lines = [
            json.loads(ln)
            for ln in _call_viewer(run_id, as_agent=True).splitlines()
            if ln.strip()
        ]
        item_rec = next(r for r in agent_lines if r.get("kind") == "item")
        assert len(item_rec["reusable_instances"]) == 1
        assert (
            item_rec["reusable_instances"][0]["instance_path"]
            == "instances/reu431.json"
        )
        assert str(repo) not in json.dumps(item_rec)

        # Ordinary run without reusable instances omits reusable_instances everywhere
        plain_human = _call_viewer(plain_run_id)
        assert "Reusable IPD instances" not in plain_human
        plain_json = json.loads(_call_viewer(plain_run_id, as_json=True))
        assert "reusable_instances" not in plain_json["runs"][0]
        plain_agent_lines = [
            json.loads(ln)
            for ln in _call_viewer(plain_run_id, as_agent=True).splitlines()
            if ln.strip()
        ]
        plain_item_rec = next(r for r in plain_agent_lines if r.get("kind") == "item")
        assert "reusable_instances" not in plain_item_rec

    @pytest.mark.core
    def test_run_cli_show_displays_reusable_instances_and_preserves_plain_and_driver_refusal(
        self, tmp_path: Path
    ) -> None:
        fixture = seed_ledger_fixture(tmp_path / "ledger_repo")
        ledger_run_dir = fixture / ".aw" / "records" / "runs" / LEDGER_FIXTURE_RUN_ID

        def _call_show(
            target: str, *, as_json: bool = False, as_agent: bool = False
        ) -> tuple[int, str]:
            args = argparse.Namespace(
                target=target,
                dir=str(fixture),
                json=as_json,
                agent=as_agent,
                fields=None,
                run_subcommand="show",
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = run_cli._run_show(args)
            return rc, buf.getvalue()

        # 1) Plain ledger run without reusable instances is unchanged.
        rc_plain_h, out_plain_h = _call_show(LEDGER_FIXTURE_RUN_ID)
        assert rc_plain_h in (0, 1)
        assert "Reusable IPD instances" not in out_plain_h
        rc_plain_j, out_plain_j = _call_show(LEDGER_FIXTURE_RUN_ID, as_json=True)
        assert rc_plain_j == rc_plain_h
        assert "reusable_instances" not in json.loads(out_plain_j)

        # 2) Write a reusable instance record into ledger_run_dir/instances/reu431.json.
        record = reusable_ipd.build_reusable_instance_record(
            run_id=LEDGER_FIXTURE_RUN_ID,
            plan_id="reu431",
            source_path=".aw/records/plans/reusable/20261229-reuset-01-reu431-standing-runbook.ipd.md",
            source_bytes_sha256="a" * 64,
            frozen_region_digest="b" * 64,
            base_head="c" * 40,
            e_items={"E-01": {"execution_state": "performed"}},
            v_items=_valid_reusable_instance_payload()["v_items"],
            scope_delta={
                "in_scope_paths": ["src/product.txt"],
                "out_of_scope_paths": [],
                "widened_paths": [],
                "scope_result": "clean",
            },
            commits=["1234567890abcdef"],
            verifier_verdict="agrees",
        )
        reusable_ipd.write_reusable_instance_record(ledger_run_dir, record)

        rc_h, out_h = _call_show(LEDGER_FIXTURE_RUN_ID)
        assert rc_h == rc_plain_h
        assert "Reusable IPD instances (1):" in out_h
        assert "reu431: V 1/1 pass, scope=clean, commits=1" in out_h
        assert "record=instances/reu431.json" in out_h
        assert str(fixture) not in out_h

        rc_j, out_j = _call_show(LEDGER_FIXTURE_RUN_ID, as_json=True)
        assert rc_j == rc_plain_h
        parsed_j = json.loads(out_j)
        assert len(parsed_j["reusable_instances"]) == 1
        assert parsed_j["reusable_instances"][0]["plan_id"] == "reu431"
        assert (
            parsed_j["reusable_instances"][0]["instance_path"]
            == "instances/reu431.json"
        )

        rc_a, out_a = _call_show(LEDGER_FIXTURE_RUN_ID, as_agent=True)
        assert rc_a == rc_plain_h
        parsed_a = json.loads(out_a.strip())
        assert len(parsed_a["reusable_instances"]) == 1
        assert (
            parsed_a["reusable_instances"][0]["instance_path"]
            == "instances/reu431.json"
        )
        assert str(fixture) not in out_a

        # 3) Driver run directory lacking ledger.jsonl is still refused at exit 2.
        driver_only_id = "run-20261230T080000Z-801"
        driver_dir = fixture / ".aw" / "records" / "runs" / driver_only_id
        driver_dir.mkdir(parents=True, exist_ok=True)
        (driver_dir / "state.json").write_text(
            '{"run_id": "run-20261230T080000Z-801"}', encoding="utf-8"
        )
        rc_drv, _ = _call_show(driver_only_id, as_json=True)
        assert rc_drv == 2

    def test_reusable_predicates_are_statically_reachable_from_runner_entrypoints(
        self,
    ) -> None:
        predicates = (
            "reusable_ipd.verify_reusable_source_stable",
            "reusable_ipd.verify_reusable_instance_record",
            "reusable_ipd.verify_reusable_no_terminal_move",
            "reusable_ipd.write_reusable_instance_record",
            "runner_shared.complete_reusable_ipd_instance",
        )
        verdicts = {p: run_evidence.prove_predicate_reachability(p) for p in predicates}
        assert verdicts == {p: run_evidence.REACHABLE for p in predicates}
