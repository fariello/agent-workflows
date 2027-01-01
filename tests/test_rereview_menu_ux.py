"""Tests for the interactive re-review multiple-choice box prompt."""

from __future__ import annotations

import io
import re
import unittest
from unittest import mock

import pytest

from agent_workflows import run_selection_policy, runner_shared, term

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")

pytestmark = pytest.mark.core


class _FakeTTY(io.StringIO):
    def __init__(self, text: str = "", *, tty: bool = True) -> None:
        super().__init__(text)
        self._tty = tty

    def isatty(self) -> bool:
        return self._tty


class RereviewMenuPromptTests(unittest.TestCase):
    _EIGHT_REVIEWED = [
        ("60hix-pos26", "reviewed", "child"),
        ("99caw-gin82", "reviewed", "child"),
        ("27tay-qot73", "reviewed", "child"),
        ("21vay-mef19", "reviewed", "child"),
        ("89jib-din39", "reviewed", "child"),
        ("19way-xag81", "reviewed", "child"),
        ("90for-xub20", "reviewed", "child"),
        ("96foc-sed46", "reviewed", "child"),
    ]

    def test_unicode_box_layout_default_cancel_and_eight_plans(self) -> None:
        seen_prompts: list[str] = []

        def fake_prompt(q: str, *, timeout=None, stdin=None, stderr=None):
            seen_prompts.append(q)
            self.assertIsNone(timeout)
            return "\n"

        stream = _FakeTTY()
        with (
            mock.patch.object(term, "should_color", return_value=True),
            mock.patch.object(term, "should_unicode", return_value=True),
            mock.patch.object(
                runner_shared, "prompt_for_gate_phrase", side_effect=fake_prompt
            ),
        ):
            res = runner_shared.prompt_rereview_confirmation(
                self._EIGHT_REVIEWED, stream=stream
            )

        self.assertIsNone(res)
        self.assertEqual(len(seen_prompts), 1)
        box = _ANSI_RE.sub("", seen_prompts[0])
        self.assertIn(
            "\ue0b6 Re-review requested for 8 plans. Choose an action: \ue0b4", box
        )
        self.assertIn("1.", box)
        self.assertIn("Cancel (abort without re-reviewing).", box)
        self.assertIn("2.", box)
        self.assertIn("Re-review all 8 plans.", box)
        self.assertIn("Choice [1-2] (default 1): ", box)
        self.assertNotIn("Approval will be withdrawn", box)
        for id6, _st, _k in self._EIGHT_REVIEWED:
            self.assertIn(id6, box)
        # Ensure hyphenated IDs never wrap across lines.
        self.assertIn("19way-xag81", box)

    def test_approved_candidate_shows_withdrawal_warning_and_ascii_fallback(
        self,
    ) -> None:
        seen_prompts: list[str] = []

        def fake_prompt(q: str, *, timeout=None, stdin=None, stderr=None):
            seen_prompts.append(q)
            return "2\n"

        stream = _FakeTTY()
        with (
            mock.patch.object(term, "should_color", return_value=False),
            mock.patch.object(term, "should_unicode", return_value=False),
            mock.patch.object(
                runner_shared, "prompt_for_gate_phrase", side_effect=fake_prompt
            ),
        ):
            res = runner_shared.prompt_rereview_confirmation(
                [("app001", "approved", "child")], stream=stream
            )

        self.assertEqual(res, run_selection_policy.REREVIEW_CONFIRM_PHRASE)
        box = seen_prompts[0]
        self.assertIn("+-[Re-review requested for 1 plan. Choose an action:]", box)
        self.assertIn("Approval will be withdrawn for approved plan(s)", box)
        self.assertIn("Re-review this plan.", box)

    def test_choices_reprompt_and_cancel_paths(self) -> None:
        candidates = [("rvw001", "reviewed", "child")]
        for label, answers, expected in (
            ("empty-enter-cancels", ["\n"], None),
            ("choice-1-cancels", ["1\n"], None),
            ("eof-cancels", [None], None),
            ("choice-2-confirms", ["2\n"], "re-review"),
            ("phrase-confirms", ["re-review\n"], "re-review"),
            ("invalid-then-2", ["y\n", "bad\n", "2\n"], "re-review"),
            ("invalid-then-enter", ["9\n", ""], None),
        ):
            with self.subTest(case=label):
                queue = list(answers)
                prompts: list[str] = []

                def fake_prompt(q: str, *, timeout=None, stdin=None, stderr=None):
                    prompts.append(q)
                    return queue.pop(0)

                with mock.patch.object(
                    runner_shared, "prompt_for_gate_phrase", side_effect=fake_prompt
                ):
                    got = runner_shared.prompt_rereview_confirmation(
                        candidates, stream=_FakeTTY()
                    )
                self.assertEqual(got, expected)
                self.assertEqual(len(prompts), len(answers))
                if len(answers) > 1:
                    self.assertIn("Please enter 1 or 2 (Enter cancels): ", prompts[1])


if __name__ == "__main__":
    unittest.main()
