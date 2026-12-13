"""Behavioral tests for the host-neutral queue-driver adapter seam (IPD 91nus-hir44).

Covers `72zaw-gop28` R-06 strictly through observable behavior and outcomes (GUIDING_PRINCIPLES P16):
1. Fail-closed `HostQueueBinding` construction (missing/invalid required fields raise `TypeError`).
2. A synthetic third host (`HostLabels` + `HostQueueBinding`, registered only inside each test
   with guaranteed teardown) executes a multi-item queue through `runner_shared.run_queue_core`
   and `runner_shared.execute_item_core`—including normal turn, follow-up/re-ask turn via
   `spawn_followup` (`FollowupTurnRequest`), fresh-session verifier turn via `spawn_verifier`
   (asserting no executor `session_id` leaks and `work_dir` is forwarded), and host-specific
   attribution across reporting, escalation, probe, proposal, and carrier-verification paths
   without falling back to `"oc"` or `"agy"`.
3. Cross-host resume clears incompatible sessions when switching between a third host and
   OpenCode or Antigravity (both in `apply_resume_host_and_model_switch` and in review-sweep
   session staleness checks).
4. `agent_workflows.runners.oc.run_queue` and `agent_workflows.runners.agy.run_queue` delegate
   to `runner_shared.run_queue_core` with their own late-bound collaborators, host labels, and
   positional follow-up launcher shapes.
5. In a fresh Python subprocess with a `sys.meta_path` blocker forbidding
   `agent_workflows.runners.oc` and `agent_workflows.runners.agy`, `agent_workflows.runner_shared`
   imports cleanly and executes `run_queue_core` for a third-host binding without loading either
   driver.

Tier split (IPD `85suh-gof99`): the fail-closed binding, attribution, label-classification,
cross-host resume, and driver-delegation invariants carry a per-test `@pytest.mark.core`. The
multi-item third-host queue run, the review-sweep queue run, and the fresh-subprocess
independence check stay in the thorough tier (`make test-all`, `aw suite --thorough`, or an
explicit-path run of this file). No test was deleted.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import FrozenInstanceError
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any, Iterator
from unittest import mock

import pytest

from agent_workflows import runner_shared
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests.record_builder import RecordBuilder
from tests.support import clone_template_git_repo


def _clean_env() -> dict[str, str]:
    return {
        k: v
        for k, v in os.environ.items()
        if k not in ("AW_EXECUTION_ROLE", "AW_RUN_ID", "AW_ITEM_ID6")
    }


def _make_acme_host_labels() -> runner_shared.HostLabels:
    return runner_shared.HostLabels(
        id="acme_runipd",
        command="aw acme run",
        review_command="aw acme review",
        argv_tokens=("acme", "acmecorp"),
        argv_subcommands=("run", "runipd"),
        product="Acme",
        report_title="# Acme IPD Driver Execution Report:",
        shell_tool="acme_shell",
        emits_launch_identity=False,
        full_auto_actor="aw acme run --full-auto",
        dependency_block_recovery=(
            "resolve the named cause, then re-queue with "
            "`aw acme runipd resume --repo <repo> --retry-incomplete <run-id>`; "
            "a bare `resume` does NOT re-queue a dependency-blocked item"
        ),
    )


@contextmanager
def _registered_third_host(
    labels: runner_shared.HostLabels, attr_name: str = "ACME_TEST_HOST_LABELS"
) -> Iterator[runner_shared.HostLabels]:
    """Register a synthetic third-host HostLabels on runner_shared for one test with teardown."""
    setattr(runner_shared, attr_name, labels)
    try:
        yield labels
    finally:
        if hasattr(runner_shared, attr_name):
            delattr(runner_shared, attr_name)
        discovered = [
            v
            for v in vars(runner_shared).values()
            if isinstance(v, runner_shared.HostLabels)
        ]
        assert (
            len(discovered) == 4
        ), f"Teardown must restore shipped four-host registry, found: {[d.id for d in discovered]}"


def _init_git_repo(repo_root: Path) -> None:
    clone_template_git_repo(repo_root, with_commit=False)


def _add_approved_plan(
    repo_root: Path,
    *,
    id6: str,
    order: int,
    slug: str,
    setid: str = "acmeset",
    scope_paths: str = "src/demo.txt",
    status: str = "approved",
) -> Path:
    return Path(
        RecordBuilder(repo_root).plan(
            id6=id6,
            title=f"Acme test plan {id6}",
            slug=slug,
            when="2026-12-06",
            plan_role="child",
            set=setid,
            order=order,
            status=status,
            approval=(
                "2026-12-06, recorded via aw ipd set: status set to approved"
                if status == "approved"
                else None
            ),
            readiness="go",
            scope_paths=scope_paths,
            item_dependencies="none",
            priority="medium",
            work_kind="feature",
            author="test",
            highest_e_allocated="01",
            body=(
                "## Goal\nCreate a demo artifact for third-host queue tests.\n\n"
                "## Detailed Implementation Checklist (TODO)\n"
                "- [x] E-01 Create the demo file.\n"
                "  - Depends on: none\n"
                "  - Expected outcome: demo file exists.\n"
                "  - Execution state: performed\n\n"
                "## Project conventions discovered (Step 0)\n- demo convention.\n\n"
                "## Findings\ndemo findings.\n\n"
                "## Proposed changes (ordered, validatable)\n1. src/demo.txt: create.\n\n"
                "## Deferred / out of scope (with reason)\nnone.\n\n"
                "## Scope check\n- Over-scope: none.\n- Under-scope: none.\n\n"
                "## Required tests / validation\nManual check.\n\n"
                "## Spec / documentation sync\nN/A.\n\n"
                "## Open questions\nNone.\n\n"
                "## Validation and cross-check (verify before reporting done)\n"
                "- [x] V-01 validates E-01\n"
                "  - Required evidence: check.\n"
                "  - Observed evidence: verified.\n"
                "  - Result: pass\n\n"
                "## Approval and execution gate\n- Size assessment: standard\n"
            ),
        )
    )


def _dummy_executor(
    *args: Any, **kwargs: Any
) -> tuple[int, str | None, Path, list[str]]:
    return 0, "ses-1", Path("log.jsonl"), ["acme"]


def _dummy_verifier(
    *args: Any, **kwargs: Any
) -> tuple[int, str | None, Path, list[str]]:
    return 0, "ver-1", Path("verify.jsonl"), ["acme"]


def _dummy_followup(
    req: runner_shared.FollowupTurnRequest,
) -> tuple[int, str | None, Path, list[str]]:
    return 0, req.session_id, Path("followup.jsonl"), ["acme"]


class TestHostQueueBindingFailClosed:
    """(1) HostQueueBinding and core entry points fail closed on missing or invalid fields."""

    @pytest.mark.core
    @pytest.mark.parametrize(
        "missing_field",
        [
            "host_labels",
            "host_key",
            "driver_label",
            "runner_label",
            "spawn_executor",
            "spawn_verifier",
            "spawn_followup",
        ],
    )
    def test_missing_required_fields_raise_type_error(self, missing_field: str) -> None:
        kwargs: dict[str, Any] = {
            "host_labels": _make_acme_host_labels(),
            "host_key": "acme",
            "driver_label": "acme",
            "runner_label": "acme",
            "spawn_executor": _dummy_executor,
            "spawn_verifier": _dummy_verifier,
            "spawn_followup": _dummy_followup,
        }
        del kwargs[missing_field]
        with pytest.raises(TypeError):
            runner_shared.HostQueueBinding(**kwargs)

    @pytest.mark.core
    def test_invalid_field_values_fail_closed_and_instances_are_frozen(self) -> None:
        labels = _make_acme_host_labels()
        base: dict[str, Any] = {
            "host_labels": labels,
            "host_key": "acme",
            "driver_label": "acme",
            "runner_label": "acme",
            "spawn_executor": _dummy_executor,
            "spawn_verifier": _dummy_verifier,
            "spawn_followup": _dummy_followup,
        }
        for bad_overrides in (
            {"host_labels": {"id": "acme_runipd"}},
            {"host_key": ""},
            {"driver_label": "   "},
            {"runner_label": None},
            {"spawn_executor": "not-callable"},
            {"spawn_verifier": 123},
            {"spawn_followup": None},
            {"observe_host_model": "not-callable"},
        ):
            bad_kwargs = {**base, **bad_overrides}
            with pytest.raises(TypeError):
                runner_shared.HostQueueBinding(**bad_kwargs)

        binding = runner_shared.HostQueueBinding(**base)
        with pytest.raises(FrozenInstanceError):
            binding.host_key = "other"  # type: ignore[misc]

        req = runner_shared.FollowupTurnRequest(
            state={},
            run_dir=Path("."),
            item={"id6": "acm001"},
            plan_path=Path("plan.md"),
            prompt_path=Path("prompt.md"),
            attempt_no=1,
            session_id="ses-1",
            work_dir=None,
            log_suffix="defect-reask",
            label_suffix="defect-reask",
        )
        with pytest.raises(FrozenInstanceError):
            req.session_id = "ses-2"  # type: ignore[misc]

    @pytest.mark.core
    def test_core_entry_points_reject_missing_or_wrong_binding(
        self, tmp_path: Path
    ) -> None:
        with pytest.raises(TypeError):
            runner_shared.run_queue_core(tmp_path)  # type: ignore[call-arg]
        with pytest.raises(TypeError):
            runner_shared.run_queue_core(tmp_path, binding="not-a-binding")  # type: ignore[arg-type]
        with pytest.raises(TypeError):
            runner_shared.execute_item_core(
                tmp_path,
                {},
                {"id6": "acm001"},
                False,
                binding="not-a-binding",  # type: ignore[arg-type]
            )
        with pytest.raises(TypeError):
            runner_shared.execute_item_core(tmp_path, {}, {"id6": "acm001"}, False)


class TestThirdHostQueueAndTurnDispatch:
    """(2) Synthetic third host runs multi-item queues, follow-ups, verifiers, and attribution."""

    def test_third_host_multi_item_queue_executes_normal_followup_and_fresh_verifier_turns(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        acme_labels = _make_acme_host_labels()
        with _registered_third_host(acme_labels):
            repo_root = tmp_path / "repo"
            _init_git_repo(repo_root)
            (repo_root / ".gitignore").write_text(
                ".aw/state/\n.aw/runs/\n.aw/worktrees/\n", encoding="utf-8"
            )
            plan1 = _add_approved_plan(repo_root, id6="acm001", order=1, slug="first")
            plan2 = _add_approved_plan(repo_root, id6="acm002", order=2, slug="second")
            subprocess.run(
                ["git", "add", ".gitignore", ".aw/records"], cwd=repo_root, check=True
            )
            subprocess.run(
                ["git", "commit", "-qm", "initial"], cwd=repo_root, check=True
            )

            run_dir = repo_root / ".aw" / "runs" / "run-acme-multi"
            for sub in ("prompts", "logs", "outcomes", "sessions"):
                (run_dir / sub).mkdir(parents=True, exist_ok=True)

            state: dict[str, Any] = {
                "schema_version": runner_shared.SCHEMA_VERSION,
                "run_id": "run-acme-multi",
                "repo": str(repo_root),
                "driver": {"id": acme_labels.id, "path": None, "sha256": None},
                "host_capabilities": {
                    "host": "acme",
                    "descriptor": {"supports_fresh_verifier_session": True},
                },
                "options": {
                    "isolate_worktree": True,
                    "isolate_execute": True,
                    "self_finalize": True,
                    "validate": True,
                    "no_verify": False,
                    "no_audit": False,
                    "output_mode": "clean",
                    "verbosity": 0,
                },
                "queue": [
                    {
                        "position": 1,
                        "id6": "acm001",
                        "setid": "acmeset",
                        "order": 1,
                        "action": "execute",
                        "status": "queued",
                        "configured_file": str(plan1.relative_to(repo_root)),
                        "dependencies": [],
                        "attempts": [],
                    },
                    {
                        "position": 2,
                        "id6": "acm002",
                        "setid": "acmeset",
                        "order": 2,
                        "action": "execute",
                        "status": "queued",
                        "configured_file": str(plan2.relative_to(repo_root)),
                        "dependencies": [],
                        "attempts": [],
                    },
                ],
                "set_sessions": {},
                "session_turn_counts": {},
            }
            runner_shared.save_state(
                run_dir,
                state,
                write_report=lambda rd, st: runner_shared.write_report(
                    rd, st, labels=acme_labels
                ),
            )

            executor_calls: list[dict[str, Any]] = []
            followup_requests: list[runner_shared.FollowupTurnRequest] = []
            verifier_calls: list[dict[str, Any]] = []

            def acme_spawn_executor(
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
                executor_calls.append(
                    {
                        "id6": it["id6"],
                        "work_dir": str(work_dir) if work_dir is not None else None,
                        "attempt_no": attempt_no,
                        "session_id": session_id,
                    }
                )
                assert work_dir is not None
                lane_dir = Path(work_dir)
                assert lane_dir.is_dir()
                assert lane_dir.resolve() != repo_root.resolve()
                sub_dir = (
                    lane_dir
                    / ".aw"
                    / "state"
                    / "lane-submissions"
                    / st["run_id"]
                    / f"{it['position']:02d}-{it['id6']}"
                    / f"attempt-{attempt_no}"
                    / "outcomes"
                )
                sub_dir.mkdir(parents=True, exist_ok=True)
                outcome_payload: dict[str, Any] = {
                    "schema_version": 1,
                    "run_id": st["run_id"],
                    "position": it["position"],
                    "id6": it["id6"],
                    "setid": it["setid"],
                    "disposition": "executed",
                    "summary": f"executed {it['id6']} on acme",
                    "defect_report": {"state": "none-found", "findings": []},
                    "pushed": False,
                }
                # Emit a malformed questions entry on item 1 to trigger a real questions-reask follow-up turn.
                if it["id6"] == "acm001":
                    outcome_payload["questions"] = [{"question_id": "q1"}]
                (sub_dir / f"{it['position']:02d}-{it['id6']}.json").write_text(
                    json.dumps(outcome_payload), encoding="utf-8"
                )
                log_p = rd / "logs" / f"{it['id6']}-exec.jsonl"
                log_p.write_text('{"event":"acme-done"}\n', encoding="utf-8")
                return 0, f"acme-exec-ses-{it['id6']}", log_p, ["acme-cli", "run"]

            def acme_spawn_followup(
                req: runner_shared.FollowupTurnRequest,
            ) -> tuple[int, str | None, Path, list[str]]:
                followup_requests.append(req)
                assert isinstance(req, runner_shared.FollowupTurnRequest)
                assert req.work_dir is not None
                lane_dir = Path(req.work_dir)
                sub_dir = (
                    lane_dir
                    / ".aw"
                    / "state"
                    / "lane-submissions"
                    / req.state["run_id"]
                    / f"{req.item['position']:02d}-{req.item['id6']}"
                    / f"attempt-{req.attempt_no}"
                    / "outcomes"
                )
                sub_dir.mkdir(parents=True, exist_ok=True)
                (
                    sub_dir / f"{req.item['position']:02d}-{req.item['id6']}.json"
                ).write_text(
                    json.dumps(
                        {
                            "schema_version": 1,
                            "run_id": req.state["run_id"],
                            "position": req.item["position"],
                            "id6": req.item["id6"],
                            "setid": req.item["setid"],
                            "disposition": "executed",
                            "summary": "re-answered defect report",
                            "defect_report": {"state": "none-found", "findings": []},
                            "pushed": False,
                        }
                    ),
                    encoding="utf-8",
                )
                log_p = (
                    req.run_dir / "logs" / f"{req.item['id6']}-{req.log_suffix}.jsonl"
                )
                log_p.write_text('{"event":"acme-followup"}\n', encoding="utf-8")
                return 0, req.session_id, log_p, ["acme-cli", "resume"]

            def acme_spawn_verifier(
                st: dict[str, Any],
                rd: Path,
                it: dict[str, Any],
                v_prompt_file: Path,
                current_plan_path: Path,
                work_dir: Path | str | None,
                tracker: Any,
                attempt_no: int,
            ) -> tuple[int, str | None, Path, list[str]]:
                verifier_calls.append(
                    {
                        "id6": it["id6"],
                        "work_dir": str(work_dir) if work_dir is not None else None,
                        "prompt_text": v_prompt_file.read_text(encoding="utf-8"),
                        "attempt_no": attempt_no,
                    }
                )
                assert work_dir is not None
                v_outcome = (
                    rd
                    / "outcomes"
                    / f"{it['position']:02d}-{it['id6']}-verification.json"
                )
                v_outcome.write_text(
                    json.dumps(
                        {
                            "verdict": "VERIFIED",
                            "disposition": "verified",
                            "summary": "verified on acme",
                            "tests_run": [
                                {
                                    "command": "python3 -m pytest",
                                    "exit_code": 0,
                                    "output": "1 passed",
                                }
                            ],
                        }
                    ),
                    encoding="utf-8",
                )
                v_log = rd / "logs" / f"{it['id6']}-verify.jsonl"
                v_log.write_text('{"event":"acme-verify"}\n', encoding="utf-8")
                return 0, f"acme-verify-ses-{it['id6']}", v_log, ["acme-cli", "verify"]

            binding = runner_shared.HostQueueBinding(
                host_labels=acme_labels,
                host_key="acme",
                driver_label="acme",
                runner_label="acme",
                spawn_executor=acme_spawn_executor,
                spawn_verifier=acme_spawn_verifier,
                spawn_followup=acme_spawn_followup,
                driver_module=None,
            )

            with (
                mock.patch.dict(os.environ, _clean_env(), clear=True),
                mock.patch.object(
                    runner_shared, "driver_begin", return_value=(0, "ok")
                ),
                mock.patch.object(
                    runner_shared, "driver_finalize", return_value=(0, "finalized")
                ),
                mock.patch.object(
                    runner_shared,
                    "integrate_lane_branch",
                    return_value=(True, "merged", ""),
                ),
                mock.patch.object(
                    runner_shared,
                    "run_suite_check",
                    return_value=runner_shared.SuiteCheckResult(
                        True, 0, "1 passed", "1 passed", "", 1.0, 0.1
                    ),
                ),
            ):
                rc = runner_shared.run_queue_core(run_dir, binding=binding)

            out = capsys.readouterr().out
            assert rc == 0, f"Expected exit 0 for two-item third-host queue, got {rc}"
            assert [c["id6"] for c in executor_calls] == ["acm001", "acm002"]

            # Follow-up turn dispatched through binding.spawn_followup with typed FollowupTurnRequest
            assert len(followup_requests) == 1
            req = followup_requests[0]
            assert req.item["id6"] == "acm001"
            assert req.session_id == "acme-exec-ses-acm001"
            assert req.attempt_no == 1
            assert req.log_suffix == "questions-reask"
            assert req.label_suffix == "questions-reask"
            assert req.prompt_path.is_file()
            assert req.work_dir == executor_calls[0]["work_dir"]

            # Fresh-session verifier turn received explicit work_dir and no executor session
            assert [c["id6"] for c in verifier_calls] == ["acm001", "acm002"]
            assert len(executor_calls) == len(verifier_calls)
            for ec, vc in zip(executor_calls, verifier_calls):
                assert vc["work_dir"] == ec["work_dir"]
                assert f"acme-exec-ses-{ec['id6']}" not in vc["prompt_text"]
                assert "fresh Acme session" in vc["prompt_text"]

            # Host-specific attribution in durable state, report, and summary table (never oc/agy)
            final_state = runner_shared.load_state(run_dir)
            assert final_state["driver"]["id"] == "acme_runipd"
            assert [it["status"] for it in final_state["queue"]] == [
                "executed",
                "executed",
            ]
            assert (
                final_state["queue"][0]["attempts"][0]["verify_session_id"]
                == "acme-verify-ses-acm001"
            )
            report_text = (run_dir / "execution-report.md").read_text(encoding="utf-8")
            assert report_text.startswith("# Acme IPD Driver Execution Report:")
            assert "acme" in out.lower()
            assert "opencode" not in out.lower()
            assert "antigravity" not in out.lower()

    @pytest.mark.core
    def test_third_host_attribution_across_escalation_probe_unclosed_and_carrier(
        self, tmp_path: Path
    ) -> None:
        acme_labels = _make_acme_host_labels()
        with _registered_third_host(acme_labels):
            assert runner_shared._host_key_for_labels(acme_labels) == "acme"
            assert (
                runner_shared._detect_state_host({"driver": {"id": "acme_runipd"}})
                == "acme"
            )
            assert (
                runner_shared.build_resume_argv(
                    {"run_id": "run-1", "repo": str(tmp_path)},
                    host_labels=acme_labels,
                )[3]
                == "acme"
            )

            # 1. check_runaway_escalation writes third-host resume command into answers.md
            run_dir = tmp_path / "run-esc"
            run_dir.mkdir(parents=True)
            esc_state: dict[str, Any] = {
                "repo": str(tmp_path),
                "run_id": "run-esc",
                "driver": {"id": acme_labels.id},
                "options": {"max_park_percent": 50, "runaway_min_parked": 5},
                "queue": [
                    {
                        "id6": f"esc00{i}",
                        "status": "awaiting-human",
                        "emergent_parked": True,
                        "attempts": [1],
                    }
                    for i in range(5)
                ],
            }
            assert (
                runner_shared.check_runaway_escalation(
                    run_dir,
                    esc_state,
                    save_state_fn=lambda *a, **k: None,
                )
                is True
            )
            answers_text = (run_dir / "answers.md").read_text(encoding="utf-8")
            assert "aw acme run resume run-esc" in answers_text
            assert "aw oc run" not in answers_text
            assert "aw agy run" not in answers_text

            # 2. render_unclosed_report uses third-host command rather than oc/agy
            unclosed_state = {
                "run_id": "run-unclosed",
                "driver": {"id": acme_labels.id},
                "exit_reason": "STOPPED (Level 1: stop-after-call)",
                "events": [
                    {
                        "event": "deliberate-stop",
                        "at": "2026-12-06T01:02:03Z",
                        "not_started": ["acm010"],
                    }
                ],
                "queue": [
                    {
                        "id6": "acm010",
                        "from_backlog": "bkl010",
                        "status": "queued",
                    }
                ],
            }
            unclosed_report = runner_shared.render_unclosed_report(unclosed_state)
            assert "aw acme run resume run-unclosed" in unclosed_report
            assert "aw oc run" not in unclosed_report
            assert "aw agy run" not in unclosed_report

            # 3. enforce_orchestrator_probe_gate uses third-host remedy (never oc/agy)
            repo_root = tmp_path / "probe-repo"
            _init_git_repo(repo_root)
            orch_path = Path(
                RecordBuilder(repo_root).plan(
                    id6="orc001",
                    title="Acme orchestrator",
                    slug="orch",
                    when="2026-12-06",
                    plan_role="orchestrator",
                    set="acmeset",
                    order=0,
                    status="approved",
                    approval="2026-12-06, recorded via aw ipd set: status set to approved",
                    readiness="go",
                    scope_paths="src/",
                    item_dependencies="none",
                    priority="medium",
                    work_kind="feature",
                    author="test",
                    highest_e_allocated="01",
                    body=(
                        "## Goal\nCoordinate.\n\n"
                        "## Detailed Implementation Checklist (TODO)\n"
                        "- [ ] E-01 Extra uncovered step.\n"
                        "  - Depends on: none\n"
                        "  - Expected outcome: done.\n"
                        "  - Execution state: pending\n\n"
                        "## Child IPDs, sequence, and dependencies\n"
                        "| Order | Id | File | Purpose | Depends on |\n"
                        "|---|---|---|---|---|\n"
                        "| 01 | `cld001` | `20261206-acmeset-01-cld001-child.ipd.md` | child | none |\n\n"
                        "## Validation and cross-check (verify before reporting done)\n"
                        "- [ ] V-01 validates E-01\n"
                        "  - Required evidence: check.\n"
                        "  - Observed evidence:\n"
                        "  - Result: pending\n\n"
                        "## Approval and execution gate\n- Size assessment: standard\n"
                    ),
                )
            )
            probe_run_dir = repo_root / ".aw" / "runs" / "run-probe"
            probe_run_dir.mkdir(parents=True)
            probe_state: dict[str, Any] = {
                "repo": str(repo_root),
                "run_id": "run-probe",
                "driver": {"id": acme_labels.id},
                "queue": [
                    {
                        "id6": "orc001",
                        "setid": "acmeset",
                        "kind": "orchestrator",
                        "action": "orchestrate",
                        "status": "queued",
                        "configured_file": str(orch_path.relative_to(repo_root)),
                    }
                ],
            }
            fake_outcome = runner_shared.ProbeOutcome(
                id6="orc001",
                answer=runner_shared.PROBE_ANSWER_EXECUTIONS,
                quotes=("E-01 Extra uncovered step.",),
                calls=1,
                cached=False,
                detail="uncovered work",
            )
            with mock.patch.object(
                runner_shared, "probe_orchestrator", return_value=fake_outcome
            ):
                gate_dec = runner_shared.enforce_orchestrator_probe_gate(
                    probe_run_dir,
                    probe_state,
                    repo=repo_root,
                    host="acme",
                    labels=acme_labels,
                    interactive=False,
                    write_report_fn=lambda *a, **k: None,
                )
            assert gate_dec.proceed is False
            assert gate_dec.refusal is not None
            assert "aw acme run" in gate_dec.refusal.remedy
            assert "aw oc run" not in gate_dec.refusal.remedy
            assert "aw agy run" not in gate_dec.refusal.remedy

            # 4. perform_carrier_verification routes through spawn_followup without touching raw_launcher
            carrier_repo = tmp_path / "carrier-repo"
            _init_git_repo(carrier_repo)
            _add_approved_plan(carrier_repo, id6="car001", order=1, slug="carrier")
            plan_a = Path(
                RecordBuilder(carrier_repo).plan(
                    id6="car002",
                    title="Deferred to car001",
                    slug="deferred",
                    when="2026-12-06",
                    plan_role="child",
                    set="acmeset",
                    order=2,
                    status="approved",
                    approval="2026-12-06, recorded via aw ipd set: status set to approved",
                    readiness="go",
                    scope_paths="src/",
                    item_dependencies="none",
                    priority="medium",
                    work_kind="feature",
                    author="test",
                    highest_e_allocated="01",
                    body=(
                        "## Goal\nDefer item.\n\n"
                        "## Detailed Implementation Checklist (TODO)\n"
                        "- [ ] E-01 Work.\n"
                        "  - Depends on: none\n"
                        "  - Expected outcome: ok.\n"
                        "  - Execution state: pending\n\n"
                        "## Deferred / out of scope (with reason)\n"
                        "- Follow-up task owned by carrier.\n"
                        "  - Carrier: car001\n\n"
                        "## Validation and cross-check (verify before reporting done)\n"
                        "- [ ] V-01 validates E-01\n"
                        "  - Required evidence: ok.\n"
                        "  - Observed evidence:\n"
                        "  - Result: pending\n\n"
                        "## Approval and execution gate\n- Size assessment: standard\n"
                    ),
                )
            )
            carrier_run_dir = carrier_repo / ".aw" / "runs" / "run-carrier"
            (carrier_run_dir / "prompts").mkdir(parents=True)
            seen_followups: list[runner_shared.FollowupTurnRequest] = []
            raw_called: list[bool] = []

            runner_shared.perform_carrier_verification(
                target_repo=carrier_repo,
                b_id6="car001",
                item={"id6": "car001", "position": 1},
                attempt={"session_id": "acme-ses-car"},
                state={"run_id": "run-carrier", "driver": {"id": acme_labels.id}},
                run_dir=carrier_run_dir,
                plan_path=plan_a,
                attempt_no=1,
                raw_launcher=lambda *a, **k: raw_called.append(True),
                host_labels=acme_labels,
                tracker=None,
                work_dir=carrier_repo,
                spawn_followup=lambda req: seen_followups.append(req),
            )
            assert raw_called == []
            assert len(seen_followups) == 1
            assert seen_followups[0].log_suffix == "carrier-verification"
            assert seen_followups[0].session_id == "acme-ses-car"

            # 5. perform_coordinator_proposal_file attributes small proposals to third host
            prop_repo = tmp_path / "prop-repo"
            _init_git_repo(prop_repo)
            (prop_repo / ".gitignore").write_text(
                ".aw/state/\n.aw/runs/\n", encoding="utf-8"
            )
            prop_plan = _add_approved_plan(
                prop_repo, id6="prp001", order=1, slug="prop"
            )
            subprocess.run(
                ["git", "add", ".gitignore", ".aw/records"], cwd=prop_repo, check=True
            )
            subprocess.run(["git", "commit", "-qm", "init"], cwd=prop_repo, check=True)
            prop_run_dir = prop_repo / ".aw" / "runs" / "run-prop"
            prop_run_dir.mkdir(parents=True)
            captured_scaffold_cmds: list[list[str]] = []
            real_subproc_run = subprocess.run

            def spy_subproc_run(cmd: Any, *args: Any, **kwargs: Any) -> Any:
                if isinstance(cmd, list) and "scaffold" in cmd:
                    captured_scaffold_cmds.append(list(cmd))
                    return subprocess.CompletedProcess(
                        cmd, 1, stdout="", stderr="stopped after capturing author"
                    )
                return real_subproc_run(cmd, *args, **kwargs)

            with (
                mock.patch.dict(
                    os.environ,
                    {**_clean_env(), "AW_EXECUTION_ROLE": "coordinator"},
                    clear=True,
                ),
                mock.patch.object(subprocess, "run", side_effect=spy_subproc_run),
            ):
                runner_shared.perform_coordinator_proposal_file(
                    run_dir=prop_run_dir,
                    state={
                        "repo": str(prop_repo),
                        "run_id": "run-prop",
                        "driver": {"id": acme_labels.id},
                        "options": {},
                    },
                    item={
                        "id6": "prp001",
                        "configured_file": str(prop_plan.relative_to(prop_repo)),
                    },
                    proposal={
                        "kind": "tool-defect",
                        "blocked_by": "minor gate defect",
                        "why": "out of scope",
                        "proposed_change": "fix minor gate defect",
                        "paths": ["agent_workflows/runner_shared.py"],
                        "size": "small",
                    },
                )
            assert len(captured_scaffold_cmds) == 1
            scaffold_argv = captured_scaffold_cmds[0]
            author_idx = scaffold_argv.index("--author") + 1
            assert "aw acme run" in scaffold_argv[author_idx]
            assert "aw oc run" not in scaffold_argv[author_idx]
            assert "aw agy run" not in scaffold_argv[author_idx]

    @pytest.mark.core
    def test_third_host_unregistered_state_still_never_misclassifies_as_oc_or_agy(
        self, tmp_path: Path
    ) -> None:
        """Even without registering HostLabels on runner_shared, driver.id='acme_runipd' stays 'acme'."""
        state = {"driver": {"id": "acme_runipd"}}
        assert runner_shared._detect_state_host(state) == "acme"
        resolved = runner_shared._resolve_host_labels(state)
        assert resolved.command == "aw acme run"
        assert resolved.id == "acme_runipd"
        assert runner_shared.host_command_for_state(state) == "aw acme run"
        # A third-host id containing the substring "oc" must not be misclassified as OpenCode.
        assert (
            runner_shared.host_command_for_state({"driver": {"id": "local_runipd"}})
            == "aw local run"
        )
        assert runner_shared.host_command_for_state({}) == "aw <agy|oc> run"


class TestCrossHostResumeSessionClearing:
    """(3) Cross-host resume clears incompatible sessions between a third host and OC/AGY."""

    @pytest.mark.core
    @pytest.mark.parametrize(
        "from_host,from_id,to_host,to_labels_factory",
        [
            ("acme", "acme_runipd", "oc", lambda: runner_shared.OC_HOST_LABELS),
            ("oc", "oc_runipd", "acme", _make_acme_host_labels),
            ("acme", "acme_runipd", "agy", lambda: runner_shared.AGY_HOST_LABELS),
            ("agy", "agy_runipd", "acme", _make_acme_host_labels),
        ],
    )
    def test_cross_host_resume_clears_sessions_between_third_host_and_shipped_hosts(
        self,
        from_host: str,
        from_id: str,
        to_host: str,
        to_labels_factory: Any,
    ) -> None:
        acme_labels = _make_acme_host_labels()
        with _registered_third_host(acme_labels):
            state: dict[str, Any] = {
                "run_id": "run-xhost",
                "driver": {"id": from_id, "path": None, "sha256": None},
                "session_id": f"{from_host}-ses-01",
                "set_sessions": {"acmeset": f"{from_host}-ses-01"},
                runner_shared.REVIEW_SWEEP_SESSION_KEY: f"{from_host}-sweep-01",
                "review_sweep_session_host": from_host,
                "session_item_count": 2,
                "options": {
                    "model": "prior-model",
                    "session": f"{from_host}-ses-01",
                },
                "queue": [
                    {
                        "position": 1,
                        "id6": "xh0001",
                        "setid": "acmeset",
                        "action": "execute",
                        "status": "partial",
                        "question_resume_session": f"{from_host}-ses-01",
                        "attempts": [
                            {
                                "number": 1,
                                "session_id": f"{from_host}-ses-01",
                                "review_steps": [
                                    {"prompt": 1, "session_id": f"{from_host}-ses-01"}
                                ],
                            }
                        ],
                    }
                ],
            }
            target_labels = to_labels_factory()
            changed, notice = runner_shared.apply_resume_host_and_model_switch(
                state,
                argparse.Namespace(
                    model="next-model",
                    effort=None,
                    variant=None,
                    opencode=None,
                    session=None,
                ),
                target_host=to_host,
                target_labels=target_labels,
            )
            assert changed is True
            assert notice is not None and f"{from_host} -> {to_host}" in notice
            assert state["driver"]["id"] == target_labels.id
            assert state["session_id"] is None
            assert state["set_sessions"] == {}
            assert state[runner_shared.REVIEW_SWEEP_SESSION_KEY] is None
            assert "review_sweep_session_host" not in state
            assert state["options"]["session"] is None
            assert "question_resume_session" not in state["queue"][0]
            assert (
                state["queue"][0]["attempts"][0]["session_invalidated_by_switch"]
                is True
            )
            assert (
                state["queue"][0]["attempts"][0]["review_steps"][0]["session_id"]
                is None
            )
            assert state["resume_handoffs"][-1]["from_host"] == from_host
            assert state["resume_handoffs"][-1]["to_host"] == to_host
            assert state["resume_handoffs"][-1]["sessions_cleared"] is True

    def test_review_sweep_session_host_invalidates_between_third_host_and_oc(
        self, tmp_path: Path
    ) -> None:
        """A review-sweep session stamped by 'acme' is cleared when resumed on 'oc' and vice versa."""
        acme_labels = _make_acme_host_labels()
        for prev_host, next_labels in (
            ("acme", runner_shared.OC_HOST_LABELS),
            ("oc", acme_labels),
        ):
            repo_root = tmp_path / f"sweep-{prev_host}"
            _init_git_repo(repo_root)
            plan_path = _add_approved_plan(
                repo_root, id6="swp001", order=1, slug="sweep", status="to-review"
            )
            subprocess.run(["git", "add", "-A"], cwd=repo_root, check=True)
            subprocess.run(
                ["git", "commit", "-qm", "initial"], cwd=repo_root, check=True
            )

            run_dir = repo_root / ".aw" / "runs" / "run-sweep"
            for sub in ("prompts", "logs", "outcomes"):
                (run_dir / sub).mkdir(parents=True, exist_ok=True)
            item: dict[str, Any] = {
                "position": 1,
                "id6": "swp001",
                "setid": "acmeset",
                "action": "review",
                "status": "queued",
                "configured_file": str(plan_path.relative_to(repo_root)),
                "attempts": [],
            }
            state: dict[str, Any] = {
                "repo": str(repo_root),
                "run_id": "run-sweep",
                "queue": [item],
                "options": {
                    "isolate_review": True,
                    "validate": False,
                    "no_verify": True,
                },
                runner_shared.REVIEW_SWEEP_SESSION_KEY: f"{prev_host}-stale-sweep-ses",
                "review_sweep_session_host": prev_host,
                "review_sweep_session_at": runner_shared.utc_now(),
            }
            observed_sessions: list[str | None] = []

            def spy_exec(
                st: dict[str, Any],
                rd: Path,
                it: dict[str, Any],
                prompt_p: Path,
                work_dir: Path | str | None,
                tracker: Any,
                p_path: Path,
                attempt_no: int,
                session_id: str | None,
                use_continue: bool,
            ) -> tuple[int, str | None, Path, list[str]]:
                observed_sessions.append(session_id)
                log_p = rd / "logs" / "review.jsonl"
                log_p.write_text("", encoding="utf-8")
                return 0, f"fresh-{next_labels.argv_tokens[0]}-ses", log_p, ["mock"]

            binding = runner_shared.HostQueueBinding(
                host_labels=next_labels,
                host_key=next_labels.argv_tokens[0],
                driver_label=next_labels.argv_tokens[0],
                runner_label=next_labels.argv_tokens[0],
                spawn_executor=spy_exec,
                spawn_verifier=_dummy_verifier,
                spawn_followup=_dummy_followup,
            )
            with mock.patch.dict(os.environ, _clean_env(), clear=True):
                runner_shared.execute_item_core(
                    run_dir, state, item, False, binding=binding
                )

            assert observed_sessions == [None], (
                f"Expected stale {prev_host!r} sweep session to be cleared on {next_labels.id}, "
                f"but received {observed_sessions!r}"
            )
            assert state["review_sweep_session_host"] == next_labels.argv_tokens[0]


class TestExistingDriversRunQueueDelegation:
    """(4) runners.oc.run_queue and runners.agy.run_queue delegate to run_queue_core."""

    @pytest.mark.core
    @pytest.mark.parametrize(
        "driver_mod,expected_labels,expected_key,expected_driver_label,expected_runner_label",
        [
            (
                oc_runipd,
                runner_shared.OC_HOST_LABELS,
                "oc",
                "opencode",
                "opencode",
            ),
            (
                agy_runipd,
                runner_shared.AGY_HOST_LABELS,
                "agy",
                "antigravity",
                "agy",
            ),
        ],
    )
    def test_run_queue_delegates_with_host_binding_and_late_bound_collaborators(
        self,
        tmp_path: Path,
        driver_mod: Any,
        expected_labels: runner_shared.HostLabels,
        expected_key: str,
        expected_driver_label: str,
        expected_runner_label: str,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        # (a) Verify run_queue delegates directly to runner_shared.run_queue_core with proper binding
        captured: dict[str, Any] = {}

        def fake_run_queue_core(
            run_dir: Path, *, binding: runner_shared.HostQueueBinding, **kwargs: Any
        ) -> int:
            captured["run_dir"] = run_dir
            captured["binding"] = binding
            captured["kwargs"] = kwargs
            return 7

        with mock.patch.object(
            runner_shared, "run_queue_core", side_effect=fake_run_queue_core
        ):
            if driver_mod is agy_runipd:
                # Preserves default retry_incomplete=False on agy_runipd.run_queue
                rc = driver_mod.run_queue(tmp_path)
            else:
                rc = driver_mod.run_queue(tmp_path, False)

        assert rc == 7
        assert captured["run_dir"] == tmp_path
        binding = captured["binding"]
        assert isinstance(binding, runner_shared.HostQueueBinding)
        assert binding.host_labels is expected_labels
        assert binding.host_key == expected_key
        assert binding.driver_label == expected_driver_label
        assert binding.runner_label == expected_runner_label
        assert binding.driver_module is driver_mod
        assert captured["kwargs"]["retry_incomplete"] is False

        # (b) Verify late-bound execute_item and save_state monkeypatches are honored through run_queue_core
        repo_root = tmp_path / f"repo-{expected_key}"
        _init_git_repo(repo_root)
        plan_path = _add_approved_plan(repo_root, id6="del001", order=1, slug="deleg")
        run_dir = repo_root / ".aw" / "runs" / f"run-{expected_key}"
        run_dir.mkdir(parents=True)
        state = {
            "run_id": f"run-{expected_key}",
            "repo": str(repo_root),
            "driver": {"id": expected_labels.id},
            "options": {"output_mode": "clean", "verbosity": 0},
            "queue": [
                {
                    "position": 1,
                    "id6": "del001",
                    "setid": "acmeset",
                    "action": "execute",
                    "status": "queued",
                    "configured_file": str(plan_path.relative_to(repo_root)),
                    "dependencies": [],
                    "attempts": [],
                }
            ],
        }
        (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")

        exec_calls: list[str] = []
        save_calls: list[str] = []
        orig_save = driver_mod.save_state

        def spy_save(rd: Path, st: dict[str, Any]) -> None:
            save_calls.append(rd.name)
            orig_save(rd, st)

        def spy_execute_item(
            rd: Path,
            st: dict[str, Any],
            it: dict[str, Any],
            recovery: bool = False,
            tracker: Any = None,
        ) -> None:
            exec_calls.append(it["id6"])
            it["status"] = "executed"
            driver_mod.save_state(rd, st)

        with (
            mock.patch.object(driver_mod, "execute_item", side_effect=spy_execute_item),
            mock.patch.object(driver_mod, "save_state", side_effect=spy_save),
        ):
            rc2 = driver_mod.run_queue(run_dir, False)

        assert rc2 == 0
        assert exec_calls == ["del001"]
        assert len(save_calls) >= 1

        # (c) Verify spawn_followup preserves each host launcher's positional call shape via late lookup
        launcher_attr = "run_opencode" if driver_mod is oc_runipd else "run_agy_turn"
        followup_calls: list[tuple[tuple[Any, ...], dict[str, Any]]] = []

        def fake_launcher(
            *args: Any, **kwargs: Any
        ) -> tuple[int, str, Path, list[str]]:
            followup_calls.append((args, kwargs))
            return 0, "ses-f", tmp_path / "f.jsonl", [expected_key]

        req = runner_shared.FollowupTurnRequest(
            state=state,
            run_dir=run_dir,
            item=state["queue"][0],
            plan_path=plan_path,
            prompt_path=tmp_path / "p.md",
            attempt_no=2,
            session_id="ses-orig",
            work_dir=str(repo_root),
            log_suffix="defect-reask",
            label_suffix="defect-reask",
            tracker=None,
        )
        with mock.patch.object(driver_mod, launcher_attr, side_effect=fake_launcher):
            binding.spawn_followup(req)

        assert len(followup_calls) == 1
        f_args, f_kwargs = followup_calls[0]
        if driver_mod is oc_runipd:
            assert len(f_args) == 6
            assert f_args[3] == plan_path
            assert f_args[4] == tmp_path / "p.md"
            assert f_args[5] == 2
            assert f_kwargs["resume_session"] == "ses-orig"
        else:
            assert len(f_args) == 5
            assert f_args[3] == tmp_path / "p.md"
            assert f_args[4] == 2
            assert f_kwargs["session_id"] == "ses-orig"
            assert f_kwargs["use_continue"] is False


class TestRunnerSharedSubprocessHostIndependence:
    """(5) Fresh subprocess proves runner_shared runs a third-host queue with oc and agy blocked."""

    def test_runner_shared_imports_and_runs_third_host_queue_with_oc_and_agy_blocked(
        self,
    ) -> None:
        code = """
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

consulted = []
BLOCKED = {
    "agent_workflows.runners.oc",
    "agent_workflows.runners.agy",
    "agent_workflows.oc_runipd",
    "agent_workflows.agy_runipd",
}

class DriverBlocker:
    def find_spec(self, fullname, path, target=None):
        if fullname.startswith("agent_workflows"):
            consulted.append(fullname)
        for blocked in BLOCKED:
            if fullname == blocked or fullname.startswith(blocked + "."):
                raise ImportError("DRIVER BLOCKED: " + fullname)
        return None

sys.meta_path.insert(0, DriverBlocker())

from agent_workflows import runner_shared
from tests.record_builder import RecordBuilder

labels = runner_shared.HostLabels(
    id="indep_runipd",
    command="aw indep run",
    review_command="aw indep review",
    argv_tokens=("indep",),
    argv_subcommands=("run", "runipd"),
    product="Indep",
    report_title="# Indep IPD Driver Execution Report:",
    shell_tool=None,
    emits_launch_identity=False,
    full_auto_actor="aw indep run --full-auto",
    dependency_block_recovery="re-run with `aw indep runipd resume --retry-incomplete <run-id>`",
)

with tempfile.TemporaryDirectory() as td:
    repo = Path(td) / "repo"
    repo.mkdir()
    for cmd in (
        ["git", "init", "-q"],
        ["git", "config", "user.email", "test@example.invalid"],
        ["git", "config", "user.name", "Test"],
    ):
        subprocess.run(cmd, cwd=repo, check=True, capture_output=True)
    (repo / ".gitignore").write_text(".aw/state/\\n.aw/runs/\\n.aw/worktrees/\\n", encoding="utf-8")
    plan_path = Path(
        RecordBuilder(repo).plan(
            id6="ind001",
            title="Independent host plan",
            slug="indep",
            when="2026-12-06",
            plan_role="child",
            set="indepset",
            order=1,
            status="approved",
            approval="2026-12-06, recorded via aw ipd set: status set to approved",
            readiness="go",
            scope_paths="src/indep.txt",
            item_dependencies="none",
            priority="medium",
            work_kind="chore",
            author="test",
            highest_e_allocated="01",
            body=(
                "## Goal\\nProve driver independence.\\n\\n"
                "## Detailed Implementation Checklist (TODO)\\n"
                "- [x] E-01 Run.\\n  - Depends on: none\\n  - Expected outcome: ok.\\n  - Execution state: performed\\n\\n"
                "## Validation and cross-check (verify before reporting done)\\n"
                "- [x] V-01 validates E-01\\n  - Required evidence: ok.\\n  - Observed evidence: ok.\\n  - Result: pass\\n\\n"
                "## Approval and execution gate\\n- Size assessment: standard\\n"
            ),
        )
    )
    subprocess.run(["git", "add", ".gitignore", ".aw/records"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=repo, check=True)

    run_dir = repo / ".aw" / "runs" / "run-indep"
    for sub in ("prompts", "logs", "outcomes"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)
    state = {
        "schema_version": runner_shared.SCHEMA_VERSION,
        "run_id": "run-indep",
        "repo": str(repo),
        "driver": {"id": labels.id, "path": None, "sha256": None},
        "host_capabilities": {"host": "indep", "descriptor": {"supports_fresh_verifier_session": True}},
        "options": {
            "isolate_worktree": False,
            "self_finalize": True,
            "validate": False,
            "no_verify": True,
            "output_mode": "clean",
            "verbosity": 0,
        },
        "queue": [
            {
                "position": 1,
                "id6": "ind001",
                "setid": "indepset",
                "order": 1,
                "action": "execute",
                "status": "queued",
                "configured_file": str(plan_path.relative_to(repo)),
                "dependencies": [],
                "attempts": [],
            }
        ],
    }
    runner_shared.save_state(
        run_dir,
        state,
        write_report=lambda rd, st: runner_shared.write_report(rd, st, labels=labels),
    )

    def spawn_exec(st, rd, it, prompt_p, work_dir, tracker, p_path, attempt_no, ses_id, use_cont):
        (rd / "outcomes" / "01-ind001.json").write_text(
            json.dumps({
                "disposition": "executed",
                "defect_report": {"state": "none-found", "findings": []},
                "pushed": False,
            }),
            encoding="utf-8",
        )
        lp = rd / "logs" / "ind001.jsonl"
        lp.write_text("ok\\n", encoding="utf-8")
        return 0, "indep-ses-1", lp, ["indep-cli"]

    def spawn_ver(st, rd, it, vp, cp, work_dir, tracker, attempt_no):
        return 0, None, rd / "logs" / "ver.jsonl", ["indep-cli"]

    def spawn_fu(req):
        return 0, req.session_id, req.run_dir / "logs" / "fu.jsonl", ["indep-cli"]

    binding = runner_shared.HostQueueBinding(
        host_labels=labels,
        host_key="indep",
        driver_label="indep",
        runner_label="indep",
        spawn_executor=spawn_exec,
        spawn_verifier=spawn_ver,
        spawn_followup=spawn_fu,
    )

    for k in ("AW_EXECUTION_ROLE", "AW_RUN_ID", "AW_ITEM_ID6"):
        os.environ.pop(k, None)

    orig_begin = runner_shared.driver_begin
    orig_finalize = runner_shared.driver_finalize
    orig_suite = runner_shared.run_suite_check
    runner_shared.driver_begin = lambda *a, **k: (0, "ok")
    runner_shared.driver_finalize = lambda *a, **k: (0, "finalized")
    runner_shared.run_suite_check = lambda *a, **k: runner_shared.SuiteCheckResult(
        True, 0, "ok", "ok", "", 0.1, 0.0
    )
    try:
        rc = runner_shared.run_queue_core(run_dir, binding=binding)
    finally:
        runner_shared.driver_begin = orig_begin
        runner_shared.driver_finalize = orig_finalize
        runner_shared.run_suite_check = orig_suite

    loaded_blocked = [m for m in BLOCKED if m in sys.modules]
    if loaded_blocked:
        print(f"ERROR: blocked drivers loaded: {loaded_blocked}", file=sys.stderr)
        sys.exit(2)
    if "agent_workflows.runner_shared" not in consulted:
        print(f"ERROR: blocker not consulted for runner_shared: {consulted}", file=sys.stderr)
        sys.exit(3)
    final_st = runner_shared.load_state(run_dir)
    if rc != 0 or final_st["queue"][0]["status"] != "executed":
        print(f"ERROR: unexpected rc={rc} status={final_st['queue'][0]['status']}", file=sys.stderr)
        sys.exit(4)
    print(f"OK_INDEP rc={rc} status={final_st['queue'][0]['status']} loaded_blocked={loaded_blocked}")
"""
        proc = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, (
            f"Fresh-subprocess driver-independence test failed (exit {proc.returncode}).\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
        assert "OK_INDEP rc=0 status=executed loaded_blocked=[]" in proc.stdout
