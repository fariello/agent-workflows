"""Behavioral tests for the lifecycle automation policy wired into every setter (lifepol `73gon-zom99`).

Covers V-02, V-03 and V-04 of IPD `73gon-zom99` (spec `96neb-muh63` Criteria 1, 5, 6, 8, 9): `aw set`,
`aw approve`, `aw ipd set`, `aw specs set` (both spellings), `aw backlog set`, `aw prompts set`,
`aw ipd finalize`, `ipd_lifecycle.retire_orchestrator`, `check_engine.evaluate_blocking_close` and
`check_engine.check_lifecycle_automation_policy_config` / `aw check all`.

Every test DECLARES its execution role (`tests.support`), because a managed runner lane exports
`AW_EXECUTION_ROLE=worker` and the policy classifies a worker as automated: a test that inherited the
ambient role would assert against whatever launched the suite.
"""

from __future__ import annotations

import argparse
import io
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from agent_workflows import artifact_meta, check_engine, cli, status_set
from agent_workflows import ipd_lifecycle as LC
from agent_workflows import lifecycle_policy as lp
from tests import support
from tests.record_builder import RecordBuilder
from tests.test_ipd_lifecycle_cli import (
    _commit_all,
    _completed_plan_text,
    _init_git,
    _write_plan,
)
from tests.test_orchestrator_retirement import RollupTransitionCase
from tests.test_status_set import StatusSetTestBase, _history_text


AUTOMATED_ACTOR = "aw oc run model=test"


def _run(argv: list[str]) -> tuple[int, str]:
    out, err = io.StringIO(), io.StringIO()
    with patch("sys.stdout", out), patch("sys.stderr", err):
        try:
            rc = cli.main(argv)
        except SystemExit as exc:
            rc = exc.code if isinstance(exc.code, int) else 1
    return rc, out.getvalue() + err.getvalue()


def _write_policy(repo: Path, policy: Any) -> None:
    cfg = repo / ".aw" / "config" / "project.json"
    cfg.parent.mkdir(parents=True, exist_ok=True)
    data = json.loads(cfg.read_text(encoding="utf-8")) if cfg.is_file() else {}
    data["lifecycle_automation_policy"] = policy
    cfg.write_text(json.dumps(data), encoding="utf-8")


def _status(repo: Path, id6: str) -> str:
    """The record's status: the `to` of its newest metadata-log transition, else its created status.

    Read from the log rather than a path, because a successful setter MOVES the file between lanes.
    """
    ctx = artifact_meta.legacy_context(repo)
    status = ""
    for event in artifact_meta.history(id6, project_context=ctx):
        if event.get("op") == "create":
            status = str((event.get("fields") or {}).get("status") or status)
        elif event.get("op") == "transition" and event.get("to"):
            status = str(event["to"])
    return status


MALFORMED_POLICY = {
    "transitions": {"ipd:bogus->executed": "deny"},
    "conditions": {"C-4": "allow"},
}


class _SetterCase(StatusSetTestBase):
    """A non-git temp repo holding one fixture of each record type."""

    def setUp(self) -> None:
        super().setUp()
        support.declare_execution_role(self)
        self.d = str(self.repo_root)
        self.plan = self.create_plan(
            "20260822-lpset-01-lp0001-policy-probe.ipd.md",
            "lp0001",
            "lpset",
            "reviewed",
            readiness="go-pending-approval",
        )
        self.spec = self.create_spec(
            "20260822-lpspec-01-ls0001-spec.spec.md", "ls0001", "lpspec", "reviewed"
        )
        self.backlog = self.create_backlog(
            "20260822-lpbk-01-lb0001-item.backlog.md", "lb0001", "lpbk", "open"
        )
        self.prompt = self.create_prompt(
            "20260822-lppr-01-lr0001-prompt.prompt.md", "lr0001", "lppr", "pending"
        )


class DefaultPolicyKeepsShippedBehavior(_SetterCase):
    """Criterion 2: under the default policy every legitimate human path still succeeds."""

    def test_human_by_human_approval_succeeds_on_both_approval_verbs(self) -> None:
        rc, out = _run(
            [
                "set",
                "approved",
                "lp0001",
                "--yes",
                "--by-human",
                "--message",
                "maintainer approved",
                "--dir",
                self.d,
            ]
        )
        self.assertEqual(rc, 0, out)
        self.assertEqual(_status(self.repo_root, "lp0001"), "approved")

    def test_aw_approve_by_human_succeeds(self) -> None:
        rc, out = _run(
            [
                "approve",
                "lp0001",
                "--yes",
                "--by-human",
                "--message",
                "maintainer approved",
                "--dir",
                self.d,
            ]
        )
        self.assertEqual(rc, 0, out)
        self.assertEqual(_status(self.repo_root, "lp0001"), "approved")

    def test_human_spec_approval_succeeds_on_both_spellings(self) -> None:
        self.create_spec(
            "20260822-lpspec-03-ls0003-spec.spec.md", "ls0003", "lpspec", "reviewed"
        )
        tail = ["--yes", "--by-human", "--message", "maintainer approved"]
        for id6, argv in (
            ("ls0001", ["specs", "set", "approved", "ls0001", *tail, "--dir", self.d]),
            (
                "ls0003",
                [
                    "specs",
                    "set",
                    "ls0003",
                    "--status",
                    "approved",
                    *tail,
                    "--dir",
                    self.d,
                ],
            ),
        ):
            with self.subTest(argv=argv[:4]):
                rc, out = _run(argv)
                self.assertEqual(rc, 0, out)
                self.assertEqual(_status(self.repo_root, id6), "approved")

    def test_automated_auto_approved_is_permitted_and_records_no_override(self) -> None:
        rc, out = _run(
            [
                "set",
                "auto-approved",
                "lp0001",
                "--yes",
                "--actor",
                AUTOMATED_ACTOR,
                "--dir",
                self.d,
            ]
        )
        self.assertEqual(rc, 0, out)
        self.assertEqual(_status(self.repo_root, "lp0001"), "auto-approved")
        self.assertNotIn(
            "lifecycle policy override", _history_text(self.repo_root, "lp0001")
        )

    def test_same_status_note_is_never_policy_evaluated(self) -> None:
        """A `--policy-deny` naming the record's CURRENT status pair cannot refuse a metadata note."""
        rc, out = _run(
            [
                "set",
                "reviewed",
                "lp0001",
                "--yes",
                "--message",
                "a metadata note",
                "--policy-deny",
                "ipd:reviewed->to-review",
                "--dir",
                self.d,
            ]
        )
        self.assertEqual(rc, 0, out)
        self.assertEqual(_status(self.repo_root, "lp0001"), "reviewed")

    def test_backlog_and_prompt_setters_succeed(self) -> None:
        rc_b, out_b = _run(
            ["backlog", "set", "parked", "lb0001", "--yes", "--dir", self.d]
        )
        self.assertEqual(rc_b, 0, out_b)
        self.assertEqual(_status(self.repo_root, "lb0001"), "parked")
        rc_p, out_p = _run(
            ["prompts", "set", "executed", "lr0001", "--yes", "--dir", self.d]
        )
        self.assertEqual(rc_p, 0, out_p)


class ContractClosedPairsRefuseAutomatedActors(_SetterCase):
    """Criterion 6: `ipd:*->approved` and `spec:*->approved` stay contract-closed; worker `spec:*->implemented` is C-8 refused."""

    def test_automated_plan_approval_is_contract_closed_even_with_policy_allow(
        self,
    ) -> None:
        before = self.plan.read_bytes()
        for extra in ([], ["--policy-allow", "ipd:*->approved"]):
            rc, out = _run(
                [
                    "set",
                    "approved",
                    "lp0001",
                    "--yes",
                    "--actor",
                    AUTOMATED_ACTOR,
                    *extra,
                    "--dir",
                    self.d,
                ]
            )
            self.assertEqual(rc, 1, out)
            self.assertIn("contract-closed", out)
            self.assertIn("ipd:reviewed->auto-approved", out)
        self.assertEqual(self.plan.read_bytes(), before)

    def test_automated_plan_approval_through_ipd_set_is_contract_closed(self) -> None:
        rc, out = _run(
            [
                "ipd",
                "set",
                "approved",
                "lp0001",
                "--yes",
                "--actor",
                AUTOMATED_ACTOR,
                "--dir",
                self.d,
            ]
        )
        self.assertEqual(rc, 1, out)
        self.assertIn("contract-closed", out)
        self.assertEqual(_status(self.repo_root, "lp0001"), "reviewed")

    def test_worker_spec_approval_is_contract_closed_on_both_spellings(self) -> None:
        support.declare_execution_role(self, "worker")
        tail = [
            "--yes",
            "--by-human",
            "--message",
            "m",
            "--policy-allow",
            "spec:*->approved",
        ]
        for argv in (
            ["specs", "set", "approved", "ls0001", *tail, "--dir", self.d],
            ["specs", "set", "ls0001", "--status", "approved", *tail, "--dir", self.d],
        ):
            with self.subTest(argv=argv[:4]):
                rc, out = _run(argv)
                self.assertEqual(rc, 1, out)
                self.assertIn("contract-closed", out)
        self.assertEqual(_status(self.repo_root, "ls0001"), "reviewed")

    def test_worker_spec_implemented_is_refused_by_c8_invariant(self) -> None:
        support.declare_execution_role(self, "worker")
        spec_path = self.create_spec(
            "20260822-lpspec-02-ls0002-spec.spec.md",
            "ls0002",
            "lpspec",
            "implementing",
        )
        self.create_plan(
            "20260822-lpset-02-lp0002-evidence.ipd.md",
            "lp0002",
            "lpset",
            "executed",
            disposition="executed",
        )
        ev = ".aw/records/plans/executed/20260822-lpset-02-lp0002-evidence.ipd.md"
        before_spec = spec_path.read_bytes()
        meta_path = self.repo_root / ".aw" / "records" / "meta" / "ls0002.jsonl"
        before_meta = meta_path.read_bytes()

        for argv in (
            [
                "specs",
                "set",
                "implemented",
                "ls0002",
                "--yes",
                "--evidence",
                ev,
                "--policy-allow",
                "spec:*->implemented",
                "--dir",
                self.d,
            ],
            [
                "specs",
                "set",
                "ls0002",
                "--status",
                "implemented",
                "--yes",
                "--evidence",
                ev,
                "--policy-allow",
                "spec:*->implemented",
                "--dir",
                self.d,
            ],
            [
                "set",
                "implemented",
                "ls0002",
                "--yes",
                "--evidence",
                ev,
                "--policy-allow",
                "spec:*->implemented",
                "--dir",
                self.d,
            ],
        ):
            with self.subTest(argv=argv[:4]):
                rc, out = _run(argv)
                self.assertEqual(rc, 1, out)
                self.assertIn("C-8", out)
                self.assertIn("AW_EXECUTION_ROLE=worker", out)
                self.assertEqual(_status(self.repo_root, "ls0002"), "implementing")
                self.assertEqual(spec_path.read_bytes(), before_spec)
                self.assertEqual(meta_path.read_bytes(), before_meta)

        rec = status_set.read_artifact_record(spec_path, self.repo_root)
        self.assertIsNotNone(rec)
        direct_args = argparse.Namespace(
            actor="aw specs",
            by_human=False,
            evidence=ev,
            message="direct worker call",
            policy_allow=["spec:*->implemented"],
            policy_deny=[],
        )
        with self.assertRaises(ValueError) as exc_ctx:
            status_set.apply_status_change(
                rec, "implemented", self.repo_root, direct_args
            )
        self.assertIn("C-8", str(exc_ctx.exception))
        self.assertIn("AW_EXECUTION_ROLE=worker", str(exc_ctx.exception))
        self.assertEqual(_status(self.repo_root, "ls0002"), "implementing")
        self.assertEqual(spec_path.read_bytes(), before_spec)
        self.assertEqual(meta_path.read_bytes(), before_meta)

        # Explicit env= kwarg on validate_transition_allowed works and overrides process env.
        ok_w, err_w = status_set.validate_transition_allowed(
            rec,
            "implemented",
            direct_args,
            self.repo_root,
            env={"AW_EXECUTION_ROLE": "worker"},
        )
        self.assertFalse(ok_w)
        self.assertIn("C-8", str(err_w))
        ok_nw, err_nw = status_set.validate_transition_allowed(
            rec, "implemented", direct_args, self.repo_root, env={}
        )
        self.assertTrue(ok_nw, err_nw)

        # Same-status note on an already-implemented spec stays allowed under worker role.
        already_impl = self.create_spec(
            "20260822-lpspec-07-ls0007-spec.spec.md",
            "ls0007",
            "lpspec",
            "implemented",
        )
        impl_rec = status_set.read_artifact_record(already_impl, self.repo_root)
        self.assertIsNotNone(impl_rec)
        note_args = argparse.Namespace(
            actor="aw specs",
            by_human=False,
            evidence=None,
            message="same-status note on implemented spec",
            policy_allow=[],
            policy_deny=[],
        )
        res_path, res_status = status_set.apply_status_change(
            impl_rec, "implemented", self.repo_root, note_args
        )
        self.assertEqual(res_status, "implemented")
        self.assertEqual(_status(self.repo_root, "ls0007"), "implemented")

    def test_automated_non_worker_spec_implemented_follows_c7_policy(self) -> None:
        support.declare_execution_role(self)
        self.create_plan(
            "20260822-lpset-02-lp0002-evidence.ipd.md",
            "lp0002",
            "lpset",
            "executed",
            disposition="executed",
        )
        ev = ".aw/records/plans/executed/20260822-lpset-02-lp0002-evidence.ipd.md"
        close_actor = "aw driver run step=spec-close"

        # 1. Default policy permits automated non-worker spec closeout.
        self.create_spec(
            "20260822-lpspec-04-ls0004-spec.spec.md",
            "ls0004",
            "lpspec",
            "implementing",
        )
        rc, out = _run(
            [
                "set",
                "implemented",
                "ls0004",
                "--yes",
                "--actor",
                close_actor,
                "--evidence",
                ev,
                "--dir",
                self.d,
            ]
        )
        self.assertEqual(rc, 0, out)
        self.assertEqual(_status(self.repo_root, "ls0004"), "implemented")

        # 2. Configured spec:*->implemented: deny refuses policy-closed; --policy-allow opens it.
        self.create_spec(
            "20260822-lpspec-05-ls0005-spec.spec.md",
            "ls0005",
            "lpspec",
            "implementing",
        )
        _write_policy(self.repo_root, {"transitions": {"spec:*->implemented": "deny"}})
        rc_ref, out_ref = _run(
            [
                "set",
                "implemented",
                "ls0005",
                "--yes",
                "--actor",
                close_actor,
                "--evidence",
                ev,
                "--dir",
                self.d,
            ]
        )
        self.assertEqual(rc_ref, 1, out_ref)
        self.assertIn("policy-closed", out_ref)
        self.assertIn("--policy-allow spec:implementing->implemented", out_ref)
        self.assertEqual(_status(self.repo_root, "ls0005"), "implementing")

        rc_open, out_open = _run(
            [
                "set",
                "implemented",
                "ls0005",
                "--yes",
                "--actor",
                close_actor,
                "--evidence",
                ev,
                "--policy-allow",
                "spec:implementing->implemented",
                "--dir",
                self.d,
            ]
        )
        self.assertEqual(rc_open, 0, out_open)
        self.assertEqual(_status(self.repo_root, "ls0005"), "implemented")

        # 3. Configured C-7: deny refuses policy-closed; --policy-allow C-7 opens it.
        self.create_spec(
            "20260822-lpspec-06-ls0006-spec.spec.md",
            "ls0006",
            "lpspec",
            "implementing",
        )
        _write_policy(self.repo_root, {"conditions": {"C-7": "deny"}})
        rc_c7_ref, out_c7_ref = _run(
            [
                "set",
                "implemented",
                "ls0006",
                "--yes",
                "--actor",
                close_actor,
                "--evidence",
                ev,
                "--dir",
                self.d,
            ]
        )
        self.assertEqual(rc_c7_ref, 1, out_c7_ref)
        self.assertIn("policy-closed", out_c7_ref)
        self.assertIn("--policy-allow C-7", out_c7_ref)
        self.assertEqual(_status(self.repo_root, "ls0006"), "implementing")

        rc_c7_open, out_c7_open = _run(
            [
                "set",
                "implemented",
                "ls0006",
                "--yes",
                "--actor",
                close_actor,
                "--evidence",
                ev,
                "--policy-allow",
                "C-7",
                "--dir",
                self.d,
            ]
        )
        self.assertEqual(rc_c7_open, 0, out_c7_open)
        self.assertEqual(_status(self.repo_root, "ls0006"), "implemented")


class PolicyClosedTransitionsRefuseAndNameTheRemedy(_SetterCase):
    """Criterion 1: a configured `deny` refuses automated callers on every setter and names the flag."""

    def test_aw_set_auto_approved_is_policy_closed(self) -> None:
        _write_policy(
            self.repo_root, {"transitions": {"ipd:reviewed->auto-approved": "deny"}}
        )
        before = self.plan.read_bytes()
        rc, out = _run(
            [
                "set",
                "auto-approved",
                "lp0001",
                "--yes",
                "--actor",
                AUTOMATED_ACTOR,
                "--dir",
                self.d,
            ]
        )
        self.assertEqual(rc, 1, out)
        self.assertIn("policy-closed", out)
        self.assertIn("--policy-allow ipd:reviewed->auto-approved", out)
        self.assertEqual(self.plan.read_bytes(), before)

    def test_policy_deny_is_not_applied_to_a_human_caller(self) -> None:
        _write_policy(
            self.repo_root, {"transitions": {"ipd:reviewed->to-review": "deny"}}
        )
        rc, out = _run(
            [
                "set",
                "to-review",
                "lp0001",
                "--yes",
                "--message",
                "back",
                "--dir",
                self.d,
            ]
        )
        self.assertEqual(rc, 0, out)
        self.assertEqual(_status(self.repo_root, "lp0001"), "to-review")

    def test_worker_backlog_and_prompt_setters_are_policy_closed(self) -> None:
        support.declare_execution_role(self, "worker")
        _write_policy(
            self.repo_root,
            {
                "transitions": {
                    "backlog:open->parked": "deny",
                    "prompt:pending->executed": "deny",
                }
            },
        )
        rc, out = _run(["backlog", "set", "parked", "lb0001", "--yes", "--dir", self.d])
        self.assertEqual(rc, 1, out)
        self.assertIn("policy-closed", out)
        self.assertEqual(_status(self.repo_root, "lb0001"), "open")
        rc, out = _run(
            ["prompts", "set", "executed", "lr0001", "--yes", "--dir", self.d]
        )
        self.assertEqual(rc, 1, out)
        self.assertIn("policy-closed", out)


class MalformedConfigRefusesExplicitly(_SetterCase):
    """Criterion 9: a malformed policy refuses every governed transition, never defaults open."""

    def test_every_setter_refuses_with_config_error(self) -> None:
        _write_policy(self.repo_root, MALFORMED_POLICY)
        cases = [
            ["set", "to-review", "lp0001", "--yes", "--message", "m", "--dir", self.d],
            [
                "specs",
                "set",
                "approved",
                "ls0001",
                "--yes",
                "--by-human",
                "--message",
                "m",
                "--dir",
                self.d,
            ],
            ["backlog", "set", "parked", "lb0001", "--yes", "--dir", self.d],
            ["prompts", "set", "executed", "lr0001", "--yes", "--dir", self.d],
        ]
        for argv in cases:
            with self.subTest(argv=argv[:3]):
                rc, out = _run(argv)
                self.assertEqual(rc, 1, out)
                self.assertIn("config-error", out)
                self.assertIn("ipd:bogus->executed", out)
        self.assertEqual(_status(self.repo_root, "lp0001"), "reviewed")
        self.assertEqual(_status(self.repo_root, "ls0001"), "reviewed")
        self.assertEqual(_status(self.repo_root, "lb0001"), "open")


class DistinguishabilityIsEnforced(_SetterCase):
    """Criterion 8: an automated caller cannot pass as a human."""

    def test_worker_passing_by_human_is_refused(self) -> None:
        support.declare_execution_role(self, "worker")
        rc, out = _run(
            [
                "set",
                "to-review",
                "lp0001",
                "--yes",
                "--by-human",
                "--message",
                "pretending",
                "--dir",
                self.d,
            ]
        )
        self.assertEqual(rc, 1, out)
        self.assertIn("invariant", out)
        self.assertIn("--by-human", out)
        self.assertEqual(_status(self.repo_root, "lp0001"), "reviewed")

    def test_worker_human_approval_is_refused(self) -> None:
        support.declare_execution_role(self, "worker")
        rc, out = _run(
            [
                "approve",
                "lp0001",
                "--yes",
                "--by-human",
                "--message",
                "pretending",
                "--dir",
                self.d,
            ]
        )
        self.assertEqual(rc, 1, out)
        self.assertEqual(_status(self.repo_root, "lp0001"), "reviewed")


def _last_transition(repo: Path, id6: str) -> dict:
    """The newest `transition` event in the record's metadata log."""
    log = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    events = [
        json.loads(line)
        for line in log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return [ev for ev in events if ev.get("op") == "transition"][-1]


class FinalizeConsultsThePolicy(unittest.TestCase):
    """V-03: `ipd_lifecycle.finalize` refuses a closed C-7 before any mutation and records an opening once."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        _init_git(self.root)
        (self.root / "agent_workflows").mkdir()
        (self.root / "tests").mkdir()
        (self.root / "agent_workflows" / "demo.py").write_text("o\n", encoding="utf-8")
        (self.root / "tests" / "test_demo.py").write_text("o\n", encoding="utf-8")
        self.plan = _write_plan(
            self.root,
            _completed_plan_text(
                plan_id="abc123",
                scope_paths="agent_workflows/demo.py, tests/test_demo.py",
            ),
            "20260824-demo-01-abc123-demo.ipd.md",
        )

    def _begin_and_work(self) -> None:
        _commit_all(self.root, "init")
        res = LC.begin(
            self.root, self.plan, AUTOMATED_ACTOR, timestamp="2026-10-01T00:00:00Z"
        )
        self.assertEqual(res.exit_code, LC.EXIT_OK, res.message)
        (self.root / "agent_workflows" / "demo.py").write_text("n\n", encoding="utf-8")
        _commit_all(self.root, "work")

    def _head(self) -> str:
        return LC._git(self.root, ["rev-parse", "HEAD"])[1].strip()

    def _finalize(self, **kw: Any) -> Any:
        return LC.finalize(
            self.root,
            self.plan,
            AUTOMATED_ACTOR,
            "exec demo",
            apply=True,
            env={},
            scope_acks={"tests/test_demo.py": "not needed"},
            **kw,
        )

    def test_closed_c7_refuses_before_mutation_then_policy_allow_opens_it_once(
        self,
    ) -> None:
        _write_policy(self.root, {"conditions": {"C-7": "deny"}})
        self._begin_and_work()
        before, head = self.plan.read_bytes(), self._head()

        refused = self._finalize()
        self.assertEqual(refused.exit_code, LC.EXIT_FINDINGS, refused.message)
        self.assertEqual(refused.findings, (LC.ROLLUP_REFUSED_POLICY,))
        self.assertIn("policy-closed", refused.message)
        self.assertIn("--policy-allow C-7", refused.message)
        self.assertTrue(self.plan.is_file())
        self.assertEqual(self.plan.read_bytes(), before)
        self.assertEqual(self._head(), head)

        opened = self._finalize(policy_allow=["C-7"])
        self.assertEqual(opened.exit_code, LC.EXIT_OK, opened.message)
        body = LC._git(self.root, ["log", "-1", "--format=%B"])[1]
        self.assertEqual(
            body.count("[lifecycle policy override: --policy-allow C-7]"), 1, body
        )
        event = _last_transition(self.root, "abc123")
        self.assertEqual(event["to"], "executed")
        self.assertEqual(event.get("overrides"), ["policy-allow"])

    def test_default_policy_records_no_override_and_finalizes(self) -> None:
        self._begin_and_work()
        res = self._finalize(policy_allow=["C-7"])
        self.assertEqual(res.exit_code, LC.EXIT_OK, res.message)
        body = LC._git(self.root, ["log", "-1", "--format=%B"])[1]
        self.assertNotIn("lifecycle policy override", body)
        event = _last_transition(self.root, "abc123")
        self.assertEqual(event["to"], "executed")
        self.assertNotIn("overrides", event)

    def test_malformed_config_refuses_finalize(self) -> None:
        _write_policy(self.root, MALFORMED_POLICY)
        self._begin_and_work()
        res = self._finalize()
        self.assertEqual(res.exit_code, LC.EXIT_FINDINGS, res.message)
        self.assertIn("config-error", res.message)
        self.assertTrue(self.plan.is_file())

    def test_policy_deny_c7_tightens_and_beats_policy_allow(self) -> None:
        self._begin_and_work()
        res = self._finalize(policy_allow=["C-7"], policy_deny=["C-7"])
        self.assertEqual(res.exit_code, LC.EXIT_FINDINGS, res.message)
        self.assertIn("--policy-deny C-7", res.message)
        self.assertTrue(self.plan.is_file())

    def test_the_c4_invariant_is_not_opened_by_policy_allow(self) -> None:
        """No begin receipt: C-4 refuses whatever `--policy-allow` says."""
        _commit_all(self.root, "init")
        res = self._finalize(policy_allow=["C-4"])
        self.assertNotEqual(res.exit_code, LC.EXIT_OK, res.message)
        self.assertTrue(self.plan.is_file())


class RollupConsultsThePolicy(RollupTransitionCase):
    """V-03: the Order-0 rollup shares the gate and refuses with `ROLLUP_REFUSED_POLICY`."""

    def test_closed_c7_refuses_the_rollup_in_the_dry_run_and_at_apply(self) -> None:
        orch = self.make_set("lprol", [("aaa111", 1, "executed", "executed")])
        _write_policy(self.root, {"conditions": {"C-7": "deny"}})
        before = orch.read_bytes()
        for apply in (False, True):
            res = self.retire(orch, "lprol", apply=apply)
            self.assertEqual(res.exit_code, LC.EXIT_FINDINGS, res.message)
            self.assertIn(LC.ROLLUP_REFUSED_POLICY, res.findings)
        self.assertTrue(orch.is_file())
        self.assertEqual(orch.read_bytes(), before)

    def test_policy_allow_opens_the_rollup_and_is_recorded(self) -> None:
        orch = self.make_set("lpopen", [("aaa111", 1, "executed", "executed")])
        _write_policy(self.root, {"conditions": {"C-7": "deny"}})
        res = self.retire(orch, "lpopen", apply=True, policy_allow=["C-7"])
        self.assertEqual(res.exit_code, LC.EXIT_OK, f"{res.message} {res.findings}")
        self.assertFalse(orch.is_file())
        self.assertIn(
            "[lifecycle policy override: --policy-allow C-7]",
            res.evidence["history_message"],
        )
        event = _last_transition(self.root, "orc000")
        self.assertEqual(event["to"], "executed")
        self.assertEqual(event.get("overrides"), ["policy-allow"])

    @pytest.mark.core
    def test_the_gate_is_declared_shared_and_the_omitted_set_is_unchanged(self) -> None:
        self.assertIn("lifecycle-policy", LC.ROLLUP_SHARED_GATES)
        self.assertNotIn("lifecycle-policy", LC.ROLLUP_OMITTED_GATES)
        self.assertEqual(len(LC.ROLLUP_OMITTED_GATES), 3)


@pytest.mark.core
class BlockingCloseHonorsThePolicy(unittest.TestCase):
    """V-04: the C-6 warned branches upgrade to refusals; `->done` stays fail-closed."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / ".aw" / "config").mkdir(parents=True)
        self.item = Path(
            RecordBuilder(self.root).backlog(
                id6="bk0001",
                status="open",
                disposition="open",
                priority="high",
                blocks_release="next",
            )
        )

    def _verdict(self, target: str, **kw: Any) -> check_engine.CloseVerdict:
        return check_engine.evaluate_blocking_close(self.root, self.item, target, **kw)

    def test_default_policy_keeps_the_parked_warning_for_old_and_new_callers(
        self,
    ) -> None:
        for kw in ({}, {"actor": "aw backlog"}, {"actor": AUTOMATED_ACTOR}):
            with self.subTest(kw=kw):
                v = self._verdict("parked", **kw)
                self.assertTrue(v.legitimate)
                self.assertEqual(v.severity, "warn")

    def test_configured_c6_deny_refuses_an_automated_parking(self) -> None:
        _write_policy(self.root, {"conditions": {"C-6": "deny"}})
        v = self._verdict("parked", actor=AUTOMATED_ACTOR)
        self.assertFalse(v.legitimate)
        self.assertEqual(v.severity, "error")
        self.assertEqual(v.rule, check_engine.LIFECYCLE_POLICY_CLOSE_RULE)
        self.assertIn("--policy-allow C-6", " ".join(v.fixes))
        opened = self._verdict(
            "parked",
            actor=AUTOMATED_ACTOR,
            policy_override=lp.PolicyOverride(allow=("C-6",)),
        )
        self.assertTrue(opened.legitimate)
        self.assertEqual(opened.severity, "warn")

    def test_policy_deny_c6_tightens_for_a_human_caller(self) -> None:
        v = self._verdict(
            "parked",
            actor="aw backlog",
            policy_override=lp.PolicyOverride(deny=("C-6",)),
        )
        self.assertFalse(v.legitimate)
        self.assertEqual(v.severity, "error")

    def test_done_stays_fail_closed_whatever_the_override(self) -> None:
        v = self._verdict(
            "done",
            actor=AUTOMATED_ACTOR,
            policy_override=lp.PolicyOverride(allow=("C-6",)),
        )
        self.assertFalse(v.legitimate)
        self.assertEqual(v.severity, "error")


class CheckReportsMalformedPolicyConfig(unittest.TestCase):
    """V-04 / Criterion 9: `aw check all` reports a malformed policy and is clean when valid or absent."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / ".aw" / "records" / "plans" / "pending").mkdir(parents=True)

    def _check(self) -> tuple[int, dict]:
        rc, out = _run(["check", "all", "--agent", "--dir", str(self.root)])
        return rc, json.loads(out.strip().splitlines()[-1])

    @pytest.mark.core
    def test_the_rule_is_registered_as_an_error(self) -> None:
        self.assertEqual(
            check_engine.rule_spec("check.lifecycle-policy-config-invalid").severity,
            "error",
        )

    def test_malformed_config_fails_the_check_with_one_finding_per_error(self) -> None:
        _write_policy(self.root, MALFORMED_POLICY)
        drift = check_engine.check_lifecycle_automation_policy_config(self.root)
        self.assertEqual(len(drift), 2)
        rc, record = self._check()
        self.assertEqual(rc, 1, record)
        rules = [d["rule"] for d in record.get("diagnostics", [])]
        self.assertEqual(
            rules.count("check.lifecycle-policy-config-invalid"), 2, record
        )

    def test_valid_and_absent_config_pass(self) -> None:
        rc, record = self._check()
        self.assertEqual(rc, 0, record)
        _write_policy(
            self.root,
            {
                "transitions": {"ipd:reviewed->auto-approved": "deny"},
                "conditions": {"C-7": "deny"},
            },
        )
        self.assertEqual(
            check_engine.check_lifecycle_automation_policy_config(self.root), []
        )
        rc, record = self._check()
        self.assertEqual(rc, 0, record)


if __name__ == "__main__":
    unittest.main()
