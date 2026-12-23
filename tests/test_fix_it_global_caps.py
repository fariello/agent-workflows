"""Tests for global fix-it turn caps per artifact, per Set, and per run.

Backlog 99het-sut27, IPD 99sak-diy81.
"""

from __future__ import annotations

import atexit
import json
import os
import pathlib
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from typing import Any
from unittest import mock

from agent_workflows import render_stream, runner_shared
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests import support
from tests.record_builder import RecordBuilder

BOTH = ("oc_runipd", "agy_runipd")
_MODULES = {
    "oc_runipd": oc_runipd,
    "agy_runipd": agy_runipd,
    "runner_shared": runner_shared,
}


def _make_script(path: pathlib.Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    st = os.stat(path)
    os.chmod(path, st.st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)


class TestFrozenFixItCaps(unittest.TestCase):
    """Unit tests for frozen_fix_it_caps (E-02 / V-02)."""

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def test_frozen_caps_defaults(self) -> None:
        """frozen_fix_it_caps({'options': {}}) returns default caps."""
        state = {"options": {}}
        caps = runner_shared.frozen_fix_it_caps(state)
        from agent_workflows import config

        self.assertEqual(caps, config.FIX_IT_CAPS_DEFAULTS)
        self.assertEqual(caps["per_artifact"], 20)
        self.assertEqual(caps["per_set_floor"], 20)
        self.assertEqual(caps["per_set_per_member"], 15)
        self.assertEqual(caps["per_run_floor"], 40)
        self.assertEqual(caps["per_run_per_artifact"], 10)

    def test_frozen_caps_resume_keeps_frozen_values(self) -> None:
        """Frozen caps from options.fix_it_caps are preserved on resume."""
        frozen_vals = {
            "per_artifact": 5,
            "per_set_floor": 10,
            "per_set_per_member": 8,
            "per_run_floor": 25,
            "per_run_per_artifact": 4,
        }
        state = {"options": {"fix_it_caps": dict(frozen_vals)}}
        caps = runner_shared.frozen_fix_it_caps(state)
        self.assertEqual(caps, frozen_vals)

    def test_initialize_run_core_freezes_fix_it_caps(self) -> None:
        """initialize_run_core freezes resolved caps into state['options']['fix_it_caps']."""
        import argparse

        with tempfile.TemporaryDirectory() as td:
            repo = support.clone_template_git_repo(pathlib.Path(td), with_commit=False)
            cfg_dir = repo / ".aw" / "config"
            cfg_dir.mkdir(parents=True, exist_ok=True)
            (cfg_dir / "project.json").write_text(
                json.dumps(
                    {
                        "metadata_schema": 2,
                        "run": {"fix_it_caps": {"per_artifact": 7}},
                    }
                ),
                encoding="utf-8",
            )
            RecordBuilder(repo).plan(
                id6="tst001",
                title="Sample plan",
                when="2026-10-03",
                set="test",
                order=1,
                slug="sample",
                status="approved",
                scope_paths="src/demo.txt",
                item_dependencies="none",
                priority="medium",
                work_kind="chore",
                author="test",
                approval="2026-10-03, human: approved",
                readiness="go-pending-approval",
                disposition="pending",
            )
            c_env = support.clean_git_env()
            subprocess.run(
                ["git", "add", "-A"],
                cwd=repo,
                env=c_env,
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["git", "commit", "-qm", "initial"],
                cwd=repo,
                env=c_env,
                check=True,
                capture_output=True,
            )

            args = argparse.Namespace(
                repo=str(repo),
                selectors=["all"],
                full_auto=False,
                output_mode="clean",
                verbosity=0,
                stall_timeout=600.0,
                session=None,
                self_finalize=True,
                isolate_worktree=True,
                max_items_per_session=4,
                prepare_only=True,
                action=None,
                run_id="run-test-caps-freeze",
                manifest=None,
                runbook=None,
                types=None,
                allow_mixed=False,
                allow_drafts=False,
                allow_unverifiable=False,
                allow_dirty_base=False,
                allow_concurrent_driver=False,
                allow_uncovered_orchestrator_work=False,
                retry_budget=None,
                integration_retry_limit=None,
                on_integration_blocked=None,
                on_conflict=None,
            )
            run_dir = runner_shared.initialize_run_core(
                args,
                host="oc",
                driver_path=pathlib.Path(__file__),
                host_options={},
                labels=runner_shared.OC_HOST_LABELS,
                expand_selectors_fn=lambda manifest, selectors, **kw: ["tst001"],
                enforce_dependency_preflight_fn=lambda *a, **kw: None,
                announce_run_order_fn=lambda rdir, st: None,
                run_order_rationale_fn=lambda queue, sel: "test rationale",
                write_report_fn=lambda rdir, st: None,
            )
            state = runner_shared.load_json(run_dir / "state.json")
            self.assertIn("fix_it_caps", state["options"])
            self.assertEqual(state["options"]["fix_it_caps"]["per_artifact"], 7)
            self.assertEqual(state["options"]["fix_it_caps"]["per_set_floor"], 20)


class TestFixItTurnsSpent(unittest.TestCase):
    """Unit tests for fix_it_turns_spent and counter accumulation (E-03 / V-03)."""

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def test_fix_it_turns_spent_sums_all_13_keys(self) -> None:
        """fix_it_turns_spent sums across all 13 active fix-it retry count keys."""
        item: dict[str, int] = {}
        for key in runner_shared.FIX_IT_COUNT_KEYS:
            item[key] = 1
        self.assertEqual(
            runner_shared.fix_it_turns_spent(item),
            len(runner_shared.FIX_IT_COUNT_KEYS),
        )

    def test_fix_it_turns_spent_mixed_item(self) -> None:
        """fix_it_turns_spent returns 4 for mixed item including gate-answer re-run."""
        item = {
            runner_shared.HOOK_FINALIZE_RETRY_COUNT_KEY: 1,
            runner_shared.MERGE_CONFLICT_RETRY_COUNT_KEY: 1,
            runner_shared.GATE_ANSWER_RETRY_COUNT_KEY: 2,
        }
        self.assertEqual(runner_shared.fix_it_turns_spent(item), 4)

    def test_gate_answer_accumulates_in_retry_attempts(self) -> None:
        """Successive gate answers accumulate into GATE_ANSWER_RETRY_COUNT_KEY rather than overwrite."""
        item: dict[str, int] = {}
        # First gate answer outcome with 1 attempt
        item[runner_shared.GATE_ANSWER_RETRY_COUNT_KEY] = (
            item.get(runner_shared.GATE_ANSWER_RETRY_COUNT_KEY, 0) + 1
        )
        self.assertEqual(item[runner_shared.GATE_ANSWER_RETRY_COUNT_KEY], 1)
        # Second gate answer outcome with 2 attempts
        item[runner_shared.GATE_ANSWER_RETRY_COUNT_KEY] = (
            item.get(runner_shared.GATE_ANSWER_RETRY_COUNT_KEY, 0) + 2
        )
        self.assertEqual(item[runner_shared.GATE_ANSWER_RETRY_COUNT_KEY], 3)


class TestFixItCapLimits(unittest.TestCase):
    """Unit tests for fix_it_cap_limits (E-03 / V-03)."""

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def test_limits_3_members_5_items(self) -> None:
        """3 Set members out of 5 total items yields limits (20, 45, 50)."""
        queue = [
            {"id6": "art001", "setid": "setA", "action": "execute"},
            {"id6": "art002", "setid": "setA", "action": "execute"},
            {"id6": "art003", "setid": "setA", "action": "execute"},
            {"id6": "art004", "setid": "setB", "action": "execute"},
            {"id6": "art005", "setid": "setC", "action": "execute"},
        ]
        state = {"queue": queue, "options": {}}
        limits = runner_shared.fix_it_cap_limits(queue[0], state)
        self.assertEqual(limits, (20, 45, 50))

    def test_limits_1_member_2_items(self) -> None:
        """1 Set member out of 2 total items yields limits (20, 20, 40)."""
        queue = [
            {"id6": "art001", "setid": "setA", "action": "execute"},
            {"id6": "art002", "setid": "setB", "action": "execute"},
        ]
        state = {"queue": queue, "options": {}}
        limits = runner_shared.fix_it_cap_limits(queue[0], state)
        self.assertEqual(limits, (20, 20, 40))

    def test_limits_excludes_action_skip(self) -> None:
        """action == 'skip' entries are excluded from Set member and run size counts."""
        queue = [
            {"id6": "art001", "setid": "setA", "action": "execute"},
            {"id6": "art002", "setid": "setA", "action": "skip"},
            {"id6": "art003", "setid": "setB", "action": "execute"},
        ]
        state = {"queue": queue, "options": {}}
        limits = runner_shared.fix_it_cap_limits(queue[0], state)
        self.assertEqual(limits, (20, 20, 40))

    def test_limits_no_setid(self) -> None:
        """Item without setid has per_set_limit of None."""
        queue = [{"id6": "art001", "action": "execute"}]
        state = {"queue": queue, "options": {}}
        limits = runner_shared.fix_it_cap_limits(queue[0], state)
        self.assertEqual(limits, (20, None, 40))


class TestFixItCapDecision(unittest.TestCase):
    """Unit tests for fix_it_cap_decision (E-04 / V-04)."""

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def test_cap_decision_per_artifact(self) -> None:
        """Artifact cap reached returns cap='per-artifact', reached=True, with reason."""
        item = {
            "id6": "art001",
            "setid": "setA",
            runner_shared.TURN_RETRY_COUNT_KEY: 20,
        }
        state = {
            "queue": [item],
            "options": {
                "fix_it_caps": {
                    "per_artifact": 20,
                    "per_set_floor": 30,
                    "per_set_per_member": 30,
                    "per_run_floor": 50,
                    "per_run_per_artifact": 50,
                }
            },
        }
        dec = runner_shared.fix_it_cap_decision(item, state)
        self.assertTrue(dec.reached)
        self.assertEqual(dec.cap, "per-artifact")
        self.assertEqual(dec.limit, 20)
        self.assertEqual(dec.spent, 20)
        self.assertIn("run.fix_it_caps.per_artifact", dec.reason)
        self.assertIn("global fix-it cap reached", dec.reason)

    def test_cap_decision_per_set(self) -> None:
        """Set cap reached returns cap='per-set', reached=True, with reason."""
        item1 = {
            "id6": "art001",
            "setid": "setA",
            runner_shared.TURN_RETRY_COUNT_KEY: 10,
        }
        item2 = {
            "id6": "art002",
            "setid": "setA",
            runner_shared.TURN_RETRY_COUNT_KEY: 10,
        }
        state = {
            "queue": [item1, item2],
            "options": {
                "fix_it_caps": {
                    "per_artifact": 20,
                    "per_set_floor": 20,
                    "per_set_per_member": 10,
                    "per_run_floor": 50,
                    "per_run_per_artifact": 50,
                }
            },
        }
        # item2 has spent 10 of 20 artifact turns, but setA has spent 20 of 20
        dec = runner_shared.fix_it_cap_decision(item2, state)
        self.assertTrue(dec.reached)
        self.assertEqual(dec.cap, "per-set")
        self.assertEqual(dec.limit, 20)
        self.assertEqual(dec.spent, 20)
        self.assertIn("run.fix_it_caps.per_set_floor", dec.reason)
        self.assertIn("global fix-it cap reached", dec.reason)

    def test_cap_decision_per_run(self) -> None:
        """Run cap reached returns cap='per-run', reached=True, with reason."""
        item1 = {
            "id6": "art001",
            "setid": "setA",
            runner_shared.TURN_RETRY_COUNT_KEY: 15,
        }
        item2 = {
            "id6": "art002",
            "setid": "setB",
            runner_shared.TURN_RETRY_COUNT_KEY: 15,
        }
        state = {
            "queue": [item1, item2],
            "options": {
                "fix_it_caps": {
                    "per_artifact": 20,
                    "per_set_floor": 20,
                    "per_set_per_member": 20,
                    "per_run_floor": 30,
                    "per_run_per_artifact": 10,
                }
            },
        }
        # item2: art spent 15 of 20, setB spent 15 of 20, but run spent 30 of 30
        dec = runner_shared.fix_it_cap_decision(item2, state)
        self.assertTrue(dec.reached)
        self.assertEqual(dec.cap, "per-run")
        self.assertEqual(dec.limit, 30)
        self.assertEqual(dec.spent, 30)
        self.assertIn("run.fix_it_caps.per_run_floor", dec.reason)
        self.assertIn("global fix-it cap reached", dec.reason)

    def test_cap_decision_not_reached(self) -> None:
        """Spend strictly below all limits returns reached=False, cap=''."""
        item = {"id6": "art001", "setid": "setA", runner_shared.TURN_RETRY_COUNT_KEY: 1}
        state = {"queue": [item], "options": {}}
        dec = runner_shared.fix_it_cap_decision(item, state)
        self.assertFalse(dec.reached)
        self.assertEqual(dec.cap, "")
        self.assertEqual(dec.reason, "")

    def test_cap_decision_cap_0(self) -> None:
        """Cap limit 0 with spent 0 immediately triggers cap reached."""
        item = {"id6": "art001", "setid": "setA"}
        state = {
            "queue": [item],
            "options": {
                "fix_it_caps": {
                    "per_artifact": 0,
                    "per_set_floor": 0,
                    "per_set_per_member": 0,
                    "per_run_floor": 0,
                    "per_run_per_artifact": 0,
                }
            },
        }
        dec = runner_shared.fix_it_cap_decision(item, state)
        self.assertTrue(dec.reached)
        self.assertEqual(dec.limit, 0)
        self.assertEqual(dec.spent, 0)


class TestSixDecidersCapIntegration(unittest.TestCase):
    """Unit tests for all six deciders under cap reached vs not reached (E-05 / V-05)."""

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def _reached_state(self, item: dict) -> dict:
        return {
            "queue": [item],
            "options": {
                "retry_budget": 5,
                "fix_it_caps": {
                    "per_artifact": 1,
                    "per_set_floor": 10,
                    "per_set_per_member": 10,
                    "per_run_floor": 20,
                    "per_run_per_artifact": 10,
                },
            },
        }

    def _unreached_state(self, item: dict) -> dict:
        return {
            "queue": [item],
            "options": {
                "retry_budget": 5,
                "fix_it_caps": {
                    "per_artifact": 20,
                    "per_set_floor": 20,
                    "per_set_per_member": 15,
                    "per_run_floor": 40,
                    "per_run_per_artifact": 10,
                },
            },
        }

    def test_finalize_retry_decision(self) -> None:
        """finalize_retry_decision respects cap when reached and retryable."""
        fin_msg = f"{runner_shared.RETRYABLE_HOOK_FINALIZE_SUMMARY} {runner_shared.RETRYABLE_HOOK_FINALIZE_HOOKS_RAN} HOOK_FAIL: error"
        # 1. Cap reached: exhausted=True, retry=False, cap.reached=True
        item_reached = {
            "id6": "art001",
            "setid": "setA",
            runner_shared.HOOK_FINALIZE_RETRY_COUNT_KEY: 1,
        }
        state_reached = self._reached_state(item_reached)
        dec_reached = runner_shared.finalize_retry_decision(
            item_reached, state_reached, fin_msg
        )
        self.assertFalse(dec_reached.retry)
        self.assertTrue(dec_reached.exhausted)
        self.assertIsNotNone(dec_reached.cap)
        self.assertTrue(dec_reached.cap.reached)
        self.assertIn("global fix-it cap reached", dec_reached.reason)

        # 2. Cap not reached: retry=True, exhausted=False
        item_ok = {
            "id6": "art001",
            "setid": "setA",
            runner_shared.HOOK_FINALIZE_RETRY_COUNT_KEY: 1,
        }
        state_ok = self._unreached_state(item_ok)
        dec_ok = runner_shared.finalize_retry_decision(item_ok, state_ok, fin_msg)
        self.assertTrue(dec_ok.retry)
        self.assertFalse(dec_ok.exhausted)

        # 3. Non-retryable refusal remains non-retryable even with cap reached
        dec_non = runner_shared.finalize_retry_decision(
            item_reached, state_reached, "unrecognized unretryable error"
        )
        self.assertFalse(dec_non.retry)
        self.assertFalse(dec_non.exhausted)

    def test_turn_retry_decision(self) -> None:
        """turn_retry_decision respects cap when reached and retryable."""
        item_reached = {
            "id6": "art001",
            "setid": "setA",
            runner_shared.TURN_RETRY_COUNT_KEY: 1,
        }
        state_reached = self._reached_state(item_reached)
        # retryable disposition e.g. "failed-safely"
        dec_reached = runner_shared.turn_retry_decision(
            item_reached, state_reached, "failed-safely", attempt_no=2
        )
        self.assertFalse(dec_reached.retry)
        self.assertTrue(dec_reached.exhausted)
        self.assertIsNotNone(dec_reached.cap)
        self.assertTrue(dec_reached.cap.reached)
        self.assertIn("global fix-it cap reached", dec_reached.reason)

        item_ok = {
            "id6": "art001",
            "setid": "setA",
            runner_shared.TURN_RETRY_COUNT_KEY: 1,
        }
        state_ok = self._unreached_state(item_ok)
        dec_ok = runner_shared.turn_retry_decision(
            item_ok, state_ok, "failed-safely", attempt_no=2
        )
        self.assertTrue(dec_ok.retry)
        self.assertFalse(dec_ok.exhausted)

        # Non-retryable disposition
        dec_non = runner_shared.turn_retry_decision(
            item_reached, state_reached, "executed", attempt_no=2
        )
        self.assertFalse(dec_non.retry)
        self.assertFalse(dec_non.exhausted)

    def test_zero_work_retry_decision(self) -> None:
        """zero_work_retry_decision respects cap when reached and retryable."""
        item_reached = {
            "id6": "art001",
            "setid": "setA",
            runner_shared.ZERO_WORK_RETRY_COUNT_KEY: 1,
        }
        state_reached = self._reached_state(item_reached)
        verdict_retryable = runner_shared.ZeroWorkVerdict(
            attempted_nothing=True,
            proven=True,
            reason="zero work",
            facts={},
            truncated=False,
        )
        dec_reached = runner_shared.zero_work_retry_decision(
            item_reached, state_reached, verdict_retryable
        )
        self.assertFalse(dec_reached.retry)
        self.assertTrue(dec_reached.exhausted)
        self.assertIsNotNone(dec_reached.cap)
        self.assertTrue(dec_reached.cap.reached)
        self.assertIn("global fix-it cap reached", dec_reached.reason)

        item_ok = {
            "id6": "art001",
            "setid": "setA",
            runner_shared.ZERO_WORK_RETRY_COUNT_KEY: 1,
        }
        state_ok = self._unreached_state(item_ok)
        dec_ok = runner_shared.zero_work_retry_decision(
            item_ok, state_ok, verdict_retryable
        )
        self.assertTrue(dec_ok.retry)
        self.assertFalse(dec_ok.exhausted)

        # Non-retryable verdict (attempted_nothing=False)
        verdict_non = runner_shared.ZeroWorkVerdict(
            attempted_nothing=False,
            proven=True,
            reason="work done",
            facts={},
            truncated=False,
        )
        dec_non = runner_shared.zero_work_retry_decision(
            item_reached, state_reached, verdict_non
        )
        self.assertFalse(dec_non.retry)
        self.assertFalse(dec_non.exhausted)

    def test_verification_retry_decision(self) -> None:
        """verification_retry_decision respects cap when reached and retryable."""
        item_reached = {
            "id6": "art001",
            "setid": "setA",
            runner_shared.VERIFICATION_RETRY_COUNT_KEY: 1,
        }
        state_reached = self._reached_state(item_reached)
        dec_reached = runner_shared.verification_retry_decision(
            item_reached,
            state_reached,
            runner_shared.VERIFY_REFUSAL_CODE_UNEVIDENCED,
            None,
            attempt_no=2,
        )
        self.assertFalse(dec_reached.retry)
        self.assertTrue(dec_reached.exhausted)
        self.assertIsNotNone(dec_reached.cap)
        self.assertTrue(dec_reached.cap.reached)
        self.assertIn("global fix-it cap reached", dec_reached.reason)

        item_ok = {
            "id6": "art001",
            "setid": "setA",
            runner_shared.VERIFICATION_RETRY_COUNT_KEY: 1,
        }
        state_ok = self._unreached_state(item_ok)
        dec_ok = runner_shared.verification_retry_decision(
            item_ok,
            state_ok,
            runner_shared.VERIFY_REFUSAL_CODE_UNEVIDENCED,
            None,
            attempt_no=2,
        )
        self.assertTrue(dec_ok.retry)
        self.assertFalse(dec_ok.exhausted)

        # Non-retryable refusal code (e.g. BLOCKED)
        dec_non = runner_shared.verification_retry_decision(
            item_reached, state_reached, "BLOCKED", None, attempt_no=2
        )
        self.assertFalse(dec_non.retry)
        self.assertFalse(dec_non.exhausted)

    def test_production_set_retry_decision(self) -> None:
        """production_set_retry_decision respects cap when reached and retryable."""
        item_reached = {
            "id6": "art001",
            "setid": "setA",
            runner_shared.PRODUCTION_SET_RETRY_COUNT_KEY: 1,
        }
        state_reached = self._reached_state(item_reached)
        findings = [("BACKLOG-GRADUATE-SET", "orc001", "orchestrator not ready")]
        dec_reached = runner_shared.production_set_retry_decision(
            item_reached, state_reached, findings, attempt_no=2
        )
        self.assertFalse(dec_reached.retry)
        self.assertTrue(dec_reached.exhausted)
        self.assertIsNotNone(dec_reached.cap)
        self.assertTrue(dec_reached.cap.reached)
        self.assertIn("global fix-it cap reached", dec_reached.reason)

        item_ok = {
            "id6": "art001",
            "setid": "setA",
            runner_shared.PRODUCTION_SET_RETRY_COUNT_KEY: 1,
        }
        state_ok = self._unreached_state(item_ok)
        dec_ok = runner_shared.production_set_retry_decision(
            item_ok, state_ok, findings, attempt_no=2
        )
        self.assertTrue(dec_ok.retry)
        self.assertFalse(dec_ok.exhausted)

        # Non-retryable findings
        non_findings = [("OTHER-ERROR", "orc001", "not retryable")]
        dec_non = runner_shared.production_set_retry_decision(
            item_reached, state_reached, non_findings, attempt_no=2
        )
        self.assertFalse(dec_non.retry)
        self.assertFalse(dec_non.exhausted)

    def test_review_orchestrator_retry_decision(self) -> None:
        """review_orchestrator_retry_decision respects cap when reached."""
        item_reached = {
            "id6": "art001",
            "setid": "setA",
            runner_shared.REVIEW_ORCHESTRATOR_RETRY_COUNT_KEY: 1,
        }
        state_reached = self._reached_state(item_reached)
        dec_reached = runner_shared.review_orchestrator_retry_decision(
            item_reached, state_reached, attempt_no=2
        )
        self.assertFalse(dec_reached.retry)
        self.assertTrue(dec_reached.exhausted)
        self.assertIsNotNone(dec_reached.cap)
        self.assertTrue(dec_reached.cap.reached)
        self.assertIn("global fix-it cap reached", dec_reached.reason)

        item_ok = {
            "id6": "art001",
            "setid": "setA",
            runner_shared.REVIEW_ORCHESTRATOR_RETRY_COUNT_KEY: 1,
        }
        state_ok = self._unreached_state(item_ok)
        dec_ok = runner_shared.review_orchestrator_retry_decision(
            item_ok, state_ok, attempt_no=2
        )
        self.assertTrue(dec_ok.retry)
        self.assertFalse(dec_ok.exhausted)


class TestPerformGateAnswerCap(unittest.TestCase):
    """Test perform_gate_answer when cap is reached (E-06 / V-06)."""

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def test_perform_gate_answer_cap_reached(self) -> None:
        """perform_gate_answer stops re-run when cap_reached callback returns True."""
        failing = runner_shared.SuiteCheckResult(
            passing=False,
            exit_code=1,
            summary="1 failed",
            reason="failed tests",
            cwd=tempfile.gettempdir(),
            timeout_seconds=60.0,
            elapsed_seconds=0.1,
            failures=("test failed",),
        )
        with tempfile.TemporaryDirectory() as td:
            outcome_file = pathlib.Path(td) / "outcome.json"
            outcome_file.write_text(
                json.dumps(
                    {
                        runner_shared.GATE_ANSWER_KEY: {
                            "answer": "fixed",
                            "reason": "fixing",
                        }
                    }
                ),
                encoding="utf-8",
            )
            rerun_calls = 0

            def dummy_rerun():
                nonlocal rerun_calls
                rerun_calls += 1
                return failing

            outcome = runner_shared.perform_gate_answer(
                suite_result=failing,
                ask=lambda p: None,
                outcome_path=str(outcome_file),
                rerun_suite=dummy_rerun,
                retry_budget=2,
                cap_reached=lambda attempts: True,
            )
            self.assertFalse(outcome.release)
            self.assertIsNotNone(outcome.cap)
            self.assertTrue(outcome.cap.reached)
            self.assertEqual(rerun_calls, 0)


_GIT_TRANSIENT_IGNORE = shutil.ignore_patterns(
    "maintenance.lock", "gc.pid", "auto-gc.pid"
)
_CAPS_FIXTURE_TEMPLATES: dict[
    tuple[str, str, tuple[tuple[str, str], ...]], tuple[pathlib.Path, tuple[str, ...]]
] = {}


def _get_caps_fixture_template(
    id6: str,
    setid: str,
    extra_plans: tuple[tuple[str, str], ...] = (),
) -> tuple[pathlib.Path, tuple[str, ...]]:
    """Build one per-worker committed base fixture repo keyed by (id6, setid, extra_plans)."""
    key = (id6, setid, extra_plans)
    cached = _CAPS_FIXTURE_TEMPLATES.get(key)
    if cached is not None and (cached[0] / ".git").is_dir():
        return cached

    tmp_root = pathlib.Path(tempfile.mkdtemp(prefix=f"aw-caps-tpl-{id6}-"))
    atexit.register(shutil.rmtree, str(tmp_root), ignore_errors=True)
    tpl = support.clone_template_git_repo(tmp_root / "repo", with_commit=False)
    (tpl / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n", encoding="utf-8"
    )
    (tpl / "base.txt").write_text("base\n", encoding="utf-8")

    plan_rels: list[str] = []
    first_plan = TestEndToEndGlobalCaps._create_caps_plan(tpl, id6, setid)
    plan_rels.append(str(first_plan.relative_to(tpl)))
    for extra_id6, extra_setid in extra_plans:
        extra_plan = TestEndToEndGlobalCaps._create_caps_plan(
            tpl, extra_id6, extra_setid
        )
        plan_rels.append(str(extra_plan.relative_to(tpl)))

    c_env = support.clean_git_env()
    subprocess.run(
        ["git", "add", "-A"], cwd=tpl, env=c_env, check=True, capture_output=True
    )
    subprocess.run(
        ["git", "commit", "-qm", "initial"],
        cwd=tpl,
        env=c_env,
        check=True,
        capture_output=True,
    )
    entry = (tpl, tuple(plan_rels))
    _CAPS_FIXTURE_TEMPLATES[key] = entry
    return entry


class TestEndToEndGlobalCaps(unittest.TestCase):
    """End-to-end tests driving execute_item across BOTH hosts (oc_runipd and agy_runipd) (E-10 / V-07)."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        baseline_patcher = mock.patch.object(
            runner_shared,
            "start_suite_baseline",
            return_value=(
                None,
                runner_shared.suite_baseline_absent(
                    "disabled in unit fixture", base_commit=""
                ),
            ),
        )
        baseline_patcher.start()
        self.addCleanup(baseline_patcher.stop)

        inproc_cm = support.inproc_pinned_cli()
        inproc_cm.__enter__()
        self.addCleanup(inproc_cm.__exit__, None, None, None)

    @staticmethod
    def _create_caps_plan(repo: pathlib.Path, id6: str, setid: str) -> pathlib.Path:
        body = (
            "## Goal\n\n"
            "Demo goal sentence.\n\n"
            "## Detailed Implementation Checklist (TODO)\n\n"
            "Execution-state rule: mark an `E-*` item complete only after performing the action. "
            "That mark is not validation.\n\n"
            "### Task group 1: demo\n\n"
            "- [x] E-01 Create the demo file.\n"
            "  - Depends on: none\n"
            "  - Expected outcome: the demo file exists.\n"
            "  - Execution state: performed\n\n"
            "## Project conventions discovered (Step 0)\n\n"
            "- demo convention.\n\n"
            "## Findings\n\n"
            "demo findings.\n\n"
            "## Proposed changes (ordered, validatable)\n\n"
            "1. src/demo.txt: create it.\n\n"
            "## Deferred / out of scope (with reason)\n\n"
            "none.\n\n"
            "## Scope check\n\n"
            "- Over-scope: none.\n"
            "- Under-scope: none.\n\n"
            "## Required tests / validation\n\n"
            "Manual check that src/demo.txt exists.\n\n"
            "## Spec / documentation sync\n\n"
            "N/A: demo only.\n\n"
            "## Open questions\n\n"
            "None.\n\n"
            "## Validation and cross-check (verify before reporting done)\n\n"
            "Validation-state rule: inspect evidence in a separate pass.\n\n"
            "- [x] V-01 validates E-01\n"
            "  - Required evidence: src/demo.txt present.\n"
            "  - Observed evidence: src/demo.txt present.\n"
            "  - Result: pass\n\n"
            "## Approval and execution gate\n\n"
            "- Size assessment: standard\n"
            "- Cohesion rationale: not required\n\n"
            "Execution contract: commit path-scoped; do not push."
        )
        plan = RecordBuilder(repo).plan(
            id6=id6,
            title="Demo self-finalize",
            when="2026-08-28",
            set=setid,
            order=1,
            slug="demo",
            status="approved",
            scope_paths=f"clash_{id6}.txt",
            item_dependencies="none",
            priority="medium",
            work_kind="chore",
            author="test",
            approval="2026-08-28, recorded via aw ipd set: status set to approved",
            readiness="go-pending-approval",
            disposition="pending",
            body=body,
        )
        assert isinstance(plan, pathlib.Path)
        return plan

    def _setup_driver_fixture(
        self,
        td: str,
        id6: str = "wir001",
        retry_budget: int = 2,
        fix_it_caps: dict | None = None,
        setid: str = "demo",
        extra_plans: tuple[tuple[str, str], ...] = (),
    ) -> tuple[pathlib.Path, pathlib.Path, dict, dict]:
        tpl, plan_rels = _get_caps_fixture_template(id6, setid, extra_plans)
        repo = pathlib.Path(td) / "repo"
        shutil.copytree(tpl, repo, symlinks=True, ignore=_GIT_TRANSIENT_IGNORE)

        run_dir = repo / ".aw" / "records" / "runs" / "run-test"
        (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
        (run_dir / "prompts").mkdir(parents=True, exist_ok=True)
        (run_dir / "sessions").mkdir(parents=True, exist_ok=True)

        item = {
            "position": 1,
            "id6": id6,
            "setid": setid,
            "status": "queued",
            "configured_file": plan_rels[0],
            "action": "execute",
        }
        queue = [item]
        for pos, ((extra_id6, extra_setid), extra_rel) in enumerate(
            zip(extra_plans, plan_rels[1:]), start=2
        ):
            queue.append(
                {
                    "position": pos,
                    "id6": extra_id6,
                    "setid": extra_setid,
                    "status": "queued",
                    "configured_file": extra_rel,
                    "action": "execute",
                }
            )
        options: dict[str, Any] = {
            "opencode": "/bin/true",
            "agy": "/bin/true",
            "model": "opus",
            "self_finalize": True,
            "isolate_worktree": True,
            "no_audit": True,
            "no_verify": True,
            "retry_budget": retry_budget,
        }
        if fix_it_caps is not None:
            options["fix_it_caps"] = dict(fix_it_caps)

        state = {
            "run_id": "run-test",
            "created_at": "2026-08-28T00:00:00+00:00",
            "updated_at": "2026-08-28T00:00:00+00:00",
            "selectors": [setid],
            "repo": str(repo),
            "queue": queue,
            "set_sessions": {},
            "session_id": None,
            "options": options,
        }
        return repo, run_dir, state, item

    def _add_plan_item(
        self, repo: pathlib.Path, id6: str, setid: str, position: int
    ) -> dict:
        plan = self._create_caps_plan(repo, id6, setid)
        subprocess.run(["git", "add", ".aw/records"], cwd=repo, check=True)
        subprocess.run(
            ["git", "commit", "-qm", f"add plan {id6}"], cwd=repo, check=True
        )
        return {
            "position": position,
            "id6": id6,
            "setid": setid,
            "status": "queued",
            "configured_file": str(plan.relative_to(repo)),
            "action": "execute",
        }

    def _passing_suite(self, repo: pathlib.Path) -> runner_shared.SuiteCheckResult:
        return runner_shared.SuiteCheckResult(
            passing=True,
            reason="ok",
            exit_code=0,
            summary="ok",
            cwd=str(repo),
            timeout_seconds=60.0,
            elapsed_seconds=0.1,
        )

    def test_case_a_per_artifact_cap_stops_needs_human_exit_3(self) -> None:
        """Case (a): retry_budget: 2, per_artifact: 1, hook refuses finalize twice.
        Exactly 1 hook fix-it delivered, then stops with fix-it-cap-reached, needs_input=True, exit 3.
        """
        for runner in BOTH:
            with self.subTest(runner=runner), tempfile.TemporaryDirectory() as td:
                repo, run_dir, state, item = self._setup_driver_fixture(
                    td,
                    retry_budget=2,
                    fix_it_caps={
                        "per_artifact": 1,
                        "per_set_floor": 20,
                        "per_set_per_member": 15,
                        "per_run_floor": 40,
                        "per_run_per_artifact": 10,
                    },
                )
                hooks_dir = repo / ".git" / "hooks"
                hooks_dir.mkdir(parents=True, exist_ok=True)

                counter_file = pathlib.Path(td) / "hook_count.txt"
                counter_file.write_text("0", encoding="utf-8")

                hook_script = (
                    "#!/usr/bin/env bash\n"
                    "branch=$(git branch --show-current 2>/dev/null || echo '')\n"
                    'if [[ "$branch" == aw/coordinator/* ]]; then\n'
                    f'    cnt=$(cat "{counter_file.as_posix()}" 2>/dev/null || echo 0)\n'
                    f'    echo $((cnt + 1)) > "{counter_file.as_posix()}"\n'
                    '    echo "HOOK_FAIL: whitespace error" >&2\n'
                    "    exit 1\n"
                    "fi\n"
                    "exit 0\n"
                )
                _make_script(hooks_dir / "pre-commit", hook_script)

                turn_count = 0

                def fake_launcher(state_arg, rd, itm, *args, **kwargs):
                    nonlocal turn_count
                    turn_count += 1
                    work_dir = kwargs.get("work_dir")
                    target_dir = pathlib.Path(work_dir)
                    (target_dir / f"clash_{itm['id6']}.txt").write_text(
                        f"turn {turn_count}\n", encoding="utf-8"
                    )
                    subprocess.run(
                        ["git", "add", f"clash_{itm['id6']}.txt"],
                        cwd=target_dir,
                        check=True,
                    )
                    subprocess.run(
                        ["git", "commit", "-qm", f"turn {turn_count}"],
                        cwd=target_dir,
                        check=True,
                    )
                    (
                        rd / "outcomes" / f"{itm['position']:02d}-{itm['id6']}.json"
                    ).write_text(
                        json.dumps(
                            {
                                "disposition": "executed",
                                "pushed": False,
                                "defect_report": {
                                    "state": "none-found",
                                    "findings": [],
                                },
                            }
                        ),
                        encoding="utf-8",
                    )
                    return 0, "ses1", str(rd / "log"), [runner]

                driver_mod = _MODULES[runner]
                launcher_target = (
                    "run_opencode" if runner == "oc_runipd" else "run_agy_turn"
                )
                with mock.patch.object(
                    driver_mod, launcher_target, fake_launcher
                ), mock.patch.object(
                    driver_mod,
                    "run_suite_check",
                    lambda *a, **k: self._passing_suite(repo),
                ), mock.patch.object(
                    driver_mod,
                    "make_integration_validation_runner",
                    lambda *a, **k: (lambda _d, _f: True),
                ):
                    # Turn 1: finalize is refused, item is marked queued for recovery (1 fix-it delivered)
                    driver_mod.execute_item(run_dir, state, item, recovery=False)
                    self.assertEqual(item["status"], "queued")
                    self.assertEqual(
                        item.get(runner_shared.HOOK_FINALIZE_RETRY_COUNT_KEY), 1
                    )

                    # Turn 2: recovery attempt refuses again. per_artifact cap (1) is reached!
                    driver_mod.execute_item(run_dir, state, item, recovery=True)

                self.assertTrue(
                    item.get(runner_shared.NEEDS_INPUT_KEY),
                    "Item must be marked needs_input",
                )
                self.assertIsNotNone(item.get("fix_it_cap_stop"))
                self.assertEqual(item["fix_it_cap_stop"]["cap"], "per-artifact")

                refusal = render_stream.refusal_of_item(item)
                self.assertIsNotNone(refusal)
                self.assertEqual(refusal.code, "fix-it-cap-reached")
                self.assertIn("per-artifact", refusal.reason)

                # Exit code must be 3
                exit_code = runner_shared.run_exit_code(state["queue"], stopped=False)
                self.assertEqual(exit_code, 3)

                # Write report and verify ## Fix-it caps section
                driver_mod.write_report(run_dir, state)
                report_text = (run_dir / "execution-report.md").read_text(
                    encoding="utf-8"
                )
                self.assertIn("## Fix-it caps", report_text)
                self.assertIn(
                    f"- `{item['id6']}`: stopped by per-artifact cap (limit: 1, spent: 1)",
                    report_text,
                )
                self.assertIn("Frozen caps: per-artifact=1", report_text)

                # Exactly one fix-it-cap-reached event in events.jsonl
                events_file = run_dir / "events.jsonl"
                self.assertTrue(events_file.is_file())
                cap_events = [
                    json.loads(line)
                    for line in events_file.read_text(encoding="utf-8").splitlines()
                    if line.strip()
                    and json.loads(line).get("event") == "fix-it-cap-reached"
                ]
                self.assertEqual(len(cap_events), 1)
                self.assertEqual(cap_events[0]["cap"], "per-artifact")
                self.assertEqual(cap_events[0]["limit"], 1)
                self.assertEqual(cap_events[0]["spent"], 1)

                # Summary lines
                summary_text = render_stream.render_run_summary_table(state)
                self.assertIn("fix-it-cap-reached", summary_text)
                self.assertIn("per-artifact", summary_text)

    def test_case_b_per_set_cap_stops_second_item(self) -> None:
        """Case (b): Two-item Set with per_set_floor: 1, per_set_per_member: 0.
        Item 1 spends 1 fix-it turn, and item 2's fix-it request is refused naming per-set.
        """
        for runner in BOTH:
            with self.subTest(runner=runner), tempfile.TemporaryDirectory() as td:
                repo, run_dir, state, item1 = self._setup_driver_fixture(
                    td,
                    id6="art001",
                    retry_budget=2,
                    setid="demoset",
                    extra_plans=(("art002", "demoset"),),
                    fix_it_caps={
                        "per_set_floor": 1,
                        "per_set_per_member": 0,
                        "per_artifact": 20,
                        "per_run_floor": 40,
                        "per_run_per_artifact": 10,
                    },
                )
                item2 = state["queue"][1]

                hooks_dir = repo / ".git" / "hooks"
                hooks_dir.mkdir(parents=True, exist_ok=True)

                counter_file = pathlib.Path(td) / "hook_count.txt"
                counter_file.write_text("0", encoding="utf-8")

                # Hook fails on attempt 1 of item1 (cnt 0), succeeds on attempt 2 (cnt 1),
                # and fails on attempt 1 of item2 (cnt 2)
                hook_script = (
                    "#!/usr/bin/env bash\n"
                    "branch=$(git branch --show-current 2>/dev/null || echo '')\n"
                    'if [[ "$branch" == aw/coordinator/* ]]; then\n'
                    f'    cnt=$(cat "{counter_file.as_posix()}" 2>/dev/null || echo 0)\n'
                    f'    echo $((cnt + 1)) > "{counter_file.as_posix()}"\n'
                    '    if [ "$cnt" -eq 0 ]; then\n'
                    '        echo "HOOK_FAIL: item1 attempt 1 refusal" >&2\n'
                    "        exit 1\n"
                    "    fi\n"
                    '    if [ "$cnt" -ge 2 ]; then\n'
                    '        echo "HOOK_FAIL: item2 refusal" >&2\n'
                    "        exit 1\n"
                    "    fi\n"
                    "fi\n"
                    "exit 0\n"
                )
                _make_script(hooks_dir / "pre-commit", hook_script)

                turn_count = 0

                def fake_launcher(state_arg, rd, itm, *args, **kwargs):
                    nonlocal turn_count
                    turn_count += 1
                    work_dir = kwargs.get("work_dir")
                    target_dir = pathlib.Path(work_dir)
                    (target_dir / f"clash_{itm['id6']}.txt").write_text(
                        f"turn {turn_count}\n", encoding="utf-8"
                    )
                    subprocess.run(
                        ["git", "add", f"clash_{itm['id6']}.txt"],
                        cwd=target_dir,
                        check=True,
                    )
                    subprocess.run(
                        ["git", "commit", "-qm", f"turn {turn_count}"],
                        cwd=target_dir,
                        check=True,
                    )
                    (
                        rd / "outcomes" / f"{itm['position']:02d}-{itm['id6']}.json"
                    ).write_text(
                        json.dumps(
                            {
                                "disposition": "executed",
                                "pushed": False,
                                "defect_report": {
                                    "state": "none-found",
                                    "findings": [],
                                },
                            }
                        ),
                        encoding="utf-8",
                    )
                    return 0, "ses1", str(rd / "log"), [runner]

                driver_mod = _MODULES[runner]
                launcher_target = (
                    "run_opencode" if runner == "oc_runipd" else "run_agy_turn"
                )
                with mock.patch.object(
                    driver_mod, launcher_target, fake_launcher
                ), mock.patch.object(
                    driver_mod,
                    "run_suite_check",
                    lambda *a, **k: self._passing_suite(repo),
                ), mock.patch.object(
                    driver_mod,
                    "make_integration_validation_runner",
                    lambda *a, **k: (lambda _d, _f: True),
                ):
                    # Item 1: attempt 1 refused by hook -> spends 1 fix-it turn
                    driver_mod.execute_item(run_dir, state, item1, recovery=False)
                    self.assertEqual(item1["status"], "queued")
                    self.assertEqual(
                        item1.get(runner_shared.HOOK_FINALIZE_RETRY_COUNT_KEY), 1
                    )

                    # Item 1: attempt 2 succeeds -> executed
                    driver_mod.execute_item(run_dir, state, item1, recovery=True)
                    self.assertEqual(item1["status"], "executed")

                    # Now Set "demoset" has spent 1 fix-it turn, reaching the per_set cap (1)
                    # Item 2: attempt 1 refused by hook -> cap reached immediately, refused naming per-set
                    driver_mod.execute_item(run_dir, state, item2, recovery=False)

                self.assertTrue(item2.get(runner_shared.NEEDS_INPUT_KEY))
                self.assertIsNotNone(item2.get("fix_it_cap_stop"))
                self.assertEqual(item2["fix_it_cap_stop"]["cap"], "per-set")

                refusal = render_stream.refusal_of_item(item2)
                self.assertIsNotNone(refusal)
                self.assertEqual(refusal.code, "fix-it-cap-reached")
                self.assertIn("per-set", refusal.reason)

    def test_case_c_per_run_cap_stops_second_item(self) -> None:
        """Case (c): Two singleton Sets with per_set_floor: 1, per_set_per_member: 0,
        per_run_floor: 1, per_run_per_artifact: 0.
        Item 1 spends 1 fix-it turn (spending the run cap).
        Item 2's fix-it request is refused naming per-run.
        """
        for runner in BOTH:
            with self.subTest(runner=runner), tempfile.TemporaryDirectory() as td:
                repo, run_dir, state, item1 = self._setup_driver_fixture(
                    td,
                    id6="art001",
                    retry_budget=2,
                    setid="setA",
                    extra_plans=(("art002", "setB"),),
                    fix_it_caps={
                        "per_set_floor": 1,
                        "per_set_per_member": 0,
                        "per_run_floor": 1,
                        "per_run_per_artifact": 0,
                        "per_artifact": 20,
                    },
                )
                item2 = state["queue"][1]

                hooks_dir = repo / ".git" / "hooks"
                hooks_dir.mkdir(parents=True, exist_ok=True)

                counter_file = pathlib.Path(td) / "hook_count.txt"
                counter_file.write_text("0", encoding="utf-8")

                hook_script = (
                    "#!/usr/bin/env bash\n"
                    "branch=$(git branch --show-current 2>/dev/null || echo '')\n"
                    'if [[ "$branch" == aw/coordinator/* ]]; then\n'
                    f'    cnt=$(cat "{counter_file.as_posix()}" 2>/dev/null || echo 0)\n'
                    f'    echo $((cnt + 1)) > "{counter_file.as_posix()}"\n'
                    '    if [ "$cnt" -eq 0 ]; then\n'
                    '        echo "HOOK_FAIL: item1 attempt 1 refusal" >&2\n'
                    "        exit 1\n"
                    "    fi\n"
                    '    if [ "$cnt" -ge 2 ]; then\n'
                    '        echo "HOOK_FAIL: item2 refusal" >&2\n'
                    "        exit 1\n"
                    "    fi\n"
                    "fi\n"
                    "exit 0\n"
                )
                _make_script(hooks_dir / "pre-commit", hook_script)

                turn_count = 0

                def fake_launcher(state_arg, rd, itm, *args, **kwargs):
                    nonlocal turn_count
                    turn_count += 1
                    work_dir = kwargs.get("work_dir")
                    target_dir = pathlib.Path(work_dir)
                    (target_dir / f"clash_{itm['id6']}.txt").write_text(
                        f"turn {turn_count}\n", encoding="utf-8"
                    )
                    subprocess.run(
                        ["git", "add", f"clash_{itm['id6']}.txt"],
                        cwd=target_dir,
                        check=True,
                    )
                    subprocess.run(
                        ["git", "commit", "-qm", f"turn {turn_count}"],
                        cwd=target_dir,
                        check=True,
                    )
                    (
                        rd / "outcomes" / f"{itm['position']:02d}-{itm['id6']}.json"
                    ).write_text(
                        json.dumps(
                            {
                                "disposition": "executed",
                                "pushed": False,
                                "defect_report": {
                                    "state": "none-found",
                                    "findings": [],
                                },
                            }
                        ),
                        encoding="utf-8",
                    )
                    return 0, "ses1", str(rd / "log"), [runner]

                driver_mod = _MODULES[runner]
                launcher_target = (
                    "run_opencode" if runner == "oc_runipd" else "run_agy_turn"
                )
                with mock.patch.object(
                    driver_mod, launcher_target, fake_launcher
                ), mock.patch.object(
                    driver_mod,
                    "run_suite_check",
                    lambda *a, **k: self._passing_suite(repo),
                ), mock.patch.object(
                    driver_mod,
                    "make_integration_validation_runner",
                    lambda *a, **k: (lambda _d, _f: True),
                ):
                    # Item 1 spends 1 fix-it turn and executes
                    driver_mod.execute_item(run_dir, state, item1, recovery=False)
                    self.assertEqual(item1["status"], "queued")
                    driver_mod.execute_item(run_dir, state, item1, recovery=True)
                    self.assertEqual(item1["status"], "executed")

                    # Run cap is 1, spent is 1. setB spent is 0 of 1.
                    # Item 2's fix-it request is refused naming per-run
                    driver_mod.execute_item(run_dir, state, item2, recovery=False)

                self.assertTrue(item2.get(runner_shared.NEEDS_INPUT_KEY))
                self.assertIsNotNone(item2.get("fix_it_cap_stop"))
                self.assertEqual(item2["fix_it_cap_stop"]["cap"], "per-run")

                refusal = render_stream.refusal_of_item(item2)
                self.assertIsNotNone(refusal)
                self.assertEqual(refusal.code, "fix-it-cap-reached")
                self.assertIn("per-run", refusal.reason)

    def test_case_a2_integration_loop_merge_conflict_cap_0(self) -> None:
        """Case (a2): Merge-conflict with per_artifact: 0.
        Refusal names fix-it-cap-reached and remedy preserves the lane branch warning.
        """
        for runner in BOTH:
            with self.subTest(runner=runner), tempfile.TemporaryDirectory() as td:
                repo, run_dir, state, item = self._setup_driver_fixture(
                    td,
                    retry_budget=2,
                    fix_it_caps={
                        "per_artifact": 0,
                        "per_set_floor": 20,
                        "per_set_per_member": 15,
                        "per_run_floor": 40,
                        "per_run_per_artifact": 10,
                    },
                )
                ask_count = 0

                def fake_launcher(state_arg, rd, itm, *args, **kwargs):
                    nonlocal ask_count
                    work_dir = kwargs.get("work_dir")
                    log_suffix = kwargs.get("log_suffix", "")
                    if log_suffix == "merge-conflict":
                        ask_count += 1
                        return 0, "ses1", str(rd / "conflict-log"), [runner]

                    target_dir = pathlib.Path(work_dir)
                    # Write clash in lane
                    (target_dir / f"clash_{itm['id6']}.txt").write_text(
                        "lane version\n", encoding="utf-8"
                    )
                    subprocess.run(
                        ["git", "add", f"clash_{itm['id6']}.txt"],
                        cwd=target_dir,
                        check=True,
                    )
                    subprocess.run(
                        ["git", "commit", "-qm", "lane clash"],
                        cwd=target_dir,
                        check=True,
                    )

                    # Write clash in main repo to cause conflict
                    (repo / f"clash_{itm['id6']}.txt").write_text(
                        "main version\n", encoding="utf-8"
                    )
                    subprocess.run(
                        ["git", "add", f"clash_{itm['id6']}.txt"], cwd=repo, check=True
                    )
                    subprocess.run(
                        ["git", "commit", "-qm", "main clash"], cwd=repo, check=True
                    )

                    (
                        rd / "outcomes" / f"{itm['position']:02d}-{itm['id6']}.json"
                    ).write_text(
                        json.dumps(
                            {
                                "disposition": "executed",
                                "pushed": False,
                                "defect_report": {
                                    "state": "none-found",
                                    "findings": [],
                                },
                            }
                        ),
                        encoding="utf-8",
                    )
                    return 0, "ses1", str(rd / "log"), [runner]

                driver_mod = _MODULES[runner]
                launcher_target = (
                    "run_opencode" if runner == "oc_runipd" else "run_agy_turn"
                )
                with mock.patch.object(
                    driver_mod, launcher_target, fake_launcher
                ), mock.patch.object(
                    driver_mod,
                    "run_suite_check",
                    lambda *a, **k: self._passing_suite(repo),
                ), mock.patch.object(
                    driver_mod,
                    "make_integration_validation_runner",
                    lambda *a, **k: (lambda _d, _f: True),
                ):
                    driver_mod.execute_item(run_dir, state, item, recovery=False)

                self.assertEqual(
                    ask_count, 0, "Zero send-back turns with per_artifact: 0"
                )
                self.assertEqual(item["status"], "fail-merge")
                self.assertTrue(item.get(runner_shared.NEEDS_INPUT_KEY))

                refusal = render_stream.refusal_of_item(item)
                self.assertIsNotNone(refusal)
                self.assertEqual(refusal.code, "fix-it-cap-reached")
                self.assertIn(
                    "the verified work is PRESERVED on branch", refusal.remedy
                )
                self.assertIn("run.fix_it_caps.per_artifact", refusal.remedy)

    def test_case_d_defaults_with_one_fix_it_executes_no_cap_report_section(
        self,
    ) -> None:
        """Case (d): Defaults with 1 fix-it turn executes cleanly and report has no ## Fix-it caps section."""
        for runner in BOTH:
            with self.subTest(runner=runner), tempfile.TemporaryDirectory() as td:
                repo, run_dir, state, item = self._setup_driver_fixture(
                    td,
                    retry_budget=2,
                    fix_it_caps=None,  # defaults
                )
                hooks_dir = repo / ".git" / "hooks"
                hooks_dir.mkdir(parents=True, exist_ok=True)

                counter_file = pathlib.Path(td) / "hook_count.txt"
                counter_file.write_text("0", encoding="utf-8")

                # Fails only once on attempt 1
                hook_script = (
                    "#!/usr/bin/env bash\n"
                    "branch=$(git branch --show-current 2>/dev/null || echo '')\n"
                    'if [[ "$branch" == aw/coordinator/* ]]; then\n'
                    f'    cnt=$(cat "{counter_file.as_posix()}" 2>/dev/null || echo 0)\n'
                    f'    echo $((cnt + 1)) > "{counter_file.as_posix()}"\n'
                    '    if [ "$cnt" -eq 0 ]; then\n'
                    '        echo "HOOK_FAIL: once" >&2\n'
                    "        exit 1\n"
                    "    fi\n"
                    "fi\n"
                    "exit 0\n"
                )
                _make_script(hooks_dir / "pre-commit", hook_script)

                turn_count = 0

                def fake_launcher(state_arg, rd, itm, *args, **kwargs):
                    nonlocal turn_count
                    turn_count += 1
                    work_dir = kwargs.get("work_dir")
                    target_dir = pathlib.Path(work_dir)
                    (target_dir / f"clash_{itm['id6']}.txt").write_text(
                        f"turn {turn_count}\n", encoding="utf-8"
                    )
                    subprocess.run(
                        ["git", "add", f"clash_{itm['id6']}.txt"],
                        cwd=target_dir,
                        check=True,
                    )
                    subprocess.run(
                        ["git", "commit", "-qm", f"turn {turn_count}"],
                        cwd=target_dir,
                        check=True,
                    )
                    (
                        rd / "outcomes" / f"{itm['position']:02d}-{itm['id6']}.json"
                    ).write_text(
                        json.dumps(
                            {
                                "disposition": "executed",
                                "pushed": False,
                                "defect_report": {
                                    "state": "none-found",
                                    "findings": [],
                                },
                            }
                        ),
                        encoding="utf-8",
                    )
                    return 0, "ses1", str(rd / "log"), [runner]

                driver_mod = _MODULES[runner]
                launcher_target = (
                    "run_opencode" if runner == "oc_runipd" else "run_agy_turn"
                )
                with mock.patch.object(
                    driver_mod, launcher_target, fake_launcher
                ), mock.patch.object(
                    driver_mod,
                    "run_suite_check",
                    lambda *a, **k: self._passing_suite(repo),
                ), mock.patch.object(
                    driver_mod,
                    "make_integration_validation_runner",
                    lambda *a, **k: (lambda _d, _f: True),
                ):
                    driver_mod.execute_item(run_dir, state, item, recovery=False)
                    self.assertEqual(item["status"], "queued")
                    driver_mod.execute_item(run_dir, state, item, recovery=True)
                    self.assertEqual(item["status"], "executed")

                driver_mod.write_report(run_dir, state)
                report_text = (run_dir / "execution-report.md").read_text(
                    encoding="utf-8"
                )
                self.assertNotIn("## Fix-it caps", report_text)


class TestInprocPinnedCli(unittest.TestCase):
    """Behavioral tests for opt-in tests/support.py::inproc_pinned_cli."""

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def test_inproc_pinned_cli_intercepts_pinned_argv_and_non_package_subdir(
        self,
    ) -> None:
        """Intercepts matching pinned_module_argv calls, including non-package agent_workflows/foo.py cwds."""
        outer_calls: list[Any] = []
        real_run = subprocess.run

        def spy_run(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[Any]:
            outer_calls.append((args, kwargs))
            return real_run(*args, **kwargs)

        with tempfile.TemporaryDirectory() as td:
            pkg_dir = pathlib.Path(td) / "agent_workflows"
            pkg_dir.mkdir(parents=True, exist_ok=True)
            (pkg_dir / "foo.py").write_text("x = 1\n", encoding="utf-8")

            cmd = runner_shared.pinned_module_argv(["--version"])
            with mock.patch.object(subprocess, "run", side_effect=spy_run):
                with support.inproc_pinned_cli():
                    with support.inproc_pinned_cli():
                        proc_root = subprocess.run(
                            cmd,
                            cwd=str(support.REPO_ROOT),
                            env=runner_shared.pinned_child_env(),
                            text=True,
                            stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE,
                        )
                        proc_non_pkg = subprocess.run(
                            cmd,
                            cwd=td,
                            env=runner_shared.pinned_child_env(),
                            text=True,
                            stdin=subprocess.DEVNULL,
                            capture_output=True,
                        )

        pinned_outer_calls = [
            call_args
            for call_args, _call_kw in outer_calls
            if call_args
            and isinstance(call_args[0], (list, tuple))
            and runner_shared._AW_PIN_BOOTSTRAP in call_args[0]
        ]
        self.assertEqual(pinned_outer_calls, [])
        self.assertEqual(proc_root.returncode, 0)
        self.assertEqual(proc_non_pkg.returncode, 0)
        self.assertTrue(proc_root.stdout.strip())
        self.assertEqual(proc_root.stdout, proc_non_pkg.stdout)

    def test_inproc_pinned_cli_passthrough_non_matching_binary_and_custom_streams(
        self,
    ) -> None:
        """Passes through non-matching commands, binary mode, bytes input, and custom streams."""
        outer_calls: list[str] = []
        real_run = subprocess.run

        def spy_run(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[Any]:
            outer_calls.append("called")
            return real_run(*args, **kwargs)

        pinned_cmd = runner_shared.pinned_module_argv(["--version"])
        with tempfile.TemporaryDirectory() as td:
            out_file = pathlib.Path(td) / "out.txt"
            with mock.patch.object(subprocess, "run", side_effect=spy_run):
                with support.inproc_pinned_cli():
                    # Non-matching command
                    p_other = subprocess.run(
                        [sys.executable, "-c", "print('plain')"],
                        text=True,
                        capture_output=True,
                        check=True,
                    )
                    self.assertEqual(p_other.stdout.strip(), "plain")

                    # Binary mode (text not enabled)
                    p_bin = subprocess.run(
                        pinned_cmd,
                        cwd=td,
                        env=runner_shared.pinned_child_env(),
                        capture_output=True,
                        stdin=subprocess.DEVNULL,
                    )
                    self.assertEqual(p_bin.returncode, 0)
                    self.assertIsInstance(p_bin.stdout, bytes)

                    # stderr=subprocess.STDOUT redirection
                    p_merged = subprocess.run(
                        pinned_cmd,
                        cwd=td,
                        env=runner_shared.pinned_child_env(),
                        text=True,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        stdin=subprocess.DEVNULL,
                    )
                    self.assertEqual(p_merged.returncode, 0)

                    # Custom file handle for stdout
                    with out_file.open("w", encoding="utf-8") as fh:
                        p_fh = subprocess.run(
                            pinned_cmd,
                            cwd=td,
                            env=runner_shared.pinned_child_env(),
                            text=True,
                            stdout=fh,
                            stderr=subprocess.PIPE,
                            stdin=subprocess.DEVNULL,
                        )
                    self.assertEqual(p_fh.returncode, 0)

            self.assertEqual(len(outer_calls), 4)
            self.assertTrue(out_file.read_text(encoding="utf-8").strip())

    def test_inproc_pinned_cli_shadowing_package_falls_back_to_subprocess(
        self,
    ) -> None:
        """Falls back to real subprocess execution when cwd holds a shadowing agent_workflows/__init__.py."""
        with tempfile.TemporaryDirectory() as td:
            shadow_pkg = pathlib.Path(td) / "agent_workflows"
            shadow_pkg.mkdir(parents=True, exist_ok=True)
            (shadow_pkg / "__init__.py").write_text(
                'raise RuntimeError("shadowing package must not be imported")\n',
                encoding="utf-8",
            )

            cmd = runner_shared.pinned_module_argv(["--version"])
            with (
                mock.patch.object(
                    support,
                    "run_cli_inproc",
                    side_effect=AssertionError("must fall back to real subprocess"),
                ),
                support.inproc_pinned_cli(),
            ):
                proc = subprocess.run(
                    cmd,
                    cwd=td,
                    env=runner_shared.pinned_child_env(),
                    text=True,
                    capture_output=True,
                    stdin=subprocess.DEVNULL,
                )

        self.assertEqual(proc.returncode, 0)
        self.assertTrue(proc.stdout.strip())

    def test_inproc_pinned_cli_check_true_raises_called_process_error(self) -> None:
        """Raises subprocess.CalledProcessError on nonzero exit when check=True."""
        cmd = runner_shared.pinned_module_argv(["--not-a-real-aw-flag-xyz"])
        with support.inproc_pinned_cli():
            with self.assertRaises(subprocess.CalledProcessError) as ctx:
                subprocess.run(
                    cmd,
                    cwd=str(support.REPO_ROOT),
                    env=runner_shared.pinned_child_env(),
                    text=True,
                    capture_output=True,
                    stdin=subprocess.DEVNULL,
                    check=True,
                )
        self.assertNotEqual(ctx.exception.returncode, 0)
        self.assertEqual(ctx.exception.cmd, list(cmd))
        self.assertTrue(ctx.exception.stderr)

    def test_inproc_pinned_cli_restores_subprocess_run_on_exception(self) -> None:
        """Unconditionally restores subprocess.run when the body raises (including nested entry)."""
        original_run = subprocess.run
        with self.assertRaisesRegex(RuntimeError, "boom"):
            with support.inproc_pinned_cli():
                outer_wrapped = subprocess.run
                self.assertIsNot(outer_wrapped, original_run)
                with support.inproc_pinned_cli():
                    self.assertIsNot(subprocess.run, outer_wrapped)
                    raise RuntimeError("boom")
        self.assertIs(subprocess.run, original_run)

    def test_inproc_pinned_cli_worker_thread_and_live_statusline_passthrough(
        self,
    ) -> None:
        """Worker threads and live statusline ticker threads fall back to real subprocess execution."""
        cmd = runner_shared.pinned_module_argv(["--version"])
        results: list[subprocess.CompletedProcess[Any]] = []
        errors: list[BaseException] = []

        def _worker() -> None:
            try:
                results.append(
                    subprocess.run(
                        cmd,
                        cwd=str(support.REPO_ROOT),
                        env=runner_shared.pinned_child_env(),
                        text=True,
                        capture_output=True,
                        stdin=subprocess.DEVNULL,
                    )
                )
            except BaseException as exc:  # pragma: no cover - assertion path
                errors.append(exc)

        with (
            mock.patch.object(
                support,
                "run_cli_inproc",
                side_effect=AssertionError("must fall back to real subprocess"),
            ),
            support.inproc_pinned_cli(),
        ):
            t = threading.Thread(target=_worker)
            t.start()
            t.join(timeout=10.0)
            self.assertFalse(t.is_alive())
            self.assertEqual(errors, [])
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0].returncode, 0)

            stop_evt = threading.Event()
            ticker = threading.Thread(target=stop_evt.wait, args=(10.0,), daemon=True)
            ticker.start()
            try:
                fake_sl = mock.Mock(_thread=ticker)
                with mock.patch.object(render_stream, "_ACTIVE_STATUSLINE", fake_sl):
                    proc = subprocess.run(
                        cmd,
                        cwd=str(support.REPO_ROOT),
                        env=runner_shared.pinned_child_env(),
                        text=True,
                        capture_output=True,
                        stdin=subprocess.DEVNULL,
                    )
            finally:
                stop_evt.set()
                ticker.join(timeout=5.0)
            self.assertEqual(proc.returncode, 0)
