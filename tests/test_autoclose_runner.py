"""Behavioral tests for managed-runner deterministic auto-closeout (plan 35qif-yar39, backlog 24nub-wum69).

Drives ``agent_workflows.runner_shared`` across all five managed runner landing paths:
  1. ``execute_item_core`` (isolated lane merge and non-isolated execution);
  2. ``dispatch_orchestrator_item`` (Order-00 Set orchestrator retirement);
  3. ``integrate_retired_lane`` (in-lane retired plan integration);
  4. ``finish_reintegrated_item`` (stranded-lane reintegration);
  5. ``retry_deferred_integrations`` (deferred isolated-lane re-attempt).

Proves deterministic backlog and specification auto-closeout with zero Large Language Model (LLM)
turns, zero agent subprocess calls during closeout, zero network calls, preserved in-lane
``wrote_in == "lane"`` contracts, and safe companion-records commit isolation.
"""

from __future__ import annotations

import json
import socket
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest import mock

import pytest

from agent_workflows import (
    artifact_meta,
    autoclose,
    ipd_lifecycle,
    orchestrator_readiness,
    project_context,
    runner_shared,
    status_set,
    worktree_lease,
)
from agent_workflows.runners import oc as oc_runipd
from agent_workflows.term import Term
from tests import support
from tests.record_builder import RecordBuilder
from tests.test_companion_runner_integration import (
    _patched_env,
    _provision_companion_repos,
)


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        check=True,
        capture_output=True,
        text=True,
    )
    return proc.stdout.strip()


def _init_repo(root: Path, name: str = "repo") -> Path:
    repo = support.clone_template_git_repo(root / name, with_commit=False)
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/records/runs/\n.aw/runs/\n.aw/worktrees/\n.aw/records/history.jsonl\n",
        encoding="utf-8",
    )
    cfg = repo / ".aw" / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "project.json").write_text('{"metadata_schema": 2}\n', encoding="utf-8")
    (repo / "README.md").write_text("# Test repo\n", encoding="utf-8")
    (repo / "src.txt").write_text("seed\n", encoding="utf-8")
    RecordBuilder(repo).release(
        version="1.0.0",
        id6="rel001",
        when="2026-12-01",
        set="rel001",
        order=1,
        slug="v1",
        status="planned",
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "initial commit")
    return repo


def _commit_all(repo: Path, msg: str = "seed fixtures") -> str:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", msg)
    return _git(repo, "rev-parse", "HEAD")


def _conforming_plan_body(
    *,
    spec_id6: str | None = None,
    req_ids: list[str] | None = None,
    ac_ids: list[str] | None = None,
) -> str:
    req_part = ""
    ac_part = ""
    if spec_id6 and req_ids:
        req_part = " (" + ", ".join(f"`{spec_id6}` `{r}`" for r in req_ids) + ")"
    if spec_id6 and ac_ids:
        ac_part = " (" + ", ".join(f"`{spec_id6}` `{a}`" for a in ac_ids) + ")"
    return (
        "## Goal\n\nImplement planned change.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        f"- [x] E-01 Apply change{req_part}\n"
        "  - Depends on: none\n"
        "  - Expected outcome: change applied.\n"
        "  - Execution state: performed\n\n"
        "## Project conventions discovered (Step 0)\n\n- None.\n\n"
        "## Findings\n\nNone.\n\n"
        "## Proposed changes (ordered, validatable)\n\n1. Update src.txt.\n\n"
        "## Deferred / out of scope (with reason)\n\n- None.\n\n"
        "## Scope check\n\n- Over-scope: none.\n- Under-scope: none.\n\n"
        "## Required tests / validation\n\n- Run pytest.\n\n"
        "## Spec / documentation sync\n\n- None.\n\n"
        "## Open questions\n\n- None.\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        f"- [x] V-01 validates E-01{ac_part}\n"
        "  - Required evidence: check src.txt.\n"
        "  - Observed evidence: verified src.txt updated.\n"
        "  - Result: pass\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n"
    )


def _make_plan(
    repo: Path,
    *,
    id6: str,
    set_id: str,
    order: int = 1,
    slug: str = "plan",
    disposition: str = "pending",
    status: str | None = None,
    plan_role: str = "child",
    from_backlog: str | None = None,
    from_spec: str | None = None,
    blocks_release: str | None = None,
    supersedes: str | None = None,
    split_from: str | None = None,
    body: str | None = None,
) -> Path:
    eff_status = status or (
        disposition
        if disposition in ("executed", "superseded", "not-executed")
        else "approved"
    )
    extra: dict[str, Any] = {}
    if from_backlog is not None:
        extra["from_backlog"] = from_backlog
    if from_spec is not None:
        extra["from_spec"] = from_spec
    if blocks_release is not None:
        extra["blocks_release"] = blocks_release
    if supersedes is not None:
        extra["supersedes"] = supersedes
    if split_from is not None:
        extra["split_from"] = split_from
    out = RecordBuilder(repo).plan(
        id6=id6,
        title=f"Plan {id6}",
        slug=slug,
        when="2026-12-10",
        plan_role=plan_role,
        set=set_id,
        order=order,
        status=eff_status,
        disposition=disposition,
        scope_paths="src.txt",
        item_dependencies="none",
        priority="medium",
        work_kind="chore",
        author="test",
        readiness="go-pending-approval",
        approval="2026-12-10, recorded via aw ipd set: status set to approved",
        highest_e_allocated="01",
        raw_fields={"Concern": "Test concern.", "Scope": "Test scope."},
        body=body or _conforming_plan_body(),
        **extra,
    )
    assert isinstance(out, Path)
    return out


def _make_backlog(
    repo: Path,
    *,
    id6: str,
    status: str = "graduated",
    slug: str = "item",
    blocks_release: str | None = None,
    graduated_to: str | None = None,
) -> Path:
    extra: dict[str, Any] = {}
    if blocks_release is not None:
        extra["blocks_release"] = blocks_release
    if graduated_to is not None:
        extra["graduated_to"] = graduated_to
    out = RecordBuilder(repo).backlog(
        id6=id6,
        set=id6,
        order=1,
        slug=slug,
        status=status,
        summary=f"Backlog {id6}",
        when="2026-12-10",
        **extra,
    )
    assert isinstance(out, Path)
    return out


def _make_spec(
    repo: Path,
    *,
    id6: str,
    status: str = "approved",
    slug: str = "spec",
    from_backlog: str | None = None,
    graduated_to: str | None = None,
    deferred_id: bool = False,
) -> Path:
    extra: dict[str, Any] = {}
    if from_backlog is not None:
        extra["from_backlog"] = from_backlog
    if graduated_to is not None:
        extra["graduated_to"] = graduated_to
    deferred_line = (
        "\n- R-02 [Deferred]: Deferred requirement pending follow-up.\n"
        if deferred_id
        else ""
    )
    body = (
        "## Goal\n\nSpecification for deterministic runner closeout.\n\n"
        "## Requirements\n\n"
        "- R-01: Must apply change cleanly.\n"
        f"{deferred_line}\n"
        "## Acceptance Criteria\n\n"
        "- AC-01: Verified change applied.\n"
    )
    out = RecordBuilder(repo).spec(
        id6=id6,
        set=id6,
        order=1,
        slug=slug,
        title=f"Spec {id6}",
        status=status,
        when="2026-12-10",
        body=body,
        **extra,
    )
    assert isinstance(out, Path)
    return out


def _read_events(run_dir: Path) -> list[dict[str, Any]]:
    path = run_dir / "events.jsonl"
    if not path.is_file():
        return []
    out: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def _meta_status(repo: Path, id6: str) -> str:
    artifact_meta.drop_scan_freshness()
    ctx = project_context.resolve_project_context(target_repo=str(repo))
    st = artifact_meta.read(id6, project_context=ctx)
    assert st is not None
    return str(st.status)


def _meta_history(repo: Path, id6: str) -> list[dict[str, Any]]:
    log_path = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    return [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _make_run_dir(repo: Path, run_id: str) -> Path:
    run_dir = repo / ".aw" / "runs" / run_id
    for sub in ("prompts", "logs", "outcomes"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)
    return run_dir


def _in_process_finalize_stub(
    target_repo: Path,
    plan_path: Path,
    id6: str,
    actor: str,
    message: str,
    *,
    run_id: str | None = None,
    evidence_out: dict[str, Any] | None = None,
    policy_override: Any = None,
) -> tuple[int, str]:
    """Fast behavioral double for driver_finalize that executes real ipd_lifecycle.finalize with auto_close=False."""
    if evidence_out is not None:
        evidence_out.clear()
    res = ipd_lifecycle.finalize(
        target_repo,
        plan_path,
        actor,
        message,
        apply=True,
        auto_close=False,
        without_receipt="runner behavioral test",
        run_id=run_id,
    )
    if evidence_out is not None and isinstance(res.evidence, dict):
        evidence_out.update(res.evidence)
    return res.exit_code, res.message


def _retire_plan_in_lane(lane: Path, plan_id6: str, status: str) -> None:
    """Retire a plan inside a lane worktree through status_set so metadata log and file path stay synced."""
    import argparse
    import io

    ns = argparse.Namespace(
        dir=str(lane),
        no_commit=True,
        commit=False,
        yes=True,
        dry_run=False,
        actor="aw oc run model=test",
        message=f"retire {plan_id6} as {status}",
        evidence=None,
        policy_allow=None,
        policy_deny=None,
        by_human=False,
        run_id=None,
        no_auto_close=True,
        agent=False,
        as_agent=False,
        json=False,
        quiet=True,
        force=False,
    )
    buf = io.StringIO()
    rc = status_set.run_set_command(
        [status, plan_id6],
        scoped_type="ipd",
        repo_root=lane,
        args=ns,
        term=Term(stream=buf, color=False, unicode=False),
    )
    assert rc == 0, f"retire {plan_id6} -> {status} failed: {buf.getvalue()}"


def _passing_suite(cwd: Path) -> runner_shared.SuiteCheckResult:
    return runner_shared.SuiteCheckResult(
        passing=True,
        exit_code=0,
        summary="1 passed",
        reason="suite passed",
        cwd=str(cwd),
        timeout_seconds=10.0,
        elapsed_seconds=0.1,
    )


def _no_network(*_args: Any, **_kwargs: Any) -> Any:
    raise AssertionError("network call forbidden during deterministic auto-closeout")


class RunnerAutocloseTests(unittest.TestCase):
    """End-to-end behavioral tests for deterministic runner auto-closeout across all five landing paths."""

    def setUp(self) -> None:
        support.declare_execution_role(self)

    @pytest.mark.core
    def test_driver_finalize_appends_no_auto_close_flag(self) -> None:
        """E-01: driver_finalize passes --no-auto-close so in-lane finalize never double-closes."""
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            plan = _make_plan(repo, id6="fin001", set_id="setfin", slug="fin-plan")
            _commit_all(repo)

            captured_argv: list[str] = []

            def _fake_subprocess_run(cmd: list[str], **_kwargs: Any) -> Any:
                captured_argv.extend(cmd)
                payload = json.dumps(
                    {
                        "summary": "finalized",
                        "diagnostics": [],
                        "data": {"commit": "abc123", "evidence": {}},
                    }
                )
                return subprocess.CompletedProcess(
                    args=cmd, returncode=0, stdout=payload, stderr=""
                )

            with (
                mock.patch("subprocess.run", side_effect=_fake_subprocess_run),
                mock.patch.object(
                    runner_shared,
                    "compute_scope_reconciliation",
                    return_value=({}, {}, ()),
                ),
            ):
                rc, _msg = runner_shared.driver_finalize(
                    repo,
                    plan,
                    "fin001",
                    "aw oc run model=test",
                    "test finalize",
                    labels=runner_shared.OC_HOST_LABELS,
                    env_builder=lambda: {},
                    argv_builder=lambda tail: ["aw", *tail],
                )

            self.assertEqual(rc, 0)
            self.assertIn("--no-auto-close", captured_argv)
            self.assertIn("--apply", captured_argv)

    def test_execute_item_core_isolated_merge_closes_spec_and_preserves_lane_backlog_close(
        self,
    ) -> None:
        """E-01/E-02: isolated merge keeps in-lane wrote_in=='lane' close and auto-closes parent spec."""
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            _make_backlog(repo, id6="bkl001", status="graduated", slug="direct-bkl")
            _make_spec(repo, id6="spc001", status="approved", slug="mrg-spec")
            plan = _make_plan(
                repo,
                id6="pln001",
                set_id="setmrg",
                slug="mrg-plan",
                from_backlog="bkl001",
                from_spec="spc001",
                body=_conforming_plan_body(
                    spec_id6="spc001", req_ids=["R-01"], ac_ids=["AC-01"]
                ),
            )
            _commit_all(repo)

            run_id = "run-mrg-01"
            run_dir = _make_run_dir(repo, run_id)
            item: dict[str, Any] = {
                "id6": "pln001",
                "setid": "setmrg",
                "position": 1,
                "action": "execute",
                "status": "queued",
                "configured_file": str(plan.relative_to(repo)),
                "from_backlog": "bkl001",
                "from_spec": "spc001",
            }
            state: dict[str, Any] = {
                "repo": str(repo),
                "run_id": run_id,
                "queue": [item],
                "options": {
                    "isolate_worktree": True,
                    "self_finalize": True,
                    "validate": False,
                    "no_verify": True,
                    "output_mode": "quiet",
                },
            }

            turn_calls = 0

            def _spawn_executor(
                _prompt_path: Path,
                work_dir: Path | str | None,
                _tracker: Any,
                _plan_path: Path,
                attempt_no: int,
                _turn_session_id: str | None,
                _use_continue: bool,
            ) -> tuple[int, str | None, Path, list[str]]:
                nonlocal turn_calls
                turn_calls += 1
                assert work_dir is not None
                work_path = Path(work_dir)
                (work_path / "src.txt").write_text(
                    "implemented in lane\n", encoding="utf-8"
                )
                _git(work_path, "add", "src.txt")
                _git(work_path, "commit", "-qm", "feat: implement pln001")
                lane_head = _git(work_path, "rev-parse", "HEAD")
                sub_dir = (
                    work_path
                    / ".aw"
                    / "state"
                    / "lane-submissions"
                    / run_id
                    / "01-pln001"
                    / f"attempt-{attempt_no}"
                )
                (sub_dir / "outcomes").mkdir(parents=True, exist_ok=True)
                outcome_path = sub_dir / "outcomes" / "01-pln001.json"
                outcome_path.write_text(
                    json.dumps(
                        {
                            "disposition": "executed",
                            "starting_head": _git(repo, "rev-parse", "HEAD"),
                            "ending_head": lane_head,
                            "defect_report": {"state": "none-found", "findings": []},
                            "pushed": False,
                        }
                    ),
                    encoding="utf-8",
                )
                return 0, "sess-1", run_dir / "logs" / "turn.log", []

            def _forbidden_agent(*_a: Any, **_k: Any) -> Any:
                raise AssertionError("extra agent turn must never be invoked")

            passing_suite = _passing_suite(repo)

            with (
                mock.patch.object(socket, "create_connection", side_effect=_no_network),
                mock.patch.object(oc_runipd, "driver_begin", lambda *a, **k: (0, "ok")),
                mock.patch.object(
                    oc_runipd, "driver_finalize", side_effect=_in_process_finalize_stub
                ),
                mock.patch.object(
                    oc_runipd, "run_suite_check", lambda *_a, **_k: passing_suite
                ),
            ):
                runner_shared.execute_item_core(
                    run_dir,
                    state,
                    item,
                    recovery=False,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    spawn_executor=_spawn_executor,
                    spawn_verifier=_forbidden_agent,
                    raw_launcher=_forbidden_agent,
                    run_suite_check=lambda _p, _s: passing_suite,
                    process_backlog_close=oc_runipd.process_backlog_close,
                    driver_module=oc_runipd,
                )

            self.assertEqual(turn_calls, 1)
            self.assertEqual(item["status"], "executed")
            self.assertEqual(_meta_status(repo, "bkl001"), "done")
            self.assertEqual(_meta_status(repo, "spc001"), "implemented")

            # In-lane close record for bkl001 preserved wrote_in == "lane" untouched.
            bkl_close = item.get("backlog_close") or {}
            self.assertEqual(bkl_close.get("wrote_in"), "lane")
            self.assertTrue(bkl_close.get("closed"))

            # Spec closeout recorded evidence pointing at executed plan and automated actor.
            spec_close = item.get("spec_close") or {}
            self.assertTrue(spec_close.get("closed"))
            self.assertIn(
                ".aw/records/plans/executed/", str(spec_close.get("evidence"))
            )
            self.assertIn("pln001", str(spec_close.get("evidence")))
            spec_events = _meta_history(repo, "spc001")
            trans = [e for e in spec_events if e.get("op") == "transition"]
            self.assertEqual(
                [e.get("to") for e in trans[-2:]], ["implementing", "implemented"]
            )
            last_actor = trans[-1].get("actor")
            self.assertIsInstance(last_actor, dict)
            self.assertEqual(last_actor.get("tool"), autoclose.DEFAULT_AUTOCLOSE_ACTOR)
            self.assertEqual(last_actor.get("run_id"), run_id)

            # Events logged and main working tree stayed clean.
            ev_names = [e.get("event") for e in _read_events(run_dir)]
            self.assertIn("spec-implemented", ev_names)
            self.assertIn("backlog-item-closed", ev_names)
            self.assertEqual(_git(repo, "status", "--porcelain"), "")

    def test_process_autoclose_merges_graduated_to_backlog_preserving_existing_lane_close(
        self,
    ) -> None:
        """E-01: process_autoclose closes graduated_to backlog with commit SHA while preserving prior wrote_in=='lane' record."""
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            _make_backlog(repo, id6="bkl001", status="done", slug="already-lane")
            _make_backlog(
                repo,
                id6="bkl002",
                status="graduated",
                slug="grad-bkl",
                graduated_to="setmrg",
            )
            pln = _make_plan(
                repo,
                id6="pln001",
                set_id="setmrg",
                slug="mrg-plan",
                disposition="executed",
                from_backlog="bkl001",
            )
            _commit_all(repo)

            run_dir = _make_run_dir(repo, "run-merge-bkl")
            item: dict[str, Any] = {
                "id6": "pln001",
                "setid": "setmrg",
                "last_plan_path": str(pln),
                "from_backlog": "bkl001",
                "backlog_close": {
                    "item": "bkl001",
                    "closed": True,
                    "wrote_in": "lane",
                    "commit": None,
                    "reason": "closed in lane",
                },
            }
            state: dict[str, Any] = {
                "repo": str(repo),
                "run_id": "run-merge-bkl",
                "queue": [item],
            }

            with mock.patch.object(
                socket, "create_connection", side_effect=_no_network
            ):
                updated = runner_shared.process_autoclose(
                    run_dir, state, item, plan_path=pln, host_label="aw oc run"
                )

            self.assertTrue(updated)
            self.assertEqual(_meta_status(repo, "bkl002"), "done")
            bkl_closes = item.get("backlog_closes") or {}
            self.assertEqual(bkl_closes["bkl001"]["wrote_in"], "lane")
            self.assertTrue(bkl_closes["bkl001"]["closed"])
            self.assertTrue(bkl_closes["bkl002"]["closed"])
            self.assertTrue(item["backlog_close"]["closed"])
            bkl2_trans = [
                e for e in _meta_history(repo, "bkl002") if e.get("op") == "transition"
            ]
            self.assertIn("pln001", str(bkl2_trans[-1].get("message", "")))
            self.assertIn("commit ", str(bkl2_trans[-1].get("message", "")))

    def test_execute_item_core_non_isolated_closes_graduated_to_backlog_and_implementing_spec(
        self,
    ) -> None:
        """E-02: non-isolated execute_item_core advances implementing spec and closes graduated_to backlog."""
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            _make_backlog(
                repo,
                id6="bkl010",
                status="graduated",
                slug="noniso-bkl",
                graduated_to="setnon",
            )
            _make_spec(
                repo,
                id6="spc010",
                status="implementing",
                slug="noniso-spec",
                graduated_to="setnon",
            )
            plan = _make_plan(
                repo,
                id6="pln010",
                set_id="setnon",
                slug="noniso-plan",
                body=_conforming_plan_body(
                    spec_id6="spc010", req_ids=["R-01"], ac_ids=["AC-01"]
                ),
            )
            _commit_all(repo)

            run_id = "run-noniso-01"
            run_dir = _make_run_dir(repo, run_id)
            item: dict[str, Any] = {
                "id6": "pln010",
                "setid": "setnon",
                "position": 1,
                "action": "execute",
                "status": "queued",
                "configured_file": str(plan.relative_to(repo)),
            }
            state: dict[str, Any] = {
                "repo": str(repo),
                "run_id": run_id,
                "queue": [item],
                "options": {
                    "isolate_worktree": False,
                    "self_finalize": True,
                    "validate": False,
                    "no_verify": True,
                    "output_mode": "quiet",
                },
            }

            def _spawn_executor(
                _prompt_path: Path,
                _work_dir: Path | str | None,
                _tracker: Any,
                _plan_path: Path,
                _attempt_no: int,
                _turn_session_id: str | None,
                _use_continue: bool,
            ) -> tuple[int, str | None, Path, list[str]]:
                (repo / "src.txt").write_text("non-isolated change\n", encoding="utf-8")
                _git(repo, "add", "src.txt")
                _git(repo, "commit", "-qm", "feat: noniso change")
                outcome_path = run_dir / "outcomes" / "01-pln010.json"
                outcome_path.write_text(
                    json.dumps(
                        {
                            "disposition": "executed",
                            "defect_report": {"state": "none-found", "findings": []},
                            "pushed": False,
                        }
                    ),
                    encoding="utf-8",
                )
                return 0, "sess-noniso", run_dir / "logs" / "turn.log", []

            passing_suite = _passing_suite(repo)

            with (
                mock.patch.object(socket, "create_connection", side_effect=_no_network),
                mock.patch.object(oc_runipd, "driver_begin", lambda *a, **k: (0, "ok")),
                mock.patch.object(
                    oc_runipd, "driver_finalize", side_effect=_in_process_finalize_stub
                ),
                mock.patch.object(
                    oc_runipd, "run_suite_check", lambda *_a, **_k: passing_suite
                ),
            ):
                runner_shared.execute_item_core(
                    run_dir,
                    state,
                    item,
                    recovery=False,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    spawn_executor=_spawn_executor,
                    spawn_verifier=lambda *a, **k: (_ for _ in ()).throw(
                        AssertionError("verifier should not run")
                    ),
                    raw_launcher=lambda *a, **k: (_ for _ in ()).throw(
                        AssertionError("raw_launcher should not run")
                    ),
                    run_suite_check=lambda _p, _s: passing_suite,
                    process_backlog_close=oc_runipd.process_backlog_close,
                    driver_module=oc_runipd,
                )

            self.assertEqual(item["status"], "executed")
            self.assertEqual(_meta_status(repo, "spc010"), "implemented")
            self.assertEqual(_meta_status(repo, "bkl010"), "done")
            self.assertTrue((item.get("spec_close") or {}).get("closed"))
            self.assertTrue((item.get("backlog_close") or {}).get("closed"))
            self.assertIn("pln010", str(item["spec_close"]["evidence"]))
            self.assertEqual(_git(repo, "status", "--porcelain"), "")

    def test_execute_item_core_refuses_when_sibling_pending_or_spec_has_deferred_ids(
        self,
    ) -> None:
        """E-05: runner leaves parent backlog and spec open when a sibling is pending or [Deferred] IDs remain."""
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            _make_backlog(repo, id6="bkl020", status="graduated", slug="pend-bkl")
            _make_spec(repo, id6="spc020", status="approved", slug="pend-spec")
            _make_spec(
                repo,
                id6="spc021",
                status="implementing",
                slug="deferred-spec",
                deferred_id=True,
            )
            plan1 = _make_plan(
                repo,
                id6="pln021",
                set_id="setpen",
                order=1,
                slug="plan-one",
                from_backlog="bkl020",
                from_spec="spc020, spc021",
                body=_conforming_plan_body(
                    spec_id6="spc020", req_ids=["R-01"], ac_ids=["AC-01"]
                ),
            )
            _make_plan(
                repo,
                id6="pln022",
                set_id="setpen",
                order=2,
                slug="plan-two",
                from_backlog="bkl020",
                from_spec="spc020",
            )
            _commit_all(repo)

            run_id = "run-pend-01"
            run_dir = _make_run_dir(repo, run_id)
            item: dict[str, Any] = {
                "id6": "pln021",
                "setid": "setpen",
                "position": 1,
                "action": "execute",
                "status": "queued",
                "configured_file": str(plan1.relative_to(repo)),
                "from_backlog": "bkl020",
                "from_spec": "spc020, spc021",
            }
            state: dict[str, Any] = {
                "repo": str(repo),
                "run_id": run_id,
                "queue": [item],
                "options": {
                    "isolate_worktree": False,
                    "self_finalize": True,
                    "validate": False,
                    "no_verify": True,
                    "output_mode": "quiet",
                },
            }

            def _spawn_executor(*_a: Any) -> tuple[int, str | None, Path, list[str]]:
                (repo / "src.txt").write_text("part 1\n", encoding="utf-8")
                _git(repo, "add", "src.txt")
                _git(repo, "commit", "-qm", "feat: part 1")
                (run_dir / "outcomes" / "01-pln021.json").write_text(
                    json.dumps(
                        {
                            "disposition": "executed",
                            "defect_report": {"state": "none-found", "findings": []},
                            "pushed": False,
                        }
                    ),
                    encoding="utf-8",
                )
                return 0, "sess-p", run_dir / "logs" / "turn.log", []

            passing_suite = _passing_suite(repo)

            with (
                mock.patch.object(socket, "create_connection", side_effect=_no_network),
                mock.patch.object(oc_runipd, "driver_begin", lambda *a, **k: (0, "ok")),
                mock.patch.object(
                    oc_runipd, "driver_finalize", side_effect=_in_process_finalize_stub
                ),
                mock.patch.object(
                    oc_runipd, "run_suite_check", lambda *_a, **_k: passing_suite
                ),
            ):
                runner_shared.execute_item_core(
                    run_dir,
                    state,
                    item,
                    recovery=False,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    spawn_executor=_spawn_executor,
                    spawn_verifier=lambda *a, **k: (0, None, Path("."), []),
                    raw_launcher=lambda *a, **k: None,
                    run_suite_check=lambda _p, _s: passing_suite,
                    process_backlog_close=oc_runipd.process_backlog_close,
                    driver_module=oc_runipd,
                )

            self.assertEqual(_meta_status(repo, "bkl020"), "graduated")
            self.assertEqual(_meta_status(repo, "spc020"), "approved")
            self.assertEqual(_meta_status(repo, "spc021"), "implementing")
            self.assertFalse((item.get("backlog_close") or {}).get("closed"))
            self.assertFalse((item.get("spec_close") or {}).get("closed"))

            events = _read_events(run_dir)
            spec_open = {
                e["spec_id6"]: e["reason"]
                for e in events
                if e.get("event") == "spec-left-open"
            }
            self.assertIn("spc020", spec_open)
            self.assertIn("pln022", spec_open["spc020"])
            self.assertIn("spc021", spec_open)
            self.assertIn("Deferred", spec_open["spc021"])

    def test_execute_item_core_mixed_carrier_backlog_cascades_spec_then_backlog(
        self,
    ) -> None:
        """E-05: mixed-carrier backlog (spec + plan) closes spec first, then cascades backlog to done."""
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            _make_backlog(
                repo,
                id6="bkl030",
                status="graduated",
                slug="mixed-bkl",
                blocks_release="rel001",
            )
            _make_spec(
                repo,
                id6="spc030",
                status="approved",
                slug="mixed-spec",
                from_backlog="bkl030",
            )
            plan = _make_plan(
                repo,
                id6="pln030",
                set_id="setmix",
                slug="mixed-plan",
                from_backlog="bkl030",
                from_spec="spc030",
                blocks_release="rel001",
                body=_conforming_plan_body(
                    spec_id6="spc030", req_ids=["R-01"], ac_ids=["AC-01"]
                ),
            )
            _commit_all(repo)

            run_id = "run-mix-01"
            run_dir = _make_run_dir(repo, run_id)
            item: dict[str, Any] = {
                "id6": "pln030",
                "setid": "setmix",
                "position": 1,
                "action": "execute",
                "status": "queued",
                "configured_file": str(plan.relative_to(repo)),
                "from_backlog": "bkl030",
                "from_spec": "spc030",
            }
            state: dict[str, Any] = {
                "repo": str(repo),
                "run_id": run_id,
                "queue": [item],
                "options": {
                    "isolate_worktree": True,
                    "self_finalize": True,
                    "validate": False,
                    "no_verify": True,
                    "output_mode": "quiet",
                },
            }

            def _spawn_executor(
                _prompt_path: Path,
                work_dir: Path | str | None,
                _tracker: Any,
                _plan_path: Path,
                attempt_no: int,
                _turn_session_id: str | None,
                _use_continue: bool,
            ) -> tuple[int, str | None, Path, list[str]]:
                assert work_dir is not None
                work_path = Path(work_dir)
                (work_path / "src.txt").write_text("mixed done\n", encoding="utf-8")
                _git(work_path, "add", "src.txt")
                _git(work_path, "commit", "-qm", "feat: mixed change")
                sub_dir = (
                    work_path
                    / ".aw"
                    / "state"
                    / "lane-submissions"
                    / run_id
                    / "01-pln030"
                    / f"attempt-{attempt_no}"
                )
                (sub_dir / "outcomes").mkdir(parents=True, exist_ok=True)
                (sub_dir / "outcomes" / "01-pln030.json").write_text(
                    json.dumps(
                        {
                            "disposition": "executed",
                            "starting_head": _git(repo, "rev-parse", "HEAD"),
                            "ending_head": _git(work_path, "rev-parse", "HEAD"),
                            "defect_report": {"state": "none-found", "findings": []},
                            "pushed": False,
                        }
                    ),
                    encoding="utf-8",
                )
                return 0, "sess-mix", run_dir / "logs" / "turn.log", []

            passing_suite = _passing_suite(repo)

            with (
                mock.patch.object(socket, "create_connection", side_effect=_no_network),
                mock.patch.object(oc_runipd, "driver_begin", lambda *a, **k: (0, "ok")),
                mock.patch.object(
                    oc_runipd, "driver_finalize", side_effect=_in_process_finalize_stub
                ),
                mock.patch.object(
                    oc_runipd, "run_suite_check", lambda *_a, **_k: passing_suite
                ),
            ):
                runner_shared.execute_item_core(
                    run_dir,
                    state,
                    item,
                    recovery=False,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    spawn_executor=_spawn_executor,
                    spawn_verifier=lambda *a, **k: (_ for _ in ()).throw(
                        AssertionError("no verifier turn")
                    ),
                    raw_launcher=lambda *a, **k: (_ for _ in ()).throw(
                        AssertionError("no raw launcher")
                    ),
                    run_suite_check=lambda _p, _s: passing_suite,
                    process_backlog_close=oc_runipd.process_backlog_close,
                    driver_module=oc_runipd,
                )

            self.assertEqual(_meta_status(repo, "spc030"), "implemented")
            self.assertEqual(_meta_status(repo, "bkl030"), "done")
            self.assertTrue((item.get("spec_close") or {}).get("closed"))
            self.assertTrue((item.get("backlog_close") or {}).get("closed"))
            self.assertEqual(_git(repo, "status", "--porcelain"), "")

    def test_dispatch_orchestrator_item_closes_spec_and_backlog_with_orchestrator_evidence(
        self,
    ) -> None:
        """E-01/E-02: dispatch_orchestrator_item passes auto_close=False and closes spec + backlog via orchestrator."""
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            _make_backlog(
                repo,
                id6="bkl040",
                status="graduated",
                slug="orc-bkl",
                graduated_to="setorc",
            )
            _make_spec(
                repo,
                id6="spc040",
                status="approved",
                slug="orc-spec",
                from_backlog="bkl040",
                graduated_to="setorc",
            )
            _make_plan(
                repo,
                id6="pln041",
                set_id="setorc",
                order=1,
                slug="child-one",
                disposition="executed",
                body=_conforming_plan_body(
                    spec_id6="spc040", req_ids=["R-01"], ac_ids=["AC-01"]
                ),
            )
            orch_body = (
                "## Goal\n\nCoordinate Set setorc.\n\n"
                "## Detailed Implementation Checklist (TODO)\n\n"
                "- [ ] E-01 CONFIRM pln041 REACHED executed\n"
                "  - Depends on: none\n"
                "  - Expected outcome: child executed.\n"
                "  - Execution state: pending\n\n"
                "## Child IPDs, sequence, and dependencies\n\n"
                "| Order | Id | File | What it does | Depends on |\n"
                "|---|---|---|---|---|\n"
                "| 01 | `pln041` | `20261210-setorc-01-pln041-child-one.ipd.md` | Work | none |\n\n"
                "## Completion criteria (the whole Set is done only when)\n\n"
                "- Child `pln041` reaches `executed`. Owner: `pln041`.\n\n"
                "## Cross-IPD validation\n\n"
                "- Child `pln041` validates the change. Owner: `pln041`.\n\n"
                "## Deferred / out of scope (with reason)\n\n"
                "- None.\n\n"
                "## Scope check\n\n"
                "- Over-scope: none.\n- Under-scope: none.\n\n"
                "## Required tests / validation\n\n"
                "- Run pytest on `pln041`. Owner: `pln041`.\n\n"
                "## Open questions\n\n"
                "- None.\n\n"
                "## Validation and cross-check (verify before reporting the Set complete)\n\n"
                "- [ ] V-01 validates E-01\n"
                "  - Required evidence: show pln041.\n"
                "  - Observed evidence:\n"
                "  - Result: pending\n\n"
                "## Approval and execution gate\n\n"
                "- Size assessment: standard\n"
                "- Cohesion rationale: not required\n"
            )
            orch = _make_plan(
                repo,
                id6="orc040",
                set_id="setorc",
                order=0,
                slug="orch",
                plan_role="orchestrator",
                from_spec="spc040",
                body=orch_body,
            )
            _commit_all(repo)

            run_id = "run-orc-01"
            run_dir = _make_run_dir(repo, run_id)
            item: dict[str, Any] = {
                "id6": "orc040",
                "setid": "setorc",
                "position": 2,
                "action": "orchestrate",
                "status": "queued",
                "configured_file": str(orch.relative_to(repo)),
                # Deliberately NO from_backlog on the orchestrator item!
            }
            state: dict[str, Any] = {
                "repo": str(repo),
                "run_id": run_id,
                "driver": {"id": "oc_runipd"},
                "queue": [
                    {"id6": "pln041", "setid": "setorc", "status": "executed"},
                    item,
                ],
                "options": {},
            }

            observed_auto_close: list[bool] = []
            real_retire = ipd_lifecycle.retire_orchestrator

            def _spy_retire(*args: Any, **kwargs: Any) -> Any:
                observed_auto_close.append(bool(kwargs.get("auto_close", True)))
                return real_retire(*args, **kwargs)

            clean_readiness = SimpleNamespace(findings=())

            with (
                mock.patch.object(socket, "create_connection", side_effect=_no_network),
                mock.patch.object(
                    orchestrator_readiness,
                    "review_readiness",
                    return_value=clean_readiness,
                ),
                mock.patch.object(
                    ipd_lifecycle, "retire_orchestrator", side_effect=_spy_retire
                ),
            ):
                decision = runner_shared.dispatch_orchestrator_item(
                    repo,
                    run_dir,
                    state,
                    item,
                    actor="aw oc run model=test",
                    terminal_states={"executed", "failed"},
                    success_states={"executed"},
                    host="oc",
                )

            self.assertEqual(decision.outcome, runner_shared.ORCH_DISPATCH_RETIRE)
            self.assertEqual(observed_auto_close, [False])
            self.assertEqual(item["status"], "executed")
            self.assertEqual(_meta_status(repo, "orc040"), "executed")
            self.assertEqual(_meta_status(repo, "spc040"), "implemented")
            self.assertEqual(_meta_status(repo, "bkl040"), "done")

            spec_close = item.get("spec_close") or {}
            self.assertTrue(spec_close.get("closed"))
            self.assertIn("orc040", str(spec_close.get("evidence")))
            self.assertTrue((item.get("backlog_close") or {}).get("closed"))

            ev_names = [e.get("event") for e in _read_events(run_dir)]
            self.assertIn("orchestrator-finalized", ev_names)
            self.assertIn("spec-implemented", ev_names)
            self.assertIn("backlog-item-closed", ev_names)
            self.assertEqual(_git(repo, "status", "--porcelain"), "")

    def test_integrate_retired_lane_closes_replaced_carrier_and_refuses_unreplaced(
        self,
    ) -> None:
        """E-02/E-05: integrate_retired_lane closes when replaced via supersedes and refuses unreplaced not-executed."""
        with tempfile.TemporaryDirectory() as td:
            # --- Case A: replaced carrier closes spec and backlog ---
            repo_a = _init_repo(Path(td), name="repo_a")
            _make_backlog(repo_a, id6="bkl050", status="graduated", slug="ret-bkl")
            _make_spec(repo_a, id6="spc050", status="implementing", slug="ret-spec")
            pln_old = _make_plan(
                repo_a,
                id6="pln051",
                set_id="setret",
                order=1,
                slug="old-plan",
                from_backlog="bkl050",
                from_spec="spc050",
            )
            _make_plan(
                repo_a,
                id6="pln052",
                set_id="setret",
                order=2,
                slug="new-plan",
                disposition="executed",
                from_backlog="bkl050",
                from_spec="spc050",
                supersedes="pln051",
                body=_conforming_plan_body(
                    spec_id6="spc050", req_ids=["R-01"], ac_ids=["AC-01"]
                ),
            )
            base_a = _commit_all(repo_a)

            lane_a = Path(td) / "lane_a"
            _git(repo_a, "worktree", "add", "-b", "aw/lane/pln051", str(lane_a), base_a)
            rel_old = pln_old.relative_to(repo_a)
            _retire_plan_in_lane(lane_a, "pln051", "superseded")
            _git(lane_a, "add", "-A")
            _git(lane_a, "commit", "-qm", "retire pln051 superseded")

            run_dir_a = _make_run_dir(repo_a, "run-ret-a")
            item_a: dict[str, Any] = {
                "id6": "pln051",
                "setid": "setret",
                "position": 1,
                "status": "running",
                "configured_file": str(rel_old),
                "from_backlog": "bkl050",
                "from_spec": "spc050",
            }
            attempt_a: dict[str, Any] = {"attempt": 1}
            state_a: dict[str, Any] = {
                "repo": str(repo_a),
                "run_id": "run-ret-a",
                "queue": [item_a],
                "options": {},
            }
            wt_a = worktree_lease.WorktreeHandle(
                lane_id="pln051",
                path=lane_a,
                branch="aw/lane/pln051",
                base_commit=base_a,
            )
            passing_suite = SimpleNamespace(passing=True, reason="ok")

            with mock.patch.object(
                socket, "create_connection", side_effect=_no_network
            ):
                disp_a = runner_shared.integrate_retired_lane(
                    repo=repo_a,
                    run_dir=run_dir_a,
                    state=state_a,
                    item=item_a,
                    attempt=attempt_a,
                    wt_handle=wt_a,
                    work_dir=lane_a,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    save_state=runner_shared.save_state,
                    append_jsonl=runner_shared.append_jsonl,
                    integrate_lane_branch=runner_shared.integrate_lane_branch,
                    make_validation_runner=runner_shared.make_integration_validation_runner,
                    run_suite_check=lambda _p, _s: passing_suite,
                    process_backlog_close=lambda *a, **k: None,
                    git_head=lambda p: _git(p, "rev-parse", "HEAD"),
                    git_status=lambda p: _git(p, "status", "--porcelain"),
                )

            self.assertEqual(disp_a, runner_shared.RETIRED_STATUS)
            self.assertEqual(_meta_status(repo_a, "spc050"), "implemented")
            self.assertEqual(_meta_status(repo_a, "bkl050"), "done")
            self.assertTrue((item_a.get("spec_close") or {}).get("closed"))
            self.assertTrue((item_a.get("backlog_close") or {}).get("closed"))

            # --- Case B: unreplaced not-executed carrier refuses fail-closed ---
            repo_b = _init_repo(Path(td), name="repo_b")
            _make_backlog(repo_b, id6="bkl051", status="graduated", slug="unrep-bkl")
            _make_spec(repo_b, id6="spc051", status="implementing", slug="unrep-spec")
            pln_ne = _make_plan(
                repo_b,
                id6="pln053",
                set_id="setunr",
                order=1,
                slug="dropped-plan",
                from_backlog="bkl051",
                from_spec="spc051",
            )
            _make_plan(
                repo_b,
                id6="pln054",
                set_id="setunr",
                order=2,
                slug="other-plan",
                disposition="executed",
                from_backlog="bkl051",
                from_spec="spc051",
                body=_conforming_plan_body(
                    spec_id6="spc051", req_ids=["R-01"], ac_ids=["AC-01"]
                ),
            )
            base_b = _commit_all(repo_b)

            lane_b = Path(td) / "lane_b"
            _git(repo_b, "worktree", "add", "-b", "aw/lane/pln053", str(lane_b), base_b)
            rel_ne = pln_ne.relative_to(repo_b)
            _retire_plan_in_lane(lane_b, "pln053", "not-executed")
            _git(lane_b, "add", "-A")
            _git(lane_b, "commit", "-qm", "retire pln053 not-executed")

            run_dir_b = _make_run_dir(repo_b, "run-ret-b")
            item_b: dict[str, Any] = {
                "id6": "pln053",
                "setid": "setunr",
                "position": 1,
                "status": "running",
                "configured_file": str(rel_ne),
                "from_backlog": "bkl051",
                "from_spec": "spc051",
            }
            attempt_b: dict[str, Any] = {"attempt": 1}
            state_b: dict[str, Any] = {
                "repo": str(repo_b),
                "run_id": "run-ret-b",
                "queue": [item_b],
                "options": {},
            }
            wt_b = worktree_lease.WorktreeHandle(
                lane_id="pln053",
                path=lane_b,
                branch="aw/lane/pln053",
                base_commit=base_b,
            )

            with mock.patch.object(
                socket, "create_connection", side_effect=_no_network
            ):
                disp_b = runner_shared.integrate_retired_lane(
                    repo=repo_b,
                    run_dir=run_dir_b,
                    state=state_b,
                    item=item_b,
                    attempt=attempt_b,
                    wt_handle=wt_b,
                    work_dir=lane_b,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    save_state=runner_shared.save_state,
                    append_jsonl=runner_shared.append_jsonl,
                    integrate_lane_branch=runner_shared.integrate_lane_branch,
                    make_validation_runner=runner_shared.make_integration_validation_runner,
                    run_suite_check=lambda _p, _s: passing_suite,
                    process_backlog_close=lambda *a, **k: None,
                    git_head=lambda p: _git(p, "rev-parse", "HEAD"),
                    git_status=lambda p: _git(p, "status", "--porcelain"),
                )

            self.assertEqual(disp_b, runner_shared.RETIRED_STATUS)
            self.assertEqual(_meta_status(repo_b, "spc051"), "implementing")
            self.assertEqual(_meta_status(repo_b, "bkl051"), "graduated")
            self.assertFalse((item_b.get("spec_close") or {}).get("closed"))
            self.assertFalse((item_b.get("backlog_close") or {}).get("closed"))
            ev_b = [e.get("event") for e in _read_events(run_dir_b)]
            self.assertIn("spec-left-open", ev_b)
            self.assertIn("backlog-item-left-open", ev_b)

    def test_finish_reintegrated_item_closes_split_replaced_and_refuses_unreplaced(
        self,
    ) -> None:
        """E-02/E-05: finish_reintegrated_item closes replaced carrier (split_from) and refuses unreplaced."""
        with tempfile.TemporaryDirectory() as td:
            # --- Case A: replaced via split_from ---
            repo_a = _init_repo(Path(td), name="reint_a")
            _make_backlog(repo_a, id6="bkl060", status="graduated", slug="reint-bkl")
            _make_spec(repo_a, id6="spc060", status="approved", slug="reint-spec")
            pln_ne = _make_plan(
                repo_a,
                id6="pln061",
                set_id="setri",
                order=1,
                slug="split-orig",
                disposition="not-executed",
                from_backlog="bkl060",
                from_spec="spc060",
            )
            _make_plan(
                repo_a,
                id6="pln062",
                set_id="setri",
                order=2,
                slug="split-child",
                disposition="executed",
                from_backlog="bkl060",
                from_spec="spc060",
                split_from="pln061",
                body=_conforming_plan_body(
                    spec_id6="spc060", req_ids=["R-01"], ac_ids=["AC-01"]
                ),
            )
            _commit_all(repo_a)

            run_dir_a = _make_run_dir(repo_a, "run-ri-a")
            item_a: dict[str, Any] = {
                "id6": "pln061",
                "setid": "setri",
                "status": "running",
                "configured_file": str(pln_ne.relative_to(repo_a)),
                "from_backlog": "bkl060",
                "from_spec": "spc060",
                "attempts": [{"attempt": 1}],
            }
            state_a: dict[str, Any] = {
                "repo": str(repo_a),
                "run_id": "run-ri-a",
                "driver": {"id": "agy_runipd"},
                "queue": [item_a],
            }
            outcome_a = SimpleNamespace(
                retired=True, reason="reintegrated", suite=SimpleNamespace(reason="ok")
            )
            save_calls: list[int] = []

            with mock.patch.object(
                socket, "create_connection", side_effect=_no_network
            ):
                runner_shared.finish_reintegrated_item(
                    repo=repo_a,
                    run_dir=run_dir_a,
                    state=state_a,
                    item=item_a,
                    outcome=outcome_a,  # type: ignore[arg-type]
                    save_state=lambda rd, st: (
                        save_calls.append(1),
                        runner_shared.save_state(rd, st),
                    ),
                    append_jsonl=runner_shared.append_jsonl,
                    process_backlog_close=None,
                )

            self.assertEqual(item_a["status"], runner_shared.RETIRED_STATUS)
            self.assertEqual(_meta_status(repo_a, "spc060"), "implemented")
            self.assertEqual(_meta_status(repo_a, "bkl060"), "done")
            self.assertTrue((item_a.get("spec_close") or {}).get("closed"))
            self.assertTrue((item_a.get("backlog_close") or {}).get("closed"))
            self.assertGreaterEqual(len(save_calls), 2)

            # --- Case B: unreplaced not-executed stays open ---
            repo_b = _init_repo(Path(td), name="reint_b")
            _make_backlog(repo_b, id6="bkl061", status="graduated", slug="reint-unrep")
            _make_spec(repo_b, id6="spc061", status="approved", slug="reint-unrep-spec")
            pln_drop = _make_plan(
                repo_b,
                id6="pln063",
                set_id="setru",
                order=1,
                slug="dropped",
                disposition="not-executed",
                from_backlog="bkl061",
                from_spec="spc061",
            )
            _commit_all(repo_b)

            run_dir_b = _make_run_dir(repo_b, "run-ri-b")
            item_b: dict[str, Any] = {
                "id6": "pln063",
                "setid": "setru",
                "status": "running",
                "configured_file": str(pln_drop.relative_to(repo_b)),
                "from_backlog": "bkl061",
                "from_spec": "spc061",
                "attempts": [{"attempt": 1}],
            }
            state_b: dict[str, Any] = {
                "repo": str(repo_b),
                "run_id": "run-ri-b",
                "queue": [item_b],
            }
            with mock.patch.object(
                socket, "create_connection", side_effect=_no_network
            ):
                runner_shared.finish_reintegrated_item(
                    repo=repo_b,
                    run_dir=run_dir_b,
                    state=state_b,
                    item=item_b,
                    outcome=outcome_a,  # type: ignore[arg-type]
                    save_state=runner_shared.save_state,
                    append_jsonl=runner_shared.append_jsonl,
                    process_backlog_close=None,
                )

            self.assertEqual(_meta_status(repo_b, "spc061"), "approved")
            self.assertEqual(_meta_status(repo_b, "bkl061"), "graduated")
            self.assertFalse((item_b.get("spec_close") or {}).get("closed"))
            self.assertFalse((item_b.get("backlog_close") or {}).get("closed"))

    def test_retry_deferred_integrations_closes_parent_spec_and_backlog(self) -> None:
        """E-02/E-05: retry_deferred_integrations lands deferred lane and auto-closes spec + backlog."""
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            _make_backlog(
                repo,
                id6="bkl070",
                status="graduated",
                slug="def-bkl",
                graduated_to="setdef",
            )
            _make_spec(repo, id6="spc070", status="approved", slug="def-spec")
            plan = _make_plan(
                repo,
                id6="pln070",
                set_id="setdef",
                order=1,
                slug="def-plan",
                from_spec="spc070",
                body=_conforming_plan_body(
                    spec_id6="spc070", req_ids=["R-01"], ac_ids=["AC-01"]
                ),
            )
            base_sha = _commit_all(repo)

            lane_dir = Path(td) / "lane_def"
            branch_name = "aw/lane/pln070"
            _git(repo, "worktree", "add", "-b", branch_name, str(lane_dir), base_sha)
            (lane_dir / "src.txt").write_text("deferred change\n", encoding="utf-8")
            _git(lane_dir, "add", "src.txt")
            _git(lane_dir, "commit", "-qm", "feat: deferred change")
            res_fin = ipd_lifecycle.finalize(
                lane_dir,
                lane_dir / plan.relative_to(repo),
                "aw oc run model=test",
                "finalize in deferred lane",
                apply=True,
                auto_close=False,
                without_receipt="deferred integration test",
            )
            self.assertEqual(res_fin.exit_code, 0, res_fin.message)

            run_dir = _make_run_dir(repo, "run-def-01")
            item: dict[str, Any] = {
                "id6": "pln070",
                "setid": "setdef",
                "position": 1,
                "action": "execute",
                "status": runner_shared.INTEGRATION_DEFERRED_STATUS,
                "configured_file": str(plan.relative_to(repo)),
                "from_spec": "spc070",
                "preserved_branch": branch_name,
                "preserved_worktree": str(lane_dir),
                "preserved_lane_id": "pln070",
                "preserved_base": base_sha,
                "integration_attempts": 1,
                "attempts": [{"attempt": 1}],
            }
            state: dict[str, Any] = {
                "repo": str(repo),
                "run_id": "run-def-01",
                "driver": {"id": "oc_runipd"},
                "queue": [item],
                "options": {"unattended": True},
            }

            def _integrate_branch(
                r: Path, handle: Any, _id6: str, _val: Any
            ) -> tuple[bool, str, str]:
                _git(r, "merge", "--ff-only", handle.branch)
                return True, "fast-forward", ""

            with mock.patch.object(
                socket, "create_connection", side_effect=_no_network
            ):
                runner_shared.retry_deferred_integrations(
                    run_dir,
                    state,
                    integrate_lane_branch=_integrate_branch,
                    integrate_review_lane_branch=lambda *_a, **_k: (
                        False,
                        "unused",
                        "",
                    ),
                    make_validation_runner=lambda *_a, **_k: (lambda *_x: True),
                    run_suite_check=lambda *_a, **_k: SimpleNamespace(
                        passing=True, reason="ok"
                    ),
                    process_backlog_close=lambda *_a, **_k: None,
                    save_state=runner_shared.save_state,
                )

            self.assertEqual(item["status"], "executed")
            self.assertEqual(_meta_status(repo, "spc070"), "implemented")
            self.assertEqual(_meta_status(repo, "bkl070"), "done")
            self.assertTrue((item.get("spec_close") or {}).get("closed"))
            self.assertTrue((item.get("backlog_close") or {}).get("closed"))
            self.assertEqual(_git(repo, "status", "--porcelain"), "")

    def test_process_autoclose_companion_records_commits_only_touched_paths_in_companion_repo(
        self,
    ) -> None:
        """E-01: external versioned companion records use commit_mode='defer' and commit only touched paths in companion repo."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            target_repo, comp_repo, env = _provision_companion_repos(root)
            with _patched_env(env):
                target_head_before = _git(target_repo, "rev-parse", "HEAD")

                # Seed records through target_repo's companion ProjectContext.
                _make_backlog(
                    target_repo,
                    id6="bkl080",
                    status="graduated",
                    slug="comp-bkl",
                    graduated_to="setcmp",
                )
                pln = _make_plan(
                    target_repo,
                    id6="pln080",
                    set_id="setcmp",
                    order=1,
                    slug="comp-plan",
                    disposition="executed",
                )
                _commit_all(comp_repo, "seed companion records")
                # Leave an unrelated untracked file in companion_repo to prove path-scoped commit.
                unrelated = comp_repo / "unrelated-peer.txt"
                unrelated.write_text("peer work\n", encoding="utf-8")

                run_dir = _make_run_dir(target_repo, "run-comp-01")
                item: dict[str, Any] = {
                    "id6": "pln080",
                    "setid": "setcmp",
                    "last_plan_path": str(pln),
                }
                state: dict[str, Any] = {
                    "repo": str(target_repo),
                    "run_id": "run-comp-01",
                    "queue": [item],
                }

                with mock.patch.object(
                    socket, "create_connection", side_effect=_no_network
                ):
                    updated = runner_shared.process_autoclose(
                        run_dir,
                        state,
                        item,
                        plan_path=pln,
                        host_label="aw oc run",
                    )

                self.assertTrue(updated)
                # Target repo HEAD must be completely untouched.
                self.assertEqual(
                    _git(target_repo, "rev-parse", "HEAD"), target_head_before
                )
                self.assertEqual(_meta_status(target_repo, "bkl080"), "done")
                self.assertTrue((item.get("backlog_close") or {}).get("closed"))
                self.assertEqual(item["backlog_close"]["wrote_in"], "coordinator")
                self.assertTrue(item["backlog_close"].get("commit"))

                # Companion repo committed only touched paths; unrelated peer file remains untracked.
                comp_status = _git(comp_repo, "status", "--porcelain")
                self.assertEqual(comp_status, "?? unrelated-peer.txt")
                committed_files = _git(
                    comp_repo, "show", "--name-only", "--pretty=format:", "HEAD"
                ).splitlines()
                self.assertNotIn("unrelated-peer.txt", committed_files)
                self.assertTrue(any("bkl080" in p for p in committed_files))

    def test_process_autoclose_companion_spec_closes_and_commits_only_touched_paths_in_companion_repo(
        self,
    ) -> None:
        """56bik-muh48 E-04: companion spec closes approved->implementing->implemented with companion-only commit."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            target_repo, comp_repo, env = _provision_companion_repos(root)
            with _patched_env(env):
                target_head_before = _git(target_repo, "rev-parse", "HEAD")

                spc = _make_spec(
                    target_repo,
                    id6="spc081",
                    status="approved",
                    slug="comp-spec",
                )
                pln = _make_plan(
                    target_repo,
                    id6="pln081",
                    set_id="setcsp",
                    order=1,
                    slug="comp-spec-plan",
                    disposition="executed",
                    from_spec="spc081",
                    body=_conforming_plan_body(
                        spec_id6="spc081", req_ids=["R-01"], ac_ids=["AC-01"]
                    ),
                )
                _commit_all(comp_repo, "seed companion spec records")
                unrelated = comp_repo / "unrelated-peer.txt"
                unrelated.write_text("peer work\n", encoding="utf-8")

                run_dir = _make_run_dir(target_repo, "run-comp-spec-01")
                item: dict[str, Any] = {
                    "id6": "pln081",
                    "setid": "setcsp",
                    "last_plan_path": str(pln),
                }
                state: dict[str, Any] = {
                    "repo": str(target_repo),
                    "run_id": "run-comp-spec-01",
                    "queue": [item],
                }

                with mock.patch.object(
                    socket, "create_connection", side_effect=_no_network
                ):
                    updated = runner_shared.process_autoclose(
                        run_dir,
                        state,
                        item,
                        plan_path=pln,
                        host_label="aw oc run",
                    )

                self.assertTrue(updated)
                self.assertEqual(_meta_status(target_repo, "spc081"), "implemented")
                relocated = comp_repo / "records" / "specs" / "implemented" / spc.name
                self.assertTrue(relocated.is_file())
                self.assertFalse(spc.exists())

                spec_close = item.get("spec_close") or {}
                self.assertTrue(spec_close.get("closed"))
                self.assertEqual(spec_close.get("wrote_in"), "coordinator")
                self.assertTrue(spec_close.get("commit"))

                ev_names = [e.get("event") for e in _read_events(run_dir)]
                self.assertIn("spec-implemented", ev_names)

                self.assertEqual(
                    _git(target_repo, "rev-parse", "HEAD"), target_head_before
                )
                comp_status = _git(comp_repo, "status", "--porcelain")
                self.assertEqual(comp_status, "?? unrelated-peer.txt")
                committed_files = _git(
                    comp_repo, "show", "--name-only", "--pretty=format:", "HEAD"
                ).splitlines()
                self.assertTrue(committed_files)
                self.assertNotIn("unrelated-peer.txt", committed_files)
                self.assertTrue(
                    any(
                        "spc081" in p and p.endswith(".spec.md")
                        for p in committed_files
                    )
                )
                self.assertTrue(
                    any(
                        p.endswith("records/meta/spc081.jsonl") for p in committed_files
                    )
                )
                self.assertTrue(
                    all("spc081" in p for p in committed_files),
                    f"Unexpected paths committed in companion repo: {committed_files}",
                )

    def test_process_autoclose_companion_spec_stays_open_when_linked_plan_is_pending(
        self,
    ) -> None:
        """56bik-muh48 E-04: companion spec stays open with zero commits when linked plan is pending."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            target_repo, comp_repo, env = _provision_companion_repos(root)
            with _patched_env(env):
                spc = _make_spec(
                    target_repo,
                    id6="spc082",
                    status="approved",
                    slug="comp-spec-pending",
                )
                pln = _make_plan(
                    target_repo,
                    id6="pln082",
                    set_id="setcsp2",
                    order=1,
                    slug="comp-spec-pending-plan",
                    disposition="pending",
                    status="approved",
                    from_spec="spc082",
                    body=_conforming_plan_body(
                        spec_id6="spc082", req_ids=["R-01"], ac_ids=["AC-01"]
                    ),
                )
                comp_head_before = _commit_all(
                    comp_repo, "seed companion pending spec records"
                )
                target_head_before = _git(target_repo, "rev-parse", "HEAD")

                run_dir = _make_run_dir(target_repo, "run-comp-spec-02")
                item: dict[str, Any] = {
                    "id6": "pln082",
                    "setid": "setcsp2",
                    "last_plan_path": str(pln),
                }
                state: dict[str, Any] = {
                    "repo": str(target_repo),
                    "run_id": "run-comp-spec-02",
                    "queue": [item],
                }

                with mock.patch.object(
                    socket, "create_connection", side_effect=_no_network
                ):
                    runner_shared.process_autoclose(
                        run_dir,
                        state,
                        item,
                        plan_path=pln,
                        host_label="aw oc run",
                    )

                self.assertFalse((item.get("spec_close") or {}).get("closed"))
                self.assertEqual(_meta_status(target_repo, "spc082"), "approved")
                self.assertTrue(spc.is_file())
                self.assertFalse(
                    (
                        comp_repo / "records" / "specs" / "implemented" / spc.name
                    ).exists()
                )
                self.assertEqual(
                    _git(target_repo, "rev-parse", "HEAD"), target_head_before
                )
                self.assertEqual(_git(comp_repo, "rev-parse", "HEAD"), comp_head_before)


if __name__ == "__main__":
    unittest.main()
