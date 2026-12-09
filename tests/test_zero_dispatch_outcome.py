"""Unit tests for the zero-dispatch outcome word in the run summary table (plan 30suv-vaf93).

Validates:
1. Falsifiable core: zero-dispatch runs with operator remedies render NO WORK PERFORMED,
   not COMPLETED (E-04).
2. False-positive refusal: all-already-executed and mixed completed runs still render COMPLETED (E-04).
3. Table and disposition summary agreement across every measured shape (E-04).
4. Regression fence: BLOCKED, FAILED, INTERRUPTED, QUEUED, STRANDED, and COMPLETED
   retain their existing words across their respective status shapes (E-05).
5. Load-bearing branch placement proof: shapes like `not-attempted` and `not-run` return
   True from the predicate but keep their respective words (E-05).
6. Byte identity: progress line, totals row, per-artifact rows, and diagnostics block
   remain byte-identical for the changed shape (E-05).
7. Color styling: NO WORK PERFORMED renders in yellow (SGR 33) under color mode, bare word
   under Palette(False) (E-03).
"""

from __future__ import annotations

import difflib
import os
import re
import tempfile
import unittest
from typing import Any

from agent_workflows import config as CFG
from agent_workflows import render_stream, run_selection_policy
from agent_workflows import term as T


def _row(lines: list[str], prefix: str) -> str:
    """The first rendered row starting with `prefix`, so the asserts do not depend on row indices."""
    return next(ln.strip() for ln in lines if ln.strip().startswith(prefix))


def _item(**overrides: Any) -> dict[str, Any]:
    """Build one queue entry in the shape persisted by runner state."""
    item: dict[str, Any] = {
        "position": 1,
        "id6": "test01",
        "setid": "80hip-cic19",
        "action": "execute",
        "status": "reviewed",
        "verification_status": "verified",
        "attempts": [],
    }
    item.update(overrides)
    return item


def _state(queue: list[dict[str, Any]], **options: Any) -> dict[str, Any]:
    """Build minimal state dictionary for render_run_summary_table."""
    return {
        "run_id": "run-20260928T160357Z-4129130",
        "repo": "/repo",
        "queue": queue,
        "options": dict(options),
    }


def _outcome_line(rendered: str) -> str:
    """Extract stripped Outcome line from rendered summary table."""
    plain = render_stream._strip_ansi(rendered)
    for line in plain.splitlines():
        if "Outcome:" in line:
            return line.strip()
    raise AssertionError(f"No Outcome line found in rendered table:\n{rendered}")


def _outcome_word(rendered: str) -> str:
    """Extract outcome word from rendered summary table."""
    line = _outcome_line(rendered)
    match = re.search(r"Outcome:\s+([A-Z ]+?)\s+Duration:", line)
    if not match:
        raise AssertionError(f"Could not parse outcome word from line: {line!r}")
    return match.group(1).strip()


def _extract_sgr_code(rendered: str, word: str) -> str | None:
    """Extract ANSI SGR code preceding word in rendered table."""
    match = re.search(r"\033\[([0-9;]+)m" + re.escape(word), rendered)
    return match.group(1) if match else None


class ZeroDispatchOutcomeFalsifiableCoreTests(unittest.TestCase):
    """E-04: Validate the falsifiable core and false-positive prevention."""

    def test_case_a_single_needs_approval_item_renders_no_work_performed(self) -> None:
        """(a) ONE reviewed/zero-attempt item with needs_input renders NO WORK PERFORMED, not COMPLETED."""
        queue = [_item(status="reviewed", needs_input=True, attempts=[])]
        rendered = render_stream.render_run_summary_table(
            _state(queue), pal=render_stream.Palette(False)
        )
        outcome = _outcome_word(rendered)
        self.assertEqual(
            outcome,
            render_stream.NO_WORK_OUTCOME,
            f"Needs-approval run must render {render_stream.NO_WORK_OUTCOME}, got {outcome}",
        )
        self.assertNotIn("COMPLETED", _outcome_line(rendered))

    def test_case_b_eight_needs_approval_items_renders_no_work_performed(self) -> None:
        """(b) Eight-plan 89mot-mep53 shape renders NO WORK PERFORMED."""
        queue = [
            _item(
                position=i,
                id6=f"em0z{i:02d}",
                status="reviewed",
                needs_input=True,
                attempts=[],
            )
            for i in range(1, 9)
        ]
        rendered = render_stream.render_run_summary_table(
            _state(queue), pal=render_stream.Palette(False)
        )
        outcome = _outcome_word(rendered)
        self.assertEqual(outcome, render_stream.NO_WORK_OUTCOME)

    def test_case_c_reviewed_item_without_needs_input_renders_no_work_performed(
        self,
    ) -> None:
        """(c) A reviewed item with no needs_input (type_or_status_not_runnable) renders NO WORK PERFORMED."""
        queue = [_item(status="reviewed", attempts=[])]
        rendered = render_stream.render_run_summary_table(
            _state(queue), pal=render_stream.Palette(False)
        )
        outcome = _outcome_word(rendered)
        self.assertEqual(outcome, render_stream.NO_WORK_OUTCOME)

    def test_case_d_all_already_executed_renders_completed(self) -> None:
        """(d) A queue whose every member has status: executed with zero attempts STILL renders COMPLETED."""
        queue = [
            _item(
                position=1,
                id6="exec01",
                status="executed",
                initial_status="executed",
                attempts=[],
            ),
            _item(
                position=2,
                id6="exec02",
                status="executed",
                initial_status="executed",
                attempts=[],
            ),
        ]
        rendered = render_stream.render_run_summary_table(
            _state(queue), pal=render_stream.Palette(False)
        )
        outcome = _outcome_word(rendered)
        self.assertEqual(
            outcome,
            "COMPLETED",
            "An all-already-executed queue legitimately finished and must render COMPLETED",
        )
        self.assertNotEqual(outcome, render_stream.NO_WORK_OUTCOME)

    def test_case_e_mixed_executed_and_needs_approval_renders_completed(self) -> None:
        """(e) A queue mixing one executed item (with attempts) and one needs-approval item renders COMPLETED."""
        queue = [
            _item(
                position=1, id6="exec01", status="executed", attempts=[{"number": 1}]
            ),
            _item(
                position=2,
                id6="appr02",
                status="reviewed",
                needs_input=True,
                attempts=[],
            ),
        ]
        rendered = render_stream.render_run_summary_table(
            _state(queue), pal=render_stream.Palette(False)
        )
        outcome = _outcome_word(rendered)
        self.assertEqual(
            outcome,
            "COMPLETED",
            "A run with executed work is not a zero-dispatch run and must render COMPLETED",
        )

    def test_case_f_empty_queue_renders_queued(self) -> None:
        """(f) An EMPTY queue still renders QUEUED."""
        rendered = render_stream.render_run_summary_table(
            _state([]), pal=render_stream.Palette(False)
        )
        outcome = _outcome_word(rendered)
        self.assertEqual(outcome, "QUEUED")

    def test_table_and_summary_agree_on_all_actionable_shapes(self) -> None:
        """The exit table Outcome word and closing disposition summary agree on all actionable shapes."""
        actionable_shapes: list[tuple[str, list[dict[str, Any]]]] = [
            ("case_a", [_item(status="reviewed", needs_input=True, attempts=[])]),
            (
                "case_b",
                [
                    _item(
                        position=i,
                        id6=f"em0z{i:02d}",
                        status="reviewed",
                        needs_input=True,
                        attempts=[],
                    )
                    for i in range(1, 9)
                ],
            ),
            ("case_c", [_item(status="reviewed", attempts=[])]),
        ]

        for label, queue in actionable_shapes:
            rendered = render_stream.render_run_summary_table(
                _state(queue), pal=render_stream.Palette(False)
            )
            outcome = _outcome_word(rendered)
            summary_lines = run_selection_policy.render_disposition_summary(
                queue, refusal_reader=render_stream.refusal_of_item
            )
            summary_text = "\n".join(summary_lines)

            self.assertEqual(outcome, render_stream.NO_WORK_OUTCOME)
            self.assertIn("NO WORK WAS PERFORMED", summary_text)

    def test_table_and_summary_consistency_across_all_six_shapes(self) -> None:
        """Verify the table Outcome and disposition summary across all six core shapes."""
        shapes: list[tuple[str, list[dict[str, Any]], str, bool]] = [
            (
                "case_a",
                [_item(status="reviewed", needs_input=True, attempts=[])],
                render_stream.NO_WORK_OUTCOME,
                True,
            ),
            (
                "case_b",
                [
                    _item(
                        position=i,
                        id6=f"em0z{i:02d}",
                        status="reviewed",
                        needs_input=True,
                        attempts=[],
                    )
                    for i in range(1, 9)
                ],
                render_stream.NO_WORK_OUTCOME,
                True,
            ),
            (
                "case_c",
                [_item(status="reviewed", attempts=[])],
                render_stream.NO_WORK_OUTCOME,
                True,
            ),
            (
                "case_d",
                [_item(status="executed", initial_status="executed", attempts=[])],
                "COMPLETED",
                False,  # Table correctly refuses NO WORK PERFORMED per F-06
            ),
            (
                "case_e",
                [
                    _item(position=1, status="executed", attempts=[{"number": 1}]),
                    _item(position=2, status="reviewed", needs_input=True, attempts=[]),
                ],
                "COMPLETED",
                False,
            ),
            ("case_f", [], "QUEUED", False),
        ]

        for label, queue, expected_table_word, expected_summary_no_work in shapes:
            rendered = render_stream.render_run_summary_table(
                _state(queue), pal=render_stream.Palette(False)
            )
            outcome = _outcome_word(rendered)
            self.assertEqual(outcome, expected_table_word, f"Mismatch on shape {label}")

            summary_lines = run_selection_policy.render_disposition_summary(
                queue, refusal_reader=render_stream.refusal_of_item
            )
            summary_text = "\n".join(summary_lines)

            if expected_summary_no_work:
                self.assertIn("NO WORK WAS PERFORMED", summary_text)
            elif not queue:
                self.assertEqual(summary_lines, [])
            elif label == "case_d":
                self.assertIn("ipd_already_executed", summary_text)
            else:
                self.assertNotIn("NO WORK WAS PERFORMED", summary_text)

    def test_queue_performed_no_work_distinguishes_dispatched_and_preflight_awaiting_human(
        self,
    ) -> None:
        """Dispatched awaiting-human queues performed work (False); preflight-parked ones did not (True)."""
        dispatched_awaiting = [
            _item(
                position=1,
                id6="awh001",
                status="awaiting-human",
                needs_input=True,
                attempts=[{"number": 1, "disposition": "awaiting-human"}],
            )
        ]
        self.assertFalse(render_stream.queue_performed_no_work(dispatched_awaiting))

        preflight_awaiting = [
            _item(
                position=1,
                id6="awh002",
                status="awaiting-human",
                needs_input=True,
                attempts=[],
            )
        ]
        self.assertTrue(render_stream.queue_performed_no_work(preflight_awaiting))


class _DepthTestBase(unittest.TestCase):
    def setUp(self) -> None:
        self._saved = {
            k: os.environ.get(k)
            for k in (
                "NO_COLOR",
                "FORCE_COLOR",
                "TERM",
                "COLORTERM",
                "XDG_CONFIG_HOME",
                "AW_HOME",
                "AW_NO_REEXEC",
            )
        }
        self._tmp = tempfile.TemporaryDirectory()
        os.environ["XDG_CONFIG_HOME"] = self._tmp.name
        self.addCleanup(self._tmp.cleanup)
        self.addCleanup(self._restore_env)
        self.addCleanup(T.set_color_override, None)

    def _restore_env(self) -> None:
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def _capable_tty(self) -> None:
        for k in ("NO_COLOR", "FORCE_COLOR", "COLORTERM"):
            os.environ.pop(k, None)
        os.environ["TERM"] = "xterm-256color"
        T.set_color_override(None)
        cfg = CFG.load()
        if "color_depth" in cfg:
            cfg.pop("color_depth")
            CFG.save(cfg)

    def _pin(self, value: str) -> None:
        CFG.set_config_value("color_depth", value)


class ZeroDispatchOutcomeRegressionFenceTests(_DepthTestBase):
    """E-05: Anti-regression fence and branch placement guard."""

    def test_regression_dependency_blocked_status_renders_blocked(self) -> None:
        queue = [_item(status="dependency-blocked", attempts=[])]
        rendered = render_stream.render_run_summary_table(
            _state(queue), pal=render_stream.Palette(False)
        )
        self.assertEqual(_outcome_word(rendered), "BLOCKED")

    def test_regression_blocked_and_fail_gate_status_renders_blocked(self) -> None:
        for st in ("blocked", "fail-gate"):
            # Without refusal record
            q1 = [_item(status=st, attempts=[])]
            r1 = render_stream.render_run_summary_table(
                _state(q1), pal=render_stream.Palette(False)
            )
            self.assertEqual(_outcome_word(r1), "BLOCKED")

            # With refusal record
            item = _item(status=st, attempts=[])
            render_stream.record_refusal(
                item,
                code="awaiting-human-decision",
                reason="gate refusal",
                remedy="review gate",
            )
            r2 = render_stream.render_run_summary_table(
                _state([item]), pal=render_stream.Palette(False)
            )
            self.assertEqual(_outcome_word(r2), "BLOCKED")

    def test_regression_failed_with_attempts_renders_failed(self) -> None:
        queue = [_item(status="failed", attempts=[{"number": 1}])]
        rendered = render_stream.render_run_summary_table(
            _state(queue), pal=render_stream.Palette(False)
        )
        self.assertEqual(_outcome_word(rendered), "FAILED")

    def test_regression_merge_refused_with_attempts_renders_failed(self) -> None:
        # Without refusal record
        q1 = [_item(status="merge-refused", attempts=[{"number": 1}])]
        r1 = render_stream.render_run_summary_table(
            _state(q1), pal=render_stream.Palette(False)
        )
        self.assertEqual(_outcome_word(r1), "FAILED")

        # With refusal record
        item = _item(status="merge-refused", attempts=[{"number": 1}])
        render_stream.record_refusal(
            item,
            code="merge-refused",
            reason="merge conflict",
            remedy="resolve conflict",
        )
        r2 = render_stream.render_run_summary_table(
            _state([item]), pal=render_stream.Palette(False)
        )
        self.assertEqual(_outcome_word(r2), "FAILED")

    def test_regression_interrupted_with_attempts_renders_interrupted(self) -> None:
        queue = [_item(status="interrupted", attempts=[{"number": 1}])]
        rendered = render_stream.render_run_summary_table(
            _state(queue), pal=render_stream.Palette(False)
        )
        self.assertEqual(_outcome_word(rendered), "INTERRUPTED")

    def test_regression_not_attempted_only_renders_queued(self) -> None:
        queue = [_item(status="not-attempted", attempts=[])]
        rendered = render_stream.render_run_summary_table(
            _state(queue), pal=render_stream.Palette(False)
        )
        self.assertEqual(_outcome_word(rendered), "QUEUED")

    def test_regression_substantially_complete_with_attempts_renders_completed(
        self,
    ) -> None:
        queue = [_item(status="substantially-complete", attempts=[{"number": 1}])]
        rendered = render_stream.render_run_summary_table(
            _state(queue), pal=render_stream.Palette(False)
        )
        self.assertEqual(_outcome_word(rendered), "COMPLETED")

    def test_regression_substantially_complete_with_refusing_signal_renders_stranded(
        self,
    ) -> None:
        queue = [
            _item(
                status="substantially-complete",
                attempts=[{"number": 1}],
                integration_signal="suite-failed",
            )
        ]
        rendered = render_stream.render_run_summary_table(
            _state(queue), pal=render_stream.Palette(False)
        )
        self.assertEqual(_outcome_word(rendered), render_stream.STRANDED_OUTCOME)

    def test_review_stranded_with_refusal_renders_stranded(self) -> None:
        """(a) Positive case: review item with success status and review_integrated=False renders STRANDED."""
        queue = [
            _item(
                action="review",
                status="reviewed",
                attempts=[{"number": 1}],
                review_integrated=False,
            )
        ]
        rendered = render_stream.render_run_summary_table(
            _state(queue), pal=render_stream.Palette(False)
        )
        self.assertEqual(_outcome_word(rendered), render_stream.STRANDED_OUTCOME)

    def test_review_absent_review_integrated_key_renders_completed(self) -> None:
        """(b) Absent-key case: review item without review_integrated renders COMPLETED."""
        queue = [
            _item(
                action="review",
                status="reviewed",
                attempts=[{"number": 1}],
            )
        ]
        rendered = render_stream.render_run_summary_table(
            _state(queue), pal=render_stream.Palette(False)
        )
        self.assertEqual(_outcome_word(rendered), "COMPLETED")

    def test_review_landed_renders_completed(self) -> None:
        """(c) Landed case: review item with review_integrated=True renders COMPLETED."""
        queue = [
            _item(
                action="review",
                status="reviewed",
                attempts=[{"number": 1}],
                review_integrated=True,
            )
        ]
        rendered = render_stream.render_run_summary_table(
            _state(queue), pal=render_stream.Palette(False)
        )
        self.assertEqual(_outcome_word(rendered), "COMPLETED")

    def test_review_stranded_twin_guard_zero_attempts_renders_stranded(self) -> None:
        """(d) Twin-guard case: review item with review_integrated=False and attempts=[] renders STRANDED."""
        queue = [
            _item(
                action="review",
                status="reviewed",
                attempts=[],
                review_integrated=False,
            )
        ]
        rendered = render_stream.render_run_summary_table(
            _state(queue), pal=render_stream.Palette(False)
        )
        self.assertEqual(_outcome_word(rendered), render_stream.STRANDED_OUTCOME)

    def test_review_relabel_fence_failure_and_blocked_statuses_retain_words(
        self,
    ) -> None:
        """(e) Relabel fence: nine failure/blocked/interrupted statuses retain words with review_integrated=False."""
        expected_words = {
            "failed": "FAILED",
            "failed-safely": "FAILED",
            "integration-blocked": "FAILED",
            "merge-conflict": "FAILED",
            "blocked": "BLOCKED",
            "dependency-blocked": "BLOCKED",
            "fail-gate": "BLOCKED",
            "not-run": "BLOCKED",
            "interrupted": "INTERRUPTED",
        }
        for st, expected_word in expected_words.items():
            for att in ([], [{"number": 1}]):
                with self.subTest(status=st, attempts=bool(att)):
                    queue = [
                        _item(
                            action="review",
                            status=st,
                            attempts=att,
                            review_integrated=False,
                        )
                    ]
                    rendered = render_stream.render_run_summary_table(
                        _state(queue), pal=render_stream.Palette(False)
                    )
                    self.assertEqual(_outcome_word(rendered), expected_word)

    def test_review_stranded_partial_queue_renders_stranded(self) -> None:
        """(f) Partial case: one stranded review and one landed execute item renders STRANDED."""
        queue = [
            _item(
                position=1,
                id6="rev001",
                action="review",
                status="reviewed",
                attempts=[{"number": 1}],
                review_integrated=False,
            ),
            _item(
                position=2,
                id6="exc002",
                action="execute",
                status="executed",
                attempts=[{"number": 1}],
            ),
        ]
        rendered = render_stream.render_run_summary_table(
            _state(queue), pal=render_stream.Palette(False)
        )
        self.assertEqual(_outcome_word(rendered), render_stream.STRANDED_OUTCOME)

    def test_placement_proof_predicate_true_word_unchanged(self) -> None:
        """F-14 / PR-602: Predicate returns True for not-attempted and not-run, but their rendered words are unchanged.

        The ONLY reason these shapes do not get relabeled is that neither reaches the COMPLETED branch.
        """
        # not-attempted: predicate is True, rendered word is QUEUED
        q_not_attempted = [_item(status="not-attempted", attempts=[])]
        self.assertTrue(render_stream.queue_performed_no_work(q_not_attempted))
        r_not_attempted = render_stream.render_run_summary_table(
            _state(q_not_attempted), pal=render_stream.Palette(False)
        )
        self.assertEqual(_outcome_word(r_not_attempted), "QUEUED")

        # not-run: predicate is True, rendered word is BLOCKED
        q_not_run = [_item(status="not-run", attempts=[])]
        self.assertTrue(render_stream.queue_performed_no_work(q_not_run))
        r_not_run = render_stream.render_run_summary_table(
            _state(q_not_run), pal=render_stream.Palette(False)
        )
        self.assertEqual(_outcome_word(r_not_run), "BLOCKED")

    def test_changed_shape_byte_identity(self) -> None:
        """Progress line, totals row, per-artifact rows, and diagnostics are byte-identical for the changed shape."""
        item = _item(
            position=1,
            id6="test01",
            setid="demost",
            action="execute",
            status="reviewed",
            verification_status="verified",
            needs_input=True,
            attempts=[],
        )
        state = _state([item])

        rendered = render_stream.render_run_summary_table(
            state, pal=render_stream.Palette(False)
        )
        lines = rendered.splitlines()

        # Outcome line contains NO WORK PERFORMED
        self.assertIn("Outcome: NO WORK PERFORMED", lines[2])

        # Progress line is byte-identical to progdenom format
        self.assertEqual(
            _row(lines, "│ Progress:"),
            "│ Progress: 0/1  [          ]   0% (1 reviewed)                                                                             │",
        )

        # Per-artifact row is unchanged
        self.assertEqual(
            _row(lines, "│  01 │"),
            "│  01 │  01 │ test01 │ demost │ execute │ ◑ reviewed │ verified │        - │     - │       - │      - │       - │         - │",
        )

        # Totals row is unchanged
        self.assertEqual(
            _row(lines, "│ Total ("),
            "│ Total (0/1 items run)                                         │       0s │ $0.00 │       0 │      0 │       0 │         0 │",
        )

        # Diagnostics block is empty
        self.assertNotIn("Diagnostics", rendered)

        # Simulate before-version with COMPLETED (all other lines identical)
        simulated_before = render_stream.render_run_summary_table(
            state, pal=render_stream.Palette(False), exit_reason="COMPLETED"
        )
        diff = list(
            difflib.unified_diff(
                simulated_before.splitlines(),
                rendered.splitlines(),
                lineterm="",
            )
        )
        # Unified diff should only show changes in the Outcome line (and the `Why:` line that
        # explains that outcome, which differs by construction).
        changed_diff_lines = [
            diff_line
            for diff_line in diff
            if (diff_line.startswith("+") or diff_line.startswith("-"))
            and not diff_line.startswith("+++")
            and not diff_line.startswith("---")
            and not diff_line[1:].strip().startswith("│ Why:")
        ]
        self.assertEqual(len(changed_diff_lines), 2)
        self.assertTrue(
            any("Outcome: COMPLETED" in diff_line for diff_line in changed_diff_lines)
        )
        self.assertTrue(
            any(
                "Outcome: NO WORK PERFORMED" in diff_line
                for diff_line in changed_diff_lines
            )
        )

    def test_outcome_color_selection(self) -> None:
        """Outcome word SGR color selection across ladder rungs and color depths (30suv-vaf93, 88kin-hum76)."""
        self._capable_tty()
        self._pin("256")

        # NO WORK PERFORMED -> 33 (c_yellow)
        q_nowork = [_item(status="reviewed", needs_input=True, attempts=[])]
        r_nowork = render_stream.render_run_summary_table(
            _state(q_nowork), pal=render_stream.Palette(True)
        )
        self.assertEqual(
            _extract_sgr_code(r_nowork, render_stream.NO_WORK_OUTCOME), "33"
        )

        # Under Palette(False), renders bare unstyled word
        r_plain = render_stream.render_run_summary_table(
            _state(q_nowork), pal=render_stream.Palette(False)
        )
        self.assertIn("Outcome: NO WORK PERFORMED", r_plain)
        self.assertNotIn("\033[", r_plain)

        # COMPLETED -> 32 (c_green)
        q_comp = [_item(status="executed", attempts=[{"number": 1}])]
        r_comp = render_stream.render_run_summary_table(
            _state(q_comp), pal=render_stream.Palette(True)
        )
        self.assertEqual(_extract_sgr_code(r_comp, "COMPLETED"), "32")

        # STRANDED -> 31 (c_red)
        q_strand = [
            _item(
                status="substantially-complete",
                attempts=[{"number": 1}],
                integration_signal="failed",
            )
        ]
        r_strand = render_stream.render_run_summary_table(
            _state(q_strand), pal=render_stream.Palette(True)
        )
        self.assertEqual(
            _extract_sgr_code(r_strand, render_stream.STRANDED_OUTCOME), "31"
        )

        # FAILED -> 31 (c_red)
        q_failed = [_item(status="failed", attempts=[{"number": 1}])]
        r_failed = render_stream.render_run_summary_table(
            _state(q_failed), pal=render_stream.Palette(True)
        )
        self.assertEqual(_extract_sgr_code(r_failed, "FAILED"), "31")

        # INTERRUPTED -> 33 (c_yellow)
        q_interrupted = [_item(status="interrupted", attempts=[{"number": 1}])]
        r_interrupted = render_stream.render_run_summary_table(
            _state(q_interrupted), pal=render_stream.Palette(True)
        )
        self.assertEqual(_extract_sgr_code(r_interrupted, "INTERRUPTED"), "33")

        # PARTIAL -> 33 (c_yellow)
        q_part = [
            _item(position=1, status="executed", attempts=[{"number": 1}]),
            _item(position=2, status="queued", attempts=[]),
        ]
        r_part = render_stream.render_run_summary_table(
            _state(q_part), pal=render_stream.Palette(True)
        )
        self.assertEqual(_extract_sgr_code(r_part, "PARTIAL"), "33")

        # QUEUED -> 36 (c_cyan)
        q_queued = [_item(status="queued", attempts=[])]
        r_queued = render_stream.render_run_summary_table(
            _state(q_queued), pal=render_stream.Palette(True)
        )
        self.assertEqual(_extract_sgr_code(r_queued, "QUEUED"), "36")

        # Nonsense word -> 36 (c_cyan, fallback else-branch)
        r_nonsense = render_stream.render_run_summary_table(
            _state([]), exit_reason="NOTHING TO DO", pal=render_stream.Palette(True)
        )
        self.assertEqual(_extract_sgr_code(r_nonsense, "NOTHING TO DO"), "36")

        # 88kin-hum76 E-02 (a) & (b): BLOCKED across all six queue status shapes at depth 256 and under Palette(False)
        blocked_shapes = (
            "blocked",
            "dependency-blocked",
            "fail-gate",
            "fail-begin",
            "fail-depend",
            "not-run",
        )
        for st in blocked_shapes:
            with self.subTest(status=st, depth="256"):
                q_blk = [_item(status=st, attempts=[])]
                r_blk = render_stream.render_run_summary_table(
                    _state(q_blk), pal=render_stream.Palette(True)
                )
                sgr = _extract_sgr_code(r_blk, "BLOCKED")
                self.assertEqual(sgr, "38;5;208")
                self.assertNotEqual(sgr, "36")

            with self.subTest(status=st, depth="palette_false"):
                q_blk = [_item(status=st, attempts=[])]
                r_blk_plain = render_stream.render_run_summary_table(
                    _state(q_blk), pal=render_stream.Palette(False)
                )
                self.assertIn("Outcome: BLOCKED", r_blk_plain)
                self.assertNotIn("\033[", r_blk_plain)

        # 88kin-hum76 E-02 (b2): depth pinned to 16 -> SGR 35 and no 38;5;208; pinned to none -> no escape
        self._pin("16")
        for st in blocked_shapes:
            with self.subTest(status=st, depth="16"):
                q_blk = [_item(status=st, attempts=[])]
                r_blk_16 = render_stream.render_run_summary_table(
                    _state(q_blk), pal=render_stream.Palette(True)
                )
                sgr_16 = _extract_sgr_code(r_blk_16, "BLOCKED")
                self.assertEqual(sgr_16, "35")
                self.assertNotIn("38;5;208", r_blk_16)

        self._pin("none")
        for st in blocked_shapes:
            with self.subTest(status=st, depth="none"):
                q_blk = [_item(status=st, attempts=[])]
                r_blk_none = render_stream.render_run_summary_table(
                    _state(q_blk), pal=render_stream.Palette(True)
                )
                self.assertIsNone(_extract_sgr_code(r_blk_none, "BLOCKED"))
                self.assertIn("Outcome: BLOCKED", r_blk_none)
