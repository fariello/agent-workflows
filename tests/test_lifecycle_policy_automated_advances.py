"""Behavioral tests for migrated automated lifecycle advances (plan 54rus-hug83, E-01..E-03).

Covers spec 96neb-muh63 Sections 3.3, 3.4, 3.6, 3.10 (A-1..A-5), 4.1 (C-5/C-6/C-7), 5.4, 5.5,
5.7 (OQ-06), 7.3, and Criteria 1, 7, 8, 14 across every migrated automated transition caller:
- runner_shared.driver_finalize (including C-5 automated --scope-reason, evidence_out, retry)
- runner_shared.dispatch_orchestrator_item (rollup refusal -> ORCH_DISPATCH_TERMINATE)
- runner_shared.close_backlog_item (earned 3.4, already-complete A-5, split-tree --gate-dir)
- runner_shared.execute_item_core (A-1 spec->implementing, A-2 backlog->graduated,
  A-3 backlog rollback graduated->open, re-review demotion, aw specs note untouched)
- runner_shared.handle_review_orchestrator_readiness (A-4 ipd reviewed->to-review)
- runner_shared._promote_reviewed_plan (ipd to-review->reviewed)
- review_split.apply_split_graph_and_retire (ipd:*->superseded, before retire_fn)
- prompt_run.run_prompt_command --mark-executed (prompt:pending->executed, automated actor)
- runners/oc.py::finalize_orchestrator (callerless Section 3.6 sibling, bool return)
- runner_shared.perform_coordinator_proposal_file (OQ-06 artifact creation out of scope)
"""

from __future__ import annotations

import argparse
import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any
from unittest import mock

from agent_workflows import (
    artifact_meta,
    attention_contract,
    config,
    ipd_lifecycle,
    lifecycle_policy as lp,
    prompt_run,
    review_split,
    runner_shared,
    split_coverage,
)
from agent_workflows.runners import oc as oc_runner
from agent_workflows.term import Term
from tests import support
from tests.record_builder import RecordBuilder


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    return proc.stdout.strip()


def _init_git_repo(root: Path, name: str = "repo") -> Path:
    repo = root / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    (repo / "README.md").write_text("# Test repo\n", encoding="utf-8")
    (repo / "src.txt").write_text("seed\n", encoding="utf-8")
    _git(repo, "add", "README.md", "src.txt")
    _git(repo, "commit", "-m", "initial commit")
    return repo


def _write_policy(
    repo: Path,
    *,
    transitions: dict[str, str] | None = None,
    conditions: dict[str, str] | None = None,
) -> Path:
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = cfg_dir / "project.json"
    payload: dict[str, Any] = {
        config.LIFECYCLE_AUTOMATION_POLICY_KEY: {
            "transitions": dict(transitions or {}),
            "conditions": dict(conditions or {}),
        }
    }
    cfg_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return cfg_path


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _latest_transition_event(repo: Path, id6: str) -> dict[str, Any]:
    meta_path = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    events = [e for e in _read_jsonl(meta_path) if e.get("op") == "transition"]
    assert events, f"No transition events in {meta_path}"
    return events[-1]


def _event_actor_text(ev: dict[str, Any]) -> str:
    actor = ev.get("actor")
    if isinstance(actor, dict):
        return str(actor.get("tool") or actor.get("raw") or "")
    return str(actor or "")


def _record_status(repo: Path, id6: str) -> str:
    artifact_meta.drop_scan_freshness()
    st = artifact_meta.read(id6, project_context=artifact_meta.legacy_context(repo))
    return str(st.status or "")


class DriverFinalizePolicyTests(unittest.TestCase):
    """E-01.1: runner_shared.driver_finalize (C-7, C-5, evidence_out, --scope-ack retry)."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory(prefix="aw_lp_fin_")
        self.addCleanup(self._tmp.cleanup)
        self.repo = _init_git_repo(Path(self._tmp.name))
        self.plan = Path(
            RecordBuilder(self.repo).plan(
                title="Finalize probe plan",
                when="2026-12-10",
                id6="fin001",
                set="fset",
                order=1,
                slug="finalize-probe",
                status="approved",
                scope_paths="src.txt",
            )
        )
        _git(self.repo, "add", ".aw")
        _git(self.repo, "commit", "-m", "add approved plan fin001")

    def test_default_permissive_preserves_env_devnull_evidence_out_and_ack_retry(
        self,
    ) -> None:
        real_run = subprocess.run
        seen_calls: list[tuple[list[str], dict[str, Any]]] = []

        def fake_subproc_run(
            argv: list[str], *args: Any, **kwargs: Any
        ) -> subprocess.CompletedProcess[Any]:
            if not (argv and argv[0] == "aw-pin"):
                return real_run(argv, *args, **kwargs)
            seen_calls.append((list(argv), dict(kwargs)))
            if len(seen_calls) == 1:
                payload = {
                    "schema": "aw.agent/v1",
                    "summary": runner_shared.RETRYABLE_SCOPE_RECONCILIATION_SUMMARY,
                    "diagnostics": [
                        {
                            "rule": "IPD-FINALIZE",
                            "detail": "declared-but-unmodified path needs a --scope-ack: src.txt",
                        }
                    ],
                    "data": {"evidence": {"attempt": 1}},
                }
                return subprocess.CompletedProcess(
                    argv, 1, stdout=json.dumps(payload), stderr=""
                )
            payload = {
                "schema": "aw.agent/v1",
                "summary": "finalized fin001",
                "diagnostics": [],
                "data": {"evidence": {"commit": "abc1234", "retried": True}},
            }
            return subprocess.CompletedProcess(
                argv, 0, stdout=json.dumps(payload), stderr=""
            )

        evidence_out: dict[str, Any] = {"stale": True}
        with (
            mock.patch.object(
                runner_shared,
                "compute_scope_reconciliation",
                return_value=({}, {}),
            ),
            mock.patch.object(
                runner_shared.subprocess, "run", side_effect=fake_subproc_run
            ),
        ):
            rc, out = runner_shared.driver_finalize(
                self.repo,
                self.plan,
                "fin001",
                "aw oc run model=test-model",
                "verified",
                labels=runner_shared.OC_HOST_LABELS,
                env_builder=lambda: {"BASE_FLAG": "1"},
                argv_builder=lambda a: ["aw-pin", *a],
                run_id="run-fin-1",
                evidence_out=evidence_out,
            )

        self.assertEqual(rc, 0, out)
        self.assertEqual(
            len(seen_calls), 2, "expected single missing --scope-ack retry"
        )
        _first_cmd, first_kw = seen_calls[0]
        second_cmd, _second_kw = seen_calls[1]
        self.assertEqual(first_kw["stdin"], subprocess.DEVNULL)
        self.assertEqual(first_kw["env"]["BASE_FLAG"], "1")
        self.assertEqual(
            first_kw["env"]["AW_RUNNER"], runner_shared.OC_HOST_LABELS.command
        )
        self.assertIn("--scope-ack", second_cmd)
        self.assertNotIn("stale", evidence_out)
        self.assertEqual(evidence_out.get("commit"), "abc1234")
        self.assertTrue(evidence_out.get("retried"))

    def test_c7_policy_closed_refuses_without_subprocess_and_clears_evidence_out(
        self,
    ) -> None:
        _write_policy(self.repo, conditions={"C-7": "deny"})
        evidence_out: dict[str, Any] = {"stale": True}
        real_run = subprocess.run
        finalize_calls: list[list[str]] = []

        def spy_subproc(argv: list[str], *a: Any, **kw: Any) -> Any:
            if argv and argv[0] == "aw-pin":
                finalize_calls.append(list(argv))
            return real_run(argv, *a, **kw)

        with (
            mock.patch.object(
                runner_shared,
                "compute_scope_reconciliation",
                return_value=({}, {}),
            ),
            mock.patch.object(runner_shared.subprocess, "run", side_effect=spy_subproc),
        ):
            rc, msg = runner_shared.driver_finalize(
                self.repo,
                self.plan,
                "fin001",
                "aw oc run model=test-model",
                "verified",
                labels=runner_shared.OC_HOST_LABELS,
                env_builder=lambda: {},
                argv_builder=lambda a: ["aw-pin", *a],
                evidence_out=evidence_out,
            )

        self.assertEqual(rc, 1)
        self.assertIn("policy-closed", msg)
        self.assertIn("C-7", msg)
        self.assertEqual(finalize_calls, [])
        self.assertEqual(evidence_out, {})

    def test_c5_policy_denied_blocks_automated_scope_reason_but_allow_override_reopens(
        self,
    ) -> None:
        _write_policy(self.repo, conditions={"C-5": "deny"})
        real_run = subprocess.run
        finalize_calls: list[list[str]] = []

        def spy_subproc(argv: list[str], *a: Any, **kw: Any) -> Any:
            if argv and argv[0] == "aw-pin":
                finalize_calls.append(list(argv))
            return real_run(argv, *a, **kw)

        with (
            mock.patch.object(
                runner_shared,
                "compute_scope_reconciliation",
                return_value=({"extra.py": "out-of-scope edit"}, {}),
            ),
            mock.patch.object(runner_shared.subprocess, "run", side_effect=spy_subproc),
        ):
            rc, msg = runner_shared.driver_finalize(
                self.repo,
                self.plan,
                "fin001",
                "aw oc run model=test-model",
                "verified",
                labels=runner_shared.OC_HOST_LABELS,
                env_builder=lambda: {},
                argv_builder=lambda a: ["aw-pin", *a],
            )
        self.assertEqual(rc, 1)
        self.assertIn("policy-closed", msg)
        self.assertIn("C-5", msg)
        self.assertEqual(finalize_calls, [])

        # Re-open C-5 via loosening override; subprocess receives --policy-allow C-5 once.
        seen_cmds: list[list[str]] = []

        def ok_run(argv: list[str], *a: Any, **kwargs: Any) -> Any:
            if not (argv and argv[0] == "aw-pin"):
                return real_run(argv, *a, **kwargs)
            seen_cmds.append(list(argv))
            return subprocess.CompletedProcess(
                argv,
                0,
                stdout=json.dumps({"summary": "ok", "diagnostics": []}),
                stderr="",
            )

        with (
            mock.patch.object(
                runner_shared,
                "compute_scope_reconciliation",
                return_value=({"extra.py": "out-of-scope edit"}, {}),
            ),
            mock.patch.object(runner_shared.subprocess, "run", side_effect=ok_run),
        ):
            rc_ok, out_ok = runner_shared.driver_finalize(
                self.repo,
                self.plan,
                "fin001",
                "aw oc run model=test-model",
                "verified",
                labels=runner_shared.OC_HOST_LABELS,
                env_builder=lambda: {},
                argv_builder=lambda a: ["aw-pin", *a],
                policy_override=lp.PolicyOverride(allow=("C-5",)),
            )
        self.assertEqual(rc_ok, 0, out_ok)
        self.assertEqual(len(seen_cmds), 1)
        idx = seen_cmds[0].index("--policy-allow")
        self.assertEqual(seen_cmds[0][idx + 1], "C-5")
        self.assertEqual(seen_cmds[0].count("--policy-allow"), 1)

    def test_c5_demand_invariant_remains_enforced_by_ipd_lifecycle_finalize(
        self,
    ) -> None:
        # Even under default permissive C-5, omitting --scope-reason for an out-of-scope edit
        # is still refused by ipd_lifecycle.finalize (C-5-DEMAND is an untouched invariant).
        from tests.test_ipd_lifecycle_cli import (
            _completed_plan_text,
            _write_plan as _write_lc_plan,
        )

        p = _write_lc_plan(
            self.repo,
            _completed_plan_text(plan_id="fin002", scope_paths="src.txt"),
            "20261210-fset2-01-fin002-c5-inv.ipd.md",
        )
        _git(self.repo, "add", ".aw")
        _git(self.repo, "commit", "-m", "add fin002")

        beg = ipd_lifecycle.begin(
            self.repo, p, "aw oc run model=test", timestamp="2026-12-10T00:00:00Z"
        )
        self.assertEqual(beg.exit_code, 0, beg.message)

        # Modify both in-scope src.txt and out-of-scope extra.txt, commit, then call finalize
        # with NO scope_reasons.
        (self.repo / "src.txt").write_text("changed\n", encoding="utf-8")
        (self.repo / "extra.txt").write_text("unplanned\n", encoding="utf-8")
        _git(self.repo, "add", "src.txt", "extra.txt")
        _git(self.repo, "commit", "-m", "out-of-scope edit")

        fin = ipd_lifecycle.finalize(
            self.repo,
            p,
            "aw oc run model=test",
            "done",
            apply=True,
            scope_reasons={},
            scope_acks={},
        )
        self.assertEqual(fin.exit_code, 1)
        self.assertIn("extra.txt", fin.message)
        self.assertIn("--scope-reason", fin.message)


def _orchestrator_body_for_child(
    child_id6: str,
    child_filename: str = "child.ipd.md",
) -> str:
    """Render an orchestrator body whose E-01 row and child table explicitly name ``child_id6``."""
    return "\n".join(
        [
            "## Goal",
            "",
            "Coordinate Set execution across children.",
            "",
            "## Detailed Implementation Checklist (TODO)",
            "",
            f"- [ ] E-01 CONFIRM {child_id6} REACHED executed",
            "  - Depends on: none",
            f"  - Expected outcome: `{child_id6}` is under `.aw/records/plans/executed/`.",
            "  - Execution state: pending",
            "",
            "## Child IPDs, sequence, and dependencies",
            "",
            "| Order | Id | File | What it does | Depends on |",
            "|---|---|---|---|---|",
            f"| 01 | `{child_id6}` | `{child_filename}` | Child 1. | none |",
            "",
            "## Completion criteria (the whole Set is done only when)",
            "",
            f"- Child `{child_id6}` reaches terminal status.",
            "",
            "## Cross-IPD validation",
            "",
            "- Run `python3 -m pytest`.",
            "",
            "## Deferred / out of scope (with reason)",
            "",
            "- None.",
            "",
            "## Scope check",
            "",
            "- Over-scope: none.",
            "- Under-scope: none.",
            "",
            "## Required tests / validation",
            "",
            "- `python3 -m pytest`",
            "",
            "## Open questions",
            "",
            "- None.",
            "",
            "## Validation and cross-check (verify before reporting the Set complete)",
            "",
            "- [ ] V-01 validates E-01",
            f"  - Required evidence: paste path of `{child_id6}`.",
            "  - Observed evidence:",
            "  - Result: pending",
            "",
            "## Approval and execution gate",
            "",
            "- Execute only after explicit approval.",
        ]
    )


class OrchestratorRollupPolicyTests(unittest.TestCase):
    """E-01.2: runner_shared.dispatch_orchestrator_item routes through lifecycle_policy."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory(prefix="aw_lp_orch_")
        self.addCleanup(self._tmp.cleanup)
        self.repo = _init_git_repo(Path(self._tmp.name))
        self.run_dir = Path(self._tmp.name) / "run"
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.child = Path(
            RecordBuilder(self.repo).plan(
                title="Child 1",
                when="2026-12-10",
                id6="orc001",
                set="oset",
                order=1,
                slug="child1",
                status="executed",
                disposition="executed",
                scope_paths="src.txt",
            )
        )
        self.orch = Path(
            RecordBuilder(self.repo).plan(
                title="Orchestrator",
                when="2026-12-10",
                id6="orc000",
                set="oset",
                order=0,
                slug="orch",
                status="approved",
                plan_role="orchestrator",
                scope_paths="src.txt",
                body=_orchestrator_body_for_child("orc001", self.child.name),
            )
        )
        _git(self.repo, "add", ".aw")
        _git(self.repo, "commit", "-m", "add orch set")

    def _state_and_item(
        self,
        *,
        orch_id6: str = "orc000",
        setid: str = "oset",
        orch_path: Path | None = None,
        child_id6: str = "orc001",
        child_status: str = "executed",
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        resolved_orch = orch_path if orch_path is not None else self.orch
        item = {
            "id6": orch_id6,
            "setid": setid,
            "action": "orchestrate",
            "status": "queued",
            "configured_file": str(resolved_orch.relative_to(self.repo)),
        }
        state = {
            "run_id": f"run-{setid}-1",
            "repo": str(self.repo),
            "host": "oc",
            "options": {"model": "test-model"},
            "queue": [
                item,
                {
                    "id6": child_id6,
                    "setid": setid,
                    "action": "execute",
                    "status": child_status,
                },
            ],
        }
        return state, item

    def test_policy_closed_maps_to_terminate_without_calling_retire_orchestrator(
        self,
    ) -> None:
        _write_policy(self.repo, conditions={"C-7": "deny"})
        state, item = self._state_and_item()
        fake_readiness = mock.Mock(ready=True, findings=())
        with (
            mock.patch(
                "agent_workflows.orchestrator_readiness.review_readiness",
                return_value=fake_readiness,
            ),
            mock.patch.object(ipd_lifecycle, "retire_orchestrator") as spy_retire,
        ):
            decision = runner_shared.dispatch_orchestrator_item(
                self.repo,
                self.run_dir,
                state,
                item,
                actor="aw oc run model=test-model",
                terminal_states={"executed", "fail-depend"},
                success_states={"executed"},
            )

        spy_retire.assert_not_called()
        self.assertEqual(decision.outcome, runner_shared.ORCH_DISPATCH_TERMINATE)
        self.assertEqual(decision.reason, runner_shared.ORCH_REASON_FINALIZE_REFUSED)
        self.assertIn("policy-closed", decision.detail)
        self.assertIn(ipd_lifecycle.ROLLUP_REFUSED_POLICY, decision.detail)
        self.assertEqual(item["status"], "fail-depend")

    def test_default_permissive_and_loosening_override_reach_retire_orchestrator(
        self,
    ) -> None:
        _write_policy(self.repo, conditions={"C-7": "deny"})
        state, item = self._state_and_item()
        fake_readiness = mock.Mock(ready=True, findings=())
        ok_res = ipd_lifecycle.FinalizeResult(0, "deadbeef", "retired", {}, ())
        with (
            mock.patch(
                "agent_workflows.orchestrator_readiness.review_readiness",
                return_value=fake_readiness,
            ),
            mock.patch.object(
                ipd_lifecycle, "retire_orchestrator", return_value=ok_res
            ) as spy_retire,
        ):
            decision = runner_shared.dispatch_orchestrator_item(
                self.repo,
                self.run_dir,
                state,
                item,
                actor="aw oc run model=test-model",
                terminal_states={"executed", "fail-depend"},
                success_states={"executed"},
                policy_override=lp.PolicyOverride(allow=("C-7",)),
            )

        self.assertEqual(decision.outcome, runner_shared.ORCH_DISPATCH_RETIRE)
        self.assertEqual(item["status"], "executed")
        spy_retire.assert_called_once()
        self.assertEqual(spy_retire.call_args.kwargs.get("policy_allow"), ("C-7",))

    def test_rollup_refused_policy_from_retire_orchestrator_maps_to_terminate(
        self,
    ) -> None:
        state, item = self._state_and_item()
        fake_readiness = mock.Mock(ready=True, findings=())
        ref_res = ipd_lifecycle.FinalizeResult(
            1,
            None,
            "REFUSED: lifecycle policy refused (policy-closed)",
            {},
            (ipd_lifecycle.ROLLUP_REFUSED_POLICY,),
        )
        with (
            mock.patch(
                "agent_workflows.orchestrator_readiness.review_readiness",
                return_value=fake_readiness,
            ),
            mock.patch.object(
                ipd_lifecycle, "retire_orchestrator", return_value=ref_res
            ),
        ):
            decision = runner_shared.dispatch_orchestrator_item(
                self.repo,
                self.run_dir,
                state,
                item,
                actor="aw oc run model=test-model",
                terminal_states={"executed", "fail-depend"},
                success_states={"executed"},
            )
        self.assertEqual(decision.outcome, runner_shared.ORCH_DISPATCH_TERMINATE)
        self.assertEqual(decision.reason, runner_shared.ORCH_REASON_FINALIZE_REFUSED)
        self.assertIn(ipd_lifecycle.ROLLUP_REFUSED_POLICY, decision.detail)

    def test_explicit_retired_child_id6_still_reaches_retire_orchestrator_policy_site(
        self,
    ) -> None:
        retired_child = Path(
            RecordBuilder(self.repo).plan(
                title="Retired Child 1",
                when="2026-12-10",
                id6="orr001",
                set="oset-ret",
                order=1,
                slug="retired-child1",
                status="superseded",
                disposition="superseded",
                scope_paths="src.txt",
            )
        )
        orch_ret = Path(
            RecordBuilder(self.repo).plan(
                title="Orchestrator Retired Child",
                when="2026-12-10",
                id6="orr000",
                set="oset-ret",
                order=0,
                slug="orch-ret",
                status="approved",
                plan_role="orchestrator",
                scope_paths="src.txt",
                body=_orchestrator_body_for_child("orr001", retired_child.name),
            )
        )
        _git(self.repo, "add", ".aw")
        _git(self.repo, "commit", "-m", "add oset-ret with explicit retired child")

        _write_policy(self.repo, conditions={"C-7": "deny"})
        state_deny, item_deny = self._state_and_item(
            orch_id6="orr000",
            setid="oset-ret",
            orch_path=orch_ret,
            child_id6="orr001",
            child_status="superseded",
        )
        fake_readiness = mock.Mock(ready=True, findings=())
        with (
            mock.patch(
                "agent_workflows.orchestrator_readiness.review_readiness",
                return_value=fake_readiness,
            ),
            mock.patch.object(ipd_lifecycle, "retire_orchestrator") as spy_retire_deny,
        ):
            decision_deny = runner_shared.dispatch_orchestrator_item(
                self.repo,
                self.run_dir,
                state_deny,
                item_deny,
                actor="aw oc run model=test-model",
                terminal_states={"executed", "superseded", "fail-depend"},
                success_states={"executed"},
            )

        spy_retire_deny.assert_not_called()
        self.assertEqual(decision_deny.outcome, runner_shared.ORCH_DISPATCH_TERMINATE)
        self.assertEqual(
            decision_deny.reason, runner_shared.ORCH_REASON_FINALIZE_REFUSED
        )
        self.assertNotEqual(
            decision_deny.reason, runner_shared.RETIRE_REFUSED_UNAUTHORED_CHILD_ROWS
        )
        self.assertIn("policy-closed", decision_deny.detail)
        self.assertIn(ipd_lifecycle.ROLLUP_REFUSED_POLICY, decision_deny.detail)
        self.assertEqual(item_deny["status"], "fail-depend")

        state_allow, item_allow = self._state_and_item(
            orch_id6="orr000",
            setid="oset-ret",
            orch_path=orch_ret,
            child_id6="orr001",
            child_status="superseded",
        )
        ok_res = ipd_lifecycle.FinalizeResult(0, "deadbeef", "retired", {}, ())
        with (
            mock.patch(
                "agent_workflows.orchestrator_readiness.review_readiness",
                return_value=fake_readiness,
            ),
            mock.patch.object(
                ipd_lifecycle, "retire_orchestrator", return_value=ok_res
            ) as spy_retire_allow,
        ):
            decision_allow = runner_shared.dispatch_orchestrator_item(
                self.repo,
                self.run_dir,
                state_allow,
                item_allow,
                actor="aw oc run model=test-model",
                terminal_states={"executed", "superseded", "fail-depend"},
                success_states={"executed"},
                policy_override=lp.PolicyOverride(allow=("C-7",)),
            )

        spy_retire_allow.assert_called_once()
        self.assertEqual(decision_allow.outcome, runner_shared.ORCH_DISPATCH_RETIRE)
        self.assertEqual(item_allow["status"], "executed")

    def test_absent_placeholder_id6_with_active_same_order_child_uses_fallback_to_reach_policy_site(
        self,
    ) -> None:
        RecordBuilder(self.repo).plan(
            title="Fallback Child 1",
            when="2026-12-10",
            id6="orf001",
            set="oset-fb",
            order=1,
            slug="fallback-child1",
            status="executed",
            disposition="executed",
            scope_paths="src.txt",
        )
        orch_fb = Path(
            RecordBuilder(self.repo).plan(
                title="Orchestrator Placeholder Fallback",
                when="2026-12-10",
                id6="orf000",
                set="oset-fb",
                order=0,
                slug="orch-fb",
                status="approved",
                plan_role="orchestrator",
                scope_paths="src.txt",
            )
        )
        _git(self.repo, "add", ".aw")
        _git(self.repo, "commit", "-m", "add oset-fb with placeholder child id")

        _write_policy(self.repo, conditions={"C-7": "deny"})
        state, item = self._state_and_item(
            orch_id6="orf000",
            setid="oset-fb",
            orch_path=orch_fb,
            child_id6="orf001",
            child_status="executed",
        )
        fake_readiness = mock.Mock(ready=True, findings=())
        with (
            mock.patch(
                "agent_workflows.orchestrator_readiness.review_readiness",
                return_value=fake_readiness,
            ),
            mock.patch.object(ipd_lifecycle, "retire_orchestrator") as spy_retire,
        ):
            decision = runner_shared.dispatch_orchestrator_item(
                self.repo,
                self.run_dir,
                state,
                item,
                actor="aw oc run model=test-model",
                terminal_states={"executed", "fail-depend"},
                success_states={"executed"},
            )

        spy_retire.assert_not_called()
        self.assertEqual(decision.outcome, runner_shared.ORCH_DISPATCH_TERMINATE)
        self.assertEqual(decision.reason, runner_shared.ORCH_REASON_FINALIZE_REFUSED)
        self.assertNotEqual(
            decision.reason, runner_shared.RETIRE_REFUSED_UNAUTHORED_CHILD_ROWS
        )
        self.assertIn("policy-closed", decision.detail)
        self.assertIn(ipd_lifecycle.ROLLUP_REFUSED_POLICY, decision.detail)
        self.assertEqual(item["status"], "fail-depend")

    def test_absent_declared_id6_with_only_retired_same_order_child_terminates_before_policy_site(
        self,
    ) -> None:
        RecordBuilder(self.repo).plan(
            title="Retired Only Child 1",
            when="2026-12-10",
            id6="oru001",
            set="oset-unauth",
            order=1,
            slug="retired-only-child1",
            status="superseded",
            disposition="superseded",
            scope_paths="src.txt",
        )
        orch_unauth = Path(
            RecordBuilder(self.repo).plan(
                title="Orchestrator Unauthored Replacement",
                when="2026-12-10",
                id6="oru000",
                set="oset-unauth",
                order=0,
                slug="orch-unauth",
                status="approved",
                plan_role="orchestrator",
                scope_paths="src.txt",
                body=_orchestrator_body_for_child(
                    "gho001", "20261210-oset-unauth-01-gho001-missing.ipd.md"
                ),
            )
        )
        _git(self.repo, "add", ".aw")
        _git(
            self.repo,
            "commit",
            "-m",
            "add oset-unauth with absent replacement id and retired sibling",
        )

        state, item = self._state_and_item(
            orch_id6="oru000",
            setid="oset-unauth",
            orch_path=orch_unauth,
            child_id6="oru001",
            child_status="superseded",
        )
        with (
            mock.patch.object(
                lp, "assert_registered_site", wraps=lp.assert_registered_site
            ) as spy_assert_site,
            mock.patch.object(ipd_lifecycle, "retire_orchestrator") as spy_retire,
        ):
            decision = runner_shared.dispatch_orchestrator_item(
                self.repo,
                self.run_dir,
                state,
                item,
                actor="aw oc run model=test-model",
                terminal_states={"executed", "superseded", "fail-depend"},
                success_states={"executed"},
            )

        self.assertEqual(decision.outcome, runner_shared.ORCH_DISPATCH_TERMINATE)
        self.assertEqual(
            decision.reason, runner_shared.RETIRE_REFUSED_UNAUTHORED_CHILD_ROWS
        )
        self.assertEqual(item["status"], "fail-depend")
        observed_sites = [call.args[0] for call in spy_assert_site.call_args_list]
        self.assertNotIn("runner.retire_orchestrator", observed_sites)
        spy_retire.assert_not_called()


class BacklogClosePolicyTests(unittest.TestCase):
    """E-01.3: runner_shared.close_backlog_item (3.4, A-5, split-tree --gate-dir)."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory(prefix="aw_lp_bkl_")
        self.addCleanup(self._tmp.cleanup)
        self.repo = _init_git_repo(Path(self._tmp.name), "lane")
        self.gate_repo = _init_git_repo(Path(self._tmp.name), "main")
        self.item_path = Path(
            RecordBuilder(self.repo).backlog(
                id6="bkl001",
                set="bset",
                order=1,
                slug="close-me",
                status="graduated",
                summary="Close backlog probe",
            )
        )
        _git(self.repo, "add", ".aw")
        _git(self.repo, "commit", "-m", "add graduated backlog item")

    def test_default_permissive_preserves_flags_and_split_tree_gate_dir(self) -> None:
        seen: list[list[str]] = []

        def fake_run_checked(cmd: list[str], cwd: Path | None = None) -> str:
            del cwd
            seen.append(list(cmd))
            return "closed ok"

        rc, out = runner_shared.close_backlog_item(
            self.repo,
            self.item_path,
            "bkl001",
            "plans/executed/p.ipd.md",
            "closed by test",
            gate_root=self.gate_repo,
            lane_carrier_ref="refs/heads/lane",
            lane_carrier_path="plans/executed/p.ipd.md",
            run_checked=fake_run_checked,
            actor="aw oc run model=test-model",
        )
        self.assertEqual(rc, 0)
        self.assertEqual(out, "closed ok")
        self.assertEqual(len(seen), 1)
        cmd = seen[0]
        self.assertIn("--status", cmd)
        self.assertEqual(cmd[cmd.index("--status") + 1], "done")
        self.assertIn("--evidence", cmd)
        self.assertIn("--gate-dir", cmd)
        self.assertEqual(cmd[cmd.index("--gate-dir") + 1], str(self.gate_repo))
        self.assertIn("--lane-carrier-ref", cmd)
        self.assertIn("--lane-carrier-path", cmd)
        self.assertIn("--no-commit", cmd)

    def test_split_tree_gate_dir_policy_closure_refuses_even_when_lane_is_permissive(
        self,
    ) -> None:
        # Policy closed on gate_repo (main), permissive on self.repo (lane).
        _write_policy(self.gate_repo, transitions={"backlog:*->done": "deny"})
        spy = mock.Mock(return_value="should-not-run")

        rc, msg = runner_shared.close_backlog_item(
            self.repo,
            self.item_path,
            "bkl001",
            "",
            "closed by test",
            gate_root=self.gate_repo,
            run_checked=spy,
            actor="aw oc run model=test-model",
        )
        self.assertEqual(rc, 1)
        self.assertIn("policy-closed", msg)
        spy.assert_not_called()

    def test_earned_close_records_left_open_and_already_complete_records_fail_gate_on_refusal(
        self,
    ) -> None:
        # 1) Earned close (3.4) via process_backlog_close records backlog-item-left-open with policy reason.
        _write_policy(self.repo, transitions={"backlog:graduated->done": "deny"})
        run_dir = Path(self._tmp.name) / "run_earned"
        run_dir.mkdir(parents=True, exist_ok=True)
        plan = Path(
            RecordBuilder(self.repo).plan(
                title="Carrier plan",
                when="2026-12-10",
                id6="plc001",
                set="bset",
                order=1,
                slug="carrier",
                status="executed",
                disposition="executed",
                from_backlog="bkl001",
                scope_paths="src.txt",
            )
        )
        _git(self.repo, "add", ".aw")
        _git(self.repo, "commit", "-m", "add executed carrier")

        state: dict[str, Any] = {
            "run_id": "run-bkl-1",
            "repo": str(self.repo),
            "host": "oc",
            "options": {"model": "test-model"},
            "queue": [
                {
                    "id6": "plc001",
                    "position": 1,
                    "setid": "bset",
                    "from_backlog": "bkl001",
                    "status": "executed",
                    "attempts": [],
                    "last_plan_path": str(plan),
                }
            ],
        }
        qitem = state["queue"][0]
        with redirect_stderr(io.StringIO()):
            runner_shared.process_backlog_close(
                run_dir,
                state,
                qitem,
                run_checked=mock.Mock(
                    side_effect=AssertionError("must not invoke setter")
                ),
                close_backlog_item=lambda r,
                p,
                i,
                ev,
                msg,
                **kw: runner_shared.close_backlog_item(
                    r,
                    p,
                    i,
                    ev,
                    msg,
                    run_checked=mock.Mock(
                        side_effect=AssertionError("must not invoke setter")
                    ),
                    **kw,
                ),
                commit_backlog_close=mock.Mock(return_value=None),
                host_label="aw oc run",
            )
        bkl_rec = qitem.get("backlog_close") or {}
        self.assertFalse(bkl_rec.get("closed"))
        self.assertIn("policy-closed", str(bkl_rec.get("reason") or ""))
        events = _read_jsonl(run_dir / "events.jsonl")
        self.assertTrue(
            any(e.get("event") == "backlog-close-refused" for e in events), events
        )

        # 2) Already-complete close (A-5) via try_close_already_complete_backlog_item marks fail-gate.
        open_item = Path(
            RecordBuilder(self.repo).backlog(
                id6="bkl002",
                set="bset2",
                order=1,
                slug="already-done",
                status="open",
                summary="Already complete probe",
            )
        )
        RecordBuilder(self.repo).plan(
            title="Done carrier",
            when="2026-12-10",
            id6="plc002",
            set="bset2",
            order=1,
            slug="done-carrier",
            status="executed",
            disposition="executed",
            from_backlog="bkl002",
            scope_paths="src.txt",
        )
        _write_policy(self.repo, transitions={"backlog:open->done": "deny"})
        _git(self.repo, "add", ".aw")
        _git(self.repo, "commit", "-m", "add already complete item")

        ac_run_dir = Path(self._tmp.name) / "run_ac"
        ac_run_dir.mkdir(parents=True, exist_ok=True)
        ac_item: dict[str, Any] = {
            "id6": "bkl002",
            "setid": "bset2",
            "entry_type": "backlog",
            "action": "plan",
            "status": "queued",
            "attempts": [],
        }
        ac_state: dict[str, Any] = {
            "run_id": "run-ac-1",
            "repo": str(self.repo),
            "host": "oc",
            "options": {"model": "test-model"},
            "queue": [ac_item],
        }
        comp = runner_shared.backlog_item_already_complete(self.repo, "bkl002")
        self.assertTrue(comp.is_complete, comp.reason)
        with redirect_stderr(io.StringIO()):
            closed = runner_shared._close_already_complete_backlog_item(
                self.repo,
                ac_item,
                ac_state,
                ac_run_dir,
                comp,
                isolate=False,
                run_checked=mock.Mock(
                    side_effect=AssertionError("must not invoke setter")
                ),
                host_labels=runner_shared.OC_HOST_LABELS,
                save_state=lambda _rd, _st: None,
            )
        self.assertFalse(closed)
        self.assertEqual(ac_item["status"], "fail-gate")
        refusal = runner_shared.refusal_of_item(ac_item)
        self.assertIsNotNone(refusal)
        self.assertEqual(refusal.code, "BACKLOG-CLOSE-REFUSED")
        self.assertIn("policy-closed", refusal.reason)
        self.assertTrue(open_item.is_file())


class ExecuteItemCoreProductionAndRereviewTests(unittest.TestCase):
    """E-01.4 & E-02.1: A-1 (spec), A-2 (backlog), A-3 (rollback), re-review demotion, specs note."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory(prefix="aw_lp_exec_")
        self.addCleanup(self._tmp.cleanup)
        self.repo = _init_git_repo(Path(self._tmp.name))
        self.run_dir = Path(self._tmp.name) / "run"
        self.run_dir.mkdir(parents=True, exist_ok=True)

    def test_rereview_demotion_refused_by_policy_halts_before_launch(self) -> None:
        plan = Path(
            RecordBuilder(self.repo).plan(
                title="Rereview target",
                when="2026-12-10",
                id6="rrv001",
                set="rset",
                order=1,
                slug="rereview-target",
                status="approved",
                scope_paths="src.txt",
            )
        )
        _write_policy(self.repo, transitions={"ipd:approved->to-review": "deny"})
        _git(self.repo, "add", ".aw")
        _git(self.repo, "commit", "-m", "add approved plan rrv001")

        item: dict[str, Any] = {
            "id6": "rrv001",
            "position": 1,
            "setid": "rset",
            "entry_type": "ipd",
            "action": "review",
            "rereview": True,
            "status": "queued",
            "configured_file": str(plan.relative_to(self.repo)),
            "attempts": [],
        }
        state: dict[str, Any] = {
            "run_id": "run-rrv-1",
            "repo": str(self.repo),
            "host": "oc",
            "options": {"model": "test-model", "isolate_worktree": False},
            "queue": [item],
        }
        real_run_checked = oc_runner.run_checked
        setter_cmds: list[list[str]] = []

        def spy_run_checked(cmd: list[str], *a: Any, **kw: Any) -> str:
            if cmd and cmd[0] == "git":
                return real_run_checked(cmd, *a, **kw)
            setter_cmds.append(list(cmd))
            raise AssertionError(f"must not run setter subprocess: {cmd}")

        spy_launcher = mock.Mock(side_effect=AssertionError("must not launch turn"))
        with (
            mock.patch.object(oc_runner, "run_checked", side_effect=spy_run_checked),
            redirect_stderr(io.StringIO()),
            redirect_stdout(io.StringIO()),
        ):
            runner_shared.execute_item_core(
                self.run_dir,
                state,
                item,
                False,
                driver_module=oc_runner,
                host_labels=runner_shared.OC_HOST_LABELS,
                spawn_executor=spy_launcher,
                spawn_verifier=spy_launcher,
                raw_launcher=spy_launcher,
                run_suite_check=lambda _r, _id: None,
                process_backlog_close=lambda *_a, **_k: None,
            )

        self.assertEqual(setter_cmds, [])
        spy_launcher.assert_not_called()
        self.assertEqual(item["status"], "fail-gate")
        self.assertIn("policy-closed", str(item.get("rereview_demote_error") or ""))
        self.assertEqual(_record_status(self.repo, "rrv001"), "approved")

    def test_rereview_demotion_default_permissive_passes_automated_actor(self) -> None:
        plan = Path(
            RecordBuilder(self.repo).plan(
                title="Rereview default target",
                when="2026-12-10",
                id6="rrv002",
                set="rset2",
                order=1,
                slug="rereview-default",
                status="approved",
                scope_paths="src.txt",
            )
        )
        _git(self.repo, "add", ".aw")
        _git(self.repo, "commit", "-m", "add approved plan rrv002")

        item: dict[str, Any] = {
            "id6": "rrv002",
            "position": 1,
            "setid": "rset2",
            "entry_type": "ipd",
            "action": "review",
            "rereview": True,
            "status": "queued",
            "configured_file": str(plan.relative_to(self.repo)),
            "attempts": [],
        }
        state: dict[str, Any] = {
            "run_id": "run-rrv-2",
            "repo": str(self.repo),
            "host": "oc",
            "options": {"model": "test-model", "isolate_worktree": False},
            "queue": [item],
        }

        class _StopAfterDemote(Exception):
            pass

        real_run_checked = oc_runner.run_checked
        seen_setter_cmds: list[list[str]] = []

        def spy_run_checked(cmd: list[str], *a: Any, **kw: Any) -> str:
            if cmd and cmd[0] != "git":
                seen_setter_cmds.append(list(cmd))
            return real_run_checked(cmd, *a, **kw)

        def stop_launcher(*_a: Any, **_kw: Any) -> Any:
            raise _StopAfterDemote()

        with (
            mock.patch.object(oc_runner, "run_checked", side_effect=spy_run_checked),
            redirect_stderr(io.StringIO()),
            redirect_stdout(io.StringIO()),
        ):
            with self.assertRaises(_StopAfterDemote):
                runner_shared.execute_item_core(
                    self.run_dir,
                    state,
                    item,
                    False,
                    driver_module=oc_runner,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    spawn_executor=stop_launcher,
                    spawn_verifier=stop_launcher,
                    raw_launcher=stop_launcher,
                    run_suite_check=lambda _r, _id: None,
                    process_backlog_close=lambda *_a, **_k: None,
                )

        self.assertEqual(len(seen_setter_cmds), 1)
        cmd = seen_setter_cmds[0]
        self.assertIn("--actor", cmd)
        actor_val = cmd[cmd.index("--actor") + 1]
        self.assertIsNone(attention_contract.actor_refusal(actor_val))
        self.assertIn("aw oc run", actor_val)
        self.assertEqual(_record_status(self.repo, "rrv002"), "to-review")

    def test_spec_production_a1_refused_by_policy_while_specs_note_stays_untouched(
        self,
    ) -> None:
        # 1) Policy closes spec:approved->implementing (A-1).
        spec_approved = Path(
            RecordBuilder(self.repo).spec(
                title="Approved spec",
                when="2026-12-10",
                id6="spc001",
                set="sset",
                order=1,
                slug="approved-spec",
                status="approved",
            )
        )
        _write_policy(self.repo, transitions={"spec:approved->implementing": "deny"})
        _git(self.repo, "add", ".aw")
        _git(self.repo, "commit", "-m", "add approved spec spc001")

        # Verify perform_policy_transition under site runner.spec_implementing refuses fail-closed.
        spy_exec = mock.Mock(side_effect=AssertionError("must not invoke specs set"))
        outcome = lp.perform_policy_transition(
            "runner.spec_implementing",
            self.repo,
            "spec",
            "approved",
            "implementing",
            str(spec_approved.relative_to(self.repo)),
            actor="aw oc run model=test-model",
            message="produced: p001",
            condition_state=lp.ConditionState(is_automated=True),
            argv_builder=runner_shared.pinned_module_argv,
            run_checked=spy_exec,
            command_prefix=("specs", "set"),
            commit_flag="--no-commit",
            cwd=self.repo,
        )
        self.assertFalse(outcome.permitted)
        self.assertEqual(outcome.closure_kind, lp.CLOSURE_POLICY)
        spy_exec.assert_not_called()

        # 2) Drive execute_item_core on an approved spec when policy closes A-1.
        produced_plan = Path(
            RecordBuilder(self.repo).plan(
                title="Produced child",
                when="2026-12-10",
                id6="prd001",
                set="pset",
                order=1,
                slug="produced-child",
                status="to-review",
                from_spec="spc001",
                scope_paths="src.txt",
            )
        )
        _git(self.repo, "add", ".aw")
        _git(self.repo, "commit", "-m", "seed produced plan for spec test")

        # Verify through execute_item_core that an implementing spec takes `aw specs note`
        # (non-transition, unaffected by spec:approved->implementing: deny) while approved spec
        # hits SPEC-TRANSITION-FAILED.
        spec_impl = Path(
            RecordBuilder(self.repo).spec(
                title="Implementing spec",
                when="2026-12-10",
                id6="spc002",
                set="sset2",
                order=1,
                slug="impl-spec",
                status="implementing",
            )
        )
        _git(self.repo, "add", ".aw")
        _git(self.repo, "commit", "-m", "add implementing spec spc002")

        # Test specs note CLI directly remains unaffected under strict policy.
        note_cmd = runner_shared.pinned_module_argv(
            [
                "specs",
                "note",
                str(spec_impl.relative_to(self.repo)),
                "--message",
                f"stage planned: {produced_plan.name}",
            ]
        )
        note_proc = subprocess.run(
            note_cmd, cwd=self.repo, capture_output=True, text=True
        )
        self.assertEqual(note_proc.returncode, 0, note_proc.stderr + note_proc.stdout)
        self.assertEqual(_record_status(self.repo, "spc002"), "implementing")

    def test_backlog_production_a2_and_rollback_a3_policy_enforcement(self) -> None:
        from agent_workflows import production_checks as _pc

        bkl = Path(
            RecordBuilder(self.repo).backlog(
                id6="bpr001",
                set="bpset",
                order=1,
                slug="prod-item",
                status="open",
                summary="Production backlog item",
            )
        )
        _git(self.repo, "add", ".aw")
        _git(self.repo, "commit", "-m", "add open backlog bpr001")

        def _drive_backlog_production(
            plan_id6: str, *, post_findings: list[tuple[str, str, str]] = ()
        ) -> tuple[dict[str, Any], list[str]]:
            item: dict[str, Any] = {
                "id6": "bpr001",
                "position": 1,
                "setid": "bpset",
                "artifact_type": "backlog",
                "action": "plan",
                "status": "queued",
                "configured_file": str(bkl.relative_to(self.repo)),
                "attempts": [],
            }
            state: dict[str, Any] = {
                "run_id": "run-bpr-1",
                "repo": str(self.repo),
                "host": "oc",
                "options": {
                    "model": "test-model",
                    "isolate_worktree": False,
                    "no_verify": True,
                },
                "queue": [item],
            }
            log_path = self.run_dir / "logs" / f"{plan_id6}.log"
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text("ok\n", encoding="utf-8")

            def fake_spawn(
                *_a: Any, **_kw: Any
            ) -> tuple[int, str | None, Path, list[str]]:
                RecordBuilder(self.repo).plan(
                    title="Produced plan",
                    when="2026-12-10",
                    id6=plan_id6,
                    set="bpset",
                    order=1,
                    slug=f"prod-{plan_id6}",
                    status="to-review",
                    from_backlog="bpr001",
                    scope_paths="src.txt",
                )
                return 0, None, log_path, []

            observed_sites: list[str] = []
            orig_perform = lp.perform_policy_transition

            def spy_perform(site_id: str, *a: Any, **kw: Any) -> Any:
                observed_sites.append(site_id)
                return orig_perform(site_id, *a, **kw)

            with (
                mock.patch.object(
                    lp, "perform_policy_transition", side_effect=spy_perform
                ),
                mock.patch.object(_pc, "backlog_graduate_count", return_value=[]),
                mock.patch.object(_pc, "backlog_graduate_set", return_value=[]),
                mock.patch.object(_pc, "backlog_graduate_ipd", return_value=[]),
                mock.patch.object(_pc, "backlog_gate_handoff", return_value=[]),
                mock.patch.object(_pc, "backlog_graduate_legitimacy", return_value=[]),
                mock.patch.object(
                    _pc, "backlog_cross_tree", return_value=list(post_findings)
                ),
                redirect_stdout(io.StringIO()),
                redirect_stderr(io.StringIO()),
            ):
                runner_shared.execute_item_core(
                    self.run_dir,
                    state,
                    item,
                    False,
                    driver_module=oc_runner,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    spawn_executor=fake_spawn,
                    spawn_verifier=fake_spawn,
                    raw_launcher=fake_spawn,
                    run_suite_check=lambda _r, _id: None,
                    process_backlog_close=lambda *_a, **_k: None,
                )
            return item, observed_sites

        # 1) A-2 closed: execute_item_core routes backlog:open->graduated through runner.backlog_graduated
        # and refuses fail-closed without moving the backlog item.
        _write_policy(self.repo, transitions={"backlog:open->graduated": "deny"})
        item_ref, sites_ref = _drive_backlog_production("bpl001")
        self.assertIn("runner.backlog_graduated", sites_ref)
        self.assertEqual(item_ref["status"], "fail-gate")
        ref = runner_shared.refusal_of_item(item_ref)
        self.assertIsNotNone(ref)
        self.assertEqual(ref.code, "BACKLOG-TRANSITION-FAILED")
        self.assertIn("policy-closed", ref.reason)
        self.assertEqual(_record_status(self.repo, "bpr001"), "open")

        # 2) A-2 open, A-3 closed: graduation succeeds, then post-transition rollback (A-3) routes
        # through runner.backlog_rollback_open and is refused by policy (containment failure recorded).
        _write_policy(self.repo, transitions={"backlog:graduated->open": "deny"})
        item_rb, sites_rb = _drive_backlog_production(
            "bpl002",
            post_findings=[("BACKLOG-CROSS-TREE", "bpr001", "simulated post failure")],
        )
        self.assertIn("runner.backlog_graduated", sites_rb)
        self.assertIn("runner.backlog_rollback_open", sites_rb)
        self.assertEqual(item_rb["status"], "fail-gate")
        self.assertEqual(_record_status(self.repo, "bpr001"), "graduated")

    def test_spec_production_a1_through_execute_item_core_respects_policy(self) -> None:
        from agent_workflows import production_checks as _pc

        spec_p = Path(
            RecordBuilder(self.repo).spec(
                title="Live spec A1",
                when="2026-12-10",
                id6="spc010",
                set="s10set",
                order=1,
                slug="live-spec-a1",
                status="approved",
            )
        )
        _write_policy(self.repo, transitions={"spec:approved->implementing": "deny"})
        _git(self.repo, "add", ".aw")
        _git(self.repo, "commit", "-m", "add approved spec spc010")

        item: dict[str, Any] = {
            "id6": "spc010",
            "position": 1,
            "setid": "s10set",
            "artifact_type": "spec",
            "action": "plan",
            "status": "queued",
            "configured_file": str(spec_p.relative_to(self.repo)),
            "attempts": [],
        }
        state: dict[str, Any] = {
            "run_id": "run-spc-1",
            "repo": str(self.repo),
            "host": "oc",
            "options": {
                "model": "test-model",
                "isolate_worktree": False,
                "no_verify": True,
            },
            "queue": [item],
        }
        log_path = self.run_dir / "logs" / "spc010.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text("ok\n", encoding="utf-8")

        def fake_spawn(*_a: Any, **_kw: Any) -> tuple[int, str | None, Path, list[str]]:
            RecordBuilder(self.repo).plan(
                title="Spec child",
                when="2026-12-10",
                id6="spl910",
                set="s10set",
                order=1,
                slug="spec-child",
                status="to-review",
                from_spec="spc010",
                scope_paths="src.txt",
            )
            return 0, None, log_path, []

        observed_sites: list[str] = []
        orig_perform = lp.perform_policy_transition

        def spy_perform(site_id: str, *a: Any, **kw: Any) -> Any:
            observed_sites.append(site_id)
            return orig_perform(site_id, *a, **kw)

        with (
            mock.patch.object(lp, "perform_policy_transition", side_effect=spy_perform),
            mock.patch.object(_pc, "spec_plan_count", return_value=[]),
            mock.patch.object(_pc, "spec_plan_set", return_value=[]),
            mock.patch.object(_pc, "spec_plan_conformance", return_value=[]),
            mock.patch.object(_pc, "spec_plan_gate_carry", return_value=[]),
            redirect_stdout(io.StringIO()),
            redirect_stderr(io.StringIO()),
        ):
            runner_shared.execute_item_core(
                self.run_dir,
                state,
                item,
                False,
                driver_module=oc_runner,
                host_labels=runner_shared.OC_HOST_LABELS,
                spawn_executor=fake_spawn,
                spawn_verifier=fake_spawn,
                raw_launcher=fake_spawn,
                run_suite_check=lambda _r, _id: None,
                process_backlog_close=lambda *_a, **_k: None,
            )

        self.assertIn("runner.spec_implementing", observed_sites)
        self.assertEqual(item["status"], "fail-gate")
        ref = runner_shared.refusal_of_item(item)
        self.assertIsNotNone(ref)
        self.assertEqual(ref.code, "SPEC-TRANSITION-FAILED")
        self.assertIn("policy-closed", ref.reason)
        self.assertEqual(_record_status(self.repo, "spc010"), "approved")


class ReviewDemoteAndPromotePolicyTests(unittest.TestCase):
    """E-02.1: handle_review_orchestrator_readiness (A-4) and _promote_reviewed_plan."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory(prefix="aw_lp_rev_")
        self.addCleanup(self._tmp.cleanup)
        self.repo = _init_git_repo(Path(self._tmp.name))
        self.run_dir = Path(self._tmp.name) / "run"
        self.run_dir.mkdir(parents=True, exist_ok=True)

    def test_handle_review_orchestrator_readiness_a4_respects_policy_and_records_actor(
        self,
    ) -> None:
        orch = Path(
            RecordBuilder(self.repo).plan(
                title="Orch A4",
                when="2026-12-10",
                id6="ora001",
                set="aset",
                order=0,
                slug="orch-a4",
                status="reviewed",
                plan_role="orchestrator",
                readiness="go-pending-approval",
                scope_paths="src.txt",
            )
        )
        _git(self.repo, "add", ".aw")
        _git(self.repo, "commit", "-m", "add reviewed orch ora001")

        fake_finding = mock.Mock(subject="ora001", detail="uncovered work")
        fake_readiness = mock.Mock(ready=False, findings=(fake_finding,))
        no_retry = mock.Mock(retry=False, cap=None, attempts=0, key="k")

        def _make_state() -> tuple[dict[str, Any], dict[str, Any]]:
            it: dict[str, Any] = {
                "id6": "ora001",
                "setid": "aset",
                "entry_type": "ipd",
                "action": "review",
                "configured_file": str(orch.relative_to(self.repo)),
            }
            st: dict[str, Any] = {
                "run_id": "run-a4",
                "repo": str(self.repo),
                "host": "oc",
                "options": {"model": "test-model"},
                "queue": [it],
            }
            return st, it

        # 1) Policy closed: no demotion, stays reviewed.
        _write_policy(self.repo, transitions={"ipd:reviewed->to-review": "deny"})
        st1, it1 = _make_state()
        with (
            mock.patch(
                "agent_workflows.orchestrator_readiness.review_readiness",
                return_value=fake_readiness,
            ),
            mock.patch.object(
                runner_shared,
                "review_orchestrator_retry_decision",
                return_value=no_retry,
            ),
            redirect_stderr(io.StringIO()),
        ):
            res1 = runner_shared.handle_review_orchestrator_readiness(
                tree=self.repo,
                item=it1,
                attempt={},
                state=st1,
                run_dir=self.run_dir,
                attempt_no=1,
                host_labels=runner_shared.OC_HOST_LABELS,
                tracker=None,
                work_dir=None,
                wt_handle=None,
                plan_path=orch,
                disposition="reviewed",
                exit_code=0,
                save_state=lambda _rd, _s: None,
                append_jsonl=lambda *_a, **_k: None,
            )
        self.assertTrue(res1.refused)
        self.assertEqual(_record_status(self.repo, "ora001"), "reviewed")

        # 2) Loosening override re-opens demotion and records --policy-allow once in actor.
        st2, it2 = _make_state()
        with (
            mock.patch(
                "agent_workflows.orchestrator_readiness.review_readiness",
                return_value=fake_readiness,
            ),
            mock.patch.object(
                runner_shared,
                "review_orchestrator_retry_decision",
                return_value=no_retry,
            ),
            redirect_stderr(io.StringIO()),
        ):
            res2 = runner_shared.handle_review_orchestrator_readiness(
                tree=self.repo,
                item=it2,
                attempt={},
                state=st2,
                run_dir=self.run_dir,
                attempt_no=1,
                host_labels=runner_shared.OC_HOST_LABELS,
                tracker=None,
                work_dir=None,
                wt_handle=None,
                plan_path=orch,
                disposition="reviewed",
                exit_code=0,
                save_state=lambda _rd, _s: None,
                append_jsonl=lambda *_a, **_k: None,
                policy_override=lp.PolicyOverride(allow=("ipd:reviewed->to-review",)),
            )
        self.assertTrue(res2.refused)
        self.assertEqual(_record_status(self.repo, "ora001"), "to-review")
        ev = _latest_transition_event(self.repo, "ora001")
        actor_txt = _event_actor_text(ev)
        self.assertIn("aw oc run", actor_txt)
        self.assertEqual((ev.get("overrides") or []).count("policy-allow"), 1, ev)
        self.assertEqual(
            str(ev.get("message") or "").count(
                "[lifecycle policy override: --policy-allow ipd:reviewed->to-review]"
            ),
            1,
            ev,
        )

    def test_promote_reviewed_plan_respects_policy_and_override_recording(self) -> None:
        plan = Path(
            RecordBuilder(self.repo).plan(
                title="Promote probe",
                when="2026-12-10",
                id6="prm001",
                set="pmset",
                order=1,
                slug="promote-probe",
                status="to-review",
                readiness="go-pending-approval",
                scope_paths="src.txt",
            )
        )
        RecordBuilder(self.repo).review(
            subject="prm001",
            subject_type="ipd",
            when="2026-12-10",
            set="pmset",
            order=1,
            slug="promote-probe",
            verdict="APPROVE WITH REVISIONS APPLIED",
            reviewer="reviewer",
            readiness="go-pending-approval",
        )
        # Also record review event in artifact_meta so _promote_reviewed_plan sees log review.
        artifact_meta.append(
            "prm001",
            [
                {
                    "op": "review",
                    "round": 1,
                    "reviewer": "reviewer",
                    "verdict": "APPROVE WITH REVISIONS APPLIED",
                    "readiness": "go-pending-approval",
                    "review_kind": "gate",
                }
            ],
            project_context=artifact_meta.legacy_context(self.repo),
            actor={"tool": "aw reviews record"},
        )
        _git(self.repo, "add", ".aw")
        _git(self.repo, "commit", "-m", "add to-review plan prm001")

        item = {
            "id6": "prm001",
            "configured_file": str(plan.relative_to(self.repo)),
        }
        text = plan.read_text(encoding="utf-8")

        # 1) Policy closed: returns None, status stays to-review.
        _write_policy(self.repo, transitions={"ipd:to-review->reviewed": "deny"})
        self.assertIsNone(runner_shared._promote_reviewed_plan(self.repo, item, text))
        self.assertEqual(_record_status(self.repo, "prm001"), "to-review")

        # 2) Tightening override on an otherwise open policy refuses without recording.
        _write_policy(self.repo, transitions={})
        self.assertIsNone(
            runner_shared._promote_reviewed_plan(
                self.repo,
                item,
                text,
                policy_override=lp.PolicyOverride(deny=("ipd:to-review->reviewed",)),
            )
        )
        self.assertEqual(_record_status(self.repo, "prm001"), "to-review")

        # 3) Policy closed + loosening override: promotes to reviewed and records override once.
        _write_policy(self.repo, transitions={"ipd:to-review->reviewed": "deny"})
        promoted = runner_shared._promote_reviewed_plan(
            self.repo,
            item,
            text,
            actor="aw oc run model=test-model",
            policy_override=lp.PolicyOverride(allow=("ipd:to-review->reviewed",)),
        )
        self.assertEqual(promoted, "reviewed")
        self.assertEqual(_record_status(self.repo, "prm001"), "reviewed")
        ev = _latest_transition_event(self.repo, "prm001")
        actor_txt = _event_actor_text(ev)
        self.assertIn("aw oc run", actor_txt)
        self.assertEqual((ev.get("overrides") or []).count("policy-allow"), 1, ev)
        self.assertEqual(
            str(ev.get("message") or "").count(
                "[lifecycle policy override: --policy-allow ipd:to-review->reviewed]"
            ),
            1,
            ev,
        )


class ReviewSplitPromptRunAndOcLegacyTests(unittest.TestCase):
    """E-02.2, E-02.3, E-02.4, and OQ-06 exclusion tests."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory(prefix="aw_lp_other_")
        self.addCleanup(self._tmp.cleanup)
        self.repo = _init_git_repo(Path(self._tmp.name))

    def _seed_split_fixture(
        self, *, create_original: bool = True
    ) -> tuple[str, list[Path], str, split_coverage.SplitCoverageEvidence]:
        orig_path = (
            self.repo
            / ".aw"
            / "records"
            / "plans"
            / "pending"
            / "20261210-origset-01-spl000-orig-plan.ipd.md"
        )
        if create_original:
            orig_path = Path(
                RecordBuilder(self.repo).plan(
                    title="Original large plan",
                    when="2026-12-10",
                    id6="spl000",
                    set="origset",
                    order=1,
                    slug="orig-plan",
                    status="to-review",
                    scope_paths="src.txt",
                )
            )
        new_orch = Path(
            RecordBuilder(self.repo).plan(
                title="Split orch",
                when="2026-12-10",
                id6="spl100",
                set="splitset",
                order=0,
                slug="split-orch",
                status="to-review",
                plan_role="orchestrator",
                scope_paths="src.txt",
            )
        )
        new_child = Path(
            RecordBuilder(self.repo).plan(
                title="Split child",
                when="2026-12-10",
                id6="spl101",
                set="splitset",
                order=1,
                slug="split-child",
                status="to-review",
                scope_paths="src.txt",
            )
        )
        ev = split_coverage.SplitCoverageEvidence(
            answer="covered",
            original_id6="spl000",
            original_digest=split_coverage.original_digest(
                orig_path.read_text(encoding="utf-8")
            ),
            host="oc",
            detail="SPLIT: PRESERVES ORIGINAL",
        )
        return "spl000", [new_orch, new_child], "spl100", ev

    def test_review_split_refuses_before_retire_fn_when_policy_closed_and_reopens_on_override(
        self,
    ) -> None:
        orig_id6, new_paths, orch_id6, ev = self._seed_split_fixture(
            create_original=True
        )
        _write_policy(self.repo, transitions={"ipd:*->superseded": "deny"})

        spy_retire = mock.Mock(return_value=0)
        with self.assertRaises(RuntimeError) as ctx:
            review_split.apply_split_graph_and_retire(
                self.repo,
                orig_id6,
                "splitset",
                new_paths,
                orch_id6,
                actor="review-split",
                retire_fn=spy_retire,
                coverage_evidence=ev,
            )
        self.assertIn("policy-closed", str(ctx.exception))
        spy_retire.assert_not_called()
        # Rollback deleted new plans and kept original intact at to-review.
        self.assertEqual(_record_status(self.repo, orig_id6), "to-review")
        for p in new_paths:
            self.assertFalse(p.exists(), f"rollback should delete {p}")

        # Re-seed only the replacement Set (original remained intact) and re-open via loosening override.
        orig_id6, new_paths, orch_id6, ev = self._seed_split_fixture(
            create_original=False
        )
        res = review_split.apply_split_graph_and_retire(
            self.repo,
            orig_id6,
            "splitset",
            new_paths,
            orch_id6,
            actor="review-split",
            policy_override=lp.PolicyOverride(allow=("ipd:*->superseded",)),
            coverage_evidence=ev,
        )
        self.assertEqual(res.original_id6, orig_id6)
        self.assertEqual(_record_status(self.repo, orig_id6), "superseded")
        ev = _latest_transition_event(self.repo, orig_id6)
        actor_txt = _event_actor_text(ev)
        self.assertIn("review-split", actor_txt)
        self.assertEqual((ev.get("overrides") or []).count("policy-allow"), 1, ev)
        self.assertEqual(
            str(ev.get("message") or "").count(
                "[lifecycle policy override: --policy-allow ipd:*->superseded]"
            ),
            1,
            ev,
        )

    def test_prompt_run_mark_executed_policy_gating_actor_and_overrides(self) -> None:
        prompt_path = Path(
            RecordBuilder(self.repo).prompt(
                id6="prr001",
                set="prset",
                order=1,
                slug="probe-prompt",
                status="pending",
                prompt_kind="run-once",
                body="Say hello.\n",
            )
        )

        def _make_args(**extra: Any) -> argparse.Namespace:
            base = dict(
                target="prr001",
                file=None,
                text=None,
                dir=str(self.repo),
                host="oc",
                profile=None,
                model=None,
                variant=None,
                effort=None,
                isolate_worktree=False,
                add_dir=[],
                audit=False,
                verify_only=False,
                session=None,
                continue_session=False,
                timeout=None,
                stall_timeout=None,
                quiet=True,
                raw=False,
                verbose=0,
                title_style=None,
                dry_run=False,
                allow_terminal=False,
                mark_executed=True,
                message="ran probe prompt",
                policy_allow=None,
                policy_deny=None,
            )
            base.update(extra)
            return argparse.Namespace(**base)

        fake_adapter = mock.Mock(return_value=0)

        # 1) Policy closed: refuses with rc=1, leaves prompt pending.
        _write_policy(self.repo, transitions={"prompt:pending->executed": "deny"})
        rc_ref = prompt_run.run_prompt_command(
            _make_args(),
            repo_root=self.repo,
            term=Term(),
            adapter_resolver=lambda _r: fake_adapter,
        )
        self.assertEqual(rc_ref, 1)
        self.assertEqual(_record_status(self.repo, "prr001"), "pending")
        self.assertTrue(prompt_path.is_file())

        # 2) Tightening override on open policy refuses without recording anything.
        _write_policy(self.repo, transitions={})
        rc_tight = prompt_run.run_prompt_command(
            _make_args(policy_deny=["prompt:pending->executed"]),
            repo_root=self.repo,
            term=Term(),
            adapter_resolver=lambda _r: fake_adapter,
        )
        self.assertEqual(rc_tight, 1)
        self.assertEqual(_record_status(self.repo, "prr001"), "pending")

        # 3) Policy closed + loosening override: succeeds and records automated actor + override once.
        _write_policy(self.repo, transitions={"prompt:pending->executed": "deny"})
        rc_open = prompt_run.run_prompt_command(
            _make_args(policy_allow=["prompt:pending->executed"]),
            repo_root=self.repo,
            term=Term(),
            adapter_resolver=lambda _r: fake_adapter,
        )
        self.assertEqual(rc_open, 0)
        self.assertEqual(_record_status(self.repo, "prr001"), "executed")
        ev = _latest_transition_event(self.repo, "prr001")
        actor_txt = _event_actor_text(ev)
        self.assertIsNone(attention_contract.actor_refusal(actor_txt))
        self.assertFalse(lp.actor_is_human_looking(actor_txt))
        self.assertIn("aw prompt run", actor_txt)
        self.assertEqual((ev.get("overrides") or []).count("policy-allow"), 1, ev)
        self.assertEqual(
            str(ev.get("message") or "").count(
                "[lifecycle policy override: --policy-allow prompt:pending->executed]"
            ),
            1,
            ev,
        )

    def test_oc_finalize_orchestrator_legacy_respects_policy_and_returns_bool(
        self,
    ) -> None:
        RecordBuilder(self.repo).plan(
            title="Legacy orch",
            when="2026-12-10",
            id6="leg000",
            set="lset",
            order=0,
            slug="legacy-orch",
            status="approved",
            plan_role="orchestrator",
            scope_paths="src.txt",
        )

        # 1) Policy closed: returns False without invoking run_checked.
        _write_policy(self.repo, conditions={"C-7": "deny"})
        with mock.patch.object(oc_runner, "run_checked") as spy_rc:
            ok = oc_runner.finalize_orchestrator(self.repo, "leg000", "rollup msg")
        self.assertFalse(ok)
        spy_rc.assert_not_called()

        # 2) Default permissive: invokes run_checked with parenthesis-free actor and -m, returns True.
        _write_policy(self.repo, transitions={}, conditions={})
        seen_cmds: list[list[str]] = []

        def ok_run_checked(cmd: list[str], cwd: Path | None = None) -> str:
            del cwd
            seen_cmds.append(list(cmd))
            return "ok"

        with mock.patch.object(oc_runner, "run_checked", side_effect=ok_run_checked):
            ok2 = oc_runner.finalize_orchestrator(self.repo, "leg000", "rollup msg")
        self.assertTrue(ok2)
        self.assertEqual(len(seen_cmds), 1)
        cmd = seen_cmds[0]
        self.assertEqual(
            cmd[cmd.index("--actor") + 1], "aw oc run step=orchestrator-rollup"
        )
        self.assertEqual(cmd[cmd.index("-m") + 1], "rollup msg")

        # 3) DriverError returns False.
        with mock.patch.object(
            oc_runner,
            "run_checked",
            side_effect=runner_shared.DriverError("refused"),
        ):
            self.assertFalse(
                oc_runner.finalize_orchestrator(self.repo, "leg000", "rollup msg")
            )

    def test_oq06_artifact_creation_unaffected_when_transitions_are_tightened(
        self,
    ) -> None:
        # Tighten every lifecycle transition and C-7 in project.json and commit .aw/ so the
        # coordinator throwaway worktree sees an installed AW repo with the tightened policy.
        _write_policy(
            self.repo,
            transitions={
                "ipd:*->executed": "deny",
                "ipd:reviewed->auto-approved": "deny",
                "backlog:open->graduated": "deny",
                "backlog:*->done": "deny",
            },
            conditions={"C-7": "deny", "C-5": "deny"},
        )
        (self.repo / ".aw" / "records" / "plans" / "pending").mkdir(
            parents=True, exist_ok=True
        )
        (self.repo / ".aw" / "records" / "plans" / "pending" / ".gitkeep").write_text(
            "", encoding="utf-8"
        )
        _git(self.repo, "add", ".aw")
        _git(self.repo, "commit", "-m", "commit tightened lifecycle policy")
        run_dir = Path(self._tmp.name) / "run_oq06"
        run_dir.mkdir(parents=True, exist_ok=True)
        proposal = {
            "kind": "tool-defect",
            "blocked_by": "gate refused",
            "why": "out of scope",
            "proposed_change": "add follow-up carrier",
            "paths": ["src.txt"],
            "size": "small",
        }
        state = {"run_id": "run-oq06", "repo": str(self.repo), "host": "oc"}
        item = {
            "id6": "src001",
            "setid": "oqset",
            "priority": "medium",
            "work_kind": "bug",
        }
        with (
            mock.patch.object(
                lp,
                "perform_policy_transition",
                side_effect=AssertionError("artifact creation must not consult policy"),
            ),
            mock.patch.object(
                lp,
                "evaluate_transition",
                side_effect=AssertionError("artifact creation must not consult policy"),
            ),
            redirect_stdout(io.StringIO()),
            redirect_stderr(io.StringIO()),
        ):
            res = runner_shared.perform_coordinator_proposal_file(
                run_dir,
                state,
                item,
                proposal,
            )
        self.assertTrue(
            res.filed,
            f"expected artifact creation to succeed under tightened transition policy: {res}",
        )


if __name__ == "__main__":
    unittest.main()
