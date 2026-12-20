"""Behavioral tests for the `--policy-allow` / `--policy-deny` CLI overrides (lifepol `73gon-zom99`).

Covers V-01 and V-02 of IPD `73gon-zom99` (spec `96neb-muh63` Sections 4.2, 5.3, 6.2, Criteria 5, 7):
an effective loosening override is recorded in history and an inconsequential one is not, a tightening
override is never recorded and beats a loosening one, the retry command preserves both, and no Section
4.1 invariant (nor the C-3 floor) is reachable through either flag.
"""

from __future__ import annotations

import io
import json
import shlex
from typing import Any
from unittest.mock import patch

import pytest

from agent_workflows import cli
from agent_workflows import lifecycle_policy as lp
from agent_workflows import review_findings as rf
from tests import support
from tests.test_lifecycle_policy_setters import (
    AUTOMATED_ACTOR,
    _run,
    _status,
    _write_policy,
)
from tests.test_review_findings_gate import _finding, _review
from tests.test_status_set import StatusSetTestBase, _history_text


OVERRIDE_NOTE = "[lifecycle policy override: --policy-allow {}]"

#: The verbs that must expose both flags (E-01).
VERBS = (
    ["set"],
    ["approve"],
    ["ipd", "set"],
    ["specs", "set"],
    ["backlog", "set"],
    ["prompts", "set"],
    ["ipd", "finalize"],
)


def _transitions(repo: Any, id6: str) -> list[dict]:
    return [
        json.loads(line)
        for line in _history_text(repo, id6).splitlines()
        if json.loads(line).get("op") == "transition"
    ]


class _OverrideCase(StatusSetTestBase):
    def setUp(self) -> None:
        super().setUp()
        support.declare_execution_role(self)
        self.d = str(self.repo_root)
        self.plan = self.create_plan(
            "20260822-lpov-01-lo0001-override-probe.ipd.md",
            "lo0001",
            "lpov",
            "reviewed",
            readiness="go-pending-approval",
        )

    def _auto_approve(self, *extra: str) -> tuple[int, str]:
        return _run(
            [
                "set",
                "auto-approved",
                "lo0001",
                "--yes",
                "--actor",
                AUTOMATED_ACTOR,
                *extra,
                "--dir",
                self.d,
            ]
        )


class TheFlagsAreOnEveryTransitionVerb(_OverrideCase):
    """V-01 / Criterion 5: both flags on every verb, help free of em/en dashes, no invariant flag."""

    @pytest.mark.core
    def test_help_lists_both_flags_without_dashes_or_invariant_flags(self) -> None:
        for verb in VERBS:
            with self.subTest(verb=verb):
                rc, out = _run([*verb, "--help"])
                self.assertEqual(rc, 0, out)
                self.assertIn("--policy-allow", out)
                self.assertIn("--policy-deny", out)
                self.assertNotIn("\u2014", out)
                self.assertNotIn("\u2013", out)
                for invariant in ("--allow-c-4", "--allow-stale-receipt", "--c-8"):
                    self.assertNotIn(invariant, out)

    def test_the_flags_are_repeatable(self) -> None:
        _write_policy(
            self.repo_root,
            {
                "transitions": {"ipd:reviewed->auto-approved": "deny"},
                "conditions": {"C-2": "deny"},
            },
        )
        rc, out = self._auto_approve(
            "--policy-allow",
            "ipd:reviewed->auto-approved",
            "--policy-allow",
            "C-2",
        )
        self.assertEqual(rc, 0, out)
        self.assertEqual(_status(self.repo_root, "lo0001"), "auto-approved")


class LooseningOverridesAreRecordedOnlyWhenEffective(_OverrideCase):
    """Criterion 7: `--policy-allow` is attested only when it changed the outcome."""

    def test_an_effective_policy_allow_is_recorded_in_the_transition(self) -> None:
        key = "ipd:reviewed->auto-approved"
        _write_policy(self.repo_root, {"transitions": {key: "deny"}})
        rc, out = self._auto_approve("--policy-allow", key)
        self.assertEqual(rc, 0, out)
        (event,) = _transitions(self.repo_root, "lo0001")
        self.assertEqual(event["to"], "auto-approved")
        self.assertIn(OVERRIDE_NOTE.format(key), event["message"])
        self.assertEqual(event["message"].count("lifecycle policy override"), 1)
        self.assertEqual(event.get("overrides"), ["policy-allow"])

    def test_an_inconsequential_policy_allow_is_not_recorded(self) -> None:
        rc, out = self._auto_approve("--policy-allow", "ipd:reviewed->auto-approved")
        self.assertEqual(rc, 0, out)
        (event,) = _transitions(self.repo_root, "lo0001")
        self.assertNotIn("lifecycle policy override", event["message"])
        self.assertNotIn("overrides", event)

    def test_a_c3_policy_half_opening_is_recorded(self) -> None:
        _review(
            self.repo_root,
            id6="lo0001",
            rounds=[rf.Round(1, (_finding(severity="low"),), ())],
        )
        _write_policy(self.repo_root, {"conditions": {"C-3": "deny"}})
        rc, out = self._auto_approve()
        self.assertEqual(rc, 1, out)
        self.assertIn("--policy-allow C-3", out)
        rc, out = self._auto_approve("--policy-allow", "C-3")
        self.assertEqual(rc, 0, out)
        (event,) = _transitions(self.repo_root, "lo0001")
        self.assertIn(OVERRIDE_NOTE.format("C-3"), event["message"])
        self.assertEqual(event.get("overrides"), ["policy-allow"])


class TighteningOverridesBlockAndAreNeverRecorded(_OverrideCase):
    @pytest.mark.core
    def test_policy_deny_refuses_even_a_human_caller(self) -> None:
        before = self.plan.read_bytes()
        rc, out = _run(
            [
                "set",
                "to-review",
                "lo0001",
                "--yes",
                "--message",
                "back",
                "--policy-deny",
                "ipd:reviewed->to-review",
                "--dir",
                self.d,
            ]
        )
        self.assertEqual(rc, 1, out)
        self.assertIn("--policy-deny ipd:reviewed->to-review", out)
        self.assertEqual(self.plan.read_bytes(), before)
        self.assertEqual(_transitions(self.repo_root, "lo0001"), [])

    @pytest.mark.core
    def test_policy_deny_beats_policy_allow_on_conflict(self) -> None:
        key = "ipd:reviewed->auto-approved"
        _write_policy(self.repo_root, {"transitions": {key: "deny"}})
        rc, out = self._auto_approve("--policy-allow", key, "--policy-deny", key)
        self.assertEqual(rc, 1, out)
        self.assertIn("--policy-deny", out)
        self.assertEqual(_status(self.repo_root, "lo0001"), "reviewed")

    def test_a_permitted_transition_never_records_the_tightening_flag(self) -> None:
        rc, out = self._auto_approve("--policy-deny", "ipd:reviewed->to-review")
        self.assertEqual(rc, 0, out)
        history = _history_text(self.repo_root, "lo0001")
        self.assertNotIn("policy-deny", history)
        (event,) = _transitions(self.repo_root, "lo0001")
        self.assertNotIn("overrides", event)


class InvariantsAreNotOnTheOverrideSurface(_OverrideCase):
    """Criterion 5: no invariant, and not the C-3 floor, is reachable through either flag."""

    def test_invariant_keys_are_rejected_on_both_flags(self) -> None:
        for flag in ("--policy-allow", "--policy-deny"):
            for key in sorted(lp.INVARIANT_CONDITION_KEYS):
                with self.subTest(flag=flag, key=key):
                    rc, out = self._auto_approve(flag, key)
                    self.assertEqual(rc, 1, out)
                    self.assertIn("invalid-override", out)
        self.assertEqual(_status(self.repo_root, "lo0001"), "reviewed")

    @pytest.mark.core
    def test_the_c3_floor_refuses_whatever_policy_allow_says(self) -> None:
        _review(
            self.repo_root, id6="lo0001"
        )  # a `high` open finding: at the default threshold
        rc, out = self._auto_approve("--policy-allow", "C-3")
        self.assertEqual(rc, 1, out)
        self.assertEqual(_status(self.repo_root, "lo0001"), "reviewed")


@pytest.mark.core
class TheRetryCommandPreservesTheOverrides(_OverrideCase):
    def test_a_confirmation_refusal_retry_keeps_both_flags(self) -> None:
        out = io.StringIO()
        with patch("sys.stdout", out):
            rc = cli.main(
                [
                    "set",
                    "plans",
                    "to-review",
                    "lpov",
                    "--json",
                    "--policy-deny",
                    "ipd:reviewed->auto-approved",
                    "--policy-allow",
                    "C-2",
                    "--policy-allow",
                    "C-3",
                    "--dir",
                    self.d,
                ]
            )
        self.assertEqual(rc, 2, out.getvalue())
        command = json.loads(out.getvalue())["next_actions"][0]["command"]
        tokens = shlex.split(command)
        pairs = list(zip(tokens, tokens[1:]))
        self.assertIn(("--policy-deny", "ipd:reviewed->auto-approved"), pairs)
        self.assertIn(("--policy-allow", "C-2"), pairs)
        self.assertIn(("--policy-allow", "C-3"), pairs)
